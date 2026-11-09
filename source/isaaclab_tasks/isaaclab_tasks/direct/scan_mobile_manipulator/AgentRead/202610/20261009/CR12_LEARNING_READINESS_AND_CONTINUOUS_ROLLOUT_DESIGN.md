# CR12 Learning Readiness、Reward/Observation 契约与连续 Rollout 设计

日期：2026-10-09（Asia/Shanghai）。状态：**SOURCE AUDIT + CONTRACT DESIGN + BOUNDED CPU ANALYSIS 完成；待 GPT 审阅。**

**推荐方案：保留 canonical observation v2（actor145/critic143），冻结简单的 team completion/time reward；优先在单 App 中从真实物理终态连续运行若干完整 episode，在全部 request 退役、相机 OFF、history/ACK 完成后，将已验证数据前缀封存为精确 T_eff，再执行唯一一次原 reviewed HAPPO transaction。** 首轮建议按完整 episode 组使用 gamma=.999、lambda=1，ValueNorm 明确开启；这些都是待审选择，本轮没有更改生产配置。

当前分区 M2/N4 足以继续做学习接线验证，但**尚不足以证明学习到更优任务分配**。本次真实有效 actor 行仅4/224=1.786%；保留的有限名义轨迹显示，各任务顺序都受相同最低到位时间约束。在沿用本次相机耗时的条件下，无 NO_CLAIM 的四种顺序组合具有完全相同的 C 时序和 completion/time reward。不能靠增加人为奖励项掩盖这一限制。

本轮 **App=0，真实 CR12 rollout=0，HAPPO optimizer update=0，checkpoint load/save=0，Git 写操作=0**。只读取历史运行，执行标准库 CPU 计算与26项合成契约检查；没有导入 Isaac/Kit/torch、创建模型、使用 CUDA、仿真、渲染或重跑历史资格。本轮不继承上轮未用的2次 App。

## 1. 当前基线与证据边界

实际 HEAD 为 `main / b8c04d87db4eb720e845b4ebe794761f44d59ea5`，暂存区为空。已有 Host、shared/single 入口、录像、策略实现/测试/报告及 ZIP 等 dirty/untracked 保持。本轮生产代码修改为0；新增两份离线 repro、两份紧凑分析 JSON、本报告，只局部更新 TASK_PROGRESS/REPORT_INDEX，不整理历史库存。

