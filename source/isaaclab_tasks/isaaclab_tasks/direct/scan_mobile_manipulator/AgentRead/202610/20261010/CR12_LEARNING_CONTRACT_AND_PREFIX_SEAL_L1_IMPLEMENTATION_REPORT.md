# CR12 Learning L1：Reward Contract 与 Exact Rollout Prefix Seal 实施报告

日期：2026-10-10。状态：**CR12_L1_CPU_CONTRACTS_PASS，待 GPT/用户审阅**。这是 L1 数据契约与受控 CPU 准入结果，不是 CR12 runtime learning PASS。

## 1. 结论与范围

本轮新增正式 CR12 team reward/profile、committed-prefix journal 和 exact T_eff transfer，并对原 route、critic buffer/collector、reviewed real adapter 增加显式兼容接口。全部数据成功样例使用真实 canonical domain、facade、I1/I2/I3/I4-2、authority、actor/critic storage 与 collector；物理时钟、执行边界和小型 custody 明确为 CPU 合成输入。

| 验收层 | 本轮结论 | 证据边界 |
|---|---|---|
| A Reward contract | **CPU PASS** | owner-qualified C、完整受控时间、去重、R/U、跨 episode 与异常拒绝 |
| B Prefix/collector | **CPU PASS** | 原对象、原 insert、精确长度、唯一所有权、失败冻结；无 padding、重采样或重复消费 |
| C Reviewed update readiness | **CPU 只读 preflight + mock permit PASS** | 所有可在正式 returns 前执行的适用数据/计数/current/rollover 兼容检查通过；未发现该入口的数据适配阻断 |
| D Runtime learning | **NOT RUN / NOT EVALUATED** | 无 App、真实 CR12 rollout 或 HAPPO 更新 |

C 不等于完整学习事务已经执行：正式 returns/advantages、依赖它们的 immutable optimization plan、mutation authority/audit、真实 optimizer/ValueNorm 更新、rollover 与 S10 quiescence 均仍由原 reviewed transaction 在后续 L3 执行。本轮没有用合成 advantage 充当这些输入，也没有把未执行事项改写成通过。若后续真实输入暴露新的适配阻断，必须重新报告，不能沿用本次 CPU 准入结论。

统一验证 **56 个测试方法、另含 45 个 subtest，0 failure/error/skip**；它们不能相加冒称 101 个独立测试。6 个生产 Python、6 个测试/fixture Python 和 1 个 repro Python 做语法检查。旧 Phase B 资格套件未重跑。

## 2. 仓库基线与变更边界

