# S1 / M2-B-R6-R3 · 自动化任务执行准备与剩余任务对恢复

2026-11-25。合法视点 CSV 现可在当前 Layout-B / CR12 场景离线生成主执行方案。r0/t0 的新方案已完成真实 mounted 扫描，独立重建 307,200 个 WORLD 点。r2/t3 的一次实际 A2 在提交前停止，最终保存的是随后自动准备的 CPU 方案。自然入口可加载全部四任务和六条许可边；实际 nearest 首轮之后，r0/t3→t0 的现有直线路线在工件几何复核中受阻。完整自然四任务完成仍待验证。

[离线准备工具](../../../../../../../../scripts/environments/prepare_cr12_execution_domain.py) · [新版自然输入](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/prepared_input.json) · [最终 Execution Map](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/prepared_execution.json) · [十二对证据盘点](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/prepared_pair_inventory.json) · [参考排程](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/prepared_reference_schedule.json)

## 从 CSV 到执行方案

| 环节 | 实际使用的实现及变化 |
|---|---|
| 视点与配准 | 原 `generate_mesh_viewpoint_csv.py` 已产出候选，本轮直接加载 CSV。原 `load_taskset_csv`、`derive_imaging_execution_targets` 读取任务姿态、注册和冻结外参，分别输出 Camera WORLD、Scanner WORLD。用原 mesh 射线核查中心光轴的首交及有效量程，作为离线诊断。 |
| Station 与运动学 | 扩展原 `analyze_cr12_surface_domain.stations` 的角度、前伸与横向参数。从 EE 目标及相机观测方向生成站位。原 `TaskJointArcReference` 的两个种子、FK、关节限位和原目标容差负责终姿运动学。 |
| 几何与驱动 | 复用 M1 的路线初筛、实际 URDF、完整蒙皮及支架、部件几何和 C1 静载工具。按每台机器人初站、工件和停放同伴作独立路线筛查，同一站位的 IK/FK 和重力矩共享。超过现有 maxForce 或静态补偿需要超过原 35 mrad 的具体构型跳过。受载估计的用途是离线筛选；实际 PhysX 力矩与饱和状态为 UNKNOWN。 |
| 选择与回放 | 在有限候选批次中按最大预测关节偏置排序，相等时保持生成顺序。随后复用原路线编译器、几何消费者、ActualStartReference、A2 双目标和 PoseMonitor。通过抽样几何、首站路线和理想反馈到位后停止该 Pair 的搜索。每条边只输出一个主方案。抽样间隙未作连续碰撞证明。 |
| 路线、离站与接入 | 输出路线目标摘要、测量步数、成本、实际 A2 轨迹和 endpoint seed。可由同一命令从轨迹选出非零离站 waypoint，再经原 A2 及运输包络复核。准备文件由实际 Layout-B loader 编译。自然运行从当期实测 Carrier 另行编译接续路线。 |
| 历史工具的范围 | M1/N50 的恢复与多任务脚本原先带固定任务、路径和试验目录；R6 的 N4 组装、r0/t3 恢复与参考排程还需要人工串联。新入口复用其中的数值函数，可传入当前 scene、任意合法任务行数与搜索配置。历史 N4/N50 选择继续按原身份加载。 |

[视点输入与配准](../../../../../../../../scripts/environments/_cr12_scan_task_input.py) · [站位生成及几何](../../../../../../../../scripts/environments/analyze_cr12_surface_domain.py) · [首路和 A2](../../../../../../../../scripts/environments/analyze_cr12_surface_schedule.py) · [参考调度与几何](../../../../../../../../scripts/environments/review_cr12_surface_schedule.py) · [N50 历史准备](M3_N50_MULTI_TASK_EXECUTION_CPU_PREPARATION_REPORT.md) · [测量模型历史](M3_N50_M2_B_R5_SCANNER_MEASUREMENT_MODEL_AND_VIEWPOINT_CONSISTENCY_REPORT.md)

### 可运行的离线命令

