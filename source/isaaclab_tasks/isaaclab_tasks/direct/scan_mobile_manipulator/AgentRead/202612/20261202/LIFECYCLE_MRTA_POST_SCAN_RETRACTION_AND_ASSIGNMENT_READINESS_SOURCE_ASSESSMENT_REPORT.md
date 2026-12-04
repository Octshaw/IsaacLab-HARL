# Lifecycle-aware MRTA｜扫描交付、主动收臂与机器人分配资格的源码评估

2026-12-02 · 研究讨论稿 · 基线 `main@92316446` · S5 正式 Native bounded 入口。调查采用当前生产源码、既有测试定义和少量封存记录。文中 **VERIFIED_IN_CURRENT_SOURCE** 表示已沿源码核对，**SUPPORTED_BY_EXISTING_NATIVE_DATA** 表示指定旧运行中实际发生，**RESEARCH_DESIGN_PROPOSAL** 表示符合已确认研究语义的候选，**UNVERIFIED_HYPOTHESIS** 表示尚无对应执行或对照证据。

## Part A　结论与论文中的两个事件

**扫描交付时完成任务，旧 Pair 的收臂经反馈确认后，机器人恢复接单资格。** 这两个事件可以共享现有运动与学习骨干，但当前正式入口只实现了前一个事件。关键改动在三个交接点：旧请求退役时保留哪段运动的身份、下一 OPEN 以何种资格允许 Claim，以及最后一次扫描交付后由谁继续推进物理时间。

| 研究问题 | 调查结论 |
|---|---|
| 扫描成果何时算数？ | **VERIFIED_IN_CURRENT_SOURCE**　同一请求获得有效数据、确认 OFF，并保持到完整 D12 末，由 Authority 提交 Complete。该次事务结束旧 ownership 并增加原机器人的完成数。奖励引用这次提交，执行收据及 Camera/Adapter 退役有明确的后续顺序。 |
| 旧实现什么时候收臂？ | **SUPPORTED_BY_EXISTING_NATIVE_DATA**　R16 的 19 笔交付都在相同 Physics post 的下一 OPEN 出现该机的新 Claim。代表例中 r2 先完成 global23，再领取 global21，才启动来自 global23 的 departure。706 个 interval 后它已具备运输构型，仍因 global21 目标侧被挡而等待。收臂就绪和新路线通行可以分别观察。 |
| 哪些部分需要改？ | **RESEARCH_DESIGN_PROPOSAL**　保留既有 Authority 对任务的 Complete 和既有 Pair departure 运动。旧请求正常退役后，由现有每机 Slot/session 负责可追溯到旧交付的尾段。下一 OPEN 以同一份就绪事实约束 Actor 行和所有正式提案的裁决。无新任务时也推进收臂，结束后维持已验证的构型。 |
| 对第一篇论文有什么影响？ | 任务覆盖率和交付奖励锚定扫描交付，机器人工作量延伸至实测 Ready。最后扫描时间与全队必要收臂完成时间成为两个可观测量。**UNVERIFIED_HYPOTHESIS**　提前收臂可能改变合法决策出现的时刻、同伴占位、等待及策略行为。幅度、方向以及对其他布局的适用性均没有新运行证据。 |

下文的 P2 是 Authority 发布的任务与机器人状态。OPEN 是下一次分配读取该状态和物理快照的边界。DVM（decision-valid mask）指示每台机器人当拍是否产生 Actor 决策样本。D12 是 12 个真实 Physics interval 组成的团队业务块，120 Hz 下对应 0.1 业务秒。

后续名义站内时间可按本任务计入定位、测量、必要稳定/交付与收臂，Claim 到交付、交付到 Ready 两段可分别核对。按已确认的研究定义，运输部分以忽略动态同伴的静态可行路径为依据，实际等待单独计时。这次调查停在作业周期与资格的接口，估计器、路径缓存及 Observation 字段留待后续研究。[已有 Observation 源码评估](LIFECYCLE_MRTA_OBSERVATION_REPRESENTATION_AND_SPATIAL_AWARENESS_SOURCE_ASSESSMENT_REPORT.md)

## Part B　当前的 Complete、请求退役和下一次 Claim

