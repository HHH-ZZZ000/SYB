#include "target_inference.h"

#include "dl_model_base.hpp"
#include "esp_psram.h"
#include "esp_timer.h"
#include <cmath>
#include <cstdio>
#include <cstring>
#include <memory>
#include <new>

extern const uint8_t course_sin[] asm("_binary_w13_sin_espdl_start");

static void send_error(const char *nonce, const char *reason)
{
    printf("W13_SIN {\"nonce\":\"%s\",\"status\":\"error\",\"reason\":\"%s\"}\n", nonce, reason);
    fflush(stdout);
}

target_inference_status_t target_inference_command(const char *command)
{
    if (strncmp(command, "sin ", 4) != 0) return TARGET_INFERENCE_NOT_HANDLED;
    char nonce[9] = {};
    unsigned degrees;
    char extra;
    if (sscanf(command + 4, "%8[0123456789abcdef] %3u %c", nonce, &degrees, &extra) != 2
        || strlen(nonce) != 8 || command[12] != ' ' || degrees > 360) return TARGET_INFERENCE_ERROR;

    // The console owns the model. Load lazily so ordinary sensing keeps its startup path.
    static std::unique_ptr<dl::Model> model;
    if (!esp_psram_is_initialized()) {
        send_error(nonce, "psram_unavailable");
        return TARGET_INFERENCE_ERROR;
    }
    if (!model) {
        std::unique_ptr<dl::Model> loaded(new (std::nothrow) dl::Model());
        if (!loaded || loaded->load(reinterpret_cast<const char *>(course_sin),
                fbs::MODEL_LOCATION_IN_FLASH_RODATA, static_cast<const uint8_t *>(nullptr)) != ESP_OK) {
            send_error(nonce, "model_load_failed");
            return TARGET_INFERENCE_ERROR;
        }
        loaded->build(0);
        model = std::move(loaded);
    }
    const auto &inputs = model->get_inputs();
    const auto &outputs = model->get_outputs();
    auto *input = inputs.size() == 1 ? inputs.begin()->second : nullptr;
    auto *output = outputs.size() == 1 ? outputs.begin()->second : nullptr;
    if (!input || !output || !input->data || !output->data || input->dtype != dl::DATA_TYPE_INT8
        || output->dtype != dl::DATA_TYPE_INT8) {
        send_error(nonce, "model_tensor_unavailable");
        return TARGET_INFERENCE_ERROR;
    }
    const float radians = degrees * (3.14159265358979323846f / 180.0f);
    *static_cast<int8_t *>(input->data) = dl::quantize<int8_t>(radians, DL_RESCALE(input->exponent));
    const int64_t start = esp_timer_get_time();
    model->run(dl::RUNTIME_MODE_SINGLE_CORE);
    const auto elapsed = esp_timer_get_time() - start;
    const float value = dl::dequantize(*static_cast<int8_t *>(output->data), DL_SCALE(output->exponent));
    if (!std::isfinite(value)) {
        send_error(nonce, "output_invalid");
        return TARGET_INFERENCE_ERROR;
    }
    printf("W13_SIN {\"nonce\":\"%s\",\"status\":\"ok\",\"target\":\"esp32s3\","
           "\"model\":\"course-sin-int8@58a1071c\",\"degrees\":%u,\"value\":%.7f,\"elapsed_us\":%lld}\n",
           nonce, degrees, value, static_cast<long long>(elapsed));
    fflush(stdout);
    return TARGET_INFERENCE_SUCCESS;
}
