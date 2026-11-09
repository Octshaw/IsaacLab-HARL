# 原事件策略、评估、学习链与 CR12 执行后端：当前源码接入分析及最小实施方案

日期：2026-10-09（Asia/Shanghai）。状态：**SOURCE AUDIT / DESIGN ONLY / 待 GPT 与用户审阅**。

本轮只读确认 `main / b8c04d87db4eb720e845b4ebe794761f44d59ea5`。下文源码定位对应该 HEAD 加当前工作区；行号是本轮读取的定位，不是旧报告行号。`T` 指 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`E` 指 `scripts/environments/`，`Q` 指 `source/isaaclab_tasks/test/`，其余路径以仓库根为基准。

**推荐：保留 CR12 Host 为唯一物理执行宿主，在已有 domain/facade 外增加窄策略组合层；先做固定 E1/M2/N4 的单 episode 策略驱动评估闭环，再补连续采样及一次 reviewed learner transaction。** 首轮采用新初始化、固定尺寸网络，复用 I1 evidence、I2 mask/DVM、I3 proposal/logprob 与既有 resolver/claim，不走普通 HARL runner，也不把 CR12 搬进旧 proxy 环境。共享 M2/N1 暂保留为已接受的确定性转交证据，不能直接充当自由策略场景。

本轮 **App 0；没有策略实例化、forward、checkpoint 张量读取、训练、Kit/CUDA context、仿真、渲染或行为测试**。实际工作仅定向阅读、19 份 Python AST 语法解析、标准库尺寸计算及本文/当前交接/索引更新。以下新 profile、接口、文件和预算全部是建议，尚未实现或授权运行。

## 1. 当前基线、证据性质与任务边界

- Phase B 保持 **COMPLETE / GPT REVIEW PASS / CLOSED**，其 reviewed callable 及历史接受范围保持；不据此宣布 CR12 学习接入、公共 event 入口或策略收敛完成。
- CR12 固定分区 E1/M2/N4 并行执行，以及固定 shared_m2n1 的 A 无数据取消/OFF → 保留 claim 退出 → clear-R/receipt → B 新 claim 同 task/pose → 真实采集/OFF/C → terminal/rebuild/ACK，已获接受。本轮不重跑或重新评审这两项。
- **最新用户决定：录像和图像已看，未发现明显问题，人工观察收口。** 固定全景仍不满足，作为辅助录像限制后置；不诊断、不重录。录像主报告的历史 PENDING/构图失败仍保留原文。
- 工作区已有修改：`E/_cr12_lifecycle_host.py`、`E/run_cr12_shared_task_handover.py`、`E/run_cr12_single_view_capture.py`、TASK_PROGRESS、REPORT_INDEX；已有 untracked 为录像 helper、录像报告及五份录像测试。本轮不恢复、不提交、不将其作为阻断。当前分析采用这些实际文件，不能说只读了 HEAD 版本。
- 报告区分：**源码确认**是当前可定位的结构/条件；**历史实测**是既有报告接受的 case；**建议**没有实施；**未验证**不能由相同 shape、静态可行 pair 或旧 case 推导为通过。

本轮只局部更新交接，不大幅重写 TASK_PROGRESS，因而不生成全量归档；不改历史 FAIL、待审标签、旧 HEAD、原报告或已授权删除的权重/数据。

## 2. 两条实际调用链与状态所有者

### 2.1 原事件策略与学习链

```mermaid
flowchart TD
  A[原 ScanMobileManipulatorEnv + retained domain] --> B[合法 OPEN 窗口: actual problem + P2]
  B --> C[I1 physical evidence / current snapshot]
  C --> D[I2 decision bundle: obs / mask / DVM]
  D --> F[I3 actor proposal + behavior logprob; critic value]
  F --> G[I4-2 proposal adapter / resolver]
  G --> H[B1 claim commit / Store / P2 / Ak]
  H --> I[旧 proxy 9D execution]
  I --> J[pre-reset facts / authority finalization / terminal sidecar]
  J --> K[facade history copy + atomic ACK]
  K --> L[I5 collector / actor slots / critic buffer]
  L --> M[event returns / frozen update inputs]
  M --> N[reviewed full learner transaction]
  N --> O[rollover / quiescence / progression / optimization checkpoint]
  K --> B
```

图中的旧 proxy 仅说明原链当前执行来源；推荐的 CR12 链替换这一执行来源，绝不同时运行两种状态推进/完成判据。

| 节点 | 当前文件、符号与定位 | 输入 → 输出；状态所有者 |
|---|---|---|
| 环境和公共构造 | `T/assignment_harl_training.py:318–353` `AssignmentIsaacLabEnv`；`T/assignment_harl_wrapper.py:3077` `make_assignment_harl_env` | 普通配置 → gym 环境/wrapper；构造有 runtime/training gate，不能直接作为已开放 event 入口 |
| 原物理与 terminal | `T/scan_mobile_manipulator_env.py` `_pre_physics_step`、`_get_rewards`、event finalize/reset 路径；`source/isaaclab/isaaclab/envs/direct_marl_env.py` `step` | 9D controller action → proxy state；环境在 reset 前交事实，domain 拥有 lifecycle；step 返回后的新状态不是旧 terminal |
| I1 physical | `T/assignment_event_policy_evidence.py:357` `capture_event_policy_physical_problem_evidence_v2` | `assignment_problem` Mapping、episode steps、scale → detached physical evidence；支持显式 `physical_problem_source`，不要求 ScanEnv 类型 |
| I1 current | 同文件 `:824` `capture_current_event_policy_evidence_snapshot_v2` | physical evidence + canonical current P2 + OPEN fence → 固定 schema actor/critic projection 和同源身份 |
| I2 | `T/assignment_event_policy_decision.py:489` `seal_current_event_policy_decision_bundle_v2` | I1 → available actions、policy/forced rows、DVM、proposal source binding；此处不能混用下一窗口状态 |
| actor/critic 与 rollout | `T/assignment_event_learned_route.py:399,457` `EventDormantLearnedPolicyRouteV2.reset/collect_step`；`T/assignment_event_actor_collection.py:527` `collect_event_policy_proposals_v2` | `critic.get_values` + actor 原采样 → envelope(raw/logprob/DVM/RNN)；decoded由bridge/I4-2解码并进入resolution；route拥有slot连续性 |
| proposal/claim | `T/assignment_harl_wrapper.py:758,776` 私有 capture/step；`T/assignment_event_runtime_facade.py:557,609,719` | 同一 I1/I2 来源 → resolver proposal resolution → B1 claim → final Ak effective assignment；authority 决定占有，actor不决定 |
| terminal transport | facade `:201–287`；`T/assignment_event_terminal_learner_transport.py` | Wnext 打开后复制旧 terminal history，校验完成才 atomic ACK；历史成果在复制件中存活 |
| collection/returns | `T/assignment_event_critic_buffer.py` `EventTerminalLearnerCollectorV2` / `EventOnPolicyCriticBufferEPV2`；`T/assignment_event_gae_returns.py:397–418` | 每个物理 transition 的 reward/value/done/history → critic slots/GAE；actor storage保留原动作及行为概率 |
| reviewed update | `T/assignment_event_training_real_isaac_adapter.py:1001` `execute_real_isaac_single_transaction_v1` → `T/assignment_event_training_full_transaction.py:996` `execute_full_learner_transaction_v1` | 完整真实 rollout、terminal关联、actor/DVM证据、resolved plan → actor顺序更新/factor、critic/ValueNorm、audit/rollover/quiescence |
| progression/checkpoint | `T/assignment_optimization_checkpoint.py:170,226,512,652,805` | `OptimizationProgressionState/Tracker`、完整优化状态与语义配置 → 保存/校验/恢复；仅在干净更新边界推进，不是每收到 C 就存模型 |

