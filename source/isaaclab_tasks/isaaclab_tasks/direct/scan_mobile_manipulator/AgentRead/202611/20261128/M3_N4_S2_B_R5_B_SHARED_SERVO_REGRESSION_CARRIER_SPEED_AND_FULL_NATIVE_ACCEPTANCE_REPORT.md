# S2-B-R5-B · 公共伺服回归、Carrier 工作档及 M3/N4 集成验收

**完整 M3/N4 实际启动，验收未通过，交付 0/4、Terminal ACK 0。** A 原短弧回归通过，B 受控运输和停车通过，C 正式候选完成 CPU 筛查。D 从正常初态进入指定首轮运输，r2 为 t3 定位时连续 12 拍越过运动中的位置失跟界，原保护在源 2189 停止本 episode。R4 的 4/4 仍是可恢复正式验收结果。

## 本批输入与计时

批次于北京时间 2026-11-28 约 01:03 开始。R4 是正常初态完成四任务的恢复基线。本批通过独立 surface 输入选择工作档，真实执行仍由现有 mask、Resolver、Authority、控制 owner 与传感器链负责。[R4 验收](../20261127/M3_N4_S2_B_R4_STANDARD_SERVO_RUNTIME_INTEGRATION_AND_NATIVE_ACCEPTANCE_REPORT.md) · [正式候选输入](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r5b_shared_servo_input.json)

| 三机公共执行配置 | 本批取值与来源 |
|---|---|
| Kp，Nm/rad，J1–J6 | 26.084718629749077，240.57827901865772，22.456407025714103，4.081577298760923，15.945169210865568，2.947366632046302 |
| Kd，Nm·s/rad，J1–J6 | 15.669083617937714，40.096379836442956，17.77666116060451，1.6012308502769204，2.657528201810928，0.49122777200771706 |
| 关节驱动 | 从 R8 实际加载回执保存完整配置。IdealPDActuator，单份原生重力补偿后合成限幅 [100, 300, 120, 60, 30, 30] Nm。隐式 stiffness/damping 均为零，控制频率 120 Hz。getter 读回软件请求。实际驱动力矩、实际饱和状态均为 UNKNOWN。 |
| 机械臂 | 工作参考上限 100°/s、加速度 0.7 rad/s²，原生限速 1.92 rad/s、实速保护 2.00 rad/s。A 为复现 R5，沿用其 π/6 rad/s、0.4 rad/s² 的短弧时间律。 |
| Carrier | 平移工作上限 3 m/s，按 ID 取同一 work 档。规划保留 Layout-B 的观测与打包速度余量，有效平移规划上界约 2.98347 m/s。实速保护读取 3 m/s 及既有 getter 分辨率，独立检查 WORLD 相邻位移。5 m/s 的来源为用户提供的自研设计指标。 |
| 起停、转弯 | 每条既有折线边使用同一静止到静止 quintic，时长取平移和最短 yaw 所需时间的较大值，再向上取整至 Physics 拍。沿用局部参考 0.04 m/s²，yaw 0.15 rad/s、0.3 rad/s²；保留原 0.1 m/s² 平移加速度保护。连续参考、float32 包的相邻差分与实际反馈分别计量。上述工作档属于实验选择。 |

[公共伺服配置](../../../../../../../../scripts/environments/configs/cr12_shared_joint_servo_r5b_v1.json) · [按机器人 ID 选择的运动配置](../../../../../../../../scripts/environments/configs/cr12_m3n4_speed_r5b_v1.json) · [R8 实际加载回执](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/launch01/attempt_01/loaded_candidate.json)

### 监督与业务时钟

历史 0.1 m/s 为 Layout-B Carrier 旧工作档。0.1 m/s² 来自原运动模型预算。B 对移动中的 r1 沿用实测响应保护；正式 Runtime 在已有 admission 的执行阶段沿用 R4 的加速度诊断策略，记录超出模型预算的来源，初始被动阶段保留原停止语义。两者均保留真实速度、接触、相邻反馈和几何检查。旧工作档的数值没有厂家标定证据。

