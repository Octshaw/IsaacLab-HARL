# CR12 Native Root Motion：单机移动后扫描实施与有界验证

日期：2026-10-10（本机 Asia/Shanghai）。本轮方案 A 已实施，**71 个针对性 CPU 测试方法 / 112 个 subtests、21 份 Python 语法检查通过；第一次真实 App 在构造阶段崩溃，完整移动—扫描闭环未完成**。本轮结果待 GPT/用户审阅，未自行标记 GPT REVIEW PASS。

实际故障为 D3D12 创建 **120×0** 原生窗口、swapchain 初始化失败，随后 `0xC0000005` access violation。未出现 `app_ready`，没有构造 CR12/Host、形成 claim 或执行业务 physics。**A 原生移动机制仍为 NOT RUN / UNKNOWN，不是已经测得 fixed-root 运动失败。** 不能据此回答现有 fixed 资产一定能或一定不能完成任务，也没有依据转入方案 B。

监督器原始分类为 `CR12_NATIVE_ROOT_MOVE_AND_SCAN_FAIL`。已使用 **1/2 次新 App 额度**；剩余一次只允许有明确工程依据的局部修复，本轮未发现可据以重试的参数接线错误，故未创建 attempt_02，未盲目重复启动。原始 FAIL、非零退出码及中断时的 `result.json` 全部保留。

## 1. 范围、仓库与输入保护

仓库 `E:\Project\IsaacLab_HARL`；解释器 `C:\isaacenvs\isaac45_harl\python.exe`，通过 `D:\miniconda3\Scripts\conda.exe run` 调用。当前实际 branch=`main`，HEAD=`b8c04d87db4eb720e845b4ebe794761f44d59ea5`；开始时 index 为空，已有 68 条 dirty/untracked 状态，未要求工作区清理或提交。

下文缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`L=source/isaaclab/isaaclab/assets/articulation/`，`I=C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/`；`R=logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/`，`O=logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_01/`。命令均以仓库根为工作目录。

已读适用 AGENTS、TASK_PROGRESS、REPORT_INDEX、前置无轮式审计及本轮调用的当前源码。开始记录 52 个明确输入，包含原 **29 份 CR12 资产**。启动前冻结 179 个仓库文件及 18 个安装文件：其中包含保守保护的 canonical assignment 源码族和审计用源码，**不代表这 197 个文件全部在真实 App 中加载或执行**，也未进行历史目录库存。

本轮改变 6 个既有生产文件，新增 6 个生产/监督文件和 9 个测试文件；详见下一节。Camera、Host、单视点入口在开始时已经 dirty，不能把它们相对 HEAD 的所有差异归为本轮。历史录像、L1–L3、旧报告和其他用户修改保持。原 29 份资产、installed 源码、authority/schema/reward 输入未改变；真实 user.config 的 hash、大小和 mtime 均保持。监督在运行结束时确认全部冻结输入未变。最后仅局部更新本报告及两个导航文件，未大幅重写 TASK_PROGRESS。

Phase B 仍为 COMPLETE / GPT REVIEW PASS / CLOSED；已接受固定执行及 L1/L2 保持；L3 核心学习事务已被用户接受，原监督 exit1、整体 PARTIAL 和离线 31/31 历史不回写。无 Git add/commit/tag/push/reset/restore/clean，无资产修改、安装修改、数据清理或 checkpoint 操作。

## 2. 实际实现与默认行为保护

