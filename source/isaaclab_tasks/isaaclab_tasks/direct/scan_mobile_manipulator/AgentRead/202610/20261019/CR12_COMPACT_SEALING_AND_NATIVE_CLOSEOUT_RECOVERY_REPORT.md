# CR12 Compact Evidence Sealing and Native Closeout Recovery

日期：2026-10-19。状态：**本轮实施、完整60样本CPU复放和4样本真实关闭验证完成；MILESTONE_STOP，待GPT／用户审阅**。本报告没有自行授予REVIEW PASS或下一阶段权限。

## 本轮八项直接结论

1. **已定位的开销与错误边界**：旧raw中的单条全量seal为10,411,225B，占44.68%；probe内drive／readiness轨迹各8,050,231B且相同，result又重复内嵌。源码确认多次完整summary／复制／保存位于停止关键路径。旧18.359s的精确分摊及唯一关闭原因仍UNKNOWN；旧日志未取得app.close开始，不能称为app.close内部死锁。
2. **已实施的最小精简**：新显式schema以durable raw前缀引用替代整条轨迹重复内嵌，保留原packet、数值精度、身份、clock、硬检查、partial／UNKNOWN和失败事实。严格hydration恢复原数值复核输入；旧profile默认不变。
3. **同一旧60样本对照**：raw 23,300,342→13,058,923B；result 44,276,245→483,873B；probe_result 20,794,745→158,711B。两份旧完整deepcopy 1.174842s、新投影0.010575s；两份原atomic保存5.024510s、新保存0.087681s。它们是CPU单次测量，不是旧App延迟的精确归因。
4. **fresh范围**：仅一次新App，4个合法native样本、48项目标比较匹配，硬保护4/4，控制写入0；物理5=init4+measurement0+drain1。验证实际writer→seal→owner退出→主线程stop→原STOPPED cleanup→任务私有shutdown→app.close调用及外部进程退出。**60样本数据量已CPU验证；4步同场景native关闭已实测；60步实态耦合关闭没有再次实测。**
5. **实际耗时**：停止意图至主线程接收0.078s、至timeline.stop调用0.156s、至app.close调用0.343s；全部所属树退出时距最早意图4.250s。raw保存0.015s、seal0.031s、私有shutdown0.031s。成对进入／返回明细见下表，嵌套区间不能相加。
6. **进程结果**：41个PID＋creation-time身份，CORE9／AUXILIARY30／UNKNOWN2全部自然exit0；target／Conda／supervisor均0；force0、残留0。辅助本次自然退出，没有受控强制回收。
7. **剩余UNKNOWN**：本次未见未完成的必要cleanup或存活CORE阻断；app.close的Python返回、post-close clock仍UNKNOWN。旧关闭失败的唯一根因和各候选贡献未被本次成功反证或唯一定位。
8. **物理资格未建立**：fresh readiness0/4只作记录。旧readiness仅6…11成立、c12回落且到60未恢复；持续readiness、motion资格未建立。q_ref／joint/carrier target／motion／hold均NOT_RUN；CR12_FULL_NAV_PARK_NOT_QUALIFIED；SCANNING_AND_LEARNING_NOT_RUN。

## 接受边界与证据域

本轮使用独立预算1/3 App、32.672s/2700s；剩余2槽未使用。前轮完整60样本观察已获用户限定接受，但旧3个CORE force124和整体关闭FAIL原样保留。本轮关闭PASS不回写旧raw、退出码、报告或预算。

| 分层结果 | 本轮结论 |
|---|---|
| HISTORICAL_EVIDENCE_RECONSTRUCTION_EQUIVALENT | PASS，逐条raw／完整summary／统计精确一致 |
| COMPACT_SEAL_IMPLEMENTED | 新opt-in实现，可靠前缀与严格转换入口 |
| FULL_60_SAMPLE_CPU_LOAD_CHECK | PASS，DERIVED_FROM_HISTORICAL_RAW |
| NATIVE_CLOSEOUT_SMOKE_PASS | PASS，限定本次4个真实样本 |
| NATIVE_CLOSEOUT_TESTED_SAMPLE_COUNT | 4 |
| SOURCE_CLEANUP_STATUS | 原STOPPED cleanup返回；任务私有退出cleanup返回 |
| CORE_EXIT_STATUS | CORE_NATURAL_EXIT_PASS |
| AUXILIARY_RECLAIM_STATUS | AUXILIARY_NATURAL_EXIT |
| OWNED_REMAINDER_STATUS | OWNED_REMAINDER_ZERO |
| motion_qualification | false |

