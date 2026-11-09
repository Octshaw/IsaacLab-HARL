# CR12 Active-Scope Budget and Failure Closeout — 正式实施与唯一有界共享任务运行

日期：2026-11-05（Asia/Shanghai）。新增结果待用户/GPT审阅；不签发 REVIEW PASS。

本轮正式接线、定向 CPU、唯一 App、一次全流复核及报告已收口。App 在 c6683 发生真实 1 秒 handoff 超时并有界退出，保留三 C/零 ACK；四任务闭环与正式资源合同未成立。完整字节及已发生前缀语义复核通过。native 时序暴露的 TIMEOUT 后延迟锁存缺口已作窄离线修补并通过定向 CPU，标记 **POST_OWNED_RUNTIME_NOT_REVALIDATED**；未追加 App。

仓库 `E:\Project\IsaacLab_HARL`；固定解释器 `C:\isaacenvs\isaac45_harl\python.exe`。下文 `E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`G=logs/scan_assignment/20261105_cr12_handoff_closeout_recovery/`，`R=G/repro/`，`A=G/attempt_01/`。所有相对这些缩写的路径均从仓库根展开。

直接前置：[已限定接受的 handoff/失败收口设计](../20261104/CR12_HANDOFF_WAIT_AND_FAILURE_CLOSEOUT_REVIEW_PLAN.md)、[前次 speed-margin 实施与运行报告](../20261104/CR12_SHARED_TASK_SPEED_MARGIN_IMPLEMENTATION_AND_RUNTIME_REPORT.md)。前置报告形成时的待审文字、3 C/0 ACK、旧超时与 review FAIL、历史退出事实均保留。

## 八项直接回答

| 问题 | 本轮结果 |
|---|---|
| 活动 scope 与历史保留 | 两机真实 FSM/binding/代际和原操作起点选取；READY_OFF/已结束阶段排除，当前任务与 peer 活动阶段保留。全流6683份预算、3441次退休 Camera 排除，历史对象未删除。 |
| 选中预算、wait 与 release | 全部选原1秒 watchdog；最后 TIMEOUT elapsed=1.000 s，owner/当前 release 等六谓词缺失；release 比 deadline 晚0.344 s，不能倒签 READY。 |
| 首次截止是否贯通 | raw hard 包真实贯穿 supervisor/entry/outer，预留仅扣一次，重入不续时；但本次执行版本的 TIMEOUT→正式锁存有0.328 s后移缺口，后述离线修补不能冒充本次 native 已满足。 |
| worker 退出与迟到 release | 本次真实迟到 finally/release 后才由 main 形成大快照与 seal；permit 持续关闭，三 C不撤销，第四 C/ACK不补，最后两机副作用分别计账。 |
| seal、快照与尾部 | 原子 prefix、Python owner静止快照及后六行分别验证；copy不声称全native原子，整文件仅一次解码。 |
| 设备与订阅实际执行 | timeline.stop 返回，app.close 开始；资格检查时STOPPED缺失，Camera release/入口私有shutdown均NOT_EXECUTED。晚到source STOPPED和进程exit0不追认调用。 |
| 任务、归属与第三请求 | 三 C：r0任务1、r1任务2/3；r0任务0完成运输/定位且收到RGBA，但OFF/C未完成。2/2请求、3PNG、ACK0；没有第三请求native覆盖。 |
| 复核、评价、资源与物理停止 | 完整字节及已发生前缀语义verified=true、episode complete=false；H-AUC/makespan=null。41实际exit0且无force，正式资源合同FAIL，STOP_UNCONFIRMED。 |

## 正式实现及合同边界

继续使用 `cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2` 和 `active_consumption_linear_margin_v1`。`failed_closeout_v1` 是本轮显式软件合同标识，通过 supervisor、frozen input、entry、runtime 和 reviewer 传递；未复制第二物理 profile/runtime/日志平台。普通旧入口不带此标识时保留原默认路径。

`E/_cr12_failure_closeout_contract.py` 是无 native 调用的窄预算辅助模块；正式代码不导入日期 repro，不执行 AST 候选。现有 `_cr12_multi_robot_runtime.py`、`_cr12_multi_robot_handoff.py`、`_cr12_multi_robot_camera.py`、`_cr12_sequential_legacy_runtime.py` 和 `_cr12_carrier_reference_runtime.py` 承接活动 scope、首错和原 finally。entry、compact recorder、原监督与现有增量 reviewer 承接实际行政截止与投影。完整相对起始 dirty 工作区的差异另存 `R/task_delta_prelaunch02.diff`，不以 HEAD diff 冒充本轮差异。

| 正式修改组（均为 E/，Q另标） | 本轮职责 |
|---|---|
| `_cr12_failure_closeout_contract.py`（新增）；`_cr12_multi_robot_camera.py` | 纯合同、hard/soft一次扣减、实际FSM/代际复制与活动范围 |
| `_cr12_multi_robot_runtime.py`、`_cr12_multi_robot_handoff.py`、`_cr12_sequential_legacy_runtime.py`、`_cr12_carrier_reference_runtime.py` | 原首错/owner/控制链的窄接线、时点、失败有限退出和合法快照 |
| `run_cr12_carrier_transfer.py`、`run_cr12_carrier_poisson_reference.py`、`run_cr12_mounted_transfer.py`、`_cr12_compact_closeout_io.py` | 原入口真实预算与marker、关闭调用资格、最终copied projection |
| `supervise_cr12_carrier_poisson_reference.py`、`supervise_cr12_shared_speed_margin.py`、`_cr12_shared_speed_margin_supervision.py`、`_cr12_multi_robot_supervision.py`、`_cr12_two_task_run_group.py` | 显式合同与新独立组、真实owned硬截止传入、独立review外部预算交叉绑定 |
| `_cr12_multi_robot_handoff_review.py`、`_cr12_multi_robot_review.py` | 原流内预算/FSM/身份/失败截止/尾部投影校验 |
| Q/`test_cr12_failed_closeout_fixture.py`、`test_cr12_failed_closeout_runtime.py`、`test_cr12_failed_closeout_entry_budget.py`、`test_cr12_failed_closeout_persistence.py`（新增）；Q/`test_cr12_atomic_probe_seal.py` | 正式生产入口短CPU、明确SYNTHETIC端口、旧fixture默认兼容 |

先前已存在的动态 Arm 合同源码绑定和 `write_probe_seal` writer 锁内 prefix/追加原子性直接复用，未称为本轮新增修复。旧原子封存 Q 的 `SealFixture` 只继承 ReferenceRuntime 却借用 M2 emit，本轮补入 M2 构造器已有的默认 `failed_closeout_enabled=False`；before 字节和失败结果均保留。

### ACTIVE_SCOPE_BUDGET

每次 `outer_return` 同步记录后采样正常 wait 起点，原 1 秒行政 watchdog 和固定本 outer deadline 保留。预算使用两机现有锁内复制的 Camera FSM、binding、request ordinal/episode generation、revision、操作原始起点及 retirement 状态，不把保留对象等同于活动操作。

| Scope | 适用条件和原起点 | 原额度／处置 |
|---|---|---|
| PLAY | 原 PLAY 已启动 | 12500 s；不从检查时刻重新计时 |
| 初始化 | 原初始化活动已开始；未开始显式排除 | 原两机初始化范围，单机 30 s/120 机会；辅助等待映射保留原联合 60 s |
| ACTIVE_TASK | 当前 slot.binding 与请求代际一致 | 每活动请求 5000 s |
| ACTIVE_CAPTURE | CAPTURE_STARTING/WAITING_DATA/DATA_RECEIVED、原 capture_boundary | 60 s；peer 也参与 |
| ACTIVE_OFF | CAPTURE_CLOSING/CLOSING_AFTER_FAILURE、原 close_boundary | 30 s；继续业务资格仍取决于原失败状态 |
| COMPLETION_TAIL | 当前 tail 尚活动且属于当前 binding | 原 tail 起点 +10 s |
| 已结束 Camera 阶段 | SUCCEEDED_OFF/FAILED_OFF/STOP_UNCONFIRMED，或当前代际已 retired | 退出 capture/OFF min，保留对象、custody、receipt、错误与历史边界 |
| READY_OFF/运输/定位 | 没有活动 capture/closing | 排除 Camera 旧时限；当前 request、PLAY 与 peer 活动 scope 仍生效 |

未知 FSM、缺活动起点或身份矛盾沿原错误语义失败并保留原因；不授予无限余额。不得持 Camera/domain 锁进入 Condition 等待。每 outer 的 `m2_handoff_budget` 保存采样、began、timeout、deadline、全部 terms/excluded/selected；只在必要 begin/end/转换记录，不在每轮轮询 fsync。

用途是修复退休 Camera 旧 OFF deadline 对后续任务的错误裁剪，依据是已审设计及本轮明确授权；阶段仅为当前正常等待。真实活动 scope 用尽仍拒绝。本轮保留 1 秒是行政边界，不声称已校准全部 native 调度，也未将旧 0.265 s 硬编码进新运行。

### CURRENT_BOUNDARY_HANDOFF

原 `ready()` 保持实际 clock/source、durable exit receipt、owner/锁/busy 释放、callback outer/序号关联，满 D12 还需要原 main service/下一 Ak。Event 只唤醒；ready-before-timeout、零 physics 分支及合法 pending 的下一 physics 反馈语义保持。没有新增“controller pending 必须为空”的全局推进条件。

新增诊断区分 source 获取、数值控制结束、durable exit 写入开始及实际返回、owner 实际释放、release 记录开始和内存发布。尚未返回的 write 不在自身行伪造返回时间；后续已有事件携带真实观察。elapsed 是实际路径总耗时，包含记录与调度开销，不是 Condition 纯阻塞时间。

独立 HandoffReviewSink 检查每 outer 固定预算算术、selected-min、PLAY 外部 deadline、当前 task binding 覆盖、两机 Camera 实际 ON/OFF/retirement 事件关系及原 handshake。源计数/数值/Camera/业务检查继续由原各 sink 执行；预算标签不替代原事件证明。

### FAILURE_LATCH_AND_FIXED_CLOSEOUT

原 ReferenceRuntime 的首错/secondary 语义保留，通过窄 before/after hook 先关闭目标入口、next-update permit 和原 stop 意图。worker 不在持 owner 时执行新的大 summary/seal，仍走原 finally。同步首错锁、writer 和 native 调用不能抢断，本实现未承诺抢断能力。已进入 setter 的 attempt/return/readback/commit/pending 不撤销；迟到 release 只用于退出，不能恢复 episode、补 C/ACK 或补 partial D12。

实际 supervisor 在 resume child 前传入 raw hard 包，`deadline_kind=RAW_HARD_NOT_RESERVE_SUBTRACTED`，source 为 `owned_supervisor_before_resume`。统一时钟域为 `python.time.monotonic.system_wide`，本机实现 `GetTickCount64()`；epoch 仅记录 marker 观察时间，不转换混用 native sim time。

`Dsoft = min(Dclosing_hard−5, Downed_hard−10, Dcumulative_hard−10, applicable DPLAY_hard)`。

closing 起点取首次 failure/stop 来源与更早 closing 的最小值，硬上限仍 60 s；5/10 s 是原行政预留，不是测得退出时延。源时刻和实际 marker 落盘时刻分别保存；normal stop 后出现首错会升级 evidence，但不会续发 60 s。PLAY 起点只由原 entry 实际启动建立；没有启动的 scope 不伪造。soft 以后不启动新的大 summary/阻塞等待，原外层监督继续有界处置。

### FAILURE_SNAPSHOT_AND_SEAL

主线程检查真实 owner、owner lock、busy、控制 owner 和原 Python wrapper 后，以非阻塞 idle-control lease/runtime RLock 获取快照资格。资格不成立或 soft 已到，保存明确 partial/UNKNOWN，不强清 owner/锁，不补完整业务字段。

原成功 seal 路径保留。失败完整快照记录 `PYTHON_OWNER_QUIESCENT_FAILURE_SNAPSHOT`，同时明确 `copied_fields_not_atomic_state=True`、`native_event_dispatch=NOT_CLAIMED`：这些项目内控制锁不证明 Camera/native 全部状态同刻采样。该标签在 final02 后作一字段纠正，并进行受影响定向复测。

原 `write_probe_seal` 在 writer 锁内取得实际 prefix、绑定 copied probe、追加/fsync并返回同一 receipt；compact/内存采用返回 probe，锁内不反取 runtime/recorder 锁或调用用户回调。prefix 原子性与全 runtime 同时采样是不同结论。seal 后实际 release/cleanup 尾部保留；后续首错进入最终 partial projection，但不重写先前 sealed snapshot。

### DEVICE_CLEANUP

资格检查未调用为 NOT_EXECUTED，不消耗实际 Camera release 机会；实际调用后失败/未知不隐式重试。生产使用原 `close_reference` 主线程调用点、timeline.stop 实际返回、STOPPED 观察及 Python callback 返回时间、outside-entry-update 和 owner/wrapper 状态建立局部资格，未迁入 CPU 合成 dispatch-finished token，也未声称全引擎 join。

失败时不增加 app.update/physics 来获得 STOPPED、补 pending 或 C。原一次 timeline.stop、Camera release、私有 shutdown、app.close 分别记录实际资格/attempt/return；不能建立资格的步骤单列 NOT_EXECUTED。耗时保存之后、开始 native stop/app.close 之前再次检查 soft，避免凭过期资格发起新工作。进程退出不补填设备 release，不构成独立物理安全停止。

## CPU 验证和源码版本

全部检查使用正式生产入口/组件；plant、Camera 设备、完成反馈和时序端口明确 SYNTHETIC。没有初始化 Kit/PhysX/CUDA，没有真实故障注入。微型 journal 检查原 transport integrity 与 independent HandoffReviewSink，不冒充省略运动部分的全 NumericSource/BusinessCamera native 验证。

固定集合 `cpu_final02.json`：17 methods /21 subtests PASS，71.782 s，153 份真实 pre/post 哈希稳定，142 个实际 loaded modules，39 个另行注册直接输入；其中未导入文件的绑定不等于运行旧 Q，after-only 为零。正常短对照 50 source、48 business intervals、四 D12、四 C/receipt/retirement、ACK1；失败短链 46 source、44 business intervals（三 D12 加八区间）、三 C/ACK0。不是旧 c3261/七区间的重现。

之后仅纠正 snapshot 原子性标签及对应断言，`cpu_metadata01.json` 启动执行版定向三方法/五子例 PASS，10.562 s；152 份 pre/post 稳定、139 loaded/39 registered、after-only 零。三个方法与原 17 重叠，覆盖不累计为 20。metadata01 绑定启动字节，final02 保留完整集合在其自身版本上的结果。

保留的迭代：interface01 两个 fixture 错误 → interface02 4/8 PASS；runtime01 teardown 合成异常未恢复且同期 source 漂移，整体 FAIL → runtime02 定向一方法 PASS；final01 新 15 方法通过但旧 atomic 夹具缺默认字段导致整体 FAIL → final02 17/21 PASS。各原结果未覆盖；版本差异、精确命令及 12 类覆盖矩阵见 `R/report_notes_cpu.md`。没有重跑旧全路线、旧长请求或旧多 GB raw。

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_handoff_closeout_recovery/repro/run_cpu.py final02 test_cr12_failed_closeout_runtime test_cr12_failed_closeout_entry_budget test_cr12_failed_closeout_persistence test_cr12_atomic_probe_seal.AtomicProbeSealTests.test_stale_snapshot_interleaving_and_three_copy_identity test_cr12_atomic_probe_seal.AtomicProbeSealTests.test_append_and_compact_failures_preserve_first_error_and_stop
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_handoff_closeout_recovery/repro/run_cpu.py metadata01 test_cr12_failed_closeout_runtime.FailedCloseoutRuntimeTests.test_late_exit_after_timeout_real_chain_seal_review_and_cleanup test_cr12_failed_closeout_runtime.FailedCloseoutRuntimeTests.test_idle_seal_lease_runtime_lock_soft_deadline_and_first_error_race test_cr12_atomic_probe_seal.AtomicProbeSealTests.test_stale_snapshot_interleaving_and_three_copy_identity
```

