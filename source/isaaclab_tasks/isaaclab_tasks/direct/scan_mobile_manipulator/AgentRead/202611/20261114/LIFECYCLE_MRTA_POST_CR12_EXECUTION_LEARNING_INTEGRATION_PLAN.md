# CR12执行闭环之后：Lifecycle-aware Dynamic MRTA学习衔接盘点与下一阶段方案

日期：2026-11-14（Asia/Shanghai）。状态：**SOURCE AUDIT / DESIGN ONLY，待GPT与用户审阅。** 本轮仅阅读、静态核对与文档交付；未运行测试、模型forward/backward、训练、Isaac App或物理实验，未修改生产源码、配置、checkpoint，未执行Git写操作。

## 1. 结论与建议

**距离当前移动共享CR12上的HAPPO闭环，缺的是几处明确的编排与数据接口，不是HAPPO、生命周期系统或执行环境本身。** 当前正式移动入口已有真实状态→生命周期观测/合法mask→规则proposal→resolver→effective assignment→Claim→执行→Complete/退役/ACK；但provider只接受nearest/seeded_random，D12结果显式`reward=None`，没有接入actor collector、一次更新及策略导出。因此“换一个方法名即可训练”和“学习链尚未建设”都不准确。

已有成果必须按版本分别保留：旧proxy做过训练和baseline效果比较；Phase B已关闭，真实更新与完整优化checkpoint跨进程恢复已验证；固定底盘CR12做过fresh actor执行、连续采样及K8后一次真实reviewed HAPPO更新；当前移动共享staggered场景已完成nearest原生4/4。这四组证据不能合并成当前场景已训练，也不能互相否定。

**推荐第一项新实验：当前staggered E1/M2/N4的一条原生on-policy轨迹、一次既有reviewed更新、W0/W1 actor快照保存与独立CPU加载核对。** 在实现中先用现有CPU夹具核对新增连接，再用一个fresh App取得实际执行数据；不另建CR12环境。不要求这一次更新改善成绩。它回答：当前移动执行产生的有效决策与完整时间线，能否不失真地进入已有learner，并形成可部署策略？

旧H3的W0/W1/nearest三条独立原生评估保留为随后可选的有限比较，不自动计入第一项实验。若审阅希望一次完成旧H3问题，可合并为共四次App，但应接受低样本量及较高开销。论文策略优势仍需要低成本后端上的多seed、多实例及公平消融；一次原生更新或一次nearest 4/4均不承担该结论。

## 2. 当前版本、工作树和阅读边界

| 项目 | 本轮只读事实 |
|---|---|
| 仓库/分支 | `E:\Project\IsaacLab_HARL` / `main` |
| HEAD | `0349eea53cea95607656f578d41695e702785fe5`，`删除部分试验记录` |
| 最近提交 | `837e8e82` 删除实验记录；`0da87602` stabilize lifecycle-aware multi-robot execution framework；再前为`5f53fc8d`、`2c2fe588`、`cffb9653` |
| 开始时工作树 | 仅`.gitignore`及`T/AgentRead/TASK_PROGRESS.md`已跟踪未暂存修改；`git diff --stat`为2文件、9增17删；无未跟踪条目输出，暂存区为空 |
| 适用规则 | `T/AgentRead/AGENTS.md`；本次搜索未发现仓库根/上级或其他仓库内AGENTS。依其规则只追加本报告与必要导航，保留既有正文 |
| 本轮产物 | 本报告；TASK_PROGRESS与REPORT_INDEX的窄范围入口更新。既有`.gitignore`不改，旧报告不回写 |

路径缩写：`T/`=`source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`；`S/`=`scripts/environments/`；`Q/`=`source/isaaclab_tasks/test/`；`A/`=`T/AgentRead/`。代码定位以本轮HEAD及工作树为准；后续行号可能漂移，函数名为主要定位。

阅读路径为AGENTS/TASK_PROGRESS/REPORT_INDEX→11月14日三份trust报告→11月5日正常四任务与H2模型报告→11月9日阶段交接/H2原生设计→11月10日现状复盘→11月11日共享H3→Phase B关闭、CR12 L1–L3和定向旧效果报告→相关源码、测试及少量小JSON。没有全文扫描全部日报、重读大型raw或重新验收Phase B。

**日期/名称校正：** 实际定位到的11月5日H2是卡滞释放/接手机制CPU模型实验，未训练HAPPO；11月9日是阶段交接及原生H2设计。完整共享H3学习方案实际在[20261111](../20261111/CR12_SHARED_H3_LEARNING_COMPARISON_PLAN.md)，另有11月10日固定规模pilot方案。本报告不把“H2最小学习预实验”或“11月9日H3”当作另有未找到的已运行训练。

最新Git取消跟踪与本机可用性不同：TASK_PROGRESS记录实验产物取消跟踪；本轮读取的11月14日执行小摘要、H2六组results和Phase B final_result仍在本机。旧L2/L3 supervisor仍引用`logs/scan_assignment/20261009_cr12_policy_evaluation/repro/supervise_cr12_policy_evaluation.py`（两文件约24行），不保证新checkout独立可运行。保留历史、不恢复已删产物；未来只处理选定新入口的实际依赖，不开展全仓迁移。

## 3. 证据等级与已完成范围

本报告采用多轴标记，避免把源码存在、运行来源和算法效果混为一谈：

| 标记 | 含义 |
|---|---|
| SOURCE_IMPLEMENTED | 本轮直接读到实现与调用；不表示本轮运行通过 |
| CPU_VERIFIED（历史） | 所引既有报告记录了CPU验证；本轮只读核对，未重跑 |
| SYNTHETIC_VERIFIED（历史） | 受控执行模型/替身或合成轨迹验证，须写明哪些部件是真实现 |
| ISAAC_PROXY_VERIFIED（历史） | 启动真实Isaac，但任务执行采用task-space proxy；不是CR12关节/Camera闭环 |
| NATIVE_VERIFIED（历史） | 所指版本CR12关节、原生反馈、Camera执行成立；不是实体机器人 |
| NOT_IMPLEMENTED | 所审查具体入口存在明确缺失或限制，不泛化为全仓没有能力 |
| UNKNOWN / NOT_VERIFIED | 缺当前适用的证据；不自动阻断下一工作，也不等于未实现 |

### 3.1 CR12执行边界

