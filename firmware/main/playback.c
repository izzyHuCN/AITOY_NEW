/* Board wiring from ESP-Spot llm_touch_toy README and esp32_s3_spot.
 * GPIO6 must power CODEC_3V3 before any codec initialization.
 * No network, lighting, touch or motion. ADC reads are explicit, not ASR.
 */
#include "playback.h"
#include <string.h>
#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "driver/i2s_std.h"
#include "esp_codec_dev.h"
#include "esp_codec_dev_defaults.h"
#include "esp_log.h"
#include "esp_check.h"
#include "esp_rom_sys.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static esp_codec_dev_handle_t codec;
static const char *TAG = "PLAYBACK";

static esp_err_t power_high(gpio_num_t pin) {
    ESP_RETURN_ON_ERROR(gpio_hold_dis(pin), TAG, "hold release");
    gpio_config_t cfg = {.pin_bit_mask=1ULL<<pin, .mode=GPIO_MODE_INPUT_OUTPUT};
    ESP_RETURN_ON_ERROR(gpio_config(&cfg), TAG, "power pin");
    ESP_RETURN_ON_ERROR(gpio_set_level(pin, 1), TAG, "power high");
    vTaskDelay(pdMS_TO_TICKS(20));
    if (gpio_get_level(pin) != 1) return ESP_FAIL;
    return gpio_hold_en(pin);
}

esp_err_t playback_init(void) {
    ESP_RETURN_ON_ERROR(power_high(GPIO_NUM_4), TAG, "system power");
    ESP_RETURN_ON_ERROR(power_high(GPIO_NUM_6), TAG, "CODEC_3V3 enable");
    gpio_config_t pa = {.pin_bit_mask=1ULL<<40, .mode=GPIO_MODE_INPUT_OUTPUT};
    ESP_RETURN_ON_ERROR(gpio_config(&pa), TAG, "PA config");
    ESP_RETURN_ON_ERROR(gpio_set_level(GPIO_NUM_40, 0), TAG, "PA mute");
    vTaskDelay(pdMS_TO_TICKS(200));
    i2c_master_bus_handle_t bus;
    i2c_master_bus_config_t b = {.i2c_port=I2C_NUM_0, .sda_io_num=GPIO_NUM_2,
        .scl_io_num=GPIO_NUM_1, .clk_source=I2C_CLK_SRC_DEFAULT, .glitch_ignore_cnt=7,
        .flags.enable_internal_pullup=true};
    ESP_RETURN_ON_ERROR(i2c_new_master_bus(&b, &bus), TAG, "I2C bus");
    ESP_RETURN_ON_ERROR(i2c_master_probe(bus, 0x18, 500), TAG, "ES8311 absent");
    i2s_chan_handle_t tx, rx;
    i2s_chan_config_t ch = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);
    ch.auto_clear_after_cb = true;
    ESP_RETURN_ON_ERROR(i2s_new_channel(&ch, &tx, &rx), TAG, "I2S channel");
    i2s_std_config_t cfg = {
        .clk_cfg=I2S_STD_CLK_DEFAULT_CONFIG(16000),
        .slot_cfg=I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg={.mclk=GPIO_NUM_NC, .bclk=GPIO_NUM_16, .ws=GPIO_NUM_17,
            .dout=GPIO_NUM_18, .din=GPIO_NUM_15}};
    ESP_RETURN_ON_ERROR(i2s_channel_init_std_mode(tx, &cfg), TAG, "I2S mode");
    ESP_RETURN_ON_ERROR(i2s_channel_init_std_mode(rx, &cfg), TAG, "I2S RX mode");
    audio_codec_i2s_cfg_t dc = {.port=I2S_NUM_0, .tx_handle=tx, .rx_handle=rx};
    const audio_codec_data_if_t *data = audio_codec_new_i2s_data(&dc);
    audio_codec_i2c_cfg_t cc = {.port=I2C_NUM_0, .addr=ES8311_CODEC_DEFAULT_ADDR, .bus_handle=bus};
    const audio_codec_ctrl_if_t *ctrl = audio_codec_new_i2c_ctrl(&cc);
    if (!data || !ctrl) return ESP_ERR_NO_MEM;
    uint8_t warm=0x08, read=0;
    int rc=-1;
    for (int retry=0; retry<3; ++retry) {
        rc=ctrl->write_reg(ctrl, 0x44, 1, &warm, 1);
        if (!rc) rc=ctrl->read_reg(ctrl, 0x44, 1, &read, 1);
        if (!rc && read==warm) break;
        vTaskDelay(pdMS_TO_TICKS(100));
    }
    if (rc || read!=warm) return ESP_FAIL;
    es8311_codec_cfg_t es = {.ctrl_if=ctrl, .gpio_if=audio_codec_new_gpio(),
        .codec_mode=ESP_CODEC_DEV_WORK_MODE_BOTH, .pa_pin=GPIO_NUM_40,
        .use_mclk=false, .hw_gain={.pa_voltage=5.0, .codec_dac_voltage=3.3}};
    const audio_codec_if_t *chip = es8311_codec_new(&es);
    esp_codec_dev_cfg_t dev = {.dev_type=ESP_CODEC_DEV_TYPE_IN_OUT, .codec_if=chip, .data_if=data};
    codec = esp_codec_dev_new(&dev);
    if (!codec) return ESP_ERR_NO_MEM;
    esp_codec_dev_sample_info_t info = {.bits_per_sample=16, .channel=1, .sample_rate=16000};
    if (esp_codec_dev_open(codec, &info) || esp_codec_dev_set_out_vol(codec, 65)) return ESP_FAIL;
    if (esp_codec_dev_set_in_gain(codec, 24)) return ESP_FAIL;
    ESP_RETURN_ON_ERROR(gpio_input_enable(GPIO_NUM_40), TAG, "PA readback");
    ESP_RETURN_ON_ERROR(gpio_set_level(GPIO_NUM_40, 0), TAG, "idle mute");
    for (int n=0; n<512; ++n) {
        if (!gpio_get_level(GPIO_NUM_6)) return ESP_FAIL;
        esp_rom_delay_us(41);
    }
    ESP_LOGI(TAG, "READY GPIO6=1 PA40=0 codec=ES8311 pcm=16000/mono/s16 volume=65 mic=ADC_READY gain=24");
    return ESP_OK;
}

