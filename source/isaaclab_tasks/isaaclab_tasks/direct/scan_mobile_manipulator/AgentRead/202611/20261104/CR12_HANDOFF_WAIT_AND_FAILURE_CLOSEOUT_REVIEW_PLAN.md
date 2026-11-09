# CR12 当前边界握手与失败收口：合同审查、CPU 交错验证及最小修订方案

本轮为 SOURCE＋CPU，依据用户附件 `70de6da1-e195-4b48-b5b8-050e3daaa343/Pasted text.txt`。前轮三C、数值前缀和资源事实已获限定报告级接受；完整四任务、全流review和handoff可靠性没有通过。旧报告及其形成时标签保留。本轮方案待用户/GPT审阅，不自行签发 REVIEW PASS。

**核心发现：旧TIMEOUT记录的实际waited_seconds约0.265秒，失败close复用同一deadline后等待0秒。源码另确认已完成Camera请求的历史OFF deadline仍会裁剪后续handoff的作用域缺陷。推荐只修正活动scope的预算传播，并把正常推进与失败后的有限退出/封存分开；不提高运动限制，也不凭单次失败拟合更大的正常timeout。**

## 1. 八个直接回答

| 问题 | 结论 |
|---|---|
| 1. 旧c3261哪些已知、哪些deadline时未知？ | pre=post3261、pending0、OUTSIDE_STEP在wait记录成立；source和业务第7条随后已有记录；原exit/release记录晚于TIMEOUT。各内部状态的精确deadline快照/耗时分项未齐，不能由最终accepted或owner空闲倒推当时ready。 |
| 2. 一秒从哪里起算、做什么？ | outer_return同步写返回后取began，再加`_owner_wait_timeout()`；1秒是行政watchdog上限，还取局部scope剩余量的min。本次waited≈0.265s。在本次定向来源中未找到1秒匹配当前工作量的定量依据。 |
| 3. 等待与worker是否有具体依赖？ | Condition.wait不持owner/runtime/writer锁；但clock读、TIMEOUT日志、exit日志与失败seal共享锁/同步IO。原worker在持owner期间flush deferred failure会触发summary/封存，可能延迟实际退出；旧主要耗时未定位。 |
| 4. 共用deadline如何影响关闭？ | 本次close使用同一23341.125 deadline，记录DEADLINE、waited=0。Camera首次调用owner未释放却已消耗attempt标记，后来release不会补执行。 |
| 5. 原子seal补丁解决/未解决什么？ | 当前writer锁内prefix+append，raw/compact/内存使用同一probe；不保证runtime各字段同一状态时点，也不解决owner退出、设备清理或native dispatch同步。 |
| 6. 唯一主方案及CPU？ | `failed_closeout_v1`：活动scope预算、不可恢复失败锁存、一次固定行政closeout截止、真实owner退出后主线程失败快照，清理资格逐项判断。仅在本轮repro表达；CPU结果见第7节。 |
| 7. 必须native观察的关键量？ | 同一boundary从wait起点到真正当前release可见的时延，连同实际选中的活动scope/剩余量与deadline处缺项。它能区分残留scope、实际工作超时、发布延迟；当前不指定磁盘/GIL/GPU根因。 |
| 8. 下一轮怎样一次验证？ | 最小局部接线+短入口回归后，从fresh原共享四任务运行一次，保持v2路线/actual门/D12/Camera语义及原物理/API预算；轻量诊断同一次运行收集，不从旧三C续跑，也不另设短探针。下一轮额度仅为建议。 |

## 2. 范围、版本和证据来源

仓库 `E:/Project/IsaacLab_HARL`。缩写 `E/`=`scripts/environments/`，`Q/`=`source/isaaclab_tasks/test/`，`D/`=`source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/`，`R/`=`logs/scan_assignment/20261104_cr12_handoff_closeout_review/repro/`。旧 `G_old/`=`logs/scan_assignment/20261104_cr12_shared_speed_margin/`，其`attempt_01/`称`A_old/`、`repro/`称`R_old/`。

本轮生产/Q/profile/scenario修改=0，App/physics/native/getter/setter/render/真实Camera=0，无attempt、预热、策略推理/训练/checkpoint/Git写操作。仅新增本轮repro/主报告及局部导航。使用已复制Python状态、现有纯软件组件和明确SYNTHETIC设备端口。

