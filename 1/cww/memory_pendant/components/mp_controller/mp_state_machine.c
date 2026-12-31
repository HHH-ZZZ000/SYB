#include "mp_state_machine.h"

#include <stddef.h>

typedef struct {
    mp_flow_state_t from;
    mp_flow_event_type_t event;
    mp_flow_state_t to;
} mp_transition_t;

#define MP_TRANSITION(from, event, to) {from, event, to},
#define MP_ACTION_STATE(state)
#define MP_FAILURE_STATE(state)
static const mp_transition_t kTransitions[] = {
#include "state_machine_table.inc"
};
#undef MP_TRANSITION
#undef MP_ACTION_STATE
#undef MP_FAILURE_STATE

static bool source_is(mp_event_source_t actual, mp_event_source_t expected)
{
    return actual == expected || actual == MP_EVENT_SOURCE_TEST;
}

static bool session_matches(const mp_flow_t *flow, const mp_flow_event_t *event)
{
    return event->session_id == flow->session_id && event->epoch == flow->epoch;
}

void mp_flow_init(mp_flow_t *flow)
{
    if (flow == NULL) {
        return;
    }
    *flow = (mp_flow_t){
        .state = MP_FLOW_IDLE,
        .session_id = 0,
        .epoch = 0,
        .command_id = 0,
        .source = MP_EVENT_SOURCE_NONE,
        .last_error = ESP_OK,
    };
}

bool mp_flow_state_has_action(mp_flow_state_t state)
{
    switch (state) {
#define MP_TRANSITION(from, event, to)
#define MP_ACTION_STATE(action_state) case action_state:
#define MP_FAILURE_STATE(state)
#include "state_machine_table.inc"
#undef MP_TRANSITION
#undef MP_ACTION_STATE
#undef MP_FAILURE_STATE
        return true;
    default:
        return false;
    }
}

bool mp_flow_state_allows_failure(mp_flow_state_t state)
{
    switch (state) {
#define MP_TRANSITION(from, event, to)
#define MP_ACTION_STATE(state)
#define MP_FAILURE_STATE(failure_state) case failure_state:
#include "state_machine_table.inc"
#undef MP_TRANSITION
#undef MP_ACTION_STATE
#undef MP_FAILURE_STATE
        return true;
    default:
        return false;
    }
}

mp_flow_result_t mp_flow_dispatch(mp_flow_t *flow,
                                  const mp_flow_event_t *event,
                                  mp_flow_change_t *change)
{
    if (flow == NULL || event == NULL || change == NULL) {
        return MP_FLOW_REJECTED_INVALID;
    }

    change->previous_state = flow->state;
    change->current_state = flow->state;
    change->previous_session_id = flow->session_id;
    change->current_session_id = flow->session_id;

    mp_flow_result_t rejection = MP_FLOW_ACCEPTED;
    if (flow->state != MP_FLOW_IDLE && event->session_id != 0 &&
        (event->session_id != flow->session_id || event->epoch != flow->epoch)) {
        rejection = MP_FLOW_IGNORED_STALE;
    } else {
        switch (event->type) {
        case MP_FLOW_EVENT_WAKE:
            if (flow->state == MP_FLOW_LISTENING && session_matches(flow, event)) {
                rejection = MP_FLOW_IGNORED_DUPLICATE;
            } else if (flow->state != MP_FLOW_IDLE) {
                rejection = MP_FLOW_IGNORED_BUSY;
            } else if (!source_is(event->source, MP_EVENT_SOURCE_WAKENET) ||
                       event->session_id == 0) {
                rejection = MP_FLOW_REJECTED_INVALID;
            }
            break;
        case MP_FLOW_EVENT_BUTTON:
            if (flow->state != MP_FLOW_IDLE) {
                rejection = MP_FLOW_IGNORED_BUSY;
            } else if (!source_is(event->source, MP_EVENT_SOURCE_BUTTON) ||
                       event->session_id == 0) {
                rejection = MP_FLOW_REJECTED_INVALID;
            }
            break;
        case MP_FLOW_EVENT_COMMAND:
            if (flow->state != MP_FLOW_LISTENING) {
                rejection = MP_FLOW_IGNORED_BUSY;
            } else if (!source_is(event->source, MP_EVENT_SOURCE_MULTINET) ||
                       !session_matches(flow, event) || event->command_id < 1 ||
                       event->command_id > 3) {
                rejection = MP_FLOW_REJECTED_INVALID;
            }
            break;
        case MP_FLOW_EVENT_ACTION_DONE:
            if (!source_is(event->source, MP_EVENT_SOURCE_CONTROLLER) ||
                !mp_flow_state_has_action(flow->state) || !session_matches(flow, event)) {
                rejection = MP_FLOW_REJECTED_INVALID;
            }
            break;
        case MP_FLOW_EVENT_ACTION_FAILED:
            if (!source_is(event->source, MP_EVENT_SOURCE_CONTROLLER) ||
                !mp_flow_state_allows_failure(flow->state) || !session_matches(flow, event)) {
                rejection = MP_FLOW_REJECTED_INVALID;
            }
            break;
        case MP_FLOW_EVENT_CANCEL:
            if (!source_is(event->source, MP_EVENT_SOURCE_MULTINET) ||
                flow->state != MP_FLOW_LISTENING || !session_matches(flow, event)) {
                rejection = MP_FLOW_REJECTED_INVALID;
            }
            break;
        case MP_FLOW_EVENT_TIMEOUT:
            if (!source_is(event->source, MP_EVENT_SOURCE_CONTROLLER) ||
                flow->state != MP_FLOW_LISTENING || !session_matches(flow, event)) {
                rejection = MP_FLOW_REJECTED_INVALID;
            }
            break;
        case MP_FLOW_EVENT_FEEDBACK_DONE:
            if (!source_is(event->source, MP_EVENT_SOURCE_CONTROLLER) ||
                flow->state != MP_FLOW_FEEDBACK || !session_matches(flow, event)) {
                rejection = MP_FLOW_REJECTED_INVALID;
            }
            break;
        default:
            rejection = MP_FLOW_REJECTED_INVALID;
            break;
        }
    }

    if (rejection != MP_FLOW_ACCEPTED) {
        change->result = rejection;
        return rejection;
    }

    mp_flow_state_t destination = flow->state;
    if (event->type == MP_FLOW_EVENT_ACTION_FAILED) {
        destination = MP_FLOW_FEEDBACK;
    } else {
        for (size_t i = 0; i < sizeof(kTransitions) / sizeof(kTransitions[0]); ++i) {
            if (kTransitions[i].from == flow->state && kTransitions[i].event == event->type) {
                destination = kTransitions[i].to;
                break;
            }
        }
    }

    if (destination == flow->state) {
        change->result = MP_FLOW_REJECTED_INVALID;
        return change->result;
    }

    flow->state = destination;
    switch (event->type) {
    case MP_FLOW_EVENT_WAKE:
    case MP_FLOW_EVENT_BUTTON:
        flow->session_id = event->session_id;
        flow->epoch = event->epoch;
        flow->source = event->source;
        flow->command_id = 0;
        flow->last_error = ESP_OK;
        break;
    case MP_FLOW_EVENT_COMMAND:
        flow->source = event->source;
        flow->command_id = event->command_id;
        flow->last_error = ESP_OK;
        break;
    case MP_FLOW_EVENT_ACTION_FAILED:
        flow->last_error = event->error == ESP_OK ? ESP_FAIL : event->error;
        break;
    case MP_FLOW_EVENT_TIMEOUT:
        flow->last_error = ESP_ERR_TIMEOUT;
        break;
    case MP_FLOW_EVENT_CANCEL:
        flow->last_error = ESP_ERR_NOT_FINISHED;
        break;
    case MP_FLOW_EVENT_FEEDBACK_DONE:
        flow->session_id = 0;
        flow->epoch = 0;
        flow->command_id = 0;
        flow->source = MP_EVENT_SOURCE_NONE;
        flow->last_error = ESP_OK;
        break;
    default:
        break;
    }

    change->result = MP_FLOW_ACCEPTED;
    change->current_state = flow->state;
    change->current_session_id = flow->session_id;
    return change->result;
}

