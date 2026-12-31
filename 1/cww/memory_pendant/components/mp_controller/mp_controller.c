#include "mp_controller.h"

#include <stdbool.h>
#include <stddef.h>

#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/task.h"
#include "mp_observe.h"

static const char *kTag = "mp_controller";

typedef struct {
    mp_controller_config_t config;
    mp_flow_t flow;
    QueueHandle_t queue;
    TaskHandle_t task;
    uint32_t next_session_id;
    bool started;
} mp_controller_context_t;

static mp_controller_context_t s_controller;
static portMUX_TYPE s_lock = portMUX_INITIALIZER_UNLOCKED;

static esp_err_t public_event_precheck(const mp_flow_event_t *event)
{
    if (event == NULL || s_controller.queue == NULL ||
        (event->type != MP_FLOW_EVENT_WAKE && event->type != MP_FLOW_EVENT_COMMAND &&
         event->type != MP_FLOW_EVENT_BUTTON && event->type != MP_FLOW_EVENT_CANCEL)) {
        return ESP_ERR_INVALID_ARG;
    }

    esp_err_t result = ESP_OK;
    taskENTER_CRITICAL(&s_lock);
    const mp_flow_state_t state = s_controller.flow.state;
    if (event->type == MP_FLOW_EVENT_COMMAND || event->type == MP_FLOW_EVENT_CANCEL) {
        if (state != MP_FLOW_LISTENING) {
            result = ESP_ERR_INVALID_STATE;
        } else if ((event->session_id != 0 && event->session_id != s_controller.flow.session_id) ||
                   event->epoch != s_controller.flow.epoch) {
            result = ESP_ERR_NOT_FOUND;
        }
    } else if (state != MP_FLOW_IDLE) {
        result = ESP_ERR_INVALID_STATE;
    }
    taskEXIT_CRITICAL(&s_lock);
    return result;
}

esp_err_t mp_controller_post_event(const mp_flow_event_t *event, uint32_t wait_ms)
{
    if (!s_controller.started) {
        return ESP_ERR_INVALID_STATE;
    }
    esp_err_t result = public_event_precheck(event);
    if (result != ESP_OK) {
        ESP_LOGI(kTag, "[EVENT] type=%s source=%s session=%lu epoch=%lu command=%d result=%s",
                 event == NULL ? "UNKNOWN" : mp_flow_event_name(event->type),
                 event == NULL ? "unknown" : mp_flow_source_name(event->source),
                 event == NULL ? 0UL : (unsigned long)event->session_id,
                 event == NULL ? 0UL : (unsigned long)event->epoch,
                 event == NULL ? 0 : event->command_id,
                 result == ESP_ERR_NOT_FOUND ? "stale" : "rejected");
        return result;
    }
    if (xQueueSend(s_controller.queue, event, pdMS_TO_TICKS(wait_ms)) != pdPASS) {
        return ESP_ERR_TIMEOUT;
    }
    return ESP_OK;
}

bool mp_controller_get_flow(mp_flow_t *flow)
{
    if (flow == NULL || !s_controller.started) {
        return false;
    }
    taskENTER_CRITICAL(&s_lock);
    *flow = s_controller.flow;
    taskEXIT_CRITICAL(&s_lock);
    return true;
}

static void process_event(mp_flow_event_t event)
{
    mp_flow_change_t change = {0};
    mp_flow_t snapshot;

    taskENTER_CRITICAL(&s_lock);
    if ((event.type == MP_FLOW_EVENT_WAKE || event.type == MP_FLOW_EVENT_BUTTON) &&
        event.session_id == 0) {
        s_controller.next_session_id++;
        if (s_controller.next_session_id == 0) {
            s_controller.next_session_id = 1;
        }
        event.session_id = s_controller.next_session_id;
    }
    if ((event.type == MP_FLOW_EVENT_COMMAND || event.type == MP_FLOW_EVENT_CANCEL) &&
        event.session_id == 0 && s_controller.flow.state == MP_FLOW_LISTENING) {
        event.session_id = s_controller.flow.session_id;
    }
    mp_flow_dispatch(&s_controller.flow, &event, &change);
    snapshot = s_controller.flow;
    taskEXIT_CRITICAL(&s_lock);

    ESP_LOGI(kTag, "[EVENT] type=%s source=%s session=%lu epoch=%lu command=%d result=%s",
             mp_flow_event_name(event.type), mp_flow_source_name(event.source),
             (unsigned long)event.session_id, (unsigned long)event.epoch,
             event.command_id, mp_flow_result_name(change.result));
    if (change.result != MP_FLOW_ACCEPTED) {
        return;
    }

    ESP_LOGI(kTag, "[STATE] from=%s to=%s session=%lu source=%s command=%d error=%s",
             mp_flow_state_name(change.previous_state), mp_flow_state_name(snapshot.state),
             (unsigned long)snapshot.session_id, mp_flow_source_name(snapshot.source),
             snapshot.command_id, esp_err_to_name(snapshot.last_error));
    if (s_controller.config.on_state != NULL) {
        s_controller.config.on_state(s_controller.config.user_context, &snapshot,
                                     change.previous_state);
    }
    mp_observe_log_memory(mp_flow_state_name(snapshot.state), snapshot.session_id);

    mp_controller_action_fn action = NULL;
    if (mp_flow_state_has_action(snapshot.state)) {
        action = s_controller.config.action;
    } else if (snapshot.state == MP_FLOW_FEEDBACK) {
        action = s_controller.config.feedback;
    }
    if (action == NULL) {
        return;
    }

    const int64_t started_us = esp_timer_get_time();
    esp_err_t action_result = action(s_controller.config.user_context, &snapshot);
    const int64_t elapsed_us = esp_timer_get_time() - started_us;
    ESP_LOGI(kTag, "[PERF] stage=%s session=%lu elapsed_us=%lld result=%s",
             mp_flow_state_name(snapshot.state), (unsigned long)snapshot.session_id,
             (long long)elapsed_us, esp_err_to_name(action_result));

    if (mp_flow_state_has_action(snapshot.state)) {
        mp_flow_event_t completion = {
            .type = action_result == ESP_OK ? MP_FLOW_EVENT_ACTION_DONE : MP_FLOW_EVENT_ACTION_FAILED,
            .source = MP_EVENT_SOURCE_CONTROLLER,
            .session_id = snapshot.session_id,
            .epoch = snapshot.epoch,
            .command_id = snapshot.command_id,
            .error = action_result,
        };
        process_event(completion);
    } else if (action_result != ESP_OK) {
        ESP_LOGE(kTag, "[ERROR] stage=FEEDBACK session=%lu error=%s; returning to IDLE remains scheduled",
                 (unsigned long)snapshot.session_id, esp_err_to_name(action_result));
    }
}

