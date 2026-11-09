# CR12 Mobile Startup Recovery — 启动诊断与原移动候选有界验证

日期：2026-10-11（Asia/Shanghai）。状态：**本轮已执行并停止，待 GPT/用户审阅。完整移动—扫描闭环 FAIL。**

本轮唯一新增 App `attempt_02` 成功完成构造、D3D12/GUI 准入并立即进入同一原业务。在第 **11 个业务 physics tick**，joint_5 实测偏差 **0.101328310936° > 冻结 0.1°**，触发 `mobile_transport` 守卫。未发现明确的 API、单位、dtype/device 或反馈命令接线错误；原候选在真实运输约束处停止。未使用 attempt_03。

**S 启动 PASS；A 运输约束 FAIL、120-tick native 机制资格窗口未完成；B 后续导航/停车、C Scanner/fresh采集、D 完成/terminal/ACK均未完成或未运行；E 进程自然退出与所属树收口 PASS。** Target/Conda exit0 与整体成功分开：原 result=FAILED、监督 exit1 均保留。此次只有诊断变化，不能声称永久修复了窗口问题，唯一启动根因仍 UNKNOWN。

## 1. 当前基线、接受状态与范围

仓库 `E:\Project\IsaacLab_HARL`，branch `main`，HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，开始时 index 空；既有 dirty/untracked 保留。使用 `C:\isaacenvs\isaac45_harl\python.exe`。按当前 AgentRead 规则归档，无 Git 写操作、清理或安装环境修改。

