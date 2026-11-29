# S2-B-R2 · 标准控制器复用与统一驱动配置评估

**决策建议：优先在隔离入口验证方案 C。** 沿用当前实际起点、固定 Station、endpoint seed 和已审查关节弧，用 Isaac Lab 的显式关节 PD 跟踪参考，并在同一笔六轴 effort 中加入 PhysX 的抗重力项、统一限幅。仅保留 A2 作为对照。当前最值得先证实的是浮动基座的重力向量能否按正确方向、顺序和时钟作用到这六个关节，以及整段运动能否在原扫描容差内收敛。评估日期为 2026-11-25，本轮 Native App **0 次**。

## 1. A2 实际控制链及职责

Viewpoint CSV 确定 Scanner WORLD 目标；离线 Station/IK 生成站位和 endpoint seed，Execution Map 按 robot/task 绑定。Carrier 到站后，ActualStartReference 从同一 mounted 源读取基座和实测 q，以 seed 为初值在原关节域内做一次有界最小二乘，求得实际基座下的 q1，并用 Scanner FK 检查末端。五次平滑关节弧从实际 q0 到 q1，名义轴速约 0.07997 rad/s，随后有 120 步末端位姿桥接和 600 步定位余量。非零离站同样需要实际起点。时间参数化、请求身份和安装外参属于项目适配。[实际参考及提案](../../../../../../../../scripts/environments/_cr12_reselected_control.py)

