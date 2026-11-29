# M3/N4 S2-A 自然执行准备与系统集成

2026-11-25。**建议 S2-B 首次完整实验采用外部指定 [0,2,3]，并明确指定后续 r1/t1。** 三个首站的同步参考轨迹通过抽样；在 r2 保持 t3 终姿、r0 继续 t0 的时序下，r1 能从 t2 离站并到达 t1。单独使用原 nearest 或仅指定首轮后恢复 nearest 均有具体阻断。四任务自然 Native 执行、实际墙钟、最终交付顺序仍待实验。

| 输入 | 首个真实 Resolver 的 effective（按 r0/r1/r2） | 后续参考行为 | S2-B 判断 |
|---|---|---|---|
| [actual nearest](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_nearest_input.json) | [3,2,0]，三项 Claim 均成立 | 首站运输第 5580 步拒绝 r0/r2 | 保留为基线，暂缓长跑 |
| [外部首轮＋nearest](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_external_input.json) | [0,2,3]，三项 Claim 均成立 | r2 最先退役并领取 t1，离站后目标被同伴占位阻断 | 可复现分配及规划阻断 |
| [外部首轮＋指定后续](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_assigned_input.json) | [0,2,3]，三项 Claim 均成立 | r2 选择合法 NO_CLAIM，r1 完成 t2 后领取 t1 | 优先验证完整业务链 |

### 基线、范围与文件

开工工作树为 main，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，领先上游 5 个提交，已有多项修改及未跟踪文件，暂存区为空。沿用 AgentRead 开发规范和既存成果。Actual 3/4、容量 10/300、四项任务、32 个候选视点、原工件与支架、三机 C1、共享 Carrier 速度、A2、S0/I0、W8、质量/惯量/重力/碰撞、35 mrad 保护及 PoseMonitor 均沿用既有选择。传感器选择为 trackscan_sharp49_ideal_v1、owned_drawable_rgbd_v1、rgbd_pointcloud_v1、accepted_window_v1，配合 reviewed Camera 和 T3。Actor/Critic、HAPPO、动作空间、Reward Ledger、Authority 和 failed-pair 定义沿用原实现。[S1-R1](M3_N4_S1_R1_POINT_TO_POINT_ROUTE_INTEGRATION_AND_EXECUTION_READINESS_REPORT.md) · [S1 自动准备](M3_N4_M2_B_R6_R3_AUTOMATED_EXECUTION_PREPARATION_AND_REMAINING_PAIR_RECOVERY_REPORT.md) · [R6-R2 反馈与门控](M3_N4_M2_B_R6_R2_EXECUTION_GUARD_REVIEW_AND_TARGETED_NATIVE_RECOVERY_REPORT.md)

自然输入读取同一份新的 [Execution Map](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_execution.json)、[非零离站 waypoint](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_departures.json) 和既有 [NetworkX 路线配置](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/route_planner.json)。12 条名义许可边中仅 r0/t3 的 Station/IK 和对应离站发生替换。原 routed 文件和旧失败保留。生产输入、资产依赖与实验回执分开，CLI 检查了冻结依赖中没有 logs 下的文件。下文原始回执及扫描文件在本机实验目录。

### r0/t3 自动恢复及 Native 代表性扫描

Q0 的 J2 上一活动间隙 −34.990430 mrad，下一提案 −35.010105 mrad，Physics 9 拒绝，双目标只提交 8 次。将该任务目标摘要、机器人、旧站位和旧 seed 作为一条精确排除项，保留既有四条记录。使用原 CSV、预备搜索顺序、原点到点规划器和原编译器，调用 `prepare_cr12_execution_domain.py` 的 `--pair 0 3 --departures`。搜索只处理 t3/r0，记录 483 个站位筛查，429 个 goal_blocked；找到首个通过完整复核的主方案后停止。43 个 detour 和 11 个 direct 是路线初筛计数，不能相加为成功 IK 数。[Q0 提案](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/Q0_rejected_proposal.json) · [精确排除](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_excluded_configurations.json) · [搜索及排序结果](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/recovery/preparation.json) · [依赖摘要](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/recovery/dependencies.json)

