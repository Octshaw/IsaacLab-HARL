# S3-B · Native 执行失败恢复接入与 CPU 验证

2026-11-29 · 工作区 `E:/Project/IsaacLab_HARL` · 分类 **S3-B-NATIVE-EXECUTION-FAILURE-RECOVERY-INTEGRATED-CPU-VERIFIED-AWAITING-GPT-REVIEW**

## 1. 交付结论与证据边界

**IMPLEMENTED / CPU VERIFIED**　受限机器人用尽原任务 ARM 定位期限后，可以在旧 binding 下受控保持并关闭本代 Camera。到齐安全保持、无数据 OFF 和完整 D12 证据后，原 Authority 结算 Release，并在有终结依据时登记一个 episode-local failed-pair。短 CPU 事务已观察到下一 OPEN 屏蔽原配对、同伴新 Claim 并完成同一任务。普通 R、同块 R/F 加同伴 C、失败机器人领取其他任务及集中 Critic 的时间代价分别有验证。

**CPU NOMINAL GEOMETRY SUPPORTED**　三机四任务首选方案能按既有地图、离站策略和规划器编出两条接续路线。497 个同时刻的三机采样通过，另在 16 个关键边界通过原联合候选检查。建议一次 S3-C 采用 H=14400。数值基于理想跟踪、折叠占位及指定的并发时序。

**NATIVE NOT RUN**　本轮 Native App、真实 Physics、真实新扫描、HAPPO 更新、正式 attempt 均为 0。下文的五份收据与四次完成来自 CPU 夹具。未来 Native 是否出现预期失败、实际是否能安全保持、是否能及时获得独立 OFF 机会、真实 RGB-D/点云及最终 ACK，均待实测。

## 2. 起点与合同

工作分支 `main`，HEAD `a779f62ca667a04f9998eaeae4335cf244738444`。沿用审阅通过的 S3-A 及 S2-B-R6-H-R2 原生产入口。历史 R2 为 actual 3/4、capacity 10/300、四组真实扫描及双退役、ACK 1、53.6 s、奖励 3.7856。本轮仅引用紧凑记录。S2 与 Phase B 保持 CLOSED。已有工作树中的 S3-A 报告与导航历史保留。[S3-A 接口评估](LIFECYCLE_MRTA_S3_A_NATIVE_EXECUTION_FAILURE_INTERFACE_GAP_ASSESSMENT_REPORT.md) · [历史 R2 验收与计量](M3_N4_S2_B_R6_H_R2_NATIVE_FORCE_DRIVE_FULL_REVALIDATION_ACCEPTANCE_REPORT.md)

独立 surface 输入继承 `s2a_r5b_execution.json`、Force Drive、ARM link 重力选择、原 Station/IK、起步及离站合同、Camera 测量与正常扫描合同。显式选择 `arm_deadline_v1`，仅在 r1/t2 的任务 ARM 上修改提交参考。首轮 proposal 为 `[0,2,3]`，后续为 `[1,null,2]`。实际资格来自每次 OPEN，busy 行延续，空闲行可选择不领，真正的绑定经 Resolver 与 Authority 建立。原 S2 启动候选重建时无受限配对。[S3 输入](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json) · [S2 对照输入](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r6h_r1_startup_boundary_v1.json) · [Force 参数](../../../../../../../../scripts/environments/configs/cr12_native_force_arm_gravity_disabled_v1.json)

## 3. 执行失败与共享时钟

