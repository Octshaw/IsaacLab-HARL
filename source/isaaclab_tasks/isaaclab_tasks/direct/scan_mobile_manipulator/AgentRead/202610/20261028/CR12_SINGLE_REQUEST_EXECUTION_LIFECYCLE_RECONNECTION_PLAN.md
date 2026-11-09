# CR12 单请求执行到生命周期重连接：源码设计与隔离 CPU 验证

日期：2026-10-28，Asia/Shanghai。状态：**SOURCE_CPU_DESIGN_COMPLETE / DESIGN_REVIEW_PENDING / NEW_COMBINATION_RUNTIME_UNVERIFIED**。

本轮只做 SOURCE＋CPU。App、attempt、真实physics/native/control/render/Camera、真实App内claim/C/R/receipt/retirement、生产/正式Q/profile修改、模型forward/训练/checkpoint、Git写操作均为0。下文CPU claim与C发生在全新隔离测试域，由正式软件函数产生，明确标为 **SYNTHETIC / CPU_ONLY**，没有回填历史运行。

前轮[独立保持与RGBA采集报告](../20261025/CR12_POST_POSITIONING_HOLD_AND_CAMERA_ACQUISITION_RUNTIME_REPORT.md)已获本轮用户/GPT限定报告级接受，旧报告形成时的待审文字保留。它证明执行接口与数据链，不证明当前新后端已接入lifecycle。直接设计依据还包括[保持采集方案](../20261025/CR12_POST_POSITIONING_HOLD_AND_CAMERA_ACQUISITION_PLAN.md)、[任务站位/Host连接线索](../20261020/CR12_TASK_ORIENTED_PLANAR_MOTION_AND_ARRIVAL_HANDOFF_PLAN.md)及[早期固定底座execution-to-lifecycle实施](../20261008/CR12_EXECUTION_LIFECYCLE_INTEGRATION_REPORT.md)的绑定/完成/退役段落；旧Host推进方式不直接移植。

