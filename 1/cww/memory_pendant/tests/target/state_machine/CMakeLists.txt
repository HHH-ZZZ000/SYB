cmake_minimum_required(VERSION 3.16)

set(SDKCONFIG_DEFAULTS "sdkconfig.defaults")
set(EXTRA_COMPONENT_DIRS "${CMAKE_CURRENT_LIST_DIR}/../../../components")
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(state_machine_tests)

# GCC 14.2.0 (esp-14.2.0_20260121) hits a reproducible IRA ICE at -Og in
# esp_lcd_panel_rgb.c. Keep the SDK read-only and relax only this component.
idf_component_get_property(esp_lcd_lib esp_lcd COMPONENT_LIB)
target_compile_options(${esp_lcd_lib} PRIVATE "$<$<COMPILE_LANGUAGE:C>:-O1>")
