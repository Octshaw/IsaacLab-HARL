# S3-C2-N15：三首请求控制、站位与预算统一接入及CPU验证

日期：2026-11-19。状态：**CPU_INTEGRATION_PASS_NOT_NATIVE；完成本轮，停止等待GPT审阅**。

## 1. 交付结论与证据边界

已落实独立执行版本 `cr12_layout_b_m3n50_controlled_first_requests_v1`，正式入口 selection 为 `layout-b-m3n50-controlled-first-requests`。算法 `actual_start_ff_previous_reference_dls_v1`、批准站位、当前实际状态下的终点求解、定位时序和资源上限均有正式消费者接线。旧N14配置及候选manifest保持字节不变；这不是仅修改 active 标志。

三项首请求仍为 **(r0,t0)/(r1,t29)/(r2,t2)**。r2取得一个有限评估的合格候选，三个请求共 **38533 步**正式 Session propose/commit/observe/monitor 数值递推及独立数值重算通过；共同业务时钟 **191 个采样**的团队几何通过，包含运输中的peer和维护中的先完成机器人。H=24708、D=12、K=2059 已进入正式合同，实际控制递推到全局步15540；没有运行完整新Horizon。

以上是组合式正式CPU消费者验证：设备端口、写入回读和plant为明确fixture；几何为原模型与source mesh构造的CPU snapshot。不是完整Native日志审阅，不证明实际驱动、接触、真实RGBA、Capture、资源关闭或C2完成。三首请求的synthetic completion不改变其余47项结果；t1数据、goal和未决状态保留。

**本轮存在授权生产修改。App/Kit/新增Native Physics/getter/Capture、训练/优化、checkpoint、Git写操作均为0；无C3、无外部安装修改。**

## 2. 范围、历史与源码改动

