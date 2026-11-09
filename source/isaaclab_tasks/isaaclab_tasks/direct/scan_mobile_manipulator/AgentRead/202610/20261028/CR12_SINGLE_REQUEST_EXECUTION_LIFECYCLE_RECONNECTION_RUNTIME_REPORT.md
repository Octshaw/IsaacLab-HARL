# CR12 单请求执行到生命周期重连接：实施与有界运行

日期：2026-10-28，Asia/Shanghai。**正式实施、CPU 与唯一 App01 已完成；独立业务复核确认一次正常 C、receipt、两类退役及 terminal ACK，资源关闭 PASS。新增实现及结果待用户/GPT审阅，不自行签发 REVIEW PASS。** 原 supervisor 因新 profile 的物理 reviewer 接线遗漏保留 `MILESTONE_STOP/exit1`；本次原 raw、entry result、supervisor、preflight 和预算账本均不覆盖，退出后的离线修复及分层结论见第5节。物理安全停止仍为 `STOP_UNCONFIRMED`。

前轮[单请求重连接方案](CR12_SINGLE_REQUEST_EXECUTION_LIFECYCLE_RECONNECTION_PLAN.md)已获用户/GPT限定报告级接受。旧方案形成时的待审和未授权文字保留；本轮明确指令另行授权正式 split、bridge、Camera guard、完成尾部及最多 2 Apps/累计 2500 秒的有限验证。直接物理前置仍是[定位后保持与 Camera 采集报告](../20261025/CR12_POST_POSITIONING_HOLD_AND_CAMERA_ACQUISITION_RUNTIME_REPORT.md)。旧报告不证明新 App 的 claim、C 或 receipt，本轮不把旧帧或历史 PNG 回填为新完成。

路径缩写：仓库 `E:\Project\IsaacLab_HARL`；`E=scripts/environments/`；`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`；`Q=source/isaaclab_tasks/test/`；`L=logs/scan_assignment/20261028_cr12_lifecycle_reconnection/`；`R=L/repro/`。下文源码行号按本轮实施时定位；最终 frozen hash 以 `attempt_01` 的 preflight 和 CPU06 绑定为准。

## 1. 十项直接回答

| 问题 | 已实施/已验证事实 | 本次运行结论 |
|---|---|---|
| 1. 正式 split/bridge/guard 与旧默认 | 原 coordinator/facade 内增加窄 begin/finish；旧同步入口复用相同序列、原 receipt/result factory 与 terminal helper；新 profile 接 bridge 和 opt-in guard。 | CPU06 41方法/51子例 PASS，含旧同步普通步/terminal；真实 App 使用新分支完成138块。 |
| 2. claim 窗口与首任务写 | c1 source、owner退出、主线程 initialize_off 后走 OPEN proposal→resolver→claim→Ak→binding；首 carrier 写还检查 fresh b 和当前许可。 | 独立 raw 复核 claim_before_control=true；本次 b=2，先 claim 后首写。 |
| 3. binding/request 唯一性 | binding三ID一次进入SingleViewRequest；MOVE/观察保持READY_OFF，c0=b+1023才start_motion；随后走无新claim continuation。 | claim/binding/request各1，137次continuation；c0=1025；没有第二请求或重建controller。 |
| 4. D12 与业务时间 | 以本次b为原点，一Ak对应12个连续、唯一、完整source区间；每块走正式finalize/交付。 | 138完整块、1656业务区间、业务dt=13.8s；partial、unadmitted、drain均0；native末步1658。 |
| 5. 移动、定位、保持、采集/OFF | 原903目标、1023前缀、121点观察、同DLS/controller/事务和Camera规则均保留。 | 本次903目标完成；n600/c1625 POSITIONED，fresh frame1650，n631/c1656 SUCCEEDED_OFF。PARK未建立，DEVIATION独立保存；counter重合不表示使用历史数据。 |
| 6. C 当前边界与 custody | 最终完整块、joint最后actual已反馈且无pending，才登记一次typed custody并在guard消费当前资格。 | 第138块/c1658消费当前custody，facts token137、authority receipt138；旧episode0产生唯一C。 |
| 7. guard 并发范围 | revision、active callback/operation、sticky错误和当前OFF按同一协议发布，短guard内仅纯业务消费。 | 本次独立业务复核确认guard顺序；受控线程交错和晚错拒绝由CPU覆盖，不宣称本次真实运行出现过故障交错。 |
| 8. authority/receipt/退役/terminal | 原producer/唯一authority修改状态，ack实际outcome得receipt，再两类退役及原terminal交付。 | 各1次C/receipt/Camera retire/adapter retire/terminal ACK；138块正式处理，不把137次中间ack算作完成receipt。 |
| 9. 最后控制、文件与停止程度 | COMPLETION_BLOCK_HOLD含最后反馈，末callback不再写；receipt后独立保存，再seal/release。 | 末命令633于c1657写、c1658反馈；pending为空，PNG/metadata已保存；40所属自然exit0、资源PASS，physical STOP_UNCONFIRMED。 |
| 10. 额度、失败与未验证范围 | App01于10:20:19创建；CPU/preflight与原reviewer失败保留。 | 1/2 Apps、tree472.765/2500s；未用恢复槽。后续仅离线修复/复核，不进入第二任务或学习。 |

## 2. 正式实施与接口归属

### 2.1 原业务 sequencer 的机械拆分

[assignment_event_profile_synchronous_runtime.py](../../../assignment_event_profile_synchronous_runtime.py) 增加 retained pending step：`begin_environment_step_without_new_claim`（约 :478）只调用原 admission begin、派生当前 Ak 的 effective assignment 和既有 action builder；`finish_environment_step_without_new_claim`（约 :532）在 environment 已完成报告/最终处理后调用原 `commit_successful_return`，再通过原工厂返回 receipt。`run_pending_environment_step` 保留旧环境同步 `step(actions)` 语义，异常仍走原 abnormal-admission poison。