路径：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`；`E=scripts/environments/`；`Q=source/isaaclab_tasks/test/`；`L=logs/scan_assignment/20261009_cr12_learning_readiness/`。cwd 为 `E:\Project\IsaacLab_HARL`，Python 为 `C:\isaacenvs\isaac45_harl\python.exe`。下文源码位置对应当前工作区，不把 HEAD 版本当成全部实际输入。

已阅读 AgentRead/AGENTS、交接/索引、[初始接入方案](CR12_POLICY_EVALUATION_AND_LEARNING_INTEGRATION_PLAN.md)、[首次实施及原生FAIL](CR12_POLICY_EVALUATION_IMPLEMENTATION_REPORT.md)、[启动恢复及真实PASS](CR12_POLICY_EVALUATION_STARTUP_RECOVERY_AND_RUNTIME_REPORT.md)、必要的[Phase B关闭报告](../../202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md)和相关生产代码。Phase B 已 COMPLETE / GPT REVIEW PASS / CLOSED；本轮不重新验收，不恢复删除的 smoke checkpoint。

用户本轮已接受 `CR12_POLICY_EVALUATION_COMPLETE_LOOP_PASS` 的报告级结论。实际历史证据目录为 `logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/`：result、224行trace、supervisor、preflight/model manifest、terminal/history/ACK及 evidence_summary 相互对应。固定 E1/M2/N4、seed20261009、两独立fresh HAPPO actor145→256→256→5和中央critic143→256→256→1；4/4任务、112 transitions、1344业务physics、672render、warm2另计、4有效决策、220forced、四条合法claim/request/custody/OFF/C/receipt/退役；旧terminal累计[2,2]与143维sidecar、ACK/pending0，自然退出229.266秒，新App1/3后停止。旧120×0 FAIL及根因UNKNOWN保持。

本轮分析前后复核历史冻结直接输入96/96、installed模型源码8/8字节一致；历史result/trace/supervisor/preflight读前读后哈希一致。没有从历史 JSON 构造可训练 rollout：它没有保存本次学习所需的完整对象链、所有 storage/RNN 槽及冻结模型/ValueNorm 状态。

| 结论层次 | 当前支持 | 不能扩大成 |
|---|---|---|
| Phase B已验证 | 原事件collector、reviewed HAPPO/ValueNorm、rollover/quiescence、optimization checkpoint/fresh-process continuation | CR12已训练，或公共入口已开放 |
| CR12评估已验证 | actor真实proposal→authority→物理执行→terminal/history/ACK | 连续episode、训练reward、完整collector rollout |
| 本轮源码确认 | canonical组件和窄回调存在；以下硬约束可定位 | 只凭shape相同即接线成功 |
| 本轮CPU分析 | 实际trace重算、候选reward/折扣、明确合成边界检查 | 新PhysX结果、真实GAE rollout或更新 |
| 本轮建议 | reward、continuation、prefix seal、backend binding与准入分阶段实施 | 已实施或已获GPT REVIEW PASS |

## 2. 两条调用链与最窄接口对应

当前 CR12：`Host actual problem/P2 → I1 physical/current evidence → I2 bundle → I3 actor raw/logprob/DVM → I4-2 → resolver/claim/Store/P2/effective → Host D12 execution → producer/authority facts → receipt/退役 → 旧terminal sidecar → logical rebuild → OPEN → facade history copy/ACK`。只有 Host 推进共同physics/render时钟，只有原domain决定任务真相。

原学习：`private learned route → EventTerminalLearnerCollectorV2 + actor storage → critic timeline/GAE → execute_real_isaac_single_transaction_v1 → execute_full_learner_transaction_v1 → actor order/factor → critic/ValueNorm → audit/rollover/quiescence`；成功后由调用者推进 progression。没有需要重写的 HAPPO 算法。

| 实际接口与源码位置 | 数据/约束 | CR12接入判断 |
|---|---|---|
| `E/_cr12_event_policy_bridge.py:119–146` capture/validate；`T/assignment_event_policy_evidence.py:357,824`；`assignment_event_policy_decision.py:489` | actual problem、P2与同一OPEN window→严格I1/I2 identity、145/143、mask/DVM | 底层函数可复用；当前bridge终止后拒绝capture，不可直接作为连续route supplier |
| `T/assignment_event_actor_collection.py:527` I3 | 原raw、behavior logprob、可用动作、DVM、next RNN；NO_CLAIM raw=N | 已在真实CR12评估运行；storage必须保留proposal，不能换成effective |
| `T/assignment_event_learned_route.py:659` `_compose_dormant_event_learned_policy_route_v2` | callbacks包括 admitted_reset/current supplier+validator/capture_i42/step_i42/action_builder；固定T、actors、critic、critic_buffer | 可复用组合思想及在线验证；尚无CR12 learning binding |
| 原 step callback：`assignment_harl_wrapper.py:776` | `(discrete_actions, *, decision, layout=None, action_builder=None)`；route传runner_actions、layout=`env_agent_action` | 与bridge `step_policy_proposals(envelope, *, bundle=None, critic_value=None)`不等价；新增显式raw-tensor adapter并原样解码/交facade，不伪造envelope |
| route `:399,457–551` reset/collect_step | 一次admitted reset；每步V/I3/I42/physical→next I1/I2→terminal transport→collector/actor slots | 即使最后一步terminal，仍须读取rebuild后的current bundle作t+1槽；当前bridge `_require_live`/`_stopped`阻挡此路径 |
| actor storage `assignment_event_actor_collection.py:804,886` | `create_event_policy_actor_slot_storage_v2`；`insert_transition(slot, proposal_envelope, next_decision_bundle, next_active_masks)`；obs/mask/DVM/active为T+1，raw/logprob为T | exact slot及canonical对象identity必须匹配。busy continuation仍保存actor时间行，但loss仅active∩DVM |
| terminal transport `assignment_event_terminal_learner_transport.py:493` | `attach_event_terminal_infos_to_harl_step_v2`把旧history DTO放`infos[env][0]`，不从新P2重建 | facade已copy/ACK与learner消费是两个寿命；新增binding仍须按旧key逐次对账 |
| collector `assignment_event_critic_buffer.py:366,507–515` | reward `[E,M,1]`、V `[E,1]`、shared `[E,M,S]`、dones `[E,M]`；实际只插`rewards[:,0]`和`share_obs[:,0]` | 新reward边界先验证全部robot team reward严格相同；当前collector没有此一致性检查 |
| critic buffer `:234,266` | `insert_event`、`compute_event_returns`；全部T槽写满、returns仅算一次 | forced全部进入critic/reward时间序列。满T时模T cursor回0，不能把`buffer.step==0`当空rollout；看written bitmap和actor next_action_slot |
| real adapter `assignment_event_training_real_isaac_adapter.py:1001–1095` | route不poison、actor cursor=T、critic全written、returns未算、terminal key对账；`real_environment_resets==1 && real_rollout_steps==T` | 不硬要求ScanEnv类型，但依赖真实route/storage/guard；计数不能谎报。CR12 ledger/seal资格需独立显式检查 |
| full transaction `assignment_event_training_full_transaction.py:996–1149` | immutable plan/frozen inputs、actor顺序/factor、critic/VN、audit、rollover、S10 | 保留算法及验证器；不能拿stock `.train()`替代 |
| `assignment_optimization_checkpoint.py:239,512,744–749` | progression；generic save与exact semantic config比较 | 本轮不save/load。成功transaction及S10后才推进，不是收到C后推进 |

原route reset可调用一次；一次外部admitted reset与多个内部logical episode rebuild语义不同。新ledger必须分别记录物理初始化、显式reset、domain rebuild、完整physics transition、collector slot、update generation。单App中确实只有一次admitted reset时可保留原`==1`事实；若B多App方案产生多个reset，不可冒报1或删旧断言。

原 real adapter 的 `live_value_normalizer` 不能随意传None：`:1091`无条件调用denormalize，GAE的非空normalizer还要求installed ValueNorm及同device。当前CR12只做网络input LayerNorm，ValueNorm未创建；新学习profile必须明确构造与冻结ValueNorm，不能根据I5b单独支持None推定完整transaction支持None。

**禁止双重更新：** route `finish_rollout():554–646`已经算returns、调用actor/critic trainer并rollover；real adapter又拥有一次returns和完整transaction，且拒绝已算returns。学习入口只调用`collect_step`及一次reviewed入口，禁用误触finish_rollout的trainer callback。当前评估入口/bridge保持单episode默认，不用去掉旧stop来冒充新模式。

## 3. 推荐 Reward：真实完成优先，执行时间作为简洁代价

第一篇研究的主要目标应是：在真实可执行与生命周期一致的前提下获得任务完成，并减少完成所花费的团队时间。视点外部给定，不把图像/重建质量、NBV、机器人动作平滑、负载均衡等全部并入首版奖励。负载、欧氏ranking cost及真实路径耗时可以先作为解释指标。

推荐待审契约 `cr12_team_completion_time_v1`：

```text
ΔC_t = 本完整transition新增、owner-qualified、去重后的真实authority完成任务数
Δτ_t = 本transition受控physics ticks × physics_dt_seconds（秒）
r_team,t = ΔC_t − 0.004 × Δτ_t
r_env,robot,t = r_team,t，对同env全部robot相同
```

对D12/dt1/120，普通transition为−0.0004；一次C为0.9996；两次C为1.9996。它是旧候选 `5ΔC−0.002(Δτ/0.1s)` 整体除5，保留完成/时间相对权重，以“一份真实完成=1”定义单位。旧候选本身合理，可作为相同目标的未归一化形式；**不宣称整体缩放在entropy/loss/clipping/ValueNorm与有限优化下数值行为完全等价**。新单位需进入semantic config，不能把旧critic值自动当成校准价值。

独立判断理由：420步/42秒内推荐时间总扣分最多0.168，小于一次完成1；未折扣、同样可比的有限轨迹上，它明确偏向完成数量，其次比较时间。该权重是可解释的首版工程选择，并非从一次成功识别出的最优超参数。折扣以后会额外偏好早完成，**不保证严格的词典序“任何4完成都胜过任何3完成”**；若论文要求绝对deadline/硬优先级，应单独冻结约束目标，不能只靠口头称“completion优先”。

合理备选：`r=ΔC−0.02Δτ`，即每完整步−0.002，最大时间代价0.84；它比推荐式强5倍惩罚等待，仍没有新增奖励项。适合未来明确更重视makespan的目标，但当前名义顺序无耗时差异，放大时间权重并不能创造任务分配信号，因此首轮不优先采用。

| 候选，历史112步离线重算 | 普通步 | t55/t111各两C | 总完成奖励 | 总时间扣分 | 未折扣和 | gamma=.999折扣和 |
|---|---:|---:|---:|---:|---:|---:|
| 旧候选5ΔC−0.002/步 | −0.002 | 9.998 | 20 | 0.224 | **19.776** | 18.201469825 |
| 推荐ΔC−0.004/秒 | −0.0004 | 1.9996 | 4 | 0.0448 | **3.9552** | 3.640293965 |
| 备选ΔC−0.02/秒 | −0.002 | 1.998 | 4 | 0.224 | **3.776** | 3.470684619 |

这些数值来自历史owner/C/receipt时点及受控tick，**未写回Host/result/trace、未插入collector、未计算生产训练returns**。实际Host `E/_cr12_lifecycle_host.py:809–811`仍返回每robot零reward，占位注释明确no learner。

奖励事实与边界必须这样定义：

- C来源为本次immutable authority result的新增`completed_tasks`，并与pair-attributed C、pre-final owner、claim/custody/OFF/receipt一致。t55新增t1/t3，t111新增t0/t2；terminal覆盖四任务不是再次奖励四次。PNG保存、scanner到位、request SUCCEEDED_OFF均不能单独写C。
- 一次reward slot键至少绑定run、domain、episode、transition、facts-consume/receipt；一次completion键绑定run/domain/episode/task。重复receipt或同episode重复task C应拒绝，而不是静默再加分。history copy、ACK、rebuild没有新physics/reward slot。下一episode同task编号是新的episode任务实例，不能借reset重放旧成果。
- MOVING、WAITING_DATA、CLOSING、idle/正常保持、必要保留claim退出，只要Host实际推进完整transition，均扣真实时间。warm/setup在采样前单列；未来受控返程不能藏进“免费reset”。仅墙钟等待或optimizer计算、无physics推进，不虚构业务ticks；也另计实际墙钟成本。
- R自身奖励0；发生R的完整步仍扣时，后续重新认领仅首次真实C得完成奖励。U/执行失败不直接加人为罚分；合法完整authority结果照常计时间，真实终止分支单列。安全异常/partial block/admission abort不是正常done，不能补成0.1秒slot或让它凑满buffer。
- 只推荐完全相同team reward，不保留旧own-credit。新增reward adapter输出前验证`[E,M,1]`、finite、dtype/device、各robot严格相等，再交只取robot0的原collector；不能给robot0全局、robot1个人奖励却期待collector自动平均。

未完成episode不再补“缺失任务×1”终止罚分：没有获得C本身已少奖励，额外末端罚分会改变目标/重复计权。ALL_TASKS_COMPLETED与NO_FEASIBLE_TASKS_REMAIN是真terminal，零bootstrap；**原TIME_LIMIT是带旧episode bootstrap的截断**。因此“42秒采样边界”不能同时被声称是严格无后续价值的任务截止日期。首版保留原TIME_LIMIT语义、报告截断时覆盖率，不把其bootstrap悄悄清零；若要硬deadline优化，须另外审阅研究契约，本轮不改authority reason。

不推荐首版加入：旧9D action-rate/reach penalty（不是CR12的关节/努力代价）、欧氏距离当真实路径/能耗、仅为反向顺序更短而增加人为path罚分、固定负载均衡项（可能牺牲可完成任务）、ON/PNG/OFF单独奖励（鼓励中间事件而非合法C）、NO_CLAIM直接罚项（实际耗时已收费；合法等待不等于错误）。未来确需真实path/energy成本，应先有积分量、单位、归属与可验证测量。

## 4. Observation：首版保留v2，承认部分可观测性

首版接线推荐保留145/143，不因可添加字段就扩网。当前actor只在I2 policy row进行新选择；EXECUTING走forced、DVM0。分区任务不共享，等待/关闭状态不会给busy机器人产生合法新task决策；新增phase无法解决当前顺序reward相同的问题。**这足以限定首版接口验证，不等于v2在任意CR12调度问题上具备Markov充分性。**

实际字段零基半开区间如下（schema `assignment_event_profile_schema_contract_v2.py:491–575`，I1 `assignment_event_policy_evidence.py:942–969`）：

| 字段，固定顺序 | actor | critic | 来源/归一化 |
|---|---|---|---|
| selected robot identity | [0:2] | 无 | one-hot |
| 全部robot physical | [2:34] | [0:32] | 每robot16项：base xyz/yaw sincos、scanner xyz/wxyz、reach、range min/max、FOV half-angle cos；长度/spacing |
| robot lifecycle | [34:44] | [32:42] | EXECUTING/NEEDS_ASSIGNMENT/WAITING/UNAVAILABLE one-hot+available |
| task pose | [44:72] | [42:70] | xyz/spacing、unit quaternion固定符号 |
| task lifecycle | [72:96] | [70:94] | 六状态one-hot |
| ownership | [96:108] | [94:106] | task owner含none |
| current owned task | [108:118] | [106:116] | 每robot含none |
| failed pair | [118:126] | [116:124] | binary |
| explicit physical feasibility | [126:134] | [124:132] | 固定pair允许表 |
| geometric ranking cost | [134:142] | [132:140] | scanner→viewpoint欧氏距离/spacing |
| completed workload | [142:144] | [140:142] | authority completion_count/N，非剩余工作量 |
| episode progress | [144:145] | [142:143] | episode_steps/420，clamp[0,1] |

本profile spacing=1m、dt1/120、D12、每步0.1s；critic不是拼接两个actor。v2没有关节q/dq/q_cmd、controller积分/段状态、capture phase、pending OFF、binding年龄、request使用数或进程剩余预算。相同scanner/P2可能对应不同关节构型、等待/关闭/退出；这些隐藏量影响到完成剩余时间、可达路径、另一机器人是否值得等待和critic估值。对于后续共享/异常/复杂路径任务，它们可能是实质缺口。

旧“每robot五维phase one-hot+一维binding elapsed”是一个待审候选，不是当前字段。若未来确需采用，建议新版本的执行扩展而非重写P2：

| 候选新suffix | 定义/时机 | 类型、单位、顺序 |
|---|---|---|
| phase[5] | NO_BINDING_HOLD、APPROACH、ACQUIRING、OFF_CLOSING_PENDING、CLAIM_RETAINED_EXIT；closing含已OFF但待authority消费的块末保持，每完整OPEN边界用当前binding与typed request状态互证；非法组合拒绝 | 每robot float32 one-hot，固定r0再r1；无binding不能把diagnostic None当OFF=false |
| binding_elapsed | 从原authority claim commit/binding birth所处business physics clock开始，到当前完整边界的受控physics差；不从ON/fresh/rebuild墙钟开始 | 秒/42，clamp[0,1]；无binding为0。跨rollout cut继续，只有本长binding完成receipt-backed retirement解除后才清零，R信号本身不清零 |

如果两网络均追加这6M项，新显式schema应为actor157、critic155（原prefix完整保留，追加r0六项再r1六项）；若只扩critic，需要独立的actor/critic版本对，不得偷偷声称仍为原v2。binding_elapsed不是准确剩余时间，也不能替代controller/q/dq或动态路径证据。当前metadata未冻结birth tick投影，需新typed只读execution evidence绑定同domain/episode/claim/window；runner诊断不能变成authority任务状态。

尤其不能直接one-hot `runner.execution_phase`：`E/_cr12_capture_runner.py:49,340,353`正常流程该辅助字段会停留WAITING_DATA，而真正CAPTURE_CLOSING/SUCCEEDED_OFF来自`runner.request.state`；共享退出又须结合execution_phase优先映射。新snapshot必须在同一边界采样并校验，不靠字符串猜P2真相；当前 `Host.policy_execution_snapshot:813–840`明确只是缓存诊断。

若未来扩schema，须一并版本化descriptor及normalization、I1 current与pre-reset projector、I2 bundle校验和I4同源mask、space/model factory、terminal critic sidecar/audit与TIME_LIMIT投影、actor/critic storage、collector验证、profile、checkpoint semantic config/shape拒绝。old v2及old sidecar不能就地改解释；145/143权重也不能补零冒称157/155兼容。本轮仅计算尺寸，不实施该候选。

静态feasibility与动态准入必须分开：当前Host的`r == task//2`只表示固定fixture pair范围；I2将其与P2 lifecycle结合，不证明从任意actual q到目标的路径。request_limit与剩余1812tick reserve在claim/adapter bind后才校验，可能使合法actor动作触发admission abort。episode progress只能间接表达剩余episode时间，不能表达进程quota/实际剩余路径时间。未来若这些约束频繁影响决策，应设计显式resource/admission evidence与版本化policy contract；本轮不把它们伪装成physical infeasibility、静默删候选或改原mask。