| 项目 | 新主执行方案 |
|---|---|
| AGV link origin 的 WORLD (x,y,z,yaw)，m/rad | (1.2231483612, 1.5296595747, 0.053, −1.2225251251) |
| endpoint seed，rad，J1…J6 | [−0.2486863223, 1.0700797218, 1.4048799435, 0.0283290874, −2.2550145363, −0.8654471775] |
| 任务身份 | t3 Camera / Scanner WORLD 矩阵及目标摘要保留，目标摘要以 ff9cda1d 开头；与 r2/t3 共用同一站位、seed |
| IK / 静载 | branch 0，FK 平移 3.14×10⁻¹⁶ m、转角 1.82×10⁻¹⁶ rad；新 J2 −118.904435 Nm，旧约 −134.85 Nm，新 J2 静态目标偏移 −29.726109 mrad |
| 首站 CPU | 4.631262 m detour，12,488 次提交、120 个驻稳观察间隔、6,585 步理想反馈 A2；A2 几何抽样 166 次 |
| 非零离站 | 原终姿运输包络余量 −0.478247 m。waypoint [−0.061201, 0.263342, 0.345736, 0.006972, −0.554950, −0.212983] rad；5,024 步到达，移动余量 +0.050767 m |

原位姿误差限 2 mm / 0.25°、最大关节速度 0.01 rad/s、连续 1 s，以及 35 mrad 命令间隙保护均参与验证。模型静载和理想反馈仅用于准备。[首站回放](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/recovery/r0_t3.json) · [离站回放](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/recovery/departure_review.json)

S2A0 使用 Headless/D3D12、三台 mounted CR12、三机 C1。PLAY 前以 CPU IK/FK 初始化到新站位，配置零初速度和重力平衡活动目标。PLAY 后通过实际 q/dq、ActualStartReference、DLS、Integrator、双目标提交和 getter 闭环，无逐步状态注入。Physics **242**（监视器局部步 241）到位，连续 **121** 个样本、**1.000000052 s**，位置误差 **0.078964 mm**，姿态误差 **0.005481°**，最大 |dq| **0.006397 rad/s**。245 次双目标提交，未记录首错。[实际反馈、getter 与活动目标](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/S2A0/attempt_01/feedback.json) · [冻结受控初态](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/S2A0/attempt_01/preflight.json)

r0 专属产品在 ON 后取得 SWH 264 / renderer 250 的同帧 RGB-D；mounted 来源为 Physics 243，接收于 245。独立重开 PNG、float32 深度和二进制 PLY，从记录的 view/projection 和有效光轴深度重建，转 float32 后逐点相等。640×480 共 **307,200 个有效点**，范围 **0.258191–0.306192 m**。九条对照射线中八条首交为所选蒙皮；总点数包含有效测量范围内的其他组件。保留独立 custody，随后正常 OFF。此实验验证近目标定位及真实采集；自然运输与 Authority Complete 尚待 S2-B。[RGB](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/S2A0/attempt_01/capture.png) · [深度](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/S2A0/attempt_01/depth.npy) · [WORLD PLY](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/S2A0/attempt_01/pointcloud_world.ply) · [帧元数据](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/S2A0/attempt_01/capture_metadata.json) · [独立扫描审阅](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/S2A0/attempt_01/independent_scan_review.json)

**App 账本。** 正常 1/1，工程备用 0/1，fresh App 1/2，owned-tree **319.328 s**，单次上限 600 s，累计上限 1,200 s。PLAY 291.687 s。父进程观察到 exit 0、无强杀、无剩余子进程；simulation stop 返回，观察到 STOPPED 和 source cleanup，App.close 返回标记为 NOT_OBSERVED。[owner](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/S2A0/attempt_01/owner.json) · [运行收尾](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/S2A0/attempt_01/result.json)

### 受影响的接续与共享站位

按上一任务实际参考终姿和原 float32 Carrier/AGV 关系重编译，以原运输保持和离站控制计算。双向试验其他两机停在初站。旧 4.313105 m 为历史站位结果。新结果如下。

| r0 接续 | 非零离站 | 运输 | 下一任务 A2 / 几何 |
|---|---:|---|---|
| t0→t3 | 6,351 | 7.099103 m，19,141 次提交，486 个运输样本无拒绝 | 4,932 步，抽样无拒绝。[回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/r0_t0_t3_geometry.json) |
| t3→t0 | 5,024 | 7.099103 m，19,141 次提交，486 个运输样本无拒绝 | 监视器在 6,442 步到位；3,520、3,560、3,600、3,640 步 scanner_collision 与工件检查拒绝，该接续不可判通过。[回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/r0_t3_t0_geometry.json) |
| t3→t1（nearest 参考占位） | 5,024 | 在全局参考步 24,224，用当时同伴位姿重算，goal_blocked | 未取得运输及下一 A2。[回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/nearest_r0_t1_geometry.json) |

