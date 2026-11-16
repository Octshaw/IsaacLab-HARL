# Lifecycle-aware Dynamic MRTA — RA-L Paper 1
# S3-C0-R：Bounded-capacity Independent HAPPO 修订 v0.3

日期：2026-11-16，Asia/Shanghai。研究协议修订、容量接口设计及针对性源码/数学审计；未实施生产代码或运行实验。

**S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_V03_DOCUMENTED**  
**S3_C0_BOUNDED_CAPACITY_DELTA_DESIGN_COMPLETE**  
**AWAITING_GPT_REVIEW**

第一篇论文现在以**固定最大容量内，同一组独立HAPPO Actors、集中Critic及同一checkpoint支持不同实际M/N**为目标。原“每个实际规模分别训练独立模型”不再是正式目标。候选容量10/300尚未冻结；M3/N50仍为首个正式CR12原生目标，但不是仅训练该规模专用模型。

源码审计支持继续采用独立HAPPO进行设计：现有非DVM factor乘数为1、零样本Actor跳过、Critic独立更新，可以服务于不存在的robot slot。当前真正的断点是actual/capacity身份耦合、v2不存在实体的表示、raw NO_CLAIM编码、typed collector边界，以及checkpoint空Adam/状态覆盖。**尚无统一容量策略或跨规模性能验证；本报告不是BOUNDED_POLICY_IMPLEMENTED、UNIFIED_CHECKPOINT_VALIDATED、M3_N50_NATIVE_READY或FORMAL_TRAINING_READY。**

## 1. 依据、版本关系、工作区与范围

已读依据：[v0.2协议](LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md)、[v0.2.1规模补充](LIFECYCLE_MRTA_S3_RESEARCH_SCALE_SCOPE_AMENDMENT_V021.md)、[M3/N50专项审计](LIFECYCLE_MRTA_S3_M3N50_NATIVE_SCALE_READINESS_AUDIT.md)、[原C0设计](LIFECYCLE_MRTA_S3_C0_FIXED_SCALE_AND_NATIVE_TASK_CONTRACT_DESIGN.md)，并沿用[原实现差异审计](LIFECYCLE_MRTA_S3_PROTOCOL_V02_IMPLEMENTATION_GAP_AUDIT.md)中的Horizon/连续训练缺口。旧正文和历史结论全部保留；本修订只取代下列规模条款，不把旧结果改成新合同的验证。

| 原条款 | v0.3取代内容 | 继续保留 |
|---|---|---|
| v0.2 §1、v0.2.1 §1：每固定M/N独立模型/checkpoint | 同一个capacity schema下持续训练同一组参数，部署到容量内不同actual实例 | 模型严格身份；不同任务实例可有不同pose |
| C0 §3/5：actual M/N派生模型维度及Actor数量 | capacity决定空间和网络数量；actual仅决定实体、有效槽位及实际执行 | resolved配置视图、schema派生而非复制常量 |
| C0 §5：raw NO_CLAIM=N_actual | policy raw NO_CLAIM=N_max；actual边界显式转换 | raw/decoded/effective分离，forced Continue非Actor动作 |
| C0 §9：不同M/N不自动加载同模型 | 不同actual M/N可加载同capacity模型；capacity/schema不兼容仍拒绝误加载 | strict state加载、来源与eval实例分开 |
| B2 §6/原C0后续路线：每规模重新训练 | 只按capacity建一次模型，跨actual配置继续原优化状态 | CR12数据/场景/Frame/Pair资源准备及验证 |
| 不要求跨规模单checkpoint能力 | 现在明确要求容量内同checkpoint的接口能力，性能需实验 | 不声称无限容量或严格置换等变，不提前宣称零样本泛化成功 |

**RESEARCH_DECISION**：固定上限方案、Padding/validity、独立HAPPO优先、单checkpoint跨actual规模、原Lifecycle目标及完整CR12采样不变。第二篇再研究不依赖预设容量的可变长度/参数共享/集合或Token/置换一致性，包括Transformer、Set Transformer或GNN。本轮不转Shared Actor、MAPPO或新架构。

**保留协议**：真实Authority、Proposal/Effective分离、Episode级failed-pair、人工Horizon/pre-reset bootstrap、固定K完整D12、跨Episode/rollout、所有实际D12参与Critic、只有真实DVM参与Actor、合法NO_CLAIM、Reward `ΔComplete−0.004ΔSeconds`、两类优化checkpoint/中断新Episode、冻结主确定性与辅助随机评估、三主指标、headless保任务RGBA。M3N50数据、Horizon末槽、physical reset、failed-pair真实来源等旧缺口不因本修订消失。

| 工作区对象 | 本轮起点（12:06本地时间） |
|---|---|
| 仓库/branch/HEAD | `E:\Project\IsaacLab_HARL`；`main`；`5673f6cbcf5239cf16212b97885dec3b6b763bf8` |
| index | 空 |
| tracked dirty | `AgentRead/TASK_PROGRESS.md`、`AgentRead/REPORT_INDEX.md` |
| untracked | S2脚本、20261115 S2报告、本日期五份S3协议/审计/C0文档，共7文件 |
| 本轮写入范围 | 本文及两份导航前插；其余保留 |

遵守[AGENTS](../../AGENTS.md)的约束必要性原则。capacity/validity校验用于shape和身份正确性，不作为新的物理停止或优化目标。不加最低DVM、等待/NO_CLAIM阈值、强制Claim/回零、Camera条件、失败惩罚或穷尽Pair。路径缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`A=T/AgentRead/`，`S=scripts/environments/`，`H=C:/isaacenvs/isaac45_harl/Lib/site-packages/harl/`。

| 标签 | 含义 |
|---|---|
| RESEARCH_DECISION | 用户本轮已确认的研究语义 |
| PROPOSED_CONTRACT | 本轮提出的接口/适配，未实施 |
| EXISTING_IMPLEMENTATION | 源码实际存在，不能扩大成新规模运行证据 |
| STATICALLY_DERIVED | 源码数学/结构的静态推导，非模型实例化或性能实测 |
| NEEDS_VERIFICATION | 所需CPU或native组合证据尚缺 |
| NEEDS_RESEARCH_DECISION | 容量值、validity输入方案等待研究选择 |

## 2. Capacity与Actual Instance：最小分层

**PROPOSED_CONTRACT**：在C0的resolved view增加capacity引用和policy投影视图，保留actual scenario/taskset以及canonical publication；不要求三个新类。

```text
capacity = {M_max, N_max, policy_schema_version, validity_encoding,
            action_codec_version, actor_slot_order, model_args, normalization_contract}
actual_instance = {E, M_actual, N_actual, ordered_robots, ordered_tasks,
                   taskset_id, scenario_id, robot_to_slot, task_to_slot,
                   timing_and_H, actual_static_pairs, native_resources}
policy_view = {capacity_identity, actual_instance_identity, mapping_identity,
               source_canonical_identity, robot_valid, task_valid,
               padded_obs, padded_critic_state, historical_action_mask, effective_DVM}
```

