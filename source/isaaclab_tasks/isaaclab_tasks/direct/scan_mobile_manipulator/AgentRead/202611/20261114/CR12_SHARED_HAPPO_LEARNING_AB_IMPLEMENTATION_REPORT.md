# CR12 Shared HAPPO Learning Integration — A+B 实施与唯一原生尝试

日期：2026-11-14，Asia/Shanghai。仓库：`E:\Project\IsaacLab_HARL`，分支 `main`，HEAD `0349eea53cea95607656f578d41695e702785fe5`。工作树实现，未暂存、未提交。

## 1. 结论及停止位置

**当前移动共享 CR12 尚未完成一笔真实学习事务。** 最小接口已实现，原生运行前 37 项 CPU 检查通过；唯一获准 App 实际进入了新 HAPPO 采样、resolver、Claim 和首次 carrier target 提交。但首个动作包含合法 NO_CLAIM，暴露旧 runtime 的初始无 route 分支缺陷，在 native boundary 3 的 source check 中停止，未形成完整 D12 collector slot。

故本轮 **真实 reviewed update=0，W1 不存在**。没有重试同一事务、第二个 App、第二条原生 episode，也没有 C 阶段评估。原生退出后完成局部修复和 7 项 CPU 回归；修复后的原生行为仍未验证。实际 W0 已由新的独立 CPU 进程严格加载，并在本次两条真实 DVM observation 上复核输出，概率最大误差为 0。

| 层 | 本次实际结果 | 结论边界 |
|---|---|---|
| A：Actor / proposal | 两个真实 HAPPO Actor 各采样一次；raw `[1,4]`，decoded/effective `[1,-1]` | 真实学习 proposal 路径成立；不是整条 rollout 成立 |
| B：execution / reward / collector | r0 领取 t1、提交一个 carrier target；r1 NO_CLAIM。随后 source check 抛出 TypeError；C=0，完整 D12=0，reward receipt=0，collector=0 | 学习与执行接口的初始化路径缺陷；不能归因于策略质量或 HAPPO 算法 |
| C：seal / reviewed update | 未到终态、退役、ACK 和合法 seal；returns/backward/Adam/ValueNorm update/permit 均 0 | 未执行学习更新，不存在有效训练计划或 S10 结果 |
| D：snapshot | 真实 W0 导出、独立严格加载及实际 observation 输出比较通过；W1 未生成 | 只能声称 W0 可恢复，不能声称 W0/W1 更新对照完成 |
| E：任务表现 | 0/4，原生总计 3 physics intervals 后停止 | 一次工程失败前缀；不做 learned/nearest 优劣结论 |

**不建议进入 C。** 先由 GPT 审查本报告、补丁及失败归因，再由用户决定是否另外授权一笔 fresh B 尝试。本次剩余 App slot=0；本报告不授予新运行权限。

## 2. 授权、前置证据与未扩展事项

用户明确授权 A→B 连续实施，B 限一个 fresh App、一条 on-policy 轨迹、一次既有 reviewed HAPPO 更新和 W0/W1 导出核对；普通局部接口修复可继续，不能自行用第二个 App 重试。

前置方案为[Post-CR12 学习衔接设计](LIFECYCLE_MRTA_POST_CR12_EXECUTION_LEARNING_INTEGRATION_PLAN.md)。Phase B CLOSED、旧固定分区 CR12 L3 K8 更新、H2 CPU pilot、最新移动共享 nearest 4/4 均保留各自历史范围。没有复跑这些阶段，没有改变论文方法、控制器、trust、Camera、RGBA、速度/碰撞判据、关闭协议或实验规模。

本轮复用 canonical actor/critic projector、DVM、raw/effective 分离、resolver、Lifecycle Authority、reward ledger、prefix seal、reviewed transaction 和 progression。没有增加有效样本数、非零梯度、非零参数变化或两个 Actor 都必须更新的门槛。

## 3. 当前场景与学习 profile

