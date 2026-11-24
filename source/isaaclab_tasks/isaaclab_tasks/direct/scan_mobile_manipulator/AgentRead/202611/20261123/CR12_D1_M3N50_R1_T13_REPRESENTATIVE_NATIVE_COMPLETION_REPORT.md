# CR12-PHYS-R4 · D1 下的 M3/N50 代表性扫描任务

**NATIVE_EXECUTION_BLOCKED / A2_COMMAND_REJECTED / PREFIX_ONLY。** 2026-11-23，Layout-B，Actual M3/N50，Capacity 10/300。外部 nearest 分配的 r1/t13 在实验 D1 下越过原 Physics 4029；Physics 4849 的下一候选触发原 0.035 rad 保护。有效定位反馈由 3004 增至 3824。Scanner 未到位，50 项任务的完成计数仍为 0。

## 输入与对照

原 M2-A 从实际停车状态进入 A2，在 Physics 4029 拒绝第 3005 条定位候选，得到 3004 个有效反馈，t13 未完成。R3-R2 在独立高构型实验中验证了 D1 写入与撤速响应。本轮检验 D1 在完整扫描任务上的效果，Scanner 为 S0，连杆惯性为 I0。[原 M2-A 结果](../20261122/M3_N50_M2_A_REPRESENTATIVE_NATIVE_B_C_EXECUTION_AND_REVIEW.md) · [R3-R2 真实配对](CR12_HIGH_CONFIGURATION_FRESH_B0_D1_NATIVE_PAIR_EXECUTION_REPORT.md) · [候选参数来源](CR12_MANUFACTURER_DRIVE_INERTIA_CANDIDATE_DESIGN_REPORT.md)

| 对象 | 冻结身份 |
|---|---|
| 版本 | main，HEAD `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`，使用有既有改动的工作树 |
| 原输入 | 旧 prepared.json SHA-256 `64835ec903e1818d98460bd20395c061208bb60d723c7ac9ecc77618cae7392b`。适配前核对 110 个直接文件、32 项资产，全部匹配 |
| R4 输入 | 119 项直接输入、32 项资产；prepared.json SHA-256 `836d73e848c8f0bf8434227ea48d4b2bb3885fac0fdca35c11d3f7de92da4379` |
| 场景与目标 | `layout_b_training_a2_v1`，taskset `5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e`，t13 WORLD goal `79a44bdf56b840c3f48eb2273f0ef5a0a177189fe7d0b91341ef307a170845ca`。完整目标矩阵见 preflight 的 imaging.execution_scanner_world |
| Station / seed | 原 station xyzyaw 为 [−4.96794619044, −0.0752325719, 0.053, 0]，沿用 r1_t13_A2.json 的 endpoint_seed。仅允许 r1/t13 |
| 正式 PD | 各机器人以 baseline 初始化。六轴 Kp [200,4000,2000,200,1000,150]，Kd [20,550,166,12,37,7]，速度上限 0.2 rad/s，限力 [20,60,30,10,10,5] Nm |
| 实验 override | R2 候选文件 SHA-256 `5d76dd32852061fbf3b23ea8845dc559ef3b7d6d66bae84fa74ccbec1fd53f8e`，分类 `EXPERIMENTAL_DRIVE_HYPOTHESIS`，仅 r1 请求 [20,100,48.5,10,10,5] Nm |
| 预算 | H=11520，960 个完整 D12 槽，单请求 16200 s，PLAY 18245 s，owned tree 18975 s，原 fixed-5s 活动范围策略 |

[本次冻结输入](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/preflight/prepared.json) · [原 M2-A 冻结输入](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/prepared.json) · [D1 专用配置](../../../../../../../../scripts/environments/configs/cr12_m3n50_r1_t13_r4_drive_v1.json)

## 改动与 CPU 检查

M2-A 的 contract_from_record 仅在显式 drive_experiment 存在时选择本组合同。原 Runtime 在真实 arm 接管并形成第一个未提交候选后调用实验 writer，随后进入原 dispatch。writer 从各自原生 prim_paths 和 joint_names 解析目标行与六个关节列。D1 走唯一一次显式原生 setter；普通适配器的只读分派和 q/v 提交顺序沿用原实现。原 reviewer 仍流式重放所有源、命令、Camera 和业务记录，R4 接收器在同一遍日志中保留读回、4029 及末次定位证据。[实验 writer](../../../../../../../../scripts/environments/_cr12_r4_d1_representative.py) · [附加审阅](../../../../../../../../scripts/environments/_cr12_r4_d1_review.py)

