# CR12 Shared HAPPO — CPU Lifecycle Verification + B-Native Recovery

日期：2026-11-15，Asia/Shanghai。仓库 `E:\Project\IsaacLab_HARL`，`main@0349eea53cea95607656f578d41695e702785fe5`。工作树实现，未暂存/提交。

## 1. 当前结论

A阶段6项CPU测试通过。B使用唯一fresh App完成4/4任务、878个完整D12及878个canonical collector slots，取得terminal/ACK、实际T_eff=878的exact-prefix，并沿原reviewed链完成一次真实HAPPO更新、S10与progression；W0/W1在App退出后的独立CPU进程严格加载PASS。**本轮已取得移动共享CR12的on-policy执行—采集—更新—snapshot闭环证据。**

这是一条轨迹和一次工程集成验证，不证明学习效果、泛化或优于nearest。C未执行；等待GPT独立审查后再决定其授权。关闭与独立raw复核的最终结果见第8节，不能由学习成功替代。

## 2. 起点、范围和版本

直接起点是[上一轮延后首次route与B原生报告](CR12_SHARED_HAPPO_DELAYED_FIRST_ROUTE_AND_B_NATIVE_REPORT.md)，此前还有[A+B实施](../20261114/CR12_SHARED_HAPPO_LEARNING_AB_IMPLEMENTATION_REPORT.md)及[CPU准入阻断](../20261114/CR12_SHARED_HAPPO_LEARNING_B_NATIVE_RECOVERY_REPORT.md)。三份报告、旧raw/W0和失败源码均保留。

上一轮实际step38：完整D12=3、collector=2；learned全forced走baseline `begin_without_new_claim`，返回 `EventFacadeStepResult` 而非canonical `EventFacadeProposalStepResult`。退出后已修复learned K=0 resolver路径和INITIAL_AUTHORED统计投影。当前读取并对照上一轮 `post_native_cpu.json` 的10个源码hash，全部精确匹配；没有把旧App改写为PASS。

本次开始时暂存区为空、tracked dirty=24；tracked及untracked准确清单在 `G/repro/starting_state.json`。包括此前学习集成源码、三份历史报告及未跟踪测试/模块，不能算成本轮全部改动。用户授权最小CPU生命周期检查，成立后一个fresh App、一条on-policy episode、最多一次reviewed update与独立snapshot加载；C未授权。无Git add/commit/push/reset/checkout/clean，无历史清理。

`S/`=`scripts/environments/`；`Q/`=`source/isaaclab_tasks/test/`；`G/`=`logs/scan_assignment/20261115_cr12_fixed5s_handoff_forced_continue_happo_01/`。

## 3. A阶段实际改动

- `Q/test_cr12_shared_learning.py`：增强原有测试，不另建Authority/Resolver/Collector。增加逐槽canonical类型、current/next bundle对象身份、actor raw/mask/logprob、critic cursor与reward receipt核对；将runtime前缀延长到step50，覆盖两个连续全forced D12及下一OPEN；直接观察K=0准入前后P2/Store/binding；补充不同任务的初始双Actor提议、完成后再分配和terminal/seal断言。
- `S/_cr12_shared_evaluation_stream.py`：INITIAL_AUTHORED只有在无live binding时才能投影为统计IDLE；如与当前binding矛盾，离线统计保留错误。未新增物理停机门，原始phase/clock不变，IDLE不表示稳定、到站或成功。
- `S/prepare_cr12_shared_learning.py`：新增 `--lifecycle`，仅执行现有shared learning六项测试并绑定源码/输入；默认旧集合和`--recovery`保留。

原learned K=0生产修复、延后first-route合同、Authority、控制器、Camera、HAPPO数学未重新实施。

## 4. CPU覆盖对应表与证据边界

所有物理samples/plant/Camera ports明确为synthetic；不存在新的PhysX App。正式准备 `Ran 6 tests in 37.632s, OK`，证据为 `G/repro/cpu_observation.json/.txt`。