| 项目 | 固定值／来源 |
|---|---|
| 场景 | `cr12_shared_task_m2n4_staggered_multidirection_v1` |
| 场景文件 SHA256 | `74cc14b45f956e8105515e3cf6526626fdcd684d4c8c51c42519482cba8910d3` |
| 新学习标识 | `cr12_shared_happo_learning_ab_v1` |
| 执行 profile | `cr12_task_station_lifecycle_m2n4_integrated_demo_v1`；原执行合同继续使用 |
| 控制 revision / motion | `mobile_shared_initial_anchor_policy_v1` / `integrated_demo_no_initial_anchor_v1`；`no_initial_anchor_box` |
| 固定维度 | E1/M2/N4；Actor 145，critic 143，Discrete(5)，NO_CLAIM=4 |
| 有序 ID | `cr12_0, cr12_1`；tasks `0,1,2,3` |
| 合法 pair | r0 `{0,1}`；r1 `{0,2,3}`；仅 t0 共享 |
| spacing | 4 |
| 当前预算派生 | 20580 business intervals / D12 = 1715 个完整 collector slots；K=1 |
| 学习时间 | nominal dt=1/120；每个完整 D12 计 0.1 秒；逻辑 H=171.5 秒 |
| 原生时间表示 | native dt=`0.008333333767950535`；执行 H=`171.500008944422` 秒。未混作奖励时钟 |
| lifetime request 上限 | `[2,3]`，按当前场景合法任务数派生 |
| Actor | 两个独立 FF `145→256→256→5`，ReLU、输入 LayerNorm、float32 |
| Critic | `143→256→256→1`，输入 LayerNorm、ValueNorm(1) |
| 优化配置 | 原候选：Adam lr/critic_lr=0.0005、eps=1e-5、clip=0.2、entropy=0.01；epoch/minibatch 均 1；gamma=0.999，lambda=1，proper-time-limit GAE |
| 设备与来源 | learner/domain=`cpu`；原生证据 `source_kind=cr12_runtime`。CPU fixture 明确为 `cpu_synthetic` |

旧 `Cr12LearningProfileV1` 的 42 秒、420 episode transitions、K8/T2048 和旧 formal CUDA 条件没有改成新默认值。新 profile 是显式类型；backend/counter/update binding 只增加对该类型的准确分派。当前场景、goal 矩阵/hash、pair、scale、控制与执行合同均进入新 metadata/manifest。

初始化 seed 固定为 **20261114**，在 native 采样前设置 Python/NumPy/torch CPU RNG；初始化后不重播、不换 seed。sampling RNG 使用模型初始化后继续的 torch CPU default generator，并保存首次采样前完整 RNG state。actor-order seed **20261114** 单独列出。训练选择 `deterministic=False`；canonical collection API 增加显式 deterministic 参数，快照输出核对使用确定性模式，未运行原生 deterministic evaluation。

## 4. 最小接口实现

### 4.1 145/143 维观测及异步 D12

`EventDormantLearnedPolicyRouteV2` 拆成 `begin_collect_step` / `complete_collect_step`，原 `collect_step` 调用同一对方法维持同步行为。begin 保存同一 I2、learner expectation、critic value、actor envelope 和 adapter decision；complete 消费实际 facade result、校验返回 P2/下一 I2、附加 terminal info，经过原 backend gate 后提交原 actor/critic storage。每次只容许一个 pending transition；没有额外 facade.step、physics step、Claim 或随机采样。

`Cr12CommittedPrefixJournalV1` 对应拆分 begin/complete，复用原 receipt/digest/reward/identity 校验。共享桥在采样后仍走原 resolver、preclaim、Claim 和原始 Ak/D12 执行。初次 route.reset 只进行一次 facade reset；后续 current bundle 沿已提交 next/current identity 链继续，未从 bridge 的 7D pose observation 冒充策略输入。

### 4.2 Proposal 与 execution 保持分离

仅 DVM 行调用 Actor；EXECUTING 强制 Continue，其他不可决策行强制 NOOP。available mask 由同一当前 P2/OPEN 和物理 feasibility 构造。

storage 保存 raw proposal 和实际 behavior logprob；effective assignment 仅用于执行。冲突 loser 的 proposal 没有抹除；没有 nearest bias 或采样前去重。独立业务 reviewer 为显式 HAPPO 分支核查 mask、raw/decoded、finite behavior、cost/robot-id resolver winner 和 effective，而不把 learned proposal 重算成 nearest。

