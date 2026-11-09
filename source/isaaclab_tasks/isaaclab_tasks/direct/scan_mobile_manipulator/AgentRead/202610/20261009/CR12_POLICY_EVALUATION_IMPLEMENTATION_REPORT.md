# CR12 首轮策略驱动评估：实施与唯一真实运行报告

日期：2026-10-09。状态：**实现及针对性 CPU 检查完成；唯一 App 构造失败，真实单 episode 闭环未完成；等待 GPT 审阅。**

用户已接受首轮固定 E1/M2/N4、fresh 网络、窄策略组合层方案及本轮补充约束。此次交付没有扩大到 reward/schema 改造、连续采样或学习更新。Phase B 保持 **COMPLETE / GPT REVIEW PASS / CLOSED**；已接受 CR12 单机、双机、共享转交、contact 修正及人工观察范围保持。本轮不自行标记 GPT REVIEW PASS。

## 1. 分层结论与证据

| 层次 | 本轮结论 | 证据边界 |
|---|---|---|
| A：接口契约 | **针对性 CPU PASS：51/51；11 份 Python 语法通过** | 46 项执行 CPU 函数/数学/规范流程，5 项 AST/源码边界；canonical authority 真实，物理明确为 fake；fresh HARL CPU 前向/采样独立测试 |
| B：真实单 episode 完整闭环 | **FAIL：APP_CONSTRUCTION_NATIVE_ABORT** | App 1/1；未 app_ready、未创建 Host/正式网络、0 业务受控步、未发生策略采样；不满足四任务 C、terminal/ACK 与正常退出条件 |
| C：策略质量/学习效果 | **NOT EVALUATED** | fresh actor/critic、零 reward 占位；未训练、未 returns/GAE、未更新或 checkpoint |

原始监督分类为 `CR12_POLICY_EVALUATION_FAIL`；本报告进一步按已记录的失败阶段描述为 `APP_CONSTRUCTION_NATIVE_ABORT`，**没有覆盖原始结果**。入口 JSON 最后保留 `status=RUNNING`、`failures=[]`，原因是原生访问异常未返回 Python 收尾；这不是仍在运行，也不是无故障证明。监督已确认所属进程全部退出。

主要证据：[运行前冻结记录](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/attempt_01/preflight.json)、[CPU命令与结果](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/repro/cpu_checks.json)、[名义路径完整证据](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/repro/path_preflight.json)、[原始监督结果](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/attempt_01/supervisor_result.json)、[原始入口结果](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/attempt_01/result.json)、[原始console.log](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/attempt_01/console.log)、[同次Kit日志副本](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/attempt_01/kit_20261009_180619.log)、[只读交付核对](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/repro/post_run_audit.json)。

## 2. 实际基线与已有工作区保护

开始、冻结和交付核对均为 `main / b8c04d87db4eb720e845b4ebe794761f44d59ea5`。本轮没有 Git add/commit/tag/push/reset/restore/clean，index diff 为空。

本轮开始时已有修改：`E/_cr12_lifecycle_host.py`、`E/run_cr12_shared_task_handover.py`、`E/run_cr12_single_view_capture.py`、`AgentRead/TASK_PROGRESS.md`、`AgentRead/REPORT_INDEX.md`；已有 untracked 录像模块、五份录像测试、接入方案和录像报告、`202609/20260926.zip` 均保留。`E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`。

修改 Host 前保存了逐字节副本 [host_before_policy.py](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/repro/host_before_policy.py)；相对该副本只有新 profile、只读 admission/execution/result 诊断分支。原有录像 callback、默认配置和旧入口行为保留。[既有八份代码/测试基线哈希](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/repro/existing_worktree_files.json)交付复核 8/8 未变，未重跑旧录像资格套件。历史报告、ZIP、资产和旧库存未清理。

运行前冻结 91 份有限范围的本地输入（本次执行/策略/相关 canonical import 链、直接 v1 资产依赖、四份新测试及监督 helper），并记录 8 份已安装 HARL 构造/模型源文件哈希；未修改 site-packages。运行后及交付再次核对全部未变。它是**当前运行输入身份清单**，不代表 Git 提交能完整备份环境或资产。

## 3. 实际实现与 canonical 接线

