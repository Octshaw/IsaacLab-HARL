# S2-B-R5-A-R3 · 加减速时间律与现有伺服增益依据的有界离线评估

**决定 A：优先建议下一次短测评估候选 T。** 在同一六轴离站子弧上，只将参考加速度上限从 0.4 降至 0.2 rad/s²。运动段增加 1.625 s，峰值参考加速度接近减半。值得验证的是，较轻的减速激发能否让末端少摆足够久，收回这 1.625 s。R4 的 4/4 扫描、交付与退役验收继续作为 MRTA 的可恢复对照。[R4 验收](M3_N4_S2_B_R4_STANDARD_SERVO_RUNTIME_INTEGRATION_AND_NATIVE_ACCEPTANCE_REPORT.md)

## 1. 原增益从哪里来

原评估脚本的 `sample(q,base)` 读取零升降派生 URDF 的质量、质心和质心惯量，按 J1–J6 轴序，将各刚体的平动项和转动项累加成给定基座位姿下的六轴质量矩阵 M(q)。构型来自缓存接近弧、理想或插值弧、历史 S2-B 与 R8 的实际姿态抽样，共 4216 个矩阵。Native 姿态用于确定 q，矩阵由 CPU 模型计算。[原生成代码](../../../../../../../../logs/scan_assignment/s2_b_r2_assessment/assess_loads.py) · [原评估及样本来源](../../../../../../../../logs/scan_assignment/s2_b_r2_assessment/assessment.json)

对每个构型，`free_i = 1 / (M⁻¹)ᵢᵢ`，即基座约束、仅在第 i 轴施加增量广义力矩、其余关节可自由加速时，该轴的等效惯量。`locked_i = Mᵢᵢ` 对应其余关节加速度被约束为零。两者单位均为 kg·m²。`free_min` 是 **每个轴分别跨构型取最小值**，六个数可以来自不同姿态。原 JSON 中 J1–J6 的值依次为 0.1811438794、1.6706824932、0.1559472710、0.0283442868、0.1107303417、0.0204678238（此处缩写）。

单轴、定惯量、重力已补偿且无延迟和裁剪时，误差方程为 Ië + Kdė + Kpe = 0。原设计取 ωₙ = 12 rad/s、ζ = 1，按 Kp = Iωₙ²、Kd = 2ζIωₙ 得到名义临界阻尼。**从原 JSON 的完整精度 `free_min` 直接乘以 144 和 24，六轴、两组数组均与正式配置逐项精确相等**，单位分别为 Nm/rad 和 Nm·s/rad。历史脚本还生成了保留两位小数的增益，并用这组舍入值对历史矩阵做无延迟、固定 M 的半隐式 Euler 筛查。最小惯量方案的最大谱半径为 0.998944，中位惯量方案为 7.449456。前一个数只适用于当时的离线近似，不能用来推算 R2 停稳时间。[完整精度配置](../../../../../../../../scripts/environments/configs/cr12_standard_joint_servo_v1.json) · [历史评估 §15](../20261125/M3_N4_S2_B_R2_STANDARD_CONTROLLER_REUSE_AND_DRIVE_CONFIGURATION_ASSESSMENT_REPORT.md)

资产和名义载荷相符：本次核对的派生 URDF 哈希与 R2 冻结记录一致，Scanner 已并入 link_6，无另加载荷。约束有区别：模型把基座位姿当作给定量，Native 将浮基 articulation 的 AGV 安装到静止的运动学 Carrier，由物理约束求解。用原 `sample`、同一冻结基座，只复算以下三个构型。表中给出 J3 的两种惯量（kg·m²）。[刚体合并](../../../../../../../../scripts/environments/_cr12_asset_math.py) · [Native 挂载](../../../../../../../../scripts/environments/_cr12_kinematic_carrier.py) · [冻结输入](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r2_hold_observation/launch01/frozen.json)

| R2 构型 | J3 自由响应 | J3 其余轴锁定 |
|---|---:|---:|
| 源 241，运动开始前实测 q | 0.66348 | 2.98418 |
| 源 689，J3 运动误差峰值处实测 q | 0.21839 | 3.51960 |
| 冻结终点 q_end，名义姿态 | 0.23214 | 3.51803 |

三行均使用同一模型，末行使用参考端点。原 J3 选值 0.15595 低于这三个构型的自由响应惯量；固定的对角增益用于随姿态变化的耦合系统，名义 ζ=1 无法代表所有实际模态。已核对的字段、轴序、增益公式与实现相符。现有记录没有给出这三处包含挂载约束和求解器响应的原生等效惯量。

## 2. 实测事实与解释边界

