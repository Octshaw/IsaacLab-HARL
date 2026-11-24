# CR12-PHYS-R6 · J4 刚度候选与有界 Native 保持响应

**J4 刚度从 200 提高到 300 Nm/rad 后，6 秒共同窗口内的 J4 位置误差 RMS 从 35.652 降至 23.580 mrad，下降 33.86%。两组均未达到静态保持。** K1 的 J4 峰值和末秒偏差也更小，未观察到新增的持续振荡。同期 J2 在两组都向正方向漂移约 1.03 rad，负载构型随时间改变。结果支持将 D1+K1 带回原 r1/t13 做一次自然执行验证。完整 A2、Camera、Authority Complete 及长期稳定性仍待验证。

| 判定对象 | Classification |
|---|---|
| 候选身份 | `EXPERIMENTAL_STIFFNESS_HYPOTHESIS`，实物增益标定 UNKNOWN |
| 初态与配对 | `CONTROLLED_INITIAL_STATE`，两组实际初态、全窗口目标与源时钟对齐 |
| J4 有界位置响应 | `J4_STIFFNESS_RESPONSE_IMPROVED` |
| 六秒固定目标保持 | `HOLD_RESPONSE_NOT_CONVERGED` |

## R5 的依据与 CPU 预测

R4 的 Actual M3/N50、Capacity 10/300、r1/t13 已切换 D1。Physics 4849 时 J4 实际角 +0.514933 mrad，名义参考 −0.157246 mrad，活动目标 −34.475721 mrad。未提交的下一候选与实际位置相差 −35.001855 mrad，触发原 35 mrad 保护。R5 在末 25 条反馈中定位了从参考到命令的负向累积。R6 只读 R4/R5 的紧凑记录，没有重扫 4.27 GB Journal 或重制静态截图。[R5 归因](CR12_J4_BOUNDED_OFFLINE_ATTRIBUTION_AND_POSE_RECONSTRUCTION_REPORT.md) · [R4 执行](CR12_D1_M3N50_R1_T13_REPRESENTATIVE_NATIVE_COMPLETION_REPORT.md) · [R3-R2 的 D1 读回](CR12_HIGH_CONFIGURATION_FRESH_B0_D1_NATIVE_PAIR_EXECUTION_REPORT.md) · [R2 参数来源](CR12_MANUFACTURER_DRIVE_INERTIA_CANDIDATE_DESIGN_REPORT.md)

输入使用 R5 的逐步命令、末帧名义参考、实测六轴 q 和 WORLD root，以及 R4 的同一末帧 Carrier 和原始名义关节弧。[R5 CSV](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/repro/j4_window.csv) · [R5 窗口](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/repro/window_summary.json) · [末帧](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/repro/pose_4849.json) · [R5 分析实现](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/repro/analyze_window.py) · [R4 失败候选](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/r4_control_and_delivery.json) · [R4 原始关节弧与末帧 Carrier](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/m2_a_independent_review.json)

采用原 N27 的重力计算和原质量、COM，在实际 q/root 处得到 J4 保持力矩 **−7.064671 Nm**。按 |τ_hold|/Kp 计算，K0 需要 **35.323356 mrad**，比原保护数值高 0.323356 mrad；K1 需要 **23.548904 mrad**，低 11.451096 mrad。两组相差 **11.774452 mrad**。这是固定构型下的准静态预测。R4 的保护检查作用于实际命令候选与实测 q 的间距。[静态计算及连续采样区间](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/repro/static.json)

用实际 A2 起始基座、q_start、终点 IK 和原 smooth 函数重建 8528 步名义弧。每 24 条命令采一个点，另含 #3824 和端点，共 358 点。表中各列峰值可发生在不同命令。每个样本都保留六轴带符号的保持力矩与偏移。[名义弧 CSV](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/repro/nominal_arc.csv)

| 量（轴序 J1–J6） | J1 | J2 | J3 | J4 | J5 | J6 |
|---|---:|---:|---:|---:|---:|---:|
| 全弧最大绝对保持力矩（Nm） | 0.000057 | 119.268 | 46.145 | 7.789 | 3.077 | 0.0114 |
| K0 最大名义偏移（mrad） | 0.00029 | 29.817 | 23.072 | 38.946 | 3.077 | 0.0757 |
| K1 最大名义偏移（mrad） | 0.00029 | 29.817 | 23.072 | 25.964 | 3.077 | 0.0757 |