[assignment_event_runtime_facade.py](../../../assignment_event_runtime_facade.py) 的 `begin_resolved_proposals`（约 :631）保留原 resolution-current 检查、零/一 claim commit 与 post-claim P2 验证；`begin_without_new_claim`（约 :839）承接原 continuation。`finish_pending_step`（约 :744）复用原 result factory 和 `_finalize_terminal_handoff_after_step`，包括历史复制、完整校验与原子 ACK。pending handle 必须是本实例留存的同一对象；没有在 bridge 中伪造 factory capability 或返回类型。

业务 begin、一次 entry 验证、finalization、complete 均留在主线程同一 ContextVar；原 admission 不随物理 callback 迁移。entry/finalization 是一次性 latch，不按物理 tick 重复调用。错误 worker/context、partial 或异常后的原 poison 保持，不能 read/reset 同失败域来筛选成功。

### 2.2 单请求 bridge 与当前物理循环

新增 `E/_cr12_lifecycle_reconnection_bridge.py` 的 `Cr12LifecycleReconnectionBridge` 正常构造 E1/M1/N1 domain、原 coordinator/facade 和已有 `mobile_m1n1` adapter。`start`（约 :173）只在 c1 服务点、已知资源/实际初始 OFF/预算前置成立后提确定性 task0 proposal；仍走真实 resolver 与 production claim port。

`assignment_problem` 从当前 copied actual 的 AGV/Scanner pose 和原固定 WORLD goal 构造原字段/shape；cost 是实际 Scanner 到目标的位置距离，未固定为零。arm reach 沿旧 Host 的 URDF chain translation norm sum 加 Scanner offset，仅为同源几何界。没有 actor/critic forward、logprob、rollout 或奖励算法接线。

`set_business_origin`、`require_task_write`、`require_completed_boundary`、`observe_completed` 分别固定本次 fresh b、检查任务写许可、禁止未经新 Ak 的下一块消费、记录实际 source 区间。普通块末已提交的同 claim 下一笔 target 可以保留 pending，但下一物理消费仍须新 admission。初始化区间、业务区间、越界未准入区间和关闭 drain 分开记账，不回填或 padding。

`E/_cr12_lifecycle_reconnection_runtime.py` 以原 HoldCameraRuntime 为基础接线：`_start_business` 在 c1 主线程服务；`_submit_index` 首写前设置本次 origin 并检查 claim；`callback` 只检查许可和收集原 source；`after_outer_update` 在原 owner 已退出的实际边界调用 `finish_block`。它不引入旧 CR12IntegrationHost 的主动 physics 循环、不增加控制 view，不递归 app.update。

`_bind_request` 创建唯一 SingleViewRequest。其 request/goal/capture/attempt 身份来自真正 ExecutionBinding；几何 `world_goal_sha256` 另记，不替代 claim 范围身份。首块 `lifecycle_block_begin` 记录真实 proposal/resolution 摘要、`is_new=true`、effective assignment 和 window/Ak；后续明确 `route=NO_NEW_CLAIM_CONTINUATION`、`is_new=false`、proposal/resolution 为 `None`，不冒称每块又执行一次 resolver。

### 2.3 profile、完成尾部与入口

新增 `E/_cr12_lifecycle_reconnection_profile.py`，显式名 `cr12_task_station_lifecycle_m1n1_v1`；薄入口为 `run_cr12_lifecycle_reconnection.py`、`supervise_cr12_lifecycle_reconnection.py`。原 supervisor 仍拥有唯一 App 额度与进程树；新 `_cr12_lifecycle_reconnection_supervision.py` 执行本次业务身份/区间/C/receipt/terminal 的独立重建，并复用原物理、采集及角色关闭复核。

OFF 处令 W=1023+n_OFF、p 为实际 joint pending 标志，最终端点 `B=12*ceil((W+p)/12)`。COMPLETION_BLOCK_HOLD 与最后反馈合计≤12 区间/10 秒，最终 callback 确认 pending 后 stop-next，不另加旧 FINAL1。请求 FSM 已 terminal 后不再 observe_tick，不重新 ON 或重启 OFF 计时，也不滚动增加业务块等待资格变绿。新上限和 active-phase 域仅属于新 profile，旧 profile 上限保持。

### 2.4 Camera 当前证据 guard

`E/_cr12_camera_capture.py` 的新 opt-in `completion_evidence_guard_enabled` 默认关闭；`eligible_to_retire`（约 :710）发布可消费 revision，`completion_evidence_guard`（约 :331）核对三 ID、revision、active callback/operation、accepted fresh snapshot、OFF、hold 与 sticky 错误。callback/operation 异常退出也完成活动计数与 revision 发布。

主线程先完成当前 actual、图形/安装/光学、OFF 读回、typed custody 和 physical snapshot 的必要准备。短 guard 内同步执行正式 `record_pending`、`build_report` 和 `finalize_execution_transition`，不调用 native/Camera API、physics、文件 IO 或等待。guard 内产生的实际 outcome 和提交程度先保留，事件写出在 guard 之外；日志失败不能反推 C 没发生。

锁方向为 Camera 资格锁→原 domain 操作锁。receipt validator 在 Camera 锁外运行，返回后再次检查当前资格，避免反向锁环；同 receipt 的 Camera retire 保持原幂等，adapter 第二次 retire 仍按原合同拒绝。guard 只序列化项目可见的资格发布与消费，不声称精确曝光快照或所有未来事件都已到达。

### 2.5 直接修改范围

