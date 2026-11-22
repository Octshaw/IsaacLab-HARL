# S3-EXP-P1-A Long-Run Training Infrastructure and Evidence Management Report

2026-11-22 · Lifecycle-aware Dynamic MRTA

**IMPLEMENTED**　10/300 Headless 训练入口可选择追加式证据模式。完整业务 D12、Collector 入槽、K 收满、Reviewed S10 与 checkpoint 发布均有各自的来源和边界。本轮仅执行定向 CPU 集成；Isaac App、Native Physics、正式训练与论文实验均为 0。**NOT_VERIFIED**　新增模式在真实 Native 环境的吞吐、时序与长期稳定性仍待 P1-B。

## 基准与数据所有权

当前分支 main，HEAD `893dd77a318cb922add1e620453fca3137e89353`，领先本地 origin/main 引用 3 个提交，暂存区为空。起点工作树保留已有 Camera、Bridge、Runtime、策略及测试修改，C3 训练模块、配置、阶段报告尚未全部提交，另有旧文档副本删除。仅对下述入口、Host、Driver、配置读取器进行局部修改，新增 journal、一个 fresh 配置和一个 CPU 测试文件。本轮未改安装环境、研究/物理准入、Camera、控制器、Handoff、Authority/Resolver、Ledger 公式或学习数学。[P0 定向审查](LIFECYCLE_MRTA_S3_EXP_P0_NATIVE_HANDOFF_DIFFERENTIAL_AND_EXPERIMENT_READINESS_REPORT.md) · [v0.2](../20261116/LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md) · [v0.2.1](../20261116/LIFECYCLE_MRTA_S3_RESEARCH_SCALE_SCOPE_AMENDMENT_V021.md) · [v0.3](../20261116/LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md)

| 边界 | 事实所有者、已有数据与本轮处理 |
|---|---|
| 完整 12 个业务 Physics 间隔 | 原 Bridge 接收 Authority outcome；BoundedTrainingEpisode 使用 admitted publication 开原 Ledger，complete_reward 对同一 outcome 结算。Host.advance_d12 在原 outer loop 已停驻且 episode.completed 可用时取得物理起止、Ledger receipt、真实采样摘要和终态收据。部分物理步不能进入这条路径。 |
| Collector 入槽 | BoundedContinuousTrainingDriver 原样处理 terminal、旧 pre-reset sidecar 和新物理 Episode，owner.append 完成 value、behavior/mask、类型与唯一键验证，返回 BoundedHistorySlot。新观察回调读取该返回对象；真正运行 GAE、Factor、Actor/Critic 的历史仍由原 Collector 保存。 |
| K 与 S10 | 非终态保留 Episode、Binding 和下一决策；K 收满后 state.update 进入 BoundedLearningRollout.freeze_returns、BoundedReviewedUpdate 与原 R5 事务。S0 rollout 完整、S1 final value、S2 returns、S3 plan、S4 training mode、S5 顺序 Actor/Factor、S6 Critic、S7 audit、S8 恢复 rollout mode、S9 rollover、S10 quiescent。R3-C 在原 quiescence 验证后推进步数、LR 与历史计量。 |
| Checkpoint | 原 state.save/validate 发布并读回完整 generation。active Episode 的 S10 用 optimization_state，合法非活跃边界用 strict_boundary。优化状态含全部 Actor/Adam、集中 Critic/Adam、ValueNorm、progression、order/RNG、consume、capacity/schema/codec 与 Reward/GAE/K/E 等原合同。 |

相关源码为 [Driver 与 Episode](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py)、[Canonical History](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_history.py)、[returns](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_returns.py)、[Reviewed 绑定](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_update.py) 和 [R3-C](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_checkpoint.py)。10/300 的 10 个独立 Actor、集中 Critic、19751D/19741D、301 个动作与显式 robot/task validity 保持原定义。[C3-A](../20261121/LIFECYCLE_MRTA_S3_C3_A_BOUNDED_CONTINUOUS_TRAINING_DRIVER_CPU_INTEGRATION_REPORT.md) · [L2-A 正奖励](../20261121/LIFECYCLE_MRTA_S3_L2_A_NORMAL_TASK_COMPLETION_AND_LEARNING_REWARD_INTEGRATION_REPORT.md)

