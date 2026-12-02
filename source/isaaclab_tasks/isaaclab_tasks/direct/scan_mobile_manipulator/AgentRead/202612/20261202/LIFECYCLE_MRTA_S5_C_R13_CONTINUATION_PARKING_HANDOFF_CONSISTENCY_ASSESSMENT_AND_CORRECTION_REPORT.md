# S5-C-R13 · 后继运输停车交接一致性调查与修正

2026-12-02 · Lifecycle-aware Dynamic MRTA · Actual M3/N50 · GPT 独立审阅材料

## Part A — Executive Summary

**r1 在原构型上已经完成离站到位窗口，但在运行要求它进入静止等待的那个边界，动态 AGV 的线速度和角速度都超出停车限值。** 原逻辑正确地拒绝了静止等待，却把这次拒绝直接升级为整队首错。此时原离站参考仍能输出受保护的端点保持，原时域还有 960 个 interval。由此确认了一个可以局部修正的交接缺口。

本轮只改了生产模块 `_cr12_multi_robot_runtime.py`。在已到位的后继离站遇到同伴路线拒绝、实际 AGV 尚未取得停车资格时，r1 在同一请求、同一离站段内继续提交新的受检关节保持指令。当前反馈同时满足原停车条件和当前离站到位条件后，才重新读取全队占位并走原发车或等待入口。相同的 post 7871 封存反馈精确复现旧拒绝，并在修正入口保住了原绑定。三次 CPU 控制事务、10 个定向 pytest 用例及两项 R11 历史输入回归支持这项修正。

**分类为「停车交接不一致已复现并完成 CPU 修正，真实稳定、等待与后续发车待 Native 验证」。** R12 已接受的 r2/global9 驶离、2972 包运输、r0/global91 恢复发车和 23.008 秒并行运输维持 NATIVE VERIFIED / CLOSED。两项后继扫描交付、全队 Nearest 和 180 秒推进仍待验证。此次仅做离线与 CPU 验证，停在 GPT 独立审阅点。[R12 验证报告](LIFECYCLE_MRTA_S5_C_R12_NATIVE_EGRESS_AND_SUSTAINED_TASK_PROGRESS_VALIDATION_REPORT.md)

## Part B — Actual Feedback Reconstruction

### 从 global47 交付到 post 7871

读取 R12 attempt_01 的 656 个 Lightweight 分块，逐块核对压缩文件 SHA 与前块引用，最终链头为 `68d748da82a924036bd08760057baeb1312ce4da1b96323efb89d2bec6b96577`。post 7178 的同一边界先结算 #598 的 global47（local10、token 7、fresh 数据及 OFF），随后为 #599 绑定 global93（local6、token 8）并启动离站。至 post 7871 共取到 694 个连续实际源，覆盖 693 个离站 interval。最后完整 D12 是 #655、post 7862，已结算 65.5 业务秒。#656 的 9 个实际 interval 未结算奖励。[R12 Claim](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/claims.csv) · [R12 Complete](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/completion_events.csv) · [逐 post 反馈](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/parking_trace.csv)

