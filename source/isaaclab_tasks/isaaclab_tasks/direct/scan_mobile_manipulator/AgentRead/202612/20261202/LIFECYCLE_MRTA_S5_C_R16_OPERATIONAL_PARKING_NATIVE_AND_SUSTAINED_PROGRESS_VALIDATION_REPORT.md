# S5-C-R16 · 业务停车 Native 验证与持续任务推进

**已完成 180.0 业务秒行政评价窗，最后一个 D12 的 episode terminal 为 false。** 单次运行结算 1800 个完整 D12、22 次 Claim、19/50 项 Authority Complete。r1/global93 的 WAIT 为 651 个实际 interval，恢复运输的 post 为 8534。

## A · 业务停车限值与 CPU 回归

R15 独立审阅已通过。用户选取较大的工程冗余，历史驻留窗口在 2e-4 和 5e-4 下均已 100% 覆盖。R16 生产代码只改统一的 AGV 业务停车常量，WORLD 三维线速度和角速度分别取 ≤0.0005 m/s 和 ≤0.0005 rad/s。离站延后重评、首运等待、续运 WAIT 入场及维持、WAIT 后发车、R11 驶离候选均使用该合同。历史 PARK、Carrier、整队严格静止阻挡见证均保留 1e-4。关节上限 0.01 rad/s，固定站 0.0005 m / 0.001 rad，安装、运输包络、每侧 2 mm WORLD 余量及控制事务沿用原实现。[统一限值](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) · [运行消费者](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

两处定向测试文件更新了合格残差和越界样本。分进程 pytest 通过 16 + 3 + 7 项、另 16 个子测试。线速及角速等于限值时通过，下一可表示超限值、非有限量、三维合成超限、竖直抬升、roll 和运动起始均被拒绝。0.00035 区间的正例通过时，Carrier、关节、反馈、pending、binding、包络等反例仍由原保护拒绝。R11 原封存正负例及恢复发车均通过，包括目标受阻继续 WAIT。[CPU 复算入口](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/repro/cpu_regression.py) · [停车与准入](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/pytest_parking.txt) · [首运等待](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/pytest_first_wait.txt) · [业务与奖励](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/pytest_business.txt) · [保护反例](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/controls.json) · [R11 回归](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/egress_regression.json)

R14 封存状态独立回放，r1/global93/local6、token 8、原请求、零新增本机 Carrier 运输包、实际控制双目标回读和生命周期语义得到逐项核对。三拍的 CPU 结果如下。[封存回放](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/sealed_replay.json)

| R14 post | 原严格停车 | R16 业务停车 | CPU 提交 command | 下一真实反馈匹配 |
|---:|---|---|---:|---|
| 7871 | False | True | 7872 | 未观察到 |
| 7880 | True | True | 7881 | 7881 |
| 7881 | False | True | 7882 | 未观察到 |

合成固定 Carrier 慢漂移以 0.00035 m/s 连续行进，速度每拍合格，第 172 个 interval（1.433 s）同时超过原固定站和安装位置容差。新上限在 120 Hz 的单拍尺度为 4.167 µm 或 µrad，恒定同向运动约 1 s 可累积 0.5 mm、2 s 可累积 0.001 rad。持续驻留需结合实际位姿和独立保护判断。

## B · Native 输入身份与评价配置

同一 61 文件集合的 R15 SHA-256 为 `d3479b4534cdd5a3e8ca7e970618127907064dae4dcd9fd8af72387a1ae4c80e`，R16 为 `62e627bbfff46b03e3d70f9a1a38ee3106c6c501ba673dd9f9e23be88e84546d`。新增评价入口和同源只读观测器后共 63 个直接输入、5 项资产，直接输入集合 SHA 为 `a6ffa028201a1f37b1f526259690eb34e3dec42125cbbb53ac642d556588412a`。父进程和实际子进程均执行原 verify_inputs，结束后再次核对。HEAD `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`。[冻结清单](../../../../../../../../logs/scan_assignment/s5_c_r16_operational_parking_progress_m3n50/attempt_01/preflight.json) · [评价入口](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/repro/evaluate.py)

E1、actual M3/N50、capacity M10/N300、cr12_s5_surface_pool_v2 draw 1，104 条许可边。Headless、Lightweight，真实相机路径。120 Hz、12 个 Physics interval/D12、1800 D12 行政窗、500 s episode horizon、execution_recovery=None。任务 SHA `61cfda2538eb173b420827574e81302a810118d4b69d0cc5f980968367f68345`，执行 SHA `9122f1be76dff61584568ea756908bfa88e1403ed248d6150c374eaa6430a212`。Native 子进程加载的 AGV 业务线速/角速为 0.0005 m/s、0.0005 rad/s，历史高精度停车分别为 0.0001 m/s、0.0001 rad/s。沿用原 Carrier、几何、W8、交付及关闭预算，墙钟采用 RESOURCE_ESTIMATES_ONLY。[实际进程记录](../../../../../../../../logs/scan_assignment/s5_c_r16_operational_parking_progress_m3n50/attempt_01/native.json)

从真实初始场景出发，经 OPEN、Resolver、Authority、binding 和路线准入执行。外部分配前缀依次为 r2/112、r0/138、r1/62，后继为 r0/91、r2/9、r1/71→69。各机独立转 Nearest。global47 与 global93 由原 Nearest 和合法 mask 决定。首拍已记录机器人量与 R9 的独立重建一致。

## C · r1/global93 停车交接与实测保持

Departure 首次到位 post 7883。首次 WAIT post 7883。首个完整 WAIT D12 第 658 个（post 7887–7898）。完整 WAIT D12 共 54 个。随后实际发车 post 8534。[交接记录](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/handoff.json)

目标绑定 token 8、local 6。实际等待 5.425 s。观察到的重评见证 start_blocked × 53、egress_not_established × 1、goal_blocked × 2。实测关节 q 与 WAIT 锁存的最大绝对差 0.0 rad。
窄窗共有 27/27 对相邻位置/速度控制回读匹配，比较 owner、command ID、步号与目标 getter。观测到 110 次同队几何结果 （PASS × 110），跨机与跨 Carrier 最小分离轴间距分别为 0.496872、1.217277 m。旁路观测异常 0 次。
每次队伍几何检查覆盖 27 种实际反馈与标称 FK 中点、端点的混合组合。相邻实测源及投影检查沿用原运行路径。
三机最终 Carrier 提交尝试与返回数分别为 [7500, 5958, 6264]，与所有实际到站路线的包数逐机相等。结合 WAIT 重评的固定计数，核实等待期间新增运输包为 0。

入场 post 的原始三维线速为 8.987318e-05 m/s、角速为 7.738088e-05 rad/s。此时 Carrier 运输提交尝试与返回均已记录，计数为 2149 / 2149。

实际 WAIT 651 拍（post 7884–8534），两项 AGV 三维速度同时满足 1e-4 / 2e-4 / 5e-4 的拍数为 651 / 651 / 651。介于 R15 和 R16 之间 0 拍，最长连续 0 拍。

| 实测量 | 三维线量峰值 | 角量峰值 |
|---|---:|---:|
| WORLD 原始速度 (m/s, rad/s) | 9.576674e-05 | 9.423421e-05 |
| 相邻实测位姿差分 (m/s, rad/s) | 9.542701e-05 | 0 |
| 固定站误差 (m, rad) | 6.372243e-07 | 4.716165e-07 |
| Carrier–AGV (m, rad) | 2.425507e-06 | 4.00181e-07 |
| Carrier–root (m, rad) | 2.402882e-06 | 4.00181e-07 |
| root–AGV (m, rad) | 5.960464e-08 | 0 |
| 安装相对离站起点的变化 (m, rad) | 2.050954e-06 | 8.364609e-07 |
| Carrier 速度 (m/s, rad/s) | 0 | 0 |

WAIT 首末 WORLD 位移 [0.0, 0.0, -1.1920928955078125e-07] m，从首 WAIT 样本的最大位置偏离 5.74806e-07 m，关节速度峰值 0.000607511 rad/s。
本次目标交接和全部 WAIT 样本也落在 R15 的速度范围内。这段实测验证了新配置下的保持与控制过程，无法单凭这次运行量化扩大限值的净收益。

| 绑定 | WAIT 物理拍 | 超过 2e-4 且 ≤5e-4 | 在重评时观测的累计 Carrier 尝试数 | 见证 |
|---|---:|---:|---|---|
| r0/g91 | 1083 | 0 | 1923 | start_blocked × 91、concurrent_route_aabb × 1 |
| r1/g93 | 651 | 0 | 2149 | start_blocked × 53、egress_not_established × 1、goal_blocked × 2 |
| r2/g131 | 909 | 0 | 5843 | start_blocked × 76、egress_not_established × 1 |
| r2/g21 | 8522 | 0 | 6264 | goal_blocked × 629、start_blocked × 82 |
| r0/g107 | 7068 | 0 | 7500 | goal_blocked × 589 |

全队 18233 个 WAIT 样本中，9293 个超过历史 1e-4 的至少一项速度限值。落入 (2e-4, 5e-4] 新增速度区间的有 0 个。

每拍使用完整 WORLD 三维范数。统计按已执行 interval 对齐，同一 post 内的重评可多次发出见证。目标旁路仅在交接附近读回详细事务，长时段速度与位姿来自原 Lightweight 轨迹。[各机 WAIT 全样本汇总](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/team_wait.json) · [目标抽样和交接邻域](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/parking_trace.csv)

## D · 后继运输、交付与分配

| 任务 | 路线发车 post | 到站 post | Authority Complete post |
|---|---:|---:|---:|
| r0/global91 | 4718 | 10041 | 10742 |
| r2/global9 | 4507 | 7479 | 8186 |
| r1/global93 | 8534 | 8744 | 9458 |

| 机器人 | 实际 Claim（global 顺序） | Complete | 有效分配行 | Nearest 有效行 |
|---|---|---:|---:|---:|
| r0 | 138 → 91 → 29 → 35 → 107 | 4 | 6 | 3 |
| r1 | 62 → 71 → 69 → 47 → 93 → 126 → 94 → 86 → 114 → 14 → 52 → 38 | 11 | 14 | 9 |
| r2 | 112 → 9 → 131 → 23 → 21 | 4 | 5 | 3 |

实际阶段按 D12 开始时的逐机前缀完成情况结算。分配器记录 0 个前缀分叉。
与 R14 的同序 Claim 首个差异在第 7 项，R14 为 r1/global69 post 4118，R16 为 r1/global69 post 4130。
与 R14 的同序 Authority Complete 首个差异在第 4 项，R14 为 r1/global71 post 4118，R16 为 r1/global71 post 4130。
R14 在 post 7871 到位，7880 入 WAIT，7881 触发原持续保持守卫。此次按各自产生的 post 对齐事件，封存回放中的 7881 未用作本次运行起点。

- controlled 为 D12 1–473，有效行 10、Nearest 行 0、交付 5。
- mixed 为 D12 474–895，有效行 5、Nearest 行 5、交付 5。
- all_nearest 为 D12 896–1800，有效行 10、Nearest 行 10、交付 9。

全部机器人合计 151.942 robot·s 的路线 WAIT。按每个实际 WAIT interval 开始前最近一次重评的见证归类，其中 121.917 robot·s 含 goal_blocked（80.2%）。持续时间反映沿用的准入状态，见证次数另列。按同一 Physics interval 的三机阶段对齐，整队同时 WAIT 0.000 s，最长连续 0.000 s。

- r2/global21 从 post 13080 至 21602 保持等待，共 71.017 业务秒。实测原因与同伴编号 goal_blocked（r0）、start_blocked（r0）。
- r0/global107 从 post 14534 至 21602 保持等待，共 58.900 业务秒。实测原因与同伴编号 goal_blocked（r2）。

目标侧占位是本次已观察路线等待时间的主要来源。
本轮没有触发严格静止的整队阻挡见证。现有首运见证要求所有已绑定请求均在 WAIT_FIRST_ROUTE 并有持续的刚性阻挡证据。另一入口要求全部机器人无绑定、处于空闲、严格驻停且剩余有效需求均受阻。已绑定的后继任务可以合法等待同伴。

真实交付 global 顺序为 [62, 138, 112, 71, 69, 47, 9, 93, 131, 91, 126, 29, 23, 94, 35, 86, 114, 14, 52]。19 次相机链同时记录 fresh、业务 OFF、确认及 Authority 收据。[交付事件](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/delivery.json) · [有效分配行](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/allocation_events.csv)

相机 ON 到 fresh 数据接收的最大实测墙钟为 4.314 s，ON 到 OFF 确认最长 4.388 s。

## E · 共同业务窗、任务进度与成本

最终完成比例 38.0%，归一化 Coverage AUC 0.19138889。按 Authority 完成时刻积分，分母为 50 × 180.0 s。最长无有效行 217 D12，最长无交付 21.8 s，净奖励 18.280000，1800 个奖励行。

| 机器人 | 运输 s | 定位 s | 观测 s | 扫描保持 s | 完成保持 s | 离站 s | 等待 s | 其他 s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| r0 | 62.492 | 24.333 | 1.008 | 0.100 | 0.208 | 23.833 | 67.925 | 0.100 |
| r1 | 49.642 | 64.092 | 1.008 | 0.250 | 0.583 | 58.800 | 5.425 | 0.200 |
| r2 | 52.192 | 24.217 | 1.008 | 0.100 | 0.117 | 23.775 | 78.592 | 0.000 |

| 对照 | 共同窗 s | 历史/R16 完成数 | 历史/R16 AUC | 历史/R16 有效行 |
|---|---:|---|---|---|
| R9 | 179.2 | 9 / 19 | 0.12083705 / 0.19054687 | 17 / 25 |
| R12 | 65.5 | 6 / 6 | 0.05523664 / 0.05514504 | 12 / 12 |
| R14 | 65.6 | 6 / 6 | 0.05533537 / 0.05524390 | 12 / 12 |

R9 含 on-policy 采样，R12/R14/R16 用外部前缀转 Nearest。对照仅使用各自封存的完整 D12，支持工程进度比较。监督墙钟 5.415 h，吞吐 332.41 D12/h，649 次取样的进程树 RSS 峰值 5.87 GiB，整板 GPU 峰值 4432 MiB，最低系统可用 RAM 7.77 GiB。实验分块 30.44 MiB。[运行成本](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/operation_cost.json) · [共同窗口](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/common_windows.json)

## F · 停止源及关闭证据

已完成 180.0 业务秒行政评价窗，最后一个 D12 的 episode terminal 为 false。 最后完整 post 21602，收录完整 D12 后额外的 Physics interval 为 0。严格 SPATIAL_CLEARANCE_UNAVAILABLE 见证事件数 0。
实际 App 启动 1 次，子进程退出码 0，监督强制终止 False，残留 []。simulation_stop 请求/返回 True/True，STOPPED 事件 True，最终时序中的 App.close 调用开始已观察到，调用返回未观察到。调用前 result.json 快照中的 app_close_started=False，app_close_returned=NOT_OBSERVED。stop intent 封存时 physical_stop=STOP_UNCONFIRMED。
封存 first_failure 为空，result.json 二次故障数为 0。本次 19 项业务交付均有 Authority/相机收据，episode terminal ACK 计数为 0。
关闭轨迹（单调秒） stop_intent 1222362.203 → timeline_stop_begin 1222380.843 → timeline_stop_return 1222380.843 → STOPPED_observed 1222380.921 → source_on_shutdown_return 1222391.750 → app_close_call_begin 1222407.250。[运行首错与封存](../../../../../../../../logs/scan_assignment/s5_c_r16_operational_parking_progress_m3n50/attempt_01/probe_result.json) · [时序](../../../../../../../../logs/scan_assignment/s5_c_r16_operational_parking_progress_m3n50/attempt_01/entry_trace.jsonl) · [监督收据](../../../../../../../../logs/scan_assignment/s5_c_r16_operational_parking_progress_m3n50/attempt_01/owner.json)

## G · 验证边界与审阅点

R8 路线感知分配、R11 驶离与同伴恢复发车、R13 延后保持以及 R14 的真实 WAIT 失格各沿用其历史证据。R15 的标定与本轮三个独立反例属于 CPU 证据。此次新 Native 证据限于本实例的实际交接、扫描及执行前缀。不同机器人构型、规模及未触发分支仍待验证。
本实例已验证业务停车、持续保持、恢复发车及交付。建议独立审阅后收束停车专项。后续 MRTA 分析可优先复用 r0/global107 与 r2/global21 的目标侧互阻轨迹，评价另有可选任务时的分配机会。

U8 manifest 复核 SHA-256 `6124e5f38a2c5e775e8e3c5ebc5048d03d2d8406b61299df78c8ebe42223520d`。completed_update=8、next_update=9、schedule=24，累计优化消费 2048 D12。本次 optimization_updates=0，新 checkpoint=0。评价奖励存入独立账本。停止于 GPT 独立审阅点。

复算脚本均位于本机实验目录。封存后，从仓库根使用原解释器运行 [finish.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/repro/finish.py) 可重算汇总。[handoff.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/repro/handoff.py)、[team_wait.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/repro/team_wait.py)、[review_r16.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/repro/review_r16.py) 分别给出目标窗口、全机 WAIT 和业务指标。[业务指标](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/metrics.json) · [每机统计](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/per_robot.csv)
