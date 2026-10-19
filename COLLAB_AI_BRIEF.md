# AITOY_NEW 协作开发说明书（给同事的 AI 编程助手）

> 版本：2026-10-19。基线提交见 [COLLAB/SNAPSHOT.json](COLLAB/SNAPSHOT.json)。请让 AI 先完整读本文件，再按顺序读 COLLAB/00 到 06。
> 本文件与 README.md、HANDOVER.md、TESTING.md 冲突时，以本文件为准；那几份文档部分内容停留在 v0.2/v0.3.0，尚未同步到 v0.3.2。

- 仓库：https://github.com/izzyHuCN/AITOY_NEW （私有）
- 分支：codex/hybrid-ab-framework
- 工作目录示例：C:\AITOY_NEW（你的路径可以不同，命令里替换即可）
- 语言：文档、注释、提交信息用简体中文；标识符用英文。

## 0. 30 秒上手

1. 解压到一个不含空格和中文的路径，`git log -1` 确认与 SNAPSHOT.json 的 `base_commit` 一致。
2. 打开 `COLLAB/02_PARALLEL_TASKS.md`，选一个任务。**首选 W1 或 W6**（与硬件侧零冲突，当天可交付）。
3. 按 `COLLAB/04_BUILD_TEST_NO_BOARD.md` 跑通全部主机测试，确认基线是绿的。
4. 按 `COLLAB/05_COLLAB_RETURN_FLOW.md` 交付：patch/bundle + NOTES.md + 测试日志。
5. 没有板子就不要打开串口，不要烧录，不要改固件。

三条红线：

- **不操作硬件**：不运行任何会打开串口的脚本，不烧录，不修改 `firmware/`、`firmware-speech/`、`core/`（本轮由项目负责人独占）。
- **不接真实云**：不联网、不调用收费 API、不填任何真实密钥；只允许零网络的 mock。
- **不夸大**：不把 mock、文字输入、主机测试说成语音识别或真机验收；结论必须写明"主机侧验证"还是"真机验证"。

## 1. 项目是什么，现在到哪一步

一句话：给圣诞兔子玩偶做"先本地、后云端"的中文问答（A/B 两条线）。当前固件 v0.3.2，在新测试板 `68:EE:8F:60:77:0C` 上已跑通"A 线命中 → 播放预制录音"。

两条线的用户设计（原文在 `inputs/设计思路整体调整.txt`）：

- **A 线**：本地有限词表/本地库匹配，命中就播预制答案。零联网、零 API 成本，目标覆盖绝大多数常见问题。
- **B 线**：只有 A 线失败、且本地已知权益/额度允许时，才走云端 ASR + LLM + TTS。短答 100–200 字；每台有限总额度、每日次数上限、按激活月梯度释放。
- **兜底**：A 失败且 B 不可走 / 超时 / 拥挤时，播本地"高情商"兜底录音（轮换，不冷场）。

**当前真实状态（务必按此理解，不要脑补）：**

| 能力 | 状态 | 证据 |
|---|---|---|
| 主机三条路由 A_LOCAL / A_FALLBACK / B_CLOUD(mock) | 已实现、已测 | `tools/demo.py` 三条命令，见 04 |
| 板端 A 线命中：唤醒词 → 固定问句 → 播放 | **已通** | 新板日志 `VOICE_ROUTE route=A_LOCAL` → `PLAY_END rc=ESP_OK` |
| 板端"低置信 / 未识别 → 兜底" | **未通**（静默） | 板上 0.698 / 0.453 置信度被 VoiceGate 拒绝后无任何动作 |
| 板端 B 线 | **未通** | 固件 `cloud=DISABLED`，没有真实云端 |
| 真实云 ASR / LLM / TTS | **未接** | 只有 `DemoProvider` 零网络 mock |
| 80% 覆盖率 / 大库 / 量产 | **未验证** | 当前 7 个意图、23 条记录、24 个评测样例 |

## 2. 仓库地图

| 路径 | 作用 | 协作期权限 |
|---|---|---|
| `core/` | 便携 C++ 目录匹配 + VoiceGate 状态机 + 跨语言对照 | **只读**（项目负责人独占） |
| `firmware/` | 板端 ESP-IDF 工程（串口、播放、路由、语音入口） | **只读** |
| `firmware-speech/` | 语音固件工程（链接 esp-sr、分区表、构建） | **只读** |
| `hybrid/` | 主机 Python 参考实现（catalog/budget/gateway/router/packs/builder/http_api/transport） | 可改，但按任务限定文件 |
| `tools/` | 构建、测试、演示、打包、串口脚本 | 可改；**串口类脚本只能读不能跑** |
| `tests/` | unittest（55 项） | 可改、可新增 |
| `demo/` | 内容源、签名出厂包、录音、评测样例 | 可新增草案文件，**不改已有录音和出厂包** |
| `docs/` | 设计文档（PLAN/ARCHITECTURE/PORTS 等） | 可新增；改旧文档先说明 |
| `inputs/` | 用户原始设计文档 | **只读** |
| `vendor/` | ESP-IDF 组件源码 | **只读** |
| `state/` `build/` `artifacts/` `releases/` | 本机密钥、数据库、日志、构建产物、历史包 | **不在协作包内，禁止触碰** |