| post 7871 的量 | 封存值与来源 |
|---|---|
| 时钟与身份 | Physics post 7871，Native sim time 65.5916700875 s。r1 第 5 次请求，request_index=4，global93 / local6 / token 8。槽为 DEPARTING，控制 session 为 ARM_POSITIONING，segment_kind=DEPARTURE。|
| Carrier / AGV WORLD pose | 两个 link 原点的位置依次为 (−2.586769342, 0.878760874, 0.052999999) m 和 (−2.586770058, 0.878759146, 0.053000450) m。完整 4×4 位姿保存于 stop_reproduction.json。|
| 实际速度 | 同一 post 的 Carrier link WORLD twist 六项均为 0。AGV link WORLD 线速度 (0.000000787, −0.000015315, −0.000118541) m/s，角速度 (0.000039598, 0.000123522, 0.000013509) rad/s。两向量的二范数分别为 **0.000119529 m/s、0.000130415 rad/s**。|
| 六轴实际 q / dq | q (rad) = [−0.000731719, 0.239524752, 0.222670287, −0.006898635, −0.344367415, −0.389155179]。dq (rad/s) = [0.000142173, −0.000396200, 0.000168881, 0.000121748, 0.000107275, −0.000382815]。|
| 实际已提交关节目标 | post 7870 写，7871 读回。q_ref (rad) = [−0.000733021, 0.239524662, 0.222670302, −0.006898731, −0.344367236, −0.389155507]，dq_ref 全零。最大关节位置差 1.30135×10⁻⁶ rad。CPU 对读回记录与末次正式目标核对一致。CSV 的其他逐拍目标由封存离站参考和生产函数重建，7178 段前目标留空。|
| Monitor | 段内 step 693，状态 POSE_REACHED。WORLD Scanner 位置误差 1.74343×10⁻⁶ m、姿态误差 2.31404×10⁻⁶ rad，连续 121 个合格反馈跨 1.000000052 s。最大关节速度 0.00039620 rad/s。|
| 保持、控制事务、相机 | 7178 已把接班样本的 q 锁为运输保持，随后进入离站。7871 还没有通过 resume_transport 重新锁存离站末态。segment_start_command_id=6059，session 的 6752 个 commit 各有反馈，pending 为空，当前无新待发准备命令。global47 已确认 OFF，global93 尚未启动相机 FSM 或 capture。|
| 运输进度 | r1 槽中的 120/120 包来自 global47。global93 提交 0 包。r0/global91 正在 ROUTE，3153/5323 包。r2/global9 已完成 2972/2972 包，处于 ARM_POSITIONING，尚无此项交付。|

旧运行的生产调用链是 `m2_main_service → _begin_route → _check_continuation_route_wait`。用未经改写的实测速度先在修改前调用生产守卫，再用修改后默认严格入口核对，均得到 R12 原文 **Continuation cannot wait on moving base or joint feedback**，类别 `M2_INTEGRATION_NOT_ESTABLISHED`。两项超限均来自 AGV。数据取自 `carrier.link_velocity_w` 与 `body_link_velocity_w[0]`，对应各自 link 原点，比较同一时钟三维线、角速度的二范数，每项须 ≤ 0.0001。关节判定取六轴实际 dq 的最大绝对值 ≤ 0.01。这里没有使用位姿差分、参考速度或 Carrier 命令替代实际 getter。[封存状态、实际目标读回与拒绝](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/stop_reproduction.json) · [原 Native 首错分析](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/stop_evidence.json)

### 速度的时间分布

| 实测窗口 | AGV 线速范围 (m/s) | AGV 角速范围 (rad/s) | 两项均合格 |
|---|---:|---:|---:|
| 7178–7871，全段 | 0.00001819–0.00061498 | 0.00001825–0.00087824 | 125/694 |
| 7179–7631，收拢关节弧 | 0.00001819–0.00061498 | 0.00001825–0.00087824 | 76/453 |
| 7751–7871，已达到离站参考终点的最后 121 个样本 | 0.00006111–0.00012069 | 0.00006357–0.00014990 | 24/121 |
| 7860–7871，最后 12 个样本 | 0.00006954–0.00011953 | 0.00008845–0.00013042 | 2/12，均合格于 7864、7866 |

全段 Carrier 两项速度恒为零。收拢弧最大关节速度 0.85471 rad/s，末段 121 拍最大关节速度降至 0.00047136 rad/s。AGV 相对 7178 的三维位移和转角最大值分别为 2.969 µm、2.844 µrad。观测支持题设 **B，末段在停车阈值附近波动**。收拢过程中振幅范围更大，但现有数据不足以归因为机械臂反力。多次先合格再超限，排除了全程单调衰减或首次在最后一拍出现的解释。7871 是最后一个 Native 样本。[末段速度曲线，仅含 R12 实测](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/parking_trace.png)

