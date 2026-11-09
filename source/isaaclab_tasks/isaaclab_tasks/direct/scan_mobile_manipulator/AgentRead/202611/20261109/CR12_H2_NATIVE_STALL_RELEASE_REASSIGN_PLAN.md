# CR12 H2 原生卡滞恢复案例：执行方案与关键接口 CPU 验证

日期：2026-11-09。状态：**SOURCE＋CPU 设计完成，待用户/GPT审阅；生产接线与原生恢复未实施、未运行。**

推荐唯一案例：固定 E1/M2/N4，若原 nearest/resolver 合法形成 **r0/t0**，在到站后、Camera ON前的 `ARM_POSITIONING` 阶段施加**命令侧定位参考限制**：控制用 q_IK 固定为入段最后已提交关节命令的 joint_2 正向偏置 0.5°，经原 integrator、setter及读回真实提交；WORLD任务目标不变。检测使用原实际末端误差与进展窗口，实际 `NO_PROGRESS` 才结束本次任务推进。r0保持Owner，以最后已提交q建立取消保持参考，沿既有 t0→t1 站位路线退至 `[0.6,-1.25,0.053,0.2]`；当前源、末命令反馈、保持、OFF、无数据及空间退出事实成立后，由原authority Release，receipt后请求退役。原nearest/resolver再决定新Claim；预期r1沿t3→t0，正常定位、fresh采集、OFF后Complete同一任务。

CPU已支持：原进展监视器可区分正常/短限制与持续限制；取消参考可避免“必须先到扫描目标才能取消”的死环；原CR12业务链可提交取消并接回新Claim；既有两条路线具有名义几何支持。**实际移动Camera的ON前取消退役仍是明确缺口**，不是全链已接通。下一轮建议窄接线后仅一次fresh App，目标4个不同任务、一次取消、最多5次尝试；待审预算为17076业务interval、1423 D12、17084 physics、H逻辑142.3s、PLAY15000s/owned15500s。以下数字均不是新授权。

## 1. 依据与当前版本

直接依据：[模型六组预实验](../20261105/LIFECYCLE_STALL_RELEASE_REASSIGN_PILOT_REPORT.md)、[最近原生四任务报告](../20261105/CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md)、[M31/M33局部去重](../20261105/CR12_SOURCE_CHECK_DEDUPLICATION_REPORT.md)、[论文v0.3 IV-A/V-C](../../../../../../../../RAL/Lifecycle_MRTA_Paper_Framework_v0.3_Writing_Final.md)。旧[固定底座共享转交](../../202610/20261009/CR12_CONTACT_FRESHNESS_PRECISION_AND_HANDOVER_RETEST_REPORT.md)和[固定M2/N1方案](../../202610/20261008/CR12_SHARED_TASK_FEASIBILITY_AND_HANDOVER_PLAN.md)仅提供接口线索；它们的稳定WAITING_DATA取消、固定clear位姿及peer park合同不直接移植。

当前正常入口为共享speed_margin_v2加显式W5。最近原生分配是 r0:t1→t0、r1:t2→t3，请求[2,2]；不是CPU模型的r1→r0。该次4C/4delivery/4图像/ACK1、资源PASS与独立 `STOP_UNCONFIRMED` 保留。之后M31/M33、helper grace仅有CPU证据；M32保持。本轮没有再次验收这些版本，也未读历史大raw。

固定 t0 WORLD goal hash：`d2411425508acb4ec8cfb18d9f09592739e6adeeaddbd9eedad49253e37f1a98`。名义合法配对、原目标、nearest、resolver及唯一authority保持。若未来未产生r0/t0定位阶段，记录 **NOT_TRIGGERED**，不强制赢家、不补预先完成历史。

## 2. 唯一扰动与真实反馈