快照诊断额外在实际 DVM observation 上计算 W0 概率与 deterministic action，不再随机采样、不执行动作。原生 collection guard 的 network forward 计数 `[2,2]` 包含每个 Actor 一次 stochastic forward 和一次 deterministic snapshot forward；它不是每个 Actor 两次策略随机采样。critic forward=1。

### 4.3 Reward、终态与 prefix

直接复用 `Cr12TeamRewardLedgerV1`：`ΔC - 0.004 × Δτ_seconds`，team broadcast，owner-qualified canonical completion exactly once。首次 reward admission 绑定现有 business origin；之后在每次实际 Claim/admission 后建立，完整 D12 finalize 后、任何逻辑 reset 前消费。未把暖启动等待或异常 partial tick 填入完整训练 slot。

原 Camera retirement、adapter retirement、terminal copy/ACK、逻辑 reset 顺序保留。H 到达且活绑定不能合法 reset/封口时，仍保留 authority/timeout/绑定证据，不制造 T+1、Complete、release 或 W1。该限制是本轮最小 bridge 能力边界，不定义未来只能成功 episode 训练。

### 4.4 Reviewed update 的合法位置

完整业务终态时，runtime 仍设置 `_complete`，使原 handoff 阻止下一 physics update；共享学习分支推迟原 `seal()`。主循环等待 `advance_original_outer_update` 返回、`entry_update_active=False`、handoff inactive、原 owner 已释放，再调用 `complete_pending_learning`。该位置处于原 `seal()` / closing / App.close 之前。

更新仍由 `Cr12ReviewedUpdateBindingV1` → `execute_real_isaac_single_transaction_v1` → 原 full learner transaction 负责 returns、GAE、顺序 factor、Adam、ValueNorm、S10 和 progression。新分支没有实现第二套更新数学。原 live resource 和时钟边界在更新前后重复核对；合法零有效行 skip、singleton/zero-variance 路径沿用原机制，不以“参数一定要变”验收。

**本次 native 没有到达该 hook。** 这里是实现与 CPU 边界检查结果，不是原生更新成功声明。

### 4.5 Actor-only 导出与独立加载

W0 在任何采样前导出两个 Actor 的完整 state_dict 与语义 manifest；W1 只在 reviewed transaction 成功、S10 和 progression 完成后导出。不导出 full optimization checkpoint。

独立 loader 在新 CPU 进程构造原 HAPPO Actor，检查 key、shape、dtype、finite、完整参数 digest、LayerNorm 和 eval mode，再与保存的 in-memory probabilities/deterministic actions 比较。正常双快照路径要求 W0/W1 语义一致；失败尝试可显式 `--snapshot W0`，其状态是 `W0_ONLY_PASS_W1_NOT_VERIFIED`，不伪装为完整 W0/W1 验证。

## 5. 文件落点

`T/` = `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`；`S/` = `scripts/environments/`；`Q/` = `source/isaaclab_tasks/test/`。

| 文件组 | 作用 |
|---|---|
| `T/assignment_event_learned_route.py`、`assignment_event_actor_collection.py` | begin/complete；显式 deterministic 开关 |
| `T/assignment_cr12_learning_profile.py`、`assignment_cr12_rollout_seal.py`、`assignment_cr12_event_training_adapter.py` | 新共享 profile；异步 journal；K1 reviewed binding 分派，旧 L3 保留 |
| 新 `S/_cr12_shared_learning.py` | 小型 session：接原模型/route/ledger/journal/update，记录实际 slots/诊断 |
| 新 `S/_cr12_shared_learning_profile.py` | 当前执行合同上的显式 HAPPO selection 与场景派生 metadata |
| 新 `S/_cr12_shared_actor_snapshot.py` | Actor-only 导出、严格独立 CPU reload |
| 新 `S/prepare_cr12_shared_learning.py` | 定向 CPU evidence 与 current-source frozen input；复用现有正式 preparation/supervisor |
| `S/_cr12_event_learning_backend.py` | 只给显式 shared profile 增加 CPU native model construction；旧 formal CUDA 条件保持 |
| `S/_cr12_multi_robot_bridge.py`、`_cr12_multi_robot_runtime.py`、`run_cr12_carrier_transfer.py` | 学习接线、reward、collector、终态后主循环 hook；初始 NO_CLAIM 兼容 |
| `S/_cr12_demo_spec.py`、`_cr12_integrated_demo_supervision.py`、`_cr12_shared_speed_margin_supervision.py`、`run_cr12_integrated_demo.py`、`run_cr12_shared_speed_margin.py`、`supervise_cr12_carrier_poisson_reference.py`、`supervise_cr12_shared_speed_margin.py` | 显式 `--shared-learning`，冻结身份、原生 child 选择；仍用现有 one-App supervisor |
| `S/_cr12_multi_robot_business_review.py`、`_cr12_multi_robot_review.py` | 学习 proposal 的独立 raw/effective 检查与方法选择 |
| 新 `Q/test_cr12_shared_learning.py` | 异步/冲突/NO_CLAIM/partial/seal/mock permit/snapshot/安全更新位置，以及真实 runtime 路径的 CPU 回归 |