## 5. 稀疏决策、完成延迟与折扣

| 历史真实量 | 数值/说明 |
|---|---|
| 物理时间行 | 112×E1×M2=224 |
| 有效actor active∩DVM | 4；每robot2；密度**1.785714%** |
| forced continuation | 220，98.214286%；仍有critic/value/reward时间行 |
| 决策时点 | t0和t56；每robot选择间隔56 transitions=5.6s |
| 选择→C | t0→t55末端，t56→t111末端；各经历56完整步=5.6s |
| discount指数 | reward在t55/t111槽，向选择槽回传指数55；不能把5.6s与55个折扣乘法混淆 |
| 首次支持 | r0={t0,t1,NO_CLAIM}、r1={t2,t3,NO_CLAIM}，各2个真实task候选 |
| 第二次支持 | 每robot剩1task+NO_CLAIM，支持数2；不算“两个可选task” |
| 原选择概率 | exp(logprob)：r0首0.3265803、r1首0.3342563、r0次0.4994531、r1次0.5037323 |

以上概率只还原实际被选动作，不能从单个logprob推断全部logits或证明均匀分布。四条task proposal，实际NO_CLAIM为0；合法NO_CLAIM未从支持中删除。

原Phase B默认gamma=.99、lambda=.95作用于0.1秒物理transition，不是每次决策。当前CR12 profile尚无训练buffer/gamma/lambda，不能说它已经训练使用这组值。GAE源码 `assignment_event_gae_returns.py:364–418`允许以下候选，原公式保持：

