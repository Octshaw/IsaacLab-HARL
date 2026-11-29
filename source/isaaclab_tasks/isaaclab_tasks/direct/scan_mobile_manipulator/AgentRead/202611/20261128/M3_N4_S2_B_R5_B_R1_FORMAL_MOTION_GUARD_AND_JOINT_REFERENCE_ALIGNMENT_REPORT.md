# S2-B-R5-B-R1 · 正式运动门控与关节参考对齐

**D 的首错属于运动中的真实跟踪超差。** 从合法定位入口连续回放 79 个已提交并反馈的间隔，在同一源 2189 复现 DIVERGENCE。R8、A 都能在历史局部夹具中最终停稳，但采用同一正式运动检查时，分别在源 314、344 首次被拒绝。已将该检查接入后续局部 WORLD waypoint 定位。此次验证全部在 CPU 完成。

| 核心问题 | 核验结果 |
|---|---|
| D 实际比较什么 | 实测 WORLD link_6 × Scanner 外参，与定位入口冻结 AGV 基座上的 FK(segment.joint(已消费局部步))。另将实测 Scanner 与固定 task goal 比较，供终点到位和无进展判定。 |
| 与已消费关节参考是否一致 | D 全部 79 笔的命名轴 q_ref、dq_ref 均与正式时间律的 float32 提交值逐值相等。首错拍提交 q_ref 的 FK 与 monitor 参考差约 **0.00000202 mm、0.000000149°**；同拍实际 Scanner 到提交参考 FK 为 **43.267571 mm、3.019622°**。微小差异来自 float32 提交与双精度参考。 |
| 首错是否原样复现 | r2/t3，源 2110 初始化，源 2177 计数 0，2178 计数 1，2189 计数 12。原监控状态、首错类别和生产反馈字段一致。 |
| 历史局部轨迹覆盖什么 | R8、A 分别在运动局部步 73、103 反事实拒绝；后续真实保持记录保留原局部验收意义。两条记录均没有正式 Claim、WORLD 桥接业务切换、捕获或退役上下文。 |
| 已共享什么 | 正式会话和局部 waypoint 均使用同一 WORLD 参考选择、同一反馈观察入口和原有 PoseMonitor。局部使用自身冻结轨迹和目标，原有限观察范围继续约束取样。 |
| 修复与未知 | 修复的是局部定位覆盖缺口及观察到期的结果标注。D 的提交配对、阶段、参考和原判据均得到验证。现有数据不能唯一解释跟踪误差的动力学来源。实际驱动力矩及真实饱和状态仍为 UNKNOWN。 |
| 将来若另行授权 | 最小问题是新局部入口在实际 Native 回调顺序中能否从真实运动入口、消费同一参考，于首个连续超差窗口锁存并停止提交。可用一个已有局部固定 waypoint（如 R8 的 r1/t2，仅覆盖原初始化至首错）检验。此次没有启动实验。 |

## 三类 WORLD 位姿与命令配对

名义轴序 joint_1 至 joint_6，q 为 rad，dq 为 rad/s。扫描位姿取 WORLD 下的实际 link_6 乘固定外参 T_ES（平移零、绕末端 z 轴 +135°）。已按各自冻结的 SHA-256 核对 fixed_lift0 六轴 URDF。FK 从 WORLD 的 AGV body 起算，该姿态已经包含 Carrier 至 mounted articulation 的关系。当前位置反馈采用**当拍实测 AGV**和 q 重算；参考 FK 采用**定位入口冻结 AGV**。三次记录中，独立实际 FK 对原生实际 Scanner 的最大位置/角度差依次为 D 0.001454 mm/0.000052°、R8 0.001672 mm/0.000091°、A 0.001842 mm/0.000086°。[运动学与外参](../../../../../../../../scripts/environments/_cr12_pose_control.py) · [输入及源码身份](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/identities.json)

