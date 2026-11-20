# S3-C2-N20：joint_3 离线归因、reviewer 合同修复与有限 Probe 正常封存

日期：2026-11-20，Asia/Shanghai。工作区：`E:\Project\IsaacLab_HARL`。本轮沿当前未提交工作树实施，停止等待 GPT 审阅。

## 1. 分项结论与授权边界

|项目|状态|证据范围|
|---|---|---|
|控制归因|**尚未定位物理成因**；已定位并复现原直接拒绝|N19 真实输入、冻结公式、52 个选定边界的两臂有符号分解|
|控制修正|**未实施**|没有证据证明命令形成、索引或既定控制时序实现错误；不调参、不放宽条件|
|reviewer 修复|**CPU 通过**|完整冻结合同传递、PLAY、request ordinal、owned/cumulative；真实 N19 等待行局部消费|
|有限 Probe 正常封存|**CPU 通过**|原 Authority/Camera/Reward/Collector、runtime 正常分支、原子封存、后续更新阻断；物理和图像为 fixture|
|Native|**本轮未运行**|App=0，新增 Native/补录=0|

最终 **22 项定向 CPU 测试通过**。训练、optimizer 更新、checkpoint 操作、Git 写操作均0。没有启动 Isaac/Kit/SimulationApp，没有分配额外 K2059 buffer，没有重跑 N15 三条完整轨迹或 N19 全量 raw reviewer。

N19 原 `verified=false / complete=false`、Physics4018 首错、334 个完整槽及8条失败 partial 原样保留。本文不将补充 CPU 验证写成 N19 原生通过，不宣称 C2 完成或 C3 Ready。

## 2. A：真实输入、边界与复现

本轮证据目录记为 `D = logs/scan_assignment/20261120_s3_c2_n20_tracking_review_probe/repro/`；历史目录记为 `G19 = logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall/`。二者均为仓库根相对路径。

先检查 `G19/repro/last_boundary_local.json`、`failure_explanation.json`、`event_projection.jsonl` 的实际结构。末边界已保存三个 native sample、两条 feedback、r0 proposal 和原 failure，足够做两条原函数复现；它不包含完整的前窗命令历史，也不含实际关节力矩。

随后使用已有 callback 字节索引，读取 Physics1 初始化参数、3800–3801、3900–3901、3950–3951、3970–4018 的有界区间。取52个目标边界（3800、3900、3950、3970–4018），每边界比较 r0/r1。孤立点多读下一个 callback，是因为完整 D12 后的 proposal 可出现在 main service 中，不能在 callback release 处截断后误报“没有候选”。另读取 callback1结束至callback3结束，取得原始 Camera/adapter binding 链供 B 使用。

最终证据对应的不同 raw 区间共 **70,518,413 bytes**，其中 tracking 窗口63,231,672 bytes、binding 窗口7,286,741 bytes；脚本字段调试期间重读过这些有界片段。没有全文扫描、全文加载、全文哈希或全量数值/几何重审。字节定位、原 journal sequence 随紧凑记录保存。

复算前核对 `_cr12_reselected_control.py`、`_cr12_pose_control.py`、`_cr12_task_station_planar_handoff.py` 和 URDF 的当前 hash 与 N19 `preflight.direct_input_sha256 / asset_sha256` 一致。实际接管 base、q_start、原 q_endpoint_ik、固定 world goal、arc_steps 均从当次 `m2_arm_started` 重建；没有重新求端点。controller 使用 N19 保存的 initial_q、limits、profile、previous 和 generation；q/dq、body poses、原生 Jacobian 等来自当次 sample。

正式 `control.propose` 的结果：

- r0 candidate2959 精确恢复 Native 已记录的 float32 q_cmd，但该边界尚未共同提交。
- r1 candidate2994 重现原 `COMMAND_REJECTED: Accumulated command error exceeds 0.035 rad`。
- 原 failure 仍是 `NO_SINGLE_SLOT_ASSOCIATION`；r1/t29 的定位属于事件顺序与同输入复算结论，没有改写原 failure。

命名关节顺序来自当次 `mounted_adapter_identity` 与 `mounted_parameter_admission`：joint_1…joint_6；joint_3 是零基索引2。q/target 为关节角 rad，dq 为 rad/s；不是世界坐标位置。source getter 按同一 `provider.joint_ids` 映射 positions/velocities，当前 sample 与 copied getter 原值比对。反馈的 last_committed.command_id/generation、前一 Physics clock 与当前 feedback 逐项核对；窗口内成功 proposal 由原 nominal increment、raw DLS、GAIN×dt 精确恢复 float32 命令。