执行代码和测试均放在仓库正常源码目录，没有新增依赖于忽略目录中可执行 Python 的学习实现。原 supervisor 的既有历史小 JSON、资产、helper identity 前置依赖仍在；没有宣称新 checkout 已完全不需要这些本机前置资料。

## 6. A 阶段验证

固定解释器：`C:\isaacenvs\isaac45_harl\python.exe`；Python 3.10.20、torch 2.5.1+cu121、NumPy 1.26.4。学习张量与模型使用 CPU；torch 构建含 CUDA 不表示本轮 learner 使用 CUDA。

原生前正式 CPU preparation 执行以下 5 个相关 test modules，共 **37 tests，PASS，约 51.65 秒**：

- `test_cr12_shared_learning`（当时 4 项）；
- `test_cr12_learning_integration`；
- `test_cr12_learning_l3_adapter`；
- `test_cr12_shared_evaluation_bridge`；
- `test_cr12_multi_robot_bridge`。

覆盖旧同步 route、原 returns/plan 及 mock permit、current shared stochastic CPU episode、reward/terminal ACK/exact seal、冲突 raw 保留、NO_CLAIM、部分 D12 拒绝提交、独立 CPU Actor reload、旧 nearest/shared reviewer 回归。部分旧测试使用 subtests；不把 subtests 或反复运行累加成独立实验次数。

registered 输入的额外 AST/hash 绑定仅说明当前字节可解析且被绑定，**不表示执行了所有注册测试**。CPU plant、native port、时间与图像均 synthetic，不能代表 native dynamics。CPU round-trip 测试中的 W1 明确标为 `SYNTHETIC_LOADER_TEST_NO_UPDATE`；它没有被用于真实 W1 结论。

## 7. 唯一 native 尝试：实际顺序与失败

运行组简称 `G/`：

```text
E:\Project\IsaacLab_HARL\logs\scan_assignment\20261114_cr12_fixed5s_handoff_shared_happo_ab_01
```

prepared attempt 为 `G/attempt_01`。调用时间记录 `2026-11-14T22:16:00.935722+08:00`；执行 command、private config、fresh ledger、source hashes 均在该目录。运行前没有其他正式 CR12 child；本轮 App=1，剩余 App slots=0。

Supervisor 观察：process_started 2.469s，App constructor begin 2.781s，app_ready 13.969s，PLAY 24.609s，execution_stop_requested 30.109s，app_close_begin 30.390s。owned elapsed 32.39s，离线 review 约 4.485s。退出码 1 是业务未完成/不可继续，不是资源进程遗留。

| Actor | actual DVM | historical mask | sampled raw | behavior logprob | sampled probability | deterministic W0 action |
|---|---:|---|---:|---:|---:|---:|
| r0 | true | `[1,1,0,0,1]` | 1 | -1.0944849252700806 | 0.3347119987010956 | 1 |
| r1 | true | `[1,0,1,1,1]` | 4 | -1.3918579816818237 | 0.24861299991607666 | 2 |