旧运行的handoff/runtime/sequential三文件与当前SHA相同，分别为`0212f480df9e61d13fd30ef3bdac03bdcf3e8739505a3aae7c847ec67ffc10b7`、`9317d2dcb58ff91ced4f28966669515cababd8b33ae9defbce24429d27ecd1df`、`92b7b93db3eb84bec2153f313841caea92451aadc94cafc99ecdaaef71f9d00c`。当前ReferenceRuntime/compact writer/entry已含上一轮运行后的原子seal补丁；解释旧封存使用`R_old/post_owned_before/seal_fix_01/`对应保存版本，不能用当前修补后的行为解释旧执行。动态Arm源码绑定补丁同样保持，不回滚或重复实现。

证据标签：`PERSISTED_RUNTIME_FACT`为旧保存事实；`SOURCE_CONFIRMED`为当前及对应旧版本源码；`CPU_RECOMPUTED`为纯数据/软件重算；`SYNTHETIC_INTERLEAVING`为受控交错；`DESIGN_PROPOSAL`为下一轮候选；`UNKNOWN/RUNTIME_UNVERIFIED`为证据未覆盖。

读取优先使用旧报告、小结果和已提取尾部。发现旧handoff tail投影丢弃了原日志实际已写的deadline/waited字段后，依本轮授权**只进行一次目的明确的定向raw读取**：从既有checkpoint seq467867的byte1893571030到既有已处理末端1898035702，共4464672 B、1127行，提取c3261等待/owner/interval等少量字段到`R/c3261_wait_targeted_extract.json`。没有读取巨大seal行或重新解码/重hash约1.905GB整流。新小包的range SHA只属于该4.46MB范围，不是旧raw整文件hash。后续全部复用小包。

## 3. 当前谓词、生产者、发布时点和截止证据

| 必要事实 | 生产者、发布与相关锁 | 消费者及用途 | c3261可确认/不可确认 |
|---|---|---|---|
| 当前native边界 | public pre/post→runtime clock→gate.native_event；clock取runtime RLock | ready要求完整clock相等、pending0、OUTSIDE_STEP；拒绝同outer多interval或main中推进 | wait_begin/TIMEOUT采样为3261/3261、pending0、generation1；不等于native事件派发已退栈 |
| 双方source取得 | callback共同capture→source_boundary→各slot sample；原子writer receipts | 同边界数值/反馈与source引用 | source_boundary468958，slot refs468959/468960；原生读取各段独占耗时UNKNOWN |
| source检查与accepted | source checks、共同geometry、active receipt；source_valid先赋真，再写m2_slot_source | 后续控制资格；ready由完整callback退出链间接衔接，不单看source_valid | 两slot最终accepted及已处理检查成立；其精确deadline前时点不能由最终summary代替 |
| `_current.clock` | callback在source检查前已赋值 | ready的current匹配项 | 单独current匹配不证明后续检查完成 |
| owner进入 | sequential非阻塞acquire `_seq_lock`，设owner/busy后写entry | 单owner、thread/token/scene/generation/clock匹配 | 本次entry3261记录存在；退出前持锁保护对象身份 |
| durable exit | worker在持owner时写exit，write/flush/fsync返回后M2保存该receipt，再增加exits/last_exit | 发布依据必须指向该exit自身，不能用共享latest序号 | exit468999晚于TIMEOUT记录；写入事件、调用真实返回、owner释放是不同事实 |
| 实际owner释放 | acquire所属线程在finally清owner/busy并release seq lock | ready要求三项空闲；主线程不能代清 | 最终summary已释放，但早期Camera关闭记录未释放；deadline时全组合UNKNOWN |
| release发布 | M2 super.run_legacy返回后，先写callback_released，再在Condition内赋release/notify | 唤醒只触发重查；clock、outer、accepted sequence关联 | release469001晚于TIMEOUT；内存发布时间未保存。source accepted不能代替此项 |
| outer/epoch/token | wrapper捕获outer；exit包含owner token/accepted sequence；release携带callback_outer | 新native边界要求同outer；零新增physics可复用同boundary release；entries=exits=last_exit | 原ready没有独立token等式，token由owner及receipt链维护；旧Event或错outer不能放行 |
| 当前业务interval | callback→bridge.observe_interval，连续step/合法Ak下append后写m2_interval | D12收集、正确权属来源 | seq468987；3259业务=271×12+7。不是收满12漏finalize，也没有已证明多走第13步 |
| main服务与下一Ak | ready后原after_outer_update；满D12才finish_block/下一个begin | 原主线程ContextVar与一次性消费；下一update资格 | c3261未有main_service_enter/done/permit；7/12无需本次finalize，不能补C/ACK |
| next-update许可 | gate完成ready、必要服务、末检查才permit；close/失败finally永久false | 唯一原outer update入口 | seq468993 blocked，最终physics仍3261；迟到release不恢复episode |
| failure/stop/seal | 原foreign failure先defer+seq_stop/target_closed；worker flush时锁存首错、写失败及seal；stop意图与实际stop调用分开 | 禁止新提交、保持真实attempt/return/commit、失败收口 | 原handoff首错保留，后续exit/release/secondary不改成功；旧全流review仍false |