## 唯一 App 与冻结额度

新独立 G，attempt_01；prepare 不创建进程，随后唯一 supervise 调用即消耗本轮唯一额度。无 App2、免费预热、重 PLAY/reset、恢复组或下一 episode。实际命令（cwd 仓库根）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_shared_speed_margin.py --run-group logs/scan_assignment/20261105_cr12_handoff_closeout_recovery --closeout-contract failed_closeout_v1 --attempt 1 --prepare --preflight-input logs/scan_assignment/20261105_cr12_handoff_closeout_recovery/repro/preflight_input_final01.json
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_shared_speed_margin.py --run-group logs/scan_assignment/20261105_cr12_handoff_closeout_recovery --closeout-contract failed_closeout_v1 --attempt 1
```

planning_v_max=`0.08356571126164536 m/s`；actual 门保持原表达式 `0.1+5e-6 m/s`。E1/M2/N4 五 pair、nearest/resolver、唯一 authority、D12、共同几何/contact、PD/DLS/trust、Camera freshness/C 条件不变。没有回零、错峰、peer 停车、旧 PARK PASS、精确零速、非黑图像或先消除 STOP_UNCONFIRMED 的新条件。

| 额度 | 原上限 |
|---|---|
| owned 单次/累计 | 各 13000 s，仅一次 |
| constructor / stopped stage | 180 s /120 s、120 outer |
| PLAY / closing hard | 12500 s、19144 outer /60 s，均包含于 owned |
| 单机初始化 /request | 30 s、120 机会 /5000 s、普通 1800 tick |
| position /capture /OFF /tail | 960 反馈 /600 tick、60 s /240 tick、30 s /12 区间、10 s |
| post-position outer | 1200 |
| 初始化 /business /D12 | 4 /14100 /1175 |
| source/scene同步 /两机 source 行 /physics | 14104 /28208 /14108，含最终 drain≤4 |
| carrier first/later；r0/r1/联立 | 3630/3413；7043/8563/10453 |
| 每种 joint setter/commit/actual feedback | r0≤12093，r1≤13077 |
| 每机每类 target getter | r0≤26201，r1≤27185；两机两类总≤106772 |
| Camera | 两设备/product/init/release；请求配额[2,3]、总任务4；每类graphics/OFF/opportunity≤[2400,3600]，四请求联立各≤4800 |
| 评价 H | 逻辑117.5 s；native `117.50000612810254 s`，非 PLAY 墙钟 |

实际 raw hard 包 started=issued=`36318.593`，owned=cumulative hard=`49318.593`，prior=0；entry received=`36330.265`。PLAY 实际起点=`36338.671`，hard=`48838.671`；原传输包中尚未启动的 PLAY 保持 None，entry 单独记录实际新事实，不修改包或再次扣预留。完整 actual binding 由 command/entry/最终 outer 三份小记录及 reviewer 外部期望交叉核对。

## Native 观测、完整复核与资源结果

### SHARED_TASK_LIFECYCLE：保存的运行事实

唯一尝试在 c6683 / native time `55.691669571213424 s` 首错停止，category=`M2_HANDOFF_NOT_ESTABLISHED`，where=`m2_current_boundary_handoff`。entry classification=`M2N4_SHARED_SPEED_MARGIN_PREFIX_ONLY`，probe_evidence_complete=false。原 nearest 顺序为 r1/task2、r0/task1、r1/task3 的三个已确认 C；r0/task0 未完成。三 receipt、三 Camera/adapter retirement、ACK0，556 个完整 D12、6681 个业务区间=6672+9 partial。不能把 partial 九区间补成下一 D12。

r0/task0 从 c2642 开始第二条路线，3412/3412 targets 完成，末 target3411 在 c6053 提交；最后已 positioned=true，实际定位完成反馈在 c6654，处于 ARM/HOLD_OFF。r1 保持 IDLE_MAINTENANCE。两机 c6683 source 均已接受。独立复核确认四次 RGBA 接收，但只有三份保存 PNG、三个 C/receipt/退役；r0 最后 Camera 仍 CAPTURE_CLOSING。positioned_at=4644 是 command/generation 字段，不是 source c4644。

### 当前 boundary、真实超时及失败快照

从 c3313 起的有界现场抽样已观察到 r0 运输＋r1 idle：r1 的 SUCCEEDED_OFF 历史对象仍在、retired=true，旧 capture/OFF scope 被明确排除；正常等待分别有 0.515、0.484、0.438 s 等 READY 事实。越过旧失败区间没有作为本轮终点。本轮未改变原 1 秒上限。

最后预算（entry 保存 projection，不冒充全流结论）：

| 字段 | 实际值／解释 |
|---|---|
| wait began / budget sample | `39749.062` |
| normal fixed deadline / timeout | `39750.062` / `1.000 s` |
| selected-min | NORMAL_ENGINEERING_WATCHDOG |
| r0 ACTIVE_TASK 剩余 | `2834.469 s` |
| r0 ACTIVE_OFF 剩余 | `13.797 s`，实际 CAPTURE_CLOSING，未耗尽原 30 s |
| PLAY 剩余 | `9089.609 s` |
| r1 Camera | SUCCEEDED_OFF、retired；原历史边界保留并 excluded |
| first failure / stop source / marker / closing origin | 均 `39750.390`；共享真实来源，未由同步 failure 记录重新发时间 |
| durable writer/owner release/release 内存发布 | 保存的时钟值均 `39750.406`，比正常 deadline 晚 `0.344 s`；数值精度受原 monotonic 时钟分辨率限制，不宣称这些动作原子同刻 |
| 主线程快照时点 | `39750.406`；Python owner quiescent，partial=null，copied_fields_not_atomic_state=true，native dispatch NOT_CLAIMED |
| closing hard / failure soft | `39810.390` / `39805.390`，原 60/55 s，从首错起计算；owned/cumulative 与 PLAY 原硬截止未改 |

独立 TIMEOUT 行 seq1022797 的 decision=`39750.062`、waited_seconds=`1.000 s`。当时 entries=6683、exits/last_exit=6682、owner 为 c6683/thread21688，release 仍属于 c6682。缺失六项为 owner_absent、owner_lock_free、legacy_not_busy、release_clock、callback_outer、accepted_exit_sequence；pending_zero/outside_step/current_clock/release_present/current_source 为 true。不能把 `failure_at−began=1.328 s` 冒充 wait elapsed，也不能根据封存后 entries=exits 倒签先前 READY。

本轮运行版本存在明确缺口：TIMEOUT 判定后先调用诊断参数与同步 wait_end 记录，原异常随后进入 fail，导致 failure_at/closing origin 比 decision 后移 `0.328 s`。marker 与该已锁存源时刻贯通、预留扣一次的事实仍成立，但**不能据此声称“检测失败即建立首次关闭起点”已在 native 满足**。区间包含锁获取、复制、日志/前缀处理、异常展开与调度，不能全部归因于 writer 或 SDK。文末离线修补保留本次缺陷及原始时刻，不改写 native 结果。

回调 entry=`39749.031`、source 记录开始=`39749.640`、control interval 记录开始=`39749.781`；exit/release 相关记录为 `39750.406`，其真实顺序由 journal receipt 验证。全流共有6683次预算，全部选中原 watchdog；退休 Camera 排除3441次。

迟到 release 没有恢复 permit。原 worker finally 退出后，主线程才形成大快照和原子 seal；未补第四 C/ACK、pending 反馈或额外 physics。封存内 seqguard 的 lock_locked=true/control_owner=主线程是实际 idle-control 租约，不是 worker owner 未释放的证据；active_owner=null、legacy_busy=false、entries=exits=6683。

### 实际副作用与 pending

| 口径 | r0 | r1 | 限制／解释 |
|---|---:|---:|---|
| carrier native attempts / returns | 5300 /5300 | 1849 /1849 | 联立7149；原上限未扩大 |
| 每种 joint native position/velocity setter attempts / returns | 4674 /4674 | 5658 /5658 | host 意图不能冒充实际 native call |
| commit | 4674 | 5658 | 无 rollback |
| actual feedback | 4673 | 5658 | r0 仍有一个 committed pending，不补反馈 |
| 每种 target getter | 11357 | 12341 | 两机两类总47396，未因本轮诊断增加原生调用 |

r0 command4674@c6683 已 commit 且 pending。r1 command5659@c6683 的 host transaction 记录 position intent attempt，但 returns=[]；入口关闭阻止了后续 actual native-call ledger 增加，结果 STOP_NO_COMMIT、generation 保持5658。不能把该 host 尝试计为 native setter 已返回，也不能把两机写入一概记成未执行。原首错与该 gate-closed secondary 分别保留。

### DEVICE_CLEANUP / RESOURCE_CLOSEOUT：先落盘的小事实

attempt_end 在完整 raw review 前保存 owned/cumulative=`3445.532 s`，实际已记录41个 PID＋creation_filetime/owned handle 身份与退出，target/Conda exit0、remaining=[]、无 force/termination。41 是本次观测值，不是沿用历史常数；剩余9554.468 s 不产生第二 App 槽，slots=0。closing elapsed=`13.735 s`，未超过原硬截止。

timeline.stop 确实返回；`39758.375` 的 Camera/私有 shutdown 资格检查时 STOPPED 尚未观察，故 Camera release actual_attempted=false、结果 NOT_EXECUTED，source_exit_cleanup 也 NOT_EXECUTED。之后 app.close 内出现 STOPPED 并更新 entry 的 stopped observation，不能倒签此前资格。`source_STOPPED_cleanup` 仅表示原 source STOPPED callback 返回，不等于入口 demo.on_shutdown，更不是 Camera release。

app_close_started=true，app_close_returned=`NOT_OBSERVED`，post-close clock UNKNOWN。退出码0不补填这些未观察返回，也不将未执行的设备 release 改为成功。

最终 supervisor 为 `BOUNDED_ATTEMPT_CLOSED / ATTEMPT_STOP`，exit1、passed=false、advance_allowed=false。process_exit_pass=true，而 resource_closeout_pass=false、core_exit_status=FAIL、simulation_stop_status=FAIL、all_processes_natural_exit=false。角色计数为 CORE9/AUXILIARY30/UNKNOWN2；auxiliary_reclaim_status=AUXILIARY_NATURAL_EXIT，unknown_processes_natural_exit=true，owned_remainder_status=OWNED_REMAINDER_ZERO。41个真实退出码均0与正式资源合同 FAIL 分别保留。

资源失败的直接证据缺口是原 role journal 只有41个 role_discovered 和1个 role_evidence_update，没有 `core_normal_exit_observed`；原 core timing 谓词要求该观察位于 closing 起点到 core_wait_s=55 的窗口，故不成立。不能根据最终退出记录回填一个过去时点事件，也不把 Camera 未 release 擅自替换为此资源门的原因。

command recorded_at=`2026-11-05T01:07:40.161+08:00`，owned ended_at=`02:05:05.685+08:00`。离线后处理587.750 s 与 owned3445.532 s 分开，后处理开始时 owned remainder=[]；ledger 在 `02:14:53.675+08:00` 完成 reserved→process_created→completed，App余额0。constructor9.188 s、closing13.735 s 均在原上限内。

### ARTIFACTS_AND_EVALUATION / INDEPENDENT_FULL_STREAM_REVIEW

原 supervisor 在资源小事实之后完成唯一全流遍历：`1,022,813 rows /4,160,696,868 bytes`，decode_passes=1，stream elapsed585.5 s；全文件 SHA256=`3da8e801dcdf58ec82415d5c80f599148d1cb1009e7881202415c3e6ba77a60d`。transport integrity_verified/semantic_verified 均 true，errors=[]；overall verified=true、complete=false。RAW_PREFIX=PASS、INDEPENDENT_SEMANTICS=PREFIX_ONLY，原 review_result 的 full_independent_semantics/semantic_complete=false，因为完整任务未成立。verified 不是无首错或四任务成功，review_result.status=COMPLETE 只表示离线处理完成。

seal 所引真实前缀 last_sequence/write_count=`1022806`、byte_end=`4147484376`、prefix SHA256=`658d1aa1348da1a477a733e6f9ccc9d987e6625f98c8c73df1e92a706c1b621e` 已通过独立验证。probe_sealed 为 seq1022807；其后六行完整保留并验证，含重复 closeout end/blocked、seq1022812 的 Camera NOT_EXECUTED 和 seq1022813 的晚到 source_STOPPED_cleanup。该末行前后均c6683、owner_absent=true，physics.stopped=true；不将“晚到 STOPPED”写成未发生，也不倒签先前清理资格。

来源与数值、场景/几何/路线、Camera/authority/D12/receipt、handoff 的已发生前缀均独立验证，没有数值首错。compact seal 与 recording clean 为 true，stop_and_recording/source_exit_cleanup 为 false。某个 scoped business.failed_runtime=false 仅反映其识别事件类，不能覆盖原 first_failure 和整体不完整结论。复核采样 peak RSS=554942464 bytes、transport max_live_rows=1；未声称严格常数内存。没有复跑第二遍全 raw。

评价投影 consistency/projection errors=[]，按唯一 authority C 归约：

| 指标 | 本次结果及范围 |
|---|---|
| completion rate /每机完成 | 0.75 /[1,2]，任务[1,2,3] |
| 实际请求 | [2,2]；无第三请求新增 native 覆盖 |
| 三 C 时点（business origin 后） | 13.800000719726086、22.000001147389412、27.000001408159733 s；source c1658/c2642/c3242，authority receipt138/220/270 |
| observed business /固定 H | 55.67500290367752 s /117.50000612810254 s |
| makespan /terminal ACK time | null /null，right_censored=true |
| AUC_H | null，UNKNOWN_UNOBSERVED_FUTURE；未外推剩余时域 |
| observed prefix area /AUC | 26.056251358939335 s /0.4680062864840593 |
| 已接受业务 source 窗口 AGV 平移 r0/r1 | 1.9660750062361538 /0.6504424049277062 m |
| 同窗口绝对 yaw r0/r1 | 0.8000000969899278 /0.5999938682651618 rad |
| whole-attempt physical path | null/UNKNOWN，不能把业务窗口路径补成整 App 路径 |
| all_tasks_complete /lifecycle_chain_complete | false /false；episode_success 原投影为 null |

路径窗口包含6682个 accepted source/6681个连续相邻区间，missing_adjacent_pairs=0，其 COMPLETE_SOURCE_WINDOW 标签仅限此窗口。评价 lifecycle.business_intervals=6672 是完整 D12 归约计数；实际6681还包括失败时九区间，两个范围不互换。t0 position 有600 source ticks、319.0 wall seconds；capture 一 source tick、0.766 wall seconds；其 request/OFF 和 r1 idle 的 scope 没有匹配 end，保留 null/MISSING_MATCHING_END。

三次合法 decision window、四个合法机器人决策行产生四 claim，forced continuation823/other forced287 不算新决策。原 metrics.resource_closeout_status=UNKNOWN、failure_facts=null；本报告从独立绑定的 supervisor/entry 补充资源 FAIL 和实际首错，没有重写 metrics 文件。完整 episode 未成立，prefix AUC 不能作完整 H 的性能比较。

Camera 各计数：graphics queries[4,4]，OFF outer readbacks[59,62]，opportunity consumptions[57,60]，均未扩张原额度。初始化2、source/physics6683、两机 source行13366、business6681、实际 drain0、closing outer updates0。`R/live_bounded_observations.jsonl` 仅是明确 byte range 的新 raw 有界尾部进度采样，不是额外全流 review；旧 raw 内容读取始终为零。

现成独立数值摘要中，route观察范围 actual root 线速度峰 r0=`0.0840840420451`、r1=`0.0839371819052 m/s`，低于原 `0.100005` 门；root-native−FD残差峰分别 `0.000742950754190` /`0.000715562312861 m/s`，原界0.0017。四路线 active premise pass=1888/903/946/3412，fail/unknown均0。carrier–packet消费位置误差峰两机均0，姿态误差峰 `3.389621117122e−8` /`7.455703887604e−9 rad`（不是角速度）。这些是 accepted copied-source 复算范围，不保证连续时间速度；未保存的全范围carrier/FD速度和root/carrier角速度峰保持 null/NOT_RETAINED，未补读raw取数。

native API provenance getter总数[203168,205136]、共408304（区别于 target getter47396）；原16个contact views及实际source调用校验成立。原 acceleration_deviations=[1,4] 诊断计数保留，不能删去或改称速度硬门失败；没有 numeric 首错。所有已列 source/physics/carrier/joint/target getter 计数在原额度内，末项未完整验收的边界依然保留。

### PHYSICAL_STOP

保持 STOP_UNCONFIRMED。完成前三 C、Camera 历史 OFF、owner 静止、timeline.stop 返回、晚到 STOPPED 和进程 exit0 都不能替代独立物理安全停止证据。本轮没有添加归零、刹车、清速度、wake 或新探针来改变该标签。

## 唯一 App 后的窄修补：先锁存 TIMEOUT，再记录同步诊断

这项修补直接处理本次实际日志揭示的0.328 s缺口，未改变原1秒阈值、ready-before-timeout、运动/Camera条件或行政额度。先保存三份实际执行字节到 `R/post_owned_before/` 并与 `A/preflight.json` 逐一核对：两个生产文件及对应正式Q。原 raw、entry、preflight、ledger、完整review和指标保持不变。

当前 `_cr12_multi_robot_handoff.py` 在判定TIMEOUT后携真实decision/outer/target信息调用原 `runtime.fail` 一次；`_cr12_multi_robot_runtime.py` 在原串行首错hook内使用该decision作为failure来源，先关闭target/seq_stop/permit，再采样有限的nonblocking谓词，随后才进入stop/failure/诊断IO。谓词明确标记 `AFTER_FAILURE_GATE_CLOSED_BEFORE_FAILURE_IO` 并保留自身观察时点，不假装全态与decision原子同刻。wait_end之后直接进入原close，不重复raise同一个TIMEOUT制造secondary；诊断写异常仍只作为后续secondary。旧非显式合同路径保持。

定向 `cpu_postowned01.json` **7 methods /6 subtests PASS，48.516 s**；152份源码pre/post一致、139 loaded/39 registered、after-only和forbidden imports均空。新增两子例在真实failure journal入口检查首错/gate/stop intent/closing已固化，合成延迟0.328 s，再在wait_end合成延迟2 s并让真实owner线程迟到退出；分别正常返回或抛OSError。二者都不续deadline、不替换首错、不恢复permit。另覆盖真实late-exit→seal→微型独立review、正常四C/ACK、显式/旧默认零physics及实际entry预算/marker。未重复长期占锁组或整套17；7方法也不与启动前数量相加冒充新全量覆盖。

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_handoff_closeout_recovery/repro/run_cpu.py postowned01 test_cr12_failed_closeout_runtime.FailedCloseoutRuntimeTests.test_timeout_decision_latches_before_diagnostic_IO_without_deadline_renewal test_cr12_failed_closeout_runtime.FailedCloseoutRuntimeTests.test_late_exit_after_timeout_real_chain_seal_review_and_cleanup test_cr12_failed_closeout_runtime.FailedCloseoutRuntimeTests.test_shared_normal_terminal_control test_cr12_failed_closeout_runtime.FailedCloseoutRuntimeTests.test_normal_zero_same_thread_wrong_epoch_and_full_vs_partial_D12 test_cr12_multi_robot_handoff.MultiRobotHandoffTests.test_zero_physics_then_same_thread_and_repeat_service test_cr12_failed_closeout_entry_budget.EntryBudgetTests.test_actual_supervisor_package_entry_and_nonrenewing_deadlines test_cr12_failed_closeout_entry_budget.EntryBudgetTests.test_actual_compact_marker_preserves_source_origin_despite_delivery_latency
```

