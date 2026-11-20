# S3-C2-N18：冻结场景与挂载派生结果最小复用及短 Native 验证

日期：2026-11-19（Asia/Shanghai）。cwd：`E:\Project\IsaacLab_HARL`。状态：生产接线、CPU核对、唯一短Native与独立审阅已完成，停止等待GPT审阅。

## 1. 两项分开的结论

**复用正确性与Native前缀成立。** 本轮保留原构造/校验路径，将同一运行、同一完整冻结身份下的静态scenario解释结果复用。11项针对性测试及N16真实输入比较通过；短窗口最终取得Physics122（初始化2、业务120、drain0）、D12/Reward/Collector **10/10/10**，原TIME_LIMIT末槽/历史ACK路径完成，无reset或伪造任务完成。唯一正式独立review `verified=true / complete=true`，范围为 **BOUNDED_PROBE_PREFIX**，首错null。

**重复构造减少，短Probe整体推进速度改善。** Native运行context为1087查询、1086命中、1次静态构造、1次OBJ解析。与N16相同Physics3–121的119个普通运输边界比较，平均entry间隔 **2.709→0.702秒**（本次整体窗口耗时下降74.10%，推进率约3.861倍）；source返回→interval记录开始 **2.303→0.313秒**。CPU同输入warm查询约0.003秒，原构造约0.15–0.16秒。

不能将全部Native变化独立归因于复用：采用授权备选短H120/K10，N16是H24708/K2059，Collector分配显著不同；两次运行环境也有波动。没有第二次App A/B、假大数组或清cache对照。三首请求仍处于ROUTE，未采集、未完成，N50 Episode不完整；不证明7298秒足够，不推算全三请求完成时间，不宣称C2完成或C3 Ready。

关闭事实分列：timeline.stop返回与STOPPED已观察，三套Camera release成功，source cleanup返回；目标/监督器exit0，无强制终止或所属残留。App.close调用已观察、返回未观察；原PhysicalStop仍 **STOP_UNCONFIRMED**，不因整体prefix complete而改写。

## 2. 复用设计、来源和可变内容

选择复用完整静态scenario解释，已经消除热路径中的N50转换→mount→Scanner OBJ重复解析，**未另建mount缓存**。`scenario_from_identity`原构造体保留为 `_scenario_from_identity_uncached`；无context时执行原路径，有context时按完整identity查询。缓存只保存完整验证成功的scenario构造结果，不保存plan/scope检查PASS或当前状态判断。

`FrozenScenarioReuse`由已有run建立，Native在runtime创建时从当前冻结输入创建并完成首次构造；callback `run_legacy` 与main `after_outer_update`分别显式激活同一对象。ContextVar只定位当前调用上下文，不是全局结果注册表；无跨run、磁盘、跨进程缓存或淘汰系统。正常执行已有串行owner约束，首次构造在callback前完成，没有引入并发lazy锁或关闭前置步骤。

身份分两层：context复制已有entry验证过的direct/asset/installed来源映射并形成source_identity；context内部使用**完整传入identity**（含file/task-goal/planning/contract/mount/control/观察窗口身份）的规范序列化作为键，并在每次命中比较原完整identity。键不是scenario名、路径或robot号。不同run/context拥有独立条目；相同路径但不同内容必须通过新context的原来源/identity校验，不从旧context接收结果。

原实质来源检查仍在首次构造与既有正式冻结校验位置执行：配置bytes、N50 CSV及taskset SHA、目标转换/hash、布局/控制版本、原模型/资产来源约束。运行输入按原合同冻结，不每步重新读取/扫描全部资产。此处依赖已有冻结上下文的有效性，不声称在运行中任意热替换文件后仍可使用旧context；本轮也未引入热重载协议。

每次plan的profile、planning_policy、cap、execution_contract、输入domain检查，以及phase/scope的row/robot/phase检查仍执行；receipt的clock/identity/current command/generation等检查也继续执行。命中只省去静态构造，不跳过这些入口的职责。错误identity miss仍执行原构造与比较，失败不发布错误key或半成品。

`frozen dataclass`内部的 `_document/_imaging`含dict/list，因此缓存保留私有deepcopy，每次命中返回独立deepcopy。复制的是约50项任务/变换元数据及不可变goal bytes，不含Scanner大型顶点网格，也不含q/dq、body/base/world pose、命令、ownership或当前几何判断。原对外对象、world_goal副本和容器语义保持，机器人/请求之间不能经正常返回对象污染缓存。固定局部转换可复用，实际world pose仍由原状态链组合。

