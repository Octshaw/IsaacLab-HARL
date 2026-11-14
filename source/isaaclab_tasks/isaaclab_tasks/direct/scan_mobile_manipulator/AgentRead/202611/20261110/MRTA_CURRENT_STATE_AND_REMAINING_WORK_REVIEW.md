# MRTA 已完成工作、当前状态与剩余事项梳理

日期：2026-11-10。范围：定向阅读历史报告、论文框架及直接相关源码；不实施、不运行、不重算历史 raw。本文取代“立即选择小训练预算”的讨论起点，不回写旧报告。

本地核对为 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，与交接一致，未核验远程。开始时暂存区为空；已有 `TASK_PROGRESS.md`、`REPORT_INDEX.md` 修改及未跟踪的 `FIXED_SIZE_LEARNING_EVALUATION_PILOT_PLAN.md`，均属此前方案工作，保留。本轮只新增本文并更新两处导航；U12/U4 均暂缓，不重新选择预算或研究路线。

路径缩写：`T/` = `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`；`S/` = `scripts/environments/`。下文数字均摘自所引报告，没有加载 checkpoint、重放日志或重新运行。部分历史报告/附件只在本机；本文链接存在不等于新 checkout 包含其所有附件。

## A. 阶段总览

项目已经完成旧 proxy 的学习与效果研究、后续 Phase B 事件学习骨架关闭、固定底盘 CR12 策略/采样/一次真实更新，以及移动共享 CR12 的 nearest 正常完整执行。它们是不同版本、不同执行后端的连续积累，不能压成“只做过两步学习”或“当前所有组合都已训练”。

| 时间 | 发展关系与已完成目标 | 主要依据 |
|---|---|---|
| 2026-06-06 | 固定 M3/N12 assignment-RL MVP：训练/保存/回放及 RL、random、nearest、greedy 的效果比较已经完成；当时尚非后来的 event-gated 生命周期方法 | [R1] |
| 06-28 至 07-22 | M3/N50 真实构件几何＋task-space proxy：启发式与冲突消融、100k 训练/权重回放、cooldown 消融；随后 `lifecycle_contract_c` fresh 100k 和 best/final 三初态配对评估，得到后期退化诊断 | [R2–R6] |
| 09 月、09-24 收口 | 后来的事件门控生命周期、actor 有效决策样本、完整时间线 critic/returns、重复更新、正常时域终态/autoreset、完整优化 checkpoint 与新进程续训分别验证；**Phase B CLOSED** | [R7–R8] |
| 10-08 至 10-10 | CR12 原生手臂/Camera 接入：单机执行、双机分区、固定底盘共享单任务受控转交；随后双机分区策略执行、L1 学习合同、L2 连续采样、L3 八 episode 后一次真实 HAPPO 更新 | [R9–R12] |
| 10 月下旬至 11-05 | 移动载体接入后重建定位、采集、生命周期及多机执行；从移动分区进入共享任务。E1/M2/N4 nearest 正常四任务闭环完成；这是原 CR12 正常目标的关闭，不是等待 H2 才完成 | [R13–R14] |
| 11-05、11-09 | H2 正式生命周期软件链＋CPU 位置执行模型六组机制对照完成；原生 H2 为已限定接受的 SOURCE＋CPU 设计，生产接线及 App 运行尚未实施 | [R15–R16] |

主交接 [R17] 的关闭结论保持。当前提交是开发状态快照；后补 helper grace、M31/M33 只有 CPU 证据，M32 有依据保留。不能据此抹去原执行版本的成功，也不声称当前全部源码已经统一原生复验。

## B. 关键工作状态与证据

状态词分别使用：**源码存在**、**方案接受**、**CPU 验证**、**proxy 实际运行**、**CR12 原生实际运行**。proxy 的 Isaac App 实际运行不等于 CR12 关节/Camera 执行；CR12 原生仿真也不等于实体机器人。

### B1. 旧 proxy：已有学习效果结果，也有后来的运行骨架验证

