# Lifecycle-aware Dynamic MRTA｜Observation vNext 统一研究设计

**版本：vNext · Research Design v1.0（供共同审阅）**  
**日期：2026-12-03**  
**适用范围：第一篇 RA-L 工作；同构移动扫描机器人；固定容量独立 HAPPO Actor + 集中式 EP Critic**  
**当前实际实验规模：M3/N50；目标容量：M10/N300**

> 文档性质：将 2026-12-02 至 12-03 的研究讨论统一为方法定义和候选字段合同。研究方向已达成共识，但本文件不构成生产源码、训练或实验修改授权，也不是已实现的系统说明。具体时间尺度、执行阶段映射及生产接口须结合实现确认；本文件明确标识这些待定项。

## 1. 研究定位与设计目标

给定预先生成的扫描 Viewpoint 集合、机器人团队及 robot–task Pair 的离线主执行方案，策略根据当前生命周期、执行进展、时间代价与空间关系提出任务选择。Resolver 将 Proposal 转换为合法 Effective Assignment，真实执行层负责控制、路线协调和安全。扫描视点生成、重建质量优化、底层路径规划和伺服不属于本工作的方法贡献。

本阶段目标是提升完整扫描作业的团队执行效率，而不是尽可能让所有机器人保持繁忙或使各机累计任务数相等。合理的空闲、等待或不均衡分配均可成为有效策略。历史负载仅用于分析，不设置独立负载均衡目标。

新版 Observation 应回答五个问题：谁能领取任务、哪些任务可领取、候选任务需要多少名义时间、当前及已承诺占位如何影响候选任务、团队当前执行如何推进。基本原则：

- 优先复用已有 Authority、Pair、真实反馈、Station 空间检查和控制器数据；保留有价值的派生关系，删除明显重复或无关的输入。
- 区分可行性、预测代价与真实执行事实。连续余量、时间估计、机会数量不构成新增安全阈值或动作硬约束。
- 以团队公共状态加本机候选关系组织 Actor；以团队公共状态加全队静态 Pair Station 组织初始紧凑 Critic。
- 保持固定容量、独立 MLP/HAPPO 结构；不引入可变基数网络、参数共享、Transformer/GNN、世界模型或复杂多步行为预测。
- 所有数值来源可追溯到同一物理决策边界。训练、评估、返回计算和 checkpoint 使用同一语义，不把历史或未来执行结果移入当前 Observation。

### 1.1 设计依据与证据范围

| 依据 | 支持的内容 |
|---|---|
| [S1：Observation 表示与空间协调感知源码评估](../20261202/LIFECYCLE_MRTA_OBSERVATION_REPRESENTATION_AND_SPATIAL_AWARENESS_SOURCE_ASSESSMENT_REPORT.md)，Part B–G | 原字段、维度、OPEN 与实际域/容量域投影、原 Mask/Resolver、空间量、学习密度和终端 Critic 接口。 |
| [S2：主动收臂与分配资格源码评估](../20261202/LIFECYCLE_MRTA_POST_SCAN_RETRACTION_AND_ASSIGNMENT_READINESS_SOURCE_ASSESSMENT_REPORT.md)，Part B–G | 原 C/退役/后继 Claim 时序，Ready 的必要性，无主收臂的控制权限、WAIT/egress、终止和返回语义。 |
| [S3：空间关系特征离线评估](LIFECYCLE_MRTA_SPATIAL_RELATION_FEATURE_OFFLINE_ASSESSMENT_REPORT.md)，Part B–G | R16/R17 同拍复算、候选排序差异、同伴关联、等待正反例和局部 CPU 计时。 |
| GPT–用户研究讨论（2026-12-02 至 12-03） | 新作业周期、时间估计原则、负载分析、聚合空间表示、Actor/Critic 和固定物理尺度等研究选择。 |

S1、S2、S3 为本设计的主要工程证据；其中当前源码快照由报告记载为 `main@92316446`（S1 完整 HEAD 为 `9231644686222f493e4e06a2cf90cdf18471ac33`）。本设计依据报告原文，而非在用户本机重新检出源码或运行原始脚本。R16 是 M3/N50 的一次旧流程非学习评价（1800 D12、180 业务秒、19/50 交付）；R17 与 S3 复核的是同一轨迹，不是独立实验。U8 的既有学习证据不等价于成熟策略或新版效果。

## 2. 生命周期与作业周期：Observation 的语义基础

### 2.1 Task Complete 与 Robot Ready 解耦

正常机器人作业周期为：运输 → 定位 → 测量及交付 → 主动收臂 → Ready → 下一次有效领取。任务仍指 Viewpoint 的有效扫描交付，而不是机器人整个机械作业周期。

- **Task Complete（C）**：原有效扫描数据、Camera OFF 及完整 D12 交付合同满足时，在 Authority 中唯一提交 COMPLETED、清空 owner、增加完成计数。该槽仅结算一次扫描完成奖励。正常完成时清空 owner 不等于失败 Release。
- **Robot Ready**：本机实际完成旧 Pair 必要的收臂，并进入既有反馈所证实的可接单保持状态；作为独立的逐机执行就绪事实供 Authority 使用。未达到 Ready 时不得获得新 Claim。已 Ready 不保证一定有合法任务，也不保证下一条路线可以发车。
- **主动收臂**：C 之后独立推进旧 Pair 的 departure waypoint，复用现有实测起点、参考时间律、稳定确认及执行保护。若实测已经满足旧 Pair 目标及原有就绪标准，可不做额外运动；不能仅凭宽松运输包络、时间估计为零或下一条路线可通行认定完成。
- 收臂期无活动任务 owner，不延长旧任务所有权，不建立虚拟任务，也不预先领取新任务。保留旧 receipt / Pair 的只读关联；本机收尾写权限来自当前执行上下文而非旧 binding。相机维持 OFF。不得用 idle 的 `source_valid` 或 hold 标志伪造运动完成。
- Runtime 是物理就绪事实的唯一实际来源，Authority 在业务状态中消费同一事实。正式直接 Claim、Mask、DVM、Resolver、采样、Nearest/其他基线入口必须共享它。C 事务需在终止派生前可见尚有必要收臂这一事实，避免先发布全任务成功再补 Ready。

```mermaid
flowchart LR
    I[IDLE / Ready] -->|Claim| T[TRANSPORT]
    T -->|路线暂受阻| W[WAIT_ROUTE]
    W -->|获准运输| T
    T --> P[POSITIONING]
    P --> M[MEASUREMENT]
    M -->|Authority Complete / owner cleared| R[RETRACTION]
    R -->|实测收臂完成 / Ready| I
```