| 生产位置 | 修改及验证的事实 |
|---|---|
| `MultiRobotArmSession.prepare` → `FormalServoTeam.prepare/commit` | 先按原 IK 和时间律生成名义 q/dq，再对显式 pair 的任务 ARM 送入实测入段 q0 与零速度目标。记录名义参考、实际 proposal、双目标 setter/getter 及后续相邻样本。其余机器人、离站、运输沿用各自参考。名义场景的首运保持与入段 q0 连续。真实交接仍取当拍实测 q0，按既有候选/预测几何、实测保护和提交顺序处理。 |
| `PointToPointMonitor` → `MultiRobotArmSession.observe` | 仅接受当前 monitor 自己锁存的原 `TIMEOUT`、`arrival_window_exhausted`、任务 ARM、实际期限末拍与已提交的双目标。保留 monitor failure、最后的 Scanner 误差与反馈记录。NO_PROGRESS 和 DIVERGENCE 仍为诊断，原达稳窗口可正常胜出。 |
| `MultiRobotRuntime.callback` → `bridge.observe_interval` | 先取得同拍全部源、接触、关节与联合几何，再消费各 slot 的末笔反馈。局部结果只要求同边界主线程服务，循环仍消费后续机器人，之后才记一个共同 interval。源/时钟/几何等异常沿原首错路径传播。 |
| `CANCEL_HOLD` → `IDLE_MAINTENANCE` | 固定限制覆盖整次尝试时继续用最后一次实际提交参考；无此依据的普通 ARM 失败使用当拍实测 q 作为退出参考。参考使用入段基座 WORLD FK；连续相邻实测 Scanner 与实际 dq 满足既有 2 mm、0.25°、0.01 rad/s 保持条件，另需该拍 source 有效、原接触和联合几何通过、无未消费的本机写入。扫描目标达稳不参与退出资格。 |

