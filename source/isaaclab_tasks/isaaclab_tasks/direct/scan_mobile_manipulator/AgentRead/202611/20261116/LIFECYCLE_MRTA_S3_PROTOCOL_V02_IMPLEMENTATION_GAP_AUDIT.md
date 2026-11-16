# Lifecycle-aware Dynamic MRTA — S3 Protocol v0.2 实现差异审计

日期：2026-11-16，Asia/Shanghai。**只读源码与既有证据审计；没有实施修复或执行训练/仿真。**

**S3_PROTOCOL_V02_DOCUMENTED**  
**S3_READ_ONLY_IMPLEMENTATION_GAP_AUDIT_COMPLETE**  
**AWAITING_GPT_REVIEW**

结论：现有系统具备真实CR12执行、canonical DVM采集、一次reviewed HAPPO更新、冻结部署与分层评估的可复用基础，尚不具备v0.2要求的完整原生多Episode连续训练。最先需要解决的是Horizon数据提交、固定K/跨Episode生命周期，以及failed-pair和不可恢复语义差异；不是全面重写HARL或CR12。本报告完成不代表训练就绪。

## 1. 基准、顺序与工作树

基准：[S3 Training & Evaluation Protocol v0.2](LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md)，仓库路径 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261116/LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md`。已先完整保存，再开始详细逐项源码审计；基准SHA256：`50fb15acb569e81a68bd17b5ed8e6f62b4cc198ca7ec723bbc6883d1235b81ac`。

当前起点：`main@5673f6cbcf5239cf16212b97885dec3b6b763bf8`，index为空。起点已有两份tracked导航修改：`AgentRead/TASK_PROGRESS.md`、`AgentRead/REPORT_INDEX.md`；已有两份untracked S2文件：`scripts/environments/analyze_cr12_frozen_no_claim.py`及`AgentRead/202611/20261115/CR12_SHARED_HAPPO_W1_NO_CLAIM_OFFLINE_DIAGNOSIS_REPORT.md`。S1用户提交已发生，S2未提交，不把这四项归为本轮新工作。

本轮仅新增协议、本审计报告，前插两份导航。历史报告、S2分析脚本/产物、模型归档及忽略规则保持；没有Git写操作。以下源码行号对应本轮读取版本，后续实施后可能变化。

路径缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`A=T/AgentRead/`，`S=scripts/environments/`，`R=artifacts/cr12_shared_happo_abc_20261115/`。源码链接从本报告位置解析。

## 2. 证据层级与分类

| 分类 | 本报告中的含义 |
|---|---|
| SUPPORTED_AND_RUNTIME_EVIDENCED | 指定子能力有既有真实运行证据；不扩大为整个协议通过 |
| SUPPORTED_CPU_ONLY | 有历史CPU受控验证报告；本轮未重新运行 |
| IMPLEMENTED_NOT_VERIFIED | 源码实现存在，所需情形缺直接验证证据 |
| PARTIALLY_IMPLEMENTED | 部分子能力存在，但协议整体还缺接线/语义 |
| MISSING | 在已追踪的当前正式调用链中缺失，不声称全仓不存在任何类似代码 |
| CONFLICT | 当前实际行为/合同与v0.2不同；不表示历史实验违反其当时合同 |
| INSUFFICIENT_EVIDENCE | 现有证据不能确认该具体能力，不能推断PASS |
| NEEDS_RESEARCH_DECISION | 协议保留的研究决定，不能由实现惯例代定 |

优先级是后续设计顺序：P0数据/目标正确性，P1连续原生训练能力，P2公平评估/统计/复现，P3可延期的性能/视频工程。它们不是新运行门控或新增停止条件。

### 2.1 既有证据清单

| ID | 证据及本轮读取范围 | 支持与限制 |
|---|---|---|
| E-B | [B报告](../20261115/CR12_SHARED_HAPPO_CPU_LIFECYCLE_AND_B_NATIVE_REPORT.md)及原`logs/scan_assignment/20261115_cr12_fixed5s_handoff_forced_continue_happo_01/attempt_01/shared_learning/learning_result.json` | 本轮只读JSON：W1_EXPORTED，update_count=1，878槽/7条DVM，Actor有效行3/4，active NO_CLAIM 1/2，Reward和3.6488000000000222，progression 0→1。报告记录4/4及一次Actor/Critic/ValueNorm更新。不是正式多Episode训练证据 |
| E-C | [C报告](../20261115/CR12_SHARED_HAPPO_FROZEN_W1_NATIVE_DEPLOYMENT_REPORT.md)；原C attempt的`frozen_policy/deployment_result.json`、`evaluation_metrics.json` | frozen prefix、零训练；3/4、Horizon、右删失makespan=null，业务观察171.500008944422秒，AUC=0.5233236151603499。metrics内resource_closeout_status=UNKNOWN；最终关闭FAIL来自C主报告的监督证据，不能以指标文件UNKNOWN覆盖历史FAIL |
| E-S1/S2 | [S1](../20261115/CR12_SHARED_HAPPO_ABC_STAGE_CLOSURE_REPORT.md)、[S2](../20261115/CR12_SHARED_HAPPO_W1_NO_CLAIM_OFFLINE_DIAGNOSIS_REPORT.md) | Actor-only归档身份；S2的1420条同状态离线复现、1334条二候选排序及逐行学习信号缺失。无新性能对照 |
| E-GAE | [Phase B2-I5b](../../202608/20260826/PHASE_B2_I5B_TIME_LIMIT_GAE_AND_VALUENORM_SEMANTICS_IMPLEMENTATION_REPORT.md) §13 | 历史CPU GAE 14/14、I5a 11/11、I4 6/6；覆盖timeout侧值与autoreset陷阱，不证明当前shared Horizon已提交训练buffer |
| E-R3/R5 | [R3 Actor/factor](../../202609/20260901/PHASE_B2_R3_CONTROLLED_ACTOR_OPTIMIZER_MUTATION_AND_FACTOR_ATTRIBUTION_REPORT.md) §H及[R5完整事务](../../202609/20260901/PHASE_B2_R5_CONTROLLED_PRIVATE_FULL_LEARNER_TRANSACTION_INTEGRATION_REPORT.md) | 受控CPU fixture中Actor2零DVM、零backward/step/参数变更、factor保持；R5支持Critic/ValueNorm及rollover顺序。不是shared全队零DVM多更新原生验证 |
| E-CKPT | [CKPT1实现报告](../../202609/20260923/PHASE_B2_T4_CKPT1_OPTIMIZATION_CONTINUATION_CHECKPOINT_IMPLEMENTATION_REPORT.md) §B–K | CPU完整优化组件round-trip、原子发布、rollback与LR进度有验证；使用已填充Adam的受控fixture |
| E-CKPT-LIMIT | [CKPT2-R6报告](../../202609/20260924/PHASE_B2_T4_CKPT2_R6_REAL_FRESH_PROCESS_CHECKPOINT_CONTINUATION_REPORT.md) §A、E、R | 该历史尝试在parent停止，Process A/B未启动、checkpoint save/load均0；不把文件名“REAL…CONTINUATION”解释为通过，也不由它断言所有其他旧尝试均失败 |

所有PASS均限定历史材料所属范围。本轮只做文本/JSON读取和文档检查，没有加载模型推理、CPU更新、App启动、raw重解码或生成checkpoint。旧物理停止`STOP_UNCONFIRMED`、App.close返回未观察、C关闭FAIL保持。

## 3. 当前实际调用链

1. [supervise_cr12_shared_speed_margin.py](../../../../../../../../scripts/environments/supervise_cr12_shared_speed_margin.py) `main/configure`（L8–32）选择互斥`--shared-learning`/`--shared-learned-eval`，交给mounted supervisor；[run_cr12_integrated_demo.py](../../../../../../../../scripts/environments/run_cr12_integrated_demo.py) L1–13从frozen preflight选择场景及学习模式。
2. [run_cr12_shared_speed_margin.py](../../../../../../../../scripts/environments/run_cr12_shared_speed_margin.py) `main` L21–37包装SharedLearningExecutionContract/FrozenW1ExecutionContract，`run_shared` L6–18进入`run_multi_robot_baseline`。名称中baseline不代表始终nearest，实际contract决定provider。
3. [run_cr12_mounted_transfer.py](../../../../../../../../scripts/environments/run_cr12_mounted_transfer.py) L104–142负责AppLauncher及runner；[MultiRobotRuntime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) 承接原native controller、camera、common D12。L1223–1225只在完成后置`_learning_update_pending`；`complete_pending_learning` L1285–1306只在完成、无failure且handoff外的主循环边界调用一次更新。
4. [SharedLearningSession](../../../../../../../../scripts/environments/_cr12_shared_learning.py) `attach` L55–81组合原event route、critic buffer、Reward ledger及prefix journal；`initialize` L85–87启动采集。`build_fresh_learning_models`见[_cr12_event_learning_backend.py](../../../../../../../../scripts/environments/_cr12_event_learning_backend.py) L47–80，实际构造安装环境HARL的HAPPO/VCritic。
5. [MultiRobotLifecycleBridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) `begin_block` L203起取得canonical decision/raw，原Resolver/Authority接Claim/Binding；`_finish_block` L404–510只消费完整D12的真实执行/Camera证据，finalize→Reward→delivery/retire→terminal处理→facade finish→learning.complete。
6. [event learned route](../../../assignment_event_learned_route.py) `complete_collect_step` L716–766保留raw envelope、behavior logprob、历史mask/identity，附terminal infos，由I5a collector写Critic和Actor storage。`compute_event_returns`见[critic buffer](../../../assignment_event_critic_buffer.py) L293–339，调用项目event GAE，不是直接使用stock proper-time-limit分支。
7. shared `update_once` L189–253先`seal_completed_prefix`，再由[Cr12ReviewedUpdateBindingV1](../../../assignment_cr12_event_training_adapter.py) `execute_once` L267–301调用`execute_real_isaac_single_transaction_v1`，复用原R5/R3/R4 reviewed事务。完成后仅导出Actor W1/probes；没有调用完整checkpoint save/load。

安装HARL实读路径：`C:/isaacenvs/isaac45_harl/Lib/site-packages/harl/algorithms/actors/happo.py`。其L76–80、L118–126是stock active-mask/advantage行为；不能把stock API推定为当前DVM实现。当前链使用HARL模型/optimizer，并由项目reviewed actor/factor/critic实现管理DVM和事务。旧`_cr12_event_learning_backend.collect_learning_episodes`与L3 K8/T2048 profile仍存在，但不由当前shared入口替代单Episode合同。

## 4. 九项协议差异矩阵

| 协议及要求 | 当前实现与证据 | 分类 | 差异与优先级 |
|---|---|---|---|
| ① Episode；动态pair failure；至少一required task不可恢复才真失败 | Authority有episode级failed-pair累计/reset，I2排除failed pair；CR12只提交完成/取消/不可用结果，未提交pair-failure；旧终止按全体task terminal | PARTIALLY_IMPLEMENTED / CONFLICT / NEEDS_RESEARCH_DECISION | P0：确认静态可行pair证据谓词、失败来源及终止语义；P1：native失败→释放→重分配接线。不能把普通取消当永久failed pair。见§5 |
| ② 人工Horizon保留合法截断 | bridge能输出TIME_LIMIT，C有terminated=false/truncated=true历史证据；但shared训练在collector前抛异常 | 评估截断SUPPORTED_AND_RUNTIME_EVIDENCED；训练CONFLICT | P0：最后槽必须提交并参与学习；P1：后续Episode reset。其他M/N预算待定。见§6 |
| ③ 分离bootstrap/trace，timeout用pre-reset状态 | event GAE及terminal sidecar已有；普通/成功终止B链成立；timeout公式有E-GAE CPU证据 | SUPPORTED_CPU_ONLY / PARTIALLY_IMPLEMENTED | P0：修复实际shared timeout transport并确认末状态来源；不要为此重写正确公式。见§6 |
| ④ 固定K完整D12；跨rollout续执行；同buffer跨Episode | shared capacity由H推得、成功后exact-prefix仅878槽；runtime完成才更新；binding总更新数1。通用route有rollover | 当前shared CONFLICT；通用PARTIALLY_IMPLEMENTED | P1，关联P0：固定K采集驱动、terminal/reset与slot0衔接、活动binding跨更新。K值待决定。见§7 |
| ⑤ DVM有效行、active NO_CLAIM保留、零DVM可跳过 | E-B有效3/4行、forced排除；R3支持零Actor skip/factor不变；Critic独立执行 | 常规SUPPORTED_AND_RUNTIME_EVIDENCED；零Actor SUPPORTED_CPU_ONLY | P0核对极端全队零行与checkpoint交互；P2日志细分/样本来源，禁止最低样本门槛。见§8 |
| ⑥ Reward保持ΔC−.004Δτ | ledger有Authority事件身份/episode-task去重、完整D12时长；B和3.6488 | 当前B SUPPORTED_AND_RUNTIME_EVIDENCED；跨Episode PARTIALLY_IMPLEMENTED | P0：保留Horizon末Reward及跨rollout恰好一次，调整有限journal生命周期；不改系数或增奖惩。见§9 |
| ⑦ 连续多Episode与两类完整checkpoint | Actor-only W0/W1；Phase B原子优化checkpoint含weights/Adam/VN/LR进度，但缺RNG/Episode/sample，shared未接 | PARTIALLY_IMPLEMENTED；shared两类MISSING | P1，恢复精确性P0：扩展复用格式与驱动，合法空Adam状态，restart记录。见§10 |
| ⑧ 主确定性/辅随机冻结评估、三主指标、公平统计 | C仅固定W1 deterministic；固定N4 reducer支持完成/删失/AUC，已有成本/事件 | 主部署SUPPORTED_AND_RUNTIME_EVIDENCED；总体PARTIALLY_IMPLEMENTED | P2：通用checkpoint选择、辅助随机模式、episode级多seed/实例/配对统计与baseline；失败AUC尾待决定。见§11 |
| ⑨ full native、headless、长期App、分层日志 | B/C完整native执行有证据；mounted入口明确拒绝headless；无shared长期多Episode循环 | native子链SUPPORTED_AND_RUNTIME_EVIDENCED；headless CONFLICT；长期训练MISSING | P1：headless保任务Camera及reset/续执行；P2日志；P3吞吐优化/可选视频，不能改为简化模型。见§12 |

## 5. Episode/failed-pair：已有机制与实际断点

源码锚点：

| 位置 | 实际行为 |
|---|---|
| [Authority transaction](../../../assignment_lifecycle_transaction_runtime.py) L1553–1564、L1662–1677 | 输入有episode/transition身份；`new_failed=failure & ~failed0`，`updated_failed=failed0 | new_failed`；failure可触发释放，task恢复AVAILABLE、owner=-1 |
| 同文件L1698–1707、L1739–1755 | TEAM_INFEASIBLE使用`updated_failed.all(dim=1)`，即所有机器人维；NO_FEASIBLE_TASKS_REMAIN要求所有task均terminal且非全部完成 |
| 同文件`_enter_episode_rebuild` L3778–3800 | 对选中env清零failed pairs、completion count与reason，推进Episode身份 |
| [I2 decision](../../../assignment_event_policy_decision.py) L569–580 | legal target要求AVAILABLE、无owner、非failed pair、explicit feasibility；仅needs且有合法target为policy row；空候选只forced NO-OP |
| [CR12 adapter](../../../assignment_cr12_execution_adapter.py) `record_pending` L356–376，`_validate_report` L441–499 | 仅接受completed/cancelled/completed_unavailable；输出completion、release、unavailable。cancelled是Release，不是terminal pair failure |
| [runtime domain](../../../assignment_event_profile_runtime_domain.py) L1575–1603及L1427–1442 | 初始pair-failure为全false；CR12 execution report覆盖completion/release/unavailable，未覆盖terminal_pair_failure_signals |

因此“字段存在”和“原生动态失败闭环存在”是两件事。当前shared `_finish_block`只record completed；异常进入runtime fail/closeout，未成为正常训练的已确认pair-failure→重分配事实。旧共享取消让行能力也不能推出任意动态卡滞恢复已成立。

旧Authority有两处与v0.2不等价：一是“所有机器人失败”不是“所有静态可行pair失败”，静态不可行pair不应被伪造失败来补齐；二是旧Episode要所有task terminal才判不可行，而v0.2允许一个required task被证明不可恢复即终止。现有谓词没有显式“无允许恢复/重新开放途径”的证据。默认同Episode OR累计支持禁用；已追踪路径未发现证据驱动的reopen入口，不能宣称通用恢复已支持。

最小方向：研究者先确定OD03/04，复用Authority/event身份和mask，补足真实失败事实来源及相应判定；不能靠空mask、NO_CLAIM、busy、等待阈值，不能主动穷尽所有机器人尝试。Paper 1全部机器人可用，旧UNAVAILABLE代码保留但不纳入新增故障研究要求。该项当前为P0语义差异、P1接线缺口；未实施。

## 6. Horizon末槽、bootstrap与reset顺序

`_cr12_multi_robot_bridge._finish_block`的实际顺序可直接定位：

1. L435–447捕获真实physical snapshot并构造TIME_LIMIT输入；Authority finalize L449。
2. L451已生成Reward receipt；L468–470记录完整business block。
3. L483–493：如果truncated且completion_count!=4，保存administrative_horizon后抛`AdministrativeHorizonReached`，保留未完成binding，不伪造Release/ACK。
4. 因此不到L499–509的HARL结果、`facade.finish_pending_step`及`learning.complete`；末槽没有走入canonical collector。也不会进入成功后`complete_pending_learning`，异常路径保留失败前缀，`SharedLearningSession.fail` L255–265冻结prefix。

这是确定的源码控制流结论，不是本轮重跑Horizon训练的观察。C本来是无learner的评估，不能把C的1715个业务D12称为1715个训练槽。若当前shared训练走到相同Horizon分支，最后Reward已生成但没有随该槽进入学习buffer；不能只补一个bootstrap flag解决。

通用数学部分可复用：[GAE](../../../assignment_event_gae_returns.py) L346–362严格对应TIME_LIMIT/mask，L374–404统一ValueNorm反归一化并区分普通next value、timeout显式末状态价值及true-terminal零值；L406–418反向GAE。TIME_LIMIT的trace=0，bootstrap=timeout值；普通rollout末端用真实next value，反向递推初始gae=0，因此不泄漏下一batch advantage，虽然普通行的trace张量本身仍可为1。真终止的两个旧reason均零bootstrap；新的不可恢复判定若引入新reason还需同步reason消费者，不能只改字符串。

[event route](../../../assignment_event_learned_route.py) L734–754附terminal历史并经collector写入；[critic buffer](../../../assignment_event_critic_buffer.py) L273–291把reason/timeout字段写transition t，把当前新状态写t+1；L293–339要求完整rollout事件槽后调用event GAE。E-GAE支持通用数学/transport；当前shared成功B支持真终止链，但不补齐timeout原生链。

最小设计须同时处理：末D12提交、旧Episode末状态侧值保留、允许的物理/逻辑reset、terminal history消费/ACK、同buffer下一Episode状态。不得先清owner/binding再构造末状态，也不能用新Episode初态bootstrap。现有“未完成binding拒绝logical reset”是旧单次运行合同，需要设计合法的Episode结束处置；不授权为rollout切割强制释放或绕过Camera/物理正确性。

## 7. 固定K与多Episode buffer：当前答案是否定的

[shared profile](../../../../../../../../scripts/environments/_cr12_shared_learning_profile.py) L54–62将capacity/process/episode limit全部设为business ticks/12，episode_count=1。当前1715是最大Episode容量；B成功后只转移878个有效前缀，不是固定K=878的训练协议。

[prefix seal](../../../assignment_cr12_rollout_seal.py) `seal_completed_prefix` L391–427要求末槽terminal历史及ACK、Episode已逻辑rebuild，boundary L56–69要求active requests/live bindings/pending receipts等为0、Camera OFF。shared [update adapter](../../../assignment_cr12_event_training_adapter.py) L184–193要求恰好一个完成Episode，L105把progression设为0/1总更新；shared session L191拒绝第二次更新。runtime L1291–1294又要求`_complete`。这些都是当前终止后一次更新设计，不能原封不动迁移为每K槽更新。

通用[event route](../../../assignment_event_learned_route.py) `finish_rollout` L775–876已有保留final bundle/RNN/mask、critic.after_update、terminal ledger reset、新Actor storage slot0重建的能力；R5受控证据也有正确rollover顺序。当前shared开启prefix transfer、绕过该常规finish回路进入reviewed seal，并非“已有after_update所以连续训练已支持”。

同buffer表示多个Episode的基础已经存在：每槽绑定Episode generation，terminal dones切断mask/RNN，末状态通过独立侧信息处理；Reward去重亦含Episode键。但当前bridge `reset` L155–169仅逻辑rebuild，明确不做新physical Episode；且只允许final team terminal一次。没有shared多Episode物理reset、填满剩余K、跨更新保留活动Camera/session的实际驱动证据。

最小方向：复用canonical每槽采集与reviewed更新核，分离Episode boundary和rollout boundary；让固定K完整槽触发更新，让真终止/Horizon触发合法Episode reset并继续填槽。更新期间保持实际owner/Claim/Binding和session，完成更新后继续执行。按v0.2新合同修改旧一次性边界，不叠加例外或引入第二套Authority。K、H配置仍依OD01/02，不能由旧L3 K8或容量2048代定。

## 8. DVM、零样本Actor与学习日志

[I3a collection](../../../assignment_event_actor_collection.py) 保留historical observation/mask（L278–283），`collect_event_policy_proposals_v2`的deterministic缺省false（L533），实际Actor调用位于L654；forced rows由canonical forced ID散射。I2 L571–580保证仅NEEDS_ASSIGNMENT且有合法task候选进入DVM；在该窗口选择NO_CLAIM仍然是有效行。

E-B直接证明原生forced行与Actor样本分离，`SharedLearningSession.data_admission` L173–186保存active DVM/NO_CLAIM/forced统计并明确`no_minimum_sample_gate=True`。Critic覆盖878完整D12，不能仅取7行训练Critic。

零DVM已有具体机制，不应报告成全无实现：

- [advantage normalization](../../../assignment_event_happo_policy_math.py) L347–358在count=0时返回零数组、mean/std=None、`zero_valid_skip`，没有空集均值除零。
- [reviewed Actor sequence](../../../assignment_event_training_actor_mutation.py) L898–925在expected_steps=0时不调用Actor backward/step，factor transition标记skipped，保留此前其他Actor积累的factor后继续下一个Actor；L929–939跳过empty loss minibatch，仅active&DVM进入loss。
- [R5 transaction](../../../assignment_event_training_full_transaction.py) L953–993分别执行Actor和Critic序列并计数，Critic/ValueNorm不依赖某一个Actor有样本；成功后shared adapter L289–295推进一次update进度。

E-R3/R5是受控CPU验证；B的两个Actor均有样本，因此不能宣称B覆盖了某Actor整rollout零DVM，更不能证明连续全队零DVM、Critic-only多更新与恢复路径已验证。该极端组合为`INSUFFICIENT_EVIDENCE`，建议未来做定向最小验证，不设最低样本数门槛。还要处理§10的空Adam checkpoint冲突。

现有update日志有各Actor有效数/NO_CLAIM、loss、gradient、factor摘要、step向量、Critic/VN与returns统计；S2需要的逐行return/V/advantage/factor没有完整保存。`committed_slots.jsonl`有transition_key/raw/effective/logprob/Reward，`actual_dvm_probes.json`有obs/mask，但本轮未发现完整的正式训练分层日志：缺每update Episode来源汇总、forced Continue与forced NO-OP细分、有效比例、逐行学习信号关联，以及多update/Critic使用量的统一记录。属于P2日志接线，不授权扩大观察维度、修改Reward或加门槛。

## 9. Reward：保留数学，改进连续采样接线

[Cr12TeamRewardLedgerV1](../../../assignment_cr12_learning_contract.py) `complete_transition` L176–200只接受真实Authority finalized outcome及完整D12；L219–242核对完成事件owner、episode/transition、consume token，按`(env, episode, task)`去重。L234–235用`control_decimation × physics_dt_seconds`计业务时间，结合L184–185的精确tick跨度，当前每D12=0.1秒，Reward为`ΔC−0.0004`。B的878槽及4次Complete得到3.6488，符合公式。

公式没有pair failure/Release/NO_CLAIM额外项；占用/工作均衡也未加入Reward。去重含Episode identity，不能误报“task ID重复跨Episode必然冲突”。不过ledger `_receipts`受max_transitions容量限制（L107–124、L150–162），shared把它绑定本次单Episode容量；连续rollout需明确journal滚动/归档与恰好一次消费，避免遗漏或重复。真实多Episode重复task奖励尚无本shared运行证据。

Horizon末槽Reward生成但未提交已见§6，是数据链P0缺口，不是系数错误。不可恢复早停缩短时间罚项的目标影响保持OD14，不能擅自增失败惩罚或鼓励更快判失败。

## 10. Checkpoint：可复用Phase B，但不是完整S3续训

当前shared只调用Actor `save_snapshot(W0/W1)`。保存manifest中的progression或初始化seed不等于保存当前Critic/Adam/ValueNorm/RNG。R归档保留，不对旧W1补写不存在的优化状态。

[assignment_optimization_checkpoint.py](../../../assignment_optimization_checkpoint.py)提供可复用基础：

| 位置 | 已有能力 | 与v0.2的差异 |
|---|---|---|
| `OptimizationCheckpointBoundaryState` L65–100 | 校验事务/optimizer/VN完成，无partial、active backward/step/load或poison | 不含Episode终止、unused rollout或restart语义；不能仅用clean()构造值代替真实边界 |
| `OptimizationProgressionState` L170–222 | completed/next/total update及线性LR位置 | 没有Episode/sample计数 |
| `save_optimization_checkpoint` L510起，L565–607组件manifest | Actor/Critic state_dict、Adam、ValueNorm adapter、progression、semantic config | state coverage没有RNG；semantic config不能代替当前RNG状态或完整运行进度 |
| L608–632 | staging目录readback验证后os.replace发布immutable generation，再原子更新latest pointer | E-CKPT仅证明历史CPU保存/故障注入范围，shared没有调用 |
| `load_optimization_checkpoint` L805–891 | mutation前严格验证，组件备份及失败rollback | 无shared新Episode启动/中断标记，未支持两类checkpoint调度 |
| `_validate_adam_state` L407–412 | 要求optimizer.state已填充 | 首次若某Actor一直零DVM，Adam合法空state会被拒绝，与“不得最低样本门槛”的S3场景冲突 |

本轮在该checkpoint模块中检索RNG/random及Episode/sample计数没有相应存储恢复实现；manifest允许组件集合（L727–728）也没有RNG组件。shared模型构造会seed CPU default generator，CUDA时另seed全部设备；Actor顺序用固定ORDER_SEED。正式训练实际用到的Python/NumPy/torch CPU/CUDA/独立Generator等需按真实用途识别保存，不能仅列seed，亦不要求恢复未使用的随机源。

E-CKPT证明已有优化状态保存和恢复能力，分类`SUPPORTED_CPU_ONLY`；完整v0.2格式/调度是`PARTIALLY_IMPLEMENTED`，当前shared两类checkpoint调用为`MISSING`。E-CKPT-LIMIT明确旧R6没有真实续训，故不宣称shared native恢复成立。

最小方向是扩展原格式/adapter和既有进度管理，支持合法未初始化Adam状态，增加实际RNG、Episode/sample及必要配置/code身份，接入真正完整rollout更新边界。严格边界类型还需Episode结束且无未用partial；优化状态类型允许Episode活跃，保存不reset，进程中断恢复时开新Episode并记discontinuity。无需精确恢复旧physics/Binding/Camera，也不能把中断标成Complete、Horizon或Reward。不得为满足旧Adam验证而伪造训练step或要求每Actor先有样本。

## 11. 冻结评估与论文统计

[_cr12_shared_frozen_policy.py](../../../../../../../../scripts/environments/_cr12_shared_frozen_policy.py) L7固定原B目录，`snapshot_identity` L18–35要求该一次真实B的W1/update/progression身份；`select` L130–149只对DVM调用`deterministic=True`并核对RNG不变。E-C支持严格冻结、无optimizer/critic训练对象、零更新及权重不变。它是B-W1验证专用provider，不是任意训练checkpoint的正式评估入口。辅助stochastic模式当前不受该合同支持，不能绕过守卫就称实现。

[_cr12_shared_evaluation.py](../../../../../../../../scripts/environments/_cr12_shared_evaluation.py) `reduce_trace` L115起按单E1/M2/N4归约；L313–323按distinct Complete计算C及阶梯积分，成功延拓到H、不完整不足H返回unknown；L360–369保留makespan null/右删失/AUC，L370–376保留成本、phase/ownership时间与lifecycle计数。C已实际产出三主指标相关证据。N固定为4，未来其他固定N要改配置接线，不能直接沿用分母4。

现有phase/ownership时间是工作量基础数据，不等于已实现研究定义的有效workload balance。已存在原nearest/solver及原Authority/Resolver路径可以复用，但B一次训练/C一次评估不是fair baseline结果；没有当前正式多seed/多实例、配对比较、训练/验证/测试拆分、模型选择、policy baseline与lifecycle ablation矩阵及聚合统计证据。

建议P2接线：checkpoint参数化与主/辅模式明确分开；按Episode保存终止/删失和三主指标；用共同实例/条件做配对比较，保留失败与等待；独立设计policy和lifecycle两条实验轴。不能关闭安全机制削弱baseline，不把DVM行数当样本数，不由W1表现选择更有利评估模式。不可恢复早停AUC尾规则仍为OD12，现有unknown语义不应被默认为零填充。

## 12. 原生训练、Headless和长期资源

E-B/E-C证明当前真实articulation/PhysX、base/arm反馈、task Camera/RGBA、Authority Complete链已有原生基础。学习模型在CPU上计算不等于环境是CPU简化模型；必须保留完整CR12 native环境作为正式采样源。

[mounted entry](../../../../../../../../scripts/environments/run_cr12_mounted_transfer.py) L104–122用AppLauncher，L129–137校验effective startup时明确拒绝`headless=True`，同时要求enable_cameras；L138–141还依赖真实window startup。现有选项可被parser解析，不等于headless训练已实现。需要按新的正式训练合同调整入口与其直接消费者，并验证task Camera仍取得真实RGBA，不能只关闭相机使headless“能跑”。该正确接线是P1；GUI观察和视频、吞吐优化是P3。

bridge reset明确logical-only且一次，runtime成功后seal/stop；单App长期多Episode、Horizon后继续、跨rollout active session、长期关闭都未建立。B的进程资源关闭结果不推导物理停止；C关闭预留点force、App.close返回未观察，须保留事实。设计长期循环时复用原owner/controller/camera资源管理，正常Episode reset与App退出分开，不重建第二套系统。

现有日志为一次证据密集运行设计，`SharedLearningSession.probes/ledger`累计且会写完整probes；正式长期运行需按协议分层控制量。保留决策与学习信号可追溯性，不默认永久记录全部高频raw。可选视频另在冻结确定性评估中用offscreen观察Camera及真实事件/时间编码，不参与任务Complete/Reward。

本轮没有性能测量。未来测量应分别给出完整native每D12/每Episode业务量与墙钟吞吐、Physics/Camera/控制/update/IO开销、CPU/GPU/显存和reset成本，再评估并行度/云预算。不能把B/C调试墙钟作为云估算，也不因成本改用简化执行模型。

## 13. 六个明确问题的回答

| 问题 | 结论 |
|---|---|
| 当前是固定K还是completed-prefix？ | shared是有H容量上限的单Episode完成前缀，B为878；通用rollover存在但未接成shared固定K循环 |
| Horizon能学习吗，pre/reset/bootstrap/Reward怎样？ | 当前不能完整进入shared学习；Reward与pre-reset sidecar已形成，collector之前抛异常；event GAE可复用，末槽transport/reset必须补接 |
| 同buffer可否跨多个Episode？ | generic存储/identity/terminal mask有基础，shared入口不支持；没有真实shared多Episode填满K证据 |
| 零DVM Actor的factor/Critic/VN/step/progress怎样？ | reviewed Actor可零step跳过并保留factor，CPU已有单Actor证据；Critic/VN有独立段，进度按完成update推进。全队零行与多更新/恢复组合未验证，且旧checkpoint拒绝空Adam |
| 两类完整checkpoint是否已有？ | 通用优化组件原子保存CPU已有；shared只有Actor快照。RNG/Episode/sample、两类边界/恢复restart及shared调度未完成 |
| 长期native App/reset/续执行/headless Camera是否具备？ | native单次链成立；shared reset仅逻辑一次、完成即停，headless被显式拒绝；长期能力尚缺 |

## 14. 最小必要实施设计顺序与研究决定

**可以进入最小必要实施设计阶段，但本轮停止在审计；不自动开始实现或训练。** 不需要全面改写HARL，不以历史一次性合同要求强制所有新rollout都在无binding状态更新。

1. 先由研究者审查协议与P0差异：OD03/04不可恢复和reopen证据，OD12 AUC尾规则，确认Horizon与断点restart语义。固定K/其他M/N预算/实验参数继续留开放项；不把“所有开放项都填完”新增为统一硬门槛，可先设计不依赖具体数值的接口。
2. 设计Episode/rollout/终止数据边界：补完整Horizon槽、保留pre-reset terminal sidecar，复用event GAE和canonical collection；区分reset与固定K更新，明确partial D12不补齐、已用/未用样本身份。
3. 接连续shared训练驱动：复用原Runtime/Authority/Resolver/Camera/Controller，完成真实多Episode reset、固定K滚动、活动binding跨update。核对零DVM/Critic-only路径及计数，按明确研究语义接失败事实；不强制Claim、不新增最低样本数。
4. 扩展并接入Phase B优化checkpoint：全部实际状态、合法空Adam、两类保存边界、restart/discontinuity；不保存或声称精确恢复旧物理轨迹。同步必要headless训练入口与task Camera正确性，避免后置到云端才发现接线问题。
5. 完成分层训练/评估日志与任意目标checkpoint的冻结主/辅评估，按固定M/N建立公平baseline/ablation和Episode级统计方案。
6. 待未来授权后做与改动匹配的最小CPU/短native确认，再决定长训练与云吞吐测量；性能优化、视频展示后置。本轮没有执行这些建议。

八项审计结论对应如下：

| 要回答的事项 | 判断 |
|---|---|
| 正式训练前必要缺口 | Horizon学习数据、固定K/多Episode/reset、失败语义及实际来源、完整checkpoint/进度、正式headless及评估接线 |
| 可直接复用 | Authority/resolver/event身份、I1/I2/DVM、原HAPPO模型及reviewed更新核、event GAE/terminal transport、checkpoint原子发布/rollback、原Runtime/Camera/Controller、指标归约 |
| 数学/Buffer层差异 | 无证据要求重写GAE；需保证末槽/边界/rollover与reason消费者正确；不可恢复语义变更需研究定义后覆盖相关数学入口 |
| 接线层差异 | 当前one-shot seal/update/reset改为连续驱动、失败事件、checkpoint保存恢复与headless task Camera |
| 实验统计/日志差异 | 逐Actor/逐Episode来源、学习信号、主辅评估分离、多seed/实例/数据拆分/公平对照、有效workload定义 |
| 可延后工程 | 云实例选择、性能优化、可选视频；必要headless/RGBA正确性不能整体列为可延期优化 |
| 需要研究者决定 | 协议OD01–OD14全部保留；具体K/H、证据谓词/reopen、零DVM极端接线、checkpoint频率、超参数、统计/baseline、云预算及AUC尾不擅定 |
| 是否进入最小实施设计 | 建议审查后进入；当前状态AWAITING_GPT_REVIEW，既非正式训练ready也非实施授权 |

## 15. 交付检查、未执行项与提交建议

本轮交付两份核心文档及两处导航前插。文档检查只验证目标文件、链接、协议hash、差异范围、原文件保留和Git index状态；不运行生产代码测试或训练来为只读审计制造新证据。任何未能确认的关键实现均按上述分类保留，不推断PASS。

实际检查结果：两份核心文档共46个本地链接及顶部导航4个新增链接全部可解析；协议SHA256与§1一致。起点记录的19个文件中，模型归档8文件、历史报告、S2脚本、AGENTS及Git规则内容hash均保持；两份导航的原始字节后缀与起点hash一致，证明只前插。本轮`git diff --check`通过、index仍空、HEAD未变；状态仅增加本日期文档目录，原S2未提交项保留。Git提示既有行尾转换规则，未据此改写历史文件。

未修改生产代码/config/tests/模型/忽略规则；未修改S1/S2/B/C历史正文；未复制S2产物；未训练、生成W2/checkpoint、启动Isaac、复跑B/C、多seed/baseline/消融、云迁移、视频录制或Git写操作。日志目录继续ignored，S2原未提交工作保留。

推荐commit message（仅建议，由用户自行选择本轮文档路径手动提交，S2文件独立决定）：

```text
docs(mrta): document S3 protocol v0.2 and read-only implementation gap audit
```

**本轮到此停止，等待GPT独立审阅及用户后续授权，不自动进入S3实现或训练。**
