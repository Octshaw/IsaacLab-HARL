# S4-C-R1 · CR12 运输底盘架构与重构可行性评估

2026-11-30　｜　**S4-C-R1-CARRIER-ARCHITECTURE-AND-REFACTORING-FEASIBILITY-ASSESSMENT-COMPLETE-AWAITING-GPT-REVIEW**

## 决策摘要

**建议选 B。保留带载运行已有实测的 Carrier、固定挂载和动态 CR12，将此次正式修改限于运输工作档、确定目标包的输入检查，以及消费这些数值的运行时和独立审阅入口。** 对生命周期研究，直接收益来自缩短几米路线上的加速、转向与停车时间。B 与仅改参数的 A 采用相同参考和执行器时，运动时长相同。选 B 的理由是今后每改一个工作档，都可以追溯“希望走多快、具体送什么、实际是否跟上、何时必须停”各自使用的数值。沿用现有路线选择、quintic 和物理写入口即可，不需要另建一套移动框架。

建议把 **0.20 m/s² 线性参考加速度、0.35 rad/s 参考偏航速度**放在首次正式选择的讨论桌上。五路条件重排得 **5544 拍、46.2 s**，对照实际基准 **9456 拍、78.8 s**；最高参考线速 **0.693 m/s**。在同一模型下，Q1 的 U + 0.070 对照为 **7992 拍、66.6 s、0.406 m/s**。若更看重接近 1 m/s 的参考速度，0.40 / 0.35 得 **4740 拍、39.5 s、0.970 m/s**。更高档仍缺带载停车、挂载跟踪、邻机时序、到站与交付的实测，两档都没有生产放行结论。0.20 档是为减少外推幅度所作的工程取舍。当前证据既未发现 Carrier 在 0.406 m/s 触顶，也没有给出在 0.693 或 0.970 m/s 下的实际运输能力。

**备选顺序。** 若只需一次小改且接受 Q1 的效率，A 最省实施工作。若出现可归因于 Carrier 挂载或目标 API 的持续失跟，C1 的平面关节有完整开源移动机械臂实例，适合做独立资产见证。C2 的浮动根速度能保留关节活动，但每拍强写速度会与求解器的碰撞和支撑响应竞争，现阶段迁移价值最低。选择依据是今后的维护面与实际验收风险。

**证据口径。** SOURCE VERIFIED 为本地代码、配置及离线 USD 意见。HISTORICAL NATIVE VERIFIED 为指定旧运行中的观察。OPEN-SOURCE SOURCE VERIFIED 为固定版本的公开控制代码或资产。CPU PROTOTYPE VERIFIED 为重算得到的有限输入结果。THEORETICAL ESTIMATE 用于假设其余相位固定的团队/墙钟推算与迁移成本判断。NATIVE UNVERIFIED 包括全部新工作档、C1/C2 在 CR12 上的动力学、实体能力及 M3/N50 训练表现。本轮基线为 `main@7620f5f3740ea86403d85f2a2ec5964d23cbbd02` 加当前未提交 S4 工作树；S3、S4-A/P1、S4-B/B-V 已关闭，S4-C 与 Q1 均已获 GPT 审阅通过。[S3 收口](LIFECYCLE_MRTA_S3_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md) · [S4-B-V 实测](LIFECYCLE_MRTA_S4_B_V_NATIVE_COMPUTATION_AND_LIGHTWEIGHT_VERIFICATION_REPORT.md) · [S4-C 五路调查](LIFECYCLE_MRTA_S4_C_CARRIER_MOTION_EFFICIENCY_ASSESSMENT_REPORT.md) · [Q1 数值合同](LIFECYCLE_MRTA_S4_C_Q1_CARRIER_QUANTIZATION_AND_MOTION_ADMISSION_ASSESSMENT_REPORT.md)

## 1. 当前在移动什么，早期为何选择 Carrier

**SOURCE VERIFIED。** 用本机 4.5 的独立 OpenUSD `Sdf.Layer` 只读打开用户管理的四个实际 USD 层。fixed_lift0 派生资产将原升降轴 `joint_0` 固定合入底座，原始物理层由 WORLD 固定关节 `root_joint` 接到 `agv`，articulation root API 在该关节。AGV 质量 63.44075 kg，局部 COM 约 (0.00985, 0.00060, 0.61006) m，主惯量约 (11.1240, 12.7978, 8.1604) kg·m²。六个机械臂旋转关节从 AGV 接到 link6；joint_1 的 AGV 侧锚点 (0.105, 0, 1.062) m。Scanner 的 WORLD 位姿依实际末端和标定外参取得。四层文件位于本地，并非仅凭资产名推测场景。[派生 URDF](../../../assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf) · [USD 物理层](../../../assets/rokeaCR12/derived/fixed_lift0_v1/usd/configuration/cr12_fixed_lift0_physics.usd)

实际场景组装在匿名层停用原 WORLD 固定关节，把 root API 移至动态 AGV，在 articulation 外建 kinematic rigid body，使用 `excludeFromArticulation=true` 的普通 FixedJoint 连接二者，挂载两端为同一局部坐标，关节所连两体之间关闭碰撞。Carrier 自有质量 1 kg、对角惯量 0.01；正式场景为它加小碰撞形状。每实例 8 个刚体、7 个关节、原 10 个 mesh collider 加一个 Carrier shape；地面和工件由场景共享。其余碰撞对、机械臂 Force Drive、实际关节采样仍生效。AGV 作为浮动根可随约束移动，控制器每拍只向 Carrier 提交 WORLD 位姿目标，PhysX 负责下一拍挂载、关节和接触求解。[挂载覆写](../../../../../../../../scripts/environments/_cr12_kinematic_carrier.py) · [正式组装](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py) · [团队拓扑断言](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py)

