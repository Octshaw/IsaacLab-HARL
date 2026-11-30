# S3-C · Native 动态执行失败、Release 与跨机接手验收

**运行时间**　2026-11-29 至 2026-11-30，北京时间。**归档日**　2026-11-30。**仓库**　E:/Project/IsaacLab_HARL，分支 `main`，HEAD `a779f62ca667a04f9998eaeae4335cf244738444`，使用含 S3-A/B 交付的工作树。

**分类**　S3-C-FULL-NATIVE-DYNAMIC-FAILURE-RELEASE-REASSIGNMENT-VERIFIED-AWAITING-GPT-REVIEW

### 执行结果

一台 Native App 的同一个 episode 内，r1 对固定 WORLD 目标 t2 的任务 ARM 在真实期限末拍失败。r1 按旧 binding 保持，当前代 Camera 无数据关闭，Authority 在第 339 个完整 D12 释放 t2 并登记唯一的 (r1,t2) failed-pair。下一 OPEN 排除该配对，同时允许 r2/t2。r2 从先前完成的 t3 站位离站，沿生产规划器生成的路线抵达 t2，完成定位、真实 RGB-D、WORLD 点云和交付。r0 在失败与 Release 两侧继续执行 t1。

| 业务量 | 本次实际值 |
|---|---|
| 不同完成任务 | 4；r0 完成 t0、t1，r2 完成 t3、t2 |
| 尝试 / binding / 精确收据 | 各 5；请求数按机器人为 [2,1,2] |
| 无数据 Release / 新增 episode-local failed-pair | 各 1；旧请求未产生扫描文件 |
| Camera / Adapter 退役 | 各 5；成功扫描 4 组 |
| 业务 intervals / 完整 D12 / Authority finalize | 9456 / 788 / 788 |
| Makespan / team reward | 78.8 s / 3.6848 |
| 最终 publication / ACK | 四项均 COMPLETED、owner 均 −1，terminated=true、truncated=false，正常 Terminal ACK=1 |

### 运行输入与授权

沿用 S2 最终 Force Drive、原运动臂节重力、ARM/DEPARTURE、起步、主 IK、Station、路由、Scanner 和测量合同。环境 actual 3/4、capacity 10/300、Physics 120 Hz、D12=12；H=14400（最多 1200 个完整 D12、120 s 逻辑业务时间）、请求/owned 软规划 14400/25200 s，W8。首次外部 proposal [0,2,3]，后续候选 [1,null,2]。on_policy=false，只有外部选择与正式 Resolver/Authority，更新数 0。此次 `arm_deadline_v1` 仅对 r1/t2 的任务 ARM 选择入段实测 q0 和零速度参考。正常成功窗口、定位期限、真实安全与部分提交保护全程适用。[实际候选](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json) · [Force 参数](../../../../../../../../scripts/environments/configs/cr12_native_force_arm_gravity_disabled_v1.json) · [执行图](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r5b_execution.json)

启动前重建父、子、runtime 与独审合同并运行相关入口测试。正式父端 pilot 和子端 preflight 字节相同，SHA-256 为 `23f94cd995a1599b080d5943a1e242e1fdcdc42ecd587e7f3ac80fbc6446b634`。冻结清单校验 157 项直接输入、32 项资产。启动时 E: 约有 183.96 GiB 可用，设备为 NVIDIA GeForce RTX 4060 Ti。指定 attempt 为全新目录。[父端冻结输入](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/pilot.json) · [子端 preflight](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/preflight.json)

~~~powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s3_c_recovery/launch01/attempt_01 --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json --surface-horizon 14400 --surface-request-wall-s 14400 --surface-owned-wall-s 25200
~~~

### 启动前 Camera 合同核查与实际修订

原 30/6 合同用全局 NEW_FRAME 观察关闭后的数据排空，按正确 stage、源时间、单调帧号和不同 outer 消费机会，并统计最后连续安静机会。各 owned product 全 OFF 时，其他真实渲染产品（例如 viewport）仍可能给出 NEW_FRAME；单纯推进 Physics 或调用 observe_outer 无法保证产生机会。每个 outer 最多消费一个有效 token。历史正常扫描曾在 29 次机会/29 quiet 后到达 30 s 硬期限。以历史 R2 的 7664.703 s / 6432 intervals 外推，假设一拍至多一机会，30 次约需 35.75 s。整段平均不能预测本次特定 Camera 阶段。成功扫描的 accepted_window_v1 已有真实数据 custody，其条件不能证明无数据取消。[原关闭案例与历史简化](../20261124/M3_N50_M2_B_R3_R1_ISOLATED_CAMERA_CONTINUATION_AND_ACQUISITION_CONTRACT_SIMPLIFICATION_REPORT.md) · [历史交接诊断](../20261122/LIFECYCLE_MRTA_S3_EXP_P0_NATIVE_HANDOFF_DIFFERENTIAL_AND_EXPERIMENT_READINESS_REPORT.md)