路径缩写均相对 `E:\Project\IsaacLab_HARL`：`E=scripts/environments/`，`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`L=logs/scan_assignment/20261025_cr12_hold_camera/`，`R=logs/scan_assignment/20261028_cr12_lifecycle_reconnection_plan/repro/`。行号按本轮当前源码，历史报告的旧行号不代替当前定位。

## 1. 十项直接结论

1. **真正缺口**：当前输出有固定几何goal、attempt/capture、实际source/阶段、当前保持、图形资格、fresh RGBA/custody、OFF和末反馈，但没有该App的canonical claim artifact、authority域/epoch/window绑定、adapter pending/report、唯一producer/authority C、真实delivery receipt或receipt后退役。当前Camera已release，不能事后补做live完成边界。
2. **唯一主方案**：采用拟议 `cr12_task_station_lifecycle_m1n1_v1`，在原执行器外加一个只消费已完成事实的单请求业务bridge；复用 `_EventProfileLifecycleRuntimeDomain`、resolver/claim、`Cr12ExecutionAdapter`、原producer/authority和terminal交付。主线程拆分业务begin/finish，原Kit loop和serial owner继续独占physics；不实例化旧Host物理循环、不新增任务真相。
3. **先claim后动作**：原adapter已有 `mobile_m1n1`，E1/M1/N1可合法构造，无需虚构额外任务。已知配置/请求额度/资源OFF检查前置；第一次合法source的主线程初始化OFF成功后，下一次原update前完成合法OPEN→确定性proposal→resolver→claim→Ak→一次binding。原fresh b=2…4准入仍先于首carrier写；首写口必须拒绝无claim/binding/Ak。
4. **同claim持续**：canonical binding三ID供执行请求使用，固定WORLD goal hash另存为几何身份。MOVE、PARK_OBSERVE、ARM、HOLD、Camera/OFF和块尾保持均引用同binding；每块用新Ak/P2消费当前事实，已有assignment走continuation，不再次claim/begin/ON或重置controller。
5. **单owner与D12**：保留D=12，以本次fresh任务起点c_b为原点；每12个真实、连续、唯一的完成区间才产生一个普通transition。现同步facade必须作窄begin/finish接线，跨outer保留主线程同ContextVar；authority不放到worker，不在主线程阻塞等待自身尚未推进的physics。
6. **C确切条件**：普通completed须有当前合法binding/prestate/epoch、fresh native块末边界、acquired typed custody，以及当前 `OFF && holding && resource_healthy && continuous_hold`。原C不要求PNG、physical_clear、peer park或STOP_CONFIRMED。仍需新bridge提供live事实和提交消费边界；不能把冻结ready布尔当实时证明。
7. **receipt与控制收口**：OFF确认后只延续至有限D12块尾；最后actual反馈时不提交下一命令。主线程先核对当前保持/源/Camera资格，正式finalize后ack真实receipt，Camera退役再adapter退役，必要逻辑rebuild→complete Ak/Wnext→terminal history复制/ACK，最后保存、seal/release/退出。原始custody和receipt history继续持有数据。
8. **旧失败边界**：STOP_UNCONFIRMED标签本身不是普通C门，也不被C改成物理停止；若其原因包含OFF/source失效，相关正常C条件仍拒绝。旧PARK未建立不新增为C条件。telemetry资源FAIL属于进程关闭层，不等于当前Camera/backend resource_healthy=false；原FAIL保持。R与C+U需要各自实际事实，不是正常C失败时的自动后备路径。
9. **CPU证据**：正式canonical构造、proposal/resolver/claim、binding、producer/authority、receipt/adapter退役、pre-reset snapshot、terminal history/ACK已在隔离CPU中执行；每个主正例1 claim/binding/request、3×12合成区间、2次continue、1 C/receipt/retire。另有12方法/18子例的调度原型与16项custody/字段映射检查。Kit、新组合runtime、真实Camera退役和并发消费guard未执行。
10. **下一轮实施建议**：按第8节最小端口接线，在一个fresh App完成claim→原移动采集→D12完成→receipt/退役→收口。新尾部包含末反馈，建议业务区间≤2832、source≤2836、总physics≤2840、arm≤1809。新profile/并发消费口/D12尾合同及1主＋1普通工程恢复预算都须下一轮明确授权；本轮没有创建这些生产接口或运行额度。

**最重要的待实施缺口是“合法Ak内的live完成消费边界”**：它必须把原owner的当前块末source、同claim请求custody及可能晚到的Camera状态交给原唯一authority，再保留receipt后的退役顺序。单纯加 `completed=True`、直接调用旧 `Host.step()`，或对历史终态构造boundary，都不能补齐它。

## 2. 当前调用链、历史事实和接口差距

当前独立执行链为：原 `app.update` → serial owner → mounted source/carrier目标 → fresh前缀1023 → NumPy arm session → SingleViewRequest/OwnedCameraCapture → OFF → FINAL_FEEDBACK → `_finish_control()` stop/seal → `close_camera()`保存/release。当前 `_cr12_hold_camera_runtime.py:139–148` 在arm起点以world-goal hash创建请求；`:282–305,428–451` 在OFF后结束控制并封存。没有调用业务authority。

原业务链为：facade OPEN decision/resolve → production claim → Ak准入 → `bind_effective_assignment` → Host执行D12 → `record_pending/build_report` → `environment_port.finalize_execution_transition` → producer/唯一authority → adapter ack receipt → Camera/adapter retire → terminal逻辑rebuild、history copy/ACK。旧Host `_advance_physics:854–984` 内有 `sim.step`（:904）；这部分不能与当前Kit loop同时运行。

本轮复用已有小产物核对：历史App02 n600/c1625定位，frame1650，ON源1649/30、数据1650/30，末OFF31/31，末反馈632/c1657、joint pending为空、custody/文件对应已独立验证。`host=NOT_RUN`、metadata `host_receipt=None / host_C_R=0`；本轮未新验证像素质量或重放这些事务。metadata中 `request.artifact_saved=false` 是写metadata早于 `record_artifact` 的快照；既有独立artifact验证为true，不能误判为未保存。

| 当前字段/事件 | 原消费者与准确语义 | 现有来源/尚缺信息 | 最小位置及类型 |
|---|---|---|---|
| robot0/task0、fixture目标 | Domain E1/M1/N1、真实P2 owner/claim | 索引与几何已知，合法占有缺失；不能由task0推owner | 新bridge初始化/合法proposal；业务接线 |
| `world_goal_sha256` | `ExecutionBinding.goal_id`是claim范围请求身份 | 两者语义不同，不能直接等同 | claim后注入三ID，几何hash另存；身份适配 |
| attempt/capture字符串 | run/domain/env/episode/claim token/birth artifact | 当前没有claim provenance与域身份 | adapter原 `bind_effective_assignments:291–347`；调用接线 |
| fresh source、serial owner token | Ak admitted P2及业务窗口 | 原token只授权一次物理操作，不拥有task | 主线程begin Ak；callback只读绑定许可；调度 |
| phase/arm generation | P2任务状态、transition generation | phase不是P2枚举，命令generation不是claim token | 诊断sidecar/桥接记录；不改authority状态集 |
| 每个已完成区间/source clock | 一次D12业务transition | 当前无按claim业务原点的块收集与Ak完成 | bridge只收连续区间；调度 |
| SingleViewRequest `peek_custody()` | exact `RawCaptureCustody` | 已有bytes-backed readonly像素；类型不同，需保留完整metadata | adapter `RawCaptureCustody:71–89`窄复制；类型转换 |
| fresh/qualified/图形/当前hold | backend接收资格＋C当前healthy | 原RawCaptureCustody不独立验证product/rational/claim/qualified | 真实backend校验，bridge保持关联；证据接线 |
| OFF confirmed/global token | `ExecutionBoundaryEvidence.off_confirmed` | 历史末OFF可映射字段，但已release不是live资格 | 当前块末 `observe_close(False)`及retire eligibility；调度 |
| current_hold/native source | boundary `holding/native_valid/continuous_hold` | 必须当前、全过程无sticky丢失，不能永久引用POSITIONED | 原check_arrived_hold＋guarded source；证据接线 |
| `session.pending`为空 | 执行端无未反馈joint命令 | boundary的 `no_pending_data`不是这个含义 | bridge保留末事务证明；完成交接合同 |
| Camera/backend errors | boundary `resource_healthy` | 当前设备身份/关闭/源错误，非telemetry退出结果 | 原peek/eligible_to_retire；字段映射 |
| acquired/current terminal request | adapter `record_pending` | 缺binding及live边界，不能把历史snapshot直接提交 | C块末一次登记；业务接线 |
| PNG/metadata文件 | 可交付artifact，非普通C原子条件 | 保存已有独立成功；文件存在本身不授C | 退役后独立保存/交付结果；保留原raw-held策略 |
| stop/seal/release | receipt消费与retire | 当前顺序过早，销毁live交接条件 | 延后seal/release；阶段/调度变化 |
| C/receipt/terminal history | 唯一authority结果及消费令牌 | 当前完全未接；原canonical组件已存在 | 原finalize/ack/retire/terminal口；不自造结果 |

当前adapter docstring仍提旧M1/N2、M2/N4，但实际支持表 `assignment_cr12_execution_adapter.py:194–200` 已包含 `mobile_m1n1:(1,1,1)`，本轮合法构造CPU已确认。规模不是本轮阻塞点。没有加载actor/critic、构造行为logprob或采样数据。

## 3. 单任务输入与一生一次的业务绑定

任务继续是当前已验证fixture：预配置AGV终站 `(0.3,0,0.053,π/12)` 与 `GOAL_Q_DEG=(0,0.5,-0.5,0,0.5,0)` 由原 `MobileBasePlan` 生成固定Scanner WORLD goal；当前planar路径沿用原N900、903目标。目标不从本次末端反造，完成时不移动goal。这里“任务完成”只指一次有效RGBA请求的fixture生命周期，不代表大型构件扫描、点云或覆盖质量。

### 3.1 claim前已知准入

在合法OPEN决策前检查显式候选/输入绑定、单请求额度未使用、Camera/product已准备且initialize_off成功、执行资源身份、批准的剩余D12/物理/行政预算能容纳本次有限请求。用当前copied source构造原 `assignment_problem` 所需base/scanner姿态、预配置target、reach/range/FOV及feasible/cost；确定性task0只作为合法decision的proposal输入，仍经原resolver验证。cost沿原Host scanner到target距离来源，不能用固定零替代实际几何；fixture唯一feasible条目表示已知单任务可用性，不证明全局导航可行。

旧Host `_bind_effective_assignment:378–408` 在claim后才检查request_limit/horizon，曾允许“claim已发生、执行额度随后拒绝”。新bridge将这些**可预知**检查移到proposal前，并在bind时保留最后一致性检查；不改变已发生claim的原子语义。fresh成对物理准入仍发生在b=2…4，若claim后该准入失败，保留claim与实际错误、禁止任务写入，不伪造R或手工清owner。

### 3.2 claim与首carrier写入的先后

当前 `_cr12_task_station_planar_runtime.py:731–786` 在fresh b同callback内提交index0；只在b后的主线程返回点claim已经太晚。主候选顺序为：首次合法source c1 → 原owner退出 → 主线程initialize_off并读回 → 合法OPEN/resolve/claim → 首Ak/一次binding → 下一次原update → fresh b准入 → 首目标。b以前初始化区间全部计总physics和墙钟，业务D12从c_b后第一个任务区间开始。

这不是“每个outer必有一个physics”的假设。若一次update跨到b而main尚未成功绑定，新profile的**首任务写口gate**必须在写前拒绝；保存实际初始化进展，不先动后claim。若初始化/claim/bind失败，主线程不继续放行任务physics。该gate服务于用户明确要求的claim-before-control，不添加停车或图像质量资格。

### 3.3 身份映射

| 身份 | 唯一来源与生命周期 | 不能替代什么 |
|---|---|---|
| domain / env_id=0 | 新fresh App业务domain；由正式构造产生 | Stage、物理view或serial token |
| episode_generation | 原lifecycle reset/rebuild发布 | 文件夹日期、PLAY generation |
| OPEN window / admitted P2 / Ak | 原fence与admission端口；每块更新 | 原physics callback owner |
| robot_id=0 / task_id=0 / claim_token | 正式resolver及claim artifact；同任务保持 | task0常量、goal hash |
| birth artifact / Store versions | adapter绑定保存的真正claim来源 | 复制一个字段相同的dict |
| `run_instance_id` / `attempt_id` | 本次fresh运行唯一标识；adapter令attempt=run | 历史attempt_02 |
| goal_id / capture_id | adapter按 `run_e{episode}_r{robot}_t{task}_claim{token}_goal/capture` 产生 | 几何hash或历史capture_1 |
| world_goal_sha256 /固定矩阵/站位 | 原预配置fixture；在请求中另外冻结 | 任务占有权 |
| controller identity/generation | 同NumPy controller及每次真实commit | 业务transition/claim generation |
| Stage/PLAY/view、source clock | 当前运行与原合法source | authority epoch/window |
| product/frame/rational/receive wall | 实际Camera/observer和独立buffer | native时间或精确曝光pose |
| facts token / receipt ID | 原producer与authority消费结果 | 自行分配的完成序号 |

一次binding创建一个执行请求。可在bind时构造唯一 `SingleViewRequest`，保持 `READY_OFF` 跨运输；到原c0=b+1023才调用其原 `start_motion` 并从arm tick1观察，保留原1800普通request域。不重复构造请求、不把运输1023区间灌入arm tick、不合成稳定窗。执行请求的业务绑定从MOVE前已存在，Camera FSM起点延后不代表新的claim或capture ID。

每个后续OPEN，原状态若为EXECUTING则保持有效assignment，走no-new-claim continuation；adapter返回同binding且is_new=false。proposal、resolver结果、effective assignment和实际binding分别记录。P2由原authority维护，内部MOVE/ARM/HOLD仅作诊断sidecar，不新增P2枚举或直接写NAVIGATING/COMPLETED。

## 4. 唯一推荐调度：主线程拆分业务步，原loop消费真实区间

现 `EventAssignmentRuntimeFacade.step_resolved_proposals:609–717` 在commit后立即同步调用runtime step；`EventProfileSynchronousRuntimeCoordinator.step_environment_without_new_claim:446–481` 顺序为begin admission→derive assignment→action_builder→environment.step→complete。旧Host.step则主动sim.step十二次，不能与当前loop并行使用。

推荐在同canonical coordinator/facade中机械拆出窄begin/finish，不改旧同步默认：拟议begin验证resolution、完成原claim（或continuation零claim）、begin Ak、derive assignment、bind后返回；原main继续既有update；拟议finish只在bridge确认一个完整已完成块后调用消费事实的business step、原commit_successful_return、原terminal交付与结果工厂。新方法名称如 `begin_resolved_proposals / begin_without_new_claim / finish_consumed_step` 均为**提案，当前尚不存在**。同步旧入口可复用相同片段保持行为，不造新的authority或通用异步总线。

现domain已有合法窄口：`begin_physical_step_admission / commit_successful_return / report_abnormal_failure`（runtime_domain:816–830）、environment entry/finalization验证（:870–883）。CPU split原型已直接使用这些真实端口；未伪造facade factory-only receipt。未来正式拆分在原module内部构造原return receipt，复用其身份验证。

Fence `_active_call` 是ContextVar（interstep_claim_window_runtime:357,511），不是可随便转交的thread token。begin、entry一次性验证、finish/finalization一次性验证和complete必须留在主线程同context。CPU已确认异worker调用被拒绝且poison domain，不能回到main继续恢复。每个physics区间不得重复消费entry latch。

| 时点 | 原physics owner | 主线程业务/Camera | 不变式 |
|---|---|---|---|
| 全局初始化 | 原source初始化；无任务目标 | 准备Camera/product OFF、建立业务域/OPEN，完成已知准入 | App初始化不是任务完成 |
| c1合法返回后 | owner已释放 | initialize_off→proposal/resolve/claim→begin Ak→bind一次 | 首carrier写之前已存在合法占有 |
| fresh b及任务区间 | 原guard后提交carrier；完成source与上笔反馈，再至多一笔原事务 | 原update继续；Camera仍OFF，复制已完成事实 | 单项目控制view、单physics writer |
| 普通D12块末 | 发布完整source；可能已有同claim下一笔pending | owner释放后处理Camera事件，消费12区间，build/report/finalize、ack无结果交付；complete Ak，下一OPEN开始continuation | 下一physics需新Ak已合法准入；不是每次poll重begin |
| POSITIONED/采集/OFF | 同controller保持，第一POSITIONED立刻计采集窗 | 原合法返回点图形/ON/data/OFF，保留唯一请求与custody | 事件线程不写关节、不进authority |
| OFF合格但尚未C | 有限完成尾部继续相同goal保持 | 计算最终D12端点；保持observer及当前资格检查，候选未提交 | 请求FSM已terminal则不再observe_tick |
| 最终块最后反馈 | 处理现pending，**不发下一条** | 当前块末复核、消费guard、record_pending/build/finalize→真实receipt | 无joint pending，不先seal/release |
| receipt之后 | 任务写口关闭 | Camera retire→adapter retire→terminal逻辑交付→保存/seal/release/有限退出 | 同App不接第二任务 |

主线程不在physics锁内等authority/Camera，不在physics callback等下一render；authority不持锁跨app.update，也不递归update。非终态块末已提交的下一笔目标只是同claim的预备pending，主线程必须在推进下一physics前完成前块并准入新Ak。多步outer越过未经准入业务块时，新gate只能拒绝后续控制和业务发布，不能阻止已经发生的physics；未经准入区间单列，不归入前块或下一块、不事后补Ak，停止相关写入并异常收口。不能默默让一个Ak包含两个普通块。

### 4.1 D12块、候选与partial

块k覆盖 `(c_b+12(k−1), c_b+12k]`，逐区间核对counter连续、source完整、同Stage/view/绑定；不用全局 `completed%12`。初始化b与关闭drain另记，每个业务区间只计一次。普通块发布其当期boundary和真实进展；不能把最终snapshot复制成数十个块，也不能把1600多步压成一个瞬时transition。

帧、请求SUCCEEDED_OFF及局部末状态先保留为执行侧候选/custody。adapter `record_pending` 暂缓至**真正准备完成的最终块**：在OFF确认但仍有pending且恰逢块末时，先发不含completion pending的普通报告，继续下一个完整块；否则adapter会在未完成控制收口时立即构造C。pending once登记后不允许把它当可随意撤回/覆盖的缓存。

最终块末重新确认source/hold、同binding、OFF/late event和retirement eligibility，再登记pending。发布前失效就不登记或不finalize，不换新请求等待碰巧通过。真正source失败、丢区间或部分块：保留n<12和首错、last commit/pending、已提交claim；调用原异常准入处置，**不补成12、不制造transition/receipt、不引入variable-D**。CPU确认异常可poison整个domain，之后不能假设还能通过正常read_current取状态；保留此前真实admitted publication与已确认结果供诊断。

业务时间使用实际已完成区间及原配置dt=1/120，D12业务步0.1s；native counter/time原值另存（原引擎时间存在float精度差）。sensor rational、Camera rendering_time、receive wall、行政墙钟各自保留，不以PNG或SDG时间替代业务耗时。

## 5. 普通C、提交消费边界与失败保真

### 5.1 原adapter到底检查什么

`assignment_cr12_execution_adapter.py:257–278,349–355,356–496` 的正常completed路径要求：

- binding是该adapter当前槽位的exact对象，来自合法birth artifact；当前domain/env/episode、task owner和robot状态匹配，在当前STEP_IN_FLIGHT admitted P2内。
- pending acquired=true，custody类型恰为 `RawCaptureCustody`；goal/capture/attempt三ID匹配，有robot/task/claim metadata时也逐项匹配。repeat pending只有同对象/内容幂等，换custody被拒。
- report只能由adapter factory生成一次，当前P2、Store版本、ownership/task/robot prestate与冻结报告一致；coverage_before必须由authority COMPLETED投影，不能由PNG推断。
- boundary为该块当前native有效边界，physics_step晚于此前已ack边界，且不早于pending产生步；请求ID匹配。
- `off_confirmed && holding && resource_healthy && continuous_hold` 全真，custody仍持有；才由adapter映射为producer completion candidate，最后由唯一authority决定C。

`RawCaptureCustody:76–89` 只验证非空uint8 H×W×4、fresh、三ID、source/rendering frame相同，并独立冻结。**它不自行证明正确product、rational严格freshness、当前hold/图形资格或claim。** 新bridge只从当前SingleViewRequest合法 `peek_custody()`转换，完整保留原metadata中的frame/rational、product与接收上下文；当前qualification、request/backend错误、独立几何hash另由bridge sidecar关联相应proof，不声称这些字段原本全在custody metadata中。真实backend仍承担原fresh规则，不因转换而降级。

`ExecutionBoundaryEvidence.no_pending_data` 表示取消路径没有raw/acquired数据，**不是没有pending joint target**。普通C不要求它为true；当前已有数据时它应为false。joint pending为空、最后反馈合法来自执行器独立证据，是本次有限控制交接的要求，不改名塞进该字段。

`physical_clear/121样本/peer_park_verified` 只在shared_m2n1取消R的专门分支使用，不迁移到本M1N1普通C。`STOP_CONFIRMED`与PNG保存均不在普通C条件内。现有 `completed_unavailable` 是独立C+U分支，具有实际OFF/resource失效要求；本候选只走正常completed，不能自动选择该分支来消化late event或telemetry失败。

### 5.2 当前ready快照不等于原子消费

旧 `CaptureRequestRunner.boundary:401–446` 在terminal块末执行当前hold、`observe_close(False)`与 `eligible_to_retire`；Camera `eligible_to_retire:526–558` 检查live integration backend、设备身份、OFF与当前hold。有raw时还要求fresh及FSM accepted；无raw且无fresh product事件可用于另有条件的合法取消，不能把accepted snapshot说成所有退役的共同要求。新后端目前没有对应业务消费时刻，且已在finish后seal/release；必须前移live检查、后移closeout。

原adapter在domain消费report时重验P2/绑定，但读取的是**冻结的boundary布尔**，不会回调Camera撤销旧ready。只声称“同主线程不yield”不足以解决可能并发的sensor callback。唯一建议增加一个窄的Camera资格消费口：

1. 主线程在原outer返回、owner已退出、当前source与counter稳定时，先处理已到事件、当前OFF readback、actual hold及身份；不额外native采一套状态。
2. Camera状态发布维护 `evidence_revision` 与活跃callback计数。callback修改snapshot、错误或OFF资格时更新revision，仍不调用authority。
3. 主线程进入短 `completion_evidence_guard`，核对same IDs/revision、无活跃callback、无sticky、accepted custody、OFF与当前hold；不能用老boundary沿用ready。
4. 在该短guard内同步登记pending、build_report并调用原finalize；其中不做physics/native/Camera API/文件IO、不等待下一事件，不持physics锁。callback资格发布按同一guard序列化，锁顺序为Camera状态→domain操作锁；authority不反向调用Camera。
5. guard前已发布的变化必须影响本次消费；遇到活跃callback或revision改变，本次不发C，按原有效窗口/本次有限尾部收口，不能靠额外physics无限等成功。guard界定的是已发布事件的消费顺序，不声称精确曝光或所有未来事件均已发生。
6. C提交后才收到新的失效事件，保留真实C与独立错误；第二次资格复核阻止不合法retire，禁止新任务写入，不能回滚C或自动再提C/U。

这是解决当前事件到报告竞争的**待审接线要求**，不是现有保证。CPU mapping只验证revision/资格改变时的拒绝规则；尚未实现guard或证明Kit callback线程原子性。未来直接Q需覆盖线程交错、锁顺序及post-commit失败保真；不建设通用事件总线或分布式exactly-once平台。

### 5.3 成功与失败分层

| 情况 | 正确处置 | 不允许的推断/动作 |
|---|---|---|
| POSITIONED、收到帧、PNG或OFF单项 | 只记录该事实；其余条件齐全前无C | completed=True、文件存在即C |
| claim前发现无请求/业务预算 | 不提交proposal/claim，记录准入拒绝 | claim后再伪rollback |
| claim后binding/启动失败 | 保存已发生claim/错误，经原异常准入封锁；停止相关写口 | 手写owner=-1、伪R或同App新claim |
| 无数据 | 未满足当前健康OFF/hold/no-data释放条件时不R | 无图即安全取消 |
| 有数据但OFF/当前资格失效 | 保留custody/失败，无正常C，无“无数据取消” | 删除数据骗R、换ID重开ON |
| source失效、setter部分成功 | 停止依赖该source的新写，保留可能生效target、last commit与pending | rollback、补发零速、伪造最后反馈 |
| report/authority返回不明确 | 记录提交程度；保持现有poison/错误，停止后续自动事务 | 自动重发C、清owner、制造receipt |
| C已确认、receipt或retire失败 | 先持有真实outcome和custody，使用原post-authority bookkeeping failure处置 | 倒改C或假装未提交 |
| C后PNG保存失败 | C/receipt和raw custody保持，artifact_saved=false另报 | 把acquired改false或authority回滚 |
| telemetry/进程关闭失败 | RESOURCE_CLOSEOUT FAIL另报，业务已确认事件不变 | 资源失败抹除C，或C覆盖资源FAIL |
| 行政超时、partial块 | 保存真实进展/partial/首错，无普通假块 | 永久不可行、failed-pair或新的R |

## 6. receipt、退役、terminal与数据所有权

事件顺序必须分别保留：frame received → 本请求数据合格/custody → OFF确认 → 最终控制反馈/块末候选 → adapter report → producer消费 → authority接受C → ack实际receipt → Camera退役 → adapter binding退役 → terminal交付 → 本地artifact结果 → resource release/进程关闭。文件可在不影响控制的收口处保存，但不加入authority原子事务。本主方案把保存置于receipt后、App关闭前；失败仍留raw副本和已有C。

`ack_authority_delivery:505–545` 只接受本domain实际提交outcome，匹配当前P2/result、旧episode和下一transition generation；确认authority已把该task owner清为−1及正确C/R归属，再创建receipt。相同outcome对象重复ack返回同receipt，不能从C布尔自行构造一个receipt。`retire_request:547–554`要求exact binding/receipt/pending对象，receipt前或重复adapter retire拒绝。

Camera `retire_request:560–589` 在receipt验证前后分别检查live eligibility；同receipt重复Camera退役幂等，另一receipt拒绝，retired snapshot仍持有数据。新bridge按旧Host `_deliver:457–493` 的业务顺序复用：保存真实receipt→当前资格复核→Camera retire→adapter retire。旧 `CaptureRequestRunner`/`CR12IntegrationHost` 不整体实例化；它们依赖旧scene/session/物理推进，不能通过__new__或替换身份门装成新后端实例。

任务owner由authority清除，不等于旧binding还能发命令。最终块最后反馈前已预置stop-next，之后bridge关闭该binding的任务写许可；等待同步finalize/receipt时不推进physics，因而不会再产生joint pending。若receipt失败，同样保持写口关闭并保真关闭，不能用旧binding恢复或接第二任务。已有PD目标可能继续作用，关闭写口并不是物理静止或safe-release witness。

N1的唯一C会触发terminal，不能用伪造N2或未完成任务避开它。沿原路径：pre-reset authority result和所需physical snapshot → receipt退役 → 原 `episode_rebuild` 逻辑重建（无sim.reset/新physics）→ complete Ak开Wnext → 原terminal history copy/原子ACK。facade `_finalize_terminal_handoff_after_step:201–303` 要求exact completed window，先全量复制验证历史，再ACK，ACK不改当前P2/Store/generation。新episode publication可由逻辑rebuild产生，但本单请求driver立即finished，不启动第二物理episode或第二claim。

adapter `build_report:402` 当前明确要求 `pre_reset_critic_physical_snapshot`，不能为省依赖传None。CPU执行了原snapshot builder与terminal sidecar/history，未来由copied actual构造原 `assignment_problem`，仅保留原完成路径必需部分，不加载critic网络或实现无消费者训练sidecar。原非学习Host返回中的reward零值是源码已标明的unused interface placeholder（Host:1152–1155），本轮没有改reward算法或宣称其为学习reward；业务计时和C仍从真实区间/authority记录。当前observation/termination等必要字段沿原形状和正式函数，不任意填零绕过合同。

## 7. CPU实际验证、反例及未执行部分

固定命令前缀：`D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B`。只在R内写原型/结果。canonical包名加载隔离了顶层Isaac包初始化，实际导入的leaf模块及exact类型不替换；未伪造私有factory token、未使用__new__创建未初始化业务实例、未monkeypatch身份守卫。Torch仅CPU tensor/正式业务计算，CUDA未初始化。

### 7.1 正例与组件分类

| 验证 | 实际执行 | 合成/未执行 |
|---|---|---|
| canonical同步正例 | 正式Domain、profile、facade、proposal/resolver、production claim、adapter、producer/authority、receipt/adapter退役、pre-reset snapshot、terminal history/ACK | SyntheticCompletedIntervalsHost提供3×12区间和physical/Camera字段；旧CR12IntegrationHost构造/step、native/Kit未执行 |
| 同context split正例 | 相同原domain/admission/validation/claim/finalize/receipt/terminal纯接口；begin返回后再consume，最后finish | begin/consume/finish编排为repro提案；未伪造facade的factory-only返回receipt；未来正式split API不存在 |
| 调度原型 | AST确认Host DECIMATION=12；短区间连续性、块末stop-next、pending及预算代数 | 不执行authority、physics、controller或Camera；state只是SYNTHETIC调度模型 |
| 字段/custody映射 | 原SingleViewRequest合法构造/状态方法、validate_frame、canonical RawCaptureCustody、bytes readonly与保存失败分离 | 121个短合成tick、3×4 RGBA和合成OFF；不读取历史像素、不调用真实OwnedCameraCapture |
| 历史字段映射 | 既有result/probe/supervisor/metadata/event小投影；保留旧ID和失败 | 未重解489MB raw、632事务或PNG；没有HISTORICAL_C |

主正例各自1合法claim/binding/request、3个D12块、2次continue、1 C/receipt/retire。单任务C后的result owner=−1、completed=true；custody仍不可写，1条terminal history复制完成，ACK后pending terminal=0。initial transition generation为−1，三次后为2；episode从0逻辑重建为1；逻辑rebuild增加区间0。测试集合内包含多个独立新域，不能把“单正例1 claim”说成整个测试进程只创建过1 claim。

### 7.2 检查结果与原失败

| 记录 | 实际结果 | 说明 |
|---|---|---|
| canonical_cpu_00_import_failure | FAIL，方法0 | Torch懒namespace暴露非真实`_classes.py`路径，哈希helper误收；只修repro具体文件过滤 |
| canonical_cpu_01 | 18方法/15子例，FAIL | 三个测试期望错误：初始transition为−1；partial会poison；重复finalize不能异常后继续正常reset |
| canonical_cpu_02 | 21方法/13子例，FAIL | split原型重构重复消费一次性entry latch；原正式守卫正确拒绝，修repro调用顺序 |
| canonical_cpu_03 | 21方法/15子例；20方法通过、1 error，整体FAIL保留 | 最后负例错误期待worker权限失败后main可继续完成；实际domain已poison |
| canonical_cpu_04 | **2方法/0子例PASS** | 定向复测worker-poison负例＋same-context split正例；没有宣称04重跑21方法 |
| execution_clock_cpu_01 | **12方法/18子例PASS** | 纯调度与代数；没有authority调用 |
| completion_mapping /_02 | FAIL原件保留 | 先为Torch伪源码路径，后为局部变量遮蔽Path造成收尾投影错误；均只修repro |
| completion_mapping_03 | **16项PASS** | 正式custody/请求纯接口＋明确标注的拟议消费校验 |

各轮不累计重叠测试数量；正式生产代码未随测试失败修改。canonical直接16个生产输入、调度16个直接文件、mapping14个直接输入和8个repo导入源码在各自检查前后保持；来源哈希列于小结果，非全仓库存。

| 反例类别 | 本轮实际覆盖与语义 |
|---|---|
| 无claim、未批准proposal、旧窗口 | 正式facade/adapter拒绝，未启动合成任务区间；raw/decode不一致被resolver拒绝 |
| 错owner/robot/task/claim及跨域binding | CPU通过错robot/task/claim metadata、另一真实新域binding验证拒绝；exact binding/prestate/episode检查见源码，不伪造owner状态 |
| continue被重begin | 三块仅1 request/bind、2 continuation；Ak外重复绑定拒绝 |
| 同goal错attempt/capture、错product/旧frame | adapter与SingleViewRequest/validate_frame直接负例；rational和product仍归backend原规则 |
| POSITIONED/PNG/OFF单项误授C | 无pending的正常块C=false；acquired=false/custody=None、当前OFF/hold/health/continuous/native=false被正式合同拒绝 |
| stale boundary、重复report/C | 正式消费拒绝；重复finalize时首次C可已发生而receipt尚未交付，不假装回滚 |
| pending/receipt/retire重复 | 同pending对象/内容及同outcome ack幂等；换custody、foreign receipt、receipt前/重复adapter retire拒绝；Camera幂等语义本轮SOURCE确认 |
| partial/重复/缺失块与异worker | 调度不padding；canonical异常poison，记录先前真实claim；entry/finalization不能逐区间重复消费 |
| 晚到/资格失效 | 拟议revision、hold、OFF、qualified、jointpending校验拒绝；未证明Camera并发原子性 |
| 旧binding/已完成任务继续写 | adapter旧binding发布拒绝，split任务finished后begin拒绝；真实关节写口gate待实施 |
| 资源FAIL与业务C | SYNTHETIC分层例保持真实软件C/receipt及独立FAIL；没有真实关闭故障注入 |

可复核的完整命令如下；这些命令只运行CPU原型，不是future App指令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_lifecycle_reconnection_plan/repro/canonical_cpu.py 03
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_lifecycle_reconnection_plan/repro/canonical_cpu.py 04 CanonicalTests.test_split_worker_context_cannot_own_authority_call CanonicalTests.test_proposed_same_context_split_real_ports
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_lifecycle_reconnection_plan/repro/execution_clock_cpu.py 01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_lifecycle_reconnection_plan/repro/completion_mapping.py 03
```

