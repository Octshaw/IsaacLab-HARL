# M2-B-R6-R1 · 三台 CR12 统一驱动配置与执行可行性恢复

2026-11-25，Layout-B，Actual M3/N4，容量 10/300。三台 mounted CR12 的 C1 参数通过实际 getter 核对。沿用 r1/t2 原站位时，原 A2 将真实扫描仪误差收敛到 0.099 mm，连续保持超过 1 s，两次独立 App 均在随后第一道相机 WORLD 位姿检查停下。r0/t0 与 r2/t3 各触发一次真实命令保护。三个代表机器人均未完成扫描。六条实验许可中五条保留原站位，只替换 r0/t3。后续自然输入可加载，物理四任务完成能力仍为 UNKNOWN。

## 场景、驱动与速度

工作树位于 `main`，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，领先 origin/main 5 个提交，含此前未提交工作，暂存区为空。本轮仅使用本地受控验证与 CPU 工具。原 32 个候选、4 个 WORLD 目标、蒙皮和支架、S0/I0、碰撞、重力、外参、120 Hz、原 A2、W8 和生命周期继续使用原配置。源资产及四个派生 USD 的 SHA-256 见各次 preflight。运行保留独立的原始回执。[本轮原始输出](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r1/) · [R6 基线报告](M3_N4_M2_B_R6_MEASUREMENT_CONSISTENT_VIEWPOINT_SET_AND_EXECUTION_DOMAIN_PREPARATION_REPORT.md)

每台实例的六个 revolute joint 按 joint_1 至 joint_6 排列，使用 angular force drive。三台引用同一 CR12 派生 USD/URDF；`carrier_scene_configuration` 记录三个实例的 joint prim 和 drive type。PLAY 前在匿名 Session Layer 分别改写 J2/J3 maxForce 和 J4 stiffness，共 9 项。其余参数沿用基线。Native 的 `mounted_parameter_admission` 对三机分别读回关节参数及各刚体 mass、COM、inertia，三组数据逐项相同；每台所列刚体总质量 82.860366 kg。运行中无重新整定、旧 D1 Writer 或派生 USD 写回。旧 r1-only 模式仍单独选择；S1/S2 原始 getter 为 r1 C1、r0/r2 baseline。[C1 参数源](../../../../../../../../scripts/environments/configs/cr12_full_arm_drive_tuned_r8_v1.json) · [U1 三机原始证据及逐步复核](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r1/U1_independent_review.json)

| 六关节顺序 | J1 | J2 | J3 | J4 | J5 | J6 |
|---|---:|---:|---:|---:|---:|---:|
| maxForce，Nm |20|150|60|10|10|5|
| Kp，Nm/rad |200|4000|2000|300|1000|150|
| Kd，Nm·s/rad |20|550|166|12|37|7|
| 物理速度上限，rad/s |0.2|0.2|0.2|0.2|0.2|0.2|

按用户本轮补充决定，独立机器人速度是以后研究项。现有 N4 路线共用规划上限 0.0834666025 m/s、最短转角时间律 0.15 rad/s，原实际线速度保护 0.100005 m/s；量化后的路线峰值见盘点。A2 名义关节参考速度 0.0799713898 rad/s，提交速度保护 0.15 rad/s。C1 writer 只写上述三种属性，没有重新设置速度。保留的五条线路，逐条对照前后实际 float32 目标哈希和速度统计。nearest 按 scanner WORLD 距离排序；运输长度、时长与实测速度分别留存。没有引入各机器人速度权重、策略观测或路径代价改动。[逐路证据](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/unified_pair_inventory.json)

## 原固定保持与实际反馈 A2

R6 在 PLAY 前设 IK nominal q、dq=0，活动位置目标为 q + τ_hold/Kp，速度目标为零。J2 负号表示保持目标低于 nominal；S1/S2 的 J2 初始模型偏置分别为 −32.589、−32.171 mrad。第一帧实际 dq 最大值分别是 0.01485、0.01570 rad/s，表明零初速初始化后已有真实瞬态。此后固定目标没有反馈修正。逐 Physics 复核包含 nominal q、实际 q/dq、前一活动位置和速度目标、逐关节有符号间隙、末端误差及线性 PD 估计。PhysX 实际驱动力矩和饱和状态未观测。[S1 复核](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r1/S1_independent_review.json) · [S2 复核](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r1/S2_independent_review.json)

| R6 首错 | Physics | J2 实际间隙 | 位置误差 | 角误差 | 最大实际关节速度 |
|---|---:|---:|---:|---:|---:|
| S1，r1/t1，活动目标间隙 |25|−35.0492 mrad|3.33085 mm|0.20441°|0.01197 rad/s|
| S2，r1/t2，PoseMonitor NO_PROGRESS |122|−34.6475 mrad|3.22453 mm|0.21353°|0.00780 rad/s|

