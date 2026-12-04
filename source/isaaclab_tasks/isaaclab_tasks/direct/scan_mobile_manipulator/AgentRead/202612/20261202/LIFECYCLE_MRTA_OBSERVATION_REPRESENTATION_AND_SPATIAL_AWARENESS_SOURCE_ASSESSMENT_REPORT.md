# Lifecycle-aware Dynamic MRTA · Observation 表示与空间协调感知的只读源码评估

2026-12-02 · 第一篇论文研究讨论稿 · 同构 CR12、Actual M3/N50、Capacity M10/N300、独立 HAPPO Actor 与集中 Critic。

## Part A　研究结论

**当前 Observation 保留了“谁在何处、谁持有什么任务、哪些 Pair 有主方案”，丢失发生在从执行系统向网络投影的环节。** 同一 OPEN 已有候选基座 Station、同伴实测几何和已接受的目标 Station。空间检查把两类关系压为是否冲突。外部 mask 能排除已阻挡的任务，对剩余合法任务，MLP 无法直接比较它们各自还留有多少空间。Critic 有全队生命周期和几何距离，也缺少路线等待、持续时间及阻挡来源。详见 Part B、C。 **VERIFIED_IN_CURRENT_SOURCE**

- **信息缺口有一个可量化的实例。** 在 R16 #1032，r2 当时可选 28 项任务和 NO_CLAIM。基座到 global21、global25 的 Station 分别约 0.317、0.316 m，按 Scanner 距离是第 1、第 5 名。两站对 r0 当时占位的最小带余量 AABB 轴向间隔分别约 +0.488、+1.121 m。对 r0 已预留站位则约 +0.482、+1.115 m。两者均过原 Station 准入。这个例子支持在合法任务内部提供连续关系。它未给出改选后队伍的实际收益。详见 Part E。 **SUPPORTED_BY_EXISTING_NATIVE_DATA**（用历史实测输入作当拍离线重建）
- **当前宽度主要由关系块决定。** 单条 Actor/Critic 行从 actual 1,523/1,520 维变为 19,751/19,741 维。唯一占有合同下，两种所有权 one-hot 的有效部分互为转置，保留每任务 owner 及有效槽即可取回每机持有任务。另一份反向表占 3,010 维。同构配置中四个能力值在实际机间与任务实例间恒定，合计仅占 40 个容量输入。是否保留直接查询、如何映射缺席槽和输入 LayerNorm，需要与无损可推导性分别讨论。详见 B.4。 **VERIFIED_IN_CURRENT_SOURCE**
- **优先讨论两种余量，再讨论执行语义。** 先用同一个 mask、Resolver、执行保护和原始 Nearest 对照，分辨实际占位与预留站位各自带来多少信息。若要让策略把“附近的车正在离开”和“附近的车已绑定、一直等路线”区别对待，再考虑少量 peer 阶段、已持续的业务时间、可选任务数，以及是否需要把最小余量关联到具体 peer。保持多个可解释量由策略取舍。A 适合回答第一个问题，B 是较值得讨论的整合方向，C 说明保留逐同伴信息的成本。详见 Part F、H。 **RESEARCH_DESIGN_PROPOSAL**
- **样本分母影响研究判断。** R16 是行政评价窗，1800 个完整 D12、180.0 业务秒、22 次 Claim、19/50 实际扫描交付、Coverage AUC 0.19138889。25/5400 个实际机器人行有选择，25 行中 24 行有多个合法任务。它没有产生新的 HAPPO 样本。此前 U8 来自 2048 个已消费 D12，累计 24 个有效 Actor 行。当前证据支持学习链路已工作，既不能据此判定 U8 策略成熟，也不能断定扩大输入会提高收益。详见 Part E、G。 **SUPPORTED_BY_EXISTING_NATIVE_DATA / UNVERIFIED_HYPOTHESIS**

### 调查基线与证据读法

入场读取 AgentRead 的 AGENTS、TASK_PROGRESS 和 REPORT_INDEX。当前分支 `main`，HEAD `9231644686222f493e4e06a2cf90cdf18471ac33`，其直接父提交 `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`。开工时 `git --no-optional-locks status --porcelain=v1 -b` 仅有 `## main...origin/main`，索引、已跟踪工作树及非忽略未跟踪项均为空。最新单提交合计 76 文件、+26,012/−89，范围含 S5 池与 Pair、空间分配与路线准入、续运等待与离站、停车交接、相关测试和 R16/R17 文档。该状态描述本机检出的代码与引用，忽略目录中的实验和手稿另行标识。

六份定位材料分别是本地忽略的 [当前方法规范 §4–7](../../../../../../../../RAL/report/LIFECYCLE_MRTA_CURRENT_METHOD_SPECIFICATION.md)、[论文方法审查](../../202610/20261015/LIFECYCLE_MRTA_PAPER_METHOD_READONLY_AUDIT_REPORT.md)、[S3 有界容量修订](../../202611/20261116/LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md)、[R3 空间分配](../20261201/LIFECYCLE_MRTA_S5_C_R3_SPATIAL_CONFLICT_AWARE_TASK_ALLOCATION_AND_EXECUTION_COORDINATION_REPORT.md)、[R16 原生评价](LIFECYCLE_MRTA_S5_C_R16_OPERATIONAL_PARKING_NATIVE_AND_SUSTAINED_PROGRESS_VALIDATION_REPORT.md)和 [R17 分配机会](LIFECYCLE_MRTA_S5_C_R17_SPATIAL_BLOCKING_AND_TASK_ALLOCATION_OPPORTUNITY_ASSESSMENT_REPORT.md)。S3 是设计史，方法规范的快照早于本次里程碑。以下行号以当前源码为准。

| 证据标识 | 在本文中的含义 |
|---|---|
| VERIFIED_IN_CURRENT_SOURCE | 当前检出的调用、公式、数据结构和消费者，经静态阅读确认。 |
| SUPPORTED_BY_EXISTING_NATIVE_DATA | 已封存的历史 Native 事实，或有明确输入、假设和时间边界的离线派生。派生表另标直接实测与计算值。 |
| RESEARCH_DESIGN_PROPOSAL | 为比较而定义的候选字段、宽度或实验，尚待讨论。 |
| UNVERIFIED_HYPOTHESIS | 对训练、反事实执行或跨实例表现的预期，已有数据不能识别。 |

下文 `T/` 表示 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`E/` 表示 `scripts/environments/`，`A/` 表示 `T/AgentRead/`。

## Part B　当前 Observation 合同

**VERIFIED_IN_CURRENT_SOURCE**。下文用 `T/` 指 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，用 `E/` 指 `scripts/environments/`。表中数值均为输入 LayerNorm **之前**的 float32。Actual 域只描述该 episode 的真实实体。Capacity 域描述模型接收的槽。每个实际 Actor 都能看到全队、全体任务及全体 robot–task 边，Actor 彼此独立，其输入中额外带有自己的机器人槽身份。

### B.1　从同一 OPEN 到实际网络

