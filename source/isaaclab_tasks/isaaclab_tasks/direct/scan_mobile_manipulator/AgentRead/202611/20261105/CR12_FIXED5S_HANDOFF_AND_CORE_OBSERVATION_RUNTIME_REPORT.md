# CR12 固定5秒交接与 CORE 退出观察：正式实施及唯一有界运行

状态：**正式接线、定向CPU、唯一fresh共享四任务App及一次完整独立复核已完成；新增实现和结果待用户/GPT审阅，不自行签发REVIEW PASS。** 执行版完成四任务，监督入口exit0，资源合同通过，物理停止仍为 `STOP_UNCONFIRMED`。收口源码复查发现helper grace起点回归，已另作CPU修补；当前源码不能整体冒称已原生复验。

## 八项直接回答

1. **W5正式接线**：显式supervisor/CLI、冻结输入、环境包、entry、manifest、runtime及外部期望驱动的正式reviewer均绑定 `fixed_5s_active_scope_v1` / `5.0`；完整review确认cross-bound。未选择时仍旧W1。
2. **实际等待与活动scope**：6686个预算全部selected-min为正常W5；6685个READY wait结束，累计2909.256秒、最大0.922秒，**READY且>1秒为0**。退休Camera排除记录3444次；本次活动scope未实际成为最小项，较早裁剪由定向CPU支持。不能据本次成功断言旧W1必失败。
3. **失败锁存**：首错为null，原生未触发TIMEOUT/失败收口；先fail后诊断、永久owner/partial与迟到release仅有本轮CPU证据，标 `RUNTIME_NOT_EXERCISED`。
4. **四任务链**：4个不同任务C、4次exact delivery、Camera/adapter逐请求退役各4、4次RGBA与4个已核验图像artifact、唯一ACK=1；557完整D12、6684业务区间、6686physics。实际分配r0为t1→t0、r1为t2→t3，请求[2,2]，第三请求仍无新增native覆盖。
5. **CORE退出**：本次8个CORE来自真实held handle聚合观察，snapshot返回后在closing+11.641秒记录，处于原55秒窗口。观察与helper资格在源码/CPU中解耦；本次正常关闭满足sealed_stop，不能说原生已覆盖sealed_stop=false分支。
6. **清理调用**：原合格main关闭分支内，两Camera释放均返回complete，private source订阅/view/tensor清理返回；STOPPED及回调返回已观察。`app.close()`有实际call-site标记但返回 `NOT_OBSERVED`；原最终entry是调用前保存，不回填它的NOT_EXECUTED字段。新增泛化SDK资格仍未建立。
7. **全流、指标、资源、物理停止**：一次完整增量review `verified=true/complete=true/errors=[]`；makespan=55.700002904981375秒、AUC_H=0.747872340425532。40个owned身份全自然exit0，force/残留0，CORE和原资源合同通过；独立物理停止仍 `STOP_UNCONFIRMED`。
8. **新增证据边界**：启动前统一CPU22方法/42子例PASS，含fresh CPU进程正式完整review入口；唯一App1/1已用、owned累计3630.359秒。事后helper grace回归窄修补另有5方法/12子例PASS，**未原生复验**、不与启动前计数相加。单次nearest结果不证明一般调度可靠、SDK全局派发join、算法优势、学习效果或实体机器人集成。

## 范围、依据与约束用途

本轮授权来自用户新附件 `208adcd2-1fda-4114-8b1d-895abf3a3804/Pasted text.txt`，包含必要正式生产/Q/入口/监督/reviewer修改、一次fresh nearest共享四任务运行及收口。前轮[watchdog方案](CR12_HANDOFF_WATCHDOG_AND_CRITICAL_PATH_REVISION_PLAN.md)获限定报告级设计接受；[直接运行前置](CR12_ACTIVE_SCOPE_AND_FAILURE_CLOSEOUT_IMPLEMENTATION_AND_RUNTIME_REPORT.md)及其历史待审/失败文字不回写。

保留物理profile `cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2`、规划政策 `active_consumption_linear_margin_v1`、关闭合同 `failed_closeout_v1`，新增局部政策 `fixed_5s_active_scope_v1`。没有为W5复制物理profile、runtime或日志平台。