static TickType_t wait_for_state(const mp_flow_t *flow)
{
    if (flow->state == MP_FLOW_LISTENING) {
        return pdMS_TO_TICKS(s_controller.config.listen_timeout_ms);
    }
    if (flow->state == MP_FLOW_FEEDBACK) {
        return pdMS_TO_TICKS(s_controller.config.feedback_hold_ms);
    }
    return portMAX_DELAY;
}

static void controller_task(void *argument)
{
    (void)argument;
    ESP_LOGI(kTag, "[BOOT] controller=ready single_writer=true");
    mp_flow_t initial;
    if (mp_controller_get_flow(&initial) && s_controller.config.on_state != NULL) {
        s_controller.config.on_state(s_controller.config.user_context, &initial, MP_FLOW_IDLE);
    }
    mp_observe_log_memory("IDLE", 0);

    for (;;) {
        mp_flow_t before_wait;
        if (!mp_controller_get_flow(&before_wait)) {
            vTaskDelete(NULL);
            return;
        }
        const TickType_t wait_ticks = wait_for_state(&before_wait);
        mp_flow_event_t event;
        if (xQueueReceive(s_controller.queue, &event, wait_ticks) == pdPASS) {
            process_event(event);
            continue;
        }

        mp_flow_t after_wait;
        if (!mp_controller_get_flow(&after_wait) || after_wait.state != before_wait.state ||
            after_wait.session_id != before_wait.session_id ||
            after_wait.epoch != before_wait.epoch) {
            continue;
        }
        if (after_wait.state == MP_FLOW_LISTENING) {
            mp_flow_event_t timeout = {
                .type = MP_FLOW_EVENT_TIMEOUT,
                .source = MP_EVENT_SOURCE_CONTROLLER,
                .session_id = after_wait.session_id,
                .epoch = after_wait.epoch,
                .command_id = after_wait.command_id,
                .error = ESP_ERR_TIMEOUT,
            };
            process_event(timeout);
        } else if (after_wait.state == MP_FLOW_FEEDBACK) {
            mp_flow_event_t done = {
                .type = MP_FLOW_EVENT_FEEDBACK_DONE,
                .source = MP_EVENT_SOURCE_CONTROLLER,
                .session_id = after_wait.session_id,
                .epoch = after_wait.epoch,
                .command_id = after_wait.command_id,
                .error = ESP_OK,
            };
            process_event(done);
        }
    }
}

esp_err_t mp_controller_start(const mp_controller_config_t *config)
{
    if (config == NULL || config->action == NULL || s_controller.started) {
        return config != NULL && s_controller.started ? ESP_ERR_INVALID_STATE : ESP_ERR_INVALID_ARG;
    }

    s_controller.config = *config;
    if (s_controller.config.listen_timeout_ms == 0) {
        s_controller.config.listen_timeout_ms = 8000;
    }
    if (s_controller.config.feedback_hold_ms == 0) {
        s_controller.config.feedback_hold_ms = 1000;
    }
    if (s_controller.config.queue_length == 0) {
        s_controller.config.queue_length = 8;
    }
    if (s_controller.config.task_stack_size == 0) {
        s_controller.config.task_stack_size = 6144;
    }
    if (s_controller.config.task_priority == 0) {
        s_controller.config.task_priority = 5;
    }
    mp_flow_init(&s_controller.flow);
    s_controller.next_session_id = 0;
    s_controller.queue = xQueueCreate(s_controller.config.queue_length, sizeof(mp_flow_event_t));
    if (s_controller.queue == NULL) {
        return ESP_ERR_NO_MEM;
    }

    s_controller.started = true;
    const BaseType_t task_result = xTaskCreate(controller_task, "mp_controller",
                                                s_controller.config.task_stack_size, NULL,
                                                s_controller.config.task_priority, &s_controller.task);
    if (task_result != pdPASS) {
        s_controller.started = false;
        vQueueDelete(s_controller.queue);
        s_controller.queue = NULL;
        s_controller.task = NULL;
        return ESP_ERR_NO_MEM;
    }
    return ESP_OK;
}