**不能仅冻结原命令。** 当前t1、t0的名义q均为 `[0,0.5,-0.5,0,0.5,0]°`，简单冻结可能已经在目标内。候选偏置由名义FK支持：joint_2再加0.5°时，对t0产生约12.418mm/0.5°误差，超出原2mm/0.25°完成容差，同时低于原3cm/5°发散界。不是扫描目标换址，也不是声称执行器机械失能。

干预从匹配完整binding的首个ARM_POSITIONING命令开始，在该配对每次任务定位中持续有效；不依赖Release、方法标签或预期结果解除。只限制任务定位参考，预先定义的取消保持/载体运输不受此干预，因此允许退让没有自相矛盾。首次偏置基于实际入段last committed q，不teleport、不修改getter、不把未发命令记为已提交。实际原生误差/动力学若先触发其他保护，如实失败，不能为命中NO_PROGRESS关闭保护。

记录四层事实：固定WORLD扫描目标与原 `FrozenPoseSegment.reference`；受限q_IK及真实q_cmd/dq_cmd；原setter调用、readback和commit；下一真实interval的q/dq、root/link/scanner及源身份。注入应在 `_cr12_multi_robot_control.MultiRobotArmSession.prepare:128` 的原integrator之前选取q_IK，不能在原预测/准入后偷换已批准命令。

原 `PoseMonitor.observe`（`_cr12_pose_control.py:596–648`）在4s参考段后，以实际位置/姿态归一化误差rho检查完整1s窗口，rho仍>1且改善不足10%才NO_PROGRESS；3cm/5°连续12步DIVERGENCE、actual速度保护、8s/960步定位期限保持。这里1s来自现有原生监视器，不是搬模型参数。只在有任务定位进展义务时运行；IDLE、取消保持、运输和等待数据不用该扫描进展判据。

当前异常链：M2 `observe:218`通用catch → `ArmPositioningSession.stop:437` → reference runtime `run_legacy` catch/`fail` → `_target_closed`、first_failure → M2 `bridge.fail`。**待改点在这条链之前**：仅该阶段真实NO_PROGRESS产生取消意图，保留monitor失败历史，进入内部取消控制阶段；不清session/global first_failure后复活。源/权限/接触/几何、部分写入、watchdog、记录失败及其他监视器错误仍沿原异常路径。

## 3. 保持Owner的收尾、Camera与空间交接

### 3.1 控制目的分离

当前 `request_hold_off`、`request_completion_block_hold`、`complete_request`依赖`historical_positioned`，`_physical_boundaries:969`又从扫描目标last_hold生成holding；不能把它们原样用于未到位取消。

候选在失败那条真实反馈已消费、`pending=None`且无未提交command后，锁定最后**实际提交并commit**的q作为取消参考。保持同一controller的initial anchor、previous、generation和读回链，不回零、不重置历史。取消保持使用该q在**当前实际root**下的FK参考，复用原2mm/0.25°/dq≤0.01检查；扫描成功仍只认原WORLD目标。取消保持与扫描失败分开记录，原monitor失败不清除。

不新增强制1s取消保持等待。候选取消前保持和退让后实际保持/端点观察共用最多240个native反馈的局部额度，合格即推进；240借用原HOLD_OFF量级，**仅待审工程分配，不是已标定收尾时间**。Camera OFF可在此保持期间完成，不能把模型0.2s收尾填入原生。首次建立取消保持前，单纯参考容差尚未达到应在此额度内作为NOT_READY保留Owner，不能照搬已成功采集保持阶段的CAPTURE_HOLD_LOST立即poison；已建立continuous_hold后的失保持及actual/source/geometry等错误仍按各自异常处理。真实保持不成立时不能提交Release。

### 3.2 Camera三种pending与实际缺口

| 事实 | 当前/候选消费者 |
|---|---|
| Camera无当前请求数据、无活动发布 | 当前bound generation、request acquired/custody、当前代snapshot、backend errors、证据revision及active callbacks/operations；旧代已完成图像继续归档，不当成当前取消数据 |
| 控制无未结算命令 | session.command/pending清空、最后提交对应的下一真实反馈、当前公共clock/source；Camera无数据不能替代它 |
| 业务已消费并退役 | 原adapter pending→report→authority结果→exact receipt→Camera请求退役→adapter退役；Release前不可能要求它先完成 |

