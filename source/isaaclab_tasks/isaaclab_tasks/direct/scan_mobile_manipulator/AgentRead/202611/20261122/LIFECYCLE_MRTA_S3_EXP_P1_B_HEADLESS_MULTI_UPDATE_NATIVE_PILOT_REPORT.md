# S3-EXP-P1-B 10/300 Headless Multi-Update Native Pilot Report

**PARTIALLY_VERIFIED**　1 个真实 Headless App，1 个 fresh attempt，1 个物理 Episode。完成 **374 个可逐槽复核的 D12，11/12 次 Reviewed HAPPO Update**。其中 352 槽由 S10 消费，第 12 个 rollout 的 22 个完整槽已落盘。Update 4、8 已发布完整优化状态并严格读回。第 375 个决策块在 Physics 4502 发生 `M2_HANDOFF_NOT_ESTABLISHED`。最近可恢复边界为 **Update 8 / consumed D12 256**。

| 证据层 | 分类 | 实际达到的边界 |
|---|---|---|
| 连续训练与 Journal | NATIVE_VERIFIED | 单 Episode 跨 11 个 K 边界，11 次真实 S10。374 个 Collector 槽与 Bridge、Ledger、行为分段对账，独立复核 0 项不一致 |
| 完整 12 更新预算 | PARTIALLY_VERIFIED | K12 收到 22/32 槽，Update 12 与 Checkpoint 12 未产生 |
| 原生业务 | KNOWN_BLOCKER | r1/t3 在 WAITING_DATA 的 ACTIVE_CAPTURE 余额限制了原 owner wait。没有任务 Complete、奖励正槽、Episode terminal 或 ACK |
| 正奖励与策略效果 | NOT_VERIFIED | 两台真实机器人自然 Claim 并持续执行。此次 on-policy Complete→Reward→Critic 正例为 0。策略效果、收敛与论文性能均无判定 |
| 故障收尾 | PARTIALLY_VERIFIED | Timeline STOPPED 最终可见，受管进程全部自然退出。主清理窗口缺少当时已 STOPPED 的上下文，Camera release 和 source cleanup 均未执行；app.close 返回 UNKNOWN |

[进度快照](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/training_progress.json) · [原生首错与业务收据](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/episode_000/probe_result.json) · [离线逐项复核](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/repro/independent_review.json)

## 配置冻结与可复现边界

候选配置原文件 SHA-256 为 `e69bc2cf7c8290aefaeb1ac4d53c3a61e5cd7c618b0ad000b6d7ca419c875ad1`，正式 prepare 生成的 pilot.json 为 `9347d2b97c5e38beffd3d56f78d4ac0864f404c35b9d24b6b1b41a017f4fdff9`。两个已发布代还保存了各自 S10 的 13 项仓库源码、3 项已安装 HARL 源码及 2 项 Checkpoint 源码的摘要。

2026-11-22，分支 `main`，HEAD `893dd77a318cb922add1e620453fca3137e89353`，运行前领先本地 `origin/main` 引用 3 个提交，暂存区为空。工作树包含之前阶段的未提交源码、配置及报告，仅凭 HEAD 无法复现本轮。正式 prepare 将场景、限额、训练合同及 HEAD 写入 attempt；本轮另冻结了直接入口、依赖及配置等 149 项的 SHA-256。旧 C3 父子模型位于 ignored logs。[预检清单](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/repro/preflight.json) · [实际 prepare](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/pilot.json) · [原始 CLI 与启动时间](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/repro/invocation.json)