原01/02失败命令沿同canonical脚本各label执行，初次import错误另存00；结果文件独占创建，重复执行需新结果名，不能覆盖。后期原型源码已含已说明的修复，旧FAIL仍对应当次原型哈希。没有运行全历史suite、Phase B旧smoke、策略/学习入口或恢复checkpoint。

## 8. 下一轮最小正式修改与一次完整验证

只推荐 `cr12_task_station_lifecycle_m1n1_v1`。下列是待审实施清单，本轮没有创建生产profile或这些新接口。

| 位置 | 最小改动 | 不变的正式语义 |
|---|---|---|
| 新E单请求lifecycle bridge及薄显式profile/入口注册 | 组合真实domain/adapter；preclaim检查；固定fixture输入；合法claim-before-task许可；同binding请求/数据关联 | 不复制完整Host、不写Store/owner/status、不启动策略 |
| T/assignment_event_profile_synchronous_runtime.py 与 assignment_event_runtime_facade.py | 窄begin/finish拆分，保留原验证、claim/assignment派生、receipt factory与terminal helper；旧同步默认复用 | 原exact类型/ContextVar/fence、唯一authority、D12不变 |
| E/_cr12_task_station_planar_runtime.py及原入口主循环服务点 | 首carrier写前绑定/Ak检查；标记fresh业务原点；每块已完成事实和覆盖gate | 原single owner、source/几何守卫、N900/903及实际推进不变 |
| E/_cr12_hold_camera_runtime.py | binding三ID注入、单次READY_OFF请求；OFF后改为有限完成块尾，延后seal/release；main调用bridge | 固定WORLD goal、Camera-only、原fresh/OFF规则、无新增render/physics循环 |
| E/_cr12_arm_positioning_session/runtime/contract及对应阶段域 | 明确有限COMPLETION_BLOCK_HOLD诊断阶段；同controller持续，终点stop-next/最后反馈不再命令；新1809上界 | DLS/reference/PD/trust、非原子事务、部分失败保真不变 |
| E/_cr12_camera_capture.py | 窄资格revision/active-callback/consume guard；原receipt验证的retire路径复用 | 不重建product、不改fresh/OFF门、不中途清sticky |
| 原业务physical snapshot/terminal交付帮助函数 | 复用或机械提取原非推进业务部分；接当前copied actual和原scale | 不空填critic必需输入、不改reward/obs/mask/collector |
| 独立reviewer及直接Q | 重建claim-before-write、Ak/D12覆盖、单binding、C/receipt/retire顺序、custody、tail无pending、terminal ACK和预算；并发guard负例 | 不回写旧raw/结果，不用历史C代验新runtime |

