# S5-C-R14 · Native 停车交接与持续任务推进验证

2026-12-02 · Lifecycle-aware Dynamic MRTA · GPT 独立审阅材料

**R13 原离站保持及合法 WAIT 交接已取得 Native 证据，已进入 WAIT 的停车守卫再次触发。** 本次结算 **656 个完整 D12、65.6 业务秒、9 次 Claim、6 次 Authority Complete**。r1/global93 在 WAIT 中实际执行了 1 个 Physics interval，首个完整 WAIT D12 未观察到。

## A · 启动前已有研究与实际反馈链

本机安装的 Isaac Sim 为 4.5.0.0，Isaac Lab extension 与 Python 包均为 0.36.23。R12 实际 /World/physicsScene 的 solverType 读回 TGS，存档 articulation 属性为位置/速度迭代 8/2。R13 CPU 修正只改变离站交接。R14 本次 Native 重新读回以下 USD 属性。内部 PhysX kernel 状态与精确 SDK 构建号缺少直接证据。

- `/World/physicsScene` 的 `physxScene:solverType` = `TGS`。
- `/World/CR12_0/agv` 的 `physxArticulation:solverPositionIterationCount` = `8`、`physxArticulation:solverVelocityIterationCount` = `2`。

历史 CR12 诊断比较了关节 q/dq 与相邻位姿，曾在其他控制和设备条件下核验 TGS。identifiable translation 另行验证 Carrier/AGV 的实际移动与安装传播。当前生产端在同一 post 捕获 native link pose、COM twist 和局部质心，用 v_link = v_COM − ω × (R c) 换至同一 link 原点，角速度保留 WORLD 表达。Carrier 有自己的刚体源。相邻 post 与时间、根/车体一致性按原合同检查。未发现足以要求修改 getter、时钟或控制的错误。[历史关节与 solver 诊断](../../202609/20260930/CR12_STATE_CONSISTENCY_AND_SOLVER_DIAGNOSIS_REPORT.md) · [实测平移与安装复核](../../202610/20261020/CR12_MOUNTED_IDENTIFIABLE_TRANSLATION_IMPLEMENTATION_AND_RUNTIME_REPORT.md) · [WORLD 源及差分实现](../../../../../../../../scripts/environments/_cr12_mobile_native.py)

两则 NVIDIA 论坛原帖记录了其他机构的关节静止速度偏置或与差分不一致。Isaac Lab #1493 讨论 TGS 下的关节读数。PhysX 5.8 文档对受重力的受驱棱柱关节给出外力与 drive 子步时序的解释。这些是已有比较和模型线索，当前固定安装的动态 AGV 的具体偏差成因仍未知。[静止 DOF 案例](https://forums.developer.nvidia.com/t/dof-velocity-offset-at-rest/205799) · [DOF 状态对照](https://forums.developer.nvidia.com/t/inaccuracy-of-dof-state-readings/197373) · [Isaac Lab #1493](https://github.com/isaac-sim/IsaacLab/issues/1493) · [PhysX TGS 稳态说明](https://nvidia-omniverse.github.io/PhysX/physx/5.8.0/docs/Simulation.html#tgs-steady-state-velocity-and-position-discrepancy)

## B · 运行身份与合法分配

独立 attempt_01 从真实初始化开始。E1、M3/N50、容量 M10/N300、域 v2 draw 1、104 条静态许可边、Headless、Lightweight、真实相机与扫描、120 Hz、12 interval/D12。1800 D12 是行政窗，H=60000 interval（500 s），execution_recovery=None。原 R13 的 59 文件集合 SHA 为 `51db6f3a5a73987c0fcf018b410613fc5fc717b484beaeee61a323cc78a4cb46`。新增实验驱动与只读目标观测后冻结 61 个直接输入和 5 项资产，父子进程均执行 verify_inputs。HEAD `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`。[实际冻结输入](../../../../../../../../logs/scan_assignment/s5_c_r14_parking_progress_m3n50/attempt_01/preflight.json) · [评价驱动](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/repro/evaluate.py)

Pool SHA `0063670a184d2f6fe26b9f0d403bc433893f9e659d2f2c2ece4a32a9482fa780`。Taskset SHA `61cfda2538eb173b420827574e81302a810118d4b69d0cc5f980968367f68345`，execution SHA `9122f1be76dff61584568ea756908bfa88e1403ed248d6150c374eaa6430a212`。

策略规定每台机器人完成自身前缀后独立转入 Nearest。本次 r1 在 post 5666 和 7178 的合法 OPEN 自然选择 global47 和 global93。实际 Claim 顺序（robot/global）为 r2/112、r0/138、r1/62、r1/71、r0/91、r2/9、r1/69、r1/47、r1/93。截至 #650 的定期进度收据中 divergence 为空。封存流含 657 次 OPEN（含最后未结算块），其中 9 次有决策测量，记录了 0 项 divergence。[Claim](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/claims.csv) · [分配机会](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/allocation_events.csv)

