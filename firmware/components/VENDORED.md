# 独立音频依赖

espressif__esp_codec_dev 1.5.4 从本机原工程已缓存的官方组件只读复制，源代码保持不变，许可证见组件 LICENSE。上游来源：espressif/esp-adf components/esp_codec_dev，组件元数据指向提交 fcce23e3d5ecf7ba75ce9f4e3761489dc9e0299e。

复制进本仓库是为了后续独立构建不依赖 C:\AITOY，不修改 Harness 使用的组件。

星优2代的首版接线参考本机 ESP-Spot 官方工程的 llm_touch_toy/README.md 和 audio_board/esp32_s3_spot/board_pins_config.c、board_def.h：GPIO6使能音频电源；I2C SDA2/SCL1；BCLK16/WS17/DOUT18；PA40；MCLK未接。本轮只接DAC输出，不读取GPIO15麦克风，不操作灯圈/触摸。