K0 的 J4 在 #3528–5472 的连续采样点达到 31.5 mrad（取 35 的 90% 描述接近区间），其中 #3816–5184 达到 35 mrad。其余五轴均低于 31.5 mrad。J2 的静态需求峰值超过 D1 的 100 Nm，J3 的 46.145 Nm 接近 48.5 Nm。原物理试验没有实测输出力矩或饱和状态，也没有将这些静态数值纳入任务准入条件。

## 配置、Native 场景与实测初态

两个 fresh Isaac Sim 4.5 App 均使用原单机 mounted 场景和 Windows Job 监督器。原 CR12 USD、七体六轴、十个机器人碰撞形状、S0 扫描仪、I0 惯性、原地面、运动学 Carrier 及排除于 articulation 的原固定安装关节均保留。GPU Dynamics、GPU broadphase、TGS、Asynchronous、重力 9.81000042 m/s²、120 Hz、Fabric off。隔离入口使用 GUI/D3D12/GPU0 和 FrontendNumpy（backend ordinal −1），Camera 业务未执行。本次场景只有一台 CR12，省略 M3/N50 的另外两台机器人与工件任务。原构型内 AGV 与 Carrier 支撑关系由独立 Stage 和实际 getter 共同核对。[独立配置](../../../../../../../../scripts/environments/configs/cr12_j4_stiffness_candidate_r6_v1.json) · [实验入口](../../../../../../../../scripts/environments/run_cr12_j4_stiffness_probe.py)

Stage 引用生产资产，原场景 admission 之后、PLAY 前在匿名 session layer 应用单实例覆盖。USD angular force drive 的增益使用每度单位，Kp、Kd 各乘 π/180；J4 写入的刚度分别约 3.490659 和 5.235988 Nm/degree，阻尼约 0.209440 Nm·s/degree，限力仍为 10 Nm。刚度未通过运行期 setter 修改。下表来自 PLAY 后同一 articulation 的 Tensor getter。[K0 参数与源事件](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K0/attempt_01/probe_trace.jsonl) · [K1 参数与源事件](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K1/attempt_01/probe_trace.jsonl)

| 原生参数 | K0 | K1 |
|---|---|---|
| Kp（Nm/rad） | [200, 4000, 2000, 200, 1000, 150] | [200, 4000, 2000, 300, 1000, 150] |
| Kd（Nm·s/rad） | [20, 550, 166, 12, 37, 7] | 同 K0 |
| maxForce（Nm） | [20, 100, 48.5, 10, 10, 5] | 同 K0 |
| maxJointVelocity（rad/s） | 六轴各 0.200000003 | 同 K0 |
| 七体质量、COM、完整惯量 | 总质量 82.860366344 kg，各体通过原参数检查 | 逐体读数相同 |
| 其他参数与身份 | 原关节限位，六轴 friction/armature 为 0；浮动根 /World/CR12/agv，联合顺序 joint_1–joint_6 | 路径、列序相同；两个不同进程各建一个 view |

先将连杆放在 R4 实测 root 和六轴 q 对应的姿态，Carrier 放在 R4 实测的独立 Carrier 位姿。两组共同初始化区间均用初始 q 作为预置驱动目标。第一个已完成 Physics 边界统一写入完整 root、q、零根速度和零 dq，并一次写入冻结的 q/v 目标。此后每步只读反馈，采用同一目标。未重放 R4 的历史 dq、求解器内部状态、DLS、前馈或积分。它是一种人为设置的静止工况。受控边界的 root、Carrier、q/dq、目标及根和 Carrier 速度在两组实测值逐项相等。[冻结输入](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/repro/common.json) · [原生初态和全部参数](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/repro/comparison.json)

| 受控边界实测值（两组相同） | 数值 |
|---|---|
| 六轴 q（rad） | [0.000017704, 0.529689610, 0.696301758, 0.000514933, −1.222055316, −0.317307264] |
| 固定 q 目标（rad） | J4 为 −0.000157246337，其余五轴逐项等于初始 q |
| dq、v 目标、root/Carrier 速度 | 均为零 |
| root xyz（m） | [−4.967948914, −0.075232804, 0.053001106]，相对来源的 z 数值差约 +0.12 µm |
| root xyzw | [0.000001627, 0.000009315, 0.000000387, 0.999999940] |
| Carrier xyz（m）、xyzw | [−4.967946053, −0.075232700, 0.052999999]，[0, 0, 0, 1] |

