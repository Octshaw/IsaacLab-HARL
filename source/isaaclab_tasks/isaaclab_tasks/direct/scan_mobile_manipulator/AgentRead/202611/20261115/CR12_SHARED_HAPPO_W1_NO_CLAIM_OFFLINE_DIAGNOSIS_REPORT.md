# CR12 Shared HAPPO — Frozen W1持续NO_CLAIM离线诊断（S2）

日期：2026-11-15，Asia/Shanghai。论文方向：Lifecycle-aware Dynamic Multi-Robot Task Allocation / RA-L Paper 1，固定E1/M2/N4。

**S2_CPU_OFFLINE_DIAGNOSIS_COMPLETE — 等待独立研究审查。**

全部1420条C真实DVM选择在CPU上由原W1精确复现，保存概率及logprob最大差均为0。关键结论：**1334条仅`t3/NO_CLAIM`合法的状态中，W0和W1都将NO_CLAIM排第一，W1增大了这个原已存在的优势；持续不领取的直接机制是冻结、无RNN的策略在合法mask下始终保持正margin，确定性mode因此反复选4。** W1的NO_CLAIM概率仅约51.59%–52.48%，不是接近100%的拒绝领取。

但更新确实改变了较早三候选状态的排序：r1在block299–381共83条C观测上从W0的t0变成W1的NO_CLAIM；r0在block381发生相反方向的一条改变。不能把这个同状态查询扩张成W0/W1真实部署性能对照。观测包含且实际使用了随时间变化的progress；现有证据不支持“完全没有时间信息”或“Resolver拒绝合法t3”的解释。

## 1. 当前版本、范围与来源

工作目录`E:\Project\IsaacLab_HARL`，分支`main`，实际HEAD **`5673f6cbcf5239cf16212b97885dec3b6b763bf8`**。开始时工作树干净、index为空，用户已手动提交S1；旧S1导航正文中的“等待提交”是当时状态，保留并由本次顶部交接说明新状态。

本轮新增一个正式CPU分析入口和本报告，仅前插两份导航。未改生产Actor/Critic/Reward/mask/projector/Resolver/Authority/控制器，未调用训练或原生仿真；没有Git写操作。主要分析用CPU、原float32输入、原HARL API，既无随机动作采样也无W2。

| 缩写 | 仓库根相对路径 |
|---|---|
| T | `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/` |
| A | `T/AgentRead/` |
| R | `artifacts/cr12_shared_happo_abc_20261115/` |
| B | `logs/scan_assignment/20261115_cr12_fixed5s_handoff_forced_continue_happo_01/attempt_01/shared_learning/` |
| C | `logs/scan_assignment/20261115_cr12_fixed5s_handoff_frozen_w1_01/attempt_01/` |
| O | `logs/scan_assignment/20261115_cr12_w1_no_claim_s2/attempt_04/`（最终分析输出） |

已阅读当前`A/AGENTS.md`、TASK_PROGRESS、REPORT_INDEX及[S1收口](CR12_SHARED_HAPPO_ABC_STAGE_CLOSURE_REPORT.md)、[B真实学习事务](CR12_SHARED_HAPPO_CPU_LIFECYCLE_AND_B_NATIVE_REPORT.md)、[C冻结部署](CR12_SHARED_HAPPO_FROZEN_W1_NATIVE_DEPLOYMENT_REPORT.md)。历史B 4/4与C 3/4、Horizon截断、关闭FAIL结论保持不变。

## 2. 输入与模型身份

直接输入为R中8个归档文件、`C/frozen_policy/decisions.jsonl`、`deployment_result.json`、`C/evaluation_metrics.json`和B的learning_result、actual_dvm_probes、committed_slots。结构化C决策文件7,468,236 bytes，共1418个有DVM的OPEN窗口，包含联合`[1,2,145]`完整观测、historical mask、raw/effective、logprob、policy state、P2/open-window及完整观察digest。

| 输入 | 当前SHA256 |
|---|---|
| R/W0_actors.pt | ac2942e147e90c9911047022edd98e6e1644a37251dfaa792a9ee090f763cc75 |
| R/W1_actors.pt | ed96c80714e941d79f182b36bced7b46802eaa44c18cbf269e4e3f4185e8f8ba |
| C/frozen_policy/decisions.jsonl | 7e88e20de0dbca71502252bae062367282cbc88bffc834eb8b18530b08af750e |
| C/frozen_policy/deployment_result.json | d99a31b4e3d740143b2fdac439e9e0b3e146102d7191b9b7be5cb0293ea66e09 |
| C/evaluation_metrics.json | ccdfde11e1ef718a4eb27b140c729a02325eb84a46a886d75ab20a07ef708da4 |
| B/learning_result.json | 09a3bca516db83f9052f45053d9f3e4b9958e2c9a3ef1c69f2c494e8779c2d6f |