| 文件 | 作用与边界 |
|---|---|
| [_cr12_policy_profile.py](../../../../../../../../scripts/environments/_cr12_policy_profile.py) | 显式固定 profile、seed、参数；当前 canonical schema/timebase 与实际 HARL 层结构校验；不读取 checkpoint/YAML runner 默认 |
| [_cr12_event_policy_bridge.py](../../../../../../../../scripts/environments/_cr12_event_policy_bridge.py) | capture/validate/proposal-step/history 窄组合；原 I1/I2/I3/I4-2 与 retained facade/domain；逐 transition 评估记录，不创建训练 buffer |
| [run_cr12_policy_evaluation.py](../../../../../../../../scripts/environments/run_cr12_policy_evaluation.py) | 显式私有入口，pre-App hash/准入验证；唯一 Host；首次采样前保存实际模型；四任务成果、历史/ACK、资源与现有收尾接线 |
| [_cr12_policy_path_preflight.py](../../../../../../../../scripts/environments/_cr12_policy_path_preflight.py) | NumPy 名义正反序与跨机包络检查，保持全部原候选 |
| [_cr12_lifecycle_host.py](../../../../../../../../scripts/environments/_cr12_lifecycle_host.py) | 仅新 profile 加入420/2限制；claim 后只读快照；每步实际 authority result 与缓存执行状态诊断 |
| [supervise_cr12_policy_evaluation.py](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/repro/supervise_cr12_policy_evaluation.py) | 本任务独占额度、输入冻结、Job/超时/drain/close，严格 trace/receipt 与成功谓词；复用既有纯 stdlib helper，不 monkeypatch 历史监督 |
| [cpu_admission_and_freeze.py](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/repro/cpu_admission_and_freeze.py) | 运行本轮四模块、语法检查、保存名义路径及一次正式运行前冻结清单；不初始化 Kit/CUDA |

`capture_current_decision()` 从 Host 的 actual guarded `assignment_problem()`、episode_steps、scale、当前 P2/OPEN fence 建 I1，再 seal canonical I2；`validate_current_decision()` 要求 exact type 及仍当前的 publication/window/episode/transition。bridge 与 facade 绑定相同 retained-domain identity。I4-2 feasible/cost 直接来自同一 I1 physical evidence，available task mask 与同一 policy-row 相交；复用原 learned route `_validate_adapter_binding`、`_validate_resolution_routing`。

原 I3 sampler 的 raw/decoded/logprob/mask/DVM/active、source identity 和 actor 输入先写 `proposal_start` 并 flush，然后交 resolver/claim/facade。raw=4 按原规则 decoded=-1；effective assignment 另列。loser 保留原样本和 logprob；forced row 保留 active=1、DVM=0、logprob=0，继续原 owned task，不新采样，不重复 begin。每完整 transition 均记录身份、实际步数/phase、canonical critic 输入、authority C/completed/released/failed-pair/robot-state 与 consume-token/receipt；`updated_robot_state` 是 authority 结果，**不冒充原始 U 输入张量**。

同一 binding 的 claim/goal/capture/attempt 身份跨 transition 保持；逐步 evidence 重新捕获。数据 custody 与 PNG、OFF、receipt、retirement 独立；旧 terminal 的143维 sidecar 由 pre-reset authority 路径产生，facade copy/ACK 后停止；不会用 rebuild 后 P2 重构旧完成数或再采下一 episode。唯一原 CR12 Host 推进 physics/render，无第二 sim/authority、无旧9D proxy执行或几何驻留 completion。

本次与已审方案无核心语义差异。局部 API/序列化修正都发生在 App 前：opaque domain identity 比较、MappingProxy schema 转 plain、HARL层宽 NumPy int 转 Python int、路径 `passed/status` 字段、instance_setup 记录位置和 Windows path 比较。bridge 的 envelope 提交接口适合后续窄适配，但与原 learned-route raw tensor 回调签名并非直接互换；未实例化 learned route/collector，不能宣称连续学习已接入。

## 4. 预算检查位置及失败语义

实际顺序：`resolver → claim commit/Store/P2 → adapter批量binding → Host逐robot准入 → submit_goal/runner → physics`。原 `(420-episode_steps)*12 >= 1800+12` reserve 未改，检查在 claim 和 adapter binding **之后**。所以合法采样可以因执行剩余预算不足被拒绝，此时 claim/两台binding可能已生效，不能改写成 actor 非法动作或“未发生”。

CPU 实际触发：270个空闲 transition 后剩1800 tick，两个新 task 都合法且已claim/bind，首个Host准入即拒绝，0新runner/0新physics；另例269个空闲后先接r0，再下一步让r1领取，r0仍活跃、r1 claim/binding已建但runner未建时拒绝。保留 proposal/logprob、post-claim快照、binding和原活跃runner；port poison后不读取当前P2伪造正常状态，不回滚、不补 terminal/ACK。