**采用处理 B**。在显式恢复场景的 `start_pre_on_close` 中选择 `never_on_no_data_v1`。本代存在 binding、从未建立 ON 窗口且没有 capture begin 记录，旧代回调由 ingress lease、代号和源帧窗口隔离。owner 实际禁用 product、读回 OFF、暂停并读回 receiver；保留独立 observer，检查当前代有效数据、两个快照、drawable pending、接收状态、后端健康和设备错误。每次关闭观测重新取事实。30/6 继续照实计数，资格来自同代关闭事实。若有待发布数据或设备状态不明，无法取得该资格。最终 guard 在原 publication fence、evidence revision 和锁下排除活动 callback/operation，结算时仍需实际保持、末笔反馈、无本机 pending 和完整 D12。旧代快照或收据不能替代。已 ON 的取消和异常关闭沿原一般合同，正常成功仍走 accepted_window_v1。

改动限于 owner、SingleViewRequest、业务独审和冻结依赖，复用了 S3-B 的 Camera team/Bridge/交付入口。没有增加渲染循环、固定等待或新时限；原 240 intervals / 30 s 仍约束未结束的关闭，60 s / 600 intervals 捕获预算、W8、剩余 D12 拍 × W8 + 10 s 尾块及 10 s 交付预算继续生效。若保护先触发则保留原首错和有效前缀。[Camera owner](../../../../../../../../scripts/environments/_cr12_camera_capture.py) · [请求状态机](../../../../../../../../scripts/environments/_cr12_single_view_capture.py) · [当前代与交付审阅](../../../../../../../../scripts/environments/_cr12_multi_robot_business_review.py)

定向测试在正式启动前通过。S3 入口/普通 R/混合结算/当前代与前代负例 8 项；正常关闭、并发证据 guard 与 rearm 回归 26 项及 12 个子用例。M3 事务验证了零机会可关闭、本代 drawable pending 和本代有效数据阻止确认、改写 active generation 被独审拒绝、旧代 OFF/陈旧 revision/设备错误拒绝、原 D12 之前仍保留绑定。未重跑全仓或 S2 Native。[S3 专项](../../../../../../../../source/isaaclab_tasks/test/test_cr12_s3b_recovery.py) · [正常 OFF 回归](../../../../../../../../source/isaaclab_tasks/test/test_cr12_accepted_window_off.py)

~~~powershell
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
$t = 'source/isaaclab_tasks/test'
& $py -X utf8 -B -m pytest -q "$t/test_cr12_s3b_recovery.py" -k 'm3_five or previous_off or cli_parses or release_with_peer or recovery_selection' "$t/test_cr12_accepted_window_off.py"
& $py -X utf8 -B -m pytest -q "$t/test_cr12_accepted_window_off.py" "$t/test_cr12_completion_evidence_guard.py" "$t/test_cr12_camera_two_request_rearm.py"
~~~

### 实际业务时间线

Physics 为本次运行的累计步。业务 intervals 从 Physics 2 起计；表中 D12 为结算块或 OPEN 的块号。墙钟由设备墙钟或主线程单调钟另计。

| 事件 | Physics | 业务 intervals | D12 / 原始 Journal 序号 |
|---|---:|---:|---|
| 初始合法 Claim r0/t0、r1/t2、r2/t3 | 1 | 原点前 | 首次 OPEN；binding #317、320、323，决策快照 #324 |
| 三机首运开始 | 2 | 0 | 业务原点 #468 |
| r1/t2 到站，完成首运停车后接管 ARM，开始限制 | 2243 → 2363 | 2241 → 2361 | #361460、380122、380125 |
| r2/t3 Complete，随后合法等待 t2 | 2882 | 2880 | 240；#461677–461681 |
| r0/t0 Complete，新领 t1 并正常离站 | 3782 | 3780 | 315 → 316；#600523–600540 |
| r1/t2 原 ARM 期限末拍失败，之后 r2 同拍反馈仍被消费 | 4059 | 4057 | 339 内；#643031、643033 |
| r1 本代无数据 OFF | 4059 | 4057 | #643040、643043；同一主服务边界 |
| r1 的第一笔取消保持取得连续相邻实测证据 | 4060 | 4058 | #643181、643190 |
| Authority 一次结算 R/F，精确交付、Camera/Adapter 双退役 | 4070 | 4068 | 339；#644721–644725 |
| 下一 OPEN 的新 Claim 前 publication；r2 合法取得 t2 | 4070 | 4068 | 340；#644729–644736。OPEN 的前态保存于 #644736 |
| r2 实际离站结束，开始新路线，到站转 ARM | 4760 → 7010 | 4758 → 7008 | #750836、1111767、1111780 |
| r2/t2 原窗口达稳、取得 fresh RGB-D、Complete | 7698 → 7701 → 7706 | 7696 → 7699 → 7704 | #1220076、1220575、1221355–1221360 附近；结算块 642 |
| r0/t1 Complete，四任务终态，正常 ACK | 9458 | 9456 | 788；#1493470–1493476 |