**t3 接手。** 对每个接手机器人、每个其他前任分别用前任 t3 终姿或 t0 终姿、第三台初站及接手者初站调用同一规划器。前任保持 t3 的六种排列全部被拒：入站 r0/r1 为 goal_blocked，入站 r2 首先得到 start_blocked。r0 与 r2 的 t3 站位完全相同，r1 的 t3 站位约 (1.7381,1.5293)，同样占用邻近空间。前任改停 t0 后，同六种静态占位均取得路线，入站 r0/r1 为 detour，r2 为 direct。后一项只验证空位后的规划，未执行撤离或接手机器人的 Native 动作。任务退役本身不使 AGV 离开。[12 项有主、空位对照及 peer disks](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/shared_t3.json)

### 三机 CPU 轨迹与原保护

从真实初站参考出发，使用原编译的 Carrier/AGV 目标、运输保持、驻稳和理想反馈 A2，对齐同一 120 Hz 参考步。首站结束后保持终姿。按每 40 步并补入各相变、到位和参考交付步取样。用原 cross_geometry 检验全队；另以原 validate_team_candidates 对指定边界上一状态及下一候选的实际态、中间态、终态、两两混合组合做检查（每边界 27 组，每组 121 对）。几何输入为源资产和 CPU 参考样本。原工件及支架保留在路线与局部工件检查中。离散样本之间以及反馈造成的偏移仍待实际验证。[轨迹计算](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/geometry_review.py) · [混合候选及凸包检查](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/team_candidates.json)

**actual nearest。** 在 12 边域上，原 WORLD Scanner 欧氏距离、原 nearest、Resolver 和 Authority 得 [3,2,0]。730 个边界有 125 个拒绝，首个粗样本 5600，逐步复核在 5580 首拒，最后一个拒绝样本为 10480，10520 样本恢复。原联合候选在 5579 通过、5580 拒绝。首拒对象是 r0 与 r2 的 agv_collision/mesh；两侧各含原 2 mm 增量，最小轴向间隙 −0.453 mm。三机均处于运输，手臂保持 q=0。AGV WORLD XYZ 分别为 (3.1584,1.4739,0.053)、(−2.5698,0.8537,0.053)、(1.8512,1.7831,0.053)。Scanner 分别为 (2.9757,1.4622,2.888)、(−2.5063,0.6819,2.888)、(1.6683,1.7915,2.888)。完整 yaw、Carrier 与 Scanner 变换见原始回执。此处涉及运输路径上的车体相遇，r1 仍在远侧运输，无臂伸出占站。[真实初始与后续 Claim](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/nearest_open.json) · [并行阶段、变换与首拒对象](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/nearest_geometry.json)

用未扩张的源 AGV 凸包另求同一 WORLD 点到两组凸包所有支撑平面的最大共同内切半径。5580 为 −0.1864 m，说明首拒时两凸包仍分离；继续推演到 8000 为 +0.2475 m，共同内部存在。该值是源凸包的几何证据，无法推出实际接触力。5580 之后的轨迹是继续推进参考命令的反事实。相应调整了旧站位下 5320 步、222/728 的历史判断。[混合候选与两次凸包结果](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/team_candidates.json)

**外部首轮。** 477 个边界零拒绝，首拒为空，抽样最小同伴间隙 0.203269 m；13 个代表性边界的原全队候选全部通过，涵盖运输、驻稳、A2 与先完成机器人终姿保持。[首站三机几何](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/external_geometry.json) · [联合候选](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/team_candidates.json)

| 方案 / Pair | 运输 m | Carrier 提交 | 驻稳间隔 | A2 | 到位步 | 参考交付 D12 |
|---|---:|---:|---:|---:|---:|---:|
| 外部 r2/t3 | 1.894277 | 5,110 | 120 | 6,585 | 11,815 | 11,820 |
| 两方案 r1/t2 | 2.407906 | 6,494 | 120 | 6,051 | 12,665 | 12,672 |
| 外部 r0/t0 | 3.872795 | 10,443 | 120 | 8,004 | 18,567 | 18,576 |
| nearest r0/t3 | 4.631262 | 12,488 | 120 | 6,585 | 19,193 | 19,200 |
| nearest r2/t0 | 7.968099 | 21,484 | 120 | 7,128 | 28,732 | 28,740 |

