# S5-C-R1 · 碰撞细化集成修复与 M3/N50 Native 学习复测

2026-11-30（Asia/Shanghai）。唯一一次 fresh Native retest 已退出。**首拍几何依赖修复通过；真实采样、分配、扫描和奖励已进入 Collector；首次 HAPPO 更新前由跨机器人几何守卫中断。**

| 判项 | 结果 | 验证边界 |
|---|---|---|
| Collision refinement repair | PASS | 定向 CPU 回归及正式场景的 3 × 10 个 authored snapshots，三机 refiner 摘要与 payload 相符 |
| Native initialization | PASS | 首个 Physics post、三机 OPEN、真实 stochastic Actor 与 Resolver Claim 均已发生 |
| Learning experiment | BLOCKED_BEFORE_U1 | K1 完成 149/256，4 个策略样本、1 次真实 Complete、0 次优化、0 个 checkpoint |
| 首个新阻断 | CROSS_ROBOT_AABB_GUARD | post 1797，r0/r1 的 AGV 网格包围盒在候选姿态组合中触发守卫；同拍实际反馈姿态的这对包围盒仍有正间隔 |

## Part A — Integration Repair

### 首错、依赖与修复

R0 在 Physics pre/post 1/1、completed time 0.0083333338 s 进入 `sequential_legacy_callback` 后报 `OBSERVATION_CONTRACT_NOT_ESTABLISHED / KeyError('_collision_refiner')`。当时三机 Native views、正式工件及参数读取均已建立，首个 OPEN、U0 及业务 D12 均未建立。重核了 R0 审阅中列出的 11 项冻结配置和证据 SHA。原报告及失败记录可分别复查。[R0 主报告](LIFECYCLE_MRTA_S5_C_M3_N50_EFFECTIVE_NATIVE_ON_POLICY_LEARNING_PILOT_REPORT.md) · [R0 原始结果](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/episode_000/result.json)