adapter本身已有M1N1、typed custody、C/receipt合同，主方案不要求改authority/Store或放宽adapter完成条件。新bridge负责补真正缺失的事实、时序与类型转换。Task执行权和Camera资格guard只保护本次正确性；不追加PARK PASS、精确零速、另121点、非黑像素或telemetry修复前置。

future一次完整流程：资源初始化→合法OPEN/确定性proposal/resolver/claim→一次绑定→原移动/被动观察/定位/保持/采集/OFF→融合末反馈的D12端点→原report/finalize→receipt和一次退役→必要terminal交付→保存与有限关闭。所有阶段在同一fresh App，不能每个内部方法开一个App。若取得有效图形/物理/业务判别或额度用完，按实际层收口，不筛选成功重跑。

### 8.1 物理/业务预算重新推导

令 `b∈[2,4]` 为本次初始化物理步，业务原点 `c_b`；原前缀 `P=1023`；从arm起点到主线程OFF合格时普通请求tick数为 `n_OFF≤960+600+240=1800`，`W=P+n_OFF≤2823`。OFF确认时若已有一笔待反馈命令，则最早可收口的完整块终点为：

```text
B = 12 × ceil((W + 1) / 12) ≤ 2832  业务区间
tail = B − W ∈ [1,12]              已包含最终反馈
arm commands/feedback ≤ B − 1023 = 1809
source / update ≤ b + B ≤ 2836
total physics ≤ b + B + drain(≤4) ≤ 2840
每类target getter ≤ source + postwrite = 2836 + 1809 = 4645
完整业务transition ≤ B / 12 = 236
```

