# S3-C0-R2：固定容量独立模型、动作 Mask 与双坐标 Codec 实现报告

日期：2026-11-16，机器本地 Asia/Shanghai。

结论：`S3_C0_R2_BOUNDED_MODEL_ACTION_CODEC_CPU_PASS` / `AWAITING_GPT_REVIEW`。

R1 Observation 已实际驱动安装环境中的独立 HAPPO Actors，并经原 I2 mask、双坐标 codec、原 Resolver 接口验证。10/300 模型构造一次，M3/N50 与 M5/N100 使用同一组模型对象。CPU fixture 还验证了原 Authority/facade 的 effective assignment 与原采样 receipt 的关联；这不构成 CR12 native 或训练验证。

## 1. 起点、保护与改动文件

仓库 `E:\Project\IsaacLab_HARL`，分支 `main`，起点 HEAD `c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`。起点 index 为空，有 R1 遗留的两个 tracked dirty 导航和三个 untracked 文件：R1 表示模块、R1 CPU 测试、R1 实现报告。它们全部保留。

本轮增量：

| 文件 | 变化 |
|---|---|
| [assignment_bounded_policy_models.py](../../../assignment_bounded_policy_models.py) | 新增容量模型工厂及集中 Value forward |
| [assignment_bounded_policy_actions.py](../../../assignment_bounded_policy_actions.py) | 新增 I2 mask lift、DVM 采样、codec receipt、原 Resolver 边界和 effective result 关联 |
| [test_assignment_bounded_policy_actions.py](../../../../../../test/test_assignment_bounded_policy_actions.py) | 新增 T1–T12 CPU 验证 |
| 本报告 | 新增实现、运行结果与边界说明 |
| [TASK_PROGRESS.md](../../TASK_PROGRESS.md)、[REPORT_INDEX.md](../../REPORT_INDEX.md) | 在 R1 既有修改之上最小前插 R2 交接与主报告导航 |

R1 源码、测试、报告不改；旧模型工厂、I2、ProposalAdapter、learned route、训练模块、原 Shared M2/N4 入口和安装的 HARL 均不改。没有 Git 暂存、提交或其他写操作，不生成 commit message。阶段提交改为由用户在较大模块完成后统一决定。

依据：[v0.3](LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md) §5–6 与 [R1 实现报告](LIFECYCLE_MRTA_S3_C0_R1_CAPACITY_IDENTITY_VALIDITY_IMPLEMENTATION_REPORT.md)。方案 B 已确认；10/300 仍只是测试候选容量。

## 2. R1 复用与模型构造

`build_bounded_policy_models(observation, model_args, device)` 使用真实 R1 `BoundedPolicyObservation.capacity` 与 `schema_identity`，从 `PolicyCapacity.actor_dimension / critic_dimension / action_dimension` 构造：

- Actor `Box(Da)`，集中 Critic `Box(Dc)`，动作 `Discrete(N_max+1)`。
- 按 capacity slot 顺序创建 `M_max` 个独立安装版 `HAPPO`，每次 deep-copy 参数字典并调用真实构造函数，各自拥有 `StochasticPolicy` 参数与 Adam optimizer。
- 单个安装版 `VCritic`，输入为 `semantic_share_obs`，不拼接 Actor rows，不添加 Actor identity。
- `share_param` 必须为 False；模型进入原 `prep_rollout()` / eval 状态。工厂不自动 seed，seed 由调用方管理。
- 模型绑定容量和 schema，不绑定某个 actual M/N；消费 Observation 时检查容量、schema 与 device 一致。

没有另写 Padding 或 v2 字段清单。`BoundedPolicyModels` 仅保存模型、空间、RNN shape 与 schema 元数据，不是新的 runner/config manager。