当前CPU SHA256=`c62fc63b5527c2c1f058f7da026f0b379f2522cfe90b3c18e578701f40e74b37`；实际执行字节/当前字节/补丁和CPU绑定为 `R/post_owned_revision_final01.json`、`.diff`。此修补没有证明当前1秒适合所有native调度，也没有验证符合资格的真实Camera释放分支、永久native/IO占用退出或第三请求；它不能替代本次失败数据。**新增App=0，当前修补native未复验**。

## 保护、交接及辅助证据

本轮初始73项直接输入和必要addendum有独立starting hash；prospective修改有byte-exact before。`R/protection_prelaunch02.json` 记录启动前17项已存在文件修改、5项正式新文件、22文件AST；受保护直接输入、HEAD/index和旧raw stat均未变。最终 `R/protection_final01.json` 与 `task_delta_final01.diff` 另列导航和当前离线修补。该范围不是全仓/安装哈希库存。

实际preflight绑定190项直接输入、22项直接installed和30项资产；实际运行/原复核时 frozen_inputs=true。最终核对显式区分事后改动的两生产文件与一Q，三者的实际运行字节均与原preflight匹配保存，当前字节另由postowned CPU绑定。不能再声称当前源码与实际运行源码完全相同。其他冻结source/reference/installed/asset、HEAD/index及旧raw stat保持；旧raw本轮内容读取/重hash为0。未升级环境、改installed/系统真实配置或执行Git写操作。

