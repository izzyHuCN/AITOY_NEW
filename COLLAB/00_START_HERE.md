# 00 先读我（10 分钟）

> 这是协作包的入口说明。总说明书是根目录的 [COLLAB_AI_BRIEF.md](../COLLAB_AI_BRIEF.md)。

## 包里有什么

- 完整仓库（含 `.git` 历史），基线提交见 [SNAPSHOT.json](SNAPSHOT.json) 的 `base_commit`。
- 主机 Python 参考实现、C++ 匹配与 VoiceGate、55 项测试、演示脚本、签名内容包样例、评测样例。
- 板端固件源码（只读，用于理解；不要求你编译或运行）。
- 本套协作文档：00–07 + `SNAPSHOT.json` + `reference/`（基线证据、真机日志、环境版本）。

包里**没有**（刻意排除）：

- `state/`：本机开发密钥、预算数据库、串口日志、板上备份信息。
- `build/`、`artifacts/`、`releases/`：构建产物和历史包，可重建。
- 板子原始全片备份、任何真实云密钥、原项目数据库。

## 你的角色

你是**主机侧协作方**：用 AI 编程助手在 Python/测试/内容/文档层并行推进。硬件侧（固件、烧录、真机验收）由项目负责人独占。这样分工的原因是：他手上有唯一一块授权测试板，串口同一时刻只能被一个进程占用，任何人远程烧录都可能把板子变砖或污染证据。

## 10 分钟路线

1. 读根目录 [COLLAB_AI_BRIEF.md](../COLLAB_AI_BRIEF.md) 的第 0–4 节。
2. 跑一遍 [04_BUILD_TEST_NO_BOARD.md](04_BUILD_TEST_NO_BOARD.md) 的"基线确认"命令；把输出贴进 `test.log`。
3. 读 [02_PARALLEL_TASKS.md](02_PARALLEL_TASKS.md)，从 W1 / W3 / W6 / W8 里挑一个。
4. 在动手前，把"我准备改哪些文件、验收命令是什么"发给项目负责人确认（他负责合并）。
5. 完成后按 [05_COLLAB_RETURN_FLOW.md](05_COLLAB_RETURN_FLOW.md) 回传。

## 阅读顺序

1. 本文件
2. [01_PROJECT_AND_TWO_LINES.md](01_PROJECT_AND_TWO_LINES.md)：产品目标、两条线、现状、待决策项
3. [02_PARALLEL_TASKS.md](02_PARALLEL_TASKS.md)：任务包
4. [03_ARCHITECTURE_CONTRACTS.md](03_ARCHITECTURE_CONTRACTS.md)：架构与接口契约
5. [04_BUILD_TEST_NO_BOARD.md](04_BUILD_TEST_NO_BOARD.md)：构建、测试、无板边界
6. [05_COLLAB_RETURN_FLOW.md](05_COLLAB_RETURN_FLOW.md)：分支、patch、NOTES、验收
7. [06_RISKS_FORBIDDEN_QUESTIONS.md](06_RISKS_FORBIDDEN_QUESTIONS.md)：风险、禁区、待用户决策的问题
8. [07_MESSAGE_TO_COLLEAGUE.md](07_MESSAGE_TO_COLLEAGUE.md)：给人看的封面信（可最后看）

## 五条关键事实

1. 这是一个**诚实优先**的原型仓库：所有未验证的能力都在文档里明说未验证。请保持这个风格。
2. 板端目前只有"A 线命中→播录音"真通；兜底、B 线、真实云都未通。
3. 主机的三条路由是完整的、可测试的参考实现，是当前最有价值的协作面。
4. 所有阈值、金额、次数都是可替换的原型参数，不是产品结论。
5. 用户的原始设计在 `inputs/`，与代码冲突时以用户设计为准，但**不要擅自实现未批准的产品规则**。

## 你需要交什么

每个任务包一份，最小集：

- 基于 `base_commit` 的 patch 或 git bundle；
- `NOTES.md`（模板见 05）；
- `test.log`（完整命令 + 尾部输出）；
- `git diff --stat`。

## 联系方式与节奏

- 通过项目负责人转交（他负责合并、烧板、真机验收）。
- 建议节奏：周一选任务 → 周三中期同步（可选）→ 周五交第一版；不要憋大招。
- 任何涉及硬件、真实云、密钥、用户内容版权的问题，先问，不要先做。