1. 正式脚本 `E/run_cr12_native_bounded_training.py::_optimize` L45–83、132、179 读取配置容量和实际身份、由 schema 创建模型并运行 K 槽驱动。已有 U2–U8 配置的实际机器人为 3、任务为 50、容量 10/300、horizon 为 60,000 个 120 Hz interval。`E/_cr12_bounded_training_config.py::contract` L75–92 将选中 pool 的 episode 实例交给 `SurfaceTrainingContract`。`E/_cr12_multi_robot_runtime.py` L1625–1657 接入含实际场景的 fixture、空间检查、路线仲裁和 `BoundedTrainingEpisode`。旧脚本中的 probe、W1 和 `MultiRobotLifecycleBridge.observation()` L229–232（每机 Scanner 七个值）各有其他消费者。正式学习行取下面的 bundle。[正式入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [已用的续训配置](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v2/s5_c_resume_u2_u8.json)
2. `E/_cr12_multi_robot_bridge.py::_common_clock / initial_learning_bundle / begin_block` L204–226、320–355 要求同一已完成 Physics 边界上的有序本机样本。初始 OPEN 在业务动作前。普通下一 OPEN 复用上一完整 D12 的结束边界。`_finish_block` L605–611、683–691 在起点后恰好 12 个 interval 才结算。每个 OPEN 的 `capture_learning_bundle` L272–293 合并物理快照、当前 Authority P2 publication 和 OPEN fence，再封存 actual I1 数值与独立 I2 决策。旧 provenance 文本里的 “two-robot” 不控制 M，实际配置、张量和有序 getter 决定 M。[Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [物理输入](../../../../../../../../scripts/environments/_cr12_multi_robot_fixture.py)
3. `T/assignment_event_policy_evidence.py::capture_current_event_policy_evidence_snapshot_v2` L855–901、919–939、965–1011 对齐 P2、OPEN、实际身份和代际。它展平 `common`，向每个实际 Actor 广播并前置单位向量，得到 `actor_obs[E,M,D_a]`。同一 `common` 形成 `semantic_share_obs[E,D_c]`。兼容接口另有 `runner_share_obs[E,M,D_c]` 广播副本。`E/_cr12_bounded_continuous_training.py::BoundedTrainingEpisode.lift` L42–52 将真实机器人和 episode 内局部任务映射到有序前缀，调用 `T/assignment_bounded_policy_representation.py::project_bounded_policy_observation` L281–345。普通连续步通过 driver L133–149 再次取该时刻的 bundle。[I1](../../../assignment_event_policy_evidence.py) · [容量投影](../../../assignment_bounded_policy_representation.py) · [正式学习驱动](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py)
4. `T/assignment_bounded_policy_models.py::build_capacity_models` L44–65 创建 10 个独立 HAPPO、一个 VCritic。Actor 采样链为 `BoundedTrainingEpisode.select` L57–71 → `T/assignment_bounded_policy_actions.py::sample_bounded_policy_actions` L110–145 → HARL `StochasticPolicy.forward`。该链传给第 i 个 MLP 的是自己的 `obs[rows,i]`，输入 LayerNorm 后经 256、256 两层 ReLU。301 项离散输出对应 300 个任务槽与 NO_CLAIM。Critic 的实际取值入口为 `T/assignment_bounded_policy_returns.py::append / _values` L72–90，每个完整 D12 取该步起始 OPEN 的一条 `semantic_share_obs`，经自己的 MLP 产生标量。历史端保留的是这一条团队向量及每个 Actor 的原观测、合法 mask。`T/assignment_bounded_policy_history.py` L126–143、223–241、350–355。两网都关掉 recurrent policy，单帧不能直接回看前一 OPEN。[模型与空间](../../../assignment_bounded_policy_models.py) · [模型参数](../../../assignment_cr12_learning_profile.py) L71–82 · [Actor 采样](../../../assignment_bounded_policy_actions.py) · [Critic 取值](../../../assignment_bounded_policy_returns.py)
5. 普通 rollout 末端使用下一状态。TIME_LIMIT bootstrap 用旧 episode、旧实际实体映射、同一末边界 pre-reset 物理数据与最终 P2 组成的 Critic 投影。成功等真终止的 bootstrap 为 0。新 episode 从新 OPEN 开始。任何新 Critic 字段都需要回答“旧 episode 末边界怎样取相同语义的值”，尤其是会随 binding 退役丢失的字段。依据为 Bridge L649–665，`T/assignment_event_terminal_critic_sidecar.py::build_event_terminal_critic_sidecars_v2` L487–515、570–589，`T/assignment_bounded_policy_returns.py::freeze_returns` L92–130。[终端证据投影](../../../assignment_event_terminal_critic_sidecar.py) · [有界 Critic 返回](../../../assignment_bounded_policy_returns.py)

### B.2　字段、来源、形状及数值

表中形状省略 batch E=1 和 Actor 行轴，括号内给出每行展平宽度。除首行仅供 Actor 外，其余数值行同时进入 Actor 和 Critic。所有实际实体都需要有定义的有效载荷，连续量要求有限。每个块独立按有序实体、末轴最快展平并做前缀投影，保留 actual 归一化。下表中的“P2”均为当前 OPEN 之前已生效的权威快照，标签只在相应 claim、结算或 reset 事务改变。

| 数值块及列（按输入顺序） | Actual 3/50 | Capacity 10/300 | 数值、物理来源及更新边界 |
|---|---:|---:|---|
| `actor_robot_identity_one_hot` | 3 (3) | 10 (10) | Actor 自身局部机器人索引 one-hot，按 episode 有序槽位。不存在的 Actor 行身份全零。 |
| `global_robot_physical_state` · `base_x, base_y, base_z`、`base_yaw_sin,base_yaw_cos`、`scanner_x, scanner_y, scanner_z`、`scanner_qw, scanner_qx, scanner_qy, scanner_qz`、`arm_reach,scanner_min_range,scanner_max_range,scanner_fov_cos` | 3×16 (48) | 10×16 (160) | 当前 OPEN 同钟 Native getter 的 WORLD AGV link 位置与平面 yaw、实测 link_6 位姿经固定 Scanner 安装变换取得的 Scanner 位姿。两组三维坐标及三项长度用 m/4 m，yaw 用弧度的 sin/cos，四元数规范化为 wxyz，视场用 cos(水平全角/2)。末四列为同构模型及相机配置，对本域各机恒定。 |
| `global_robot_lifecycle_state` · `EXECUTING, NEEDS_ASSIGNMENT, WAITING_FOR_TASK, UNAVAILABLE, robot_available` | 3×5 (15) | 10×5 (50) | P2 `robot_state` 的四态 one-hot，以及该机状态不为 UNAVAILABLE 的 0/1。执行中的机器人也可有 available=1。 |
| `task_pose` · `task_x,task_y,task_z,task_qw,task_qx,task_qy,task_qz` | 50×7 (350) | 300×7 (2100) | 当前实例的注册 WORLD Scanner 目标，xyz 用 m/4 m，四元数同上。按局部任务排序，实例内固定，每次 OPEN 取同一任务表。 |
| `task_lifecycle_state` · `AVAILABLE, CLAIMED, NAVIGATING, ALIGNING, COMPLETED, TEAM_INFEASIBLE` | 50×6 (300) | 300×6 (1800) | 当前 P2 `task_state` 的六态 one-hot。物理 session 换相与事务写回是两个时钟。 |
| `task_ownership` | 50×4 (200) | 300×11 (3300) | P2 `ownership[j]`，实际 robot 或 UNOWNED 的 one-hot。Local -1 在 actual 列 3 编码为 1，搬到 capacity 列 10。仅真实任务可以取 UNOWNED。 |
| `current_robot_owned_task` | 3×51 (153) | 10×301 (3010) | 从同一 P2 ownership 对 robot 反查唯一活跃任务，或 NONE。实际无任务列 50 搬到 capacity 列 300，仅真实机器人可以取 NONE。 |
| `failed_pair_state` | 3×50 (150) | 10×300 (3000) | P2 `cumulative_failed_pairs[i,j]` 的 0/1，累计已确认的 Pair 失败。普通 release 和暂时空间等待不会自行置 1。失败累积、episode 重建清零。 |
| `explicit_physical_feasibility` | 3×50 (150) | 10×300 (3000) | 0/1，`scenario.legal_pair(i,j)`，当前实例预制主方案表是否有该边。每个 OPEN 从场景读，值在同一实例固定。它只表明静态 Pair 许可，后续占位动态另行检查。 |
| `geometric_pair_ranking_cost` | 3×50 (150) | 10×300 (3000) | 所有实际边的当前 Scanner WORLD xyz 到目标 Scanner WORLD xyz 的三维欧氏距离（m）/4 m，包括静态不可行的实际边，均须有限、非负。连续距离真实为零合法。 |
| `robot_workload` · `completed_task_fraction` | 3×1 (3) | 10×1 (10) | P2 归属该机的累计完成数量 / **N_actual=50**，完成结算时增加，重建清零。 |
| `episode_physical_progress_fraction` | 1 (1) | 1 (1) | 当前普通 OPEN 用已完成 D12 数 / episode horizon 的 D12 数并 clamp 至 [0,1]。Bridge L285 原始计数为 `0 if logical_rebuild_count else len(blocks)`，末端 pre-reset 取 `len(blocks)+1`（L649–652）。新的学习物理 episode 构造新的 bridge。此训练合同 60,000 interval /12=5,000 D12，对应 500 业务秒。R16 的 180 秒是行政评价截止，不能用作这里的分母。 |
| `robot_valid` | canonical 无此块 | 10 (10) | 按实际 robot 数生成前 3 个 1、后 7 个 0，标识实体存在。在同一实例内固定，与 availability、DVM 各有独立含义。 |
| `task_valid` | canonical 无此块 | 300 (300) | 按实际 task 数生成前 50 个 1、后 250 个 0。已完成任务仍有 task_valid=1。 |

字段顺序与轴由 `T/assignment_event_profile_schema_contract_v2.py` L491–574、597–598、647–656 定义。数据取得与投影见 `E/_cr12_multi_robot_fixture.py::world_goal / assignment_problem` L48–51、124–154，`E/_cr12_layout_b_scenario.py::legal_pair / world_goal` L129–141，`T/assignment_event_policy_evidence.py::_canonicalize_quaternion / _project_common_blocks` L181–207、581–656。四元数先单位化，再把首个非零分量的符号规范为正。坐标的实现是 WORLD 数值除以 spacing，此处没有另减原点。业务时基由 Bridge L105–138、272–290 以及 schema L436–465 给出。P2 的失败和计数更新、重建见 `T/assignment_lifecycle_transaction_runtime.py` L1662–1679、1696、3787–3790。[字段定义](../../../assignment_event_profile_schema_contract_v2.py) · [实际数值](../../../assignment_event_policy_evidence.py) · [实例 Pair 资格](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py)

**宽度复算。** 实际行相加得 `Dₐ=5MN+24M+14N+1=1523`、`D꜀=Dₐ−M=1520`。容量先以 (10,300) 重算 canonical 块得到 19441/19431，再各追加 310 个存在标志，得到 **Actor [1,10,19751]、Critic [1,19741]**。前者是 10 行存储宽度。对单个有资格的真实 Actor，网络取得一行 19751。一般 padding 块保零，实际 one-hot 的两个 none 列单独迁移。零填充四元数、零成本或全零 lifecycle 的解释依赖 valid 标志。不存在的 Actor 行仅身份全零，其广播的团队公共块仍含真实数据，采样时依 robot_valid 和 DVM 跳过。[PolicyCapacity 与填充核](../../../assignment_bounded_policy_representation.py) L49–71、150–166、220–242、305–336

### B.3　动作分布、路由与记录的边界

`T/assignment_event_policy_decision.py::seal_current_event_policy_decision_bundle_v2` L563–594、639–665 先用 NEEDS_ASSIGNMENT、AVAILABLE、未占有、未失败、静态可行构造 `base_eligibility`，再排除当前 `spatial_blocked`。至少有一项合法任务时 DVM=1，合法任务与 NO_CLAIM 都进分布。执行中强制继续持有的唯一任务。WAITING_FOR_TASK、UNAVAILABLE 或没有可选任务时强制 NOOP。强制继续和强制 NOOP 的 DVM 均为 0。容量端 mask 形状 [1,10,301]，实际端 [1,3,51]，NO_CLAIM 从 actual 50 搬到 capacity 300。缺席机器人 mask 全 false。每个真实 OPEN 行都有可路由动作。DVM 是 [1,10,1]，实际端 [1,3,1]。forced_action_id 存 actual 编码，强制继续用实际任务槽，强制 NOOP 用 50（其容量 mask 位为 300），缺席或非强制位为 −1。采样函数只进入 robot_valid∧DVM，余行保留无样本标志和未定义 logprob。主动 NO_CLAIM 与被强制 NOOP 的数值动作虽可相同，训练资格不同。[actual 决策](../../../assignment_event_policy_decision.py) · [容量路由与解码](../../../assignment_bounded_policy_actions.py) L64–88、110–146、173–197

本机 HARL 安装根为 `C:/isaacenvs/isaac45_harl/Lib/site-packages/harl/`。其 `models/policy_models/stochastic_policy.py::forward` L71–85 先调用 `self.base(obs)`。`models/base/distributions.py::Categorical.forward` L49–55 才将非法输出 logit 设为 −1e10 后建立分布。Critic 的 `models/value_function_models/v_net.py::forward` L48–67 只读取 cent_obs。两者的 `models/base/mlp.py::MLPBase` L47–69 都按各自宽度做 LayerNorm。由此，合法集会改变动作支持、归一化概率和采样结果。对于两个同样合法的任务，在固定数值 observation 和参数时，改变第三项合法性不改变前两项的 log-odds。当前两网的特征层均没有合法集计数、动态阻挡原因或 DVM 输入。publication/OPEN 身份、episode/transition 代际、taskset ID、局部槽到外部任务的映射、route/spatial callable、后续 Resolver 仲裁与 effective assignment 均各有对应消费者。它们未随上述数值块展平。RNN 接口中的 masks 与合法动作 mask 也分别传递。[schema 的 metadata 与 routing 定义](../../../assignment_event_profile_schema_contract_v2.py) L659–672 · [动作原值与 Resolver 收据](../../../assignment_bounded_policy_actions.py) L173–197、245–277

### B.4　哪些冗余值得验证

下列数值等式和现有数据流属 **VERIFIED_IN_CURRENT_SOURCE**。压缩选择与消融建议属 **RESEARCH_DESIGN_PROPOSAL**，有关样本效率的可能收益属 **UNVERIFIED_HYPOTHESIS**。

- **所有权关系。** 设有效槽上二值矩阵 `U[i,j]=1(owner[j]=i)`。源投影直接从 ownership 建 U，并拒绝单机同时拥有多项任务。task→owner 的真实部分是 U 的转置，未占有位是 1 减该任务列和。robot→task 的真实部分是 U，无任务位是 1 减该机行和。给定 robot_valid/task_valid，两张完整 one-hot 可相互恢复。保留一张有哨兵的任务所有权表即可表达二者，同时删去反向块可省 3010 个容量输入。也可保留一个 3000 维二值矩阵，在有效槽区间用行/列和读出空闲状态。双表的真实好处是平坦 MLP 直接读到按机器人和按任务的“无”标志。转置本身对全连接层只是索引置换，关系合并后辨认邻接、查询同伴所持任务的属性仍需要模型容量与样本。把 owner 或 task 压成单一数值 ID 会引入无物理意义的顺序距离，换实例时相同局部槽常代表不同任务。这里的无损性指规范数值、已知有效槽和唯一占有合同，未承诺优化轨迹等价。[所有权逆映射](../../../assignment_event_policy_evidence.py) L621–641 · [容量哨兵](../../../assignment_bounded_policy_representation.py) L228–242
- **同构物理参数。** 当前正式域从首台模型的各 origin 平移范数和加 Scanner 安装偏移范数得到一个 reach 标量，全部真实机共用。这个构造提供几何长度代理。渲染近裁剪 0.01 m、远裁剪 10 m 和水平 FOV 61.927513° 也由同一个 Camera 配置广播。因此源码名 `scanner_min_range/max_range` 在此入口表达**渲染裁剪**，网络值 0.0025/2.5，点云有效测量深度另按 0.1–0.5 m 过滤。四列在当前冻结同构配置、相同安装与全部该域抽样任务之间恒定，对同一 OPEN 的真实 Pair 排序没有区分度。保留可维护源合同和未来配置识别，移出数值输入可省 40 维。输入 LayerNorm 的统计和既有权重仍会改变。各机实际 base xy 与 yaw 有助于区分所处位置、朝向和相对邻居。WORLD 位姿和 Scanner 姿态保留检查空间布置的锚点。若只针对平面运输，可比较基座相对站点关系与保留 WORLD pose 的方案。单个距离会丢失方向、是否处在工件同侧及 peer 归属。base z、Scanner 姿态、task 姿态是否可省，尚不能从同车型推出。[Native reach 与 Camera 配置](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) L1388–1399、1625–1633 · [广播字段](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) L215–226 · [裁剪与测量](../../../../../../../../scripts/environments/_cr12_scanner_measurement.py) L21–32 · [正式参数](../../../../../../../../scripts/environments/configs/trackscan_sharp49_ideal_v1.json)
- **生命周期与实际等待。** 在真实行 `robot_available=1−one_hot(UNAVAILABLE)`，若连 padding 一起计算，应为 `robot_valid−one_hot(UNAVAILABLE)`。独立删这一列可省 10 维。权威根据活跃 owner 填 EXECUTING。无 owner 时仍须区别等待任务、需要分配、资源不可用。NEEDS_ASSIGNMENT 的推导基于 available/unowned/未失败，实际静态许可与空间 mask 后仍可能没有可选项。运行期 `WAIT_FIRST_ROUTE/WAIT_CONTINUATION_ROUTE` 可以保持既有任务占有，P2 的 EXECUTING 或 CLAIMED 无法直接区分本拍远离阻挡与已驻留数秒。Scanner 此刻位置和姿态也不能给出驻留时长。保留 P2 枚举可让网络读取权威业务边界。[Claim 状态](../../../assignment_initial_claim_runtime.py) L743–765 · [结算状态](../../../assignment_lifecycle_transaction_runtime.py) L1709–1737 · [运行期路线等待](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) L1130–1163、1196–1220
- **代价与负载。** `geometric_pair_ranking_cost` 可由 Scanner 和 viewpoint 坐标重算。显式给出平方和开根的已定义关系可节约学习样本。它忽略起点和目标基座站差、peer 几何与执行时序。反之，只留距离会损失方向/姿态及跨任务空间分布。`robot_workload` 保存各机累计交付归属，已完成任务的 owner 已清为 −1，仅凭当前 ownership 和任务状态不能恢复是谁交付。它可区分累计产出，却无法衡量当前占用多久或先前花了多少有效工时。`episode_physical_progress_fraction` 只给团队业务时钟的位置。删除或整合的研究判断应结合这些差异、LayerNorm 和有效学习样本数。[几何计算](../../../../../../../../scripts/environments/_cr12_multi_robot_fixture.py) L141–151 · [归一化和计时](../../../assignment_event_policy_evidence.py) L642–656 · [交付归属与清除 owner](../../../assignment_lifecycle_transaction_runtime.py) L1662–1696

## Part C　执行系统已经掌握的空间信息

### C1　用实际执行边标识 Station

**VERIFIED_IN_CURRENT_SOURCE**　正式 S5 学习以每个 episode 的已准备场景构造空间分配器。R16 使用 v2 pool 的 draw 1。训练入口按 `TrainingConfig.contract` 选 pool、核对 Carrier 配置，以 `materialize` 建立 local→global 映射并把每条主方案的 `robot_id, station_xyzyaw, endpoint_seed, departure` 绑定到本 episode。Station 是 WORLD 中 AGV link 原点的目标 `(x,y,z,yaw)`，单位 m、rad。六维 endpoint seed 是该边已选 IK 分支。Viewpoint 是按 task 取的 Scanner 目标，station 按 **(robot, task)** 取。同一视点可有多个机器人的不同 Station，无静态许可边时没有这个查询值。可用 ownership 找到任务 ID。恢复预留几何还需要相应机器人的执行边和场景资产。来源为 `scripts/environments/configs/cr12_s5_surface_pool_v2/{pool.json,viewpoints.csv,manifest.json,s5_c_resume_u2_u8.json}`，代码见 `_cr12_bounded_training_config.py::TrainingConfig.contract` 75–88、`_cr12_surface_instances.py::materialize` 40–92、`_cr12_layout_b_scenario.py` 276–301、`_cr12_shared_task_scenario.py::station` 204–208、`_cr12_surface_contract.py::SurfaceTrainingContract.build_spatial_allocation` 160–164、`_cr12_multi_robot_runtime.py` 1629–1646。这里及下文 `_cr12_*.py` 在 `scripts/environments/`，`assignment_*.py` 在任务源码目录。

**VERIFIED_IN_CURRENT_SOURCE**　预留没有独立的空间租约、ETA 或时间窗。Claim 生效后执行 adapter 建立 binding。每次 `capture_learning_bundle` 读各机 `binding_for(r)`，以 `binding.task_id` 查询该实例缓存的目标 AGV 形状，直到对应请求获 receipt、完成 retire 清空 binding。新绑定在下一快照自然指向新站。同 OPEN 的其他提议尚未建立 binding，由 Resolver 在提交前和已经接纳的提议比较。退役释放旧 Station 后，实测仍在旧站的车继续参与 actual 检查。源码见 `_cr12_multi_robot_bridge.py::_builder/capture_learning_bundle` 257–293、703，`assignment_cr12_execution_adapter.py::binding_for` 279、393、`retire_request` 605–612 和 `assignment_event_proposal_adapter.py::resolve` 638–673。

**已有实例可以检验这一区别。** 逐项对照 v2 pool 中的 `station_xyzyaw` 与 R16 draw 1 的 `local_to_global`，50 项中有 33 项在两台或三台机器人上有主方案。其中 21 项存在至少两组不同的目标 Station，12 项各许可机器人使用相同的 (x,y,z,yaw)。例如 global11 的 r1 与 r2 站分别约为 (1.089,1.547,0.053,−2.008) 与 (0.574,1.547,0.053,−1.223)，同一个 viewpoint 的目标并未改变。这里比较的是源数据四个数值的精确相等。读出 peer 所持 task 后仍需以 peer 的身份查实际边。**VERIFIED_IN_CURRENT_SOURCE / SUPPORTED_BY_EXISTING_NATIVE_DATA**。[v2 Pair 池](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v2/pool.json) · [R16 实例映射](../../../../../../../../logs/scan_assignment/s5_c_r16_operational_parking_progress_m3n50/attempt_01/preflight.json)

### C2　十类信息在 OPEN 的可见性

A 表示直接进入 Actor 与 Critic 的向量，B 表示可用该向量计算，C 表示通过外部合法性或分布间接起作用，D 表示工程层可取但网络缺少直接输入，E 表示还需定义或计算。同一对象按粒度可有多项分类。

| 信息 | 分类 | 已有内容与可辨识边界 |
|---|---|---|
| 1　实际基座位置、方向 | A、B | 同一 Native boundary 的 `body_poses['agv']` 给出 WORLD xyz、yaw。网络有缩放的 xyz 与 sin/cos yaw，可算各车中心相对位移、平面距离。roll/pitch 及实测速度不在这组量内。 |
| 2　候选 Pair 主 Station | D | 静态许可位在 A，主 Station、IK 分支在实例。由 viewpoint pose 和机器人 ID 不能独立恢复该离线方案。 |
| 3　已绑定同伴的预留 | A/B、D | ownership/current task 给出谁持有哪项任务，可推出哪些其他机器人有任务。精确目标 pose、对应 AGV 几何需查外部 Pair 表。 |
| 4　同伴实际占位 | A（部分）、D | 网络有基座和 Scanner 端点。几何层用实测各刚体变换处理 authored collider 局部盒，另含实测 Carrier 的偏置 cube。可区分伸臂、收臂带来的占位差异。 |
| 5　当前臂构型的空间范围 | D、E | Runtime 有 q、dq、link poses，快照得到当前构型的多盒包络。仅有基座和 Scanner pose 一般不足以消除 IK 多解。未来扫掠体、解除等待时刻需要额外条件。 |
| 6　Peer disk | B（圆心）、D（半径）、E（全候选表） | 当前 AGV xy 是盘心。半径依赖所有实测 link 下的 collider 角点和 Scanner 位置。路线消费者按需构造。 |
| 7　候选 Station × 当前同伴 | C、D、E | 未绑定行的静态许可边已有按同伴的 actual 命中，逻辑合并影响外部 mask。正余量、最小余量对应的同伴与形状未发布，连续数值可从同一运算保留。 |
| 8　候选 Station × 预留站 | C、D、E | 同次快照以已绑定同伴目标站的刚性 AGV 形状比较，命中来源为 `accepted_station`。未绑定同伴无此关系。它没有预留未来的机械臂、Carrier 或整条轨迹。 |
| 9　起点、终点侧阻挡与阻挡者 | D、E | 现有路线可记录 `start_blocked/goal_blocked`、盘、端点和阻挡类别。在符合等待合同的发车拒绝上可得到 peer ID。选取器先查起点，故一次返回不足以判定目标余量。两端 × 各 peer 的数值要单独计算。 |
| 10　同伴阶段、等待与进展 | A（生命周期）、D、E | Runtime 有 `phase`、路线发包和等待起点，持有任务时的 ARM、ROUTE 和 WAIT 在分配生命周期中都可为 EXECUTING。已等待多久可按同一物理时钟求差。未来驻留或释放时间未知。 |

1–5 见 `_cr12_multi_robot_fixture.py::assignment_problem` 124–151、`assignment_event_policy_evidence.py` 595–646、`_cr12_multi_robot_scene.py::_carrier_side_boxes` 147–153。6–8 见 `_cr12_point_to_point.py::base_radius/peer_disks` 45–73、`_cr12_spatial_allocation.py::snapshot` 93–122、`assignment_event_policy_decision.py::seal_current_event_policy_decision_bundle_v2` 585–586。9–10 见 `_cr12_point_to_point.py::select` 76–101、`_cr12_multi_robot_runtime.py::_blocked_route_candidate/_wait_continuation_route/_dispatch` 1141–1165、1196–1218、1264–1284。OPEN 的 `_spatial_record` 295–318（bridge）记录 base/selectable 数、受阻任务的同伴和来源。Actor 通过外部合法分布失去被屏蔽动作，MLP 既没有这个计数也没有受阻原因。Resolver 的同槽拒绝则在采样之后。

### C3　可以复用哪一种余量

**VERIFIED_IN_CURRENT_SOURCE**　实例建立时，静态许可边缓存该车目标 Station 下三个刚性 AGV 形状的 WORLD AABB。当至少一车未绑定时，快照先取各 peer 的当前形状（本场景 10 个 collider 加 Carrier），再按未绑定机器人、它的**全部静态许可边**、其余实际同伴做比较，包含部分可能已完成或有 owner 的静态边。对已绑定 peer 另算目标站的三个 AGV 盒。全队绑定时跳过形状比较。返回矩阵的默认 false 也用于无 Pair、未查询等位置。其它资格由 decision 层处理，false 本身不能指认实际有净空。见 `_cr12_spatial_allocation.py::CR12SpatialAllocation.__init__/snapshot` 29–58、93–122 与 `_cr12_mounted_transfer_scene.py::_bounds` 307–311、`OFFSET` 38。

两个 WORLD 盒各向外扩 0.002 m 后，对每对形状计算

`g(a,b) = max_d max(lo_a[d] − hi_b[d], lo_b[d] − hi_a[d])`，其中 d 为 x、y、z。

`_overlaps` 22–25 立即比较 `g < 0`，接触到零允许，再由 `snapshot` 115–122 对形状对取 any，仅返回 `blocked` 和稀疏 `(peer, kind)`。连续标量在数组运算中短暂存在。当前未缓存正负余量、argmin、形状 ID 或未命中的 peer 列表，已命中的可有多个。对两组合形状取 `min g` 即与既有 any 同号的轴向余量。最小值为正表示每一对盒子都至少有一轴分开，负值是膨胀盒重叠。该量的单位为 m，对沿对角线分离的形状不同于欧氏最近表面距离。

**RESEARCH_DESIGN_PROPOSAL**　若研究在线关系，可在同一次比较里先保留 g，再归约为数值与既有布尔结果，避免再次生成形状或做第二轮碰撞对遍历。分别保留 actual 和 accepted_station 的语义。前者含测得的姿态和臂构型，后者仅陈述已承诺的必要刚性站位。候选间的实际分辨力见 Part E 的两个 OPEN。两者量纲相同，但几何对象及时间含义不同。按固定的米制尺度归一并描述饱和区间。无静态边、padding、全部绑定导致未评估、有边却没有可比较的同伴预留，需要由既有 validity/feasibility 与“已查询、有对端”的有效位或等价的因子化逻辑区分。可用有限值填充无效槽，并随值提供有效性。零间隙是有意义的几何边界，把缺测填零后单独送入网络会制造歧义。

| 空间关系 | 当前计算边界 | 作为研究输入的解释 |
|---|---|---|
| 平面圆盘 | `_cr12_point_to_point.py` 45–101。移动方半径取 transport manifest 的 x/y 最大绝对边界的斜边。peer 取该下限、全部已接受 collider 局部盒角点按实测 body 位姿映射到 WORLD 后到 AGV xy 的最大水平距离、Scanner xy 到 AGV xy 的距离三者最大。起点、终点及线段与膨胀同伴盘的判定使用 `<=`。 | 对候选目标可算 `‖station_xy−peer_xy‖−r_move−r_peer`。同 OPEN 的起点余量按 robot-peer 一次即可，可表征同一机器人所有候选共有的起步风险。初始提议预览/实际发车才调用当前盘计算。全候选 OPEN 需要一次按 peer 造盘和若干平面距离。可作保守的 planner 风险，负值与轴向间隙正值可同时成立。 |
| WORLD Station AABB | `_cr12_spatial_allocation.py` 22–64、93–122。OPEN 已对未绑定行计算两类形状比较。 | 优先复用作必要终点占位余量，正余量在合法动作之间仍可变化。对着当前同伴或预留 AGV 均不覆盖沿途与未来伸臂。 |
| 路线、混合构型和细几何 | `_cr12_route_admission.py::proposal` 134–160 仅对已选且可预览的首运编译，continuation 依赖未来测得的运输构型而 defer。`_current_side/_compare/launch` 90–132、237 起比较余下运输或停驻对端。`_cr12_route_compatibility.py::route_envelope/compare_routes` 74–131、148–194 含实际/中点/端点与首拍投影。`_cr12_route_refinement.py::parked_geometry/transport_geometry` 53–65、97–149 涉及局部及工件细化。 | 读已发生的拒绝、阻挡者和持续等待适合作 peer 状态，须附原始时钟及是否仍适用。R17 的条件姿态、末态反事实、细几何见证适合检验近似量的解释力，不能当作每个合法候选在 OPEN 已有的精确真值。无需全候选编译路线。 |

### C4　压缩后还能回答什么

**RESEARCH_DESIGN_PROPOSAL**　以下为附加输入容量估算。令 P=M×N=3,000，实际 M3/N50 的矩形仅 150 格，令 S 为本 OPEN 需要查询的未绑定静态边数，H 为其余同伴数（最多实际 M−1）。所列维度按全局 flatten 提供给每个 Actor/Critic 计。各表都另需适用的 validity。当前几何工作量约 O(S·H·K_b·(K_a+K_b))，其中候选刚性形状数 K_b=3，actual K_a=11，只有 peer 有预留才做第二项。取 min/argmin 增加归约和存储，保留既有遍历阶数。若要求 Critic 在所有车强制继续时也读取全候选关系，则需新增几何工作。若只算有决策机会的行，Critic 仍可通过每机的测得位置、阶段和等待时长理解等待。

| 表示 | 全局输入增量示例（均为估算） | 保留与损失 |
|---|---:|---|
| actual、reserved 各一个最小余量 | 2P=6,000 | 保留最紧的两类关系。相同的两个最小值可来自不同的车。第二近同伴、同时有几车贴近、谁可能驶离均不可从这两个数辨认。 |
| 最小值附主导同伴 | 若每来源以 one-hot peer 身份，2P(1+M)=66,000。若附某一语义量（例如该 peer 是否处于路线 WAIT）则相对两最小值每项再增 P | one-hot 可与 peer 状态关联但维度昂贵。附小状态可直接利用，却丢独立身份。最小值的 peer 是余量最小者，只有负 AABB 间隙才是此谓词的 blocker。并列时应定义处理，轻微位置变化也可能交换 argmin。单一整数 ID 给 MLP 引入身份的伪序。 |
| 有限分组/统计 | 每来源 min 加一项近邻数，4P=12,000。也可只对一个来源分组 | 数量能区分单车与多车近邻。基于预设距离阈值会丢连续变化，并引入新的研究参数。按 WAIT/运输分组可表达持续性，但组为空需有效性，最紧者以外的同伴仍可能被忽略。 |
| 逐同伴 | 两来源、排除自己紧凑存储 2P(M−1)=54,000。若按绝对 peer 槽含自身位置则 2PM=60,000 | 可联结身份、同伴状态及多重约束。M3 中关系数少，M10 padding 与固定槽次序显著增加首层参数，稀疏有效行难以支撑大量权重，未见排列的泛化需实验。路径时序和未来停留仍未知。 |
| 少量原始站位搭配关系 | 例如每个已绑定 peer 提供 x、y、sin yaw、cos yaw 及预留有效位，共 5M=50。若每条 Pair 都提供同样四维 pose 则需另加 4P=12,000 | peer 级 Station 很紧凑、有可解释身份。单有预留站仍无法恢复缺失的各候选 Station。可搭配一至两类 Pair 关系，兼顾学习难度与来源辨识。原始全几何/轨迹的宽度和计算开销均更大。 |

显式拆分空间风险、运输接近程度和执行阶段，保留学习长期权衡的余地。谁将解除阻挡只能由当时实际阶段、已提交进展和可定义的预留提供线索。确定未来到达、扫掠和解阻仍属 **UNVERIFIED_HYPOTHESIS**。上面所有候选仅讨论 Observation，不改变已有合法性、DVM、仲裁及安全语义。

## Part D · 执行阶段、代价与工作负载

### D1 · 同一项占有可以对应完全不同的物理进度

**VERIFIED_IN_CURRENT_SOURCE**。Authority 根据有效占有将机器人置为 `EXECUTING`。这给出了“谁在对哪项任务负责”。区别运输、扫描和受阻要用执行层的 Slot、Arm session 与相机状态。每个物理反馈边界先收到队伍实测样本，再更新监视器。完整 D12 结算与退休后，正常学习链从保留的边界构造下一次决策。研究特征若采用“最近执行的 interval”和“下一步已承诺的动作”，应给这两个量各自的时间语义。尤其在刚完成、刚发车、进入或解除等待时，两者可能不同。依据见 `LifecycleAuthorityRuntime.derive_candidate` 1723–1737、`MultiRobotRuntime.callback` 808–869、`after_outer_update` 1721–1755，以及 `BoundedContinuousTrainingDriver.run_update` 所在模块 133–149 行。[Authority](../../../assignment_lifecycle_transaction_runtime.py) · [运行时](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [学习边界](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py)

| 分配上关心的问题 | 运行时拥有的事实 | OPEN 处可研究的摘要与限制 |
|---|---|---|
| 机器人是否会沿已准入路线移动 | Slot `ROUTE`，`plan['target_count']`、`route_submitted`、`route_start`、实测 feedback。包按索引提交且通过调用返回后递增。 | 只对同一绑定的活动路线报告已提交/剩余包或比例以及有效位。下一包索引与相邻反馈所证实的运动要分开解释。首运到站后还可有 `OBSERVE`，`route_completed=post−route_start` 在该阶段可超过包总数。|
| 同伴会继续驻站吗 | Slot `ARM` 下有实际定位 `ARM_POSITIONING`、到位监视器、`HOLD_CAPTURE`、`HOLD_OFF`、`COMPLETION_BLOCK_HOLD`、相机收据和 D12 尾段。 | 可将定位与扫描/交付保持区分，作为“目前仍需驻站”的证据。最近误差、稳定窗口或已到位位可作定向消融。相机墙钟预算不能给出还要驻站多少业务秒。 |
| 同伴正在离开旧站吗 | 新绑定可能先进入 Slot `DEPARTING`，Arm session 此时同样称为 `ARM_POSITIONING`，`segment_kind=DEPARTURE`。实测到位后还要重验运输。 | 离站说明正在收拢/准备驶离，可能尚未产生任何平面位移。若只读 Arm phase，会和扫描前定位混合。 |
| 同伴是空闲还是被阻挡 | 无绑定时可为 `INITIAL_AUTHORED` 或 `IDLE_MAINTENANCE`。有绑定的 `WAIT_FIRST_ROUTE`、`WAIT_CONTINUATION_ROUTE` 保留任务。后者可与正常运输共享 Arm `TRANSPORT_JOINT_HOLD`。 | 至少区分“无绑定”“已绑定等待”“已绑定执行”。WAIT 起始 post 与当时可用的最近见证可提示长期停留。最近一次重评的理由需带来源拍，不能假定每个 interval 都新检测。 |
| 是否失败或恢复 | Arm 超时取消仅在 `execution_recovery='arm_deadline_v1'` 等条件下进入 `CANCEL_HOLD`，安全保持与相机 OFF 后才向 Authority 提交取消。S5 学习场景恢复字段默认 `None`。 | 公开的 failed-pair / task lifecycle 表达已发生的业务结果。普通路线 WAIT 继续占有。S3 专项的取消能力不能给 S5 长等待产生恢复期限或一般化“恢复中”标签。 |

对应源码为 `MultiRobotRuntime._begin_route` 938–1056、`_begin_arm` 1059–1085、`_wait_first_route` 1130–1139、`_wait_continuation_route` 1196–1217、`_dispatch` 1264–1284/1305–1316、`_camera_tick` 1348–1370、`_dispatch_waiting` 1794–1803。Arm 嵌套阶段见 `MultiRobotArmSession.observe` 258–296、`enter_idle` 326–340、`start_departure/resume_transport/start_transport_wait` 387–417。S5 选择见 `LayoutBTrainingScenario` 239–245 与 `SurfaceTrainingContract.__init__` 166–175，历史取消专项的显式启用在同一 Surface 文件 82–85 行。[`MultiRobotArmSession`](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [场景默认值](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py) · [S5/S3 合同](../../../../../../../../scripts/environments/_cr12_surface_contract.py)

**RESEARCH_DESIGN_PROPOSAL**。用同一 episode 的业务 post 计算年龄，R16 每拍 1/120 s。占有历时可由当前 binding 的 Claim 边界与本次 OPEN 相减。运行时 `request_started` 取自 `_now()`，服务于墙钟预算。绑定本身携带 token、generation、task、store version，需从相应 Claim 取业务起点。WAIT 的 `first_route_wait.started` 或 `continuation_wait.started` 已是业务 post。阶段历时可按当前聚合阶段第一次进入的 post 维护，`phase_intervals` 是按控制 phase 的累计桶，包含初始化阶段且不能直接给出本次连续历时。有效进展可以观察有效运输反馈、定位监视器到位、扫描交付等不同里程碑。累计发了多少位置保持命令对长期 WAIT 也会增长。阶段、等待年龄和已准入运输剩余量可以给出互补信息，当前没有经验证的通用“距腾位/距交付剩余时间”值。[绑定身份与出生](../../../assignment_cr12_execution_adapter.py) · [运行时 Slot 98–123、`_new_binding` 881–894](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [剩余包消费者 `_side/_current_side` 57–94](../../../../../../../../scripts/environments/_cr12_route_admission.py)

### D2 · 从当前距离到执行成本

| 量 | 数据、单位与获取代价 | 可以解释的范围 |
|---|---|---|
| 当前 Scanner 至目标 viewpoint | 由实测 link_6 得到 Scanner 的 WORLD 位姿，三维距离为 `‖s_i−v_j‖₂`，单位 m。实际 OPEN 对全部 robot/task 求值，网络输入除以 scene spacing 4 m。Nearest 对 mask 后可选项取最小原始米值。 | 已有“目标视点离当前传感器多远”。缺少目标 Station、基座绕行、收臂、等待与交付时间。 |
| 当前基座至 pair Station、站位朝向差 | 取同拍 WORLD AGV xy/yaw 与离线该 pair 主站 `station_xyzyaw`。可计算平面直线米数及环绕角差（如最短角绝对值，或 sin/cos 保留方向）。四则运算按静态许可边数线性增长。 | 候选运输的位移、转角需求近似。对静态不许可 pair 用明确有效语义。不同机器人领取同一 viewpoint 可有不同站位。允许角度、平移作为独立线索。 |
| 定位/收臂近似 | 当前实测 q、上一任务 departure waypoint、候选 endpoint seed 来自不同执行环节。可取有定义的关节差作为名义姿态变化量（弧度，须与已选关节分支、所处阶段一致）。 | 若当前尚在离站或运输，实测 q 未必是将来定位的起点。seed 与 waypoint 不给出实际定位历时。此量优先级低于基座距离。 |
| 路径与耗时 | 已编译候选可有名义折线路径 `length_m`。实际已准入的路线另有计划包和提交索引。封存轨迹的相邻 AGV xy 可累积实走长度，`ROUTE` 的已执行 interval 可计实际运输秒。完整任务另含离站、WAIT、定位、扫描/OFF 与结算尾段。 | 可在执行后测量或在执行中累计。首运仅对提案按需预览，续运的 Claim 可能明确推迟路线证明。对所有候选缺乏等价的真实路径与耗时。 |

`assignment_problem` 124–151、`_project_common_blocks` 642–656、`NearestAssignmentSolver.solve` 20–44 给出原始成本链。`materialize` 70–82 将 viewpoint 与各 robot 的 Station、endpoint seed 和 departure 配对。`TeamRouteAdmission.proposal` 134–159 与 `MultiRobotRuntime._begin_route` 975–996 划定预览/发车时机，`_cr12_point_to_point.select` 76–125 计算名义折线路径长度。以上支持在实际 OPEN 计算少量关系，完整路线只沿用已有提案及发车消费者。[物理量](../../../../../../../../scripts/environments/_cr12_multi_robot_fixture.py) · [Nearest](../../../solvers/nearest_solver.py) · [Pair 来源](../../../../../../../../scripts/environments/_cr12_surface_instances.py) · [路径长度](../../../../../../../../scripts/environments/_cr12_point_to_point.py)

### D3 · 负载状态、评价指标与奖励

**VERIFIED_IN_CURRENT_SOURCE**。`LifecycleAuthorityRuntime.derive_candidate` 1667–1696 按机器人将本次实际完成数加入累计计数，结束占有。reset 路径 3778–3790 对相应行清零。`_project_common_blocks` 655 用该机 count / 本次 actual N 形成 `robot_workload`。相同的逐机完成数可以来自长运输、短运输或大量 WAIT。已完成任务不再保留 owner，因此当前快照中的任务状态虽然能数出团队完成量，不能一般地还原逐机的历史完成量。[Authority](../../../assignment_lifecycle_transaction_runtime.py) · [Observation 投影](../../../assignment_event_policy_evidence.py)

**SUPPORTED_BY_EXISTING_NATIVE_DATA**。R16 最终 r0、r1、r2 的完成数为 4、11、4，`working_s` 为 111.975、174.375、101.408 s，路线 WAIT 为 67.925、5.425、78.592 s，实测运输 xy 路程为 18.584、11.226、15.492 m。r0 与 r2 的完成负载同为 0.08，时间和路程不同。历史 reducer 把运输、定位、观测、扫描保持、完成保持、离站时间计入 working。这是有定义的工作占时，不能据此断言每秒都在创造扫描产出。历史脚本复用了 R12 `analyze` 51–60、99–113 与 `robot_rows` 247–257 的口径。[R16 逐机表](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/per_robot.csv) · [R16 汇总入口](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/repro/review_r16.py) · [阶段及路程聚合](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/repro/review.py)

**RESEARCH_DESIGN_PROPOSAL**。逐机完成数保留为历史产出。任务占有年龄、连续 WAIT 年龄和分阶段业务占时描述不同状态。累计实际运输量可由相邻同机 AGV 实测步长按有效 phase 累加。若以后纳入网络，在线累计只读取 OPEN 之前已经结束的 interval，按 episode reset。不必在每次 OPEN 重扫历史。用业务时窗等固定、可解释尺度，不能使用本 episode 最终时长/交付量归一化当时的输入。在论文评价中可独立比较逐机工作占时、WAIT 和交付分布，同时注明静态许可边不同。将这些量作为状态或公平性统计都不会自动为它们指定优化权重。实际共享 Reward 沿用 `Cr12TeamRewardLedgerV1.complete_transition` 190–249 的团队完成增量和业务时间项。[Reward 生产账本](../../../assignment_cr12_learning_contract.py)

## Part E · R17 两个真实 OPEN 能辨认什么

**SUPPORTED_BY_EXISTING_NATIVE_DATA**。两个决策都由 R16 的 Nearest 作出。下面的 Actor 是“对同一 OPEN 应用当前正式特征合同”的研究问题。Lightweight 的 `m2_block_begin` 保存实际 legal mask、生命周期快照和成本等，显式省略完整 Actor 向量。精简 trajectory 保存 AGV、Carrier、q 等，未逐项保存全部实测 link 位姿。R17 以同拍 AGV/q 和 FK 作几何重建，原始成本来自 Native，FK Scanner 到档案成本的最大差约为 6.92e−7 / 3.34e−7 m。没有两次真实 Actor logits、采样概率或整向量的逐位验证。必须使用 Claim **前**的 `open_lifecycle` / `preclaim_owners_global`。同一个 post 的 `bindings` 和 `blocking_timeline.bound_global_after_boundary` 可已包含刚选中的任务。[封存机会与源时钟](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/claim_opportunities.json) · [记录器 `trajectory` 41–49 与 `project` 83–93](../../../../../../../../scripts/environments/_cr12_lightweight_recording.py) · [Bridge `begin_block` 436–470](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py)

| 同一业务实例，actor 行 | #1032，r2，post 12374，103.1 s | #1152，r0，post 13814，115.1 s |
|---|---|---|
| 已结算后、当前 Claim 前 | r0 已持 g35，r1 已持 g94，r2 刚交付 g23。机器人态 [执行、执行、需分配]。 | r1 已持 g86，r2 已持 g21，r0 刚交付 g35。机器人态 [需分配、执行、执行]。 |
| 合同投影可恢复的例子 | 逐机完成 [3,6,4]/50。进度 1031/5000。r2 的 local45/g21 成本 0.318543 m，local47/g25 为 0.525570 m，进入网络前均除以 4 m。 | 逐机完成 [4,7,4]/50。进度 1151/5000。r0 的 local23/g107 成本 0.538707 m，同样缩放。 |
| 不含 NO_CLAIM 的选择数 | 37 个未完成 → 35 未被他机持有 → 34 个静态许可、无新增 failed 排除 → 动态 Station 排 6 → **28**。 | 35 个未完成 → 33 未被他机持有 → 10 个静态许可、无新增 failed 排除 → r1 预留排 9 → **1**。 |
| 实际选择与机制 | Nearest 选成本第 1 的 g21。g25 排第 5。两者均合法。 | 只可在 g107 / 自愿 NO_CLAIM 之间取舍，DVM 仍为真。选择 g107。两次续运 Claim 均推迟路线证明。 |

完成数从 R16 已发生的收据累计，进度按 60000 个 Physics intervals / 12 折成 5000 个 D12。1800 是这次评价的行政窗口。Actor 可见实体姿态、所有权、静态许可、failed-pair 和上述成本/进度。global ID 是归档映射，网络用本实例 local 槽位。网络可从这些字段识别候选集的**静态上界**。采样器的外部掩码确实将 r0 的分布限制在两项动作上，MLP 不直接读到“9 项被预留排除”“只有 1 个任务”或阻挡者。若要让 NO_CLAIM 的长期权衡使用确切的选择稀缺度，当时的 legal-task count（剔除 NO_CLAIM 与 forced 行）可低成本作为单独消融。精确的实际/预留 Station 关系与原有生命周期字段也能解释哪些边被排除，单个粗圆盘风险不能恢复此数。[R16 分配行](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/allocation_events.csv) · [完成收据](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/completion_events.csv) · [评价窗配置](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/repro/evaluate.py)

### E.1　当时、条件推算与事后信息

**#1032 的当时量。** 当时 r0 正在从旧站离站，已预留 g35。r1 去 g94 的路线已经发车。基于这次 OPEN 的实测同伴构型复算，r2 两个候选对 r0 的**目标圆盘间隙**分别为 g21 **−0.792035 m**、g25 **−0.160639 m**，起点间隙同为 −0.475993 m。量度是目标/起点 XY 至对方盘心的距离，减去移动方规划固定基座包络外接半径和对方随当前构型而变的盘半径。即使冻结当拍同伴会让两个候选都先报 `start_blocked`，连续目标风险仍能区分两项。二者通过了实际动态 Station 硬筛，这组数不能当成 Station AABB 间隙。输入中的 Scanner 距离给 g21 较小值，若增加该关系，策略得到一个方向不同的权衡量。对实际可见数据的这一比较无需未来实测量。[逐项封存比较](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/alternative_task_assessment.csv) · [圆盘定义 `base_radius/peer_disks` 45–73](../../../../../../../../scripts/environments/_cr12_point_to_point.py)

**#1032 的条件量和事后量。** 将 r0 放在已经预留的 g35、采用此前任务 g29 的名义收拢姿态。将 r1 放在 g94 并保持已准入运输 q。假设 r2 也在当前旧站完成收拢。在这组名义同伴姿态下，g21/g25 对 r0 目标盘间隙为 −0.155818 / +0.475984 m，g25 有 366 包、0.316094 m 的条件性直线路线。预留 Station 在 OPEN 已知，其到达时刻、实际收拢姿态及持续驻留未知。R17 的名义盘余量并非“当拍预留 Station 的 AGV AABB 余量”。进一步假设 r2 后来停在 g25，r0/g107 会有 +0.176376 m 的盘间隙，这用到了 r0 **之后**才作出的选择。替代路线的 Native 发车、交付和团队覆盖率变化均无实测。[R17 假设及敏感度列](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/claim_opportunities.json) · [条件验证入口 `boundary/signed_gaps` 等](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/repro/opportunities.py)

**#1152 的当时量。** r2 已持 g21 整 12.0 业务秒，从 post 13080 起合法等待 r0 已达 6.117 s，post 13802 已有指向 r0 的拒绝见证。r0/g107 对当时 r2 的目标盘间隙为 −0.138654 m，起点为 +0.170137 m。当时即可结合“我的目标靠近谁”“该同伴正在等谁”“我还有多少合法选择”。已有 MLP 只直接取得占有和粗生命周期等部分。即使 r0 选 NO_CLAIM，它仍实际占据 g35。新表示有望帮助选择或推迟 Claim，能否解除原有等待仍是 **UNVERIFIED_HYPOTHESIS**。普通 WAIT 持有行只能强制继续，任何特征都不会为该行增加改选资格。[联合时线](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/blocking_timeline.csv)

### E.2　实际形成的双方等待

**执行后方可知道的结果。** post 14534 起两机均有实测的相向拒绝，至行政截止r2 与 r0 两项尚未解除的 WAIT 分别为 71.017 与 58.900 s。post 14534 用后来实测的同伴和名义运输/扫描端点计算，目标细几何最小轴向间隙为 +0.481667 / +0.487543 m。它们不能移回早先 OPEN。R16 七个完整 K256 窗及最后 8 个 D12 共有 25 个有效行，24 行有多任务，1 行只有一个任务，5375 行 forced continue。1778/1800 个 D12 全队无有效行。该轨迹可用于检验候选特征能否表达差异，无法从它估计改策略后的阻挡率或学习收益。[R17 目标几何](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/goal_blocking_diagnostics.json) · [机会密度](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/decision_density_summary.json)

### E.3　同一 OPEN 的连续余量能区分什么

**SUPPORTED_BY_EXISTING_NATIVE_DATA · 本轮限定离线重建。** 下表只使用 Claim 前已存在的量。前三列距离/间隔均为 m，角为 rad。每个余量为候选 AGV 的各个刚性形状与相应同伴形状两两比较后，得到的带 margin WORLD AABB 最大轴间隔中的最小值（公式见 C）。同伴顺序固定写在表内。余量为正表示这些盒子之间至少有一个分离轴。圆盘另用平面规划半径，两个度量的零点和物体集合不同。

| OPEN / 本机候选 | Scanner→viewpoint | Base→本站平距 / 绝对最短 yaw 差 | 同伴顺序 | 候选 Station 对当前占位的余量 | 候选 Station 对已预留站的余量 |
|---|---:|---:|---|---|---|
| #1032 r2/global21，已选 | 0.318543 | 0.316898 / <0.000001 | r0、r1 | +0.487789、+1.524631 | +0.481667、+1.543098 |
| #1032 r2/global25，合法替代 | 0.525570 | 0.316094 / <0.000001 | r0、r1 | +1.120774、+1.523140 | +1.114653、+1.541608 |
| #1152 r0/global107，已选 | 0.538707 | 0.311706 / <0.000001 | r1、r2 | +2.039780、+0.487543 | +1.908815、+0.170644 |

取证方法可由四个封存块复核。用 R16 preflight 的 `local_to_global` 和 SHA 匹配 v2 pool。在 D12 1032/1152 的 `m2_block_begin.open_lifecycle.ownership` 读取原 owner，在前一 D12 1031/1151 的 `trajectory.clock == source_clock` 读取各机 AGV、Carrier 及 q。四个 journal 压缩块均对照文件名 SHA。当前占位用实测 AGV/q 经既有六轴 FK 重建 link poses，加上实测 Carrier。因此这列是同拍重建值，生产运行直接取得每个 link 的 pose，这里没有原逐 link 浮点值作逐元素比对。候选和预留站来自原 Pair 表、R16 composed collider 的本地界及原 margin，全部原样使用本机和同伴实体索引。对照原 OPEN 的三个合法位和已记录的 blocked 原因，重建与封存行一致。计算只读四个块、相关实例/几何输入与 R17 记录，没有编译路线。依据为 `E/_cr12_pose_control.py::KinematicModel.forward` L422–471、`E/_cr12_multi_robot_scene.py::_carrier_side_boxes` L147–153、`E/_cr12_spatial_allocation.py::CR12SpatialAllocation` L39–64、93–122。[R16 本机分块目录](../../../../../../../../logs/scan_assignment/s5_c_r16_operational_parking_progress_m3n50/attempt_01/experiment) · [R17 同一边界的取法](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/repro/opportunities.py)

#1032 的差异主要来自 r0，r1 的两项当前余量相近且顺序略反。如果只观察 Scanner 距离，global21 较近。如果只观察基座直线距离，两项几乎并列。如果比较两类最小轴余量，global25 都较宽。这给出了同一批合法动作上的额外决策信息。#1152 的两类最小余量都为正，但 R17 粗盘对 r2 的目标余量为 −0.138654 m，且 r2 已在等路线。让 Actor 看到剩余可选任务数，可以使“现在领取或 NO_CLAIM”的取舍依赖于选择空间。余量本身既不能生成另一个合法任务，也无法给出等一个 D12 的反事实回报。

## Part F　候选 Observation 的组织与成本

**RESEARCH_DESIGN_PROPOSAL**。下面给出可复算的设计实例，以便比较取舍。所有宽度均为固定 MLP **每条输入行**，并非已经实现的 schema。令 R=10、T=300、P=RT=3000。各方案均可沿用 10 个独立 Actor、一个团队 Critic、301 类动作头和标量价值头这一架构。需要改变的是 schema、数值投影、历史记录和新模型输入层。以下比较以同一组量纲、OPEN 边界及物理执行条件为前提。

### F.1　按决策问题组织信息

| 块 | 值得保留的含义 | 可讨论的增量及取得条件 |
|---|---|---|
| Robot State | 带身份的实际 base/Scanner 位姿、P2 lifecycle、逐机完成归属及 robot_valid。 | 当前处于离站、运输、定位、扫描/交付、路线 WAIT 或空闲。带绑定的历时、连续 WAIT 历时、截至 OPEN 的有效工作秒。B/C 让 Actor 观察所有同伴的这些量。 |
| Task State | viewpoint 位姿、权威任务状态、每任务 owner one-hot、task_valid。局部任务号只标识本 episode 的槽。 | 由 owner 与实例 Pair 查预留 Station，若提供原始预留位姿，每已绑定机器人只需一份。完成后的历史归属仍读独立累计完成量。 |
| Robot–Task Relation | 静态许可、本 episode 的 failed-pair 布尔标记、原 Scanner 距离。A 保留双向所有权，B/C 只保留一向。 | 基座与候选 Station 的平面几何、候选 Station 对实际/预留两类同伴的关系，保留其各自物理含义。实际可选任务数按 robot 记一次。 |
| Global State | 已过业务 D12 / 本 episode 时域、有效槽的身份边界。 | 本例不增加全局标量。通道本身足以按来源表达空间风险和负载，学习比较多个合法动作的长期价值。 |

**共同的缺值约定。** 例算用每个查询机器人两个 row-valid 位。第一位表示这次确实查询了至少一个实际同伴，第二位表示至少一个 peer 有已接受的 Station 且做了预留比较。结合已有 robot_valid、task_valid、静态许可、当前绑定和 prefix mapping，就能重建每个待评估 Pair 的适用性，因为现有同一自由行遍历其全部许可边。非适用格的 payload 填 0，观察者可区分“未比较”与“比较结果恰为零”。C 的每个 peer 另有 robot_valid/预留有效位。若未来只查部分边或部分形状，可用域随之改变，两位的假设需重审。signed gap 与平距以场景已有的 4 m 等固定尺度表示。角可用最短角绝对值/π，或 sin/cos。工作时间可除以本 episode 预先配置的业务时域，配合阶段/绑定位解释零。究竟是否裁剪、是否需要对短 WAIT 更灵敏的尺度，可用历史分布讨论。三种设计都避免使用事后总工作量、未来实际 pose 或最终等待时长。

### F.2　三种具体比较

| 候选与承担的问题 | 共享信息、Actor 与 Critic 的区别 | 容量下 Actor / Critic 每行维度 |
|---|---|---:|
| 原表示（对照） | Part B 的完整双向所有权、原状态与 cost。两网的差异为 Actor identity。 | **19,751 / 19,741** |
| **A · 只补连续空间关系**。两类间隙单独是否有用？ | 保留全部原字段。将 actual、reserved 两类最小轴间隙作为两张全队 Pair 表，附 2R 个行有效位。Actor/Critic 均读，除 identity 外仍共享整幅状态。 | 原宽 + 2P + 2R，即 **25,771 / 25,761** |
| **B · 整合表示、聚焦本机候选**。阶段/等待及本机选项能否支持分配？ | 保留原每任务 owner、两类 pose、原三张 Pair 表和逐机完成量。去掉反向持有表 R(T+1) 与四个同构能力值 4R。每机增加下文 10 个状态值。四个新 Pair 通道为两类最小间隙、基座直线距离、绝对最短站位角差。每个 Actor 只取**本机**的四个新通道（T 个候选）与 2 个行有效位，原有的团队公共信息与新逐机状态仍全可见。Critic 取全队四张表及 2R 位。 | Actor = 19751−3010−40+10R+4T+2 = **18,003**。Critic = 19741−3010−40+10R+4P+2R = **28,811** |
| **C · 逐同伴关系与少量原始 Station**。阻挡者身份和多个近邻是否必要？ | 在 B 的逐机字段上另加每机 (预留 x,y,sin yaw,cos yaw,valid)。用 2(R−1) 个按固定 peer 槽排序的 actual/reserved 余量替代两个最小值。用本机坐标系下的站位 Δx、Δy、sinΔyaw、cosΔyaw 替代平距与绝对角差。保留 B 的行标志。Actor 取本机行，Critic 取全体。 | 边通道从 4 变 22。Actor = 18003+18T+5R = **23,453**。Critic = 28811+18P+5R = **82,861** |

B/C 所计的 **10 个逐机值**为六类当前阶段的 6 个指示量，加当前占有年龄、连续 WAIT 年龄、累计有效工作秒和可选任务计数各 1。六类中“扫描/交付”含拍摄/OFF/结算保持，“离站”含离站交接，`OBSERVE` 等未归入六类的真实过渡在例算中用全零与 robot_valid 表示，研究时需核对该“其他”组的业务占时与解释。时间统计按 Part D 的已完成业务 interval 在 episode 内积分，WAIT 单列。可选数可直接取当拍 `base_eligibility ∧ ¬spatial_blocked` 的新任务数（剔除 forced continuation、NO_CLAIM），例如除以 N_actual。强制行可结合持有/阶段区分。实际值应先从同一份 OPEN 事实派生，再同时封存给 Actor/Critic，避免从未来 Resolver 结果反填特征。C 例算保留的两种行有效位可能与详细 peer 位重复，列出它们便于同 B 对照。若只想测 peer 身份，先给主导 peer 的 WAIT 或阶段，代价见 C4，无须一次采用 C。

| 权衡 | A | B | C |
|---|---|---|---|
| 计算与参数 | 原 `snapshot` 中复用 g，增加 min/打包和两张全队表。本例每网首层增 6,020 个输入。 | 几何复用与 A 同阶，另为查询行的静态许可边算平面距离与角度，按实际机器人维护累计量。Actor 新关系只读本机，Critic 仍有全表。 | 需要保留及按 peer 排列全部归约结果、相对方向和原始预留。几何遍历阶数相近，输出、首层运算及历史存储明显增加。 |
| 信息保留 | 完整保留基线。min 没有身份，两类最小可来自不同同伴。 | 所有权可逆，常量可由本场景身份查回，网络少了直接反查和归一化常量。Actor 看不到其他机器人各候选的新增余量。它仍可读它们的状态、任务数与已有各边。 | 可将 r0、r1 的余量分别关联其阶段和等待，识别多个约束与方向。其余真实形状及同伴未来动作依然未知。 |
| 稀疏样本、未见实例 | 易隔离新增信息，参数随 R×T 增。固定全局槽可能记住局部模式。 | 本机连续关系在新任务抽样中意义一致，有机会减轻从绝对 pose 推断长等待的负担。平坦 MLP 仍不共享任务槽权重，也没有置换等变保证。 | 丰富的 peer 区分或有助于多重阻挡，但每种 peer 槽组合的有效训练覆盖更少，Critic 宽度也增加。当前证据不足以优先选 C。 |
| 有效决策与对照 | 各方案在固定历史 OPEN 的 DVM、合法集、物理环境完全相同。A 是最适合单独对照原表示的增量。 | 整包同时改字段与 Actor 的读法，需做“仅压缩”“仅阶段/计时”“仅加入本机空间关系”“聚合输入取本机与全队”的分项对照。 | 宜在 B 与其主导 peer 消融仍有可辨识缺口时比较。若模型容量成为重要变量，报告参数/吞吐并用同预算的宽度或有效通道对照。 |

三个方向均不会在给定轨迹上增加 DVM 行数。新策略可能经由早期 Claim 和后续真实执行改变**之后**的有效行密度，这是需要测量的结果。全队都已绑定时沿用现有省略 Station 比较的语义，Critic 仍每完整 D12 取值，B/C 用逐机状态描述占用和等待。应当报出这种场景下的信息覆盖率。相同模型 profile 时，每新增一条输入坐标约增加首层 256 个权重和输入 LayerNorm 两个可训练量，十个 Actor 分别计费。表中均为结构算量，本轮没有采集 Native 吞吐或优化耗时。

**与已有研究的联系。** Wang 与 Gombolay 在时空约束多机器人调度中分别表示机器人与 proximity 约束。本项目可以借鉴其做法，把关系连接到明确的机器人与任务。该文求解的调度问题、观察和执行反馈与 CR12 不同，不能据以选定本项目的特征、网络架构或推断收益。本文候选均保留独立固定容量 HAPPO/MLP。[Wang & Gombolay, RSS 2020](https://roboticsproceedings.org/rss16/p094.html)

## Part G　U8、样本量与实验解释

### G.1　什么可以严格恢复

**VERIFIED_IN_CURRENT_SOURCE**。正式入口在创建新物理 episode 前先以目标容量、schema 和原 profile 分配网络，再调用 `BoundedOptimizationState.load`。 `bounded_schema_identity` 摘要包含 capacity、顺序、字段及各块定义、validity、映射、dtype、归一化与 padding 规则。`semantic_config` 同时携带 policy schema、Actor/Critic 宽度、模型与算法参数、动作编码、slot 顺序、K、折扣/GAE、reward 以及 LR schedule 等。校验还比较各模型参数名、shape 和 dtype、Adam parameter group 及一二阶矩，并核对 progression、ValueNorm 和相应 RNG/Actor 顺序状态。实际 loader 先验证，再对整套组件应用。参见 `E/run_cr12_native_bounded_training.py::_optimize` L63–115，`T/assignment_bounded_policy_representation.py::bounded_schema_identity` L265–278，`T/assignment_bounded_policy_checkpoint.py::BoundedOptimizationState` L48–99、118–171、260–287，`T/assignment_optimization_checkpoint.py` L388–406、410–484、778–846、863–920。[正式训练入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [恢复语义](../../../assignment_bounded_policy_checkpoint.py) · [组件校验与恢复](../../../assignment_optimization_checkpoint.py)

| 后续选择 | 数值/模型身份 | 如何解释起点 |
|---|---|---|
| 原 Observation、原模型和其余语义合同均一致 | 全组件及进度可按正式入口校验并严格恢复。物理 Stage/episode 走既有重建流程，checkpoint 只承接优化状态。 | 历史 U8 可以作为原表示的续训候选。当前轮没有执行 load，对将来具体运行能否恢复不作新验收。 |
| 新 schema 全新初始化 | A/B/C 均改变首层 Linear 的输入列数和输入 LayerNorm 的 scale/bias 长度。 hidden 层、301-way 动作头与单值输出头若维持原结构，其形状可相同。 | 创建新的训练序列及优化器、ValueNorm、随机起点和计数，重新训练。采用相同 seed/预算/实例分布的原 Observation 从头对照，可量出表示变化。 |
| 部分权重迁移 | 可以设想按有明确定义的旧列映射部分输入参数，或复用同形状的深层/输出头。这需独立的映射与初始化验证。输入 LayerNorm 对**整行**取均值/方差，增加列、删除重复列或改变零填充，即使新列首层权重为零，旧特征进入首层的数值也可能改变。 | 只能作为另一个 warm start 实验，重建优化器和 schedule，清楚记录来源、已复制坐标及新步数。不能指称“U8 严格续训”或把旧计数累加成新版优化量。 |
| 保持宽度但重排、换语义或归一化 | 形状相同只满足张量检查的一部分。正确的 descriptor/版本应随语义改变，schema 摘要对定义敏感。实现内部偷换含义而不更新合同会破坏样本解释。 | 同样应建立新身份，历史观测、logprob、mask 与 pre-reset Critic 状态属于原行为分布。 |

本机 HARL 的 `models/base/mlp.py::MLPBase/MLPLayer` L24–36、47–67 定义上述输入归一化和首层。`StochasticPolicy` 与 `VNet` 分别使用各自输入空间。输入维度变更还影响已有状态的 Adam 矩尺寸。从未 step 的 padding Actor 可以有空 Adam 状态，仍需符合全体模块的结构和语义。原 `ValueNorm` 记录的是返回值的统计，能否单独迁移是另一项初始化实验，不能充当新合同的完整恢复。终端 timeout 的 Critic 还要能用旧 episode 的末端样本生成同含义的新字段，不能从下一 episode 借当前绑定、计数或空间关系。参见 Part B.1。[模型工厂](../../../assignment_bounded_policy_models.py) · [旧 episode 的 bootstrap 路径](../../../assignment_bounded_policy_returns.py)

### G.2　U8 保留了多少策略学习证据

**SUPPORTED_BY_EXISTING_NATIVE_DATA**。R17 封存核对的 manifest SHA-256 为 `6124e5f38a2c5e775e8e3c5ebc5048d03d2d8406b61299df78c8ebe42223520d`，completed_update=8、next_update=9、schedule=24、累计优化消费 2,048 个完整 D12。本轮取自历史收据，未读取 U8 权重或重新验签。R5 已消费 U1 的有效行是 [2,2,3]。R9 的七次增量累计 [3,12,2]。相加得 **[5,14,5]，共 24 个有效 Actor 决策**，占 2,048×3=6,144 个真实机器人行的 0.390625%。七个 padding Actor 没有样本。R9 U7/U8 的 Critic 各更新一次，Actor 更新均跳过。价值学习和每次决策的长期信用仍有研究价值，24 不是有效交付次数，也不能用 Critic 的 2,048 个槽来折算 Actor 经验。[R5 已消费 K1](../20261201/LIFECYCLE_MRTA_S5_C_R5_NEAR_ZERO_MOTION_RESPONSE_GUARD_ASSESSMENT_MINIMAL_CORRECTION_AND_NATIVE_LEARNING_RETEST_REPORT.md) · [R9 每次更新明细](../../../../../../../../logs/scan_assignment/20261201_s5_c_r9/per_update.csv) · [R17 检查点身份](LIFECYCLE_MRTA_S5_C_R17_SPATIAL_BLOCKING_AND_TASK_ALLOCATION_OPPORTUNITY_ASSESSMENT_REPORT.md)

**RESEARCH_DESIGN_PROPOSAL**。保留 U8 作为原协议及学习链的已验证经历。如选择改 Observation，优先讨论新版与原版的同起点从头比较。为 24 行 Actor 经验引入部分迁移，现有证据不足以证明值得增加映射、初始化与公平对照的复杂度。原版 U8 续训可以作为另列的历史起点。将 U8 原版与随机初始化的新版直接比较会同时改变训练史，难以识别表示效应。单独复用深层或 Critic 的收益同属 **UNVERIFIED_HYPOTHESIS**。

### G.3　怎样检验是表示帮助了决策

建议把问题拆成三种可回答的比较，作为未来实验设计，不作为本轮实施计划。

1. **能否表达。** 在既有 OPEN 上按相同合法集看两类 gap 是否变化、是否总由同一 peer 主导、哪些字段全程无效。同时核对无绑定、无预留、全部已绑定、episode 切换的含义。E 节只对两个 OPEN 给了实例。单个反例足以显示额外信息存在，不能估计分布或覆盖收益。
2. **选择与执行是否改变。** 同一套 R16 物理环境、Pair、动作合法性、仲裁、准入和安全保护下，在预先配对的实例/seed 与同长业务窗口比较原 Nearest、原表示 HAPPO 和候选表示 HAPPO。原 Nearest 保持原 Scanner-distance 定义。若加读取同样新关系的启发式，应独立命名并报告权重/决策规则，所有策略可获得相同信息接口。区分学习方的额外信息优势与几何模块本身带来的收益。推荐保留 A 两种 gap 分开/合并、B 压缩前后、阶段/计时和合法数的消融。冻结学习策略再做评价，同样本预算训练并用多个配对 draw/seed。已参与选特征的 R17 两例单列，另用未见任务子集或排列观察泛化，明确是否仍出自同一 pool。
3. **预算与分母。** 并列报告每 K 与每机器人的 DVM/多合法任务行、主动 NO_CLAIM、提案→有效 Claim/拒绝、Critic 已消费 D12。效果按相同业务窗比较实际交付数与 Coverage AUC，再看绑定 WAIT robot·s、已解除/截止未解除等待、有效工作时间与实走路程的逐机分布。记录每 OPEN 额外耗时、存储/首层参数和每小时 D12，避免只按 wall 或只按 epoch 宣称等预算。负载公平性既受任务许可和位置影响，也取决于所定目标。单车完成数均匀、总工时均匀、团队吞吐三者需分开解释。对未来“可避免等待”应先明确同 OPEN 合法替代及证据强度，不把所有 WAIT 计作策略错误。

## Part H　建议与待决定问题

**优先讨论 B 的信息组织，用 A 识别空间关系的增量价值。** 保留可定位实体的 P2 状态、每任务 owner、实际 base/Scanner、任务 pose、静态可行性、failed-pair、Scanner 距离、完成归属、全局时间和有效槽。首先讨论将 actual 与 reserved 两个连续余量分开。接着讨论用少数执行阶段与截至 OPEN 的占有/等待时间回答“这个 peer 可能会动吗”。相比重新训练一个高维 MLP 去猜测确定的站位几何，当前接口可以支持直接表示这些关系。R17 的两次决策及本轮同拍重建展示了这些量可以表达的差异，尚缺用于定型的跨实例泛化、选择或执行收益证据。**RESEARCH_DESIGN_PROPOSAL / UNVERIFIED_HYPOTHESIS**

| 需要 GPT 与用户作出的研究决定 | 影响 |
|---|---|
| 第一项研究比较关注“连续两类空间余量”还是还包含“peer 是否长期等待”？ | 前者用 A 即可隔离。后者要求把阶段和时钟置于正确 OPEN，可能还要把最紧间隙与该 peer 关联起来。可对比只给最小值、附主导者状态和逐 peer 三档。 |
| 新增关系给每个 Actor 看本机候选，还是同时看其他机器人的所有候选？ | 本机行更紧凑。全队候选可提供让任务、为别人保留机会的额外线索。Critic 两者都可以读全队。需要在同组字段下专门比较，不能从“集中 Critic”推断 Actor 只有局部信息。 |
| 双向所有权、同构能力与剩余负载怎样取舍？ | 一张 owner 表与有效槽可重建反向表。先独立检验去重再归因。保留完成归属，用已发生的时间区分历史产出和资源占时。剩余路线包只对已准入活动路线有定义。如要估计完整剩余工时，当前没有足够可靠的 OPEN 合同。 |
| 以什么结果认定改进？ | 讨论首要指标是同窗交付/AUC，还是希望同时衡量真实 WAIT 和有效工作分布。物理合同、动作与 reward 固定。U8 严格续训与新版同起点实验应各有清楚的比较组。 |

目标圆盘重叠继续作为原 planner 的保守风险证据。全候选精确路径、未来真实 peer 姿态、单一人工综合代价和新的硬 mask 均不作为上述候选的前提。第一篇的固定容量、同构机器人及独立 HAPPO 继续界定本报告的问题。调查到此停在研究讨论点。

### 辅助证据对应

| 结论 | 位置 | 关键字段或符号 | 边界 |
|---|---|---|---|
| 当前模型真正读取的值与 mask | [数值投影](../../../assignment_event_policy_evidence.py) · [容量投影](../../../assignment_bounded_policy_representation.py) · [决策与采样](../../../assignment_bounded_policy_actions.py) | `_project_common_blocks`、`semantic_share_obs`、`historical_capacity_mask` | 代码及已装 HARL 链，未执行推理。 |
| 能复用的端点几何 | [Station 快照](../../../../../../../../scripts/environments/_cr12_spatial_allocation.py) · [路线准入](../../../../../../../../scripts/environments/_cr12_route_admission.py) | `_overlaps`、`snapshot`、`proposal`、`launch` | 带 margin 的 Station 盒、路线和细几何的比较对象、触发时机不同。 |
| 真实选择、条件替代与三边复算 | [R17 原始机会](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/claim_opportunities.json) · [替代表](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/alternative_task_assessment.csv) · [R16 封存输入](../../../../../../../../logs/scan_assignment/s5_c_r16_operational_parking_progress_m3n50/attempt_01) | #1032/#1152、前一块 trajectory 与 OPEN 同钟、v2 Pair、composed colliders | logs 仅本机保存。AABB 当前占位经 FK 重建，替代运输为条件性离线证据。 |
| 完成/工作与稀疏性 | [R16 各机统计](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/per_robot.csv) · [R17 机会密度](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/decision_density_summary.json) | 逐机 route/WAIT/交付、DVM 及其分母 | Nearest/受控评价，与 on-policy 分开。 |
| U8 优化与严格兼容合同 | [R9 续训](../20261201/LIFECYCLE_MRTA_S5_C_R9_ROUTE_AWARE_NATIVE_ON_POLICY_LEARNING_CONTINUATION_REPORT.md) · [checkpoint 校验](../../../assignment_optimization_checkpoint.py) | `completed_update`、`consumed_d12`、`expected_semantic_config` | SHA 与进度来自封存报告，未加载、恢复或变更 U8。 |

本轮仓库交付仅为本报告及两份导航。完成源码、既有数据、文内尺寸算式与链接的只读核对。未运行 Native、训练、优化或测试，未实施候选表示，未执行 Git 写操作。