这里的native `pending=0`不是要求每个controller command pending也为0。已提交命令可能需要下一次合法physics反馈；将正常pending统一清空作为next-update前提会阻止反馈本身，候选不引入此条件。

### 小型事件与时间表

| 序号 | 记录 | 已知时点语义 |
|---:|---|---|
| 468894 | outer_return | 原app.update已返回；同步记录返回后才建立正常deadline |
| 468896 | wait_begin | owner_active=true；deadline_monotonic=23341.125 |
| 468958 | source_boundary | 已取得当前两槽source，后续检查/控制仍有各自执行次序 |
| 468987 | business interval | 第272块第7条，累计3259 |
| 468988 | TIMEOUT | waited_seconds=0.2649999999994179；不是1.000秒实等 |
| 468989 / 468991 | closeout wait begin/end | 同deadline23341.125；outcome=DEADLINE、waited_seconds=0.0 |
| 468992 / 468993 | first failure / blocked | 原M2_HANDOFF_NOT_ESTABLISHED；next-update关闭 |
| 468995 | 旧probe_sealed | prefix比实际前项少1行/713B；旧全流review拒绝，结果不回写 |
| 468999 / 469001 | legacy_exit / callback_released | 后来确有退出/发布记录；不能称永久死锁或原raw缺exit |
| 469003 / 469004 | native subscription secondary / STOPPED cleanup | 后续关闭事件，不证明与首错同因 |

旧guard另保存stop queued→issued=`2.2642993 s`，来自`perf_counter_ns`。它不是handoff等待、owner总耗时、fsync独占耗时或物理时间。旧首错details/metric_contract=null是该异常本身无数值详情，不伪造速度metric/actual/threshold。

`waited_seconds`是`finish`的began到TIMEOUT参数采样之间的elapsed，包含同步记录和clock等开销，不是Condition纯阻塞时长。依单调性可确定本次实际选中的timeout≤0.265s，精确timeout因缺began仍UNKNOWN。`deadline=began+timeout`，预算函数另取before；即使旧OFF项命中，也不能忽略两次取时差，把`deadline−30`当作close_boundary。

## 4. 等待合同和临界路径审查

### A正确性、B有限性、C数值、D收口

A的当前source/clock/owner/receipt/outer及main资格有直接正确性用途，缺少时不能推进。B的有限等待防止未经限定的主线程挂起；不能由Python源码证明native调度必然结束。C的`1.`来自工程watchdog，在本次定向源码和20261030报告中未找到当前ROUTE＋IDLE工作量的量化依据；既不当成物理安全线，也不据一次后来release拟合更大数值。D只决定失败后哪些退出/清理可进行，不能转成业务重试。

`finish`每个outer重置正常deadline；起点不是owner进入、前一boundary或整个app.update开始。deadline还被PLAY、request、Camera初始化、completion tail与capture/OFF剩余额度裁剪。正常wait循环先检查ready，再比较剩余时间：ready在一次检查成立可先退出，哪怕此时monotonic已越deadline；反之ready检查false后到TIMEOUT落盘前worker仍可前进。不能把原合同描述为所有分项都有严格deadline前的到达证书。

### 已确认的Camera预算作用域缺陷

`_owner_wait_timeout` L744–749对`camera_team.requests`里任何保留对象使用`close_boundary+30`或`capture_boundary+60`，未判断state或retirement。`MultiRobotCameraTeam.retire` L257–264把request/custody归档，但保留`requests[robot]`直到下一次bind；`boundary_facts`允许无binding且已retired的请求用于idle维护。另一方面，原`observe_outer`只在`CAPTURE_CLOSING/CLOSING_AFTER_FAILURE`消费OFF检查，`_camera_tick`跳过`SUCCEEDED_OFF/FAILED_OFF`；成功OFF后原业务另用completion-tail10秒，而不是继续OFF30秒。

因此已经结束的Camera操作可把peer仍在运输的正常handoff压短到0；这是SOURCE_CONFIRMED的预算传播错误，不是需要放宽Camera OFF保护。候选保留历史request/时间/receipt，仅让计时器在其原活动stage适用。

