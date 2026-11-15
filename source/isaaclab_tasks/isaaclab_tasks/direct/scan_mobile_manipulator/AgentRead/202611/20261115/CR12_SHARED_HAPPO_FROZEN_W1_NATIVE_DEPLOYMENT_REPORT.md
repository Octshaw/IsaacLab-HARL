# CR12 Shared HAPPO — C Frozen W1 Native Deployment

执行日期：2026-11-15（Asia/Shanghai）。本报告仅覆盖用户授权的 **一个 fresh 原生 App、一个 evaluation episode、零训练**。原A+B历史结论及文件保持不变。

**实际结果：冻结W1已产生并执行3次合法Claim，完成t2、t1、t0；t3持续未领取，原1715个D12 Horizon触发Authority truncation。没有4/4、正常terminal ACK或完整episode成功。关闭预留点触发原监督器强制终止，不能记为自然退出/资源关闭PASS。**

部署链证据与任务表现分开陈述，独立Reviewer的原始verified/complete及关闭标签保留。没有第二App、补训练、nearest回退、换seed或结果筛选。

## 1. 仓库、授权和证据定位

仓库 `E:\Project\IsaacLab_HARL`；branch `main`，HEAD `0349eea53cea95607656f578d41695e702785fe5`。开始时index为空，已有24个tracked修改及此前未跟踪实现/报告。本轮保留既有修改，未执行git add/commit/push/reset/checkout/clean。运行目录为 `logs/scan_assignment/20261115_cr12_fixed5s_handoff_frozen_w1_01`，唯一attempt为`attempt_01`。本报告不把工作树已有全部差异归为C新增。

主要证据：`repro/cpu_observation.json`、`repro/preflight_input.json`、`repro/starting_state.json`、`repro/preservation_check.json`；attempt内`frozen_policy/deployment_result.json`、`frozen_policy/decisions.jsonl`、`probe_trace.jsonl`、`demo_events.jsonl`、`probe_result.json`、`result.json`、`m2_independent_review.json`、`supervisor_result.json`、`force_events.jsonl`。raw/capture保留在运行组；AgentRead只新增本报告及导航。`logs/scan_assignment`已被Git忽略，fresh clone需要另行提供原B快照，缺失时严格加载阻断，不回退。

## 2. 唯一W1来源与原B更新身份

严格只读加载 `E:\Project\IsaacLab_HARL\logs\scan_assignment\20261115_cr12_fixed5s_handoff_forced_continue_happo_01\attempt_01\shared_learning` 的`W1_actors.pt`及`W1_manifest.json`。原manifest与learning_result共同确认source_kind=cr12_runtime、唯一reviewed update、S10_COMPLETE、progression 0→1；C不运行B更新。B原有4/4、878槽、一次更新及独立reload通过，仍是历史B证据，不由本次3/4覆盖。

| 对象 | SHA256 |
|---|---|
| W1_actors.pt | ed96c80714e941d79f182b36bced7b46802eaa44c18cbf269e4e3f4185e8f8ba |
| W1_manifest.json | c2887f6c63f8f2a941e2278bd675be65e75b89b2c015ab0c37d2a81543687061 |
| Actor0完整state_dict | ef5f93b15ccebbd9e0e737838c4acf10fea5c6c040a247d308231452995453f8 |
| Actor1完整state_dict | 1e1d51a8c73bed7ac678fe1d58ba889a5043189052243eb843a9d26d77c66848 |

这两个Actor digest与用户指定的B报告digest一致。B目录8个文件（含W0、W1、manifest、真实DVM probes、committed slots及学习/reload结果）起止内容hash相同。来源manifest中的progression=1表示B已完成的更新；C的training_updates=0且没有新progression事务。

## 3. 最小Frozen Policy Provider实施

新增`scripts/environments/_cr12_shared_frozen_policy.py`：明确`FrozenW1ExecutionContract`与`FrozenW1Provider`。`_cr12_shared_actor_snapshot.py`增加inference_only严格加载原HARL `StochasticPolicy`，不构造HAPPO训练算法/Adam。结构为145→256→256→5，输入LayerNorm、参数及buffer完整恢复，dtype/shape/key/finite/full-state digest严格比对。模型临时结构分配后全部被原W1严格覆盖；构造时fork_rng保存恢复CPU RNG，没有用随机初始化权重替代W1。

原bridge只增加冻结Provider分支：真实状态→原canonical I1/I2→原mask→W1 raw proposal→原Resolver→原Claim/Binding→原执行链。runtime连接Provider生命周期；原supervisor使用互斥`--shared-learning`/`--shared-learned-eval`入口；demo spec、freeze validator及业务Reviewer识别C。`prepare_cr12_shared_learning.py --frozen-w1`复用原CPU/preflight准备机制。没有第二套Authority、Resolver、控制器、Camera或完成判定。原nearest/B训练入口保持独立；B源码路径没有为C删除训练诊断。

## 4. 最小CPU确认（不是原生执行证据）

在`C:/isaacenvs/isaac45_harl/python.exe`执行新定向模块`test_cr12_shared_frozen_policy`，最终 **3项PASS**，耗时17.172s，App/physics/native操作均为0。未重跑A+B全37项或B的878槽。

| 检查 | 实际证据 |
|---|---|
| 原始B W1独立加载 | 原B七条真实DVM observation/mask全部复现；概率最大误差0；确定性动作全部相同；完整两个Actor digest一致 |
| 模式与原运行时 | 38步CPU synthetic plant IO，原runtime/bridge连续至少3个D12，真实W1各Actor只调用1次；forced行不调用Actor，原业务与数值审阅未报错 |
| NO_CLAIM/冲突 | 仅CPU测试临时指定合法动作，验证[4,4]不Claim，[0,0]由原Resolver选唯一winner，raw仍保留双方0，effective仅一个0；这些脚本动作不用于原生或W1行为结论 |
| 隔离/无训练 | nearest、happo、frozen_W1合同区分；learning+frozen桥构造拒绝；Actor eval/requires_grad false、无optimizer；调用守卫计数0 |

首次CPU运行两项通过、一项因测试读取NumericSourceSink不存在的`errors`字段报AttributeError。仅将测试改用实际`failure`字段后定向复验通过；原失败输出保留为`cpu_observation_before_test_field_fix.*`。这不是原生故障，也没有变更控制/生命周期语义。

## 5. 确定性推理与DVM边界

原HARL Actor在合法mask下调用`deterministic=True`，`eval()`且`requires_grad_(False)`，forward处于`torch.inference_mode()`。没有裸logit argmax、nearest bias、预去重、强制Claim或NO_CLAIM惩罚。仅DVM=true调用get_actions，总调用`[2, 1418]`，共1420条机器人DVM决策；1418个有DVM的OPEN窗口，297个全forced D12。每个DVM额外通过原evaluate_actions记录masked概率，不是第二次动作采样；独立Reviewer的重推理不计作native Actor选择。

执行中的行保留forced Continue；无可选任务的行保持原forced行为。例如block878后r0已无合法剩余任务，DVM=false的raw4不计为主动NO_CLAIM；r1的DVM=true，原mask允许t3和4，实际选择4。Actor inference前后CPU RNG相同，Categorical.sample调用0。初始化seed沿用20261114，没有换seed筛选。

## 6. 无训练与完整权重不变

| 项目 | 结果 |
|---|---|
| Tensor.backward | 0 |
| autograd.backward | 0 |
| Adam.construct | 0 |
| Adam.step | 0 |
| ValueNorm.update | 0 |
| Categorical.sample | 0 |
| reviewed_update | 0 |
| training_rollout_seal | 0 |

`training_updates=0`；critic_created=False，optimizer_created=False，training_trajectory_created=False，training_progression=False，W2_created=False。未建立训练collector/journal/seal/update资格，未创建Critic、ValueNorm实例或优化器，没有训练Reward Ledger。执行观察记录不反向触发训练。上述入口计数由运行时InferenceOnlyGuard记录；若意外调用将拒绝并计数，它不改变执行控制合同。

| Actor | 前state_dict SHA256 | 后state_dict SHA256 | 相同 |
|---|---|---|---|
| 0 | ef5f93b15ccebbd9e0e737838c4acf10fea5c6c040a247d308231452995453f8 | ef5f93b15ccebbd9e0e737838c4acf10fea5c6c040a247d308231452995453f8 | True |
| 1 | 1e1d51a8c73bed7ac678fe1d58ba889a5043189052243eb843a9d26d77c66848 | 1e1d51a8c73bed7ac678fe1d58ba889a5043189052243eb843a9d26d77c66848 | True |

这包含完整参数及buffer内容，不以文件mtime代替。原始snapshot/manifest也再次校验相同；所有233项冻结repo源码和已绑定HARL实现hash保持不变。

## 7. 唯一原生App、场景和控制合同

App PID `13676`，attempt=1，原生App=1，evaluation episode=1。正式`staggered-multidirection-demo`，E1/M2/N4；r0={t0,t1}、r1={t0,t2,t3}，共享任务仅t0；Actor0/1对应cr12_0/cr12_1。Actor/device=CPU，原Isaac RTX/Camera渲染链保持；这是真实Isaac articulation原生仿真执行，不等于实体硬件集成。

场景SHA256 `74cc14b45f956e8105515e3cf6526626fdcd684d4c8c51c42519482cba8910d3`，execution contract SHA256 `e8d80317cebfea57b3d6be472bfc67247a3146de570a7078be0065a665075f27`。保留`mobile_shared_initial_anchor_policy_v1`、`integrated_demo_no_initial_anchor_v1`、`no_initial_anchor_box`、现有fresh/delayed-route准入、原WORLD目标、原速度/轨迹/几何/contact/控制保护、Camera/RGBA/Request/Receipt/Retire与关闭预算。Horizon=20580个业务步=1715个D12，未延长或缩短。

启动复用`scripts/environments/supervise_cr12_shared_speed_margin.py --shared-learned-eval --scenario staggered-multidirection-demo --run-group <本C运行组> --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5.0 --attempt 1`；先prepare绑定CPU证据，再唯一正式启动。完整native argv与环境在command.json，未重启或更换执行策略。

## 8. 全部DVM窗口的行为分段

| block | DVM(r0,r1) | mask r0 / r1（t0,t1,t2,t3,4） | raw | effective | 含义 |
|---|---|---|---|---|---|
| 1 | 1,1 | 11001 / 10111 | [1,2] | [1,2] | 两个不同任务Claim |
| 2–298 | 0,0 | 01000 / 00100 | [1,2] | [1,2] | 全forced Continue，非新选择 |
| 299–380 | 0,1 | 01000 / 10011 | [1,4] | [1,-1] | r1完成t2后合法NO_CLAIM |
| 381 | 1,1 | 10001 / 10011 | [0,4] | [0,-1] | r0完成t1后领取t0 |
| 382–877 | 0,1 | 10000 / 00011 | [0,4] | [0,-1] | r0执行t0，r1主动NO_CLAIM |
| 878–1715 | 0,1 | 00001 / 00011 | [4,4] | [-1,-1] | r0 forced，r1主动NO_CLAIM |

真实主动NO_CLAIM共1417条，全部来自r1；native没有同任务raw冲突，因此冲突处理的本轮直接运行证据为CPU合成分支，不能写成native冲突已发生。附录逐条列出全部1420条DVM选择、mask、概率、resolver、effective、状态/owner与canonical联合观察digest；完整145D数值和P2/open window身份保存在decisions.jsonl及绑定raw中。

## 9. 原Resolver、Claim与Ownership

Provider只返回raw及logprob，effective来自原facade resolve/begin_resolved_proposals；仅winner进行原preclaim及Claim/Binding，Actor不写Authority Owner。初始两个Claim共享同一批事务claim_token=0；后续r0→t0的claim_token=1，身份还包含robot/task/episode/run，不能把同批相同token误作重复任务。两批Claim、三个binding、baseline_calls=0。

| robot/task | Claim物理步 | claim token | source→committed store | capture ID |
|---|---|---|---|---|
| r0/t1 | 1 | 0 | 1→2 | 20261115_cr12_fixed5s_handoff_frozen_w1_01_attempt_01_e0_r0_t1_claim0_capture |
| r1/t2 | 1 | 0 | 1→2 | 20261115_cr12_fixed5s_handoff_frozen_w1_01_attempt_01_e0_r1_t2_claim0_capture |
| r0/t0 | 4562 | 1 | 382→383 | 20261115_cr12_fixed5s_handoff_frozen_w1_01_attempt_01_e0_r0_t0_claim1_capture |

## 10. Route、carrier与机械臂真实执行

| 执行 | Route开始步 | Route完成步 | Arm开始步 | RGBA接收步 | Authority Complete步 | authority receipt |
|---|---|---|---|---|---|---|
| r1/t2 | 2 | 905 | 1025 | 3546 | 3578 | 298 |
| r0/t1 | 2 | 1890 | 2010 | 4531 | 4562 | 380 |
| r0/t0 | 4562 | 7974 | 7974 | 10495 | 10526 | 877 |

| robot | carrier attempts/returns | task history |
|---|---|---|
| 0 | 5300/5300 | [{"task_id":1,"completion_clock":[4562,38.01666864939034],"route_targets":1888,"commands":2552},{"task_id":0,"completion_clock":[10526,87.71667124144733],"route_targets":3412,"commands":5964}] |
| 1 | 903/903 | [{"task_id":2,"completion_clock":[3578,29.816668221727014],"route_targets":903,"commands":2553}] |

三条route均有原carrier目标提交、返回、下一源边界消费、真实AGV/关节反馈及定位完成链；运行时route_complete的原station/轨迹检查均passed。carrier targets：r0的t1=1888、t0=3412，r1的t2=903，共6203；原始每步native证据及独立数值审阅为权威。没有为t3建立route/arm/Camera请求，不将等待解释为t3执行故障。

## 11. Camera、RGBA、Complete与Retire

| robot/task | frame | 接收时物理秒 | shape/dtype | RGBA SHA256 |
|---|---|---|---|---|
| r1/t2 | 3570 | 29.550001541152596 | [480, 640, 4]/uint8 | 968f4ef7711d0ec7c7bd2c9af7eb2c26bc4c3ad23b7cbf4bcb1accb9111d20c3 |
| r0/t1 | 4555 | 37.75833530258387 | [480, 640, 4]/uint8 | defbb7046a0fe4a7a791cf55e93b7f59015195a158fe4b5b2aa3ac6f2ae40e51 |
| r0/t0 | 10519 | 87.45833789464086 | [480, 640, 4]/uint8 | 79ecb71f4b704a9be0faba0dd4efbdc33c9f1c59c0952979eb10c89d4bae36d3 |

三个owned-product新RGBA均fresh=true，原request绑定、实际ON/DATA/OFF、确认静默、exact receipt delivery、Camera retire与Adapter retire各3次；accepted RGBA均480×640×4 uint8，capture保存在本attempt/capture。Camera source_time有独立ReferenceTime时基，不能当业务秒数；上表使用物理时钟。receive-time cached pose不是精确曝光时姿态。三个完成结果分别由Authority receipt298、380、877确认，非图像存在即推断完成。没有人工Complete/Release，t3始终未Claim。

## 12. 单episode任务表现与业务时间

实际完成 **3/4=75%**：r0顺序t1→t0，r1仅t2；完成时间顺序t2→t1→t0。最后一次Complete在物理步10526（业务约87.7s），之后合法等待直到Horizon。业务1715个完整D12=20580步，逻辑业务时间171.5s，实际物理dt累计业务时间171.500008944422s；总物理步20582=2初始化+20580业务，无额外drain。原生进程树经过16178.500s墙钟，不与业务时间混用；完整3/4证据不能称作4任务makespan。

```json
{
  "blocks_completed": 1715,
  "business_intervals": 20580,
  "finalize_count": 1715,
  "claim_batches": 2,
  "bind_count": 3,
  "baseline_calls": 0,
  "completion_count": 3,
  "receipt_count": 3,
  "camera_retire_count": 3,
  "adapter_retire_count": 3,
  "logical_rebuild_count": 0,
  "terminal_ack_count": 0
}
```

本轮不做W0/W1/nearest性能对照，不由一次3/4推断收敛、统计显著性或优劣。执行日志的原metric投影若未完成，不手工补造完整episode统计；不把本次数据用于训练。

独立evaluation_metrics verified=True、errors=[]；observed_end_reason=ADMINISTRATIVE_HORIZON，right_censored=true，time_to_all_complete_s=null。实际业务窗口完整观察到Horizon，但四任务完成时间被截尾。normalized_auc_H=0.523323615160；该单episode描述量不提供对照优劣结论。

| robot | 接受的业务source窗口累计平移(m) | 累计绝对yaw(rad) | ownership(s) | IDLE(s) |
|---|---|---|---|---|
| 0 | 1.9670393802162485 | 0.8000025056984756 | 87.70000457391143 | 83.80000437051058 |
| 1 | 0.3009972939688416 | 0.19999856892618567 | 29.800001554191113 | 141.7000073902309 |

以上AGV距离是ACCEPTED_BUSINESS_SOURCE_PREFIX，两个机器人missing_adjacent_pairs=0；包含接受窗口内微小保持漂移，不是任务间直线距离，也不覆盖强制关闭后的未知物理路径。full_attempt_path_status仍为UNKNOWN。

```json
{
  "claims": 3,
  "decision_valid_windows": 1418,
  "decision_valid_rows": 1420,
  "forced_continuation_rows": 1172,
  "forced_other_rows": 838,
  "raw_proposal_conflict_pairs": 0,
  "effective_conflict_pairs": 0,
  "no_claim_with_legal_candidate": 1417,
  "resolver_rejected_valid_raw_rows": 0,
  "business_intervals": 20580,
  "complete_D12": 1715
}
```

## 13. Horizon、terminal与首错归因

原Authority在第1715个D12发布terminated=false、truncated=true，task_state=[4,4,4,0]，owner=[-1,-1,-1,-1]，completion_count=[2,1]。原桥抛`AdministrativeHorizonReached: Original authority confirmed incomplete shared evaluation horizon`，位置m2_main_service，物理步20582。这是本次业务首错/停止原因，通用category仍为OBSERVATION_CONTRACT_NOT_ESTABLISHED；不能仅凭通用category误诊为Camera或canonical observation损坏。

正常四任务terminal/rebuild/ACK均未发生，ACK=0；没有伪造终态或释放。原记录`NOT_APPLICABLE_INCOMPLETE_BINDINGS_RETAINED`是通用Horizon标签，实际final binding=[null,null]，没有live binding。保留原truncation合同，没有实现TIME_LIMIT训练或恢复系统。t3未完成的直接轨迹是r1反复合法NO_CLAIM，而不是已领取t3后被执行层拒绝；不进一步宣称所有未来失败均归于策略质量。

## 14. 资源关闭：与业务结果分层

| 字段 | 原监督器结果 |
|---|---|
| experiment_evidence_status | "FAIL_OR_INCONCLUSIVE" |
| simulation_stop_status | "FAIL" |
| core_exit_status | "FAIL" |
| auxiliary_reclaim_status | "AUXILIARY_NATURAL_EXIT" |
| owned_remainder_status | "OWNED_REMAINDER_ZERO" |
| all_processes_natural_exit | false |
| forced_termination_any | true |
| remaining_owned_pids | [] |
| resource_closeout_pass | false |
| physical_stop | "STOP_UNCONFIRMED" |
| app_close_returned | "NOT_OBSERVED" |
| post_close_clock_evidence | "UNKNOWN" |
| target_exit_code | 124 |
| budget_stop_reason | "closing_cleanup_reserve" |

原closing合同60s、5s force reserve未改。execution_stop_requested在elapsed16122.906s；work_done/simulation_stop_before在16152.422s；App.close开始16172.313s；监督器于约16177.9s进入closing_cleanup_reserve并TerminateProcess，target/conda exit124。全部owned process退出但含force，所以process_exit_pass=false，不能把无残留等同自然退出。App.close returned未观察，post-close clock未知，physical_stop仍未确认。仅记录时序，不凭这些时间推断卡住根因，不重开停机工程调查。

entry侧simulation_stop_requested/returned和simulation_stopped_event_observed为true；但原监督器simulation_stop_status=FAIL，errors含Required independent CORE observation missing，不能用局部return覆盖独立关闭判定。main_cleanup_qualification.eligible=false，记录SOURCE_STOPPED_NOT_OBSERVED等上下文缺失；probe的camera_release=null，raw含m2_camera_release_not_executed。三个任务request的retire成立，不代表最终Camera/native资源release已观察完成。

## 15. 独立Reviewer结果与实际边界

```json
{
  "verified": true,
  "complete": false,
  "scene_verified": true,
  "zero_forbidden_writes": true,
  "errors": [],
  "layers": {
    "RAW_PREFIX": "PASS",
    "INDEPENDENT_SEMANTICS": "PREFIX_ONLY",
    "PHYSICAL_STOP": "STOP_UNCONFIRMED"
  },
  "raw_decodes": 1,
  "raw_decodes_this_call": 1
}
```

单次raw traversal：3212021行、13346666474字节，耗时1789.610s；raw SHA256 `13e33c4ac31a26714edc74519c6af4b35ba43f71e73b36d280c77f3d7ded6f9a`。supervisor总postprocess=1794.422s。live bounded-tail监测不是独立全量审阅，未额外启动第二次全量raw重放。

复用原单次完整raw审阅。C扩展在独立Reviewer中严格重载原B W1，对每条已记录canonical观测及独立重建的合法mask，重算原Actor masked概率和deterministic action，并核对logprob、raw/effective及绑定；强制行不冒充Actor推理。它没有新增第二套145D观察特征重建器：145D原始值来自运行时原canonical builder及其绑定身份/digest，CPU七条历史观测重载与当前源码冻结提供额外一致性证据。

完整episode的complete判定仍要求4/4及ACK，不能因部署链工作而改成PASS。原supervisor的multi_robot_baseline/shared_evaluation等历史字段名继续保留；本C明确policy_source=frozen_W1、inference_mode=deterministic、training_updates=0，learning=FROZEN_INFERENCE_ONLY_NO_TRAINING。raw中solver_proposal是兼容schema键，实际来源是W1 decoded proposal，baseline_calls=0，不代表nearest被调用。

上述C三字段实际保存在原生m2_evaluation_configuration、frozen_policy/deployment_result.json和supervisor_result.json。旧evaluation_metrics的identity投影只保留method=frozen_W1，未透传新增三字段；outcome.resource_closeout_status在该独立统计投影中仍为UNKNOWN，最终关闭须读取supervisor_result。这里明确字段来源，不回写原始记录补成更好的结果。

## 16. 未完成、失败与UNKNOWN

未完成：t3，单episode3/4；正常terminal ACK不存在。业务停止：原Horizon truncation，非额外训练资格；关闭另有closing_cleanup_reserve强制终止。physical stop=STOP_UNCONFIRMED，App.close返回NOT_OBSERVED，post-close clock UNKNOWN。没有实体机器人硬件集成证据，没有多seed/泛化/最优性结论，没有native同任务冲突实例。CPU scripted NO_CLAIM/conflict仅验证接口分支，不替代原生行为。此前B的成功和此前失败历史都原样保留。

## 17. 部署正确性与任务表现的分离结论

原始Reviewer verified=True、complete=False；原supervisor passed=False，classification=BOUNDED_ATTEMPT_CLOSED。本轮确认真实B W1严格加载、冻结确定性DVM推理、原Resolver/Claim、三条原生route/arm/Camera与三次Authority Complete；不把前三项自动推广为完整4/4、正常terminal或成功关闭。

**C_FROZEN_W1_NATIVE_DEPLOYMENT_VERIFIED（仅部署链及已完成3个任务的实际执行范围）**。同时明确：**SINGLE_EPISODE_TASK_COMPLETION_3_OF_4 / HORIZON_TRUNCATED / RESOURCE_CLOSEOUT_NOT_PASSED**。这是分层研究结论，不能替代原supervisor未通过的完整episode/关闭结果，也不声称SINGLE_EPISODE_TASK_COMPLETION_4_OF_4。

## 18. 下一阶段论文实验建议与本轮停止

下一步先由GPT独立审查本报告、raw审阅及关闭结果，再由用户决定范围。若继续研究，可预先约定匹配场景/seed预算的W0、W1、nearest对照，并单列任务完成率、主动NO_CLAIM比例、Horizon、实际路程/业务时间和控制故障；一个reviewed update不提供策略收敛保证。训练改进与冻结部署正确性应分开验证，不用临时NO_CLAIM惩罚或基线回退修饰当前结果。关闭耗时可作为独立工程问题在新授权下分析，不能回写本次force事实。本轮已耗尽一个App额度，停止于报告交付，未启动后续实验。

## 附录：全部真实DVM决策（逐机器人，不含forced行）

mask按[t0,t1,t2,t3,NO_CLAIM]；raw=4表示NO_CLAIM；effective=-1表示无新任务。task state按t0..t3，0=未领取、1=执行中、4=Complete；owner=-1表示无Owner。State/owner为Proposal前读数；binding token为原Claim后的该行绑定，`-`表示无绑定。观察SHA256是原[1,2,145]联合Actor观察张量的完整digest；每行具体P2/window/episode/transition身份及原始145D值见同block的decisions.jsonl，未回放这些动作。所有条目的权重身份均为第2/6节同一W1。

