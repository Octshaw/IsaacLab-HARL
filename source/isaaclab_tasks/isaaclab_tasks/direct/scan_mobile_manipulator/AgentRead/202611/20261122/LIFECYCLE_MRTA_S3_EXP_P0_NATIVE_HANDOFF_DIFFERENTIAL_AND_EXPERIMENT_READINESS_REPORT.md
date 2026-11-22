# S3-EXP-P0 Native Handoff Differential and Experiment Readiness Report

2026-11-22 · Lifecycle-aware Dynamic MRTA · 只读差异审查

**NATIVE_VERIFIED｜直接触发已定位。** 两次末项都是 r0/t0，Physics 10495 取得 fresh RGBA 并请求 OFF。11 月 14 日进入 10525 的 handoff 时还剩 2.094 s，当前回调释放后主线程消费第 30 个渲染机会，确认 OFF。11 月 21 日到同一边界时原 30 s 已用完，10525 的 owner 尚未释放，主线程未进入该次 OFF 观测。**UNKNOWN｜**额外墙钟耗时不能唯一归因于 Ledger、磁盘、线程调度或 SDK。**CONFIRMED｜**当前可继续筹备正常训练；正式 M3/N50 执行输入与长程证据管理比修改 W5 更直接影响论文实验。

**CONFIRMED｜审查范围。** 本轮开始时 main@893dd77a318cb922add1e620453fca3137e89353，领先本地 origin/main 引用 3 个提交，暂存区为空。起点已有 Runtime/Camera/Bridge、模型、fixture、导航及未跟踪 C3/A1 配置和训练代码等改动，另有一项旧文档副本删除。本报告用两个 attempt 的冻结输入确定执行版本，用当前工作树判断现有接口。本轮新 App、物理实验、训练更新和生产代码改动均为 0。只更新本报告和两份导航，父子 checkpoint 及原失败报告均保留。

## A. Handoff 定向对照

### 冻结身份和与故障有关的代码

**CONFIRMED｜**两个 preflight 的 profile、任务/合法 pair 与站位、motion、geometry、后端、GUI 观测、wait policy、资源 limits、安装源码/资产摘要一致。场景为 staggered E1/M2/N4、nearest；场景 SHA-256 为 `74cc14b45f956e8105515e3cf6526626fd684d4c8c51c42519482cba8910d3`，控制修订为 `mobile_shared_initial_anchor_policy_v1`。两次都使用原 CR12 mounted controller、同一任务目标与独立 r0 Camera product。直接输入从 214 项增至 222 项，其中 **48 项同路径内容变化、8 项新增、0 项旧路径缺失**。顶层变化涉及运行组、私有配置、请求/CPU/直接输入摘要及 nearest_reward_ledger。下表是故障路径相关文件的 SHA-256 前缀；比对旧端时对表中共有 Python 文件核实了与 0da87602 的文件内容相符（计入工作树换行），新端核实当前文件字节。这个提交仅用于复原对应文件。[11-14 冻结输入](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/preflight.json) · [11-21 冻结输入](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/preflight.json) · [全量冻结差异列表](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/repro/freeze_comparison.json)

| 直接来源（CONFIRMED） | 11-14 → 11-21 | 与此边界的关系 |
|---|---|---|
| _cr12_failure_closeout_contract.py | 6903b64e08 → 6903b64e08 | ACTIVE_OFF 的状态筛选、30 s 原点及 selected-min 计算相同。 |
| _cr12_multi_robot_handoff.py | 09d558a137 → 9904e8f911 | 差异为主服务完成后的 bounded pause 和结束时的 probe goal 标签；本次在进入主服务前 TIMEOUT。 |
| _cr12_camera_capture.py / _cr12_multi_robot_camera.py | 28e9a61613 → 21fc721ec9 / e1da438c39 → 0258ccf2b7 | 移动多请求/配额与按实际机器人数量管理 Camera 的代码有变化；本窗口两边使用相同 OFF 读回、机会来源和确认条件。 |
| _cr12_multi_robot_runtime.py / _cr12_multi_robot_bridge.py | 4080f6beec → a0f96b14ae / 8ce46a8fed → 46dfae2a75 | 实际规模、诊断、学习 owner 路径和主服务分派扩展。R1 启用 nearest 的 admission、finalize 后 settlement 及后继 OPEN 观测。 |
| _cr12_multi_robot_control.py / _cr12_arm_positioning_session.py | a769b36090 → a2313cdd14 / e505dccfe3 → 16a384c4f6 | 存在分段参考、定位预算/会话差异；两份末段实际相位与请求里程碑一致。 |
| _cr12_nearest_reward.py / staggered nearest 配置片段 | 新增 f2dfb97b96 / d1181e6319 | 只在 R1 启用。模块落在真实业务调用链，是否造成预算耗尽另见 Q7。 |

