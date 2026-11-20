# S3-C2-N19：长程墙钟合同适配与三首请求 Native 复验

归档日期：2026-11-20（Asia/Shanghai）；运行跨 2026-11-19/20。cwd：`E:\Project\IsaacLab_HARL`。状态：本轮实施、CPU、唯一 Native、独立审阅和交接已执行；reviewer wall适配仍有遗漏，三首请求闭环未完成，停止等待 GPT 审阅。

## 1. 结论与本轮边界

**Native与监督器长程 wall 已生效；独立handoff审阅仍漏接PLAY新额度，三首请求未闭环。** 显式 `layout-b-m3n50-controlled-long27000` 恢复 H24708/D12=12/K2059；task/PLAY/owned/cumulative 为 27000/27900/28800/28800 秒，固定 watchdog5 秒。12 项定向 CPU 测试通过，现场等待记录确认这些额度及原计时起点生效。旧 M2/N4 integrated、N15 长程旧版和 N18 short120 的完整 profile/identity/limits 与修改前相等。

唯一 App 在 Physics4018 因原 `COMMAND_REJECTED: Accumulated command error exceeds 0.035 rad` 停止。r0/t0、r1/t29 已接管定位；r2/t2 仍运输。完成、采集回执和 retire 均 0。不是 wall 耗尽、不是 DIVERGENCE、不是静态不可行或 failed-pair 结论。原始 failure_context 为 `NO_SINGLE_SLOT_ASSOCIATION`；末边界事件顺序与两条原公式只读复算将拒绝定位到 **r1/t29 的候选 command2994，joint_3 差值 0.035360391966 rad**。

Physics4018=初始化2+业务4016；完整 D12/Reward/Collector **334/334/334**，余下8个已执行业务 interval 保留为失败前缀，未补槽或伪造 terminal/reset。独立 review 原始 `verified=False`、`complete=False`、scope=`BOUNDED_PROBE_PREFIX`；分层结论见第8节，不能把 prefix 验证当三请求成功。

训练、optimizer、checkpoint、Git 写操作均0；App1/1已消耗，没有预热、第二次运行、补录或运行后生产修复。没有新增性能阈值、物理门控、强制等待或强制归零，约束净增量0；没有 C3 或服务器迁移。

## 2. 实施、版本隔离与保留

沿 N18 当前工作树修改，原 HEAD/main/index 和涉及文件原 bytes/hash 在本轮 baseline 保存。生产改动为 12 个现有文件，新增 regular test `test_cr12_controlled_long_wall.py`；原场景 JSON、N50 CSV、资产、安装依赖、运动算法和几何接线不变。完整 source diff 见辅助证据。

|文件|本轮作用|
|---|---|
|[_cr12_shared_task_scenario.py](../../../../../../../../scripts/environments/_cr12_shared_task_scenario.py)|从完整冻结身份恢复 long wall；保留 N18 复用与原验证|
|[_cr12_layout_b_scenario.py](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py)|独立 wall_contract 身份；拒绝与 short120 混用；旧 None 身份不变|
|[_cr12_layout_b_profile.py](../../../../../../../../scripts/environments/_cr12_layout_b_profile.py)|实际绑定 TASK_EXECUTION_SECONDS 与 LIMITS，避免旧 base 回退|
|[_cr12_reselected_control.py](../../../../../../../../scripts/environments/_cr12_reselected_control.py)|显式 long wall 版本和资源值；原控制数学不变|
|[_cr12_demo_spec.py](../../../../../../../../scripts/environments/_cr12_demo_spec.py)|长程选择进入原入口、Builder、来源注册和监督链；不复制 Runtime/Reviewer|
|[_cr12_integrated_demo_supervision.py](../../../../../../../../scripts/environments/_cr12_integrated_demo_supervision.py)|长程选择进入原入口、Builder、来源注册和监督链；不复制 Runtime/Reviewer|
|[_cr12_gui_preparation.py](../../../../../../../../scripts/environments/_cr12_gui_preparation.py)|长程选择进入原入口、Builder、来源注册和监督链；不复制 Runtime/Reviewer|
|[_cr12_layout_b_collection.py](../../../../../../../../scripts/environments/_cr12_layout_b_collection.py)|枚举 dict/MRO __slots__ 数组；仅元数据、别名和逻辑 bytes|
|[run_cr12_layout_b_probe.py](../../../../../../../../scripts/environments/run_cr12_layout_b_probe.py)|长程选择进入原入口、Builder、来源注册和监督链；不复制 Runtime/Reviewer|
|[run_cr12_shared_speed_margin.py](../../../../../../../../scripts/environments/run_cr12_shared_speed_margin.py)|长程选择进入原入口、Builder、来源注册和监督链；不复制 Runtime/Reviewer|
|[supervise_cr12_shared_speed_margin.py](../../../../../../../../scripts/environments/supervise_cr12_shared_speed_margin.py)|长程选择进入原入口、Builder、来源注册和监督链；不复制 Runtime/Reviewer|
|[supervise_cr12_carrier_poisson_reference.py](../../../../../../../../scripts/environments/supervise_cr12_carrier_poisson_reference.py)|选择链及行政 deadline 构造从冻结合同读取额度；原监督机制不变|

