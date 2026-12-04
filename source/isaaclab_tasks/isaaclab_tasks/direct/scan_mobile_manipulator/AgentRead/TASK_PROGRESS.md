# TASK_PROGRESS · 当前交接

工程基线为 `main@92316446`，已包含 S5 的 M3/N50 执行、空间协调及 R16/R17 文档。Observation vNext Research Design v1.0 已由 GPT 与用户审阅，配套实施规划已通过 GPT 与用户审阅。WP1–WP4 已通过报告级审阅。WP5 已完成 M3/N50 持续 500 秒业务验证及关闭缺陷的定向修复复验，现提交工程收口审阅。当前结果与运行状态见[唯一开发恢复入口](202612/20261203/LIFECYCLE_MRTA_OBSERVATION_VNEXT_DEVELOPMENT_PROGRESS.md)。U8 续训暂停。[统一研究设计](202612/20261203/LIFECYCLE_MRTA_OBSERVATION_VNEXT_RESEARCH_DESIGN.md) · [实施规划](202612/20261203/LIFECYCLE_MRTA_OBSERVATION_VNEXT_IMPLEMENTATION_PLAN.md)

## 当前研究与待决定事项

**作业周期与研究终点已确定。** 有效扫描交付即完成任务，旧 Pair 的必要收臂经真实反馈确认后，机器人恢复接单资格。Episode 成功需要全部扫描交付且必要收臂均已完成。旧版由后继 Claim 触发 departure。vNext 已把无主收臂写进交付事务，直接 Claim、Mask/DVM、Resolver 与完整作业终止共用 Ready；M3/N4 实测覆盖了最后 C 至 Ready 的 55 个 D12。[现行作业周期](202612/20261202/LIFECYCLE_MRTA_POST_SCAN_RETRACTION_AND_ASSIGNMENT_READINESS_SOURCE_ASSESSMENT_REPORT.md) · [事务与终止实施路径](202612/20261203/LIFECYCLE_MRTA_OBSERVATION_VNEXT_IMPLEMENTATION_PLAN.md)

正式研究规模为三台同构 CR12、50 个任务，模型容量为 10 台、300 个任务。旧版 Actor/集中 Critic 分别为 19,751/19,741 维。vNext 保留七维 phase，实际输入为 16,951/19,941 维。R16 第 1032 个 OPEN 中 global21 和 global25 同拍均合法，其站位对 r0 实际占位和预留站的余量可区分。

此前 R16 的 22 个 OPEN 含 25 个有效机器人行、458 个合法候选。Actual AABB 与 Goal disk 在 24 个多候选行中逐行出现排序反转，三项目标量均有效的 354 条边中有 85 条由不同同伴提供各项最小值。v1.0 采用三个独立最小值、全体真实机器人有向 Start，以及本机候选详情与紧凑团队 Critic。vNext 时间和几何已共用同拍执行事实，按原合法域取值。当前数值样本和控制覆盖见开发总进度；表示变化对长期学习收益的影响待正式研究。[历史空间比较](202612/20261203/LIFECYCLE_MRTA_SPATIAL_RELATION_FEATURE_OFFLINE_ASSESSMENT_REPORT.md) · [原 Observation 源码评估](202612/20261202/LIFECYCLE_MRTA_OBSERVATION_REPRESENTATION_AND_SPATIAL_AWARENESS_SOURCE_ASSESSMENT_REPORT.md)

## 最近完成的工作

