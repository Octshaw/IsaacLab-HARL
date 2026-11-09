# Lifecycle-aware Dynamic MRTA — Paper Method Read-only Consistency Audit

日期：2026-10-15（Asia/Shanghai）。审查对象：当前工作树；任务性质：静态只读审查及文档交付。没有运行测试、导入项目、启动 Isaac/训练/评估或执行 Git 写操作。

路径约定：`T/` = `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`；`E/` = `scripts/environments/`；`Q/` = `source/isaaclab_tasks/test/`；`A/` = `T/AgentRead/`。正文形如“[S03] L1662–1737”指下表中的真实文件和该文件当前源码行号，不是报告自身行号。

证据分类严格使用：

- **VERIFIED_IN_CURRENT_SOURCE**：当前文件直接支持静态结论；不等于本轮运行通过。
- **HISTORICAL_VERIFIED**：既有报告或保留的运行产物支持当时结果；不推广到当前所有配置。
- **PAPER_DESIGN_PROPOSAL**：用户附件中的目标方法或本报告建议，未实施。
- **IMPLEMENTATION_GAP**：目标所需机制在审查链中缺失或不一致。
- **PAPER_DEFINITION_GAP**：数学目标、抽象映射或表述仍需明确。
- **UNKNOWN_OR_UNVERIFIED**：证据不足，不能补为通过或已证实缺陷。

## 1. Executive Summary

**总体判断：核心方法结构基本自洽，可以继续推进第一篇论文的方法定义；当前工程尚不能作为完整论文实验实现或策略性能证据。** 持续任务占有、逐机器人决策门控、同快照 Proposal、确定性冲突处理、统一 Claim 提交、Effective Assignment 控制、原始动作学习和物理时间 GAE 之间，未发现当前成功路径上的核心逻辑矛盾。[S01–S15，VERIFIED_IN_CURRENT_SOURCE]

最重要的实质缺口是：CR12 已有执行监测和严格取消交接，但通用卡滞/明确配对不可行反馈尚未接入可恢复的生命周期链。当前非取消执行错误主要走异常停止，不能据“authority 有 F/R 字段”宣称已经支持执行失败后的动态重分配。[S03/S04/S16/S17/S18，IMPLEMENTATION_GAP]

另一项必须先讨论的定义差异：论文若把 H 定义成任务收益的真实终点，当前 TIME_LIMIT 的旧状态 bootstrap、以及 gamma<1 的折扣回报，并不严格等价于最大化未折扣 C(H)。现有 GAE 对其既定 continuing/truncation 合同的实现没有因此被证明错误；需要先统一论文目标和边界，再决定最小实现调整。[S13/S19，PAPER_DEFINITION_GAP]

问题登记去重后：**P0 1 项、P1 7 项、P2 2 项、DOCUMENTATION 4 项**。这是论文就绪问题数，不是 14 个已复现运行缺陷；每项的类型和条件见第9节。P0 指核心失败适应机制尚缺，未认定现有成功路径失效。

CR12 L3 的历史实测是 K8、907 个完整转换、32 个完成、一次有效 reviewed 更新；两 actor 决策密度约2.32%/2.65%。它证明数据/优化链实际工作，不证明学到更优 MRTA。分区 M2/N4 排除了跨机器人任务竞争；独立 M2/N1 共享转交证明一个固定取消—让行—转交链，二者不能相互代替。[H02/H03，HISTORICAL_VERIFIED]

## 2. Repository and Evidence Baseline

### 2.1 仓库与权限

- 仓库：`E:\Project\IsaacLab_HARL`；branch：`main`。
- HEAD：`b8c04d87db4eb720e845b4ebe794761f44d59ea5`。
- 开始时 index 为空；`git status --porcelain=v1 --untracked-files=all` 展开为196个既有文件：14个 tracked modified、182个 untracked。
- 182个未跟踪文件按路径归类：E/67、Q/82、T/直属实现4、A/文档及既有归档29。包括 L1–L3 实现、移动诊断、测试及历史报告，均属于审查输入，不算本轮成果。
- 仓库根 `AGENTS.md` 不存在；父目录 `E:\AGENTS.md`、`E:\Project\AGENTS.md` 未发现文件。仓库内发现并完整读取 `A/AGENTS.md`，同时读取 TASK_PROGRESS 与 REPORT_INDEX，遵守月/日归档和最小导航更新要求。
- 审查基线是 dirty working tree，不能把 HEAD 身份单独当作复现当前全部实现的版本。
- 没有提供独立的论文框架 v0.2.1、Section III/IV 原稿；仓库文件名和相关文本检索未定位该论文原稿。**本轮以用户附件列出的逐项契约为被审目标**，不能声称完成了未提供原稿的逐句/符号核对。旧工程 Authoritative V2_1 不能冒充论文 v0.2.1。[UNKNOWN_OR_UNVERIFIED]

开始时14个 tracked 修改文件如下；已在本轮工具会话内记录这些文件及182个未跟踪文件的 SHA256，用于结束时保护核对，没有额外制造全局 manifest：

| 路径组 | 既有修改文件 |
|---|---|
| E/ | `_cr12_camera_capture.py`、`_cr12_lifecycle_host.py`、`_cr12_pose_control.py`、`_cr12_runtime_support.py`、`_cr12_scan_executor.py`、`run_cr12_shared_task_handover.py`、`run_cr12_single_view_capture.py` |
| T/ | `assignment_cr12_execution_adapter.py`、`assignment_event_critic_buffer.py`、`assignment_event_learned_route.py`、`assignment_event_training_real_isaac_adapter.py` |
| Q/ | `test_cr12_camera_capture.py` |
| A/ | `REPORT_INDEX.md`、`TASK_PROGRESS.md` |

### 2.2 当前源码证据定位表

以下源码链接相对本报告目录；行号为本轮读取的当前工作树行号。表中标识供后文精确引用。