若确无pending，使用 `12×ceil(W/12)`；已在块末即可同边界提交，不人为多等一块。OFF恰在块末但已有pending时，要继续下一完整块而非构造1步普通transition。最后一个区间是FINAL_FEEDBACK，其前的tail区间仍同controller受控保持；不能提前关命令再空转凑12。

**不再另加旧FINAL1，不再把12尾与旧2832总physics直接叠加。** 新增的是融合尾部相对旧收口的差额；原capture600/60s和OFF240/30s仍独立先到为止，不借它们余量延长。新COMPLETION_BLOCK_HOLD尾部建议总≤12区间/10s，包含最后反馈的10s，属于下一轮待审合同。

历史数值只作代数例：原n_OFF=631，W=1654，原末反馈在业务1655；新D12终点B=1656，若b=2则c1658。这里只说明相同事件位置下会多一个区间，不预测未来仍在n600到位或固定c1658成功。

| future计数 | 建议上限/说明 |
|---|---|
| init /业务 /drain | b≤4；业务≤2832（236×12）；drain≤4；分别记实际 |
| 总physics started/completed | ≤2840；pending单列，隐式初始化也计入 |
| source acquisition /原update_articulations_kinematic | 各≤2836；不包含关闭无业务source的drain |
| carrier提交/返回/消费 | 各≤903，不变 |
| position/velocity setter、commit、actual反馈 | 各≤1809，不要求失败终点相等 |
| 两类target getter | 各≤4645，总≤9290 |
| 原source各getter /static get_coms | 各≤2836；原static一次单列 |
| 稀疏sleep query | 原≤3；不加active轮询或新sleep干预 |
| 定位 /capture /OFF /普通request | 原960 /600 /240 /1800 ticks，保持各自墙钟 |
| 完成尾与末反馈 | 总≤12受控区间/10s；最后最多一笔FINAL，无terminal request.observe_tick |
| 逻辑C/receipt/retire/terminal ACK/rebuild | 正常同合法边界完成，新增physics=0；CPU业务耗时计墙钟 |
| Camera/product/prepare/init/业务ON/OFF/有效release | 各1；RGB/ReferenceTime各1；accepted RGBA1帧 |
| 业务claim/binding/request/C/receipt/有效retire | 正常各1；ack重复只可原幂等，不能当第二次C |
| 图形query/global机会消费/每outer OFF读回 | 原后定位outer cap1200内每outer最多一次；terminal `observe_close(False)`资格检查不新增机会，固定交接检查另计 |