CPU 测试从原三实例 mounted adapter、真实 A2 接管、Camera 时间绑定和业务 binding 进入，使用底层计数设备和合成停车边界。正常、setter 抛错、写后不匹配共三种情形均通过。另有三项原 M2-A 定向回归通过，原长合成业务链沿用既有证据。测试夹具补齐 Training Layout-B 的 workpiece collision path。测试与冻结均在 App 前完成。生产 USD、URDF、正式 PD、A2 算法、Camera 门限、Resolver、Authority、Reward 与训练代码均无本轮修改。[定向测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_r4_d1_representative.py) · [既有 A2 与 Camera CPU 全链](../20261122/M3_N50_M1_R2_A_FORMAL_A2_CAMERA_TIMING_INTEGRATION_REPORT.md)

## Native 入口

启动前可用空间 91,110,268,928 B，进程检查未发现冲突 Isaac App。原 Windows owned job 监督器使用独立目录，通过 NativeTrainingHost 创建一次场景。运行命令如下。

```powershell
$group = 'logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13'
& C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 scripts/environments/run_cr12_native_bounded_training.py "$group/attempt_01" --representative-preflight "$group/preflight/prepared.json"
```

## 原生限力事务

实测切换位于 Physics 1025，sim_time 8.541667112 s。seq 171258 记录 Arm 已接管；171259 发出写请求；171263 记录三台写前读回；171264 记录底层调用参数；171265 确认 setter 返回；171269 完成三台写后读回。源时钟在整个事务内相同。首次定位候选已在接管时计算，提交仍由原 A2 dispatch 完成。

| 机器人 | 实际 articulation | 由路径匹配的实例行 | 写前 J1–J6（Nm） | 写后 J1–J6（Nm） |
|---|---|---:|---|---|
| r0 | `/World/CR12_0/agv` | 0 | 20, 60, 30, 10, 10, 5 | 20, 60, 30, 10, 10, 5 |
| r1 | `/World/CR12_1/agv` | 0 | 20, 60, 30, 10, 10, 5 | **20, 100, 48.5, 10, 10, 5** |
| r2 | `/World/CR12_2/agv` | 0 | 20, 60, 30, 10, 10, 5 | 20, 60, 30, 10, 10, 5 |

三个独立 ArticulationView 共用同一 SimulationView。r1 使用 float32 的 (1,6) 数组和 uint32 的 (1,) 实例索引；setter 调用和返回各一次。下一 Physics 1026 的三台实际 getter 再次读得上表写后值。厂商实物标定状态为 UNKNOWN。

独立重放识别了 r1 原生 view `0x29eda441510`、共同 SimulationView `0x29eda442440`、joint_1～joint_6 的列号 [0,1,2,3,4,5]。写前 generation=0；setter 返回 None，写后 getter 确认成功。首条 A2 target intent 为 seq 171272、命令 #1，与 seq 171269 的成功读回同一 Physics。Physics 4029 的 seq 725259 再次验证 D1/B0 的三台读数。该处为最后一次独立限力观测；首错时刻没有再次读取限力。事务记录含完整接管 q/dq/root 矩阵、claim_token、goal/capture ID 及 source_ref。[逐事件审阅及读回](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/m2_a_independent_review.json)

## Claim、运输与 A2

Physics 1 的 nearest 原始动作编号为 [50,13,50]；解码、Resolver 胜者及实际分配为 [−1,13,−1]。Authority 创建一个 r1/t13 Claim，claim_token=0。r0/r2 的合法 NO_CLAIM 保留，两台实际 articulation 继续参与源、几何与碰撞检查。有效 binding 一直延续至首错；请求数为 [0,1,0]。Physics 2 建立业务原点并开始运输。r1 共提交并返回 903 条 Carrier 目标，最后一条提交于 Physics 904；完成运输反馈后经过 120 步停车观察，Physics 1025 用实际 root/q/dq 启动原 A2。