同一批次“第一个新runner仅因剩余预算通过、第二个仅因同一reserve失败”不可达：本 profile 两台使用相同1800+12阈值，准入循环中不推进时钟；adapter在Host循环前已完成整批binding。测试覆盖这种**整批binding已生效、Host首个准入拒绝**及另一台已有活跃请求。其他异常按真实已有副作用记录，不实现事务回滚。

预算拒绝分类 `EXECUTION_BUDGET_ADMISSION_ABORT`；unsafe deadline 为 `UNSAFE_DEADLINE_ABORT`；半块失败不补成完整transition/TIME_LIMIT。退出只复用已有 request_off/release/stop/App.close；未经确认的OFF、receipt、retirement如实缺失，不补物理步。本次原生崩溃发生在这些业务对象创建之前，不是预算拒绝或策略未完成。

## 5. 网络、schema 与采样边界

profile=`cr12_partitioned_m2n4_policy_eval_v1`；E1/M2/N4；两独立 HAPPO actor `145→256→256→5`，一个中央 VCritic `143→256→256→1`，float32、隐藏层[256,256]、ReLU、orthogonal/gain0.01、feature normalization开启，feed-forward、API占位RNN[1,256]/masks，share_param=false。实际CPU模型结构和strict JSON记录通过测试；正式目标device=cuda:0。**本次 App 未到模型构造，故没有正式GPU模型manifest或采样记录；不得将CPU模型写成GPU实测。**

actor字段顺序：robot identity one-hot；全机器人physical；robot lifecycle；task pose；task lifecycle；ownership；current robot owned-task；failed-pair；physical feasibility；geometric ranking cost；robot workload；episode progress。critic去除最前面的actor身份块，共143维。编号为cr12_0/cr12_1与task0..3；分区r0→0/1、r1→2/3不变。

沿用canonical v2：世界位置/长度/cost按固定spacing归一化（本profile=1）；yaw sin/cos；四元数单位化并固定符号；FOV半角cos；workload=完成数/N；progress=steps/horizon。dt=1/120、D12、0.1秒/transition、42秒/420步。网络input LayerNorm与价值ValueNorm不同，本轮不创建ValueNorm，不做return归一化。HARL构造自然创建Adam对象只在CPU测试发生，无optimizer step。

正式seed在运行前固定为**20261009**，CPU测试只用**12345**，分进程隔离、无seed扫描、无正式动作预采样。App在正式网络创建前失败，因此正式seed实际上从未用于actor采样。未覆盖NO_CLAIM、未指定任务顺序或72tick错峰。execution phase与binding elapsed只作诊断，未拼接145/143输入；已知状态表达缺口保留。fresh critic输出仅检查接口，Host reward仍是未用于学习的零占位。

## 6. CPU检查分类与路径准入

最终四模块一次集中复测全部通过，完整命令/exit/log见 [CPU命令与结果](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/repro/cpu_checks.json)：

| 测试模块 | 数量/耗时（unittest） | 主类别与证明范围 |
|---|---:|---|
| [test_cr12_event_policy_bridge.py](../../../../../../test/test_cr12_event_policy_bridge.py) | 15 / 22.487秒 | 13 real canonical流程+fake物理/测试actor；1 fresh HARL CPU采样/critic；1 AST |
| [test_cr12_policy_path_preflight.py](../../../../../../test/test_cr12_policy_path_preflight.py) | 9 / 15.055秒 | NumPy路径/包络4、契约拒绝2、直接资产2、隔离子进程导入1 |
| [test_cr12_policy_evaluation_entry.py](../../../../../../test/test_cr12_policy_evaluation_entry.py) | 14 / 0.067秒 | 11实际谓词函数配合成dict/namespace；3 AST/源码 |
| [test_cr12_policy_evaluation_supervisor.py](../../../../../../test/test_cr12_policy_evaluation_supervisor.py) | 13 / 5.273秒 | 7纯CPU谓词/文件；5 real canonical trace+fake物理；1 AST |

合计：27纯CPU数学/谓词/文件/导入、18真实canonical流程配假物理/假actor、1真实fresh CPU模型采样、5静态；**没有用fake authority替代canonical authority，也没有把51项称为PhysX实测**。另外11份本轮相关Python `py_compile`通过，缓存放本任务repro；不计为行为测试。未重跑旧182/202/53等套件或重新验收Phase B。

