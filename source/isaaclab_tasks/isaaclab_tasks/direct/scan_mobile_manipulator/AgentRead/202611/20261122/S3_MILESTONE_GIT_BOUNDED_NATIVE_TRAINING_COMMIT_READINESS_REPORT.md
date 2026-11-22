# S3-MILESTONE-GIT · Bounded Native Training Commit Readiness

2026-11-22 · **NOT_COMMIT_READY（普通 Git 检出的 Native 可复现性）**。生产 Python、配置、测试和阶段报告均已定位，建议一个 77 路径的提交。即使全部加入，新检出仍缺场景装配实际读取的两份历史 PD 来源和 CR12 派生 USD。四个 10/300 checkpoint 则仅在恢复或复核历史结果时需要。CPU 回归通过。此次未更改生产代码或冻结的实验合同。

[逐文件提交清单](milestone_git_commit_readiness.csv) · [生产依赖与逐 hunk 审阅](milestone_git_dependency_review.md) · [77 个精确路径与手动 Git 方案](milestone_manual_commit_plan.md)

## 工作树与清单口径

分支 main，HEAD `893dd77a318cb922add1e620453fca3137e89353`；本地 origin/main 引用 `0349eea53cea95607656f578d41695e702785fe5`，本地领先 3、落后 0。未 fetch，远端现时状态 UNKNOWN。索引含 3,190 个跟踪路径，暂存差异为空。原审计为 19 改、1 删、36 未跟踪；本轮开始为 19 改、1 删、54 未跟踪。四份本轮交付加入工作树后为 **19 改、1 删、58 未跟踪、暂存 0**，两份导航原已是修改状态。当前工作树共 78 个变更路径，排除 1 个历史 FD 测试。

CSV 中 INCLUDE 包含 6 个新增生产模块、12 个共享执行/场景修改、2 个策略表示/建模修改、6 个 JSON、9 个 CPU 测试及文档/证据。原名报告存在，建议将已经发生的重复副本删除入选。未跟踪生产模块均出现在 porcelain 的 ?? 记录，git ls-files 未收录、check-ignore 未命中。原因是尚未加入索引。早期 HEAD 内的五个 bounded actions/history/returns/update/checkpoint 模块及其他不变依赖均标为 ALREADY_IN_HEAD。

## 训练链与 Native 复现边界

固定 Capacity 10/300，10 个 Independent HAPPO Actor、一个 Centralized Critic。Actor 输入 19,751、Critic 输入 19,741、动作 301，保留 robot-valid/task-valid、外部存在性和 Lifecycle Action Mask。Proposal 经 Resolver 和 Authority 形成 effective assignment；Complete 经业务 Ledger 与 Collector 进入学习链。C3 将首个 OPEN、完整 D12、K 间持续 binding、S10 和 R3-C 发布接入真实 Native。U1 在 M3/N50 技术前缀产生，在 M2/N4 新进程恢复为 U2。P1-A 追加式 Journal 保留槽、更新和资源证据。P1-B 实际 374 D12、11 次 Reviewed Update，U4/U8 两个完整 checkpoint，整体 PARTIALLY_VERIFIED。Native nearest 正奖励已验证，Native on-policy 正奖励仍待验证。

普通检出的关键缺口在新 Stage 建立而非训练优化状态：场景装配使用 ignored 的 20261012_cr12_kinematic_carrier_short_motion/attempt_02/result.json 和 preflight.json，以核对原 PD 选择及配置来源，随后 AddReference 本地派生 cr12_fixed_lift0.usd。该根层与三份导出配套层均 ignored。两份 JSON 当前存在；对原函数的独立 CPU 缺失模拟分别得到 FileNotFoundError。因此即使 fresh 启动并已装好 HARL、Kit 和相机扩展，仅凭提交白名单仍无法还原这条 Native 建场链。历史 OLD_PATH 脚本和 resume 权重另有用途。用户需决定正式对外交付的外部输入来源，或另行审阅最小版本化处理。详见依赖表中的精确路径与 .gitignore 规则。

建议整体纳入 Bridge、Runtime、Handoff、Camera、Layout-B、carrier 及 nearest 可选子链；42 个共享 diff hunk 均对应训练、生命周期、场景、原生执行或奖励观测。原测试 test_cr12_demo_fd_diagnostic.py 的 source receipt 改动属于历史诊断，保留未暂存。未发现需要拆分上述生产文件的无关高风险 hunk。M3/N50 现有三对技术输入的授权不覆盖其余 147 对；正式 Pair/Station 和有效学习仍由后续阶段处理。

