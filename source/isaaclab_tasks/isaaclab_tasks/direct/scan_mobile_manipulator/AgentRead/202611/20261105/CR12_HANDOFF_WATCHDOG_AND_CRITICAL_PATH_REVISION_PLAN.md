# CR12 Handoff Watchdog Suitability and Critical-Path Revision — SOURCE／CPU 与实施方案

日期：2026-11-05，Asia/Shanghai。**设计候选，待用户/GPT审阅；没有生产实施或 native 运行授权，不签发 REVIEW PASS。**

唯一推荐是将当前 boundary 的正常行政 watchdog 版本化为 **`fixed_5s_active_scope_v1`，W=5.0秒**，仍由两机实际活动 scope 的更早期限裁剪。保留全部 source/owner/receipt/clock/outer/Ak 谓词、当前立即失败锁存和独立失败收口；本轮不移动必要持久化记录、不改生产中的1秒。发现重复编码和共享锁竞争路径，不等于已定位原生超时根因，也不足以承诺优化后可在1秒完成。

本轮 App、physics、native getter/setter/render/Camera、策略推理、训练、checkpoint、生产/Q/profile/scenario修改、Git写操作均为0。只生成本轮repro和本报告，局部更新两份导航。没有attempt、预热、旧额度或旧进程恢复。

