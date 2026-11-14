# 固定规模小训练—评估预实验方案

日期：2026-11-10（Asia/Shanghai）。状态：**SOURCE / DESIGN ONLY，待 GPT 查漏补缺及用户决定是否实施运行**。

本轮本地为 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，开始时暂存、tracked 改动、非忽略 untracked 均为 0，与交接一致；不核验远程。仅新增本方案并更新两处导航，未改业务源码、配置、测试，未运行任何实验或 Git 写操作。

## 1. 推荐及研究问题

推荐复用 **M=3、N=12 的 builtin_fixed_12 task-space proxy 场景，event_gated_local_mrta 私有学习链**，以一个训练 seed 做 12 次短更新，再比较初始策略、固定最终策略和 nearest。训练、评估均使用同一 Isaac 环境中的 tensor-backed 执行后端；需要 Isaac App，但没有 CR12 articulation、真实 Camera 或实体机器人反馈。结论限于该固定 proxy 实例。

目标是同时观察学习变化、任务选择效果及指标区分能力。参数变化是辅助证据；共同条件下的完成进度才是主要研究产出。没有改善、不及 nearest、三组均接近上限，都可以是有效结论，不追加训练或换 checkpoint 追求优势。

该实例的 12 个目标位于构件两侧，初始底盘分别为 `(-4,-3,0.15,0)`、`(0,3.2,0.15,-pi/2)`、`(4,-3,0.15,pi)`；三类能力的 base 单步位移为 0.08/0.10/0.06m，reach 为 2/3/1.6m，scanner 范围、FOV 与容差也不同。任务距离、执行顺序、分工、争抢同一候选及合法 NO-OP 均可能改变完成时刻。保留原 `robot_2/task_5` 不可行覆盖规则，不扩展或重新论证成通用门槛。

**这是基于源码的可区分性预期，不是已测优势。** 每个任务的实际可行机器人集合由原 capability/feasibility 计算；不宣称所有机器人都能选择全部任务。运行时只随既有 decision bundle 记录可选任务数量、有效决策数及实际 Claim 顺序，不新增“至少多少选择/完成率”的准入条件。即使最终完成比例饱和，早完成与晚完成仍可由 AUC 和 makespan 区分；若三项都不区分，按实例区分力不足收口。

## 2. 已有入口、后端与证据分层

下文 `T/` 为 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`S/` 为 `scripts/environments/`，均相对仓库根。

| 路径 | 当前可复用部分 | 边界／选择 |
|---|---|---|
| `S/test_assignment_phase_b_final_closure.py` 的 `construct`、`learner_run` | 创建真实 HARL actor/critic/ValueNorm、M3/N12 私有 route；调用正式更新和 optimization checkpoint | 历史真实 A 更新→save→新进程 B load→更新已通过；脚本本身固定 T2/E2、A/B 单事务及历史输出路径，**不是可直接传参的预实验训练 CLI** |
| `T/assignment_event_learned_route.py`；`assignment_event_training_real_isaac_adapter.py` | `route.collect_step()` → `execute_real_isaac_single_transaction_v1()` → `execute_full_learner_transaction_v1()`；正式 rollover、terminal transport、I5b returns | 本轮源码确认接口关系；新 T300/U12 编排仍须后续运行确认，不调用通用 `runner.run/train` 或 stock returns |
| `S/test_assignment_phase_b2_t3_task_progress_horizon_qualification.py` 的无 learner 推理切片 | current bundle → `collect_event_policy_proposals_v2` → `_capture_event_proposal_decision` / `_step_event_proposals` → P2/controller；terminal historical payload | 供共同评估编排复用，不执行该历史 qualification 的检查、输出或停止规则 |
| `T/solvers/nearest_solver.py` | 原 `NearestAssignmentSolver.solve`：按 agent 顺序、scanner 到目标距离、可用掩码及去重 | 仅将输出接到同一 event proposal/resolver；`-1` 转 NO-OP，不能直接覆盖 Owner 或绕过 authority |
| `scripts/reinforcement_learning/harl/train.py`、`play.py`；`S/evaluate_assignment_methods.py` | 现有公共/legacy 入口 | 公共 event profile 仍 BLOCKED；baseline evaluator 明确禁用 assignment-RL。不能把这些 CLI 当作本方案已接通的三组共同入口 |
| `S/run_cr12_learning_update.py`、`_cr12_learning_l3_profile.py` | 旧 partitioned M2/N4、K8、一次 reviewed 更新 | 核心事务已有认可，但固定每机器人两任务、checkpoint_allowed=false；不等于当前移动共享 CR12 已接学习。连续多更新、checkpoint、共同 nearest 评估还需适配，故不选为本轮最小方案 |
| `S/run_lifecycle_stall_release_pilot.py` | 六组 H2 CPU 模型机制实验 | 没有据此确认学习 collector/actor/checkpoint 已接通；本方案不新增模型学习桥或原生 H2 接线 |

