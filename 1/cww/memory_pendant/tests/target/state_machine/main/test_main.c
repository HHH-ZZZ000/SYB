#include "esp_err.h"
#include "mp_state_machine.h"
#include "unity.h"

static mp_flow_event_t make_event(mp_flow_event_type_t type, uint32_t session_id, uint32_t epoch)
{
    mp_flow_event_t event = {
        .type = type,
        .source = MP_EVENT_SOURCE_CONTROLLER,
        .session_id = session_id,
        .epoch = epoch,
        .command_id = 0,
        .error = ESP_OK,
    };
    return event;
}

static void assert_dispatch(mp_flow_t *flow, const mp_flow_event_t *event,
                            mp_flow_result_t expected_result,
                            mp_flow_state_t expected_state)
{
    mp_flow_change_t change = {0};
    const mp_flow_result_t result = mp_flow_dispatch(flow, event, &change);
    TEST_ASSERT_EQUAL(expected_result, result);
    TEST_ASSERT_EQUAL(expected_state, flow->state);
    TEST_ASSERT_EQUAL(expected_result, change.result);
    TEST_ASSERT_EQUAL(expected_state, change.current_state);
}

static void test_wake_command_happy_path(void)
{
    mp_flow_t flow;
    mp_flow_init(&flow);
    TEST_ASSERT_EQUAL(MP_FLOW_IDLE, flow.state);

    mp_flow_event_t event = make_event(MP_FLOW_EVENT_WAKE, 11, 7);
    event.source = MP_EVENT_SOURCE_WAKENET;
    assert_dispatch(&flow, &event, MP_FLOW_ACCEPTED, MP_FLOW_LISTENING);

    event = make_event(MP_FLOW_EVENT_COMMAND, 11, 7);
    event.source = MP_EVENT_SOURCE_MULTINET;
    event.command_id = 2;
    assert_dispatch(&flow, &event, MP_FLOW_ACCEPTED, MP_FLOW_COMMAND);
    TEST_ASSERT_EQUAL(2, flow.command_id);

    const mp_flow_state_t destinations[] = {
        MP_FLOW_CAPTURE, MP_FLOW_RECORD, MP_FLOW_INFER, MP_FLOW_SAVE, MP_FLOW_FEEDBACK,
    };
    for (unsigned i = 0; i < sizeof(destinations) / sizeof(destinations[0]); ++i) {
        event = make_event(MP_FLOW_EVENT_ACTION_DONE, 11, 7);
        assert_dispatch(&flow, &event, MP_FLOW_ACCEPTED, destinations[i]);
    }
    TEST_ASSERT_EQUAL(ESP_OK, flow.last_error);

    event = make_event(MP_FLOW_EVENT_FEEDBACK_DONE, 11, 7);
    assert_dispatch(&flow, &event, MP_FLOW_ACCEPTED, MP_FLOW_IDLE);
    TEST_ASSERT_EQUAL(0, flow.session_id);
    TEST_ASSERT_EQUAL(0, flow.epoch);
    TEST_ASSERT_EQUAL(MP_EVENT_SOURCE_NONE, flow.source);
}

static void test_button_reuses_action_chain(void)
{
    mp_flow_t flow;
    mp_flow_init(&flow);
    mp_flow_event_t event = make_event(MP_FLOW_EVENT_BUTTON, 12, 0);
    event.source = MP_EVENT_SOURCE_BUTTON;
    assert_dispatch(&flow, &event, MP_FLOW_ACCEPTED, MP_FLOW_COMMAND);
    TEST_ASSERT_EQUAL(MP_EVENT_SOURCE_BUTTON, flow.source);
    TEST_ASSERT_EQUAL(0, flow.command_id);

    event = make_event(MP_FLOW_EVENT_ACTION_DONE, 12, 0);
    assert_dispatch(&flow, &event, MP_FLOW_ACCEPTED, MP_FLOW_CAPTURE);
}

