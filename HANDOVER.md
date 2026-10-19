# 新会话从这里接手

更新：2026-10-19。所有回答使用简体中文。先读本文件、AGENTS.md、TESTING.md，再读 docs/PLAN.md 与 docs/PORTS.md。

## 最新增量优先阅读

下文“51项/播放未安装/原路径迁空”等是v0.1.0基线。后续已完成GitHub私有备份 https://github.com/izzyHuCN/AITOY_NEW ，旧 C:\AITOY-HYBRID 空目录已整体归档、原路径不再存在。回归已扩展为55项通过。

v0.2.0接入ES8311 DAC/I2S，通过离线转码的PCM播放本地录音，不初始化PSRAM；GPIO6与GPIO4供电先高，功放GPIO40，音量65。固件自带PCM共1,103,872B；factory分区从基线的默认1MB扩为8MB，应用仍在0x10000。烧录前必须核对ROM实际MAC及仓库外原始全片备份SHA；tools/flash_dedicated.py仅允许指定专用板，不接受任意COM参数。

当前硬件结果、当前版本和后续任务以 **docs/BOARD_PLAYBACK_A944.md** 为准。用户双击 **Start-BoardTest.cmd** 可在真实板子上播放录音；电脑仅送问题，不代替板端匹配或播放。麦克风识别仍未接入，下一步要继续此项。旧Word计划和BOARD_A944.md保留为基线，不据此判断当前播放状态。

用户已明确反馈v0.2.0自我介绍“听到完整清晰中文”，实物播放通过。当前app SHA256为5ab8c9d42f6b751a998ded4e0ae2b012e6fa5150fc1f8f62bdb46ff75312539f。下一步改为先验证麦克风采样再接有限词表；不要重复让用户检查已通过的喇叭或无根据地换板。

## 用户目标和分工

原有云端语音链路由 DeepSeek Harness 在 **C:\AITOY** 继续优化。我们在 **C:\AITOY_NEW** 实现参展备用的新架构，先做中文圣诞兔子本地问答。用户要求详细计划、可运行软件框架、方向完全隔离；后续明确授权用新增独立板替换成我们的固件。

新路线：A 线优先本地匹配并播放预制回答；未命中才考虑 B 线，B 线受总额、每日次数、按激活月释放额度和短答上限约束；离线、余额不足、超时等走本地兜底。少量数据先放 ESP32-S3 Flash，不等待新硬件。完整离线开放式 ASR、80%覆盖率、量产能力均未实现或验收。

## 文件和仓库

- 当前独立 Git 仓库：C:\AITOY_NEW，分支 codex/hybrid-ab-framework；迁移前基线提交 7a60ef5。
- 原独立路径 C:\AITOY-HYBRID 已迁空；不要回旧路径开发。原项目不作为本仓库依赖运行。
- 输入原文和图在 inputs/；此前7份新方向研究文档已从原项目 docs/方案调整_20261017 移至本仓库同名路径。
- Python 参考、预算、模拟网关在 hybrid/；便携 C++ 匹配在 core/；独立 ESP-IDF 固件在 firmware/。
- demo/ 是7个回答意图、23条记录（含别名和3条兜底），2464B目录、87602B录音；来自现有用户录音，源文件在原项目保留。
- state/ 为本机日志、开发私钥、测试数据库，不进 Git/压缩包。不要输出其中私钥或任何原板凭据。
- artifacts/verified_20261019 保留已上板核验固件；build/ 可重建，迁移时已清理带旧绝对路径的构建缓存。
- docs/VALIDATION.md、verification.json、BOARD_A944.md 保存原验证证据；migration-inventory.json 在 state/ 保存迁移校验清单。

## 当前完成与限制

已完成二进制本地目录/CRC、精确及字元匹配、否定/必需短语/歧义保护、有限意图接口、预制音频索引；Python 与 C++ 一致性验证。

