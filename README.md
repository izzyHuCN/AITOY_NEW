# AITOY 本地优先 A B 软件框架

独立仓库：`C:\AITOY_NEW`；分支 `codex/hybrid-ab-framework`。首版面向中文圣诞兔子。原路线继续由 Harness 在 `C:\AITOY` 维护。

GitHub 私有备份：https://github.com/izzyHuCN/AITOY_NEW 。旧目录 C:\AITOY-HYBRID 已移空并归档，不再存在。

2026-10-19 后续进度：v0.2.0 新增专用板 ES8311/PCM 本地录音播放适配，GPIO6 先使能音频电源，GPIO40 控制功放；未接麦克风识别。最新实物验证见 `docs/BOARD_PLAYBACK_A944.md`，此前 v0.1.0 的“播放未安装”为历史状态。

框架现在可执行：本地问题匹配 → 读取真实预制录音；未命中 → 本地权益提示检查 → 服务端原子接纳和费用预留 → 模拟云短答；任何不可用情况 → 本地轮换兜底。默认不联网、不调用收费模型。

## 快速运行

用户测试：双击根目录 `Start-LocalTest.cmd`。操作步骤见 [TESTING.md](TESTING.md)，新会话先读 [HANDOVER.md](HANDOVER.md)。

Python 3.11及以上，需要 `cryptography`。本机已有 ESP-IDF Python 可直接使用；换电脑可安装本项目依赖。

```powershell
cd C:\AITOY_NEW
$py = 'C:\Espressif\python_env\idf5.5_py3.11_env\Scripts\python.exe'
& $py tools\demo.py '你是谁' --extract-audio
& $py tools\demo.py '为什么天空是蓝色的'
& $py tools\demo.py '为什么天空是蓝色的' --cloud-sim
```

第一条返回 `A_LOCAL`，并把原录音提取到 `state/last-answer.ogg`；第二条为 `A_FALLBACK`；第三条仅调用本机模拟提供方，返回 `B_CLOUD`，没有真实API费用。这是文字输入测试，不是声学识别演示。

有限意图也能直接接入：`Router.ask_intent('identity', 900)`，不需要伪造一段文本。未知意图且没有完整转写时保持本地兜底，等待未来音频B线接口接入。

## 验证

```powershell
.\tools\Build-Host.ps1
.\tools\Check.ps1
.\tools\Build-Firmware.ps1
```

构建脚本只写当前仓库的 `build/` 和 `state/`，不包含烧录。ESP32-S3固件独立编译，内置2.5KB左右的知识目录和约88KB预制音频，不要求SD卡或PSRAM。当前固件通过串口文字或 `@intent:identity` 验证路由；麦克风识别、Ogg解码/I2S播放和设备端更新适配尚未安装，日志会明确标注。

## 本机 RPC 演示

需要验证独立服务边界时，在两个终端分别运行：

```powershell
& $py tools\serve_demo.py
& $py tools\http_demo.py '为什么天空是蓝色的'
```

服务仅监听 `127.0.0.1:18131`，使用每次启动生成的本机设备密钥签名请求。该密钥只存 `state/demo-access.json`，不输出；关服务后删除。健康接口仅供运维使用，提问不先查健康再排队。这里只提供模拟器，不接生产云端。

## 内容制作和更新参考

`demo/source.json` 是内容源；录音在 `demo/recordings/`；`demo/factory/` 是已签名开发包，含 `catalog.bin`、`audio.pak`、`assets.json` 与签名清单。

```powershell
& $py tools\build_pack.py --version 2 --private-key state\keys\content.key --out state\candidate-v2
& $py tools\update_pack.py --source demo\factory
& $py tools\update_pack.py --source state\candidate-v2
& $py tools\update_pack.py
```

私钥只保留在本机 `state/keys/`，不随仓库或交付压缩包分发。接手者需要使用自己的开发签名体系重建包；正式发布必须另配生产密钥。

接手者没有上述原开发私钥时，可运行 `tools/create_dev_keys.py` 生成自己的本地测试密钥，用 `build_pack.py --private-key state/keys/my-content.key` 签名，并给 `update_pack.py` 显式指定 `--public-key state/my-content.pub --store state/my-content-store`。这不会改变现有出厂包所信任的公钥，也不代表已经换了设备生产发布密钥。

## 当前边界

- 7个回答意图、23条目录记录含别名与3条兜底，只是框架样例。80%是产品验证目标，未达成市场覆盖验收。
- Python参考端和C++核心对同一份二进制目录执行一致性测试；目录上限64KiB、64条记录，超过后必须分片或更换索引后端。
- 预算默认示例20元、每天30次，前三个激活月释放50%；这些数值尚未冻结为产品权益。已产生费用不能因超时自动退款。
- 内容更新是电脑文件系统的两槽/两份提交记录参考实现；设备Flash、NVS或FAT的掉电实测仍待完成。
- 真正的本地开放式ASR尚未实现。S3先预留有限命令接口，新硬件可替换完整离线ASR适配器。
- 正式B线必须补齐ASR/LLM/TTS的上限、真实价格版本及可核验用量；当前只有零网络模拟器。

## 板子隔离

后续用户新增授权仅适用于 `44:B1:76:A4:A9:44`（接入时COM18），完整原始备份在仓库外；Harness的 `68:EE:8F:60:77:38`（COM17）禁止操作。端口会变，任何真机操作必须再次核对实际MAC。原项目、原云端数据库和设备绑定不改。

详细计划见 [docs/PLAN.md](docs/PLAN.md)，架构见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)，接口边界见 [docs/PORTS.md](docs/PORTS.md)。