真实移动Camera目前不闭合：`bind_request`只创建bound记录，ON才建立active capture `_request`；`eligible_to_retire:1049`先要求active request ID。即使原FSM完成CANCELLED→FAILED_OFF和独立OFF，仍不能按当前bound取消退役。移动`retire_request:1100`还要求snapshot，`_rearm_idle_locked:426`/preclaim以采集档案数量及上一份custody衡量所有退役，不能表达无图像取消。`MultiRobotCameraTeam.boundary_facts:229`将任何request.failure都当成设备不健康，CANCELLED因此也被拒。

最小修订集中在这些消费者：为**当前已绑定但从未ON**的取消请求生成带generation/IDs的终结资格，使用当前OFF读回、暂停状态及原独立观察/安静机会，不复用前一代 `_off`充作当前证据、不伪造ON或snapshot。复用现有30个机会/末6个安静机会的OFF语义，不增加主动render探针。新增局部取消证据消费入口，沿原evidence lock/revision和活动发布检查原子消费“当前无数据”；原成功completion guard仍要求fresh custody。业务CANCELLED与真实backend/resource error分开；只允许明确取消事实，不泛化忽略failure。

无数据取消在既有request退役记录中保存outcome、bound generation、OFF和exact receipt，custody=None；成功`RetiredCameraCapture`及旧图像保持。rearm按**请求退役**而非成功图片数推进；上一取消receipt不强制附带不存在的图片。取消不是销毁Camera/product、退订整台设备或停止App。

### 3.3 必须退让，复用两条既有路线

两机器人t0站都为 `[0.4,0,0.053,0.8]`；原`cross_geometry`对同站两机确实拒绝。选定 r0 t0→t1 退至 `[0.6,-1.25,0.053,0.2]`；r1再沿 t3→t0。取消保持点/退让站不是新扫描目标，r0仍持t0直到退出完成，退让不增加Claim、request或t1完成数。

`_begin_route:791`与`begin_transport_hold:263`当前要求前一receipt/完成和新未用task；编译器`compile_trajectory:480,508–514`又将task_id兼作站位。候选需在这三个边界分离**绑定任务t0**与**控制路线终点t1**，增设取消运输入口，沿用已有quintic/v2速度裕量及同一controller/q_hold；不伪造delivery或新任务。定位成功后的普通continuation保持。

当前source/mount/接触、候选中点/终点及混合双方几何、运输包络、FD/native速度、route witness全部复用；终点仍以`response_metrics → endpoint_metrics`的真实carrier端点及station误差检查为准。取消Release生产者还需当前q保持、末反馈和现位置/peer当前几何证据，不能由42mm名义间隔直接写`physical_clear=True`。对peer不增加全局停机/回零；其按原规则继续执行或合法等待。

名义CPU采用偏置q，对两条路线各21点调用原`validate_team_candidates`：均通过，transport envelope contained，原mesh最小跨机轴间隔约42.242mm、carrier约798.5mm。名义退让3412 targets/28.4083s，接手3393/28.2500s。这是离散FK支持，不是连续扫掠或native接触保证。新实际q_hold若不满足原包络/几何，应保留失败事实，不临时回零或换路线凑通过。

`N+3`路线targets含终点重复包及下一真实反馈，不包含额外settling。当前M2只首路线追加120观察，continuation无该要求；本方案不搬旧固定首路线`parking_metrics`的121样本窗口。退让后的实际观察计入上述240额度，D12末尾另计1…12；没有把这些额度写成停车已证明。

## 4. 原authority Release与新Claim

