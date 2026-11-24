# M1-R1 · M3/N50 正式控制与连续执行的 CPU 补证

2026-11-22 · **PARTIALLY_VERIFIED / NOT_NATIVE_VERIFIED**。r1/t13 和 r2/t46 在 N15 数值方法下，用原扫描目标和原命令保护取得理想反馈到位。r1 又取得 t13 扫描终态 → 非零运输姿态 → t41 站 → t41 扫描到位的连续**运动**证据。把同一时间轴交给当前请求状态机，t13 在定位局部步 **3121** 报 POSE_TIMEOUT，比到位步 **8761** 早 5640 步。因此本轮完整、同时钟的双任务 Lifecycle 执行见证为 **0**。

| 层级 | 证据 |
|---|---|
| 名义运动学 | 冻结 M1 的原目标、站位和三条代表边的参考分支。两个求解器的端点最大逐关节差 < 3.3×10⁻⁷ rad |
| 理想反馈控制 | A0 的三项首错全部精确复现。A2 两项到位，一项在端点桥接时被原关节余量拒绝 |
| 有限源几何 | 比较轨迹覆盖始末及每 40 步的实际命令反馈位姿，检查本机、工件与停驻 peer。r1/t13 另有逐命令加密核对，见第 3 节 |
| 合成业务接口 | 独立合成窗口中 t13 正常交付、双退役、下一 OPEN 排除 t13，r1 领取 t41。时间对齐的真实请求逻辑另在 3121 超时，收据为零 |
| Native 物理 | 本轮 App、Stage、物理步、真实设备 getter、训练次数均为 0 |

[上轮 M1 报告](M3_N50_M1_CPU_DOMAIN_READINESS_REPORT.md) · [CPU 原型](../../../../../../../../scripts/environments/analyze_cr12_m3n50_recovery.py) · [代表性完整命令](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/r1_t13_A2.npz) · [运动接续](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/chain_r1.json) · [设备与 Authority 分层结果](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/device_boundaries.json) · [待审生产方案](M3_N50_M1_R1_MINIMAL_PRODUCTION_CHANGE_PROPOSAL.md)

## 1. 输入和实验身份

以当前工作树源码为准。分支 main，HEAD `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`，已有 M1 分析脚本、测试、候选数据、历史报告及导航改动。仓库内检索到 AgentRead 的工作约定。读取原 M1 map、150 行 sidecar、站间排程和定向测试。Actual 3/50，容量 10/300。定位回放用 H120 场景对象读取静态身份；另建 H30000 的 CPU 场景用于独立接口试验。定位步数和下面的时间并非 H120 训练结果。

| 冻结输入 | SHA-256 |
|---|---|
| M1 candidate map | 6f0db4adca3985a2fed21b02457f95453358205a1f07ef9f750d8854ffec6b9f |
| M1 pair_evidence.json | 281a299c58b227c93d77e2d0d8d825b70c28e9841c4ea10f38f2276a01ea59bb |
| M1 reference_schedule.json | 78da31a6b19815eff4908c5d7d39477165ee0bd8d491267222674d773e62669f |
| 原 N50 taskset；派生 fixed-lift0 URDF | 5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e；7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9 |

三项独立对照均从本机所选 Station、q=dq=previous=0、generation 0 起算，另两车在原始站停驻。r0/t20 的站 xy 为 (4.935650,−0.470403)、yaw=π；r1/t13 为 (−4.967946,−0.075233)、yaw=0；r2/t46 为 (−0.677486,3.019470)、yaw=−π/2；z 均为 0.053 m。每份 JSON 给出完整 WORLD goal、站、q0/dq0、原限位、选中 seed 符号、原端点、实际分支和近似假设。连续运动段另取前一编译路线的 float32 终点，独立重算首定位，保留细微安装/量化差异。[M1 原数据目录](../../../../../../../../scripts/environments/configs/cr12_m3n50_m1_cpu_v1/)

## 2. 正式控制实际计算什么