| 冻结项 | 实际合同 |
|---|---|
| 起点与环境 | 独立 fresh，父 manifest 为 null，E1/M2/N4，`staggered-multidirection-demo`。每个真实 Episode 使用独立 namespace |
| 输入身份 | 场景 `cr12_shared_task_m2n4_staggered_multidirection_v1`，文件 SHA-256 `74cc14b45f956e8105515e3cf6526626fdcd684d4c8c51c42519482cba8910d3`，taskset `f2abd958fc1b2dc911f7d294c4ba6f376b68a73d2af04773c0f784e9ebf07d7b` |
| 学习者 | 10 个独立 Actor、1 个 centralized Critic，57,562,377 参数。容量 10/300，观测 19,751D / 19,741D，动作 301。观测内显式 robot-valid/task-valid，另保留外部存在性掩码。真实推理采用 stochastic bounded HAPPO |
| 时间与更新 | Physics 120 Hz，每槽 12 个真实业务间隔，单槽 0.1 s。H=6,144 intervals/Episode，K=32 D12/update，全局线性 LR 调度与总预算均为 12 updates，seed 20261114，第 4/8/12 次 S10 后保存。满额为 384 D12 / 4,608 intervals / 38.4 业务秒 |
| 奖励 | 原 `cr12_team_completion_time_v1`。各槽团队奖励等于 Authority 新增完成数减去 0.004 × 本槽业务秒数。NO_CLAIM 属合法采样，forced Continue 仅进入相应 Critic 历史 |
| 托管与场景预算 | App 1，constructor 180 s，Stage 120 updates / 120 s，PLAY 25,624 outer updates / 18,245 s，owned tree 18,975 s，closing 60 s。场景原业务上限 20,580 intervals；H 与本次总采样预算分别约束 Episode 和训练 |
| 执行入口 | 原 WindowsJob supervisor，私有 Kit 用户配置，Headless rendering experience，Vulkan=false（Windows D3D12），真实 Camera 扩展；Actor/Critic 位于 CPU。renderer GPU 设备序号与显存归属分别记录 |

**CPU_VERIFIED**　原 P1-A 定向用例中配置/资源不可用分支及统一容量同槽完成链通过（2 passed，2 deselected，11.92 s）。预检最初遇到脱离 Kit 的包导入和虚拟模块文件名；使用已有 CPU fixture 的模块路径并仅对实际文件取哈希后通过。修订仅位于本轮离线预检脚本。P1-A 的跨 K、partial D12、导出失败后 S10 和新进程恢复证据另见历史报告。本次 Native 作业采用原生产入口、学习数学、优化器、奖励、Authority、Camera、Handoff 与 Physics 配置。未执行 Git 写操作、重新开 App 或跨进程续训。[CPU 输出](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/repro/cpu_tests.txt) · [P1-A 报告](LIFECYCLE_MRTA_S3_EXP_P1_A_LONG_RUN_TRAINING_INFRASTRUCTURE_AND_EVIDENCE_MANAGEMENT_REPORT.md) · [版本化技术配置](../../../../../../../../scripts/environments/configs/cr12_bounded_training_10_300_m2n4_long_pilot_v1.json)

## 从原生决策到 S10 的可信前缀

业务从 Physics 2 开始。最后完整块 374 覆盖 Physics 4478→4490，transition 为 `[episode_000 的完整 namespace,0,0,373]`，facts token 373、Authority receipt 374，K12 零基 slot 21。374 个唯一 transition 各有 12 个连续原生 interval，完整训练槽共 4,488 intervals / 37.4 业务秒，其中 S10 实际消费 4,224 intervals / 35.2 业务秒。最后一个已打开块编号 375。Bridge 计数停在 4,499 business intervals，含该块已进入 Bridge 的 11 个；底层 measurement 时钟观测到 4,500 intervals，加初始化 2 共 Physics 4502。该块没有完成的 Authority/Ledger/Collector 收据。11 次更新之外的 22 个完整槽仍属未消费证据。[最后的行为分段](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/training_rollout_000012.json) · [槽索引](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/training_slots.jsonl)

每个槽都按 namespace、env、episode generation、transition generation、消费 token、Authority receipt、admitted store version 与对应 Bridge outcome 核对。全部 374 个行为摘要用原始 int64 raw、float32 logprob（无采样行恢复 NaN）和重建的 10×301 bool 合法掩码按字节重算。3,740 行逐一比对 Actual mask 的容量投影、外部存在性、DVM、未采样哨兵与 resolver effective。374 个 `NEXT_CURRENT` 皆与真实非终态一致。每次 S10 与原事务摘要、因子链、合法 skip、ValueNorm 摘要及真实 optimizer counter 对齐。全部 11 个跨 K 相邻边界具有相同 namespace、连续物理时钟及相同 claim/capture 身份。原入口在每次 S10 后还比较 Stage、bindings、controllers、cameras、clock 与 store version 的运行时 stamp；紧凑文件只保留部分可独立逐字段复核的信息。[行为分段示例](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/training_rollout_000001.json) · [独立复核脚本](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/repro/review_pilot.py) · [原生训练入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py)

