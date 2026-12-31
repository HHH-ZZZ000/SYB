#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    MP_VOICE_EVENT_WAKE = 0,
    MP_VOICE_EVENT_COMMAND,
    MP_VOICE_EVENT_ERROR,
} mp_voice_event_t;

/* Callback runs in the voice detect task; return ESP_OK only if the event was
 * accepted by the controller, otherwise the voice task resets its own state. */
typedef esp_err_t (*mp_voice_event_cb_t)(mp_voice_event_t event, int command_id,
                                         const char *phrase, void *ctx);

typedef struct {
    bool started;
    bool enabled;
    uint32_t wake_count;
    uint32_t command_count;
    uint32_t multinet_timeout_count;
    uint32_t feed_chunks;
    uint32_t feed_errors;
    uint32_t fetch_results;
    int feed_chunk_samples;
    int feed_channels;
    int fetch_chunk_samples;
} mp_voice_status_t;

/*
 * Initializes AFE (WakeNet "Hi ESP" + VAD) and MultiNet7, injects the custom
 * Chinese command list at runtime and starts the shared-mic feed/detect tasks.
 * Starts suspended; the caller enables it when the flow enters IDLE/LISTENING.
 */
esp_err_t mp_voice_start(mp_voice_event_cb_t callback, void *ctx);

/* active=true for flow states IDLE/LISTENING; false suspends mic access so the
 * recorder has exclusive use of the I2S channel during the memory flow. */
void mp_voice_set_enabled(bool active);
bool mp_voice_is_enabled(void);
bool mp_voice_is_ready(void);
void mp_voice_get_status(mp_voice_status_t *status);

#ifdef __cplusplus
}
#endif