实际控制 dt=1/120 s；当次原生 callback dt=0.008333333767950535 s。局部命令步和 source Physics step 分开记录，不用墙钟秒数推算运动速度。Physics4018 的前一实际提交命令为 r0/2958、r1/2993，来自4017；本次 candidate 为2959/2994。runtime 先准备全体候选，再共同几何检查，再提交；r1 准备失败意味着 r0/2959 也没有提交。

## 3. A：有符号分解与前窗趋势

以下均为 r1 joint_3，单位 rad，dq 单位 rad/s。前窗 candidate 使用真实记录的 float32 命令；4018 使用原规则拒绝前的未量化候选。

|Physics|previous−actual|candidate−previous|candidate−actual|原生 dq3|
|---:|---:|---:|---:|---:|
|3800|−0.015053064|+0.000330746|−0.014722317|+0.039822683|
|3900|−0.015931815|+0.000342876|−0.015588939|+0.040954951|
|3950|−0.016418427|+0.000347853|−0.016070575|+0.048822008|
|3970|−0.017970920|+0.000330150|−0.017640769|+0.114109933|
|4000|−0.028103918|+0.000210136|−0.027893782|+0.198038951|
|4017|−0.035118371|+0.000151038|−0.034967333|+0.198451146|
|4018|−0.035508782|+0.000148390|−0.035360392|+0.198518917|

因此，超限前 previous 与 actual 的差距已经增长，且是 **actual 的正角度大于 previous**。4017 的 previous−actual 已超过0.035的绝对值，但该次正候选增量将候选差降到0.034967333，仍通过原 candidate 条件。4018 同一机制不足以降回条件内。

4018 精确分解：

```text
previous3 = 0.4552813470363617
actual3   = 0.49079012870788574
nominal increment3   = +0.000365095963
feedback correction3 = −0.000216706257
candidate−previous3  = +0.0001483897060142
candidate−actual3    = −0.03536039196550983
                     = −0.03550878167152405 + 0.0001483897060142
```

新增量没有把差距向负方向推大，而是抵消已有负差约0.000148390 rad；剩余超限0.000360392 rad。相关 raw DLS 最大绝对值0.013002375432 rad，候选相对 previous 的全关节最大单步变化约0.000563280 rad，都不是本次触发项。不能把修复方式简化为裁剪候选到 actual 附近。

连续3970–4018窗口内，r1 的实际 q3 单调增加，previous 也增加，但实际位置走得更快，构成位置层面的超前；不是“实际落后于正向命令”。最后一个区间，q3 差分速度为 **+0.064973827788 rad/s**，已提交命令的相邻差分速度为 **+0.018124580383 rad/s**。该窗口没有 q3 位置方向交替的证据，不能据此宣布整个系统不存在振荡。

同边界原生 dq3=+0.198518916965 rad/s，与上述 q 差分速度不相等。二者分别是 getter 的边界瞬时状态与完整 interval 的位置差分，不能互相替代；本轮没有足够子步信息解释差异。4018 的 max actual dq 确实属于 joint_3，但较早3800/3900/3950/3970的最大 dq 属于 joint_5。

r0 对照也不预设健康：其 joint_3 previous−actual 从3800的+0.011984944增长到末段约+0.0138 rad；4018候选差为+0.013524562 rad，全关节最大差在 joint_2，约0.023229140 rad。末段实际 q3 仍下降，最后位置差分为−0.032494066451 rad/s，而原生 dq3 已变为+0.012696556747 rad/s；其 max actual dq 在 joint_2。两臂都需要保留 q/dq 各自的测量语义。

## 4. A：驱动、物理记录与未决解释

冻结源码配置使用 angular **force drive**，原关节 stiffness/damping 在 USD 写入时保留 rad/degree 换算；原生参数 getter 证明当次 joint_3 stiffness=2000、damping=166、max force=30、max velocity≈0.200000003 rad/s，joint_3 limits≈[−3.054299831, +3.054299831] rad，friction=0、armature=0。冻结配置为 position iterations=8、velocity iterations=2，控制/原生步进如上。相关场景、getter、adapter、runtime dispatch 源码 hash 与 N19 一致。