除上述两个T业务文件和Camera实现，本轮新建E的`_cr12_lifecycle_reconnection_{bridge,runtime,profile,supervision}.py`及`run_cr12_lifecycle_reconnection.py`、`supervise_cr12_lifecycle_reconnection.py`，Q新增同主题`bridge/runtime/supervision`三个测试与`test_cr12_completion_evidence_guard.py`。原authority、Store、P2和adapter本轮未改。

原文件的必要新profile/phase/计数接线集中于E：`_cr12_acceleration_diagnostic_contract.py`、`_cr12_arm_positioning_{contract,session,adapter,runtime,supervision}.py`、`_cr12_task_station_planar_{contract,handoff,runtime,supervision}.py`、`_cr12_mounted_{numpy_adapter,transfer_scene,readiness_supervision}.py`、`_cr12_sleep_off_{observation,override}.py`、`_cr12_hold_camera_supervision.py`、`_cr12_compact_evidence.py`、`_cr12_role_aware_closeout.py`及三个原入口`run_cr12_carrier_transfer.py`、`run_cr12_task_station_planar_motion.py`、`supervise_cr12_carrier_poisson_reference.py`。具体编辑前bytes/SHA在R/before_sources、R/root_source_baseline.json及R/execution_clock_before；退出后reviewer/投影修复另存R/offline_review_before。已存在的无关dirty/untracked未回退，Git diff相对HEAD不能直接等同本轮修改清单。

## 3. 普通 C、receipt 与 terminal 的准确合同

原 authority、Store、P2 状态集及完成条件未改。正常 C 必须具备当前 exact binding/birth artifact/domain/env/episode、当前 STEP_IN_FLIGHT 的 admitted P2/Store/prestate、当前有效完整 D12 native 边界、合法 acquired/held typed RawCaptureCustody，以及当前 `off_confirmed && holding && resource_healthy && continuous_hold`。adapter 仍通过原 producer 向唯一 authority 交付事实。

`no_pending_data` 表示没有 raw/acquired 数据；已有有效数据时它为 false，不能用 joint pending 为空替代。joint pending 已清、最后实际反馈已消费另列为执行证明。typed custody 是一次不可变 bytes-backed 拷贝，保留请求三 ID、product/frame/rational/接收上下文；类型转换本身不替代 backend freshness、图形 lineage 或 live qualification 校验。

PNG 已保存、旧 PARK PASS、精确零速、额外 121 点证书、physical_clear、peer park、STOP_CONFIRMED 和非黑图像均不新增为普通 C 条件。实际 source/OFF/hold/health 失效仍拒绝 C；不以 completed_unavailable/C+U 或 R 吸收正常 C 失败，不删 custody 冒充 no-data 取消。

正式顺序为：最终反馈/完整块→当前 guard→一次 pending/report→原 producer/authority C→ack 实际 outcome 得真实 receipt→当前资格复核与 Camera retire→adapter retire→原逻辑 episode rebuild→complete Ak/Wnext→terminal history copy/完整验证/原子 ACK→独立 artifact 保存→seal/release/退出。逻辑 C、receipt、退役及 terminal 交付新增 physics 为零。

N1 唯一 C 触发 terminal。pre-reset critic physical snapshot 从本次 copied actual 和原字段构造，不传 None/全零替代。旧 episode 的 completion/owner 清除、rebuild 后新 episode publication 和历史 artifact 分别按 epoch 记录；不能用新状态否定旧 C。非学习 environment result 中保留旧接口 unused reward 占位，不宣称学习 reward 已接通。

失败保留提交程度：`record_pending_attempted/report_built/finalize_attempted/finalize_returned` 和实际已确认 outcome。C 后 journal、receipt、退役或 terminal 交付失败调用原 post-authority bookkeeping failure，保留已发生 C 与 receipt；C 后 artifact 保存失败单列。回调 partial/写入部分生效不 rollback，不制造释放 R，不在同一 poison domain 重认领。

## 4. 正式 CPU 回归及失败修复

**当前运行绑定的唯一统一结果为 `R/cpu_lifecycle_06.json/.txt`：41 方法、51 子例 PASS，10.187 秒；源码前后 hash 一致、AST_PASS、固定解释器正确，App/physics/CUDA 操作均 0，禁止 native import 检查通过。** 下列前序运行有重叠，不相加，也不以最新 PASS 抹去原 FAIL。

App退出后的reviewer/输出投影修复只作各自定向复测：CPU07 2方法/9子例、CPU08 1方法、CPU09 2方法/5子例、CPU10 1方法，以及claim窗口诊断1方法均PASS，详见§5.3与`R/claim_window_diagnostic_fix.json`；这些不是再次执行41方法全集，不能累加成新的完整回归数，也不冒称修改后的诊断投影在App01运行过。

| 记录 | 实际结果 | 说明 |
|---|---|---|
| `cpu_lifecycle_01` | FAIL；6 方法/4 子例，1 error/1 failure | 新 runtime 接线 import 使用了不匹配的 bridge 类名；原 transcript 保留。 |
| `cpu_lifecycle_02` | 整体 FAIL；6 方法/4 子例断言通过 | 测试期间直接源码 hash 改变，不能作为冻结输入的 PASS；未启动 App。 |
| `cpu_lifecycle_03`、`04` | 各 39 方法/51 子例 PASS | 当时 source-bound 定向集合；与后续重复。 |
| `cpu_lifecycle_05` | 40 方法/51 子例 PASS | 增加独立业务分层/失败保真等直接覆盖后的集合。 |
| `cpu_lifecycle_06` | 41 方法/51 子例 PASS | 加入实际 accepted prior compact schema 绑定检查；本次 preflight 使用此版。 |
| `canonical_bridge_cpu_00` | FAIL；8 方法中 1 failure | 旧 CPU host 的 step_count 本来累计 12 区间，测试误期望 1；只修测试断言。 |
| `canonical_bridge_cpu_01` | FAIL；10 方法中 1 error | Python contextmanager 也是 callable，被误当零参 factory；正式 bridge 改为优先识别 `__enter__`。 |
| `canonical_bridge_cpu_02`、`03` | 分别 10、13 方法 PASS | 03 含 C 后 journal failure 保 C/poison、旧同步 terminal、绑定启动失败保 claim 等。最终内容再纳入 CPU06。 |
| `completion_guard_cpu_01` | 11 方法 PASS | 实际新 guard；Camera/event/native 接口为明确 SYNTHETIC fixture，包含受控线程交错。 |
| `camera_regression_cpu_01` | 68 方法：67 PASS、1 旧 fixture FAIL | 旧 dual preparation 的 AST exec fixture 缺 `release_capture_with_record` helper；该失败未调用 OwnedCameraCapture 方法，原结果保留，未修改该旧 fixture 以刷绿。 |
| `camera_backend_regression_cpu_02` | 55 个直接旧 backend 检查 PASS | 与上一 68 方法重叠，不累加；默认 guard-off 保持可用。 |

