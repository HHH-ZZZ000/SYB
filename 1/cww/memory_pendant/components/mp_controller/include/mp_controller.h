#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "esp_err.h"
#include "mp_state_machine.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef esp_err_t (*mp_controller_action_fn)(void *user_context, const mp_flow_t *flow);
typedef void (*mp_controller_state_fn)(void *user_context,
                                       const mp_flow_t *flow,
                                       mp_flow_state_t previous_state);

typedef struct {
    void *user_context;
    mp_controller_action_fn action;
    mp_controller_action_fn feedback;
    mp_controller_state_fn on_state;
    uint32_t listen_timeout_ms;
    uint32_t feedback_hold_ms;
    uint32_t queue_length;
    uint32_t task_stack_size;
    uint32_t task_priority;
} mp_controller_config_t;

esp_err_t mp_controller_start(const mp_controller_config_t *config);
esp_err_t mp_controller_post_event(const mp_flow_event_t *event, uint32_t wait_ms);
bool mp_controller_get_flow(mp_flow_t *flow);

#ifdef __cplusplus
}
#endif
