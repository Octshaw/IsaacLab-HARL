# S2-B-R6-A · 原生隐式关节伺服评估与最小接入设计

2026-11-28 · 离线工程决定

**选 A。仅推荐原生隐式 Acceleration Position Drive 进入一次 r1/t1 局部定位验证。** 历史原生 Force 驱动通过了单轴 5° 测试和小范围多轴激励。完整 A2 长弧还使用了 DLS、积分及命令偏差保护。在本轮核查的 CR12 记录中，没有找到直接用 Acceleration 驱动跟踪连续六轴长弧的 Native 结果，也没有找到已经充分验证失败的等价组合。

| 决策问题 | 本轮回答 |
|---|---|
| 本机能用吗？ | 4.5 的 USD 支持选择 acceleration，Tensor 提供原生类型、增益、限位及双目标的读回。CPU 已在真实资产的三个匿名引用上验证 18 个关节属性。当前 mounted 场景加载后的类型、限力和运动效果仍待实测。 |
| 公共初值如何定？ | 复用项目已有的名义频率 12 rad/s、阻尼比 1，按归一化模型取六轴相同的 144 s⁻²、24 s⁻¹。三机所有阶段使用一套。根据既有重力记录从批准力矩中划出固定预算，无须开启 Gain Tuner 或逐轴扫描。 |
| 哪些控制环节可退出？ | 局部候选直接提交现有同步 quintic 的 q_ref、dq_ref。该分支跳过软件 IdealPD、显式 PD 力矩复算、A2 在线 DLS、外部积分及 A2 累计命令偏差门控；保留实际反馈、一次有界重力输入、运动与业务保护。 |
| 下次工作落点？ | STOPPED 配置选择、现有 owner 的双目标与重力提交、反馈和独立审阅。先补齐末端两个碰撞形状与静态工件的几何配对，再从源 6683 的合法入口检验整段定位。只有实测能回答跟踪、净空及总停稳时间是否改善。 |

[独立参数草案](../../../../../../../../logs/scan_assignment/s2_b_r6_a_native_implicit_servo_assessment/proposed_acceleration_drive.json) · [离线回执](../../../../../../../../logs/scan_assignment/s2_b_r6_a_native_implicit_servo_assessment/offline_evidence.json) · [CPU/OpenUSD 复核脚本](../../../../../../../../logs/scan_assignment/s2_b_r6_a_native_implicit_servo_assessment/assess.py)

## 1. 历史证据和可恢复基线

下表依次区分原生 drive、目标生成、软件 effort 与实际验证范围。角速度按关节计。历史早期的加速度由对应轨迹给出，不能套用当前 0.7 rad/s²。