reviewer在自身进程内从其preflight/source与raw建立独立context，重新执行原数值/几何/身份审阅；不传Native cache对象或以其PASS为资格。非Probe历史review路径不启用本context。所有新计数/计时只作聚合观察，无性能阈值、准入门控或新的失败判据；父子inclusive时间不可相加。

## 3. 修改文件与CPU核对

修改前已保存14个涉及生产文件及两份导航的原bytes/hash，HEAD/main/index和旧工作树状态单列。当前已有未提交成果保留。实际生产变化为14个已有文件+1个新增复用模块，另新增1个regular test；无安装文件、模型、资产、CSV、正式场景JSON或Git index修改。

|文件|本轮作用|
|---|---|
|[_cr12_shared_task_scenario.py](../../../../../../../../scripts/environments/_cr12_shared_task_scenario.py)|保留原uncached构造/验证；有活动上下文时复用静态结果；显式短窗口身份还原|
|[_cr12_camera_mount.py](../../../../../../../../scripts/environments/_cr12_camera_mount.py)|仅增加mount调用/成功解析/inclusive时间观察，不改Camera安装或解析数学|
|[_cr12_layout_b_scenario.py](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py)|新增显式短观察参数，H120/K10与完整请求能力分开，旧None语义不变|
|[_cr12_layout_b_profile.py](../../../../../../../../scripts/environments/_cr12_layout_b_profile.py)|将复用模块纳入controlled直接来源集合|
|[_cr12_demo_spec.py](../../../../../../../../scripts/environments/_cr12_demo_spec.py)|显式short120选择器，沿用同一controlled JSON、控制算法和物理场景|
|[_cr12_integrated_demo_supervision.py](../../../../../../../../scripts/environments/_cr12_integrated_demo_supervision.py)|将显式short120选择接入原builder/入口/监督/冻结校验；不改原关闭或执行机制|
|[_cr12_gui_preparation.py](../../../../../../../../scripts/environments/_cr12_gui_preparation.py)|将显式short120选择接入原builder/入口/监督/冻结校验；不改原关闭或执行机制|
|[_cr12_multi_robot_runtime.py](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)|初始化运行私有context；callback/main-owner分别激活；初始化与封存输出计数|
|[_cr12_multi_robot_review.py](../../../../../../../../scripts/environments/_cr12_multi_robot_review.py)|Probe reviewer建立自己的context；仍独立重算原始状态，不使用Native PASS|
|[_cr12_layout_b_collection.py](../../../../../../../../scripts/environments/_cr12_layout_b_collection.py)|只增加首次Collector tensor元数据记录；不改分配或训练逻辑（覆盖限制见第6节）|
|[run_cr12_layout_b_probe.py](../../../../../../../../scripts/environments/run_cr12_layout_b_probe.py)|将显式short120选择接入原builder/入口/监督/冻结校验；不改原关闭或执行机制|
|[run_cr12_shared_speed_margin.py](../../../../../../../../scripts/environments/run_cr12_shared_speed_margin.py)|将显式short120选择接入原builder/入口/监督/冻结校验；不改原关闭或执行机制|
|[supervise_cr12_shared_speed_margin.py](../../../../../../../../scripts/environments/supervise_cr12_shared_speed_margin.py)|将显式short120选择接入原builder/入口/监督/冻结校验；不改原关闭或执行机制|
|[supervise_cr12_carrier_poisson_reference.py](../../../../../../../../scripts/environments/supervise_cr12_carrier_poisson_reference.py)|将显式short120选择接入原builder/入口/监督/冻结校验；不改原关闭或执行机制|
|[_cr12_frozen_scenario_reuse.py](../../../../../../../../scripts/environments/_cr12_frozen_scenario_reuse.py)|新增运行内静态构造上下文、完整身份查询、独立返回对象与聚合观测；无持久化cache|
|[test_cr12_frozen_scenario_reuse.py](../../../../../../test/test_cr12_frozen_scenario_reuse.py)|新增4项定向测试：等价/可变隔离、错误身份/新context、来源失败、10槽TIME_LIMIT|

### 3.1 正确性与有限相关回归