Camera收口时会有真实OFF读回和原eligible_to_retire的额外固定检查，它们不计作render机会、也不等于额外业务OFF。独立reviewer应分别计数；不把总setter/readback次数写成“OFF一次”。

### 8.2 行政预算建议与验证顺序

仍建议正常1 App＋至多1普通工程恢复，单owned tree≤1250s、累计≤2500s；constructor180s、stage120s/120updates、PLAY850s/3720outer、closing60s且包含于tree。初始化Camera主线程窗口30s/120机会，后定位outer1200保持。历史App02 PLAY381.906s/tree404.203s提供参考余量；新D12纯业务计算、资格guard与≤10s融合尾均计入这些上限，不另加免费warmup或行政时间。

12个physics不等于12个outer，故不机械把3720/1200再加12。若行政cap先到，保留partial/无C，不补块；不得无限等待callback或authority。完整离线review在owned tree退出后计CPU耗时，优先一次解码新raw；本轮只给建议，不创建future preflight/attempt/ledger。

future实施后先定向CPU：正式split复用和旧同步不变、claim先于carrier写、block覆盖、同binding/请求唯一、Camera guard线程交错、尾部pending与C/receipt顺序、terminal/保存失败保真。再经root现有owned supervisor串行启动一次fresh全链路；恢复槽仅用于普通启动/路径/类型/接线/记录问题，已有有效业务/物理判别不原配置重跑。严重native/GPU错误先结束进程，不得在同一故障进程内清错、重建view或再次PLAY继续；普通恢复须有本轮新授权剩余App槽，不用旧余额。