原`Cr12ExecutionAdapter.record_pending:356`、`build_report/_validate_report:419`已支持dual_m2n4的`cancelled/acquired=False/custody=None`，核对最新binding及业务pending身份、OFF、hold、native有效与无数据；产生forced release而不写持久failed-pair。`ExecutionBoundaryEvidence`没有joint_pending字段，控制命令结算及移动空间退出另由本case真实执行生产者在`record_pending`前取得并消费。旧shared_m2n1的固定clear/peer-park/WAITING_DATA条件不适用于本移动case，不能仅凭原adapter接受普通cancel就声称已空间安全。

M2 bridge `_finish_block:357`目前仅有complete集合、receipt日志和`_save_delivery`无条件读取custody。候选增加独立cancel集合；收尾未满足的块继续普通transition，不提交cancel pending。D12当前边界下消费取消证据→原report/finalize→原`ack_authority_deliveries:510`→取消metadata/receipt→Camera请求退役→原`retire_request:547`。取消不保存PNG；正常Complete保持原定位/fresh/guard/OFF/custody链。

临时抑制进入`begin_block:185`的原available_actions与decision-valid行之间：`available = original_legal & retry_eligible`，原nominal feasible和authority不可服务事实不变。取消receipt退役后，对该一般robot-task对设置 `blocked_until=completed_D12+1`，覆盖紧随Release的OPEN，下一完整D12后解除；这是**防立即回领的一个决策周期（逻辑0.1s）**，不是机械冷却标定，也未搬模型2s。首次Claim不算重试，每配对本episode最多两次尝试。临时全空合法等待/原NOOP=4，不因此TEAM_INFEASIBLE。

正常case的“曾bound task不可再选”、`used_task_ids`、r0 cap2不能代替研究重试政策。候选容量[3,3]且团队最多5尝试；实际预期[2,3]，不靠额度强迫r1获胜。所有限制对一般配对同样作用。若peer尚不可决策，不强制Claim；同配对再次获Claim时扰动仍有效，可能未完成，本次不追加第6尝试或伪造不可行/完成。

**身份口径：** 当前CR12 `attempt_id`是App级，可保持相同；执行尝试用完整binding（robot/task、claim_token、goal_id、capture_id、generation/store版本）隔离。CPU实际旧r0 token1→新r1 token2，goal_id/capture_id变化，t0 WORLD目标相同；旧binding被原adapter以`result_binding`拒绝。不能只比较App级attempt_id。

## 5. 一条预期事件序列（设计，尚无原生时刻）

fresh初始化与空完成历史 → 原OPEN/nearest/resolver/Claim并正常执行各任务 → 若r0/t0到站则启用定位参考限制 → 原实际反馈NO_PROGRESS → 记录任务失败，Owner仍为r0 → 当前命令反馈结算及取消参考保持 → 当前bound请求CANCELLED/OFF、独立观察确认无数据 → r0持Owner退至t1站并取得当前端点/保持/空间事实 → 当前完整D12提交cancelled → authority Release → exact receipt及两层请求退役 → 原OPEN含临时配对抑制 → 合法新Claim（预期r1/t0） → 原运输/定位/fresh采集/OFF/Complete → 4个不同C、唯一团队terminal/ACK → 原资源关闭。

记录业务/原生clock及wall分开；失败确认、控制可交接、authority Release、receipt和退役分开。没有发生的阶段为null及原因。若实际为源/权限/接触/写入/日志故障，按原工程失败保存有效前缀；若未触发或恢复未完成，如实标记。任务级释放资格、仿真退出/资源合同和实体安全停止独立报告，不用全局STOP_UNCONFIRMED统一否决所有任务交接，也不据任务释放签发实体安全证明。

## 6. 本轮实际CPU证据

所有脚本位于 `R=logs/scan_assignment/20261109_cr12_h2_native_design`，只新增隔离候选，没有更改生产/Q/profile。固定解释器已核对为 `C:\isaacenvs\isaac45_harl\python.exe`。设备/物理替身与正式业务清楚区分；未重跑正常四任务长链、模型六组或历史raw。