R4 关节 0.2 rad/s 用于原生轴速及相邻预测，0.25 rad/s 用于运动速度保护与 PoseMonitor；历史局部配置的 native_joint_rad_s 为 0.8 rad/s。候选显式选择 R8 的原生/预测 1.92 和实速 2.00 rad/s。Scanner 的 0.25° 是姿态精度，与同数值的旧速度阈值单位不同。

| 时钟及起止事件 | 本批用途 |
|---|---|
| 准备至报告的墙钟、owner 启动至进程树退出、PLAY 起点、每次 Claim 至交付 | 阶段、吞吐、资源计划和累计记账。显式 `soft_resource_wall` 在父进程、传给子进程的预算、PLAY 主循环、请求检查和 W8 选择中生效。owned、cumulative、PLAY 的资源硬截止记为 null。 |
| 当前 source/owner/receipt 交接 | 每次正常交接最多 W8。相应初始化、capture、OFF、交付尾段仍可收紧等待。逾期资源时间从候选预算项中移除。 |
| Camera 与业务尾段 | Camera 初始化和 capture 各从本操作起计 60 s，OFF 从本次关闭边界起计 30 s；OFF 后等待以剩余 D12 间隔数 × W8 加 10 s 交付余量计算，实际交付与退役的墙钟保护为 10 s。 |
| 物理、位置与业务步数 | 真实 Physics 间隔约 1/120 s；D12 每 12 个已消费间隔进行一次业务决策，约 0.1 仿真秒。原 2 mm、0.25°、0.01 rad/s、连续 121 样本以及原 PoseMonitor 失跟、无进展检查继续生效。 |
| 故障和关闭 | A 外层从实际 close_started 起单独看护 60 s；运行时按故障源计算关闭期限，预留 5 s。B/D 外层还消费已有 stop_intent 的 monotonic 起点，保留构造、Stage 和进程退出看护。正常关闭停止新增提交并消费末笔。 |

[预算构造与 W8](../../../../../../../../scripts/environments/_cr12_failure_closeout_contract.py) · [定向 CPU 核对](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/C/cpu_contracts.json)

## 正式候选与 CPU 同步筛查

A 运行期间在隔离源码副本中准备 C。A owned-tree 清空后才接入实际路径，并从正式父子入口重建、校验冻结记录，重新执行同步 CPU 回放。源码核对显示，三台机器人的全部阶段复用 R4 原控制 owner 与同一伺服配置，各轴 effort 由各自反馈计算。正式运动从实际 q 和实际基座开始，以现有 Station、endpoint seed 和 IK 确定端点，沿同步 quintic 生成 q 和解析 dq。运输、退役后的 idle 与 D12 等待继续保持各自的关节参考。

| 指定阶段 | Carrier 路长 m | float32 包峰速 m/s | 运动仿真时长 s | 定位弧拍数 |
|---|---:|---:|---:|---:|
| r0 → t0 | 3.873 | 0.3071 | 23.650 | 573 |
| r1 → t2 | 2.408 | 0.2421 | 18.650 | 496 |
| r2 → t3 | 1.894 | 0.2147 | 16.542 | 518 |
| r1 从 t2 离站，再至 t1 | 1.844 | 0.2119 | 16.317 | 离站 447，再定位 425 |

按该表顺序，三个首轮定位弧的离散关节参考峰值分别为 62.0787、53.6727、56.1209°/s；r1 离站和再次定位分别为 48.3325、45.9166°/s。

离线回放在同一 Physics 时序更新三台机器人，保持已退役机器人的物理占位。309 个团队时刻覆盖每 40 拍、阶段端点和路线接合处；未见几何拒绝，采样最小机间间隙约 0.2056 m。另在全部 6433 个时刻逐拍核查三对机器人及 Carrier，最小间隙为 0.20327 m。在理想跟踪、桥接后最早取得稳定窗口、为扫描和 OFF 示意分配三拍的条件下，最后一次示意交付在第 6432 拍。真实扫描和稳定耗时须由 Native 判定。[同步回放和逐路段打包指标](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/C/schedule.json)