1. `load_training_scenario` 留用基础 Layout-B 身份。首站接管和续站 `retarget_positioning` 均由 `make_reference` 分派。受控分派的 `enabled` 比对一个特定 controlled scenario_id；技术 map 里的一条站位或 seed 不会切换算法。
2. 正式 `TaskJointArcReference` 在实际 AGV base 上，由 q0 的第三关节各扰动 ±0.001，分别以 WORLD Scanner 平移残差和旋转向量残差做有界 least_squares。关节域原上下限向内 0.02 rad，选与 q0 欧氏距离较小的端点；solver success/模型残差属诊断。命令发布还需实际保护。
3. 五次函数 s(u)=10u³−15u⁴+6u⁵，u 从 0 到 1。名义 q=q0+sΔq，dq=30u²(1−u)²Δq/T。Training 的 T=20 s，参考经 FK 转 WORLD Scanner，到 T 时直接给精确扫描 goal；nominal dq 没有直接写入 drive。定位总窗 26 s。
4. `MultiRobotArmSession.prepare` 在普通分支对**当前步**参考调用 `numpy_dls_actual`。命名的六臂列经过 actor/COM 参考点识别及坐标变换。用实际 base 内的 EE 平移/轴角误差 e，计算 δ=Jᵀ(JJᵀ+0.01²I)⁻¹e，qIK=qactual+δ。本轮以源模型 actor Jacobian、URDF COM 及精确下一步跟踪替代 Native 反馈。
5. `CommandIntegrator.propose` 查实际硬限位及速度，查 qIK 的向内 0.02；再查 max|δ|≤0.035。未量化提案为 previous+2dtδ，其与 actual 的差≤0.035、与 previous 的差≤0.00125；float32 后重复查，差分速度≤0.15 rad/s。只有 commit 通过才推进 previous/generation。Native 的 setter→读回→commit 事务在 CPU 用相同量化值模拟。实际速度守卫是 0.25 rad/s。
6. `PoseMonitor` 在提交后的反馈计数；跟踪参考平移 >0.03 m 或角误差 >5° 连续 12 步为 DIVERGENCE。终相对原 WORLD goal ≤0.002 m、≤0.25°，实际最大速度 ≤0.01，累计 ≥121 点且跨度 ≥1 s 才到位；还保留进展及总时限判定。
7. N15 `ActualStartReference` 从同一实际 q/base 起算，指定单 seed，从向内舍入的 float32 可表示域解端点，检查端点对原 goal 的残差。弧长按可用前馈速度定步，之后 120 步桥接模型端点和精确 goal，再给 600 步定位余量。`propose` 用**前一步**参考求 δ，加上当步名义增量 ff，形成 previous+ff+2dtδ。弧段 ff 为两步名义 q 差，桥接段为相同实际状态对两个参考的 DLS 差，稳定段为零。A2 直接调用这套现存数值函数、原命令守卫及对应时序 monitor。seed 取 A0 已选端点用于锁定可比分支；真实 N15 Probe 的三条历史 seed 没有移作通用配置。

