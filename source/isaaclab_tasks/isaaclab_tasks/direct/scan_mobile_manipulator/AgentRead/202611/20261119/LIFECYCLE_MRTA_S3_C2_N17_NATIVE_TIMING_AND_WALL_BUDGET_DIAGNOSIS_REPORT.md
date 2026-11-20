# S3-C2-N17：Native 主要耗时离线诊断与墙钟额度来源核对

日期：2026-11-19（Asia/Shanghai）。工作目录：`E:\Project\IsaacLab_HARL`。状态：离线诊断完成，停止等待 GPT 审阅；本轮不实施生产修复或补测。

## 1. 判断与优先方向

**A．Native 直接证据：慢的是持续多步推进，不只是最后一个边界。** Physics 3–2415 的 2413 个完整业务边界用时 **7284.781秒**，其中 **6139.456秒（84.278%）**集中在 `source_record_returned_at_s → control_interval_record_started_at_s`。这是状态检查、当前几何、receipt、反馈及其记录等共同组成的区间，现有记录不能进一步分摊到具体函数。两机定位/r2运输占活动任务额度约60.55%，平均3.261秒/边界；三机运输也已需2.705秒/边界。两者差约20.6%，主要阶段内未见首尾均值持续上升的证据。

**B．源码与指定输入的离线 CPU 证据：存在值得最小修正的相同输入重复构造。** 高频诊断和身份检查反复调用 `scenario_from_identity`，从同一冻结身份重新构造N50场景；其中每次又进入 `resolve_virtual_mount`，解析Scanner visual OBJ的70498个顶点。预热后的单次场景重建约0.132–0.146秒，profile中约88%的累计时间落在该mount解析调用内。已追到普通运输每边界至少9次、双臂阶段至少11次相同场景重建的静态路径。**这些是静态频率和离线CPU耗时，不是Native函数占比。** 实际状态团队几何3个样本约0.044–0.051秒，尚不足以把Native数秒组合区间直接归为几何。

**C．未解释部分：** Native中各函数的独立耗时、剩余记录/序列化开销、SDK或线程等待、GUI/GPU同步、当时CPU/GPU/内存压力均没有足够测量。不能宣称已经找到唯一根因。

**一个主要后续方向：对同一run内已验证的冻结scenario/mount构造结果做最小复用。** 复用不可变解释结果，保留每次身份对应和当前状态检查，避免在热路径重复读CSV/OBJ、计算50个目标；不删除actual、预测mid/end、peer、receipt等有效检查。先以相同保存输入确认结果和身份语义不变，并比较有限CPU调用，再在另行授权的短Native观测中核对组合区间是否下降。不是本轮实施项，不增加新准入门槛或硬性能阈值。预算适配是已确认的独立问题，见第7节；目前不优先靠增大watchdog或迁移服务器掩盖这项重复工作。

## 2. 数据读取、覆盖和保留

只读核对适用AGENTS、最新导航、[N16主报告](LIFECYCLE_MRTA_S3_C2_N16_CONTROLLED_FIRST_REQUESTS_NATIVE_RETEST_REPORT.md)及N15预算相关段落，使用N16的command、preflight、probe/entry/supervisor结果、n16_evidence、handoff/closeout局部引用和已有reviewer cache。未重新运行raw reviewer、完整几何/数值轨迹审阅或N15长递推。

路径缩写：`N16=logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests`，`A=N16/attempt_01`；`G=logs/scan_assignment/20261119_s3_c2_n17_native_timing`，`D=G/repro`，均相对仓库根。这些logs辅助材料受原忽略规则影响，仅本机存在；新checkout不会自动取得。

现有紧凑缓存不足以计算全阶段分位数，因此本轮按授权对 `A/probe_trace.jsonl` 做了**一次**顺序只读readline流式扫描：字节区间 `[0,2379690822)`、474721行，先按事件头筛选，仅JSON解码17026个选中行；保存16923条紧凑事件和103个定点引用，不保留顶点数组，不重建业务/几何语义。提取耗时4.613秒，产物 `G/timing_extract.json` 9105757字节。之后所有阶段统计只读该提取结果。