| 条件 | 用途、依据和适用阶段 | 不成立的实际后果 |
|---|---|---|
| 显式W5、旧缺省W1与三方/外部绑定 | 用户批准的有限离线行政停顿预算；防止入口或raw自行换政策。5秒不是旧1.344秒拟合、调度实时上界或硬件标定。 | 未知政策、错类型、非finite、错W或冻结/命令/环境不一致按配置错误拒绝。 |
| source/clock/真实owner/原子receipt/outer/D12/Ak一致 | 避免主线程以旧source、旧release、仍在写入的callback或错误任务块继续；实际额外native区间同样检查。 | 保持原错误与失败入口；不补资格、setter、C或ACK。 |
| 活动scope更早截止 | Camera freshness/OFF收口、活动request、初始化、completion-tail及整场PLAY各自原起点仍有意义；结束/退休scope不再消耗后续任务余额。 | 按原期限裁剪W5；缺必要身份/起点保持原错误，不当成无限余额。 |
| 一outer固定deadline、ready-first | W5仅发放一次；通知、main服务或重入不续期。正常继续由完整当前ready决定，不另设release必须严格早于deadline的证书。 | 尚未ready且余额≤0时立即fail；已完整ready仍先按原次序检查。 |
| failed_closeout_v1、closing60/core55等 | 用户原批准的退出行政预算，消耗owned及仍适用的PLAY；5秒预留不重复扣减。以首次失败或更早closing原点固定60秒，不因诊断IO、迟到release或重入续期。 | 独立于正常wait截止，按原soft/hard界保存partial或退出事实；迟到release只能服务收口。 |
| CORE观察与回收资格分离 | held handle实际退出是可独立取得的事实；Camera/private未知不应遮挡它。helper处置仍需原sealed_stop、所有非AUX含UNKNOWN零退出和grace。 | CORE live/nonzero/forced/身份缺口不签正常退出事实；晚窗保留观察但计时FAIL；不扩强杀权限。 |
| 清理消费者分项 | 区分检查资格、实际调用、返回/异常/未知；本地Python body静止不能代替SDK退订/排队派发/renderer生命周期关系。 | 新增未知SDK路径仍NOT_EXECUTED，不消耗实际attempt；真实attempt开始后不隐式重试。未知不成为本次正常任务启动门。 |

本轮不移动必要记录，不改write/flush/fsync后返回receipt的合同；不做异步writer、JSON/prefix/压缩优化，也不把共享writer附近字节差称作worker独占IO。同步native、锁或IO不可被W5抢断，整场仍由原外层监督计费和约束。

## 正式实现

修改范围相对本轮起始字节单列，保存于 `R/baseline.json`、`R/before/`、`R/production_changes.patch`，最终执行字节保存在 `R/executed_sources/`。此前dirty/untracked不是本轮新增实现。

| 正式路径（仓库根相对） | 变化 |
|---|---|
| `scripts/environments/_cr12_failure_closeout_contract.py` | `validate_wait_policy`严格选择；manifest与active scope selector使用同一W。缺省旧manifest保持原内容。 |
| `scripts/environments/_cr12_multi_robot_runtime.py`、`_cr12_multi_robot_handoff.py` | 显式配置入口、当前预算与有限时点；W5同outer重入复用原起点/deadline；保留ready、立即fail、活动scope、atomic seal。 |
| `scripts/environments/_cr12_multi_robot_handoff_review.py`、`_cr12_multi_robot_review.py` | 正式review接收外部 `expected_wait_policy` 并交叉核对raw；单次遍历归约wait count/sum/max、READY>1及同source实际phase，有限例子、UNKNOWN不补推。 |
| `scripts/environments/run_cr12_carrier_transfer.py`、`run_cr12_mounted_transfer.py` | App构造前CLI/frozen/`CR12_WAIT_POLICY_JSON`校验；runtime在原配置点接入显式政策。 |
| `scripts/environments/run_cr12_carrier_poisson_reference.py` | Camera/private/STOPPED/app.close分项投影；实际调用开始与返回分别记录；不新增SDK许可、更新或关闭探针。 |
| `scripts/environments/_cr12_role_aware_closeout.py`、`supervise_cr12_carrier_poisson_reference.py` | held snapshot返回后采样elapsed并记录CORE聚合事实，再读entry/考虑helper/break；原角色分类保留。summary按当时集合验证历史事件，最终观察须覆盖当前CORE集合。 |
| `scripts/environments/supervise_cr12_shared_speed_margin.py`、`_cr12_shared_speed_margin_supervision.py`、`_cr12_multi_robot_supervision.py`、`_cr12_two_task_run_group.py` | 唯一新group/1App/13000s与政策传递；冻结输入、真实命令、环境及review期望互校；W5按实际compact调用标记核对app.close，意图不当成调用。 |
| `source/isaaclab_tasks/test/test_cr12_fixed5s_{handoff,policy_entry,closeout,fixture,app_close_marker}.py` | 正式CPU测试与合成端口，生产不导入日期repro或测试实现。 |

