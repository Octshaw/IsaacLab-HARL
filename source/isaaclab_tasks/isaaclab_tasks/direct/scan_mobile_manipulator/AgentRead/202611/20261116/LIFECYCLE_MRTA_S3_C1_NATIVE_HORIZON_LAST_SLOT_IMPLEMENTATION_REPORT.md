# S3-C1：Native Horizon 末槽与 Episode/Rollout 边界一致性

日期：2026-11-16，机器本地时间。最终分类：

- `S3_C1_HORIZON_LAST_SLOT_CPU_PASS`
- `S3_C1_HORIZON_LAST_SLOT_NATIVE_PASS`
- `AWAITING_GPT_REVIEW`

本轮完成源码修复、定向 CPU 检查及**一次**真实 E1/M2/N4、H=24 business intervals 的原生验证。两个真实 D12 均进入原 Canonical Collector，末槽为 TIME_LIMIT，保留 pre-reset actual Critic 来源；原资源清理及自然进程退出通过。没有执行优化更新，没有接入 bounded native training，没有进入 C2/C3。

## 1. 起点与文件范围

仓库 `E:\Project\IsaacLab_HARL`；branch `main`；HEAD `c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`。开始时 index 为空，tracked dirty 为两个导航与 R3-C 的 `assignment_optimization_checkpoint.py`；另有 R1–R3-C 的 17 个 untracked 源码、测试和报告。全部保留；本轮没有执行 Git staging、commit、push、reset、checkout、clean、stash、rebase 或 cherry-pick。