读取的144条 contact 记录覆盖两臂各8个body的9个选定边界。所选 filtered force matrices 均为0；agv 的 net force 非零，例如末边界 r1 net 分量最大绝对值约96.516 N；所选 arm links 的记录没有非零力。不能把 net force 直接归为某个接触对，也不能由采样点 filtered matrix 为0推出所有子步、所有接触均不存在。

|量|状态|能证明什么|
|---|---|---|
|命名 q/dq、前一 committed target、proposal、reference、source clock|AVAILABLE|同边界跟踪差、方向与原公式一致性|
|原生参数与冻结驱动配置|AVAILABLE|当时配置和 getter 数值，不是实际饱和证据|
|选定边界接触矩阵/net force|AVAILABLE|这些采样与过滤域的观测，不是全过程无接触证明|
|实际关节 applied effort/torque|NOT_AVAILABLE|不能确认驱动力矩是否达到30或方向是否异常|
|drive saturation flags|NOT_AVAILABLE|不能由 dq 接近0.2认定力矩或速度饱和|
|子步 q/dq、约束求解前后状态/冲量|NOT_AVAILABLE|不能解释 dq 与 q 差分差异，不能区分驱动响应与约束投影影响|

已排除的局部直接解释是：本次由 raw DLS 条件触发、单步增量条件触发、r0/2959 已执行、误把 max dq 必然当 dq3、或用墙钟代替dt。现有证据未显示命令公式、命名索引、generation 或一反馈一提交的实现偏离原合同。不能排除未记录的驱动/约束动态原因，也不宣称碰撞、驱动不足或全局不可达。**不实施控制修改。**

未来最小观测应在同一现有控制合同下，围绕 gap 开始加速的约3950–4018边界，同时关联命名 q/dq、position/velocity target 的实际 readback、应用关节力矩（若API可取）、对应接触/约束信息与 source/substep clock。先验证这些量的实际API语义和时间点；若只能取得边界态，继续保留子步原因 UNKNOWN。该观测用来区分命令已正确下发后的驱动响应、约束修正及状态时点差异，不是新增执行门槛。本轮未授权或启动该 Native。

## 5. B：真实 reviewer 合同与 ordinal 修复

`_cr12_multi_robot_review._review_attempt_raw` 已把从完整冻结 preflight 恢复的 **同一个 contract 对象**传给 `HandoffReviewSink`。`_review_budget` 从该 contract 的 `LIMITS['playing_s']` 与实际 runtime 使用的 `TASK_EXECUTION_SECONDS` 读取额度，不把旧PLAY常量替换为另一个常量，也不在每个等待行重新构造场景。没有运行 PASS 缓存。

活动 task 的一基 `request_ordinal` 与真实 `m2_camera_bound.binding.request_ordinal` 的零基序号相互核对，并核对 Camera/adapter 当前 binding 的 robot/task/claim/goal/attempt/capture/episode 身份，再取 `task_limits[ordinal−1]`。不按 robot_id，也不从事件排列位置猜序号。旧无显式合同的历史调用保留原默认路径；正式 all-event 调用传完整合同。

owned/cumulative 仍来自原 supervisor 行政 packet：原起点+原额度−已有累计使用独立复算，并与冻结 contract 的额度交叉绑定；关闭仍使用 closing60、reserve5/10/10、原 chronology/min/不可续期规则。PLAY/task/Camera/watchdog 仍只在原 active wait 作用域参与，owned/cumulative 没有被加进新的等待计时器。task/PLAY/owned/cumulative 仍为27000/27900/28800/28800，W5不变。

真实局部消费结果：

- N19 首条 wait（outer1，尚无 ACTIVE_TASK）按118489+27900恢复PLAY deadline146389，修复后接受；冻结修改前 consumer 用18245复现原算术错误。
- outer168与outer1450的真实 wait、真实 Camera/adapter binding 输入均被修复后消费路径接受；请求起点没有因运输→定位重置。
- 将真实 PLAY deadline 改回旧值仍被拒绝。永久测试还覆盖 robot_id/ordinal=(0/3,1/1,2/2) 且额度=(11,22,33) 的非等值映射，错误 ordinal、deadline、owned/cumulative 原点/额度与 reserve 均被拒绝。

这些是 **真实行+显式合成 epoch 包装的局部 reviewer 消费**，不是全量 N19 重审。补充结果只写 `D/saved_wait_review.json`，原 review false/false及错误记录不变。

## 6. C：版本化有限 Probe 完成与正常退出