仓库 `E:\Project\IsaacLab_HARL`；解释器 `C:\isaacenvs\isaac45_harl\python.exe`。缩写 `E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`D=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/`，`R=logs/scan_assignment/20261105_cr12_handoff_watchdog_review/repro/`，`G_old=logs/scan_assignment/20261105_cr12_handoff_closeout_recovery/`，`R_old=G_old/repro/`，`A_old=G_old/attempt_01/`；均相对仓库根。

直接依据：[最近实际实施与唯一运行报告](CR12_ACTIVE_SCOPE_AND_FAILURE_CLOSEOUT_IMPLEMENTATION_AND_RUNTIME_REPORT.md)、[前轮失败收口设计](../20261104/CR12_HANDOFF_WAIT_AND_FAILURE_CLOSEOUT_REVIEW_PLAN.md)。退休Camera作用域修复、原子seal和立即失败锁存补丁作为前置复用，不重写或重新全量验收。

## 八项直接回答

| 问题 | 结论与证据范围 |
|---|---|
| 一秒包括什么 | outer_return同步记录之后，到当前callback/source/真实owner退出/durable exit/release发布被main接受的残余工作；两机actual、控制与逐行持久化都可能在其内。不是整个callback的固定总长，也不是纯Condition阻塞。 |
| 正常与失败处理如何分开 | c6683正常wait为39749.062→39750.062，1.000秒；之后至39750.390的0.328秒是原执行版延迟锁存缺口。39750.406的release已受失败处理影响，不能作为无故障正常耗时上界。 |
| 具体冗余或锁依赖 | SOURCE确认JSON往返再编码、M2 emit取receipt后再取prefix快照，以及main预算/begin同步写与worker争同一writer。未发现每行重读4GB或正常callback重建累计全summary；没有证据指定磁盘、GIL或GPU根因。 |
| 一秒的用途和适用性 | 是有限仿真的挂起检测工程值。当前直接链未建立其与实体设备时效、图像freshness或物理安全的1秒等式；一次必要工作未及时release已使原值的适用性存疑，不构成全调度统计结论。 |
| 唯一推荐 | B：固定有限W=5秒，显式版本化；正常记录与持久性合同保持。5秒来自可容忍的离线停顿/挂起检测政策，非1.344秒拟合，非最坏时延保证。 |
| 保留什么、风险怎样有界 | 保留所有真实匹配及更早scope；不续W、不补source、不在失败后恢复permit。挂起发现最多比旧规则多4秒的名义等待，仍计入PLAY/owned；同步native/锁/IO不可抢断仍由原外层监督处理。 |
| 两个关闭缺口 | Camera和物理view/private shutdown共用STOPPED门需按消费者拆解，但SDK callback退出资格不能凭空补出；CORE实际观察被放在sealed_stop/helper回收前置之后，应移至持有handle的当前观察链。具体服务点、缺失能力及CPU范围见后文。 |
| 下一轮一次fresh验证 | 原nearest/E1/M2/N4从fresh完成四个不同C、receipt、退役和ACK，另核对policy/时序/Camera实际调用/CORE观察/全流和资源。越过c6683不是成功终点；本轮只建议一新App/owned≤13000秒，不创建或授权。 |

证据等级：`PERSISTED_RUNTIME_FACT`为旧产物已有观测；`SOURCE_CONFIRMED`为实际绑定源码事实；`CPU_LOGIC / SYNTHETIC_INTERLEAVING`为本轮软件和合成交错；`CPU_TIMING`只指本轮CPU测量；`DESIGN_PROPOSAL`尚未生产启用；`UNKNOWN / RUNTIME_UNVERIFIED`保留缺项。

## 时间边界与正常对照

`R/saved_timing_evidence.json`只读取已有76KB独立投影和175KB live投影，未开旧raw。c6683字段来自已完成的独立review投影；其实际执行版本用 `A_old/preflight.json` 和 `R_old/post_owned_before/` 绑定。当前handoff已经先fail后诊断，不能将其顺序倒写为旧运行。

| c6683字段 | 已保存monotonic秒 | 含义与限制 |
|---|---:|---|
| callback entry | 39749.031 | 项目Python入口采样，不是GPU/引擎工作开始 |
| wait began | 39749.062 | main的outer_return同步记录之后；比callback entry晚0.031秒 |
| source记录开始 | 39749.640 | 记录调用开始；距callback entry 0.609秒不等于getter独占耗时 |
| control interval记录开始 | 39749.781 | 距source记录开始0.141秒，包含中间工作/锁/调度，不能命名为单次JSON或fsync时间 |
| TIMEOUT decision | 39750.062 | 正常wait完整1.000秒；六项ready谓词仍缺失 |
| 原首次failure来源 | 39750.390 | 相对decision晚0.328秒；原同步诊断后才正式fail，历史缺口保持 |
| exit/owner release/发布相关显示时刻 | 39750.406 | 比wait开始晚1.344秒、比deadline晚0.344秒；采样分辨率相同不证明原子同时发生 |

decision时 owner=c6683/thread21688，entries6683/exits6682，release仍c6682。缺 `owner_absent、owner_lock_free、legacy_not_busy、release_clock、callback_outer、accepted_exit_sequence`；当前source虽已accept，不能提前推进。最后r0 command4674已commit且pending；r1 command5659只有host intent，actual native-call ledger仍5658。这里没有足够逐setter时间，不能反推出每个写入相对TIMEOUT的先后。

当次选中原1秒watchdog；活动OFF尚余13.797秒，task2834.469秒，PLAY9089.609秒；r1已退休SUCCEEDED_OFF被排除。故这次不是旧0.265秒裁剪。后来的release仅用于失败退出，不改TIMEOUT为READY。

| 阶段 | 现有证据／可判断内容 | 不能判断的内容 |
|---|---|---|
| callback进入→source取得 | entry/source-record-start和正式source调用链；已accept当前c6683 | 各getter、source copy、锁等待的独占时间；确切source获取结束 |
| source校验与持久化 | source_ref使用原返回receipt；writer为write+flush+fsync | 单次fsync、OS排队或序列化造成多少超时 |
| 共同几何/数值控制 | 正式几何、feedback、prepare/submit及原守卫均在owner链 | 未保存阶段终点不能补精确耗时；CPU模型不等于旧native |
| 两机事务/反馈 | r0/r1各自attempt/return/readback/commit/pending留存 | 不可把“r1未新增native”推广为两机均未写，也不能倒推出每个setter时间 |
| business interval记录 | control interval记录开始字段；此后还可有下一目标事务 | 该字段不是整个控制结束，后续差值不是单纯日志耗时 |
| durable exit | 退出记录的prefix receipt及writer-return字段 | 同毫秒显示不等于零耗时；仍不能提前发receipt |
| owner真正退出 | 原finally释放owner/busy/lock后才有release路径 | main不得代清owner；最终entries=exits不能倒签先前资格 |
| release记录/内存发布 | 原release记录持久完成后发布Condition内存值 | callback wrapper还有尾部退出采样；不证明全native event dispatch join |
| main ready观察 | 当前clock/source/receipt/outer/序号匹配才放行，满D12还需Ak | 事件通知不是资格；实际到达与main观察不是同一时间证书 |

正常样本选择规则：先取独立投影中最邻近的完整READY c6682；再从46条既存live投影中，按保存的phase元组各取最后一个READY，要求该行interval clock与wait outer完全相同。7条phase/clock不一致者排除；不读全流、不报p99或全局最大。

| 样本 | 保存阶段 | wait秒 | 解释 |
|---|---|---:|---|
| c6682 | 投影未保存该点独立phase行，标UNKNOWN；不能强称直接HOLD_OFF同工作量证据 | 0.875 | entry39747.593→owner-release39749.000为1.407秒；wait始于39748.125，比callback晚0.532秒。正常READY与callback总长不同。 |
| c6464 | ARM_POSITIONING＋IDLE_MAINTENANCE | 0.422 | 同clock阶段记录；不等同HOLD_OFF |
| c6054 | TRANSPORT_JOINT_HOLD＋IDLE_MAINTENANCE | 0.313 | 同clock阶段记录；运输与hold工作量不同 |
| c3194 | TRANSPORT_JOINT_HOLD＋ARM_POSITIONING | 0.250 | 辅助对照，不能与后一空闲peer混为一类 |

已知最后r0在HOLD_OFF且r1在IDLE；该事实不能补齐每个正常样本的phase字段。本轮缺少逐getter/事务/锁等待/write-return分段值，保持UNKNOWN；不要求唯一还原旧线程交织才允许提出有限工程预算。

## 直接关键路径、持久性与等待者干扰

正常关键链以当前源码和实际执行副本对照。`R/cpu_timing01.json`保存11个M2正常方法及handoff的record/begin/native_event/publish_release/ready的AST相等结果；finish差异来自既有立即锁存补丁，不回滚。

```mermaid
flowchart TD
    A[main: original app.update] --> B[outer_return durable record]
    B --> C[began / active scope copy / budget and wait_begin records]
    C --> D[clock and ready checks / Condition wait]
    E[worker: Sequential owner lock] --> F[current actual / source checks / source receipt]
    F --> G[feedback / Camera FSM tick / D12 interval / prepare and submit]
    G --> H[durable sequential exit]
    H --> I[finally clears real owner and releases lock]
    I --> J[durable callback_released record]
    J --> K[Condition: publish release and notify]
    K --> D
    D --> L[main service / current D12 and Ak / next permit]
    C -. shared writer Lock and synchronous persistence .-> W[journal plain / encode / write / flush / fsync / incremental digest]
    F -.-> W
    G -.-> W
    H -.-> W
    J -.-> W