容量是模型表示上限；actual是本实例真实数量。仅支持`M_actual≤M_max、N_actual≤N_max`的表示，不自动裁剪额外任务、创建虚拟机器人或扩大模型头。10/300是成本分析候选，不写入生产配置、不升级为所有实验的强制值。超容量需要另行研究模型/容量，不是新的任务失败理由。

若研究者最终采用候选10/300，以下是同一模型集合的表示示例，**不是已运行结果或冻结实验矩阵**：

| actual实例 | 真实Actor slots（前缀示例） | 真实task slots | policy动作空间 / NO_CLAIM | 参数来源 |
|---|---|---|---|---|
| M3/N50 | 0..2 | 0..49 | Discrete(301) / 300 | 同一checkpoint |
| M5/N100 | 0..4 | 0..99 | Discrete(301) / 300 | 同一checkpoint |
| M8/N200 | 0..7 | 0..199 | Discrete(301) / 300 | 同一checkpoint |
| M10/N300 | 0..9 | 0..299 | Discrete(301) / 300 | 同一checkpoint |

最小映射建议沿用连续前缀：实际内部r映射slot r、t映射slot t；有外部key时显式有序表确定内部索引。即便当前相等，也保存映射语义而非依赖列表偶然插入顺序。future非前缀注入可采用显式一一映射，但不在本轮要求实现。Episode内映射冻结；task0在另一实例可代表另一个位置，不强制XYZ排序。不同机器人实体可按明确角色/顺序映射到同Actor slot，需记录训练和部署的角色约定，不能任意交换独立网络并宣称置换等变。

| 模块 | 使用规模 | 说明 |
|---|---|---|
| Authority、actual domain、Resolver仲裁、native Controller/Camera/Pair目标 | actual M/N | 不创建7个假机器人或250个假任务；owner/failed-pair/Complete均为真实状态 |
| MLP空间/输出头、Actor池、集中Critic、优化器、policy侧storage | M_max/N_max | 模型不因actual改变而重新初始化 |
| observation投影、action codec、collector、checkpoint/evaluation身份 | 两者同时 | 将actual证据映射到capacity，并保留逐行actual与来源身份 |
| Reward、任务分母、原生工作量、业务时间 | actual任务/机器人与真实D12 | 无Padding奖励/失败/完成；不除以N_max，不按M_max重复Critic样本 |
| H/进度归一化 | actual实例选定预算 | 不因capacity变大自动延长H；K与H分离 |

**EXISTING_IMPLEMENTATION**：[v2 scale](../../../assignment_event_profile_schema_contract_v2.py) L397–464把M/N、ordered names/IDs、spacing、dt、decimation和H装入同一合同；[I1](../../../assignment_event_policy_evidence.py) L550–625按实际physical M/N投影；[route](../../../assignment_event_learned_route.py) L599–617要求bundle.M等于len(actors)，L640–641要求相邻bundle的M/N不变。[storage](../../../assignment_event_actor_collection.py) L887–964直接从bundle identity取得M/N。因此不能只对已有scale传入10/300并保留actual domain=3/50，或伪造canonical identity声称10/300。

比较两个适配位置：

| 方案 | 影响 | 结论 |
|---|---|---|
| Authority直接扩成capacity | 要重新解释不存在实体的生命周期、所有任务终止、ownership、failure、physical evidence和reward；不能仅填0 | 不选为最小方向；无证据需要重写真实域 |
| actual canonical状态→policy边界语义Padding→capacity collector | 改policy证据/动作/存储接口；Authority和执行核仍处理actual | 推荐。必须显式区分policy capacity identity与actual canonical identity，不能绕过原typed验证 |

actual域本身目前也是固定shape。一原生运行可固定actual M/N；另一个运行构造另一个actual域，恢复同一学习状态。跨Episode实际数量变化若需要重建domain，须获得新domain/run身份并保存逐行来源；本轮不要求原domain就地reshape或单App动态增减机器人。

## 3. Robot-valid、Task-valid与v2表示的选择

**RESEARCH_DECISION**：存在性与生命周期/决策资格分开。`R[e,s]`表示robot slot存在，`V[e,j]`表示task slot存在；有效Pair域为`R∧V`，静态feasible仅在这个域内有业务意义。Padding槽位不是UNAVAILABLE机器人，也不是AVAILABLE/FAILED/COMPLETE/UNOWNED任务。

| Mask | 含义 | 不能替代什么 |
|---|---|---|
| Robot-valid | slot是否真实存在 | 真实机器人busy仍为1，不能当DVM |
| Task-valid | slot是否对应本实例任务 | 真实COMPLETED或静态不可行task仍为1 |
| Lifecycle Action Mask | 当前真实机器人允许的capacity动作 | 不能从mask全0推不存在；它也不向Critic自动提供存在性 |
| DVM | 当前是否为真实策略选择窗口 | 真实forced Continue/no-op为0；不存在slot也为0，但二者需保留不同统计/来源 |

现有v2没有独立R/V字段。I1 L585–610对**所有真实实体**生成完整one-hot：robot lifecycle 4类+available位、task lifecycle 6类、task owner M+1、robot owned-task N+1。现有API并无“all-zero lifecycle=不存在”合同；真实位置/cost/failed-pair的0也完全可能合法。仅在flatten向量末尾补零既错block布局，也不能正确移动sentinel。

### 3.1 三种候选表示，均未获准实施

| 方案 | 数学语义/网络输入 | 维度（候选10/300） | 兼容性与风险 |
|---|---|---|---|
| A 利用现有block表达 | 明确定义不存在实体的完整lifecycle one-hot全0；真实实体one-hot和为1，因此投影前/网络输入原值可由和恢复R/V。必须同时约定其pose/owner等为无语义填充值 | v2基础宽度19441/19431，无额外列 | 在这个新约定下存在性可区分，但当前v2不会生成该编码，仍需新policy schema版本/验证。只填连续状态0或把padding标成UNOWNED不等价。MLP要学会此编码，不能宣称旧权重兼容 |
| B 显式追加validity特征 | Actor和Critic都接收有序R及V，其他padding按§4；原MLP仍处理单flat向量 | 各加10+300=310：**19751/19741** | 最直接、便于审阅；需要批准新的schema字段，输入LayerNorm和模型shape改变，旧权重不能strict直接加载 |
| C 独立策略输入 | 显式参数传R/V给Actor和Critic的共同预处理或网络；不能仅在输出动作mask中使用 | 若入口拼接等价B；若转为A编码宽度等价A；若分支融合则依具体结构计算 | 现有HARL forward只有obs/RNN/masks/available_actions，没有独立存在性端口。仅清零或仅输出mask不足以解决Critic存在性；新融合分支超出最小方案，需要单独决定 |

**建议B供研究者审阅，不在本轮增加Observation字段或冻结维度。** A可作为减少显式列数的备选，但也是新语义合同；C若最终拼接，不应宣称网络维度完全不变。所有方案训练、factor重评估、冻结推理和恢复必须使用同一版本/归一化过程。

当前模型启用输入LayerNorm（§9源码），它会把填充0纳入均值/方差；因此“先置0”不等于“网络内部永久屏蔽”，Padding数量可能改变归一化和实际特征响应。LayerNorm仍可处理固定长度带存在性输入，这不是独立Actor数学矛盾；需要训练验证。不能擅自移除LayerNorm或另增masked-normalization。原位置/cost的spacing归一化及workload/progress含义见下一节，不能拿capacity scale对象自动替换所有分母。

