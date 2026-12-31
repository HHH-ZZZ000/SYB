idf_component_register(
    SRCS "mp_recorder.c"
    INCLUDE_DIRS "include"
    REQUIRES esp_driver_i2s esp_driver_gpio esp_timer log mbedtls
)
