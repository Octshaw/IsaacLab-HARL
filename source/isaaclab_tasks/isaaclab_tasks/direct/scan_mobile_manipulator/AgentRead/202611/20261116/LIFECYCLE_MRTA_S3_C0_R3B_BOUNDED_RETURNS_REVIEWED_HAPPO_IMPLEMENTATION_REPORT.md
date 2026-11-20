# S3-C0-R3-B：容量 Returns/GAE 与 Reviewed HAPPO CPU 优化实现报告

日期：2026-11-16，Windows 本地时间。状态：`S3_C0_R3B_BOUNDED_RETURNS_HAPPO_CPU_PASS` / `AWAITING_GPT_REVIEW`。

本轮已将新版容量历史绑定到原 Reviewed R3/R4/R5，完成真实 CPU Actor/Critic backward、Adam、ValueNorm、顺序 Factor、S0–S10 与 Optimization Progression。证据分类为 `CPU_BOUNDED_REVIEWED_UPDATE_PASS`。所有 Reward、D12 物理报告、Episode 切换均来自明确标注的 CPU fixture；不可恢复终止使用既有合法受控 DTO。这不是 CR12 native 执行或正式训练结果。

## 1. 起点、范围与保留

- 仓库 `E:\Project\IsaacLab_HARL`；branch=`main`；起点 HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`。
- index 为空；tracked dirty 为 `TASK_PROGRESS.md`、`REPORT_INDEX.md`；已有10个 untracked：R1/R2/R3-A 的4个生产模块、3个测试、3份报告。
- 读取当前任务、AGENTS、导航、前序协议/报告以及实际 Reviewed 源码和安装的 HAPPO、VCritic、ValueNorm。Phase B R7 最终关闭报告的 DVM/Factor/returns/terminal 语义仍是复用依据，没有重开旧阶段或全仓审计。
- 对起点19份相关文件保存内存 SHA-256 基线。除授权重构的 R1 representation 与前插导航外，其余源码、测试、AGENTS、S3协议及历史报告保持原字节。原报告正文未回写。
- 无 Git 写操作、Isaac/AppLauncher、GPU训练、checkpoint IO、安装包改动、原生场景/Authority/Resolver/Reward/controller/camera/config/权重改动。

下文 `T/` 表示 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`。

| 本轮文件 | 改动 |
|---|---|
| `T/assignment_bounded_policy_representation.py` | 从既有 current 投影抽出共用纯 Critic block kernel，新增数字投影入口；原 current 合同保留 |
| `T/assignment_bounded_policy_returns.py` | 新增采集前学习绑定、容量 timeout value、原 Event GAE 调用 |
| `T/assignment_bounded_policy_update.py` | 新增明确版本的容量配置/typed inputs/plans/rollover 绑定，调用原 R5 |
| `source/isaaclab_tasks/test/test_assignment_bounded_policy_update.py` | 新增10组真实 CPU 定向测试 |
| 本报告、`TASK_PROGRESS.md`、`REPORT_INDEX.md` | 一份主报告及最小前插导航 |

R2 models/actions、R3-A history及三个旧测试均未改。原 Event GAE、训练 plans、Actor/Critic mutation、Full Transaction 与安装 HARL 全部未改。R1/R2/R3-A 的入口和既有回归保持。

## 2. Capacity Terminal Projection 与值来源

`_project_critic_blocks` 由原 R1 padding 原位抽取。current 与 terminal 都调用它；descriptor、block layout、实际数值归一化、前缀映射和 sentinel 规则只有一份。`task_ownership` 的 UNOWNED 列从 M_actual 移至 M_max，`current_robot_owned_task` 的 NO_TASK 从 N_actual 移至 N_max；补零后追加 R/V。

`project_bounded_critic_values` 消费 actual Critic 数字、原 source snapshot 的 scale/descriptor，以及显式 actual/capacity 身份。它是纯数字接口，不生成或伪装 terminal current snapshot。Terminal 的权威来源检查由 `BoundedLearningRollout.freeze_returns` 完成：R3-A correlation、完整 source namespace/env/episode/transition key、retained facade sidecar 的 pre-reset publication identity、actual mapping 均保持。