| ID | 文件与具体契约/函数 | 当前关键行 |
|---|---|---|
| S01 | [assignment_lifecycle_transition_contract.py](../../../assignment_lifecycle_transition_contract.py)：TaskLifecycleState、RobotLifecycleState、TerminationReason | 83–109；事实/receipt/result 的完整性与 consume-once 合同 |
| S02 | [assignment_initial_claim_runtime.py](../../../assignment_initial_claim_runtime.py)：InitialClaimDeriver.derive_candidate | 647–760：不覆盖、唯一任务、合法状态、新 Claim |
| S03 | [assignment_lifecycle_transaction_runtime.py](../../../assignment_lifecycle_transaction_runtime.py)：生命周期 candidate 推导、coordinator/Store 提交 | 1540–1755：C/F/R与owner/terminal；3766–3791：reset清F/count；4591–4708：统一Claim swap/publication |
| S04 | [assignment_event_profile_runtime_domain.py](../../../assignment_event_profile_runtime_domain.py)：执行事实生产接线 | 1418–1445：CR12 override C/R/U；1585–1607：默认F/R/U为零 |
| S05 | [assignment_event_profile_schema_contract_v2.py](../../../assignment_event_profile_schema_contract_v2.py)：v2字段/顺序/尺寸 | 490–574、647–656、741–755 |
| S06 | [assignment_event_policy_evidence.py](../../../assignment_event_policy_evidence.py)：capture_current_event_policy_evidence_snapshot_v2、_project_common_blocks | 357–473：physical capture；550–625：编码；824–1001：P2/OPEN绑定与投影 |
| S07 | [assignment_event_policy_decision.py](../../../assignment_event_policy_decision.py)：seal_current_event_policy_decision_bundle_v2 对应合法性/row plan | 556–655：合法任务、DVM、forced routing |
| S08 | [assignment_event_actor_collection.py](../../../assignment_event_actor_collection.py)：collect_event_policy_proposals_v2、EventPolicyActorSlotStorageV2 | 43：forced logprob sentinel；606–700：采样；804–884：历史slot插入 |
| S09 | [assignment_event_proposal_adapter.py](../../../assignment_event_proposal_adapter.py)：EventProposalAdapter.capture_decision/resolve | 79–92：诊断；425–479：快照；505–678：校验、逐task竞争、M1 |
| S10 | [assignment_event_runtime_facade.py](../../../assignment_event_runtime_facade.py)：step_resolved_proposals | 609–710：单批Claim、版本检查、最终P2物理准入 |
| S11 | [assignment_event_profile_synchronous_runtime.py](../../../assignment_event_profile_synchronous_runtime.py)：_derive_control_assignment_from_admitted_publication | 139–237：由已准入P2 ownership反推控制任务 |
| S12 | [assignment_event_learned_route.py](../../../assignment_event_learned_route.py)：collect_step、finish_rollout | 145–175：I1/I2/I42绑定；654–735：采集/提交；763–827：returns/更新/rollover |
| S13 | [assignment_event_gae_returns.py](../../../assignment_event_gae_returns.py)：compute_event_gae_returns_v2 | 147–229：VN一次稳定反归一化；346–418：timeout bootstrap与trace |
| S14 | [assignment_event_happo_policy_math.py](../../../assignment_event_happo_policy_math.py)：normalize_event_policy_advantages_v2、train_event_policy_happo_actor_v2 | 314–407：有效行归一化；631–654：loss/eval population；807–857：空样本跳过；887–909：PPO；979–1000：factor |
| S15 | [assignment_event_critic_buffer.py](../../../assignment_event_critic_buffer.py)：EventTerminalLearnerCollectorV2.consume_before_optimizer_update | 528–572：reward形状；608–649：terminal一次消费、插入全时间线、取robot0 reward |
| S16 | [assignment_cr12_execution_adapter.py](../../../assignment_cr12_execution_adapter.py)：ExecutionBinding、bind_effective_assignments、_validate_report、ack_authority_deliveries、retire_request | 243–345、356–384、440–553 |
| S17 | [_cr12_lifecycle_host.py](../../../../../../../../scripts/environments/_cr12_lifecycle_host.py)：assignment_problem、_bind_effective_assignment、_deliver、_record_pending、_step_physical_block | 339–414、457–493、614–625、1062–1155 |
| S18 | [_cr12_pose_control.py](../../../../../../../../scripts/environments/_cr12_pose_control.py)：PoseMonitor.observe | 596–653：误差、1秒进展、稳定窗、发散/超时 |
| S19 | [assignment_cr12_learning_profile.py](../../../assignment_cr12_learning_profile.py)：Cr12LearningProfileV1 | 36–50：预算；60–133：schema、网络、gamma/lambda、奖励合同 |
| S20 | [assignment_cr12_learning_contract.py](../../../assignment_cr12_learning_contract.py)：Cr12TeamRewardLedgerV1.complete_transition | 44–53：team一致；176–243：完整D12/权威C/去重/业务时间 |
| S21 | [_cr12_capture_runner.py](../../../../../../../../scripts/environments/_cr12_capture_runner.py)：CaptureRequestRunner.observe_tick、交接检查 | 310–385：到位→ON→fresh→OFF及取消/retreat；387起：保持 |
| S22 | [_cr12_single_view_capture.py](../../../../../../../../scripts/environments/_cr12_single_view_capture.py)：SingleViewRequest | 121–165：到位/启采；170–239：数据/身份/custody；255–307：OFF与取消；324–340：分段期限 |
| S23 | [scan_mobile_manipulator_env.py](../../../scan_mobile_manipulator_env.py)：get_assignment_problem、_stage_event_scan_progress、_commit_event_scan_progress、_get_rewards、_get_dones | 1815–1832、3065–3146、3192–3257 |
| S24 | [assignment_harl_wrapper.py](../../../assignment_harl_wrapper.py)：step、_update_assignment_cooldown、reward decomposition | 638–680：legacy wrapper；2237–2444：cooldown/budget；2480–2535：旧塑形 |
| S25 | [assignment_lifecycle_resolver.py](../../../assignment_lifecycle_resolver.py)：旧 AssignmentLifecycleResolver | 809–827：旧仲裁；887–933：budget失败→释放并持续屏蔽；313–324：拒绝重领 |
| S26 | [assignment_controller.py](../../../assignment_controller.py)：viewpoint_assignment_to_actions | 39–111：离散任务→9D proxy控制 |
| S27 | [evaluate_scan_assignment.py](../../../../../../../../scripts/environments/evaluate_scan_assignment.py)：旧baseline循环 | 306–354：每步solve→proxy动作→env.step；378–385：终端覆盖率恢复 |
| S28 | [nearest_solver.py](../../../solvers/nearest_solver.py)、[greedy_solver.py](../../../solvers/greedy_solver.py)、[random_solver.py](../../../solvers/random_solver.py)、[conflict_aware_solver.py](../../../solvers/conflict_aware_solver.py) | nearest 20–45；greedy 21–46；conflict_aware 69–137、208–228：独立baseline候选搜索/Top-K |
| S29 | [assignment_cr12_event_training_adapter.py](../../../assignment_cr12_event_training_adapter.py)：Cr12ReviewedUpdateBindingV1.execute_once | 258–303：单次real reviewed transaction入口 |
| S30 | [harl_happo_cfg.yaml](../../../agents/harl_happo_cfg.yaml)：原通用训练默认值 | train/model/algo：gamma .99、lambda .95、T1000、线程20；不是CR12 profile |

只读核对的外部安装源码：`C:\isaacenvs\isaac45_harl\Lib\site-packages\harl\algorithms\actors\on_policy_base.py:53–68`（get_actions委托）、`models\policy_models\stochastic_policy.py:55–86`、`models\base\act.py:73–82`（单离散分布一次sample）；`algorithms\critics\v_critic.py:75–114,159–192`（所有critic minibatch及VN更新）。未修改、未导入或执行这些文件。

### 2.3 历史证据与适用边界

| ID | 保留证据 | 能支持的结论及限制 |
|---|---|---|
| H01 | [Phase B最终关闭报告](../../202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md) L8–12、24–35、55–105 | 私有event route、真实优化/跨进程checkpoint连续性；T2/E2/M3/N12，不是长任务性能实验。报告当时待审标签保留，当前CLOSED依据现有TASK_PROGRESS/INDEX |
| H02 | [CR12 L3报告](../20261010/CR12_REAL_REVIEWED_HAPPO_UPDATE_L3_IMPLEMENTATION_REPORT.md) L161–214及后续数值更新节 | K8/T907/32C、真实更新；原监督FAIL/exit1、整体PARTIAL必须保留 |
| H03 | [共享任务转交复测报告](../20261009/CR12_CONTACT_FRESHNESS_PRECISION_AND_HANDOVER_RETEST_REPORT.md) L7–17 | 固定M2/N1取消/OFF/clear/R/新Claim/C通过；不是通用卡滞或策略选择性能 |
| H04 | [共享任务原实施报告](../20261009/CR12_SHARED_TASK_HANDOVER_IMPLEMENTATION_REPORT.md) L9–13、82–92、149–159 | 原contact检查处FAIL，无R/B认领；H03后来通过不能回写此失败 |
| H05 | [L1合同与seal](../20261010/CR12_LEARNING_CONTRACT_AND_PREFIX_SEAL_L1_IMPLEMENTATION_REPORT.md) L44–64、118–122；[L2连续采集](../20261010/CR12_CONTINUOUS_EPISODE_AND_COLLECTOR_L2_IMPLEMENTATION_REPORT.md) | reward/terminal与连续episode工程前置；合成TIME_LIMIT测试不能当CR12真实timeout运行 |
| H06 | [当前串行legacy目标协议报告](CR12_SEQUENTIAL_LEGACY_CALLBACK_AND_TARGET_PROTOCOL_REPORT.md) L7–11 | bare参考场景的目标响应；不证明CR12挂载移动、扫描/学习已接通 |
| H07 | [论文实验就绪合同](../../202609/20260923/b2_t4_csr1_artifacts/paper_experiment_readiness_contract_v1.json) | 明确E1–E6配置种子、指标、评估、baseline、扰动、统计门；状态CONTRACT_DEFINED_NOT_EXECUTED_NOT_AUTHORIZED，不能当已完成实验 |

本轮还直接读取本机 `logs/scan_assignment/20261010_cr12_learning_l3/attempt_01/result.json` 与 `supervisor_result.json` 的必要字段：前者 `learning_update.admission.effective_length=907`、`completed_episodes=8`，`business_execution_pass=true`、`strategy_quality=NOT_EVALUATED`；后者 `classification=CR12_LEARNING_L3_FAIL`、target/Conda exit0、`process_exit_pass=true`、`integration_runtime_pass=false`，唯一false完成项为 `critic_and_valuenorm`。这与H02“核心更新成功、原监督整体未PASS”的分层一致。[HISTORICAL_VERIFIED] 这些是既有运行产物，本轮未重算训练或重验运行；logs受忽略规则影响，仅本机可取，不保证新checkout包含。

## 3. Section III Contract Audit

### 3.1 III-A：模型与信息来源

| 契约 | 核对结论 | 分类/证据 |
|---|---|---|
| 固定机器人/任务集合 | v2显式固定M/N、agent/task顺序；CR12 profile为M2/N4；N+1离散输出 | VERIFIED_IN_CURRENT_SOURCE，S05/S19 |
| 预生成扫描位姿 | task_pose为位置+wxyz；CR12 targets冻结；旧env支持外部视点配置。视点生成不属于本文方法 | VERIFIED_IN_CURRENT_SOURCE，S05 L501–503、S17 L339–350；研究边界为PAPER_DESIGN_PROPOSAL |
| 异构能力 | 基础字段为reach/range/FOV、位置姿态；Phase B能力profile不等于实际硬件异构；CR12当前两机同型及分区 | VERIFIED_IN_CURRENT_SOURCE，S06 L565–573、S17 L351–355 |
| 名义可行性 | 字段名explicit_physical_feasibility来自assignment_problem.feasible_mask，不能因名字称为完整IK/碰撞/导航可达证明 | PAPER_DEFINITION_GAP，S06 L447–473、S17 L354–355 |
| 几何移动代价 | v2按scanner到task欧氏距离重算ranking；CR12同样欧氏距离。不是导航路径长/剩余执行时间 | VERIFIED_IN_CURRENT_SOURCE，S05 L561–565、S17 L356、S23 L1824–1832 |
| 已完成工作量 | authority逐owner completion增量计数，再除固定N；不是claim次数/忙碌时间/均衡目标 | VERIFIED_IN_CURRENT_SOURCE，S03 L1679–1696、S06 L624 |