| 工作项 | 已完成内容 | 适用配置/后端 | 实现与运行证据 | 限制或未完成部分 | 来源 |
|---|---|---|---|---|---|
| Fixed12 MVP 与策略比较 | assignment wrapper、HAPPO、checkpoint/playback、四方法共同场景评估 | M3/N12，简化 task-space proxy，旧 assignment 动作/奖励 | **proxy 实际运行**；每方法 5 episode，RL 与规则策略有不同完成速度、AUC 和冲突表现 | 早于 event-v2；不是当前生命周期方法的最终比较，也不是多训练 seed 结论 | [R1] §1–3、6、8；评估报告 §1–6 |
| N50 启发式及冲突消融 | random、nearest/greedy 与 conflict-aware variants，覆盖及空间诊断 | M3/N50，构件 mesh、外部固定任务 CSV，E1/H300；CPU/headless Isaac proxy | **proxy 实际运行**；10 episode/方法；nearest/greedy 覆盖 .90、AUC .7468 | mesh 真实不等于机器人 articulation/碰撞真实；冲突启发式未提升覆盖，部分实际底盘投影交叉更差 | [R2] Main Coverage Table、Spatial Conflict Diagnostics、Actual Base-Motion Crossing |
| 早期 100k 与 cooldown 消融 | 100k 权重保存、best/final 确定性回放；cooldown 100k；旧权重上的四种 cooldown 强度比较 | M3/N50，旧 actor909/shared2727/action51，HAPPO proxy | **proxy 实际运行**；无 cooldown final 覆盖 .50/AUC .3675，best .40/.3234；弱 cooldown 回放可达 .60/.4106，激进版本 .02/.0189 | cooldown 强度比较是旧权重回放，不能称四组独立重训；更早受 logger 问题影响的 300k best 未当正式优势证据 | [R3] §3、6–10；[R4] §6–7、13–14 |
| contract_c 连续训练与模型保存 | fresh 100k（实际 99,900）、333 更新、best/final native-v2 保存；训练趋势变化 | M3/N50、E1/T300、seed1、非共享前馈 HAPPO；actor1059/shared3183/action51，proxy | **proxy 实际运行**；早/中/晚训练覆盖均值 .215162/.449275/.454388 | 本次 fresh run 不是续训；训练标量不直接等于泛化收益；与旧909维及后来的 event-v2 不同版本 | [R5] Training Contract Reconciliation、Technical Completion、Learning Trends |
| contract_c 策略质量比较 | 同一训练的 best/final，A/B/C 三种冻结机器人初态的配对确定性评估 | M3/N50、H300、seed1，baseline_identity/pose_cycle_forward/reverse，proxy | **proxy 实际运行**；A/B BEST-DOMINANT，C MIXED；报告判定 CONSISTENT-LATE-TRAINING-REGRESSION | 三初态不是三个独立训练 seed；best 由训练 Total_Reward 选择；不能推为所有训练必然退化 | [R6] §5、7–11、13、15 |
| Phase B 生命周期及重复学习 | authority/执行一致性、合法 Claim/Continue/Complete/Release、新 Claim、DVM/forced 行、returns、真实 actor/critic/Adam/VN、rollover | 固定 M3/N12 私有 event 链，E2；Isaac task-space proxy＋真实 HARL | **CPU 验证＋proxy 实际运行**；RE1/T1/T2 分别 3/30/300 次更新；正常 30s/300步 R14 有160次更新、159连续桥，终态及完成后重开决策 | T2 的 .3s 夹具与 rollout T2、正常30s是不同概念；R14 原 STOP 保留，不能抹掉已验证子系统事实或改成全轮PASS | [R7] §2–4，T1/T2/T3/R14 关联记录 |
| Phase B 完整 checkpoint 与续训 | actor/critic 权重、Adam、ValueNorm、progression/LR、语义配置完整保存；新进程严格恢复后真实更新 | T/E/M/N=2/2/3/12，seed1，CUDA learner＋proxy | **proxy 实际运行**；A 更新→原子保存→B 精确恢复→消费下一更新位置；最终阶段已关闭 | 此关闭事务不承担策略性能比较；不包含 simulator/RNG/半个 rollout 的精确续放，也不自动激活 generic runner | [R8] §A–H；[R7] §4、6–8 |