路径缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`；`L=logs/scan_assignment/20261010_cr12_native_root_move_scan/`，`R=L/repro/startup_recovery_20261011/`。下文无绝对盘符的路径均相对仓库根。

用户已接受[上一轮实现与 CPU 报告](../20261010/CR12_NATIVE_ROOT_MOVE_AND_SCAN_IMPLEMENTATION_REPORT.md)的报告级结论。原 **71 方法/112 subtests、21 份语法**与 attempt_01 的原生启动失败保留。开始时对照原冻结清单，移动核心、29 资产、authority/schema/reward及原安装源码均未漂移；旧 preflight 相比当前的差异只有上轮收口更新的 TASK_PROGRESS/REPORT_INDEX。本轮复用未变核心和路径证据，没有重跑完整 71 项。

Phase B CLOSED、已接受固定 CR12 执行及 L1/L2 保持；L3 核心学习事务已接受，原整体 PARTIAL/监督 exit1 和离线纠正不改写。本轮 MRTA 仍只给 task ID，使用原确定性合法 proposal，无 HAPPO 网络、checkpoint、baseline、公共 runner 或双机扩展。

## 2. 授权变更与实际额度

追加 `L/authorization_amendment_20261011.json`，SHA256 `3658f284bbffd047ce5d85e19457912dc8a97cf7c91f0d03aac5f9dd41ad1c23`。固定绑定本轮任务书 SHA256 `70f95afdf74d4194601cd0dd607d782589924eebd6efe71be3201ba4311c64be` 及 11 份旧历史文件，包括原 reservation/process_created、preflight、result、supervisor 和旧报告。

| 项目 | 事实 |
|---|---|
| 原授权及原消耗 | 最大2；attempt_01实际创建1，旧“1/2”不变 |
| 本轮变更 | 原余额1允许诊断；额外增加1；从本指令起最多再2 |
| 当前有效累计上限 | 3；不是旧余额1再加2 |
| 本轮实际 | attempt_02创建1，未创建attempt_03 |
| 停止时累计 | **2/3**；本轮新增已用 **1/2**；creation UNKNOWN=0 |

原 `profile.app_attempt_limit=2` 保持冻结；有效累计上限由显式 amendment 和 supervisor 执行。未覆盖任何旧计费事实、重置计数或删除锁。prepare/CPU/只读观察不创建 App；只有主执行者经受控 supervisor 执行这一次新增 App。

## 3. 定向源码结论与新增实现

复用上一轮已完成的“归一化 private 路径后25项及顺序相同、六个窗口候选各一次、启动前 private hash相同、日志加载自己的 private、pre-App CUDA成功”对照；未重新做同一全量比较，也未再次堆叠相同窗口参数。

本轮源码核对：mobile 与已成功 policy 入口均使用同一 `run_cr12_single_view_capture.main` 顺序：AppLauncher import → argparse Namespace → validator/CPU准备 → Windows准备 → CUDA准备 → AppLauncher。mobile 多出的 historical_summary 顶层依赖没有提前构造 Host/native；未发现可认定为根因的 CUDA 顺序或参数类型差异，因此没有改 CUDA 顺序。

AppLauncher 直接使用 Namespace 的 `__dict__` 并会 pop 字段，随后筛选白名单 `_sim_app_config`。诊断必须在调用前复制值和类型。GUI+camera 的默认 experience 由当前 AppLauncher 源码选为 `apps/isaaclab.python.rendering.kit`；SimulationApp 先拼 renderer1280×720/window1440×900，再追加 unknown_args。本轮无构造器公开 callback；没有使用 Pinocchio 私有补丁入口或 native hook。

| 文件 | 本轮变化 |
|---|---|
| `E/_cr12_mobile_startup_diagnostics.py`（新增） | stdlib入口 JSONL、参数精确类型/副本、模块加载状态、private内容摘要；仅访问已加载 carb.settings；合法读取/订阅接口不可用时明确 UNKNOWN；逐条 flush+fsync |
| `E/_cr12_mobile_window_observer.py`（新增） | 在 supervisor 既有循环只读枚举所属 PID 窗口；外框/客户区/可见性/关系/monitor/DPI；PID/TID变化丢弃混合记录；变化/心跳落盘 |
| `E/run_cr12_mobile_base_scan.py` | 显式 `--mobile-startup-diagnostics`；在普通 shared imports 前开始诊断，增加 Host/初始化/业务里程碑；验证 opt-in 与冻结一致 |
| `E/run_cr12_single_view_capture.py` | 新 `startup_observer=None` 显式回调，旧默认不加载诊断；原业务函数照常派发；诊断及 stderr 双失败不遮蔽 primary |
| `E/supervise_cr12_mobile_base_scan.py` | 保留旧上限2与账本，校验固定 amendment；每次 intent/变更输入/前次失败绑定；owned窗口采样；独立 S 层、启动段/后期故障区分 |
| `Q/test_cr12_mobile_startup_{diagnostics,budget}.py`、`Q/test_cr12_mobile_window_observer.py`（新增） | 新观测与准入正反例；fake CPU，不作为真实窗口/物理验证 |

Supervisor 没有放宽原 A–E、D=12、360 transitions、4320业务ticks（含partial）、warm2/总4322、3132 claim admission、180秒constructor或1800秒全树预算。仍使用原 owned Job、console drain 和只终止所属进程的清理；观察消耗包含在原墙钟内。

## 4. CPU 检查与冻结

| 本轮最终有效检查 | 方法 | subtests | 结果 |
|---|---:|---:|---|
| 启动诊断、原 shared main 的隔离 fake-runtime 控制流 | 12 | 3 | PASS |
| Win32观察器 fake API/竞态/缺失/只读契约 | 15 | 18 | PASS |
| 原移动入口8 + 原监督12 + 新授权/诊断12 | 32 | 63 | PASS |
| 合计 | **59** | **84** | 0 failures/errors/skips |

其中20方法是受影响原回归，39方法为新增；未额外重验物理数学/路径/学习。24份相关 Python 内存语法编译通过，无 pyc 写入。WinAPI sanity 只查询执行该 CPU 检查的 Python PID，未观察到该 PID 窗口；不是 Kit 验证。CPU阶段无 App、CUDA或真实运行时导入。

开发中发现并修正两处诊断 fallback stderr 可能覆盖 primary 的问题。第一轮 supervisor 32测试虽过，真实 amendment 只读复核因代码把历史报告限制在 taskroot 内而失败；原11历史hash实际一致。将范围窄修为仓库内且必须包含原5核心事实，第二轮32/63及真实账本校验通过。`cpu_supervisor_01` 的失败摘要/日志保留，最终引用 `_02`，不将前轮 runner1改为PASS。

实际检查命令（cwd均为仓库根；均已执行）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -I -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_mobile_startup_diagnostics.py -v
& 'C:/isaacenvs/isaac45_harl/python.exe' -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/startup_recovery_20261011/cpu_window_observer_01/run.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/startup_recovery_20261011/run_supervisor_cpu.py
```

`R/freeze_attempt02.py` 消费上述三份结果，复核源码hash及原路径证据，冻结 **193仓库输入/23安装源码**。新加范围是诊断、测试和定向 kernel/settings 审计依赖，没有扩展全仓库库存。运行结束原 supervisor 记录 `input_code_unchanged=true`、`source_config_unchanged=true`。