## 4. 按语义block进行Padding

以下为 **PROPOSED_CONTRACT**。先读取真实canonical snapshot，再按新policy schema逐block scatter；不把零四元数填进要求单位四元数的actual evidence工厂，不构造假的生命周期枚举。真实身份/pose/生命周期值保留；只扩展policy表示。

| block | capacity布局 | 真实实体映射 | padding及注意事项 |
|---|---|---|---|
| actor identity | M_max | 真实Actor slot的one-hot | 不存在Actor不forward；storage占位可全0，非新机器人身份 |
| robot physical | M_max×16 | 保留base/scanner/capabilities和既有归一化 | 无效robot整块0，明确无物理含义 |
| robot lifecycle | M_max×5 | 原4类one-hot+availability不变 | 无效slot整块0，不映射UNAVAILABLE；R独立记录 |
| task pose | N_max×7 | 同实例的真实pose、WXYZ和spacing定义 | 无效task为零payload，非有效零四元数/目标 |
| task lifecycle | N_max×6 | 原状态one-hot | padding全0，不能写AVAILABLE/COMPLETE等one-hot |
| task ownership | N_max×(M_max+1) | owner r→robot slot；真实unowned→末列M_max | padding task整行0，**不能**写unowned末列；旧sentinel M_actual须搬到M_max |
| robot current owned task | M_max×(N_max+1) | 已拥有t→task slot；真实无task→N_max | padding robot整行0；旧sentinel N_actual须搬到N_max |
| failed-pair | M_max×N_max | 仅真实Pair保留Authority Episode标志 | 无效域填0且由R/V解释为无Pair，不是失败或成功证据 |
| static feasibility | M_max×N_max | 实际P不变 | 无效域填0仅为policy编码；不能反写Authority为已知静态不可行 |
| geometric cost | M_max×N_max | 当前same-boundary真实成本及原spacing归一化 | 无效域有限0，不能以inf/NaN填MLP；由validity区分真实0距离；不另作路径规划 |
| robot workload | M_max×1 | I1 L624为completion_count/N_actual，真实机器人保持此意义 | 无效robot0；不能无说明换成/N_max或把它当论文有效工作量定义 |
| Episode progress | 1 | I1 L611–613为实际episode_progress_steps/本实例H，限[0,1] | 一个实际环境一个进度，不按task补行，不换成capacity预算 |
| R/V（若批准B） | M_max+N_max | 本步actual mapping的0/1存在性 | Actor与Critic一致；可从validity计数得到actual数量，无需重复新增M/N数值列 |

基础公式仍为`Da0=5 M_max N_max+24 M_max+14 N_max+1`、`Dc0=Da0−M_max`；B的`Da=Da0+M_max+N_max`、`Dc=Dc0+M_max+N_max`。v2是旧真实实体schema，不把这些新增语义伪装为未改v2。建议逻辑版本名`bounded_policy_schema`，具体编号在R1/R2定稿；本报告v0.3不是自动注册的新生产schema。

实际taskset/场景的坐标和Pair输入继续遵循C0 §6–8；不把Padding当新增扫描视点，不导入额外物理任务。N_actual影响完成率分母、实际任务集和已有workload归一化；Reward仍按实际ΔComplete计数，不进行容量归一化。

## 5. 固定NO_CLAIM、I2与Resolver的映射

**PROPOSED_CONTRACT**：policy输出域固定`0..N_max`；task槽`0..N_max−1`，NO_CLAIM固定`N_max`。前缀方案真实任务为`0..N_actual−1`，其余task动作被mask排除。NO_CLAIM的**身份**固定，合法性继续服从原I2；不是要求EXECUTING时同时允许NO_CLAIM。

实际I2先按真实域生成原合法任务/forced/DVM，再lift到policy域：任务列按task映射scatter，原最后列N_actual搬到N_max，其余padding task列false；forced Continue的真实owned task映射为相同task slot，DVM=false，不新增第N_max+2动作。不存在robot的语义action mask全false，DVM=false且proposal_present=false，**不调用Categorical**。

`H/models/base/distributions.py`的Categorical把非法logits设为−1e10；整行都非法时不能依赖这个softmax表达“没有动作”。若固定数组必须有raw/logprob占位，可用N_max/0作为**无样本storage payload**，同时存R=false/proposal_present=false；不得交给Resolver、写成NO_CLAIM决策统计或参与loss/factor。优先沿用现有“只选DVM子集forward”路径，不为padding行伪造合法候选。

### 5.1 当前接口冲突及最小方案

EXISTING_IMPLEMENTATION：[I2](../../../assignment_event_policy_decision.py) L630–657生成actual `[E,M,N+1]`并要求真实行有动作；[ProposalAdapter](../../../assignment_event_proposal_adapter.py) L517–534要求raw≤state.num_tasks，且raw=N_actual解码为内部NO_CLAIM；[route](../../../assignment_event_learned_route.py) L193–206检查resolution.raw与envelope完全相同。以actual N=50为例，policy raw300不能直接送入旧adapter；raw50还是一个padding task，不能被旧adapter当NO_CLAIM。

| 路径 | 能否复用 / 代价 |
|---|---|
| 把actual Authority改成N_max | 会制造假task并污染状态/终止/统计，拒绝作为最小方案 |
| 所有Resolver接口改认capacity raw，内部再映射actual | 可设计，但直接改变canonical ProposalAdapter的raw domain和多个identity消费者，影响较广 |
| **版本化codec保留两种raw坐标，继续用actual Resolver** | 推荐：保持policy raw/logprob/historical mask为学习事实；生成单独`resolver_raw_actual`和decode/map receipt供原实际仲裁，调整route的相等性校验为可追溯映射关系 |

```text
# PROPOSED_CONTRACT；不是已实现代码
if robot_valid[s] and DVM[s]:
    u = policy_raw_capacity[s]             # Actor实际采样，永不覆盖
    assert historical_mask_capacity[s,u]
    if u == N_max:
        resolver_raw_actual[r] = N_actual
        decoded_actual[r] = original_NO_CLAIM_sentinel
    else:
        t = task_slot_to_actual[u]          # 只在task_valid[u]为真时有定义
        resolver_raw_actual[r] = t
        decoded_actual[r] = t
# 真实forced行按原I2路由；不存在robot不进入actual proposal数组
resolution = original_actual_resolver(resolver_raw_actual, decoded_actual, ...)
learning_row = (policy_raw_capacity, behavior_logprob, historical_mask_capacity,
                mapping_receipt, actual_resolution, actual_canonical_identity)
```

映射receipt绑定capacity/schema/action版本、Episode固定映射、原publication/window/transition身份和两个raw值。不是复制effective替换raw，也不是把actual codec输出称为Actor原始动作。forced数值可留存但标记非采样。因lift后的分布只在真实候选和N_max上有支持，一一映射不改变真实动作概率；这是设计推导，尚需CPU核对mask、概率/logprob和反向映射。

