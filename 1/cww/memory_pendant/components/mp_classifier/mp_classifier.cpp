#include "mp_classifier.h"

#include <array>
#include <cstdint>
#include <cstdio>
#include <vector>

#include "dl_cls_base.hpp"
#include "dl_cls_postprocessor.hpp"
#include "dl_image_preprocessor.hpp"
#include "dl_model_base.hpp"
#include "esp_log.h"
#include "esp_timer.h"
#include "mp_camera.h"

namespace {
constexpr char kTag[] = "mp_classifier";
constexpr char kLabels[][4] = {"cat", "dog"};
const char *kLabelPointers[] = {kLabels[0], kLabels[1]};

#ifdef MP_MODEL_MODE_EMBED
extern const uint8_t catdog_model_start[] asm("_binary_catdog_mobilenet_v2_espdl_start");
extern const uint8_t catdog_model_end[] asm("_binary_catdog_mobilenet_v2_espdl_end");
#endif

class CatDogPostprocessor : public dl::cls::ClsPostprocessor {
public:
    explicit CatDogPostprocessor(dl::Model *model) :
        dl::cls::ClsPostprocessor(model, 2, 0.0f, true, "")
    {
        m_cat_names = kLabelPointers;
    }
};

class CatDogClassifier : public dl::cls::ClsImpl {
public:
    CatDogClassifier(const char *source, mp_classifier_location_t location) :
        m_ready(false), m_model_us(0), m_minimize_us(0), m_setup_us(0)
    {
        static const std::array<float, 3> mean = {
            0.485f * 255.0f, 0.456f * 255.0f, 0.406f * 255.0f};
        static const std::array<float, 3> std = {
            0.229f * 255.0f, 0.224f * 255.0f, 0.225f * 255.0f};
        fbs::model_location_type_t dl_location = fbs::MODEL_LOCATION_IN_FLASH_RODATA;
        if (location == MP_CLASSIFIER_LOCATION_FLASH_PARTITION) {
            dl_location = fbs::MODEL_LOCATION_IN_FLASH_PARTITION;
        } else if (location == MP_CLASSIFIER_LOCATION_SDCARD) {
            dl_location = fbs::MODEL_LOCATION_IN_SDCARD;
        }
        /* Split the load: Model ctor = flatbuffer load + graph build, then
         * minimize() frees unused tensors, then pre/post-processor setup. */
        int64_t started_us = esp_timer_get_time();
        m_model = new dl::Model(source, dl_location);
        m_model_us = esp_timer_get_time() - started_us;
        if (m_model->get_inputs().empty() || m_model->get_outputs().empty()) {
            ESP_LOGE(kTag, "[INFER] init=ESP_FAIL reason=empty_inputs_or_outputs");
            return;
        }
        started_us = esp_timer_get_time();
        m_model->minimize();
        m_minimize_us = esp_timer_get_time() - started_us;
        started_us = esp_timer_get_time();
        m_image_preprocessor = new dl::image::ImagePreprocessor(m_model, mean, std);
        m_postprocessor = new CatDogPostprocessor(m_model);
        m_setup_us = esp_timer_get_time() - started_us;
        m_ready = true;
    }

    int64_t model_us() const
    {
        return m_model_us;
    }

    int64_t minimize_us() const
    {
        return m_minimize_us;
    }

    int64_t setup_us() const
    {
        return m_setup_us;
    }

    mp_classifier_result_t run_timed(const dl::image::img_t &image,
                                     const std::vector<int> &input_shape)
    {
        mp_classifier_result_t result = {};
        int64_t started_us = esp_timer_get_time();
        m_image_preprocessor->preprocess(image);
        result.preprocess_us = esp_timer_get_time() - started_us;
        started_us = esp_timer_get_time();
        m_model->run();
        result.model_us = esp_timer_get_time() - started_us;
        started_us = esp_timer_get_time();
        auto &raw_results = m_postprocessor->postprocess();
        result.postprocess_us = esp_timer_get_time() - started_us;
        if (raw_results.empty() || raw_results[0].cat_name == nullptr) {
            result.label = nullptr;
            return result;
        }
        result.label = raw_results[0].cat_name;
        result.confidence = raw_results[0].score;
        result.second_confidence = raw_results.size() > 1 ? raw_results[1].score : 0.0f;
        /* Input is NCHW [1,C,H,W]. */
        result.input_channels = static_cast<uint32_t>(input_shape[1]);
        result.input_height = static_cast<uint32_t>(input_shape[2]);
        result.input_width = static_cast<uint32_t>(input_shape[3]);
        result.output_count = raw_results.size();
        return result;
    }