```

图中的Condition只用于发布/唤醒，等待时释放自身锁；不持Camera/domain锁进入wait。owner锁覆盖真实callback和必要退出，runtime锁保护时钟/部分状态，writer锁串行持久化。main在进入wait前有budget和wait_begin同步记录，且ready循环会读runtime clock；它可能与尚在完成source/control/exit的worker竞争，不能把main当完全无干扰的被动计时器。循环没有每轮新增fsync诊断；wait_end在决定之后记录。

必要工作包括可信actual、几何/控制守卫、两机事务的attempt/return/readback/commit和source/exit receipt。它们不因放宽行政等待而删除或搬到动作后补写。receipt只在write+flush+fsync真实返回后成立，release只在真实owner退出后发布；本方案不改变这两个持久性/所有权合同。

直接定位：`_cr12_sequential_legacy_runtime.py:run_legacy`（当前229起）持owner至durable exit返回；`_cr12_multi_robot_runtime.py:callback`（当前660／实际执行626）在source accepted之后仍消费上一命令反馈、调用Camera tick、记录当前D12 interval，随后 `_dispatch`（793／759）执行两机prepare/共同预测/submit。`_complete_source_receipt`（633／599）构造并记录当前source验收receipt，`_source_ref`（当前584）引用本机mounted_native_sample的实际write receipt；`run_legacy`（979／945）在原super退出后调用 `publish_release`。`_cr12_compact_evidence.py:TrackedDurableJournal.write/_write_unlocked`负责真正write/flush/fsync和增量digest。HOLD_OFF和IDLE均有控制事务，idle不是零工作。

已确认的局部冗余是writer `_plain` 的JSON dump→load后再次dump为payload，以及M2 emit取得逐行receipt后再取prefix快照的锁/复制；这些是真实开销机会，但本轮没有把它们实现成第二候选。prefix digest逐payload增量维护，snapshot复制digest状态，不重hash历史文件；正常callback不构造累计全summary。业务D12窗口、当前几何和两机控制是有界集合；不断增长的完整日志不会在每行被重新遍历。失败/最终summary与历史统计单独区分。

跨setter前后还反复计算当前sample的digest，保护源未变及一次性事务capability；不能仅因重复就删除。实际adapter的contact/drive记录使用LatestRecord，不能按父类最初list推断每步深复制全部历史。D12当前窗口最多12条，累计blocks仅在终态/失败summary展开；固定任务数的历史请求不会在每步展开。原 `_drain_idle/_flush_stop` 在正常无deferred/stop时快速返回，不把失败大summary成本算进全部正常callback。writer不反取runtime/seq/Condition锁，本直接链未证明一个必现锁环。

有界CPU计时使用既存3742字节copied预算包、正式 `_cr12_compact_evidence._plain` 和3批×8次；`perf_counter_ns`/QueryPerformanceCounter，固定Python3.10.20环境。均值：deepcopy 67.93µs、正式JSON往返47.40µs、单编码26.27µs、正式writer写入前codec67.33µs。所有组累计测量约5.014ms；没有journal写入、fsync或磁盘压测。这只是热缓存内存操作比较，不是可替换writer的等价性证明，更不能解释旧native整段时延。未来若另外优化编码，须验证完整字段、异常和receipt语义，不能据此声称保留1秒已有保证。

## 唯一主方案：固定5秒行政预算，正确性保持

**用途与数值来源。** 在无实体控制时效承诺的有界离线仿真中，为一个当前boundary选择5秒名义挂起检测窗口，换取不让未经校准的1秒行政值过早截断必要控制/持久化。这是明确的工程容忍度：在watchdog均为最小项时，名义deadline比旧值晚4秒，约占13000秒总额度0.0308%；实际检测时刻还受同步IO、调度及ready-first影响，不保证恰晚4秒。每个合法outer建立一次W，轮内不续期，全部outer实际等待累计计入PLAY/owned，全局额度不增加。并未从1.344秒加epsilon、正常样本分位数或CPU codec计时拟合W；5秒仍可能不足，未来运行可失败，不能自动继续加大。

**版本与适用范围。** 本轮repro候选记录 `wait_policy=fixed_5s_active_scope_v1`、`normal_watchdog_s=5.0`，原 `failed_closeout_v1` 的失败hard/soft和物理profile不变。未来显式入口、manifest/preflight/结果及独立reviewer必须同传policy/W；不能只改裸常量或使旧报告/旧入口默默采用新值。无显式选择的旧路径继续1秒。本轮生产仍1秒。

**期限公式。** 沿用outer_return记录后 `began=b`，预算采样`s≥b`。候选返回

`timeout = min(5.0, max(0, D_active_i − s))`，`normal_deadline = b + timeout`。

它保留当前实现的保守偏移：未到期scope（D≥s）的实际等待deadline至多等于D，若采样较晚会提前`s−b`；已到期scope则余额截为0、deadline=b，表示下一次非ready检查立即失败，不伪装检测能回到过去的D。watchdog以b开始，不以后续sample或notify重发5秒。记录两时点和这一差值，不将terms中的sampled+5与实际b+5混为同一字段。两机capture60/OFF30/request5000/tail10/初始化与PLAY原范围继续参与；retired仅排除已结束Camera阶段，历史/错误保留。soft/hard失败期限仍由原真实closing、PLAY、owned/cumulative一次扣预留决定。

**ready-before-timeout保持。** 循环先检查当前ready，再检查remaining。因此在调度恢复时已ready，即使观察时刻超过行政deadline，也仍可按原语义进入后续main真实阶段检查；本轮不新加“release必须严格在deadline之前到达”的证书。若尚不ready且剩余≤0，立即进入当前已修fail，再写诊断。活动消费者自己的真实超时检查没有删除。W不是可抢断native/锁/IO的硬实时最大墙钟。

**额外native区间仍拒绝。** 原 `native_event` 检查active outer、main_started和pre/post增量；finish钉住实际target_pre，拒绝变化/多区间；ready比对完整clock/source/actual owner/exit/outer；main服务前后再读clock和ready，D12须服务并建立下一Ak，下一begin还比对serviced_clock。只是不调用下一app.update不足以证明native不推进，故保留这些独立守卫。不能用旧Event/旧source放行，不能将timeout改warning。

本方案不移动记录、不设异步logger/队列、不降低检查或Camera OFF机会、不调速度、PD/DLS/trust、任务目标/五pair/nearest/authority/D12。不新增固定错峰、归零或必须清空pending条件。若未来W5仍超时，停止并保存该次budget/缺失谓词，不在同轮改值筛成功。

## 两个关闭缺口的局部接线

### Camera与private source shutdown：可达本地检查点不等于SDK退出证明

旧事实保持：timeline.stop已返回，main在39758.375检查时尚未观察STOPPED；Camera actual_attempted=false、private source cleanup未执行；STOPPED后来在app.close内部到达。`source_STOPPED_cleanup`不等于Camera release或entry private shutdown，最终exit0也不补这些调用。

`_cr12_multi_robot_runtime.cleanup_context_eligible/close_camera` 与入口对 `_cr12_compact_closeout_io.private_source_shutdown` 的调用现在共用包含STOPPED的门。直接静态定义显示，两类消费者并不相同：OwnedCameraCapture.release涉及Camera pause/annotator detach/render-product destroy；private source则涉及PhysX subscription/view/tensor释放。匹配安装版本中的Camera.pause、Annotator.detach和HydraTexture.destroy没有把PhysX STOPPED写成各自前置，故不能仅凭现有共门断言它永远必要；但没有这一文字前置也不证明并发销毁安全。

唯一局部建议是**拆分两个清理判定和结果**，保留原main `close_reference` 作为可达的检查/服务位置。Camera先关闭本地回调准入，再观察已进入body退出；应覆盖项目包装的 `_data_acquisition_callback`、`_observe_event`，以及实际SDK对象的timeline和stage-open回调入口，不能只数物理owner。关闭标记与active计数在同一短锁区间更新，避免“先见active=0后又进回调”的竞态；不持该锁调用detach等可能等待回调的动作。

前置至少为原main线程、outside-entry-update、目标/后续任务入口关闭、真实owner与Python wrapper退出、上述owned回调body已静止且尚在原soft截止内。真正未调用时保持NOT_EXECUTED/attempted=false，稍后首次合法机会不被消耗；真正进入调用先置attempted并保留结果UNKNOWN，返回/异常分别记录，不隐式重试。逐设备执行各自原release顺序，然后单独处理private source；未获资格的项不删除、不伪装已释放。

**当前不能宣称真实Camera释放资格已经补齐。** 本轮本地gate只证明owned Python body不再访问资源；安装源码未提供可由它推出的SDK退订/renderer派发退出保证。缺的具体能力是：在该可达main上下文中，相关subscription取消与render-product detach/destroy相对已开始/排队派发的受支持生命周期约定，或一个能返回上述局部派发已结束的受支持接口。不能用合成token或timeline.stop返回代替。`LocalCameraCloseGate.device_disposition`因此明确保留native NOT_EXECUTED；其一次性action测试仅为CPU替身，不能照搬为生产许可。未来若要放开真实release，须另在明确授权下确认这项最小调用前提；它不是正常任务或watchdog实施的全局新门。

private source仍需实际STOPPED、原STOPPED Python回调返回及原source资格，不能因Camera拆门而删除。匹配 `SimulationApp.close` 在plugin shutdown前调用context.close_stage；当前入口没有可插入的、在该内部步骤之后返回main再调用private cleanup的hook，也未证实STOPPED必由这一步产生。本轮不包装第二次close、不递归update、不重PLAY、不在STOPPED回调内部销毁正在派发的subscription。现有可达检查点仍不合格时明确NOT_EXECUTED；晚到内部STOPPED没有补发cleanup许可。

直接定位：`run_cr12_carrier_poisson_reference.py:1100/1171/1209`分别为main context、Camera和private服务；`_cr12_camera_capture.py:1310`为设备release；`_cr12_compact_closeout_io.py:98`为private释放。安装定义只静态读取固定环境中的camera.py、PhysX AsyncDemoBase及binding、USD event、Replicator1.11.35的annotators/viewport_manager、carb events/holder、HydraTexture1.4.0和SimulationApp.close。`R/source_closeout_bindings.json`保留10项repo和11项直接SDK路径/hash；其中4项SDK与旧preflight绑定匹配，其他只称本轮当前安装定义，不补称旧运行已绑定。`R/notes_closeout.md`列出完整路径/行号；没有SDK导入或外部版本替代。

### CORE：真实handle观察与helper回收资格解耦

`_cr12_role_aware_closeout.RoleTracker.reclaim_decision` 开头先要求 `closing_at`、`sealed_stop` 与无身份错误；`core_normal_exit_observed`却仅在这个helper回收方法内发出。监督者的 `reclaim_helpers`先读取entry、计算sealed_stop，再调用它。旧运行private source cleanup未成立，因此sealed_stop不成立，已有实际exit0观察也到不了聚合事件；这是明确接线缺口，不能归因于SDK或假定退出码缺失。

本轮只补读 `A_old/` 既存9317字节 `process_identity_observations.jsonl`，并与76386字节 `process_roles.jsonl`关联：9个CORE均有PID＋creation identity的 `HELD_IDENTITY_EXIT_OBSERVED` 和exit0；target26456在elapsed3444.547，conda11324在3445.203，最后CORE25160/23420在3445.219。原closing elapsed3431.797，所以最后已保存CORE handle观察距closing13.422秒，在原55秒窗口内；早先启动辅助CORE的观察可早于closing，不能称所有退出都发生在关闭阶段。**这解释缺口，不回填role journal，不将旧资源FAIL翻为PASS。** 原41身份exit0与原资源判定继续同时保留。

最小接线位置是持有handle的监督循环：更新身份/role与实际snapshot → snapshot返回后采样同一supervisor elapsed时钟 → `observe_core_exit` → 再判断进程已全退的break、昂贵entry读取和helper回收。原循环的reclaim_helpers已经位于break之前；本次前移的是sealed_stop门之后的CORE聚合观察，不能误写为原先先break才漏记。新接线仍须防止先break后漏观察，也不能用读取entry之前的now倒签后来的handle状态。事件保留CORE各PID/creation/角色/实际exit0/ownership、观察时刻、原closing起点、`closing+core_wait_s`和是否在窗内。观察时刻是“取得handle快照后观察到退出”，不是精确OS退出时刻。

CORE集合变化不能继承旧集合的观察；身份冲突、缺identity/handle状态、非零、STILL_ACTIVE或forced退出不生成正常零退出事件。晚于原55秒的真实观察可以如实记录，但计时判据仍FAIL。helper回收继续要求原sealed_stop、所有非AUX含UNKNOWN的正常零退出、原grace与closing窗口；角色规则和强制回收权限不变。CORE观察与UNKNOWN/helper的最终判定分开，不将“进程不在”改称exit0。

候选独立summary复用原 `summarize_closeout`，额外核对事件身份/closing/时间与最终held记录的一致性。原资源小事实先落盘，随后reviewer失败也不能抹掉已知退出和计费。此修正只补CORE事件链，不能凭它补Camera/private调用、simulation stop或物理安全停止。

## 定向CPU及证据范围

候选只存在R；生产handshake、phase路由、FSM、authority和当前fail入口按下表范围复用，native/设备/时间端口标SYNTHETIC。CPU import barrier阻止Kit/PhysX等SDK导入；未初始化CUDA。原scope/FSM预算函数、立即锁存、原子seal和生产短fixture直接复用，没有重写三项机制或重跑旧长轨迹/多GB流。

| 本轮实跑组 | 结果／runner elapsed | 验证范围与限制 |
|---|---|---|
| `cpu_candidate01.json` | 5方法/8子例PASS，104.281秒 | 当前source已accept但真实owner/exit屏障未退时拒绝；ready在0.9/1.1/4.999/5/5.125秒的原ready-first顺序；重复通知不续期、诊断延迟/异常、OFF/retired/tail与采样偏移；错release/source/outer；4C/ACK与独立微型review。 |
| `cpu_bounds01.json` | 1方法PASS，18.281秒 | 原worker在退出记录返回边界受控阻塞，真实owner/seq锁覆盖整个5秒正常与固定55秒失败窗口；虚拟时钟到soft后仅非静止partial，未强清锁、未新seal、无继续许可。最后只在fixture清理阶段解屏障，由原finally释放。 |
| `cpu_hold13.json` | 2方法PASS，13.219秒 | 正式HOLD_OFF＋IDLE短链、三C失败前缀与独立review；另一个极短方法对照无效scope的原异常类别/消息。 |
| `cpu_epoch01.json` | 1方法PASS，0.109秒 | copied-clock输入、真实ready与finish：通知不能覆盖错play generation/foreign outer；无SDK、无物理更新。 |
| `cpu_closeout01.json` | 8方法/17子例PASS，0.004637秒 | 原role classifier/summary＋独立CORE事件binding：正常/非零/live/forced/晚窗/身份变化/缺观察/后续review异常；四类本地Camera callback屏障、资格晚到/不成立、attempt后异常不重试。不是OS退出或SDK cleanup验证。 |

这些时间是各软件runner的执行范围，含夹具/短journal开销；不是可比的native吞吐，也不是W的标定数据。不累加失败迭代或旧7方法/6子例作新覆盖。四个watchdog PASS记录共9个不重叠方法/8子例，直接源码pre/post一致、after-only=[]、forbidden imports=[]；closeout组另有候选/测试/原role模块三文件pre/post一致及forbidden imports=[]。单独注册未导入文件只说明绑定，不计作执行覆盖；不将这些分次、不同repro版本的结果称一轮当前全集PASS。

HOLD组保留真实authority的三C/receipt/retirement，然后明确声明“运输与600定位反馈已省略”的合成阶段初态。c38初态sample经原writer取得**CPU软件receipt**，显式标识synthetic_initial_state，不伪装为旧native读取或完整数值历史。c39新boundary恢复正式TeamNative.capture_boundary及source/contact/target/共同几何和receipt；在该c39的真实main-service observer内用公开propose→commit初始化controller，并声明每机prior commit/feedback各1。后续boundary通过正式 `callback/_dispatch/_camera_tick`、MultiRobotArmSession和Camera FSM继续提交/反馈。阻塞callback之前的快照每机显示commits4/feedback3，其中**此时本短链实际增量为commits[3,3]、feedback[2,2]**，不把初态1算作本测试真实提交/反馈，也不把该快照当最后callback之后的事务总量。

旧短完成端口的Camera outer独立推进过；为进入实际main服务链，本组执行52个原 `advance(lambda: None)` 的**软件零physics outer**，源保持c38、业务计数及既存Camera历史不变，每个outer有连续journal，没有跳号、改旧计数或新增物理步。这是合成夹具域衔接，不是未来native固定错峰/等待策略。arm初态设置在实际main-service observer内，原idle-control lease与独立review均按原关系检查；没有为过测试放宽reviewer。

随后r0正式HOLD_OFF、r1正式IDLE_MAINTENANCE，r0 Camera在CAPTURE_CLOSING、r1保留已退休SUCCEEDED_OFF历史。真实预算函数给出活动OFF只余2秒，优先于W5；源已accept但owner/release未到时到期fail，迟到release只用于退出。三C、三receipt/退役、ACK0和历史保持，原atomic seal及合法尾部被独立复核；该微型journal为94 outer/42 source、finalized3，`integrity_verified=true / semantic_verified=true / complete=false`。正常四C/ACK对照为50 outer/50 source、complete=true。这里的independent sink为原transport integrity和显式候选HandoffReview，**不是全NumericSource/业务Camera native历史的全流验收**。

候选reviewer只对原 `_review_budget` 的watchdog限值与remaining两常量作1→5的透明变体，并新增exact policy检查；所有clock/source/owner/exit/FSM/预算关系保留。旧1秒reviewer对同一正常候选journal明确拒绝，不默默重新解释旧合同。预算包装直接使用正式active-scope选择，当前补齐了生产相同的异常转换：无效scope仍为 `M2_HANDOFF_NOT_ESTABLISHED`，不变成默认OBSERVATION错误；已有立即fail入口未替换。

本轮保留的失败迭代：hold01/02为不可变receipt/archive的mappingproxy复制错误；03为同clock bootstrap capture被contact连续性拒绝，04为初始drive-target历史计数缺失；05为夹具函数名错误；06为设备refresh漏保target数组；07为合成初态缺正式sample receipt引用；08为Camera tick与session feedback初态不一致；09为写只读controller属性；10为在非D12边界制造临时STOPPED；11为Camera outer与原handoff域不一致；12为在main-service之外创建idle lease，被独立review正确拒绝。修复仅在repro的显式初态/服务位置，正式检查均保留；hold13为上述短链最终PASS。各原JSON/txt未覆盖，`test_versions/`保留小源码版本；事后重建的早期版本明确标RECONSTRUCTED并须hash匹配，不称事前备份。

candidate01当时模块只有前五方法；后续新增HOLD方法和异常包装，不将其原结果声称为当前整个模块已重测。初五方法和两个helper的AST均未变，候选的纯预算/manifest/reviewer方法也未变；当前只补预算错误分支包装。证据为 `R/watchdog_cpu_version_summary.json`、`watchdog_exception_parity_only.diff` 与 `notes_watchdog_cpu.md`。下面保留**当时实跑命令**；现在重复模块级candidate01命令会包含新增方法，且同名结果禁止覆盖。复测应在新label下限定目标方法，不据历史计数臆造当前全套通过。

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_handoff_watchdog_review/repro/run_cpu.py candidate01 test_watchdog_candidate
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_handoff_watchdog_review/repro/run_cpu.py bounds01 test_watchdog_bounds.WatchdogBoundsTests.test_permanent_owner_reaches_fixed_soft_partial_without_continuation
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_handoff_watchdog_review/repro/run_cpu.py hold13 test_watchdog_candidate.WatchdogCandidateTests.test_three_C_real_HOLD_OFF_IDLE_routes_then_bounded_failure test_watchdog_scope_error.ScopeErrorTests.test_invalid_scope_preserves_original_category_and_message
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_handoff_watchdog_review/repro/run_cpu.py epoch01 test_watchdog_epoch
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_handoff_watchdog_review/repro/test_closeout_candidate.py --label 01
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_handoff_watchdog_review/repro/timing_critical_path.py
```

