#include "mp_voice.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "esp_afe_sr_iface.h"
#include "esp_afe_sr_models.h"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_mn_iface.h"
#include "esp_mn_models.h"
#include "esp_mn_speech_commands.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "model_path.h"
#include "mp_recorder.h"

#define MP_VOICE_MULTINET_DURATION_MS 8000
#define MP_VOICE_FEED_TASK_STACK 4096
#define MP_VOICE_DETECT_TASK_STACK 12288
#define MP_VOICE_FEED_TASK_PRIO 4
#define MP_VOICE_DETECT_TASK_PRIO 5
#define MP_VOICE_SUSPEND_WAIT_MS 500
/* Front-end only gain for the quiet on-board MEMS mic (+12 dB, saturating).
 * Recording/saved PCM is not modified (mp_recorder keeps the reference shift). */
#define MP_VOICE_MIC_GAIN 4
#define MP_VOICE_WAKE_THRESHOLD 0.45f

typedef struct {
    int command_id;
    const char *pinyin;
    const char *text;
} mp_voice_command_t;

static const mp_voice_command_t kCommands[] = {
    {1, "pai zhao", "拍照"},
    {2, "ji lu", "记录"},
    {3, "qu xiao", "取消"},
};

static const char *kTag = "mp_voice";

static const esp_afe_sr_iface_t *s_afe = NULL;
static esp_afe_sr_data_t *s_afe_data = NULL;
static esp_mn_iface_t *s_mn = NULL;
static model_iface_data_t *s_mn_data = NULL;
static srmodel_list_t *s_models = NULL;
static mp_voice_event_cb_t s_callback = NULL;
static void *s_callback_ctx = NULL;
static TaskHandle_t s_feed_task = NULL;
static TaskHandle_t s_detect_task = NULL;
static int s_feed_chunk = 0;
static int s_feed_channels = 0;
static int s_fetch_chunk = 0;
static volatile bool s_started = false;
static volatile bool s_feed_enabled = false;
static volatile bool s_feed_busy = false;
static volatile bool s_detect_busy = false;
static volatile bool s_listening = false;
static volatile uint32_t s_wake_count = 0;
static volatile uint32_t s_command_count = 0;
static volatile uint32_t s_multinet_timeout_count = 0;
static volatile uint32_t s_feed_chunks = 0;
static volatile uint32_t s_feed_errors = 0;
static volatile uint32_t s_fetch_results = 0;
static volatile uint32_t s_listen_frames = 0;

static const mp_voice_command_t *find_command(int command_id)
{
    for (size_t i = 0; i < sizeof(kCommands) / sizeof(kCommands[0]); ++i) {
        if (kCommands[i].command_id == command_id) {
            return &kCommands[i];
        }
    }
    return NULL;
}