## 5. attempt_02 intent、配置与实际命令

本次为 **instrumented diagnostic attempt**，未声称已找到唯一修复。新增观测目标：构造前实际阶段和参数类型；已加载 settings 是否可读/变化；所属 HWND 几何和 DPI 时间线。待区分解释是配置合并覆盖、零客户区/窗口身份差异、初始化效果差异。输入变化仅诊断/监督接线；原业务配置及四个移动核心文件均未改。

Intent明确：settings事件可约束覆盖解释但不证明native消费；HWND几何可约束窗口时间但不确定swapchain绑定；启动成功继续同进程原业务。实际遵循此分支，没有空 App、预热 App或单独演示。

Private仍按已接受的三项语义diff创建：`/persistent/app/window/{width,height,maximized}` 从 `-1,-1,true` 到 `1440,900,false`，其它内容一致；没有新增配置实验。启动前private SHA256 `8bfc571cb3a4501897f2b2bf9f4a40e53862d5eadca77326c91bd32013f70468`。真实源配置SHA256 `9b3b72015f7e8ca7a74ad179a81329bc3f00966862dd0ce8f831831a12dea625`，size114100、mtime仍为2026-09-30 17:03:37.622696+08。

主执行者实际命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_mobile_base_scan.py --prepare --attempt 2
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_mobile_base_scan.py --run --attempt 2
```

唯一实际子命令如下，表示同一次被监督启动，不是另一次执行：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -u scripts/environments/run_cr12_mobile_base_scan.py --usd-path 'E:\Project\IsaacLab_HARL\source\isaaclab_tasks\isaaclab_tasks\direct\scan_mobile_manipulator\assets\rokeaCR12\derived\fixed_lift0_v1\usd\cr12_fixed_lift0.usd' --output-dir 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261010_cr12_native_root_move_scan\attempt_02' --device cuda:0 --external-forces-every-iteration on --enable_cameras --info --integration-case cr12_native_root_move_scan_m1n1_v1 --mobile-preflight 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261010_cr12_native_root_move_scan\attempt_02\preflight.json' --gui-startup-diagnostics --mobile-startup-diagnostics '--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_02/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false'
```

Windows准备原样追加 `--/app/vulkan=false`；子环境沿用 `command.json.child_environment_overrides`，实际 UTF8=1。有效device=cuda:0，headless=false、enable_cameras=true、livestream=0、xr=false。pre-App CUDA真实执行并同步，torch `2.5.1+cu121`。本轮没有系统DPI/分辨率/驱动改动、缓存清理、窗口移动/强制缩放或 installed 补丁。

## 6. 新观测：请求、文件、实际与未知

| 观测层 | 本轮事实 | 不能推出什么 |
|---|---|---|
| 传入AppLauncher | 实际Namespace；device/experience/kit_args为str、GUI/camera为bool、路径类型单独记录；空experience按源码解析 | 不等于SimulationApp所有最终合并值 |
| private文件 | 预构造hash及选定值落盘，继承已接受三项diff | 不等于加载过程中native消费值 |
| 构造前settings | Python binding已加载，但两次 `get_settings()` 都无法 acquire ISettings | 不等于插件未安装/损坏；不能声称已捕获构造期merged配置 |
| native日志/Win32 | 日志实际Created1440×900；所属PID真实客户区1440×900并变可见 | 日志无HWND，不证明具体swapchain绑定 |
| App返回后 | 两份settings快照均width1440/height900、renderer1280/720、x/y64、maximized=false、scaleToMonitor=false、dpiScaleOverride=1.0；原native-window检查通过 | 不能倒推窗口创建瞬间使用了这些数据库值 |

构造前错误为 `Failed to acquire interface: carb::settings::ISettings (pluginName: nullptr)`；实际 **setting_subscription=0、setting_change=0、post-return snapshots=2**。安装源码 `carb/settings/__init__.py:37–44` 在 getter 中才 lazy acquire native接口；binding存在与provider可用是两件事。SimulationApp在 `_start_app` 后才主动获取settings，和本次结果一致。没有为填补此空白提前 import 业务Kit模块、增加线程轮询native接口或安装hook。

窗口观察共有 **432次poll、48条持久记录、4个target HWND**，无枚举错误/截断。只保存所属PID几何、状态和必要句柄关系，无标题、类名、截图或其它桌面内容。