S1 消耗尽原 35 mrad 命令间隙。S2 一秒窗口内归一化误差 ρ 从 0.06120 到 1.61226；原规则在 ρ>1 且 ρ>0.9×窗口起点时触发。S2 末帧速度、角误差合格，但位置仍超 2 mm。两者的残余误差和初始瞬态均可从记录观察；仅凭这些记录无法隔离 PhysX 内部原因或证明电机饱和。

本轮沿用受控近目标初态。第一份真实 sample 建立 ActualStartReference，以活动位置目标初始化原 Integrator；每步由真实 q/dq、Jacobian 和 FK 执行原 DLS/前馈，原限幅及几何检查通过后写入 position/velocity 双目标，以 getter 回读确认提交。进入 PLAY 后未逐步改写物理状态。原 120 步桥接及稳定观测合同保留。结果只覆盖此近目标初态；首站全路线之后的自然到位未作 Native 验证。

## 执行域、站位及排程

表中 τ 为重力模型的有符号值。所有六条当前首站在 CPU 上均通过原 FK、首路、抽样几何和理想反馈 A2。六项的末端分支均为 0。最大力矩额定值与 Δq 容量分别核对，未将 140 Nm 加入在线准入。许可矩阵仅描述本次实验可选边。[当前站位、IK 及许可](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/unified_execution.json) · [12 对完整盘点、路线代价、FK 和 Native 首错](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/unified_pair_inventory.json)

| Pair | J2/J3 模型 Nm | 首路 m | 首路提交 / A2 步 | 证据与限制 |
|---|---:|---:|---:|---|
| r0/t0 |−132.63 / −32.81|3.3653|9075 / 7128|保留；原站位本轮实际间隙失败|
| r0/t3 |−134.85 / −38.77|2.5111|6773 / 6068|替换；新站位仅 CPU|
| r1/t1 |−130.36 / −31.59|2.3601|6366 / 5468|保留；R6 固定保持失败，本轮真实 A2 未测|
| r1/t2 |−128.69 / −33.28|2.4079|6494 / 6051|保留；真实 A2 两次稳定，相机 WORLD 检查失败|
| r2/t2 |−131.40 / −34.40|1.4067|3795 / 6538|保留；仅 CPU|
| r2/t3 |−130.48 / −37.90|1.9371|5225 / 6004|保留；原站位本轮真实 A2 提案失败|

另外六对 r0/t1、r0/t2、r1/t0、r1/t3、r2/t0、r2/t1 在冻结抽样中无已接受站位，当前无实验许可，无实测物理不可行结论。共享任务 t2、t3 各自保持两台机器人的独立初站、路线与占位证据。相同目标不能推出相同 base、q 或运输许可。

r0/t3 原 J2 −144.81 Nm，对应 −36.20 mrad；原筛选中另一可行运输站位的两支均约 −143.23 Nm。仅在这两处附近有限补点，在首个满足原运动学、命令间隙模型和轨迹检查的候选停止。新 WORLD (x,y,z,yaw)=(2.491947, 0.708432, 0.053, −2.880588)，J2 模型偏置 −33.71 mrad。171 个首路几何样本无拒绝，最小同伴间隙 1.701 m。r0/t0、r2/t3 虽有本轮首错，但没有具备实测依据的替代方案；两对的记录保留失败和 UNKNOWN。[五个站位/分支试算与新轨迹](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r1/station_recovery/) · [更新后的参考排程](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/unified_reference_schedule.json)

排程的并行 r0/t0、r1/t1、r2/t2 共 418 个抽样时刻，最小同伴间隙 0.29944 m；r1 连续任务与共享 t2 的路线均未涉及替换边，沿用原证据。共享站位仍被占用时有 71/265 个样本遭同伴保护拒绝，离开后为 0/265。只重算受影响的 r0/t3 首路与离站依据。

定向回看两次新间隙失败对应的旧候选。r0/t0 原有 5 个站位通过首路基础筛查，只有本次失败的站位进入了 R6 接受集。r2/t3 的 5 个首路初筛站位中，另一个既有接受站位是 J2 −144.81 Nm 的旧共享构型。复用新 r0/t3 的末端 IK、模型静载与部件几何后，单独从 r2 初站检查去该站的路线，工件基础间隙 −0.38330 m，未通过该首路筛查。两次实测失败均未被无依据的替代站位覆盖。[失败 Pair 的现有站位复核](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r1/station_recovery/failed_pair_existing_station_review.json)