旧小包确证r1已SUCCEEDED_OFF、retired、进入IDLE；r0正在t0运输。`completion_tail_started`在正常C后L849已清空，不能误称残留tail。旧记录未保存每个scope剩余值与selected-min，也未保留r1 close_boundary的monotonic起点；**不能把deadline−30补写成实际旧close时刻，或将0.265秒唯一归因于某一scope作为直接运行事实**。旧OFF=16.25s、completion tail=3.593s、idle19ticks仅支持背景；OFF scope起点和request_close使用的now并非同一采样，epoch received_wall_time也不能与monotonic相减。

进一步排除：旧整次owned约1611s，小于PLAY12500s和当前task5000s；Camera初始化完成，完成tail已清，r0新binding替换了旧request。结合这些状态，源码推断强烈指向r1已退役请求的旧Camera边界，但这仍不是保存了实际min-selector的直接运行证据。

### 锁与等待依赖图

```mermaid
flowchart LR
  M[原main app.update返回] --> W[当前boundary ready循环]
  W --> CV[Condition.wait 释放condition锁]
  W --> RC[clock读取 runtime RLock]
  W --> J[同步journal writer锁与fsync]
  C[worker持seq owner锁] --> S[source 数值 控制及证据]
  S --> J
  C --> F[flush deferred failure]
  F --> RS[原summary与失败seal]
  RS --> J
  C --> X[durable exit写入并返回]
  X --> U[真实owner finally释放]
  U --> P[super返回后release日志及发布]
  P --> J
  P --> CV
  W --> MS[ready后原main服务 D12与下一Ak]
  MS --> N[下一次原update许可]
```

等待Condition时没有持有callback完成所需的owner/writer/Camera锁；但整个函数并非严格1秒返回：clock锁、日志/序列化/fsync都在轮询deadline之外可能耗时。当前writer补丁不反向取runtime锁，没有新增writer→runtime锁环。原callback持seq owner时处理foreign deferred failure会调用真实fail→summary/seal/compact，然后才写exit/释放；此可复现软件路径把失败证据重活放到退出关键路径，候选将全summary推迟至主线程失败收口。

recorder另有RLock用于结果/marker，与raw writer不是同一个锁；stop delivery领取时非阻塞检查seq owner，释放seq锁后才调用entry的stop Event/recorder hook。Camera completion证据为evidence→domain锁序，是业务消费资格，不能充当最终设备销毁屏障。本次直接链未发现writer内反取runtime/seq/recorder的闭环；这不证明SDK/plugin全部无死锁，也没有测得哪把锁占据旧0.265秒。

当前ROUTE＋IDLE组合仍先共同scene/source与几何，再按slot处理反馈；transport执行carrier/joint hold，idle执行原维护joint命令及对应反馈。二者都保留receipt、scope和Camera copied context；idle并非“没有工作”。没有依据断言它比双活跃更慢，亦无旧getter/fsync/GPU独占耗时。原installed Python callback是直接调用链，没有必须再app.update才执行的Python await；这不等于native活性保证。候选不等待未来frame、OFF机会、peer任务完成或下一physics反馈。

## 5. 失败关闭、设备上下文与封存边界

原调用顺序为：正常TIMEOUT→foreign failure关门/defer→gate.close沿已耗尽deadline→main finally尝试close_camera→原close_reference执行真正timeline.stop→STOPPED原清理→source private shutdown/App close。worker可能同时仍在flush失败/封存→写exit→实际owner释放→交付stop Event→发布release。`_seq_actual_request_stop`在本entry仅置主线程stop Event/marker，**不是timeline.stop**；`_seq_stop_returned=true`不证明物理派发结束。

`close_camera`在检查owner之前先设置`camera_release_attempted=True`，所以第一次NOT_EXECUTED后将永久返回旧结果。设计应推迟首次真正调用至有资格；“未执行”不能先消耗真正的释放尝试，也不能事后回填PASS。

对应installed AsyncDemoBase说明timeline STOP可在异步simulation等待结束之前派发；其STOP handler只改flag，不能误称该handler直接删除physics subscription。另有SimulationContext STOP callback删除physics回调持有者，PhysX接口说明physics subscription不可在onUpdate callback内改动；项目private shutdown也释放订阅/view。旧native error没有subscription对象/调用栈，无法唯一指出哪个调用者。owner释放与Python wrapper退出都不等于全局native event dispatch已结束。

定向installed依据为`omni.physxdemos/utils/__init__.py:285–292,384–407`、`omni/physx/bindings/_physx.pyi:1846–1870`、`isaacsim/core/api/simulation_context/simulation_context.py:1365–1370`；当前对应文件与旧preflight哈希相同。完整安装路径及逐项来源见`R/notes_closeout_source.md`，未导入Kit。