旧效果结果足以证明“任务选择已经出现可测差异”，并且说明**完成率满分不能替代效率比较，训练 reward 更高也不等于所有指标更好**：

| 历史比较 | 结果摘录 | 可支持的判断 |
|---|---|---|
| Fixed12，四方法每组5次 | 四者最终覆盖/成功率均1；nearest/greedy 126步、AUC .612；RL 118步、AUC .485、duplicate .415；random 299步、AUC .052 | RL 更早全覆盖，但完成曲线更差且有重复选择；不能写成全面胜过 nearest。[R1] |
| N50 conflict-aware vs 原nearest/greedy | 覆盖同为45/50、AUC .7468；部分目标/路径重叠计数下降，但底盘投影交叉50→370 | 已做过启发式/消融，且有负结果；诊断指标不能替代真实三维碰撞结论。[R2] |
| contract_c best→final，A/B/C | 覆盖 .70→.68 / .70→.68 / .62→.68；生命周期完成数20→20 / 22→19 / 17→15；Jain公平度三条件均下降 | 已做过同权重来源、多初态、训练后期效果比较，不能把“还需学习效果实验”理解为此前完全没有结果。[R6] |

这些数值按历史定义摘录：旧 coverage/AUC 统计、生命周期 Complete 计数和当前 CR12 权威任务完成比例并非天然同一量；不能跨版本直接拼一张算法排行榜。重复确定性 episode 不计作独立训练样本。

### B2. CR12 策略、采样、学习和正常执行