上图描述正常业务过程，非新增 Runtime 状态机。保留原来的 Robot 四态和 Task 六态。Task `COMPLETED` 退出待领取集合，但本机真实占位及其他机器人的空间保护继续存在。Ready 后无合法任务时保持原有 idle/等待行为。

### 2.2 Robot lifecycle 与 Execution phase

| 类型 | 枚举/编码 | 语义 |
|---|---|---|
| Robot lifecycle（4） | `EXECUTING, NEEDS_ASSIGNMENT, WAITING_FOR_TASK, UNAVAILABLE` | 继承 P2 的任务占有、任务需求及不可用语义；`NEEDS_ASSIGNMENT` 不是 Ready。 |
| Task lifecycle（6） | `AVAILABLE, CLAIMED, NAVIGATING, ALIGNING, COMPLETED, TEAM_INFEASIBLE` | 继承 P2 状态，不新增收臂任务状态。 |
| Execution phase（正常6类） | `IDLE, TRANSPORT, POSITIONING, MEASUREMENT, RETRACTION, WAIT_ROUTE` | 描述执行而非任务占有。下表给出投影边界。 |

| Phase | 抽象边界 | 正常 owner / Ready |
|---|---|---|
| IDLE | 已就绪，无活动作业，保持实际构型 | 无 / 1 |
| TRANSPORT | Claim 生效后的运输准备、准入/运输以及必要到站交接 | 有 / 0 |
| POSITIONING | 机械臂定位参考及到位稳定 | 有 / 0 |
| MEASUREMENT | 测量、OFF 确认、交付前保持至 C | 有 / 0 |
| RETRACTION | C 后待启动、收臂、末端稳定直至真实 Ready | 无 / 0 |
| WAIT_ROUTE | 已绑定作业遭遇暂时路线受阻且仍在等候/重评 | 有 / 0 |
| OTHER（预留候选） | 不可用、非正常初始化或无法归入以上正常阶段的已定义执行情况 | 依据真实业务状态 / 通常0 |

**字段合同候选**：目前按七维 one-hot（六正常 + OTHER）估算完整宽度，OTHER 的必要性及具体 Runtime 映射待实施设计确认；它不是新业务状态、故障类别或门控。若六类足以配合既有生命周期表达全部有效情况，可移除 OTHER，此时每网减少容量 M 维。不能把缺失数据默认为某种正常阶段。MEASUREMENT 与 RETRACTION 已确定分开，以 C 为语义边界；不单独拆分 ON、OFF 和交付子阶段。READY/IDLE 转换按实测完成而非预测。

### 2.3 失败与 Episode 成功

交付之前按既有 Release/failed-pair 合同处理失败；普通动态空间等待不自动记失败。failed-pair 在同一 Episode 内累积、禁止该 Pair 再次领取，Episode 重建清零。当前 S5 未启用通用失败恢复；S3 的已验收故障恢复只适用于原指定合同。不得以本设计暗示已支持任意卡滞、机器人故障恢复或新超时策略。

交付之后若收臂异常，任务仍为 COMPLETED，原数据、完成计数、已提交奖励与收据不撤销；机器人未 Ready。不能对该已完成任务产生 Release/failed-pair 或再次领取。沿用实际故障处理及证据保存，不虚构正常终止或补齐未执行 D12；完整作业成功尚未成立。

**Episode 成功条件（已确定）**：全部扫描任务已完成，且所有必要的收臂尾段均真实完成。最后一项 C 后允许存在非终态的全完成覆盖状态。正常收臂 D12 继续计团队时间、进入 Critic，不产生新的任务完成奖励。Horizon 同一末边界恰好达到成功则按成功；若 H 时已全覆盖但必要收臂仍未完成，则为 TIME_LIMIT 截断，保留旧 Episode 末态和100%扫描覆盖事实。其他终止/失败合同需兼容新语义；不能把全队暂时无新任务候选（例如全队在执行或收臂）等同于永久不可完成。

定义两个业务时钟指标：

$$T_{\mathrm{scan}}=\max_j t_j^C,\qquad T_{\mathrm{cycle}}=\max\left(T_{\mathrm{scan}},\max_{i\in\mathcal I_{work}} t_i^{R,\mathrm{last}}\right).$$

其中 $\mathcal I_{work}$ 为实际承担过扫描作业且存在相应作业收尾的机器人集合；$t_i^{R,\mathrm{last}}$ 为其最后一项相关作业尾段真实完成时刻。无额外收臂运动但经原标准确认已就绪时，可与 C 同边界；从未承担作业的机器人不需虚构收臂事件。以上从同一 Episode 业务起点计时，仅在相应事件全部完成时给出完整 makespan；未完成或行政窗截止需另记状态/删失，不以假定值补齐。

## 3. 符号与同拍快照合同

- 实际实体数 $m,n$；容量 $M,N$（默认 $M=10,N=300$）。下文以容量形状定义网络张量，实际几何和计算只针对真实实体。
- $i,k$：有序机器人局部槽；$j$：当前 Episode 的局部任务槽。全局任务 ID 作为映射/证据元数据，不作为连续数值特征。所有索引以同一实例为准。
- $P_{ij}\in\{0,1\}$：当前实例静态注册主方案许可（不是物理可达性的穷尽证明）；$F_{ij}(t)$：累计 failed-pair。
- $O_j(t)$：当前 task owner，取真实机器人或 UNOWNED。真实任务可未拥有；不存在的任务不是 UNOWNED。唯一所有权约束保持不变。
- $S_{ij}$：有静态主方案的 Pair 的 Station，真实完整位姿、endpoint IK seed、departure waypoint 保留在执行系统中；网络仅取其 xy。$S_k^{res}(t)$ 来自同伴当拍已生效 binding。
- $v_i^R,v_j^T$：实体存在位。$R_i^{ready}$：权威 Ready；与实体有效性、健康性、DVM 及可选任务数分别表达。

在每个正式 OPEN，以同一已完成的 Physics 边界封存实际机器人反馈、P2、实际 binding/reservation、执行上下文、任务实例、合法集合和决策资格。初始 OPEN 使用业务动作开始前的真实快照；普通 OPEN 使用上一完整 D12 末边界。不得使用本次 Proposal 生效后才产生的 owner、预留、路线或状态。派生几何/代价使用这份快照，不能从多个时间点拼装。

D12 为12个 120 Hz physics intervals（0.1业务秒）。保留固定 K256 优化窗口和跨 Episode 收集方式。候选关系的生成与 Actor/Mask/I2 同拍对齐；公共状态按 Critic 所需的每个完整 D12 更新。所有数值以实际物理秒而非 wall-clock 计算。

