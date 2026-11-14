# 移动共享 CR12：H3 学习任务选择有限对照方案

日期：2026-11-11。状态：**SOURCE / DESIGN ONLY，待用户/GPT审阅；未实施、未运行。**

推荐保留当前 E1/M2/N4 五个合法 pair，在同一移动 CR12 原生执行链上，fresh W0 随机采样 **一个完整 episode、一个 exact-prefix batch、一次 reviewed HAPPO 更新**得到 W1；另用三个 fresh App 分别进行 W0、W1、nearest 的确定性评估。合计四次 App、一条训练轨迹、一次更新、三条评估轨迹。只保存独立评估所需的两组 actor 权重与语义配置，不建设多更新、优化器恢复或长期续训平台。

这是一次固定实例的学习接入与实际效果比较，能报告更新后选择/完成进度是否改变，不能估计平均学习收益、证明收敛或一般算法优势。一条轨迹的有效 actor 决策很少，结果可能没有可见变化；仍按约定收口，不为了优势追加采样。工程接通、参数更新、任务效果三项分别报告，**不另设三个原生运行验收阶段**。

事实基础为[现状报告](../20261110/MRTA_CURRENT_STATE_AND_REMAINING_WORK_REVIEW.md)，不重开旧 proxy、Phase B、固定底盘 CR12 L1–L3 或原共享 nearest 正常目标。原生 H2 独立；U12/U4继续暂缓。

## 1. 本地状态与权重来源