时间公式保持：`b=outer_return同步写返回后的wait起点`，`s=活动预算采样时刻≥b`，`r_i=max(0,D_active_i−s)`，`timeout=min({5.0}∪{r_i：所有适用活动scope})`，`deadline=b+timeout`。当未到期scope成为最小项时，保守偏移为 `D_i−(s−b)`；不是 `s+timeout`。

CORE事件使用 `cr12_core_exit_observation_v2`，关联run/attempt、held snapshot序号及摘要、PID+creation/role/ownership/exit code、观察时间与原closing+55秒。观察时间不是精确OS退出时间。原缺口是聚合观察被sealed_stop/helper前置挡住；原helper服务本来就在break之前，不改写历史根因。

## 正式CPU：启动前统一执行版本

启动前只以 `R/cpu_final01.json` 为统一执行版本证据：**22方法/42子例PASS，180.594秒**（unittest主体180.247秒）。159个直接文件前后绑定、45个注册路径，源码未漂移、after-only=[]、禁止native模块导入=[]、App/native/physics/CUDA操作=0。注册路径不代表每个历史Q都被重跑；下述事后修补有独立版本和复测，不能套用这份启动前结果。

| 模块 | 方法/子例 | 本轮关键覆盖 |
|---|---:|---|
| fixed5s_handoff | 9 / 8 | .9/1.1/4.999/5/5.125 ready-first；固定deadline/重入/通知；采样偏移、活动scope/退休历史；错epoch/outer/source、额外native；先fail后延迟/OSError诊断、永久owner partial、迟到release；4C/ACK与3C失败。 |
| fixed5s_policy_entry | 3 / 15 | 旧W1、新W5及非法输入；真实supervisor/env/entry/外部review绑定；fresh进程实际完整review入口。 |
| fixed5s_closeout | 8 / 12 | CORE sealed_stop独立观察、真实registry服务顺序、身份/集合/窗口/live/nonzero/force/closing；helper原门；实际关闭入口的分项与一次调用语义。 |
| fixed5s_app_close_marker | 2 / 7 | 实际compact调用点、无最终result回写时的证据；意图/缺失/重复/错身份/非调用记录拒绝。 |

fresh CPU子进程独立导入正式 `run_cr12_shared_speed_margin` 与 `_cr12_multi_robot_review.review_attempt_raw`：四source的原数值速度失败前缀 `verified=true、complete=false、errors=[]`；149文件绑定，无test namespace预载、无after-only。它验证正式policy/预算/原子receipt与失败前缀，不冒称四任务数值成功。

4C/唯一ACK及3C失败是正式Python控制链对照，合成plant/图像/初态明确标识。HOLD_OFF＋IDLE夹具省略原运输/定位历史，声明prior commit/feedback=1；实际短段增量与初态分开。52个零physics outer只是CPU夹具衔接，未接入原生策略；软件3C不补原生C。

迭代原输出均保留：fast01因CORE夹具snapshot序号重复及故意释放异常未恢复而FAIL；fast02、handoff01是当时分组证据；fresh01因Torch虚拟文件名进入预hash失败，fresh02/fresh03暴露动态模块预绑定遗漏，其中实际子review已能验证前缀。修复仅在测试端口/收集器，不放宽正式review判据。最后冻结后统一重跑22方法，未累加重叠分组数。详见 `R/notes_formal_cpu.md` 和保留的版本/输出。