未来I3/collector/frozen provider要使用同一个codec：历史学习重评估始终用capacity动作/采样时mask，原Resolver继续真实task成本/feasibility仲裁。typed proposal/storage identity需要版本化适配，不能删除旧相等校验后无证明放行。真实Claim/Binding/Controller始终消费actual task/robot ID。

## 6. 独立Actor、DVM与Sequential Factor

候选10个独立Actor自模型构造起常驻同一参数/optimizer集合；actual M3仅映射三个真实角色。未激活slot没有实际Actor调用、真实Proposal、Claim或loss；真实存在但forced的robot有控制/状态/证据，只是无Actor决策。两者都对该行factor贡献乘数1，统计语义不同。

设k为完整D12在共同rollout中的行索引，e为env，i为capacity Actor slot。定义`D_i[k,e]=R_i[k,e] ∧ actual_DVM(mapped_i)`。这只将不存在实体排除，不改变真实DVM资格。Actor loss继续使用原active-mask与D_i交集；factor按原DVM定义，不擅自改用另一组压缩索引。

```text
ratio_i[k,e] = exp(logπ_i_after(u|obs, historical_mask)
                   − logπ_i_before(u|obs, historical_mask))  if D_i[k,e]
               1                                            otherwise
F_0[k,e] = 1
F_(j+1)[k,e] = F_j[k,e] × ratio_(actor_order[j])[k,e]
```

这里factor pre/post是该Actor顺序更新前后logprob；PPO loss的behavior old logprob另行保留，不能混成同一字段。不同Episode/不同M的行都保留原`[K,E,1]`索引；不能每Actor只压缩自己的有效行后直接相乘。某Actor整rollout零样本时`F_after=F_before`，不是把累计F重置为1。

**EXISTING_IMPLEMENTATION**：[training plans](../../../assignment_event_training_plans.py) `compute_full_index_factor_transition_v1` L634–752先建ones，再仅DVM scatter ratio；skipped_actor复制已有factor；[reviewed Actor mutation](../../../assignment_event_training_actor_mutation.py) L898–925对expected_steps=0不backward/step，L926及`_evaluate_factor_logprob_v1` L629起只评DVM，L929–939检查active∧DVM loss。该机制可复用，尚未证明capacity混合M输入已正确接线。

| 问题 | 建议/判断 |
|---|---|
| Actor数量能否M_max、输入能否固定capacity？ | 网络构造可参数化；当前CR12工厂写死2/145/5，需接新空间。独立对象和optimizer保留，不是shared Actor |
| order只含有样本Actor吗？ | 最小方案保留**完整M_max排列**及其order RNG，零样本segment由原skip执行。现有plans L341–347/464–465及policy_math L1067–1089要求完整排列；不为省skip改成活动子集 |
| 混合M的一个rollout | 每行保留R/V/mapping/canonical来源；某Actor可能前半不存在、后半参与。仅其真实DVM行loss/ratio变化，其他行保持factor已有值 |
| 长期inactive optimizer | 无step、无伪梯度；初始Adam.state可合法空。已训练后暂inactive则保留历史moments和step，不清空/不递增 |
| Critic/ValueNorm | 所有完整实际D12各使用一次集中状态/Reward，不因存在M_max槽位复制成M_max个环境样本；原独立Critic段可复用 |
| update/LR progression | 全局按完成reviewed事务推进；Actor实际optimizer步数各自记录。既有全局LR计划可能在高编号Actor首次采样前已衰减，需实验组织评估，不私自改成每Actor新schedule |
| 真正数学改动？ | 未发现需要更换HAPPO loss/factor/GAE公式的证据。需适配输入计划、identity、inactive统计和空state；正确性仍需定向证明，不能把“可用skip”写成已通过 |
| Actor角色跨M3/M10 | checkpoint保存capacity slot角色约定，actual instance显式映射；同slot始终使用同一Actor参数。外部robot实体不同也不要求改权重，但部署角色变化必须可追溯 |

可将不存在slot视为在该状态下只有概率1虚拟no-op的数学延拓，从而factor=1；这**不产生真实环境动作或Actor训练样本**。存在性由实例而非策略动作确定，真实动作集合仍由原mask给定。这支持有限容量固定网络的表示设计，不构成跨规模性能、置换等变或HAPPO理论收敛的新证明。

## 7. Collector、GAE与混合规模样本身份

需要versioned policy bundle/storage适配，不能把当前v2仅改M/N属性。最小边界保留actual I1/I2/Authority结果作为只读source，再产生capacity observation/action envelope；每个真实D12提交一次Critic和M_max个对齐的Actor storage槽，其中不存在slot是无Actor样本的占位。

| 每槽保存 | 用途 |
|---|---|
| capacity/schema/action/normalization版本、behavior policy version | 同一批on-policy参数与同一空间解释 |
| run/domain/env/episode/transition及actual instance/mapping引用 | 不同M/N、task0重用和跨原生运行仍能定位真实来源；opaque live identity不伪造跨进程对象 |
| capacity obs、historical mask、R/V、DVM、active mask、sample_present | Actor重评估和inactive统计；不能用更新后当前实例的mask重建历史 |
| policy raw/logprob、resolver actual raw/decode映射、effective结果 | 学习真实采样值，执行真实task；冲突输家仍保留原proposal |
| shared critic state、实际Reward/next state、terminated/truncated/reason、pre-reset sidecar | 原return/GAE，跨Episode切trace，timeout bootstrap旧Episode实际末状态 |

EXISTING_IMPLEMENTATION：actor storage L838–885核对固定域并确保历史obs/mask/DVM未覆盖；route L599–647将storage.M/N和下一bundle绑定且`next_active`目前为所有Actor共用的`[E,1]`。新适配需每Actor按R投影active/sample资格，保留真实active语义；无效R不能靠共享active=1蒙混。`assignment_event_training_full_transaction.py` L805–829还核对resolved T/E/M/N、全部storage完整及terminal reconciliation：其learner维度应明确为capacity，actual来源另列，不能把actual domain扩容来满足它。

**NEEDS_VERIFICATION**：R1/R3须覆盖actual规模变化但capacity不变的相邻槽、terminal→新Episode、slot0/slotK、同一task数不同pose映射，及不存在Actor的旧raw占位不进入重评估。不能直接构造一个假`EventPolicyEvidenceIdentityV2(M_max,N_max)`替代其canonical factory；需要新policy identity引用真实identity。

GAE仍处理共同`[K,E,1]`时间序列，与M_max/N_max的动作维分开：成功/不可恢复b=c=0；人工Horizon b=1用pre-reset值、c=0；K末端bootstrap实际next，当前batch trace结束。actual M/N变化只能发生在新的实例/Episode边界，trace不会跨过它；K本身不制造Episode终止。H随实例记录，K仍按完整实际D12，K的数值未定。

Reward公式不改。Padding缺席不是failure/cancel，不计Complete/required denominator，也不额外加时间项。当前Shared Horizon在collector之前抛异常的旧缺口仍交C1修复；capacity设计可以并行，不能用padding填槽遮掩丢失的末D12。

## 8. 同一Checkpoint与多规模原生训练

### 8.1 模型兼容与实际实例来源分离