失败确认和 Release 可跨多个 D12。退出未就绪时，本机以旧授权继续写入和消费反馈，Authority 仍保留旧 owner，同伴仍可完成自己的正常工作。完整 D12，`FAILED_OFF` 与连续保持同时成立时才冻结交付写权限。若发生 DEPARTURE 期限、Camera POSE_TIMEOUT、watchdog、资源/设备故障、源身份或真实物理保护异常，保留该来源的失败。Horizon 使用原 TIME_LIMIT/pre-reset。临时无路及同伴占位不能生成 F。实现没有清除全局 first_failure 或恢复已部分提交的事务。[控制与逐拍消费](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [共同回调与主服务](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [双目标生产写入](../../../../../../../../scripts/environments/_cr12_formal_servo.py) · [原到位 monitor](../../../../../../../../scripts/environments/_cr12_pose_control.py)

## 4. 本代 Camera 无数据关闭与退役

1. `cancel_before_on` 仅从本请求 `MOVING_OFF` 进入。校验未启动 capture、无已获取数据、本 owner 的 bound generation 从未 ON。记录该请求的 `CANCELLED`、close boundary、generation 与 IDs，重启该代的独立 OFF 观察。实际 product OFF 回读、接收器暂停及独立 observer 均须成立。
2. 普通无数据关闭复用原独立机会合同。至少 30 个真实机会、最后至少 6 个安静机会，最多 240 个 Physics intervals 和 30 s 墙钟。只有真实不同渲染机会才推进。没有新增固定等待或补帧。成功扫描仍须实际采集、custody 及原 accepted-window OFF。
3. 在 publication fence / evidence revision 下确认设备健康、无当前 snapshot、有效数据、drawable pending、在途回调或操作。按机器人固定顺序同时锁定本块 C/R 所需所有 owner，再交 Authority 一次结算。已取得的数据服从原 custody/交付；前代 OFF、预热图像、旧 receipt、陈旧 revision 都不能证明本次取消。
4. `ack_authority_deliveries` 返回对应 binding/claim/token/goal/capture 的精确 receipt。无数据取消只登记证据和收据，顺序退役 Camera 与 Adapter，不保存扫描文件。取消保存在 request retirement history，成功 capture history 只保存真正的数据交付。原设备错误继续上报。正常取消退役后允许健康 idle、不同任务的 preclaim/rearm 与新运动授权。

尾块与原成功交付同样使用「剩余 intervals × W8 + 10 s」墙钟预算，实际交付及双退役仍受原 10 s 约束。Authority 提交后若保存、消费或退役失败，保留已提交的结果与首错；不得二次 finalize。[Camera owner 与防竞态](../../../../../../../../scripts/environments/_cr12_camera_capture.py) · [Camera team 与代际交接](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) · [D12 混合结算](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py)

## 5. Release、failed-pair 与下一 OPEN

`ArmDeadlineEvidence` 带有捕获身份、起止步、原期限、整段已消费的固定参考双目标反馈数、入段 q0、原 IK 端点与末拍误差比。Adapter 校验 binding 身份和时序、当前保持及 Camera 边界，Domain 将通过校验的终结依据送入原 `terminal_pair_failure_signals`。终结条件需要全段逐拍证明限制、入段与原端点不同、末拍目标误差比大于 1。外部配置只选择控制输入，未向 Authority 写预期结果。相同末拍失败但缺完整持续依据的 CPU 对照仍能 Release，F 增量为零。[typed pending / 收据](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_execution_adapter.py) · [Domain 投影](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_event_profile_runtime_domain.py)

Bridge 留存 Claim 之前真正的 OPEN 快照，包括 task state、ownership、cumulative failed-pairs、legal mask 与 DVM。代表性 CPU 案例中，旧 t2 未完成且 owner 为 −1，r1/t2 禁止，r2/t2 合法并取得新 binding。F 仅存于本 episode，跨 D12 保留，reset 清零。独立短采样进一步验证原失败机器人可合法领取其他任务。`null` 是调度选择，不能作为 mask 证据。一次 attempt 失败与 episode 内终结都有明确范围；这里没有关于永久物理不可达的结论。

**已知执行边界**　普通 R 后 Authority 允许的同一机器人再次认领同一任务，仍可能被 session 的 `used_task_ids` 和每机 Camera 历史阻止。同一 pair 的在线重试尚未接通。此次受限 pair 由 Authority 排除，跨机器人新 binding、原失败机器人转领不同任务均不受该历史限制。

## 6. CPU 验证、学习槽与独审

| 验证 | 执行与结果 |
|---|---|
| 全原 ARM 期限与 Camera tick | 用实际 session、Force 双目标写入类、原 monitor 和 runtime Camera tick；NumPy articulation 替身回读真实提交给它的值，再提供理想相邻状态。r1 到末拍只消费一次，原 Camera 在同拍仍是 MOVING_OFF。转入取消后还能消费后两拍，同拍后序 r2 的正常定位和后续写/反馈继续。对 DEPARTURE 完整耗尽及任务 ARM 实测速率 2.1 rad/s 的负例保留原拒绝。 |
| 当前代关闭与所有权 | 无同伴完成的普通 R、混合 C+R 和 C+R/F 分别结算。无足够 OFF、前代 OFF、已经 ON、本代 drawable 待发布、revision 变化和真实设备错误拒绝。取消收据无 custody，退役可 preclaim 不同任务。原反例覆盖迟到回调、交付后记账错误、部分 setter/getter 和旧绑定拒绝。 |
| M3/N4 代表性业务序列 | 两种短夹具在 D12 第 5 或第 12 拍提供失败事实。每次实际调用共同 callback 48 次，每次按序消费三个 slot，再由 Bridge 记 1 拍，共 4 个完整 D12；每个（机器人，步号）唯一。完成分布 r0={t0,t1}、r1={}、r2={t3,t2}。5 次绑定，4 个不同任务完成，1 次无数据 R/F、5 份 receipt、Camera/Adapter 各 5 次退役、正常 ACK 1。正常数据采用设备替身。 |
| 原 Reward Ledger、Collector、Critic | 三个完整 D12、36 intervals，容量 10/300 的实际 bounded 采样使用 2/4 共享任务夹具，真实模型前向、Resolver、行为身份、集中 Critic 与 append。r0/t0 先保留，第二槽 R/F 加 r1/t2 完成，第三槽 r0/t1、r1/t0 完成。奖励依次为 −0.0004、+0.9996、+1.9996。第二槽 forced 行无 actor sample，Critic 保留当槽状态、value 与 reward，每个 transition key 只写一次。 |
| 原外部提议路径的奖励 | 实际 reward JSONL 读回四槽为 +0.9996、+0.9996、−0.0004、+1.9996。遵循 `ΔN_complete − 0.004 × Δτ_seconds`，完整 D12 是 0.1 s。R、F、新 Claim 均无额外奖励或惩罚。该加速夹具的时间与奖励合计不用于推算物理性能。 |
| 父入口、子入口及 runtime factory | 实际 CLI 解析参数、构造冻结记录并校验输入，在创建正式 attempt 之前截断。以内存 pilot 重建子入口直到 App 边界，替换最外层驱动后构造生产 runtime；比对 S3/S2 选择、Force/重力、起步、ARM/DEPARTURE、外部 proposal、自然终态、奖励与离线合同。无 App、无启动子进程执行实验。 |

数值独审根据原时钟、名义参考、受限提交、双目标 getter 与下一源重建独立 monitor、q0 保持和实际 dq；业务独审复算合法 OPEN、混合事务、guard、独立 OFF、R/F、收据和退役。对篡改的本代关闭、F 增量、收据 outcome、下一 OPEN 的掩码或 ownership 均拒绝。交付审阅按收据 outcome 区分释放和扫描，真实完成仍须重开 RGB-D 和 WORLD 点云并核对。CPU 业务流缺这些真实文件时，交付消费者维持未完成。Handoff 消费者按取消 OFF 和当块剩余 intervals 重算既有预算。S3 完整结论还要求三机实际完成分布、4 个不同任务、1 个额外取消、全部退役和 ACK；失败前缀、TIME_LIMIT 或设备首错不计成正常终态。[数值审阅](../../../../../../../../scripts/environments/review_cr12_formal_servo.py) · [业务审阅](../../../../../../../../scripts/environments/_cr12_multi_robot_business_review.py) · [交付审阅](../../../../../../../../scripts/environments/_cr12_surface_delivery_review.py) · [交接预算](../../../../../../../../scripts/environments/_cr12_multi_robot_handoff_review.py) · [组合独审](../../../../../../../../scripts/environments/_cr12_multi_robot_review.py)

CPU 的逐拍物理测试与短 D12 事务分层执行。前者使用原期限、真实代码与合成 q/dq；后者在生产 callback 中用合成关节反馈端口、短的结构化期限事实、可控设备事件和物理边界驱动真实 Bridge、Authority、Ledger 与退役。完整多线程 callback、真实硬件 getter、连续接触、渲染时序及完整 Native Journal 审阅尚无 S3 运行证据。

## 7. 有限几何与并发时序

下表的步号为业务起点后经过的 intervals，120 Hz。首运采用实际规划器，以三机各自零关节折叠姿态开始，按编译目标理想跟踪并沿用首运 120 拍停车。后续运动从各自上一段终态和该时刻的同伴占位开始编译。正常扫描模型取 3 拍后对齐 D12，取消模型假设约 30 拍取得 30 个真实关闭机会；两者仅用于安排名义时序。

| 机器人 | 首任务 | 失败边界和接续 |
|---|---|---|
| r0 | t0 直达 2841 个目标，2961 入 ARM，3774 达稳、3780 交付 | t1 正常离站 3780–4528，跨过 r1 失败和名义取消边界。绕行 4.900425 m、4274 个目标，8802 入 ARM，9451 名义达稳，9456 终态。 |
| r1 | t2 直达 2241 个目标，2361 入 ARM。此时 Scanner 距目标 1.896809 m、角差 2.106814 rad | 按固定入段参考持续 1696 拍到原期限 4057；若实际末拍仍未达稳且安全保持、OFF 成立，名义 4092 释放后在原站 idle。 |
| r2 | t3 直达 1988 个目标，2108 入 ARM，2866 达稳、2880 交付，在 t2 有主时等待 | 4092 取得 t2，正常离站至 4782。北侧直达 2.428233 m、2250 个目标，7032 入 ARM，7720 达稳、7728 所在 D12 可交付。 |

**空间证据**　t2 两站中心距 1.532822 m，本模型中 r1 原位折叠 peer 盘半径 0.680168 m。历史紧凑证据曾出现 r1 展开约 1.711663 m，且已有前任占位阻碍接手的反例。北侧名义直连相对扩张工件 AABB 的约 6.49 mm 是路线算术余量。实际 robot–robot、Scanner–工件、Carrier 的安全结论仍依赖实测。r2/t2 展臂、Scanner 近工件、r1 保持和同时段 r0 动作均进入样本检查。497 个边界三机的局部/同伴几何无拒绝，采样得到的最小同伴轴向包围盒间隔 0.203449 m；该数仅适用于这个度量。另在 16 个起止/交接边界用 `validate_team_candidates` 检查每对机器人的 3×3 变体组合（共 27 种）以及 link_6、Scanner 对工件 mesh 的专用检查。采样之间的运动和真实跟踪误差仍未知。[可复用几何核查](../../../../../../../../scripts/environments/check_cr12_s3b_schedule.py) · [原联合几何](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py)

S2 实际紧凑记录为 Physics 2363 开始 r1/t2 ARM、2882 交付 r2/t3、3782 交付 r0/t0。与表中**相对**业务步差两个起始步。它们校准了首轮时序，没有为 S3 取消或新路线提供真实反馈。若接手时真实 r1 展开、未达保持、北侧路线或同伴实际位姿触发原保护，应按对应来源保留实际前缀。首选方案在当前 CPU 样本中没有明确空间阻断。

## 8. S3-C 预算与待授权命令

建议一次 Native App、一个完整 episode、actual M/N=3/4、capacity=10/300、合法外部 proposal、零 HAPPO 更新。关键路径名义 9456 intervals = 788 个 D12 = 78.8 s。r0 的首 ARM、离站、末 ARM 各留至原期限的 960 拍，两次成功请求各按 600 capture + 240 OFF + 至多 12 拍交付对齐计，保守包络 `9456 + 3×960 + 2×852 = 14040`。r2 首项原期限 3826，加成功收尾约 852；r1 失败在 4057，按 240 拍关闭及至多 12 拍对齐。取二者较晚，再加 r2 原离站至多 1650 拍、运输 2250、末 ARM 至多 1648、成功收尾与 D12 对齐，仍在 r0 包络内。上述预算以相同编路及入段为条件。**建议 H=14400**（1200 D12，120 s）；原待选 H=12000 能覆盖名义路径，无法覆盖该关键路径的完整余量。

| 项目 | 待审规划值及依据 |
|---|---|
| 请求次数 | 预期按机器人 [2,1,2]，共 5 次尝试、4 次成功扫描。场景既有每机额度 H/12=1200，没有加入“最多 5 次”门控。 |
| 设备与交付 | 保留 W8、capture 600 intervals / 60 s、独立 OFF 240 / 30 s、完整 D12 交付 10 s、尾块剩余拍预算；保留每请求定位后 1200 outer、每机和全队原图形查询及 OFF 观察额度，全队各计数上限 4800。30 个不同独立机会必须在原 30 s 窗口兑现，其他 Camera 关闭时机会频率仍待实测。 |
| 墙钟 | 历史 R2 的 6432 intervals 对应 Native 7664.703 s。按 9456–14400 拍线性估算约 3.13–4.77 h；独审按历史 3080.109 s（含修复重放）估算 1.26–1.92 h。建议 request 软规划 14400 s、owned 软规划 25200 s，后者为 7 h。保留 `soft_resource_wall`，上述 ETA 不转为新的硬停。 |
| 日志与磁盘 | 按历史 Journal 3,698,159,399 字节外推约 5.44–8.28 GB（十进制）。建议为 Journal、四组 RGB-D/PLY、索引、审阅和余量预留 12–16 GB。核查时 E 盘约有 197.5 GB 可用。渲染频率、记录密度及失败前缀会改变实际占用。 |

以下 PowerShell 命令仅供 S3-C 审阅。已用实际入口解析同组参数，**未创建该 attempt**。

~~~powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s3_c_recovery/launch01/attempt_01 --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json --surface-horizon 14400 --surface-request-wall-s 14400 --surface-owned-wall-s 25200
~~~

如 S3-C 启动，完整独审预期看到四个不同任务、四组可重开的真实扫描、五个不同 binding、五份精确交付、Camera 和 Adapter 各五次退役，只有一次无数据 R、一次新增 F 和一次业务 Terminal ACK。关键运行证据还包括失败边界两侧同伴的实际有效工作、实际保持、当前代独立 OFF、Release 后且 Claim 前的 publication，以及新 binding 的真实接手。若受限执行实际达稳，遵循原成功链并记录扰动未引出失败。原安全保护若先触发，或 Horizon 先到，按真实结果审阅。取得业务终态与 App.close 返回需分别取证。[父/子入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [冻结输入构造](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [运行与独审合同重建](../../../../../../../../scripts/environments/_cr12_m2_a_representative.py)

## 9. 复现、修复记录与停点

在仓库根目录使用以下 CPU 命令。测试所用 NumPy articulation、设备/帧与物理输入都是替身；既有本机冻结输入、derived USD 及部分旧夹具依赖的紧凑 receipts 沿用当前工作区，新 checkout 的外部材料需另行具备。

~~~powershell
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
$tests = 'source/isaaclab_tasks/test'
& $py -X utf8 -B -m pytest -q "$tests/test_cr12_s3b_recovery.py"
& $py -X utf8 -B -m pytest -q "$tests/test_cr12_lifecycle_execution_adapter.py" "$tests/test_cr12_dual_execution_adapter.py" "$tests/test_cr12_accepted_window_off.py" "$tests/test_cr12_multi_robot_bridge.py" "$tests/test_cr12_shared_requests_camera.py" "$tests/test_cr12_camera_two_request_rearm.py" "$tests/test_cr12_surface_integration.py" "$tests/test_cr12_completion_evidence_guard.py" scripts/environments/test_cr12_formal_servo.py
& $py -X utf8 -B -m pytest -q "$tests/test_cr12_shared_request_budgets.py" "$tests/test_cr12_failed_closeout_entry_budget.py"
& $py -X utf8 -B -m pytest -q "$tests/test_cr12_horizon_last_slot.py"
& $py -X utf8 -B -m pytest -q "$tests/test_cr12_pose_control.py"
& $py -X utf8 -B -m pytest -q "$tests/test_cr12_arm_positioning_adapter.py::ArmPositioningAdapterTests::test_partial_target_failures_and_readback_failures_never_commit"
& $py -X utf8 -B scripts/environments/check_cr12_s3b_schedule.py
~~~

验证结果按上述命令顺序为 **12 项** S3-B 专项、**96 项及 45 个子用例**、**5 项及 9 个子用例**、**6 项**、**31 项**、**1 项及 8 个子用例**。几何命令输出 `end=9456, marks=497, mixed_boundaries=16, rejected=0`。[专项测试与反例](../../../../../../../../source/isaaclab_tasks/test/test_cr12_s3b_recovery.py)

实施中独审发现取消边界原序列化没有保留 `joint_pending`，已从该次物理边界显式写入。成功专用的四收据假设与取消尾块预算识别已修正。逐拍夹具曾用前一拍的 context 消费后一拍样本，原时钟保护拒绝；现按相邻采样构造当拍 context。实测速率反例在源边界先于 monitor 被拒，断言已按实际顺序检查未消费的 pending。合并收集旧测试时，NumPy 专用夹具的模块级 import barrier 拦截了其他测试的 Torch 延迟导入；以上各组用独立 Python 进程复验，保留原拦截保护。未调 Drive 增益、速度、重力、几何容限、采集时限、Reward、GAE、K 或网络，没有安装依赖、改资产、训练、改 Git 索引或历史，也未恢复或重读已清理的大型 Journal。

**停点**　S3-B 的生产接入与针对性 CPU 验证完成，待 GPT 审阅首选 S3-C 输入、Horizon 及资源规划。尚无待解决的 CPU 空间阻断。实际三机物理保持、独立渲染机会、北侧接手、真实扫描与完整 S3 Native 独审，须由后续获授权的 episode 取证。