代码中的工程`advance_allowed=true`来自既有角色关闭检查；同时`milestone_stop_required=true`、`qualified_case=false`、运动及目标协议资格均false。它不授权本轮继续运动。

路径缩写：`E=scripts/environments/`、`Q=source/isaaclab_tasks/test/`、`L=logs/scan_assignment/20261019_cr12_compact_closeout/`、`R=L/repro/`、`A=L/attempt_01/`。以下事实均来自本轮实际源码、旧只读证据或本次fresh输出，CPU／native域分别标明。

## 封存调用、记录精简与完整60样本CPU检查

当前源码和旧文件已经定位到重复保存整条轨迹的开销。旧 `ReferenceRuntime.seal()` 在合法 legacy owner 尚未退出时构建完整 summary；其中 `packet=self.summary()` 位于 runtime `_lock` 内，随后同步写入 `probe_sealed`、保存 `probe_result.json`，再以 `plain(packet)` 复制到 `sealed_probe`，最后请求停止。旧关闭路径还会重复调用 `runtime.summary()`，并将完整 runtime 与 sealed_probe 一并写入 result。旧时间线中停止请求到 `simulation_stop_before` 约 18.359 秒包含完整结果保存路径，但缺少足够的进入／返回标记，不能将这段延迟全部归因于 JSON，也不能据此认定 `app.close()` 内部死锁。

| 保存／停止位置 | 旧路径的实际行为 | 本轮明确 opt-in 的变化 |
|---|---|---|
| 最后一个合法样本、原串行 owner 内 | 完整 summary 封存完成后才进入停止请求 | 完成同一原始 endpoint 资格检查后立即锁存停止意图和关闭采样闩，再持久保存最后样本；未重开 gate、未降低 owner／native 身份门 |
| 最后 raw 写入、writer 锁内 | 同步 JSON 写入、flush、fsync | 继续同步持久写入；只在 write／flush／fsync 全部返回后推进序号、字节边界与增量 SHA-256 |
| `probe_sealed`、owner 内 | 将整条轨迹作为一条大型 raw 记录写入，并写出完整 probe_result | 保存小型 schema 明确的 summary；其 raw 引用绑定 seal 之前的已确认前缀，包含 attempt／profile、序号、字节边界、hash、覆盖与首错 |
| owner 退出及主线程接收停止 | 由既有串行实现负责 exit／释放／停止交付 | 保留该交付顺序；不持有 callback 锁等待主线程 STOPPED |
| 主线程关闭汇总／结果保存 | 重复生成完整 summary，result 内有两份完整轨迹 | 使用有界当前状态和 raw 引用；关闭阶段复用同一次 summary，保存函数不调用 native getter |
| 外部核验 | 旧 reviewer 直接读取完整 summary | `hydrate_entry()` 先严格验证 byte-prefix／identity／seal，再在退出后的 CPU 阶段恢复 reviewer 所需字段；默认旧读取入口保持 |

具体改动由新模块 `E/_cr12_compact_evidence.py`、`E/_cr12_compact_closeout_runtime.py` 和 `E/_cr12_compact_closeout_io.py` 承载。`TrackedDurableJournal` 将 journal identity 只写入第一条 raw 记录，由前缀 hash 绑定；`snapshot_prefix()` 只复制有界元数据并读取增量 digest，不重读文件。封存后追加 drain／cleanup 不会被冒充为已经封存的完整文件。部分写入或 fsync 失败时保留最后确认边界、标记 `EVIDENCE_SEAL_INCOMPLETE`，拒绝继续写入或伪造成功 seal；运行侧仍进入原停止收口路径。

本轮精简的是 summary 中的重复轨迹表示。原 raw 的 native getter、sample、target、contact、geometry、decision 等事件保持；没有删除连续相同的动态采样，也没有重编号、降采样或四舍五入。`drive_evidence_samples`／`readiness_samples`、backend contact 历史与 target 历史由 raw 引用恢复；当前 provider、计数、首错等有界状态保留。额外保留最后一组 contact 的有限尾部，覆盖尚未产生完整 decision 的部分失败情形。旧 raw 中 packet／sample／decision 之间已有的重复表示仍然存在，本轮没有重写整套 raw 格式。