wall 版本是 `controlled_first_requests_long_wall_27000_v1`，作为 scenario 完整身份字段和 execution budget 来源保存；只由新 selection 显式选择。场景仍为 `cr12_layout_b_m3n50_controlled_first_requests_v1`，配置 SHA `380b207402cd7e84610d9ef3ce01ca181e32123db973dba9cd25d7a02b0922a3`，执行合同 SHA `aa4069f58185d910cf8c8c22c427f41ee2e0a0df068035437a3f793b1e24ea36`。没有 `controlled_transport_120_v1`、H120/K10 或短 source 限额残留。

FrozenScenarioReuse 仍按完整身份/来源运行内隔离，返回可变对象独立，当前状态、plan、scope、receipt 和几何检查不缓存 PASS。N15 `actual_start_ff_previous_reference_dls_v1`、N13/N14 几何细化及全部旧控制条件保留。Native 与 reviewer 使用不同进程/上下文，不能互相借用检查结果。

三项仍为 r0→原t0、r1→原t29、r2→原t2；r1 使用资源slot1。CSV顺序、world目标、坐标与挂载变换、Layout-B起点/站位/路线、速度/精度/稳定条件、Camera fixed5s/OFF、Authority/Resolver/seed 不变。最后已提交的生命周期快照为47 AVAILABLE+3 CLAIMED，t1仍AVAILABLE；没有将本次执行拒绝写成永久不可行。

## 3. wall 声明、加载和真实 deadline

|额度（秒）|旧值|新长程值|起点与实际消费者|
|---|---:|---:|---|
|活动请求|7298|27000|各 binding/request 建立；runtime `_check_task_wall`、`active_owner_wait_budget`；TASK_EXECUTION_SECONDS 与 LIMITS task0/1/2|
|PLAY|18245|27900|原 PLAY 起点；原 runtime 与 supervisor PLAY范围|
|owned|18975|28800|原 supervisor owned 起点；role limits、行政预算传递及原关闭范围|
|cumulative|18975|28800|原累计 owned 范围；`cumulative_tree_limit`，本次 prior累计0|
|owner watchdog|5|5|原 `fixed_5s_active_scope_v1`，与活动域剩余取最小|

task0/1/2 是请求 ordinal，不是机器人专属字段。三机本次均为各自 ordinal1，读取 tuple[0]=27000。LayoutBExecutionContract 对新版本显式设置 tuple 和六项 LIMITS；行政预算构建不再错误读取旧 demo 的18975，而从正式冻结合同读取，原 chronology/reserve/min规则不变。

现场 monotonic 同域：supervisor 起点118465.156，owned/cumulative deadline147265.156；PLAY起点118489.000，deadline146389.000；r0/r1 request起点118499.671，deadline145499.671；r2起点118499.687，deadline145499.687。可见实际期限排序是 request→PLAY→owned/cumulative；常量900秒余量因不同起点实际约为889.329/889.313秒和876.156秒，不是新增等待。

Physics168运输期与Physics1449双臂期保存的 request 起点/deadline逐项相等，确认运输→定位没有重置或滚动续期。首错时刻122266.578：r0/r1请求已用3766.907秒，剩23233.093秒；PLAY剩24122.422秒，owned/cumulative剩24998.578秒。最后 wait sample在122265.468，选中watchdog5秒；末callback entry122265.421→release122266.593=1.172秒。不能将本错解释成owner5秒或活动wall超时。

