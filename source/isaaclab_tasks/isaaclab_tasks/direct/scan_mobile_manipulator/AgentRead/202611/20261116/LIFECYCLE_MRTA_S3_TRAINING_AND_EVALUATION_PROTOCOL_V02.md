# Lifecycle-aware Dynamic MRTA — RA-L Paper 1
# S3 Training & Evaluation Protocol v0.2

日期：2026-11-16，Asia/Shanghai。研究对象：Lifecycle-aware Dynamic Multi-Robot Task Allocation。本文件先于本轮详细实现差异审计保存，研究语义来自本轮已授权的九项协议；不以现有代码行为反向定义论文方法。

**S3_PROTOCOL_V0.2**  
**RESEARCH_SEMANTICS_APPROVED_FOR_GAP_AUDIT**  
**IMPLEMENTATION_NOT_YET_VERIFIED**

上述状态表示主要研究语义已获准用作差异审计基准，不表示全部参数已定稿、代码符合协议或已获准训练。本轮只编写协议、只读审计和最小导航；实施须在独立审查后另行授权。

## 1. 起点、证据和适用范围

仓库 `E:\Project\IsaacLab_HARL`，起点 `main@5673f6cbcf5239cf16212b97885dec3b6b763bf8`。S1已由用户手动提交；S2分析脚本、报告及导航仍在工作树，原样保留。遵守 [AgentRead规范](../../AGENTS.md) 的约束必要性原则：诊断指标不自动变成硬门槛，历史合同不自动迁移为新研究要求。

前置材料：[S1归档](../20261115/CR12_SHARED_HAPPO_ABC_STAGE_CLOSURE_REPORT.md)、[B原生学习闭环](../20261115/CR12_SHARED_HAPPO_CPU_LIFECYCLE_AND_B_NATIVE_REPORT.md)、[C冻结部署](../20261115/CR12_SHARED_HAPPO_FROZEN_W1_NATIVE_DEPLOYMENT_REPORT.md)、[S2离线诊断](../20261115/CR12_SHARED_HAPPO_W1_NO_CLAIM_OFFLINE_DIAGNOSIS_REPORT.md)。这些是历史证据，不是本轮重新运行的结果。

- B：4/4任务、878个完整D12、7条有效Actor行、一次reviewed HAPPO更新。证明最小学习闭环，不证明正式训练有效或收敛。
- C：冻结W1确定性部署，3/4任务、1715个D12、1417次active NO_CLAIM，Horizon截断；资源关闭FAIL、物理停止未确认等历史标签保留。
- S2：同状态离线查询确认1334条二候选状态W0/W1都偏NO_CLAIM，W1扩大margin；不能推导两模型原生性能差异或Reward根因。

Paper 1先允许每个固定机器人数M、任务数N分别训练checkpoint；不宣称可变基数泛化。现有E1/M2/N4、145维Actor、143维Critic、5动作及H=1715只是既有配置。生产Authority、Resolver、canonical collection、HARL HAPPO、Camera/Controller优先复用，不要求全面重写。

## 2. 协议①：Episode、动态pair failure与真正终止

一个Episode是一个给定扫描任务实例，包括任务集合、机器人数量/能力/初始状态、静态robot-task可行关系、路径/任务成本、执行条件以及lifecycle和动态失败过程。正常训练实例在初始条件下应理论可完成；已知初始永久不可行实例仅用于另列的异常实验，不能混入正常任务性能统计而不说明。

Paper 1假设全部机器人始终可用。busy/EXECUTING不等于机器人故障；机器人故障、失联、可用性恢复不作为本篇研究维度。保留既有故障相关代码不等于需要新增这些实验。

动态失败语义为：静态可行pair → 合法Claim → 实际EXECUTING → 执行失败、无有效进展或条件不满足的真实证据 → Authority Release → 记录failed pair → 允许其他可行机器人重分配。单个pair失败不等于整个task失败。