R的SHA256SUMS所列7个文件全部通过，两个.pt均为实际权重，非LFS pointer。正式`_cr12_shared_actor_snapshot.load_snapshot(directory,label,inference_only=True)`严格加载W0/W1，没有新建模型加载器或用随机初始化参数替代快照。构造期间保存/恢复CPU RNG，所有推理前后RNG一致。

| 顺序 | W0完整state digest | W1完整state digest |
|---|---|---|
| Actor0 / cr12_0 | a6f9da34fcc76adf8144cab7a3a304facca40176d727a976c8f182e0b7c16f72 | ef5f93b15ccebbd9e0e737838c4acf10fea5c6c040a247d308231452995453f8 |
| Actor1 / cr12_1 | 7b47f17b1bd1e1ad5ae240d72eff4be92b32fcb42c274adebdbf564ef2376d57 | 1e1d51a8c73bed7ac678fe1d58ba889a5043189052243eb843a9d26d77c66848 |

实际网络各为145→256→256→5，ReLU，LayerNorm shapes=[145],[256],[256]，非RNN；独立Actor，CPU/float32、eval、requires_grad=false。动作顺序t0,t1,t2,t3,NO_CLAIM，Discrete(5)、NO_CLAIM=4；任务顺序0–3，schema及有序ID与原manifest相同。C记录的before/after digest及snapshot/manifest SHA均与归档一致。无Critic或optimizer构造，无训练量更新；Actor-only仍不构成完整续训checkpoint。

## 3. S2-A：W1完整离线复现与数据边界

逐条调用原`get_actions(..., deterministic=True)`及`actor.evaluate_actions`，保持单行float32输入和原mask；取原HARL分布与mode，不重新采样，不自行替代动作选择实现。原分布API的mode是masked probabilities的argmax。

| 核查 | 结果 |
|---|---:|
| 有DVM的OPEN窗口 | 1418 |
| 真实Actor决策行 | 1420（r0=2，r1=1418） |
| 与记录相同的W1确定性动作 | 1420 / 1420 |
| 全5动作概率最大绝对差 | 0 |
| 原chosen logprob最大绝对差 | 0 |
| `P(chosen)`与`exp(原logprob)`最大差 | 8.035970600062114e-8 |
| mask/shape/身份/非finite异常 | 0 |
| 模型参数、输入文件、推理RNG变化 | 0 |

概率比较沿用现有business reviewer的绝对误差1e-7，不按结果放宽；最后一项exp差异是float32 logprob与概率表示的舍入差，原logprob自身复算差为0。

1418个联合observation digest逐条重算一致；Actor identity、同域、episode generation、transition=block−2、P2/window引用字段、累计Actor调用一致。这里验证的是持久化身份字段与原记录关系，不宣称在新进程重新创建了原Python对象身份。用已有独立metrics的1715条紧凑decision_table核对窗口覆盖、source step/time、DVM、raw/decoded/effective；未重新解码raw。独立mask审计依据已读I2源码和保存的state/feasibility/failed-pair字段，仅用于比对，推理始终传原mask。

| 全1715 D12的机器人行分类 | 数量 | 是否进入Actor比较 |
|---|---:|---|
| DVM=true，真实任务选择 | 3 | 是 |
| DVM=true，主动NO_CLAIM | 1417 | 是 |
| forced Continue | 1172 | 否 |
| forced NO_CLAIM / NO-OP | 838 | 否 |

总计3430=1715×2。decisions.jsonl刻意不保存297个全forced窗口；这些窗口的存在和forced分类由原metrics紧凑表交叉核对，不能把缺少策略记录当作漏采Actor。本次推理仅1420条DVM，未把r0后期forced raw=4计为主动NO_CLAIM。全部1417次主动NO_CLAIM均由r1发出，原effective=-1；t3合法但未被提议领取，不是Resolver拒绝后的结果。

## 4. 阶段边界与时间轴

阶段依据原task_table中的Authority Complete receipt及当前policy_state，不按概率曲线人工挑选区间。C的Complete：t2在receipt298/source step3578，t1在380/4562，t0在877/10526。对应业务时刻29.800001554、38.000001982、87.700004574s。Horizon=1715 D12、171.500008944s。

