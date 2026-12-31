#include "mp_storage.h"

#include <dirent.h>
#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#include "driver/gpio.h"
#include "driver/sdmmc_host.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_partition.h"
#include "esp_timer.h"
#include "esp_vfs_fat.h"
#include "mbedtls/sha256.h"
#include "sdmmc_cmd.h"

/* ESP32-S3-EYE SD slot: 1-bit SDMMC (same pins as the course reference). */
#define MP_STORAGE_SD_CLK GPIO_NUM_39
#define MP_STORAGE_SD_CMD GPIO_NUM_38
#define MP_STORAGE_SD_D0 GPIO_NUM_40
#define MP_STORAGE_SD_MAX_FILES 6
#define MP_STORAGE_WAV_HEADER_BYTES 44U
#define MP_STORAGE_SAMPLE_RATE 16000U
#define MP_STORAGE_CHANNELS 1U
#define MP_STORAGE_BITS 16U

static const char *kTag = "mp_storage";
static sdmmc_card_t *s_card = NULL;
static bool s_mounted = false;

static void format_sha_hex(const uint8_t sha[MP_STORAGE_SHA256_BYTES], char out[MP_STORAGE_SHA256_BYTES * 2 + 1])
{
    for (size_t i = 0; i < MP_STORAGE_SHA256_BYTES; ++i) {
        snprintf(&out[i * 2], 3, "%02x", sha[i]);
    }
}

static bool sha256_file(const char *path, uint8_t out[MP_STORAGE_SHA256_BYTES], size_t *size_out)
{
    FILE *file = fopen(path, "rb");
    if (file == NULL) {
        return false;
    }
    mbedtls_sha256_context context;
    mbedtls_sha256_init(&context);
    bool ok = mbedtls_sha256_starts(&context, 0) == 0;
    uint8_t buffer[1024];
    size_t total = 0;
    while (ok) {
        const size_t read = fread(buffer, 1, sizeof(buffer), file);
        if (read > 0) {
            total += read;
            if (mbedtls_sha256_update(&context, buffer, read) != 0) {
                ok = false;
            }
        }
        if (read < sizeof(buffer)) {
            if (ferror(file)) {
                ok = false;
            }
            break;
        }
    }
    if (ok) {
        ok = mbedtls_sha256_finish(&context, out) == 0;
    }
    mbedtls_sha256_free(&context);
    fclose(file);
    if (size_out != NULL) {
        *size_out = total;
    }
    return ok;
}

static bool path_exists(const char *path)
{
    struct stat info;
    return stat(path, &info) == 0;
}

static bool ensure_root_directory(void)
{
    struct stat info;
    if (stat(MP_STORAGE_ROOT_DIR, &info) == 0) {
        if (S_ISDIR(info.st_mode)) {
            return true;
        }
        ESP_LOGE(kTag, "[SD] error=root_path_not_directory path=%s", MP_STORAGE_ROOT_DIR);
        return false;
    }
    if (mkdir(MP_STORAGE_ROOT_DIR, 0775) != 0 && errno != EEXIST) {
        ESP_LOGE(kTag, "[SD] error=mkdir_failed path=%s errno=%d", MP_STORAGE_ROOT_DIR, errno);
        return false;
    }
    return true;
}

static uint32_t next_record_index(void)
{
    unsigned long max_index = 0;
    DIR *dir = opendir(MP_STORAGE_ROOT_DIR);
    if (dir != NULL) {
        struct dirent *entry;
        while ((entry = readdir(dir)) != NULL) {
            if (strncmp(entry->d_name, "memory_", 7) != 0) {
                continue;
            }
            char *end = NULL;
            const unsigned long value = strtoul(entry->d_name + 7, &end, 10);
            if (end != entry->d_name + 7 && value > max_index && value < 1000000UL) {
                max_index = value;
            }
        }
        closedir(dir);
    }
    unsigned long candidate = max_index + 1;
    char probe[80];
    for (;;) {
        bool collision = false;
        static const char *suffixes[] = {".rgb565", ".wav", ".txt"};
        for (size_t i = 0; i < 3 && !collision; ++i) {
            snprintf(probe, sizeof(probe), MP_STORAGE_ROOT_DIR "/" MP_STORAGE_RECORD_FMT "%s", candidate,
                     suffixes[i]);
            collision = path_exists(probe);
        }
        if (!collision) {
            break;
        }
        candidate++;
    }
    return (uint32_t)candidate;
}