## 4. 分配资格与查询域

令 $\mathcal B_i(t)$ 为通过原任务状态、owner、failed-pair、静态 Pair 及机器人基本业务资格（含 Ready）的新任务候选集，尚未施加当拍动态 Station 过滤；令 $\mathcal L_i(t)$ 为原正式 I2 决策所使用的新任务合法集合。两者均排除 NO_CLAIM、forced continuation、padding，不把其它同拍尚未提出的动作当作已预留任务。未 Ready 或无新领取资格时，两个新任务集合均为空。具体集合以现有消费者及新 Ready 语义为准，不另造一套独立合法性计算。

$$m_{ij}^{legal}=\mathbb I[j\in\mathcal L_i],\qquad n_i^{base}=|\mathcal B_i|,\qquad n_i^{legal}=|\mathcal L_i|.$$

Actor 读取本机 $m^{legal}$；全队公共状态读取两种候选数。此处的二值字段是新任务选择事实，不是 HARL 外部完整动作 mask（后者还含 NO_CLAIM、forced action 和容量映射）。外部 mask 与 DVM 仍是正式决策合同；有效 Actor 行才采样。已绑定的机器继续既有 effective assignment；无主未 Ready、无合法任务或 padding 行按现有 forced NOOP 语义，不构造行为 log-prob。合法 NO_CLAIM 的实际采样与强制 NOOP 区分。

动态名义时间和三项目标余量仅对 $j\in\mathcal L_i$ 的实际行生成。生产 AABB 原查询可能覆盖更多静态边，允许复用中间量；不需要扩大查询或改变原 blocked/reason 结果。静态 Pair Station 不随任务完成、占有或当前合法性改变；对所有已注册实际 Pair 保留。Start disk 初始方案覆盖全部真实 robot–peer 方向性关系，不受 Ready 限制。

## 5. 时间代价及当前执行上下文

### 5.1 名义执行时间（新任务候选）

对实际 Ready 候选 $(i,j)$ 定义：

$$\widehat T_{ij}^{nom}=\widehat T_{ij}^{trans}+\widehat T_{ij}^{service},\qquad \widehat T_{ij}^{service}=\widehat T_{ij}^{position}+\widehat T_{ij}^{measure/deliver}+\widehat T_{ij}^{retract}.$$

网络只输入两个分量，不另重复总和。两个分量独立有效。名义值描述忽略动态同伴阻挡的基础成本，不是实际到达时间保证、deadline 或未来 WAIT 预测。

**运输部分。** 从同拍真实基座位置及朝向到该 Pair 主 Station，复用现有静态工件、场地边界、运输包络和静态可行路径能力。忽略其它机器人动态占位，不把现行动态路径失败自动投射为静态 Pair 失败。路径按需查询、缓存；缓存至少与实际起终点、静态场景/碰撞几何及相应模型合同一致，成本缓存还须区分运动档和离散步长。不同 Episode 可在身份/场景/起终点语义一致时复用，不假定一次全量 O(MN²) 表必须建立，也不人为量化/放宽起点。

时间估计采用现有 Carrier 参考时间律，而非简单直线距离/匀速速度。此前讨论的 quintic 时间律 $s(u)=10u^3-15u^4+6u^5$ 对单段位移 $d$ 与最短实际 yaw 变化 $\Delta\psi$ 的连续下界示意为：

$$T_e=\max\left(\frac{1.875d}{v},\sqrt{\frac{(10\sqrt3/3)d}{a}},\frac{1.875|\Delta\psi|}{\omega},\sqrt{\frac{(10\sqrt3/3)|\Delta\psi|}{\alpha}}\right).$$

按生产段停止/转角、取整、首尾命令与交接的真实合同换算为业务秒，再求和。该式是已讨论的运动时间律方向，**不是对当前编译函数所有边界项的独立源码验收**；实现应复用实际时间计算，核对零运动段、同步 yaw、dt 与包数，不另立固定的附加 tick 常数。继续采用已冻结的 S4 运动配置，不因估计器修改控制参数。动态发车仍执行原路线准入、真实构型核验及必要重规划/编译；复用缓存路径不意味着免除动态检查。

**站内部分。** 基于实际 Ready 时的可用关节反馈与当前运输保持构型，估计到候选 Pair 的 nominal IK endpoint，再到该 Pair 的 departure waypoint 的参考耗时；复用已有 `ActualStartReference` 的实际限速/限加速度规则。使用已有合理的测量/OFF、交付、稳定确认和必要收臂开销估计，不以最大 deadline 充当典型时长。实际执行允许从实测起点求解和编译，名义 endpoint 不保证等于实际最终构型。无需为所有候选预编译完整 Carrier/关节控制包，不训练额外时间预测器。两分量缺测分别通过有效位表达；不因此新增 Mask。常量开销具体来源待结合生产计时与真实阶段复用确认。

### 5.2 动态剩余时间（当前已承诺作业）

对每个实际机器人提供 $\widehat R_i^{trans},\widehat R_i^{service},W_i^{current}$。采用当前阶段实时剩余估计加尚未开始阶段名义时长，避免重复累计已完成阶段。估计有更新能力而非单调递减倒计时；根据真实 accepted plan/反馈、重规划及阶段转换修正。

| 当前 Phase | 剩余运输 | 剩余站内作业 |
|---|---|---|
| IDLE / Ready | 0（有效） | 0（有效） |
| TRANSPORT | 当前实际准入运输参考的剩余部分；尚未取得计划时可用有据的名义剩余 | 未开始的定位、测量/交付、收臂的名义时长 |
| WAIT_ROUTE | 当前可定义的剩余运输，不按等待时间虚假消耗路线 | 尚未完成的站内名义时长 |
| POSITIONING | 0（有效） | 定位参考剩余 + 必要稳定 + 测量/交付 + 收臂 |
| MEASUREMENT | 0（有效） | 当前扫描交付里程碑的剩余 + 收臂 |
| RETRACTION | 0（有效） | 本次真实收臂参考剩余及必要稳定确认，即使旧 owner 已清空 |
| OTHER | 依据有定义的当前作业事实 | 依据有定义的当前作业事实；无可靠值则无效 |

参考剩余通过实际已确认消费的路线/关节参考进度取得，避免用已经提交但未确认的命令假定完成。等待、反馈滞后和重新规划可使剩余值不变、增加或在参考结束后为零但未 Ready。执行层实际事件才决定阶段和就绪；估计值不产生控制或完成权限。两种剩余时间分别有有效位。