| on-policy 领取 | 初次全局 D12 | 初次有效 raw task / Resolver effective | behavior logprob | claim token | 后续完整槽中 forced Continue |
|---|---:|---|---:|---:|---:|
| r1 / t3 | 1 | 3 / 3 | −1.39019310 | 0 | 373 |
| r0 / t1 | 3 | 1 / 1 | −1.11179709 | 1 | 371 |

r0 的前两次有效采样为容量动作 300（Actual NO_CLAIM=4）。全程实机器人 748 行中仅 4 行有效决策（0.535%），另 744 行 forced Continue；八个 padding Actor 合计 2,992 行无策略采样。两名实际 Actor 仅在 U1 各执行一次 Adam，Critic 累计 11 步，ValueNorm 每个 S10 前后都有变化。任务级绑定创建 2 次，逻辑重建 0，任务完成/交付/Camera retire/adapter retire/terminal ACK 均为 0。单槽奖励均为 −0.0004，374 槽总计 −0.1496，已更新的 352 槽合计 −0.1408。原 Collector 将同槽 team reward 写入 Critic buffer，满 K 后原代码冻结 returns 并进入 R3-B；未单独归档各槽数值 returns，K12 尚未形成 returns/S10，正例整链保持 NOT_VERIFIED。历史 nearest 未计入本轮。[业务与决策](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/episode_000/probe_result.json) · [Collector](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_history.py) · [Returns](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_returns.py)

## 逐 K 采集与优化

| S10 | 全局 D12 | 业务 intervals | 采集 s | D12/s | Reviewed s | r0/r1 样本 | 实际 DVM 比例 | skip Actor 数 | r0/r1 Adam 增量 | Critic 累计步 | 更新后 LR | 团队奖励和 | Complete |
|---:|---|---:|---:|---:|---:|---|---:|---:|---|---:|---:|---:|---:|
| 1 | 1–32 | 384 | 169.93 | 0.188 | 8.32 | 3 / 1 | 6.25% | 8 | 1 / 1 | 1 | 4.583e-4 | -0.0128 | 0 |
| 2 | 33–64 | 384 | 173.44 | 0.185 | 7.72 | 0 / 0 | 0.00% | 10 | 0 / 0 | 2 | 4.167e-4 | -0.0128 | 0 |
| 3 | 65–96 | 384 | 173.47 | 0.184 | 7.50 | 0 / 0 | 0.00% | 10 | 0 / 0 | 3 | 3.750e-4 | -0.0128 | 0 |
| 4 | 97–128 | 384 | 171.31 | 0.187 | 7.47 | 0 / 0 | 0.00% | 10 | 0 / 0 | 4 | 3.333e-4 | -0.0128 | 0 |
| 5 | 129–160 | 384 | 173.87 | 0.184 | 7.52 | 0 / 0 | 0.00% | 10 | 0 / 0 | 5 | 2.917e-4 | -0.0128 | 0 |
| 6 | 161–192 | 384 | 204.49 | 0.156 | 7.82 | 0 / 0 | 0.00% | 10 | 0 / 0 | 6 | 2.500e-4 | -0.0128 | 0 |
| 7 | 193–224 | 384 | 212.37 | 0.151 | 7.83 | 0 / 0 | 0.00% | 10 | 0 / 0 | 7 | 2.083e-4 | -0.0128 | 0 |
| 8 | 225–256 | 384 | 217.65 | 0.147 | 7.51 | 0 / 0 | 0.00% | 10 | 0 / 0 | 8 | 1.667e-4 | -0.0128 | 0 |
| 9 | 257–288 | 384 | 226.24 | 0.141 | 7.49 | 0 / 0 | 0.00% | 10 | 0 / 0 | 9 | 1.250e-4 | -0.0128 | 0 |
| 10 | 289–320 | 384 | 226.11 | 0.142 | 7.51 | 0 / 0 | 0.00% | 10 | 0 / 0 | 10 | 8.333e-5 | -0.0128 | 0 |
| 11 | 321–352 | 384 | 225.43 | 0.142 | 8.01 | 0 / 0 | 0.00% | 10 | 0 / 0 | 11 | 4.167e-5 | -0.0128 | 0 |
| K12 中断，未到 S10 | 353–374 | 264（已入槽） | 见中断边界 | — | — | 0 / 0 | 0/44 | — | — | — | — | -0.0088 | 0 |

