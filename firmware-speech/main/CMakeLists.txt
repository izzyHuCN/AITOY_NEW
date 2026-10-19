set(shared "${CMAKE_CURRENT_LIST_DIR}/../../firmware/main")
idf_component_register(SRCS "${shared}/main.cpp" "${shared}/playback.c" "${shared}/speech.cpp"
    INCLUDE_DIRS "${shared}"
    REQUIRES hybrid_core esp_driver_gpio esp_driver_i2c esp_driver_i2s espressif__esp_codec_dev espressif__esp-sr esp_psram esp_timer)
target_compile_definitions(${COMPONENT_LIB} PRIVATE HYBRID_SPEECH=1)
include("${shared}/embed_assets.cmake")