独立 reviewer 从本次到站反馈重建原 ActualStartReference，得到 arc_steps=8528、bridge=120、settle=600、pose_steps=9248，Camera 总额度 10088 步。接管时实测 root 平移为 [−4.967944145, −0.075233355, 0.053000391] m。命令保护触发时仍在关节弧段，Camera 和业务时间预算均未耗尽。

| 原命令保护对照 | 历史 M2-A / B0 | 本次 R4 / D1 |
|---|---:|---:|
| Physics / 实际 sim_time | 4029 / 33.575001751 s | 4029 / 33.575001751 s |
| J3 实际 q / dq | 0.426119596 rad / 0.200001955 rad/s | 0.412647963 rad / 0.035971086 rad/s |
| J3 名义关节参考 q / v（同一步，速度按相邻参考差分） | 0.412075972 / 0.037740319 | 0.412075972 / 0.037740319 |
| J3 前一提交的活动 q / v | 0.391020477 / 0.011866093 | 0.395686597 / 0.036710501 |
| J3 下一候选 q | 0.391113995，拒绝前复算 | 0.395992607，候选 #3005 |
| J3 候选与实际位置绝对差 | 0.035005601 rad | 0.016655356 rad |
| Scanner 到 WORLD 目标的位置 / 姿态误差 | 1.473123 m / 0.598411 rad | 1.480024 m / 0.598477 rad |
| 当步结果 | 原保护拒绝 | 后续取得新反馈 |

表中 B0 的候选为拒绝前 float64 复算，D1 为实际生成的 float32 候选。按相同 float64 口径复算，D1 的 J3 间距为 0.016655363 rad，六轴最大间距落在 J4，为 0.023347200 rad。相对同一名义参考，J3 的实际位置偏差由约 14.044 mrad 降至 0.572 mrad。

Physics 4849，sim_time 40.408335441 s，首错为 `COMMAND_REJECTED / PoseCheckError: Accumulated command error exceeds 0.035 rad`。执行阶段为 ARM_POSITIONING，控制器的最后有效目标是 Physics 4848 的 #3824。下一候选 #3825 未提交。最后一次有效反馈对应 #3824，六轴实测如下。

| 轴 | 实测 q（rad） | 实测 dq（rad/s） | 前一成功位置目标（rad） | 前一成功速度目标（rad/s） |
|---|---:|---:|---:|---:|
| J1 | 0.000017704 | −0.001193787 | −0.000293333 | 0.000038005 |
| J2 | 0.529689610 | 0.041180056 | 0.501413226 | 0.032730103 |
| J3 | 0.696301758 | 0.040202476 | 0.673557699 | 0.043745041 |
| J4 | 0.000514933 | 0.000812898 | −0.034475721 | −0.001346916 |
| J5 | −1.222055316 | −0.076010861 | −1.224834323 | −0.078291893 |
| J6 | −0.317307264 | −0.018387666 | −0.317258894 | −0.020284653 |

实际首错只记录保护类别与时钟。对末次源 seq 876442、反馈 seq 876476 和上一成功目标，沿原 DLS、feedforward 与量化前公式离线复算，得到候选 [−0.000293018, 0.501686009, 0.673922318, **−0.034486922**, −1.225486864, −0.317427934] rad。J4 候选减实际为 **−0.035001855 rad**，唯一超过原阈值；同一步 J3 为 −0.022379440 rad。此复算定位了触发轴。驱动、求解器或耦合动力学导致该间距的具体原因仍为 UNKNOWN。[对齐边界与末次候选复算](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/r4_control_and_delivery.json)

末次 Scanner WORLD 平移为 [−3.970174313, −0.225283608, 2.426287889] m，完整旋转和平移保存在 session.last_feedback.scanner。相对任务 WORLD goal 的位置误差为 **1.182108553 m**，姿态误差 **0.468301024 rad**；相对当步运动参考分别为 0.000957675 m 和 0.001074991 rad。PoseMonitor 为 RUNNING，stable_count=0，stable_span=0 s，未进入到位保持。[实际故障与运行结果](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/episode_000/result.json) · [B0 旧边界紧凑复算](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/m2_a_control_boundary_review.json)

## Camera、Authority、Reward 与任务状态