| 合法路径 | 实际测试 | 直接验证 | 尚未覆盖 |
|---|---|---|---|
| 双DVM，不同任务；双NO_CLAIM；共享t0冲突 | `test_conflicting_raw_proposals_and_no_claim_retained` | 原resolver一位Owner；输家raw/logprob和历史mask不被effective覆盖；不同任务[1,3]各自绑定 | synthetic proposal指定，无native冲突动力学 |
| 初始NO_CLAIM、延后首次Claim、混合DVM | `test_no_claim_then_legal_first_claim` | r0→t1、r1 NO_CLAIM；step14 r1→t3，DVM=[false,true]；current baseline/plan/residual及原runtime target消费 | 本CPU短前缀未到arm session |
| 连续全forced | 同上，推进至step50 | step26/38/50的K=0真实生产入口；两个全forced完整D12，next/current与cursor连续；不重采样/不Claim | 不是全任务动力学完成 |
| 持续初始无任务状态 | `test_initial_no_claim_survives_next_source_and_complete_d12` | 无binding/plan/session，原passive/source跨过12业务interval；collector一次 | 长期idle物理行为未由CPU证明 |
| Authority Complete、退役、再分配、全部终态 | `test_current_profile_and_full_async_episode_seal` | 正式bridge/Authority/Camera FSM；4个唯一claim/capture/task身份；完成任务不再出现在mask；4次Camera/Adapter退役；一次terminal/ACK；exact-prefix数据入口 | completion物理输入为synthetic；无完整native runtime控制动力学 |
| 安全update调用边界 | `test_initial_no_claim_dispatch_and_update_boundary` | 原主循环hook在owner/handoff结束后仅调用一次；非法active边界拒绝 | stub update不是HAPPO更新 |
| K=0 reviewer与初始IDLE投影 | `test_no_claim_then_legal_first_claim`及当前源码核对 | runtime前缀的numeric/business/metrics无错误；合法INITIAL_AUTHORED统计IDLE；live binding矛盾输入拒绝 | IDLE不证明物理稳定；旧baseline forced `resolution=None`解释分支由源码确认保留，本轮未新增该格式原生实验 |
| partial与重复begin | `test_pending_once_and_partial_does_not_commit` | 3个partial interval不产生reward/collector，重复begin被拒绝 | 不构造TIME_LIMIT学习支持 |

### 4.1 连续forced及逐D12一致性

真实MultiRobotRuntime CPU fixture先完成混合分配，再连续运行到step50。setup=2、业务48 intervals、完整D12=4、reward receipts=4、collector slots=4；Claim batches/bindings始终2，Complete/terminal ACK为0。

测试只在CPU指定初始与延后proposal；计数区分stochastic调用与snapshot deterministic probe。step14后stochastic调用数保持 `[1,2]`；step26/38/50的原 `begin_resolved_proposals` 实际执行，selected_env_ids为空，准入前后current P2为同一个对象、Store版本不变、两份binding对象不变。**这个不变性只指K=0准入，不是跨Authority finalize要求P2永不变化。**

两个已完成全forced槽的facade result均为真正生产路径返回的 `EventFacadeProposalStepResult`，claim_artifact=None，source/post-claim publication身份相同。每槽保留原forced task、历史mask、DVM=false、logprob=0；critic时间线连续、每槽reward=-0.0004，未增加Actor决策。

公共断言逐槽核对：journal index、collector consumption、critic cursor、actor next_action_slot；reward receipt与ledger是同一个对象；相邻receipt.next_bundle与下一receipt.current_bundle同一对象；storage bundle refs/raw/logprob/DVM/available mask逐一相符。名义Δτ=.1秒，reward=ΔC-.0004。

### 4.2 再分配、终态和seal

full async测试并非直接伪造最终terminal：循环使用原bridge开始/结束D12，经Camera请求/回执和Authority产生中间Complete，退役后继续新的Claim，直至4任务完成。新增断言要求4个唯一claim token/capture identity、4个不同task，至少一机器人多次合法领取；每个新Complete只出现一次，已完成task不再允许选择。

最后一个terminal槽只提交一次；所有D12均有一个reward/collector；总奖励 `4-.0004*T_eff`。原canonical seal校验episode、source/target storage和前缀digest；target容量为实际T_eff，保留同一个末端current bundle。mock permit成功只说明数据能到原reviewed入口；CPU synthetic来源的真实execute被拒绝，progression update index仍0。