```text
δ_t = r_t + gamma × bootstrap_t − V_t
A_t = δ_t + gamma × lambda × trace_continue_t × A_(t+1)
```

| 参数，仅CPU递推分析 | gamma^55 | (gamma×lambda)^55 | gamma^111 | 折扣半衰期 / GAE trace半衰期 |
|---|---:|---:|---:|---|
| 旧默认.99/.95 | 0.575355 | **0.034256** | 0.327723 | 6.897s / 1.130s |
| 备选.999/.99 | 0.946459 | 0.544550 | 0.894889 | 69.280s / 6.272s |
| 推荐首轮完整episode组 .999/1 | **0.946459** | **0.946459** | 0.894889 | 69.280s / 69.280s |

旧lambda并非数学错误，但在fresh critic和55步延迟稀疏C下，大量优势由尚未校准的中间value差分主导，末端完成的直接TD传播只剩约3.4%。推荐首轮完整true-terminal数据用lambda1保留完成信号；该分支的`returns=A+V`等于discounted Monte Carlo return，而GAE advantage是该return减V，不需要重写算法。代价是更高方差；更大/噪声场景才考虑.99或其他lambda，不能声称本次已找最优超参。TIME_LIMIT与普通T cut仍有bootstrap，不能把所有lambda1片段都称作完整MC。

将历史fresh critic的已记录数值仅用于**示意计算**，推荐reward下有效决策槽结果为：

| 离线组合 | A(t0) / A(t56)，两个robot共享team value | return(t0) / return(t56) |
|---|---|---|
| .99/.95 | 0.499672 / −0.173747 | −0.441524 / −1.142476 |
| .999/.99 | 2.011365 / 1.420215 | 1.070169 / 0.451486 |
| .999/1 | 4.581490 / 2.839853 | 3.640294 / 1.871123 |

这些是给零reward评估的未训练网络输出事后套用候选公式，**不是生产returns或已验证advantage**。finite、方差非零不等于好的任务credit：t0尚有四任务、t56只剩两任务，本就可以产生不同return；不能据此证明task0优于task1。合成TIME_LIMIT检查明确使用旧sidecar值，不使用新episode current值；真terminal断bootstrap和trace；rollout cut用当前next value、不产生done。

reviewed minibatch先对B=T×E划canonical分片，再与DVM∩active相交（`assignment_event_training_plans.py:189–241,519–536`），不是先压缩有效行再均匀分配。现每robot仅2有效行，2 minibatch×5 epoch可能成为10次单样本step，或5次双样本step+空片跳过；不是10份独立数据。advantage按每robot全部有效行归一化，两个异值约为±1/√2；singleton/零方差的raw-finite fallback也不能成为非退化准入的替代。

## 6. 当前场景能学什么，不能学什么

只读保留 `20261009_cr12_policy_evaluation/repro/path_preflight.json`：四序列[0,1]、[1,0]、[2,3]、[3,2]的八段名义到位均为600ticks。`E/_cr12_pose_control.py:610–630`要求4秒reference结束后，至少121稳定样本/1秒才到位；零位移目标也受此下界。这不是本轮重跑FK/PhysX。

本次真实每request：600pose+2fresh+60OFF=662，等待D12块末额外10，672ticks退休。在**其他顺序也保持fresh2/OFF60且没有NO_CLAIM/guard延迟**的条件下，四种双机顺序组合均在672/1344各发生两个C、总makespan1344ticks=11.2s；任何只依赖C和时间的固定系数reward，其逐步序列及折扣回报都相同。相机与tracking的反事实耗时没有PhysX证据，故这是条件名义推断，不是四次真实测量。

名义scanner分段弦长和仍有差异：每robot正序约0.021327185m、反序约0.010699269m。这些是离散端点弦长，不是积分轨迹长度、关节努力或能耗；当前固定reference时长使几何差异没有自动转成完成时间差。不能把它临时加进reward制造“学到了顺序”。

