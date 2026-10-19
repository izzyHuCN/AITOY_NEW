# 02 可并行任务清单

> 规则：一个任务包一个人做；改文件范围写在任务里；超出范围先在 `COLLAB/proposals/` 写提案。
> 所有任务都以 [SNAPSHOT.json](SNAPSHOT.json) 的 `base_commit` 为基线，交付见 [05](05_COLLAB_RETURN_FLOW.md)。

## 0. 共同约定

- 语言：Python ≥3.11，仅标准库 + `cryptography`；不联网。
- 测试：新增行为必须有 unittest；不得删改既有测试来"通过"。
- 证据：报告里贴命令和输出尾部；区分"主机侧"与"真机"。
- 禁改：`firmware/`、`firmware-speech/`、`core/`、`vendor/`、`state/`、`demo/factory/`、`demo/recordings/`、`demo/source.json`。
- 命名：分支 `collab/W<n>-<名字>`；提交 `W<n>: 一句话`。

## W0 环境自检（0.5 小时，必做）

**目标**：确认协作包在本机可跑，避免做到一半发现环境问题。

**做法**：按 [04](04_BUILD_TEST_NO_BOARD.md) 跑基线；记录 OS、Python、编译器、CMake、cryptography 版本；把结果写入 `test.log`。

**验收**：`voice_gate_check` 输出 "voice gate checks passed"；unittest 55 项全过；`evaluate.py` 输出与基线一致（24 例、12 本地、12 兜底、0 误答、provider_calls=0）。不一致就停下来报告，不要"修到一致"。

**交付**：`NOTES.md`（环境 + 结果 + 差异）。

## W1 两条线验收台与评测扩容（1–2 天，首选）

**为什么值钱**：现在只有 24 个冒烟样例，无法回答"改完之后有没有变差"。这是所有后续工作的地基。

**改哪里**：
- 新增 `tests/test_acceptance.py`：用 `hybrid.router.Router` 直接构造三类路径，不启动子进程、不碰串口：
  1. A_LOCAL：`你是谁` → `identity`，`provider_calls==0`；
  2. A_FALLBACK：云关闭/网络离线/权益过期/日限用尽 → `route=='A_FALLBACK'`，原因正确；
  3. B_CLOUD：打开 `--cloud-sim` 等价的 `LocalCloudState` + `Gateway(DemoProvider)` → `route=='B_CLOUD'`，`provider_calls==1`；
  4. 边界：`request_id` 非法、文本超 256 字节、空文本、低置信 100、`ambiguous`、`below_threshold`、并发时 `busy`、`interrupt()` 后 `DISCARD/stale_turn`。
- 改造 `tools/evaluate.py`：支持 `--fixture`（默认 `demo/evaluation.json`）和 `--json`；输出 precision/recall 风格统计（本地作答数、正确数、误答数、兜底数、按类别细分）；**保留**原字段名，避免破坏既有引用。
- 扩充 `demo/evaluation.json` 到 **≥100 例**，分五类并标注 `category`：`positive`（7 意图的各说法）、`negative`（无关问题、否定、相似实体）、`low_confidence`、`invalid`（空串、超长、控制字符）、`boundary`（同答案多说法、易混意图）。原 24 例保留。
- 可选：`tools/demo.py` 增加 `--json` 已被满足则不加。

**不要做**：不改 `hybrid/catalog.py` 的打分逻辑；不追求"覆盖率 80%"结论；不录音。

**验收命令**（全部通过）：
```
python -m unittest tests.test_acceptance -v
python tools/evaluate.py --json
powershell -NoProfile -File tools/Check.ps1    # 或 Linux 等价
```
**验收标准**：`negative` 类误答为 0；`positive` 类在现有阈值下 ≥90% 命中；总数 ≥100；`Check.ps1` 全绿；报告注明"这是冒烟集，不代表市场覆盖率"。

**交付**：patch + 扩充后的 fixture + 基线/新结果对照表 + NOTES。