| 工作 | 已取得的证据 | 交接边界 |
|---|---|---|
| Observation vNext WP5 | 同一 Episode 到 500 s 交付 21/50、实测 Ready 21 次，23 次 Claim、26 个有效评价行，标准 TIME_LIMIT/ACK。180 s 同窗交付 18 项，R16 为 19 项。 | 原进程收尾超时退出 124。Lightweight 导出经真实 5,000 槽 CPU 重演及独立短 Native 复验，监督退出 0、无残留。正式训练待授权。[WP5 主报告](202612/20261203/LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP5_M3N50_SUSTAINED_NATIVE_VALIDATION_REPORT.md) |
| Observation vNext 实施 | M3/N4 完成全部 4 项及末段收臂；M3/N50 标准 H fresh U1、独立短 H 的跨幕 U1 和恢复 U2 各完成 K256 与真实 Actor/Critic 更新。 | 功能性验证完成，正式训练与里程碑提交待人工审阅。[Native 与学习证据](202612/20261203/LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP4_NATIVE_AND_LEARNING_VALIDATION_REPORT.md) |
| S5-C-R9 连续学习 | 从 U1 完成 U2–U8；U8 累计优化消费 2,048 个 D12、24 个有效 Actor 行。R9 续训期间有 9 次真实完成奖励进入优化。 | U8 是旧表示最近实际发布的学习代。有效决策样本仍少，策略质量和长训练收益尚待评估。[R9 续训及 checkpoint](202612/20261201/LIFECYCLE_MRTA_S5_C_R9_ROUTE_AWARE_NATIVE_ON_POLICY_LEARNING_CONTINUATION_REPORT.md) |
| S5-C-R16 业务停车 | 停车专项已关闭。单次 Native 非学习评价在 180.0 业务秒内结算 1,800 个 D12、22 次 Claim、19/50 项交付，Coverage AUC 0.19138889。 | 行政评价窗结束时 episode terminal=false，本次产生 0 次学习更新。[R16 实测与逐机结果](202612/20261202/LIFECYCLE_MRTA_S5_C_R16_OPERATIONAL_PARKING_NATIVE_AND_SUSTAINED_PROGRESS_VALIDATION_REPORT.md) |
| S5-C-R17 空间阻挡 | 离线还原 r2/global21 和 r0/global107 的实际选择及双向等待。r2 当时有 28 个合法任务；r0 仅有 global107 和 NO_CLAIM。 | 替代路线只在给定同伴驻留等条件下通过离线检查。R17 提出的冻结 R16、从 U8 续训仍为建议。[R17 分配机会评估](202612/20261202/LIFECYCLE_MRTA_S5_C_R17_SPATIAL_BLOCKING_AND_TASK_ALLOCATION_OPPORTUNITY_ASSESSMENT_REPORT.md) |

## 已收口阶段与继续适用的边界

- **执行与接手。** S2 执行层与 S3 动态恢复均已关闭。R2/R4 保存指定分配的正式验收；S3 在三机四任务的 Native 回合中验证了局部失败、Release、failed-pair 和跨机接手。任务归属与完成仍由 Authority 结算。[S2 收口](202611/20261129/S2_EXECUTION_LAYER_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md) · [S3 最终收口](202611/20261130/LIFECYCLE_MRTA_S3_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md)
- **运动与采集。** S4 工程已关闭。既有 Carrier 与六轴 Force Drive 的仿真工作档为线加速度 0.20 m/s²、偏航速度 0.35 rad/s。维护手册涵盖运动配置、RGB-D/WORLD 交付、记录模式和故障排查；实体验证仍在这些结果的范围之外。[S4 收口与 CR12 维护手册](202611/20261130/LIFECYCLE_MRTA_CR12_MOTION_EXECUTION_AND_S4_FINAL_CLOSURE_MAINTENANCE_GUIDE.md)
- **学习与恢复。** Phase B 已关闭。原表示的 U8 严格续训需要匹配原模型与语义配置；改变 Observation 后的实验需单独定义共同起点和比较组。vNext 已在独立 lineage 完成 fresh 与同版恢复测试，正式长训练待审阅。[Phase B 收口](202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md) · [Observation 兼容性分析](202612/20261202/LIFECYCLE_MRTA_OBSERVATION_REPRESENTATION_AND_SPATIAL_AWARENESS_SOURCE_ASSESSMENT_REPORT.md)
- **历史证据。** S2 清理收口时有七份原流完整保留、两份另存原始窗口。查旧 Journal 路径、复核范围及五资产恢复包时，以实际执行记录为准。`logs/scan_assignment/` 中的本机证据需与 Git 文档分别定位。[清理收口与实际执行清单入口](202611/20261129/S2_POST_CLOSURE_APPROVED_ARTIFACT_CLEANUP_AND_FINAL_CLOSURE_REPORT.md)

## 导航与原文归档

[按主题查主报告](REPORT_INDEX.md) · [项目工作与归档规则](AGENTS.md)

2026-12-02 整理前的工作副本已完整归档，含当日新增的 Observation 条目、各次失败及其当时的审阅状态。查找原存档中的相对链接时，从 `AgentRead/` 顶层解析。[原进度全文](202612/20261202/TASK_PROGRESS_ARCHIVE_BEFORE_HANDOFF_REFRESH_20261202.md) · [原索引全文](202612/20261202/REPORT_INDEX_ARCHIVE_BEFORE_HANDOFF_REFRESH_20261202.md)