esp_err_t microphone_read(int16_t *samples, size_t sample_count) {
    if (!codec || !samples || !sample_count || sample_count>16000) return ESP_ERR_INVALID_ARG;
    return esp_codec_dev_read(codec, samples, sample_count*sizeof(int16_t)) ? ESP_FAIL : ESP_OK;
}

esp_err_t playback_pcm(const uint8_t *bytes, size_t size) {
    if (!codec || !bytes || !size || size%2) return ESP_ERR_INVALID_ARG;
    if (!gpio_get_level(GPIO_NUM_6)) return ESP_FAIL;
    ESP_RETURN_ON_ERROR(gpio_set_level(GPIO_NUM_40, 1), TAG, "PA on");
    vTaskDelay(pdMS_TO_TICKS(20));
    int16_t block[512];
    esp_err_t result=ESP_OK;
    for (size_t offset=0; offset<size; offset+=sizeof(block)) {
        size_t n=size-offset < sizeof(block) ? size-offset : sizeof(block);
        memcpy(block, bytes+offset, n);
        if (esp_codec_dev_write(codec, block, n)) {result=ESP_FAIL; break;}
    }
    memset(block, 0, sizeof(block));
    for (int n=0;n<4;++n) if (esp_codec_dev_write(codec, block, sizeof(block))) result=ESP_FAIL;
    vTaskDelay(pdMS_TO_TICKS(80));
    gpio_set_level(GPIO_NUM_40, 0);
    ESP_LOGI(TAG, "END bytes=%u rc=%s GPIO6=%d PA40=%d", (unsigned)size,
        esp_err_to_name(result), gpio_get_level(GPIO_NUM_6), gpio_get_level(GPIO_NUM_40));
    return result;
}