学习绑定在首个 history slot 之前建立，捕获原 `EventRolloutCriticGuardV2`、独立 Actor 参数版本及完整 ValueNorm 状态摘要。`append` 使用该 Critic 为当前容量状态实际计算 value，然后调用原 R3-A append。故不能把旧 R3-A 测试中人工填入0.5的已完成 buffer，事后声称具有当前 Critic 采集证明；本轮生成了新的真实 value CPU history。

当前接口沿用已有非 recurrent profile；没有捏造缺失的 recurrent 历史。Critic/Actor 参数或 ValueNorm 在采集/returns冻结前改变会拒绝旧数据解释，这是训练数学身份要求，不是新增物理执行门槛。

`freeze_returns` 先逐一投影、真实 forward 所有 TIME_LIMIT，再评估 K 末真实 next current value；所有来源和 forward 完成后才写 timeout 数值及 ready。没有把未计算的0占位直接改成有效值。真正终止不评估 terminal bootstrap；其0由原 GAE reason 路由产生。终态 DTO、实际 canonical M/N 和 source Critic 数字不改。

主测试容量4/8：Actor381维、Critic377维、动作9；实际 M2/N4→M3/N5。10/300仍为候选，19751/19741/301 表示及57,562,377参数构造由原 R1/R2 回归继续验证；本轮没有对10/300执行反向传播。

## 3. 原 GAE/ValueNorm 语义

新绑定明确调用 `EventOnPolicyCriticBufferEPV2.compute_event_returns`，继而调用未修改的 `compute_event_gae_returns_v2`。R3-A history-only 公共方法仍拒绝直接 returns/update；R3-B 通过显式学习能力使用父类实现，没有放宽旧 canonical collector 的类型验证。

Critic 输出和 buffer value_preds/timeout values 保持网络归一化尺度。原 GAE 在同一个未变的 ValueNorm snapshot 下反归一化一次，生成原 Reward 尺度的 deltas/returns/advantages。Actor normalization 使用该冻结 advantage；Critic 原始 target 为 `returns[:-1]`。R4 后续按原机制更新共享 ValueNorm、归一化 target并执行 Critic loss；不会用更新后的统计重新解释旧 rollout value。

| 边界 | 实际接线 |
|---|---|
| NONE | 下一状态 bootstrap，当前片段 trace 继续 |
| SUCCESS / 受控不可恢复终止 DTO | bootstrap=0，trace=0 |
| TIME_LIMIT | 原 Episode pre-reset 容量 Value，trace=0，拒绝 autoreset 初态替代 |
| K末 Episode 继续 | 使用真实 next value；反向递推从本批边界结束，不发布 Episode terminal/reset/release/claim |

主测试 ValueNorm 预置样本 `[2,6]`，mean=4、variance=4。实际 timeout normalized Value=`0.4538479447`，GAE 使用的原尺度 Value=`4.9076957703`。测试用同一更新前真实 Critic 比较旧 terminal 与 autoreset 后状态，Value不同；也独立手算两个片段的 returns，验证 A 的 trace 不进入 B、K末 bootstrap 和单次反归一化。另有两个不同 source 同时产生相同实际 terminal 三元组的测试，两者各自 bootstrap且 trace 均停止。

## 4. Typed Reviewed 输入与双层身份

`BoundedReviewedUpdate` 检查确切 `BoundedActorSlotStorage` 类型、完整 K cursor、capacity shape、sample_present，以及每槽原 R2 sample 中的 obs/raw/logprob/historical mask。然后构造原 `B2R3ActorInputsV1`、`B2R4CriticInputsV1`、Actor/Critic Plans、Frozen Inputs 和 Full Update Plan，最终调用原 `execute_full_learner_transaction_v1`。

复用原 `_resolved_config` 验证 live 模型超参数，随后显式标记 `bounded_reviewed_config_v1`、`dimension_domain=policy_capacity`、capacity schema和history manifest digest。这里 resolved_M/N=4/8 是学习空间，不赋给 actual canonical identity。每槽 journal/manifest继续保留actual实体、有序映射、behavior版本、来源与生成号。Actor flatten仍为 `k=t*E+env`，没有压缩后改变时间对应关系。