**VERIFIED_IN_CURRENT_SOURCE**。正式 bounded 学习入口由 `run_cr12_native_bounded_training.py::_optimize`、`NativeTrainingHost.start_episode` 接入 `MultiRobotRuntime`。每个完整业务 D12 跨 12 个已执行的 120 Hz interval。图中 OPEN 之后的两个分支适用于普通非终端路径。图里的“前一 D12 末”和“下一 OPEN”可共享同一实测 Physics post，但具有不同的业务顺序。[正式入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [Native host](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py)

```mermaid
flowchart TD
    A["任务 j 定位到位，Camera ON"] --> B["接收对应请求的新鲜 RGB-D，保有 custody"]
    B --> C["确认 OFF，在扫描位保持到本 D12 末，取得最后反馈"]
    C --> D["Authority 提交 Complete，清 owner，更新完成计数及机器人状态"]
    D --> E["结算该 D12 的 Reward，确认交付 receipt"]
    E --> F["交付回调，退役 Camera 请求与 adapter binding。Slot 保留 session 和 receipt"]
    F --> G["非终端下一 OPEN 取 P2、物理快照和 Station 约束，产生 mask / DVM"]
    G --> H["无新 Claim：若已有退役 session，保持原关节参考"]
    G --> I["若新 Claim k 获准，建立 k 的 binding 和 Camera 请求"]
    I --> J["后继发车检查。超出运输包络时，按 j 的 waypoint 收臂"]
    J --> K["按实测构型检查 k 的路线，准入运输或保持等待"]
    I --> L["已在运输包络时直接进入路线检查"]
```

### B.1　同一交付的三个时刻

1. **取得有效测量并关闭相机。** Runtime 在定位后的外层服务请求 ON，从对应 owner 获取帧并核对 render product、camera prim 和本次请求身份，保存 custody、让请求接受该帧，再请求 OFF 并保持扫描端姿态。Owner/FSM 确认 `SUCCEEDED_OFF` 后，session 使用当前 D12 剩余的真实反馈拍数完成尾段保持。它在 `STOPPED`、无待反馈命令、精确到达结束 command ID 时执行 `complete_request`，session 进入 `REQUEST_COMPLETE`。此时尚须有 Authority 的业务结算。源码为 `MultiRobotRuntime.after_outer_update` L1684–1733、`MultiRobotArmSession.complete_request` L319–324、`MultiRobotCameraTeam.accept_snapshot/request_off/prepare_completion` L192–220、291–305。[Runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [Arm session](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [Camera](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py)
2. **在完整 D12 末提交 Complete。** Bridge 先关闭该机器人本次任务的后续写权限，核对共同边界、OFF、无 pending、持续 hold、数据归属及版本，把 custody 复制为独立持有的交付数据。在 camera completion guard 内，Adapter 记录原 binding 的 pending result，Domain 将逐 robot–task 的 C/R/F/U 事实交给 Authority。Authority 在同一结果中把 j 置为 `COMPLETED`、清空 owner、把已归属的完成数加到原机器人，并重新推导 robot state。成功完成时 `released_tasks[j]=false`：这里清空所有者。普通 `TASK_RELEASED` 用于另一个、使未完成任务重新可选的业务事件。完成归属及后续所有权都是由提交前后的 P2 进行核对。[Bridge `_finish_block` L605–668](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [Domain `_finalize_physical_transition` L1415–1466](../../../assignment_event_profile_runtime_domain.py) · [Authority `derive_candidate` L1662–1737、事件 L2000–2028](../../../assignment_lifecycle_transaction_runtime.py)
3. **结算奖励并退役原请求。** guard 结束后，bounded 学习账本在本 D12 末消费刚提交的 Authority result，以旧 owner、C 事件及唯一消费键核对完成增量。Bridge 再调用 `ack_authority_deliveries`，以原 binding/pending、更新后的 owner=−1 和 C/R 结果生成执行交付收据。随后执行交付回调，Camera 先凭收据退役，Adapter 再清理该机 binding/pending/delivery slot。实际序列是“合格数据已持有 → 权威确认交付完成 → 生成收据及保存/记录”。磁盘写成功不是触发 C 的前提。保存或退役出错可能中断后续链，既有 C 和 custody 有独立记载。本次 Arm 请求已经完成，同一台机器人的 Arm session 继续存在。`_save_delivery` 保留 `s.delivery`，Runtime 记 `task_history`、清 `s.binding`，并保留 session 中的上一任务身份、控制器与末反馈。[Bridge L669–705](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [Adapter `ack_authority_deliveries/retire_request` L568–611](../../../assignment_cr12_execution_adapter.py) · [RewardLedger L190–248](../../../assignment_cr12_learning_contract.py) · [Runtime L1476–1497、1721–1755](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

### B.2　下一次分配与离站的实际顺序

非终端时，`BoundedContinuousTrainingDriver.run_update` 重新取得刚结算的 OPEN 快照。`capture_learning_bundle` 用 current P2、共同物理边界及各机当前 adapter binding 生成实际域 Observation / 决策。`lift` 投影到容量槽，`select` 仅采样 DVM 真行。映射后的原始提案经同一 OPEN 的 Resolver 裁决，赢家才检查 source、预算、pending、Camera readiness，再提交 Claim 和 effective assignment。以新的 Claim artifact 建 execution binding，Camera 绑定新请求，`_new_binding` 设置 `CLAIMED`。同一回合里其他机器人的旧任务仍走各自的 forced continuation。[学习驱动 L42–71、133–149](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py) · [Bridge `_builder/capture_learning_bundle/begin_block` L257–293、337–371、404–435](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [Camera L109–157](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py)

在 S5 的 routed 后继路径，Runtime 在 `_begin_route` 先检查运输构型。若仅原运输包络不包含当前构型，取 `previous=s.session.task_id`，再用新的 `s.request` 和原 receipt 切换 session，查 `departure_waypoints[r,previous]` 并开始收臂。若包络已满足，直接走路线编译与准入。如果本 OPEN 没有新 Claim，`_dispatch_waiting` 把已完成 session 转入 `IDLE_MAINTENANCE`，固定上一已提交关节参考，当前路径不会自行收臂。发车获准后 Slot 进入 `ROUTE`，按提交索引发 Carrier 包。实测反馈确认运输末端，首运还有 `OBSERVE` 窗口，后继到站触发 arm takeover。定位由 Arm session 与监视器推进。测量和 OFF 由 Camera owner/FSM 及 Runtime 推进。P2 仅给任务生命周期与占有者，不能用它的枚举逐拍替代这三套执行事实。[Runtime `callback/_new_binding/_begin_route/_begin_arm/_dispatch_waiting` L839–870、881–894、938–996、1042–1084、1794–1803](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [Arm `enter_idle/begin_transport_hold/start_departure` L326–369、387–397](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py)

**同步边界。** 用户定义把有效交付、j 的完成归属和 j 永久退出本 episode 的候选集合联系在一起。当前合同把 C、owner 清零和完成计数合成一次提交。奖励与收据必须引用该提交，旧请求在真实收据之前不得退役。产生新 Claim 的资格、前一项收臂和后继运输则可以有各自时间。现实现把四态 robot state 与本次 Authority 结果一同导出，并允许下一 OPEN 立即采样。这是当前分配语义，可以在完成事务之外另行表达 Robot Ready。Arm/Camera/Adapter 退役有顺序，不能把它们的日志时间当成同一原子操作。[交付后保存失败及迟到回调的原有测试 L185–206](../../../../../../test/test_cr12_multi_robot_bridge.py)

## Part C　已完成任务与未就绪机器人的表示边界

**VERIFIED_IN_CURRENT_SOURCE**。Authority 的四个机器人状态描述业务占有、候选需求及健康性。`derive_candidate` 先按“AVAILABLE、无 owner、该机器人无 failed-pair”判断有无待分配工作，默认 `WAITING_FOR_TASK`，有工作置 `NEEDS_ASSIGNMENT`，拥有一项活跃任务置 `EXECUTING`，最后应用独立的 unavailable/recovered 边。这个第一层判断尚未加入静态 Pair 许可或动态 Station 冲突。`InitialClaimDeriver.derive_candidate` 在合法新 Claim 后也会重算整队状态。P2 可以在 Complete 边界产生 `ROBOT_NEEDS_ASSIGNMENT` 事件。即使后续采用执行就绪量，该旧事件仍只表示任务域出现需求，不能直接作为物理收臂完成时刻。[Authority L1609–1649、1709–1737、2125–2146](../../../assignment_lifecycle_transaction_runtime.py) · [Claim 派生 L692–765](../../../assignment_initial_claim_runtime.py)

| 必须区分的事实 | 现有来源 | 对新增 Claim 的实际含义 |
|---|---|---|
| j 已完成且 i 无占有 | 任务 `COMPLETED`、owner=−1、历史交付 receipt | j 排除在后续 Claim 之外。i 还须满足机器人状态、候选合法性与执行条件。 |
| i 正常，仍须收臂 | Runtime 有 session、receipt 和原 Pair waypoint。当前没有独立的收臂期分配资格输入 | 四态不能独立表示“有候选、无 owner、健康、仍须收臂”。`EXECUTING` 行要求恰有一项活跃 owned task。 |
| i 故障/资源不可用 | `UNAVAILABLE`、不可用与恢复事实。当前正常完成必须有 OFF/hold/资源健康 | P2 的 U 有业务含义，并可涉及原活跃任务释放。`completed_unavailable` 明确要求实际 close/resource 异常，正常收臂不符合。 |
| i 已就绪但无可选任务 | P2 可为 `WAITING_FOR_TASK`，也可 `NEEDS_ASSIGNMENT` 而 I2 合法集为空 | 已有 forced NOOP 可路由到无新 assignment。之后的 OPEN 重新检查合法任务。这个事实本身不要求运动。 |

来源还包括 `Cr12ExecutionAdapter._active_matches/_idle_matches` L307–335、`_validate_report` L495–555、`assignment_event_policy_evidence._project_common_blocks` L616–621（`robot_available` 只表示非 UNAVAILABLE）和 `seal_current_event_policy_decision_bundle_v2` L563–594、639–665。[Execution Adapter](../../../assignment_cr12_execution_adapter.py) · [政策状态投影](../../../assignment_event_policy_evidence.py) · [决策行合同](../../../assignment_event_policy_decision.py)

**决策可暂停，控制仍需授权。** I2 对真实自由行生成可选任务和 NO_CLAIM。执行中机器人 forced continue 到唯一旧任务。无合法新任务的健康无主机器人可以 forced NOOP，DVM=0，actual forced ID=N，解码为 −1。它不产生行为 logprob，原 Actor 不取样。后两者在执行权限上不同，若继续旧 binding，Adapter 会核查该机仍为 j 的 owner 且 j 仍活跃。若无 binding，`require_idle` 允许的是无 pending 的健康维护。Adapter 在无绑定的 D12 边界还要求 OFF、持续 hold、无 pending data、空 goal/capture ID。Runtime 当前对无 binding 直接把 `holding` 取为 `source_valid`，其前提是当时允许的空闲/维护模式。有效 getter 无法单独证明一条新收臂轨迹安全完成，因此仅返回 forced NOOP、复用“空闲”标签或仅改变 Slot.phase 都不能建立新运动的完整证据。[动作映射 L110–145、173–197](../../../assignment_bounded_policy_actions.py) · [Bridge L537–552](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [Adapter L366–391、498–515](../../../assignment_cr12_execution_adapter.py) · [Runtime L615–626、1277–1295、1461–1472](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

**RESEARCH_DESIGN_PROPOSAL**。优先在已经存在的每机 Slot/session 中保留带旧 receipt 来源的执行尾段事实，在新 OPEN 封存时派生逐机的正常接单资格，与 P2 的 task demand、Pair 静态许可和 Station 阻挡各自保持清晰含义。收臂未完成的无主行输出已有 forced NOOP/DVM=0。其他机器人的合法集不受该行门控，但仍受该机真实几何影响。达到既有收臂标准时记录该机 Ready 的实际 post，首个可分配 OPEN 再按当拍候选确定 DVM。“Ready 且无合法任务”仍为 DVM=0。正式入口在旧结果 append 前就封存 successor decision，收臂上下文须在该捕获之前反映正确状态。[连续驱动 L133–149](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py)

同一个 ready 事实要被采样资格、容量映射前的真实行及 Resolver 使用。目前 `capture_decision` 会保存/校验 `available_mask`，而 `resolve` 对 NEEDS_ASSIGNMENT 的非 NO_CLAIM 提案会单独复查 task/owner/failed/feasible/spatial。该段没有将 `available_mask` 单独作为拒绝条件。`_begin_block` 的 `motion_ready/hold_verified` 取 `s.source_valid`，在提案采样、Resolver 选出赢家之后才检查，失败走异常。两处现状说明，仅在采样之后拒绝不适合上线的提案或简单复用 preclaim 布尔都不够。应让 bounded HAPPO、Nearest/其他可比较入口及生产仲裁使用同份 OPEN 资格。否则学习方会留下不该存在的 Actor 样本，或外部提案仍然可能获准。无需将执行尾段伪装成空间阻挡、failed-pair 或机器人故障。[Resolver `capture_decision/resolve` L484–510、593–631](../../../assignment_event_proposal_adapter.py) · [bounded 交接 L245–277](../../../assignment_bounded_policy_actions.py) · [Runtime `_begin_block` L913–921](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [Bridge `begin_block` L404–425](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py)

可以先保持 P2 四态与原 Actor/Critic 数值列，用执行上下文解释“当前不能领取”的原因。这样网络不能直接读取同伴正在收臂，物理上相近的帧还可能对应不同就绪性。若论文要求策略利用这种差异，后续 Observation 研究需再决定公开什么。若要求绕过正式 Resolver 的直接 Claim 调用也必须从 Authority 自身识别 Robot Ready，单改一处状态赋值不足：独立候选校验、其他人 Claim 时的整队状态重算、Adapter 无主行许可及枚举编码都依赖现合同。可将这种更强的 Authority 保证作为另一个方案讨论。[候选交叉核对 L2239–2281](../../../assignment_lifecycle_transaction_runtime.py) · [直接 Claim 校验 L692–765](../../../assignment_initial_claim_runtime.py)

## Part D　现有 departure 能否提前到交付之后

**VERIFIED_IN_CURRENT_SOURCE**　 可以复用旧任务专属收臂目标、实测起点参考、六轴写入/回读和到位监视器。当前可调用的入口需要已领取的下一项任务，结束后又自动进入该任务的运输流程。把同一个函数移到 Complete 回调无法实现无绑定收臂。

| 环节 | S5 当前执行事实 | 主动收臂的最小接口影响（候选） |
|---|---|---|
| 触发与目标选择 | `MultiRobotRuntime._begin_route` 先要求当前 binding 的 task-write 权限。routed 场景已有后继 Claim、`requests_started>1`、检查运输几何仅报 `original_envelope_not_contained`，且处于持有交付凭证的交接边界，才按 旧 `session.task_id` 查 waypoint。若运输包络已满足，可直接规划运输。 | 在成功交付的物理边界保存本机器人与旧 Pair 身份、receipt 引用及当前实测源，独立发出同一收尾段。交付时已处于运输构型的特例，仍要明确哪种旧 Pair 实测端点证据可以认定收臂已经完成。现有绕过 departure 的发车分支只能证明当时满足运输构型条件。 |
| 参考与控制 | 场景实例化时按当集 local→global 映射把池中各 Pair 的 `plan['departure']` 写成 `departures.json` 的 `r{robot}_t{local}`，覆盖许可 Pair 并校验为有限六维向量。扫描 Station 和 endpoint seed 分别保存。例如 R16 的 r1/local10 对应 global47，应取该机在 global47 的六关节离站 waypoint。运行时用它在实测 AGV 坐标上正解 scanner 目标，再以该 waypoint 为既有限域 IK 的初值，同实测 q0 构造 `ActualStartReference`。Servo 按既有时间律产生 q/dq。执行端逐拍 prepare、提交、回读、observe。 | 上述数学输入无需下一 Station、扫描位姿、下一任务 IK seed 或 Camera 请求。保留同一模型、参考、控制器、速度/加速度约束。waypoint 数字是目标来源，实际到位须由反馈证明。 |
| 到位与端点 | `start_departure` 设 `segment_kind='DEPARTURE'`，同一监视器以实际 scanner 位姿与关节速度确认稳定。现有 final phase 原判据含位置误差 ≤2 mm、角误差 ≤0.25°、最大关节速率 ≤0.01 rad/s、连续至少 121 个样本且跨度 ≥1 s。`resume_transport` 还检查同拍最后反馈且无悬空命令，锁存当拍实测 q。运输前仍消费实测包络。特定路线拒绝后的延迟 WAIT 交接另有当前到位/停车要求。 | 达到选定 Ready 条件后锁存真实端点，以现有固定关节保持运行到下一次 OPEN/合法 Claim。保留路线启动/拒绝各自适用的包络、停车和实测交接，不把某个 WAIT 分支的条件扩展到所有 Ready。 |

[实例生成与 Pair 映射](../../../../../../../../scripts/environments/_cr12_surface_instances.py#L59)、[实例合同](../../../../../../../../scripts/environments/_cr12_surface_contract.py#L166)、[global47 原始表](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v2/pool.json)、[绑定与运输触发](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L938)、[ArmSession 的实际入口](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py#L342)、[实测起点参考](../../../../../../../../scripts/environments/_cr12_reselected_control.py#L64)、[S5 PointToPointMonitor 的选择](../../../../../../../../scripts/environments/_cr12_demo_reference.py#L60)、[稳定确认](../../../../../../../../scripts/environments/_cr12_pose_control.py#L589)。

**源码中的所有权耦合。** `_new_binding` 已经装入新的 request。第一次调用 `begin_transport_hold` 时验证该 request/goal、检查旧任务退役、归档旧身份、增加 request 序号，并清除旧扫描到位/保持跟踪。随后 `start_departure` 要求正处于该新运输段第一条命令之前。结束后 `_dispatch` 重新调用 `_begin_route`，按新绑定任务编译和 launch。路线被拒可以转入该绑定的 `WAIT_CONTINUATION_ROUTE`。这条 WAIT 依赖真实后继任务及交接，不能表示尚无任务的正常等待。已有 `enter_idle` 来自终态请求且取最后提交参考。提前触发应在现有 ArmSession 内区分退役扫描和仍在运动的臂，保留旧 Pair/已消费交付凭证与局部段标识。使 `observe` 原扫描 `historical_positioned` 的保持检查随扫描段封存，使收臂起点、监视窗、实测终点和后续持位都归属这次收尾。将运输计划及 Carrier 提交留给以后实际接受的绑定。[ArmSession.prepare/observe](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py#L150) · [旧请求终态、idle 与新运输](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py#L319) · [运行时派发](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L1252)

**无绑定执行和 D12。** `require_task_write` 要求当前 A_k/活动 binding 与 Authority 一致。`require_idle` 已允许在无 binding、无待交付结果时维持本机写权，但现有 maintenance context 的摘要只绑定固定 q，`prepare` 也只给出该 q 与零 dq。正式 Drive 的逐机器人单写者以及 prepare/commit/readback 可复用。该段需在当前 A_k 取得仅限本机收尾的执行许可，不能凭旧 binding 写入。Camera tick 已跳过 departure，外层在无绑定时跳过 Camera 推进。退役 Camera 的 OFF/无待交付数据边界可保留。Adapter 形成 `build_report` 后，Domain 在提交前调用 `_validate_report`，要求无绑定行通过 OFF、holding、continuous_hold、资源健康、无 pending，且 `_physical_boundaries` 把无绑定机器人的 `holding` 直接设成 `source_valid` 并默认标记 `scanner_task`。最小适配须让运动中的合法收尾行也可封闭该 D12，如实表达当前反馈、命令归属、Camera OFF 和无待交付数据。现行 idle 证明不足以证明正在运动的这段，也不能让 Actor forced NOOP 冻结物理臂。[Bridge 写入许可](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py#L530) · [context 生成](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L615) · [Formal Drive](../../../../../../../../scripts/environments/_cr12_formal_servo.py#L144) · [边界生产者](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L1461) · [边界消费者](../../../assignment_cr12_execution_adapter.py#L499)

## Part E　空间协调、学习、奖励与 Episode 终止

### E.1　释放 Station 以后的真实占位与路线协调

**VERIFIED_IN_CURRENT_SOURCE**　 OPEN 的 `CR12SpatialAllocation.snapshot` 按当前活跃 binding 重建 accepted Station reservation。旧 binding 退役后，下一份快照即撤去该 Station 预留。物理占位使用另一份输入。Runtime 在统一物理 post 采集每台机器人的 AGV、各 link 和关节实测，更新源、实测几何及待回读命令。只要队内存在待选择行，分配检查仍用同伴实测几何筛 Pair。每拍联合安全检查覆盖各机实测、候选 FK 中点/终点的混合组合及跨机/Carrier 干涉。几何本身无需活动绑定。收尾占用的区域随实测运动变化，释放逻辑 reservation 并不会抹去实体。其他合资格行可照常提议。已绑定同伴可继续运输、扫描，两者仍受其原有可选 Pair、路线与当拍几何约束。[空间快照](../../../../../../../../scripts/environments/_cr12_spatial_allocation.py#L93) · [全队采样](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L808) · [联合候选检查](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py#L239)

**路线预测的范围。** `TeamRouteAdmission` 对 ROUTE 同伴使用剩余 Carrier 路线，其余阶段使用同拍实测占位及适用的短步投影。WAIT 重评输入含同伴阶段、实测 q/dq、link 变换和运输进度。它能消费收尾同伴的当前位置，未提前模拟完整收臂扫掠。**SUPPORTED_BY_EXISTING_NATIVE_DATA**　R16 旧顺序中，r1/global47 在 D12 #599、post 7190 完成，同一 post 的下一 OPEN 为 global93 形成 token 8。后继 binding 下的 departure 到 post 7883 才达标并进入 WAIT，post 8534 发车，等待 651 拍、5.425 s。这个 Native 窄窗支持实测端点保持和受阻重评。同伴正在**无绑定收臂**时的并发执行尚无同等实证。[路线占位](../../../../../../../../scripts/environments/_cr12_route_admission.py#L32) · [历史 Claim](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/claims.csv) · [历史 Complete](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/completion_events.csv) · [R16 保持与发车记录](LIFECYCLE_MRTA_S5_C_R16_OPERATIONAL_PARKING_NATIVE_AND_SUSTAINED_PROGRESS_VALIDATION_REPORT.md)

**RESEARCH_DESIGN_PROPOSAL**　 ① 首段路线的 `_check_wait_progress` 把所有 bound 槽当作需逐一验证的 waiters，只从无绑定槽读取 selectable_count。若无绑定收尾被正确屏蔽、其底盘已停，既有“无活动移动者或其他机会”判定可能提前报 `SPATIAL_CLEARANCE_UNAVAILABLE`。未来 Ready 还可能使该机正常领取并驶离。应让该检查识别健康进行中的收尾。另一个 `_check_unserved_clearance` 已明确要求所有槽处于 INITIAL_AUTHORED/IDLE_MAINTENANCE 才判断全队静止，收尾应发布真实阶段。② 在 R11/R16 的特定后继路线起点受阻情形，`_wait_continuation_route` 只从**当前** `DEPARTING && monitor.reached` 记下 `after_departure`，`egress_candidate` 读取它。若收臂先于 Claim 完成，需要把同机器人、刚结束收尾的实际端点来源带到该交接，再用当前实测条件做原有评估。否则既有窄域起步候选可能失效。不能将所有普通 Ready 等同于已满足该条件。③ 无合法新任务时可继续既有定点保持与实际占位，等待后续 OPEN 重新求合法集。主动收尾能否减少阻塞、改变路权或缩短工期，需新证据。这些源码关系没有要求增加规划器、冲突 Mask 或安全阈值。[WAIT、死锁判据](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L1207) · [全队静止判据](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py#L1811) · [起步候选原适用域](../../../../../../../../scripts/environments/_cr12_route_admission.py#L162)

### E.2　逐机决策资格、团队 D12 与交付奖励

**VERIFIED_IN_CURRENT_SOURCE**　正式 bounded 入口把 `BoundedTrainingEpisode` 安装到 bridge 的 `collection` 和 `solver` 两个端口。每个 OPEN 用同一份 actual decision 取样、解码、仲裁。DVM 在采样前确定，`NEEDS_ASSIGNMENT` 且有合法新任务才产生 policy row，其他实际机器人分别得到 forced continue 或 forced NOOP。容量存储保留历史 mask、原始 proposal/logprob、当拍 effective 与终态身份。Actor 样本条件为 `robot_valid ∧ decision_valid_mask ∧ proposal_present`。强制行保留时间位置，采样证据为 raw=−1、logprob=NaN，协调写入时使用数值占位并标记无样本。Critic 对每个成功追加的完整 D12，从该槽起点的团队状态取值，消费一份团队奖励。即便三机 DVM 均为 0，完整槽仍有价值学习数据。[正式 episode 的 select/complete/advance，第 25–40、57–94 行](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py) · [逐机行分类，第 563–594、639–665 行](../../../assignment_event_policy_decision.py) · [历史与关联，第 267–280、309–371 行](../../../assignment_bounded_policy_history.py) · [Critic 取值，第 73–90 行](../../../assignment_bounded_policy_returns.py)

**RESEARCH_DESIGN_PROPOSAL**　收臂期间应让该机在原 OPEN 上产生“无新 assignment、forced NOOP、DVM=0”的结论，并让同一 OPEN 的所有提案入口遵守同一资格。执行层另以已交付工作周期的身份消费后续控制拍。若只在 Resolver 或执行 adapter 拒绝新 Claim，Actor 仍可能已产生 DVM=1 的行为样本。若只在 Actor 的分布上遮住一个真实行，DVM、合法任务集与权威提交也可能分叉。Ready 在已有运动反馈通过后生效，下一 OPEN 结合当时的合法任务重新判定。其他机器人可保持各自的有效行。旧任务的完成奖励和先前的选取仍对应原 namespace、episode、transition 和权威收据。不用给收臂伪造任务动作或给先前 Claim 补一条样本。完整 D12 的新采集还取决于无绑定收臂的控制写入、反馈、安全检查及次态发布能够正常完成。只在决策元数据和执行上下文表达 ready 可保持当前数值向量宽度。网络因而缺少一个能直接辨认同伴收臂阶段的数值字段。本机动作许可仍可随当拍 mask 变化。若改机器人四态 one-hot 的类别数，或把 ready/phase 加进网络，则涉及新的 observation/schema 身份。

**VERIFIED_IN_CURRENT_SOURCE**　`Cr12TeamRewardLedgerV1.complete_transition` 对齐完整的 12 个 interval、旧 admission 的真实 owner、唯一 TASK_COMPLETED 事件、新 owner=−1，以及当前未重建的 P2/outcome。按 episode/task 对完成项去重，同时校验 transition token 和 authority receipt。有效数据与 OFF 已满足时，奖励结算以同一 D12 的 Authority 完成为依据。后续保存数据、Camera/Adapter 退休、收臂 Ready 都不增加完成计数。在 120 Hz 下，非末态 episode 中单项扫描交付的 D12 为 +0.9996。后续一个完整 D12 即便全部在收臂，只要没有其他交付，团队时间代价为 −0.0004。有其他机交付则叠加当槽真实完成数。团队业务时间每槽计一次，与同时收臂的机器人数量无关。中止的部分拍不能折算成槽。收集到槽与满 K 并完成实际更新，分别记账。[Bridge 的完整块/权威与奖励，第 605–618、649–674、715–723 行](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [Reward Ledger，第 182–257 行](../../../assignment_cr12_learning_contract.py) · [正常交付与 reviewed Critic 的现有测试，第 89–123 行](../../../../../../../../source/isaaclab_tasks/test/test_cr12_normal_completion_reward.py)

### E.3　最后一次交付、物理收尾与学习终点

**VERIFIED_IN_CURRENT_SOURCE**　Authority 当前的定义是 `ALL_TASKS_COMPLETED > NO_FEASIBLE_TASKS_REMAIN > TIME_LIMIT > NONE`。全体实际任务都是 COMPLETED 就是真终止。全部落入终结任务态且包含 TEAM_INFEASIBLE 则可有另一种真终止。暂时缺少可选任务或被同伴挡住都不能单独触发后者。最后一次交付恰在 horizon 时，bridge 的 `will_finish` 先按已有完成数加本槽完成数判断，令 `time_limit_reached = horizon and not will_finish`。当前 success 同拍优先，独立检查还要求最终团队反馈无待配对命令。任务全完成而 episode 原因为 NONE 的 P2 会违反状态不变量。已发布终态后再开业务 transition 也会被拒绝。[Authority 派生与独立校验，第 447–478、1739–1755、1903–1915、2356–2384、2732–2737 行](../../../assignment_lifecycle_transaction_runtime.py) · [Bridge 的 will_finish 与 horizon，第 629–631、662–665 行](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py)

正式 execution-report 分支独立计算 `physical_terminated=(coverage_before ∨ 本槽新完成).all()`，全部交付之后也会持续成立。Authority 的独立校验拒绝 physical_terminated 与非任务终态不一致。[Runtime domain finalize，第 1427–1456、1569–1571 行](../../../assignment_event_profile_runtime_domain.py) · [Authority 一致性校验，第 2399–2416 行](../../../assignment_lifecycle_transaction_runtime.py)

现有系统已经区分四件事。终态先关闭任务写权，结算奖励并确认 C 的收据，执行 Camera/Adapter 退休。成功时 bridge 同一业务边界执行 **logical rebuild**，再复制并 ACK 旧代历史，新增物理拍数为零。尚有未交付任务时遇 TIME_LIMIT，bridge 走保留旧 P2 和剩余 binding 的 stopped-ACK 分支。terminal transport 明确校验这种免逻辑重建的情形为 TIME_LIMIT。正常 bounded runtime 在完成该 D12 时先 parked。driver 获得终态证据后调用 host，host 关闭旧 Stage（检查 stop、source shutdown、相机释放），在同一个 App 创建新物理 episode。collector 将旧转移与新 episode 的未步进 OPEN 对齐。新 Stage 的状态不供旧 episode 超时估值。最终 App 关闭又是独立的资源边界。上述代码均未在 terminal ACK 与新 Stage 之间推进一次有反馈的主动收臂。非 bounded 路径的原 `session.stop()` 也不能作为主动收臂的运动证据。[Bridge reset/finish，第 234–248、678–749 行](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [终态历史校验，第 578–604 行](../../../assignment_event_terminal_transport.py) · [Runtime 的 bounded 分支早于 stop 分支，第 1743–1786 行](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [Host 换 Stage，第 157–199 行](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py) · [driver 跨 episode 追加，第 133–151 行](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py)

**RESEARCH_DESIGN_PROPOSAL**　用两个业务时间戳描述同一批任务。令 `T_scan` 为最后一项权威成功交付的时间，`T_cycle` 为该次交付以及所有仍在收尾的已交付任务都获得实测 Ready 的时间，统一从 episode 业务 origin 计。报告扫描 makespan 和完整作业 makespan，可额外给 Ready 的准确物理拍以及其后可分配/终止的第一个 D12 边界。末拍到 D12 边界的差额要有口径。此处 Ready 指收臂就绪，所有任务已完成时无需凭空产生下一次 Actor 决策。

| 第一篇论文可选择的终点 | 学习与指标含义 | 当前实现的直接影响 |
|---|---|---|
| **以最后扫描交付结束学习，旧场景继续必要收臂** | 通常在 `T_scan` 的 D12 产生 success、终态 bootstrap=0。最后尚余的收臂时间单独计入 `T_cycle` 及逐机占时，不进入旧 episode 的 D12、reward 或 Actor/Critic 样本。以前已在其他任务完成前发生的收臂仍属正常业务时间。 | 可保留任务级 success、奖励公式与历史终态。旧 Stage 的 physical close/replacement 前需保留收尾控制上下文、独立于已关闭的任务写权、继续真实物理反馈，直至按所选协议交接。须协调先行发生的 logical rebuild、旧代收尾证据和新 episode 初始化，明确收尾异常时终态样本是否已成功提交。当前 continuous driver 先进入新 episode 上下文再 append，单有 C/ledger 收据不能证明该完整槽已消费。 |
| **所有扫描交付且相关收臂完成，才结束完整作业 episode** | 最后 C 当槽照常计 +1。余下完整 D12 每槽照常计业务时间并进入 Critic，直到最后一台或多台实际完成必要收臂后的终止边界。全任务已完成的尾段可为全队 forced NOOP，Actor 新样本为零。时间代价纳入完整作业时长，可能改变较早分配动作的长期回报。 | 需允许“全 COMPLETED、仍有待收臂”发布为非终态，并在最后一个 Ready 使同一个 Authority 得出 success。须同步修改终止派生、独立不变量/候选校验及 bridge 的 `will_finish` 和 `stopped_horizon`（现用 `completion_count != N`）等实际消费者。正式 execution-report 消费者也按“旧 coverage 或本槽完成已全满”提交 physical_terminated。需让这条事实与新终止口径一致。只延后 reset 无法实现。若 H 到达时所有扫描已交付但仍未 Ready，应将“覆盖已满”与“完整周期在 H 内完成”分别报告。如选此目标，可把前者按 TIME_LIMIT 截断，保留收尾事实，从旧代末态 bootstrap。Ready 恰在 H 当拍时的优先级需按约定一致派生。不得补齐虚构尾拍。 |

覆盖积分按 C 的原始时间戳计算。对统一固定窗 `W`，可沿用 `∑ max(0,W−t_complete)/(N·W)`，同一组 C 时间戳与同一 W 下两种终点定义给出同一 AUC。若分别用 `T_scan` 或 `T_cycle` 归一，全覆盖后的驻留会改变分子与分母，即便所有扫描时间一致，得到的归一化数值仍可不同。公平对照要预先说明固定窗、终止早于窗时是否延用最终覆盖及超时删失。两种 makespan、行政观察窗与真实业务 horizon 分列。若学习目标沿用“尽早交付扫描”，优先讨论第一案并单独公布完整作业时长。若要让奖励覆盖最后一次收臂成本，则第二案与目标一致，须明确修改成功定义。两案当前都缺少最后收臂的 Native 验证。[既有 AUC 计算，第 197 行](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/repro/review.py)

### E.4　终端旧状态、K256 与 checkpoint

**VERIFIED_IN_CURRENT_SOURCE**　TIME_LIMIT 由最后一个完整 D12 的 pre-reset 物理快照及旧 episode 最终 P2 构造 Critic sidecar，按旧实例的映射投影，bootstrap 后切断跨 episode 的 GAE 递推。真正成功终止使用零 terminal bootstrap。普通非终止 K 末使用下一 OPEN 的值。若将收臂放进学习 episode，H 到达时尚在收臂的时间只计到 H。已交付任务仍为 COMPLETED。在不扩展 Observation 的分支，旧 Critic 数值可能不能辨认收臂进度，属于状态可辨识性的限制。若后续显式加入进度，timeout 需要同一末拍、同一旧 cycle 的数值，不能从新 Stage 取值。[终端 sidecar，第 487–515、598–640 行](../../../assignment_event_terminal_critic_sidecar.py) · [freeze_returns，第 92–138 行](../../../assignment_bounded_policy_returns.py) · [现有同拍优先级与最后一槽测试，第 69–149 行](../../../../../../../../source/isaaclab_tasks/test/test_cr12_horizon_last_slot.py)

K=256 是优化窗口，episode 可在其中结束并接新 episode。只有完整采集且完成 reviewed S10 的更新可以发布优化 checkpoint。末条消费记录的 termination_reason 决定 `episode_active`，末条记录只要仍含活动 episode，类型即为 `optimization_state`。该边界上全部 episode 均已终止时才可写 `strict_boundary`。因此扫描末槽及尾段 Ready 跨 K 时，两种研究终点可能生成不同的 active 标志及中断统计。checkpoint 记录优化器/进度和来源，恢复时显式从未步进的新 episode 重启，未完成的实体收臂不在 checkpoint 中接着执行。只做执行资格调整并不自动改变张量宽度。只凭形状或能够读入旧权重也不能认定实验仍使用原 MDP、原终止协议。R16 的 1800 D12 为行政评价截止，历史 #1800 的 episode terminal=false。S3-C 的另一已封存实例在 #788 四项均完成、terminated=true、truncated=false、ACK=1。其 78.8 s 为原扫描完成口径，未测新的完整作业 makespan。[优化边界，第 188–209、220–245、260–274 行](../../../assignment_bounded_policy_checkpoint.py) · [优化脚本，第 179–199、243–248 行](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [S3-C 实证](../../202611/20261130/LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md) · [R16 历史评价](LIFECYCLE_MRTA_S5_C_R16_OPERATIONAL_PARKING_NATIVE_AND_SUSTAINED_PROGRESS_VALIDATION_REPORT.md)

## Part F　哪些失败可以 Release，哪些结果必须保留

下表前两列按 **VERIFIED_IN_CURRENT_SOURCE** 给出现合同，最后一列为 **RESEARCH_DESIGN_PROPOSAL**。其中 Ready 指作业尾段经实测完成。成功接到下一任务还取决于当拍候选、提案及仲裁。

| 边界 | 现有处理能力及条件 | 按主动收臂语义处理 |
|---|---|---|
| 扫描有效交付前发生执行失败 | S3 指定场景的原任务定位段 `ARM` 在原 deadline 末拍出现指定 TIMEOUT，可进入取消保持、确认 OFF/无数据，由原有效 binding 在 D12 末提交 Release。failed-pair 另有固定反馈数、前后参考及误差证据，普通取消不自动产生 F。S5 正式场景没有启用 S3 的 `arm_deadline_v1`。 | 保留该配置原有的 Release、failed-pair 和后继合法接手。仅在原合同允许的场景及条件下产生相应事件。Camera 已取得数据时，不能再走无数据取消路径。 |
| 扫描已 Complete，仍在正常收臂 | 已完成任务永久退出本 episode 的待领取集合。旧 owner 已清除。当前无主控制仅覆盖已授权的维护/保持。 | 保留 j 的 C 和收据，逐机暂停新 Claim，旧 Pair 的收臂继续接受真实反馈。其他机器人的正常业务可以按现有空间保护推进。 |
| 已交付后收臂或其反馈失败 | 控制器/监视器和 Runtime 有首故障、停止后续业务写入、保留最后 outcome 与部分 interval 的路径。Adapter 的 Release 需要活跃 owner。S3 指定的取消转换只接受 `segment_kind=='ARM'`。 | 留下“j 已交付、i 收臂失败、无 Ready”三项事实，保留原收据、已有数据和故障位置。按原故障路径交还执行控制。安全保持只在反馈与原保护仍能证明它有效时成立。不得据此重新开放 j、生成旧 Pair 的 Release/F、取消成功数据或补发奖励。 |
| 收臂时到达业务 horizon | 已开启的最后一个完整 D12 仍须结算。若该槽在 H 以 TIME_LIMIT 截断，则从旧 episode 末态取 bootstrap。真终止与 TIME_LIMIT 有不同的历史与 ACK 处理。行政截窗也可能没有 episode terminal。 | 若按扫描终止，以旧终态记录覆盖，终态以外的物理收尾单列。若按完整周期终止，在 H 仍未 Ready 的机保留已交付和未完成收尾事实，以约定的 TIME_LIMIT/horizon 同拍优先级处理。只记实际执行的 interval。 |
| 收臂完成但当拍无合法新任务 | 无主健康机器人已有 fixed-reference idle、Camera OFF、真实占位、forced NOOP。新 OPEN 会重新判断任务和空间条件。 | 记录一次实际 Ready，保持就绪构型。Ready 可早于任何有效 Actor 行。后续出现合法候选时正常进入分配，等待期间仍更新几何。 |

失败证据需要能回答三件不同的事：Authority 是否已提交 C，原数据/摘要及执行收据保存到了哪一步，这一 D12 是否已进入 Collector 或优化。Bridge 允许在 C 和 receipt 之后发生保存/退役失败。`_save_delivery` 按记录模式保存原始数据或摘要。可保留已提交的业务事实，不能用它推定后续回调、数据导出或学习消费已经成功。原故障路径保留 first failure 和 partial intervals。跨越异常的残块不能拼成完整训练样本。[S3 源码选择与默认值](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [默认 scenario 字段 L245](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py) · [监视器分流 L282–297](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [Adapter L144–167、406–438、495–556](../../../assignment_cr12_execution_adapter.py) · [Bridge L678–705、752–776](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [Runtime L380–439、1476–1522、1788–1792](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

## Part G　历史交叉核对、最小修改与待决定事项

### G.1　同一物理边界内，业务事件仍有顺序

**SUPPORTED_BY_EXISTING_NATIVE_DATA**。以下是已有运行中的事实。R17 的时序是对 R16 同一条旧轨迹的离线还原。

| 已有样本 | 能核实的顺序 | 对本研究的含义 |
|---|---|---|
| R16，r2，旧 local17/global23 → 新 global21 | 旧请求 token 11 在 post 12364 ON，12367 取得数据、请求并观察到 OFF。12374 结算 #1031、生成收据并交付。在同一 post，事件序号依次为 1908777（块末）、1908779（旧数据交付）、1908785（后继路线留待实测构型）、1908788（新 Claim token 15）、1908791（新 binding）、1908792（#1032 OPEN 的 block begin）、1908795（从 global23 开始 departure）。13080 已有运输构型，因 r0 位于目标侧进入有绑定的 WAIT。 | 旧实现把这 706 个 interval（约 5.88 业务秒）的旧 Pair 动作放在新 Claim 之后。新方法会推迟 r2 的下一次**可选** OPEN。无法从此轨迹推出新的赢家或 global21 的等待是否消失。 |
| R16 全窗及 R17 的另一个阻挡 | 以 robot、post 相等且后继 block=完成 block+1 联结两份明细，19 笔交付各恰匹配 1 次该机新 Claim。另一例为 r0 的 global35 在 post 13814 完成，接 global107 后到 14534 进入 WAIT。当次非学习评价在 180.0 业务秒交付 19/50，episode terminal=false。 | 同拍接单是该次观测结果。R12 的旧尝试说明停车可能中断后续观察，R16/R17 才提供这里使用的交付、离站与阻挡顺序。它们都没有执行“无下一 binding 的主动收臂”。 |
| S3-C，r2 合法等待后接手 r1/t2 | r2/t3 于 post 2882、#240 完成，至 4070 才领取 t2，中间相隔 1188 个 interval（9.90 s）。r1/t2 在 4059 发生指定定位 deadline 失败并无数据 OFF。4070 的 #339 结算 Release 及唯一 failed-pair(r1,t2)，#340 的 OPEN 由 r2 新 token 接手。r2 在 7706 交付 t2，最后 r0/t1 在 9458 完成，#788 正常终止。 | 无 owner 后可能等待多个 D12。失败接手的对象是未交付 t2。r2 已交付的 t3 保持完成。这个过程只验证了原等待、释放和重分配。 |
| R9 正式学习 | 9 个真实交付槽各结算 +0.9996，5 次完成与原领取跨 K。采样得到的 NO_CLAIM 可以是有效 Actor 行。强制行没有该样本。 | 奖励归实际交付 D12。旧 Claim 及其行为概率按原槽保留。采用新语义后不能把 forced NOOP 或 Ready 记成一次新决策或另一次成功。 |

R16 轻量明细可按 capture_id 和 post 对齐。其中 post 是源 Physics 索引，业务秒需要减去本次业务 origin。[交付事件](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/completion_events.csv) · [Claim 明细](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/claims.csv) · [同请求的 Camera/交付事件](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/delivery.json) · [R17 同拍有序记录](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/blocking_timeline.csv) · [R17 主报告](LIFECYCLE_MRTA_S5_C_R17_SPATIAL_BLOCKING_AND_TASK_ALLOCATION_OPPORTUNITY_ASSESSMENT_REPORT.md) · [R12 历史停车边界](LIFECYCLE_MRTA_S5_C_R12_NATIVE_EGRESS_AND_SUSTAINED_TASK_PROGRESS_VALIDATION_REPORT.md) · [S3-C 代表案例](../../202611/20261130/LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md) · [R9 第 109–125 行](../20261201/LIFECYCLE_MRTA_S5_C_R9_ROUTE_AWARE_NATIVE_ON_POLICY_LEARNING_CONTINUATION_REPORT.md)

现有测试源码给出可沿用的原合同例子：没有精确收据不能退役、已有 C/ACK 后局部退役失败仍保留数据、旧代或非 owner 的 binding 被拒、未达真实 departure 端点时不能改为保持、一个机器人释放时同伴仍可完成，以及正常成功和 timeout 的 bootstrap 差别。它们覆盖的是旧接口。本次只阅读了相关用例。[Adapter 退役/异常/终态用例](../../../../../../test/test_cr12_lifecycle_execution_adapter.py) · [departure 到保持](../../../../../../test/test_cr12_departure_wait_handoff.py) · [S3 原恢复与收集](../../../../../../test/test_cr12_s3b_recovery.py) · [horizon 末槽](../../../../../../test/test_cr12_horizon_last_slot.py) · [S4 运动与扫描长期参考](../../202611/20261130/LIFECYCLE_MRTA_CR12_MOTION_EXECUTION_AND_S4_FINAL_CLOSURE_MAINTENANCE_GUIDE.md)

### G.2　推荐的最小修改面

**RESEARCH_DESIGN_PROPOSAL**。优先保留同一份任务 Authority、同一台机器人的 Slot/session、同一套运动控制和 Reward Ledger。这样旧任务的数据交付身份与后继 Claim 可分别追溯，实验的变化集中在机器人何时可以参加分配。以下按生产调用的先后给出接口交接。

1. **交付到收臂。** 在原收据、保存和请求退役的交接处，从已完成请求保留 run/episode、robot、旧 local/global Pair、claim/capture 或 receipt 的关联、末反馈/控制段身份及原 departure waypoint 引用。区分旧记录的只读身份与当前关节写权限。完成请求只退役一次。相机维持 OFF。就绪状态必须在下一个 OPEN 捕获前可见。初始已可分配的机器人沿用起始实测状态。
2. **收臂到 Ready。** 让已交付、无新 binding 的 Slot 在旧站位开始、推进并结束同一 departure 段。复用原实测起点、IK seed、稳定监视、运输包络、基座停车、关节写入/反馈配对及团队几何。收臂段安全结束时转入已验证参考的保持并记录 Ready post。届时没有候选亦成立。为这种无主运动提供真实边界证据，避免 `source_valid` 冒充静止，避免 `enter_idle` 抢走仍运行的控制段。
3. **Ready 到新任务。** 在同一 OPEN 为每台机器人派生资格，让 mask/DVM、行为采样、Resolver 及新 Claim 的正式调用共享它。旧 j 始终为 COMPLETED，无主收臂行保留实际机器人身份，以 forced NOOP、effective=-1 与团队 D12 对齐。新 binding 只为新任务建立。按当前实测状态编译新路线，并在既有 parked/包络等条件下传递上次已完成 departure 的证据，避免重复收臂或丢失原驶离条件。其他机器人的静态 Pair、Station、WAIT 和几何证据仍按各自真实来源判断。
4. **最后一台机器人的尾段。** 依据 Part E.3 讨论的研究目标，或者让旧 Stage 在扫描终态后物理收尾并独立计时，或者把 pending 尾段纳入同一 Authority 的成功判定，继续完整 D12 至 Ready/horizon。两种方案都要交代最后一个 terminal 样本、旧代证据及物理场景交还的先后。模型与优化 checkpoint 无法单独保存待执行的收臂。

**另一个有实质区别的选择**是在原 Authority 输入/发布中明确加入逐机执行就绪事实，让直接 Claim 事务本身核对。若论文将“所有合法发布的 Claim 均有 Ready 来源”规定为 Authority 级不变量，这种做法的覆盖面更合适。代价在于要同时维护 Complete 与其他机器人 Claim 时的整队重算、候选独立校验、执行 admission、历史关联及兼容说明。增加第五种 robot state 还会牵涉四态编码和依赖它的 Actor/Critic 投影。若只要求正式 bounded 及其比较策略的入口满足约束，可先共用 OPEN 资格、保留四态。结果中须写清 raw P2 的 `NEEDS_ASSIGNMENT` 仍只表示任务需求。两种选择均可复用已有 Authority 与控制器。

### G.3　由 GPT 与用户继续确定的研究口径

- **终止与主指标。** 第一篇的学习目标以最后扫描交付还是全体必要收臂完成计时？按扫描成功定义可与历史覆盖/奖惩口径衔接，按完整周期则最后的收臂时间也进入回报。两种情况都可分别公布扫描和作业 makespan、同固定窗的 Coverage AUC，并明确尾段到达 H 时的归类。
- **Ready 的凭据。** 正常离站已有 Pair waypoint、稳定监视及运输包络。在交付时已位于可运输构型的特殊情形，何种已有实测证据足以认定该 Pair 已收臂？建议沿用原保护明确“已满足”的证据，始终避免把宽松包络、下一目标可通行或出现新任务本身当作 Ready。也需区分准确的就绪物理拍与策略第一次能够使用它的 OPEN。
- **资格对谁可见。** 是只在正式分配入口表达可接单，还是要求任何直接 Claim 都由 Authority 独立核验？后续 Observation 是否应把同伴的收臂阶段/剩余名义时间提供给 Actor 或集中 Critic，可与前一份表示研究一起决定。
- **实验可比性。** 收臂时机改变动作机会与回报轨迹，即使沿用同一网络维度，旧 U8、R9 与 R16 也各有自己的语义与证据范围。若开展后续对照，应说明所选终点、观察窗、场景和分配策略的共同条件，分别考察领取到交付、交付到 Ready、Ready 到新领取，以及同伴同期完成的工作。**UNVERIFIED_HYPOTHESIS**　等待减少、吞吐提高或学习改善都需要该对照才能判断。

本轮交付为源码评估和导航更新。S2–S5 既有工程结论沿用各自验收范围。主动收臂、末任务尾段和新分配语义均停在研究讨论阶段。