表中 A 为实际 Scanner，B 为已提交 q_ref 的 FK，C 为正式 monitor 所用 WORLD 参考。每拍验证 WORLD 向量 (p_A−p_B)+(p_B−p_C)=p_A−p_C；旋转以相对旋转矩阵复合验证，再分别取最短角。CSV 保留三个 WORLD 差向量、三个位置/姿态误差、实际 FK 校验、提交源与日志序号。

| 轨迹 / 反馈源 | A→B mm | B→C mm | A→C mm | A→C ° | 连续超差 |
|---|---:|---:|---:|---:|---:|
| D / 2177 | 29.372011 | 0.00000140 | 29.372012 | 1.964146 | 0 |
| D / 2178 | 30.440847 | 0.00000059 | 30.440848 | 2.043956 | 1 |
| D / 2189 | 43.267571 | 0.00000202 | 43.267569 | 3.019622 | 12 |
| R8 / 314 | 44.913146 | 0.00000026 | 44.913146 | 3.173330 | 12 |
| A / 344 | 38.524697 | 0.00001423 | 38.524685 | 3.933569 | 12 |

正式调用链为 MultiRobotArmSession.prepare → joint_reference(segment, local_n) → FormalServoTeam.prepare/commit → 原生 Physics → 同 owner 的 getter 反馈 → MultiRobotArmSession.observe。提交时保存 command_id、源时钟及 float32 q_ref；源必须与对应提交相邻，命令 ID 必须等于上一反馈计数加一。独立提取按 robot/owner、proposal/commit 的同一 mounted 源、反馈的 prior_step 和本次源引用关联，再检验 getter；D 另核 arm_positioning_feedback.last_committed 及 session_command_id。其 scanner 是实际位姿，reference 是该命令局部步的 WORLD 参考，monitor 中的 position_error 是相对固定目标，reference_position_error 才对应运动失跟。首错拍 monitor 字段为空，因为 observe 抛错；本轮从前文恢复状态后计算该拍。[会话反馈](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [显式伺服提交](../../../../../../../../scripts/environments/_cr12_formal_servo.py) · [关节时间律](../../../../../../../../scripts/environments/_cr12_standard_joint_servo.py)

ActualStartReference 从实际 q、实际 AGV 和既有选定 IK 端点生成同步 quintic。其通用 pose(k) 在弧后有 120 拍，由 endpoint 向固定 WORLD goal 插值。**正式显式伺服分支实际取 fk(joint(k))**，关节弧结束后该参考保持 endpoint；monitor 仍按 reference_steps=arc_steps+120 切换到终点判定，固定 goal 仍用于成功条件。D 记录的 IK endpoint 与 goal 残差约 0.0000372 mm、0.00000226°，首错发生在弧中。未改变这两种已有定义。[参考生成](../../../../../../../../scripts/environments/_cr12_reselected_control.py) · [正式参考选择](../../../../../../../../scripts/environments/_cr12_demo_reference.py)

| 记录 | 初始化与首条运动（提交源 → 反馈源） | 弧终点 / 下一拍 / 可开始累计终点窗口 |
|---|---|---|
| D | 2110 定位入口不消费运动反馈；命令 1 在 2110 提交 → 2111。命令 79 在 2188 → 2189，实测 18.241668 仿真秒。 | 局部步 518 / 519 / 638，Native 均未到达。CPU 边界单测单列。 |
| R8 | 240 个起点保持后，源 241 冻结运动基座；241 → 242。 | 736 → 737 / 737 → 738 / 源 857。 |
| A | 同样由自身源 241 冻结运动基座；241 → 242。 | 742 → 743 / 743 → 744 / 源 863。 |

R8/A 后两列的源来自原有弧末及固定终点样本。将前 120 个已有弧后间隔映射为显式模式的参考时段，未插入运动命令、补帧或构造生产桥接事件。二者沿用本次选定的正式检查语义，分别使用自己的 reference.npz 和固定 WORLD 目标。历史 q0 与运动入口实际 q 的微差照录，未改写 q_ref。R8 源 303、A 源 333 开始连续越界；两者的正式状态均在进入桥接和无进展检查前锁存。历史局部窗口 R8 为源 1464–1584（弧后第 847 间隔完成），A 为源 1147–1267（弧后第 524 间隔完成）。表格与 CSV 中首错之后的行仅表示旧夹具的真实运动，formal 状态停止推进。[D 逐拍](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/D_alignment.csv) · [R8 逐拍](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/R8_alignment.csv) · [A 逐拍](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/A_alignment.csv)

## 门控表

| 原检查 | 实际比较、单位与状态 | 正式 Runtime / 历史局部 / 未来 waypoint |
|---|---|---|
| 时钟和归属 | owner、已提交命令、同机真实下一 Physics 源。monitor 局部步从 1 连续递增，elapsed=当前仿真时间−段入口；与 k×1/120 s 的容差 1e−5 s。入口步 0 无运动反馈。 | 正式和局部都有原 effort 配对；旧局部未推进运动 monitor，新入口只在该反馈和几何已消费后调用一次。 |
| 实速与上游保护 | 实测六轴 max(abs(dq))，候选上限 2.00 rad/s；关节硬域、挂载、接触、实际/预测/相邻几何沿用原 owner。PoseMonitor 在失跟之前检查速度和 guards_passed。 | 正式及旧局部均有当拍源/速度保护。旧局部 ActualOnlyController 检查 actual，不负责该 WORLD 失跟判定。 |
| 运动失跟 | 实际 Scanner 与当拍运动 WORLD 参考。位置 **>30 mm 或**最短姿态角 **>5°**，同一个计数器加一；两项均回界即清零，连续第 12 拍锁存 DIVERGENCE。运动、桥接计时和终点定位中，均持续至到位或首错。 | 正式定位/离站调用；旧 waypoint 无此运动期回放；新 waypoint 在定位段调用。阈值来源为项目 PoseMonitor 实现，此次材料未给出厂家标定或动力学推导。 |
| 终点无进展 | 到达 reference_seconds−1e−6 s 起，用固定 goal 的归一化误差 ρ=max(位置/2 mm，角度/0.25°)。从首次终点源起每满约 1 s 检查；ρ>1 且 ρ>0.9×上次基准即锁存 NO_PROGRESS，否则更新基准。 | 正式/新局部均复用；旧局部仅有有限保持观察。真实反事实前缀均未到此阶段。 |
| 稳定窗口 | 同一固定 goal，位置 ≤2 mm、姿态 ≤0.25°、最大实速 ≤0.01 rad/s；三者同时成立且进入终点阶段才计数，出界清零。至少 121 样本且跨度 ≥1−1e−6 s。按既有段额度处理 TIMEOUT，原局部有限观察范围不延展。 | 正式/新局部由 PoseMonitor 处理；旧局部从弧终点即可累计。正式到位后的捕获保持继续由原业务检查接管。运输和普通 idle 均无此 WORLD 目标检查。 |

失跟与无进展均按首错锁存；新段创建新的 monitor。D 源 2189 的局部步 79，稳定计数 0，无进展时钟尚未建立。软件 effort getter 的含义仍限于已提交请求。[PoseMonitor 与稳定窗口](../../../../../../../../scripts/environments/_cr12_pose_control.py) · [原局部 R6 说明](../20261127/M3_N4_S2_B_R5_A_R6_SHARED_SERVO_LONG_MOTION_LOCAL_NATIVE_VALIDATION_REPORT.md)

## 接入、验证与证据边界

- **纯共享提取。** 正式会话沿用原阶段分派、锁存、owner、目标及控制提交，提取 feedback_reference 和 observe_positioning。用 D 冻结文件 SHA 核对提取前源码，保存原 observe 方法；直接调用旧、新正式反馈方法及新的局部 waypoint 回调，对同一已准入 CPU 样本逐步比较完整 monitor 字段和状态。D 79 步、R8 73 步、A 103 步的首错与计数完全一致。[旧方法片段](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/repro/historical_observe.txt) · [CPU 比对入口](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/repro/check.py)
- **有行为变化的局部修复。** WaypointRuntime 在第一笔运动提交前取真实 AGV，复用冻结数组的 joint(k) 和原 FK、PoseMonitor、Timing。起点预保持不计入运动；检查在已有反馈与实际几何之后、下一笔提交之前执行。观察满额仍未达窗以独立的耗尽事件封存；有 motion 序列不再足以给出 waypoint 达窗。reader 区分新合同和历史 endpoint-only 记录。Carrier、idle、正式扫描保持和 MRTA 阶段保留各自原接口。未新增等待或调节任何阈值。[局部回调](../../../../../../../../scripts/environments/run_cr12_waypoint_observation.py) · [局部适配](../../../../../../../../scripts/environments/_cr12_bounded_motion.py) · [独立消费者](../../../../../../../../scripts/environments/review_cr12_waypoint_observation.py)
- **边界与异常输入。** 同一 D 段生成 CPU 理想反馈，另置 1 mm 的目标差以区分桥接 WORLD 轨迹与显式 FK。旧正式、新正式、新局部均在 518/519 时无终点计数，第 638 步计 1，第 758 步首次达 121。错误 owner、错源、将未生效的下一提交配到本拍的对照均被拒绝；额外核对位置/姿态交替越界、回界复位、无进展和实速保护。独立 reader 经真实回调格式回放理想与失跟两种纯 CPU 输入，分别在弧后第 240 间隔达窗及第 12 步拒绝。原正式/标准伺服测试 4 项通过；测试替身补齐了既有 profile 字段。上述测试不授予新的运行资格。[状态与边界结果](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/cpu_checks.json) · [消费者测试](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/reader_checks.json)
- **历史与当前版本。** D 用已审 Journal 的源 2041 索引定向读取后段，从 2110 的定位初始化连续消费；过去的单遍完整审阅提供全文件身份。本次只重算所读范围的 digest。R8/A 各做一次顺序提取并核对整份 Journal 哈希，保存实测源时钟、q/dq、WORLD 基座及 link_6、实际提交参考和关联序号的压缩缓存。两次本地加载回执与各自 frozen 的软件增益、源码哈希吻合；R8 与 A 的局部运行入口文件历史哈希不同，报告分别绑定其实际回执。旧轨迹的运动期正式判定均为本轮离线反事实。既有 R4 输入及标准伺服配置仍匹配历史哈希。[历史状态复算](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/historical_replay.json) · [D 身份](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/D_identity.json) · [R8 身份](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/R8_identity.json) · [A 身份](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/A_identity.json) · [共享版本清单](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/identities.json)
- **复算方式。** 从工程根用项目 Python，以 scripts/environments、source/isaaclab、source/isaaclab_tasks 作为 PYTHONPATH。在本机证据目录的 repro 下，replay.py 直接读取紧凑缓存，check.py 和 check_reader.py 执行定向 CPU 检查；仅重建缓存需要 extract.py 与原 Journal。这些 logs 资料依赖本机保留的文件。[缓存提取](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/repro/extract.py) · [逐拍复算](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r1_guard_reference_alignment/repro/replay.py) · [传感器业务与历史首错基线](M3_N4_S2_B_R5_B_SHARED_SERVO_REGRESSION_CARRIER_SPEED_AND_FULL_NATIVE_ACCEPTANCE_REPORT.md)

`NATIVE_APP_COUNT=0` · `SERVO_GAINS_UNCHANGED` · `MOTION_LIMITS_UNCHANGED` · `GUARD_THRESHOLDS_UNCHANGED` · `FULL_M3N4_NATIVE_NOT_STARTED` · `TRAINING_NOT_STARTED` · `NO_AUTOMATIC_FOLLOWUP_JOB`
