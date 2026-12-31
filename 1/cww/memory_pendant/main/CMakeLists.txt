# REQUIRES is collected during IDF's early component expansion (script mode,
# no CMake cache), so fall back to the environment exported by the root
# CMakeLists.txt when the cache variable is not visible.
if(DEFINED MP_VOICE_ENABLE)
    set(mp_voice_enabled "${MP_VOICE_ENABLE}")
elseif(DEFINED ENV{MP_VOICE_ENABLE})
    set(mp_voice_enabled "$ENV{MP_VOICE_ENABLE}")
else()
    set(mp_voice_enabled OFF)
endif()

set(main_requires
    mp_camera mp_classifier mp_controller mp_observe mp_recorder mp_storage
    esp_driver_usb_serial_jtag freertos espressif__esp32_s3_eye espressif__button)

if(mp_voice_enabled)
    list(APPEND main_requires mp_voice)
endif()

idf_component_register(
    SRCS "app_main.cpp"
    INCLUDE_DIRS "."
    REQUIRES ${main_requires}
)

if(mp_voice_enabled)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE MP_VOICE_ENABLE=1)
else()
    target_compile_definitions(${COMPONENT_LIB} PRIVATE MP_VOICE_ENABLE=0 MP_STORAGE_STUDY=1)
endif()

if(MP_MODEL_MODE STREQUAL "sdcard")
    target_compile_definitions(${COMPONENT_LIB} PRIVATE MP_MODEL_MODE_SDCARD=1)
elseif(MP_MODEL_MODE STREQUAL "embed")
    target_compile_definitions(${COMPONENT_LIB} PRIVATE MP_MODEL_MODE_EMBED=1)
endif()
if(NOT MP_MODEL_MODE STREQUAL "partition")
    target_compile_definitions(${COMPONENT_LIB} PRIVATE MP_STORAGE_STUDY=1)
endif()