CPU06 的直接覆盖包括：旧同步调用/terminal 语义、正式 begin 返回后多块消费、entry/finalization 单次 latch、worker/context 错误及 poison、claim 早于首写、同 outer 越过 c1/块末的拒绝与单列、多块同 binding/request、partial/duplicate/gap、四类完成尾端点和全余数、末反馈不再发命令、typed custody/身份、no_pending_data 与 joint pending 区别、guard 的旧 ready 失效/活动 callback/异常清理/资格串行化/晚错阻止退役、真实 authority/receipt/退役/terminal，以及独立 reviewer 对无 claim、重复、身份/receipt 变异和 C 后失败的分层判断。

`R/canonical_bridge_positive.json` 是补充软件见证：2×12 个 SYNTHETIC 区间、实际新 Camera guard/正式业务组件、唯一 C/receipt、Camera/adapter 退役及 N1 history ACK；22 个直接输入 SHA 在该次见证前后相同。它保留其生成时的源码绑定，不能替代随后补充诊断字段后的 CPU06 冻结证明。物理 actual、Camera/events/pixels 为 SYNTHETIC；没有 Kit/PhysX/App、native、CUDA 或模型 forward，不据此宣称本次真实采集完成。

### 4.1 启动前普通工程修复

`R/preflight_01_failure.txt` 保存第一次 prepare 失败：accepted AgentRead 设计被冗余加入 direct source 输入，原 repository source gate 拒绝 `Evidence escapes direct scope`。修复仅保留既有 `lifecycle_design_reference` 与 baseline plan-file 绑定，去掉重复 source 项；没有放宽来源门，也未创建 attempt/App。

`R/preflight_02_failure.txt` 保存第二次 prepare 失败：accepted compact summary 的 attempt key 实际为字符串 `attempt_02`，代码错误按整数 2 筛选导致 StopIteration。按实际 schema 修复，并加入一项真实小 summary 的直接 CPU 检查；未 hydration 历史大 raw、未改变历史接受标准，也未创建 attempt/App。

第三次准备使用 CPU06，185 个直接输入绑定通过。App01 preflight SHA256：`17a2fa339934a63d331219f9084a75cdd568c5c5817f8269499764730e219d68`。`R/app_ledger.jsonl` 于 2026-10-28T10:20:19.179+08:00 reserved，10:20:19.198+08:00 记录 process_created/PID 6648；最终 completed 记录在10:32:25.593写入。本轮只创建此一个App，未使用恢复槽。completed账本保留原supervisor exit1，不能以离线修正倒改该历史值。

## 5. 本次有界运行与独立复核

唯一 App01 的入口分类为 `LIMITED_SINGLE_REQUEST_LIFECYCLE_COMPLETE`。原 supervisor 已独立核实业务 `verified=true/complete=true/failures=[]`，并核实资源关闭通过；其物理 reviewer 在检查新 main-thread seal 时发生接口适配错误，因此原综合分类仍为 `MILESTONE_STOP`。本轮先保留已证实的业务结果，再退出后修正复核，不为绿色摘要重采物理。

| 分层 | 本次状态 | 需绑定的本次证据/实际数字 |
|---|---|---|
| CLAIM_BEFORE_CONTROL | PASS | c1合法OPEN/claim/Ak/binding先于b2首carrier写；正式claim token0，无补认领。 |
| SINGLE_BINDING_CONTINUATION | PASS | 唯一binding/request；首块is_new=true，137次continuation为false；controller同一对象，generation按633笔事务前进。 |
| D12_EXECUTION_COVERAGE | PASS | 138块，(2,14]至(1646,1658]，每块12真实source；partial/unadmitted/drain均0。 |
| PHYSICAL_EXECUTION_AND_CAPTURE | PASS（当前fixture限定） | 最终离线独立重建903目标、121观察、n600定位、633控制反馈、当前图形/RGBA/OFF与保存；原reviewer失败另存。 |
| CURRENT_COMPLETION_EVIDENCE | PASS | c1658末joint反馈、pending为空；当前source/hold/health/OFF与held typed custody在短guard消费；准备revision10306。 |
| AUTHORITY_COMPLETION | ACCEPTED_C | 第138块旧episode0：facts137、authority receipt138、transition137；COMPLETED=4、owner=-1、completion_count=1；R=false。 |
| RECEIPT_DELIVERY | PASS | 唯一真实ExecutionDeliveryReceipt，实际outcome ack；env0/episode0/robot0/task0/claim0与binding一致。 |
| CAMERA_RETIREMENT | PASS | receipt后实时复核并有效retire1；retired snapshot仍持有数据；后续release完整、errors=[]。 |
| ADAPTER_RETIREMENT | PASS | exact binding/receipt有效retire1，typed custody仍由bridge持有；未重复登记或退役。 |
| TERMINAL_HISTORY_ACK | PASS | 实际pre-reset physical snapshot、逻辑rebuild1、complete Ak/Wnext、history copy1、原子ACK1；没有第二proposal或physics reset。 |
| ARTIFACT_SAVED | PASS | 本次PNG2516B，640×480 RGBA；metadata/result/pixel摘要与实际文件SHA匹配；最终request.artifact_saved=true。 |
| RESOURCE_CLOSEOUT | PASS | 40所属进程全部自然exit0（CORE8/AUX30/UNKNOWN2），force0、残留0；app.close返回NOT_OBSERVED，supervisor自身exit1单列。 |
| PHYSICAL_STOP | STOP_UNCONFIRMED | 任务写许可关闭、retire/release、owner清除、timeline停止及进程退出均不证明物理安全停止。 |

