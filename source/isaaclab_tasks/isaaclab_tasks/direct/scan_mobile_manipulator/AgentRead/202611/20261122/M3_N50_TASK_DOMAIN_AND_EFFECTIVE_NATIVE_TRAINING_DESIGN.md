# M3/N50 任务域补全与有效 Native On-Policy 训练设计

2026-11-22（Asia/Shanghai） · CURRENT_STATE_REVIEW_AND_DESIGN_ONLY

## 1. 结论与当前基线

正式 M3/N50 的首要阻断是**缺少覆盖 50 个原任务、在实际训练控制路径下有证据支持的 Pair/Station 执行域**。现有技术文件只开放 r0/t0、r1/t29、r2/t2，另外 47 个任务在该配置中没有领取者。三对也只有运输或定位前缀。扩大训练步数无法补足这些输入。建议先授权 CPU 任务域建设，同时准备一个独立 M2/N4 on-policy 正奖励验证。后者可在 N50 CPU 工作进行期间单独审阅和批准。

P1-B 的真实样本显示，原 Actor 采样、合法 NO_CLAIM、持有任务期间的 forced Continue 和零样本跳过均按合同工作。单次试验只有四行 Actor 样本，后十次完整更新只训练 Critic，且全程零完成，无法据此判断分配策略的学习效果。正常完成到训练奖励的接口已接通，缺的是同一条 Native on-policy 请求及其正奖励被训练消费的实证。若论文还要验证故障后重分配，当前多机训练入口另有可恢复取消与退役的接线缺口。

本轮核对的仓库为 `E:/Project/IsaacLab_HARL`，`main` HEAD 为 `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`（`feat(mrta): establish bounded-capacity native training pipeline`），查询时领先本地 `origin/main` 引用四个提交，开始时工作树与暂存区干净。历史报告记录的运行版本及冻结文件摘要仍按各自实验解释。当前正式 PD 由 `_cr12_mounted_transfer_scene.py` 读取 `scripts/environments/configs/cr12_pd_runtime_reference_v1.json`。四份派生 USD 继续由用户保管，Native 复现依赖匹配的本机资产。此次没有重跑历史测试或 Native，Git 查询及日志归约均为只读。 [PD 迁移](S3_MILESTONE_GIT_R1_PD_CONFIGURATION_MIGRATION_AND_COMMIT_READINESS_REPORT.md)

| 层级 | 已取得的历史证据 | 当前结论边界 |
|---|---|---|
| C3-C-A | 10/300，10 个独立 Actor、1 个集中 Critic，57,562,377 参数，Actor 19,751D、Critic 19,741D、301 动作。显式存在性和动作合法性分开。CPU 两进程在 M3/N50、M2/N4 各完成 K2 和 S10，严格恢复。 | CPU 使用合成物理反馈。支持容量范围内的 Actual 映射与恢复。任意规模泛化、置换一致性尚无证据。 [C3-C-A](../20261121/LIFECYCLE_MRTA_S3_C3_C_A_10_300_UNIFIED_CAPACITY_TRAINING_INTEGRATION_REPORT.md) |
| C3-C-B → R2 | 原 C-B 在 Stage 初始化发生 0xC0000005，收据为零。R2 单次 Headless E1/M3/N50，H120/K2，获得 2 个 Native D12（24 个业务 intervals）、S10 和完整优化代，奖励和 −0.0008。 | 启动事故未在 R2 复现，原根因仍 UNKNOWN。两槽只证明技术域原生训练前缀。 [C-B](../20261121/LIFECYCLE_MRTA_S3_C3_C_B_10_300_M3N50_NATIVE_TRAINING_INTEGRATION_REPORT.md) · [R2](../20261121/LIFECYCLE_MRTA_S3_C3_C_B_R2_STAGE_BOUNDARY_OBSERVATION_AND_NATIVE_TRAINING_RETEST_REPORT.md) |
| C3-C-C | 原 M3/N50 优化代在新 Headless M2/N4 Episode 严格恢复，2 个 D12 后到全局更新 2。缺席 Actor 2 的权重、Adam 矩及 step 1 保留。 | 旧物理 Episode 中断，新物理 Episode 另有 namespace。无 Native Complete。 [C3-C-C](../20261121/LIFECYCLE_MRTA_S3_C3_C_C_NATIVE_CHECKPOINT_RESUME_AND_CROSS_ACTUAL_CONTINUATION_REPORT.md) |
| L2 / P1 | L2-A、P1-A 的生产学习链在 CPU fixture 中获得正奖励。L2-B-R1 获得真实 nearest 的正完成项。P1-B 为 M2/N4，374 D12、11 次 S10、发布 U4/U8，Complete=0。 | Native on-policy 正奖励、50 任务闭环和方法优势尚未观测。 [L2-A](../20261121/LIFECYCLE_MRTA_S3_L2_A_NORMAL_TASK_COMPLETION_AND_LEARNING_REWARD_INTEGRATION_REPORT.md) · [L2-B-R1](../20261121/LIFECYCLE_MRTA_S3_L2_B_A2_R1_CPU_PREFLIGHT_FIXTURE_REPAIR_AND_NATIVE_RETEST_REPORT.md) · [P1-A](LIFECYCLE_MRTA_S3_EXP_P1_A_LONG_RUN_TRAINING_INFRASTRUCTURE_AND_EVIDENCE_MANAGEMENT_REPORT.md) · [P1-B](LIFECYCLE_MRTA_S3_EXP_P1_B_HEADLESS_MULTI_UPDATE_NATIVE_PILOT_REPORT.md) |