$W_i^{current}$ 为当前连续路线 WAIT 自真实进入等待至当拍的业务时长；解除、退出该 WAIT 或新实例时重置，不累计历史等待、普通空闲或 Ready 后策略主动 NO_CLAIM 时间。该量非未来等待时间估计。第一版不额外构建复杂等待预测器。

## 6. 空间关系

### 6.1 原始空间布局

全队共同读取 Base/Scanner 实测位姿、已承诺 Station xy 与 reservation-valid。Actor i 读取自己的全部静态 Pair Station xy，Critic 读取全队静态 Pair Station xy。Viewpoint 是任务物理目标，Station 是 robot–task 执行站位，两者都保留。暂不输入候选 Station yaw/z（其实际含义仍用于名义代价和几何计算）。不构造人工密度或候选任务风险评分。位置、预留和阶段可帮助策略隐式理解空间分布，但不能保证 MLP 无损恢复所有逐同伴几何关系，也不预设密集区域总应避开。

### 6.2 三种目标余量

以下定义继承 S1 Part C、S3 Part B 的生产几何。设 $\mathcal A_{ij}$ 为候选 Station 三个刚性 AGV 的 WORLD AABB，$\mathcal B_k^{act}$ 为同伴当前实测 collider 与 Carrier（历史本配置10+1个），$\mathcal B_k^{res}$ 为该同伴有效预留 Station 的三个刚性 AGV WORLD AABB。AABB 比较中每盒两侧保持原外扩 2 mm，不增加新的 margin。对任意两个已按原合同膨胀的盒：

$$h(A,B)=\max_{d\in\{x,y,z\}}\max(l_A^d-u_B^d,l_B^d-u_A^d).$$

设 $\mathcal K_i=\{k\ne i:v_k^R=1\}$，$\mathcal K_i^{res}$ 为其中具有有效预留的同伴。定义：

$$g_{ij}^{act}=\min_{k\in\mathcal K_i}\min_{A\in\mathcal A_{ij},B\in\mathcal B_k^{act}} h(A,B),$$
$$g_{ij}^{res}=\min_{k\in\mathcal K_i^{res}}\min_{A\in\mathcal A_{ij},B\in\mathcal B_k^{res}}h(A,B).$$

原 AABB 几何条件为严格负值时发生盒重叠；零是比较边界。余量是轴向代理，不是真实表面欧氏距离或物理穿透深度。预留仅代表已经承诺的刚性目标站位，不提供未来机械臂占位、到达时间或扫掠预测。旧 binding 退役后及时撤销其预留，但仍计算本机实际物理占位。

设 $p_k$ 为当前 AGV xy、$s_{ij}$ 为候选 Station xy，$r_i^{move}$ 为既有固定运输包络半径，$r_k^{act}$ 为原 planner 根据当前实测几何构造的同伴圆盘半径（取基座包络下限、已受理 collider 角点最大水平距离及 Scanner 水平偏移的最大值）：

$$g_{ij}^{goal}=\min_{k\in\mathcal K_i}(\|s_{ij}-p_k\|_2-r_i^{move}-r_k^{act}).$$

圆盘余量小于等于零对应保守规划圆盘端点相交/相切，不等价于实际碰撞、一定等待或不合法任务。不新增任何圆盘 Action Mask。

三种目标量分别独立取 min，不显式提供 argmin ID，不存完整逐同伴候选三元矩阵。对空适用集合结果无效而非几何零。离线分析仍可保留逐同伴量/argmin 用于诊断，不改变网络输入。

### 6.3 Start disk（Robot–Robot）

$$g_{ik}^{start}=\|p_i-p_k\|_2-r_i^{move}-r_k^{act},\quad i\ne k.$$

本机起点与当前同伴圆盘的方向性关系，与候选任务无关。由于移动方和被比较方半径语义不同，矩阵不保证对称。对全部真实机器人计算，不包含自身；不对 task 轴展开。每个 OPEN 复用同一 peer 圆盘构造结果。非 Ready 行的值只表达当前位置的空间关系，不代表可发车。若新增公共查询的实际成本或信息收益不合适，再讨论缩小计算域，而非预先取消。

### 6.4 历史证据与表示取舍

S3 复算 R16 的22个 OPEN、25个有效机器人行、458个合法候选（25行合法集与原记录一致）。24个多候选行的 Actual/Goal 每行均有排序反转；Actual/Reserved 在21个可比较行中13行反转。51/458合法边的 Goal 非正，三种目标余量具有不同物理含义与候选区分能力。354条三项目标均有效的边中85条最小值未共同指向一台同伴，其中59条涉及不同执行阶段。min 压缩因此确有信息损失，但逐同伴目标关系扩大 MLP 输入，而简单 ID 不天然提供有效索引关联；初版选择聚合余量加全队原始位置/上下文，完整逐同伴表示可作后续候选对照。

7次首次普通路线拒绝中4次在 Claim 时相关端点仍为正；另有3项 Claim 时起/终点均负但随后正常发车并交付。5次首次普通拒绝来自起点，支持独立 Start。#316 为同伴关联代表例，但其中首次拒绝通过专用驶离，未形成正时长 WAIT。不能将历史排序差异、事后阻挡者匹配或旧时序下的等待当作预测精度或因果收益。两次 M3 CPU 局部计时中额外构造两个 peer disks 约273 μs，已备圆盘后计算合法起/目标间隙约9–10 μs；不包含 M10 全量公共 Start、网络、终端快照及真实吞吐。主动收臂后分布和实际学习收益均待验证。

不加入显式运输路径关系、所有未来候选 Station 组合互斥矩阵、人工空间风险/机会损失评分。实际同一 OPEN 的提案冲突继续由原 Resolver 仲裁，未来尚未被选择的候选间互斥不是新硬约束。

## 7. 坐标表达与数值归一化

### 7.1 统一场景参考坐标

使用固定工作场景中心 $o_{scene}$ 作为构件/场景公共参考原点，轴方向与 WORLD 一致，不另做旋转。场景中心在实例开始前由固定场景定义/配置给出，同一场景不同任务抽样使用同一参考，不随机器人、剩余任务、任务数量而移动。不同工作场景可有各自中心。所有实际位置（Base、Scanner、Viewpoint、候选和预留 Station、Critic Pair Station）统一投影：

$$\widetilde p=(p^{WORLD}-o_{scene})/L_{ref}.$$

平面 Station 使用相同原点的 xy 分量。姿态沿用现有 yaw sin/cos 与单位化、符号一致化的 wxyz 四元数；因只平移，不旋转姿态。不能直接宣称整体旋转不变性。所有几何、安全检查、执行与控制继续使用真实 WORLD 数据，归一化只发生于网络输入投影。保留实际不同构件的物理尺寸差异，不按构件尺寸、任务集合最长边、当前视点范围或每个 Episode 的样本分布动态缩放。