## C · R13 真实停车交接

r1/global93 离站 monitor 首次观测到 POSE_REACHED 于 post **7871**。首次路线受阻后留在原离站段于 **7871**。合法 WAIT 的入场 post 为 **7880**。实际恢复发车 post 为 **未观察到**。
Scanner 到位 monitor 实际累积 121 个稳定样本，位置/角误差 1.743427e-06 m / 2.3140397e-06 rad。同一末窗内有 24 个样本同时满足底座两项速度限值。post 7871–7879 保留原请求、段起点和端点参考。
离站从 post 7178 起算，reference 共 573 拍。到 post 7880 已用 702 拍，定位段预算 1653 拍，余 951 拍。原普通请求上限为 2494 拍，余 1792 拍。[原限额计算](../../../../../../../../scripts/environments/_cr12_reselected_control.py)

入场绑定 local 6、token 8。当拍 commits/feedback_count=6761/6761，pending=False，Carrier attempts/returns=2149/2149。新段 ADMISSION_WAIT 实测锁存 q = [-0.000732139335013926, 0.2395247220993042, 0.22267022728919983, -0.006898705847561359, -0.344367116689682, -0.3891553282737732] rad。
原离站 q_ref=[-0.0007330207154154778, 0.23952466249465942, 0.2226703017950058, -0.006898730527609587, -0.34436723589897156, -0.3891555070877075] rad，dq_ref=[0.0, -0.0, -0.0, 0.0, 0.0, 0.0] rad/s。新锁存与旧参考的最大轴差 8.813804e-07 rad。
目标附近 native_position_commit / native_position_feedback 独立旁路分别记录 13 / 13 条。实际、相邻源重建、投影和名义的生产团队检查记录 52 次，状态 {'PASS': 52}。旁路诊断错误 0 条。[Native 目标交接观察](../../../../../../../../logs/scan_assignment/s5_c_r14_parking_progress_m3n50/attempt_01/parking_handoff.jsonl) · [原守卫与源收据](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/handoff.json)

目标附近已评估组合的最小跨机轴向间隙 0.496873 m，含 Carrier 的对应间隙 1.217279 m。空间余量的覆盖范围以逐次检查的输入 post 为准。

首错 post 7881 的同拍几何检查覆盖 27 组实际与名义混合构型，r1 局部检查结果为 PASS / PASS / PASS。该拍的最小跨机轴向间隙为 0.496874 m，含 Carrier 为 1.217280 m。此为采样构型检查，连续扫掠空间未测。

旁路窗口内 13/13 组连续 source→feedback 同时对齐 command_id、owner、六轴 position/velocity 双 setter 与两个实际 getter。
入场命令 id 7881 由 r1/token 8 持有，post 7880 写入锁存 q 和零关节目标速度，post 7881 实测 getter 对齐。
首错采样仍为同一 owner 与绑定，pending=否、source_valid=是，commits/feedback=6762/6762。从入场至首错，r1 Carrier 的 attempts/returns 为 2149/2149 → 2149/2149。原运输计数来自上一任务，global93 得到的 Carrier 新包为零。

post 7880 的路线重评给出 start_blocked、egress_not_established。原生阻挡者为 [2]。本次可选驶离前缀的实际验证原因为 invalid_egress_prefix（no_exit_from_start_disk）。post 7871 首次延后由原控制分支和同拍 deferred 转换共同识别，该拍没有独立的等待入场事件。[驶离候选及重评原始结果](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/egress_events.json)

## D · 原始速度、位姿差分与驻留

下表对齐同一 AGV link 原点与真实 Δt。FD 线速取相邻位置差，角速取 WORLD 的 log(R当前 R前ᵀ)/Δt。每格为 min / median / max，速度分别以 µm/s、µrad/s 计。Station 为上一实际运输站，安装变化相对本次离站入口。FD 只用于分析。

| 实际区间 | post / 样本数 | 原始线速 | 原始角速 | FD 线速 | FD 角速 | 停车合格 |
|---|---|---|---|---|---|---|
| 到位前末窗 | [7751, 7871], 121 | 61.11 / 105.37 / 120.69 | 63.57 / 114.24 / 149.90 | 7.15 / 29.49 / 67.86 | 0.00 / 0.00 / 0.00 | 24 |
| 延后离站 | [7872, 7880], 9 | 82.49 / 111.99 / 118.96 | 78.86 / 100.06 / 146.18 | 10.12 / 35.76 / 59.41 | 0.00 / 0.00 / 0.00 | 1 |
| 已在 WAIT 的末态 | [7881, 7881], 1 | 108.91 / 108.91 / 108.91 | 95.16 / 95.16 / 95.16 | 61.11 / 61.11 / 61.11 | 0.00 / 0.00 / 0.00 | 0 |

