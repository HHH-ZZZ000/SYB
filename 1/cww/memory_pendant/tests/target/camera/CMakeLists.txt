cmake_minimum_required(VERSION 3.16)

set(SDKCONFIG_DEFAULTS "sdkconfig.defaults")
set(EXTRA_COMPONENT_DIRS "${CMAKE_CURRENT_LIST_DIR}/../../../components")
# Reuse all locked main-project component sources, excluding the package
# manager's previously created test-local button mirror.
file(GLOB managed_components LIST_DIRECTORIES true
     "${CMAKE_CURRENT_LIST_DIR}/../../../managed_components/*")
foreach(component_dir IN LISTS managed_components)
    if(IS_DIRECTORY "${component_dir}" AND
       NOT component_dir MATCHES "/espressif__button$")
        list(APPEND EXTRA_COMPONENT_DIRS "${component_dir}")
    endif()
endforeach()
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(camera_tests)

# Keep the external SDK read-only; this avoids the known esp_lcd GCC IRA ICE.
idf_component_get_property(esp_lcd_lib esp_lcd COMPONENT_LIB)
target_compile_options(${esp_lcd_lib} PRIVATE "$<$<COMPILE_LANGUAGE:C>:-O1>")

# The same GCC 14.2.0 IRA failure is reproducible in dspi_conv_f32_ansi.c.
idf_component_get_property(esp_dsp_lib espressif__esp-dsp COMPONENT_LIB)
target_compile_options(${esp_dsp_lib} PRIVATE "$<$<COMPILE_LANGUAGE:C>:-O1>")