## 2. M3/N50 输入、执行域和覆盖

### 2.1 来源与实际消费

- **任务与工件。** `configs/viewpoints/component_mesh_jittered_n50.csv` 冻结 t0–t49 的 50 个原视点，本轮核对为 50 数据行及一行表头，文件 SHA-256 为 `f18ee898395e872037e93ff80659e6d480dc89b92460aee8da42bcbb7e2351eb`，规范 taskset 为 `5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e`。`_cr12_scan_task_input.py` 从原 CSV 位姿和显式注册生成 Camera/Scanner/EE 目标，Layout-B 采用 `T_WF=T_VC=I` 及现有挂载转换。`_cr12_layout_b_scenario.py:_load_geometry` 比对每个任务的 Scanner WORLD goal 摘要。`_cr12_layout_b_workpiece.py` 使用经过哈希核查的 `Model/aircraft_skin_with_frame.obj`，按原变换生成 static triangle mesh，三机分别由 +X、−X、+Y 起步。原设计的粗几何筛选基于代理形体，原任务的工作距离和遮挡不能从该结果推断。本阶段冻结视点及成像合同。 [布局与站位来源](../20261116/LIFECYCLE_MRTA_S3_C2_M3N50_THREE_ROBOT_LAYOUT_STATION_DESIGN_REVIEW.md)
- **Pair 与 Station。** Probe 的 `tasks[].station_xyzyaw` 是按任务存的候选，坐标为 WORLD/AGV link origin，原模板以目标 EE 和 yaw 反推站位，再考虑地面高度和几何余量。C2 局部替换保持视点身份。Training 场景读取单独的 `cr12_scan_execution_map_v1`，每个 `(robot_id,task_id)` 选一个明确站位，允许相同任务对不同机器人使用同一个有证据支持的站位。编译器核对任务集、场景、顺序、ID、重复键、frame、有限值和来源字段，对 `complete_allowed_set` 只给列入项 true。它本身不做几何、IK、路径求解，也未利用 Pair 记录中的每对 goal hash 或站位出处摘要来验证物理一致性。建议在新离线产物检查中比对这些字段。`cr12_bounded_training_10_300.json` 当前 `execution_file=null`、H120、K2，直接读取后构造 Layout-B 合同时要求显式文件。历史 C3-R2 的实际运行显式使用技术文件。 [任务输入编译](../../../../../../../../scripts/environments/_cr12_scan_task_input.py) · [训练场景](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py) · [10/300 示例配置](../../../../../../../../scripts/environments/configs/cr12_bounded_training_10_300.json)
- **可选动作与成本。** `_cr12_multi_robot_fixture.py:assignment_problem` 由 `scenario.legal_pair` 形成静态许可，再进入 Bridge、Lifecycle 合法行与 Resolver。执行中可选集合还取决于 availability、任务状态、ownership 和已记录的 failed-pair 等。现有 `cost_matrix` 是当前实际 Scanner WORLD 位置到目标 Scanner 的三维欧氏距离，单位 m，供决策特征和 nearest 等消费者使用。Carrier 原生从最新实际 AGV/Carrier pose 取站位目标，`compile_trajectory` 用平面直线、yaw 插值和时间律编译，时长受平移、转角及 900 步底限影响。首请求要求实际起点匹配初始站，后续请求要求匹配本机合法站位之一，正常续接还要求上一请求的真实收据。站位会影响 IK、起讫空间、路线时间和交叉占用。离线另报起点/上一站→目标站长度、yaw、计划 intervals 与定位/采集时间范围即可。本轮不建议把它们接进生产成本、Resolver 或奖励。若对照采用另一种成本定义，须单独标识并统一执行域。 [当前成本](../../../../../../../../scripts/environments/_cr12_multi_robot_fixture.py) · [运输编译](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) · [实际派发](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)
- **几何和姿态证据。** 现有 Layout-B 原筛选用必要运动学界、已知固定与末端几何、工件 AABB 和初始名义直线粗筛。通用 `static_feasibility.py` 只做代理传感器的范围、朝向等几何判断。C2 N10–N15 已有 CR12 派生 URDF/FK、精确关节域、端点分支、数值控制递推和源几何检查，N15 三请求共 38,533 步理想反馈递推、191 个共同几何采样。中间状态、真实接触、时序和采图仍需独立证据。**训练场景保留基础 Layout-B ID。** N15 的 actual-start 控制与特定 carrier OBB 细化由 controlled Probe 身份选择。技术 map 只借入三个站位。N15 的控制分支、端点 seed、碰撞细化和长墙钟在现有训练入口中没有随之继承。因此新候选必须按拟运行的训练合同复核，若当前控制路径有具体反例再单独讨论最小改动。 [N15](../20261119/LIFECYCLE_MRTA_S3_C2_N15_CONTROL_STATION_BUDGET_INTEGRATION_REPORT.md) · [N10](../20261119/LIFECYCLE_MRTA_S3_C2_N10_ENDPOINT_FEASIBILITY_AND_JOINT_DOMAIN_REPORT.md) · [受控分支选择](../../../../../../../../scripts/environments/_cr12_reselected_control.py)