**现有 wrapper 不是即插即用的 CR12 训练包装器。** event 普通 `reset()` 在 `assignment_harl_wrapper.py:602–620` 仍返回 raw obs/shared 与 `None` mask；普通 `step()` 在 `:641–645` 拒绝。已接受学习路径通过私有组合、I1/I2 和 learned route 回调建立；普通 API 的拒绝与 reviewed callable 的存在并不矛盾。

`_compose_dormant_event_learned_policy_route_v2`（learned_route `:659`）已有窄回调边界：admitted reset、current decision supplier/validator、capture I4-2、step proposals、action builder。`collect_step()` 把这些结果接入原 collector。它是第二阶段优先复用点；首轮评估直接复用其底层 canonical 构件，不构造假 trainer，也不调用 `finish_rollout()`——该方法 `:594–622` 会计算 returns 并实际调用训练回调。

### 2.2 当前 CR12 链

```mermaid
flowchart TD
  A[run_cr12_* entry / shared scene init] --> B[CR12IntegrationHost: one sim + one domain]
  B --> C[next_proposals: deterministic case]
  C --> D[facade + resolver + claim / Store / P2 / Ak]
  D --> E[bind_effective_assignment / Cr12ExecutionAdapter]
  E --> F[pose session + CaptureRequestRunner + dedicated Camera]
  F --> G[Host: D=12 guarded physics/render + latest block boundary]
  G --> H[typed report / producer facts / authority finalization]
  H --> I[receipt-backed delivery and retirement]
  I --> J[pre-reset history / logical rebuild / facade ACK]
  J --> K[current case stops: finished=True]
  I --> C
```

| 节点 | 当前文件/符号 | 输入 → 输出；状态所有者 |
|---|---|---|
| 场景/资源 | `E/run_cr12_single_view_capture.py` `initialize_capture_run/initialize_dual_capture_runs` | root/spec/Camera配置 → 同一个 SimulationContext、实际 Articulation、独立 Camera/product；setup负责初态，不能再由 wrapper 建第二 sim |
| Host/domain | `E/_cr12_lifecycle_host.py:65–99,155` `CR12IntegrationHost` | profile/spec → 唯一 `_EventProfileLifecycleRuntimeDomain`、adapter、scale；`reset()`只允许一次 standalone初始化 |
| 原 case proposal | `E/run_cr12_lifecycle_integration.py`；`run_cr12_dual_lifecycle_integration.py:31`、`run_cr12_shared_task_handover.py:45` `next_proposals` | P2+case阶段 → 确定性 raw/decoded proposal；双机有72tick错峰/固定顺序，共享有强制角色顺序 |
| 共用合法窗口 | 双机 `run_dual:65–111`、共享 `run_shared:148–200` | 同Host/domain构造 synchronous coordinator/facade；OPEN读状态，capture后resolve；无新claim也经admitted step |
| 长请求绑定 | Host `:260` `bind_effective_assignment`；`T/assignment_cr12_execution_adapter.py` `Cr12ExecutionAdapter` | final Ak effective assignment、claim birth/commit身份 → request binding；已有binding继续，只有真正新claim才能begin |
| 执行 | `E/_cr12_scan_executor.py` `Cr12PoseControlSession`；`E/_cr12_capture_runner.py` `CaptureRequestRunner` | 当前actual/q_cmd、冻结target → 非阻塞运动、稳定到位、ON/fresh/OFF；executor不拥有physics/render时钟 |
| 推进 | Host `:583` `_advance_physics`、`:732` `step` | 每块12个prepare/write/readback/physics/guard/偶数tick render/poll → 最新块末boundary；唯一Host推进 |
| 事实与authority | Host `:753–765`；adapter `build_report`；domain `finalize_execution_transition` | pre-reset physical snapshot + pair归属 C/R/U 等typed事实 → producer consume-once facts →唯一authority结果/receipt；采到数据不由wrapper写COMPLETED |
| 退役/terminal | Host `_deliver:306`、`_logical_rebuild:481`；facade `:201` | raw custody保留、OFF/hold/health复核、receipt后退役 →旧terminal/sidecar→逻辑rebuild→历史copy/ACK；case随后finished |

两链共同复用的是 resolver、claim事务、Store/P2、OPEN/STEP_IN_FLIGHT、producer/authority、terminal sidecar/历史 ACK。尚未相接的是 CR12 → I1/I2 → actor/logprob/value、真实 reward → learner、连续 episode 与优化状态。Host `observation():237` 的 scanner 7D 不是 I1 actor 的145D，也不是143D critic；不能仅把7D塞进旧wrapper就声称完成契约。

当前CR12 adapter提交C/R/U，不把runner phase写成P2的NAVIGATING/ALIGNING；这些枚举存在不代表实际运动阶段已发布。domain当前CR12事实的terminal-pair-failure矩阵保持false，普通取消/R不能推导永久failed-pair。

## 3. 推荐架构与明确代码落点（全部为建议）