仓库 `E:\Project\IsaacLab_HARL`，branch `main`，HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`。最初只读核对时已有 Host、shared/single-view 录像入口、TASK_PROGRESS/REPORT_INDEX 修改，以及策略桥、评估入口、报告、测试和 ZIP 等 untracked；本轮未清理、暂存或提交。机器可读 `workspace_baseline.json` 在并行实施初期保存，status 已含最早的 L1 critic-buffer/new-contract 工作，不能把它误读成实施前完全未改的源码快照。

六份需保留的既有执行/评估文件 SHA256 前后相同：`E/_cr12_lifecycle_host.py`、`E/_cr12_event_policy_bridge.py`、`E/_cr12_policy_profile.py`、`E/run_cr12_policy_evaluation.py`、`E/run_cr12_shared_task_handover.py`、`E/run_cr12_single_view_capture.py`。index 前后为空；旧真实 PASS/FAIL/raw 日志与旧 App 预算保持。

路径缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`Q=source/isaaclab_tasks/test/`，`E=scripts/environments/`，`R=logs/scan_assignment/20261010_cr12_learning_l1/repro/`。

| 文件 | 本轮动作与用途 |
|---|---|
| `T/assignment_cr12_learning_contract.py` | 新增 authority reward admission/receipt/ledger 与 team tensor 校验 |
| `T/assignment_cr12_learning_profile.py` | 新增显式 v2 学习 metadata、实际模型配置、live-model gate 与独立计数证据 |
| `T/assignment_cr12_rollout_seal.py` | 新增 pre-collector backend、bounded journal、resource witness、seal certificate 与 reviewed binding |
| `T/assignment_event_learned_route.py` | 成功提交的原 receipt/batch 持有、exact import、一次许可及退役状态；两个新构造参数默认关闭/None |
| `T/assignment_event_critic_buffer.py` | 新 buffer 构造、原 batch/terminal ledger 转交、实际 consume/import 分计数、更新所有权 guard |
| `T/assignment_event_training_real_isaac_adapter.py` | 提前执行只读 preflight；显式 permit；一次性新 target 完成后准确标为不可继续采样 |
| `Q/cr12_learning_fixture.py` | 实际 canonical 链与明确 fake physics；fresh 或 scripted CPU 模型；禁止学习操作的失败陷阱 |
| `Q/test_cr12_learning_contract.py` / `test_cr12_learning_profile.py` | reward/profile 行为测试 |
| `Q/test_cr12_rollout_seal.py` / `test_cr12_learning_integration.py` | exact transfer、反例、fresh 模型与旧默认回归 |
| `Q/test_cr12_learning_returns_contract.py` | 仅合成固定 tensor 的 GAE 接口数学测试 |
| `R/run_cpu_validation.py`、本报告及两个导航文件 | 聚合可复现证据；局部更新交接，不重写历史 |

未改 actor storage 实现、v2 字段/归一化、authority/resolver/Store/P2、原 terminal 语义、HAPPO/factor/loss、原 plan validator、安装环境或 site-packages。旧评估 Host 的零 reward 继续保持；只有显式新学习 backend 产生与验证学习 reward。

## 3. Reward 的真实字段映射

`Cr12TeamRewardLedgerV1.begin_transition()` 要求 retained `_EventProfileLifecycleCurrentReadPort.read_current()` 返回的**同一 admitted P2 对象**。该 P2 在 claim 提交后、physical finalize 前，因而可以读取真正原 owner。`complete_transition()` 只接受真实 `_EnvironmentPhysicalTransitionOutcome`，且必须在 logical rebuild 前执行：当前 P2 的 `result is outcome.result`、`lifecycle_view is outcome.published_view`。

| 契约事实 | 实际字段/校验 |
|---|---|
| run/domain | 非空 run_instance_id、retained port.domain_identity；publication 的 domain 身份一致 |
| episode/transition | result.env_id/episode_generation/transition_generation；必须在 admitted episode 内准确推进一次 |
| 新 C | `LifecycleTransitionResult.completed_tasks` 与 outcome.completion_signals 的 robot/task 归属一致 |
| owner | admitted.lifecycle_state.ownership 与 CLAIMED/NAVIGATING/ALIGNING；C signal 指向该 owner；result 更新后 owner=-1 |
| C 事件 | `TASK_COMPLETED` 的 env/robot/task/episode/transition/facts_consume_token/authority_id 与结果相符，事件集合与 completed_tasks 相等 |
| exactly once | ledger 绑定一个 run/domain；内部消费键 `(env,episode,transition,facts_token,receipt_id)`、完成键 `(env,episode,task)`；全部验证成功后才提交集合 |
| facade/history | journal 再比对 admitted 对象、learner expectation key；terminal copied history 的 facts token、authority receipt、完成 task 集合和旧 episode 身份对应 |

公式版本 `cr12_team_completion_time_v1`：`r_team = ΔC − 0.004 × Δτ_seconds`，Δτ 为 physics 后/前计数差乘 dt。本 v1 强制完整 D12/dt1/120；0/1/2 C 分别为 **−0.0004 / 0.9996 / 1.9996**。warm/setup 基线单列；只推进 wall clock 不产生业务 ticks；forced/idle/等待/退出的完整业务步照常收费。

R 本身没有 completion credit；合法 C+U 只奖励真实 C，没有额外 U 加减项。当前 CR12 adapter 的 unavailable 分支为 C+U，CPU 测试没有虚构一个它不支持的 U-only reporter。partial block、unsafe/admission abort 不能生成正常 slot；abort 将 reward run 标为不可继续，已发 receipt 保留供核验。

`Cr12LearningBackendV1.validate_harl_step()` 在 route 的 terminal-info attach 后、collector 之前执行。它要求恰好一个新 reward receipt、reward 与 receipt 数值严格相等、`[1,2,1] float32`、正确 device、detached/finite、两个机器人严格同值；done 与 authority reason 对应。由此才允许原 collector 读取 `rewards[:,0]`，不改变其既有归约方式。

receipt 不保存 RGBA；`rewards` 每次返回 fresh clone。history copy/ACK/rebuild 均无新 reward admission，因此不能再次发奖；合法下一 episode 的同 task id 采用新任务实例键。

## 4. 显式 Profile 与实际模型

`Cr12LearningProfileV1` 冻结 profile/backend/reward/prefix 版本、E1/M2/N4、ordered agents `(cr12_0,cr12_1)` / tasks `(0,1,2,3)`，以及完整 canonical schema descriptor。保持 actor145、critic143、action5 与原 I1/I2 字段顺序、physical source、spacing1、42秒 progress 归一化；无 phase/elapsed suffix。

`model_args()` / `algo_args()` / `train_args(T_eff)` 是实际可用于 fresh HAPPO/VCritic 构造的独立配置。两 actor 为 `145→256→256→5`，critic 为 `143→256→256→1`，输入 LayerNorm、两层 ReLU、float32、无 recurrence、参数不共享。候选 gamma=.999、lambda=1、ValueNorm enabled、actor/critic 各 1 epoch/1 minibatch；旧评估 5/2 默认未改。K8、容量2048、每 episode420步、每 robot/episode2 requests、lifetime `2K` 等是显式候选预算语义，不授权实际执行、不保证在容量内完成 K 次，也不是论文最优超参数。

`validate_live_models()` 只读检查真实 HAPPO/VCritic/ValueNorm 类型、Linear/LayerNorm/ReLU 结构、三网参数及底层 storage 独立、device/dtype/finite、epoch/minibatch、Adam 精确参数归属与 LR/eps/weight_decay、ValueNorm shape/config/state。metadata/fingerprint 将 schema/reward/配置与预算一起冻结；旧 M3/N12、旧 reward 或字段顺序不同的 metadata 被拒绝。没有 checkpoint load/save。

## 5. 原对象、别名与 Journal

源码核对结果：`EventPolicyProposalEnvelope.validate_decision_bundle()` 要求同一 bundle；actor storage 的 slot-t refs 及历史 obs/mask/DVM 必须与它一致。route 把 `next_bundle` 赋给 `_current_bundle`，下一次 collect 从该对象开始，故本实现中的 `next[t] is current[t+1]` 有当前源码依据。I1/I2/I4 source 还分别检查 retained publication/window/generation 身份，不能仅比较 JSON 字段。

actor storage、bundle、envelope 与 evaluated terminal batch 的公开 tensor getter 返回 clone；facade DTO 有冻结的对象壳，但六元组内 dict/tensor 与 HARL critic buffer 本身仍可能被改写。因此 journal 每次完整成功的 `collect_step()` 后：

1. 从启用 retention 的真实 route 取得其刚提交的 **exact receipt / exact evaluated event_batch**；成功返回前抛错不计入 committed prefix。
2. 保留原 current/next bundle、proposal envelope、facade result、old terminal/history/learner DTO、reward receipt 的引用；不从 trace 重建。
3. 对已提交 actor/critic 当前与 next 数值、raw/logprob/DVM/active/RNN/mask/value/reward/done/timeout/effective 计算小型 SHA256 摘要。真实 tensor 留在原 storage，封存前和目标导入后重验；不保存另一整套 tensor 库存。
4. 从采样前保留 weights/grad/optimizer/ValueNorm 状态摘要，seal/preflight 必须仍相同。RNN/mask 摘要用单 state-slot clone；其余公开 storage getter 的临时 clone 不成为持久库存。

journal、route receipt/batch retention、reward ledger 的容量均受 T_max 限制。它们共享原小型对象，不复制 Camera RGBA。CPU alias 反例修改公开 getter 副本不会污染旧证据；直接修改公共 critic reward tensor 会被 seal 摘要拒绝。跨两 episode 后，第一 episode 的 terminal sidecar、原 bundle 与原 logprob 仍能读取。

## 6. 精确封存与唯一所有权

`Cr12CommittedPrefixJournalV1.seal_completed_prefix()` 要求非空、长度不超过容量、route/reward/collector/journal 连续相符、未计算 returns、模型/ValueNorm 未变、末步有合法 terminal/history、当前是原 T+1 bundle 且已进入下一 episode。`Cr12SealBoundaryEvidenceV1` 必须绑定该 run/domain/current publication，确认无 active request/live binding/pending receipt/pending terminal，两个 Camera OFF 且资源健康、无 poison。CPU witness 明确标 `cpu_synthetic`，不是实际 Camera 安全证明。

canonical `route.import_completed_prefix_v1()` 在内部完成：

1. source `COLLECTING → SEALING`，collector/buffer 同步失去普通写/更新权限。
2. 校验成功 receipt/batch 引用、actor cursor、critic prefix bitmap 与 `step=T_eff mod T_max`、无 holes、末 terminal/current/critic guard。
3. 用 `create_empty_prefix_buffer_v1(T_eff)` 与原 actor slot-zero factory 新建精确容量；target **不调用 reset**。
4. 用原 `storage.insert_transition()` 逐槽导入原 envelope/next bundle/active；用原 `buffer.insert_event()` 导入原 value/reward/next state 与已经 evaluated 的 batch。复制真实 RNN/mask 与 T+1 状态；不改旧 buffer 长度/cursor/bitmap。
5. collector 的显式 transfer 校验原 batches、每槽数据和 terminal keys，将已消费 ledger 的所有权交给 target；不调用 consume、不 ACK、不再 timeout forward。
6. 全部数值/身份对账后，source `SEALED_TRANSFERRED`，target `SEALED_READY`，产生 certificate。

满容量时原 HARL buffer.step 回绕为0是合法状态，完成判据是 bitmap/cursor，不伪造 `step=T`。短前缀新 target 也通过正常 insert 完成并回绕；没有补零时间行或只压缩 DVM=1 的行。

正常退休不是 poison。source 的 collect/reset/finish/returns/reviewed 更新及 collector ledger 清理均被 guard 拒绝；target 不能采样、二次 transfer 或领取第二许可。dry-run permit 不会激活 returns/optimizer 权限。新 target 将来经真实许可完成原 S10 后进入 `UPDATE_CONSUMED`，`next_rollout_ready=False`；旧默认 route 仍按原语义报告 True。

分配失败与 target 已分配/导入后失败都做了 CPU 故障注入：双方 `TRANSFER_FAILED`，旧证据保留，没有第二可更新 owner。另在 critic 已插入、actor 未提交处抛错，实际消费数为1而成功 journal 为0，该异常不能封存为正常数据。未实现通用回滚/恢复。

## 7. Reviewed adapter 接线与计数

`Cr12LearningCounterEvidenceV1` 分开记录 admitted_resets、logical_rebuilds、business_transitions、business_physics_ticks、setup_physics_ticks、collector_consumptions、storage_imports。reset==1 仍表示一次真实 admitted initial reset；内部 logical rebuild 不冒充新 reset。real_steps==T 仍表示确实采样完成的业务 transition 数；迁移 insert 不增加 physics/consume。

fresh CPU 成功例：容量32，**T_eff=19，2 episodes，8 C，228 synthetic business ticks**；证书 reset1/rebuild2，source collector 实际消费19，target 实际消费0、import19。两个 actor 有效行 `[8,15]`，其余15个 robot 时间行保留为 forced；不是压缩后的23槽 buffer。actor/critic collection forward 数为 `[8,15,19]`；seal/preflight/permit 没有增加 forward。fresh seed12345 是测试 fixture 种子，不是修改研究配置。

`preflight_real_isaac_single_transaction_v1()` 返回十项只读检查：owner、real_counts、complete_slots、terminal_keys、canonical_actor_evidence、current_identity、rollover_digest、critic_guard、valuenorm_interface、exact_partitions。复用原 `_resolved_config`、terminal reconcile、`_reconcile_bound_actor_evidence_v1` 与 `build_exact_partitions_v1`；actor evidence 容器的 advantages 是不被该 reconciliation 读取的空占位，不进入 plan/loss。

过去较晚才发现的 current/rollover 不兼容现在提前检查：当前 validator、各 actor final bundle、critic final share_obs 与根据真实 final bundle 创建的临时 slot0 digest 必须一致。临时只做 factory/比较，未调用 `after_update` 或 rollover。错误 reset/T、旧5/2配置、错误 schema、共享参数/不同 ValueNorm、陈旧 current、改变的资源/计数或 weights 均在许可前拒绝。

certificate 的 `preflight_reviewed_update()` 进一步对齐完整 CR12 profile/algo/train 配置、live 模型与冻结数据，重新读取当前资源及计数。`acquire_mock_execution_permit()` 只领一次 dry-run 许可；CPU witness 不能通过 certificate 申请真实执行许可。后续 real witness 的显式 `acquire_reviewed_execution_permit(dry_run=False)` 与原 adapter 的 `prefix_update_permit` 参数已接线，但本轮未调用真实分支。仍须原 repository/source hashes、terminal/effective evidence、immutable plan 和全部 reviewed transaction 校验；没有删减或绕过这些门。

## 8. ValueNorm、terminal 与 returns 边界

collector value 为原 float32 `[E,1]` critic-native 输出，reward 与 value 同槽；exact import 保留 reason/mask/timeout values，未把新 episode critic observation 替换旧 sidecar。TIME_LIMIT CPU 样例在原 collect 中只进行一次旧 episode sidecar critic forward，迁移没有第二次。

五个独立**合成固定 tensor**测试调用原 `compute_event_gae_returns_v2()`：两种 true terminal 的 return=当步 reward；TIME_LIMIT 的 `2 + .999×7 = 8.993` 不混入下一 episode；ordinary cut 的 `3 + .999×5 = 7.995`；两 episode reward `[1,2,100,200]` 的 returns 为 `[2.998,2,299.8,200]`；读取 fresh ValueNorm denormalize 前后 state 不变。这些不是 CR12 正式训练 returns。新数据 source/target 的正例未调用 compute_event_returns/finish_rollout。

## 9. CPU 检查、命令与工程修复

所有命令工作目录为 `E:\Project\IsaacLab_HARL`，指定解释器核对得到 `C:\isaacenvs\isaac45_harl\python.exe`，PyTorch `2.5.1+cu121`，实际 tensor device 为 cpu；cu121 包标识不表示运行了 CUDA。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -c 'import sys,torch; print(sys.executable); print(torch.__version__); print(torch.tensor([1.0]).device)'

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_learning_l1/repro/run_cpu_validation.py --output logs/scan_assignment/20261010_cr12_learning_l1/repro/cpu_validation_01

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_learning_l1/repro/run_cpu_validation.py --output logs/scan_assignment/20261010_cr12_learning_l1/repro/cpu_validation_02

$summary = Get-Content -LiteralPath 'logs/scan_assignment/20261010_cr12_learning_l1/repro/cpu_validation_02/summary.json' -Raw | ConvertFrom-Json
$files = @($summary.scoped_source_sha256.PSObject.Properties.Name) + @('logs/scan_assignment/20261010_cr12_learning_l1/repro/run_cpu_validation.py')
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -m py_compile @files
```