OPEN读取的是当前完成边界：block381同时看到t1已Complete、t0仍available，r0随后Claim t0；r1在该同一OPEN仍拥有t0/t3/4三个合法动作。到block382下一OPEN，r1才只有t3/4。不能把block381提前归入二候选段。

业务图横轴为`max(0,(source_step−2)×native_dt)`。初始block1发生在建立业务origin之前，单独绘为0；后续用实际native dt。最后一次OPEN为171.400008939s，Horizon在其后一个D12，图中没有将最后一次决策挪到Horizon终点。“Horizon附近”定义为最后100个block1616–1715，是末段的描述性子集，不是新的统计样本或新合同。

## 5. S2-B：W0/W1同状态反事实查询

在同一C观测及mask上查询两模型。1420条中，W0确定性NO_CLAIM=1335（r0=1、r1=1334），W1=1417（r0=0、r1=1417）；argmax不同84条，r1为83条t0→NO_CLAIM，r0为1条NO_CLAIM→t0。

逐对比较合法动作的严格概率排序，有85行至少一对翻转，共86个pair翻转；除84条argmax变化外，初始r1的非最高动作排序也改变了两对。此统计不是新增“86次决策改变”。在1334条二候选段，排序翻转与argmax改变均为0。

| 生命周期阶段 | block | DVM行数 | W0→W1确定性行为 | r1 P(NO_CLAIM) W0：min / median / max | r1 P(NO_CLAIM) W1：min / median / max |
|---|---|---:|---|---|---|
| 初始分配 | 1 | 2 | r0=t1、r1=t2，两模型相同 | 0.248613（1行） | 0.246154（1行） |
| r1完成t2，r0尚未完成t1 | 299–380 | 82 | r1全部t0→NO_CLAIM | 0.334053 / 0.334061 / 0.334075 | 0.360085 / 0.360087 / 0.360097 |
| t1完成、t0领取同一OPEN | 381 | 2 | r0：4→0；r1：0→4 | 0.333567（1行） | 0.343917（1行） |
| r0执行t0，r1仅t3/4合法 | 382–877 | 496 | r1全部4→4 | 0.500033 / 0.500155 / 0.500937 | 0.522617 / 0.522756 / 0.524761 |
| 仅t3未完成 | 878–1715 | 838 | r1全部4→4 | 0.500648 / 0.500676 / 0.500684 | 0.515907 / 0.516198 / 0.516424 |
| Horizon附近（上一行子集） | 1616–1715 | 100 | r1全部4→4 | 0.500674 / 0.500678 / 0.500683 | 0.515907 / 0.515938 / 0.515977 |

r0在block381的边界很小：W0 `P(t0)=0.499966830、P(4)=0.500033200`；W1 `P(t0)=0.500495791、P(4)=0.499504209`，排序翻转后C实际领取t0。r1同一OPEN的W1 `P(t0)=0.336306065、P(t3)=0.319776386、P(4)=0.343917489`，NO_CLAIM对最高合法任务的优势0.007611424；此前82行该优势为0.030068487–0.030118436。

全1420行ΔP(NO_CLAIM)的min/median/max为−0.023805112 / 0.015701026 / 0.026032299，P05/P95=0.015275791/0.026018088；不同Actor、mask和阶段混合后的整体分布仅供定位，主要解释以上分段为准。初始r1两模型最高动作都是t2；B却以W0 stochastic实际采到4、下一次采到t3。因此B 4/4与C 3/4同时改变了policy参数、采样方式和访问轨迹，不能直接归为一次训练的性能增减。

**W0 counterfactual on C observations**只回答“若在这个已保存状态查询W0，会给出什么分布”。它不证明W0会访问这些状态、会重复这些决策或完成多少任务，也没有模拟W0对Resolver/后续世界的反事实影响。

## 6. 1334条二候选决策的完整统计

严格筛选Actor1的legal mask=`00011`：block382–1715，共1334=496+838行。两模型均1334/1334选4。定义margin=`P(NO_CLAIM)−P(t3)`，仅对此二候选集合定义；脚本对其他mask的该margin输出空值，另保留NO_CLAIM对最高合法任务的差。