候选仅对可控项目顺序作修订：真实owner退出后，沿主线程一次原timeline.stop、原STOPPED及回调返回后的清理边界逐项判断；不递归update/fetch、不手调callback。无法证明安全上下文的订阅/view删除保持NOT_EXECUTED及原因。CPU使用的dispatch-finished token只是SYNTHETIC端口，不是已找到可直接查询的native同步API，不能凭一个布尔值签硬件/SDK清理成功；下一次真实验证须保留具体cleanup phase/线程/上下文诊断。

已有atomic seal使prefix取样与seal append不可插入，统一返回probe用于raw/compact/内存。它不是跨runtime全部字段的大事务。旧错误由保存旧版本解释，当前补丁不重新设计。合法seal后cleanup事件可在尾部追加；review应分别验证seal覆盖prefix、尾部连续序列及语义，不截断raw或回写旧schema谋取PASS。

## 6. 唯一推荐候选：活动scope预算＋独立失败收口

候选标识`failed_closeout_v1`，只在`R/candidate.py`表达；不另建profile/runtime副本或通用调度/日志平台。

1. **正常推进**：复用原begin/ready/finish、source/owner/exit/outer关系和主线程服务。正常watchdog暂保留1秒行政上限，原因是先修已确认的活动scope错误并隔离变量，现有证据不足以量化更大值；不声称1秒已经适配所有callback或修补必能避免旧超时。Camera60/30只在原活动capture/closing阶段裁剪；真实active task、PLAY、init、tail照旧，terminal/retired对象留作历史。未知状态不能静默成为放行依据。
2. **失败锁存**：立即关闭目标/next-update，保留原exception/category/where和copied详情；foreign failure不等待owner队列才能建立首错。复用真实ReferenceRuntime.fail的锁存/日志/secondary逻辑；全量失败seal推迟到main收口，不能让worker大summary拖在owner退出之前。正常成功seal保持原路径。
3. **在途退出**：当前native setter不能被中断或假称未发生；在原操作边界由stop/target gate阻止新事务，保留每机attempt/return/commit/pending。唯一owner按原finally退出，主线程不代清锁。晚到release只能允许失败收口，绝不恢复业务、补C/R/ACK或finalize partial块。
4. **固定失败截止**：接收同一时钟域的原行政绝对截止，采用`min(原closing硬截止−5s, owned硬截止−10s, cumulative硬截止−10s, 仍PLAY时原PLAY截止)`作为可开始新收口工作的soft截止；不存在的scope不补造余额。closing硬截止来自首次failure/stop意图和原60s上限；已有更早closing起点只能收紧。不复用已耗尽的正常deadline、不续期、不额外发60秒。所有等待/持久化/清理共同消耗原closing/owned，soft预留用于原外层处置，不是新的正常重试时间。
5. **退出后封存**：仅main在owner/锁/busy/Python callback wrapper退出后，以原合法idle控制owner形成失败摘要并调用现有atomic seal；标签明确只是Python owner静止、业务已失败，native派发资格另判。callback始终不退出或锁不能无阻塞取得时，保存小型非静止copied partial/UNKNOWN并交原外层监督，不强制全summary或假封存完整。
6. **清理**：首次Camera release及订阅/view清理等到其线程、owner、STOPPED/事件上下文资格具备后才调用。无法建立资格则明确NOT_EXECUTED；发生cleanup异常保留secondary，不能覆盖首错。进程退出事实、费用独立保存，进程exit0不能回填未执行设备调用。

`closing60`、owned/PLAY及closing5s、owned/cumulative10s预留来自现有行政预算（`RecoveryStageBudget.deadlines`），非本次测得的最坏退出时延。Python无法抢断已经进入的native调用、runtime锁等待或同步OS fsync；外层原13000/closing监管仍是最终处置边界。候选的有界声明针对退出等待和开始全摘要前的非阻塞资格检查，**不包括原`ReferenceRuntime.fail`锁存、同步记录和已经进入的IO**，不能声称整个close函数必在该期限内返回。

原外层已有`note_stop_intent → execution_stop_requested`建立closing边界，并非只等close_reference；但该hook晚于同步failure日志，时间采样也不同于候选failure_at。正式实施必须传递同一首次失败绝对截止并保持原stop机制，记录marker差值；不能把目前两个起点说成严格相同，或在原closing已经开始后续发完整60秒。该接线仅属下一轮实施要求。

repro端口`CloseoutBudget.owned_deadline`约定接收外层已裁剪owned/cumulative并扣预留后的soft绝对值，`closing_soft_deadline`接收已存在的更早关闭截止；默认closing_seconds=55仅为原60−5，测试使用更短合成期限。当前没有真实entry预算传输接线，不能将注入端口存在写成原外层已经使用了该候选。