论文可保留近似等复杂度假设，但不能由固定四任务小场景推出所有任务真实执行时间相等。有效扫描数据在当前CR12是fresh RGBA采集及身份/custody确认，不自动等于depth/点云/重建质量。[S16/S22，VERIFIED_IN_CURRENT_SOURCE；更广扫描质量UNKNOWN_OR_UNVERIFIED]

### 3.2 III-B：状态映射与执行尝试

| 论文抽象 | 当前生产状态映射 | 需要补充的定义 |
|---|---|---|
| AVAILABLE | TaskLifecycleState.AVAILABLE且owner=-1 | 对某robot是否可选还需名义mask、非failed、机器人资格 |
| OWNED | CLAIMED/NAVIGATING/ALIGNING，恰有一个owner | 执行层另有MOVING_OFF/WAITING_DATA/CLOSING/RETREAT等阶段；不是同一个枚举 |
| COMPLETED | COMPLETED且owner=-1 | 本episode不可再选；完成归属由此前真实owner确定 |
| 三态抽象未覆盖 | TEAM_INFEASIBLE | 不能并入COMPLETED。建议在三态任务服务抽象外增加失败集合/终止标志，不必强行把正文改成庞大状态机 |

[S01/S03，前三项VERIFIED_IN_CURRENT_SOURCE；第四项PAPER_DEFINITION_GAP]

机器人状态为EXECUTING/NEEDS_ASSIGNMENT/WAITING_FOR_TASK/UNAVAILABLE，独立于任务状态。robot_available只表示不处于UNAVAILABLE；不等于DVM。执行阶段和真实反馈也不应塞入owner枚举。[S01/S06/S07，VERIFIED_IN_CURRENT_SOURCE]

当前claim建立CLAIMED；authority无C/F/R时保留原活动task状态，不自动把PoseMonitor或Camera阶段同步成NAVIGATING/ALIGNING。因此不能用已有task one-hot声称Actor已获得完整执行阶段。[S02 L743–748、S03 L1671–1677、S06，VERIFIED_IN_CURRENT_SOURCE]

CR12尝试身份包含run/domain/env/episode/robot/task、claim_token、birth artifact、goal/capture/attempt。重新领取同一task必须新Claim及新token/binding；_active_matches与result/receipt校验不允许旧请求覆盖新owner。底层通用pair信号依赖producer可信归属；仅robot/task二元组本身不足以识别“同robot同task的第几次尝试”。论文应保留attempt身份原则，不必把全部工程token写成算法输入。[S16 L257–278、333–339、356–384、510–553，VERIFIED_IN_CURRENT_SOURCE；通用异步外部执行器UNKNOWN_OR_UNVERIFIED]

### 3.3 III-C：不变量与写入权威

- 每robot最多一个任务、每task最多一个owner、不覆盖执行者、完成不可再claim：S02 L691–748，S03 L1709–1721，S07 L582–628。[VERIFIED_IN_CURRENT_SOURCE]
- Release先令未完成任务AVAILABLE/unowned；Reassign必须经新的Claim。completion优先于同次release；C与F同次被拒绝。[S03 L1588–1598、1662–1677，VERIFIED_IN_CURRENT_SOURCE]
- 所有新proposal共享一个P2/OPEN快照；物理执行采用统一提交后的P2。[S06/S09/S10/S11，VERIFIED_IN_CURRENT_SOURCE]
- 权威不能简单写成“只有Monitor一个函数修改owner”。**同一domain/Store/coordinator内**，B1 initial-claim事务写CLAIMED/owner，执行finalization写C/F/R，reset事务清状态。这是受控的不同事务入口，不是相互竞争的第二权威。[S02/S03 L4591–4708，VERIFIED_IN_CURRENT_SOURCE]
- proxy环境的viewpoints_covered在event路由只是authority结果的投影；legacy路由则自己更新coverage；旧Resolver和passive logger还保有不同用途的状态。它们不能当同一权威联合启用或把logger snapshot回写当前event Store。[S23 L3132–3146、3192–3201，S24/S25，VERIFIED_IN_CURRENT_SOURCE]
- 本轮未发现CR12 success路径有另一个组件独立决定“任务已完成”；Camera/runner提交事实，adapter约束身份，authority提交完成，Host等待receipt再退役。[S16/S17/S21/S22，VERIFIED_IN_CURRENT_SOURCE]

## 4. Section IV-A Audit

| 项目 | 当前事实与结论 | 证据分类、位置及影响 |
|---|---|---|
| A1 状态 | task六态、robot四态；执行FSM独立且更细 | VERIFIED_IN_CURRENT_SOURCE，S01/S21/S22；映射见III |
| A2 唯一权威 | domain/Store/coordinator持有task/owner/F；claim/finalize/reset为受控写入口；runner不是权威 | VERIFIED_IN_CURRENT_SOURCE，S02/S03/S16 |
| A3 Claim/Continue | NEEDS、AVAILABLE/unowned、非failed、feasible proposal经仲裁Claim；Continue保留当前owner，不重新claim | VERIFIED_IN_CURRENT_SOURCE，S07/S09/S02 |
| A3 Complete/Release | C来自owner-qualified完成；R来自显式释放或F/U推导，C优先；CR12目前normal/cancel/C+U三种pending outcome | VERIFIED_IN_CURRENT_SOURCE，S03 L1662–1677，S16 L356–361 |
| A4 完成是否只是接近 | 旧proxy为位置/姿态/可达/range/FOV+dwell门；CR12为稳定到位后fresh数据、custody、独立OFF/持续hold，再权威C。两者都不能简称“欧氏距离近即完成”，前者仍是proxy | VERIFIED_IN_CURRENT_SOURCE，S23 L3065–3128，S21 L339–369，S16 L464–498 |
| A5 有无进展 | CR12 PoseMonitor已有position/angle及rho=max(ep/容差,er/容差)，final阶段在误差尚超容差时，每1s检查至少10%改善；另有12步reference发散、总期限、121样本/≥1s稳定窗。不是只有欧氏距离 | VERIFIED_IN_CURRENT_SOURCE，S18 L612–648 |
| A5 阶段时钟 | capture/OFF有各自physics步及wall deadline；末端监测不等于导航/采集/退让所有阶段的统一no-progress服务 | VERIFIED_IN_CURRENT_SOURCE，S22 L324–340；统一反馈IMPLEMENTATION_GAP |
| A6 区分能力 | 持续执行、暂时不变与末端NO_PROGRESS、正常完成在控制器层能区分；明确pair不可行与可恢复stall在authority producer层未接通 | VERIFIED_IN_CURRENT_SOURCE + IMPLEMENTATION_GAP，S18/S04/S17 L614–625 |
| A7 Failed-pair | current event仅terminal_pair_failure_signals写F；F本episode累积，reset清；普通R/cancel不写F。当前默认producer F全零，CR12 override不增加F | VERIFIED_IN_CURRENT_SOURCE，S03 L1663–1664、3789，S04 L1433–1437、1599；通用失败桥接缺失 |
| A7 历史差异 | 旧Resolver预算失败后置PAIR_RELEASED_BUDGET并按episode persistent failed pair拒绝重领；wrapper还有TTL/cooldown路径。不能拿旧预算失败永久屏蔽作为论文目标 | VERIFIED_IN_CURRENT_SOURCE，S25 L313–324、887–933，S24 L2237–2444 |
| A8 重领 | 普通R后F不变，下一decision若仍feasible可立刻同robot同task Claim；本链未见retry计数/cooldown作为event合法性条件 | VERIFIED_IN_CURRENT_SOURCE，S03 L1723–1737、S07 L571–579；目前没有通用stall R实测，不能称已观察无限循环 |
| A9 时序 | CR12精确binding、birth artifact、pending、receipt、generation及no-data竞态检查，阻断旧请求和重复结果；数据抢先到达不能改写成无数据取消 | VERIFIED_IN_CURRENT_SOURCE，S16 L257–278、356–384、464–487、510–553，S22 L299–307 |
| A10 释放准备 | 当前取消交接要求OFF/hold/health/no pending data；shared还需A退到固定clear、B同期park、121样本/≥1s，receipt后才退役。通用移动中stall/取消的安全收尾未证明 | VERIFIED_IN_CURRENT_SOURCE，S16 L464–487、547–553；推广为IMPLEMENTATION_GAP/UNKNOWN_OR_UNVERIFIED |

