# Lifecycle-aware MRTA｜Observation vNext 实施规划

2026-12-03 · 供 GPT 与用户审阅 · 基线 `main@9231644686222f493e4e06a2cf90cdf18471ac33`。本次按 Research Design v1.0 追踪正式 S5 Native bounded 入口、执行、Authority 与 HARL 的实际消费者。文中的“现状”来自当前源码，“计划”指后续工程改动，历史数字沿用相应旧运行的口径。[统一设计 v1.0](LIFECYCLE_MRTA_OBSERVATION_VNEXT_RESEARCH_DESIGN.md)

## Part A　先改变作业周期，再接入新表示

**设计可以落在现有执行和学习系统上。建议第一个工作包打通“交付后无主收臂 → Authority 消费 Ready → 完整作业终止”。** 它决定谁可以提出新任务、谁仍在占用物理空间，以及最后一段业务时间由哪个 episode 消费。在这个关系正确之前，网络即使达到了新宽度，学到的仍可能是旧作业周期。

| 决定实施顺序的依赖 | 现状造成的具体问题 | 规划 |
|---|---|---|
| C、收臂义务与请求退役 | C 清 owner 后可立即出现新 Claim。旧 departure 在创建后继 binding 后才执行。最后 C 还能触发逻辑 reset。 | 同一次 Authority 结算先看见本槽待收臂事实。凭原收据退役扫描请求，持续由原 Slot/session 处理本机尾段。物理反馈产生 Ready。 |
| 合法集与数值 Observation | 当前先构造 I1 数值，再用 I2 计算合法行。vNext 的公共候选数、本机最后一个 legal 通道和“只为合法边估计”都反过来依赖这次计算。 | 从同一份已封存事实计算一次合法集，共用其 base/legal/行类型，再物化 I1/I2。保留原决策证据、同拍事务和仲裁。 |
| 新 Actor 与紧凑 Critic | 旧投影可从公共块广播出各 Actor。新 Actor 每行需不同的候选时间与余量。Critic 另读全队静态 Station，超时又必须取旧代状态。 | 同一实际域数据分别投影公共块、X_i 和全队静态站表。普通 OPEN 与旧代末边界共用 Critic 投影。同步版本化模型、存储和恢复。 |

执行机制与状态表示分开验证。Authoritative Ready、完整周期终止和真实尾段控制属于执行改进。静态路径时间、空间量和新张量属于表示改进。下文把 A–E 五个工作面合并为三个开发包与一次正式学习闭环，不按字段拆出五套系统或五轮 Native 验收。

**基线与调查范围。** 开始时工作区已有两份导航的修改，以及设计、三份研究报告和导航归档等未跟踪材料，索引为空。本次仅写本计划及两份导航。“REUSE”指原算法或合同可沿用，“EXTEND”指在原接口增量传递事实，“REFACTOR”指调整已有职责或先后顺序，“NEW”指源码缺少的必要能力，“UNCHANGED”指该机制的行为是本次对照的基线。类型针对表中具体职责，同一文件可承担多种职责。[原字段与学习链路](../20261202/LIFECYCLE_MRTA_OBSERVATION_REPRESENTATION_AND_SPATIAL_AWARENESS_SOURCE_ASSESSMENT_REPORT.md) · [Complete、收臂与终态](../20261202/LIFECYCLE_MRTA_POST_SCAN_RETRACTION_AND_ASSIGNMENT_READINESS_SOURCE_ASSESSMENT_REPORT.md) · [空间关系与局部计时](LIFECYCLE_MRTA_SPATIAL_RELATION_FEATURE_OFFLINE_ASSESSMENT_REPORT.md)

## Part B　按设计章节追踪源码差异

| v1.0 要求 | 当前正式生产者／消费者 | 分类与计划修改 | 依赖 |
|---|---|---|---|
| §1、§12　分配、执行与实验指标各有来源 | `fixture.assignment_problem` 产出几何成本。Resolver 采用正式提案、空间与原排序。运行记录交付、实际运动和等待 | **UNCHANGED** 保留原基线与动作仲裁。**EXTEND** 记录每机旧 Pair 的 C、反馈 Ready、真实执行/等待时长及团队双 makespan。 | 旧任务身份、同一业务 origin |
| §2.1–2.2　四态/六态及独立 Ready | `LifecycleAuthorityRuntime` 的派生与候选复核、`InitialClaimDeriver.derive_candidate` 及 Adapter 现以 owner/robot state 约束执行与直接 Claim | **EXTEND** 在同一 Authority 发布独立就绪事实，所有直接和间接 Claim 以其为准。**REFACTOR** Arm session 的 new-request/旧 departure 交接，拆开尾段运动授权和退役请求。 | 本次 C、旧 Pair、真实源和收据 |
| §2.3、§10.2　成功、Horizon 与异常 | `_finish_block`、`_finalize_physical_transition`、Authority 成功/非可行终止校验以及终态传输分处多层 | **REFACTOR** 统一“全扫描完成且必要尾段已清”的成功谓词和同拍优先级。核对 physical_terminated、ACK、reset、bootstrap。**REUSE** 原交付/失败账本。 | 权威事务先看见尾段集合 |
| §3–4　一次快照、查询域、决策资格 | `capture_learning_bundle` 捕获旧 P2 和 binding，`seal_current_event_policy_decision_bundle_v2` 计算 base、spatial 过滤、forced/DVM | **REFACTOR** 两者共享同一次资格派生。只在实际合法的新任务边算动态候选量，所有真实机器人的 Start 与执行上下文每个业务边界均有来源。 | 已发布 Ready、当拍物理样本 |
| §5.1　运输/站内双时间 | `select`、`compile_trajectory`、`ActualStartReference`、`work_for` 已有单段时间律、端点和步数。当前没有供全体合法候选读取的这两个估计量。 | **REUSE** 原静态障碍和运动律。**NEW** 小型按需成本查询、适当层级的缓存、双通道结果及各自 valid。只从实际控制编译中抽出必要的纯计算。 | 确定 Pair/场景、Ready 的起点、阶段开销来源 |
| §5.2　phase、剩余两分量与连续 WAIT | Slot、Arm session、Camera、路线等待与配对反馈各自持有相应事实，原 I1 没有统一投影 | **EXTEND** 在原执行快照中复制阶段、已确认进度与当前连续等待时钟，按相应阶段估计剩余，不创建另一个调度器。 | 真实 C/Ready 分界 |
| §6　Actual/Reserved/Goal 各取 min，本机 Station。团队预留与有向 Start | `CR12SpatialAllocation.snapshot` 只返回 blocked/reasons。`peer_disks` 当前按 mover 在路线预览及发车阶段调用 | **EXTEND** 保留原盒对比较中的带符号值，提取单机圆盘构造，按同拍共享。**UNCHANGED** 原同拍提案冲突、圆盘规划、路线准入及保护。 | 原 registered Pair、pre-Claim binding、整队实测 |
| §7　原点与固定尺度 | `_project_common_blocks` 直接用 WORLD 位置除 `scene_env_spacing`。Layout-B 固定 WORLD 工件边界已在场景中 | **EXTEND** 现有 scale/场景身份，集中处理有效值的平移和固定物理尺度。**REUSE** 原姿态表达、HARL 输入 LayerNorm 与 ValueNorm。 | 训练域尺度选择、场景身份 |
| §8–9　公共 18 块、本机 10 通道、紧凑 EP | `*_schema_contract_v2`、`project_bounded_policy_observation`、`build_capacity_models`、`BoundedTrainingEpisode.lift` 和历史存储以旧布局为依据 | **REFACTOR** 引入单一 vNext 字段描述和实际域/容量域三块投影，分别供 Actor/Critic 使用。从数值输入去掉旧冗余量。**UNCHANGED** 独立 HAPPO、M/N 容量、动作映射与外部 mask。 | 已冻结的同拍公共与候选事实 |
| §10.1–10.3　历史、successor、checkpoint | history/update/returns、terminal Critic sidecar、`BoundedOptimizationState` 和正式 driver 已提供完整 D12/K、跨 episode 与保存事务 | **EXTEND** 摘要、旧代 sidecar、归一化和表示身份。**REUSE** proposal 学习、团队奖励、GAE 和原优化参数。新版 fresh 配置从零初始化，单独结果目录。 | 同拍 I1/I2、完整周期终态及新宽度 |