### 2.2 按证据等级核算的覆盖

| 证据 | 本轮从现有输入或可定位报告核查的覆盖 | 适用含义 |
|---|---|---|
| N50 输入 | 50/50 目标，50 个模板站位，三个真实机器人起点及工件 | 给定任务和候选位置，尚无全域运动证据 |
| 基础 Layout-B 三态旧表 | 49/150 个 `SUPPORTED_CANDIDATE`，分别为 r0 20、r1 17、r2 12。覆盖 48/50，其中 47 单候选，只有 t2 有 r0、r2 两个。t23、t43 三机均为 `UNDETERMINED`。总计 101 未判定、0 `EVIDENCED_INFEASIBLE`。controlled 文件保留这组计数。 | 首路线和局部几何的粗支持。后续站位局部替换需要独立复核，不能沿用旧表当作验证 |
| 短训练技术 map | 3/150 对、3/50 任务可领取，且每机仅一对。t0、t2、t29 各 1 条边。t1、t3–t28、t30–t49 无边。没有两机可争抢同一任务，也没有完成后的其他可领任务。 | 当前完整**许可集合**只限技术用途。147 个省略项缺正式训练许可，其中 46 对在旧表有粗筛支持。省略本身没有物理裁决 |
| 局部拒绝与真实前缀 | 所审证据中，三对有 C2 部分 Physics 与 CPU 证据，N50 可核实完整 Native 扫描 0/50。未发现有足够证据排除某个 robot–task 的全部路径、站位与分支的结论。 | 已拒绝的具体 station/branch 或运行状态单列。其余能力保持未知。不能从已验证的局部拒绝推出整对不可行 |

技术 map 的三条站位来自 controlled JSON，站位来源文件 SHA-256 本轮与 map 一致。r0/t0 的 N19 运输结束于 Physics 940，1060 接手定位。r1/t29 为 905、1025。r2/t2 只推进到 4,016/5,880 运输目标。t1 是旧 r1/t1，仍需寻找在原目标下可支持的站位/分支。t23、t43 优先补查路线、IK 与站位。t2 的第二候选适合优先审核，但仍缺端到端运动证据。 [基础 Probe 输入](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_probe_v1.json) · [技术 Pair](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_technical_validation_pairs_v1.json)

| 历史 | 已观测的运行、算法或审阅边界 | 对新域的影响 |
|---|---|---|
| N7 | 旧三请求 r0/t0、r1/t1、r2/t2 在 Physics 1397 因 r1 DIVERGENCE 结束，116 完整 D12，完成 0。r0/r1 已到站并进入定位，r2 尚在运输。 | r1/t1 的原固定参考/站位组合有失败证据，其余两机未完成属于共享中止前缀。 [N7](../20261119/LIFECYCLE_MRTA_S3_C2_N7_LAYOUT_B_FIRST_REQUEST_NATIVE_RETEST_REPORT.md) |
| N16 | controlled t0/t29/t2，在 Physics 2416 由活动任务墙钟限制原 handoff，201 个完整 D12，完成 0。 | 管理/时序中止。不能为任何 Pair 增加不可行标签。 [N16](../20261119/LIFECYCLE_MRTA_S3_C2_N16_CONTROLLED_FIRST_REQUESTS_NATIVE_RETEST_REPORT.md) |
| N19 → N20 → N21 | H24708、K2059 属于 controlled 首请求 Probe，无学习更新。N19、N21 均在 Physics 4018 命中 r1/t29 的 0.035 rad 累积目标差守卫，334 完整 D12 加 8 intervals，完成 0。N20 离线复算定位 joint_3，修正后续 reviewer 与独立探针收尾语义。N21 目标读回与提交一致，物理根因仍 UNKNOWN。N19 原 reviewer false/false，N21 verified=true / complete=false。 | 真实拒绝属于已执行的控制状态，尚无全局不可达或实际驱动力原因。不要把调长预算、审阅修复或 CPU 递推当成通过。 [N19](../20261120/LIFECYCLE_MRTA_S3_C2_N19_LONG_RUN_WALL_BUDGET_AND_FIRST_REQUEST_NATIVE_RETEST_REPORT.md) · [N20](../20261120/LIFECYCLE_MRTA_S3_C2_N20_JOINT_TRACKING_REVIEWER_AND_PROBE_CLOSEOUT_REPORT.md) · [N21](../20261120/LIFECYCLE_MRTA_S3_C2_N21_JOINT_TARGET_READBACK_AND_NATIVE_DYNAMICS_OBSERVATION_REPORT.md) |

### 2.3 重分配与正常下一任务

多机 Bridge 的正常路径只对已报告完成的机器人记录 `outcome='completed'`，消费 Authority exact delivery 后退役 Camera 与 Adapter，继而开放下一次 Claim。Adapter/Authority 支持 `cancelled` 的 Release 建模，但在当前训练入口没有找到把可恢复 CR12 定位/运动失败变成安全取消、无数据交付、设备退役和再次 Claim 的完整接线。当前 P1-B 的 Camera handoff 超时和 C2 的硬控制拒绝进入失败关停。H2 历史方案已提供 CPU 证据和最小接线位置，尚缺真正移动 Camera 的 ON 前无数据取消退役，以及真实多机续接。P1-B 的 owner lock release 是线程交接，与任务 Release 无关。