失格 post 7881：原始 WORLD twist [6.567561279178144e-07, -2.0272634096224135e-05, -0.00010700223260307258, 4.531263039098121e-05, 8.277645974885672e-05, 1.22422534332145e-05]，对应 FD [5.7220456000095666e-05, 0.0, -2.1457671000035874e-05, 0.0, 0.0, 0.0]。Carrier 的线/角速 0/0，max abs(dq)=0.00030927945 rad/s。原站误差 0.973 µm / 0.516 µrad，Carrier↔AGV 原点误差 1.810 µm / 0.511 µrad。
该拍原始线速超过限值 8.91%，主要分量为 WORLD −Z。原始角速和关节速度均在限内。唯一 WAIT interval 的实际平移为 (0.477, 0.000, -0.179) µm，合长 0.509 µm，相邻记录的有效旋转为 0.000 µrad。该拍记录了瞬时速度失格及亚微米位移。只有一拍，无法判定随后会持续漂移或自行恢复。


到位 post 7871，AGV 原始线速/角速 119.529 µm/s、130.415 µrad/s，相邻位姿差分 29.491 µm/s、0.000 µrad/s。相对原离站入口的安装变化为 2.227 µm、1.272 µrad。

入场 post 7880，AGV 原始线速/角速 82.490 µm/s、78.863 µrad/s，相邻位姿差分 25.789 µm/s、0.000 µrad/s。相对原离站入口的安装变化为 2.256 µm、1.272 µrad。

WAIT 首错 post 7881，AGV 原始线速/角速 108.908 µm/s、95.158 µrad/s，相邻位姿差分 61.111 µm/s、0.000 µrad/s。相对原离站入口的安装变化为 2.575 µm、1.272 µrad。

三维停车限值仍为 0.0001 m/s、0.0001 rad/s，静止关节限值为 0.01 rad/s。一次速度失格本身不能确定持续运动、几何失稳或求解器内部因果。逐 post 轨迹同时保留世界姿态、方向、固定站和安装量。[实际 post 及相邻差分](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/parking_trace.csv)

## E · 等待、发车及任务交付

目标 WAIT 实际覆盖 1 interval（0.008333 s）。首个完整 WAIT D12 未取得。实际交付 global IDs 为 [62, 138, 112, 71, 69, 47]。

- r0/global91：发车 4718，运输目标 5323 包，到站 未观察到，Authority Complete 未观察到。
- r2/global9：发车 4507，运输目标 2972 包，到站 7479，Authority Complete 未观察到。
- r1/global93：发车 未观察到，运输目标 — 包，到站 未观察到，Authority Complete 未观察到。

| 机 | Claim / Complete | 有效 OPEN / Nearest | 工作 s | 运输 s | 定位 s | 离站 s | 路线等待 s |
|---|---|---|---|---|---|---|---|
| r0 | 2 / 1 | 3 / 0 | 56.475 | 42.317 | 6.808 | 6.275 | 9.025 |
| r1 | 5 / 4 | 7 / 2 | 65.400 | 17.900 | 23.608 | 22.650 | 0.000 |
| r2 | 2 / 1 | 2 / 0 | 65.600 | 48.683 | 9.842 | 6.042 | 0.000 |

| 分配阶段 | 完整 D12 | 有效分配行 | Nearest 行 | Complete |
|---|---|---:|---:|---:|
| controlled | 1–472 | 10 | 0 | 5 |
| mixed | 473–656 | 2 | 2 | 1 |

最长连续无分配选择 150 D12。最后 Native slot 状态为 r0 ROUTE、r1 WAIT_CONTINUATION_ROUTE、r2 ARM。

- r0/global91 的绑定等待始于 3635，重评记录 {'start_blocked': 91, 'concurrent_route_aabb': 1}，恢复发车 post 4718，持续 9.025000 s。
- r2/global9 的绑定等待始于 4507，重评记录 {'start_blocked': 1}，恢复发车 post 4507，持续 0.000000 s。
- r1/global93 的绑定等待始于 7880，重评记录 {'start_blocked': 1, 'egress_not_established': 1}，恢复发车 post 未观察到，持续 0.008333 s。

上述次数按原生等待流水的 reason 统计，同一来源的重评可能重复。[等待与实际重评](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/waiting_summary.json) · [逐机时间](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/per_robot.csv) · [相机与交付流水](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/delivery.json)

