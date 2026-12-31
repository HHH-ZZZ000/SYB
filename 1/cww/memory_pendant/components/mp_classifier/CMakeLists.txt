set(model_file "${CMAKE_CURRENT_LIST_DIR}/models/catdog_mobilenet_v2.espdl")
if(NOT EXISTS "${model_file}")
    message(FATAL_ERROR "Missing teacher model: ${model_file}")
endif()
file(SIZE "${model_file}" model_size)
file(SHA256 "${model_file}" model_sha256)
if(NOT model_size EQUAL 2372224 OR
   NOT model_sha256 STREQUAL "a6a75a1c76a976015bffff6b2fc7a1a2db825c255b29accdb6c2944e9a64f24f")
    message(FATAL_ERROR "Teacher model size or SHA-256 changed: ${model_file}")
endif()

# Storage study switch: partition (default) | embed | sdcard.
set(MP_MODEL_MODE "partition" CACHE STRING "Model storage: partition, embed or sdcard")
set_property(CACHE MP_MODEL_MODE PROPERTY STRINGS partition embed sdcard)

if(MP_MODEL_MODE STREQUAL "embed")
    # Use esp-dl's *aligned* binary embedding (.balign 16) instead of IDF's
    # EMBED_FILES (data_file_embed_asm.cmake has no alignment directive).
    # Without 16-byte alignment esp-dl logs a warning and forces param_copy,
    # which would measure a fallback instead of the intended in-flash read.
    set(cmake_dir
        "${CMAKE_CURRENT_LIST_DIR}/../../managed_components/espressif__esp-dl/fbs_loader/cmake")
    if(NOT EXISTS "${cmake_dir}/utilities.cmake")
        message(FATAL_ERROR "Missing esp-dl aligned embed helper: ${cmake_dir}/utilities.cmake")
    endif()
    include("${cmake_dir}/utilities.cmake")
    set(embedded_model "${CMAKE_CURRENT_BINARY_DIR}/catdog_mobilenet_v2.espdl")
    configure_file("${model_file}" "${embedded_model}" COPYONLY)
    idf_component_register(
        SRCS "mp_classifier.cpp"
        INCLUDE_DIRS "include"
        REQUIRES espressif__esp-dl esp_timer log mp_camera
    )
    target_add_aligned_binary_data(${COMPONENT_LIB} "${embedded_model}" "BINARY")
    target_compile_definitions(${COMPONENT_LIB} PRIVATE MP_MODEL_MODE_EMBED=1)
elseif(MP_MODEL_MODE STREQUAL "sdcard")
    idf_component_register(
        SRCS "mp_classifier.cpp"
        INCLUDE_DIRS "include"
        REQUIRES espressif__esp-dl esp_timer log mp_camera
    )
    target_compile_definitions(${COMPONENT_LIB} PRIVATE MP_MODEL_MODE_SDCARD=1)
elseif(MP_MODEL_MODE STREQUAL "partition")
    idf_component_register(
        SRCS "mp_classifier.cpp"
        INCLUDE_DIRS "include"
        REQUIRES espressif__esp-dl esp_timer log mp_camera
    )
else()
    message(FATAL_ERROR "Unknown MP_MODEL_MODE: ${MP_MODEL_MODE}")
endif()
message(STATUS "mp_classifier model storage mode: ${MP_MODEL_MODE}")