## 本轮 CPU 回归与历史验证

复用 Isaac45/HARL 环境的九个测试文件；pytest 返回码 0，**30 passed、1 deselected、4 subtests passed，143.55 s**。覆盖 10/300 维度/validity、动作映射、完整/部分 D12、S10、跨 K、Journal、新进程恢复、checkpoint 发布、同槽正奖励到 Critic、nearest 外部观测、Stage 身份及 Layout-B 输入。原命令选集如下（文件顺序不影响所列选择）。

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -B -X utf8 -m pytest -q -p no:cacheprovider source/isaaclab_tasks/test/test_cr12_bounded_continuous_training.py source/isaaclab_tasks/test/test_cr12_layout_b_integration.py source/isaaclab_tasks/test/test_cr12_native_bounded_training.py source/isaaclab_tasks/test/test_cr12_nearest_reward_observation.py source/isaaclab_tasks/test/test_cr12_normal_completion_reward.py source/isaaclab_tasks/test/test_cr12_shared_requests_camera.py source/isaaclab_tasks/test/test_cr12_stage_boundaries.py source/isaaclab_tasks/test/test_cr12_training_journal.py source/isaaclab_tasks/test/test_cr12_unified_capacity_training.py -k "not cross_process_unified_training"
```

本轮未重复执行 test_cross_process_unified_training 的完整双进程大模型优化。历史 C3-C-A 已用两个独立 CPU 进程验证同容量跨 Actual 恢复并核对张量；本轮 Journal 的多 K、新进程恢复与旧导出等价用例重新执行通过。两次 PD 来源缺失模拟另行执行，不计入 30 项。Native 验证沿用原阶段报告；本轮 App 0、Native 更新 0，无新研究训练。

## 研究记录、保护证据与清理历史

下表合计 25 份阶段文档及协议，检查 597 处 Markdown 链接，本机均可定位，25 份正文无相同 SHA-256。范围是表内文档的显式链接，不包含对全体历史 raw 的重新验证。导航仍使用原 AgentRead 月/日结构。

| 阶段文件（精确链接） | Git | 历史结论 | 本机链接数 |
|---|---|---|---|
| [LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md](../20261116/LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md) | HEAD | 协议修订 | 32 |
| [LIFECYCLE_MRTA_S3_RESEARCH_SCALE_SCOPE_AMENDMENT_V021.md](../20261116/LIFECYCLE_MRTA_S3_RESEARCH_SCALE_SCOPE_AMENDMENT_V021.md) | HEAD | 协议修订 | 2 |
| [LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md](../20261116/LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md) | HEAD | 协议 | 5 |
| [LIFECYCLE_MRTA_S3_C3_A_BOUNDED_CONTINUOUS_TRAINING_DRIVER_CPU_INTEGRATION_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_C3_A_BOUNDED_CONTINUOUS_TRAINING_DRIVER_CPU_INTEGRATION_REPORT.md) | ?? → INCLUDE | CPU_VERIFIED | 17 |
| [LIFECYCLE_MRTA_S3_C3_B_BOUNDED_HAPPO_NATIVE_CONTINUOUS_TRAINING_INTEGRATION_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_C3_B_BOUNDED_HAPPO_NATIVE_CONTINUOUS_TRAINING_INTEGRATION_REPORT.md) | ?? → INCLUDE | PARTIALLY_VERIFIED | 17 |
| [LIFECYCLE_MRTA_S3_C3_B_R1_HEADLESS_CAMERA_EXTENSION_REPAIR_AND_NATIVE_RETEST_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_C3_B_R1_HEADLESS_CAMERA_EXTENSION_REPAIR_AND_NATIVE_RETEST_REPORT.md) | ?? → INCLUDE | NATIVE_VERIFIED，短测 | 23 |
| [LIFECYCLE_MRTA_S3_C3_C_A_10_300_UNIFIED_CAPACITY_TRAINING_INTEGRATION_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_C3_C_A_10_300_UNIFIED_CAPACITY_TRAINING_INTEGRATION_REPORT.md) | ?? → INCLUDE | CPU_VERIFIED | 10 |
| [LIFECYCLE_MRTA_S3_C3_C_B_10_300_M3N50_NATIVE_TRAINING_INTEGRATION_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_C3_C_B_10_300_M3N50_NATIVE_TRAINING_INTEGRATION_REPORT.md) | ?? → INCLUDE | PARTIALLY_VERIFIED | 15 |
| [LIFECYCLE_MRTA_S3_C3_C_B_R1_NATIVE_STAGE_INITIALIZATION_CRASH_DIAGNOSIS_AND_MINIMAL_REPAIR_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_C3_C_B_R1_NATIVE_STAGE_INITIALIZATION_CRASH_DIAGNOSIS_AND_MINIMAL_REPAIR_REPORT.md) | ?? → INCLUDE | DIAGNOSIS_ONLY | 37 |
| [LIFECYCLE_MRTA_S3_C3_C_B_R2_STAGE_BOUNDARY_OBSERVATION_AND_NATIVE_TRAINING_RETEST_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_C3_C_B_R2_STAGE_BOUNDARY_OBSERVATION_AND_NATIVE_TRAINING_RETEST_REPORT.md) | ?? → INCLUDE | NATIVE_VERIFIED，技术短测 | 34 |
| [LIFECYCLE_MRTA_S3_C3_C_C_NATIVE_CHECKPOINT_RESUME_AND_CROSS_ACTUAL_CONTINUATION_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_C3_C_C_NATIVE_CHECKPOINT_RESUME_AND_CROSS_ACTUAL_CONTINUATION_REPORT.md) | ?? → INCLUDE | NATIVE_VERIFIED，跨 Actual | 33 |
| [LIFECYCLE_MRTA_S3_C3_C_FORMAL_CAPACITY_AND_M3N50_NATIVE_TRAINING_READINESS_DESIGN_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_C3_C_FORMAL_CAPACITY_AND_M3N50_NATIVE_TRAINING_READINESS_DESIGN_REPORT.md) | ?? → INCLUDE | DESIGN | 56 |
| [LIFECYCLE_MRTA_S3_L2_A_NORMAL_TASK_COMPLETION_AND_LEARNING_REWARD_INTEGRATION_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_L2_A_NORMAL_TASK_COMPLETION_AND_LEARNING_REWARD_INTEGRATION_REPORT.md) | ?? → INCLUDE | CPU_VERIFIED | 30 |
| [LIFECYCLE_MRTA_S3_L2_B_A1_NEAREST_REWARD_LEDGER_INTEGRATION_AND_CPU_VERIFICATION_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_L2_B_A1_NEAREST_REWARD_LEDGER_INTEGRATION_AND_CPU_VERIFICATION_REPORT.md) | ?? → INCLUDE | CPU_VERIFIED | 30 |
| [LIFECYCLE_MRTA_S3_L2_B_A2_NATIVE_NEAREST_COMPLETION_TO_REWARD_VERIFICATION_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_L2_B_A2_NATIVE_NEAREST_COMPLETION_TO_REWARD_VERIFICATION_REPORT.md) | ?? → INCLUDE | KNOWN_BLOCKER，CPU preflight | 21 |
| [LIFECYCLE_MRTA_S3_L2_B_A2_R1_CPU_PREFLIGHT_FIXTURE_REPAIR_AND_NATIVE_RETEST_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_L2_B_A2_R1_CPU_PREFLIGHT_FIXTURE_REPAIR_AND_NATIVE_RETEST_REPORT.md) | ?? → INCLUDE | 首笔 NATIVE_VERIFIED，全组 3/4 | 32 |
| [LIFECYCLE_MRTA_S3_L2_B_NATIVE_NORMAL_COMPLETION_AND_REWARD_VERIFICATION_DESIGN_REPORT.md](../20261121/LIFECYCLE_MRTA_S3_L2_B_NATIVE_NORMAL_COMPLETION_AND_REWARD_VERIFICATION_DESIGN_REPORT.md) | ?? → INCLUDE | DESIGNED_ONLY | 0 |
| [LIFECYCLE_MRTA_S3_EXP_P0_NATIVE_HANDOFF_DIFFERENTIAL_AND_EXPERIMENT_READINESS_REPORT.md](LIFECYCLE_MRTA_S3_EXP_P0_NATIVE_HANDOFF_DIFFERENTIAL_AND_EXPERIMENT_READINESS_REPORT.md) | ?? → INCLUDE | Native handoff 差异已定位 | 44 |
| [LIFECYCLE_MRTA_S3_EXP_P1_A_LONG_RUN_TRAINING_INFRASTRUCTURE_AND_EVIDENCE_MANAGEMENT_REPORT.md](LIFECYCLE_MRTA_S3_EXP_P1_A_LONG_RUN_TRAINING_INFRASTRUCTURE_AND_EVIDENCE_MANAGEMENT_REPORT.md) | ?? → INCLUDE | IMPLEMENTED / CPU_VERIFIED | 35 |
| [LIFECYCLE_MRTA_S3_EXP_P1_B_HEADLESS_MULTI_UPDATE_NATIVE_PILOT_REPORT.md](LIFECYCLE_MRTA_S3_EXP_P1_B_HEADLESS_MULTI_UPDATE_NATIVE_PILOT_REPORT.md) | ?? → INCLUDE | PARTIALLY_VERIFIED | 37 |
| [S3_MILESTONE_CLEANUP_R2_APPROVED_PHYSICS_TRACE_DELETION_REPORT.md](S3_MILESTONE_CLEANUP_R2_APPROVED_PHYSICS_TRACE_DELETION_REPORT.md) | ?? → INCLUDE | APPROVED_DELETION_COMPLETE | 5 |
| [S3_MILESTONE_CLEANUP_R3_SECOND_BATCH_PHYSICS_TRACE_REDUCTION_REVIEW_REPORT.md](S3_MILESTONE_CLEANUP_R3_SECOND_BATCH_PHYSICS_TRACE_REDUCTION_REVIEW_REPORT.md) | ?? → INCLUDE | 定向审阅，0 B | 41 |
| [S3_MILESTONE_CLEANUP_R4_APPROVED_SECOND_BATCH_PHYSICS_TRACE_DELETION_REPORT.md](S3_MILESTONE_CLEANUP_R4_APPROVED_SECOND_BATCH_PHYSICS_TRACE_DELETION_REPORT.md) | ?? → INCLUDE | APPROVED_DELETION_COMPLETE | 5 |
| [S3_MILESTONE_PHYSICS_TRACE_REDUCTION_DECISION_REPORT.md](S3_MILESTONE_PHYSICS_TRACE_REDUCTION_DECISION_REPORT.md) | ?? → INCLUDE | R1 文件决策，0 B | 20 |
| [S3_MILESTONE_REPOSITORY_INVENTORY_AND_STORAGE_CLEANUP_AUDIT_REPORT.md](S3_MILESTONE_REPOSITORY_INVENTORY_AND_STORAGE_CLEANUP_AUDIT_REPORT.md) | ?? → INCLUDE | READ_ONLY 盘点 | 16 |

四个 Native 10/300 发布入口的 latest、generation 和小型 manifest 摘要与原盘点一致。每个 generation 的 26 个组件路径均在（共 104 项）；未加载权重、Adam 或 ValueNorm，也未重新校验大张量内容。版本化配置使用相对路径引用 U1，普通 Git/LFS 不包含 logs 中的训练来源或优化状态。本机 git-lfs 列出 28 个路径；未检查远端 LFS 备份。

R2 与 R4 均为 APPROVED_DELETION_COMPLETE，依次删除 6 个、18,162,627,336 B 和 4 个、25,198,231,199 B。累计 43,360,858,535 B，按旧盘点估算剩余 63,533,526,499 B。下列十个名称来自两份执行 JSON，是有意放弃的全量原件；未来报告或收据中的原字节引用可能无法读取。这些历史缺失不计为本轮 Native 建场阻断。[R2 原记录](physics_trace_deletion_execution.json) · [R4 原记录](physics_trace_cleanup_r4_execution.json)

```text
logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e/attempt_01/probe_trace.jsonl
logs/scan_assignment/20261028_cr12_two_task_recovery/attempt_01/probe_trace.jsonl
logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_49671d6a/attempt_01/probe_trace.jsonl
logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_b9a07034/attempt_01/probe_trace.jsonl
logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_e39f2a8f/attempt_01/probe_trace.jsonl
logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/probe_trace.jsonl
logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_d337ac24/attempt_01/probe_trace.jsonl
logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_87f7ddd8/attempt_01/probe_trace.jsonl
logs/scan_assignment/20261115_cr12_fixed5s_handoff_frozen_w1_01/attempt_01/probe_trace.jsonl
logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01/probe_trace.jsonl
```

## 手动决定与停止点

建议单次提交主题为 `feat(mrta): establish bounded-capacity native training pipeline`。精确暂存命令和范围见手动方案。对普通检出仍须交代外部场景输入；未要求恢复已删 raw、提交 ignored 权重或为使工作树干净而混入历史测试。没有运行暂存、提交、推送或远程同步，也没有更改模型、清理数据或启动 Isaac。等待 GPT 独立 Review。
