#pragma once
#include "config.local.h"
#include "esp_http_client.h"

#ifdef IMU_CLASSROOM_BASIC
#ifdef IMU_DEVICE_TOKEN
#error "Classroom Basic and a private Bearer configuration cannot be combined"
#endif
#define CLASSROOM_ORIGIN "http://123.58.43.162"
#undef IMU_SERVER_BASE_URL
#define IMU_SERVER_BASE_URL CLASSROOM_ORIGIN "/groups/huchuning"
void classroom_login(void);
#endif

esp_http_client_handle_t init_server_client(esp_http_client_config_t config);
