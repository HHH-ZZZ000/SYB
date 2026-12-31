#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

void mp_observe_log_memory(const char *stage, uint32_t session_id);

#ifdef __cplusplus
}
#endif