每个正式定位段分别计关节弧、120 拍 WORLD 桥接和桥接后 1080 拍执行余量。显式 PD 的 q 在弧终点固定，桥接期间 dq_ref 为零。原 WORLD 目标与桥接计数继续决定正式 monitor 何时开始累计到达窗口。R8 的局部同参考记录在关节弧结束后第 492 个保持区间首次合格，第 847 个区间才完成连续窗口。正式窗口从桥接结束后累计；原桥接后 600 拍仅覆盖弧后 720 拍。本批给弧后共 1200 拍，同时保留动态失跟与无进展的原判据，因此设置余量本身不能保证到达。按 r1 关键路径的三次机械臂动作和两次请求估算，6432 + 3 × (1080 − 120) + 2 × 852 = 11016 拍。冻结 H = 12000，按原 D12 语义对应 1000 个决策块。此估算仅用于选择观察范围。

## A · 原 R5 短弧回归通过

R5 原始 Journal 有 1270 笔已发 q/dq/ddq 参考，这部分已逐值核对。首源及原运行封口以后的固定终点按原归档生成器复算，完整冻结 1703 行。两次实验复用同一参考；本次从第一笔保持即使用 R8 公共伺服，原生及软件速度限制也选 R8。STOPPED 初始化后未在 PLAY 中重置。源 241 进入运动，实测 r1 的 q 为 [−0.00436, 0.95707, 0.89066, −0.03414, −1.37865, −1.55751] rad；dq 为 [0.00175, 0.00139, −0.00572, −0.00542, 0.00211, 0.00333] rad/s；Carrier WORLD 平移为 [−2.520747, 0.874992, 0.053000] m。完整精度与基座姿态见审阅 frames 中的源 241。

| 短弧实测 | 结果 |
|---|---|
| 运动 | 502 间隔，4.18333 仿真秒。J6 参考峰值 29.9674°/s，实测峰值 29.9107°/s（源 494）。 |
| 首次合格与建立窗口 | 弧后第 404 个间隔首次合格；第 524 个间隔、源 1267 完成 121 样本窗口。从运动入口起 8.5500 仿真秒。历史 R5 的对应值为 528 个保持区间、8.5833 仿真秒；4 拍差异仅作本次回归对照。 |
| 末笔及运输 | Scanner 误差 0.9103 mm、0.0822°，最大关节速度 0.000389 rad/s；末源以原 TRANSPORT_JOINT_HOLD 合同独立复算通过。 |
| 独立核验 | 三机 3798 写入、3798 次下一拍反馈；实际几何 1267 次，nominal、predicted 和相邻实测各 1266 次。软件请求裁剪计数 0；该计数仅作记录。 |
| 收尾 | Timeline.stop 已调用并返回，观察到 STOPPED。三台 Camera release 均完整返回，source cleanup 已观察，private source 清理返回。App.close 已调用，Python 返回未观察；进程退出码 0，owned-tree 为空，未强制终止。App 墙钟 1719.03 s。 |

[A 冻结输入与原始参考核对](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/A/launch01/cpu.json) · [A 单遍数值审阅](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/A/launch01/attempt_01/motion_review.json) · [末源运输包络](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/A/launch01/terminal_transport.json)

## 入口与证据复现

工作目录为工程根；解释器为 `C:/isaacenvs/isaac45_harl/python.exe`，参数为 `-B -X utf8 -u`，`PYTHONPATH` 为 `scripts/environments;source/isaaclab;source/isaaclab_tasks`。下表记录本批入口使用的脚本参数。各 attempt 保存实际子进程输入和 owner 回执。

