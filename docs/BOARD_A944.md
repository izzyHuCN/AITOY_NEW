# 专用新板 A9 44 验收记录

2026年10月19日用户明确授权替换新增板。测试对象44:B1:76:A4:A9:44，枚举COM18，ESP32-S3 rev0.2，Flash16MB，eFuse报告8MB PSRAM。本固件不初始化或依赖PSRAM。

## 备份和替换

原始完整读取16,777,216字节，非空白；SHA256为 d7953593a8fe7ffc52e1bb99da77d56afb1f2abd0774e86d8390e25363861482。备份保存于仓库外 C:/Users/26922/AIToyEvidence/hybrid_20261019/44b176a4a944/original-full-16m.bin，不随源码交付。

新镜像用全FF底图叠加独立bootloader、分区表和框架app，完整替换16MB，不复制旧NVS或旧Wi-Fi/服务配置。写入前重新核对真实MAC，安全启动和Flash加密均禁用。全片写入Hash verified。应用SHA256为 8c1b7022a2ab8f4d780a9f88de994c513809cc008f95b292ec5dfce12ea23735。

## 真机结果

| 输入 | 结果 |
|---|---|
| @status | v0.1.0 23条记录 2464B目录 87602B录音 路由对象3592B |
| 你是谁 | A_LOCAL identity boot音频9634B |
| 你的耳朵会发光吗 | A_LOCAL ears head_2音频8440B |
| 为什么天空是蓝色的 | A_FALLBACK 不误答 |
| @intent:identity | A_LOCAL local_intent |
| 我不想知道你是谁 | A_FALLBACK 否定表达不走正向答案 |

共6项通过。这是USB文字/意图注入后的真机路由验收，不是麦克风声学识别或喇叭播放验收。固件云端为DISABLED，播放端口为NOT_INSTALLED。录音资源已在Flash内并能解析对应偏移长度，音频解码和I2S驱动是下一阶段。

## 隔离证明和后续

所有读写串口操作都先按44:B1:76:A4:A9:44重新确认；没有打开Harness专用68:EE:8F:60:77:38的COM17，没有改原服务器、设备绑定或现役数据库。两个USB设备的只读枚举不等于对COM17建立串口连接。

当前保留本地框架验证固件，不保留同事原应用；如需恢复，使用仓库外原始备份另行安排。下一步只在这块专用板接Playback端口和有限命令识别，不抢占Harness板。