| 量 | min | P05 | median | P95 | max |
|---|---:|---:|---:|---:|---:|
| P_W0(NO_CLAIM) | 0.500033200 | 0.500037649 | 0.500674725 | 0.500923738 | 0.500936568 |
| P_W1(NO_CLAIM) | 0.515906811 | 0.515951541 | 0.516346246 | 0.524606863 | 0.524760723 |
| ΔP(NO_CLAIM) | 0.015223622 | 0.015275523 | 0.015679479 | 0.023682639 | 0.023837090 |
| margin_W0 | 0.000066429 | 0.000075307 | 0.001349449 | 0.001847397 | 0.001873136 |
| margin_W1 | 0.031813681 | 0.031903082 | 0.032692507 | 0.049213716 | 0.049521416 |
| Δmargin | 0.030447304 | 0.030550997 | 0.031358942 | 0.047365318 | 0.047674239 |

两个margin始终正，无过零、无二候选排序翻转。W0最小差仅6.64e-5，W1最小差约0.031814；W1提高NO_CLAIM概率约1.522–2.384个百分点，margin增加约3.045–4.767个百分点。不能把margin误读为NO_CLAIM本身的概率。

这支持“更新扩大已有二候选NO_CLAIM优势”，不支持“W1才首次产生这种动作排序”。也不能据W1仍有约47.52%–48.41%的t3概率推算实际stochastic完成率；本轮没有进行随机采样或新的rollout。

## 7. S2-C：为什么长期等待仍选同一个动作

在r0执行t0阶段，W1 margin从0.049521416降到0.045513600；t0 Complete后的下一OPEN降至0.032835215。仅t3未完成的838行中，margin范围0.031813681–0.032848656，最终为0.031813681，始终没有触及0。最后100行从0.031953424降到0.031813681，动作仍为4。

因此直接机制是：t3持续合法、完整观测进入原网络、原masked distribution始终把4排在3前面，冻结确定性mode每次选择4；原Resolver接受NO_CLAIM并保持无Claim。分布确实变化，却未跨越排序边界。非RNN网络不会在相同输入之外自动累计“已经等了多少次”的隐藏状态；本模型已通过progress维提供episode时间，不能把非RNN等同“完全看不到时间”。

![Actor1 NO_CLAIM概率与二候选margin](../../../../../../../../logs/scan_assignment/20261115_cr12_w1_no_claim_s2/attempt_04/no_claim_probability_and_margin.png)

[同图矢量PDF](../../../../../../../../logs/scan_assignment/20261115_cr12_w1_no_claim_s2/attempt_04/no_claim_probability_and_margin.pdf)。两面板明确标注W0反事实查询，标出三个Authority Complete、t0领取后的下一OPEN及Horizon。初始后至29.8s没有Actor1 DVM，图中留白，不插值为实际策略调用。图表是离线CPU分析产物，不是仿真视频或第二条原生轨迹。

## 8. S2-D：145维真实语义与归一化

索引来自原manifest的ordered blocks，并与`assignment_event_profile_schema_contract_v2.py`、`assignment_event_policy_evidence.py`的`_layout/_project_common_blocks`及最终flatten代码逐项对应。索引为0-based，区间含两端；不从简化state字段重新生成网络输入。

| 索引 | shape / 字段组 | 实际编码/归一化 |
|---|---|---|
| 0–1 | [2] actor identity | cr12_0/cr12_1 one-hot；两Actor其余143维共享同一当前状态 |
| 2–33 | [2,16] robot physical | 每机器人base xyz、yaw sin/cos、scanner xyz、wxyz、arm reach、min/max range、FOV cos；长度÷scene spacing=4m，四元数规范化，FOV用cos(half-angle) |
| 34–43 | [2,5] robot lifecycle | EXECUTING/NEEDS_ASSIGNMENT/WAITING_FOR_TASK/UNAVAILABLE one-hot + available |
| 44–71 | [4,7] task pose | task xyz÷4、规范化wxyz |
| 72–95 | [4,6] task lifecycle | AVAILABLE/CLAIMED/NAVIGATING/ALIGNING/COMPLETED/TEAM_INFEASIBLE one-hot |
| 96–107 | [4,3] task ownership | r0/r1/unowned one-hot，unowned索引2 |
| 108–117 | [2,5] current owned task | t0–t3/none one-hot，none索引4 |
| 118–125 | [2,4] failed pair | binary |
| 126–133 | [2,4] physical feasibility | binary，不能用几何cost替代 |
| 134–141 | [2,4] ranking cost | scanner→task欧氏距离÷4，只作ranking |
| 142–143 | [2,1] workload | Authority累计完成数÷N=4 |
| 144 | [1] episode progress | 已完成D12数÷1715，clamp[0,1] |

每组按表中shape行优先展开；robot physical的16列精确顺序以及各组column order还保存在`diagnosis.json:observation_layout`。位置和cost是确定性尺度归一化，没有在线均值更新；Actor的LayerNorm是当前输入上的固定已学习层，不是运行中的观测统计更新。P2/window身份、DVM、mask元数据不属于145维特征。