| 工作项 | 已完成内容 | 适用配置/后端 | 实现与运行证据 | 限制或未完成部分 | 来源 |
|---|---|---|---|---|---|
| 原生执行与受控转交 | M1/N2 正常执行与取消链；M2/N4 分区；M2/N1 同任务 cancel/Release/新Claim | 固定底盘，CR12 原生手臂/Camera | **CR12 原生实际运行**；双机分区4任务完成；共享单任务受控接手完成 | 固定底盘共享单任务不是当前移动共享四任务；人工触发受控取消不是自主 stall 恢复 | [R9] |
| 策略评估入口 | fresh actor 提案→canonical resolver/Claim→实际手臂/Camera→Complete/退役/ACK | E1/M2/N4、分区、固定根位姿，seed20261009，CUDA actor | **CR12 原生实际运行**；4任务、112事务、1344 physics ticks、exit0 | 随机初始化策略的执行接入验证；无训练/加载训练权重，无与nearest的性能比较 | [R10] Runtime/Result；`S/run_cr12_policy_evaluation.py` |
| L1 学习合同与封存 | `DeltaCompleted - .004 * Δbusiness_seconds` 共同团队奖励；精确有效前缀，无 padding；collector/preflight/permit 合同 | canonical软件对象＋替代时钟/custody | **源码存在＋CPU 验证** | L1 本身未启动App或真实优化器更新 | [R11-L1] §1–3；`S/_cr12_event_learning_backend.py` |
| L2 连续 episode 采样 | 同一Host/domain/Camera持续，保留物理状态/时钟；逻辑episode重建；精确seal与preflight | E1/M2/N4、分区 r0{0,1}/r1{2,3}、固定底盘 | **CR12 原生实际运行**；2episode、8C、224事务、2688ticks；修复首次构造失败后通过 | 支持跨episode连续采样，不等于学习后继续采下一批；本轮未更新参数 | [R11-L2] §1–3、正式运行；`S/run_cr12_learning_collection.py` |
| L3 真实 reviewed HAPPO 更新 | 8episode精确前缀、returns/actor/critic/Adam/ValueNorm、HAPPO factor、S10、progression0→1 | 与L2同分区固定底盘；非共享FF actor145/critic143/action5；gamma .999/lambda1 | **CR12 原生实际运行＋真实参数更新**；907事务、32C、10884ticks；一次真实更新成立 | 原supervisor 30/31、exit1/PARTIAL保留；离线修复后原证据31/31及限定接受，不否定真实更新。没有第二次更新、checkpoint或效果比较 | [R12] §2、9.1–9.3；`S/run_cr12_learning_update.py` |
| 移动多机共享正常闭环 | 运动载体→到站定位→真实fresh Camera→authority Complete→delivery/双退役/terminal ACK | E1/M2/N4、共享可行域、nearest；kinematic carrier＋CR12关节/Camera原生仿真 | **CR12 原生实际运行**；4C/4delivery/两类退役各4/4图像/ACK1，557D12；makespan55.700003s，AUC_H .74787234 | 一次正常实例，不证明算法优势/任意故障恢复；STOP_UNCONFIRMED及app.close返回未观察等历史边界保留。原正常目标已完成 | [R13]；[R17] |
| 共享provider及后补 | nearest/seeded_random 接口；helper grace与M31/M33局部补丁 | 当前共享生产源码 | nearest有上行原生成功；seed17 random仅**CPU验证**；后补亦仅CPU | 当前组合没有学习provider/collector/update运行证据；M32合理保留，不是欠账 | [R14]；[R17]；`S/_cr12_shared_evaluation_provider.py` |
| H2模型六组 | 正常/短暂停顿/持续卡滞×恢复/持续占有；正式authority Release与跨机器人新Claim | E1/M2/N4，CPU位置模型、dt .1s/v .2m/s；无原生Camera/碰撞/姿态 | **CPU模型实际运行**；正常两组均4/4、9.4s；短暂停两组4/4、9.7s且零误释放；持续卡滞恢复4/4、12s，对照H60为3/4 | 单固定机制实例，不能称原生恢复或统计性能结论；模型已有cooldown/次数上限，但六组同pair重试均0 | [R15] §1–5；`S/_lifecycle_h2_model.py` |
| 原生H2候选 | 真实进展监视器、取消参考、退让/Release/合法新Claim设计；隔离CPU候选 | 当前移动CR12的SOURCE＋CPU设计，真实Camera/物理替身边界明确 | **方案接受＋CPU验证** | 生产取消/Camera无数据退役/空间消费者接线未实施；App未运行。属于新增能力 | [R16] |

L3 的一次更新是实质成果。当前 `S/_cr12_learning_l3_profile.py` 仍明确 `maximum_reviewed_updates=1`、`checkpoint_allowed=False`、`disk_training_rehydration_supported=False`；精确前缀消费后不是自动形成下一轮可采样训练循环。Phase B 已有优化 checkpoint 实现，不能据此称 CR12 已接通模型保存/续训。

### B3. 当前移动共享场景与旧学习入口的实际关系

| 层面 | 已共用/已接通 | 当前差别与连接边界 |
|---|---|---|
| 场景与任务关系 | 同为固定规模、canonical生命周期任务和机器人身份；L2/L3与当前均E1/M2/N4 | L2/L3是固定底盘、任务分区；当前是移动载体，共五个合法pair：r0{t0,t1}、r1{t0,t2,t3}，仅t0共享。不是四任务对两机全连接。不同pair有不同站位/路线 |
| 执行后端 | authority、resolver、execution binding/receipt、CR12 adapter、终态/Camera退役语义有复用 | 旧学习由 `CR12IntegrationHost` 编排固定根位姿；当前由 `MultiRobotRuntime/MultiRobotLifecycleBridge` 编排移动和D12边界，不能直接交换入口当作同一环境 |
| 策略接口 | 当前bridge已构造canonical I1/I2、合法mask、同快照提案→resolver→Claim；forced/owner语义保持 | 共享provider目前只接受nearest/seeded_random；fresh actor、旧145维观测代码存在于旧policy/learning路径，不等于已插入移动共享路径。当前bridge已有preclaim validator/Camera证明，不把旧Host审查项无差别迁入 |
| 奖励/采样 | L1的真实团队奖励、exact-prefix collector、reviewed update已有实现和旧场景证据；当前bridge有前重置sidecar/终态 | 当前 `_finish_block()` 明确返回 reward=None、`reward_semantics=not_applicable_baseline_execution`，未接learner reward ledger或collector；这是明确接口缺口，不只是缺一份运行报告 |
| 连续学习/保存 | Phase B重复更新/优化保存续训与L3单更新分别成立 | 当前共享执行完成后结束；没有把共享provider、实时采样、真实更新、更新后下一批、checkpoint恢复连成可运行训练编排。旧L3本身也未提供checkpoint/多更新campaign |

