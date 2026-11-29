# M2-B-R6-R2 · 执行保护合理性审查与定向 Native 恢复

2026-11-25。r1/t2 在原站位完成真实 mounted 扫描，输出 283,214 个有效 WORLD 点，独立 custody 后正常 OFF。r0/t0、r2/t3 的原始首错分属已提交目标和未提交提案，现有证据不足以支持调高或取消 35 mrad 上限，两对本轮未重跑。非零离站的独立数值回放已在 CPU 完成。[捕获 PNG](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r2/V1/attempt_01/capture.png) · [轴向深度 NPY](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r2/V1/attempt_01/depth.npy) · [WORLD PLY](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r2/V1/attempt_01/pointcloud_world.ply) · [实际帧元数据](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r2/V1/attempt_01/capture_metadata.json)

## 两项门控的决定

| 检查与消费者 | 原始依据与实际职责 | 失败证据 | 决定、适用范围与替代保护 |
|---|---|---|---|
| Camera WORLD / Native link_6×外参，ON 前及读回前的主线程 graphics service | 2026-10-07 单视图 Camera 通过 Fabric 或 USD 读取 WORLD，独立发现安装错误或发布滞后。1e−4 m / 1e−4 rad 是当时接口相等性的容差；未找到它由硬件精度或 TrackScan 测量合同推导的记录。旧 App02 的 332 次比较最大值为 2.50e−7 m、2.51e−7 rad | U1/U1R 在有效稳定窗口后均相差 0.123041 mm / 0.000102108 rad。局部外参通过，显式发布未改变结果 | **求值保留，新输入下改为诊断**。身份、挂载、原真实保持及原产品窗口仍须通过。仅对 owned drawable RGB-D，将决定数据能否发布的位姿检查移到实际帧，使用原 2 mm、0.25°、0.01 rad/s 合同。原输入继续执行原阻断 |
| 35 mrad，DLS 原始修正与 Integrator 提案 | 2026-09-30 单目标设计分别约束绝对 q_IK 对实测 q 的距离和累计命令对实测 q 的距离。后者防积分持续累积。文档明确列为开发期功能试验保护；未查到 CR12 真机安全额定值 | U2 上一活动命令尚在边界内，下一候选会越界。U0 的活动命令已经越界。不同阶段的量不能抵销 | **保留**。实际受载偏置消耗大部分允许范围，但尚无足以替代绝对累积误差保护的证据。物理 maxForce、实际速度、单步变化分别约束不同风险，不能单独替代它。未新增受载阈值或在线静载门控 |