### 7.2 固定物理尺度

| 特征类别 | 数值表达 | 当前约定 |
|---|---|---|
| 所有位置 | $(p-o_{scene})/L_{ref}$ | $L_{ref}=4\,m$ 为沿用旧尺度的初始候选；同一模型统一。 |
| 所有名义与动态剩余时间、连续 WAIT | $T/T_{ref}$ | 共用一个固定时间尺度；数值待新版时间估计器可取值后确定。 |
| Actual/Reserved/Goal/Start gap | $g/G_{ref}$ | 固定米制尺度，保留符号；初始考虑 $G_{ref}=L_{ref}$，可依据有效分布选择独立尺度。 |
| 基础/实际合法候选数 | $n_i^{base}/n, n_i^{legal}/n$ | 除以实际总任务数，不以当前剩余任务数或容量替代；正常任务实例 n>0。 |
| Episode progress | $\tau=t/H$ | 保留原业务 Horizon 进度表达（旧 5000 D12 = 500 s），终点按原 [0,1] 语义；行政评价窗不是 H。 |
| one-hot / valid / binary | 0 或 1 | 不进行额外物理缩放。 |

固定尺度不是最大允许值。位置、时间、间隙可超出 [-1,1]，第一版不做额外 clipping 或对数压缩。任务数变化通过 actual validity、任务状态、全队关系与上述候选比例表达，不新增重复数量字段。网络是否学会利用规模信息须验证。

### 7.3 参考尺度选择与保存

长度可先沿用 4 m；待名义时间实现后，在代表性的训练构件、任务实例、实际机器人状态及有效候选上轻量检查位置各轴、名义运输/站内/总时长、剩余时间、WAIT 与四种余量的分布。建议观察 min/max、median、分位数和长尾，排除 padding/未查询/缺测零；真实有效零值纳入。时间尺度可参考典型完整名义作业耗时，例如取中位数附近易解释的常量，10/20/30 s 只是示例。由预期训练域的物理覆盖与输入相对幅度确定，不为每个测试场景单独调尺度，不使用测试表现反向选定。无需为选尺度额外训练大量模型。

$L_{ref},G_{ref},T_{ref}$、场景原点约定、Horizon、数据类型、字段顺序及有效性规则属于 Observation/模型合同，随配置和 checkpoint 保存。用于同一 checkpoint 的尺度固定；不同场景中心可以不同，但选取规则一致。具体数值待确认，不新增工程硬性准入或训练外的优化门控。

### 7.4 HARL LayerNorm

第一版为固定物理尺度投影 + 原 HARL 输入 LayerNorm；保持原 MLP 隐藏层归一化、ValueNorm 及其它既有 HAPPO 设置，不将输入 LayerNorm 与逐特征 running mean/std 混淆。

LayerNorm 在单条展平输入上计算统计，padding 和特征宽度会改变均值/方差，零填充在 LayerNorm 之后可能非零。实体有效位只能显式提供存在信息，不能使原 LayerNorm 自动忽略 padding。当前不实施 masked LayerNorm、在线均值方差估计或额外网络。若后续有证据表明 padding/LayerNorm 影响学习，可优先比较已有 `use_feature_normalization` 配置开关；不是预先要求的额外实验。

## 8. 统一字段合同与有效性

### 8.1 团队公共状态 C（Actor/Critic 共用）

以下为 **vNext 初版 schema 候选**。字段名为逻辑设计名，非已存在源码变量名。形状按容量轴给出，offset 采用从 0 开始、左闭右开的区间；M10/N300、7 维 phase 方案。展平按表中顺序，块内 row-major（末轴最快）；实际域先构造真实事实再映射容量，不以虚构实体填补 Authority。

| 逻辑字段 | 容量形状 | 宽度 | 公共块 offset | 来源 / 更新 |
|---|---:|---:|---|---|
| `robot_physical_state` | M×12 | 120 | [0,120) | 同拍实测 Base xyz, yaw sin/cos, Scanner xyz, qw/qx/qy/qz；每 D12。 |
| `robot_lifecycle` | M×4 | 40 | [120,160) | P2 Robot 四态，§2.2 顺序；每 D12。 |
| `robot_ready` | M | 10 | [160,170) | 权威执行就绪位；每 D12。 |
| `execution_phase` | M×7 | 70 | [170,240) | §2.2 六正常类 + OTHER 候选；每 D12，真实 Runtime phase 投影。 |
| `remaining_time` | M×2 | 20 | [240,260) | 剩余运输、剩余站内；每 D12。 |
| `remaining_time_valid` | M×2 | 20 | [260,280) | 对应两个独立有效位。 |
| `current_wait_duration` | M | 10 | [280,290) | 当前连续路线 WAIT 秒；每 D12。 |
| `reserved_station` | M×3 | 30 | [290,320) | 已承诺 Station x/y、reservation-valid；每 D12。 |
| `candidate_counts` | M×2 | 20 | [320,340) | 基础/合法新任务数占比；每 OPEN，与 I2 同拍。 |
| `robot_valid` | M | 10 | [340,350) | 实际实体映射；实例内固定。 |
| `task_pose` | N×7 | 2100 | [350,2450) | Viewpoint xyz、qw/qx/qy/qz；实例内固定。 |
| `task_lifecycle` | N×6 | 1800 | [2450,4250) | P2 Task 六态，§2.2 顺序；每 D12。 |
| `task_owner` | N×(M+1) | 3300 | [4250,7550) | one-hot，机器人容量槽 + 最后一列 UNOWNED；每 D12。 |
| `task_valid` | N | 300 | [7550,7850) | 实际任务存在位；实例内固定。 |
| `static_feasibility` | M×N | 3000 | [7850,10850) | P 矩阵，实例静态主方案注册；固定。 |
| `failed_pair` | M×N | 3000 | [10850,13850) | F 矩阵，权威已确认失败；每 D12。 |
| `start_disk` | M×(M−1) | 90 | [13850,13940) | 对每个 i 按容量槽升序排除自身 k；每 D12，实际几何复用。 |
| `episode_progress` | 1 | 1 | [13940,13941) | 当前实际业务进度；每 D12。 |
| **合计** | | **13,941** | **[0,13941)** | |

静态任务与 Pair 数据可在实例内缓存归一化结果，动态字段同拍更新；不要求每 D12 重复昂贵的静态数据准备。`candidate_counts` 只表示当拍新任务分配机会；Critic 末边界也必须按同一语义派生，不能用 forced 继续的动作数替代。上述顺序和 offset 是本文件提出的可复核 schema 初稿，尚未修改生产 schema。