failed-pair默认作用域是当前Episode：同一pair在该Episode余下时间不重复选择，下个Episode清除。若已有基于真实上下文变化及证据的恢复机制，允许经明确恢复规则重新开放；不能无证据自动重试。审计必须追踪写入事件、Episode身份、mask消费、reset和reopen，而不只检查是否有名为failed_pair的字段。

| 结果 | 必要语义 | terminated | truncated |
|---|---|---|---|
| SUCCESS | 所有required tasks经Authority有效Complete | true | false |
| UNRECOVERABLE_FAILURE | 至少一个未完成required task的所有静态可行pair均有本Episode已确认失败证据，且没有允许的恢复、重新开放或重分配途径 | true | false |
| HORIZON_TRUNCATED | 人工预算用尽，未成功且未证实不可恢复 | false | true |

Claim、Actor输出、图像文件存在均不是Complete。无owner、NO_CLAIM、连续没有新Claim、一个pair失败、其他机器人忙、瞬时空mask均不能单独证明不可恢复。不得为了证明不可恢复，主动增加逐个机器人穷尽任务的实验流程。若正常执行得到的证据不足，就继续到Horizon；证据规则尚未确定的部分明确列为研究决定，不加等待阈值或NO_CLAIM硬终止。

## 3. 协议②：Horizon采用方案B——人工预算

Horizon是训练/评估人工最大预算，不是物理deadline，也不将论文目标改为deadline得分。预算用尽时未完成、不可恢复未证实的合法轨迹必须保留并按截断学习，不丢弃，不伪造Complete，不用H作为失败episode的完成makespan。

现有H=1715个D12仅适用于当前固定E1/M2/N4配置；其他M/N的H生成规则待决定。不同方法在同一比较中使用相同预算、时间单位和截断语义。业务时间、D12计数、physics tick、墙钟时间分别记录，不互相代替。

## 4. 协议③：Return/GAE与bootstrap

复用现有HAPPO/GAE，明确区分bootstrap许可b与trace连续性c：

`δ_t = r_t + γ b_t V(s_actual_next) - V(s_t)`  
`A_t = δ_t + γ λ c_t A_(t+1)`，`return_t = A_t + V(s_t)`。

| 边界 | b | c | next value来源 |
|---|---:|---:|---|
| 普通完整D12，下一行属于同一连续rollout段 | 1 | 1 | 实际下一状态 |
| 全部任务完成的真终止 | 0 | 0 | 不bootstrap |
| 已证明不可恢复的真终止 | 0 | 0 | 不bootstrap |
| 人工Horizon截断 | 1 | 0 | reset前实际末状态，不是新Episode初态 |
| 固定K rollout末端，Episode继续 | 1 | 0 | 实际下一状态；当前batch的trace在此结束 |

必须在清除owner、binding、任务进展或reset之前取得Horizon末状态及其价值。保存terminated/truncated、原因、pre-reset观测/价值与Episode边界；autoreset后的新Episode观测不能替换末状态。rollout末端不生成Episode终止。一个buffer含多个Episode时，GAE在每个Episode边界停止，即使下一行已经是新Episode。

`proper_time_limits=True`、某个bad_mask或通用公式存在均不足以证明接线正确；审计要追到实际collector → critic storage → terminal sidecar → return入口，验证最后一个D12的Reward和next state确实入库。本轮不修改数学实现。

## 5. 协议④：固定K个完整D12 rollout，采用方案A

K按完整业务D12计，不按physics tick或有效DVM条数计。K的最终数值未确定，不默认采用128/256或历史实验常量。

Episode可以跨rollout；rollout可以包含多个Episode。Episode提前完成后reset并继续收集，填满剩余完整D12槽；GAE不跨Episode传播，不用partial D12补齐。达到rollout边界时保持owner、Claim/Binding、当前task、执行进度、Camera/session状态；一次更新结束后忙碌机器人继续实际执行，不为batch切割强制Release、回零或重新Claim。

