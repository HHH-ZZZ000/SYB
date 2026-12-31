idf_component_register(
    SRCS "mp_camera.c"
    INCLUDE_DIRS "include"
    REQUIRES espressif__esp32-camera espressif__esp32_s3_eye esp_timer freertos heap log mbedtls
)