顺序读取同时得到原raw SHA256：`c6892c541217108913da80216f12162fc08d0eba8a285f9c6611da6fa229292b`，与N16已有cache一致。另有CPU包装器的**15次精确行区间读取**：context两次、sample十二次、slot source一次，包含一次失败的离线包装器准备；每次seek既有byte ref，不再扫描全文。原N16 `decode_passes=1/raw_decodes=1`是其原reviewer账目，本轮新提取单列，未改写旧字段。 **读取偏差披露：交付保留检查初版把存在但为null的SHA字段当成有效基线，对大raw额外做了1次完整纯字节哈希读取，随后与None比较而断言失败。没有第二次JSON解析或review；已修正为仅比较非空SHA，不再重复大文件读取。故本轮全文读取实际共2次（1次授权流式提取＋1次误触发hash-only），另有上述15次局部行读取。额外读取无诊断收益，是本轮检查脚本疏漏。**

覆盖2416条callback release与对应wait/budget、路线完成/接管事件；完整业务2413条，初始化2条，尾部不完整1条。第5节CPU只覆盖3个普通几何输入和3种身份函数，不冒充整场函数profile。未复制原raw或重复大型context快照。

## 3. 时间字段与比较口径

|字段/来源|时钟、进程、实际含义|可以怎样比较|
|---|---|---|
|callback `timing.*_at_s`、wait/budget中的秒值|Native Python PID26420，`python.time.monotonic.system_wide`；在源码对应操作前/后取时，随后写日志|同域秒值直接相减；记录写入顺序不代替取时时刻|
|`source_capture_completed_at_s`|team capture及其内部工作返回后的时刻|entry到此包括capture内部检查/记录等，不能叫纯getter耗时|
|source/interval `*_record_started/returned_at_s`|对应emit/journal操作前后|覆盖该次记录，不覆盖同一callback内其他全部日志|
|`owner_released_at_s`|释放owner锁后的取时，release事件稍后落盘|尾部后到release是事实，但不能倒填超时判定时的资格|
|`monotonic_ns`等旧owner字段|部分实际由 `perf_counter_ns()`产生|没有做跨域校准，本轮不与上述monotonic秒相减|
|Supervisor行政budget|PID12716，明确同域GetTickCount64，`supervisor_started_s=97465.140`|可将Native同域时刻减此起点；attempt的civil started/ended只作日期参照|
|entry_trace的unix/civil日期|墙上日期时间，同时有monotonic字段|时长优先用同域monotonic，不混用civil差值|
|Physics `clock=[step,time]`|仿真时钟，dt约0.008333333768秒|仅定位同步状态，不当墙钟；不相加三个robot local step|
|本轮CPU微基准|独立离线Python进程的 `perf_counter` / cProfile|仅本轮同次CPU调用之间比较；不与Native绝对时刻相减|

N16行政记录明确实现为GetTickCount64；本轮相同解释器查询其resolution=0.015625秒。因此单项记录/退出显示0或0.015–0.016秒不等于真实无开销，毫秒表格不是微秒精度承诺。`m2_main_service_enter/done`、route/arm事件在所用字段中没有独立操作墙钟，不能凭journal距离宣称它们分别耗时多少。

时间边界源码：[_cr12_multi_robot_runtime.py:136](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)（第 136 行起）、callback第717行起，[_cr12_sequential_legacy_runtime.py:288](../../../../../../../../scripts/environments/_cr12_sequential_legacy_runtime.py)（第 288 行起）、[_cr12_multi_robot_handoff.py:155](../../../../../../../../scripts/environments/_cr12_multi_robot_handoff.py)（第 155 行起）。

## 4. 共同时间轴和阶段统计

分段依据实际 `m2_route_complete`：r1/Physics905、r0/940；实际 `m2_arm_started`：r1/1025、r0/1060。接管发生在该边界后续main service，因此以**下一callback进入时**区分新阶段，避免用local计数强行同步。相邻完整阶段从first entry到next stage entry，包含该阶段末边界后的main service/更新间隙。最后2416只到实际late owner release。