[11月14日正式运行报告](CR12_INITIAL_ANCHOR_TRUST_NARROWED_NATIVE_DEMO_REPORT.md)及本机`logs/scan_assignment/20261114_cr12_trust_narrowed_native_demo/execution_and_closeout_summary.json`一致支持：

- 场景`cr12_shared_task_m2n4_staggered_multidirection_v1`；nearest自然产生r0:t1→t0、r1:t2→t3；4个不同任务Complete、4次真实Camera采集/交付、两类退役各4、terminal ACK=1。
- 新`mobile_shared_initial_anchor_policy_v1`、`integrated_demo_no_initial_anchor_v1`、`no_initial_anchor_box`已实际进入控制；底座移动、连续手臂定位/接续及当前Camera使用已有原生证据。
- 最末source时间87.716671秒；小摘要记录877个完整D12、10524业务区间。source绝对时刻、业务起点相对耗时、D12数及handoff数是不同量，不用某一数替代另一数。
- `verified=true`、`complete=true`、`errors=[]`；进程自然退出/资源PASS。runtime STOPPED与private cleanup有证据；App close返回仍NOT_OBSERVED，通用review固定标签STOP_UNCONFIRMED保留，不据此重开关闭工程。

[trust必要性审查](CR12_INITIAL_ANCHOR_TRUST_NECESSITY_REVIEW.md)→[合同收窄实施](CR12_INITIAL_ANCHOR_TRUST_POLICY_NARROWING_IMPLEMENTATION_REPORT.md)→上述运行构成证据顺序。旧固定底盘trust证明和旧数据语义保持。当前成功仅覆盖实际2+2顺序；r1承担三个任务、其他合法顺序虽有实现/CPU依据，不自动取得native通过标签。

[11月5日正常四任务报告](../20261105/CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md)记录557D12、makespan55.7000029秒、AUC_H=.74787234。它与最新staggered的目标、定位时域及执行合同不同，不能把55.7与87.7直接作为算法退化或学习比较。

### 3.2 学习与保存证据并非空白

| 链/实例 | 已有结果 | 当前边界 |
|---|---|---|
| 旧Fixed12 proxy | M3/N12，RL/random/nearest/greedy各5episode；训练、权重回放和比较存在 | 旧动作/奖励/执行语义；不是当前event-v2效果或多训练seed |
| 旧N50 proxy | baseline/conflict-aware、100k/cooldown；contract_c fresh实际99,900步/333更新、seed1、best/final三初态比较 | 有正负结果；三初态不是三训练seed，旧coverage不等于CR12权威Complete |
| Phase B | event-v2真实actor/critic/Adam/ValueNorm、重复更新、终态/returns；最终A更新→原子完整保存→新进程B精确恢复→下一更新 | ISAAC_PROXY_VERIFIED；最终见证T/E/M/N=2/2/3/12。完整优化恢复不含模拟器/RNG/半段rollout恢复；阶段CLOSED，不重跑 |
| 固定底盘CR12 policy | fresh actor→正式resolver/Claim→4个原生Complete | NATIVE_VERIFIED，未证明训练策略更好 |
| CR12 L1/L2 | reward/exact-prefix合同；同Host/domain/Camera连续2episode、8C、224 transitions、2688ticks | L1为CPU，L2为原生采样；固定分区r0{0,1}/r1{2,3} |
| CR12 L3 | K8、32C、907 transitions、10884ticks，一次真实reviewed更新、progression0→1 | 核心事务已接受；原监督30/31、exit1/PARTIAL与后续离线31/31分列；策略质量NOT EVALUATED，无checkpoint/第二更新 |
| 当前移动共享 | 真实执行、I1/I2、resolver、sidecar/ACK、nearest评估 | learned provider/reward collector/update/export组合NOT_IMPLEMENTED；不是缺额外诊断而已 |

主依据：[Phase B关闭](../../202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md)、[L1](../../202610/20261010/CR12_LEARNING_CONTRACT_AND_PREFIX_SEAL_L1_IMPLEMENTATION_REPORT.md)、[L2](../../202610/20261010/CR12_CONTINUOUS_EPISODE_AND_COLLECTOR_L2_IMPLEMENTATION_REPORT.md)、[L3](../../202610/20261010/CR12_REAL_REVIEWED_HAPPO_UPDATE_L3_IMPLEMENTATION_REPORT.md)。Phase B小JSON的形成时标签仍AWAITING GPT；当前CLOSED依最新阶段交接，不改历史JSON。

## 4. 当前actor/critic、动作、采样与更新的实际语义

### 4.1 必须区分的三套观测

1. 当前CR12可复用的是canonical event-v2：`T/assignment_event_profile_schema_contract_v2.py:647–656,736–755`，actor维度`5MN+24M+14N+1`，critic维度`5MN+23M+14N+1`。M2/N4分别**145/143**；Phase B M3/N12为421/418。critic为集中语义状态，不是拼接两份145D actor。
2. `S/_cr12_multi_robot_bridge.py:observation`返回每机7D Scanner位置/四元数，属于facade基础环境返回值；真正145/143D来自同边界I1 projector。不能拿7D送入HAPPO。
3. 旧`assignment_harl_wrapper.py:_actor_observation_dim/_shared_observation_dim`使用raw observation加assignment extension、actor拼接加可选critic budget；旧N50的909/2727或contract_c的1059/3183不是event-v2维度。默认通用train/play与私有event路线不能互换。

M2/N4 actor的145维逐块如下（来自schema约509–575行与`assignment_event_policy_evidence.py:_project_common_blocks`）：

| 内容 | 维数 | 实际意义 |
|---|---:|---|
| 当前机器人身份one-hot | 2 | 两actor分别获得自身身份 |
| 全部机器人物理状态 | 32 | 每机base xyz、yaw sin/cos、Scanner xyz/四元数、reach、near/far、FOV cos，共16 |
| 机器人生命周期/可用性 | 10 | 每机EXECUTING/NEEDS_ASSIGNMENT/WAITING_FOR_TASK/UNAVAILABLE及available |
| 四任务位姿 | 28 | 每任务xyz+四元数 |
| 任务生命周期 | 24 | AVAILABLE/CLAIMED/NAVIGATING/ALIGNING/COMPLETED/TEAM_INFEASIBLE |
| Owner与每机当前任务 | 12+10 | 包含unowned与none哨兵 |
| failed-pair、显式可行性、几何cost | 8+8+8 | 三个M×N矩阵 |
| 每机已完成工作量、episode时间进度 | 2+1 | 完成数/N，elapsed steps/horizon |
| 合计 | **145** | critic删除当前机器人身份2维，得143 |