沿用 [AgentRead规则](../../AGENTS.md)，报告放在月份/日期目录；没有生成无必要图片或移动既有图片。启动时 main / HEAD `c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，index为空，工作树已有109项。先记录本轮前身份再修改，不能把整份当前git diff当作N15独有改动。

既有16个生产文件的必要修改分为：

- 场景、profile、入口、准备和source注册：新ID只在显式允许列表中接入，实际选择新的站位/构型依据/预算；CLI到shared main的CPU测试将App所有者接口替换为mock，在进入App前检查选中的合同及validator。
- reference/session/control：使用新的实际初态参考及N9命令形成方式，保留原Native采样、设备端口和事务所有权。
- numeric review / review：从记录的实际状态、真实goal及limits重建同版reference/monitor和命令；新场景三请求完成覆盖显式支持。
- authored refinement：仅把新ID加入已支持的N13 self和N14 carrier版本范围；没有改几何margin、碰撞对、判断方法或失败含义。

新增正规 [控制模块](../../../../../../../../scripts/environments/_cr12_reselected_control.py)、[执行配置](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_controlled_first_requests_v1.json)、[六项控制测试](../../../../../../test/test_cr12_controlled_first_requests.py)；既有 `test_cr12_integrated_demo.py` 只补齐 retarget fixture 的可选 scenario/request 字段，原断言保持。16个既有生产文件如下：

- `scripts/environments/_cr12_arm_positioning_session.py`
- `scripts/environments/_cr12_authored_collision_refinement.py`
- `scripts/environments/_cr12_demo_reference.py`
- `scripts/environments/_cr12_demo_spec.py`
- `scripts/environments/_cr12_gui_preparation.py`
- `scripts/environments/_cr12_integrated_demo_supervision.py`
- `scripts/environments/_cr12_layout_b_profile.py`
- `scripts/environments/_cr12_layout_b_scenario.py`
- `scripts/environments/_cr12_multi_robot_control.py`
- `scripts/environments/_cr12_multi_robot_numeric_review.py`
- `scripts/environments/_cr12_multi_robot_review.py`
- `scripts/environments/_cr12_shared_task_scenario.py`
- `scripts/environments/run_cr12_layout_b_probe.py`
- `scripts/environments/run_cr12_shared_speed_margin.py`
- `scripts/environments/supervise_cr12_carrier_poisson_reference.py`
- `scripts/environments/supervise_cr12_shared_speed_margin.py`

[本轮生产前后hash及新文件清单](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/attempt_01/production_changes.json)、[仅N15的既有源码差异](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/attempt_01/production_N15_only.patch)、[保留与最终检查](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/attempt_01/preservation_check.json)分别记录当前字节变化、历史保留与index检查；不更新旧冻结hash来伪装不变。导航仅前置N15条目，旧正文逐字节保留。

## 3. r2/task2候选及输入来源

r0来自N11已支持候选，r1来自N14/task29候选。保留批准分支作为求解seed，并只把候选XY写入执行站位，z=.053及各自原yaw不变。历史微小基座倾角没有写成未来Native必须满足的初态。

r2使用N7自身的初始source（clock `[2,0.01666666753590107]`）、自身 readiness controller（有界引用byte935688）及自身 `get_dof_limits`（byte556877）。保留actual q与previous command的真实差异，没有复制r0/r1状态。该历史r2 actual q约为 `[-9.03389664e-5,-4.02599580e-5,1.03041944e-4,-1.13026275e-4,5.03458083e-4,3.28460970e-4]`；previous约为 `[-3.44568107e-5,-1.44870464e-5,3.06325346e-5,-5.35293366e-5,2.00353912e-4,1.64362878e-4]`，generation=0。实际关节上下界来自原float32 getter，第二关节绝对界2.967099666595459，其余3.054299831390381。

仅求解一个正向 β=3/q1=0 分支（这里q1指第一关节的seed参数）；端点完整姿态/位置、向内float32域、self/ground/carrier、工件source enclosure和初始peer全部支持，因此未继续反向seed或站位搜索。r2原task2的scanner goal仍约为 `[1.737466659,2.14471388944,1.249198719]`，姿态为原identity。Scanner/Camera/EE变换、Camera slot和原成像目标均未修改。

[r2有限候选与完整初态](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/attempt_01/r2_candidate.json)、[r2自身controller引用](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/attempt_01/r2_prefix_records.json)、[r2自身limits引用](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/attempt_01/r2_limit_record.json)保留准确值与来源。运输后的base取正式route编译终点；假定运输保留手臂q并用模型更新body/COM Jacobian，这是CPU假设，**不是已记录的r2到站状态**。r0/r1历史q也在新planar base上驱动CPU模型，不能当作未来实际接管状态。

## 4. 实际接管、命令与事务

新 `ActualStartReference` 从本次 sample 的base/q、当前goal、模型、controller实际limits及批准seed做单分支有界求解（max_nfev=500）。dq、previous、initial_q、generation保留给原实际状态守卫和命令事务；不强制回零或令actual=previous。旧ActualOnlyController本来不允许commit，首接管generation为0；生产接线仍保留其字段而非伪造历史初态。

连续域为 `[actual_lower+.02, actual_upper-.02]`，再分别用float32 nextafter向内取得可表示边界；求解端点转float32。seed投影仅是有界求解初值，不是对最终命令clip。原raw DLS、command-actual、步长、速度、actual状态和命令余量检查保留，没有epsilon、缩小余量或更换目标。端点按原0.002m/0.25°精度核对。

每步对**上一参考**计算DLS反馈，`qcmd64 = previous + nominal_increment + 2*DT*raw_delta`；最终float32位置通过原检查后，以 `(qcmd32-previous32)/DT` 得到float32速度。名义速度预算仍为 `.15-2*.035-2^-22/DT`，没有调高原速度或增益。正式代码不import任何logs/repro。

参考弧步数 `ceil(1.875*max(abs(q1-q0))/nominal_speed/DT)`；随后120步平滑桥接FK(q1)到原world goal，之后名义增量为0。桥接段的名义增量使用同一actual/J下两次DLS之差，避免重复计算参考运动；FK残差不成为新目标。

reference是由步号查询的纯函数，没有可被prediction推进的游标。原 propose→检查/预测→commit→下一实际observe 顺序保留；prepare重复返回原proposal，被拒绝readback/stale commit不推进previous/generation，重复commit/observe拒绝，monitor按已提交步号查询。retarget使用同一factory且重新建立参考，transport和idle maintenance仍用原joint hold。

13项相关测试覆盖当前初态/base变化、原N14控制语义、向内边界、预测/拒绝/重复调用、桥接和保持、旧adapter/retarget、C1末槽业务先提交再终止。[N9同输入对照](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/attempt_01/n9_same_input.json)在每台8个弧/桥接/保持边界共24次，qcmd、dqcmd、raw_delta及保存的正式轨迹命令**逐值一致**；不是只重跑旧原型。

## 5. 正式加载值、站位与时间

配置由 `current_contract(selection)`、`scenario_from_identity`、`contract_from_frozen` 及实际CLI选择链一致解析；Session实际reference类型为新类。源snapshot/newID显式启用同版self/carrier，numeric reviewer重建相同reference，Camera/business reviewer使用同一scenario。[正式输入与编译路线时刻](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/attempt_01/formal_inputs.json)记录声明值→加载值，[无App准备](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/attempt_01/offline_preparation.json)保存当前合同与limits。

|请求|执行站位 x,y,z,yaw（m/rad）|路线实际/cap|接管全局步|arc / bridge / reference|实际定位上限|首次reached local/global|
|---|---|---|---|---|---|---|
|r0/t0|5.006507128, -0.640877901, 0.053000000, 3.141592654|938 / 939|1060|8435 / 120 / 8555|9155|8675 / 9735|
|r1/t29|-4.853123606, -0.062002174, 0.053000000, 0.000000000|903 / 903|1025|8447 / 120 / 8567|9167|8687 / 9712|
|r2/t2|1.887466659, 3.060264967, 0.053000000, -1.570796327|5880 / 5882|6002|8442 / 120 / 8562|9162|8682 / 14684|

本表接管全局步=初始边界2+实际route target count+120到站观察；不是把三条local-step1同时播放。实际q1是在这些编译base上重新求解的：

- r0/t0: q1=[2.640895128, -1.489576817, -1.510422707, -7.358376592e-07, 2.999999285, 2.856891155]; 原goal残差 1.99331602e-08 m / 1.7887801e-07 rad.
- r1/t29: q1=[1.681171625e-06, 1.034087062, 1.965912104, 1.233262962e-20, -2.999999285, -0.7853998542]; 原goal残差 4.01619121e-08 m / 1.19596347e-07 rad.
- r2/t2: q1=[5.834119321e-08, 1.310233474, 1.689766407, 1.474701783e-08, -2.999999762, -0.7853981853]; 原goal残差 4.33432479e-08 m / 1.18068256e-07 rad.

各请求 reference_end 后仍按原连续stable条件判定，表中reached均在 reference_end+120；600步定位allowance是最多5s的定位余量，不是要求再等满5s。CPU按reached后600步检查原goal稳定保持，再模拟原OFF 240步和最近D12 completion tail。实际运行仍由原Camera FSM到位、fixed5s、completion/receipt/retire/ACK条件推进；预算不是固定等待。CPU脚本中的`complete_request/enter_idle`使用显式fixture receipt，不冒充真实Camera回执。

- r0: reached=9735; HOLD_OFF=10335; IDLE_MAINTENANCE=10586.
- r1: reached=9712; HOLD_OFF=10312; IDLE_MAINTENANCE=10562.
- r2: reached=14684; HOLD_OFF=15284; IDLE_MAINTENANCE=15530.

维护持续到共同步15540；r0/r1先结束后并未冻结为不存在。无额外重复5s等待，也未删除正式fixed5s。身份链单独使用真实Authority/binding/Camera FSM/Collector、synthetic设备完成来核对任务归属。

## 6. 资源推导及上限含义

每次接管实际计划由actual q0和解出的q1决定，因此9155/9167/9162只是本次CPU值。冻结额度覆盖**已有actual硬关节域含原±.001允许量**到**原.02命令余量端点域**的最大跨度；使用当前固定模型/limits合同，不加actual必须等于历史q0的准入条件。已安装/运行模型和limits仍按原来源合同核对。该上限大于历史局部计划，理由是覆盖允许初态范围而不是任意扩容。

|资源|新版本值/推导|性质|
|---|---|---|
|positioning|17854 = 最大弧+120 bridge+600 allowance|每次实际plan≤此上限|
|reference|17254|弧+bridge上限|
|normal request / completion tail|18695 / 18706|positioning cap+841 / +852，原Camera/OFF/tail含义|
|r0/r1/r2 route cap|939 / 903 / 5882|原速度及距离/yaw容差派生，实际938/903/5880|
|到站观察|120|不变|
|各请求route+observe+tail上限|19765 / 19729 / 24708|并行时间不是求和|
|H / D / Collector K|24708 / 12 / 2059|max请求后向上对齐完整D12|
|source / source robot rows|24712 / 74136|H+4；三机行数|
|Physics|24716|H+8|
|carrier total|7724|各route cap相加|
|joint每机、每kind setter/commit|24712|覆盖先完成机器人维护；保留已有下限|
|target getter每kind每机 / total|49424 / 296544|source+commit读端口上限|
|Camera query每机 / coupled|1200 / 3600|原合同不变|
|playing updates|25624|原值已足够，未扩大|
|watchdog、wall、关闭、Camera合同|不变|没有新超时、阈值或门控|

profile LIMITS、motion、hold_camera、backend、lifecycle、snapshot与reviewer一致采用以上值；旧20s/26s声明不再错误用于新版本。旧M2/N4、N14配置仍保留原reference/3120语义。C1末完整D12先完成业务/Reward/Collector及原ACK再结束的顺序未改，两个相应回归通过。

## 7. CPU全过程及共同时间轴几何

|请求|正式递推/数值审阅步数|self细化记录 / carrier细化次数|CPU保持最大位置误差 m / 姿态误差 rad|最大命令速度 rad/s|维护步数|
|---|---|---|---|---|---|
|r0/t0|14480|4325 / 534|3.83715693e-07 / 5.93158991e-07|0.0799655914|4954|
|r1/t29|14515|24614 / 0|2.74097705e-07 / 2.20973435e-07|0.0799655914|4978|
|r2/t2|9538|9697 / 0|2.79571979e-07 / 1.93755242e-07|0.0799798965|10|

每一步实际递推都检查原单机self/ground/carrier几何并做独立数值proposal/feedback重算；各请求保存601个reached起始至+600的保持样本，跨度5s（控制DT）。原命令域检查和从最终float32位置差分速度的复核全部通过。self计数是细化记录数，可大于步数，不能解读为发生接触。

[三请求紧凑总结果](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/attempt_01/results_summary.json)及 `formal_r0/r1/r2.npz` 保存实际递推，不用另一条插值轨迹替代执行。plant为 `q_next=q+.5*(qcmd-q)`，是理想一阶fixture，不是Isaac动力学。COM/J来自当前模型；Native端口source字段仅用于既有CPU接口schema，外层证据明确CPU来源。

[共同时间轴采样](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/attempt_01/aligned_team_geometry.json)每120步加路线结束、观察结束/接管、弧/桥接结束、reached/OFF/maintenance边界±1及最终步，共191点。每点原 `MultiRobotRuntime._common_geometry` 检查三机actual及命令mid/end，3个机器人对×9混合组合，合计5157个pair组合；每点另有9个工件source enclosure变体，总计1719。原numeric common-geometry reviewer在序列化context上独立复核这些调用。

明确覆盖r0/r1定位时r2仍在路线中，以及早完成机器人的maintenance与r2定位/保持交叠。路线阶段使用各自编译carrier/AGV pose和保留q的CPU假设；按现有Runtime未接管时PASSIVE几何阶段处理，不把运输包络诊断升级为定位停止。覆盖是有限离散点及原mid/end组合，**不证明连续扫掠、所有Native状态或实时接触**。没有新增通用规划器、忽略碰撞对或硬阈值。

[身份/业务消费者](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/attempt_01/identity_checks.json)两slot中raw/decoded/effective为 `[[0,29,2]]`，原task完成归属 `[[0],[29],[2]]`；r1资源slot=1保持。实际未训练Actor固定seed20261114推理，updates=0；synthetic设备仅证明Camera FSM/事件/归属链，不能视为真实Capture。Collector分配K2059，但只执行两个slot；C1使用短24步的既有末槽回归，不声称新完整Horizon跑完。

## 8. 无App准备与真实加载来源

已有安全builder和原 `validate_frozen(index=1)` 已验证当前候选，未放宽source检查。191项直接输入、131项注册CPU源码AST、73项installed-model、22项installed-native源码、32项资产完成身份核对；13项定向regular测试不是全部注册测试执行证明。

[CPU实际模块来源](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/attempt_01/loaded_sources.json)记录130个实际import来源，其中73个HARL文件全部对应既有installed-model hash。实际加载路径来自模块 `__file__`，没有拷贝替代或修改site-packages。未来Native App内的真实import仍待正常启动核对，当前证明限于CPU进程。

候选preflight位于 [offline_candidate_preflight.json](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n15_cpu_preparation/repro/offline_candidate_preflight.json)。由于原builder目录前缀规则，准备组独立命名为 `20261119_cr12_fixed5s_handoff_s3_c2_n15_cpu_preparation`，invocation明确 `maximum_apps=0 / native_execution_authorized=false`。这是具体可审阅源码/合同候选，**不是Native授权或Native Ready结论**。

下一次若获明确Native授权，仍须在原初始化/反馈位置确认：实际站位到达和source q/dq/previous/limits；authored points/local transforms/carrier Cube数组及snapshot；实际J/FK/contacts/几何；设备setter/getter事务、原goal稳定和fixed5s新鲜帧；真实completion/receipt/retire/ACK与关闭。当前无三请求CPU候选阻断，也不以这些待Native事实阻止已完成的源码工作；尚无真实三首请求Native闭环或C2完成证据。

## 9. 验证、复现与停止

本轮6项新控制测试+5项兼容测试+2项C1末槽测试均通过；入口测试扩展后定向复跑1次通过（仍计13项不同测试）。身份脚本第二次执行用于记录实际加载来源，更新/训练为0。初次长CPU作业在r0约6000步主动停止，以先纠正旧profile内残留预算声明；保存 `formal_interruption.json` 和调整前输入，不作为完成轨迹。最终三个完整递推在生产源码稳定后启动；其间仅扩展入口test fixture。初期fixture缺少identity/COM信息导致的测试错误在fixture中修正，未弱化生产判据。

固定解释器 `C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B`。正规测试位于 `source/isaaclab_tasks/test`：

```text
python -m unittest test_cr12_controlled_first_requests -v
python -m unittest test_cr12_multi_robot_control.MultiRobotControlTests test_cr12_integrated_demo.IntegratedDemoTests.test_retarget_uses_same_reference_factory_and_preserves_goal test_cr12_integrated_demo.IntegratedDemoTests.test_identity_budget_and_default_isolation -v
python -m unittest test_cr12_horizon_last_slot.HorizonLastSlotTests.test_horizon_after_complete_d12_no_dvm_and_exact_source test_cr12_horizon_last_slot.HorizonLastSlotTests.test_original_runtime_closes_only_after_canonical_commit -v
```

一次性CPU证据脚本在 [本轮repro目录](../../../../../../../../logs/scan_assignment/20261119_s3_c2_n15_control_integration/repro)：`run_formal.py --robot 0/1/2` 分别运行，然后 `align_team.py`、`compare_n9.py`、`summarize_results.py`；`check_identity.py` / `check_loaded_sources.py` 核对业务和来源，`prepare_offline.py` 做离线合同准备。`wire_control.py`是已执行的一次性编辑器，**不可当成可重复实验入口**。保存前字节、报告写入和最终保留检查脚本只处理本轮路径。

**ignored logs依赖**：本轮一次性脚本和证据均在已忽略的 `logs/scan_assignment`，不随fresh clone提供。support依赖N11 common/source-fixture、N9/N10紧凑输入、N14 r1结果和N7 raw的定点字节引用；离线builder还依赖既有20261105身份模板/N7 preflight。没有复制大型raw或全项目快照；缺这些本地历史数据时只能运行不依赖它们的regular tests，不能冒称完成同一历史证据复现。正规控制、配置、reference和reviewer不依赖logs脚本。

AST、报告链接、结果一致性、历史hash、`git diff --check`、cached diff及HEAD/branch/index核对见保留检查文件。没有新增静态Mask/failed-pair、任务重排、目标/挂载/升降/模型变化、渲染/GUI模式调整或新关闭机制。

**具备提交下一次Native审阅的具体控制/站位/预算及CPU证据基础；本轮在此停止，等待GPT审阅，不自动启动Native、不进入C3、不提交Git。**