源码`_cr12_multi_robot_bridge.capture_learning_bundle`用`len(self.blocks)`填episode_progress_steps，实际145维末项逐条等于float32 `(block−1)/1715`。本轮同时比对one-hot与记录的policy_state、ownership/owned task、pair字段和I2合法性谓词；物理量直接使用原保存值和完整digest，没有重新模拟或假定曝光姿态。

## 9. 等待时哪些输入变化

以下是Actor1同阶段逐维max−min的统计；“变化维数”按float32逐位不相等计算，括号中为range>1e-6的维数，仅为描述微小数值变化，不作新的控制/策略门槛。

| 阶段 | robot physical变化维数 / 最大range | ranking cost变化维数 / 最大range | progress首→尾 | 其他组 |
|---|---|---|---|---|
| block299–380 | 23(14) / 0.042875141 | 8(8) / 0.030597674 | 0.173760936→0.220991254 | 全部恒定 |
| block382–877 | 12(11) / 0.518687963 | 4(4) / 0.402534783 | 0.222157434→0.510787189 | 全部恒定 |
| block878–1715 | 11(7) / 0.007308636 | 4(4) / 0.004765260 | 0.511370242→0.999416888 | 全部恒定 |
| 最后100行1616–1715 | 0 / 0 | 0 / 0 | 0.941690981→0.999416888 | 除progress外144维均恒定 |

range是规范化特征单位，physical组混合位置、方向等量，不能把该组最大range直接称作米数。跨阶段变化包括机器人状态、完成/ownership/owned task和workload；原C DVM窗口实际出现的task-state向量依次为[0,0,0,0]、[0,1,4,0]、[0,4,4,0]、[1,4,4,0]、[4,4,4,0]，并非六类task状态都在此样本出现。

task pose全程不变；failed pairs全0；feasibility全程为r0={0,1}、r1={0,2,3}。合法候选变化由state/owner与mask组合表达，不是feasibility必须随时间变化。末段workload=[0.5,0.25]、owner全unowned、r0/r1均NEEDS_ASSIGNMENT，但r0无合法任务，因此DVM=false；r1仍有t3，因此DVM=true。末段所有未完成信息没有消失，模型并非被mask剥夺t3。

只剩t3段progress与W1 margin Pearson r≈−0.996956；这个高度时序相关的单轨迹系数不提供因果识别或独立样本统计。更具体的直接事实是：最后100行只有progress变化，W1 `P(4)`从0.515976727变为0.515906811，说明原固定网络在这些输入上并非完全不响应时间维；变化没有让mode切换。不能由此判断时间表示足够、时间本身造成失败，或增加一个新时间特征就能解决问题。

## 10. S2-E：B真实Reward与七条Actor信号

原B878个committed slots连续、terminal仅最后一槽；逐槽验证reward=`len(owner-qualified completions)−0.004×seconds`，seconds均0.1。无完成槽为−0.0004；t3/t1/t2/t0在block370/380/663/878各产生一次0.9996。总team reward=4−0.0004×878=3.6488，广播给两个Actor。**等待具有非零时间成本，不是NO_CLAIM免费。** C是纯评估、没有训练Reward Ledger，不能把理论奖励成本说成C实际发生过训练更新。

下表使用B本身保存的七条实际DVM观测，W0/W1推理与原B probes概率最大差同为0。action是B真实stochastic采样，概率是该采样动作在同一个B观测上的前后查询，并非C观测。

| Actor | slot（0-based） | B实际action | 原behavior logprob | P_W0(实际action) | P_W1(实际action) |
|---|---:|---:|---:|---:|---:|
| 0 | 0 | t1 | −1.094484925 | 0.334711999 | 0.381267101 |
| 1 | 0 | NO_CLAIM | −1.391857982 | 0.248613000 | 0.246153846 |
| 1 | 1 | t3 | −1.395817399 | 0.247630537 | 0.221285626 |
| 1 | 370 | NO_CLAIM | −1.103625894 | 0.331666350 | 0.338884234 |
| 1 | 371 | t2 | −1.099612594 | 0.333000034 | 0.361384064 |
| 0 | 380 | NO_CLAIM | −0.690674365 | 0.501237929 | 0.500482380 |
| 0 | 381 | t0 | −0.695619285 | 0.498765469 | 0.499522120 |