新增 `E/_cr12_event_policy_bridge.py`，提供 `Cr12EventPolicyBridgeV1`，以现有 Host、retained domain/facade 和固定 policy profile 为参数；它不构造 sim、不执行 physics、不修改owner/status、不拥有第二份任务真相。新增 `E/run_cr12_policy_evaluation.py` 作为单独私有组合入口，显式选择 `cr12_partitioned_m2n4_policy_eval_v1`；名称是建议，不是已存在 registry 条目。

入口沿已接受初始化构造一次 App、一次Host/domain及同scene双实例，再由已有 coordinator/facade 驱动合法reset。新执行 profile 与原 `event_gated_local_mrta` resolved authority身份分层：前者限定物理fixture/模型/时钟，后者仍是原真实authority。不能把新profile伪装成legacy ready，也不通过monkeypatch改runtime gate。

建议 bridge 方法及顺序：

1. `capture_current_decision()`：在同一OPEN窗口读取 guarded `Host.assignment_problem()`、`episode_steps`、`host.scale`、current P2/fence；调用现有 physical/current I1 builder和I2 seal。记录来源为 CR12 actual state。不得跨physics步缓存后重新标成当前。
2. `validate_current_decision(bundle)`：复用当前identity校验，要求domain/P2 publication/window/episode/transition全部一致；不是只比较tensor shape。
3. `step_policy_proposals(envelope, bundle)`：I4-2 capture使用与I1完全相同的feasible/cost以及I2 task mask×policy row；严格解码raw action，再把proposal交facade。`action_builder=host.bind_effective_assignment`只绑定admitted effective assignment，不反馈替换原policy动作。
4. `collect_evaluation_transition()`：读当前value、采样actor envelope，推进一个Host transition；收集原proposal/logprob/DVM/active、resolution、claim/receipt、真实时间和metrics；复制旧terminal历史。评价仅记录value接口数值，不把新初始化critic预测当有效价值估计。terminal后结束首轮case，不继续假装可执行新episode。
5. 第二阶段另加 `compose_cr12_learned_route_v1()` 回调绑定原 `_compose_dormant_event_learned_policy_route_v2` 和collector。先满足第8节，不能用一个完整runner构造掩盖缺项。

为何不优先直接套wrapper：其构造依赖 `unwrapped`、cfg/agents/spaces等环境约定，普通event API还拒绝，而CR12已有合法facade；增加一个只做canonical evidence/action/feedback组合的bridge更小。为何不搬入ScanEnv：后者的9D状态推进、几何驻留完成、reward/reset全有proxy假设；迁移会触发远超首轮范围的执行所有权重构。

**唯一执行源：选CR12 profile后绝不调用旧9D控制器或旧几何驻留completion。** P2有效assignment仅控制CR12 session/request；完成必须来自本次真实fresh数据custody、OFF、保持及receipt链，不能把CR12显示覆盖在proxy结果上。

## 4. 数据契约映射

| 项目 | 原学习侧要求 | CR12当前来源 | 缺口 | 推荐处理 |
|---|---|---|---|---|
| actual base/scanner/task pose | I1严格E/M/N、float32/device、WXYZ、agent/task顺序 | Host `assignment_problem:241–258`：actual agv transform、actual scanner、初始化冻结target | 只有raw 7D observation，无完整I1当前bundle | 从problem走现有I1；world/E1不重复加origin；用真实固定root，不能补旧proxy位置 |
| owner/status/failed-pair | 唯一P2 lifecycle/ownership/completion_count | `domain.current_read_port` | runner诊断不是任务真相 | 全部读P2；普通取消不写永久failed-pair，不把诊断status冒充authority |
| MOVING/等待采集/CLOSING | policy/critic需要区分对后续时间有影响的状态；I2主要按P2分类 | session、runner、request FSM、`shared_handover`诊断 | v2通常都表现为EXECUTING，scanner相同仍可能处于不同phase | 首轮保留v2并披露部分可观测性；busy DVM=0足以禁止新claim，不足以表示进展/剩余时长；学习前审阅最小schema扩展 |
| 保留claim退出/physical clear | 退出前不能释放，clear后才能跨机接续 | shared runner/session + Host successor readiness + adapter receipt | v2无retreat/clear显式字段；static pair不能表达动态路径前提 | 首轮不用shared；后续新增phase/clear证据及admission契约，不删clear gate |
| pair feasibility | I1显式physical feasible，I2与I4-2严格同源 | 分区矩阵`r==task//2`；shared两robot均true | 这是固定pair范围，不是任意当前构型路径证明 | 首轮冻结M2/N4范围，补第6节路径资格；不在采样后丢弃动作或秘密加mask |
| cost/workload | Euclidean ranking/N归一化完成数 | scanner→target欧氏距离；P2 completion_count | 非规划时长/能耗；近距离可能需长退出 | 原值可作为明确近似保留；真实耗时另计，workload命名解释为已完成份额 |
| raw/decoded action | Discrete(N+1)，raw N=NO_CLAIM，decoded=-1；原动作可追溯 | 当前script自己产raw/decoded | 没有actor输出/行为概率 | 新bridge保留envelope；M2/N4 raw4/decoded−1，M2/N1 raw1/decoded−1 |
| forced continuation | executing row沿原owned task；DVM=0，不产生新actor proposal | adapter已有binding，P2 continuation artifact可为None | 不能每0.1秒重新begin请求 | 按I2 forced row继续原claim/session；forced数值不是一次新采样 |
| DVM/active | actor loss有效行=active AND DVM；active不等于是否busy | v2I2可据P2生成；Host没有learner masks | 缺actor storage绑定 | busy仅DVM=0，保留critic/reward时间；当前route next active为1，done负责RNN/mask断开 |
| logprob/仲裁未获任务 | action及behavior logprob必须来自同次采样/当时mask | 当前无policy logprob | effective assignment与proposal可不同 | loser仍保存原task proposal/logprob和DVM=1；不以未获任务改成NO_CLAIM、删行或改概率；另记录resolution结果 |
| 时间 | 原event每个physical transition一slot | dt1/120、D12、0.1s/Host step；相机/render另时域 | 长request和setup/cleanup不是决策次数 | 12子步仍一transition，非决策区间保留；setup另计，业务关闭/退出进入连续step |
| reward | 原event读environment reward map；EP collector取第0 agent | Host `:786–788` 明确零占位 | 无训练目标接线，不能宣称可训练 | 首轮只评真实metrics；学习前显式team reward与旧权重处理，见第7节 |
| terminal | pre-reset成果/sidecar，旧episode key只消费一次 | Host snapshot→authority→logical rebuild；facade copy/ACK | done后finished，不能接着采样 | 首轮正确封存后停止；第二阶段补连续性，不能用新episode coverage=0重建旧成果 |
| timeout/bootstrap | true terminal零bootstrap；TIME_LIMIT历史pre-reset critic；rollout cut下一current值 | Host有deadline路径及pre-reset snapshot | 任意预算拒绝/unsafe close不是合法TIME_LIMIT | 保留分类；不把异常abort写done凑完整buffer；连续采样前补安全timeout条件 |