这些额度是用户明确的工程资源选择；不是0.702秒×H的时间保证。N18仅覆盖短运输119普通边界；本轮启动前明确披露长K、定位后段/细化、Camera/维护以及r2接管后可能三臂重叠的未测因素。没有外部8小时kill定时器，没有按进展扩额。review在目标退出后的原postprocess作用域，不计入Native请求wall。

## 4. CPU与准备

12项定向测试通过：新5项覆盖长合同/实际字段、原等待min/ordinal/deadline与错误边界、旧版本隔离、dict+继承slots+别名元数据、监督器真实行政预算构造；N18复用4项；N15入口/站位/几何注册1项；C1最后完整D12提交与封存2项。测试用小K，不额外分配K2059，不等待数小时，不运行Native或N15三条长轨迹，也未重跑R1–R3学习suite/N16 raw review。

正式 CLI 用mock App-owning port核对选择链，之后原Builder/validate_frozen/prepare_attempt确认 H24708/K2059、source24712/Physics24716、task27000/PLAY27900/owned28800实际加载。最终CPU绑定212个当前源码；正式freeze 244项direct inputs、73项installed model、22项installed native、32项assets。注册AST检查不冒称每个历史test都运行。

App前核对发现行政预算构建函数仍固定引用旧demo额度，已在授权范围修正并补测。初版11项CPU及准备保存在 `D/preparation_v01`，未启动App；最终12项和新freeze才用于本次运行。新test、最终freeze均在App前完成，App后生产修改0。

## 5. 实际长K分配与复用

Native首次正式Collector分配记录H24708/K2059、92个数组字段；逻辑字节 **1,817,667,551**。dict和所有继承层的slots均枚举，同一对象别名只计一次，独立view按各自逻辑大小计；只读shape/dtype/numel等元数据，没有复制内容或额外CPU/GPU迁移。

|数组（每个actor，共10个）|实际shape|dtype|逻辑bytes/个|
|---|---|---|---:|
|obs|[2060,1,19751]|float32|162748240|
|available_actions|[2060,1,301]|float32|2480240|
|decision_valid_masks|[2060,1,1]|bool|2060|
|active_masks|[2060,1,1]|float32|8240|
|action_ids / logprobs|[2059,1,1]|int64 / float32|16472 / 8236|
|sample_present / kinds|[2059,1,1]|bool / int64|2059 / 16472|
|critic share_obs|[2060,1,19741]|float32|162665840|
|critic rnn_states|[2060,1,1,256]|float32|2109440|

其余critic masks/returns/value/reward/timeout字段随allocation原记录保存。以上不是RSS、GPU显存或总峰值内存；Native RSS、GPU显存及峰值未做资源测量，事后reviewer进程工作集不作为Native数据，也未把缺失测量作为准入条件。N18仅是CPU推导的长K数字，本轮才是实际Native数组观测。

Native PID30576：query/hit/build=42110/42109/1，context OBJ解析1，构造inclusive 0.142161秒、mount inclusive 0.125509秒。Reviewer PID5772使用自身context：query/hit/build=18153/18152/1，context OBJ解析3。父子inclusive不能相加，context计数与整个进程的直接构造/解析总数分开，完整计数在证据JSON中。

## 6. 唯一App与三请求实际前缀

run group `G=logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall`；`A=G/attempt_01`；`D=G/repro`。本机解释器 `C:\isaacenvs\isaac45_harl\python.exe`；原GUI/Camera/DX12/tensor CPU设置不变，外层监督控制台隐藏不改变App GUI。

实际外层命令（cwd为仓库根）：

```text
D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -u -X utf8 -B scripts/environments/supervise_cr12_shared_speed_margin.py --scenario layout-b-m3n50-controlled-long27000 --run-group E:\Project\IsaacLab_HARL\logs\scan_assignment\20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5 --attempt 1
```

监督器实际Native命令：

```text
D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl C:\isaacenvs\isaac45_harl\python.exe -u -X utf8 -B scripts/environments/run_cr12_layout_b_probe.py --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall\attempt_01 --preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall\attempt_01\preflight.json --case-id TASK_STATION_PLANAR_MOTION --device cpu --enable_cameras --info --mobile-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false --/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true" --run-role TASK_STATION_PLANAR_MOTION --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5.0
```

