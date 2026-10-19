# 03 架构与接口契约（动手前必读）

本文件把"不能改错的边界"写死。你改实现可以，**改契约必须单独提出来**，否则会破坏 C++/固件/验收台的一致性。

## 0. 三条总原则

1. **设备负责"能不能答、答哪条"**；云端负责生成，但**准入（预算/额度/在线）由服务端账本裁决**，设备端状态只作提示。
2. **所有金额是整数微元（micro-yuan，1 元 = 1,000,000）**；禁止浮点。
3. **超时/结果不明时保留已发生的费用**，不自动退款，不把未知状态说成免费。

## 1. 分层图

~~~
┌──────────────────────────────────────────────────────────────┐
│ 设备（ESP32-S3，rabbit_r26 / zh）                             │
│ 麦克风 → MultiNet 有限词表 → VoiceGate 闸门                    │
│   → 本地目录 Catalog.match_intent → 命中：播 PCM/Flash 音频    │
│   → 未命中：礼貌兜底（音频）                                    │
│   （固件 v0.3.2 尚未实现"未命中音频兜底"，见 01 的缺口表）       │
└──────────────────────────────┬───────────────────────────────┘
                               │ 仅当状态允许（原型：纯软件）
┌──────────────────────────────▼───────────────────────────────┐
│ 主机参考实现（Python，禁止联网到真实云）                        │
│  Router ── A_LOCAL ── Catalog（ATKB）                           │
│     │        └─ A_FALLBACK ── 轮换兜底音频                       │
│     └─ B_CLOUD ── Gateway ── Budget(Ledger, SQLite)             │
│                       │                                         │
│                       ├─ Provider（DemoProvider 模拟）           │
│                       └─ HTTP /v1/turn（HMAC，回环）             │
│ 内容供应链：build_pack → Bundle → PackStore 双槽 → 设备         │
└──────────────────────────────────────────────────────────────┘
~~~

## 2. 目录（与契约相关的文件）