实际 DVM 比例的分母为每 K 的 32 槽 × 2 台真实机器人，八个 padding 槽位另计。每 K 对应 3.2 业务秒。Reviewed 列仅计原 R3-B 事务，采集列从 rollout 开始至 K 收满，均使用进程单调钟。LR 取更新后 Actor/Critic 各参数组。全部行为版本、Actor 顺序和 order seed、逐 Actor 步数、ValueNorm 前后摘要与 S10 事务摘要可按 update 查阅。[更新流水](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/training_updates.jsonl) · [S10 事件](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/training_events.jsonl)

## 资源与持久化成本

| S10 | 进程 RSS GiB | 已观测工作集峰值 GiB | 三流累计 KiB | 本 K 行为分段 KiB | attempt 输出 GiB | 可用磁盘 GiB | Checkpoint 状态 |
|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 5.679 | 5.697 | 44.7 | 91.6 | 0.199 | 54.318 | not_scheduled |
| 2 | 5.819 | 5.837 | 87.1 | 91.5 | 0.394 | 54.129 | not_scheduled |
| 3 | 5.954 | 5.972 | 129.4 | 91.6 | 0.590 | 53.933 | not_scheduled |
| 4 | 6.428 | 6.430 | 173.0 | 91.8 | 1.118 | 53.404 | validated |
| 5 | 6.236 | 6.446 | 216.3 | 91.8 | 1.315 | 53.206 | not_scheduled |
| 6 | 6.378 | 6.446 | 259.3 | 91.8 | 1.541 | 52.976 | not_scheduled |
| 7 | 6.513 | 6.532 | 302.5 | 91.8 | 1.773 | 52.750 | not_scheduled |
| 8 | 7.004 | 7.006 | 346.7 | 91.8 | 2.335 | 52.185 | validated |
| 9 | 6.782 | 7.023 | 389.8 | 91.8 | 2.567 | 51.950 | not_scheduled |
| 10 | 6.934 | 7.023 | 433.0 | 91.8 | 2.798 | 51.724 | not_scheduled |
| 11 | 7.078 | 7.097 | 476.3 | 91.8 | 3.029 | 51.487 | not_scheduled |

RSS 与峰值来自训练子进程的 psutil 工作集，磁盘余额来自 shutil.disk_usage。三流累计值按实际行字节离线重建，包含截至下一 K 开始前的 slots、updates 和 events；末次 S10 后的中断事件另列。行为分段单列。attempt 输出取原 Journal 在写本次更新行前的目录快照，包含已有物理 trace 与模型；最终落盘总量另计。采样边界没有为 GPU 初始化 CUDA，也没有增加 Physics tick、Camera 回调或 owner lock 的磁盘写入。进程独占显存及整卡使用量均按来源分别报告。

11 个满 K 的采集总计 2,174.31 s，加权吞吐 352/2,174.31 = 0.162 D12/s；Reviewed 合计 84.70 s。K1–5 约 0.184–0.188 D12/s，K9–11 约 0.141–0.142 D12/s。第 12 个 K 从 begin 到 interrupted 的 Journal 边界为 164.28 s，包含失败处理，仅确认 22 槽，无完整 K 速率或 Reviewed 耗时。目标 PID 31016，owner 墙钟 2,460.5 s（41 分 0.5 秒），含构造 17.15 s。包装入口 11:14:54 启动，11:55:55 收到 supervisor 退出（北京时间）。