检查覆盖OPEN/同源/stale/window/episode拒绝、145/143/5及字段/坐标/归一化、NO_CLAIM与forced/DVM/active/logprob、长请求不重begin、等待fresh/关闭/receipt前持有owner、CPU合成冲突loser原记录、两个预算副作用分支、旧143维terminal数据/copy/ACK/不开始第二episode、旧默认及录像保留、无proxy/训练/returns/checkpoint调用。监督检查缺失/篡改trace字段、claim/C/receipt/ACK、summary与逐步计数冲突均fail-closed；精确audio INFO先排除再限制真实fault例数，25条无害INFO后的GPU错误不会被吞掉。

名义路径覆盖`[0,1]`、`[1,0]`、`[2,3]`、`[3,2]`，含反序首个零位移候选；8个segment各600 ideal ticks到达、121稳定样本；14,400次原AABB检查，integrator连续。最小连续self separation约0.014702612m，arm-ground下界约1.239998052m。四种首次并行任务组合均覆盖；两台各轴±5°独立信任盒覆盖任意相对进度/等待的100对跨机shape，扩margin后的最小Y gap=0.270116059m，高于原0.25m要求，无72tick依赖。

四份实际v1 USDC及当前URDF的20个直接mesh引用可用。预检使用名义固定root、zero-joint FK目标、理想q跟随命令；runtime目标由检查后的实际初态冻结。self/ground连续界只覆盖检查的名义段，不证明任意实际交接构型/全信任盒自碰撞安全、PD/重力/摩擦/native Jacobian或PhysX可达。未缩mask、未替换选择；原信任锚/关节/actual geometry/contact/Camera/跨机guard必须继续工作，本次没有新增实际轨迹证据。

## 7. 实际命令、唯一额度与进程结果