### 4.1 v2字段、尺寸和兼容影响

`assignment_event_profile_schema_contract_v2.py:491–575` 的顺序必须保持：actor robot one-hot；全体robot物理16列；robot lifecycle5列；task pose7列；task lifecycle6列；task owner(M+1)；robot owned-task(N+1)；failed-pair；physical feasibility；geometric cost；completion workload；episode progress。critic去掉actor identity，其余为统一中央语义状态，不能改成actor拼接。

物理16列为 base xyz、yaw sin/cos、scanner xyz/WXYZ、arm reach、min/max range、FOV cos。位置/长度/cost除scene spacing；quaternion单位化并固定leading sign；FOV存半角cos；workload为completion_count/N；progress为episode_steps/horizon并clamp。Host scale当前spacing=1m、D12/dt1/120；它与旧多环境间距和任务采样分布不是相同输入语义。

| M/N | actor `5MN+24M+14N+1` | critic `5MN+23M+14N+1` | action | 用途 |
|---|---:|---:|---:|---|
| 3/12 | 421 | 418 | 13 | 原Phase B v2 |
| 2/4 | 145 | 143 | 5 | 推荐首轮新profile |
| 2/1 | 73 | 71 | 2 | 当前shared规模，仅尺寸参考 |
| 1/2 | 63 | 62 | 3 | 当前单机规模，62维terminal sidecar历史对应 |

descriptor里的476/497是历史schema参考，不是当前v2。表中数值用标准库算术核对，未构造tensor或网络。

**隐藏状态判断：** 当前mask能表达“继续占有/此时不允许新分配”，不能表达“正在接近、等帧、关闭、退出”之间的时间语义。对首轮仅证明接口与执行闭环，可以保持v2；不能据此宣称feed-forward状态已满足学习的Markov假设。

学习前优先审阅的最小候选是每robot `execution_phase_one_hot[5]`（IDLE、MOVING、WAITING_DATA、CLOSING、RETREAT，完成待receipt归closing尾部且保留诊断）及 `binding_elapsed_fraction[1]`，共`6M`维。elapsed从真实claim计至receipt，按profile冻结的完整绑定预算（含块尾余量）归一化；Camera request、运动segment、整个binding是不同计时。shared A在Camera终态后仍保留claim退出，不能以Camera request结束时间代表完整清退耗时。若采用，M2/N4变157/155，M2/N1变85/83；shared若还需独立`physical_clear[1]/robot`再增加2维成为87/85。**这是候选增量，不是已定schema或已实现状态枚举。** 有pending-data/close细分必要时另列依据，不直接塞入全部诊断。新schema必须同步current projector、terminal sidecar、I2 identity、spaces、buffer/checkpoint语义，不能在145/143末尾静默拼字段。

### 4.2 mask不能暗中承担未定义的执行契约

I2 `assignment_event_policy_decision.py:571–577` 的new target条件来自NEEDS_ASSIGNMENT、AVAILABLE/unowned、非failed以及physical feasibility；无目标时forced NO_CLAIM。executing forced继续原task。learned_route `:142–155`要求I4-2 feasible/cost等于I1，available等于I2 task部分乘policy row。

schema v2 `:769–788` 当前明确省略validated-path/local-candidate/retry等seam，I2 active seam会拒绝。故“额外取执行mask与旧mask交集”并不是已经合法的最小接法。推荐首轮使用**明确冻结、逐候选路径审核的固定pair范围**，运行时守卫保留为fail-stop；后续真正动态admission需要版本化证据/seam并同步I1/I2/I4-2，不能通过给静态feasible换含义或类型伪装绕过。

## 5. 当前入口、网络与checkpoint来源

`scenario_config.py:353,385` 的event prelaunch gate被 `scripts/reinforcement_learning/harl/train.py:102`、`play_assignment.py:179`、`E/evaluate_assignment_rl_playback_diagnostics.py:118`、`E/evaluate_assignment_methods.py:287` 使用；`assignment_profile_contract.py:1222–1249`是后置runtime barrier。`evaluate_assignment_methods._evaluate_assignment_rl:5783`还直接raise。generic `play.py:51–59`拒绝scan assignment。`E/evaluate_scan_assignment.py:304–350`的gym+random/nearest/greedy→旧9D controller是solver评估，不是reviewed event policy链。

`AssignmentOnPolicyHARunner.train():778–793`包装普通`super().train()`，不调用`execute_full_learner_transaction_v1`；`AssignmentIsaacLabEnv`还会gym.make并检查training_allowed。因此新增私有CR12入口保留全部公共gate，不能调用普通runner就宣布复用Phase B更新。

当前YAML `T/agents/harl_happo_cfg.yaml`：HAPPO/EP、share_param=false、actor [256,256]、critic意图[512,256]、ReLU、feature normalization/orthogonal、gain=.01，feed-forward（两个recurrent flags false、recurrent_n=1），gamma=.99、lambda=.95、actor/critic LR=5e-4、epoch各5/minibatch各2、ValueNorm开启。默认20 rollout threads、T1000、10M steps、eval enabled，不适合直接作为CR12首轮配置。

**实际accepted构造与YAML意图不同：** 已保留 `phase_b_final_closure_artifacts/effective_config.json` 中actor为421→256→256→13，critic为418→256→256→1；输入LayerNorm、隐藏Linear/ReLU/LayerNorm。`E/test_assignment_phase_b_final_closure.py:281–285`给HAPPO和VCritic同一个args；installed VNet只读`hidden_sizes`。普通runner在`assignment_harl_training.py:670`才换成`hidden_sizes_critic`。因此不能仅按名字宣称Phase B实际critic为512/256。

推荐首轮显式actor_args/critic_args都用[256,256]，两份独立actor为145→256→256→5，central critic为143→256→256→1；seed和实际构造配置落记录，禁止从YAML隐式继承长训练/额外eval环境。现有HAPPO/VCritic构造会创建Adam对象，首轮不得执行更新。feed-forward仍保留API要求的RNN占位（R=1/H=256）和mask；input LayerNorm与价值ValueNorm是不同概念。