| 操作 | 脚本及参数（相对 scripts/environments/） |
|---|---|
| A 冻结、启动 | `supervise_cr12_speed_regression.py prepare launch01`、`supervise_cr12_speed_regression.py launch launch01` |
| B 冻结 | `supervise_cr12_work_carrier.py prepare launch01 --source logs/scan_assignment/s2_b_r5_speed_integration/A/launch01/attempt_01` |
| B 启动 | `supervise_cr12_work_carrier.py launch launch01` |
| 局部独立审阅 | `review_cr12_bounded_motion.py --attempt <对应阶段的 attempt_01 目录>` |
| C 配置与同步回放 | `check_cr12_speed_integration.py`、`prepare_cr12_speed_schedule.py` |
| D 正常初态、指定分配，HAPPO 更新为零 | `run_cr12_native_bounded_training.py logs/scan_assignment/s2_b_r5_speed_integration/D/launch01/attempt_01 --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r5b_shared_servo_input.json --surface-horizon 12000 --surface-request-wall-s 28800 --surface-owned-wall-s 46800` |

CPU 准备中修正了两处数据接口。旧行政预算测试的合成 preflight/entry 漏填 candidate，补齐身份后原三项测试通过。B 的 CPU 占位预检最初把反序列化的嵌套 list 传给需要 ndarray 的边界框运算，改为按原 WORLD 矩阵恢复数组后，同一几何及路线通过。两项均发生于 CPU，未消耗 Native 复测。正式伺服与标准关节伺服原有两个测试也通过。

## B · 局部运输的冻结条件

A 在首次稳定窗口直接 seal 并关闭原 owner。为沿用这一入口和既有平面路线编译器，B 使用独立 App，在 STOPPED 写入 A 末源三机的实测关节位置、速度及位姿，基座速度按受控初始化处理。两次 App 之间没有物理连续性。r1 的非零持姿目标为 [−0.000733, 0.239525, 0.222670, −0.006899, −0.344367, −0.389156] rad。启动前从 A 末源编译 t2 → t1 的既有直达段，通行长度 1.844285 m、最短 yaw 转角 30.0221°。r0、r2 的实测占位圆半径分别为 1.5521、1.6100 m；50 处运输几何检查的最小机间间隙为 0.3987 m，机械臂运输包络最小活动余量为 0.07544 m。

按 1958 个运动间隔、1961 个目标包编译，预计运动 16.3167 仿真秒。平移及角速度的 float32 差分峰值为 0.21193 m/s、0.06021 rad/s，加速度峰值为 0.04134 m/s²、0.01171 rad/s²。计入 8 m 坐标域打包误差的平移加速度上界为 0.08757 m/s²。Native 先保持 24 拍，再从本 App 的实际源和占位重新编译；路段终点有两个相同目标包，之后观察 120 个不发新 Carrier 包的间隔，检查原 Station、根部跟踪、挂载传播和停后漂移。运输期间维持关节持姿，Scanner 随基座运动。[B 路线、预计峰值及逐段几何](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/B/launch01/cpu.json)

### B · 起停和持姿实测通过

独立审阅覆盖 2106 个实测源，三机 6315 笔 effort 全部配到下一拍；1961 个 Carrier 目标包均有返回。实测、标称、预测及相邻实测几何检查分别为 2106、2105、2105、2105 次，未见路线违约，禁触力峰值 0 N。r1 移动期间最大单轴持姿误差 0.008834 rad；三机软件 effort 裁剪轴次 0。

| 运输峰值，WORLD | 平移速度 m/s | 转速 rad/s | 平移加速度 m/s² | 角加速度 rad/s² |
|---|---:|---:|---:|---:|
| 源 25 重新编译的 float32 参考包 | 0.21193 | 0.06021 | 0.04134 | 0.01191 |
| 实测 Carrier | 0.21193 | 0.06021 | 0.04134 | 0.01202 |
| 实测 root / AGV | 0.21239 | 0.06021 | 0.06591 | 0.05357 |