原 R5 terminal ledger审计键只有 `(env,episode,transition)`，不含 source namespace。新版本绑定以首次出现顺序为 `(namespace,env)` 建立可逆的 transaction environment index，记录完整四元原键↔三元审计键对应表；episode/transition不变。这一 index 仅用于跨来源 terminal ledger审计，**不是训练张量 env 下标，也不覆盖 canonical env ID**。Actor/critic共同时间索引仍为真实 E。冲突测试证明两来源同一三元组不会折叠；旧 R5 对重复、缺失与不匹配键的验证照常执行。

## 5. Actor样本、顺序Factor与空Actor

sample_present严格取 R∧DVM∧ProposalPresent。主动 task 与主动 NO_CLAIM均入 Actor；forced continue/noop、inactive均不入。原 R2无样本 raw=-1/logprob=NaN保留在原证据，R3-A安全中性训练载荷继续保留。更新只在选择真实索引后调用原 Actor evaluate/loss/ratio；测试观察每次实际 evaluate 的 obs/action/mask，逐值等于正确的历史子集。

容量 NO_CLAIM=8、A的 resolver NO_CLAIM=4；训练仍使用8。主测试实际task选择为2。后续mask或effective action没有替代行为输入。优势使用原 `normalize_event_policy_advantages_v2`，含singleton及zero_valid_skip既有规则。

原 ActorOrderFreezer 按完整四Actor抽取顺序 `(0,1,3,2)`，没有删去空Actor。原 R3 先评估segment-before logprob，完成当前 Actor 优化后评估segment-after；原 full-index factor函数只在DVM行计算 `exp(after-before)`，其余比率为1。它与PPO相对behavior logprob的importance ratio保持独立。

测试捕获原 Factor 函数的真实输入/输出并逐槽验证累计等式；跳过Actor 1/3时已有非单位 Factor保持。Actor 2在前两个槽不存在，第三槽有真实样本，第四槽 forced continue，仅第三槽改变Factor。

## 6. 真实 CPU 优化结果

主事务 K=4、E=1、capacity4/8、M2/N4→M3/N5。保持原 `[256,256]` 网络、profile学习率和PPO/ValueNorm设置，Actor/Critic各1 epoch、1 minibatch。Reward为 `[0.2,0.5,-0.1,0.8]` 的受控CPU数值。

| 项目 | 实测 |
|---|---|
| Actor有效样本0/1/2/3 | `[3,0,1,0]` |
| Actor真实backward / Adam step | 两者均 `[1,0,1,0]` |
| Actor0最大参数变化 | `0.0004999911762` |
| Actor2最大参数变化 | `0.0004999975208` |
| Actor1/3参数变化 | 精确0；Adam state仍空；forward/step trap未触发 |
| Critic样本 | 4个共同D12行，每行一个team target，未复制4份reward |
| Critic backward / Adam step / ValueNorm update | `1 / 1 / 1` |
| Critic最大参数变化 | `0.0004999935627` |
| 更新后的实际Adam step state | 有效Actor与Critic均为1 |
| 完整Factor | `[1.0,0.9704847932,1.2088679075,1.0593349934]` |
| Returns | `[5.5973849297,5.4027881622,7.2092080116,7.3165245056]` |
| Advantages | `[0.6647707224,0.4948010445,1.2842488289,0.7929859161]` |
| 事务/进度 | 原R5 S0–S10成功1次；completed update `0→1`，next index=2；总授权测试update count=1 |

参数向量、Adam state、ValueNorm实际字段和原执行计数均被比较；不单靠PASS字符串或计数。全部Actor零DVM的另一K2事务同样真实完成Critic/ValueNorm各一次更新，Actor全部0步、无evaluate，没有最低有效样本限制。

混合实例的return区间在本fixture分别为A约5.40–5.60、B约7.21–7.32；共享ValueNorm用整个实际batch统计。本轮不据此推断正式场景分布或策略性能，也不做每规模归一化、除以N、额外Reward或采样平衡。

## 7. 消费、rollover与失败边界

一份history只建立一个学习绑定和一份Reviewed计划。原R5 route state负责一次性事务；成功后再调用原事务，在fresh S0检查处拒绝，无参数/Adam第二次变化。OptimizationProgressionTracker仅在完整S10及审计通过后推进；没有新建平行优化permit ledger。

