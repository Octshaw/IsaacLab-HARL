# S3-L2-A Normal Task Completion and Learning Reward Integration Report

2026-11-21 · **CPU_VERIFIED** · **CPU_SYNTHETIC_PHYSICAL_FEEDBACK** · 本轮 Isaac/Native App **0 次**。

真实 10/300 HAPPO Actor 在 staggered M2/N4 CPU fixture 中采样并取得 r1/t3 的绑定。生产 Camera 状态机接收模拟 RGBA 后，Authority 在第二个 D12 确认首次 Complete；团队 Ledger 与集中 Critic 均在该槽收到 **0.9996**。第三槽看到 t3 已完成，任务不可再次领取，奖励恢复为 **−0.0004**。三个完整槽由原 R3-B 驱动到 S10。另用 nearest 和独立的原版业务 Ledger 验证了首笔非终态交付；其动作没有进入 Actor 历史。**未发现需要修改生产 Complete、Reward 或 Collector 的接口错误。** 当前缺少的实证，是同一笔真实 Native 扫描完成和 10/300 on-policy 正完成项在同一训练事务中对上。[测试源码](../../../../../../../../source/isaaclab_tasks/test/test_cr12_normal_completion_reward.py) · [定向 CPU 运行记录](../../../../../../../../logs/scan_assignment/20261121_s3_l2_a_normal_completion_cpu/cpu_tests.txt)

## 基准与实施范围

仓库 `E:/Project/IsaacLab_HARL`，分支 `main`，起止 HEAD `893dd77a318cb922add1e620453fca3137e89353`，领先本地 `origin/main` 引用 3 个提交，暂存区为空。本轮新增一份 CPU 集成测试、本文、两处导航条目，另保留一份小型测试输出。下文盘点的训练入口、配置、Camera/Bridge/Runtime 等改动以及 11 月 18 日历史副本删除均在本轮开始时已存在。生产代码、外部 SDK、任务文件、模型和物理控制没有本轮修改；研究与执行硬约束净增量为 0。

继承 S3 协议 v0.2、研究规模 v0.2.1 与 bounded Independent HAPPO v0.3。R1/R2 提供 capacity 身份、显式 validity 和双坐标动作，R3-A/B/C 提供历史、Reviewed 更新与完整 checkpoint。C1 保留末槽、终态及 pre-reset 语义；C3-A 提供固定 K、多 Episode driver。C3-B-R1 已验证小容量 M2/N4 Headless 更新；C3-C-A 已验证 10/300 CPU 跨 Actual 恢复；R2 和 C3-C-C 已分别在 M3/N50 与从其父代恢复的 M2/N4 上完成 K2 和 S10。两次 Native 训练的四个槽均无 Complete。10/300 是当前开发容量，M2/N4 是历史有完整扫描证据的验证场景，正式研究起始规模仍为 E1/M3/N50。[协议 v0.2](../20261116/LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md) · [研究规模](../20261116/LIFECYCLE_MRTA_S3_RESEARCH_SCALE_SCOPE_AMENDMENT_V021.md) · [容量修订](../20261116/LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md) · [R2 报告](LIFECYCLE_MRTA_S3_C3_C_B_R2_STAGE_BOUNDARY_OBSERVATION_AND_NATIVE_TRAINING_RETEST_REPORT.md) · [C3-C-C 报告](LIFECYCLE_MRTA_S3_C3_C_C_NATIVE_CHECKPOINT_RESUME_AND_CROSS_ACTUAL_CONTINUATION_REPORT.md)

## 正常完成链与两种行为来源

