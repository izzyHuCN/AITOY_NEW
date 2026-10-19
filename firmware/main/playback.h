#pragma once
#include <stddef.h>
#include <stdint.h>
#include "esp_err.h"
#ifdef __cplusplus
extern "C" {
#endif
esp_err_t playback_init(void);
esp_err_t playback_pcm(const uint8_t *bytes, size_t size);
#ifdef __cplusplus
}
#endif