|阶段（callback进入时状态）|Physics / n|monotonic起→止（s）|墙钟（s）|s/边界|边界/s|相邻entry间隔 median / P95 / max（s）|
|---|---|---|---:|---:|---:|---|
|初始化边界|1–2 / 2|97491.734→97513.140|21.406|10.703|0.0934|10.703 / 11.083 / 11.125|
|三机运输|3–905 / 903|97513.140→99955.765|2442.625|2.705|0.3697|2.609 / 3.062 / 3.343|
|r1观察，r0/r2运输|906–940 / 35|99955.765→100050.328|94.563|2.702|0.3701|2.563 / 3.047 / 3.078|
|r0/r1观察，r2运输|941–1025 / 85|100050.328→100276.968|226.640|2.666|0.3750|2.531 / 3.022 / 3.203|
|r1定位，r0观察，r2运输|1026–1060 / 35|100276.968→100379.281|102.313|2.923|0.3421|2.781 / 3.291 / 3.360|
|r0/r1定位，r2运输|1061–2415 / 1355|100379.281→104797.921|4418.640|3.261|0.3067|3.125 / 3.625 / 3.938|
|不完整尾边界|2416–2416 / 1|104797.921→104801.125|3.204|3.204|0.3121|—，没有下一entry|

除初始化2条与最后不完整1条外，n就是该段完整callback及业务interval数，共2413。末尾1条的3.204秒是entry→release，不是完整业务吞吐量；0.3121仅为该区间长度的倒数，不作为稳定推进速度。其超时发生在release前0.282秒，详见第7节。表中各段时间窗不重叠，但初始化窗口跨越请求建立，不能把21.406秒全部当作请求前开销。

全段逐步分位数来自每条相邻entry差，numpy线性插值；非定点抽样。初始化n=2、过渡n=35不支持稳定性能归因。完整业务窗口3–2415墙钟7284.781秒，业务物理时间约20.108秒；0.3067–0.3750边界/墙钟秒是运行推进速度，不是Physics设定频率。

|阶段|首/尾四分之一各n|callback均值首→尾（s）|source返回→release均值；median / P95 / max（s）|
|---|---:|---|---|
|三机运输|225|2.683→2.656|2.431；2.297 / 2.750 / 2.906|
|r1观察，r0/r2运输|8|2.848→2.526|2.423；2.297 / 2.781 / 2.813|
|r0/r1观察，r2运输|21|2.731→2.602|2.392；2.265 / 2.700 / 2.844|
|r1定位，r0观察，r2运输|8|2.897→2.772|2.645；2.516 / 3.021 / 3.047|
|r0/r1定位，r2运输|338|3.232→3.221|2.983；2.829 / 3.344 / 3.625|

首尾四分之一使用同段callback entry→release均值，n向下取整；中间部分仍保留在全段统计。三机运输2.683→2.656秒，双臂3.232→3.221秒，没有支持“越跑越慢”的明显首尾均值上升；不排除段内波动或未采集资源变化。短过渡均值不用于建立性能模型。尾边界source返回→release **2.969秒**，双臂阶段完整1355条均值2.983秒、P95为3.344秒，说明类似数秒区间持续存在，尾部不是唯一证据。

### 4.1 请求前、活动执行、停止和审阅分开

|范围|同域端点或原结果口径|耗时s|解释|
|---|---|---:|---|
|Supervisor起点→App constructor begin|相对elapsed 0→3.656|3.656|请求前准备|
|constructor begin→ready|elapsed3.656→14.985|11.329|App初始化，非任务执行|
|ready→PLAY|elapsed14.985→26.500|11.515|场景/PLAY前准备组合|
|PLAY→三请求建立|97491.640→97502.828|11.188|初始化、业务请求前；三请求同一计时起点|
|请求建立→Physics3 entry|97502.828→97513.140|10.312|已消耗活动额度；路线准备/初始命令等组合，非运输步本身|
|Physics3 entry→Physics2416 entry|97513.140→104797.921|7284.781|2413个完整业务边界及间隙|
|Physics2416 entry→超时decision|104797.921→104800.843|2.922|最后不完整边界；deadline本身104800.828|
|超时/stop request→owned进程结束|Supervisor elapsed7335.703→7350.438|14.735|停止/关闭；包含后到release，不能再加3.204秒|
|进程结束后的Supervisor postprocess|原postprocess字段|2290.547|包含独立审阅2286.250秒，约38.1分钟；不在活动deadline内|