早期相机 App 曾出现平移 0.124558 mm、旋转 0.000579 rad 的不一致；当时在 Camera OFF 的初始化发布点纠正，再独立复核 Native 状态。该历史说明读取来源和时序有实际意义。本轮没有复用已验证对 U1 无效的显式 flush。原图形比较、局部 mount 的 1e−6 矩阵比较和所选 Camera prim 的 lineage 均留下原始结果。[单视图历史报告](../../202610/20261007/CR12_SINGLE_VIEW_CAMERA_CAPTURE_REPORT.md) · [中央相机安装审阅](../20261113/CR12_CENTRAL_CAMERA_MOUNT_INTEGRATION_AND_CAPTURE_CHECK_REPORT.md) · [图形服务与检查](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [安装与坐标读取](../../../../../../../../scripts/environments/_cr12_camera_mount.py)

## 实际帧怎样取得业务资格

A 是 PhysX 实测 link_6 与冻结安装组合。B 是 Camera.get_world_pose(world) 在服务边界返回的引擎 WORLD。C 来自专属 Hydra texture 的同一 drawable 的 view/projection，颜色和轴向深度以 SWH 关联到当前请求的 NEW_FRAME。三者分别留存。Camera ON 只打开采集窗口；在 snapshot 发布与 custody 之前，使用 C 反推 Scanner，与 A 及当前 WORLD 任务分别比较，使用既有到位保持标准。原 local mount、相机与产品身份、代际、freshness、深度筛选、A2 和 PoseMonitor 继续生效。新选择只适用于冻结后端。缺少实际 drawable 或物理来源、产品/代际错误、严重滞后时无法取得业务数据。[drawable 接收](../../../../../../../../scripts/environments/_cr12_drawable_scan.py) · [快照发布次序](../../../../../../../../scripts/environments/_cr12_camera_capture.py) · [帧几何复核](../../../../../../../../scripts/environments/_cr12_rgbd_scan.py)

本次在全局 Physics 242、sim_time 2.016667 s 后打开业务窗口。drawable 通知绑定当时最新的已完成实测源 Physics 243、2.025000 s、journal_sequence 38749；接收时为 Physics 245、2.041667 s。实际渲染、通知及接收没有共同的硬件曝光时间戳。V1 提交前与每个随后保持边界继续应用原保持守卫。用帧矩阵反推的 Scanner 相对通知时物理 Scanner 差 **0.098059 mm、0.000101123 rad**，相对任务目标差 **0.000168 mm、9.49e−8 rad**。B 仍超出原接口门槛。这个结果支持当前**稳定保持时**的扫描资格，没有证明 USD 更新延迟的内部根因，也不意味着动态运动中的曝光对齐已验证。

V1 后在正式代码中显式校验 ON、drawable 物理源、接收三者的时间顺序，并补充业务 reviewer 的源记录核对。两处均用 V1 的原始记录离线通过；这些收尾改动没有第二次 fresh App 结果。独立业务 reader 仅在当前打开的请求窗口保存回放所需的时钟、link_6 和 dq，以 journal_sequence 取出该通知的真实源；源关闭后可释放。这项变更没有引入新的容差或每个 Physics 的新日志数组。[业务 reviewer](../../../../../../../../scripts/environments/_cr12_multi_robot_business_review.py) · [原始文件与 trace 独立检查](../../../../../../../../scripts/environments/review_cr12_surface_guard_scan.py)

## 35 mrad，负载与命令先后关系

原固定基座试验使用 Kp [200,4000,2000,200,1000,150]、Kd [20,550,166,12,37,7]、effort [20,60,30,10,10,5]，物理速度上限 0.2 rad/s。历史设计已经指出，重力下需要保留弹簧位置偏置。C1 将 J2/J3 的 maxForce 改为 150/60 Nm、J4 的 Kp 改为 300，未改变 J2 的 Kp=4000、Kd=550。历史 r1/t13 的 C1 完整 A2 经 8768 次真实反馈到位，原统计中 J2 最大已提交间距 32.780 mrad；此前 R7 在特定构型达到 35.049976 mrad。两者仅限定当时的工况。[单目标设计 §6.2](../../202609/20260930/CR12_SINGLE_TARGET_POSE_EXECUTION_PLAN.md) · [C1 历史实测](../20261124/CR12_GAIN_TUNER_ASSISTED_BOUNDED_FULL_ARM_DRIVE_TUNING_REPORT.md)

下表对齐各次末帧 J2；q 单位 rad，dq 单位 rad/s。弹簧、阻尼是 Kp×(活动 q−实测 q)、Kd×(活动 dq−实测 dq) 的简化估计，单位 Nm。全六轴逐帧原始值与受载模型另存。[各次独立复算与未提交提案](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r2/command_gap_review.json) · [原 R6-R1 执行报告](M3_N4_M2_B_R6_R1_UNIFIED_DRIVE_CONFIGURATION_AND_EXECUTION_FEASIBILITY_RECOVERY_REPORT.md)

| Pair / App | nominal q | actual q / dq | 上一活动 q / dq | 上一活动间隙 mrad | 弹簧 / 阻尼 | 本次判定 |
|---|---:|---:|---:|---:|---:|---|
| r1/t1 S1 |1.719220|1.721680 / 0.01197|1.686631 / 0|−35.0492|−140.20 / −6.58|原固定保持超限，未形成后续提案 |
| r0/t0 U0 |1.599819|1.601483 / 0.01824|1.566392 / −0.00325|−35.0906|−140.36 / −11.82|Physics 15 在实测活动目标检查停止，已提交 14 次 |
| r1/t2 U1/U1R |1.271034|1.271047 / 0.00773|1.236389 / −0.00013|−34.6576|−138.63 / −4.32|两次稳定；末次业务阻断属于相机 |
| r2/t3 U2 |1.186303|1.188229 / 0.01287|1.153242 / −0.00389|−34.9869|−139.95 / −9.22|Physics 22 的新候选预计 −35.0200 mrad，在 setter 前拒绝，已提交 21 次 |

六个冻结构型的 J2 静载绝对值为 128.69–134.85 Nm；线性静态估计需 32.17–33.71 mrad。U0 首帧 −33.190 mrad、U2 首帧 −32.638 mrad，随后实际 q 及活动命令均有变化。U0 末帧简化 PD 和为 −152.18 Nm，U2 为 −149.17 Nm；实际 PhysX 驱动力矩和饱和位仍为 UNKNOWN。现有 mounted 记录提供双目标、位置、速度等 getter，未记录可与这两项等同的求解器输出。没有依据区分每一部分偏差到底由正常可持续负载、瞬态、动力不足或累计误差造成。直接增大角度、减掉解析静载或把 150/4000 当成新边界均缺乏依据。

隔离初始化按冻结静载构造目标并检查原 35 mrad；进入 PLAY 后，隔离源检查独立读取前一活动双目标。原自然 A2 对新提案执行 raw DLS、累计位置差、float32 量化前后、0.00125 rad/tick、0.15 rad/s 和硬限位检查；参考名义速度的推导也显式使用 0.035。活动目标读回、原实际速度保护、几何/接触、maxForce 与 PoseMonitor 各自保留。没有裁剪、重置目标或改变 A2、驱动和自然生命周期。[原控制器](../../../../../../../../scripts/environments/_cr12_pose_control.py) · [实际反馈 A2](../../../../../../../../scripts/environments/_cr12_reselected_control.py) · [隔离消费者](../../../../../../../../scripts/environments/run_cr12_isolated_camera.py)

## 非零离站的独立 Journal 回放

旧 NumericSourceSink 在 transport_handoff 后直接将下一段解释为固定关节保持。新 reader 使用已有 camera/adapter 退役回执、execution binding、camera binding、mounted source、提案/意图/双 setter/目标 getter/commit/feedback、离站开始及 route_begin。在旧任务交付、退役及下一绑定一致后，按原实际几何重新判断是否只有运输包络未包含；从冻结 waypoint、实测 q/dq 和 base 重建 ActualStartReference。逐条独立复算 A2；离站 monitor 达成仅授权重新检查运输包络。随后从该边界的 carrier 重新编译完整路线，逐项核对原始 plan，固定保持锁定该时实测 q。

直接运输沿用原生产分支。新输入的 continuation route_begin 仅增一项低频的运输包络选择标识，历史立即运输 Journal 仍照旧读取。离站时若出现业务 ON/data/receipt、源身份缺失、未提交却出现 commit-ready，或使用另一实际起点编译的有效路线，reader 会记录首个差异。截断时保留已复算步数、稳定状态及尚未进入路线的事实。[数值 reviewer](../../../../../../../../scripts/environments/_cr12_multi_robot_numeric_review.py) · [实际路由入口](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [生产者到消费者测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_departure_numeric_replay.py)

r1/t1→t2 的 CPU 夹具从显式的“旧任务已退役”边界开始，运行原 MultiRobotRuntime 路由分支、MultiRobotArmSession、NumPy adapter 的双目标提交与两个 getter，再把可序列化记录逐条送给真实 NumericSourceSink。原包络余量 −0.65819 m，经 4363 步原地调整后约 +0.03350 m；起点 Physics 1025、运输起点 5388，新路线 4975 步。proposal、position/velocity attempt/return/readback、commit、feedback 各 4363 次。测试涵盖旧立即运输、新绑定直接运输、新绑定需离站、有效截断前缀及拒绝错误日志。之前的交付、设备和物理反馈使用 CPU 夹具；共同几何检查的 candidate 在本定向测试中单独供给。该结果不签发 Native 连续任务、业务相机或奖励。[回放回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r2/departure_replay_cpu.json)

## Native 账本与数据审阅

| 代表项 | 本轮 App | 定位及保持 | 相机／业务结果 |
|---|---:|---|---|
| r1/t2，V1 |1|全局 Physics 242 达到原 PoseMonitor，121 帧连续 1.00000005 s，末帧 0.098727 mm、0.005846°、0.0077325 rad/s；至 Physics 245 共 245 次双目标提交，末时活动 J2 −34.6575 mrad|专属产品 ON → 同帧 RGBA/轴向深度 → WORLD 点云 → custody → accepted_window_v1 正常 OFF |
| r0/t0 |0|沿用 U0 的实测前缀，未验证到位或保持|命令保护仍在，未重跑，ON、RGB-D、custody、正常 OFF 均无实测 |
| r2/t3 |0|沿用 U2 的实测前缀，未验证到位或保持|未提交提案仍被拒绝，未重跑，扫描链无实测 |

V1 使用 Actual M3/N4、Capacity 10/300、三台 mounted CR12、统一 C1、固定站位、原 A2、Headless/D3D12、W8、T3 有限预热。请求 `20261125_m3n4_r6_r2_V1_controlled_scan_t2_capture`，generation 0，product `/Render/OmniverseKit/HydraTextures/CR12_R1_Capture`，drawable renderer frame 270、SWH 271。事件窗口与产品身份通过。独立打开 640×480 RGBA、float32 NPY 和 binary little-endian PLY，核对三份数据摘要；按实际矩阵重建全部 283,214 点，转回 float32 后逐点完全相同。有效深度 **0.262461–0.343804 m**。来自原蒙皮及支架的网格独立投射 9 条像素射线，7 条首交为目标蒙皮连通件；中心像素 (320,240) 的渲染深度 0.30000010 m，网格首交 0.30000011 m。点数与射线结果仅作审阅。[实际数据及原始回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r2/V1/attempt_01/) · [几何、有效点与射线复核](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r2/V1/attempt_01/independent_scan_review.json) · [真实控制反馈](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r2/V1_independent_feedback.json)

Owner 的 raw_copy_present、fresh_identity_validated、fsm_acquired_accepted 均为真，业务 begin、OFF 请求、OFF 确认各一次，最终 updates_enabled=false。FSM 局部步 244 达到 SUCCEEDED_OFF，对应全局 Physics 245。独立保管和正常业务关帧与进程释放分别记账。该实验是受控 fixture，没有自然 Claim、Authority Complete 或正奖励。正常额度 **1/3**，工程备用 **0/1**，fresh App **1/4**；单次与累计 owned-tree 均 **241.203 s**，无强制终止，剩余 PID 为空，exit 0。stop 返回、STOPPED 和 source cleanup 已观察；App.close 返回为 NOT_OBSERVED。[资源账本](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r2/V1/attempt_01/owner.json) · [停止回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6_r2/V1/attempt_01/result.json)

V1 原始逐次提交记录中，同一 Physics 的新 J2 提案相对当期实测 q 从 −32.2406 mrad 到 −34.6584 mrad，绝对值峰值 34.6587 mrad。全部 245 次提案均已提交。表中的 −34.6575 mrad 来自末次提案前的活动目标 getter。

## 自然入口、验收及后续

`run_cr12_native_bounded_training.py --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/reviewed_input.json` 选择新版；horizon、request wall、owned wall 仍由既有参数提供。自然 MultiRobotRuntime 与隔离 CameraRuntime 共用同一相机 owner 的帧接收实现、原 A2 和 mounted geometry 消费者。原 natural_input.json / unified_input.json 保留历史选择。新输入沿用四任务、六站位/IK、共享速度、10×301 mask、原测量模型与 OFF；正式输入不依赖临时 logs。本轮工作基于 main 的 `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，保留先前未提交工作，暂存区为空。[新版自然输入](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/reviewed_input.json) · [原执行域](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/unified_execution.json)

本轮定向 CPU 测试分组共 34 项通过：门控、N4、RGB-D 和正常 OFF 组 20 项，统一执行域与速度配置 4 项，nearest、观测、奖励及生命周期组 7 项，离站 producer→consumer 3 项。显式排除了 N50 的长程代表性交付用例。本轮新增的生产路径与测试包括 reviewed 输入选择、mounted 帧验证、相机与数值两个独立 reviewer、V1 隔离入口，以及实际 Journal 和扫描文件的复核。[门控及自然输入测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_reviewed_guards.py) · [自然输入加载](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [正式入口的配置选择](../../../../../../../../scripts/environments/_cr12_m2_a_representative.py)

另有一项可复现的同进程顺序差异：先运行原 N4 和 OFF 用例，再运行原 nearest 对照时，两个独立 fixture 的 authority_receipt_id 分别为 [1,2] 与 [2,3]，其余被比较字段相同。只运行 nearest 模块时 7 项均通过，混合顺序移除 R2 测试后仍可复现。Authority 的编号分配会跳过与当前事务 consume_once_token 相同的数字；此次保留了该断言、Authority 和奖励逻辑，混合顺序测试仍记为失败。[对照用例](../../../../../../../../source/isaaclab_tasks/test/test_cr12_nearest_reward_observation.py)

| 分类 | 本轮结论 |
|---|---|
| CAMERA_WORLD_GUARD_REVIEW_COMPLETE | 已完成，已分清 A、B、C 来源与时序 |
| COMMAND_GAP_GUARD_REVIEW_COMPLETE | 已完成，原保护保留 |
| EXECUTION_GUARD_SEMANTICS_RECOVERED | 限 reviewed 输入的相机采集资格，r1/t2 实测恢复 |
| DEPARTURE_NUMERIC_REPLAY_CPU_VERIFIED | 已通过，限 CPU producer→consumer |
| M3N4_R1_REPRESENTATIVE_SCAN_VERIFIED | 已通过，mounted RGB-D、WORLD、custody、正常 OFF |
| M3N4_R0_REPRESENTATIVE_SCAN_VERIFIED / M3N4_R2_REPRESENTATIVE_SCAN_VERIFIED | 均未达到 |
| M3N4_NATURAL_EXECUTION_CONFIG_READY | 配置可加载、CPU 验证；未运行完整自然 episode |

下一步最小决策是为 r0/t0、r2/t3 指定能独立区分可持续重力偏置和失控累计的物理证据，或继续接受当前执行限制。三机自然四任务成功仍缺实证，本轮未启动完整自然实验或训练，未提交 Git。