### 8.2 Actor 本机关系 X_i

对每个容量任务槽 j 提供一行10个通道，按以下顺序展平为 N×10。本机静态 Station 行对应当前 Actor 的真实机器人槽，即使任务当前不可选也保留有主方案的静态坐标；其余动态通道仅在合法新候选域内有意义。

| 列 | 逻辑字段 | 含义 / 有效域 |
|---:|---|---|
| 0–1 | `station_x, station_y` | 归一化本机 Pair Station xy；实体存在且 P=1。 |
| 2–3 | `nominal_transport, nominal_service` | 两个归一化名义时间；当前 legal 且各自估计有效。 |
| 4–5 | `nominal_transport_valid, nominal_service_valid` | 两个独立时间有效位。 |
| 6 | `actual_aabb_min` | 当前合法候选，至少一真实同伴且几何有定义。 |
| 7 | `reserved_aabb_min` | 当前合法候选，至少一其他同伴有有效预留。 |
| 8 | `goal_disk_min` | 当前合法候选，至少一真实同伴且圆盘有定义。 |
| 9 | `legal_new_task` | 当拍合法新任务位，0/1；不含 NO_CLAIM。 |

宽度 $10N=3000$。NO_CLAIM 没有虚构 Station 或目标代价行。Actor 额外保留 M 维自身身份 one-hot，与团队有序槽对应（独立 Actor 的身份也用于状态关联）。

### 8.3 紧凑 Critic 专属静态 Pair Station

`all_pair_station_xy` 形状 M×N×2，行序同 P/F，宽度 2MN=6000。对实际注册主方案的所有 Pair 保留归一化 xy，无主方案填零。不受 Ready/owner/完成/当拍合法性影响。Critic 不直接读取全队动态候选时间、合法任务位矩阵和三项目标余量；通过公共候选数及执行上下文估计团队价值。这是有意的信息压缩，不保证价值充分性。完整 Critic 或部分详细候选输入仅是未来对照候选，不并行实现多种生产方案。

### 8.4 有效性与缺失值

采用有限 float32、无效连续值填零、独立语义有效位/适用域。不得先对缺失的 WORLD 零值减场景原点再把非零结果当有效位置；只对有效物理数据做归一化，最后无效填零。下表为初版因子化规则，避免为每项余量重复建立大矩阵。

| 情况 | 是否有效及编码 |
|---|---|
| Padding 机器人/任务 | 对应 valid=0，数值和 one-hot 全零；不存在的机器人不成为 peer、执行者或 owner，不产生 Actor 决策。 |
| 真实但不可用机器人 | robot_valid=1，P2 UNAVAILABLE，真实可取得的物理占位仍参与空间关系，不当作 padding。 |
| 真实已完成任务 | task_valid=1、COMPLETED、UNOWNED；任务位姿和静态 Pair 不消失；动态合法性/候选值为零。 |
| 真实未拥有任务 | owner 的 UNOWNED 列=1，与 padding owner 全零区别。 |
| 静态 Pair 不存在 | P=0，Station 与动态候选特征无效。 |
| 有 Pair 但当前不合法或不可查询 | Station 静态有效，legal=0，动态时间有效位0，动态目标余量无效；不虚构代价或未来值。 |
| 合法候选，但某时间无法估计 | 相应时间有效位0且数值0；另一通道可仍有效；不改变合法性。 |
| 实际 Ready 的零剩余时间 | 时间有效位1且值0；未知剩余为有效位0且值0。 |
| 无预留 | reservation-valid=0，xy 填零。 |
| 候选 Actual/Goal 无同伴 | legal=1 仍可能无同伴；由真实机器人有效位推导适用集合为空；gap填零且无效。 |
| 候选 Reserved 无其他同伴预留 | 由其他机器人 reservation-valid 推导空集合；gap填零且无效。 |
| Start disk | i、k均真实存在且 i≠k 时按正常同拍几何合同有值；不存在的 peer 填零，自身槽不建立。 |
| 真实零间隙 | 对应适用域成立时零为有效几何边界。 |
| 非 WAIT | 当前连续 WAIT 值0；WAIT 刚开始也可为0，靠 phase 区分。 |

三种目标余量的因子化有效域为：`legal_new_task AND any_real_peer`（Actual/Goal），`legal_new_task AND any_other_valid_reservation`（Reserved），并要求既有正常同拍物理几何来源有定义。Start 有效域为实际 i、k 存在且不同。**设计前提**：现有正常数据合同可为全部所需真实 peer 提供可用的几何快照；在此条件下不需额外逐 gap valid。若原实现允许正常推进但几何缺测、查询未完成或某个 peer 只有部分输入，上述存在位不足以区分未知与真实零。须在 schema 定稿前据实际接口补充最小独立有效性（优先共享 row/peer 位，必要时逐通道），不能默默填零并标为有效，不能擅自将缺测变成新 Mask/终止条件。沿用现有执行数据异常处理。本文件的准确维度对应此正常来源前提及未扩展 gap-valid 的初版。

## 9. Actor/Critic 组织与准确维度

$$o_i=[e_i^{id},C,\operatorname{vec}(X_i)],\qquad s^V=[C,\operatorname{vec}(S^{all}_{xy})].$$

```mermaid
flowchart TD
    A[同拍 Authority / 真实反馈 / 执行上下文] --> C[团队公共状态 C]
    B[任务实例 / 静态 Pair] --> C
    B --> X[本机候选关系 X_i]
    A --> X
    E[已有空间检查与名义代价] --> X
    B --> S[全队静态 Pair Station]
    C --> P[Actor i]
    X --> P
    I[自身身份] --> P
    P --> M[独立外部 Action Mask / DVM]
    M --> O[Proposal]
    O --> R[Resolver]
    R --> F[Effective Assignment / 真实执行]
    C --> V[Centralized Critic]
    S --> V
```

Actor 读取全队公共事实，但仅有本机详细候选时间与目标空间关系；不是严格局部观测。Critic 为单一 EP 团队值，不为每个机器人额外训练一个 Critic。现有10个容量独立 Actor、两层256隐藏单元、ReLU、非 recurrent、每个 Actor 301 个输出（N 个任务 + NO_CLAIM）保持不变。容量形状不是任意规模泛化；实际 M3/N50 的 padding Actor 不代表额外7台真实机器人，也不表示这些独立 Actor 已学到跨规模行为。

### 9.1 容量公式（七维 phase）

每机非 Start 公共字段合计35；每任务自身字段及 owner 为 $15+M$；P/F 为 $2MN$：