## 几何与连续任务

CPU 的首站轨迹使用与 Native 同源的 mounted 姿态、self/carrier/ground、运输包络和三机互检函数，再对工件单独执行部件分组与三角形投影。在 941 个 A2 抽样上，六对的本地检查、同伴检查和部件分离均有依据。Native 每次实际及候选姿态调用 validate_team_candidates / validate_slot_geometry，A2 还调用 validate_positioning_prediction；对带支架的工件保留实际静态三角网格碰撞体及原接触检查。离线旧工件总 AABB 未进入这些 Native 软件拒绝路径，本轮没有调整碰撞或间隙。几何结论限定为这些轨迹样本和已运行前缀，不能推广为全程接触实测。[抽样复核工具](../../../../../../../../scripts/environments/analyze_cr12_surface_schedule.py) · [Native 场景几何消费者](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py)

自然执行在旧任务交付、下一任务实际绑定后检查当前实测运输包络。已包含时直接运输；仅在唯一问题为原包络未包含时，从当期反馈经原 A2 在原地调整到上次任务的已见证非零姿态。离站期间新任务持有控制权，沿用 ARM_POSITIONING 时间，独立 monitor 只签发离站到位。包络通过后，从当期 carrier 重新编译路线，运输保持锁定实测 q。离站期间不触发业务相机、任务到位、Authority Complete 或奖励。其他几何失败按原合同传播。离站没有强制回零或新策略动作。[非零运输姿态](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/departure_waypoints.json) · [六条离站数值复核](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/unified_departure_review.json)

r1/t1→t2 参考中，t1 终姿运输余量 −0.65819 m；4363 步原地调整后 +0.03350 m，再运输 4975 步、定位 6413 步。定向 CPU 集成测试使用实际路线编译、原几何消费者、A2 提案及连续稳定窗口，检验下一绑定下“离站→运输”与“直接运输”两条分支，并校验路由起始时钟、目标与未提交状态。绑定、owner 和旧交付使用测试替身，反馈由理想模型产生；本轮没有 Native 连续交付证据。

## Native 结果、扫描链与资源

三台均为真实 Isaac mounted 实例；同一物理场景、真正 Headless/D3D12、专属 link_6 Camera、冻结测量模型、T3 有限初始化预热。保留 0.300 m 名义工作距离、[0.100,0.500] m、640×480、原 FOV 和 accepted_window_v1。三份代表结果均在业务 ON 前结束，未生成任务 RGB-D、WORLD PLY 或 capture metadata，独立 custody、正常业务 OFF 与预期蒙皮实际可见性均无本轮证据。各次 owner 的 begin_calls 和 off_confirmed_count 均为 0。初始化预热 OFF 与失败关闭分别留档。隔离绑定是 fixture_only，未生成自然 Claim、Authority Complete 或正奖励。

| App | Pair | Physics / 成功双目标提交 | 实际结果 | owned-tree |
|---|---|---:|---|---:|
| U1 |r1/t2|242 / 242|原 PoseMonitor 到位，GRAPHICS_MISMATCH|224.031 s|
| U0 |r0/t0|15 / 14|前一活动目标与 J2 实测差 −35.0906 mrad，2.3403 mm，0.1490°|36.562 s|
| U2 |r2/t3|22 / 21|前一活动 J2 差 −34.9869 mrad，下一未提交提案复算 −35.0200 mrad；2.7067 mm，0.1774°|39.141 s|
| U1R 工程备用 |r1/t2|242 / 242|相同稳定窗口，显式发布后仍 GRAPHICS_MISMATCH|247.656 s|

r1 两次均在实际 2.016667 s 时到位，原窗口连续 121 帧、1.00000005 s；窗口内最差位置、姿态、速度依次为 0.55659 mm、0.03525°、0.007738 rad/s。末帧 0.098727 mm、0.005846°、0.0077325 rad/s。U0/U2 均未到位或保持。[r0 原始反馈](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r1/U0_independent_review.json) · [r2 原始反馈](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r1/U2_independent_review.json) · [r2 未提交提案复算](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r1/U2_rejected_proposal_review.json)

U1 的局部 mount 检查通过；通过 USD 链读取的实际 Camera WORLD 和当期物理 link_6 组合相差 0.123041 mm、0.000102108 rad，超过原 0.100 mm、0.000100 rad。读数与 authored nominal 一致到约 0.000162 mm。工程备用依据为稳定到位后的引擎发布差异。局部 CPU 检查后，U1R 仅在已释放、Physics 时钟不动的边界显式调用已安装 PhysX 的 update_transformations；随后原守卫得到相同误差。该操作没有恢复发布一致性，保留于隔离复现开关，自然输入未启用。没有更改门槛、替代相机读数或伪造新帧。精确的引擎内部原因仍然 UNKNOWN。[U1R 实际反馈与守卫](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r1/U1R_independent_review.json) · [U1R App 原始回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r1/U1R/attempt_01/)