### 5.1 当前身份、块时钟与完成事实

令A为本次 `L/attempt_01` 的绝对路径。run_instance_id与attempt_id=A，goal_id=`A_e0_r0_t0_claim0_goal`，capture_id=`A_e0_r0_t0_claim0_capture`；env0/episode0/robot0/task0/claim0，claim source/committed Store版本1→2。几何hash独立为 `086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b`，不充当claim身份。Stage9223006、PLAY generation1；NumPy simulation view `0x2615af4f4f0`、carrier view `0x2615af4f130`；controller `0x2605c9253f0` 从generation0依正常事务到633。

138块共1656唯一连续业务source，首个c3/raw seq212，最后c1658/raw seq118162；第一块完成seq983，最后seq118208。业务dt固定1/120，累计13.8s；原native dt为0.008333333767950535，业务native跨度13.800000719726086s，最终native time13.816667387261987s，不能与sensor rational或文件wall time混用。初块admitted episode0/transition−1/Store2，末块admitted episode0/transition136/Store139；最终outcome仍属于旧episode0/transition137，不拿rebuild后的新P2反查旧C。

本次POSITIONED仍恰好落在n600/c1625，但数据来自当前App。此时position error 2.4482701811427227e−5m、orientation error1.4548104092106717e−5rad、max|dq|0.0004983072285540402，原稳定计数121/span1.0000000521540642s。末c1658保持误差分别1.5391640982442463e−5m、8.056674426218513e−6rad、max|dq|0.0004878499312326312，原hold检查通过。PARK观察c905..1025为121点/120停发区间，但0/121满足旧PARK，仍NOT_ESTABLISHED；MOVE的2条加速度DEVIATION保留，不作为隐藏C失败开关。

Camera路径 `/World/CR12/link_6/SingleViewCamera`，product `/Render/OmniverseKit/HydraTextures/CR12SingleViewCapture`。本次唯一frame1650，source rational1650/30，receive native c1626/time13.55000070668757、generation601；不是把rational55秒当native时钟。首次OFF确认30机会/30quiet；完成边界最后32/32，updates_enabled=false，observer仍有效、in_flight0。图形actual/expected查询2次；Camera backend错误为空。

OFF位于n631/c1656，W=1654,p=1；最早B=1656，受控尾部c1657、c1658正好2区间。最终command633在c1657提交、c1658实际确认，joint pending为空；不再observe terminal request，不另加FINAL1。guard准备eligibility revision10306、callbacks0/operations0，当前source在OUTSIDE_STEP且started=completed1658。正常C消费时已有数据，`no_pending_data=false`，与joint pending为空分别记录。提交状态record_pending/report/finalize attempted及finalize returned均true；原authority更新COMPLETED/owner/completion_count，bridge不直接写Store。

实际消费事件seq118209进一步记录`guard_sequence=1`、revision10306、guard_active=true、active_callbacks=active_operations=0；OFF/holding/resource_healthy/fresh_identity/FSMaccepted均true。Camera snapshot对象2617487581696、RGBA对象2673057889424与本次custody侧证绑定。yield证据内的guard_entries/exits=0是构造证据时的进入前累计值，不能当作没有进入guard；release事件中的最终entries/exits均为1、rejections0、revision10332、active0。此真实运行没有触发并发冲突或晚到错误，相应反例能力只由本轮CPU覆盖。

紧凑完成交接表`R/completion_handoff.json`和业务块表`R/business_blocks.json`均直接投影本次raw，保留原journal_sequence与raw SHA `947110d22823cfad4f5f7531c861f8163472a8f122a2f3d22172c15318ff0f76`。下面只列关键节点；没有单独时间戳的纯业务事件按原序号引用，不伪造native采样：

| 本次节点 | 原raw序号 | 边界/事实 |
|---|---:|---|
| initialize_off；request绑定；正式claim/binding事件 | 118、119、120、121 | c1，合法owner退出后的主线程服务；domain对象2617040704576。 |
| 首业务块begin；首carrier写许可；request start_motion | 185、186、67433 | 首块原点b2；先有合法Ak再写；到c1025才进入arm/request tick域。 |
| POSITIONED；ON；data；OFF请求 | 115516、115541、115623、115624 | c1625→1626，本次frame1650与request精确对应。 |
| 固定完成尾；最后反馈；当前准备 | 118060、118203、118207 | c1656→1658；尾部实际wall0.578秒，pending已清。 |
| 正式块报告/authority消费；实际receipt | 118208、118209、118210 | 第138块、同短guard，实际outcome/facts与receipt对应。 |
| Camera当前退役；adapter退役 | 118211、118212、118213 | receipt验证后，live资格再次成立，无额外physics。 |
| 原逻辑rebuild；terminal history ACK | 118214、118215 | 旧episode结果保留，新publication与history分开；新增physics0。 |
| artifact保存；终止；seal；release | 118216、118217、118218、118219、118221 | 真实保存确认在ACK后；source关闭仍由原loop管理。 |