建议最小方向：[PAPER_DESIGN_PROPOSAL] 复用已有阶段误差、稳定/无进展窗口、执行器终止原因，建立薄的统一执行反馈；把“需要终止本次尝试”“已安全结束/可接新请求”“已确认该配对不可行”分开。普通stall只R，明确pair不可行才F；基础设施/CUDA/记录错误仍可fail-stop，不能为了凑动态扰动把工程异常变成pair F。无需复杂诊断网络，也无需新增主动抢占。

## 5. Section IV-B Audit

决策定义可以写为：L_i(t)={j | task_j=AVAILABLE ∧ owner_j=∅ ∧ nominal_feasible_ij ∧ ¬F_ij}；DVM_i(t)=1{robot_i=NEEDS_ASSIGNMENT ∧ L_i(t)≠∅}。如未来加入短暂执行准备或重试抑制，应显式定义其角色，不偷改永久可行性。[S07 L556–580，VERIFIED_IN_CURRENT_SOURCE；扩展PAPER_DESIGN_PROPOSAL]

| 项目 | 判断与依据 | 分类 |
|---|---|---|
| B1/B2 DVM来源 | S07仅使用同一I1中的robot/task/owner/F/feasibility；不使用actor entropy、reward、Top-K或是否刚发生离散event | VERIFIED_IN_CURRENT_SOURCE |
| B3 异步资格 | [E,M,1]逐robot布尔DVM，同一控制块可以一机决策、一机继续 | VERIFIED_IN_CURRENT_SOURCE，S07 L649–655 |
| B4 执行机不采样 | collector按agent gather DVM=true env；空子集直接continue；每个被选row仅一次get_actions | VERIFIED_IN_CURRENT_SOURCE，S08 L621–667 |
| B5 forced概率 | forced action id存当前task或N；original_proposal=-1、proposal_present=false、logprob=0是哨兵，非行为概率log(1)证据 | VERIFIED_IN_CURRENT_SOURCE，S08 L43、606–617、693–713 |
| B6 NO-OP/NO-CLAIM | forced NO-OP在DVM0；主动NO-CLAIM为DVM1的真实N号采样并保存logprob；同一个raw N不能单独区分，必须连同row kind/DVM | VERIFIED_IN_CURRENT_SOURCE，S07/S08 |
| B7 采样次数 | route一次collector调用，collector每有效row一次get_actions；installed单离散ACTLayer一次sample。训练evaluate_actions是概率评估，不是重采Proposal | VERIFIED_IN_CURRENT_SOURCE，S12 L675–699、S08、安装源码 |
| B8 资格恢复 | C/R后的新P2推导NEEDS或WAITING；冲突loser未获owner、下个控制块重查；主动NO-CLAIM不写冷却、下一块仍可决策 | VERIFIED_IN_CURRENT_SOURCE，S03 L1723–1737、S09 L577–579、631–634、S12 L702–708 |
| B9 独立mask | available_actions控制可选ID；DVM控制是否真实决策；active_masks控制学习有效行。当前route next_active全1，终端mask另为0；active不是机器人健康或物理可用性 | VERIFIED_IN_CURRENT_SOURCE，S07/S12 L715–720/S14 L631–634 |
| B10 物理时序 | 当前P2/actual在OPEN后捕获，Claim后admitted P2控制下一D12块，结束再finalize；不是强制一事件对应一决策。物理准备/预算仍可在claim后拒绝，见P1-02 | VERIFIED_IN_CURRENT_SOURCE + IMPLEMENTATION_GAP，S10/S11/S17 |

[VERIFIED_IN_CURRENT_SOURCE] 因而事件门控应表述为 **lifecycle-state-constrained decision gating**。连续NO-CLAIM可连续调用Actor是设计允许的行为，不应因“没有新离散事件”判为实现错误；不建议增加NO-CLAIM专用冷却。

## 6. Section IV-C Audit

| 项目 | 当前结论与具体规则 | 分类/证据 |
|---|---|---|
| C1 版本绑定 | P2 publication identity、OPEN window、episode/transition generation；commit还核store_version。不能只绑定物理step编号，因为同一OPEN窗内Claim也能换P2版本 | VERIFIED_IN_CURRENT_SOURCE，S05 identity、S06 L824起、S10 L675–685 |
| C2 同快照 | 所有robot来自同一bundle；actor循环采样间不提交；随后I42精确核相同publication/window/feasibility/cost | VERIFIED_IN_CURRENT_SOURCE，S08 L621–667、S12 L682–691 |
| C3 仲裁 | 对每个实际被提议的(env,task)，先筛有限cost竞争者；按(cost,robot_id)升序，最小胜；如全非有限则最小robot_id。当前v2 geometric cost由欧氏距离产生，不含workload、随机优先或全局收益 | VERIFIED_IN_CURRENT_SOURCE，S09 L612–634；原规则具体来源即EventProposalAdapter实现，不是HAPPO |
| C4 搜索范围 | candidates只由合法的本轮proposal形成；不替loser换task、不扫全局assignment。旧conflict-aware baseline的组合搜索与此分开 | VERIFIED_IN_CURRENT_SOURCE，S09 L551–592、S28 |
| C5 唯一赢家 | 每组至多一winner，duplicate tasks在M1构造和ClaimDeriver再次拒绝 | VERIFIED_IN_CURRENT_SOURCE，S09 L619–667、S02 L691–703 |
| C6 多Claim | 不同task可同时多winner，requested_task_by_robot构成同一批，允许K>1 | VERIFIED_IN_CURRENT_SOURCE，S09 L637–659 |
| C7 统一提交 | facade零或一M1，coordinator同Store受控swap/publication；新P2 store_version+1；不是每采样一机即写owner | VERIFIED_IN_CURRENT_SOURCE，S10 L615–685、S03 L4591–4708 |
| C8 原始学习证据 | 原raw动作/logprob/historical mask存envelope/storage；拒绝不重写成effective动作；loser无owner但其采样仍是合法策略样本 | VERIFIED_IN_CURRENT_SOURCE，S08 L664–666、804起，S12 L700–735 |
| C9 诊断映射 | ACCEPTED=NEW_CLAIM_COMMITTED；CONFLICT_REJECTED=CONFLICT_LOSER；INVALID_REJECTED=具体结构/feasibility拒绝；NO_CLAIM=PROPOSAL_NO_CLAIM并结合DVM判断是否主动 | VERIFIED_IN_CURRENT_SOURCE，S09 L79–92、S10 committed_interpretations |
| C10 控制 | ownership从最终Ak-bound P2反演成[E,M]，CR12 binding必须匹配真实birth artifact；活binding禁止换task。未见未批准Proposal直接控制 | VERIFIED_IN_CURRENT_SOURCE，S11 L139–237、S16 L291–345 |

[UNKNOWN_OR_UNVERIFIED] 静态源代码证明校验和单批提交结构，不是对任意第三方并发访问的完整形式化证明。当前同一domain成功链没有看到双权威冲突；post-swap异常的poison/fail-stop不能写成业务Release成功。[S03 L4693–4708]

[DOCUMENTATION] 不提出新全局Resolver；其价值是把学习Proposal转成合法控制关系。cost tie-break和robot_id偏置要可复现地公开，并在公平对照中保持相同，不把普通确定性仲裁列为独立新算法。

## 7. Section IV-D Audit

### 7.1 D1：Observation字段、维度与信息缺口

以下为 **当前event v2**，不是旧legacy生命周期add-on。数据在每次合法OPEN的current P2与detached actual/problem捕获时更新，先采样后推进下一个物理块。[S05/S06/S12，VERIFIED_IN_CURRENT_SOURCE]

| Actor块顺序 | 精确字段名 | 展平宽度 | 数据来源/归一化 |
|---|---|---:|---|
| 1 | actor_robot_identity_one_hot | M | 选择当前robot的one-hot；Critic没有此块 |
| 2 | global_robot_physical_state | 16M | 每机base xyz/yaw sin cos/scanner xyz/qw qx qy qz/reach/min range/max range/FOV cos；长度÷scene_env_spacing，四元数单位化并确定符号，FOV=cos(半角) |
| 3 | global_robot_lifecycle_state | 5M | authoritative四态one-hot + robot_available=(state≠UNAVAILABLE) |
| 4 | task_pose | 7N | 每task xyz÷spacing，canonical wxyz |
| 5 | task_lifecycle_state | 6N | authority六态one-hot |
| 6 | task_ownership | N(M+1) | owner one-hot，M号表示unowned |
| 7 | current_robot_owned_task | M(N+1) | owner关系反演，N号表示none |
| 8 | failed_pair_state | MN | authority episode累计F，binary |
| 9 | explicit_physical_feasibility | MN | assignment_problem.feasible_mask，binary；应在论文解释为名义feasibility |
| 10 | geometric_pair_ranking_cost | MN | scanner-task欧氏距离÷spacing；不是路径规划代价 |
| 11 | robot_workload | M | authority completion_count÷N |
| 12 | episode_physical_progress_fraction | 1 | episode_progress_steps/horizon，clamp[0,1] |

[S05 L508–574、S06 L550–625、944–1001，VERIFIED_IN_CURRENT_SOURCE]