首次统一运行 56/56 +45 subtests 通过，11.968秒。最终旧默认回归收紧为构造时完全省略两个新增参数后，第二次统一运行仍 **56/56 +45 subtests 通过，12.297秒**；原01保留。输出目录采用独立序号，runner 拒绝覆盖已有目录。13份 Python 语法、scoped diff whitespace、主报告/新增导航链接、测试后源码摘要和空 index 检查通过。

| 测试文件 | 方法数 | 主要行为 |
|---|---:|---|
| `test_cr12_learning_contract.py` | 17 | 0/1/2 C、双 task owner、重复/foreign/history、R重claim、C+U、时间/abort、team/dtype/finite |
| `test_cr12_learning_profile.py` | 13 | 完整 v2 metadata、预算/计数、旧profile拒绝、实际模型参数独立性、ValueNorm只读 |
| `test_cr12_rollout_seal.py` | 16 | 短/满长度、2 episodes、NO_CLAIM/forced、timeout、empty/hole/missing commit、资源/计数/alias/转交失败 |
| `test_cr12_learning_integration.py` | 5 | fresh模型至mock permit、旧缺省route、容量前拒绝、schema前拒绝、target分配后双冻结 |
| `test_cr12_learning_returns_contract.py` | 5 | 纯合成 GAE：true terminal、timeout、ordinary cut、episode隔离、ValueNorm只读 |

