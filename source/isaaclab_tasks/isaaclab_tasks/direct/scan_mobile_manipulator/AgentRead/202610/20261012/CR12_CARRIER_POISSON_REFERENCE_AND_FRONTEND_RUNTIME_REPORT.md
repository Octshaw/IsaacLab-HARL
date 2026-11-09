# CR12 Carrier Reference — Poisson R1 Runtime and Conditional Torch D1

日期：2026-10-12，Asia/Shanghai。状态：**实施及针对性 CPU 检查完成；真实 R1 STOP；D1 NOT_RUN；本轮结果 PENDING_GPT_USER_REVIEW**。

## 1. 结论与停止边界

已按本轮授权执行一次来源完整的 Poisson 刚体参考 App。原 `create` 返回、源场景 USD 组成及 PLAY 前配置读回完成；第一次物理启动在原 `on_tensor_start` 之前报 PhysX GPU error 700，首错为 **REFERENCE_CONFIGURATION_NOT_ESTABLISHED**。SimulationView 创建、原目标函数、目标 setter、actual getter 均为 **0**。因此本次没有建立本机正对照，不能回答此组合下三个目标是否消费，也不能据此判目标 API 未实现。

首错包在 pre=1/post=0/pending=1 时 durable 封存并关闭提交闩。随后只有一条 post 事件和一条晚到 legacy；晚到调用未进入原初始化或目标函数。原 STOPPED 清理发生在封存之后。新预算 **1/3 已用**，共享恢复机会未用；有效原生物理失败已满足停止条件，**不执行 D1、不使用剩余额度、不追加 App**。

41 个所属 PID/creation-time 身份全部自然退出，target/Conda/监督退出码 **0/0/1**；构造 28.156 秒、整树 36.171 秒、收口 4.156 秒，无超时、强杀或残留。`app_close_returned=NOT_OBSERVED`、`post_close_clock_evidence=UNKNOWN` 保持；自然退出不等于目标响应通过。

离线发现 c1 前首错的分段统计缺陷：原结果同时写 init=1、drain=1、total=1。原始 JSON 不改；按 journal 封存边界独立重建应为 **初始化完成事件 0、测量 0、drain 完成事件 1、总完成事件 1**。该 post 仅证明公开回调发生，不证明失败的 GPU 求解成功。已作局部计数修复及针对性 CPU 检查，未重新运行物理，详见第 6 节。

前轮[来源审计与 R1/D1 方案](CR12_CARRIER_REFERENCE_EXAMPLE_AND_DIFFERENTIAL_PROBE_PLAN.md)已获用户限定接受，其原待审/NOT_RUN 文字保持形成时状态。旧 GC 的正常 None、一步未响应与关闭 PARTIAL，旧 USD 124/124/1、GPU target 明确未实现、pose-only tick26 FAIL、L3 原整体 PARTIAL/exit1 及全部旧预算均不回写。

## 2. 工作区、实现与来源差异