展平块内沿既定robot/task次序、tensor reshape顺序。累计offset由上述宽度相加确定；M2/N4的实际半开区间依次为[0,2)、[2,34)、[34,44)、[44,72)、[72,96)、[96,108)、[108,118)、[118,126)、[126,134)、[134,142)、[142,144)、[144,145)。这给出完整145维顺序，不是另一个schema。[由S05/S06静态计算，VERIFIED_IN_CURRENT_SOURCE]

Actor维度=5MN+24M+14N+1；Critic去掉identity块，维度=5MN+23M+14N+1。M2/N4为145/143；M3/N12为421/418，不能引用旧legacy 476/497维度。Actor为[E,M,O]；semantic critic为[E,S]，runner复制为[E,M,S]。[S05 L741–755、S06 L964–969，VERIFIED_IN_CURRENT_SOURCE]

Owner/task/robot/F/count来自权威；physical/nominal mask来自执行环境；episode步数来自执行时间线。执行器local phase、rho、无进展历时、占有历时及request quota目前不是v2数值特征。identity/window/token仅绑定元数据，不是model feature。[S05/S06/S18/S19，VERIFIED_IN_CURRENT_SOURCE]

**实际信息缺口**：[IMPLEMENTATION_GAP] task CLAIMED/NAVIGATING/ALIGNING one-hot不足以表示采集/OFF/退让阶段，且current CR12不逐阶段发布这些task枚举。无RNN策略无法从单时刻pose重建“已停滞多久”。需要决策的空闲机，在比较可选任务、是否等待他机即将释放/完成时，其他执行机阶段可能有用；单纯为不调用Actor的EXECUTING机增加“自己的progress”并不自动改善新任务比较。建议先候选增加每机少量真实执行phase及归一化无进展时间，沿用IV-A反馈，再做必要消融；占有历时仅在实测带来额外信息时补充。不要加入所有诊断、网络估时或失败原因大全。[PAPER_DESIGN_PROPOSAL]

当前Actor实际上看到全局机器人/任务/owner/F/cost信息，再加self ID；Critic几乎相同。可以称按机器人独立输出，不能宣称严格局部传感/无通信的decentralized execution。[S05/S06，PAPER_DEFINITION_GAP]

### 7.2 D2：Candidate Tasks、Mask与Top-K

[VERIFIED_IN_CURRENT_SOURCE] current event-policy主链的Hard mask就是第5节的完整L_i。DVM1行开放所有合法task加N号NO-CLAIM；DVM0执行行只有owned task，其他forced行只有N。CONTINUE出现在固定输出容器中，不是新task候选或真实策略采样。[S07 L569–655]

**主链未启用Top-K**：I2直接保留完整legal_new_targets；route将同一physical feasibility/cost和policy-row legal mask传给I42；没有TopK候选调用。[S07/S12 L682–689，VERIFIED_IN_CURRENT_SOURCE] 旧env的局部nearby observation topk、MRTA pure contract里的TopK类型、以及conflict_aware baseline._top_k_candidates，不能当作event Actor正在剪枝。[S23 L3040–3055、S28 L208–228]

[IMPLEMENTATION_GAP] nominal mask与执行准入存在可确认差异：Host分区feasible只看r==task//2，而新请求另查runner是否退役、requests上限、剩余episode/process业务tick（通常要求1800+12）。合法Actor动作可能先获Claim、后被Host预算门异常拒绝。[S17 L354–355、387–406] 这不是“该任务物理不可行”；应单列execution admission/readiness，不得以写永久F掩盖。剩余H是否限制候选取决于固定预算允许partial尝试的定义，不能未经讨论直接剪掉所有来不及完成的任务。

[F/名义mask一致性边界] Actor与Resolver来自同版本I1，代码可以保证一致；该二者共同使用同一近似mask，不证明它准确覆盖真实物理执行能力。[S12 L145–175、682–691，VERIFIED_IN_CURRENT_SOURCE；广义执行可行性UNKNOWN_OR_UNVERIFIED]

### 7.3 D3：Reward与优化目标

| 执行/训练链 | 当前真实公式和来源 | 审计结论 |
|---|---|---|
| 旧proxy base env，包含event环境借用的env reward | g·ΔglobalC + o·ΔownC_i − d·duplicate_i − r·reach_violation_i − a·action_rate_i − time_penalty；cfg默认g5、o2、d.25、time .002，其余按当前配置 | S23 L319–325、3203–3213，VERIFIED_IN_CURRENT_SOURCE；非相同team reward，时间项按控制步，不是CR12每秒.004 |
| legacy AssignmentHarlWrapper | 上式再加 repeated_same_target_no_progress + global_no_progress + selected_path_cost负项，开关/系数依配置 | S24 L638–680、2480–2535，VERIFIED_IN_CURRENT_SOURCE；不要带入CR12链 |
| CR12旧evaluation Host | 每机0，明确unused interface placeholder/no learner | S17 L1152–1155，VERIFIED_IN_CURRENT_SOURCE；不能拿这个“训练效果” |
| CR12显式L1–L3 learning | Δnew owner-qualified Completed − .004×(12/120)；[1,2,1]严格广播相同值 | S20 L44–53、176–243，VERIFIED_IN_CURRENT_SOURCE；符合候选简洁奖励 |

CR12 reward在authority返回后、rebuild前消费；用当前result和old owner核C事件、env/episode/task唯一完成以及transition/token/receipt唯一消费；copy/history/ACK/reset不发新奖。普通R/Claim/Continue/NO-CLAIM没有额外正负项，也无固定负载均衡/路径/进展塑形。[S20，VERIFIED_IN_CURRENT_SOURCE] 本轮未发现CR12重复完成计奖路径。

critic collector通用实现只取rewards[:,0]，自身只校形状/有限性，不证明所有robot reward同值；CR12 learning validator/ledger提供严格team前提。因此**CR12 team目标成立，但把旧proxy reward直接接该critic会得到带robot0 own-credit的共享学习目标**，不是本文简洁team目标。[S15 L528–572、641–645、S20 L44–53、S12 L712–713，VERIFIED_IN_CURRENT_SOURCE] 这是未来通用论文入口的条件性实质问题，不是CR12当前已发生错误。

时间采用真实推进的完整D12业务physics块的计数×dt，不是wall clock或渲染帧数。正常等待NO-CLAIM、执行、采集、OFF和块内尾部保持均在这些块里扣时；优化期间physics不动，无业务时间。initial warm/setup明确排除，异常partial块计消耗但不生成训练slot/完整batch。故适合作为“成功接受的受控业务仿真时间”，不能称从App启动起全部wall time或已经覆盖所有异常代价。[S17 L1081–1113、S20 L184–185、S19 L104–125；H02 L177–187，VERIFIED_IN_CURRENT_SOURCE/HISTORICAL_VERIFIED]

固定预算还应明确：

1. 若始终运行到H，则ΣΔbusinessTime=H，未折扣时间项是常数，不能另外优化makespan；若all-completed提前结束，则时间项能比较相同完成数的完成速度。需要定义T_end=min(H,T_all等合法终止)，以及失败终止的尾部计时。[PAPER_DEFINITION_GAP]
2. gamma=.999按0.1s控制块折扣，42s末权重约.657；不是未折扣ΣΔC=C(H)。简洁reward合理，但“精确等价最大化C(H)”没有证据。alpha/beta也定义完成与时间的权衡，不能默认严格词典序目标。[S19/S13，PAPER_DEFINITION_GAP]
3. ALL_COMPLETED、NO_FEASIBLE为真终止、不bootstrap；TIME_LIMIT用旧末态value、停止GAE trace。若H是真正研究终点，后者会带入H外价值；若H只是continuing任务的采样截断，可保留，但论文不能再声称训练目标等于该有限H任务。[S13 L383–418，PAPER_DEFINITION_GAP]
4. 当前无“无候选即终止”路径，普通NO-CLAIM不能直接逃避时间惩罚。若未来把可恢复stall当永久F并提前NO_FEASIBLE，可能改变停止收益或引入逃避执行的动机；这是条件风险，不是本轮已证实策略漏洞。[S03/S07，UNKNOWN_OR_UNVERIFIED]

### 7.4 D4：Event-Gated HAPPO与样本语义