static void test_duplicate_stale_and_invalid_events(void)
{
    mp_flow_t flow;
    mp_flow_init(&flow);
    mp_flow_event_t event = make_event(MP_FLOW_EVENT_WAKE, 21, 3);
    event.source = MP_EVENT_SOURCE_WAKENET;
    assert_dispatch(&flow, &event, MP_FLOW_ACCEPTED, MP_FLOW_LISTENING);

    assert_dispatch(&flow, &event, MP_FLOW_IGNORED_DUPLICATE, MP_FLOW_LISTENING);

    event = make_event(MP_FLOW_EVENT_COMMAND, 22, 3);
    event.source = MP_EVENT_SOURCE_MULTINET;
    event.command_id = 1;
    assert_dispatch(&flow, &event, MP_FLOW_IGNORED_STALE, MP_FLOW_LISTENING);

    event = make_event(MP_FLOW_EVENT_COMMAND, 21, 3);
    event.source = MP_EVENT_SOURCE_MULTINET;
    event.command_id = 4;
    assert_dispatch(&flow, &event, MP_FLOW_REJECTED_INVALID, MP_FLOW_LISTENING);

    event = make_event(MP_FLOW_EVENT_TIMEOUT, 22, 3);
    assert_dispatch(&flow, &event, MP_FLOW_IGNORED_STALE, MP_FLOW_LISTENING);

    event = make_event(MP_FLOW_EVENT_TIMEOUT, 21, 3);
    assert_dispatch(&flow, &event, MP_FLOW_ACCEPTED, MP_FLOW_FEEDBACK);
    TEST_ASSERT_EQUAL(ESP_ERR_TIMEOUT, flow.last_error);
}

static void test_busy_button_does_not_replace_session(void)
{
    mp_flow_t flow;
    mp_flow_init(&flow);
    mp_flow_event_t event = make_event(MP_FLOW_EVENT_WAKE, 31, 9);
    event.source = MP_EVENT_SOURCE_WAKENET;
    assert_dispatch(&flow, &event, MP_FLOW_ACCEPTED, MP_FLOW_LISTENING);

    event = make_event(MP_FLOW_EVENT_BUTTON, 0, 9);
    event.source = MP_EVENT_SOURCE_BUTTON;
    assert_dispatch(&flow, &event, MP_FLOW_IGNORED_BUSY, MP_FLOW_LISTENING);
    TEST_ASSERT_EQUAL(31, flow.session_id);
    TEST_ASSERT_EQUAL(MP_EVENT_SOURCE_WAKENET, flow.source);
}

static void test_every_action_failure_enters_feedback(void)
{
    const mp_flow_state_t states[] = {
        MP_FLOW_COMMAND, MP_FLOW_CAPTURE, MP_FLOW_RECORD, MP_FLOW_INFER, MP_FLOW_SAVE,
    };
    for (unsigned i = 0; i < sizeof(states) / sizeof(states[0]); ++i) {
        mp_flow_t flow;
        mp_flow_init(&flow);
        flow.state = states[i];
        flow.session_id = 41;
        flow.epoch = 4;
        flow.source = MP_EVENT_SOURCE_MULTINET;

        mp_flow_event_t event = make_event(MP_FLOW_EVENT_ACTION_FAILED, 41, 4);
        event.error = ESP_ERR_NO_MEM;
        assert_dispatch(&flow, &event, MP_FLOW_ACCEPTED, MP_FLOW_FEEDBACK);
        TEST_ASSERT_EQUAL(ESP_ERR_NO_MEM, flow.last_error);

        event = make_event(MP_FLOW_EVENT_FEEDBACK_DONE, 41, 4);
        assert_dispatch(&flow, &event, MP_FLOW_ACCEPTED, MP_FLOW_IDLE);
        TEST_ASSERT_EQUAL(ESP_OK, flow.last_error);
    }
}

static void test_stale_completion_cannot_advance_new_session(void)
{
    mp_flow_t flow;
    mp_flow_init(&flow);
    flow.state = MP_FLOW_CAPTURE;
    flow.session_id = 51;
    flow.epoch = 8;
    mp_flow_event_t event = make_event(MP_FLOW_EVENT_ACTION_DONE, 50, 8);
    assert_dispatch(&flow, &event, MP_FLOW_IGNORED_STALE, MP_FLOW_CAPTURE);
}

void app_main(void)
{
    UNITY_BEGIN();
    RUN_TEST(test_wake_command_happy_path);
    RUN_TEST(test_button_reuses_action_chain);
    RUN_TEST(test_duplicate_stale_and_invalid_events);
    RUN_TEST(test_busy_button_does_not_replace_session);
    RUN_TEST(test_every_action_failure_enters_feedback);
    RUN_TEST(test_stale_completion_cannot_advance_new_session);
    UNITY_END();
}