**PROPOSED_CONTRACT**：一个checkpoint保存M_max个独立Actor、一个集中Critic、全部对应Adam、ValueNorm、LR进度、实际使用的RNG（含Actor-order和实例调度随机源）、update/Episode/sample进度，以及capacity/schema和研究配置身份。模型生命周期在首次构造后连续，不因actual M/N变化重建权重/优化器。

| identity域 | 保存内容 | 允许变化/限制 |
|---|---|---|
| capacity/model兼容 | M_max/N_max、validity方案、block顺序/dtype、归一化**规则**、action codec/NO_CLAIM、Actor slot顺序/角色、模型结构 | 同checkpointactual M3→M10不变；不同capacity或新schema不可只因shape恰好相同就加载 |
| actual实例 | M_actual/N_actual、机器人外部key↔slot、任务映射/taskset、scenario/frame/Pair/cost/native资源身份、实例H与单位 | 按Episode/运行变化，记录真实来源；eval taskset hash不要求等于训练hash |
| training语义 | 原HAPPO/Reward/GAE规则、K、LR schedule、实例选择策略版本与进度、code/修订身份 | 原优化配置连续；经批准更改记为明确配置修订，不静默重启LR或擦除moments |
| optimizer与采样统计 | 每Actor累计真实存在行数、DVM/active NO_CLAIM/实际steps；各规模Episode/update来源，Critic/VN计数 | 区分存在但forced与根本不存在；不是每Actor必须更新的准入条件 |
| restart | 保存类型、最后使用数据范围、run/episode进度、discontinuity、实际RNG | 中断后新Episode；不恢复旧physics/Claim/Camera句柄或伪造Reward |

所有Actor都要有已保存权重；初次长期未激活的Actor具有初始化权重但合法空Adam。已激活后转inactive则保留非空Adam。不能在首次出现高编号robot时随机补建Actor并称与旧checkpoint相同，也不能将各规模独立训练的模型打包称统一策略。

**EXISTING_IMPLEMENTATION**：[optimization checkpoint](../../../assignment_optimization_checkpoint.py) L510–632已有多Actor原子保存/manifest/semantic config，L727–770核对组件与Actor顺序，L805–891严格加载/rollback。Phase B最终真实跨进程保存/恢复/续更新G1–G10 PASS已在[B2 §9](LIFECYCLE_MRTA_S3_M3N50_NATIVE_SCALE_READINESS_AUDIT.md)补正（E2/M3/N12 generic event，不是CR12容量策略）。复用这些能力，不重建系统或重跑Phase B。

明确缺口：checkpoint L407–412拒绝空Adam.state；L727–728允许组件列表未含全部S3 RNG等；semantic_config L748精确比较旧整体配置，不能简单把actual M/N/hash移入同一强相等model字段。需要版本化拆分capacity/model兼容、训练语义、实例历史，保留严格校验；合法空state由真实“从未step”事实解释并校验param_groups，不能跳过所有optimizer验证。C4已有RNG、Episode/sample、两类边界和restart要求继续成立。

冻结部署读同一模型集合/容量schema，仅为actual映射到的Actors调用策略；集中Critic的空间同容量。模型跨actual M/N可加载是接口目标，性能另验。评估completion ratio分母N_actual，真实完成makespan/未完成删失、共同业务H的AUC保留；按actual规模分别报告，再按研究者选定方式聚合，不用N_max分母或跨规模任意平均掩盖结果。主确定性与辅助随机分开，Actor/Critic/VN训练更新均0。

### 8.2 最小训练组织与真正的混合rollout

推荐先支持**分阶段原生运行、连续同一优化状态**，再验证单rollout混合actual配置，避免把单App热增减机器人误当必要条件。

1. 一个原生运行固定actual机器人布局，使用capacity模型持续采集K个完整D12、更新及多Episode。场景内部任务实例按获批协议组织，不重置模型/optimizer；仍需原C1/C3闭环。
2. 切换另一个actual配置时使用原两类合法保存边界：严格边界需完整rollout已更新且Episode结束；优化状态边界允许Episode活跃，保存本身不reset。若实际终止该运行并换配置，则记录未完成Episode的中断事实，在新原生运行恢复优化状态并开始新Episode；不能把中断伪报成功/Horizon/Complete。选择何时结束运行是训练组织决定，不新增每K强制reset。
3. 不要求K恰好整除Episode长度，不为得到严格边界丢partial数据或改K。若选择在自然Episode结束但rollout未满时切物理配置，必须保持尚未更新的behavior版本及已收集数据，补齐其余真实槽后才能更新。**当前checkpoint仅优化状态，不支持将未消费partial rollout假装保存为完整优化checkpoint**。
4. 后一种跨App/worker混合单rollout需要明确pending buffer与来源/terminal transport；若跨进程，不能序列化后伪造旧opaque domain对象身份。它可推迟，不作为首个统一checkpoint跨规模部署的必要工程条件。R3先用受控CPU fixture验证混合行数学和identity，再按实际需要选择最小运行编排；本轮不建立新分布式采样框架。

不同规模数据若进入同一优化事务，统一capacity schema、当前behavior policy version、未重复消费的真实D12行、每行actual/mapping历史和terminal信息必须一致。不能拼接已经分别更新过的旧rollout来称on-policy，也不能拼接不同网络初始化的Actor状态。Actor-order按一次事务抽取/固定，factor在共同索引上演化；未激活Actor按本批真实行skip。

多规模采样比例/课程顺序、是否采用混合batch及切换频率属于 **NEEDS_RESEARCH_DECISION**。首个M3/N50原生目标可以先解决数据/执行接口；统一训练还须让更高slot有真实数据来源，不能仅训练M3后直接宣称M10有效。高编号任务输出列在N50下长期被mask，也有类似训练覆盖不足。可以安排包含较大M/N的真实Episode、分层采样或多阶段复访小规模以观察遗忘，均只列候选，不设最低DVM或假造样本。

### 8.3 Horizon、ValueNorm和学习分布

实例H可以不同，但计量规则固定，每行记录实际H。K仍固定完整D12；小Episode完成后接下一实例填满，不用padding时间步。旧M2/N4的1715不能推广为M3/N50或10/300的定值。

共享Reward为完成计数加时间成本；N/H/执行几何改变会改变return分布和Critic训练权重。现有`H/common/valuenorm.py` L26–38存running_mean/running_mean_sq/debiasing_term，L51–65对实际输入batch更新；混合规模时同一ValueNorm估计混合分布，可能由更长/更多采样的规模主导，并影响Actor优势尺度/训练稳定性。保留共享VN及原更新语义，记录分规模returns/VN和实际样本贡献；不私自改为每规模一个VN、除以N的Reward或新增均衡惩罚。

输入validity使Critic可辨actual数量，但不保证所有预算/场景差异都充分可辨；原progress只含归一化进度。若后续发现不同H或场景上下文导致价值混淆，先给实际证据再讨论特征；本轮不额外加入未批准的H/context字段。大场景长Episode按D12计样本可能支配训练，Episode统计仍按Episode单位，不能将DVM行当独立实验次数。

## 9. 候选10/300成本：按当前真实MLP静态核算