只读已知的effective config及同目录`checkpoint/generation_00000000/semantic_config.json`后，**没有可声明兼容CR12 M2/N4或M2/N1的已训练模型来源**；这不是全权重库存检索结论。本轮未搜索全checkpoint目录或加载tensor。原smoke tensor已获准删除，元数据保留不意味着模型仍可load。

M3→M2的actor数量、N12→N4/N1的head、LayerNorm/首层尺寸已经不同；即便尺寸恰好相等，机器人/任务顺序、scale、可行域、执行时长、reward和schema语义仍不同。`assignment_optimization_checkpoint.py:748–757`要求exact semantic config与actor order，`:385–403`校验keys/shape/dtype。首轮fresh initialization只验证接线，不称trained checkpoint或性能baseline，不保存伪训练模型；不增加Transformer/GNN/可变规模参数共享。

## 6. 首个固定profile与真实可执行范围

选择**分区E1/M2/N4**，不选shared_m2n1。每robot的两任务保持现有冻结定义：`2r=delta(home)`，`2r+1=home`；只允许自身分区，位置/root/Camera/物理配置不变。raw action space仍全局N+1，由明确pair范围mask掉跨区任务；本区尚未完成时可选两个task及NO_CLAIM，后续只可选剩余task及NO_CLAIM。

首轮去掉确定性`next_proposals`和72tick错峰覆盖，让原actor确实选择task/NO_CLAIM；busy时按I2续执行。不引入取消动作——现有离散动作根本没有“cancel”类别，NO_CLAIM也不是取消。此fixture有局部目标顺序/启动时间选择，**没有跨机器人竞争，也没有自主转交**；它验证数据链，不足以证明MRTA策略优劣。

| 情形 | 当前源码/历史边界 | 首轮/后续处理 |
|---|---|---|
| 分区正常正序 | 历史home→delta→home、固定72tick错峰已接受 | 复用实现；解除错峰后的并行时序是新有界观察，不能沿用旧case PASS直接覆盖 |
| 分区反序 | 新序列home→home稳定/采集→最新actual到delta；旧pair true不证明此序列已实测 | 未来CPU预检两robot、正逆序及起始组合；保留5°信任锚、实际关节/几何/接触及跨机守卫；App只证明实际采到的序列 |
| NO_CLAIM后晚领取 | 等待会改变actual/q_cmd与request起点；Host新请求要求剩余physics≥1800+12 | 保留预算准入；如果晚claim被拒绝，分类预算准入失败/poison，不改raw、不脚本补救、不伪造正常timeout |
| 每robot请求次数 | 现dual `CASE_LIMITS=(420,2)`，capture request_limit亦2 | 首轮每robot最多完成自身两task；不支持额外取消重试或下一episode自动复用 |
| shared先选B | Host `check_shared_successor_ready:391`要求已有A取消/clear/receipt；不是初态两者任选 | 当前B-first不可作为合法policy成功路径；不采用shared作为首轮 |
| shared反向/重复 | runner角色绑定A取消/B采集；retreat仅A；shared session每robot仅一次goal | B→A、A再次领取、反向park/clear都未资格；不是替换proposal函数可获得 |
| shared强制A→B | `next_proposals`、runner取消case和Host准入共同规定时序 | 保留为确定性故障/转交fixture，不称策略决定handover；不能mask到唯一答案后用成功率证明policy有效 |

最小新条件是**审核分区两种任务顺序及允许并行时序的局部路径集合**，无需本轮新建共享布局或改视点生成器。未来CPU名义几何/控制边界检查不等于PhysX资格；首次policy App里出现的新序列只能获得该次有限实测。若某候选无法满足局部路径前提，应在实施审阅时缩小/重设profile或单独补路径资格，不能运行中改actor决定。

首轮可选择一个预先固定seed的随机初始化stochastic actor，完整记录所有sample；不为了得到指定A→B或正序反复换seed。可能不完成episode或出现预算拒绝，这是实际结果。接口输出契约通过、真实完整闭环通过、学习有效三种结论分开。

后续研究评价至少需要一个task对两robot都真实可选、代价/耗时存在差异、两个首领及其退出/后继路径都获资格，并有真实动态事件。最小候选是把一个共享task做成**双方均能first-claim正常完成的对称准入fixture**，取消/转交再单独扩展；不能直接声称当前shared已具备。该条件需要新的物理路径/park/clear接受，首轮不自动展开为通用规划。

## 7. Reward、时间与最小评估指标

### 7.1 实际reward来源与下一阶段推荐

原event learned route `:253–271`直接堆叠environment reward，未走普通wrapper `:673–680`的assignment shaping。`scan_mobile_manipulator_env.py:3203–3214`实际为：

`r_i = 5 × 本步全局新完成数 + 2 × 本步自身完成credit − 0.25 × duplicate_i − 0.05 × reach_violation_i − 0.01 × mean((a_i − prev_a_i)^2) − 0.002`。

event自身credit在`:3144–3146`来自owner-qualified completion_signals。名字相似的no-progress/path penalty不能据此算作event实际reward。更关键的是`EventTerminalLearnerCollectorV2`当前只把`rewards[:,0]`送入EP critic，因此原非共享own-credit项使所学回报含robot0视角；不能把“每台都发自己的C奖励”等同统一team目标。

首轮不做学习：输出真实completion/时间/代价metrics，并明确Host零reward仅保留接口占位，不能用零reward returns/零优势演示“可训练”。下一阶段建议最小、显式共享team信号：新authority C按receipt/episode/task去重后形成`ΔC`，每0.1秒扣一次时间代价；所有agent收到相同team reward，消除collector取第0行的歧义。可优先审阅`5×ΔC − 0.002×(Δt/0.1s)`这一保留原global-completion与step-cost量级的简化候选，**尚未采用，权重/取消own-credit须审阅**。R只释放不奖完成，重领后首次真实C才奖；CLOSING/退出耗时继续扣时。

旧9D action-rate不等于CR12 q/dq/effort代价，旧reach violation依赖proxy几何，duplicate proposal可记录但不能未审阅就沿用罚项。首轮不设计复杂reward，不把欧氏距离当实际运动成本；如以后需要progress/能耗，先定义实际来源、单位、归属和验证，不能按字段名猜公式。

### 7.2 时间与returns

原proxy dt1/60、D6，与当前Host dt1/120、D12都形成0.1秒transition。当前GAE `assignment_event_gae_returns.py:397–418`为`δ=r+γ×bootstrap−V`、`A=δ+γλ×trace×A_next`，没有变时长参数；保留γ=.99、λ=.95和每Host块一slot是最小接法。