活动请求建立至decision合计7298.015秒，额外0.015秒是判定采样越过期限。全owned attempt 7350.438秒。实际civil起止17:25:20.518→19:27:51.181，postprocess在其后，不能将约38分钟审阅列为导致Native请求超时的原因。App.close begin发生在elapsed7347.141；returned未观察，保留关闭结论，不以关闭时长倒推运行阶段瓶颈。

### 4.2 主要处理区间

以下分母仅为完整业务窗口7284.781秒，**不是全App生命周期**。callback相互不重叠已核对；拆分项互斥。post-source和wait都不另加入总和。

|互斥区间|累计s|完整前缀墙钟占比|边界均值s|
|---|---:|---:|---:|
|callback entry→source capture完成|537.688|7.381%|0.222830|
|source记录开始→返回|22.062|0.303%|0.009143|
|source记录返回→业务interval记录开始（组合区间）|6139.456|84.278%|2.544325|
|业务interval记录开始→返回|1.827|0.025%|0.000757|
|interval记录返回→dispatch body返回|472.773|6.490%|0.195927|
|body返回→durable exit开始|0.078|0.001%|0.000032|
|durable exit开始→owner release|2.975|0.041%|0.001233|
|callback外间隙（含main service/下一次更新等待等）|107.907|1.481%|—|
|capture完成→source记录开始的余隙|0.015|<0.001%|—|

所有callback共7176.874秒（98.519%）。嵌套的source返回→owner release共6617.109秒（90.835%），其中大部分发生在业务interval记录前。source返回→interval开始的全2413条均值2.544秒、median2.531、P95 3.000、max3.266；三机运输均值2.294，双臂均值2.737秒。

Native明确支持“**耗时集中在source返回后的组合区间，尚无法区分其中具体函数**”。该区间依次包括sample记录、每机器人 `_source_checks`、actual团队几何、active receipt、session反馈/Camera状态处理及业务前段；它既有计算也有日志与端口调用。不能直接命名为几何、日志、渲染或SDK耗时。业务interval之后到body返回的472.773秒包含后续dispatch/proposal/prediction/mixed geometry及写入/回读等工作，尚无逐项计时；需要main service的边界会将部分工作放在callback之外，不能把此项当成所有控制工作总耗时。

## 5. 定向源码与少量CPU计时

### 5.1 实际状态几何：局部测量未解释数秒差额

使用N16实际Physics100、1100、2350的三机 `mounted_native_sample`及原 `m2_native_context`，恢复numpy位姿类型，以正式模型、原configuration/geometry/frames构造纯CPU上下文。对应冻结的源码/资产289项哈希核对通过；不获取新Native状态。调用 `[_cr12_multi_robot_scene.py:164](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py)（第 164 行起）` 的 `validate_team_candidates(context,samples,phases=...,q_commands=None,carrier_poses=None)`，即actual调用形态。

|实际Physics输入|首次调用s|其后3次s|分支及结果|
|---|---:|---|---|
|100，三机PASSIVE|0.063343|0.051056 / 0.047291 / 0.044714|全部PASS，refinement records=0|
|1100，r0/r1 ARM_POSITIONING、r2 PASSIVE|0.045521|0.046004 / 0.045305 / 0.044170|全部PASS，refinement records=0|
|2350，同上|0.044468|0.045571 / 0.045334 / 0.044807|全部PASS，refinement records=0|

每输入另一次cProfile调用，与计时值分开；共享上下文cache沿用，所以只有第一个输入的首次调用可称cold context。计时排除导入、外部JSON解码、模型建立与hash核对，包含函数内部缓存/文件I/O。普通分支下9次local检查（每机actual/FK-mid/FK-end）、27次跨robot配置组合；profile两类累计约0.028/0.032秒，带profile的整次约0.066秒。它们不是Native直接计时，也未覆盖所有预测/细化输入。

初次离线包装器漏了body pose的list→numpy恢复，在cross geometry处失败，没有产生可用计时；只修正D中的包装器后完成上述3输入，没有生产修复或Native重试。重复行读取已计入第2节。actual与FK-mid/end即便本次未传新q，也可能分别来自Native pose和模型FK，不能据此自动删掉状态检查。

### 5.2 冻结场景重建：高频相同输入路径