- **减速阶段已形成位置误差。** R2 的 J3 在运动第 448 拍达到 −0.19075 rad（实际减参考）；运动终点仍低于目标 0.14678 rad，却已以 +0.19568 rad/s 回摆。参考在终点连续归零。这个时序支持加减速过程激发了后续摆动，无法单独归因于加速度、轴间耦合或阻尼。[R2 逐拍诊断](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r2_hold_observation/r2_diagnosis.json)
- **固定参考后发生衰减振荡。** 保持 7 s 时 Scanner 已进入 1.44 mm、0.128°，轴速仍为 0.03546 rad/s；8 s 时为 14.39 mm、1.277°、0.01196 rad/s。961 个端点及保持样本中，三项同时达标为 0。R1、R2 的运动起始最大轴速分别为 0.07619 和 0.02402 rad/s，J3 起始速度方向也相反，两轮误差差异包含初态影响。[已有对齐曲线](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r2_hold_observation/tracking_comparison.png) · [端点复算](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r2_hold_observation/r2_endpoint.json)
- **控制链已经过核验。** 三机共用官方显式 IdealPDActuator，将按名称映射的单份重力补偿加到 PD 请求，再按 [100, 300, 120, 60, 30, 30] Nm 逐轴限幅。隐式增益为零，R2 的 5106 笔提交全部配对，软件裁剪轴次为 0。getter 核实提交值；实际电机力矩、其他限制对响应的贡献以及实际模态阻尼仍为 UNKNOWN。[项目适配](../../../../../../../../scripts/environments/_cr12_standard_joint_servo.py) · [官方 compute 实现](../../../../../../../../source/isaaclab/isaaclab/actuators/actuator_pd.py) · [独立审阅](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r2_hold_observation/launch01/attempt_01/motion_review.json)

## 3. 有界候选比较

**T（PROPOSED / NOT_DEPLOYED / NOT_NATIVE_VALIDATED）。** 在内存中复制冻结输入，保持六轴几何、起终点、伺服和原速度上限，仅将统一参考加速度上限减半。这一选择给减速激发提供幅度清晰的对照，没有按摆动周期选择时长。用原 `LocalMotion.at` 在 120 Hz 网格逐拍取绝对峰值；原值复现 R2 紧凑诊断，两端 q 与原端点相符、参考速度和加速度均为零。[实际 quintic 生成器](../../../../../../../../scripts/environments/_cr12_bounded_motion.py)

| 运动参考 | 拍数 / 时长 | J1–J6 峰速（°/s） | J1–J6 峰加速度（°/s²） |
|---|---:|---|---|
| 原参考 | 502 / 4.18333 s | 0.0540，18.4582，17.1697，0.5123，26.5169，29.9674 | 0.0397，13.5864，12.6380，0.3771，19.5181，22.0579 |
| 候选 T | 697 / 5.80833 s | 0.0389，13.2941，12.3661，0.3690，19.0982，**21.5833** | 0.0206，7.0477，6.5557，0.1956，10.1246，**11.4421** |

T 多 195 拍，实际生成的 J6 参考峰速低于 30°/s，峰加速度从 0.384983 降至 0.199702 rad/s²。真实运动及停稳耗时尚无观测。

**D（依据不足）。** 原增益的生成和调用可追溯，但三种构型的惯量差异及实测摆动都不能给出可靠的三机统一 Kd 或 Kp 改值。历史离散筛查同样没有验证新增益在 mounted 系统中的阻尼与总耗时。本轮不指定参数倍率。

## 4. 决定与适用边界

**仅推荐 T。** 若另行授权短测，核心假设是：在可比的实际起始 q、dq 和基座状态下，T 能减少末端回摆，使从真实运动开始到首次形成原连续稳定窗口的总时间缩短。仍按固定 WORLD Scanner 位置 ≤2 mm、姿态 ≤0.25°、最大实际轴速 ≤0.01 rad/s，连续 121 个样本跨约 1 秒评价。原参考在 12.18333 s（运动加 8 s 观察）时仍未达标，确切完成时间未知。结论仅适用于这条局部离站弧的短测优先级。本轮只更新报告和导航，未生成活动配置或候选参数文件。

| 可复核项 | 关键定位 | 证据范围 |
|---|---|---|
| 增益依据 | [生成脚本](../../../../../../../../logs/scan_assignment/s2_b_r2_assessment/assess_loads.py) 的 `sample`、`free.min(axis=0)`、`spectral_radius` | 本机历史评估，谱半径使用舍入增益 |
| 三个构型 | [紧凑帧](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r2_hold_observation/launch01/attempt_01/motion_review.json) 的源 241、689，以及 [冻结输入](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r2_hold_observation/launch01/frozen.json) 的 `initial.joint_endpoint` | 前两项为实测姿态，第三项为名义目标；惯量均为 CPU 模型值 |
| T 的复算 | [生成器](../../../../../../../../scripts/environments/_cr12_bounded_motion.py) 的 `duration`、`LocalMotion.at`，冻结输入中只替换 `local_speed.joint_acceleration_rad_s2` | 仅计算参考；复用了本机紧凑证据和图表，未读取原始 Journal |