采用on-policy数据：更新使用与采集时行为策略对应的raw proposal、behavior logprob和historical action mask；effective resolved action仅作为执行/诊断信息，不能替换Actor学习的raw action。每行还需DVM、critic observation、Reward、next observation、termination/truncation、Episode identity及必要策略版本。样本不得跨更新被重复消费或漏记。

固定K控制采样预算，DVM控制Actor样本资格，两者独立。现有一次完整episode的completed-prefix机制可以作为历史集成能力，但不直接等价于固定K连续训练。

## 6. 协议⑤：DVM、合法NO_CLAIM及零样本Actor

仅真实`decision_valid_mask=true`行参与Actor loss。合法决策窗口中选择NO_CLAIM是有效策略样本，必须保留；forced Continue/forced NO-OP不是Actor选择，不人为制造logprob或训练样本。所有完整D12仍进入Critic/Reward/Return及lifecycle记录。

每次update至少记录每个Actor的有效DVM数量、active NO_CLAIM数、新task proposal数、forced Continue数、forced NO-OP数、有效样本比例、样本来自哪些Episode/lifecycle窗口、实际Actor optimizer step数、Critic使用槽数。B的878 D12只有7条有效选择，C却有大量active NO_CLAIM；这些分布不能用总时长替代，也不能把重复D12视为独立Episode。

某Actor在整个rollout中零DVM时，不伪造动作、不用forced行补样本，也不设最低样本数门槛。需核实Actor skip、HAPPO顺序factor、其他Actor更新、Critic更新、空batch/归一化、进度计数的既有处理，再决定最小接线方式。具体零样本实现属于待确认项，不由本协议擅自指定通用HARL补丁。

## 7. 协议⑥：Reward v1保持

共享Reward：`r = ΔN_complete - 0.004 × Δτ_seconds`。

`ΔN_complete`只计算Authority首次有效完成的任务，每个任务每Episode仅奖励一次。`Δτ_seconds`使用该完整D12实际业务时间；合法等待、NO_CLAIM和执行继续产生时间成本。0.004是初始已验证系数，不宣称最优。

不增加pair failure、Release、reassignment、NO_CLAIM额外奖惩；不奖励更早将Episode判为失败。工作量均衡作为独立评估指标，不加入本轮Reward。审计覆盖跨Episode计数reset、重复Complete、Horizon最后一个slot、rollout交界遗漏/重复、是否混入额外事件奖励。提前不可恢复终止会缩短累计时间成本，这是需分析的目标风险，不授权新增失败惩罚。

## 8. 协议⑦：多Episode训练与两类checkpoint

正式训练采用连续多Episode、固定K rollout，持续优化Actors、Critic，并连续保存/恢复ValueNorm、优化器、学习率调度、实际使用的RNG和训练进度。现有W0/W1仅Actor快照，可供冻结部署；不称为完整续训checkpoint。

完整优化状态至少包含：所有Actors/Critic、各optimizer、ValueNorm、LR schedule、实际使用的全部RNG状态、update/Episode/sample计数、必要HAPPO状态、配置/schema/model/code身份。复用Phase B checkpoint能力；审计atomic save、strict reload、采样/更新边界、已用/未用数据与恢复进度，不另造完整系统。

| 类型 | 保存条件 | 保存后原进程 | 中断恢复 |
|---|---|---|---|
| 严格边界checkpoint | 完整rollout已更新且Episode已结束，无未使用partial rollout | 按正常流程开始下一Episode | 恢复完整优化状态，开始新Episode |
| 优化状态checkpoint | 完整rollout已更新，允许Episode仍在执行 | 保存本身不reset，原Episode继续 | 恢复完整优化状态，开始新Episode，并记录restart/discontinuity |