预算采用 SQLite 持久化原子预留、请求幂等、超时不自动退款、迟到结算、超支冻结。示例20元/每天30次是可替换参数，不是已冻结产品规则。签名内容包/双槽恢复属于电脑文件系统参考，尚未完成设备Flash掉电验收。

仅本机 mock 网关，默认云禁用；HMAC 请求验证和127.0.0.1服务，不接生产云端、不调用收费模型。

板端已验证存储和路由，**没有麦克风 ASR、Ogg 解码/I2S 播放**；不得宣称已经能语音对话。电脑测试入口 Start-LocalTest.cmd 可输入问题并用电脑播放器试听原录音，完全不打开串口。

原验证：51个 Python 用例、33组跨语言向量、24个明确正负样例；真机6项通过。迁移后回归结果见 docs/MIGRATION.md 与 state/migration-check.log。不能将样例成绩等同80%市场问答覆盖。

## 硬件：必须遵守

允许：**44:B1:76:A4:A9:44**，此前 COM18，ESP32-S3 rev0.2、16MB Flash；eFuse报告8MB PSRAM，当前程序不初始化/依赖PSRAM。每次操作重新核对MAC，不按COM猜。

禁止：Harness 独占 **68:EE:8F:60:77:38**，此前 COM17。不打开串口、不复位、不烧录。

专用板完整原始备份：`C:\Users\26922\AIToyEvidence\hybrid_20261019\44b176a4a944\original-full-16m.bin`，16,777,216字节，SHA256 d7953593a8fe7ffc52e1bb99da77d56afb1f2abd0774e86d8390e25363861482。仓库外文件含原设备数据，不外发。

已上板 app SHA256：8c1b7022a2ab8f4d780a9f88de994c513809cc008f95b292ec5dfce12ea23735；全镜像 SHA256 612d79b165ad9f139c9e5ef7d746bd9d5164363208f15b8769446e2bdc99b594。

新分区 factory app 在0x10000，旧生产OTA app曾在0x20000，不能混用布局。已全16MB替换，无旧NVS/Wi-Fi，云端绑定未改。串口 `@status` 应显示 cloud=DISABLED、playback=NOT_INSTALLED。

## 下一步执行顺序

1. 完成专用板 Playback 适配：先核对**对应星优2代版本的官方电路和引脚**。用户提供的关键信息：GPIO6/PREP_VCC_CTL 拉高使 CODEC_3V3 使能；不能遗漏供电初始化。历史 GPIO40 功放测试可参考，但必须按对应资料核实；GPIO8用途用户不确定，不盲拉高。播放失败先查供电、编解码器初始化和时钟，不直接判芯片坏。
2. 独立固件加 Ogg 解码/I2S 和本地录音播放，真机验收清晰声音。保持不依赖PSRAM，或先独立验证PSRAM能力。
3. 接有限命令离线识别，先做少量固定中文问句；完整本地ASR使用可替换端口，不假装现有有限词表支持任意问题。
4. 设备端 Flash 内容更新/掉电恢复与预算跨端协议验证；扩充经审核问答库。
5. 最后才接真正受限云服务，须明确用户授权、真实价格与可核验用量。当前继续使用零费用 mock。

不要修改原云端服务器、人设、数据库或设备绑定；不要发送消息给Harness或同事，除非用户直接授权。

## 常用命令

代码/串口 Python：C:\Espressif\python_env\idf5.5_py3.11_env\Scripts\python.exe（带 cryptography / pyserial）。

```powershell
cd C:\AITOY_NEW
.\tools\Build-Host.ps1
.\tools\Check.ps1
.\tools\Build-Firmware.ps1  # 只编译，不烧录
```

新会话建议提示词：

> 在 C:\AITOY_NEW 工作，先读 HANDOVER.md、AGENTS.md、TESTING.md 和 docs/PLAN.md。Harness 在 C:\AITOY 继续旧路线，禁止操作其 COM17/MAC尾号7738。继续中文兔子本地优先框架，下一步先接专用板MAC尾号A944的录音播放；先核对官方引脚和GPIO6供电，不能把文字演示说成语音对话。
