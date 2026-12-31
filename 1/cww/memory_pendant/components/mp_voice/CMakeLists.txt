idf_component_register(
    SRCS "mp_voice.c"
    INCLUDE_DIRS "include"
    REQUIRES espressif__esp-sr esp_timer log mp_recorder
)