一次更新后并非所有NO_CLAIM概率都增加：r1初始NO_CLAIM概率下降、完成t3后的NO_CLAIM概率上升；实际t3样本概率下降约0.026344910。观察到这种变化不等于证明该行advantage为负，更不等于Reward必然有错；单个样本概率还受该Actor其他样本、共享网络参数、entropy及顺序更新因素影响。

## 11. Returns、GAE、factor与已知缺失

源码路径`assignment_event_critic_buffer.compute_event_returns → assignment_event_gae_returns.compute_event_gae_returns_v2`：

`δ_t = r_t + γ × bootstrap_value_t − V_t`；`A_t = δ_t + γλ × trace_continue_t × A_(t+1)`；`return_t = A_t + V_t`。

真terminal与TIME_LIMIT bootstrap/trace由原termination reason区分，不等于把所有结束都设成相同终态。B实际是完成型terminal；gamma=0.999、lambda=1，原事务returns/GAE只计算一次。对这一完成型终态，在理想精确算术下lambda=1使return对应折扣后的后续奖励累积，完成越早其奖励折扣越少；本轮只解释公式，未重算旧训练returns或替换记录。

| 原记录的训练量 | Actor0 | Actor1 |
|---|---:|---:|
| 有效DVM行 | 3 | 4 |
| forced行（不参与Actor loss） | 875 | 874 |
| raw advantage min / mean / max | 1.145577 / 1.497094 / 2.198537 | 2.176530 / 2.231584 / 2.276927 |
| raw advantage variance（原汇总） | 0.246011422 | 0.002001876 |
| normalized advantage min / max | −0.578650 / 1.154680 | −1.065428 / 0.877476 |
| Actor loss | −0.008283042 | 0.009815075 |
| gradient norm | 5.027869438 | 4.333913735 |
| 参数ΔL2 | 0.099022441 | 0.114392817 |
| backward / optimizer step | 1 / 1 | 1 / 1 |

878个returns均finite，min/mean/max=0.729845524 / 1.796695439 / 3.177886248。Critic loss=1.145260811、gradient norm=19.724041840、参数ΔL2=0.141608715、step=1；live ValueNorm update=1。Actor advantage按各自3/4条有效样本采用原`stock_unbiased_std_plus_1e-5`归一化；raw全正不等于归一化后全正，统计不能给单个action赋予正负号。

HAPPO顺序0→1，factor shape=[878,1,1]；r0 scatter=[0,380,381]，r1=[0,1,370,371]。原receipt支持finite、strictly_positive、off_dvm_exact_one、recurrence_exact及prior_factor_preserved。数值完整factor数组只有digest，不能将digest解释为具体权重。

| 逐决策量 | 可用性 |
|---|---|
| raw action、mask、behavior logprob、W0/W1动作概率 | AVAILABLE：7条原probes，且本轮CPU复算通过 |
| 每行return、Critic V值 | NOT_AVAILABLE：现有轻量记录只有aggregate/digest，无完整Critic快照或对应逐行值 |
| 每行raw/normalized advantage | NOT_AVAILABLE：只有每Actor统计摘要 |
| 每行顺序factor数值 | NOT_AVAILABLE：只有shape/scatter/digest及正确性receipt |
| loss、gradient norm、参数变化、更新次数、progression | AVAILABLE：原reviewed transaction审计 |

没有从aggregate逆推出七个训练量，没有执行HAPPO update或新的returns/GAE。实际collector槽数878不能当作每个Actor878个有效策略样本：r0仅3/878≈0.342%、r1仅4/878≈0.456%，共同仅7/(878×2)≈0.399%的机器人槽为Actor选择。稠密Critic训练和稀疏Actor信号应分开统计。

## 12. 固定Horizon的统一时间成本如何解释

同一比较起点、相同固定剩余Horizon H、无提前terminal且每步Δτ相同时，时间项的折扣和为`−0.0004 × (1−γ^H)/(1−γ)`，与具体action本身无关。它对所有持续到该Horizon的轨迹提供同一基线成本，不能单独区分“此刻选哪个任务”；完成奖励的有无与发生时间、后续状态及bootstrap仍能区分回报。未折扣的1715步统一成本为−0.686，这不代表C实际计算过训练reward。

若4/4提前结束episode，实际步数T减少，累计时间成本也减少；B在T=878结束，未折扣成本为−0.3512。完成奖励更早发生还受gamma折扣影响。故不能从“每步惩罚是常数”推出“时间成本永远无效”，也不能从“NO_CLAIM有时间成本”推出一次更新必定学会避免等待。Horizon截断的bootstrap语义尚须S3正式处理，不能用本B完成型terminal证明TIME_LIMIT训练协议已验证。