| target PID32792 / thread19292窗口 | 首次观测（北京时间） | 实际观测 |
|---|---|---|
| `0x380090` | 15:45:57.431 | hidden，client120×0，outer136×39；与下面窗口共存 |
| `0x500a2` | 15:45:58.392 | client1440×900，outer1456×939；15:46:00.002起visible，非min/max |
| `0x80922`、`0x2a0086` | 构造期间 | hidden、client0×0；原始记录包含owner/root-owner关系，不猜用途 |

1440×900窗口关联monitor `[0,0,2560,1440]`，workarea `[0,0,2560,1392]`。目标窗口DPI96/awareness2；目标进程查询值观测到0→2；观察器自己的线程awareness0，明确不冒充目标线程。远程线程当前DPI仍UNKNOWN。外框坐标可能受观察器DPI虚拟化，不作为renderer像素。

console第3366行（同次Kit第3354行）在15:45:58记录 `Created window: width=1440,height=900`。它与Win32观测时间/尺寸相符，但没有native HWND关联证据，**swapchain association保持UNKNOWN**。first_seen只是采样首次见到，不是窗口创建hook；不能排除采样间短暂状态。

此次成功与隐藏120×0窗口共存，削弱“任意120×0 HWND即可认定本次主渲染窗口失败”的解释；它没有恢复 attempt_01 的缺失HWND身份，也不能确定上一轮根因。读取API边界参见微软官方 [GetWindowRect](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getwindowrect)、[GetWindowDpiAwarenessContext](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getwindowdpiawarenesscontext) 及 [GetThreadDpiAwarenessContext](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-getthreaddpiawarenesscontext)。

## 7. 实际统一时间线

业务阶段时间来自target落盘里程碑，supervisor起止及stop接收时间另列；本表显示北京时间，原JSONL为UTC。完整26条JSONL序号连续，同一PID32792；其中milestone子集的序号有间隔。

| 阶段 | 时间 / 事实 |
|---|---|
| supervisor计时开始 | 15:45:49.448 |
| 入口开始 / shared imports完成 | 15:45:51.811 / 51.943 |
| AppLauncher import完成 / 参数完成 | 15:45:52.115 / 52.125 |
| Windows准备前后 | 15:45:52.433 / 52.434 |
| CUDA准备前后 | 15:45:52.435 / 54.960 |
| constructor_begin | 15:45:54.971 |
| constructor_return / app_ready | 15:46:32.487 / 32.531 |
| 原业务dispatch / Host constructor返回 | 15:46:32.533 / 32.832 |
| CR12初始化完成 / 业务开始 | 15:46:36.068 / 36.069；warm2 |
| 首个primary失败 | 15:46:37.968；NAV tick11运输q越界 |
| simulation_stop_returned / app_close_begin | 监督elapsed48.829s / target15:46:38.280 |
| 监督收口确认全所属树已退出 | 15:46:41.273；51.813s；不是各进程精确退出时刻 |

Target monotonic测得 begin→return **37.516s**；supervisor接收 begin→ready **37.563s**，测量端点不同。均小于180秒。close后未记录 `app_close_returned`/helper `exit`；不能补造返回事件。最终进程事实由外部监督取得。

## 8. 原移动输入与真实首个阻断

保持 `cr12_native_root_move_scan_m1n1_v1`、fixed_lift0_v1和world-fixed拓扑，E1/M1/N1，(0,0,0.053,0)→(0.3,0,0.053,15°)，6秒五次平滑/720ticks，后120ticks停车与121样本要求不变。唯一root写入为 `write_root_link_pose_to_sim`，无root velocity写入、重建USD、解除world joint、carrier、缩短路线或调宽阈值。目标SHA256仍为 `086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b`，同一claim中未重建目标。

本次同一canonical resolver已形成claim token0，source store1→committed2，robot0/task0，binding/goal/capture identity保持。第一个D=12块中第11步失败，因此 **完整canonical transition=0、partial_block_ticks=11、business physics=11、warm=2、实际clock=13（0.108333338983s）**，最后完整守卫通过tick10。原预算未超限，不能把未完成的完整业务预算检查false解释为超预算。

| 关键量 | tick10 | tick11 / 判据 |
|---|---:|---:|
| joint_5实际q（rad） | 0.00172613945324 | **0.00176851265132** |
| 固定运输q偏差上限（rad） | 0.00174532925199 | 相同；超出0.00002318339933 |
| joint_5实际q（度） | 约0.098901 | **0.101328310936 > 0.1** |
| transport目标 `q_IK` | 0 | 0 |
| joint_5反馈 `q_cmd`（rad） | 原raw保留 | -0.000193082436454 |
| joint_5反馈 `dq_cmd`（rad/s） | 原raw保留 | -0.00345227890648 |