| 检查项 | 源码结论 | 证据类别/位置 |
|---|---|---|
| actor storage | T+1状态/T转换、历史obs/mask/DVM/active/raw action/logprob，按原envelope插入；effective仅控制/诊断 | VERIFIED_IN_CURRENT_SOURCE，S08 L804–884、S12 L721–735 |
| actor loss | DVM∩active；只在selected集合算clip/entropy/loss；空有效actor直接0步返回，未决策行本身不提供梯度 | VERIFIED_IN_CURRENT_SOURCE，S14 L631–654、807–849、887–909 |
| 参数变化解释 | 同actor其他决策行会更新共享网络参数，故“forced行不更新”意指该行不进loss，不意指forced状态输出永远不随训练改变 | PAPER_DEFINITION_GAP，S14 |
| PPO ratio | exp(current logprob − stored behavior logprob)，历史原始Proposal/Mask；不是effective action概率 | VERIFIED_IN_CURRENT_SOURCE，S14 L887–896 |
| sequential factor | pre/post是在该actor更新前/后evaluate同一历史DVM Proposal；非DVM位置ratio初始化1且不scatter，保留前序factor；与PPO behavior ratio是两件事 | VERIFIED_IN_CURRENT_SOURCE，S14 L811–812、979–1000 |
| active与factor | factor评估人口为DVM；loss人口为active∩DVM。零loss整actor skip；当前route active全1，不能把DVM直接覆盖active | VERIFIED_IN_CURRENT_SOURCE，S14 L631–634、817–849，S12 L720 |
| Critic时间线 | 每完整物理转换有共享V/reward/next state，不压缩到decision时刻；forced行也保留 | VERIFIED_IN_CURRENT_SOURCE，S12 L663–674、S15 L641–649 |
| GAE | 在完整t=0..T−1控制时间网格反向递推；DVM不参与GAE；这里一个t是D12块，不是单physics子步，也非decision-index时间 | VERIFIED_IN_CURRENT_SOURCE，S13 L398–418 |
| terminal/reset | true terminal Vboot=0；TIME_LIMIT读取旧episode pre-reset sidecar；trace跨reset为0；next episode observation不充当旧terminal value | VERIFIED_IN_CURRENT_SOURCE，S13/S15；合成测试Q/test_cr12_learning_returns_contract.py L30–48仅读未跑 |
| 普通rollout cut | next_value来自T+1，不制造task Release/reset；通用finish_rollout后rollover。CR12当前seal额外要求terminal/quiescence，不能在活请求中任意切prefix | VERIFIED_IN_CURRENT_SOURCE，S12 L763–827、S19 L124–128、H05 |
| ValueNorm | values与timeout value用同一当前VN snapshot反归一化再算returns；critic训练按原HARL每minibatch update VN并normalize targets，不只用decision行 | VERIFIED_IN_CURRENT_SOURCE，S13 L147–229、installed v_critic.py L90–112、159–192 |
| Advantage归一化 | 每actor仅active∩DVM统计；n>1/std>0用unbiased std+1e-5；n=1或零方差保留有限raw，n=0 skip | VERIFIED_IN_CURRENT_SOURCE，S14 L314–407 |
| gamma/lambda | CR12 .999/1.0，0.1s块的折扣时间尺度约100s；原默认.99/.95，折扣尺度约10s、GAE权重gamma·lambda=.9405，对25s级任务早期credit可能明显衰减 | VERIFIED_IN_CURRENT_SOURCE（参数）+静态数学分析，S19/S30；本轮不调整参数，优劣UNKNOWN_OR_UNVERIFIED |

H02原始907行中r0有效21/907≈2.32%、r1有效24/907≈2.65%，task proposals各16、主动NO-CLAIM5/8、forced886/883，双task候选行10/9；合计45个真实策略行/1814 robot-time行≈2.48%。这些数量支持“一次更新确有有效Actor样本”，不是学习充分性或收敛证据。[H02 L193–198，HISTORICAL_VERIFIED]

L3确认过原returns/actor/factor/critic/VN/Adam/rollover/S10和一次参数更新；8回合全是完成终止，R/U/newF=0、没有TIME_LIMIT bootstrap实测；collection期权重冻结，更新后未评估策略性能。原监督器因remainder_safe字段解释误判，原exit1/整体PARTIAL仍成立；既有交接记“核心事务已获认可”，不能升级为整轮PASS或性能PASS。[H02及本机旧result/supervisor，HISTORICAL_VERIFIED]

[PAPER_DESIGN_PROPOSAL] 保留物理时间GAE及原HAPPO；正式采集记录每actor有效样本数/候选数/NO-CLAIM率、空actor与minibatch覆盖，依据有效决策量安排采集预算。不要为了样本稀疏让EXECUTING重新每步采task，也不据一次更新加入新Semi-MDP优化器。

## 8. Cross-Module Consistency Matrix

### 8.1 输入—输出—权威

| 模块 | 输入 | 输出 | 权威/边界 | 已满足/待核 |
|---|---|---|---|---|
| 执行环境/CR12 controller | 已准入effective task、actual physics | pose/phase/data/OFF/health事实 | 物理事实源，不写owner | 正常C/固定cancel已接；通用stall/F缺口，S17/S18/S21 |
| producer/adapter | exact binding+块尾事实+prestate | immutable ExecutionTransitionFacts | 只产事实，不推最终TEAM/owner | old/stale/non-owner/竞态门，S04/S16 |
| lifecycle authority | consume-once facts、Store snapshot | C/R/F、task/robot/owner/count/terminal P2 | 同domain唯一受控持久状态 | C优先、F累积、完成计数唯一，S03 |
| I1/v2 | current P2、OPEN、actual capture | actor/critic obs + opaque identity | 只读投影 | 无真实phase/no-progress数值字段，S05/S06 |
| I2 | 同一I1 | hard mask、DVM、row kinds、forced IDs | 只读资格 | 全合法task/noop、无Top-K，S07 |
| Actor collector | I2、原HAPPO actor | 原Proposal/logprob/历史mask | 仅DVM行采样 | forced哨兵不作概率，S08 |
| Proposal Resolver | 同快照Proposal、F、mask/cost | winner/loser/invalid、M1请求 | 无独立owner写权限 | 只争实际task、确定性规则，S09 |
| Claim事务/Facade/O1 | M1、current P2/OPEN | 单次新P2/effective assignment | Store/coordinator受控写边界 | +1版本、admission源一致，S02/S10/S11 |
| reward ledger | 权威新C、完整physics块 | 严格一致team reward/receipt | 只读完成事实、唯一计奖 | CR12成立；legacy另行统一，S20 |
| learner/critic/GAE | 原动作证据+全转换+terminal sidecar | 原HAPPO损失/returns/factor | 不回写分配真相 | TIME_LIMIT目标定义仍需统一，S12–S15 |

以上“满足”均为VERIFIED_IN_CURRENT_SOURCE；具体运行支持仅按H01–H05所列的HISTORICAL_VERIFIED范围。

数据流：实际执行事实 → producer/adapter → authority finalization → 当前P2 → 同快照I1/I2 → 有资格Actor Proposal → deterministic Resolver → 单批Claim提交 → Ak准入P2 → effective控制 → 下一块实际事实。学习分支保留原Proposal/mask/logprob和所有物理转换；reward只读新权威C。终端另封存旧episode sidecar后再reset/ACK，不用post-reset状态替代终端。[S03–S16，VERIFIED_IN_CURRENT_SOURCE]

### 8.2 四项强制跨模块边界

| 边界 | 设计完整性/当前处理 | 是否真实矛盾 | 最小方向 |
|---|---|---|---|
| 1 stall R后同对立即重claim | 目标尚未规定重复无效尝试如何有界；源码普通R不写F，可立即再claim。当前通用stall R尚未接通 | 可确认有重领可能，不能宣称已有实测无限环；属于IMPLEMENTATION_GAP | P1-03：明确有限重试/短期配对资格或需新进展/恢复证据的最小规则；不改主动NO-CLAIM下一周期重查 |
| 2 逻辑R与实际准备 | 固定shared通过clear/OFF/peer-park后才R，receipt再退役；通用stall/MOVING取消不具备同等证据 | 当前固定成功链无矛盾；泛化成任意取消后立即可执行则不成立 | P1-04：先定义安全结束/交接ready事实再发布可重分配，不要求新增复杂状态机 |
| 3 全占有/临时mask空导致早停 | authority只按全COMPLETED或COMPLETED/TEAM_INFEASIBLE全终态产生true terminal；TEAM由所有robot累计F决定，不由候选空/Top-K/暂时UNAVAILABLE推导 | **未发现所担心的早停缺陷**；有OWNED时非全终态，继续执行；空candidate只forced NO-OP | 保留此区分，新增场景时复核；nominal全false不自动TEAM可能等到H，是保守语义而非早停 |
| 4 C(H)与TIME_LIMIT | 当前old-state bootstrap正确服务其truncation合同，但有限H收益终止的value应不含H后收益 | **可确认定义不等价，尚未证明当前实现违反其已有合同** | P1-01：决定H是任务终点还是采样cut，并明确discount/停止时间；再另行实施 |

[S03 L1698–1755、S07、S13、S16，按各行分别VERIFIED_IN_CURRENT_SOURCE/IMPLEMENTATION_GAP/PAPER_DEFINITION_GAP]

## 9. Paper Method Gap List

统计单位为以下编号，每项只计一次；同项在不同章节出现不重复计数。“正式实验前必须”不表示本轮获准实施。

### P0：1项