    bool ready() const
    {
        return m_ready;
    }

private:
    bool m_ready;
    int64_t m_model_us;
    int64_t m_minimize_us;
    int64_t m_setup_us;
};

CatDogClassifier *s_classifier = nullptr;

void append_shape_text(char *output, size_t size, const std::vector<int> &shape)
{
    size_t used = std::snprintf(output, size, "[") > 0 ? 1U : 0U;
    for (int dimension : shape) {
        if (used >= size) {
            break;
        }
        const int written = std::snprintf(output + used, size - used, "%s%d",
                                          used > 1 ? "," : "", dimension);
        if (written < 0) {
            break;
        }
        used += static_cast<size_t>(written);
    }
    if (used < size) {
        std::snprintf(output + used, size - used, "]");
    }
}
} // namespace

esp_err_t mp_classifier_start(const char *source, mp_classifier_location_t location)
{
    if (source == nullptr) {
        return ESP_ERR_INVALID_ARG;
    }
    if (s_classifier != nullptr) {
        return ESP_ERR_INVALID_STATE;
    }
    const int64_t started_us = esp_timer_get_time();
    CatDogClassifier *candidate = new CatDogClassifier(source, location);
    if (!candidate->ready()) {
        delete candidate;
        return ESP_FAIL;
    }
    dl::Model *model = candidate->get_raw_model();
    char input_shape[64];
    char output_shape[64];
    append_shape_text(input_shape, sizeof(input_shape), model->get_input()->get_shape());
    append_shape_text(output_shape, sizeof(output_shape), model->get_output()->get_shape());

    /* Report esp-dl's own memory ledger and whether the flatbuffer parameters
     * were copied (param_copy) or are read in place. This is the per-scheme
     * RAM/PSRAM/FLASH evidence, independent of the heap deltas in [MEM]. */
    const auto info = model->get_memory_info();
    const auto info_of = [&info](const char *key) {
        const auto it = info.find(key);
        return it == info.end() ? dl::mem_info_t{0, 0, 0} : it->second;
    };
    const dl::mem_info_t total = info_of("total");
    const dl::mem_info_t fbs = info_of("fbs_model");
    const dl::mem_info_t variable = info_of("variable");
    const dl::mem_info_t parameter = info_of("parameter");
    const dl::mem_info_t parameter_copy = info_of("parameter_copy");
    const dl::mem_info_t others = info_of("others");
    const fbs::FbsModel *fbs_model = model->get_fbs_model();
    const bool param_copy = fbs_model != nullptr && fbs_model->m_param_copy;
    ESP_LOGI(kTag,
             "[MODEL_MEM] param_copy=%d total_psram=%u total_internal=%u total_flash=%u "
             "fbs_psram=%u fbs_internal=%u fbs_flash=%u",
             param_copy ? 1 : 0, static_cast<unsigned>(total.psram),
             static_cast<unsigned>(total.internal), static_cast<unsigned>(total.flash),
             static_cast<unsigned>(fbs.psram), static_cast<unsigned>(fbs.internal),
             static_cast<unsigned>(fbs.flash));
    ESP_LOGI(kTag,
             "[MODEL_MEM] detail variable_psram=%u variable_internal=%u "
             "parameter_psram=%u parameter_internal=%u parameter_flash=%u "
             "parameter_copy_psram=%u parameter_copy_internal=%u "
             "others_psram=%u others_internal=%u",
             static_cast<unsigned>(variable.psram), static_cast<unsigned>(variable.internal),
             static_cast<unsigned>(parameter.psram), static_cast<unsigned>(parameter.internal),
             static_cast<unsigned>(parameter.flash), static_cast<unsigned>(parameter_copy.psram),
             static_cast<unsigned>(parameter_copy.internal), static_cast<unsigned>(others.psram),
             static_cast<unsigned>(others.internal));

    s_classifier = candidate;
    ESP_LOGI(kTag,
             "[INFER] init=ESP_OK model=catdog_mobilenet_v2.espdl bytes=%u sha256=%s "
             "input_shape=%s output_shape=%s labels=cat,dog init_us=%lld "
             "model_us=%lld minimize_us=%lld setup_us=%lld",
             MP_CLASSIFIER_MODEL_BYTES, MP_CLASSIFIER_MODEL_SHA256, input_shape, output_shape,
             static_cast<long long>(esp_timer_get_time() - started_us),
             static_cast<long long>(candidate->model_us()),
             static_cast<long long>(candidate->minimize_us()),
             static_cast<long long>(candidate->setup_us()));
    return ESP_OK;
}