### 成功交接对照

表中 post 为首次发生下游事务的 Native 边界。成功项的 monitor 到位时刻由该边界、段内步数及原调用顺序确定，实际速度和关节误差来自该边界的封存源。7871 则有直接保存的 monitor 记录。六行的 Carrier 速度均为零。

| 机 / global | post / 段内 step | AGV 线速 / 角速（分别以 10⁻⁴ m/s、10⁻⁴ rad/s 计） | max abs(dq) rad/s | max abs(q−端点) µrad | 实际结果 |
|---|---:|---:|---:|---:|---|
| r1 / 71 | 2495 / 657 | 0.9194 / 0.8624 | 0.0004531 | 0.775 | 普通发车 |
| r0 / 91 | 3635 / 753 | 0.3664 / 0.7867 | 0.0002770 | 0.417 | 合法等待，4718 恢复普通发车 |
| r2 / 9 | 4507 / 725 | 0.4388 / 0.5352 | 0.0002516 | 2.475 | 同边界取得等待资格，再经 R11 发车 |
| r1 / 69 | 4798 / 680 | 0.6446 / 0.6654 | 0.0002376 | 0.700 | 普通发车 |
| r1 / 47 | 6351 / 685 | 0.7576 / 0.7074 | 0.0004850 | 0.283 | 普通发车，后续完成交付 |
| r1 / 93 | 7871 / 693 | **1.1953 / 1.3042** | 0.0003962 | 1.301 | 静止等待入口拒绝 |

前五次恰好同时满足停车条件。普通发车入口有没有这项要求，单看成功案例无法判断，源码与 Part E 的同速度对照给出了答案。[逐次交接与六轴数组](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/stop_reproduction.json) · [R12 驶离与发车事件](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/egress_events.json)

## Part C — Handoff Contract Assessment

