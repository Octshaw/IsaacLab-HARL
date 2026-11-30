# S3-A｜正式移动 CR12 的执行失败、释放与跨机器人接手

2026-11-29 · SOURCE / DESIGN ONLY · `S3-A-NATIVE-EXECUTION-FAILURE-INTERFACE-GAP-ASSESSMENT-COMPLETE-AWAITING-GPT-REVIEW`

## 1. 结论与审阅范围

**现有 Authority 足以决定释放和失败配对，正式 Force Drive 缺的是向它交付一次安全结束的任务尝试。** 一台 CR12 在任务定位末拍仍未达稳时，当前会话消费其下一拍反馈后抛错。共享 callback 因而中断，整队停止，当前 D12 无法沿正常事务结束。即使仅拦住异常，现行移动 Camera 无法退役一个已绑定、从未 ON、无图像的请求，正式 Bridge 也只结算成功。三处要一起接通。

**建议 S3-B 只贯通一种有证据的任务级失败。** 选任务 ARM 定位按原合同到期且未达稳、源及物理保护持续有效的情况。在原绑定下完成可测的保持和相机收尾，然后在一个完整 D12 将取消及其终结性依据送进原事务。普通无数据取消仅 Release。有据的 Pair 终结由 Authority 同笔 Release 并记入当前 episode 的失败集合。继续使用原 OPEN、可行动作、Resolver、Claim 和奖励。时间到只证明本次尝试未成功，对该 Pair 整个 episode 的裁定还需要第 4、9 节的依据。

**首选 S3-C 是同一 App、同一 episode 的 r1/t2 → r2/t2。** 首轮沿用 `[0,2,3]`。仅在 r1/t2 的 ARM 段限制关节参考，使原 Scanner WORLD 定位窗有机会随真实反馈到期。r1 留在原站紧凑保持，r0 从 t0 接 t1，r2 从 t3 接手获释的 t2。三个机器人、四项任务、五个执行绑定。此选择有两个独立 t2 站位及 S2 时序支撑，接手全弧和失败当拍的物理占位仍待验证。无需先做另一轮正常四任务验收或完整 HAPPO 更新。

本报告的 S3 指近期 S1–S5 路线的动态执行失败阶段。仓库 `E:/Project/IsaacLab_HARL`，项目解释器 `C:/isaacenvs/isaac45_harl/python.exe`。起始只读 Git 显示 `main`、HEAD `a779f62ca667a04f9998eaeae4335cf244738444`，相对本地 `origin/main` 领先 7，index 和可见工作树干净。上一提交 `60993016` 为 S2 执行验收，当前提交已归档清理交接。清理报告第 12 节的六个未跟踪项是当时的快照。第 7、8、10、11、13 节登记的保留依赖、历史学习成果和原流精简边界沿用，本轮未作清理盘点或原流复验。S2、Phase B 仍为 CLOSED。[清理及 S3 交接](S2_POST_CLOSURE_APPROVED_ARTIFACT_CLEANUP_AND_FINAL_CLOSURE_REPORT.md)