**冲突**：`tests/` 新文件、`tools/evaluate.py`、`demo/evaluation.json`。与 W3/W5/W6 不冲突（不同文件）。

## W2 可替换检索层原型与阈值校准（2–3 天）

**为什么值钱**：用户设想 200 万条库，当前二元组 Dice 只适合小库；需要先在主机侧验证"换检索器是否真的更好"，再谈上板。

**改哪里**：
- 新增 `hybrid/relevance.py`：定义可替换的 `Scorer` 协议（`score(query: str, pattern: str) -> int`，0..1000，确定性、纯标准库），实现至少两个候选：字符 bigram Dice（基线）、token/字面重合 + IDF 变体；**不改** `hybrid/catalog.py`。
- 新增 `hybrid/alt_catalog.py`（或同文件内的 `AltCatalog`）：读取同一份 ATKB 字节，复用 `Catalog` 的解析与过滤，仅替换打分；查询接口与 `Catalog.match()` 同签名。
- 新增 `tools/calibrate.py`：在 `demo/evaluation.json`（或 W1 扩充版）上扫阈值/差值组合，输出 precision/recall/F1 表和推荐参数；支持 `--scorer dice|overlap|...`。
- 新增 `tests/test_relevance.py`：确定性、边界（空串、超长、标点、全半角）、不劣于基线的保证（至少不能更差）。

**不要做**：不改 `core/` 的 C++ 实现（如要同步，先写提案）；不引入第三方库；不宣称"支持 200 万条"。

**验收**：`python tools/calibrate.py` 输出表格；`python -m unittest tests.test_relevance -v` 全绿；报告给出"是否建议替换、建议阈值、代价（时延）"。

**交付**：patch + 校准报告（含数据表）+ NOTES。

**冲突**：新增 `hybrid/relevance.py`、`hybrid/alt_catalog.py`、`tools/calibrate.py`、`tests/test_relevance.py`；与 W1 的 fixture 有读取依赖，建议在 W1 合并后再基于新 fixture 校准。

## W3 预算/网关故障注入测试（1–2 天，首选）

**为什么值钱**：账本和网关是"钱和信任"的边界，最怕边界条件。当前测试覆盖正常路径，故障路径不够。

**改哪里**：新增 `tests/test_faults_budget.py`、`tests/test_faults_gateway.py`（不改现有测试）：
- 预算：重复 `request_id` 同指纹（幂等）、同 ID 不同内容（拒绝）、超时转 `unknown` 保留最坏费用、`started` 不可退款、`cancel_unstarted` 可退款、超支冻结、日限边界（29/30/31）、激活日边界（释放前/当天/次月）、时钟回拨、进程重启后账本不丢。
- 网关：provider 抛异常、provider 超过 `timeout_s`、迟到结果只结算不推送、容量 1 时并发第二个返回 `busy`、客户端超时后槽位仍占用（用可控 provider 验证）、结算金额超过 `ceiling_micro`、`settle` 后重复请求命中缓存、非法 `request_id`/超长文本/空白文本。
- 用假的 `Provider`/`Clock` 控制时间，不 sleep 长于必要；整套测试 <10 秒。

**不要做**：不修改 `hybrid/budget.py` / `hybrid/gateway.py` 来"让测试通过"；发现 bug 先写最小复现 + 提案。

**验收**：`python -m unittest tests.test_faults_budget tests.test_faults_gateway -v` 全绿；覆盖率清单逐条对应；发现的问题列入 NOTES。

**交付**：patch + 测试清单 + 发现的 bug（如有）+ NOTES。

**冲突**：只新增两个测试文件；与 W1/W6 不冲突。

## W4 拥堵保底策略仿真（1 天）

**为什么值钱**：用户明确卡在两个方案之间（先探测服务器状态 vs 先说"让我想想"拖延）。需要数据，不是感觉。