使用指定解释器`C:\isaacenvs\isaac45_harl\python.exe`，Conda前缀相同；早期通过Conda核对解释器。集中CPU/冻结及启动命令如下（为历史记录，**不是再次运行授权**）：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -B logs/scan_assignment/20261009_cr12_policy_evaluation/repro/cpu_admission_and_freeze.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -B logs/scan_assignment/20261009_cr12_policy_evaluation/repro/supervise_cr12_policy_evaluation.py --prepare
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -B logs/scan_assignment/20261009_cr12_policy_evaluation/repro/supervise_cr12_policy_evaluation.py --run
```

四项单元命令均为`C:\isaacenvs\isaac45_harl\python.exe -B -m unittest discover -s source/isaaclab_tasks/test -p <上表文件名> -v`，在隔离子进程执行；syntax命令及逐文件列表见CPU JSON。[原始完整命令](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/attempt_01/command.json)保存实际child argv、完整Windows命令和五项环境覆盖。实际App child命令：

```text
D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u scripts/environments/run_cr12_policy_evaluation.py --usd-path E:\Project\IsaacLab_HARL\source\isaaclab_tasks\isaaclab_tasks\direct\scan_mobile_manipulator\assets\rokeaCR12\derived\fixed_lift0_v1\usd\cr12_fixed_lift0.usd --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261009_cr12_policy_evaluation\attempt_01 --device cuda:0 --external-forces-every-iteration on --enable_cameras --info --integration-case cr12_partitioned_m2n4_policy_eval_v1 --policy-seed 20261009 --policy-preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261009_cr12_policy_evaluation\attempt_01\preflight.json --gui-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261009_cr12_policy_evaluation/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0"
```

同已接受组合：GUI、enable_cameras、D3D12（AppLauncher追加`--/app/vulkan=false`）、cuda:0、private user config、1440×900/maximized=false，仅副本三项语义差异；scaleToMonitor=false/dpiScaleOverride=1.0沿旧组合。[私有配置准备记录](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/attempt_01/source_private_config_summary.json)与同次Kit证据确认private被加载，真实source大小/mtime/hash均未变。无headless fallback、录像、DPI试验或系统修改。

预算：App≤1、构造≤180秒、所属完整进程树≤900秒；业务≤420完整transition、D12、≤5040 tick（半块也计）、每机器人≤2新request/总≤4；reserve1812；warm2分列。监督先挂起/绑定Windows Job再resume，890秒保留清理余量，未使用旧输出锁/旧库存/旧额度；[一次App额度记录](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/app_budget_consumed.json)在Popen前独占消耗额度，即使构造失败也不重试。

| 运行项 | 实际值 |
|---|---|
| 起止（Asia/Shanghai） | 2026-10-09T18:06:16.330+08:00 → 2026-10-09T18:06:36.854+08:00 |
| App构造begin | 启动后3.047秒；未ready，未记录成功构造耗时 |
| pre-App CUDA准备 | 已完成cuda:0 synchronize；PyTorch 2.5.1+cu121；不等于策略推理 |
| 所属树墙钟 | **20.531秒**（含所属进程退出/排空；后续离线证据核对另计） |
| 目标Python | PID29400，exit3221225477=`0xC0000005`访问异常 |
| child Conda / supervisor | Conda exit4294967295；监督进程exit1 |
| 进程收口 | all_owned_processes_exited=true、remaining=[]、console drain=true；无超时、无强杀 |
| 正常关闭 | **未成立**：无app_ready/App.close事件；原生异常不能称自然正常exit0 |
| 额度 | **App1/1，用尽；无第二次App、无正式采样或调参** |

## 8. 真实中断链与业务指标

本次可追溯链为：固定preflight/seed与输入哈希 → PID29400 pre-App CUDA ready → AppLauncher构造 → 同次Kit确认private/D3D12 → 原生Created window 120×0 → `Invalid desc parameters` / `createSwapchain failed. Width:120,height:0` → `Windows fatal exception: access violation` → owned tree退出。

关键定位：console第3369行窗口尺寸，第3937–3939行graphics/swapchain错误，第3945行fatal异常，随后栈在`omni.kit.viewport.window`初始化，经`SimulationApp._start_app`回溯至`AppLauncher.__init__`和当前策略入口。Kit副本第3925行对应graphics error。只是记录本次直接观察，不归因于seed、策略、用户配置单项或驱动，不重新开启窗口/32秒/原生故障专项诊断。无害audio INFO排除数为0；此次是真实原生错误，不是旧录像INFO误报。

**未到actor选择，因此不存在“actor→claim→C”的真实代表链。** 不把CPU fake场景中的反序完成移植成实际App结果，不补造proposal或receipt。由于Host/facade尚未构造，入口缺少`host_summary`，监督完整闭环谓词fail-closed并记录该缺键；本轮没有修改原始入口JSON中的RUNNING或空failures。

| 要求记录的业务项 | 本次结果 |
|---|---|
| Host transitions / 业务受控physics / 业务仿真时间 | 0 / 0 / 0秒，controlled_step_attempted=false |
| 业务半块 / 请求预算消耗 | 0 / r0=0、r1=0、total=0 |
| warm2 / task setup受控步 | 未进入双机初始化，warm2未执行；Kit内部初始化活动不冒充业务或warm计数 |
| 正式模型 / actor有效决策 / 多task合法决策 | 未构造 / 0 / 0 |
| task proposal / NO_CLAIM / forced | 0 / 0 / 0；不存在正式trace文件 |
| task顺序 / 同时运行 | N/A / 未发生 |
| claim / request / 唯一C / custody / OFF / receipt / retirement | 全部未发生（事件数0）；不存在活跃业务请求待恢复 |
| 累计coverage / 每机器人完成raw count及归属 | N/A：没有旧episode authority成果；不能从默认0或新P2重建 |
| terminal原因 / 143维sidecar / copy/ACK | 未发生 / 未生成 / 未执行，不能称terminal成功或TIME_LIMIT |
| PNG/metadata | 无业务采集，未生成；无新录像或人工观看要求 |
| 取消率 / 竞争率 | N/A（分母0） |
| 仿真/墙钟吞吐 | N/A（业务未启动）；20.531秒仅启动失败成本，不作训练瓶颈结论 |

## 9. 运行版本、未验证项与停止边界

实际运行版本由preflight全量哈希标识；App后**没有修改运行源码或安全/authority/数据成功条件**，只做证据核对和本文/导航更新。没有“修复后CPU版本冒充已实测”的情况。构造失败不是本轮研究契约缺口的证明，但足以使完整真实闭环FAIL；CPU合格不替代真实执行接受。

已完成：最小私有策略组合层、显式fresh模型、同源身份和逐步trace、预算副作用/terminal保护、有限路径预检、51项针对性检查、一次受监督App和失败原始证据交付。尚未验证：正式GPU模型构造/采样、策略实际任务顺序、四任务fresh custody/OFF/C/receipt/retirement、真实terminal143/ACK、正常自然退出；本次无新PhysX路径/guard通过证据。

未实施：reward/schema/动态mask变化，连续episode/collector/returns/GAE、训练或reviewed learner transaction、checkpoint、公共gate、共享新布局/一般取消故障恢复/任意路径规划、视频/人工GUI验收、性能或窗口诊断、依赖/驱动安装。原Host零reward和状态表示缺口保留。

下一步仅等待GPT审阅本次实现、CPU证据与原生构造失败边界。若未来要处理启动失败或验证真实策略闭环，需要独立讨论最小任务及新的明确App授权；本报告不提供重试授权，不替用户开启下一阶段。**交付后停止，App额度已用尽；不要求补人工观看，不提交Git。**
