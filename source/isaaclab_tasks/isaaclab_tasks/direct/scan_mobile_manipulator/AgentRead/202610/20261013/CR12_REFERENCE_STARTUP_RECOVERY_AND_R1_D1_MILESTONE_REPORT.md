# CR12 Reference Startup Recovery and R1/D1 Milestone

状态：**MILESTONE_STOP — 本轮 6/6 Apps 已收口，App 总额度耗尽；启动得到局部恢复，物理初始化仍阻断；R1 未合格、D1 NOT_RUN。结果待 GPT／用户审阅。**

日期：2026-10-13，Asia/Shanghai。唯一主报告；过程修复集中保存在同一 `repair_journal.jsonl`。下文没有将 CPU 正例、构造成功、正常 setter 返回或无强杀改写为参考响应通过。

## A. 当前首先回答的四个问题

| 问题 | 本轮最终事实 |
|---|---|
| 启动／物理初始化阻断恢复了吗？ | **局部启动恢复，物理初始化尚未恢复。** 04/05/06 通过延迟原 Viewport 创建恢复 GUI；正式05和诊断06取得两次资源 ready，但首次 PLAY 仍在原 tensor_start 前 GPU700。唯一根因未确定。 |
| 正式 R1 完整目标响应成立吗？ | **未成立。** 正式 02/05 均 create=1、tensor_start/view/target/actual-read=0；三目标与两 hold 未执行。 |
| D1 执行及可比性如何？ | **NOT_RUN。** 尚无合格 R1，不能据 DIAG 或初始化局部恢复授予 D1 资格。不存在 NumPy/Torch 有效差异结论。 |
| 当前真正阻断是什么？ | 现有恢复配置下，完整源场景首次物理启动仍出现 GPU700。`previous CUDA errors` 不是完整根因。最后06在恢复加载链上真正到达同步 CUDA 首次 PLAY，但仍只取得同一GPU700，没有更早根因。结束原因是6-App额度耗尽，未建立合法目标响应实验下的机制失败。 |

最终已收口预算 **6/6 Apps、累计所属进程树 133.530/3600 秒**；App余额0。没有第7次App、没有D1。未发生强杀；01/03构造异常退出，02/04/05/06自然退出，分类分别保留。科学 `VALID_CASE_FAILURE` 未成立，停止依据为统一App预算耗尽。

## B. 本轮授权、实验合同和状态边界

用户已将启动、初始化、路径／类型、回调、记录与关闭的普通工程恢复纳入本轮完整里程碑，明确替代上一轮“任何 native 错误结束整轮／下一轮只能只读”的规则。旧报告仍保留当时停止结论。本轮每个故障 App 仍立即 **ATTEMPT_STOP**，随后由证据决定 **RECOVERY_PENDING**、**VALID_CASE_FAILURE** 或 **MILESTONE_STOP**；不能仅按错误来自 PhysX 判里程碑终止。

此前 [Poisson runtime 报告](../20261012/CR12_CARRIER_POISSON_REFERENCE_AND_FRONTEND_RUNTIME_REPORT.md) 与 [源参考及差分方案](../20261012/CR12_CARRIER_REFERENCE_EXAMPLE_AND_DIFFERENTIAL_PROBE_PLAN.md) 保留。Phase B CLOSED、固定 CR12 执行及共同 authority、L1/L2、L3 真实事务及原 PARTIAL/exit1、空间包络／初始化静止保持、pose-only FAIL、GPU target 未实现、USD/GC 未响应等历史结论均不重开，不恢复已删除 checkpoint。

正式 R1 保留安装来源 `DeformableBodyPoissonDemo` 完整场景：两 Cube、beam、原本地资产、attachments、碰撞过滤、质量／材料、地面／光照；厘米制 `metersPerUnit=0.01`、Z-up、原异步 60Hz。保留原 `AsyncDemoBase` legacy callback、首次原 `on_tensor_start`，NumPy 独立 SimulationView 预期 ordinal−1。没有 Lab SimulationContext/reset、影子世界或手写替代目标数学。

| callback | 不变的正式协议 |
|---|---|
| c1 | 原 tensor_start；native 初态/view 准入；setter 前保存输入；原方法提交 T1 |
| c2 | 下一次同 legacy callback 写前保存／验证 T1 actual；成立才提交 T2 |
| c3 | 同边界验证 T2；成立才提交 T3 |
| c4 | 验证 T3；停止调用原目标生成 |
| c5/c6 | 两个新的停发 interval；c6 封存后请求停止 |