policy决策机会只在I2 policy row；MOVING/等待/关闭/退出期间DVM=0，仍有reward/critic slot。不能仅保存决策行再沿用原gamma，也不能把长request压成一步而不重新设计semi-Markov returns。setup221tick属于旧shared初始化，单独记成本；旧case业务9132tick=761×12，退出/OFF均在其中。相机source time、render机会、physics tick、Host transition、wall time各用独立字段。

NONE用下一current value；true terminal零bootstrap；TIME_LIMIT用旧episode pre-reset sidecar得到的value，不能用rebuild后的新obs；两种done均断跨episode trace。rollout T截断不是环境timeout，它用当前next value且不reset正在执行的request。未来正常cleanup通过Host step推进的部分必须有时间/reward归属；进程收尾的Camera release/stop另记墙钟，不虚构physics步。安全异常/半块failure保留abort与partial ticks，不能塞成一个完整0.1秒训练样本。

### 7.3 最小评估统计及分母

| 指标 | 来源/分母 | 解释边界 |
|---|---|---|
| 完成覆盖 | 旧terminal P2累计COMPLETED数/N；非terminal停止用最后合法P2 | `completed_tasks`仅本transition增量，不当累计coverage |
| 每robot完成归属 | 旧P2 completion_count_i/N，另给raw count | 不是剩余负载、工作时长或能耗 |
| 完整episode成功 | true ALL_TASKS_COMPLETED且receipt/retire/OFF/history ACK及自然退出满足 / 实际启动episode数 | 首轮仅1次，不能作统计性能结论；abort/timeout单列 |
| policy有效选择 | 每actor active&DVM行数；合法task数≥2的决策行/全部有效行；task/NO_CLAIM频次 | forced rows不混入actor采样率；一次成功不能证明非退化学习 |
| 仲裁/claim | admitted新claims/有效task proposals；loser原动作与理由单列 | 分区无竞争，不能据此推导共享仲裁胜率 |
| 成果和采集 | 唯一C/合法新request数；fresh custody、OFF、receipt/retire逐request对应 | PNG保存成功与业务acquired分开 |
| 释放/失败 | 唯一R及U/F按实际typed结果；取消后的R/取消请求数 | 首轮无取消时分母0标N/A，不写100% |
| 业务时间 | reset/setup结束到旧terminal的受控tick×dt；每request moving/wait/closing/retreat时间 | idle/关闭/退出不能消失；setup及cleanup另列 |
| 吞吐量 | 完成task数/业务仿真秒；完成task数/全树墙钟秒分别列 | 不混成实时性能；欧氏cost仅sample时ranking近似 |

## 8. 连续collection及一次学习更新前的最小条件

当前Host `reset:155–158`只允许一次initial reset；`_logical_rebuild:481–512`验证退役/OFF/健康后保留actual、q_cmd、scanner/clock，重建domain并设`finished=True`。case在ACK后停止。**新P2的AVAILABLE不等于物理已回到可执行下一episode的初态。**

第二阶段建议先保持分区profile并补有限连续episode：

1. 增加显式episode continuation模式，分开process horizon、episode horizon、request序号与episode计数；每robot的`requests_started`区分episode额度和进程总额度，Camera lifetime request_limit另行配置，domain rebuild不会清除这些限制；不能仅删除finished检查。每episode仍需完整OFF/receipt/retire、无live binding/no pending result，UNAVAILABLE不准借reset变健康。
2. 明确下一episode从实际终态开始还是受控返回固定home。优先审核“从上episode实际终态到两个冻结target”的有限路径集合，保留q_cmd/controller/Camera全局连续；如果需要返回home，该运动是有时长/保护/资源约束的执行阶段，不能teleport或在统计中抹掉。
3. 审阅每robot Camera request_limit=2的跨episode配置、单次begin/OFF/retire计数、fresh frame baseline、custody存活、claim/episode绑定及进程总预算。shared还受single-goal/park/角色前提限制，暂不用于连续采样。
4. terminal旧history先保全并让facade完成原atomic ACK，learner collector消费复制件且按terminal key去重。copy/ACK与learner consume不是同一寿命；失败后不能再次发布旧C/R或从新P2重建成果。
5. rollout截断可发生在request中；buffer rollover不改变执行状态/claim。TIME_LIMIT必须在物理安全边界可终止，并有真实旧sidecar；若到点仍OFF未确认或资源不健康，保留abort，不标合法timeout。这是新backend采样能力补齐，不重开Phase B历史reset资格。
6. 接入统一team reward及已审schema后，用原collect_step逐0.1秒填满固定T actor/critic storage；rollout完成后只调用一次reviewed transaction binding。禁止先`finish_rollout()`再执行real adapter重复计算returns/更新。

`execute_real_isaac_single_transaction_v1:1031–1065`检查route未poison、T个actor slots、全部critic slots、returns尚未计算、terminal key关联以及`real_environment_resets==1 / real_rollout_steps==T`。一次route admitted_reset与自动episode rebuild应分别如实计数；不能为过校验谎报多次physical reset。能满足原实义时复用现有binding；不能满足时建议新增 `T/assignment_cr12_event_training_adapter.py` 的明确backend binding复用`execute_full_learner_transaction_v1`，不删原检查或冒充旧环境身份。

reviewed full transaction拥有immutable plan/frozen inputs、actor顺序/factor、critic与ValueNorm更新、post-update audit、rollover及quiescence；stock `.train()`不等价。optimization progression只在完整成功后推进；save/load仍要求exact semantic config和干净边界。CR12 profile/schema/ordered IDs/时钟/reward/实际网络结构应进入新checkpoint语义，首轮不做checkpoint。

progression/checkpoint由调用侧串联，并非事务自动保存：当前`E/test_assignment_phase_b_final_closure.py:393–416`先校验quiescence，再`progression.record_completed_update()`、`guard.mark_update_complete()`和checkpoint API。复用时保留这条成功边界，不把历史harness目录/库存照搬为前置。

**一次有界更新的非退化准入：** 先统计而非假定。每actor应有非空active&DVM、至少一些有两个可选task的决策，保存实际logprob；跨若干有限episode收集不同选择/真实完成时长或return差异，保证有效行非零且有差异的advantage。T×E满足原minibatch分配约束；不能用全forced、唯一脚本答案、全零优势或仅optimizer无报错宣称有效验证。报告应给valid样本数/动作支持数/优势分布/finite loss/梯度及参数变化；这仍仅证明有意义的数据和更新路径，不证明学会或收敛。