在仓库根目录以 PowerShell 运行。以下五行 CSV 的命令已经实际执行。输出目录中 `scene.json`、`viewpoints.csv`、`execution.json` 共同组成可加载的场景与任务映射，`preparation.json` 保存逐任务证据、拒绝原因和用时。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONPATH="$PWD/scripts/environments;$PWD/source/isaaclab_tasks/test;$PWD/source/isaaclab_tasks;$PWD/source/isaaclab"
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 scripts/environments/prepare_cr12_execution_domain.py source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/configs/viewpoints/cr12_skin_s1_examples_v1.csv --output logs/scan_assignment/20261125_m3n4_r6_r3/release_examples --cache logs/scan_assignment/20261125_m3n4_r6_r3/release_library
```

省略 `--pair` 时处理 CSV 的全部机器人×任务。用正式 N4 CSV、`--pair 0 0 --pair 2 3`、`--departures`、下列 `--search` 和 `--exclude` 文件，统一命令已复算最终两条变动边；station、endpoint seed 和 departure waypoint 均与正式配置逐值相等。排除记录含 robot、WORLD 目标哈希、站位、关节解及真实失败来源。它只在离线开发时跳过已失败的具体构型。[搜索参数](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/prepared_recovery_search.json) · [失败构型](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/prepared_excluded_configurations.json) · [两条边的自动输出](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/release_pairs/execution.json) · [自动离站输出](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/release_pairs/departure_waypoints.json)

方案库按完整 WORLD 目标、实际文件哈希、安装/工件、场景初站、规划策略、驱动、初始关节状态及搜索参数匹配。IK 缓存另按模型、求解器、目标及站位区分，可跨机器人或初站复用。读取 Pair 主方案时用当前身份重新编译首条路线，保留原 A2 证据并输出当前任务编号。已验证相同 task_id 更换目标、相同目标换到另一个 task_id、搜索范围变化及机器人初站变化。默认初态为场景给出的三台同构 CR12 初站与零 q/dq，适用范围限于当前受支持的机器人、配准及工件。原运行时仍使用 Release、failed-pair、Reassign；本轮实验没有写入 Episode 失败事件。[依赖记录](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/release_pairs/dependencies.json) · [配置读取实现](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py) · [定向测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_execution_preparation.py)

## 五个额外视点

使用 32 点池的第 0、8、17、27、31 行，重新编号为 0–4。包括工件不同位置、两侧观测方向，均未用作正式 N4 的视点。五个中心射线均首交于约 0.300 m。每个目标的默认搜索域为 135 个站位；即使一台已选定主方案，另两台仍完成其有限搜索。表中时间为逐任务实测秒数，不含整个进程的初始化。

| CSV 行 / 池编号 | 首次 / 复用（秒） | 三台 CR12 的结果与主要拒绝原因 |
|---|---:|---|
| 0 / 0 | 2.656 / 0.484 | 三台均无方案。113 个站位无首路，36 个分支未通过 IK/FK，4 次几何筛查拒绝。 |
| 1 / 8 | 0.203 / 0.016 | 三台均无方案。133 个站位无首路，余下分支未通过 IK/FK。 |
| 2 / 17 | 0.750 / 0.016 | 三台均无方案。128 个站位无首路，余下分支未通过 IK/FK。 |
| 3 / 27 | 19.375 / 4.093 | r2 主方案通过；另两台未找到。130 个站位未给出待选机器人的首路，一支静态驱动或间隙筛查拒绝。 |
| 4 / 31 | 20.969 / 3.219 | r2 主方案通过；另两台未找到。128 个站位未给出待选机器人的首路。 |

两次 Execution Map 逐字段相等，两条成功记录均命中方案库；未找到方案的 Pair 保留 UNKNOWN。这组是准备工具开发样本，未进行策略训练、策略泛化评估或额外 Native 实验。[输入 CSV](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/configs/viewpoints/cr12_skin_s1_examples_v1.csv) · [真实首次输出](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/release_examples/preparation.json) · [首次 Execution Map](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/release_examples/execution.json) · [复用结果](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/release_repeat/preparation.json)

## N4 的十二对与受影响排程

| 机器人 | t0 | t1 | t2 | t3 |
|---|---|---|---|---|
| r0 | 许可，P0B 真实扫描 | 原搜索未找到 | 原搜索未找到 | 许可，沿用 R6-R1 的 CPU 站位 |
| r1 | 原搜索未找到 | 许可，CPU；旧固定保持失败，当前 A2 未实测 | 许可，保留 R6-R2 V1 真实扫描 | 原搜索未找到 |
| r2 | 原搜索未找到 | 原搜索未找到 | 许可，原 CPU 方案，本轮未启动此对 | 许可，最终新方案仅 CPU；U2、P2R 各拒绝过一个构型 |

其余四条许可边的站位、seed、离站 waypoint 保持原值。六条未许可边沿用冻结有限搜索的盘点。没有从某一构型的拒绝推断整个 Pair 物理不可行。[全部十二对及历史首错](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/prepared_pair_inventory.json) · [原域](M3_N4_M2_B_R6_MEASUREMENT_CONSISTENT_VIEWPOINT_SET_AND_EXECUTION_DOMAIN_PREPARATION_REPORT.md) · [统一驱动与既有排程](M3_N4_M2_B_R6_R1_UNIFIED_DRIVE_CONFIGURATION_AND_EXECUTION_FEASIBILITY_RECOVERY_REPORT.md)

| 最终变更 | 自动搜索及模型 | 首站与接续准备 |
|---|---|---|
| r0/t0 | 482 个生成站位，422 次首路初筛未通过；最终 WORLD station [1.120943, −1.845854, 0.053, 2.268928]，分支 0，J2 模型静载 −123.53 Nm。 | 首路 3.87279 m、10,443 次提交；理想反馈 A2 8,004 步。离站调整 6,351 步，运输余量由 −0.33503 m 至 +0.05050 m。 |
| r2/t3 | 504 个站位，456 次首路初筛未通过，14 个分支触发静态驱动或间隙筛查；最终 WORLD station [1.223148, 1.529660, 0.053, −1.222525]，分支 0，J2 模型静载 −118.90 Nm。 | 首路 1.89428 m、5,110 次提交；理想反馈 A2 6,585 步。离站调整 5,024 步，运输余量由 −0.47825 m 至 +0.05077 m。此构型于最后一次 App 退出后生成。 |

实际 nearest 消费者对合成初始物理源给出 [3,2,NO_CLAIM]，Resolver 绑定 **r0/t3、r1/t2**，r2 空闲，t0、t1 待后续分配。actual M3/N4、容量 10/300、动作掩码 [1,10,301]。nearest 仍按 Scanner WORLD 距离出提案。[实际首轮 OPEN 与绑定](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/nearest_open.json)

- nearest 初始两条路线的 331 个同伴抽样均通过，最小通过间隙 0.74590 m。原三机参考并行（r0/t0、r1/t1、r2/t2）用新轨迹重算，474 个抽样通过，最小间隙 0.29944 m。
- **r0/t3→t0 与 r0/t0→t3** 各在 85 个接续路线抽样遇到工件几何拒绝，两条路线均为 2.89897 m。离站与运输包络已通过，首个问题在运输段的 AGV 工件几何。该段不能用首站成功证据放行。
- r2/t2↔t3 两个方向各完成 6,549 个运输测量步，工件及停放同伴抽样均通过，第二次定位分别为 5,265 / 4,977 步。共享 t3 时，r0 占位下 r2 进入有 75/299 个同伴抽样拒绝，r2 占位下 r0 进入有 68/328 个拒绝；将上一机器人分别置于另一个已知任务终姿后对应结果为 0/299、0/328。该占位比较没有证明旧机器人可以通过受阻的路线离开。未涉及变更的 r1 连续与共享 t2 参考沿用历史证据。[离站复核](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/prepared_departure_review.json) · [首路、接续、并行与占位](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/prepared_reference_schedule.json)

## 四次 Headless/D3D12 App

| 启动 | 用途与 owned-tree | 独立结果 |
|---|---|---|
| P0 正常，r0/t0 | 36.750 s | 自动首方案 J2 模型 −133.15 Nm。13 次双目标提交，Physics 14 上一活动 J2 间隙 −35.089612 mrad，原保护停止。无到位、ON 或扫描。[反馈](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/P0_feedback.json) |
| P2 正常，r2/t3 | 20.547 s | Stage 打开请求返回后、回调与 PLAY 前发生 Windows 原生访问冲突 0xC0000005；没有该次真实控制反馈。[控制台](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/P2/attempt_01/console.txt) · [owner](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/P2/attempt_01/owner.json) |
| P0B 正常，r0/t0 | 237.203 s | 按 P0 的具体构型失败记录扩大离线搜索。新方案在 Physics 242 达到原稳定窗口，连续 121 样本、1.00000005 s。末值 0.060773 mm、0.004597°、0.005180 rad/s。245 次双目标提交；真实扫描并正常 OFF。[反馈](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/P0B_feedback.json) |
| P2R 工程备用，r2/t3 | 46.797 s | 使用与 P2 相同的自动站位及关节种子，J2 模型 −129.25 Nm。完成 27 次双目标提交，Physics 28 上一活动 J2 间隙 −34.966946 mrad，下一未提交提案 −35.001665 mrad；在 setter 前被拒绝。相机未开启。[实测反馈](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/P2R_feedback.json) · [未提交提案独立复算](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/P2R_rejected_proposal.json) |

P2 的 Kit 日志显示启动时创建 World0、关闭它并请求新的 World1。核查本机 4.5 SDK 及本仓库 AppLauncher，launcher 明确设置 `create_new_stage=False`，最终传给 SDK 的字段过滤却丢弃了它，SDK 默认值为 True。仅给本轮拥有自己 Stage 的隔离启动器转发 False，通过实际 AppLauncher 配置路径在 SDK 启动前截获参数验证。P0B 和 P2R 的 Kit 日志只出现一个业务 World 标识，均进入 PLAY；访问冲突的 DLL 内部根因仍未知。自然入口和已归档模式沿用原启动方式。[隔离入口修改](../../../../../../../../scripts/environments/run_cr12_isolated_camera.py) · [本机 AppLauncher](../../../../../../../../source/isaaclab/isaaclab/app/app_launcher.py) · [P2R 资源回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/P2R/attempt_01/owner.json)

P0、P0B、P2R 的实际 getter 均确认三机 C1。使用 CPU IK、FK 与静载双目标建立受控近目标初态，PLAY 后只走实际 A2、q/dq、setter 和 getter。正常 **3/3**、工程备用 **1/1**、fresh App **4/4**，累计 **341.297 s**，最长 237.203 s。全部 owner 无强制终止和残留 PID。三次进入物理的运行均观察到 stop 返回及 STOPPED，App.close 返回未观察到。工程异常进程无正常停止回执。冻结输入的两批文件分别与对应两次 preflight 的 SHA-256 一致。[前两次输入快照](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/native_inputs_P0_P2/) · [后两次输入快照](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/native_inputs_P0B_P2R/)

### r0/t0 真实扫描文件

P0B 请求 `20261125_m3n4_r6_r3_P0B_controlled_scan_t0_capture`，generation 0。业务 ON 后，专属产品 SWH 264、renderer frame 250 的 drawable 使用通知时的物理源 Physics 243、2.025000 s，接收发生于 Physics 245、2.041667 s。实际渲染 Scanner 与该物理源差 0.059949 mm、0.000078947 rad。R2 最终时序检查在 Native 成功，独立业务 reviewer 从 Journal 核对真实源记录。在 640×480 RGBA 和 float32 轴向深度中，307,200 点通过冻结筛选，深度 0.269004–0.300000 m；用实际 view/projection 独立重建的 float32 XYZ 与 PLY 逐点一致。9 条原网格验证射线首交均为目标蒙皮。owner 的原始拷贝、fresh identity 及 FSM 接受均成立，最终为 SUCCEEDED_OFF。没有自然 Claim、Authority Complete 或奖励。[PNG](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/P0B/attempt_01/capture.png) · [NPY](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/P0B/attempt_01/depth.npy) · [WORLD PLY](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/P0B/attempt_01/pointcloud_world.ply) · [Metadata](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/P0B/attempt_01/capture_metadata.json) · [独立审阅](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/P0B/attempt_01/independent_scan_review.json)

## 正式入口、回归与分类

`run_cr12_native_bounded_training.py --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/prepared_input.json` 在实际解析正式 CLI 参数后，于 supervisor 函数入口截取冻结记录、在进入其函数体前停止。通过 `natural_record`、`verify_inputs`、`contract_from_record` 成功重建。[CLI 纯 CPU 回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r3/cli_cpu_preflight.json)

生产输入位于仓库配置目录。沿用 C1、原速度、A2、W8、35 mrad、PoseMonitor、reviewed Camera、RGB-D、accepted-window OFF、非零离站、数值和业务 reviewer。版本化新增项包括执行图、waypoint、证据盘点、搜索参数、排除记录和参考排程；原 reviewed 输入继续可加载。当前 HEAD 为 `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，保留原工作树，暂存区为空。[配置所有者](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [冻结记录复原](../../../../../../../../scripts/environments/_cr12_m2_a_representative.py) · [扫描文件复核](../../../../../../../../scripts/environments/review_cr12_surface_guard_scan.py)

定向 pytest 共 19 项分组通过，含自动准备与复用 2 项、reviewed 守卫及 N4 输入 10 项、原 nearest 奖励和生命周期 7 项。另经实际 loader 核对旧 N50/M3 的 6 条边与 reviewed N4 的 6 条边。正式两条更新边的自动输出已与最终配置逐值对照。为覆盖离站备选被原 A2 拒绝的情况，另以最终版离站函数对两条已选边复算，waypoint 与已存结果完全一致；注入拒绝时两条边分别保留首错并记录未找到已验证离站姿态。未启动完整自然 episode 或训练，未执行 Git 写操作。原始大文件及实验回执保存在本机忽略目录；CSV、准备工具、正式配置和测试均使用仓库路径。

| 分类 | 结论 |
|---|---|
| AUTOMATED_EXECUTION_PREPARATION_IMPLEMENTED | 已实现，范围为当前兼容的 Layout-B 与同构 CR12。 |
| EXECUTION_PREPARATION_REUSE_VERIFIED | 已验证，含同目标换编号、同编号换目标、初站及搜索依赖变化。 |
| UNSEEN_VIEWPOINT_PREPARATION_CPU_VERIFIED | 已验证，5 个额外视点均产生可审阅结果，2 个具有 CPU 主方案。 |
| M3N4_R0_T0_EXECUTION_RECOVERED | 已验证，限受控近目标真实扫描闭环。 |
| M3N4_R2_T3_EXECUTION_RECOVERED / M3N4_R2_REPRESENTATIVE_SCAN_VERIFIED | 均未达到。最终 t3 方案只有 CPU 证据；r2/t2 本轮未运行。 |
| M3N4_EXECUTION_DOMAIN_UPDATED | 已更新，四任务与六条许可保留，替换两条主方案。 |
| M3N4_NATURAL_EXECUTION_CONFIG_READY | 配置与真实首轮分配已验证；nearest 下四任务自然完成仍受 r0 接续限制。 |

进入长时自然实验前，优先处理 r0/t3→t0 当期 Carrier 到新站的工件几何限制，并验证实际接续。如果需要 r2 的真实代表性扫描，应另行授权验证最终 r2/t3 或既有 r2/t2。当前保留原 nearest、任务身份和生命周期语义。