交付步假定到位后 3 个实际间隔采集和 OFF，再向上取 D12。与实际 episode 同步、渲染等待、到位时间和排名可能不同。actual nearest 在上述反事实时序中首先释放出 r1，下一 OPEN r1 领取 t1；其离站 4,956、运输 4,975、A2 4,499 步通过抽样。此前 r0/r2 已有冲突。[nearest r1 接续](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/nearest_r1_t1_geometry.json)

第 5580 步的相邻 AGV 位姿差还给出 r0/r2 的线速度分别为 0.06054 / 0.07941 m/s，偏航速度为 +0.02509 / −0.02261 rad/s。两车在平移中同时向相反方向转向；r1 也仍以 0.01950 m/s 运输。[相邻参考步的位移、yaw 与速度](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/nearest_transport_motion.json)

### 外部动作与 t1 接续

首轮只向原动作通路提供 Task ID；真实 OPEN 的每行合法性、决策行、冲突决议、preclaim、Authority Claim、绑定及 effective assignment 继续执行。容量投影为 [1,10,301]，三机各四条边均合法。外部输入显式标识 EXTERNAL_INITIAL_ASSIGNMENT_INTEGRATION、on_policy=false；每个 OPEN 记录 external_task_ids / nearest / external_followup / forced 的实际来源。该诊断不进入训练、算法性能统计或论文优劣比较。[真实桥接](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [独立复核](../../../../../../../../scripts/environments/_cr12_multi_robot_business_review.py)

- **恢复 nearest**：参考首个交付为 r2/t3。下一 OPEN 原 nearest 返回 r2/t1，effective 从 [0,2,3] 到 [0,2,1]。原 5,024 步非零离站通过，步 16,844 读取当期 peers，目标被占，规划器返回 goal_blocked，无下一段 Carrier 提交。此处有业务许可，当前占位下缺少安全路线。[OPEN 与回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/external_open.json) · [路线拒绝及当期占位](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/external_r2_t1_geometry.json)
- **明确指定 r1/t1**：r2 先完成时，在真实合法动作中选择 NO_CLAIM，effective [0,2,−1]。忙碌的 r0/r1 继续原绑定。r1 随后完成，得到 [0,1,−1]。在步 12,672 开始离站 4,956 步，17,628 读取当时 r0、r2 占位。原规划器得到 1.844289 m direct，4,975 次提交，运输抽样 126 次零拒绝，随后 A2 4,499 步到位，抽样零拒绝。接续回放随控制器实际提交代数更新其他机器人的参考姿态，含 r0 从 A2 到终姿保持。预期交付顺序为 r2/t3 → r1/t2 → r0/t0 → r1/t1。[指定分配、实际占有和交付](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/assigned_open.json) · [动态占位接续](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/external_r1_t1_geometry.json)

业务夹具使用生产 Bridge、Resolver、Authority、交付与退役、原 Reward Ledger；设备帧、物理反馈和 D12 时间使用合成夹具。指定路径压缩为四个 D12，验证四次不同交付、四次对应奖励和一次终态 ACK，nearest 调用计数为零。独立 OPEN 复核以实际上一收据与当前源重建决策输入。该夹具无物理 C1 或真实导出，完整自然审阅仍返回 complete=false。[夹具及边界](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/claims.py) · [回执、奖励及独立范围](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/assigned_open.json)

### 协调能力与失败传播决策表

_dispatch 先准备本边界全部 Carrier/关节候选，再以共同实测源执行 _common_geometry / validate_team_candidates，成功才按各 slot 提交。共同几何拒绝发生在 setter 之前。原 callback/main owner、source、Ak 和 pending/feedback 维持各自身份。既有 Continue 表示维持绑定；退役后 IDLE_MAINTENANCE 可保持最后已提交参考；_dispatch_waiting 维持边界服务同步。没有在一台活动机器人的路线受拒时安全停车、另一台独立推进、再续原步的消费者。当前首错使全队停止。现行路线索引与源步及 route_start 相连，省略一次 setter 会令步数、返回和相邻反馈失配。[调度与锁存](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [共同保护](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) · [会话消费](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py)

| 场景 | 现有证据与处理 | 普通 Release 所缺条件 / 处置 |
|---|---|---|
| Claim 后路线不可用，尚未提交该段 | m2_route_unavailable 含任务、当前源和拒绝细节，原锁存、停止。先前非零离站可能已经提交 | 区分未动与已离站；逐设备证明当前姿态、速度、无 pending、候选未提交。Camera READY_OFF 且从未 ON 时须用实际 OFF、无数据、无回调证明，无 stable_waiting_data 取消记录可用 |
| 运输中下一候选与 peer 冲突，或固定方案无法推进 | 当前候选原保护拒绝，已有活动目标仍有物理意义；未发新目标不保证制动。单次 gap 拒绝也不自动证明该 Pair 永久失败 | 核实上一次实际 setter/getter、相邻实测反馈、相机与资源状态，建立可验证保持，明确解除请求控制权；当前代码无普通失败回执 |
| Camera 已启动，确有稳定无数据取消 | 现有适用合同可经取消、实际 OFF、持续保持及无待交付数据，在 D12 形成 R；共享 M2/N1 的特殊退让还要求 fixed-clear、当前同伴停车与退让段证据 | 复用时须满足实际 profile 的全部证据。单纯取消 Release 不产生 failed-pair，原测试允许新 Claim token 再领取 |
| 已获得有效数据 / 取消与数据竞态 | custody、收据及实际 OFF 独立有主。已有完成或确有资源丧失的 C+U 路径；存在 pending 数据时拒绝无数据取消 | 保留证据和原交付规则；不得将已采数据重标为取消 |
| 无可信源/owner、目标提交部分成功无法核定、安全停不可证、资源或设备状态不可信 | 保留原首错、停止整 App、独立记录关闭状态 | 无安全依据继续其他机器人，业务 Release 与物理停止分开判定 |

原 Authority 的 new_failed_pairs 来源是 terminal_pair_failure_signals，按 episode 与 prior_failed_pairs 合并；普通 R 不自动置位。S3 最小接口建议是在真实执行消费者发出带 attempt、绑定、源时钟、最后提交/反馈、失败阶段的回执。D12 用当前保持、OFF/从未 ON、无数据竞态、控制权交接和同伴状态作验证，再由 Authority 消费相应信号。临时占位与有证据的 Pair 终结应分别分类，下一 OPEN 沿原 mask/Resolver 领取。没有生成新的 Release、failed-pair 或 Reassign。[Adapter 终态及交付](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_execution_adapter.py) · [failed-pair 原合同](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_lifecycle_transition_contract.py) · [取消、竞态与重领测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_lifecycle_execution_adapter.py)

如需活动运输让行，最小设计是由现有 owner 在当前实测边界提出可验证保持候选，与同伴下一候选共同过原几何保护；仅 setter 返回且相邻反馈消费后递增该机器人的路线索引。全局时钟、D12 时间代价继续走，绑定保持。恢复时重新核对真实位姿、速度和未消费路线，未能建立安全保持时走真实失败。此为 S3 设计，S2-A 未加入交通调度机制，未授予 EXISTING_EXECUTION_COORDINATION_VERIFIED。

### 自然入口、独立审阅与资源预算

三个新输入均经实际 `run_cr12_native_bounded_training.py --surface-input` 解析，在 supervisor 创建目录和进程前截获；验证输入与资产 SHA、内存及 JSON 重载、子进程环境和预算绑定。补齐新版输入的 profile、JSON 规范表示与外部提案来源，按 H 计入 PLAY outer-update 预算；S2 完成四任务后进入原终态收尾，旧单请求暂停仍按原合同。独立审阅使用冻结的 N4 场景与分配合同，原物理、数值、业务、控制权 reviewer 继续运行；另从原 journal 对照逐 D12 奖励、transition / receipt / token、下一 OPEN、已写 RGB-D、末次 ACK 与三机 C1 admission。事后入口为 `_cr12_m2_a_representative.py --review <attempt_01>`。本轮没有可作整段独立审阅的自然 Native journal。[CLI](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [nearest 加载](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/cli_nearest.json) · [外部＋nearest 加载](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/cli_external.json) · [指定后续加载](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/cli_assigned.json) · [收据与文件复核](../../../../../../../../scripts/environments/_cr12_surface_delivery_review.py)

供 S2-B 单独授权时采用的参数（本轮仅 CPU 加载）：

```powershell
& C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s2_b_assigned/attempt_01 --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/s2a_assigned_input.json --surface-horizon 30000 --surface-request-wall-s 28800 --surface-owned-wall-s 46800
```

关键链为 r1/t2 的 12,672 步，加 4,956 离站、4,975 运输、4,499 A2，得 27,102 步；按 3 个采集/OFF 间隔和 D12 对齐，末次参考交付 **27,108 步**。r0/t0 的 18,576 步并行发生。建议 H=30,000（2,500 个 D12），给参考终态留 2,892 步。单请求最长参考约 18,576 步。实测旧自然 r1/t13 为 7,113.968 s / 7,090 outer，约 1.00 s/outer；此次受控近目标为 291.687 s / 245，约 1.19 s/outer。以每间隔约一次 outer 外推，参考关键链约 7.6–9.0 h，H 用满约 8.4–9.9 h。建议单请求墙钟 28,800 s（8 h），PLAY 46,680 s，owned-tree 46,800 s（13 h）。这些是调度预算；三机同时提交、图形阻塞、日志带宽、首次准备和 OFF 后到 D12 的既有 10 s 墙钟收尾都可能提前触发失败。现有 W8、到位、OFF、请求收尾限值保持原判据。[本轮时间](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/S2A0/attempt_01/result.json) · [历史自然时间](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/episode_000/result.json)

单独为事后审阅安排 **3–6 h**。历史两份约 6 GB 原始日志的整段独立审阅读取分别为 2,300 s / 6.30 GB、1,966 s / 5.90 GB；复杂度受活动机械臂数、数值重放和磁盘影响。日志逻辑体积参照本轮 106,319,465 B / 245 和旧自然 6,303,556,820 B / 7,090，折合 H=30,000 时约 **12–25 GiB**。三机活跃、多个收据和失败诊断可明显增大，建议同卷预留 **50–60 GiB**，审阅原地读；检查时 E: 空闲 **71.4 GiB**。磁盘压缩收益未计入预算。[历史审阅读取和耗时](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/m2_b_independent_review.json)

### 验证及停止状态

三个输入也经过 `run_multi_robot_baseline` 的实际 runtime factory，在 CPU 替换外层 App 循环后构造三个 slot，恢复冻结场景、核对规划策略身份和账本路径。独立审阅的公开入口对空的 CPU 测试 journal 正确选择 M3/N4，并返回未完成；替换一份软件收据的 Authority ID 后，账本联查拒绝该收据。[运行消费者加载](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/runtime_entry.json) · [空 journal 负例](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/cpu_empty_journal_reviewer/attempt_01/s2_natural_independent_review.json) · [收据负例](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/assigned_open.json)

七个相关既有 CPU 测试文件共 33 项通过，覆盖准备、routed 及历史 N4/N50、真实初始 OPEN、奖励观测、点到点和非零离站数值重放。新增配置/终态/归档六项与原共同几何零写入一项共 7 项通过；另跑取消、边界证据丢失、数据竞态三项，通过 10 个子例。CPU 独立受控扫描复核使用实际原始帧与测量文件；软件业务夹具和理想反馈轨迹均保持相应证据等级。[新增回归](../../../../../../../../source/isaaclab_tasks/test/test_cr12_surface_integration.py) · [原非零离站与数值回放](../../../../../../../../source/isaaclab_tasks/test/test_cr12_departure_numeric_replay.py)

本轮支持 R0_T3_AUTOMATED_RECOVERY_CPU_VERIFIED、R0_T3_REPRESENTATIVE_SCAN_VERIFIED、NEAREST_CONCURRENT_GEOMETRY_REVIEW_COMPLETE、ORDINARY_EXECUTION_FAILURE_INTERFACE_REVIEW_COMPLETE、EXTERNAL_INITIAL_ASSIGNMENT_CPU_VERIFIED、M3N4_NATURAL_INTEGRATION_PLAN_PREPARED。外部指定后续方案在所查时序下未见必须先修复的路线阻断；实际 r1/t1 扫描和动态接触、10 s 收尾、全程数值/业务独立审阅仍待证。普通失败恢复及活动运输让行留待 S3 审阅。阶段停在 S2-A；H=6000 诊断、完整自然 episode、训练和 Git 写操作均未执行。