## 冻结配置、额度与命令

工作目录 `E:\Project\IsaacLab_HARL`；固定解释器 `C:\isaacenvs\isaac45_harl\python.exe`。本轮缩写：

- `G=logs/scan_assignment/20261105_cr12_fixed5s_handoff/`
- `R=G/repro/`，`A=G/attempt_01/`

本轮新独立group，不继承旧余额。`R/preflight_input_final01.json`冻结183个直接输入、当前统一CPU与原资产/installed；App构造前准备成功且process_created=false。唯一原生启动于本地2026-11-05约12:08:57；从process_created起额度1/1已消耗，任何工程错误也不允许第二App。

| 作用域 | 本轮批准上限/值 |
|---|---|
| owned / cumulative / App | 各13000秒 / 1次；closing计入owned |
| constructor / stopped Stage / init Camera | 180秒；120秒/120outer；每机30秒/120机会 |
| PLAY / closing / active request | 12500秒/19144outer；60秒；5000秒 |
| 单请求 | position960反馈；capture600tick/60秒；OFF240tick/30秒；request1800tick；tail12区间/10秒；post-position outer1200 |
| 全局区间/source | init≤4；业务≤14100；完整D12≤1175；共同source/scene≤14104；两机source行≤28208；physics≤14108含drain≤4 |
| carrier | first/later3630/3413；r0≤7043、r1≤8563、联立≤10453 |
| 每种joint setter/commit/反馈 | r0≤12093、r1≤13077，含idle |
| 每机每类target getter | r0≤26201、r1≤27185；两机两类合计≤106772 |
| Camera | 两设备；请求≤[2,3]、唯一任务4；每机graphics/OFF readback/opportunity各≤[2400,3600]，四请求耦合各≤4800 |
| 速度与H | planning_v_max=0.08356571126164536 m/s；actual门=0.1+5e-6 m/s；逻辑H=117.5秒，native H=117.50000612810254秒 |

这些值沿本轮用户批准的阶段合同使用，不当成硬件标定；W5/日志/封存/清理都继续计费，不按outer数量扩张总额度。