此测试为loader单独生成标记 `SYNTHETIC_LOADER_TEST_NO_UPDATE` 的临时W1，未进行优化，不能作为本轮native W1证据。原session continuation/retarget的CPU历史证据仍见上一报告，源码未变；本轮没有扩展为完整长CPU多任务动力学测试。

### 4.3 测试观测代码的两次修正

最初包裹不可变facade实例方法失败，改为仅包裹类方法并调用原实现；随后观测代码在main阶段误调用受owner约束的native_clock，改为读取已接受sample的clock。两者都是本轮测试观测代码问题，未修改或放宽生产owner/facade保护。

准备失败结果分别保存在 `cpu_observer_failure.*`、`cpu_observer_clock_failure.*`，最终 `cpu_observation.*` 是修正后的6项PASS；未删除或回写失败记录。未重跑37项A集合、Phase B资格或固定底盘L3。

## 5. B场景、W0及执行结果

本轮确实启动了一个fresh App：`G/attempt_01`，App PID **34728**、creation FILETIME `134391850192773604`；run instance `20261115_cr12_fixed5s_handoff_forced_continue_happo_01_attempt_01`。App以`C:\isaacenvs\isaac45_harl\python.exe`运行，监督器PID28688。真实PhysX/Articulation与Camera执行，非CPU synthetic。

固定场景staggered-multidirection-demo，E1/M2/N4，r0{0,1}/r1{0,2,3}，Actor145/Critic143/Discrete5/NO_CLAIM4。Learning=`cr12_shared_happo_learning_ab_v1`；control=`mobile_shared_initial_anchor_policy_v1`；motion=`integrated_demo_no_initial_anchor_v1`；trust=`no_initial_anchor_box`。初始化/actor-order seed=20261114，deterministic=False。正式派生预算20580 business intervals/1715 D12；未修改Horizon、合法pair、WORLD goal、速度或动作mask。

新的真实W0在采样前导出，与上一轮的完整Actor state digest、模型参数、schema、seed/orderseed和首次collection前完整torch RNG state精确匹配（`G/repro/W0_comparison.json`）。不通过重播种或动作覆盖制造一致。

### 5.1 全部实际Actor决策

槽号从0开始。初始source step=1，原fresh setup结束后的业务start step=2；其余source/start相同。未列出的872槽均为全forced K=0；日志字段`actor_selection=stochastic`是策略模式标签，不能把每条D12日志误算成一次真实stochastic调用。

| Collector槽 | 业务start step | DVM | Raw Proposal | Effective | behavior logprob r0/r1 |
|---:|---:|---|---|---|---|
| 0 | 2 | [true,true] | [1,4] | [1,-1] | -1.0944849253 / -1.3918579817 |
| 1 | 14 | [false,true] | [1,3] | [1,3] | 0 / -1.3958173990 |
| 370 | 4442 | [false,true] | [1,4] | [1,-1] | 0 / -1.1036258936 |
| 371 | 4454 | [false,true] | [1,2] | [1,2] | 0 / -1.0996125937 |
| 380 | 4562 | [true,false] | [4,2] | [-1,2] | -0.6906743646 / 0 |
| 381 | 4574 | [true,false] | [0,2] | [0,2] | -0.6956192851 / 0 |

真实DVM行：r0=3、r1=4，总7；自然NO_CLAIM分别1/2次。r1从初始NO_CLAIM在step14合法建立首次route；完成t3后再次NO_CLAIM再领取t2。r0完成t1后也先NO_CLAIM再领取t0。没有强制领取、重采样挑选或nearest覆盖；本次native没有共享任务冲突，冲突仅由A的CPU分支验证。

### 5.2 Claim、真实执行和完成

4个Claim batches、4个不同binding/request/capture身份，两个机器人各执行两项任务。首次及后续route的实际目标提交数为：r0/t1=1888、r1/t3=1754、r1/t2=946、r0/t0=3412；原source/native/plan/contact/geometry与Controller保护保留。

| 完成次序 | task / owner | 完成step | Collector槽 | 本槽奖励 |
|---:|---|---:|---:|---:|
| 1 | t3 / r1 | 4442 | 369 | 0.9996 |
| 2 | t1 / r0 | 4562 | 379 | 0.9996 |
| 3 | t2 / r1 | 7958 | 662 | 0.9996 |
| 4 | t0 / r0 | 10538 | 877 | 0.9996 |