超参数直接来自现有 `Cr12LearningProfileV1.model_args()`；测试确认 `Cr12SharedLearningProfileV1.model_args is Cr12LearningProfileV1.model_args`。保持 `[256,256]` MLP、ReLU、feature normalization、orthogonal initialization、gain=.01、非 recurrent、lr/critic_lr=.0005、Adam eps=.00001，以及原 PPO/entropy 配置。没有为减小容量成本改变网络。

`bounded_policy_values()` 在 no-grad 下直接调用原 Critic `get_values()`，每个 env 输出一个 value；未创建或更新 ValueNorm，未计算正式 GAE。

## 3. 实际容量、模型独立性与成本

| 测试容量 | Actor 输入 | Critic 输入 | 动作数 | 模型数量 |
|---|---:|---:|---:|---|
| 4/8 | 381 | 377 | 9 | 4 个独立 Actor + 1 Critic |
| 10/300 | 19751 | 19741 | 301 | 10 个独立 Actor + 1 Critic |

10/300 真实模型参数量：每个 Actor **5,240,187**，十个 Actor 共 **52,401,870**；Critic **5,160,507**；总计 **57,562,377**，与 v0.3 方案 B 预估一致。这是实际参数计数，不是性能 benchmark 或训练显存测量。

T2 检查了十个对象 ID、十个 optimizer ID、所有 Actor 参数 `data_ptr()` 两两不相交，Critic 参数也不与 Actor 共享。所有 optimizer state 保持空，未做初始化以外的学习更新。

测试只构造一套 10/300 和一套 4/8 模型。较大模型分别处理 M3/N50、M5/N100，模型对象 ID 与输出头保持相同。测试进程使用 CPU seed=12345、Torch threads=2；这是本轮可复现 CPU 测试设置，不修改正式训练配置或评估协议。

## 4. I2 Mask 提升与真实调用资格

`lift_bounded_policy_decision(observation, decision)` 要求原 `EventPolicyDecisionBundle` 精确绑定 R1 的 `source_snapshot`。直接复用原 I2 的 legality、DVM、proposal eligibility 和 forced IDs，不重写 AVAILABLE、ownership、physical feasibility 或 failed-pair 规则。

- 原 `[E,M_actual,N_actual+1]` task 列按 R1 显式 `EntitySlot` 映射到 `[E,M_max,N_max+1]`。
- NO_CLAIM 从 `N_actual` 搬到 `N_max`，其合法性保持原 I2 值。
- Padding task 列恒 False；不存在 robot 的整行 mask、DVM、proposal-present 均 False。
- 真实 forced action 保留 **actual 坐标**；缺席 slot 的 forced ID 为 -1，不进入 forced 业务流程。
- Robot-valid 从 R1 引用，仍不等于 DVM。

`sample_bounded_policy_actions()` 在 no-grad 下，每个 Actor 仅选取 `DVM ∧ Robot-valid` 的 env 子集调用 `get_actions()`。无有效子集立即跳过，未调用 Actor/Categorical。继续使用安装版 Action Layer 的 deterministic mode 或 stochastic sampling。

测试中的 E2/M3、capacity4 有一个 EXECUTING row 和一个 WAITING row，各 Actor 实际调用 batch size 为 `[1,1,2,0]`，Categorical hook 也得到同样计数。不存在 slot 和真实 forced row 都没有采样。

## 5. 原始采样事实与 Codec Receipt

`BoundedPolicySample` 保存 exact decision、deterministic 标志以及：

| 字段 | 语义 |
|---|---|
| `policy_raw_capacity` | `[E,M_max,1]`，仅 proposal-present 行为 Actor 真正采样值 |
| `behavior_logprob` | 同 shape，只在采样行有有限值 |
| `historical_capacity_mask` | 采样时容量 mask 的独立封存副本 |
| `next_rnn_states` | 原采样接口的 RNN 输出；未调用行保持输入 |

未采样行使用 raw=-1、logprob=NaN 表示**没有行为样本**，不以 NO_CLAIM 或 logprob=0 冒充决策。R3 消费者必须按 proposal-present/DVM 选取真实样本；本轮未定义这些占位值进入旧 buffer 的行为。