static bool sha256_two(const uint8_t *first, size_t first_size, const uint8_t *second,
                       size_t second_size, uint8_t out[MP_STORAGE_SHA256_BYTES])
{
    mbedtls_sha256_context context;
    mbedtls_sha256_init(&context);
    bool ok = mbedtls_sha256_starts(&context, 0) == 0;
    if (ok && first != NULL && first_size > 0) {
        ok = mbedtls_sha256_update(&context, first, first_size) == 0;
    }
    if (ok && second != NULL && second_size > 0) {
        ok = mbedtls_sha256_update(&context, second, second_size) == 0;
    }
    if (ok) {
        ok = mbedtls_sha256_finish(&context, out) == 0;
    }
    mbedtls_sha256_free(&context);
    return ok;
}

static esp_err_t write_file_atomic(const char *final_path, const char *tmp_path, const uint8_t *part1,
                                   size_t part1_size, const uint8_t *part2, size_t part2_size,
                                   const uint8_t expected_sha[MP_STORAGE_SHA256_BYTES],
                                   char sha_hex[MP_STORAGE_SHA256_BYTES * 2 + 1])
{
    const size_t size = part1_size + part2_size;
    FILE *file = fopen(tmp_path, "wb");
    if (file == NULL) {
        ESP_LOGE(kTag, "[SD] write_stage=open path=%s errno=%d", tmp_path, errno);
        return ESP_FAIL;
    }
    bool ok = part1_size == 0 || fwrite(part1, 1, part1_size, file) == part1_size;
    if (ok && part2 != NULL && part2_size > 0) {
        ok = fwrite(part2, 1, part2_size, file) == part2_size;
    }
    if (ok && fflush(file) != 0) {
        ok = false;
    }
    if (ok) {
        const int fd = fileno(file);
        if (fd >= 0 && fsync(fd) != 0) {
            /* fclose still flushes; log for visibility but keep the write. */
            ESP_LOGW(kTag, "[SD] fsync_warning path=%s errno=%d", tmp_path, errno);
        }
    }
    if (fclose(file) != 0) {
        ok = false;
    }
    if (!ok) {
        ESP_LOGE(kTag, "[SD] write_stage=write path=%s errno=%d", tmp_path, errno);
        remove(tmp_path);
        return ESP_FAIL;
    }

    /* Read back the staged file and verify size + SHA-256 before publishing. */
    uint8_t readback_sha[MP_STORAGE_SHA256_BYTES];
    size_t readback_size = 0;
    if (!sha256_file(tmp_path, readback_sha, &readback_size) || readback_size != size ||
        memcmp(readback_sha, expected_sha, MP_STORAGE_SHA256_BYTES) != 0) {
        ESP_LOGE(kTag, "[SD] write_stage=verify_staged path=%s bytes=%u expected=%u",
                 tmp_path, (unsigned)readback_size, (unsigned)size);
        remove(tmp_path);
        return ESP_FAIL;
    }
    if (rename(tmp_path, final_path) != 0) {
        ESP_LOGE(kTag, "[SD] write_stage=rename from=%s to=%s errno=%d", tmp_path, final_path, errno);
        remove(tmp_path);
        return ESP_FAIL;
    }
    struct stat info;
    if (stat(final_path, &info) != 0 || (size_t)info.st_size != size) {
        ESP_LOGE(kTag, "[SD] write_stage=stat path=%s", final_path);
        remove(final_path);
        return ESP_FAIL;
    }
    format_sha_hex(expected_sha, sha_hex);
    ESP_LOGI(kTag, "[SD] write=ESP_OK path=%s bytes=%u sha256=%s", final_path, (unsigned)size,
             sha_hex);
    return ESP_OK;
}

static void put_le16(uint8_t *p, uint16_t value)
{
    p[0] = (uint8_t)(value & 0xff);
    p[1] = (uint8_t)((value >> 8) & 0xff);
}

static void put_le32(uint8_t *p, uint32_t value)
{
    p[0] = (uint8_t)(value & 0xff);
    p[1] = (uint8_t)((value >> 8) & 0xff);
    p[2] = (uint8_t)((value >> 16) & 0xff);
    p[3] = (uint8_t)((value >> 24) & 0xff);
}