原前三份 float32 X 输入核对值为 `115.02741241455078`、`115.10964965820312`、`115.24665832519531`，Y=0、Z=150、单位旋转；这些值**不能填入 actual**。位置门 `1e-6 m`（`1e-4` stage cm）、旋转门 `1e-6 rad`、native `h=0.01666666753590107 s`、时间残差门 `1e-12 s` 不变。requested/submitted、native actual、raw twist、FD 分列；正常 None 只代表调用返回，速度相位无依据时 UNKNOWN。

公开 pre/post 仅见证相位，不替代原驱动 callback。首次失败持久化封存、关闭目标闩、通知主线程；晚到事件继续完整记录。STOP 请求、STOPPED、原 STOPPED 回零、app.close 开始／Python 返回、外部 PID 退出分别保留。严重 GPU 故障不在同 App 清错误、重建 view 或继续提交。

| 预算项 | 本轮硬上限 |
|---|---|
| 统一 Apps / 累计所属树 | 6 / 3600 秒；DIAG、失败构造与 fresh 重测共同计费 |
| 单 App constructor / 所属树 / close | 180 / 600 / 60 秒；close 包含于 600 秒 |
| 正式停止态 Stage / PLAY 后 outer update | 120 且 120 秒 / 60 且 30 秒 |
| 正式 physics | initialization≤4、measurement≤5、drain≤4、total≤13；不把 outer update 当 physics |
| 正式调用 | target≤3、协议 callback≤6、PLAY=1、Lab reset=0 |
| 本轮 DIAG 03/04/06 | 预冻结 first_play 终点、最多一次 PLAY、target=0、physics cap=5（低于授权16）；不延长正式观察等待 |

D1 只能在正式 R1 全部响应、hold、相位、原始证据、预算及自然收口成立后，以 fresh App/Stage 从 B0/time0 开始；仅改变 NumPy→Torch CPU frontend/buffer/descriptor/对应读回表示。共同启动修复须匹配；DIAG 的同步 CUDA 环境不能自动作为正式条件继承。

## C. 最小修复与依据

正式实现继续位于正常源码目录：[入口](../../../../../../../../scripts/environments/run_cr12_carrier_poisson_reference.py)、[监督器](../../../../../../../../scripts/environments/supervise_cr12_carrier_poisson_reference.py)。复用 [_cr12_carrier_reference_runtime.py](../../../../../../../../scripts/environments/_cr12_carrier_reference_runtime.py) 及其已完成的排他分段计数修复、晚到 callback 闩和 raw-first 机制；当前 core 字节并非旧 Poisson App 的旧冻结字节。没有安装包修改或第三套完整 probe。