当前正式执行入口定位：`S/run_cr12_shared_speed_margin.py:run_shared` → `S/_cr12_multi_robot_runtime.py:run_multi_robot_baseline/MultiRobotRuntime` → `S/_cr12_multi_robot_bridge.py:MultiRobotLifecycleBridge`；场景为 `S/configs/cr12_shared_task_m2n4_development_v1.json`，由 `S/_cr12_shared_task_scenario.py` 加载。仅定位，不试运行。

旧学习/评估入口分别是 `scripts/reinforcement_learning/harl/train.py`（assignment模式）、同目录 `play_assignment.py`，以及 `S/evaluate_assignment_methods.py` 的历史版本；当前后者CLI仍显式拒绝 `assignment_rl`，尽管保留相关函数。不能用当前CLI限制否定六月已运行的评估。Phase B闭合的私有路径是 `T/assignment_event_training_real_isaac_adapter.py:execute_real_isaac_single_transaction_v1` → `assignment_event_training_full_transaction.py:execute_full_learner_transaction_v1`；`S/test_assignment_phase_b_final_closure.py` 是关闭见证入口，不是默认论文训练campaign。以上入口用途不能互相替代。

当前 `train.py --assignment_rl --dir` 还明确要求确认 weight continuation 会重置优化器/计数等状态；它不等同于 Phase B 已验证的完整优化状态续训。不能仅凭通用入口可以读取权重，就把三条不同的保存/继续训练语义合并。

## C. 剩余事项及其当前意义

### C1. 已约定工程目标与已知未完成能力

**Phase B 和原 CR12 正常完整运行目标没有因本次梳理重新产生必补欠账。** L1/L2/L3各自已接受的有界成果保持；L3没有承诺完成当前移动共享场景的长期训练。M32、剩余门控候选及未触发分支也不因此升级为必做。

明确尚未完成的是：当前移动共享CR12的学习provider/奖励采样/更新编排及模型保存续训组合；原生H2生产接线和实际运行；第一篇论文目标下尚未形成最终效果证据的部分。前两者是已识别能力边界，**本次未定位到将它们全部列为当前已授权必做任务的用户决定**，不能作为全部实验的自动前置。

H2应进一步拆开：CPU模型已实现2s cooldown及每pair最多2次尝试，且formal Release/跨机器人新Claim确已发生；六组同pair实际重试为0、持久failed-pair为空，故次数耗尽或持久不可行学习并未被这六组验证。`T/assignment_event_policy_decision.py` 的通用学习合法集目前没有模型侧同样的重试资格过滤；模型在 `S/_lifecycle_model_bridge.py` 内组合可行性与retry eligibility。不能说“重试机制完全未实现”，也不能说“通用学习/原生重试已完成”。

### C2. 论文证据需求：已有写作约定，但执行层级与范围仍需判断

`RAL/Lifecycle_MRTA_Paper_Framework_v0.3_Writing_Final.md` 的贡献C1/C2、V-B至V-F和“v0.3定稿决议”第6条，分别要求执行保持、异常恢复、同框架任务选择价值的归因，明确强基线、公平接口、动态任务竞争与多seed。**若保留这些论文主张，就需要相应证据；这不等于本轮授权实施，也不证明必须采用某一个原生方案。** `RAL/article_progress.md` 记录的是基于该框架的全文草稿，不是全部结果完成。