最终导航仅局部更新，历史正文与报告保持；完成运行、review 与报告后停止，不自动进入下一实验。未有独立新证据时物理停止保持 STOP_UNCONFIRMED。

交接修改前完整归档：[TASK_PROGRESS](TASK_PROGRESS_ARCHIVE_BEFORE_CR12_ACTIVE_SCOPE_CLOSEOUT_20261105.md)、[REPORT_INDEX](REPORT_INDEX_ARCHIVE_BEFORE_CR12_ACTIVE_SCOPE_CLOSEOUT_20261105.md)。唯一尝试额度已用完；1秒调度适用性、合法设备释放的native验证与资源core退出观察缺口留待后续明确任务，不自动追加验证或调整约束。本轮新增结果待用户/GPT审阅。

| 结论／检查 | 位置 | 关键字段／用途及限制 |
|---|---|---|
| 本轮起始和修改范围 | `R/baseline.json`、`baseline_addendum01/02/03.json`、`before/`、`task_delta_prelaunch02.diff` | 相对起始 dirty 工作区；不以 Git HEAD 代替 |
| 正式 CPU 和版本差异 | `R/cpu_final02.json`、`cpu_metadata01.json`、`report_notes_cpu.md` | SYNTHETIC，17 个不同方法；保留全部原失败迭代 |
| 实际运行冻结输入 | `R/preflight_input_final01.json`、`preflight_validation_final01.json`、`A/preflight.json` | 显式软件合同、原物理 profile、实际执行源码与启动前 CPU 绑定 |
| 源码实施解释 | `R/notes_core_implementation.md`、`notes_supervision_implementation.md` | SOURCE 解释；实际 App 执行版以 metadata01/preflight 为准，事后当前版以 postowned01 和 post_owned_revision_final01 为准 |
| 启动前保护 | `R/protection_prelaunch02.json` | 旧 raw stat-only；HEAD/index 和直接受保护输入 |
| 本次真实行政传输 | `A/command.json`、`A/result.json`、`A/supervisor_result.json`；`R/administrative_transfer_observation01.json` | raw hard同一包；实际TIMEOUT检测与failure锁存差值另见本文，不能混淆 |
| 完整单遍与指标 | `A/m2_independent_review_started.json`、`m2_independent_review.json`、`review_result.json`、`evaluation_metrics.json` | 整文件/前缀各自hash、6行尾部、verified与complete分离；metric空值保留 |
| 有界微型投影 | `R/independent_runtime_review_projection_01.json`、`independent_tail_scope_01.json`、`numeric_physical_summary_01.json` | 从已完成review提取，无第二次raw解码；含wait六缺项和各数值范围 |
| 原副作用/首错 | `R/entry_runtime_review_projection_01.json`、`entry_effects_projection_01.json` | 绑定原result SHA；区分host intent/native attempt/return/commit/feedback |
| owned与清理 | `A/attempt_end.json`、`supervisor_result.json`、G下ledger；`R/resource_closeout_projection_03.json` | 退出身份、计费、角色和原合同FAIL；不以exit0补设备调用或物理停止 |
| 离线补丁 | `R/post_owned_before_manifest_01.json`、`post_owned_revision_final01.json`、`.diff`、`cpu_postowned01.json`、`report_notes_post_owned_cpu.md` | actual执行版与当前版分开；CPU支持、native未复验 |
| 最终保护/本轮差异 | `R/protection_final01.json`、`task_delta_final01.diff`、`documentation_validation_final01.json` | 受保护输入/原执行字节、HEAD/index、原文归档和新增链接 |