需求映射：当前资格/已accept但未release/错epoch见candidate01＋epoch01；真实scope优先与retired保留见候选scope组＋hold13；1秒两侧及W界、重复通知见candidate01；全收口窗口不退出见bounds01；立即fail先于延迟/异常IO和首错保持见candidate01/hold13并复用既有postowned前置；正式HOLD_OFF/IDLE见hold13；本方案不移动记录，记录迁移等价性项不适用；清理资格/attempt与CORE六类边界见closeout01。未用CPU替身建立native吞吐或相关SDK派发退出资格。

## 下一轮最小实施与一次验证

以下是待审实施清单，不是本轮生产变更或原生额度。

| 位置 | 旧行为→建议行为 | 保持条件／正式CPU／future观测 |
|---|---|---|
| `E/_cr12_failure_closeout_contract.py:failed_closeout_manifest/active_owner_wait_budget` | 裸1秒→显式policy选择5秒，其他scope不改 | 来源/FSM/身份校验不变；固定起点、采样偏移、OFF先到、退休排除 |
| `E/_cr12_multi_robot_runtime.py:normal_wait_budget/_owner_wait_timeout`；`_cr12_multi_robot_handoff.py:finish` | 传明确policy和预算；保持当前先fail后IO | 当前release/owner/clock、正常D12/Ak不变；单outer只算一次deadline，main原owner已空时不再发一段W |
| 原shared supervisor、entry、preflight/compact投影 | 绑定wait_policy/W及本次直接源码 | 对应显式入口，不以宽泛profile名改旧行为；真实外层预算传输与立即锁存版本必须一致 |
| `E/_cr12_multi_robot_handoff_review.py:_review_budget`及原review入口 | 原硬编码1秒→由冻结policy识别5秒 | 全部原事件关系/原子receipt/prefix检查不变；旧reviewer对新W拒绝，未知policy不放行 |
| 现有callback/emit/release已有事件 | 少量阶段计时/计数随原事件携带 | 不加native getter、physics、逐poll日志或新平台；下述缺项只作计量，未测根因仍UNKNOWN |
| Camera/private关闭和held-handle CORE观察 | 按下文已论证的局部接口接线 | 资格、attempt、真实退出/时间与角色分别验证；原设备/角色名单和预算不改 |