| 阶段 | 原生与目标；DLS / 外部积分 / 软件 PD | 重力、增益及限力 | 速度、运动证据及失败边界 |
|---|---|---|---|
| 9 月独立固定底盘，lift0 | Force；J2 从 0 到 5° 的 2 s quintic，其他轴保持，同时发解析 q/dq；无 / 无 / 无 | 物理重力，驱动以误差抗载；原 K、D、限力见下文 | 原生轴限 0.2 rad/s；参考峰速 4.6875°/s、峰加速度 7.217°/s²。原条件在第 600/720 拍出现 J5/J6 速度问题；设置 external forces every iteration 后完成 720 拍，末窗 121/121，J2 最终 5.298°。这是当时的关节验收。 |
| mounted C1 局部 T1–T3 | Force；固定保持、单轴平滑小步及 J2/J3/J4 正弦双目标；无 / 无 / 无 | 物理重力、无独立补偿；C1 的 K、D、限力见下文 | 原生 0.2 rad/s。T2 单轴 0.04 rad/1.5 s；T3 两个 2 s 周期，三轴幅值 0.012/0.014/0.00005 rad。J4 指令峰峰值 0.10 mrad，实测 1.09 mrad。 |
| mounted A2/C1 和 S2-B-R1/R2 | Force；实际起点 IK 与 quintic，再用前参考的 Scanner DLS 修正和逐拍累计命令，差分得到提交速度；有 / 有 / 无 | 同一 C1，重力由驱动位置误差承受；R2 另做离线负载评估 | 名义速率预算约 0.07997 rad/s，实际下发还含纠偏。孤立 r1/t13 达稳，8,768 拍；正式 r1/t2 在源 9836 的 J4 已生效偏差 −35.016 mrad，未提交候选 −35.061 mrad 超过 35 mrad。力矩余量不足获支持，实际饱和未知。 |
| S2-B-R4 正式对照 | 原生 Force 弹簧、阻尼清零；实际起点关节弧，软件 IdealPD + 单份原生重力，合成后逐轴限幅；无 / 无 / 有 | R4 配置的六轴 K/D，批准总帽 C；保留通常物理重力 | 原生 0.2 rad/s；低速 t1 参考 4,260 拍、35.500 s。正式 M3/N4 指定分配完成 4/4 扫描、交付与退役。 |
| R5-A 至 R8 | 同一显式结构，先调整时间律，再调整三机共享阻尼；无 / 无 / 有 | R2 短弧沿用原增益；R5/R8 更新公共阻尼，C 不变 | 原 502 拍短弧约 30°/s，端点后 8 s 未成窗；较缓 T 实测 21.105°/s，最长 48/121；共享增益在原短弧 8.583 s 成窗。R6 长弧实测 59.767°/s，8 s 内未成窗；R8 同参考 r1/t2 共 11.192 s，端点后用时 7.058 s。 |
| R5-B-R1 至 R5 | 同一显式共享 R8 结构；校正基于关节参考的 Scanner FK，建立点到点合同并接入正式流程；无 / 无 / 有 | 原生 K/D 为 0；单份重力，软件合成按 C 限幅 | 当前参考 100°/s、0.7 rad/s²，原生轴速 1.92 rad/s，实速保护 2.00 rad/s。R1 确认真实在途偏差；R2/R3 将旧在途 divergence/no-progress 按定位合同作为诊断。R4 正式完成 3/4，r1/t1 失败；R5 查实形状对遗漏。 |

历史参数均按 J1→J6。固定底盘 K=[200,4000,2000,200,1000,150] Nm/rad，D=[20,550,166,12,37,7] Nm·s/rad，帽=[20,60,30,10,10,5] Nm；C1 仅将上述 K 的 J4 改为 300，帽改为 [20,150,60,10,10,5]。磁盘 USD 自身六轴 maxForce 均为 300，历史场景覆盖值和软件配置各有独立来源。R4 软件 K 约 [26.085,240.578,22.456,4.082,15.945,2.947]，D 约 [4.347,40.096,3.743,0.680,2.658,0.491]；R5-B 公共 D 约 [15.669,40.096,17.777,1.601,2.658,0.491]。两套显式配置的完整精度和各自单位见原文件。[5° 复测](../../202609/20260930/CR12_EXTERNAL_FORCES_SINGLE_FACTOR_REPORT.md) · [C1 原始范围及 A2](../20261124/CR12_GAIN_TUNER_ASSISTED_BOUNDED_FULL_ARM_DRIVE_TUNING_REPORT.md) · [A2 长程首错](../20261125/M3_N4_S2_B_R1_LONG_HORIZON_A2_TRACKING_DIAGNOSIS_REPORT.md) · [R2 驱动与负载评估](../20261125/M3_N4_S2_B_R2_STANDARD_CONTROLLER_REUSE_AND_DRIVE_CONFIGURATION_ASSESSMENT_REPORT.md) · [R4 验收](../20261127/M3_N4_S2_B_R4_STANDARD_SERVO_RUNTIME_INTEGRATION_AND_NATIVE_ACCEPTANCE_REPORT.md) · [R4 参数](../../../../../../../../scripts/environments/configs/cr12_standard_joint_servo_v1.json) · [R5-B 参数](../../../../../../../../scripts/environments/configs/cr12_shared_joint_servo_r5b_v1.json)

