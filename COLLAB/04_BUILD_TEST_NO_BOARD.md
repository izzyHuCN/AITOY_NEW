# 04 构建、测试与无板验证

目标：同事**没有板子**也能复现全部主机侧基线，并用日志证明改动没有破坏任何既有契约。

## 1. 环境清单

| 项目 | 要求 | 说明 |
|---|---|---|
| 操作系统 | Windows 10/11（主）或 Linux（W8 目标） | 主机测试两端等价 |
| Python | **3.11+** | pyproject.toml 要求 >=3.11 |
| C++ | MSVC（VS 2022/2026）或 g++/clang++ | C++17；MSVC 开 /W4 /WX /utf-8，其它 -Wall -Wextra -Werror |
| CMake / Ninja | 3.20+ / 1.10+ | Build-Host.ps1 在 Windows 上硬编码了路径，见第 2 节 |
| 可选：ESP-IDF | 5.5，仅构建固件用 | 不烧录、不占串口 |
| 网络 | **不需要**（禁止接真实云） | 所有 B 线走 DemoProvider 模拟 |

Python 依赖只有打包/签名用的 cryptography（>=44,<47）。跑基线测试不需要安装任何第三方包。

## 2. Windows：一条命令跑全量基线

~~~
powershell -NoProfile -ExecutionPolicy Bypass -File tools\Check.ps1
echo EXIT=%ERRORLEVEL%
~~~

期望：`EXIT=0`，输出三段——voice gate checks passed / Ran 55 tests ... OK / evaluate 统计。

首次运行前必须先构建 C++：

~~~
powershell -NoProfile -ExecutionPolicy Bypass -File tools\Build-Host.ps1
~~~

产物：
- build/host/matcher_cli.exe（C++ 匹配器，跨语言对照用）
- build/host/voice_gate_check.exe（闸门 CHECK 用例）

Build-Host.ps1 的 Windows 硬编码路径（若不是本机布局，自行用 cmake 直接构建）：
- CMake: C:\Espressif\tools\cmake\3.30.2\bin
- Ninja: C:\Espressif\tools\ninja\1.12.1
- VS: C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat

## 3. 手工分步（便于定位失败）

### 3.1 C++ 闸门用例

~~~
build\host\voice_gate_check.exe
~~~

期望以 "voice gate checks passed" 结束、exit 0。它覆盖：唤醒单拍 350 / 二拍 250、问题阈值 850、3 秒配对窗口、30 秒会话窗口、歧义拒绝（runner-up 差 <120）、非法 id/置信拒绝、configure 钳制（pair 不得高于 wake）。

### 3.2 Python 单元测试

~~~
python -m unittest discover -s tests -t . -v
~~~

期望：**Ran 55 tests ... OK**（约 6–7 秒）。包含：
- test_catalog.py / test_budget.py / test_gateway.py / test_router.py / test_packs.py / test_http.py ...
- test_cpp_parity.py：调用 matcher_cli，逐条比对 reason/answer_id/score/second_score；找不到 exe 会 SkipTest（**Skip 不算通过**，请先构建）。

### 3.3 端到端评估

~~~
python tools\evaluate.py
~~~

基线（2026-10-19，demo/evaluation.json 24 例）：

| 指标 | 基线值 |
|---|---|
| cases | 24 |
| local_answers | 12 |
| correct_local_answers | 12 |
| false_local_answers | 0 |
| fallbacks | 12 |
| typed_text_accuracy | 1.0 |
| provider_calls | 0 |
| host_matching_p50_ms | 0.0357 |
| host_matching_p95_ms | 0.0837 |

任何一项变化都要在 NOTES 里解释原因，并说明是"改进"还是"回归"。

注意：host_matching 的耗时随机器负载波动（本次复跑 p50≈0.17ms、p95≈0.49ms），**只作数量级参考**，不是契约；案例数与正确/误答计数才是硬指标。

### 3.4 三条路由手工确认（不需要板子）

~~~
python tools\demo.py 你是谁                        → route=A_LOCAL reason=local_match provider_calls=0
python tools\demo.py 今天天气怎么样                → route=A_FALLBACK reason=cloud_locally_blocked
python tools\demo.py 今天天气怎么样 --cloud-sim    → route=B_CLOUD reason=cloud_answer provider_calls=1
~~~

注意：`--cloud-sim` 只是把 DemoProvider 接到参考路由上，**没有任何真实网络请求**，返回文本固定为"这是模拟云端的短回答，尚未连接真实模型。"。