调用链：[_cr12_shared_task_scenario.py:269](../../../../../../../../scripts/environments/_cr12_shared_task_scenario.py)（第 269 行起） `scenario_from_identity` → LayoutB `load_scenario` / `__post_init__`（第40行）→读取CSV/验证场景→[_cr12_scan_task_input.py:167](../../../../../../../../scripts/environments/_cr12_scan_task_input.py)（第 167 行起）转换50个视点→[_cr12_camera_mount.py:99](../../../../../../../../scripts/environments/_cr12_camera_mount.py)（第 99 行起） `resolve_scenario_mount` →第116行 `resolve_virtual_mount`。当前路径先解析virtual mount，再应用已有central Camera配置；每次读取/解析Scanner visual OBJ并处理70498个顶点。当前无对这条完整不可变构造链的复用。

输入为N16 `repro/initial_native_inputs.json` 的真实scenario身份与r2冻结plan元数据，以及Physics100/r2 `m2_slot_source.acceleration_scope`（精确byte引用及行SHA保存在CPU结果）。没有构造新任务或换原CSV语义。

|函数|首次调用s|其后3次s|独立profile结果|
|---|---:|---|---|
|`scenario_from_identity(identity)`|0.358937|0.144512 / 0.132153 / 0.145881|total0.193238；resolve_virtual_mount0.170476|
|`validate_plan_execution_identity(r2_plan)`|0.146363|0.139225 / 0.143034 / 0.143569|total0.196617；resolve_virtual_mount0.173377|
|`phase_for_row(scope.row,scope.profile,phase_context=scope)`|0.145697|0.128757 / 0.143749 / 0.144113|total0.200744；resolve_virtual_mount0.177456|

每函数首次+3次预热后测量，另1次cProfile；结果身份相符/phase=MOVE。外部模块导入与外部输入解码不计时，首次内部lazy import包含在首次调用；CSV/JSON/OBJ读入、hash、目标转换及校验在计时内。没有清系统文件缓存，故“预热后”仍含文件读取但可能受OS cache影响；没有monkeypatch、cache加速原实现或禁用检查。profile的父子累计耗时重叠，不相加。

### 5.3 频率证据及可复用边界

|同一普通边界的已追踪调用|每机器人scenario重建次数（静态）|依据与输入|
|---|---:|---|
|writer `check_next` → `_check_base_motion_limits` → `evaluate_acceleration` → `phase_for_row`|1|runtime第661行、mobile_native第453行、acceleration contract第222/80行；当次scope携带同一actual_scene|
|`validate_slot_source` → `pair_metrics` → 同一phase诊断|1|multi_robot_control第36/55行、identifiable_translation_contract第358行；同一前后状态，但此处只指出冻结scene解释重复|
|ROUTE/OBSERVE的 `_response_metrics` → `validate_plan_execution_identity`|1|task_station_planar_contract第800/830/645行，冻结plan的scenario身份|
|ARM的 `_complete_source_receipt` → `_multi_robot_receipt_metrics`|2|arm_positioning_contract第73行phase解码和第82行再次scene解码；同一receipt actual_scene|

由以上路径：普通三机运输至少3×(1+1+1)=**9次/边界**；双臂加r2运输至少2×(1+1+2)+(1+1+1)=**11次/边界**。这是正常已admission/有previous状态的静态下界，不覆盖初始化、失败短路或其他消费者，不是Native调用计数器实测。raw中7242条acceleration_interval、2413条m2_interval及2745条arm_feedback支持这些路径高频出现，但事件数不等于scene重建总次数；不拿CPU单次×次数当Native实测秒数或占比。

因此可优化对象是**同一冻结身份和资产的解释/派生结果**；当前机器人q、dq、pose、接触、命令、receipt、目标回读及actual/预测不同状态依然要检查。建议复用时明确run作用域与现有identity对应，避免跨场景/资产变更复用过期结果；不要求新门控，不改变检查标准，不把“冻结结果复用”改成“跳过身份验证”。

## 6. 具体未知项与最小补充观测

尚无法区分：①Native中重复场景/网格解析的实际成本，②同一区间sample/诊断/receipt序列化和持久化成本，③source/target端口与线程调度或设备同步等待。普通CPU几何结果较短只降低了“它独自解释全部秒级开销”的支持度，不能排除Native环境下耗时变化或未覆盖分支。