## 3. 数据流

```
输入（文字，或有限识别器的意图 ID）
  → 归一化（全半角/标点/空白）
  → 规则过滤（否定词、required_any、forbidden）
  → 字符二元组相似度打分 0..1000，按 answer_id 聚合
  → 命中？ ──是──→ A_LOCAL：读预制录音并播放（不触云）
      │
      否
      ↓
  本地已知权益/额度/网络/每日次数允许？ ──否──→ A_FALLBACK：轮换播兜底录音
      │是
      ↓
  网关一次提交（鉴权 + 容量槽 + 预算原子预留）
      → 云端 ASR/LLM/TTS（当前仅 mock）
      → 成功且未超时、回合未过期 → B_CLOUD 短答
      → 失败/超时/拥挤/迟到/被拒 → A_FALLBACK
```

关键点：A 线永远不触云；有限意图 ID **不会**被编造成文本发给云端；`cloud_state` 必须来自设备可信状态，不能由请求方自称。

## 4. 契约速查（详细见 03）

- 目录二进制 **ATKB**：20 字节小端头 `4s H H I I I`（magic="ATKB"、schema=1、record_count、content_version、payload_bytes、CRC32）+ role/locale + 每记录 7 个长度前缀字段。上限：64 条、64 KiB；查询 ≤256 字节。
- CRC32 只查损坏；发布真实性靠 ECDSA P-256 签名 + SHA-256（`manifest.sig`）。
- `Decision` 字段：`route / reason / answer_id / text / audio_id / score / correct_coverage_candidate`；route ∈ {`A_LOCAL`, `A_FALLBACK`, `B_CLOUD`, `DISCARD`}。
- **answer_id（语义）≠ audio_id（录音）**；同一答案的多种问法共用一个 answer_id，且文本/录音/类型必须一致。
- 预算用整数微元（1 元 = 1,000,000）；状态 `reserved / started / unknown / settled / cancelled`；超时保留可能已发生的费用，不自动退款；`request_id` 幂等。
- 网关单进程有界槽、不排队；挤不进去返回 `busy`；客户端超时不释放槽位，迟到结果只结算、不推送。
- 串口命令是**测试入口**，不是产品接口；`@intent:<id>` 和直接打字都不是语音识别。

## 5. 没有板子时能验证什么

**能**：全部 Python/C++ 主机测试、三条路由、预算账本与故障路径、签名内容包与双槽更新、内容评测、可用纯 Python 复刻设备判定逻辑做回归；如果本机装了 ESP-IDF，也能编译固件（但不代表真机可用）。

**不能**：麦克风采样、真实识别准确率、喇叭播放、掉电恢复、真实云端费用、量产一致性。**不要写"已验收 / 已通过真机"。**

## 6. 常用命令

Windows（PowerShell）：

```powershell
cd C:\你的路径\AITOY_NEW
.\tools\Build-Host.ps1          # 需要 VS 2022/2026 + CMake + Ninja；脚本里有硬编码路径，见 04
.\tools\Check.ps1               # C++ 对照 + 55 项 unittest + evaluate，必须全绿
python tools\demo.py 你是谁
python tools\demo.py 今天天气怎么样
python tools\demo.py 今天天气怎么样 --cloud-sim
```

Linux / macOS（等价，无 PowerShell）：

```bash
cmake -S . -B build/host -DCMAKE_BUILD_TYPE=Release
cmake --build build/host -j
./build/host/voice_gate_check
python3 -m unittest discover -s tests -t . -v
python3 tools/evaluate.py
```

依赖：Python ≥3.11，`cryptography>=44,<47`（`pip install -e .` 或 `pip install "cryptography>=44,<47"`）；C++17 编译器；CMake ≥3.20；Ninja。

## 7. 给 AI 的 10 条硬规则

1. 先 `git status` / `git log -1`，确认基线一致；不要吞掉未提交改动，不要 rebase 用户的分支。
2. 一次只做一个任务包；改动最小；不重构无关文件，不批量改格式。
3. 不改 `firmware/`、`firmware-speech/`、`core/`、`vendor/`。需要接口变更时写提案到 `COLLAB/proposals/`，不要直接改。
4. 不新增第三方依赖（`cryptography` 除外）；不联网；不调用收费服务。
5. 不读、不写 `state/`；不把密钥、设备数据、原始全片备份放进任何交付物。
6. 提交前跑 `tools\Check.ps1`（或 Linux 等价命令），把尾部输出存进 `test.log`。
7. 中文注释/文档，英文标识符；提交信息格式 `W<n>: 一句话`。
8. 每个任务必须交 `NOTES.md`：改了什么、怎么验证、遗留问题、风险、是否触碰禁改路径。
9. 不把 mock 说成云、不把文字输入说成 ASR、不把主机测试说成真机。
10. 遇到需要产品决策的（阈值、内容口径、策略选择、成本规则），写进问题清单并停下来，不要猜。