| 检查 | 实际结果 | 不能据此声称 |
|---|---|---|
| 原integrator/DLS/PoseMonitor＋理想CPU plant | 正常、首0.5s受限后恢复均600步POSE_REACHED；持续限制600步/5s实际NO_PROGRESS，rho 6.206989→6.208672，最大12.4173mm/0.00872628rad；原DIVERGENCE未触发，速度硬保护仍拒绝0.251rad/s | 原生必然在5s触发、真实保持/动力学已验证 |
| 取消参考接点 | 相同失败状态对原scan goal被`check_arrived_hold`拒绝，对取消参考通过；同controller再12步，generation600→612，anchor不变，理想plant命令接点变化0 | 已接通生产取消session，或已物理停止 |
| 原CR12业务链＋局部M2桥候选＋设备端口替身 | 6个短D12/72合成interval，5binding、4C＋1Release、5receipt及5次原adapter退役、ACK1；未清场/命令pending时Owner保持；临时空集非terminal；旧binding拒绝；failed-pair全False | 设备端口`camera_retire_count=5`不代表真实OwnedCamera退役；fixture位姿不是native轨迹 |
| 原移动Camera/FSM＋设备/事件/绑定替身 | 绑定未ON时`eligible_to_retire`报camera_capture_identity；cancel→30个独立合成机会→FAILED_OFF/off_confirmed/no_data后仍拒绝；backend_errors=[]但resource_healthy=false，定位到取消与健康耦合 | 此层尚未实现；没有伪造图像或用model adapter补通过 |
| 原编译器/几何/包络 | 同站重叠拒绝；两条路线各21个名义点通过；有限预算按原公式推导 | 连续碰撞安全、当前native源/接触或未来原生必过 |