后续若授权最小修正，可在其短观察中使用少量**非阻断、无新停止阈值**的聚合计时：分别围住 `_source_ref`、每robot `_source_checks`、actual `_common_geometry`、`_complete_source_receipt`、`s.adapter.observe_arm`，并在其中累计 `scenario_from_identity/resolve_virtual_mount` 的调用次数和inclusive时间；保留原source→interval总时间作对账。计时父子嵌套单列，批量/低频输出，避免每次调用新增重日志。若父子计时仍不能解释差额，再对已有emit/journal和SDK端口边界做定点拆分；无需先建全面profile平台。

先观察普通运输少量完整边界即可直接区分重复解析与其他组合成本；不为收集双臂数据强制长跑到Physics1061。若原短窗口自然覆盖其他阶段则附列，无须制造状态。配合低频进程CPU time/线程占用、磁盘写量/延迟、内存及GPU利用率，区分计算忙、I/O或等待。这是下一步可选观测设计，本轮未插桩、未Native运行，也不是后续启动的新前置条件。

服务器判断：解析文本/变换等CPU候选可能受更快单核、避免重复处理、文件缓存改善影响；仅增加GPU或RAM不保证解决。没有N16资源占用曲线，不能认定CPU/GPU/RAM/VRAM耗尽；未采集当前空载资源来反推N16。`--device cpu`、GUI存在、2.38GB日志均不足以直接支持迁移服务器。目前无直接迁移依据，不选配置、不部署或连接服务器。

## 7. 7298秒来源、活动域与外层额度

### 7.1 实际生效链

1. [_cr12_shared_task_scenario.py:43](../../../../../../../../scripts/environments/_cr12_shared_task_scenario.py)（第 43 行起） 的speed-margin基础合同：business14100步，每条任务5000秒，PLAY12500秒，owned/cumulative13000秒。
2. [_cr12_demo_spec.py:12](../../../../../../../../scripts/environments/_cr12_demo_spec.py)（第 12 行起） 旧M2/N4 integrated demo固定定位3120步，相对960步增加2160；按单机器人最多3请求增加6480步，business20580。第18行 `execution_budget` 采用无量纲ratio=20580/14100=1.459574468。**task wall=ceil(5000×ratio)=7298秒**；PLAY=ceil(12500×ratio)=18245秒；owned/cumulative=ceil(13000×ratio)=18975秒。这不是从H/120直接得到的秒数，也不是ms/s误用。
3. [_cr12_layout_b_scenario.py:121](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py)（第 121 行起） 先取得上述基础profile合同；controlled版本调用 [_cr12_reselected_control.py:124](../../../../../../../../scripts/environments/_cr12_reselected_control.py)（第 124 行起）。后者copy旧base并更新reference/positioning、route、Horizon/Collector/source/getter等数量上限，明确 `wall_wait_and_closeout_budgets='UNCHANGED'`，**没有更新task_execution_seconds或外层wall键**。
4. [_cr12_layout_b_profile.py:1](../../../../../../../../scripts/environments/_cr12_layout_b_profile.py)（第 1 行起） 从integrated base复制LIMITS；只覆写新数量值，通过 `__getattr__` 继续取base的 `TASK_EXECUTION_SECONDS`。[_cr12_integrated_demo_profile.py:36](../../../../../../../../scripts/environments/_cr12_integrated_demo_profile.py)（第 36 行起） 令其等于旧_B task列表，LIMITS同时保留task0/1/2_execution_s。因而实际runtime读取的仍是(7298,7298,7298)，不只是某个未用JSON常量。
5. [_cr12_multi_robot_runtime.py:775](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)（第 775 行起） `_new_binding`设置 `request_started=self._now()`；第1059行 `_check_task_wall`按当前请求ordinal读取TASK_EXECUTION_SECONDS。第274行 `normal_wait_budget`委托 [_cr12_failure_closeout_contract.py:114](../../../../../../../../scripts/environments/_cr12_failure_closeout_contract.py)（第 114 行起） `active_owner_wait_budget`，对每个有binding的slot计算started+limit，并与PLAY、当前watchdog及当前有效Camera/tail scopes取最小剩余。