static void build_wav_header(uint8_t header[MP_STORAGE_WAV_HEADER_BYTES], uint32_t pcm_bytes)
{
    memset(header, 0, MP_STORAGE_WAV_HEADER_BYTES);
    memcpy(header, "RIFF", 4);
    put_le32(header + 4, 36U + pcm_bytes);
    memcpy(header + 8, "WAVEfmt ", 8);
    put_le32(header + 16, 16U);
    put_le16(header + 20, 1U);
    put_le16(header + 22, MP_STORAGE_CHANNELS);
    put_le32(header + 24, MP_STORAGE_SAMPLE_RATE);
    put_le32(header + 28, MP_STORAGE_SAMPLE_RATE * MP_STORAGE_CHANNELS * MP_STORAGE_BITS / 8U);
    put_le16(header + 32, MP_STORAGE_CHANNELS * MP_STORAGE_BITS / 8U);
    put_le16(header + 34, MP_STORAGE_BITS);
    memcpy(header + 36, "data", 4);
    put_le32(header + 40, pcm_bytes);
}

esp_err_t mp_storage_mount(void)
{
    if (s_mounted) {
        return ESP_OK;
    }
    esp_vfs_fat_sdmmc_mount_config_t mount_config = {
        .format_if_mount_failed = false,
        .max_files = MP_STORAGE_SD_MAX_FILES,
        .allocation_unit_size = 16 * 1024,
    };
    sdmmc_host_t host = SDMMC_HOST_DEFAULT();
    sdmmc_slot_config_t slot_config = SDMMC_SLOT_CONFIG_DEFAULT();
    slot_config.width = 1;
    slot_config.clk = MP_STORAGE_SD_CLK;
    slot_config.cmd = MP_STORAGE_SD_CMD;
    slot_config.d0 = MP_STORAGE_SD_D0;
    slot_config.flags |= SDMMC_SLOT_FLAG_INTERNAL_PULLUP;

    ESP_LOGI(kTag, "[SD] mount_begin mount_point=%s format_if_mount_failed=false", MP_STORAGE_MOUNT_POINT);
    esp_err_t result = esp_vfs_fat_sdmmc_mount(MP_STORAGE_MOUNT_POINT, &host, &slot_config, &mount_config, &s_card);
    if (result != ESP_OK) {
        s_card = NULL;
        ESP_LOGE(kTag, "[SD] mount=failed result=%s (card missing or unreadable; nothing was formatted)",
                 esp_err_to_name(result));
        return result;
    }
    s_mounted = true;
    uint64_t total_bytes = 0;
    uint64_t free_bytes = 0;
    const esp_err_t info_result = esp_vfs_fat_info(MP_STORAGE_MOUNT_POINT, &total_bytes, &free_bytes);
    ESP_LOGI(kTag,
             "[SD] mount=ESP_OK card=%.8s sector_bytes=%u sectors=%lu total_bytes=%llu free_bytes=%llu "
             "info=%s root=%s",
             (const char *)s_card->cid.name, (unsigned)s_card->csd.sector_size,
             (unsigned long)s_card->csd.capacity, (unsigned long long)total_bytes,
             (unsigned long long)free_bytes, esp_err_to_name(info_result), MP_STORAGE_ROOT_DIR);
    if (!ensure_root_directory()) {
        esp_vfs_fat_sdcard_unmount(MP_STORAGE_MOUNT_POINT, s_card);
        s_card = NULL;
        s_mounted = false;
        return ESP_FAIL;
    }
    return ESP_OK;
}

bool mp_storage_is_mounted(void)
{
    return s_mounted;
}

esp_err_t mp_storage_fs_info(uint64_t *total_bytes, uint64_t *free_bytes)
{
    if (!s_mounted) {
        return ESP_ERR_INVALID_STATE;
    }
    return esp_vfs_fat_info(MP_STORAGE_MOUNT_POINT, total_bytes, free_bytes);
}