对当前 r1/t1，快速参考为 425 拍、3.542 s，两条名义 Scanner 路径按归一化进度比较最多差 0.824 mm、0.0787°。快速已观测前缀的跟踪峰差约 231.714 mm、20.594°，低速约 2.435 mm、0.222°。源 6932 的快速名义外壳距工件 46.168 mm，低速相近进度实测为 46.672 mm，快速实际及一步预测的外壳源几何已经相交。源 6933 的 link_6/工件原生禁止接触为 276.547 N。快速仅 249 个完整配对间隔，第 250 拍为部分读数；两条轨迹的实际初态也有差别。换驱动值得验证的理由是实际跟踪损失了余量；碰撞检查遗漏另有明确的修复位置。[R5-A 终态与在途响应](../20261127/M3_N4_S2_B_R5_A_R8_SHARED_J1_DAMPING_SAME_REFERENCE_NATIVE_VALIDATION_REPORT.md) · [正式合同](M3_N4_S2_B_R5_B_R3_FORMAL_CONTRACT_COVERAGE_AND_INTEGRATION_READINESS_REPORT.md) · [接触诊断与时序](M3_N4_S2_B_R5_B_R5_R1_T1_CONTACT_DIAGNOSIS_AND_CONSERVATIVE_MOTION_ASSESSMENT_REPORT.md)

## 2. 安装、驱动机理与证据等级

| 证据 | 已核对的内容 |
|---|---|
| 安装与历史场景 | 指定解释器 C:/isaacenvs/isaac45_harl/python.exe；Isaac Sim 包 4.5.0.0，安装构建 4.5.0-rc.36+release.19112.f59b3005.gl；Kit 106.5.0.162521；omni.physx / omni.physics.tensors 106.5.7；PhysXGpu_64.dll 5.5.1.0；OpenUSD 0.22.11。工程 VERSION=2.1.0，isaaclab 扩展/包 0.36.23。历史 R5-B-R4 launch02 的 console 和启动事件 carrier_scene_configuration、m2_native_context 交叉定位运行环境。 |
| 项目挂载 | fixed_lift0_v1 浮基 articulation 的 AGV 以固定约束连接运动学 Carrier；六个旋转轴，Scanner 刚性并入 link_6。历史场景为米、千克、约 9.81 m/s²，GPU/TGS、120 Hz、articulation 位置/速度迭代 8/2、逐迭代外力开启。候选继承挂载、惯量、关节限位、碰撞和相机。 |
| 官方 SDK | Reduced-coordinate articulation drive 在约束求解中同时利用位置、速度误差。Force 给出闭环力矩；Acceleration 以期望加速度为驱动目标，求解器结合系统有效惯量形成受限的驱动力。驱动、关节限位、接触、安装约束在同一物理步内相互作用。 |
| 本机源码 | USD 的 UsdPhysics.DriveAPI(prim,"angular") 及 type 属性；本机 ArticulationView.get_drive_types() 明定 0 无、1 Force、2 Acceleration，并有对 acceleration 返回 2 的安装测试用例。本机有位置/速度目标 setter/getter、K/D、角限位、速限、驱动力矩帽及独立 actuation force。直接复用现有 Tensor view 即可。 |
| 本轮 CPU | 未打开 Kit。三个独立匿名引用覆盖真实六轴；18/18 的 type、stiffness、damping、maxForce、maxJointVelocity 写读一致。磁盘原类型均 force，4 个 USD 文件核对 SHA-256。这个检查仅覆盖属性组合与写入单位，未实例化 mounted solver。 |
| 仍需 Native | 最终 view 的轴序、类型 2、增益、物理限位、驱动帽与实际轴速上限，以及同步双目标/单份外力在该场景中的效果。无可靠 drive-only 读数时，实际驱动力矩、饱和区间、工件接触响应和停稳改善为 UNKNOWN。 |