N15主报告第115行明确wall/watchdog/关闭合同不变。因此这是**有记录的独立工程合同沿用，但现在与新控制工作量未建立派生关联**，不是N16偶发配置丢失。N15新reference cap17254、positioning cap17854、H24708/K2059进入步数预算；它们没有替换7298的旧ratio。N16两条实际reference8555/8567步，而原formula基于固定3120定位步。N15的“replaces legacy fixed20s/26s”元数据描述新步数派生，不能据此认定wall也已重算。

### 7.2 计时范围与最后一次选择

三请求均在97502.828建立，当前ordinal均1，**各自deadline=104800.828**；并行请求不相加、不排队各给7298秒。request_started到binding完成前持续计时，覆盖路线准备、运输/观察、定位、Camera及完成链；运输→定位没有重置wall。

|最后Physics2416相关边界|monotonic秒|含义|
|---|---:|---|
|callback entry|104797.921|当前owner进入|
|wait sampled/began|104797.968|计算活动域剩余|
|source完成/记录返回|104798.156|entry后0.235秒；其后仍有工作|
|ACTIVE_TASK deadline|104800.828|三个slot各剩2.860秒，最小值获选|
|wait decision / first failure|104800.843|deadline后约0.015秒；durable release当时尚未到|
|实际owner release|104801.125|source返回后2.969秒、wait sample后3.157秒|
|原5秒watchdog deadline|104802.968|owner已在此之前释放|
|PLAY deadline|115736.640|sample时还剩10938.672秒|

ACTIVE_TASK=2.86小于watchdog5和PLAY剩余；本次没有有效capture/OFF/tail缩短此最小值。wait与callback重叠，不把它们相加。owner3.157秒内释放仍在原5秒窗口内，所以单独加大5秒watchdog不会消除已到达的7298秒累计deadline。`M2_HANDOFF_NOT_ESTABLISHED`是当前边界durable owner交接等待失败，**不是r0/r1运输到定位接管失败**。两次定位接管已经记录成立；不得改标DIVERGENCE、永久不可达或failed-pair。

### 7.3 后续预算若适配，应改哪里、保障什么

本轮不建议一个未经测量的新秒数。主建议仍是先处理冻结场景重复构造。之后如另行决定适配资源wall，应在显式controlled版本的 `_cr12_reselected_control.execution_budget`形成单一wall派生/配置来源，并让 `LayoutBExecutionContract`同时绑定 `TASK_EXECUTION_SECONDS` 与LIMITS task0/1/2、PLAY/owned/cumulative消费者，不能只改报告、metadata或一份scenario字典而继续由 `__getattr__`回退旧值。

wall保障实验进程与当前请求的有限资源占用，不是论文中的扫描任务时限，也不证明目标永久不可完成。不能仅按Horizon比例保证足够，当前每步壁钟、实际控制长度、并行阶段及Camera/尾段要分开。外层PLAY18245秒、owned/cumulative18975秒仍存在；在最后sample时owned/cumulative尚余11642.172秒，PLAY尚余10938.672秒，所以不是同一时刻马上触发第二个上限，但长期只放宽task wall仍可能撞外层。它们来自同一旧ratio，并未被新H自动适配。

原当前owner watchdog、外层有限wall、原失败停止/监督与关闭机制均可保留；具体额度修订另行审阅。不删除超时、不把本轮均值/分位数转成新停止阈值。不展开关闭系统重构，也不新增关闭链为启动前提。

## 8. 历史结论、交付与必要检查

N16保持：Physics2416；r0/r1最后完整定位feedback1355/1390；D12/Reward/Collector201/201/201；采集/completion/receipt/retire/ACK均0；review `verified=True/complete=False`、`BOUNDED_PROBE_PREFIX`。raw cache的RESOURCE_CLOSEOUT=NOT_ESTABLISHED与Supervisor按原进程证据补入PASS分层保留；PhysicalStop=STOP_UNCONFIRMED、Camera release未执行、App.close返回未观察。无新判断回填N16，无长轨迹重算。

本轮仅新增本报告、D中的离线提取/统计/局部计时/归档检查脚本及G中的紧凑结果；TASK_PROGRESS和REPORT_INDEX只前置N17导航，旧正文保持。baseline记录main/HEAD `c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`、空index、原117条工作树状态；其中116个文件取得启动hash，另一个带空格引号的历史副本只记录原status，未将其冒称完整hash基线。