旧 60 样本的量化结果来自本轮实际生产 writer、`project_runtime_summary()`／`build_seal()`、`hydrate_entry()` 和 `atomic_compact_json()`。转换目录为 `R/historical_60_compact_04/`，证据域明确标为 `DERIVED_FROM_HISTORICAL_RAW`，没有 App、CUDA 或 PhysX 操作，也没有向 fresh runtime 注入旧样本。

| 同一旧 60 样本数据量 | 旧文件字节数 | 新派生文件字节数 | 减少比例 |
|---|---:|---:|---:|
| `probe_trace.jsonl` | 23,300,342 | 13,058,923 | 43.95% |
| `result.json` | 44,276,245 | 483,873 | 98.91% |
| `probe_result.json` | 20,794,745 | 158,711 | 99.24% |
| 三者合计 | 88,371,332 | 13,701,507 | — |

新 result 约 472.53 KiB，probe_result 约 154.99 KiB，均低于本轮 1 MiB 工程目标。这些比例比较的是相同的旧 60 样本；不能用于将 fresh 四样本与旧 60 样本直接比较，也不是训练吞吐性能结论。

旧 raw 的单条 `probe_sealed` 占 10,411,225 字节，即整份 raw 的 44.68%；其余旧事件共 12,889,117 字节。60 条 `mounted_drive_evidence_sample` 占 4,444,742 字节；1,753 条 `mounted_native_getter` 占 2,098,436 字节；60 条 `mounted_native_sample` 占 1,438,833 字节；60 条 `mounted_drive_target_sample` 占 1,140,971 字节；480 条 contact 记录占 555,609 字节。新 raw 与非 seal 旧 raw 的大小差主要为小型 seal 和引用身份信息；所有非 seal 原始事实经恢复逐条精确比较一致。

| 同一次完整 60 样本 CPU 检查的操作 | 测得时间 |
|---|---:|
| 两份旧完整 summary 的 deepcopy | 1.174842 s |
| 两份新 summary 的生产投影 | 0.010575 s |
| 两份旧完整结果的原 atomic JSON 保存 | 5.024510 s |
| 两份新紧凑结果的生产 atomic 保存 | 0.087681 s |
| 全 raw 逐条重放，含 write／flush／fsync | 2.400216 s |
| 前缀验证及完整 hydration | 3.124748 s |
| 原独立 numeric reviewer | 5.690569 s |

这是本机单次 CPU 测量，受缓存和执行环境影响；旧完整保存使用其原缩进格式，新结果使用无多余空白但数值无损的 JSON 编码。测量同时包含重复表示移除与编码体量变化，不将它们拆成未经测量的独立贡献。旧真实 App 内完整 summary 的总生成次数仍是 `UNKNOWN_WITHOUT_TIMING_MARKERS`。此 CPU 对照明确执行两次旧完整 deepcopy、两次新投影；新 runtime 源码及针对性测试确认 summary 不遍历历史、不调用完整 backend summary、不重读 provider／native，其完整历史 summary 构建计数为 0。真实运行中的小型 summary 构建次数和保存耗时由新增标记另行统计。

本轮停止关键路径仍需保存最后一条实际样本、对新增序列化字节更新 hash，并复制有界当前状态；这些操作保留真实持久化合同。它不再因输出 summary 而复制全部样本、重算整条 readiness 统计或重读 raw 全文件。完整 hydration、全 raw numeric replay 和展示统计放在外部 CPU 阶段。以上 CPU 时间不能精确解释旧 App 的 18.359 秒，也不能证明 native cleanup／App 关闭已经恢复。

`R/historical_60_reconstruction.json` 的结果为 `PASS / HISTORICAL_EVIDENCE_RECONSTRUCTION_EQUIVALENT`。恢复后的完整 runtime、完整 sealed summary 以及每条 raw 事实与旧保存值均精确相等。原 reviewer 对 native 映射、getter 来源、单位、q／dq、root／link／COM 状态、mount、geometry、contact、原数值门、owner 和 clock 的重算返回 `complete=true, errors=[]`。本轮保留了 60 次 accepted owner entry／60 次 completed exit、40 次合法串行线程迁移及 0 rejection，未观察到 true reentrancy。

由实际 raw packet 和身份独立重建得到：