多episode在参数冻结、RNG继续前进且不每episode重新seed时可以出现不同task次序和NO_CLAIM。NO_CLAIM真的耗时，因而可能带来真实return差异；学会少等与学会更好的MRTA分配必须分列。若task顺序始终等时等回报，HAPPO无法凭该reward辨识更优顺序，非零梯度/entropy变化也不构成分配优势证据。

建议当前fixture仅作为A数据契约、B一次更新工程验证载体。C“更优分配”需要以后具有真实可选性且**实际完成时刻/执行开销随合法选择变化**的固定规模任务实例；先验证差异来自任务与物理约束而非人为奖励。该后续实例本轮不设计共享布局、不修改目标/控制器、不展开baseline/消融/多seed矩阵。

## 7. 连续 Episode：物理、相机、身份和窗口

当前 terminal 顺序不能倒置：旧authority terminal及sidecar → execution receipt/custody交付与Camera/adapter退役 → Host logical rebuild → step返回/原runtime完成Ak并打开OPEN → facade复制旧history并atomic ACK。**ACK不是打开OPEN的动作**；它清除terminal消费门，未ACK时新claim/physical step仍被原domain拒绝。collector消费已复制DTO，不二次ACK或从新P2读旧成果。

Host `_logical_rebuild:488–519`要求无runner/binding/pending、健康OFF hold、无UNAVAILABLE；保留actual q/dq/q_cmd/scanner/clock，episode_steps归零，原domain episode generation递增、transition保持，最后finished=True。**新episode继承真实终态**是推荐方向，但必须新增显式learning profile并验证下一条actual路径，不能仅将finished改false。

| 对象/计数 | 连续设计要求 | 当前阻挡或未验证 |
|---|---|---|
| actual q/dq、q_cmd、scanner、base/root/controller、global clock | 原样延续；冻结root；readback记录controller/引用状态，下一goal从当前actual/q_cmd绑定 | logical rebuild只证明瞬时不变；从各终态到任一合法下一task的有限路径与tracking未运行 |
| 返回固定初态备选 | 必须走实际受控安全返程，记录时间/代价/身份及episode归属 | 不推荐首版；不能teleport或把返程藏在免费reset中 |
| Host horizon | episode horizon420、process总预算分开；total_transitions持续递增 | `:743`当前total_transitions>=horizon是全App限制 |
| request计数 | 每episode每robot最多2；lifetime累计不清零；K8时每Camera最多16正常request | Host `:280` requests_started跨episode；dual setup `run_cr12_single_view_capture.py:429–433`固定limit2；camera prepare目前仅integration limit2/3 |
| Camera/product | 每robot prepare/init1，跨episodebegin/OFF/retire；最终release一次 | 新lifetime cap须显式配置、bounded验证；domain rebuild不会消除Camera限额 |
| fresh baseline | `max(native current rendering_frame, lifetime highest_source_frame)`加ON rational source time，并绑定请求的物理boundary；保留单调全局clock | 不重置frame序号来假造fresh；不同Camera/product身份保持隔离 |
| custody/history | 原readonly数据按长身份保留到合法消费；内存/文件保留策略显式有界 | ACK不等于可丢custody；不能以落盘成功替代采集成功 |
| 新episode OPEN | continuation gate要求上一history已ACK、无live资源，读取已经rebuild的P2 | 禁止再次facade.reset或将UNAVAILABLE自动变健康 |

最小identity层次：

| 身份 | 生命周期/用途 |
|---|---|
| run_instance_id + retained domain identity | 单App实例及唯一authority域；跨App必须有namespace，不比较裸内存地址 |
| episode generation | 每logical rebuild递增；任务id仅在同episode解释 |
| claim/request长身份 | run/domain/episode/robot/task/claim_token/source+committed store/goal/capture/attempt；跨transition与rollout cut保持 |
| publication/window/transition | 每次决策/物理事务的短身份；transition进程内单调，不能每episode归零 |
| facts consume token / receipt / terminal key | exactly-once事实、交付和旧历史关联；不与collector slot混用 |
| collector slot / rollout generation / update generation | slot仅本数据块0…T−1；rollover重置slot，不重置physics/claim；update仅成功事务后递增 |

请求lifetime扩容是工程资源预算变化，需要新profile明确批准与检查，不能被描述为“domain已经支持所以相机自动支持”。有限旧路径证明也没有覆盖所有终态邻域到下一episode目标；L2必须在原guard不变的条件下补这一窄集合的CPU/真实证据。

CPU可覆盖列出的有界路径候选；L2一App两episode的真实PASS仅覆盖该次冻结policy实际采到的跨episode路径与并行时序，其余仍属名义资格或未观测。L3是在同样原guard下的新有界运行，不能由L2推出全部动作历史均有PhysX资格，也不为凑覆盖强制动作、改mask或追加采样。

## 8. TIME_LIMIT、rollout cut、abort与物理更新边界

| 事件 | reward/critic | 物理/collector处理 |
|---|---|---|
| ALL_TASKS_COMPLETED | 最后新增C奖励+完整步时间，true terminal零bootstrap/断trace | 旧sidecar/history保全、receipt后退役、safe rebuild、copy/ACK、新current槽 |
| NO_FEASIBLE_TASKS_REMAIN | 只有真实authority可定；已完成奖励不回收，零bootstrap/断trace | UNAVAILABLE等物理条件仍可能使CR12不能安全继续；不得绕rebuild安全门 |
| 合法TIME_LIMIT | 完整步时间；旧episode sidecar bootstrap、断跨episode trace | 源码存在无binding/runner/pending且健康OFF的安全路径；本次成功轨迹未覆盖，须专项验证 |
| busy TIME_LIMIT | 不因reason看似TIME_LIMIT就当正常数据 | Host虽先检查OFF/hold/health，adapter可能仍保留live binding；随后`terminal_live_request`拒绝rebuild并poison。整批禁更新，不合成done |
| rollout T cut | 当前next value bootstrap，非done，claim继续 | 不reset、不retire、不额外C；collector窗口与physics身份必须一致 |
| admission abort | 没有完整新physics slot，不补reward/terminal | claim/binding可能已提交；保留raw/effective与副作用、poison、禁更新 |
| unsafe/partial block | partial实际ticks单列成本，非完整训练slot | 原安全机制停止，不能向上取整成0.1秒、伪TIME_LIMIT或补样本 |

原reserve1812ticks没有改变：episode_steps<=269时新请求才满足剩余要求；若合法NO_CLAIM拖至更晚才选task，claim/adapter bind后会拒绝。它是明确的后端准入异常，不是actor非法动作，也不能通过换seed、删task mask或补一次C修复。

**不能在任意busy OPEN暂停后直接update。** `E/_cr12_single_view_capture.py:15–16,315–341`有capture60秒/close30秒真实墙钟上限；runner使用time.monotonic，停止physics不会暂停这些计时。learner S10 quiescence也只证明优化状态干净，不证明physical request已结束。

