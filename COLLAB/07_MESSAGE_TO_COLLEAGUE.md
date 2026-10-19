# 07 给同事的第一封信

> 这份文件写给你（人）；AI 请从 [00_START_HERE.md](00_START_HERE.md) 开始读。

## 这是什么

AITOY 玩偶项目“本地优先 A/B 路线”的**主机侧协作包**：完整 Git 仓库 + 8 份说明 + 可复现的 55 项测试。你不需要板子、串口或云账号，就能在这里做真正有价值的工作。

## 你拿到 / 你没拿到

**有**：完整源码与 .git 历史、签名测试内容包、24 例评测、构建/测试脚本、真机日志摘录与基线证据（reference/）。

**没有**（有意不给）：板子、烧录权限、设备密钥、state/ 下的预算库和串口日志、任何真实云凭据、原项目数据库。这是安全边界，不是不信任。

## 30 分钟上手

1. 解压，进入仓库根目录；用 git log -1 确认能看到 base_commit。
2. 按 [04_BUILD_TEST_NO_BOARD.md](04_BUILD_TEST_NO_BOARD.md) 跑基线。Windows 先 Build-Host.ps1 再 Check.ps1；Linux 用 cmake + unittest。目标是看到 **55 tests OK**、evaluate 24 例、false_local_answers=0。
3. 读 [02_PARALLEL_TASKS.md](02_PARALLEL_TASKS.md)，从 **W1 / W3 / W6 / W8** 里挑一个。这是首轮最不冲突、最容易验收的四块。
4. 动手前把计划（改哪些文件、怎么验收）发给项目负责人；他负责合并和真机验证。

## 你的边界（请当硬规则）

- 不烧录、不复位、不打开串口、不改固件/核心 C++/vendor/签名样例包。
- 不接真实云、不新增付费 API、测试不联网。
- 不改金额单位、账本状态机、ATKB 格式、HMAC 签名串、Bundle 校验顺序。
- 不把“模拟”写成“真实云端”，不把“打字输入”写成“语音识别”。
- 不提交密钥、设备号、state/ 内容。

## 回传什么

每个任务包：patch（或 git bundle）+ NOTES.md + test.log + git diff --stat。模板与验收集见 [05_COLLAB_RETURN_FLOW.md](05_COLLAB_RETURN_FLOW.md)。没有日志的“完成了”会被退回。

## 包里怎么找东西

| 想看什么 | 去哪里 |
|---|---|
| 项目目标、两条线、现状 | 01_PROJECT_AND_TWO_LINES.md |
| 我能接什么活、验收标准 | 02_PARALLEL_TASKS.md |
| 不能改错的接口/数据格式 | 03_ARCHITECTURE_CONTRACTS.md |
| 怎么构建、怎么跑测试 | 04_BUILD_TEST_NO_BOARD.md |
| 怎么交回来 | 05_COLLAB_RETURN_FLOW.md |
| 风险、禁区、待拍板问题 | 06_RISKS_FORBIDDEN_QUESTIONS.md |
| 基线证据、真机日志、环境版本 | reference/ |
| 版本/提交/哈希清单 | SNAPSHOT.json |

## 当前最值得做的（我的建议）

- **W1 验收台**：24 例扩到 100+，这是后面所有优化的度量基础。
- **W6 设备仿真器**：让没有板子的人也能回归 VoiceGate 与路由，直接解决“改完没法验”的痛点。
- **W3 故障注入**：预算/超时/并发是真实上线最容易出事的地方。
- **W8 Linux/CI**：让仓库在任何机器上一条命令自证健康。

## 最后

这个项目的原则是**证据优先**：结论要么有命令输出，要么有真机日志；没有证据就写“未验证”。按这个风格做事，我们不会有返工。