| 文件 | 本轮作用 |
|---|---|
| `E/_cr12_mobile_base_profile.py`（新） | 精确类型/值匹配的私有 M1/N1 profile，唯一轨迹、目标规则、阈值、预算；无运行时可调路线候选 |
| `E/_cr12_mobile_base.py`（新） | SE(2)、COM/link 转换、冻结 FK 目标、完整区间扫掠、可辨识窗口、121 样本停车监测及 CPU preflight |
| `E/_cr12_mobile_native.py`（新） | 独立 native getters、原生映射、唯一 pose setter、同步和 clock 核对、FK/Jacobian/速度/增量/加速度检查；失败即 poison |
| `E/_cr12_mobile_execution.py`（新） | 同 binding 的 PRECLAIM→NAV→BASE_HOLD→ARM 接线、Camera OFF/render 边界检查、紧凑 native JSONL 与失败诊断 |
| `E/run_cr12_mobile_base_scan.py`（新） | 一个合法 proposal、canonical facade continuation、M1/N1 terminal 43 维审计、原 C/receipt/retirement/ACK 收口 |
| `E/supervise_cr12_mobile_base_scan.py`（新） | 固定任务根/互斥与两次进程额度、输入冻结、私有配置、Windows owned Job、180/1800 秒、A–E 分层数值判据 |
| `E/_cr12_lifecycle_host.py` | 显式 mobile M1/N1 360 transitions / 1 request；claim 后延迟原 runner；唯一 physics dispatcher；3132 admission；partial 和已生效绑定诊断 |
| `E/_cr12_scan_executor.py` | mobile transport 使用原 CommandIntegrator/关节驱动保持 q；停车后恢复原 DLS/PoseMonitor；没有新增 step/reset 所有者 |
| `E/_cr12_runtime_support.py` | `_check_frames(..., mobile_guard=None)` 显式分派；旧 fixed-root 漂移门及固定局部 frame 门保持 |
| `E/_cr12_camera_capture.py` | 默认关闭的 `mobile_single_request`；只有 integration=True、quota=1、严格 bool flag 才进入本例；保持 receipt 退役和 fresh 条件 |
| `E/run_cr12_single_view_capture.py` | 仅精确 mobile case 的原 Camera 初始化传入上述 flag |
| `T/assignment_cr12_execution_adapter.py` | 尺度表仅增加 `mobile_m1n1:(1,1,1)`；原 bind/report/ACK/retire 方法未改 |

测试位于 `Q/test_cr12_mobile_native.py` 及 `Q/test_cr12_mobile_base_{math,profile,host,failure,entry,supervisor,camera,executor}.py`。

默认 `mobile_control=None`。旧 fixed translation/rotation 漂移 `1e-4` 拒绝保持；固定局部 frame `1e-5` 门在两种模式均保留。原 normal M1/N2 320/2、cancel 480/3、dual/eval M2/N4 420/2、shared M2/N1 1120 及旧 1812 reserve 不变。Camera 旧 integration quotas 2/3/4/16、legacy 1/2 保持；移动单请求采用原 integration 的严格 `source_time > ON`，没有改成相等也通过。

MRTA 动作仍只有 task ID，未加入 base goal。domain/facade/resolver/authority/schema/reward 未修改。没有 HAPPO 网络、collector、optimizer 或学习；mobile 保持原无 learner 的零 reward 接口。

## 3. 唯一路线、运输姿态、目标与预算

显式 profile 为 `cr12_native_root_move_scan_m1n1_v1`。B0=`(0,0,0.053,0)`，B1=`(0.3,0,0.053,π/12)`，位置单位米、yaw 单位弧度。五次时间律 `s=10u³−15u⁴+6u⁵, u=t/6`；`dt=1/120 s`，参考 NAV 共 720 ticks。q_transport 六轴全零，允许实际邻域每轴 ±0.1°；通过原 position/velocity target、原积分器和原 trust anchor 保持，不写 joint state，不重新居中。

| 量 | 工程上限 | 唯一参考解析极值 |
|---|---:|---:|
| 平移速度 m/s | 0.1 | 0.09375 |
| 平移加速度 m/s² | 0.1 | 0.0481125224 |
| yaw 速度 rad/s | 0.15 | 0.0818123087 |
| yaw 加速度 rad/s² | 0.3 | 0.0419860964 |

这些不是硬件标定参数；平移同时转向只是本例 SE(2) 抽象，不宣称全向底盘或轮式动力学。

`q_goal=(0,0.5,-0.5,0,0.5,0)deg`，只用于构造世界目标；并非直接替代原 Scanner 控制器。由原 fixed_lift0 URDF FK 和原 `T_ES` 生成 `T_WV=T_WB(B1)·FK_link6(q_goal)·T_ES`；不会重复加入已合并升降/base_link/Scanner 固定偏移。冻结矩阵（展示取小数，hash 使用完整 float64）为：

```text
[-0.865999396754 -0.499973992969  0.008429186012  0.447688039774]
[ 0.500006968563 -0.866018435222  0.002258593585 -0.115718536072]
[ 0.006170592427  0.006170592427  0.999961923064  2.887966378066]
[ 0               0               0               1             ]
```