未来最少计量：在已有callback timing中携带source采集完成、source记录返回、dispatch返回、exit写入开始/返回、owner释放、release记录返回/内存发布；在原wait/budget记录中保存began、sampled、deadline、所选scope及main观察。可利用原writer实际receipt的write_count/byte_end差值计本callback附近的记录/字节，但共享writer差值不能称worker独占；若记录本线程计数，应在原emit边界做整数累计，不复制历史。锁等待/持锁若确需归因，分别用既有锁入口前后本地计时并随后续原事件输出，不每次轮询fsync。没有返回时刻不能在当前写入行伪造“已返回”；由下一原事件携带。时间计量不作为新物理准入门。

未来建议一次独立fresh App、owned单次/累计≤13000秒；保留constructor180、Stage120、PLAY12500、closing60秒及原预留。业务14100、physics14108、评价H=117.50000612810254秒和原API/Camera上限不变，等待/清理/日志均计费，不另发关闭时间。nearest和原共享E1/M2/N4/五pair不变，不从旧三C续跑，也不强制制造第三请求。

一次运行分别验收：正常handoff是否支撑四个不同C/receipt/两类退役/唯一ACK；立即锁存是否实际触发（未触发则保留CPU覆盖、native未覆盖）；Camera释放及private shutdown各自是否真正执行和返回；CORE当前观察是否真实落盘且在原窗口内；整文件完整性、快照性质/尾部和业务complete是否各自成立；资源与物理停止各自标签。没有失败时不故障注入凑覆盖，不把所有长期SDK可靠性证明列为这一轮前置。