| block | 物理步 | robot | mask | raw | P(raw) | Resolver | effective | token | state | owner | 联合obs SHA256 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | 0 | 11001 | 1 | 0.381267101 | NEW_CLAIM_SELECTED | 1 | 0 | 0000 | -1,-1,-1,-1 | dc6c0483f38ee48b8c452be35668e25718796f4678eb3efdc787ca57472a1c5b |
| 1 | 1 | 1 | 10111 | 2 | 0.277085006 | NEW_CLAIM_SELECTED | 2 | 0 | 0000 | -1,-1,-1,-1 | dc6c0483f38ee48b8c452be35668e25718796f4678eb3efdc787ca57472a1c5b |
| 299 | 3578 | 1 | 10011 | 4 | 0.360096991 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 3ceaab9c300dc34ee3f3670cb4030ab487402a671adf547b8b28a7b7d501e7f3 |
| 300 | 3590 | 1 | 10011 | 4 | 0.360096186 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | bc3522805a2e71df50357b3e3c37105ae7485b3c1627a778a91091c8a40946dc |
| 301 | 3602 | 1 | 10011 | 4 | 0.360094041 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 340a3771c4740d5078857986c575e10dce559de646cf9dd13172bf4d7a9e2233 |
| 302 | 3614 | 1 | 10011 | 4 | 0.360092193 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 85ca49704574d3005a74ad1e91151b688625746e7be5fe13c60777a9c3dabd91 |
| 303 | 3626 | 1 | 10011 | 4 | 0.360091031 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | a6b76696810e26936381a41776bcb5f9f1f001145619b4ba751354d60ed569f6 |
| 304 | 3638 | 1 | 10011 | 4 | 0.360090435 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 0fa08c8ea7c6a65c801836da6335a625911d1665e53259fc683f3897733f40a9 |
| 305 | 3650 | 1 | 10011 | 4 | 0.360090047 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 3f4524b19558777304fb533b84674ecf1425539e1659f6942dacc533f0cfb8e9 |
| 306 | 3662 | 1 | 10011 | 4 | 0.360089749 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | e9b3717826039ba58930fc99da59aa6d1485f2d796104b515ca64b3c8c96e622 |
| 307 | 3674 | 1 | 10011 | 4 | 0.360089362 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | e5d086449458bcbfb6bc07b67176db4754a28851aa2632f52a2eae6a7e8d19f5 |
| 308 | 3686 | 1 | 10011 | 4 | 0.360089093 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 61b5466807974f0c1379569c02b0b5dd73f6bea28a1c96ca4a9ef1fa7de4350f |
| 309 | 3698 | 1 | 10011 | 4 | 0.360088885 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 03940d812481c249ae509e8910c232ba2d1e647ef4f45ac143e4d0f927b77cbf |
| 310 | 3710 | 1 | 10011 | 4 | 0.360088676 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | fd2bf96623c6d8c6a43920fba72f4cd3430720bc873be46126b79de0260c5e66 |
| 311 | 3722 | 1 | 10011 | 4 | 0.360088557 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | acf722447d7d0ebd0de5f5c1220e8eefbe97b06f6dc65ce0768e3b9d528b9baa |
| 312 | 3734 | 1 | 10011 | 4 | 0.360088438 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | c12b123ff24b94364dcdf1c5b4158feb34aaa3dc289df2af88239a3c672c4d44 |
| 313 | 3746 | 1 | 10011 | 4 | 0.360088348 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 39355b7582a7aaa24df144fbcff8a2854f158652ae7c8751861eb8596de8ffbd |
| 314 | 3758 | 1 | 10011 | 4 | 0.360088289 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 1dacdcbf6df4c5179439be8449d9fb5facaf4909a3e42ba52674a547eb10fa8c |
| 315 | 3770 | 1 | 10011 | 4 | 0.360088229 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 9d9b622b1a5655e330cfc6776b2710247f593f61f65e5926fc09668bd59daf68 |
| 316 | 3782 | 1 | 10011 | 4 | 0.36008817 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | a3a42d02876738900b9a883d7c9be3067b928f4b2eed7d19bca71e1d356191a8 |
| 317 | 3794 | 1 | 10011 | 4 | 0.36008814 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | d35a8eb45bb91adea8eda370d489567f42636a065effaee398214733da385010 |
| 318 | 3806 | 1 | 10011 | 4 | 0.36008811 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | a821bc8149db802cbc2ddbe2e4dd6d9911ad67b8bc45c18aad53baf0bbc4ea3f |
| 319 | 3818 | 1 | 10011 | 4 | 0.36008805 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 0ecbb861c7c646229b652884a01c51a22c732782517b26d69efaff992549682e |
| 320 | 3830 | 1 | 10011 | 4 | 0.36008805 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 4338480dcbaca16332015ef138ad9b2d5bb259cee86989599ceee08c36e3d8a6 |
| 321 | 3842 | 1 | 10011 | 4 | 0.360087961 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 226cda24bfa8e707ae3fc02c189b1126424e51faa7234bcc4a26a2f2423c9e1c |
| 322 | 3854 | 1 | 10011 | 4 | 0.360087961 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 501944dcf7d38459edda6fb01132fd302b8e9edad6f7e20ed3ae10ec2e04c8f7 |
| 323 | 3866 | 1 | 10011 | 4 | 0.360087901 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 232f08fcf5eaf94655a96b45a7d8f125f1b2523c139b9e0806c1a5f1fb070961 |
| 324 | 3878 | 1 | 10011 | 4 | 0.360087901 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 1a02210b423bd5a67ac1e6af4be24d728af80a92e38eda4fb584e489f0ae15ce |
| 325 | 3890 | 1 | 10011 | 4 | 0.360087872 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 72bea0334c54a9ead1fa132960bea2b824295bae56851fc3c0b6899ed269e11a |
| 326 | 3902 | 1 | 10011 | 4 | 0.360087812 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 3cb1b88362258035949e3247f96fabff2fb194dfe43e17629f2075efc1e798db |
| 327 | 3914 | 1 | 10011 | 4 | 0.360087812 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 985344673151fc396480e1274189d36dd21b4a9db2833dcd06b238accf903610 |
| 328 | 3926 | 1 | 10011 | 4 | 0.360087752 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 353bc63f33c6c4694b01be8a88ffb3cabc10b170a60b02c727bff4bf435a1fa8 |
| 329 | 3938 | 1 | 10011 | 4 | 0.360087752 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 98e0f1767d9789b8b725b88b7e10d6764187dfd9feb9400dbe6342f599b641aa |
| 330 | 3950 | 1 | 10011 | 4 | 0.360087693 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | d460fb4474d3da6c46d90ae255b1ae1d2111889c14f59335f3c15c61b23d9ded |
| 331 | 3962 | 1 | 10011 | 4 | 0.360087663 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 2048b1b42479a092e9fefe2c8fdc6575b11a8e92ec207fafc6a382cd17430aa1 |
| 332 | 3974 | 1 | 10011 | 4 | 0.360087633 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | ca903f255f1ed7726d0d342f4abe3436228f9fa5129939b21d2e6f017e919897 |
| 333 | 3986 | 1 | 10011 | 4 | 0.360087574 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | d776784621b9a7f06d5bbb6183b81249b44e3e167f378820b38b4f4b51760666 |
| 334 | 3998 | 1 | 10011 | 4 | 0.360087544 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 5e100ac1abab9d927324b049a0a9c0a039edabecaad0e073dfc054874b12f8c0 |
| 335 | 4010 | 1 | 10011 | 4 | 0.360087514 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 2686420a26cfc5de48d906a1d7b6b5ce8fcad5e6f4648ba65a6e6ddf531e21bf |
| 336 | 4022 | 1 | 10011 | 4 | 0.360087484 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 4bbc99a5519bbe9cd3cb39d24f87d5a80d976e893970e9352b68c229f5533e3f |
| 337 | 4034 | 1 | 10011 | 4 | 0.360087395 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 90507770788da7d1b7e4176daef537245542ebfa37d417aa83356944d69c867b |
| 338 | 4046 | 1 | 10011 | 4 | 0.360087365 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 60b8d8f72e394fb924aa6b5126b442cacd87186a99d459aa315a6042f3ec48b5 |
| 339 | 4058 | 1 | 10011 | 4 | 0.360087335 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | b3bf0035e4963ba9c3b2c68e1b0522505b68061ab63e5844d0c3855a96660cd4 |
| 340 | 4070 | 1 | 10011 | 4 | 0.360087246 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 70fdc7e9fb8876ec75731f6ec7920694f1e5a213adccc1ec40d14e8e91683e04 |
| 341 | 4082 | 1 | 10011 | 4 | 0.360087246 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 9202aceb25909c94ae599c90b35070e16cfed595f513315e1d6e428fbfd14710 |
| 342 | 4094 | 1 | 10011 | 4 | 0.360087156 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | ca82c8df80b83d2eb922b57fdc8fd300b746c9f250fe761dfe12efe07e3316b4 |
| 343 | 4106 | 1 | 10011 | 4 | 0.360087126 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | ca8fefa1af35b7429537fc0bae1d2707bbd445533edd5c68a62b0f5c8717ed58 |
| 344 | 4118 | 1 | 10011 | 4 | 0.360087037 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | d850bd985bb6dc55eda2af2ee316ab71d8becb4ccfe611db39d777b768324f76 |
| 345 | 4130 | 1 | 10011 | 4 | 0.360087007 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | bde6b5595fe3a3a4e53ae8b68c155d0435b5c77f72df40ad544f95425b4dd40a |
| 346 | 4142 | 1 | 10011 | 4 | 0.360086948 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 0145fc50685c755eb33b9d01f7d03b58981c0a93f49be1da086193c153c48bec |
| 347 | 4154 | 1 | 10011 | 4 | 0.360086918 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | e732a86eb59fe9a8a438ae3f55e795aba51a053e88fccbdbf6254410adbff944 |
| 348 | 4166 | 1 | 10011 | 4 | 0.360086858 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 21cd673450ebaa348f16be6c5b5a8594b84d065c67bc6a569b473b9b63035c27 |
| 349 | 4178 | 1 | 10011 | 4 | 0.360086858 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | cc0f9f5c3ed2a271eec07c2f24074e2321f36a7a53b53b297dea2cd20b4474b7 |
| 350 | 4190 | 1 | 10011 | 4 | 0.360086769 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 9f11599fbfac152c18fc4b7725ddc327ae413db6a35ec8dd56c3984a3ec2c75d |
| 351 | 4202 | 1 | 10011 | 4 | 0.360086739 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | e6025a7c1e07b446f3f8fad4387531194cd0a932d9bb58483e41b0e46721c7b4 |
| 352 | 4214 | 1 | 10011 | 4 | 0.360086679 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 87fe1cb2fdfed026e70513eb705896b2d7e1713db93dbc75006fcbd20b3c4026 |
| 353 | 4226 | 1 | 10011 | 4 | 0.36008665 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 53219aa039b1951c65e841bb2bc13cae0cceacb36fccdcc2fdd4f86070f4ae91 |
| 354 | 4238 | 1 | 10011 | 4 | 0.36008659 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | b58fc7d49e62f68dc5733062aebec37656e7687563c93ebd8b1ba19be2be992e |
| 355 | 4250 | 1 | 10011 | 4 | 0.36008656 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | f2f6cbfb3fb87ed54f78781d0a905e6876b1cc025609e186ff8fa5c9b583e09e |
| 356 | 4262 | 1 | 10011 | 4 | 0.360086501 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | bbb7ea3670b09fb8045ae0fa348caaadbd1f860a308a725c4e6707526b0d3984 |
| 357 | 4274 | 1 | 10011 | 4 | 0.360086471 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 7bddf30c1d9790f51b298dbc89b20bad4ca531579d711684ae9019e92cbea85e |
| 358 | 4286 | 1 | 10011 | 4 | 0.360086411 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | eeff81adb65d55240653c92a831d5b8b49ee6a0f3587edb5f4213bf2f7b23f3c |
| 359 | 4298 | 1 | 10011 | 4 | 0.360086352 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | bd3ebc6a6d3d4b40074a204625e42dd5c3c813cfa10a8bc94b252d0f04bc2efc |
| 360 | 4310 | 1 | 10011 | 4 | 0.360086292 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | fc257cfaee0885ad7b669ea53d1b639be1f9771834a15cfefd9bda69e2500768 |
| 361 | 4322 | 1 | 10011 | 4 | 0.360086262 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | a98ad470dcb28864bc307db17e7cdbee98ec950052c7cd017a992213b0c87507 |
| 362 | 4334 | 1 | 10011 | 4 | 0.360086232 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 11bc5aed0edcc5809543e0c16b9045ce24832405f7c657db7bcbd439ab1857e6 |
| 363 | 4346 | 1 | 10011 | 4 | 0.360086203 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | d064fe0dabad58e9a6168e9f7bd2a6d7679d76182fb43fc3a3abb56ab34093e6 |
| 364 | 4358 | 1 | 10011 | 4 | 0.360086143 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 897061a35d3174643ff06d98e88e90924856fdff8872fc62025b0f1caaa4f8d8 |
| 365 | 4370 | 1 | 10011 | 4 | 0.360086113 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 2d03e201e4920673fe582c1ea5c8d22634ca9b6df7a3392a3b72e78d91ff9e2c |
| 366 | 4382 | 1 | 10011 | 4 | 0.360086083 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 1fd0e5bc674c7b44d42e944325f1e5ea0a01f0964198ef95b8a01dd01372660d |
| 367 | 4394 | 1 | 10011 | 4 | 0.360086054 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 09611841b9da62557056e413bedc16978551b238c5cf1025a695c8b90fa4a085 |
| 368 | 4406 | 1 | 10011 | 4 | 0.360086024 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 0d477668459ea81c26ad211190d06ed0b405f1055835ed676a21826a8c8653ce |
| 369 | 4418 | 1 | 10011 | 4 | 0.360085964 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | df9584b5ae2acdb7fec35fc46ea42abbf0079e29c6657c724fffe0dc6441a133 |
| 370 | 4430 | 1 | 10011 | 4 | 0.360085934 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 5d08f1bb95eb10a7278277267d67067de9d1235324f48cd858bccaec7956833b |
| 371 | 4442 | 1 | 10011 | 4 | 0.360085875 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 71ade2c560494ea54be9852be913234fa8b8492b66651945324b421710172c0a |
| 372 | 4454 | 1 | 10011 | 4 | 0.360085845 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 40e42cd12a737391af7f6c0ca3bffe292ca465f54c71b9b7219a25f62c7c0f20 |
| 373 | 4466 | 1 | 10011 | 4 | 0.360085815 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 9f8a4218b8fbb57c47a0bc0541290c7a9425f6d4a636c176977d2e35d4d0b892 |
| 374 | 4478 | 1 | 10011 | 4 | 0.360085785 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | d5869419cea4dbb16972b85403668c1e92d61c55ae578fd708dfe70617862a0a |
| 375 | 4490 | 1 | 10011 | 4 | 0.360085756 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 62945f8f843f3c3e81835259dd4d38db7fd94ac2f16c0dcfd900d238376abda8 |
| 376 | 4502 | 1 | 10011 | 4 | 0.360085696 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 0001b1bb1dfb7bf76faf8e7db0bd9467388178a2b3bbea3d65027326bb9fd3c2 |
| 377 | 4514 | 1 | 10011 | 4 | 0.360085636 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | fe10695e67d57b254720b7ef1eef8610e07267e31e099903e7441ebf530da778 |
| 378 | 4526 | 1 | 10011 | 4 | 0.360085636 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | cbbb418cff0f5229987fe776a3bfa2b3cbb7e3430a9af3af036d240b6581493a |
| 379 | 4538 | 1 | 10011 | 4 | 0.360085577 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 01de53fde13b9a5ad3065114009174609d31ef52c85c68031b6cd563163ea608 |
| 380 | 4550 | 1 | 10011 | 4 | 0.360085487 | PROPOSAL_NO_CLAIM | -1 | - | 0140 | -1,0,-1,-1 | 794a7c5de65838cb9e1b5f535c04f910c0306fe54be8f1927b53ab54962b7f7e |
| 381 | 4562 | 0 | 10001 | 0 | 0.500495791 | NEW_CLAIM_SELECTED | 0 | 1 | 0440 | -1,-1,-1,-1 | fef72fc6577dcae6af3d68bd3d76c77ae5091696a3d8e21beced50c8d9b064d0 |
| 381 | 4562 | 1 | 10011 | 4 | 0.343917489 | PROPOSAL_NO_CLAIM | -1 | - | 0440 | -1,-1,-1,-1 | fef72fc6577dcae6af3d68bd3d76c77ae5091696a3d8e21beced50c8d9b064d0 |
| 382 | 4574 | 1 | 00011 | 4 | 0.524760723 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f8a72ca9676474362ebf438120498c90c692b540388fe03095efd434261823a6 |
| 383 | 4586 | 1 | 00011 | 4 | 0.524760246 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 78d4124749322fc98f81c923f00e4656f8fd53f1a9a9b001a736f07ffb499efb |
| 384 | 4598 | 1 | 00011 | 4 | 0.52475971 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6ed8de9680ec37097db043a8cee755cbeae796a33121c177d717a64976f826b2 |
| 385 | 4610 | 1 | 00011 | 4 | 0.524759173 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a12c2d1ae0eef4039bc364643d6bab332946fcaf4b93e6a153a41a8b03ac2f51 |
| 386 | 4622 | 1 | 00011 | 4 | 0.524758697 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 60d34dee02a86f29635e46a0f2d3cd8c69b4e62c862331dbbb645fcfc5321e0a |
| 387 | 4634 | 1 | 00011 | 4 | 0.524758101 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b042acb6b6f20836a5dfcd2cc35d7332bfed87597e7e167c4ed2ae669d499f11 |
| 388 | 4646 | 1 | 00011 | 4 | 0.524757564 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 56f3a85f59977d03a6c1478103ca34f0afa17074f339c905183f25234512c88d |
| 389 | 4658 | 1 | 00011 | 4 | 0.524757028 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 781b65428d79c543366674239cecb83a6a4b701655474df790da88860c0d1615 |
| 390 | 4670 | 1 | 00011 | 4 | 0.524756432 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 55c1d140203356e6b7243d73deb06ac430dc053b356b00cd88f4baf46ef7bc75 |
| 391 | 4682 | 1 | 00011 | 4 | 0.524755836 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c232950c6fc59bcf9d06d0a0a1c3969554e24e6215921f25236e83096e514a82 |
| 392 | 4694 | 1 | 00011 | 4 | 0.52475518 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3c2c668cfd3894a9ce1c1212042e897c795133821384515f1b31312130f1f0d5 |
| 393 | 4706 | 1 | 00011 | 4 | 0.524754465 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 50055ea4bec1aa620574ba14f3ed8c7f2c41c3e2f563c42dd19c182d2fa76ec1 |
| 394 | 4718 | 1 | 00011 | 4 | 0.524753809 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 14b31c6b64bb49d4cd63ea6993d8e9a91308035ae9ae1cc38e7548d627422649 |
| 395 | 4730 | 1 | 00011 | 4 | 0.524753034 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 874438b35456dcf8de652f28320047c32970d9133aceb73e6169387f00b2ddfd |
| 396 | 4742 | 1 | 00011 | 4 | 0.524752259 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 64c4f26f782232efc39e7a05919efdd786eba7212f34e924744e95b6e6351431 |
| 397 | 4754 | 1 | 00011 | 4 | 0.524751425 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1c4c030905e60a7d3e21659b4ab589b3454a2b231fd79ccca62ab55b6409b8de |
| 398 | 4766 | 1 | 00011 | 4 | 0.52475059 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 54e9c1dead9edd7ba594db43742e845e483f23112f1a25a0a5582e5ea9a09b6b |
| 399 | 4778 | 1 | 00011 | 4 | 0.524749696 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b92f3965518ba0d072e126edb2abd9265aadba6b409146ceee1675c4073ad949 |
| 400 | 4790 | 1 | 00011 | 4 | 0.524748743 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a02a1d33c3b866cb5a9e5018395d57d5c179bf944abf9a6cd9a06a74283c8aec |
| 401 | 4802 | 1 | 00011 | 4 | 0.524747789 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a3b33f3eef40b9e9b1ebfe11f481a91237d2fd255787ac592400e95e0f3e6aac |
| 402 | 4814 | 1 | 00011 | 4 | 0.524746776 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f945a36fa47a0af38a6e27834e333e86c1dfc86ac7524b5f3864bdb00243d556 |
| 403 | 4826 | 1 | 00011 | 4 | 0.524745643 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e3db546367d1d3d760d65d42bc930b6212c52e6af2404234ef04951c685986ed |
| 404 | 4838 | 1 | 00011 | 4 | 0.524744511 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f6dc0207f1ef3c51e07e5d3f0b60c44c4f5a0fd083bb06fd4f6afca479c03013 |
| 405 | 4850 | 1 | 00011 | 4 | 0.524743319 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f8a92eccb13fcf32f5e9497071f0d9679b3c0dea0e9a5c52b76540d60ab909a1 |
| 406 | 4862 | 1 | 00011 | 4 | 0.524742067 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | aa73f354b597054a43ded93a487447662c7306ae1fb2e09dbeeb9e1fc60ddab5 |
| 407 | 4874 | 1 | 00011 | 4 | 0.524740815 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 495c68f1bd89c0d7c00f035ce50b12c1281643bd27ceeaf31943e86cb3366668 |
| 408 | 4886 | 1 | 00011 | 4 | 0.524739385 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 5b28d3aaedaf64806cba911368bb30b9ccdd760e5f9b07fbdf46fcc2b93744fa |
| 409 | 4898 | 1 | 00011 | 4 | 0.524738014 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 31383d58219494a7e20187b965e87068c35aaca1e8743ee356b958432da68715 |
| 410 | 4910 | 1 | 00011 | 4 | 0.524736524 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d17a8096a1317949302bb242d7b5c3a41ea0a8c948b173a6f56941046db28c76 |
| 411 | 4922 | 1 | 00011 | 4 | 0.524734914 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3a6d3b20962317e878a099c5b69443e4071488438ebb495028ba7bbfdd32bba5 |
| 412 | 4934 | 1 | 00011 | 4 | 0.524733305 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 8cf07afc3115a91ff59feb993484801dc52a0d7c374a6bece722cb7048b9ac54 |
| 413 | 4946 | 1 | 00011 | 4 | 0.524731636 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ef4f3ab05298ec715eea72a49d63a25523a52f35ac6d430427ad8b2a23fc6dd6 |
| 414 | 4958 | 1 | 00011 | 4 | 0.524729908 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f6e896ab0ca8c4599eb308e8bc612233addf2d18fd8c666bcfc46881b2cd391d |
| 415 | 4970 | 1 | 00011 | 4 | 0.52472806 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d3af1b37403b581f4dda8567578cc4537200dda09cd6581cf87c1ce93a1126e8 |
| 416 | 4982 | 1 | 00011 | 4 | 0.524726152 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a8dc3f87240c85d6c16a5fc454624fb7fef400c50a78433599baf6e8a48ab784 |
| 417 | 4994 | 1 | 00011 | 4 | 0.524724185 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d814fb1e5a7de0b1f228837cbc17e9934f28de64b07d5ab9af004b3f2429863e |
| 418 | 5006 | 1 | 00011 | 4 | 0.524722159 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d94c35da513c462c25a0a079fc7a51b056e5175fb13e28cd1201e9996de5ce09 |
| 419 | 5018 | 1 | 00011 | 4 | 0.524720013 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | dce0f8d3fb07e31a9a177de2ba57a7dd8e7cecdf1c119683e39befd8c10332b2 |
| 420 | 5030 | 1 | 00011 | 4 | 0.524717867 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e62ff17e1a6cfdc1432b2c7014820f18bfe80f87e735420f99d77792c4f1f10b |
| 421 | 5042 | 1 | 00011 | 4 | 0.524715602 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 4218e822967d6782a3439decd8bc871fbf06402a563d2891b52c576062463ee2 |
| 422 | 5054 | 1 | 00011 | 4 | 0.524713218 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3967361476fbe79abc0c2bc61fce72ac93ecb7148ed7cdef83186817ec68b05d |
| 423 | 5066 | 1 | 00011 | 4 | 0.524710774 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 8385ed11b183600c4e7dbb6f837614aca8d78743200043bd21af0eeb07f4be98 |
| 424 | 5078 | 1 | 00011 | 4 | 0.524708271 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b69ca6f9cd685677149c74d215c7c892cf9324d61b088da4de2aa954a94df1f6 |
| 425 | 5090 | 1 | 00011 | 4 | 0.524705648 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 9344139b4814b4f5772010d9689a304d515a75c964fbf81f558a92694833312b |
| 426 | 5102 | 1 | 00011 | 4 | 0.524703026 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a290f95886c5b8b5babae4a7c3b1c10e4051fe0a49298b27499d499531fb31d4 |
| 427 | 5114 | 1 | 00011 | 4 | 0.524700344 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a77d7276096009ffdc51093f4b9a8910009b570562a94d877b1cddad033c699f |
| 428 | 5126 | 1 | 00011 | 4 | 0.524697542 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 673924c2188c92a0b27e75544f937ad29da18ae79a2728b99263ec05f45e2fea |
| 429 | 5138 | 1 | 00011 | 4 | 0.524694622 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a70b4af1869040dab47b8e22a0b4408a62568b71e10404cff384748b47e291e3 |
| 430 | 5150 | 1 | 00011 | 4 | 0.524691701 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ef73eb155ed46fd90a3e713a05761b3682d676d2a4f970ef6c45bc5782bedcda |
| 431 | 5162 | 1 | 00011 | 4 | 0.524688601 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 843d333ce0f1f69d0d771aa4e063d5004f905477712735a89b86336653921170 |
| 432 | 5174 | 1 | 00011 | 4 | 0.524685323 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | aeb7cfbf28189a69eb885a6e68de03b81b25ee621a9b2241aa751b439a5f56a5 |
| 433 | 5186 | 1 | 00011 | 4 | 0.524681985 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 8357404d09228b7c5df8ae62d22f9c9431edf9bd1cda972291ba00b296e1031c |
| 434 | 5198 | 1 | 00011 | 4 | 0.524678588 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7eef5b9822e57ea375eb12a0a87c630bf19354a72e187caf565401a446dc784d |
| 435 | 5210 | 1 | 00011 | 4 | 0.524675071 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 378e8e87e12a7d9d83bab8638bb87df4f81244a6879951941c1c40b93f6d0d18 |
| 436 | 5222 | 1 | 00011 | 4 | 0.524671495 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0a908dee096805defbd6b65babac6c86345372b53d2799abfc5b57e4353b737f |
| 437 | 5234 | 1 | 00011 | 4 | 0.52466774 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0366849d7f2f8f8a0fd7b6f8441ab5ac2b7f01df99441c1e899e8f13f71389c6 |
| 438 | 5246 | 1 | 00011 | 4 | 0.524663568 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f5401c8ef45495db7e9469b93b6e28d2aa2cace41f5fab861c80c2fe0b1e801c |
| 439 | 5258 | 1 | 00011 | 4 | 0.524658859 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 2868a8dca4f0c08fdcc31a5425a6145d54082ccf752e7a38d7e742971921cfaa |
| 440 | 5270 | 1 | 00011 | 4 | 0.524654031 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d0512364c29b7a26dcce1ca2101158869ead5ce8c9efbd74cccd597320cfa1e1 |
| 441 | 5282 | 1 | 00011 | 4 | 0.524649024 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 526bb9877abc895dc714219753719faa180177fca878969c5444ce6e9872a66f |
| 442 | 5294 | 1 | 00011 | 4 | 0.524643958 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 9450d7d4a495e05e4d56a66c89304bcda8ccb7afa3c4bef9edcaa62acf968229 |
| 443 | 5306 | 1 | 00011 | 4 | 0.524638712 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 14967e4edf8d3c44dc996d94d726ca2bcbfb01ecba8ae9d3d56f94476d8dd626 |
| 444 | 5318 | 1 | 00011 | 4 | 0.524633408 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0082a26cd63131bc59d3b0ba4659ddbd03a9a00824e5208fc63819725b59da38 |
| 445 | 5330 | 1 | 00011 | 4 | 0.524627864 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | cef07a6e2a8fbbaef5b393a2cf0c665c06f3a838de2771ddcbbfcb4f670a2220 |
| 446 | 5342 | 1 | 00011 | 4 | 0.524622321 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 57bc3d69209be91e6fa02ed5027152ba045600e087222e6da4ad222fe26553c1 |
| 447 | 5354 | 1 | 00011 | 4 | 0.524616599 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b756b42f9edfa1771bc280e491a0cd34e4e849f332bf389d78add878fe2606b6 |
| 448 | 5366 | 1 | 00011 | 4 | 0.524610698 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f3374ab0071c1f4018bd05a610ab257b6ad0da56922172b9a451fc5b41af95c3 |
| 449 | 5378 | 1 | 00011 | 4 | 0.524604797 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1196864ee2e6e69bc41ebd1a9a0993c351998fbe4482d766ee8979be8ba9ef5a |
| 450 | 5390 | 1 | 00011 | 4 | 0.524598777 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b30c5aa60e421783ac125ba510c830822c58b301b58d7ae718d83af11ed6f2e0 |
| 451 | 5402 | 1 | 00011 | 4 | 0.524592638 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f824a2246ed4011a6bf2bbed5a9cf7f9a8f516f9a9d288e3ecb7aa74879b3f7b |
| 452 | 5414 | 1 | 00011 | 4 | 0.524586439 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 49bf4420851fb21b92e52e58ce75caee81be099104c63e01f977a2e32a739a5d |
| 453 | 5426 | 1 | 00011 | 4 | 0.524580002 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | bcd7c6c983b16c60f716d63857f8f7b892a048c80c41c6e991622ee4f6a446a6 |
| 454 | 5438 | 1 | 00011 | 4 | 0.524573505 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0415ff438b450574b2544f2eedc562c8e8fdf67c600512ff78330f236121b3f1 |
| 455 | 5450 | 1 | 00011 | 4 | 0.524566889 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | dcdd4a6a2ebfa5299cb2008edb984aa5f985bc0d1f02efdb97486fa0f7cf9247 |
| 456 | 5462 | 1 | 00011 | 4 | 0.524560392 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | fbdd45b11704004291a69b34c81e3e1aec90cc433fbe2ffbd1064d2141226617 |
| 457 | 5474 | 1 | 00011 | 4 | 0.524554372 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3e6c36787595bee47faf7a8a8f2a0c32cf697a7ff3205f517fbe976cac5b1c39 |
| 458 | 5486 | 1 | 00011 | 4 | 0.524548233 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 736a7f79218ce06f0ff4fe63719701dcc903438d3941a95c6845913cc44ff442 |
| 459 | 5498 | 1 | 00011 | 4 | 0.524543107 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 5b5884b3f3fded8c1de911e53084acf789425f27f949d4515624afd450696da0 |
| 460 | 5510 | 1 | 00011 | 4 | 0.524538755 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 4926a77dc5b33a8fbea814db8f2b87450877142dff77e64272e157a48cfe6a13 |
| 461 | 5522 | 1 | 00011 | 4 | 0.524534822 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c32bd6972e33a3791bea319544f34cf6aea1ea2fdcb60fbe9f0480c53568b356 |
| 462 | 5534 | 1 | 00011 | 4 | 0.524530768 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e119bab25c75d6cbdd94a735a78d8bf403cc07b8ffb1572ab797e38be5e69a5d |
| 463 | 5546 | 1 | 00011 | 4 | 0.524526715 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f1fd0de2e6f736a1b651f4d2210a7a98646688997fd6360a5b8382c3c7805cfa |
| 464 | 5558 | 1 | 00011 | 4 | 0.524522483 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a35952e4389f0e3401877b9f0b0398c5fdb88b8410f0191b15596efa71818cfc |
| 465 | 5570 | 1 | 00011 | 4 | 0.524518013 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 4dc7ac9a439eccbf443aa01a0593444486de92ca880dcfda61144001afefa45f |
| 466 | 5582 | 1 | 00011 | 4 | 0.524513304 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f3f9832a23aeaa48a1b27a732a36fb7501b44761d48bbb80f178a91bf5ee1578 |
| 467 | 5594 | 1 | 00011 | 4 | 0.524508417 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 345da51a1ee8685c918b7e98fa6e2517c50919dbe7899bd6428e7615b77cfc4f |
| 468 | 5606 | 1 | 00011 | 4 | 0.524502993 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f657c7c83d9ab4ce230fe3c7e7fb69d0d12ec16ea0dd493c666a21beb5294486 |
| 469 | 5618 | 1 | 00011 | 4 | 0.52449739 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | fd44105a00e4d6c9f0da48f06b9eb741d4650f51d83233a85c9ef86ae63b2672 |
| 470 | 5630 | 1 | 00011 | 4 | 0.524491727 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | fe4bfe5a571c043056f6ebfb6456e483b1b450b96cd83cd458bb81ff8bdbd54c |
| 471 | 5642 | 1 | 00011 | 4 | 0.524485886 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3a85c54dab9a35a677fb9762fa75ad0b012b524f75e91bf2e213703d316b02cd |
| 472 | 5654 | 1 | 00011 | 4 | 0.524479985 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6818d8224690a5bd5badc696695176b2967517dcf894db1f339f6f5e7b56192c |
| 473 | 5666 | 1 | 00011 | 4 | 0.524473906 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ea9631e3fc2239626adfe41b565fab64e82e2c20455d6d95ee08e5c8640ce4c3 |
| 474 | 5678 | 1 | 00011 | 4 | 0.524467766 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a64c17c43945c1ce6244b48a4352bd33f37988aac45b0ca13cfd9f5c5e41a53b |
| 475 | 5690 | 1 | 00011 | 4 | 0.524461567 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 5461f85d0d027984bdc9d913edf2660014cdeebb86605d34c5bca59331ea88b0 |
| 476 | 5702 | 1 | 00011 | 4 | 0.52445513 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 655eb0e4f4fbfe5e612785d64082fda78b74be6e7ed01ad3b2574f726f1b38c2 |
| 477 | 5714 | 1 | 00011 | 4 | 0.524448574 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7ef920be5c228b97b2faae510fbb9585ef46a115e159cb63a16019ec813583ed |
| 478 | 5726 | 1 | 00011 | 4 | 0.524441838 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | df8b0d23ee5a55a4e1f52658a89e2c01c61a6315224053ba05b9739a7a792bf7 |
| 479 | 5738 | 1 | 00011 | 4 | 0.524435103 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6435fffe39f5a1102dff2840bfdabfd6f4f34382a5d866f948196076df1b300d |
| 480 | 5750 | 1 | 00011 | 4 | 0.524428189 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7feefee2c83a967e158054f8235ff88e3452eb060fd586fe903aa7a4af2b3707 |
| 481 | 5762 | 1 | 00011 | 4 | 0.524420917 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 61cf19132cbdb0d5b47ad41bb6b5d608af2a847dd36175ca636087e4e90b8754 |
| 482 | 5774 | 1 | 00011 | 4 | 0.524413586 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ffecab8f73260d2c8b279eef061000a9640a709d7c3088863cc800e75f4f65df |
| 483 | 5786 | 1 | 00011 | 4 | 0.524406075 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7ede0b9bd4503df6e4ee30e7e5a03615c38d3e659a6173cba68f6dc28263e38d |
| 484 | 5798 | 1 | 00011 | 4 | 0.524398506 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 863b78b4185eead0f80405da8968bb155265c0ca0ae4445cbc0e7b6541e482c9 |
| 485 | 5810 | 1 | 00011 | 4 | 0.524390042 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 82e4358f403a1196e51ac6d1d8d3aed8056398351a65cb35e355f02694ebb345 |
| 486 | 5822 | 1 | 00011 | 4 | 0.52437824 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 9ca26f19ca1260f7cf0e04eefc872c9d6b324f83aced2d318b1beb1163d48f16 |
| 487 | 5834 | 1 | 00011 | 4 | 0.524366379 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 96978019bf929c8b3ccc0691b500073ec748f864ba04b3bfc12091bdbe4b8d71 |
| 488 | 5846 | 1 | 00011 | 4 | 0.524354339 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 70633038c8ed5fe867d7bd0daab8f7229c4b2876593917750942d9bea8faf49d |
| 489 | 5858 | 1 | 00011 | 4 | 0.524342179 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f073def4c0faca61c552da79d3ee2aa04da3707b1087b153bdc0fd990cc276fc |
| 490 | 5870 | 1 | 00011 | 4 | 0.524329841 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0bc2a59b853382dbd8b036bc21ac61f9d6f10f81da25d1c70703e9af385434aa |
| 491 | 5882 | 1 | 00011 | 4 | 0.524317384 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | bbcdb7d2cf819419e2331989f4572268ca6543a422cc5b3ff1e1280be4352ad9 |
| 492 | 5894 | 1 | 00011 | 4 | 0.524304748 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 13791f5595c5a6022ea05257015daca9b3ef7ce9ef7e9c13c7dd3b2b6422ba98 |
| 493 | 5906 | 1 | 00011 | 4 | 0.524291992 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 8285439067d2093678a6d02840677320a5e66faa8e4d1b650791bb104594c420 |
| 494 | 5918 | 1 | 00011 | 4 | 0.524279058 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b96c0352dca8c6cc497bb6ed71d151ef9c99618da1f20fe737f2a519e278a458 |
| 495 | 5930 | 1 | 00011 | 4 | 0.524266005 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1c6c60b3d4037c0169f8054bd20e050f7885cedb4fdd64a20192a3c8f162713d |
| 496 | 5942 | 1 | 00011 | 4 | 0.524252772 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 54b53e86d893be09bade579b727f270d73827f30949292d979bd893329093537 |
| 497 | 5954 | 1 | 00011 | 4 | 0.524239421 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6415e640d8ec91b8e9f040121582fe6a5d1d0c7a08a3f9e981032930324dbef5 |
| 498 | 5966 | 1 | 00011 | 4 | 0.52422595 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f1d7b20aca264460da3b423ad9d5ff687f70c97655aa5b5c95aeeeae1f53fb61 |
| 499 | 5978 | 1 | 00011 | 4 | 0.52421236 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3f40d8ca0ed9c7bd1174e9932c184932e438d368d938c71d3a640c4bb3aa812e |
| 500 | 5990 | 1 | 00011 | 4 | 0.524198532 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0235a3619b24fb5e791143b53c3d02962b1a883f170876bfb89cd041b7db1734 |
| 501 | 6002 | 1 | 00011 | 4 | 0.524184644 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | af82e2925e342aa102d4ae96d37dd8979921fd7ef51212346339b7aefc564eb8 |
| 502 | 6014 | 1 | 00011 | 4 | 0.524170637 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 01410d9a6ad3dbe9b08bfb30f3d1e32d4c538d9637de6bd332aa5b014e829563 |
| 503 | 6026 | 1 | 00011 | 4 | 0.524156511 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0477b37c711f30b15c275bd28b4c2e5fd703b90aeb63b54c6823ac2b84c98049 |
| 504 | 6038 | 1 | 00011 | 4 | 0.524142206 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a05299da8904a42d80d7f5ba18db58b5a7122254dce0e97785a2b1632c6dc5a9 |
| 505 | 6050 | 1 | 00011 | 4 | 0.524127841 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6f77b0e55fcaa5c3ec8b3d111d40b459c142fd8153a42dcf75854e6ffc75fb99 |
| 506 | 6062 | 1 | 00011 | 4 | 0.524113417 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a41602dc6229b0ead03d161ecbf6da9bcf541c205173c1b9e26bd059e54231d3 |
| 507 | 6074 | 1 | 00011 | 4 | 0.524098992 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 9d6f5c65fa84955b9a189ccfbe50da1cb9011244d3f696c99bd23abc1bdb1bb1 |
| 508 | 6086 | 1 | 00011 | 4 | 0.524084449 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b9064e3f4f111896079e4873f7a1f52419eafd7ab91aff6fef8b0e72acb450d7 |
| 509 | 6098 | 1 | 00011 | 4 | 0.524069786 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0f9d139a6259d505bf17c3bcc8af1a0171603d57627fd5c1f2a2d85370514c78 |
| 510 | 6110 | 1 | 00011 | 4 | 0.524055004 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 8528184240451ff93ee0d10f95b04d5cee5164c7dd867fcd3c38005d8b9c94df |
| 511 | 6122 | 1 | 00011 | 4 | 0.524040043 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7f91d7f005b0e71bcb57c4a24334059c01b8f73adc89aa4954beadd25f10da67 |
| 512 | 6134 | 1 | 00011 | 4 | 0.524025083 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ca6e28bd66d124c2316f1e7ba730b647342a645e1ede3cd4e08d557649631505 |
| 513 | 6146 | 1 | 00011 | 4 | 0.524011075 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6f82864f806c3d255ee691363d39a70e9c80ee88ad4917b792a0ccc58d7458c4 |
| 514 | 6158 | 1 | 00011 | 4 | 0.523997426 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 67ac4355de91d94d2f188ee9bb70ef39f6911dda031c3632056637734084956c |
| 515 | 6170 | 1 | 00011 | 4 | 0.523983657 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6fd1a6a09232f0dc362eedc2793e054222c2f793e1635425bb65f3cd88fb4f7c |
| 516 | 6182 | 1 | 00011 | 4 | 0.523969769 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a0ad2a70507c888089bc7c7729f5f69457096c44cb0d65721216e6fc8d2ae63a |
| 517 | 6194 | 1 | 00011 | 4 | 0.523955703 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1ddf6672801d2b383733c5f64aeb87e736dcdf228c795186ee0d8156ba067efb |
| 518 | 6206 | 1 | 00011 | 4 | 0.523941457 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 284274bea085e1551eee4c127dd87ae26dee143c7b0bcb4e24b4e9d1b18e35c8 |
| 519 | 6218 | 1 | 00011 | 4 | 0.523927033 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 5ce18ca584c60eacbc46d3cf2a18a131372a22945299a20da4ccaf6d61bc3785 |
| 520 | 6230 | 1 | 00011 | 4 | 0.523911655 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | eebc1b7f6f3c922c6dbf2c2186dd7538ab9ad1638b4a2ea25abac5e3303af013 |
| 521 | 6242 | 1 | 00011 | 4 | 0.523896098 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 2a8cb1a02de40ed2242af619452cd6488540b06b234f55705e525a154e23971b |
| 522 | 6254 | 1 | 00011 | 4 | 0.523880541 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6a52bd1afacdc5243e2c08b1dd09e56ca1d9a1e7e47a9843c0caa73284a5d6d5 |
| 523 | 6266 | 1 | 00011 | 4 | 0.523864925 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f26cf371c45af1aa5115fec74e0930830a9454d86e5a6290e5ca2f642346b38f |
| 524 | 6278 | 1 | 00011 | 4 | 0.523848832 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c12e813b0aa08040efbe4b820715a29cad0504b7413078432686eee014a2582c |
| 525 | 6290 | 1 | 00011 | 4 | 0.523832738 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 5ffda3e25c5adb46368c920aa83b67d4264522e15859a74e15549a35d1dc6ada |
| 526 | 6302 | 1 | 00011 | 4 | 0.523816526 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0e54f88b0c04f8a1ffc51744d4d4018ddb17373561f79205ef1c89643ec92c8d |
| 527 | 6314 | 1 | 00011 | 4 | 0.523800194 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 50004db6b4b4ab05be4957bd3531e222b70e23673e5fc09d2fd1a5bb3d549f48 |
| 528 | 6326 | 1 | 00011 | 4 | 0.523783863 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7046356fa03ed157bf40a916c4c6803ad4ebcfef510f781c9f9cbddd48354e6d |
| 529 | 6338 | 1 | 00011 | 4 | 0.523767412 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | bbf7d597a17eb624759bd4d02cc9daf62b7029f5238bd9b2713a4a34c85e8cfd |
| 530 | 6350 | 1 | 00011 | 4 | 0.523750961 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e19d8be44bdb2c7c2e4095915a928a23471210cdde48364f2bee171e8f7c8068 |
| 531 | 6362 | 1 | 00011 | 4 | 0.523734391 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 61963d3386f87c389ff8d391a47f223c6534f445b55a43b26e1b72711d328233 |
| 532 | 6374 | 1 | 00011 | 4 | 0.523717821 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a01e6093956980aae1f116165aed7f421ed2ff96a490a42c2bc7c330a3aca253 |
| 533 | 6386 | 1 | 00011 | 4 | 0.523701131 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | afb2efce741abab7aeeb298169373e2848873e987c65f44531566606e46de80e |
| 534 | 6398 | 1 | 00011 | 4 | 0.523684442 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 719eed2985893ea159c6523e4fa6b4f5a6c1ae1500ed87b5c018e2fad2014e82 |
| 535 | 6410 | 1 | 00011 | 4 | 0.523667753 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c87d0c6258cf27ccc1cef6843da497e3300efcb30f826c4cd4b91a777f8f7ee3 |
| 536 | 6422 | 1 | 00011 | 4 | 0.523651004 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7b73f98b76aa66f3997839282016c9c7df32537edc219fb896b94ff63f6c73fb |
| 537 | 6434 | 1 | 00011 | 4 | 0.523634195 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 88a3e7261baaeeba3f150dc82bef16d5557593644c0fb2c40ce5631172591b32 |
| 538 | 6446 | 1 | 00011 | 4 | 0.523617327 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d9a3370bf965819e864ef813d40e2714389f205123f18dd05a050c98d53ca67b |
| 539 | 6458 | 1 | 00011 | 4 | 0.523600161 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 8cc2da2b3ee54f30676efbe799f3a4a0a7c80c616e228e41592ce4347c6f825c |
| 540 | 6470 | 1 | 00011 | 4 | 0.523583233 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6842f95539c54f54b299125c8f45ddc0d15565d3cab36db6b7868587213aa4f1 |
| 541 | 6482 | 1 | 00011 | 4 | 0.523566306 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 02e3ba3b51126f9f0be3931f18ee48628c839e9186e7e66db4b549d84fb2bf51 |
| 542 | 6494 | 1 | 00011 | 4 | 0.523549438 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | fb3257fa1412e925f7569e2165fa98ae0575cad334751e83b2ef05c4638700de |
| 543 | 6506 | 1 | 00011 | 4 | 0.52353251 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 505c80cb838d5a1d6f68d124a4b43a03a684d360924809c24e9af548350356ee |
| 544 | 6518 | 1 | 00011 | 4 | 0.523515642 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1a994cdab13f8a7058be54a5c30240449afb4b98858411baa9eacba5e4a35184 |
| 545 | 6530 | 1 | 00011 | 4 | 0.523498714 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f09507f9ef71ede0a39f9a1f655ad46ae75f2817ae57776df1fb6dfaf8289958 |
| 546 | 6542 | 1 | 00011 | 4 | 0.523481846 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 93bdabe930415f91ff13a9a7c2ebb430baa7cca0cdeb3a72e4ddad50c6b5f575 |
| 547 | 6554 | 1 | 00011 | 4 | 0.523465037 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3afae4a01b5142b151433250d34294b6bd3efff6b323603e85d8687ac28c5e2f |
| 548 | 6566 | 1 | 00011 | 4 | 0.523448229 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e674ff7778133ac8ae88f0ec97803034a7df8a8e4fd0e3589544fa4078e27400 |
| 549 | 6578 | 1 | 00011 | 4 | 0.52343148 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3a69dcef308596941b8582e709900c7742595e5b75f6dcd5bea4c2d480cc778c |
| 550 | 6590 | 1 | 00011 | 4 | 0.523414731 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 499ae7646194658863cd1f581ed4253f0196f15a939285fdbed929773331a928 |
| 551 | 6602 | 1 | 00011 | 4 | 0.523398042 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 278ecff4cbc69838ec2e4c2411f010329a18dfb578ded84de99ca3be38148386 |
| 552 | 6614 | 1 | 00011 | 4 | 0.523381352 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 09d4f79042e8b80e53dea7b5d8599aa7f7c06ea27c870e8bd6c81d50ceffb5a9 |
| 553 | 6626 | 1 | 00011 | 4 | 0.523364723 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 54e1533981b27d28a7991088d7bd3987873734fa71f335fcbfa34ffbce513dbd |
| 554 | 6638 | 1 | 00011 | 4 | 0.523348212 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a34775c9872da50dbc0a6c5183f8322633fec5a60cc4ac862582753d131730ec |
| 555 | 6650 | 1 | 00011 | 4 | 0.523332357 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 616671d99cc725cd7a91816cf8cde9f891a7f5159e2992a34e81ff5a85d9ed37 |
| 556 | 6662 | 1 | 00011 | 4 | 0.523316383 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | cd2f777aa95cc349512b2ea72d8dc98bf2f8c974f6ec85a760898558a0174fcb |
| 557 | 6674 | 1 | 00011 | 4 | 0.523300588 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 629f2222ecb19d021fb6f3594eb45eddb58b64eefa361b74870ccc6af08cd7ba |
| 558 | 6686 | 1 | 00011 | 4 | 0.523284853 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 61390046cca6dc19a031a2c41cb5154b21366147872127055b392efad516317f |
| 559 | 6698 | 1 | 00011 | 4 | 0.523269117 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 73774bc3013390a0f5d90237fd499914402c6cb96d0ea607388c1c7642c1528a |
| 560 | 6710 | 1 | 00011 | 4 | 0.523254156 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 336a52b3ce7159e0206a267b352636184972068398138eb8b9f16466f909cb0f |
| 561 | 6722 | 1 | 00011 | 4 | 0.523239374 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a1449660880c3ca5e2ec856849155039c347ff45ed498888afe2b4dd5c7ce9bb |
| 562 | 6734 | 1 | 00011 | 4 | 0.523224592 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 014c8b6bf8d806d8121e2b7faed7f30c5b945c01384215255eadf34d4910242e |
| 563 | 6746 | 1 | 00011 | 4 | 0.523209929 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 873e3d717bea746eda5401522ec0ea1cc19f052d9cf8cb01aa3a23e2c3ebf93e |
| 564 | 6758 | 1 | 00011 | 4 | 0.523195684 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 4b9b36e34f61626e1cfd1547964fd9d0a38b8029875807299555ec516f618ee7 |
| 565 | 6770 | 1 | 00011 | 4 | 0.523182392 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 48f4c5fdd25156fec7b367ef42f0a69c1697aade6e9933cb6962b8317f0c5fa6 |
| 566 | 6782 | 1 | 00011 | 4 | 0.523169219 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 92aaa095bf406ad4d6b8d82553cc2bb21d3ea90502da6974362e0ed370fade4d |
| 567 | 6794 | 1 | 00011 | 4 | 0.523156166 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 61ccafdd13771fa0ec623190ad5b407e2e74c8aec4342460b535781c00616634 |
| 568 | 6806 | 1 | 00011 | 4 | 0.523143232 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6450a5eb694eafc8e7a50d71ede48f50b4ac72ea08ee93179a82fc4a01f1d627 |
| 569 | 6818 | 1 | 00011 | 4 | 0.523130357 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 2bf65d62ff1453e85f5e6e2918ef7c6120207df7cd08f7118888778a4855ec56 |
| 570 | 6830 | 1 | 00011 | 4 | 0.523118556 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 34f0e1def2441a93d12aa81669371fe0c4c38459717586fc4898f49a10a15a44 |
| 571 | 6842 | 1 | 00011 | 4 | 0.523107409 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 284e8eb760f40d51ccabdfe6de183ae452320099788add27f1cf0fdbcce6cf6e |
| 572 | 6854 | 1 | 00011 | 4 | 0.523096383 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 40f273bb05f6b5d4bde9fbf6b52c7fde4e0b4feae9742bbfac1c85512c31645b |
| 573 | 6866 | 1 | 00011 | 4 | 0.523085475 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | dc347295bac35943f2673aeeb6c57bf23f793f1e9422a2f20580cf35f258c227 |
| 574 | 6878 | 1 | 00011 | 4 | 0.523074746 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1d01bd7b4d019f7bf066d50dee158529af16b444ea780ea864fdbccd8bec0a07 |
| 575 | 6890 | 1 | 00011 | 4 | 0.523064137 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 028851ae00dabb7fc93144cda27776024a6f779b4f2c2010175ec4303e88accf |
| 576 | 6902 | 1 | 00011 | 4 | 0.52305299 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | eb476f22cd339f32326b0bbad3bc0612d3c48600a0e698745ad06eb63ab24518 |
| 577 | 6914 | 1 | 00011 | 4 | 0.523041904 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b889942176aa4353dc1401884ddbcacb8194b4eb8167d00de4a3d1c5ed0cfc5c |
| 578 | 6926 | 1 | 00011 | 4 | 0.523030877 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 57cc8c2fda287f67b5e3becc4dfb1b98e2768d093bf97b2407480babfe37048e |
| 579 | 6938 | 1 | 00011 | 4 | 0.523020089 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f6c138ea2ae1131ec8eb814885ae1b2bc7daa015a93d49b053ad46179c4d40cd |
| 580 | 6950 | 1 | 00011 | 4 | 0.5230093 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 44b004efafc96b520925924d961f19d85db2af1751f8750df8ee1799f8cfb895 |
| 581 | 6962 | 1 | 00011 | 4 | 0.522998691 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 000d3c1190f283d91f5749cd9eda096a6edd137d5bd100ae4cd962e09ed0dec5 |
| 582 | 6974 | 1 | 00011 | 4 | 0.52298826 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7198fd9ce8e3926d6d3e3309c4727fd1a24b11f7e344d51a4129ebe8f946999e |
| 583 | 6986 | 1 | 00011 | 4 | 0.522978008 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 432c6a3b129e9d5964ddef41d074eacbfe048b8885ee5eb791a111dbbd6e29b7 |
| 584 | 6998 | 1 | 00011 | 4 | 0.522967875 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | fc53d1e645fef4d0e0100a906eda17c3870be028233165299fda242a069f68e3 |
| 585 | 7010 | 1 | 00011 | 4 | 0.522957981 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 58829af48843bba4ad87df44a5d705691cca774b6755a9b12acdaecd6e719494 |
| 586 | 7022 | 1 | 00011 | 4 | 0.522948265 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 35e622ce80f0408c50ae4f99432dad339a80522389bf925a2bf9f33b1640b9e3 |
| 587 | 7034 | 1 | 00011 | 4 | 0.522938669 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6cdbebd4220760023277550b83d1ed8002bce4dcaf475d0671661128ee27cfaf |
| 588 | 7046 | 1 | 00011 | 4 | 0.522929311 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e5fdcbe38b3b3908f637f69940ad2369a8988775d17d7a62b17e374310b5dd85 |
| 589 | 7058 | 1 | 00011 | 4 | 0.522920132 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7305fe68553cd08bcae51f549c3ad82f1ef2057fb97559540ae5dee41b4ca048 |
| 590 | 7070 | 1 | 00011 | 4 | 0.522911131 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 835f6672ac00b1539e9cc2e4738eb6f9548d40fb97394cb2e4ec2f7cd450ddf9 |
| 591 | 7082 | 1 | 00011 | 4 | 0.52290231 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 57165ac6ca89a4b64ac81afb18891bbd922911a8df34d07070352a21599fe784 |
| 592 | 7094 | 1 | 00011 | 4 | 0.522893667 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 12ed5e9614a9a62416e0ad69b838069eb4594da141d1cb0f50d34b7028ae77cd |
| 593 | 7106 | 1 | 00011 | 4 | 0.522885203 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0a6f325109ab9333f14a0a360607f54452ce79f7ce0b8032fcff9556a95b2bc5 |
| 594 | 7118 | 1 | 00011 | 4 | 0.522876978 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3bcb563868bb070b0e59652edb1b177917ec08573524e5cd4865165b38587514 |
| 595 | 7130 | 1 | 00011 | 4 | 0.522868931 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7ab027c714ac7934a299bd33406cc4e6d6581becd35d02a9613c8caa186038d4 |
| 596 | 7142 | 1 | 00011 | 4 | 0.522861063 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 24de08628ef0006d44f2e5a83fda2391115017e7fd0997bb76ee5a8782206913 |
| 597 | 7154 | 1 | 00011 | 4 | 0.522853374 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 2fdef2690f09b88ce548c8c22ce85d574224a668ad70038285e2a4dfed38e734 |
| 598 | 7166 | 1 | 00011 | 4 | 0.522845864 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 59067aed028075ab89b10a398da77e6af7dfda4547d1295f80afc8af2acb5296 |
| 599 | 7178 | 1 | 00011 | 4 | 0.522838533 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3a2c8fbf37719e1d9f28dc951322746b6ccd7d55afa848f139c71e1716734647 |
| 600 | 7190 | 1 | 00011 | 4 | 0.52283138 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e4eeec0843e06e1e45f55598eb8c29bebb67518968886357861c424ed99138ce |
| 601 | 7202 | 1 | 00011 | 4 | 0.522824466 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e5bcd2791bc4063bc8a194a4de2006782adf2200ff5ad440d895bd6ab8b97747 |
| 602 | 7214 | 1 | 00011 | 4 | 0.522817731 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 96a229782465ab82fc3dd941ec0b20d8bdd3170c946a9780652d6540fc85d454 |
| 603 | 7226 | 1 | 00011 | 4 | 0.5228104 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 340930028581c94078eacad034a518095c3d0453af1b5b22dc08856dd14d7c93 |
| 604 | 7238 | 1 | 00011 | 4 | 0.522802413 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 216006a644bfe870bade174a9478d741a2a073398f8fa7dc57ffa1215eae3b93 |
| 605 | 7250 | 1 | 00011 | 4 | 0.522794545 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 823198e40509c0f16af1f461d697496b88e11179f8560311811b8992648d1092 |
| 606 | 7262 | 1 | 00011 | 4 | 0.522786975 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 30c19ab058759b7b7d067e8fccf078efb0947a8c3c53e5e2bae47a52fece4bca |
| 607 | 7274 | 1 | 00011 | 4 | 0.522779644 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 4842c09b6b0e113ae80610d51bc2871815866ed19a2515daacb88ed9f6011c54 |
| 608 | 7286 | 1 | 00011 | 4 | 0.522772491 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ed5f9417092551803f619a901b2a622ff96b34425c1f8b354888b4b57058d7ae |
| 609 | 7298 | 1 | 00011 | 4 | 0.522765517 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b109e7c15674b7fc5dc4dbd70d8133b6a0d38cd9179bef5f3ec1525ad7ee1bf9 |
| 610 | 7310 | 1 | 00011 | 4 | 0.522758842 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0764a4de94ab95b6827a2d5ba7cfcecda1ebe29b63e59dd7f8744faf9f485c50 |
| 611 | 7322 | 1 | 00011 | 4 | 0.522752345 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 5ad09634ef22c0eb53ccb51639b217741055457bc9ad1879bc8f3c0f978a64a2 |
| 612 | 7334 | 1 | 00011 | 4 | 0.522746027 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 07074b13f2f477d600610d86f1e469fc7be0247008851e378b2aa8fdcbe450cc |
| 613 | 7346 | 1 | 00011 | 4 | 0.522739887 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | bca81e2333574343cea300544c8972a9efeaae9e1d422d8c45947355e9446025 |
| 614 | 7358 | 1 | 00011 | 4 | 0.522733927 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d28a32e756f167e0772a7144f6973afaf5c81b95d72eb49d57c10f9f8a58e2a7 |
| 615 | 7370 | 1 | 00011 | 4 | 0.522728205 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c4be71b4993b9dc7b789ebd92b1e98cc85aa13afb78e317228259fefb7cf710b |
| 616 | 7382 | 1 | 00011 | 4 | 0.522722602 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 05fcd2a10a738d19a0e835e95ddb331f5d2bc988bca09c9649cefe149f0f7f39 |
| 617 | 7394 | 1 | 00011 | 4 | 0.522717237 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6cd8d6e8612d24ed9b11be1203f68d2fb6f6032fab6945285970c8d90a8665bb |
| 618 | 7406 | 1 | 00011 | 4 | 0.522712052 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | cef0cc1c7efb0c139bb0dbcfb26d08c5fdf1ad2d6e64dfdb8e6a551d67ffdb08 |
| 619 | 7418 | 1 | 00011 | 4 | 0.522706926 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c98c1fcfc78c1849e32903336ff3f322192b470148d2f95ad97c875e17bff94b |
| 620 | 7430 | 1 | 00011 | 4 | 0.522701859 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1150c9af5c88e2ce061a208c5be233cacaf865336a5fc9259734193b91726bef |
| 621 | 7442 | 1 | 00011 | 4 | 0.522696972 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3282718c84e67b93d43af75e97f8bc23c7e012502e517cc99513aaedfce21a77 |
| 622 | 7454 | 1 | 00011 | 4 | 0.522692204 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 402e8394a1b26ed3c18359066533ce2cc1274d0db2780854952284c322266c98 |
| 623 | 7466 | 1 | 00011 | 4 | 0.522687674 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 677c97ef2ff3f0a7c4bae890b411b0b7e8777ce505c7a59a44a7b0e446cb92b3 |
| 624 | 7478 | 1 | 00011 | 4 | 0.522683322 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 932c41340fedd502d9881e5b5af0ee9ec969aeb23bcb696e450eb7e852987dd3 |
| 625 | 7490 | 1 | 00011 | 4 | 0.52267915 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f7a2fbf168b80812c0a26addb75daf9614ec8cc4ece938659d7e168426dc5562 |
| 626 | 7502 | 1 | 00011 | 4 | 0.522675097 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d9b4af6bde91bcb43c81f8ad28ca60179b1253d7dcd6dc0663ef9dcd0ec1579d |
| 627 | 7514 | 1 | 00011 | 4 | 0.522671223 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7599cccb2484cf5e4b5cb61bbb70ed8a169fd186c811fb82a615a92dfed100f8 |
| 628 | 7526 | 1 | 00011 | 4 | 0.522667527 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 718f16618687ac21e0d79919e01d402543def537ae9d1b20e571805a587bad98 |
| 629 | 7538 | 1 | 00011 | 4 | 0.522664011 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 8e0a733fab87c8d55033cd97cba3dfda3b003d9c4bddd94068f1ce8931c453af |
| 630 | 7550 | 1 | 00011 | 4 | 0.522660613 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | cb5f716a9d89169e0021fee8de8c40cfafaf1dcd9cde66c4a4a6d99aba751970 |
| 631 | 7562 | 1 | 00011 | 4 | 0.522657394 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 16f71283b9a4bf84ad104973a41d7af5464944aa43233df95e395667c00e10f9 |
| 632 | 7574 | 1 | 00011 | 4 | 0.522654295 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | bffd0136a5396228220d42033ed4d9d69f280fbe9afbf45d3fee6517b83780fb |
| 633 | 7586 | 1 | 00011 | 4 | 0.522651315 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 2551f8e5db0886078c94ee386860b1f34320f217b46e1a91fefacc3aea3cfec0 |
| 634 | 7598 | 1 | 00011 | 4 | 0.522648335 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 55eb86628f2fc0f0ca7e462ea9ccb8d3e9d6ae747de08ea7ca5f5fddbf6ad57a |
| 635 | 7610 | 1 | 00011 | 4 | 0.522645533 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 16b0faa468a07d28874a75fa585d098574e31af352bc1e5ea1654f4f74f08692 |
| 636 | 7622 | 1 | 00011 | 4 | 0.52264291 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 9cea22b934321605c9e4bd428f0678a5f3f1717e1fd4d0c70983e0be20448e07 |
| 637 | 7634 | 1 | 00011 | 4 | 0.522640467 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 064a3e84bd97acf6decd41361598f1954b7a5d5787915597842e935773df5cd1 |
| 638 | 7646 | 1 | 00011 | 4 | 0.522638083 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6e70bed92e672112739f140ecec7b609dad71e1361a7dfed45c9999ac3386954 |
| 639 | 7658 | 1 | 00011 | 4 | 0.522635877 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 9bad0c60b4c67461d6ad5c55aaeeee357e9433fd3648eb244b335cb078a5698a |
| 640 | 7670 | 1 | 00011 | 4 | 0.522633851 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | bd3c4c0cd2bae8da2e7e862c26049db1f6f7ecec9aee54ec556bacfa9373b859 |
| 641 | 7682 | 1 | 00011 | 4 | 0.522632182 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 056724f2b3d84011de62451dde417aa600a9e1055491777c095580fdbfc20549 |
| 642 | 7694 | 1 | 00011 | 4 | 0.522630572 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ae8f83e9111b7f9f923729fbe7f1215482c36c42f10c960136de273162e53143 |
| 643 | 7706 | 1 | 00011 | 4 | 0.522629082 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ef295ecd36f1418d4aa8e1a5e5d2e93c73baf3968fd85030c9ac9e6d9560d66a |
| 644 | 7718 | 1 | 00011 | 4 | 0.522627771 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6a5aad01828289f0da933d6ca733f0d2505f20c85cc054ef26fba34d295d115f |
| 645 | 7730 | 1 | 00011 | 4 | 0.52262646 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3c0f4c63b0b195f23bfe85a645d1c189f343563b12bfd934a32c2b3f80511750 |
| 646 | 7742 | 1 | 00011 | 4 | 0.522625327 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 47117f54398ac017939d52c14279bd2e0c9b66e6d97d235f3b5047908a9e8777 |
| 647 | 7754 | 1 | 00011 | 4 | 0.522624314 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 99b868282b77ab9fecadb71477181a2ec96c9bedf8c0dd9daa3f4cfa9f4c6aaa |
| 648 | 7766 | 1 | 00011 | 4 | 0.522623301 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | aef16118c7d70a1debd4e09da704631a3794c6304b357580bb40bc1009a361be |
| 649 | 7778 | 1 | 00011 | 4 | 0.522622466 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e281dabec1f66166cc779da9c83f2c44e58428d5beb0be2daa9bc9fce378ef55 |
| 650 | 7790 | 1 | 00011 | 4 | 0.522621632 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c1dea041fcb77e14c63201cb50439bc55c4fb1c870aaf944cd015aad8435369b |
| 651 | 7802 | 1 | 00011 | 4 | 0.522620976 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 04544479acc483d575a75cf0a42095cf81625fa2631a85aa8b10e76f3463a18d |
| 652 | 7814 | 1 | 00011 | 4 | 0.52262044 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b676b40f2f24c44035f056210a63bb7c29e83a1786a3376c0c91ed91cc39795e |
| 653 | 7826 | 1 | 00011 | 4 | 0.522619903 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6f12cefbf7617ef12bab8fcf5801364eda11c0afd914c76474b0ec1a79e86b3b |
| 654 | 7838 | 1 | 00011 | 4 | 0.522619486 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d547710952bb90a850bd4e50c59cafd952ad5a006f565543277c5919a6ed1584 |
| 655 | 7850 | 1 | 00011 | 4 | 0.522619069 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 529e1578cb51c16fb5074b3999ae3528023fcccdb97c3bad89082202c305665e |
| 656 | 7862 | 1 | 00011 | 4 | 0.522618771 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | aa8fd7ae0f073f2542def431bd8de200b573b20aef4ecb5b63bc4c4cfd6dba22 |
| 657 | 7874 | 1 | 00011 | 4 | 0.522618473 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 991fddb95eff7ab6e920ef125845036265bd3bcc39cd67e933fbc2f9566419cc |
| 658 | 7886 | 1 | 00011 | 4 | 0.522618234 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 748a6788a6ac6ef0198d87c4860f68d8ac4cc9b87de6a4c46893ee43564cc2c0 |
| 659 | 7898 | 1 | 00011 | 4 | 0.522618055 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6b2b58e667c873ad49d5c5c2c885a484f50645b2c051e1b3aa340dbac31960fa |
| 660 | 7910 | 1 | 00011 | 4 | 0.522617936 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 48eb8cb3221ebf7f16321aa0b4876f62a5e61b44a22ca169ce7e484602864c24 |
| 661 | 7922 | 1 | 00011 | 4 | 0.522617817 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 4373d11d094c0d8948f4d5a8896f15194a298877901d66219f1ebeb5f5d153ab |
| 662 | 7934 | 1 | 00011 | 4 | 0.522617757 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 512fcd9e05812f860aae5e4ef60d6c526f7f518462afe5e8b44539abeaca1be6 |
| 663 | 7946 | 1 | 00011 | 4 | 0.522617698 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 66f8818ce3b4d50e0649deba586582d5b81992ac34154ef7434fbc97ba23cc2f |
| 664 | 7958 | 1 | 00011 | 4 | 0.522617579 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | cda0fcc0c8ad58be066e9099c7fd05bd20455857b647f403c128d70d5702067d |
| 665 | 7970 | 1 | 00011 | 4 | 0.522617579 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c07dfd4522fa17a7f10f111de9019d1f702fdbf6339d2f421d27a33fe9b1a60b |
| 666 | 7982 | 1 | 00011 | 4 | 0.522617519 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1bdd8fdb5f79b7740c85157f80006514fdc36a562c508a2693c00bd936aa6f41 |
| 667 | 7994 | 1 | 00011 | 4 | 0.522617459 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7c525b7b04066911eb2a553e813945c2580d9721fd32220859abd77c3934b56c |
| 668 | 8006 | 1 | 00011 | 4 | 0.522617459 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 74acd2655c08686bd09f0cf913e74c90493027fec2ed6d3c51abca841316617c |
| 669 | 8018 | 1 | 00011 | 4 | 0.5226174 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 72914ba77c7503ee5efa3d2149f648eb294b960d7934d9ab09a7585ac5f3960e |
| 670 | 8030 | 1 | 00011 | 4 | 0.52261734 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 99781ddeecd1bc47926753b933e3ff4c4f1c631c23e4503fddbd0576f8598d49 |
| 671 | 8042 | 1 | 00011 | 4 | 0.52261728 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 546e5086e1cc075f0585ca45c6958519e0407051901df255427fcd64a0602b3b |
| 672 | 8054 | 1 | 00011 | 4 | 0.52261728 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d96cbbb405d1eb84c09a59f54c806962cb006e6940a08ff710a0acc1b98f3d59 |
| 673 | 8066 | 1 | 00011 | 4 | 0.522617221 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7f1a7d33829b25cb532859148900000ba255961cc03ca893addbf1057a15e0f1 |
| 674 | 8078 | 1 | 00011 | 4 | 0.522617161 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6f11b45b0c2664a71e4de918a674a396521a56182f49e1a89c9a92247c2e5fe3 |
| 675 | 8090 | 1 | 00011 | 4 | 0.522617102 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ddee530f7cc7d8266fecdb45bc767436ab81b2cdf828d3fc0cc9e46091d56e68 |
| 676 | 8102 | 1 | 00011 | 4 | 0.522617102 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 61b834d5ab56c02a1139af55a48a2766794c37bb9f07d7509dcbfef3c0690dc6 |
| 677 | 8114 | 1 | 00011 | 4 | 0.522617042 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 05f04afa54ebf65d427a409bf6c93fbc983cff5f4745ac2c928d041e76fb2a55 |
| 678 | 8126 | 1 | 00011 | 4 | 0.522617042 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ca801c28a4cef2c0971e34f50f1980f3f66d8524586b6b962bc20ce37a066c8a |
| 679 | 8138 | 1 | 00011 | 4 | 0.522617042 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | bc3a1759e597b8e2d4d4ae2d23963f60479a1a7c0d402917fc4b8c175c0a8397 |
| 680 | 8150 | 1 | 00011 | 4 | 0.522617042 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 4fa8102e662eced61aba7d41e3fafc71027fdb022675d568094c7d8cba3c12ba |
| 681 | 8162 | 1 | 00011 | 4 | 0.522616982 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 5081f8bfc5348b75c182bd3065fbf1930adba3243b82a3809e3938ddd2cb7124 |
| 682 | 8174 | 1 | 00011 | 4 | 0.522616982 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | fbb194f7d51906480d0dc597f4ee907fa65a0fb961c80ac8cc6e31d5389ba70e |
| 683 | 8186 | 1 | 00011 | 4 | 0.522617042 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | fa8726d8039d7c9bf69738d3936bf39a0ccc989b547e0bf851ca1a1d0316dbdf |
| 684 | 8198 | 1 | 00011 | 4 | 0.522617042 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6b8c22ee4d50ad45b3b7ec7857b15113126db84bfb995f23617a2f2846aef213 |
| 685 | 8210 | 1 | 00011 | 4 | 0.522617102 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0f7ae7ab5e5325de8596b3a377249d914589ed085511fd63953f5ecaae10dd98 |
| 686 | 8222 | 1 | 00011 | 4 | 0.522617102 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 505bc4976c01f028c8b51d6331191afdf9f87240472800f75174904d7a3ee8b8 |
| 687 | 8234 | 1 | 00011 | 4 | 0.522617221 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1edcbd8a760725f32d0d5d3d555db956f89c90ec328f85cb9681e3df60842494 |
| 688 | 8246 | 1 | 00011 | 4 | 0.522617221 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 932b4ce8d23894ee3ff55f8195ad6dbab77b0a33365b61053d404ea16f9a1d77 |
| 689 | 8258 | 1 | 00011 | 4 | 0.52261734 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0a7b67b1e1e9b6989fb283ebbb67860c37f6aaf830020849737f6b95013d5281 |
| 690 | 8270 | 1 | 00011 | 4 | 0.5226174 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 45fd3e2570475ba69dc067fbfea1fa3e64e8d3946becdae8382dbaa8e3eb4a1c |
| 691 | 8282 | 1 | 00011 | 4 | 0.522617459 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ea07ed9f191379fbaedbb88d91aba032fb78b8160eccbeffab564995a31daa98 |
| 692 | 8294 | 1 | 00011 | 4 | 0.522617579 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 141b97ced3071c57dc1dfcfd18dc6af76a0f4607916fac0ec01aac982be851e3 |
| 693 | 8306 | 1 | 00011 | 4 | 0.522617698 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b1734096df93384f9eca7761808931f43c9ebb3c6d973a5ed24820a00b7a0905 |
| 694 | 8318 | 1 | 00011 | 4 | 0.522617936 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e910ca96830b3e3a38f594d43d0563297a60cc9fe2b1ce87bbc91f8735715d97 |
| 695 | 8330 | 1 | 00011 | 4 | 0.522618175 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | acb5465ce48604857ab8ad38c7c7de1c1d3c02c592454f80d068bff86c315bbb |
| 696 | 8342 | 1 | 00011 | 4 | 0.522618473 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 9f0faac56ccbfe05fcde308b113e0837a4c39d6355d2aa6930a2873a0dc36666 |
| 697 | 8354 | 1 | 00011 | 4 | 0.522618771 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f003b07eea03ceaa4a4ed0437e8c261557fbafea588b419aade98799035bb6d1 |
| 698 | 8366 | 1 | 00011 | 4 | 0.522619069 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e1ba2ce1293efeaf2c4f4e1fcb4c73fc0bf237f295b00523127da6e4c1fb84b4 |
| 699 | 8378 | 1 | 00011 | 4 | 0.522619367 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a2824b5f2dba018c92ca1a6055aae32ea4de805033b02742ea1f8c3e3e002871 |
| 700 | 8390 | 1 | 00011 | 4 | 0.522619724 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e28ec9ec39611e7cf214f6e77587728acf1f2b5ee565036e8712f2092c247af7 |
| 701 | 8402 | 1 | 00011 | 4 | 0.522620082 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f50373f4de544b5e0d5ed47219b5c838a6a35178c3bf9a5de970c1225e117bba |
| 702 | 8414 | 1 | 00011 | 4 | 0.52262044 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 8db7567f5124aca21fe8498ae397aa8c91e41bfc888f066db3f655084435adcc |
| 703 | 8426 | 1 | 00011 | 4 | 0.522620797 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e0bd47f99b7510304f02df8c54a2cf7981412809cd5872bed0297a308e49e7a1 |
| 704 | 8438 | 1 | 00011 | 4 | 0.522621155 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 66903c14026d9f549caceb4e8dc9fd6267ac7d8f61d1af3de1e4135275651bf6 |
| 705 | 8450 | 1 | 00011 | 4 | 0.522621572 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 45a42f673a2f70b5856ae642d5d98f3ab3d700815e17dda639cb6b7393aed739 |
| 706 | 8462 | 1 | 00011 | 4 | 0.522621989 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 507200e82b394f135d9d4bdd02468d46030560b85fde374056f05ad93aba7722 |
| 707 | 8474 | 1 | 00011 | 4 | 0.522622406 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 42ac33464652c783e5b31dd30dfc6dcf1ce06812767d271c1bb686931baa05ad |
| 708 | 8486 | 1 | 00011 | 4 | 0.522622883 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7c6bb55dd406cadc7486736eec07832f7d387c06eba11277e50c1d88d5f9e736 |
| 709 | 8498 | 1 | 00011 | 4 | 0.52262336 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ea3f67466250d99836c8e2a71e0c2ee43ced330e7358a9638a1556a7213d7f69 |
| 710 | 8510 | 1 | 00011 | 4 | 0.522623837 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b895d81badab3955803729f6606afebcf36b519b87167d160e3ab191e0137f2d |
| 711 | 8522 | 1 | 00011 | 4 | 0.522624373 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 304ef048a04c620a55cfc7ffb997724250b2a4e40231aaf6fd714f1c3f40bb5a |
| 712 | 8534 | 1 | 00011 | 4 | 0.52262485 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d7345b4295c5fa725973a78b27ee0e010e8879edb0bda6e7f0143a4be9044116 |
| 713 | 8546 | 1 | 00011 | 4 | 0.522625387 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ff8686108eac1804e4703c00173ead1c36c0e14532b223a3de1c5265ffa58be0 |
| 714 | 8558 | 1 | 00011 | 4 | 0.522625923 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | bbc1ca1dc7ffc1246cc9388f9024e54078538ee17d160bc19e2a97b022dbe069 |
| 715 | 8570 | 1 | 00011 | 4 | 0.522626519 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0eec5871a35e9bcbc0a18fe7c754af781de7e63c58f0da3589526fe37ddf76ea |
| 716 | 8582 | 1 | 00011 | 4 | 0.522627115 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 044d1e241325b034742f6393737f05acbce3e8b9378a7a31a558de1a9ef8f532 |
| 717 | 8594 | 1 | 00011 | 4 | 0.522627771 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6a678e17a46e38c1a5ab8ffc1a12ddc29a352716bf668304d5bae6bec5344b13 |
| 718 | 8606 | 1 | 00011 | 4 | 0.522628367 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3ef16a3b18ecc4d327a73dee3ac7365ff379e4f51302126b0340aece9aa70980 |
| 719 | 8618 | 1 | 00011 | 4 | 0.522629023 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a3b7e78203c9926ab2961cfad65b640af8add1cad1ad00b7aff4cd75e4040436 |
| 720 | 8630 | 1 | 00011 | 4 | 0.522629678 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0cf7947c46e93ad613f51d54d2abc121aa271a6c5b69a1d932d5ba253da70f08 |
| 721 | 8642 | 1 | 00011 | 4 | 0.522630334 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0d0770100654a228b1310fc81c0a72fbf5293e0aef531ffaf3d28a155eb935d7 |
| 722 | 8654 | 1 | 00011 | 4 | 0.522631049 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0eec760763a570063651405b32701139def24891365cb7b4a3aca2352b048936 |
| 723 | 8666 | 1 | 00011 | 4 | 0.522631764 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | bf834d793ac1236296119624f94a135f862b2dde19aa4f6150b840bc4362401e |
| 724 | 8678 | 1 | 00011 | 4 | 0.52263248 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 791283a7fbce6f6014c6a62039a7fa78f71540effc5ced3a99fa8df3cb618ffb |
| 725 | 8690 | 1 | 00011 | 4 | 0.522633195 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 85636d86699202d66ac6d8e6f7a73387dd670c03aa47f9f911d96b3a67e24828 |
| 726 | 8702 | 1 | 00011 | 4 | 0.522633851 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | cc6932fcbf6906e1deeea76efe88ec7411a4ea5ac67cf33f32d8497ae4ce43ff |
| 727 | 8714 | 1 | 00011 | 4 | 0.522634566 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 5d0ccf4426011fb386605178a8271d9f0f4bf59e9f66d6ec432e69af6670054d |
| 728 | 8726 | 1 | 00011 | 4 | 0.522635281 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 812746bdac86659c4a475cceb4ee5480091170730626bbe4e9518a0b4bdbfe2b |
| 729 | 8738 | 1 | 00011 | 4 | 0.522635996 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b4668fd1dd641448dd5434add94b33098665c39548a632bf3bd32bba53adee5c |
| 730 | 8750 | 1 | 00011 | 4 | 0.522636771 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 70a2e0e364f25b7418a6ae294490a9dd2c0474c0a163321666986a24ee10c6c5 |
| 731 | 8762 | 1 | 00011 | 4 | 0.522637486 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 783e1f69b95372c7fa31da1ded097af62582e922cb32c1cd58fcdadb10e2051b |
| 732 | 8774 | 1 | 00011 | 4 | 0.522638321 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 76a1841e6aa5ae14a7dbd174a49331b1342f0ddf4373c4230473996d1db981d0 |
| 733 | 8786 | 1 | 00011 | 4 | 0.522639096 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e7ff889610b9cdcc283cf1d5070d90b9af9e894971a148943c00fa2224704939 |
| 734 | 8798 | 1 | 00011 | 4 | 0.52263993 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1789c6270e5ac422eac2031829455dd0709dbda9bb5872eec93d5ca8593f8fde |
| 735 | 8810 | 1 | 00011 | 4 | 0.522640944 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ee28f5491dc9107b3718dc4831cfbf194891881afc0ec09b12aa5e5eaf4070d4 |
| 736 | 8822 | 1 | 00011 | 4 | 0.522641957 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6b9eb1832476a6e5f6c93ff9e86a07159cd0b98da95679127073989131d8f89c |
| 737 | 8834 | 1 | 00011 | 4 | 0.52264291 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 08089eabdd71cecd742e4348edeacf99d937d0e1e2a72ab20d8becb741513acc |
| 738 | 8846 | 1 | 00011 | 4 | 0.522643983 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0869b7b17a9e38f0bb4210af27c2508636ec380d66a1091cd58ae91568ed0538 |
| 739 | 8858 | 1 | 00011 | 4 | 0.522644997 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ccfd5426575985d152a20bc06f782419a3599e798c22faddc8f846c46aa17c60 |
| 740 | 8870 | 1 | 00011 | 4 | 0.52264595 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3eff33c2d2fe969ba38337c3e5444ff5b97570aaf8734b2ba6713fe87a35902e |
| 741 | 8882 | 1 | 00011 | 4 | 0.522647023 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c0b92d58cf8921d35a6804b266a211bbff7af1ccbdbe242a60cbf024468642df |
| 742 | 8894 | 1 | 00011 | 4 | 0.522648036 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 25faaf02ede63531aa2b9b201343d728843add55aae521259decab49e346df80 |
| 743 | 8906 | 1 | 00011 | 4 | 0.522649109 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6efde865199e91f6278aed31c227759c49805e482f5db9b48cf99fac41c0fc1f |
| 744 | 8918 | 1 | 00011 | 4 | 0.522650182 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | da92d42910a38d9cb0d9a94c680f2b3a353277bb500560a15911eb1e1058c59c |
| 745 | 8930 | 1 | 00011 | 4 | 0.522651255 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 4159bae5120babc7709a5269dc6a29a95a97791f26d919f0c98a686cb559ef67 |
| 746 | 8942 | 1 | 00011 | 4 | 0.522652388 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0cd769b9ddf000bfac83880cc247387bfd9127a6c4402c1aa70ebbe93e972774 |
| 747 | 8954 | 1 | 00011 | 4 | 0.522653461 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 8804a2f81f541d1a772a36d830764a7562d078d18e4f1885667538279eea38eb |
| 748 | 8966 | 1 | 00011 | 4 | 0.522654533 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b726a8c8645d182c24cc7dd3fa687fbf6c813c5208bb753bcc0b8e10da67d030 |
| 749 | 8978 | 1 | 00011 | 4 | 0.522655666 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7048953748140287aa0ff59f57ad7b837ed634702aae8c79a6e1376d2d767943 |
| 750 | 8990 | 1 | 00011 | 4 | 0.522656858 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 30d2ac0b2a123cf0a9700c40f59b72a324a7bced5f969c700d8f7cc59b42a555 |
| 751 | 9002 | 1 | 00011 | 4 | 0.52265805 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6504b89cc297bdcb50e325456c24be8626e3b411f777718894365c5fc1279074 |
| 752 | 9014 | 1 | 00011 | 4 | 0.522659242 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | fbd1ab9464ded6687dd463dbc4e08f8c871f942d48894831fa39e0b3d02f25ff |
| 753 | 9026 | 1 | 00011 | 4 | 0.522660434 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 963d0714e51e354d3039f1f2f253662d72d758d4a258ba8da405bba0df2af585 |
| 754 | 9038 | 1 | 00011 | 4 | 0.522661686 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0d748d95616910c2ffa4a6617e997bcf2fbbf1194654e6d9ffa07b1eee308f5f |
| 755 | 9050 | 1 | 00011 | 4 | 0.522662878 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 23bbaa134aac0c64c0ab228f9ac2a0853642bc96609d64a0dba928ef44061fe8 |
| 756 | 9062 | 1 | 00011 | 4 | 0.52266407 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 53d58163a29bcc8a5d07e40314c4572743567bd33697f34cda4a122414947478 |
| 757 | 9074 | 1 | 00011 | 4 | 0.522665441 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c4780e94604099170c1a6380d15561a439c495ff5db17efc184cd1984e1c372b |
| 758 | 9086 | 1 | 00011 | 4 | 0.522666931 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a6d87c968a61b78e28f96e3dad7121a124139cd09ed6eec6b934e0482def3835 |
| 759 | 9098 | 1 | 00011 | 4 | 0.522668421 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 25ad09d0aa9934c549203d5c830d8fb52e83347759b961aa6c5afc1c2913a70e |
| 760 | 9110 | 1 | 00011 | 4 | 0.522669971 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 92fbabfb66bb728e68cfea2b807b74c7b4ee9bf7e0f102ba92efbe668f389089 |
| 761 | 9122 | 1 | 00011 | 4 | 0.522671461 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e8ae5e8ef1bee157f5efa9cc030dfc28ae1f9d39156b7ad3cee529666900bf54 |
| 762 | 9134 | 1 | 00011 | 4 | 0.522672951 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6e7fa5925c2bfe48b639158ca75538e63360cd371f99ef6724a2a38f10e230ff |
| 763 | 9146 | 1 | 00011 | 4 | 0.522674501 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7deb97a4cf78122fac071feea70005148425b7540b9f60376eac4cd56e1854fc |
| 764 | 9158 | 1 | 00011 | 4 | 0.522675991 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 57066a909ccf5ecdfac3dccc6cd677d42058d9330b0f445e7a50e4113102b3ce |
| 765 | 9170 | 1 | 00011 | 4 | 0.522677422 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3a053c2de471d807cbf45c77f052fe9ac18814f75f4af10f2c60ba15d86a83fe |
| 766 | 9182 | 1 | 00011 | 4 | 0.522678912 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e06b2db00ef9c830135702ed5708bcc391c243ef2ae941f37466d67ddd0c1713 |
| 767 | 9194 | 1 | 00011 | 4 | 0.522680402 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | e90d34ceb46a5ae61c8ac8959c2affa4eaa8fbcfe3705cd5878ebf132b76a68e |
| 768 | 9206 | 1 | 00011 | 4 | 0.522681952 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 4b10f74ed2cfa9fccd439c475db27548157e7316ed8e1fbd82729ce141a2467a |
| 769 | 9218 | 1 | 00011 | 4 | 0.522683442 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 02da6016ce33f186b32f45fd3302111ae3dfc8a13273522c357511f40d44ff20 |
| 770 | 9230 | 1 | 00011 | 4 | 0.522684932 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 628ddd65bf04cd01bc91820c6dbd26c394d05c05fb83d56b32f5465d7194d25e |
| 771 | 9242 | 1 | 00011 | 4 | 0.522686362 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3df7ff189b8a596408f4ecc8f1aa05556514241c4fda41e55cc58b039ad1e2a5 |
| 772 | 9254 | 1 | 00011 | 4 | 0.522687852 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 07161799e3a1a5b6f807e2ac02ffdf9218eaf44f55675aef4d78839f2e5d2751 |
| 773 | 9266 | 1 | 00011 | 4 | 0.522689342 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f5674acc3408f75c982ab0b9fcc70a93db81fed7bc5c4b6b32f7e405883f4a2a |
| 774 | 9278 | 1 | 00011 | 4 | 0.522690773 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7f0aa05268765ba7217428d28955e16690dde8c53c36c2ba5c9403cb62280a9a |
| 775 | 9290 | 1 | 00011 | 4 | 0.522692204 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f111947ab12509f1d28e91530d3acdd8b32cda51e053ae174f1b02edd1dc5291 |
| 776 | 9302 | 1 | 00011 | 4 | 0.522693634 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 057cbe70f95e95c767c8ee252296f6f58f1ab4460374c304d454a1458acbcf42 |
| 777 | 9314 | 1 | 00011 | 4 | 0.522695065 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | af0b59ca20c65caf831fccd4cd77d4ff77326101a5ce6401969c474a82846d7b |
| 778 | 9326 | 1 | 00011 | 4 | 0.522696435 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0e7d1cad500a7944bcf39c726ca53fe7bd6e3b14e5a8dfaae3cd4c71b7013502 |
| 779 | 9338 | 1 | 00011 | 4 | 0.522697866 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b6e3f8195b6d32d41d9570570914544ffa8879425188534649359514bc60d799 |
| 780 | 9350 | 1 | 00011 | 4 | 0.522699237 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ce0c736fd809de0032bf9f74c225d20eed0991b8b74efd83ce56b00ced37c7d1 |
| 781 | 9362 | 1 | 00011 | 4 | 0.522700667 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | bb608c7869eec5a221906372fa45fc0cbdbe4393ec0fd22b0c54805a26fefca3 |
| 782 | 9374 | 1 | 00011 | 4 | 0.522702038 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ca8701b0c75652d78180a127eb41d6980992bc6afa2b0ae5aa369273fc5e9a87 |
| 783 | 9386 | 1 | 00011 | 4 | 0.522703409 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 399b56e287818504a4707fad64099bfcf196244c391f6dec81efc5e0d07088bb |
| 784 | 9398 | 1 | 00011 | 4 | 0.52270472 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 8541da3cdaecb629ed1786277d8b6c9ecc7c6f28aac61b4397602e0121d2c16c |
| 785 | 9410 | 1 | 00011 | 4 | 0.522706032 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ff09685b3c563583b7eafdfca1119c68d96a68e00acbf4274c7ef1ffe766fb9b |
| 786 | 9422 | 1 | 00011 | 4 | 0.522707343 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f0d2e5ab148f3fb730caa2b14374bc99939f0dc8d4ff27572e9130022beac2a4 |
| 787 | 9434 | 1 | 00011 | 4 | 0.522708654 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 33b47e5ce86c45909c86a1b9bbad38345e7a3b5e4487960ad3fb6086f856dfc5 |
| 788 | 9446 | 1 | 00011 | 4 | 0.522709966 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f0630d93314b340077a5c4ca541cc396e4956baa11e182d62d70c8dbc191a89b |
| 789 | 9458 | 1 | 00011 | 4 | 0.522711217 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 8f873ab0c2c385525e5747477309e8f41b8df585909506f3f86ca46195735836 |
| 790 | 9470 | 1 | 00011 | 4 | 0.522712469 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d661d3aa74b4b7b909d14499534d5ac84b8e0395b23230b393766f5d4c855ceb |
| 791 | 9482 | 1 | 00011 | 4 | 0.522713721 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b2100d5b20d530ce0d05f8ea65ce1b57de02815df44a8d14fd718affe747b81e |
| 792 | 9494 | 1 | 00011 | 4 | 0.522714972 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 700e24e2cebae46878bd2449cd9d295f881743e8be3aa5e2fb2e4e8ffcc3cb30 |
| 793 | 9506 | 1 | 00011 | 4 | 0.522716165 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 352b0ac03395a65648b5448a937a7823f9e788c22cb96c436343bc22f290f8c3 |
| 794 | 9518 | 1 | 00011 | 4 | 0.522717357 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ae71e8455443103bb41f9e34accdd5e27668a0e4085e0ef7479e1cb5e5a842ab |
| 795 | 9530 | 1 | 00011 | 4 | 0.522718489 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c54eef5413188ce371680667d87bd28f2e193570a9e0ebc790407f79d8a1e96c |
| 796 | 9542 | 1 | 00011 | 4 | 0.522719681 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 02c024304a1f0f27fac4749ffdb0ff2914836d1a2858dda1ef6bbd3311bdb596 |
| 797 | 9554 | 1 | 00011 | 4 | 0.522720814 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c1fa96b7283edc6e18346b557554bf7e0a9ff152d2ff2fabcee6961234eaec69 |
| 798 | 9566 | 1 | 00011 | 4 | 0.522721946 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6f18eb0f5ad95c3ddbd9fda354794990eb5f333f2c8eba18f08d38d4460457c9 |
| 799 | 9578 | 1 | 00011 | 4 | 0.522723019 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 60d6e1cf690329b9011499e2a11bb75f6dbbe1ef22c4eb4a1bb0c1b7ae9586a0 |
| 800 | 9590 | 1 | 00011 | 4 | 0.522724152 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3bb03c4b5185c978b5e2de5d7f0585cce599a3ad5b71e589dbd4d94c5744400b |
| 801 | 9602 | 1 | 00011 | 4 | 0.522725165 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1c673d9b1c150248ed0925833f735509880d1b1780f4b3454b0629e603cbccbd |
| 802 | 9614 | 1 | 00011 | 4 | 0.522726238 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 4f3698384e9c15136ca59570403c368106529ff2cdb14343eb31032f3428838c |
| 803 | 9626 | 1 | 00011 | 4 | 0.522727251 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b809684b38078dca2e40940df034e657dd214f55d51d3f6c40ce8ea8c034351f |
| 804 | 9638 | 1 | 00011 | 4 | 0.522728264 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 357489c6025d5b8c526361196aa0060e0fb35e19741d1121d2be6e8964f3e3dc |
| 805 | 9650 | 1 | 00011 | 4 | 0.522729278 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c31606c3bc30ab3f389c6c69f2801f539df89af07f2d6be6c324c592d5da48f6 |
| 806 | 9662 | 1 | 00011 | 4 | 0.522730172 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | edc3990cf6f342eb6706a95de41b1de28ffe9bdda33efd9c597aa74647edf9fa |
| 807 | 9674 | 1 | 00011 | 4 | 0.522731185 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6218af364f3597beafffc1e9bda411e46fecd8aba56b850f9c778f360f84143d |
| 808 | 9686 | 1 | 00011 | 4 | 0.522732079 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | fc929bfd83a62363240f69f272d00d0f32dde39508fbb4c7c91d55453f9d6ff3 |
| 809 | 9698 | 1 | 00011 | 4 | 0.522733033 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 9875eafd668d327f5688b7cefb31d31adb218b7efbd25f7f947dbf0a8a1fa728 |
| 810 | 9710 | 1 | 00011 | 4 | 0.522733986 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1d087a46a83900b819673da27d2826330e67ffd91a024c007024861b152c88ce |
| 811 | 9722 | 1 | 00011 | 4 | 0.52273494 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 5db2f1602016495f70e3277fb1ad51ae1391767c0c15b0f6933a39a7335c4a99 |
| 812 | 9734 | 1 | 00011 | 4 | 0.522735775 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 77ba009ffdf8d205e400da0da9b5b4d72286488c465f2a7b9d4e9f42dcaa1346 |
| 813 | 9746 | 1 | 00011 | 4 | 0.522736728 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7967213911c64c8e89268d33e8145643cc83c0f50e2d9a2edbe5fadbc9748937 |
| 814 | 9758 | 1 | 00011 | 4 | 0.522737563 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0b060374230b3daa4077cb0890aba81b9865b0d484fca8ad246ead013b296d70 |
| 815 | 9770 | 1 | 00011 | 4 | 0.522738338 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7a01af50eac9918955a92c52306e0d581c9256f93bb9e4007201439d453f939f |
| 816 | 9782 | 1 | 00011 | 4 | 0.522739172 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | fc6abd6058510a85420c6dc9544144e85f3cd9f5cc067545af6dc69106e31a82 |
| 817 | 9794 | 1 | 00011 | 4 | 0.522739887 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 392431d2d8715a61554bf350d589cbe9719db59204e6d3ffd4751cfb1d46c853 |
| 818 | 9806 | 1 | 00011 | 4 | 0.522740662 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 918aae5f1bb966fc1078a83ce0260ff3d5e27999ce985380238a6d6772679ebf |
| 819 | 9818 | 1 | 00011 | 4 | 0.522741377 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6159d87a0ef611c7e7698379eeb2b547583653386af4f9b7866b2f4941ea5978 |
| 820 | 9830 | 1 | 00011 | 4 | 0.522742093 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | bc9a5b0b787a4eef51e1b396f858ed99024d80f5abc6fea5ae1d2259e992df00 |
| 821 | 9842 | 1 | 00011 | 4 | 0.522742808 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | fd5bab9eef5537c4fa199339ec48a17f95f74b72f23d1c6bc4ab8b7a5e9c7e97 |
| 822 | 9854 | 1 | 00011 | 4 | 0.522743464 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 4f2a907ca9ab8b5b890feedaf910e0ce7770633eed4b42990a4346eb0fc7886a |
| 823 | 9866 | 1 | 00011 | 4 | 0.522744119 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f8e75fa835661b965439232f036ffb18bb41654f6b65caee48e07f3ba39a2776 |
| 824 | 9878 | 1 | 00011 | 4 | 0.522744775 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | c187813926463fd6854289c58a49aaaf2b87e9726bfd588deea5d78beddbc3db |
| 825 | 9890 | 1 | 00011 | 4 | 0.522745371 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 007e119f7edd9574a6eb8f669f585e85d28b50d42bee0ee698fb4083fcc98c26 |
| 826 | 9902 | 1 | 00011 | 4 | 0.522745967 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b826ccedb9ac13639f5bb84a846863c2e252f81af93d51879cbe3f3d075c6fd8 |
| 827 | 9914 | 1 | 00011 | 4 | 0.522746623 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 800a5a455eb0bc3448d0e5501f3753133d1991b6aea4a923e0fb3f980625a1d4 |
| 828 | 9926 | 1 | 00011 | 4 | 0.522747219 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 27b3658fbfefe895ed7a3e62beec80130c1816769a9d7c52140672a5b2753324 |
| 829 | 9938 | 1 | 00011 | 4 | 0.522747815 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b61787f782ee56ba211e9b4ab72ae801e9a862f74c91e23b3a5fc716685fbcf6 |
| 830 | 9950 | 1 | 00011 | 4 | 0.522748351 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6b34f5398232b01bb1db5e7a626835497f2b0e4cb2182061227e4f8893cb4ced |
| 831 | 9962 | 1 | 00011 | 4 | 0.522748888 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 87e4e44e3c7de4b1c32da806fb1bcf30b73a9eb69fe13236bb71a36b09dc8d86 |
| 832 | 9974 | 1 | 00011 | 4 | 0.522749424 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 53868766b971bc65945f72b81b76ece5c4bf1ddbc7ba50bd11b69e1e98f235bb |
| 833 | 9986 | 1 | 00011 | 4 | 0.52274996 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 9148fe995b5aef419e27c715a9b4c94284d9597a050c21bf5ff0cfc8e2ebce88 |
| 834 | 9998 | 1 | 00011 | 4 | 0.522750378 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3492fd1589054c03342b5d15276a9f1ea137494233fdac73ffcafe4c05b600b3 |
| 835 | 10010 | 1 | 00011 | 4 | 0.522750854 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1054d85ac2490fb5bcb86994f46927c086d67de5c5939472531d84055f92ad8a |
| 836 | 10022 | 1 | 00011 | 4 | 0.522751331 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3f10b45e1d2d6f062a1d7e0d6bb085c9bf4c1e89cb02884ad520f452f7a0c24f |
| 837 | 10034 | 1 | 00011 | 4 | 0.522751689 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d41594862ef861bb16e9e562ded7423d11bfe6e6fe09aa67167106fd16293ec2 |
| 838 | 10046 | 1 | 00011 | 4 | 0.522752106 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d535931324d4a4889688652d5d728e10a1b79704a35f4dcbbde5f91b3fc96748 |
| 839 | 10058 | 1 | 00011 | 4 | 0.522752464 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | dbf68793496b0fcf8c7bf4816bcb1a5db7d8d503d8de7b9f145a8fe8a7bcc52b |
| 840 | 10070 | 1 | 00011 | 4 | 0.522752881 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | fe52c8ea2b9f9055551d1dc3a0cc3d09c208cf37e492fbaa965b67bf8cb86545 |
| 841 | 10082 | 1 | 00011 | 4 | 0.522753179 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f4f36a05b377867248f70809412f9a05b7d9d8eef1a3aef859d3cefe1359c47e |
| 842 | 10094 | 1 | 00011 | 4 | 0.522753537 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 9c4d2224d22b30f432961cdb1e9244dbbed04281d11f126a03a0bd35537aa85b |
| 843 | 10106 | 1 | 00011 | 4 | 0.522753835 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d181ab716d9fcd351af0e5dc74699ef2e9f46322b81ed4922b8da818b20dfad4 |
| 844 | 10118 | 1 | 00011 | 4 | 0.522754133 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 5575fd7a3dae40b365293eefc93262bef932e98c1cec61555e56f9d37cc999d4 |
| 845 | 10130 | 1 | 00011 | 4 | 0.522754371 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | be74fe2a113807c4c6e2fd6af1d4659b9d538a7cd17bc29e37b7599e55d109ea |
| 846 | 10142 | 1 | 00011 | 4 | 0.52275461 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 29f17fdb7300be16fcb9097bc376ef11b08618a5c894aca2da86ecd472fd7a9e |
| 847 | 10154 | 1 | 00011 | 4 | 0.522754848 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b622004c260c07e251b2f1b310d1052b1e84cd667fea32c126eaf7217d621ddb |
| 848 | 10166 | 1 | 00011 | 4 | 0.522755086 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 8094f1c4ebeaf4907f67183bbf6c73d6478d00c529fb2ecff73506aa889afaec |
| 849 | 10178 | 1 | 00011 | 4 | 0.522755265 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 6d97ca8e431ae3b77d242b888b19a494e30fc0fe3d81949852e474792bbc5c61 |
| 850 | 10190 | 1 | 00011 | 4 | 0.522755504 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1d6a23e69ca0445d7fd3629dd88c89e5e99812312c021ac775a87b4afa31439e |
| 851 | 10202 | 1 | 00011 | 4 | 0.522755623 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 20a60ced2e78aecf26102fe511e705c0f2b6ca60f76ca37d07c1e95efb1bcfec |
| 852 | 10214 | 1 | 00011 | 4 | 0.522755742 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 85b0fc626fdffe0ff5ee880e611314b07dcfe83fe395c6a95cd543a2b9882f1e |
| 853 | 10226 | 1 | 00011 | 4 | 0.522755921 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 0f540e47240726f30796bac5570931cd0ae3a26add7e01e9ad282329542677c1 |
| 854 | 10238 | 1 | 00011 | 4 | 0.52275604 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 85e477dbe4705132475ee8fbfa86c4b1d01396fe945a071dce1eb1a9f8521ac1 |
| 855 | 10250 | 1 | 00011 | 4 | 0.522756159 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d13b6bd14c292215c953c0217c2f595a301c55cfdf7711c4e22096ea1432e1e5 |
| 856 | 10262 | 1 | 00011 | 4 | 0.522756279 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 5d994687fb967d7b85cf662bcc07428936d798ac8c8693a5e6204ded1adae3e2 |
| 857 | 10274 | 1 | 00011 | 4 | 0.522756398 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 2e49bbf8de5c5e829a19e17d3cdceadf9ffa5f0eecf81ff35c5a386cdd6913cc |
| 858 | 10286 | 1 | 00011 | 4 | 0.522756457 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | a01d715a6063ab77b8432dbfc087bbe71ecf1aaf5e8fd7c95e525d292b820790 |
| 859 | 10298 | 1 | 00011 | 4 | 0.522756517 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 230734d0575c1ca88b8d12f0cbc0ecf5c38509b4cd3fd2004c332497f9999af1 |
| 860 | 10310 | 1 | 00011 | 4 | 0.522756577 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f25680f635739bf49912029d807a716ae6e0797326dbf4df38cb62cf151779f7 |
| 861 | 10322 | 1 | 00011 | 4 | 0.522756636 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | cff370f858cccc59ac9fefcbd2b1d82d58023b77347673fc5b5f357f0f8daae2 |
| 862 | 10334 | 1 | 00011 | 4 | 0.522756636 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 1bc16c3dc1350d9a484cab6de585823386132097d409d79f5e58fe320f698e6e |
| 863 | 10346 | 1 | 00011 | 4 | 0.522756696 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | bd9f2098514946f64ac2f7df10b9c0125c5153a45d1f534c460ba39b87591ef8 |
| 864 | 10358 | 1 | 00011 | 4 | 0.522756696 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | ecdc350a835707f4f8be8dd5c3674782bddaa39d2ba9b259b6621c4bf001d4af |
| 865 | 10370 | 1 | 00011 | 4 | 0.522756755 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 5e00ae4012767b5b6e107e77b6b13dc5a272ae4a83fe13eac85e6d90e5f467d1 |
| 866 | 10382 | 1 | 00011 | 4 | 0.522756755 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 14e1bba4d797d388416f1c5fb1e5ab121ea99e69a9dbf8f6121f8b9044f3f080 |
| 867 | 10394 | 1 | 00011 | 4 | 0.522756755 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 5048f8c6dca34a50974979521a896b80870db4385f93b8b47e5a0c842546764e |
| 868 | 10406 | 1 | 00011 | 4 | 0.522756755 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d781b96ac302371c5693a886fc2cb4b83da92d481ac9be7e3f4436c67848cc6c |
| 869 | 10418 | 1 | 00011 | 4 | 0.522756755 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 8e9d1e6a527570a02682a11cd133b59d496705a98a8f7b6271334cdc2b589b39 |
| 870 | 10430 | 1 | 00011 | 4 | 0.522756815 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | b285aa77aafada5ab6ad4872c565ffde91186155d90592cbb483969d93f493bc |
| 871 | 10442 | 1 | 00011 | 4 | 0.522756755 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 7588e7b7621f1f98e74e69466909d9ad908fa152d81981a9f50cbda7b6c570a1 |
| 872 | 10454 | 1 | 00011 | 4 | 0.522756815 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 2064e5e5da52eb54b555a8b0552cb14f7fd24684806ddce7e482a247bd9f72f3 |
| 873 | 10466 | 1 | 00011 | 4 | 0.522756815 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | cf785050362931d6a5edc5d6c21b290f7e51deecf9be1222efcc227347dac3d0 |
| 874 | 10478 | 1 | 00011 | 4 | 0.522756875 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 3dcc436156e4c3a537e0d37eb3d91fe5718c594ba0ce8b973c765c9cafa87796 |
| 875 | 10490 | 1 | 00011 | 4 | 0.522756875 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | d9c296f75882b427f5e16d785f487c9b9808eef16d8440b71a247bdd1a636f4f |
| 876 | 10502 | 1 | 00011 | 4 | 0.522756755 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | f0ad6fd5fa428f2126b332bf4085fb6bfea85d4fd40de31a71cf03cf58eb9e83 |
| 877 | 10514 | 1 | 00011 | 4 | 0.522756755 | PROPOSAL_NO_CLAIM | -1 | - | 1440 | 0,-1,-1,-1 | 90ae4686be3ef120dfb17f2d096066b34dbd67a40af1952bd9b4533fa10871bc |
| 878 | 10526 | 1 | 00011 | 4 | 0.516417623 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ba0cb7526f2b3f261c3e5e0e59b28889299e73077a7ef3a84ad38cbcf6b8fcdf |
| 879 | 10538 | 1 | 00011 | 4 | 0.516418755 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d3cc8f66aa29d5a53cfb4e516da2ed7e12f2f495b7f3f7b7ebc68d1af0306db9 |
| 880 | 10550 | 1 | 00011 | 4 | 0.51642102 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bcdb962053e188ce9a596d77b81c3811c4d5df8e267be1c16a501e07afafd446 |
| 881 | 10562 | 1 | 00011 | 4 | 0.51642257 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c6d7f7aca3927422f7fbe18525d1e9884cc3f407ec1184cbe73a006b520c48c0 |
| 882 | 10574 | 1 | 00011 | 4 | 0.516423404 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d70ebfd91816d609f1476966db24d47722114aa42c791c05ad953c772a733ba6 |
| 883 | 10586 | 1 | 00011 | 4 | 0.516423881 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 582fe7d32f9e8befe263dcc7e000051079798f4bf43da16720b4648b7a2877eb |
| 884 | 10598 | 1 | 00011 | 4 | 0.516424179 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 615da5e79ff7e4ed59a5cff3f477e7739043253daecb996375c0ba4ad93fd3a8 |
| 885 | 10610 | 1 | 00011 | 4 | 0.516424298 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | afb78f8e2f0d5d025225dbf449a74a7b3d0e694e72ce39e12bb77c0e3728850b |
| 886 | 10622 | 1 | 00011 | 4 | 0.516424358 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 872a74467f4226a6839a8912a40b6a4c17b5dc485cd1cdcf030d1f200c0e6d2b |
| 887 | 10634 | 1 | 00011 | 4 | 0.516424298 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 68747189a28a9c1285797a5474e7cc9da8afcdb074e1d9b76f5c7a5dfc5d7398 |
| 888 | 10646 | 1 | 00011 | 4 | 0.516424179 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 983652bc6af662593e26413e44a749a240519567e9c2b66961373774d87cb2dd |
| 889 | 10658 | 1 | 00011 | 4 | 0.516424 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c6f17e66bbcd965d43681093c3c9c8ad581d04811ed224bb92f28e7907059d68 |
| 890 | 10670 | 1 | 00011 | 4 | 0.516423762 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 015a74c7d1f9ad8cd8f6d65d1ef7b5a5a9145289e8f4cebdea2d5f60cfe284be |
| 891 | 10682 | 1 | 00011 | 4 | 0.516423464 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ad4691a374b8a38aacb399cede52bddcc45ed6d4bb2c7a3b37d6ab5cfa50a707 |
| 892 | 10694 | 1 | 00011 | 4 | 0.516423106 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | fc7085a182d02347b699e6ca9b02642b8ae986440129d72dadeafb43efaf1192 |
| 893 | 10706 | 1 | 00011 | 4 | 0.516422808 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 282296cc6baa85ce991e6dedca374237ba49deb47cf8f17d1cac94198a085f52 |
| 894 | 10718 | 1 | 00011 | 4 | 0.516422451 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d300be85fd66efd5ba3d5c42e63d84c09040ed9487f17589a85dcc482456b123 |
| 895 | 10730 | 1 | 00011 | 4 | 0.516422033 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 168f7ba8b9825cb7b6d46ef53523f2990d1c9da1ef69333cd02b1b43341cd88f |
| 896 | 10742 | 1 | 00011 | 4 | 0.516421616 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f4323c9e3dffebb584268b27c7d6cb2af6b317e4320d2c9253d738a3bcfcce21 |
| 897 | 10754 | 1 | 00011 | 4 | 0.516421199 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0d91c9a2039c695c73c6d26a363bc9cbe18a78e1430006431ab9aa98f786cb2b |
| 898 | 10766 | 1 | 00011 | 4 | 0.516420782 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9f36ba6cb13219c66843f967f6d2271b904f7c11949a137f5eda78d09fd64d55 |
| 899 | 10778 | 1 | 00011 | 4 | 0.516420364 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 59bc7c28de3db0ae53d94612cf4b401f063f6c8784c38dae8b26d268f1b308d8 |
| 900 | 10790 | 1 | 00011 | 4 | 0.516419888 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 2ddf5e9969be81354e99e04da08a42d6607dc842f3d39cbb792783fcb6d2beb8 |
| 901 | 10802 | 1 | 00011 | 4 | 0.51641947 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d3942776782386def7cc31429493a0f34ba58c3649f3bea39ec38827f45fa44b |
| 902 | 10814 | 1 | 00011 | 4 | 0.516418993 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 57eee5d942bde92eac851cbe63fdfa78b2989c92f405e8803e01fd70b56f5327 |
| 903 | 10826 | 1 | 00011 | 4 | 0.516418576 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 140c32f501f5a4731e0ca34137bce4a44b6d1682d5c867288dedfac13994d863 |
| 904 | 10838 | 1 | 00011 | 4 | 0.516418099 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 544e7fd028c0a6ac2a673ceb081e492bfa76ca3b7a21563732cb5caa34c0630a |
| 905 | 10850 | 1 | 00011 | 4 | 0.516417623 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 88de0289b5b26dceb59f692545a290b41c0b28cc9a165da3134f41442c39579b |
| 906 | 10862 | 1 | 00011 | 4 | 0.516417146 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 023ad2b532d8f2da25f4530c4ab577efdfc6fb9687aed147869edcfb7898b7d0 |
| 907 | 10874 | 1 | 00011 | 4 | 0.516416728 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 628225c92ab523f327a843bebec60c4dcaf5fb86728aef3788f21a50342bdd91 |
| 908 | 10886 | 1 | 00011 | 4 | 0.516416252 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ce44bce433ead394f09156273a20ee351abeae85f97f16670ac240827c7cbb38 |
| 909 | 10898 | 1 | 00011 | 4 | 0.516415775 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a7b5b9e6d739df3244f138a31388b96c410aafdc2b0d095976dd7ee64702f50c |
| 910 | 10910 | 1 | 00011 | 4 | 0.516415298 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f587e69de1cd08f38b75b4d59f0fee6c6f6cdbeb53bf33d57a0e052b20bf3738 |
| 911 | 10922 | 1 | 00011 | 4 | 0.516414821 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a9fbf6c0a9472c931127ccbec411ce480d4ecca3df808b017564e1f414fe7135 |
| 912 | 10934 | 1 | 00011 | 4 | 0.516414344 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f001b062ab740a0225294a8e438f0b0a7f53bd4aeb45162e18fc3b0393cfd51a |
| 913 | 10946 | 1 | 00011 | 4 | 0.516413867 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3e4fb0eed11cce2b4c93939e4a09153ff1ad8b849628edd79fe03660c5fea1ae |
| 914 | 10958 | 1 | 00011 | 4 | 0.516413391 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 227bbe6199e7b359e517a471d6cb0ab555dbb47829605ac0c10a5a307d6206f3 |
| 915 | 10970 | 1 | 00011 | 4 | 0.516412973 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | da8c004c571fb572ea3ab73ae8ff836cb8cf0fb9dbe1b7bd13a2e14b614af51a |
| 916 | 10982 | 1 | 00011 | 4 | 0.516412437 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 35505e41bc306ef7ff88c283e8f3a4fa23e6805181914f37fbc75578c84238bb |
| 917 | 10994 | 1 | 00011 | 4 | 0.51641202 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 468e88c5f096015a68619e94ac969b7b887ffb445249d0b65f87c9be8a5e61af |
| 918 | 11006 | 1 | 00011 | 4 | 0.516411483 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 02f50178cf0505da99b80acdfe432929f63dcb93fa4baccc7cf08862ca2e3ba5 |
| 919 | 11018 | 1 | 00011 | 4 | 0.516411066 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 22966723f175eb668912d64d149004747b97189463e3e270186e8131e141e9cd |
| 920 | 11030 | 1 | 00011 | 4 | 0.516410589 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6d80c83a6f97786af473aa3ec89e4d1fba4138cc43318e2a435e897da642de3e |
| 921 | 11042 | 1 | 00011 | 4 | 0.516410112 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 74cb1f65c14ffb6604c0f2580b28043a6cc56fede6abd320a5219fc0f599e795 |
| 922 | 11054 | 1 | 00011 | 4 | 0.516409636 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0997c8af49a5a0a88899a74a574c6111c36f493d05c35d2cce75d0fd05779db3 |
| 923 | 11066 | 1 | 00011 | 4 | 0.516409159 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6184fcffdb0debe6c65b1c5465854492736a84089a0a45e8ecbef5ef57cfc0d6 |
| 924 | 11078 | 1 | 00011 | 4 | 0.516408682 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cad7ce85d71767ab71ca6fbd0aa760f98d096ade5faadbdeceed0ef672945dc1 |
| 925 | 11090 | 1 | 00011 | 4 | 0.516408205 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 97003d57946a5188681e2f9d997b0741f50392c547a2208d59153334b1d71ead |
| 926 | 11102 | 1 | 00011 | 4 | 0.516407669 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 13f735ae2f9e612c585fef2fcaf1303d2b2e7493b9859caa0b823a1074df33d9 |
| 927 | 11114 | 1 | 00011 | 4 | 0.516407251 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cfce20412e043d36b35286f95bd23e470b72340c9be28f0d69566d3a7d003155 |
| 928 | 11126 | 1 | 00011 | 4 | 0.516406775 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e3501b5ae47488314edf3f1a05083e7c2b0466dacc476e7e31ceb7c3b1bf407c |
| 929 | 11138 | 1 | 00011 | 4 | 0.516406298 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 15491342bb0b7126bc4701f7141aa70d8598c5a09ce3eb14b364aa80845f63e9 |
| 930 | 11150 | 1 | 00011 | 4 | 0.516405821 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 714f83de58249a0e9d3a0e338de6299dad26757a28b616d08e7d0e73bc78e46c |
| 931 | 11162 | 1 | 00011 | 4 | 0.516405344 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 21dc4c48230ee543c6588820762f28edd4f10cd4825d5bb4bfbad039b5a48bc1 |
| 932 | 11174 | 1 | 00011 | 4 | 0.516404808 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5df19a4f189ac66106b843a4ae8ea1ab2001d9565ec3220507012d94cd4de8df |
| 933 | 11186 | 1 | 00011 | 4 | 0.51640439 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 580c35d9e3008b4d447829c640ab63a485f4b7ff63e0d4ecabe2cf7db21fa550 |
| 934 | 11198 | 1 | 00011 | 4 | 0.516403854 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 66a2b9bb2e935f5841b64eb282506afb92f9b3306610b7d024c0e2da32854f35 |
| 935 | 11210 | 1 | 00011 | 4 | 0.516403437 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0fb4df08068535d5e91152f89bb62205a925d767a5beeb18b515e5050d29adc0 |
| 936 | 11222 | 1 | 00011 | 4 | 0.5164029 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4d555f9731e12c50ca85a4e12de5fd29e2e2e2b054ee3c44c6086f67d3cb43b7 |
| 937 | 11234 | 1 | 00011 | 4 | 0.516402423 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 52e9ffe9e2c01556ab4dccbbba16bbeb5606fb4bc7cd40e17e8446f1ec913aba |
| 938 | 11246 | 1 | 00011 | 4 | 0.516401947 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0611b5f772833c7ea0b639ad1a2b303b7437a9adf2126c346f021ecc610abdf4 |
| 939 | 11258 | 1 | 00011 | 4 | 0.51640147 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9c150d6bb28eb662dcb634286ffcaf82bc219fce6a2293581a2dec28599d1014 |
| 940 | 11270 | 1 | 00011 | 4 | 0.516400933 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 42c1c83899668cff586a36982a88ae3cbccd85cfa59e7fd0e917c8f87f8ee6f0 |
| 941 | 11282 | 1 | 00011 | 4 | 0.516400516 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d6829b5dd4a9f1f8c7f2796a59ac27354a7398360c540b39166adf86c232ab6f |
| 942 | 11294 | 1 | 00011 | 4 | 0.51639998 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0f77e2f9e843c5c84fb1089e3467b2364175ab6bbf59c418ec2797b069314632 |
| 943 | 11306 | 1 | 00011 | 4 | 0.516399503 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 33f7eff206978bc0a7b0abb586d982a46ef7d84129ca593f52bc96c6794674e5 |
| 944 | 11318 | 1 | 00011 | 4 | 0.516399026 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 468ea37b05e7952bcd12c3bbd0961a41a0393a29baa1424853b8ca2e611a777d |
| 945 | 11330 | 1 | 00011 | 4 | 0.516398549 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 57b02e61782a9ba6dd11c6cc473d54f9543c121dd2a1f523e27ed45797f9effe |
| 946 | 11342 | 1 | 00011 | 4 | 0.516398072 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b54475fe1a9a8c7045c5b8d32a215bc4e313af03af96117355e6ccbd19a5d2f4 |
| 947 | 11354 | 1 | 00011 | 4 | 0.516397595 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 69b8c04b4ee508710340ad333ecc7778ae83f5a2c45ef7d66f7ed5a27c3e753d |
| 948 | 11366 | 1 | 00011 | 4 | 0.516397119 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 74d0a7ee1814411007d45ec615954302b3d3bf977d659eb82619f7fb6cd82557 |
| 949 | 11378 | 1 | 00011 | 4 | 0.516396642 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8f0077c530322b475b958856248ccc0e4bf78d079157feb741a3bc5c63aea582 |
| 950 | 11390 | 1 | 00011 | 4 | 0.516396105 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1efcc30f4b97b668c51ab4366ff68e728bee0d90d8b6069c88f43a81fcbe7cfb |
| 951 | 11402 | 1 | 00011 | 4 | 0.516395628 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 86aa646666ebf466bab1299f654099340710beba19625234adab539d51040954 |
| 952 | 11414 | 1 | 00011 | 4 | 0.516395152 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 51c3dd453cb9b3d60e17b743e6953010d6f3798495f2d7d853f3e3b14731f963 |
| 953 | 11426 | 1 | 00011 | 4 | 0.516394675 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0102c03d6bf9df335fce320c7752ea2d89bbf3852d1085ee630732117a0ea282 |
| 954 | 11438 | 1 | 00011 | 4 | 0.516394138 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3b8a1162593ad10572c82d927438c581dcda0b19f4463d46c45910ba02507203 |
| 955 | 11450 | 1 | 00011 | 4 | 0.516393721 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c3da9c6accebc04e5150d302496c93bd146f38642fe77a7895645de7910b9e09 |
| 956 | 11462 | 1 | 00011 | 4 | 0.516393185 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ef98d73494f55a9b01b06f3ba392f14847fde539b9796fc5c39456afdd9f0cc7 |
| 957 | 11474 | 1 | 00011 | 4 | 0.516392708 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f097c1cabab9cdc7a2d19a7f8634afdad7312560cbb6202337bf7622e1023aaa |
| 958 | 11486 | 1 | 00011 | 4 | 0.516392231 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cca14d209b0e78a426237a8f7cfc6a6abe7c65e08b680bcede01227d0c00cafa |
| 959 | 11498 | 1 | 00011 | 4 | 0.516391754 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5503638df8a9e16e99d82ce5e1145b4630ee99ae2afa770322a5d7b22d5a75ab |
| 960 | 11510 | 1 | 00011 | 4 | 0.516391218 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cbe044ef1e2a5efef8d7b3d8bd3ed1256a00e0a308cefd41a8ae8c47fe5c1061 |
| 961 | 11522 | 1 | 00011 | 4 | 0.516390741 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a42db6a1d4de04fbb61062a9019970a379a20aafbcf50634a579ea1eb81d4ab5 |
| 962 | 11534 | 1 | 00011 | 4 | 0.516390264 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 62f2a77dfc3be352026dd2998e0ec6b0d1379f658f54e77369bc6c3009806e1e |
| 963 | 11546 | 1 | 00011 | 4 | 0.516389728 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3208030d48c6ea57dc30995076155702c1a9c76b7e201e5e9b81450c9f789341 |
| 964 | 11558 | 1 | 00011 | 4 | 0.516389251 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e940c117b915eeb9a44e2b420fd6a2459c94469bf9a2f12f844bdd8895f5b703 |
| 965 | 11570 | 1 | 00011 | 4 | 0.516388774 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6f7c8cb10ba25dfb7986c2e1cd44f2ac8f51f8c630f3487243b53e46437266ab |
| 966 | 11582 | 1 | 00011 | 4 | 0.516388237 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | eddc6254cd2504e172e0155e8b616a3358115b9887343fa624896387a5f28d65 |
| 967 | 11594 | 1 | 00011 | 4 | 0.516387761 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0057d940431f0a168aacc79d2f865f530312cb04e80f9fca9daa5d6b7e339e5d |
| 968 | 11606 | 1 | 00011 | 4 | 0.516387284 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 606c2d3b26a1dcb5a53c922380f3ac930362b5c261e6aff0d32fcc95546cf82d |
| 969 | 11618 | 1 | 00011 | 4 | 0.516386807 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e0399feea5b648c8cf436d171a481b2522052631dbacc54631093d23303115db |
| 970 | 11630 | 1 | 00011 | 4 | 0.51638633 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | da0ecc19e6e69cf717e5a6ca3a7dc41b2750cf7a6e3b516dc11e859395d4c92f |
| 971 | 11642 | 1 | 00011 | 4 | 0.516385794 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9f69726ed7ea0c959a6bd7c605688d53bdc9bca6670dd8008b2483716c5c78bb |
| 972 | 11654 | 1 | 00011 | 4 | 0.516385317 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 962e683deaaa324358e8c994fdf0141032d8ce899954aa97dcaef39f13595894 |
| 973 | 11666 | 1 | 00011 | 4 | 0.51638478 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3d916795206ae09d09ddf3d5339bc8311f9ea486fffcfbfeb008646fa450e487 |
| 974 | 11678 | 1 | 00011 | 4 | 0.516384304 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 319ba2a06836e6a09682befc92ef2c709f6e1325790c01faf80dd54ec3aad215 |
| 975 | 11690 | 1 | 00011 | 4 | 0.516383827 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a3feb5147f30686e3f49ec3b8b52407fb3bbb2187d42bb4b440172269e20ae5b |
| 976 | 11702 | 1 | 00011 | 4 | 0.51638335 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d3b8d8fe02a381c36ec5e94d8e053a8198de85b6f26f500fb5c783316d070d38 |
| 977 | 11714 | 1 | 00011 | 4 | 0.516382813 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 612db5da05d7f565ac297b3dce8daf076b6adcb296543d6964437a6a52482d77 |
| 978 | 11726 | 1 | 00011 | 4 | 0.516382337 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b11b668d337679b87c00157ff0e0a94ffd3b1111b7dc7a3fb99d5b936fc8ccef |
| 979 | 11738 | 1 | 00011 | 4 | 0.51638186 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ddf6b36bf02891a96f2c2c7a6a833ac2cc25322590826f6f330c5a3d9d3bc985 |
| 980 | 11750 | 1 | 00011 | 4 | 0.516381323 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 66117905de0e28ec90545bc0176e75282af881300784a70d0acd7b30fbe42333 |
| 981 | 11762 | 1 | 00011 | 4 | 0.516380847 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7a91c396428968c71fdb1cda7b8dc6c5b236a62dd61d3a87f28352cd51add54d |
| 982 | 11774 | 1 | 00011 | 4 | 0.51638037 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 66d2d726a42290aed33d4e4260b972fd4faba80745d1b71993712f87ea4f51a2 |
| 983 | 11786 | 1 | 00011 | 4 | 0.516379833 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1bbd10a6daa0062c1f2233aba3d0cc4b8201c10a8b986d7d9e02fcd8b65ae563 |
| 984 | 11798 | 1 | 00011 | 4 | 0.516379356 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d8d3f5683961da132ac4ffba023ac1a481c06b63199567ccdafd971e117877ea |
| 985 | 11810 | 1 | 00011 | 4 | 0.51637882 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f8668b727e040b6652ff789b732eedfd80c527307d310d2c766f8fe3104769ef |
| 986 | 11822 | 1 | 00011 | 4 | 0.516378343 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 21eda90c83417b47e9d831534d069bcf29e1a40898a0c71d8f6f7835f7577e4e |
| 987 | 11834 | 1 | 00011 | 4 | 0.516377807 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 131c12ee9735d3495963180052e758149fd619c99adce202eaa8608af7303d3f |
| 988 | 11846 | 1 | 00011 | 4 | 0.51637733 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 006913243ad4dd566e90ae21007a922c947a77996e6c9ad27884bbecdfcd35cd |
| 989 | 11858 | 1 | 00011 | 4 | 0.516376793 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c01ba3aca2bbb4297284eeaceb0f16830a0fd68c14f01bd0336aee154da1aac2 |
| 990 | 11870 | 1 | 00011 | 4 | 0.516376317 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 01a4dcca77b304db69e602feb7a17c6c543422b3a05303466638b3a74f471343 |
| 991 | 11882 | 1 | 00011 | 4 | 0.51637578 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a673253ea9864ef8731a41925e39c80b18ee6bf9afbdda31255941f97e3ffc91 |
| 992 | 11894 | 1 | 00011 | 4 | 0.516375303 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e049e7158114ba08bc5c1506c88f805c086c5c7410bc214e33e03a1349d312c1 |
| 993 | 11906 | 1 | 00011 | 4 | 0.516374826 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 51d6b1e2ace0874b9cd5aa46bea48487ea568d01eb3efcc30e5ce570214b2181 |
| 994 | 11918 | 1 | 00011 | 4 | 0.51637429 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | fb9a2425ee4e619be7c7a2a1630a83777062f94452d3da2a5c0e6b0e661d05d9 |
| 995 | 11930 | 1 | 00011 | 4 | 0.516373813 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d726f0ddccdaa3d0d77733b25cb7fd98db75e9334e3275137fad6dd02c73ba5a |
| 996 | 11942 | 1 | 00011 | 4 | 0.516373277 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 461ea65288767d6574b569f1a9c40ff6b76d6552dcc7c3808368b724ee231425 |
| 997 | 11954 | 1 | 00011 | 4 | 0.5163728 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a8e56c7df2ce81c218bf758e471805a3beccce08eb422d932ae96607fabf5d50 |
| 998 | 11966 | 1 | 00011 | 4 | 0.516372263 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | dd9617e848daaab04d9d2fdc2fabeb693e2cfe49d3e6d0394b21ee54665a2e47 |
| 999 | 11978 | 1 | 00011 | 4 | 0.516371787 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 587975c4b6869767e4b4f03b023b11a7bf947376229f5216f05aa338fbd895a4 |
| 1000 | 11990 | 1 | 00011 | 4 | 0.51637125 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9755c49c35d047114ddde376e3f7dd79772c561cfc33a1afe4f2db9c7dee48ee |
| 1001 | 12002 | 1 | 00011 | 4 | 0.516370773 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | eec8bb63b3d9ac2e45f7c5dc1f978ee2e524222346b6389ed67b0a487aef4faa |
| 1002 | 12014 | 1 | 00011 | 4 | 0.516370237 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 59bafa7a0ee36aa365edb32230dff1eaf01da26fa352f615c20469d8cf48f273 |
| 1003 | 12026 | 1 | 00011 | 4 | 0.5163697 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 479624ca8e0a96dd1e1369acb9454874684f87a249d799669480ca431b74b2e6 |
| 1004 | 12038 | 1 | 00011 | 4 | 0.516369224 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 002a3df8717823093478d9c9e39ce30ed2f8689edde2216b5684cf901887176c |
| 1005 | 12050 | 1 | 00011 | 4 | 0.516368747 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 31274f2d547e2d7bc7fa18910b2aade6c0af82b6e56d75ed72d6b96b1158997f |
| 1006 | 12062 | 1 | 00011 | 4 | 0.51636821 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 821101956a073211ac789c39b47af4e6e027bfacc06027033eac09d7a2ff297f |
| 1007 | 12074 | 1 | 00011 | 4 | 0.516367674 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b137dd3c0c6fcb440429e58a427859f100a9c2334636d1456291837b3337d5b1 |
| 1008 | 12086 | 1 | 00011 | 4 | 0.516367197 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 847b79f1f623314d999a57771c708b9851c7115b6558533cf7b7eb0abcd56cc9 |
| 1009 | 12098 | 1 | 00011 | 4 | 0.516366661 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a667900360e59fcb1b9b76dab55b0d29f1386203683cd744b466bf77d6ffa5df |
| 1010 | 12110 | 1 | 00011 | 4 | 0.516366184 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e197ab48a52a5ff6b3f8b1cd4f54b5116c37d30ebf07e5801af24f597f63c5e9 |
| 1011 | 12122 | 1 | 00011 | 4 | 0.516365647 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d2d48621289090ff05c00402257eabf00409b481875d23b10796030a9b42d3fe |
| 1012 | 12134 | 1 | 00011 | 4 | 0.51636517 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cedbe533245dd4714efbc76dcb45f7944fbb7f9894046bcccf274066f402e89b |
| 1013 | 12146 | 1 | 00011 | 4 | 0.516364634 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 390524347966697dd6f045c2c2407349133c39b289d33f25c797d44b703789ef |
| 1014 | 12158 | 1 | 00011 | 4 | 0.516364157 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e5c0e07a0b8cbb472f68cdb9b5e428495d191f5b7447fb4f9fd542a8f1b3e400 |
| 1015 | 12170 | 1 | 00011 | 4 | 0.516363621 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cc82b23ecccc8fcdd6952444c2622a25f11b81a0d7d799b59b3c6f4c7c429c0e |
| 1016 | 12182 | 1 | 00011 | 4 | 0.516363144 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 600330f697074aa9921c72fef6b6bf1ea333f98337d9a626a9874389fba36063 |
| 1017 | 12194 | 1 | 00011 | 4 | 0.516362607 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9c15e5ade1b034849ba721c2e168e9f3d4c9ed458b8c671cb710c11901d7257b |
| 1018 | 12206 | 1 | 00011 | 4 | 0.516362071 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7de4e1779fca2c0654ee7c907206558722bef6110dd7a203289b018c87a27d5b |
| 1019 | 12218 | 1 | 00011 | 4 | 0.516361594 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 383702e27ab558c276f38d16c9fffb35fcddb2e22083f1616e0870a2a00cf295 |
| 1020 | 12230 | 1 | 00011 | 4 | 0.516361058 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ff34c8488d060a34b23570548cee1bf0ecd87ecbdbdd610ec91d0465dc7906ce |
| 1021 | 12242 | 1 | 00011 | 4 | 0.516360521 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 393f7d961ccd7fadcf5c51f615f56457f19408df6a90e70009608d2ed7c23239 |
| 1022 | 12254 | 1 | 00011 | 4 | 0.516360044 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 80ca02cb3ffb524cdbc86701e8509ac3a164a933f989f33748fbb6e91e25ff17 |
| 1023 | 12266 | 1 | 00011 | 4 | 0.516359508 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 64bc2d2378df703f277ccf07bbde319f3eb272b1f0dba1785442545bdc1b0f69 |
| 1024 | 12278 | 1 | 00011 | 4 | 0.516358972 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b322fe3cccb2d83df51a6ef93c08d87af58b79feb418ade3156ba8670ee59555 |
| 1025 | 12290 | 1 | 00011 | 4 | 0.516358495 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1f827a93463391461fa6532e2d33ea984a1dcf7cc37adb776fa421bfb006d965 |
| 1026 | 12302 | 1 | 00011 | 4 | 0.516357958 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 916036b3c6f7b6ea9c752109cb82681fa6948f060774227a8c6e5194ce664c9c |
| 1027 | 12314 | 1 | 00011 | 4 | 0.516357481 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 17168590cee76a9e23917aa332700f87d764407d2c24ce7dde63fb12f1d4cc88 |
| 1028 | 12326 | 1 | 00011 | 4 | 0.516356945 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3ce0b3798c46033540d4192863dcaf722c1dd2f9b19e8b6cb5248dfbafeb612f |
| 1029 | 12338 | 1 | 00011 | 4 | 0.516356468 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 396d1c6fa475187cf20208aec5dd439ea445292335eddddb533c495b8027d475 |
| 1030 | 12350 | 1 | 00011 | 4 | 0.516355932 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4b61db501b8478e4105e88d4d0059b829727c21352dbb13d881f43f904ce1b38 |
| 1031 | 12362 | 1 | 00011 | 4 | 0.516355395 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | fffb759f9dfd6e6d04ca540b9f492052a8ab9c6492955defdff55805897e0f1e |
| 1032 | 12374 | 1 | 00011 | 4 | 0.516354859 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cc01dfd75b1b535ab69d46cf76af9b6d297ec8144de4ade9e36592ee079c4d7c |
| 1033 | 12386 | 1 | 00011 | 4 | 0.516354322 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a3fc1325324599b921807daf6865547e28165cae484b3631c66b3536e035f916 |
| 1034 | 12398 | 1 | 00011 | 4 | 0.516353846 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7a3a8d479b35c216f5b65b61ea1ab775bda9d0ff3b61d511dbfc793f2ee2f2cb |
| 1035 | 12410 | 1 | 00011 | 4 | 0.516353309 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 84ae08992b1558df955f9b741e664b58c8d6f5e455fffc988f909b1b5881be3e |
| 1036 | 12422 | 1 | 00011 | 4 | 0.516352773 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9df582e74e7774e173293b86fc05cb4d34732b9345d8796d130b5fe67c172d2b |
| 1037 | 12434 | 1 | 00011 | 4 | 0.516352296 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d2893b88e241b77ca9815cbe6fe74b026d3b362b34f899d868190df57fba1b21 |
| 1038 | 12446 | 1 | 00011 | 4 | 0.516351759 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e24acc5fcad9c50f705c11698ef2666c676787d844f9204db68db5667c55c4b3 |
| 1039 | 12458 | 1 | 00011 | 4 | 0.516351223 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 65b0db653aaab9578289f538cb44de6e5ca05f565326d8535a7036d87db90603 |
| 1040 | 12470 | 1 | 00011 | 4 | 0.516350746 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 56d691358d814d0e21d9bab0f76e776afa96bc789c111b04fbf25a4a5829f714 |
| 1041 | 12482 | 1 | 00011 | 4 | 0.51635021 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 2d6ea0aed9dd221b7661a4d87382056908b825692e9478e7eb2487ba8cb95b1e |
| 1042 | 12494 | 1 | 00011 | 4 | 0.516349614 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d463ba50601d2aee084a7562648668662276d26dd710cded3fe1f1643834eafb |
| 1043 | 12506 | 1 | 00011 | 4 | 0.516349137 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 480499cbb720592c773b66539b7ba4472b8d468eee567a66b9e0ab8573b11483 |
| 1044 | 12518 | 1 | 00011 | 4 | 0.5163486 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1a5db3aea5b204c64e982617eeb22e0308ffa4dd76d702046a45fcc77c32a4fd |
| 1045 | 12530 | 1 | 00011 | 4 | 0.516348064 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1c67e58e43730724136f2e39f44836f64a8d7e04d99d81efd1fe4238b31c7d39 |
| 1046 | 12542 | 1 | 00011 | 4 | 0.516347587 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3a9aa260220f3962b5a499b66a05d3d55bda1d16da3d515ca5355dc6b17a1203 |
| 1047 | 12554 | 1 | 00011 | 4 | 0.516347051 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 04945c1876f5481df4f00d108975fb57ad9de4fdfc3bc4cd6de597554b0999f6 |
| 1048 | 12566 | 1 | 00011 | 4 | 0.516346514 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7265a96976b0d7e65d09341a9684959bef3d6b299f37d5869bfe41f856cbfcc3 |
| 1049 | 12578 | 1 | 00011 | 4 | 0.516345978 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a641ed734d17dda55673d41a94405161a05bb90c2e4c6db83cde795dcf2599b0 |
| 1050 | 12590 | 1 | 00011 | 4 | 0.516345501 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b5ba604339960fa9f4e91fad689c8b388c682159185d02b2199ee66fa8b46f59 |
| 1051 | 12602 | 1 | 00011 | 4 | 0.516344965 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1bd83086a06aeb29974ea8a3f21e28867d0bcd12ef31b95e8b9a05be921b68bf |
| 1052 | 12614 | 1 | 00011 | 4 | 0.516344428 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e43ebfd0e71b67f04c00c0afcc8f2eab5366053f029a7642d8e6fd1c6f40e1eb |
| 1053 | 12626 | 1 | 00011 | 4 | 0.516343892 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 83e7287415e119635862fc6aff6cc6f92022c8754eeb8e4632ecee3415ff1763 |
| 1054 | 12638 | 1 | 00011 | 4 | 0.516343355 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e80b68fa3dd94e63b8465701bbd6ab870881759ef4ae5ae138c465584a55fc2d |
| 1055 | 12650 | 1 | 00011 | 4 | 0.516342819 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 05d55f23bb1babece222e72b111f382f05b4d5367b18f546e05346ac82933a33 |
| 1056 | 12662 | 1 | 00011 | 4 | 0.516342342 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d4aaeb90cac23342108b3a84b70fc850d77d064c843bcbd1b8e0024843dfeece |
| 1057 | 12674 | 1 | 00011 | 4 | 0.516341746 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0457bb24a5cc4d95b1e5686a64c7ca2106d5fc34edfce8ab5d461687313475b5 |
| 1058 | 12686 | 1 | 00011 | 4 | 0.516341269 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e86e3eb870e0dfb171ffb309592bf16d3551ab473b039fe414d843ff917f4143 |
| 1059 | 12698 | 1 | 00011 | 4 | 0.516340733 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 94b010c40f725d24600683561cdb906f543b9e973f57bfc418e47b84f740cac3 |
| 1060 | 12710 | 1 | 00011 | 4 | 0.516340196 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | de75af68d4c9dfc92e420cde5d63ee238fb7a16dd7cb0b9518d6f9c07850dcf4 |
| 1061 | 12722 | 1 | 00011 | 4 | 0.51633966 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | afdaec6ec1852bedcc82c20cc529b704bb8d2c0c16fa6bbd5f69cddc9af94441 |
| 1062 | 12734 | 1 | 00011 | 4 | 0.516339123 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f689373d69dbfaf35e767a7891c8ff316144565286cd18fb07311c775d675a5a |
| 1063 | 12746 | 1 | 00011 | 4 | 0.516338587 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bee5a929518ba933fa8b823edd17dcb6f9a4edd6c194d8b110010987bfd47370 |
| 1064 | 12758 | 1 | 00011 | 4 | 0.51633805 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cbb3ce1d4ae4f55882738d658cb8673d880583a77d8a447deb879d0f905d400c |
| 1065 | 12770 | 1 | 00011 | 4 | 0.516337514 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 360524ceacdd896f69da4e6727adf2e294a0d67c00d6ebe6de9f12f42b965a45 |
| 1066 | 12782 | 1 | 00011 | 4 | 0.516337037 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9822500dfab3080ad60eb5a81c258addc10e753e628df56b11a3a567948f5955 |
| 1067 | 12794 | 1 | 00011 | 4 | 0.516336501 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b0e57a053d652efd07cc150c98c3fff345b0d2a42d2c0d5c8a6419aaa1d9bcb4 |
| 1068 | 12806 | 1 | 00011 | 4 | 0.516335964 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 17bc9e2c4d50f0a843d6709d4303ef22f66cc94cd811e4c5eb69ce7bd0364e7e |
| 1069 | 12818 | 1 | 00011 | 4 | 0.516335428 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 079678ec1c5fe5c8bdc3c649b9f613c23ce1f3f22467d32b8084e2a5a043d460 |
| 1070 | 12830 | 1 | 00011 | 4 | 0.516334891 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b57b6be3abc388a4c673c7a95e8dc3daec382ddeb2710ddbcf0af0329785ec9f |
| 1071 | 12842 | 1 | 00011 | 4 | 0.516334355 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 81a93af15416c423ca031050b081b220f49dbf927e195bfc31a743174528190c |
| 1072 | 12854 | 1 | 00011 | 4 | 0.516333818 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ea5073056673983fa0d81118f0887ce7750f770dee7622f61eea5873e157a5c6 |
| 1073 | 12866 | 1 | 00011 | 4 | 0.516333282 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e4c127b6676772221e8a5bf75431f7c65a6c434a6545208e6c1ecad391f34ec7 |
| 1074 | 12878 | 1 | 00011 | 4 | 0.516332746 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 287237c2fd0a089ed7590ebe84f7cfd394183f0a94bd0c06433590990ea1f59b |
| 1075 | 12890 | 1 | 00011 | 4 | 0.516332209 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5233ac8430086ffcf7714a5c075ea0d60a01c3d5e0c9a7687a28d89de65d0497 |
| 1076 | 12902 | 1 | 00011 | 4 | 0.516331673 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bb5345b5d979a9389a37f52c37f9d67e7bb900ba551f98d39fa65c56016e57a4 |
| 1077 | 12914 | 1 | 00011 | 4 | 0.516331136 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5ca3a541f28e18dcbda22b09d6a4ba7fef4507405e8e318228e26f164ae541ce |
| 1078 | 12926 | 1 | 00011 | 4 | 0.5163306 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d9a5d3a364cc79309efb9500bcc92142f2a3eca44ac6d97227fcd88927b9daac |
| 1079 | 12938 | 1 | 00011 | 4 | 0.516330063 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 65249db914ac2540b972f767a017379a7616c451db160a7830e7fa584cc6f5f9 |
| 1080 | 12950 | 1 | 00011 | 4 | 0.516329527 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8f6c06e5ccc1176da4f3c8826dbe9691754265586eff3ae75092f82014a80f75 |
| 1081 | 12962 | 1 | 00011 | 4 | 0.51632899 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 64d30c3a52ff79cf4421703cbe06bfc602ffd2ed9e2b920e97720112d6dbd63d |
| 1082 | 12974 | 1 | 00011 | 4 | 0.516328454 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | dcf6ec67ae06125bb79dd6a548df040b88cb7f81388dfd2bcd2c30e17332c902 |
| 1083 | 12986 | 1 | 00011 | 4 | 0.516327918 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e8d26e9141959838e4f0b8b91b6c09df6df89b0cf6bb8e033f4ac5f87d7d4a98 |
| 1084 | 12998 | 1 | 00011 | 4 | 0.516327381 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 246dc9d72eef6a84b2608261846fd911de22e7ad928f07f28500f3bd4f4060ee |
| 1085 | 13010 | 1 | 00011 | 4 | 0.516326845 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 322c1c542c7355262f5c08e41160054d5b0bd2809cabfcf972a3fdd8babff75d |
| 1086 | 13022 | 1 | 00011 | 4 | 0.516326308 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 62dc9ef48b6ae93c4e80866584aabd1bd135b690112f9854b21f3e03747ce7ce |
| 1087 | 13034 | 1 | 00011 | 4 | 0.516325712 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c92d8382bd9621dfd4d11dd053ff0600323ebc84fc3288fe7c990a87ab26d58a |
| 1088 | 13046 | 1 | 00011 | 4 | 0.516325235 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 40d18f16817f940609a88a624a07d73b50bd8c5e0c2c81f2027cf2f3ea575880 |
| 1089 | 13058 | 1 | 00011 | 4 | 0.516324639 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6d3ea886f4d380338582462eec09d2bd7bf834a3cd0c66fc7f67bf85842affb7 |
| 1090 | 13070 | 1 | 00011 | 4 | 0.516324162 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | dcf81ea015e3b67884bca579f54ca9779a01378f49d239ab1e9ae54be8e988d2 |
| 1091 | 13082 | 1 | 00011 | 4 | 0.516323566 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 386474909e43f3ce820e53775589cf9a34658705efa16c1f6cdac4313b89af3f |
| 1092 | 13094 | 1 | 00011 | 4 | 0.51632309 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5f8137dc60ca4a6c64d6f95e98cd27a18fb029f8847b1b233365e3375ebeaf0c |
| 1093 | 13106 | 1 | 00011 | 4 | 0.516322494 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bc048f9a2943f5d9e42b68d444d21324d5cdd6432812fe49a0adf8b6278b4e90 |
| 1094 | 13118 | 1 | 00011 | 4 | 0.516321957 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b7b5784ada12b14dc76d0dd23789c3df0e7a7edfe77d5c78a4aa73eb8d8647ae |
| 1095 | 13130 | 1 | 00011 | 4 | 0.516321421 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 38b99c18d15e36f553e0f08cf391ca46c11c16fb657c12031a87f598e4bd1f70 |
| 1096 | 13142 | 1 | 00011 | 4 | 0.516320884 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f5ae51146f5a2fca4a5277829d243eb80bd4cc7b534a82182880da8cf8ddc438 |
| 1097 | 13154 | 1 | 00011 | 4 | 0.516320348 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 73b713ca0ca5053697d511bb4b70b5d9d6c264b562a339f59846f7dabbba8531 |
| 1098 | 13166 | 1 | 00011 | 4 | 0.516319811 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 19135f2321f6cedebe815bb71aa29cf8cf5bdd72bde6da467edd5f319e969985 |
| 1099 | 13178 | 1 | 00011 | 4 | 0.516319275 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | af2202219613e72b1b94f02d207e279b94073523b8a44c0899549dfb821630e9 |
| 1100 | 13190 | 1 | 00011 | 4 | 0.516318679 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ef7d851688908b69d676f8e11928afaf31aa7e2579357839d714ab081e172436 |
| 1101 | 13202 | 1 | 00011 | 4 | 0.516318202 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9896fd19cb14b15c034aa55c39f2bd5a05e9da888c97827bb1e1e409ef6abb09 |
| 1102 | 13214 | 1 | 00011 | 4 | 0.516317606 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 2833577c82941b79064e4f5fa3c89fb96b641ab33c4cc348dba7424609bc9fee |
| 1103 | 13226 | 1 | 00011 | 4 | 0.51631707 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b77571686d3a2bcfac360a12ad243e62b8d4ded8c6771dffdd4b8842ea37f9be |
| 1104 | 13238 | 1 | 00011 | 4 | 0.516316533 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a5806e708634fa5f8cc24b7816e60ae1943447123943e6bddc56c4adc3d57b43 |
| 1105 | 13250 | 1 | 00011 | 4 | 0.516315997 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cba35f00142a5440113ed0117cf06f5af0c3bc82ebcfbfa139aaf5c81cad7f30 |
| 1106 | 13262 | 1 | 00011 | 4 | 0.516315401 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b9f98c0451d4d46c862a5b48ed8aee77482b11c7235ecda146a01bf68e92e3f6 |
| 1107 | 13274 | 1 | 00011 | 4 | 0.516314805 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5249fc1b3ace025e699c469050841cf2db56bb5a0cde268ba19d65eb42b9f379 |
| 1108 | 13286 | 1 | 00011 | 4 | 0.516314209 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8962d27876311c1fb4d49abc00b09228e80b4e018c92cc44b2d0ab23c3d9d6bd |
| 1109 | 13298 | 1 | 00011 | 4 | 0.516313672 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 50275d04a1337cdf1462ffdf18b44e0bb3aa95151e0ec4cc716fac88e8ab9f73 |
| 1110 | 13310 | 1 | 00011 | 4 | 0.516313076 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cc303ae048c72e61edb26d87da21276335c62c93595f5dd27ea848b412d43c84 |
| 1111 | 13322 | 1 | 00011 | 4 | 0.51631248 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f89253919c3f5b581724de300a5af5cf28b66875b9fb95f4172c7ab622da1370 |
| 1112 | 13334 | 1 | 00011 | 4 | 0.516311884 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 66013d15f12df55e685d9e7e1b79c2a2c72c16555fef2996b4a67161a6ef5781 |
| 1113 | 13346 | 1 | 00011 | 4 | 0.516311288 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 66293728c5df901de9143f7b7dba413a2c078b4af66a85208ac27df507e35e9d |
| 1114 | 13358 | 1 | 00011 | 4 | 0.516310692 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c0dac435bfd9f656e23bbb381eef6ca15e1ec89a1afa7738fb3512dcb5435793 |
| 1115 | 13370 | 1 | 00011 | 4 | 0.516310096 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3321d65b40f4ca8dfbf5ee0411aa30444ba2b3a4759ec8883b0530712f72abf6 |
| 1116 | 13382 | 1 | 00011 | 4 | 0.516309559 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 2988e1484050605535007a0cb7946fc08690b34dfb8436fa39c553192aea37f0 |
| 1117 | 13394 | 1 | 00011 | 4 | 0.516308963 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0ba622a5b74f9f5695eb9dc6bafceadbaefa594fc31ee99a28b2b673339055bc |
| 1118 | 13406 | 1 | 00011 | 4 | 0.516308308 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 56314773b1adfb5361e6aba3400c0107c3231e07843de2d6362fbfd3ce850ab2 |
| 1119 | 13418 | 1 | 00011 | 4 | 0.516307771 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 828c92afa3e747aa45619e594c933ece7799337745db42e909c9877df69dbebf |
| 1120 | 13430 | 1 | 00011 | 4 | 0.516307175 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9af7a6ac78bf9d83219aee4fe7ac26f13434c23bd478b33cb5b3c9cee4b815ab |
| 1121 | 13442 | 1 | 00011 | 4 | 0.516306579 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b0ecdafd56f23cdf3240c245e4b3cf26034b665494385e359720a5753a878fd5 |
| 1122 | 13454 | 1 | 00011 | 4 | 0.516305983 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d9e56086c5da6128e311512fefeff8e3fe9cf2470df6e40af64c5acf909d172d |
| 1123 | 13466 | 1 | 00011 | 4 | 0.516305387 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1fceb69be4be89f36330e05bfaa76cda5b7c84308ffb494849b90b6285967f35 |
| 1124 | 13478 | 1 | 00011 | 4 | 0.516304791 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 334e0eab6c5c3d9f8e6885b104af074bd2ee9c0d51d4d2d2259a91b130a15d91 |
| 1125 | 13490 | 1 | 00011 | 4 | 0.516304255 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9e512838f83c420855b8d2f5bbeef705efcf6bd26c4377cd160b2c5e31828d76 |
| 1126 | 13502 | 1 | 00011 | 4 | 0.516303599 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c7973da196f8e29d13570353627f042674cb1bf9e2358584ed5bc63c00f7faec |
| 1127 | 13514 | 1 | 00011 | 4 | 0.516303003 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a8795ce1c6268f930a68e1fee1a36e41628ebfd6f403492ce182365fc6472136 |
| 1128 | 13526 | 1 | 00011 | 4 | 0.516302407 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f249707ab43cfc74a223b8d6c7c3c9e5e9783d460732660fc9fbaee3b5d06348 |
| 1129 | 13538 | 1 | 00011 | 4 | 0.51630187 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c1f744efbd93711c596201119f5b192b0d550c9d09518a0a2487250c8908ab41 |
| 1130 | 13550 | 1 | 00011 | 4 | 0.516301215 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | effc1593dff343a31c34ee237c02ef9d39840f758dfa8221c0de29bac186ebe9 |
| 1131 | 13562 | 1 | 00011 | 4 | 0.516300619 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 65f5f741d93480b7925f47c0f85bd9fc3a8045f75987320d457485dc2e293b90 |
| 1132 | 13574 | 1 | 00011 | 4 | 0.516300082 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ce9a8e83a527f9a0f32dbc7800a0a5fa3c1e9479f7afd5ed9bffdca1d75eb377 |
| 1133 | 13586 | 1 | 00011 | 4 | 0.516299486 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 64cb4f4a7b40f318495e48cc4c3a9c0d40b5c4fcc84053f583a91866531b9a39 |
| 1134 | 13598 | 1 | 00011 | 4 | 0.516298831 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f241a4c2b50841614165e91258e165902f5309b0336c10b854456fb46f45eed4 |
| 1135 | 13610 | 1 | 00011 | 4 | 0.516298294 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | fa24695cd524c3418669505228c2a7e689204290bc3a6a3467c311c9238a746f |
| 1136 | 13622 | 1 | 00011 | 4 | 0.516297698 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a0061e517b3eb0abab6b1a1a5edcf82f52214edcd243d986cee0aa8c3e2d00b0 |
| 1137 | 13634 | 1 | 00011 | 4 | 0.516297102 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4068a282a73a4490e72e9951279620461ad592a6380d48369495d3a4aa87b5c5 |
| 1138 | 13646 | 1 | 00011 | 4 | 0.516296446 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b3cf571c1b4914608d3c1a5277dc41c4b18dd4764f85e3596e5ee1d5b861d185 |
| 1139 | 13658 | 1 | 00011 | 4 | 0.51629585 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 98cfe58f831ab846402757fc549db5ab817a313f5e977cbe3124ea82cd72bef3 |
| 1140 | 13670 | 1 | 00011 | 4 | 0.516295314 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9c09f3c175e68da430be6fc2638fa5d47d04e515706257d799c95e61b313f0ad |
| 1141 | 13682 | 1 | 00011 | 4 | 0.516294718 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d41258139586cb7ccdd09a25123ea4d69cc057127dcf234d58ac756341761b40 |
| 1142 | 13694 | 1 | 00011 | 4 | 0.516294062 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ee61a5199eae05c699640ee2bf99aa1894353648f364c44349aebf714576aa0a |
| 1143 | 13706 | 1 | 00011 | 4 | 0.516293466 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 79bd6ea54459cf1a637cda3ef30e75575581b4360e2640d110711348713fd1a2 |
| 1144 | 13718 | 1 | 00011 | 4 | 0.51629287 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 326e6cfeb50a7666eba5577ceb32a80945ef76b53d47fcc9a66e4d92d8b9577b |
| 1145 | 13730 | 1 | 00011 | 4 | 0.516292274 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a0ff9e8733146c52dcf7c55b15437012de9dbccd0fd2d7fb898e8137cad11a39 |
| 1146 | 13742 | 1 | 00011 | 4 | 0.516291678 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | af3b02461af59b1192d9e806994ac4e86833bc9076bf1ca603d43e0b651bf91b |
| 1147 | 13754 | 1 | 00011 | 4 | 0.516291082 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 499351f63d3e91cdca070f9e378abca07a1a0ead945d1630155a9344abb25b8f |
| 1148 | 13766 | 1 | 00011 | 4 | 0.516290486 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a6aad502083084d2445eb89e51d93fda523542d6993ff8162c117955e2e24af7 |
| 1149 | 13778 | 1 | 00011 | 4 | 0.51628989 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a6791d110079005db3e62986f9749c1f869c476b7d6b1a9fceb967ff4bea3b77 |
| 1150 | 13790 | 1 | 00011 | 4 | 0.516289294 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9d24d83c62378154499e8e8291f6db74cd451eb32a5fea7c571ce1742e1f2313 |
| 1151 | 13802 | 1 | 00011 | 4 | 0.516288698 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b5d8a30af518e98611ab91f4a741f41a141ec54b310112224c2c40392b528aed |
| 1152 | 13814 | 1 | 00011 | 4 | 0.516288102 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 59c64d607b31de55025dc54f870fb946b87848dfb8ee38f604bbb3b8581d8789 |
| 1153 | 13826 | 1 | 00011 | 4 | 0.516287506 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f32d0f1ead0c72154b0833a9bb5e7210ff45df2e1d604c2706ff91a80fc9bda5 |
| 1154 | 13838 | 1 | 00011 | 4 | 0.51628685 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ce7a64708567901cad248e6ea0af394b91a47f48f6935a7d66dbf5e17c49c3d1 |
| 1155 | 13850 | 1 | 00011 | 4 | 0.516286254 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9c63035d092b48777429d712b244ff27dc3020cd5d2b55833790ae29a45aa0ec |
| 1156 | 13862 | 1 | 00011 | 4 | 0.516285658 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e9564f5a0623af67786be3a0bc8990c7303f4bb0d6048baec6f24d993db2fb49 |
| 1157 | 13874 | 1 | 00011 | 4 | 0.516285062 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c3f8150fce275c2ea95ffd993ca18922ceadc18bc873da4af9f6372ec32c1e84 |
| 1158 | 13886 | 1 | 00011 | 4 | 0.516284466 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f7138d70dadc89f1c08298987931e3f86adcf1a0019494e95bea565cd74f01b9 |
| 1159 | 13898 | 1 | 00011 | 4 | 0.51628387 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c9125dda74c378076ada8d151c9cc8e5accd162e7f6b590878f516619cc864ef |
| 1160 | 13910 | 1 | 00011 | 4 | 0.516283274 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7f9a96e7131847047be1180ad9e8a89b8af0f422b852c28b4459ec19185cc8b8 |
| 1161 | 13922 | 1 | 00011 | 4 | 0.516282678 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cfc8a12ad01fb917b8f11d38027360528d6d28b13d4b1427207e8b2df07d4f07 |
| 1162 | 13934 | 1 | 00011 | 4 | 0.516282022 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 536ab394f438fde061515fa370005039a766a46b1155a00408dd0f85c9aebbf1 |
| 1163 | 13946 | 1 | 00011 | 4 | 0.516281426 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e38915f011fed56fb97ee08ccf6337236d0ff2a1566d58b4ac08ebba46469199 |
| 1164 | 13958 | 1 | 00011 | 4 | 0.51628083 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e864e2fc3034b6a2c3492791f0cc1bc5bcab9ba49e9f77220e49ab930cc65230 |
| 1165 | 13970 | 1 | 00011 | 4 | 0.516280234 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 54e53666df42cd3d16d5e4d18984889ccf0e7e84f9cbc5a2c61a3e2ae4fb29c5 |
| 1166 | 13982 | 1 | 00011 | 4 | 0.516279578 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7cd11f37de1e262d87cbe88497fe03929f4c7d528e67a1ded08872dad0fc9300 |
| 1167 | 13994 | 1 | 00011 | 4 | 0.516279042 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6e3b7ff6e9aab00bfc09b7942fc3aca1e0eb3aace302bf87fb6f969918a12e7c |
| 1168 | 14006 | 1 | 00011 | 4 | 0.516278386 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1ee96d98d742fdecc5e9b7d5733e56cda2cba0664502836dea598db5c8284502 |
| 1169 | 14018 | 1 | 00011 | 4 | 0.51627773 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1ee2c24b125ae8d7bd4932ac4589bcdb1bf2e3f292b7ba2cd82217b23d6a8065 |
| 1170 | 14030 | 1 | 00011 | 4 | 0.516277194 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 077d5974c587a022b8ac147e7c6666c95c7971cee2b3ea0a1040100abb54e1dd |
| 1171 | 14042 | 1 | 00011 | 4 | 0.516276538 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7c9e62750393c91dc38549d958278a9c939547fefd58bc27c56bf2f0b66e69a5 |
| 1172 | 14054 | 1 | 00011 | 4 | 0.516276002 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9fddfb9bf73046098e2ac8675c780ecf93297046731f2608f898370498e7ec05 |
| 1173 | 14066 | 1 | 00011 | 4 | 0.516275346 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bbf9018fcf5348a1d2379720226821c050c9b6318d3b46eca67ae7415f503fad |
| 1174 | 14078 | 1 | 00011 | 4 | 0.51627475 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 924107455bbe6a0ff1053c182ff1a59605187d32363b876b69ac420bc91c2c6e |
| 1175 | 14090 | 1 | 00011 | 4 | 0.516274154 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 19e7e77e72cf30ddf5d8d9084300e597372e5fcb46b6b48bc5b8d13e5f829e21 |
| 1176 | 14102 | 1 | 00011 | 4 | 0.516273499 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 16c9d6054a6efa5967405e89d2b92ee061549429aa5aba36d447e8ab693934fb |
| 1177 | 14114 | 1 | 00011 | 4 | 0.516272902 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | dac58e47ce01b3b6613cc7937413b818d7e5c1c1a3b3bb85b5727f228875f01c |
| 1178 | 14126 | 1 | 00011 | 4 | 0.516272306 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7b12b0d080aab6c4297175c64a5e24b99dd4b44267bc30e015469b559de6476d |
| 1179 | 14138 | 1 | 00011 | 4 | 0.51627171 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4604aecce11a458edef74cad180fafc27b83616b9dc68accb1a2bde4835e824e |
| 1180 | 14150 | 1 | 00011 | 4 | 0.516271055 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d8f08b00c411eab59c85efd2809b02c62c27a1c8b2f125bc4c8bccace4094587 |
| 1181 | 14162 | 1 | 00011 | 4 | 0.516270459 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5461a273fab0ca75356347172567e871a879755cbb0f3c0cc550e9048939cc2e |
| 1182 | 14174 | 1 | 00011 | 4 | 0.516269863 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e690c2e063c7f987ef98552f868fd2a8cee8fc72a43b8ad1bf6b84f920f2d0e4 |
| 1183 | 14186 | 1 | 00011 | 4 | 0.516269267 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c000f27fc640523533e9661143d2863146e3f91496c8d92395b80d3b3d54a2aa |
| 1184 | 14198 | 1 | 00011 | 4 | 0.516268611 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 05b83dfde61a2fb7cfe54d65550c351a1bc76c1fc6a0f913a7ee758dfc464883 |
| 1185 | 14210 | 1 | 00011 | 4 | 0.516268015 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 63c4d198ceccf0b1130ece0a58a6ea3b20878c25fb8a93b64e7a82fdcfd943c7 |
| 1186 | 14222 | 1 | 00011 | 4 | 0.516267359 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f15183d6964c78bacd1a3f242f3447f485750992c9eb8bd16d1f4f59b186b666 |
| 1187 | 14234 | 1 | 00011 | 4 | 0.516266763 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d7f0acc76a249e4f9a8b68dbfe58cf9773668ab846f9f8baad8535de977fd6ca |
| 1188 | 14246 | 1 | 00011 | 4 | 0.516266108 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6171ab8ba06d48917afd7a006688ff6a041f15b5436aa30f80d4794f913b42a0 |
| 1189 | 14258 | 1 | 00011 | 4 | 0.516265571 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5a9be99812766c71d811ab6709b5683ba85e22fc089f571683cfb80bcf6d9e2c |
| 1190 | 14270 | 1 | 00011 | 4 | 0.516264915 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 13796ead8b89bd8d948016e46f6a993774c51855fec9a60e493101939b3aa7c4 |
| 1191 | 14282 | 1 | 00011 | 4 | 0.51626426 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3e225546dec56ccb544ec03ca66866b4ae3339a16bfa1cf5487f06391bcca9e6 |
| 1192 | 14294 | 1 | 00011 | 4 | 0.516263723 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6d72df62aa7e137fbd5cab5876cd5473cf7e7f02aa18facf4fd7d7da83f62745 |
| 1193 | 14306 | 1 | 00011 | 4 | 0.516263068 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4f95e0b1fa94ae53a51c09358e63377e94aa2f96201a3ad9800edb2a91479392 |
| 1194 | 14318 | 1 | 00011 | 4 | 0.516262472 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 22d879bcc7272db89801c6c99ec3617df4e0f3b47af49ff2a1a9ea8ceac2e5fc |
| 1195 | 14330 | 1 | 00011 | 4 | 0.516261816 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 07702be20dc8a2da1aded5210c82ca5847bec5dac892fd650e1da10890bdfd14 |
| 1196 | 14342 | 1 | 00011 | 4 | 0.51626122 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 297c8b531a4c095cecdd736d1ee9f03a2918df639ea0324e7bb0990320c52030 |
| 1197 | 14354 | 1 | 00011 | 4 | 0.516260624 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 71586534636e1f12576a60847a49ae3bb839cbff70a7db8d4f75dd4c8b5bc50f |
| 1198 | 14366 | 1 | 00011 | 4 | 0.516259968 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7400d947007c1caab4f94a2e237a1a00857a50c4e761bae2bfa9e4fbf1f049eb |
| 1199 | 14378 | 1 | 00011 | 4 | 0.516259313 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ad3e7b19b3dbe8f46cfcc76b791f591dbe7ca7b4341a11991afea973416a5125 |
| 1200 | 14390 | 1 | 00011 | 4 | 0.516258776 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5567e7ed8d46dac27dee05b48ebf7a02615d9a7ad4cedf8ee30650308230f042 |
| 1201 | 14402 | 1 | 00011 | 4 | 0.516258121 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 444e87a0cb38cf37630e602bda2217b9d6ccd07a2587f26666276aee8c0deb8c |
| 1202 | 14414 | 1 | 00011 | 4 | 0.516257465 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 34b665aa302a3af2d403fce3f2cf1aed0155418ac84e9573fefbea0b13e5cd9d |
| 1203 | 14426 | 1 | 00011 | 4 | 0.516256869 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a7b1ff261e8a82a9e1b37541257d236092e4f73c7e8f77be2f92fb418536407b |
| 1204 | 14438 | 1 | 00011 | 4 | 0.516256273 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f2434ab45eef835686e5a5093ac8c5e00b680aea02544752415c5db46e6a9769 |
| 1205 | 14450 | 1 | 00011 | 4 | 0.516255617 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d02b4994b3dfd7ca1449a8c35b187467662127bdea2e7f7e6601a64345222b88 |
| 1206 | 14462 | 1 | 00011 | 4 | 0.516255021 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 96b4320527c594b6cb508df69116ab0b55d3f5c893504faf21fb9c2af0b41b65 |
| 1207 | 14474 | 1 | 00011 | 4 | 0.516254365 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f4aa26eb7e74e04d40fdba13df5c1226edabce7a06c14d07687a34abf278f88e |
| 1208 | 14486 | 1 | 00011 | 4 | 0.516253769 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 443585a4bab10d2848d9776180726f8796d22247bb8c0d43880fa1588d3cc600 |
| 1209 | 14498 | 1 | 00011 | 4 | 0.516253114 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ee76aeb47bf92e2fd8276b2e2e0b14514da5e0c0d35677462ba63ad8018abc21 |
| 1210 | 14510 | 1 | 00011 | 4 | 0.516252518 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 06204b8056bf807603dda285ec4ec99f078275f3805185fd87c67cc25edc340d |
| 1211 | 14522 | 1 | 00011 | 4 | 0.516251922 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e4138ba17a3eccbd403f34aef976064c6bc91298002f23c54de8ae1c7701a728 |
| 1212 | 14534 | 1 | 00011 | 4 | 0.516251266 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d892611e31f277098600b44f157ebbc0b21b3aab18f3d55d112aab14e83ff9d1 |
| 1213 | 14546 | 1 | 00011 | 4 | 0.51625061 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b7a2ffbda6db9f37246ec2629c6603539fbf4ff20bf32e885c2525cd261e5a24 |
| 1214 | 14558 | 1 | 00011 | 4 | 0.516250014 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 31d31b34f6ee926acf02c93561529b4c7e20bf62a7ccc661dbacd6b4d0eeb0cb |
| 1215 | 14570 | 1 | 00011 | 4 | 0.516249359 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 91b30cf5126bdb8c4b66c1ad89e341efcd9c609c5c3f595749dcde950a278418 |
| 1216 | 14582 | 1 | 00011 | 4 | 0.516248763 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9d3aa5198329a99bd9d7cd1f34d439746f8d255cfef008d1985968a4e5528484 |
| 1217 | 14594 | 1 | 00011 | 4 | 0.516248107 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ed3d4ce0657ee034db3c75004dd015bd2b1cbdcfadac6ce0a35e6cf1c1887c64 |
| 1218 | 14606 | 1 | 00011 | 4 | 0.516247511 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f3769be44105937f84ddf1b654a947228f0ab41f6686dd057bd2dd6e67c4c536 |
| 1219 | 14618 | 1 | 00011 | 4 | 0.516246855 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 63b713e5f6fd2aeeaa5e3e23d3dce1529fe85b5fbfc86f7e65ccb0a40236bb1d |
| 1220 | 14630 | 1 | 00011 | 4 | 0.516246259 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9a755d3c7a345c66257ceca6b16518ba0fb970ea67aac170470c9fcade710037 |
| 1221 | 14642 | 1 | 00011 | 4 | 0.516245604 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f3892e64fb6d3f3ff6594f32d979684ebf217ede43d10678fb725da91049eb4a |
| 1222 | 14654 | 1 | 00011 | 4 | 0.516245008 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 02bee73ec2c381fec1be2a5792407d5554986297db26f012465208e3cb30f2ba |
| 1223 | 14666 | 1 | 00011 | 4 | 0.516244352 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 485046b8c581c09ce59c316ad275f48c298562fd9e295a7ab723a02658c30d34 |
| 1224 | 14678 | 1 | 00011 | 4 | 0.516243756 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d3d62ba4b70cb83b8db63e161eb5e0b430f0198ea4b6cceec41f87ce2255cc19 |
| 1225 | 14690 | 1 | 00011 | 4 | 0.5162431 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d83fa71477e10c5446e02145b99781785c53bdac5c29d963074fca280a1e3671 |
| 1226 | 14702 | 1 | 00011 | 4 | 0.516242504 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cd64026978c4b69e26d2674a7e4ca503235f58df8d4ed636f45ec7c3e99f55b4 |
| 1227 | 14714 | 1 | 00011 | 4 | 0.516241848 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 57c2a091762053c76c261f67b807307b8bacbca8f3c9dbe4e2ed830274de3299 |
| 1228 | 14726 | 1 | 00011 | 4 | 0.516241193 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8cb01ade75d253213101e630db0e440f25bdcee542921f2b2c914f9e519f74b9 |
| 1229 | 14738 | 1 | 00011 | 4 | 0.516240597 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e3639c3acd3c47f05936f44bdf217e6cddf121d4c79d33adaf0feeb9aecb418d |
| 1230 | 14750 | 1 | 00011 | 4 | 0.516239941 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a99ea8bd878c85acb8887ef8002f477dd19e0d11de8da081b6da22cb3497fe3b |
| 1231 | 14762 | 1 | 00011 | 4 | 0.516239345 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c282a9c40f2436057c0e27d4dcb5b3d99738282d6042db2d39070c4861444561 |
| 1232 | 14774 | 1 | 00011 | 4 | 0.516238689 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 06353c690df76f46aa50c3acaa7224cbe44e6bb8d19213b41ce5764ac2a8be8d |
| 1233 | 14786 | 1 | 00011 | 4 | 0.516238034 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 2cd504e0174b7691b616deee24a0f4ad5afc41c834ba40dd997e047b9948808a |
| 1234 | 14798 | 1 | 00011 | 4 | 0.516237438 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0df1c500091159e33f501f4019b46ea0af34c879837ba9600c0ba73d7bb0de1f |
| 1235 | 14810 | 1 | 00011 | 4 | 0.516236782 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0527d0ae4e2a610c5dfcf3e699bf12d5fb827d4ddc755c9fbbfcbe9abf8c672d |
| 1236 | 14822 | 1 | 00011 | 4 | 0.516236186 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d06278a2f5c8abf360530bb45bdb565e247a5d990c666a66327159759677df6b |
| 1237 | 14834 | 1 | 00011 | 4 | 0.51623559 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0cd0620970348b3f2c8b6d17cd94fbcb4974ed06b649d382785d2d9f8fbac6dd |
| 1238 | 14846 | 1 | 00011 | 4 | 0.516234934 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 38472d8f83a4949ab6880920308ddf70c3680395dedc81d7ee50f781e2d3949d |
| 1239 | 14858 | 1 | 00011 | 4 | 0.516234338 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6aceecd5bbfe793bbcf4ff95fb46cb54e3839bace3ef0dd01f2e4538df36ceec |
| 1240 | 14870 | 1 | 00011 | 4 | 0.516233683 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4cc763d95d4e8db425a79c1167e878c04ec6ab9aa88c2b10be42b30c23ceab22 |
| 1241 | 14882 | 1 | 00011 | 4 | 0.516233087 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 496031ab1a90048aa7b483e6d5e1ec355843221e2ba1609801e3c697cdc4e8cd |
| 1242 | 14894 | 1 | 00011 | 4 | 0.516232431 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6cbe570ff9a8b4c3337cc6f2096ff62705f2a123f774a553e3c7a5660848bdac |
| 1243 | 14906 | 1 | 00011 | 4 | 0.516231835 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1fc1afd0680652daa807d7d6a19625d05f4e30109bac8aad11eff9dce68fd481 |
| 1244 | 14918 | 1 | 00011 | 4 | 0.516231179 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 20bc0c330cff921d01470d7b848354de74e3ecf510c3ad64ff520def39e70c88 |
| 1245 | 14930 | 1 | 00011 | 4 | 0.516230583 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4332badb6c3707fce2e1d06d14de6b5aa8f7367fa764c4d80bfdbb21d9afdbbd |
| 1246 | 14942 | 1 | 00011 | 4 | 0.516229928 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cc3da867bd291b7e03b39f9fedef7890e538f19dd407607c5a431cdc36edeca2 |
| 1247 | 14954 | 1 | 00011 | 4 | 0.516229331 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b910396395acf098198c235a0295eda8e9387f9ce4e365de38b66b011226dd90 |
| 1248 | 14966 | 1 | 00011 | 4 | 0.516228676 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | fde2b0d7e4bf7f398c4f03bf76242f93585b9c63422f68acd9ef9b6e8ca7c5b9 |
| 1249 | 14978 | 1 | 00011 | 4 | 0.51622808 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1e7c30e152f39afd1d64b9cbf149a7128ed866420e91c494e0786003d8e8abde |
| 1250 | 14990 | 1 | 00011 | 4 | 0.516227424 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8b8f4df27c22b86f2f820580854691ae6e36a041ce74644c4010ca2e238fbb3b |
| 1251 | 15002 | 1 | 00011 | 4 | 0.516226768 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 629f3517d70fe54949c05bba6140e25249e0ed5bc704a75793f0dfa5eee43c4a |
| 1252 | 15014 | 1 | 00011 | 4 | 0.516226172 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e982fc34f4aaed1bd9979d67d275cf01a385dbdf1f340cc5d8fd113cfc2fb658 |
| 1253 | 15026 | 1 | 00011 | 4 | 0.516225576 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 015d3dce20be0f7ac5a69e67005cf816d7300a422eef4e19f3ef9e0e43280f1a |
| 1254 | 15038 | 1 | 00011 | 4 | 0.516224921 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d4646aceb6f4739cbea23781de95f054687b199659510a25e88937b1c86926bd |
| 1255 | 15050 | 1 | 00011 | 4 | 0.516224265 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b87020d8c29159b5edfe2053b4d5480035e0fa268f579b24b2f38dc87ec295e3 |
| 1256 | 15062 | 1 | 00011 | 4 | 0.516223669 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6c15fc792159cd052f186f5a8dc0be7ac66eb9297b3c3d434556ec6bf825787b |
| 1257 | 15074 | 1 | 00011 | 4 | 0.516223013 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d454a2a6079c4237066ed7d265338fc9117e3916fb7d31be86440de36fd1dbca |
| 1258 | 15086 | 1 | 00011 | 4 | 0.516222358 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 452dfa413548ecf0a59953f31d1682b247edbb2890ea08c981620e0a23d7d7d1 |
| 1259 | 15098 | 1 | 00011 | 4 | 0.516221762 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d3eb49312532e1294078231f18d5be5534b2e19ebce8d8557f416650484258d2 |
| 1260 | 15110 | 1 | 00011 | 4 | 0.516221166 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9153f1c91ff2e017c2bfdbb08bd2cd8daf28f950301dc2085dad99c450a09775 |
| 1261 | 15122 | 1 | 00011 | 4 | 0.51622051 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8208e56b647945d20e8c0f74468b4044412c85f986edc6cbf58392656230c987 |
| 1262 | 15134 | 1 | 00011 | 4 | 0.516219854 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 15dccb912438d5a9dee975a3791efd2d04efc816c69b2d80cb9fddfe4685aa30 |
| 1263 | 15146 | 1 | 00011 | 4 | 0.516219258 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4b921740ce55a444e622105a68d48b62ecadd8b88e50b413b3402f85c97241bd |
| 1264 | 15158 | 1 | 00011 | 4 | 0.516218603 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 873fbd865aee26b2fce4d53ecbe2def3e0806894f3f61ea6ed2a2b436425607e |
| 1265 | 15170 | 1 | 00011 | 4 | 0.516217947 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 070f06d69f474779f45f5e90c90e038def15a98d31f9e41af6db40fc35923f12 |
| 1266 | 15182 | 1 | 00011 | 4 | 0.516217351 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ebae5fb2634d4200b833580c43963e6201fcf395cfbb2904a9f35c546dc02e9a |
| 1267 | 15194 | 1 | 00011 | 4 | 0.516216695 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 23128377adc88fdc9c288211486f56ac0af65d18f6e20882a091b10266ee0014 |
| 1268 | 15206 | 1 | 00011 | 4 | 0.51621604 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f7a0183da7287e1c2b9e54a2e2266c1f1f4868c88137ab7866ae377e78359787 |
| 1269 | 15218 | 1 | 00011 | 4 | 0.516215444 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f47580e783fa0c6e5fa78c619e260c0fb826b05919bdf07cf7d5f950ddf5c167 |
| 1270 | 15230 | 1 | 00011 | 4 | 0.516214788 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | efa124052c74d30c60fb6ffdfea6ba734453cbb8e5abecf0a3327adc7605b871 |
| 1271 | 15242 | 1 | 00011 | 4 | 0.516214132 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 90ba19bdab7fbd36b7a2c283caf4049278ff8b91c8e1866c7afaebea688f6c54 |
| 1272 | 15254 | 1 | 00011 | 4 | 0.516213536 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 737ffce53e287a9375c712a0bb2563e6379a4de326eeca934b460be5ae20a96d |
| 1273 | 15266 | 1 | 00011 | 4 | 0.516212881 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 36797a92bf1a9d690c8d5b9f1e2bb6e883d1eefe40113b4ed65672a7ce3ce0e7 |
| 1274 | 15278 | 1 | 00011 | 4 | 0.516212225 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3672a125086208a20325a8141f2874156ecab67943255947566161e1844e3c4d |
| 1275 | 15290 | 1 | 00011 | 4 | 0.516211629 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1918f81745461556ac5df9832ca526370e9702522e29ed8f70d3d386ec8342a0 |
| 1276 | 15302 | 1 | 00011 | 4 | 0.516210973 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 84b0a6b93d0ff8b0e34ed31870a32f0798ca291f3cc957e3344ac5bd9dc1eb1a |
| 1277 | 15314 | 1 | 00011 | 4 | 0.516210318 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e8385b06619cb6d0a8cff18423597a730959ebf838d665fb268e7aa699a39841 |
| 1278 | 15326 | 1 | 00011 | 4 | 0.516209722 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d3e2412f14342031d90d57ac5b1d88834aba4e8edabf3bfa6a51475b8ca22482 |
| 1279 | 15338 | 1 | 00011 | 4 | 0.516209066 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cf46854e0f058b235ffca77ea426f96ed0702d8786fa81cad5f69dd5e863ec6c |
| 1280 | 15350 | 1 | 00011 | 4 | 0.51620841 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d497f43a7a8fd8124cfff1dc1ce6c879381c4c56d915cca7ce1cb4d9ebac1805 |
| 1281 | 15362 | 1 | 00011 | 4 | 0.516207814 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 2f3deb6397dade6a8c59ffc609513516e6cee0bdd1d5c6e140b4cb58307e0f7b |
| 1282 | 15374 | 1 | 00011 | 4 | 0.516207159 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f01b1429d86f3f89d046ec11cadae4937ce2a78679006f2b7e2a49ba449c4642 |
| 1283 | 15386 | 1 | 00011 | 4 | 0.516206503 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d373571aff2a79ff9eb72df2023b7f47be30a03dcf252b017c83d2bab53fc602 |
| 1284 | 15398 | 1 | 00011 | 4 | 0.516205847 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7c34bccc0c5033e5103364275de9956433c5ceb7c00c1c5996f5a0478b64c445 |
| 1285 | 15410 | 1 | 00011 | 4 | 0.516205251 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5aac026052a5bc40c08e1717f6a621274a402f0088d954344325c21fffc097a0 |
| 1286 | 15422 | 1 | 00011 | 4 | 0.516204536 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a5677067e527d6d0629ccca1ff15d5d249cef5b5e42f9648bc4baddf41744528 |
| 1287 | 15434 | 1 | 00011 | 4 | 0.51620394 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e03c517a37fc73232fb997d797fc830d808f1492881250c83bffcb9bec9f794e |
| 1288 | 15446 | 1 | 00011 | 4 | 0.516203284 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6e925027bac9b6165110916bfeafd0108af364cb1a8160e3446dbde479eae28a |
| 1289 | 15458 | 1 | 00011 | 4 | 0.516202629 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 97f493480454630f20105f1ee19b1a6f1f8cc6479db88702dffd129412f4957d |
| 1290 | 15470 | 1 | 00011 | 4 | 0.516202033 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ed5f26aecd8fe90104d5fc403bb9ff1dad8eba03abf0b359d8a329c2d51de92a |
| 1291 | 15482 | 1 | 00011 | 4 | 0.516201377 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 259da8a2511d8d5232e40b29b6dc3cfc79e5b88cb23e900a342d14d6246e5b50 |
| 1292 | 15494 | 1 | 00011 | 4 | 0.516200721 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8939818a59f65e9122ebaf6f0c14adcd343b3dea61efab81c55c00bca5b0a062 |
| 1293 | 15506 | 1 | 00011 | 4 | 0.516200066 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 093c01326e0e6d061464894bc2cce1009be6836198c0f517878e95f699d5ee47 |
| 1294 | 15518 | 1 | 00011 | 4 | 0.51619941 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 72bebf2ba943ca86a4e1ce882e347b512c5b9c82725dea0e3d5a7cd50054c4f7 |
| 1295 | 15530 | 1 | 00011 | 4 | 0.516198754 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a917aa48c834d96b84e23babc157fdb953faf7295723b1f6dfb95eb5d09a3917 |
| 1296 | 15542 | 1 | 00011 | 4 | 0.516198158 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8e2a55c8f2c2cb7312a73f3354882b7bc14ade1fe6dd709ca0fe0c3229279aa8 |
| 1297 | 15554 | 1 | 00011 | 4 | 0.516197503 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f419c86e348b9185c91274bdacb96449b19fa6ee098d7b4809171af9cd45f458 |
| 1298 | 15566 | 1 | 00011 | 4 | 0.516196847 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7498f166ebdec8b1acbb31bf87999c6e1a141b26feaf5729675850e37791baca |
| 1299 | 15578 | 1 | 00011 | 4 | 0.516196251 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3357cf016330fc05264f558846f3d7b21e0aad0f64aec19501f44e976b6556b9 |
| 1300 | 15590 | 1 | 00011 | 4 | 0.516195536 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c6e2962dc3b5c1692121924ef809f9486fef6a5625d3259426c433801cb8e566 |
| 1301 | 15602 | 1 | 00011 | 4 | 0.51619488 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ca8c991b481cdd4ac6764d5408cad98ad82794bdc506050de0a51e656c611d2d |
| 1302 | 15614 | 1 | 00011 | 4 | 0.516194284 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 632510ec75837e340a46df42058e1c86715accd8cb3c4e008784de9f49002eaa |
| 1303 | 15626 | 1 | 00011 | 4 | 0.516193688 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 2616f29740399bc16b248270232d5d9df339aa92f09f915de3acbfc1d2998bcd |
| 1304 | 15638 | 1 | 00011 | 4 | 0.516193211 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e57593b9a4e324b3170f114616c9b03db4fdcc99b782f16debca012aa59fe0bc |
| 1305 | 15650 | 1 | 00011 | 4 | 0.516192675 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 2ab1c9c2565a82f31ff568f6f6c0f5a093a3ea6b8dfed431356d0b5b3b69aa57 |
| 1306 | 15662 | 1 | 00011 | 4 | 0.516192198 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c5708e5a450ab0db6ab3fab668fccf159986e0ddcb69b2b2c0d64b5ae5e6790f |
| 1307 | 15674 | 1 | 00011 | 4 | 0.516191721 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9d502184830fe1499fd5023c27db9f407aeec2e375e0fadb956a1d64e0821624 |
| 1308 | 15686 | 1 | 00011 | 4 | 0.516191125 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 905719008f4a88fcfcf4a5bde606df88f3f0970d226502601205c05b5486d76f |
| 1309 | 15698 | 1 | 00011 | 4 | 0.516190648 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 343cbda75fce9eb5669be00b0eb7ef3b2ec16abc33360e7f82225e929f16b8f9 |
| 1310 | 15710 | 1 | 00011 | 4 | 0.516190171 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0c9d56566d54d38938c9077c5d46945c2d7b3bfc8af97f3c19e6e32e59021606 |
| 1311 | 15722 | 1 | 00011 | 4 | 0.516189635 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0f7657f8df8293713a17c3b6c2169f87ba2593742cd1429fa7a7eb2a21bd9f3d |
| 1312 | 15734 | 1 | 00011 | 4 | 0.516189158 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 624fbebea188f76c1e06e3d9dde3beb02c6f8109f20c0e7be33b41d4a82aa957 |
| 1313 | 15746 | 1 | 00011 | 4 | 0.516188622 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | acc74374b0ae2ae38784b7e73fb50549f48f33646440148f29925e0efc3720aa |
| 1314 | 15758 | 1 | 00011 | 4 | 0.516188145 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 25f6ce39648d4d8a8e5ebfa6a6777ecf877aa485299d930d7ac44b200873f990 |
| 1315 | 15770 | 1 | 00011 | 4 | 0.516187608 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b1dc4e5fd34a41199d7a7df45b7e7248bf509ff28c8eec1de3dd9c74f7e1fff6 |
| 1316 | 15782 | 1 | 00011 | 4 | 0.516187131 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ed34f1b85f0ce49c92e396abd4c1925d43f00f2d9f65a4afbf66d01bb3a054a0 |
| 1317 | 15794 | 1 | 00011 | 4 | 0.516186655 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e55934e5b5a27cc5f6b90d7722729316c83bddeee79da6d4b2ba6bde9f190cba |
| 1318 | 15806 | 1 | 00011 | 4 | 0.516186118 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f7f8fc3776b240fb939a7fbc7ef5287feccac0aeca315709ef8fecfb464bb6e7 |
| 1319 | 15818 | 1 | 00011 | 4 | 0.516185582 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a61b2d593f4dd07f80a0d622af2dd34d9a9cba95d7eec3d3f6b1fe919c47acba |
| 1320 | 15830 | 1 | 00011 | 4 | 0.516185105 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 45abea54fb3b5322d9027c064cf1311751eee2664efa8bbde4b0f90f304b3c31 |
| 1321 | 15842 | 1 | 00011 | 4 | 0.516184628 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | aa1a8bceea8732ae314d3d6ef7024c8c0ea36c1e7043555c42e9d8222a86606e |
| 1322 | 15854 | 1 | 00011 | 4 | 0.516184092 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 11631aac5b9780e020488ac97c5180654b21b45a1b6bbad5e795839822aab6ef |
| 1323 | 15866 | 1 | 00011 | 4 | 0.516183615 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e4d6fa7cc9701283922a7a6affba589ee8927653d514efa14c72da4ca78e5db6 |
| 1324 | 15878 | 1 | 00011 | 4 | 0.516183078 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7166175c6ebe34b3feb96e771659b6e9364b0b0beb8e4f3d1565d13c5b721328 |
| 1325 | 15890 | 1 | 00011 | 4 | 0.516182542 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8ab6d39bc36a2db20b6c41b7f4c51f737eebb952e8fcafe03828c8d473cf2133 |
| 1326 | 15902 | 1 | 00011 | 4 | 0.516182065 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0d3cb84921c0de46b5dbe8c8910571dab4a42eea9e669d7244ab78ca55c96806 |
| 1327 | 15914 | 1 | 00011 | 4 | 0.516181529 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e2b003037701a4b7a34b2d8c38309aedcc3e6565e34fd0eda45ca59f4c4cb942 |
| 1328 | 15926 | 1 | 00011 | 4 | 0.516181052 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7f9643f30f366698c54b05f03608023194f17a96c172d9f05f5f92d12b98aae3 |
| 1329 | 15938 | 1 | 00011 | 4 | 0.516180456 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f2af30c24e66ea1525feba5ad6e1efb07b69154a54ae80af09eae67f1a74509c |
| 1330 | 15950 | 1 | 00011 | 4 | 0.516179979 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a9e7053ac6a0d01573a889f7941fc721bea8d9c0f080c1503bf530018e785290 |
| 1331 | 15962 | 1 | 00011 | 4 | 0.516179442 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3fe51048c7d53d832d401be7e953063cda00ad473090f8c37389e45f98184674 |
| 1332 | 15974 | 1 | 00011 | 4 | 0.516178966 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b0b8d6889bd4d5fe21989e82d64cdecb43beb88b068a8e0c6c065d371d6c9160 |
| 1333 | 15986 | 1 | 00011 | 4 | 0.516178429 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bc7fcc3bc119ff645538fda8b987b4dc6634fd1a1bd46faabb97429b7c522623 |
| 1334 | 15998 | 1 | 00011 | 4 | 0.516177952 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | eb14277db91a895fb7f9d7402311fbe79031eb8d14393c986e3b2361dc143cdf |
| 1335 | 16010 | 1 | 00011 | 4 | 0.516177416 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 145ff3a10489f3e1c7502caea426d57902f041d547daf846c1a87728d813c29d |
| 1336 | 16022 | 1 | 00011 | 4 | 0.516176939 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 383f4d40ebb0ff5596085b3b099991b5c6902f1f2935a46b82ad0e06b77f8e9d |
| 1337 | 16034 | 1 | 00011 | 4 | 0.516176403 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 33238b6ab67158b0a0874d52770c7cc24c40df398897fb7e98ebf5cabb4b654e |
| 1338 | 16046 | 1 | 00011 | 4 | 0.516175866 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f8d6be17ee040d77bb2ae30d476ce5c71a5f37db1c137439030b846567dc7387 |
| 1339 | 16058 | 1 | 00011 | 4 | 0.516175389 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e696012141c20868f7b60f08a89dce641689bf822f8858811af58916fefc72d5 |
| 1340 | 16070 | 1 | 00011 | 4 | 0.516174853 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a4c833f05df9ed7c43d2f375c365955bd7ef00b431c5275f8823e1bba7f99cdc |
| 1341 | 16082 | 1 | 00011 | 4 | 0.516174316 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0800bb6dfc4a3627624ffe24a637b57f2ebd1087415d0668806bddd0108e08be |
| 1342 | 16094 | 1 | 00011 | 4 | 0.51617384 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0855450e589e42471e70de474f5bea3258b6adeb7a53ba2e03ef12532541604d |
| 1343 | 16106 | 1 | 00011 | 4 | 0.516173303 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7bd8f9deb361645b973b699c31fdaf861750964e3610f98cfa2290182fb20ac0 |
| 1344 | 16118 | 1 | 00011 | 4 | 0.516172767 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3ff394006908f8d7c69348f7c6498c36d0b5043d6553437ed0ae74b52288079a |
| 1345 | 16130 | 1 | 00011 | 4 | 0.51617223 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 79d10832c353e9681c82ea36e64b64a4c53cddadc0ba5eb8554af6ed9aea4ff9 |
| 1346 | 16142 | 1 | 00011 | 4 | 0.516171694 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5955e089b0720bc8380f809b24f51464d162d65866259a32b92d342efd97e892 |
| 1347 | 16154 | 1 | 00011 | 4 | 0.516171217 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6e1fdaa7825b86ab9a50e8fff1be17a5885106452bb50da703bf7ff721d90504 |
| 1348 | 16166 | 1 | 00011 | 4 | 0.516170681 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 57cd37d526d9f4b757f5d81c635a14858141d207acb2231ab23d353442d5342c |
| 1349 | 16178 | 1 | 00011 | 4 | 0.516170204 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bbf7692ac7986e6d9babbb85b473c01063bc7738e84a0a0dd891133871475b59 |
| 1350 | 16190 | 1 | 00011 | 4 | 0.516169667 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e125b7fd2d2ca4e3bc0186b1c15163c173a42af71490bd631624b49ea4f7d505 |
| 1351 | 16202 | 1 | 00011 | 4 | 0.516169131 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cd908c81acc8c1eaaeda8d87cac4a78b142040a520dd25dd9aa01834f3962162 |
| 1352 | 16214 | 1 | 00011 | 4 | 0.516168594 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bb54bf4d75e3b2dcd0f3d4d1d3aa075cb53f857671e026fc827d04fdfb7d046d |
| 1353 | 16226 | 1 | 00011 | 4 | 0.516168118 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 945ed5825c61fc515fc06081e759a59852b9c70765243e1cf4013e860797f2af |
| 1354 | 16238 | 1 | 00011 | 4 | 0.516167581 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5743079f6673378c01baecd67d6ca65e92deb9ac8272a5f7d2c1ec450c99643c |
| 1355 | 16250 | 1 | 00011 | 4 | 0.516167045 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a072af5eae7796e04806bf3022b50141d56015bba74fbb799a43968d89165504 |
| 1356 | 16262 | 1 | 00011 | 4 | 0.516166568 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 62bb26d87782cd6ad53d4e43a41c98b9296e544fa8220b9bfdcd97e57958c751 |
| 1357 | 16274 | 1 | 00011 | 4 | 0.516165972 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 82dabbe92b671428b2931fbda7aa89b98a6a0ccad1a7312b0860dc6272eee885 |
| 1358 | 16286 | 1 | 00011 | 4 | 0.516165495 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 14e2cd2d2f4e3722d2b63fe1878859ededfd83758e5ab3f1411f318974c8daec |
| 1359 | 16298 | 1 | 00011 | 4 | 0.516164958 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e8eaad9fab25bbbe11ac1e3716018b52d9e981cafd03bc45240dc7128f0a9a9d |
| 1360 | 16310 | 1 | 00011 | 4 | 0.516164422 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ab41c460c61da4b55d75dbafa73ff64b3efcbae02f59bab400b70c4a8518ccb1 |
| 1361 | 16322 | 1 | 00011 | 4 | 0.516163886 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 19e0bc69e4b65c2c234b94a1ea08bac3ef582350503085c1b22f9e6523355aaf |
| 1362 | 16334 | 1 | 00011 | 4 | 0.516163409 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f4b8eb098abd6ff734f0d115526de28d749cad64ec529d3be71d2e785af82508 |
| 1363 | 16346 | 1 | 00011 | 4 | 0.516162872 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | fb3688d511411e3b73e57bd32035e808c86fff1c80bb958c98b5e8e5a3687fb3 |
| 1364 | 16358 | 1 | 00011 | 4 | 0.516162336 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3606344029b4d4689b01095d40cef5ab1cdaabce6220bbce83cd5064c68743fb |
| 1365 | 16370 | 1 | 00011 | 4 | 0.516161799 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c7b6b8f0ab4445f0e44dbe1a04363d6222c32a993badd6e6d8a38e3c4e8e9c65 |
| 1366 | 16382 | 1 | 00011 | 4 | 0.516161323 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 284d7c91595491b376449dcc4da8399e31092b018a484bba881471d9ed7afcdc |
| 1367 | 16394 | 1 | 00011 | 4 | 0.516160786 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0623946510fb6a6e72b7d539505496b8c80376e6752c848262bdaa9a7b2deffd |
| 1368 | 16406 | 1 | 00011 | 4 | 0.51616019 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e36f6b8f51af8f1e4b6d6c3423cb189c4a80374154c78ac601afc38acb2cd596 |
| 1369 | 16418 | 1 | 00011 | 4 | 0.516159713 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 14a0e15ae8479b32048b21e25a79b7486bda40721df771296667a9cb554d99a6 |
| 1370 | 16430 | 1 | 00011 | 4 | 0.516159177 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 328a37ddf8f3eda2ca0894e04e792af6868ab1765fd3c3c56030125af96c6bd7 |
| 1371 | 16442 | 1 | 00011 | 4 | 0.51615864 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f6e7dbf561e42f757c03256f4d55b6a3b189efd5ab3337ea9410aa4c690dc701 |
| 1372 | 16454 | 1 | 00011 | 4 | 0.516158104 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e01d070df1770fd5cfeed592a56bf761d330fe09af880c5ddf25a46d015accec |
| 1373 | 16466 | 1 | 00011 | 4 | 0.516157568 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9cd4d74b051df32383853859d46590ebfb4ac08d095317ead0e15eaf08cd329a |
| 1374 | 16478 | 1 | 00011 | 4 | 0.516157031 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 78b670f9c4acf18b63e510850110fce40ef0350f50d15e309407e8fd24b42c39 |
| 1375 | 16490 | 1 | 00011 | 4 | 0.516156554 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 09d200872f5c425426c1ed59b749b31c3df5cbb4221b2700a51a5758f23a55fa |
| 1376 | 16502 | 1 | 00011 | 4 | 0.516156018 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 334833852e314d40554b19818b1a007706ae2255c4b81c29caec4c6f99f5f6fb |
| 1377 | 16514 | 1 | 00011 | 4 | 0.516155481 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e7c13f93fc28e191c2dcad144e58cfa137e77bd0f2ffb78d473b9ccd5f8b92a5 |
| 1378 | 16526 | 1 | 00011 | 4 | 0.516154945 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0a3ba986cb771f29521b0def9dc4a4a5a1fce023e34cd011517a5c285978d004 |
| 1379 | 16538 | 1 | 00011 | 4 | 0.516154408 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 93532b7250776947fe4a9e6206ff51251f790104b982fae85a09240cff001175 |
| 1380 | 16550 | 1 | 00011 | 4 | 0.516153872 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 706bbb9ea1dc83c720a4a73c2ac39491490f608740eec7650eea683d3279ae92 |
| 1381 | 16562 | 1 | 00011 | 4 | 0.516153336 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cb91e94a7bce3ea6a137e434830e7224abceb7ec962a7f700cd4f0e2af6b704e |
| 1382 | 16574 | 1 | 00011 | 4 | 0.516152799 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ab188200014e2aced6f4e89805857f42640d284150965a8b8194e3931f634c1a |
| 1383 | 16586 | 1 | 00011 | 4 | 0.516152263 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 71e565dacc7664cd9f2da0dffae938513641f058c08e3a9f694ff7faaaa18a40 |
| 1384 | 16598 | 1 | 00011 | 4 | 0.516151786 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0e9428c4ce317f8c6aa4b239db195674d973eeb3cf5d286c033d089730353d09 |
| 1385 | 16610 | 1 | 00011 | 4 | 0.51615119 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bedd7a44aa50bae9018d2a9a9992cc240badce7bf6c75ac6d28a8d4caf31ac46 |
| 1386 | 16622 | 1 | 00011 | 4 | 0.516150713 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7fa3b9139c6c19164fe0e8dc048dcbbca3d1b56a2d4f97bc40b171660c27d4ae |
| 1387 | 16634 | 1 | 00011 | 4 | 0.516150177 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f9b198559ccc11bfb6f982bd8021b1a1444c4bcf63a9a8a3e4dfd7bfd48174f0 |
| 1388 | 16646 | 1 | 00011 | 4 | 0.51614964 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5d92cfbee40e6e737a61d5d4f87df565f98d2fba79bc846901cee97078951cc0 |
| 1389 | 16658 | 1 | 00011 | 4 | 0.516149044 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c8c25d486f75227176529d14250674c083318e362f7ae48ea48af494b455474e |
| 1390 | 16670 | 1 | 00011 | 4 | 0.516148508 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ce62f21cd0ae0b07e0ce1b688aaaeb1e9b45d3cc1144b9ff0ae89765ceee792d |
| 1391 | 16682 | 1 | 00011 | 4 | 0.516148031 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 968622c7edc1e094bfa12d7c708d10fbc60e0c3036763e64a9077be554144d28 |
| 1392 | 16694 | 1 | 00011 | 4 | 0.516147435 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e993334bacf41b09703b276eee0fb52ca9d5a2943395c47fb7580e467665d0a1 |
| 1393 | 16706 | 1 | 00011 | 4 | 0.516146958 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3fee275aa90ec45447cc4f09dfd34dc35f194614cf8b0b5c5c1ce402a865f751 |
| 1394 | 16718 | 1 | 00011 | 4 | 0.516146421 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5477730dfdf085d759b9808bac4e467dc8306ba9aa7383e7c803a639c4fecaf6 |
| 1395 | 16730 | 1 | 00011 | 4 | 0.516145885 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4c41610b9541e69cd888eb3faacada5ce5f786ac17086a1d15d97761e33c4304 |
| 1396 | 16742 | 1 | 00011 | 4 | 0.516145349 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7b6ce4c491dfa6967fdedd70ae38891c70ee3551c25c45c5ba6c101bb3c00625 |
| 1397 | 16754 | 1 | 00011 | 4 | 0.516144812 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5bf9361705e863cc0e11ffaa41c8e2326fb4f575aaa5718284550557c4cd5d58 |
| 1398 | 16766 | 1 | 00011 | 4 | 0.516144216 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3760f3a0b7ae5c664b1b82160273fb133bd41ce53b47ed64a8c77ea119672e2e |
| 1399 | 16778 | 1 | 00011 | 4 | 0.51614368 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | edf70a5afe4d012dc91dd9cdd24a073531feb9ad74ecced7efb96312e570efe1 |
| 1400 | 16790 | 1 | 00011 | 4 | 0.516143143 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d5d05fa76644207fb2d971290d4e20b056fd1a1817fcf1504f4f16c2494a30bd |
| 1401 | 16802 | 1 | 00011 | 4 | 0.516142607 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 906b69242a0343dc945b494d6f8c5e4bdcfbf60e014baf210c3423ea33a191a5 |
| 1402 | 16814 | 1 | 00011 | 4 | 0.516142011 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 43cd56ac50dcd0a0837f47d66d93a233368a547c488682371dabee2fefe0858f |
| 1403 | 16826 | 1 | 00011 | 4 | 0.516141415 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 91017687da3ab7ae61d35d101ef112e1e4e256cdcb9fc89eda7d1753c1d0b7ec |
| 1404 | 16838 | 1 | 00011 | 4 | 0.516140819 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 934f844fcbe52d28356b490d110a12501153eb020dbf5febe154bd12491d53c0 |
| 1405 | 16850 | 1 | 00011 | 4 | 0.516140163 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ecb90b6cfdd0ce6fd9440a2cfcb03bdf830bccf8c83dffc431d9e771f9f52924 |
| 1406 | 16862 | 1 | 00011 | 4 | 0.516139507 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9b5456e98a4d459e9d88dc78fdbd2ace61fc5a4fb6e562460b92b2d956e5f3c7 |
| 1407 | 16874 | 1 | 00011 | 4 | 0.516138792 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 200824a94007373bdf270f3e501707067d74cc822348b8b513c25ec81a422bd2 |
| 1408 | 16886 | 1 | 00011 | 4 | 0.516138136 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 98b3cfd40c5126012f6d49bdbca731bdcc6391f2bc613bbaba7a1e884e639b31 |
| 1409 | 16898 | 1 | 00011 | 4 | 0.516137421 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 50660f7c339cc04207eda99ee4ef14b8b435e461b66c21b4dcbd2638f270c7ab |
| 1410 | 16910 | 1 | 00011 | 4 | 0.516136765 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | fb08c466a820cd280017bb62b5293197c55d73696d60b91bdbeb3f5b0c8f385f |
| 1411 | 16922 | 1 | 00011 | 4 | 0.51613611 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c96feda6256910d932474e49534bbcb29cdadcf8ac687d18150c19ef34e682cb |
| 1412 | 16934 | 1 | 00011 | 4 | 0.516135395 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 57c5cedc59dca50426cb6ad8d500b856c230d579b94591aa7e4e66fc5692e427 |
| 1413 | 16946 | 1 | 00011 | 4 | 0.516134739 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 50079efdfe290740923c1c66be5f4703e88c256d95a0a739cf8676938e35b8c3 |
| 1414 | 16958 | 1 | 00011 | 4 | 0.516134024 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b069b14bbdce8d96cb8a9ea53a40492ff675973418b5524d7d29e62099d511a4 |
| 1415 | 16970 | 1 | 00011 | 4 | 0.516133368 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cafe11ec272d6bb543e3d0a85e66e7f3556cb04806ed2a2f086f2c937ea58b8f |
| 1416 | 16982 | 1 | 00011 | 4 | 0.516132653 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8479b691e46f079a42982e336d0ee1cd1223dd6cc42a61d091e6c11b5559c2ea |
| 1417 | 16994 | 1 | 00011 | 4 | 0.516131938 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5b839e16d7e25882f748c32992315485c0f68e9d6f5cd98c9d3e0e1c64c7ec3f |
| 1418 | 17006 | 1 | 00011 | 4 | 0.516131341 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 519ca1e02f6ff60bf043fbd377974f5ecf4f23df9ebbf5b9a4167580ce3a5db4 |
| 1419 | 17018 | 1 | 00011 | 4 | 0.516130626 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 425a209bfd12a9685d3ed87bc33d93e1ed4e090c602ea1722ca07206183edc89 |
| 1420 | 17030 | 1 | 00011 | 4 | 0.516129911 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ce501dc42440ac1e0348395728c37de2d2eb887a2a42b1b1ad35b819ec626733 |
| 1421 | 17042 | 1 | 00011 | 4 | 0.516129196 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b07b2a57004eea53ede7dedd5813f0b492c16bc5876a574cfadb20aef0b5376a |
| 1422 | 17054 | 1 | 00011 | 4 | 0.51612854 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 917055b8279c83118767d46208cf31d00551da53aad8be57c80dbc541fcd89b9 |
| 1423 | 17066 | 1 | 00011 | 4 | 0.516127884 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c86016975af0760e3642cc9602ed1ddb7f47d6cb34752399dcf7960e5a396881 |
| 1424 | 17078 | 1 | 00011 | 4 | 0.516127169 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4edc2491204412fb2e17b3e191d9e970696cffff27dc45ca8cb11b89415b7d74 |
| 1425 | 17090 | 1 | 00011 | 4 | 0.516126513 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7af9a504ac2ad2d6deb4c383eef10469dafbef2139cfd23865df4e0af24c495a |
| 1426 | 17102 | 1 | 00011 | 4 | 0.516125798 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a960b9f33f89b25049ab5960125f40d77e8dac511f355d1befea6e4db2b5869c |
| 1427 | 17114 | 1 | 00011 | 4 | 0.516125143 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9432d7a15d66af18e7fb974f5ad705e6e4d6ef5797d4b4c680abd17086fad2c1 |
| 1428 | 17126 | 1 | 00011 | 4 | 0.516124487 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7b8a82b2a3fb8e4dd2eeb0b99dcf411b0c7b00ea610564d162a9c9b5491a9617 |
| 1429 | 17138 | 1 | 00011 | 4 | 0.516123772 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9cee312a475919c765e4c17ec3d2fa0b97edeaa14d9f62c0de688060e331a0b8 |
| 1430 | 17150 | 1 | 00011 | 4 | 0.516123056 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d0be6b1ca6559b05b05456d68c9ced942dd5c412ae05d529e0032831fe6a052f |
| 1431 | 17162 | 1 | 00011 | 4 | 0.516122341 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 10072a7364d6a6af970435357479503882937bedba3be452c1bc68f3bfb37a1d |
| 1432 | 17174 | 1 | 00011 | 4 | 0.516121686 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d0ea3fc7cf9bd58a64efa0ca110285933361e617fda65be5464f3cbe0f01f84e |
| 1433 | 17186 | 1 | 00011 | 4 | 0.51612097 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9af1abe460ee744db931df5a16018ede76a31e0dc786a5c23f43c4ecf0271939 |
| 1434 | 17198 | 1 | 00011 | 4 | 0.516120315 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a8b7f1127000a3137f72bd7693bae6f97c218895120c13414786d85e4599960b |
| 1435 | 17210 | 1 | 00011 | 4 | 0.516119659 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6f77dad97e9d7c8445c784df53cb197852d81d3571c52478d75cd64f80c6b71c |
| 1436 | 17222 | 1 | 00011 | 4 | 0.516118944 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | accecc078ab478af22f35ce980fe18fab4a0c6d854c194964ec3b0478ab78c62 |
| 1437 | 17234 | 1 | 00011 | 4 | 0.516118228 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 84c86567b19f30be5ff1cd7e764dfa682eac38db86657796be424c891247a0e5 |
| 1438 | 17246 | 1 | 00011 | 4 | 0.516117513 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 01aa99efe40c67d12b2fa4a65e7b8527e8e7d24886097e77aa1c3c2171f599c4 |
| 1439 | 17258 | 1 | 00011 | 4 | 0.516116738 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4b514882abc73c27951663a29e2f778fbd867115284e158e72dc1fc0618da4eb |
| 1440 | 17270 | 1 | 00011 | 4 | 0.516115904 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 33edd46cadad51738787fede32be582bfde87fd6a658b87a3372ca54091fd25e |
| 1441 | 17282 | 1 | 00011 | 4 | 0.51611501 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 18ae3509a1b767e69947c9ecb76831d3578c75b024f9fa64b6532b3d57fa2bf3 |
| 1442 | 17294 | 1 | 00011 | 4 | 0.516114175 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 55d99a53d799f600758a33db1aec38e346540f5ed67c9ec22757f7515f97de0c |
| 1443 | 17306 | 1 | 00011 | 4 | 0.516113341 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | edf277268e3d827d1f7e2f4985b7ff70a94452ea0740141b59242db49b0943c9 |
| 1444 | 17318 | 1 | 00011 | 4 | 0.516112506 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 418ac2eb879b708b4521571a8bd83bb9d0a1e2a64d4f4799aab878c931daccc0 |
| 1445 | 17330 | 1 | 00011 | 4 | 0.516111672 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1e7698a7365b1cf8aec198f3429a7504d46c3392f6cb1bf327343312bc5847fa |
| 1446 | 17342 | 1 | 00011 | 4 | 0.516110778 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e28af031cfaf898005fb072a402b07f874982587bc053662cee1bf4a2a91b5c9 |
| 1447 | 17354 | 1 | 00011 | 4 | 0.516110003 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9c8d9d99a9fdcbd2af036aa313a947ece2c1aec4aa42690c423b48476993052f |
| 1448 | 17366 | 1 | 00011 | 4 | 0.516109169 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 2253875af5c3a4e62c2f834637792daf35af4b2b9c3b9149cfce35432247d5ac |
| 1449 | 17378 | 1 | 00011 | 4 | 0.516108274 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c63a84f9a2e41821d688dc5d8bc2f61ffccf1ba5efe68540c2fa55414a874c2a |
| 1450 | 17390 | 1 | 00011 | 4 | 0.51610744 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 28c29fc9f43771f0ca60d22c260887db1e3ccf2c61c274957e7bae4eb4473b4b |
| 1451 | 17402 | 1 | 00011 | 4 | 0.516106606 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7f6175af593b8bd8a7cd903800f263a91bee4d033032ccb85b9237508e3f70fd |
| 1452 | 17414 | 1 | 00011 | 4 | 0.516105771 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a9b65542f06d3f8310688da08f2ba7752a43fb4f87ccbd6c6a003ff117582a72 |
| 1453 | 17426 | 1 | 00011 | 4 | 0.516104877 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8fd27d4e5fb975f0761c88473bfde3244353a917c08667963a9eba337c5b8f04 |
| 1454 | 17438 | 1 | 00011 | 4 | 0.516104102 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5de291604f44a905a4d669aaa7b9c9e041877972cd99d166b47deca9e81c28a5 |
| 1455 | 17450 | 1 | 00011 | 4 | 0.516103268 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bdfb5d1ce68553b8500dbdb58edc306b29d065f7dab8288efaf23c86bf27c491 |
| 1456 | 17462 | 1 | 00011 | 4 | 0.516102374 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cb33a13bb14f3417e5bf28efb96185de78c026cba5f800361bd71ee151842ada |
| 1457 | 17474 | 1 | 00011 | 4 | 0.516101539 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 71ae615ac6e2e10b199dd56c609fde8eb0b057a6c292b7215584c798b878c7c0 |
| 1458 | 17486 | 1 | 00011 | 4 | 0.516100705 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 05daca0c3a9448819b73282a3a3343f7c82c48fc30ae2ff4a57ca86b14055dbd |
| 1459 | 17498 | 1 | 00011 | 4 | 0.51609987 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ac3b081bb8c194eef22239b956cd06e828ba31fc71a2004ae6f0e9d404322038 |
| 1460 | 17510 | 1 | 00011 | 4 | 0.516098976 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 55e11883e13ce1c9e90553cc6354ea76c9af965d28c47ebb91f8596bf22ea4c8 |
| 1461 | 17522 | 1 | 00011 | 4 | 0.516098142 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8a6002a1852115285f61cef7104671bf87e9fa5f5b2f4a2d9e7bbc39e35d1e4a |
| 1462 | 17534 | 1 | 00011 | 4 | 0.516097307 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 550d003478ed3027b39adb48020f42b065ba7053d05ab1746a9d9071d164c7a7 |
| 1463 | 17546 | 1 | 00011 | 4 | 0.516096473 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 897df7e12de162e78344af49fcad285da61af4ad4c6d70d775ca5c7ab22765e1 |
| 1464 | 17558 | 1 | 00011 | 4 | 0.516095579 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7b1deac35fde45c0a392ac0b9482627c285d2d8771ae0909e2a6f6211dd5014b |
| 1465 | 17570 | 1 | 00011 | 4 | 0.516094744 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 938d7b16a28f5f70c42c9b108892914035cd2a69ab57c1111b01e88aaa5e69fd |
| 1466 | 17582 | 1 | 00011 | 4 | 0.51609391 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 81fad92527b1d68d79404af48fe90a15a00ce5caf17d62930dae9556ea3b8e9e |
| 1467 | 17594 | 1 | 00011 | 4 | 0.516093075 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0e699451835ab9ba90cca17a4ce43c90df13d3cedd6ddf5021f312106e9bd0cb |
| 1468 | 17606 | 1 | 00011 | 4 | 0.516092241 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 14a25b67e1f882265b2e92047754cd151f66cecfb275f3b24067d526b23b7cfa |
| 1469 | 17618 | 1 | 00011 | 4 | 0.516091347 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 99432317058097223f4e4881fd77de78d645585f19b4eb254f8fe6045a80a373 |
| 1470 | 17630 | 1 | 00011 | 4 | 0.516090512 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7993bce07036bc68057959631043045b16cae5c92ff52df95ad744dff674aa7d |
| 1471 | 17642 | 1 | 00011 | 4 | 0.516089678 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9441b50c5ab210cc83c9cfd8f83e7dcb65de0c2c6d3d89be24ec4a9dd9b71e02 |
| 1472 | 17654 | 1 | 00011 | 4 | 0.516088843 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 481c761b3b14e486e5d68022f71bdf61bb8fe8bf8508fdac2dcd4403f3ca5a97 |
| 1473 | 17666 | 1 | 00011 | 4 | 0.516087949 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 02fefb0ba174ebc0f92d7d251d8be5baa5c02b40563e238ed268e9cbff2f5cee |
| 1474 | 17678 | 1 | 00011 | 4 | 0.516087115 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 64cb30ae5526b1071fe6e3fca031304fe8e262fc5431835eb301ed3479183237 |
| 1475 | 17690 | 1 | 00011 | 4 | 0.51608628 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7a519ccaac5b473cbe79830c4a095958bf12f887fcaf10965a85f302bc381137 |
| 1476 | 17702 | 1 | 00011 | 4 | 0.516085386 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | fab097775d6b5661e97ca9bf941254bd3741da38909b3483c634eef7e5768aa5 |
| 1477 | 17714 | 1 | 00011 | 4 | 0.516084552 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | eb62ad816fa793662514cad3463e70bb298bc72207981bc366c1dfd9cdc51ec8 |
| 1478 | 17726 | 1 | 00011 | 4 | 0.516083717 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5a2e58d5539a3ea47f787c42eb2353821e8310df7f051f6e3fca49e158f4f161 |
| 1479 | 17738 | 1 | 00011 | 4 | 0.516082883 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9863d35d8bf8d44238621b5018615ef07703749673a73d145b5e6ec4f689db8d |
| 1480 | 17750 | 1 | 00011 | 4 | 0.516081989 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9a3c4f11a180d82395084c732a1c5624eaee184e4cf2212510c93140353860c7 |
| 1481 | 17762 | 1 | 00011 | 4 | 0.516081214 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5df3106f4a5921e9eb248df4fb469ae23f9daaa4b1c71ad499bdebd7cd5f4675 |
| 1482 | 17774 | 1 | 00011 | 4 | 0.516080439 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a36d761fcf2e72effef000a2092aee47f9661a21fd60b31a8165fb047c39bf9d |
| 1483 | 17786 | 1 | 00011 | 4 | 0.516079664 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a4249787ad2d3d81db7d4be26e2f92bdc6a458553b7581ebd25caf6be867b426 |
| 1484 | 17798 | 1 | 00011 | 4 | 0.516078949 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b5eee4d644473a5b6f4fc99d54ca0a625c9657bbe620c27f1b2c78ee5afe9fd1 |
| 1485 | 17810 | 1 | 00011 | 4 | 0.516078174 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c409730ca30ed0a09ff0e92cc4e359a6ceba85eb73f12e4acd4c216792fab779 |
| 1486 | 17822 | 1 | 00011 | 4 | 0.516077399 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1c4dafc2caeabd1f20c1a44dbd8057b0f0c00f4b6267076432aa7aec6c6ee240 |
| 1487 | 17834 | 1 | 00011 | 4 | 0.516076624 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ed31cfc3e9eaa0b8e9f0951d1e561697aa5dcfdad8b47ef14c57015821b6fb0c |
| 1488 | 17846 | 1 | 00011 | 4 | 0.51607585 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9bc4892a2cd50e457cad03c99795d2f585bdfcd8aaea28ab27fff0242e821541 |
| 1489 | 17858 | 1 | 00011 | 4 | 0.516075134 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7c1a1bc2b7ba66f14b2d3dc1fd02a6d96893f3a9cde5e696f123f86daaafaa68 |
| 1490 | 17870 | 1 | 00011 | 4 | 0.516074359 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ceb98cac3c1e7984eee2da31a0560006e3451a5ce0e78444199e904b737a8952 |
| 1491 | 17882 | 1 | 00011 | 4 | 0.516073585 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ddfab6f4cfbf48ada835300f1498d1f55f9151168a2e3efe1ba82e4cc8657cdf |
| 1492 | 17894 | 1 | 00011 | 4 | 0.51607281 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 457c6b607c6ed00cbb7aa1862c35028e3b0579c3866f8e52e11883afb41190fd |
| 1493 | 17906 | 1 | 00011 | 4 | 0.516072094 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 34567c13a19ea2a956be59ad48e91394eec5af104964186681371adf6d5a3553 |
| 1494 | 17918 | 1 | 00011 | 4 | 0.51607132 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8fd52800425886900e8e3e84dac56357a2a060f6d038fd93f20b8801286ae40c |
| 1495 | 17930 | 1 | 00011 | 4 | 0.516070545 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 26e41d8aaf8ab3a7343bb6dcb324b0b78f411cf48789af697d844ac8c4c304fc |
| 1496 | 17942 | 1 | 00011 | 4 | 0.51606977 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7d4cdb2ee1d25d0df649f342a29002d551a9bdf66a98dbc37182a28e8ab23f3c |
| 1497 | 17954 | 1 | 00011 | 4 | 0.516068995 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e0e1b67023b18561f5910093ca92113f5fe0b6771f77c5bd8b607c59bad28587 |
| 1498 | 17966 | 1 | 00011 | 4 | 0.51606828 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6bfaf7095a9036afd4f31b0bd1260cb2201112b085dd1c339ec5b6aa3ba9457e |
| 1499 | 17978 | 1 | 00011 | 4 | 0.516067505 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 62b95e3746aa6ee1d939446ab9c0a70db3099f8634aed8a12302a798d6efe7d4 |
| 1500 | 17990 | 1 | 00011 | 4 | 0.51606673 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 091017093c91b5087b6fa0987ff5604631233d03edc1cc1ba058dcc423d382dc |
| 1501 | 18002 | 1 | 00011 | 4 | 0.516065955 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 17999754eb70ea1fee92b350b41f025e55a82f312917545d8ba250ede7efa052 |
| 1502 | 18014 | 1 | 00011 | 4 | 0.51606524 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e085f16eb79c8221429cadb91972c90fe2bb4c7565514cd7fe9618c4177bd79e |
| 1503 | 18026 | 1 | 00011 | 4 | 0.516064465 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b3476ef9ff34b2e25a5f922dcb15dfcd8d91f96017b8944f4590113946ec92a6 |
| 1504 | 18038 | 1 | 00011 | 4 | 0.516063631 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b8bb945bc5c51bba7117c03490ab65b2c21eb2d61ba53d83dcbeb3793fdd221e |
| 1505 | 18050 | 1 | 00011 | 4 | 0.516062915 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 738f1b95917d7a0818468d6634640914979b508a8ce622e502c2c035269ce2b2 |
| 1506 | 18062 | 1 | 00011 | 4 | 0.516062081 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 35033dff607fb28792c588916e79780820ca77a0bfef9d9d4b3a036412d5e175 |
| 1507 | 18074 | 1 | 00011 | 4 | 0.516061366 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0b4bc7b6485ab52b462f7d2e65fe84aab7c7050900928faa1d839630df5dfbb6 |
| 1508 | 18086 | 1 | 00011 | 4 | 0.516060591 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1f7451544a342d282f427eb19c21036c23a66c5f7ea6818fd2bcd7a828f79aa1 |
| 1509 | 18098 | 1 | 00011 | 4 | 0.516059816 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3394dba28629f0d5e8a2405b8e3805acf1dc6573152a47a39c86e134236f0f84 |
| 1510 | 18110 | 1 | 00011 | 4 | 0.516059041 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 15986ee8f08a83a988a1d382c97cac8d73fdc369359ef5e65d108164aaf07e49 |
| 1511 | 18122 | 1 | 00011 | 4 | 0.516058266 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 337ccc66c5dfe1b59390842d933fe82d6612c9546e5e8a1d55ce1e9b75fff673 |
| 1512 | 18134 | 1 | 00011 | 4 | 0.516057491 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0c22f3b558d3e882f0cbaa6978e2a4a6bfec219ce13c6cb57da7b89d872bafa7 |
| 1513 | 18146 | 1 | 00011 | 4 | 0.516056716 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 03aac578b561c69391607fc653ffb20bf4eb66e8e48bfd3bf32544bbf5062eba |
| 1514 | 18158 | 1 | 00011 | 4 | 0.516055942 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | abdb35b61dfc312afaf3dbe4a752c5ee497ebb8e17a8e97963eb1f3e8be8b58c |
| 1515 | 18170 | 1 | 00011 | 4 | 0.516055167 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 331b393c27b7245965661150e8e2da039b0b8689539ea1dbfb6d9f8239a82c92 |
| 1516 | 18182 | 1 | 00011 | 4 | 0.516054451 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a2fe991907b92f77e8ba15fc652aa10b3bb2c0fdb10c06f70884715789a25d2c |
| 1517 | 18194 | 1 | 00011 | 4 | 0.516053736 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e11a2674466bdfd252407c18425b23a16b8c7c6b8a4ee5c8ec7c120342eefbd9 |
| 1518 | 18206 | 1 | 00011 | 4 | 0.516052961 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b2d795509be53a34e54e07e2abe4bb280987edc16898537fe89d2b49bdb8ab72 |
| 1519 | 18218 | 1 | 00011 | 4 | 0.516052186 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4dcccce4c86368d976211f01cc11a793d55108a314316baa3e58455759c8ecdf |
| 1520 | 18230 | 1 | 00011 | 4 | 0.516051412 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 560f7e00fa87bfa65a96d766076876fcd953a79806958eefb159602eecb1f651 |
| 1521 | 18242 | 1 | 00011 | 4 | 0.516050696 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 49a54bff0abdba8b294755f5b89becfdbef12e5aa7d1c0bb7e85296c56c6d05a |
| 1522 | 18254 | 1 | 00011 | 4 | 0.516049981 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0eb2300a59ad3118bf8a482b57708f9075814fe9fb50a0ea69b65e0ca853faf6 |
| 1523 | 18266 | 1 | 00011 | 4 | 0.516049206 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5e1dee6bd618dd0594c1aeb506614c0dcc80f973133fa7045b65b8486fda2149 |
| 1524 | 18278 | 1 | 00011 | 4 | 0.516048431 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | de57b32f087a7ae4ec6a55427270628ffa7436a1e939f921be714e7edbdf6ccb |
| 1525 | 18290 | 1 | 00011 | 4 | 0.516047657 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4545d3968112823e59c82ef89fcae6d6d54dc1a53ecd9d3d2e332a3a32165be7 |
| 1526 | 18302 | 1 | 00011 | 4 | 0.516046941 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f57e4d63aa098af3eb57c49d4816c799741b92b1d7f7e37d262b756f0f382c30 |
| 1527 | 18314 | 1 | 00011 | 4 | 0.516046166 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 33abdf13d03d23c3ba2a74c10c9939fd61616df976f04f71adcdc2debddf3e05 |
| 1528 | 18326 | 1 | 00011 | 4 | 0.516045451 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 185846eed59434319ba18bd0834b0b8bcb288755a0e8d7a8bf2732e00960cba0 |
| 1529 | 18338 | 1 | 00011 | 4 | 0.516044676 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1ae1558c70d69c6def0b1655bdf493fb31d8003b5635681cbb5ca27207c11c56 |
| 1530 | 18350 | 1 | 00011 | 4 | 0.516043961 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3f94fdef67c701b513c7b1114e55b7b31eb5b645645ebac96fbdd713b75c71f4 |
| 1531 | 18362 | 1 | 00011 | 4 | 0.516043186 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d783410ee39aa94b69ff644b6093d41cdd764ccca708e9f76a56c39ef7b9d85b |
| 1532 | 18374 | 1 | 00011 | 4 | 0.516042471 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 59624ad91263b840cc752af93bb6d269c445c0b50a59d945f23a975e903117a8 |
| 1533 | 18386 | 1 | 00011 | 4 | 0.516041696 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 255fb80da60d149c9c4f92c692c6912229f7f2c1512c699ef3b771a2e3fd596f |
| 1534 | 18398 | 1 | 00011 | 4 | 0.516040981 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 81abaf35a4495a314d63f289b76097ed1e59d9f5384836737b698715c7324c68 |
| 1535 | 18410 | 1 | 00011 | 4 | 0.516040206 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5c3a37fc13cbbd3fa59304610b0d5abcbc8ab684924fe75c3256dd51d9728953 |
| 1536 | 18422 | 1 | 00011 | 4 | 0.516039431 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5f5c08bf01c3f40f1bcbb96e54360355493149a547c1ef4dcceacd3cf558c036 |
| 1537 | 18434 | 1 | 00011 | 4 | 0.516038656 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4afd5bc7bcd425fd8e55b3a68df3b067e6fa7505276175a528f1721a3492417c |
| 1538 | 18446 | 1 | 00011 | 4 | 0.516037881 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f2c9a9e8d14753260c6b228c5310ce8e6f60c3ecc340e78d4d4db8ac0c52b872 |
| 1539 | 18458 | 1 | 00011 | 4 | 0.516037166 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 27832cdefdc900e6e4319a0ba92d2f711994b9fea3ff6dd1e1c7d2d49072ee6a |
| 1540 | 18470 | 1 | 00011 | 4 | 0.516036391 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8eeaf39b8b25668b8179fb658e14f651ca02385263203012c2efb74733312cc6 |
| 1541 | 18482 | 1 | 00011 | 4 | 0.516035616 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f00c42cfafade23ffc318c2712c48b3005055e6fbcd715af1ed85ef656b4dc6f |
| 1542 | 18494 | 1 | 00011 | 4 | 0.516034842 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 07229ee62028cac64cb6eb663b1d59ff526bdf7502545ef35ccd86d7fe53356d |
| 1543 | 18506 | 1 | 00011 | 4 | 0.516034007 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3b3963117473d2f476c57e815dbb3afee3725b8912eed1dc1ff4dfd15b3a392e |
| 1544 | 18518 | 1 | 00011 | 4 | 0.516033292 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 2bc76604672618ded5f04f9105356bc522c77c35037d6dfdd72ae83e8c9e3341 |
| 1545 | 18530 | 1 | 00011 | 4 | 0.516032517 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 461f4bef1a0999e6a0da8efd45b807a7d0dc55a9c629f9e036ede2db073b1243 |
| 1546 | 18542 | 1 | 00011 | 4 | 0.516031742 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | fe88d0534d8cc531fb0f221d0559265978237c5a998d9d1bb4fe80aba3a6dab6 |
| 1547 | 18554 | 1 | 00011 | 4 | 0.516030967 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d21ffcbf75412c09fe5b9972098bf57c2ad599fc40ee6d7fbd7dd68630489c99 |
| 1548 | 18566 | 1 | 00011 | 4 | 0.516030252 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b7ffe30029b7e09cc18f54103c58d6ddf9d0f546a491d230788e7a8618c6e570 |
| 1549 | 18578 | 1 | 00011 | 4 | 0.516029477 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 371e0c68afda098188746fb5f36bd9ef90b5d52d5b770dbc6aaa5e302307fef3 |
| 1550 | 18590 | 1 | 00011 | 4 | 0.516028643 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d7591aed8039c77b6de14941e66c10de9361ce3c7a97bf626cbf7759e5ba3984 |
| 1551 | 18602 | 1 | 00011 | 4 | 0.516027927 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3c0acf2298e1a2432b749b2db8d483ed1958e85ce0f709045cb64fa3a4543895 |
| 1552 | 18614 | 1 | 00011 | 4 | 0.516027153 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 741e518890c3dba453c0ac9dbc8bbe3257067501439b7c65f7c42a4ad57cbf75 |
| 1553 | 18626 | 1 | 00011 | 4 | 0.516026378 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 266520a6a50c71cab5dd5f6d4c1e28b61ecf8d26e2d50cae428cc8adf51318a8 |
| 1554 | 18638 | 1 | 00011 | 4 | 0.516025603 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 11156c24856c6a2888e2bd9032bebf5cde055d24e7b11ef6122807e220c9d5f6 |
| 1555 | 18650 | 1 | 00011 | 4 | 0.516024828 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4f115fdc48aa7dad640a019273bf5b2eec9015fdf8b34e6f61bf97019039ef2a |
| 1556 | 18662 | 1 | 00011 | 4 | 0.516024053 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e7499d33785ccac1191714a50174859105091e2a7f58528d83746b5993070063 |
| 1557 | 18674 | 1 | 00011 | 4 | 0.516023278 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cf572dfcc33a1d863e46c367e73988962f8b91c0807c95c2da86153cd0a062b0 |
| 1558 | 18686 | 1 | 00011 | 4 | 0.516022503 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 262870b61cc0c32916a5eac2eef6091a9e0d9cfa349449828f4547340b692dff |
| 1559 | 18698 | 1 | 00011 | 4 | 0.516021729 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1176e39ccb417fbfeda603a071c899afee792e78cb99f630139109d4648169d7 |
| 1560 | 18710 | 1 | 00011 | 4 | 0.516020954 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cbedea9819126afa9e92e5939a0cefbd6e37353f5c96bbd7599bd9f0d9e551ca |
| 1561 | 18722 | 1 | 00011 | 4 | 0.516020179 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 09ba4a584121b35d23e2e9f518f0bc9aa719a4501ff150a9f0e4fe0ab83941a3 |
| 1562 | 18734 | 1 | 00011 | 4 | 0.516019404 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d67fdca1075f3c8167b83a8440835ede963d4fef11a0204039e47cab4d61b55e |
| 1563 | 18746 | 1 | 00011 | 4 | 0.516018629 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 237e3233c64897f73658c629ecf5ce719239142b48de7d23956b6fbed970263a |
| 1564 | 18758 | 1 | 00011 | 4 | 0.516017854 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b8727e8e8dce67c9db5f9a5fdb5a47bb79e061615afbaa7fba146a41354e655a |
| 1565 | 18770 | 1 | 00011 | 4 | 0.516017079 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c0ac54ad2d738b7aefabaad992efd1bb5de417a0968a27cbdf0401ec5a770575 |
| 1566 | 18782 | 1 | 00011 | 4 | 0.516016304 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 05f9ae8b7dd48fa2dbde26523f3ebc38bceb6dbf336d2760530f1d8d5db46953 |
| 1567 | 18794 | 1 | 00011 | 4 | 0.516015589 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 50773b1e6896e2656d05c87471fc7342337c8e998b10040cb0c5f47c5a235402 |
| 1568 | 18806 | 1 | 00011 | 4 | 0.516014755 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 69f6ae07bea7f77947e1475cd85c944b0c91f683b432d87cd003a196977e87b0 |
| 1569 | 18818 | 1 | 00011 | 4 | 0.51601398 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 23a179fa40d00b683ebb2dc04d55a4bc3cdd56f6385728e179fedd8381b2dff2 |
| 1570 | 18830 | 1 | 00011 | 4 | 0.516013205 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 71e7a64387118e85e8f08d20dc2bba93823f306efe53c875573567493afd3cb1 |
| 1571 | 18842 | 1 | 00011 | 4 | 0.51601243 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8b465b602609307dece6524e5a8c9a2551d73e2075483f2ab6f2368016092a6c |
| 1572 | 18854 | 1 | 00011 | 4 | 0.516011596 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 404418249453d7d00d80ae32478168fad2ad2500a300cbed9df01e0fdc8f0a65 |
| 1573 | 18866 | 1 | 00011 | 4 | 0.51601088 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | eb12b6bd2f2d3a04be630e5c1bac920665b43f387a7faaf38088e1be18a22191 |
| 1574 | 18878 | 1 | 00011 | 4 | 0.516010106 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 61b7c298bd06fbc754a2844eec7bcc84f3303d675e67bd95b60780f8a8e9f0e5 |
| 1575 | 18890 | 1 | 00011 | 4 | 0.516009331 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bc5c26f5e1765da3a3341b1f3713c3d56ff926e290da77dfbfaf0401aa2bf671 |
| 1576 | 18902 | 1 | 00011 | 4 | 0.516008496 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b275cd67c1b9e872c07c8e45723fc05fdee88a13b5b1f5d215a0f86fff0456fa |
| 1577 | 18914 | 1 | 00011 | 4 | 0.516007781 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3d68fcd7001d7a07415ddf7e7c75515b1efaecf884f87f7a1d9aad398f097d37 |
| 1578 | 18926 | 1 | 00011 | 4 | 0.516006887 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3a1cac6f4ccebde1b96b2301781f7ea560665ca62521a64cde33f109651c589d |
| 1579 | 18938 | 1 | 00011 | 4 | 0.516006052 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9964b46383d254b572d993c87bc58cec4ca87ffc1bffdbf48ae0f8b92f285979 |
| 1580 | 18950 | 1 | 00011 | 4 | 0.516005218 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 80729ba91379c9e35934a5fe60cf0b2a3546c4bd7cfdf6f8f5438b7a1348e8e7 |
| 1581 | 18962 | 1 | 00011 | 4 | 0.516004384 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 51ad4ef983ab6290683a29eb7f4694a55748ffcb0544f8107ebdb6a3586a1261 |
| 1582 | 18974 | 1 | 00011 | 4 | 0.516003489 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0d63255127b4f1acadb2053e9143382b8bb0c2a47caa1819431a3b891e53b646 |
| 1583 | 18986 | 1 | 00011 | 4 | 0.516002655 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b1cc8662a3017dbed1b24d7fe4e536924fc6c77d3fd52de1a931938667bd8944 |
| 1584 | 18998 | 1 | 00011 | 4 | 0.516001761 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 637c3495ab809973a18202dcbaad598717dc39d54609dd125d075ae3f96f6090 |
| 1585 | 19010 | 1 | 00011 | 4 | 0.516000986 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 317070d5a88603dc12a05469c2b9b73860ee13e945ec93f1a2b4928ecc69bbca |
| 1586 | 19022 | 1 | 00011 | 4 | 0.516000092 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a33e8647b6452e5e1c5292c7d255cdb0a96c732b7a44a39c6398dcb41856c822 |
| 1587 | 19034 | 1 | 00011 | 4 | 0.515999258 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 78f6725a4eb49ee9b76c75d44646fd157fff617bb826cfeccd87cfbd303b5e4b |
| 1588 | 19046 | 1 | 00011 | 4 | 0.515998423 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 70cd0f83653a15db42779b223d35869be01f02da9b8724a8a96399ac656b0992 |
| 1589 | 19058 | 1 | 00011 | 4 | 0.515997529 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | dbfa5bf0d4b9836679953e4e65bf0a616b960ac4c1a571e8f7253a3b2708821f |
| 1590 | 19070 | 1 | 00011 | 4 | 0.515996695 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | eb7fdf47a081e081f79b77b84e009c51a9290939f0284f6ca4d292e40a84e369 |
| 1591 | 19082 | 1 | 00011 | 4 | 0.51599586 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c6dc1f6e2eb8aa8e39fdfb2e7f64fa9f15419e9cc1591d85262863da14387838 |
| 1592 | 19094 | 1 | 00011 | 4 | 0.515995145 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7b4f11bf3c52b5c4596bf0fbcbc742117405dd221356d22f092fe28c1019047c |
| 1593 | 19106 | 1 | 00011 | 4 | 0.51599437 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ce0c8596ca87a7a0c20983a0ce46aad81df747a5a1a987c0c0b62caf703b1003 |
| 1594 | 19118 | 1 | 00011 | 4 | 0.515993595 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6e9c0a4412e480d519d9b9004b24eeba084c67f5dffeef0a4d1a818a4a6c8b04 |
| 1595 | 19130 | 1 | 00011 | 4 | 0.51599282 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4b38ad43200b9198093a420f220a75327b9e901205e99026c47554e0c35b1374 |
| 1596 | 19142 | 1 | 00011 | 4 | 0.515992045 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 2a5f6cce80761700751b9682bfa509eb496a24841ffd31344f49da3a2701f7ae |
| 1597 | 19154 | 1 | 00011 | 4 | 0.51599133 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5b5b11447ee84a017cf5aa1b4d0262e8674866a0287ccd99c6b5fb66ae37d609 |
| 1598 | 19166 | 1 | 00011 | 4 | 0.515990496 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | cb9d2585cc8e0d0528645fdab0f0524e81231035523ab4738ebd96899435447c |
| 1599 | 19178 | 1 | 00011 | 4 | 0.51598978 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3cae4c70be7562f521147a6d9ab95482c07b48d29d4d140184c1503e1a83b3e9 |
| 1600 | 19190 | 1 | 00011 | 4 | 0.515989006 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0c2951f5daa69da0d4840180e1f69c0b008af15eeadbc4625d1bd9938f5d6fe9 |
| 1601 | 19202 | 1 | 00011 | 4 | 0.515988231 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 395328442df6152881491a879d79c0338fda5ad0e9e9bd768830d26298457576 |
| 1602 | 19214 | 1 | 00011 | 4 | 0.515987456 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4f0d6dff07a75b4e451125454570c98914d12793459c5074f4f2db1a28fa94dc |
| 1603 | 19226 | 1 | 00011 | 4 | 0.515986681 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 059cd6131f230ec6dca7b74c2ef692eb2ab3df870ac528a8b793448cd49564a2 |
| 1604 | 19238 | 1 | 00011 | 4 | 0.515985966 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 05f641e62851545699c482b1c3f22ec0994f6137e59b15cdc24deaf5242ee179 |
| 1605 | 19250 | 1 | 00011 | 4 | 0.515985131 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d0087b154c4461f1a2f2b62c91d7f405e687260f756e2ed4bdd8d77caa7f7bcc |
| 1606 | 19262 | 1 | 00011 | 4 | 0.515984416 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c2fee5babfb0f9c494698fa3d7b5a500eca248fdfcedbb9a8fb386decd96200b |
| 1607 | 19274 | 1 | 00011 | 4 | 0.515983641 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ca61d19110611e4bc646605613490d01688501739be86875492e0e3d740c2ba9 |
| 1608 | 19286 | 1 | 00011 | 4 | 0.515982866 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3d17a2eef0be5fe176fb616b05437c68d48f4d595db7166defcff8b1ea4f872d |
| 1609 | 19298 | 1 | 00011 | 4 | 0.515982091 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b9df95862ddc3b841ff5a68ecebd8359cf12ee155c61dc66cd299db8dcddc916 |
| 1610 | 19310 | 1 | 00011 | 4 | 0.515981317 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4b7b3cf0372aa9ab21156b59bbabf3239113308fab65d6fc57880046564e57ea |
| 1611 | 19322 | 1 | 00011 | 4 | 0.515980601 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a114d5fa131a2f7092dee92ba4b124ee9e7b4969d9965031e6c56a3c03e2561b |
| 1612 | 19334 | 1 | 00011 | 4 | 0.515979767 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 07b8e6bf538c867a2cc0ab82b37fa9691cb97dc3a8728914123bed1b867bb070 |
| 1613 | 19346 | 1 | 00011 | 4 | 0.515979052 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 90cd0fbe88944523f8ad018c4a50bc4d37a249b42f6dec76f52adc4795998e16 |
| 1614 | 19358 | 1 | 00011 | 4 | 0.515978217 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a944e6c74ad4da5fade505370699cc31f2e527cdb7cc60ba27ac867a4d6ef2be |
| 1615 | 19370 | 1 | 00011 | 4 | 0.515977502 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5cb2cab070c4c27e13c0a7cf02befb327cb7d78340d03a7c96b4e07d8d361853 |
| 1616 | 19382 | 1 | 00011 | 4 | 0.515976727 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9e1dec7e0f24db8654c11bd43b9735a1a39334e987c718af3cd5022aa2f8d593 |
| 1617 | 19394 | 1 | 00011 | 4 | 0.515975952 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d37838607cfce1c603ce5278919d70d3476f1ecf96ad63f3a9d6257446128cff |
| 1618 | 19406 | 1 | 00011 | 4 | 0.515975177 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3195338140f822b49188e240fa22aa42c10b8b99ce0f2a9733d249722024ad8c |
| 1619 | 19418 | 1 | 00011 | 4 | 0.515974402 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c86ce48cdc4e7ff13d673a931dbc16644e9b6c04c017f8c877ba0c8402a0553a |
| 1620 | 19430 | 1 | 00011 | 4 | 0.515973628 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8caac3a293e608683504494580ac54cf95c54aceee1bca5f51b963990a606140 |
| 1621 | 19442 | 1 | 00011 | 4 | 0.515972853 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f45b8523711b78230de735be25dab13a2d46822758268bbf34844bc839f26f36 |
| 1622 | 19454 | 1 | 00011 | 4 | 0.515972078 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 25bd340d76546c132ba2b1e80315c8372d4cb2fe4d67c71f24fa4eb5b014a732 |
| 1623 | 19466 | 1 | 00011 | 4 | 0.515971303 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 19a64bfa99754995c05835e98599123742d6e3e958d46cd504abbc0e21a24f7b |
| 1624 | 19478 | 1 | 00011 | 4 | 0.515970528 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b2d3061bf5175a4feb61851eb38dc64d920d07d0948bca01e7da2bb719a09cf7 |
| 1625 | 19490 | 1 | 00011 | 4 | 0.515969753 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 20e8d4311e700d75eef39538896b1bc9fc6fa0da4a8834351db9af0cafb3ce99 |
| 1626 | 19502 | 1 | 00011 | 4 | 0.515968978 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ad67cd0690e87ed2c4a0b1f449ee027bcf7f7bbb6d11755c1fcae425fab22038 |
| 1627 | 19514 | 1 | 00011 | 4 | 0.515968204 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d3b2b3752b089d9a419db3b5da78abaa86d02c0dc2b505251862db4abc339bdc |
| 1628 | 19526 | 1 | 00011 | 4 | 0.515967429 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 54ce9fdf9a7b7350c3e1aecc00bd0ba5b7fa0615a09eed01bffea8980f3e9996 |
| 1629 | 19538 | 1 | 00011 | 4 | 0.515966654 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6e6ef963e0a1ae9eb9a589c71cc10248715631e121228c7f03f6145fef0287e7 |
| 1630 | 19550 | 1 | 00011 | 4 | 0.515965879 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 8974a64483ec9fbce1ec24d5d4b876acaa7ddb8ff242662ba452a8f7258e06d7 |
| 1631 | 19562 | 1 | 00011 | 4 | 0.515965104 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 26be24999e4c8cddc30d4a44abaf57347b5a3a4ab21abb2c33a90cb91f9b2a29 |
| 1632 | 19574 | 1 | 00011 | 4 | 0.515964329 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 0a1f7d16ebd74d000c8c5a16c003348273ce432ee82bd966a01a86d721a7ae6e |
| 1633 | 19586 | 1 | 00011 | 4 | 0.515963554 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f48636539b7c1cde6ca06c74714fc3c7cdccd4f6b8d3d11d9b99a12197f4a786 |
| 1634 | 19598 | 1 | 00011 | 4 | 0.51596272 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b86557819e167f0ae32aca5957a0b461a591ec18639ad2d9d3b6607adfcd7230 |
| 1635 | 19610 | 1 | 00011 | 4 | 0.515962005 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 10dbd12acc37463e1e40ac4ab8ffc44f991393a05b7aa7ca60ccd89961699094 |
| 1636 | 19622 | 1 | 00011 | 4 | 0.51596117 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 2968d7afbef7554e49f1d240ad3051649625dd58d98ab29a738d624ee11a6dfd |
| 1637 | 19634 | 1 | 00011 | 4 | 0.515960455 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 55e200ceadaafd7c7f1fcf7cefb7091a2a1726b1c5f0028b48ae1bc7ed282f89 |
| 1638 | 19646 | 1 | 00011 | 4 | 0.51595962 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 80934181bc1ad142febe535461b54a4494758ca6329d28f69894895ebc7a08b6 |
| 1639 | 19658 | 1 | 00011 | 4 | 0.515958905 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 98ec45449427aa6367e439b1f4ec048df6934b62ba42913dfbdad435279d59c4 |
| 1640 | 19670 | 1 | 00011 | 4 | 0.515958071 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f77ff40675de968382556cad1f88b9dddae26e3076b8dbba084ce017e02da40a |
| 1641 | 19682 | 1 | 00011 | 4 | 0.515957296 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 463022b4894c2fc9e46ff3e4be35c437bf00c21e1e4dc82669a068dc9aacfa20 |
| 1642 | 19694 | 1 | 00011 | 4 | 0.515956521 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 57e54b6754e38b20c89f6d4f2b50e63cfa8b0ea1e3caf7384697c7148017f01b |
| 1643 | 19706 | 1 | 00011 | 4 | 0.515955746 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ae4a996b9182cced21be4b70b0adc4598c49caab84070b2c1b366fdd88cad012 |
| 1644 | 19718 | 1 | 00011 | 4 | 0.515954912 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d40ca3c98fc2e2180dc83595fbdcc00340b6d88d6f9c347dff4852f199198242 |
| 1645 | 19730 | 1 | 00011 | 4 | 0.515954196 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 18ce50811bd1e3c2c923e7106282755c2b16ca48ce5e00966e3be8bb490c7d4a |
| 1646 | 19742 | 1 | 00011 | 4 | 0.515953362 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f44e735272d34830695a92be46f38d6e070625f8ae88b12060d9b9ba9c9143a2 |
| 1647 | 19754 | 1 | 00011 | 4 | 0.515952587 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6512456667696705bf27251398ae917a49a7157e9f908450da0321ded4e64d2c |
| 1648 | 19766 | 1 | 00011 | 4 | 0.515951812 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | dbfe5ec6f82fe009722946f24c945e39d631ac4723c8e130a55b4cbcdb43b6fc |
| 1649 | 19778 | 1 | 00011 | 4 | 0.515951037 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 59a50bb3ae4ffce81bc65e83e5f2fdcc6775e399f70154e6b35295b5d299a0e4 |
| 1650 | 19790 | 1 | 00011 | 4 | 0.515950263 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6d16b51237d1d5f99bc7666412f5e57e3e2e528c82ca220251e986ab3d9bb9e1 |
| 1651 | 19802 | 1 | 00011 | 4 | 0.515949488 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ab50d6470175dea2c4cefa84d154d532c1ab5499ca588cad550e76e43ec4cee5 |
| 1652 | 19814 | 1 | 00011 | 4 | 0.515948713 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 475ca4ec56664e2670b723cd17cf05d0c755170198b0c38fd30009c14ad9331e |
| 1653 | 19826 | 1 | 00011 | 4 | 0.515947878 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 7e9f1a1b62af195fcf4bb8b4718af70e8958abd50f743078e5fa6897369b4fcf |
| 1654 | 19838 | 1 | 00011 | 4 | 0.515947104 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 9db8fe66f5f0029662c4d968eaa32301a768f4e2101789164fa97c76cb118281 |
| 1655 | 19850 | 1 | 00011 | 4 | 0.515946329 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3d362793ca72e68a6c10537bef8e2999c2c684801f2b3574f08e9a054c8e7b44 |
| 1656 | 19862 | 1 | 00011 | 4 | 0.515945494 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 43ebe4f038766db3ebb1c1395c7967e14845cc61d477b652d9ce2ab63b1f1165 |
| 1657 | 19874 | 1 | 00011 | 4 | 0.515944779 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 50148459990d22432a688724b3c86f95e2373b572bb1d8e43de0ff1c4be11bea |
| 1658 | 19886 | 1 | 00011 | 4 | 0.515943944 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bcb3465309eacf43f2e64557d0a9735f6a5b2fe3f218efd5aadf8537ff903042 |
| 1659 | 19898 | 1 | 00011 | 4 | 0.51594317 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c902364bb28ef6b8fbe203e9b1295e7bdfb7068a0de1daa5bbe2ace4b732b50a |
| 1660 | 19910 | 1 | 00011 | 4 | 0.515942454 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d18f30273f393c7bb360ff0788049f338e0dc324ff139c3530e1e3a244f43848 |
| 1661 | 19922 | 1 | 00011 | 4 | 0.515941679 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 429a081c72e53a2c6da204d0f396861db993243256f9a03d51ac7023af216a2c |
| 1662 | 19934 | 1 | 00011 | 4 | 0.515940905 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4d5d40995f9bfb84daba41fc649ddc692578c905ce04392fb49819cc2e9f899e |
| 1663 | 19946 | 1 | 00011 | 4 | 0.51594013 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bf7dd06a34785f857358b6e4b7264b2f32c315247770a236d8cbb427bff00672 |
| 1664 | 19958 | 1 | 00011 | 4 | 0.515939355 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 831eb67c19a2dd494e019e722e62f8fb5bccd448a80f2b896e461ada92865145 |
| 1665 | 19970 | 1 | 00011 | 4 | 0.51593858 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a2c3384a344a860bfca76db7198f9360dfe883fbf30efa910871b8f893d2078d |
| 1666 | 19982 | 1 | 00011 | 4 | 0.515937805 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c00e232834f4e8c42ae477caa142b81a8e9004d998654bd3b3267d236add49a4 |
| 1667 | 19994 | 1 | 00011 | 4 | 0.51593703 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 01aff42b85a3f3a5659b828ddadfba7f17a156ef5a91d0eea82ff111c1a5f7e4 |
| 1668 | 20006 | 1 | 00011 | 4 | 0.515936255 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 1268e7b9dc2ea494048c6aaedb2513bc1f3498b916d490cefe3558ea4105cb3a |
| 1669 | 20018 | 1 | 00011 | 4 | 0.51593554 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b94d83bdb6adfee34989b4f4f6c8df64b176a6fb86f665dabf14ceb32118aebd |
| 1670 | 20030 | 1 | 00011 | 4 | 0.515934706 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e2da246444262afe6b24e6721a56ff00512e96712972b43577da975408c40119 |
| 1671 | 20042 | 1 | 00011 | 4 | 0.51593399 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b7eb1d5aa1b90ac0d156424f34689fc3116ab7e073b2f8060a77fe35e32f8e37 |
| 1672 | 20054 | 1 | 00011 | 4 | 0.515933216 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 23e8182a5702a724d9a132f32ad5c2638a1f0e7655f506c05525c983c7ddf0a6 |
| 1673 | 20066 | 1 | 00011 | 4 | 0.515932381 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | ae791052091ec26832fa13fd34c77d2e54dc36905156b36d704a94fa798e7f7e |
| 1674 | 20078 | 1 | 00011 | 4 | 0.515931666 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | bb3f0f3ab1e632f5d6c645d7b673a18b240b457fe19032576f7ea5f004893054 |
| 1675 | 20090 | 1 | 00011 | 4 | 0.515930831 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c970d8cada8d38f5b8c756fb2efe01c4466d8ef4ff2eb200c1a6e4a17cf94f1f |
| 1676 | 20102 | 1 | 00011 | 4 | 0.515930116 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 27945843c52e3d07c4db738a8ce63011a2bb943753ff2cde46d20552d236a813 |
| 1677 | 20114 | 1 | 00011 | 4 | 0.515929282 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5d9acfb0bb4cbfd59f02c6354a26fd4e8ffe22dd64cc94a73d69f390d4005cbb |
| 1678 | 20126 | 1 | 00011 | 4 | 0.515928566 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b319d3ae7357a121bc2583a43666c68c770f1c0acf9819ed00e4ecb3ec65ddcb |
| 1679 | 20138 | 1 | 00011 | 4 | 0.515927792 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4112a50ae66182148d8e60bcca48fc42ccd43d241011562978954946a7491a95 |
| 1680 | 20150 | 1 | 00011 | 4 | 0.515926957 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b3e4900533f26c37040fa1e34cf050ae655393a71b969135f841e6218e83ec95 |
| 1681 | 20162 | 1 | 00011 | 4 | 0.515926182 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 3769a56f648d11db90ddc67ea7446dbdcf1e97dc7bba5831757c512725e5b507 |
| 1682 | 20174 | 1 | 00011 | 4 | 0.515925407 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 06e28eafd39046dfb39d3623a0d544f881a0b338b8bb80619c55979c1f502aea |
| 1683 | 20186 | 1 | 00011 | 4 | 0.515924692 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b175af1518a0ef92226a1b5b8c41ff60770fb86f44f7b823d7da3db65587419b |
| 1684 | 20198 | 1 | 00011 | 4 | 0.515923858 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 398083f56b4f72ae67f586dc0ad5370e1c4e166877125d651ab1d0bde29b05e1 |
| 1685 | 20210 | 1 | 00011 | 4 | 0.515923083 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | fa879c7e6a74a477ca17235e599a9814924509153d40e7ca9e6aea224121f729 |
| 1686 | 20222 | 1 | 00011 | 4 | 0.515922308 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5037ab0842a78672a779af5b6ebf948a01d9b2a579d1cfdded63721750930b25 |
| 1687 | 20234 | 1 | 00011 | 4 | 0.515921772 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 936d1cc9412f42e0691ac10ff97f46297c84fc81b47067e78c9d0921292bd554 |
| 1688 | 20246 | 1 | 00011 | 4 | 0.515921235 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 04dd3a7907dedbbc9b0a8c4254cb9319115fd3b86bccb9919a76d443ccf425b2 |
| 1689 | 20258 | 1 | 00011 | 4 | 0.515920699 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d3239ef7589fddf55cedb7eed79be722b4081e82eb169762f68a13ec991ec9d6 |
| 1690 | 20270 | 1 | 00011 | 4 | 0.515920103 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d3d9298fa2d2192ec5d9d50a10feaa1b23ff44310986bc807b76caaafefe2628 |
| 1691 | 20282 | 1 | 00011 | 4 | 0.515919566 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b7f8e57205332bf9d7593438f5dac95ebc9f7065c51a3664eece5872804b633a |
| 1692 | 20294 | 1 | 00011 | 4 | 0.51591903 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 53b01ec3bc91a4b00ad6a4dc00a26ad0ed0f4a334cd34404d9a62ac9e1c8adbe |
| 1693 | 20306 | 1 | 00011 | 4 | 0.515918434 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | f2230693cd9a6c5f2b512fcb3d988df58241400a0e8149691172fd586b680d70 |
| 1694 | 20318 | 1 | 00011 | 4 | 0.515917897 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 90629169c5b1c993d817edea0eb00c6f1de73f56f56f9cff1d59371b1ad0a3f2 |
| 1695 | 20330 | 1 | 00011 | 4 | 0.515917361 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | d17e7b33317f7a760f27a6673db79282265372b1e06747c3b7041d45a92a19c9 |
| 1696 | 20342 | 1 | 00011 | 4 | 0.515916824 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 987772962bf2abb56b7200eaad7112891a36410a9965139c2eabd77802656b0e |
| 1697 | 20354 | 1 | 00011 | 4 | 0.515916288 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | b4a4f26c03ed9284c2e9a0844e12b490e986f0b82adc241a3ab726c23a84276e |
| 1698 | 20366 | 1 | 00011 | 4 | 0.515915811 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | dd0c8433ec73293fa4f6bcd968c179a5bcecf37d1dd05fb5ae24148c555501ed |
| 1699 | 20378 | 1 | 00011 | 4 | 0.515915275 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c957a86bd21f89fbf446f093bd7e530e3a3c59a3b4fe644cc2be0c43cf738594 |
| 1700 | 20390 | 1 | 00011 | 4 | 0.515914738 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4e35b3d903e20a31aad135a08bf5b09d7cfb139ded73f2475521ed0e102eaa02 |
| 1701 | 20402 | 1 | 00011 | 4 | 0.515914202 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a0630a16acca15a8265c51e505cd062c996077c96a3b7e810636339ee02fc58d |
| 1702 | 20414 | 1 | 00011 | 4 | 0.515913665 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 32ad1ed10f87837feae2740ccded632c67f2d48bf08aacffcc0e3f91f4128851 |
| 1703 | 20426 | 1 | 00011 | 4 | 0.515913188 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c072a987c7abe4e54708537e2b111988941bcbe38ac80eb268040a079ff8ded0 |
| 1704 | 20438 | 1 | 00011 | 4 | 0.515912652 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 5a6c839b6d376f34b6db162341bfce3f7682cc5944da7035601676fc482ba0fe |
| 1705 | 20450 | 1 | 00011 | 4 | 0.515912116 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | c28b6eabccf3a69ff27ef260b0d0a97c3ba20e1951643af88731a2db0f9a9a67 |
| 1706 | 20462 | 1 | 00011 | 4 | 0.515911579 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e4270ddaab3965e1e57a00eefede60ecba53fa3c35186d3efe443ecffcacb914 |
| 1707 | 20474 | 1 | 00011 | 4 | 0.515911043 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 03223942654e7583f0c28934e3ee682efeee3bd4605591c02d0385483d1e463c |
| 1708 | 20486 | 1 | 00011 | 4 | 0.515910506 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a07c89f27abf35d9f4ecc6b692f643fdab24d58e922b1297130f7879c8cd3560 |
| 1709 | 20498 | 1 | 00011 | 4 | 0.515910029 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e9f6c97b19508aac7b0f0cac6acb125c69334a14a71b0acf9b4a5c04e898ecd9 |
| 1710 | 20510 | 1 | 00011 | 4 | 0.515909493 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 4fe27f0292090d4de3300822b80d6abef4ded6a8079fc9a5fe1489d07df07eab |
| 1711 | 20522 | 1 | 00011 | 4 | 0.515908957 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | e9e2450d54eeb72ddbf547906d5c525aae4ec781cd5a9b0f34d39127023daaa1 |
| 1712 | 20534 | 1 | 00011 | 4 | 0.51590842 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 6275c0b4899561081cbb9143d5989d3d97cd4a8775b1cf3aafa06354fb30e64c |
| 1713 | 20546 | 1 | 00011 | 4 | 0.515907884 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 12a2650123cff8f6ae6e845f7f9eb237311571ae8db254c411a5d02c3e6c35b2 |
| 1714 | 20558 | 1 | 00011 | 4 | 0.515907347 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | 51f9090588c976e017399dc4aedcd6984a7258e7d4849ed880da97fb263b745f |
| 1715 | 20570 | 1 | 00011 | 4 | 0.515906811 | PROPOSAL_NO_CLAIM | -1 | - | 4440 | -1,-1,-1,-1 | a9fc24fd0a9ab359a6670a0db26c36715614ecf5138b5e82dae15cdb344e934d |