位置/距离按scene spacing归一化；能力量按相应物理尺度、FOV用半角余弦；四元数规范化；时间进度截到[0,1]。actor有全局团队信息，不能宣称仅依本机感知、无通信的严格分散执行。

当前真实输入链为`_cr12_multi_robot_fixture.py:assignment_problem`（约122行）读取两机同clock、独立native getters的AGV/link_6变换→实际Scanner位姿及固定WORLD任务目标→`MultiRobotLifecycleBridge.assignment_problem/begin_block`→`capture_event_policy_physical_problem_evidence_v2`→当前authority P2快照→I1/I2。**生命周期观测已在当前共享路径构建；尚没有HAPPO消费者。**

已完成/未完成任务可由task state直接得出；占有和执行资格有明确字段。局限是：cost目前是Scanner→任务的**欧氏排序距离**，不是底盘规划路径长度/ETA；workload是完成计数，不是移动/定位/等待时间；当前没有显式MOVE/POSITION/CAPTURE阶段、无进展历时、剩余执行时间、占有时长或关节速度输入。这些不阻断最小接口实验；若论文主张使用这些额外执行上下文，须新增版本化观测及消融，不能把已有字段名称扩大解释。

### 4.2 动作、mask与resolver

`Discrete(N+1)`，当前ID0–3提议任务，ID4为NO_CLAIM，传入resolver解码为-1。`assignment_event_policy_decision.py:seal_current_event_policy_decision_bundle_v2`约556–651行实际规则：

| 当前行 | 动作/是否采样 | 学习意义 |
|---|---|---|
| NEEDS_ASSIGNMENT且有合法候选 | 合法任务或主动NO_CLAIM，DVM=true | actor采样；NO_CLAIM也是有效策略动作，记录真实logprob |
| EXECUTING且Owner一致 | 强制当前任务ID，DVM=false | CONTINUE，不是再次Claim，不调用actor |
| 无候选/WAITING/UNAVAILABLE | 强制ID N，DVM=false | forced NO-OP；没有伪造采样概率 |
| 历史terminal | terminal专用无决策行/sidecar | 不用reset后状态冒充terminal前状态 |

新合法任务集=`NEEDS_ASSIGNMENT ∩ AVAILABLE ∩ unowned ∩ ~failed_pair ∩ explicit_feasibility`。一般学习mask没有H2模型专用的临时retry eligibility；模型桥将该资格并入problem可行集，这不等于通用学习/原生重试已经接通。

`assignment_event_actor_collection.py:collect_event_policy_proposals_v2`仅对DVM行调用原HAPPO，当前约653行固定`deterministic=False`。`assignment_event_proposal_adapter.py:resolve`保留raw与decoded proposal，同目标竞争按有限几何cost优先、robot ID打破平局；全无有限cost时有确定性ID回退。当前native problem的cost为有限欧氏距离。获得resolver赢家后才按现有preclaim与正式Claim形成binding，原actor不直接写Owner。

nearest与random原solver内部已有按机器人顺序去重；HAPPO独立proposal可能冲突，resolver处理。公平比较不能偷偷给HAPPO加nearest排序或强制去重，也不能把baseline内生去重造成的低proposal冲突全部归功于生命周期机制。

### 4.3 effective assignment怎样进入学习

`assignment_event_learned_route.py:collect_step`（约644–742行）保存当期critic value、I1/I2、proposal envelope、行为logprob与同快照decision，执行facade后校验resolution，再取得next bundle和terminal历史，插入actor storage与critic buffer。

**actor训练动作始终是原始proposal，不替换成effective assignment。** effective assignment决定真实执行和后续状态/reward，并保存在facade receipt中以核对一致性；冲突输家仍是一个真实策略决策，其原proposal及概率不丢失。用赢家动作覆盖输家训练动作会破坏on-policy概率语义，当前实现已避免该问题。`Q/test_cr12_event_policy_bridge.py:test_synthetic_canonical_conflict_loser_retains_proposal_and_probability`对此有明确测试。

Claim改变Owner与下周期决策资格；Continue期间不采新任务；Complete/合法Release后下一个OPEN重新判断资格，再由新Claim产生Reassign。Release本身不是策略动作，也不是直接更改Owner的捷径。正常Complete释放Owner与显式Release事件在指标里分开。

### 4.4 reward、transition、HAPPO更新

- `assignment_cr12_learning_contract.py:Cr12TeamRewardLedgerV1`：`r=ΔC−0.004Δτ_seconds`，两机广播相同标量；ΔC必须来自同domain、owner-qualified authority outcome，每episode/task一次。Claim/Continue/Release/失败/进展/均衡不单独加奖励；路径和负载通过完成时机间接影响回报。短暂等待仍支付时间代价。
- D12是12个实际业务physics interval，名义dt=1/120，完整槽0.1秒、时间罚0.0004；warm/setup、主机推理和优化等待不算业务时间。native float32时钟与逻辑1/120的表示差异分别记录。partial执行证据不能伪造完整reward槽。
- 每个完整D12都留transition；actor storage保留forced行，actor loss只使用`active ∩ DVM`；critic/GAE使用完整时间线。不是只在Claim发生时存一个transition，也不是每个physics tick采一次任务。
- `assignment_event_happo_policy_math.py`及reviewed `assignment_event_training_actor_mutation.py`实现DVM样本筛选、历史mask/logprob、clipped surrogate和顺序HAPPO factor；非决策行的当前actor ratio为1，保留前序actor累计factor。零DVM可跳过actor；不能要求每台必有非零更新。源码的单有效样本归一化采用`singleton_raw_finite`回退，不应凭经验断言单样本必归一化为0。
- `assignment_event_critic_buffer.py:consume_before_optimizer_update/compute_event_returns`保留T/T+1和terminal sidecar；`assignment_event_gae_returns.py`对真terminal零bootstrap，对TIME_LIMIT使用pre-reset critic值，GAE不跨episode泄漏；ValueNorm按同一冻结快照反归一化。完整team reward的EP buffer取其第一个相同robot通道，并非把团队时间罚乘M。
- 实际更新复用`assignment_event_training_real_isaac_adapter.py:execute_real_isaac_single_transaction_v1`→`assignment_event_training_full_transaction.py:execute_full_learner_transaction_v1`，含returns、冻结plan、顺序actor backward/Adam、critic/ValueNorm、rollover/S10。已安装HARL的HAPPO/VCritic模型和Adam被复用，不是发明新RL算法；这条私有路线不等于stock runner.train自动支持event-v2。