路径缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`；`S=scripts/environments/`；`Q=source/isaaclab_tasks/test/`。

| 实际修改 | 作用 |
| --- | --- |
| `S/_cr12_multi_robot_bridge.py` | Horizon 不再在 facade/Collector 前抛错；完成交接与提交后发布停止事实；成功路径仍走原 reset |
| `S/_cr12_multi_robot_runtime.py` | 已提交 Horizon 后调用原 seal/stop/cleanup，保持 `_complete=False`，不进入学习更新 |
| `S/_cr12_shared_learning.py` | 为 terminal committed slot 写紧凑来源数据，支持只读 Mapping 序列化 |
| `T/assignment_cr12_execution_adapter.py` | 移除将 TIME_LIMIT 与 OFF/hold cleanup 混为一谈的专属条件；保留真实 boundary、binding、C/R handoff 检查 |
| `T/assignment_event_runtime_facade.py` | 增加默认关闭的 `terminal_without_reset` 显式交接参数，复用原 factory、Ak completion、copy/ACK |
| `T/assignment_event_terminal_transport.py` | 同 Episode terminal P2 的 TIME_LIMIT 校验，保留原 autoreset 默认合同 |
| `T/assignment_event_terminal_learner_transport.py` | 校验 stopped TIME_LIMIT 的来源、generation、authority receipt/token；允许没有 autoreset 的 episode generation |
| `T/assignment_event_learned_route.py` | 将 stopped tail 送入原 Collector；不索取虚构的新策略 bundle |
| `T/assignment_event_actor_collection.py` | 保存末槽真实动作；支持无下一决策的 inactive terminal tail |
| `T/assignment_cr12_rollout_seal.py` | 记录真实末槽后进入现有 journal 的 `TERMINAL_COMMITTED` 状态，阻止被误当作可继续训练的 prefix |
| `Q/test_cr12_horizon_last_slot.py` | 新增六组定向 CPU 测试 |
| `Q/test_cr12_shared_evaluation_bridge.py` | 更新原 incomplete-Horizon 测试：合法返回、一个 ACK、无 failure；保留原 1058 D12 推进 |
| 本报告、`TASK_PROGRESS.md`、`REPORT_INDEX.md` | 一份新报告及最小前插导航；历史正文不改 |

没有改 R1–R3-C bounded 模块/测试、原 GAE、HAPPO Loss/Factor、checkpoint 格式、默认 Horizon、Camera/IK、运动速度、Task CSV、场景规模或 installed HARL。原生临时配置及验证脚本位于 ignored `logs/scan_assignment`，不作为生产依赖。

## 2. 原调用链和直接根因

实际 Shared 链为：原 native callback/Controller 推进并复制共同 source boundary → `observe_interval` 累计 12 个 interval → 主线程 `MultiRobotRuntime.service_main` → `bridge.finish_block` → 捕获 pre-reset physical snapshot → Adapter build_report → Authority finalize → team Reward Ledger complete → receipt/业务 block 记录 → terminal handoff → Learned Route → Canonical Collector/journal → 外层 Episode/App 控制。

原 `_finish_block` 已在 Authority 前计算 `horizon = business_intervals == business_interval_limit`，传入 `physical_truncated/time_limit_reached`。原 SUCCESS 优先逻辑是 `will_finish` 时不设置 time-limit flags，最终完成仍由 Authority 确认。

直接缺口有两层：

1. incomplete Horizon 分支在 Reward 发行、`blocks.append` 之后，`facade.finish_pending_step` 和 `learning.complete` 之前抛出 `AdministrativeHorizonReached`。Bridge 的外层 `except BaseException` 将其送入 post-authority failure/`bridge.fail`；Runtime 主线程又捕获并送入 `runtime.fail`。因此 blocks/Reward 可以存在而 Collector 缺最后一槽。
2. 原 terminal transport 强制当前 P2 为 autoreset 后状态，而 Bridge reset 拒绝 live binding。仅把异常挪到后面仍不能完成合法 handoff。更接近 native 的移动中 CPU fixture 还证明 Adapter 的 `unsafe_time_limit` 条件会在 Authority 前要求 OFF/hold，提前拒绝移动中的 Horizon。

`AdministrativeHorizonReached` 类型及超过固定 H 的新 OPEN/native interval 拒绝仍保留；当前已完成末槽不再通过该异常结束。不是吞异常后假称已提交。

## 3. 修复后的顺序与约束依据

```text
真实第 H 个 interval / 完整 D12
  → 同 boundary 的 pre-reset physical snapshot
  → 原 Adapter + Authority finalize（SUCCESS 优先，否则 TIME_LIMIT）
  → 原 Reward Ledger 恰好发行一次
  → 原有效 completion receipt 处理（如该 D12 确有完成）
  → Ak successful return / 原 facade terminal copy + atomic ACK
  → 原 I5 learner transport / Collector / Actor slot / committed journal
  → Horizon ACK diagnostic / administrative_horizon
  → Runtime HORIZON_COLLECTED_NO_UPDATE
  → 原 seal、Timeline stop、Camera/source cleanup、App close
