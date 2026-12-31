#include "mp_camera.h"

#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#include "bsp/esp32_s3_eye.h"
#include "esp_camera.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "mbedtls/sha256.h"

#define MP_CAMERA_TASK_STACK_SIZE 6144U
#define MP_CAMERA_TASK_PRIORITY 5U
#define MP_CAMERA_MAX_FRAME_ATTEMPTS 4U

typedef enum {
    MP_CAMERA_REQUEST_INIT,
    MP_CAMERA_REQUEST_CAPTURE,
    MP_CAMERA_REQUEST_RESTART,
    MP_CAMERA_REQUEST_STOP,
} mp_camera_request_type_t;

typedef struct {
    mp_camera_request_type_t type;
    uint32_t session_id;
    int64_t requested_us;
} mp_camera_request_t;

typedef struct {
    esp_err_t result;
    mp_camera_capture_info_t info;
} mp_camera_response_t;

typedef struct {
    QueueHandle_t requests;
    QueueHandle_t responses;
    SemaphoreHandle_t api_lock;
    TaskHandle_t task;
    uint8_t *snapshot;
    bool snapshot_valid;
    bool driver_initialized;
    bool started;
    uint32_t capture_count;
    uint32_t recovery_count;
} mp_camera_context_t;

static mp_camera_context_t s_camera;
static const char *kTag = "mp_camera";

static int64_t frame_timestamp_us(const camera_fb_t *fb)
{
    return (int64_t)fb->timestamp.tv_sec * 1000000LL + (int64_t)fb->timestamp.tv_usec;
}

static camera_config_t make_camera_config(void)
{
    camera_config_t config = {0};
    config.pin_pwdn = -1;
    config.pin_reset = BSP_CAMERA_RST;
    config.pin_xclk = BSP_CAMERA_GPIO_XCLK;
    config.pin_sccb_sda = BSP_I2C_SDA;
    config.pin_sccb_scl = BSP_I2C_SCL;
    config.pin_d7 = BSP_CAMERA_D7;
    config.pin_d6 = BSP_CAMERA_D6;
    config.pin_d5 = BSP_CAMERA_D5;
    config.pin_d4 = BSP_CAMERA_D4;
    config.pin_d3 = BSP_CAMERA_D3;
    config.pin_d2 = BSP_CAMERA_D2;
    config.pin_d1 = BSP_CAMERA_D1;
    config.pin_d0 = BSP_CAMERA_D0;
    config.pin_vsync = BSP_CAMERA_VSYNC;
    config.pin_href = BSP_CAMERA_HSYNC;
    config.pin_pclk = BSP_CAMERA_PCLK;
    config.xclk_freq_hz = BSP_CAMERA_XCLK_CLOCK_MHZ * 1000000;
    config.ledc_timer = LEDC_TIMER_1;
    config.ledc_channel = LEDC_CHANNEL_1;
    config.pixel_format = PIXFORMAT_RGB565;
    config.frame_size = FRAMESIZE_240X240;
    config.jpeg_quality = 12;
    config.fb_count = 2;
    config.fb_location = CAMERA_FB_IN_PSRAM;
    config.grab_mode = CAMERA_GRAB_LATEST;
    config.sccb_i2c_port = 0;
    config.jpeg_buffer_size = 0;
    return config;
}

static esp_err_t initialize_sensor_orientation(void)
{
    sensor_t *sensor = esp_camera_sensor_get();
    if (sensor == NULL) {
        return ESP_ERR_INVALID_STATE;
    }
    /* Match the teacher's S3-EYE defaults: vflip=1, hmirror=0. */
    if (sensor->set_vflip(sensor, 1) != 0 || sensor->set_hmirror(sensor, 0) != 0) {
        return ESP_FAIL;
    }
    ESP_LOGI(kTag, "[CAMERA] sensor_pid=0x%02x vflip=1 hmirror=0", sensor->id.PID);
    return ESP_OK;
}

static esp_err_t initialize_driver(void)
{
    if (s_camera.driver_initialized) {
        return ESP_OK;
    }
    const camera_config_t config = make_camera_config();
    esp_err_t result = esp_camera_init(&config);
    if (result == ESP_OK) {
        result = esp_camera_set_psram_mode(true);
    }
    if (result == ESP_OK) {
        result = initialize_sensor_orientation();
    }
    if (result != ESP_OK) {
        const esp_err_t cleanup_result = esp_camera_deinit();
        if (cleanup_result != ESP_OK) {
            ESP_LOGE(kTag, "[CAMERA_RECOVERY] init_cleanup=%s", esp_err_to_name(cleanup_result));
        }
        s_camera.driver_initialized = false;
        ESP_LOGE(kTag, "[CAMERA] init=%s", esp_err_to_name(result));
        return result;
    }
    s_camera.driver_initialized = true;
    ESP_LOGI(kTag,
             "[CAMERA] init=ESP_OK width=%u height=%u format=RGB565 byte_order=big-endian "
             "fb_count=2 fb_location=PSRAM grab=LATEST",
             MP_CAMERA_WIDTH, MP_CAMERA_HEIGHT);
    return ESP_OK;
}

