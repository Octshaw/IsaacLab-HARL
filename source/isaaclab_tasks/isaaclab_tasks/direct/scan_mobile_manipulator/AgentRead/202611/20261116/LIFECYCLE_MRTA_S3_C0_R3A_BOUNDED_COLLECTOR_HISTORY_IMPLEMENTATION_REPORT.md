# S3-C0-R3-A：Bounded Collector 与 Historical Training Evidence 实现报告

执行日期：2026-11-16（机器本地 Asia/Shanghai）。

结论：`S3_C0_R3A_BOUNDED_COLLECTOR_HISTORY_CPU_PASS` / `AWAITING_GPT_REVIEW`。

已将 R2 采样/codec/effective 证据接入版本化固定容量历史存储。小 K=4 CPU fixture 在同一 10/300 capacity 下保存 M3/N50 与 M5/N100，Actor 按统一时间索引对齐，Critic 每个实际环境 transition 只写一次。无样本 NaN 在存储边界被隔离；原始 R2 证据保持不变。Terminal/pre-reset 来源真实进入历史记录，但容量 timeout value 的评估和正式 returns 仍留给 R3-B。

## 1. 起点与文件范围

仓库 `E:\Project\IsaacLab_HARL`，分支 `main`；起点 HEAD `c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`。起点 index 为空，已有两个 tracked dirty 导航、七个 untracked R1/R2 文件。全部保留，不清理工作区或 ignored logs。

本轮只新增三个文件并前插两份导航：

| 文件 | 用途 |
|---|---|
| [assignment_bounded_policy_history.py](../../../assignment_bounded_policy_history.py) | 版本化 Actor/Critic 历史适配、reward 来源、共同时间索引、terminal 来源和 exactly-once 检查 |
| [test_assignment_bounded_policy_history.py](../../../../../../test/test_assignment_bounded_policy_history.py) | 十组 CPU 测试，覆盖用户 T1–T14 及 reward/logprob；T15–T16 另执行原回归 |
| 本报告 | R3-A 主交付与证据边界 |
| [TASK_PROGRESS.md](../../TASK_PROGRESS.md)、[REPORT_INDEX.md](../../REPORT_INDEX.md) | 在原 R1/R2 导航之上最小前插 |

没有修改 R1/R2 模块、测试和报告；没有修改旧 canonical collector、GAE、training plans/mutation/full transaction、Reward Ledger、Resolver、Authority、HARL 安装包、旧入口或模型。没有 Git 写操作，不提供 commit message。

依据：[v0.3 §7 历史数据与时间索引](LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md)、[R1](LIFECYCLE_MRTA_S3_C0_R1_CAPACITY_IDENTITY_VALIDITY_IMPLEMENTATION_REPORT.md)、[R2](LIFECYCLE_MRTA_S3_C0_R2_BOUNDED_MODEL_ACTION_CODEC_IMPLEMENTATION_REPORT.md)。10/300、K=4 均为本轮 CPU fixture 选择，不是正式训练默认值。

## 2. 原 Collector 的复用与隔离

实际审阅发现：原 `EventPolicyActorSlotStorageV2.insert_transition()` 将 next bundle 的 actual M/N 与自身 M/N 严格相等；旧 learned route 还绑定原 proposal envelope、next publication 和 I5 消费顺序。旧 Reviewed HAPPO/full transaction 继续要求原 typed storage、完整 cursor 和身份链。不能仅修改 canonical M/N 获得容量存储。

本轮采用 `bounded_policy_history_v1`：

- `BoundedActorSlotStorage` 继承原 I3 storage 的只读 tensor 属性及 `[K+1,E,...]` / `[K,E,...]` 布局约定，独立初始化容量数组。其 M/N 明确表示 **storage capacity**，`decision_bundle_refs` 仍引用真实 actual I2，未改 canonical identity。
- 原 I3 `insert_transition` 不用于此新版本；新版本入口仅由协调器插入，旧类与旧调用合同不变。
- `BoundedCriticHistoryBuffer` 继承 `EventOnPolicyCriticBufferEPV2` 的原 EP 数组、terminal fields、slot 检查；显式版本化的 `_insert_history` 调用原安装版 EP insertion，再保存原 correlation 的 reason/timeout mask。没有伪造 `EventTerminalCriticEvaluationBatchV2`。
- 直接复用原 `capture_event_learner_transition_expectation_v2`、`attach_event_terminal_infos_to_harl_step_v2`、`correlate_event_terminal_infos_v2`，保留 source publication、generation、terminal DTO key、reason/done 和 sidecar 严格检查。
- 原 GAE 公式、Actor Loss、Sequential Factor、训练更新及旧 terminal collector 不改。