**普通失败与同伴执行。** r1/t2 保留原目标和名义参考；例如第 100 笔名义 q2 约 0.075204 rad，而提交 q2 保持入段约 0.000001490 rad。2363 起连续 1696 笔固定入段参考与零目标速度都有位置/速度提交、getter 和下一源。4059 的真实 Scanner 位置误差 1.896808 m、角差 2.106814 rad、实际 max|dq|=0.00007670 rad/s，误差比 948.404，稳定样本为 0，原保护通过、原 monitor 在末拍记录 TIMEOUT。NO_PROGRESS/DIVERGENCE 保留诊断；局部失败未 poison 团队。#643033 为同拍 r2 的下一笔真实反馈。r0 此时在 t1 的 DEPARTURE，4059 和 4070 两拍实测第 5 关节速度分别约 +0.94179、+0.92372 rad/s，关节位置有相邻实测变化；同一 t1 binding 后续在 4530 完成正常离站，编出 4.900425 m、4274 目标的绕行。这提供了失败、收尾与 Release 两侧的有效同伴工作证据。

**实际保持与无数据关闭。** r1 保持原 q0，Scanner 相对该固定参考的第一对连续样本在 4060 成立，误差约 0.000000717 m、0.000000184 rad，实际 max|dq|=0.00006392 rad/s。相邻源、基座和 Carrier、接触和联合几何均经原消费者检查。例如该拍原 mount 位置误差约 0.000001969 m。原 binding 在 11 个取消保持 intervals 内持续有效，到 4070 边界核对 `continuous_hold=true, joint_pending=false, native_valid=true`。其后 r1 进入无任务写权限的 idle，本体仍在场，共观察 5388 个 IDLE_MAINTENANCE intervals。独审核对三机各有 9457 笔写入及 9457 笔配对反馈，未配对均为 0；名义、预测、实测联合几何分别重放 9457 次。

取消的 Camera generation=0、active_generation=null、never_opened=true、no_data=true、drawable_pending=false、accepting=false、healthy=true。实测机会=0、quiet=0、quiet 诊断为 false。从请求 OFF 到确认约 0.00350 s、0 个新增 Physics intervals。交付时 `evidence_revision=24595`，guard 持锁、活动回调/操作均为 0，has_data=false。R/F 所在 D12 的 authority receipt ID=339、facts consume token=338，旧 capture 的 claim token=0。失败至 Release 经 11 intervals，即业务 0.09167 s；依据 #643035–643042 与 #644719–644727 的邻接时间戳，取消主服务至交付退役约 **14.0 s 墙钟**。事件本身没有逐个独立的微秒硬件时间戳。

**新 OPEN 与接手。** 第 340 块 Claim 前 t0/t3 已完成，t1 owner=r0，t2 未完成且 owner=−1。唯一 F 在 r1/t2。actual DVM=[false,false,true]；r1 状态 WAITING_FOR_TASK、t2 mask=false，r2 为 NEEDS_ASSIGNMENT、t2 mask=true。r1 的 null 未用于推导 F。r2 新 token=2，旧/新 capture_id、goal_id 和精确收据独立，二者 task_id=2 且在 #318 和 #644732 绑定同一 WORLD goal 哈希。Release 与新 Claim 同属 Physics 4070，之间新增 0 个业务 intervals；本地主服务从退役后的 scope 到新绑定 scope 的单调钟相差约 31 ms，仅表示相邻观测间隔。r2 在 t3 完成后已合法等待 1188 intervals（9.9 业务秒），之后从 Claim 到新任务交付 3636 intervals（30.3 业务秒）。