Phase B CLOSED、CR12 nearest 正常四任务目标完成、helper grace/M31/M33 仅 CPU 后补、M32合理保留、H2模型完成、原生H2仅设计，全部保持。不将当前快照认定为统一验收通过，不重跑历史资格链。

## 3. 固定训练合同（建议，尚未实施）

| 项目 | 建议值／复用规则 |
|---|---|
| 环境 | `Isaac-Scan-Mobile-Manipulator-Direct-v0`；`ScanMobileManipulatorEnvCfg`；builtin_fixed_12；原三类 capability；E=2；cuda:0 |
| 场景与执行 | 保留默认任务、初态、可行性、扫描判定、controller、生命周期与 resolver；无扰动、不加 H2、不随机化布局；可关闭显示窗口，但不改变业务语义 |
| 观测／动作 | 原 event schema v2，按源码公式 M3/N12 为 actor 421维、critic 418维；不用 legacy 96维。每 actor `Discrete(13)`，0…11任务、12 NO-OP；只在 DVM 有效行调用策略，其余沿用 forced continuation/NO-OP |
| 模型／优化 | 复用 `T/agents/harl_happo_cfg.yaml`：非共享参数 feed-forward HAPPO、原网络、Adam、ValueNorm、gamma=.99、lambda=.95、actor/critic epoch=5、minibatch=2、entropy=.01。沿用 YAML 固定 lr=critic_lr=0.0005、linear decay=false；不移植关闭脚本为验证续训而设置的 decay |
| reward | 直接复用 event route 收到的环境 reward map：5×global gain +2×own gain −.25×duplicate −.05×reach violation −.01×action rate −.002；保留原 learner 聚合。event route 不经过 legacy wrapper 的 repeated/no-progress shaping，不擅加这些项 |
| 随机性 | 训练 seed=1，Python/NumPy/Torch/CUDA 按现有构造设置；actor order 使用既有 update seed 派生 `1+u-1`。只播种初始化，不在每次更新重播种、重置场景或重新初始化 learner |
| 样本／更新 | T=300 vector steps/update，E=2，U=12；共 3,600 次 vector step、7,200 个 env transition。不是 7,200 次任务选择；另记 DVM 有效决策数，不要求每个 actor 每次都必须更新 |
| rollout 边界 | 初始 admitted reset 一次，更新后沿原 S10 rollover 续采；环境自然 terminal/autoreset，T-cut 用既有 bootstrap/terminal transport，不把 rollout 截断当任务失败 |
| 权重选择 | 初始化后、采样更新前保存一次 W0 actor state_dict 与结构/seed标识；固定选择第12次成功事务后的 W12。W12 用现有完整 optimization checkpoint 保存 actor/critic、Adam、ValueNorm、progression 和 semantic config；不保存“最佳评估”候选 |