esp_err_t mp_storage_save_record(const mp_storage_record_t *record, mp_storage_result_t *result)
{
    if (record == NULL || result == NULL || record->rgb565 == NULL || record->pcm == NULL ||
        record->capture_sha256 == NULL || record->record_sha256 == NULL || record->label == NULL) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(result, 0, sizeof(*result));
    const int64_t started_us = esp_timer_get_time();
    if (!s_mounted) {
        const esp_err_t mount_result = mp_storage_mount();
        if (mount_result != ESP_OK) {
            return mount_result;
        }
    }
    if (!ensure_root_directory()) {
        return ESP_FAIL;
    }

    uint64_t total_bytes = 0;
    uint64_t free_bytes = 0;
    if (mp_storage_fs_info(&total_bytes, &free_bytes) != ESP_OK) {
        ESP_LOGE(kTag, "[SD] save=failed stage=fs_info");
        return ESP_FAIL;
    }
    result->total_bytes = total_bytes;
    result->free_bytes_before = free_bytes;
    const size_t wav_bytes = MP_STORAGE_WAV_HEADER_BYTES + record->pcm_size;
    const uint64_t required = (uint64_t)record->rgb565_size + wav_bytes + 4096ULL;
    if (free_bytes < required) {
        ESP_LOGE(kTag,
                 "[SD] save=failed stage=space free_bytes=%llu required_bytes=%llu total_bytes=%llu",
                 (unsigned long long)free_bytes, (unsigned long long)required,
                 (unsigned long long)total_bytes);
        return ESP_ERR_NO_MEM;
    }
    ESP_LOGI(kTag,
             "[SD] save_begin session=%lu total_bytes=%llu free_before=%llu need_bytes=%llu "
             "rgb565_bytes=%u wav_bytes=%u",
             (unsigned long)record->session_id, (unsigned long long)total_bytes,
             (unsigned long long)free_bytes, (unsigned long long)required,
             (unsigned)record->rgb565_size, (unsigned)wav_bytes);

    const uint32_t index = next_record_index();
    result->record_index = index;
    char tmp_path[96];
    snprintf(result->rgb565_path, sizeof(result->rgb565_path), MP_STORAGE_ROOT_DIR "/" MP_STORAGE_RECORD_FMT ".rgb565",
             (unsigned long)index);
    snprintf(result->wav_path, sizeof(result->wav_path), MP_STORAGE_ROOT_DIR "/" MP_STORAGE_RECORD_FMT ".wav",
             (unsigned long)index);
    snprintf(result->txt_path, sizeof(result->txt_path), MP_STORAGE_ROOT_DIR "/" MP_STORAGE_RECORD_FMT ".txt",
             (unsigned long)index);

    esp_err_t stage_result = ESP_OK;
    const char *failed_stage = "none";
    const char *committed_paths[3] = {NULL, NULL, NULL};
    size_t committed_count = 0;
    char txt_sha_hex[MP_STORAGE_SHA256_BYTES * 2 + 1] = {0};

    /* 1) RGB565 photo. */
    uint8_t rgb_sha[MP_STORAGE_SHA256_BYTES];
    sha256_two(record->rgb565, record->rgb565_size, NULL, 0, rgb_sha);
    snprintf(tmp_path, sizeof(tmp_path), "%s.tmp", result->rgb565_path);
    stage_result = write_file_atomic(result->rgb565_path, tmp_path, record->rgb565,
                                     record->rgb565_size, NULL, 0, rgb_sha, result->rgb565_sha256);
    if (stage_result != ESP_OK) {
        failed_stage = "rgb565";
    } else {
        committed_paths[committed_count++] = result->rgb565_path;
    }

    /* 2) WAV: header and PCM are written from their existing buffers, so no
     * extra PSRAM allocation is needed while the voice models are resident. */
    if (stage_result == ESP_OK) {
        uint8_t header[MP_STORAGE_WAV_HEADER_BYTES];
        build_wav_header(header, (uint32_t)record->pcm_size);
        uint8_t wav_sha[MP_STORAGE_SHA256_BYTES];
        sha256_two(header, sizeof(header), record->pcm, record->pcm_size, wav_sha);
        snprintf(tmp_path, sizeof(tmp_path), "%s.tmp", result->wav_path);
        stage_result = write_file_atomic(result->wav_path, tmp_path, header, sizeof(header), record->pcm,
                                         record->pcm_size, wav_sha, result->wav_sha256);
        if (stage_result != ESP_OK) {
            failed_stage = "wav";
        } else {
            committed_paths[committed_count++] = result->wav_path;
        }
    }

    /* 3) TXT metadata is the commit marker and is published last. */
    char metadata[1536];
    int metadata_length = 0;
    if (stage_result == ESP_OK) {
        char capture_sha_hex[MP_STORAGE_SHA256_BYTES * 2 + 1];
        format_sha_hex(record->capture_sha256, capture_sha_hex);
        format_sha_hex(record->record_sha256, result->pcm_sha256);
        metadata_length = snprintf(
            metadata, sizeof(metadata),
            "format=memory_pendant_metadata_v1\n"
            "record_index=%06lu\n"
            "session_id=%lu\n"
            "capture_id=%lu\n"
            "capture_requested_us=%lld\n"
            "capture_frame_us=%lld\n"
            "capture_elapsed_us=%lld\n"
            "capture_stale_frames=%lu\n"
            "capture_sha256=%s\n"
            "label=%s\n"
            "confidence=%.6f\n"
            "second_confidence=%.6f\n"
            "infer_preprocess_us=%lld\n"
            "infer_model_us=%lld\n"
            "infer_postprocess_us=%lld\n"
            "infer_elapsed_us=%lld\n"
            "record_samples=%lu\n"
            "record_sample_rate=%u\n"
            "record_channels=%u\n"
            "record_bits=%u\n"
            "record_wall_us=%lld\n"
            "record_rms=%lu\n"
            "record_peak=%lu\n"
            "record_pcm_sha256=%s\n"
            "rgb565_file=memory_%06lu.rgb565\n"
            "rgb565_bytes=%u\n"
            "rgb565_sha256=%s\n"
            "wav_file=memory_%06lu.wav\n"
            "wav_pcm_bytes=%u\n"
            "wav_file_bytes=%u\n"
            "wav_sha256=%s\n"
            "time_source=monotonic_uptime_us_no_rtc\n"
            "time_uptime_us=%lld\n",
            (unsigned long)index, (unsigned long)record->session_id,
            (unsigned long)record->capture_id, (long long)record->capture_requested_us,
            (long long)record->capture_frame_us, (long long)record->capture_elapsed_us,
            (unsigned long)record->capture_stale_frames, capture_sha_hex, record->label,
            (double)record->confidence, (double)record->second_confidence,
            (long long)record->preprocess_us, (long long)record->model_us,
            (long long)record->postprocess_us, (long long)record->infer_elapsed_us,
            (unsigned long)record->record_samples, (unsigned)MP_STORAGE_SAMPLE_RATE,
            (unsigned)MP_STORAGE_CHANNELS, (unsigned)MP_STORAGE_BITS,
            (long long)record->record_wall_us, (unsigned long)record->record_rms,
            (unsigned long)record->record_peak, result->pcm_sha256, (unsigned long)index,
            (unsigned)record->rgb565_size, result->rgb565_sha256, (unsigned long)index,
            (unsigned)record->pcm_size, (unsigned)wav_bytes, result->wav_sha256,
            (long long)record->uptime_us);
        if (metadata_length <= 0 || (size_t)metadata_length >= sizeof(metadata)) {
            failed_stage = "txt_format";
            stage_result = ESP_ERR_INVALID_SIZE;
        } else {
            uint8_t txt_sha[MP_STORAGE_SHA256_BYTES];
            sha256_two((const uint8_t *)metadata, (size_t)metadata_length, NULL, 0, txt_sha);
            snprintf(tmp_path, sizeof(tmp_path), "%s.tmp", result->txt_path);
            stage_result = write_file_atomic(result->txt_path, tmp_path, (const uint8_t *)metadata,
                                             (size_t)metadata_length, NULL, 0, txt_sha, txt_sha_hex);
            if (stage_result != ESP_OK) {
                failed_stage = "txt";
            }
        }
    }

    /* 4) Re-open the published files from the card and verify size + SHA-256. */
    if (stage_result == ESP_OK) {
        const char *verify_paths[3] = {result->rgb565_path, result->wav_path, result->txt_path};
        const char *verify_hashes[3] = {result->rgb565_sha256, result->wav_sha256, txt_sha_hex};
        const size_t verify_sizes[3] = {record->rgb565_size, wav_bytes, (size_t)metadata_length};
        for (size_t i = 0; i < 3; ++i) {
            uint8_t read_sha[MP_STORAGE_SHA256_BYTES];
            size_t read_size = 0;
            if (!sha256_file(verify_paths[i], read_sha, &read_size) || read_size != verify_sizes[i]) {
                failed_stage = "verify_readback";
                stage_result = ESP_FAIL;
                break;
            }
            char read_hex[MP_STORAGE_SHA256_BYTES * 2 + 1];
            format_sha_hex(read_sha, read_hex);
            if (strcmp(read_hex, verify_hashes[i]) != 0) {
                failed_stage = "verify_sha256";
                stage_result = ESP_FAIL;
                break;
            }
            ESP_LOGI(kTag, "[SD] verify=ESP_OK path=%s bytes=%u sha256=%s", verify_paths[i],
                     (unsigned)read_size, read_hex);
        }
    }

    if (stage_result != ESP_OK) {
        /* Remove any files this call published; never touch other records. */
        for (size_t i = 0; i < committed_count; ++i) {
            remove(committed_paths[i]);
        }
        remove(result->rgb565_path);
        remove(result->wav_path);
        remove(result->txt_path);
        snprintf(tmp_path, sizeof(tmp_path), "%s.tmp", result->rgb565_path);
        remove(tmp_path);
        snprintf(tmp_path, sizeof(tmp_path), "%s.tmp", result->wav_path);
        remove(tmp_path);
        snprintf(tmp_path, sizeof(tmp_path), "%s.tmp", result->txt_path);
        remove(tmp_path);
        result->save_elapsed_us = (uint32_t)(esp_timer_get_time() - started_us);
        ESP_LOGE(kTag,
                 "[SD] save=failed stage=%s error=%s index=%06lu elapsed_us=%u rolled_back=true",
                 failed_stage, esp_err_to_name(stage_result), (unsigned long)index,
                 (unsigned)result->save_elapsed_us);
        return stage_result;
    }

    uint64_t free_after = 0;
    (void)esp_vfs_fat_info(MP_STORAGE_MOUNT_POINT, &total_bytes, &free_after);
    result->free_bytes_after = free_after;
    result->save_elapsed_us = (uint32_t)(esp_timer_get_time() - started_us);
    ESP_LOGI(kTag,
             "[SD] save=ESP_OK index=%06lu session=%lu rgb565_bytes=%u wav_bytes=%u txt_bytes=%d "
             "free_after=%llu elapsed_us=%u rgb565=%s wav=%s txt=%s",
             (unsigned long)index, (unsigned long)record->session_id, (unsigned)record->rgb565_size,
             (unsigned)wav_bytes, metadata_length, (unsigned long long)free_after,
             (unsigned)result->save_elapsed_us, result->rgb565_path, result->wav_path,
             result->txt_path);
    return ESP_OK;
}