r2 实际离站后，planner 读取 r1 原位折叠盘半径 0.68016849 m 及 r0 当时的同伴位姿，选择 2.42823091 m 北侧直连、2250 个目标。7010 到站时原 Station 检查通过，实测 AGV 位置误差 0.000000831 m、旋转误差 0.000002012 rad。7698 真实 Scanner 误差 0.000262101 m、0.000240067 rad；121 个样本跨 1.000000052 s，实际 max|dq|=0.001180 rad/s。旧请求全程没有 ON、有效数据或扫描产物；新扫描关联 r2 的设备、源帧、WORLD 目标和新 binding，交付守卫及独立源校验通过。S3-B 的 6.49 mm 是扩张 AABB 路线算术，本次没有把它当作真实最小表面间隙或连续扫掠保证。[首遍时间线及源序号](../../../../../../../../logs/scan_assignment/s3_c_recovery/independent_timeline.json) · [经校正的缺行与取消 guard](../../../../../../../../logs/scan_assignment/s3_c_recovery/targeted_review.json)

### 交付与逐槽奖励

| 新鲜扫描 | 实际源帧 | WORLD 点数 | 收据 D12 | Authority 交付 Physics |
|---|---:|---:|---:|---:|
| r2/t3 | 2892 | 307200 | 240 | 2882 |
| r0/t0 | 3800 | 307200 | 315 | 3782 |
| r2/t2，新 token 2 | 7722 | 283323 | 642 | 7706 |
| r0/t1 | 9477 | 262341 | 788 | 9458 |

每组有 PNG、深度、WORLD PLY、帧及收据元数据。渲染源帧属于图形时钟，表中 Physics 为业务交付，不能用帧号代替物理步。原 r1/t2 的 token 0 收据 `outcome=cancelled, acquired=false`，成功扫描历史与五次请求退役分别计数。t2 成功任务的 WORLD goal SHA-256 为 `0210734a6f953b69f4aec377d29e9e7d1945eae00200f6e8e04dc5d37c7e7d28`。[扫描目录](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/capture) · [r2/t2 实际元数据](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/capture/robot_2/task_2/claim_2/launch01_attempt_01_episode_000_e0_r2_t2_claim2_capture/capture_metadata.json) · [r2/t2 WORLD 点云](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/capture/robot_2/task_2/claim_2/launch01_attempt_01_episode_000_e0_r2_t2_claim2_capture/pointcloud_world.ply)

每个完整槽均跨 12 拍、逻辑增量 0.1 s。其中 4 槽各一个新完成，奖励 +0.9996；其余 784 槽各 −0.0004。第 339 槽纯 R/F，无完成奖励；下一 OPEN 的重分配无额外奖励。本次没有 C 与 R/F 同槽；混合结算仅有此前 S3-B CPU 证据。总奖励 `4 − 0.004 × 78.8 = 3.6848`。最后收据号 788、消费 token 787、终态为 [4,4,4,4] 和 [-1,-1,-1,-1]。本轮无训练、无优化器更新、无 checkpoint；短 bounded Collector/Critic 的证据限于前一阶段。[原奖励账本](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/nearest_reward.jsonl)

### Native 资源与停止观测

监督树发出 1 条启动命令，Native 记录 1 次 App 构造，headless rendering、Camera 已开启。构造约 12.192 s，playing 9341.531 s，owned 墙钟 9388.453 s（约 2 h 36 min 28 s）。真实 pre/post 各 9458、最终 pending 0；业务原点 Physics 2，逻辑时间 78.8 s，最终 Physics 钟 78.816670777 s。Journal 为 5,426,449,253 字节。App.close 前 RSS 为 6,206,894,080 字节，进程报告的峰值 working set 为 6,337,589,248 字节。[原运行摘要](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/native.json) · [owner 收据](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/owner.json) · [原始 Journal](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/probe_trace.jsonl)

Timeline stop 调用返回，主线程观察到 STOPPED；三个 Camera release 都返回 complete 并无 release error，private source cleanup 返回。entry trace 记录 App.close 调用开始；Python 返回与 post-close 时钟仍为 UNKNOWN。监督器记录退出码 0、forced=false、remaining=[]。保留 runtime 的 `physical_stop=STOP_UNCONFIRMED`：Timeline 回调、资源释放、进程退出、业务成功分别取证。启动阶段记录过一条 `Stage opening or closing already in progress`，原证据标记 physics_relevant=false、graphics_relevant=false，运行 failures/secondary_failures 为空。[关闭阶段记录](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/entry_trace.jsonl) · [现场结果与资源回执](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/result.json)

### 独立审阅、离线修复与结论