static esp_err_t recover_driver(const char *reason, uint32_t session_id)
{
    /* Called only by the owner task, and never while a driver frame is borrowed. */
    s_camera.snapshot_valid = false;
    esp_err_t deinit_result = ESP_OK;
    if (s_camera.driver_initialized) {
        esp_camera_return_all();
        deinit_result = esp_camera_deinit();
        s_camera.driver_initialized = false;
    }
    const esp_err_t init_result = initialize_driver();
    s_camera.recovery_count++;
    ESP_LOGW(kTag,
             "[CAMERA_RECOVERY] session=%lu reason=%s deinit=%s init=%s recovery_count=%lu",
             (unsigned long)session_id, reason, esp_err_to_name(deinit_result),
             esp_err_to_name(init_result), (unsigned long)s_camera.recovery_count);
    if (deinit_result != ESP_OK) {
        return deinit_result;
    }
    return init_result;
}

static void sha256_snapshot(uint8_t output[MP_CAMERA_SHA256_BYTES])
{
    mbedtls_sha256_context sha;
    mbedtls_sha256_init(&sha);
    if (mbedtls_sha256_starts(&sha, 0) != 0 ||
        mbedtls_sha256_update(&sha, s_camera.snapshot, MP_CAMERA_SNAPSHOT_BYTES) != 0 ||
        mbedtls_sha256_finish(&sha, output) != 0) {
        memset(output, 0, MP_CAMERA_SHA256_BYTES);
        ESP_LOGE(kTag, "[CAMERA] sha256=failed");
    }
    mbedtls_sha256_free(&sha);
}

static esp_err_t capture_frame(mp_camera_request_t *request, mp_camera_response_t *response)
{
    mp_camera_capture_info_t *info = &response->info;
    memset(info, 0, sizeof(*info));
    info->session_id = request->session_id;
    info->requested_us = request->requested_us;
    info->capture_id = ++s_camera.capture_count;
    info->recovery_result = ESP_OK;
    s_camera.snapshot_valid = false;
    const int64_t started_us = esp_timer_get_time();

    esp_err_t result = initialize_driver();
    if (result != ESP_OK) {
        info->recovery_result = result;
        info->recovery_count = s_camera.recovery_count;
        info->elapsed_us = esp_timer_get_time() - started_us;
        return result;
    }

    for (uint32_t attempt = 0; attempt < MP_CAMERA_MAX_FRAME_ATTEMPTS; ++attempt) {
        camera_fb_t *fb = esp_camera_fb_get();
        if (fb == NULL) {
            result = ESP_ERR_TIMEOUT;
            ESP_LOGE(kTag, "[CAMERA] capture_id=%lu fb_get=ESP_ERR_TIMEOUT attempt=%lu",
                     (unsigned long)info->capture_id, (unsigned long)(attempt + 1));
            break;
        }

        const int64_t timestamp_us = frame_timestamp_us(fb);
        const size_t frame_size = fb->len;
        const size_t frame_width = fb->width;
        const size_t frame_height = fb->height;
        const pixformat_t frame_format = fb->format;
        const bool buffer_valid = fb->buf != NULL;

        if (timestamp_us < request->requested_us) {
            info->stale_frames++;
            ESP_LOGW(kTag,
                     "[CAMERA] capture_id=%lu stale_frame=%lu requested_us=%lld frame_us=%lld",
                     (unsigned long)info->capture_id, (unsigned long)info->stale_frames,
                     (long long)request->requested_us, (long long)timestamp_us);
            esp_camera_fb_return(fb);
            result = ESP_ERR_TIMEOUT;
            continue;
        }
        if (!buffer_valid || frame_width != MP_CAMERA_WIDTH || frame_height != MP_CAMERA_HEIGHT ||
            frame_format != PIXFORMAT_RGB565 || frame_size != MP_CAMERA_SNAPSHOT_BYTES) {
            result = frame_format != PIXFORMAT_RGB565 ? ESP_ERR_NOT_SUPPORTED : ESP_ERR_INVALID_SIZE;
            ESP_LOGE(kTag,
                     "[CAMERA] capture_id=%lu invalid_frame buf_valid=%d width=%u height=%u "
                     "format=%d bytes=%u expected=%u",
                     (unsigned long)info->capture_id, buffer_valid, (unsigned)frame_width,
                     (unsigned)frame_height, (int)frame_format, (unsigned)frame_size,
                     MP_CAMERA_SNAPSHOT_BYTES);
            esp_camera_fb_return(fb);
            break;
        }

        /* Copy and validate all metadata before returning the driver-owned frame. */
        memcpy(s_camera.snapshot, fb->buf, MP_CAMERA_SNAPSHOT_BYTES);
        info->frame_timestamp_us = timestamp_us;
        esp_camera_fb_return(fb);
        /* fb and fb->buf are never accessed after this point. */
        sha256_snapshot(info->sha256);
        s_camera.snapshot_valid = true;
        result = ESP_OK;
        break;
    }

    if (result != ESP_OK) {
        info->recovery_result = recover_driver("capture_failed", request->session_id);
    }
    /* Report the cumulative owner-task recovery count for both outcomes. */
    info->recovery_count = s_camera.recovery_count;
    info->elapsed_us = esp_timer_get_time() - started_us;
    if (result == ESP_OK) {
        ESP_LOGI(kTag,
                 "[CAMERA] capture=ESP_OK session=%lu capture_id=%lu bytes=%u "
                 "requested_us=%lld frame_us=%lld stale_frames=%lu elapsed_us=%lld",
                 (unsigned long)request->session_id, (unsigned long)info->capture_id,
                 MP_CAMERA_SNAPSHOT_BYTES, (long long)info->requested_us,
                 (long long)info->frame_timestamp_us, (unsigned long)info->stale_frames,
                 (long long)info->elapsed_us);
    } else {
        ESP_LOGE(kTag,
                 "[CAMERA] capture=%s session=%lu capture_id=%lu recovery=%s elapsed_us=%lld",
                 esp_err_to_name(result), (unsigned long)request->session_id,
                 (unsigned long)info->capture_id, esp_err_to_name(info->recovery_result),
                 (long long)info->elapsed_us);
    }
    return result;
}