“先固定T封存，再继续tail到安全terminal后更新首T”也不是当前接口的捷径：runtime已离开T-cut identity，real adapter末尾current validator会失败；将current bundle改成tail又破坏rollover必须保留原slotT的digest。改写slotT会篡改bootstrap含义。这个冲突甚至可能在optimizer后才暴露，不能试跑碰碰运气。首轮优先采用下一节的完整episode组精确封存，future fixed-T pause/cut资格单独设计。

## 9. 采样方案取舍与完整 Episode 组封存

| 项目 | A：单App物理连续episode（推荐） | B：多个独立App完整episode组成批次 |
|---|---|---|
| 物理一致性 | actual/q_cmd/clock/Camera连续；需终态→新task资格 | 每App显式物理初始化，不能假称连续；setup成本逐次记录 |
| policy冻结 | 同对象、同参数/VN、同RNG流，直到一次update | 须确保同冻结行为权重及VN；不能每App重新fresh初始化后混为一个policy |
| 身份/collector | 同retained domain，episode递增；现有对象链最接近可复用 | 多domain/reset，需新的namespace、汇总/terminal关联；不能拼裸对象identity |
| storage | 固定T_max在线收集，完整episode边界封存精确T_eff | 每episode有效长度不同仍需拼装/封存；并未免掉collector工作 |
| terminal/bootstrap | 最后完整terminal可在物理静止安全边界update | true terminal独立清楚；跨App不能用前App的新current当后App初态 |
| 成本 | 一次构造/一次release，增加跨episode资源资格 | 多次构造及旧原生启动风险，数据/模型运输更复杂 |
| 原transaction | 一次真实admitted reset事实可能成立；仍需新seal与backend证据 | 原reset==1无语义基础；必须新backend binding，不能改旧validator |
| 可复现性 | 固定seed一次、episode不重seed、预算和停止规则预声明 | 须记录每App初态、行为模型/VN身份与RNG规则；本轮无checkpoint授权 |

推荐首个学习数据批次按**预声明K个完整合法episode**收集，不因其中出现NO_CLAIM、差回报或不同顺序而丢弃。先令现有canonical route/buffer使用明确T_max容量，在线仍走所有原validation/I3/I42/terminal collector，维护同一bundle对象链；到K个episode结束且physical quiescent时停止收集。`K`不是actor样本数，下一节另设样本准入。

在线还需小型committed-prefix journal：保存每次成功`collect_step()`返回的exact `EventDormantLearnedStepReceiptV2`（bundle、envelope、facade result、next bundle、HARL六元组）及observer `I5a_critic_buffer_insert`交付的exact `EventTerminalCriticEvaluationBatchV2`。只有整个step成功返回才commit journal。现actor storage没有保存envelope对象，critic buffer也没有保留该canonical batch；不能事后从tensor grid或JSON猜造。journal只引用必要canonical数据，不复制RGB数组；其容量与T_max绑定。

需要新增、尚不存在的显式 `seal_completed_prefix_v1`：

1. 验证前缀[0,T_eff)全部完整、无poison、T_eff≤T_max、无holes，全部actor与critic cursor/identity一致、returns尚未计算；最后为合法terminal，下一current已经ACK且资源无binding/runner/pending、OFF/healthy hold。禁止为了封存而制造terminal。
2. 冻结实际在线的expectation、envelope、current/next canonical bundle对象引用及原slot值。要求`envelope.decision_bundle is current_bundle[t]`，`next_bundle[t] is current_bundle[t+1]`；不能按JSON同值重造或套用本轮旧评估trace。
3. 经新受校验的导入/迁移接口建立**全新exact T_eff** actor storage、critic buffer、route continuation state/ledger。保持原raw/logprob/DVM/active、value/RNN/masks、reward、reason/timeout值、terminal keys、final current identity；进行逐槽字节/identity/digest对账。
4. terminal消费/timeout value是在线已经完成的事实，迁移不得再次执行原collector消费、ACK、采样或timeout forward。允许目标storage通过原insert接口逐槽复制已验证数据；迁移insert计数与真实physics/collector消费计数分开记录。新ledger获得同一数据块的一次更新所有权，旧T_max容器标SEALED/不可继续或更新，防两条路径重复训练。
5. 禁止原地改`episode_length`、伪造cursor/written、用零padding填到T_max、只压缩DVM行或跳过full transaction验证。若现有公共constructor/insert不足，新增最小显式prefix-import API及CPU测试；不得用反射改私有字段当成已经支持。

可复用目标actor factory及原`insert_transition`自然推进cursor；目标critic新建T_eff后用原`insert_event`逐槽导入原evaluated batch，满T_eff时cursor自然回0且written全true。目标不调用`reset()`来虚构第二次admitted reset，也不再次`consume_before_optimizer_update`。新增collector ownership-transfer/import API验证源collector/buffer、journal、terminal keys、目标buffer与唯一seal token，原子提交迁移凭据；失败时冻结并禁更新。源route新增独立`SEALED_TRANSFERRED`退休状态，保留可读证据并阻止collect/finish/reset/ledger清理；不能用poison模拟正常退休。源prefix的actor cursor=T_eff、critic cursor=T_eff%T_max、written恰为连续前缀，目标cursor/ledger只能由受校验构造和insert/transfer形成。

该方案比只加回调多一个受审封存接口，但避免复制HAPPO算法，并把动态episode长度、真实物理安全终点和固定T更新器明确衔接。已有collector没有该能力，**本轮不能宣称直接调用原real adapter即可训练**。准确新backend binding应验证seal证书、T_eff、真实reset/rebuild/physics ledger，然后共享原evidence/plan preparation及`execute_full_learner_transaction_v1`；保留旧入口/断言，对新的资源所有权与rollover资格做显式扩展。细节须L1 CPU先定，不能延至optimizer已开始后才验证。

L2可以先使用固定容量canonical collector证明两episode在线插入而不update；L3之前再证明prefix封存与新binding。这样不会为赶一次更新把collector、物理continuation和optimizer一次性揉成未验证系统。

## 10. 一次 Reviewed Update 的准入与建议数据量

首轮建议预声明 **K=8个合法完整episode**、单App、单seed20261009只初始化一次、期间actor/critic/ValueNorm参数冻结，RNG正常前进。按本次无等待样本估计，T_eff约896，每robot16个task有效决策，其中8次有两个可选task；NO_CLAIM会增加有效行和时长。**16/robot是首个工程验证的保守最低样本门，不是统计充分性或论文性能样本量。** K达到后若不满足门限则停止，不继续补episode挑样本；任何abort保留整批失败，不剔除坏episode重新凑8个。

