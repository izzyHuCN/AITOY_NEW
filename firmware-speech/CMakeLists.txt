cmake_minimum_required(VERSION 3.16)
set(COMPONENTS main espressif__esp-dsp espressif__dl_fft)
set(PROJECT_VER "0.3.2")
set(EXTRA_COMPONENT_DIRS
    "${CMAKE_CURRENT_LIST_DIR}/../firmware/components/hybrid_core"
    "${CMAKE_CURRENT_LIST_DIR}/../firmware/components/espressif__esp_codec_dev"
    "${CMAKE_CURRENT_LIST_DIR}/../vendor/speech/espressif__esp-sr"
    "${CMAKE_CURRENT_LIST_DIR}/../vendor/speech/espressif__esp-dsp"
    "${CMAKE_CURRENT_LIST_DIR}/../vendor/speech/espressif__dl_fft")
include($ENV{IDF_PATH}/tools/cmake/project.cmake)
project(aitoy_hybrid_speech)
