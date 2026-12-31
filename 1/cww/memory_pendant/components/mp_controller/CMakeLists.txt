idf_component_register(
    SRCS "mp_controller.c" "mp_state_machine.c"
    INCLUDE_DIRS "include"
    REQUIRES esp_timer freertos log mp_observe
)