```

没有新增停止预算、最低 DVM、NO_CLAIM 上限、强制 release/回零或新失败条件。删除 `unsafe_time_limit` 的依据是其把人工截断错误地等同于设备 handoff 完成；不删除会让正在执行的合法 D12 无法进入 Authority。Completion/cancellation 的 `healthy`、idle 的 OFF/hold/no-pending、真实 native boundary 和 binding identity 检查继续执行。Horizon 只停止采集并交回原 App 清理流程，不给设备清理颁发成功事实。

## 4. Terminal transport、来源与 exactly-once

`terminal_without_reset=False` 保持原默认合同。显式 stopped 分支仅接受同 Episode/Transition 的 `TIME_LIMIT / terminated=False / truncated=True`，并核对 current result、store version、facts token、authority receipt。复制的 sidecar 仍经过原 artifact binding 验证，ACK 后 current P2/Store/window 中立性检查不变。

Learner transport 核对 pre-step publication identity、source/expected transition generation、终态 key、reason 和 authority identity。旧 autoreset 分支仍要求 Episode generation 增加。Collector 仍执行原 correlation ledger、一次消费和 Critic buffer insertion；journal 还核对 Reward admission/result 与 facade/terminal identity。

stopped tail 没有合法下一 policy decision，所以 `next_decision_bundle=None`；下一 Actor 数值槽为有限中性值、available/DVM/active 为零，不成为 Actor 样本。**当前末槽**真实 raw/action logprob/DVM/effective 保留。下一 Critic 槽使用原 sidecar 的真实 143 维 actual pre-reset observation；TIME_LIMIT 的值评估仍由原 I5 Collector 完成，不复制 GAE 或 R3-B projection。

源 sidecar 在 Bridge 的当前两机器人 D12 boundary 捕获，未调用物理 reset、未构造 post-reset policy bundle。通用 sidecar 的 `capture_timing` 字符串仍沿用旧 `_get_dones before autoreset` 标签；本次真实调用点是 Bridge，而非 ScanMobileManipulatorEnv._get_dones。可核验的本次 provenance 为 `copied current two-robot D12 native boundary`、旧 episode/transition key、physical source、`post_reset_reconstruction=false` 和复制后的数值。

无 Actor DVM 时仍提交 Critic/Reward；CPU 测试覆盖双方都 forced Continue 的末槽，不补 Actor 决策。重复完成/消费被原 pending/journal/correlation 合同拒绝，没有第二次 Reward 或 Collector insertion。

## 5. SUCCESS、Horizon H 与 Rollout K

最后一个 D12 恰好完成四个 required tasks 时：原 Authority SUCCESS、`terminated=True/truncated=False`、一个 terminal、原 logical rebuild/ACK。CPU 短 H 与原 1058-D12 回归均覆盖成功优先。

未完成时达到 H：TIME_LIMIT，保持未完成任务与 ownership，无额外 C/R/failed pair/reward penalty。原 GAE 对 TIME_LIMIT 保持 bootstrap=1、trace continuation=0；pre-reset value 与新 Episode 初态分离。原 GAE/ValueNorm 数值回归通过，不宣称本次已跑 native bounded GAE。

K 仅为数据窗口：测试在 H36 内观察 K2 个完整 D12，仍为 nonterminal，next bundle 和 live binding 保留，没有 reset/release/reward 附加事件。本轮没有实现固定 K 驱动或 update 后继续原 Episode 的完整循环。`TERMINAL_COMMITTED` 的 stopped route 不可直接 seal/resume 为旧学习更新；C3 仍需明确新 Episode/reset 与 bounded 接线。

## 6. CPU 验证、失败及修正

解释器确认：`C:\isaacenvs\isaac45_harl\python.exe`；工作目录为仓库根。CPU 物理样本、Camera frames、plant 明确为 synthetic；使用原 Bridge、Authority、Reward Ledger、typed transport、Collector 和 common-clock Runtime，不用伪 Collector 证明接线。

| 验证 | 实际结果 |
| --- | --- |
| C1 六组：普通/末槽、DVM0、来源/重复、SUCCESS、K、原 Runtime 关闭顺序 | 最终 6 tests / 20.412s / OK / exit 0 |
| 原 shared learned conflict/partial + 12项 multi-robot Bridge + R3-A/B terminal/GAE 四项 | 18 tests / 3.599s / OK / exit 0 |
| 原 I4 pre-reset/ACK/错误来源四项与 I5b GAE三项 | 7项 PASS / exit 0 |
| 原 1058 D12：最后一槽四 C 成功、未完成 Horizon | 2 tests / 33.290s / OK / exit 0 |
| 修改 Python 内存语法编译、空白、Git diff | 收口检查通过；不生成 pyc |

执行命令（均使用同一环境）：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B source/isaaclab_tasks/test/test_cr12_horizon_last_slot.py
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B -c "import sys,unittest; sys.path[:0]=['source/isaaclab_tasks/test','scripts/environments']; names=['test_cr12_shared_learning.SharedLearningTests.test_conflicting_raw_proposals_and_no_claim_retained','test_cr12_shared_learning.SharedLearningTests.test_pending_once_and_partial_does_not_commit','test_cr12_multi_robot_bridge','test_assignment_bounded_policy_history.BoundedHistoryTests.test_t10_t11_timeout_and_rollout_boundary','test_assignment_bounded_policy_history.BoundedHistoryTests.test_t10_true_success_and_unrecoverable_terminal','test_assignment_bounded_policy_update.BoundedUpdateTests.test_t02_t04_t05_timeout_boundary_and_valuenorm_oracle','test_assignment_bounded_policy_update.BoundedUpdateTests.test_t03_true_terminals_cut_bootstrap_and_trace']; r=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(n) for n in names)); sys.exit(not r.wasSuccessful())"
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B -c "import sys; sys.path.insert(0,'scripts/environments'); import test_assignment_phase_b2_i4_authoritative_prereset_terminal_critic_sidecar_pure as i4; import test_assignment_phase_b2_i5b_time_limit_gae_valuenorm_semantics_pure as g; tests=[i4.test_i4_1_timeout_presence_and_dimension_418,i4.test_i4_3_capture_and_reset_mutation_isolation,i4.test_i4_4_safe_historical_copy_then_atomic_ack_and_recovery,i4.test_i4_5_wrong_snapshot_and_wrong_binding_fail_closed,g.test_i5b_01_mixed_reason_hand_computed_vector_gae,g.test_i5b_02_autoreset_trap_and_trace_stop,g.test_i5b_03_reason_mask_mismatch_fail_closed]; [(t(),print(t.__name__+': PASS')) for t in tests]"
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B -c "import sys,unittest; sys.path[:0]=['source/isaaclab_tasks/test','scripts/environments']; names=['test_cr12_shared_evaluation_bridge.SharedEvaluationBridgeTests.test_last_legal_D12_four_C_has_success_precedence','test_cr12_shared_evaluation_bridge.SharedEvaluationBridgeTests.test_incomplete_exact_horizon_preserves_authority_and_live_binding']; r=unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(n) for n in names)); sys.exit(not r.wasSuccessful())"
```