两条 raw 都合法。resolver interpretations 为 `NEW_CLAIM_SELECTED / PROPOSAL_NO_CLAIM`，winner `[true,false]`，effective `[1,-1]`。发生 1 次 Claim batch、1 个 binding、r0 1 次 carrier target attempt/return；nearest baseline calls=0。native 没有出现冲突，此能力仅由 CPU 冲突用例支撑。

business origin 是 native step 2 / `0.01666666753590107` 秒。step 3 的 callback 已发生物理推进，但 robot 1 的 source check 在成对 business interval 接受前失败：

```text
category = OBSERVATION_CONTRACT_NOT_ESTABLISHED
where = sequential_legacy_callback
type = TypeError
message = 'NoneType' object is not subscriptable
operation = _source_checks -> _acceleration_scope
robot_id = 1
slot_phase = INITIAL_AUTHORED
binding = None
plan / route_ref / route_start = None
pre_count = post_count = 3; pending = 0
```

根因：旧 `_acceleration_scope` 在 team business 已开始后，无条件通过 `s.plan['metrics']` 推导无 session 机器人的阶段。原 nearest 初始两机均领取任务掩盖了该假设；合法 NO_CLAIM 保持 r1 未领取任务，`plan=None`。问题发生在 observation/source-check 接线，尚未进入 r1 route/controller/Camera；不是不合法 mask、resolver 选错、reward 错误或 HAPPO 更新失败。

总 physics=3；origin 后真实多发生 1 个 native interval，但 bridge 尚未接受该成对 source，因此其 `business_intervals=0`。二者分别是实际 native 推进与成功接受的业务区间，不能把缺失 source 认证的区间补作训练数据。完整 D12、finalize、Complete、reward receipts、collector insert、delivery、双退役、terminal ACK 均为 0。保留 raw 已发生的 Claim/target 和失败事实，没有回滚后重复事务。

## 8. 关闭、独立 review 与证据界限

独立 raw review：`verified=true`、`complete=false`、`errors=[]`；层级为 `RAW_PREFIX=PASS / INDEPENDENT_SEMANTICS=PREFIX_ONLY / PHYSICAL_STOP=STOP_UNCONFIRMED`。这是失败前缀的一致性检查，不是任务通过。

Supervisor：`BOUNDED_ATTEMPT_CLOSED`，entry `M2N4_INTEGRATED_DEMO_PREFIX_ONLY`，`advance_allowed=false`，`resource_closeout_pass=true`、`process_exit_pass=true`、`forced_termination_any=false`、`remaining_owned_pids=[]`，原 source config 未变，review 时 frozen inputs 未变。

同时原字段保留：`simulation_stop_status=FAIL`、`physical_stop=STOP_UNCONFIRMED`、runtime `stopped_event_observed=false`、`app_close_returned=UNKNOWN`、post-close clock UNKNOWN。raw 有 `source_STOPPED_cleanup` 事件，但不能用它覆盖上述状态或声称已测得物理停稳。没有为获得更整齐的标签改写关闭协议。

## 9. 原生后的局部修复与 CPU 复核

初次实施已将 `_dispatch` 的首次 route 启动限定为存在 binding 的机器人。native 又暴露 source-check 中同类假设；本轮最终补丁在 `_acceleration_scope` 中，对 `session is None and plan is None` 返回原 fresh/passive scope None。保留原 passive/native/source 检查及其原判据；没有给无任务机器人制造 route/admission，没有开启 post-admission acceleration 诊断权限，也没有添加 idle 控制器。

新增回归使用原 `MultiRobotRuntime`、真实 owner/source/dispatch/bridge 和 synthetic NumPy plant/Camera ports，固定 r0→t1、r1→NO_CLAIM，推进 14 个 CPU boundaries：2 个初始化边界加 12 business intervals。实际完成 1 个 D12、1 个 canonical collector insert；r1 binding/plan 仍 None，carrier submissions=0，fresh/passive scope 保持 None。

该新夹具第一次仍装着旧 seeded_random reviewer，因此在 source 重现之前被“original solver proposal differs”拒绝；将**夹具**显式绑定 HAPPO reviewer 后通过，没有放松生产 reviewer 条件。随后最终相关测试 **7 passed in 25.92s**：5 项 shared learning tests + 2 项原 multi-robot source/dispatch tests。