**STATICALLY_DERIVED**，不是吞吐/显存实测；没有import torch/HARL、构造网络或执行优化更新。只读安装源码及仓库配置，再用Python标准库整数运算求和。

实际构造依据：[Cr12LearningProfileV1.model_args](../../../assignment_cr12_learning_profile.py) L71–84，Shared profile在L231继承：hidden_sizes=[256,256]、ReLU、输入feature normalization=true、两种recurrent=false、FP32、share_param=false。`H/models/base/mlp.py`的MLPBase/MLPLayer含输入LayerNorm(d)、两层Linear及各自LayerNorm(256)；`H/models/policy_models/stochastic_policy.py` L33–46和`models/base/act.py`的Discrete分支接Categorical Linear(256,a)；`H/models/value_function_models/v_net.py`接Linear(256,1)。因此不是仅假设隐藏宽度，也未漏算LayerNorm仿射参数。该配置用来做候选估算，不冻结正式网络超参数。

任意两层宽度h1/h2、输入LayerNorm开启的参数公式：

```text
P(d,a) = 2d + (d*h1+h1) + 2h1
              + (h1*h2+h2) + 2h2 + (h2*a+a)
h1=h2=256 => P(d,a)=258d+67072+257a
Actor: P_a=P(Da,N_max+1)
Critic: P_c=P(Dc,1)
Total learnable P=M_max*P_a+P_c
```

若未来改hidden sizes、recurrent或normalization，应按真实构造重新算；下面只对当前真实配置两种validity设计给条件结果。

| 方案 | Da / Dc / Action | 单Actor参数 | Critic参数 | 全部Actor+Critic参数 |
|---|---|---:|---:|---:|
| 原M2/N4专用（比较基线） | 145 / 143 / 5；2Actors | 105,767 | 104,223 | 315,757 |
| 原C0 M3/N50专用（静态比较，未构造） | 1523 / 1520 / 51；3Actors | 473,113 | 459,489 | 1,878,828 |
| 候选10/300，仅基础block/A | 19441 / 19431 / 301；10Actors | 5,160,207 | 5,080,527 | **56,682,597** |
| 候选10/300，若批准B追加310位 | 19751 / 19741 / 301；10Actors | 5,240,187 | 5,160,507 | **57,562,377** |

### 9.1 优化状态与checkpoint主要payload

按FP32参数4P bytes、标准Adam两份moment共8P bytes，全部已初始化状态为例；grad再加4P。`P_initialized`不足P时实际moment payload为8P_initialized，未训练Actor必须允许空state。

| 条件 | 权重 | Adam两moment | 权重+Adam（完整checkpoint主要tensor） | 再含一份全部梯度的训练payload |
|---|---:|---:|---:|---:|
| 10/300基础 | 216.23 MiB | 432.45 MiB | **648.68 MiB** | 864.91 MiB |
| 10/300+B | 219.58 MiB | 439.17 MiB | **658.75 MiB** | 878.33 MiB |

MiB=2^20 bytes。ValueNorm(1)现有三个FP32状态合计12 bytes，不含模块/序列化元数据；Adam step标量、param_groups、LR/progression、RNG、身份/统计等额外计。完整checkpoint文件会有容器/序列化开销；原子staging/readback及加载rollback可能保留额外副本。训练还需激活、批次、梯度临时量、框架缓存、native资源等，**上述不是总VRAM、峰值RAM或磁盘实际大小**。

Reviewed更新还进行组件指纹/状态捕获（actor_mutation L940–943在minibatch前捕获actors/critic/VN），full transaction的隔离/rollback也有成本；容量增加会放大这些copy/hash开销。不能仅按神经网络乘法量预测当前审阅事务的速度，也不为优化性能删除原审阅保障。

### 9.2 Collector主要内存

若沿用当前每Actor独立dense storage及FP32/Bool/Int64类型，主要数组：

| 数据 | bytes公式 |
|---|---|
| Actor observations | `4(K+1) E M_max Da` |
| Actor historical action mask | `4(K+1) E M_max (N_max+1)`，现有storage为float32 |
| Actor DVM | `(K+1) E M_max`，bool |
| Actor active mask | `4(K+1) E M_max` |
| raw action + behavior logprob | `12 K E M_max`，int64+float32 |
| EP Critic share observations | `4(K+1) E Dc`，不再乘M_max |
| R/V sidecar（若逐状态保存bool） | `(K+1) E (M_max+N_max)`；若B已入obs，sidecar可引用共同实例而非重复大数组 |
| 现有RNN placeholder（虽recurrent=false仍分配） | Actor+Critic约`4(K+1) E (M_max+1)*256`；不是实际RNN模型参数 |

下表只演示E1，**K=128/256是算术示例，不是训练配置建议或冻结值**。主项合计包括表中Actor obs/mask/DVM/active/raw/logprob和Critic obs，不含R/V额外sidecar、RNN占位、value/returns/rewards/GAE/terminal metadata及copies。

| schema / K示例 | Actor obs | Critic obs | historical mask | 所列主项合计 |
|---|---:|---:|---:|---:|
| 基础 / 128 | 95.67 MiB | 9.56 MiB | 1.48 MiB | 106.73 MiB |
| 基础 / 256 | 190.60 MiB | 19.05 MiB | 2.95 MiB | 212.64 MiB |
| B / 128 | 97.19 MiB | 9.71 MiB | 1.48 MiB | 108.41 MiB |
| B / 256 | 193.63 MiB | 19.35 MiB | 2.95 MiB | 215.98 MiB |

对应RNN占位约1.39/2.76 MiB；其他通用buffer及原snapshot/bundle引用、frozen inputs副本、factor/logprob暂存尚需另计。即使actual M3/N50，若保留该dense capacity buffer仍有这些成本；不是只按3个Actor的真实DVM数分配。未来共享不可变common block存储可研究，但不能擅自共享Actor参数，也不在本轮改collector布局。

### 9.3 运算、数据覆盖与原生成本

仅Linear前向MAC数（忽略bias、ReLU、LayerNorm等）为`d*256+256²+256*a`。基础10/300单Actor约5,119,488 MAC，Critic约5,040,128；十Actor各一次加Critic约56,235,008 MAC。实际Actor只在DVM行调用，forced和不存在slot不需要forward；优化每个有效batch还涉及反向、factor前后重评估、多次复制。不能将这个乘法数换算成墙钟或据此选择GPU。

高编号Actor在M3数据中没有样本，高编号task logits在N50中不能被选择；小规模专用训练不能保证大规模表现。独立Actor可能出现样本不均、角色/排序依赖、长任务收益分布改变、共享Critic/VN干扰与多阶段遗忘；这些是训练效率/模型表达/数据覆盖风险，不是已经证明结构不可用。显式多规模实例组织和分slot统计用于观察改善，不设每Actor最低样本数或强制step。

原生物理成本随actual机器人资源、task Camera/渲染、场景交互和实际业务时长变化，policy计算/存储则由capacity与有效采样行决定。native M3/M8是不同实际资源负担，即使模型相同。未运行吞吐/VRAM实验，不从M2/N4 Demo墙钟线性外推M10/N300或云服务器性能，不指定云实例。正式采样必须保持CR12 native链，CPU只用于接口/数学验证。