## 9. 实施顺序、成本与未来验证预算建议

### 9.1 首个实施任务：仅策略驱动评估闭环

范围固定为一个新private profile、一个bridge、一个独立eval入口、两份fresh actor和一个critic、单个有界episode。复用当前双机场景/Host/adapter/facade/I1/I2/采样器，补最小metrics与policy trace；无取消、无checkpoint、无learner、无连续episode、无公共入口解封。

准入：源码组合审阅通过；CPU契约检查通过；分区两序列/允许并行构型的名义预检通过；每次claim还需原actual/guard/budget检查。成功条件：真实policy envelope提交，无脚本覆盖；采样动作/logprob/DVM与resolution分开；四task真实C各一次并有custody/OFF/receipt；143维旧terminal projection/归属正确、copy/ACK无pending、自然关闭；全程无旧proxy推进。仅实际完成的路径序列有新runtime证据。

如果policy未完成、预算拒绝或guard失败，保留实际失败分类并停止；数据接口检查结果可单列，不升级为完整闭环PASS。不证明策略性能、跨机自主转交、任意路径、连续训练、checkpoint泛化或所有随机种子稳定。

### 9.2 后续顺序

评估闭环审阅 → 有限连续episode与reward/schema接线 → 非退化rollout及一次reviewed更新 → 必要时优化checkpoint → 有真实选择与动态事件的最小共享场景 → baseline/消融/扰动/多实例论文实验。后两层不作为首个实施任务前置。

### 9.3 计算成本取舍

既有shared复测：9353受控tick约77.94秒（含setup；业务761×0.1=76.1秒），全树1482.765秒；录像同case1557.594秒。前者约19倍墙钟/仿真时长，是**单次完整诊断成本样本**，包括初始化/记录/退出，不能据此归因某个guard、相机或Windows组件。分区旧双机case为118 transitions/1416tick，全树202.672秒，任务长度不同，不能直接拿两者比后端性能。

CR12优先作策略评估和高保真执行后端合理：它提供实际关节/相机/OFF/clear与生命周期反馈，但目前每次决策之间大量受控physics和render，直接用原20环境/T1000/千万步训练默认成本不可接受。先复用已有日志阶段时间与代码调用频率，未来若需要再单独做授权的计时归因；首个吞吐改进候选是减少非必要重复序列化/diagnostic保存或使用明确记录配置，**不是降低安全检查、相机条件或更改时钟来制造吞吐**。

目前不要求立即开发第二backend。若实测预算仍不支持大量训练，可评估轻量执行配置或保留proxy训练、CR12校验；前提是先对齐claim占有、C/R/failed-pair、取消/OFF/退出释放、episode/timeout以及各阶段时长分布。旧proxy几何驻留没有Camera关闭/物理clear，不能默认一致。

偏差验证可用同一固定scenario/seed/外部事件及proposal序列，分别比较P2时序、claim/receipt归属、phase耗时、完成/释放/terminal原因和return，不要求两个backend控制轨迹逐点相同；CR12实测估计轻量阶段时长/失败模型，并保留外推不确定性。两后端每次只能选择其一作为执行源。该研究若需要路径/取消能力扩展另行审阅。Windows已接受启动组合不自动适用于未来Linux硬件。

### 9.4 未来针对性验证与预算（非本轮授权）

| 阶段 | 建议检查 | 建议预算/停止边界 |
|---|---|---|
| 实施CPU | real canonical domain/facade + fake物理的bridge测试：OPEN身份、stale拒绝、raw/decoded、forced不重begin、loser保留、terminal旧成果/ACK；字段顺序/145/143、无proxy调用、旧profile默认保护 | 仅新增/直接相关测试；不重跑旧182/202/53资格套件；不使用旧inventory/输出锁作为新入口前提 |
| 首轮真实policy评估 | 真实双机、fresh网络、单固定seed、最多四request；原guard、独立Camera/OFF/custody及policy trace | 建议1个App；App构造≤180秒、全树≤900秒；保持420 Host transitions/5040业务tick、每robot请求≤2、warm2另计及原request reserve。成功或原生/guard失败即停，不自动补第二App |
| 后续连续采样 | 先有限2–4 episodes；terminal/下一episode路径、request预算、rollout cut与安全TIME_LIMIT | 新任务另定App/episode预算，按第8节实际路径和耗时再定T；不要预先承诺固定T已足够有效样本 |
| 一次更新 | 足量有效决策/优势后，一次full transaction、actor/factor/critic/ValueNorm/rollover对照 | 与连续采样审阅分开；未满足非退化条件就不更新，不通过追加大量App凑指标 |

未来监督可复用稳定的owned process/timeout/drain机制，创建自己当次输出目录及直接输入记录；不照抄历史harness的输出目录锁、45/23文件库存、旧PASS前置或已用App额度。首轮成功判据也不能照抄确定性case的72tick/固定task顺序。当前没有执行上述任何命令或创建attempt。

## 10. 拟新增/修改文件与旧默认保护

| 建议文件/符号 | 首轮最小作用 | 边界 |
|---|---|---|
| 新 `E/_cr12_event_policy_bridge.py` / `Cr12EventPolicyBridgeV1` | I1/I2当前capture/validate、原proposal采样提交、真实metrics/terminal消费 | 不模拟环境类型，不拥有authority或时钟 |
| 新 `E/_cr12_policy_profile.py` / 固定profile描述 | E1/M2/N4、顺序、spaces、seed、网络args、预算、path范围 | 显式选择，不覆盖旧YAML或registry公共readiness |
| 新 `E/run_cr12_policy_evaluation.py` | 一次App/Host构造与bounded评估 | 不调用普通runner、finish_rollout、optimizer/checkpoint；无script动作兜底 |
| 改 `E/_cr12_lifecycle_host.py` 的显式profile分支 | 接受新的policy eval profile、暴露只读current execution metrics及预算来源 | 保持现single/dual/shared默认与receipt/guard逻辑；既有录像dirty合并保留 |
| 新 `Q/test_cr12_event_policy_bridge.py` 及小范围profile检查 | canonical identity、数据契约、旧默认保护、预算失败分类 | fake行为明确；CPU PASS不代替实际CR12路径 |
| 第二阶段才考虑 `T/assignment_cr12_event_training_adapter.py` 与Host continuation | reviewed transaction绑定、连续collection/reward | 本轮和首个eval任务均不实施 |
| schema/sidecar等第二阶段候选 | 如采纳phase/elapsed扩展，版本化同步投影与metadata | 不静默修改v2，不改authority真相 |