末次 S10 RSS 7.078 GiB，关闭前 RSS 7.246 GiB、工作集峰值 7.295 GiB。Checkpoint 边界 K4→5 与 K8→9 采样 RSS 均回落，整体水平上升。每 K Collector 数组计 29,117,750 B。分段模式避免了反复导出整份累计 training.json；Bridge 仍保留同一 Episode 的决策、块及 interval 历史，Host 保留 stage、当前 K 及原审阅引用。两个检查点阶段均约 2 s，后续吞吐随阶段变化，本次没有分配器剖析或对照实验，无法将增长或降速归因给单一对象、Checkpoint 或 Journal。

失败关闭时 written=fsynced=374 slots / 11 updates / 41 events，逐文件行数相符，export_errors 为空。三流共 516,345 B，末个 22 槽分段 64,612 B。已有 11 个完整 K 分段，全部 12 个分段合计 1,097,790 B。原机制在完整 D12 append 后写缓冲，在 K、S10、关闭边界 flush/fsync；本次 interrupted 边界实际完成了尾部同步。进程异常硬退出的未同步尾行仍须凭原 Authority/Bridge/Ledger 重建可信前缀。本轮 Native 未注入导出错误，[P1-A CPU 测试](LIFECYCLE_MRTA_S3_EXP_P1_A_LONG_RUN_TRAINING_INFRASTRUCTURE_AND_EVIDENCE_MANAGEMENT_REPORT.md)覆盖了该分支。

attempt 最终 81 文件 / 3,469,820,101 B（3.232 GiB），其中原 Physics probe trace 为 2,729,167,170 B，占 78.7%。两个 Checkpoint 共 710,986,610 B。可用磁盘由 host_ready 的 54.517 GiB 到 training_end 的 51.285 GiB。renderer GPU=0；进程专属 GPU 显存和整卡已用显存从头至尾均为 UNKNOWN，gpu_source=NOT_AVAILABLE。受管树总 RSS 同样未采集。[最终快照](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/training_progress.json) · [资源与时间边界](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/training_events.jsonl) · [原始输出成本复核](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/repro/independent_review.json)

## R3-C 发布与来源

| 更新 | consumed D12 | generation | 文件数 / bytes | 保存 / 含严格读回阶段 s | Critic 步 | 下一更新索引 | manifest SHA-256 与指针 |
|---:|---:|---:|---:|---:|---:|---:|---|
| 4 | 128 | 0 | 28 / 355,493,305 | 1.388 / 1.952 | 4 | 5 | [4c7960fcc3f88eb377d7d9ba63379c93f0cc5f6c6abc2b00945b96c7475d4cb7](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/checkpoints/checkpoint_4/generation_00000000/checkpoint_manifest.json) · [latest](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/checkpoints/checkpoint_4/latest.json) |
| 8 | 256 | 0 | 28 / 355,493,305 | 1.450 / 2.029 | 8 | 9 | [7a935a4b64672463dcfd04841911346d70bfe7cabaf4026532f6277891c3ee88](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/checkpoints/checkpoint_8/generation_00000000/checkpoint_manifest.json) · [latest](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/checkpoints/checkpoint_8/latest.json) |

每个计划点拥有独立 checkpoint 根目录，generation 编号在各自目录内解释。原 Native 保存后执行带模型和 continuation 验证器的严格读回；独立离线复核再从各自 latest 加载，核对 manifest、组件校验和、Adam 历史、ValueNorm、RNG、actor 顺序、K 内 transition、进度、容量及实际映射。保存列计原 R3-C save（含内部校验与发布），第二个数还含运行入口的额外严格读回。八个 padding Actor 均有权重与 Adam 参数组，零步 Adam 的动量表为空。

本谱系从 FRESH_START 开始，parent=null；旧 C3 Update 1、2 的指针与 manifest 和启动前一致。ACK、手臂、Camera、活跃 Binding 不属于完整优化状态恢复内容。从本轮最新代启动新物理 Episode 的恢复能力，本轮仅确认发布的来源与边界。本轮 U8 的 next index=9。[独立复核](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/repro/independent_review.json) · [fresh 与发布事件](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/training_events.jsonl)

## 首错、关闭与下一步