$$D_C=35M+15N+3MN+M(M-1)+1.$$
$$D_A=D_C+M+10N,\qquad D_V=D_C+2MN.$$

| 规模 | 公共块 | Actor 单行 | Critic 单团队行 |
|---|---:|---:|---:|
| 3/50（假设容量也为3/50的同合同逻辑尺寸） | 1,312 | 1,815 | 1,612 |
| 10/300（实际采用的模型容量） | 13,941 | 16,951 | 19,941 |

M3/N50 的真实实验在10/300容量网络中仍输入16,951/19,941，而非上表第一行宽度。六维 phase 变体仅将公共块、Actor 与 Critic 各减 M；其它合同不变。若需额外有效位应重新核算。Actor 最终容量 offset：自身身份 [0,10)，C [10,13951)，X_i [13951,16951)。Critic：C [0,13941)，全队静态 Station [13941,19941)。

### 9.2 与原版比较

| 指标 | 原版 M10/N300 | vNext 候选（7 phase） |
|---|---:|---:|
| Actor 单行 | 19,751 | 16,951（−2,800） |
| Critic 单行 | 19,741 | 19,941（+200） |
| 总模型参数 | 57,562,377（已有报告） | 50,389,977（理论推算） |
| 输出动作数/Actor | 301 | 301 |

参数推算以原模型参数量为基准，保持原有10 Actor +1 Critic、首隐藏层256及输入 LayerNorm 的两个可训练参数/输入维；因此变化为 $(256+2)[10(-2800)+200]=-7,172,400$，约−12.46%。这是结构估计，不是实际构建、显存/吞吐或学习收益验收。紧凑 Critic 不具备全候选动态细节，也可能出现状态混叠；未来需要根据实际价值估计和策略表现再判断。

### 9.3 原字段迁移清单

| 原字段 | 处置 | 范围 |
|---|---|---|
| 自身身份、Base、Scanner 位姿 | 保留 | 统一参考位置；原姿态表达。 |
| arm reach、near/far clip、FOV cos | 移出网络 | 同构固定能力；保留执行配置和身份，未来异构另议。 |
| Robot lifecycle / robot_available | 保留四态，删冗余 available | 新增独立 Ready，非 UNAVAILABLE 不等于 Ready。 |
| Task pose/lifecycle/ownership | 保留 | 同一局部映射与 UNOWNED 列。 |
| `current_robot_owned_task` | 移出网络 | 唯一所有权下可从 owner 表无损恢复；执行接口不因此删除。 |
| Static feasibility / failed-pair | 保留 | 不用预测缺失替代 Pair 事实。 |
| `geometric_pair_ranking_cost`（Scanner 距离） | 新网络输入中替换 | 新名义运输/站内时间仅本机候选；原 Nearest、Resolver 距离排序及其他消费者不改。 |
| `robot_workload` | 移出网络 | 保留历史数据用于专门实验分析。 |
| Episode progress / validity | 保留 | 原业务 Horizon 与 actual 语义。 |
| 新增 | Ready、phase、动态剩余、WAIT、预留、候选数、Station、名义时间/有效位、目标余量、本机合法位、全队 Start | 见上述 schema。 |

## 10. 学习、终端与 checkpoint 一致性

### 10.1 不改变优化方法及 Reward 主合同

保留原团队奖励：

$$r_t=\Delta N_{complete,t}-0.004\,\Delta t_{business,t}.$$

一个完整正常 D12 的时间代价为0.0004，单项 C 时为 +0.9996；同槽多项 C 按实际权威增量。收臂尾段仅计已真实消耗的时间；不为 Ready、占有、等待解除或名义进度发额外奖励。不新增显式负载公平、空间惩罚、人工风险或等待惩罚项。该折扣团队回报并不严格等价于 makespan 最小化；固定 Horizon 下时间项及折扣的实际作用须通过正式实验讨论，不在本 Observation 专项改变 Reward。

学习动作仍为 Actor 实际采样的合法 Proposal（含真实采样 NO_CLAIM），保存其行为概率和当拍原 mask。Resolver 失败者的 effective assignment 不可替换原 Proposal 成为策略学习动作。DVM=0 行无新 Actor 样本；Critic 对每个完整团队 D12 采样，包含全队 forced continuation 和无主收臂尾段。真实执行的有效分配/完成由 Authority/Resolver/Runtime 记录，不由网络估计值决定。

### 10.2 Successor / terminal projection

常规样本读取当槽起始 OPEN；正常非终止 rollout 尾端使用下一 OPEN 的 Critic 值。成功/其他真正终止按既有 terminal bootstrap 语义；TIME_LIMIT 使用旧 Episode 末边界的 Critic 投影，保留截断 bootstrap 并切断跨 Episode GAE。新增公共状态（尤其 pending retraction、Ready、phase、reservation、剩余时间、WAIT、候选数量及 Start）必须在旧场景和旧身份退役/重建前同拍可取，沿用相同坐标原点、Pair 表、validity 和归一化；不得借用新 Episode 的数据。

最后 C 时待收臂的存在须与 Authority 的成功判断一致。需统一现有 `will_finish`、`stopped_horizon`、execution report 的 `physical_terminated`、独立终止校验、sidecar、ACK/retire 与 reset 消费者。不能通过只推迟 reset 来模拟新终止语义。跨 K256 的正常收臂与其他执行一样按完整 D12 收集。

### 10.3 模型及实验版本管理

vNext 使用新 schema/语义版本和相应配置、checkpoint；保留 U8 与旧实验，不直接迁移其网络权重作为新版可比续训。新版初始正式模型从头训练为当前研究建议。即使张量宽度碰巧相同，Ready、动作机会与终止定义也改变了决策过程，不能据 shape-compatible 声称旧权重可无损复用。原 checkpoint 发布、优化器/ValueNorm、episode active 与 strict boundary 的真实合同保持；若恢复策略从新 Episode 开始，不把未完成尾段当作可从旧优化 checkpoint 自动续接的物理状态。

## 11. 后续实现依赖与验证计划（研究级，不是 Codex 实施指令）

应优先利用已有代码/测试、S3–S5 真实证据和 S1/S2/S3 源码调查，而不是重新设计执行系统。以下为依赖关系和可验证研究问题，不规定每一步都要新增专项开发、硬门控或单独 Native 长跑。