### 末项时间线

**NATIVE_VERIFIED｜**按各自 run/episode、r0/t0、claim_token=2、request/goal/capture、slot 和 Physics 边界关联。两次均从 Physics 4562 绑定并开始运输，7974 到站并进入 ARM_POSITIONING。10494 在 hold 条件下 ON，10495 从 `/World/CR12_0/link_6/SingleViewCamera`、`CR12_R0_Capture` 收到 source frame 10519、ReferenceTime 10519/30，rendering time 87.458338 仿真秒。同一步请求 OFF、转入 HOLD_OFF。下表时间为各次运行自身的单调时钟秒，跨运行比较以各自原点作差。[11-14 业务事件](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/demo_events.jsonl) · [11-21 业务事件](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/demo_events.jsonl)

| 观测（NATIVE_VERIFIED） | 11-14，最终 4/4 | 11-21，最终 3/4 |
|---|---|---|
| 10495 OFF 请求，原始 #1630512 | close_boundary.wall_time=282609.203；deadline=282639.203 | close_boundary.wall_time=286647.171；deadline=286677.171。诊断 off scope start #1630511 为 286647.187，两者差 0.016 s |
| 10496 / 10514 开始等待时 ACTIVE_OFF 剩余 | 29.907 / 12.297 s | 29.890 / 10.312 s |
| 10523 / 10524 开始等待时 ACTIVE_OFF 剩余 | 4.000 / 2.953 s | 1.812 / 0.859 s |
| 10524 READY 后 OFF 观测 #1635135 | 29 次机会，29 quiet，frame 10548，尚在关闭 | 同为 29/29、frame 10548。release 内存发布于 286677.031 |
| 10525 budget / wait_end | 282637.109 采样，剩 2.094 s；282637.921 READY，耗时 0.812 s。#1635291 当前 release → #1635292 READY → #1635293 主服务 | 286677.171 采样，剩 0.000 s；286677.203 判 TIMEOUT。0.032 s 为记录的经过时间，actual_timeout_s=0 |
| 第 30 次机会与完成 | #1635294 在 **Physics 10525** 消费 viewport token，frame 10549，30/30、SUCCEEDED_OFF。#1635295 结束 OFF，#1635296 开始 completion_tail，单调时钟 282637.937；confirmed_wall_time=1794641694.8350239 | 无同边界主服务、机会消费或 confirmed=true。数据已取得，最后持久化状态 CAPTURE_CLOSING |
| 下一完整边界 | 10526 / 87.716671 s；#1635418 guard revision 63868，#1635419 第 877 块 (10514,10526] finalize；#1635420 exact receipt，#1635422/23 双退役，#1635425 唯一 terminal ACK | 876 个完整 D12 止于 10514；末槽仅记 10 个业务间隔，第四笔 Complete/奖励/退役和 terminal ACK 均未发生。前三笔有效正奖励与 3/4 保留 |

### 八个问题的判定

