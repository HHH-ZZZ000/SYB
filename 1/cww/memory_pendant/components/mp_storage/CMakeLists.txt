idf_component_register(
    SRCS "mp_storage.c"
    INCLUDE_DIRS "include"
    REQUIRES fatfs sdmmc esp_driver_sdmmc esp_driver_gpio esp_partition esp_timer log mbedtls
)