测试不是纯 AST/string 检查。`NoLearningOperations` 只给 forbidden backward/Adam.step/ValueNorm.update/formal returns/after_update/torch load-save 安装失败陷阱；成功连接不 monkeypatch canonical validator、采样或私有字段。两处 factory/callback monkeypatch 仅注入必然失败，保留原 validator 后抛错，验证失败冻结；不用于构造 PASS。未 patch 的 stock `compute_returns()` 入口另外实际触发 typed `prefix_ownership` 拒绝，证明不是仅被测试陷阱挡住。

工程迭代中的局部错误已修：fixture 的空间占位对象被 HARL 类型分派拒绝后改为真实 Box；六元组第0项实际是 ordered obs dict，摘要改为逐 agent；authority result 没有 done 字段，绑定使用其真实 termination_reason；ValueNorm 使用实际安装路径；stateless ReLU 在两个网络位置共享对象，结构审查改按位置计数。U 测试改为当前 adapter 真实支持的 C+U。以上没有修改 authority 或降低 validator。

文档检查初次使用 `conda run python -c` 传多行参数，被 Conda 的换行参数限制拒绝；改为同一指定解释器的 stdin 脚本后通过，没有安装/修改环境。

正例采样至准入期间模型/VN/Adam 不变。另一个明确反例用 `torch.no_grad()` 临时写入一个 CPU actor 参数制造损坏，验证 preflight 拒绝后恢复；这是测试损坏注入，不能写成测试全程从未写过任何参数，也不是 backward/optimizer 更新。