| 路径 | 角色 | 可否修改 |
|---|---|---|
| hybrid/router.py | 三路决策 | 可（不改 Decision 字段语义） |
| hybrid/catalog.py | ATKB 读 + Python 匹配 | 可（不改二进制格式） |
| hybrid/gateway.py | B 线准入、超时、缓存 | 可（不改 CloudReply 语义） |
| hybrid/budget.py | 服务端账本 | **谨慎**（状态机/金额语义不可改） |
| hybrid/builder.py、hybrid/packs.py | 打包/校验/双槽 | **谨慎**（格式/签名验证不可放松） |
| hybrid/http_api.py、hybrid/transport.py | 回环 RPC | 可（不改签名串格式） |
| core/src/catalog.cpp、core/include/hybrid/voice_gate.hpp | 设备端核心（C++） | **只读**（归主负责人） |
| firmware/** | 固件 | **只读** |
| tests/* | 既有 55 项测试 | 只增不改；必须保持全绿 |
| demo/factory/* | 已签名的测试内容包 | **不可改**（改了就破坏签名基线） |

## 3. 内容包 ATKB 二进制（设备直接读取）

~~~
偏移 0   4B   magic "ATKB"
+4       2B   schema = 1（小端 uint16）
+6       2B   count 记录数（≤64）
+8       4B   version 内容版本（uint32，单调递增）
+12      4B   body 字节数（≤65536）
+16      4B   CRC32(body)（IEEE）
共 20 字节头
~~~

body 里先是 role、locale 两个字符串，再逐条记录 7 个字段：

~~~
answer_id, pattern, text, audio_id, required_any, forbidden, kind
~~~

- 每个字段 = uint16 长度 + UTF-8 字节（单字段 ≤ 2048B）。
- 查询文本上限 **256 字节**（不是字符）。
- **answer 别名约束**：同一条目若 pattern 与 text 指向同一 answer_id，text/audio_id/kind 必须逐字一致，否则加载失败。
- role/locale 必须与运行时参数完全一致，否则拒绝（C++ 读取器以 exit 3 表示语言不符，别把它当崩溃）。
- 匹配是归一化（全角→半角、小写、去标点空格等）后的 Dice 双字符相似度，不是语义向量。
- 阈值/差值在 hybrid/catalog.py 的 match(text, confidence_milli=1000, threshold=700, margin=120)；ASR 置信低于 **650** 直接判 low_asr_confidence。

## 4. Bundle（发布单位）

一个 Bundle 目录 = 三个内容文件 + 两个签名文件：

~~~
manifest.json      schema=1
manifest.sig       ECDSA P-256 over canonical(manifest)
catalog.bin
audio.pak          全部音频按 assets.json 顺序拼接（Ogg，Opus/Vorbis）
assets.json        { audio_id: {offset, bytes, sha256, codec} }，canonical JSON
~~~

manifest.json 必填字段：schema、firmware_abi（当前 1）、role、locale、version、provenance、content_stage（原型固定 prototype_not_production_approved）、files（三个文件各含 bytes 与 sha256）。

Bundle 校验顺序（hybrid/packs.py 的 Bundle 类，别绕过）：
1. 文件必须存在、是普通文件、不得是符号链接/越界路径；manifest ≤16KiB，sig ≤256B。
2. 签名 -> schema/role/locale -> version>0 -> firmware_abi=1 -> files 集合必须恰好三项。
3. 每个文件 bytes 与 sha256 逐项核对（sha256 小写 hex）。
4. catalog.bin 头部 version 必须等于 manifest.version。
5. assets 的每个 audio_id 都能在 catalog 记录里找到；audio.pak 每段以 OggS 开头。

## 5. PackStore 双槽回滚

- 目录下只有 commit.0.json / commit.1.json 两个信封文件，各指向一个内容槽。
- 信封：{ data: {slot:"A"|"B", seq, highest_version, previous_slot, previous_version}, sha256 }，其中 sha256 = sha256(canonical(data))。
- active() 按 seq 从大到小，依次尝试 (slot, highest_version) 和 (previous_slot, previous_version)；manifest 版本必须匹配，否则跳过。
- install(source, fault=None)：先完整校验新包，再写**另一个**槽（不动当前槽），fsync + os.replace 原子落盘，最后写 journal。fault 参数供测试注入（写盘/落盘阶段失败必须在 active() 仍返回旧版本）。
- 结论：**"升级失败自动回退"是这里保证的**，不要改成"先删旧再写新"。

## 6. Router 决策（全部路由/原因词汇）

~~~
A_LOCAL      local_match / local_intent               命中本地目录
A_FALLBACK   below_threshold / ambiguous / empty_input / invalid_input /
             low_asr_confidence / unknown_intent / cloud_locally_blocked /
             gateway_failure / <网关原因>              本地兜底
B_CLOUD      cloud_answer                              云端作答
DISCARD      stale_turn                                被新语音打断的旧回合
~~~

- LocalCloudState(enabled, network_online, entitlement_verified, entitlement_expires, remaining_hint_micro, daily_remaining_hint).permits(now)：四项全为真且 0 <= now < entitlement_expires 才允许 B 线；**这是提示，不是授权**，真正准入在服务端账本。
- Router.ask(text, request_id, cloud_state, now_epoch, confidence)：先 catalog.match；未命中且 B 不允许 → 直接 A_FALLBACK/cloud_locally_blocked；允许才提交网关。
- Router.ask_intent(intent_id, confidence)：有限词表路径，未知 intent → 兜底 unknown_intent；置信 <650 → low_asr_confidence。
- interrupt() 递增 generation；异步返回后发现 generation 变了 → DISCARD/stale_turn，**不得**把旧答案播出来。
- 兜底永远有答案：Catalog.fallback(sequence) 轮换 3 条兜底音频，耗尽后回绕。

## 7. 预算账本（服务端权威）

- provision(device, role, locale, activated, total_micro=20_000_000, daily_limit=30)：只 INSERT，**重新注册不能重置预算**；role/locale 必须与请求一致（device_scope）。
- 12 个月释放权重：(4000,3300,2700,1800,1600,1400,1200,1000,900,800,700,600)，合计 20000；**前 3 个月 10000 = 50%**。按月内已过天数比例释放，累计整数边界（不会因取整丢微元）。
- 请求状态机：reserved → started → unknown → settled，reserved → cancelled。只有这些转移合法。
- reserve 检查顺序（返回原因即 W3 的断言点）：invalid_reservation → device_scope → idempotency_conflict → already_<state> → account_frozen → clock_rollback → daily_limit → total_budget → release_limit → admitted。
- 幂等键 = (device, request_id)；同键不同 fingerprint = idempotency_conflict；同键同指纹重复提交返回 already_<state> 且 replay=True。
- settle：只允许 started/unknown/settled；同额重放幂等；不同额抛 ValueError；**actual > reserved 时冻结设备**（不隐藏超支）。
- snapshot 的 held 只统计 reserved/started/unknown；spent 只统计 settled；金额永远是整数微元。

## 8. 网关（B 线准入与超时）

Gateway(ledger, provider, capacity=2, timeout_s=3.0, clock=None).submit(CloudRequest)：

1. 校验 request_id 正则 [A-Za-z0-9_-]{1,64}、text 非空且 ≤256 字节，否则 invalid_request。
2. fingerprint = sha256(canonical({role,locale,text}))。
3. 并发槽（BoundedSemaphore，非阻塞）：拿不到 → busy（**不排队**，这是"拥堵先拒"的原型语义）。
4. ledger.reserve：失败时若该请求已结算且有缓存 → 直接回放缓存；否则返回 CloudReply(False, reserve.reason)。
5. ledger.start 失败 → cancel_unstarted + ledger_unavailable。
6. 提交线程池；提交失败 → ledger.unknown + provider_unavailable。
7. 完成回调：答复为空或 >200 字符 → 仍结算 + invalid_provider_output；正常 → 结算后 actual≤ceiling 才写缓存并 cloud_answer；超出 ceiling → provider_cost_overrun。
8. 超时：future.result(剩余) 超时 → ledger.unknown + deadline；回调没能在截止前完成（settled.wait 失败）→ 同样 unknown + deadline。
9. **不取消已提交的线程**（可能已经产生费用）；不把 timeout 当退款。

DemoProvider 契约：ceiling_micro=100_000，固定回答"这是模拟云端的短回答，尚未连接真实模型。"，actual_micro=30_000，usage 中 provider=simulation、billable=False。

## 9. 回环 HTTP（仅 127.0.0.1）

- 端点：GET /healthz → 200 {"isolated":true,...}；POST /v1/turn → 200 CloudReply JSON。
- Body ≤4096B；发 Transfer-Encoding 直接 413。
- 头：X-Device-ID、X-Timestamp（Unix 秒）、X-Signature。
- 签名串（**逐字**，\\n 表示换行）：
  POST\\n/v1/turn\\n{device}\\n{timestamp}\\n{sha256(body).hexdigest()}
  用设备密钥做 HMAC-SHA256，hex 小写。
- 时间偏差 >60s 或设备密钥不存在或签名不符 → 401 authentication；JSON 字段不是恰好 request_id, role, locale, text（且都是 str）→ 400 invalid_request；任何内部异常 → 503 unavailable，**响应不得包含请求内容/密钥/异常栈**。
- transport.LoopbackGateway(endpoint, device_id, secret, timeout_s=4)：只接受 http + 127.0.0.1/localhost + 无 userinfo/query/fragment，否则构造即 ValueError；异常一律 transport_failed。

## 10. 设备串口与日志（真机验收用）

串口命令（firmware/main/main.cpp）：@status、@play:boot、@gate:wake=N&q=M、@gate、@always:1/0、@listen、@miccheck、@intent:<id>、直接输入文字。

关键日志标记（同事写仿真/W6 时按这些字段解析）：
- GATE_INFO wake=.. pair=.. pair_ms=.. question=.. window_s=.. always=..
- DETECTED command_id=.. confidence=.. rms=.. → 高置信才有 VOICE_ROUTE route=.. reason=.. answer=.. audio_id=.. score=..
- VOICE_ROUTE route=A_LOCAL|A_FALLBACK|B_CLOUD ...
- PLAY_START id=.. pcm_bytes=.. / PLAY_END rc=...
- ASR_STATUS mode=FINITE_CN ready=1；STATUS version=0.3.2 ... cloud=DISABLED ...
- 串口输入不是语音：@intent/打字验证**只证明映射**，不能当开放式 ASR 证据。

## 11. 版本与兼容

| 版本号 | 含义 | 兼容规则 |
|---|---|---|
| schema=1 | ATKB / manifest 结构 | 加字段必须升 schema；旧固件要拒读 |
| firmware_abi=1 | 固件读取接口 | 变更需主负责人批准 |
| version（内容） | 单调递增整数 | 设备只接受 ≥ 当前版本；同版本重装幂等 |
| app_version=0.3.2 | 固件版本 | 烧录/验收文档以此为准 |
| pair_ms=3000、window=30s、wake=350、pair=250、question=850 | 真机调参默认值 | 改默认值 = 改验收脚本，需同步文档 |

## 12. 接口速查（签名以代码为准）

~~~python
from hybrid.catalog import Catalog
c = Catalog(data: bytes, role, locale)
c.match(text, confidence_milli=1000, threshold=700, margin=120)  # -> Match(record, score, second_score, reason)
c.match_intent(intent_id, confidence_milli=1000)                # <650 拒绝
c.fallback(sequence: int)                                       # -> Record

from hybrid.router import Router, LocalCloudState
r = Router(bundle, device_id="demo-device", gateway=None)
r.ask(text, request_id, cloud_state, now_epoch, confidence)     # -> Decision
r.ask_intent(intent_id, confidence)                             # -> Decision
r.interrupt()

from hybrid.budget import Ledger
led = Ledger(path); led.connect(); led.provision(...); led.reserve(...); led.start(...)
led.unknown(...); led.cancel_unstarted(...); led.settle(...); led.snapshot(device)

from hybrid.gateway import Gateway, CloudRequest
g = Gateway(ledger, provider, capacity=2, timeout_s=3.0)
g.submit(CloudRequest(device_id, request_id, role, locale, text))  # -> CloudReply
g.close()

from hybrid.http_api import make_server, signature
from hybrid.transport import LoopbackGateway
~~~

## 13. 跨语言一致性（W1 的验收基础）

- 设备端 C++ 与主机 Python 必须对同一 catalog.bin + 同一查询给出**完全一致**的 reason/answer_id/score/second_score。
- 一致性测试入口：tests/test_cpp_parity.py；CLI：build/host/matcher_cli <catalog.bin> rabbit_r26 zh <confidence> [intent]，stdin 输入查询，stdout 制表符分隔四列，语言不符 exit 3。
- 新增/修改匹配规则时，**必须同时改 Python 与 C++**，并让 python tools\Check.ps1 全绿；只改一侧视为未完成。

## 14. 绝对不要动的契约

1. 金额单位与整数语义（微元）。
2. 请求状态机的合法转移与"超时保留费用"。
3. ATKB 头、字段顺序、上限、role/locale 校验。
4. Bundle 的"签名 -> 哈希 -> 版本一致 -> OggS"校验顺序（不能因为"跑得快"放松）。
5. HMAC 签名串和 60s 窗口。
6. 兜底路径必须永远有音频/文本可播（不能出现"没答案"）。
7. 设备端/catalog 的 reason 字符串（上层按字符串断言）。
