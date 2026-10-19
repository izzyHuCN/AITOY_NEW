# 05 协作与回传流程（怎么把活交回来）

## 1. 角色与所有权

| 范围 | 所有者 | 同事权限 |
|---|---|---|
| firmware/**、core/**、vendor/**、demo/factory/** | 主负责人（我） | **只读**，只提建议/patch 说明 |
| hybrid/**、tools/**、tests/**（新增）、docs/COLLAB 文档 | 同事可改 | 在任务包边界内修改 |
| demo/source*.json、demo/evaluation.json | 可改（W1/W5 明确授权） | 不得改 demo/factory |
| state/**、密钥、串口、烧录、真实云 | 主负责人 | **禁止** |
| 需求/预算/体验参数（阈值、次数、金额） | 用户/主负责人 | 只能提"建议值 + 依据" |

原则：**一个任务包只动它声明的文件**。跨包修改要提前说，否则回传会被拒。

## 2. 标准工作流（每个任务包）

1. 读 00_START_HERE.md，跑通第 2 节的基线（W0）。
2. 从 02_PARALLEL_TASKS.md 选 **1 个**任务包（首轮建议 W1、W3、W6、W8 中挑一个）。
3. 在 NOTES 里写下：任务号、base_commit、预计改的文件、验收标准。
4. 基于快照里的 commit 建分支：`git switch -c w1-acceptance`（不要直接在 main 上）。
5. 实现 + 写测试；每完成一小步就跑基线，别攒到最后。
6. 全量回归：`powershell -NoProfile -File tools\Check.ps1`，退出码必须 0。
7. 生成回传物（见第 3 节），自查第 4 节清单。
8. 交给主负责人评审；有疑问先问，不要猜着改契约。

## 3. 回传物（三选一，优先 A）

### A. git 补丁（推荐）

~~~
git fetch origin            # 若你拿到的是本包内 .git，可跳过
git switch -c w1-acceptance <base_commit>
# ... 改动 ...
git add -A
git commit -m "w1: 验收台与五类评测用例"
git format-patch -1 --stdout > COLLAB/reports/w1.patch
git bundle create COLLAB/reports/w1.bundle <base_commit>..w1-acceptance
~~~

提交给主负责人：`w1.patch`（或 `w1.bundle`）+ NOTES + test.log。

### B. 变更文件清单（无法用 git 时）

zip 里只放**改过/新增**的文件，保持相对路径，并附 `MANIFEST.txt`（相对路径 + sha256）。不要放整个仓库、不要放 build/state。

### C. 仅设计/评审

只交 markdown（方案、伪代码、风险清单），不改代码。适合 W2 检索层、W4 拥堵策略这类需要先对齐思路的任务。

## 4. 自查清单（不合规会被退回）

- [ ] base_commit 与快照一致；diff 只含任务包声明的文件。
- [ ] 没有改 firmware/**、core/**、vendor/**、demo/factory/**、state/**。
- [ ] 没有引入网络请求、付费 API、新第三方依赖（除已批准的 cryptography）。
- [ ] 既有 55 项测试全绿（无 Skip）；evaluate 的 false_local_answers 仍为 0。
- [ ] 新增测试至少覆盖：正常路径 + 一个失败/边界路径。
- [ ] 没有把"模拟"写成"真实云端"、没有把"文字输入"写成"语音识别"。
- [ ] 没有提交密钥、设备号、私密路径、state/ 日志。
- [ ] NOTES 写清未验证项与风险。

## 5. NOTES 模板（直接复制）

~~~markdown
# W1 验收台与评测集

- 任务号：W1
- base_commit：<hash>
- 分支：w1-acceptance
- 改动文件：
  - tests/test_acceptance.py（新增）
  - tools/evaluate.py（统计字段）
  - demo/evaluation.json（24 → 120 例）
- 设计取舍：
  - 为什么这样分五类；为什么保留旧字段名
- 契约影响：无 / 有（说明哪个契约、为什么必须改、影响谁）
- 测试证据：
  - 命令：powershell -NoProfile -File tools\Check.ps1
  - 结果：EXIT=0；Ran 61 tests ... OK；evaluate: cases=120 ...
  - 日志：COLLAB/reports/w1-test.log
- 未验证项：
  - 未做真机；未测 >8 并发；120 例中 40 例答案待内容负责人确认
- 风险/待决：
  - 需要用户确认第 5 类"应该兜底"的判定口径
- 合并顺序建议：先 W1（不依赖其它包），再 W3
~~~

## 6. 合并顺序与冲突处理

推荐顺序（互不阻塞的可以并行开发，但合并按此顺序）：
1. W0（只读自检，无需合并）
2. W1（评测台，其它包都依赖它的统计字段）
3. W3（故障注入，依赖 W1 的 runner 约定）
4. W6（设备仿真器，独立）
5. W8（Linux/CI，最后跑一次全量）
6. W2/W4/W5/W7 按评审结论插入

冲突规则：
- 只能 rebase 到**最新 base**，不要 merge 别人的分支进来。
- 冲突出现在 `tools/evaluate.py`、`tests/helpers.py`、`demo/evaluation.json` 时，先联系主负责人，不要自行选择"留我的"。
- 禁止 force push 到共享分支；禁止改写别人的提交。
- 一个 patch 只做一件事；超过 ~400 行 diff 请拆分或先讨论。

## 7. 什么会被退回

1. 动了禁区文件，或把 build/state/密钥带进 patch。
2. 测试 Skip 仍声称通过；日志与结论不符。
3. 无证据的"优化了/更准了"；没有改前改后对照。
4. 私自改契约（reason 字符串、金额语义、签名校验、ATKB 格式）。
5. 把模拟链路说成真实云端/真实语音。
6. 引入联网、付费服务或不明依赖。
7. 只改 Python 没改 C++（或反之）导致跨语言不一致。

## 8. 节奏与沟通

- 一次一个任务包；完成后等评审再开下一个，避免大 diff 堆积。
- 卡住超过半天：在 NOTES 里写"阻塞点 + 已尝试 + 需要什么"，直接说，不要硬猜。
- 每周一次状态：完成了什么、证据、下一步、风险。
- 文档与代码冲突时：**以代码为准**，并在 NOTES 里指出文档需要改哪里（主负责人统一改文档）。