封存字段必须区分`failure_at`、snapshot_at、copied_fields_not_atomic_state、owner/wrapper状态、业务计数与控制副作用、cleanup资格和后续exit事件。若封存非静止快照，之后release记录是合法尾部，不悄悄更新原业务完成状态。首错持久化先于等待/大summary；写入失败则另记persistence secondary/UNKNOWN，不无限等记录变完整。

## 7. 针对性CPU与受控交错结果

最终两次不重叠选定CPU执行合计 **14方法/16子例PASS**，不是将历次迭代累加。所有设备、时间与调度边界均为`SYNTHETIC_INTERLEAVING`，生产/Q/profile保持不变；不重跑原30方法、28路线、8798步长链或历史全流。

| 最终结果文件（R/） | 范围 | 实测CPU结果 |
|---|---|---|
| `cpu_candidatefinal01.json/.txt` | 11个窄候选方法＋2个原atomic正式短Q | 13方法/14子例PASS，55.703s |
| `cpu_persistencefinal01.json/.txt` | 原AttemptPersistence、合成copied退出/费用，摘要序列化与路径写入失败 | 1方法/2子例PASS，0.140s |
| `cpu_final_coverage.json` | 上两份结果的非重叠方法/版本汇总 | 14/16；只是汇总，不是又执行一次 |

候选SHA256=`12de00ed3115f61b28e7ca0dd5616bc159434bbe9b15420c1f71ef1476c80708`。candidatefinal01记录123个直接/传递导入的软件文件，其中121项有执行前后hash且一致；`_cr12_shared_evaluation.py`、`_cr12_visual_source.py`只在执行中导入，诚实记录after-only，**没有补造其本轮prehash**。persistence独立运行前后绑定一致；最终保护再对全部记录的当前hash逐项比对。AST与禁用原生导入屏障通过，CUDA未初始化；CPU journal里的physics/native/getter等事件名来自替身，不表示调用了实际API。

真实软件调用链为`advance_original_outer_update → CurrentBoundaryHandoff.finish/ready → MultiRobotRuntime/SequentialLegacyRuntime.run_legacy → 原source/控制/bridge主线程服务 → ReferenceRuntime.fail/seal → _write_runtime_evidence → write_probe_seal → review_stream + HandoffReview`。fixture仅替换native设备/plant/frame和明确列出的完成端口，没有将ready或review整体mock为真。`SharedCompletionPorts`缩短运输/arm等物理过程，实际Camera请求状态机、authority C/receipt/custody/退役仍由原组件生成；这不是共享路线数值仿真或新的四任务native验收。

| 用户要求的交错类别 | CPU入口及可判别事实 |
|---|---|
| 1 正常/旧通知/错epoch | 正常原outer入口；过期release、错callback_outer及重复wake不满足当前ready；真正当前release后才推进 |
| 2 source accepted但exit/release延迟 | 在真实exit落盘返回与owner释放之间显式Event屏障；已有source不构成next-update许可 |
| 3 正常deadline之后退出 | 真实wait→TIMEOUT/fail，closeout释放worker；首错/permit=false保持，主线程封存后原微型journal复核；再调用原outer不执行update |
| 4 永不退出/锁占用 | 可控时钟耗尽原行政截止；保持锁、partial/UNKNOWN，不强清owner；runtime锁占用覆盖与fail初始锁存窗口分开声明 |
| 5 同线程/零physics/D12 | 同线程拒绝自等；零增量可服务同clock；partial不finalize，满12一次finalize/下一Ak；失败自owner close为0次等待 |
| 6 三C后的ROUTE＋IDLE | 实际生成r1/t2、r0/t1、r1/t3，再由r0认领t0；退休request保留，旧预算0.265→0/候选1；随后合成超时不回滚三C/receipt/两类退役，不造第四C/ACK |
| 7 部分设备写入 | 实际顺序carrier dispatch中第二机失败，attempt=[1,1]/return=[1,0]；独立双Arm adapter prepare/submit seam保留首机commit/pending和第二机未commit，不混称完整runtime arm rollout |
| 8 fail/seal与worker append | 本轮迟到exit后main seal；另复用正式atomic短Q构造summary后foreign append，raw/compact/内存probe一致；原stale-prefix反例仍被未改reviewer拒绝 |
| 9 prefix正确但在途summary | 显式负对照在owner仍活动时用原writer封小快照；integrity可通过，active_owner/lock=true、probe_complete=false、handoff complete=false，不当终态 |
| 10 IO/poison/cleanup异常 | 原atomic短Q注入raw append/compact失败，保留首错、stop一次、raw poison拒重试；候选cleanup异常仅secondary。另用真实AttemptPersistence验证copied退出/12.5s费用：TypeError走small失败结果保首错；最终路径不可写保checkpoint/INCOMPLETE和20s含先前费用，不写假completed ledger。字段全为SYNTHETIC，不建立本轮App/OS进程或attempt目录 |
| 11 cleanup资格 | owner在途不调用release；晚退出但无dispatch上下文仍NOT_EXECUTED；仅SYNTHETIC匹配上下文token允许一次失败清理；过期不续期 |