## 10. L2/L3 前最小后续事项与审阅点

本轮没有发现阻止 CPU exact-prefix 接入的剩余核心接口缺口。下面是**未运行的下一阶段工作**，不由本报告自动授权：

1. L2 实施并验证真实 learning Host 的连续 episode、profile budget、lifetime request/camera 上限及实际关节/控制器状态继承；从 authority finalize 后、rebuild 前发 reward，再由 collector 前 gate 验证。旧 eval 不切换 reward。
2. 将真实 Camera/adapter/OFF/receipt/retirement/readback 接到 `Cr12SealBoundaryEvidenceV1` 与独立真实 counters supplier；当前 CPU healthy witness 不能替代此验证。确认普通 T cut 不暂停未结束请求；只在安全完整 episode 边界封存。
3. L3 经授权后对真实封存证书执行原 reviewed adapter/full transaction。原 returns、完整 immutable plan、factor/actor order、critic/VN、audit/rollover/S10 继续生效；permit 及一次性 target 的真实执行分支本轮只有源码审查，没有执行证据。
4. 本轮只实现一份 sealed batch 的单次所有权；后续多轮持续学习还需明确下一 online collector 的建立/继承流程，不将一次性 target 强行当可反复采样 runner。

请审阅三项接口决策：原 route 的默认关闭 retention/import 端口；以 run/domain/episode/task 绑定 authority reward、在 collector 前严格 team 校验；一次性 sealed target 与显式 mock/real permit、正常退休状态及真实 resource supplier 的责任边界。gamma/lambda/K/1×1 更新配置仍为已审首轮工程候选，不宣称策略性能或更优 MRTA。