新增显式 selection：`layout-b-m3n50-controlled-goal-complete`；冻结 scenario 字段：`probe_completion=controlled_first_requests_complete_d12_v1`。沿用 N19 long wall、原 H24708/D12=12/K2059、同一controlled场景JSON及三项原任务 `(r0,t0),(r1,t29),(r2,t2)`。新字段参与 identity / execution contract hash 与 N18 运行内冻结复用键；旧 None 不写字段，N19 身份仍可恢复。

请求闭环和停止顺序为：

1. 原 Camera capture/OFF/guard 与 Authority Complete 成立；完整 D12 finalize 产生正式 outcome。
2. 原 Reward Ledger 完成；adapter `ack_authority_deliveries` 取得**请求级**回执，调用交付保存、Camera retire、adapter retire。
3. 原 facade 完成；原 Collector 将这个完整槽提交一次，保留真实非terminal transition和 next_decision。
4. 只有已成功交付并双重退役的 receipt 身份恰为这三项，才发 `m2_probe_goal_complete`，设置 bridge.finished/writes_closed。计数、姿态或Camera初始化不能替代receipt链。
5. 原 runtime 完成该次请求 bookkeeping，检查现有 pending/command 已空，关闭写入，保留原 endpoint 检查，进入原 `seal()`。
6. 原 `SequentialLegacyRuntime → FabricOffTargetRuntime → ReferenceRuntime` 完成原子封存和 stop 请求；handoff 关闭原 outer，使用新行政原因 **PROBE_GOAL_COMPLETE**，外层 `advance_original_outer_update` 不再调用后续 App update。

slot 内 Camera/OFF先达成时，仍由现有 `request_completion_block_hold`/maintenance推进到完整D12；新代码不补interval，不另建等待阶段，不发额外任务填K。CPU测试分别在第5个和第12个interval达到合成Camera条件，验证仅在正式完整槽之后封存；另测两项先闭环、第三项下一槽完成。

这不改变 N50：其余47项保持原状态；`terminated=false`、`truncated=false`，reset/rebuild=0，Episode/Horizon terminal ACK=0。请求级 Authority delivery ACK 已由原链完成，不能再伪造 Episode ACK。Collector原接口无单独seal方法；新行为由 bridge finished 与既有外层封存停止采集，保留最后槽的非terminal bootstrap状态，不要求 buffer.full，也不算returns或optimizer。

Business reviewer从原Complete mask、回执身份、Camera/adapter退役、D12及reward/collector事件独立核对目标，再要求实际seal事件；handoff reviewer核对同一完整边界、collector顺序与关闭原因。aggregate新scope为 `CONTROLLED_FIRST_REQUESTS_PROBE`，分别报告 `FINITE_PROBE_GOAL` 与 `N50_EPISODE=INCOMPLETE`。新profile仅到Horizon、缺一项、交付失败或partial前缀，都不能获得有限Probe的complete；旧profile的Horizon语义保持。

## 7. 生产改动与 CPU 验证

生产变更共14个既有文件，新增1个正式测试；没有修改控制器、runtime运动过程、场景资产、CSV、站位、关节域、挂载、速度/精度或几何margin。

|文件组（`scripts/environments/`）|变化|
|---|---|
|`_cr12_multi_robot_handoff_review.py`, `_cr12_multi_robot_review.py`|完整冻结合同传递、独立预算计算、ordinal、有限Probe结果解释|
|`_cr12_multi_robot_bridge.py`, `_cr12_multi_robot_business_review.py`, `_cr12_multi_robot_handoff.py`|receipt退役后完整槽结束、独立业务复核、外层正常停止原因|
|`_cr12_layout_b_scenario.py`, `_cr12_shared_task_scenario.py`, `_cr12_demo_spec.py`|新版本身份及恢复；旧None保持|
|`_cr12_gui_preparation.py`, `_cr12_integrated_demo_supervision.py`, `run_cr12_layout_b_probe.py`, `run_cr12_shared_speed_margin.py`, `supervise_cr12_carrier_poisson_reference.py`, `supervise_cr12_shared_speed_margin.py`|新selection通过现有来源注册、入口与监督链|
|`source/isaaclab_tasks/test/test_cr12_probe_closeout.py`|10项新CPU测试；显式SYNTHETIC物理/图像端口，fixture Collector仅K3|