目前只观察到一次更新、每Actor3/4个选择、B中短暂NO_CLAIM后成功领取；C长等待序列未被用于训练。稀疏决策覆盖和不同采样方式足以使“一次更新后不能保证确定性4/4”成为合理预期，但无法量化多少episode足够、判断训练最终是否稳定，或确定Reward、特征与优化参数中哪个因素是长期行为根因。此处没有把单episode归因升级为算法结论。

## 13. 分层结论

### A. DIRECTLY VERIFIED

- 真W0/W1严格加载，原C 1420条DVM动作、分布和logprob可信复现；1417个主动NO_CLAIM与838个forced 4分开统计。
- 二候选1334条中，W0/W1都将4排在t3前面，更新增加全部这些状态的NO_CLAIM margin；不是首次创建这段排序。
- 较早r1三候选段发生83次同状态argmax t0→4；r0另有1次4→t0，合计84条。更新并非所有状态同方向。
- W1长期等待的概率并非完全不变，也非接近1；原合法t3始终保有概率，但mode一直为4。
- 145维包括真实progress及任务/所有权/工作量信息；最后100次只有progress变化，概率有小幅变化但不换动作。
- B只提供7个真实Actor决策与一次更新；逐行advantage/return/factor缺失，不能用于具体action的训练因果解释。

### B. SUPPORTED INTERPRETATION

当前长期NO_CLAIM可描述为“冻结确定性mode维持在NO_CLAIM占优的访问状态区间”：微弱排序优势足以产生持续相同动作，更新扩大二候选优势；完成/ownership及时间输入变化不足以在这条C轨迹上改变排序。单次稀疏Actor更新尚未给出可靠完成策略的证据，stochastic B与deterministic C的访问状态差异进一步限制了性能归因。

这是一组事实共同支持的行为解释，不是对训练失败根因的严格因果证明。特别是C长期重复的1420条DVM属于一条高度相关trajectory，不是1420个独立seed或新的训练样本。

### C. UNRESOLVED

W0真实deterministic部署会访问什么状态、W1 stochastic能否完成、更多episode/seed后是否改善、训练稳定性和算法优劣、Reward或observation是否需要改动、具体七条advantage与factor如何造成W1概率变化，现有离线证据均不能回答。C关闭失败是另一个已知工程结果，不是本次策略推理错误证据；不由NO_CLAIM诊断重开关闭路径修复。

## 14. S3建议优先级与不立即修改的内容

| 优先级 | 有限建议 | 当前依据与尚需验证 |
|---|---|---|
| P0 | 先确定合法Horizon截断训练、terminated/truncated及bootstrap/GAE协议 | C确实到Horizon；当前B只验证完成型terminal，正式训练不能跳过这类结尾 |
| P1 | 建立多episode训练、完整优化checkpoint与按Actor记录DVM覆盖/更新量 | 一次3/4行Actor更新覆盖很少；保留每条训练row的return/V/advantage及必要factor摘要，避免下次只有aggregate；不任意规定新的最低样本门槛 |
| P2 | 设计多seed、多任务实例及匹配推理模式的冻结评估、baseline/Lifecycle消融 | 必须分离参数更新、stochastic/deterministic及访问分布效应；分开报告任务完成、Horizon截尾和资源关闭 |
| P3 | 在上述结果支持时再提出受控observation/Reward候选 | 现有时间及任务信息已存在，非零时间成本也存在；本轮没有足够证据认定缺失特征或Reward设计错误 |

不建议现在增加NO_CLAIM penalty/cooldown、强制Claim、强化mask、换argmax实现、改entropy/gamma或advantage归一化：这些会改变待研究机制，却无法由当前单轨迹验证收益。也不建议把“增加时间特征”当作已知修复，因为progress已有并在变化。不是排除未来候选，而是先解决训练语义与有效数据规模，再以受控实验检验。未来不同固定M/N可分别配置；本论文此阶段不研究variable-cardinality策略。

## 15. 复核入口、产物与停止

新增正式入口：[analyze_cr12_frozen_no_claim.py](../../../../../../../../scripts/environments/analyze_cr12_frozen_no_claim.py)，最终SHA256=`f11fd90d7778da7f7ecd0a6ee8123758e5b6ec97645ccc44226cd43f03a2407c`。脚本仅接收明确的归档/结构化输入，拒绝在源模型/B/C目录内输出，输出目录必须新建；不自动寻找或读取raw。运行数据和图表仅写O，原B、C及R只读。源代码正常可版本化，O仍ignored且仅本机存在。

