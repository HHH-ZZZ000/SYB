#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "esp_err.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    MP_FLOW_IDLE = 0,
    MP_FLOW_LISTENING,
    MP_FLOW_COMMAND,
    MP_FLOW_CAPTURE,
    MP_FLOW_RECORD,
    MP_FLOW_INFER,
    MP_FLOW_SAVE,
    MP_FLOW_FEEDBACK,
} mp_flow_state_t;

typedef enum {
    MP_FLOW_EVENT_WAKE = 0,
    MP_FLOW_EVENT_COMMAND,
    MP_FLOW_EVENT_BUTTON,
    MP_FLOW_EVENT_ACTION_DONE,
    MP_FLOW_EVENT_ACTION_FAILED,
    MP_FLOW_EVENT_TIMEOUT,
    MP_FLOW_EVENT_FEEDBACK_DONE,
    MP_FLOW_EVENT_CANCEL,
} mp_flow_event_type_t;

typedef enum {
    MP_EVENT_SOURCE_NONE = 0,
    MP_EVENT_SOURCE_WAKENET,
    MP_EVENT_SOURCE_MULTINET,
    MP_EVENT_SOURCE_BUTTON,
    MP_EVENT_SOURCE_CONTROLLER,
    MP_EVENT_SOURCE_TEST,
} mp_event_source_t;

typedef enum {
    MP_FLOW_ACCEPTED = 0,
    MP_FLOW_IGNORED_BUSY,
    MP_FLOW_IGNORED_STALE,
    MP_FLOW_IGNORED_DUPLICATE,
    MP_FLOW_REJECTED_INVALID,
} mp_flow_result_t;

typedef struct {
    mp_flow_event_type_t type;
    mp_event_source_t source;
    uint32_t session_id;
    uint32_t epoch;
    int command_id;
    esp_err_t error;
} mp_flow_event_t;

typedef struct {
    mp_flow_state_t state;
    uint32_t session_id;
    uint32_t epoch;
    int command_id;
    mp_event_source_t source;
    esp_err_t last_error;
} mp_flow_t;

typedef struct {
    mp_flow_result_t result;
    mp_flow_state_t previous_state;
    mp_flow_state_t current_state;
    uint32_t previous_session_id;
    uint32_t current_session_id;
} mp_flow_change_t;

void mp_flow_init(mp_flow_t *flow);
mp_flow_result_t mp_flow_dispatch(mp_flow_t *flow,
                                  const mp_flow_event_t *event,
                                  mp_flow_change_t *change);
bool mp_flow_state_has_action(mp_flow_state_t state);
bool mp_flow_state_allows_failure(mp_flow_state_t state);
const char *mp_flow_state_name(mp_flow_state_t state);
const char *mp_flow_event_name(mp_flow_event_type_t event);
const char *mp_flow_source_name(mp_event_source_t source);
const char *mp_flow_result_name(mp_flow_result_t result);

#ifdef __cplusplus
}
#endif