- completed 1…60 全部合法，720 项 native target／composed source 比较匹配，runtime 控制写入为 0。
- readiness 真值仅 c6…11；首次 pair 为 c6／c7。最长段 6 个样本、5 个间隔，跨度 0.041666668839752674 s。
- c12 首次回落，c12…60 共 49 个不合格样本，后续没有恢复段；终点 readiness 段为空，持续到 c60 的 readiness 未建立。
- 原 physics 计数仍为 started=completed=61、initialization=60、measurement=0、drain=1、pending=0；从 PLAY 至最后样本为 0.5000000260770321 s，首末样本跨度为 0.49166669230908155 s。
- 原 CORE PID 27592、22944、11828 的实际退出码继续为 124，`diagnostic_success=false`、整体关闭 `FAIL`、最终所属残留为空。转换没有重分进程角色，也没有将强制退出改写为自然退出。

原八份直接输入的 SHA-256 前后不变：raw、probe_result、result、supervisor_result、force_events、process_roles、preflight 和 command。随后 `R/historical_60_source_binding.json` 再次绑定前一 PASS 产物 hash，对实际生产 projection、hydration 和 atomic 保存重新执行验证：六个涉及源码的 before／after hash 全部一致，`prior_benchmark_source_hash_changes={}`，新投影与既有派生产物一致，重新序列化字节也完全相同。该复核用时为投影 0.009158 s、验证与 hydration 2.189788 s、两次 atomic 保存 0.021009 s；其差异也说明 CPU 缓存状态会影响单次计时。

`Q/test_cr12_compact_evidence.py` 的 7 项针对性 CPU 方法全部通过，覆盖部分尾行、部分写入、fsync 失败后边界不前移、poisoned writer 拒绝恢复、重复 seal、错误 attempt、raw 修改、缺样、断裂 static／history 引用、部分 target 与 contact 尾部保留，以及旧 CORE force124 保持 FAIL。另以当前实际 compact runtime 和真实 capture adapter 的 CPU native-port double 验证四样本 hydration：四组 decision／contact／target 全部恢复，readiness 为 false 仍可完整观察，未知或断裂引用不会默认补成功。这里的四样本 fixture 为 CPU 合成端口检查，不是 fresh App 证据。

CPU benchmark 本身有三次检查失败，均在派生目录内保留，没有消耗 App 预算或修改旧输入：

| 保留记录 | 实际失败／判断修正 | 最终处理 |
|---|---|---|
| `historical_60_reconstruction_01_failure.json`；派生目录 `historical_60_compact/` | 脚本将 dtype／shape／device 误读为 packet 顶层字段，实际位于 `packet.descriptor`；另核对真实退出码字段为 `actual_exit_code`。首次工具会话句柄未保留，原 traceback 未取得，这一缺口明确记录 | 按实际 schema 修正 benchmark 字段访问，保留第一次派生产物 |
| `historical_60_reconstruction_02_failure.json`；`historical_60_compact_02/` | benchmark 分别用三元素列表构造范数输入，某些角速度范数末位与原保存值不同，例如 c20 为 0.00023360605299436202 对 0.000233606052994362；完整存储重建和原 reviewer 当时已经通过 | 保留失败记录，继续定位计算顺序，不修改原值 |
| `historical_60_reconstruction_03_failure.json`；`historical_60_compact_03/` | 曾误把 `reviewer.exact` 理解成允许数值容差；它实际为精确比较，因此仍失败 | 回到原源码：先构建六元素 float64 twist，再切片求范数；恢复直接 equality 检查 |

最终 `_04` 采用原 runtime／reviewer 相同的六元素数组构造顺序，120 个速度范数最大差为 0，完整 readiness 统计精确相等，没有添加容差、平滑或四舍五入。上述第二次失败记录里的中间修复表述不能作为最终数值合同；第三次记录和最终 PASS 明确纠正了它。


## 任务私有关闭修复的依据与作用范围

核对当前installed `omni/physxdemos/utils/__init__.py` 的`AsyncDemoBase.on_shutdown`：先释放timeline、physics update和simulation event订阅，再恢复`omni.physx.tensors`至构造时保存的enabled状态，置空`_tensor_api`；最后一条调用仅将`omni.physx.fabric`恢复至`_fabric_was_enabled`。该Fabric调用之后没有额外资源清理。这是恢复Demo原App状态的分支，不是本次单场景立即退出所需的资源释放。

新`IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF`只在本profile、真实STOPPED、target gate已关闭、owner／control lock已释放且Fabric仍off时使用。保留原STOPPED callback清理、view与全部上述订阅释放、tensor状态恢复及API引用释放；仅不执行最后的Fabric恢复。运行期间Fabric配置、物理观察位置和模型参数不变，不改installed或真实user.config。旧profile继续调用原方法。