速度取原生 WORLD twist，加速度以相邻 Physics 仿真时间差分。Carrier 实际起终点位移 1.844289 m；包括首包及重复停车包在内，路线消费 16.34167 仿真秒。源 1986 停车，到源 2106 满 120 个无新增指令间隔，逐源复算原 Station 合同通过。该窗口的 Carrier 平移、转角漂移均为零，AGV 最大平移漂移约 1.03 µm，Station 最大位置误差约 1.53 µm。路线上实际验证到的 Carrier 峰速为 0.21193 m/s，3 m/s 仍是配置上限。R4 同一 t2→t1 运输的实测 AGV 路长 1.844303 m、消费 41.45834 仿真秒、实测峰速 0.08396 m/s；本次是独立 App 受控起点，未复现 R4 前序扫描和离站。这个对照仅覆盖运输段。[B 逐源审阅](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/B/launch01/attempt_01/motion_review.json) · [B 起停与 Station 复算](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/B/launch01/actual_transport.json) · [R4 路段证据](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/s2_natural_independent_review.json)

B 的 Timeline.stop 调用并返回，观察到 STOPPED；三台 Camera release 返回，source cleanup 已观察，private/source exit cleanup 返回。App.close 已调用，Python 返回未观察；子进程退出码 0，owned-tree 无残留且未强制终止。App 墙钟 3212.45 s。

## D · 完整流程实际启动，首轮定位失跟

D 使用独立 App、R4 正常初态和冻结的指定分配。实际 policy_source 为 EXTERNAL_INITIAL_ASSIGNMENT_INTEGRATION，on_policy 为 false。一个 Claim 批次建立三份绑定，baseline_calls 为 0。故障时三份绑定仍对应 r0/t0、r1/t2、r2/t3。

| 绑定 | 本次实际进展 | 扫描、交付及退役 |
|---|---|---|
| r0/t0 | 在首轮运输内停止；2187 个 Carrier 提交均已返回。 | 均未到达 |
| r1/t2 | 在首轮运输内停止；2187 个 Carrier 提交均已返回。 | 均未到达 |
| r2/t3 | 1988 个 Carrier 提交均已返回，随后 120 个观察间隔；源 2110 开始定位，已取得 79 笔定位反馈。 | 定位首错，未建立正式稳定窗口 |
| r1/t1 | t2 尚未完成，后继 OPEN、非零离站、第二段运输和再定位均未发生。 | 均未到达 |

第 2189 个 Physics post、18.2416676 仿真秒，原 PoseMonitor 报 DIVERGENCE。r2 是当时唯一运行定位 monitor 的机器人。以 arm_positioning_feedback 中实际 Scanner WORLD 姿态和该步任务参考逐拍重算，源 2177 的位置误差为 29.372 mm，源 2178 为 30.441 mm，源 2189 达 43.268 mm、3.020°，关节最大实速 0.32266 rad/s。连续 12 拍均超过运动中的 30 mm 位置界；首错发生在关节弧内，尚未到终点保持。运行中目标姿态的 5° 失跟界、终点 2 mm/0.25° 精度与关节速度保护分别计量。数据支持运动参考跟踪失败，无法据此唯一判定实际驱动力矩或动力学原因。[逐拍首错复算](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/D/launch01/attempt_01/divergence_review.json)

完整场景共发起 1 个 episode，实际 Physics 2189/2189、pending 0；其中 2 拍初始化、2187 拍 measurement。业务层已消费 2186 个间隔，182 个完整 D12 已结算（2184 间隔、18.2 仿真秒）。每个已结算块的完成增量为 0，按原式 ΔCompleted − 0.004 × Δt 得奖励合计 −0.0728。独立扫描文件 0、正常 OFF 0、Authority Complete 0、交付 0、Camera/Adapter 退役均 0、Terminal ACK 0。R4 的四任务完成时间为 225.9 业务仿真秒，2259 个 D12、奖励 3.0964；当前前缀不能用于比较任务完成用时或策略表现。

D 的 Timeline.stop 调用并返回，随后记录 STOPPED 和 source STOPPED cleanup。检查显式 Camera release 和 private/source exit cleanup 资格时，原主线程尚未观察到 STOPPED 回调返回，因此 Camera release 记录 NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE，private/source exit cleanup 记录 NOT_EXECUTED。最终 App.close 有调用，Python 返回 NOT_OBSERVED；App 子进程退出码 0，owned-tree 无残留、无强杀。外层验收命令退出码 1 对应本次业务失败。[故障封口](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/D/launch01/attempt_01/episode_000/result.json) · [进程树回执](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/D/launch01/attempt_01/owner.json)