本轮实际 **App/Kit/Isaac/真实 rollout/CUDA 推理/backward/optimizer step/ValueNorm update/rollover/progression/checkpoint load-save/Git 写操作均为0**；不继承旧 App 额度，不启动 L2，不执行 L3。Phase B CLOSED、既有 CR12 runtime PASS 与历史 FAIL 原分类保持。当前结果等待 GPT/用户审阅，未自行授予 GPT REVIEW PASS。

## 辅助证据对应表

`logs/` 受现有 ignore 规则影响，下列 CPU 原始证据仅在本机工作区可取，未提交；新 checkout 不会自动包含。源码、测试和报告也尚未由本轮暂存/提交。

| 结论/检查项 | 文件位置 | 关键字段或符号 | 用途 |
|---|---|---|---|
| Reward与source authority | [reward实现](../../../assignment_cr12_learning_contract.py) / [reward测试](../../../../../../test/test_cr12_learning_contract.py) | begin/complete/validate_receipt；owner/receipt反例 | 真实canonical类型+合成事实，非PhysX |
| Profile/模型/计数 | [profile实现](../../../assignment_cr12_learning_profile.py) / [profile测试](../../../../../../test/test_cr12_learning_profile.py) | validate_live_models、Cr12LearningCounterEvidenceV1 | frozen metadata及实际对象只读检查 |
| Journal/seal/backend | [seal实现](../../../assignment_cr12_rollout_seal.py) / [prefix测试](../../../../../../test/test_cr12_rollout_seal.py) | collect_step、seal_completed_prefix、certificate | 原对象/数字/所有权与失败边界 |
| canonical接口 | [route](../../../assignment_event_learned_route.py) / [buffer与collector](../../../assignment_event_critic_buffer.py) / [reviewed adapter](../../../assignment_event_training_real_isaac_adapter.py) | import/transfer/preflight/permit | 默认关闭扩展与未放宽原门槛 |
| fresh CPU正例 | [fixture](../../../../../../test/cr12_learning_fixture.py) / [integration测试](../../../../../../test/test_cr12_learning_integration.py) | CR12_L1_CPU_SYNTHETIC_FRESH_PREFIX | 19步/2episode/reset1/rebuild2/真实HARL模型，无优化 |
| 合成GAE | [returns测试](../../../../../../test/test_cr12_learning_returns_contract.py) | 五个math测试 | 不是正式训练returns |
| 最终CPU证据 | [summary02](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l1/repro/cpu_validation_02/summary.json) / [log02](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l1/repro/cpu_validation_02/cpu_tests.log) | 56 tests、subtests、source hashes、preserved files | 最终执行结果及六份旧执行文件未变 |
| 首次统一检查 | [summary01](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l1/repro/cpu_validation_01/summary.json) | 56/56、45subtests、11.968s | 保留旧默认回归收紧前的成功记录 |
| 复现与工作区 | [runner](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l1/repro/run_cpu_validation.py) / [工作区快照](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l1/repro/workspace_baseline.json) | 指定五模块；snapshot时点见正文 | 不跑历史全资格，不覆盖日志 |
| 交付静态检查 | [语法结果](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l1/repro/syntax_final.json) / [链接与摘要检查](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l1/repro/delivery_audit.json) | 13份Python；missing_links/source_drift/index均空 | 仅本次交付，非旧证据库存全审计 |
| 已审前提 | [学习设计](../20261009/CR12_LEARNING_READINESS_AND_CONTINUOUS_ROLLOUT_DESIGN.md) / [已接受真实策略闭环](../20261009/CR12_POLICY_EVALUATION_STARTUP_RECOVERY_AND_RUNTIME_REPORT.md) | 上轮设计与runtime历史 | 保留原事实，不能代替本轮学习运行 |