新结果明确记录`original_on_shutdown_called=false`、`source_on_shutdown_returned=NOT_CALLED_PRIVATE_EXIT`、`fabric_restore=NOT_RUN_BY_IMMEDIATE_EXIT_CONTRACT`，没有伪造原方法完整返回。fresh实际tensor恢复返回且有效状态匹配，私有cleanup返回。该依据支持本轮修复，但不能单凭成功确定旧失败必然由Fabric恢复造成。

停止与错误接线也做了窄修复：停止意图和采样／命令闩在最后事实保存前形成；实际停止Event仍由原串行owner durable exit和释放后交付。writer仍同步write／flush／fsync；前缀hash随新写入增量维护，无后台队列，无callback全文件重读。写入／计时／seal失败留下EVIDENCE_SEAL_INCOMPLETE并继续真实停止与cleanup；严格监督拒绝把不完整证据判为PASS。必要cleanup不依赖seal已成功，避免日志失败反过来阻塞收口。

外部监督只在owned cleanup及持有句柄的退出事实取得后开始完整重建。新增profile若应急收口后仍有owned残留／STILL_ACTIVE／退出未确认，保存真实失败与身份、跳过重型后处理；旧角色分类及5秒关闭应急预留不变。本次重型后处理起点残留为空，用时2.156s，单列于32.672s所属树时间之外；这是退出后CPU工作，没有隐瞒存活目标。

## fresh四样本实际调用与计时

启动前的[覆盖说明](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/source_admission_and_coverage.json)已冻结：完整60样本历史增长由CPU重放覆盖；native侧只有固定的一组scene／view／body／contact对象，writer同步确认，无累计待写队列，未识别到必须用60个真实样本验证的native分配／释放规模依赖。因此选择4样本，没有将历史packet注入本次runtime，没有重复筛选readiness。

下表时间相对最早停止意图`monotonic_seconds=130248.375`，全部PID16584；callback线程TID24032，主线程TID23784。0.000s表示成对标记落在同一个时钟读数内，不能证明实际耗时为零。summary内部另用perf_counter计时；不跨不同时钟源直接相减。

| 实际调用 | native TID | 进入（s） | 返回（s） | 配对区间（s） |
|---|---:|---:|---:|---:|
| 最后样本 raw 保存 | 24032 | 0.000 | 0.015 | 0.015 |
| 紧凑 seal（含 probe 保存） | 24032 | 0.015 | 0.046 | 0.031 |
| probe_result atomic 保存 | 24032 | 0.046 | 0.046 | 0.000 |
| timeline.stop | 23784 | 0.156 | 0.156 | 0.000 |
| 原 STOPPED cleanup | 23784 | 0.203 | 0.203 | 0.000 |
| 关闭汇总 | 23784 | 0.250 | 0.265 | 0.015 |
| 任务私有 on_shutdown | 23784 | 0.281 | 0.312 | 0.031 |
| view／订阅释放 | 23784 | 0.281 | 0.281 | 0.000 |
| tensor 原状态恢复 | 23784 | 0.281 | 0.312 | 0.031 |
| app.close | 23784 | 0.343 | UNKNOWN | UNKNOWN |

主线程在+0.078s观察停止Event时`owner_active=false`；原STOPPED cleanup在+0.203s完成，另一个STOPPED观察回调也在该时刻记录。Fabric恢复分支在+0.312s明确记为未执行。app.close进入+0.343s；没有Python返回标记，后续时钟UNKNOWN，独立外部句柄确认实际退出0。运行侧result因此仍保留`PROBE_FINISHED_PENDING_CLOSEOUT`、`output_complete=false`和`app_close_returned=NOT_OBSERVED`的调用前快照；外部关闭结论来自持有句柄的退出事实，不把这份快照改写成Python尾部已执行。

raw事件顺序还保留四对owner entry／exit、1次合法串行线程迁移、零rejection；最终owner为空、lock未持有、pending callback／cleanup均0。callback持owner期间只做当前事实持久化和有界seal，不等待STOPPED；主线程未持writer锁等待callback，也没有重新打开native view补字段。seal／summary是纯数据投影，native读数来自原合法观察点。