22项组成：新10项、N19 long wall5项、N18 frozen reuse4项、C1原完整D12/Horizon/runtime2项、原M3/N50两槽Horizon1项。新测试消费实际修复的reviewer，并核对实际all-event caller传入的冻结contract；没有以合同生成函数测试替代consumer测试。正常封存测试调用原runtime与原子seal实现，仅Native读取、源stop/IO等为合成端口；确认seal一次、重复seal不重复写、后续App.update调用0。

完整执行命令（工作目录为仓库根；Python3.10.20）：

```powershell
& C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B logs/scan_assignment/20261120_s3_c2_n20_tracking_review_probe/repro/run_cpu.py test_cr12_probe_closeout test_cr12_controlled_long_wall test_cr12_frozen_scenario_reuse test_cr12_horizon_last_slot.HorizonLastSlotTests.test_horizon_after_complete_d12_no_dvm_and_exact_source test_cr12_horizon_last_slot.HorizonLastSlotTests.test_original_runtime_closes_only_after_canonical_commit test_cr12_layout_b_integration.LayoutBTests.test_three_robot_authority_reward_collector_and_horizon
```

`run_cpu.py` 先启用原CPU import guard，仅为实际bounded模型/collector放行HARL包；仍禁止 omni/carb/isaacsim/isaaclab/pxr/warp等App依赖。测试不执行训练、optimizer、checkpoint。最终22项用时40.940秒。

开发中修正过测试包装字段（outer_return需要post_clock/target_clock、W5需要closeout身份、原子seal需要合成stop端口）；它们是fixture缺项，不是Native失败重试。原生dq/q差分不一致保留为未决证据，没有修改它们来通过测试。

## 8. 保留与下一步

修改前保存当前工作树535个相关source/test/nav文件的bytes/hash，以及N19目录93个文件的size/mtime元数据；没有从HEAD覆盖任何内容。最终检查包括修改文件AST、报告/新增导航链接、`git diff --check`、N19原报告hash、原review false/false、N19目录元数据和nav历史bytes后缀保留。HEAD为`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，branch为main，index状态与基线相同且为空；本轮没有Git写命令。

下一轮若另获Native授权，需要验证：同一实际q/dq/target链下joint_3差距与物理缺失量；三条真实request的capture、custody、保存交付和retire；最后合法D12后的新goal事件、collector一次提交、正常seal与不再更新；实际独立review全链。CPU不证明三条轨迹已经可执行，也不证明真实图像已采集。

N19截图外观差异、Camera异常释放、显式source exit、App.close返回和PhysicalStop旧缺口继续按历史证据保留，本轮未扩展异常关闭系统。有限Probe已接正常路径，不等于本轮已验证Native正常释放或App退出。**App=0；训练/optimizer/checkpoint/Git写操作=0。停止等待GPT审阅，不自动启动下一次App。**

## 9. 辅助证据

下列logs材料均为本机被忽略的辅助证据，新checkout不会自动包含；正式实现和测试位于源码/测试目录。没有生成正文图片。

|核对项|文件位置|定位与限制|
|---|---|---|
|前阶段原结论|[N19正式报告](LIFECYCLE_MRTA_S3_C2_N19_LONG_RUN_WALL_BUDGET_AND_FIRST_REQUEST_NATIVE_RETEST_REPORT.md)|原始失败、334+8、原false/false；不改写|
|本轮正式测试|[test_cr12_probe_closeout.py](../../../../../../../../source/isaaclab_tasks/test/test_cr12_probe_closeout.py)|CPU合成端口，非Native receipt|
|真实局部提取与重放|`D/extract_tracking.py`, `D/analyze_tracking.py`, `D/tracking_slice.json`, `D/tracking_analysis.json`|原raw字节引用、同输入两条propose、104条有符号分解|
|物理配置及未决量|`D/physical_summary.py`, `D/physical_summary.json`|冻结source hash、原生参数、contact摘要、q/dq差分分开|
|真实wait局部复核|`D/review_saved_waits.py`, `D/saved_wait_review.json`|三条真实预算行、真实binding；合成epoch包装，不是全review|
|CPU结果|`D/run_cpu.py`, `D/cpu_tests.txt`|最终22项通过，App依赖被阻断|
|工作树增量|`D/baseline.json`, `D/before/`, `D/source_changes.json`, `D/production_changes.patch`|本轮开始时的工作树，不是HEAD快照|
|交付检查|`D/delivery_checks.json`|语法、链接、diff、N19保留、HEAD/branch/index；无大raw哈希|