4份实际RGBA artifact均有原receipt及verified记录，独立capture身份；Camera/Adapter retire各4次，terminal ACK=1。最后r0为REQUEST_COMPLETE、r1为IDLE_MAINTENANCE。旧session经原transport hold/retarget路径完成下一任务，没有建立另一执行状态机；request身份与完成序列见`probe_result.json`及`repro/native_evidence_summary.json`。

### 5.3 D12、reward与collector对账

| 事实 | 实际数量 |
|---|---:|
| 全部physics completed / pending | 10538 / 0 |
| setup / business / drain intervals | 2 / 10536 / 0 |
| 完整D12 / Authority finalize | 878 / 878 |
| 已提交collector / storage imports | 878 / 878 |
| pending collector槽 / partial D12 | 0 / 0 |
| 含真实DVM的D12 / 全forced K=0 D12 | 6 / 872 |
| Authority Complete / Camera receipts | 4 / 4 |
| terminal槽 / terminal ACK / logical rebuild | 1 / 1 / 1 |
| 真实reviewed update | 1 |

只读对账脚本`G/repro/summarize_native.py`将每个原business block与committed slot、decision和reward逐项对应：连续slot/key、start/end step、12个interval、raw/effective、原logprob、Complete(task,owner)、terminal均一致。Bridge的`block.complete`记录robot ID，ledger的`completions`记录(task,owner)，脚本分别核对owner及Authority completed_tasks，未混同字段。

全部878槽采用名义Δτ=.1秒，业务reward时间87.8秒；总奖励`4 - .004*87.8 = 3.6488`（浮点累计3.6488000000000222）。setup和更新时间不计奖。浮点physics末端为87.81667124666274秒，含setup，不能直接当reward的Δτ。完成奖励各一次，无partial补样、无padding。

872个全forced槽都保留K=0 resolution：requested_task_by_robot为空、winner_mask全false；原raw/forced action和logprob=0保存，Critic/Reward/Collector仍各推进一次。收集期guard记录Actor forward `[6,8]`，包含每条实际DVM对应的stochastic调用及snapshot deterministic probe，不能误报14次stochastic决策。Critic collection forward=878；收集期间backward、optimizer、ValueNorm、returns、permit、checkpoint禁用操作计数全部0。

## 6. Exact-prefix与真实reviewed HAPPO事务

最后槽877为terminal=true，owner-qualified Complete在reset前消费。原journal以实际**T_eff=878**封存，source=`SEALED_TRANSFERRED`、target=`UPDATE_CONSUMED`，无padding。原boundary验证retire/ACK、无live binding/pending receipt和Camera关闭条件；入口走`execute_real_isaac_single_transaction_v1 → execute_full_learner_transaction_v1`，未调用generic runner.train。

binding=COMPLETE；真实permit acquire/return、reviewed transaction call/return、progression record/return、guard mark complete/return均各1。S10 entries=1、successful full learner transactions=1；progression completed_update_index 0→1。更新前后boundary字典完全一致：physics pre/post=10538、pending=0、phase=OUTSIDE_STEP、event_sequence=21076，未插入额外physics。

| 模块 | 有效DVM | backward / optimizer step | loss | gradient norm | 参数ΔL2 |
|---|---:|---:|---:|---:|---:|
| Actor0 | 3 | 1 / 1 | -0.00828304235 | 5.02786943850 | 0.09902244061 |
| Actor1 | 4 | 1 / 1 | 0.00981507450 | 4.33391373503 | 0.11439281702 |
| Critic | 全878槽 | 1 / 1 | 1.14526081085 | 19.72404184001 | 0.14160871506 |

Actor顺序0→1；HAPPO factor shape[878,1,1]，scatter r0=[0,380,381]、r1=[0,1,370,371]。两段finite/strictly_positive/off_dvm_exact_one/recurrence_exact/prior_factor_preserved均true。未加入最低DVM或非零参数变化门。