首个待审更新配置建议actor/critic各1 epoch、各1 minibatch，避免把16行重复优化5轮或切成稀薄片段；gamma=.999、lambda1、ValueNorm enabled；网络/Adam原结构及基础lr保持显式记录。这里更改的是未来profile配置，不是HAPPO算法。全部T_eff行仍用于critic，actor loss只用真实active∩DVM。预期optimizer/ValueNorm计数必须从本次immutable plan推导，不硬套旧Phase B的5/10步。

| 准入检查 | 可检查条件/失败处理 |
|---|---|
| 真实样本及采样身份 | 建议预冻结每robot至少16个active∩DVM，其中至少8个实际task proposal、至少4行原支持含≥2个真正task候选；这只是首个工程数据门，不能仅靠重复NO_CLAIM凑数。冻结原obs/mask/raw/logprob/RNN/proposal/effective，不把forced算有效 |
| 选择与概率 | 实际raw均在原支持内；behavior logprob对应采样模型/原mask；不同任务和NO_CLAIM是否实际出现如实统计，不要求事后强制某动作 |
| reward/C | 每个新owner-qualified C一次且仅一次；receipt/退役/episode key对齐；完整时间扣费、全部robot team一致；R不冒C |
| critic序列 | T_eff个reward/value/reason/事件slot与T_eff+1 state/RNN/mask；forced不压缩；slot、物理ticks、true-terminal/timeout bootstrap一致 |
| episode隔离 | final current与旧terminal分离；copy/ACK及collector keys一致；不跨run/domain/episode复用C/R/receipt |
| returns/advantage | finite；使用旧ValueNorm统一快照denormalize；有效行分布有可解释非退化差异，不只靠fresh value噪声、singleton fallback或t0/t56任务数不同凑方差 |
| 信号解释 | 将“等待与选择task带来的时长差异”和“task之间分配优劣”分开；若仅任务顺序等回报，A/B可作为接线审计，C仍不成立；若连解释得通的有效优势都没有，禁止更新 |
| batch/plan | B=T_eff×E，partition覆盖无漏重、有效样本数与mini兼容、empty-loss如实；预先冻结actor顺序、优化期数、训练行与counter目标 |
| 开始更新前 | seal证书、actual current/final slot、physical OFF/no binding/no pending、learner未poison、模型/VN未变、没有历史batch别名可二次更新 |
| 实际更新证据 | actor/critic梯度/loss/参数与Adam变化finite；计划的backward/step实际发生；全零/非有限或任何中途错误即poison，不记成功 |
| factor与ValueNorm | behavior、pre-update、post-update logprob分开；DVM外ratio精确1；按原顺序actor/factor→critic每minibatch先VN update再normalize/forward/loss |
| 成功边界 | 原audit、rollout mode、grad/permit清空、critic→collector ledger→actor rollover、S10全部通过；CR12物理仍静止安全；之后才progression |

A“rollout契约有效”、B“一次更新数学/工程链有效”、C“策略学到更优分配”是三个结论。A/B可以通过而C未证明；不能把学会不等待、entropy降低或一次参数变化写成MRTA性能优势。当前场景对C的不足是本报告的明确结论，不以追加奖励项/改seed/人工C解决。

优化checkpoint语义以后应新增显式版本mapping：CR12 backend/profile、E/M/N及ordered IDs、actual schema/normalization、reward公式/单位/事实源、dt/D、episode与process/request预算、continuation/封存规则、T_eff及配置容量、gamma/lambda、网络/ValueNorm、epoch/minibatch/actor order、LR/progression约定。generic checkpoint的canonical JSON strict comparison可保留；旧M3/N12权重、旧reward和旧schema不能误认成CR12。T_eff若跨update可变，须区分“配置容量/停止规则”与“该代实际T_eff证据”，设计严格恢复规则，不把任意T变化默认为兼容。本轮未load/save，也不承诺优化checkpoint等于物理场景或随机轨迹精确恢复。

## 11. 分阶段最小实施方案（均需后续独立授权）

| 阶段 | 最小新增/修改点 | CPU与真实验证 | 成功/停止与证明边界 |
|---|---|---|---|
| **L1 契约冻结与封存接口CPU** | 新`T/assignment_cr12_learning_contract.py`定义reward/ledger/version；新`T/assignment_cr12_rollout_seal.py`及必要critic/actor prefix-import API；新显式learning profile/config。保留v2、authority、resolver、原eval默认 | typed C去重/team一致、时间/abort、terminal/timeout/cut；canonical对象链/online前缀与exactT_eff逐槽等价、单次ownership、禁止旧容器继续/二次returns；原reviewed validators正反例。App0 | 数据契约与封存适配有CPU依据；不能证明真实continuation或优化成功。对象identity/terminal sidecar不能完整迁移时停止研究该接口，不绕validator |
| **L2 单App两个连续episode+collector** | 新`E/_cr12_event_learning_backend.py`、`E/run_cr12_learning_collection.py`；Host窄learning profile区分process/episode预算与terminal continuation；Camera lifetime显式扩至每robot4、仍每episode2；同root/目标/控制/guard不变 | 当前终态邻域→合法下一task有限路径CPU；canonical callbacks与ValueNorm只读、完整team reward/collector；新App建议1次，两个episode、显式总预算、history/ACK/nextOPEN、同Camera重复begin/retire、T_eff封存可只审数据不优化 | 必须两episode真实合法运行且原始数据全留；safe TIME_LIMIT若未真实到达仅保留CPU/源码资格，不冒称运行覆盖。native/guard/admission/identity失败按原机制停，不使用旧额度、不重验旧case |
| **L3 有界数据组+唯一reviewed update** | 新`T/assignment_cr12_event_training_adapter.py`及单次私有update入口，显式seal/backend ledger；尽量提取共享evidence准备而不复制full HAPPO；trainer误用fail-closed | L2接受后，预声明K8/T_max与墙钟/请求caps；全部样本原样保留，样本/优势准入→prefix seal→唯一原full transaction→S10/physical quiescence→progression；不checkpoint | A和B逐层判断；任何不足/异常不更新、不追加样本凑数。成功也不证明C，不自动开始连续训练、checkpoint或新场景 |

不需要改：任务authority状态机、claim/continue/release/receipt语义、raw/effective分离、HAPPO数学与factor、原安全/contact/data成功标准、机器人资产/root/视点/PD、已接受单/双机/shared默认及录像路径、公共train/play gate、installed HARL。

预算估计只来自历史一个样本，不能当授权或性能保证：models_ready→episode_completed的184.359秒/112≈1.646秒/transition，包含诊断、terminal与release开销；构造31.172秒，全树229.266秒。L2两个无等待episode约224步，业务窗口粗估369秒，加启动/收尾约7分钟；若按每episode420步最坏上限840步，则约1383秒业务，**建议新任务上限1800秒/构造180秒、1 App**，不是承诺900秒足够。

