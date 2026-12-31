cmake_minimum_required(VERSION 3.16)

# Storage study switches (must be defined before project() so components see them).
#   MP_MODEL_MODE   : partition (default) | embed | sdcard
#   MP_VOICE_ENABLE : ON (default) | OFF, classifier-only storage study
# The defaults reproduce the shipping firmware: partition + voice ON.
set(MP_MODEL_MODE "partition" CACHE STRING "Model storage: partition, embed or sdcard")
set_property(CACHE MP_MODEL_MODE PROPERTY STRINGS partition embed sdcard)
set(MP_VOICE_ENABLE ON CACHE BOOL "Build and start the voice front-end")

# Component CMakeLists.txt files are evaluated twice: once in a `cmake -P`
# early-expansion script (to collect REQUIRES/PRIV_REQUIRES) and once during
# the real configure. Script mode has no cache, so export the switches through
# the environment for that first pass.
if(MP_VOICE_ENABLE)
    set(ENV{MP_VOICE_ENABLE} "ON")
else()
    set(ENV{MP_VOICE_ENABLE} "OFF")
endif()
set(ENV{MP_MODEL_MODE} "${MP_MODEL_MODE}")

# Study builds exclude the voice component before project() expands component
# requirements. MP_MODEL_MODE=partition with MP_VOICE_ENABLE=ON (the shipping
# default) never sets this, so the formal firmware is untouched.
if(NOT MP_MODEL_MODE STREQUAL "partition" OR NOT MP_VOICE_ENABLE)
    list(APPEND EXCLUDE_COMPONENTS mp_voice)
    list(REMOVE_DUPLICATES EXCLUDE_COMPONENTS)
endif()

include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(memory_pendant)

message(STATUS
    "memory_pendant model_mode=${MP_MODEL_MODE} voice_enable=${MP_VOICE_ENABLE} "
    "exclude_components=${EXCLUDE_COMPONENTS}")

# GCC 14.2.0 (esp-14.2.0_20260121) hits a reproducible IRA ICE at -Og in
# esp_lcd_panel_rgb.c. Keep the SDK read-only and relax only this component.
idf_component_get_property(esp_lcd_lib esp_lcd COMPONENT_LIB)
target_compile_options(${esp_lcd_lib} PRIVATE "$<$<COMPILE_LANGUAGE:C>:-O1>")

# GCC 14.2.0 also fails in IRA for dspi_conv_f32_ansi.c. This is a scoped
# workaround, not a source modification to the managed component.
idf_component_get_property(esp_dsp_lib espressif__esp-dsp COMPONENT_LIB)
target_compile_options(${esp_dsp_lib} PRIVATE "$<$<COMPILE_LANGUAGE:C>:-O1>")