下一轮需要明确批准的新增范围只有：该显式profile与上述生产/直接Q接线；claim-before-write、live消费guard、融合D12尾及其新计数合同；同fresh App真实claim/C/receipt/退役和上述新预算。无需为正常成功先实现任意取消/跨机重分配、全面故障恢复、第二任务或硬件安全平台。

## 9. 保护、证据入口与收口

直接输入保护仅覆盖本轮实际使用的源码、历史小产物/报告/配置与HEAD/index；不建立全仓/全安装库存。原489MB raw和PNG只作size/mtime检查，没有内容读取、重哈希或图像解码；历史632事务表未读取。未修改生产、正式Q、profile、资产、installed、真实配置、AGENTS、旧报告/raw/PNG/metadata/预算，未恢复已删文件或改Git规则。相应结果见 `R/input_protection.json / final_protection.json` 及各CPU源码绑定。

TASK_PROGRESS和REPORT_INDEX只局部登记“前轮独立采集已限定接受、本轮SOURCE＋CPU设计待审、future未授权”；不复制/归档整份旧交接，不回写历史结果。HEAD/index与局部导航/链接检查见 `R/documentation_checks.json`。没有Git写操作或对外发送材料。

| 结论/检查 | 文件位置 | 关键字段/用途及限制 |
|---|---|---|
| 原合法claim、C、receipt/退役合同 | `T/assignment_cr12_execution_adapter.py:194,257,291,349,356,387,419,510,547` | E1/M1/N1、身份/当前边界、C/R与幂等；不说明当前新backend已接通 |
| 原同步与合法拆分端口 | `T/assignment_event_runtime_facade.py:609`；`assignment_event_profile_synchronous_runtime.py:446`；runtime_domain:816；fence:480 | 当前源码与拟议拆分区分；不可复制token |
| 当前物理执行终点 | `E/_cr12_hold_camera_runtime.py:139,282,294,428,475`；planar runtime:731 | 请求三ID、原过早seal/release、首carrier提交位置 |
| canonical CPU结果 | `R/canonical_cpu.py`、`canonical_cpu_03/04.json/txt`、`canonical_cpu_summary.json` | 正式软件与synthetic物理分层，原FAIL保持；summary SHA `a47319b3fef5544471825a0abcb6433f775a912a03991509f0d57ef4edfd8b8d` |
| 短调度/预算原型 | `R/execution_clock_cpu.py`、`execution_clock_cpu_01.json/txt` | 12方法/18子例，仅待审调度，不是authority |
| custody/历史字段映射 | `R/completion_mapping.py`、`completion_mapping_03.json` | 16项PASS；SHA `5195d285d3a7b945b1520e83ddf20a6cb8182bfd3f518c6f272b9bc0ea5fdbb6`；无历史C/像素读取 |
| 已接受真实采集事实 | `L/attempt_02/result.json`、`probe_result.json`、`supervisor_result.json`、`capture/metadata.json`、`L/repro/camera_event_projection.json` | 复用既有独立review；host/receipt仍未运行，无追认 |
| 失败修复/保护 | `R/canonical_cpu_00_import_failure.json`、各原FAIL、`input_protection.json`、`final_protection.json`、`documentation_checks.json` | 普通repro问题已处理，输入保持；不构成future运行授权 |

这些repro和日志是本机证据，未stage/commit，不保证新checkout含有。交付到此停止：唯一候选、必要CPU和可实施的下一轮建议已形成；真实claim→当前新后端采集→receipt闭环仍 **RUNTIME_UNVERIFIED**。
