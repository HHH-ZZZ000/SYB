#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

#define MP_CLASSIFIER_MODEL_BYTES 2372224U
#define MP_CLASSIFIER_MODEL_SHA256 \
    "a6a75a1c76a976015bffff6b2fc7a1a2db825c255b29accdb6c2944e9a64f24f"
#define MP_CLASSIFIER_FLASH_PARTITION_LABEL "catdog"
#define MP_CLASSIFIER_SDCARD_MODEL_PATH "/sdcard/memory_pendant/models/catdog_mobilenet_v2.espdl"

typedef enum {
    MP_CLASSIFIER_LOCATION_FLASH_RODATA,
    MP_CLASSIFIER_LOCATION_FLASH_PARTITION,
    MP_CLASSIFIER_LOCATION_SDCARD,
} mp_classifier_location_t;

typedef struct {
    const char *label;
    float confidence;
    float second_confidence;
    int64_t preprocess_us;
    int64_t model_us;
    int64_t postprocess_us;
    int64_t elapsed_us;
    uint32_t input_width;
    uint32_t input_height;
    uint32_t input_channels;
    uint32_t output_count;
} mp_classifier_result_t;

esp_err_t mp_classifier_start(const char *source, mp_classifier_location_t location);

/* Starts the classifier with the model source selected at build time
 * (partition by default, MP_MODEL_MODE=embed|sdcard for the storage study). */
esp_err_t mp_classifier_start_configured(void);

esp_err_t mp_classifier_run(const uint8_t *rgb565be, size_t size_bytes,
                            mp_classifier_result_t *result);

bool mp_classifier_is_ready(void);

/* Releases model, pre/postprocessor and all model-owned working memory. */
void mp_classifier_stop(void);

#ifdef __cplusplus
}
#endif