W0 是 **初始评估权重快照**，不是完成过 S10 的优化 checkpoint，不为保存 W0 伪造 `mark_update_complete`。不依赖已删除的旧 smoke checkpoint，也不从旧日志重建权重。W12 完整 save/load 复用原实现；评估加载时保留原训练 semantic config（包括 T/E/U），评估 seed 另记，不能篡改 checkpoint 的训练配置来过校验。

## 4. 三组共同评估

固定一个任务/初态实例，E=2 与训练同规模；所有组使用相同 capability、合法动作、生命周期、resolver、控制器及终止语义。新评估 App 内创建独立评估对象，不复用训练末尾的物理状态、RNN 或 buffer。W0/W12 均 `prep_rollout`、`inference_mode`，不 optimizer、不更新 ValueNorm。W0可以在训练结束后再评估，但内容必须是更新前封存的那一份。

| 组 | 权重／决策方式 | 次数与seed |
|---|---|---|
| 训练前 | W0，原 `collect_event_policy_proposals_v2` 随机采样 | 4批×E2＝8个 episode，批 seed 101、102、103、104 |
| 训练后 | 固定 W12，同样随机采样、mask和推理方式 | 同4批 seed、同 env slot、同初态，共8个 episode |
| nearest | 原 solver；仅为政策有效行构造 available mask，保留 forced 行，再送同一 `_step_event_proposals` | 1批×E2，seed101；两slot初态相同且策略确定，只报告1个独立条件结果，另一份标为重复，不计算虚假样本量 |

这里的8个学习策略 episode 是**同一固定实例上的策略采样重复**，不是8个任务实例或8个训练 seed。配对标识为 `(eval_seed, env_slot)`；相同seed不保证分叉轨迹中的每次抽样仍一一对应。报告原始配对差值及均值/范围即可，不做多seed泛化或显著性优势声明。nearest不复制成8条“独立样本”。

每批开始使用正式 admitted reset 恢复原初态；只统计每slot的第一个episode generation。先结束的slot在等待另一个slot期间由现有自动重建处理，其后episode不纳入该批结果；不为停住该slot新增执行规则。seed在模型创建/权重加载完成后、该批开始前统一设定，避免构造模型消耗RNG造成组间偏差。

**评价时域的现有边界**：配置 `episode_length_s=30`，dt=1/60、decimation=6，control dt=0.1s、max_episode_length=300。当前 `DirectMARLEnv.step` 先将 episode counter 加1，再由本环境在 `>=max_episode_length-1` 时触发 TIME_LIMIT，因此源码推得有效上限为299步，**H=299×step_dt，约29.9s**。本方案沿用这个实际合同；不修成300步，不为填满30秒偷偷推进新episode。运行时记录实际 dt、counter/terminal，用同一边界归约；若与源码推导不同，如实说明差异再判断可比性，不补造尾段。

## 5. 指标、训练变化与紧凑产出

复用既有 unique authority Complete 语义及 CR12/H2 的固定时域定义，令本episode完成时间为 `t_i`、N=12：

- 完成比例 `C(H)=完成任务数/12`；`C(t)`只由该episode的唯一合法 Complete 增加。
- `normalized_auc_H = sum(max(0,H-t_i))/(12*H)`，即 `C(t)` 阶梯曲线的精确积分/H。不是逐步 reward、瞬时扫描候选或跨autoreset平均 coverage。
- `makespan=max(t_i)` 仅在12个任务全部完成时有值；未全部完成写 null，同时列完成数和终止原因，不能把H当完成耗时。

提前全部完成的曲线吸收到H，不追加physics。合法 TEAM_INFEASIBLE 若实际出现，列明原因并按其终止合同保留完成数至H；TIME_LIMIT以既有H为终点。技术异常/行政中断不是任务失败样本：仅给已观察前缀，未观察未来的AUC_H、C(H)留空。terminal步使用 `terminal_historical_payload`／原 pre-reset 结果，不能读取已重建的 current publication 当旧episode终值。