L3 K8无等待名义896步，约1475秒业务，加启动/更新/收尾约26–30分钟；实际NO_CLAIM/相机延迟会更慢。建议新任务另审 **1 App、每episode420、T_max及process总业务上限2048 transitions/24576 ticks、每Camera lifetime16 request、构造180秒、全树4200秒**；约3371秒的2048步粗估留出启动/优化/收尾余量。进程上限可能在8episode前触发，此时整批不更新；process cap不是TIME_LIMIT或terminal，按原fail-stop/teardown记录实际OFF确认或STOP_UNCONFIRMED、partial ticks及退出，不承诺正常receipt retirement，不补步凑K或扩大预算。所有新request仍需独立episode与process剩余准入，不降低1812 reserve；具体预算由L2真实两episode时长再收紧。以上不启动本轮App，不继承旧2次余额。

## 12. 本轮实际CPU命令与交付检查

全部在`E:\Project\IsaacLab_HARL`执行：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -I -B -c 'import sys; print(sys.executable)'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261009_cr12_learning_readiness/repro/analyze_learning_readiness.py --output logs/scan_assignment/20261009_cr12_learning_readiness/repro/analysis.json
& 'D:/miniconda3/condabin/conda.bat' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261009_cr12_learning_readiness/repro/analyze_nominal_orders.py'
& 'D:/miniconda3/condabin/conda.bat' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261009_cr12_learning_readiness/repro/analyze_nominal_orders.py' --check
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X pycache_prefix=E:\Project\IsaacLab_HARL\logs\scan_assignment\20261009_cr12_learning_readiness\repro\syntax_cache -m py_compile logs/scan_assignment/20261009_cr12_learning_readiness/repro/analyze_learning_readiness.py logs/scan_assignment/20261009_cr12_learning_readiness/repro/analyze_nominal_orders.py
```

解释器身份匹配；命令均exit0。第一脚本解析112对真实proposal/transition、验证raw/logprob/mask/DVM前后不变、四个owner-qualified C与receipt、受控tick差、候选reward/GAE；26项合成检查覆盖reward去重/原子拒绝、R后C、跨episode任务实例、history/ACK/rebuild非reward事件、partial/abort拒绝、true-terminal/旧TIME_LIMIT bootstrap/rollout cut、schema尺寸及独立reset/rebuild/collector计数。它们是**设计模型检查，不是生产authority/collector测试**。另有9份定向生产源码AST解析，没有import或行为执行。

第二脚本强校验三份历史输入哈希，读取四个保留名义序列、八段600tick与真实request分解，计算四种组合的条件C时序/名义弦长；没有重跑名义控制器或PhysX。两份新脚本py_compile通过；32个主报告链接及新增导航存在性、空白/scoped diff通过；最终96+8输入、历史raw与HEAD保持，暂存区为空。未运行旧51/44资格套件、没有GAE生产张量或大日志库存。

仍需GPT审阅的选择：推荐reward单位/相对时间权重及TIME_LIMIT研究口径；v2作为首版接口baseline的部分可观测限制；单App继承物理终态与prefix seal；gamma/lambda、K8及有效样本门和低重复更新配置。关键可实施路径已经明确，不因本轮设计完成自动转入L1生产修改或运行。若接受，先做L1，不把L1/L2/L3合并成大规模开发。

本轮已完成并停止。`logs/` 下repro/分析JSON及所引用历史raw是本机ignored证据，不保证新checkout自带；未打包、上传、提交或修改ignore。旧报告形成时的待审/FAIL/HEAD及原始账本保留；最新已接受状态仅局部写入交接和主题导航。

## 辅助证据对应表

| 结论/检查项 | 文件位置 | 关键定位 | 用途与限制 |
|---|---|---|---|
| 本轮CPU结果与来源 | [analysis.json](../../../../../../../../logs/scan_assignment/20261009_cr12_learning_readiness/repro/analysis.json) · [离线脚本](../../../../../../../../logs/scan_assignment/20261009_cr12_learning_readiness/repro/analyze_learning_readiness.py) | source_sha256、observed、candidate_rewards、discount_and_GAE_arithmetic、26 checks | 历史重算/候选数学；不是训练rollout |
| 顺序可辨识性 | [nominal_order_analysis](../../../../../../../../logs/scan_assignment/20261009_cr12_learning_readiness/repro/nominal_order_analysis.json) · [脚本](../../../../../../../../logs/scan_assignment/20261009_cr12_learning_readiness/repro/analyze_nominal_orders.py) | 四序列/八段、四组合、条件耗时、弦长 | 条件名义推断，非反事实PhysX |
| 最新真实闭环 | [result](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/result.json) · [trace](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/policy_execution_trace.jsonl) · [supervisor](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/supervisor_result.json) · [summary](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/repro/attempt_01_evidence_summary.json) | t0/55/56/111、4C、143sidecar/ACK、exit0 | 已接受历史结果；本轮App0 |
| 当前backend与资源约束 | [Host](../../../../../../../../scripts/environments/_cr12_lifecycle_host.py) · [bridge](../../../../../../../../scripts/environments/_cr12_event_policy_bridge.py) · [capture](../../../../../../../../scripts/environments/_cr12_single_view_capture.py) · [execution adapter](../../../assignment_cr12_execution_adapter.py) | reset/bind/step/rebuild、stop、wallclock、receipt | 生产只读；不以诊断代authority |
| canonical schema/决策 | [v2](../../../assignment_event_profile_schema_contract_v2.py) · [I1](../../../assignment_event_policy_evidence.py) · [I2](../../../assignment_event_policy_decision.py) · [profile](../../../../../../../../scripts/environments/_cr12_policy_profile.py) | 顺序/尺度、145/143、mask/DVM、fresh model | 当前已实现；phase/elapsed未扩 |
| 在线collector与storage | [route](../../../assignment_event_learned_route.py) · [actor storage](../../../assignment_event_actor_collection.py) · [critic/collector](../../../assignment_event_critic_buffer.py) · [terminal transport](../../../assignment_event_terminal_learner_transport.py) | callbacks、exact对象链、reward第0行、T/T+1与旧history | 当前契约；prefix seal尚不存在 |
| returns/更新/恢复 | [GAE](../../../assignment_event_gae_returns.py) · [real adapter](../../../assignment_event_training_real_isaac_adapter.py) · [full transaction](../../../assignment_event_training_full_transaction.py) · [plans](../../../assignment_event_training_plans.py) · [checkpoint](../../../assignment_optimization_checkpoint.py) | bootstrap、count gate、factor/VN、rollover、exact semantic config | 保留reviewed算法/validator；本轮未执行 |
| 接受边界与历史 | [Phase B closure](../../202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md) · [旧实施FAIL](CR12_POLICY_EVALUATION_IMPLEMENTATION_REPORT.md) · [新评估PASS](CR12_POLICY_EVALUATION_STARTUP_RECOVERY_AND_RUNTIME_REPORT.md) | 历史状态/本轮用户接受 | 原文不回写；不重新验收 |