row-major little-endian float64 SHA256=`086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b`；plan ID=`cr12_native_root_move_scan_m1n1_v1:` 加此 hash。该目标在 App 前冻结；Host 若初始化成功，只在 claim 前接入该矩阵，旧 home/delta 不覆盖最终任务。整个 claim 使用同一目标和 binding，移动只改变 `T_BV=inverse(T_WB_actual)·T_WV`。

| 时间/资源 | 冻结分配 |
|---|---|
| App/树墙钟 | constructor≤180 s，全部所属进程≤1800 s；任务最多 2 次实际启动，构造失败也记账 |
| 业务 | D=12，完整 transitions≤360，含失败 partial 的业务 physics≤4320；warm2 单列，总≤4322 |
| NAV | 唯一参考720 ticks，准入上界1200；前120 ticks包含机制窗口，不额外跑 demo |
| BASE_HOLD | tick720 的实测边界作为样本1，再推进120个真实tick，至840得到121样本/1秒；root写入止于720 |
| 原扫描与收尾 | reserve1800 已包含原 arm monitor≤960、采集/OFF要求；另块尾12，未重复加960 |
| claim 准入 | `1200+120+1800+12=3132` ticks；旧 fixed 1812不变 |
| Camera | 一个设备/product、最多一个 request；原 capture/OFF 墙钟 watchdog 不放宽，runner 只在840停车确认后创建 |

前120 tick参考累积平移0.0106481481 m、转角0.00929226222 rad；通过窗口至少实测0.00964814815 m及0.00729226222 rad，均显著大于 `4×5e-6` 分辨界。每 tick 原安全门照常执行；明确故障不等待窗口结束。CPU 窗口正例只是参考数学，真实窗口本轮未进入。

## 4. Native 接口、frame、速度与同步审计

已安装 Isaac Sim 4.5.0 / Kit 106.5.0；`I/extsPhysics/omni.physics.tensors/config/extension.toml` 的 tensor 扩展为106.5.7，不能与产品版本混称。选择唯一写入路径 `Articulation.write_root_link_pose_to_sim`，保留 fixed 拓扑；没有调用 root velocity setter。

`L/articulation.py:344–370` 接收 world/simulation frame 的 **link pose、WXYZ**，先更新命令缓存，再转换 XYZW 调用 native `set_root_transforms`。这是状态 setter，不是 kinematic target，不承诺由位姿差生成速度，也不证明 CCD/接触推动。native `get_root_transforms/get_link_transforms` 独立读回后与 root/body/FK 交叉比较，不返回 writer 刚写的缓存当 actual。

`L/articulation_data.py:366–398,430–466` 与 tensor `impl/api.py:2123–2142` 给出 native root/link velocity 为 world COM twist、COM为link-local pose。使用 `v_link=v_COM−ω×(R_WL·c_L)`。瞬时轨迹速度、相邻实测位姿差/dt 的区间平均速度、COM速度和link原点速度分别记录；没有混为同一个量。

八个 getter：root transforms/velocities、link transforms/velocities、COM、DOF positions/velocities、Jacobian。`get_coms` 在安装 `api.py:2142` 用 device=-1，返回 CPU；其余七个使用 view frontend，此 profile 期望 cuda:0。全部严格核对 float32、shape、有限值、设备和复制边界。该逐接口设备区别在 App 前修正，未通过放宽全部设备断言应付失败。

`SimulationView.update_articulations_kinematic` 在 `impl/api.py:419–433` 只同步当前关节/link状态，不调用 step；每次读取前执行，前后检查 physics clock 不变，明确 False 拒绝、正常 None允许。Host 是唯一 physics dispatcher：原关节 proposal/commit→physics外一次root写入→一次sim.step→robot.update及原guard→native同步/getters→geometry/frame→相应render/Fabric Camera检查。无隐藏补步、reset、USD world anchor/父Xform 写入或手动 Camera 位姿补偿。

每次 native 读回保持同一 articulation/view、7 bodies、6 revolute、10 colliders、fixed Jacobian布局、body/joint/index与collider归属；不能删除断言容忍意外拓扑。全部link对照实测base+原FK，Jacobian对照世界COM参考点，link twist对照base twist加actual dq贡献。源码中的 fixed teleport 测试、floating velocity测试和多实例一致性测试都不足以证明本任务的连续fixed-root pose-only运动。