已有 `_cr12_shared_evaluation.py` 的分母及任务数固定为4，H2 reducer也绑定自己的事件协议；**不直接套用这些函数到N12或伪造其Camera/模型事件**。在本次薄归约中复用同一公式，N从固定配置取值，以现有P2事件与terminal payload提供时间/身份。只新增本任务所需的导出，不新建指标框架。

预计交付：

1. **一张训练变化图**：横轴更新0…12，主面板画训练中完整episode的AUC按更新归属汇总，辅面板画同批原reward均值；保留样本点/计数，更新0无训练数据则留空。不是拿不同训练轨迹当共同评估；若某段无完整episode，标缺失、不补跑。
2. **一张三组共同评估表**：C(H)、AUC_H、makespan（仅完成子集，并列完成episode数/总数）、终止原因、实际episode数；附8对原始小结果和配对差值，nearest单值。完成时间点足以重画共同条件下的C(t)，无需另建图表体系。
3. **简短分析**：区分“权重变化”“Claim/NO-OP选择变化”“任务指标变化”。参数相对变化及已有loss/entropy作为辅助；若权重变了但任务表现不变，不能只凭更新成功宣称学到有效分配。若完成比例饱和而AUC/makespan变化，可作为效率信号；不及nearest也完整报告。

## 6. 必要改动、预算及收口

建议后续仅新增一个私有实验入口，例如 `S/run_fixed_size_learning_evaluation_pilot.py`（**目前不存在，本轮不创建，不提供伪称可执行的CLI**），含少量共用构造/评估/归约函数即可。实际复用第2节中的入口切片和正式模块，不复制历史qualification监督链、历史冻结hash或固定输出路径。

必要工作只有：①将closure构造中的T/E/U及输出目录作为本方案固定参数，编排12个正式事务与原rollover；②保存W0、在W12的真实S10保存完整checkpoint；③以T3推理切片给W0/W12和nearest提供相同event入口，nearest增加薄的proposal映射；④记录旧episode完成时间并生成一图一表。预计业务核心、奖励、lifecycle authority、controller、现有profile与checkpoint格式无需修改。这是源码判断，**T300的数据/稀疏DVM、连续12更新、两套权重共同评估及当前Windows启动仍未以该编排实跑**。

后续实现验证只针对这些新增连接和时间归约，复用已有有效证据；不迁入旧 qualification 的正梯度、最少选择数、文件总量或整套审计门槛，不要求重验Phase B。若确实暴露正式接口不能支持该组合，应报告具体调用处与最小修复范围；不自动改公共gate、迁入CR12/H2或建设通用训练平台。

建议计划量为 **训练1个App + 共同评估1个App**；评估9批、每批至多299个vector steps，最多2,691个vector steps；连同训练共至多6,291个vector steps、12,582个env transitions（实际提前完成可更少，含nearest重复slot）。这是实验样本/App计划，不是机器人watchdog或成功判据，不继承旧运行额度。

**耗时估计25–120分钟，可信度低**：按6,291步×假设0.2–1.0墙钟秒/步，加12次更新×假设10–60秒，再给两次App启动关闭约数分钟余量。该吞吐是假设区间，本轮没有benchmark；历史T2/T4的T2短事务与本次T300不同，不能线性按历史update数换算。实际记录采样、更新、评估耗时，不因估计被超过就判机器人失败；本方案不新增运行时墙钟硬阈值。固定样本/更新数限定实验总量，不以效果为由加预算。

更小备选为**相同M3/N12、T300/E2，仅U=4，固定比较W4**，训练2,400 env transitions、评估不变，约15–75分钟（同样仅估计）。它减少资源但学习信号可能更弱，适合用户只希望先检验此实例区分力；需运行前二选一，不在看到W12结果后改称W4主结果，也不因失败自动切换。旧CR12 L3或H2模型作为训练后端反而需要更多适配，不是这里的省工备选。