| 接线 | 触发条件及实际变化 |
|---|---|
| 场景合同和装配 | `_workpiece_pair_refinement` 读取现有 `layout_b_workpiece`。该 Layout-B 工件装配实际安装 `link6_static_mesh_v1` 消费者。`geometry_contract` 与 `author_mounted_scene` 共用选择结果，并向每个 namespace 的 mounted producer 传入实际 profile/scenario 配置。以前装配已选中该工件，但快照生产又单独要求场景 ID 位于 `LAYOUT_B_IDS`。 [场景代码](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) |
| 生产与恢复 | mounted producer 从 composed USD 的 authored colliders 建立真实局部顶点、刚体/shape 绑定和摘要。`restore_context` 对照 producer 配置、可用的场景身份、既有 canonical 配置、payload 摘要和逐 shape 身份。旧审阅包若同时没有生产选择和场景身份，保留历史 ID 校验。已有特种 carrier 几何选择继续沿用。 [生产](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py) · [恢复](../../../../../../../../scripts/environments/_cr12_authored_collision_refinement.py) |
| 物理消费者 | 首拍及后续 `validate_team_candidates` 调用每机 mounted geometry 和 `require_pairs`，后者对实际 link_6 及 scanner 几何执行工件 mesh 检查。原拒绝条件和已有物理守卫继续执行。 [工件几何检查](../../../../../../../../scripts/environments/_cr12_workpiece_pairs.py) |
| 取证 | 初始化时记录每机实际 restored identity，Lightweight 保留 payload/config/shape 身份。bounded runner 将恢复、mounted producer 和工件消费者纳入直接输入指纹。 [运行时](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [Lightweight](../../../../../../../../scripts/environments/_cr12_lightweight_recording.py) · [训练入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) |

没有新增 M/N 或 prepared-surface 场景名分支。普通 demo geometry 使用原合同。变更范围限于几何依赖、身份取证和定向测试；Force Drive、Carrier、RGB-D/OFF、Authority、Resolver、Reward/GAE/HAPPO 及普通 recovery 均沿用已冻结入口。M10/N300 Native 超出本次验证范围。

### 定向 CPU 验证

在 `C:/isaacenvs/isaac45_harl/python.exe` 执行 `-B -m pytest -q source/isaaclab_tasks/test/test_cr12_surface_refinement_integration.py source/isaaclab_tasks/test/test_cr12_authored_collision_refinement.py`，6 项通过（启动前 5.91 s，收尾复查 5.60 s）。新回归从正式 `s5_c_u8.json` 加载 scenario，在内存 core USD Stage 组合真实资产，清除初次恢复的对象后从 payload 再恢复，逐项比对路径、顶点字节摘要和生产者身份。以数值 FK 初态经过团队 guard 的各候选分支，三机末端工件 pair 都返回分离。错配另一场景的配置得到身份错误，将真实末端实体中心移到工件三角形中心后，消费者抛出 `MOUNTED_GEOMETRY_FAILURE`。同测覆盖既有 S4 工件场景和默认无工件细化场景。此项 CPU 验证使用 USD 与数值样本；PhysX 回调证据来自以下正式 retest。[集成回归](../../../../../../../../source/isaaclab_tasks/test/test_cr12_surface_refinement_integration.py) · [已有细化回归](../../../../../../../../source/isaaclab_tasks/test/test_cr12_authored_collision_refinement.py)

### 首次 Native Physics post 与 OPEN

Native 同一进程、同一新场景的首拍建立三份 `mounted_native_sample`（journal sequence 247/248/249），Physics pre/post 1/1。每机 10 个 authored shape identity，以下 payload 身份均等于该机实际恢复对象身份。选择版本为 `authored_body_vertex_support_v1`。原始 result 保存每机完整 payload，离线复核重算了 payload SHA 及全部 30 项 shape identity，与初始化事件一致。[实际 payload](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/attempt_01/episode_000/result.json) · [首个物理块](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/attempt_01/episode_000/experiment/00000001-43fe81a36a263c6810bb679140f91b797087e44255621229e8e7f7c2035dc940.z)

| Robot | Payload SHA-256 = restored SHA-256 | 首次局部 → 全局 | 合法任务数 | 实际 logprob |
|---|---|---|---:|---:|
| r0 | `dadb4d7874a8916f3709fb85923e93ac23825067558333ae025991724bfe548e` | 12 → 88 | 28 | −3.356590 |
| r1 | `073c9be1847038f998b56eb1ea9460ec9666e8d2413684b27c1442af7f9c13b2` | 37 → 52 | 37 | −3.631018 |
| r2 | `0702690ed21461c03cf85a975986133f39beeec18c84be87bfd9f8f9d5fc1f98` | 16 → 103 | 49 | −3.932609 |

同一 OPEN 的三台实际机器人 DVM 均为 true，七个 padding 行没有 Actor 样本。三项均为三机共享任务，提案各异，Resolver 三项均返回 `NEW_CLAIM_SELECTED`。三个不同 capture binding 在首个业务区间前生效。首个完整 D12 从 Physics step 2 到 14，Collector 收到 −0.0004。上述数据直接覆盖 R0 中断位置，且来自同一次正式学习运行。

## Part B — Native Learning Experiment

### 冻结条件与运行身份

| 项目 | 正式 R1 |
|---|---|
| 输入 | HEAD `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`，带当时工作树修改；正式配置文件 SHA-256 `3b7d8630856290d2e85614229dabce21b886dabccd4da14ea6a749d156d567b2` |
| 实例 | E1，Actual M3/N50，capacity 10/300，Actor / instance seed 均为 20261130，fresh draw 0 |
| Pool | `574557bdaefaff964f9c511863e037f7f268ac571fc9ef4767703b92283b5374` |
| Taskset | `8cb9ed4aed008fc388a7981627c3f4c9896a390a5bee2efbe65426809f9432d2` |
| Execution graph | `2f7a43a52709756de8423e578173df060c7c566339a16c1a047a595e0bcbd274` |
| 权限图 | 114 条许可边，36 个共享目标（28 个三机共享，8 个 r1/r2 共享）；专属目标 r1 有 1 个、r2 有 13 个。各机器人候选为 28/37/49 |
| 时间与学习 | Physics 120 Hz，D12=12，H=60000 业务区间 / 500 s / 5000 D12，K256 × U8，计划 2048 D12 / 204.8 s，总 LR schedule 24，每个 reviewed U 发布 checkpoint。团队奖励为 ΔComplete − 0.004 × Δ业务秒 |
| 执行 | Headless Lightweight，bounded HAPPO stochastic Actor，固定关节连接 Kinematic Carrier 与 Dynamic AGV，CR12 六轴 Force Drive 与正式 scanner；原工作档线加速度 0.20 m/s²、线速度上限 3 m/s、偏航速度 0.35 rad/s、角加速度 0.30 rad/s²，`execution_recovery=None` |
| 资源计划 | owned/cumulative 28800 s、playing 28680 s，`RESOURCE_ESTIMATES_ONLY`，父监督器 owned/cumulative hard deadline 均为 null。启动前可用 RAM 15,137,906,688 B，磁盘 196,908,228,608 B，RTX 4060 Ti 空闲 6882/8188 MiB，未发现冲突 Kit。运行目录独立 |

R1 直接输入指纹 43 项，R0 为 40 项；新增 3 项在 runner 的直接输入清单中，另有 runner、scene、runtime、Lightweight 四个已记录文件的指纹发生变化。五项资产摘要与 R0 一致。首抽完整局部映射、每个输入的实际摘要和复现实验配置可独立复查。[冻结配置](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v1/s5_c_u8.json) · [R1 pilot](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/attempt_01/pilot.json) · [首抽实例](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/attempt_01/episode_000/instance.json)


### 采样、分配与执行负载

| Rollout | 完整 D12 / 计划 | 实际机器人行 / padding 行 | DVM=true 及真实 Actor 样本 | 单候选 / 多候选 / 主动 NO-CLAIM | 强制延续 | Critic 收集 / 优化消费 | Claim / Complete |
|---|---:|---:|---:|---:|---:|---:|---:|
| K1 未满 | 149 / 256 | 447 / 1043 | 4 | 0 / 4 / 0 | 443 | 149 / 0 | 4 / 1 |
| K2–K8 | 未启动 | — | — | — | — | — | — |

149 个完整窗口中有 2 个 OPEN 含策略决策。首次三机有共同合法目标的机会，实际各取不同任务。D12 139 仅 r2 可重新选择，46 个合法任务中抽到局部 9 / 全局 43，logprob −3.863990，Resolver 接受。该目标仅 r1/r2 可做。全程无 simultaneous contention、无冲突败方、无 external proposal。r0/r1/r2 各取样 1/1/2 次，领取 1/1/2 项，完成 0/0/1 项；r2 的两项均是共享任务，其 13 个专属目标尚无领取证据。四次有效动作均为 U0 下的原始提案，均与 effective assignment 相同。实际机器人 DVM 占 4/447；其余是被占用机器人的延续。七个 padding 行另计。第 150 个已打开窗口的三机均为强制延续，未产生新的可训练样本。[逐槽行为流水](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/attempt_01/training_slots.jsonl) · [逐决策与 binding 明细](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/review.json)

### 唯一完成与信用归属

| 阶段 | 实际观察 |
|---|---|
| 行为与认领 | K1/D12 1，r2 提案局部 16、全局 103，logprob −3.932609，claim token 0。统一标识为 `s5_c_r1_m3n50_u8_attempt_01_episode_000_e0_r2_t16_claim0_capture` |
| 执行与测量 | 路线 step 794 完成，914 开始机械臂定位，1651 Camera ON，1653 收到 fresh 数据并确认 OFF。RGBA 480×640×4，深度 480×640，有效点 307200。acquire 和 delivery 使用同一 capture 及 RGBA SHA；深度/点云 SHA 见统计。Lightweight 保留元数据和摘要 |
| 业务与 Collector | step 1658，K1/D12 138，Authority receipt 138，ΔComplete=1，已交付 RGB-D。该槽 reward +0.9996；其他 148 槽各 −0.0004，合计 +0.9404。Claim 至 Complete 相隔 1657 个 Physics 间隔，约 13.808 s |
| 领取后的学习信用 | Claim 和 Complete 同属计划中的 K1，相隔 137 槽。K1 未封满，149 槽全部留在未消费尾段，领取和完成都没有进入 GAE/returns、S10 或实际优化。此例没有跨 K bootstrap 或 Critic 价值传播结果 |

Collector 的 149 个 Critic 前向标量最小/均值/最大为 2.171517 / 2.722244 / 3.137981。149 个已写槽均为非 terminal，bootstrap 路径标签为 `NEXT_CURRENT`。U1–U8 均无 reviewed S10、Actor/Critic 梯度步或发布代。优化消费的 Actor 样本和 Critic 槽均为 0。Loss、训练 advantage/returns、优化 LR、ValueNorm 代际变化、梯度和训练参数变化均无已执行更新可报告。没有可供同态概率比较的 U1 模型。训练流水记录 6 个事件、149 槽均 fsync，导出错误为空。发布清单为空，完整 checkpoint manifest 数为 0；可核查 `latest_checkpoint=null` 与 checkpoint inventory。[训练事件](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/attempt_01/training_events.jsonl) · [K1 未消费归档](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/attempt_01/training_rollout_000001.json) · [训练进度](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/attempt_01/training_progress.json)

### 新首错、未消费尾段与关闭

Physics step 1797（14.975001 s）在 `sequential_legacy_callback` 进入跨机包围盒检查，得到 `DriveCheckError / cross_geometry / Forbidden cross-robot AABB overlap`。左右对象为 `/World/CR12_0/agv/collisions/agv_collision/mesh` 和 `/World/CR12_1/agv/collisions/agv_collision/mesh`。两车均在 ROUTE，分别已提交及完成 1795/1862、1795/2337 个路线目标。r2 此时持有第二个 Claim（局部 9），处于 DEPARTING；其离站子阶段仍经过机械臂控制。没有发生合法 Episode terminal、Terminal ACK 或新实例抽取。[原始首错与三机活动状态](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/attempt_01/episode_000/probe_result.json)

团队 guard 检查实际、候选中点、终点及其混合组合。失败记录显示 100 对逻辑 mesh 候选，经粗筛后检查到第一对便拒绝；`contact_proven=false`。用结果中两车真实 collider 局部 bounds、每侧 2 mm margin 和封存 step 1797 变换，按生产公式离线复算：实际/实际间隔 **+3.045194 mm**；失败记录中两姿态的间隔 **−0.057774 mm**，复现原值。左矩阵与 r0 实际反馈逐元素相同，右矩阵相对 r1 实际反馈在 x/y 分别偏移约 +2.753/+0.124 mm。原首错未记录候选组合编号。这个窗口支持候选包围盒拒绝；真实实体接触、接触力及路径最终是否相交均未得到证明。[团队候选生成](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) · [AABB 守卫](../../../../../../../../scripts/environments/_cr12_runtime_support.py) · [离线复核](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/review_run.py)

原守卫抛错后，Host 的 `pump_to_pause → advance_d12` 将 probe 首错传回正在采集 K1 的 `driver.run_update`，训练记录 `interrupted`。最后完整 D12 149 覆盖 step 1778–1790；D12 150 已打开并走了 7/12 个区间，缺少完整转移。共 1795 个业务 Physics 间隔，149 个完整块加 1 个 seal chunk；逐块 SHA/previous 链与 149 个 Collector prefix 逐一核对。最后完整 rollout、reviewed S10 和 checkpoint 均为空。已消费 D12 为 0。首错源时钟即 stop intent，原故障关闭时钟生效。[Host traceback](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/attempt_01/native.json) · [原始关闭记录](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/attempt_01/episode_000/result.json)

封存时 `physical_stop=STOP_UNCONFIRMED`。最终记录中 simulation.stop 已返回，`simulation_stopped_event_observed=true`；主清理资格字段同时记录 `NOT_OBSERVED_NO_FAILURE_RECOVERY_UPDATE`，未取得该清理上下文。App.close 已开始，返回未观察到。父监督器记录 1 个 App 启动、exit code 0、无强杀、剩余 owned PID 为空。[Owner](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/attempt_01/owner.json)

### 墙钟、吞吐与资源

| 指标 | 实测值 |
|---|---:|
| Owned setup 至 rollout_begin（含 App 构造 7.667 s） | 26.773 s |
| K1 collection，自 rollout_begin 至首错 | 1089.134 s |
| 实际优化 / checkpoint | 0 / 0 s |
| 首错至 owned tree 退出（含训练中断结算） | 10.312 s |
| Total owned wall | 1126.219 s，约 18 分 46 秒 |
| 业务时间 | Collector 14.900 s；含未满 D12 尾部的物理业务时长 1795/120 ≈ 14.958 s |
| 每 owned 小时 D12 / Actor / 多任务 Actor | 476.28 / 12.79 / 12.79 |
| 每 owned 小时 Critic 收集 / 消费 / Authority Complete | 476.28 / 0 / 3.20 |
| 内存 | 子进程关闭前峰值 6,684,663,808 B；进程树 30 s 采样 RSS 最大 7,140,245,504 B |
| GPU | 38 次资源采样；整卡显存使用最高 3709 MiB，进程独占显存读数未取得 |
| 磁盘 | attempt 文件长度合计 43,330,673 B；NTFS 文件分配量合计 43,647,768 B。压缩物理块 3,074,199 B，训练流水及归档 1,013,004 B，checkpoint 0 B |

这些速率以本次实测 owned wall 为分母，包含 setup 和 teardown，来自中断前缀。采集占 owned 时间约 96.7%；可定位到 Native 物理推进与逐拍检查的采集阶段，各 SDK 调用或单项 guard 的独立 CPU/GPU 耗时没有逐项计时。本轮只观察到行为策略 U0。10 小时及 8 小时资源计划均未触发停止。[资源采样](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/resources.csv) · [分段时钟与统计](../../../../../../../../logs/scan_assignment/s5_c_r1_m3n50_u8/review.json)

### 结论与最小后续建议

修复消除了首拍快照缺失，正式 E1/M3/N50 已从四个真实策略样本产生四次 Claim，并把一次真实完成奖励交给 Collector。后续研究的具体阻断在两台移动 AGV 同时接近时的跨机候选几何；本轮尚无完成奖励被优化消费、策略改进、收敛或大规模泛化证据。Phase A、Phase B、S2、S3、S4、S5-A、S5-B 保持 CLOSED。

下一步建议以已封存的 r0→88、r1→52 路线和 step 1796–1797 为输入，离线核对时间对齐的路线参考、混合候选姿态及两车近距互斥协调位置，再决定是否需要修改调度或路线协调。此次只执行一个 fresh attempt，原守卫在实测中生效。仓库暂存区为空，未创建 Git 提交。
