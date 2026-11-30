# CR12 运动执行系统维护手册与 S4 最终收口

2026-11-30 · IsaacLab_HARL · 当前长期技术参考入口 · S3 基准 `main@7620f5f3740ea86403d85f2a2ec5964d23cbbd02`

**当前决定。** 用户与 GPT 已接受 S4-C-R3（GPT REVIEW PASS / NATIVE VERIFIED），S4-C 为 COMPLETE / CLOSED。S4 技术开发结束。后续研究以已验收的 **0.20 m/s² 线加速度、0.35 rad/s 偏航速度**启动，保留现有带载物理结构、Force Drive、路线及记录实现。一次三机四任务的完整恢复回合经 5 次绑定完成 4 次扫描交付，耗时 46.1 业务秒、55.05 墙钟分钟。该证据覆盖 Isaac Sim 内的执行；实体系统、十机并发及 M3/N50 有效策略学习仍待验证。工程交付分类见[提交范围](#git)。

|查阅目的|直接入口|
|---|---|
|第一次接手，了解谁能移动机器人、谁能宣布任务完成|[运行链与模块](#map) · [扫描及生命周期](#facts)|
|查质量、关节映射、重力、Force 参数，调整关节控制|[资产、物理和机械臂](#plant)|
|调线速、加速度或 yaw，判断能否扩至十机、更大工件|[Carrier 工作档及配置示例](#motion)|
|复现实验、定位冻结配置，选择 Full 或 Lightweight|[记录与几何](#record) · [运行和离线审阅](#run)|
|出现异常，定位最后有效边界，判断停止、记录或释放|[故障查找表](#faults)|
|比较吞吐、交接下一阶段，准备手动提交|[性能与研究边界](#perf) · [Git 盘点](#git) · [设计与证据索引](#evidence)|

常用文件是[监督与子进程入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py)、[正式 M3/N4 恢复场景选择](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json)、[共享 Carrier 配置](../../../../../../../../scripts/environments/configs/cr12_carrier_direct_v1.json)、[六轴正式 Force 配置](../../../../../../../../scripts/environments/configs/cr12_native_force_arm_gravity_disabled_v1.json)、[本机 R3 的实际冻结输入](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/pilot.json)。配置文件表明可选设置，实际某次运行以其 pilot、子端 preflight 和实际读回为准。文中单写的 `assets/rokeaCR12/` 相对任务模块 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，命令行中的 `scripts/` 和 `logs/` 相对仓库根。下文“实测”指已归档的 Native 运行，“CPU 验证”指历史定向复算或接口测试。本次只核对源码、配置、文件身份和已有结果。

<a id="map"></a>

## 从分配提案到下一次决策

```mermaid
flowchart TD
    O["OPEN 发布 · 状态、合法 mask、DVM"] --> R["外部提案或策略采样 → Resolver / Claim"]
    R --> B["当前机器人、任务、token 与固定 WORLD 目标"]
    B --> T["实测起点与邻机 → 路线 → Carrier 目标包"]
    T --> P["PhysX Fixed Joint 带动动态 AGV 与机械臂"]
    P --> F["下一已完成 Physics 边界的位姿、twist、q/dq、接触"]
    F --> A["到站 → ARM 定位、稳定保持"]
    A --> S["Camera ON → fresh RGB-D / WORLD 点云 → 内存 custody → OFF"]
    S --> C["验证 OFF 与持续保持 → 精确收据、Complete 与退役"]
    A --> X["受控期限失败 → 旧绑定保持、pre-ON 无数据取消并确认 OFF"]
    X --> D["Release 事实及有依据的 failed-pair"]
    C --> L["D12 结算、奖励与 terminal 或下一 OPEN"]
    D --> L
    L --> O
```

|职责与实际接口|输入和输出|维护时要对齐的身份|
|---|---|---|
|运行选择与冻结 · `natural_record`、`contract_from_record`、`supervise` / `child`|surface JSON、运动档、H 和资源预算进入 pilot；子端核对输入并重建同一执行合同|run、episode、scenario、资产与所选 drive/profile。[工厂](../../../../../../../../scripts/environments/_cr12_surface_contract.py)|
|分配与结算 · `MultiRobotLifecycleBridge.begin_block/finish_block`、Resolver、Authority|同一源的 OPEN 发布包含 owner、任务态、资格及合法行；raw proposal 解码、解决竞争后，只有生效的 Claim 才创建绑定。已有任务和 idle 各执行对应命令|robot、task、claim token、store version、capture ID。业务时钟每 12 个实际完成的 Physics 间隔结算一次。[Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [Authority](../../../assignment_lifecycle_transaction_runtime.py)|
|每机执行 · `Cr12ExecutionAdapter`、`MultiRobotRuntime._begin_route/_dispatch`|从绑定及已验证 source 取本机 Station、当前关节状态和固定目标，生成实际 Carrier 包与六轴双目标；下一边界消费真实响应|slot、phase、当拍 source、此前已提交的 command ID、setter 返回及 getter。[Adapter](../../../assignment_cr12_execution_adapter.py) · [Runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)|
|共同物理边界 · `validate_slot_source`、`validate_team_candidates`|三机共享场景及时钟；检查自身反馈、同伴、工件和候选几何，再接受该拍、派发下一拍|实际源、前源及本机 target 必须按 Physics 序号配对。不同机器人不能借用对方回执。[源检查](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [团队几何](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py)|
|测量与交付 · `SingleViewRequest`、`MultiRobotCameraTeam`|成功的定位事实才开启属于该机的产品，保留有效帧直到 OFF、结算及精确退役|区分 Physics、render frame、产品路径、请求代与领取 token。[Camera](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py)|
|学习接口 · `capture_learning_bundle`、bounded host、`TrainingJournal`|原 Collector 消费行为版本、合法决策、有效动作与同一 D12 的奖励/终止；成功提交后可记录 slot。external 场景可生成奖励账本，Actor 行只来自真实合格策略采样|rollout/slot、transition key、behavior digest、DVM、Critic 槽及返回的事务收据。[host](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py) · [学习记录](../../../../../../../../scripts/environments/_cr12_training_journal.py)|

判断任务是否完成时，先取 Authority 收据及任务增量，向前关联 OFF 与扫描 custody，再关联定位、Transport 和源。查看控制失跟则反向从第一处异常 Physics 源追前一笔提交。“规划有路”“setter 返回”“机器人到站”“取得有效帧”“任务已 Complete”各自对应不同证据。



<a id="plant"></a>

## 资产、场景与物理参数

**从实际场景反查模型。** R3 的 `pilot.json.asset_sha256` 冻结原 `rokea_cr12_7DOF.urdf`、模型 OBJ、派生 URDF、USD 主层及 base / physics / sensor 三个配置层等 32 项资产。实际引用链落到 `assets/rokeaCR12/derived/fixed_lift0_v1/usd/cr12_fixed_lift0.usd`。四个 USD 是本机维护的外部文件。原 STEP、URDF 和网格保留 CAD 与关节来源，派生器按 0.001 将网格转为米，将原升降 `joint_0` 固定在 lift=0，在导入前合并固定组件。AGV、elevate、base_link 构成一个动态刚体，base_link 相对 AGV 原点为 (0.105, 0, 1.062) m。tool 和 Scanner 固定在 link_6，保留查询坐标系。当前可驱动自由度是六个转动轴。[资产目录](../../../assets/rokeaCR12/) · [派生 URDF](../../../assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf) · [生成器](../../../../../../../../scripts/environments/prepare_cr12_fixed_asset.py) · [R3 冻结清单](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/pilot.json)

每台引用后，在 PLAY 前的匿名层停用原固定到 WORLD 的 joint，将 ArticulationRootAPI 和原求解属性移到 `/World/CR12_i/agv`。创建外部 `/World/CR12_iCarrier` 和 `/World/CR12_iCarrierMount`，两端局部挂载为单位变换；mount 排除在 articulation 之外，约束两端不互撞。Carrier 是运动学刚体，配置质量 1 kg、原点 COM、对角惯量 (0.01,0.01,0.01) kg·m²。AGV 保持动态，由固定约束跟随。R3 组合场景回读验证 3 个 articulation、24 个刚体、21 个 joint、35 个碰撞体（30 个原模型 mesh、3 个 Carrier shape、地面和工件各 1）。`result.json → carrier_configuration.evidence` 有每台 body/joint/frame/shape 实际路径、局部 AABB、挂载与拓扑。这个快照早于正式臂重力覆盖，重力应另查该覆盖和 Native getter。[拓扑作者](../../../../../../../../scripts/environments/_cr12_kinematic_carrier.py) · [R3 场景与收尾回执](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/episode_000/result.json)

下表是 R3 组合 USD 中七体的仿真参数，COM 表达在各自 link frame。最后一列为 USD 主惯量的存储次序，重建体轴全张量还需 `principalAxes`。Native 返回的体轴全张量与主轴对角表示需按接口分别解释。`_cr12_mounted_numpy_adapter.py` 在运行时按名称重排并核查 `get_masses/get_coms/get_inertias`。读回精度和全张量见历史审查。[参数 admission](../../../../../../../../scripts/environments/_cr12_mounted_numpy_adapter.py) · [物性形成依据和全张量](../20261123/CR12_AGV_PHYSICAL_PARAMETER_AUDIT_AND_CANDIDATE_REVISION_REPORT.md)

|刚体|质量 kg|局部 COM xyz，m|USD 主惯量，kg·m²|
|---|---:|---|---|
|agv（含固定件）|63.440750|0.009848, 0.000604, 0.610061|11.124029, 12.797809, 8.160423|
|link_1|3.440749|−0.000008, 0.003624, 0.283859|0.040731, 0.040002, 0.022846|
|link_2|5.024381|−0.000023, 0.191745, 0.369056|0.379516, 0.379774, 0.028452|
|link_3|2.439585|−0.000072, 0.021512, 0.064993|0.021838, 0.020866, 0.010365|
|link_4|2.439585|0.000038, −0.009181, −0.141904|0.035521, 0.034323, 0.006663|
|link_5|2.422758|−0.000008, 0.011288, −0.024585|0.011912, 0.011025, 0.005939|
|link_6（含 Scanner）|3.652559|0.060713, 0.060718, 0.118533|0.100607, 0.106744, 0.044211|

源 AGV 与升降件质量分别为 50/10 kg，合并前 Scanner 为 2.422758 kg。派生器用 visual AABB 的均匀盒质心/惯量、刚体坐标变换和平行轴合并，解决部分源惯量违反三角不等式的问题。七体合计约 82.860365 kg。5 kg Scanner 和厂商 ROS 连杆参数只在历史敏感性审查中作为候选。厂商 CR12 的六轴、12 kg 级额定负载有型号资料，现场子型及附件、真实 AGV 质量/惯量、六轴连续扭矩/热降额、扫描仪实重和手眼标定仍缺硬件实测。维护更换载荷时，应回到原件质量、局部坐标、COM、完整惯量和固定件合并链；只改合并体质量会破坏质量属性的一致性。[来源层级与硬件规格口径](../20261123/CR12_AGV_PHYSICAL_PARAMETER_AUDIT_AND_CANDIDATE_REVISION_REPORT.md)

|场景项|正式设置及维护入口|
|---|---|
|坐标与时钟|米制，Z up，`/World/physicsScene`，120 Hz 异步更新，业务秒取 intervals/120。相邻 Native source 的实际 dt=0.008333333767950535 s。|
|物理与读回|GPU Dynamics、GPU broadphase、TGS、每迭代外力开启；每 articulation 的 solver position/velocity iterations 8/2，自碰撞开启，stabilizationThreshold≈1e−5。Fabric 关闭、suppressReadback=false，通过现有 NumPy Tensor frontend 的 host view 读回（backend_ordinal=−1）。该 ordinal 描述 Tensor view，物理求解仍在 GPU。|
|重力与休眠|全局重力 WORLD (0,0,−9.81000042) m/s²。正式配置对每个转动关节 body1 即 link_1…6 设 disableGravity，含合并 Scanner；AGV 与 Carrier 保留重力标志 0。agv 于会话层覆盖 articulation sleepThreshold=0。早先停车窗出现过 root/body 速度分歧并有 sleep 报告；单项覆盖后原复验窗首读一致，历史首错的唯一物理成因仍未知。|
|环境|仓库规定的 Isaac Sim 4.5 / Windows 解释器 `C:/isaacenvs/isaac45_harl/python.exe`，headless 仍启用实际相机与 GPU 渲染。资源和后端问题优先比对 pilot、native、scene admission 与初始化 view 身份。|

[Native 工厂及重力选择](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [按关节 body1 映射和后端读回](../../../../../../../../scripts/environments/_cr12_arm_link_gravity.py) · [休眠覆盖的历史证据](../../202610/20261024/CR12_SLEEP_OFF_INTERVENTION_IMPLEMENTATION_AND_RUNTIME_REPORT.md)

**碰撞映射与标定。** 每机七体映射十个原 mesh：底盘、升降、臂基座三件跟随 agv，臂节各自跟随，Scanner 壳跟随 link_6。运行期用同一几何映射检查实际与候选构型。运输阶段 `integrated_demo` 外包络在 AGV 系为 x∈[−0.527,1.05]、y≈[−0.430,0.430]、z∈[−0.053,3.30] m，移动件预留 20 mm，固定件 0。规划 peer disk 则由底盘半径、同拍实际各壳角点及 Scanner 中心投影扩展。观测坐标使用 `T_WS=T_W,link6·T_ES`，T_ES 平移为零、绕 Z 转 +135°。中央相机名义安装 T_SC 在 Scanner 系中平移 (0,−0.29635580444,0.2455) m、绕 Z 转 −90°；相机和定位成功所用 Scanner frame 各自可追溯。真实采帧仍使用 drawable 的实测视图和投影。替换模型时重新核对参考点、光轴/光心、命名轴、J/FK、碰撞几何、动力学与包络；同构复制可复用映射和控制合同。[包络定义](../../../../../../../../scripts/environments/_cr12_transport_envelope_contract.py) · [各相位几何检查](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py) · [相机安装](../../../../../../../../scripts/environments/_cr12_central_camera_check.py) · [Scanner 变换](../../../../../../../../scripts/environments/_cr12_pose_control.py)

## 六轴 Force Drive、任务定位与维护

正式输入 `s3b_arm_deadline_v1.json` 逐机选同一 `cr12_native_force_arm_gravity_disabled_v1`。工厂的 `formal_force` 分支在 STOPPED session layer 写 angular Force Drive；初始化读回六轴 drive 类型 1、Kp、Kd、maxForce、maxVelocity。18 轴正式验证见 S2-R6-H-R2。Force JSON 历史 `labels` 尚有诊断候选字样，判定实际执行身份应读 `SurfaceContract` 的选择、pilot.standard_servo 与该运行的参数回执；`work_motion.servo_base` 所指的 R5-B 软件 PD 是运动配置沿革，当前实际增益取 Force JSON。[正式输入](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json) · [Force 参数](../../../../../../../../scripts/environments/configs/cr12_native_force_arm_gravity_disabled_v1.json) · [单机源至三机完整验收](../20261129/M3_N4_S2_B_R6_H_R2_NATIVE_FORCE_DRIVE_FULL_REVALIDATION_ACCEPTANCE_REPORT.md)

|Native DOF 名|子体 / 局部轴|资产机械限位约 ±rad|Kp，Nm/rad|Kd，Nm·s/rad|maxForce，Nm|
|---|---|---:|---:|---:|---:|
|joint_1|link_1 / +Z|3.0543|200|20|100|
|joint_2|link_2 / +Y|2.9671|4000|550|300|
|joint_3|link_3 / +Y|3.0543|2000|166|120|
|joint_4|link_4 / +Z|3.0543|300|12|60|
|joint_5|link_5 / +Y|3.0543|1000|37|30|
|joint_6|link_6 / +Z|3.0543|150|7|30|

表中轴序由 `view.shared_metatype.dof_names` 映射到真实索引。所有 gain 输入为 SI，`author_drives` 写 USD 的每度刚度/阻尼时仅乘一次 π/180；Native getter 复核 SI。maxForce 是隐式驱动上限，外部 actuation effort 保持六个零，实际隐式扭矩、饱和与能耗为 UNKNOWN。历史 R6-E 在相同参考和臂节重力设置下比较整套 Drive＋增益，R6-F 再验证完整定位；区分整套响应验证与单一因果归因。该重力设置是模拟工程选择，换载荷或恢复臂节重力会改变挂载和定位响应。[驱动作者与团队 owner](../../../../../../../../scripts/environments/_cr12_formal_servo.py) · [同参考比较](../20261128/M3_N4_S2_B_R6_E_NATIVE_IMPLICIT_FORCE_DRIVE_ARM_GRAVITY_DISABLED_RESPONSE_COMPARISON_REPORT.md)

|量|当前值|消费者与改动影响|
|---|---|---|
|参考速度/加速度|100°/s = 1.745329252 rad/s；0.7 rad/s²|底层 work 的 `joint_reference_rad_s/joint_acceleration_rad_s2` 给 ActualStartReference 定时，Force 文件的 `reference_limit_deg_s/reference_acceleration_rad_s2` 标识配套设置。速度和加速度共同决定段时长。|
|PhysX 关节速度上限 / 实际速度守卫|1.92 / 2.00 rad/s|work 的 `native_joint_rad_s/actual_joint_guard_rad_s` 分别供 USD maxJointVelocity、控制器与监视器；同步检查 Force 配置中的 `max_velocity_rad_s/actual_speed_guard_rad_s` 与 getter，实际超守卫走 PHYSICS_GUARD。实际 q 超机械边界再加 0.001 rad allowance 同样拒绝。|
|IK 工作域与桥接时间|在机械界限内收约 0.02 rad；120 拍桥接；桥后最多 1080 拍|模型在当前 AGV 实位和 q0 上按 pair 种子解固定 WORLD 目标。桥后额度来自 `positioning_after_bridge_intervals`。每段实际 deadline=arc_steps+120+1080，R3 受控 r1/t2 为 1696 拍。|
|定位稳定|末段 WORLD 位置≤2 mm，角差≤0.25°，max abs(dq)≤0.01 rad/s|连续≥121 个源且跨度≥1.0−10⁻⁶ s；不满足时窗口重新计数。point-to-point 模式保留 DIVERGENCE/NO_PROGRESS 为诊断；期限、数据有效性、物理保护及最终实测门仍独立。|

[work 字段](../../../../../../../../scripts/environments/configs/cr12_m3n4_speed_r5b_v1.json) · [实际起点参考与约束](../../../../../../../../scripts/environments/_cr12_reselected_control.py) · [point-to-point 监视器](../../../../../../../../scripts/environments/_cr12_demo_reference.py) · [稳定窗口与 q/dq 守卫](../../../../../../../../scripts/environments/_cr12_pose_control.py)

**一段运动如何消耗反馈。** 到站后，`ActualStartReference` 以同拍实测 AGV、q 和 pair 种子做有界 least_squares IK，按 float32 端点 FK 检查 Scanner WORLD 目标。以最大轴行程联合速度和加速度定时，生成 quintic 的 q_ref 与解析 dq_ref，弧末进入端点保持。全程读实际 link_6 变换算 Scanner WORLD，以实际轴位置/速度与 FK、PhysX 浮动基 Jacobian 和 link twist 核对物理反馈；Jacobian 的臂列索引是 6 个基座自由度后按命名轴取得。正式 Force 路径通过 `NativePositionServo.commit` 在同一 owner、同一 Physics 边界先发 position_targets 再发 velocity_targets，并分别立即 readback，下一拍由 `FormalServoTeam.feedback` 关联 prior step、command ID、owner 和两个目标 getter；实际 q/dq 单独来自 `get_dof_positions/get_dof_velocities`。部分提交或跨拍写入会封闭 writer，须保留首错。[目标生成](../../../../../../../../scripts/environments/_cr12_standard_joint_servo.py) · [唯一双目标提交者](../../../../../../../../scripts/environments/_cr12_native_position_servo.py) · [实际 Tensor 取数](../../../../../../../../scripts/environments/_cr12_mounted_numpy_adapter.py)

首运时维持实际初始关节姿态。新绑定的接续运输先核查包络，需要离站时在原站以冻结 waypoint 的 FK 构建新的关节段，保留新任务 WORLD 目标和待用相机；达到实测稳态后回到运输保持。运输阶段 `transport_q_hold` 搭配六轴零速度目标，继续逐拍读 q/dq。到站后进入任务 ARM_POSITIONING。受控 r1/t2 在该段发送入口 q0 和零速，保留原名义端点作为监视目标，真实未达稳至 deadline 后进入取消保持。其他工程/几何首错走本次运行停止分支。[会话 prepare/start_departure](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py)

**修改机械臂时从哪个输入开始。** 要改变行程节拍，在独立工作副本研究 work 的关节参考速度、加速度，并比较各轴 Δq、arc_steps、总期限、同拍已提交 q_ref/dq_ref 与实际 q/dq。Carrier JSON 的 schema 只接受 Carrier 字段，六轴参数沿底层 work 和 Force 文件进入工厂。当前正式 CLI 没有通用的 arm 参数文件覆盖开关。调整某轴 Kp/Kd、maxForce、重力、速度保护或达稳容差属于控制/成功合同修订，需单独审阅相应配置选择、单位换算、getter、联合几何与 Scanner 稳态。出现跟踪偏差时，先核对轴/owner/时钟和目标读回、相位、重力范围、关节速度及实际挂载，再决定是否确有增益或驱动力限制问题。历史运动路径上的 `NO_PROGRESS` 和目标等待从诊断转为故障的条件均由当前 monitor 决定；学习或扫描消费者不应凭模型 FK 单独完成任务。

<a id="motion"></a>

## Carrier 运输、准入和反馈

**从绑定到下一拍。** 执行层收到机器人、任务、claim token 和该 pair 的 Station。首运读取实际 Carrier 位姿 B₀、实际 AGV 位姿 A₀，冻结两原点的相对变换 M₀ = B₀⁻¹ A₀。规划中的 A 是底盘站位，提交给 Carrier 的 B = A M₀⁻¹。邻机盘以同拍实测 AGV 为中心，半径覆盖实际碰撞体角点及 Scanner。直线不通时，在膨胀工件和邻机占位的角点图上按边长求 Dijkstra 路径，保留起点/终点阻塞和无路的结论。规划只决定路线，运输中的共同实际与候选几何、禁触和收臂包络继续检查。[选路与邻机盘](../../../../../../../../scripts/environments/_cr12_point_to_point.py) · [编译、起步与响应](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py)

每边对平移距离 d 和最短转角 |Δψ| 同时使用零速起止的 quintic（10u³−15u⁴+6u⁵）。时长取四项最大值：1.875d/v、√(5.773503d/a)、1.875|Δψ|/ω、√(5.773503|Δψ|/α)。每边以实际 h 向上取整，内角处停下再起步，整路共 3 + Σ边运动拍 个包。第一个包覆盖为实际 B₀，末端再重复两包。冻结字节、SHA-256、符号连续的 float32 WORLD XYZ+XYZW 四元数及 M₀ 一起识别此次输入。每拍向 Carrier 的 RigidBodyView 提交下一步 kinematic target，下一拍读回三点实际位置和 WORLD twist。PhysX 通过外置 FixedJoint 带动有质量的动态 AGV 和机械臂。COM 速度换算到 link 原点须用 v_link = v_COM − ω × (p_COM − p_link)，三项都用 WORLD 表达。Carrier、AGV 和 articulation root 各有实际 getter；差分位姿用于同点 FD 核对。[时间律](../../../../../../../../scripts/environments/_cr12_bounded_motion.py) · [物理提交](../../../../../../../../scripts/environments/_cr12_mounted_numpy_adapter.py) · [实测速度参考点](../../../../../../../../scripts/environments/_cr12_mobile_native.py)

首运以相邻有效 source/receipt 作 fresh 准入，到站后观察停发 120 拍再交给定位。接续在上一绑定交付、必要的离站/收臂后读取真实运输包络和当前同伴占位；通过后才在新绑定下开始运输，到站可同拍开始 ARM。本次两个接续的离站分别占 748 和 690 拍。旧 WORLD 固定拓扑曾连续 26 拍写 root pose，位置改变而实际 root/AGV twist 为零。Carrier 使下一步目标、受载响应和原始反馈可以配对，已完成三机扫描及跨机接手。平面虚拟关节会更换拓扑、驱动与 Jacobian，浮动根重复写速度会改变求解器对接触的响应方式。已验收路径支持本轮需求，以上替代方案止于架构调查。[直接写根的 Native 首错](../../202610/20261012/CR12_TRANSPORT_ENVELOPE_NATIVE_MOTION_AND_PARK_REPORT.md) · [架构选择](LIFECYCLE_MRTA_S4_C_R1_CARRIER_ARCHITECTURE_AND_REFACTORING_FEASIBILITY_ASSESSMENT_REPORT.md)

### 工作档字段及依赖

|配置或运行量|正式值|消费位置及修改影响|
|---|---|---|
| `carrier_reference_m_s`、`carrier_acceleration_m_s2` |3 m/s、0.20 m/s²|路线时长与场景容量推导。短边主要受加速度项制约，单独提高线速可能不改包数。|
| `yaw_reference_rad_s`、`yaw_acceleration_rad_s2` |0.35 rad/s、0.30 rad/s²|逐边与平移共同限时。参考角速、包角速、实际角速保护分别取值。|
| `input_linear_speed_m_s`、`input_linear_acceleration_m_s2` |3 m/s、0.22 m/s²|`compile_trajectory` 检查 Carrier/AGV 名义与解码序列的速度、线加速度；D 取四个线加速度峰的最大值。|
| `input_yaw_speed_rad_s`、`input_angular_acceleration_rad_s2` |0.35 rad/s、0.30 rad/s²|检查两原点角速度及「解码角加速度 ≤ Wq ≤ 预算」。保留四元数表示误差和 SO(3) Log 的 0.1 rad 局部域。|
| `actual_yaw_guard_rad_s`、继承的 `carrier_actual_guard_m_s` |0.35 rad/s、3 m/s|writer 和相邻源 `pair_metrics` 保留速度分辨率 allowance 5×10⁻⁶。新档每拍增量按 guard × h + 2 × 原位姿分辨率计算；线守卫来自 R5-B 基档。|
|真实首包边界|线 0.10 m/s²；角 0.30 rad/s²|fresh 时分别对 Carrier、AGV 算首包速度相对当前实际速度之差/h，加约 0.0012 allowance；角向沿用 Wq + 实际角速/h + allowance。接续取实际离站及包络依据。|
|FD、实际模型比较|0.0017 m/s、0.0025 rad/s；0.1012 m/s²、0.3012 rad/s²|FD 比同 WORLD 原点的相邻位姿与当前 getter。R3 revision 下 Carrier FD 有硬门，AGV/root FD 有独立诊断。实际 root Δtwist/h 在 fresh/default 超模型预算时 STOP，合格 scope 下记录事件。|
|派生量、位置保护|h=0.008333333767950535 s；各包 WORLD 坐标绝对值 <8 m|每边拍数、整路容量、D/Wq、两原点峰值和包 SHA 随实际起点/档位计算。Station/原挂载位置与角容差 0.0005 m / 0.001 rad，另查 M₀ 传播预算及停后漂移。|

[正式 Carrier JSON](../../../../../../../../scripts/environments/configs/cr12_carrier_direct_v1.json) · [继承字段和机械臂基档](../../../../../../../../scripts/environments/configs/cr12_m3n4_speed_r5b_v1.json) · [解析与共享查找](../../../../../../../../scripts/environments/_cr12_speed_integration.py) · [writer](../../../../../../../../scripts/environments/_cr12_identifiable_translation_runtime.py) · [同点相邻源守卫](../../../../../../../../scripts/environments/_cr12_identifiable_translation_contract.py)

**G、U、L、D 的使用场合。** 旧档 G 取名义峰加全域量化/杆臂上界；D 对本路已冻结的两原点名义与逐包解码结果直接取最大，仍检查解码峰 ≤ G。U 用严格开区间全域的半 ULP 收窄位置误差，L 使用局部三包 ULP 和杆臂误差；两者可用于离线解释边界。R3 五路实际 D 最大 0.208121 m/s²，输入余量最小 0.011879。实测带载 root 峰值 0.266408 m/s²，说明输入上限与受载物理响应需分别观察。[Q1 数值依据](LIFECYCLE_MRTA_S4_C_Q1_CARRIER_QUANTIZATION_AND_MOTION_ADMISSION_ASSESSMENT_REPORT.md) · [R2 正式接线](LIFECYCLE_MRTA_S4_C_R2_CARRIER_MOTION_CONTRACT_REFACTORING_AND_CPU_VERIFICATION_REPORT.md) · [R3 Native 实测](LIFECYCLE_MRTA_S4_C_R3_CARRIER_MOTION_PROFILE_NATIVE_VERIFICATION_REPORT.md)

### 如何换档、判断上限及扩展规模

`freeze_carrier` 要求 schema 恰为 `cr12_carrier_direct_v1`，且恰有表中九个显式数值字段，每项必须为有限正数，布尔值会被拒。解析层没有为九个字段统一设置数值上限。父入口排序并冻结内容，`motion_config` 合并 R5-B 基档，子工厂依据冻结的场景与执行身份重建。已有 representative preflight 自带选择，CLI 拒绝额外叠加 Carrier 配置。修改原始文件只影响未来新运行。[父入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [surface 冻结](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [场景重建与容量](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py)

**3 m/s 的三个落点。** 参考速度在编译和容量计算处取 `min(carrier_reference_m_s, planning_policy.planning_v_max)`。Layout B 的 `LayoutBWorkPolicy` 明确使用 3.0 尺度及量化/FD 余量，实际规划上限约 **2.98347 m/s**。包检查另取 `input_linear_speed_m_s=3`。实际保护取 R5-B 的 `carrier_actual_guard_m_s=3` 并按采样间隔检查位移增量；该键不属于可写进 direct JSON 的九个字段。将参考值填为 4 不会越过规划钳制，更改包上限也不会同步改动实际守卫。研究超过 3 m/s 将涉及重审版本化规划余量、源与 writer、包准入、独立审阅及路线资源。R3 同场景最高实测 Carrier 0.693464 m/s；仿真系统的物理极限和实体 AGV 安全极速均为 UNKNOWN。[版本化规划余量](../../../../../../../../scripts/environments/_cr12_planning_speed_margin_policy.py) · [独立数值消费者](../../../../../../../../scripts/environments/_cr12_multi_robot_numeric_review.py)

**未来参数候选示例。** 从仓库根目录建立一份独立临时副本；下例为 R2 已用 CPU 验明配置通路的 0.15 变体。R2 首路包数由 1272 变为 1469。提高或降低参考线速、线加速度、yaw 速度或角加速度，编辑各自的 reference/acceleration 字段，再看实际哪些边被该下界限时。D/Wq 可由生产编译器重算，输入预算、真实起步、实际守卫及采样一致性各自有依据。比如 0.40 m/s² 超出本次实证范围，现有 0.22 预算不能为它自动放行；需用所讨论路线的名义/解码需求和误差重新论证输入能力，并另行见证带载起步、挂载、停车、FD、几何及实际交付。当前正式档继续取冻结的 0.20。

```powershell
$carrierCopy = Join-Path ([IO.Path]::GetTempPath()) ('cr12_variant_' + [guid]::NewGuid() + '.json')
$carrierVariant = Get-Content -Raw scripts/environments/configs/cr12_carrier_direct_v1.json | ConvertFrom-Json
$carrierVariant.carrier_acceleration_m_s2 = 0.15
[IO.File]::WriteAllText($carrierCopy, ($carrierVariant | ConvertTo-Json), [Text.UTF8Encoding]::new($false))
```

未来经授权的运行使用正式命令的 `--carrier-motion-profile $carrierCopy`，并指定新的 attempt。回退时，在新的 M3/N4 surface 命令中省略整个 `--carrier-motion-profile` 选项，即按旧 R5-B/G 的 0.04 m/s²、0.15 rad/s 执行。要查现有证据，可直接读 R2 的 routes.json 中旧/新 SHA、双原点峰、首运预算和接续结果，再从 R3 的 motion_review.json 按 robot/task/binding、起止 Physics 和 target_sha256 对应现场包。R2 用历史路线，R3 用本回合真实起点和 peer disks。[CPU 包及准入结果](../../../../../../../../logs/scan_assignment/20261130_s4_c_r2/routes.json) · [R3 现场路线、反馈及逐阶段指标](../../../../../../../../logs/scan_assignment/s4_c_r3_native/motion_review.json)

**增加同构实例。** `work_for` 为每台机器人从同一份 `shared_work_items` 取工作值。每个 `Slot(robot)` 单独持有 source/previous、binding、arm session、writer、route_baseline、admitted packets、提交/返回游标与 Camera 状态。场景按各自初始位姿、合法 Pair/Station、WORLD 任务和当前同伴占位独立编译。配置无需逐台抄九个参数。R2 CPU 核对了 r0–r9 查找和十个独立 slot，策略张量容量 M10/N300；正式并发运动仅有 M3/N4 证据。实际扩到十机还需场景资产实例/命名、初始布局、Pair/Station 与碰撞映射、控制与 Camera 所有权、源行/请求预算等配套。当前 `cross_geometry` 和团队场景验证明确接受 2 或 3 台；正式 Layout B 多处执行资源仍按 3 个 slot 推导。[共享配置测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_carrier_direct_profile.py) · [独立执行状态](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [团队规模与几何](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py)

更大工件会改变 WORLD 原点选择、包坐标格距、可用绕行空间和邻机半径。在当前 Layout B 中，规划还校验 h、8 m 坐标域和 `‖M₀.translation‖≤0.00051 m`。改域或换安装位置需重新核对 float32 误差与预算、路线容量、Station 可达性、几何映射和停车响应。不同机器人的载荷、惯量、关节名/轴序、驱动、Scanner 外参或观测来源变化时，需对变更部分重新建立实际反馈和 WORLD 目标对应关系。[规划输入域](../../../../../../../../scripts/environments/_cr12_planning_speed_margin_policy.py) · [正式场景](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/scene.json)

<a id="facts"></a>

## 扫描交付与失败交还

底盘 Station 给定 AGV 的目标位姿，ARM 定位给定 Scanner 的固定 WORLD 位姿。换机器人接手时，底盘站位和 IK 解可以变化，任务目标身份与 WORLD 矩阵须保持一致。正式 surface 选 `trackscan_sharp49_ideal_v1`、`owned_drawable_rgbd_v1`、`rgbd_pointcloud_v1`、`accepted_window_v1` 和 `owned_drawable_physical_hold_v1`。三机各持有独立的 Camera 产品、请求 FSM、代号与最近一次控制回执。[surface 选择](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json)

1. 进入 ARM 时启动本请求的定位时钟，以实测 link_6、标定和实际 q/dq 验证 Scanner 误差；连续 121 个合格样本跨越 120 个间隔。到稳后继续检查原位置 2 mm、姿态 0.25°、六轴最大绝对速度 0.01 rad/s 的保持窗。Camera 在真实稳定交接后由主线程开启。[请求状态机及保持判据](../../../../../../../../scripts/environments/_cr12_single_view_capture.py)
2. 取本机 product 的实际 drawable。核对 rendering_frame 与 source_frame、ON 基线、source_time、generation、capture_id、640×480 同帧 RGBA 与深度。成员证据包含采集时的实际姿态及帧姿态守卫。使用像素中心、drawable 投影及 view 矩阵，把 0.1–0.5 m 内的有限深度反投影到 WORLD，保留有效点、元数据及其哈希。收包 Physics、render 帧号、交付 Physics 可以不同。[帧接收](../../../../../../../../scripts/environments/_cr12_camera_capture.py) · [点云独立消费](../../../../../../../../scripts/environments/_cr12_surface_delivery_review.py)
3. `accept_snapshot` 检查本机实际持有的对象及绑定，再在内存保管数据。正常 OFF 使用 accepted window；验证 OFF、当前代数据和末笔实际控制反馈，随后在完整 D12 交付。匹配同一收据后 Camera 与 Adapter 各退役一次。每个任务只在 Authority 的 Complete 增量中计一次。[设备侧交接](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) · [结算](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py)
4. 代表性恢复用 `arm_deadline_v1` 将 r1/t2 的任务 ARM 参考保持为实际入段 q 和零速度。原 monitor 依据真实反馈到期；安全保持仍归原绑定。显式 `never_on_no_data_v1` 路径核对本代从未 ON、product 确已 OFF、无待发布数据、设备健康、publication fence 和无在途回调，再将取消事实交回。其 quiet 诊断与成功扫描的正常 OFF 窗各有适用相位。几何冲突、状态损坏、清理失败均保留自身错误语义。[S3 完整恢复验收](LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md)
5. R3 的首运于 Physics 2 开始；r1/t2 在 1126 开始定位，2822 达到 1696 拍期限；command 2822 关联前源 2821。至 2834 的 12 拍仍持有绑定，r0 同期继续离站。块 236 结算 Release 及唯一新 failed-pair。下一 OPEN（同一 Physics）发布未完成且 owner=−1 的 t2，r1/t2 被屏蔽、r2/t2 合法，r2 以新 token 2 领取，3524 开始接手续运，4532 到站，5234 完成扫描交付。其余成功交付在 1778、2210、5534，四帧各有 307200、307200、283323、262342 个有效点（按交付顺序）。保护性全局首错为空。普通 Release 后原 pair 的再次执行资格、自然失败何时足以证明该 pair 本 episode 终结，仍是后续研究问题。[R3 业务独审](../../../../../../../../logs/scan_assignment/s4_c_r3_native/business_review.json)

<a id="record"></a>

## 单环境几何、记录模式与独立读回

**计算成本。** 每拍读取实际 q、body pose、Carrier 和接触。actual 检查当前源；measured 用前源及已观察到的本拍 q/Carrier 检查实际跨拍运动；nominal 取将提交的名义关节/Carrier 目标；predicted 取一步预测关节姿态与 Carrier 候选。每种检查保留实际/中点/端点和不同机器人的混合组合，任一方可以处在不同进度。三机一次检查仍有 9 个本机变体、27 个跨机组合、每组合 121 对形状。S4-B 在单次调用内按实例及变体复用 mesh/Carrier 的 WORLD 包围盒，侧输入构造从 54 次降至 9 次。跨拍物体、姿态、包络及阶段会变；缓存寿命限于本次调用。这是离散几何检查，并行保留 Native 禁触反馈；连续扫掠最小距离另需证据。[几何生产与成功投影](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) · [跨机实现](../../../../../../../../scripts/environments/_cr12_runtime_support.py) · [数值复核](../../../../../../../../scripts/environments/_cr12_multi_robot_numeric_review.py)

|维护问题|Full|Lightweight|
|---|---|---|
|适用任务|首次定位物理/几何异常、逐形状复算、完整像素及 PLY 复核|日常评估、baseline、多 seed、消融及后续训练统计；恢复时钟、运动趋势、绑定错误可先查此档|
|成功与异常记录|原 Journal 逐行持久化。成功 measured 的 `compact_measured_v2` 引用 prior/current team source 的序号、step 与 sim_time；独立消费者重建实际 q/Carrier 的混合 FK、工件及阈值。缺字段或失败保留完整诊断，旧格式仍有读者|全频率三机轨迹、实测 root/AGV/Carrier、q/dq、阶段、绑定、DVM、raw/effective、权属、C/R/F、D12、奖励、紧凑实际偏离及扫描摘要。全量成功几何树、每拍完整候选和原始像素不长期留存|
|扫描与证据等级|原持久化合同保存 RGB、深度、标定元数据、WORLD PLY，可按真实 view/projection 重建并与点数及收据比对|真实 ON、采集、内容检查、点云计算、custody、OFF 均执行；可把扫描哈希和接收源联回轨迹与结算。事后逐像素/逐形状独审需用相应 Full 证据|
|边界与读者|按 `probe_trace.jsonl` 的真实 sequence/偏移、冻结 preflight 与消费者检查，保留首错与最后可信前缀|每个完整 D12 经压缩、同步、原子发布生成一个有编号及 SHA-256 的块；终态另有 seal。内存 sequence 只标识已观察事件。读者核对文件哈希、previous 链、块号、序号和 12 拍跨度|
|学习记录|两种模式均可选择实际行为来源|行为来源与记录模式独立。`committed_lightweight_slot` 在真实 Collector append 后记录，forced 行、主动 NO-CLAIM 和外部分配分别计数；有真实更新时记录 Actor/Critic steps、LR、ValueNorm、事务及 checkpoint 字段|

S4-B-V 的同规格 Full 首运前缀实测 122 个 actual 源、各 121 个 measured/nominal/predicted。121 个双时钟紧凑行均由独立读者重建。24 拍详细窗联合几何 425.79 → 237.74 ms/拍，回调 809.70 → 629.85 ms/拍，Full emit 204.61 → 207.75 ms/拍。减少编码字节与节省同步墙钟应分别观察。P1 是 H=120 的行政 TIME_LIMIT，保留绑定，不能按自然完成计算任务数。[P1 实测](LIFECYCLE_MRTA_S4_A_P1_SHORT_NATIVE_PERFORMANCE_PROFILING_REPORT.md) · [优化及两种模式验证](LIFECYCLE_MRTA_S4_B_V_NATIVE_COMPUTATION_AND_LIGHTWEIGHT_VERIFICATION_REPORT.md)

Lightweight 的 `experiment_status` 分列 last_complete_d12、observed_end_step、sealed、outcome、recording_error。无 seal 可读取最后连续完整块；坏哈希、断链、残留 partial 均保留具体错误。一个已结算块发表失败时不能重新提交 Authority。seal 中的首次工程失败与业务正常终止分别消费。训练汇总同样应区分“未发表记录”“有效数据为零”“未启动学习器”“业务已完成但进程关闭证据有限”。R3 的 episode 快照和几百个小块仍有归档成本，长期训练须观察每回合字节数与文件数、写入时间、审阅读回及 checkpoint 周期开销。[读写实现](../../../../../../../../scripts/environments/_cr12_lightweight_recording.py) · [训练记录](../../../../../../../../scripts/environments/_cr12_training_journal.py)


<a id="run"></a>

## 运行、换模式和复查已有证据

以下 PowerShell 从仓库根目录使用。**历史实跑**的完整 argv、固定 attempt 和结果在 [R3](LIFECYCLE_MRTA_S4_C_R3_CARRIER_MOTION_PROFILE_NATIVE_VERIFICATION_REPORT.md)、[B-V](LIFECYCLE_MRTA_S4_B_V_NATIVE_COMPUTATION_AND_LIGHTWEIGHT_VERIFICATION_REPORT.md) 中。本节复现模板使用独立的输出组。运行示例供未来另行需要时使用，本轮没有调用 Native 或创建 attempt。

```powershell
Set-Location 'E:/Project/IsaacLab_HARL'
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
$runner = 'scripts/environments/run_cr12_native_bounded_training.py'
$surface = 'scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json'
$carrierFile = 'scripts/environments/configs/cr12_carrier_direct_v1.json'
$runDir = Join-Path 'logs/scan_assignment' ('cr12_repro_' + [guid]::NewGuid())
$attemptDir = Join-Path $runDir 'attempt_01'
$commonArgs = @('--surface-input', $surface, '--surface-horizon', '14400',
    '--surface-request-wall-s', '14400', '--surface-owned-wall-s', '25200')
& $py -B -X utf8 $runner $attemptDir @commonArgs --carrier-motion-profile $carrierFile --recording-mode lightweight
```

同一场景若需 Full，另取独立组，将最后一行的 `--recording-mode lightweight` 改为 `--recording-mode full`，保留显式 Carrier 参数。若要复现 B-V 旧速档，使用另一新组并从最后一行移除 `--carrier-motion-profile $carrierFile`。若使用前文独立副本，则用 `$carrierCopy` 作参数值。三者是不同实验选择。已验证的是 B-V 旧档 Full 短前缀、旧档 Lightweight 完整场景及 R3 新档 Lightweight 完整场景；Full 对新档有生产接线和 CPU 消费者依据。H 计业务间隔，资源 wall 单位为秒；正式配置的 soft resource wall 与实际运行的设备关闭和业务期限须分别解读。

**只读定位。** 下列命令仅查看已有 R2/R3 结果或运行生产块读者，不创建 Native App。日期目录及文件名对应本机提交范围之外的证据。读取摘要通常足以回答“选了什么档、哪个机器人先失败、实机仿真跑了多快”。

```powershell
Set-Location 'E:/Project/IsaacLab_HARL'
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
$evidence = 'logs/scan_assignment/s4_c_r3_native'
$r3 = Join-Path $evidence 'lightweight/attempt_01'
$frozen = Get-Content -Encoding UTF8 -Raw (Join-Path $r3 'pilot.json') | ConvertFrom-Json
$frozen.scenario.carrier_profile
$frozen.work_motion.profiles.work
Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $r3 'pilot.json'), (Join-Path $r3 'episode_000/preflight.json')
$b = Get-Content -Encoding UTF8 -Raw (Join-Path $evidence 'business_review.json') | ConvertFrom-Json
$b | Select-Object status,errors,intervals,blocks,final,reward,legal_choice_rows
$m = Get-Content -Encoding UTF8 -Raw (Join-Path $evidence 'motion_review.json') | ConvertFrom-Json
$m.routes | Select-Object robot,task,begin,end,observed,targets,agv_distance
$m.robots | Select-Object robot,carrier,agv,root,model_events
$cpuRoutes = Get-Content -Encoding UTF8 -Raw 'logs/scan_assignment/20261130_s4_c_r2/routes.json' | ConvertFrom-Json
$cpuRoutes | Select-Object robot,task,legacy_count,count,@{n='D_mps2';e={$_.motion.carrier_input.linear_d_mps2}}
& $py -B -X utf8 -c "import sys;sys.path.insert(0,'scripts/environments');from _cr12_lightweight_recording import experiment_status;print(experiment_status(sys.argv[1]))" (Join-Path $r3 'episode_000/experiment')
```

**需要更深证据时。** 运动包身份/FD 查看 `motion_review.routes[].demand`、`phase_fd`、`root_peak_response`，关联 `business_review.failures` 与实际 source。上次 R3 完整离线复算使用 `& $py -B -X utf8 logs/scan_assignment/s4_c_r3_native/repro/review.py`。此脚本按固定相对布局导入 B-V 读者并**写入**本地两份派生 JSON；只查看证据时使用上面的命令。B-V Full 前缀的 `verify_full.py` 绑定历史输入，使用 `NativeAndNumericSink` / `FormalNumeric` 检查双时钟及几何，结果以独占创建写入。日常直接查看既有 [Full 前缀复核](../../../../../../../../logs/scan_assignment/s4_b_v/full_prefix/review.json)；专门分析新的 Full 流时沿 [正式读者](../../../../../../../../scripts/environments/_cr12_multi_robot_review.py) 的 `review_attempt_raw(path, identity=...)` 提供该流自己的冻结身份、prefix 与 wait policy。扫描原件用 `SurfaceDeliveryReview.check_capture` 对同 capture 的 PNG、depth.npy、metadata 和 PLY 重建。历史定点脚本各有预期目录及结果写入行为。[R3 独审实现](../../../../../../../../logs/scan_assignment/s4_c_r3_native/repro/review.py) · [Full 前缀消费示例](../../../../../../../../logs/scan_assignment/s4_b_v/repro/verify_full.py) · [原件复核](../../../../../../../../scripts/environments/_cr12_surface_delivery_review.py)

<a id="faults"></a>

## 故障查找表

先确定 run、episode、robot/task/token、phase 和最后可信 Physics。工程首错读 `episode_000/probe_result.json.first_failure`、`last_accepted`、`last_observed` 及 result 的 failures；局部业务失败读 execution_failure、D12 发布与收据；写盘问题读记录块前缀。同一拍优先找**前一笔真实提交**和本拍 getter，区分目标准备、setter 返回、反馈消费及 Authority 已经结算。在 Lightweight 中缺少逐形状中间量时，先用已有的源、相位和事件缩小问题；需要法证粒度才考虑将来用 Full。

|现象或比较值|先检查哪些现场数据，如何区分|处置及定位入口|
|---|---|---|
|机器人未移动，或显示提交后无反馈|先看合法 Claim 和当前绑定，是否已经离站准入，route begin、目标 SHA、提交/返回数和 pending；首包及末端重复包预期静止。核对共同 Physics 是否推进到下一拍|区分无有效任务、包未发、Setter 部分完成和源未接受。在失效边界保留末笔身份。[调度与反馈](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)|
|位置在变但 Native velocity 为零|核对写入 API、Carrier 与 root/AGV 路径、已完成的相邻 Physics、link/COM 参考点。历史直接改 root transform 能改变位置而无相应实际 twist；另查已验证的 sleep-off override 是否进入本次 Stage|用刚体 getter 确认反馈语义。位置差分只作 FD 核对。[直接移动历史](../../202610/20261012/CR12_TRANSPORT_ENVELOPE_NATIVE_MOTION_AND_PARK_REPORT.md) · [sleep-off 记录](../../202610/20261024/CR12_SLEEP_OFF_INTERVENTION_IMPLEMENTATION_AND_RUNTIME_REPORT.md)|
|输入身份不符、编译失败或无路|从 pilot/preflight、schema、源码/资产 SHA、真实 B₀/A₀、M₀、Station、coordinate_domain、peer_disks、selection/direct_blockers 查起。丢失可见边、起点或终点阻塞，与包量化失败发生在不同层|在冻结起点和同伴盘上复算 select → compile_trajectory，避免拿别次同名路线代入。[选路](../../../../../../../../scripts/environments/_cr12_point_to_point.py)|
|D 或 Wq 超限|分别看 Carrier 和 AGV 的 nominal/float32 peaks、D、Wq、输入预算、坐标格距、重复包及 SHA。最紧的一侧可能是受杆臂影响的 AGV|输入拒绝发生在提交前。核对参考档、冻结矩阵与逐包解码；旧 G 兼容与新 D 的首错要分开。[数值修订](LIFECYCLE_MRTA_S4_C_R2_CARRIER_MOTION_CONTRACT_REFACTORING_AND_CPU_VERIFICATION_REPORT.md)|
|fresh 首运残速或预算超限|看相邻有效 source、真实 twist、第一包和 B₀ 是否相同、边界 Δv/h 和 allowance。历史 H-R1 复现 0.10713992 m/s² 误拒，修正身份首包与全路预算的组合方式；R3 三机 fresh 有各自真实余量|区分历史算法误拒和真实高残速。当采样、身份或 fresh 预算无效时，保留拒绝原因。[起步修正](../20261129/M3_N4_S2_B_R6_H_R1_CARRIER_STARTUP_ACCELERATION_BUDGET_ASSESSMENT_AND_MINIMAL_CORRECTION_REPORT.md)|
|线性/角向 FD 异常|取同点前后 pose、原始 twist、真实 dt、前一笔包、挂载及跟踪。用 WORLD 位移、相对旋转 Log 作 FD，核对 residual 0.0017 m/s、0.0025 rad/s 和 revision。比较加减速、转角、停发及 hold|Carrier 原硬保护；R3 root/AGV 用冻结 revision 记诊断。先排错位、COM、符号与帧，不凭 a·h/2 推定正常。[同源计算](../../../../../../../../scripts/environments/_cr12_identifiable_translation_contract.py)|
|MODEL_BUDGET_EXCEEDED|读 root Δtwist/h、0.1012 / 0.3012、phase、admission 证据、同拍 decoded/actual、FD、挂载和接触。R3 Physics 758 的 r1/t2 root 为 0.266408 m/s²，Carrier 实测 0.197679，root FD 0.000275，挂载 2.630 μm|默认/未准入 STOP；已准入且具有效 scope 时 RECORD_MODEL_BUDGET_EVENT，只记录该项。R3 共 4,111 个，均为运输加减速的线性项。原有速度、禁触等各自执行。[处置](../../../../../../../../scripts/environments/_cr12_acceleration_diagnostic_contract.py)|
|挂载失跟、到站漂移或停车不稳|取 Carrier–root 相对位姿、root–AGV 同点误差、此前提交的目标和末包后停发轨迹；核对 mount、轴姿态和停发基线。检查 Carrier/root 对末目标 0.5 mm、0.001 rad，以及站位误差|对照下一拍实际响应再判断装配还是控制。R3 首运的 120 拍停发窗与接续直接交 ARM 分开观察。[站位守卫](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py)|
|关节实测失跟、速度/驱动力受限|按 command_id 对 q_ref/dq_ref、目标 getter、实测 q/dq、饱和限值和相位；同时看实际加载的 drive 类型、六轴 gains、各 link 重力、单位和同拍基线。参考、native drive velocity cap 和实际速度保护是三个消费者|有固定负载偏差时参考 R6-D/E 无臂节重力实测；对位置/速度响应按相同 Physics 重叠窗比较。先查实际配置、部分 setter 和反馈，再讨论调参。[Force 对照](../20261128/M3_N4_S2_B_R6_E_NATIVE_IMPLICIT_FORCE_DRIVE_ARM_GRAVITY_DISABLED_RESPONSE_COMPARISON_REPORT.md)|
|运输包络不满足、接续迟迟不能离站|看上一收据与双退役、新绑定、离站 waypoint、实测 q、Scanner 和碰撞形状在 AGV 系的边界、实测离站窗口和重新准入的 source。站内 ARM 与运输姿态要求不同|恢复链 R3 的 r2 用 690 拍离站。确认离站阶段是否仍合法推进，以及哪一几何项不合格，再判断规划问题。[运输包络](../../../../../../../../scripts/environments/_cr12_transport_envelope_contract.py)|
|实际禁触、跨机或工件几何失败|取首错的 robot pair、逻辑形状、phase、当前/前源、实际/候选类别与最小间隙。核对实际 Native 接触过滤映射，再核对 FK 中点/终点混合组合的碰撞体与膨胀量|安全/工程错误沿原 stop；保留实际接触和离散候选重叠的不同证据，不转换为任务 Release。[团队检查](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py)|
|Scanner 到不了 WORLD 目标或到位后丢失保持|检查当次 Station、固定 WORLD 矩阵、link_6 与 Scanner 外参、IK endpoint 和实际关节/目标读回、121 样本窗口及期限。到站通过只说明底盘达标|可恢复路径仅接纳有合同的任务 ARM 期限失败。离站、安全异常、CAPTURE_HOLD_LOST 逐项按原处理。[定位与请求](../../../../../../../../scripts/environments/_cr12_single_view_capture.py)|
|Camera 无有效数据或 OFF 卡住|查 ON 的 product/generation、source_frame_baseline、接收帧、fresh、actual drawable、depth/点数、custody 及 OFF 回执。定位未达标时应始终未 ON。核对 CAPTURE_TIMEOUT 与 CLOSE_TIMEOUT 各自起点|采集与 OFF 各有独立时钟（600 拍/60 s wall、240 拍/30 s wall）；按场景实际计数。已 ON 不能借用 pre-ON 无数据取消。保留原锁和回调清空证据。[帧验证](../../../../../../../../scripts/environments/_cr12_camera_capture.py)|
|局部失败后无法 Release，或旧 pair 仍被选择|看原 token 的最后 hold、实际末笔反馈、无数据 OFF、D12 是否完整、精确收据，以及下一 OPEN 的 owner、cumulative_failed_pairs、legal_mask 和 effective。提案本身不能释放任务|确认事实由哪个消费者丢失，区分普通 Release、此次有终结证据的 pair 和全局失败。不得注入 Complete/Release。[S3-B 接口](../20261129/LIFECYCLE_MRTA_S3_B_NATIVE_EXECUTION_FAILURE_RECOVERY_INTEGRATION_AND_CPU_VERIFICATION_REPORT.md)|
|Lightweight 块不全或 seal 缺失|核对编号、文件 SHA、previous、through、D12 start/end、未发布 partial、recording_error。用 last_complete_d12 对照独立奖励账本|将“最后可读块”与“业务最后结算块”分列；不可用重放 Authority 修复持久化失败。[块读者](../../../../../../../../scripts/environments/_cr12_lightweight_recording.py)|
|终态成功，output_complete=false 或 App.close/物理停止缺回执|分别读业务 ACK/owner、seal、timeline stop return 与 STOPPED、source_cleanup、Camera release、owner exit/forced/remaining、close_started/close_call_returned|R3 已完成业务、记录封口、三机资源释放且进程树退出；Python 返回 NOT_OBSERVED，物理停止 STOP_UNCONFIRMED。统计保留原字段。[R3 收口证据](LIFECYCLE_MRTA_S4_C_R3_CARRIER_MOTION_PROFILE_NATIVE_VERIFICATION_REPORT.md)|
|完整回合或单拍明显变慢|先对齐 actual M/N、业务间隔、各路线包数、合法行、相机/离站时钟；再分 owned 与 playing、Full/轻量、P1 测量窗、几何/记录/fsync 与启动成本|单拍成本与整回合完成率可反向变化。先比同输入历史摘要，再决定是否需要更细测量。[B-V 分项](LIFECYCLE_MRTA_S4_B_V_NATIVE_COMPUTATION_AND_LIGHTWEIGHT_VERIFICATION_REPORT.md)|


<a id="perf"></a>

## S4 最终性能与后续研究边界

三列均为 Windows / Isaac Sim 4.5 单环境、实际 M3/N4、120 Hz、D12=12、external proposal 的完整恢复实验。owned 包含监督进程占用的墙钟，playing 只计相应仿真运行段；每小时指标统一除以 owned 小时。存储按逻辑字节，核心分别是 Full Journal 或 Lightweight 已发布块及 seal。未用短前缀外推完整回合。

|实测指标|S3-C · Full 旧档|S4-B-V · Lightweight 旧档|S4-C-R3 · Lightweight 冻结档|
|---|---:|---:|---:|
|完整任务 / 执行尝试 / Release / 新 failed-pair|4/4 · 5 / 1 / 1|4/4 · 5 / 1 / 1|4/4 · 5 / 1 / 1|
|业务 intervals / 完整 D12|9456 / 788|9456 / 788|5532 / 461|
|墙钟 owned / playing，s|9388.453 / 9341.531|5404.750 / 5365.250|3303.016 / 3264.875|
|业务 makespan / team reward|78.8 s / 3.6848|78.8 s / 3.6848|46.1 s / 3.8156|
|owned ms / 业务间隔|992.86|571.57|597.07|
|完成任务 / h，完整 D12 / h|1.534，302.16|2.664，524.87|4.360，502.45|
|合法分配行 / h（总行数）|31.06（81）|53.95（81）|45.78（42）|
|观测窗完成比例 AUC / 窗均进度|29.175 s / 37.02%|29.175 s / 37.02%|15.375 s / 33.35%|
|核心记录，B|5,426,449,253|9,737,176|7,242,633|
|整个 attempt 文件数 / B|40 / 5,526,183,122|803 / 90,414,203|476 / 57,677,673|

[历史完整对照](LIFECYCLE_MRTA_S4_B_V_NATIVE_COMPUTATION_AND_LIGHTWEIGHT_VERIFICATION_REPORT.md) · [最终验收三表](LIFECYCLE_MRTA_S4_C_R3_CARRIER_MOTION_PROFILE_NATIVE_VERIFICATION_REPORT.md)

**S4 的两种收益可以明确分开。** B-V 在相同 9456 拍上缩短墙钟。R3 主要缩短了运输，三机运输目标由 7115/2241/4238 降为 3186/1004/1899，运输时间从 59.292/18.675/35.317 s 变为 26.550/8.367/15.825 s。R3 的 AGV 全业务实走 8.774018/2.408203/4.323332 m，运输窗 AGV 均速 0.330442/0.287798/0.273144 m/s；Carrier getter 峰值 0.693464/0.541248/0.543634 m/s。带载 AGV/root 全队峰值 0.693749 m/s、0.266408 m/s²。最大线/角 FD 残差为 0.000862 m/s、0.000992 rad/s，最大挂载平移偏差 6.776 μm。五路重编的目标 SHA 与当次冻结包相符。[各机器人同点测量](../../../../../../../../logs/scan_assignment/s4_c_r3_native/motion_review.json)

最终完整任务吞吐为 S4 前 **2.842 倍**，对旧档 Lightweight 为 **1.636 倍**。B-V → R3 的单拍 owned 成本增加 4.46%，D12/h 略降，有效合法行 81 → 42，主动 NO-CLAIM 76 → 37，两个回合的真实 on-policy Actor 样本均为 0。R3 的时间积分只覆盖 46.1 s；公平比较固定 Horizon 的 AUC 时需统一时间范围、终态后计分和截断规则。业务奖励按 Δ完成数 − 0.004 × Δ业务秒；它与吞吐和进度 AUC 回答不同问题。各次运行发生在不同时段；这些倍率仅描述本代表场景的完整执行。

**移交 S5 的起点。** 采用上述冻结档、实际扫描和已有生命周期接口。待研究的问题包括 M3/N50 实际任务域与合法 Pair/Station、观察到的自然失败及其终结证据、普通 Release 后同一 pair 的再执行资格、有效 Actor samples/h、Critic slots/h、任务完成和真实学习效果、更新后 checkpoint 的恢复，以及长期磁盘/归档成本。容量 10/300 描述张量接口；M10 工作档配置和独立 slot 的 CPU 证据不能给出十机 Native 接触、遮挡、吞吐或成功率。实体控制及硬件负载、现场相机标定、仿真更高物理能力仍为 UNKNOWN。此处只记录交接，S5 尚未进入。

**关闭字段的使用。** R3 最终 owners=[−1,−1,−1,−1]、terminated=true、truncated=false、Terminal ACK=1。461 个完整 D12 加 seal，独立奖励与记录读回一致。owner exit=0、forced=false、remaining=[]，三台 Camera release 返回 complete，timeline.stop 返回并收到了 STOPPED，source cleanup 有回执。另行保留 output_complete=false、App.close Python 返回 NOT_OBSERVED、物理停止 STOP_UNCONFIRMED。自动统计应为这些事件分别留列。[回合/记录](../../../../../../../../logs/scan_assignment/s4_c_r3_native/business_review.json) · [owner](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/owner.json) · [设备与关闭](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/episode_000/result.json)


<a id="git"></a>

## S4 人工提交范围与新检出依赖

**盘点基准。** `main@7620f5f3740ea86403d85f2a2ec5964d23cbbd02`，相对本地 `origin/main` 领先 8 个提交。开始盘点时索引为空，30 个已跟踪文件修改，14 个非忽略文件新增，无删除。加上本手册，建议人工审阅 **45 个路径**（30 修改、15 新增）。两份导航已计入 30 个修改项。以下分类基于本轮只读差异及已有报告，不依赖文件时间推断。实施和验证跨阶段共享若干文件，例如 supervisor 同时承载 P1、Lightweight 与新工作档；逐项审阅应保留这些相互依赖的修改。

**S4-FINAL-CLOSURE-CONSOLIDATED-MOTION-REFERENCE-COMPLETE-COMMIT-READY-AWAITING-GPT-REVIEW**

### A · 建议纳入 S4 的确切范围

下表首六行相对 `scripts/environments/`，列出完整文件名。其余行给出各自的目录。M 为相对 S3 HEAD 的修改，新增文件均需在用户手动提交时显式包含。

|用途|修改（M）|新增|
|---|---|---|
|父子入口、准备和冻结| `run_cr12_native_bounded_training.py`、`run_cr12_carrier_transfer.py`、`prepare_cr12_shared_learning.py`、`_cr12_bounded_training_config.py`、`_cr12_m2_a_representative.py`、`_cr12_surface_contract.py`、`_cr12_native_bounded_training.py` | `_cr12_s4_p1_profiler.py`（显式 P1 测量）|
|场景及工作档选择| `_cr12_layout_b_profile.py`、`_cr12_layout_b_scenario.py`、`_cr12_shared_task_scenario.py`、`_cr12_speed_integration.py` | `configs/cr12_carrier_direct_v1.json` |
|输入、实际守卫与运输| `_cr12_task_station_planar_contract.py`、`_cr12_identifiable_translation_contract.py`、`_cr12_identifiable_translation_runtime.py`、`_cr12_mobile_native.py` | — |
|场景计算、记录投影及团队运行| `_cr12_multi_robot_scene.py`、`_cr12_multi_robot_runtime.py`、`_cr12_runtime_support.py`、`_cr12_carrier_reference_runtime.py` | `_cr12_lightweight_recording.py`（含 R3 所用路线/实际源字段及读者） |
|Camera、学习事务及结算| `_cr12_camera_capture.py`、`_cr12_multi_robot_camera.py`、`_cr12_multi_robot_bridge.py`、`_cr12_training_journal.py` | — |
|正式独审消费者| `_cr12_multi_robot_numeric_review.py`、`review_cr12_formal_servo.py` | — |
|任务源码 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`| `assignment_event_training_actor_mutation.py`（观测既有 minibatch 的 entropy）| — |
|测试 `source/isaaclab_tasks/test/`| `test_cr12_m3n50_a2_integration.py`（夹具的 `servo_team`）、`test_cr12_rgbd_scan.py`（双模式采集交付）| `test_cr12_s4b_recording.py`、`test_cr12_carrier_direct_profile.py` |
|AgentRead 顶层及 `202611/20261130/`| `TASK_PROGRESS.md`、`REPORT_INDEX.md`| 下列九份阶段报告及本手册，共十份 |

九份阶段报告沿用同目录原稿：[S4-A](LIFECYCLE_MRTA_S4_A_INDEPENDENT_PERFORMANCE_ASSESSMENT_AND_OPTIMIZATION_OPPORTUNITIES_REPORT.md)、[S4-A-P1](LIFECYCLE_MRTA_S4_A_P1_SHORT_NATIVE_PERFORMANCE_PROFILING_REPORT.md)、[S4-B](LIFECYCLE_MRTA_S4_B_COMPUTATION_AND_LIGHTWEIGHT_RECORDING_OPTIMIZATION_REPORT.md)、[S4-B-V](LIFECYCLE_MRTA_S4_B_V_NATIVE_COMPUTATION_AND_LIGHTWEIGHT_VERIFICATION_REPORT.md)、[S4-C](LIFECYCLE_MRTA_S4_C_CARRIER_MOTION_EFFICIENCY_ASSESSMENT_REPORT.md)、[Q1](LIFECYCLE_MRTA_S4_C_Q1_CARRIER_QUANTIZATION_AND_MOTION_ADMISSION_ASSESSMENT_REPORT.md)、[R1](LIFECYCLE_MRTA_S4_C_R1_CARRIER_ARCHITECTURE_AND_REFACTORING_FEASIBILITY_ASSESSMENT_REPORT.md)、[R2](LIFECYCLE_MRTA_S4_C_R2_CARRIER_MOTION_CONTRACT_REFACTORING_AND_CPU_VERIFICATION_REPORT.md)、[R3](LIFECYCLE_MRTA_S4_C_R3_CARRIER_MOTION_PROFILE_NATIVE_VERIFICATION_REPORT.md)。

### B · 本机证据与专项独审

现行 `/logs/scan_assignment/` 整目录忽略，`git ls-files -- logs/scan_assignment` 返回 0 项，包含 `.py` 的实验材料也适用。保留九个实际 S4 组，即带 `20261130_` 前缀的 `s4_a_performance`、`s4_a_p1`、`s4_b`、`s4_c_carrier`、`s4_c_q1`、`s4_c_r1`、`s4_c_r2`，以及 `s4_b_v`、`s4_c_r3_native`。这些组中的原始 Journal、轨迹块、pilot/preflight、Native/owner 回执、扫描、统计、进程采样与一次性 CPU 脚本继续保留在本机。跨机器复查指定历史回合时，可根据以下依赖定向提供证据。

|专项工作|当前本机独有的入口或输入|离开原工作站的影响|
|---|---|---|
|R3 本次轨迹、FD、扫描及收益独审|[R3 review.py](../../../../../../../../logs/scan_assignment/s4_c_r3_native/repro/review.py) 导入 [B-V verify_light.py](../../../../../../../../logs/scan_assignment/s4_b_v/repro/verify_light.py)，消费 R3 已封口块、账本与回执|独审程序绑定本地组名和目录布局。正式块读者在生产模块；复算报告中的全部逐路统计还需这两个脚本及原始 R3 记录。若以后要做通用统计，建议另行评估这两个脚本的可移植化。|
|R2 历史五路与实际起步复算|[R2 verify.py](../../../../../../../../logs/scan_assignment/20261130_s4_c_r2/repro/verify.py) 导入 [S4-C assess.py](../../../../../../../../logs/scan_assignment/20261130_s4_c_carrier/repro/assess.py)，读取 B-V 独审 JSON、Q1 lineage、S3-C Full 的特定输入窗及 checkpoint 索引|正式 `compile_trajectory`、新档配置及 CPU 单测随提交。精确复现历史五份输入需要这些本机工具及输入。|
|B-V Full 计时前缀与对照|[verify_full.py](../../../../../../../../logs/scan_assignment/s4_b_v/repro/verify_full.py) 使用 [check_prefix.py](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/repro/check_prefix.py)、[summarize_timing.py](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/repro/summarize_timing.py) 及仓内数值审阅器；`compare.py` 汇总指定回合的墙钟和存储|这组脚本复现特定比较口径；S4-A 的窗口计量、B 的 bench/prefix、Q1/R1 的候选数值脚本可连同对应调查证据留存。|

### C · 已提交基准、机器环境和外部资产

R3 的父端 [pilot](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/pilot.json) 与子端 [preflight](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/episode_000/preflight.json) 字节相同。其 160 项 `direct_input_sha256` 均存在且与本机现有文件逐项实算相符，其中 159 项已跟踪，余下一项为待提交的 `_cr12_lightweight_recording.py`。CLI 读取的共享 JSON 按配置内容冻结在 `surface_budget.carrier_profile` 和场景身份内，亦需随 A 类提交。正式 `--surface-input` 准备从已跟踪的 `configs/pre/representative/r4_reference.json` 取得资产身份及输入路径集，按当前文件冻结源码；`selected_configuration()` 从已跟踪的 `configs/cr12_pd_runtime_reference_v1.json` 读基线。当前路径未发现需要任何旧 attempt 才能启动的 S4 生产实现。历史 supervisor 中的 `PRIOR` 常量、显式 `--representative-preflight` 和上述复审工具各有自己的输入范围。[正式冻结](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [基线 PD 消费者](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py) · [此前 S3 提交与恢复说明](LIFECYCLE_MRTA_S3_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md)

R3 清单 32 项资产在本机均可定位：27 项已跟踪，其中 22 个 OBJ 路径由 Git LFS 交付；4 个派生 USD 由用户另行管理；1 个 `box_high.usda` 来自已安装 Isaac Sim SDK 的 `omni.physx.internal/data/usd/assets/`。四层在 `assets/rokeaCR12/derived/fixed_lift0_v1/usd/`，分别为 `cr12_fixed_lift0.usd` 与 `configuration/cr12_fixed_lift0_{base,physics,sensor}.usd`。新检出还需实际 LFS 载荷、这四个 USD 和匹配的环境。R3 资产散列清单含 SDK 文件的本机绝对路径，迁机时要核对路径和版本。此前的五资产恢复包位于 `E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/CR12_S2_R2_R4_ASSET_RECOVERY_20261129.zip`，本轮确认包存在。已清理的历史中间产物仍按对应报告与摘要追溯。[已批准清理与资产恢复记录](../20261129/S2_POST_CLOSURE_APPROVED_ARTIFACT_CLEANUP_AND_FINAL_CLOSURE_REPORT.md)

### D · 用途待决项与人工复核

可见修改均可归入 A 类，本轮没有发现需要拆出的无关用户差异或阻止 S4 源码/文档提交的缺失输入。专项审阅脚本的长期产品化及跨机资产交付是独立维护决定。人工提交前可用 `git status --short --branch`、`git diff --name-status`、`git ls-files --others --exclude-standard` 对照 A 类；用户自行暂存后可用 `git diff --cached --name-status` 与 `git diff --cached --check` 确认范围。历史配置、忽略目录及派生 USD 保持既有管理方式。

<a id="evidence"></a>

## 关键设计依据与保留证据

|维护时要回答的问题|设计或首错依据|验收、当前实现及可复核字段|
|---|---|---|
|为什么采用 lift=0 的七体模型，物性是否为厂商额定值？|[物性审查](../20261123/CR12_AGV_PHYSICAL_PARAMETER_AUDIT_AND_CANDIDATE_REVISION_REPORT.md)区分源 URDF、固定件合并、近似惯量和候选规格|[R3 冻结](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/pilot.json) 的 asset_sha256，设备 getter 与场景组合支持当前仿真装载|
|为何保留真实速度反馈与 kinematic mount？|[直接改根的运动/停车证据](../../202610/20261012/CR12_TRANSPORT_ENVELOPE_NATIVE_MOTION_AND_PARK_REPORT.md)与[Carrier 短移和停车](../../202610/20261012/CR12_KINEMATIC_CARRIER_SHORT_MOVE_AND_PARK_IMPLEMENTATION_REPORT.md)|[架构取舍](LIFECYCLE_MRTA_S4_C_R1_CARRIER_ARCHITECTURE_AND_REFACTORING_FEASIBILITY_ASSESSMENT_REPORT.md)和 R3 三点逐拍测量；参照点与 COM 的换算见上文|
|为何拆分加速度模型、fresh 边界与输入 D？|[加速度约束审查](../../202610/20261021/CR12_ACCELERATION_CONSTRAINT_REVIEW_AND_REVISION_PLAN.md)、[首运预算修正](../20261129/M3_N4_S2_B_R6_H_R1_CARRIER_STARTUP_ACCELERATION_BUDGET_ASSESSMENT_AND_MINIMAL_CORRECTION_REPORT.md)|[R2 CPU](LIFECYCLE_MRTA_S4_C_R2_CARRIER_MOTION_CONTRACT_REFACTORING_AND_CPU_VERIFICATION_REPORT.md) 重编五路，R3 对实际源逐路比较 D、真实残速和 model_events|
|六轴为什么选 Force、为何单独处理臂节重力？|[重力对照](../20261128/M3_N4_S2_B_R6_D_ARM_GRAVITY_DISABLED_NATIVE_ACCELERATION_RESPONSE_COMPARISON_REPORT.md)、[同入口 Force 对照](../20261128/M3_N4_S2_B_R6_E_NATIVE_IMPLICIT_FORCE_DRIVE_ARM_GRAVITY_DISABLED_RESPONSE_COMPARISON_REPORT.md)、[全弧定位](../20261128/M3_N4_S2_B_R6_F_NATIVE_IMPLICIT_FORCE_DRIVE_FULL_R1_T1_TARGETED_POSITIONING_VALIDATION_REPORT.md)|[S2 最终 Native](../20261129/M3_N4_S2_B_R6_H_R2_NATIVE_FORCE_DRIVE_FULL_REVALIDATION_ACCEPTANCE_REPORT.md) 完成正常三机 4/4、双目标配对和 Scanner 到稳；动力学更换须重核|
|一帧如何成为一次真实任务交付？|[headless RGB-D 与点云获取](../20261125/M3_N50_M2_B_R3_R3_HEADLESS_RGBD_AND_POINT_CLOUD_ACQUISITION_REPORT.md)、[S2 四组原件重建](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/reopened_scans.json)|[交付审阅器](../../../../../../../../scripts/environments/_cr12_surface_delivery_review.py)的原件回读、[R3 轻量业务证据](../../../../../../../../logs/scan_assignment/s4_c_r3_native/business_review.json)的 scans/receipts 对应不同独审粒度|
|何时可释放并屏蔽旧配对？|[S3 最终合同](LIFECYCLE_MRTA_S3_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md)，受控失败局部保持、pre-ON 无数据取消与下一 OPEN|[S3-C 定向审阅收据](../../../../../../../../logs/scan_assignment/s3_c_recovery/targeted_review.json)、[R3 现场](LIFECYCLE_MRTA_S4_C_R3_CARRIER_MOTION_PROFILE_NATIVE_VERIFICATION_REPORT.md)；自然失败终结性另列|
|几何加速和持久化为何没有改变必要检查？|[P1 测量](LIFECYCLE_MRTA_S4_A_P1_SHORT_NATIVE_PERFORMANCE_PROFILING_REPORT.md)、[B 的等价检查](LIFECYCLE_MRTA_S4_B_COMPUTATION_AND_LIGHTWEIGHT_RECORDING_OPTIMIZATION_REPORT.md)|[B-V 完整轻量独审](../../../../../../../../logs/scan_assignment/s4_b_v/lightweight_recovery/review.json)与 [Full 短窗](../../../../../../../../logs/scan_assignment/s4_b_v/full_prefix/review.json)；固定源的等价、完整回合收益与 Full 复算分别取证|
|新档的实测、关闭及提交如何复查？|[R3 最终报告](LIFECYCLE_MRTA_S4_C_R3_CARRIER_MOTION_PROFILE_NATIVE_VERIFICATION_REPORT.md)三表与原始命令|[运动独审](../../../../../../../../logs/scan_assignment/s4_c_r3_native/motion_review.json)、[Native](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/native.json)、[owner](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/owner.json)分别支撑物理响应、业务标记与进程状态；本手册 Git 盘点描述新检出条件|

**历史证据的保留等级。** S2 已批准清理的 970 个文件中含 147 份历史 Journal，当时原位保留 7 份完整 Journal；其余按执行清单分别留有 COMPACT、提取窗口或其他记录。需要复核具体历史首错时，先按 Journal 编号查其保留方式和失去的复算能力。表中的历史报告仍是其形成时的证据入口。本轮没有恢复、打包或重审那些原始大流。[清理执行及恢复说明](../20261129/S2_POST_CLOSURE_APPROVED_ARTIFACT_CLEANUP_AND_FINAL_CLOSURE_REPORT.md)

**本次交付。** 一份长期手册和两处最小导航更新。实际工作限于文档、只读 Git/资产/配置核对及已有结果的定向核验。没有更改生产源码、正式配置、资产或依赖，没有新建 attempt、启动 App、重跑 CPU 回归、训练或执行 Git 写操作。S4 技术开发在此收口，综合文档和提交范围等待 GPT 审阅，由用户手动提交。