static void log_memory(const char *stage)
{
    ESP_LOGI(kTag,
             "[VOICE_MEM] stage=%s internal_free=%u internal_largest=%u psram_free=%u psram_largest=%u",
             stage, (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
             (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT),
             (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
}

static void voice_feed_task(void *argument)
{
    (void)argument;
    const size_t samples_per_chunk = (size_t)s_feed_chunk * (size_t)s_feed_channels;
    int16_t *buffer = (int16_t *)malloc(samples_per_chunk * sizeof(int16_t));
    if (buffer == NULL) {
        ESP_LOGE(kTag, "[VOICE] feed_task=ESP_ERR_NO_MEM samples_per_chunk=%u",
                 (unsigned)samples_per_chunk);
        s_feed_errors++;
        vTaskDelete(NULL);
        return;
    }
    ESP_LOGI(kTag, "[VOICE] feed_task=ready chunk_samples=%d channels=%d", s_feed_chunk, s_feed_channels);
    for (;;) {
        if (!s_feed_enabled) {
            s_feed_busy = false;
            vTaskDelay(pdMS_TO_TICKS(10));
            continue;
        }
        s_feed_busy = true;
        const esp_err_t read_result = mp_recorder_read_mic(buffer, samples_per_chunk, 1000);
        if (read_result != ESP_OK) {
            s_feed_errors++;
            if (s_feed_errors <= 5 || (s_feed_errors % 50U) == 0) {
                ESP_LOGW(kTag, "[VOICE] feed_read_error=%s count=%lu enabled=%d",
                         esp_err_to_name(read_result), (unsigned long)s_feed_errors, s_feed_enabled);
            }
            s_feed_busy = false;
            vTaskDelay(pdMS_TO_TICKS(10));
            continue;
        }
        if (s_feed_enabled) {
            for (size_t i = 0; i < samples_per_chunk; ++i) {
                int32_t boosted = (int32_t)buffer[i] * MP_VOICE_MIC_GAIN;
                if (boosted > 32767) {
                    boosted = 32767;
                } else if (boosted < -32768) {
                    boosted = -32768;
                }
                buffer[i] = (int16_t)boosted;
            }
            s_afe->feed(s_afe_data, buffer);
            s_feed_chunks++;
        }
        s_feed_busy = false;
    }
}

static void voice_detect_task(void *argument)
{
    (void)argument;
    for (;;) {
        if (!s_feed_enabled || s_afe == NULL || s_afe_data == NULL) {
            vTaskDelay(pdMS_TO_TICKS(20));
            continue;
        }
        s_detect_busy = true;
        afe_fetch_result_t *result = s_afe->fetch_with_delay(s_afe_data, pdMS_TO_TICKS(100));
        s_detect_busy = false;
        if (result == NULL) {
            continue;
        }
        if (result->ret_value == ESP_FAIL) {
            if (s_feed_enabled) {
                ESP_LOGD(kTag, "[VOICE] fetch_empty count=%lu (feeding paused or settling)",
                         (unsigned long)s_fetch_results);
            }
            vTaskDelay(pdMS_TO_TICKS(10));
            continue;
        }
        s_fetch_results++;
        if (!s_listening && (s_fetch_results % 100U) == 0U) {
            ESP_LOGI(kTag,
                     "[VOICE] wait frame=%lu volume=%.1f vad=%d wake_state=%d int_free=%u int_largest=%u "
                     "psram_free=%u psram_largest=%u",
                     (unsigned long)s_fetch_results, (double)result->data_volume,
                     (int)result->vad_state, (int)result->wakeup_state,
                     (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
                     (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT),
                     (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT),
                     (unsigned)heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT));
        }
        if (!s_listening && result->wakeup_state == WAKENET_DETECTED) {
            s_wake_count++;
            s_listening = true;
            s_listen_frames = 0;
            s_afe->disable_wakenet(s_afe_data);
            if (s_mn != NULL && s_mn_data != NULL) {
                s_mn->clean(s_mn_data);
            }
            ESP_LOGI(kTag,
                     "[VOICE] wake=ESP_OK word_index=%d model_index=%d wake_count=%lu volume=%.1f "
                     "state=LISTENING",
                     result->wake_word_index, result->wakenet_model_index,
                     (unsigned long)s_wake_count, (double)result->data_volume);
            /* Stable acceptance marker required by the assignment brief. */
            ESP_LOGI(kTag,
                     "[WAKE] DETECTED word_index=%d model_index=%d wake_count=%lu volume=%.1f "
                     "state=LISTENING",
                     result->wake_word_index, result->wakenet_model_index,
                     (unsigned long)s_wake_count, (double)result->data_volume);
            const esp_err_t callback_result =
                s_callback != NULL ? s_callback(MP_VOICE_EVENT_WAKE, 0, NULL, s_callback_ctx) : ESP_OK;
            if (callback_result != ESP_OK) {
                ESP_LOGE(kTag, "[VOICE] wake_event=rejected error=%s; keep waiting for wake word",
                         esp_err_to_name(callback_result));
                s_listening = false;
                s_afe->enable_wakenet(s_afe_data);
            }
            continue;
        }
        if (s_listening && s_mn != NULL && s_mn_data != NULL) {
            const esp_mn_state_t state = s_mn->detect(s_mn_data, result->data);
            s_listen_frames++;
            if ((s_listen_frames % 30U) == 1U) {
                ESP_LOGI(kTag,
                         "[VOICE] listen frame=%lu vad=%d volume=%.1f mn_state=%d db_free_kb=%u",
                         (unsigned long)s_listen_frames, (int)result->vad_state,
                         (double)result->data_volume, (int)state,
                         (unsigned)(heap_caps_get_free_size(MALLOC_CAP_SPIRAM) / 1024));
            }
            if (state == ESP_MN_STATE_DETECTED) {
                esp_mn_results_t *mn = s_mn->get_results(s_mn_data);
                if (mn != NULL && mn->num > 0) {
                    const int command_id = mn->command_id[0];
                    const mp_voice_command_t *command = find_command(command_id);
                    s_command_count++;
                    s_listening = false;
                    ESP_LOGI(kTag,
                             "[VOICE] command=ESP_OK id=%d text=%s pinyin=\"%s\" wake_count=%lu "
                             "command_count=%lu",
                             command_id, command != NULL ? command->text : "UNKNOWN",
                             mn->string, (unsigned long)s_wake_count,
                             (unsigned long)s_command_count);
                    /* Stable acceptance marker required by the assignment brief. */
                    ESP_LOGI(kTag,
                             "[COMMAND] DETECTED id=%d text=%s pinyin=\"%s\" wake_count=%lu "
                             "command_count=%lu",
                             command_id, command != NULL ? command->text : "UNKNOWN",
                             mn->string, (unsigned long)s_wake_count,
                             (unsigned long)s_command_count);
                    const esp_err_t callback_result =
                        s_callback != NULL
                            ? s_callback(MP_VOICE_EVENT_COMMAND, command_id,
                                         command != NULL ? command->text : "UNKNOWN", s_callback_ctx)
                            : ESP_OK;
                    if (callback_result != ESP_OK) {
                        ESP_LOGW(kTag, "[VOICE] command_event=rejected error=%s",
                                 esp_err_to_name(callback_result));
                    }
                }
            } else if (state == ESP_MN_STATE_TIMEOUT) {
                s_multinet_timeout_count++;
                ESP_LOGW(kTag,
                         "[VOICE] multinet_timeout count=%lu (controller LISTENING timeout closes window)",
                         (unsigned long)s_multinet_timeout_count);
            }
        }
    }
}

esp_err_t mp_voice_start(mp_voice_event_cb_t callback, void *ctx)
{
    if (s_started) {
        return ESP_ERR_INVALID_STATE;
    }
    if (!mp_recorder_is_ready()) {
        ESP_LOGE(kTag, "[VOICE] init=failed reason=recorder_not_ready");
        return ESP_ERR_INVALID_STATE;
    }
    s_callback = callback;
    s_callback_ctx = ctx;
    log_memory("BEFORE_INIT");

    s_models = esp_srmodel_init("model");
    if (s_models == NULL) {
        ESP_LOGE(kTag, "[VOICE] init=failed reason=srmodel_init");
        return ESP_FAIL;
    }
    ESP_LOGI(kTag, "[VOICE] srmodel_count=%d partition=model", s_models->num);
    for (int i = 0; i < s_models->num; ++i) {
        ESP_LOGI(kTag, "[VOICE] srmodel[%d]=%s", i, s_models->model_name[i]);
    }

    char *mn_name = esp_srmodel_filter(s_models, ESP_MN_PREFIX, ESP_MN_CHINESE);
    if (mn_name == NULL) {
        ESP_LOGE(kTag, "[VOICE] init=failed reason=no_chinese_multinet_model");
        return ESP_FAIL;
    }
    s_mn = esp_mn_handle_from_name(mn_name);
    if (s_mn == NULL) {
        ESP_LOGE(kTag, "[VOICE] init=failed reason=multinet_handle name=%s", mn_name);
        return ESP_FAIL;
    }
    s_mn_data = s_mn->create(mn_name, MP_VOICE_MULTINET_DURATION_MS);
    if (s_mn_data == NULL) {
        ESP_LOGE(kTag, "[VOICE] init=failed reason=multinet_create name=%s", mn_name);
        return ESP_FAIL;
    }
    log_memory("AFTER_MULTINET_CREATE");

    esp_err_t command_result = esp_mn_commands_alloc(s_mn, s_mn_data);
    if (command_result != ESP_OK) {
        ESP_LOGE(kTag, "[VOICE] commands_alloc=failed error=%s", esp_err_to_name(command_result));
        return command_result;
    }
    (void)esp_mn_commands_clear();
    for (size_t i = 0; i < sizeof(kCommands) / sizeof(kCommands[0]); ++i) {
        const esp_err_t add_result = esp_mn_commands_add(kCommands[i].command_id, kCommands[i].pinyin);
        ESP_LOGI(kTag, "[VOICE] command_inject id=%d text=%s pinyin=\"%s\" result=%s",
                 kCommands[i].command_id, kCommands[i].text, kCommands[i].pinyin,
                 esp_err_to_name(add_result));
        if (add_result != ESP_OK) {
            ESP_LOGE(kTag, "[VOICE] command_inject_failed id=%d", kCommands[i].command_id);
        }
    }
    esp_mn_error_t *update_error = esp_mn_commands_update();
    if (update_error != NULL) {
        ESP_LOGW(kTag, "[VOICE] commands_update=partial errors=%d", update_error->num);
    } else {
        ESP_LOGI(kTag, "[VOICE] commands_update=ESP_OK active=%d", 3);
    }
    s_mn->print_active_speech_commands(s_mn_data);

    /* Single on-board microphone, no playback reference: format "M". */
    afe_config_t *afe_config = afe_config_init("M", s_models, AFE_TYPE_SR, AFE_MODE_LOW_COST);
    if (afe_config == NULL) {
        ESP_LOGE(kTag, "[VOICE] init=failed reason=afe_config_init");
        return ESP_FAIL;
    }
    s_afe = esp_afe_handle_from_config(afe_config);
    if (s_afe == NULL) {
        afe_config_free(afe_config);
        ESP_LOGE(kTag, "[VOICE] init=failed reason=afe_handle");
        return ESP_FAIL;
    }
    s_afe_data = s_afe->create_from_config(afe_config);
    afe_config_free(afe_config);
    if (s_afe_data == NULL) {
        ESP_LOGE(kTag, "[VOICE] init=failed reason=afe_create");
        return ESP_FAIL;
    }
    s_feed_chunk = s_afe->get_feed_chunksize(s_afe_data);
    s_feed_channels = s_afe->get_feed_channel_num(s_afe_data);
    s_fetch_chunk = s_afe->get_fetch_chunksize(s_afe_data);
    ESP_LOGI(kTag, "[VOICE] afe=ESP_OK feed_chunk=%d feed_channels=%d fetch_chunk=%d mode=LOW_COST",
             s_feed_chunk, s_feed_channels, s_fetch_chunk);
    const int threshold_result = s_afe->set_wakenet_threshold(s_afe_data, 1, MP_VOICE_WAKE_THRESHOLD);
    ESP_LOGI(kTag, "[VOICE] wake_threshold=%.2f threshold_result=%d mic_gain=%d",
             (double)MP_VOICE_WAKE_THRESHOLD, threshold_result, MP_VOICE_MIC_GAIN);
    if (s_feed_channels != 1 || s_feed_chunk <= 0) {
        ESP_LOGE(kTag, "[VOICE] init=failed reason=unexpected_afe_layout channels=%d chunk=%d",
                 s_feed_channels, s_feed_chunk);
        return ESP_ERR_NOT_SUPPORTED;
    }
    log_memory("AFTER_AFE_CREATE");

    s_started = true;
    s_feed_enabled = false;
    s_listening = false;
    if (xTaskCreatePinnedToCore(voice_feed_task, "mp_voice_feed", MP_VOICE_FEED_TASK_STACK, NULL,
                                MP_VOICE_FEED_TASK_PRIO, &s_feed_task, 0) != pdPASS) {
        s_started = false;
        ESP_LOGE(kTag, "[VOICE] init=failed reason=feed_task_create");
        return ESP_ERR_NO_MEM;
    }
    if (xTaskCreatePinnedToCore(voice_detect_task, "mp_voice_detect", MP_VOICE_DETECT_TASK_STACK, NULL,
                                MP_VOICE_DETECT_TASK_PRIO, &s_detect_task, 1) != pdPASS) {
        s_started = false;
        ESP_LOGE(kTag, "[VOICE] init=failed reason=detect_task_create");
        return ESP_ERR_NO_MEM;
    }
    ESP_LOGI(kTag,
             "[VOICE] init=ESP_OK model=%s duration_ms=%d commands=3 (pai zhao/ji lu/qu xiao) "
             "wake_word=Hi ESP state=WAIT_WAKE_ARMED",
             mn_name, MP_VOICE_MULTINET_DURATION_MS);
    return ESP_OK;
}

void mp_voice_set_enabled(bool active)
{
    if (!s_started) {
        return;
    }
    if (active) {
        if (s_feed_enabled) {
            return;
        }
        /* Make sure neither loop is inside AFE before touching its buffers. */
        for (int i = 0; i < 40 && (s_feed_busy || s_detect_busy); ++i) {
            vTaskDelay(pdMS_TO_TICKS(10));
        }
        const esp_err_t flush_result = mp_recorder_flush_mic();
        if (s_afe != NULL && s_afe_data != NULL) {
            s_afe->reset_buffer(s_afe_data);
            s_afe->enable_wakenet(s_afe_data);
        }
        if (s_mn != NULL && s_mn_data != NULL) {
            s_mn->clean(s_mn_data);
        }
        s_listening = false;
        s_feed_enabled = true;
        ESP_LOGI(kTag,
                 "[VOICE] enabled=true flush=%s state=WAIT_WAKE wake_count=%lu command_count=%lu",
                 esp_err_to_name(flush_result), (unsigned long)s_wake_count,
                 (unsigned long)s_command_count);
    } else {
        if (!s_feed_enabled) {
            return;
        }
        s_feed_enabled = false;
        int waited_ms = 0;
        while ((s_feed_busy || s_detect_busy) && waited_ms < MP_VOICE_SUSPEND_WAIT_MS) {
            vTaskDelay(pdMS_TO_TICKS(10));
            waited_ms += 10;
        }
        s_listening = false;
        if (s_afe != NULL && s_afe_data != NULL) {
            s_afe->disable_wakenet(s_afe_data);
        }
        ESP_LOGI(kTag, "[VOICE] enabled=false paused=true waited_ms=%d feed_busy=%d detect_busy=%d",
                 waited_ms, s_feed_busy, s_detect_busy);
    }
}

bool mp_voice_is_enabled(void)
{
    return s_feed_enabled;
}

bool mp_voice_is_ready(void)
{
    return s_started && s_afe_data != NULL && s_mn_data != NULL;
}

void mp_voice_get_status(mp_voice_status_t *status)
{
    if (status == NULL) {
        return;
    }
    status->started = s_started;
    status->enabled = s_feed_enabled;
    status->wake_count = s_wake_count;
    status->command_count = s_command_count;
    status->multinet_timeout_count = s_multinet_timeout_count;
    status->feed_chunks = s_feed_chunks;
    status->feed_errors = s_feed_errors;
    status->fetch_results = s_fetch_results;
    status->feed_chunk_samples = s_feed_chunk;
    status->feed_channels = s_feed_channels;
    status->fetch_chunk_samples = s_fetch_chunk;
}