1. **Q1 · NATIVE_VERIFIED**　最后一次 OFF 在 11-14 的 **10525 主服务**确认，Authority 在 **10526** 发布完成。OFF 当时为禁用读回、独立 observer 有效、无 close error，机会总数至少 30 且连续 quiet 至少 6。实测最后 30 次均 quiet。两次的第 1–29 次机会来自 OFF baseline 之后、同 Stage 的全局 viewport 新 frame 10520–10548，每个 outer 最多消费一次；quiet 表示该次没有新增 owned-product completion。渲染事件通知、仿真步和已消费机会分别计数。[Camera 机会与确认逻辑](../../../../../../../../scripts/environments/_cr12_camera_capture.py)
2. **Q2 · NATIVE_VERIFIED**　从真实 close boundary 到 10525 的预算采样，成功运行经过 **27.906 s**，失败运行经过 **30.000 s**。11-21 的 10524 仍获 READY，但至下一次采样已走完余额。29 个可配对回调（10496–10524）从 callback_entry_at_s 到 owner_released_at_s 的各段时长之和是 **25.985 / 27.172 s**，其中 entry 至 source_capture_completed 的总和为 **9.876 / 10.905 s**。这些是含调度的经过时间；部分差值已出现在回调内部，不能从中分解磁盘、GPU 或线程成本。
3. **Q3 · CONFIRMED / NATIVE_VERIFIED**　预算取当前绑定、当前代、未退役且处于 closing 的 Camera，其 deadline 为 **close_boundary.wall_time + 30 s**；remaining=max(0,deadline−sampled_at)。不使用 Unix requested_wall_time、仿真秒、图像到达时间或上一个 outer 的剩余值重新起算。两次 10525 均选 r0 当前请求，r1 旧终态/退役 scope 均被排除。成功运行 10526 时 r0 OFF 已结束，改由 completion tail 等活动项与 W5 比较，此次选中 W5。未见误选已完成 scope。[预算实现](../../../../../../../../scripts/environments/_cr12_failure_closeout_contract.py)
4. **Q4 · NATIVE_VERIFIED**　11-21 同时存在两项证据缺口。OFF 仍缺第 30 个实际消费机会；主线程也尚无 10525 的当前 source 与 release。TIMEOUT 快照中 pending=0、OUTSIDE_STEP、current_clock=true，owner_token=10525、锁仍占用，entries/exits=10525/10524，已发布 release 属于 10524；current_source、release_clock、callback_outer、accepted_exit_sequence 均未就绪。handoff READY 后才可进入 after_outer_update 观察 OFF。底层是否已有一个尚未消费的渲染通知为 **UNKNOWN**。[原 TIMEOUT 谓词](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/repro/last_native_boundary.json) · [主线程顺序](../../../../../../../../scripts/environments/_cr12_multi_robot_handoff.py)
5. **Q5 · CONFIRMED / NATIVE_VERIFIED**　W5 是每次正常 handoff 的候选上限。11-21 采样时它的 deadline=286682.171，当前 OFF 的 deadline=286677.171。原代码取所有活动项剩余时间的最小值，选得到 0；没有再追加 5 s 的分支。11-14 同一位置也选择 ACTIVE_OFF。
6. **Q6 · NATIVE_VERIFIED**　前 29 次消费与 ON/OFF 业务步骤一致。10525 时，11-14 回调释放、主服务、OFF 观察、完成尾段依次持久化；11-21 只有 outer_return #1635153、budget #1635154、wait_begin #1635156、TIMEOUT #1635161，随后进入失败收尾。等待开始时部分回调与主线程事件的 journal 顺序本就有穿插，序号不能解释线程耗时。
7. **Q7 · CONFIRMED / UNKNOWN**　A1 在主线程 OPEN/admission 开始 Ledger，在每个完整 D12 原 Authority finalize 返回后同步 settle、序列化并打开/追加/关闭 JSONL；有完成才在下一 OPEN 写对应行。OFF 窗口内 10502、10514 结算第 875、876 槽，两笔均为时间成本。失败的 10525 是第 877 槽内部，此处没有 finalize 或第四笔写盘。10502→10503 和 10514→10515 两对 wait_began 差分别为 0.969/0.953、0.828/0.922 s（旧/新）；这些区间还包含其余执行与调度。无每笔 Ledger I/O 的起止、无只切换 Ledger 的配对运行；不能把 2.094 s 差额归给 Ledger。[Bridge 调用位置](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [Ledger 记录器](../../../../../../../../scripts/environments/_cr12_nearest_reward.py) · [本次原始收据](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/nearest_reward.jsonl)
8. **Q8 · CONFIRMED / UNKNOWN**　既有“活动预算取最小值、释放未齐则拒绝继续”的机制足以解释本次**直接触发**。11-04 c3261 为 t0 运输、r1 idle、旧 1 s 合同，TIMEOUT 后才有当前 release；当时实际剩余/等待分解不完整。11-05 c6683 虽也在最后 t0 关闭且 owner 未释放，选中的是正常 1 s，ACTIVE_OFF 尚剩 13.797 s、current_source=true，迟到 release 比正常 deadline 晚 0.344 s。后续 W5 在旧共享场景有完整成功。**SAME_ERROR_CATEGORY** 成立；**SAME_FAILURE_BOUNDARY** 仅共同定位到 current-boundary handoff，Physics、活动预算和谓词现场不同；**SAME_TRIGGER_CAUSE** 未获支持，11-05 与本次的限制项已证实不同。哪种底层工作使这次窗口变慢为 **UNKNOWN**。[11-04 原边界](../20261104/CR12_SHARED_TASK_SPEED_MARGIN_IMPLEMENTATION_AND_RUNTIME_REPORT.md) · [11-05 原预算](../20261105/CR12_ACTIVE_SCOPE_AND_FAILURE_CLOSEOUT_IMPLEMENTATION_AND_RUNTIME_REPORT.md) · [W5 后的运行](../20261105/CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md)

**DESIGNED_ONLY｜处置建议。** 目前无需改生产代码。若后续正常实验重复命中该边界，优先使用现有分相时钟；如仍不足，再考虑只给 Ledger 写入和主服务消费记录耗时。当前没有证据支持修改 30 s、W5、OFF 机会数、Controller 或 Complete 守卫。

## B. 已有 Lifecycle 证据

| 范围 | 等级 | 实际能力和限制 |
|---|---|---|
| 固定底座 E1/M2/N1 | **NATIVE_VERIFIED** | A 已 ON 后受控取消、无数据、确认 OFF，持有原 claim 真实退出并 clear，Authority Release/收据后退役；B 新 Claim 同一任务，真实采集、Complete、共同 ACK。终态 failed_pairs 全 false。外部指定取消，不能据此判定自主 NO_PROGRESS。[固定双机原报告](../../202610/20261009/CR12_CONTACT_FRESHNESS_PRECISION_AND_HANDOVER_RETEST_REPORT.md) |
| H2 E1/M2/N4 六组 | **CPU_VERIFIED** | 同一 CPU 位置模型、nearest 和 H=60 s，恢复 / 持续占有两方法：正常均 4/4、9.4 s；短暂停顿均 4/4、9.7 s，误释放 0；持续卡滞为 4/4、12.0 s 对 3/4、H 内未完。恢复组原 Authority 释放 r1/t0，r0 取得新 Claim 并完成；持续占有组保留 owner。六组仅为已有模型案例，本轮无重跑。[六组模型结果](../20261105/LIFECYCLE_STALL_RELEASE_REASSIGN_PILOT_REPORT.md) |
| 移动双机正常任务 | **NATIVE_VERIFIED** | 11-14 nearest 真实 4/4、唯一 terminal ACK；11-21 真实 3/4、三笔同槽 +0.9996、交付退役及下一 OPEN。11-14 原流 verified/complete=true/true，11-21 为 true/false。两次均未演示自主故障接手。[4/4 报告](../20261114/CR12_INITIAL_ANCHOR_TRUST_NARROWED_NATIVE_DEMO_REPORT.md) · [3/4 与奖励报告](../20261121/LIFECYCLE_MRTA_S3_L2_B_A2_R1_CPU_PREFLIGHT_FIXTURE_REPAIR_AND_NATIVE_RETEST_REPORT.md) |
| 移动 H2 方案与局部接口 | **DESIGNED_ONLY / CPU_VERIFIED** | 11-09 方案选择合法 r0/t0、Camera ON 前扰动定位参考，以原 monitor 取得 NO_PROGRESS，保持当前 owner 退出，再 Release 和新 Claim。定位/路线候选和桥接设备替身有局部 CPU 证据；替身的 5 receipt、4 Complete、1 Release 不能证明真实移动 Camera 能无数据退役。[H2 原生设计与局部 CPU](../20261109/CR12_H2_NATIVE_STALL_RELEASE_REASSIGN_PLAN.md) |
| 当前移动 Camera 无数据取消 | **CONFIRMED 静态缺口 / NOT_VERIFIED 端到端** | boundary_facts 可表达 ON 前 updates_off、无 custody；通用 eligible_to_retire 能表示 has_data=false，但要求当前请求身份、实际 hold 与独立 OFF。移动多请求 retire_request 在没有 accepted snapshot 时仍抛 camera_rearm_custody；team 的 resource_healthy 还要求 request.failure is None，prepare_completion 要求 SUCCEEDED_OFF 与 custody。未发现完整的“当前绑定、未 ON 取消、无图 exact Release 收据退役并可重用”生产路径。只影响相应 H2 研究分支。[移动 Camera team](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) · [设备退役](../../../../../../../../scripts/environments/_cr12_camera_capture.py) |
| Failed-pair 与 mask | **CONFIRMED 已实现 / CPU_VERIFIED** | Authority/replay 将 prior 与 new failed pairs 作 OR，同 Episode 累积，mask 排除、Episode reset 清空。Release 和 new_failed_pairs 是不同事实，需核对本次取消是否提交具体 pair 失败证据。H2 模型则采用临时抑制、2 s 冷却、每 pair 最多两次尝试，六组最终 failed_pairs 为空。固定底座受控取消也无永久失败标记。v0.2 默认有执行失败证据并 Release 后在本 Episode 禁用该 pair，下 Episode 清除；同 Episode reopen 需有上下文变化和明确证据。通用 reopen 及移动真实失败→标记→跨机完成 **NOT_VERIFIED**。旧 all-robots-failed 不足以替代对静态可行集合与恢复可能性的审阅，不因一个 pair 失败宣告任务不可恢复。[Authority 定义](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_lifecycle_transition_contract.py) · [协议](../20261116/LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md) |

## C. 10/300 正式训练与评估准备状态

| 审查项 | 等级及判断 |
|---|---|
| 训练入口、固定 K 与多次更新 | **CONFIRMED / NATIVE_VERIFIED（短程）**。run_cr12_native_bounded_training.py 接收 attempt、--config、可选 --execution-file；使用受管 Headless D3D12、enable_cameras、CPU learner。每个 update 收满 K 个完整 D12，驱动在真实终态保留末槽、ACK/pre-reset bootstrap 并交接新物理 Episode，在非终态沿用原 Episode，再做 Reviewed S0–S10。循环按 config.updates 运行。4/8 小容量有 H24/K3、6 槽/两更新的 Native 证据；10/300 有 M3/N50 K2→全局更新 1→父 checkpoint 及新进程 M2/N4 K2→全局更新 2→子 checkpoint。10/300 长程多更新稳定性、收敛、策略优势均 **NOT_VERIFIED**。[训练入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [固定 K driver](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py) |
| K、H、更新数 | **CONFIRMED**。K 是每更新完整 D12 个数，H 是每 Episode 的 Physics 间隔，决策间隔 12、Physics 120 Hz。训练入口实例化 Cr12LearningProfileV1，train_args(config.rollout) 对原在线 collector_capacity=2048 做硬校验，故当前 **1 ≤ K ≤ 2048**。H/updates/schedule 需正整数，H 可被 12 整除且不超过场景业务预算；K 可跨 Episode，更新数加已完成进度不得超过冻结 schedule。M2/N4 场景上限 20580；Layout-B 训练以显式 H 推导源/关节/请求容量，另受实际 PLAY/owned 墙钟与 outer 额度约束。两次 C3 pilot 均冻结 PLAY 25624 outer / 18245 s、owned tree 18975 s、closing 60 s；每个更新的计算、保存以及 Episode 换代都消耗同一作业的墙钟。两个 10/300 技术配置均 H120/K2/每次 1 更新/总调度 8。子代已完成 2，按原语义最多再取 6 次×2 槽，仅 1.2 业务秒。技术配置无从一个新 Episode 自然覆盖数千 Physics 的扫描过程。正式 fresh 配置的 K、H、总调度待定。[K 上限来源](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_learning_profile.py) · [配置校验](../../../../../../../../scripts/environments/_cr12_bounded_training_config.py) · [Layout-B 训练场景](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py) |
| 资源与长程记录 | **CONFIRMED 源码 / UNKNOWN 长程成本**。Host.slots、collected_keys、stages、updates 随运行保留，save 多次原子重写全量 training.json；Bridge 还保留本 Episode 块与决策，高频原始 journal 持久化。每个启用输出的更新另写并验证 checkpoint，当前父子约各 397 MB。R2 K2 collector 为 2,646,860 B；短测进程峰值工作集约 6185 MiB，GPU 数值是整卡离散样本。两次 GUI 轨迹各约 6.7 GB。没有证据把短测峰值、GUI 吞吐或每代固定大小直接外推为正式 Headless 配额。需要按 update/Episode 观测 RSS、可区分来源的 GPU 用量、D12/s、I/O/磁盘、保存耗时、Stage 替换后基线及失败尾部；持续泄漏、独占 VRAM 峰值均 **UNKNOWN**。[Host 累积与保存](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py) · [R2 测量](../20261121/LIFECYCLE_MRTA_S3_C3_C_B_R2_STAGE_BOUNDARY_OBSERVATION_AND_NATIVE_TRAINING_RETEST_REPORT.md) |
| 中断恢复 | **NATIVE_VERIFIED**。原 R3-C 在 S10 静止边界保存同一 10/300 schema 的 Actor/各自 Adam、Critic/Adam、ValueNorm、RNG、顺序种子、LR 与累计进度。可从最近已发布且通过校验的完整优化 checkpoint 启动新物理 Episode，记录旧 Episode 中断与新 namespace；无中段原位续接 Physics、未完成 rollout 或 Camera 请求的证明。跨 Actual 使用同一学习参数；不得把 K、schedule 改写后称为原续训。正式作业还需明确选用哪个已完整发布代、保存频率和失败尾部。[父子 Native 恢复](../20261121/LIFECYCLE_MRTA_S3_C3_C_C_NATIVE_CHECKPOINT_RESUME_AND_CROSS_ACTUAL_CONTINUATION_REPORT.md) |
| M2/N4 可直接提供的业务 | **NATIVE_VERIFIED / CPU_VERIFIED**。固定四项场景可供正常 nearest 扫描、同场景策略采样、D12/Authority/交付与 mask 对照。L2-A 以真实学习软件链在 CPU 获得 10/300 on-policy 正奖励；A2-R1 用外部 nearest 在 Native 得到正奖励；两次 10/300 Native K2 的四槽均无 Complete。同一 10/300 原生 Actor 的有效 mask/logprob→Complete→Ledger→Collector/更新仍 **NOT_VERIFIED**。M2/N4 适合长程入口的技术验证。[L2-A](../20261121/LIFECYCLE_MRTA_S3_L2_A_NORMAL_TASK_COMPLETION_AND_LEARNING_REWARD_INTEGRATION_REPORT.md) |
| M3/N50 正式任务与静态输入 | **CONFIRMED 接口 / NATIVE_VERIFIED 前缀 / UNKNOWN 完整可执行性**。真实 Stage、3 台 CR12、50 个任务、3 个独立 Camera 和短采样均已有。Layout-B 入口缺显式 Pair/Station 文件会直接报错。现有 TECHNICAL_VALIDATION_ONLY 仅列 (r0,t0)、(r1,t29)、(r2,t2) 三对；其他 147 对无物理判定，47 项任务在该 map 无可领取 pair。N19 中前两对分别在 940、905 到站；r1 后续在 4018 高构型命令被拒，r2 是 4016/5880 运输前缀。三对亦无全部扫描成功证据。可据此做注明范围的前缀开发；若论文要比较完成 N50，需有可追溯、覆盖所需任务的正式可行 pair 与执行站位，对未覆盖项保留未知。无需穷跑 150 对。[现有三对的输入与来源](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_technical_validation_pairs_v1.json) |
| Baseline 与消融 | **CONFIRMED 入口 / NOT_VERIFIED 正式比较**。移动共享入口 run_cr12_shared_evaluation.py / supervise_cr12_shared_evaluation.py 与 ProposalProvider 可复用；provider 支持 nearest 与 seeded_random，现有 random 要求 seed=17，共享评估 profile 默认 method=nearest，provider 的两种选择不代表两个现成 CLI 模式。staggered GUI nearest 已有真实业务证据。仓库另有 greedy solver，旧 N50 proxy 的 random、nearest/greedy、冲突与 cooldown 消融及旧 W1 冻结部署均有各自后端和协议。B 表的 persistent-assignment 是具有成对扰动的 CPU 消融。未查到同一正式 N50 Native 协议下的 10/300 冻结评估与全套对照结果。正常场景可先做共同 mask/Resolver/Authority/H 的策略对照，再单独定义具体 Lifecycle 信息消融；动态持续占有对照须保留相同停止保护。[规则策略实现](../../../../../../../../scripts/environments/_cr12_shared_evaluation_provider.py) · [历史实验总览](../20261110/MRTA_CURRENT_STATE_AND_REMAINING_WORK_REVIEW.md) |
| 动态失败与多实例 | **CPU_VERIFIED / NATIVE_VERIFIED（受控取消） / DESIGNED_ONLY（移动 H2）**。已有证据见 B。若主张移动机器人自主恢复，尚需补该层真实数据；正常训练可独立进行。多 seed、多 taskset 需要一个小型运行清单绑定训练/验证/测试拆分、learner 与 solver seed、taskset/执行图摘要、初态、Actual、统一 capacity 和 checkpoint、共同 H 与运行身份，再按 Episode 成对汇总完成率/AUC、makespan 及删失、路径/负载、故障、Release、重分配和 DVM。训练 seed 已可配，Layout-B loader 当前绑定特定几何及有序 3/50；单改 seed 或文件名无法得到新任务集。样本数、具体消融及统计方法待研究者决定。[v0.2.1 研究规模](../20261116/LIFECYCLE_MRTA_S3_RESEARCH_SCALE_SCOPE_AMENDMENT_V021.md) · [v0.3 统一容量](../20261116/LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md) |

### 建议实施顺序（DESIGNED_ONLY，待审阅）

1. **P1 · 先让现有入口能交付一段可复核的长程训练记录。** 沿用一个 10/300 Headless owner 和固定 K driver。先核算 fresh 配置的每 Episode 物理时间、K×更新数、PLAY/owned 预算与 checkpoint 磁盘量；在原 D12、S10、已有分段计时处采样吞吐、内存、磁盘。给长作业提供追加式逐槽记录和小摘要，避免每槽重复写全部历史，保留原始来源键、收据与失败前缀。将完成代指针与中断后续接纳入同一小入口。技术验收可使用 M2/N4 的正常业务，明确观察 on-policy 正奖励或最后真实边界；不以取得正奖励作为退出条件。
2. **P2 · 正式 M3/N50 输入与持续训练。** P1 期间即可整理正式 Pair/Station 来源和任务覆盖。由研究者选定正式输入、K/H/总调度、资源和保存节奏后，从同容量 fresh 调度开展训练，按完整 S10 保存与恢复。N50 全任务完成率的论文结论依赖正式执行覆盖；不会阻断 M2/N4 或标注范围的接口验证。
3. **P3 · 正常任务的配对评估。** 用冻结的同一容量 checkpoint、共同实例/H/控制与终态规则比较 learned、nearest 和已支持的规则策略；保留失败和删失，再作单因素 Lifecycle 消融。先能复用一个实例开展公平对照，再扩矩阵。
4. **P4 · 动态失败分支。** 复用固定底座接手和六组 CPU 结果。只有目标确为移动 H2 时，才实施无数据取消→安全退出→exact Release→新 Claim 的局部接口及相应扰动对照。reopen 等新研究规则另待决定。
5. **P5 · 扩展样本。** 从 P1 起登记 seed/实例和拆分，P3 后扩成多 seed、多 taskset、不同 Actual，保持同一容量 checkpoint 合同；报告跨实例波动与置信区间，D12 不作独立样本。长程稳定性、效果和真实动态恢复各取本层数据。

### 辅助证据定位

| 结论／检查项 | 文件位置 | 关键字段或定位 | 用途及限制 |
|---|---|---|---|
| NATIVE_VERIFIED · 两次 OFF 原始顺序 | 两组 attempt_01 内的 probe_trace.jsonl；由上述 demo_events.jsonl 的 r0/t0 Camera ON journal_receipt.byte_end 定位 | 11-14 字节区间 [6677827354,6706066926) 至 ACK；11-21 [6689385375,6716591621) 至 failed_closeout_begin，跳过起点不完整行。按 event、outer_id、journal_sequence 核对 | 每次约 27–28 MB 的末段窗口；未全量扫描、复制或重归约原始流 |
| NATIVE_VERIFIED · 完整度 | [成功独立复核](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/m2_independent_review.json) · [失败独立复核](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/m2_independent_review.json) | result.verified / complete / business.tasks；原 TIMEOUT 的 predicate_snapshot | 前缀与全队结论分别保留；原始 logs 仅本机可取 |
| CONFIRMED · 历史结论边界 | [11-09 阶段交接](../20261109/MRTA_STAGE_SUMMARY_AND_HANDOFF.md) · [11-10 状态复核](../20261110/MRTA_CURRENT_STATE_AND_REMAINING_WORK_REVIEW.md) | 固定/移动、模型/Native、旧代理和当前协议 | 后续 C3/L2 已补齐的训练和奖励能力按最新报告计 |
| NATIVE_VERIFIED · 原父子代 | [父指针](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/checkpoint_1/latest.json) · [子指针](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/checkpoint_2/latest.json) | 已发布 generation 与 C3 报告的 manifest 摘要 | 本轮只读指针与历史收据，未加载张量或改写 checkpoint |

本轮止于文档交付，等待 GPT 独立 Review 和用户决定。