R5顺序保持：Critic rollover→terminal消费ledger reset→所有capacity Actor slot0从最终current状态重建。显式wrapper复用原Critic after_update；R3-A旧公共接口仍关闭。完成的journal和原行为证据、detached训练输入/returns保留供审查；更新过的Critic工作buffer已经rollover，不能再当未消费旧批次使用。新slot0仅存在于rollover资源中，本轮没有启动下一批driver，也不声明原history对象可继续采集。

原R3/R4/R5 mutation boundary及rollback/poison不改。另覆盖backend在**真实Adam修改后、step返回计数前**抛异常：比较实际组件状态，按同一个R5 route的partial mutation规则poison；不伪造已执行step计数。该测试确认参数已变、progression仍0、critic rollover/ledger reset均0，重试拒绝。未出现部分修改时不声称已经优化。R3-C的持久化恢复尚未实现。

## 8. 实际验证命令与结果

所有命令工作目录 `E:\Project\IsaacLab_HARL`。解释器验证实际输出 `C:\isaacenvs\isaac45_harl\python.exe`，exit0：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B -c "import sys; print(sys.executable)"
```

新测试最终执行：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_update.py
```

**10 tests，4.740s，OK，exit0**。真实主事务摘要以 `R3B_REAL_CPU_TRANSACTION=` 输出。最终控制台日志本机留存在 `logs/scan_assignment/20261116_s3_c0_r3b/attempt_05/cpu_update_tests.txt`，该目录受既有Git忽略规则影响，不是fresh checkout随附材料；正式测试源码可复现。

开发期间一次内存compile发现新增source list多余右括号，已修复。新测试前两次分别因测试取ValueNorm状态的模块引用错误、传给原config解析器的`train/algo`字典层级错误在优化前失败；第三次真实优化成功，但Factor evidence字段名断言写错而测试失败。修复测试接口后8组通过，再增加部分修改poison、namespace碰撞及实际forward子集检查，最终10组通过。没有改Loss/Factor/GAE判据获取通过，没有隐藏失败。

| 覆盖 | 结果 |
|---|---|
| T1/T12共同索引、混合actual、capacity typed plans | PASS |
| T2/T4/T5真实pre-reset容量Value、autoreset trap、K末、ValueNorm oracle | PASS |
| T3 success及受控failure DTO | PASS；非原生故障执行证据 |
| T6/T7/T8样本、NaN隔离、历史raw/mask与实际evaluate子集 | PASS |
| T9/T10顺序Factor、partial-presence、inactive/zero-DVM | PASS |
| T11全队零DVM的真实Critic/ValueNorm更新 | PASS |
| T13/T14真实参数/Adam/VN/Progression变化、重复消费拒绝 | PASS |
| 附加来源/失败 | ValueNorm漂移拒绝、冻结input篡改拒绝、namespace碰撞不合并、partial mutation poison PASS |

此前R1/R2/R3-A回归分别运行以下命令，均exit0：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_representation.py
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_actions.py
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_history.py
```

R1 **10 tests / 0.105s**；R2 **12 tests / 7.307s**；R3-A **10 tests / 5.715s**，均OK。旧R2/R3-A的禁止优化陷阱计数仍0。

原Phase B七项定向回归，三条命令均exit0，不启动原生、没有checkpoint IO：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B -c "import sys; sys.path.insert(0,'scripts/environments'); import test_assignment_phase_b2_r3_controlled_actor_optimizer_mutation_factor as t; t.test_authority_and_order(); print('R3 authority/order PASS'); t.test_successful_sequence(); print('R3 real actor/factor/zero-DVM PASS')"
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B -c "import sys; sys.path.insert(0,'scripts/environments'); import test_assignment_phase_b2_r5_controlled_private_full_learner_transaction as t; t.test_successful_full_transaction(); print('R5 real full transaction PASS'); t.test_pre_mutation_failure(); print('R5 pre-mutation failure PASS')"
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B -c "import sys; sys.path.insert(0,'scripts/environments'); import test_assignment_phase_b2_i5b_time_limit_gae_valuenorm_semantics_pure as t; names=['test_i5b_02_autoreset_trap_and_trace_stop','test_i5b_06_valuenorm_on_same_scale_numerical_oracle','test_i5b_08_normalizer_snapshot_mutation_fails_before_commit']; [(getattr(t,n)(),print(n+': PASS')) for n in names]"
```