preflight SHA `78bd10634c79f4deb7a63036d38898edfde3e9c12fe92db99aed60150ef33e3e`。完整argv、环境移除/覆盖、解释器、source/config/model/asset身份在command/preflight/launch文件。目标PID30576，owned实际时长 **3834.359秒**，结束时间 `2026-11-20T00:19:15.294+08:00`；独立审阅所在postprocess另为762.438秒。唯一App无重启；没有发送operator stop（本次在三请求完成前已由首错停止）。

|请求|运输/观察与接管|实际参考与定位前缀|采集/生命周期|
|---|---|---|---|
|r0/t0|938个实际route targets，Physics940完成运输；Physics1060接管|参考8555步，上限9155；已反馈2958条，下一候选2959生成但未提交|未到位/未稳定；有效采集、completion、receipt、retire均0|
|r1/t29|903 targets，Physics905完成运输；Physics1025接管|参考8567步，上限9167；已反馈2993条，候选2994被拒绝|未到位/未稳定；有效采集、completion、receipt、retire均0|
|r2/t2|原route5880 targets中已提交/消耗4016；仍运输|尚未接管；不能用历史CPU初态代替|有效采集、completion、receipt、retire均0|

接管来自当次Native base/q/dq/previous command/generation/limits和原world goal；未强制回零、令actual=previous或直接注入历史候选端点。共同时间线保持，尚未进入三臂重叠、先完成机器人维护或Camera固定采集阶段。

运行后定向核对还发现：现有Probe `bridge.finished`只由正式terminal/Horizon设置，未看到独立的“三首请求完成即正常封存”分支。这项启动前核对遗漏已向用户说明；本次三请求未完成，因此未触发，也没有临场改源码或写operator stop。不能宣称该提前正常收尾能力已验证，后续应在再次运行前明确有限Probe停止语义，不能伪造N50 Episode终止。

## 7. 首错局部数值解释、阶段耗时和D12

末边界只读取一次809481字节区间：原始sample r0/r1/r2 seq813491/492/493；共同actual几何seq813524；两臂反馈seq813528/530；r0候选2959 seq813534；failure seq813536；callback release seq813540。原dispatch按robot顺序先准备所有候选，再共同预测检查和提交。本边界r1失败前没有新共同预测/提交，r0候选未被实际写入。

只用这两个保存sample、Native接管时已记录参考参数、当前冻结模型及原公式复算各1条候选；没有重新求IK端点、没有CPU长轨迹、没有commit/Physics。r0量化候选与Native记录逐项精确相等；r1原公式再次抛出相同COMMAND_REJECTED。

|末反馈|local步|当前参考位置误差m|当前参考角误差rad|原目标位置误差m|原目标角误差rad|max实际dq rad/s|
|---|---:|---:|---:|---:|---:|---:|
|r0/t0|2958|0.005452562|0.004125197|2.016816048|2.083505812|0.080683269|
|r1/t29|2993|0.009886247|0.014368286|1.291442760|0.596373280|0.198518917|

两臂monitor status=RUNNING、divergent_count=0、stable_count=0、final_phase=false。大原目标误差不能冒充当前参考DIVERGENCE；求解端点误差也不能冒充已到位。

r1候选2994的raw DLS最大增量0.013002375 rad，未触发原raw DLS阈值；候选相对previous的最大单步0.000563280 rad。真正拒绝处是候选与actual的joint_3累积差0.035360391966 rad >0.035。它定位了检查和对象，**不证明跟踪差为何累积**；物理驱动响应、接触/负载或其他具体成因仍需后续定点证据，不能直接建议放宽阈值、改速度或重选任务。

以下为本次同域相邻callback entry间隔；阶段名按进入该interval时的状态，最后失败callback单列，不把三个机器人时间相加：

|r0/r1/r2阶段|Physics范围|普通边界n|总秒|均值秒|median|P95|max|
|---|---|---:|---:|---:|---:|---:|---:|
|ROUTE/ROUTE/ROUTE|3–905|903|734.250|0.813123|0.797|1.076|1.250|
|ROUTE/OBSERVE/ROUTE|906–940|35|27.328|0.780800|0.750|1.051|1.110|
|OBSERVE/OBSERVE/ROUTE|941–1025|85|65.640|0.772235|0.735|1.063|1.172|
|OBSERVE/ARM_POSITIONING/ROUTE|1026–1060|35|29.782|0.850914|0.813|1.150|1.172|
|ARM_POSITIONING/ARM_POSITIONING/ROUTE|1061–4017|2957|2899.593|0.980586|0.875|1.297|2.031|

