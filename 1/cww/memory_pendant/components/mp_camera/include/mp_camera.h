#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

#define MP_CAMERA_WIDTH 240U
#define MP_CAMERA_HEIGHT 240U
#define MP_CAMERA_SNAPSHOT_BYTES (MP_CAMERA_WIDTH * MP_CAMERA_HEIGHT * 2U)
#define MP_CAMERA_SHA256_BYTES 32U

typedef struct {
    uint32_t session_id;
    uint32_t capture_id;
    int64_t requested_us;
    int64_t frame_timestamp_us;
    int64_t elapsed_us;
    uint32_t stale_frames;
    uint32_t recovery_count;
    esp_err_t recovery_result;
    uint8_t sha256[MP_CAMERA_SHA256_BYTES];
} mp_camera_capture_info_t;

/* Starts the sole camera-owner task. Hardware probing happens in that task. */
esp_err_t mp_camera_start(void);

/*
 * Captures a fresh frame. The call is serialized and bounded by four driver
 * frame waits plus one same-task recovery attempt. On failure the original
 * capture error is returned even when recovery succeeds.
 */
esp_err_t mp_camera_capture(uint32_t session_id, mp_camera_capture_info_t *info);

/* Explicit lifecycle test/restart; deinit/reinit still runs only in the owner task. */
esp_err_t mp_camera_restart(uint32_t session_id);

/*
 * Borrows the application-owned snapshot until the next capture/restart/stop.
 * The byte stream is the camera's native big-endian RGB565 byte order.
 */
esp_err_t mp_camera_get_snapshot(const uint8_t **data, size_t *size_bytes);

bool mp_camera_is_ready(void);

/* Invalidates the snapshot, deinitializes the driver and releases module resources. */
esp_err_t mp_camera_stop(void);

#ifdef __cplusplus
}
#endif