|历史节点|观察、阻断及其有效范围|
|---|---|
|10-10～11 直接 root 移动|10-10 首次 D3D12 在 120×0 视口构造阶段失败，尚无运动证据。随后 H0 直接写根位姿时第 11 拍触发原单轴 0.1° 守卫；停止写根的 C0 同拍 joint_5 仍达 0.1013283°。静止姿态偏差不能单独归因于 setter。后续用相对机体的实际运输包络复核静置。[无轮设计](../../202610/20261010/CR12_WHEELLESS_MOBILE_BASE_FEASIBILITY_AND_MINIMAL_INTEGRATION_PLAN.md) · [首个尝试](../../202610/20261010/CR12_NATIVE_ROOT_MOVE_AND_SCAN_IMPLEMENTATION_REPORT.md) · [H0](../../202610/20261011/CR12_TRANSPORT_HOLD_BASELINE_AND_ROOT_SETTER_DIAGNOSIS_REPORT.md) · [独立 C0 实测](../../202610/20261011/CR12_C0_SINGLE_ATTEMPT_ACQUISITION_REPORT.md)|
|10-12 连续运动阻断|原 WORLD 固定拓扑上，`Articulation.write_root_link_pose_to_sim` 的 26 次写入确实改变了根位姿，但 26 拍 root/AGV 的实际 COM/link twist 均为零。由位姿差分得出的线速度与 getter 残差到 0.00175048 m/s，越过当时的 0.0017 门，最后合格拍为 25。这里同时涉及资产的世界约束、即时状态写入和位姿/速度反馈语义。旧守卫触发是有数据的；此例无法判定一个自由根速度控制器或虚拟关节的成败。[实际运动记录](../../202610/20261012/CR12_TRANSPORT_ENVELOPE_NATIVE_MOTION_AND_PARK_REPORT.md) · [底层 API 选择](../../202610/20261012/CR12_CONTINUOUS_BASE_MOTION_API_AND_MINIMAL_BACKEND_PLAN.md)|
|10-12～20 Carrier 选型与见证|选择让求解器消费下一步 kinematic target，以固定关节传力，同时保留六轴、惯性与实际测量。早期 CUDA Torch tensor setter 返回未实现，USD 写成功也曾没有在下一步被消费，GPU 物理配 CPU Torch 的一次调用返回后载体仍未动。后来 GPU 物理、CPU NumPy tensor 前端、Fabric 关闭、带形状的裸 Carrier 取得三次目标和两次停发的实际响应。多项环境条件一起改变，无法归因到其中单项。初次挂载试验在提交前被 root/AGV 包络参考点及残余问题挡住；10-20 实测取得约 1.999 mm 的有限带载平移。[后端转移](../../202610/20261016/CR12_RIGID_CARRIER_MECHANISM_TRANSFER_AND_MOUNTED_PROBE_REPORT.md) · [挂载设计](../../202610/20261019/CR12_MOUNTED_MOTION_ADMISSION_AND_IDENTIFIABLE_TRAJECTORY_PLAN.md) · [带载 Native 位移](../../202610/20261020/CR12_MOUNTED_IDENTIFIABLE_TRANSLATION_IMPLEMENTATION_AND_RUNTIME_REPORT.md) · [平面推广](../../202610/20261020/CR12_TASK_ORIENTED_PLANAR_MOTION_AND_ARRIVAL_HANDOFF_PLAN.md)|
|10-21～11-30 实际使用|历史一拍 AGV 点命令约 0.030899 m/s²，实测 root link 速度增量约 0.103039 > 0.1012 m/s²。随后保留真实测量并按准入相位区分停止与记事件。后来的 R5-B 约 1.844 m 运输，Carrier/AGV 实测峰速 0.21193/0.21239 m/s、峰加速度 0.04134/0.06591 m/s²。正式 S3-C 与 S4-B-V 已支持真实扫描、一次无数据失败后跨机接手和交付。[加速度处置沿革](../../202610/20261021/CR12_ACCELERATION_CONSTRAINT_REVIEW_AND_REVISION_PLAN.md) · [R5-B 分项实测](../20261128/M3_N4_S2_B_R5_B_SHARED_SERVO_REGRESSION_CARRIER_SPEED_AND_FULL_NATIVE_ACCEPTANCE_REPORT.md) · [S3-C 验收](LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md)|

**时至 4.5 仍成立的限制。** 4.5 确有 floating articulation 的状态 API，历史记录也已处于该代环境。API 可调用只回答“能写什么”。原资产仍有 WORLD 锚点，当前六轴 FK、实际 AGV 反馈及到站合同仍要求命令和下一物理拍关联。浮动根速度和固定根平面关节是新的执行实验。当前低速的可定位原因是几米的路线在历史参考加速度/yaw 限制下尚未达到线速上限，目标包又受线性预算约束。没有对应加载工况的实体底盘额定加减速、制动或 jerk 资料；历史 5 m/s 为用户提供的设计指标。

## 2. 从 Station 到交付的依赖与精简边界