| 边界 | 实际生产调用与责任 |
|---|---|
| Proposal、Resolver、Claim | BoundedTrainingEpisode.select 用当前 Actor 在当次真实行的 historical mask 下采样，保存 capacity raw 与 logprob，通过 codec 映射到 Actual，再由原 Resolver 给出结果。nearest 走独立求解器分支。Bridge 检查同一 OPEN/P2，胜者通过原 preclaim，facade 提交 Claim，Execution Adapter 创建含 robot/task/episode/claim/goal/capture 身份的 binding。有效分配和后续 forced Continue 都不替换历史策略动作。[桥接](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [策略与 driver](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py) |
| Transport、定位、Hold | Runtime 依该 binding 下发原路径，消费原生状态反馈，在定位/保持及图形反馈满足既有条件后才调用 Camera ON。CPU fixture 只提供受控姿态、时钟、到位和保持反馈；实际运输和真实曝光取历史 Native 证据。[执行 Runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) |
| Fresh RGBA 与完成候选 | 单机 Camera owner 按 ON 后独立 Render Product 的新帧与源时间验证新鲜度；team.accept_snapshot 比对产品、Camera prim 和完整请求身份。FSM 接受并保有 RGBA，确认关闭至 SUCCEEDED_OFF。Runtime 等待最终 hold 反馈并在完整 D12 边界提交候选；图像文件写出本身不提交完成。[Camera owner](../../../../../../../../scripts/environments/_cr12_camera_capture.py) · [双机 Camera/FSM](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) |
| Authority Complete | Bridge.finish_block 校验 12 个实际业务间隔、当前物理边界、无待决关节指令、连续 hold 及已确认 OFF。prepare_completion 取同一请求的 custody/revision，在 completion_guard 内由 Adapter.record_pending/build_report 提交；port.finalize_execution_transition 原子发布生命周期结果。首次成功后该 task 为 COMPLETED，已完成任务的 ownership 清为 −1。[Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [Execution Adapter](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_execution_adapter.py) |
| Ledger、ACK、Retire 的顺序 | 学习路径在首个 business origin 或后续 OPEN 记录 admitted publication；finalize 返回后，**先结算 Ledger，再 ack_authority_deliveries**。每张 exact delivery receipt 仍引用同一 Authority result、binding 与 custody。原生 on_delivery 可保存原图，随后 Camera retire、Adapter retire。全队成功还会逻辑 rebuild；facade.finish_pending_step 处理终态历史，Collector 绑定结果。单任务交付 ACK 与整队 terminal ACK 分开计数。[Bridge 收尾](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) |
| 奖励与去重 | 原 Ledger 仅接受当前 domain 已发布的原始 outcome，检查 admitted owner、completion_signals、completed_tasks 和 TASK_COMPLETED 事件一致。消费键含 env、episode、transition、facts token 与 Authority receipt；另按 (env,episode,task) 防止同一任务重复奖励。12/120=0.1 s，每槽扣 0.0004，计算式为 **ΔN_AuthorityComplete − 0.004 × Δτ_seconds**。ACK、保存 PNG、退役与逻辑重置均不再发奖励。[Reward Ledger](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_learning_contract.py) |
| Collector、Critic 与下个窗口 | BoundedRewardEvidence 保留原 Ledger receipt、namespace 和 effective 结果。append 核对相邻 slot、原决策、版本、codec、publication/终态相关键，每个完整槽只写一次。团队奖励给两个实际 agent 广播，集中 Critic 每环境每槽取一份。Actor 仅采 DVM 有效行。普通非终态走 NEXT_CURRENT；成功终态取零 bootstrap，TIME_LIMIT 用原 pre-reset 尾值，跨 K 保留原学习语义。[Bounded history](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_history.py) · [Returns](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_returns.py) |

**业务验证 A** 使用原 staggered nearest，自然提出 [1,2]。CPU 调用方在业务起点向同一 domain 的原版 Ledger 登记 admission，在首笔**非终态**交付后、下一个 OPEN 前交付当前 outcome。r1/t2 的 exact delivery 与 reward receipt 引用同一 result，奖励 0.9996。重复结算同一 admission 被拒，Ledger 仍只有一笔。生产 baseline 环境返回的 reward 默认为 None，且无 bounded collector 和行为 logprob。该测试证明了可观测接点；原 nearest CLI 尚不会自动发布这笔独立业务 Ledger 收据。若需涵盖终态，应在 finalize 后、rebuild 前取 receipt，不能事后从 JSON 或 PNG 重算并称其为原 Ledger 收据。

**学习验证 B** 使用 fresh 配置中的 seed 20261114、既有随机 Actor 和生产采样器。保留原始概率分布，没有指定 Claim 或替换动作。fixture 只针对策略已经取得的 binding 分两槽提供定位和模拟帧，不直接写 lifecycle 或 reward。每个有效动作都在更新前用同一 Actor、原始 raw 与原 mask 重算 logprob；forced 行和 padding 行从 Actor loss 排除。近邻与 HAPPO 复用同一生产桥、执行 Adapter、Camera、Authority 和 Ledger 实现，分别拥有自己的 Episode 和证据。本轮未把 CPU 到位反馈、模拟像素或固定基座样本计为 Native 物理完成。

## CPU 实测与证据定位

**9 passed，26 deselected，16.85 s。** 包括本轮新增的 2 项集成测试，以及 7 项直接相关回归：正常多次相机请求直到整队终态 ACK、重复完成/收据、rebuild 后的旧结果拒绝、Ledger receipt 只入历史一次、超时与 K 尾、真实终态的 bootstrap 分支、部分槽拒绝。由指定解释器执行定向 pytest；完整命令与输出见运行记录。H120 为合成 Episode 上限，K3 刻意覆盖 Claim、次槽 Complete、再下一决策窗三个时点。一次 S10 是 fixture 下的接口验证，未保存新 checkpoint 或消耗 C3 父子代。[测试及断言](../../../../../../../../source/isaaclab_tasks/test/test_cr12_normal_completion_reward.py) · [实际命令与输出](../../../../../../../../logs/scan_assignment/20261121_s3_l2_a_normal_completion_cpu/cpu_tests.txt)

| 槽 / Physics | 两个实际 Actor 的 capacity raw | behavior logprob | Actual effective | Authority 收据 / ΔComplete | 团队与 Critic reward |
|---|---|---|---|---|---:|
| 1 / (3,15] | [300,3] | [−1.092767,−1.390189] | [−1,3] | 2 / 0 | −0.0004 |
| 2 / (15,27] | [300,−1] | [−1.091600,null] | [−1,3] | 3 / 1（r1/t3） | **0.9996** |
| 3 / (27,39] | [1,300] | [−1.110582,−1.100052] | [1,−1] | 4 / 0 | −0.0004 |

槽 1 的 Authority ownership 与 r1/t3 binding 相同；跨槽持有同一 binding，槽 2 开始时 Camera 为 WAITING_DATA。收到所属产品的模拟 640×480 RGBA 并确认 OFF 后，交付记录保留只读像素与同一 binding/custody/result；Camera 和 Adapter 各退役一次。槽 2 中 r1 是 forced 行，raw −1、logprob null；团队的 +1 完成项仍完整进入 Critic。槽 2 的下一决策对象由槽 3 原样使用，10/300 集中观测中 t3 的 COMPLETED one-hot 为 1，两个实际机器人和所有 padding 行均不能再领取 t3。

三个 Ledger receipt 与 history 中的原对象逐一相同；namespace 后的键尾为 (0,0,0)、(0,0,1)、(0,0,2)。每槽两个 agent 的广播值相等，Critic buffer 的三个值逐项相符。决策版本沿用本次更新前的策略，更新后原始行为摘要仍逐槽相符。三槽均未结束 Episode，trace mask 全为 1。有效 Actor 样本数 [3,2,0,0,0,0,0,0,0,0]，Critic 三槽一步，原 Reviewed 更新抵达 S10。验证的是完成项在正确的 D12 只出现一次，不以整段累计奖励的符号作为通过条件。

## 历史 Native 证据与下一次最小验证

历史 2026-11-14 的 staggered nearest 原生运行由独立 reviewer 判定 verified=true、complete=true、errors=[]。首任务 **r1/t2** 从 0.016667 s 运输至 7.541667 s，8.541667 s 开始手臂阶段，29.541668 s Camera ON，**29.816668 s 在 Physics 3578、Authority receipt 298** 完成交付和双退役。随后 t1、t3、t0 分别在 38.016669、59.016670、87.716671 s 完成，四套独立真实 RGBA/PNG、4 次 exact delivery、4 次双退役、1 次 terminal ACK。更早的 3/4 失败前缀仍保留。历史 4/4 属于 nearest 业务证据；近两次 10/300 Native K2 共四槽、零 Complete，同样按各自窗口保留。[4/4 历史报告](../20261114/CR12_INITIAL_ANCHOR_TRUST_NARROWED_NATIVE_DEMO_REPORT.md) · [逐任务收据](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/evaluation_tasks.csv) · [独立复核](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/m2_independent_review.json) · [此前 3/4 报告](../20261114/CR12_STAGGERED_MULTIDIRECTION_DEMO_NATIVE_RUNTIME_REPORT.md)

**优先方案 A，待独立审阅与新授权。** 原 E1/M2/N4 staggered、nearest、原合法 pair 和站位、原 20 s 参考/26 s 定位合同。保持既有执行流程，在首次业务原点和后续 OPEN 取 admitted P2，在每个完整 D12 的 finalize 后、下一 OPEN/rebuild 前用同一个原 Ledger 结算；只持久化关联到真实 custody、Authority receipt、两个 retire 与下一窗口状态的小收据，并标为 nearest、on-policy=false。历史首笔用了 **298 个 D12 = 3,576 个业务间隔**。应保留覆盖该量级及后续状态读回的执行窗口，具体发生时刻由执行决定。首笔证据足以回答业务问题；沿用既有正常收尾或完整执行路径，不把提前行政结束记为成功终态，也不为了提前结束而伪造 ACK。

历史配置允许 20,580 个业务间隔，playing 上限 18,245 s、受管树 18,975 s。该次全程受管运行实耗约 6,504 s，正式归约另约 972 s，原始 journal 约 6.73 GB。H24/H120 分别仅 0.2/1.0 仿真秒，K2 只含 0.2 秒业务量。首笔历史时间用于预算估计，不作为新失败阈值。若无法承担运行成本，可先离线复核原 298 号 Authority 收据及其 PNG、retire、下一窗，并与本轮 CPU 正奖励并列；这仍不能补出当时没有发行的 Native Ledger receipt。[历史资源合同](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/preflight.json) · [历史运行与墙钟](../20261114/CR12_INITIAL_ANCHOR_TRUST_NARROWED_NATIVE_DEMO_REPORT.md)

**方案 B，单独回答 10/300 on-policy 问题。** 在足够长的同一物理 Episode 内保持真实 Actor masked sampling、完整 D12 及原 Reviewed owner。若自然完成，将同一槽的原始动作、logprob、mask、effective、fresh RGBA、Authority、Ledger 与 Critic 关联。若未完成，只报告实际前缀。C3-C-C 子代严格合同是 K2、总调度 8、已完成 2；余下 6 次更新最多再采 12 个 D12，约 1.2 业务秒。仅提高 H 无法把该子代的剩余固定调度延伸到历史首完成量级。后续如选择 B，应先审阅独立 fresh 技术配置的 K、总调度、连续 Episode 与预算，保留 R3-C 兼容性；不得将 nearest 轨迹或外部指定动作回填为 HAPPO Actor 样本。A 与 B 的收据不能互相代替。

## C3 里程碑保存建议（只读盘点）

适合由用户手动形成一次 C3 里程碑提交。建议按以下范围核对实际差异，尤其保留失败与诊断报告，不把整棵脏工作树直接提交。建议提交信息为 `feat(mrta): complete bounded HAPPO native training and cross-actual checkpoint resume`。

| 状态 | 建议文件范围 |
|---|---|
| 未跟踪生产文件，位于 `scripts/environments/` | `_cr12_bounded_continuous_training.py`、`_cr12_bounded_training_config.py`、`_cr12_native_bounded_training.py`、`run_cr12_native_bounded_training.py` |
| 未跟踪配置，位于其 `configs/` | `cr12_bounded_training_pilot.json`、`cr12_bounded_training_10_300.json`、`cr12_bounded_training_10_300_m2n4_native_resume_v1.json`、`cr12_layout_b_m3n50_technical_validation_pairs_v1.json`。技术 Pair 指向的站位配置和 N19 报告已跟踪。 |
| 原已跟踪的生产差异 | `_cr12_camera_capture.py`、`_cr12_demo_spec.py`、`_cr12_layout_b_profile.py`、`_cr12_layout_b_scenario.py`、`_cr12_multi_robot_{bridge,fixture,handoff,runtime,scene}.py`、`_cr12_shared_task_scenario.py`、`run_cr12_carrier_poisson_reference.py`、`run_cr12_carrier_transfer.py`，以及任务包的 `assignment_bounded_policy_models.py`、`assignment_bounded_policy_representation.py`。逐文件核对 C3 所依赖的改动。 |
| C3 测试 | 新文件 `test_cr12_bounded_continuous_training.py`、`test_cr12_native_bounded_training.py`、`test_cr12_stage_boundaries.py`、`test_cr12_unified_capacity_training.py`，以及已跟踪 `test_cr12_layout_b_integration.py` 的 fixture 改动。 |
| 文档与其他差异 | 当日未跟踪的九份 C3 报告，覆盖 C3-A、B、B-R1、C 设计、C-A、C-B、C-B-R1、C-B-R2、C-C；两份导航中的相应条目。L2-A 新测试、本文与导航条目可另列。11 月 18 日 `LIFECYCLE_MRTA_S3_C2_D3D12_APP_CONSTRUCTOR_DIAGNOSIS_REPORT - 副本.md` 起点即有删除，不计入 C3 保存范围。 |

`.gitignore` 的 `/logs/scan_assignment/` 覆盖本机实验目录，当前该目录无 Git 已跟踪文件。保留 `20261121_s3_c3_b_native`、`…b_r1_headless_camera`、`…c_a_unified_cpu`、`…c_b_native_training`（失败及 R1 诊断）、`…c_b_r2_stage_boundary` 和 `…c_c_native_resume` 中各阶段原始来源。后两组尤其需要保存 pilot、Native/owner、Episode journal、training、checkpoint、resume_load 和 readback 的相互关系。本轮只读核对两代指针、manifest 摘要、24 个 .pt 文件各自存在，以及子代来源指针和 restart 记录；严格张量读回属于 C3-C-C 的历史证据。

| 本机 checkpoint | 指针与来源 |
|---|---|
| R2：`attempt_01/checkpoint_1/`，M3/N50、更新 1、累计 2 D12，397,418,687 B | 父 manifest `62b246e97edd66891b1429631b37c059bd84e5a57c1eed8ba77ab75e16207ee4`。[父指针](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/checkpoint_1/latest.json) |
| C3-C-C：独立 `attempt_01/checkpoint_2/`，M2/N4、更新 2、累计 4 D12 | 子 manifest `92fbcef4724485a7eb8059ec4c03fa1e597bbce9dbafecf667085642ff69f09a`。两根均有自己的 generation_00000000；子来源文件同时保存两个 manifest 摘要，restart 记录保留旧/新 namespace 与一次中断。[子指针](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/checkpoint_2/latest.json) · [来源文件](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/checkpoint_2/generation_00000000.resume_origin.json) · [restart 收据](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/training.json) |

建议 Git 保存可读源码、配置、测试与报告；大权重、原生 journal、图片/视频留在原位，另以带 manifest 校验的实验存储备份。单独 checkout 源码无法提供被忽略的父代、运行日志及旧实验重放材料。本轮未复制、移动或覆盖 checkpoint，未执行 Git 写操作。

## 阶段判定

- **IMPLEMENTED / CPU_VERIFIED**：新增两项正常完成回归，现有生产学习链在 10/300、M2/N4 下将一次 owner 合格的 Complete 精确送入 Ledger、Collector、Critic 与 Reviewed S10。
- **NATIVE_VERIFIED（历史）**：staggered nearest 四任务真实完成；C3 的 10/300 原生采样、优化与跨 Actual 恢复分别有证据。
- **PARTIALLY_VERIFIED**：业务执行和统一容量学习均有原生基础，两者的正完成项交集目前只取得 CPU 证据。
- **NOT_VERIFIED**：本轮没有 Native 扫描；真实 on-policy positive Complete、长期执行稳定性、完成率与策略改进均未建立。
- **KNOWN_BLOCKER**：本轮 CPU 链无阻断。旧 K2 短测和子代剩余调度无法覆盖已观测的首完成时间；默认 nearest CLI 也没有诊断 Ledger 出口。这两点限定了后续验证方式。

至此停止，等待 GPT 独立 Review。
