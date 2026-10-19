#pragma once
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"
#ifdef __cplusplus
extern "C" {
#endif
esp_err_t playback_init(void);
esp_err_t playback_pcm(const uint8_t *bytes, size_t size);
esp_err_t microphone_read(int16_t *samples, size_t sample_count);
#ifdef __cplusplus
}
#endif
