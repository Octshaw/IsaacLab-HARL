# S1-R1 · 点到点路径规划集成与自然执行准备

2026-11-25。工作树起点 `23770d9d83781d49c6a3ac345773b48ca8ddfb08`。本轮保留此前未提交成果与 S1 六边输入。两次受控 App 使用 S1 完整精度的主方案。路线开发、候选搜索、nearest 和并行几何复核均在 CPU 完成。

## 审阅结论

r2/t3 已用实际 mounted Camera 取得同帧 RGB-D 和可独立重建的 WORLD 点云。r0/t3 在第 9 个物理边界触发原 35 mrad 保护。r0/t3 ↔ t0 的单机接续均通过有限 CPU 几何抽样和完整理想反馈 A2。原无许可的六个 Pair 均找到首站、IK、A2 和非零离站主方案；新实验输入采用全部 12 边，覆盖仍为四个任务。

**新版输入可加载，完整自然四任务的成功条件尚未成立。** 实际 nearest 首轮现在是 r0/t3、r1/t2、r2/t0。三条首站轨迹按同一时钟推进时，728 个抽样边界中 222 个出现同伴几何拒绝，首次在第 5,320 步命中 r0/r2。该次检查使用理想轨迹，尚无 Native 接触事件。首轮还包含已实测失败的 r0/t3。[实际分配](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/nearest_open.json) · [同伴几何回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/nearest_initial_geometry.json) · [新版自然输入](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/routed_input.json)

## 两次受控 Native 实验

Actual M3/N4、Capacity 10/300、三台 mounted CR12、Headless/D3D12。Q2 和 Q0 都从 `prepared_execution.json` 的固定 Station/IK 建立初态，用实际反馈、原 ActualStartReference/DLS/Integrator、position/velocity setter 和 getter。三机 C1 的参数一致。保持 2 mm、0.25°、0.01 rad/s 和连续 1 s 的原稳定窗口。本轮无 PLAY 后逐步状态注入。业务链从受控请求开始，两个实验都没有自然 Claim、Carrier 绕行、Authority Complete 或 Reward。[隔离入口](../../../../../../../../scripts/environments/run_cr12_isolated_camera.py) · [S1 固定执行图](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/prepared_execution.json)

| 实验 | 物理及业务结果 | owned-tree |
|---|---|---:|
| Q2，r2/t3，最终 branch 0，J2 模型静载约 −118.90 Nm | 245 次双目标提交。Physics 242 到位，121 个连续样本横跨 1.00000005 s。窗口末值 0.07896 mm、0.00548°、0.006397 rad/s。随后 ON、真实扫描、custody、SUCCEEDED_OFF。 | 283.625 s |
| Q0，r0/t3，当前历史主方案 | 8 次双目标提交。Physics 9，t=0.0750000 s，上一活动 J2 间隙 −34.990430 mrad，按原算法复算的下一未提交提案 −35.010105 mrad；setter 前报 COMMAND_REJECTED。此时 1.36685 mm、0.07151°、最大关节速度 0.025381 rad/s。未到位、无扫描。 | 36.469 s |

Q2 的 SWH 264 / renderer 250 使用该请求在 Physics 243 的源，接收于 Physics 245。独立审阅重开 640×480 PNG、float32 深度和 PLY，在原 0.100–0.500 m 筛选后保留 307,200 点，实际光轴范围 0.258191–0.306192 m。按实测 view/projection 重建并转 float32 后，WORLD XYZ 与 PLY 逐点相等。实际渲染与物理 Scanner 位姿差约 0.0780 mm、0.00009429 rad。九条几何射线中八条首交为选定蒙皮，另一条 (80,400) 首交其他网格组件，预测/实测光轴深度均约 0.277739 m。独立核对了专属产品、generation、实际源时钟、custody 摘要、OFF 后禁用更新。[PNG](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/Q2/attempt_01/capture.png) · [NPY](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/Q2/attempt_01/depth.npy) · [WORLD PLY](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/Q2/attempt_01/pointcloud_world.ply) · [Metadata](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/Q2/attempt_01/capture_metadata.json) · [独立扫描审阅](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/Q2/attempt_01/independent_scan_review.json) · [物理反馈](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/Q2/attempt_01/feedback.json)