`BoundedHistoryCollector` 是固定 K 数据写入协调器；没有 actor forward、物理 step/reset、学习、checkpoint 或连续 driver 能力。R1 Observation 和 R2 sample/receipt/effective 接口直接复用，没有另一套 padding、mask、codec 或 Resolver。

## 3. 实际入库形状与共同时间索引

调用方显式提供 `buffer_args.episode_length=K`、固定 E、初始 R2 decision、稳定 `source_namespace` 与 `behavior_policy_version`。

| 存储 | 形状/内容 |
|---|---|
| 每个 capacity Actor 的 obs | `[K+1,E,Da]` |
| 每个 Actor historical capacity mask | `[K+1,E,N_max+1]` |
| 每个 Actor DVM / active | `[K+1,E,1]`；active 为 R，DVM 保持原 I2 |
| 每个 Actor raw/logprob/sample-present/category | `[K,E,1]` |
| 集中 Critic share_obs | `[K+1,E,Dc]` |
| 集中 Critic reward / reason / timeout masks | `[K,E,1]` |
| Critic masks / bad_masks | `[K+1,E,1]`，沿原 EP/I5 约定 |
| 历史 journal | 每个 rollout slot 一条，含该 E batch 的 canonical keys 和证据引用 |

本轮 K4/E1/10/300 的 Actor obs 为 `[5,1,19751]`，historical mask `[5,1,301]`；Critic share_obs `[5,1,19741]`、reward `[4,1,1]`。十个 Actor 的 `next_action_slot` 都为4。

每个 slot 记录 `rollout_slot`、`source_namespace`、各 env 的 episode/expected transition key、behavior policy version、schema 和 actual instance/mapping。`append()` 先校验所有输入、来源、cursor 和历史内容，再写一次 Critic 和十个对齐 Actor 槽。重复 slot/transition、乱序、schema 或 mapping 不符在存储变化前拒绝。

`full` / `rollout_boundary` 只表示测试 K 已满，不产生 Complete、Release、Claim、Reset 或 Horizon。K 末端保存实际 next state；继续收集需由后续 driver/事务接线，本轮没有自动清空/rollover。

## 4. 样本资格、分类与 NaN 安全

精确采用：`sample_present = RobotValid ∧ DVM ∧ ProposalPresent`。`ActorHistoryKind` 区分五类：

1. `INACTIVE`：不存在 robot。
2. `FORCED_CONTINUE`：真实机器人继续原 owned task。
3. `FORCED_NOOP`：真实机器人没有新策略决策。
4. `ACTIVE_NO_CLAIM`：Actor 真正采样固定 `N_max`。
5. `ACTIVE_TASK`：Actor 真正采样 task slot。

分类依赖 R/I2 forced masks/proposal presence，不能只看 raw 数字。不存在机器人不会变成 forced row。

原 R2 sample 的 raw=-1/logprob=NaN 原样留在 receipt 引用中。入库时先求真实资格，**只对 valid 索引复制** raw/logprob；无样本训练数组置 raw=0、logprob=0，同时 `sample_present=False`。中性 raw0 不表示选择 task0，不能统计成决策。

没有计算 dense ratio，没有用 `0*NaN` 清除无效项。`selected_samples()` 仅返回真实样本及其完整 `(rollout_slot,env_id)` 坐标、历史 obs/mask/raw/logprob。R3-B 必须据此筛选评估，并回填共同时间坐标上的 factor；非 DVM/Inactive 的贡献应为1，不能重置前序累计 factor。本轮没有实现 factor 更新或改变原 Loss。

即使某 Actor 全 K 无样本，或某 D12 全 Actor 无 DVM，也不伪造样本、不设最低数量门槛，Critic 仍完整入库。

## 5. Raw、Codec、冲突与 Effective 历史事实

每条 `BoundedHistorySlot` 保留原 `BoundedEffectiveResult`，可沿链追溯：

`policy raw / behavior logprob / historical capacity mask → mapping receipt → actual resolver raw / decoded actual → original resolution → authoritative admitted effective assignment`。

入库重核 R2 codec 关系、schema/mapping 和原 resolution raw/decode；effective 绑定仍通过 R2 的 exact resolution/source publication 校验。

测试确认：