取得约定更新及三组结果即收口，结论可为改善、退化或无可辨差异；不要求优于nearest。若运行失败，保留已完成更新/已取得评估和直接阻断，缺失部分标未完成；不得用不完整Wk顶替预定W12给效果结论，也不自动重试、续训或追加故障恢复任务。普通获授权范围内的工程问题按AGENTS处理，不新增首错即全面停止规则。

后续只保留一个新run目录：有效固定配置与训练/评估seed、W0 actor快照、W12完整checkpoint及其原manifest、每更新小摘要、带episode/task/time的紧凑事件/评估结果、图表及必要失败日志。源码版本与直接新增文件一并说明即可；不复制历史raw、不建立全仓manifest/大型归档、不删除旧证据。

**待决事项**：GPT审查上述源码关系、固定实例区分力及预算；用户决定采用U12推荐或U4备选，以及是否授权薄编排实施和限定运行。本轮在方案交付后停止；原生H2、全面原生复验、全部UNKNOWN清除、Transformer/变基数/视点生成/奖励重构均不进入本任务。

## 7. 直接依据与限制

| 结论 | 文件／定位 | 支持及限制 |
|---|---|---|
| 当前阶段边界 | [最新主交接](../20261109/MRTA_STAGE_SUMMARY_AND_HANDOFF.md)；[当前规则](../../AGENTS.md) | 本轮定位及授权优先于历史待审/旧建议 |
| 真实更新与完整checkpoint | [Phase B最终关闭报告](../../202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md)，A/B、S10、save/load；`S/test_assignment_phase_b_final_closure.py:construct/learner_run` | 历史真实M3/N12证据，不能替代新T300/U12运行；Phase B按最新交接已关闭 |
| 场景、执行、reward和时域 | `T/scan_mobile_manipulator_env.py:ScanMobileManipulatorEnvCfg/_get_rewards/_stage_event_scan_progress/_reset_scan_task_buffers`；`T/configs/capabilities/mobile_scanner_profiles.yaml`；`source/isaaclab/isaaclab/envs/direct_marl_env.py:step` | 固定初态、proxy与299步终止为当前源码事实/推导，非本轮运行观测 |
| 策略及学习语义 | `T/assignment_event_profile_schema_contract_v2.py`；`assignment_event_actor_collection.py:collect_event_policy_proposals_v2`；`assignment_event_learned_route.py:collect_step`；`assignment_event_training_real_isaac_adapter.py:execute_real_isaac_single_transaction_v1`；`agents/harl_happo_cfg.yaml` | 原schema、随机采样、DVM、terminal transport、正式rollover，不等于公共入口开放 |
| 推理及nearest接点 | `S/test_assignment_phase_b2_t3_task_progress_horizon_qualification.py` 的C推理循环；`T/solvers/nearest_solver.py:solve` | 需要新增共同编排与proposal映射，尚非现成三组CLI |
| 保存边界 | `T/assignment_optimization_checkpoint.py:OptimizationCheckpointRuntimeGuard/save_optimization_checkpoint/load_optimization_checkpoint` | 完整优化save要求真实完成事务，W0不得伪造S10 |
| 指标复用 | `S/_cr12_shared_evaluation.py:area/horizon_known`；`S/_lifecycle_h2_evaluation.py:reduce_events` | 复用定义；现有执行器专属schema不能直接冒充N12 event输入 |
| CR12旧学习限制 | [L3主报告](../../202610/20261010/CR12_REAL_REVIEWED_HAPPO_UPDATE_L3_IMPLEMENTATION_REPORT.md)；`S/_cr12_learning_l3_profile.py` | 既有一次更新认可与原监督PARTIAL并存；不支持据此声称移动共享场景/checkpoint已接通 |

本轮检查只含文件阅读、Git只读状态和本次文档差异/新增链接检查；无源码导入、测试、训练、评估、模型、App或历史raw复核。