本次3次compact summary构建均返回，完整历史summary构建0次，perf_counter合计0.026731400s。全运行包括启动阶段的result保存31次，全部返回，记录区间合计0.235s；保存函数本身不生成summary。关闭汇总只生成1次并复用，probe保存1次。旧真实运行总生成次数未插桩，仍UNKNOWN，不能虚构一个旧新次数比。

本次result447,250B、probe_result140,912B，均小于1MiB；raw1,329,275B。seal绑定序号1…289、字节前缀1,172,265B，SHA-256 `3ce1e78783ee24bccdb9afadd36404b3a9f8fa5943bdd2ad28c29780480fc0d4`。之后seal本身／owner exit／drain／cleanup等追加157,010B，最终序号296；最终raw SHA-256 `33cd18b5a3e09e1ca0ce57ec3d31e551cef43c83177466f080b58077d88474a9`。两个边界分别验证，不把前缀hash冒充final hash。这些fresh四样本大小仅描述本次产物，不用来计算旧60样本优化倍率。

fresh native getter各4次成功，48项与pre-PLAY composed source精确匹配；四个完整样本clock为completed1…4，最后时间0.03333333507180214s。硬保护、几何、mount、禁止接触对、原native／owner身份检查全部通过；sample identity和controller各1种。线速度在c3／c4达到原门，角速度四次均未达到，readiness0/4；这一结果不妨碍本轮关闭工程判定，也不授权q_ref冻结或运动。

| 冻结预算／禁止端口 | 实际 |
|---|---|
| 独立App≤3／树累计≤2700s | 1 App，32.672s；没有免费health／warmup App |
| constructor≤180s | 12.265s |
| stopped Stage≤120 updates／120s | 11 updates／12.281s |
| PLAY≤60 updates／30s | 5 updates／1.000s；PLAY generation=1 |
| init≤4、measurement=0、drain≤4、total≤8 | 4／0／1／5；started=completed=5，pending0 |
| 每树≤900s；closing≤60s | 32.672s；从最早intent到所属全部退出4.250s |
| 关闭强制预留 | 原5s保持；未使用强杀 |
| Lab reset／显式simulate-fetch-render | 0／0 |
| q_ref、joint/carrier target、commit、root/joint-state、外力写入 | 全部0；motion／hold NOT_RUN |

outer updates与physics分别记账；停止drain没有补采样。未出现native错误、首错、secondary failure或记录失败。所有16项生产completion gate通过，独立离线分析重算相同事实且九份本次原始输入hash前后一致。

## 外部退出、修复记录与未覆盖项

| 角色 | 身份数 | actual exit0 | force请求／实际强杀 | 结论 |
|---|---:|---:|---:|---|
| CORE | 9 | 9 | 0／0 | 核心及控制链自然退出 |
| AUXILIARY | 30 | 30 | 0／0 | 辅助自然退出，无需回收 |
| UNKNOWN | 2 | 2 | 0／0 | 保留原UNKNOWN角色，正常退出 |
| 全部 | 41 | 41 | 0／0 | owned remainder0 |

target PID16584、Conda PID1744的creation-time及所有身份详列于[独立分析](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/analysis_01.json)和原[角色日志](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/attempt_01/process_roles.jsonl)，均匹配持有句柄的实际退出记录。supervisor exit0。没有改变任何角色来凑通过；旧三个强制退出CORE保持FAIL。窗口观察等原生日志保留在同次attempt，未另建诊断App。

本轮只有attempt_01一次实际App；第一次fresh即完成所需工程覆盖，因此没有理由使用其余2槽。CPU中的fixture缺字段、初始新模块尚未完成导入、benchmark三次字段／范数构造检查失败均已修正并保留记录；另补充持久化失败仍收口、STOPPED原cleanup计时、owned残留跳过重型分析的针对性反例。正式冻结合并CPU为45方法／67子例PASS，源码前后hash稳定，AST／py_compile与直接导入通过；没有引入CUDA／PhysX／App。所有实际修复和检查集中在一个[repair journal](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/repair_journal.jsonl)。

本次恢复只证明当前4样本同场景关闭链按实际生命周期完成。旧18.359s未被精确拆分；不能把新0.343s与旧60样本差值视为全部优化收益，也不能宣称已找到所有旧关闭失败的唯一原因。60步实态耦合关闭未复测，step-0实际状态与持续readiness资格、初始非零角速度的唯一物理原因仍未建立。本轮不改PD、drive/state、gravity、mass/inertia、mount、collision、solver、频率、门限、MRTA／authority／reward／checkpoint。