小journal的`semantic_verified=true`在这些测试中特指原**HandoffReview** sink，不是全套动力学/source数值或旧全流复核。失败短集成的sink `complete=false`为预期；正常共享对照通过4个真实软件C、4 receipt/退役、唯一ACK且sink `complete=true`。实际旧c3261的271×12+7保持；合成共享失败使用短3个D12＋partial块，不声称复制旧全部线程/控制时间线。

最终证据位置：迟到退出`R/late_exit_oweoqtt8/`为source3、458行；共享三C失败`R/shared_three_dtt7h_uw/`为source46、3D12＋8/12、1056行；正常`R/shared_terminal_4cv5jjl8/`为source50、4D12/48业务interval、1151行。这些都是新微型journal，完整遍历对象不是旧1.905GB raw。prefix正确但owner仍活动的负对照也保持probe/complete=false。idle seal实际持主线程control锁，排斥迟到业务callback；被拒绝的late通知可留待外层处理，不能称native派发/所有队列已静止。

前期CPU构造失败均保留：`cpu_candidate01`缺少合成Camera boundary的physics_step；`candidate02`为receipt tuple/list比较与合成session缺summary字段；`candidate03`把原adapter返回的未commit误断言为抛异常。修复均局限新fixture/断言，没有改正式组件或把真实失败重新标PASS。`candidate04`对4个受影响方法定向复核通过；其结果不另加总。候选还根据独立审查补同线程不等待、首错竞争、实际idle控制资格和截止后不启动大seal等窄交错；最终结果另存，不用各轮重叠方法相加报总覆盖。

永久runtime锁用例是在原first_failure已锁存后占锁，分别覆盖owner同时占用和owner已空两种关闭路径；它不证明`ReferenceRuntime.fail`初始锁存可抢占。显式Event/屏障与虚拟时钟控制交错，测试中的5秒Event/join是fixture故障兜底，不是新的生产watchdog。所有CPU耗时仅是本次软件工作量，不拟合旧App fsync/getter/GPU独占耗时或最坏上界。

## 8. 最小诊断与下一轮实施清单

保留一次wait的固定起点、deadline、实际timeout、各适用scope及selected-min；记录expected/current clock与outer/owner/release身份、deadline观察时的缺项和采样时点。保留durable exit开始/返回、真实owner释放和release内存发布的单调时刻，再加failure-closeout开始/截止/清理资格/终态原因。已有wait字段必须进入小投影，不再只丢弃后留下UNKNOWN。

这些是有限copied字段和monotonic时钟，不新增getter/scene/physics；不为每次轮询fsync。可以在每个callback内保留有限阶段时间戳，随原exit行一次写出；等待者只在begin/end或发生状态转换时落小记录。source读取/数值控制/durable exit分段仅用于区分瓶颈，不能冒充GPU独占计时；无法无阻塞采样的锁状态标UNKNOWN。

| 下一轮局部接口 | 具体变更与用途 |
|---|---|
| `_owner_wait_timeout` | 使用当前Camera FSM活动scope；返回或保留可审查的预算分项/选中项；原所有数值及真实active边界不变 |
| CurrentBoundaryHandoff close/诊断 | 正常谓词不删；失败close接收原行政soft/hard绝对deadline和起点，保留预留量，永不恢复permit；保存缺项与精确时点 |
| fail/seal与run_legacy边界 | 保留原首错/真实副作用，推迟大summary到主线程退出后；保留真实callback wrapper退出见证，不能替代native派发证明 |
| entry finally / close_camera / stop-intent监督 | 共用首次失败绝对截止及原marker，先做有限失败退出协调，再按资格执行一次设备释放；未执行与真正attempt分开，不提前锁死NOT_EXECUTED |
| STOPPED / private shutdown | 保持原线程调用上下文，记录具体清理阶段；回调仍在执行时不释放其资源；资格未知不调用 |
| compact summary / handoff reviewer投影 | 沿用原子seal与source绑定补丁；标注快照时点/partial和合法cleanup尾部，保留deadline/分项，不能放宽完整业务判据 |
| 正式短Q | 将本轮窄交错用例移入现有Q；验证实际entry绑定与旧默认，不复制第二套runtime |