- 新4项测试：50个goal与imaging/mount等价；返回对象document/imaging/world_goal突变隔离；有效命中后错误file/goals/contract身份仍拒绝；不同短/长场景与新source context不串用；同相对路径不同CSV内容按原hash检查拒绝，失败后无条目，合法重建可以成功；H120正式三请求选择、10个Reward/Collector槽、TIME_LIMIT/ACK和无reset。
- 既有7项：N15 controlled入口/配置/站位/预算/几何注册1项，LayoutB身份/注册1项，shared scenario consumers3项，C1最后完整D12与runtime封存2项。合计11项通过，不重跑N15三条长轨迹、R1–R3学习suite或N16全量review。
- N16真实输入：原identity、r2 plan、Physics100/r2 scope、Physics100三机sample及Physics1100/r0 active receipt/sample。同一输入在原构造和复用路径结果一致；修改plan cap、scope robot、receipt当前command及sample root pose后，两路径产生相同拒绝/失败结果。当前状态与命令检查没有被缓存。
- 实际使用73项已冻结installed HARL model源码，当前来源hash匹配；CPU导入禁止Native模块，模型/Collector只做已有forward/记录，训练与checkpoint操作0。最终源码绑定含当前registered AST与针对性结果，未将全部registered文件冒称已跑tests。
- 最后一次短合同metadata整理，将原完整请求H24708与观察H120/K10明确分列，单独重跑该短合同/末槽测试1次通过；这不是第12项不同测试。

初期修正均在App前：CPU包装器原禁止必要HARL导入，改为允许真实已安装CPU模型模块；新测试误用了不存在的 `_latest_decision`及dict形式fixture event，分别改用collection.current与原tuple事件。最终11项通过。prepare脚本原把随短窗口变化的sample_limit也要求等于N16，修正比较范围后正式prepare通过。运行时轮询脚本的一次None读取错误只修复离线尾读，不改生产、输入或Native观测。无Native重试。

### 3.2 有限CPU计时

N17同一identity/plan/Physics100 scope，采用同一解释器；原构造路径无活动context，复用路径有新的独立context。每函数首次+3次warm；时间排除外部导入和输入JSON读取，包含构造内文件读取/验证或命中时完整identity对应、元数据deepcopy及原消费者检查。未清OS文件缓存，首次可能含lazy import，所有原始单次值保留。

|函数|原构造首次 / 3次warm均值（s）|复用首次 / 3次warm均值（s）|复用query/build/hit/OBJ|
|---|---|---|---|
|scenario_from_identity|0.361357 / 0.160949|0.129134 / 0.002932|4 / 1 / 3 / 1|
|validate_plan_execution_identity_r2|0.157544 / 0.151270|0.158199 / 0.003138|4 / 1 / 3 / 1|
|phase_for_row_r2_step100|0.157703 / 0.147744|0.163535 / 0.003020|4 / 1 / 3 / 1|

每项4次复用查询只有1次实际静态构造/OBJ解析，结果等价。没有设置最低加速倍数。CPU变快与Native变快分别取证，不拿CPU单次×频率当Native占比。初版CPU runner在最终测试断言失败前已做过相同有限比较；修正后完整保存成功版本，失败测试日志保留。

## 4. 短Probe合同与唯一启动

当前机制以scenario business horizon触发正式C1末槽，未发现独立观察窗口停止路径；因此采用用户允许的备选，未新建停止框架。selection=`layout-b-m3n50-controlled-short120`，scenario仍为 `cr12_layout_b_m3n50_controlled_first_requests_v1`，额外完整身份字段 `observation_window=controlled_transport_120_v1`。仍读取原controlled JSON，file SHA：`380b207402cd7e84610d9ef3ce01ca181e32123db973dba9cd25d7a02b0922a3`；短执行合同SHA：`9a49e9c8d2751baba4a8be1ee68f23f1307364fc1d8d2f2980e20598ca3eeb39`。

|项目|N18实际合同|与N16关系|
|---|---|---|
|观察H / D12 / K|120 / 12 / 10|N16为24708 / 12 / 2059；显式短合同|
|请求|r0/t0、r1/t29、r2/t2|原ID、目标、站位、路线不变|
|控制|actual_start_ff_previous_reference_dls_v1|同一控制版本，无参考缩短或提速|
|完整请求能力|carrier caps939/903/5882；joint caps24712×3；原reference/positioning/Camera/getter能力保留|观察窗口不用于拒绝完整route+positioning+tail能力|
|source / Physics上限|124 / 128|短观察初始化/drain余量；实际122/122|
|task / PLAY / owned / cumulative wall|7298 / 18245 / 18975 / 18975秒|未改|
|watchdog / wait / closeout|5秒 / fixed_5s_active_scope_v1 / failed_closeout_v1|未改|
|GUI / Camera / tensor device / graphics|沿用原GUI、enable_cameras、cpu、DX12|无隐藏额外App、无渲染/精度/守卫变更|

