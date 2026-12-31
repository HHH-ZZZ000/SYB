#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

#define MP_RECORD_SAMPLE_RATE 16000U
#define MP_RECORD_CHANNELS 1U
#define MP_RECORD_BITS_PER_SAMPLE 16U
#define MP_RECORD_TARGET_SECONDS 10U
#define MP_RECORD_PCM_BYTES \
    (MP_RECORD_SAMPLE_RATE * MP_RECORD_TARGET_SECONDS * (MP_RECORD_BITS_PER_SAMPLE / 8U) * MP_RECORD_CHANNELS)
#define MP_RECORD_SHA256_BYTES 32U

typedef struct {
    esp_err_t result;
    uint32_t sessions;
    uint32_t samples;
    uint32_t bytes;
    int64_t requested_us;
    int64_t elapsed_us;
    uint32_t rms;
    uint32_t peak;
    uint32_t nonzero_samples;
    uint32_t read_errors;
    uint32_t timeouts;
    uint8_t sha256[MP_RECORD_SHA256_BYTES];
} mp_record_info_t;

/* Initializes the single I2S microphone owner and the PSRAM PCM buffer. */
esp_err_t mp_recorder_start(void);

/*
 * Records exactly `seconds` of 16 kHz mono PCM into the owned PSRAM buffer.
 * The call is synchronous and must be the only microphone reader while active.
 */
esp_err_t mp_recorder_record(uint32_t session_id, uint32_t seconds, mp_record_info_t *info);

/* Borrows the last successful recording until the next record/stop. */
esp_err_t mp_recorder_get_pcm(const uint8_t **data, size_t *size_bytes);

bool mp_recorder_is_ready(void);
uint32_t mp_recorder_session_count(void);

/*
 * Shared microphone stream for the voice front-end (AFE feed). Must never be
 * called while mp_recorder_record() is running; the caller arbitrates
 * exclusivity (mp_voice suspends its feed before any recording starts).
 */
esp_err_t mp_recorder_read_mic(int16_t *samples, size_t sample_count, uint32_t timeout_ms);

/* Re-enables the RX channel to discard DMA data captured while paused. */
esp_err_t mp_recorder_flush_mic(void);

/* Releases the I2S channel and PCM buffer. */
esp_err_t mp_recorder_stop(void);

#ifdef __cplusplus
}
#endif