## 有界真实响应

两组均在 Physics 1（sim_time 0.008333334 s）建立观测原点，到 Physics 721（6.008333647 s）取得第 720 个反馈。图含原点，RMS 和峰值统计采用其后 720 个实测样本，末段取预冻结的最后 120 个（Physics 602–721）。误差符号统一为 actual − active target。J4 的固定目标就是 #3824 的名义参考，二者仅有 float32 量化差。[逐步六轴 q/dq、活动目标、误差与源时钟](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/repro/six_axis_hold.csv)

![两组真实 J4 位置误差与速度，共同 720 个 Physics 间隔](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/repro/j4_hold_response.png)

| J4 指标 | K0 | K1 |
|---|---:|---:|
| 位置误差 RMS（mrad） | 35.652 | 23.580 |
| 最大绝对误差（mrad） | 38.395 | 26.049 |
| 末秒平均有符号误差（mrad） | +31.155 | +20.484 |
| 最后一帧误差（mrad） | +29.115 | +19.142 |
| 末秒误差峰峰值（mrad） | 3.929 | 2.588 |
| 全窗速度误差 RMS（mrad/s） | 73.969 | 70.675 |
| 末秒速度均值 / RMS（mrad/s） | −69.385 / 69.396 | −67.501 / 67.513 |
| 末秒位置差分平均速度（mrad/s） | −3.958 | −2.607 |

K1 的位置峰值下降 32.16%，末秒平均偏差下降 34.25%。两组均有起始超调。以 0.1 mrad 突出度描述全窗的位置波形，K0/K1 各有 3 个局部峰与 2 个局部谷，首峰分别位于相对步 38 和 24。末秒两组速度都没有跨零换向，位置从前半秒到后半秒的平均值分别下降 1.984 和 1.306 mrad。没有出现 K1 独有的持续振荡或逐步放大的峰值。后段实测速度和位置有限差分量级各异，表中保留各自的观测定义。两者均指向末秒仍在运动；本次不能从 23.580 mrad 的全窗 RMS 推断已经达到预测的静态平衡。[独立统计与分秒曲线数据](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/repro/comparison.json)

| 轴 | K0 → K1 位置 RMS（mrad） | K0 → K1 速度 RMS（mrad/s） |
|---|---:|---:|
| J1 | 0.320 → 0.297 | 4.876 → 4.884 |
| J2 | 579.328 → 579.493 | 197.875 → 197.928 |
| J3 | 18.321 → 18.291 | 37.524 → 37.842 |
| J5 | 6.325 → 6.325 | 73.500 → 73.546 |
| J6 | 5.466 → 5.286 | 19.641 → 20.571 |

J2 从共同初始角 0.529690 rad 分别运动至 1.556631 / 1.557029 rad，末秒速度均约 +0.200018 rad/s。固定目标相同，实际机械臂在窗口中逐渐离开初始高构型；同一 Physics 的两组负载也不能假定逐步严格相等。K1 的 J6 速度 RMS 略升，其余轴差异见表。无新增的大幅关节漂移。两组 Carrier 的原生 pose 全窗不变，root 的最大平移变化都约 7.65 µm，最大角变化约 26 µrad。禁止接触对实测最大力均为 0 N，AGV 净接触力峰值 192.97 / 195.69 N；原固定关节反力及实际电机力矩 UNKNOWN。[原始接触记录 K0](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K0/attempt_01/probe_trace.jsonl) · [K1](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K1/attempt_01/probe_trace.jsonl)

## 独立审阅、成本与关闭

CPU 在两份真实内存 USD Stage 上核对原始层字节、安装与碰撞间隙、六轴单位，并用打乱的 DOF 列序检查原生状态/目标 setter 的 shape、dtype 和轴映射。原监督器校验两臂冻结输入和资产哈希。初次准备发现 N25 时期的 Kit 用户配置摘要已过时，于运行前绑定当前文件；每个 App 使用任务私有副本。首次 K0 监督器调用因缺少本组 repro 目录在预约前退出，process_created=false、耗时 0.062 s。保留原记录并补齐目录，再使用同一冻结输入。两组各只创建一次 Native App，没有 Native 重试。[CPU 结果](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/repro/cpu_checks.json) · [CPU 与冻结实现](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/repro/prepare.py) · [预约前记录](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K0/pre_reservation_no_process/supervisor_result.json)