esp_err_t mp_storage_unmount(void)
{
    if (!s_mounted || s_card == NULL) {
        return ESP_OK;
    }
    const esp_err_t result = esp_vfs_fat_sdcard_unmount(MP_STORAGE_MOUNT_POINT, s_card);
    s_card = NULL;
    s_mounted = false;
    return result;
}

static bool sha_hex_matches(const uint8_t sha[MP_STORAGE_SHA256_BYTES], const char *hex)
{
    char text[MP_STORAGE_SHA256_BYTES * 2 + 1];
    format_sha_hex(sha, text);
    return strcmp(text, hex) == 0;
}

static bool ensure_parent_directory(const char *path)
{
    char dir[112];
    snprintf(dir, sizeof(dir), "%s", path);
    char *slash = strrchr(dir, '/');
    if (slash == NULL) {
        return false;
    }
    *slash = '\0';
    if (strncmp(dir, MP_STORAGE_ROOT_DIR, strlen(MP_STORAGE_ROOT_DIR)) != 0) {
        ESP_LOGE(kTag, "[SD] error=export_path_outside_root path=%s", path);
        return false;
    }
    if (!ensure_root_directory()) {
        return false;
    }
    if (mkdir(dir, 0775) != 0 && errno != EEXIST) {
        ESP_LOGE(kTag, "[SD] error=mkdir_failed path=%s errno=%d", dir, errno);
        return false;
    }
    return true;
}