实际环境：`C:\isaacenvs\isaac45_harl\python.exe`，Python3.10.20、torch2.5.1+cu121（使用CPU）、numpy1.26.4；matplotlib采用Agg，无GUI。通过Conda确认解释器后执行下列完整命令，最终输出attempt_04。重复复核时仅把output改为一个未使用的新目录，避免覆盖本次证据。

```powershell
& D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -B -X utf8 scripts/environments/analyze_cr12_frozen_no_claim.py --snapshots artifacts/cr12_shared_happo_abc_20261115 --decisions logs/scan_assignment/20261115_cr12_fixed5s_handoff_frozen_w1_01/attempt_01/frozen_policy/decisions.jsonl --deployment logs/scan_assignment/20261115_cr12_fixed5s_handoff_frozen_w1_01/attempt_01/frozen_policy/deployment_result.json --metrics logs/scan_assignment/20261115_cr12_fixed5s_handoff_frozen_w1_01/attempt_01/evaluation_metrics.json --learning logs/scan_assignment/20261115_cr12_fixed5s_handoff_forced_continue_happo_01/attempt_01/shared_learning --output logs/scan_assignment/20261115_cr12_w1_no_claim_s2/attempt_04
```

开发验证记录保留：attempt_01已通过全部策略复现；随后明确二候选margin只对该mask定义、补充合法动作pair排序统计和网络结构记录。attempt_02在JSON序列化numpy int64结构尺寸时失败，未出现模型复现差异；将尺寸转Python int后attempt_03通过。检查图表后调整标签避免重叠、限制margin面板注释布局，最终attempt_04通过；旧输出及失败JSON保留，不覆盖。以上均是数秒级CPU离线分析调用，原生App/训练调用为0。

最终核查：分析入口AST通过；当前源码与最终分析记录hash相同；原输入25项起止hash一致、W0/W1内存完整state不变；本次文档链接和两份导航旧正文后缀核对通过；Git index仍空，HEAD未变，`git diff --check`通过。没有复制1420条完整145维输入：CSV仅包含概率/动作/时间/身份等紧凑派生字段，原观测以C文件为权威。

本轮交付一份主报告、一份正式复核入口、一张双面板图（PNG/PDF）及紧凑CSV/JSON。S2至此完成，等待GPT独立研究审查；不自动实施S3，不修改训练策略，不启动原生实验，不执行提交或push。

## 辅助证据对应

| 结论/检查 | 文件 | 关键字段 | 用途与限制 |
|---|---|---|---|
| 实际输入与源码身份 | [O/input_identity.json](../../../../../../../../logs/scan_assignment/20261115_cr12_w1_no_claim_s2/attempt_04/input_identity.json) | HEAD、argv、25项SHA、1e-7比较依据 | 本机ignored；不含大raw |
| 全量复现与阶段统计 | [O/diagnosis.json](../../../../../../../../logs/scan_assignment/20261115_cr12_w1_no_claim_s2/attempt_04/diagnosis.json) | replay、two_candidate、phases、observation_variation、training | 主数字可复核，包含NOT_AVAILABLE及证据边界 |
| 逐DVM反事实结果 | [O/counterfactual_decisions.csv](../../../../../../../../logs/scan_assignment/20261115_cr12_w1_no_claim_s2/attempt_04/counterfactual_decisions.csv) | 1420行，W0/W1各5概率、raw/effective、mask、block/window/digest | 不复制完整obs；不是W0 rollout |
| 原C实际观测 | `C/frozen_policy/decisions.jsonl`及deployment_result | 完整观测与原W1分布/权重身份 | 原文件只读；复用已有raw reviewer，不重解码 |
| 分段Authority事实与全forced覆盖 | `C/evaluation_metrics.json` | task_table、1715行decision_table、time_contract | 完成事件带原Authority引用；关闭判定仍以旧C报告为准 |
| 原B训练证据 | `B/learning_result.json`、actual_dvm_probes、committed_slots | 原7条样本、878槽、aggregate/factor receipts | 不把缺少的逐行return/advantage补成已记录 |
| 模型原件 | [R/README.md](../../../../../../../../artifacts/cr12_shared_happo_abc_20261115/README.md)及原manifest/SHA256SUMS | W0/W1 Actor-only | 模型归档未修改，无新checkpoint |
| 最小结束检查 | `logs/scan_assignment/20261115_cr12_w1_no_claim_s2/final_checks.json` | AST、links、输入/旧文档保留、Git范围 | 不等于新的native或性能验证 |