正式preflight SHA：`987cda92c4e7a9c2522463066c89f16e3088e36ab2b53b9cecb4ee9807783000`。绑定245项direct inputs、73项installed-model、22项installed-native、32项资产。CPU与正式prepare通过后直接执行已授权唯一App；启动后生产源码/冻结输入不再改动。唯一attempt_01，App constructor也计入额度，没有第二次App或补录。

Supervisor实际完整命令：

```text
D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -u -X utf8 -B scripts/environments/supervise_cr12_shared_speed_margin.py --scenario layout-b-m3n50-controlled-short120 --run-group E:\Project\IsaacLab_HARL\logs\scan_assignment\20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5 --attempt 1
```

实际Native entry完整命令：

```text
D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl C:\isaacenvs\isaac45_harl\python.exe -u -X utf8 -B scripts/environments/run_cr12_layout_b_probe.py --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short\attempt_01 --preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short\attempt_01\preflight.json --case-id TASK_STATION_PLANAR_MOTION --device cpu --enable_cameras --info --mobile-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false --/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true" --run-role TASK_STATION_PLANAR_MOTION --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5.0
```

Native PID26464，supervisor/reviewer PID2744；wrapper保存launcher PID27888及退出记录。现有owned supervisor管理App与关闭，不额外kill。cwd如报告开头，解释器 `C:\isaacenvs\isaac45_harl\python.exe`，Conda `D:/miniconda3/Scripts/conda.exe`。目标进程结束civil时间22:30:15.559；owned elapsed134.828秒。正式独立审阅在进程结束后32.016秒，Supervisor postprocess共34.468秒，不能加进活动执行时长。

## 5. 实际Native结果、复用计数及同窗口时间

### 5.1 业务与任务结果

Physics started/completed122/122、pending0；初始化2、measurement120、drain0。三机各提交/消费120个运输目标，均处于ROUTE；未到站、未进入定位。完成10个完整D12、10次finalize、10条Reward、10个Collector槽；最后slot9业务范围(110,122]。每槽DeltaCompleted=0，reward按原dt约−0.0004；没有训练update。

最后outcome terminated=false、truncated=true，TIME_LIMIT历史ACK=1，Collector先提交后封存；binding保留、logical rebuild/reset=0。47个任务AVAILABLE、3个CLAIMED。task completion、completion receipt、Camera/adapter retire均0；三机graphics_queries=0、有效采集0。生命周期的任务retire与停止后Camera资源release是两件事，不混用。

### 5.2 进程/context/身份分列

|观察口径|query / hit / 构造|context mount成功解析|构造inclusive / mount inclusive（s）|边界|
|---|---|---:|---|---|
|Native初始化context|1 / 0 / 1|1|0.144874 / 0.126408|原验证后发布，非额外预热App|
|Native封存context|1087 / 1086 / 1|1|0.144874 / 0.126408|稳定热路径新增1086查询，无新增构造/解析|
|独立reviewer context|720 / 719 / 1|3|0.168832 / 0.450026|其中identity构造对应OBJ1；另2次是review独立构建路径，不与Native合算|

两context各只有该完整短窗口身份，`per_identity`保存对应计数；source_identity均为 `a389398f85416919aedd06b663ef4718774aca6d7bafce7abd79540a96785a8c`，相同来源不代表共享对象或PASS。Native PID截至封存的process-wide mount成功总数6，包含reuse context之外的5次初始化/构建调用；reviewer所在supervisor PID截至review结果的process总数8，包含自身context外的来源/准备调用。CPU准备进程另记，不能把这些相加后要求全App只能解析一次。

计时用perf_counter累计，不与Native monotonic绝对时刻相减。构造和mount的inclusive区间有嵌套；reviewer mount3次的总时间甚至大于那1次缓存构造时间，不是矛盾，也不能相加求“总开销”。计数不参与失败/通过判断，没有阈值。

### 5.3 相同普通运输窗口