建议下一轮在上述正式接线及最小CPU通过后，**仅一次fresh共享四任务App、owned≤13000秒**，没有恢复槽；从全新初态运行，不从旧三C续接。保持speed_margin_v2、planning_v_max=0.08356571126164536、原actual速度门、scenario/nearest/D12/controller/Camera语义。业务14100、physics14108、D12 1175、native H=117.50000612810254s及逐API原上限复用；新增计量为零native调用，正常及失败等待都计墙钟，无额外物理区间或“第13步”。这只是下一轮建议，本轮没有建立attempt或获得额度。

关键判别：若去除已结束scope后正常当前release在原行政窗口内取得，支持scope修复有效；若真正活动scope耗尽，按原任务合同失败；若1秒watchdog仍先于真实release而其他scope充足，依据记录的各阶段时延再审其行政数值/临界路径，不以单一成功或迟到值拟合阈值。若退出已完成而原订阅secondary再现，按具体phase/上下文定位，不能用资源自然退出覆盖。

## 9. 命令、保护与交付

固定环境与最终命令（仓库根PowerShell；结果标签已存在，重跑须另选新标签，不能覆盖）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261104_cr12_handoff_closeout_review/repro/run_cpu.py candidatefinal01 test_candidate test_cr12_atomic_probe_seal.AtomicProbeSealTests.test_stale_snapshot_interleaving_and_three_copy_identity test_cr12_atomic_probe_seal.AtomicProbeSealTests.test_append_and_compact_failures_preserve_first_error_and_stop

& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261104_cr12_handoff_closeout_review/repro/run_cpu.py persistencefinal01 test_persistence.CopiedFactsTests.test_summary_failures_keep_copied_exit_charge_and_primary

& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261104_cr12_handoff_closeout_review/repro/finalize_documents.py protect cpu_final_coverage.json
```

已核对解释器为`C:/isaacenvs/isaac45_harl/python.exe`。本轮直接保护起点55文件，包含适用规则、直接生产/Q、旧紧凑结果/报告与导航；其中2份导航按授权局部修改，其余53项保持。交接先按字节归档、再保留旧全文作为原样后缀；索引只改当前CR12主题的短前缀。`R/navigation_changes.json`记录边界，`R/final_protection.json`记录直接输入/最终CPU版本、HEAD/index、旧raw stat、新增链接与AST检查；没有全仓/安装哈希库存。旧raw仅stat和上述一次定向小范围读取，无全流hash/decode。

旧三C/delivery/逐请求退役、已认证checkpoint局部事实、旧全流verified=false/complete=false、原首错/secondary、设备release未执行、资源PASS/41自然exit0、第三请求未native覆盖、makespan/AUC_H=null、STOP_UNCONFIRMED全部保持。本轮不能将候选CPU或记录解释写成新native成功。

## 10. 必要辅助证据

| 结论/检查 | 位置 | 用途及限制 |
|---|---|---|
| 旧实际结果及本轮接受边界 | [前轮主报告](CR12_SHARED_TASK_SPEED_MARGIN_IMPLEMENTATION_AND_RUNTIME_REPORT.md) | 三C与完整失败分层；不改旧报告 |
| 现有握手来源 | [20261030 M2 D12报告](../../202610/20261030/CR12_M2_D12_MAIN_THREAD_HANDOFF_RECOVERY_AND_RUNTIME_REPORT.md) | 只用握手/有限wait/退出说明，不重验旧四任务 |
| 原wait精确字段 | `R/c3261_wait_targeted_extract.json` | 一次4464672B定向读取；0.265s正常wait/0s close；非整raw hash |
| 源码与旧证据表 | `R/notes_boundary_evidence.md`、`notes_closeout_source.md` | 版本、谓词、锁、installed直接链及UNKNOWN |
| 设计候选/CPU | `R/candidate.py`、`cpu_fixture.py`、`test_candidate.py`、`test_persistence.py`、`notes_cpu_results.md`及第7节最终结果 | 仅repro，不被生产调用；受控交错不证明旧唯一线程顺序 |
| 直接保护 | `R/baseline.json`及最终保护结果 | 直接输入/历史stat/HEAD/index，无全仓库存 |

本轮在一次针对性审查、主候选CPU与实施建议交付后停止；下一轮实施和App需要新的明确任务。
