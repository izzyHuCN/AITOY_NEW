idf_component_register(SRCS "main.cpp" "playback.c" INCLUDE_DIRS "." REQUIRES hybrid_core esp_driver_gpio esp_driver_i2c esp_driver_i2s espressif__esp_codec_dev)
include("${CMAKE_CURRENT_LIST_DIR}/embed_assets.cmake")