## 4. Linux 等价命令（W8 的目标状态）

~~~
cmake -S . -B build/host-linux -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/host-linux
./build/host-linux/voice_gate_check
python3 -m unittest discover -s tests -t . -v
python3 tools/evaluate.py
~~~

注意：
- Linux 产物名没有 .exe，test_cpp_parity.py 已兼容两者。
- 若 CI 里没有 Ninja，可退回 `-G "Unix Makefiles"`。
- 所有测试必须能在**无网络、无板子、无 ESP-IDF** 的机器上通过；固件构建属于可选步骤。

## 5. 固件构建（可选，默认不做）

仅当你要验证"文档里的固件行为"与源码一致时：

~~~
powershell -NoProfile -ExecutionPolicy Bypass -File tools\Build-Speech.ps1
~~~

- 需要 ESP-IDF 5.5 于 C:\AITOY\esp-idf-5.5（脚本内的 IDF_PATH），sdkconfig 在 state/sdkconfig-speech。
- 产物在 build/speech/：bootloader.bin、partition-table.bin、aitoy_hybrid_speech.bin（约 1.66MB）、srmodels.bin（约 2.2MB）。
- **禁止烧录/复位/打开串口**：没有主负责人授权，任何人不得对任何板子执行写操作（见 06）。
- 若必须改固件代码，请只提 patch + 说明，不要自己烧。

## 6. 测试证据标准（回传时按这个给）

一个改动算"做完"，必须同时给出：

1. 执行的完整命令（含工作目录）。
2. 退出码（0 才算过）。
3. 关键摘要行：如 "Ran 55 tests ... OK"、evaluate 的 JSON 统计、新增测试名列表。
4. 若是行为变化：给出**改前/改后**对照数字或日志片段（不要只说"更好了"）。
5. 明确列出未验证项（例如"未在真机验证""未测并发 8 以上"），禁止把未测说成通过。

建议把日志存成 `COLLAB/reports/<任务号>-test.log`，与 patch 一起回传。

## 7. 常见故障与处理

| 现象 | 原因 | 处理 |
|---|---|---|
| Check.ps1 报 exit 1 但各步骤都 OK | PS 5.1 把子进程 stderr 当错误/管道退出码 | 用 `cmd /c "... > log 2>&1 & echo EXIT=%ERRORLEVEL%"` 复核；以最后一行 EXIT 为准 |
| voice_gate_check.exe 不存在 | 未先构建 | 运行 Build-Host.ps1 |
| test_cpp_parity 全 Skip | matcher_cli 未构建 | 同上；Skip 不算通过 |
| cryptography 导入失败 | 未装依赖 | `python -m pip install cryptography`（仅打包/签名需要） |
| 中文输出乱码 | 控制台代码页 | 设 PYTHONIOENCODING=utf-8；或把输出重定向到文件再读 |
| cmake 找不到 VS | Build-Host.ps1 路径与本机不符 | 用 "x64 Native Tools Command Prompt" 手工 cmake |
| 想连真实云做测试 | **禁止** | 用 DemoProvider / --cloud-sim；真实 B 线未接也未验收 |

## 8. CI 草案（W8 交付形态，先别自己开 PR）

~~~yaml
name: check
on: [push, pull_request]
jobs:
  host:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: "3.11"}
      - run: sudo apt-get update && sudo apt-get install -y cmake ninja-build g++
      - run: cmake -S . -B build/host-linux -G Ninja -DCMAKE_BUILD_TYPE=Release
      - run: cmake --build build/host-linux
      - run: ./build/host-linux/voice_gate_check
      - run: python -m unittest discover -s tests -t . -v
      - run: python tools/evaluate.py
~~~

要求：CI 不构建固件、不接触密钥、不联网调用任何模型服务；日志里不得出现 state/ 下的私密文件。

## 9. 提交前检查清单

- [ ] `git status` 只有预期文件；没有把 state/、build/、artifacts/、密钥带进来。
- [ ] 基线 55 项全绿（不是 Skip）。
- [ ] evaluate 的 false_local_answers 仍为 0；若上升必须解释。
- [ ] 新增测试覆盖了你改的分支（至少一个正向 + 一个失败路径）。
- [ ] 没有改 firmware/**、core/**、vendor/**、demo/factory/**。
- [ ] COLLAB/reports 里有 test.log，NOTES 里写了未验证项。