Q0 的首错可从原始 Journal、逐步活动命令与实际 q/dq 复原。无变化重试、静载优化或 C1 整定均未开展。正常 App **2/2**，工程备用 **0/1**，fresh App **2/3**，累计 **320.094/1200 s**，最长 **283.625/600 s**。两次均 exit 0、未强制终止、剩余 PID 为空，simulation stop 返回、STOPPED 和 source cleanup 已观察。两次 App.close 的返回均为 NOT_OBSERVED。[Q0 反馈](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/Q0/attempt_01/feedback.json) · [未提交提案](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/Q0_rejected_proposal.json) · [Q0 首错](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/Q0/attempt_01/probe_result.json) · [Q2 owner](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/Q2/attempt_01/owner.json) · [Q0 owner](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/Q0/attempt_01/owner.json)

两次 preflight 的全部 JSON 输入哈希均与收口文件一致，保存的完整 Station 与关节种子逐值匹配 prepared_execution。路径集成与回放代码在受控实验期间继续开发，收口源码相对 Q2、Q0 分别有 8、5 个输入文件哈希不同。两次 App 的证据归属各自冻结的 preflight，最终自然消费者另有 CPU 验证。[输入复核](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/native_input_comparison.json)

## 原路线能力与本轮接入

| 步骤 | 核查及修改 |
|---|---|
| 首站生成 | S1 `prepare` 枚举相同 WORLD Station，以起止直线到工件 AABB 和停放同伴的距离作廉价筛查。原流程只把直线通过的候选交给后续 IK。历史 482/504 候选的独立复算精确重现 422/456 次拒绝。 |
| 几何路径 | 仓库已有 `_cr12_transport_path.check_path` 可检查给定折线、转向与包络；原两条实际调用链没有障碍搜索。Isaac Lab 导航任务和本机 Isaac Sim 4.5 的 robot_motion 路径接口各有自己的场景、控制器或机械臂模型。本机已经安装 NetworkX 3.4.2，二维有限通行图直接使用其 `nx.dijkstra_path(graph,start,goal,weight='weight')`。许可证 BSD-3-Clause，未更改环境；同版本环境无需安装，其他部署需提供 `networkx==3.4.2`。 |
| 分段与时间参数化 | 原编译器接受实际起点、固定终站，直线位移与 yaw 由五次时间曲线生成，编译 actual carrier→AGV 的冻结 M0 和 float32 targets。新版直线优先；受阻且端点可用时在工件/支架总包围盒与两名同伴的膨胀包围盒角点间建可见边，再由 NetworkX 找路。0.35 m 是通行节点在保守外沿外的偏移。每段独立平滑起停，在中间点连续切换，yaw 按累计路长插值到最近目标角；保持原共享速度、角速度、加速度、量化检查和终点两次重复。 |
| 有效边界 | 基座平面半径 0.6801684 m 来自 AGV 原始几何，任意偏航均被该圆包含。同伴半径由当前各体碰撞角点与 Scanner WORLD 位置计算。搜索域沿用 WORLD ±8 m。有限角点图、外接圆和全高工件投影均可能造成保守拒绝。原 integrated 机械臂运输包络、完整工件与支架的几何、同伴实际姿态及每步运行保护继续由原消费者复核。 |
| Native 与回放 | 原 Native Carrier setter、真实反馈、关节保持、接触和跨机候选保护继续生效。固定版本的自然消费者在绑定后使用当前样本；运输包络不满足且原因仅为原包络不包含时，先完成已保存的非零离站，再读当前真实 Carrier/AGV 与同伴位姿编译。低频 route_begin 保存选择方式、坐标、各段步数、配置/版本、代价和原始目标。数值 reviewer 用自己的已读样本独立重新规划、编译并对比目标数组，沿用 setter、返回、下一相邻源消费校验；有实际观测时按相邻 AGV WORLD XY 累计运输距离和观测时长。 |

