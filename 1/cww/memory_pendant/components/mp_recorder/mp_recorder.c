#include "mp_recorder.h"

#include <inttypes.h>
#include <string.h>

#include "driver/gpio.h"
#include "driver/i2s_std.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "mbedtls/sha256.h"

#define MP_RECORDER_I2S_PORT I2S_NUM_1
#define MP_RECORDER_MIC_BCLK GPIO_NUM_41
#define MP_RECORDER_MIC_WS GPIO_NUM_42
#define MP_RECORDER_MIC_DIN GPIO_NUM_2
#define MP_RECORDER_CHUNK_SAMPLES 320U /* 20 ms at 16 kHz, one full DMA buffer */
#define MP_RECORDER_READ_TIMEOUT_MS 500
#define MP_RECORDER_MAX_CONSECUTIVE_ERRORS 5U

static const char *kTag = "mp_recorder";

typedef struct {
    i2s_chan_handle_t rx;
    int16_t *pcm;
    bool started;
    bool pcm_valid;
    uint32_t session_count;
} mp_recorder_context_t;

static mp_recorder_context_t s_recorder;
/* Staging for the shared voice stream: always refilled in whole DMA buffers. */
static int16_t s_mic_stage[MP_RECORDER_CHUNK_SAMPLES];
static size_t s_mic_stage_pos = MP_RECORDER_CHUNK_SAMPLES;

static esp_err_t init_i2s(void)
{
    if (s_recorder.rx != NULL) {
        return ESP_OK;
    }
    i2s_chan_config_t chan_cfg = I2S_CHANNEL_DEFAULT_CONFIG(MP_RECORDER_I2S_PORT, I2S_ROLE_MASTER);
    /* One DMA buffer holds exactly one read chunk (320 frames x 32-bit slot),
     * so every i2s_channel_read() consumes a whole buffer and never straddles
     * two buffers, which otherwise produces partial-read timeouts. */
    chan_cfg.dma_desc_num = 6;
    chan_cfg.dma_frame_num = MP_RECORDER_CHUNK_SAMPLES;
    esp_err_t result = i2s_new_channel(&chan_cfg, NULL, &s_recorder.rx);
    if (result != ESP_OK) {
        s_recorder.rx = NULL;
        return result;
    }
    i2s_std_config_t std_cfg = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(MP_RECORD_SAMPLE_RATE),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(32, I2S_SLOT_MODE_MONO),
        .gpio_cfg = {
            .mclk = GPIO_NUM_NC,
            .bclk = MP_RECORDER_MIC_BCLK,
            .ws = MP_RECORDER_MIC_WS,
            .dout = GPIO_NUM_NC,
            .din = MP_RECORDER_MIC_DIN,
            .invert_flags = {
                .mclk_inv = false,
                .bclk_inv = false,
                .ws_inv = false,
            },
        },
    };
    std_cfg.slot_cfg.slot_mask = I2S_STD_SLOT_LEFT;
    result = i2s_channel_init_std_mode(s_recorder.rx, &std_cfg);
    if (result == ESP_OK) {
        result = i2s_channel_enable(s_recorder.rx);
    }
    if (result != ESP_OK) {
        if (s_recorder.rx != NULL) {
            i2s_del_channel(s_recorder.rx);
            s_recorder.rx = NULL;
        }
        return result;
    }
    ESP_LOGI(kTag,
             "[REC] i2s_init=ESP_OK port=%d rate=%u bits=16 channel=left "
             "bclk=%d ws=%d din=%d slot_bits=32 shift=14",
             (int)MP_RECORDER_I2S_PORT, MP_RECORD_SAMPLE_RATE, (int)MP_RECORDER_MIC_BCLK,
             (int)MP_RECORDER_MIC_WS, (int)MP_RECORDER_MIC_DIN);
    return ESP_OK;
}