| 保留的论文问题 | 目前能支持什么 | 尚需讨论/补证的范围 |
|---|---|---|
| C1/H1：持续执行与无效切换 | Phase B一致性与正常CR12执行；早期proxy冲突/切换诊断 | 本次未定位到按v0.3公平交接规则、允许真实物理切换的完整H1因果对照。共同非抢占resolver下多发proposal只能比较调用/提案负担，不足以主张减少物理切换 |
| C1/H2：失效识别、释放、接手 | 模型六组覆盖正常、短暂停顿、持续卡滞；旧固定底盘CR12受控转交 | 是否以模型机制＋正常原生执行支撑有限主张，或补原生恢复及更广扰动，由研究判断决定；设计接受不替代原生证据，原生H2也未被定位为不可替代的论文条件 |
| C2/H3：同框架学习任务选择价值 | 旧proxy已有RL/规则比较与负结果；contract_c有训练效果/回退；event-v2与CR12 L3有真实学习机制 | 旧数值不自动满足当前共同Lifecycle/Mask/Resolver/控制器/Team Reward的H3；强规则基线、显式上下文消融、多seed/任务条件等是保留主张后的证据需求，具体规模和优先级尚未定 |
| 结果与方法文字同步 | 第一篇框架/单一 `RAL/paper/root.tex` 草稿、实验图表TODO已存在 | 10月文档中的“通用恢复未实现”等描述需要按模型/原生层分别解读；Fig5/6和结果表的历史TBD不能当成11月仍毫无证据。本文不改论文，也不宣称全部TBD已填 |

依据是已存在论文主张，不是新增准入门槛。本文没有设定运行失败阈值、强制补齐UNKNOWN或新的实验顺序。Transformer、可变基数策略、视点生成仍不属于第一篇主线；实体设备、一般三维扫描能力也不由现有原生仿真结果代证。

### C3. 可选新增能力与本次未定位到的证据

- 可选扩展包括原生自主H2、当前共享场景的学习训练/续训能力，以及其他未选门控改进；是否投入取决于保留论文主张及研究收益，不是“旧阶段未完成”。
- 本次未定位到：**event-v2固定M3/N12、训练前同策略/固定训练后策略/nearest三组、完全相同评估协议**的既有结果。旧Fixed12四方法评估不能直接证明这个精确比较已经做过。
- 本次未定位到：当前移动共享CR12 learned policy与nearest的效果比较、该组合多次真实更新及checkpoint续训的运行报告；源码检查同时确认当前正式bridge未接这些学习环节。
- 本次未定位到：v0.3第一篇最终冻结的完整实验实例/seed/执行层级协议，以及已完成的全套H1/H3结果。已有写作要求不等于已确定下一轮任务。
- Fixed12 MVP摘要能确认训练/权重回放及比较，但本次未追到其精确训练长度与具体权重身份；不据此否认训练发生。已按授权删除的checkpoint/日志不要求恢复。

## D. 对最近 M3/N12 小训练方案的重新定位

[原方案](FIXED_SIZE_LEARNING_EVALUATION_PILOT_PLAN.md)保留形成时原文，**U12/U4均暂缓**。它复用的是已经完成的固定规模proxy、event-v2生命周期/真实更新、优化checkpoint和既有完成指标；不是首次证明proxy能学习、保存、续训或产生策略效果差异。

此前判断遗漏了四项会改变优先级的信息：六月Fixed12 RL/nearest实际比较且完成率已饱和；N50启发式/冲突与cooldown消融；七月100k/333更新及best/final多初态退化；Phase B关闭前已有重复更新与正常时域完成/终态证据。此前主要突出最终两步关闭事务，不足以支撑“应先返回旧proxy做小训练”的推荐；当前评估CLI的限制同样不能作为否定历史能力的依据。