原R3验证真实sequential更新与零DVM，原R5验证完整事务/模式/rollover及pre-mutation拒绝；I5b验证autoreset隔离、ValueNorm尺度和normalizer漂移拒绝。没有重跑历史全量验收矩阵。安装环境输出已有Gym维护提示，不影响exit0，本轮未升级依赖。

## 9. 收口、未完成项与后续最小方向

四份本轮生产/测试Python通过内存compile与尾随空白检查；`git diff --check`通过，index仍空，HEAD不变。新增文件为untracked，因此另行做其语法/空白检查；没有用仅检查tracked diff替代新增源码检查。起点19份保留检查：仅R1共享kernel授权重构、两个导航前插发生变化，导航原内容字节后缀保持，其余16份原样保留。最终累计两个tracked dirty导航、14个untracked任务文件。

子能力均有实际CPU证据：`CAPACITY_TIMEOUT_BOOTSTRAP_CPU_PASS`、`BOUNDED_GAE_RETURNS_CPU_PASS`、`BOUNDED_ACTOR_UPDATE_CPU_PASS`、`BOUNDED_CRITIC_VALUENORM_CPU_PASS`、`BOUNDED_SEQUENTIAL_FACTOR_CPU_PASS`。

尚未完成：R3-C的完整Actor/Critic Optimizer、合法空Adam、ValueNorm/RNG/Actor-order RNG、Episode/sample/update与capacity/actual身份持久化、strict reload和跨进程恢复。下一阶段应复用原优化checkpoint能力，接入本轮真实状态；本轮仅使用其进度状态类，没有调用save/load。

原Shared CR12 Horizon末槽在collector提交前退出的旧缺口仍存在。C1/C3的native Horizon、固定K持续driver、同App多Episode reset，以及M3/N50原生场景、headless、多seed/baseline均未实施/未验证。混合actual CPU历史不证明单App动态改变机器人数量。候选10/300未冻结，本轮主优化容量4/8也不是新的正式研究规模。

原R5 S10的通用checkpoint eligibility字段仅是事务状态证据，不构成 `FULL_CHECKPOINT_PASS`、`UNIFIED_CHECKPOINT_VALIDATED` 或正式连续训练ready。最终 `S3_C0_R3B_BOUNDED_RETURNS_HAPPO_CPU_PASS / AWAITING_GPT_REVIEW`，到此停止，等待独立审阅，不自动进入R3-C。

## 辅助证据

| 结论/检查 | 文件 | 用途及限制 |
|---|---|---|
| 共用padding与sentinel | [representation](../../../assignment_bounded_policy_representation.py) | current/terminal数字kernel；不制造canonical终态 |
| Guard、timeout、原GAE调用 | [returns](../../../assignment_bounded_policy_returns.py) | 真实CPU学习绑定，非native driver |
| Typed plan、R5、rollover、progression | [update](../../../assignment_bounded_policy_update.py) | 无Loss/GAE/Factor公式复制，无checkpoint IO |
| 十组CPU测试和mutation摘要 | [update tests](../../../../../../test/test_assignment_bounded_policy_update.py) | 真实模型/优化，受控物理与Reward fixture |
| 原history与actual来源 | [history](../../../assignment_bounded_policy_history.py) | 本轮未改 |
| 原returns与数学 | [Event GAE](../../../assignment_event_gae_returns.py) | 本轮未改 |
| 原完整事务 | [Full Transaction](../../../assignment_event_training_full_transaction.py) | 原类型/状态/优化审计保留 |
| 前序历史边界 | [R3-A报告](LIFECYCLE_MRTA_S3_C0_R3A_BOUNDED_COLLECTOR_HISTORY_IMPLEMENTATION_REPORT.md) | 保留当时history-only结论，不回写 |
| 原训练关闭依据 | [Phase B R7 closure](../../202609/20260909/PHASE_B2_R7_TRAINING_UPDATE_READINESS_FINAL_CLOSURE_REPORT.md) | 历史依据，非本轮native运行 |

原始最终CPU日志为上述本机ignored路径；没有新增重复报告、大型raw库存或权重包。