**改哪里**：新增 `tools/sim_congestion.py` + 报告 `COLLAB/reports/congestion_sim.md`（或 `docs/` 下新文件）：
- 输入：到达率 λ（每分钟）、容量（默认 2）、provider 时延分布（对数正态，参数可配）、超时 3s、探测耗时、拖延话术时长（如 1.2–2.0s）。
- 策略 A：先探服务器（额外 150–400ms，探活失败立即兜底）；策略 B：先播"让我想想"再等结果，超时兜底；策略 C：直接兜底（对照）。
- 输出：兜底率、首字时延 p50/p95、话术重叠率、无效等待占比、估计浪费费用；固定随机种子，结果可复现。
- 报告给结论区间和"在什么参数下选哪个"，不要单点结论。

**不要做**：不改固件、不改网关；不引入 numpy/scipy（用 random/statistics 手写）。

**验收**：`python tools/sim_congestion.py --help`；默认参数跑出表格；报告含假设、局限、推荐。

**交付**：脚本 + 报告 + NOTES。

**冲突**：全新文件；无冲突。

## W5 内容工程：100 条问答草案与意图分类（2–3 天）

**为什么值钱**：A 线覆盖率最终取决于内容。现在只有 7 个意图，用户需要"100 条问答"的起点。

**改哪里**：
- 新增 `demo/source.draft.json`（**不要改** `demo/source.json`）：100 条儿童口吻问句，映射到 7 个已有 answer_id + 建议新增的 10–20 个意图（新意图只写 `text` 草案，`audio_id` 留空并标注 `needs_recording: true`）；每条给 `required_any`/`forbidden` 建议（可选）。
- 新增 `tools/content_lint.py`：校验结构、重复短语、answer_id 一致性、文本长度（B 线短答 100–200 字）、危险内容词表（自伤/暴力/成人/隐私索取）告警。
- 新增 `docs/CONTENT_GUIDE.md`：写作规范（语气、长度、儿童安全、版权、审核流程）、录制清单、如何从评测误答反推内容缺口。
- 可选：新增 `tests/test_content_lint.py`。

**不要做**：不录音、不合成 TTS、不使用网络素材、不写未经审核的新答案进 `demo/source.json`；不改出厂包。

**验收**：`python tools/content_lint.py demo/source.draft.json` 通过（警告可接受）；100 条计数准确；指南含审核人/版权/隐私小节。

**交付**：草案 + lint 工具 + 指南 + NOTES（明确"未录音、未审核、未上板"）。

**冲突**：新增文件为主；若 W1 同时改 `demo/evaluation.json`，两边都在 `demo/` 但不同文件，可并行。

## W6 设备逻辑仿真器（1–2 天，首选）

**为什么值钱**：用户每次改板端逻辑都要烧板、试错、再看日志，成本高。若能用纯 Python 忠实复刻"识别结果 → 门控 → 路由 → 播放/兜底"的判定，就能在电脑上先回归，再决定是否烧板。

**改哪里**：
- 新增 `tools/device_sim.py`：输入事件流（JSON 或命令行场景），字段 `{t_ms, command_id, confidence, runner_up, always_listen}`；输出动作序列（`ARM`、`PLAY:<audio_id>`、`FALLBACK:<answer_id>`、`IGNORE`），严格对齐：
  - `core/include/hybrid/voice_gate.hpp` 的 `accept/accept_unwindowed`（含 120 差值、3s 双拍、30s 窗口、id 范围、阈值）；
  - `firmware/main/main.cpp:113-124` 的语音分支（`@wake` 播 `wake`；意图命中播答案；否则兜底轮换）；
  - `firmware/main/speech.cpp:25-35` 的命令表（含当前错映射与重复 id 1，作为**兼容模式**保留）。
- `--policy current|proposed`：`current` 复刻现状（含 bug）；`proposed` 实现"低置信/未识别 → 兜底"的候选逻辑，供用户对比。
- 新增 `tests/test_device_sim.py`：至少 20 个向量，覆盖唤醒单拍/双拍/超时、问句窗口内/外、低置信、歧义（runner_up 差<120）、always 模式、兜底轮换、错映射。
- 新增 `docs/DEVICE_SIM.md`：说明仿真与真机的差异（不模拟声学、不模拟播放、不模拟时序抖动）。