若研究要报告一次故障重分配，应证实同一 t 从旧 owner/claim 的可恢复失败，经受控保持、OFF、无当前数据及收据真正释放，再由有独立路线支持的不同机器人新 Claim，使用新的 token/goal/capture，最后 Complete。正常由 Complete 清 ownership 后领取另一任务独立计数。H2 的可控扰动若获授权，应把它标为受控案例，避免解释成自然故障率。对于全局 handoff、碰撞/安全类硬失败，保留现有停止机制。 [执行 Adapter](../../../assignment_cr12_execution_adapter.py) · [桥接事务](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [H2 设计及 CPU 证据](../20261109/CR12_H2_NATIVE_STALL_RELEASE_REASSIGN_PLAN.md)

## 3. Actor 决策、奖励与学习信号

### 3.1 P1-B 的实际样本

本轮只读重算 `training_slots.jsonl`、12 个行为分段及 `training_updates.jsonl`。实际为 fresh E1/M2/N4 staggered，不能套用 Layout-B Pair。D12 是 120 Hz 下 12 个完整业务 intervals（0.1 s）。Actor 使用有效行的历史 raw/mask/logprob。执行沿用 Resolver 的 effective binding，forced Continue 行没有行为采样。Padding 不计实际机器人分母。

| 阶段 | Actor 证据 | Critic / 执行证据 |
|---|---|---|
| 第 1–3 槽 | 槽 1 r0/r1 都可选，r0 采样容量 NO_CLAIM=300（Actual=4，decoded/effective=−1），r1 raw=effective=t3。槽 2 r0 再次 NO_CLAIM，r1 forced。槽 3 r0 raw=effective=t1，r1 forced。四次采样均有任务选项。各时刻 r0 合法 {t0,t1,NO_CLAIM}，r1 初槽 {t0,t2,t3,NO_CLAIM}。 | r1/t3 claim token 0、r0/t1 token 1。可延后领取，实际无冲突。 |
| 槽 4–32、U1 | 槽 4 起双机持续占有。全 K 样本 r0/r1=3/1，DVM=4/64=6.25%，60 forced。U1 各一 Adam 步，8 padding skip。 | 32 槽 Critic，1 步。 |
| U2–U11 与 K12 尾部 | 十个完整 K 各 0/64 DVM，两真实 Actor 均未 step。K12 的 22 槽为 0/44，未触发 S10。 | 每个满 K 一 Critic 步，合计 11。结尾 r0 ARM_POSITIONING、r1 HOLD_CAPTURE/WAITING_DATA，未到完成后窗口、故障 Release 或 episode terminal。 |
| 全程/更新口径 | 全程 4/748=0.535%，744 forced Continue，2,992 padding。NO_CLAIM 为 2/4 次真实采样。S10 消费的 352 槽含 4/704=0.568% 实际 Actor 行，700 forced。 | 374 个完整槽均 NEXT_CURRENT、−0.0004，合计 −0.1496。已消费部分 −0.1408。Complete=0，正槽=0，未归档逐行 returns。 |

这批数据说明**可用于改善分配的经验不足**。长任务保持占有是正常的，P1-B 两台机器人持续运动及等待采集，没有证据显示 DVM 错关合法过程。单 Episode 中止使完成后的回流决策和采集差异都未出现，四行也不足以估计 NO_CLAIM 倾向。进训练前要区分三类原因：

- **任务时间尺度。** K32 只覆盖 3.2 业务秒。一次运输、定位和采图可跨多个 K。当前原 GAE 在本 K 内反向传播，普通末槽使用冻结 Critic 的 next value。后续 K 出现的正奖励不会回写旧 Actor 行，需靠后续采样和 Critic 估计承担跨 K 信用分配。较大 K 可覆盖更多交接，仍需衡量缓冲、计算和固定更新预算。此处保留原 `gamma=.999`、`gae_lambda=1`。
- **训练协议。** 统计每真实 robot、每 K、每 Episode 和业务分钟的有效行和有竞争的选择机会。分列 sampled NO_CLAIM、forced NO-OP、forced Continue、padding、Resolver 驳回/改派、零样本更新和实际 optimizer step。全局更新计数和有限 LR 调度可以在没有 Actor 样本时推进，因而报告同时给出真实 Actor 步数。检查有效行的合法任务数、任务边重叠、选择熵、behavior logprob、V/return/advantage（含归一化前后及分散度）、ratio/clip、factor、梯度/参数变化。优先读当前 Reviewed 统计。若逐行值确实缺失，将少量有效行摘要放在原 S10 或既有 journal 边界，以 transition 键回连，避免在物理和 Camera 回调中增加写盘。
- **任务域与故障。** 独占且每机一对的技术域只可考察是否领取。补齐覆盖、有限共享和后续路线后才有替代任务选择及冲突。用同域同起点的可执行参考排程区分域内无路、已发出的合法任务动态失败、Actor 持续放弃和合法但低效的选择。单次首错或低 DVM 率只作为诊断，后续需要含正常交付和交接的多个实际 Episode 才能判断策略。 [P1-B](LIFECYCLE_MRTA_S3_EXP_P1_B_HEADLESS_MULTI_UPDATE_NATIVE_PILOT_REPORT.md) · [Returns 与 GAE](../../../assignment_bounded_policy_returns.py) · [DVM 更新](../../../assignment_bounded_policy_update.py)

### 3.2 Native 正完成项具体缺什么

正常链已实现。`_cr12_multi_robot_runtime.py` 用正式运输、到站、实时关节源与机械臂定位/稳定保持推进到 Camera。只在现有连续保持及当前请求 fresh RGBA、Camera OFF/收据条件下，Bridge 的 `_finish_block` 以完整 D12 送 Execution Adapter/Authority finalize。Ledger 在该事务按 `R = ΔN_complete − 0.004 × Δτ_seconds` 结算，接着 exact delivery 和 Camera/Adapter 退役。Host/Driver 将同槽收据与原历史行为连接到 Collector，原固定 K 填满后进入 returns 和 Reviewed S10。单个 Complete 的标准 D12 为 `+0.9996`。首个 Complete 所在槽可为 forced Continue，Actor 的采样证据应从该请求早先的 Claim 槽追溯。成功收据不凭目标可达、已写命令或已有图片单独认定。

L2-A 和 P1-A 的真实学习代码在 CPU 合成物理/相机反馈下，r1/t3 完成进入集中 Critic，同槽 +0.9996，下一槽恢复 −0.0004，K3 到 S10。L2-B 的原 A2 停于 CPU preflight。其 R1 的 GUI/D3D12 nearest 用真实 CR12，r1/t2 在第 298 槽（Physics (3566,3578]）达到 fresh RGBA→OFF→Authority/同槽 +0.9996→exact delivery→双退役→下一 OPEN，首请求墙钟 1,772.770 s。全程 3/4，最后在 ACTIVE_OFF 限制下中止。历史 4/4 另有独立运行。nearest 没有 on-policy logprob、Collector Actor 样本或 S10。当前没找到需要先改正常 Complete、Ledger、Collector 接口的缺口。未来若 Native 出现 Authority 已完成、Ledger 或 Collector 丢失，按 receipt/transition 首条断点定位。简要区分业务完成、已入 Collector、已被 S10 消费三个实证。 [Reward Ledger](../../../assignment_cr12_learning_contract.py) · [Collector](../../../assignment_bounded_policy_history.py) · [L2-B 设计](../20261121/LIFECYCLE_MRTA_S3_L2_B_NATIVE_NORMAL_COMPLETION_AND_REWARD_VERIFICATION_DESIGN_REPORT.md) · [L2-B-R1 结果](../20261121/LIFECYCLE_MRTA_S3_L2_B_A2_R1_CPU_PREFLIGHT_FIXTURE_REPAIR_AND_NATIVE_RETEST_REPORT.md)

## 4. 时间、资源和恢复边界

| 项目 | 历史量级与可用估算 |
|---|---|
| H 与采样预算 | C3 M3/N50 H120=1 业务秒，K2 只采 0.2 秒。P1-B H6144=51.2 秒，K32，12 个更新的总采样 384 D12=38.4 秒，先于 H。场景本身原业务上限 20580 intervals。TIME_LIMIT、K 满和作业更新预算分别管理。跨 K 延续同一物理 Episode，到终态才走既有换代。H 需用任务序列与最慢路径算，作业还须有足够的 `updates × K` 到达验证边界。 |
| P1-B 吞吐 | 352 槽采集 2,174.31 s（0.162 D12/s），11 次 S10 总 84.70 s，每次约 7.5–8.3 s。11 个满 K 的单次采集 170–226 s，K12 的中断窗口 164.28 s。唯一 App 受管总 2,460.5 s，构造 17.15 s。按 0.141–0.188 D12/s，384 槽的采集约 34–45 分钟，再加更新、启停、复核和可能的等待。以同一 M2 场景的一次验证预留约 45–60 分钟值守，作为工程预算估计。 |
| P1-B 中止 | Physics 4502，r1/t3 在 WAITING_DATA 的 ACTIVE_CAPTURE 60 s 窗口仅余 0.156 s，限制原 owner wait。当前 clock/source 已到，owner lock、durable release 与回调确认尚未齐。故障发生于 K12 内，无 S10、Checkpoint 或累计全历史导出，当前证据不能归因 Journal、相机本体、Actor 或调度。首笔帧是否到达且未被消费仍需对时。末端看到 Timeline STOPPED，主清理资格检查时尚未看到，Camera release 和 source cleanup 未执行，app.close 返回 UNKNOWN，受管进程最终清空。 |
| 开销来源 | P1-B 单 K Collector 数组 29,117,750 B，进程峰值工作集 7.295 GiB。attempt 3.232 GiB，Physics trace 2.729 GB（78.7%），三条紧凑流合计 516,345 B，分段约 1.10 MB。部署使用 Headless rendering/D3D12 和真实每机产品，学习器 CPU。Camera ON/fresh/quiet-OFF、跨机 Source/Geometry、Carrier 目标写入与逐步流水都消耗墙钟。现有证据没有可归因的独占耗时、整树 RSS 或进程 VRAM。三机有三套 camera/source/控制，不能把 M2 速率当作 M3 预测。 |
| 优化代 | U4 consumed 128、U8 consumed 256，各 28 文件、355,493,305 B，保存加严格读回约 2 s/代。latest U8 的下一全局 update=9。U9–11 已发生但未发布，K12 的 22 完整槽也不可作为恢复游标。恢复复用正式 R3-C 的模型/Adam/ValueNorm/RNG/order/LR/进度和来源合同，从新物理 Episode 开始，不续接旧车、臂、Camera、请求或 partial rollout。旧 C3-C-C 子代严格 K2、总调度 8，余 6 次仅 12 槽，无法承担约 298 槽的首完成。新实验建议使用独立 fresh，不改变原恢复合同。 |

三机 50 任务至少有一台承担 17 次执行。按现有路线编译器每次至少 900 个 interval 计算，单这一台的运输底限已达 127.5 业务秒，尚未加入定位、采图、退役或争用等待。这个粗下界已超过 P1-B 的 H6144（51.2 秒）。先用 CPU 参考排程估计关键路径、相互等待和路线证据复用，再由有代表性的 M3 pilot 校准真实墙钟和 GB/D12。现有较短的管理合同可能早于全 50 收口。若算术证实冲突，提交独立预算选择给用户审阅，优先选择可回答问题的单次窗口或获准的长预算。跨 App 只能从完整优化边界开新 Episode，无法用若干片段拼出一次 50 任务完成。 [P1-B 原预算和资源](LIFECYCLE_MRTA_S3_EXP_P1_B_HEADLESS_MULTI_UPDATE_NATIVE_PILOT_REPORT.md) · [长程 Journal](../../../../../../../../scripts/environments/_cr12_training_journal.py)

## 5. 分阶段实施建议（待授权）

### 阶段 1A · CPU 建立 Layout-B 候选域与参考排程

- **目标与输入。** 保持原 50 个任务、车辆初态、工件、注册、挂载、正式 PD 和现有控制路径。把旧 49 个粗候选作为优先级，从 t23、t43、原 t1、三条技术配对及 t2 涉及的共享边切入，再覆盖余下任务。调查任务分配是否有实际选择，包括同时竞争的共享任务、有明显站位/时间差异的选择及替代机器人接手的路线。
- **模块及拟生成物。** 首选新增独立离线工具，复用 `_cr12_scan_task_input.py`、`_cr12_pose_control.py` 的模型/FK 与现有接手参考/IK 代码、`_cr12_task_station_planar_contract.py`、`_cr12_transport_path.py` 的运输检查及现有碰撞检查组件。N10–N15 的脚本和证据可核对，正式工具不依赖 ignored logs。正常消费者保持 `LayoutBTrainingScenario` 和 Execution Map schema。拟产出一份可追溯的 150 行证据表和一份独立版本化候选 Pair/Station map（例如 `cr12_layout_b_m3n50_execution_pairs_v1.json`），以及一条能展示 50 任务可串接的离线参考排程。保留技术文件。
- **CPU 验证。** 先按原变换算目标/站位，核对 goal 摘要。用少量有来源的站位及 IK seed 求解端点和关节余量，复用同型机器人的局部 FK/IK，按机器人起点和上一站分别查运输可达、站位端点、臂从驻停到目标的连续参考与关节/几何。逐段检查 Carrier/包络与工件等静态障碍，必要时对接近、转角、几何边界细采样。独立查机械臂自碰、地面、与工件/peer 空间。保留近似与未覆盖区间。如果直行受阻，先查该现有直行执行器能接受的其他 station、顺序或分区。确需路径能力改变时才提最小方案供批准。比较参考排程的首段、后续站间段、并行时序和替代边，避免把能从初始位到站的配对推定为任意上一站都可执行。检查目标覆盖、配对身份、无证据项、每机负载、任务多重度、初始/续接路线覆盖及共享任务不同机器人接手证据。按建议域走 CPU 构造/合法行/首槽和正常完成收据回归。
- **最低合理证据。** 计划把 50 个原任务都用于正式实验时，每项至少需要一对在选定 Station 和控制合同下具备路线、端点、运动和几何依据的允许候选，并有覆盖 50 项的全局 CPU 排程见证，包含后续站间运动。保留有实际选择机会的共享子集，至少足以构造一个两机可达、释放后对方有接手路径的案例。每条开放边都记录依据与适用起点/路径，按路线及工件侧、关节构型、近几何边界、长路线、续领或接手分层选择 Native 样本。无需 150 对逐个 Native，单一参考排程也只支持它实查过的序列。若某些未查站间段可被当前策略触发，报告暴露范围并优先补证。如这种问题会污染正式试验，先重新设计可执行域，若确需新增路径级合法性约束则另议。
- **成功、失败、成本与停止。** 记录 `CPU_SUPPORTED`、具体 station/branch/route 在现合同下的排除证据、`UNKNOWN` 和可用的历史 Native 前缀/完整收据。不能排除替代站位时把 pair 保持 UNKNOWN，不能消除当前筛选器/模型的保守性时保留原因。CPU 先做至多 150 对的便宜筛选，复用 50 个目标和重复站位，重计算只投向拟纳入候选、空白任务及参考/备选路径。App 0。交付候选域或准确的缺口清单便停止。若 50 项仍有洞，原 ID 保留，由用户决定追加站位搜索或把小域明确降为技术试验。

### 阶段 1B · 独立 M2/N4 Native on-policy 正奖励

- **目标、输入与配置。** 优先使用完整原 staggered M2/N4、同一 10/300 HAPPO 和现有 Headless/D3D12 Native 训练入口。L2-B 的 r1/t2 有已知较短 Native 完成证据，P1-B 的相同 seed 首选 t3 并遇到 ACTIVE_CAPTURE。可在已保存的原生初态上以原 masked stochastic sampler 离线试算 fresh seed，预先声明选种规则，例如首轮自然采样得到有证据的 r1/t2，同行为与执行组合可查。只作链路取证，最终以真实 Live raw/mask/logprob 和 effective 为准，保留其自然选择。无人工强派、nearest 回填、序列替换或采样重抽。若保存初态不足以重建真实输入，先采用预声明 fresh seed 并接受实际采样结果。选择该方法产生的样本不能用于无偏性能估计。
- **模块与 CPU 工作。** 只需候选 fresh JSON 复用 P1-B 的 H6144、K32、12 updates/12 schedule、append evidence、原训练与 Journal。历史 +0.9996 落在槽 298，故 384 槽是可审阅的起始量级。后续如 CPU 证明所选合法路径的预算不同，再给明确配置差异。复核 K32×12 与 H、请求及外层合同，重用 CPU L2-A/P1-A 验证三段链，预检当前 HEAD 和资产，抽查 P1-B 已存 Camera ON→frame ingress→source→callback/owner/durable writer 的单窗口证据与 STOPPED 时序。若材料不足，给出 UNKNOWN。必要时仅提议在现有边界增加非阻断的少量取证。现有训练 CLI 强制 Headless/D3D12。nearest GUI 成功提供先验。若用户选择 GUI 对照，需审阅独立运行适配及可比性。
- **一次 App 与判据。** 用户批准后仅规划一次独立 fresh attempt。以同一 namespace、transition、request/claim、goal/capture、Physics 和 exact delivery，将早期真实 Actor raw/logprob/mask→Resolver effective→真实运输定位→fresh RGBA/保持/OFF→Authority Complete→同槽原 Ledger 正奖励→Collector→涵盖该槽的 Reviewed S10 串起来，并检查下一合法 OPEN 的 t 已完成、不再可领。若同槽已入库后中止但未满 K，保留 Collector 正奖励，训练消费仍未观测。若 seed 未领参考任务但其他真实 on-policy 请求达标，同样可取得正例。未领且没有完成，报告行为和真实进度。域/控制、Camera/owner、采样预算、业务完成后的收尾分别记账。
- **成本与停止。** 约 45–60 分钟值守和 P1-B 同量级数 GB 输出为报价参考，预留独立归约时间与文件空间。以现有作业预算的完整 K 和故障收尾停止，沿用已批准业务条件。无需将“首笔出正立即停”做成新分支。首次没有完成时从实际首错决定下一步，禁止盲目重试或拉长 Camera 窗口。

### 阶段 2 · 原生校准 M3/N50 执行域，并取一次正常后继

- **目标与顺序。** 依赖 1A 的可审候选域，采用真实 M3/N50 实例先验收执行，再谈训练表现。1B 是独立链路验证，若其失败已定位到与 M3 共用的正常链生产断点，应优先厘清同一问题。先用同域确定性参考排程或 nearest，有证据的代表性初始 Pair、至少一项正常完成后的接续路线，以及有代表性的路线方向或构型。按可回答的问题尽量在一个有界 App 中覆盖，三机同时执行才观察交叉占用和真实壁钟。代表性成功不能给 50/50 授予 Native 完成标签。
- **模块、配置与 CPU。** 新版本化执行 map 加独立训练/评估配置，身份里固定目标、Station、场景和 H，CPU 先以运行中的控制分支重放指定首段与续段。现有共享评估 CLI 的场景/资源合同为固定 M2。若 M3 需要可指定 Pair map 的 nearest/参考执行，优先在共用 `_cr12_multi_robot_bridge.py`、`_cr12_multi_robot_runtime.py` 上以最小显式 Layout-B profile/评估配置复用原消费者，先审 CPU 的“基线外部动作不进 Actor 历史”。参考执行可用于证明某序列可完成，不纳入 on-policy。若 CPU 暴露训练 ID 的定位路径或长预算确实无法支持某类必要任务，才以实证提议 `_cr12_layout_b_profile.py` 或调用点的最小修订，不能继承旧探针整套特例。
- **证据、成本和停止。** 初始建议另行批准 1 App。在同一域内取首笔真实完成、双退役、有效后续 Claim 和实际续段的证据，记录具体覆盖边与失败归属。壁钟可能到小时级，先用已验证的编译 intervals、CPU 排程及 M2 参考量级给出区间和原外层合同核算。先到获准代表窗口或现有终态/故障即收尾。若代表边在原协议下无法推进，回到具体 route/controller/resource 证据，不将失败记为 Actor 无效。50/50 SUCCESS、Coverage、makespan、终态 ACK 与资源关闭各自核实。可行域代表测试通过之后再估算全任务基线的完整 App。

### 阶段 3 · 正式训练/评估，按论文主张扩展重分配

- **常态主线。** 冻结经 1A/2 支持的 50 项执行域与统一目标/代价。先取得一条完整 Native 参考运行或在预算内有明确信息的有效前缀。再设计短的 M3/N50 on-policy pilot 核对合法行、完成正奖励、后续动作和有效样本。以已获观测选择 H、K、总 D12、checkpoint 周期及多 Episode 计划，同时保留真实 Actor 样本统计。建议比较现有 K32 与 CPU 离线重放得到的更长窗口估算，先看真实完成/决策落在各 K 的分布与资源增量再选固定值。复用原 R3-C，跨 attempt 只从已发布代开启新 Episode。基线、策略与必要的生命周期对照使用同视点、Pair/Station、物理合同及实例划分。预先列出任务覆盖、完成曲线/AUC、makespan、确认完成数、异常/截断比例和真实决策数，分别报告 complete/timeout/infrastructure failure 及 censored 前缀。最终用不同 seed、任务实例和配对对照评估方法效果。初次正奖励或 S10 不作为性能结论。
- **重分配证据主线。** 若论文需要明确的故障重分配结论，建议先选一个被两机真实路线支持的共享任务，走 H2 最小可恢复案例。先以 CPU 覆盖同请求取消保持/OFF/无数据、旧 token 及命令排空、Authority Release、取消 receipt、Camera/Adapter 无图退役和重新 OPEN。对应模块为 `_cr12_multi_robot_runtime.py`、`_cr12_multi_robot_bridge.py`、`_cr12_multi_robot_camera.py` 与已有 Adapter（按当前确认的断点接线）。拟用独立 opt-in 案例配置。获得授权后才给一个独立 App 额度，确认原生同任务异机后继和最终完成。先证实路径和收据，再谈纳入训练数据。此步骤独立于正常正奖励与 1A，暂不把其他故障类别迁入同一分支。
- **成功、失败、成本与停止。** 完整 50 项闭环需要同一 Episode 的 50 笔真实去重 Complete、对应交付和终态。训练事务、Actor 是否有有效信号、冻结评估是否有优势分别以原始证据判定。以阶段 2 实测给每个 seed、每个基线和独立重分配案例配额。本轮无可信的全 N50 小时数或自动重试预算。每次停止于约定的完整更新/终态/原故障，记录已发布代、可读前缀及损失范围，等待比较结果审阅后决定扩大实验。

## 6. 需要 GPT 和用户决定

1. 首次授权建议限 1A 与 1B 的 CPU 准备，允许同步做。域内优先原站位附近的有限修订与共享边。若出现全域不可串接，决定追加少量候选站位/路线，或将该实例继续标为技术域。
2. 审阅后是否给阶段 1B 一次独立 fresh Headless App 及预声明 CPU 选种规则。若更重视模式对照，可以另议 GUI 入口及预算。P1-B U8 建议留作可追溯恢复样本。
3. 是否先资助阶段 2 的单个原生校准窗口，随后分别批准 50/50 完整基线和训练。建议在 CPU 排程与 M3 实测速率出现后确认管理额度、K、保存周期和多 seed 成本。
4. 论文的 Reassign 主张需要哪类证据。若要求真实失败后的跨机接手，单独批准一个 H2 式最小案例。自然故障率和机器人临时失效恢复仍在当前计划范围外。

现在暂缓 HAPPO/Policy/Mask/Reward 调整、主动缩短任务以提高决策率、扩大 Camera 等待或放宽控制门限、无差别全量 Native 配对扫描、长期多 seed、PD/资产/Git/历史清理、视点生成/NBV/ROI 与模型规模泛化。新增硬约束如确有需要，先给可复核的失效案例、现有替代方案及对正常路径的代价，由用户批准。本报告给出的 App 个数、样本窗口与费用是候选预算。本轮仅完成现状核实、设计和导航更新，在实施前停止。

## 辅助证据定位

| 核查项 | 文件与关键字段 | 证据边界 |
|---|---|---|
| 50 视点与许可集 | 基础 Probe `task_source / tasks / pair_evidence / formal_static_feasibility`。技术 map `pairs / feasibility_source`。现有训练 `execution_file`。见 §2 链接。 | 由本轮配置读取、哈希和计数确认。 |
| 历史 on-policy 行及资源 | 本机 ignored logs 下 `20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/` 的 `training_slots.jsonl`、`training_rollout_000001.json` 至 `000012`、`training_updates.jsonl`。`episode_000/probe_result.json` 的 `first_failure`。 | 本轮读取紧凑原件并重算统计。未全量重解码或重跑独立审阅大型 Physics trace。 |
| 优化边界 | 同目录 `checkpoints/checkpoint_8/latest.json`，P1-B 独立审阅和 U4/U8 表。C3-C-C 历史续训收据。 | 只读核对发布来源，未执行新的模型恢复。 |
| 完成和正奖励 | L2-A、P1-A CPU 正例。L2-B-R1 原 Ledger 及逐槽归约，位于报告所列的本机 ignored logs。 | CPU 和 Native nearest 分列。当前从未观测到的 Native on-policy 正奖励保持 UNKNOWN。 |
| 本轮文档检查 | 只读 Git 的分支、HEAD、索引和差异。当前 JSON/CSV 哈希与覆盖计数。P1-B 三流及行为分段的对照。 | 无新增 CPU fixture、Native App、训练、生产/config/资产修改或 Git 写操作。 |