模型参考：固定CR12学习profile为两套独立FF actor 145→256→256→5、critic 143→256→256→1，float32/ReLU/LayerNorm，无RNN/参数共享；LR=.0005、1epoch/1minibatch、gamma=.999、lambda=1、clip=.2、entropy=.01、ValueNorm。当前移动入口没有实例化这些学习对象。旧参数可作为新最小实验的候选，不宣称最优；长时延奖励的折扣影响在后续训练研究中审查。

## 5. 当前CR12与学习链的接口矩阵

| 所需能力 | 正式实现及证据 | 当前移动共享缺口/未验证语义 | 对第一实验的影响 |
|---|---|---|---|
| 实时状态进入actor/critic | native problem、I1/I2及145/143 schema已构建；固定CR12有actor原生执行 | 当前无HAPPO消费者；7D基础obs不能替代projector | 接同一bundle即可复用，不重建观测系统 |
| proposal→mask/resolver→effective→Claim | 当前`begin_block`已完整接线，preclaim/binding/Camera沿现链 | provider只接受nearest/random；learned envelope须保留原对象身份 | 直接阻断：新增learned来源接入 |
| 多周期继续/无重复认领 | current P2、forced action、既有binding复用，当前native成立 | 不能因新增learner再reset或再seal一份不一致bundle | 窄连接验证，不是重写authority |
| 完成/失败/释放反馈 | CR12 adapter支持completed/cancelled/completed_unavailable，domain可消费；旧固定共享受控转交、H2模型释放存在 | 当前移动normal `_finish_block`只记录complete；一般stall/临时失效到取消/Release生产编排未接；非正常失败常走工程收口 | 正常首实验不依赖H2；故障论文实验另做 |
| 团队reward | L1 ledger已有实现/CPU，L3原生应用 | 当前`_finish_block`约450行明确None且not_applicable | 直接阻断：authority finalize后、reset前逐槽消费ledger |
| 实际轨迹→canonical buffer | 固定Host collector与exact-prefix已验证；当前有小事件和sidecar | 当前runtime是异步begin/finish，learned_route是同步collect_step；日志不是live canonical buffer | 直接阻断：窄拆begin/complete，使用原facade_result |
| 一次更新 | Phase B与固定CR12 L3真实更新成立 | L3 adapter硬编码K8/T2048/420及Host身份；shared为不同profile/CPU domain | 显式shared profile与backend绑定；不改优化数学 |
| 更新时机 | 当前正常终态退役/ACK/写入关闭已完成 | runtime约1205行立即seal，1264行seal启动closing；不能把优化塞入D12等待或app.close后 | 终态后、正常seal前安排一次主线程更新，失败沿原收口 |
| checkpoint保存/恢复 | `assignment_optimization_checkpoint.py:save/validate/load_optimization_checkpoint`及Phase B跨进程恢复成立；旧train/play有权重保存/加载 | L3明确checkpoint_allowed=False、disk_training_rehydration_supported=False；移动组合无导出/加载 | 第一实验只需明确actor评估快照；优化续训后置 |
| 冻结策略评估 | 固定CR12 fresh policy入口；旧proxy trained checkpoint playback；shared nearest归约器 | 当前shared无训练权重加载与deterministic actor分支；collector固定随机 | 必须新增明确deterministic模式与语义绑定；CPU输出核对不等于原生评估 |
| baseline公平比较 | solver/评估工具历史已有；当前shared nearest/random provider | greedy/conflict-aware及learned未挂shared；归约/reviewer中method来源核对需适配 | 首实验可只保留历史nearest参考；方法优劣比较需要同版独立评估 |

未完成时域是实际限制：`_cr12_multi_robot_bridge.py:432–445`在H到达且未全完成时保留live bindings、记录truncated authority/sidecar并抛`AdministrativeHorizonReached`，不伪造Release/reset/ACK；旧exact-prefix要求完整终态transport及静止资源。**GAE数学支持TIME_LIMIT，不等于此移动入口的未完成轨迹已能封存更新。** 第一方案沿用完整正常episode seal；未达到该边界则保留前缀和W0，不制造W1。通用timeout训练接线属后续增强，不能要求为第一实验先实现全部H2。

## 6. 正式入口、checkpoint及H2/H3的正确定位

| 入口 | 用途/限制 |
|---|---|
| `scripts/reinforcement_learning/harl/train.py --assignment_rl` | 旧固定规模assignment训练；`assignment_profile_contract.py:require_assignment_profile_runtime_ready`约1238行仍拒绝generic event-gated consumer。不是移动CR12训练入口 |
| 同目录`play_assignment.py` | 旧assignment checkpoint冻结回放，兼容性检查存在；`--dir`不是当前shared权重自动迁移 |
| `S/evaluate_assignment_methods.py` | random/nearest/greedy/conflict-aware proxy评估；当前约6667行拒绝assignment_rl/checkpoint CLI，保留旧函数不等于当前正式可用 |
| `S/test_assignment_phase_b_final_closure.py` | 关闭见证，不作为论文训练campaign命令，也不重跑 |
| `S/run_cr12_policy_evaluation.py` | 固定底盘分区fresh actor执行入口；不是共享移动策略比较 |
| `S/run_cr12_learning_collection.py` / `run_cr12_learning_update.py` | 固定底盘L2/L3，连续采样/一次更新；旧局部profile和历史依赖保持 |
| `S/run_cr12_shared_speed_margin.py`及`observe_cr12_shared_gui.py --scenario staggered-multidirection-demo` | 当前移动共享正式执行；经现有supervisor/profile→`run_multi_robot_baseline/MultiRobotRuntime`→bridge/Camera/controller。GUI观察入口不是训练命令 |
| `S/_cr12_shared_evaluation.py:reduce_trace` | shared完成曲线、固定H AUC、makespan、proposal/effective/执行身份、成本/负载等离线归约；缺事件的量给null/原因，不据此否定producer实现 |
| `S/run_lifecycle_stall_release_pilot.py` | H2六组CPU模型机制实验；没有HAPPO学习 |

Phase B完整优化checkpoint包含actor/critic、全部Adam、ValueNorm、progression/LR、语义配置；generic train的`--dir --acknowledge-weight-continuation-reset`是重置优化状态的权重续接，不等于该完整恢复。旧M3/N12、M3/N50权重不能仅reshape迁入M2/N4；固定CR12 L3当时没有保存权重，日志不能恢复已退出进程权重或canonical rollout。当前未确认存在与新staggered语义一致的训练快照，不声称全磁盘都没有checkpoint。