冻结数值门：root/body `1e-5 m/rad`，FK `1e-4 m/rad`，Jacobian最大差及瞬时twist差 `1e-4`；base轨迹误差 `0.0005 m / 0.001 rad`。FD与瞬时native link速度差限 `0.0017 m/s / 0.0025 rad/s`，依据两个端点各 `5e-6` 的读回界除dt，加半步最大参考加速度并向上取整，**不是把0.5 mm tracking误差除dt**。

另独立核实每dt实际位移/转角≤速度上限×dt+两个pose量化界，native link速度≤工程上限+`5e-6`，相邻native速度差/dt≤加速度上限+`0.0012`（两个端点速度界各`5e-6`除dt）。NAV/停车/arm均检查底盘量；机械臂link不错误套用底盘限速。停车速度门仍为线/角各`1e-4`，未放宽。所有数值在真实启动前冻结，未观察FAIL后调参。

## 5. 运输、原 Scanner 控制与生命周期接线

首次 canonical resolver 提交真实 claim 后，执行器才开始 NAV。NAV/BASE_HOLD 保持 q_transport，允许原 PD/积分器产生小的非零dq_cmd修正；保留原关节限制、速度/步长、contact freshness/forbidden-force和几何门。此阶段不调用 DLS 保持旧 Scanner 世界位姿，不启动 arm monitor 或 capture watchdog，也不通过write_joint_state制造连续性。

tick720停止root写入，继续真实physics下的root读回和运输保持。只有停车121样本通过，才在tick840通过原 `submit_goal` 从当前实测Scanner建立原参考段，重启原局部时钟/PoseMonitor，创建原CaptureRequestRunner。原 Scanner到位阈值、121样本窗口、fresh数据、独立OFF、custody及receipt成功门保持。

NAV沿用 adapter `pending=None` 的合法 continuation，C/R/U/F 均不产生，不伪造safe-release witness。正常完成须经原authority C→receipt→retirement→old terminal/43维canonical sidecar/history→facade copy/ACK→pending0。CPU正例使用真实canonical类型并验证此接线，**physics及Camera事件为fake，不是PhysX验收**。

未支持的故障保留已生效状态：在合法post-claim窗口先记录只读publication，预算拒绝不回滚；partial真实tick计入业务总量；原错保持primary，诊断错仅secondary；cached binding不能冒充失败后的current authority。日志分别保留control是否已begin与adapter的真实已提交binding。没有新增R/F/recovered、owner清空或失败退役语义。

`mobile_control.phase` 在激活后保持 `ARM_POSITIONING`，后续实际扫描阶段由原 runner/request FSM 记录；报告和监督不把它解读为已新增完整CAPTURE/OFF状态机。预计路径弧长0.3 m与actual逐步轨迹长度分列，失败tick已有native读回的位移也只计一次。

## 6. 扫掠、安全准入与证据限度

新预检覆盖720个完整时间区间、10个原collision shape。使用local OBJ bounds，经关节杠杆界覆盖每轴±0.1°运输邻域；再加入原contact offset0.002 m、base位置0.0005 m、姿态0.001 rad、旋转中点弦界及离散区间覆盖。不是仅比较相邻端点；薄墙负例会被拒绝。逐tick sweep复用同一冻结范围，并从当前实际root/q验证，偏离包络即停。

CPU结果：最大区间膨胀0.0209132648 m；保守arm-ground下界1.23464518 m；32个禁止self pairs、13个same/adjacent豁免，运输self最小分离界0.0114256383 m。环境enclosure范围约`[-0.530869,-0.555614,-0.004335]`至`[0.924204,0.555614,3.293721]`，包含贴地底盘；**agv的3个shape仅按原允许ground接触豁免，没有宣称agv地面间隙PASS**。原arm-ground和禁止pair门继续执行。

另做721个名义导航边界的原AABB检查；停车后小角度Scanner目标用原控制数学及ideal actuator进行名义预检，600ticks/121稳定样本到达，1800次原AABB检查，末位置/姿态误差约`5.2182e-5 m / 5.7905e-5 rad`。这是CPU可行性检查，不能替代真实驱动、接触或Camera。

本例仅自由场景/地面，未加载蒙皮或新障碍；enclosure不等于独立测量的cooked mesh距离，不证明最终蒙皮场景穿行或接触推动。真实actual几何计划从刷新native body pose与local bounds计算；本轮构造失败，尚无此类真实移动记录。