`map_bounded_policy_actions(sample, observation)` 要求样本绑定的同一 R1 Observation 对象，禁止拿另一个 taskset/episode/映射转换历史 raw。返回封存的 `BoundedActionMappingReceipt`：

- `codec_version=bounded_policy_to_actual_action_codec_v1`。
- `schema_identity`、`mapping_identity`。
- exact sample 引用，其 decision → observation → original canonical identity 可追溯 publication、window、episode、transition。
- `resolver_raw_actual[E,M_actual]` 与 `decoded_actual[E,M_actual]`。
- `policy_raw_capacity` 只读访问原 sample，不覆盖它。

真实 DVM action 逐项检查历史 mask，再根据映射转换。`N_max` 映为 `N_actual`，原内部 NO_CLAIM sentinel 为 -1；真实 task slot 映回 actual task ID。真实 forced row 从原 I2 actual forced ID 填入 resolver 数组；不存在 robot 不产生 resolver row。

T5 证明 300→50、300→100；真实 task17→17；actual N=50/100 对应的 policy task slot 是 padding，不能作为 NO_CLAIM 进入 Resolver。非法 Actor 返回值在采样边界即被拒绝，codec 也重新核对历史合法性与 task mapping。

封存对象禁止直接构造，tensor 属性返回 clone。T9 以同一冻结真实策略、同一历史 mask 重评估 logprob，逐值一致；codec 转换和调用者改写返回 tensor 都不改变原 raw/mask。这是推理概率核对，不是 R3 训练重评估。

## 6. 原 Resolver 与 Effective Assignment 的关联

`resolve_bounded_policy_proposals()`：

1. 检查 receipt version/schema/mapping，并重新核对 policy→actual 映射关系。
2. 调用原 snapshot `validate_current()`，核对当前 publication/window 等 canonical 身份；同时保留 I2 exact snapshot 校验。
3. 从原 physical evidence 取 feasible/cost、从原 I2 取 policy row task mask，调用原 `EventProposalAdapter.capture_decision()`。
4. 将 actual raw/decoded 送入未修改的 `EventProposalAdapter.resolve()`，验证返回 raw/decode 与 receipt 一致。

旧 learned route 的 `Actor Raw == Resolver Raw` 校验原封不动；本轮走独立 CPU 边界，没有删掉旧检查或将 policy raw 偷换成 actual raw。

`BoundedResolverResult` 中纯 resolution 仍只是 selected claims/continuations；此时 `effective_assignment=None`，不能称为已执行 assignment。

`bind_bounded_effective_result(resolver_result, authoritative_result)` 接受原 `EventFacadeProposalStepResult`，要求其 `resolution is resolver_result.resolution` 且 source publication 匹配，随后只读封存原 `admitted_effective_assignment`。它不 commit claim，不生成 token，不推导或替代 Authority 的 assignment。

T10 使用已有 B1W-I4-2 纯 CPU environment fixture、真实 canonical Authority/facade 消费**同一个 resolution**。三个机器人同时选 task2，policy raw 保持 `[2,2,2]`，原成本仲裁/Authority 产生 effective `[2,-1,-1]`，两种事实通过 receipt 关联。另测 forced continuation、stale source 拒绝、错误 resolution 绑定拒绝。

该 CPU fixture 使用 synthetic physical evidence 和假的环境执行器；没有真实 CR12 物理步。生产 Shared/native 入口未接此接口。

## 7. 测试命令、实际结果及修复记录