最终 RAW_PREFIX=PASS、INDEPENDENT_SEMANTICS=PASS、formal_complete=true；PHYSICAL_STOP 单独保留 STOP_UNCONFIRMED。原场景身份、Force 数值、共享物理 owner、业务/Camera 和交接消费者都通过，surface 交付消费者重开四份扫描文件，按原深度、内外参重算 WORLD 点坐标并验证收据、奖励和终态。

首次顺序审阅读完 1,493,491 行、5,426,449,253 字节，单遍解码，封印及 SHA-256 `dc662a7e304e47b4b93638a6fa67cb08ddc94c6683d34e6ad2579ea174de50a9` 通过。五个正式消费者的 verified 均为 true。首遍整体仍记录 INCOMPLETE：本轮用于摘取时间线的附加读取器在 #643181 对同条 Native 反馈重复传入 sequence；附加读取器被纳入总体语义合取，导致该投影错误影响首遍汇总。首遍 JSON、原始时间线和 Journal 均原样保留。

离线修正了时间线的该字段，并把附加观察与正式审阅汇总解耦。对完整原文件流式重验 SHA，复算两个原 checkpoint 的前缀哈希，仅对 #642883–646571 共 3689 行重新解码。恢复 #643181 的 r1 双目标反馈，核查其 prior_step=4059、当前 Physics=4060、旧 capture 身份、两类 getter 与零速度目标；定向窗口与原时间线重叠事件逐项一致。窗口同时包含原 cancel guard、Release、退役与下一 OPEN。以首遍已完成且逐项一致的五个正式 sink 输出恢复其内存表示，再调用原正式最终汇总逻辑，得到通过。没有重算一次未经验证的 Native 结果，没有重开 App，也没有重跑第二遍全量语义审阅。首次独审用时 2429.734 s（40 min 30 s）；定向哈希、窗口重放及汇总用时 6.187 s，两段工作合计约 40 min 36 s。实际 Native 和这两段独审核心工作合计约 3 h 17 min 4 s，均为各段用时相加。[首遍正式结果（保留 INCOMPLETE）](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/s2_natural_independent_review.json) · [定向复核与最终通过收据](../../../../../../../../logs/scan_assignment/s3_c_recovery/targeted_review.json) · [复核脚本](../../../../../../../../logs/scan_assignment/s3_c_recovery/repro/reconcile_review.py)

### 阶段交接与证据索引

建议将 S3-A 的接口识别、S3-B 的 CPU 接入与本次 Native 实证合并提交 GPT 审阅。此次证明持续性 pair-specific 执行输入限制下的一条仿真恢复链。自然动力学卡滞、硬件故障、永久物理不可达及多场景泛化均无此项结论。普通 Release 后同一 Pair 的 Authority 合法性与 session/Camera 历史资格差异仍是训练前边界。S2、Phase B 保持原收口。本轮没有部署新控制器、修改增益/资产/已安装包、清理历史文件、训练、修改 Git 索引或提交历史。S3 最终关闭待 GPT 决定。

| 结论 | 复核入口 | 证据范围 |
|---|---|---|
| 合同与案例来源 | [S3-A](../20261129/LIFECYCLE_MRTA_S3_A_NATIVE_EXECUTION_FAILURE_INTERFACE_GAP_ASSESSMENT_REPORT.md) · [S3-B](../20261129/LIFECYCLE_MRTA_S3_B_NATIVE_EXECUTION_FAILURE_RECOVERY_INTEGRATION_AND_CPU_VERIFICATION_REPORT.md) · [历史 S2](../20261129/M3_N4_S2_B_R6_H_R2_NATIVE_FORCE_DRIVE_FULL_REVALIDATION_ACCEPTANCE_REPORT.md) | 历史与 CPU 依据；本次实跑身份以 pilot/preflight 为准 |
| 运行、实际源与收据 | [Journal](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/probe_trace.jsonl) · [时间线](../../../../../../../../logs/scan_assignment/s3_c_recovery/independent_timeline.json) | 以表中序号查原始行，首遍时间线缺少的一条反馈见定向复核 |
| 逐槽奖励与真实扫描 | [reward JSONL](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/nearest_reward.jsonl) · [原扫描目录](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/capture) | 788 槽、四组实际原件；只在本机忽略的日志目录留存 |
| 独审和关闭 | [定向复核](../../../../../../../../logs/scan_assignment/s3_c_recovery/targeted_review.json) · [首次审阅](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/s2_natural_independent_review.json) · [owner](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/owner.json) · [关闭 trace](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/entry_trace.jsonl) | 业务终态、物理停止观察、进程自然退出各有独立证据范围 |