现状入口可从 [Bridge.capture_learning_bundle／begin_block](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py#L272)、[I2 行与候选生成](../../../assignment_event_policy_decision.py#L496)、[初始 Claim](../../../assignment_initial_claim_runtime.py#L647)、[旧 I1 数值投影](../../../assignment_event_policy_evidence.py#L581)、[实际训练驱动](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py#L25) 顺序核对。

## Part C　复用哪些机制，在哪些接口补足能力

### C.1　一次交付在执行层结束扫描，在 Authority 开启尾段

**EXTEND · 来源与事务。** 在既有 Slot/ArmSession 保留机器人、episode、旧 Pair、claim/capture 身份、departure waypoint 引用与末段反馈，Runtime 是收尾状态与就绪证据的物理来源。保留原四态的 owner/任务需求派生，无主且有候选的机器人可仍为 NEEDS_ASSIGNMENT。即使如此，其尾段未确认时 Ready 仍为假。Authority 的 `ExecutionTransitionInput → EnvironmentExecutionFactsProducer.build_facts → ExecutionTransitionFacts → LifecycleStateStore/snapshot → P2` 携带逐机的就绪事实和必要尾段是否尚欠。沿用已有 generation、consume token 与 publication identity，选中行复制、reset 和 Claim 基线同样覆盖它们。两项事实可由同一份执行边界资料表达：`ready=false` 还可能代表执行中、不可用或初始化，不能用其反值统计欠收臂。首个 OPEN 从已测初始化边界建立资格。逻辑 rebuild 与新 Stage 的第一次物理就绪分别记账。旧四态/六态保留。[Runtime 初始化与反馈](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L829) · [环境事实构造](../../../assignment_lifecycle_authority_runtime.py#L548) · [事实合同](../../../assignment_lifecycle_transition_contract.py#L552) · [Store 及快照](../../../assignment_lifecycle_transaction_runtime.py#L493)

在完整 D12 末，沿用同一 binding 的 custody、OFF、持续扫描位保持及最终反馈，由 Adapter 在原 guard 内准备 C。**在派生终止前**把该 C 所产生的收臂义务、各旧尾段本拍已取得的端点确认一道交入事务。新义务先绑定已核验的旧请求身份，真实 delivery receipt 只能在 commit 后 ACK，随后才用该 receipt 完成本地运动交接。这样不存在“等待 receipt 才声明 pending、先判全扫成功”的循环。C 事务一次提交 task=COMPLETED、owner=−1 和权威完成增量。退出 guard 后奖励账本按该结果结算，Bridge 更新完成计数并生成交付收据，Camera/Adapter 再凭收据退役。必要尾段跨 D12 持续到真实 Ready。若该 Pair 的目标与原有连续稳定/可持位条件已有同源实测证据，可当拍确认或只保持至原确认条件满足，省去冗余运动。仅有一次低速采样或运输包络合格不充分。[完成、奖励、收据及退役](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py#L605) · [Adapter 精确收据](../../../assignment_cr12_execution_adapter.py#L568)

**REFACTOR · 无主运动。** 当前 `_begin_route` 取得新 binding 的 task-write 后，在新请求 `begin_transport_hold` 内切换目标/递增 request index，再读切换前保存的旧 `task_id` 所指 waypoint。拆出旧 Pair departure 的启动和末端锁存，由旧交付触发。复用实际 AGV/q 起点、waypoint 的 FK 目标与已有 IK 初值、`ActualStartReference`、`PointToPointMonitor`、原稳定窗、Drive 的 prepare/commit/readback/observe 和全队关节/Carrier 几何检查。只在当前 D12 admission 下给该机收尾段关节写权，保留原段及 command/source/feedback 身份。原 receipt 只读。修改 `_dispatch/_capture_context/_physical_boundaries`、adapter `_validate_report` 的无 binding 分支，分别证明固定空闲保持和执行中的健康收臂。Camera 保持 OFF、无数据、空当前 scan IDs，反馈每拍配对。原无主保持用 `source_valid` 代 holding。使用该标志为运动签发静止证明会使正常 D12 的证据失真。到位后持有实测参考，无任务亦可就绪。[路由触发](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L938) · [ArmSession](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py#L326) · [原到位窗口](../../../../../../../../scripts/environments/_cr12_pose_control.py#L589) · [控制授权与边界](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py#L537) · [Adapter 边界校验](../../../assignment_cr12_execution_adapter.py#L473)

**EXTEND · 进入分配的所有路径。** 新 Claim 在 `InitialClaimDeriver.derive_candidate` 的原 NEEDS_ASSIGNMENT/owner/task/failed 校验上读同一 P2 Ready。源基线、prepare/commit 的版本复核、Claim 成功后整队重新派生要保留其他机器人的 Ready 和欠收臂，获准机器人的新执行立即占用其资格。I2 的 `base_eligibility` 先包含 Ready，再做原动态 Station 过滤。Mask/DVM、原始 proposal 和基线、Resolver 的非 NO_CLAIM 路径读取同一 publication：今天 `capture_decision` 保存 available mask，但 `resolve` 独立复查结构/物理合法性，仅改 logits 或传 available mask 无法封住直接请求。Bridge 的 preclaim motion_ready 目前只是 `source_valid`，仍承担其真实来源核验。无主收臂行 base/legal=0，forced NOOP，effective=−1、DVM=0。已有 owner 的机器 forced continue 到唯一原任务。Ready 后也要当拍存在合法候选才产生 Actor 行。预指定、followup、Nearest、同版本冻结策略评价与学习入口均在同一 OPEN 消费新资格，保留 Resolver 原冲突排序和 Scanner 距离。[直接 Claim](../../../assignment_initial_claim_runtime.py#L647) · [C2 提交](../../../assignment_lifecycle_transaction_runtime.py#L4591) · [I2](../../../assignment_event_policy_decision.py#L563) · [Resolver](../../../assignment_event_proposal_adapter.py#L593) · [Bridge 正式与基线分流](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py#L337)

**REUSE + EXTEND · WAIT 和异常。** 旧 Station reservation 随已退役 binding 在下一快照中释放，实际车/臂/Carrier 继续参加全队几何。将工作中的无主尾段从 `_dispatch_waiting` 的 idle 接管及 `_check_wait_progress/_check_unserved_clearance` 的“无活动者”见证中排除。旧 `_wait_continuation_route` 只从**当前** DEPARTING 且 reached 写 `after_departure`，新 Claim 时应交接上一 Pair 已完成 departure 的实测来源，并按当前停车、包络、W8 等原条件核对，保留原 `egress_candidate` 的窄适用域。Ready 不自动批准任何路线。收臂失败保留已确认 C、已取得数据、已记奖励与如实到达的保存/收集状态。停止在原 first-failure 边界，不对已完成项发 Release/F，不补残块。交付前 S3 指定的 ARM 失败分支沿用既有适用范围。[WAIT 判定](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L1199) · [空闲接管与无进展](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L1794) · [egress](../../../../../../../../scripts/environments/_cr12_route_admission.py#L162)

### C.2　名义时间和动态剩余时间（Workstream B，§5）

**静态路径的现成入口与缓存边界。** `_cr12_point_to_point.select(start,end,bounds,peers,config,domain_m)` 已能以空同伴列表求静态路线。它以实际 WORLD AGV 起点和候选 Pair 主 Station 为端点，用现有包络半径检查工件与坐标域。直达失败时，用工件外扩角点和端点构造可视图，按边长运行 NetworkX Dijkstra，按累计路长分配最短 yaw。当前图在该次调用内生成，`settings/collider_corners` 的静态缓存、`TeamRouteAdmission` 的同拍动态预览、`FrozenScenarioReuse` 的冻结场景构造以及离线 prepare_cr12_execution_domain.prepare 的 IK/Pair 计划缓存各有专用语义。离线缓存按场景/搜索依赖和样本目标分层，路线配置变化可使计划失效而复用 IK，未按每次 OPEN 实测浮点起点求动态成本。它们都未提供作为 OPEN 特征的任意实测起点成本。[路径选择 L76–129](../../../../../../../../scripts/environments/_cr12_point_to_point.py#L76) · [同拍动态准入 L134–160](../../../../../../../../scripts/environments/_cr12_route_admission.py#L134) · [冻结场景作用域](../../../../../../../../scripts/environments/_cr12_frozen_scenario_reuse.py#L20) · [离线准备分层键 L137–139](../../../../../../../../scripts/environments/prepare_cr12_execution_domain.py#L137) · [已有准备缓存及其依赖测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_point_to_point.py#L22)

候选只查 Ready 行的合法边。可在已有场景/实例拥有者内按需记忆静态查询结果，存 waypoint/标量而不存控制包。键至少涵盖未量化的真实起点、目标坐标及 yaw、坐标域、工件尺度和位姿对应的 WORLD bounds、包络与规划配置/版本。若只缓存平面折线，yaw 由该次端点重建。若缓存带 yaw 的完整路径，则端点 yaw 必须在键中。缓存时间再加入对应运动档、planning 速度上界、dt 及首趟交接合同，跨实例命中要求这些语义一致。细微实测移动会降低命中率。先复用现成查询，若之后测到绕行建图成为瓶颈，才在同一算法中复用静态角点/可见边，并在每个新起终点重算相连边。实际发车仍以同拍真实构型、同伴圆盘和原动态准入重新检查、编译。

**运输时间。** S5 走 `work_for` 档。建议从 `compile_trajectory` 提取只生成腿与步数的纯数值段，与真实编译共享。令 `D(d,v,a)=max(1.875d/v, sqrt((10/√3)d/a))`。每腿 `n=max(1,ceil(max(D(平移长度,min(planning_v_max,参考线速),线加速度),D(|最短转角|,参考角速,角加速度))/H))`，H=1/120 s。平移与转角同步，各腿在转折点以五次曲线停稳，内部起点不重复发包。即便零位移且零 yaw，现行一般站点分支仍保留至少一个运动 interval。全路线实际 target 数为 `sum(n)+3`（含第一包和两包重复终点）。该数与 `metrics.duration_s=sum(n)*H` 的口径不同。由 launch 到交接的名义占时按 target 消费和初次运输额外 120 个无发包 OBSERVE interval 计算，续运不加这 120 拍。调度前等待及启动 origin 不额外摊作固定 tick。当前完整编译还执行身份、端点、原有预算、包序列及保护检查，不能对所有候选调用整套编译作为估计器。[生产腿、取整与包序列 L537–603](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py#L537) · [运动律](../../../../../../../../scripts/environments/_cr12_bounded_motion.py#L59) · [档位](../../../../../../../../scripts/environments/_cr12_speed_integration.py#L45) · [实际反馈与首趟 OBSERVE L849–859](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L849)

**站内名义。** 场景已有 Pair 端点 IK seed 与六轴 departure waypoint。以名义到站 AGV 和目标 Scanner WORLD pose 用同一受限域求名义定位端点，再用原 waypoint 及同一 FK/seed 规则取名义收臂端点。受理范围内可按 Pair、站位、目标、机器人几何/关节限位、seed 和 waypoint 缓存这两个名义端点。每次候选行用当前实测 Ready/运输保持 q 计算行程。seed 本身未必等于求解和 float32 回转后的 q1。在实际 segment 上优先直接使用已经编译好的端点和步数。工作档的关节弧长取六轴最大绝对角差，`arc_steps=max(1,ceil(D(max|q1−q0|,v_joint,a_joint)/DT))`。每个**实际需要**的 segment 的 `reference_steps` 还含原 120 步 bridge。估计一条尚未 Claim 的边时，按名义测量位到该 Pair 的 departure 目标计入收臂。在 OPEN 已是 Ready 不能证明未来交付时仍已收好。活动任务只有在交付边界已有同源实测确认时，才依 Workstream A 跳过对应运动。真运动仍从该刻实测关节、基座求解、配对反馈及确认。站内名义分量缺测只关自身 valid，运输失败同理。区分真实零、未知、合法性和 Pair 静态许可。[正式 Pair seed 生产选择](../../../../../../../../scripts/environments/_cr12_demo_reference.py#L47) · [端点及时间律 L64–92](../../../../../../../../scripts/environments/_cr12_reselected_control.py#L64) · [旧 Pair 收臂参考 L387–397](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py#L387)

到位窗在 reference 末段才开始累计合格反馈，现有条件含 121 个样本且跨度至少 1 s。可用原稳定跨度作为名义基准，或用正常同口径数据估计 reference 末到稳定的剩余时长，不能把同一窗口算两遍。两段的 `total_steps=reference_steps+positioning_after_bridge_intervals` 含最大允许余量，不作典型时长。扫描/关闭/交付开销宜用已有正常 receipt 的同 capture_id 业务 post 估计，保存常量来源与口径。墙钟 timeout、失败样本、同伴 WAIT 和定位运动本体不混入。R16 旧例 r1/local18 的 ON、fresh/业务 OFF、交付分别为 post 1829、1832、1838，说明采集与 D12 对齐可分清。该单例不定标整个场景。在实际 MEASUREMENT 已有 OFF 时，用当前块剩余 interval 数（代码 `12−len(_intervals)`，可为零）替代相应名义交付尾，不再追加完整常量。尚未开始的站内阶段只计一次。[稳定条件 L589、663](../../../../../../../../scripts/environments/_cr12_pose_control.py#L589) · [物理采集、确认和 D12 尾 L1684–1725](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L1684) · [封存事件](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/delivery.json)

**每机运行上下文投影。** 从同一 post 的 Slot、Arm session、已消费反馈、Camera 交付与 Authority 发布复制只读事实。阶段用已知事件归属，建议按下表解释。history 累计工作量只写实验分析。

| 投影 | 当前生产/新增交接 | 剩余运输 / 剩余站内 与 WAIT |
|---|---|---|
| IDLE | 已实测 Ready 的初始保持或正常 `IDLE_MAINTENANCE` | 两项均为有效零，W=0。主动 NO_CLAIM 不产生 WAIT。 |
| TRANSPORT | 当前 Claim 已成立的 `CLAIMED`/准备准入、`ROUTE` 和首趟到站 `OBSERVE` | 已准入用 `target_count`、首趟交接与反馈侧 `route_completed` 算余量。未有新计划可用可信静态成本。站内估计尚未开始的全部阶段。 |
| WAIT_ROUTE | `WAIT_FIRST_ROUTE`、`WAIT_CONTINUATION_ROUTE` 真实进入后保持/重评 | 无有效路线用有依据的静态剩余或 invalid，不能消耗未运行的路线。站内估计保留。W=(当前 post−对应 wait.started)×H，重评延续旧 started，解除/退出/重置归零。同拍进入并驶离的 WAIT 为零。 |
| POSITIONING | Slot `ARM`，session `ARM_POSITIONING` 且 `segment_kind=ARM`，至实测 positioned | 运输为有效零。用反馈侧 segment-local index 计算 reference 剩余，加尚需的稳定、测量/交付及收臂。 |
| MEASUREMENT | 已实测 positioned 的 `HOLD_CAPTURE/HOLD_OFF/COMPLETION_BLOCK_HOLD`，含 STOPPED 后同拍待 C 的交接 | 运输零。按已发生里程碑更新剩余测量/交付，加该任务收臂。 |
| RETRACTION | C 已发布到实际 Ready 之前，含待首个收臂写入、`segment_kind=DEPARTURE` 和稳定确认 | 运输零。只保留旧 Pair 收臂的已确认 reference 剩余与待稳定时间，脱离旧 binding 后仍有来源。参考已尽而未达稳时 Ready 仍为假。 |
| OTHER 候选 | 可发布的真实 UNAVAILABLE、已知异常取消保持/恢复交接等六类之外业务情况 | 各分量仅在有依据时有效。失败运行的残块不生成训练样本。padding 或未知字段不冒充正常 phase。 |

`route_submitted` 计已写包，`route_completed` 在采样/回读更新。关节用 `observe` 配对后的 `last_feedback.local_step`（与本段来源身份核对），而非已发命令数。活动路/段替换时换来源，余量允许上调。在新作业周期下，旧请求退役后的 `REQUEST_COMPLETE` 必须结合 pending 收臂与 Ready，不能仅按 phase 字符串归类。CPU 可扩充现有 route、reference 和到位窗用例验证静态直达/绕行、零移动和纯转角、首续趟、参考结束未达稳、实测滞后一拍和 WAIT 重置，跨 D12/旧代 sidecar 再检验同一上下文的可取得性。[Slot 与反馈生产者](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L839) · [WAIT 时钟](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L1130) · [局部反馈步号](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py#L221) · [参考边界 CPU 用例](../../../../../../../../source/isaaclab_tasks/test/test_cr12_controlled_first_requests.py#L77) · [稳定窗 CPU 用例](../../../../../../../../source/isaaclab_tasks/test/test_cr12_pose_control.py#L278)

### C.3　空间关系共用一份实测几何（Workstream C，§6）

**EXTEND 原比较。** `CR12SpatialAllocation.__init__` 已把各 registered Pair 的静态 Station 刚性 AGV 盒按 WORLD 轴、每侧 2 mm 外扩缓存。同代 Station xy 直接从同一方案表取。`snapshot(samples,current_tasks)` 在至少一行无绑定时构造实测同伴盒，比较各无绑定机器人静态许可的候选站，输出 blocked 和按同伴、原因排序的记录。把 `_overlaps` 内已经计算的最大分离轴值保留下来：每个盒对先取三个轴的最大带符号余量，逐候选对适用的全部盒对及同伴取最小值。Actual 使用同伴实测全体 collider 和 Carrier，Reserved 使用同伴**既有承诺站**的刚性 AGV 盒。两类分别归约，原负值阻挡、零接触处理、布尔形状和 reasons 顺序都可在同输入下逐项对比。获取 Station xy 与是否持有 reservation 是不同查询。前者对所有静态许可 Pair 始终有效，后者只对仍有承诺的本机有效。旧任务完成后实体仍占位。原布尔查询域可以比 feature 域宽，最终仅把合法边的连续目标量写入本机 X。[Station 表及原投影](../../../../../../../../scripts/environments/_cr12_spatial_allocation.py#L28) · [实测几何与 Carrier](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py#L147)

**EXTEND 原圆盘计算的共享范围。** 目前 `peer_disks(samples, mover)` 跳过自身，再用其余每台 AGV 的 WORLD xy、link 碰撞盒角点、Scanner xy 和基座半径构造圆盘。不同 mover 重调用会重复变换几何。将这一单机计算从原函数提取，保留原调用兼容性。同一边界只算 m 台真实机器人的 `(center,r_actual)`，连同实测源身份供本次查询使用。固定运动方基座半径约 0.6801684 m。Goal 对本机每条合法边分别算到所有有效 peer 的平面圆盘间隙并取 min。Start 对每个有序 i≠k 算 `norm₂(p_i−p_k)−r_move_i−r_actual_k`。两个方向可能不同。公共块中的 Start 保留所有方向，M3 是 6 项，M10 是 90 项。不按 task 轴复制。原 `select` 的端点拒绝仍在原规划流程中生效。三个目标量独立取 min，初版网络不输入 argmin。历史研究曾推荐比较带身份表示，v1.0 已选择聚合值与全队位置、阶段、预留组合。[圆盘构造及规划端点](../../../../../../../../scripts/environments/_cr12_point_to_point.py#L45) · [预览与真实发车](../../../../../../../../scripts/environments/_cr12_route_admission.py#L134) · [设计取舍](LIFECYCLE_MRTA_OBSERVATION_VNEXT_RESEARCH_DESIGN.md#L188)

| 求值场合 | 需要的空间数据 | 原机制与增量 |
|---|---|---|
| 普通 OPEN，有 Ready 及合法候选 | 整队实际几何、已有 reservation，全队 Start，合法边 Actual/Reserved/Goal | 同一 post 复用一次圆盘表及原 AABB 比较。已完成／不可选任务的静态 Pair Station 可留在张量，动态值不查询。 |
| 全队运输、收臂、等待或当拍全 forced | 团队当前 Start、实际仍有效的预留、phase/Ready、两类候选数和静态站表 | 历史 `snapshot` 在全绑定时可跳过实际盒比较。vNext 仍从该拍全队来源准备圆盘，而不为零合法行批量算目标或名义时间。收臂中无 owner 也参与 peer 几何。 |
| 旧代末拍（含 TIME_LIMIT） | 同一个旧代的全队 Start、实际占位、最终仍有效预留和最终 P2 的 base/legal 数，不需要 Actor 的目标量 | 在旧 Stage 退役前复制当拍动态源，可从同一输入复用已算的实测圆盘与盒。若该拍 C/R 改变 owner，要用事务后的承诺重新筛 reserved/counts。无需发出虚构 OPEN 或下一代采样。 |

**有效性判定。** 正式 M3 路径每个物理拍由 `TeamNative.capture_boundary` 同步取全体样本。`callback`、几何及逐机 source receipt 在公共边界核对 AGV、link、Carrier 与反馈。`fixture.assignment_problem` 同样从这些样本抽取 Base/Scanner。已核查的正常正式路径没有“保留真实实体、任一所需 link 缺失、仍成功消费完整 Native D12”的常规分支。采集/几何故障、旧 sidecar 少字段以及旧测试桩只给聚合位置是不同情况。后两种要补足版本化输入的真实来源，不能用零伪造。由此首版可采用 v1.0 的**因子化有效域**，不预增每项 gap-valid 张量。若实施发现可正常结算但部分几何确实不可取得，先明确缺哪一个实际来源。仅在该兼容入口以共享 peer/source validity 或必要的最小独立位表达，重算宽度与指纹。若 min 依赖的同伴集合不完整，标记未知，不能从幸存者暗中算出看似完整的最小值。这个有效位只描述特征。[全队同拍采样](../../../../../../../../scripts/environments/_cr12_multi_robot_native.py#L107) · [运行时反馈与接纳](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L763) · [物理及问题输入](../../../../../../../../scripts/environments/_cr12_multi_robot_fixture.py#L132)

| 编码实例 | 具体结果 |
|---|---|
| 无真实同伴／无其他同伴 reservation | Actual/Goal 或 Reserved 的适用集合分别为空，数值填零。可由 robot-valid 或其他机器人的 reservation-valid 逐项识别。相应有定义时的真实零间隙仍有效。 |
| 某台真实机器不可用／无下一次分配资格 | 保持 robot-valid=1、原四态及能测到的物理占位、Start。Ready 与实体是否存在分别编码。padding、自身不作 peer。 |
| Pair 未注册／已注册但不可选／完全已交付 | 未注册时 P=0，Station/dynamic 均无值。已注册时静态 Station 保留。legal=0 的动态字段填零。已交付任务仍 task-valid=1、COMPLETED、UNOWNED。占有者最后一列只给真实无主任务，padding 整行零。 |
| 名义或剩余时间缺测／真实零 | 运输与站内分别给 valid。合法候选可以只有一个估计成功。Ready 的两项剩余可为有效零，非 WAIT 及刚进入 WAIT 都可 W=0，由 phase 区分。 |

### C.4　从同一份 OPEN 生成 Actor 与 Critic 输入（Workstream D，§7–9）

**REFACTOR。** 正式 `MultiRobotLifecycleBridge.capture_learning_bundle` 先固定 `_samples`、旧 P2 和现有 binding，做 Station 快照，再将 physical evidence 交给 I1。I1 当场生成 Actor/Critic 数值，之后 I2 才从 I1 算 base eligibility、legal targets、DVM 与强制动作。vNext 把候选数、legal 位和合法域上的时间/余量放进数值输入，这里有真实的先后依赖。建议将 I2 的**现有**集合推导提取为纯计算，消费同一 OPEN 的 P2、就绪、Pair/failed 和 spatial_blocked。让 I1/数值投影和随后封存 I2 共用该结果，或先封存原始 I1/I2 再完成数值投影。基础数与合法数分别除以实际 n，均不含 NO_CLAIM、继续原任务或 padding。保留 resolver 所需的 `cost_matrix` 与原排序、初始/连续 OPEN 的唯一对象身份及 Proposal 生效前的预留。[实际采集与各求解分支 L272–293、337–425](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [I1 数值投影 L581–657、961–1003](../../../assignment_event_policy_evidence.py) · [I2 合法性 L496–594、639–665](../../../assignment_event_policy_decision.py)

**REFACTOR。** 版本化 schema 描述与 `PolicyCapacity` 的宽度推导。旧 `_layout` 在主体末尾追加两类 validity。旧 `project_bounded_policy_observation` 检查每个 Critic 源块等于每个 Actor 对应块，随后整队广播。vNext 把 validity 并入 C 指定位置，以同一组 C 源字段分别拼 Actor `[ID_i,C,X_i]` 和单团队 Critic `[C,S_xy_all]`，只比较/广播 C。X_i 每任务 10 列依次是 Station xy、两种名义时间、两种时间有效位、三个独立 min 和 legal_new_task。后四项以合法域派生，不引入 argmin。Critic 静态站位形状 [M,N,2]，依 P 取值，当前不合法或已完成的有方案 Pair 仍保留站位。前缀实际→容量映射继续用真实有序机器人和本集 taskset/local/global 映射，owner 的 UNOWNED 从实际 m 转到容量 M 最后一列，padding 的 owner 全零。Start 对 i,k≠i 按容量槽升序写入第 `k−1[k>i]` 列，i、k 未实例化的槽留零。现有轴 resolver 只知 M、N、M+1、N+1，需补 M−1。不要叠加历史末尾 validity。M3/N50 若等容量投影仅是 1815/1612 宽度，正式模型实际接收 16951/19941（七相位）。[源/目标 layout 与投影 L143–176、220–344](../../../assignment_bounded_policy_representation.py) · [正式 lift L42–71](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py) · [v2 descriptor 与旧维度 L578–653、693–760](../../../assignment_event_profile_schema_contract_v2.py)

**REUSE / EXTEND。** 原物理 16 列裁去固定 reach、near/far、FOV cos，余下 Base xyz/yaw sin/cos 和 Scanner xyz/规范化 wxyz 得每机 12 列。Robot 四态按 EXECUTING、NEEDS_ASSIGNMENT、WAITING_FOR_TASK、UNAVAILABLE 保留，另行移出冗余 available。Task 六态按 AVAILABLE、CLAIMED、NAVIGATING、ALIGNING、COMPLETED、TEAM_INFEASIBLE 保留，保留 task owner，反向 owned-task 从网络移出，执行/forced-continue 仍按真实唯一 owner。Scanner 距离矩阵供 Nearest、Resolver 排序继续使用，completion count 保留奖励归属及工作负载分析。按有效位先选真实位置再统一 `(p_world−o_scene)/L_ref`，xy 同理。有效间隙保留符号除 G_ref，时间除 T_ref，仅变换有效位置，无效位置填零，二值字段保持 0/1。旧 projector 直接除 scene_env_spacing。正式入口硬编码 4 m，不能把这个长度当坐标原点。S5 实例沿用固定 scene 模板的 workpiece WORLD bounds，可在固定场景合同显式声明中心或按其 WORLD bounds 中点确定，然后在场景身份中冻结。当前模板采用后者约为 (0,0,1.18248315) m，网格 registration translation 是另一个量。同一场景不同任务抽样共享此中心。ValueNorm 仅处理价值/返回。保留输入 LayerNorm，其统计仍包含 padding，不引入在线输入归一化。[物理字段 L581–657](../../../assignment_event_policy_evidence.py) · [旧模型初始化及 4 m L64–84](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [S5 实例继承 scene L52–93](../../../../../../../../scripts/environments/_cr12_surface_instances.py) · [WORLD bounds L62–74](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/scene.json)

**字段布局核对。** §8 的 18 个公共子块按设计次序排列。以下区间是七维 phase、M10/N300 的公共块内部 offset，左闭右开。数值从实际域产生后再映射至容量轴，块内按末轴最快展开。[设计字段与逐项 offset](LIFECYCLE_MRTA_OBSERVATION_VNEXT_RESEARCH_DESIGN.md#L231)

| 公共块区间 | 固定顺序 | 来源与频率 |
|---|---|---|
| [0,240) | robot physical 12/机、robot 四态、Ready、phase | 同拍 Base、Scanner 及权威/Runtime 事实。Base xyz + yaw 的 sin/cos，Scanner xyz + 单位、统一符号的 wxyz。 |
| [240,350) | 两项 remaining、两项 remaining-valid、当前 WAIT、reservation xy+valid、base/legal 两比例、robot-valid | 执行事实逐 D12。候选数的分母均为实际任务数 n，能否采样由独立 DVM 决定。 |
| [350,7850) | task pose、task 六态、task owner、task-valid | 实例 Viewpoint xyz+wxyz、动态 P2，owner 轴 M+1。 |
| [7850,13941) | 静态可行性 P、累计 failed-pair F、有向 Start、episode progress | P/F 各 M×N。Start 每个容量机器人去掉自身一项。进度 t/H 以本 episode 业务 horizon 定义。 |

七维时 Actor 的区间为 ID [0,10)、公共 [10,13951)、本机 X [13951,16951)。Critic 为公共 [0,13941)、全队静态 Station [13941,19941)。初步建议保留 OTHER 作为第七列，用于真实 UNAVAILABLE、可发布的取消保持等六种正常阶段之外的状态。实施时对正常入口、有效异常边界及末态逐个映射。若六类加既有 lifecycle 能无歧义表达，可按 v1.0 移除 OTHER，两个网络同时减 10。OTHER 只用于网络投影，未知数据不归为 IDLE。全局任务 ID 只进实例映射和证据。真正的位姿零和间隙零、缺失填零以及 padding 在归一化前就应能区分。

七相位容量公式为 `D_C = 35M + 15N + 3MN + M(M−1) + 1`、`D_A = D_C + M + 10N`、`D_V = D_C + 2MN`。若末态兼容入口确需新增有效位，普通及末态的布局、宽度、模型和 checkpoint 指纹一并重算。

## Part D　一个业务边界怎样贯通决策、运动与学习

```mermaid
flowchart TD
    P["旧代同一 post 的整队反馈、执行进度和实例静态表"] --> T["Authority 结算 C/R/F 与 Ready、待收臂"]
    T --> Q["发布 P2、完成计数和本槽结果"]
    Q --> R["按实际 C 结算奖励，有交付则凭收据退役 Camera/Adapter 请求"]
    R -->|仍欠尾段且继续| W["无主尾段由本机 Slot 在当前 admission 内执行"]
    W --> P
    Q --> H{"是否到终止边界"}
    H -->|继续| B["下一 OPEN 的 Ready、base/legal 与既有预留"]
    B --> X["同一 I1/I2：实际域 C、各 X_i、静态站表，再做容量投影"]
    X --> A["外部 mask 加 DVM，Actor 提案或强制动作"]
    A --> J["Resolver → 直接 Claim → effective → 新 binding"]
    J --> P
    H -->|TIME_LIMIT 或真终止| V["旧代末拍 C 加全队静态站，关联旧 transition"]
    V --> S["保留旧代 sidecar，完成 ACK 和场景交接，K 窗返回按原因取旧值或零"]
```

图中线条给出数据依赖。实际 finish 路径在提交前封存末拍物理副本。终态侧所需事实可据最终发布和本槽 receipt 对齐，逻辑重建、ACK 与物理 Stage 交还沿用各自的先后。不能等新场景已就绪才重新读取旧机器人。一次性捕获并不要求所有派生值都进入物理事务：静态路径时间、CPU 圆盘归约、归一化和网络投影均在决策取用阶段处理，不在相机 completion guard 内做耗时计算。

### D.1　末槽成功、超时及下一场景

以真实任务维度和已交付作业尾段计算 `success = all_scans_completed_after_C && no_required_retraction_pending_after_feedback`。沿用原有永久 TEAM_INFEASIBLE 证明作为另一类真终止。保留 `all_terminal && !all_scans_completed` 中对任务永久不可行的独立识别。若把后一项直接改为 `!cycle_success`，全扫描、待收臂也会误中 `NO_FEASIBLE_TASKS_REMAIN`。短期无候选、全队收臂或等待只改变决策资格。继续使用 `ALL_TASKS_COMPLETED` reason 时，在 vNext 合同内明定其完整作业含义。在同一旧 episode 末拍先封存物理公共量及版本，结合最终 C/owner、Ready、尾段状态求出 post-state 与 Critic 输入。统一下列消费者。

| 消费者 | 所需调整与保留 |
|---|---|
| `MultiRobotLifecycleBridge._finish_block` 的 `will_finish`，Domain 的 `_build_transition_input/_finalize_physical_transition`，Authority 的独立校验 | Bridge 629 的完成计数和 Domain 1446/1571 的覆盖全真目前都直接代表成功。后两处构建及独立重算 `physical_terminated`，必须同时反映旧本槽最终 C 与必要尾段确认。`physical_truncated/time_limit_reached` 与相同业务 Horizon 对齐。对齐新终点，在 Store 不变量 447、Authority 派生 1739、交叉校验 2357–2416，以及合同描述的全扫映射同步改口径。保留独立复核。全部扫描+仍有尾段→NONE（未到 H）。H 仍有尾段→TIME_LIMIT、100%覆盖。恰在 H 满足完整成功→成功，零 terminal bootstrap。 |
| 交付/末态 ACK、return、替换场景 | 奖励继续使用 `ΔN_complete − 0.004 × Δt_business`。只有一项 C 的正常 D12 为 +0.9996，同拍多项按实际增量。最后一项 C 的完整奖励槽照常提交，随后 D12 若全机 forced 仍有 Critic 和团队每 0.1 秒 −0.0004。真实终点停写、按实际 reason 分流。Bridge 708 的 `stopped_horizon` 用权威 TIME_LIMIT，勿用已有完成数是否等于 N。保留 timeout 时停止旧机世代、ACK 不重建的合同，带走旧末态 sidecar 再换 Stage。正常成功在尾段结束后沿原 logical rebuild/ACK 交接。不能在剩余尾段随 ordinary reset 清空或借新 episode 的特征。 |
| 跨 K 和 checkpoint | 正常跨窗以未步进的下一 OPEN 值 bootstrap，TIME_LIMIT 取旧末态并切断跨代 GAE，真终止取零。仅在真实完整 K 的 reviewed 更新后按末记录的 termination reason 决定 optimization/strict boundary。保存时区分尾段中断与完整作业终止。恢复不在旧优化权重上续接物理收臂。 |

[Bridge 同拍与 stopped ACK](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py#L629) · [Domain 两处分支](../../../assignment_event_profile_runtime_domain.py#L1427) · [Authority 独立校验](../../../assignment_lifecycle_transaction_runtime.py#L2357) · [旧合同物理终止映射](../../../assignment_lifecycle_transition_contract.py#L2858) · [终端运输 ACK](../../../assignment_event_terminal_transport.py#L578) · [旧代 Critic](../../../assignment_event_terminal_critic_sidecar.py#L487) · [换 Stage](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py#L158) · [checkpoint](../../../assignment_bounded_policy_checkpoint.py#L238)

### D.2　学习、终态与版本接合（Workstream E，§3–4、§10）

**UNCHANGED / EXTEND。** `BoundedTrainingEpisode.select` 对 DVM 真行使用 Actor 原始 Proposal（含采样 NO_CLAIM）、当拍 capacity mask 与行为 logprob，将实际域 NO_CLAIM=n 对应容量 N，提交 Resolver 和 Authority 后保留 effective 及其身份。落选提案不被 effective 回写。拥有活动任务的行仍强制继续，无主收臂行强制 NOOP（无 Actor 样本）且正常反馈推进，Ready 后仍须有原合法新任务。Collector 以真实 D12 和团队奖励推进 EP 值/GAE。Nearest / 外部前缀入口共用同拍业务资格及仲裁，使用原 Scanner 排序。评估器的观察/模型构建依据 vNext 版本。旧脚本回放可显式按旧合同解释。保持 K256、跨 Episode、Actor 优化消费 valid 样本、Critic 每槽及现有超参数。[动作映射与原始样本 L61–195、245–277](../../../assignment_bounded_policy_actions.py) · [history L309–371](../../../assignment_bounded_policy_history.py) · [正式更新 L121–155、277 起](../../../assignment_bounded_policy_update.py)

**REFACTOR。** Bridge 的 `_finish_block` 在最终 Authority 事务前复制末拍物理数据，`build_event_terminal_critic_sidecars_v2` 将它同更新后的旧代 P2 合成终态。目前 pre-reset DTO 只有旧 physical evidence/scale。须把真实末拍的运动进度、WAIT、源几何/Start、静态实例及收臂端点状态在旧 Stage 交还前固定。配合最终旧 P2 和同一事务的 pending/Ready，按完成/退役结果确定本拍仍有效的 reservation、phase 和候选数。不能将 finalize 前留存的旧绑定直接当作 finalize 后预留。末态 `C + S_all_xy` 复用无副作用的共同计算和旧映射，不开启新 OPEN、不发 Actor/Proposal，也无需动态候选时间矩阵。普通 successor 来自下一真实 OPEN。跨 Episode 的下一个采样槽可来自新 episode，TIME_LIMIT 估值必须来自相同旧 env/episode/transition/instance 的末态，截断 GAE。真终止 bootstrap=0。新紧凑 Critic 要同时替换 sidecar 的旧 descriptor/type/宽度核对与 `project_bounded_critic_values`，保留收据匹配和单次消费。[Bridge L649–723](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [旧代物理捕获、终态拼接 L115–194、487–640](../../../assignment_event_terminal_critic_sidecar.py) · [容量末态与返回 L82–138](../../../assignment_bounded_policy_returns.py) · [跨代追加 L133–151](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py)

**EXTEND。** `bounded_schema_identity` 目前哈希容量、源字段及归一化文字，未将新尺度数值和决策/终止语义纳入。新建 vNext 版本及新鲜训练配置，统一绑定字段顺序、维度与 validity、phase 变体、映射与 NO_CLAIM、L/G/T、场景中心的选择规则、时间基准和 horizon、Ready/终止/奖励合同。具体场景中心及 Pair/任务映射留在各实例可追溯记录，允许同一固定规则跨实例，避免把 task ID 或单一实例中心硬绑为模型容量。正式 `_optimize` 构建 dtype/Box/Discrete 前与实际 lift、评估和恢复预检共用同一 descriptor。checkpoint 的 semantic_config/digest 同步更新，沿用独立 Actor/Adam、单 VCritic/Adam、ValueNorm、RNG、更新进度、历史 lineage、optimization_state/strict_boundary。U8 及其旧记录原样保留，vNext 从头构建、独立发布，不把 optimizer checkpoint 当物理尾段快照。[容量 hash L265–279](../../../assignment_bounded_policy_representation.py) · [预构建 L64–88](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [语义、验证与发布 L48–94、118–156、220–285](../../../assignment_bounded_policy_checkpoint.py)

实际构建中 `build_capacity_models` 给独立 `HAPPO` 和 `VCritic` 提供各自的 `gym.spaces.Box`，Actor 共用动作形状 `Discrete(N+1)`。`BoundedActorSlotStorage._write_state` 逐槽写本机行与 external mask，`BoundedCriticHistoryBuffer._insert_history` 调用 HARL `OnPolicyCriticBufferEP.insert`，每个完整 D12 为每个环境写一份团队观察和价值数据。更新入口从 Actor 的真实采样坐标取行为记录，从全体完整槽计算团队回报。[模型构建](../../../assignment_bounded_policy_models.py#L44) · [Actor 行与 EP 插入](../../../assignment_bounded_policy_history.py#L103)

## Part E　合并实施与验证顺序

| 工作包及依赖 | 将交付的改动 | 对应的验证与可复用入口 |
|---|---|---|
| **1．完整作业事务与运动尾段。优先实施** | 同一 Runtime/Authority 表达 Ready 和待收臂，直接 Claim 与 I2/Resolver 共用资格。旧 j 在 C 后退役，复用原 departure 完成无主尾段。统一成功、Horizon、ACK/旧态 sidecar 的业务合同，先以原表示或内部只读事实串通执行。产物是可追踪的一次 C、一次真实 Ready 和完整作业终点。 | CPU 复用直接 Claim 及跨机事务、精确收据、无主保持、WAIT/egress 和末槽测试。核对多机同拍一台 C/另一台 Ready、跨 D12 无主收臂时同伴可 Claim、初始无工机器人不欠收臂、C 后异常保留成果、最后 C 与 Ready 同拍或分拍以及恰到 H。物理写权、扫描位到收臂目标、端点稳定与后继发车留给代表性真实链观察。 |
| **2．同拍执行事实、时间和空间特征。依赖 1 的语义** | 将每机 phase/剩余/WAIT 和静态 Station 数据交给同一快照。并行扩展 Carrier/Arm 的纯数值计时、增量 AABB、单机圆盘共享。以上纯计算可在包 1 期间先做 CPU 例。完成 base/legal 的唯一推导，补足旧终态公共源。 | CPU 用原数值编译对照轻量计时的腿数、首尾包、纯转角/零段、初/续运、位姿换新及缓存失效。名义不可得只改变自身 valid。验证 WAIT 同拍解除与重评、配对反馈比已提交参考晚一拍、owner 更换后旧 Pair 正确。原几何测试逐项比 blocked/reasons，查全绑定时 Start、无 peer、无预留、负/零间隙。仅需少量原封存例交叉定位。 |
| **3．新表示、容量和学习接口。依赖 1 与 2** | 定稿本模型的中心/尺度和 phase 宽度，接入实际域、容量投影、Actor 本机切片与紧凑 Critic。完成 rollout/history、旧代 TIME_LIMIT、checkpoint 及评估的版本匹配。产物为新 schema、fresh 配置和同版本 CPU 链路。 | CPU 用 M≠N、非满容量/不同 draw 样例逐段检查 offset、本机静态站、UNOWNED、Start 去自己、各自 valid、有效零。验证 WORLD 位置平移、姿态保留、padding 在输入 LayerNorm 前为零。沿现有 HARL 类验证 10 Actor/1 EP、forced 行无样本、合法 NO_CLAIM、原动作 mask、全 forced 槽 Critic、各终止原因的 bootstrap 和跨 schema/尺度隔离。 |
| **4．代表性 Native 与 M3/N50 正式闭环。CPU 接通后开展** | 利用同一入口连接相机、物理控制、Authority、vNext 和 reviewed 更新。完整同窗样本支持的结果才记为 Native 验证。 | 小规模 M2/N4 可低成本观察真实收臂及写权、Ready 后下一 Claim、同伴占位、最后 C 后继续 D12 至成功。若一份合适的运行覆盖数项事件，可共用证据。M3/N50 以 vNext fresh、容量 M10/N300，跟踪真实 DVM 行的 proposal/logprob、原仲裁、交付奖励及 Critic，从完整 K256 到实际 HAPPO 更新和新 checkpoint。按机器人和决策窗报告真实 DVM 行、被优化的 Actor 样本与 Critic 槽。若某个 K 全 forced，应如实报告只有 Critic 消费，不能记作已完成有效 Actor 更新。若这次正式运行没有走到最后 C，可引用小规模末态，并分别声明两种规模的覆盖。 |

现有 CPU 锚点包括 [直接 Claim 纯事务](../../../../../../../../scripts/environments/test_assignment_phase_b1_initial_claim_transaction_pure.py)、[多机 Adapter](../../../../../../test/test_cr12_dual_execution_adapter.py)、[departure 到保持](../../../../../../test/test_cr12_departure_wait_handoff.py)、[首运 WAIT](../../../../../../test/test_cr12_spatial_first_route_wait.py)、[成功/超时末槽](../../../../../../test/test_cr12_horizon_last_slot.py)、[单次交付奖励](../../../../../../test/test_cr12_normal_completion_reward.py)、[几何快照](../../../../../../test/test_cr12_spatial_allocation.py)、[空间与学习事务](../../../../../../test/test_cr12_spatial_learning_transaction.py) 和 [跨 episode 驱动](../../../../../../test/test_cr12_bounded_continuous_training.py)。对改变的终止和资格扩充针对性断言，其余原行为保留独立旧预期。这样 CPU 负责覆盖边界组合，Native 聚焦实际反馈及完整学习消费。

**研究变量。** 以同一新执行合同、候选合法性、Resolver、任务实例、业务窗/Horizon、运动和奖励配置比较 Nearest 与新学习策略。要量化执行改动，可用相同可复现基线比较旧/新作业周期。要量化表示改动，则在新周期内比较旧字段口径的受控策略与 vNext，按各自配置从头训练。按研究需要启用这一对照，复用同一 Runtime。R16 是旧执行的非学习评价，U8 是旧策略代，两者保留作历史参照。共同记录扫描覆盖、固定窗 Coverage AUC、T_scan（最后扫描 C）与 T_cycle（最后扫描及所有相关工作机尾段均完成），区分实测 Ready 的物理拍与 D12 终止边界。未完成的记录注明删失。每机运输/站内/收臂/WAIT/空闲、距离与历史工作负载只供实验分析。共同评价窗内提前成功可延续最终覆盖，训练 seed、次数和具体消融组合留给正式实验设计。

## Part F　成本落在哪一层

| 计算／数据 | 何时付出成本 | 实施含义 |
|---|---|---|
| 静态路径、名义运输 | 场景配置和 Station 可按实例准备。每次新实际起点只查该 Ready 行的合法边。直达时比较静态障碍和边界，绕行才建可视图。当前单工件、无动态同伴时，绕行图最多由两个端点与四个外扩角点组成。时间计算与路线腿数相关。 | 可记录命中／未命中和合法边数量。以实际起点为键时细微移动会降低跨 OPEN 命中率。按需保留当前场景或实例可复用的结果，过期实例可释放。跨 draw 复用要求几何、端点、时间律身份一致，正式发车仍在原入口编译。 |
| IK 端点、名义站内与阶段剩余 | Pair 的名义到站模型、目标和 seed 固定时可复用端点。本次 q 与运动档决定标量耗时。每台真实机器人每 D12 读取已确认进度、活动段和 WAIT 时钟。名义估计只使用决策时已知量，后续动态绕行、实际稳定或交付时间仅能用于事后检验。零合法边时没有按候选展开的名义查询。 | 将缓存命中与端点求解分别计时。真运动仍从实测起点求解。现有资料不能给出多候选 IK 或整套 vNext 的 wall 时间。全 forced 尾段仍需公共快照和 Critic 数据。 |
| 空间快照 | 两个 M3 离线样本中，保留连续 AABB 相对原快照的配对中位差为 −9.80/+4.35 μs，两处四分位区间均跨零。两台同伴各建一次圆盘合计约 273 μs，已备盘后的本行全部起点及目标计算约 8.6–9.8 μs。 | 新公共 Start 每个快照需 m 台真实机器人的圆心、半径，以及 m(m−1) 个标量关系。Goal 另需“合法边总数 × (m−1)”次端点比较。零合法行仍算 Start。旧计时只有一个 mover，不能按比例当作全队执行、旧代末边界或 M10 耗时。 |
| 静态和动态容量张量 | 静态 M×N×2 Station、P、任务位姿及 ID 映射在同一实例可复用。Actor 每行有本机 N×10，真实任务少时网络及现有历史 buffer 仍按容量分配。EP Critic 只需一份团队公共量和全队静态站表。 | 按实际合法集查询可节省路径和几何复算。固定容量的训练历史仍是稠密存储。每个 OPEN 做一次公共派生，按现有训练存储合同读取。 |

旧 R16 #1032/#1152 的局部比较未测 vNext 的全队 Start、全体时间估计、HARL 或 Native。后续可在同一次代表性运行中分别记录这些项目。[两例局部计时](../../../../../../../../logs/scan_assignment/20261203_spatial_relation_features/attempt_01/feature_timing.json) · [历史成本讨论](LIFECYCLE_MRTA_SPATIAL_RELATION_FEATURE_OFFLINE_ASSESSMENT_REPORT.md#L141)

### F.1　模型及训练态成本（源码代数估计，E1、K256）

`build_capacity_models` 用 `PolicyCapacity` 创建 10 套独立 HAPPO/Adam、一个集中 VCritic/Adam，float32 MLP 两层 256、ReLU、输入 LayerNorm、每个 Actor 301 logits。输入变动每列改变 256 个首层系数及 2 个 LayerNorm 参数。下表是核心权重与观察历史，不是整机/显存/墙钟实测。[模型工厂 L44–66](../../../assignment_bounded_policy_models.py) · [固定模型参数 L71–85](../../../assignment_cr12_learning_profile.py) · [每 Actor 槽和 EP buffer L103–180、223–241](../../../assignment_bounded_policy_history.py)

| 模型口径 | Actor/EP 输入 | 参数总数 | FP32 权重 MiB | 257 个边界，Actor×10 + EP×1 的 obs MiB |
|---|---:|---:|---:|---:|
| 当前 | 19,751 / 19,741 | 57,562,377 | 219.58 | 193.63 + 19.35 = 212.99 |
| vNext 七相位 | 16,951 / 19,941 | 50,389,977 | 192.22 | 166.18 + 19.55 = 185.73 |
| vNext 六相位 | 16,941 / 19,931 | 50,361,597 | 192.11 | 166.09 + 19.54 = 185.63 |

七相位每个 Actor 4,517,787 参数，单 Critic 5,212,107。核心历史观察为 `4(K+1)E(10 D_A+D_V)` 字节，七相位减少 27.25 MiB。Actor 自定义槽单独存 301 维 float 动作 mask，总计再约 2.95 MiB。另有动作、行为概率、有效位、Critic 返回/终止与 RNN 占位等。历史 record 保留 effective/next-decision 引用、同拍证据和可能的 sidecar，属性读取与训练会产生 clone，因此算式只是核心数组。若所有参数均有 Adam 两个 FP32 矩，七相位约另 384.45 MiB。未被优化的 padding Actor 可无初始化矩。Checkpoint 实际落盘还含值归一化、优化器状态、进度和身份等，不能从 192.22 MiB 直接推断文件大小。在 Actor 只按 DVM 取样的同时，现有 Collector 对每个 D12 仍维护全体容量行。避免重复存一个团队 Critic 或每机器人重复生成静态几何。

现有 CPU 入口可沿用真实 HARL 构建、独立参数、固定动作哨兵及同 K 队值测试，补本机 X 行隔离、选择域计数、owner 最后一列、Start 去自身列、终端同一末拍和跨 schema 读取拒绝。按同一数据验证 current 与末态投影，不把新 episode 首帧用作旧 timeout。[容量/置零](../../../../../../test/test_assignment_bounded_policy_representation.py) · [模型/动作哨兵与强制行](../../../../../../test/test_assignment_bounded_policy_actions.py) · [历史 mask、TIME_LIMIT、全队 DVM=0](../../../../../../test/test_assignment_bounded_policy_history.py) · [checkpoint 兼容性](../../../../../../test/test_assignment_bounded_policy_checkpoint.py)

## Part G　审阅决定与开工顺序

| 状态 | 本轮结论 | 后续在何处落实 |
|---|---|---|
| v1.0 已确定 | 有效交付 C 完成扫描并释放 owner，机器人在必要收臂经实测确认后才能再次 Claim。成功采用完整作业终点。保留 Robot 四态、Task 六态、原团队奖励和仲裁。Actor 只展开本机动态候选。三种目标量独立取最小值，不输入同伴 ID。全队有序 Start 去掉自身，紧凑 Critic 读取公共状态和全队静态 Station。 | 工作包 1 统一权威事务及消费者，工作包 2–3 落实字段、容量和旧代末态。物理运动、占位、路径准入使用原 WORLD 数据。 |
| 源码足以选择的做法 | 在已有 Slot/session 保留旧 Pair 的收尾上下文。用当拍 admission 授权该段运动。复用静态 select、两种运动时间律、原 AABB 比较与单机圆盘计算。在同一份已封存事实上先派生合法集合，供数值输入及 I2 共同使用。初版依正常 Native 全队反馈采用设计的因子化空间有效域。固定场景中心建议由 Layout-B 现有 WORLD 工件边界中点显式写入场景合同，并在不同任务抽样间冻结。 | 这些是实现选择。静态路径缓存只保存已查询的实际起终点。普通 successor、旧代 timeout 和模型初始化共用一个版本化投影描述。 |
| 实现后据代表性训练域实值定稿 | 长度先以 4 m、间隙先以同一米制尺度作候选。时间尺度可取有效完整名义作业时长的中位数附近易解释的常量。观察各轴位置、两种名义/剩余分量、连续 WAIT、各有符号间隙的中位数、分位数与长尾，统计时保留有效零，排除 padding 和缺测。所有时间共用固定尺度，允许超出单位区间。 | 在包 2 有真值来源后进行轻量定标，在包 3 固定 L、G、T 及场景原点规则并与模型身份绑定。OTHER 以可发布的 Runtime 边界是否存在六种正常类别之外可辨阶段来定稿，选六或七维后重算 offset。 |
| 需要 GPT 与用户重新裁决的语义冲突 | 本轮源码核查未发现必须推翻 v1.0 的冲突。旧逻辑在最后 C 立即成功、无 binding 只承认静止，以及先做数值 I1 后算合法集，均有可定位的职责和可实施的改法。 | 如后续找到正常可消费 D12 中真实几何仍缺测的具体入口，先以最小有效位表达缺失并重算维度。若确实需要改变分配资格、作业终点或安全阈值，再提交该具体冲突与替代方案。 |

**建议先实施工作包 1。** 最有区分度的一段证据是最后一台工作机完成扫描后，旧任务已无 owner、相机已 OFF、仍能逐拍驱动旧 Pair 收臂，直到原反馈确认 Ready。中间每个完整 D12 均结算时间和团队价值，成功只出现一次。随后并行完善时间与几何，在一个 schema 内接通普通 OPEN 和旧代末拍，按实际覆盖合并代表性 Native 回归。正式研究使用当前任务池的 M3/N50、M10/N300 容量和独立的 vNext fresh 训练配置。现有 TrainingConfig 已支持 fresh 与空 checkpoint_input。为新版配置选择独立结果及 checkpoint lineage，沿用研究任务池、运动档和学习超参数，不从旧代加载权重或优化器。最终以实际完成的 Actor 更新行、Critic 槽、发布的新 checkpoint 及对应任务进度报告真实学习闭环。[配置恢复分支](../../../../../../../../scripts/environments/_cr12_bounded_training_config.py#L72) · [正式运行与场景交接](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py)

本次交付为源码实施规划。生产实现、CPU 行为回归、Native 物理验证与 vNext 学习结果均留待规划审阅后的阶段。U8 继续暂停，历史 checkpoint 未加载。

**依据。** [统一研究设计 v1.0](LIFECYCLE_MRTA_OBSERVATION_VNEXT_RESEARCH_DESIGN.md) · [原 Observation 与空间感知调查](../20261202/LIFECYCLE_MRTA_OBSERVATION_REPRESENTATION_AND_SPATIAL_AWARENESS_SOURCE_ASSESSMENT_REPORT.md) · [主动收臂和接单资格调查](../20261202/LIFECYCLE_MRTA_POST_SCAN_RETRACTION_AND_ASSIGNMENT_READINESS_SOURCE_ASSESSMENT_REPORT.md) · [空间关系离线评估](LIFECYCLE_MRTA_SPATIAL_RELATION_FEATURE_OFFLINE_ASSESSMENT_REPORT.md) · [S4 运动维护手册](../../202611/20261130/LIFECYCLE_MRTA_CR12_MOTION_EXECUTION_AND_S4_FINAL_CLOSURE_MAINTENANCE_GUIDE.md) · [R16 正式非学习评价](../20261202/LIFECYCLE_MRTA_S5_C_R16_OPERATIONAL_PARKING_NATIVE_AND_SUSTAINED_PROGRESS_VALIDATION_REPORT.md) · [R17 机会分析](../20261202/LIFECYCLE_MRTA_S5_C_R17_SPATIAL_BLOCKING_AND_TASK_ALLOCATION_OPPORTUNITY_ASSESSMENT_REPORT.md)