r0/global91 在封存时已提交/完成 3163/3163 个运输包，仍在路上。r2/global9 已到站并进入定位，尚无本任务扫描交付。r1/global93 最后一次路线检查在入场拍记录 r2 的起步盘阻挡。只有 r1 获得过自由 Nearest 决策。当前窗没有全队 Nearest 或原生 goal_blocked 等待记录。该截断窗不足以判断目标阻挡能否自然解除或最终会否形成长期互阻。逐机表覆盖完整 D12，r1 的最后一拍 WAIT 单列在表外。

## F · 同窗进度、计算成本与资源

- 与 R9 取共同 656 D12。R9/R14 完成 5/6，归一化完成进度 AUC 0.053567/0.055335。
- 与 R12 取共同 655 D12。R12/R14 完成 6/6，归一化完成进度 AUC 0.055237/0.055237。

R14 结算窗归一化 AUC 为 0.055335，以阶梯完成数的时间积分除以 50×已结算秒数。完成奖励与时间成本的合计为 5.737600。R9 是连续 HAPPO，R12/R14 是前缀→Nearest，执行源身份有差异。本比较只描述共同窗口的实际结果。[共同窗口](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/common_windows.json)

监督树墙钟 7442.625 s，App 构造 13.625 s。317.31 D12/h、2.90 Complete/h。RESOURCE_ESTIMATES_ONLY，W8 沿用 8 s active scope。fresh 相机数据 6 次，ON→data 1.5357–2.9019 s。确认 OFF 6 次，request→confirm 0.0010–0.0019 s。采样 247 次，进程树 RSS 峰值 5.94 GiB，整板显存峰值 4240 MiB，最少系统可用 7.25 GiB。资源是离散采样，整板显存包含其他使用者。[资源与操作成本](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/operation_cost.json)

## G · 停止及关闭证据

封存的最后一次 W8 等待起点为单调时钟 1195869.328 s，该次有效 timeout 8.0 s，deadline 1195877.328 s。首错单调时钟 1195870.031 s。

最后完整 D12 #656 的 post 为 7874，terminal=False。停止源 post 7881，差 7 个 interval 不计入完整 D12 奖励。首错类别 M2_INTEGRATION_NOT_ESTABLISHED，位置 sequential_legacy_callback，原文 `Continuation cannot wait on moving base or joint feedback`。监督记录 app_commands=1，exit_code=0，forced=False。
请求/返回 simulation_stop=True/True，STOPPED 事件=True，app_close_started=True，app_close_returned=NOT_OBSERVED。post-close clock=UNKNOWN。进程退出、STOPPED 事件、App.close 返回分别按各自收据报告。[原关闭轨迹](../../../../../../../../logs/scan_assignment/s5_c_r14_parking_progress_m3n50/attempt_01/entry_trace.jsonl) · [监督收据](../../../../../../../../logs/scan_assignment/s5_c_r14_parking_progress_m3n50/attempt_01/owner.json)

通用回调记录的 association=NO_SINGLE_SLOT_ASSOCIATION。目标旁路在原 _check_continuation_route_wait 抛出时捕获 r1/token 8、post 7881。与实际下一拍 getter 和逐机轨迹一致。失败封存时 physical_stop=STOP_UNCONFIRMED。
关闭轨迹的单调时间为 stop_intent 1195870.031 s → main_stop_received 1195874.562 s → timeline_stop_begin 1195888.156 s → timeline_stop_return 1195888.156 s → app_close_call_begin 1195901.562 s → STOPPED_observed 1195902.609 s。owner 的剩余进程为 []。

## H · 研究判断与停止点

最小调整建议仅涉及已合法进入 WAIT 后的持续保持判定。建议把单拍原始线速轻微超限作为需核对的信号，结合已有同源相邻位姿、固定站与安装关系判断是否出现实际漂移。入场和重新发车继续使用原三维速度资格。任何后续审阅还需覆盖真实运动刚开始、位移尚小的情形。此次反例只支持审阅这个判定位置，尚不能确定可安全采用的新阈值、时窗或求解器成因。 后继扫描、全队 Nearest 与 180 秒评价只按实际到达范围认定。R11 的已有 Native 验收继续有效。U8 manifest 再核对为 `6124e5f38a2c5e775e8e3c5ebc5048d03d2d8406b61299df78c8ebe42223520d`，completed_update=8、next_update=9、schedule=24、累计优化消费 2048 D12。R14 的评价槽独立结算。没有 optimizer.step、新 checkpoint、生产控制或 Git 写操作。停止于 GPT 独立审阅点。

### 复核材料

原始 attempt 与分析证据位于本机已忽略的 logs/scan_assignment。仓库根目录可用原解释器运行 [review_r14.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/repro/review_r14.py) 和 [handoff.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/repro/handoff.py) 对已封存结果进行 CPU 复核。[原始结果](../../../../../../../../logs/scan_assignment/s5_c_r14_parking_progress_m3n50/attempt_01/result.json) · [汇总指标](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/metrics.json) · [停车事务](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/handoff.json)