正式 bounded 入口选择 surface/recovery 场景 → bridge 发放带代次的有效任务 → `_begin_route` 检查同拍实测状态和邻机占位、必要时先完成离站收臂 → 按工件与同伴几何选合法折线 → 生成 Station 的 quintic 参考与实际 Carrier 包 → 绑定单一写入者、时钟及包序列 → 提交 target → 下一已完成物理拍读取 AGV/Carrier、关节、接触及 Scanner → 到站与保持 → 定位/Camera/交付或明确失败 → D12 事务结算。Full 与 Lightweight 消费同一个执行结果。[运行时与写入口](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [离站与恢复运输](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [生命周期桥](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py)

### 表一　当前 Carrier 机制必要性

|机制与当前消费者|实际保护对象与证据|建议及删改后果|
|---|---|---|
|Station、直线/角点绕行、运输包络；`_cr12_point_to_point.select`、`_begin_route`|同拍邻机盘和工件决定合法路线。r0/t1 直线被挡，两次接续机械臂均需先收回包络。r0/t0、r2/t3 原静态工件净距仅约 6.4、6.5 mm。|保留几何、当前绑定和条件离站。图顶点偏移和选边偏好属规划参数。改变速度后，静态净距不能放行动态会车。|
|quintic、首包、角点停止和末端重复；`compile_trajectory`、setter|同步平移/yaw，边上起止速度及加速度为零；首包准确对接 getter，末端重复使离散速度归零。每条只多 3 个包。|保留参考和端点，无需改轨迹族。旧单任务固定步数、某些旧分支 900 拍下限与中央几拍的可辨识试验不参与正式档定时；通用 Station 的方向见证仅用于诊断。|
|双原点、float32 WORLD 及有限输入；编译器、计划身份、独审|冻结 `M0=B0⁻¹A0`，由 Carrier 包恢复 AGV 参考。坐标约束、四元数归一化/符号、源首包、首尾与异常跳包均可在 CPU 确定。1 mm 单包突跳会被二阶差分放大。|保留最终字节、M0 与实参同源校验。线性日常准入可只保留一种经选择的算法。建议 D 检查两原点的名义及实际解码峰值；U 可作纯 CPU 对照；旧生产记录仍按原全域界 G 回读。新路无需 U/L/D 并跑。角向 Wq、旋转 Log 域及逐姿态表示误差有独立作用。|
|fresh 的实测初速/相邻两拍；`residual_budget`、`shared_first_route_admission_metrics`|11-29 原 H 在首个 setter 前真实拒绝，线性旧和 0.107140，分开时段取最大后 0.088741 m/s²。初速残余 0.001 m/s 在 120 Hz 已约合 0.12 m/s²。两条接续另由交付收据、回读和包络控制。|保留实际起步与续运分支。可把路线预算与 fresh 残余分开命名、分别判定。提高路线能力时不能顺带认可更大的实际起步跳变。不得以参考首包自证静止。[首错复算](../20261129/M3_N4_S2_B_R6_H_R1_CARRIER_STARTUP_ACCELERATION_BUDGET_ASSESSMENT_AND_MINIMAL_CORRECTION_REPORT.md)|
|一次提交、所有者和下一拍反馈；`_dispatch/_carrier_submit` 与适配器|阻止重复写、错机器人、过期任务、上一代反馈和待写未结。测得的速度、跟踪和约束反力不由包序列决定。|保留。可复用同一不可变命令矩阵、源和收据；预编译、setter 返回、下一拍实际消费分别留证。写入异常不能伪装成任务失败后继续。|
|相邻实测速度/位姿差分、挂载偏差、速度/增量、加速度与失跟；`pair_metrics/response_metrics`|10-12 暴露位姿与速度矛盾；10-21 暴露命令与实测加速度有别。当前部分 root/AGV 的有限差分残差按所选 revision 可诊断，Carrier 与其余适用门仍各有处置。|保留有效时钟、有限源、实际跟踪、速度、禁触等保护。fresh/default 与已准入特定相位的模型超预算分别 STOP / RECORD，避免把同一物理增量当两次故障。不得全局放宽阈值或仅写参考曲线当反馈。|
|实际接触与当拍/预测几何；共享场景 runtime|真实禁触可能在离散样本之间发生。实测、候选、已选命令和下一步预测回答不同问题，机械臂与 Scanner 也可越界。|保留实际接触、适用的扫掠与运输包络。沿用 S4-B 已共享的几何侧输入；不同语义的查询不能因数值相近而删除。|
|到站、停发、离站、Force 定位与 Camera custody；控制会话、bridge|AGV 到 Station 的容差 0.5 mm / 0.001 rad。有到达、未决写入清除、姿态与真实反馈后才可交接。S3 r1/t2 定位无数据，需取消本代 Camera、原位持有并合法释放。|保留。首运 120 拍观察的固定长度可另以真实漂移评估，单次队伍收益至多约 1 s。用几何预测或写入成功替代实际到站会提前采集、污染任务标签。|
|历史可辨识投影、root/body 复读、sleep 诊断、Full 与独审；旧 probe、正式 writer/reviewer、Lightweight|前者曾定位 2 mm 可辨识性、root/AGV 帧和求解状态。Full 支持逐笔时钟、目标包及反馈追查；Lightweight 写实际轨迹、业务事件、结果和封口，证据粒度不同。|历史报告/旧读器留存；专项诊断按问题打开。日常训练不复制旧探针、全域证明和 Full 逐笔回放。保留独立重算能力、Lightweight 的失败/身份/终态和相同线上保护。|

真正的重复集中在**同一组工作数值如何被多个消费者取得**。R5-B JSON 有参考线速、线加速度、yaw 速度/加速度和实际线速；编译器另写包角速度 0.15、Aq 0.1、Wq 0.3，起步也读独立预算。实际角速和单步旋转来自 `THRESHOLDS`，`comparison_limits` 还会验证原阈值表达式。只改 JSON 在新角速上连编译都可能过不了。应让新档随执行合同从工厂传至编译、fresh、响应、收据和审阅；留一份声明和独立验算，不让 writer/reviewer 共用一个计算结果冒充交叉验证。历史合同有冻结值，按身份继续解码。这个范围可减少一种日常量化决定和多处手工同步，无法据此承诺删除多少行或加快单拍计算。[工作档](../../../../../../../../scripts/environments/configs/cr12_m3n4_speed_r5b_v1.json) · [编译与准入](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) · [相邻拍对比](../../../../../../../../scripts/environments/_cr12_identifiable_translation_contract.py) · [加速度处置](../../../../../../../../scripts/environments/_cr12_acceleration_diagnostic_contract.py) · [独立数值审阅](../../../../../../../../scripts/environments/_cr12_multi_robot_numeric_review.py)

## 3. 开源底盘实际如何工作

**OPEN-SOURCE SOURCE VERIFIED。** 本机 checkout 的 `VERSION` 为 2.1.0，指定解释器为 `C:/isaacenvs/isaac45_harl/python.exe`，Isaac Sim 分发版本 4.5.0.0。editable 安装的包元数据另报 `isaaclab 0.36.23`、`isaaclab_assets 0.2.2`。下表官方动作、配置、试车脚本四个本地文件已与 Isaac Lab v2.1.0 同路径源码对照（换行归一后相同）。也查了用户给出的 v2.1.1 API 页。可核对的现成动作是 `NonHolonomicAction`；本机对应源码及该文档均未列独立的 `HolonomicAction` 类。[2.1.1 动作文档](https://isaac-sim.github.io/IsaacLab/v2.1.1/source/api/lab/isaaclab.envs.mdp.html)

### 表二　开源实现、移植价值及代价

|项目、版本与许可证|实际控制、资产与物理反馈|对 CR12 的价值与迁移限制|
|---|---|---|
|Isaac Lab v2.1.0，提交 `21f71363`，对应 Sim 4.5；代码 BSD-3-Clause，NVIDIA 发布的 4.5 USD 须独立核其再分发条件|NonHolonomicAction 读取实际 body yaw，把前进速度、yaw rate 换为 X/Y/yaw 三关节速度目标。完整 `check_ridgeback_franka.py` 示例可独立给三个底盘关节速度、给臂与手爪位置目标。对 4.5 官方二进制 USD 用 Sdf 实查：`/panda_mobile/world → dummy_base_x → dummy_base_y → base_link` 包含两平移一转动，固定挂 Franka，同一 articulation；中间体有小质量。名为 world 的刚体不足以判定运行时 fixed-base。|最贴近 C1，借速度驱动和命名分组即可。示例配置给底盘零 stiffness、高 damping 和 effort limit，关闭自碰撞，而原 USD 中自碰撞为开。CR12 应自行设计支撑与驱动力；试车示例没有本站点、碰撞处置或采集合同。[动作](https://github.com/isaac-sim/IsaacLab/blob/21f7136325136ca3f6ca4e0a8125edffe5c24f7e/source/isaaclab/isaaclab/envs/mdp/actions/non_holonomic_actions.py) · [整机示例](https://github.com/isaac-sim/IsaacLab/blob/21f7136325136ca3f6ca4e0a8125edffe5c24f7e/source/isaaclab/test/assets/check_ridgeback_franka.py) · [配置](https://github.com/isaac-sim/IsaacLab/blob/21f7136325136ca3f6ca4e0a8125edffe5c24f7e/source/isaaclab_assets/isaaclab_assets/robots/ridgeback_franka.py) · [实际 4.5 USD](https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/4.5/Isaac/Robots/Clearpath/RidgebackFranka/ridgeback_franka.usd)|
|AIS-Bonn TIAGo++，`812ef55c`；Sim 4.2.0，OmniGraph、torch 等，完整示例含 ROS 2。仓库 AGPL-3.0，资产来源另审|Heavy 有实际麦克纳姆轮、滚子接触及轮驱动。Light USD 引用原整机，切换驱动图、停用原轮关节，把四个仍有 collider 的 dummy wheel 固定到悬挂，保留上身关节。`OgnOmnidirectionalVelocityController` 读 articulation 实际姿态/速度，平滑速度、BODY XY 转 WORLD，先设根角速度再设根线速度。论文与发布场景的采样率依配置而变。|C2 的直接实例，可独立实现速度斜坡和坐标转换，无需带入 ROS 2 图。4.5 的两个分量 setter 都是读改写整个根速度，不能当成一笔下一拍 target。需重做载荷、到站和接触见证；不直接拷贝 AGPL 源码或转入整机资产。[控制节点](https://github.com/AIS-Bonn/tiago_isaac/blob/812ef55cdca2502dec6044ecddb08991ff41982d/exts/omni.tiago_omnidirectional/omni/tiago_omnidirectional/nodes/OgnOmnidirectionalVelocityController.py#L113-L144) · [Light USD](https://github.com/AIS-Bonn/tiago_isaac/blob/812ef55cdca2502dec6044ecddb08991ff41982d/tiago_dual_functional_light.usd) · [轮碰撞资产](https://github.com/AIS-Bonn/tiago_isaac/blob/812ef55cdca2502dec6044ecddb08991ff41982d/wheels/dummy_mecanum_wheel_2.usd) · [论文 III-C](https://arxiv.org/html/2510.10273v2#S3.SS3) · [许可证](https://github.com/AIS-Bonn/tiago_isaac/blob/812ef55cdca2502dec6044ecddb08991ff41982d/LICENSE)|
|rlmmbp，`94f1e101`，Sim 2022.1.0；源码 BSD-3-Clause，Pinocchio、MushroomRL 分支及 TIAGo 资源|URDF 有 X/Y prismatic 和连续 yaw，模型还保留轮关节。handler 将速度积分成下个位置后调用 `set_joint_positions`；fetch 任务也直接设置底盘/IK 解，在实际放置状态评估接触。|可借底盘/臂分组和目标交接接口。瞬时配置写入不能提供沿路线的连续占位、速度或碰撞响应，也无需引入旧版依赖。[URDF](https://github.com/pearl-robot-lab/rlmmbp/blob/94f1e1016a4cc8efc280347b29e8e4a4e3e6a4c7/learned_robot_placement/urdf/tiago_dual_holobase.urdf#L394-L424) · [handler](https://github.com/pearl-robot-lab/rlmmbp/blob/94f1e1016a4cc8efc280347b29e8e4a4e3e6a4c7/learned_robot_placement/handlers/tiagodualWBhandler.py#L192-L218) · [任务调用](https://github.com/pearl-robot-lab/rlmmbp/blob/94f1e1016a4cc8efc280347b29e8e4a4e3e6a4c7/learned_robot_placement/tasks/tiago_dual_multiobj_fetching.py#L198-L258) · [代码许可证](https://github.com/pearl-robot-lab/rlmmbp/blob/94f1e1016a4cc8efc280347b29e8e4a4e3e6a4c7/LICENSE.txt)|
|ActPerMoMa，`fdc15f5d`，Sim 2023.1.0-hotfix.1；源码 BSD-3-Clause，Pinocchio、MushroomRL 分支、感知模型 VGN 等，第三方模型另核|TIAGo holobase 同样有 X/Y/yaw。handler 积分/直接设置虚拟关节位置，active-perception task 直接放置底盘和部分臂状态，抓取阶段另使用夹爪 effort 与物理步。|适合参考带身份的目标/实际状态读取和动作分组。夹爪接触与放置任务有效并不能见证 CR12 带载运输；迁移其整套任务会改变研究语义。[URDF](https://github.com/pearl-robot-lab/ActPerMoMa/blob/fdc15f5dd6b6c2cafbdbe18e98e97170e7cf5cd0/actpermoma/urdf/tiago_dual_holobase.urdf#L395-L425) · [控制器](https://github.com/pearl-robot-lab/ActPerMoMa/blob/fdc15f5dd6b6c2cafbdbe18e98e97170e7cf5cd0/actpermoma/handlers/TiagoDualHandler.py#L351-L357) · [任务实调用](https://github.com/pearl-robot-lab/ActPerMoMa/blob/fdc15f5dd6b6c2cafbdbe18e98e97170e7cf5cd0/actpermoma/tasks/tiago_dual_active_perception.py#L389-L406)|

开源证据支持“速度关节驱动”和“浮动根直接设速”两条不同路线。在本机 4.5 的 `isaacsim.core.prims/impl/{single_articulation,articulation}.py` 中，playing 路径最终可调用 `_physics_view.set_root_velocities`。它与 `RigidBodyView.set_kinematic_targets` 作用对象、写入时机不同。第三方实例均未验证本项目的六轴 Force 映射、120 Hz 同拍合约、到站精度或扫描交付。四种方案都可以使用仓库自有代码和原资产实施，只有 C1/C2 需要新的场景/控制变体；本建议无需引入第三方源码、运行依赖或资产。

## 4. 工作档与短路线的收益

**HISTORICAL NATIVE VERIFIED。** 实际 M3/N4、120 Hz、D12=12 的 S4-B-V Lightweight 回合完成 4 个不同任务，5 次尝试、1 次 Release、1 个 episode-local failed-pair，Terminal ACK=1。9456 个业务间隔，78.8 业务秒，owned 5404.750 s。关键机器人 r0 实际 AGV 路程 8.774 m，7115 运输间隔、59.29 s，占团队 75.24%。该回合所用场景文件给出的工件 WORLD 包围盒约 3.60 × 1.69 × 2.36 m；五条路线中心线各长 3.873、2.408、1.894、4.900、2.428 m，第四条经角点分为 3.951、0.949 m。用户的十几米构件与 2–5 m 接续用于选择工作尺度，M3/N50 的站点/拥堵分布仍待观测。[场景与工件边界](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/scene.json) · [五路时钟与历史实际量](LIFECYCLE_MRTA_S4_C_CARRIER_MOTION_EFFICIENCY_ASSESSMENT_REPORT.md)

**CPU PROTOTYPE VERIFIED。** 从 S4-C 小型 `metrics.json` 取五条历史折线，使用原起止 yaw、实际步长 `h=0.008333333767950535 s` 和原 D12 调度函数。每边零速起止，quintic 位移 `10u³−15u⁴+6u⁵`；四个下界分别为 `1.875d/v`、`√(5.773503d/a)`、`1.875|Δψ|/ω`、`√(5.773503|Δψ|/α)`。取最大值 T，`n=ceil(T/h)`；边峰速为 `1.875d/(nh)`，每路 `3+Σn` 个包，整路平均含首末包。全部保留线速工作上限 3 m/s（规划余量后 2.98347）、角加速度参考 0.3 rad/s²、角点停稳、两次真实离站和首运观察。基准五路计数及 Q1 团队拍数均复现。[CPU 原型](../../../../../../../../logs/scan_assignment/20261130_s4_c_r1/repro/profiles.py) · [逐边长度、四项下界与关键路径](../../../../../../../../logs/scan_assignment/20261130_s4_c_r1/profiles.json)

|线加速度 m/s² / yaw 速度 rad/s|五路目标数，依上文顺序|参考峰速 m/s / rad/s|五路各自平均线速的范围 m/s|团队间隔 / 业务秒，预计节省墙钟 min|
|---|---|---|---|---|
|0.040 / 0.15 基准|2841、2241、1988、4274、2250|0.310 / 0.127|0.114–0.164|9456 / 78.8，0|
|0.070 / 0.15 Q1 对照|2148、1695、1503、3493、1702|0.406 / 0.150|0.151–0.216|7992 / 66.6，13.84|
|0.20 / 0.15 只提高平移|1312、1004、891、3060、1008|0.666 / 0.150|0.192–0.354|6720 / 56.0，25.87|
|**0.20 / 0.35 联合候选**|**1272、1004、891、1914、1008**|**0.693 / 0.284**|**0.255–0.365**|**5544 / 46.2，36.99**|
|0.40 / 0.35 联合候选|901、711、631、1489、714|0.970 / 0.350|0.360–0.516|4740 / 39.5，44.60|
|0.40 / 0.50 偏航敏感性|901、711、631、1355、714|0.980 / 0.401|0.360–0.516|4632 / 38.6，45.62|

在 0.20 / 0.15，r0/t0 和 r0/t1 长边由 yaw 主导，单把 yaw 提至 0.35 后，两者缩短，六条边都回到线加速度主导。0.40 / 0.35 时，绕行长边再次受 yaw 限制。继续提到 0.50，r0/t1 少 134 拍，团队只少 108 拍，因为接手 t2 的 r2 成为最后完成者。在联合 0.20 档，r0 完成于 Physics 5546、r2 于 5222；0.40 / 0.50 为 4610、4634。峰速与全路平均的差额反映起停和角点，对短程训练吞吐更应看后一项及团队时钟。 两个联合档在参考峰速附近的每拍行程约 5.8 和 8.1 mm。原选路的毫米级静态净距是横向间隙，两者不能直接相减；这个量级说明加速后的扫掠与同伴占位仍需逐拍核验。

**THEORETICAL ESTIMATE。** 对没有转向和绕行的平移边，若只由加速度限时，峰速约 `1.875√(ad/5.773503)`，均速约为峰速的 0.533 倍。2 m / 5 m 时，a=0.20 的峰速约 0.494 / 0.780 m/s、均速 0.263 / 0.416；a=0.40 的峰速约 0.698 / 1.103、均速 0.372 / 0.589。为了使一个完整静止到静止的 quintic 边达到 1 m/s，需约 `a≥1.642/d`，对应 2 m 约 0.821、5 m 约 0.328 m/s²。把 1 m/s 设为每段硬指标，会将两类距离导向很不同的加速度。当前 quintic 已足以检验是否值得提速。

团队估计逐个 D12 对齐交付和 Release，保留原顺序、r1 无数据定位 1696 拍、r0/r2 离站 748/690 拍、首运停发观察和原定位时间。墙钟由节省拍数乘 **5365.250 / 9456 s**（原 playing 墙钟/业务拍）得到；固定启动封口成本不随拍数线性缩放。实际任务可能因为邻机位置而换路，也可能因定位失败顺序或停稳时间改变而改写关键路径。新档表中速度为数学参考，新高档未取得生产准入或 Native 通过；工程设定 0.1 m/s² 的现行命令门本身已经排除这些高档。不能用理想峰值覆盖包量化或求解器反馈。

为了核查能否从 Lightweight 直接补出精确包峰值，本轮仅读取三个独立压缩小块（1、378、397），用当拍 AGV/Carrier 变换和历史路径重新编译基准。r0/t0、r1/t2 与原 Full 目标 SHA-256 相同；r2/t3 在相同 Physics 2 下不同，遂停止，没有把剩余路线或高档列为逐包验证。3×4 变换无法单独确定原始四元数的全部字节，两次运行的起始状态也可能有差别，当前证据不能定位具体原因。Q1 保存的原三首运 Carrier 边界均为 0，AGV 分别为 0.001918、0.018399、0.011241 m/s²；这些值只反映原起步实测速度与原样首包。两个新联合档的五路精确双原点 float32 峰值、所需输入余量和实际响应仍为 **UNKNOWN**。[身份核对](../../../../../../../../logs/scan_assignment/20261130_s4_c_r1/repro/packet_probe.json) · [Q1 已封存预算](../../../../../../../../logs/scan_assignment/20261130_s4_c_q1/uniform.json)

## 5. 三种改动深度及两种替换后端的工程代价

### 表三　候选架构的未来成本

|方案与建议|正式修改面、可复用和可减少的维护项|效率潜力、风险、验证与回退|
|---|---|---|
|A　原 Carrier 调参；一次性小提速首选|工作 JSON、`work_for`、包门、fresh 与受影响的诊断/独审数值分别调整；原挂载、反馈和业务全部复用。Q1 的 U + 0.070 改动最少；若跨过 0.1 和 0.15，修改面明显接近 B。无新资产或依赖。|同参考时与 B 同速；U 对照已有五编译三首运 CPU 证据。原实现保留分散数字，反复换档需逐处核验。小档 CPU/Native 成本低，大幅提速仍需带载代表回合；恢复旧档容易。|
|**B　原 Carrier + 局部运输合同重构；推荐**|新增具名工作档，贯通 speed/scenario/factory、plan、起步、runtime 及独审。统一数值来源，删去新日常路径重复的量化决策；原目标 setter、物理场景、手臂与相机均复用。不另设通用后端父类或资产变体。|对 2–5 m 同时调平移与 yaw，收益见上表。实施/CPU 中等，重点为版本、数值所有者及旧报告回读；Native 成本集中在一个代表性新条件。预计长期成本最低，原合同按身份可立即选回。M3/N50 仍需其自身证据。|
|C1　独立平面虚拟关节资产；物理后端遇阻时的优先替代|新派生场景/资产，显式 WORLD 固定根、X/Y/yaw 驱动、AGV、原六轴。移除外部 Carrier 及挂载跟踪，新增关节组、轴向驱动/惯量、反馈及 Jacobian 适配，重做拓扑与碰撞检查。复用路线、Station、扫描和事务外观。|参考上限可与 B 一致，实际跟随取决于 drive/effort/载荷。实施与 CPU 成本高，需要新拓扑局部运动和端到端验证；长期少一个外部挂载，但多维护一套资产/solver 行为。历史 run 只能由旧后端解释，显式变体可回退。|
|C2　浮动动态根速度；暂缓|取消 WORLD 固定与外部 kinematic 牵引，向真正 floating articulation 根提交一笔 WORLD twist，保留六轴及原 AGV 刚体。移除固定挂载目标序列，新增平面支撑、状态写入所有权、速度闭环/刹停、物理响应及记录模型。|运动曲线可较快，碰撞后重复强写可能抹掉受力运动，末端定位/停稳依反馈。CPU 转换易，带载接触/停车 Native 成本高、长期诊断难。旧 Carrier 作为可选资产与 factory 才能回退。没有证据显示更适合长期有效学习。|

**C1 的具体迁移。** 在独立变体显式固定世界支座，添加两平移一 yaw 关节，AGV 成为下游动态 link。保持 lift0，再加六个原名旋转臂轴，预期控制组为 3+6。支座、dummy links 的质量/惯量、关节轴、锚点、限位、速度环和 effort 都要定；不得照抄示例小质量和高阻尼。几何碰撞所有权应排除无外形的中间体，保留 AGV/臂、环境及禁触，不导入示例的碰撞过滤偏好。用关节速度目标或连续位置 drive，加减速与终端反馈闭环；逐拍硬写关节位置会丧失碰撞后的实际轨迹。[官方整机驱动配置](https://github.com/isaac-sim/IsaacLab/blob/21f7136325136ca3f6ca4e0a8125edffe5c24f7e/source/isaaclab_assets/isaaclab_assets/robots/ridgeback_franka.py)

当前 mounted adapter 显式要求浮动、7 links、6 DOF、10 shapes；`_cr12_mobile_native` 按 link 名、fixed/floating 的行与列偏移读 native Jacobian，并核对 COM 到 actor 原点。新 fixed-root 9 DOF 的第一个 link 及 Jacobian 行不再对应同一物体；浮动根的六个自由速度列、虚拟关节的三列和臂的六列应分别处理。以真实 AGV link 为臂 FK 基座，按关节名提取六列用于 arm-only IK，核 Scanner 外参和 WORLD twist。原六轴 Force Drive 的 q、dq、力限、增益和六通道目标应按名 gather/scatter；虚拟轴用独立 drive。不应把臂 link 的 gravity-disable 配置扩大到 AGV/虚拟支撑。工作档现有 `native_joint_rad_s=1.92` 与实际守卫 `2.0` 也是六臂轴口径。正式工厂的 view 建立及拓扑断言、root/AGV 采样、关节/Jacobian、对照收据和独审属于实质改造；按新适配器导出真实 AGV/Scanner WORLD、六轴状态、时钟和绑定后，Station、Camera 代次、奖励与任务事务可以复用。高驱动力仍可能顶着障碍前进，须观察带载接触及停止行为。[适配器身份](../../../../../../../../scripts/environments/_cr12_mounted_numpy_adapter.py) · [Native 状态与 Jacobian](../../../../../../../../scripts/environments/_cr12_mobile_native.py) · [六轴 Force Drive](../../../../../../../../scripts/environments/_cr12_formal_servo.py) · [实际重力选择](../../../../../../../../scripts/environments/configs/cr12_native_force_arm_gravity_disabled_v1.json)

**C2 的具体迁移。** 选择浮动的动态 AGV articulation 为实际控制对象。若给外部 kinematic body 设速度、给另一动态刚体施力或给三个虚拟关节设速度，驱动链和反馈源都会变。解除固定挂载后，需明确地面对滚俯/高度的支撑。每拍由实测位置和剩余最短 yaw 生成速度、限斜率、终点闭环刹停，连续观测真实 AGV 姿态/速度、Scanner 稳定性、接触和挂臂状态。BODY 速度先旋到 WORLD；核实所选原生接口的速度参考点；如在 COM 给线速度，需按实际参考点换算 `v_COM = v_AGV原点 + ω × (R c)`。局部质心 z 高约 0.61 m，纯平面 yaw 时仅水平分量形成杆臂，出现滚俯时三维项都要保留。强制全六维速度可能覆盖接触反冲，轻率清零 z/滚俯会掩盖支撑问题。必须用写后下一物理拍的真实响应报告效果，检查碰撞后是否仍有可观察的制动、偏差和失败。历史 10-12 根位姿病例提示反馈风险，但不足以否定这一不同拓扑；TIAGo Light 的成功也不能替 CR12 完成验证。

**决定迁移边界的执行接口。** 给定 authority/resolver 发放的 robot/task/generation 和真实 Station，移动层返回带边界时钟的实测 AGV、Scanner、六轴状态、实测位移/耗时、到站与保持或具体失败。起步、逐笔 Continue、交接和失败均只消费当前有效绑定。proposal 与 effective assignment 的差异由 resolver/authority 决定；准入或安全停止沿原执行错误路径报告，只有允许的无数据业务失败可经相机退役、Release 与 episode-local failed-pair 后交给下一机器人。Complete 仍凭本代实际定位、有效非空采集、OFF 和交付收据。运动层不得生产奖励、代替交付或暗改失败策略。[多机 bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [S3-C 的失败与接手](LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md)

D12 固定 12 个物理间隔，Action Mask / decision_valid_mask、有效 Actor 行、Collector 槽和 Critic 的团队状态/回报时间语义可直接复用。实际站位、运动时间、同伴占位、任务先后及发生 Claim 的 D12 数会改变；奖励仍按真实完成量和业务时钟累计。例如四次完成时同一口径为 `4 − 0.004 × makespan_s`，原 78.8 s 对应 3.6848。新档会改变有效决策密度与回报分布，训练提速应同时看每小时有效 Actor 行及实际完成，不能用少走的参考拍直接推断学习质量。Full 要能按工作档重建每笔实参，Lightweight 需留工作档身份与实际轨迹/状态、失败/接手和封口；旧数据继续按其历史版本回读。M3/N50 由真实任务和同伴决定占位，其吞吐、成功率及策略效果仍无本轮实证。[S4-B 记录合同](LIFECYCLE_MRTA_S4_B_COMPUTATION_AND_LIGHTWEIGHT_RECORDING_OPTIMIZATION_REPORT.md) · [S4-B-V 独立验证](LIFECYCLE_MRTA_S4_B_V_NATIVE_COMPUTATION_AND_LIGHTWEIGHT_VERIFICATION_REPORT.md)

## 6. B 的最小实施、首次真实验证与回退

1. **把工作档贯通一次。** 在现有 `motion_config/work_for` 旁新增独立版本并显式由 surface、representative、scenario identity 选择；旧配置仍可选。将参考速度/加速度、实际发包速度/加速度限值、实测起步边界、实际硬保护与只记事件的参考值区分字段和责任。逐个追到 `compile_trajectory`、`residual_budget`、`pair_metrics`、`_check_base_motion_limits`、`comparison_limits` 及 reviewer；版本化替换适用范围内的字面值。原规划 speed margin 依分辨率与时钟计算，仍核对实际适用档。实际角速度和每拍角增量硬检查需与新参考及允许跟踪余量分别论证，不能只修改轨迹上限。输入与 actual 的 0.1 同源于未经硬件标定的历史工程选择，后来分别用于目标包预算与带测量余量的实际速度增量。fresh 的实测残余可保留原保护尺度。无需新增独立资产或改机械臂/Camera 的控制调用。[速度选择](../../../../../../../../scripts/environments/_cr12_speed_integration.py) · [规划余量](../../../../../../../../scripts/environments/_cr12_planning_speed_margin_policy.py) · [surface 工厂](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [record 工厂](../../../../../../../../scripts/environments/_cr12_m2_a_representative.py) · [场景身份恢复](../../../../../../../../scripts/environments/_cr12_shared_task_scenario.py)
2. **为确定输入选一条简单规则。** 对正式新档建议 D。定稿后冻结实际送入的连续 float32 XYZW 矩阵、初始 B0、M0、h、机器人、任务和代次；逐姿态检查 norm、坐标域及旋转，对两个原点按同一解码计算名义/解码的速度及离散加速度峰值（含首尾、拐点、停发），独审从实际字节独立复算。线性需求取两个原点、名义与解码四者中的最大值。Q1 中实际解码峰不超过原 G 的表示一致性检查可保留作交叉核对，无需以 G 本身占用新档运动预算。保留角向 Wq，实测 fresh 边界单独判定。若希望较少动历史合同，可选 U，并为该域的线性最坏界付出余量。暂不以 0.20 或 0.40 本身充当输入/实测阈值；最终数值须见实际包、速度分辨率、实测起步与拟允许的物理行为。若坐标扩至超出当前 WORLD 开域 ±8 m，需显式处理域与 float32 精度，不能照搬 Q1 的 U 常数。
3. **CPU 足够回答的部分。** 用可确认身份的五条源检查旧档哈希、代表新档实际发包、两原点、三首运和两接续、旧读取器以及新工厂→执行→独审身份。用 Q1 已有的 1 mm 跳包、错 M0、错时钟/owner 和真实初速反例区分应拒原因，以相同执行输入核对 Full/Lightweight 将事件归在同一 D12；不同工作档的交付和 Release 可发生在不同拍。复杂证明与旧见证留作离线诊断。CPU 可以放行一次候选验证的输入，无法批准物理安全。
4. **Native 才能回答的部分。** 若选择 B 且另行授权，可先用一次同 M3/N4、有载、含最多转角的绕路和跨机接手的完整代表回合，选定一档而非两档并跑。要读回实际峰速/加速度、前后拍跟踪、挂载/包络、禁触与同伴净距、到站/停后漂移、六轴 Force 反馈、真实 Scanner 定位与帧、OFF/交付、失败路径、D12 及实际墙钟。计划相同也可能改变失败与接手发生时刻，应按实际事件解释；若代表性业务未覆盖，相应结论留待验证。保留原失败现场，分别定位输入误拒、物理失跟或业务阶段变化，再决定是否需要追加见证。当前 M3/N4 证据不足以宣布 M3/N50 正式训练已验证。
5. **回退及重新选型。** 新旧档由冻结的身份互斥选择，一个机器人每拍一个 owner。回退下次运行选回原 0.04 / 0.15 与对应读器，不在未完成的路段混换，也不重写旧轨迹或基线。如果真实载荷下出现可复现的 Carrier 跟踪/挂载或 setter 瓶颈，才值得单独建立 C1 局部 Native 见证，覆盖平移、转向、停稳、受阻接触及六轴/Scanner 映射；随后按实际风险决定端到端验证。只有当支撑与速度写入后仍能保持可测接触响应时，C2 才有同等候选资格。

**待用户与 GPT 决定。** 一是采纳 B，还是用 A + Q1 对照换取最少改动；二是首个工作档优先选择 0.20 / 0.35 的中间收益，还是接受 0.40 / 0.35 的更大物理外推；三是确认实际起步、包预算与已准入运动的处置各自要保护什么，再决定最终限值与 Native 授权。若研究只需达到适中的任务间运输速度，无需将 1 m/s 定为验收条件。

## 复核入口与证据

工作目录 `E:/Project/IsaacLab_HARL`。可在 PowerShell 对本机已有的小型 S4-C/Q1 与 Lightweight 产物运行下列 CPU 命令；结果写入独立调查目录。未重新处理历史 Full Journal，未启动 App、Kit、Physics、训练或 Native attempt。正式源码、参数、资产及安装包未改动；本轮无 Git staging、commit 或 push。

```powershell
& C:/isaacenvs/isaac45_harl/python.exe -B logs/scan_assignment/20261130_s4_c_r1/repro/profiles.py
& C:/isaacenvs/isaac45_harl/python.exe -B logs/scan_assignment/20261130_s4_c_r1/repro/packet_probe.py
```

|核查对象|入口|如何解释|
|---|---|---|
|本地物理资产及生产拓扑|[派生物理层](../../../assets/rokeaCR12/derived/fixed_lift0_v1/usd/configuration/cr12_fixed_lift0_physics.usd) · [挂载场景](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py) · [运行适配器](../../../../../../../../scripts/environments/_cr12_mounted_numpy_adapter.py)|`root_joint`、AGV 质量/惯性、`author_mounted_instance`、`initialize`。分别是原始 authored 数据、运行时覆写代码和 view 身份检查。|
|实际运行基准与起步反例|[S4-B-V](LIFECYCLE_MRTA_S4_B_V_NATIVE_COMPUTATION_AND_LIGHTWEIGHT_VERIFICATION_REPORT.md) · [Q1](LIFECYCLE_MRTA_S4_C_Q1_CARRIER_QUANTIZATION_AND_MOTION_ADMISSION_ASSESSMENT_REPORT.md)|旧 M3/N4 实测和可信历史输入，支持原低速工作档及 Q1 数值判断。|
|路线、名义峰值及关键路径|[输入摘要](../../../../../../../../logs/scan_assignment/20261130_s4_c_carrier/metrics.json) · [本轮六档结果](../../../../../../../../logs/scan_assignment/20261130_s4_c_r1/profiles.json)|`routes[].legs`、`mean_mps`、`r0_end/r2_end`、`makespan_s`；条件计算，不含新物理反馈。|
|Lightweight 能否复原历史输入|[短块核对程序](../../../../../../../../logs/scan_assignment/20261130_s4_c_r1/repro/packet_probe.py) · [三个哈希核对结果](../../../../../../../../logs/scan_assignment/20261130_s4_c_r1/repro/packet_probe.json)|`source_checks` 为真、真、假；`candidates=[]`。高档位的精确输入及实际效果仍待核。|
|开源实例与可移植性|表二各固定提交的 handler、任务、资产和官方示例|可检查主动写入的物理对象、关节/速度接口及许可证；未复现第三方仿真，也未把这些资产加载进 CR12。|
