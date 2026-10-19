# 专用板实物播放验收 v0.2.0

2026-10-19，用户确认新增板连接喇叭，要求实物测试。只操作专用板 **44:B1:76:A4:A9:44 / COM18**；Harness的68:EE:8F:60:77:38 / COM17未打开、复位或烧录。

## 结果

板子通过本地目录匹配“你是谁”，命中 identity，读取Flash中boot录音的PCM副本，经ES8311/I2S输出到真实喇叭。**用户明确反馈“听到完整清晰中文”**，实物播放通过。

这不是电脑扬声器播放，也没有调用云端。电脑只向板子注入问题；匹配、资源选择和播放在ESP32-S3执行。麦克风识别尚未接入，不能据此宣称语音对话已完成。

## 实现

先按照官方ESP-Spot说明将GPIO4/6拉高，GPIO6使能CODEC_3V3；I2C SDA2/SCL1探测ES8311地址0x18并重试寄存器预热；I2S BCLK16/WS17/DOUT18，不接MCLK；GPIO40只在播放时使能功放，结束恢复静音。音量65。只初始化DAC输出，不启用麦克风、灯圈或触摸。

为先验收实物路径，在电脑用ffmpeg离线将10段已有Ogg转为16kHz、单声道、16bit小端PCM，总1,103,872字节，存Flash、分块读取，无PSRAM依赖。原Ogg签名内容包保持不变；PCM索引记录源Ogg与PCM的SHA256，构建阶段验证。当前固件不是板端实时Ogg解码方案。

factory分区扩为8MB，app仍在0x10000；写入0x8000分区表与0x10000应用，未转移旧NVS/凭据、未改云端绑定。原始16MB备份已在刷写前重新校验。未改bootloader。

## 固件与日志

- 应用版本：0.2.0，1,413,360字节。
- 应用SHA256：5ab8c9d42f6b751a998ded4e0ae2b012e6fa5150fc1f8f62bdb46ff75312539f。
- 分区SHA256：d55f770ce72c56f7766b761b56fd8783349e9620de179646fc9d1cdf8f5e7280。
- 烧录两部分均 Hash of data verified；ROM实际MAC复核与授权板一致。
- 状态：version=0.2.0、cloud=DISABLED、playback=PCM_READY、mic=DISABLED。
- 路由：A_LOCAL、identity、audio_id=boot、score=1000。
- 播放：118144B PCM，约3.8秒，PLAY_END rc=ESP_OK，结束GPIO6=1/PA40=0。
- 回归55项通过；新增专用板端口保护和PCM资源完整性测试。

原始证据在本机 state/playback-install.json、playback-flash.log、playback-live.log、playback-check.log，未包含原板私密配置。

## 用户再测

双击根目录 **Start-BoardTest.cmd**，按1回车重播自我介绍，按2回车测试耳朵问答，按3回车测试未命中兜底，按0退出。工具按唯一MAC选择端口，拒绝COM17，不复位或烧录；不要与其他串口工具同时运行。

下一步应在同一专用板验证麦克风采样，再接有限中文词表识别。保持既有输出验收固件可回滚，不操作Harness板，不把有限命令识别包装成任意问题离线ASR。