1. **保持源加载顺序，增加停止态 readiness。** 源 P 构造已启用 tensors/Fabric；Manager 的 close Stage→构造/on_startup→空 Stage→60Hz/create→首次 update 套源 settings 与原薄包装一致，未证明必需扩展缺失。安装 `PhysxDeformableBodyAPI.py:535-548` 给出先 update 再等 tetmesh/softbody cooking tasks 清零的依据；`PhysxCookingInterface.py:38-44` 清零后再 update。入口在原停止态总额内观测 cooking、USD loading、streaming，要求两次连续 ready，没有显式 cook／physics warmup。02 已到 ready 但仍 GPU700，证明该改动不足以独立恢复物理初始化。
2. **更早且直接的错误见证。** 在扩展 enable 前装 logger，保存加载阶段；使用安装 `_physx.pyi` 的 error stream。仅 error stream 到达时也封存／关闩，后续初始化及 PLAY 检查停止请求。未修改 `maxNumberOfPhysXErrors`：它是停止阈值，不是单纯日志抑制；也没有猜测性切换 `useActiveCudaContext`。
3. **修复实际 Carb Item payload 转换。** 02 中 `dict(event.payload)` 对仅支持字符串键的 Item 触发 TypeError。按当前安装契约读取可选 `errorString`，UNKNOWN 保持明确；缺少可选 payload 不阻断首错封存。CPU entry03 有一个测试断言将 None 错期待为字符串 `None`，修正期望后 entry04 通过；旧 FAIL 保留。05/06 均已真实记录 72 条 `physx_error_event`，`payload_type=Item`，该修复已走真实路径。
4. **DIAG 子进程局部同步 CUDA。** 03/04/06 只向所属 child 注入 `CUDA_LAUNCH_BLOCKING=1`，用于更早定位错误；零目标、首次 PLAY 有界终点。03 构造失败、04 资源 ready 前停止，都未到诊断终点。05 返回正式 R1 并移除该变量；06在恢复加载链上完成该诊断，仍取得同一GPU700。该设置用于调试异步kernel错误，不能用来保证生产可靠性；本轮未写系统环境，也不能用DIAG宣称R1通过。[NVIDIA CUDA 12.1.1 Programming Guide](https://docs.nvidia.com/cuda/archive/12.1.1/cuda-c-programming-guide/index.html#concurrent-execution-between-host-and-device)
5. **延迟原 Viewport 创建。** 01/03 在原 `ViewportWindow.__init__` 内发生 D3D12 swapchain 120×0/access violation。安装 viewport 扩展提供 `startup.disableWindowOnLoad`，菜单仍注册原 `Workspace.show_window` callback。04 起仅进程私有 CLI 延迟自动创建；主窗口实际 1440×900 准入后，调用原 callback，在原 Stage 总额内等待四次 stopped update，读取原 viewport/window。未替换 D3D12、GUI、GPU0 或原 viewport。因 source menu 默认 docking anchor 在未自动 show 时为空，默认 `singleTabGroup=false` 下原有限查找结束后窗口浮动；04/05/06 均实测 `docked=false`，不能写成布局完全未变。该 UI／渲染时序变化必须作为共同条件冻结。
6. **graphics 错误闩。** 当前恢复模式识别 graphics 相关错误源；若回到 Python，立即阻止下一次 viewport update，保持首错。原生 access violation 不能依靠 Python 闩保证捕获；外部 owned registry 仍为退出 authority。entry07 为针对性 CPU 证据。
7. **在相同停止态预算内给异步资源工作留墙钟时间。** 04 在 2.531 秒内耗尽 120 outer updates，cooking=0，但 8 个 MDL loads/streaming busy 未结束。新增 readiness polls 之间 250ms 停止态 pacing，睡前／后检查停止闩、状态与截止时间，既不扩大次数／墙钟上限，也不推进 physics。entry08 通过。05 在 outer18/19 取得两次 ready，再进入正式原 PLAY，但仍 GPU700。

上述改动是有源码／当前日志依据的工程恢复与有限诊断；唯一根因仍未知。不得写成驱动已坏、beam 已坏、必须删 beam、必须升级环境或 target setter 已失败。

## D. 每次真实运行及关闭

| App / role | 目的与差异 | 实际结果 | constructor / tree / close 秒 | target / Conda / S 退出码 |
|---|---|---|---|---|
| 01 / R1 | readiness、早期错误见证及新统一监督账本 | constructor D3D12 swapchain120×0/access violation；正式实验未开始 | UNKNOWN / 18.062 / UNKNOWN | 3221225477 / 4294967295 / 1 |
| 02 / R1 | 唯一一次相同条件 fresh retry；代码／执行条件未变 | readiness ready；first PLAY、tensor_start 前 GPU700；附带次生 payload TypeError | 23.797 / 29.860 / 3.266 | 0 / 0 / 1 |
| 03 / DIAG | payload 修复；child CUDA launch blocking；零目标 first_play 诊断 | constructor 再次120×0/access violation；诊断终点未到 | UNKNOWN / 6.578 / UNKNOWN | 3221225477 / 4294967295 / 1 |
| 04 / DIAG | 原 Viewport 延迟创建；保留同步 CUDA 诊断 | GUI恢复；120 stopped updates/2.531s用尽，MDL8/streaming busy；未PLAY | 9.328 / 26.828 / 13.281 | 0 / 0 / 1 |
| 05 / R1 | 相同窗口恢复＋250ms stopped pacing；移除 DIAG 同步变量 | outer18/19 ready；first PLAY仍GPU700前view/target=0；Item事件记录修复真实运行 | 9.922 / 27.296 / 4.312 | 0 / 0 / 1 |
| 06 / DIAG | 沿05已恢复窗口／ready链，child CUDA launch blocking=1，cap5，零目标首次PLAY诊断 | outer16/17 ready；原tensor_start前同一GPU700，未发现更早根因；6App耗尽 | 9.656 / 24.906 / 5.453 | 0 / 0 / 1 |

01/03 constructor 没有返回 `app_ready`，closing 没有进入；时间 UNKNOWN 不能改写为0。它们各 11 个所属进程全部退出、无强杀，但 access violation 是 **abnormal exit**，`process_exit_pass=false`，不称自然成功。02/04/05/06 分别 41/40/41/42 个所属进程自然退出，无强杀、无残留，外部 exit pass=true；S=1 保留业务／参考未合格事实。

02/05/06 已观察 timeline.stop 请求与返回、STOPPED 和原 cleanup；04 未 PLAY，STOPPED 不要求伪造为 true，原 `on_shutdown` 返回。02/04/05/06 均保存 `app_close_begin`，默认 fast shutdown 未观察到 Python `app.close()` 返回，`post_close_clock_evidence=UNKNOWN`。该单一尾部标记不反推已有原始证据失效，也不把 native 清理后状态伪填成独立读回。`work_done`、`PROBE_FINISHED_PENDING_CLOSEOUT` 和 target exit0只表示入口看到stop_request后正常走到收口；05/06的 `runtime.first_failure` 仍为GPU700、entry classification仍为 `REFERENCE_CONFIGURATION_NOT_ESTABLISHED`、outer qualified=false/S=1。原字段不回写成通过。

### 真实数值与首错顺序

| 事实 | 01 / 03 | 02 | 04 | 05 / 06 |
|---|---|---|---|---|
| 原 create / tensor_start / view | runtime未建：观测UNKNOWN；协议NOT_RUN | 1 / 0 / 0 | 1 / 0 / 0 | 1 / 0 / 0 |
| target / actual-read | 观测UNKNOWN；不得用构造前默认0充数 | 0 / 0 | 0 / 0 | 0 / 0 |
| 首错公开clock | UNKNOWN | pre1/post0/pending1 | pre0/post0/pending0；停止态预算失败 | pre1/post0/pending1 |
| 最终公开 started/completed/pending | UNKNOWN | 1 / 1 / 0 | 0 / 0 / 0 | 1 / 1 / 0 |
| 排他 init/measurement/drain | UNKNOWN | 0 / 0 / 1 | 0 / 0 / 0 | 0 / 0 / 1 |
| 三响应 / 两hold / native twist / FD | NOT_RUN | NOT_RUN | NOT_RUN | NOT_RUN |

02：`probe_trace` 序号4 pre、5 GPU首错、6 seal、10 post、11晚到 legacy 挡闩、20原 STOPPED cleanup。公开 post 只证明事件回调，不证明 GPU 求解成功。首错层在 native_logger；之后 Item TypeError 位于 console10161-10166，晚于 GPU700 console10153 和持久化 seal，不能将其反写为 GPU 根因。

04：Viewport visible=true、1440×900、render resolution1280×720、updates_enabled=true、current context空字符串、docked=false。最后 readiness 样本 outer120/cooking0/loading总量8/streaming_busy=true，elapsed2.531s；native_errors=0。Stage cap到达使准备阶段停止，不是合法目标响应实验失败。`probe_result.first_failure` 为 close helper 的“Entry closing without a completed probe”；具体根由以 `result.failures[0]` 的 readiness budget exception 和 `entry_trace` 为准，不能只读通用封存消息。

05：实际native_errors=75，直接Item错误事件72条，console没有TypeError；相同窗口读回通过，readiness outer18/19 的 elapsed分别10.844/11.157s、cooking0、loading[2]=0、streaming=false。首次 GPU700 在 `console.log:10230`，construction_phase=first_play。首次 Item事件在 journal序号12，已保存 `type=3` 和 error_string；没有以事件值覆盖更早 native_logger 的首错。view/actual均未建立，故姿态、raw速度及观察相位资格仍 UNKNOWN/NOT_RUN。

06：role明确为DIAG，内部沿用case_id=R1用于原NumPy适配，不能据这个内部字段称正式R1。原场景/窗口与250ms停止态pacing保留，child-only CUDA_LAUNCH_BLOCKING=1、目标0、physics cap5。readiness outer16/17分别7.672/7.969s达到两次ready；首次可见GPU700仍为console10230，native_logger first_play、pre1/post0/pending1。封存后记录post1、原STOPPED及cleanup，最终init0/measurement0/drain1；公开post不是成功GPU求解。该额外诊断没有提供更早根因，75条native error及72条直接error-event为故障/清理记录，不是75次物理启动或目标重试。D1仍NOT_RUN。

## E. 针对性 CPU 检查及实际范围

仅检查本轮真实修改及直接受影响路径，没有重跑旧33/86、35/99、10/47或其他历史资格。以下为独立运行批次，包含重复增量方法，**不累加成独立方法总数或阶段进展**。

| 记录 | 方法 / 子例 | 结果 | 覆盖或说明 |
|---|---:|---|---|
| entry01 | 9 / 30 | PASS | 新角色／预算，readiness，停止闩，DIAG不写目标与原协议隔离 |
| entry02 | 1 / 14 | PASS | 冻结条件与诊断边界增量 |
| entry03 | 2 / 30 | **FAIL保留** | Item缺失值用例期望把None字符串化；实际契约UNKNOWN，测试断言需修正 |
| entry04 | 1 / 9 | PASS | 修正期望；字符串键Item及可选payload不破坏封存 |
| entry05 | 1 / 22 | PASS | 同步诊断环境／正式条件的冻结边界增量 |
| entry06 | 4 / 47 | PASS | 原Workspace恢复路径、4个计费update、异常／坏读回／执行条件 |
| entry07 | 2 / 10 | PASS | graphics错误保存首错、停止下一viewport update |
| entry08 | 4 / 15 | PASS | pacing、停止态计费、异步busy与睡眠边界 |
| supervisor01 | 10 / 32 | PASS | 统一6App账本、恢复资格／有效失败、D1证据门与共同条件 |
| supervisor02 | 1 / 13 | PASS | CUDA_LAUNCH_BLOCKING仅DIAG child，正式路径隔离 |
| supervisor03 | 3 / 11 | PASS | 延迟viewport token，直接只读source additions及D1严格性；审计metadata不构成新重试条件 |

入口 CPU 证据为实际纯函数、AST提取callback及 fake CPU ports，没有 App、native setter、physics 或 CUDA。entry04 的软件修复后来由05 Item事件记录提供限定范围的真实证据；viewport04/05/06、readiness02/05/06提供实际加载证据。它们没有提供目标响应证据。core排他计数修复由02/05实际 `init0/measure0/drain1` 体现，未重跑其旧完整CPU集。

## F. 环境、命令和输入版本

工作目录 `E:\Project\IsaacLab_HARL`；已核对解释器 `C:\isaacenvs\isaac45_harl\python.exe`；Conda `D:\miniconda3\Scripts\conda.exe`。HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，branch main，原空 index 保持。GUI/D3D12/GPU0、`--device cpu --enable_cameras --info --mobile-startup-diagnostics`；这里 cpu 是 tensor frontend 入口，不是切 CPU dynamics。

每次 child 的实际完整 argv、环境、private config、来源SHA及退出码在相应 command/preflight/supervisor 文件保存。入口补入 `--/app/vulkan=false`；04起私有kit token再加 `--/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true`。03/04/06 child 独有 `CUDA_LAUNCH_BLOCKING=1`，05正式R1移除。

以下为主执行者已核对工具历史的本轮01-06实际监督调用，按等价路径斜杠／引号格式展示。账本已占用，列示不授权重跑；实际child完整argv同时保存在各 `command.json`，不可绕过监督直接启动。

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_carrier_poisson_reference.py --recovery-milestone --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_carrier_poisson_reference.py --recovery-milestone --attempt 2
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_carrier_poisson_reference.py --recovery-milestone --attempt 3
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_carrier_poisson_reference.py --recovery-milestone --attempt 4
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_carrier_poisson_reference.py --recovery-milestone --attempt 5
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_carrier_poisson_reference.py --recovery-milestone --attempt 6
```

以下六条为各 `supervisor_result.windows_command_line` 的实际child命令；它们当时由owned-process监督器串行创建。这里仅保留历史执行内容，不得直接运行绕过账本：

```powershell
# attempt_01 / R1
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/run_cr12_carrier_poisson_reference.py --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261013_cr12_reference_recovery\attempt_01 --preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261013_cr12_reference_recovery\attempt_01\preflight.json --case-id R1 --device cpu --enable_cameras --info --mobile-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261013_cr12_reference_recovery/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false" --recovery-milestone --run-role R1
# attempt_02 / R1
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/run_cr12_carrier_poisson_reference.py --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261013_cr12_reference_recovery\attempt_02 --preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261013_cr12_reference_recovery\attempt_02\preflight.json --case-id R1 --device cpu --enable_cameras --info --mobile-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261013_cr12_reference_recovery/attempt_02/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false" --recovery-milestone --run-role R1
# attempt_03 / DIAG
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/run_cr12_carrier_poisson_reference.py --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261013_cr12_reference_recovery\attempt_03 --preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261013_cr12_reference_recovery\attempt_03\preflight.json --case-id R1 --device cpu --enable_cameras --info --mobile-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261013_cr12_reference_recovery/attempt_03/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false" --recovery-milestone --run-role DIAG
# attempt_04 / DIAG
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/run_cr12_carrier_poisson_reference.py --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261013_cr12_reference_recovery\attempt_04 --preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261013_cr12_reference_recovery\attempt_04\preflight.json --case-id R1 --device cpu --enable_cameras --info --mobile-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261013_cr12_reference_recovery/attempt_04/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false --/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true" --recovery-milestone --run-role DIAG
# attempt_05 / R1
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/run_cr12_carrier_poisson_reference.py --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261013_cr12_reference_recovery\attempt_05 --preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261013_cr12_reference_recovery\attempt_05\preflight.json --case-id R1 --device cpu --enable_cameras --info --mobile-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261013_cr12_reference_recovery/attempt_05/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false --/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true" --recovery-milestone --run-role R1
# attempt_06 / DIAG
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/run_cr12_carrier_poisson_reference.py --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261013_cr12_reference_recovery\attempt_06 --preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261013_cr12_reference_recovery\attempt_06\preflight.json --case-id R1 --device cpu --enable_cameras --info --mobile-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261013_cr12_reference_recovery/attempt_06/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false --/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true" --recovery-milestone --run-role DIAG
```

入口CPU完整调用由JSON `command` 字段取证。为了减少无关重复，下面定义同一实际前缀后列出原runner参数；组合后与记录的 argv 等价，路径完整，标签保留失败历史。

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
$RecoveryConda = 'D:/miniconda3/Scripts/conda.exe'
$RecoveryEnv = 'C:/isaacenvs/isaac45_harl'
$RecoveryCpu = 'logs/scan_assignment/20261013_cr12_reference_recovery/repro/run_recovery_entry_cpu.py'
& $RecoveryConda run --no-capture-output -p $RecoveryEnv python -X utf8 -B $RecoveryCpu 01
& $RecoveryConda run --no-capture-output -p $RecoveryEnv python -X utf8 -B $RecoveryCpu 02 test_frozen_conditions_and_diagnostic_limits_cannot_drift
& $RecoveryConda run --no-capture-output -p $RecoveryEnv python -X utf8 -B $RecoveryCpu 03 test_carb_error_item_string_key_and_callback_seal_survive_optional_payload test_frozen_conditions_and_diagnostic_limits_cannot_drift
& $RecoveryConda run --no-capture-output -p $RecoveryEnv python -X utf8 -B $RecoveryCpu 04 test_carb_error_item_string_key_and_callback_seal_survive_optional_payload
& $RecoveryConda run --no-capture-output -p $RecoveryEnv python -X utf8 -B $RecoveryCpu 05 test_frozen_conditions_and_diagnostic_limits_cannot_drift
& $RecoveryConda run --no-capture-output -p $RecoveryEnv python -X utf8 -B $RecoveryCpu 06 test_deferred_viewport_uses_installed_show_route_and_four_existing_stage_updates test_deferred_viewport_bounds_and_latch_stop_before_more_native_work test_deferred_viewport_rejects_wrong_settings_and_bad_readback test_frozen_conditions_and_diagnostic_limits_cannot_drift
& $RecoveryConda run --no-capture-output -p $RecoveryEnv python -X utf8 -B $RecoveryCpu 07 test_graphics_error_latches_only_milestone_error_sources_and_preserves_first test_graphics_error_returning_to_python_prevents_next_viewport_update
& $RecoveryConda run --no-capture-output -p $RecoveryEnv python -X utf8 -B $RecoveryCpu 08 test_stopped_poll_rechecks_zero_after_back_to_back_work test_readiness_bounds_state_and_native_failure_prohibit_more_updates test_readiness_rejects_malformed_native_observation test_stopped_pacing_services_background_load_and_checks_sleep_boundaries
```

supervisor CPU01-03 JSON保存方法名称／数量、源码SHA、耗时与无App标记，未保存完整历史 shell命令；不补造。测试实现为 [恢复入口测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_reference_recovery_entry.py) 与 [恢复监督测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_reference_recovery_supervisor.py)。一次性 prepare/CPU runner 留在本轮 `repro/`，正式实现不依赖日期目录脚本完成核心运行。

每 attempt `preflight.direct_input_sha256` 与 `installed_source_sha256` 冻结当时真实版本；必要源码快照位于本轮 `repro/runtime_sources/`。05/06运行入口SHA均为 `d5adec84a935fcdfc6eaaeb341b413ba90a3fb6a4fa02808bc74cc789375fa86`，与CPU entry08记录的源码SHA完全一致；两次共同加载／窗口条件相同，06另外标为同步CUDA DIAG，不能充当D1对照。后续修复不覆盖旧 preflight、result、退出码或快照。最终entry/core/supervisor SHA前缀分别 `d5adec84a935` / `b0437b91845b` / `f9d9ad080f6f`。本轮新增CPU测试持续增量扩展，早期01-04各测试版本没有保留独立完整字节快照，保留的是当时SHA、同次冻结检查、测试结果与方法清单；不能据当前测试文件声称可逐字恢复旧版全部测试。实际执行核心源码快照已独立验证，旧阶段原测试仍在保护清单内且字节保持。开始于10月12日的只读基线由 `continuation.json` 关联；10月13日为实际恢复／runtime证据目录，没有把早期只读准备当额外免费App。

## G. 保护检查、未知项与结束条件

`protection_check_01.json` 于15:41:03+08:00核对复用的直接保护清单：21组339条目全部匹配，去重实际283个文件；原core及原测试4/4一致；其中旧raw/preflight/退出／ledger／report相关135条目全部一致。不是重新生成全仓／全安装清单。真实 user.config 的 SHA、114100 bytes、mtime保持；HEAD、branch、空index及导航改前SHA一致。允许的入口／监督源码变更单列，不伪称全部源码未变。该检查是15:41时快照。导航随后仅局部更新，`navigation_check.json` 证明TASK_PROGRESS有2处、REPORT_INDEX有3处替换，替换区外字节完全保持，旧规则历史保留。最终 `final_reconciliation.json` 独立核对6组reserved/process_created/completed账目、preflight与supervisor摘要、运行源码快照及直接保护清单，mismatches=[]、all_direct_integrity_checks_passed=true。186个PID＋creation-time所属身份记录全部退出、无强杀、无残留；旧保护21组339条目及原core/tests4条仍匹配，真实配置/Git不变。此PASS仅为证据完整性／保护检查，不是runtime或审阅PASS。

没有修改 installed、USD/beam/资产、依赖／驱动、注册表／TDR、全局缓存、真实user.config；没有切Vulkan/headless/CPU dynamics、改变solver／频率／容差、删除beam或接回CR12。没有Git写操作。`logs/` 受现有忽略规则影响，相关 JSON／日志仅本机证据，不保证新 checkout 包含；未改变忽略规则或自动提交证据，外部审阅需显式转交必要文件。

本轮按结束条件D停止：6-App额度耗尽，累计时间尚未到3600秒但不产生额外App余额。没有证据证明必须更换驱动／物理模型；也没有合法目标响应阶段的机制失败供重复筛选。建议的下一步只有一个具体取舍：是否为沿同一完整Poisson场景的native初始化错误定位工具采集分配新的有界预算。新任务应先核对工具可用性与采集对时序的影响，再冻结采集终点；这不是追加相同普通App重试，也不预设升级或删除beam可以解决问题。

现有实现与局部运行证据可供审阅；本轮没有宣称Poisson参考响应成立，更没有宣称CR12底盘移动、扫描、任务分配或学习链获得新资格。

## 辅助证据对应表

相对链接均指向本机实际文件；`L` 为仓库根 `logs/scan_assignment/20261013_cr12_reference_recovery/`。

| 结论／检查项 | 文件位置 | 字段／定位 | 用途与限制 |
|---|---|---|---|
| 源加载／cooking依据 | [source_audit.json](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/source_audit.json) | installed_sources、hypothesis | 直接安装源码SHA及行号；不是runtime通过 |
| Viewport原生恢复依据 | [viewport审计](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/viewport_startup_source_audit.json) | 原callback、默认dock、SimulationApp行为 | 保留floating／时序副作用 |
| 单一修复记录 | [repair_journal.jsonl](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/repair_journal.jsonl) | RECOVERY_01至MILESTONE_CLOSE | 症状、证据、差异及支持／否定条件 |
| 统一收费账本 | [app_ledger.jsonl](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/app_ledger.jsonl) | reserved/process_created/completed | DIAG/R1/D1共同计费，旧账本不借用 |
| 01 constructor异常 | [监督](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_01/supervisor_result.json)、[console](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_01/console.log)、[命令](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_01/command.json) | console3902-3911；owned退出 | 异常退出无强杀，不是正常0physics资格 |
| 02 firstPLAY GPU700 | [result](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_02/result.json)、[封存](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_02/probe_result.json)、[journal](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_02/probe_trace.jsonl)、[监督](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_02/supervisor_result.json)、[console](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_02/console.log) | readiness/first_failure；console10153及10161 | 首错与次生payload错误分离，事件post不证明求解 |
| 03诊断未到终点 | [监督](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_03/supervisor_result.json)、[console](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_03/console.log)、[命令](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_03/command.json) | role/environment、3903-3911 | DIAG构造失败不授予R1资格 |
| 04窗口恢复／资源门未到 | [result](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_04/result.json)、[entry trace](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_04/entry_trace.jsonl)、[监督](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_04/supervisor_result.json) | viewport_restoration；outer120 elapsed2.531 | 局部GUI恢复、0physics、未PLAY |
| 05正式ready后GPU700 | [result](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_05/result.json)、[probe trace](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_05/probe_trace.jsonl)、[监督](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_05/supervisor_result.json)、[console](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_05/console.log) | ready18/19、physx_error_event、console10230 | Item修复真实运行；R1响应仍未建立 |
| 06最终同步诊断 | [result](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_06/result.json)、[probe trace](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_06/probe_trace.jsonl)、[监督](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_06/supervisor_result.json)、[console](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/attempt_06/console.log) | ready16/17、first_play、MILESTONE_STOP、valid_experiment=false | 6App耗尽，根因与R1响应未建立 |
| 保留CPU失败与修正 | [entry03 FAIL](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/cpu_recovery_entry_03.json)、[entry04](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/cpu_recovery_entry_04.json)、[entry06](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/cpu_recovery_entry_06.json)、[entry07](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/cpu_recovery_entry_07.json)、[entry08](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/cpu_recovery_entry_08.json) | methods/subtests/command/sourceSHA | 针对性软件检查，不是native响应 |
| 监督恢复／资格CPU | [supervisor01](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/cpu_recovery_supervisor_01.json)、[02](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/cpu_recovery_supervisor_02.json)、[03](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/cpu_recovery_supervisor_03.json) | tests/subtests、app_created=false | 6App、DIAG隔离、D1条件及metadata约束 |
| 历史保护及日期衔接 | [protection01](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/protection_check_01.json)、[continuation](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/continuation.json) | 339条目／135旧raw、config、Git、时间 | 既有证据和字节保留；最终复核见同轮reconciliation |
| 导航局部差异 | [navigation_check.json](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/navigation_check.json) | 2/3 replacement_spans，outside_spans_byte_exact=true | 未重写历史导航，当前规则与历史规则分离 |
| 最终独立复核 | [final_reconciliation.json](../../../../../../../../logs/scan_assignment/20261013_cr12_reference_recovery/repro/final_reconciliation.json) | 6组账目、186身份全退、mismatches=[]、qualified_R1=[] | 完整性检查通过；不改变R1未合格、D1未运行结论 |