**P0-01 — 核心失败适应闭环尚未形成。** 分类：IMPLEMENTATION_GAP（源码事实VERIFIED_IN_CURRENT_SOURCE）。[S04 L1433–1437、1598–1602；S16 L356–361；S17 L614–625；S18 L636–648] authority有F/R，但当前CR12只发布normal/cancel/C+U；PoseMonitor NO_PROGRESS/TIMEOUT等非取消错误主要异常停止，producer无通用terminal pair F接线。影响：不能以现有工程宣称已完成论文要求的“确认失败→合法结束/释放→未完成task再分配”，否则核心科学问题的适应性一半无实际实现。最小建议：将已有监测结果以明确attempt身份、原因分类及安全结束前提接到薄反馈接口，明确不可行才F、普通stall只R、基础设施异常仍停止。正式完整方法/动态扰动实验前**必须**；不要求重做Phase B。

### P1：7项

| ID/问题 | 类型与准确证据 | 对论文影响/最小建议 | 正式实验前 |
|---|---|---|---|
| P1-01 固定H、折扣和bootstrap目标未统一 | PAPER_DEFINITION_GAP；S13 L383–418、S19 L84–86 | 定义有限时域或continuing surrogate；明确time sum/合法提前终止；如选择真实H终点，需另行讨论H处bootstrap合同。不能直接宣布原GAE bug或改gamma | 必须先定；是否改实现取决于结论 |
| P1-02 策略合法Claim可能被执行预算/额度拒绝 | IMPLEMENTATION_GAP；S07 L571–579 vs S17 L387–406，S10 L631–688 | 已Claim后Host才查请求数和剩余ticks，可能使合法策略轨迹异常退出。把执行准备/资源准入在采样前一致表达或定义受控接收边界；时间边界需与P1-01一起定，不把此类拒绝写永久F | 必须 |
| P1-03 普通stall R后的重复尝试约束未定义 | IMPLEMENTATION_GAP + PAPER_DEFINITION_GAP；S03 L1663–1677/1723–1737、S07 L571–579 | 当前可立即重领同对是源码事实，反复失败是条件风险。最小选一：有限次数、短期pair抑制或恢复证据前不得重试；有理由后再选择，避免复杂调度器与永久F | stall恢复实验前必须 |
| P1-04 通用执行收尾/物理handoff合同缺失 | IMPLEMENTATION_GAP，固定case源码S16 L464–487/547–553、S17 L469–492；推广UNKNOWN_OR_UNVERIFIED | 当前shared正确保留绑定至clear，再R；不可把它推广任意MOVING/stall。统一actual end/readiness前提，迟到data/result按attempt处理，定义安全释放和接新任务顺序 | 对相应释放场景必须 |
| P1-05 v2缺少最小执行过程反馈 | IMPLEMENTATION_GAP；S05 L508–574、S06 L550–625 vs S18 | 当前有生命周期/全局几何但无no-progress历时或真实capture/cleanup阶段。先以每机phase+归一化无进展时间检验对其他空闲机选择/等待的作用；新增字段须消融、版本化，不建议全部字段 | 若把process-aware policy列贡献则必须；否则明确局限后讨论 |
| P1-06 竞争、失败重分配及性能实验未建立 | IMPLEMENTATION_GAP（实验就绪）；S17 L354–355、H02 L163–198、H03、H06/H07 | M2/N4分区和单次更新不能证明核心性能；构造共享feasible、多未完成候选、局部失败/临时stall的受控场景；移动底盘完整接通仍未建立。先正确性后多seed性能 | 必须 |
| P1-07 正式论文入口与baseline reward/执行同路径未统一 | IMPLEMENTATION_GAP；S23 L3203–3213、S15 L641–645、S24 L638–680、S27 L347–354、S29 | CR12独立team前提成立，旧链可能含robot0 own reward，baseline每步proxy重分配。将同一执行层/lifecycle/mask/resolver/时钟/指标用于所有算法，baseline只换Proposal来源；不可把H01私有验证入口当自动可用paper runner | 必须 |

### P2：2项

| ID/问题 | 类型、依据与最小建议 | 是否必须 |
|---|---|---|
| P2-01 名义永久不可行与TEAM_INFEASIBLE诊断不完全对齐 | PAPER_DEFINITION_GAP；S03 L1698–1707/1742–1755不读取nominal mask，S17 L354–355有分区false。all-F才TEAM，未尝试但名义false的pair不因此累加F。可出现全nominal不可选但等待到H，而不是NO_FEASIBLE；非本轮已复现死锁。先定义是否初始保证每task至少一名义可行者，或保守等待；不伪造执行F，也不把mask临时空当终止 | 声称严格不可行检测前要定；核心方法可用初始可行性前提 |
| P2-02 决策密度和采样量报告不足以支持学习充分性 | PAPER_DEFINITION_GAP/UNKNOWN_OR_UNVERIFIED；H02有效21/24行，S14空actor skip。建议正式训练报告每actor有效行/候选数/更新覆盖与空批次，采用足够真实决策采集预算；不更改执行时Actor门控 | 正式训练监测建议保留，非新增算法前提 |

### DOCUMENTATION：4项

| ID | 表述修订 | 证据分类/位置 |
|---|---|---|
| D-01 三态抽象与不可服务集合 | TEAM_INFEASIBLE单列失败/不可服务集合；区分task/robot/executor phase、同attempt与新attempt | PAPER_DEFINITION_GAP，S01/S03/S16 |
| D-02 命名不等于物理证明 | explicit_physical_feasibility说明其名义来源；geometric ranking cost不是导航路程；proxy/real Isaac/hardware/重建质量分开 | PAPER_DEFINITION_GAP，S05/S17/S23/S26 |
| D-03 贡献边界 | HAPPO、普通FSM、确定性仲裁不是单独创新；候选贡献应是连续执行约束下的合法决策/反馈/学习一致整合，并由动态场景证据支持，不能预先宣称性能提升 | PAPER_DESIGN_PROPOSAL，S07–S14/H02/H07 |
| D-04 信息结构与门控术语 | 当前Actor全局输入+机器人ID；不可声称纯局部无通信；event-gated为状态约束门控，主动NO-CLAIM允许下一周期再采样 | PAPER_DEFINITION_GAP，S05/S06/S07/S08 |

## 10. Experimental Readiness Assessment

### 10.1 四条证据链分别判断

| 工程链 | 当前可用基础 | 不能替代的证据 |
|---|---|---|
| A Phase B | authority/transaction/version/terminal、私有event learner及真实更新/保存/恢复骨干已历史关闭；当前源码可独立核对 | 长期动态分配性能、CR12物理执行、公共runner开通 |
| B CR12 L1–L3 | actual articulation/PD及相机fresh/OFF/custody→C、连续episode、team reward、全时间线seal、一次真实更新；固定共享转交另有H03 | 通用pair不可行/stall恢复、跨机竞争学习、策略优于baseline；L3无timeout/R/F样本 |
| C 旧proxy/baseline | 已有random/nearest/greedy/conflict-aware solver、9D任务空间桥和统计脚本 | 与CR12同执行语义的公平性能比较；旧coverage不是实际相机C |
| D 未来论文入口 | H07就绪合同可作准备清单；可复用私有route/CR12薄接口 | 未见一个已验证的固定H、统一reward、同执行路径、多seed paper campaign入口；不自动启用公共event |

[VERIFIED_IN_CURRENT_SOURCE + HISTORICAL_VERIFIED，S17/S19/S23–S30/H01–H07；完整paper campaign为UNKNOWN_OR_UNVERIFIED]

现有固定root、相近局部任务可证明持续占有和异步task请求；shared case可证明一次A取消→actual退让→R→B新Claim→完成。shared case是确定性Proposal与固定流程，不是Actor在多个共享任务间学会竞争。当前10月15日bare target protocol通过也不等于CR12机器人挂载运输/停车/扫描已通，更不能替代长时移动扫描任务的支持。[H03/H06，HISTORICAL_VERIFIED]

### 10.2 最小公平对照

[PAPER_DESIGN_PROPOSAL] 固定M/N和相同视点/能力/初态/业务时钟/执行器，所有分配器通过同一hard mask、lifecycle、resolver及effective控制接口。复用现有solver的选择规则作为Proposal来源，而不是直接运行旧evaluate_scan_assignment.py与CR12比较。nearest/greedy当前基本都是固定agent顺序去重的逆距离选择，不应作为两个强独立基线夸大数量；可保留random、nearest以及清楚说明其输入/额外组合搜索成本的conflict-aware。此处不需要新全局Resolver。

方法正确性场景与性能实验分开：

| 实验类型 | 最小场景/控制 | 应证明什么 |
|---|---|---|
| 正确性：异步资格 | 一机持续执行、另一机有新合法task；连续NO-CLAIM后重查 | 不覆盖owner、执行机不采样、空闲机正常再决策 |
| 正确性：并发Proposal | 至少两机器人共享同一task，另有不冲突task；保留相同prestate | 一task一owner、多claim统一提交、拒绝动作仍保留学习证据 |
| 正确性：尝试/反馈 | 受控不可行pair F、临时stall R、迟到旧data/feedback、新Claim | 普通R不永久F、旧attempt不能污染新owner、重试有界 |
| 正确性：交接/预算 | 收尾跨块、释放前未ready、所有task owned/候选暂空、H时仍执行 | 不早停、不抢跑、H处C/时间/terminal定义一致 |
| 性能：动态分配 | 共享名义可行范围、多任务竞争、固定M/N不同初态/任务排列/几何代价 | 在相同执行/扰动/时间预算下完成效率与统计稳定性 |
| 性能：最小消融 | 完整方法；同骨干简单nearest；缺少生命周期决策约束的原始每步Proposal方案；去除新增过程反馈；无失败记忆可作受控消融 | 分别评估连续性/反馈/策略价值，保持安全执行接口；若resolver仍强制continuation，应坦言只消融采样而非owner连续性 |