Returns/GAE compute=1；878个returns均finite，范围[0.7298455238,3.1778862476]。两Actor advantage分别按3/4条有效行用原`stock_unbiased_std_plus_1e-5`归一化。ValueNorm真实update=1、覆盖878个canonical targets，state_mutated/finite=true；running_mean=1.7966953237191774e-5、running_mean_sq=3.800756167038344e-5、debiasing_term=9.999999747378752e-6。

critic rollover=1、actor storage rollovers=2、terminal ledger reset=1、rollout mode restore=1。quiescence记录gradients_clean=true、所有pending permit和未消费terminal为0、actor/critic cursor reset、next guards建立。详细receipt与digest在原`shared_learning/learning_result.json`及派生`repro/native_evidence_summary.json`。

## 7. W0/W1与独立加载

W0首次采样前保存；W1仅在原reviewed事务、S10和progression成功后保存。文件为`W0_actors.pt / W0_manifest.json`与`W1_actors.pt / W1_manifest.json`，均在`G/attempt_01/shared_learning/`，属于actor-only snapshot，不是完整optimizer训练checkpoint。

App进程退出后，新CPU PID **39192**执行原standalone loader，结果`PASS`，耗时约3.28秒；证据`independent_cpu_reload_result.json`及`repro/processes_before_snapshot_reload.json`。strict keys/shape/dtype/finite、模型身份、完整state digest、LayerNorm与eval mode均通过。7条实际DVM观测在各自W0/W1重载前后的最大概率误差均0，deterministic action全部相同，W0历史behavior logprob概率一致。

W0→W1相同实际观测的最大概率变化0.04655510187149048，deterministic action变化2条。这是行为输出变化记录，不是奖励提升或策略优势结论。

| Actor | W0 state SHA256 | W1 state SHA256 |
|---|---|---|
| r0 | `a6f9da34fcc76adf8144cab7a3a304facca40176d727a976c8f182e0b7c16f72` | `ef5f93b15ccebbd9e0e737838c4acf10fea5c6c040a247d308231452995453f8` |
| r1 | `7b47f17b1bd1e1ad5ae240d72eff4be92b32fcb42c274adebdbf564ef2376d57` | `1e1d51a8c73bed7ac678fe1d58ba889a5043189052243eb843a9d26d77c66848` |

采样前RNG SHA256=`b89f90e0d495d57a92bde7c9d5e5aeacdfa75184edbfd37352fc49d8a8e8ae26`，完整state bytes与上一轮一致。

## 8. 独立复核、关闭和证据边界

原监督器独立raw复核完成：`verified=true / complete=true / errors=[]`，native+numeric、business+Camera、physics owner、handoff、evaluation均通过，scene_verified/zero_forbidden_writes/compact_seal_verified均true。共解码**1,623,468行、6,710,166,798字节，只做1次完整遍历**；raw SHA256=`667d3f367124ed44787f6d9458a3e9361eba6f827a85d8e72fc8115bbff0eb3f`。原生退出后postprocess为995.64秒，不计入physics/reward/owned runtime，也没有native操作。

原probe.status与supervisor.classification均为`LIMITED_M2N4_INTEGRATED_DEMO_SAME_EPISODE_COMPLETE`，first_failure=null；supervisor passed=true、exit_code=0，errors/supervisor_errors为空。完整原始review保持在运行组，没有修改后重放raw复核。

App的held-identity退出记录：PID34728、上述creation FILETIME、actual_exit_code=0，监督器elapsed=6381.672秒。入口结果记录simulation_stop_requested/returned/stopped_event_observed均true；App.close返回NOT_OBSERVED、post-close clock UNKNOWN、physical_stop STOP_UNCONFIRMED。业务和学习完成不替代这些关闭层面的证据。

| 分层事实 | 最终结果 |
|---|---|
| experiment evidence / shared evaluation | PASS / PASS |
| simulation stop | PASS |
| core / auxiliary | CORE_NATURAL_EXIT_PASS / AUXILIARY_NATURAL_EXIT |
| resource closeout / owned remainder | PASS / OWNED_REMAINDER_ZERO |
| force requested / forced termination / timed out | false / false / false |
| App / conda exit code | 0 / 0 |
| physical stop | STOP_UNCONFIRMED |
| App.close returned / post-close clock | NOT_OBSERVED / UNKNOWN |
| attempts consumed / remaining App slots | 1 / 0 |