三次正常、一次工程备用，fresh App 共 4 次，累计 547.390 / 1800 s，每次均低于 600 s。四个 owner 均 exit 0、无强制终止、剩余 PID 为空；simulation stop 返回、STOPPED 事件与 source cleanup 均已观测。App.close 已开始，返回为 NOT_OBSERVED。进程退出没有替代业务结果或 Camera 正常 OFF。[四次资源账本及控制台](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r1/)

## 自然入口、验收及下一阶段预算

自然入口为 run_cr12_native_bounded_training.py 的 `--surface-input scripts/environments/configs/cr12_m3n4_surface_v1/unified_input.json`；使用原有 surface horizon、request wall、owned wall 参数。版本化配置直接引用 scene、unified_execution 和 departure_waypoints，未从临时 logs 读取生产输入。业务保持 nearest、原 10×301 投影、padding、Reward Ledger 和精简 OFF。旧 natural_input.json 继续选择 R6 r1-only。隔离 App 的 preflight 保留各自启动时的配置哈希；在线证据按各自冻结选择解释。U1 在替换无关的 r0/t3 之前启动。[自然输入](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/unified_input.json) · [定向测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_unified_surface.py)

定向 CPU 回归为 **39 项测试通过，另有 15 个子测试通过**，耗时 504.28 s。覆盖 unified_surface、surface_n4、m2_b_c1、multi_robot_control、nearest_reward_observation、rgbd_scan、accepted_window_off 七组。首次加严离站测试时，CPU 夹具漏传 N4 scenario 标识，实际几何函数选用了旧 profile；补入自然场景同一标识后，原余量和原判定通过。两条建议 horizon 均经实际 natural_record → verify_inputs → contract_from_record 离线加载。RGB-D 及正常 OFF 的回归使用合成输入，未计入本轮 Native 成果。既有长日志 NumericSourceSink 对 transport_handoff 按立即运输回放；完整自然长日志中的新增离站子段尚无独立回放验收。本轮独立复核的对象是四个隔离 App 原始 trace 及 R6 S1/S2。

| 分类 | 结论 |
|---|---|
| UNIFIED_C1_DRIVE_CONFIGURATION_VERIFIED | 三机 Native 公共参数、质量、惯量和 joint order 实测通过 |
| 原速度配置保持 | 原共享配置及速度保护保持；用户撤销 ROBOT_SPEED_HETEROGENEITY_PRESERVED 验收项 |
| R6_HOLD_FAILURE_DIAGNOSIS_COMPLETE | 原始反馈、活动目标及两条停止路径已核对，实际饱和未知 |
| M3N4_EXECUTION_DOMAIN_RECOVERY_CPU_VERIFIED | 6/6 首路与理想 A2，有证据的 12/12 Pair 盘点 |
| NATIVE_GEOMETRY_CONSISTENCY_VERIFIED | 限所选轨迹上的软件消费者和实际短前缀 |
| CONSECUTIVE_TASK_DEPARTURE_INTEGRATION_VERIFIED | 限 CPU 原数值控制、实际执行分支及理想反馈 |
| M3N4_R0 / R1 / R2_REPRESENTATIVE_SCAN_VERIFIED | 分别均未达到，三次业务链都停在 ON 之前 |
| M3N4_NATURAL_EXECUTION_CONFIG_READY | 配置及入口 CPU 可加载；四任务自然业务未验证 |

**后续预算仅供排期。** r1/t1→t2 的示例含 27,705 个 120 Hz 业务间隔才到第二次定位，另需采集、OFF、D12 交付及其他任务。沿用 H=30,000–36,000、12 对齐的参考区间。按本轮 U1/U1R 的 PLAY 200.312/225.172 s 各除以 242 步，得到 0.828–0.930 wall s/步；上述区间约 6.9–9.3 小时 PLAY。若使用相近记录密度，建议按整 App 8–11 小时估算，单请求可按最长实际路线分别留约 4–5 小时；四个任务的领取顺序、同时活跃的机数和日志开销可使实际耗时越出该范围。此为下一阶段预算建议，没有启动自然 episode 或训练。现有三个具体问题是 r0/t0 的活动间隙、r2/t3 的候选间隙和 r1/t2 的 Camera WORLD 发布。