主动抢占、硬件完全失能/持续堵塞、任意规模checkpoint、NBV/重建优化均不纳入。临时stall可用受控执行延迟/可恢复阻碍，明确pair不可行用可归因且符合执行合同的限制；不得把native/GPU工程崩溃作为故障分配实验。[PAPER_DESIGN_PROPOSAL]

### 10.3 指标与可靠来源

- **有效完成C(H)、新C归属、每robot完成数**：authority C/count/episode/task键 + CR12 fresh custody；当前来源可靠。不要用claim或POSE_REACHED计完成。[S03/S16/S20，VERIFIED_IN_CURRENT_SOURCE]
- **业务makespan/完成率随时间、预算内完成数、等待时间**：完整physics块/实际tick和终止reason；需区分setup、partial、更新暂停和收尾，定义H外尾部。[S17/S20，VERIFIED_IN_CURRENT_SOURCE；最终评价口径PAPER_DEFINITION_GAP]
- **重分配/拒绝/重复尝试/执行连续性**：claim token、Proposal diagnostics、owner transition、attempt阶段；现有可记录部分，通用stall/F尚缺。[S09/S16/S17，IMPLEMENTATION_GAP]
- **移动代价**：当前可可靠报告提议时欧氏ranking cost；若报告实际底盘轨迹长度需actual trajectory累计和移动执行支持，不能拿ranking cost代替。[S17/S23/H06，UNKNOWN_OR_UNVERIFIED]
- **策略性能与统计**：多seed训练/评估、预先固定checkpoint选择/扰动/失败样本处理，报告完成数与时间的分布/置信区间及原始结果来源。当前未建立。[H02/H07，UNKNOWN_OR_UNVERIFIED]

## 11. Proposed Paper Framework Refinements

以下仅建议修订方向，不宣布v0.2.1已最终确定；没有修改论文原稿或生产实现。

1. **保留科学问题**：多控制周期扫描、执行连续性与异步分配的协调；固定M/N；Actor输出task ID；底层执行器完成控制；不因当前分区实验而缩减为独立任务排序。[PAPER_DESIGN_PROPOSAL]
2. **III-A补信息来源**：nominal feasibility、geometric ranking cost、authority completed workload各自定义；对实际导航/执行可行性明确局部支持范围，不把工程字段名升级为硬件保证。[D-02]
3. **III-B补attempt和独立phase**：task三态服务抽象+外部不可服务集合；owner与robot状态分离；attempt结束与task完成不同；旧反馈不得跨attempt。任务可经历多次尝试。[D-01]
4. **III-C补两级准入**：L_i/DVM由权威状态与合法候选确定；执行request必须ready且资源/预算合同明确。统一Claim提交后只有effective assignment驱动控制。不要把实体安全收尾写成“把owner置空即可”。[P1-02/04]
5. **IV-A复用已有能力**：统一phase相关进展反馈，说明正常短暂停顿、可恢复stall、明确pair不可行、采集成功；先安全终止attempt再R；F本episode持久且只代表确认配对失败，reset清。重试最小有界规则单列，不能永久屏蔽普通stall。[P0-01/P1-03]
6. **IV-B保留当前门控**：仅NEEDS且L非空才一次采样；EXECUTING forced CONTINUE；无候选forced NO-OP；主动NO-CLAIM为真实动作、下控制周期重查；无专用冷却。[S07/S08]
7. **IV-C收紧Resolver描述**：同快照、只裁实际Proposal，按(cost,robot ID)确定性冲突规则、所有互不冲突Claim统一提交；不做隐藏全局重搜。不把普通仲裁单列新算法。[S09/S10]
8. **IV-D保留轻量固定向量HAPPO**：当前几何/生命周期/owner/F/workload/episode progress作为基础。过程信息只补最小phase/no-progress候选并论证其对空闲机选择的作用；Top-K作为可选剪枝，主实现为全部合法任务+NO-CLAIM。[P1-05/S05–S08]
9. **目标/训练节必须先定**：有限H终点或continuing训练surrogate；折扣和时间罚的含义；早完成/不可完成/工程abort的停止和统计；H时仍有请求的收尾与学习slot。继而明确true terminal、TIME_LIMIT、ordinary rollout cut三种不同边界。[P1-01/02/S13]
10. **贡献措辞分层**：候选方法贡献是生命周期约束下的决策、反馈和学习语义整合；工程贡献可报告真实扫描执行闭环；性能改善只能在公平动态MRTA实验后写实测结论。HAPPO/FSM/确定性仲裁不单独算新算法；当前全局输入策略不能写成纯局部无通信。[D-03/04/P1-06/07]

## 12. Final Verdict

**方法整体可形成自洽论文，尚有明确的实现和定义缺口；可继续写作和讨论，不具备直接宣布正式实验就绪的依据。**

当前可作为写作基础：持续owner不变量、逐机器人DVM、三种策略/强制行为区分、同快照Proposal及确定性仲裁、统一Claim/effective控制、历史原始动作的HAPPO学习、全物理控制时间线Critic/GAE，以及CR12成功C与固定取消交接的真实执行支持。[VERIFIED_IN_CURRENT_SOURCE / HISTORICAL_VERIFIED，前文逐项定位]

下一轮GPT优先讨论的最小集合：

1. H究竟是真正任务终点还是训练截断；C(H)、折扣、时间项、TIME_LIMIT bootstrap和安全收尾如何一致。
2. 采用哪些已有进展/控制器事实区分stall与pair不可行，何时安全R，普通R后的重复尝试如何有界。
3. 将执行准备/剩余资源准入与Actor mask、Resolver、Claim提交放在哪个统一边界。
4. 最小phase/no-progress信息是否能帮助空闲机比较合法任务，以及如何以消融检验。
5. 固定规模下最小共享任务/动态扰动场景与统一执行baseline，先证明方法正确性，再证明性能。

本轮仅新增本报告并对TASK_PROGRESS/REPORT_INDEX作必要摘要和导航追加；不重写历史报告，不修改生产/测试/配置/模型/资产/依赖，无测试、仿真、训练、checkpoint或Git写操作。提出的完善和实验均未实施，Phase B CLOSED保持。

文档与工作区检查：12个指定章节齐全，报告43个相对文件链接均存在，新增两处导航目标存在；两份导航文档的限定范围 `git diff --check` 通过。开始时196个既有变更/未跟踪文件中，除本轮允许追加的TASK_PROGRESS和REPORT_INDEX外，其余194份前后SHA256一致，无缺失；工作区仅新增本报告，HEAD/branch/index保持。这里的文件/链接检查是文档静态核验，不是测试或仿真，也不把相对HEAD的既有大段diff计为本轮修改。

## 辅助证据对应表

| 结论/检查项 | 文件位置 | 关键字段/定位 | 用途与限制 |
|---|---|---|---|
| 当前源码事实 | 第2.2节S01–S30链接 | 具体类/函数与当前行号 | 静态分析，不能代替运行 |
| 生命周期与旧反馈边界 | [adapter测试源码](../../../../../../test/test_cr12_lifecycle_execution_adapter.py) | test_cancel_release_reclaim_has_new_real_identity_and_no_failed_pair，test_old_binding_after_reclaim_rejected等 | 仅读已有断言，本轮未运行、不新称PASS |
| terminal/GAE目标 | [returns测试源码](../../../../../../test/test_cr12_learning_returns_contract.py) | L30–48真终止/timeout/ordinary cut/跨episode隔离 | 合成测试设计，不是CR12真实TIME_LIMIT |
| Phase B历史关闭 | H01链接 | A/B transaction、checkpoint连续性、T2边界 | 历史验证，不重跑、不重启阶段 |
| CR12真实数据/更新 | H02链接；本机 `logs/scan_assignment/20261010_cr12_learning_l3/attempt_01/result.json`、`supervisor_result.json` | admission T907/K8、strategy NOT_EVALUATED；supervisor FAIL/one false check | 直接只读历史产物，logs未打包/未提交 |
| 固定共享转交 | H03/H04链接 | 原FAIL无R；后续复测clear→R→新Claim→C | 同时保留失败与通过，限定case |
| 当前移动支持边界 | H06链接 | bare Fabric-off目标协议；CR12挂载未证 | 防止把参考例通过当整机移动通过 |
| 正式实验缺口 | H07链接 | E1–E6、NOT_EXECUTED/NOT_AUTHORIZED | 是就绪合同，不是性能结果 |