第二类不要求精确恢复旧physics、Claim/Binding或Camera/session，也不宣称未来轨迹bit-identical。中断后的新Episode不是旧Episode成功、Horizon截断或任务Complete，不补造Reward。必须保留中断事实，区分优化状态连续与物理轨迹不连续。旧单事务resume能力不能自动证明shared多Episode恢复已完成。保存频率待决定；不得为强求严格边界而隐式改变K或终止Episode。

## 9. 协议⑧：冻结评估、公平性与统计

主评估固定checkpoint、`deterministic=True`；辅助评估`deterministic=False`，从原策略真实分布采样，两类结果单独报告，不能看成功率临时切换模式。评估中Actor/Critic/ValueNorm训练更新均为零。

| 主指标 | 定义与不完整Episode处理 |
|---|---|
| 完成率 | `N_AuthorityComplete / N_required` |
| 完整任务makespan | 从业务起点到所有required tasks实际完成的业务时间；未完成为右删失，记录观察时长和终止原因，不填H为完成时间 |
| normalized coverage AUC | `(1/H) ∫_0^H C(t) dt`，C为已完成task比例；不是表面/重建覆盖率。提前成功后数学延拓C=1到H，无需继续physics |

H和t需采用一致业务时间单位。提前不可恢复终止后的AUC尾部如何处理尚未定稿，明确`NEEDS_RESEARCH_DECISION`，不能悄然填0、延续最后值或另改分母。

补充指标：travel cost、有效工作量均衡、pair failures、Release/reassignment次数及成功、ownership consistency、proposal/effective差异、冲突、duplicate Claim/Complete、active NO_CLAIM、无进展、Horizon删失。工作量需说明按实际有效执行量还是任务数计，不能由单纯占有时长替代。

HAPPO与nearest/greedy等policy比较必须匹配任务实例、机器人初态/能力、静态可行关系、成本、Authority、Resolver、动态执行条件和H。policy baseline与lifecycle消融是不同实验轴；不能关闭安全/正确性机制使baseline天然更弱。具体baseline/ablation矩阵待研究者决定。

Episode是评估统计单位。采用多seed、多实例，优先在共同实例上做配对比较；训练、验证/模型选择、最终测试集合分离。失败、截断、等待Episode均保留，不挑选成功运行。重复D12、DVM行不是独立实验样本。每固定M/N单独checkpoint允许；种子数量、实例数量、统计检验及置信区间方法尚未确定。

## 10. 协议⑨：完整CR12原生训练与资源策略

正式训练必须使用完整CR12 native Isaac physics：articulation/PhysX、base/arm控制和反馈、Authority/Resolver/Claim/Binding、必要task Camera与有效RGBA、真实Complete及Reward。不能以synthetic duration或CPU简化执行模型替代正式训练数据。CPU/synthetic可用于数学、接口、状态、checkpoint单元验证和离线分析。

本地阶段用于开发、CPU检查以及未来经授权的必要短native与最小多Episode确认；协议/入口稳定后再讨论云端长训练。云硬件根据实测吞吐、CPU/GPU利用、显存、Camera开销、并行度和预算决定，本轮不指定实例、不迁移、不运行性能实验。B/C墙钟结果含调试/监督/关闭开销，不作为云训练吞吐预测。

正式训练要求`headless=True`、无实时GUI、默认不录视频；必须保留task Camera的RGBA及其物理/控制/lifecycle/Reward依赖。关闭viewport不是关闭任务相机。应审计一个App长期多Episode reset、跨rollout继续执行、Horizon reset与资源关闭的实际接线。

可选视频在另行冻结checkpoint的主确定性评估中录制；使用offscreen观察相机、真实时间/事件和离线编码，不参与Reward/Complete或训练选择，不要求每个训练Episode录制。训练入口的headless正确接线与可延期的性能优化/展示视频分开评估。