修复前 native 使用的 runtime、snapshot loader 和当时 test 文件已保存于 `G/repro/native_source_snapshot/`，SHA256 与原 preflight 对应项一致。原 preflight、raw、W0、失败结果和原 CPU PASS 不回写。后续改动及新测试 hash 单独记录在 `post_fix_cpu.json`；**最终源码不同于 native 运行版本，修复后只有 CPU 证据。**

## 10. 本次学习与快照的实际结果

真实 collection guard：backward=0、Adam.step=0、ValueNorm.update=0、returns=0、reviewed permit=0、finish_rollout=0；采集中 checkpoint I/O=0。W0 export 在 guard/采样之前，因此不计入该采集中 I/O 数。没有 valid prefix seal，所以 actor-order plan、optimizer numerical result、S10/progression 均 **NOT_ENTERED**；两个 Actor 并非“零 DVM”，各有 1 条真实 DVM，只是更新没有获准进入。

W0 文件：`G/attempt_01/shared_learning/W0_actors.pt`、`W0_manifest.json`。完整 actor state digest：

```text
r0 a6f9da34fcc76adf8144cab7a3a304facca40176d727a976c8f182e0b7c16f72
r1 7b47f17b1bd1e1ad5ae240d72eff4be92b32fcb42c274adebdbf564ef2376d57
```

native 进程退出后，新独立 CPU PID 13292 加载实际 W0：strict keys/dtype/shape/full weights、LayerNorm、eval mode 全部通过；对本次实际 2 条 DVM observation，最大概率误差 0，deterministic actions 相等，历史 sampled-action behavior probability 相等。结果为 `W0_ONLY_PASS_W1_NOT_VERIFIED`。未制造 W1、未完成 W0-vs-W1 behavioral comparison；参数变化和策略改善均无本轮原生证据。

## 11. 实际命令

以下工作目录统一为 `E:\Project\IsaacLab_HARL`；命令是本次已执行记录，不授权再次启动 App。

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run -p 'C:/isaacenvs/isaac45_harl' python -c "import sys; print(sys.executable)"

# 当前源码 CPU evidence / frozen input，尚不创建 App
& 'C:/isaacenvs/isaac45_harl/python.exe' -u -B -X utf8 scripts/environments/prepare_cr12_shared_learning.py 'logs/scan_assignment/20261114_cr12_fixed5s_handoff_shared_happo_ab_01'

# 正式 one-App supervisor preparation；返回 prepared=true, process_created=false
& 'C:/isaacenvs/isaac45_harl/python.exe' -u -B -X utf8 scripts/environments/supervise_cr12_shared_speed_margin.py --shared-learning --scenario staggered-multidirection-demo --run-group 'E:/Project/IsaacLab_HARL/logs/scan_assignment/20261114_cr12_fixed5s_handoff_shared_happo_ab_01' --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5.0 --attempt 1 --prepare --preflight-input 'E:/Project/IsaacLab_HARL/logs/scan_assignment/20261114_cr12_fixed5s_handoff_shared_happo_ab_01/repro/preflight_input.json'

# 唯一原生启动；不带 --prepare。退出码 1；禁止据此自动重跑
& 'C:/isaacenvs/isaac45_harl/python.exe' -u -B -X utf8 scripts/environments/supervise_cr12_shared_speed_margin.py --shared-learning --scenario staggered-multidirection-demo --run-group 'E:/Project/IsaacLab_HARL/logs/scan_assignment/20261114_cr12_fixed5s_handoff_shared_happo_ab_01' --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5.0 --attempt 1

# 原生进程退出后的实际 W0 严格独立 CPU 核对
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 scripts/environments/_cr12_shared_actor_snapshot.py 'logs/scan_assignment/20261114_cr12_fixed5s_handoff_shared_happo_ab_01/attempt_01/shared_learning' --snapshot W0