## 运行命令与文件保护

从`E:/Project/IsaacLab_HARL`运行，固定Python `C:/isaacenvs/isaac45_harl/python.exe`。以下是本轮实际命令；输出采用独占创建，不能为重跑删除已有证据。再次启动任何App均须在新的明确授权范围内判断，本报告不授予重跑。

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261019_cr12_compact_closeout/repro/reconstruct_historical_60.py'
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261019_cr12_compact_closeout/repro/verify_historical_source_binding.py'
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261019_cr12_compact_closeout/repro/run_cpu.py' 01
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261019_cr12_compact_closeout/repro/admission_review.py' 01
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261019_cr12_compact_closeout/repro/prepare_compact.py' --attempt 1 --reason 'logs/scan_assignment/20261019_cr12_compact_closeout/repro/attempt_01_reason.json' --cpu 'logs/scan_assignment/20261019_cr12_compact_closeout/repro/cpu_compact_01.json'
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -u -X utf8 -B 'scripts/environments/supervise_cr12_compact_closeout.py' --attempt 1
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261019_cr12_compact_closeout/repro/analyze_native_closeout.py'
```

新增实现位于`E/_cr12_compact_evidence.py`、`E/_cr12_compact_closeout_contract.py`、`E/_cr12_compact_closeout_runtime.py`、`E/_cr12_compact_closeout_io.py`、`E/_cr12_compact_closeout_supervision.py`、`E/run_cr12_compact_closeout.py`及`E/supervise_cr12_compact_closeout.py`；新增四份定向CPU测试。7份直接既有源码只作显式opt-in接线和严格转换／关闭适配，原物理控制与观察实现保持。105份runtime输入已冻结快照；22份installed、30份资产、18份直接历史证据、97份前轮源码快照及真实user.config的hash／size／mtime已受保护。TASK_PROGRESS只插入本轮摘要，旧60步条目以下逐字节保留；REPORT_INDEX只更新本主题当前入口。

最终定向[保护核对](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/final_integrity.json)核验基线、原始证据、源码快照、账本绑定、PID＋creation-time无残留及新文档链接。HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`及index保持，未stage／commit，未清理旧证据。`logs/`证据受现有忽略规则影响，仅在本机本工作区可取；没有生成外部交付包，不能假定新checkout自动包含这些材料。

## 辅助证据对应表

| 核验内容 | 入口 |
|---|---|
| 任务前保护与字节原件 | [baseline.json](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/baseline.json)；[before/](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/before) |
| 同一旧60样本精确重建／大小／CPU计时 | [historical_60_reconstruction.json](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/historical_60_reconstruction.json)；[历史派生目录](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/historical_60_compact_04) |
| 实际生产代码稳定绑定与重执行 | [historical_60_source_binding.json](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/historical_60_source_binding.json) |
| 合并CPU与45项／67子例 | [cpu_compact_01.json](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/cpu_compact_01.json)；[测试输出](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/cpu_compact_01.txt) |
| 启动前覆盖、输入及实际命令 | [coverage](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/source_admission_and_coverage.json)；[preflight](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/attempt_01/preflight.json)；[command](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/attempt_01/command.json)；[runtime快照](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/runtime_sources/attempt_01) |
| fresh原始样本与小型结果 | [probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/attempt_01/probe_trace.jsonl)；[probe_result.json](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/attempt_01/probe_result.json)；[result.json](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/attempt_01/result.json) |
| 实际进入／返回及外部退出 | [entry_trace.jsonl](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/attempt_01/entry_trace.jsonl)；[supervisor_result.json](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/attempt_01/supervisor_result.json)；[process_roles.jsonl](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/attempt_01/process_roles.jsonl)；[force_events.jsonl](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/attempt_01/force_events.jsonl) |
| 当前raw独立重算、计时和哈希 | [analysis_01.json](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/analysis_01.json)；[analyze_native_closeout.py](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/analyze_native_closeout.py) |
| 唯一新预算与修复历史 | [app_ledger.jsonl](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/app_ledger.jsonl)；[repair_journal.jsonl](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/repair_journal.jsonl) |
| 收尾保护 | [final_integrity.json](../../../../../../../../logs/scan_assignment/20261019_cr12_compact_closeout/repro/final_integrity.json) |

本轮在所需工程验证完成后停止，结果等待GPT／用户审阅；不自动进入运动、hold、NAV/PARK、扫描或学习。