owned运行耗时6383.172秒，所有owned process自然退出，remaining_owned_pids=[]；source_config_unchanged/frozen_inputs_unchanged均true。独立physics reviewer的`stopped=true`与simulation stop PASS不扩张成PHYSICAL_STOP确认。

**兼容摘要字段差异必须保留：** 原supervisor JSON仍含`learning="NOT_RUN"`，来自`S/_cr12_multi_robot_supervision.py`的既有baseline汇总常量，未读取shared learner事务状态。本轮不回写这个原始文件。实际学习结论以`shared_learning/learning_result.json`中的真实permit/transaction/S10/progression receipt、W1 manifest及独立CPU加载为依据；该旧汇总字段不是“本次优化未发生”的证据。原`qualified_case=false`、R1/D1/mounted motion等旧资格字段也未改成PASS，本任务只声明已批准的shared CR12范围。

CPU synthetic覆盖、当前native执行、历史失败与当前学习事务是不同证据来源。上一轮step38失败记录未回写；本轮原生后没有生产源码修复、没有第二App、没有额外episode/update。未验证多seed/多episode、策略性能、TIME_LIMIT训练支持、C冻结部署或physical robot integration。配置中的Camera校准与投影说明保留原scope，不能从RGBA存在推导制造商标定或精确曝光姿态。

## 9. 复现入口、交付与停止

准备仅运行shared lifecycle六项测试：`S/prepare_cr12_shared_learning.py G --lifecycle`。本轮因测试观测代码修正，在同一尚未启动App的G中保留两次失败记录后调用`prepare(G,lifecycle=True)`；最终PASS再以原监督器`--prepare`生成输入，process_created=false。完整原生argv见`G/attempt_01/command.json`，实际监督器入口为：

```powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -u -B -X utf8 scripts/environments/supervise_cr12_shared_speed_margin.py --shared-learning --scenario staggered-multidirection-demo --run-group 'E:/Project/IsaacLab_HARL/logs/scan_assignment/20261115_cr12_fixed5s_handoff_forced_continue_happo_01' --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5.0 --attempt 1
```

App退出后仅做原snapshot加载与只读证据核对：

```powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 scripts/environments/_cr12_shared_actor_snapshot.py logs/scan_assignment/20261115_cr12_fixed5s_handoff_forced_continue_happo_01/attempt_01/shared_learning
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 logs/scan_assignment/20261115_cr12_fixed5s_handoff_forced_continue_happo_01/repro/summarize_native.py
```

核心证据定位：

- `G/repro/starting_state.json`：起点工作树、旧报告与nav hash、上一轮10个修复源码比对。
- `G/repro/cpu_observation.json/.txt`：6项CPU结果及源码版本；两次失败另存，没有覆盖历史。
- `G/attempt_01/preflight.json`、`command.json`：实际运行输入、代码绑定、scene/seed和进程命令。
- `G/attempt_01/probe_trace.jsonl`、`probe_result.json`、4份capture artifact：原生physics、任务及Camera证据。
- `G/attempt_01/shared_learning/committed_slots.jsonl`、`learning_result.json`、W0/W1及reload结果：878槽、更新事务和加载。
- `G/repro/native_evidence_summary.json`：逐D12只读对账及精简更新数据；不能替代原始raw。
- 原`m2_independent_review.json`与`supervisor_result.json`：独立复核和关闭结论。

交付检查`G/repro/final_checks.json`：3个本轮改动Python文件AST解析通过；本次preflight已绑定的229个仓库Python文件hash仍一致，原生后没有改源码；三个历史报告、AGENTS、`.gitignore`原字节及两份nav历史后缀hash全部一致。HEAD仍为起点，index为空，`git diff --check`通过（仅Git的LF/CRLF规范化提示）；报告相对链接均可解析。检查复用本次既有绑定，不新建全仓资格门。

大型raw、模型、capture只留新运行组；AgentRead仅本报告及nav最小前置更新。本轮达到授权的A+B工程闭环后停止，**不进入C**。从本轮受测的学习与执行接口看，已没有已知直接阻断，可以将C列为下一阶段候选；建议GPT独立审查本报告、原reviewer、学习事务receipt及上述证据边界后，再明确是否授权C。一次更新不构成策略效果或部署能力验证。