**不要做**：不改 `core/`、不改 `firmware/`；不要把仿真结果说成真机验证；不要在仿真器里接真实 ASR。

**验收**：`python tools/device_sim.py --scenario wake_then_question`；`python -m unittest tests.test_device_sim -v` 全绿；向量与 C++ `voice_gate_check.cpp` 的期望一致（逐条对照表）。

**交付**：仿真器 + 测试 + 文档 + NOTES（列明与真机的已知差异）。

**冲突**：全新文件；与 W1/W3 不冲突。

## W7 内容包校验 CLI 与双槽掉电模拟（1 天）

**为什么值钱**：内容包是"可下发的代码"，签名/哈希/版本/回滚一旦出错就是安全事故；需要一个独立、可脚本化的体检工具。

**改哪里**：
- 新增 `tools/pack_verify.py`：`--bundle <dir> --public-key <pem>`（或 `--store <dir>`），校验签名、manifest 字段、文件哈希/长度、角色/语言/ABI/版本递增、音频偏移与 OggS 头；输出 JSON（`ok/reason/details`）；退出码 0/1。
- 新增 `tests/test_pack_verify.py`：正常包、篡改 catalog、篡改音频、错误公钥、版本回退、ABI 不符、缺文件、路径穿越/符号链接。
- 可选：在 `PackStore.install` 故障注入点基础上，补"提交记录写一半"的掉电场景测试（不改 `hybrid/packs.py`，用现有 `fault` 参数）。

**不要做**：不改 `hybrid/packs.py` 的协议；不用真实生产密钥。

**验收**：`python tools/pack_verify.py --bundle demo/factory --public-key demo/publisher.pub` 返回 ok；测试全绿。

**交付**：CLI + 测试 + NOTES。

**冲突**：新增文件为主；与 W3 不冲突。

## W8 Linux 等价脚本 + CI（0.5–1 天，随时）

**为什么值钱**：当前 `Check.ps1` 只有 Windows；同事环境、GitHub Actions、未来服务器都需要 Linux 路径。

**改哪里**：
- 新增 `tools/check.sh`：`cmake -S . -B build/host && cmake --build build/host -j`，跑 `voice_gate_check`、`unittest discover`、`evaluate.py`；`set -euo pipefail`；缺依赖时给清晰提示。
- 新增 `.github/workflows/check.yml`：`ubuntu-latest`，Python 3.11/3.12 矩阵，安装 `cryptography>=44,<47`，跑 `check.sh`；不跑固件构建。
- 可选：`docs/CI.md` 两段说明。

**不要做**：不在 CI 里跑串口/烧录；不缓存 `state/`；不提交构建产物。

**验收**：本地 WSL/Ubuntu 跑通 `bash tools/check.sh`；workflow 语法有效（可用 `actionlint` 自查，非必须）。

**交付**：脚本 + workflow + NOTES。

**冲突**：新增文件；与所有任务不冲突。

## 任务优先级建议

| 轮次 | 任务 | 理由 |
|---|---|---|
| 第一轮 | W0 → W1 + W3 + W6 + W8 | 零冲突、直接提升把关能力 |
| 第二轮 | W2（基于 W1 新 fixture）+ W4 | 检索与策略需要数据 |
| 第三轮 | W5 + W7 | 内容与包安全，依赖前两轮结果 |

## 明确不要做的任务

- 板端兜底/修映射/烧录（项目负责人 P1 独占）。
- 真实云 provider、计费、密钥、限流上线。
- 录音、TTS 合成、网络素材、版权不明内容。
- 修改 `core/`、`firmware/`、`demo/factory/`、`state/`。
- 把 200 万条 / 80% / 量产写成结论。