开发过程失败如实保留：Python 3.10 无 unittest.enterContext，改用 ExitStack；fixture 同选一任务导致 conflict，改用两项合法不同选择；sealed expectation 不能 dataclasses.replace，负向测试改为显式拷贝损坏；嵌套学习 guard 拒绝第二个 fixture 的 torch.save，先结束前一个 guard。随后 common-clock Runtime 暴露 `unsafe_time_limit`；修复后又因旧 business reviewer 将普通 `m2_terminal_ack` 解释为四任务成功而拒绝，改为独立 `m2_horizon_terminal_ack` 诊断事件。增加紧凑来源落盘后发现 MappingProxy 不能 JSON 编码，扩展原 plain 转换为 Mapping。以上均在 App 前修复并通过最终六组检查。

没有重跑 Phase B 学习闭环或全量历史测试矩阵。R3-B 的既有 setUp 包含其受控 CPU transaction；这是 terminal/GAE 定向回归的原 fixture，不是新增 native training。

## 7. 唯一一次 Native 配置与执行

本机证据根：`logs/scan_assignment/20261116_cr12_fixed5s_handoff_s3_c1_horizon/`，下称 `G/`。正式原生输出仅 `G/attempt_01/`。

复用原 `run_cr12_shared_speed_margin` / `run_cr12_mounted_transfer` / owned supervisor / CompactRecorder，实际场景为既有 staggered E1/M2/N4。`G/repro/c1_native.py` 只在本进程内设定测试 H=24 business intervals（2 D12），原 repo 默认 H 未改。源采集、Controller、Camera、App 启停预算与 validators 保持；临时配置及 wrapper 字节绑定到 frozen direct inputs。移除可选 GUI observation，不新增视频或图像采集入口。原 SharedLearningSession 自动保留一份 W0，不产生 W1/update。

离线准备先因不符合原 run-group 命名规则被拒绝，旧输出保留于 `logs/scan_assignment/20261116_s3_c1_horizon/`。换用原认可目录名后，首次 supervisor prepare 又发现 profile 提前/延后导入导致 measurement budget 的 20580/24 不一致；修正配置以始终保留原 measurement budget，并重绑配置，原 CPU结果和旧 frozen 文件保留。两次均 App count=0。没有绕过 validator，也没有把旧测试改为新运行结果。