独立 reviewer 从落盘 JSONL 重放 pre/post 计数与实际 sim_time，确认每臂 721 个状态、720 组接触记录、每步固定目标和误差符号。跨臂核对冻结输入、初态、时钟、完整惯性、关节列序及非实验参数，8 项均通过。两份原始 Journal 分别为 6,976,241 和 6,975,099 bytes。[K0 审阅](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K0/attempt_01/r6_independent_review.json) · [K1 审阅](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K1/attempt_01/r6_independent_review.json) · [跨组重算](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/repro/compare.py)

| 资源 / 关闭观测 | K0 | K1 |
|---|---:|---:|
| App / Physics（初始化 + 观察 + drain） | 1 / 1 + 720 + 1 | 1 / 1 + 720 + 1 |
| PLAY wall / owned-tree wall（s） | 21.125 / 49.156 | 21.500 / 44.156 |
| pending Physics / 强制终止 / 残留 PID | 0 / 0 / 无 | 0 / 0 / 无 |
| stop 返回 / STOPPED / source shutdown 返回 | 已观测 / 已观测 / 已观测 | 已观测 / 已观测 / 已观测 |
| supervisor / target / conda 退出码 | 0 / 0 / 0 | 0 / 0 / 0 |
| App.close 开始 / 返回 / post-close Physics 时钟 | 已观测 / 未观测 / UNKNOWN | 已观测 / 未观测 / UNKNOWN |

合计 2 个 fresh App、1444 个 Physics 步、owned-tree wall 93.312 s。两组进程自然退出，resource_closeout_pass=true，完整关闭证据为 **CLOSEOUT_PARTIAL**。生产 USD/URDF/PD、原 D1 配置及 0.035 rad 保护无本轮改动；两臂 frozen_inputs_unchanged 和 source_config_unchanged 均为 true。工作树原有修改保留，Git 写操作 0。[K0 监督结果](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K0/attempt_01/supervisor_result.json) · [K1 监督结果](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K1/attempt_01/supervisor_result.json) · [K0 App 记录](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K0/attempt_01/result.json) · [K1 App 记录](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K1/attempt_01/result.json)

## 复核入口与下一步

工作目录 `E:\Project\IsaacLab_HARL`，解释器 `C:\isaacenvs\isaac45_harl\python.exe`。下列命令是本轮入口记录。两臂的原始命令含私有 Kit 配置、启动参数和设备选择。新组准备时须先建立各臂的 repro 证据目录；本组运行名额已用完，可直接用最后一条命令离线复核。[K0 原始启动命令](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K0/attempt_01/command.json) · [K1 原始启动命令](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K1/attempt_01/command.json) · [监督器接口](../../../../../../../../scripts/environments/supervise_cr12_j4_stiffness_probe.py)

```powershell
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
$r6 = 'logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness'
$owner = 'scripts/environments/supervise_cr12_j4_stiffness_probe.py'
& $py -B -X utf8 "$r6/repro/prepare.py"
& $py -B -X utf8 $owner --arm K0 --attempt 1 --prepare --preflight-input "$r6/K0/frozen.json"
& $py -B -X utf8 $owner --arm K1 --attempt 1 --prepare --preflight-input "$r6/K1/frozen.json"
& $py -u -B -X utf8 $owner --arm K0 --attempt 1
& $py -u -B -X utf8 $owner --arm K1 --attempt 1
& $py -B -X utf8 "$r6/repro/compare.py"
```

**建议下一次单独授权时，用独立 D1+K1 配置验证原 M3/N50 r1/t13。** 从 Claim、Transport、A2、Camera 到 Authority Complete 自然执行，沿用原保护，按实际完成情况判定。不要注入 R4 关节状态。R6 支持该项检验；原 A2 的持续命令更新、Scanner WORLD 跟踪、业务完成和 on-policy 学习尚无新证据。本轮已经停止。