H2六组结果由[原报告](../20261105/LIFECYCLE_STALL_RELEASE_REASSIGN_PILOT_REPORT.md)及本机results.json支持：正常两方法4/4、9.4s；短停两方法4/4、9.7s、误释放0；持续stall恢复4/4、12.0s，对照持续占有H60为3/4。正式authority Release/新Claim真实发生，位置执行、stop/OFF/drain是CPU模型；不含原生Camera/动力学。六组validation均true。本轮未重跑。

[11月9日原生H2设计](../20261109/CR12_H2_NATIVE_STALL_RELEASE_REASSIGN_PLAN.md)包含限定CPU候选，不是生产实施：移动Camera在ON前无数据取消后的退役/重武装、真实保持/空间交接等仍需接线。`assignment_cr12_execution_adapter.py:record_pending/_validate_report`已有取消支持，故不能说“Release没实现”；当前normal bridge与Camera组合尚未把一般stall接入，这是准确缺口。该旧候选还基于当时控制合同，未来实施需适配新版本，不作为当前H3前置。

## 7. 对旧H3方案的重新判断

旧H3正确之处：固定M2/N4即可验证选择接口；同后端一条轨迹、一次更新；不引入variable-cardinality；W0/W1/nearest共同规则；复用已有authority/collector/update。其直接接线诊断经本轮源码复核仍成立。

必须更新之处：

| 旧方案（11月11日） | 当前建议 |
|---|---|
| development目标、speed-margin、H117.5/T1175 | 使用最新已成功staggered目标、central Camera/optics及新trust；从scenario执行合同读取，不复制旧常量 |
| 一开始安排训练+3独立评估，共4App | 首先1App完成当前链学习与导出；三评估是可独立选择的下一问题，不设为工程接通的硬门槛 |
| nearest55.7秒作为旧场景参考 | 最新87.716671为source结束时刻；旧55.7不可代入新场景比较。历史nearest只作参考，不冒充同版同期对照 |
| 5–12小时排期 | 最新一次owned约6504.485秒、正式review约972.484秒，合计约2.08小时；四条相近轨迹约8.3小时仅线性排期参考，更长策略轨迹/初始化会增加，不能当运行预算或保证 |
| “同145/143就可沿用profile”风险 | 维度相同但spacing/时域/任务/合法pair/场景/控制合同不同；保存完整语义身份 |

当前时域的源码推导：`_cr12_shared_task_scenario.py:execution_contract_for_profile`的speed-margin为14100 physics intervals；`_cr12_demo_spec.py:execution_budget`加入`3×(3120−960)=6480`，故当前demo为**20580 intervals、1715个D12、逻辑H171.5秒**；native H为`20580×NATIVE_DT`。这是读源码算得的合同值，不是本轮运行结果，也不是新增加的限制。请求上限仍[2,3]，spacing=4；每个新实验读取实际选定profile，不修改旧42秒固定Host或117.5秒baseline合同。

四任务、五合法pair、仅t0共享足以检验合法选择与一次更新，但策略自由度和有效样本量很小；很多行是forced continuation。可出现2+2或1+3归属、任务顺序变化、主动等待/冲突，也可能W0/W1确定性选择完全一样。完整actor更新、参数改变、任务效率改善是三件事。没有变化或退化均可接受为有限实验观察，不能为了出现优势反复追加同一batch更新。

## 8. 推荐的最小学习闭环实施方案（尚未授权）

### 8.1 要回答的问题与范围

系统问题：**在当前已验证的移动共享执行链上，actor原始决策、resolver有效执行、真实完成/业务时间和HAPPO更新，是否保持同一条可追溯的on-policy语义链？** 第一实验固定E1/M2/N4及当前staggered场景，无新增失效扰动；不是首次证明HAPPO能反向传播，也不是学习收敛实验。

建议工作单元为“必要连接实施＋相关CPU检查＋1个fresh原生App的一条轨迹/一次更新＋actor快照加载检查”，待本报告审阅后再授权。若用户希望只先实施/CPU验证，也可在该自然边界交付；本轮不自动实施任何部分。

### 8.2 最小代码变化与复用

| 位置 | 建议修改 | 复用与边界 |
|---|---|---|
| `S/_cr12_multi_robot_bridge.py`及provider组合 | 在已构造的同一bundle接learned envelope；保留原raw/logprob；reward ledger在admitted block开头绑定、authority finalize后reset前消费；返回实际team reward | nearest原分支、resolver/Claim/preclaim/adapter/Camera不重写 |
| `T/assignment_event_learned_route.py` | 将collect_step窄拆begin/complete，原同步API顺序调用同一逻辑；complete消费原facade_result，一次插入同槽 | 不从JSON重建身份；不再次actor采样或推进physics；初始facade reset只有一个拥有者 |
| `assignment_cr12_learning_profile.py`、rollout_seal及training_adapter相关消费者 | 新显式shared profile，K1/T容量1715、spacing4、当前完整scene/reward身份；以实际T_eff封存；调整具体类型/K8/Host/partition假定 | 旧profile与L3资格计数原样保留；不移植K8的每actor16/8/4门槛；数学不变 |
| `_cr12_event_learning_backend.py`及update backend组合 | 明确CPU learner＋CPU domain，但执行数据source_kind仍为真实CR12；绑定新runtime身份/实际计数 | 不把formal L2必cuda规则静默改名绕过；CPU合成数据保持synthetic来源 |
| `_cr12_multi_robot_runtime.py:after_outer_update/seal`与正式入口组合 | 最终实际delivery/双退役/ACK和任务写关闭后，原正常seal前安排一次更新与W1导出 | 不占用D12固定等待；不在已开始closing窗口内做训练；不改watchdog/控制器/Camera服务，失败沿原收口 |
| `assignment_event_actor_collection.py` | 显式deterministic选项，默认训练仍stochastic；供冻结策略复用原mask/forced入口 | 不另建手写argmax/绕过canonical collector的决策逻辑 |
| 新窄的shared学习入口及actor快照保存/加载 | W0采样前、W1成功S10后各保存两actor state_dict与完整语义manifest；CPU fresh actor严格加载、同输入/mask输出核对 | 首实验不要求critic/Adam/RNG/模拟器续训保存；复用已有序列化/兼容检查能用的部分，不能假称旧优化checkpoint格式已天然接受新profile |
| `_cr12_shared_evaluation.py`及直接review消费者 | learned method/weight标识与实际raw/effective trace；移除仅针对nearest重算的错误假定，保留状态/身份/执行核对 | 正常业务指标定义不改，不建新指标平台 |

