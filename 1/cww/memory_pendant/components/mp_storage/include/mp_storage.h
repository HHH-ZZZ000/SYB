#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

#define MP_STORAGE_MOUNT_POINT "/sdcard"
#define MP_STORAGE_ROOT_DIR "/sdcard/memory_pendant"
#define MP_STORAGE_RECORD_FMT "memory_%06lu"
#define MP_STORAGE_SHA256_BYTES 32U

typedef struct {
    uint32_t record_index;
    uint64_t total_bytes;
    uint64_t free_bytes_before;
    uint64_t free_bytes_after;
    uint32_t save_elapsed_us;
    char rgb565_path[80];
    char wav_path[80];
    char txt_path[80];
    char rgb565_sha256[MP_STORAGE_SHA256_BYTES * 2 + 1];
    char wav_sha256[MP_STORAGE_SHA256_BYTES * 2 + 1];
    char pcm_sha256[MP_STORAGE_SHA256_BYTES * 2 + 1];
} mp_storage_result_t;

typedef struct {
    uint32_t session_id;
    uint32_t capture_id;
    int64_t capture_requested_us;
    int64_t capture_frame_us;
    int64_t capture_elapsed_us;
    uint32_t capture_stale_frames;
    const uint8_t *capture_sha256;
    const char *label;
    float confidence;
    float second_confidence;
    int64_t preprocess_us;
    int64_t model_us;
    int64_t postprocess_us;
    int64_t infer_elapsed_us;
    int64_t record_wall_us;
    uint32_t record_samples;
    uint32_t record_rms;
    uint32_t record_peak;
    const uint8_t *record_sha256;
    const uint8_t *rgb565;
    size_t rgb565_size;
    const uint8_t *pcm;
    size_t pcm_size;
    int64_t uptime_us;
} mp_storage_record_t;

/* Mounts the existing FAT filesystem read/write at /sdcard; never formats. */
esp_err_t mp_storage_mount(void);
bool mp_storage_is_mounted(void);
esp_err_t mp_storage_fs_info(uint64_t *total_bytes, uint64_t *free_bytes);

/*
 * Writes memory_NNNNNN.rgb565, .wav and .txt (commit marker, written last)
 * inside /sdcard/memory_pendant only. Each file is written to a .tmp name,
 * fsync'ed, read-back hash verified and atomically renamed. On failure only
 * files created by this call are removed.
 */
esp_err_t mp_storage_save_record(const mp_storage_record_t *record, mp_storage_result_t *result);

esp_err_t mp_storage_unmount(void);

/* Storage study helper: copies a flash data partition into a file under
 * /sdcard/memory_pendant, verifies its SHA-256 and reuses an existing valid
 * file. Only writes inside memory_pendant. */
esp_err_t mp_storage_export_partition_to_file(const char *partition_label, const char *dest_path,
                                              size_t expected_bytes,
                                              const char *expected_sha256_hex);

#ifdef __cplusplus
}
#endif