从仓库根目录实际执行：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B -c 'import sys; print(sys.executable)'
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261109_cr12_h2_native_design/repro/h2_arm_candidate.py --output logs/scan_assignment/20261109_cr12_h2_native_design/h2_arm_cpu.json
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261109_cr12_h2_native_design/repro/h2_camera_boundary_probe.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261109_cr12_h2_native_design/repro/h2_release_candidate.py --output logs/scan_assignment/20261109_cr12_h2_native_design/h2_release_cpu.json
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261109_cr12_h2_native_design/repro/h2_space_candidate.py
```

末次均exit0；Camera的“通过”指预期缺口已复现。候选开发中修正了fixture字段/源标签、移除了无来源121样本clear条件，arm补充扫描/取消参考对照后重跑；没有修改生产判据、扫偏置或把重复运行算统计样本。业务候选只在内存中改原M2桥的available mask和cancel分派，原CR12 adapter/domain/authority/nearest/resolver/receipt实际执行，未使用model adapter。Camera原失败单独保留为结果，不把业务替身通过包装为移动设备端到端通过。

## 7. 最小实施表（下一轮待审）

以下路径以 `E=scripts/environments`、`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator` 缩写；现有保护语义保留，取消控制目的在少数消费者集中定义，不散加skip/实验例外。

| 文件/函数 | 现有行为 → 必要修改 | 复用检查 | 仍须native确认 |
|---|---|---|---|
| E/_cr12_multi_robot_control.py `prepare/observe` | 全部任务DLS/异常stop → 明确命令侧干预与唯一NO_PROGRESS取消意图；保留monitor历史 | 原integrator、actual、命令预测、readback及进展/发散 | 真实命令响应、未先触其他保护 |
| 同文件取消hold/transport/retirement；E/_cr12_arm_positioning_session.py相关hold契约 | 成功历史是hold唯一前提 → 独立取消参考/阶段，不reset、不提前退役、不增加退让request | context、pending、同controller、2mm/.25°/.01保持和末反馈 | 取消参考实际可保持、运输q有效 |
| E/_cr12_multi_robot_runtime.py `_begin_route/_physical_boundaries/after_outer_update` | completion-only → 保持Owner的取消推进、OFF/退让/当前clear事实与D12取消集合 | source、contact、当前geometry、endpoint/FD、主线程handoff | 实际退让、peer当前空间、部分写入仍受控 |
| E/_cr12_task_station_planar_contract.py `compile_trajectory/station/endpoint`及直接消费者 | binding task兼route终点 → 同binding下显式取消purpose/waypoint | 原v2编译与数值阈值、实际source端点与route witness | 真实跟踪及端点资格 |
| E/_cr12_acceleration_diagnostic_contract.py phase集合/归约；E/_cr12_mounted_transfer_scene.py `validate_positioning_prediction`及phase消费 | 当前只认既有phase → 集中识别取消保持与取消运输的控制目的，不伪装扫描已到位 | 原active/transport几何与包络、加速度诊断政策；不新增skip_checks | 实际两机混合phase、当前构型及接触 |
| E/_cr12_camera_capture.py bound取消/退役/rearm；E/_cr12_multi_robot_camera.py `boundary_facts/retire` | 只支持成功图像档案 → 当前未ON取消证据、无custody请求退役、业务取消不等于设备坏 | OFF、observer、identity、revision/发布保护、exact receipt；成功fresh规则不变 | 当前代OFF与无数据、旧代事件隔离、设备复用 |
| E/_cr12_multi_robot_bridge.py `begin_block/_finish_block`；T/assignment_cr12_execution_adapter.py现有接口 | complete-only及无条件custody日志 → cancel producer＋临时资格；原adapter R/receipt/退役复用 | 原authority、resolver/Claim、完整binding、healthy/no-data和consume-once | 当前真实收尾事实能被消费；原完成仍真实采集 |
| runtime `_save_delivery/_check_task_wall`、Camera request scope、session used-task/额度 | 四请求/普通1800及PNG-only → 尝试与任务分计，取消metadata与独立取消scope，completed与cancelled区别 | 原正常请求/失败收口语义，原成功判定 | 取消阶段实际耗时及预算充分性 |
| 显式case配置、E/_cr12_shared_eval_profile.py及直接supervisor/reviewer | 正常4次绑定/退役/2 continuations → 5尝试、4C、5退役、3 continuations（退让另算路线）；新预算仅本case | 原W5、单App监督、原资源/关闭合同；事件归约识别Release | 同App完整四任务及资源结果 |

## 8. 下一次一次fresh App的预算建议

正常请求仍按原1800反馈、普通request wall5000s；失败定位按原960上限，取消前后观察240候选，临时抑制一个D12=12。加原起点0.5mm/0.001rad误差裕量的路线target上界：初始r0→t1=1890、初始r1→t2=903、r0 t1→t0=3413、取消退让=3413、r1 t2→t3=947、r1 t3→t0=3395。退让不是新请求。

令 `A(x)=12*ceil(x/12)`：r0首C上界 `A(1890+120+1800+1)=3816`；取消Release上界 `A(3816+3413+960+240+3413+1)=11844`；r1自身两C上界2832/5580。恢复起点保守取 `max(11844,5580)+12=11856`。peer接手分支 `A(11856+3395+1800+1)=17052`；为不隐含禁止r0同配对第3请求，另用既有t1→t0长度得17076，取共同上界。该分支扰动仍持续，预算不保证其第五尝试成功，也不授权第六尝试或第二次退让循环。

| 项目 | 待审有限额度/口径 |
|---|---|
| App/任务/尝试 | 1个fresh App、1episode、4个不同任务、最多5尝试；每机容量[3,3]，预期实际[2,3]；最多一次计划内取消退让 |
| 业务/物理 | business17076、D12 1423、source/scene17080、robot source rows34160、physics17084；逻辑H142.3s，按现有native dt为142.30000742152333s |
| carrier | 每机上限[12129,5245]，联立总13979；两个分支独立max不能相加 |
| 关节/目标读回 | 每类setter/commit/feedback含idle：[15069,16053]；每机每类target getter：[32153,33137]，两类总130580 |
| Camera | 请求可含一次无数据取消；每机查询/OFF观察容量[3600,3600]、team6000；ON/accepted RGBA/PNG仍最多4，RGBA总4915200bytes |
| 行政预算 | PLAY15000s、owned/cumulative15500s、PLAY outer23320=17080+5×1200+240；constructor180、stage120、Camera初始化、closing60、W5保持 |
| 取消局部scope | binding从Claim至退出上界8028ticks、wall7500s候选；从arm开始取消段需容纳960+240+3413+12=4625ticks。普通1800不能覆盖退让，不以反复重置普通deadline续命 |

旧14100业务/14108physics与H117.5s不足以覆盖此新增路径，因此明确提出上述本case预算，不回写旧结果。wall沿当前 `test_cr12_shared_speed_margin_budget.py::reconstruct:65–68` 的工程公式：`ratio=max(source/3194,sum(joint)/4338)`，`PLAY=ceil(1734.046*ratio*1.20/500)*500`；这些历史小结果常数的出处见[原速度预算设计](../20261104/CR12_LINEAR_SPEED_CONTRACT_AND_PLANNING_MARGIN_REVIEW_PLAN.md)，本轮未重新读raw/校准，不是吞吐预测或未来必够。

取消scope必须在正常推进失败确认时显式切换，使用固定起点与总分配；当前Camera正常request1800、当前成功用request wall和used-task约束不能继续无差别消耗取消运输。OFF在自身证据完成后结束该活动scope，业务receipt尚未消费仍另记；不将旧OFF deadline追溯为之后整条退让的上限。上述局部修订和额度等待审阅，未写入正式配置。

只建议这一条fresh恢复案例；不得从历史三个C续跑。结果按实际事件报告触发/反馈/确认/收尾/Release/新Claim/同目标Complete、未完成原因及资源关闭。到H仍未完成则保留当前Owner与真实前缀，不填未来成功、不写TEAM_INFEASIBLE。一次案例不证明通用故障恢复、统计性能或学习优势。

## 辅助证据与结束边界

| 证据 | 文件 | 用途/限制 |
|---|---|---|
| 进展与取消参考 | [arm候选](../../../../../../../../logs/scan_assignment/20261109_cr12_h2_native_design/repro/h2_arm_candidate.py)、[CPU结果](../../../../../../../../logs/scan_assignment/20261109_cr12_h2_native_design/h2_arm_cpu.json) | 原控制/监视器＋理想plant；不含native |
| Camera实际软件缺口 | [探针](../../../../../../../../logs/scan_assignment/20261109_cr12_h2_native_design/repro/h2_camera_boundary_probe.py)、[结果](../../../../../../../../logs/scan_assignment/20261109_cr12_h2_native_design/camera_boundary_cpu.json) | 正式Camera/FSM，设备事件/绑定替身；预期拒绝 |
| 真实业务接口短链 | [候选](../../../../../../../../logs/scan_assignment/20261109_cr12_h2_native_design/repro/h2_release_candidate.py)、[结果](../../../../../../../../logs/scan_assignment/20261109_cr12_h2_native_design/h2_release_cpu.json) | 原CR12 adapter/authority及桥候选；Camera/physical明确替身 |
| 名义路线与有限预算 | [数值候选](../../../../../../../../logs/scan_assignment/20261109_cr12_h2_native_design/repro/h2_space_candidate.py)、[结果](../../../../../../../../logs/scan_assignment/20261109_cr12_h2_native_design/space_cpu.json) | 两条路线各21点，原数学；非连续碰撞/真实源证明 |

上述小型本机logs材料可能受忽略规则影响，不暗示新checkout自带。只局部更新TASK_PROGRESS/REPORT_INDEX；保留历史模型六组、原生基线、M31/M33、M32、helper grace、无关dirty、资产、installed及HEAD/index。没有生产修改、App/PhysX/真实Camera/训练、Git写操作或新native attempt。方案与必要CPU完成后停止，等待审阅，不自动实施或运行。