这些包含少量核心route/profile编排修改，并非完全零核心变化。若实施发现需要重写authority终态协议、SDK线程所有权或跨App复原live rollout，应列出具体阻断重新审阅；不把这些扩展默认为本方案的一部分。

### 8.3 低成本先行验证

先复用`Q/test_cr12_event_policy_bridge.py`、`test_cr12_learning_contract.py`、`test_cr12_learning_integration.py`、`test_cr12_shared_evaluation_bridge.py`及L3 adapter夹具，只检查新增连接影响：

1. split collector与原同步路径的当期bundle/envelope/raw/logprob/next bundle一致；覆盖forced continue、主动NO_CLAIM、同t0竞争输家和terminal，保持一槽一次消费。
2. 新profile的145/143/5、spacing4、1715/171.5、场景任务及[2,3]请求身份来自当前合同；完整D12与reward去重/reset顺序成立。
3. source/target exact prefix、terminal sidecar、CPU device一致；原synthetic证书只走mock permit/原CPU私有事务路径，绝不把CPU夹具伪称真实CR12 permit。已有L3 CPU adapter测试明确不执行真实更新，不用其PASS冒充optimizer更新。
4. actor快照保存/严格加载与deterministic输出一致，baseline分支保持；归约支持learned标识、缺失/未完成结果。

此CPU检查是新连接的局部验证，不重复Phase B资格矩阵，也不另建H2学习环境。若需要单独检验真实backward，可复用`test_assignment_phase_b2_r5_controlled_private_full_learner_transaction.py`的明确CPU合成路径，只测受影响项并标SYNTHETIC；不能借此宣称原生采样已成立。无需为了第一实验先改现有`_lifecycle_model_bridge.py`，它当前也返回reward=None，尚不是现成HAPPO训练后端。

### 8.4 一次原生实验的建议协议

| 项目 | 候选协议，等待审阅 |
|---|---|
| 采样 | 当前staggered正式runtime/controller/Camera，1fresh App、1完整episode；fresh W0全段冻结，训练随机采样；建议预登记初始化/采样seed20261114及actor-order种子用途，不挑seed |
| 模型 | §4.4既有小FF模型/参数，CPU learner；不训练新RL算法、不做参数搜索 |
| rollout | 每个完整D12插入，实际T_eff≤1715；effective驱动执行、raw驱动actor更新；两机时间线不压缩 |
| 更新 | 完整可seal边界后一次reviewed事务；实际计划决定各actor/critic工作量，S10与progression0→1分别记录 |
| 保存 | W0采样前、W1仅成功S10后；actor-only快照标明不是优化续训checkpoint；manifest含schema/scales、任务顺序与目标/pair、场景/control/trust、reward、模型、seed、采样run与更新位置 |
| 更新前后检查 | 同一组实际DVM观测上W0/W1任务概率、选中动作及参数变化；用独立fresh CPU actor加载核对。它是同状态策略检查，不称独立环境效果评估 |
| nearest参考 | 引用11月14日已有nearest实际顺序/完成链与版本；训练轨迹是随机行为、且源码连接有增量，不能据此直接报W1胜负 |
| 交付 | 真实trace关联、DVM/多候选/NO_CLAIM/冲突统计、reward/terminal账、更新计划/执行摘要、W0/W1及manifest、结果与失败解释。既有原生raw按原链保存归约一次，不复制到AgentRead |

现有时域/执行/收口合同沿用，没有新增安全阈值、完成率门或梯度非零门；上述App/样本数量是建议实验范围，仍待授权。失败、未完成、零DVM或零梯度先按已有语义区分，不自动追加训练或重试：

- 无法到达正常可seal边界：证明已取得的执行前缀，解释直接阻断，不写W1/学习无效；timeout采样支持不能凭已有GAE数学补造。
- 真实更新成功但选择/完成效果未变：只证明系统学习链接通；稀疏数据、一步更新和deterministic解码都可能导致不变。
- 参数变化/损失下降：只证明优化发生，不证明环境性能更好；工程失败不得当作策略完成率失败样本混算。
- learned选择触发未被nearest覆盖的合法顺序/第三请求失败：按实际执行原因报告，不立刻归咎HAPPO，也不扩展为Camera/控制全面排障任务。

### 8.5 何时做旧H3的三个原生评估

若下一问题是“本次W1部署后，相比W0/nearest发生什么变化”，再授权W0、W1、nearest各1fresh App、相同当前配置/初态/H、固定deterministic评估，依次运行且不选best重试。三个组共享合法集合、resolver、controller、reward/指标口径；训练数据不当作W0独立评估。

这三条可与首实验一起批准组成四App版本，但不是首实验必须成功的附加门。报告完成率、C(t)、AUC_H、全完成makespan、任务归属/顺序及错误；一次每组只作描述比较，不给训练seed置信区间。完整H未完成为censored，提前工程失败的未观察尾部为UNKNOWN；不以补零、丢失败行或短运行时长制造优势。

## 9. 第一篇RA-L的证据差距与分层实验

论文定位沿用用户要求与`RAL/Lifecycle_MRTA_Paper_Framework_v0.3_Writing_Final.md`：执行一致动态MRTA框架＋生命周期感知任务选择学习。HAPPO是实例；外部生成视点、固定M/N分别训练；不宣称任意规模checkpoint或实体硬件集成。本轮不改论文`root.tex`。

### 9.1 已有数据能支持哪些部分