固定零值是运输 `q_IK`，不是每步命令被强制写零。标准库离线复算六维原式 `float32(previous_cmd + (2/120)*(0 - previous_actual_q))` 及 `dq_cmd` 与tick11 raw逐项完全相同；原反馈保持链在工作。不存在据此改为另一控制器、增加settle/调PD/重置joint state或放宽0.1°的授权。

独立native提供器完成初始+11次读回：8个getter各12次，7个CUDA float32、COM为CPU；7 bodies/6 DOF/10 colliders映射符合冻结。root pose写11次，业务root velocity/joint state额外写入均0；原warm初始化自身保留一次joint-state初始化，不是NAV重置或trust-anchor重居中。

11行native前缀中的root/link、FK、Jacobian、瞬时COM/link twist和tracking检查在原容差内，最大FK位置误差1.200e−6m、Jacobian误差9.317e−7。但root native twist全零，FD最大linear0.000310130417m/s、angular0.000270522731rad/s；它们尚小于0.0017/0.0025容差，发生在五次轨迹初段的极小位移，**不能据此前缀证明完整pose/velocity移动一致性**。实际累计路径约 `1.04577286423e−5 m`，不是0.3m。

第11行独立native子检查通过后，运输q检查失败；`native.last_accepted_clock=13`与`host.last_completed_guarded_tick=10`属于不同检查范围，不矛盾。原 `mechanism_window` 的tick10字段是上一次运输检查进度，完整120窗口 `passed=false`。首次失败已保留，未推进第12步来收更多点。

确定的物理结果是：**当前冻结候选未满足运输关节约束**。关节偏移的完整物理归因、若继续移动会否触发速度一致性失败均未验证；不能把本次结果泛化为所有fixed-root方案必然不成立，也不能切换方案B。

## 9. Camera、authority、退出与分层结论

Camera已原样初始化为disabled；NAV共21次OFF状态检查、5次render边界一致性检查，ON次数0。backend `request_count=0`、begin_calls0、product_event_count0，`requests=[]`，无fresh图像或采集产物。Host summary的`request_count=1`是预分配/claim执行计数，不能冒充实际Camera request。

失败后保留 `STOP_UNCONFIRMED`、claim/binding和不可变目标；deliveries空、acknowledged_receipts空。最后admitted publication记录owner0/completion0，且明确 `admitted_snapshot_is_current_authority=false`；没有从该快照臆造更晚authority状态，没有补写R/F、清owner、receipt或retirement。

Cleanup关闭了更新并完成资源release（complete=true/errors=[]），simulation.stop返回；但本次新OFF记录 `confirmed=false`、quiet_opportunities=0，没有完成任务所需的OFF安静窗口确认。**资源释放成功不等于业务OFF/receipt/退休成功。** 不再追加physics来补齐关闭业务语义。

| 层 | 判定 | 本轮证据范围 |
|---|---|---|
| S 启动/图形 | **PASS，本次有效** | constructor实际返回、app_ready、native1440×900、D3D12；启动及整次native fault列表为空 |
| A Native移动机制/一致性 | **运输约束FAIL；完整机制窗口未完成** | 11步独立native前缀不能代替120步资格；joint_5越界是首个实际阻断 |
| B 完整导航/停车 | **未完成；停车NOT RUN** | NAV11/720，hold0，未停写后实测121样本 |
| C Scanner/Camera | **Scanner/fresh/OFF业务NOT RUN** | 仅初始化disabled与NAV Camera检查；无请求/采集/退休 |
| D lifecycle完成/terminal/history/ACK | **完成链NOT RUN** | claim已生效，C/receipt/terminal/43维history/ACK均未形成 |
| E 自然退出/所属树收口 | **PASS（进程层）** | target32792与内部Conda13652都exit0；42个曾属PID全部退出，无timeout/强杀/遗留/监督错误 |
| 整体 | **FAIL** | 原result FAILED、`diagnostics_complete=false`、监督exit1；不由S/E覆盖A阻断 |