解释器预先确认：`C:\isaacenvs\isaac45_harl\python.exe`。命令均从仓库根目录执行。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_actions.py
```

最终结果：exit code 0，`Ran 12 tests in 4.337s`，`OK`。其中 T12 内含四项原 I2 定向测试。

| 项 | 验证 | 结果 |
|---|---|---|
| T1 | 两种容量实际空间、原超参数、真实参数总数、集中 Critic forward | PASS |
| T2 | M_max 独立对象、参数、optimizer 与固定 slot 顺序 | PASS |
| T3 | M3/N50 mask、owned/completed/failed-pair 原非法值、真实 Actor forward | PASS |
| T4 | M5/N100 复用同一 10/300 模型实例与输出头，真实随机采样合法 | PASS |
| T5 | 固定 NO_CLAIM 双规模转换、task17、padding task 拒绝 | PASS |
| T6 | Actor/Categorical hook 证明缺席/forced 行不调用，无真实 raw/logprob | PASS |
| T7 | forced Continue、forced NO-OP、主动 NO_CLAIM 分离 | PASS |
| T8 | 真实 deterministic action 等于合法分布 argmax，非法概率为0；stochastic 合法且 RNG replay 一致 | PASS |
| T9 | 原策略/历史 mask logprob 重评估逐值一致，raw/mask 不被 codec 覆盖 | PASS |
| T10 | 原 Resolver 三机冲突、stale 身份拒绝；原 Authority/facade CPU effective 关联 | PASS |
| T11 | 同容量不同 taskset、跨 episode 拒绝误用，原 Observation/mask/参数/canonical 引用保持 | PASS |
| T12 | 原 M2/N4 145/143/5，以及 I2 四状态、零合法目标、feasibility/failed-pair、冲突保留 | PASS |

精确指定 raw 的 T5/T7/T10 使用受控 `get_actions` fixture 来隔离 codec/仲裁语义；没有把这些 synthetic logprob=0 当作真实策略概率证据。T3/T4/T6/T8/T9/T11 使用真实安装版 HAPPO forward，概率结论来自 T8/T9。

首轮在 `setUpClass` 构造 `Cr12SharedLearningProfileV1()` 时失败：空 `scene_contract_json` 导致 `JSONDecodeError`，运行 0 项测试。修复为调用 Shared 类实际继承的同一 base `model_args()`，并断言方法对象相同；没有伪造 native scene contract 或更改参数。随后十二项通过；增加 effective-result 关联测试后再次定向执行，最终结果如上。安装 HARL 导入时输出既有 Gym 维护提示，未影响测试，也未修改或安装包。

测试对 `Adam.step`、`Tensor.backward`、`ValueNorm.update`、`torch.save/load` 设置失败 trap，实际调用数全部为零；Actor 与 Critic 的 optimizer state 仍空。没有训练或 checkpoint IO。

R1 原测试完整回归：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_representation.py
```

实际 exit code 0，`Ran 10 tests in 0.081s`，`OK`。R1 文件及原测试证据保持不变；此处是 R2 本轮新执行记录。