## 长程记录、内存与持久化

**IMPLEMENTED**　原 Host 把所有 stages、逐 D12 的 slots、更新 updates、去重 collected_keys 常驻。原 optimize 在 advance 前反复遍历当前 history 并写 training.json；Host 在 Episode 建立/更换和 D12 返回时写，更新与保存 checkpoint 后也写。每次都重新编码截至当时的数组。旧 C3-C-C 的 preflight.py/readback.py、统一容量 CPU 双进程检查及 L2-A 审阅使用完整 training.json 或 host.slots。未选择新模式的配置仍走原字段和保存路径，配置冻结也省略新增字段的默认值。[Native Host](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py) · [入口与 checkpoint 调度](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [历史读回消费者](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/repro/readback.py)

| 长程 attempt 产物 | 时机与用途 |
|---|---|
| training_slots.jsonl | 每次 Collector 成功 append 后写一行。run/attempt 绝对目录、source/next namespace、含 env/generation 的原 transition key、全局 rollout/update 号、零基 slot、一基 global_d12、policy version、Actual/Capacity、taskset/mapping 和 block 索引可定位原件。Authority token/receipt、Ledger namespace/contract、admitted store、完成数、实际秒、奖励和 Physics 边界直接取原 receipt；DVM、forced Continue、padding 数来自实际决策。terminal reason 和 bootstrap 取刚提交的 history slot。 |
| training_rollout_NNNNNN.json | 每个 K 在 Reviewed 前原子分段保存该批物理完成槽的旧 Host 投影；可处理的失败尾段也尝试保存已有完整物理槽。保留原 sampled raw、稀疏合法动作索引、logprob 与必要的 terminal sidecar，支持从磁盘独立复算 behavior digest。slots.jsonl 仅存摘要和分段定位。没有保存第二份满尺寸 mask、全部观测、Physics 流或 RGBA。物理槽若在终态换代/Collector 提交前中断，分段可比 Collector 索引多一项；两者有不同含义。 |
| training_updates.jsonl | 已有 Reviewed S10 后，完成本次 checkpoint 决策再追加紧凑行。可由 update/index、事务摘要、D12 范围和 namespace 找回 K。包含每 Actor 有效样本、skip、实际 step 增量/累计、Critic step、真实 LR、ValueNorm 前后参数摘要、actor order/seed 与 Factor 检查、采集墙钟和业务秒、D12/s、完成与奖励和、资源、checkpoint 状态。若 R3-C 出错仍传播原异常，记录已到达的阶段。 |
| training_events.jsonl / training_progress.json | 记录 host ready、fresh 或已验证的恢复来源、learner ready、Native Episode 初态/已确认终态交接、rollout 起止、S10、保存前及作业学习段结束。progress 是小型原子快照，分列已写入流的行数与已确认 fsync 的行数、导出错误、最近 Reviewed index 与最近完整 checkpoint；Native 最终退出仍读原 native/owner 文件。 |

**IMPLEMENTED｜持久化边界。** 每个新流仅在新 attempt 内独占创建，单 writer；单槽仅缓冲追加，无逐 Physics fsync、Camera 回调写盘、owner 锁内全历史写盘、轮询线程、额外 app.update 或 sleep。K 收满、S10、更新与学习段正常结束/可处理异常时 flush 和 fsync；分段/进展沿用原临时文件、fsync 与原子替换。最近一次 progress 中的 fsynced 是已确认前缀；硬退出可损失缓冲尾、留下不完整 JSON 行，或使磁盘实际可读前缀领先于最近快照。分段及 checkpoint 文件各自在原发布边界生效，单独一条索引不足以证明其余文件已发布。按最新完整 JSON 行、已确认计数、原 namespace/transition、Authority token/receipt、Bridge 物理边界和分段行为摘要交叉核对；最后完整 generation 以 R3-C 指针/manifest 的严格校验为准。未持久化的 Actor 行为或部分 rollout 只能标记缺失，不能补采冒充历史。

**IMPLEMENTED｜故障隔离。** journal 创建/写入/同步失败保留首个 stderr 诊断及错误计数；流出现可能的部分写后停止向该流追加，其他流及原业务继续。进展文件本身写失败也尝试报告 stderr。若存储整体不可用或进程被杀，不保证磁盘上保有诊断。真实优化事务成立与证据全套可审阅分别判读。新增停驻边界的 I/O、目录 stat 和采样消耗真实墙钟；对 Native ACTIVE_OFF 的净影响 **UNKNOWN**。[Journal 实现](../../../../../../../../scripts/environments/_cr12_training_journal.py)

**IMPLEMENTED｜实际减少的增长。** 长程模式没有全程 training.json 重写，不累计 Host.collected_keys；Host.slots 在下个 rollout 开始前移交分段并清空，Host.updates 只留当前/最近一项。当前 K 的模型输入、GAE、Critic buffer、行为验证及上一 K 的防篡改比较保留。Host.stages 与命名空间集合随 Episode 数增长；原 Bridge 的本 Episode blocks/decisions、原 Ledger、原始 journal、R3-C 恢复历史和已发布 checkpoint 也仍增长。没有声称端到端常数内存或设置内存/磁盘停止阈值。

## 资源、恢复与技术配置

**IMPLEMENTED**　按边界读取 psutil 当前进程 RSS 与 Windows 所见 peak working set、可用磁盘；按 Reviewed 更新统计该 attempt 下的文件字节和数量，保存代另外统计文件数、字节和写入用时。D12/s 使用该 rollout 的已收集 K 和采集经过时间（含期间 Episode 交接），业务间隔/秒由 Ledger 求和；Reviewed 用时是原 Actor、Critic 及前后验证的合计。独立 Actor/Critic wall 时间无原计时边界，保留 **UNKNOWN**。GPU 仅在 Torch CUDA 已初始化时尝试读取该设备 total−free，标注 device 和来源。进程独占 GPU 未知；缺测用 null，不能用整卡数据或 Torch allocator 数字替代。无新 GPU 探针。CPU 试验测到的是测试进程及文件系统。

**NATIVE_VERIFIED（历史）**　C3-R2 的 M3/N50 K2、update 1 和 C3-C-C 从同容量恢复到 M2/N4、update 2 均有独立报告。原父子 R3-C 输出完全未写入或移动。本轮只读核对各 24 个 .pt 文件在位，latest 指针的 manifest SHA-256 与实际 manifest 字节相符，分别为 `62b246e97edd66891b1429631b37c059bd84e5a57c1eed8ba77ab75e16207ee4` 与 `92fbcef4724485a7eb8059ec4c03fa1e597bbce9dbafecf667085642ff69f09a`；逐张量读回为原 C3 证据。这些模型位于 ignored logs，Git 并不提供副本。[父代训练](../20261121/LIFECYCLE_MRTA_S3_C3_C_B_R2_STAGE_BOUNDARY_OBSERVATION_AND_NATIVE_TRAINING_RETEST_REPORT.md) · [跨 Actual 恢复](../20261121/LIFECYCLE_MRTA_S3_C3_C_C_NATIVE_CHECKPOINT_RESUME_AND_CROSS_ACTUAL_CONTINUATION_REPORT.md)

**IMPLEMENTED**　fresh 记录无父状态。resume 只有原 state.load 已成功才引用其真实 manifest、generation、目录、全局 update 与 consumed D12；新 attempt 从已恢复的全局计数继续编号。中断时从最近完整发布的优化边界启动新物理 Episode，R3-C 仍记录旧 Episode interruption、RNG 和 progression；不恢复旧 Physics/Binding/Camera，不生成补偿 terminal/reward 或把半个 rollout 算入已更新。保存间隔按全局 update 号，配置有输出时调度末项也保存。短作业若在两个保存点间终止，应从先前完整代恢复，核对其中间观察记录并按新 attempt 区分重采部分。

**DESIGNED_ONLY（P1-B 候选）**　已落盘独立 fresh、TECHNICAL_PILOT / NOT_FORMAL_PAPER_TRAINING 配置。选择 E1/M2/N4 staggered、同一 10/300、seed 20261114，**H=6144 Physics intervals（每 Episode 51.2 业务秒），K=32 D12（每更新 3.2 业务秒），12 次更新，线性 LR 总调度 12**。成功收满为 384 个 D12、4608 个业务间隔、38.4 业务秒；K 不触发 reset，总量小于 H。能覆盖历史 nearest 首次完成的时间量级，on-policy 是否真的完成取决于真实行为。候选 K 低于原 2048，H 低于 staggered 场景 20580。每 4 次更新保存一次，对应 4/8/12，在新 attempt 的 checkpoints/checkpoint_N 下发布；按历史每代约 397 MB，三代约 1.19 GB，另计 journal、分段和文件系统开销。Collector 随 K 扩大，K32 的实际 Native RSS/吞吐待测。原外层合同仍为 PLAY ≤25624 outer/18245 s、owned tree ≤18975 s、constructor 180 s、Stage ≤120 updates/120 s、closing 60 s；这些是管理上限，不是预测时长或新超参。[fresh 配置](../../../../../../../../scripts/environments/configs/cr12_bounded_training_10_300_m2n4_long_pilot_v1.json) · [兼容读取器](../../../../../../../../scripts/environments/_cr12_bounded_training_config.py)

## CPU 验证与下一步

**CPU_VERIFIED**　测试使用 C:\isaacenvs\isaac45_harl 的 CPU 解释器、生产 Bridge/Authority/Ledger、Collector、Reviewed R5 与 R3-C；物理反馈和渲染设备为 CPU fixture。先运行新 journal、旧 NativeHost 的 CPU fixture 及正常完成奖励回归，**7 passed / 238.74 s**；最后对最终 journal 实现运行 4 个直接测试及原 true terminal bootstrap 测试，**5 passed / 84.00 s**。两次有重复用例，不合计独立测试数。开发首轮测试有 2 个失败，原因是新 fixture 传入占位 repository_head，原 Reviewed Authority 正确拒绝。改用实际 git rev-parse HEAD 后通过，保留原失败输出。[首轮失败](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_a_cpu/journal_cpu.txt) · [兼容回归](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_a_cpu/integration_02.txt) · [最终定向结果](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_a_cpu/final_tests.txt) · [测试源码](../../../../../../../../source/isaaclab_tasks/test/test_cr12_training_journal.py)

| 最终 CPU 用例 | 实际结果 |
|---|---|
| 连续与恢复 | 4/8 小容量复用同一生产入口，H36/K2，update 1 对应槽 1–2，update 2 对应 3–4。原 Episode 跨 K；第 3 槽 TIME_LIMIT 用原 pre-reset 值，第 4 槽属于新 namespace。真实发布 update 2 的 16 个文件共 7,410,258 B。测试新解释器严格 load 该代，全局 update 3 消费槽 5–6，登记 1 个中断、补偿 reward=0。两次运行的槽键唯一，无终态/新 Episode 的混写。[逐槽](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_a_cpu/final_tx/test_multik_resume_and_legacy_0/new/A/training_slots.jsonl) · [父更新](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_a_cpu/final_tx/test_multik_resume_and_legacy_0/new/A/training_updates.jsonl) · [新进程恢复](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_a_cpu/final_tx/test_multik_resume_and_legacy_0/B/training_events.jsonl) |
| 行为与数学兼容 | 从分段中真实 raw、logprob 与还原的 bool mask 重算行为 SHA-256，逐槽等于索引和原采样摘要。相同 seed/namespace 的原输出模式与新增模式逐槽比较行为/奖励/key，逐更新比较 Factor 与 steps，并比对发布的 Actor、Critic、Adam、ValueNorm 张量。小容量两次更新均跳过 2 个 padding Actor；原 true success/unrecoverable 用例仍取 TRUE_TERMINATION_ZERO。 |
| 实际 10/300 正奖励 | CPU 合成反馈，H120/K3/一次 S10。三槽键唯一，第二槽 ΔComplete=1、reward=+0.9996，更新总 reward=+0.9988，Actor 样本 [3,2,0,0,0,0,0,0,0,0]，8 个 padding Actor 零步，Critic 一步。新文件成功同步 3 个槽、1 个更新，export_errors 为空。[三槽原件](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_a_cpu/final_tx/test_10_300_completion_in_comp0/completion/training_slots.jsonl) · [S10 原件](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_a_cpu/final_tx/test_10_300_completion_in_comp0/completion/training_updates.jsonl) |
| 资源与存储故障 | 上述 10/300 K3 的 CPU collector 为 3,529,223 B，采集 0.248 s、Reviewed 13.134 s；更新末 RSS=1,085,059,072 B，进程已观测峰值=1,105,285,120 B。GPU 两项均 null。停在 3 个物理间隔的负例产生 0 槽、0 更新。另令槽文件无法打开，原真实 S10 仍返回，progress 中有 slots 导出错误，无 slots 已同步计数；按该证据不可判定完整审阅成功。[部分 D12](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_a_cpu/final_tx/test_partial_d12_and_export_fa0/partial/training_progress.json) · [导出错误](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_a_cpu/final_tx/test_partial_d12_and_export_fa0/fault/training_progress.json) |

**DESIGNED_ONLY｜P1-B 最小验证。** 单独授权后，使用新 attempt 与独立 fresh 技术配置在 M2/N4 原 Headless 路径运行，保留原自然终态、预算与失败收尾；按同一 namespace/transition核对 D12、token、Authority/奖励、Actor/Collector 摘要、S10 与每个发布代。首个历史完成只作时间量级参考。如授权的作业分段，选实际发布的优化代，在新进程用相同 K、总调度、schema 和来源继续；明确区分分支 attempt、interruption 与新 Episode。观察 RSS/显存的归属、输出增长、持续吞吐和可能的 Camera/handoff 失败；不增设触发阈值。历史 K2 collector=2,646,860 B 与本轮 K3=3,529,223 B 表明扩 K 的 buffer 开销需要单列；约千万字节量级的 K32 collector 预算不能代表 57M 参数、Adam、Kit 和渲染的整进程峰值。P1-B 是否获得真实 on-policy 完成、长程稳定性、学习效果均 **NOT_VERIFIED**。

**CONFIRMED｜正式规模限制。** 正式研究起始仍是 E1/M3/N50，同一 10/300 checkpoint 可覆盖不同 Actual。现在的技术 Pair/Station 输入只列 r0/t0、r1/t29、r2/t2 共 3/150，47 项任务在此文件下没有可领取 pair，另 147 对的物理可行性是 **UNKNOWN**。P2 可独立整理正式任务输入，之后才有依据开展覆盖 N50 的正式训练与同协议评估。此次无新增研究功能、物理门槛或参数冻结。[现有技术 Pair 文件](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_technical_validation_pairs_v1.json)

| 辅助证据 | 定位 | 范围 |
|---|---|---|
| 当前生产改动 | 上述 Native Host、run 入口、连续 Driver、TrainingConfig、TrainingJournal，另有独立 JSON 与直接 CPU 测试 | 新增诊断只从现有提交边界读数据。默认 C3 行为与旧审阅输出可继续使用 |
| 本地 CPU 输出 | [最终 10/300 进展快照](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_a_cpu/final_tx/test_10_300_completion_in_comp0/completion/training_progress.json) · [连续运行进展](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_a_cpu/final_tx/test_multik_resume_and_legacy_0/new/A/training_progress.json) | fsynced、export_errors、last_reviewed_update、latest_checkpoint，测试目录受 logs 忽略规则影响 |
| 历史 Native | [R1 nearest 完成奖励](../20261121/LIFECYCLE_MRTA_S3_L2_B_A2_R1_CPU_PREFLIGHT_FIXTURE_REPAIR_AND_NATIVE_RETEST_REPORT.md) · [统一容量 CPU 历史](../20261121/LIFECYCLE_MRTA_S3_C3_C_A_10_300_UNIFIED_CAPACITY_TRAINING_INTEGRATION_REPORT.md) | 外部 nearest 与 on-policy 是不同的行为来源。CPU 的合成位置/帧与本机资源不能替代 Native 长训练观测 |

本轮至此停止，等待 GPT 独立 Review。
