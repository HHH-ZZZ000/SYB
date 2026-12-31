#include "mp_observe.h"

#include "esp_heap_caps.h"
#include "esp_log.h"

static const char *kTag = "mp_observe";

void mp_observe_log_memory(const char *stage, uint32_t session_id)
{
    const uint32_t internal_caps = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
    const uint32_t psram_caps = MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT;
    ESP_LOGI(kTag,
             "[MEM] stage=%s session=%lu internal_free=%u internal_largest=%u internal_min_free=%u psram_free=%u psram_largest=%u psram_min_free=%u",
             stage == NULL ? "UNKNOWN" : stage,
             (unsigned long)session_id,
             (unsigned int)heap_caps_get_free_size(internal_caps),
             (unsigned int)heap_caps_get_largest_free_block(internal_caps),
             (unsigned int)heap_caps_get_minimum_free_size(internal_caps),
             (unsigned int)heap_caps_get_free_size(psram_caps),
             (unsigned int)heap_caps_get_largest_free_block(psram_caps),
             (unsigned int)heap_caps_get_minimum_free_size(psram_caps));
}