普通边界3–4017共4015个；末4018 callback为1.172秒，capture段0.500秒，source返回→interval记录开始0.547秒。组合段包含检查/几何/记录等，不能独立归因于某函数或复用。近期推进变化只作观测，没有新增性能停止线或全程完成时间外推。

334个完整block覆盖业务4008个interval，最后block334（Collector slot333）为(3998,4010]；其后4011–4018共8个interval保留在failure.partial_intervals，不提交半槽。业务/finalize/Reward/Collector计数分别4016/334/334/334，三机共同source齐全。更新0，terminal ACK0，reset/logical rebuild0；本次未到Horizon，所以C1末完整D12终止分支只在CPU回归中验证，不能冒称现场已触发。

## 8. 独立审阅与关闭分层

正式raw审阅一次，使用reviewer自己的静态上下文。**本轮接线并未完整覆盖独立handoff reviewer，这是实现/CPU覆盖遗漏，不能宣称合同适配全面完成。** `_cr12_multi_robot_handoff_review.py:_budget` 仍调用 `selected_contract(PROFILE)` 得到旧PLAY=18245；Probe分支只替换task_limits。首个wait seq24尚无ACTIVE_TASK，PLAY起点118489.000，raw新deadline146389.000；reviewer按旧值算出136734.000，相差9655秒，触发原 `Administrative arithmetic differs`。这不是raw时间被篡改，也不是Native后来COMMAND_REJECTED的原因。另发现该reviewer任务额度按robot_id索引，而原runtime按request_ordinal-1；N19各项同为27000掩盖了此潜在语义差别，首个已报告错误发生在任务项出现前。

以上只读核对已保存的首个wait、正式错误和冻结源码，没有重跑review或改生产代码。12项CPU覆盖了runtime等待和supervisor行政传递，没有覆盖这个独立审阅函数，不能把测试通过升级为全链路通过。后续必须把同一显式合同接给独立审阅并恢复ordinal语义；本轮按失败后不修复/不重跑要求停止。

正式子审阅 native/physics/business 的verified分别为true/true/true、errors为空，handoff verified=false；最终聚合仍false。RAW_PREFIX完整性PASS，不能用子项覆盖总结果。正式raw 4062398905字节/813549行，SHA `d74b34b3b34a33da0e616e04d19370c8451b9b4fa69233349e7a91614fc58e29`，decode_passes=1、审阅759.594秒。原始 verified/complete/scope如第1节，errors=`[{"event": "m2_handoff_budget", "reference": {"journal_sequence": 24, "byte_begin": 2440553, "byte_end": 2441827, "event": "m2_handoff_budget", "prefix_sha256": "2e119532ef5719842e28821dc74864e4afb21424b4392737430111a42ac538d3"}, "type": "EvidenceIntegrityError", "message": "M2 current-boundary handoff: Administrative arithmetic differs"}]`；raw decode账目与SHA以reviewer正式产物为准，不额外全文哈希。entry标签 `M2N4_INTEGRATED_DEMO_PREFIX_ONLY`；supervisor标签 `BOUNDED_ATTEMPT_CLOSED`、passed=`False`，均原样保留。

|review层|原始值|
|---|---|
|RAW_PREFIX|"PASS"|
|INDEPENDENT_SEMANTICS|"INCOMPLETE"|
|PHYSICAL_STOP|"STOP_UNCONFIRMED"|
|SCENE|"PASS"|
|CAMERA_INITIALIZATION|"NOT_ESTABLISHED"|
|D12|"FAILED"|
|REWARD_COLLECTOR|"FAILED"|
|TERMINAL|"NOT_OBSERVED"|
|RUNTIME|"FAILED"|
|CAMERA_RELEASE|"NOT_EXECUTED"|
|RESOURCE_CLOSEOUT|"NOT_ESTABLISHED"|
|FORMAL_STATIC_FEASIBILITY|"NOT_APPLICABLE_PROBE_ONLY"|
|FIRST_REQUEST_EXECUTION|"NOT_ESTABLISHED"|
|N50_EPISODE|"INCOMPLETE"|