已执行脚本的完整命令（cwd为仓库根；解释器已核对，所有调用`-B`避免生成pyc）：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_s3_c2_n17_native_timing/repro/extract_timing.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_s3_c2_n17_native_timing/repro/analyze_timing.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_s3_c2_n17_native_timing/repro/bench_geometry.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_s3_c2_n17_native_timing/repro/bench_identity.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_s3_c2_n17_native_timing/repro/write_report.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_s3_c2_n17_native_timing/repro/check_delivery.py
git diff --check
```

extract是已执行一次的记录，`stream_read_started.json`排他占位会拒绝重复运行；CPU结果也用exclusive write，以上不是要求审阅者再执行一遍。bench_geometry一次包装器失败后完成有限计时，其他微基准未扩展为性能平台。必要检查结果见 `G/delivery_checks.json`：本轮脚本AST语法、时序计数/区间和公式一致性、新报告/导航链接、导航历史字节后缀、baseline文件、58项N16文件保留、HEAD/branch/index与git diff --check。修正后的保留检查只对大raw核对size/mtime，沿用提取时已取得的SHA；此前1次误触发hash-only读取见第2节，未再次解析或审阅。其他小N16文件hash比对。本轮无生产变更，因此未跑无关全仓测试。

**App/Kit=0，新Native Physics/getter/Capture=0，生产代码/正式配置/运行预算修改=0，训练/optimizer/checkpoint=0，Git写操作=0；约束净增量=0。** 无安装、渲染后端变更或服务器操作。完成后停止等待GPT审阅，不自动修复或补测。

## 9. 辅助证据对应表

|结论/检查项|位置|关键字段/定位|用途及限制|
|---|---|---|---|
|全段分布与不重叠拆分|[stage_timing.json](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n17_native_timing/stage_timing.json)|stages、complete_business_prefix、first_last_refs、final_boundary/final_wait|Native既有时间戳统计，不是函数profile|
|一次筛选、原始引用|[timing_extract.json](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n17_native_timing/timing_extract.json)；[extract_timing.py](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n17_native_timing/repro/extract_timing.py)|byte_begin/end、sequence；full_raw_reads=1，原raw SHA|不含无关顶点，不复制raw；原文件位于本机A|
|统计口径|[analyze_timing.py](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n17_native_timing/repro/analyze_timing.py)|groups/pairs、quantile、all_callbacks_nonoverlap|只读紧凑结果，无reviewer重放|
|有限实际几何CPU输入与计时|[cpu_geometry_timing.json](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n17_native_timing/cpu_geometry_timing.json)；[bench_geometry.py](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n17_native_timing/repro/bench_geometry.py)|context_ref、sample_refs、step100/1100/2350、profile|普通分支，不能推成Native墙钟份额|
|相同scene重复构造CPU证据|[cpu_identity_timing.json](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n17_native_timing/cpu_identity_timing.json)；[bench_identity.py](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n17_native_timing/repro/bench_identity.py)|真实identity/plan/slot ref、3函数profile|70498次顶点解析，仍非Native独立计时|
|末次期限、进程与事后审阅|[N16 supervisor_result](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/supervisor_result.json)；[entry_trace](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/entry_trace.jsonl)|administrative_budget、elapsed、postprocess；closeout_timing|同域行政时钟及关闭区间，与活动执行分列|
|原审阅缓存|[N16 m2_independent_review](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/m2_independent_review.json)|verified/complete、decode_passes/raw_decodes、分层标签|原样保留；N17不重跑或回填|
|N15步数与wall关系|[N15报告](LIFECYCLE_MRTA_S3_C2_N15_CONTROL_STATION_BUDGET_INTEGRATION_REPORT.md)|第4–5节、wall/watchdog不变；源码第7节逐项链接|CPU步数预算不能冒充Native完成或新wall|
|本轮保留与交付检查|[delivery_checks.json](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n17_native_timing/delivery_checks.json)；[check_delivery.py](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n17_native_timing/repro/check_delivery.py)|old_state、n16_preservation、syntax、links、git_diff_check|只核对本轮产物与既有证据保留，无新准入|