首轮无需修改 `assignment_event_training_full_transaction.py`、authority/producer、原checkpoint实现、安装的HARL、资产/PD/guard或视点生成模块。策略bridge若发现canonical API确需小扩展，应先指出具体调用约束，不用monkeypatch或复制内部状态绕过。

## 11. 审阅需要决定的三项

1. **首轮范围**：建议接受私有E1/M2/N4、fresh固定网络、无脚本覆盖的单episode评估；承认分区无共享竞争，新增逆序/并行路径只能取得本次实际轨迹的有限资格。是否采用此范围，而把自主共享转交留至后续？
2. **进入学习前的语义**：建议统一team completion/time reward，明确去掉原own-credit/9D action-rate；phase/elapsed扩展是否采用第4.1节最小候选，须在学习实现前冻结版本/归一化。首轮eval可保留v2并披露状态不完整。
3. **下一轮运行预算**：首轮建议新增1个App及第9.4节上限；预算及实施授权待审。本轮额度始终0，旧额度不继承。

其余路径、命名、文档链接问题不需要单独决策。审阅后实施仍应保持Phase B关闭及已接受CR12边界，不自动升级到训练/公共入口/提交。

## 12. 本轮验证与辅助证据对应表

实际只读核对HEAD/相关dirty与untracked；按指定环境核对解释器 `C:\isaacenvs\isaac45_harl\python.exe`。用该解释器 `-I -B`、标准库`ast.parse`解析用户指定的12份T模块及7份CR12文件，共19份成功；没有import这些模块，没有pyc，没有新分析脚本。按源码公式计算M3/N12、M2/N4、M2/N1、M1/N2四组尺寸。文档完成后仅核对新链接、局部diff/空白及既有录像文件未被修改；这不是行为/资格测试。

| 结论/检查项 | 文件位置 | 关键定位 | 用途与限制 |
|---|---|---|---|
| 当前规则/交接 | [AGENTS](../../AGENTS.md)、[TASK_PROGRESS](../../TASK_PROGRESS.md)、[REPORT_INDEX](../../REPORT_INDEX.md) | 当前状态/本轮权限 | 最新人工反馈依据用户本次明确决定；历史报告不回写 |
| 真实CR12生命周期链 | [Host](../../../../../../../../scripts/environments/_cr12_lifecycle_host.py)、[execution adapter](../../../assignment_cr12_execution_adapter.py) | assignment_problem / bind / step / logical rebuild | 当前源码确认；finished/零reward限制 |
| 非阻塞执行与相机 | [scan executor](../../../../../../../../scripts/environments/_cr12_scan_executor.py)、[capture runner](../../../../../../../../scripts/environments/_cr12_capture_runner.py) | session / request / retreat | 长请求及角色限制，非策略性能 |
| 固定fixture入口 | [dual](../../../../../../../../scripts/environments/run_cr12_dual_lifecycle_integration.py)、[shared](../../../../../../../../scripts/environments/run_cr12_shared_task_handover.py)、[shared profile](../../../../../../../../scripts/environments/_cr12_shared_task_profile.py) | next_proposals / role / profile bounds | 静态pair不等于任意路径 |
| I1/I2/schema | [evidence](../../../assignment_event_policy_evidence.py)、[decision](../../../assignment_event_policy_decision.py)、[schema v2](../../../assignment_event_profile_schema_contract_v2.py) | capture/seal、field order、omitted seams | shape与语义必须同时满足 |
| 私有学习组合 | [learned route](../../../assignment_event_learned_route.py)、[wrapper](../../../assignment_harl_wrapper.py)、[facade](../../../assignment_event_runtime_facade.py)、[domain](../../../assignment_event_profile_runtime_domain.py) | collect_step / private seams / ACK | 普通wrapper API不等于reviewed链 |
| 原reward | [scan environment](../../../scan_mobile_manipulator_env.py) | _get_rewards、owner credit | 原9D action penalty不直接搬到CR12 |
| reviewed更新 | [real adapter](../../../assignment_event_training_real_isaac_adapter.py)、[full transaction](../../../assignment_event_training_full_transaction.py)、[training](../../../assignment_harl_training.py) | execute_real_isaac_single_transaction_v1 / execute_full_learner_transaction_v1 | callable存在不表示新backend已经接入 |
| model/checkpoint | [YAML](../../../agents/harl_happo_cfg.yaml)、[checkpoint实现](../../../assignment_optimization_checkpoint.py)、[retained effective config](../../202609/20260924/phase_b_final_closure_artifacts/effective_config.json)、[retained semantic config](../../202609/20260924/phase_b_final_closure_artifacts/checkpoint/generation_00000000/semantic_config.json) | 实际421/418与256/256；exact config | 仅读元数据；已删除tensor不恢复 |
| Phase B范围 | [关闭报告](../../202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md) | bounded真实callable/更新 | 不重新验收、不作收敛结论 |
| 单机接入历史 | [execution lifecycle报告](../20261008/CR12_EXECUTION_LIFECYCLE_INTEGRATION_REPORT.md) | 62维sidecar、receipt/rebuild/ACK | 历史实测，非本轮运行 |
| 双机历史 | [双机唯一复测](../20261008/CR12_DUAL_GUI_STARTUP_DIAGNOSIS_AND_RETEST_REPORT.md) | 118transitions/143维/72tick | 固定正序错峰，不覆盖任意policy时序 |
| shared历史与成本 | [contact完整复测](CR12_CONTACT_FRESHNESS_PRECISION_AND_HANDOVER_RETEST_REPORT.md) | 761transitions/9353tick/1482.765s | accepted固定case；不再诊断32秒 |
| 提交与观察背景 | [commit readiness](CR12_DUAL_EXECUTION_AND_HANDOVER_COMMIT_READINESS.md)、[录像报告](CR12_SHARED_HANDOVER_VIDEO_CAPTURE_REPORT.md) | 旧HEAD/当时待审/构图限制 | 用户已提交且人工观察收口；旧正文保持 |

已有报告所链部分logs/资产为本机ignored依赖，不保证新checkout自带；本文关键论据已在正文展开。本轮没有新attempt、runtime_result、checkpoint、资产、完整证据包或脚本，也没有Git写操作。**分析与设计完成，停止，等待GPT/用户审阅；不自动实施或运行。**