|关闭/进程事项|证据|
|---|---|
|timeline.stop|122285.812调用，122285.828返回|
|原main cleanup资格采样|122288.328，当时STOPPED未观察，原资格条件不满足|
|三套Camera/product/session release|未执行；NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE，不能写为释放成功|
|显式source exit cleanup/on_shutdown|NOT_EXECUTED；原main资格不满足|
|App.close|122294.171调用；RETURN_NOT_OBSERVED|
|STOPPED与回调清理|122295.218观察STOPPED；随后source_STOPPED_cleanup seq813549，owner_absent=true；不倒填此前main资格或SDK返回|
|target / supervisor exit code|0 / 1|
|强制终止 / timed_out / 残留|False / False / []|
|原resource_closeout_pass|True，与SDK释放证据独立|
|Physical Stop|STOP_UNCONFIRMED，exit0不替代物理停止证据|

本次异常关闭仍保留N16同类缺口；N18正常短Probe释放成功不证明异常路径已修复。本轮未重构关闭系统，也未新增其为准入条件。

## 9. 数据读取、保留和后续边界

本轮不读取N16/N18大型raw全文，不重复历史review。当前raw随运行做一次增量事件投影（不复算数值），监督器做一次正式独立数值/几何review；另外仅2次启动监控有界尾读、1次末失败边界809481字节、1次关闭尾部65536字节。末边界与尾部读取范围保存在辅助JSON。没有交付阶段raw全文哈希，复用正式review SHA。期间只读解释用保存的局部JSON，不增加raw遍历。

本轮还存在明确的独立handoff reviewer wall来源/ordinal接线遗漏，需与Native数值问题分开处理。下一项Native执行由实际证据支持的主要阻断是 **r1/t29 joint_3在command2994附近的Native actual/previous/candidate跟踪差累积**；应以本次样本、命令和实际驱动响应做有限归因，不能先改0.035条件。有限Probe提前正常收尾缺口与异常关闭缺口另列，不把它们当本次COMMAND_REJECTED的原因。本轮不自动修复、重跑、进入C3或研究N50全完成。

历史报告、N16/N17/N18冻结与日志/cache按baseline保留；修改前原文件在D/before，最终来源与保留核对见delivery_checks。HEAD/branch/index只读核对，git diff --check、Python语法和本报告新增链接检查完成。logs辅助证据受原忽略规则影响，仅本机可取，不暗示fresh checkout自带。

## 辅助证据

|结论/检查|文件|关键口径与限制|
|---|---|---|
|CPU与真实消费者|[cpu_tests.txt](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/cpu_tests.txt)、[cpu_observation.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/cpu_observation.json)|12项定向CPU，不是Native成功|
|版本/资源/准备|[budget_and_preparation.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/budget_and_preparation.json)、[preflight.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/attempt_01/preflight.json)|完整冻结身份及工程假设|
|修改前与实际差异|[baseline.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/baseline.json)、[production_changes.patch](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/production_changes.patch)|当前工作树增量，不用HEAD覆盖|
|唯一启动|[native_launch.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/native_launch.json)、[command.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/attempt_01/command.json)|完整命令、环境、一次App|
|阶段/分配/复用/业务|[n19_evidence.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/n19_evidence.json)、[event_projection.jsonl](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/event_projection.jsonl)|本次原始事件引用，未作第二次数值review|
|首错与局部复算|[last_boundary_local.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/last_boundary_local.json)、[failure_explanation.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/failure_explanation.json)|两候选、一个边界；物理成因未定|
|独立review|[m2_independent_review.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/attempt_01/m2_independent_review.json)、[reviewer_gap.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/reviewer_gap.json)|原错误、旧PLAY接线遗漏、原verified/complete/layers及SHA|
|关闭与进程|[closeout_trace_extract.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/closeout_trace_extract.json)、[closeout_raw_tail.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/closeout_raw_tail.json)、[supervisor_result.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/attempt_01/supervisor_result.json)|调用/返回/STOPPED/SDK/进程分列|
|交付保留检查|[delivery_checks.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/repro/delivery_checks.json)|冻结来源、旧证据、导航历史、语法与本次链接；不重读大raw|