只读核对：`main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，与交接一致；暂存区为空。已有 TASK_PROGRESS/REPORT_INDEX 修改及11月10日两份未跟踪报告均保留。未核验远程、加载权重张量或扫描全部实验目录。

**本次未定位到可直接承担移动共享 H3 对照的已训练权重。** 定向核对结果如下；文件存在和方法适用性分开判断。

| 候选来源 | 已知训练语义与当前可用性 | 本轮处理 |
|---|---|---|
| 旧 Fixed12 / N50 proxy | M3/N12或M3/N50；July20 contract_c actor/shared/action为1059/3183/51，任务来自构件mesh固定CSV，不是当前四个WORLD目标。离散任务经proxy控制器转换为9D任务空间增量；旧奖励含coverage/动作等多项。July20 `configs.json`仍在原run目录，历史效果有效 | 不作为当前M2/N4共享CR12学习权重；任务集合、机器人身份、执行和奖励均不同，不是只改维度即可使用 |
| Phase B优化checkpoint | M3/N12 event-v2、actor421/critic418/action13、旧12任务身份、Isaac task-space proxy；完整优化保存/恢复已验证。原checkpoint_manifest/semantic_config仍存在，未绑定当前CR12 reward receipt合同 | 证明保存机制已完成，不证明权重适用于当前物理场景/任务映射；本轮不恢复其tensor或重建旧奖励实验 |
| 固定底盘CR12 policy/L3 | actor145、critic143、Discrete5；r0{0,1}/r1{2,3}，固定WORLD任务和固定根位姿；L3确有一次真实更新及相同完成—时间奖励，但当时禁止checkpoint，报告明确没有保存；原记录目录仍存在 | 没有可恢复的L3训练权重证据。即使另有同维权重，也不能默认适用于移动共享：pair语义、目标、时间尺度和执行代价不同 |
| 当前移动共享入口 | 原生成功来自nearest；provider只含nearest/seeded_random，没有共享训练/actor导出记录 | 新建W0并在**本场景原生采样和更新**得到W1；不是跨后端迁移 |

July20配置保留的奖励项包括global/own coverage scale=5/2、duplicate scan=.25、reach violation=.05、action rate=.01、time penalty=.002，另有assignment/no-progress项；这是旧配置系数摘录，不在本轮重构最终reward公式，更不等于当前authority `ΔC−.004Δτ`。

旧L3 `Cr12LearningProfileV1`将时域锁定为42s/420步、scene spacing=1及每机每episode两次请求；当前bridge采用spacing=4、逻辑117.5s、请求容量[2,3]。schema字段布局相同不等于归一化或任务语义相同。新权重manifest必须绑定当前schema全描述、尺度、机器人/任务顺序、场景与执行profile、奖励版本；不能只记录145/5。

W0是训练开始前同一模型的快照，W1是唯一一次成功reviewed更新后的快照；预先选择W1，不保存“best用于选优”。训练前后评估均加载这些固定快照，fresh actor完成任务只记接入/训练前结果。跨proxy训练再原生评估不属于推荐方案；若以后讨论，需独立定义迁移兼容性及证据含义。

## 2. 现有实例足以进行什么有限比较

采用 `scripts/environments/configs/cr12_shared_task_m2n4_development_v1.json` 原任务WORLD目标、初始位姿、五pair和当前speed-margin执行策略；不改任务数、路线、可行域或奖励。只有t0共享，r0可做t0/t1，r1可做t0/t2/t3。

| 实际选择 | 可能影响及边界 |
|---|---|
| t0由r0还是r1领取 | 分配负载可成为2+2或1+3；两个pair有各自站位，后续路程和团队等待不同。Owner仍由正式resolver/Claim决定，网络不能直接指定最终归属 |
| r0内部顺序 | 若取得t0，可t0→t1或t1→t0；若未取得，仅完成t1。初始至两个站位及续接路线不同 |
| r1内部顺序 | 在合法未占有任务中选择t0/t2/t3；若t0归r0，仍可比较t2→t3与t3→t2。若取得t0，已有第三请求实现可以承载三个任务，但该组合没有被nearest的2+2原生成功代验 |
| NO_CLAIM及同时竞争 | canonical action4解码为−1，合法policy行可等待；等待消耗业务时间。两个actor可同时提议t0，由原resolver消解。EXECUTING行强制继续，不是可自由抢占决策 |

配置中的名义初始scanner欧氏成本为r0对t0/t1约1.494/.736m，r1对t0/t2/t3约1.265/.336/.626m；运行时从同边界actual scanner重新计算。nearest成功轨迹是r0:t1→t0、r1:t2→t3，4C、55.700003s、AUC_H .74787234。它不证明另一个合法归属或顺序也一定正常运行。

[共享设计](../../202610/20261030/CR12_SHARED_TASK_SCENARIO_AND_EVALUATION_ENTRY_PLAN.md)“13条路线/名义过程”已有明确成本差：旧名义速度下nearest顺序48.6s、替代归属73.5s，均是**旧设计数值模型**，不是当前speed-margin的原生预测或策略胜负。部分短路线受最小时长约束，距离差可能不转化为时间差；定位、Camera和OFF也会影响完成次序。因此保留现有场景即可提出有限比较问题，不据此保证可测优势，也不新增选择数或收益准入阈值。

## 3. 共同执行条件、模型及结果定义

三个评估组为 **W0 / W1 / nearest**。各自一个fresh App、一个相同初态episode；机器人初始station/q、任务目标/pair、Camera配置、speed-margin、W5交接和原失败收口规则一致。使用同一工作树版本及输入配置；现有后补CPU证据不被冒称已统一原生复验。记录实际初始source，不新增更紧位姿匹配阈值；初始化若未建立，记工程失败，不当策略效果。

共同链：`当前actual problem + P2/I1/I2 → proposal → 原resolver → effective assignment → 原preclaim/Claim/binding → 移动/定位/Camera → authority Complete → delivery/退役/ACK`。nearest仍调用原solver；actor独立提出raw动作，不额外做最近优先、替换NO_CLAIM、预设任务顺序或批内去重。两者合法集合和resolver完全相同；提案方式不同本身就是比较对象。

模型复用L1的两套非共享前馈HAPPO actor（145→256→256→5）、central critic（143→256→256→1）、LayerNorm、ValueNorm及训练参数：actor/critic LR=.0005、各1epoch/1minibatch、gamma=.999、lambda=1、clip=.2、entropy=.01；其余直接引用原 `model_args/algo_args`，不做调参/奖励重构。新profile使用当前完整schema、spacing=4、逻辑H117.5s。bridge返回的7D scanner observation不能充当145D actor输入。

**学习计算推荐CPU；执行仍是当前CR12原生App/关节/Camera后端。** 当前domain、I1/I2、sidecar和resolver张量在CPU；将小型actor/critic/存储放CPU可保持canonical对象/设备一致，无需迁移整个domain到CUDA或复制伪造跨设备身份。真实HARL backward/Adam仍是真实学习，`source_kind=cr12_runtime`由采样来源决定，不因模型CPU变成`cpu_synthetic`。这是新组合的源码可行设计，非已运行结论；旧builder“formal必cuda”属于L2 profile，不静默复用该标签，新增显式共享构造参数。

训练用seed **20261111**（初始化、采样和actor-order分别记实际状态/用途）；只一个训练seed。评估W0/W1统一 `deterministic=True`，nearest确定性，无solver seed、无随机几何；固定评估初始化seed **20261112**仅便于复现非策略随机源，不构成第二个训练seed。三条评估不重复凑样本，不报告显著性/置信区间。W0/W1结果相同也有效，说明这一预算与该解码下未见行为改善，不等于所有采样策略等价。

奖励直接复用 `Cr12TeamRewardLedgerV1`：每个完整D12槽 `ΔC − .004×Δτ`，两机收到同一标量，ΔC来自该domain的owner-qualified authority结果且同episode/task去重。reward admission绑定该槽实际admitted P2；首槽从 `set_business_origin` 后首业务区间起计，后续从前一完整D12边界连续计数；在authority finalize后、逻辑reset前消费outcome。

Δτ沿用L1名义时基：实际业务tick数×1/120，完整D12为.1s、代价.0004；warm/setup、主机推理/优化等待、关闭时间不混入机器人业务时间。AUC/makespan继续用共享原生source时钟：native dt为float32(1/120)，H=14100×native_dt≈117.500006128s；逻辑H=117.5s。二者小量表示差异明确保留，不声称两种秒数逐位相同。异常partial区间保留执行证据，不补成完整训练槽。

主要指标复用 `S/_cr12_shared_evaluation.py:reduce_trace`（下文S为`scripts/environments/`，T为原任务目录）：

- `C(t)=已由authority确认的不同完成任务数/4`；最终完成比例在固定H或全完成吸收终态定义。
- `AUC_H=(1/H)∫₀ᴴ C(t)dt`，按真实完成事件阶梯积分；全完成后统计补1至H，无需继续physics。未到H即工程失败的未知尾部不补零/补成功，保留已观察前缀，完整AUC记不可得。
- `makespan`仅在4个不同任务全部Complete时给出；未完成为null/right-censored，并保留观察时长。不能拿只完成较少任务的较短运行时间当效率优势。
- 团队reward、有效DVM行/多候选行、raw/resolved/effective动作、t0归属、每机顺序及参数/动作概率变化辅助解释；不是新增指标平台。旧proxy coverage/reward不参与本表。

nearest新运行只用于本版共同条件对照，旧55.7s成功作为参考，不代替新对照行，也不重新打开正常闭环验收。

## 4. 最小接线：哪些复用、哪些必须改

这不是只给provider增加一个方法名。必要改动集中在**异步D12与同步collector的连接、明确的共享profile适配、终态后单次更新和actor导出**。不改authority、resolver或机器人控制数学。

| 位置 | 直接复用 | 本次拟新增/修改 |
|---|---|---|
| `S/_cr12_multi_robot_bridge.py`、provider | actual problem、I1/I2、mask、resolver、preclaim、effective binding及finish_pending | 在同一已封存bundle上选择nearest或learned提案；保留原对象身份，不重新采另一个bundle。训练连接保存proposal envelope/behavior logprob；actor只在DVM行推理，forced行沿canonical规则 |
| `T/assignment_event_learned_route.py:collect_step` | 当前critic值、I3a envelope、I42绑定、terminal attach、I5a消费、actor/critic槽插入及prefix journal | 对现有单步流程作窄的begin/complete拆分，原同步`collect_step`仍按顺序调用同一实现。begin产生并保留expectation/value/envelope/decision；当前runtime执行D12后complete消费**原facade_result**。只允许一个真实未完成槽，不重新实现HAPPO或通过日志重建canonical身份 |
| `S/_cr12_multi_robot_runtime.py`/bridge | 原主线程begin_block/finish_block、source/Camera/终态sidecar、两类退役与ACK | 初始化一次模型和route；H3由route统一调用一次初始facade.reset，bridge复用该结果，避免两个入口各reset一次。begin接提案，finish接reward及一次collector commit，最终T+1捕获已逻辑重建的P2；collector不调用App.update或自行推进physics |
| `T/assignment_cr12_learning_profile.py`及seal/backend/counter类型检查 | L1模型参数、reward ledger、精确prefix迁移、资源见证 | 新命名 `cr12_shared_m2n4_h3_v1` profile：K1、T容量1175、逻辑H117.5、spacing4、请求[2,3]。现有严格`type(profile)`、420/42s和camera计数检查按显式profile分派，旧profile保持旧行为；不靠改旧常量/伪装partition绕过 |
| `T/assignment_cr12_event_training_adapter.py` | `execute_real_isaac_single_transaction_v1 → execute_full_learner_transaction_v1`、一次permit、returns、plan、S10、progression0→1 | 当前preflight硬编码K8/T2048/420且backend身份写Host，须增加共享profile的明确绑定/来源。保留真实来源、所有权及更新计划一致性，不照搬旧L3完成32C、每actor16行/8提案/4多选行等qualification计数 |
| `S/_cr12_event_learning_update_backend.py`相关组合 | 实际returns/更新调用及必要参数变化、Adam/VN记录 | 复用算法调用；以共享实际T_eff、DVM和task-pair替代旧K8、task//2归属假定。每actor实际梯度/更新如实记录，零梯度/零DVM按原reviewed语义处理，不追加“必须每actor非零”的效果门槛 |
| `T/assignment_event_actor_collection.py` | 原mask/forced/envelope逻辑 | 训练保持现有stochastic；为W0/W1评估增加显式deterministic模式（原默认不变），同一个canonical actor入口，无另外一套手写argmax/可行性逻辑 |
| 新私有H3入口/配置组合 | 当前 `run_cr12_shared_speed_margin → run_multi_robot_baseline` 及原监督/关闭机制 | 为train/W0/W1/nearest记录method、权重、seed、场景和相同执行条件；仅训练构造critic/collector/更新。原nearest profile及历史额度不改写，不启用generic runner |
| 保存与结果 | 原共享归约器及已有actor state_dict | W0在采样前、W1在S10后导出；评估严格加载actor参数/LayerNorm，核实际加载等于指定文件；加入共享method/weight标识及小型CSV/曲线导出，检查直接review消费者不再硬编码nearest |

**单次更新的主线程位置必须显式接入。** 当前runtime最终`seal()`会立即排队stop并启动closing计时；不能把训练塞进5秒D12握手，也不能在app.close之后期待进程继续。H3训练分支在最终retire/ACK、任务写关闭后，将正常seal延后到本次outer-update/主线程服务已返回；在已有owner/pending清楚、无新App.update/physics的边界执行一次CPU更新和W1导出，然后调用原正常seal/关闭。该CPU工作不占用已经开始的closing窗口，不重置或延长watchdog；已有owned/PLAY行政总账照常计费。执行/更新失败仍进入原失败收口，不延期失败stop。

这是必要的小范围核心route/入口编排修改，不能称完全零核心改动。若实现核对发现必须改变authority终态协议、线程所有权/SDK teardown机制，或为训练另建完整跨App rollout恢复，已经超出此最小方案，应说明具体阻断交回讨论；不自行升级为平台建设或H2工程。

### 现有未完成时域边界如何处理

共享bridge在H到达且仍有live binding时，已产生正式truncated outcome/sidecar，但保留binding并抛`AdministrativeHorizonReached`，没有伪造Release/autoreset/ACK。旧exact-prefix seal则要求完整terminal transport、逻辑重建、资源静止。**这两者目前不能直接构成可更新的训练batch。**

最小推荐复用现有完整正常episode seal；不在本轮新增有live binding的timeout训练/恢复。若训练轨迹没有到达该已存在的可封存边界，保存W0、实际完成前缀及直接原因，不生成W1、不声称取得学习效果，也不增加App或自动转H2。此处是既有接口能力限制，不是另设完成率收益门槛。评估轨迹到达完整H但未全完成仍是合法的任务结果；提前工程失败则结果缺失/前缀，二者区分。

## 5. 训练、评估与App预算

| 项目 | 预定范围及选择规则 |
|---|---|
| 训练 | 1个fresh App，1个随机采样episode；W0在全段冻结。每个完整D12都保存actor/critic时间槽，不压缩forced行；实际T_eff≤1175、业务interval≤14100。全完成可提前结束；参考nearest约557步，不能当学习策略必达值 |
| 更新 | 唯一batch一次reviewed HAPPO事务；actor/critic各1epoch/1minibatch，固定LR，无后续rollout、调参或反复使用该batch。真实优化器调用数由实际计划给出，不写死“每actor必更新几次” |
| 权重选择 | W0与唯一W1；不按训练reward或评估成绩挑checkpoint。失败的partial mutation不发布为W1，不回滚同batch重试 |
| 独立评估 | W0、W1、nearest各1个fresh App，均从原配置初态开始，均同H、同规则；W0/W1确定性。预声明执行次序：训练→W0→W1→nearest；没有重复确定性样本统计 |
| 总量 | 计划4次App、1训练episode＋3评估episode；最多4700个D12/56400业务interval，正常完成提前停。初始化和清理按各次原执行合同另计，非训练槽。没有额外smoke App或自动重试额度 |
| 工程失败 | 记录已取得证据和直接阻断；不把缺失W1/评估写成“学习无效”。某评估组失败仍保留该行及其它可取得的约定组，不补跑挑选成功结果；无法建立共同条件时明确不可比较 |

这一预算刻意只回答“首次共享原生学习后，固定部署策略的结果如何变化”。每任务通常只有一次有效认领，r0甚至可能只有一个有效任务选择；1175是物理时间槽容量，不是1175个独立actor决策。一条轨迹不足以学出成熟策略；即使真实更新了参数，确定性解码也可能不变。这是本方案最重要的研究能力限制，接受与否应在实施前审阅，而不是运行后追加训练修饰结论。

**耗时估计**：最近正常nearest owned为3630.359s（约60.5min），完整review另1383.984s（约23.1min），对应55.7s业务时间。按其吞吐线性外推，接近117.5s的轨迹约2.1h owned，review另约0.8h；启动和IO不保证线性。故4条轨迹约 **5–12小时总墙钟**（含相称结果归约），模型CPU更新/导出预计秒至分钟量级，尚无本组合实测，工程实施时间不计入。完整raw只归约各自新运行一次，不重读历史raw。

本次新预算是上述App/样本/更新数量；不继承历史剩余额度。每次场景H、路线/请求、正常等待和关闭规则沿用当前已定义执行合同；现有单树13000s、PLAY12500s等行政上限如按原入口采用，应在新manifest逐次记录，不把历史“apps=1/cumulative_tree=13000”误当本轮四次合计额度。**5–12小时只是排期估计，不是新机器人失败阈值，也不额外建立总墙钟硬停止。** 若原单次行政预算被触发，照实收口，不自动扩容。

## 6. 仅由新增连接带来的必要验证与保存

实现阶段针对新增连接做以下局部验证，不重跑Phase B资格矩阵，不加额外原生阶段：

1. 用已有CPU夹具核begin/complete拆分与原同步collect路径得到相同envelope、raw/logprob、forced/DVM及actor/critic槽；覆盖同时t0提案、NO_CLAIM和终态槽，防止重复消费、错P2/跨窗口。nearest继续使用相同resolver输入。
2. 核新profile的完整schema/尺度、当前合法pair及[2,3]请求映射；用现有reward/terminal/seal/adapter夹具核authority奖励先于reset、D12时钟、T_eff/单次permit及原更新计划。旧profile仍按原参数；不迁移K8资格计数。
3. 核actor-only W0/W1保存加载的参数、LayerNorm、结构和语义身份相等，固定输入mask下输出一致；共享归约器接收三组标识及完成/未完成/工程前缀，不改变AUC定义。集成运行直接产生本方案训练和对照证据。

保留范围：新任务目录 `logs/scan_assignment/<执行日>_cr12_shared_h3/` 的有效配置/源码版本、四次run身份、初态引用、seed/模式、W0/W1各两actor state_dict及小manifest；训练更新计划/参数变化与DVM统计，逐决策和逐Complete/receipt的小事件表、三行结果表和必要曲线。既有执行链要求的新raw/图像按其原位置保存一次，不复制到AgentRead；不建全仓归档，不删除旧证据。

actor文件包含网络参数及LayerNorm buffer，manifest包含任务WORLD目标/pair身份、schema/scale、动作ID4语义、模型参数、奖励版本、源采样run、更新位置0/1、seed和加载方式。独立推理不需要critic、ValueNorm、Adam、RNG恢复或simulator中途状态；这些训练对象只需同进程内存在，保存小型审计统计即可。W0在collection guard外导出，W1在reviewed事务结束后导出；不为actor评估要求完整优化checkpoint，也不把旧L3禁止所有save的局部监督规则扩展到新任务。

预计交付为三行共同条件结果表、叠加完成曲线（标同H/AUC/makespan）、一张更新前后在已采样有效决策状态上的任务概率/参数变化小图，以及短分析。只有一次更新，不画成多轮收敛曲线；同状态概率图只解释模型变化，不当作独立环境效果。失败行与缺失结果保留。

## 7. 审阅事项与收口

推荐方案不调整场景，不需要原生H2、多scale/multiseed、Transformer、可变基数或视点生成。没有新增硬性安全/失败阈值或全局前置条件；既有接口的实际限制及涉及的最小适配已在第4节列明。

真正需要判断的是：**是否接受“一条共享原生训练轨迹＋一次更新＋三次确定性评估”的低统计能力和约5–12小时投入，作为本轮有限H3结果；是否接受所列两阶段collector及共享profile/单更新hook的实现范围。** CPU learner是为了与现有CPU domain直接兼容，不改变原生执行层级。若研究目标需要更多学习经验或概率平均效果，应在实施前另行明确预算，不在看到结果后扩展。

后续获授权后，完成约定训练/更新与三组评估归约即收口，改善、退化、无明显差异均如实报告；仅参数变动不是完整研究产出。若缺结果，则报告接通到哪一接口、实际有效数据/更新状态与直接阻断，不写成效果结论。本轮交付设计后停止，不实施或运行。

## 直接依据

| 事实/接口 | 定位 | 证据边界 |
|---|---|---|
| 当前阶段与旧权重语义 | [现状报告](../20261110/MRTA_CURRENT_STATE_AND_REMAINING_WORK_REVIEW.md) B1–B3、C；`REPORT_INDEX.md` CR12 L3/checkpoint边界 | 历史成果有效，当前组合未代验 |
| 共享选择及候选路线 | [共享设计](../../202610/20261030/CR12_SHARED_TASK_SCENARIO_AND_EVALUATION_ENTRY_PLAN.md) 场景/13路线/名义过程/学习接口；`S/configs/cr12_shared_task_m2n4_development_v1.json` | 源码/旧CPU名义成本，非本轮性能结果 |
| 正常成功、H和耗时 | [固定5秒共享运行](../20261105/CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md) §开头、冻结参数、运行结果/指标/计费 | 原native成功；后补版本与耗时外推限制保持 |
| 固定底盘学习 | [L1](../../202610/20261010/CR12_LEARNING_CONTRACT_AND_PREFIX_SEAL_L1_IMPLEMENTATION_REPORT.md)、[L2](../../202610/20261010/CR12_CONTINUOUS_EPISODE_AND_COLLECTOR_L2_IMPLEMENTATION_REPORT.md)、[L3](../../202610/20261010/CR12_REAL_REVIEWED_HAPPO_UPDATE_L3_IMPLEMENTATION_REPORT.md) §2–6、9 | 旧profile的CPU/原生采样/真实更新分别成立，无保存权重 |
| 原生异步编排 | `S/_cr12_multi_robot_runtime.py:after_outer_update/seal`；`run_cr12_carrier_transfer.py:run_candidate`；`_cr12_multi_robot_bridge.py:begin_block/_finish_block` | CPU domain、同快照resolver、reward=None、正常ACK和不完整H分支、seal启动closing |
| learner连接 | `T/assignment_event_learned_route.py:collect_step/import_completed_prefix_v1`；`assignment_event_actor_collection.py:collect_event_policy_proposals_v2`；`assignment_cr12_rollout_seal.py:seal_completed_prefix` | 同步步骤及terminal/资源边界，需窄适配；原actor collector目前固定stochastic |
| profile/reward/update | `T/assignment_cr12_learning_profile.py`；`assignment_cr12_learning_contract.py:Cr12TeamRewardLedgerV1`；`assignment_cr12_event_training_adapter.py:preflight/execute_once` | 42s/spacing1/严格类型/K8限制是具体缺口；Phase B原算法复用 |
| provider/metric | `S/_cr12_shared_evaluation_provider.py:ProposalProvider`；`_cr12_shared_evaluation.py:reduce_trace`；`_cr12_shared_speed_margin_profile.py` | 原nearest及authority完成/AUC定义，不把旧coverage迁入 |

本轮仅文件/源码阅读、文档引用与差异检查：8个相对报告链接均存在，`git diff --check`通过；TASK_PROGRESS原正文、11月10日现状报告及U12/U4方案字节保持，暂存区仍为空。未执行import、测试、模型forward/backward、训练、评估、App或Git写操作。