最终实际命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B -X utf8 logs/scan_assignment/20261116_cr12_fixed5s_handoff_s3_c1_horizon/repro/c1_native.py prepare
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B -X utf8 logs/scan_assignment/20261116_cr12_fixed5s_handoff_s3_c1_horizon/repro/refreeze_config.py
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B -X utf8 logs/scan_assignment/20261116_cr12_fixed5s_handoff_s3_c1_horizon/repro/c1_native.py supervisor --attempt 1 --prepare --preflight-input logs/scan_assignment/20261116_cr12_fixed5s_handoff_s3_c1_horizon/repro/preflight_input_02.json
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B -X utf8 logs/scan_assignment/20261116_cr12_fixed5s_handoff_s3_c1_horizon/repro/c1_native.py supervisor --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B logs/scan_assignment/20261116_cr12_fixed5s_handoff_s3_c1_horizon/repro/verify_c1_native.py
```

prepare/refreeze/最终 supervisor prepare 与离线 verifier 均 exit 0；正式 supervisor 命令 **exit 1**，不得改写为 0。目标 Python PID 35868 与 Conda 子进程均 exit 0。App attempts consumed=1，elapsed=49.156s，没有第二次 App。

## 8. Native 实际数据与退出解释

| 项目 | 实际证据 |
| --- | --- |
| Physics | initialized 2 + business 24 = completed 26；pending=0 |
| 完整 D12 | 2 blocks、2 finalize、2 Reward、2 Collector/Actor storage insertion、2 committed slots |
| 第一槽 | key `(0,0,0)`；raw `[1,4]`；effective `[1,-1]`；nonterminal |
| 最后槽 | key `(0,0,1)`；raw `[1,3]`；effective `[1,3]`；reason=3/TIME_LIMIT |
| Flags | terminated=false、truncated=true；next decision absent |
| Reward | 每槽 -0.0004、业务时间0.1s；总 -0.0008，无完成奖励/额外惩罚 |
| Terminal identity | facts_consume_token=1、authority_receipt_id=2，与末槽及 Horizon outcome 一致 |
| Pre-reset | 实际143维、全有限、provenance 来自同一 D12；post_reset_reconstruction=false |
| Lifecycle | completion=0、release=0、receipt/retire=0、logical rebuild=0；ownership `[[-1,0,-1,1]]` 保留 |
| Actor 数据 | 真实 DVM 共3行；末槽 robot0 forced Continue，robot1 真实选择；双方零DVM由 CPU覆盖 |
| ACK/停止顺序 | journal sequence 3287 block complete → 3288 Horizon ACK → 3289 administrative Horizon → 3291 collection closed；collector_committed=2 |
| 学习状态 | `HORIZON_COLLECTED_NO_UPDATE`，update_count=0 |
| Cleanup | Timeline stop返回且 STOPPED observed；双Camera release返回 complete；source views/subscriptions/tensor cleanup返回 |
| Process | resource_closeout_pass=true、process_exit_pass=true、全所属进程自然退出、remainder=0、forced termination=false |
| 原生异常 | runtime first_failure=null，errors=[]，native_fault_evidence=[]，native audit clean |

原 supervisor 的标准目标仍为四任务完整完成，所以保留 `M2N4_INTEGRATED_DEMO_PREFIX_ONLY`、`BOUNDED_ATTEMPT_CLOSED`、`full_independent_semantics=false`、supervisor_exit_code=1、milestone_stop_required=true。这与本轮故意在未完成时触发 TIME_LIMIT 的目标不同。本报告的 C1 Native PASS 来自上表边界检查和原 resource_closeout_pass，不覆盖或重标原总体 verdict。

`app_close_call_begin` 已观测，fast shutdown 后自然退出，但 `app_close_returned=NOT_OBSERVED`；`physical_stop=STOP_UNCONFIRMED` 原样保留。这里证明的是原资源清理合同及进程退出，不证明独立物理静止，也不是实体机器人集成。

离线 verifier 只读取本次 raw/committed slots/result/outer result，验证唯一 key、奖励次数、reason、来源、事件顺序与 cleanup，退出码0。它不能把 CPU fixture 变成原生证据，也没有创建或重放 App。原 trace 共16,203,543字节，只有此次26个真实 physics interval；未新增视频或RGBA库存，未清理历史 ignored logs。

## 9. 收口、限制和后续最小工作

HEAD/branch/index 与起点一致；index 为空。本轮保留 R1–R3-C 起点文件的完整 SHA256，两个导航仅前插，原字节后缀保留。最终 `git diff --check`、新增/修改源码语法及新增文档链接检查通过。累计工作区为14个 tracked modified、19个 untracked；其中包含起点已有修改，不能全部归于 C1。

剩余边界：C1 stopped terminal tail 只负责完整历史提交与关闭；不提供 terminal 后的物理 reset、不把旧 live bindings 转移到新 Episode、不提供 fixed-K multi-Episode driver 或新的 checkpoint恢复。R3-B 的 capacity pre-reset projection/value 和 R3-C optimizer continuation 接入真实采集仍留给 C3。M3/N50 场景仍留给 C2。没有修改/验证 headless、相机成功阈值、IK、任务故障规则、速度、formal performance 或统一策略泛化。

后续最小建议是先独立审阅显式 no-reset terminal 分支、Actor terminal tail 无资格语义、source/Reward exactly-once 及本次原生退出证据。经用户另行授权后再实施 C2/C3。本轮到此停止。

## 10. 辅助证据入口

| 结论/检查 | 文件位置 | 定位与适用范围 |
| --- | --- | --- |
| Bridge/Runtime 顺序 | [Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py)、[Runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) | `_finish_block`、`service_main`；生产源码 |
| 原 typed handoff 扩展 | [Facade](../../../assignment_event_runtime_facade.py)、[terminal transport](../../../assignment_event_terminal_transport.py)、[learner transport](../../../assignment_event_terminal_learner_transport.py) | explicit stopped TIME_LIMIT；默认 autoreset 合同保留 |
| 原 Collector 接线 | [Learned Route](../../../assignment_event_learned_route.py)、[journal](../../../assignment_cr12_rollout_seal.py) | `complete_collect_step`、`TERMINAL_COMMITTED` |
| CPU契约 | [C1 tests](../../../../../../test/test_cr12_horizon_last_slot.py) | 六组；synthetic physical IO |
| 既有能力边界 | [R3-C report](LIFECYCLE_MRTA_S3_C0_R3C_BOUNDED_FULL_CHECKPOINT_CONTINUATION_REPORT.md) | 历史正文未改，不自动扩大为 native training |
| 最终CPU记录 | `G/repro/cpu_observation.txt`、`cpu_observation.json` | 6/6；refreeze保留旧report并区分配置变更 |
| 原生末槽 | `G/attempt_01/shared_learning/committed_slots.jsonl` | 两槽，terminal_source；SHA256 `d9e77469ce73933413e2e62092a07debc008b429c6e4fc7b5296bdb1e3734145` |
| 原生来源与顺序 | `G/attempt_01/probe_trace.jsonl` | 单次真实 raw；SHA256 `05559e144e4a9f98a26659b62fd579ac01c02ac36e043228f3e6f8780b6898c3` |
| 原始关闭结论 | `G/attempt_01/result.json`、`supervisor_result.json` | 原始 prefix/exit1、resource cleanup与exit0都保留 |
| C1 离线核对 | `G/attempt_01/c1_boundary_verification.json`、`G/repro/verify_c1_native.py` | 只核对本次C1要求，完整 evidence hashes |
| 唯一App命令及授权绑定 | `G/repro/c1_native.py`、`refreeze_config.py`、`preflight_input_02.json`、`G/attempt_01/command.json` | 临时H24；原owned supervisor和validators，零重试 |

`G/` 的文件仅本机保留且被既有 ignore 规则排除，fresh checkout 不自动包含。生产代码及可复用 CPU 测试不依赖这些日期目录。