esp_err_t mp_classifier_run(const uint8_t *rgb565be, size_t size_bytes,
                            mp_classifier_result_t *result)
{
    if (rgb565be == nullptr || result == nullptr) {
        return ESP_ERR_INVALID_ARG;
    }
    if (s_classifier == nullptr || !s_classifier->ready()) {
        return ESP_ERR_INVALID_STATE;
    }
    if (size_bytes != MP_CAMERA_SNAPSHOT_BYTES) {
        return ESP_ERR_INVALID_SIZE;
    }
    const int64_t started_us = esp_timer_get_time();
    const dl::image::img_t image = {
        .data = const_cast<uint8_t *>(rgb565be),
        .width = MP_CAMERA_WIDTH,
        .height = MP_CAMERA_HEIGHT,
        .pix_type = dl::image::DL_IMAGE_PIX_TYPE_RGB565BE,
    };
    dl::Model *model = s_classifier->get_raw_model();
    const std::vector<int> input_shape = model->get_input()->get_shape();
    if (input_shape.size() != 4) {
        return ESP_ERR_INVALID_STATE;
    }
    *result = s_classifier->run_timed(image, input_shape);
    if (result->label == nullptr) {
        return ESP_FAIL;
    }
    result->elapsed_us = esp_timer_get_time() - started_us;
    ESP_LOGI(kTag,
             "[INFER] result=ESP_OK label=%s confidence=%.6f second_confidence=%.6f "
             "elapsed_us=%lld preprocess_us=%lld model_us=%lld postprocess_us=%lld",
             result->label, result->confidence, result->second_confidence,
             static_cast<long long>(result->elapsed_us),
             static_cast<long long>(result->preprocess_us),
             static_cast<long long>(result->model_us),
             static_cast<long long>(result->postprocess_us));
    return ESP_OK;
}

esp_err_t mp_classifier_start_configured(void)
{
#if defined(MP_MODEL_MODE_EMBED)
    const size_t embedded_bytes = (size_t)(catdog_model_end - catdog_model_start);
    const uintptr_t embedded_addr = reinterpret_cast<uintptr_t>(catdog_model_start);
    ESP_LOGI(kTag,
             "[INFER] source=flash_rodata embedded_bytes=%u addr=0x%08x align16=%d",
             static_cast<unsigned>(embedded_bytes), static_cast<unsigned>(embedded_addr),
             (embedded_addr & 0xf) == 0 ? 1 : 0);
    return mp_classifier_start(reinterpret_cast<const char *>(catdog_model_start),
                               MP_CLASSIFIER_LOCATION_FLASH_RODATA);
#elif defined(MP_MODEL_MODE_SDCARD)
    ESP_LOGI(kTag, "[INFER] source=sdcard path=%s", MP_CLASSIFIER_SDCARD_MODEL_PATH);
    return mp_classifier_start(MP_CLASSIFIER_SDCARD_MODEL_PATH, MP_CLASSIFIER_LOCATION_SDCARD);
#else
    ESP_LOGI(kTag, "[INFER] source=flash_partition label=%s", MP_CLASSIFIER_FLASH_PARTITION_LABEL);
    return mp_classifier_start(MP_CLASSIFIER_FLASH_PARTITION_LABEL,
                               MP_CLASSIFIER_LOCATION_FLASH_PARTITION);
#endif
}

bool mp_classifier_is_ready(void)
{
    return s_classifier != nullptr && s_classifier->ready();
}

void mp_classifier_stop(void)
{
    delete s_classifier;
    s_classifier = nullptr;
}