R4/R5 显式 PD 用第 k 拍测得的 q/dq 算一次 effort，与重力合成限幅后作用于下一物理间隔。原生 drive 将双目标交给该间隔的求解器，约束迭代可随求解状态修正驱动冲量。对局部转动惯量 I，Force 增益单位为 Nm/rad、Nm·s/rad，理想单轴频率约为 √(K/I)，同一组 Force 增益在不同姿态可有不同的快慢和阻尼。Acceleration 的 SI 增益单位为 s⁻²、s⁻¹，指定角加速度反馈尺度，减少手工估算各姿态惯量的依赖。达到驱动力矩帽时可用加速度仍随载荷改变；其他轴运动、重力、移动挂载、关节限位、求解迭代和接触都会影响响应。两种方法都可能出现受载静差。选 A 的理由是可以直接检验这种归一化能否减少非期望轴运动和 Scanner 偏差，现有证据无法预测无接触或精确停稳时间。[PhysX 5.5.1 Articulations](https://nvidia-omniverse.github.io/PhysX/physx/5.5.1/docs/Articulations.html) · [通用稳定性指南](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/latest/dev_guide/guides/articulation_stability_guide.html)

Isaac Lab 的 ImplicitActuator 把 drive 放在引擎中；其 compute 可按误差估算 effort 供诊断。现有 Tensor 路径已有同类物理接口，免于引入第二个 Articulation 管理者。本机 actuator_pd.py 的兼容逻辑会把单设的旧 effort_limit 映射给 effort_limit_sim；仅给旧 velocity_limit 时会警告并忽略它对隐式原生速限的配置效果。新旧值同时给出且冲突会报错。articulation.py 将隐式模型的限制写入原生 max force/max velocity。ArticulationController/Core 的 set_gains 也提供运行时 SI 与保存到 USD 的换算；本方案只选一条写入路径。[本机 ImplicitActuator](../../../../../../../../source/isaaclab/isaaclab/actuators/actuator_pd.py) · [Articulation 消费端](../../../../../../../../source/isaaclab/isaaclab/assets/articulation/articulation.py) · [官方 2.1.1 执行器参考](https://isaac-sim.github.io/IsaacLab/v2.1.1/source/api/lab/isaaclab.actuators.html) · [官方 2.1.1 配置说明](https://isaac-sim.github.io/IsaacLab/v2.1.1/source/how-to/write_articulation_cfg.html)

## 3. 一套公共初值、重力与限力

本机源码定位以 `C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/` 为根。Tensor 的类型枚举与上限见 `extsPhysics/omni.physics.tensors/omni/physics/tensors/impl/api.py` 的 `ArticulationView.get_drive_types`、`get_dof_max_forces`；同文件的 `set_dof_actuation_forces` 与 `get_gravity_compensation_forces` 是独立接口。限力测试见 `extsPhysics/omni.physx.tests/omni/physxtests/tests/PhysicsDriveAPI.py` 的 `test_articulation_revolute_joint_drive_force_limit`。调参工具见 `exts/isaacsim.robot_setup.gain_tuner/isaacsim/robot_setup/gain_tuner/gains_tuner.py` 的 `get_sinusoidal_joint_commands`、`get_step_joint_commands` 和 `set_stiff_gains`。这些安装测试提供源码证据，本轮仅执行离线回执中的属性读写和算术检查。

| 量（J1→J6） | 纸面候选 | 写入或判读方式 |
|---|---|---|
| type、频率、阻尼 | acceleration，ωₙ=12 rad/s=1.910 Hz，ζ=1 | 继承原项目的名义响应尺度。按单位等效惯量 P=ωₙ²、D=2ζωₙ，得 144、24，各六轴相同。ζ 是单轴、未限幅线性模型的设计值。 |
| USD / Tensor | session angular stiffness≈2.513274、damping≈0.418879；预期 Tensor SI 144、24 | 采用本机 angular gain writer 对每弧度系数乘 π/180 一次的约定。USD 角度/角速度目标为度/度每秒；运行时 Tensor 双目标直接传 rad、rad/s。限力 Nm 不做角度换算。若加载后 SI 读回不符合预期，记录单位或写入路径差异并停止运动。 |
| 总力矩 C | [100,300,120,60,30,30] Nm | 沿用正式批准的逐轴总预算。 |
| 重力预算 G | [1,143,49,12,6,2] Nm | 按轴取历史 R2 peak_hold 与 R5 fast/slow 真实命令重力分量绝对峰值的最大值，再向上取整到 Nm。全阶段固定。 |
| 原生 drive.maxForce = C−G | [99,157,71,48,24,28] Nm | STOPPED 时一次配置；外部 effort 只提交 clip(g_native,−G,+G)。例如 J2 的 300 Nm 分给驱动 157、重力 143。 |
| 速度和时间步 | 参考 ≤100°/s（1.74533 rad/s），参考加速度 ≤0.7 rad/s²；原生 1.92 rad/s，原实速保护 2.00 rad/s | USD maxJointVelocity≈110.0079°/s；位置/速度目标始终取实际生成值。ωₙΔt=0.10，自然时间尺度约 10 拍，无阻尼名义周期约 62.8 拍。只能筛掉明显量纲错误，无法证明 mounted 闭环稳定。 |

**参数来源。** 本机 URDF Importer 2.3.10 的 UrdfJointWidgetWithID 将自然频率、阻尼比交给导入器计算；本地 Lab 的 NaturalFrequencyGainsCfg 给出 P=mω²、D=2mζω，urdf_converter 调用编译绑定 compute_natural_stiffness，并在位置驱动阻尼计算中对 Force 使用 joint.inertia，对 Acceleration 使用 m=1。其转动轴 stiffness 和 damping writer 各乘一次 π/180。本轮只借用这套设计及写入约定，使用现有资产。R4 显式 K/D 曾用定基近似的六个 free_min 分别乘 144/24，直接照搬它们会为 Acceleration 引入六套无依据的归一化系数。官方 Franka 配置也用了隐式驱动，肩/前臂 80/4，高 PD 变体 400/80；机器人与负载不同。未查到可核实的 CR12 厂内伺服增益。Gain Tuner 2.0.3 的 gains_tuner.py 中，set_stiff_gains 写全轴 1e15/1e5 并请求保存到 USD；正弦工具生成匹配的位置与速度，阶跃工具在裁剪的关节范围间切换。它们用于激励、观察和手调，不能给出本 mounted 工况已验证的参数。两项指定的 Isaac Sim 4.5 网页入口在本次访问返回 404；具体行为以上述本机源码为准。[转换器配置](../../../../../../../../source/isaaclab/isaaclab/sim/converters/urdf_converter_cfg.py) · [角度换算与频率路径](../../../../../../../../source/isaaclab/isaaclab/sim/converters/urdf_converter.py) · [官方 Franka 资产配置](../../../../../../../../source/isaaclab_assets/isaaclab_assets/robots/franka.py) · [R4 增益原始依据](../20261127/M3_N4_S2_B_R5_A_R3_BOUNDED_TIME_LAW_AND_GAIN_BASIS_REVIEW_REPORT.md)

**为什么保留一份重力。** 两种原生驱动在 q=q_ref、dq=dq_ref 时都没有显式的重力前馈项。纯弹簧承担重力时须产生位置误差。R2 用 C1 和目标姿态算出的 r1/t1 静差量级是 50.031 mm、3.390°（CPU 近似）；R5 快速前缀记录的重力请求 J2 峰值已达 141.063 Nm。继续使用原生 get_gravity_compensation_forces() 的补偿符号及 select_gravity 的布局/模型校验。浮基有额外六个广义分量，只按命名 DOF 取六轴，在同一 owner 提交一次受限的外部前馈。物理重力保持开启；CPU 重力模型只帮助辨认顺序及符号。真实稳态偏差、补偿被裁剪时的下垂均需反馈确认。[R2 负载数据](../../../../../../../../logs/scan_assignment/s2_b_r2_assessment/assessment.json) · [既有重力轴序校验](../../../../../../../../scripts/environments/_cr12_standard_joint_servo.py) · [预算与实际峰值](../../../../../../../../logs/scan_assignment/s2_b_r6_a_native_implicit_servo_assessment/offline_evidence.json)

**限力语义及差异。** USD angular maxForce 在本接口表示旋转驱动的最大力矩。PhysX 低层的 eDRIVE_LIMITS_ARE_FORCES 区分每秒的力矩与单步角冲量，后者单位为 Nm·s，恒定力矩 τ 在一拍内的冲量为 τΔt。两种 drive 类型都受驱动上限约束；acceleration 类型并未把 maxForce 变成 rad/s²。本机 PhysicsDriveAPI.py 的旋转驱动测试把 maxForce 与重力力矩直接比较，平移测试按 force/mass×dt 检验。Tensor 的 get_dof_max_forces 仅能证明读出的驱动配置。本机 API 独立提供 set_dof_actuation_forces，没有发现将该外力自动计入同一 drive clamp 的保证。对拟用的 4.5 USD/Articulation 路径以公开的力矩语义设计；若实际后端的 force/impulse 约定或帽值不能核实，不依据一次 getter 数字放行。

若两个输入分别满足 |τ_drive|≤C−G、|g_sent|≤G，则 |τ_drive+g_sent|≤C。离线已核对逐轴四种符号角点。这与原 clamp(PD+g, ±C) 的分配有差异：静态预留会损失未用余量，重力超出历史范围会被裁剪，反向相消时也可能少用可用驱动力。该界限只覆盖本 owner 的主动输入，接触、限位、约束反力和净关节力矩另计。get_dof_actuation_forces 读回的是外部写入；link incoming wrench、软件估计和该 getter 都无法分离实际隐式驱动力矩。[PhysX 驱动限制](https://nvidia-omniverse.github.io/PhysX/physx/5.5.1/docs/Articulations.html) · [接口位置与回执](../../../../../../../../logs/scan_assignment/s2_b_r6_a_native_implicit_servo_assessment/offline_evidence.json)

## 4. 最小接入设计与单次局部验法

本报告、TASK_PROGRESS 与 REPORT_INDEX 位于工程文档目录；参数草案、复核脚本、数值回执及引用的历史紧凑数据位于本机受忽略规则管理的 `logs/scan_assignment/`。新 checkout 复算需要另备这些本机材料、原 USD 层与指定解释器。草案没有被任何默认运行入口引用。

| 正常入口 | 后续最小修改及独立可见证据 |
|---|---|
| STOPPED 场景与 owner | 在 mounted 场景完成既有配置后，由 _cr12_formal_servo.author_drives 的隔离候选分支只对六个命名角驱动写 session 类型、K/D、C−G、原生速限，避免随后的显式初始化再次清零。保留默认显式入口。初始化记录 stage/view、机器人、完整 DOF 名及重排、关节上下限，核对六轴 get_drive_types()==2、K/D、max force、max velocity。启用候选前以实际 q 安全接管，持姿 dq_ref=0，防止零默认目标造成首拍跳动。 |
| 任务、参考与运输保持 | 复用有效 MRTA 任务 → 原 Station/主 IK → ActualStartReference → 同步 quintic。沿用 _cr12_reselected_control 的实际起点参考、_cr12_multi_robot_control 的绑定，以及 _cr12_demo_reference 的反馈/Monitor；跳过 A2 propose。_cr12_standard_joint_servo.reference 的工作档返回解析 dq_ref。端点固定 q_end、dq_ref=0。运输、ARM 接管、采集、离站、接续和退役后的 hold 始终由当前 owner 负责，保留其他机器人的占位与持姿。 |
| 物理间隔 k→k+1 | 在 FormalServoTeam 的 owner/prepare/commit/feedback 接口下增加目标模式。按 run/robot/capture、source、Physics k、command_id 准备整组三机的几何和原保护；通过后按命名轴组装目标，用已有 mounted Tensor view 分别 set_dof_position_targets、set_dof_velocity_targets，再 set_dof_actuation_forces（仅有界重力）。indices 是 articulation 行，关节列按映射填写，保存非目标列。三次 setter 共用 owner 和提交边界，分别记录返回与读回；部分成功按已有失败收尾，保留最后成功的 setter，不声明原子提交。正常 PLAY 不写 set_dof_positions 或重置速度。 |
| 下一拍及独立消费者 | 以同一物理时钟和上一拍 command_id 对齐目标 getter、外部重力命令、实际 q/dq、link_6 派生的真实 Scanner WORLD 位姿及形状反馈。review_cr12_formal_servo / _cr12_multi_robot_review 按模式独立重建参考、限位、双目标、单份外力预算、实际到位资格及业务事件。去掉该分支中的显式 PD 请求复算，保留独立来源、部分拍标记和原保护。 |
| 局部夹具与正式一致性 | 复用 run_cr12_waypoint_observation 的工况/STOPPED 初始化、_cr12_multi_robot_runtime._begin_arm 与现有正式工厂选型；局部和正式使用相同的目标提交及定位合同。正式扫描、测量、退役、奖励和相机继续由原接口消费。此次评估仅给出接入设计。 |

[实际起点与旧 A2](../../../../../../../../scripts/environments/_cr12_reselected_control.py) · [关节参考](../../../../../../../../scripts/environments/_cr12_standard_joint_servo.py) · [正式 owner](../../../../../../../../scripts/environments/_cr12_formal_servo.py) · [正式运行及几何入口](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [mounted 双目标](../../../../../../../../scripts/environments/_cr12_mounted_numpy_adapter.py) · [局部夹具](../../../../../../../../scripts/environments/run_cr12_waypoint_observation.py) · [独立消费者](../../../../../../../../scripts/environments/review_cr12_formal_servo.py)

**先补齐与驱动无关的形状对。** 在现有 _common_geometry、定位提交前的预测检查及独立复核中，统一使用实际加载的 link_6 法兰碰撞体、固定 Scanner 外壳碰撞体各自的 ID、局部变换和原静态工件三角网格。复用 _cr12_layout_b_workpiece 和 analyze_cr12_surface_domain.part_check；把两对形状加入实际样本、相邻实测间、名义和一步预测的已有检查，按既有细化规则处理未决结果。用历史 slow/fast 紧凑数据做定向 CPU 回归：低速成功段应继续通过，快速源 6932 应检出外壳相交并在下一次 setter 前阻断，源 6933 的真实接触仍单列。相交形状身份和时序须在局部、正式和独立消费者一致。维持原禁止接触阈值 0.1 N；源几何离散检查的结论限于采样和既有细化精度。[工件身份](../../../../../../../../scripts/environments/_cr12_layout_b_workpiece.py) · [形状检查](../../../../../../../../scripts/environments/analyze_cr12_surface_domain.py) · [历史几何对照](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r5_t1_contact_diagnosis/comparison.json)

**未来如另行授权，仅验证一次 r1/t1 完整定位。** 从源 6683 的合法接续入口，用 STOPPED 受控初始化恢复可恢复的真实 q/dq、基座、Carrier 和两台同伴占位，记录读回与历史入口差异；求解器缓存及接触历史的逐位等价性未知。用新鲜实际反馈构造起点，保持原 Station、主 IK 种子、固定 WORLD 目标和快速失败时的时间律。运行到原窗口完成或第一个有效保护失败。与历史慢速成功、快速失败前缀按物理拍和弧进度分别对齐，故障后缺项留空。[快速入口](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r5_t1_contact_diagnosis/fast_sources.json) · [低速入口](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r5_t1_contact_diagnosis/slow_sources.json) · [快速配对数据](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r5_t1_contact_diagnosis/fast.npz) · [低速配对数据](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r5_t1_contact_diagnosis/slow.npz)

评价整段六轴 q/dq 误差、参考很小轴的非期望位移、Scanner 参考位置/姿态峰差、实际最小净空与原生接触，以及参考末拍误差、端点回摆、定位结果。分别报告参考结束至首个完整窗口、真实运动开始至该窗口完成的总仿真时间。提前失败时给出首错、最后完整配对和观测截止。沿用 **位置 ≤2 mm、姿态 ≤0.25°、最大实际轴速 ≤0.01 rad/s、连续至少 121 个合格样本且实际跨度约 1 s（原 ≥1 s 条件）**。这些比较指标用于判断换驱动是否有价值；本轮没有修改生产准入、正式保护、原始资产或控制器。草案状态为 **PROPOSED / NOT_DEPLOYED / NOT_NATIVE_VALIDATED**，R4 继续作为已验收执行基线。