下文 `E/` 指仓库根下的 `scripts/environments/`，`T/` 指 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`。行号按本次 HEAD。**源码**指已读取的当前调用关系，**历史 Native/CPU**引用相应版本主报告，**设计/估算**均未运行。证据入口集中于第 11 节。

## 2. 当前生产入口与 S2 继承边界

| 从入口到消费者 | 当前实际选择与证据 |
|---|---|
| CLI 与子进程 | `E/run_cr12_native_bounded_training.py:426–438` 由 `--surface-input` 及显式 H、request/owned wall 建 `natural_record`。R2 实跑使用同一 CLI 的 `--representative-preflight` 和 R1 冻结记录。`child:244–254,289–301` 校验输入并用 `contract_from_record` 重建代表性合同，进入 `NativeTrainingHost.start_episode`，外部分配分支 `update_count=0`。 |
| 合同重建 | `E/_cr12_m2_a_representative.py:89–103` 以文件名选择 surface、重建核对 frozen。`E/_cr12_surface_contract.py:25–105,198起` 的指定路径选择 Force、ARM/DEPARTURE 点到点、起步预算、后续 proposal 与 natural terminal。不能把改名的 JSON 当作已接入同一工厂。 |
| 静态域与真实 Runtime | `E/_cr12_native_bounded_training.py:37–88` → `E/_cr12_multi_robot_runtime.py:1741–1782` → `candidate_outer_steps`、`MultiRobotRuntime`、三台真实模拟 articulation 和 Camera。工厂预热冻结场景缓存时保留含 `positioning_contract` 的执行场景。`SurfaceContract.apply_c1:116–125` 实际走 `author_drives/apply_gravity`，函数名中的 C1 不能判断所用驱动。 |
| 控制与观测 | `E/_cr12_formal_servo.py:63–105,116–207` 为每机选 `NativePositionServo`，初始化读回 Force 类型/参数、清外部 effort。运行中唯一 owner（run、robot、当前 capture）顺序提交位置及速度目标、读回，下一真实源再核对两目标与零外部 effort。初始、运输、ARM、保持、离站和 idle 均走当前 owner。`_cr12_native_position_servo.py:17–53` 对部分提交封闭该 writer。 |
| 分配与规模 | `E/_cr12_multi_robot_runtime.py:1371–1388` 为 M3/N4 选 `MultiRobotLifecycleBridge`、`shared_m3n4` adapter。`E/_cr12_m2_a_representative.py:37–69` 在实际 OPEN 上观测 10/300 容量并附着原奖励观察器。执行来自解析后的 effective assignment。 |

定向核对 surface 的 SHA-256 为 `9c8906ee862500c4437775dac908906f4c706db1d808cdf0d9c2c03e5755bf51`，控制配置为 `cd0062804dc0018b2241109c5bf196a13ff217ec791d900d1186779210542f24`。前者选 `s2a_r5b_execution.json` 的 Pair/Station/主 IK、`s2a_departures.json` 与 `route_planner.json`；后者为公共六轴 Force、18 个运动臂节关重力、外部 effort 为零。配置中保留了早期诊断标签。正式用途以工厂选择、实际读回及 R2 验收为据。

R2 的历史 Native 完成顺序为 r2/t3、r1/t2、r0/t0、r1/t1，共 536 个完整 D12、53.6 业务秒。真实 RGB-D、WORLD 点云、正常 OFF、Authority Complete、精确交付、两层退役各 4/4，ACK=1，奖励 3.7856，原生禁止接触力峰值 0 N。包含离站的五段定位均达原稳定窗，每机双目标与下一拍反馈 6433/6433。正式独审通过，Timeline STOPPED、进程退出已观测，App.close 的 Python 返回未观测。此为外部指定的正常执行业务证据。S3 模拟失败、自主调度、真实硬件与 on-policy 学习效果均无本轮实测。[S2 完整验收](M3_N4_S2_B_R6_H_R2_NATIVE_FORCE_DRIVE_FULL_REVALIDATION_ACCEPTANCE_REPORT.md) · [执行层收口](S2_EXECUTION_LAYER_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md)

## 3. 历史生命周期能力与可迁移部分

| 版本及证据层 | 可沿用的事实 | 转到正式移动 Force 后的限制 |
|---|---|---|
| 10/09 固定底座 `shared_m2n1`，历史 Native | A 已 ON 的无数据取消，保留 Claim 实际退出，clear→R/receipt/退役，B 对同任务新 Claim、采集、C 和 ACK。上一次在 contact 检查停止的前缀仍成立。 | 专用 fixed-clear、peer park 与等待数据条件只在该 profile 生效。未覆盖移动 Camera 未 ON 的取消或当前 F。 [固定底座复测](../../202610/20261009/CR12_CONTACT_FRESHNESS_PRECISION_AND_HANDOVER_RETEST_REPORT.md) |
| 11/05 H2，正式生命周期软件＋CPU 执行模型 | 持续卡滞时 4.8 s 确认，5.0 s Release 并跨机新 Claim，12.0 s 完成；短暂停顿未错误释放。持久分配对照至 H 仍为 3/4。 | 简化 XYZ、模型停机和 drain；配对临时冷却及有限尝试，最终 failed-pair 均空。 [模型实验](../20261105/LIFECYCLE_STALL_RELEASE_REASSIGN_PILOT_REPORT.md) |
| 11/09 H2 移动设计，CPU 真实业务链＋设备端口替身 | 旧 DLS/Integrator/PoseMonitor 与理想反馈可形成 NO_PROGRESS。六个短 D12 中 5 binding、4C+1R、5 receipt，旧 binding 被拒；另用真实 Camera 类定位了绑定未 ON 的退役缺口。 | 设备替身和离散 FK 未证明移动 Native。该例的 0.5° 偏置、5 s、重试预算、强制退出及临时抑制不移植。 [移动 H2 核查](../20261109/CR12_H2_NATIVE_STALL_RELEASE_REASSIGN_PLAN.md) |
| 11/22 M3/N50 设计及历史学习事务 | 已区分正常 Complete 后接下一任务、超时关停和真正重分配。较早 bounded on-policy、Critic 和跨 K 事务有历史材料。 | 历史 N 系列、P1-B 的范围各异；normal Complete 和单独训练成功均未产生本次 Force 的 R/F。 [任务域与训练设计 §2.3、§3](../20261122/M3_N50_TASK_DOMAIN_AND_EFFECTIVE_NATIVE_TRAINING_DESIGN.md) |
| 11/25 S2-A，CPU 多机及局部 Native | 12 条名义合法边，外部 proposal 经原 Resolver/Authority；r0/t3 有局部真实扫描。共享 t3 占位、nearest 会车和目标被占有直接反例。其决策表已指出普通 R 与 F 的区别。 | 局部近目标 Native、历史速度档和离散路线不能签发当前同步物理接手。 [S2-A 集成、占位与失败传播](../20261125/M3_N4_S2_A_NATURAL_EXECUTION_READINESS_AND_INTEGRATION_REPORT.md) |

## 4. 当前定位失败怎样变成全队首错

**反馈和时钟。** 首运停车后需再观察 120 拍，接续运输使用真实停车末源（`callback:821–830`）。在相应的当前 ARM 接管边界，`MultiRobotRuntime._begin_arm:985–1008` 建立会话或 `retarget_positioning`，并把同一 segment 给移动 Camera 的 `start_positioning`。`E/_cr12_demo_reference.py:49–93`、`_cr12_reselected_control.py:64–113` 用实测 q0、当前 AGV、该 Pair 的唯一 seed/固定 WORLD 目标建 `ActualStartReference`。`MultiRobotArmSession.prepare:148–178` 从 `_cr12_standard_joint_servo.reference` 取得时间参数化的关节位置及解析速度，再由原生驱动执行。名义弧按实际起点、参考速度和加速度生成，另有 120 拍桥接、工作档桥后 1080 拍定位额度。正式模式使用 `PointToPointMonitor(PoseMonitor)`。旧 H2 按工作进展计步的模型和旧 DLS/Integrator 不在这条写入路径；正式 `standard_servo` 也不选旧 `TrackingDiagnostic` 作为决策器。

| 事件与阶段 | 实际生产定义与当前处置 | S3 语义 |
|---|---|---|
| 正常运动、正常等待 | 每个相邻源消费实际关节、速度和 Scanner；ARM/DEPARTURE 的到位以各自目标判断。运输、停车观察、idle 有各自合同；Camera 等待帧、OFF、D12 末拍仍有真实时间与保持。 | 仅在有定位进展义务的请求 ARM 评价本例。合法 NO_CLAIM、forced Continue、ACK/图形等待、安静保持或途中的正常慢速不产生失败。 |
| `DIVERGENCE` 与 `NO_PROGRESS` | `_cr12_pose_control.py:634–679` 对实际 Scanner 与同拍名义参考误差 >30 mm **或** >5° 连续 12 拍记前者。进入终段后每完整 1 s，`ρ=max(目标位置误差/容差,目标角误差/容差)`，若 `ρ>1` 且 `ρ>0.9ρ_start` 记后者。`PointToPointMonitor._tracking_condition` 对这两项只写 `tracking_diagnostics`。 | 保留原诊断供解释；单条或连续诊断均不能自行 Release。11/28 旧跟踪模式的 DIVERGENCE 首错不能推导本模式也会在该拍停止。 |
| 普通定位失败候选 | 原终段 ≤2 mm、≤0.25°、最大实测 `abs(dq)≤0.01 rad/s`，连续 ≥121 个真实样本且跨度约 1 s；末拍先判断达稳，再在未达稳时锁存 `TIMEOUT / No complete stable arrival window`。 | 只识别这一个来源、ARM 段、完整预算及真实末次反馈，并核清该 Pair 在本 episode 的唯一执行方案确已按合同耗尽。建议以类型/原因及 segment、步数判别，保留原异常细节。仅有普通未完成，原因不足时，不给 F。 |
| 空间暂阻 | `_preclaim_validate:865–879` 对 routed 场景只查当前源，不先证明接手路线；`_begin_route:902–933` 待 Claim/必要离站后按当前 peers 编译，可能 `start_blocked/goal_blocked/no_roadmap_path`。运输中联合候选也可能被拒。 | 不发受拒目标，不将一次占位或离散路线拒绝记为 Pair 终结。当前没有受保护的活动路线暂停/续行合同；若本例遇到此阻断，按原保护记录有效前缀，不加入交通调度。 |
| 安全及工程错误 | 实速超 2.0 rad/s、禁止接触、工件/跨机几何、挂载/源/时钟失真、partial setter、getter/owner 不符等保留硬保护。相机后端/资源、初始化、配置、软件异常、日志/交付失败等有独立错误路径。 | 维持已有保护、首错与必要关停。未能建立可信保持或来源时，不能宣称团队可持续。不能把越出受控步数的另一种 `TIMEOUT`、Camera `POSE_TIMEOUT`、请求/owner watchdog 或离站超时套用本例。 |
| H 与行政预算 | Bridge 在整 D12 的 H 可发布 TIME_LIMIT/truncated、保留绑定并走终态历史 ACK；wall、资源、关闭预算按其自身合同处理，可能留下不完整前缀。 | 既不据此释放/记 F，也不把 H 的 ACK 当作业务成功。R2 配置启用 `soft_resource_wall`，仍有正常 W8、实际交付尾段和关闭保护。 |

**异常的准确位置。** `MultiRobotRuntime.callback:784–846` 先取得全队同拍源、各机目标读回、接触、实测/相邻几何与 source receipt，再按 slot 调用 `adapter.observe_arm → MultiRobotArmSession.observe:207–255`。该方法检查 `command_id=feedback_count+1` 及下一 Physics 时钟，先增加计数、清 `pending`，再把实测 Scanner、dq 与参考/目标给 monitor。末拍异常写入 `last_feedback/positioning_failure`，`stop(exc)` 锁存 session failure，发 feedback 后重抛。此时本机有末命令反馈，尚无已确认的取消保持或 Release。

异常可在 r1 处打断 r2 本拍的 session feedback 和随后 `bridge.observe_interval`。`E/_cr12_sequential_legacy_runtime.py:299–309` 的 callback 捕获 → `MultiRobotRuntime.fail` / `_cr12_carrier_reference_runtime.py:609–653` 锁 `first_failure`、关闭写与进入 failed closeout。主线程 `after_outer_update:1353–55,1502–05` 转 `bridge.fail`；若原发为主服务/D12 异常，也在该层直接失败。`MultiRobotLifecycleBridge.fail:614–639` 保存 partial intervals/bindings/pending，abort 原奖励 admission、通知学习 owner、关闭 writes、`facade.fail_pending_step`。提交 Authority 后发生的 bookkeeping 错误另走 poison/保留收据。Host `pump_to_pause` 见首错停止。**最小修改点是反馈已验证、尚未把普通任务结果升级为 session/全队异常的边界。** 事后清 first_failure 或吞掉整段 callback 会遗漏同拍 peer 与 D12。

## 5. 只结束旧请求，保留全队真实状态

下表从失败确认排列到新 Claim。前四行之间可跨多个 D12。若本块末尚未准备好，保持 Claim，按真实公共时钟正常结算 Continue；不能借关闭 App、逻辑 reset 或填造末拍来完成交接。

| 边界 | 可直接利用的行为 | S3-B 需要交付的证据和窄接线 |
|---|---|---|
| ① 确认本次执行失败，旧 owner 仍在 | 原 monitor 以实测反馈给出最后有效步、位置/姿态误差、速度、收敛窗口及原因；驱动侧已独立核对双目标和零外部 effort。 | 在原 slot 保存不可变的绑定、run/episode/claim、segment、q0/原目标、来源步时、上笔提交/两次读回及实际 q/dq、诊断与原因。保持 monitor 的失败记录，仅将符合第 4 节的结果转入本地收尾。重入同一事实不再生成一次失败。 |
| ② 受控结束运动，仍由旧绑定写 | `_dispatch:1032–1084` 在同一个 Physics 边界收集所有机器人的候选，共查实际/候选、投影及工件几何后逐 slot 提交。下一拍分别核对。`require_task_write/require_idle` 区分当前 Ak（已准入的执行事务）下的绑定和空闲权限。 | 本例使用已在提交的固定入段关节参考和零目标速度作取消保持。每拍核实实际关节/速度、基座/Carrier、保持参考、源、接触、候选几何及前一笔双目标；过渡到退役时本机 command/pending 清且最后一笔有下一拍反馈。显式产生带当前时钟的取消保持事实；`_physical_boundaries:1226–1235` 目前的 `last_hold` 是扫描目标保持，`_begin_block` 的 `hold_verified=s.source_valid` 也不能证明取消保持。按原保护的适用部位复用，无新增通用稳定等待。 |
| ③ 关闭当前请求的成像权并消除数据竞态 | `_cr12_multi_robot_camera.py:133–180,250–277` 已区分 bound generation、active ON generation、当前帧 ID、pre-ON 状态和资源错误。`SingleViewRequest.cancel/accept_frame/observe_close` 对当前有效数据保有 custody，取消与新鲜数据竞争时保留 acquisition。 | 本例在任务 Camera ON 前。将末拍真实 tick 从 MOVING_OFF 接到取消/关闭，勿让下一取消保持拍继续按旧定位时钟报警；后续按真实 close 时钟和原预算观察。需要**该绑定代**的产品确实 OFF/接收暂停、从未为该请求开启、无当前数据/待发布事件或在途回调、实际独立 OFF 观测及设备健康。旧 ON 窗口、预热帧、上一代 OFF/快照均不可代替。正常 `accepted_window_v1` 需要已接受 custody；沿用一般无数据关闭合同的独立机会（目前 30 次、末 6 次 quiet）时只计真实机会。真实错误仍保留；有数据时绝不发无数据 R/F，转原有据的 C 或适用的 C+U/错误处理。 |
| ④ 在整 D12 提交任务结果 | 现行 `after_outer_update:1433–1462` 只找 `SUCCEEDED_OFF` 和 `STOPPED → complete_request`。`complete_request:275–280` 要求先真正到过目标；`joint_pending` 是运行时证据，不属于 adapter 边界 DTO。 | 在正常 main owner 按相同边界收集已就绪的取消和成功，关闭这些槽的任务写，按 robot 序取得相机证据 revision/guard，在 guard 中基于已复制的同拍源和锁内证据验证保持、无 pending、当前代 OFF/无数据、身份和无新发布，再 `record_pending`/一次 finalize。可以与另一机器人 C 同块。未就绪时不创建业务 pending，保持/peer 写和完整 D12 照常。无法取得可信安全事实时按原保护处置。 |
| ⑤ Release 与两层退役 | `ack_authority_deliveries` 检查 owner、任务结果、facts consume token 与 Authority receipt；Bridge 先 Camera retire，再 `adapter.retire_request`，之后才完成 facade 并开启下一块。 | 旧 task owner 只由 Authority 清除。用精确 R receipt 退役该 Camera 代和 Adapter binding，记录取消且无产物，切换 slot 写权限；C 仍按原 RGB-D 导出。迟到的旧 q/帧/回执按 owner、claim token、goal/capture ID、generation、原窗口和源步拒绝。收据、Release、Camera 退役、Adapter 退役分别有序可查；退役后不能再写旧请求。 |
| ⑥ 保持真实占位，允许下一合法任务 | `enter_idle:282–296` 锁存最后已提交参考、零速、真实末反馈及退役证据；`begin_transport_hold:298–323` 从当前实测 q 接管下一任务。`_begin_route:902–975` 在新请求已 Claim 后，若原运输包络是唯一不满足项才调用既有非零离站，达稳再编路。 | 增加“已安全取消且精确退役”的会话入口，复用 idle 及新任务 handoff，不伪记 `REQUEST_COMPLETE` 成功。失败机保持实际基座、臂、碰撞及真实占地；其余合法任务仍可领取。本例 r1 原地保持，另外两机可能需各自正常离站，不要求 r1 撤离、回零或隐去。保持不足/路线被占则记录，不以逻辑 Release 签发空间净空。 |

**设备端实际阻断。** `E/_cr12_camera_capture.py:432–505,508–529,1137–1224` 中绑定先于 ON；`eligible_to_retire` 用当前活动 `_request` 检查 ID。移动 `retire_request` 会取真实 `_snapshot`，缺图即 `camera_rearm_custody`；新 Claim 还把退休代数与 `len(_retired_captures)` 比较并核对上次 receipt/custody/像素哈希。`request_off` 会复用已有 `_off`。`MultiRobotCameraTeam.boundary_facts:250–277` 把任一 `request.failure` 算作设备不健康。因此本例即使 r1 以后不再接单，若退休的 CANCELLED 仍污染无绑定机的 health，下一整块也会在 Adapter 的 `idle_boundary` 被拒；运行时 OFF 轮询还可能因相同错误抛出。最小改动是给**请求退役**区分两种记录：C 保留原 custody 和复核，R 保存当前代无数据、实际 OFF、保持证据和 R receipt。重用资格按请求代数、结果和原 publication fence 检查，保留早先所有成功图像。业务取消可与设备仍健康并存，后端错误不可被取消清掉。

## 6. 从执行事实到下一 OPEN 和学习事务

1. **送入事实。** `T/assignment_cr12_execution_adapter.py:373–400,436–518` 已支持 `outcome='cancelled', acquired=False, custody=None`，验证 active binding、新鲜源、块末持续保持/OFF/健康/无数据；`shared_m2n1` 的特殊 clear 条款不施加给 `shared_m3n4`。但 `_validate_report` 只返回 C、forced R、U。`T/assignment_event_profile_runtime_domain.py:1427–1449,1599–1603` 原始构造给 `terminal_pair_failure_signals` 全 false，替换时亦只接上述三项。**建议**在 typed CR12 pending/report 增加可选终结依据，并在同一生产校验/预重置事务映射当前 robot-task 的 F。纯取消留 F=false；F 在 Authority 的推导中已含释放请求，不再提交第二个 Release 事务。`T/assignment_lifecycle_authority_runtime.py:603–663` 的 `EnvironmentExecutionFactsProducer.build_facts` 已原样消费该布尔张量 [E,M,N]，无需扩写 producer。兼容现有 model report 和旧 CR12 成功/取消调用方，防止仅凭字符串或配置标签置位。
2. **提交 Authority。** `assignment_lifecycle_transition_contract.py:969–1005`、`assignment_lifecycle_transaction_runtime.py:1560–1598,1662–1737` 要求 C/F/R 对应转换前实际 owner，同一 Pair 不能 C 与 F 并发。`new_failed_pairs = F & ~prior_failed_pairs`，`updated_failed_pairs = prior_failed_pairs | new_failed_pairs`。F 参与 `release_request`，Release 后 owner=−1、任务 AVAILABLE 且未完成；只在未完成且该任务所有实际机器人都已 failed 时转 TEAM_INFEASIBLE。失败不等于机器人 U。当前 episode 的发布状态跨 D12 保存该位，新 episode 的 reset 初始化清空。成功只按 C 增加计数。绑定身份和 F 应在终态逻辑重建前的历史收据中审阅。
3. **重开决策。** `assignment_event_policy_evidence.py:621,901,947–964` 从当前 publication 得到生命周期状态、累积失败、物理问题和观察。`assignment_event_policy_decision.py:569–579,632–649` 只允许需要分配、任务可用未占有、名义可行且未 failed 的边；有合法任务的可决策行 DVM=true。执行中的行为 forced Continue，等待/不可用/无候选行为 forced NO-OP。有任务可选时主动 NO_CLAIM 和被迫 NO-OP 要分开记。某一 Pair 的 F 对其他名义可行候选没有自动排除作用，其他 owner 的占用仍然有效。
4. **重新绑定。** `MultiRobotLifecycleBridge.begin_block:258–391` 从当前 OPEN 的真实 mask、DVM 取得 raw/decoded proposal，原 Resolver 同一 publication/window 解冲突，`assignment_event_proposal_adapter.py:582–607` 独立判识 `FAILED_PAIR`；winner 才取本机同拍 preclaim、Camera readiness。在既有 Claim/effective assignment 上由 `_builder:216–229` 绑定 Camera 和执行 slot，严格区分 proposed / effective / actual 写入。Adapter 以 binding 对象、Claim token、出生版本、run/episode、goal/capture ID 及 receipt 匹配终态；Camera 还按 generation、回调窗口和锁排除旧代，单独的 App attempt_id 不区分同一任务的两次尝试。`used_task_ids` 和 Camera 已绑定任务列表只是本机历史限制；普通 R 在 Authority 上不产生 F，移动设备当前仍有拒绝本机同任务再领的约束。本案例每个机器人只执行此前未执行的任务，无需实现同 Pair 重试。需要验证失败机获准领取其他合法任务时的无数据 rearm，不能通过把该机标 U 来掩盖缺口。
5. **奖励与 transition。** `E/_cr12_multi_robot_bridge.py:438–457,517–585` 要求同一共享时钟有 12 个连续真实 intervals，先取 pre-reset Critic 物理快照，在 guard 内一次 finalize，再由原 Ledger 结算并 ACK 交付，双退役后 `finish_pending_step`。`T/assignment_cr12_learning_contract.py:190–253` 用 admission、Authority receipt、consume token、transition key 和实际业务时长计算 `team reward = ΔN_complete − 0.004 × Δτ_seconds`。普通继续、纯 R/F、重领在没有 C 的 D12 均为 −0.0004；同块另有一个 C 则 +0.9996。F/R/新 Claim 均无独立奖惩。`_cr12_nearest_reward.py:50–86` 在 surface 每块结算，额外 `next_open` 记录只为非终态且有 C 的块产生。R-only 的下一 OPEN 用真实 `m2_block_begin`、publication 身份及前块 receipt 对照，不应把缺该辅助行解释为丢槽。
6. **学习接口的边界。** 正式 surface 是 `on_policy=false`，没有 actor 样本或 optimizer。独立的 bounded 路径在 `E/_cr12_bounded_continuous_training.py:42–86,133–149` 用真实 DVM 对应的行为 raw/logprob/历史 mask、Resolver effective、同块奖励及下一个 decision 调 `owner.append`；非终止块保留同 episode，真实终止/截断按原 terminal 规则。`T/assignment_bounded_policy_representation.py:228–245` 的 robot_valid/task_valid 由实际 3/4 投影到 10/300，`assignment_bounded_policy_actions.py:184–195` 将容量 NO_CLAIM=300 映射回实际 N=4 再解码为 −1；padding 不参加实际 Pair 判定。`assignment_bounded_policy_history.py:259–365` 以唯一键接受完整块，forced 行不贡献 actor 选择，完整块仍给集中 Critic。S3-B 值得做一次短 CPU 事务核对以防丢槽；完整 K、GAE、HAPPO 更新和 checkpoint 都无需作为机制验收的前提。

**现在丢在何处。** 现状普通超时先 abort 未结束的 admission，部分已执行 intervals 不能冒充正常槽。若只加入 `record_pending(cancelled)`，Bridge 在 `_finish_block:557–567` 取 `receipt.pending.custody.metadata`，`MultiRobotRuntime._save_delivery:1239–1267` 又取 `custody.rgba`。这时 Authority/reward 可能已提交，但交付、退役、facade finish 和后续 Collector append 尚未完成。`finish_block:474–483` 报 post-authority bookkeeping failure 并 poison；这是必须保留的工程异常，不得事后 replay finalize、补写一条 C 或重复结算。修复应在原成功/取消分派处理根因，按 binding 计回执，按不同任务的 C 计完成。正常 R/F 对该块本身不构成 terminated/truncated。

## 7. 按当前生产消费者分类的差距矩阵

A 为可直接复用，B 为机制已有、该组合尚缺实际运行证据，C 为已有实现上的具体接口缺口，D 为目标所需但尚无生产实现的能力，E 为此次范围外。表中验证均指后续建议。

| 机制与当前关键符号 | Force 正式消费者 / 历史依据 | 类 | 具体缺口与最小处理 | 最小验证及对最终案例的影响 |
|---|---|:---:|---|---|
| 真实源、双目标、反馈及联合几何，`FormalServoTeam`、`NativePositionServo`、`validate_team_candidates` | 正式每拍；R2 正常 3×6433 | A | 复用 owner/两 setter/getter、零 effort、真实相邻源、实际/预测/候选及已有停止保护 | 原错位时钟/部分提交仍拒；S3 逐笔封口及机制范围同 R2 |
| 点到点监视器、局部失败分类，`PointToPointMonitor`、`MultiRobotArmSession.observe` | 两种诊断被消费为观测，末拍失败现向外抛；R2 达稳、旧 H2 的不同监视器 | C | 给“任务 ARM 原期限未达稳”独立结构化结果，保留原 TIMEOUT 和完整末次样本；其余异常原路处理 | 末拍正/负例、正常慢速和等待无误判、安全负例；否则故障拍切断全队 |
| 任务级取消保持，旧绑定仍负责写、空间不变 | 已有扫描目标保持及成功后 idle；H2 仅替身取消参考 | D | 在现 session 内增加取消这一控制目的，记录固定参考及其持续实测，至 D12 可交付；按原 source/geometry/owner 约束消费新增目的 | CPU 跨中间拍/D12 的命令、peer 与 pending；Native 才能证实真实保持 |
| 共同 dispatch、idle、从当前源非零离站 | `_dispatch[_waiting]`、`enter_idle/begin_transport_hold/start_departure/resume_transport`；R2 r1 正常 t2→t1 | C | dispatch 与离站算法可复用；会话进入 idle/接不同合法任务的原前驱只有成功。纳入精确取消退役，续接真实样本 | 失败机可 idle 并在合法场合接其他任务，peer 保持源序；不建强制退出 |
| Camera 当前代无数据取消、无图退役及 rearm | 请求 FSM 支持 cancel/race；移动 `eligible_to_retire/retire_request/preclaim_readiness` 走 ON、图与 custody；固定底座及 H2 证据见 §3 | C | 复用独立 observer、锁/修订、ID 与精确 receipt；增加 pre-ON 代的 OFF/drain 及无图退役记录，保留旧代图和真实错误 | 当前代/前代、晚帧与并发负例、同机下一合法任务；此处未闭合不能提交安全 R |
| Bridge 的 D12、交付与双退役 | `finish_block` 正式只消费 complete；R2 4C、旧 H2 替身 4C+1R | C | 同块分别收 C / 安全取消，单次 guard/finalize，R 只记取消收据，关闭/退役确切绑定 | 混合 C+R、R-only、提交后失败不回滚/重复；保证其他机器人可推进 |
| 执行事实到 F，`_validate_report` → Domain | 普通 R 已建模；正式 typed report 无 F 出口；原 Authority CPU 合同已有 | C | 最小扩展类型化证据和 domain 替换字段，一条事实对应一格，普通 R 仍无 F | 精确 owner、F 增量一次、跨块留存并在 reset 清；否则旧 Pair 仍可在业务 mask 中出现 |
| Authority、Event eligibility、观察、mask、Resolver/Claim、容量表示 | 正式已消费；S2 真 Claim/Continue/Complete、CPU F/普通 R、历史有跨机 Claim | A | 沿用旧发布和有效分配，保持 nominal feasible 与动态 F 分开；没有新的生命周期状态或分配器 | 用真实域重建下一 OPEN、合法 peer、实际 valid 行与有效绑定 |
| 同一 t2 的跨机新路线、非零离站、定位及真实成像 | 有两个主方案、原 planner 及生产执行器；S2 证明两机首任务，S2-A 提供占位反例 | B | 具体 `r0:t0→t1`、`r2:t3→t2` 与 r1 真实紧凑保持的组合未获当前 Force 验证 | 针对这两段核查并发几何，最终一次 Native 验证；物理不可接则保留阻断 |
| 原 reward、Collector、集中 Critic | external 消费原 Ledger；bounded 训练分支已有 collector；历史训练和正常槽各有其范围 | A | 算法不改。把 §6 的有效整块交付给现有消费者；external 收据不能算学习样本 | ledger/slot 键、ΔC、业务时长、forced/DVM/critic 同槽短 CPU 对照 |
| 受控定位参考限制 | 正式生产 `session.prepare → FormalServoTeam.prepare` 有插入点；旧 H2 使用别的控制路径 | D | 在显式 S3 案例里仅对一个 Pair 的任务 ARM 限制送驱动的参考；原广播、目标和监视不动 | CPU 证明仅参考受影响，Native 核对实际发出值、实际 Scanner 和原末拍 |
| 独立审阅、配置身份及运行结论 | R2 独审按仅成功/四退役重建；父子工厂及部分 reviewer 用 surface 名单/文件名前缀 | C | 新候选要沿用 Force 合同并显式可重建；审阅独立认出取消、不同 attempts 与 F/下一 OPEN，保留成功专用合同 | 原证据与 S3 小型正反例可区分；最终可独立判成功、局部现象、保护首错或 H |
| 交通调度、在线 Station/IK 替换、同 Pair 重试、故障诊断、M3/N50 补域、调增益/提速或改 HAPPO | 历史探索与更长期研究 | E | 不列入 S3-B | 不作为本例前置条件 |

## 8. 最小 S3-B 实施与验证建议（待审）

建议作为一条从真实反馈到下一 OPEN 的变更审阅。生产共用模块的默认行为继续执行 S2 正常合同，受控扰动只在显式 S3 实验输入启用。无需引入新的 Authority、超时数值、重试策略或调度服务。

| 实施边界 | 具体改动与复用 | 最小 CPU 验证（建议，均未执行） |
|---|---|---|
| 运动、运行时与结果生产者 | 在 `_cr12_demo_reference / _pose_control` 保留诊断及末拍失败，必要时只给现有两个 TIMEOUT 原因可区分的结构化来源。`_cr12_multi_robot_control / _multi_robot_runtime` 在已配对的真实末拍产生当前 binding 的任务结果，原 session 接手保持/write/feedback 及接 idle。把取消保持这一目的纳入现有合法 phase、source receipt、station/几何检查、加速度 scope、Camera tick 和独立数值消费者。不能把它伪装成扫描达稳、禁用 guard 或先清 binding。 | 用同一正式工厂及参考生成器，正常/短暂偏离恢复、加限制仍在原到期末拍才失败为一组。给相邻时钟错误、实际超速或部分第二 setter 的反例，均应原路停止。覆盖故障发生在块内及块末、r1 反馈后本拍 r2 仍消费和全队下一写各一次。用实际错误来源区分 ARM 与 DEPARTURE。 |
| Camera 及 Adapter/Domain | `_cr12_multi_robot_camera / _camera_capture / _single_view_capture` 把一次可控业务取消与设备错误分开，复用绑定、真实 OFF/独立 observer、ingress 窗口、revision 与 guard。扩展 `assignment_cr12_execution_adapter / assignment_event_profile_runtime_domain` 的 typed 终态证据和 F 映射，不接任意外部布尔量。 | 优先打通本例的未 ON 取消，保留已 ON 路径现有的关闭及竞态处置。真实 Camera/请求类配小设备替身，标明证据层；同代已绑未 ON 可以凭证据无图退役，前代的 OFF/快照不可复用；有效帧竞态/迟到回调、活动发布和资源错误不可签无数据收据。取消后同机可为**另一个合法任务**重新 preclaim；普通 R 无 F，确证失败只增加原 Pair，跨 episode 清零。 |
| 共同 D12、交付及学习边界 | `_cr12_multi_robot_bridge._finish_block` 承接本机取消的集合及依据，其他绑定照原报告；复用 `_active_outcome`、一次 Authority 事务、post-commit 故障保留、原 Ledger 和 facade。`_save_delivery` 仅在有真实 custody 的 C 导出。取消也要把精确 receipt 交给 slot，分别记 attempt/outcome 与成功 task history。 | 用生产 Bridge/Adapter/Authority 构造几个完整 D12，覆盖 R-only、R/F 与同块另一 C、下一真实 OPEN 的合法/被屏蔽边、新 Claim 和同任务唯一 C。旧 binding 迟到 C、重复交付及退役后写入应拒。一次短 bounded 采样/append 核对 pending、receipt/transition 键、actor 行/历史 mask 和集中 Critic 数量；带时限的负例保留原截断与 pre-reset 数据。无需运行优化器。 |
| 候选选择、路线和独立审阅 | 在 `_cr12_surface_contract`、`_cr12_m2_a_representative.contract_from_record` 显式登记派生案例，保留 Force、起步、位置/离站合同及输入冻结；父监督/独审当前在 `run_cr12_native_bounded_training.py:410`、`_cr12_multi_robot_review.py:346` 按 `s2a_` 识别自然终态，按显式案例选择同一正常终点。沿用已有固定外部 followup 接口。 | 静态重建父/子/审阅所用同一候选（含扰动与正式工厂间传递），用 §9 同步名义片段核对现有 planner、两条 continuation、离站、源几何及末臂姿。仅验证变更的反馈/退役/业务读者和这两条空间链，无需恢复全量 Journal。 |

独审有三处可重现的成功专用假设。`E/review_cr12_formal_servo.py:251–279,379–452` 按原名义 q/dq 复算提交，拒绝 monitor 已失败后的新写，也以 hard_failure 判断完整性。S3 模式独立重建**原名义参考、受限后的提交参考及真实反馈**，只允许该已结束任务在持有旧 owner 的取消保持权限下继续写。`E/_cr12_multi_robot_business_review.py:300–309,562–642` 从 feasible/occupied/completed 推导合法性并要求 released 全假、receipt 全为 C。`E/_cr12_surface_delivery_review.py:52–60,115–139` 按 task 去重所有收据，并把每张收据算正奖励；`_cr12_multi_robot_review.py:404–408` 固定四次退役。S3 的 Bridge 应在 `outcome_summary:467–472 / m2_block_complete` 输出与绑定关联的 F 输入和 Authority 的 new/updated 位（当前只导出 C、released、owner 等），与同一事实 token、receipt、下一 OPEN 的源 publication 对齐。读者应从真实末次执行与收尾事实独立重建 active/已释放 owner、累计 F、下一 OPEN、五个 binding 的出生与双退役，四个不同 C 才匹配图像和正项；检查 R 行没有产物。保留真实保护首错、异常前缀和原 S2 验收逻辑。无需给所有历史审阅器泛化新模式。

## 9. 首选 S3-C 实验（仅设计）

**同一 App、同一 M3/N4 episode，从正常三机初态出发。** 读取 R2 同一 CSV/WORLD 目标、12 个主 Pair、主 seed、三机 Force 和公开工作档。外部首轮 `[0,2,3]`，后续固定提案 `[1,null,2]`：r0 在 t1 可合法领取时选 t1，r1 不提新任务，r2 在 t2 可合法领取时选 t2。沿用 `begin_block:300–346`，所请任务在当前行不可用便不给该任务的 proposal，busy 行仍执行 forced 行为，不绕过冲突、preclaim 或合法性。这组固定值本身不能写 Release/F 或让接手者越过 owner。`r1 的 null` 只描述本案例外部选择；原 Pair 被排除须查看真实 mask 与 F，失败机能接其他任务另由上述 CPU 事务核实。

### 扰动与终结依据

仅对当前 episode 中 `r1/t2` 的 `segment_kind=ARM, phase=ARM_POSITIONING`，在 `MultiRobotArmSession.prepare` 产生原 `joint_reference` 后、进入 `FormalServoTeam.prepare → NativePositionServo.prepare/commit` **之前**，将送驱动的位置参考固定为本次 ARM 入段实测 `segment.q0`，速度参考为零。从刚完成运输和停车的入段边界开始，避免在弧中突然截断。限制对该 Pair 的任务定位持续有效，离站、其他任务和其他机器人保持原参考。当前 `FormalServoTeam.prepare(reference=...)` 拒绝给活动 session 外插控制，因此接在 task 的参考生成返回处；不直接调用 articulation setter。旁记同一 binding、原/实际发送参考、实测 q/dq、Scanner、目标和源索引。任务本体、主 IK、监视器的名义 FK 与固定 WORLD 目标均保留。

由真实驱动和传感状态决定后果。即使机器人很好地跟踪了受限关节参考，Scanner 也可能一直远离原 t2 目标，无法形成原稳定窗口。原终段末拍的 TIMEOUT、全程反馈、末次安全状态以及**唯一主方案在本 episode 的持续执行限制下已实际耗尽**，共同支持将该次失败评为 Pair 终结。注入器只产生执行输入，不接收据、Authority、mask、达稳或 Camera 写入口。失败分类器依据可信的、绑定关联的实测失败/执行合同，不读取“应失败/应释放”的实验标志。未观察到预期失败则 F 仍为空；非受控自然失败如果缺少持续性或方案耗尽依据，只能按实际事实处理，不能据一次偶发未达稳推断永久不可行。

### 站位与空间条件

`s2a_r5b_execution.json` 的 `complete_allowed_set` 为 3×4；任务 t2 的 WORLD goal SHA-256 为 `0210734a6f953b69f4aec377d29e9e7d1945eae00200f6e8e04dc5d37c7e7d28`，跨机目标相同。r1 和 r2 各有一个主站位及对应 IK seed。以下为 WORLD / AGV link origin 的 XY，单位 m，站高 0.053 m。

| 工作及真实占位 | 几何依据与剩余条件 |
|---|---|
| r1 从初站到 t2 后保持 `(−2.520746, +0.874992)`，yaw −0.262266 | R2 已实际走到该站，扰动选择入段紧凑臂姿。r1 的 AGV、Carrier、所有臂节和 Scanner 一直保留在 stage；是否真正紧凑以源样本和碰撞形状为准。 |
| r2 从 t3 `(+1.223148,+1.529660)` 接 t2 `(−1.201797,+1.655964)`，目标 yaw −1.571263 | r2/t3 正常首任务 R2 已完成，r2/t2 有 execution map 和历史 CPU 首路准备。两个 t2 站中心距 **1.532822 m**。原 planner 的移动半径约 0.680168 m，入站末点需实测 r1 的 peer 盘半径小于约 **0.85265 m**。北侧名义直连长约 2.42823 m，其起点与工件扩张 AABB 的余量仅约 **6.49 mm**。这是圆盘/包围盒算术，不能充当实际间隙、完整路线或手臂接手验证。 |
| r0 从 t0 `(+1.120943,−1.845854)` 接 t1 `(−2.540619,−0.969190)` | t1 目标距 r1 保持站约 1.84429 m，按同一圆盘检查看 r1 当时半径是否小于约 1.16412 m，再查当时的 r2。原 roadmap 的西南角可作为候选绕行几何。r0 仍须从真实已完成 t0 的臂姿、r2 从真实已完成 t3 的臂姿，按原 measured envelope 决定是否需 `r0_t0/r2_t3` 非零离站。离站达到 waypoint 后才按那一拍实际 peers 正式编路，定位/扫描的全臂姿、法兰/Scanner 对工件及混合候选另验。 |

上述算术据 `scene.json`、执行图、`E/_cr12_point_to_point.py:45–123`。`peer_disks` 从实测 AGV 中心、各 body 碰撞角点及 Scanner 计算；`select` 对路径、端点、工件及同伴作阻挡检查。旧 S2-A 参考中展开在 t2 的 r1 半径曾为 1.711663 m，足以挡住 r2→t1；旧折叠初态样本约为 0.680168 m。本例依赖紧凑保持，此差别要用本次真实源复核。同期 r0/t1 和 r2/t2 的运输及伸臂还须同时落在既有联合几何许可内。这里没有在新起点调用生产 planner 或做轨迹回放。[历史被占目标的小型回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_s2_a/external_r2_t1_geometry.json) · [历史首路来源](../20261125/M3_N4_S1_R1_POINT_TO_POINT_ROUTE_INTEGRATION_AND_EXECUTION_READINESS_REPORT.md)

不选 t3 是有实据的。S2-A 中 t3 前任原位时六种换机排列均 `goal_blocked/start_blocked`；r0 与 r2 共站，r1 邻站也在占地内。前任改停 t0 后六种静态规划才有路，并没有真实撤离/接手。nearest 首轮 `[3,2,0]` 有 r0/r2 运输中的车体联合候选拒绝（旧参考首拒 5580），外部首轮后恢复 nearest 也曾出现 r2/t1 目标被占。t1 三机目标站相同。本例沿用已验收首轮，选择站位真正分开的 t2，不需要为失败的 r1 引入撤离轨迹。[S2-A 路线与占位对照](../20261125/M3_N4_S2_A_NATURAL_EXECUTION_READINESS_AND_INTEGRATION_REPORT.md)

### 同一 episode 的预期业务顺序与预算

| 阶段 | 应对照的事件/事实 |
|---|---|
| 发出旧 Claim | 记录三行原 OPEN、proposal、effective assignment 和三机 binding。r1/t2 自然运输、驻稳，进入真实 ARM 后才启用限制。 |
| 团队继续工作 | R2 正常参考为 r1/t2 在 Physics 2363 开始定位，r2/t3 在 2882 交付，r0/t0 在 3782 交付。若入口与名义弧相同，r1 原期限估算 `2363+496+120+1080≈4059`，晚于两项首任务交付。r2 完成后可在 t2 仍被占时合法不领并实际 idle；r0 在下一合法 OPEN 接 t1，预计在失败确认前后有真实离站/运输/定位动作。应给出故障尝试中及确认/收尾两侧的 peer 源步、绑定、命令和反馈；空转时钟不算有效工作。 |
| 旧尝试安全终结 | 实测未达原稳定窗且命中原末拍 → 请求进入受控保持 → 当前绑定 OFF、无数据、无 joint pending → 整 D12 由原 Authority 提交 F 并释放。逐项记录来源步、占有变化、receipt 和两层退役。首个可用 D12 由实际 OFF 收尾决定，约 4059 不是 Release 预约时间。 |
| 跨机接手 | 检查下一 OPEN 上 `failed[r1,t2]=true`、r1/t2 mask=false、t2 仍未完成，r2 合法可提。若 r0 正占 t1、t0/t3 已完成，则 r1 的最后一条候选 t2 因 F 被屏蔽，故 DVM 可为 false。要同时对照 Claim 前该 t 的 AVAILABLE、owner=−1、两机 nominal feasible、F、DVM 和 mask，不能把整行 NO-OP 或新 Claim 后的占用当作 F 的证据。按原 Resolver/Claim 生新 token/goal_id/capture_id。记录实际 r2/t3→t2 出站源、r1 占位、规划器选择及实际运输、原 ARM 监视窗、fresh 同帧 RGB-D、WORLD PLY、正常 OFF 和唯一 t2 C。失败 r1 保持原位，其后续回调不得污染新 Claim。 |
| 业务终态 | 同一 episode 内四个不同任务 C、一次无数据 R、一个新 F；五个 binding 的 exact receipt、各五次 Camera/Adapter 退役（其中四次有扫描）。每块唯一事务与原奖励，四任务无 owner，`terminated=true, truncated=false`，业务 ACK 一次。列实际 makespan、奖励、资源关闭和独立审阅范围，实际中止则报告各自到达的边界。 |

H=12000、120 Hz、D12=12 可先作为**待审预算候选**，相当于 100 业务秒、1000 个事务。`LayoutBTrainingScenario.request_limit/execution_contract` 所在 `E/_cr12_layout_b_scenario.py:316–345` 当前按 H/12 给每机 1000 个请求名额并派生 Carrier/关节/getter 上限。此例只需每机 `[2,1,2]` 次，五笔绑定，沿用各自独立的 task 历史。图形和 OFF 还有各自实际团队 4800 上限及原 W8 等，不宜把五笔尝试误算为五次成功扫描或机械地扩配额。S2 正常实际使用 6432 个业务拍；本例增加一个用尽定位窗的尝试和两条不同接续，不能拿 S2 剩余拍数证明足够。按现有速度/加速度和西南角折线、北侧直连作量级估算，两条接续运输分别约 4.3k、2.25k 拍，另计离站/ARM/实测达稳、成像、OFF 和事务尾段。后续可先用原编译器按当期占位核对哪条并发链最晚结束，再决定是否沿用 H。

R2 原冻结输入给出 request wall 28800 s、owned wall 46800 s（soft resource wall），历史实用 owned 7664.703 s，独审合计 3080.109 s。它们是排期参考；H 是逻辑业务时长，request/owned/close 墙钟、磁盘与审阅耗时需单独估算。建议 S3-B 后审一份包含实际两条路径、五次请求和唯一新输出位置的资源配置，S3-C **一次 App、一次 episode**。不预留必跑的局部 App、不延长本轮也不自动换例/重试。

**结果解释。** 若受限后仍实际达稳，则按原成功/扫描合同处理，本次没有引出所需失败；若先发生接触、源失真、部分提交或设备故障，按原安全/工程首错结算已验证前缀。若已确认失败但未安全收尾，交代谁仍持有任务；若已 R/F 但路线、联合几何或扫描失败，分别保留已验证的 R、mask、Claim 和最后实际物理边界。H 先到按 TIME_LIMIT 记录，报告未完成次数、已有分配及真实累计奖励。以上均不能记为完整 S3 接手，更不能用缺图、逻辑 Claim 或另一台机器人的旧扫描补 C。

## 10. 待审决定与本轮停止点

- **终结依据。** 建议批准“单一主方案、可信真实源、原任务 ARM 完整到期、同 Pair 的持续执行限制有据、安全收尾”作为本受控例裁定 F 的范围。对于没有这些事实的自然失败，仅按可证明的局部取消、等待或原保护处置，未来按研究需要另定外延。
- **代表性及预算。** 建议选择 r1/t2→r2/t2、r0/t0→t1。两条接续与真实保持/几何存在明确待证点。待审的是该案例、S3-B 的窄接口范围以及 S3-C 的 H/墙钟/资源配置；没有证据要求完整学习更新、另做四任务正常复验或全域交通开发。
- **验证边界。** 本次仅做只读 Git 与定向源码/配置/测试文本/紧凑历史证据核对、文档内容与新增链接检查。当前 S3 的 CPU 回归、原流回放、Native、Physics、episode、训练、优化器、checkpoint 次数均为零。没有修改生产代码、配置、资产、测试或 installed packages，没有创建 attempt、清理历史或执行 Git 写操作。正式四任务的实测数字均来自 S2。本轮结束于报告待 GPT 审阅，S3-B、S3-C、S4/S5 均未进入。

## 11. 关键源码、测试与证据入口

| 独立核验问题 | 文件、定位 | 证据用途及限制 |
|---|---|---|
| 实跑选了谁 | [CLI](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py)、[surface 及 freeze](../../../../../../../../scripts/environments/_cr12_surface_contract.py)、[子工厂](../../../../../../../../scripts/environments/_cr12_m2_a_representative.py)；[R1 配置](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r6h_r1_startup_boundary_v1.json)、[Force 配置](../../../../../../../../scripts/environments/configs/cr12_native_force_arm_gravity_disabled_v1.json) | child/contract_from_record、原生 Force 身份及两项点到点合同，实跑历史见 §2 |
| 任务与空间 | [执行图](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r5b_execution.json)、[初态与工件](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/scene.json)、[离站 waypoint](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_departures.json)、[原 planner](../../../../../../../../scripts/environments/_cr12_point_to_point.py) | 按 robot/task 查 station/seed/目标 SHA；peer_disks/select 及实际几何另查 §9，表内算术仅为设计 |
| 运动错在何处 | [实际参考](../../../../../../../../scripts/environments/_cr12_reselected_control.py)、[监视器选择](../../../../../../../../scripts/environments/_cr12_demo_reference.py)、[PoseMonitor](../../../../../../../../scripts/environments/_cr12_pose_control.py)、[会话](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py)、[Force owner](../../../../../../../../scripts/environments/_cr12_formal_servo.py)、[共享 Runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) | `ActualStartReference / _tracking_condition / observe / feedback / callback / after_outer_update`，区分命令、实测、诊断、异常与已结束请求 |
| 相机可否取消、如何保持新鲜度 | [移动 Camera Team](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py)、[请求 FSM](../../../../../../../../scripts/environments/_cr12_single_view_capture.py)、[owned Camera](../../../../../../../../scripts/environments/_cr12_camera_capture.py) | `boundary_facts, completion_guard, cancel, observe_close, eligible_to_retire, _rearm_idle_locked`；源/时钟/当前代独立检查 |
| 谁发布 Release 和 F | [Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py)、[Adapter](../../../assignment_cr12_execution_adapter.py)、[Domain](../../../assignment_event_profile_runtime_domain.py)、[Authority](../../../assignment_lifecycle_transaction_runtime.py)、[事实合同](../../../assignment_lifecycle_transition_contract.py) | `_finish_block, _validate_report, terminal_pair_failure_signals, new_failed_pairs, updated_failed_pairs, ack_authority_deliveries` |
| 下一 OPEN、奖励及学习 | [决策与 DVM](../../../assignment_event_policy_decision.py)、[观察](../../../assignment_event_policy_evidence.py)、[Reward Ledger](../../../assignment_cr12_learning_contract.py)、[bounded 收集路径](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py)、[历史槽/集中 Critic](../../../assignment_bounded_policy_history.py) | 源 publication/transition 身份、合法掩码、同一 D12 实际时长和 C；区分 external 业务与 on-policy 消费 |
| 已有针对性测试文本 | [Adapter 取消、竞态、poison](../../../../../../../../source/isaaclab_tasks/test/test_cr12_lifecycle_execution_adapter.py)、[多机 Bridge](../../../../../../../../source/isaaclab_tasks/test/test_cr12_multi_robot_bridge.py)、[Camera FSM 取消](../../../../../../../../source/isaaclab_tasks/test/test_cr12_single_view_capture.py)、[Authority 事务](../../../../../../../../scripts/environments/test_assignment_phase_b0_2_lifecycle_authority_transaction_pure.py)、[bounded history](../../../../../../../../source/isaaclab_tasks/test/test_assignment_bounded_policy_history.py) | Adapter 186/198/208/254/361，Bridge 185/195/207/224，FSM 313/321/333/343；已有断言可作 §8 增量起点，本轮未运行 |
| 独立审阅的现行假设 | [Force 数值](../../../../../../../../scripts/environments/review_cr12_formal_servo.py)、[业务](../../../../../../../../scripts/environments/_cr12_multi_robot_business_review.py)、[surface 交付与奖励](../../../../../../../../scripts/environments/_cr12_surface_delivery_review.py)、[联合结论](../../../../../../../../scripts/environments/_cr12_multi_robot_review.py) | 复建命令、D12、收据和终态；现有 R2 成功结论在其版本内有效，S3 扩展见 §8 |