比较从Physics3 entry到Physics122 entry，对应Physics3–121共119个普通边界，包含每步后的已有main service/更新间隙。全部样本保留，不剔除慢样本；末Physics122的TIME_LIMIT收尾另列。N16数据只读N17紧凑提取；没有重读N16全文。每次各自monotonic同域作差，不跨进程相减绝对时间；原GetTickCount64约15.625ms分辨率，分位数用numpy线性插值。

|同Physics3–121，n=119|N16均值 / median / P95 / max（s）|N18均值 / median / P95 / max（s）|
|---|---|---|
|相邻callback entry间隔|2.709 / 2.594 / 3.067 / 3.343|0.702 / 0.656 / 0.860 / 0.890|
|callback entry→release|2.670 / 2.547 / 3.001 / 3.156|0.675 / 0.625 / 0.844 / 0.875|
|entry→source capture完成|0.220 / 0.219 / 0.250 / 0.297|0.221 / 0.219 / 0.266 / 0.266|
|source记录返回→interval记录开始|2.303 / 2.203 / 2.580 / 2.687|0.313 / 0.282 / 0.391 / 0.422|
|source记录返回→owner release|2.441 / 2.328 / 2.750 / 2.906|0.445 / 0.406 / 0.578 / 0.610|

两组119步总墙钟322.328→83.484秒，推进率约0.3692→1.4254边界/墙钟秒。capture均值0.220→0.221秒基本相近；改善主要落在原source之后组合区间，但不能由此消除K变化、环境波动或其他开销的影响。N16没有独立函数计时，新mount累计时间不能冒称旧函数实测对照。

### 5.4 初始化、末边界和停止单列

|N18区间|时刻/相对elapsed|墙钟秒|
|---|---|---:|
|App constructor|elapsed3.828→14.781|10.953|
|Supervisor起点→PLAY|elapsed0→26.812|26.812|
|PLAY→request建立|115651.812→115662.781|10.969|
|request建立→首运输callback3|115662.781→115672.609|9.828|
|普通119边界|115672.609→115756.093|83.484|
|末Physics122 callback|115756.093→115756.734|0.641|
|末callback release→原stop request|115756.734→115756.781|0.047|
|stop request→owned退出|elapsed131.781→134.828|3.047|
|独立review / Supervisor postprocess|进程退出之后|32.016 / 34.468（包含关系）|

末callback source capture0.250秒，source记录返回→interval开始0.375秒，已提交第120个业务interval；它不参与普通119步分布，也没有被称为“不完整尾边界”。request建立至stop request为94.000秒，未耗尽7298；这只证明本短窗口额度足够，不证明完整请求额度足够。

## 6. Collector分配差异与观测限制

Native实际H120/K10，策略容量仍M_max10/N_max300，实际E1/M3/N50。原K2059与短K10配置差异已通过正式身份绑定，没有dummy数组或额外Native匹配分配。

**本轮Native观测的一个覆盖缺口：** 新记录遍历 `vars(owner)`，未包含父类 `__slots__` 中的6类Actor数组。raw记录32个tensor字段、881134逻辑字节，仅为部分小计，不能称完整Collector分配或进程内存。此问题在结果整理时发现；启动后没有修改生产观测或追加App。以同一冻结短合同做一次小型CPU构造，读取继承slots中的形状/dtype补列；下表清楚区分直接Native字段与CPU同构结果。没有为K2059分配大数组。

|主要数组|N18形状/dtype|逻辑bytes|证据|
|---|---|---:|---|
|每个Actor obs（共10套）|[11,1,19751] float32|869044/套|同一冻结构造CPU元数据；Native此次漏记|
|每个Actor available_actions|[11,1,301] float32|13244/套|同上|
|每个Actor decision_valid / active masks|[11,1,1] bool / float32|11 / 44|同上|
|每个Actor action_ids / logprobs|[10,1,1] int64 / float32|80 / 40|同上|
|每个Actor sample_present / kinds|[10,1,1] bool / int64|10 / 80|Native直接记录，CPU同构一致|
|Critic share_obs|[11,1,19741] float32|868604|Native直接记录|
|Critic rnn_states|[11,1,1,256] float32|11264|Native直接记录|

CPU同构全部直接/继承tensor字段逻辑总和9705764字节；以同一冻结数组规则将K维代入2059推导为1817667551字节（约1.818GB）。这是**尺寸公式推导，不是N16现场RSS/RAM峰值测量**；未计模型、Python引用、allocator和SDK开销。K+1维分别11与2060，K维10与2059，分配差异可能影响内存和吞吐。