## 8. 你可以做什么

任务清单见 [COLLAB/02_PARALLEL_TASKS.md](COLLAB/02_PARALLEL_TASKS.md)，共 9 个包：

| 编号 | 任务 | 冲突风险 | 建议 |
|---|---|---|---|
| W0 | 环境自检（30 分钟） | 无 | 必做 |
| W1 | 两条线验收台与评测扩容 | 低 | **首选** |
| W2 | 可替换检索层原型与阈值校准 | 低 | 第二批 |
| W3 | 预算/网关故障注入测试 | 低 | **首选** |
| W4 | 拥堵保底策略仿真（两方案对比） | 无 | 第二批 |
| W5 | 内容工程：100 条问答草案与意图分类 | 中（只交草案） | 第二批 |
| W6 | 设备逻辑仿真器（纯 Python 复刻判定） | 低 | **首选** |
| W7 | 内容包校验 CLI 与双槽掉电模拟 | 低 | 第二批 |
| W8 | Linux 等价脚本 + CI | 低 | 随时 |

推荐第一轮：**W1 + W3 + W6 + W8**，互不冲突，且能直接提升用户烧板前的把关能力。

## 9. 回传

见 [COLLAB/05_COLLAB_RETURN_FLOW.md](COLLAB/05_COLLAB_RETURN_FLOW.md)。最小交付：一个基于 `base_commit` 的 patch（或 git bundle）、`NOTES.md`、`test.log`、`git diff --stat`。不要直接改项目负责人的工作树。

## 10. 当前已知缺口（不要自己脑补）

1. 板端"低置信/未识别 → 兜底"未实现：`firmware/main/main.cpp:117-118` 用 `match_intent` 后直接取兜底，但没有"未命中"分支；语音路径实际只有 A_LOCAL。
2. `firmware/main/speech.cpp:29` 的问句映射错了：`"ni de er duo hui fa guang ma"` 映射到 `hat`，应为 `ears`；对应答非所问。
3. 7 个意图只覆盖 7 个固定答案，不能回答开放问题；不要把它宣传成"能聊天"。
4. B 线真实供应商、计费、限流、隐私合规都未接；`DemoProvider` 只是夹具。
5. 唤醒词阈值（350/250/850）与 700/120 相似度阈值都是原型默认值，未经用户/数据验收，只可建议、不可当结论。
6. 兜底录音只有 3 条，轮换策略固定；用户设计里的"几百条高情商兜底"尚未落地。
7. 拥堵保底两方案（先探测服务器 vs 先说"让我想想"拖延）尚未决策，W4 就是为这个决策提供数据。
8. 存储/大库（16–32GB、约 200 万条）只是用户设想，当前是 64 条/64 KiB 的小库原型。
9. 掉电恢复、双槽提交只在电脑文件系统模拟过，未上板验证。
10. 文档滞后：README/TESTING/HANDOVER 仍以 v0.2/v0.3.0 口吻；以本文件为准。

## 11. 常见坑

- PowerShell 5.1 会把原生命令的 stderr 当成错误终止脚本；用 `$ErrorActionPreference='Continue'` 包住，或 `cmd /c` 调用（`tools\Build-Speech.ps1` 里有现成写法）。
- 直接通过管道调用 `powershell`，退出码可能假报失败；用 `cmd /c "... & echo EXIT=%ERRORLEVEL%"` 核对。
- PowerShell 的 `>` 重定向默认 UTF-16；用 `Out-File -Encoding utf8` 或 `Set-Content -Encoding utf8`。
- Python 缺 `cryptography` 时 `tools/demo.py` 会直接 ImportError；先装依赖。
- `tools\Check.ps1` 要求先有 `build/host/*.exe`；顺序是 Build-Host → Check。
- 不要手改 `demo/factory/catalog.bin`：它是签名包，私钥不在协作包内。要试内容，用 `tools/create_dev_keys.py` 生成自己的开发密钥，再用 `tools/build_pack.py` 构建到临时目录。
- `demo/evaluation.json` 是冒烟样例，不是代表性数据集；扩充时保留原有 `purpose` 字段的诚实说明。
- 不要运行 `tools/board_test.py`、`tools/flash_dedicated.py`、`tools/voice_watch.py`、`tools/serial_cmd.py`、`tools/mic_test.py`、`tools/voice_monitor.py`、`Start-BoardTest.cmd`：它们会打开串口或要求授权板。
- `@intent:<id>`、`@play:<id>`、直接打字都是**测试入口**，与麦克风识别不是一回事。