当前身份投影另有一项已定位的诊断错误：claim_bound事件seq120的`window_identity=140711207551296`实际来自begin后已清空的fence.window，即None的对象身份；该字段不作为合法窗口证据。实际resolver.source_window_identity与首块begin均为2616372284416（serial0），Ak为2617224788768（serial1），与claim事件保留的真实admission一致；末块窗口serial137、Ak serial138。真实proposal/claim/执行未使用错误日志字段，独立review依据真实resolver/Ak/source顺序。原raw保持此错误；未来emit改为读取retained admission.source_window，并单独保存修改前SHA和CPU验证，不宣称新日志代码在App01运行过。

### 5.2 保存、资源与可证明边界

receipt、Camera/adapter退役、terminal ACK后保存本次 `capture/rgba.png` 和 `metadata.json`。PNG SHA256为 `55cc9edee96c8a1de209f5bf1f2fd63abc68cce69bf413891d620593065b74bd`；metadata SHA256为 `fd982c0677a3d206adda8fd671ac050bf97054178402a6b266da331f387b17d3`；held pixels摘要 `108d06f87c46e533051e21f421012240b7f1cc0d3aa055a938f1e7861875bc8c`。黑色外观/相同像素hash不增加非黑门，也不证明扫描质量；fresh资格由本次request/product/frame/rational/receive/图形证据建立，未读取复制历史PNG作为输入。

metadata记录的是保存过程当时快照，所以其中request.artifact_saved=false/path=null；实际写文件并record_artifact后，最终result记录artifact_saved=true与PNG/metadata hashes。这两个时刻分别保留，不倒改metadata制造提前保存。退役eligibility的active_operations=1是retire_request本身登记的单操作，callbacks=0；不能误读为guard消费时有并发callback。实际retirement revision10323；receipt验证成功，数据在退役后仍持有。

所属树472.765秒，40个held process handles均取得actual_exit_code=0；本次telemetry PID7416也是0。CORE8、AUXILIARY30、UNKNOWN2，全部自然退出，未修改原角色白名单；force/残留为0。原simulation stop调用返回并观察到STOPPED事件，但app.close返回没有观察到。所属树退出后的原CPU postprocess253.797秒单列；supervisor自身因reviewer错误exit1，与它监督的40个进程退出0分别表达。旧运行telemetry非零和RESOURCE FAIL保持原样，本次资源PASS不回写旧报告。

### 5.3 原复核错误与离线修正

原supervisor仅一次解码本次raw，业务审查先完成。物理审查报 `Native/protocol record lacks its accepted owner`：新profile在owner退出后于主线程seal，而共享sequential checker事件表仍把probe_sealed列为必须带callback owner；后半段虽已接受main seal，前置表遗漏了相同分支。另旧entry顶层business_transitions=0是独立执行入口的旧投影，实际bridge/raw为138；它不能继续作为新profile“没有业务接线”的scope证据。原失败、source绑定和0字段均保留。

两处按新profile精确适配，保留其他owner/来源/不学习/不增physics检查；定向CPU07为2方法/9子例PASS，非App运行。首次选用已存在的CPU06编号被exclusive写入检查拒绝，未覆盖CPU06，再使用07。未来入口顶层business_transitions也改为新profile的实际bridge计数，CPU08单方法PASS；原result的0不覆盖，此输出修正没有再启动App。

首次离线`R/offline_review_01.json`继续保留FAIL：初修把seal记录的lock_locked=true也当成callback未退出。实际seal在原control_scope内短时封存，callback active_owner=null、entries=exits=1658、legacy_busy=false；control_owner16304属于合法封存短锁。修复区分callback owner与control_scope，同时仍要求最终runtime的锁/owner已释放；CPU09为2方法/5子例PASS。该复核进程因stdin EOF自然退出，未能保留内存索引，所以为完成独立复核又进行一次必要的当前raw解析，并改用文件命令保留缓存。没有生成另一份全量raw/cache文件，也没有解析历史大raw；各次离线输出不覆盖原失败或App数据，均为App/physics/native操作0。

最终数值复核`R/offline_review_02.json`已完成：16项completion checks全部true，`protocol_records.complete=true/protocol_complete=true/errors=[]`，原artifact SHA全部不变；数值review耗时231.891秒，前置解码另计。本次source1658、carrier903、arm633及目标getter各2291得到独立重建；Camera数据/OFF/退役/release/PNG decode均通过，原PARK NOT_ESTABLISHED与MOVE row695/723两条DEVIATION保留。各离线输出的raw_decode_count=1描述各进程自己的解码；总计原supervisor1次、offline01一次、因EOF丢缓存后offline02一次，没有隐瞒重复解析。

02的详细Camera与canonical结果已完整通过，但继承旧arm reviewer的两个扁平层仍写CAMERA/HOST=NOT_RUN，属于摘要投影矛盾。只修新profile的分层标签，CPU10单方法PASS；`R/project_review_layers.py`从02已验证对象和小handoff生成最终`R/offline_review_03.json`，绑定前序SHA，raw_decode_count=0/numerical_replay_count=0，原02保留供比较。03保留16/16检查与完整协议，并显式列齐用户要求的13层：前12层PASS/ACCEPTED_C，PHYSICAL_STOP仍STOP_UNCONFIRMED；CAMERA=ACQUIRED、HOST=CANONICAL_LIFECYCLE、LEARNING=NOT_RUN。