三台 Camera 初始化为 OFF。最后完整 D12 中，r1 请求为 MOVING_OFF，设备已确认 OFF、无待交付数据，request_acquired=false。Camera ON、fresh RGBA、采集后 OFF、数据交付及其 custody 均为 NOT_REACHED；捕获文件与收据均为 0。Authority 的完成数、释放数、Camera/Adapter 退役数均为 0。t13 在最后已发布状态中为任务状态 1，owner=1，其他 49 项 owner=−1，从未选取第二个任务。未发布完成后下一 OPEN。

业务观测覆盖 4847 个 Physics 间隔。结算了 403 个完整 D12，最后一槽为 4826→4838，余下 11 个间隔未结算。403 条 reward 的 ΔCompleted 均为 0，每槽 −0.0004，合计 **−0.1612**；最后槽 terminated=false、truncated=false。无训练更新或 checkpoint。[独立 reward 账本](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/episode_000/nearest_reward.jsonl)

## 后端、成本与关闭

Isaac Sim 4.5 Headless、D3D12，实际 /World/physicsScene 使用 GPU Dynamics、GPU Broadphase、TGS、120 Hz，重力 9.81000042 m/s²。Tensor 为 FrontendNumpy，backend ordinal −1。三台 Physics 参数 admission_problems 均为空。构造耗时 18.56 s，PLAY 4271.94 s，owned job 4315.78 s（71 分 55.78 秒）。完成 4849 个 Physics 步，无 drain。监督器只启动一个子进程、一个 App，强制终止 0 次，重试 0 次。子进程退出码 0，owned job remaining=[]，代表性任务监督器返回 1。

关闭分类为 **CLOSEOUT_PARTIAL / PHYSICAL_STOP=STOP_UNCONFIRMED**。timeline.stop 的 begin 和 return 均有记录。在主清理检查时尚未收到 STOPPED，Camera device release 和 private source exit cleanup 均为 NOT_EXECUTED；App.close 于单调时钟 440413.531 s 开始，随后 440414.546 s 才记录 STOPPED，未观察到 App.close 返回。最终 result 写入已观察到返回。该顺序说明 STOPPED 事件和 owned-tree 退出得到确认，先前资源释放以及 App.close 返回仍缺直接证明。[关闭时序](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/episode_000/entry_trace.jsonl) · [监督器结果](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/owner.json)

## 独立审阅与交接

原 M2-A 独立 reviewer 退出码 0，单遍解码 876,493 行、4,271,261,619 B，耗时 761.44 s。五个审阅器全部 verified，预算交叉绑定与实测写前、写后及两处后续读回均通过。数值重放核对三台机器人 4849 个源边界，r1 有 1023 条运输/停车记录、3824 组 proposal、双 setter 返回、双读回、commit 和 feedback；r0/r2 的 A2 计数均为 0。审阅结论为有效前缀，representative_business_reviewed=false。原始日志封存一次，完整性和语义前缀检查通过；原 writer 对每次文件追加执行 flush、fsync 并关闭文件句柄。独立的最终 writer.close 返回凭据为 UNKNOWN。Journal SHA-256 为 `de53f6a15c16f4621b20c91ff7f649eb4d116d6723002343616274121b326861`。[主 Journal](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/episode_000/probe_trace.jsonl) · [独立审阅](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/m2_a_independent_review.json) · [紧凑复算脚本](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/repro/control_and_delivery.py)

prepared、子进程 pilot 和 episode preflight 的 JSON 值逐项相同；后二者 SHA-256 均为 `d9b0839b2fdb3902dfbd82ee6846a7fffaea8ac42fa5d9ead2297e517757e9c2`。原 110 个直接文件中，仅本轮适配的 representative、multi_robot_runtime、multi_robot_review 三个文件哈希有变。正式资产和任务输入已在启动前逐项验证。旧 M2-A prepared.json 的哈希在交接前复核一致；历史 attempt、Journal、review 和 checkpoint 均保留。Git 暂存、提交、推送计数均为 0，交接时暂存区为空。

**下一步最小建议**：GPT 与用户先独立复核 Physics 4848→4849 的 J4 实测、上一提交和未提交候选，以及同一时刻的 J2/J3 误差。现有紧凑数据足以复核这次拒绝。单任务 Native Complete 仍待验证，本轮到此结束。