| 论文问题 | 已有可用证据 | 仍缺的同语义证据/建议 |
|---|---|---|
| nearest/greedy/random | Fixed12各5episode；RL118步全覆盖、nearest/greedy126，但AUC .485对.612，不能说RL全面优；N50各10episode有结果 | 当前event-v2同框架比较；greedy当前只是逆距离排序，与nearest通常同选择，不包装为独立强基线 |
| conflict-aware | N50覆盖均.90/AUC .7468；部分目标冲突减少，但proxy底盘投影crossing50→370，有负结果 | 同新场景/相同执行后端比较，补所需conflict tensor及明确search budget；缺字段fallback成nearest不算有效强基线 |
| lifecycle-aware学习 | contract_c 99,900步/333更新及best/final三初态回退；Phase B/L3证明学习数学与执行链 | 当前event-v2、共同生命周期/奖励的学习价值实验；旧版本不能直接拼榜 |
| 生命周期/观测消融 | 旧cooldown强度比较、H2持续占有对照、相关mask/forced测试 | 显式生命周期/Owner/工作量等上下文消融；保留执行层必要保护。mask泄露部分状态，不能称无上下文消融“完全不知道Owner” |
| 持续执行H1 | 当前长任务Continue/无重复Claim及旧proxy切换诊断 | 若声称减少物理切换，要低成本执行模型里允许真实改选并计同样收尾代价；同一非抢占resolver过滤更多proposal只能证明决策负担差异 |
| 多seed | 历史重复episodes与seed1训练存在 | 独立训练seed及paired测试实例；确定性重复不充当独立样本 |
| 多任务实例 | 旧N50固定CSV、三初态及当前四目标 | 同版本训练/测试任务实例分离；不把同任务换初态说成新任务集合 |
| 固定机器人数量/任务规模 | 历史M3/N12、M3/N50与CR12 M2/N4 | 不同固定M/N各自训练，统一定义/预算后比较趋势；历史跨版本差异不是规模消融 |
| 临时机器人不可用 | 状态/mask/adapter部分U语义存在 | 新扰动实验的可用性事件生产/恢复接线及结果；CPU模型可先研究暂时不可接受新任务、执行中受控释放。完全失能占空间救援不属第一篇范围 |
| stall/释放/重分配H2 | 六组模型真实正式Release/新Claim，旧固定CR12受控转交 | 多实例/扰动强度/恢复时间、错误释放及重试分支；原生自主H2尚无证据。若论文要主张物理恢复，才需要对应native案例 |
| 路径代价/负载 | actual source/规划route与归约接口存在；旧Jain公平度；actor输入有欧氏cost/完成数 | 实际路径米、时间负载、完成量均衡分开；观测若新增路线ETA须版本化并消融；不混m/rad/s、不把公平度单独作效率 |
| 完成率/执行时间/进展 | shared归约器和H2固定H曲线已有 | 统一H、终止/censor/工程失败口径；区分权威Complete与连续运动进展 |
| proposal/effective/实际执行一致 | Phase B、固定CR12 policy、当前nearest trace/receipt已有强证据 | 新shared learned一次贯通及多实例关联；proposal冲突、resolver拒绝、执行身份违例分别统计，不把合法仲裁差异当不一致 |

上述旧数字定向核对的原报告：[Fixed12比较](../../202606/20260606/PHASE5_FIXED12_EVAL_ANALYSIS_REPORT.md)、[N50 baseline/conflict](../../202606/20260628/PHASE8_REAL_COMPONENT_PROXY_BASELINE_VALIDATION_REPORT.md)、[contract_c训练](../../202607/20260720/PHASE9G8I1_FRESH_100K_CONTROLLED_TRAINING_EXECUTION_AND_OFFLINE_AUDIT_REVIEW.md)、[best/final三初态](../../202607/20260722/PHASE9G8I31_PAIRED_BEST_FINAL_MULTI_CONDITION_ROBUSTNESS_COMPARISON_EXECUTION.md)。本轮没有重载旧权重或重算原raw。

### 9.2 计算资源与论文主张匹配

| 层级 | 适合回答的问题 | 不承担的主张 |
|---|---|---|
| CPU单元/合成事务 | 观测、mask、raw/effective、terminal/returns、保存加载的语义一致性 | 学习效率、物理执行或统计优势 |
| 明确执行模型的低成本MRTA后端 | H1/H2因果机制、H3训练、多seed/实例/固定规模/扰动；复用authority/resolver及同语义reward | CR12动力学、Camera真实采集、物理故障恢复 |
| Isaac task-space proxy | 有需要时承接旧场景几何、受控运动代价与既有训练设施；按实际后端命名 | 原生CR12或实体机器人证据 |
| 当前CR12 native | 少量正常完整执行、learned接入、选定冻结策略演示；可选有明确主张的原生H2 | 用几条高成本轨迹估计多seed收益，或证明任意布局可靠性 |

低成本后端不是当前开箱即用的新训练campaign：`_lifecycle_model_bridge.py`已有正式链但reward=None、nearest驱动；若选用它做统计训练，需接learner/reward/可配置M/N/训练和独立评估，避免为此复制authority。另一个备选是Phase B私有Isaac proxy路线，但需核对其任务/奖励语义，并绕开“generic runner已自动激活”的误解。后端选择应服务论文问题，不因为已有旧100k结果就无条件重跑旧任务。

建议后续统计协议候选：先在一个固定规模上做5个独立训练seed、共享的一批冻结测试实例（例如20个）与预登记扰动；通过小pilot估计方差和计算量后再冻结正式预算。候选规模可为M2/N4、M3/N12及一个更大固定N，分别训练；这些数字是待审实验设计，不是新增准入条件，也不要求首实验先做。训练/验证/测试实例分开，checkpoint按预先选定最终更新或验证集规则选择，不能看测试集挑best。

共同baseline包含random、nearest、现有greedy并说明等价性，以及一种有独立优化价值的空闲机器人—可用任务最小代价匹配；conflict-aware可复用现solver，但须供给真实所需字段并记录fallback/搜索预算。所有方法用同一合法mask、resolver、执行模型和终止/扰动规则。学习观测消融分别重训，不把旧权重上的mask开关当独立训练消融。

主要报告：固定H完成率/AUC_H、全完成率与makespan（未完成不填0）、恢复延迟/误释放/重试、实际或模型路径/时间成本、负载分布、proposal冲突和effective/执行一致性。每seed先对同一批实例汇总，再报告seed间分布/不确定性与paired差值；不把同seed下大量相关控制槽当统计独立样本。运动/观测诊断缺失先标null，除非影响核心结论，不升级为所有实验的硬失败门。

## 10. 阻断、风险与实施顺序

**直接阻断当前shared学习：** learned provider未接；reward=None；同步collector与异步D12不匹配；旧profile/adapter的K8/420/Host限定；终态后更新hook缺失；新语义下actor导出/加载未接。每项均有具体源码依据，不以“缺新日志”代替实现判断。