## 7. CPU 验证、工程修复与精确计数

| 最终证据 | 方法 / subtests | 性质及覆盖 |
|---|---:|---|
| `R/cpu_math_profile_host_03/summary.json` | 32 / 33 | 数学/profile22、canonical+fake物理Host1、预算/partial失败2、指定旧默认回归7；顺序、target、720+120、唯一C/43维/ACK |
| `R/cpu_native_summary_05.json` | 14 / 27 | native模拟读回/真实适配代码与AST；未动/anchor拉回/滞后、COM/frame/dtype/device、同步clock、速度/增量/加速度正反例 |
| `R/cpu_mobile_camera_executor_01.json` | 5 / 16 | fake Camera严格单request/fresh；真实积分器及NAV/HOLD分支；失败位移只计一次 |
| `R/cpu_entry_supervisor_02/summary.json` | 20 / 36 | entry8、supervisor12；额度、分层、partial保留、数值raw负例、terminal schema、退出与原错保留 |
| 合计（去重） | **71 / 112** | 64个新方法及7个指定旧默认方法；不计历史27项，不把重复复跑加总 |

21份新增/修改Python文件 `py_compile` 通过，见 `R/cpu_syntax_final.json`。未跑Phase B全套或旧CR12完整资格验收。

保留的工程过程：初次baseline命令误用不存在的transaction文件名，纠正为实际`assignment_lifecycle_transaction_runtime.py`后、任何生产修改前重新记录成功；native02的测试夹具缺新`actual_navigation_path_length_m`字段，补夹具后通过；native设备检查改为COM/其他getter分别核验；math/profile/Host01的23方法本身通过，但测试期间Host最后编辑造成hash窗口不一致，原整体FAIL保留，后续02/03只重测受影响Host和指定默认/失败路径，复用字节未变的数学证据；新增监督测试曾误用旧helper harmless-audio计数字段，改测试为实际`count`；Camera/executor首次glob额外匹配本轮entry7方法，保留日志，改精确两模块复跑并不重复计数。最终所有准入证据均按当前相关源码hash组合验证。

App前最后补强了实测速度/增量/加速度及独立A/B/E监督判断、partial/预算失败诊断。未修改冻结路线、资产、物理参数或原Scanner/receipt条件。这些是App前修正，**没有真实运行后的物理阈值调优或第二次App修复**。

## 8. 实际命令、启动配置与唯一 App

实际CPU验证、冻结及受控启动命令（工作目录均为仓库根；以下统一路径分隔符，精确argv保留在各summary及command.json）：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/cpu_math_profile_host_02/run.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/cpu_math_profile_host_03/run.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -I -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_mobile_native.py -v
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -I -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/run_mobile_camera_executor_cpu.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/run_entry_supervisor_cpu_02.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/build_mobile_preflight.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_mobile_base_scan.py --prepare --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_mobile_base_scan.py --run --attempt 1
```

数学/profile首次01使用历史inline命令 `$cpuRunner | & 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B -`；here-string显式加载 `test_cr12_mobile_base_math`、`test_cr12_mobile_base_profile`、`test_cr12_mobile_base_host`，计数subtests，再调用`run_mobile_preflight()`与前后hash核对。该inline脚本未另存run.py，保留summary的loader/interpreter_args、测试ID和tests.log；不以不存在的脚本冒充历史命令。02/03的受影响复核脚本已落盘，原数学/profile字节证据明确复用。

上述最后两条prepare、run由root执行，子agent未启动App。prepare只生成私有配置及preflight；run才创建计费进程。输入冻结SHA256（repro版本）=`e439b241abedb6156b76d37019698b00ae47ec41b7e54e2d1d6d50fb91c93b2c`，attempt版本另包含私有配置hash。

监督实际创建的子命令如下（`PYTHONUTF8=1`等子环境记录在command.json，因此目标实际utf8_mode=1）：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -u scripts/environments/run_cr12_mobile_base_scan.py `
  --usd-path 'E:\Project\IsaacLab_HARL\source\isaaclab_tasks\isaaclab_tasks\direct\scan_mobile_manipulator\assets\rokeaCR12\derived\fixed_lift0_v1\usd\cr12_fixed_lift0.usd' `
  --output-dir 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261010_cr12_native_root_move_scan\attempt_01' `
  --device cuda:0 --external-forces-every-iteration on --enable_cameras --info `
  --integration-case cr12_native_root_move_scan_m1n1_v1 `
  --mobile-preflight 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261010_cr12_native_root_move_scan\attempt_01\preflight.json' `
  --gui-startup-diagnostics `
  '--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false'
```