- M3/N50 主动 NO_CLAIM 在 Actor Storage 仍为300，receipt actual raw 为50；未覆盖成 actual raw。
- M5/N100 五个机器人同时提 task2，五个 Actor 历史 raw 都保持2；原仲裁/effective 为 `[2,-1,-1,-1,-1]`，冲突输家原 proposal 保留。
- 实际任务 completion 后 next mask 改变，slot t 的 historical mask 不被覆盖。
- 真实安装版 HAPPO 采样的数据进入 Storage 后，用其 stored obs/mask/action 作无梯度 logprob 重评估，与 stored behavior logprob 逐值一致。

## 6. 双层身份、实例元数据与跨规模历史

容量/schema 由初始 R1 Observation 固定；每条历史另存 exact canonical expectation 和原实际证据。`BoundedInstanceMetadata` 按 mapping digest 在本 buffer 内复用，保存 instance/taskset、ordered robot/task records。相邻同实例槽共享同一不可变 metadata 对象，不复制 CSV/资产文本。

稳定 key 为 `(source_namespace, env_id, episode_generation, expected_transition_generation)`；另有 schema/mapping digest、codec version、behavior policy version、reward source ID。不是只用 Python 地址标识历史。内存中同时保留 opaque domain/publication 对象引用作严格校验；同 namespace 不能重新绑定另一个 domain。

正常连续槽要求 next snapshot 是原 facade 返回的 current publication。同实例/Episode 内 mapping 不变。跨实际规模使用显式新的 source namespace，且原 E batch 的 Episode 全部结束后才允许更换；这是当前批量 R1 metadata 的表示边界，不是物理 stop 规则。

测试 journal：

| Slot | 实例/实际规模 | 终止状态 | 历史语义 |
|---|---|---|---|
| 0 | A，M3/N50 | NONE | forced Continue、forced NO-OP、主动 NO_CLAIM；canonical fixture completion 更新后续 mask |
| 1 | A，M3/N50 | TIME_LIMIT | 原 pre-reset sidecar 保留；next 引用 B 初始 Observation |
| 2 | B，M5/N100 | NONE | 五 Actor task2 冲突，原 proposals 保留 |
| 3 | B，M5/N100 | NONE，rollout boundary | 真实 next state 存在；不制造 Episode termination |

Actor3/4 的 sample-present 为 `[False,False,True,True]`；Actor5..9 全程不存在。B 的 task pose 另作偏移，内部 task0 可代表不同位置，旧样本仍使用 A 的映射。

这只是 CPU 离线多实例历史组合，不证明单个 App 动态增减 CR12 或跨 App 传输未消费 rollout。

未来 R3-C 需持久化 namespace/instance manifest、ordered mapping、schema/codec 版本、canonical generation/ledger IDs 与历史 terminal 数据，再通过稳定 key 重建引用；本轮没有序列化、checkpoint 或跨进程恢复实现。

## 7. Reward 与完整 D12 证据

`capture_bounded_reward_evidence()` 提供两个明确来源：

- `cr12_reward_ledger_v1`：必须由原 `Cr12TeamRewardLedgerV1.validate_receipt()` 确认已发行 receipt，绑定原 admitted publication 和对应完成结果；不接收任意 tensor 冒充正式 reward。
- `cpu_canonical_fixture`：必须显式提供 fixture ID，保存受控 reward，并绑定该 R2 effective 结果。

原正式 Ledger 仍固定 E1/M2/N4；本轮没有扩成 M3/N50。大规模历史测试用受控每槽0.25，总 reward=1，只写四个 Critic 槽，没有复制十次。

另用 M2/N4 纯 CPU canonical fixture 实际调用原 Ledger begin/complete/validate：一项 owner-qualified completion、模拟 D12 tick span、reward=`1−0.004×0.1=0.9996`，原 receipt 进入单个 Critic 槽。该测试证明账本到存储的数据绑定，**不证明 PhysX 执行了 D12**。大规模 native reward 来源接线仍未验证。

## 8. Terminal、Truncation 与 Bootstrap 来源

沿原枚举保存：ALL_TASKS_COMPLETED（success）、NO_FEASIBLE_TASKS_REMAIN（不可恢复终止语义）、TIME_LIMIT（人工 truncation）、NONE（普通继续）。Rollout boundary 单独保存布尔值，不增加或重命名 lifecycle reason。

原 I5a transport/correlation 校验 terminal key、Episode/transition、flags、DTO 和 pre-reset sidecar；其 correlation/learner records 真正进入每条 journal。新 buffer 的 `masks[t+1]` 对 Episode 结束置0，timeout 对应 `bad_masks[t+1]=0`，GAE 能据原字段切断 reset 间 trace。

`record.bootstrap_source(env_id)` 明确返回：