原completion_checks多数为false，是完整任务的fail-closed布尔判据，不能全部称为实测FAIL。特别是旧 `completion_checks` 在读取缺失的完整 `physical_summary` 时进入原异常分支，后面的`configuration/startup_recovery`保留false；实际 `policy_startup_recovery.passed=true` 和独立S=true均保留。本轮没有为改变这些颜色修改原result或监督结论，整体物理失败不受此解释影响。

原生exit0并不证明业务成功。本次 `app_close_begin` 后未见Python返回里程碑，当前配置仍为fastShutdown；只据外部取得的0码/全树收口判E。首个MobileBaseError在关闭前已持久化，secondary_failures为空，不被0码覆盖。

## 10. 归因、停止与后续最小建议

已确认：本次App和图形初始化成功；原方案进入真实CR12、同一claim和11个业务ticks；运输q越界为首个实测停止点；原反馈接线与raw匹配；业务未完成。新增窗口证据区分了同时存在的不同HWND。

仍UNKNOWN：历史120×0 swapchain失败唯一根因；原生窗口创建消费设置的瞬间；具体swapchain HWND；关节偏移完整物理机制；120ticks及完整导航后的速度/碰撞/Camera一致性。没有把一次带诊断成功或时间先后当成因果修复证明。

停止依据是用户规定的原候选真实物理约束失败，不是缺少唯一启动根因。**attempt_03未创建，剩余1次不用于重复性验证、调参、扩大路线候选或启动另一方案。** 下一步仅建议审阅本次transport guard和native前缀，再决定是否另行授权物理保持约束分析；本轮未实施该分析实验，也不提出可立即执行的重跑命令。

最终保护复核见 `R/closeout_audit.json`：本轮许可外输入、原11历史文件、29资产、23安装源码、真实user.config及Git index保持；运行时193输入hash全部由原supervisor确认未变。报告收口只局部更新TASK_PROGRESS/REPORT_INDEX，不回写旧报告、旧FAIL/exit/额度或L3 PARTIAL。无Git写、数据清理、资产重建、carrier/velocity注入、系统修改、人工视频验收或额外App。

## 辅助证据对应表

`logs/` 证据为本机文件，受现有忽略规则影响；未承诺新checkout包含它们，未改忽略规则或自动打包。以下链接供当前工作区复核。

| 结论/检查项 | 文件 | 关键字段/定位与限制 |
|---|---|---|
| 基线与最终保护 | [baseline.json](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/startup_recovery_20261011/baseline.json)、[closeout_audit.json](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/startup_recovery_20261011/closeout_audit.json) | 既有清单复用、允许变化、历史/index/source保护 |
| 授权与冻结 | [amendment](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/authorization_amendment_20261011.json)、[attempt_02 preflight](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_02/preflight.json) | old2→effective3、actual1历史、attempt_intent、193/23hash |
| 三组CPU最终证据 | [startup](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/startup_recovery_20261011/cpu_startup_diagnostics_summary.json)、[window](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/startup_recovery_20261011/cpu_window_observer_01/summary.json)、[supervisor02](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/startup_recovery_20261011/cpu_supervisor_02/summary.json) | 12/3、15/18、32/63；fixture/真实边界与源码hash |
| 实际命令/private | [command](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_02/command.json)、[private摘要](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_02/source_private_config_summary.json) | argv、child env、三项语义diff、source保护 |
| 构造前后与接口可用性 | [startup trace](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_02/startup_diagnostics.jsonl)、[settings审计](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/startup_recovery_20261011/startup_settings_availability_audit.json) | 26条记录；seq4/13 UNKNOWN，15/17仅post-return快照 |
| 所属窗口及边界 | [window trace](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_02/startup_windows.jsonl)、[window分析](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/startup_recovery_20261011/window_attempt02_analysis.json) | 432poll/48记录/4HWND、DPI归属、swapchain UNKNOWN |
| 实际启动/首错日志 | [console](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_02/console.log)、[同次Kit副本](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_02/kit_20261011_154555.log) | console3366 Created1440×900、5343 app_ready、7008 mobile_transport失败 |
| 物理前缀/约束停止 | [native ticks](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_02/mobile_native_ticks.jsonl)、[transport审计](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/startup_recovery_20261011/attempt_02_transport_guard_audit.json) | 11行/第5关节阈值、feedback逐项复算；非完整机制PASS |
| 原始业务与监督终态 | [result](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_02/result.json)、[supervisor_result](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_02/supervisor_result.json) | FAILED/STOP_UNCONFIRMED、claim保留；S/E true、整体false、exit与2/3额度 |