规划失败在输出 Carrier 目标前写入带 binding、source、端点、同伴占位和阻断类型的 `m2_route_unavailable`，经原首错锁存及停止收尾。现有 shared Release 有独立的稳定无数据取消、固定清空/同伴停靠和退让证据要求；路线失败本身无法签发 Release 或 Reassign。发生此类失败时不伪造取消或擅自释放任务。[路径适配](../../../../../../../../scripts/environments/_cr12_point_to_point.py) · [规划配置](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/route_planner.json) · [已有距离与折线检查](../../../../../../../../scripts/environments/_cr12_transport_path.py) · [路线编译器](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) · [NetworkX Dijkstra 官方接口](https://networkx.org/documentation/networkx-3.4/reference/algorithms/generated/networkx.algorithms.shortest_paths.weighted.dijkstra_path.html) · [原交付/释放合同](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_execution_adapter.py)

## r0 两个方向的接续

起点是原任务完成时的非零 q/dq 与对应 Station。离站按固定基座执行，随后从离站结束时的 AGV/Carrier 参考及同伴位姿独立编译两个方向。此对照中同伴在初始停车位。原直线 2.898970 m，两个方向各有 85 次抽样拒绝。两个方向的所有 WORLD waypoint 如下，z 均为 0.053 m，列为 (x, y, yaw rad)。

| 方向 | 起点 → 中间点 → 终点 | 非零离站 | 编译区间 | 到下一目标 A2 |
|---|---|---:|---|---:|
| t3→t0 | (2.491947, 0.708432, −2.880588) → (2.830168, −1.873168, −3.564942) → (1.120943, −1.845854, 2.268928) | 4394 步 | 7019 + 4609 | 6329 步 |
| t0→t3 | (1.120943, −1.845854, 2.268928) → (2.830168, −1.873168, 2.718243) → (2.491947, 0.708432, −2.880588) | 6351 步 | 4609 + 7019 | 4415 步 |

每个方向长 4.313105 m，11,628 个运动间隔，11,631 次 Carrier 提交，名义运动时间 96.900005 s。离站结束的原运输包络余量分别 +0.04146/+0.05050 m。每次运输编译验证全部 float32 目标，理想反馈逐步运行关节保持；原几何每 40 步及末点、中间接点前/中/后共核查 295 个样本，各方向零拒绝。Carrier 命令峰值分别为 0.083470/0.083462 m/s 和约 0.021942 rad/s。独立计时复算路径搜索分别为 1.51/0.92 ms，不含编译和几何回放。两段末端 A2 均到位且无几何错误。实测绕行动态代价、接触、真实连续扫描仍待 Native。[t3→t0 完整回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/chain_0_3_0.json) · [t0→t3 完整回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/chain_0_0_3.json) · [计时](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/planner_times_seconds.json) · [WORLD XY 路线图](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/r0_routes.png)

## 固定候选与完整执行域

同一 CSV、场景、驱动、原 Station 搜索参数与 IK 分支。固定对照为每个目标 9 个角 × 5 个伸距 × 3 个侧向偏移，每个机器人 135 站。表中“绕行”指原直线被拒而新几何筛查通过。完整主方案另需 IK/FK、静载/命令余量、实际已编译首站路线、原几何及理想反馈 A2。复用键包含规划配置、适配源码、地图及运动参数；路线依赖变化会重审整条执行方案，独立几何/IK 计算可复用。按有界批次找到主方案后停止。对 S1 两组历史精确候选集合另行复算，r0/t0 482 次中 60 直线、118 绕行、304 终点受工件阻挡；r2/t3 504 次中 48 直线、9 绕行、447 终点受工件阻挡。[自动准备与复用](../../../../../../../../scripts/environments/prepare_cr12_execution_domain.py) · [历史候选逐条对照](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/fixed_s1_selections.json)

| 额外候选池 ID | 直线 | 绕行 | S1 主方案 → 本轮 CPU 主方案 | 本轮入围路径长度 m（r0/r1/r2） | 准备 s |
|---:|---:|---:|---|---|---:|
| 0 | 22 | 137 | 无 → 无，几何及 IK/FK 拒绝 | — | 20.61 |
| 8 | 2 | 136 | 无 → 无，几何及 IK/FK 拒绝 | — | 20.70 |
| 17 | 7 | 2 | 无 → 无，IK/FK 拒绝 | — | 1.00 |
| 27 | 5 | 10 | r2 → r0/r1/r2 | 4.867 / 11.553 / 1.658 | 131.09 |
| 31 | 7 | 10 | r2 → r0/r1/r2 | 4.585 / 11.590 / 1.272 | 121.80 |

五目标共 2,025 次 robot/Station 比较，43 条直线、295 条绕行，1,687 个终点拒绝（仅工件 1,657，仅同伴 16，两者 14）。本次五组均检查 135 个不同站位；实际有 pending 机器人的绕行进入 IK 分析合计 295 次，同站多机共享分支。新增四条 CPU 边，有方案的目标仍是 2/5。额外视点无 Native 实验。[固定几何对照](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/fixed_extra.json) · [含 IK、分支、耗时的主方案证据](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/extra/preparation.json)

| N4 Pair | 固定站直线/绕行 | 当前许可来源 | 当前方案首路 m | 当前构型受控 Native 证据 |
|---|---:|---|---:|---|
| r0/t0 | 6/32 | 保留 S1 | 3.873 | S1 P0B 扫描通过 |
| r0/t1 | 0/48 | 新增 | 8.990 | 未测 |
| r0/t2 | 0/11 | 新增 | 10.659 | 未测 |
| r0/t3 | 0/7 | 保留历史 Station | 2.511 | Q0 第 9 步触发保护 |
| r1/t0 | 0/38 | 新增 | 7.049 | 未测 |
| r1/t1 | 23/25 | 保留 | 2.360 | 当前扫描未验证；历史有命令间隙首错 |
| r1/t2 | 6/5 | 保留 | 2.408 | R6-R2 V1 扫描通过 |
| r1/t3 | 0/7 | 新增 | 11.596 | 未测 |
| r2/t0 | 0/38 | 新增 | 7.968 | 未测 |
| r2/t1 | 0/48 | 新增 | 5.555 | 未测 |
| r2/t2 | 7/6 | 保留 | 1.407 | 当前扫描未验证 |
| r2/t3 | 7/0 | 保留 S1 最终构型 | 1.894 | Q2 扫描通过 |

N4 固定初筛共 1,620 次，49 直线、265 绕行、1,306 个终点阻断（仅工件 1,300，仅同伴 4，两者 2）。两个固定集合均无旧直线通过而新版拒绝的样本，也无起点无效、搜索无解或坐标范围触发；“终点阻断”是当前投影模型的判断。完整 N4 搜索只对原缺失的六条边执行。按 t0/t1/t2/t3，实际访问 25/53/135/135 个不同站，进入后续分析的机器人绕行数为 26/46/11/7；各组耗时 127.1/204.8/75.1/77.7 s，可并行，不宜相加当作单进程墙钟。主要后续拒绝包括完整几何、IK/FK、静载和个别 route/A2。六条新增边均有实际非零离站 waypoint。六条原边的固定方案单独重编译，全部首路目标序列 SHA 与旧编译相同，重新抽样零拒绝。表中固定集合和保留的历史可执行 Station 是不同集合，特别是 r0/t3。[N4 固定集合](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/fixed_n4.json) · [旧六边复核](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/retained.json) · [各选定路径与转点几何](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/selected_paths.json) · [t0](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/n4_0/preparation.json) · [t1](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/n4_1/preparation.json) · [t2](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/n4_2/preparation.json) · [t3](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/n4_3/preparation.json) · [历史 Pair 盘点](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/prepared_pair_inventory.json)

## 自然输入、回放与 S2 边界

`run_cr12_native_bounded_training.py --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/routed_input.json` 仍需显式 horizon、request wall、owned wall。实际参数解析到 supervisor 入口已在 CPU 截获，冻结输入校验和合同复原通过。长期配置全在版本化目录。保留三机 C1、共享速度余量、原 A2、W8、reviewed Camera、冻结测量/RGB-D、accepted_window_v1 OFF、原数值和业务 reviewer。正式 surface 启动器与隔离入口一样拥有自己的 Stage；本机 AppLauncher 的筛选同样会丢弃 create_new_stage=False。本轮复用原最小转发，在实际 Launcher 生成 SimulationApp 参数之后、创建 App 之前截获 False。该项没有独立 Native 启动。[自然 CLI](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [输入复原](../../../../../../../../scripts/environments/_cr12_m2_a_representative.py) · [配置所有者](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [新版 Execution Map](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/routed_execution.json) · [离站配置](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/routed_departures.json) · [CLI 回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/cli.json) · [Launcher 回执](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/launcher.json)

实际 CPU 初始开局由原 nearest、Resolver 和 Authority 得到提案及有效分配 [3,2,0]，掩码 [1,10,301]，三个 claim 均获准。新剩余任务为 t1，后续谁能领取取决于实际完成与边界。将另外两机固定在各自首轮目标终姿时，r1/t2→t1 可以非零离站 4,956 步，直达 1.844289 m / 4,975 次提交，A2 再用 4,499 步。r0/t3→t1 与 r2/t0→t1 在同一占位假设下，目标被同伴保守足迹挡住。三条独立首路同步推进的 r0/r2 交叉问题更早出现。本轮保留全部 CPU 可行边，没有改 nearest 的 Scanner WORLD 距离、任务 ID、reward、网络或占有语义。[r0 接续](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/occupied_0_3_1.json) · [r1 接续](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/occupied_1_2_1.json) · [r2 接续](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/occupied_2_0_1.json)

定向回放使用原 MultiRobotRuntime、MultiRobotArmSession、NumPy adapter、独立 NumericSourceSink，从显式的合成已退役边界开始。覆盖历史直线、新直线、合法绕行、r0/t3 非零离站 4,394 次实际生产者提案/提交/理想反馈后绕行（Physics 1025→5419）、错误起点、目标站、waypoint 顺序、float32 数组篡改、稳定之前及运输过程中截断。直接/绕行夹具也调用实际生产者的 Carrier setter 包装，在设备 double 收到 float32/uint32 后，用下一相邻样本验证一次提交、返回和消费。公共候选和业务退役起点由夹具给定；真实 Native 绕行的逐步反馈仍未取得。兼容性测试覆盖 N4/N50、历史输入、不同 CSV、实际初始 mask、nearest/reward/lifecycle 入口；路线配置变化会使方案依赖键改变，同目标公共 IK 可继续命中。[实际路由消费者](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [关节会话](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [独立 reviewer](../../../../../../../../scripts/environments/_cr12_multi_robot_numeric_review.py) · [生产者→消费者用例](../../../../../../../../source/isaaclab_tasks/test/test_cr12_departure_numeric_replay.py) · [规划/复用用例](../../../../../../../../source/isaaclab_tasks/test/test_cr12_point_to_point.py) · [独立回放汇总](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/replay_summary.json) · [兼容性测试](../../../../../../../../logs/scan_assignment/20261125_m3n4_s1_r1/compatibility.txt)

最终定向结果为 **29 个不同 CPU 用例通过**（6 个正向/历史回放，3 个路径范围、无路失败前缀与缓存用例，20 个兼容性用例）。两个不同 CSV 的选定绕行方案另用最终代码在固定 Station 复跑，完整 float32 路线 SHA 和 A2 末 q 均与主搜索一致。

**S2 预算建议。** 当前有明确的首轮并行几何拒绝和 r0/t3 反馈首错。若下一阶段先验证自然入口的真实首错，可按 5,320 步附近的参考几何给 D12 对齐的 H=6,000；历史 0.83–0.93 wall s/步、本次 Q2 的 261.485 s PLAY / 245 ≈ 1.07 wall s/步，折合约 1.4–1.8 小时 PLAY，加启动收尾可预留约 2 小时。若另行授权做长程观测，r2/t0 单首站已需 21,484 次提交、120 个观察间隔及 7,128 步 A2；r1 的 t2→t1 再需 14,430 步。历史 r0 的 t3→t0 两站链则在首站完成后需 22,354 步。可从 36,000–48,000 步（12 对齐）估算约 8.3–14.3 小时 PLAY，整 App 约 9–16 小时，最长单请求可预留约 8–10 小时。估算未测长程日志 I/O、并发成本与请求次序；延长时间本身不能消除已见首错。S2 未启动。

已获支持的分类为 `CARRIER_ROUTE_CAPABILITY_AUDIT_COMPLETE`、`EXISTING_POINT_TO_POINT_PLANNER_INTEGRATED`、`R0_BIDIRECTIONAL_TASK_TRANSITION_CPU_RECOVERED`、`ROUTE_AWARE_EXECUTION_PREPARATION_VERIFIED`、`EXECUTION_DOMAIN_COMPARISON_COMPLETE`、`ROUTE_NUMERIC_REPLAY_CPU_VERIFIED` 和 `M3N4_R2_T3_REPRESENTATIVE_SCAN_VERIFIED`。r0/t3 的代表性扫描未通过。新版配置的文件、加载及 CPU 消费准备已完成；由于已知首轮阻断，整体 `M3N4_NATURAL_EXECUTION_CONFIG_READY` 保留。无完整自然 episode、训练或 Git 提交。

其他涉及的实现包括 [场景读取及路线预算](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py)、[首站编译](../../../../../../../../scripts/environments/analyze_cr12_m3n50_multitask.py)、[首站 A2/路径回执](../../../../../../../../scripts/environments/analyze_cr12_surface_schedule.py) 和 [接续运动与几何](../../../../../../../../scripts/environments/analyze_cr12_m3n50_recovery.py)。实验原始数据保留在本机忽略目录；新配置不读取这些日志。