static void camera_owner_task(void *argument)
{
    (void)argument;
    bool running = true;
    ESP_LOGI(kTag, "[CAMERA] owner_task=ready single_driver_writer=true");
    while (running) {
        mp_camera_request_t request;
        if (xQueueReceive(s_camera.requests, &request, portMAX_DELAY) != pdPASS) {
            continue;
        }
        mp_camera_response_t response = {.result = ESP_OK, .info = {0}};
        switch (request.type) {
        case MP_CAMERA_REQUEST_INIT:
            response.result = initialize_driver();
            break;
        case MP_CAMERA_REQUEST_CAPTURE:
            response.result = capture_frame(&request, &response);
            break;
        case MP_CAMERA_REQUEST_RESTART:
            response.result = recover_driver("explicit_restart", request.session_id);
            break;
        case MP_CAMERA_REQUEST_STOP:
            s_camera.snapshot_valid = false;
            if (s_camera.driver_initialized) {
                esp_camera_return_all();
                response.result = esp_camera_deinit();
                s_camera.driver_initialized = false;
            }
            running = false;
            break;
        default:
            response.result = ESP_ERR_INVALID_ARG;
            break;
        }
        if (!running) {
            /* No context writes after the final response: the caller may then restart safely. */
            s_camera.task = NULL;
        }
        (void)xQueueSend(s_camera.responses, &response, portMAX_DELAY);
    }
    vTaskDelete(NULL);
}

static esp_err_t send_request(mp_camera_request_t *request, mp_camera_response_t *response)
{
    if (xSemaphoreTake(s_camera.api_lock, portMAX_DELAY) != pdPASS) {
        return ESP_ERR_TIMEOUT;
    }
    esp_err_t result = xQueueSend(s_camera.requests, request, pdMS_TO_TICKS(1000)) == pdPASS
                           ? ESP_OK
                           : ESP_ERR_TIMEOUT;
    if (result == ESP_OK && xQueueReceive(s_camera.responses, response, portMAX_DELAY) != pdPASS) {
        result = ESP_ERR_TIMEOUT;
    }
    xSemaphoreGive(s_camera.api_lock);
    return result;
}