[参考分派](../../../../../../../../scripts/environments/_cr12_demo_reference.py) · [N15](../../../../../../../../scripts/environments/_cr12_reselected_control.py) · [会话 prepare、retarget、hold](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [DLS](../../../../../../../../scripts/environments/_cr12_task_station_planar_handoff.py) · [Integrator / Monitor](../../../../../../../../scripts/environments/_cr12_pose_control.py)

## 3. A0 / A1 / A2 控制对照

A1 仅改变离线参考时间和与之匹配的 monitor 行政窗口。使用 A0 的完全相同端点、命令律和最终 goal，主对照弧长与 A2 相同，保留 6 s 稳定余量、原误差和命令阈值。另在 t20 做一个低速 A1，检验更慢参考能否通过定位。A2 同时改变反馈参考时刻及前馈，因而对这两项的独立收益仍无单因素估计。A3 未启用，已有结果能区分本轮的两项主要假设。

| Pair | A0：弧步数 / 首断 | A1：弧步数 / 首断 | A2：弧步数 / 结果 |
|---|---|---|---|
| r0/t20 | 2400 / 398，raw 0.035194 rad | 8538 / 3362，连续 12 步参考误差超界 | 8538 / 8541，桥接期 qIK 第 5 关节距硬限 0.0199999492 rad，原 0.02 检查拒绝 |
| r1/t13 | 2400 / 398，raw 0.035197 rad | 8521 / 3406，DIVERGENCE | 8521 / **8761 到位**，73.008 s，稳定 121 点 / 1 s |
| r2/t46 | 2400 / 382，DIVERGENCE | 8225 / 2568，DIVERGENCE | 8225 / **8465 到位**，70.542 s，稳定 121 点 / 1 s |

r0 的低速 A1 把参考峰速降到 0.030 rad/s，弧长 22,758 步，第 22,878 步达到 WORLD goal，终差 0.106 mm / 0.00855°。独立几何观测在第 14,800 步首次记录非相邻自碰包围检查未获分离，全段有 203 个失败采样。此行继续算至末端只为拆分数值到位与几何结果；整条运动无法授予几何见证。相同 nominal IK 分支也不要求闭环实际 q 沿同一关节弧。

**直接拒绝和原因。** 三个 A0 名义峰速依次为 0.28447、0.28393、0.27404 rad/s；M1 全域约 0.240–0.284。PD 配置的 0.2 rad/s 由 author 换算为 PhysX maxJointVelocity。这个量、0.15 的已提交速度上界和参考导数有不同消费者。A0 首错时实际最大已提交速度分别只有 0.06967、0.06968、0.06158。理想反馈下，如果正式命令通过 raw 守卫，仅靠 2dtδ 的名义速度每轴上界约 2×0.035=0.07 rad/s（另有量化误差）。三项 A1 降到约 0.07997，仍在尚未到端点时先触发 monitor。两项 A2 在可比弧段时序、几乎重合的端点下显著减小滞后；t20 的更慢 A1 又能通过到位监视。这些结果支持参考时间尺度与反馈命令律的共同作用。奇异构型、分支、碰撞和真实 drive 对每一条边各占多少，尚无证据分解。[PD 配置](../../../../../../../../scripts/environments/configs/cr12_pd_runtime_reference_v1.json) · [生产 author 与几何](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py)

**CPU_POSITIONING_WITNESS。** r1/t13 A2 最终误差 0.000559 mm / 2.13×10⁻⁷ rad，六关节绝对行程合计 6.8425 rad；r2/t46 分别为 0.00148 mm / 6.16×10⁻⁷ rad、6.6316 rad。两条已提交命令的最大差分速度均约 0.07997 rad/s，原限位、raw、提案、步长和 monitor 均通过。实际执行从未取得 Native Jacobian、接触、驱动响应或相机帧。每个 NPZ 的 commands 为 [已提交步, q或dq, 6] 的 float32；拒绝的提案只在 JSON 记账。JSON 给出弧时长、参考比例、终误差、关节行程、各项最大值、观测步和首错。首步、每 1200 步及停点保留 qref/dqref、Scanner reference、ff、DLS raw、candidate、previous、ideal actual、监视器状态。给定参数和完整命令可重建中间步。[r1 数值明细](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/r1_t13_A2.json) · [r2 数值明细](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/r2_t46_A2.json) · [t20 低速反例](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/r0_t20_A1_slow.json)

N19/N21 历史 r1/t29 在 Physics 4018 触发的是**累计 candidate−actual**；本轮 t20/t13 的 A0 首错是 **qIK−actual** 超限，累积差只有约 0.000587 rad。N30 的高构型撤速只完成 66/120、保持 0/240；N31 恢复的是诊断序列化。实际响应与理想轨迹的距离、关节 3 上的驱动力学机制仍为 UNKNOWN。本轮没有重放大型 raw，也没有把受控 Probe 成败计入本轮三项对照。[N21](../20261120/LIFECYCLE_MRTA_S3_C2_N21_JOINT_TARGET_READBACK_AND_NATIVE_DYNAMICS_OBSERVATION_REPORT.md) · [N31 对齐和历史缺口](../20261120/LIFECYCLE_MRTA_S3_C2_N31_HIGH_CONFIGURATION_RESPONSE_ALIGNMENT_AND_SIDECAR_REPAIR_REPORT.md)

接续前另对 r1/t13 A2 做了全命令几何复核。从合格初态出发，对全部 8761 条理想命令的中点与终点调用源几何，包括本机保守自碰、Carrier、地面、工件以及两台停驻机器人的交叉几何。**17,522/17,522 点通过**。这覆盖全部离散控制区间的两个采样点；两点之间连续扫掠、真实资产装配与接触仍未知。记录保存与所审 NPZ 对应的 SHA-256。[加密核对](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/r1_t13_A2_geometry.json)

## 4. 运输包络与 B1

使用生产 integrated_demo 包络。坐标系为当前 AGV link 原点与轴，由其逆变换将各部件送回机体坐标。冻结上下界分别为 (−0.527,−0.430000031,−0.053)、(1.05,0.43000006104,3.30) m；固定体内余量 0，移动件 0.020 m，数值容差 10⁻¹⁰ m。xy 基于底盘外形及获批的 +x 扩展，z 来自地面和零位模型顶部加余量。测试对象是 agv、elevate、base_link、link_1–6、scanner 共十个部件的 visual/collision 局部 AABB 并集，再按当前 FK/Native body poses 变换。壳体外线缆和未知附件不在模型内。

`validate_current_geometry` 对 ARM_POSITIONING、保持与允许的 IDLE_MAINTENANCE 记录 containment 诊断；对 TRANSPORT_JOINT_HOLD 保留硬条件。它同时查本机其他几何条件。超出表示保守部件包围体及其余量未被运输盒包含。不能据此声称精确实体有接触。M1 的 45 个端点是 nominal IK；R1 两个到位的 ideal actual q 也在各自扫描站超出；Native Complete 时的 actual q 仍未知。完成后的 `_begin_route` 先基于当前 Carrier/AGV 编译到新站的包，再把当前实际 q 交给 `begin_transport_hold` 锁定。[包络定义](../../../../../../../../scripts/environments/_cr12_transport_envelope_contract.py) · [部件来源](../../../../../../../../scripts/environments/_cr12_transport_envelope.py) · [实际相位消费者](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

B1 限于三任务各两个 M1 站、正负两个第三关节 seed，共 12 项。三个选用站均能取得端点，六个分支却均无运输包含；只取精确 WORLD goal 锁定的 EE/Scanner 刚体变换，scanner 部件单独的最小剩余余量已为 **−0.2725 m**。这部分对实现同一精确 EE 位姿的其他臂分支也成立。三个原始备选站这一项为 **+0.0025 m**，两 seed 在各站均未通过原 goal 端点条件。尚不能排除其他站的其他 IK 解。没有扩展为新一轮全域搜索。[B1 每次 seed、站及几何结果](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/station_audit.json)

## 5. B2 与 r1/t13 → t41 连续运动

r0 的量化到站复算仍在第 8541 步被关节余量拒绝，保留首错后转向同批已到位的 r1。按 M1 中该机可用的短转场选 t41。B2 固定底座，从实际理想扫描终态出发，在同一次出站臂轨迹中查两个已生成的非零构型。40% 弧步的离站余量 −0.170425 m，30% 处为 +0.126508 m。后者的 FK 是离站过渡参考，原 t13/t41 扫描目标均未变。以该点作为 seed，在当前实际 q/base 起算 N15 型受控轨迹；保持同一个 controller、previous 和 generation，逐步通过原命令检查。中间过渡按已有定位几何规则离线检查，正式 Runtime 暂无这个相位。

| 阶段 | 数值证据 |
|---|---|
| 原始站 → t13 | 0.239212 m，903 提交加 120 停车观测。生产编译结果的实际量化终点用于建臂参考，其他机器人在其初站 |
| t13 定位及稳定 | 8761 步；同一臂会话 generation 0→8761。实际到位 q 约 (0,1.30889,1.71965,0,−3.02854,−0.78540)，离站最小移动余量 −0.272499 m |
| 时间对齐的运动假设 | 在原位逐步保持 20 步，到业务 interval 9804 的 D12 边界；此段仅表示合成设备尾部所留的运动时间，收据情况见第 6 节 |
| B2 原地离站 | 7372 步、61.433 s，generation 8781→16153。末 q 约 (0,.21339,.28036,0,−.49375,−.12805)，最终运输相位判定通过，最小移动余量 **+0.126508 m** |
| t13 → t41 | 编译直线 0.130261 m、yaw 变化 0，903 提交；原 q_hold 每步提案、commit，generation 16153→17056。工作空间点及原运输包络抽查通过 |
| t41 定位及稳定 | 从上述实际 q/dq、实际量化站、同一个控制器续算 7154 步；稳定 121 点，最终误差 4.29×10⁻⁷ m / 1.93×10⁻⁷ rad，generation 24210 |

运动时间合计 25,233 intervals，约 210.28 s；前述证据没有包含 t41 的拍摄。有限几何覆盖各臂段的首末和每 40 步、两次基座运输的首末和每 40 个提交点。工件用生产源包围检查，自碰沿用源 OBJ 支撑细化，跨机包含停驻 peer 的臂和 Carrier。量化基座按名义固定安装，真实接触/误差与连续扫掠未实测。[首段和转场指标](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/chain_r1.json) · [离站全关节命令](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/r1_t13_B2.npz) · [下一站定位命令](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/r1_t41_SECOND.npz)

## 6. 正常交付、重新领取和真实的接口断点

**时间对齐试验。** 用候选 map 通过原 Bridge 让 r1 领取 t13，原 `MultiRobotCameraTeam.bind` 建立 `SingleViewRequest`。按 motion 的原始局部顺序逐步传入请求，ideal dq 同一轨迹，设备一直 OFF。业务原点 3、运输/停车 1023 条，同 clock 的第 3121 个臂反馈对应合成 Physics 4147。原请求在 MOVING_OFF 拒绝，POSE_TIMEOUT，pose_steps=3120、total_steps=3960，收据 0。控制单元独立到位需要 8761 步。这是请求消费者的单独 CPU 复现，并未声称整套 Runtime 一定最先在这里失败；原 Training 自身的定位预算也只有 3120 步。[原请求及预算](../../../../../../../../scripts/environments/_cr12_single_view_capture.py) · [绑定](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) · [试验结果](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/device_boundaries.json)

**SYNTHETIC 接口试验，独立时钟。** 另起 CPU fixture，以显式合成的稳定、fresh RGBA 和 OFF 反馈完成 t13。在完整 D12 的 fixture step 15，Authority 产生 completed、acquired=true、receipt_id=1；Camera 和 Adapter 各退役一次。下一 OPEN 对所有机器人关闭 t13，r1 正常领取 t41，claim token 从 0 到 1，goal/capture ID 同步更换。此收据只属于该独立设备 fixture。因此当前结果支持两个任务之间的运动衔接和业务接口各自成立，尚缺同一版本、同一时间轴上的完整见证。

**所有权。** 正常 Complete 在该 D12 的 guard、持有数据、OFF 和物理边界满足后，由 Authority finalize 形成；随后 exact delivery、Camera retire、Adapter retire，开放下一次分配。无新任务时 `enter_idle` 锁定上一条已提交 q，承担维护保持。当前实现只持原姿，无法承担移动式离站。建议把未来的 B2 放在**下一请求已 Claim、底盘尚未开始运输**的间隙，由现有机器人 slot/session 在新 owner 下持底座、保持新相机 OFF、执行受控过渡。上一任务的已交付收据继续有效，新任务占有者在此期间 forced Continue。若过渡失败，沿用原失败收尾并留存下一任务执行失败；没有证据可以补发上一任务失败、伪造 Release 或标记下一任务 Complete。

## 7. 16 个零支持任务

仅归类 M1 站位记录。每项至少有一条从某机器人初始站通过的底盘路线；其他机器人仍可能被工件或停驻 peer 挡住。所有 16 项的每一个被查站都出现非相邻自碰包围检查拒绝；未记录工件独立拒绝、地面独立拒绝或 Carrier 独立拒绝。记录的“接近向内限位”表示存在端点距硬限约 0.02 rad，不能由它单独推定全分支不可达。

| M1 同站端点结果 | 涉及任务 | 其他定位证据 |
|---|---|---|
| 所有试站都未同时满足平移、旋转容差 | t1、14、16、17、34 | t1 共五站，其余各三站；均曾接近向内限位 |
| 有一站满足端点容差，但仍遇自碰包围拒绝 | t3、5、6、8、12、18、19、30、33、40、45 | 其中 t3、t45 无接近向内限位的记录 |

这 16 项没有 R1 逐步控制试验，控制轨迹和真实接触原因未知。B2 解决扫描结束后的离站，无法消除发生在定位期间的自碰或目标残差。后续若审阅同意，可各选一个残差主导和一个几何主导例，先定位 shape 对、再查原目标的有据替代站或分支。[逐项统计](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/station_audit.json)

## 8. 复算、改动和结论边界

新增独立分析模块、定向测试、紧凑 CPU 轨迹/JSON、本报告和最小生产方案；更新两份 AgentRead 导航。证据放在本机 ignored 的 logs/scan_assignment 中，新的 checkout 需用工具重算。每种模式可传 `--output` 指向新的证据目录。下列模式均使用 CPU Python，脚本在构造场景前安装原 cpu_context，测试复用合成设备夹具。[分析器](../../../../../../../../scripts/environments/analyze_cr12_m3n50_recovery.py) · [定向测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_m3n50_recovery.py)

```powershell
$pythonR1 = 'C:/isaacenvs/isaac45_harl/python.exe'
$studyR1 = 'scripts/environments/analyze_cr12_m3n50_recovery.py'
0..2 | ForEach-Object { & $pythonR1 -B $studyR1 --robot $_ --mode core }
& $pythonR1 -B $studyR1 --robot 0 --mode slow
& $pythonR1 -B $studyR1 --robot 0 --mode audit
& $pythonR1 -B $studyR1 --robot 0 --mode chain
& $pythonR1 -B $studyR1 --robot 1 --mode chain
& $pythonR1 -B $studyR1 --robot 1 --mode dense
$env:CR12_R1_DEVICE_OUTPUT = 'logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/device_boundaries.json'
& $pythonR1 -B -m pytest -q -p no:cacheprovider source/isaaclab_tasks/test/test_cr12_m3n50_recovery.py source/isaaclab_tasks/test/test_cr12_m3n50_cpu_domain.py
```

最终两份定向测试 **10 passed in 14.03s**，各 5 项。命令存档采用 NumPy 压缩数组，无 pickle。测试实算 A0、两种 0.035 拒绝、轨迹读回与每步 float32 速度、端点/稳定条件、B1/B2、技术 map、原 Camera 首错、正常合成交付和下一领取。初版 N15 合成 sample 漏传 dq，接口在首提案前报 KeyError；补齐实际理想 dq 后才产生正式 A2/链路证据。分相几何是同一数值运行的独立观测，故保留了低速 A1 的控制成功和几何失败。

生产约束净增量 0。候选动态时序、N15 跨 profile 复用、离站阶段、请求时间合同调整均只在设计或离线原型中出现。正式 PD、控制、Camera 条件、碰撞、运输包络、Pair/Station map、Lifecycle、Resolver、Reward 与 HAPPO 未作生产修改。未执行 Git 写操作或清理历史数据。进入 M2 仍需审阅拟运行版本的定位时序与真实请求时钟、离站 owner 和原几何，并在批准后针对有限真实任务核对 drive 跟踪、相机交付及下一任务接管。
