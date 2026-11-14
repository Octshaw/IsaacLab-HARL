# 移动共享 CR12 nearest GUI 启动准备

2026-11-11。**输入已准备，App 未启动；下面运行命令由用户执行。** 本地为 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，保留开始时已有的两导航及 11 月 10/11 日文档改动，暂存区为空，无 Git 写操作。

仓库根 `E:\Project\IsaacLab_HARL`；下文 `G` 指新目录 `logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui/`，`R=G/repro/`，`A=G/attempt_01/`。创建前 G 不存在，没有复用或覆盖历史成功目录。

## 已完成的准备

- 新增 `R/prepare_gui.py`：薄入口只导入、复用 11 月 5 日的 `build_preflight.py:build`，将准备目录和本轮用户授权摘录绑定到新 G。历史生成器及历史输入不修改。
- `R/cpu_support.py`、`R/run_cpu.py` 是原准备工具的逐字节副本，其相对目录自然指向新 R。保留现有 CPU import barrier。
- 真实执行四项短 CPU 检查：helper grace 服务/摘要绑定、CORE snapshot 时钟顺序、M31 同源计算及首错、M32 numeric-first。**4 方法 / 15 子例 PASS**，方法执行约 0.437 秒，无 App/native/physics/CUDA 操作。45 个合同注册文件做当前字节与 AST 绑定；注册不等于逐一运行对应测试。未重跑全部历史资格或 M33 套件。
- 从当前 profile 工厂生成新 `R/preflight_input_gui01.json`，绑定 184 个直接输入。旧输入只提供逐项核对仍相同的 installed/asset/helper 身份及原 closeout policy；没有修改旧 CPU 结果的哈希冒充新 PASS，没有使用历史成功结果填本次物理结果。
- 正式监督器 `--prepare` 实际返回 `prepared=true, attempt=1, process_created=false`，生成 `A/preflight.json` 和 `A/private_config/user.config.json`。私有配置仅按既有逻辑调整窗口宽、高、maximized 三字段，源配置保持不变。之后 `check_frozen(1)` 与纯命令构造再次通过，尚未 reservation 或消耗 App 槽。
- profile、protocol、observation/motion/scene/geometry/backend 合同、limits、startup recovery、execution conditions、closeout policy/manifest 与历史正式输入对应 JSON 均相同。保持 nearest、E1/M2/N4、r0:{t0,t1}、r1:{t0,t2,t3}，正式配置仍为 `scripts/environments/configs/cr12_shared_task_m2n4_development_v1.json`。未复制业务配置或预置任务顺序。

没有修改正式控制器、任务、物理、Camera、生命周期、resolver、watchdog 或阈值。新 G 受现有 logs 忽略规则覆盖，属于本机准备产物；未改忽略规则。

## 用户直接启动：PowerShell

准备步骤已执行成功，**不要再次执行 `--prepare`**。复制下面整段即可；运行分支按 `--run-group` / `--attempt` 自动读取已经冻结的新 `attempt_01/preflight.json`，`--preflight-input` 只属于准备分支，不能加到运行命令。

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'

# 已准备输入：logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui/attempt_01/preflight.json
# 正式子进程自动设置 HEADLESS=0、ENABLE_CAMERAS=1、LIVESTREAM=0、XR=0。
# Windows 入口自动加入 --/app/vulkan=false（D3D12），无需另加 GUI/后端参数。
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output `
  -p 'C:\isaacenvs\isaac45_harl' `
  'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B `
  'scripts/environments/supervise_cr12_shared_speed_margin.py' `
  --run-group 'logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui' `
  --closeout-contract failed_closeout_v1 `
  --wait-policy fixed_5s_active_scope_v1 `
  --normal-watchdog-s 5.0 `
  --attempt 1
```

上面仅交付，Codex 未执行。`5.0` 是沿用正式 W5 配置，不是本轮新增限时。实际子命令指向 `run_cr12_shared_speed_margin.py`，携带新 A 的 `--preflight` / `--output-dir`、`--device cpu --enable_cameras`；CPU 是 tensor frontend，原物理与渲染后端未改。没有虚构 `--gui` / `--d3d12` CLI，也不能绕开监督器直接执行子命令，因为正式动态 deadline 由监督器在真实启动时生成。

## 观看与可选录屏