业务块表138行与交接表27事件均由同缓存投影，关联domain/window/Ak、effective assignment、首proposal/resolution、实际末端q/dq/link6来源和原序号；没有另造完成账本，不向App补发receipt或回写Store。完成后发送文件quit，离线缓存进程自然exit0，已观察PID26792/31348均退出、残留为空，见`R/offline_cache_closeout_02.json`。首次5秒退出检查发生在Python释放缓存期间，其`offline_cache_closeout.json`原记录保留；未强杀、未遗留后台复核进程。

## 6. 运行额度及继承边界

| 类别 | 本轮授权上限/含义 | 实际使用 |
|---|---|---|
| Apps/owned tree | ≤2；每树≤1250秒，累计≤2500秒；关闭≤60秒包含其中 | App01唯一；472.765秒，余2027.235秒和1槽均不再使用；stop intent到所属树清空3.437秒。 |
| 启动/PLAY | constructor≤180秒；stopped Stage≤120秒/120 outer；PLAY≤850秒/3720 outer；Camera init≤30秒/120机会；后定位≤1200 outer | constructor23.422秒；Stage13.875秒/11 outer；PLAY429.422秒/1658 outer；init0.062秒/1返回；后定位34 outer；关闭1 outer。 |
| 原执行域 | b∈[2,4]；前缀1023；carrier提交/返回/消费各≤903；定位≤960；capture≤600/60秒；OFF≤240/30秒；普通request≤1800 | b2；前缀1023；903/903/903，无target异常；定位600tick，capture1tick，OFF30tick，request共631tick（业务5.258333s）。各域按原独立上限。 |
| 业务/来源/physics | 完整D12≤236，业务≤2832；source/view update≤2836；总physics≤2840，含drain≤4 | 138块/1656业务；source与view update各1658；started=completed=1658，初始化2、drain0、pending0，source partial0。 |
| arm/目标读取 | position setter、velocity setter、commit、actual反馈各≤1809；每类target getter≤4645，两类≤9290；原source getter各≤2836 | arm四项各633；两类target getter各2291、合计4582；每类周期source getter1658。最终pending为空，无部分写入错误。 |
| 额外源操作 | static get_coms原一次另记；稀疏sleep查询≤3，不新增轮询 | articulation/carrier get_coms各1659=1658周期+1 static；sleep查询2次（c921/c1025），均实际bool False。 |
| 完成与业务交付 | completion tail＋最后反馈≤12区间/10秒；C/receipt/退役/terminal额外physics=0 | W1654、p1、B1656；尾部2区间，到c1658确认末反馈；extra_FINAL1=0，bridge physics/native calls=0。 |
| 业务一次性事项 | claim/binding/request/C/receipt/有效Camera retire/adapter retire/terminal ACK各一次；普通finalize/无结果ack按块数 | 一次性事项各1；finalize138，中间无结果ack137，逻辑rebuild/history各1，无新episode proposal。 |

保持原 GPU dynamics/TGS、Fabric-off、一个项目 NumPy view、serial owner、app.update/原owner完成等待、PD/质量/惯量/重力/碰撞/solver/stabilization。仅继承已接受的当前 articulation 匿名 session sleepThreshold=0，不保存 USD、不修改 installed/DLL/用户真实配置。固定站位和 WORLD goal、控制器数学、previous/trust/generation、position→velocity→精确读回→commit→下一 actual 事务保持，不补偿底座、不 rollback 部分写入。

Camera 保持一个 product、真实 NEW_FRAME/ReferenceTime/图形 lineage、独立 actual/expected pose、安装/光学、frame/product/request/rational freshness、30 个真实 OFF 机会和末 6 quiet。没有手写 Camera world pose、切换图形发布路线或新增非黑门。黑色 RGBA 可以是本 fixture 的数据结果，不能作为扫描质量、depth、点云或覆盖测量证据。

## 7. 精确命令与证据位置

所有命令工作目录为仓库根；固定 Conda 环境，不使用未确认的激活 shell。以下为本轮已执行命令的复现记录，**不是再次启动授权**；已有编号 evidence 采用 exclusive 文件，不能覆盖。真实 App 只经 owned supervisor 串行启动。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_lifecycle_reconnection/repro/run_cpu.py 06

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_lifecycle_reconnection/repro/prepare_lifecycle_reconnection.py --attempt 1 --reason logs/scan_assignment/20261028_cr12_lifecycle_reconnection/repro/attempt_01_reason.json --cpu logs/scan_assignment/20261028_cr12_lifecycle_reconnection/repro/cpu_lifecycle_06.json

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_lifecycle_reconnection.py --attempt 1
```

子组件原命令：固定环境 `python -X utf8 -B Q/test_cr12_lifecycle_reconnection_bridge.py`、`Q/test_cr12_completion_evidence_guard.py`，以及 `R/canonical_bridge_evidence.py`；精确转录分别在对应 `.txt`。旧 backend 55项选择和命令见 `R/completion_guard_cpu_summary.json`。退出后的离线复核命令与source修复绑定单列，不修改App01原命令。

退出后已执行的完整复核/保护命令如下；offline脚本初版因stdin EOF退出后改为文件命令保留缓存，第二次才使用参数2。`project_review_layers.py`只读已验证小结果，不启动数值回放；保护脚本已有输出，不能覆盖重跑。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_lifecycle_reconnection/repro/offline_review.py

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_lifecycle_reconnection/repro/offline_review.py 2

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_lifecycle_reconnection/repro/project_review_layers.py

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_lifecycle_reconnection/repro/protect.py
```