旧Windows准备层实际追加`--/app/vulkan=false`，D3D12；AppLauncher创建参数为width1440/height900。六个已接受window candidate token均在最终Kit参数中。私有配置从真实用户配置字节复制，仅改persistent width/height/maximized为1440/900/false，其余值相同；真实源SHA256=`9b3b72015f7e8ca7a74ad179a81329bc3f00966862dd0ce8f831831a12dea625`未变。未切换headless/Vulkan，未做驱动、DPI或全局显示试验。

失败后只读对照旧成功 `logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/`：startup manifest、子环境和starting Kit argv相同；最终25个真正`--/`设置项在仅归一化private路径后顺序相同，六个candidate token各出现一次。两次启动前私有配置hash同为`8bfc571cb3a4501897f2b2bf9f4a40e53862d5eadca77326c91bd32013f70468`；旧成功运行后的配置写回不能冒充它启动前的输入。当前日志确实加载本attempt的私有配置，因此没有“新入口漏传已接受窗口参数”的证据；唯一根因仍UNKNOWN。

实际时间为2026-10-10 23:16:42.980至23:16:51.256，完整所属树 **8.281秒**。constructor_begin出现在监督elapsed3.172秒；没有constructor返回或app_ready，所以不能给“构造成功用时”。pre-App CUDA准备实际成功，torch=`2.5.1+cu121`、device=cuda:0；这是启动准备，不是策略推理或PhysX移动。

`console.log:3351`：`Created window: width=120,height=0`；`:3919–3921`：D3D12 invalid desc、`createSwapchain failed. Width:120,height:0`、graphics初始化失败；`:3927`：Windows fatal exception access violation。同次Kit日志副本保留。实际新进程目标PID1728，Conda PID19328，owned Job记录10个所属PID，最终remaining=[]、无超时、无强杀、console drain完成、supervisor_errors=[]。

退出分别为：目标3221225477=`0xC0000005`；Conda4294967295=`0xFFFFFFFF`；监督及外层命令exit1。**全所属树已经退出，不等于自然成功exit0。** raw `result.json`仍为RUNNING、failures=[]、diagnostics_complete=false，这是原生崩溃未返回Python最终记录，不表示还有进程运行或检查通过；不得重写该文件为新的假终态。

## 9. A–E 分层结果与实际副作用

| 层 | 本轮真实证据状态 | 解释 |
|---|---|---|
| A native机制/一致性 | **NOT RUN / UNKNOWN** | 未到app_ready；0 root命令、0 native CR12读回，不能判定anchor、速度或FK随动 |
| B 完整导航/停车 | **NOT RUN** | 0 NAV、0 BASE_HOLD，无真实actual路径长度；0.3 m仅预计值，不能填成actual |
| C Scanner/Camera | **NOT RUN** | 无CR12/Camera构造、request、ON/OFF观察或fresh图像；没有伪造PNG/metadata |
| D lifecycle/terminal/ACK | **NOT RUN** | Host/domain未实例化，无claim/C/R/U/F/receipt/retirement/terminal/ACK |
| E 成功自然退出 | **FAIL** | 原生异常及非零退出；所属树回收事实通过，无强杀/超时/遗留PID |
| 整体 | **CR12_NATIVE_ROOT_MOVE_AND_SCAN_FAIL** | 仅实现与CPU准入完成，真实闭环被App构造阻断 |

监督 completion_checks 对尚未执行层统一false是fail-closed汇总，不是“每个机制都实测失败”。本报告按实际stage给出NOT RUN。业务physics=0、warm/setup受控tick=0、完整transition=0、partial=0、业务render=0；App内部图形初始化并非业务render。没有形成任务claim，所以不存在本次运行被伪释放的owner；预期的claim失败保留路径只有CPU负例证据。

原生root motion的高频JSONL、生命周期JSONL及request_01图像均未生成，因对应代码没有进入；只保留已发生的启动日志、冻结数据和预算事实。未从缺失文件推断移动成功或失败。未使用第二次App，不继承旧阶段预算，也不以不同目录绕过本轮额度。

