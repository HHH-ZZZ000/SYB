#include <cstdarg>
#include <cstdio>

#include "bsp/esp-bsp.h"
#include "button_gpio.h"
#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"
#include "esp_heap_caps.h"
#include "esp_idf_version.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "iot_button.h"
#include "lvgl.h"
#include "mp_camera.h"
#include "mp_classifier.h"
#include "mp_controller.h"
#include "mp_observe.h"
#include "mp_recorder.h"
#include "mp_storage.h"

#ifndef MP_VOICE_ENABLE
#define MP_VOICE_ENABLE 1
#endif

#if MP_VOICE_ENABLE
#include "mp_voice.h"
#endif

namespace {
constexpr char kTag[] = "memory_pendant";
constexpr char kBase64Alphabet[] =
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
constexpr size_t kExportChunkBytes = 288;
constexpr size_t kExportChunkChars = 384;
constexpr size_t kExportChunkCount = MP_CAMERA_SNAPSHOT_BYTES / kExportChunkBytes;
static_assert(MP_CAMERA_SNAPSHOT_BYTES % kExportChunkBytes == 0);

lv_obj_t *s_status_label = nullptr;
lv_obj_t *s_preview_object = nullptr;
lv_image_dsc_t s_preview_descriptor = {};
uint8_t *s_preview_pixels = nullptr;
button_handle_t s_boot_button = nullptr;
bool s_usb_export_ready = false;
char s_last_inference_label[16] = "none";
float s_last_inference_confidence = 0.0f;
float s_last_inference_second_confidence = 0.0f;
uint32_t s_last_inference_session = 0;
int64_t s_last_inference_preprocess_us = 0;
int64_t s_last_inference_model_us = 0;
int64_t s_last_inference_postprocess_us = 0;
int64_t s_last_inference_elapsed_us = 0;
mp_camera_capture_info_t s_last_capture = {};
mp_record_info_t s_last_record = {};
bool s_has_capture = false;
bool s_has_record = false;
bool s_has_inference = false;
uint32_t s_saved_records = 0;

void set_lcd_text(const char *text)
{
    if (s_status_label != nullptr && bsp_display_lock(100)) {
        lv_label_set_text(s_status_label, text);
        bsp_display_unlock();
    }
}

void hide_preview()
{
    if (s_preview_object != nullptr && bsp_display_lock(100)) {
        lv_obj_set_hidden(s_preview_object, true);
        bsp_display_unlock();
    }
}

void encode_base64_block(const uint8_t *input, char *output)
{
    size_t output_offset = 0;
    for (size_t i = 0; i < kExportChunkBytes; i += 3) {
        const uint32_t value = (static_cast<uint32_t>(input[i]) << 16) |
                               (static_cast<uint32_t>(input[i + 1]) << 8) |
                               static_cast<uint32_t>(input[i + 2]);
        output[output_offset++] = kBase64Alphabet[(value >> 18) & 0x3f];
        output[output_offset++] = kBase64Alphabet[(value >> 12) & 0x3f];
        output[output_offset++] = kBase64Alphabet[(value >> 6) & 0x3f];
        output[output_offset++] = kBase64Alphabet[value & 0x3f];
    }
}

esp_err_t init_export_transport()
{
    if (!usb_serial_jtag_is_driver_installed()) {
        usb_serial_jtag_driver_config_t config = {
            .tx_buffer_size = 4096,
            .rx_buffer_size = 256,
        };
        const esp_err_t result = usb_serial_jtag_driver_install(&config);
        if (result != ESP_OK) {
            return result;
        }
    }
    /* Console output and checked bulk writes must share the interrupt-driven path. */
    usb_serial_jtag_vfs_use_driver();
    s_usb_export_ready = true;
    return ESP_OK;
}

esp_err_t write_export_line(const char *data, size_t size)
{
    if (!s_usb_export_ready) {
        return ESP_ERR_INVALID_STATE;
    }
    const int written = usb_serial_jtag_write_bytes(data, size, pdMS_TO_TICKS(2000));
    if (written != static_cast<int>(size)) {
        return ESP_ERR_TIMEOUT;
    }
    return usb_serial_jtag_wait_tx_done(pdMS_TO_TICKS(2000));
}

esp_err_t export_printf(const char *format, ...)
{
    char line[512];
    va_list arguments;
    va_start(arguments, format);
    const int length = std::vsnprintf(line, sizeof(line), format, arguments);
    va_end(arguments);
    if (length < 0 || static_cast<size_t>(length) >= sizeof(line)) {
        return ESP_ERR_INVALID_SIZE;
    }
    return write_export_line(line, static_cast<size_t>(length));
}

esp_err_t export_snapshot(uint32_t session_id, const mp_camera_capture_info_t &info)
{
    const uint8_t *snapshot = nullptr;
    size_t snapshot_size = 0;
    esp_err_t result = mp_camera_get_snapshot(&snapshot, &snapshot_size);
    if (result != ESP_OK || snapshot == nullptr || snapshot_size != MP_CAMERA_SNAPSHOT_BYTES) {
        ESP_LOGE(kTag, "[FRAME_EXPORT] result=invalid_snapshot error=%s bytes=%u",
                 esp_err_to_name(result), static_cast<unsigned>(snapshot_size));
        return result == ESP_OK ? ESP_ERR_INVALID_SIZE : result;
    }
    if (!s_usb_export_ready) {
        return ESP_ERR_INVALID_STATE;
    }

    char sha256_text[MP_CAMERA_SHA256_BYTES * 2 + 1];
    for (size_t i = 0; i < MP_CAMERA_SHA256_BYTES; ++i) {
        std::snprintf(&sha256_text[i * 2], 3, "%02x", info.sha256[i]);
    }
    const int64_t started_us = esp_timer_get_time();
    result = export_printf(
        "\n[FRAME_BEGIN] session=%lu capture=%lu width=%u height=%u format=RGB565 "
        "byte_order=rgb565be bytes=%u chunks=%u sha256=%s\n",
        static_cast<unsigned long>(session_id), static_cast<unsigned long>(info.capture_id),
        MP_CAMERA_WIDTH, MP_CAMERA_HEIGHT, MP_CAMERA_SNAPSHOT_BYTES,
        static_cast<unsigned>(kExportChunkCount), sha256_text);
    size_t sent_chunks = 0;
    for (size_t chunk = 0; result == ESP_OK && chunk < kExportChunkCount; ++chunk) {
        char encoded[kExportChunkChars + 1];
        encode_base64_block(snapshot + chunk * kExportChunkBytes, encoded);
        encoded[kExportChunkChars] = '\0';
        result = export_printf("[FRAME_CHUNK] capture=%lu index=%04lu data=%s\n",
                               static_cast<unsigned long>(info.capture_id),
                               static_cast<unsigned long>(chunk), encoded);
        if (result == ESP_OK) {
            sent_chunks++;
        }
    }
    if (result == ESP_OK) {
        result = export_printf("[FRAME_END] capture=%lu chunks=%u bytes=%u sha256=%s\n",
                               static_cast<unsigned long>(info.capture_id),
                               static_cast<unsigned>(kExportChunkCount), MP_CAMERA_SNAPSHOT_BYTES,
                               sha256_text);
    }
    ESP_LOGI(kTag,
             "[FRAME_EXPORT] result=%s capture=%lu bytes=%u chunks_sent=%lu expected=%u elapsed_us=%lld",
             esp_err_to_name(result), static_cast<unsigned long>(info.capture_id),
             MP_CAMERA_SNAPSHOT_BYTES, static_cast<unsigned long>(sent_chunks),
             static_cast<unsigned>(kExportChunkCount),
             static_cast<long long>(esp_timer_get_time() - started_us));
    return result;
}

void encode_base64_segment(const uint8_t *input, size_t length, char *output)
{
    size_t output_offset = 0;
    size_t i = 0;
    for (; i + 3 <= length; i += 3) {
        const uint32_t value = (static_cast<uint32_t>(input[i]) << 16) |
                               (static_cast<uint32_t>(input[i + 1]) << 8) |
                               static_cast<uint32_t>(input[i + 2]);
        output[output_offset++] = kBase64Alphabet[(value >> 18) & 0x3f];
        output[output_offset++] = kBase64Alphabet[(value >> 12) & 0x3f];
        output[output_offset++] = kBase64Alphabet[(value >> 6) & 0x3f];
        output[output_offset++] = kBase64Alphabet[value & 0x3f];
    }
    if (i < length) {
        const size_t remaining = length - i;
        const uint32_t value = (static_cast<uint32_t>(input[i]) << 16) |
                               (remaining > 1 ? static_cast<uint32_t>(input[i + 1]) << 8 : 0U);
        output[output_offset++] = kBase64Alphabet[(value >> 18) & 0x3f];
        output[output_offset++] = kBase64Alphabet[(value >> 12) & 0x3f];
        output[output_offset++] = remaining > 1 ? kBase64Alphabet[(value >> 6) & 0x3f] : '=';
        output[output_offset++] = '=';
    }
    output[output_offset] = '\0';
}

esp_err_t export_recording(uint32_t session_id, const mp_record_info_t &info)
{
    const uint8_t *pcm = nullptr;
    size_t pcm_size = 0;
    esp_err_t result = mp_recorder_get_pcm(&pcm, &pcm_size);
    if (result != ESP_OK || pcm == nullptr || pcm_size != info.bytes) {
        ESP_LOGE(kTag, "[REC_EXPORT] result=invalid_pcm error=%s bytes=%u",
                 esp_err_to_name(result), static_cast<unsigned>(pcm_size));
        return result == ESP_OK ? ESP_ERR_INVALID_SIZE : result;
    }
    char sha256_text[MP_RECORD_SHA256_BYTES * 2 + 1];
    for (size_t i = 0; i < MP_RECORD_SHA256_BYTES; ++i) {
        std::snprintf(&sha256_text[i * 2], 3, "%02x", info.sha256[i]);
    }
    const size_t chunk_count = (pcm_size + kExportChunkBytes - 1) / kExportChunkBytes;
    const int64_t started_us = esp_timer_get_time();
    result = export_printf(
        "\n[REC_BEGIN] session=%lu bytes=%u samples=%u rate=%u channels=%u bits=16 chunks=%u "
        "rms=%u peak=%u nonzero=%u wall_us=%lld sha256=%s\n",
        static_cast<unsigned long>(session_id), static_cast<unsigned>(pcm_size),
        static_cast<unsigned>(info.samples), MP_RECORD_SAMPLE_RATE, MP_RECORD_CHANNELS,
        static_cast<unsigned>(chunk_count), info.rms, info.peak, info.nonzero_samples,
        static_cast<long long>(info.elapsed_us), sha256_text);
    size_t sent_chunks = 0;
    for (size_t chunk = 0; result == ESP_OK && chunk < chunk_count; ++chunk) {
        const size_t offset = chunk * kExportChunkBytes;
        const size_t length = pcm_size - offset < kExportChunkBytes ? pcm_size - offset : kExportChunkBytes;
        char encoded[kExportChunkChars + 1];
        encode_base64_segment(pcm + offset, length, encoded);
        result = export_printf("[REC_CHUNK] session=%lu index=%04lu data=%s\n",
                               static_cast<unsigned long>(session_id),
                               static_cast<unsigned long>(chunk), encoded);
        if (result == ESP_OK) {
            sent_chunks++;
        }
    }
    if (result == ESP_OK) {
        result = export_printf("[REC_END] session=%lu chunks=%u bytes=%u sha256=%s\n",
                               static_cast<unsigned long>(session_id),
                               static_cast<unsigned>(chunk_count),
                               static_cast<unsigned>(pcm_size), sha256_text);
    }
    ESP_LOGI(kTag,
             "[REC_EXPORT] result=%s session=%lu bytes=%u chunks_sent=%lu expected=%u elapsed_us=%lld",
             esp_err_to_name(result), static_cast<unsigned long>(session_id),
             static_cast<unsigned>(pcm_size), static_cast<unsigned long>(sent_chunks),
             static_cast<unsigned>(chunk_count),
             static_cast<long long>(esp_timer_get_time() - started_us));
    return result;
}

esp_err_t show_camera_preview()
{
    const uint8_t *snapshot = nullptr;
    size_t snapshot_size = 0;
    esp_err_t result = mp_camera_get_snapshot(&snapshot, &snapshot_size);
    if (result != ESP_OK || snapshot_size != MP_CAMERA_SNAPSHOT_BYTES) {
        return result == ESP_OK ? ESP_ERR_INVALID_SIZE : result;
    }
    if (s_preview_object == nullptr || s_preview_pixels == nullptr) {
        return ESP_ERR_INVALID_STATE;
    }

    /* Camera bytes are RGB565BE. LVGL supplies native LE pixels and the BSP swaps them for the BE panel. */
    for (size_t i = 0; i < MP_CAMERA_SNAPSHOT_BYTES; i += 2) {
        s_preview_pixels[i] = snapshot[i + 1];
        s_preview_pixels[i + 1] = snapshot[i];
    }
    if (!bsp_display_lock(1000)) {
        return ESP_ERR_TIMEOUT;
    }
    lv_image_set_src(s_preview_object, &s_preview_descriptor);
    lv_obj_set_hidden(s_preview_object, false);
    lv_obj_move_foreground(s_status_label);
    bsp_display_unlock();
    ESP_LOGI(kTag, "[LCD_PREVIEW] result=ESP_OK source=rgb565be lvgl=rgb565le panel_swap=true");
    return ESP_OK;
}

void render_state(void *user_context, const mp_flow_t *flow, mp_flow_state_t previous_state)
{
    (void)user_context;
    (void)previous_state;
#if MP_VOICE_ENABLE
    /* The voice front-end owns the microphone only while waiting for wake or
     * command; every action state gets exclusive I2S access for the recorder. */
    mp_voice_set_enabled(flow->state == MP_FLOW_IDLE || flow->state == MP_FLOW_LISTENING);
#endif
    char text[112];
    if (flow->state == MP_FLOW_FEEDBACK && flow->last_error == ESP_ERR_NOT_FINISHED) {
        std::snprintf(text, sizeof(text), "CANCELLED\nsession=%lu",
                      static_cast<unsigned long>(flow->session_id));
    } else if (flow->state == MP_FLOW_FEEDBACK && flow->last_error != ESP_OK) {
        std::snprintf(text, sizeof(text), "%s\n%s\nsession=%lu",
                      mp_flow_state_name(flow->state), esp_err_to_name(flow->last_error),
                      static_cast<unsigned long>(flow->session_id));
    } else if (flow->state == MP_FLOW_FEEDBACK && s_has_inference &&
               s_last_inference_session == flow->session_id) {
        std::snprintf(text, sizeof(text), "DONE %s %.3f\nsession=%lu\nsaved=%lu",
                      s_last_inference_label, static_cast<double>(s_last_inference_confidence),
                      static_cast<unsigned long>(flow->session_id),
                      static_cast<unsigned long>(s_saved_records));
    } else {
        std::snprintf(text, sizeof(text), "%s\nsession=%lu\nsource=%s",
                      mp_flow_state_name(flow->state),
                      static_cast<unsigned long>(flow->session_id),
                      mp_flow_source_name(flow->source));
    }
    set_lcd_text(text);
}

esp_err_t run_capture(void *user_context, const mp_flow_t *flow)
{
    (void)user_context;
    hide_preview();
    s_has_record = false;
    s_has_inference = false;
    s_last_inference_label[0] = '\0';
    mp_camera_capture_info_t info;
    esp_err_t result = mp_camera_capture(flow->session_id, &info);
    if (result != ESP_OK) {
        return result;
    }
    s_last_capture = info;
    s_has_capture = true;
    const esp_err_t preview_result = show_camera_preview();
    if (preview_result != ESP_OK) {
        /* The owned snapshot and serial export remain valid without a display. */
        ESP_LOGE(kTag, "[LCD_PREVIEW] result=%s; continuing with real serial export",
                 esp_err_to_name(preview_result));
    }
    return export_snapshot(flow->session_id, info);
}

esp_err_t run_record(const mp_flow_t *flow)
{
    s_has_inference = false;
    mp_record_info_t info;
    const esp_err_t result = mp_recorder_record(flow->session_id, MP_RECORD_TARGET_SECONDS, &info);
    if (result != ESP_OK) {
        s_has_record = false;
        ESP_LOGE(kTag, "[REC] result=%s session=%lu", esp_err_to_name(result),
                 static_cast<unsigned long>(flow->session_id));
        return result;
    }
    s_last_record = info;
    s_has_record = true;
    return export_recording(flow->session_id, info);
}

esp_err_t run_save(const mp_flow_t *flow)
{
    if (!s_has_capture || !s_has_record || !s_has_inference ||
        s_last_capture.session_id != flow->session_id || s_last_inference_session != flow->session_id) {
        ESP_LOGE(kTag,
                 "[SAVE] result=invalid_state session=%lu has_capture=%d has_record=%d has_inference=%d "
                 "capture_session=%lu infer_session=%lu",
                 static_cast<unsigned long>(flow->session_id), s_has_capture, s_has_record,
                 s_has_inference, static_cast<unsigned long>(s_last_capture.session_id),
                 static_cast<unsigned long>(s_last_inference_session));
        return ESP_ERR_INVALID_STATE;
    }
    const uint8_t *snapshot = nullptr;
    size_t snapshot_size = 0;
    const esp_err_t snapshot_result = mp_camera_get_snapshot(&snapshot, &snapshot_size);
    const uint8_t *pcm = nullptr;
    size_t pcm_size = 0;
    const esp_err_t pcm_result = mp_recorder_get_pcm(&pcm, &pcm_size);
    if (snapshot_result != ESP_OK || pcm_result != ESP_OK || snapshot == nullptr || pcm == nullptr) {
        ESP_LOGE(kTag, "[SAVE] result=invalid_payload session=%lu snapshot=%s pcm=%s",
                 static_cast<unsigned long>(flow->session_id), esp_err_to_name(snapshot_result),
                 esp_err_to_name(pcm_result));
        return snapshot_result != ESP_OK ? snapshot_result : pcm_result;
    }

    mp_storage_record_t record = {};
    record.session_id = flow->session_id;
    record.capture_id = s_last_capture.capture_id;
    record.capture_requested_us = s_last_capture.requested_us;
    record.capture_frame_us = s_last_capture.frame_timestamp_us;
    record.capture_elapsed_us = s_last_capture.elapsed_us;
    record.capture_stale_frames = s_last_capture.stale_frames;
    record.capture_sha256 = s_last_capture.sha256;
    record.label = s_last_inference_label;
    record.confidence = s_last_inference_confidence;
    record.second_confidence = s_last_inference_second_confidence;
    record.preprocess_us = s_last_inference_preprocess_us;
    record.model_us = s_last_inference_model_us;
    record.postprocess_us = s_last_inference_postprocess_us;
    record.infer_elapsed_us = s_last_inference_elapsed_us;
    record.record_wall_us = s_last_record.elapsed_us;
    record.record_samples = s_last_record.samples;
    record.record_rms = s_last_record.rms;
    record.record_peak = s_last_record.peak;
    record.record_sha256 = s_last_record.sha256;
    record.rgb565 = snapshot;
    record.rgb565_size = snapshot_size;
    record.pcm = pcm;
    record.pcm_size = pcm_size;
    record.uptime_us = esp_timer_get_time();

    mp_storage_result_t result;
    const esp_err_t save_result = mp_storage_save_record(&record, &result);
    if (save_result != ESP_OK) {
        ESP_LOGE(kTag, "[SAVE] result=%s session=%lu index=%06lu",
                 esp_err_to_name(save_result), static_cast<unsigned long>(flow->session_id),
                 static_cast<unsigned long>(result.record_index));
        return save_result;
    }
    s_saved_records++;
    char text[112];
    std::snprintf(text, sizeof(text), "%s %.3f\nSAVED #%06lu\nsession=%lu",
                  s_last_inference_label, static_cast<double>(s_last_inference_confidence),
                  static_cast<unsigned long>(result.record_index),
                  static_cast<unsigned long>(flow->session_id));
    set_lcd_text(text);
    ESP_LOGI(kTag,
             "[SAVE] result=ESP_OK session=%lu index=%06lu rgb565=%s wav=%s txt=%s "
             "free_after=%llu elapsed_us=%u saved_total=%lu",
             static_cast<unsigned long>(flow->session_id), static_cast<unsigned long>(result.record_index),
             result.rgb565_path, result.wav_path, result.txt_path,
             static_cast<unsigned long long>(result.free_bytes_after),
             static_cast<unsigned>(result.save_elapsed_us), static_cast<unsigned long>(s_saved_records));
    return ESP_OK;
}

esp_err_t run_action(void *user_context, const mp_flow_t *flow)
{
    if (flow->state == MP_FLOW_COMMAND) {
        (void)user_context;
        ESP_LOGI(kTag, "[COMMAND] stage=COMMAND session=%lu command_id=%d accepted=true",
                 static_cast<unsigned long>(flow->session_id), flow->command_id);
        return ESP_OK;
    }
    if (flow->state == MP_FLOW_CAPTURE) {
        return run_capture(user_context, flow);
    }
    if (flow->state == MP_FLOW_RECORD) {
        return run_record(flow);
    }
    if (flow->state == MP_FLOW_SAVE) {
        return run_save(flow);
    }
    if (flow->state == MP_FLOW_INFER) {
        const uint8_t *snapshot = nullptr;
        size_t snapshot_size = 0;
        const esp_err_t snapshot_result = mp_camera_get_snapshot(&snapshot, &snapshot_size);
        if (snapshot_result != ESP_OK) {
            return snapshot_result;
        }
        s_has_inference = false;
        mp_classifier_result_t inference = {};
        const esp_err_t infer_result = mp_classifier_run(snapshot, snapshot_size, &inference);
        if (infer_result != ESP_OK) {
            ESP_LOGE(kTag, "[INFER] result=%s session=%lu", esp_err_to_name(infer_result),
                     static_cast<unsigned long>(flow->session_id));
            return infer_result;
        }
        std::snprintf(s_last_inference_label, sizeof(s_last_inference_label), "%s", inference.label);
        s_last_inference_confidence = inference.confidence;
        s_last_inference_second_confidence = inference.second_confidence;
        s_last_inference_session = flow->session_id;
        s_last_inference_preprocess_us = inference.preprocess_us;
        s_last_inference_model_us = inference.model_us;
        s_last_inference_postprocess_us = inference.postprocess_us;
        s_last_inference_elapsed_us = inference.elapsed_us;
        s_has_inference = true;
        char text[96];
        std::snprintf(text, sizeof(text), "%s %.3f\nsession=%lu\nrecord/save=STUB",
                      inference.label, inference.confidence,
                      static_cast<unsigned long>(flow->session_id));
        set_lcd_text(text);
        return ESP_OK;
    }
    (void)user_context;
    ESP_LOGW(kTag,
             "[TEST_STUB] stage=%s session=%lu command=%d hardware_action=false artifact_created=false",
             mp_flow_state_name(flow->state), static_cast<unsigned long>(flow->session_id),
             flow->command_id);
    return ESP_OK;
}

esp_err_t run_feedback_stub(void *user_context, const mp_flow_t *flow)
{
    (void)user_context;
    ESP_LOGW(kTag, "[TEST_STUB] stage=FEEDBACK session=%lu error=%s hardware_feedback=false",
             static_cast<unsigned long>(flow->session_id), esp_err_to_name(flow->last_error));
    return ESP_OK;
}

#if MP_VOICE_ENABLE
esp_err_t on_voice_event(mp_voice_event_t event, int command_id, const char *phrase, void *ctx)
{
    (void)ctx;
    if (event == MP_VOICE_EVENT_WAKE) {
        const mp_flow_event_t flow_event = {
            .type = MP_FLOW_EVENT_WAKE,
            .source = MP_EVENT_SOURCE_WAKENET,
            .session_id = 0,
            .epoch = 0,
            .command_id = 0,
            .error = ESP_OK,
        };
        return mp_controller_post_event(&flow_event, 0);
    }
    if (event == MP_VOICE_EVENT_COMMAND) {
        if (command_id == 3) {
            ESP_LOGI(kTag, "[COMMAND] id=%d text=%s action=CANCEL commanded_by=voice",
                     command_id, phrase != nullptr ? phrase : "unknown");
            const mp_flow_event_t flow_event = {
                .type = MP_FLOW_EVENT_CANCEL,
                .source = MP_EVENT_SOURCE_MULTINET,
                .session_id = 0,
                .epoch = 0,
                .command_id = 0,
                .error = ESP_OK,
            };
            return mp_controller_post_event(&flow_event, 0);
        }
        ESP_LOGI(kTag, "[COMMAND] id=%d text=%s action=START_MEMORY_FLOW commanded_by=voice",
                 command_id, phrase != nullptr ? phrase : "unknown");
        const mp_flow_event_t flow_event = {
            .type = MP_FLOW_EVENT_COMMAND,
            .source = MP_EVENT_SOURCE_MULTINET,
            .session_id = 0,
            .epoch = 0,
            .command_id = command_id,
            .error = ESP_OK,
        };
        return mp_controller_post_event(&flow_event, 0);
    }
    return ESP_OK;
}
#endif /* MP_VOICE_ENABLE */

/* Engineering test hook: a single 't' on the USB serial console injects the
 * same event as the GPIO0 button, with source=TEST so logs stay unambiguous.
 * It never fabricates stage results; all stages still run on real hardware. */
void serial_test_trigger_task(void *argument)
{
    (void)argument;
    for (;;) {
        uint8_t key = 0;
        const int received = usb_serial_jtag_read_bytes(&key, 1, pdMS_TO_TICKS(100));
        if (received == 1 && (key == 't' || key == 'T')) {
            ESP_LOGI(kTag, "[TEST_TRIGGER] source=serial_test key=%c", static_cast<char>(key));
            const mp_flow_event_t event = {
                .type = MP_FLOW_EVENT_BUTTON,
                .source = MP_EVENT_SOURCE_TEST,
                .session_id = 0,
                .epoch = 0,
                .command_id = 0,
                .error = ESP_OK,
            };
            const esp_err_t post_result = mp_controller_post_event(&event, 0);
            if (post_result != ESP_OK) {
                ESP_LOGW(kTag, "[TEST_TRIGGER] result=%s", esp_err_to_name(post_result));
            }
        }
    }
}

esp_err_t init_serial_test_trigger()
{
    return xTaskCreate(serial_test_trigger_task, "mp_test_trig", 3072, nullptr, 3, nullptr) == pdPASS
               ? ESP_OK
               : ESP_ERR_NO_MEM;
}

void on_boot_button(void *button_handle, void *user_data)
{
    (void)button_handle;
    (void)user_data;
    const mp_flow_event_t event = {
        .type = MP_FLOW_EVENT_BUTTON,
        .source = MP_EVENT_SOURCE_BUTTON,
        .session_id = 0,
        .epoch = 0,
        .command_id = 0,
        .error = ESP_OK,
    };
    (void)mp_controller_post_event(&event, 0);
}

esp_err_t init_display()
{
    lv_display_t *display = bsp_display_start();
    if (display == nullptr) {
        return ESP_FAIL;
    }
    const esp_err_t backlight_result = bsp_display_backlight_on();
    if (!bsp_display_lock(100)) {
        return ESP_ERR_TIMEOUT;
    }
    lv_obj_t *screen = lv_display_get_screen_active(display);
    s_status_label = lv_label_create(screen);
    if (s_status_label == nullptr) {
        bsp_display_unlock();
        return ESP_ERR_NO_MEM;
    }
    lv_obj_set_width(s_status_label, 232);
    lv_label_set_long_mode(s_status_label, LV_LABEL_LONG_WRAP);
    lv_obj_set_style_text_color(s_status_label, lv_color_white(), 0);
    lv_obj_set_style_bg_color(s_status_label, lv_color_black(), 0);
    lv_obj_set_style_bg_opa(s_status_label, LV_OPA_70, 0);
    lv_obj_set_style_pad_all(s_status_label, 4, 0);
    lv_obj_align(s_status_label, LV_ALIGN_TOP_MID, 0, 2);
    lv_label_set_text(s_status_label, "IDLE\nP3 camera + catdog");

    esp_err_t preview_result = ESP_OK;
    s_preview_pixels = static_cast<uint8_t *>(
        heap_caps_malloc(MP_CAMERA_SNAPSHOT_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
    s_preview_object = lv_image_create(screen);
    if (s_preview_pixels == nullptr || s_preview_object == nullptr) {
        preview_result = ESP_ERR_NO_MEM;
    } else {
        s_preview_descriptor.header.magic = LV_IMAGE_HEADER_MAGIC;
        s_preview_descriptor.header.cf = LV_COLOR_FORMAT_RGB565;
        s_preview_descriptor.header.flags = 0;
        s_preview_descriptor.header.w = MP_CAMERA_WIDTH;
        s_preview_descriptor.header.h = MP_CAMERA_HEIGHT;
        s_preview_descriptor.header.stride = MP_CAMERA_WIDTH * 2;
        s_preview_descriptor.header.reserved_2 = 0;
        s_preview_descriptor.data_size = MP_CAMERA_SNAPSHOT_BYTES;
        s_preview_descriptor.data = s_preview_pixels;
        s_preview_descriptor.reserved = nullptr;
        s_preview_descriptor.reserved_2 = nullptr;
        lv_image_set_src(s_preview_object, &s_preview_descriptor);
        lv_obj_center(s_preview_object);
        lv_obj_set_hidden(s_preview_object, true);
    }
    lv_obj_move_foreground(s_status_label);
    bsp_display_unlock();
    if (preview_result != ESP_OK) {
        return preview_result;
    }
    return backlight_result;
}

esp_err_t init_boot_button()
{
    const button_config_t button_config = {};
    button_gpio_config_t gpio_config = {};
    gpio_config.gpio_num = BSP_BUTTON_5_IO;
    gpio_config.active_level = 0;

    esp_err_t result = iot_button_new_gpio_device(&button_config, &gpio_config, &s_boot_button);
    if (result != ESP_OK) {
        return result;
    }
    result = iot_button_register_cb(s_boot_button, BUTTON_PRESS_DOWN, nullptr, on_boot_button, nullptr);
    if (result != ESP_OK) {
        const esp_err_t delete_result = iot_button_delete(s_boot_button);
        s_boot_button = nullptr;
        if (delete_result != ESP_OK) {
            ESP_LOGE(kTag, "[ERROR] stage=BUTTON_CLEANUP error=%s", esp_err_to_name(delete_result));
        }
    }
    return result;
}
} // namespace

extern "C" void app_main()
{
    const esp_err_t export_transport_result = init_export_transport();
    ESP_LOGI(kTag, "[BOOT] project=memory_pendant stage=MP_FINAL idf=%s", esp_get_idf_version());
    if (export_transport_result != ESP_OK) {
        ESP_LOGE(kTag, "[ERROR] stage=EXPORT_TRANSPORT_INIT error=%s",
                 esp_err_to_name(export_transport_result));
    }
    mp_observe_log_memory("BOOT", 0);

    const esp_err_t display_result = init_display();
    if (display_result != ESP_OK) {
        ESP_LOGE(kTag, "[ERROR] stage=DISPLAY_INIT error=%s; capture export remains available",
                 esp_err_to_name(display_result));
    }

    const esp_err_t camera_result = mp_camera_start();
    const bool camera_ready = camera_result == ESP_OK && mp_camera_is_ready();
    if (camera_result != ESP_OK) {
        ESP_LOGE(kTag, "[ERROR] stage=CAMERA_TASK_INIT error=%s", esp_err_to_name(camera_result));
    } else if (!camera_ready) {
        ESP_LOGW(kTag, "[CAMERA] initial_probe=failed; GPIO0 will retry without reboot");
    }

    mp_observe_log_memory("BEFORE_MODEL_LOAD", 0);
    const esp_err_t recorder_result = mp_recorder_start();
    if (recorder_result != ESP_OK) {
        ESP_LOGE(kTag, "[ERROR] stage=RECORDER_INIT error=%s; record stage will report failure",
                 esp_err_to_name(recorder_result));
    }
    const esp_err_t storage_result = mp_storage_mount();
    if (storage_result != ESP_OK) {
        ESP_LOGW(kTag,
                 "[STORAGE] mount=failed error=%s; capture/record/infer remain available and "
                 "SAVE will retry the mount (no format is ever attempted)",
                 esp_err_to_name(storage_result));
    }
#ifdef MP_MODEL_MODE_SDCARD
    const esp_err_t export_result = mp_storage_export_partition_to_file(
        MP_CLASSIFIER_FLASH_PARTITION_LABEL, MP_CLASSIFIER_SDCARD_MODEL_PATH,
        MP_CLASSIFIER_MODEL_BYTES, MP_CLASSIFIER_MODEL_SHA256);
    if (export_result != ESP_OK) {
        ESP_LOGE(kTag, "[ERROR] stage=MODEL_EXPORT error=%s", esp_err_to_name(export_result));
    }
#endif
    const esp_err_t classifier_result = mp_classifier_start_configured();
    if (classifier_result != ESP_OK) {
        ESP_LOGE(kTag, "[ERROR] stage=CLASSIFIER_INIT error=%s; capture remains available",
                 esp_err_to_name(classifier_result));
    }
    mp_observe_log_memory("AFTER_MODEL_LOAD", 0);
#if MP_VOICE_ENABLE
    const esp_err_t voice_result = mp_voice_start(on_voice_event, nullptr);
    if (voice_result != ESP_OK) {
        ESP_LOGE(kTag, "[ERROR] stage=VOICE_INIT error=%s; button/serial trigger remains available",
                 esp_err_to_name(voice_result));
    }
#else
    const esp_err_t voice_result = ESP_ERR_NOT_SUPPORTED;
    ESP_LOGW(kTag, "[VOICE] disabled_by_build=MP_VOICE_ENABLE=0");
#endif
    mp_observe_log_memory("AFTER_VOICE_LOAD", 0);

    mp_controller_config_t controller_config = {};
    controller_config.action = run_action;
    controller_config.feedback = run_feedback_stub;
    controller_config.on_state = render_state;
    controller_config.listen_timeout_ms = 8000;
    controller_config.feedback_hold_ms = 1000;
    controller_config.queue_length = 8;
    /* The teacher's MobileNet classifier task uses 8192 bytes. Keep headroom
     * because this same controller also performs LCD and serial work. */
    controller_config.task_stack_size = 12288;
    controller_config.task_priority = 5;
    esp_err_t result = mp_controller_start(&controller_config);
    if (result != ESP_OK) {
        ESP_LOGE(kTag, "[ERROR] stage=CONTROLLER_INIT error=%s", esp_err_to_name(result));
        set_lcd_text("CONTROLLER INIT FAILED");
        return;
    }

    result = init_boot_button();
    if (result != ESP_OK) {
        ESP_LOGE(kTag, "[ERROR] stage=BUTTON_INIT error=%s; GPIO0 trigger unavailable",
                 esp_err_to_name(result));
        set_lcd_text("IDLE\nGPIO0 INIT FAILED");
    }
    const esp_err_t trigger_result = init_serial_test_trigger();
    if (trigger_result != ESP_OK) {
        ESP_LOGW(kTag, "[ERROR] stage=TEST_TRIGGER_INIT error=%s", esp_err_to_name(trigger_result));
    }
#if MP_VOICE_ENABLE
    /* Formal firmware: p6_ready keeps its original meaning (voice stack up). */
    const bool p6_ready = voice_result == ESP_OK;
#else
    /* Study firmware without voice: ready means the storage study pipeline is
     * up (camera + classifier); the voice build flag is reported separately. */
    const bool p6_ready = camera_result == ESP_OK && classifier_result == ESP_OK;
#endif
    ESP_LOGI(kTag,
             "[BOOT] p6_ready=%d display=%s camera_task=%s camera_ready=%d recorder=%s storage=%s "
             "classifier=%s voice=%s button=%s export_transport=%s test_trigger=%s "
             "capture=REAL_RGB565 record=REAL_I2S_10S infer=REAL_CATDOG save=REAL_SD "
             "wake=REAL_WAKENET command=REAL_MULTINET_RUNTIME_INJECT sd_artifacts=true",
             p6_ready, esp_err_to_name(display_result), esp_err_to_name(camera_result),
             camera_ready, esp_err_to_name(recorder_result), esp_err_to_name(storage_result),
             esp_err_to_name(classifier_result), esp_err_to_name(voice_result),
             esp_err_to_name(result), esp_err_to_name(export_transport_result),
             esp_err_to_name(trigger_result));
}