因此结论用语为：**“短Probe整体推进速度变化，同时直接观察到重复构造减少。”** CPU同输入等价/工作减少、Native命中/构造事实、共同时间区间改善共同支持本次修复；所有加速量的独立因果份额仍未被隔离。

## 7. 独立审阅及关闭

本轮新raw119377413字节、21785行。Supervisor执行一次正式完整review，decode_passes=1、raw_decodes=1，transport完整性/语义均true，errors=[]。原raw SHA：`0513fdc59b6d488bf11e101663fdf598771327db54792565738734bb7b69b998`。本轮另做一次事件筛选时序读取0.329秒，只保存时序/分配/复用/停止事件，没有第二次语义、几何或数值全轨迹审阅。N16全文解析/审阅/全文hash读取均0；两次CPU runner合计12次精确行引用读取（含测试断言失败那次），均不扫描N16全文。

|原reviewer层|原结论|
|---|---|
|RAW_PREFIX|PASS|
|INDEPENDENT_SEMANTICS|PASS|
|PHYSICAL_STOP|STOP_UNCONFIRMED|
|SCENE|PASS|
|CAMERA_INITIALIZATION|PASS|
|D12|PASS|
|REWARD_COLLECTOR|PASS|
|TERMINAL|PASS|
|RUNTIME|NO_RECORDED_FAILURE|
|CAMERA_RELEASE|PASS|
|RESOURCE_CLOSEOUT|PASS|
|FORMAL_STATIC_FEASIBILITY|NOT_APPLICABLE_PROBE_ONLY|
|FIRST_REQUEST_EXECUTION|NOT_ESTABLISHED|
|N50_EPISODE|INCOMPLETE|

整体verified=true/complete=true仅按原 **BOUNDED_PROBE_PREFIX** 定义成立；FIRST_REQUEST_EXECUTION和N50_EPISODE保留原未完成标签。Supervisor原classification=`LIMITED_M2N4_INTEGRATED_DEMO_SAME_EPISODE_COMPLETE`、passed=true、simulation_stop_status=PASS；entry原classification仍PREFIX_ONLY。名称中的历史M2N4/COMPLETE不能扩展成M3三请求成功，本轮没有为美化标签修改review判据。

|关闭事实|实际结果|
|---|---|
|timeline.stop call/return|均观察；simulation_stop_requested/returned=true|
|STOPPED|115757.484观察，早于原main cleanup资格记录|
|Camera/product/session释放|三套调用均returned=true、complete=true、errors=[]，camera prim保留；是资源release，不是任务retire或采集完成|
|source释放|source_STOPPED_cleanup已观察；原PRIVATE_SOURCE_CLEANUP/on_shutdown实际返回，115757.656，status RETURNED|
|App.close|entry_trace记录115757.734调用；返回NOT_OBSERVED。result快照的app_close_started=false是调用前快照，保留其原字段，不倒填|
|目标/监督器|26464 exit0；supervisor exit0；wrapper保存launcher退出0|
|强制终止、残留|forced_termination_any=false、timed_out=false、all_owned_processes_exited=true、remaining_owned_pids=[]|
|原Resource Closeout|PASS，沿用原判据，不新增条件|
|Physical Stop|STOP_UNCONFIRMED原样保留；STOPPED/退出不替代其独立物理证据|

## 8. 剩余开销、下一步与停止边界

本轮已直接解决“冻结scene在热路径反复构造”的工作重复，不需要继续扩大同类缓存或关闭有效检查。剩余普通边界capture约0.221秒、source后至interval前约0.313秒，后者仍混合sample记录、当前状态校验、actual几何、receipt等；其具体分摊没有新的独立计时，不宣称某SDK、日志或GPU成为唯一瓶颈。

后续优先审阅 **长程工作量与旧wall派生脱节** 的适配，而非继续抬高5秒watchdog：7298仍来自旧M2/N4比例，N15完整reference/positioning能力没有重新派生wall。本次普通运输窗口不足以给出新秒数或证明旧值足够；不能用本次均值外推完整三请求时间。若决定进一步定位剩余开销，应只围住上述具体组合区间，另行授权小型非阻断计时；不先扩展全面profiler、服务器迁移或长训练。

短K与旧K的明显分配差异值得在后续长程预算评估中明确保留，但没有N16资源占用记录，不能据此认定旧RAM/VRAM已耗尽或直接推荐迁移。关闭链仍单独保留App.close返回和PhysicalStop缺口，不重构、不新增启动前提。