## 10. 原C0到容量合同的针对性差异矩阵

证据路径与行号见前文/§13，E1–E9简称也在§13集中列出。下表为设计差异，不是各项已实施清单。

| Original C0 Contract | Bounded-capacity Requirement | Reusable Part | Required Change | Evidence | Risk | Minimal Implementation Direction |
|---|---|---|---|---|---|---|
| FixedScaleConfig统一actual规模 | capacity与actual分开 | resolved只读组合与来源规则 | 增capacity引用/映射identity | E1/E2 | 把容量当实体数量 | 一个组合视图加两层身份，不建新框架 |
| v2 Scale M/N等于域 | model与domain不同规模 | dimension/block/time规则 | 新policy容量合同引用actual时间/归一化 | E1 | 假canonical identity、错H/N分母 | actual scale保留，policy descriptor版本化 |
| Actor obs由actual决定 | 固定容量block+存在性 | 原真实字段/投影来源 | 语义scatter、sentinel重编码 | E1 | flatten尾补零错位 | R1定编码、R2新schema |
| Critic obs actual | 固定capacity集中状态 | EP scalar value/原GAE | 同样validity与padding | E1/E7 | Critic不知task不存在 | Actor/Critic共同版本 |
| 无Task-valid | 区分无task与真实各状态 | canonical真实task ID | V及表示A/B/C | E1 | 假Complete/分母300 | 新policy语义，不改Authority枚举 |
| 无Robot-valid | 不存在robot无策略样本 | 真实robot状态/独立slot | R及sample_present | E3/E4 | 把padding当UNAVAILABLE | 逐行排除，原生域保持actual |
| Action Discrete(N_actual+1) | Discrete(N_max+1) | Categorical头/I2语义 | 固定输出头和mask维度 | E2/E6 | 同shape错误解码 | 新action版本一次构建 |
| NO_CLAIM=N_actual | policy固定N_max | 内部NO_CLAIM sentinel | codec分开policy/actual raw | E2 | raw50误判noop/raw300越界 | 双坐标receipt，不覆盖raw |
| I2 actual mask | capacity lift且padding列false | needs/owner/failed/feasible判定 | action lift与无robot no-row | E2/E3 | 全非法softmax伪动作 | 仅真实DVM forward |
| Resolver actual仲裁 | 仍只处理actual候选 | 原冲突成本与ID tie-break | 解码入口及route校验 | E2 | capacity task进入执行 | 保持仲裁核，只接codec |
| Canonical Collector固定bundle域 | capacity storage可容不同actual行 | 历史mask保护/时间槽/terminal | typed policy bundle、逐行实例引用 | E3 | 旧shape/identity严格绑定 | adapter而非伪造旧bundle |
| Reviewed HAPPO有M个网络 | M_max对象、允许inactive | 原loss/zero-valid skip/Critic段 | resolved learner规模及计数投影 | E4 | 强制所有Actor step | 完整order+零步segment |
| Sequential Factor真实DVM | R∧真实DVM逐行factor | 非DVM=1、原累计乘积 | 同capacity历史索引输入 | E4 | 压缩错行或skip重置F | 复用数学，验证混合M行 |
| Reward按actual | 仍按actual | ΔComplete−.004Δt及episode去重 | 去重来源/广播接实际任务 | E7/旧审计 | 按容量伪计数 | 公式不变，无padding reward |
| Checkpoint每actual规模 | 同capacity完整状态 | 原子/strict/rollback、多Actor | 空Adam、RNG/计数、双层配置 | E5 | 切M重置或数据集锁死 | 扩原format，不打包独立模型 |
| Evaluation按固定实例模型 | 同checkpoint不同actual实例 | 三指标/主辅冻结/公平条件 | capacity加载，actual分母/统计 | C0 §9/旧审计 | 把形状可用当性能泛化 | 各规模单列与相同实例对照 |
| CR12 Runtime M资源映射 | 每运行actual M，非M_max实体 | scene/Controller/Camera/slot | 消费actual mapping；与policy桥接 | C0 §8 | 要求单App热增减 | 独立原生运行可复用优化状态 |
| Native Task Adapter实际任务包 | 保持actual N目标/Pair | CSV/Frame/station/原binding | task slot↔actual映射引用 | C0 §6–7 | padding目标进入Camera | 保留实际执行核，不重造视点 |

需要新schema/协议版本的是不存在实体表示、capacity空间及raw codec；主要接线是模型工厂、collector、actual resolver入口、checkpoint/评估身份；真正优化代码的必要变化以空Adam支持、learner输入计划/样本身份为主。当前证据不要求重写loss、factor公式、Critic目标或GAE。不自行选择参数共享作为解决规模成本的实施方案。

## 11. 可行性判断与必要后续证据

**结论：独立HAPPO实现容量内同checkpoint跨actual规模在表示和现有factor机制上合理；当前实现不能直接配置即用。** 已确认工程阻碍不等于算法数学不可行；目前没有足以要求改MAPPO/Shared Actor的证据。候选10/300训练效果及原生资源承受能力 **NEEDS_VERIFICATION**。

| 类型 | 具体问题 | 后续最小证据建议（未执行） |
|---|---|---|
| 数据/数学正确性 | sentinel、全非法mask、历史raw/实例身份、factor错位 | CPU对actual3/50及另一容量内规模验证双向codec、padding与real feature保持，非法padding不采样 |
| HAPPO优化语义 | inactive/全零DVM、混合M行、skip保留prior F | CPU比较ratio非DVM精确1、skip无step/参数或Adam变化、其他Actor/Critic/VN正常；不设置样本门槛 |
| checkpoint实现 | 未训练Actor空Adam、已有state后inactive、capacity兼容与实例变化 | CPU完整状态round-trip、严格拒绝错schema、同capacity换actual合法；实际RNG/order/progression连续 |
| collector时间 | 同capacity跨Episode actual变化、timeout末状态、行为版本 | CPU定向检查槽0/K、pre-reset及历史mask；C1修复后验证真实Horizon transport |
| native执行 | M3N50输入缺失、三机资源/Camera/真实Complete | 依C2真实数据和布局，后续授权短native验证；不以CPU假样本证明物理闭环 |
| 性能/研究效果 | 高slot不足、MLP容量/排序敏感、混合return/VN、遗忘 | 正式多规模原生训练与冻结评估，分规模/Actor/task-slot统计；不提前承诺零样本性能 |

数学论证是固定capacity上有效动作支持随实例变化，缺席agent贡献单位factor；实际loss资格、behavior版本和canonical full index仍须验证。是否设置新的validity特征/归一化、容量扩大或备选架构由研究者决定，不由训练难度猜测直接替换算法。

## 12. 开放研究决定及最小实施顺序