**KNOWN_BLOCKER**　首错位于 `m2_current_boundary_handoff`、outer/Physics 4502。r0/t1 为 ARM_POSITIONING、Camera MOVING_OFF；r1/t3、claim 0、request 1 为 HOLD_CAPTURE、Camera WAITING_DATA。原 `m2_handoff_budget` 的 journal_sequence=649883。W5 余额 5.000 s，PLAY 余 15,816.906 s，两项 ACTIVE_TASK 分别余 4,887.078 / 4,873.344 s。r1 的 ACTIVE_CAPTURE 从 336827.671 s 开始，60 s 截止 336887.671 s；选择预算时仅余 **0.156 s**。ACTIVE_OFF 此时无活动项，余额不适用。r0 的 CAMERA_CAPTURE_OFF 被标为 NO_ACTIVE_CAPTURE_OR_OFF。实际 selected-min 为 r1 ACTIVE_CAPTURE。

在 336887.671 s 的超时快照，4502 的 pre/post 已齐、pending=0、OUTSIDE_STEP，current clock 和 current source 均匹配。两台 source 的 journal_sequence 分别为 649942/649943。owner token/entry 已到 4502，owner lock 仍被占用、legacy busy；已发布 release、callback_outer、accepted exit/last_exit 均只到 4501。上一回调的 durable 写/owner release 记录为 336887.406 s。触发点可复核，尚无证据把底层延迟归给 P1-A。K12 内无 S10、Checkpoint 或就地全历史导出，最后已提交的槽结束于 4490；本轮未测每条 Journal append 的独占耗时。最后分段和 progress 为故障路径上的收尾产物。P0 的 ACTIVE_OFF 结论不可移用到此处。[首错及 predicate](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/episode_000/probe_result.json) · [原始预算归约](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/repro/independent_review.json)

| 收尾层 | 实际记录 |
|---|---|
| 业务与训练 | `phase=failed`，`training_end=interrupted`，Episode 无 terminal；未生成 Update 12 或补发 Checkpoint。控制器或训练数学均未登记为首错 |
| Timeline / physical_stop | Timeline stop 调用返回于 336892.406 s。主清理资格检查时尚无 STOPPED，最终于 336895.750 s 观察到 STOPPED。原 probe 的 physical_stop 保留 STOP_UNCONFIRMED |
| 资源 | 任务级 retire 两类均 0；App 级 Camera release `attempted=false / NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE`。source_exit_cleanup=NOT_EXECUTED，原 source_on_shutdown 无已返回证据 |
| App 与进程 | app.close 于 336894.718 s 开始，返回 NOT_OBSERVED，post-close clock UNKNOWN。App 启动 1 次，目标进程 exit 0，supervisor/Conda 均 exit 1，owner forced=false，remaining=[] |

[Native 状态及异常栈](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/native.json) · [关闭结果](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/episode_000/result.json) · [关闭事件时序](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/episode_000/entry_trace.jsonl) · [进程所有者](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/owner.json) · [supervisor](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/repro/supervisor_exit.json) · [Conda](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/repro/conda_exit.json)

**优先后续工作**　先对现有 r1/t3 `WAITING_DATA` 的 60 s 窗口做只读分析，从 Camera ON/request 身份定位到 4502 的 frame/ingress、source、callback、release 和 writer 时间。验证是一直没有可接纳的新帧，还是帧到达后未及时进入消费边界；现有证据不足时保持 UNKNOWN。另将晚到的 STOPPED 与主线程清理窗口对齐，单独审阅资源退出。完成独立 Review 后，再由用户决定是否另行授权使用 U8 在相同 K/H/LR 合同下恢复；该路径会从新 Episode 和 Update 9 起步。U9–11 已发生但无新的发布代，K12 的 22 个槽也不能作为恢复游标。多 seed、模型效果、原生正奖励、12 次满额收尾及正式 M3/N50 训练仍待后续证据。N50 技术输入仅覆盖 3/150 个 robot-task pair，正式 Pair/Station 仍属 P2。

本轮在一次 attempt、一次独立离线复核和本报告处结束，等待 GPT 独立 Review。