- 会另开 **Isaac Sim 4.5 桌面窗口**，已有配置为左上 `(64,64)`、1440×900。原流程在初始主窗口检查后恢复 `Viewport`，早期暂时没有 Viewport 不代表始终 headless。
- 本次未新增自动全景机位。选择 Viewport 的 **Perspective** 观察相机；本机 camera manipulator 默认操作为 **Alt+左键拖动旋转，中键拖动平移，Alt+右键拖动缩放**。拉远并平移到同时覆盖 `/World/CR12_0`、`/World/CR12_1` 及周围工作区域。只移动观察相机，不编辑 `SingleViewCamera`、机器人或任务变换；无需手工按 Play/Stop。
- 可以观察底座移动、停车后机械臂定位、扫描位姿停留和下一任务运动。RGBA 采集本身不一定有肉眼可见的闪烁；新 `A/capture/` 中的 PNG 是采集产物，不是完整录像。沿用原场景，没有增加任务标牌、轨迹或状态 UI。
- 正式代码结束时执行正常资源关闭并调用 `app.close()`，**不保留最终场景供无限停留观看**。完成终态宜通过录屏回看。GUI 关闭之后监督器还会归约本次结果；等待 PowerShell 返回。历史 owned 约 60.5 分钟、后处理约 23 分钟，仅用于理解可能的等待量，本轮耗时尚未知，不构成新的超时条件。
- 本机 Xbox Game Bar `7.326.10141.0` 已安装且状态 Ok。可在 Isaac 窗口激活后按 **Win+G → 捕获 → 开始录制**；默认录像位置 `C:\Users\33506\Videos\Captures`，若系统改过位置，以 Game Bar“查看我的捕获/打开文件位置”为准。尽早开启并检查录制指示，已有最长录制时长设置可能截断长运行。本轮不启动录屏、不修改其设置，也不保证一次录制覆盖全程。录屏不接入 physics/Camera 调度，不是启动前置；它仍会占用系统资源。
- 新结果全部在 G，正常推进可结合 GUI 动作和新 capture 文件观察。结束是否正常不能只看窗口关闭：`A/m2_independent_review.json` 的 `result.verified/complete`、`A/supervisor_result.json` 的 `advance_allowed/resource_closeout_pass` 应读取本次实际结果；未生成或异常就按本次事实保留，不自动重试。

## 版本与证据边界

[11 月 5 日成功报告](../20261105/CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md)继续成立。新命令使用当前工作树，包含 helper grace 和 [M31/M33 后补](../20261105/CR12_SOURCE_CHECK_DEDUPLICATION_REPORT.md)，这些补丁只有 CPU 证据，不声称已经通过同样原生运行。

完整直接输入清单相对历史冻结有 10 个文件字节不同（包括测试、其他依赖），列表保存在 `R/gui_command_preview.json:changed_historical_direct_inputs`；先前“3 个直接相关文件”不是完整冻结闭包的差异总数。本轮全部按当前实际字节绑定，没有恢复旧源码。真实 GUI 可见性、四任务结果和录像质量仍待用户实际运行；新失败也不推翻历史成功。未读取历史大 JSONL、未做 H2/H3 或原生复验。

## 辅助证据

| 内容 | 仓库根相对位置 | 关键范围 |
|---|---|---|
| 薄准备入口与授权摘录 | `logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui/repro/prepare_gui.py`、同目录 `USER_GUI_PREPARATION_REQUEST.txt` | 复用原 builder；只授权 Codex 准备，App 由用户启动 |
| 实际四方法检查 | 同目录 `cpu_gui01.json` / `.txt` | PASS、方法 ID、15 子例、before/after source、无原生操作 |
| 新输入及冻结副本 | 同目录 `preflight_input_gui01.json`；`logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui/attempt_01/preflight.json` | 当前源码、新 G、当前合同，不是新执行结果 |
| 窗口副本与纯命令预览 | `attempt_01/source_private_config_summary.json`；`repro/gui_command_preview.json`（均相对 G） | 三个显示字段差异；GUI 环境、D3D12 最终 Kit 参数；未启动 |
| GUI 源码 | `scripts/environments/_cr12_owned_process.py:OVERRIDES`、`_windows_runtime_startup.py:prepare_windows_runtime_args`、`run_cr12_carrier_poisson_reference.py:restore_deferred_viewport`（后两项同目录） | 正式参数与原 Viewport 恢复路径 |

按本轮授权停止在“准备完成、用户自行启动”，不进入运行排错或下一研究阶段。