该方案**可能新增**的是当前event-v2版本下、预定训练后权重相对W0和nearest的同协议结果；旧报告没有被证明覆盖这个完全相同的问题。因此也不应反向断言其所有具体比较都重复。问题在于：它是否补足第一篇真正欠缺的信息、相对既有N50研究和CR12接入成果是否值得投入，尚未得到充分论证。proxy原奖励/执行语义、contract_c结果、CR12团队完成—时间奖励也不能混为同一实验体系。

留待用户/GPT判断的具体问题：第一篇保留哪些C1/C2强度的主张；既有proxy结果应承担历史研究结果、方法对照还是回归证据；H2接受到哪一证据层级；学习价值比较需要怎样的任务竞争与共同执行条件；是否以及何时扩展当前共享CR12的学习连接。本轮不对这些问题作路线推荐，不展开实施计划。

## 来源与辅助证据定位

| 编号/结论 | 报告或源码入口 | 章节/用途与限制 |
|---|---|---|
| R1 Fixed12 | [MVP总结](../../202606/20260606/FIXED12_ASSIGNMENT_RL_MVP_SUMMARY.md)、[Phase5评估](../../202606/20260606/PHASE5_FIXED12_EVAL_ANALYSIS_REPORT.md) | 总结§1–3/6/8/10；评估§1–6，旧方法真实效果 |
| R2 N50 baseline | [Phase8构件proxy baseline](../../202606/20260628/PHASE8_REAL_COMPONENT_PROXY_BASELINE_VALIDATION_REPORT.md) | Scenario、Methods、Main Coverage Table及空间诊断 |
| R3 旧100k | [Phase9D3训练/回放](../../202606/20260630/PHASE9D3_100K_TRAINING_AND_PLAYBACK_DIAGNOSTIC_ANALYSIS_REPORT.md)、[Phase9E2 cooldown训练](../../202606/20260630/PHASE9E2_COOLDOWN_100K_TRAINING_AND_PLAYBACK_ANALYSIS_REPORT.md) | 训练合同、checkpoint及回放；旧logger限制 |
| R4 cooldown消融 | [Phase9E3B](../../202607/20260701/PHASE9E3B_COOLDOWN_STRENGTH_ABLATION_REPORT.md) | §6–7/13–14；回放诊断，不是四组重训 |
| R5 contract_c训练 | [Phase9G8I1 fresh100k](../../202607/20260720/PHASE9G8I1_FRESH_100K_CONTROLLED_TRAINING_EXECUTION_AND_OFFLINE_AUDIT_REVIEW.md) | Training Contract Reconciliation、Technical Completion、Learning Trends |
| R6 配对效果 | [Phase9G8I31 best/final](../../202607/20260722/PHASE9G8I31_PAIRED_BEST_FINAL_MULTI_CONDITION_ROBUSTNESS_COMPARISON_EXECUTION.md) | §5/7–11/13/15；固定三初态描述性证据 |
| R7 Phase B累积证据 | [最终关闭准备审计](../../202609/20260924/PHASE_B_FINAL_CLOSURE_READINESS_AUDIT.md)、[T2中程更新](../../202609/20260911/PHASE_B2_T2_MEDIUM_LENGTH_TRAINING_OBSERVABILITY_STABILITY_QUALIFICATION_REPORT.md)、[T3正常时域](../../202609/20260912/PHASE_B2_T3_TASK_PROGRESS_HORIZON_QUALIFICATION_REPORT.md) | 审计§2–4/11定位RE1/T1/R14；R14原STOP与有效子系统观察分开 |
| R8 Phase B关闭 | [最终运行关闭报告](../../202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md) | §A–H：真实保存、跨进程恢复、续更新；当前CLOSED按用户最新交接 |
| R9 早期CR12执行 | [生命周期接入](../../202610/20261008/CR12_EXECUTION_LIFECYCLE_INTEGRATION_REPORT.md)、[双机分区](../../202610/20261008/CR12_DUAL_GUI_STARTUP_DIAGNOSIS_AND_RETEST_REPORT.md)、[共享单任务转交](../../202610/20261009/CR12_CONTACT_FRESHNESS_PRECISION_AND_HANDOVER_RETEST_REPORT.md) | 正常/取消/受控接手的不同实例，勿合称移动自主恢复 |
| R10 policy | [策略执行实际报告](../../202610/20261009/CR12_POLICY_EVALUATION_STARTUP_RECOVERY_AND_RUNTIME_REPORT.md) | Runtime/结果，fresh actor，不是训练权重性能比较 |
| R11 L1/L2 | [L1合同](../../202610/20261010/CR12_LEARNING_CONTRACT_AND_PREFIX_SEAL_L1_IMPLEMENTATION_REPORT.md)、[L2连续采样](../../202610/20261010/CR12_CONTINUOUS_EPISODE_AND_COLLECTOR_L2_IMPLEMENTATION_REPORT.md) | 合同/前缀封存与两episode原生结果分别定位 |
| R12 L3 | [真实HAPPO更新](../../202610/20261010/CR12_REAL_REVIEWED_HAPPO_UPDATE_L3_IMPLEMENTATION_REPORT.md) | §2/9.1–9.3；真实更新与旧监督失败/离线修复分开 |
| R13 正常共享成功 | [固定5秒交接及CORE观察](../20261105/CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md) | 四任务正常结果、指标、资源与后补版本边界 |
| R14 共享接入 | [共享场景设计](../../202610/20261030/CR12_SHARED_TASK_SCENARIO_AND_EVALUATION_ENTRY_PLAN.md)、[共享入口实施](../20261104/CR12_SHARED_TASK_SCENARIO_AND_EVALUATION_ENTRY_RUNTIME_REPORT.md) | 五pair、provider；早期失败前缀不覆盖后续成功 |
| R15 H2模型 | [六组机制实验](../20261105/LIFECYCLE_STALL_RELEASE_REASSIGN_PILOT_REPORT.md) | 六组结果、Release/新Claim、执行模型限制 |
| R16 H2原生设计 | [SOURCE＋CPU方案](../20261109/CR12_H2_NATIVE_STALL_RELEASE_REASSIGN_PLAN.md) | CPU候选/Camera缺口；非生产实施、非App运行 |
| R17 最新交接 | [阶段总结与主交接](../20261109/MRTA_STAGE_SUMMARY_AND_HANDOFF.md) | 关闭结论、版本后补、设计接受及权限边界 |
| 共享与学习源码 | `S/_cr12_multi_robot_bridge.py:begin_block/_finish_block`；`_cr12_shared_evaluation_provider.py:ProposalProvider`；`_cr12_learning_l3_profile.py`；`_cr12_event_learning_update_backend.py`；`T/assignment_event_learned_route.py:complete_reviewed_update_v1` | preclaim、reward=None、provider范围、单更新/无checkpoint；只读确认 |
| H2 retry源码 | `S/_lifecycle_h2_model.py:PositionExecutionModel.eligible_pairs`；`_lifecycle_model_bridge.py:open_step`；`T/assignment_event_policy_decision.py` | 模型资格过滤与通用学习合法集不同；只读确认 |
| 论文依据 | `RAL/Lifecycle_MRTA_Paper_Framework_v0.3_Writing_Final.md`；`RAL/article_progress.md`；`RAL/report/FIGURE_AND_EXPERIMENT_TODO.md`；`RAL/report/PAPER_CODE_CONSISTENCY_NOTES.md`；`RAL/paper/root.tex` | C1/C2、V-B至V-F、定稿决议6；10月实现状态不得覆盖11月新成果 |

本轮验证限新增文档引用、局部导航及Git只读状态检查：本文26个相对报告链接均存在，`git diff --check`通过，TASK_PROGRESS原正文及原U12/U4方案字节保持，暂存区仍为空。没有新增运行证据、修改业务源码/配置/测试、恢复历史产物或执行Git写操作。交付后停止，下一任务由用户/GPT阅读本报告后确定。