# 局部修复最终验证，stdout/stderr 和源码 hash 独立保存
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 -m pytest -q source/isaaclab_tasks/test/test_cr12_shared_learning.py source/isaaclab_tasks/test/test_cr12_multi_robot_source_dispatch.py
```

实际 native stdout/stderr 重定向至 `G/repro/native_supervisor_console.txt`，child 的完整 argv 在 `attempt_01/command.json`。运行前复制 private config 到 `G/repro/private_config_before_app.json`，未改用户配置。此前迭代检查另包括 integration/L3 adapter 的 15 tests + 17 subtests、shared/bridge 的 21 tests + 9 subtests；正式 37-test evidence 是启动时版本的汇总依据。

## 12. 与 RA-L 方法及下一决策的关系

本轮证实实际共享场景可用 canonical 145D policy observation 产生合法 stochastic raw proposal，并经原 resolver/Claim 进入真实执行；同时揭示执行端必须支持合法初始 NO_CLAIM，而不能依赖 baseline 的“初始两机均取任务”假设。已补上该局部接口并得到 CPU 回归。

但 native reward/collector、终态 seal、reviewed update 和 W1 尚未建立，不能写成“当前共享移动 CR12 已完成真实学习闭环”，更不能据此称 HAPPO 优于 nearest。下次真正影响判断的是：修复后的 fresh 原生轨迹能否合法采集/封口并完成原 reviewed transaction。原生完整任务、新动作顺序、延后首次领取任务后的长期物理行为和训练数值结果仍未验证。

未触及 H2 原生扰动、第二 episode、seed 选择、多 App comparison、variable cardinality 或论文统计实验。当前停在 **A 实现及 CPU 修复交付；B 唯一尝试失败、预算耗尽；C 未开始**，等待 GPT 独立审查。

## 13. 辅助证据与仓库边界

下表均为本机 `G/` 下路径；`logs/scan_assignment` 依既有用户规则忽略，不随本次源码/文档自动同步。报告正文已包含判定所需关键数据。

| 证据 | 路径 | 支持范围 |
|---|---|---|
| 原生前 CPU | `repro/cpu_observation.json`、`.txt` | 37 tests、源码/AST 绑定、环境版本；synthetic |
| native 冻结输入 | `attempt_01/preflight.json`、`command.json` | 场景/模型/源码/HARL、private config、完整 argv |
| native 原始前缀 | `attempt_01/probe_trace.jsonl`、`result.json`、`probe_result.json` | raw/mask/Claim、单次 target、source 首错、保留副作用 |
| 独立归约 | `attempt_01/m2_independent_review.json` 的 `result` | verified=true / complete=false；原始失败前缀一致 |
| 关闭与预算 | `attempt_01/supervisor_result.json`、`attempt_end.json`、`process_identity_observations.jsonl` | 唯一 slot 耗尽、自然进程退出、关闭状态分层 |
| 学习实际计数 | `attempt_01/shared_learning/learning_result.json` | committed=0、update=0、guard 全零；不是完整 rollout |
| W0/真实 probe | `attempt_01/shared_learning/W0_actors.pt`、`W0_manifest.json`、`actual_dvm_probes.json` | 实际 W0 权重、语义、2 个真实 DVM 输入/行为 |
| 独立加载 | `attempt_01/shared_learning/independent_cpu_W0_reload_result.json` | PID 13292、strict load、概率误差 0；W1 未验证 |
| 修复版本边界 | `repro/native_source_snapshot/`、`post_fix_cpu.json`、`post_fix_cpu.txt` | 旧 native 源码 hash 对齐；最终源码 7 项 CPU PASS |
| supervisor 文本 | `repro/native_supervisor_console.txt` | App/PLAY/关闭时点及实际退出分类 |

仓库入口 `TASK_PROGRESS.md` 与 `REPORT_INDEX.md` 仅前置本轮状态，旧正文及设计报告保留。既有 `.gitignore` 未改，SHA256 保持 `5941bcde14de0d2f6c2394d2d78d13887ee7499b59e503f51831178aa6efad60`。未改 installed HARL，未修改论文，未执行 git add/commit/push/reset/checkout/clean，未批量写入 raw/weights 到版本控制。

交付前确认：23 个修改/新增 Python 文件 AST 解析通过；`git diff --check` 通过；本轮 3 个文档链接存在；导航原始字节保留；post-fix 测试后的源码 hash 未变；暂存区为空；W1 文件不存在；无本轮正式 CR12 entry/supervisor 残留进程。