App额度1/1已使用，attempt仅1；无预热App、无重试或补录。训练/optimizer/checkpoint/Git写操作均0，无C3。约束净增量0，原运动速度、安装、目标、几何标准、wall/watchdog保持。完成后停止，等待GPT审阅。

## 9. 复现命令、保留与必要检查

上述Native命令是历史实际执行记录，**不要再次执行**。CPU与归档的实际调用使用下列命令；脚本中的exclusive输出与launch记录保留，不将它们作为自动重跑流程：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/cpu_checks.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/prepare_n18.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/launch_n18.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/analyze_n18.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/allocation_analysis.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/check_delivery_n18.py
git diff --check
```

本报告与导航按实际日期归档。TASK_PROGRESS/REPORT_INDEX只前置本轮摘要，旧正文bytes保留。N15/N16/N17原日志、冻结输入、cache、报告与结论不改写；N16/N17保留核对使用启动metadata及小文件hash，大raw只核对size/mtime，不再全文hash。N18大raw使用唯一正式review与必要时序提取得到的SHA，不为结束检查重复读取。

最终核对范围：涉及源码/新测试/辅助脚本AST；245项运行冻结direct inputs保持；本轮业务120/10、复用计数、时序样本、独立review原标签一致；新报告/导航链接及导航历史后缀；HEAD/main/index不变；git diff --check。结果由 `D/delivery_checks.json`记录，不做无关全仓回归或旧全量重算。

辅助证据路径：`G=logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short`，`D=G/repro`，`A=G/attempt_01`，均相对仓库根。logs沿用原忽略规则，仅本机可取，新checkout不自动包含；无复制旧raw或装饰图片。

|结论/核对项|文件位置|关键字段/用途与限制|
|---|---|---|
|修改前后身份|[source_changes](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/source_changes.json)；[baseline](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/baseline.json)|14个原生产文件+新模块/测试；before目录原bytes，非Git提交|
|CPU正确性/性能|[cpu_results](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/cpu_results.json)；[cpu_tests](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/cpu_tests.txt)；[cpu_checks.py](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/cpu_checks.py)|真实N16 byte refs、等价/错误结果、首次/warm；非Native计时|
|短合同末槽复核|[cpu_final_metadata_check](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/cpu_final_metadata_check.json)|同一短合同测试复核，不扩大suite|
|授权、冻结与唯一启动|[invocation](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/invocation.json)；[preflight](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/attempt_01/preflight.json)；[native_launch](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/native_launch.json)|max1，原来源/命令/实际launch身份|
|Native时序、计数、分配|[n18_evidence](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/n18_evidence.json)；[analyze_n18.py](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/analyze_n18.py)|新raw精确byte ref、119步对比、context计数；非第二次review|
|Native原运行/业务结果|[probe_result](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/attempt_01/probe_result.json)；[command](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/attempt_01/command.json)|Physics、10槽、三机phase/资源身份；scope有限|
|Actor分配覆盖补充|[allocation_analysis](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/allocation_analysis.json)；[allocation_analysis.py](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/allocation_analysis.py)|CPU同构补读继承slots；K2059仅公式推导，无额外大分配|
|一次正式独立审阅|[m2_independent_review](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/attempt_01/m2_independent_review.json)；[review reservation](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/attempt_01/m2_independent_review_started.json)|verified/complete/layers、reviewer独立context；原标签保留|
|关闭与进程|[entry result](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/attempt_01/result.json)；[entry_trace](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/attempt_01/entry_trace.jsonl)；[supervisor result](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/attempt_01/supervisor_result.json)|SDK释放、App.close未返回、自然退出分列|
|交付保留与冻结|[delivery_checks](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/delivery_checks.json)；[check_delivery_n18.py](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n18_frozen_reuse_short/repro/check_delivery_n18.py)|本轮AST/links/源身份/历史/Git只读核对|
|直接前置证据|[N17报告](LIFECYCLE_MRTA_S3_C2_N17_NATIVE_TIMING_AND_WALL_BUDGET_DIAGNOSIS_REPORT.md)；[N16报告](LIFECYCLE_MRTA_S3_C2_N16_CONTROLLED_FIRST_REQUESTS_NATIVE_RETEST_REPORT.md)|历史分析/失败保持；N18不倒填旧结果|
