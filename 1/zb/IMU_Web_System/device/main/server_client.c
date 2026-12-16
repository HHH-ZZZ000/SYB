#include "server_client.h"
#include "esp_crt_bundle.h"
#include <string.h>

#ifdef IMU_CLASSROOM_BASIC
#include <stdio.h>
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "mbedtls/platform_util.h"

// Only the USB console supplies this value, before any network task starts.
// Basic is cleartext on the wire. Never print the input or persist it in NVS.
static char authorization[176];

void classroom_login(void)
{
    char line[168];
    size_t used = 0;
    int64_t next_prompt = 0;
    while (true) {
        if (esp_timer_get_time() >= next_prompt) {
            ESP_LOGI("IMU", "BASIC_READY " IMU_SERVER_BASE_URL);
            next_prompt = esp_timer_get_time() + 2000000;
        }
        int ch = fgetc(stdin);
        if (ch == EOF) {
            clearerr(stdin);
            vTaskDelay(pdMS_TO_TICKS(20));
            continue;
        }
        if (ch != '\n' && ch != '\r') {
            if (used < sizeof(line)) line[used++] = (char)ch;
            continue;
        }
        if (used > 6 && used < sizeof(line) && memcmp(line, "basic ", 6) == 0) {
            line[used] = '\0';
            const char *value = line + 6;
            size_t count = used - 6;
            if (count % 4 == 0 && strspn(value, "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/=") == count) {
                memcpy(authorization, "Basic ", 6);
                memcpy(authorization + 6, value, count + 1);
                mbedtls_platform_zeroize(line, sizeof(line));
                return;
            }
        }
        mbedtls_platform_zeroize(line, sizeof(line));
        used = 0;
    }
}
#endif

esp_http_client_handle_t init_server_client(esp_http_client_config_t config)
{
    const char *header = NULL;
#ifdef IMU_CLASSROOM_BASIC
    static const char prefix[] = IMU_SERVER_BASE_URL "/api/";
    if (!authorization[0] || !config.url || strncmp(config.url, prefix, sizeof(prefix) - 1) != 0) return NULL;
    config.disable_auto_redirect = true;
    header = authorization;
#elif defined(IMU_DEVICE_TOKEN)
    if (strncmp(config.url, "https://", 8) != 0) return NULL;
    config.crt_bundle_attach = esp_crt_bundle_attach;
    header = "Bearer " IMU_DEVICE_TOKEN;
#endif
    esp_http_client_handle_t client = esp_http_client_init(&config);
    if (client && header && esp_http_client_set_header(client, "Authorization", header) != ESP_OK) {
        esp_http_client_cleanup(client);
        return NULL;
    }
    return client;
}