esp_err_t mp_camera_start(void)
{
    if (s_camera.started) {
        return ESP_ERR_INVALID_STATE;
    }
    memset(&s_camera, 0, sizeof(s_camera));
    s_camera.snapshot = heap_caps_malloc(MP_CAMERA_SNAPSHOT_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    s_camera.requests = xQueueCreate(2, sizeof(mp_camera_request_t));
    s_camera.responses = xQueueCreate(1, sizeof(mp_camera_response_t));
    s_camera.api_lock = xSemaphoreCreateMutex();
    if (s_camera.snapshot == NULL || s_camera.requests == NULL || s_camera.responses == NULL ||
        s_camera.api_lock == NULL) {
        mp_camera_stop();
        return ESP_ERR_NO_MEM;
    }
    s_camera.started = true;
    if (xTaskCreate(camera_owner_task, "mp_camera", MP_CAMERA_TASK_STACK_SIZE, NULL,
                    MP_CAMERA_TASK_PRIORITY, &s_camera.task) != pdPASS) {
        mp_camera_stop();
        return ESP_ERR_NO_MEM;
    }

    mp_camera_request_t request = {
        .type = MP_CAMERA_REQUEST_INIT,
        .session_id = 0,
        .requested_us = esp_timer_get_time(),
    };
    mp_camera_response_t response;
    const esp_err_t transport_result = send_request(&request, &response);
    if (transport_result != ESP_OK) {
        ESP_LOGE(kTag, "[CAMERA] init_transport=%s", esp_err_to_name(transport_result));
        mp_camera_stop();
        return transport_result;
    }
    /* The owner remains available so a later capture can retry a failed probe. */
    return ESP_OK;
}

esp_err_t mp_camera_capture(uint32_t session_id, mp_camera_capture_info_t *info)
{
    if (!s_camera.started || info == NULL) {
        return info == NULL ? ESP_ERR_INVALID_ARG : ESP_ERR_INVALID_STATE;
    }
    mp_camera_request_t request = {
        .type = MP_CAMERA_REQUEST_CAPTURE,
        .session_id = session_id,
        .requested_us = esp_timer_get_time(),
    };
    mp_camera_response_t response;
    const esp_err_t transport_result = send_request(&request, &response);
    if (transport_result == ESP_OK) {
        *info = response.info;
        return response.result;
    }
    return transport_result;
}

esp_err_t mp_camera_restart(uint32_t session_id)
{
    if (!s_camera.started) {
        return ESP_ERR_INVALID_STATE;
    }
    mp_camera_request_t request = {
        .type = MP_CAMERA_REQUEST_RESTART,
        .session_id = session_id,
        .requested_us = esp_timer_get_time(),
    };
    mp_camera_response_t response;
    const esp_err_t transport_result = send_request(&request, &response);
    return transport_result == ESP_OK ? response.result : transport_result;
}

esp_err_t mp_camera_get_snapshot(const uint8_t **data, size_t *size_bytes)
{
    if (data == NULL || size_bytes == NULL) {
        return ESP_ERR_INVALID_ARG;
    }
    if (!s_camera.started || !s_camera.snapshot_valid) {
        *data = NULL;
        *size_bytes = 0;
        return ESP_ERR_INVALID_STATE;
    }
    *data = s_camera.snapshot;
    *size_bytes = MP_CAMERA_SNAPSHOT_BYTES;
    return ESP_OK;
}

bool mp_camera_is_ready(void)
{
    return s_camera.started && s_camera.driver_initialized;
}

esp_err_t mp_camera_stop(void)
{
    esp_err_t result = ESP_OK;
    if (s_camera.started && s_camera.requests != NULL && s_camera.responses != NULL &&
        s_camera.api_lock != NULL && s_camera.task != NULL) {
        mp_camera_request_t request = {
            .type = MP_CAMERA_REQUEST_STOP,
            .session_id = 0,
            .requested_us = esp_timer_get_time(),
        };
        mp_camera_response_t response;
        const esp_err_t transport_result = send_request(&request, &response);
        result = transport_result == ESP_OK ? response.result : transport_result;
    }
    s_camera.started = false;
    s_camera.snapshot_valid = false;
    if (s_camera.requests != NULL) {
        vQueueDelete(s_camera.requests);
        s_camera.requests = NULL;
    }
    if (s_camera.responses != NULL) {
        vQueueDelete(s_camera.responses);
        s_camera.responses = NULL;
    }
    if (s_camera.api_lock != NULL) {
        vSemaphoreDelete(s_camera.api_lock);
        s_camera.api_lock = NULL;
    }
    if (s_camera.snapshot != NULL) {
        heap_caps_free(s_camera.snapshot);
        s_camera.snapshot = NULL;
    }
    return result;
}