**已知能力限制而非首实验前置：** live-binding timeout无法直接seal更新；当前没有一般stall/临时失效native恢复；多更新/优化续训未接shared；观测缺真实路线ETA和时间负载；新checkout缺部分历史logs脚本。第一正常实验不需要先完成这些全部能力。

**主要解释风险：** actor有效决策极少、单次更新效果弱；基线场景只有一个共享任务；新合法顺序可能走未native覆盖执行分支；长任务折扣与短轨迹方差；成本/负载字段语义被夸大；旧方法/规模/奖励结果混用；一条失败轨迹被错误补成完整AUC或归因算法差。

合理顺序（均为待授权建议）：

1. 审阅本报告，确定首实验是1App系统闭环还是合并4App有限比较；不重开Demo。
2. 实施§8.2直接连接，完成§8.3相关CPU验证；保留原nearest和旧学习profile。
3. 1App当前原生轨迹→一次reviewed更新→W0/W1 actor加载交付，解释实际结果后停止该任务。
4. 根据研究需要选择三组原生有限评估，或先建设同语义低成本训练/评估campaign；不因一次无改进自动加原生训练。
5. 用低成本后端完成同框架baseline/观测消融、多seed/实例/固定规模；H1/H2扰动与H3学习归因分别设计。
6. 仅对论文保留的物理执行/恢复主张补少量原生案例；最后据数据收紧论文文字、补图表，仍保留单一`RAL/paper/root.tex`。

不需要再做：Scanner/Camera安装、RTX optics、彩色靶板布局、Demo可视化、速度调整、initial-anchor必要性重新辩论、旧App close/STOPPED标签排障、Phase B重新验收、大raw审计、HARL重建、variable-cardinality、视点生成。若未来出现直接可复现的学习阻断，再仅处理受影响问题。本报告未增加新的硬性准入、失败阈值或通用前置；实施时遵守AGENTS“先判断约束必要性”的原则。

## 11. 辅助证据与本轮核对记录

| 判断 | 实际源码/报告/测试定位 | 证据与限制 |
|---|---|---|
| 当前native完整执行 | 本日native demo主报告；本机`logs/scan_assignment/20261114_cr12_trust_narrowed_native_demo/execution_and_closeout_summary.json` | 本轮读小摘要核对4C/retire/ACK/verified/complete；未重读raw |
| 观测维度与具体内容 | `T/assignment_event_profile_schema_contract_v2.py:509,647,736`；`assignment_event_policy_evidence.py:_project_common_blocks` | SOURCE；当前bridge构建，固定CR12有运行证据 |
| 真实状态/几何cost来源 | `S/_cr12_multi_robot_fixture.py:assignment_problem`；`_cr12_multi_robot_bridge.py:128,185` | native同边界输入；cost不是路径代价 |
| mask/forced/DVM | `T/assignment_event_policy_decision.py:556`；`assignment_event_actor_collection.py:527` | SOURCE；`Q/test_cr12_event_policy_bridge.py`含normalization、NO_CLAIM、长binding、冲突输家及terminal测试，本轮未运行 |
| proposal/effective与collector | `T/assignment_event_proposal_adapter.py:resolve`；`assignment_event_learned_route.py:collect_step/import_completed_prefix_v1` | SOURCE；raw概率与effective执行分离 |
| reward及边界 | `T/assignment_cr12_learning_contract.py:Cr12TeamRewardLedgerV1`；`Q/test_cr12_learning_contract.py` | 测试含release→claim→complete、重复完成、owner/reset、partial/forced时间；历史CPU与L3原生，不是本轮PASS |
| critic/returns/update | `T/assignment_event_critic_buffer.py`、`assignment_event_gae_returns.py`、`assignment_event_training_full_transaction.py:execute_full_learner_transaction_v1` | 完整timeline/terminal/math；真实更新由Phase B和L3报告支持 |
| 实际HARL模型 | `C:/isaacenvs/isaac45_harl/Lib/site-packages/harl/algorithms/actors/happo.py`；`S/_cr12_event_learning_backend.py:build_fresh_learning_models` | 本轮只读installed HAPPO与repo builder，未导入/改包 |
| shared缺口 | `S/_cr12_shared_evaluation_provider.py:ProposalProvider`；bridge约450行；runtime约1205/1264行 | provider限定、reward None、立即seal均为直接源码事实 |
| profile/更新限制 | `T/assignment_cr12_learning_profile.py`、`assignment_cr12_event_training_adapter.py:preflight`；`S/_cr12_event_learning_update_backend.py`、`_cr12_learning_l3_profile.py` | 固定42s/K8/T2048与无checkpoint语义，不移植旧资格门 |
| 新场景时域 | `S/_cr12_shared_task_scenario.py:execution_contract_for_profile`、`_cr12_demo_spec.py:execution_budget` | 静态推导20580/1715/171.5，未运行 |
| 完整checkpoint | `T/assignment_optimization_checkpoint.py:512,652,805`；Phase B关闭报告与本机`A/202609/20260924/phase_b_final_closure_artifacts/final_result.json` | 源码＋历史10/10及跨进程续更新；本轮未加载tensor/重跑 |
| H2模型与原生缺口 | H2主报告/六组results；`S/_lifecycle_model_bridge.py`、`T/assignment_cr12_execution_adapter.py:record_pending/_validate_report` | 模型结果本轮只读；源码取消支持≠当前移动自主恢复闭环 |
| 评估与timeout | `S/_cr12_shared_evaluation.py:SCHEMA/reduce_trace`；`Q/test_cr12_shared_evaluation_bridge.py:test_incomplete_exact_horizon_preserves_authority_and_live_binding` | SOURCE与历史CPU；未完成时域transport限制明确 |
| 论文边界 | `RAL/Lifecycle_MRTA_Paper_Framework_v0.3_Writing_Final.md:12–36,128–198`；本轮用户要求 | 方法/学习/扰动/物理演示分层；本轮不修改论文 |

本轮检查仅Git只读状态/提交、文档与源码定向读取、小JSON解析、报告本身的链接/内容/差异范围。保存后15个报告相对链接全部存在，`git diff --check`通过；TASK_PROGRESS/REPORT_INDEX追加入口后的原正文SHA256与开始时完全一致，既有.gitignore SHA256不变，HEAD仍为0349eea5、暂存区为空。本轮增量仅本报告和两处导航；最终Git状态中.gitignore属于开始时已有改动，TASK_PROGRESS亦保留开始时已有增量。没有新增实验数据目录或运行证据。

**设计交付后停止，等待GPT审阅与用户下一阶段授权。**