| 类型 | 来源 |
|---|---|
| `NEXT_CURRENT` | 非终止的真实 next R1 capacity Observation，含 K 末端 |
| `TIME_LIMIT_PRE_RESET_ACTUAL_V2` | 原 I5 learner record 中 reset 前 actual-domain critic obs及原 canonical 来源 |
| `TRUE_TERMINATION_ZERO` | 原 true-terminal learner record，不提供 bootstrap obs |

重要限制：R1 current snapshot 明确拒绝 terminal evidence；本轮没有伪造 terminal `EventPolicyEvidenceSnapshot`，也没有复制一份 R1 padding 算法。Horizon pre-reset **actual v2** observation 连同采集时 mapping/capacity 身份封存，待 R3-B 通过审阅的容量终态投影/value 接口消费。

因此 TIME_LIMIT 的 `timeout_bootstrap_value_ready=False`；继承数组中的0只是未评估占位，不是 timeout value。新 buffer 的 return/update/rollover 入口不放行；不能直接把它交给旧训练路径当作已有完整 bootstrap。未计算本轮 capacity history 的 return/GAE。

测试中 timeout 的 actual M3/N50 critic sidecar 长度1520；reset 后/新实例 current 数值不同，旧 sidecar 不被覆盖。true success 来自原 canonical CPU completion 路径；NO_FEASIBLE reason 使用明确受控 DTO，见测试修复记录。没有修复或重跑 CR12 native Horizon 在提交前抛错的问题。

## 9. 测试命令与实际结果

解释器先核对为 `C:\isaacenvs\isaac45_harl\python.exe`。从仓库根目录：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_history.py
```

最终 exit code 0，`Ran 10 tests in 4.184s`，`OK`。按语义合并测试，不机械拆成16个函数：

| 用户要求 | 覆盖与实际结果 |
|---|---|
| T1–T4 | Capacity/schema一致、M3/N50与M5/N100固定宽度、十Actor共同slot、每D12一个Critic：PASS |
| T5–T6 | 五类资格与真实样本交集；NaN/-1 原证据保留、训练数组有限：PASS |
| T7–T8 | 300/50双raw、冲突原proposal、状态变化后历史mask不覆盖：PASS |
| T9、T12 | 同实例metadata复用、跨实例不同实际规模、部分Actor随后出现：PASS |
| T10–T11 | success、受控不可恢复reason、Horizon、K边界区分；pre-reset来源保留：PASS |
| T13 | 全Actor无DVM，不调用Actor仍写Critic：PASS |
| T14 | 错schema、错mapping、错policy version、乱序/重复、非法padding raw拒绝，失败前存储未变化：PASS |
| 补充概率证据 | 真实 HAPPO 历史样本无梯度 logprob 重评估逐值一致：PASS |
| 补充 reward 证据 | 原M2/N4 Ledger receipt对应completion进入单个Critic槽：PASS |

首轮运行九组测试时，不可恢复 fixture 尝试用 TEAM_INFEASIBLE 初始化 reset，被原 `reset_task_state` 检查拒绝。没有放宽 canonical 检查。改为沿已有 I5a synthetic-history 方法，使用原 sidecar/audit 类型构造明确受控的 NO_FEASIBLE terminal DTO；source、raw 和 mapping 链仍来自 CPU facade，**该分支只验证终止元数据传递，不证明 Authority 真实产生不可恢复失败**。修复后通过；补充 bootstrap readiness 和原 Ledger 测试后最终十组通过。

大规模 codec/分类轨迹采用 R2 已有受控采样 helper；真实概率证据单独使用安装版 HAPPO。reward、终止条件、模拟 tick、实例切换均是测试数据，没有原生 completion/reward 性能结论。

测试对 Adam.step、Tensor/autograd.backward、ValueNorm.update、torch.save/load 设置失败 trap，调用计数为0。既有 HARL 导入产生 Gym 维护提示，没有安装或修改包。

### T15：R1/R2 原测试回归

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_representation.py
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_actions.py
```

R1：exit0，10项，0.100s，OK。R2：exit0，12项，7.302s，OK（含原四项 I2 回归）；原 M2/N4 145/143/5 保持。没有重写 R1/R2 历史报告中的旧结果。