1. 每个实际边界先做连续源时钟与身份、原运动保护、驱动目标读回、安装关系、固定 Station 以及全队实际几何检查。session 只消费自己的相邻反馈。离站 monitor 读取实际 Scanner WORLD 位姿、离站固定目标、当前参考和六轴速度。最终参考期内，位置误差 ≤ 2 mm，角误差 ≤ 0.25°，max abs(dq) ≤ 0.01 rad/s，连续 121 拍、跨度至少 1 秒才到位。它还有原运动守卫及总时域。点到点模式沿用其诊断性 divergence/no-progress 处置。关节端点位置误差是对照量；monitor 没有独立的标量关节位置误差或 AGV 停车门槛。运输包络、Carrier/AGV 状态、pending 与所有权各由相应消费者检查。[离站 monitor](../../../../../../../../scripts/environments/_cr12_demo_reference.py) · [稳定窗口](../../../../../../../../scripts/environments/_cr12_pose_control.py) · [实际源与控制 session](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py)
2. 到位反馈唤起同边界主线程。原流程先用**当前**三机源构建 peer disks，编译普通线路，并做团队 launch 复核。成功才按实际 q 将离站段交给运输。若 planner 判同伴占据起点或终点，或有效路线的 launch 遇到同伴冲突，才尝试进入静止等待。该入口先验停车，再做包络、相位和 latch 提交。7871 的错误发生在这个分支的速度检查，既未提前生成离站交付收据，也未更新新路线。差异来自同一时钟上两项不同物理资格的处置顺序。[调度、等待与提交](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

| 入口 | 实际源、停车、关节与路线合同 | 条件不成立时 |
|---|---|---|
| 普通后继路线，首次从已到位离站段发车 | 当前绑定和交接边界，原 planner 及团队 launch，实际运输构型包络，同源已观察的离站终点，pending/command 清空，按实际 q 锁存并沿用原关节参考。该入口没有独立的 AGV 0.0001 静止等待条件。 | 普通路线若可行，同一残余速度**可以**通过普通发车准入。其他原守卫仍可拒绝。路线/同伴冲突按理由转入等待资格检查。|
| 进入 WAIT_CONTINUATION_ROUTE | 既有交付、绑定及已完成的前项运输、清空控制事务、相机关闭、通过实际源及运输包络；Carrier 和 AGV 各自线角速度都合格，关节速度合格。当前离站实测 q 在此转入 TRANSPORT 后成为 ADMISSION_WAIT 的保持目标。 | 原版 7871 直接首错。修正只给已有合法离站保持的情形延后交接，其他错误走原处置。|
| START_OVERLAP_EGRESS | 先取得上述合法等待、after_departure、相同实际时钟及绑定。仅受理原 planner 的单同伴起点盘拒绝，还须满足原离盘前缀、工件、其他同伴及发车全队几何。 | 拒绝候选便保持等待。目标侧没有新增放行规则。|
| 已在 WAIT，保持与重评 | 每拍仍严格检查停车、实际包络、ADMISSION_WAIT、task 和 Carrier attempts，按锁存关节 q 保持。原 OPEN/D12 及占位输入变化触发同源重评，通过后才切换运输。 | 已进入 WAIT 后再次越速仍会触发原错误。路线尚阻挡而停车合格时继续等待。|

两个 0.0001 源自原 planar RESPONSE_LIMITS 和固定 PARK 的 WORLD link-origin 观测工程合同，量纲是 m/s、rad/s。0.01 rad/s 源自实际到位/保持的六轴速度资格，也被后继静止等待复用。前者适合对 Kinematic Carrier 经 FixedJoint 连接的**动态 AGV**单独证明静止，后者用于证明构型到位后的关节稳定。两者均不产生制动力或生成命令。普通发车另有从当前源生成的安全运输路径，物理上允许入口条件不同，本轮没有将静止等待门槛迁移到所有普通发车。[停车限值](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) · [历史停车观测定义](../../../../../../../../scripts/environments/_cr12_parking_observation_contract.py) · [到位保持](../../../../../../../../scripts/environments/_cr12_single_view_capture.py) · [路线资格](../../../../../../../../scripts/environments/_cr12_route_admission.py)

## Part D — Minimal Correction

生产差异集中在 Slot 及 `_begin_route`、`_wait_continuation_route`、`_blocked_route_candidate`、`_check_continuation_route_wait` 等同模块调用点。每槽一个布尔量记录“此离站已尝试发车，等待交接条件”。该标志只影响已发生路线拒绝的离站，未增加 Actor 动作、业务 phase 或运动身份。[生产修改](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

- **留在原离站段。** 已取得到位反馈的点到点 Native position/velocity 控制，在同源 owner、绑定与 segment 有效，旧运输已完成、无相机事务、命令与反馈计数相等时，才可保留原段。Carrier 须满足原停车条件，AGV 实测 twist 有限，关节速度、实际构型及运输包络须合格。原源检查继续约束固定站、安装、实际运动和接触。AGV 仍然超限期间，停车资格保持为假。
- **保持每拍都有实际控制。** 原 Force Drive 按原离站参考生成本边界的新 q_ref 和 dq_ref。端点参考已到达，dq_ref 为零，目标仍是本次离站的原构型。原调度检查实际、投影和名义全队混合构型，通过后按原 owner 提交两项目标，读回，并在相邻后态 observe。该机器人在 DEPARTING 没有 Carrier proposal。另一台处于 ROUTE 的机器人仍可提交其包。
- **仅在当前反馈上交接。** 延后期间不再编译整条路线。当前边界停车合格且本次离站 monitor 仍给出 POSE_REACHED，才用最新同伴位置重编。如果重新具备普通路线资格，执行原发车；如果仍需等待，调用原 resume_transport 锁存此时的实际 q，再进入原等待并按原规则评估 R11。过去曾到位的 sticky 标志不能替代当前合格记录。没有重建请求、重复消费同一反馈或重发旧 actuator command。
- **预算继续起算。** 7178 的段原点、6059 的命令起点保留。453 拍关节弧、573 拍参考终点、1653 拍离站控制上限。7871 位于第 693 拍，剩余最多 960 拍（8.0 s），原始末边界为 8831；其他原合同可先终止。原 monitor、request、controller、全局业务 interval 和 D12 照常推进。W8 的 owner/release、相机/OFF、交付期限、每侧 2 mm WORLD margin、Carrier 和 Force Drive 参数均沿用原配置。没有为稳定增加固定等待、限值、超时或重试次数。[原时间与命令消费者](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [Native 双目标事务](../../../../../../../../scripts/environments/_cr12_native_position_servo.py)

## Part E — CPU Verification

| 定向检验 | 结果及证据边界 |
|---|---|
| 冻结 7871 | 用 R12 实际 q/dq、AGV/Carrier 位姿及速度，按 URDF FK 重建同伴 link 几何，再走生产 planner，得到 start_blocked，阻挡同伴是 r2。r2 对 r1 起点和目标的膨胀盘间隔分别为 −0.364373 m、−0.456835 m。Lightweight 没有封存这次 planner 拒绝的独立 Native 事件。目标侧重叠是几何量。|
| 两项超限，或只一项合格 | 7871 的源数值按原样输入。7872 的合成源仅线速合格，7873 仅角速合格。连续三次保持均通过生产 prepare、实际/投影/名义几何及双目标事务，CPU 设备端口依次读回命令 7872、7873、7874，分别在相邻边界 observe。测试显式禁止此阶段重新调用整条路线编译。|
| 两项都合格，但路线受阻 | 合成 7874 的 AGV twist 为零，保留原同伴实际几何，原 planner 再得 start_blocked，R11 最终给出 invalid_egress_prefix。r1 进入 WAIT_CONTINUATION_ROUTE，原绑定和请求仍在，候选未发车。r1 Carrier attempts / returns / 上一项已提交计数始终为 2149 / 2149 / 120。|
| 两项合格且路线可行 | 在明确挪开两台同伴的反事实场景，重新规划并通过原 launch，得到 210 包的 ROUTE，初始提交计数为零。此前未被拒绝的普通发车对照使用 7871 同一超限速度，在同一反事实清空场景也取得该路线。两者目标包 SHA 均为 `7229d412e6925979af78390e27c9face71a4abb7ed00681dbe202506da5268a6`。|
| 异常与预算 | 未结算 pending、未提交 command、无效 source、过期反馈、上项运输未完、Carrier 运动、关节超速、非法运输包络均拒绝；实测的较早伸臂构型也被原包络拒绝。已在 WAIT 时越速仍触发原守卫。保留 7178 原点，在原段末边界仍不停车，下一命令触发 Positioning feedback budget exhausted，单独耗尽 request 预算也被拒绝。具备停车速度而当前 monitor 已失去 POSE_REACHED 时不得重编或交接。|
| 持续基座位移 | 独立的合成单向平移以 0.012 m/s、120 Hz 生成实际位置，直接送入生产源检查所用 station_metrics。第 5 拍固定站误差达 0.000500434 m，越过原 0.0005 m 上限；另一个 5 mm 偏移同样拒绝。速度残余若暂未造成可测越界，原离站可有界保持，不能取得静止资格。该对照检验固定站判据，未模拟动力学。|
| R11、首运和同伴 | 历史 CPU 夹具复算 r2/post 4507 的单盘驶离以及条件性 r0/post 4718 的普通发车，二者 ROUTE SHA 与各自 R11 记录一致。原后继“等待→重新编译→发车”测试 1 项，原首运等待/解除/刚性阻挡测试 3 项，新交接测试 6 项，分别通过。新测试在同一次 _dispatch 见到 r0 提交下一包、r2 继续控制、r1 保持且不提交 Carrier。|

数值回放使用真实生产函数和 NumPy 设备替身。三次控制共调用 9 次现有全队几何消费者。r0 下一包沿原 SHA 相同的路线取用，r2 后续名义关节参考按原段索引生成，同伴未来实际位姿固定为夹具输入。只有 7871 及之前的测量属于 R12。明确移动同伴的普通发车对照、所有后续速度与所有测试端的 setter/getter 均属于 CPU 条件实验。[逐次事务及反例](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/correction_verification.json) · [R11 回归身份](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/regressions.json) · [可复用交接测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_departure_wait_handoff.py)

**任务与学习账目。** R12 在 #656 OPEN 的三机 DVM 均为 false，Forced Continue 对应 local [11, 6, 34]。CPU 事务保留 r1 的 owner、任务、token、request、goal/capture identity。修正没有调用 Actor、Claim、Release、failed-pair 或 Complete 写入口。真实运行时每个 interval 照常记时，每完整 D12 按 ΔN_complete − 0.004 × Δτ_seconds 结算，无完成的完整 0.1 s 对应 −0.0004。历史未结算的 9 拍继续保持未结算，没有把合成反馈写入 Authority 或训练数据。[业务封存与绑定](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/handoff_contract.json) · [R12 分配事件](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/allocation_events.csv)

**环境与优化代。** 工作区 HEAD 为 `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`，main 领先 9，index 为空，保留已有工作区差异。对 R12 preflight 的 59 个直接文件逐项复核，只有 runtime 的 SHA 从 `63c860d39561a2cde2480f0793930cee2092af8c9324e6785f8f285d9e4dbc23` 变为 `a28347778ec56202fca6bc98042dae163386cb54ab6273291188d876fbd8a87f`。新 59 文件集合 SHA 为 `51db6f3a5a73987c0fcf018b410613fc5fc717b484beaeee61a323cc78a4cb46`。用 R11 相同文件集比较，新集合 SHA 为 `e10c0b5fa604784d2522c04883f7d9c207312af08059d56ed956d91024913345`。5 项资产及 8 代优化 manifest 与冻结值一致，U8 manifest SHA 为 `6124e5f38a2c5e775e8e3c5ebc5048d03d2d8406b61299df78c8ebe42223520d`。completed_update=8，next_update=9，schedule=24，累计消费 2048 D12，R9 未消费尾段 0。R12 的 655 个非学习槽独立计数。本轮 optimizer.step、checkpoint 发布、Native App 启动及实际 Physics 推进均为 0。[身份核对](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/handoff_contract.json) · [历史优化代与成本](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/operation_cost.json)

从仓库根目录运行以下 CPU 命令。首运历史夹具在独立进程预载 torch，避免旧 NumPy 设备替身的全局导入限制干扰 pytest 收集。历史矩阵未整体重跑。

~~~powershell
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
$repro = 'logs/scan_assignment/20261202_s5_c_r13/repro'
& $py -B "$repro/reconstruct.py"
& $py -B "$repro/verify.py"
& $py -B "$repro/regression.py"
& $py -B "$repro/identity.py"
& $py -B -m pytest -q -p no:cacheprovider source/isaaclab_tasks/test/test_cr12_departure_wait_handoff.py
& $py -B -m pytest -q -p no:cacheprovider source/isaaclab_tasks/test/test_cr12_route_admission.py::test_departure_feedback_wait_then_recompile_and_admit
& $py -B -c "import torch, pytest, sys; sys.exit(pytest.main(['-q','-p','no:cacheprovider','source/isaaclab_tasks/test/test_cr12_spatial_first_route_wait.py']))"
~~~

## Part F — Remaining Native Questions

| 审阅问题 | 本轮回答 |
|---|---|
| 1. 停车交接不一致是否成立？ | 成立。同一真实源通过离站 monitor、在原停车入口精确重现失败。|
| 2. 原 0.0001 阈值是否保持？ | 保持，两种速度单位及各自三维范数均按原定义。关节速度资格仍为 0.01 rad/s。|
| 3. 是否需要新控制器或状态机？ | 此局部修正只需记录已拒绝的离站交接，原 Force Drive、业务相位及控制段足以表达所需动作。|
| 4. 原保持能否复用？ | 在已核对的当前源、几何、控制 owner 和剩余预算内，可通过生产事务继续原端点保持。真实系统在新增路径上的效果待验。|
| 5. 下一次 Native 的条件？ | 已具备提交独立审阅的 CPU 证据。获准后需在独立 attempt 冻结已审阅的新环境身份，按原同场景从初始化执行。|
| 6. 动力学不确定性？ | 可能合格、继续波动、在 WAIT 中再次越限或耗尽现有预算。实际保持期间的几何、关节、位姿、getter 与 W8/主线程开销仍需实测。|
| 7. 路线阻挡怎样解除？ | 依靠同伴自然执行改变占位，由原 planner/R11 在新源上重评。r2 盘覆盖目标的现象及持续时间待测，此轮没有增加接近目标或主动腾位动作。|
| 8. 还有必须先修的阻断吗？ | 目前证据未显示另一个必须先改的生产模块。目标侧占位、合法等待后再超限、r0/r2 最终交付和长时进展均可能影响下一轮结果。|

**开销。** 拒绝前照常编译一次。延后期间仅检查所有权、当前控制反馈、停车范数和既有单机运输包络，复用原 dispatch 的全队几何与驱动提交。三个 CPU 延后入口分别用时 **14.71、15.26、14.42 ms**，计时含该次单机运输几何，未计整队控制事务、初次失败编译和取得资格后的重编。每个持有边界需要原主线程服务，可能增加墙钟开销。CPU 三样本不支持推算 Native 吞吐或 W8 达标。进入合法等待后恢复原 D12 重评节奏。[CPU 计时](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/correction_verification.json)

**如获下一次批准**，保留 R12 驱动和输出，沿用 Actual M3/N50、容量 M10/N300、域 v2、draw 1、历史分配前缀→Nearest、Headless、120 Hz、D12、Lightweight、原 Carrier profile、execution_recovery=None。180 s 是行政评价窗，500 s 是 Episode Horizon。R12 驱动 freeze() 读入 R11 冻结的直接输入 SHA 并调用 verify_inputs，原样运行将拒绝已修改的 runtime。后续应复用评价逻辑，用独立输出命名空间和新的 attempt 身份冻结审核后的文件集、驱动和配置，执行原输入校验，从场景初始化开始。R12 post 7871 仅供回放。[原 R12 评价驱动](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/repro/evaluate.py)

下一次观察应覆盖六件事：实际 AGV 是否取得并维持双速度资格；保持中的真实几何、反馈和命令是否安全；能否实际进入 WAIT；解除阻挡后能否恢复发车；同一期间 r0/r2 是否持续执行并交付；目标侧盘是否继续阻挡。在远端时间窗同时核查两项后继扫描、全队 Nearest 和 180 秒推进。**此次交付止于 GPT 独立审阅。**

### 审阅材料位置

| 材料 | 内容 |
|---|---|
| [parking_trace.csv](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/parking_trace.csv) · [parking_trace.png](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/parking_trace.png) | 694 个连续真实源及末段 121 拍图。|
| [stop_reproduction.json](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/stop_reproduction.json) · [reconstruct.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/repro/reconstruct.py) | 原错误、末次实际读回、离站段、成功对照和链头。|
| [correction_verification.json](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/correction_verification.json) · [verify.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/repro/verify.py) | 封存源反例、合成后续边界、完整控制事务和失败对照。|
| [handoff_contract.json](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/handoff_contract.json) · [identity.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/repro/identity.py) · [regression.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13/repro/regression.py) | 工作区源码、资产、优化代指纹及历史 R11 夹具入口。|

本次报告和可复用 pytest 位于仓库工作区。数值证据、脚本、原始分块、域实例与历史夹具位于本机已忽略的 logs/scan_assignment，普通新 checkout 需要另行取得这些材料。