A2 每个 Physics 边界用当前实测 link_6、Scanner 外参和 Jacobian，对**上一边界的名义末端参考**做 DLS。这样可以修正受载跟踪滞后、实际起点或基座偏差，并处理末段桥接。关节弧阶段将名义关节增量与反馈增量相加。公式为 `q_candidate = previous + Δq_nom + 2 Δt (q_DLS − q_actual)`。previous 是上次已提交的 float32 位置目标；速度目标取量化位置的差分。Integrator 建立的偏置同时包含滞后、局部 IK 修正和维持负载所需的弹性力矩，历史数据无法唯一拆成这三部分。它没有独立的重力估计或力矩反馈。DLS、FK、积分与时间律是项目采用标准数学方法的实现。PhysX 执行内层隐式 PD。getter 提供实际状态；项目负责全队提案、扫掠几何、保护和提交，PoseMonitor 消费实际 WORLD Scanner 与 dq。[命令与监测](../../../../../../../../scripts/environments/_cr12_pose_control.py) · [多机执行](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

离线 IK 给出的是终点，无法单凭它保证实际运动到位。若重力补偿后的关节伺服能沿同一关节弧满足原 PoseMonitor，则全程 DLS 和累计位置目标可以退出新路径。仍需保留实际基座端点求解、终端残差检查及时间预算。旧桥接在 SE(3) 空间逼近原始目标，新路径拟在同一时段保持 q1、dq_ref=0；必须以原 WORLD 目标判定该残差能否接受。若失败，先定位基座、外参、力矩或伺服误差，再决定是否有局部末端修正的需求。

## 2. 实际型号与模型身份

原始 rokea_cr12_7DOF.urdf 包含一个升降轴和六个转轴；当前派生模型焊定零升降，含 agv 及 link_1…6，agv 到第一轴安装偏置为 (0.105, 0, 1.062) m。轴间 350、760、540 mm 和腕部 150 mm 偏移与 CR12 家族图纸吻合。项目与官方 xMateCR12 xacro 的 J3、J5 正方向相反，最后一段为 123 / 127 mm。项目关节范围接近 B 型。手册修订史记载 xMate CR12 更名为 CR12-12/1.4，图 4-2 的 R1300 指 4/5 轴交点，§4.3.1 的工作半径为 1434 mm。**可确定模型家族；具体后缀、控制柜型式及实体 BOM 仍为 UNKNOWN**。文件名与近似几何无法替代铭牌。[项目与厂家逐体坐标映射](../20261123/CR12_MANUFACTURER_DRIVE_INERTIA_CANDIDATE_DESIGN_REPORT.md) · [ROKAE 中文手册 §3.2.3、§4.2–4.4、修订史](https://static.rokae.com/Downloads/Manual/CR12-12%201.4%20%E7%A1%AC%E4%BB%B6%E5%AE%89%E8%A3%85%E6%89%8B%E5%86%8C.pdf)

S0/I0 的 agv 为 63.441 kg，六个运动体质量依次为 3.441、5.024、2.440、2.440、2.423、3.653 kg。静载计算使用派生 URDF 的 COM、惯量、末端合并质量；没有额外再挂一份 Scanner 或 12 kg 工件。官方裸臂资源缺少本项目底座、升降与 Scanner，连杆质量亦不同。对照 S2-B pilot 的 SHA-256，本轮 CPU 核实 140 项直接输入和 32 项资产，包括原始及派生 URDF、主 USD、base/physics/sensor 层；派生 URDF 为 `7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9`。物理装载和参数读回沿用历史 S2-B/R8 的独立证据。[冻结清单](../../../../../../../../logs/scan_assignment/s2_b_assigned/attempt_01/pilot.json) · [固定版本厂家 xacro](https://github.com/RokaeRobot/rokae_ros2/blob/d6a508c38513d4c39b2f10f14275d0e26df7fb43/rokae_description/urdf/xMateCR12.urdf.xacro)

## 3. 厂家参数与适用范围

ROKAE 中文硬件安装手册 DOC-00001788，页脚 2.0-A，§4.3.1、§4.5.1–4，印刷页 17–21。六轴最大总负载能力 12 kg、本体约 43 kg、重复定位精度 ±0.03 mm。BxxxAx 的范围按 J1–J6 为 ±[175,170,175,175,175,175]°，WxxxBx 为 ±[360,170,360,360,360,360]°。§4.5.4 的数字是使用时的**关节力矩限额**；腕部允许负载力矩和惯量另见 §4.5.1，负载需结合质心与负载图。最高速度和使用限额归入 manufacturer_maximum_limit，产品载荷规格属于 manufacturer_rated_parameter。连续额定力矩、瞬时电机峰值、热降额和推荐任务速度在所查资料中未确定。[厂家规格、负载图与六轴限额](https://static.rokae.com/Downloads/Manual/CR12-12%201.4%20%E7%A1%AC%E4%BB%B6%E5%AE%89%E8%A3%85%E6%89%8B%E5%86%8C.pdf)

官方 ROS xacro 的 effort 字段为 [436,436,194,102,66,66]，项目原始转轴 URDF 为全 300。前者是厂家模型文件参数，后者是项目资产声明。针对当前 mounted 模型，未找到 manufacturer_recommended_parameter 类的 Kp/Kd 或工作速度，也未找到可直接采用的 official_simulation_parameter 类 PhysX 增益。C1 属于 project_empirical_parameter，第 15 节的试验初值属于 model_derived_simulation_parameter，限幅还利用了历史反馈。[ROKAE ROS 2 模型及版本](https://github.com/RokaeRobot/rokae_ros2/blob/d6a508c38513d4c39b2f10f14275d0e26df7fb43/rokae_description/urdf/xMateCR12.urdf.xacro)

## 4. 六轴驱动参数对照（表 A）

轴序均为 joint_1…6。力矩单位 Nm，增益分别为 Nm/rad 与 Nm·s/rad。“静载 / PD”是代表性模型抗重力峰值与从历史活动双目标重构的线性 PD 峰值，两者可以出现在不同样本。“建议上限”在方案 A 表示隐式驱动 maxForce，在 C 表示**包括重力在内的总外加请求上限**。C 的 Kp/Kd 用于显式 actuator，其隐式 Kp/Kd 取零。表中增益保留计算位数方便复算。

|轴|厂家限额 / 最高 °/s|原 C1 maxForce|静载 / PD|C1 静载余量|建议上限|原 C1 Kp / Kd|C 显式 Kp / Kd 初值|待检验|
|---|---:|---:|---:|---:|---:|---:|---:|---|
|J1|400 / 120|20|<0.001 / 0.23|20.00|20|200 / 20|26.08 / 4.35|小静载、大惯量变化下的滞后|
|J2|400 / 120|150|142.16 / 144.87|7.84|170|4000 / 550|240.58 / 40.10|伸展时重力映射、瞬态余量|
|J3|194 / 180|60|48.85 / 51.43|11.15|60|2000 / 166|22.46 / 3.74|安装正向与 J2 耦合|
|J4|102 / 234|10|11.06 / 10.96|−1.06|12|300 / 12|4.08 / 0.68|k≈3000 后反向漂移与限幅|
|J5|60 / 240|10|5.63 / 5.75|4.37|10|1000 / 37|15.95 / 2.66|末端负载与姿态收敛|
|J6|60 / 240|5|1.89 / 0.61|3.11|5|150 / 7|2.95 / 0.49|低惯量腕部与速度噪声|

C1 采用 angular force drive，三台共用一组选值；匿名 session、PLAY 前按原生产基线覆写 J2/J3 的 maxForce 和 J4 刚度，其余由基线提供。USD angular 增益以每度表达时由 SI 值乘 π/180，运行 tensor 以 rad 读回，maxForce 的 Nm 无此换算。参数 JSON 单改数组不会自动让原 writer 写入其余轴。候选亦须独立核对实际六个命名轴的 getter。当前 0.2 rad/s 物理速度上限继续适用。[C1 数值](../../../../../../../../scripts/environments/configs/cr12_full_arm_drive_tuned_r8_v1.json) · [writer 与读回](../../../../../../../../scripts/environments/_cr12_m2_b_c1.py) · [三机选择](../../../../../../../../scripts/environments/_cr12_surface_contract.py)

## 5. 本机官方控制器与轨迹接口

本机环境 C:/isaacenvs/isaac45_harl，Isaac Sim 4.5.0.0，仓库 VERSION 2.1.0，editable isaaclab 包版本 0.36.23，解析至 E:/Project/IsaacLab_HARL/source/isaaclab/isaaclab/__init__.py。以下签名按该工作树与安装目录核实。官方 Lab 2.0.x 文档作示例参考，有分歧时采用本机实现。[Actuators 2.0.1](https://isaac-sim.github.io/IsaacLab/v2.0.1/source/api/lab/isaaclab.actuators.html) · [Differential IK 2.0 教程](https://isaac-sim.github.io/IsaacLab/v2.0.0/source/tutorials/05_controllers/run_diff_ik.html)

|本机组件|输入、输出与示例|本项目用途及代价|
|---|---|---|
|isaacsim.core.api 4.2.16，ArticulationController|initialize(articulation_view)，apply_action(ArticulationAction)；按 joint_indices 提交位置 rad、速度 rad/s 或 effort Nm。core/api/controllers/articulation_controller.py 再交给 view|官方命令分发；B 可沿用既有等价 tensor writer。该类自身不生成轨迹、计算重力或验证 Scanner|
|Lab DifferentialIKController|set_command(command, ee_pos, ee_quat)，compute(ee_pos, ee_quat, jacobian, joint_pos)；batched Torch，支持 pinv/svd/trans/dls，输出关节位置目标。run_diff_ik.py 在同一基座帧取末端量和 Jacobian|可代替局部 DLS 数学；仍需外参、浮基列、误差、增量与内层伺服，单独使用无法解释或消除负载|
|Lab OperationalSpaceController|compute(jacobian_b, current_ee_pose_b, current_ee_vel_b, current_ee_force_b, mass_matrix, gravity, current_joint_pos, current_joint_vel, nullspace_joint_pos_target)，按模式选填；Torch Jacobian 为 [N,6,J]，输出 [N,J] effort。run_osc.py 展示关节空间动力学输入|可选惯性解耦、重力补偿、零空间；重力由调用方提供，仍须总限幅。新增末端动态、基座投影及奇异位形验证，维护范围超过当前任务|
|isaacsim.robot_motion.motion_generation 8.0.6，Lula|LulaCSpaceTrajectoryGenerator(robot_description_path, urdf_path).compute_c_space_trajectory(waypoint_positions[K,J])，至少两途经点；get_joint_targets(t) 给出 q、dq。task-space 的 compute_task_space_trajectory_from_points(positions[K,3], orientations[K,4], frame_name) 生成另一条轨迹；见本机 lula/trajectory_generator.py 与 tests/test_trajectory_generator.py|需要匹配机器人描述、关节顺序、工具和时间约束；插值和时间改变需要重新扫掠。已有几何审查关节弧可直接供 B/C|
|RMPflow（同一 motion_generation）|根据机器人描述、URDF、RMPflow 配置及障碍物更新产生运动命令|涉及碰撞球、基座与世界同步，会改变实际路径；当前没有与该 mounted S0/I0 匹配并验过的配置。仅作候选调查|
|ROKAE xCore|C++ connectToRobot(remoteIP, localIP) 与运动命令通过 TCP/IP 连接控制器；SDK 可选 xMateModel 提供模型计算。厂家的 SDK 0.8.x 说明非实时轨迹规划在控制器内部执行|免真实控制柜的同型号离线闭环可用性仍待确认；未找到直接驱动本项目 PhysX view 的厂家插件；不引入外部执行时钟|

本机教学入口与厂家接口可复查。[Lab DIK 示例](../../../../../../../../scripts/tutorials/05_controllers/run_diff_ik.py) · [Lab OSC 示例](../../../../../../../../scripts/tutorials/05_controllers/run_osc.py) · [ROKAE SDK API](https://docs.rokae.com/en/docs/SDK/cpp/cpp_API/) · [xCoreSDK-CPP](https://github.com/RokaeRobot/xCoreSDK-CPP) · [xCore SDK 0.8.x 兼容性和非实时控制](https://docs.rokae.com/docs/SDK--0-8-x/SDK_Intro/)

## 6. Actuator、重力接口与 Gain Tuner

Lab ImplicitActuator.compute(control_action, joint_pos, joint_vel) 计算 PD+前馈的估计及裁剪值以便观察，返回原 action；实际 PD 交由 PhysX。IdealPDActuator 的同名接口计算 `raw = Kp·(q_ref−q) + Kd·(dq_ref−dq) + τ_ff`，通过 _clip_effort 按轴夹到 ±effort_limit 后，返回仅含 joint_efforts 的动作，位置和速度字段置空。输入是同设备 Torch 批 [环境数,6]，为每个周期构造独立 ArticulationActions。按 cfg、joint_names、joint_ids、num_envs、device 以及所需物性参数建立 actuator。可复用此纯张量计算，把六个 float32 请求按既有 NumPy view 的 DOF 名重排写回；无需接管场景或增加 physics step。注意 action 会被修改，参考值须单独留存给审阅。[本机 actuator](../../../../../../../../source/isaaclab/isaaclab/actuators/actuator_pd.py) · [逐轴裁剪](../../../../../../../../source/isaaclab/isaaclab/actuators/actuator_base.py) · [Lab 的显式/隐式写入示例](../../../../../../../../source/isaaclab/isaaclab/assets/articulation/articulation.py)

omni.physics.tensors 106.5.7，本机 extsPhysics/omni.physics.tensors/omni/physics/tensors/impl/api.py 的 ArticulationView.get_gravity_compensation_forces() 为固定基 [count,J]、浮基 [count,J+6]。旧的 generalized gravity getter 已弃用。当前浮动六轴预计返回 12 项，根部广义力含 N 和 Nm；接口示例的 [count,max_dofs] reshape 仅可直接用于固定基。按实际 view 元数据、命名 DOF、当前 q、实测基座姿态和场景重力验证根/关节布局；再取六个关节 Nm。历史 Jacobian 的 arm 列 6:12 可作线索，不能单据此决定重力切片。get_generalized_mass_matrices() 给整机广义矩阵，可在同一状态核对耦合。CPU 算的是 `τ_hold = −Σ Jcomᵀ m g_world`，WORLD 重力沿 −Z，大小 9.81000042 m/s²；getter 的语义为**补偿**，预期可按该符号直接加入。须在有显著正/负分量的已知构型检验对应轴，特别是 r1/t2 J4 负值；这里没有新 getter 实测。

本机 isaacsim.robot_setup.gain_tuner 2.0.3，gains_tuner.py 提供 setup(articulation_path)、initialize_gains_test(test_mode,v_max,T,joint_indices,fixed_joint_positions)、update_gains_test(step)，以选轴 正弦/阶跃 比较指令和反馈。它管理测试动作和状态，不应在有主时钟的自然任务中另行启动。R8 复用了试验思想并在 mounted 入口执行。以后版本 Gain Tuner 才展示基于惯量、自然频率和阻尼比的增益计算；本机 4.5 的上述接口没有给 CR12 输出这组增益。第 15 节只借用二阶关系，明确 ω 的单位。[R8 试验流程](../20261124/CR12_GAIN_TUNER_ASSISTED_BOUNDED_FULL_ARM_DRIVE_TUNING_REPORT.md) · [NVIDIA 5.1 Gain Tuner，版本对照](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/robot_setup/ext_isaacsim_robot_setup_gain_tuner.html)

## 7. 标准关节轨迹控制的可行性

B 的接线最短。现有实时 q0→q1 关节弧可以直接输出 q_ref 及其差分 dq_ref 给现有 position/velocity writer，取消累计目标。难点在静止时：dq_ref 与 dq 趋零后，为维持重力，弹性驱动需留下约 τ_hold/Kp 的误差。按 12 个冻结 endpoint seed、各自基座和 S0/I0，先取 q_static≈q_seed−τ_hold(q_seed)/Kp，再用完整 FK 计算它相对于 seed 的 Scanner 位姿差，得到 **38.20–50.03 mm、2.70–3.48°**；r1/t2 为 47.59 mm、3.42°。这是未计饱和、摩擦、基座柔性和重力随 q 改变的一阶估计，不是闭环运行测量。仅放大 maxForce 不会改变未饱和区的弹性斜率。提高隐式刚度或改变负载模型可能改善 B，但现有证据不支持它能以 C1 增益通过 2 mm / 0.25° 原窗口。[各端点计算及数值](../../../../../../../../logs/scan_assignment/s2_b_r2_assessment/assessment.json)

C 沿用这条关节参考，以当前状态的重力需求作为前馈；理想静止时，PD 仅需补偿前馈误差、摩擦及其他扰动，能够减少受载位置偏置。预期优势随构型而变化：机器人伸展时前馈自然增大，换任务不需重新建立一段累计位置偏置。连续任务仍需按实测 q/dq、实际 base 和上一持有姿态重新起步；有效重力、PD 速度、基座响应和实际碰撞都影响最终可行性。

## 8. 隐式、显式与力矩限幅

4.5 tensor 的 set_dof_actuation_forces(data,indices) 对指定 articulation 行写**整行 DOF** 外加力；data 为 [count,max_dofs]，indices 选 articulation，不支持按 DOF 稀疏写。get_dof_actuation_forces() 读外加 actuation 通道。文档明确该通道独立于隐式 PD 力。隐式 PD + 单份重力可以表达前馈，却不能用隐式 maxForce 或外加 effort 的单独裁剪证明两者之和受同一 cap 约束。再加显式 PD 会重复反馈；再启用 OSC 重力或关节禁重力会重复或改变补偿。force drive 的 PD 量按力矩产生，acceleration drive 按有效惯量将期望加速度转为力；同一组增益的物理含义不同。本项目使用原 force 类型与全局重力。

C 拟在**受控六轴**将隐式 stiffness、damping 置零并实读确认；显式 actuator 对 PD 与唯一一份重力之和裁剪。effort_limit 是这一请求的应用层保证；显式设置、读回 effort_limit_sim/maxForce 以及 velocity_limit_sim=0.2，避免默认值差异。独立外力、接触、关节限位、摩擦、支撑约束仍可产生额外反力，因此上限只约束受控驱动请求。不能把回读请求或关节传感器净反力记作已辨识的驱动输出。当前 NumPy tensor 与 Lab Torch 之间需要明示批维、dtype、设备、拷贝和 slot 排序；复用一个已初始化的 view 和现有物理回调，记录三机转换和回读耗时，避免暗中同步拖慢 120 Hz。

在每个拥有控制权的 Physics 边界从同钟 q/dq 更新重力及 effort，一次计算、一次写入并回读。已提交 k 的作用由 k+1 的实际反馈评价。显式模式下运输、停靠、扫描保持及离站都需有**唯一活动持有者**持续给出与原阶段一致的参考；旧 position-only hold 在零隐式增益下无法维持姿态。交接时先冻结实际参考、核对所有权，将整行请求交给下一合法持有者；释放、失败及 reset 按既有安全停机语义撤销旧请求，核对 idle/停机时的实际接管及残余 effort。不能在需要承重且还在推进物理时直接清零后无人持有，也不能让退役 owner 再写。每周期重发与交接主动清理使设计不依赖后端自动清除；4.5 对该场景的跨步留存和 reset 后读回待隔离实测。全队先审几何再提交；若部分 setter 已成功后出现故障，记录实际写入前缀并按原失败收尾，禁止伪造整队原子提交。

## 9. 已有实测反馈与模型负载

S2-B-R1 的紧凑数据覆盖 r1/t2、r2/t3 自接管起 3,221、4,605 个实测边界，7,824 次有下一反馈的提交。用 Physics 对齐 q/dq 与活动双目标，首错的未提交候选单列。R8 另有 r1/t13 的 8,769 个带活动 getter 的状态，8,768 步后通过原 PoseMonitor。R6-R2 r1/t2 在近目标起点得到 283,214 个有效 WORLD 点，覆盖近目标保持；S2-B 自然运行停于 0/4。这三种起点和结论应分别引用。[R1 对齐与首错](M3_N4_S2_B_R1_LONG_HORIZON_A2_TRACKING_DIAGNOSIS_REPORT.md) · [R8 完整单臂轨迹](../20261124/CR12_GAIN_TUNER_ASSISTED_BOUNDED_FULL_ARM_DRIVE_TUNING_REPORT.md) · [R6-R2 扫描起点](M3_N4_M2_B_R6_R2_EXECUTION_GUARD_REVIEW_AND_TARGETED_NATIVE_RECOVERY_REPORT.md) · [S2-B 自然前缀](M3_N4_S2_B_FULL_NATIVE_MULTI_TASK_EXECUTION_INTEGRATION_REPORT.md)

在上述实测样本，按轴汇总最大 |active_q−q| 为 **[1.340,34.725,26.246,35.016,5.574,3.687] mrad**，最大 |dq| 为 **[0.01033,0.05826,0.04598,0.03272,0.07791,0.07797] rad/s**。按同刻 getter 重构 C1 的弹簧与阻尼两项，绝对峰值见表 A。真实记录包含目标与关节反馈；真实 solver drive torque、motor torque 和饱和位仍为 UNKNOWN。

CPU 按 S0/I0 质量和 COM 计算抗重力。已有 S2-B 两条前缀的六轴峰值依次为 [<0.001,117.72,48.60,10.08,5.55,0.56] 和 [<0.001,120.67,47.37,8.39,4.55,0.16] Nm。R8 每 24 步及最后一步的 367 个实测姿态为 [<0.001,119.27,46.15,7.79,3.08,0.02] Nm。配对覆盖包括十条已缓存 CPU 首站关节序列（每 24 步及终点，各自末端与冻结 seed 的最大轴差 <0.001 mrad）；r1/t1、r2/t2 的首站用零姿态到冻结 seed 的 201 点理想弧补足。另沿 r1/t2→离站关节姿态、运输保持→r1/t1 各插值 201 个点，只作载荷采样。没有重跑 12 条闭环，也没有用插值冒充实际离站。[S2-A 首站和接续证据](M3_N4_S2_A_NATURAL_EXECUTION_READINESS_AND_INTEGRATION_REPORT.md) · [按来源列出的采样数量和端点](../../../../../../../../logs/scan_assignment/s2_b_r2_assessment/assessment.json)

全范围 J4 的 11.063 Nm 来自 r0/t2 缓存中段；r1/t2 缓存弧为 10.484 Nm，实际截断前缀为 10.076 Nm。J2 的 142.158 Nm 来自 r1/t1 理想首站弧，已缓存的 r0/t1、r2/t1 也达到 142.157 Nm。近似竖直轴 J1 静载很低，但加减速与横向耦合仍会要求力矩。逐点静载没有包含惯性、速度耦合、接触或执行器动态；样本峰值不能外推至整个工作空间。

## 10. 35 mrad 在三种控制语义下的含义

C1 的 Kp×0.035 为 **[7,140,70,10.5,35,5.25] Nm**。J2 的纯弹性能力已低于代表静载 142.16；J4 对应 10.5，而原 cap 只有 10，模型峰值 11.06。J3/J5/J6 的弹性值高于其原 cap。实际运动还有阻尼和求解器项；同一角间隙在六轴上不代表同一负载百分比。Physics 9836，J4 的 q_ref−q 为 −1.964 mrad，活动 q_cmd−q 为 −35.016 mrad，未提交候选为 −35.061 mrad。同刻模型 τ_hold=−10.076 Nm，双目标 PD 估计 −10.958 Nm。小名义误差与较大活动间隙可以同时出现。[R1 同钟复算](M3_N4_S2_B_R1_LONG_HORIZON_A2_TRACKING_DIAGNOSIS_REPORT.md)

- **A** 继续保留原 raw DLS 0.035、累计候选对实测 0.035、每步 0.00125 rad 和差分 0.15 rad/s 等保护。增加上限后仍可能先触发积累间隙；不得预认升力矩即能通过。
- **B** q_cmd=q_ref，保留实际跟踪误差及参考速度/连续性监视。raw DLS 和历史积分器审阅只适用于 A；若要把 35 mrad 定为关节跟踪失效线，需另有位姿、几何或失控依据。
- **C** 没有积累的位置命令。记录 q_ref−q、dq_ref−dq、重力、未裁剪与已裁剪总 effort、限幅持续时间及真实轨迹偏离；35 mrad 可作与 A 对照的诊断量。以独立的总请求限幅、实测位置/速度、实际路径和原 PoseMonitor 保护相应功能。关节硬限、物理轴速 0.2、现有实测速守卫 0.25 rad/s、碰撞/接触、真实反馈、控制权、停止及失败传播继续适用。新保护的数值及处置需由后续证据决定。本轮所有现行检查照常生效。

## 11. 控制方案与维护成本（表 B）

|方案|能否落地、构型适应性|驱动与审阅工作|训练、服务器迁移、长期维护|
|---|---|---|---|
|A · 原 A2＋统一上限|现成链最短，R8 有长程成功；DLS 可纠正末端残差，受载时需积累偏置|原增益、原 writer 语义和数值 reviewer 可沿用，仅增加候选上限的写入/读回范围|训练合同无变化，部署成本最低；逐步 DLS、历史间隙与负载相互影响，后续诊断成本高。唯一对照|
|B · 标准关节轨迹＋隐式 PD|可直接提交现有曲线；估算平衡误差明显超过扫描窗口|改参考与 reviewer 较轻，但需重新证明整段与终端受载误差；只升上限无法解决静差|无新增策略训练；服务器已有驱动。实现最少，调高刚度后仍有整定和稳定性代价。本轮不单开实验|
|**C · 标准关节轨迹＋显式 PD＋重力**|本机有三个必要部件；同一架构随实际构型计算重力，保留原终点和到位证据|更换受控轴工作模式、单一 effort writer、跨阶段保持与独立力矩审阅；首轮接入成本最高|无新增策略动作或训练。服务器须有相同 tensor 扩展、资产和 Torch；需量测三机转换/回读。若隔离验证成功，去除逐步 DLS/积分及相应故障排查，长期维护有望降低|

## 12. MRTA 接口与路径兼容性

Viewpoint CSV → 离线 Station/IK → Execution Map → MRTA Task ID → Carrier Transport → 机械臂定位 → Scan → Complete / Release。固定目标和真实安装来源贯穿整个请求。Proposal、Resolver、Effective Assignment、Authority、failed-pair、Reward、Actor/Critic/HAPPO 和真实扫描合同不需要增加动作或字段语义。使用原始定位达成事件触发真实取帧与 custody/正常 OFF；执行失败按现有所属阶段记录与传播，适用时释放或重分配。原自然全队停止与普通任务释放应各保留其原有触发条件。[S2-B 执行与审阅](M3_N4_S2_B_FULL_NATIVE_MULTI_TASK_EXECUTION_INTEGRATION_REPORT.md)

同一关节曲线只复用名义几何。effort 命令不指定下一真实位置，不能把 q_ref 当作已执行位置交给几何证据链。提案时仍以现有全队几何消费者检查当前姿态、结合实际速度、原物理速度界和一步可达范围评估的预测中点与终点，另检查参考扫掠；下一边界以实测 q、Carrier/基座和 peers 回查实际位移、扫掠、支撑与接触。需要在隔离样本确认原预测覆盖实际，再谈复用原轨迹安全结论。若改变轨迹生成器、起点或桥接，则重新消费对应轨迹；一台定位成功也无法覆盖其他机器人运输、非零离站或共享通道。

## 13. 迁移与现有模块保留关系（表 C）

|现有文件或接口|建议动作|独立审阅依据|
|---|---|---|
|Station/IK、s2a_execution.json、任务输入及 assignment_cr12_execution_adapter.py 的任务合同|保留冻结 Station、seed、目标/来源及合法 owner；不增加在线备用 Station|相同 robot/task/request、实际 base 与目标身份|
|_cr12_reselected_control.py、_cr12_pose_control.py|复用 ActualStartReference 的 q0/q1、五次弧、时间域、FK、原 PoseMonitor；C 分支取 q_ref/dq_ref，桥接/末段按 §1 保持；原 DLS、Integrator 和双目标公式仅在 A 路径调用|独立复算参考和差分、硬限、时间窗、WORLD 终点，不以停止调用某个模块作为成功|
|_cr12_m2_b_c1.py、_cr12_surface_contract.py、mounted_transfer_scene|原 C1 baseline 独立保留；隔离候选独立选择和 writer，明确六轴零隐式增益、effort 和速度上限|核对 USD 合成、名称重排和同一次运行的真实 getter；仅改 JSON 不充分|
|_cr12_arm_positioning_session.py、_cr12_multi_robot_control.py、_cr12_multi_robot_runtime.py 的 prepare / _dispatch|维持同一 Physics owner、全队预检和事务记录；新增一个以 effort 为唯一输出的提案形态，运输、扫描、非零离站与停机均交接到相应持有者|区分候选、写入、同钟回读、commit、下一拍反馈、部分失败；对原 position-only 通道的约束按模式匹配|
|_cr12_multi_robot_numeric_review.py、_cr12_multi_robot_review.py、隔离 reviewer|保留 A2 历史复算；C 独立重算 PD、前馈符号/索引、逐轴裁剪、时序与接管；用实际几何和 Scanner WORLD 判到位|复核发布的 effort 与下一拍反馈；不伪造旧位置/速度 setter，也不由控制器自报通过|
|run_cr12_full_arm_tuning.py、run_cr12_isolated_camera.py；扫描、OFF、Authority、生命周期与学习模块|借用隔离入口的 mounted 场景、主时钟及实测读取；正式自然入口留待另案；扫描与业务消费者沿用|保留资源收尾、实际相机来源、真实帧和任务终态的独立证据|

## 14. 推荐与选择条件

推荐 **C 做有限隔离验证，A 做唯一对照**。优先复用官方显式 PD、tensor 重力与 effort 接口；定制部分限于原关节参考、已存在的安装/几何适配、事务、跨阶段持有与证据。只用厂家大力矩、只换官方 DIK 或只增加弹簧刚度，都无法同时给出构型相关抗重力和一个可审阅的总请求。最有价值的结果是能否以同一套配置达到原 Scanner 判据。若证据显示原 A2 只改统一上限便已可靠通过，而 C 的 effort 映射、连续持有或终端精度不能成立，则继续采用有证据的 A，不因官方模块存在而强行迁移。

## 15. 统一上限与增益初值的计算依据

在每个轴 i 上取代表性样本的 `G_i=max|τ_hold|`。用 S2-B 的同刻实测状态/活动双目标及 R8 的配对样本，取 `R_i=max|τ_linear_PD−τ_hold|`，为 [0.217,27.779,5.249,0.882,2.218,0.052] Nm。这里的差额混合了动态、摩擦、隐式求解误差、端点初态和模型误差。工程候选为 `max(C1上限, ceil(G_i+R_i))`，单位 Nm。它允许静载与历史差额在不同时间达到各自峰值，同时保留已有上限较高的轴，因此得到 **[20,170,60,12,10,5] Nm**。新 J4 在本批模型峰值上方约 0.94 Nm，J2 约 27.84 Nm；这不是全工作域保障。原 R1 的 10/11 Nm 局部单轴对照仍可解释历史，这里按新研究问题给出跨轴、跨构型规则。没有按厂家限额乘固定系数。

在 4,216 个姿态用各体 COM 平动及转动 Jacobian、局部惯量构造固定当前基座的六轴质量矩阵 M。其他轴锁止时单轴惯量为 Mii，自由响应时取 1/(M⁻¹)ii；实际有弹性的 mounted 基座和闭环其余关节会改变它们。后者的样本最小值为 [0.1811,1.6707,0.1559,0.02834,0.1107,0.02047] kg·m²，最大值为 [12.9754,6.9303,0.9119,0.2824,0.3062,0.06665]。样本含缓存关节弧、理想弧、R8 及对齐的 S2-B 实际姿态；脚本在实测抽样点独立复算静载并与 R1 数组比对。

选用工程响应目标 ω=12 rad/s（1.91 Hz）、ζ=1；Δt=1/120 s，一步 ωΔt=0.1，理想单模态的响应时间为数个 1/ω，留给原 1 s 稳定窗口采样。按 Kp=Iω²、Kd=2ζIω 建立显式 PD 初值。先用每轴样本中位惯量，线性化耦合系统在零延迟半隐式 Euler 下的最大离散谱半径为 **7.449**，故舍弃该组。取各轴观测到的最小自由响应惯量后为 **0.99894**，得到表 A。该筛选只对固定 M、小信号、无裁剪的近似系统成立，未积分任何新物理轨迹；大惯量处慢模态可能用尽原 5 s 定位余量。在 J4，未补偿的 0.1 Nm 用候选 Kp 平衡仍需约 24.5 mrad，故该组只适合先做隔离测量，终端残差尤其重要。若官方重力与实际模型不吻合，简单放大上限也无法消除误差。[逐轴惯量、限幅与谱半径](../../../../../../../../logs/scan_assignment/s2_b_r2_assessment/assessment.json) · [CPU 复算脚本](../../../../../../../../logs/scan_assignment/s2_b_r2_assessment/assess_loads.py)

## 16. 仍待确认

实物子型号、传动/转子惯量、摩擦与有效载荷实测、连续输出及热降额、适配 S0/I0 的厂家增益仍缺证据。Native 需确认浮基重力形状/轴映射/符号，运行时合成质量与重力方向，实际停车支撑、各阶段 effort 的生命周期、显式模式速度约束、请求 clipping 与实际响应的关系，以及候选在不同构型的整段收敛。原隐式 solver 的驱动力矩和实际饱和仍未知。CPU 不足以决定带宽优于原方案或给出可部署的最终 Kp/Kd。

## 17. 下一轮有限 Native 计划（待另行决策）

建议上限 **4 次隔离 App**，同一 mounted S0/I0、Scanner、重力、碰撞、dt、原速度、原任务身份及几何消费者。冻结 A 与 C 的版本和表 A 数值，先看局部，再看整段。所有运行均沿用原失败与资源收尾；不因初态难以复现而追加重复试验。

1. **局部 A / C1**。从 r1/t2 的 k≈3000 同钟样本恢复明确可设置的 root/Carrier、q/dq、实际支撑、活动 q/v、previous、局部时钟及冻结的完整参考索引。不能从恢复点重新生成以该点开头的弧；预先对齐名义轨迹与原 reference。PhysX 接触缓存、求解器热启动等不可完全重建。冻结共同观察窗，例如 k=3000…3600，覆盖已观察反转与预测高载；原保护先触发即封存。用实际方向、误差与首错类型描述相似程度，不要求恰在 3220 停止。
2. **局部 A / 统一 caps**。初态、参考、旧隐式 Kp/Kd、A2 及保护同第 1 次，仅替换六轴上限向量（J2、J4 两项发生变化）。1↔2 能分离**上限配置整体**的作用，不能区分 J2 与 J4 的单轴因果。观察 J4 反转、35 mrad、J2 响应及是否仅推迟拒绝。
3. **局部 C / 同一 caps**。相同实测初态、参考相位、dt 与上限，用表 A 显式增益与官方重力。初始化和首拍登记当前 getter、命名 DOF、基座、重力向量、无隐式 PD；在原负载路径上用独立静载复核有符号分量。在足以解释映射前不提交有歧义的力矩。与 2 比较的是**控制器、其增益及重力的整体**，无法单独归因于重力；可在同一数据上离线列出有/无前馈的未裁剪请求作解释。停止条件为原有效安全/几何失效、错误所有权/方向或预算耗尽；记录局部实际误差及裁剪持续时间，单次接近上限只作观测。
4. **完整 C / 同一配置**。局部具备可信执行后，再从 r1/t2 运输后真实 q0/dq、基座和持有目标开始，经过接管、整条关节弧、终端保持；禁止近目标初始化代替完整行程。沿用全队几何消费者或带冻结 peers 的隔离等价输入，记录与自然动态交互的覆盖差异。每步记录 time、q/dq、q_ref/dq_ref、重力、raw/clipped effort、setter/getter、基座、Scanner、接触/扫掠和来源。原 PoseMonitor 要求位置 ≤2 mm、姿态 ≤0.25°、速度 ≤0.01 rad/s，连续 ≥1 s（120 Hz 时 121 个边界）。若沿用真实相机入口且已到位，可在同次 App 取帧、核 custody 和 OFF；扫码未覆盖则单列。记录结束时控制权和资源收尾。此轮结果只支持对应局部或完整**隔离定位**，自然多任务恢复仍须独立验证。

若局部无法建立正确的控制权、重力映射或出现原物理保护失效，则结束受影响的运行，保留已取得的对照；不把预算余量用作自动增益搜索。不把离站建议或单臂成功升级为新增生产门控。

## 18. 修改范围与停止状态

仓库 main，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`。工作树已有未提交工作，暂存区为空。此次新增本报告、忽略目录下的 CPU 分析脚本与 JSON，并更新 TASK_PROGRESS 和 REPORT_INDEX。优先使用 s2_b_r1_tracking 紧凑数组、R8 压缩反馈和冻结参考；未重扫 6.10 GB Journal。生产 A2/C1、实际保护和自然输入保留为对照。未启动 Native、训练或新物理实验，未安装依赖，未执行 Git 写操作。交付停在方案审阅。

`CURRENT_A2_CONTROLLER_ASSESSMENT_COMPLETE` · `OFFICIAL_CONTROLLER_CAPABILITY_REVIEW_COMPLETE` · `CR12_MANUFACTURER_PARAMETER_REVIEW_COMPLETE` · `UNIFIED_DRIVE_CONFIGURATION_ASSESSMENT_COMPLETE` · `STANDARD_CONTROLLER_REUSE_RECOMMENDATION_PREPARED` · `TARGETED_NATIVE_VALIDATION_PLAN_PREPARED`