| 依赖/工作面 | 需要确认的实际语义 |
|---|---|
| 主动收臂 + Ready + 终止 | 旧 receipt/Pairs 与当前写权分离；C 与尾段 pending/Ready、正常无主运动的 D12 边界、旧 idle hold 证明、相机 OFF、空间占位与终止同步。原 WAIT/no-progress 与 `after_departure`/egress 交接仍能正确处理健康收臂及其真实完成证据。 |
| 名义时间 | 已有静态路径能力与缓存的真实可复用性、时间律及 Arm reference 的边界细节；不重复编译全部候选包；缺测不改变合法性。 |
| 剩余时间/Phase | 复用已准入路线和实际已确认进度、定位/测量/收臂阶段事件；执行子状态映射、估计独立有效位及 WAIT 时钟。 |
| 空间信息 | 原 AABB 比较中间量复用，与原布尔 blocked/reasons 一致；圆盘每 peer 每快照复用；全队 Start 的成本和正常输入覆盖；绑定退役不抹去真实占位。 |
| 投影/训练接口 | OPEN/I1/I2 同拍、actual-to-capacity 与本机切片、单团队 Critic、forced 行、历史行为概率、terminal sidecar、checkpoint/schema 一致性。 |
| 归一化 | 固定场景中心来源、各轴相同参考尺度、训练域有效值统计；固定数值保存与重载一致。 |

建议验证层级：先复用小规模离线/CPU 合同测试（索引、维度、合法集合、有效性、几何/时间数值、旧/新边界）；再以少量 M2/N4 等已有回归案例验证主动收臂、真实 Ready、失败释放和终止语义；最后在正式 M3/N50 中验证代表性 Native 执行及真实 on-policy 学习。M2/N4 不是最终研究规模，M10/N300 容量不是已完成 Native 验收的规模。具体实施顺序、工作划分和是否需新实验由后续源码评估及用户确认决定。

建议关注的现有源码入口（S1/S2 报告定位，未在本文件独立确认改后接口）：`assignment_lifecycle_transaction_runtime.py`、`assignment_initial_claim_runtime.py`、`assignment_cr12_execution_adapter.py`、`assignment_event_policy_evidence.py`、`assignment_event_policy_decision.py`、`assignment_event_proposal_adapter.py`、`assignment_event_profile_schema_contract_v2.py`、`assignment_bounded_policy_representation.py`、`assignment_event_terminal_critic_sidecar.py`、`assignment_bounded_policy_returns.py`、`assignment_bounded_policy_history.py`、`assignment_bounded_policy_checkpoint.py`；执行侧 `_cr12_multi_robot_bridge.py`、`_cr12_multi_robot_runtime.py`、`_cr12_multi_robot_control.py`、`_cr12_spatial_allocation.py`、`_cr12_point_to_point.py`、`_cr12_route_admission.py` 与正式 bounded training 入口。沿用现有合同和测试，不为每个风险另加一套准入规则。

## 12. 论文实验与负载分析的定位

核心结果以扫描任务完成率、$T_{scan}$、$T_{cycle}$ 和固定评价窗的 Coverage AUC 表达。固定窗 $W$ 的覆盖积分可按真实 C 时间戳计算：

$$\mathrm{AUC}(W)=\frac{1}{nW}\sum_{j:\,C\;observed\;by\;W}\max(0,W-t_j^C).$$

固定窗、Horizon、真终止和行政截止分别记录；成功早于共同评价窗时按最终覆盖延续，未完成与删失如实标识。不同方法使用共同业务时钟、相同任务实例及明确一致的终止/收臂条件。旧 R16/U8 使用旧流程，不能直接与 vNext 的完整作业周期作无条件效率归因。

专门设置 Robot Resource Utilization and Workload Analysis，记录逐机完成数、累计实际工作阶段时长、路线 WAIT 时长、空闲时长、实际运输距离、必要时同定义的累计名义作业量。工作阶段占用不等于持续有效进展，失败或未完成作业消耗应在资源统计中保留；区分等待与空闲，说明统计窗口和分母。可采用分布、利用率、CV/Jain 等辅助指标，但不以更均衡自动判定策略更优。历史工作负载不进入 Actor/Critic 或 Reward。

正式研究应在统一新执行合同下比较已有 Nearest/其它可用基线和学习策略；针对有效信息、空间关系、时间估计及生命周期机制选择必要的消融。若比较旧与新 Observation，需避免将主动收臂时序、终止、策略表示及 Resolver 改动混在一起归因。保留多 seed、多任务实例和不同固定规模的研究目标，不承诺本轮为每个候选字段分别训练 Native 模型。资源记录优先沿用 Lightweight，完整验收按需 Full。

## 13. 决策状态与待定事项

| 状态 | 内容 |
|---|---|
| **已确认研究决定** | 同构当前域；完整作业周期；C 与 Ready 解耦且 Authority 级就绪；MEASUREMENT/RETRACTION 分开；终点为扫描完成及必要收臂完成；名义时间双通道；动态剩余双通道及当前 WAIT；工作负载仅实验；三种目标余量 min、不显式同伴 ID；全队方向性 Start；Actor 公共+本机候选；紧凑 Critic；固定工作场景中心及 WORLD 轴；同一位置尺度、原姿态表达；固定物理尺度 + HARL LayerNorm；不增加空间/公平性硬约束。 |
| **本文件整合的 schema 初稿** | 字段逻辑命名及顺序、七维 phase（OTHER 预留）、候选静态 Station 行与动态合法域分开、两种时间各自有效位、因子化几何有效域、M10/N300 精确宽度及参数推算。供共同审阅，未冻结生产接口。 |
| **待核对/确定** | 固定场景中心具体来源；OTHER 是否需要及真实 phase 映射；时间律实际边界项、参考消费索引、测量/稳定开销来源；几何缺测是否需要补充有效位；$L_{ref},G_{ref},T_{ref}$ 最终值；末边界所有新增字段的可取得性。 |
| **待实验验证的假设** | 新时序是否改善候选空间信息时效性；名义时间的排序与数值质量；min+全队位置是否足以支撑空间决策；全队 Start 的额外成本/收益；紧凑 Critic 价值估计是否充分；LayerNorm/Padding 对训练的影响；vNext 学习、效率及固定规模扩展表现。 |
| **不在本阶段实施** | 完整逐同伴目标矩阵、显式路径关系特征、未来候选互斥评分/行为预测、复杂世界模型、可变基数策略、独立公平奖励、通用新故障恢复、底层规划器重构。 |

本文件形成后，先由 GPT 与用户共同审阅整体方法和字段合同，再决定是否交由 Codex 作统一实现规划。现阶段不修改生产源码、运行 Native、加载/续训 U8、改 Reward/控制参数或 Git 状态。所有额外门控和约束仍遵循净增量控制；发现风险优先复用现有机制、修复根因或进行非阻断诊断。研究结论的依据为前述报告与已达成共识，未将离线派生或预测假设表述为新版实际性能。