| 待决定 | 本轮建议与界限 | 影响 |
|---|---|---|
| 最终M_max/N_max | 10/300仅候选；已给参数/内存条件成本 | 模型/schema最终shape，未冻结前可设计符号化接口 |
| validity方案A/B/C | 建议B显式R/V，A为可比较备选；本轮不加字段 | R1编码定稿后才能确定R2最终维度 |
| 网络/normalization超参数 | 当前[256,256]仅核算基准；不静默改LayerNorm | 模型容量、成本和训练/推理一致性 |
| Actor角色/ordered robot映射 | 最小前缀与稳定slot语义；角色约定需与场景一致 | 独立Actor跨实例的含义；不保证置换等变 |
| 多规模采样/课程/切换 | 可分阶段独立native运行持续优化，混合rollout可后置 | 高编号Actor/task logits覆盖和遗忘；不新增最低样本数 |
| H/K与训练/评估设计 | 引用v0.2 OPEN_DECISIONS；本轮不定数值/seed比例 | 时间预算与公平统计 |
| 正式场景数据/布局/Pair | C0既有开放项继续，M3/N50首个native目标 | native验证依赖，不能自动选CSV/生成站位 |
| 更大actual规模的训练/测试覆盖 | 明确哪些规模训练见过、哪些仅测试 | 统一checkpoint接口、已见规模迁移和未见规模泛化分别报告 |

可选任务排列增强或排列鲁棒性实验仅记录为研究方向，未实施；第一篇不要求严格置换等变。无需重新审批已确认的独立HAPPO优先、单checkpoint、真实Authority、完整CR12采样等决定。

| 阶段 | 最小代码范围建议 | 验证/依赖 |
|---|---|---|
| R1 capacity/actual与identity | C0 resolved视图、policy投影合同、R/V/slot mapping、action codec草案 | 可先CPU结构检查；actual canonical不改数量。先审阅validity选择，不依赖最终N50 pose |
| R2 capacity schema/model/mask | 版本化I1 policy表示、I2 lift、Actor/Critic spaces与M_max模型池、route codec校验 | 复用HARL MLP与实际Resolver；CPU sentinel/mask/空间检查。不是只改Box；与C1实际末槽修复可并行 |
| R3 collector/reviewed/checkpoint接口 | 固定capacity storage及逐行actual历史、resolved训练计划/完整Actor order、零DVM统计、空Adam及capacity身份格式 | R2后CPU mixed-M factor/历史mask/strict加载；完整C4 RNG/边界能力继续按原阶段落实，不能只靠模型权重冒充续训 |
| R4 同策略多规模原生组织 | 在既有continuous driver/checkpoint上接实例选择与actual native配置切换 | 依C1/C3时间边界、C4真实优化恢复；M3/N50实际运行依C2任务/布局。首轮可固定physical M，跨原生运行保持学习状态，单App热变M非必需 |

R3的codec/storage/factor设计应与R2同时审阅其输入形状，避免先完成一个无法进入typed collector的孤立模型。CPU建议均是后续授权内容，本轮没有执行。真正CR12 Camera、控制、Complete、Horizon和多Episode行为必须由native证据确认；10台长训练、吞吐测量、跨App partial-rollout传输及可选排列实验可后置。路线只处理本次规模修订的直接依赖，不一次解决C1–C6全部缺口。

## 13. 证据定位、交付检查与未执行事项

| ID / 证据 | 定位 | 支持及限制 |
|---|---|---|
| E1 scale/I1 | [schema v2](../../../assignment_event_profile_schema_contract_v2.py) L397–464、508–653；[policy evidence](../../../assignment_event_policy_evidence.py) L550–625 | 当前one-hot/sentinel/归一化和基础维度，无不存在实体合同 |
| E2 action链 | [I2](../../../assignment_event_policy_decision.py) L569–580、630–657；[ProposalAdapter](../../../assignment_event_proposal_adapter.py) L517–534；[route](../../../assignment_event_learned_route.py) L193–206 | actual raw=N与严格identity冲突，需codec桥接，不证明已实现 |
| E3 storage/采样 | [actor collection](../../../assignment_event_actor_collection.py) L623–642、838–964；route L599–647 | DVM子集调用可复用，固定域/历史绑定需要新policy边界 |
| E4 reviewed factor/update | [training plans](../../../assignment_event_training_plans.py) L341–347、464–465、634–752；[actor mutation](../../../assignment_event_training_actor_mutation.py) L629起、898–939；[full transaction](../../../assignment_event_training_full_transaction.py) L805–829、953–993 | 非DVM=1、skip保留factor、完整order及Critic独立；capacity混合M未验证 |
| E5 checkpoint | [optimization checkpoint](../../../assignment_optimization_checkpoint.py) L407–412、510–632、727–770、805–891；B2 §9的Phase B最终证据 | 多Actor保存/strict恢复可复用；空Adam、完整S3状态和实际实例变更尚缺 |
| E6 model参数 | [learning profile](../../../assignment_cr12_learning_profile.py) L71–84、231；[factory](../../../../../../../../scripts/environments/_cr12_event_learning_backend.py) L47–99；安装路径H下mlp.py、stochastic_policy.py、act.py、distributions.py、v_net.py | 实际[256,256]/LayerNorm/Discrete结构，计数为静态推导，无构造/训练 |
| E7 critic/VN/buffer | [event critic buffer](../../../assignment_event_critic_buffer.py) L89–110；[GAE](../../../assignment_event_gae_returns.py) L346–418；H/common/buffers/on_policy_critic_buffer_ep.py L34–81及H/common/valuenorm.py L26–65 | 共享state/time维、VN状态、数组类型；不是峰值内存或原生吞吐 |
| E8 原生输入/资源 | 原C0 §6–8及B2 §3–5 | actual任务/Frame/Pair/资源设计继续复用，M3N50数据和场景未创建 |
| E9 研究基准/历史 | §1五份依据、AGENTS与两份导航 | 原版本/历史字节保留；本修订明确取代规模条款 |

本轮新增唯一核心报告，最小前插`A/TASK_PROGRESS.md`、`A/REPORT_INDEX.md`；v0.2/v0.2.1、原C0/审计、S1/S2、Phase B及模型/checkpoint均保留。使用PowerShell只读文本/Git查询及`C:\isaacenvs\isaac45_harl\python.exe -B -X utf8 -`的标准库hash/整数计算/文档检查；没有项目模块、torch或Isaac导入。参数与buffer表按§9显式公式计算，未运行模型参数枚举或CPU训练测试。

实际文档检查：本文和两份新增导航共34个本地链接可解析，表格列数与代码围栏配对一致；起点记录10个文件的内容hash保持（导航按原始字节后缀核对），包括五份既有S3文档、S2脚本/报告及AGENTS。`git diff --check`与cached check通过；index仍空，HEAD未变，原7项untracked保留且仅增加本文。Git的既有LF/CRLF提示未引发历史文件重写；这些仅为文档与工作区检查，不是新策略/训练/native验证。

未修改任何生产源码/config/HARL/HAPPO/模型/Observation/Mask/Reward/Authority/Resolver/Controller；未启动Isaac/CR12 App，未执行CPU更新或原生实验、性能测量、正式场景/CSV/JSON/靶板生成、checkpoint创建恢复、云迁移、多seed或Git写操作；未清理ignored logs、删除/搬动历史文件。未冻结10/300或validity输入方案。

推荐commit message（仅建议，由用户手动选择明确路径提交）：

```text
docs(mrta): amend S3 for bounded-capacity independent HAPPO
```

**文档修订及设计完成后停止，等待GPT独立审阅，不自动进入R1–R4或其他代码实施。**