原 Resolver 定向回归：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B -c "import sys; sys.path.insert(0, 'scripts/environments'); import test_assignment_phase_b1w_i4_2_proposal_effective_commit_pure as t; names = ['test_t3_a_continuation_only', 'test_t5_c_lower_cost_conflict', 'test_t6_d_equal_cost_global_robot_id', 'test_t8_f_infeasible_finite_never_reenters']; [(print(n, getattr(t,n)())) for n in names]"
```

实际 exit code 0，四项通过：Continue 不重复 claim；较低有限成本胜出；同成本按原 robot ID 仲裁；低成本但 infeasible 不重新进入候选。未重跑旧完整验收矩阵。

## 8. 已连接与未连接

| 范围 | 当前证据 |
|---|---|
| R1 → 真实 HAPPO / VCritic → 容量 mask 动作 | CPU 构造及推理 PASS |
| Policy raw → receipt → actual raw → 原 ProposalAdapter | CPU PASS |
| 原 resolution → 原 Authority/facade → effective result 绑定 | 既有纯 CPU synthetic environment 中 PASS |
| 原 Shared M2/N4 production/native 入口 | 未改；新接口尚未接入 |
| Canonical Collector capacity storage、历史 mask 长期保存 | R3，未实施 |
| 训练重评估、Sequential Factor、零 DVM 优化事务 | R3，未实施；没有修改原数学 |
| 完整 optimizer/RNG/progress checkpoint | R3，未实施/未验证 |
| 固定 K、多 Episode、Horizon 末槽、原生 M3 场景、headless | 后续阶段，未实施/未运行 |

`CPU_MODEL_CONSTRUCTION_PASS`；`CPU_ACTION_CODEC_PASS`；`RESOLVER_CPU_INTERFACE_PASS`。

`CR12_NATIVE_NOT_VERIFIED`；`HAPPO_UPDATE_NOT_EXECUTED`；`UNIFIED_CHECKPOINT_NOT_VERIFIED`。

相同模型对象处理两个 actual 规模，只证明固定空间可执行推理，不证明统一 checkpoint 训练、跨规模策略性能或正式训练 ready。W0/W1 未加载、修改或重新解释。

## 9. 最终检查与停止点

最终进行三个新增 Python 文件的内存 compile、报告链接/新增文本空白检查，以及 `git diff --check`。HEAD 保持起点，index 仍空。起点记录的 R1 源码/测试/报告、AGENTS 与六份 S3 历史文档哈希保持；两份导航的原始字节完整保留为后缀。

最终 Git 工作区累计为两个 tracked dirty 导航、七个 untracked 文件：起点 R1 三个 + 本轮 R2 四个；没有其他 tracked 源码差异。没有清理 ignored logs，没有 Git 写操作。

本轮只增加容量/shape/codec/identity 数据正确性检查。未新增物理 stop、超时、最低 DVM 样本数、强制 claim/回零、连续 NO_CLAIM 限制、Camera/IK 条件、reward 惩罚或故障研究。

最小下一步：先独立审阅模型构造、mask lift、receipt 和 T1–T12，特别是“无采样”占位与双坐标历史行为事实。获得下一阶段授权后，R3 才接 Collector、Factor、optimizer/checkpoint 和训练进度；本轮完成后停止。

最终分类：`S3_C0_R2_BOUNDED_MODEL_ACTION_CODEC_CPU_PASS` / `AWAITING_GPT_REVIEW`。

## 辅助证据

| 内容 | 定位 |
|---|---|
| 模型工厂、CPU value 接口 | [models](../../../assignment_bounded_policy_models.py) |
| Mask、sample、receipt、Resolver/effective 关联 | [actions](../../../assignment_bounded_policy_actions.py) |
| 可重复运行 T1–T12 | [R2 tests](../../../../../../test/test_assignment_bounded_policy_actions.py) |
| 未修改的 R1 表示及测试 | [representation](../../../assignment_bounded_policy_representation.py)、[R1 tests](../../../../../../test/test_assignment_bounded_policy_representation.py) |
| 原参数来源 | [learning profile](../../../assignment_cr12_learning_profile.py) 的 `model_args()` |
| 原实际合法性与仲裁 | [I2](../../../assignment_event_policy_decision.py)、[ProposalAdapter](../../../assignment_event_proposal_adapter.py)、[facade](../../../assignment_event_runtime_facade.py) |
| 安装版模型实现 | `C:\isaacenvs\isaac45_harl\Lib\site-packages\harl\algorithms\actors\happo.py`、`on_policy_base.py`、`algorithms\critics\v_critic.py`、`models\policy_models\stochastic_policy.py`、`models\base\act.py` |
| 原纯 CPU fixtures/回归 | 仓库 `scripts/environments/test_assignment_phase_b2_i2_lifecycle_legality_dvm_row_plan_decision_bundle_pure.py`、`test_assignment_phase_b1w_i4_2_proposal_effective_commit_pure.py` |

命令和实际输出摘要保存在本文；未额外生成模型权重、训练日志包或重复证据库存。
