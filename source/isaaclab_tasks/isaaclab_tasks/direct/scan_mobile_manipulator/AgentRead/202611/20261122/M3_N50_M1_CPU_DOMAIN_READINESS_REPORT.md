# M1 · M3/N50 正式训练合同与 CPU 任务域审查

2026-11-22，E1，Actual M=3、N=50，Capacity 10/300。**Classification：PARTIALLY_VERIFIED / NOT_NATIVE_VERIFIED。** 45 条边具备限定首站路线、名义 IK 和采样几何证据，覆盖 34 个原任务。11 项具有两机选择权。三段首请求的几何排程已经编译。正式控制下的完整任务排程和连续两次执行仍缺见证。此 map 用于离线审阅。

| 交付 / 证据层 | 结论 |
|---|---|
| IMPLEMENTED | 独立离线构造器、兼容原 schema 的候选 map、150 行 sidecar、排程与转场明细、定向测试 |
| CPU_VERIFIED | 原任务和目标逐项一致，正式消费者可重读，容量 mask、共享选择、合成正常交付后 OPEN 及已完成任务的排除均走现有代码 |
| CPU_SUPPORTED_CANDIDATE | 45 个初始站位关系；端点残差及五点几何合格。每条边的控制递推和离站证据另列 |
| PARTIALLY_VERIFIED | 三个首段、三条独立站间编译样本及 728 条名义转场分析；可用的完整任务序列长度仍为零 |
| UNKNOWN / NOT_NATIVE_VERIFIED | 其余可替代站位、动态装载/接触、真实反馈、采图、并发执行及 on-policy 完成。无本轮 Native 样本 |

[离线工具](../../../../../../../../scripts/environments/analyze_cr12_m3n50_domain.py) · [候选 map](../../../../../../../../scripts/environments/configs/cr12_m3n50_m1_cpu_v1/cr12_layout_b_m3n50_cpu_candidate_v1.json) · [150 行证据表](../../../../../../../../scripts/environments/configs/cr12_m3n50_m1_cpu_v1/pair_evidence.json) · [参考排程、自由度和成本](../../../../../../../../scripts/environments/configs/cr12_m3n50_m1_cpu_v1/reference_schedule.json) · [本轮设计依据](M3_N50_TASK_DOMAIN_AND_EFFECTIVE_NATIVE_TRAINING_DESIGN.md)

## 1. 仓库身份与正式输入

基线 `main`，HEAD `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`，本地领先 4 个提交。仓库检索到的工作约定在 AgentRead。开始时工作树已有设计报告和两处导航修改。原 CSV `component_mesh_jittered_n50.csv` 的 SHA-256 为 `f18ee898395e872037e93ff80659e6d480dc89b92460aee8da42bcbb7e2351eb`，规范 taskset 为 `5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e`。派生 URDF 为 `7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9`。工具从正式加载器恢复三台车和 t0–t49；读入原工件 OBJ、scale、注册、挂载与 50 个独立 goal hash。H120 仅供 CPU 对象构造，不能容纳此处任何一次完整首程。

`T_WF=T_VC=I` 定义源注册。先获得所需 Camera WORLD，再按同一安装关系解 Scanner WORLD 和 link_6 EE。测试逐项复核 `T_WS @ T_SC = T_WC`、原 Scanner 矩阵及每条候选 goal 摘要。站位四元组是 WORLD 下 AGV link 原点的 x、y、z（米）和 yaw（弧度）。正式技术文件只含 r0/t0、r1/t29、r2/t2。CPU 载入候选需显式给 execution file。[任务编译器](../../../../../../../../scripts/environments/_cr12_scan_task_input.py) · [场景加载器](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py) · [原技术文件](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_technical_validation_pairs_v1.json)

## 2. Training 与 Controlled Probe 的实际分派