### T16：六项原 Canonical Storage/GAE 定向回归

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B -c "import sys; sys.path.insert(0, 'scripts/environments'); import test_assignment_phase_b2_i3a_dvm_actor_collection_storage_proposal_envelope_pure as t; names=['test_slot_zero_and_t_tplus1_alignment','test_slot_rejects_shift_and_wrong_current_envelope']; [(getattr(t,n)(),print(n+': PASS')) for n in names]"
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B -c "import sys; sys.path.insert(0, 'scripts/environments'); import test_assignment_phase_b2_i5a_historical_learner_transport_timeout_critic_buffer_pure as t; names=['test_i5a_6_exactly_once_duplicate_before_second_forward','test_i5a_9_buffer_and_source_no_alias']; [(print(n,getattr(t,n)())) for n in names]"
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B -c "import sys; sys.path.insert(0, 'scripts/environments'); import test_assignment_phase_b2_i5b_time_limit_gae_valuenorm_semantics_pure as t; names=['test_i5b_02_autoreset_trap_and_trace_stop','test_i5b_03_reason_mask_mismatch_fail_closed']; [(print(n,getattr(t,n)())) for n in names]"
```

三个命令均 exit0，六项通过。旧 GAE oracle 使用 timeout value10，拒用 post-reset trap999，并验证四类 reason/mask mismatch 拒绝。这里只运行旧纯 CPU 公式回归，没有对本轮新 buffer 执行正式 return 计算或更新。

## 10. 已接通与后续边界

| 项目 | 当前状态 |
|---|---|
| R1/R2历史obs、容量mask、policy raw/logprob | 真正写入版本化 Actor Storage |
| R/DVM/proposal eligibility、五类统计 | 已保存并筛选；无样本载荷安全 |
| actual raw/decode/resolution/effective | 原证据引用进入同slot journal，未覆盖policy raw |
| 集中state/reward/next/reason/timeout | 真正写入原 EP 布局；每env每slot一份 |
| Canonical terminal/pre-reset DTO | 已通过原I5校验并保存，actual来源不变 |
| 容量终态projection/value、末端value、正式GAE/Returns | 待R3-B；当前history-only入口拒绝误用 |
| Reviewed HAPPO typed plans、Actor重评估/factor、优化事务、rollover | 待R3-B；本轮未改变旧类型或数学 |
| 完整optimizer、RNG、progress、历史manifest、跨进程恢复 | 待R3-C；无checkpoint IO |
| 固定K driver、native reset、Horizon末槽、M3场景、headless | 后续C阶段，未实施/未验证 |

本轮没有 Isaac/AppLauncher、CR12 native App、GPU训练、backward、optimizer.step、ValueNorm训练更新、checkpoint save/load、云运行或 benchmark。没有新增最低DVM、NO_CLAIM次数、故障/超时、强制claim/回零、Camera/IK/reward条件或物理停止门控。

## 11. 最终保留检查与停止

两个新 Python 文件通过内存 compile；新增报告链接与空白检查通过；`git diff --check` 通过。HEAD不变、index仍空。起点16份文件/导航原始后缀按 SHA-256 保持，包括 R1/R2 源码、测试、报告、AGENTS 和六份 S3 历史文档。

最终工作区累计：两个 tracked dirty 导航、十个 untracked 文件（原R1/R2七个加本轮三个）；没有其他 tracked 源码变化，历史模型未改，未清理 ignored logs。

下一步先独立审阅新版本历史类型、sample selection、terminal provenance、source namespace 和与旧训练入口的边界。经授权后再由 R3-B 连接容量终态值、typed plans 与顺序优化/factor；R3-C 再做完整持久化。完成本轮后停止，不自动进入下一阶段。

最终分类：`S3_C0_R3A_BOUNDED_COLLECTOR_HISTORY_CPU_PASS` / `AWAITING_GPT_REVIEW`。

## 辅助证据

| 内容 | 定位 |
|---|---|
| 新历史适配、样本选择、reward和bootstrap来源 | [history module](../../../assignment_bounded_policy_history.py) |
| 十组定向CPU验证 | [history tests](../../../../../../test/test_assignment_bounded_policy_history.py) |
| 原I3 storage只读视图/布局 | [actor collection](../../../assignment_event_actor_collection.py) |
| 原EP与terminal字段、exactly-once检查 | [critic buffer](../../../assignment_event_critic_buffer.py) |
| 原terminal DTO/expectation/correlation | [learner transport](../../../assignment_event_terminal_learner_transport.py) |
| 未修改的GAE | [GAE returns](../../../assignment_event_gae_returns.py) |
| 原正式reward receipt/ledger | [learning contract](../../../assignment_cr12_learning_contract.py) |
| R2来源链 | [actions](../../../assignment_bounded_policy_actions.py) |

本文保留实际命令、结果和失败修复摘要；未建立重复报告、权重包或大型 raw 库存。