esp_err_t mp_storage_export_partition_to_file(const char *partition_label, const char *dest_path,
                                              size_t expected_bytes, const char *expected_sha256_hex)
{
    static uint8_t s_export_buffer[4096];
    if (partition_label == NULL || dest_path == NULL || expected_sha256_hex == NULL) {
        return ESP_ERR_INVALID_ARG;
    }
    if (!s_mounted) {
        const esp_err_t mount_result = mp_storage_mount();
        if (mount_result != ESP_OK) {
            return mount_result;
        }
    }
    if (!ensure_parent_directory(dest_path)) {
        return ESP_FAIL;
    }

    uint8_t existing_sha[MP_STORAGE_SHA256_BYTES];
    size_t existing_size = 0;
    if (sha256_file(dest_path, existing_sha, &existing_size) && existing_size == expected_bytes &&
        sha_hex_matches(existing_sha, expected_sha256_hex)) {
        ESP_LOGI(kTag, "[SD] model_file=present path=%s bytes=%u sha256=%s", dest_path,
                 (unsigned)existing_size, expected_sha256_hex);
        return ESP_OK;
    }

    const esp_partition_t *partition =
        esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_ANY, partition_label);
    if (partition == NULL || partition->size < expected_bytes) {
        ESP_LOGE(kTag, "[SD] model_export=failed reason=partition_unavailable label=%s", partition_label);
        return ESP_ERR_NOT_FOUND;
    }

    char tmp_path[128];
    snprintf(tmp_path, sizeof(tmp_path), "%s.tmp", dest_path);
    FILE *file = fopen(tmp_path, "wb");
    if (file == NULL) {
        ESP_LOGE(kTag, "[SD] model_export=failed stage=open path=%s errno=%d", tmp_path, errno);
        return ESP_FAIL;
    }
    mbedtls_sha256_context context;
    mbedtls_sha256_init(&context);
    bool ok = mbedtls_sha256_starts(&context, 0) == 0;
    size_t done = 0;
    while (ok && done < expected_bytes) {
        const size_t chunk = expected_bytes - done < sizeof(s_export_buffer)
                                 ? expected_bytes - done
                                 : sizeof(s_export_buffer);
        const esp_err_t read_result = esp_partition_read(partition, done, s_export_buffer, chunk);
        if (read_result != ESP_OK) {
            ESP_LOGE(kTag, "[SD] model_export=failed stage=partition_read offset=%u error=%s",
                     (unsigned)done, esp_err_to_name(read_result));
            ok = false;
            break;
        }
        if (fwrite(s_export_buffer, 1, chunk, file) != chunk ||
            mbedtls_sha256_update(&context, s_export_buffer, chunk) != 0) {
            ok = false;
            break;
        }
        done += chunk;
    }
    if (ok && fflush(file) != 0) {
        ok = false;
    }
    uint8_t sha[MP_STORAGE_SHA256_BYTES] = {0};
    if (ok) {
        const int fd = fileno(file);
        if (fd >= 0) {
            (void)fsync(fd);
        }
        ok = mbedtls_sha256_finish(&context, sha) == 0;
    }
    mbedtls_sha256_free(&context);
    if (fclose(file) != 0) {
        ok = false;
    }
    if (!ok || !sha_hex_matches(sha, expected_sha256_hex)) {
        ESP_LOGE(kTag, "[SD] model_export=failed stage=write_or_hash path=%s", tmp_path);
        remove(tmp_path);
        return ESP_FAIL;
    }
    uint8_t readback_sha[MP_STORAGE_SHA256_BYTES];
    size_t readback_size = 0;
    if (!sha256_file(tmp_path, readback_sha, &readback_size) || readback_size != expected_bytes ||
        memcmp(readback_sha, sha, MP_STORAGE_SHA256_BYTES) != 0) {
        ESP_LOGE(kTag, "[SD] model_export=failed stage=verify path=%s", tmp_path);
        remove(tmp_path);
        return ESP_FAIL;
    }
    if (rename(tmp_path, dest_path) != 0) {
        ESP_LOGE(kTag, "[SD] model_export=failed stage=rename errno=%d", errno);
        remove(tmp_path);
        return ESP_FAIL;
    }
    ESP_LOGI(kTag, "[SD] model_export=ESP_OK partition=%s path=%s bytes=%u sha256=%s", partition_label,
             dest_path, (unsigned)expected_bytes, expected_sha256_hex);
    return ESP_OK;
}
