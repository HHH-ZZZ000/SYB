#pragma once
#ifdef __cplusplus
extern "C" {
#endif
typedef enum {
    TARGET_INFERENCE_NOT_HANDLED,
    TARGET_INFERENCE_SUCCESS,
    TARGET_INFERENCE_ERROR,
} target_inference_status_t;

target_inference_status_t target_inference_command(const char *command);
#ifdef __cplusplus
}
#endif