定向CPU07–10均用同一固定Conda前缀和`python -X utf8 -B R/run_cpu.py 编号 测试ID...`；实际ID分别为`test_cr12_lifecycle_reconnection_supervision.LifecycleSupervisionTests.`之后的：07=`test_main_thread_seal_requires_exact_released_owner_boundary`、`test_new_scope_uses_verified_business_counter_preserves_legacy_zero`；08=`test_future_entry_projection_is_explicit_profile_only`；09=`test_main_thread_seal_requires_exact_released_owner_boundary`、`test_recorded_main_seal_control_scope_after_1658_callback_exits`；10=`test_current_capture_and_business_layers_override_legacy_not_run`。claim诊断命令为固定前缀下`python -X utf8 -B source/isaaclab_tasks/test/test_cr12_lifecycle_reconnection_bridge.py BridgeTests.test_claim_diagnostic_window_is_retained_admission_not_closed_fence`。这些编号已有exclusive证据，记录命令不授予覆盖或重跑。

关键本轮证据：`R/cpu_lifecycle_06.json/.txt`、`R/canonical_bridge_positive.json`、`R/completion_guard_cpu_summary.json`、`R/preflight_01_failure.txt`、`R/preflight_02_failure.txt`、`R/attempt_01_input.json`、`R/attempt_01_reserved.json`、`R/attempt_01_process_created.json`、`R/app_ledger.jsonl`及唯一实际`L/attempt_01/`。没有attempt_02。

保护比较`R/final_protection.json`为PASS/errors=[]：30直接资产、15 installed输入、13历史小证据、accepted plan/AGENTS、4个原controller源与真实用户配置保持；历史大raw/PNG仅核stat未改变。HEAD仍`b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index SHA仍`b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`。没有Git写操作、installed/DLL/系统设置修改或历史清理。未对全仓/全安装做哈希库存；无关dirty/untracked未触碰，保护范围按上述直接输入明确限定。TASK_PROGRESS/REPORT_INDEX仅局部增加当前状态和报告链接，旧交接正文保留。

## 8. 交付范围与停止条件

本轮“完成”最多指当前 E1/M1/N1、单请求 RGBA fixture 的一次正常生命周期。implementation/CPU、真实物理执行、当期 C、receipt、两类退役、terminal、artifact 与资源关闭分别判定；任何一个层面存在有效结果也不自动推出其余层成立。

保留旧PARK未建立、实际DEVIATION、历史telemetry退出非零及资源FAIL；本次telemetry0与RESOURCE PASS据当前证据单列，PHYSICAL_STOP仍STOP_UNCONFIRMED。旧失败不回写。不接实体硬件、第二请求、多机器人、取消重认领、任意任务、连续多episode、策略推理/学习/训练/checkpoint，不重新开展sleep、黑屏或telemetry专项。当前新增权限、实现和最终结果均待用户/GPT审阅，本报告不自行签发REVIEW PASS。

**本轮在当前RGBA fixture一次正常生命周期、离线独立复核和资源交付边界停止；剩余App额度不自动授权下一任务。**

## 9. 辅助证据对应

以下均用本文定义的仓库根相对缩写，`logs/`受既有忽略规则影响，当前本机可取，不暗示新checkout自动包含；未外发或修改忽略规则。

| 结论/检查 | 文件位置 | 关键定位 | 用途及限制 |
|---|---|---|---|
| 正式生产/Q与App冻结绑定 | `R/cpu_lifecycle_06.json/.txt`；`L/attempt_01/preflight.json` | 41/51、185直接输入、source SHA | App01运行版本；后修reviewer/诊断有单独绑定。 |
| 原事件、封存与入口事实 | `L/attempt_01/probe_trace.jsonl`、`probe_result.json`、`result.json` | raw SHA947110…、sealed prefix、lifecycle_reconnection | 原始118223事件保留，包含原错误诊断字段；不重写其标签。 |
| 原失败与真实资源关闭 | `L/attempt_01/supervisor_result.json`、`process_roles.jsonl`；`R/app_ledger.jsonl` | original exit1、40 actual_exit_code0、472.765s | 所属进程退出与监督器复核分类分开。 |
| 业务块与完成交接 | `R/business_blocks.json`、`R/completion_handoff.json` | 138块、source/window/Ak/outcome和raw seq | 从当前raw投影；不另造完成账本，不作为第二authority。 |
| 当前小结果摘要 | `R/runtime_report_facts.json` | 4个当前小JSON SHA/key refs、实际计数 | 便于复核数字；不是独立物理重建的替代品。 |
| Camera guard与软件合成正例 | `R/completion_guard_cpu_summary.json`、`canonical_bridge_positive.json` | 并发11方法、旧backend55、SYNTHETIC正例 | 软件负例和并发交错，不声称真实runtime触发了这些故障。 |
| 离线独立数值与最终分层 | `R/offline_review_02.json`、`R/offline_review_03.json` | 16/16、完整协议、13层、前序SHA/原artifact不变 | 02完整数值重建，03只修扁平摘要；不改原supervisor。 |
| 离线失败/修复与源码保留 | `R/offline_review_01.json`、`R/offline_review_before/`；`R/cpu_lifecycle_07.json`至`10.json` | owner/control_scope误判、原源码bytes/SHA、定向CPU | 不覆盖原FAIL或App绑定，不产生新物理；测试数不累加。 |
| 离线进程退出 | `R/offline_cache_closeout_02.json` | exit0、remaining_process_ids=[] | 初始退出poll另存；没有后台cache进程遗留。 |
| claim窗口诊断修正 | `R/claim_window_diagnostic_fix.json`、`claim_window_diagnostic_cpu_01.txt` | INVALID_PROJECTION、真实resolver/Ak与新单方法PASS | 修正未来日志，原raw中的None身份保留。 |
| 本次数据与保存 | `L/attempt_01/capture/rgba.png`、`metadata.json` | frame1650/三ID/PNG与metadata SHA | 一次RGBA fixture，不等于扫描质量或覆盖测量。 |
| 保护与局部导航 | `R/final_protection.json`、`R/navigation_update.json` | 直接输入PASS、HEAD/index、旧交接字节后缀 | 非全仓库存；导航只表达本轮结果待审。 |