| 日志层级 | 最低语义与用途 |
|---|---|
| update | DVM分布、NO_CLAIM、loss/gradient、顺序factor、学习率和训练进度 |
| Episode | completion、makespan/删失、AUC、成本、lifecycle事件及终止原因 |
| 实际Actor决策 | raw/historical mask/behavior logprob、return/V/advantage、必要factor、Episode及policy身份，支持解释学习信号 |
| checkpoint | 完整优化状态、保存类型、版本/进度身份、恢复与restart记录 |
| 定向native诊断 | 必要physics反馈、Camera/raw、关闭证据；不要求所有训练永久保存全量高频raw |

降低日志成本不能删除判断数据正确性所需的证据；无需为每个可选诊断增加新的执行门控。

## 11. OPEN_DECISIONS

主要语义已确认，以下数值或细化规则仍开放；发现现有候选常量不等于获批最终值。

| ID | 待决定事项 | 当前边界 |
|---|---|---|
| OD01 | 固定K具体值及候选评估方法 | 单位已定为完整D12，不是DVM数 |
| OD02 | 其他固定M/N的H及匹配预算规则 | E1/M2/N4现有1715不推广 |
| OD03 | UNRECOVERABLE_FAILURE确切证据谓词/数据结构 | 所有静态可行pair确认失败且无允许恢复；禁止主动穷尽尝试 |
| OD04 | 允许failed-pair重新开放的上下文与证据 | 默认Episode内禁用，下Episode reset |
| OD05 | 零DVM Actor的具体skip/factor/归一化/计数接线 | 不造样本、不设最低样本数门槛；先审计已有机制 |
| OD06 | 两类checkpoint保存频率与恢复记录细节 | 保存不触发活动Episode reset |
| OD07 | 正式训练超参数、LR schedule及模型选择 | 当前profile为候选，不宣称最优 |
| OD08 | train/validation/test实例、seed数量及统计方案 | Episode单位，避免行级伪重复 |
| OD09 | policy baseline与lifecycle ablation矩阵 | 共同安全/Authority语义，不人为削弱baseline |
| OD10 | 云硬件、吞吐预算及并行方案 | 先有完整native测量，不以调试墙钟外推 |
| OD11 | headless与offscreen Camera实际接线/日志预算 | 正式训练headless、task Camera必须保留；视频可延期 |
| OD12 | 提前不可恢复Episode的AUC尾部规则 | NEEDS_RESEARCH_DECISION，不默认填充 |
| OD13 | 有效工作量均衡的归一化和单位 | 仅评估指标，不增Reward项 |
| OD14 | 提前失败减少累计时间成本的目标影响 | 先报告/分析，不新增失败奖励或惩罚 |

## 12. 审计规则与停止边界

详细审计以本次已保存协议为基准，逐项列实际入口、函数/行号、当前行为、证据层级、差异与优先级。分类使用：`SUPPORTED_AND_RUNTIME_EVIDENCED`、`SUPPORTED_CPU_ONLY`、`IMPLEMENTED_NOT_VERIFIED`、`PARTIALLY_IMPLEMENTED`、`MISSING`、`CONFLICT`、`INSUFFICIENT_EVIDENCE`、`NEEDS_RESEARCH_DECISION`。源码存在不等于接线、更不等于native验证通过；历史测试不冒充本轮结果。

P0表示数据/学习目标正确性；P1正式连续训练能力；P2公平评估/可复现统计；P3可延期的性能、展示与工程优化。这些是设计审查排序，不是新增运行门控。正式headless的必要Camera接线若影响正确性，应按实际影响提升优先级，而非一律推迟。

完成两份文档和最小导航后，停止并等待GPT独立审查及用户后续授权。不实施固定K、跨Episode buffer、failed-pair、checkpoint、headless或视频；不修改算法、Reward、Observation维度、mask或Camera成功条件；不启动App、训练更新、B/C复跑或正式实验；不Git暂存/提交/push，不改历史报告和模型归档。