| 组件 / 调用位置 | 正式 Training | N15 Controlled | 行为差异 | 影响可行性 | 仅 Probe 语义 | 统一需求 | 最小处理 |
|---|---|---|---|---|---|---|---|
| TrainingConfig → LayoutBTrainingScenario / compile_execution_inputs | 原 Layout-B ID，独立 execution JSON，显式允许集合，按 H/12 给每机请求额度 | controlled ID，在配置中固定三对首请求、站位及每对 seed | 有 | 初始和后续选择不同 | 固定首请求是 | 无需统一选题 | 沿用正式 map 和 sidecar |
| _load_geometry / make_request | 从同一 CSV、工件/安装和请求 ID 得到目标；三机独立初站和命名空间 | 原任务 ID、目标与初站，替换指定执行站 | 站位有别 | 改变可达、路线、成本 | 否 | 保持目标同源 | 逐目标验 hash，单独传站位 |
| _preclaim_validate / _begin_route → compile_trajectory | 实际 Carrier packet、AGV 位姿与挂载关系，首程查初站，续程查该机合法站，最短 yaw、直线五次时间律，校验资源 | 同一编译器和 Layout-B 速度策略；按首请求和 Probe 合同给资源 | 主算法相同 | 站位、起点和额度会影响 | 首程配额是 | 复用现有算法 | CPU 名义包验证六个代表段 |
| make_reference / 端点 | TaskJointArcReference 从实际 base/q 出发，q3±0.001 两 seed，限位内缩 .02，选离 q0 最近的解；参考末点切回精确 goal | ActualStartReference 从实际 base/q、actual limits 和指定 seed 单分支求解，float32 向内域、末段桥接 | 有；两者均以实际初态起算 | 是，残差、分支和弧长不同 | 指定三条 seed 是 | 条件性 | 保留逐请求分派，见第 7 节 |
| MultiRobotArmSession.prepare / DLS / monitor | 当前时刻参考、实际 EE/Jacobian 的 numpy_dls_actual、原 CommandIntegrator，20 s 参考 / 26 s 定位总额 | 前一参考误差反馈加名义增量前馈，按弧长和原限值推导时序及 monitor | 有 | 是，控制拒绝和跟踪能力不同 | 否 | 存在复算反例，需审议 | 若批准，先复用版本化运动实现 |
| validate_current_geometry / _check_geometry | 地面、自碰与 Carrier，原 AABB/OBB 快路和 Layout-B 非相邻未分离对的顶点细化；Carrier 用原轴向间隔 | 同一自碰细化，另给 Carrier authored cube OBB 证明 | 有 | 是，仅在粗包围盒不分离时 | 否 | 未发现必须普迁的证据 | 按具体失败形状再比较；保留原 offset |
| _common_geometry / workpiece / cross_geometry | 当前和预测共同候选、三机间检查、源形体及 Native 接触。定位/保持和运输对 envelope 处理不同 | 同一基本几何原则，附加受控场景细化 | 部分 | 是 | 否 | 复用现有分相 | CPU 用源 OBJ/FK；实际 USD/接触待核 |
| finish_block / _begin_route / begin_transport_hold | D12、合格采图/OFF、Authority exact delivery、退役 → 新 OPEN。新领取使用当前实际 q 固定作运输 hold | Probe 可在有限目标后封存，不能证明日常同机多次领取 | 有 | 接续有独立物理条件 | 仅提前封存是 | 复用正式业务链 | 查实际离站 q 和 envelope |
| 行政预算、观察、学习 | 训练 H、K、updates 及原 Camera/业务条件 | 固定首请求、诊断窗、特定受控预算/长墙钟，部分后继 Probe 提前收口 | 有 | 影响可观察长度；无几何证明力 | 是 | 无 | 保持在 Probe 范围 |