esp_err_t mp_recorder_start(void)
{
    if (s_recorder.started) {
        return ESP_OK;
    }
    if (s_recorder.pcm == NULL) {
        s_recorder.pcm = (int16_t *)heap_caps_malloc(MP_RECORD_PCM_BYTES,
                                                     MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    }
    if (s_recorder.pcm == NULL) {
        ESP_LOGE(kTag, "[REC] error=no_psram_buffer bytes=%u", MP_RECORD_PCM_BYTES);
        return ESP_ERR_NO_MEM;
    }
    const esp_err_t result = init_i2s();
    if (result != ESP_OK) {
        ESP_LOGE(kTag, "[REC] error=i2s_init_%s", esp_err_to_name(result));
        heap_caps_free(s_recorder.pcm);
        s_recorder.pcm = NULL;
        return result;
    }
    s_recorder.started = true;
    s_recorder.pcm_valid = false;
    s_mic_stage_pos = MP_RECORDER_CHUNK_SAMPLES;
    return ESP_OK;
}

static uint32_t integer_sqrt(uint64_t value)
{
    uint64_t result = 0;
    uint64_t bit = 1ULL << 62;
    while (bit > value) {
        bit >>= 2;
    }
    while (bit != 0) {
        if (value >= result + bit) {
            value -= result + bit;
            result = (result >> 1) + bit;
        } else {
            result >>= 1;
        }
        bit >>= 2;
    }
    return (uint32_t)result;
}

static void compute_sha256(const uint8_t *data, size_t size, uint8_t output[MP_RECORD_SHA256_BYTES])
{
    mbedtls_sha256_context sha;
    mbedtls_sha256_init(&sha);
    if (mbedtls_sha256_starts(&sha, 0) != 0 || mbedtls_sha256_update(&sha, data, size) != 0 ||
        mbedtls_sha256_finish(&sha, output) != 0) {
        memset(output, 0, MP_RECORD_SHA256_BYTES);
        ESP_LOGE(kTag, "[REC] sha256=failed");
    }
    mbedtls_sha256_free(&sha);
}

esp_err_t mp_recorder_record(uint32_t session_id, uint32_t seconds, mp_record_info_t *info)
{
    if (info == NULL || seconds == 0 || seconds > MP_RECORD_TARGET_SECONDS) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(info, 0, sizeof(*info));
    info->result = ESP_ERR_INVALID_STATE;
    if (!s_recorder.started) {
        const esp_err_t start_result = mp_recorder_start();
        if (start_result != ESP_OK) {
            info->result = start_result;
            return start_result;
        }
    }

    const uint32_t target_samples = MP_RECORD_SAMPLE_RATE * seconds;
    const uint32_t target_bytes = target_samples * sizeof(int16_t) * MP_RECORD_CHANNELS;
    const uint32_t target_chunks = target_samples / MP_RECORDER_CHUNK_SAMPLES;
    s_recorder.pcm_valid = false;
    s_mic_stage_pos = MP_RECORDER_CHUNK_SAMPLES;
    s_recorder.session_count++;
    info->sessions = s_recorder.session_count;
    info->requested_us = esp_timer_get_time();
    const int64_t started_us = info->requested_us;

    ESP_LOGI(kTag,
             "[REC] start=ESP_OK session=%lu target_seconds=%u target_samples=%u target_bytes=%u",
             (unsigned long)session_id, (unsigned)seconds, (unsigned)target_samples,
             (unsigned)target_bytes);

    int32_t raw32[MP_RECORDER_CHUNK_SAMPLES];
    uint32_t chunks_done = 0;
    uint32_t consecutive_errors = 0;
    esp_err_t result = ESP_OK;
    uint64_t sum_squares = 0;
    uint32_t peak = 0;
    uint32_t nonzero = 0;

    while (chunks_done < target_chunks) {
        size_t bytes_read = 0;
        const esp_err_t read_result = i2s_channel_read(
            s_recorder.rx, raw32, sizeof(raw32), &bytes_read, pdMS_TO_TICKS(MP_RECORDER_READ_TIMEOUT_MS));
        if (read_result != ESP_OK || bytes_read != sizeof(raw32)) {
            info->read_errors++;
            if (read_result == ESP_ERR_TIMEOUT) {
                info->timeouts++;
            }
            consecutive_errors++;
            ESP_LOGW(kTag,
                     "[REC] read_error session=%lu chunk=%lu result=%s bytes_read=%u consecutive=%lu",
                     (unsigned long)session_id, (unsigned long)chunks_done, esp_err_to_name(read_result),
                     (unsigned)(bytes_read), (unsigned long)consecutive_errors);
            if (consecutive_errors >= MP_RECORDER_MAX_CONSECUTIVE_ERRORS) {
                result = read_result == ESP_OK ? ESP_ERR_TIMEOUT : read_result;
                break;
            }
            continue;
        }
        consecutive_errors = 0;
        int16_t *destination = s_recorder.pcm + (size_t)chunks_done * MP_RECORDER_CHUNK_SAMPLES;
        for (size_t i = 0; i < MP_RECORDER_CHUNK_SAMPLES; ++i) {
            /* Same 32-bit slot to 16-bit conversion as the course reference. */
            const int16_t sample = (int16_t)(raw32[i] >> 14);
            destination[i] = sample;
            const int32_t magnitude = sample < 0 ? -(int32_t)sample : (int32_t)sample;
            sum_squares += (uint64_t)((int64_t)sample * (int64_t)sample);
            if ((uint32_t)magnitude > peak) {
                peak = (uint32_t)magnitude;
            }
            if (sample != 0) {
                nonzero++;
            }
        }
        chunks_done++;
    }

    info->elapsed_us = esp_timer_get_time() - started_us;
    info->result = result;
    if (result != ESP_OK) {
        info->bytes = chunks_done * MP_RECORDER_CHUNK_SAMPLES * (uint32_t)sizeof(int16_t);
        info->samples = chunks_done * MP_RECORDER_CHUNK_SAMPLES;
        ESP_LOGE(kTag,
                 "[REC] result=%s session=%lu chunks=%lu/%lu samples=%u elapsed_us=%lld read_errors=%u",
                 esp_err_to_name(result), (unsigned long)session_id, (unsigned long)chunks_done,
                 (unsigned long)target_chunks, (unsigned)info->samples, (long long)info->elapsed_us,
                 (unsigned)info->read_errors);
        return result;
    }

    info->samples = target_samples;
    info->bytes = target_bytes;
    info->peak = peak;
    info->nonzero_samples = nonzero;
    info->rms = target_samples > 0 ? integer_sqrt(sum_squares / target_samples) : 0;
    compute_sha256((const uint8_t *)s_recorder.pcm, target_bytes, info->sha256);
    s_recorder.pcm_valid = true;

    char sha_text[MP_RECORD_SHA256_BYTES * 2 + 1];
    for (size_t i = 0; i < MP_RECORD_SHA256_BYTES; ++i) {
        snprintf(&sha_text[i * 2], 3, "%02x", info->sha256[i]);
    }
    const int64_t sample_ms = (int64_t)target_samples * 1000 / MP_RECORD_SAMPLE_RATE;
    const int64_t drift_us = info->elapsed_us - sample_ms * 1000;
    ESP_LOGI(kTag,
             "[REC] result=ESP_OK session=%lu samples=%u bytes=%u wall_us=%lld sample_ms=%lld drift_us=%lld "
             "rms=%u peak=%u nonzero=%u read_errors=%u sha256=%s",
             (unsigned long)session_id, (unsigned)info->samples, (unsigned)info->bytes,
             (long long)info->elapsed_us, (long long)sample_ms, (long long)drift_us,
             (unsigned)info->rms, (unsigned)info->peak, (unsigned)info->nonzero_samples,
             (unsigned)info->read_errors, sha_text);
    return ESP_OK;
}

esp_err_t mp_recorder_get_pcm(const uint8_t **data, size_t *size_bytes)
{
    if (data == NULL || size_bytes == NULL) {
        return ESP_ERR_INVALID_ARG;
    }
    if (!s_recorder.started || !s_recorder.pcm_valid || s_recorder.pcm == NULL) {
        *data = NULL;
        *size_bytes = 0;
        return ESP_ERR_INVALID_STATE;
    }
    *data = (const uint8_t *)s_recorder.pcm;
    *size_bytes = MP_RECORD_PCM_BYTES;
    return ESP_OK;
}

bool mp_recorder_is_ready(void)
{
    return s_recorder.started && s_recorder.rx != NULL;
}

static esp_err_t mic_fill_stage(uint32_t timeout_ms)
{
    if (s_mic_stage_pos < MP_RECORDER_CHUNK_SAMPLES) {
        return ESP_OK;
    }
    int32_t raw32[MP_RECORDER_CHUNK_SAMPLES];
    size_t bytes_read = 0;
    const esp_err_t result =
        i2s_channel_read(s_recorder.rx, raw32, sizeof(raw32), &bytes_read, pdMS_TO_TICKS(timeout_ms));
    if (result != ESP_OK) {
        return result;
    }
    if (bytes_read != sizeof(raw32)) {
        return ESP_ERR_TIMEOUT;
    }
    for (size_t i = 0; i < MP_RECORDER_CHUNK_SAMPLES; ++i) {
        s_mic_stage[i] = (int16_t)(raw32[i] >> 14);
    }
    s_mic_stage_pos = 0;
    return ESP_OK;
}

esp_err_t mp_recorder_read_mic(int16_t *samples, size_t sample_count, uint32_t timeout_ms)
{
    if (samples == NULL) {
        return ESP_ERR_INVALID_ARG;
    }
    if (!s_recorder.started || s_recorder.rx == NULL) {
        return ESP_ERR_INVALID_STATE;
    }
    const uint32_t effective_timeout = timeout_ms == 0 ? 1000U : timeout_ms;
    size_t done = 0;
    while (done < sample_count) {
        if (s_mic_stage_pos >= MP_RECORDER_CHUNK_SAMPLES) {
            const esp_err_t fill_result = mic_fill_stage(effective_timeout);
            if (fill_result != ESP_OK) {
                return fill_result;
            }
        }
        const size_t available = MP_RECORDER_CHUNK_SAMPLES - s_mic_stage_pos;
        const size_t take = sample_count - done < available ? sample_count - done : available;
        memcpy(samples + done, &s_mic_stage[s_mic_stage_pos], take * sizeof(int16_t));
        s_mic_stage_pos += take;
        done += take;
    }
    return ESP_OK;
}

esp_err_t mp_recorder_flush_mic(void)
{
    if (!s_recorder.started || s_recorder.rx == NULL) {
        return ESP_ERR_INVALID_STATE;
    }
    i2s_channel_disable(s_recorder.rx);
    s_mic_stage_pos = MP_RECORDER_CHUNK_SAMPLES;
    return i2s_channel_enable(s_recorder.rx);
}

uint32_t mp_recorder_session_count(void)
{
    return s_recorder.session_count;
}

esp_err_t mp_recorder_stop(void)
{
    esp_err_t result = ESP_OK;
    if (s_recorder.rx != NULL) {
        i2s_channel_disable(s_recorder.rx);
        result = i2s_del_channel(s_recorder.rx);
        s_recorder.rx = NULL;
    }
    if (s_recorder.pcm != NULL) {
        heap_caps_free(s_recorder.pcm);
        s_recorder.pcm = NULL;
    }
    s_recorder.started = false;
    s_recorder.pcm_valid = false;
    return result;
}