## 历史保护、导航与辅助证据

原历史保持：3/4 C、4次RGBA接收但3PNG、ACK0；t0运输/定位完成、停于OFF；完整字节和已发生语义verified=true、complete=false；1秒正常超时与原0.328秒锁存缺口；事后7方法/6子例PASS但native未复验；41真实exit0但资源FAIL、设备release未执行；第三请求未native覆盖、makespan/AUC_H=null、STOP_UNCONFIRMED。当前候选不重新判旧运行成功。

43项起始直接文件使用 `R/protection_before.json` 小范围绑定，最终 `protection_after.json` 全部保持，HEAD/index未变；另核对21项直接静态源码/SDK、两个旧小资源journal及CPU计时的生产helper，均与读取时绑定一致。旧1.905GB/4.160GB raw只stat，本轮不读、不hash、不复制。导航只加短当前摘要/替换本主题当前入口，保留历史正文与其他主题，按AGENTS的小更新规则不另复制全部历史；字节/新增链接核对见 `documentation_validation.json`。本轮停止于SOURCE＋CPU边界，下一轮实施/native需另行明确授权。

| 结论／检查 | 证据位置 | 用途与限制 |
|---|---|---|
| 实际时点与样本规则 | `R/saved_timing_evidence.json`、`extract_saved_timing.py` | 只取已存小包；没有全局分布或新raw读取 |
| 正常源码版本与有限codec计时 | `R/cpu_timing01.json`、`timing_critical_path.py`、`notes_critical_path.md` | 当前/实际副本AST对照；CPU_TIMING非旧native归因 |
| 主候选与独立review变体 | `R/watchdog_candidate.py`、`test_watchdog_candidate.py`、`test_watchdog_bounds.py`、`test_watchdog_epoch.py`、`test_watchdog_scope_error.py` | repro-only，明确W5；正式源码与Q不变 |
| CPU结果/版本 | `R/cpu_candidate01.json`、`cpu_bounds01.json`、`cpu_hold13.json`、`cpu_epoch01.json`；`notes_watchdog_cpu.md`、`watchdog_cpu_version_summary.json`、`test_versions/` | 不累计失败/重叠、不冒称当前同版本全集；两个短journal位置由结果绑定 |
| 关闭具体接口/CPU | `R/closeout_candidate.py`、`test_closeout_candidate.py`、`cpu_closeout01.json`、`notes_closeout.md`、`source_closeout_bindings.json` | 只支持局部软件合同，不证明相关Camera/SDG资源的在途派发退出 |
| 原CORE小证据 | `R/core_held_observations_01.json` | 绑定旧identity/role小journal；不回填旧聚合事件或翻判旧FAIL |
| 保护与本轮差异 | `R/protection_before.json`、`protection_after.json`、`navigation_edit.json`、`documentation_validation.json` | 直接输入/HEAD/index/旧raw stat、历史正文与新增链接；非全仓审计 |