本轮工作目录 `E:\Project\IsaacLab_HARL`，branch `main`，HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`。开始时 index 为空，已有多项 dirty/untracked；保留原状态，不要求提交，也未执行 Git 写操作。实际环境为 Python `C:\isaacenvs\isaac45_harl\python.exe`，Conda `D:\miniconda3\Scripts\conda.exe`；Isaac Sim 4.5.0.0、Isaac Lab 0.36.23、Torch 2.5.1+cu121、NumPy 1.26.4。

本文路径以仓库根为准：`E=scripts/environments/`；`Q=source/isaaclab_tasks/test/`；`L=logs/scan_assignment/20261012_cr12_carrier_poisson_reference/`；`R=L/repro/`。`I=C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/`。正式实现不依赖日期目录的分析原型。

| 新文件 | 作用 |
|---|---|
| `E/_cr12_carrier_reference_runtime.py` | 本实例的原类窄派生、同一 view 代理、六 callback 协议、CPU frontend 适配、原始数据复制、phase/首错/封存/分段计数 |
| `E/run_cr12_carrier_poisson_reference.py` | 薄 App 入口，按原 Manager 顺序加载源场景、应用设置、记录配置和 native 错误、一次 PLAY、有界停止与关闭 |
| `E/supervise_cr12_carrier_poisson_reference.py` | 复用既有 Job/owned-process、窗口诊断、private config 和 force 记录；独立 3-App 账本与条件 D1 准入 |
| `Q/test_cr12_carrier_reference_runtime.py` | 实际核心的 CPU/fake 事件与失败分支检查 |
| `Q/test_cr12_carrier_poisson_entry.py` | 实际入口函数/AST 接线、设置、输入绑定、关闭与墙钟门检查 |
| `Q/test_cr12_carrier_poisson_supervisor.py` | 实际监督分支、预算、原始记录重建、自然退出与 D1 gate 检查 |

新增本报告，仅局部更新 `AgentRead/TASK_PROGRESS.md` 和 `REPORT_INDEX.md`。旧入口、旧默认行为、CR12 资产、PD/solver、Host/authority/reward/mask/schema 未改。

唯一主来源 P 是 `I/extsPhysics/omni.physx.internal/omni/physxinternal/scripts/internalScenes/DeformableBodyPoissonDemo.py`；A 是 `I/extsPhysics/omni.physx.demos/omni/physxdemos/utils/__init__.py`；M 是同目录上一级 `omni/physxdemos/__init__.py`。定向复核原 physicsUtils、deformableUtils、tensor api/NumPy/Torch frontend、公开事件声明、Stage 创建与身份来源以及本地 `box_high.usda`。未修改 installed 文件、下载资源或升级依赖。

| 项目 | R0 源例 → R1 实施 | R1 → D1 已实现条件分支，未真实执行 |
|---|---|---|
| 加载 | 从 P 的真实安装文件加载类，保留 `__file__` 的本地资源解析；启用已安装 demos/commands；避开 internalScenes 包注册的额外场景导入 | 相同安装来源、fresh App/Stage |
| 场景/设置 | 原 `create` 完整执行；保留 beam/cubes/attachments/filter/ground/light；M 的 empty Stage、timeCodes60、source kit_settings 顺序 | 不变，不缩减裸 carrier |
| 原始 tensor 生命周期 | 原 `on_tensor_start` 在首次合法原 legacy 中执行；实例级工厂/同 view 包装，没有全局 backend 替换 | 独立 view 工厂 NumPy 改 Torch，仅创建该 case 一份 view |
| 目标 | c1–c3 调用原 `on_physics_step` 生成目标；c4–c6 不再调用原更新函数，新增两次停发观察 | 数学和 float32 值保持；提交前转 CPU 连续 Torch float32，index 为已核对 int32；读回表示也变更 |
| 观察 | 增加独立 actual getters、固定下一同 legacy 写前点、只读公开 pre/post（order=0）、首错闩与串行落盘 | 相同 phase/单位/容差/时钟/停止合同；允许 fresh PID/指针/匿名层身份不同 |
| 结束 | 原 STOPPED 回零保留，先封存后清理；保留 fast shutdown 默认 | 必须先由完整 R1 原始证据及自然退出授予资格 |

原 create/原 tensor start/前三次原 target 的调用关系已被 CPU 检查覆盖；真实 R1 只执行到 create，不能把实现存在或 CPU fake 路径当作后续原方法真实完成。

## 3. A/B：源场景、配置与资源的实际证据

本轮只创建一个 App、一份实验 fresh Stage、一个物理场景 `/World/physicsScene`，关闭 App 引导空 Stage 后按 M 创建源实验 Stage。没有 Lab SimulationContext/reset、影子世界、额外 SimulationView、kinematic flush 或 CUDA 数值预热。GUI/D3D12/GPU0 与 task-private user.config 已由本次运行记录确认；窗口显式候选为 native 1440×900、非最大化，启动检查通过。只读窗口记录还见隐藏 120×0 窗口，其与 swapchain 的关系 UNKNOWN，不把它当成旧构造失败复现。

实际 Stage identity：`anon:0000021CFC568A70:World1.usd`、stage_id `9223018`、PLAY generation `1`。`reference_configuration.objects` 保存 14 个 `/World` 范围 composed prim；这是 USD 快照数，不是 native body 或全 Stage prim 数。

| 前提 | 本次读回 |
|---|---|
| Stage | metersPerUnit 0.01、Z-up、timeCodesPerSecond 60、defaultPrim `/World` |
| 两 Cube | `/World/StaticBody` 与 `/World/MovingBody`；Collision/RigidBody/Mass API、kinematic=true、density=1、初速度零；size=1，scale=(30,100,100)；原位置分别 (0,0,150)/(115,0,150)，stage cm |
| 原柔性构件与连接 | `/World/DeformableBeam` Mesh、原变换及本地 box_high 引用、原 deformable API/参数、两个 attachment、双向碰撞过滤组、材料与绑定均在源 create 和 composed 快照中保留；ground/light 保留 |
| scene composed | GPU dynamics=true、broadphase=GPU、solver=TGS、rate=60、updateType=`Asynchronous`、external-forces-every-iteration=false、gravity=0 |
| authored 与 fallback | updateType/gravity 有源 authored 值；GPU/broadphase/solver/rate/external-forces 为本次 schema 组合/fallback 读回，未冒称源例显式逐项写入 |
| 进程配置 | GPU override=-1、suppressReadback=false、Fabric/tensors enabled=true；图形实际 D3D12 |
| 源 kit settings | displayOptions 9217、minFrameRate60、updateVelocitiesToUsd=false、updateToUsd=true；保存 before/requested/observed，实际应用成立 |
| native view/参数/初态 | `simulation_view_creations=0`、`tensor_start=0`；ordinal、实际 NumPy frontend、匹配 count、native mass/COM/inertia、actual B0 均 NOT_ESTABLISHED，不能拿请求或 USD 数值填充 |

`reference_configuration_observed=true` 只表示 PLAY 前 USD/settings 准入；`source_fidelity_observed=false` 保留，因为完整运行链未到 tensor 初始化。原 `create` 返回与 beam Mesh composition 支持本地源场景构建，不证明 native parser/cooking 或 GPU 求解已成功。console:10173–10175、10181–10183 的 cooking INFO 提示表面 sliver triangles 可能产生非最优 tetmesh，说明烹制路径已被触发，不能证明完成或唯一归因后续 GPU700。本次没有资源替换、重旋转 Y-up mesh、删 shape/beam/attachment 或改变质量/惯量。

首个控制台 `[Error]` 在 `attempt_01/console.log:10185`：

```text
PhysX ABORT error: PhysX cannot start GPU simulation because of previous CUDA errors! Error code 700!
FILE .../physx/src/NpScene.cpp, LINE 3039
```

这是本次首个已记录并锁存的错误，不等于定位了 CUDA 更早失败的唯一成因。后续日志有 PhysX 错误计数抑制、引擎内部 fetchResults 时序错误、CUDA context manager、mem free/module unload 700；75 条 native 错误分别留存，primary 未被覆盖。不能由该串联错误唯一归因驱动、beam、Torch 或目标 descriptor；没有执行额外显式 simulate/fetch/render 或切换配置重试。

## 4. C/D/E/F：实际事件线、目标与观察

共同 native h 冻结为 `float32(1/60)=0.01666666753590107 s`，时间残差门 `1e-12 s`。唯一 pre/post 的 dt 与该值相同；两条事件同线程 id `17328`，场景/代际相同。没有 c1，所以未建立 legacy 观察 phase 合同；不得由这对事件证明 actual 新鲜或目标消费。

| probe journal 序号 | 真实事件 | pre/post/pending | 含义 |
|---|---|---|---|
| 1 | source_create_return | 尚未 PLAY | 原 create 返回 |
| 2–3 | source Stage 身份、play_armed | 0/0/0 | 订阅已注册，一次 PLAY |
| 4 | physics_pre | 1/0/1 | 开始事件；dt=h |
| 5 | 首个 native_logger failure | 1/0/1 | GPU700；目标闩关闭 |
| 6 | 唯一 probe_sealed | 1/0/1 | probe_result 已落盘，随后发主线程停止请求 |
| 7–9 | 后续 native 错误 | 1/0/1 | 保留首错，不再提交 |
| 10 | physics_post | 1/1/0 | 封存后的一个完成事件，按 drain 归类 |
| 11 | late_legacy_no_target | 1/1/0 | 晚到 legacy 计数1；未原 tensor start/target，不充作 c1 |
| 20 | source_STOPPED_cleanup | 前后均1/1/0 | 原 STOPPED 清理，probe_already_sealed=true |
| 其余至83 | native 错误记录 | 无新增 pre/post | CUDA 清理等次级错误，不能覆盖首错或封存包 |

| 协议节点 | 本轮结果 |
|---|---|
| c1 原 view/初态/T1/immediate | NOT_RUN，原 tensor start 尚未执行 |
| c2 T1 响应后 T2 | NOT_RUN |
| c3 T2 响应后 T3 | NOT_RUN |
| c4 T3 响应 | NOT_RUN |
| c5 第一个新停发 interval | NOT_RUN |
| c6 第二个新停发 interval | NOT_RUN；本轮为首错封存 |

三份预期 X 是 **冻结输入校验值**：115.02741241455078、115.10964965820312、115.24665832519531 stage cm，Y=0、Z=150、单位旋转。本次未生成/提交这三份真实输入，不能将这些数填成 actual。`target_attempts=target_returns=responses=holds=measured_intervals=0`；`last_read_attempt/last_observed/last_accepted=null`。

位置门 `1e-4 stage cm=1e-6 m`、旋转门 `1e-6 rad` 保持，未放宽。原始 pose/twist、FD、实际输入 descriptor 本轮无样本；速度单位/参考点/采样 phase 缺少运行证据，保持 UNKNOWN，不推导零速度，也不套 dynamic AGV FD 门。原正向前三目标、后半段 twist、反向和完整周期均未得到本次验证。

## 5. G/H：计量、封存、收口和条件 D1

| 限额或边界 | 本次实际 |
|---|---|
| App / constructor | 1/3；28.156 s ≤180 s |
| 全所属进程树 / closing | 36.171 s ≤600 s；从 work_done 计4.156 s ≤60 s，包含在全树时间内 |
| stopped Stage updates | 4 /120；1.516 s /120 s |
| PLAY outer updates | 1 /60；0.641 s /30 s |
| closing outer updates | 1，单列，不当成 physics step |
| 首错封存时 | started1、completed0、pending1；init/measurement/drain=0/0/0 |
| 最后可观察物理事件 | started1、completed1、pending0；按 journal 独立分段0/0/1，总1；原字段重复见第6节 |
| protocol / late legacy / target | 0/6；晚到legacy1；target0/3 |
| PLAY / Lab reset / 显式 simulate-fetch-render | 1 /0 /0 |
| render | `render_event_count=UNKNOWN`，没有冒称呈现帧数 |

初始化≤4、测量≤5、drain≤4、总≤13均未有观察到的超额。此处计量的是保留的原生事件，不称“成功物理一步”；当前没有成功求解证据。原停止请求、实际 STOPPED 与源回零清理独立保留：原回零不是 T4、目标响应、hold 失败或 native actual。

| 关闭/监督字段 | 原始值与解释 |
|---|---|
| probe_evidence_complete | false；首错包完整落盘，不是六 callback 成功包 |
| simulation_stop_requested / returned | true / true，是 timeline.stop 路径；没有伪造 Lab sim.stop |
| simulation_stopped_event_observed | true；原 source_STOPPED_cleanup 已观察 |
| source_on_shutdown_returned | true；按源生命周期清理，随后释放 wrapper 保留的 view 引用 |
| app_close_started / returned | true / NOT_OBSERVED；fast shutdown 默认未改 |
| post_close_clock_evidence / output_complete | UNKNOWN / false；不补 Python 尾部字段 |
| owned_processes_exited | true；41个已验证身份，全部实际exit0，remaining=[] |
| force / timeout | forced_termination_any=false、force_requested_any=false、force_record_complete=true；force文件为空，timed_out=false |
| 退出码 | target15732=0、Conda3300=0、监督器1；主进程 creation-time 在原监督 JSON 中 |
| 总分类 | entry=`REFERENCE_CONFIGURATION_NOT_ESTABLISHED`，supervisor=`POISSON_REFERENCE_STOP`；qualified_case=false、candidate_stop_required=true |

监督 `work_done` 和 entry `PROBE_FINISHED_PENDING_CLOSEOUT` 表示执行段返回，不是通过标签。缺少 `app.close` 返回标记本身不判强杀，也不是本次禁止 D1 的独立决定因素；**R1 在首次原生启动已失败，view/actual/目标/hold 全缺失**，D1 条件不成立。D1/frontend differential 为 **NOT_RUN / INCONCLUSIVE**，没有 NumPy–Torch 因果比较。

账本只有 attempt_01 的 reserved→process_created→completed，App理由为首次已授权 R1。没有 attempt_02/03，没有构造恢复或工程修复运行。本次普通统计修复只在 CPU/离线执行，不消耗或重开运行额度。CR12/mount/长期停车/扫描/学习/实体设备、任务 claim 和业务 transition 均 **NOT_RUN**；业务 transition=0 不抵消已经发生的公开 physics 事件。

## 6. CPU 准入、普通修复与运行源码版本

CPU 使用 fake native/events、真实入口函数提取/AST 和 CPU NumPy/Torch。没有导入会创建 Kit 的 demo 执行路径，没有 App/Stage/physics/CUDA 初始化；安装 P 的实际类只留到计费 App 中运行。旧分析10/47依赖按字节复用，未重跑旧35/99、fake240、floating J、空间120或Phase B套件。

| 本轮准入证据 | 结果与范围 |
|---|---|
| `R/cpu_core_04.json/.txt` | 15方法/13子例 PASS；原方法调用、输入副本、三目标两hold、phase/首错/封存/重入/并发/晚到闩等 CPU 检查 |
| `R/cpu_entry_02.json/.txt` | 7方法/36子例 PASS；源 settings/加载顺序/单PLAY/冻结身份/关闭接线 |
| `R/cpu_entry_03.json/.txt` | 1方法增量 PASS；即使单次 update 返回时已有 stop_request，仍检查 PLAY 墙钟超限 |
| `R/cpu_supervisor_02.json/.txt` | 10方法/37子例 PASS；真实监督 gate、共享预算、原始 protocol/clock、natural closeout 与字段缺失 |

准入汇总为33个方法、86个子例，含上述一次增量，不能说最终入口重跑了全部旧方法。早期核心 CPU 曾因 case_id 重复关键字序列化报 TypeError，修正后通过；冻结准备首次因绝对/相对路径映射 KeyError 在 prepare/App 前停止，统一路径后通过。另一次临时只读终端打印因 GBK 无法编码 Unicode 失败，改为 `-X utf8` 后完成；这些均未创建额外 App，不能当作物理恢复或消费证据。中间 CPU 输出保留。

真实 App 冻结的三个实现文件 SHA256：

- core：`a62f099d766d502f387ef9d10e04a4e35ecda95c57f7e02ab8d57f6dccee6ba1`；
- entry：`28fa4518f94e31cec192dd735d05af5698abd4186d26ed0fcbf6d486d0bbc8e8`；
- supervisor：`bf18a9a6fba91dfdbf38edff719eba781996345f15fba06285e63479844a9ccc`。

离线首错分段修复：c1 尚未冻结 `_initial_post` 时，初始化上界应取 seal 时的 post，不能继续跟随 seal 后 post；初始化预算门也应看互斥的 initialization_completed，避免把 drain 算入初始化。原运行 source/test 先按字节保存到 `R/runtime_input_at_attempt_01/`，快照 hash 与原 preflight/CPU04 一致；原 preflight/result/journal/exit 不改。当前 core SHA256 为 `b0437b91845b8254fb73aaf975a2745715170c6a9666ff37ba9833778a115721`，test 为 `1f9345277a71ba5d8f4134871acc54b15b7982e4358872be6d30e6b68b143cb7`。

`R/post_runtime_counting_01.json/.txt` 的 **2方法/3子例 PASS** 包含一个新增方法和一个直接受影响的原预算方法，验证 c1 前 pending seal、init4/drain4 分立以及真实超额计数仍保留。它不与准入33方法重复累加。该 runner 首次也因预检路径键格式在测试前 KeyError，保留错误文件，修正新 runner 后完成检查。生产修改仅上述两处统计/预算逻辑；不改变 GPU700 首错、物理结果、阈值、停止分类或 D1 禁止，也未被真实 App 重验。

## 7. 实际执行命令

以下工作目录均为 `E:\Project\IsaacLab_HARL`。针对性 CPU 准入实际命令：

```powershell
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -B logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/run_core_cpu.py 04
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/run_entry_cpu.py 02
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/run_entry_cpu.py 03 test_play_update_overrun_with_stop_request_still_aborts_budget
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/run_poisson_supervisor_cpu.py --label cpu_supervisor_02
```

CPU 文件准备与唯一实际监督启动：

```powershell
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/prepare_reference_inputs.py R1
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B scripts/environments/supervise_cr12_carrier_poisson_reference.py --attempt 1
```

真实停止之后的限定 CPU 计数修复检查：

```powershell
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -B logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/run_post_runtime_counting_cpu.py
```

prepare 只进行文件/CPU 冻结，不创建 App。监督实际子命令是指定环境的 `python -u -X utf8 -B scripts/environments/run_cr12_carrier_poisson_reference.py`，带 `--case-id R1 --device cpu --enable_cameras --info --mobile-startup-diagnostics`，output/preflight 指向 `L/attempt_01`；`--kit_args` 使用该 attempt private_config、窗口 x/y=64、1440×900、scaleToMonitor=false、dpiScaleOverride=1、maximized=false。入口通过既有 Windows 启动组件追加 `--/app/vulkan=false`，actual D3D12 已核实。完整实际 argv/环境覆盖保存在 command/supervisor_result，不将 CPU tensor CLI 当作 CPU dynamics 请求。

这些命令是已发生操作的记录；冻结账本已有有效 STOP，不是下一次 App 授权，不能直接重跑已有 attempt。

## 8. 保护、可审阅范围与唯一下步建议

复用18组直接保护清单及前轮来源/资源 hash，核对旧资产、生产源码、installed、旧 raw/报告/预算。真实 user.config 的 hash/size/mtime 保持，运行只写 task-private 副本。运行结束时监督确认共同执行输入未变；离线计数修复有单独的运行前字节快照和变更说明，不能再将当前 core/test 冒称运行时字节。导航不在执行冻结输入内。

最终定向保护、原 raw 保持、HEAD/index、局部导航反向还原与新链接检查见 `R/delivery_checks.json`。日志及 repro 受现有 `logs/` 忽略规则影响，**本机可取，未提交，新的 checkout 不自动包含**；未改忽略规则或打包全部历史。

唯一后续建议是另立只读诊断范围，围绕本次保存日志与当前安装源码核对 **首次 PLAY、原 tensor start 之前 GPU700 的前置链**，先确定可区分的证据与假设。当前不能唯一归因驱动/配置/beam，也不能把此故障改称可随意重跑的工程接线问题。本轮到此停止；不自动删场景、切 CPU dynamics、改异步频率/solver、增加 warmup/观察步、升级环境、启动恢复/D1 或接回 CR12。

## 辅助证据对应表

以下链接均相对本报告，机器可读数据保留原始形成时内容。

| 结论/检查项 | 文件位置 | 关键字段或定位 | 用途与限制 |
|---|---|---|---|
| 前轮接受依据 | [来源审计与差异方案](CR12_CARRIER_REFERENCE_EXAMPLE_AND_DIFFERENTIAL_PROBE_PLAN.md) | R0/R1/C、原10/47 | 来源/CPU前提，非本机正对照 |
| 运行首错与配置 | [result.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/attempt_01/result.json) | reference_configuration、sealed_probe、runtime | 原生首错；原分段重叠保留 |
| 不可变封存包 | [probe_result.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/attempt_01/probe_result.json) | 首错时pre1/post0、target0 | 清理前证据，非成功包 |
| 真实事件顺序 | [probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/attempt_01/probe_trace.jsonl) | seq4/5/6/10/11/20 | 公开事件、晚到闩、STOPPED分离 |
| 首个可见错误 | [console.log](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/attempt_01/console.log) | line10185，GPU700 | 原错误及关闭上下文，非唯一成因 |
| 所属退出与gate | [supervisor_result.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/attempt_01/supervisor_result.json) | exit0/0/1、41身份、qualified_case=false | 进程证据不替代物理通过 |
| 输入与预算 | [preflight.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/attempt_01/preflight.json)、[app_ledger.jsonl](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/app_ledger.jsonl) | common hashes、1/3、case R1 | 保留运行时版本与已消费额度 |
| CPU准入 | [core04](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/cpu_core_04.json)、[entry02](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/cpu_entry_02.json)、[entry03](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/cpu_entry_03.json)、[supervisor02](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/cpu_supervisor_02.json) | 方法/子例/source hash | CPU/fake，不是物理证据 |
| 离线重建 | [runtime_offline_review.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/runtime_offline_review.json) | exclusive_final_event_counts、raw_sha256 | init0/measurement0/drain1解释，原raw不改 |
| 计数修复与运行字节 | [post_runtime_counting_01.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/post_runtime_counting_01.json)、[运行core快照](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/runtime_input_at_attempt_01/_cr12_carrier_reference_runtime.py) | 两处diff、2方法/3子例、快照hash | 仅离线/CPU，修复后未开App |
| 最终保护交付 | [delivery_checks.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_poisson_reference/repro/delivery_checks.json) | 定向hash、导航/工作区检查 | 本轮范围保护，不做全历史验收 |
