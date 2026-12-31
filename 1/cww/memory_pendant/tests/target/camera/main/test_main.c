#include <string.h>

#include "esp_err.h"
#include "esp_log.h"
#include "esp_camera.h"
#include "mp_camera.h"
#include "mp_observe.h"
#include "unity.h"

static const char *kTag = "camera_test";

static void log_info(const char *stage, esp_err_t result, const mp_camera_capture_info_t *info)
{
    if (info == NULL) {
        ESP_LOGI(kTag, "[CAMERA_TEST] stage=%s result=%s", stage, esp_err_to_name(result));
        return;
    }
    ESP_LOGI(kTag,
             "[CAMERA_TEST] stage=%s result=%s session=%lu capture=%lu bytes=%u "
             "frame_us=%lld stale_frames=%lu recovery_count=%lu elapsed_us=%lld",
             stage, esp_err_to_name(result), (unsigned long)info->session_id,
             (unsigned long)info->capture_id, MP_CAMERA_SNAPSHOT_BYTES,
             (long long)info->frame_timestamp_us, (unsigned long)info->stale_frames,
             (unsigned long)info->recovery_count, (long long)info->elapsed_us);
}

static void assert_snapshot(const uint8_t **data, size_t *size)
{
    TEST_ASSERT_EQUAL(ESP_OK, mp_camera_get_snapshot(data, size));
    TEST_ASSERT_NOT_NULL(*data);
    TEST_ASSERT_EQUAL(MP_CAMERA_SNAPSHOT_BYTES, *size);
}

static void capture_valid_frame(uint32_t session_id, mp_camera_capture_info_t *info)
{
    const esp_err_t result = mp_camera_capture(session_id, info);
    log_info("capture", result, info);
    mp_observe_log_memory("CAMERA_TEST_CAPTURE", session_id);
    TEST_ASSERT_EQUAL(ESP_OK, result);
    TEST_ASSERT_EQUAL(session_id, info->session_id);
    TEST_ASSERT_GREATER_THAN_INT64(0, info->frame_timestamp_us);
    TEST_ASSERT_GREATER_OR_EQUAL_INT64(info->requested_us, info->frame_timestamp_us);
    TEST_ASSERT_EQUAL(ESP_OK, info->recovery_result);
}

static void test_repeated_capture_and_explicit_restart(void)
{
    mp_camera_capture_info_t first = {0};
    capture_valid_frame(101, &first);
    const uint8_t *first_data = NULL;
    size_t first_size = 0;
    assert_snapshot(&first_data, &first_size);

    mp_camera_capture_info_t second = {0};
    capture_valid_frame(102, &second);
    const uint8_t *second_data = NULL;
    size_t second_size = 0;
    assert_snapshot(&second_data, &second_size);
    TEST_ASSERT_EQUAL_UINT32(first.capture_id + 1, second.capture_id);
    TEST_ASSERT_GREATER_OR_EQUAL_INT64(first.requested_us, second.frame_timestamp_us);
    TEST_ASSERT_EQUAL_PTR(first_data, second_data);
    ESP_LOGI(kTag, "[CAMERA_TEST] repeated_capture=PASS captures=%lu,%lu",
             (unsigned long)first.capture_id, (unsigned long)second.capture_id);

    const esp_err_t restart_result = mp_camera_restart(103);
    log_info("explicit_restart", restart_result, NULL);
    TEST_ASSERT_EQUAL(ESP_OK, restart_result);
    TEST_ASSERT_TRUE(mp_camera_is_ready());
    TEST_ASSERT_EQUAL(ESP_ERR_INVALID_STATE, mp_camera_get_snapshot(&second_data, &second_size));

    mp_camera_capture_info_t after_restart = {0};
    capture_valid_frame(103, &after_restart);
    TEST_ASSERT_EQUAL_UINT32(1, after_restart.recovery_count);
    /* Deinit/reinit is synchronous, so the first post-restart frame is normally
     * newer than the request. Stale frames are allowed and counted, never reused. */
    ESP_LOGI(kTag, "[CAMERA_TEST] post_restart_freshness requested_us=%lld frame_us=%lld stale_frames=%lu",
             (long long)after_restart.requested_us, (long long)after_restart.frame_timestamp_us,
             (unsigned long)after_restart.stale_frames);
    ESP_LOGI(kTag, "[CAMERA_TEST] restart_invalidates_old_snapshot=PASS");
}