实际关键命令（以下均在仓库根执行）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_fixed5s_handoff/repro/run_cpu.py final01 test_cr12_fixed5s_handoff test_cr12_fixed5s_policy_entry test_cr12_fixed5s_closeout test_cr12_fixed5s_app_close_marker
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_fixed5s_handoff/repro/build_preflight.py --label final01 cpu_final01.json
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_shared_speed_margin.py --run-group logs/scan_assignment/20261105_cr12_fixed5s_handoff --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5.0 --attempt 1 --prepare --preflight-input logs/scan_assignment/20261105_cr12_fixed5s_handoff/repro/preflight_input_final01.json
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_shared_speed_margin.py --run-group logs/scan_assignment/20261105_cr12_fixed5s_handoff --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5.0 --attempt 1
```

## 本次原生与独立复核分层

下列原生判定对应 `R/executed_sources/` 的实际执行字节及本次冻结输入。监督结果为 `LIMITED_M2N4_SHARED_SPEED_MARGIN_SAME_EPISODE_COMPLETE`，外层exit0、`candidate_stop_required=true`。机器字段 `advance_allowed=true` 只是原合同结果，不授予下一App或研究阶段。

| 层 | 本次结论与证据范围 |
|---|---|
| WAIT_POLICY_BINDING | 正式外部 `binding.wait_policy_binding`、entry/runtime/manifest/raw handoff同为W5，`wait_policy_cross_bound=true`；旧W1/非法组合拒绝由CPU验证。 |
| ACTIVE_SCOPE_BUDGET | 6686预算全部选择 `NORMAL_ENGINEERING_WATCHDOG`，退休Camera排除3444次；所需scope身份/原起点/余额和公式经完整review。OFF仅余2秒等较早裁剪未原生触发，CPU PASS。 |
| CURRENT_BOUNDARY_HANDOFF | handoff verified/complete=true、errors=[]；6686outer和共同source、真实owner/原子receipt/release→main→D12/Ak及下一推进通过本次完整核对。保持原native区间、额外推进和ready-first守卫。 |
| IMMEDIATE_FAILURE_LATCH_AND_CLOSEOUT | `first_failure=null`；TIMEOUT立即锁存、固定失败截止、partial及迟到release为CPU支持，此次 `RUNTIME_NOT_EXERCISED`。 |
| SHARED_TASK_LIFECYCLE | 4不同任务C、4delivery、两类逐请求退役各4、ACK1；3合法决策窗口、4claim、557完整D12，业务6684区间；2/2分配，无第三请求原生覆盖。 |
| CAMERA_AND_ARTIFACTS | 两设备，4次data、4artifact保存并核验；4不同pixel hash、4exact绑定及OFF后逐请求退役。图像内容质量/三维扫描能力不由数量或hash推出。 |
| CORE_EXIT_OBSERVATION | 8CORE真实held snapshot，closing+11.641秒，原55秒窗内；run/attempt、PID+birth/role/ownership、snapshot和最终held独立互校通过。 |
| DEVICE_AND_PRIVATE_CLEANUP | 原main合格分支两Camera释放返回complete，private清理返回；STOPPED/Python回调返回成立。app.close实际调用成立、返回未观察；泛化SDK派发join未知。详见下表，未删除原释放前置。 |
| INDEPENDENT_FULL_STREAM_REVIEW | 当前新raw一次完整增量review，整文件integrity/semantic PASS、verified/complete=true、errors=[]；seal和合法尾部闭合。未再次解码raw。 |
| EVALUATION_METRICS | 四任务完成率1、生命周期完整；固定H下makespan/AUC_H有值。`episode_success=null`及指标文件的资源UNKNOWN原样保留，资源结论来自后续监督汇总。 |
| RESOURCE_CLOSEOUT | 执行版原合同PASS；40身份全自然0、force/残留0、8CORE正常窗内，constructor/owned/closing未超额。helper强制回收分支未触发，事后修补不冒称原生覆盖。 |
| PHYSICAL_STOP | `STOP_UNCONFIRMED`。timeline.stop/STOPPED、进程exit0和资源PASS均不能替代独立物理停止证据。 |

### 等待、任务与评价量

完整归约的READY wait结束为6685次，sum=2909.2559999994264秒，max=0.9219999999913853秒；READY>1秒计数0，phase分组和例子均真实为空。6686是预算/outer/main_service_enter计数，6685是实际wait_begin/end计数。结合已认证聚合和执行源码 `finish` 中“完整ready直接break、只在waiting=true写wait_end”的分支，可推一轮未进入实际等待；缓存不能唯一定位outer/phase，保持UNKNOWN。这与终态最后一轮少main_service_done/next_permitted是不同事件差值，不混为同一事实。没有TIMEOUT样本，不从单次较短等待反推磁盘、GIL、GPU根因，亦不称W5是已标定调度上界。

任务和原生时间按权威C及D12 clock计：

| robot / task | C的业务时间（秒） | completion receipt |
|---|---:|---:|
| r1 / t2 | 13.800000719726086 | 138 |
| r0 / t1 | 22.000001147389412 | 220 |
| r1 / t3 | 27.000001408159733 | 270 |
| r0 / t0 | 55.700002904981375 | 557 |

`claim_batches/baseline_calls=3`、`bind_count=4`、`logical_rebuild_count=1`；动作与归属来自本次nearest/resolver，未预填共享t0归属。共同pre/post/source/entry/exit各6686，初始化2、业务6684、drain0；557×12=6684。第三请求允许上限仍为原[2,3]，本次实际[2,2]不能替代三请求链。

直接计数摘要见 `R/cached_counter_notes_01.json`：carrier返回[5300,1849]，总7149≤10453；joint命令[4676,5661]，各小于[12093,13077]。position/velocity目标getter每API均为[11362,12347]，两API合计47418≤106772；所有native getter行408488包含其他API，不能混算目标getter额度。Camera graphics查询[4,4]、OFF outer readback[62,62]、opportunity[60,60]分别保留口径。共同source6686≤14104、physics6686≤14108，业务6684≤14100、D12 557≤1175。

评价输入为独立认证运行事实投影，H=117.50000612810254秒（逻辑117.5秒）；makespan、末C、delivery、退役与ACK时刻均55.700002904981375秒，`right_censored=false`。观察面积26.075001359917223秒，观察窗口AUC=0.46813285457809695；`normalized_auc_H=0.747872340425532`。完成后的61.800003223121166秒是 **ALL_C吸收统计尾部**，没有为填满H再运行physics。指标一致性errors=[]；没有将本次AUC与旧失败前缀或不同窗口直接比较为算法提升。

### 单遍完整性与计费

资源小事实和 `A/attempt_end.json` 先于完整review保存，其 `review_status=NOT_STARTED` 是当时状态，不回写。owned在2026-11-05 13:09:27.649本地结束；完整复核及后处理后监督入口约13:33:05结束。owned单次及累计3630.3589999999967秒，prior=0；剩余9369.641秒但App槽为0。constructor12.047秒，closing起点3617.421、结束3630.359，实际12.938秒，小于60秒；无timed_out/budget_stop/监督异常。完整review耗时1383.984秒，监督总postprocess1387.578秒，明确与已结束的owned树计费分开。

本次新 `A/probe_trace.jsonl`：**1,023,277行、4,181,194,745字节、decode_passes=1、560 checkpoints**，整文件SHA256：

```text
7bf4c25f9a12c2c7eeb04f2cc659886e14d72f61762a5d004ae081405669909b
```

该hash来自完成的唯一正式增量review，不是运行中prefix或事后重hash。`compact_seal_verified=true`、raw整文件integrity/semantic PASS，保留原数值source/路线/共同几何/控制/Camera/authority/D12/receipt归属判据，没有扩容差。本次只从缓存提取报告，不重放、不再整流解码，也不为补统计再运行原生。

### CORE、实际清理与未知项

本次held身份40个：CORE8、AUXILIARY30、UNKNOWN2，PID+creation identity共40组，actual_exit_code均整数0，conda30680和target12196也为0。CORE集合为8416、10736、12196、19812、23648、29172、30680、33168；不是沿用旧9CORE/41进程。

实际CORE事件使用snapshot序号33413，来源 `held_process_handles`，snapshot返回和观察elapsed均3629.062；相对closing3617.421为11.641秒。snapshot摘要为 `6162ce8550e4c237011d8827714b7a83ebbc47d1414ee41630c36ad35796eb3e`。这是监督者实际观察时刻，不能倒签成精确OS退出时刻。后续稳定集合去重不抹除该事件；最后一轮仍先记录/核对held，再break。原资源汇总为 `CORE_NATURAL_EXIT_PASS`、`AUXILIARY_NATURAL_EXIT`、`OWNED_REMAINDER_ZERO`，force请求/返回均0。

| 消费者 | 原资格、实际执行与返回 | 不可扩展的结论 |
|---|---|---|
| Camera设备释放 | 原main关闭上下文：timeline.stop已返回、STOPPED已观察、callback active=false且已返回、位于entry update之外，main/thread22016。两个设备均actual attempt，per-device returned=true、complete=true、errors=[]，camera prim保留。 | 新consumer聚合 `status=UNKNOWN` 是结果字典无顶层status的投影现状，原样保留；不能抹掉已知的两个返回，也不能据Python body空闲宣称SDK全局dispatch join。 |
| private source | 原 `IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF` 分支开始79621.406、返回79621.421；订阅、source views、tensor restore/API释放均true，status RETURNED。 | `source_on_shutdown_returned=NOT_CALLED_PRIVATE_EXIT`、original_on_shutdown_called=false，fabric_restore=NOT_RUN_BY_IMMEDIATE_EXIT_CONTRACT。没有调用或冒充原installed shutdown，也没有新增未知SDK路径。 |
| STOPPED | timeline.stop在79618.687调用并返回；main在79620.656确认STOPPED及Python callback返回，active=false。 | 这是调用前已存在的原main资格，不是借晚到STOPPED倒签；不等于全局SDK派发退出或独立物理停止。 |
| app.close | `A/entry_trace.jsonl` 在79622.390、target12196记录 `app_close_call_begin`，actual_attempt=true、status RETURN_NOT_OBSERVED、retry_allowed=false；正式review核对标记成立。 | 最后保存的entry尚为调用前snapshot：app_close_started=false、consumer NOT_EXECUTED。后续实际标记优先回答“是否调用”，不改写旧snapshot；没有return标记，不用exit0补return，也没有第二次close。 |

上述绝对时点为同system monotonic秒；CORE/预算表为supervisor elapsed，两个时钟口径不混算。新增cleanup projection不签发SDK许可；本轮未导入LocalCameraCloseGate作为native释放许可，未新增回调销毁、barrier、递归update、render或physics。

## 事后helper grace起点窄修补：CPU支持，原生未复验

完成原生及完整review后复查发现：执行版把CORE独立观察写入 `core_zero_at`，helper仍以该时刻加10秒；当UNKNOWN或sealed_stop更晚合格，可能比原联合资格门提早发放回收。例如closing=0、CORE=10、UNKNOWN=25才退出，执行版deadline=20，而原合同应在25起计至35。启动前helper测试没有覆盖这种延迟组合，因此22/42不能排除此回归。

本次所有helper自然退出、force=0，**未触发该缺陷分支**，原完整运行记录及资源事实保持；这不证明缺陷无风险或该分支已验证。用户明确允许唯一owned之后普通离线修补，所以不申请重复授权、不追加App。

仅窄改 `_cr12_role_aware_closeout.py`、`supervise_cr12_carrier_poisson_reference.py` 及对应Q：用独立 `helper_eligible_since` 恢复原sealed_stop＋所有非AUX含UNKNOWN正常零退出后的grace起点；独立CORE观察不重置。保留原sealedfalse早退、不在该早退额外reset；原blockers分支才重置helper起点；deadline仍 `min(helper起点+10, closing+55)`，强杀白名单/权限/60秒窗不扩大。

在真正第一次联合资格通过时才写 `helper_grace_started`，绑定当前非AUX身份/退出状态、entry SHA和role sequence；provider完成稳定entry读取/hash后才采时，不倒签，也不每poll重hash或fsync。summary独立核对起点、身份/hash与算术。旧legacy分支语义保持。

`R/cpu_postowned01.json`：**5方法/12子例PASS，2.875秒，exit0、158源文件前后稳定**，after-only/forbidden imports均[]。四个时序直接对照真实legacy分支：UNKNOWN迟到、sealed_stop迟到、正常及55秒裁剪；实际registry的CPU端口验证hash之后32.25起计→42.25、一次hash/一次模拟force，8类summary篡改拒绝，并复测独立CORE与两项清理方法。OS handle/native/physics/CUDA=0，模拟force不是实际进程终止。该组与启动前22/42不累加；其他长链不重跑。

执行版完整字节仍在 `R/executed_sources/`，事后两生产源及Q原件在 `R/post_owned_before/`，差异在 `R/post_owned_helper_grace.diff`。原preflight与review绑定继续描述原执行版，不以当前修补字节反写旧验证。**当前helper修补只完成SOURCE＋CPU，native状态未复验。**

## 辅助投影、保护与交付

报告缓存投影首版 `R/review_metrics_projection_01.json` 误把review wrapper顶层当作结果层，出现null；它不是正式复核，不能用作结论。已保留原件，修正辅助脚本按 `A/m2_independent_review.json: $.result / $.binding` 读取，另存02并明确01非证据。正式review原件未改、不重复执行。02中指标资源UNKNOWN保持；最终资源PASS取自 `A/supervisor_result.json` / role与held记录，不用投影补值。

旧4.160GB/1.905GB raw仅保存大小与mtime，未读内容、未重hash、未复制。实时观察仅本次新raw有界尾部，不能替代完整review；报告整理只读取本次JSON/小journal缓存。`R/protection_after.json`已核对60个直接保护文件和两份旧raw元数据不变。安装、资产、scenario/目标、原物理profile、历史报告及账本均保留；本轮导航局部更新，TASK_PROGRESS历史正文逐字节保留，不大幅重写或另复制全部历史。

最终直接交付核对 `R/final_delivery_check.json` 为PASS：19个生产/Q执行副本与启动CPU绑定一致；当前版本仅两生产源＋一Q相对执行版改变，并与postowned CPU绑定一致；19文件AST有效。HEAD/index、AGENTS和直接保护项保持，Git只读status相对起点新增5个本轮Q、无移除/意外变动。TASK_PROGRESS原156076字节后缀hash一致，REPORT_INDEX仅CR12主题三处局部替换，所有本次新增相对链接存在。此为直接范围和status核对，不冒称全工作区逐字节审计；未stage、commit、restore或更改ignore。

| 结论/检查 | 证据 | 用途及限制 |
|---|---|---|
| 起点、执行版及正式修改 | `R/baseline.json`、`R/additional_test_scope.json`、`R/before/`、`R/production_changes.patch`、`R/production_source_binding.json`、`R/executed_sources/` | 14生产源＋5Q；不把此前dirty归入本轮。 |
| 启动前CPU及失败版本 | `R/cpu_final01.json`、`.txt`、`R/formal_cpu_summary.json`、`R/notes_formal_cpu.md`、`R/test_versions/` | 统一22/42执行版本；全部迭代失败保留，合成端口不是原生。 |
| 唯一运行授权/冻结/计费 | `R/preflight_input_final01.json`、`A/preflight.json`、`A/command.json`、`A/attempt_end.json`、`R/app_ledger.jsonl` | 唯一group/attempt；1/1、3630.359秒，退出小事实先落盘。 |
| 本次完整独立复核 | `A/m2_independent_review_started.json`、`A/m2_independent_review.json`、`A/evaluation_metrics.json`、`A/supervisor_result.json` | 一次完整增量遍历，原完整hash/范围/数值/生命周期结果。 |
| 退出与清理原始小事实 | `A/process_roles.jsonl`、`A/process_identity_observations.jsonl`、`A/entry_trace.jsonl`、`A/force_events.jsonl`、`A/result.json` | 8CORE/40实际身份，Camera/private/STOPPED/call-site区分，0force。 |
| 缓存归约 | `R/review_metrics_projection_02.json`、`R/resource_closeout_projection.json` | 当前缓存读取；raw读取/hash/review重跑/原生操作均0，不成为第二套验收。 |
| 事后窄修补 | `R/post_owned_before/`、`R/post_owned_helper_grace.diff`、`R/cpu_postowned01.json`、`.txt`、`R/notes_postowned_core_grace_cpu.md`、`R/post_owned_cpu_summary.json` | 5/12单独CPU支持；不改执行版、不追认native覆盖。 |
| 运行中观察/直接输入保护 | `R/live_bounded_observations.jsonl`、`R/protection_before.json`、`R/protection_raw_before.json`、`R/protection_after.json` | 尾部不作全流统计；旧raw仅stat，不声称旧内容重验。 |
| 导航与最后直接核对 | `R/navigation_edit.json`、`R/final_delivery_check.json` | 历史正文按字节保留，执行/修补版本及HEAD/index分开核对；不做全仓库存。 |

补充实际命令（缓存投影不读取raw、不启动App；postowned runner只跑明确方法）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_fixed5s_handoff/repro/project_resource_closeout.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_fixed5s_handoff/repro/project_review_metrics.py --output review_metrics_projection_02.json
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_fixed5s_handoff/repro/run_cpu.py postowned01 test_cr12_fixed5s_closeout.Fixed5sCoreTests.test_helper_still_requires_all_nonaux_exit_sealed_stop_and_grace test_cr12_fixed5s_closeout.Fixed5sCoreTests.test_actual_helper_grace_source_clock_and_summary_binding test_cr12_fixed5s_closeout.Fixed5sCoreTests.test_core_observation_independent_of_sealed_stop_and_later_review test_cr12_fixed5s_closeout.Fixed5sCleanupTests
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_fixed5s_handoff/repro/update_navigation.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_fixed5s_handoff/repro/final_delivery_check.py
```

本轮到此停止：不追加App、重PLAY、故障探针、完整raw复审、训练或下一实验。新增实现/运行结果及事后修补一起交用户/GPT审阅。