### D · 独立审阅结果

完整 Journal 共 1,609,768,390 字节、411232 行，规范消费者从头到尾解码一次，耗时 1261.67 s。RAW_PREFIX = PASS，INDEPENDENT_SEMANTICS = PREFIX_ONLY，PHYSICAL_STOP = STOP_UNCONFIRMED。父子预算一致，handoff、原生来源、控制数值、业务与传感器消费者在已发生范围内核验通过，审阅错误为空。四份扫描均未生成，能够重开的原件为 0。外部的实际文件计数、奖励账本和故障时的三份绑定与该结论相符。

三台机器人的命名轴、同一公开增益、原生 getter、PD 加一次重力补偿后的软件 effort、owner 和下一拍反馈均已复算。每台 2188 写入和 2188 反馈，合计 **6564/6564**，无部分写入或待提交命令。2189 次实际几何，以及 nominal、predicted、相邻实测各 2188 次均已核对，软件裁剪轴次为零。实际驱动力矩和实际饱和状态仍为 UNKNOWN。故障后未新增控制以补配对；正式正常终态封口未到达。

| D 首轮实测前缀峰值 | 已发 Carrier 包 m/s | Carrier WORLD m/s | root WORLD m/s | 已发关节参考 °/s | 实测关节 °/s |
|---|---:|---:|---:|---:|---:|
| r0/t0 | 0.30706 | 0.30706 | 0.30730 | 0 | 5.991 |
| r1/t2 | 0.24209 | 0.24209 | 0.24270 | 0 | 5.984 |
| r2/t3 | 0.21472 | 0.21472 | 0.21507 | 15.001 | 18.487 |

前三条路线在 R4 的实测速度诊断峰值依次为 0.08372、0.08411、0.08381 m/s，D 中的 r0/r1 路线在首错时仍未走完。r2 的完整 518 拍关节弧在 CPU 的参考峰值为 56.12°/s，本次只提交至第 79 拍。100°/s 机械臂和 3 m/s Carrier 的全档能力均未取得本批实测覆盖。[完整 Journal 单遍审阅](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/D/launch01/attempt_01/s2_natural_independent_review.json) · [实际控制、生命周期及关闭摘要](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/D/launch01/attempt_01/batch_acceptance.json)

## 批次账本与停止点

| 阶段 | App 起止，北京时间 | owned 墙钟 | 独立审阅回执，北京时间 |
|---|---|---:|---|
| A，launch01/attempt_01 | 01:08:43–01:37:22 | 1719.03 s | 01:59:30 |
| B，launch01/attempt_01 | 02:00:21–02:53:53 | 3212.45 s | 03:40:17 |
| C，纯 CPU | A 期间隔离准备，01:57:02 保存同步回放；02:49:17 冻结最终审阅源码身份 | 0 个 App | C 与 D 的 150 个直接输入和 32 个资产哈希完全一致 |
| D，launch01/attempt_01 | 02:54:28–03:32:34 | 2285.34 s | 03:53:36 |

本批从 01:02:59 计入准备、工程修复、Native、独立审阅、报告与索引。三个 App 串行，owned 墙钟合计 7216.83 s；B 的 CPU 审阅与 D 部分重叠。日历累计约 **2 小时 52 分**，准确记账截点见账本。有效 Native 实验 3（A、B 两个局部实验，D 一个正式场景首错 episode），工程 Native 复测 0。全部子进程退出码 0，三个 owned-tree 均为空。本批保留独立工作档供复现；R4 继续作为已通过四任务的正式默认入口。[累计账本](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/app_ledger.json)

`TRAINING_NOT_STARTED` · `TEN_ROBOT_NATIVE_NOT_STARTED` · `NO_AUTOMATIC_FOLLOWUP_JOB`