static void test_stop_start_without_device_reboot(void)
{
    const uint8_t *data = NULL;
    size_t size = 0;
    mp_camera_capture_info_t info = {0};
    TEST_ASSERT_EQUAL(ESP_OK, mp_camera_stop());
    TEST_ASSERT_FALSE(mp_camera_is_ready());
    TEST_ASSERT_EQUAL(ESP_ERR_INVALID_STATE, mp_camera_get_snapshot(&data, &size));
    TEST_ASSERT_EQUAL(ESP_ERR_INVALID_STATE, mp_camera_capture(201, &info));
    TEST_ASSERT_EQUAL(ESP_ERR_INVALID_STATE, mp_camera_restart(201));
    TEST_ASSERT_EQUAL(ESP_OK, mp_camera_stop());
    ESP_LOGI(kTag, "[CAMERA_TEST] stopped_calls_rejected=PASS");
    mp_observe_log_memory("CAMERA_TEST_STOPPED", 201);

    TEST_ASSERT_EQUAL(ESP_OK, mp_camera_start());
    TEST_ASSERT_TRUE(mp_camera_is_ready());
    TEST_ASSERT_EQUAL(ESP_ERR_INVALID_STATE, mp_camera_start());
    capture_valid_frame(201, &info);
    TEST_ASSERT_EQUAL_UINT32(1, info.capture_id);
    TEST_ASSERT_EQUAL_UINT32(0, info.recovery_count);
    ESP_LOGI(kTag, "[CAMERA_TEST] stop_start_capture=PASS device_reboot=false");
}

static void test_real_driver_loss_and_recovery(void)
{
    mp_camera_capture_info_t before_fault = {0};
    capture_valid_frame(301, &before_fault);
    const uint8_t *data = NULL;
    size_t size = 0;
    assert_snapshot(&data, &size);

    /* Deliberately invalidate the real driver behind the module's back. This
     * tests the actual failure path rather than a mocked success response. */
    esp_camera_return_all();
    const esp_err_t injected_deinit = esp_camera_deinit();
    log_info("inject_real_driver_deinit", injected_deinit, NULL);
    TEST_ASSERT_EQUAL(ESP_OK, injected_deinit);
    TEST_ASSERT_TRUE(mp_camera_is_ready());

    mp_camera_capture_info_t failed = {0};
    const esp_err_t failure_result = mp_camera_capture(302, &failed);
    log_info("capture_after_driver_loss", failure_result, &failed);
    TEST_ASSERT_NOT_EQUAL(ESP_OK, failure_result);
    TEST_ASSERT_NOT_EQUAL(ESP_OK, mp_camera_get_snapshot(&data, &size));
    TEST_ASSERT_GREATER_THAN_UINT32(0, failed.recovery_count);

    mp_camera_capture_info_t recovered = {0};
    capture_valid_frame(303, &recovered);
    TEST_ASSERT_EQUAL(ESP_OK, recovered.recovery_result);
    assert_snapshot(&data, &size);
    ESP_LOGI(kTag, "[CAMERA_TEST] real_driver_loss_recovery=PASS original_failure=%s",
             esp_err_to_name(failure_result));
}

void app_main(void)
{
    ESP_LOGI(kTag, "[CAMERA_TEST] hardware=ESP32-S3-EYE model=OV2640 shared_component=true");
    mp_observe_log_memory("CAMERA_TEST_BOOT", 0);
    TEST_ASSERT_EQUAL(ESP_OK, mp_camera_start());
    TEST_ASSERT_TRUE(mp_camera_is_ready());
    UNITY_BEGIN();
    RUN_TEST(test_repeated_capture_and_explicit_restart);
    RUN_TEST(test_stop_start_without_device_reboot);
    RUN_TEST(test_real_driver_loss_and_recovery);
    UNITY_END();
    TEST_ASSERT_EQUAL(ESP_OK, mp_camera_stop());
    mp_observe_log_memory("CAMERA_TEST_CLEANUP", 0);
    ESP_LOGI(kTag, "[CAMERA_TEST] lifecycle_cleanup=PASS");
}