## 10. 已确认、未验证与停止决定

已确认：当前源码实现、精确CPU正反例、冻结输入、实际CLI/私有配置加载、pre-App CUDA准备、120×0窗口与D3D12原生崩溃、实际退出和owned tree已清空。保护检查不等于物理验证。

尚未验证：真实fixed articulation是否接受连续pose-only运动并提供一致速度/link/collider/Jacobian/Camera，真实运输保持、停车、移动后Scanner定位、fresh/OFF及同claim C/receipt全链；原生故障唯一根因仍UNKNOWN。历史窗口候选成功不是其永久可靠性或120×0唯一根因已解决的证明。

本轮没有发现缺失窗口token、未加载私有配置或本轮数值参数接线错误可支撑第二次局部修复；因此按“第二次仅用于有明确工程依据的局部修复”边界停止。未放宽阈值、修改路线、尝试velocity注入、解除world joint或转入carrier。状态为 **实施/CPU完成，真实运行在启动阶段受阻**，不是完整PASS，也不是fixed-root运动机制的否定结论。

## 11. 下一步最小建议

先单独审阅本次已接受窗口候选仍产生120×0的启动事实，明确允许的最小启动诊断/修复范围；获得可验证的局部原因后，再决定是否使用本轮尚未使用但受条件约束的一次额度及新attempt/private配置。当前原attempt及路线/目标/安全门保持。本报告不请求盲重试，也不自动实施新窗口/DPI/驱动候选。

若之后能够启动，应从这条同claim的正式NAV前120tick机制窗口继续资格判别；只有真实native状态矛盾证明方案A候选不成立，才有依据进一步讨论方案B究竟需解决的固定锚点/速度/拓扑问题。本次启动失败没有提供这种物理依据。不自动进入方案B、蒙皮、双机、学习、checkpoint或一般故障恢复。

## 辅助证据对应表

以下logs受现有忽略规则影响，**是本机保留证据，不暗示新checkout自带**；未修改ignore或提交证据。

| 结论/检查项 | 文件位置 | 关键字段/定位 | 用途与限制 |
|---|---|---|---|
| 前置已接受方案 | [无轮式审计与最小方案](CR12_WHEELLESS_MOBILE_BASE_FEASIBILITY_AND_MINIMAL_INTEGRATION_PLAN.md) | 原CONDITIONAL GO和27项 | 历史设计证据，原文保持 |
| 本轮开始状态 | [inputs_before](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/inputs_before.json) | branch/head/index/status、52/29 | 不代表干净工作区 |
| 最终运行输入 | [attempt preflight](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_01/preflight.json) | direct/installed hash、profile、CPU组合 | 保守保护集合不是运行模块清单 |
| 路线/扫掠 | [path preflight](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/path_preflight_01.json) | 720 intervals、margin、target、physics=false | 纯CPU |
| Host/默认/失败CPU | [CPU math/profile/Host03](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/cpu_math_profile_host_03/summary.json) | 32/33、复用与实际重测分开 | canonical + fake physics |
| Native CPU | [native05](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/cpu_native_summary_05.json) | 14/27、hash、原01–04保留 | synthetic native，无PhysX资格 |
| Camera/executor CPU | [Camera/executor](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/cpu_mobile_camera_executor_01.json) | 5/16、精确_02日志 | fake事件/physics，真实原控制代码 |
| 入口/监督CPU | [outer02](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/cpu_entry_supervisor_02/summary.json) | 20/36 | 分层数值/额度/退出负例 |
| 实际命令/配置 | [command](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_01/command.json)、[配置摘要](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_01/source_private_config_summary.json) | argv、overrides、仅3值变更 | 实际加载见console |
| 原始崩溃及计数 | [console](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_01/console.log)、[原result](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_01/result.json) | 3351/3919–3927、0ticks、RUNNING中断 | 不覆盖崩溃中断记录 |
| 进程与总结果 | [supervisor result](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_01/supervisor_result.json) | 8.281s、exit、budget_after1/2、remaining[] | 整体FAIL；A–D未执行 |
| 收口保护核对 | [closeout audit](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/closeout_audit.json) | 29资产、installed、HEAD/index及允许文档变化 | 只读hash/链接核对，非追加App |