const char *mp_flow_state_name(mp_flow_state_t state)
{
    switch (state) {
    case MP_FLOW_IDLE: return "IDLE";
    case MP_FLOW_LISTENING: return "LISTENING";
    case MP_FLOW_COMMAND: return "COMMAND";
    case MP_FLOW_CAPTURE: return "CAPTURE";
    case MP_FLOW_RECORD: return "RECORD";
    case MP_FLOW_INFER: return "INFER";
    case MP_FLOW_SAVE: return "SAVE";
    case MP_FLOW_FEEDBACK: return "FEEDBACK";
    default: return "UNKNOWN";
    }
}

const char *mp_flow_event_name(mp_flow_event_type_t event)
{
    switch (event) {
    case MP_FLOW_EVENT_WAKE: return "WAKE";
    case MP_FLOW_EVENT_COMMAND: return "COMMAND";
    case MP_FLOW_EVENT_BUTTON: return "BUTTON";
    case MP_FLOW_EVENT_ACTION_DONE: return "ACTION_DONE";
    case MP_FLOW_EVENT_ACTION_FAILED: return "ACTION_FAILED";
    case MP_FLOW_EVENT_TIMEOUT: return "TIMEOUT";
    case MP_FLOW_EVENT_FEEDBACK_DONE: return "FEEDBACK_DONE";
    case MP_FLOW_EVENT_CANCEL: return "CANCEL";
    default: return "UNKNOWN";
    }
}

const char *mp_flow_source_name(mp_event_source_t source)
{
    switch (source) {
    case MP_EVENT_SOURCE_NONE: return "none";
    case MP_EVENT_SOURCE_WAKENET: return "wakenet";
    case MP_EVENT_SOURCE_MULTINET: return "multinet";
    case MP_EVENT_SOURCE_BUTTON: return "button";
    case MP_EVENT_SOURCE_CONTROLLER: return "controller";
    case MP_EVENT_SOURCE_TEST: return "test";
    default: return "unknown";
    }
}

const char *mp_flow_result_name(mp_flow_result_t result)
{
    switch (result) {
    case MP_FLOW_ACCEPTED: return "accepted";
    case MP_FLOW_IGNORED_BUSY: return "busy";
    case MP_FLOW_IGNORED_STALE: return "stale";
    case MP_FLOW_IGNORED_DUPLICATE: return "duplicate";
    case MP_FLOW_REJECTED_INVALID: return "invalid";
    default: return "unknown";
    }
}