[正式运动参考](../../../../../../../../scripts/environments/_cr12_demo_reference.py) · [受控参考](../../../../../../../../scripts/environments/_cr12_reselected_control.py) · [控制事务](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [通用运输编译](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) · [几何分派](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py) · [Runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [N15 记录](../20261119/LIFECYCLE_MRTA_S3_C2_N15_CONTROL_STATION_BUDGET_INTEGRATION_REPORT.md)

## 3. 150 条 Pair 的证据与重点任务

`rows` 以 (robot_id,task_id) 唯一索引；`trial` 指向同文件的站位来源、坐标、三条初始路径和共用运动学结果。`ideal_tracking` 描述控制递推，Native 前缀指向当时的历史站位。排程文件按机器人、前任务、后任务补充转场。全表继承顶层合同、URDF 摘要和未知项。未开放的边保留原 ID 和评估记录。

| 历史初始粗筛 | 本轮 CPU_SUPPORTED（首站几何） | 保留 SUPPORTED_CANDIDATE | UNKNOWN |
|---|---:|---:|---:|
| SUPPORTED_CANDIDATE，49 | 33 | 16 | 0 |
| UNDETERMINED，101 | 12 | 0 | 89 |
| 合计，150 | **45** | **16** | **89** |

全 Pair 层级的 EVIDENCED_INFEASIBLE 为 0。对具体站位、q 分支、控制递推或运输保持的拒绝另有记录。NATIVE_PREFIX_VERIFIED 是另一维度，三个技术 Pair 有 N19 运输/定位前缀，同时 r1/t1 有 N7 历史失败前缀。原 48/50 的粗筛覆盖与本轮 34/50 采用不同条件。正式域没有任何一条新边获得 Native 完成收据。

只考察基准站、可用的历史技术站，以及从未修改 EE 解算的局部 xy=(0.90,−0.15)/(1.10,−0.15) 站位；五项重点另查 yaw±60°、x=.95。其余任务首个通过路线候选的站位若臂检查通过即停止扩展。共 146 次站位试算，三台同型 CR12 在同一 WORLD 站共用名义 q0=0 的 IK/FK。对每台车分别算首段到工件 XY 外包矩形的最小距离和到两台静止 peer 的最小距离，扣除源 AGV 外接圆半径 0.680168 m 或双车半径。沿 q0→q1 取 0、¼、½、¾、1 五处；记录精确关节余量、端点误差及原限值、十个碰撞件和工件 enclosure。自碰细化使用源 OBJ 凸包极点的支撑投影；实际 composed USD 的形状、运行时 q/dq、接触和连续扫掠仍待验证。此处源几何筛选和 2 mm / 0.25° 端点比较仅用于标注离线证据。原训练端点解算器没有新增残差门控。[源几何](../../../../../../../../scripts/environments/_cr12_collision_refinement.py) · [自碰细化](../../../../../../../../scripts/environments/_cr12_authored_collision_refinement.py) · [原工件](../../../../../../../../scripts/environments/_cr12_layout_b_workpiece.py)

| 任务 | 可审阅结果 |
|---|---|
| t23 | 原零候选。r0 的 +60° 替代站和 r1 的同 yaw、x=.90 站分别留下 0.257 / 0.312 m 底盘至工件净距；两臂名义端点均在容差内。r2 选站首段穿过工件包围矩形。 |
| t43 | 原零候选。r0 的 +60° 站、r1 的同 yaw、x=1.10 站分别留下 0.422 / 0.326 m 净距。r2 检查的路线没有获支持。 |
| t1 | r1 的原站端点残差 32.64 mm，四个替代站中最小 9.13 mm；五站均遇到末端自碰包围检查拒绝。仍保留历史粗候选。N7 r1/t1 在 Physics 1397 定位 DIVERGENCE，整队完成 0。其他站与分支仍未知。 |
| t29 | r1 同 yaw、x=1.10 的站初始路线 0.391 m，端点达到容差。N19/N21 在历史 controlled 站的 Physics 4018 命中 0.035 rad 累积命令差，N20/N21 定位到 joint_3；驱动力根因未知。本站位新的控制测试见下。 |
| t2 | r0、r2 对同一目标和同一 controlled 来源的站位各有初始路线，底盘至 parked peer 净距 0.820 / 3.143 m。两条边在同一初始 OPEN 均可选。N19 r2 仅到 4,016/5,880 个运输目标。两机各自完成扫描及故障后异机接手仍无证据。 |

[N7 原失败](../20261119/LIFECYCLE_MRTA_S3_C2_N7_LAYOUT_B_FIRST_REQUEST_NATIVE_RETEST_REPORT.md) · [N19 原拒绝](../20261120/LIFECYCLE_MRTA_S3_C2_N19_LONG_RUN_WALL_BUDGET_AND_FIRST_REQUEST_NATIVE_RETEST_REPORT.md) · [N21 实际读回](../20261120/LIFECYCLE_MRTA_S3_C2_N21_JOINT_TARGET_READBACK_AND_NATIVE_DYNAMICS_OBSERVATION_REPORT.md)

## 4. 任务选择、负载与代价

下列三行完整列出每任务的候选机数。每机分别有 20、18、7 项，逐机清单在排程 JSON 的 `legal_tasks`。

| 候选机器人数量 | 任务 ID |
|---|---|
| 0 台，16 项 | 1、3、5、6、8、12、14、16、17、18、19、30、33、34、40、45 |
| 1 台，23 项 | 0、4、7、9、10、13、20、21、22、24、25、26、28、29、32、36、37、41、42、44、46、48、49 |
| 2 台，11 项 | 2、11、15、23、27、31、35、38、39、43、47 |

在投影至 10×301 的**真实初始合法行**中，三台车有 20/18/7 项可选及容量 NO_CLAIM=300，11 项同时向两台车开放；7 个 padding 机器人无决策，50–299 为任务 padding。34 项内 23 项由静态关系唯一指定，11 项有跨机改派的静态空间。忽略运动先后，仅分配共享项就有 2¹¹ 种归属，不能据此估计可完成的 Episode 数或冲突率。几何序列推演的四个全空闲 OPEN 分别有 (20,18,7)、(19,18,7)、(19,17,7)、(19,17,6) 项；四个状态的 12 个真实机器人行全部有多任务选择。三段分别假设活跃机器人持有任务，期间为 forced Continue。全空闲各行中的“仅 NO_CLAIM”和“NO_CLAIM + 唯一任务”均计 0。作为边界例，若只余 t2 和 16 个零边任务，r0/r2 各剩一个选择、r1 仅 NO_CLAIM；若 34 项皆已完成，只余零边任务，三机只剩 NO_CLAIM。这些为静态条件计算，抵达这些局面的物理路径未知。

在正式动作逻辑中，NEEDS_ASSIGNMENT 且有一个或多个合法任务时，NO_CLAIM 可由策略主动选择；合法目标为零时，唯一 NO_CLAIM 槽是 forced NO-OP，DVM=false。EXECUTING 行以 forced Continue 保留既有任务。合成正常完成测试另外走一次正式 Bridge、Camera custody/OFF、Authority、exact delivery，下一 OPEN 一台重新有多个选项，另两台仍持有任务、DVM=false，已完成任务对三行均关闭。这是独立的合成窗口。P1-B 的历史 M2/N4 实测仅 4/748 个真实 Actor 行有效；本轮量化 M3 的可选内容，实际随时间的 DVM 占比、竞争仲裁次数及负载收益仍未知。[动作与 DVM 分派](../../../assignment_event_policy_decision.py) · [Lifecycle Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [P1-B 实测](LIFECYCLE_MRTA_S3_EXP_P1_B_HEADLESS_MULTI_UPDATE_NATIVE_PILOT_REPORT.md)

**同任务两机的代价**。每个单元为“机器人 / 初始 Scanner 到目标距离（m） / 名义运输提交数”。生产 cost_matrix 按当前实际 Scanner WORLD 到目标的欧氏距离计算；这里使用相同公式和名义初始 FK。运输计算使用 Station 直线长度 d、最短 yaw 变化和 Layout-B 的 v_max，运动 intervals 为 max(900, ceil(max(900h, 1.875d/v_max, 1.875|Δyaw|/0.15)/h))，提交数再加 3，h 为 Native float32 时间步。第一程还有 120 个无提交停车观测 intervals。编译抽查与全部名义估算在数据中分别标注。[成本源码](../../../../../../../../scripts/environments/_cr12_multi_robot_fixture.py) · [速度时间律](../../../../../../../../scripts/environments/_cr12_planning_speed_margin_policy.py)

| 任务 | 第一机 | 第二机 | 任务 | 第一机 | 第二机 |
|---|---|---|---|---|---|
| t2 | r0 / 4.113 / 12144 | r2 / 2.742 / 5880 | t11 | r0 / 6.805 / 19163 | r1 / 3.833 / 11168 |
| t15 | r0 / 5.078 / 13871 | r1 / 5.738 / 15400 | t23 | r0 / 5.677 / 13085 | r1 / 5.063 / 13644 |
| t27 | r0 / 4.915 / 14030 | r1 / 5.864 / 16320 | t31 | r0 / 4.310 / 12618 | r1 / 6.326 / 17659 |
| t35 | r0 / 4.562 / 13116 | r1 / 5.952 / 16516 | t38 | r1 / 4.162 / 12229 | r2 / 2.381 / 3857 |
| t39 | r0 / 6.821 / 19286 | r1 / 3.934 / 11592 | t43 | r0 / 5.283 / 12253 | r1 / 5.367 / 15002 |
| t47 | r0 / 5.910 / 16782 | r1 / 4.601 / 13107 | | | |

t23 有直接的排序反转。Scanner 代价偏好 r1；r0 站位路线 4.853 m、转角 −0.524 rad，r1 为 5.060 m、+1.571 rad；r0 少 559 次运输提交。按每项较短首程把 34 项分给三机，任务数 (16,11,7)，提交数累加 (100776,44399,21402)；按较长首程分则为 (14,15,5) 和 (89178,115302,11665)。这些是相同初态下的反事实负载，不能按此给出 makespan。采集还依赖稳定保持、目标专属 fresh RGBA、OFF 和收据，实际成本未知。正式 observation、cost 和 Reward 均沿用原定义。

## 5. 正式控制递推和排程的断点

对几何首段及重点共享边共 10 对，用相同的 `make_reference`、`numpy_dls_actual`、`CommandIntegrator.propose/commit` 和 `PoseMonitor.observe` 做理想反馈复算。输入为原 URDF COM、解析 actor Jacobian、名义实际站和零关节。每次提交成功之后把下一读数设为已提交 float32 q/dq；没有误差注入、实际下位机或 PD 动力学。这是可以单独重放的控制反例。

| 结果 | robot/task（首次触发的定位局部步，从 1 开始） |
|---|---|
| Raw DLS update exceeds 0.035 rad，提案未提交 | r0/t2 (400)、r0/t20 (398)、r0/t43 (399)、r1/t13 (398)、r1/t29 (429)、r2/t2 (400) |
| DIVERGENCE，已提交后的参考跟踪误差连续 12 步越界 | r0/t23 (388)、r1/t23 (385)、r1/t43 (407)、r2/t46 (382) |
| POSE_REACHED | 0/10。其余 35 条首站几何边未逐步递推，结果 UNKNOWN |

r1/t29 此次拒绝的 raw DLS 增量为 0.0351874 rad；历史 N19/N21 检查的是已累计命令与实际关节的差值。两个量都涉及 0.035 rad，触发位置和原因不同。所有 45 条名义分支的最大关节五次弧线参考峰速在 0.240–0.284 rad/s；这一指标是参考弧的变化率，直接命令另经反馈和限幅检查。与真实关节失稳、真实发生碰撞或全机器人不可达有关的结论均未取得。为降低计算费用，此处停止扩展理想递推；现有十个反例已足以判断候选 map 的训练用途。[DLS](../../../../../../../../scripts/environments/_cr12_task_station_planar_handoff.py) · [命令与监视器](../../../../../../../../scripts/environments/_cr12_pose_control.py)

**排程目标为 50 项。** 每次优先选择离站状态受支持且累计名义运输负载较小的未分配任务。一次只移动一台车，其余车停在当前站；已选车的以后位置及 q 取该段名义端点。暂假设成功交付才演算下一次可领取集合。因此下面是三个互不重复的首程几何见证。结合实际控制复算，当前完整扫描见证为 0，完整两任务序列也为 0。

| 序 | 机器人 / 任务 | 从 (x,y,yaw) 到 (x,y,yaw)，全部 z=.053 m | 长度 / yaw 变化 | 编译提交数 | 控制层首断 |
|---|---|---|---|---:|---|
| 1 | r0/t20 | (4.7276,−0.4350,π) → (4.9356,−0.4704,π) | .211 m / 0 | 903 | 局部 398 |
| 2 | r1/t13 | (−4.7289,−0.0852,0) → (−4.9679,−0.0752,0) | .239 m / 0 | 903 | 局部 398 |
| 3 | r2/t46 | (−0.2633,2.7038,−π/2) → (−0.6775,3.0195,−π/2) | .521 m / 0 | 1407 | 局部 382 |

每段对移动底盘和名义机械臂各取五点，停车 peer 使用该序的实际假设位置、已选名义 q。调用三机 `cross_geometry`，每点覆盖三组各 121 个逻辑形状对；三段各自最小轴向分离下界为 3.214、2.726、2.554 m。共 30 个采样点。初始路径全面筛查采用底盘圆盘；上述抽样才包含三机臂和 Carrier 的交叉形状。连续碰撞、真实安装微差和多机同时移动的可行性仍未知。[共同几何](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py)

| 路线证据范围 | 本轮结果 |
|---|---|
| A 初始 | 150 行都有选定 trial 对应的首段几何和时间律。45 条满足初始路线、端点与定位五点条件；排程的 3 条首段正式编译。 |
| B 后续 | 按每机当前可选集形成 20×19 + 18×17 + 7×6 = 728 个有向非自环。固定另外两车在各自初站，688 条底盘平面筛查通过，40 条与工件/peer 圆盘筛查不相容。逐起点取所选名义 q1，再按运输相位检查，45 个离站状态全部报 original_envelope_not_contained。故 728 条共有这个条件性反例。 |
| C 静态 mask 可产生、仍未完整验证 | 3 条站间段另有正式编译包；725 条仅有名义距离、转角与时间律等计算。728 条均无端到端运输保持、下一站真实定位及采图成功见证。即使下一 OPEN 可领取，执行仍取决于刚完成任务的实际姿态。 |
| D 占用与时序 | 贪心序列另按更新后的停车位置筛过 42 条不同后续候选，起点由假设交付给出。其他机器人移动、站位被占、双机交会时序和任务间相互等待未知。保守包围拒绝不证明物理接触。 |

代表性站间样本的 Scanner 距离取前一精确 goal 至下一 goal（真实反馈可有残差）。r0 t0→t2 为 3.453 m，对应站间 4.840 m、+π/2、13,051 提交；r1 t9→t11 为 2.900 m，对应 4.420 m、+π/2、11,919；r2 t2→t10 为 2.808 m，对应 2.804 m、0、7,562。三条编译均接受名义起点和路线；三条前任务 q1 均未通过离站保持。其余 47 项和所有原始站位在排程侧表可逐项追溯。

`_begin_route` 在真实同边界 delivery 后调用 `begin_transport_hold`，锁定当前实际 q；`_common_geometry` 将 session.phase 传给 `validate_current_geometry`。定位、采图及 idle 时 transport envelope 属诊断量，进入 TRANSPORT_JOINT_HOLD 才要求 contained。名义 q1 因此在两个阶段有不同结果。实际完成时的 q、可能的冗余姿态或另一个站的折叠构型仍未知。当前静态 Pair Mask 无从表达该相位与前驱差异。

## 6. 测试、运行身份及可复核文件

在仓库根目录，以 `C:/isaacenvs/isaac45_harl/python.exe` 运行下列命令。生成器仅载入 CPU 模块，使用既有 cpu_context 禁止 Native 模块；定向 pytest 复用 M3 合成设备夹具和正式 Bridge，无学习采样或优化。

```powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B scripts/environments/analyze_cr12_m3n50_domain.py --output scripts/environments/configs/cr12_m3n50_m1_cpu_v1
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -m pytest -q -p no:cacheprovider source/isaaclab_tasks/test/test_cr12_m3n50_cpu_domain.py
```

生成器 exit 0。最终定向测试 **5 passed**。分别覆盖 (1) 全部 ID、原成像变换和 hash、150 行与 map 的精确成员关系，(2) 10×301 正式 mask、共享边和全部 150 项生产距离，(3) 一次合成 M3 正常交付及其下一 OPEN，(4) 排程去重、缺口、728 条转场清单、六条代表路线成本和离站包络复算，(5) 从头复现 r1/t29 理想跟踪原始拒绝。构造期间有一次测试读取尚在更新的旧版排程，缺少转场字段；最终结果来自生成结束后的文件。定位复算中的 10 个运动失败为研究结果。业务 Complete 测试的合成物理/设备输入没有计入扫描完成统计。[定向测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_m3n50_cpu_domain.py)

新增一个分析脚本、一个定向测试、一份候选 map、两个证据 JSON 和本报告。两份导航加入本轮入口。候选 map 文件字节 SHA-256 为 `6f0db4adca3985a2fed21b02457f95453358205a1f07ef9f750d8854ffec6b9f`。保留原设计、历史失败、技术 map 和配置默认值。生产约束净增量 **0**；这次的离线候选筛查、成本、抽样和观测均未注册为动作或执行门。Isaac App / Native Physics / GUI / HAPPO / 新 M2/N4 实验次数均为 0。Git 只读检查分支、HEAD、工作树差异和索引；本轮 Git 写操作 0。

## 7. 待批准事项与 M2 代表性验证建议

| 已定位问题 | 不处理的影响 | 最小方案与调用位置 | 替代方案 / 行为影响 | 约束和批准 |
|---|---|---|---|---|
| 原 Training 参考/控制在 10 个名义首请求上均提前拒绝 | 用这批几何边直接训练时，策略即使选对任务也可能在运动层中止，难以解释分配质量 | 先在 CPU 对同一 station/goal/seed 做配对复算。若支持，新增显式 Training 运动版本，由 LayoutBTrainingScenario 冻结标识，_cr12_demo_reference.make_reference 和 MultiRobotArmSession.prepare 复用 N15 实际初态参考、previous-reference DLS 和原守卫；numeric reviewer 同版重建。候选 seed 必须按 pair 有来源，受控三请求字典不能通用 | 更小的候选是维持原命令算法，仅将这版参考的弧长/时序配成逐任务参数后实测；现有证据未证明仅延时就够。两种方案都可能改变定位时间、预算和实际轨迹，历史技术版本独立保留 | 不建议松 .035、速度或碰撞标准。生产分派、时序及 reviewer 修改均须用户批准 |
| 完成后 q 原样保持进入运输，与 45 个名义端点的原 envelope 不相容 | 开放下一领取后仍缺同机第二段物理见证，单靠改首请求控制无法解决续接 | 首选离线查原目标的其他站位/分支，使结束 q 自然满足现有运输包络。若无解，另案在 _begin_route / begin_transport_hold 前设计受控的离站收臂，用现有反馈和几何核对；明确设备 OFF、receipt、所有权与实际开始运输的顺序 | 可先把研究限定为首请求技术验证并明确此范围。收臂会增加业务时间和状态转换，需重新审查预算、收据同边界和 replay | 不建议从运行时删除 envelope，也不加动态 mask。新增运动阶段有生产行为影响，须单独批准 |
| 16 项零边、688 条仅底盘可过而缺连续执行证据 | 50 项终态不可由现候选 map 覆盖，余下任务可能只见 NO_CLAIM | 对零边逐类看 trial 失败位置，先用原站/有界 yaw、局部 xy 及已有 branch 做小批离线复核；16 项已试各站均至少有一处定位几何失败。优先检查边界形状、经真实配置可用的细化，以及折叠终态 | 仅在同一形状/姿态出现 Training 粗包围拒绝且 N15 authored OBB 提供分离证明时，再提 _cr12_mounted_transfer_scene 的版本化 Carrier 分派。目前没有支持全局迁移的正据。复杂绕行规划收益未知 | 不扩展当前硬约束。增加搜索范围、切换生产几何或改变论文任务域另议 |

**阶段选择。** 当前可提交 GPT 独立审阅。正式 M3/N50 Native 域验证尚缺至少一个能按拟运行版本通过 CPU 逐步定位的代表请求，以及一个有可审查前驱 q、运输包络、站间路线和新目标的连续请求。若目标是全 50 域，还缺 16 个原任务的首站证据及完整排程。候选替代方案先用同站、同原目标和同一未放宽的守卫做可比 CPU 复算。

若日后另获 M2 授权，优先从通过复算的短单机首请求取真实运输→定位→稳定→fresh RGBA/OFF→Authority delivery 见证；用 t2 比较两个可选执行者的首程，用 t23 或 t43 检查替代 yaw、工件与 peer 间距，保留 t29 为高构型负例对照。同机第二次领取需核对上一笔退役、离站实际 q、运输反馈和下一次 OPEN。以相同 request/claim/goal 关联收据、当前目标与反馈；没有真实完成就按实际前缀报告。H120 仅 1 业务秒，最短首段已有 903 次提交和 120 个停车观测；试验预算应据获证路线、定位及 Camera 时间单独估算。此轮停在 M1，等待独立审阅。
