# S5-C-R11 · 分层路线可行性与受限驶离候选

2026-12-01 · Lifecycle-aware Dynamic MRTA · Actual M3/N50 · bounded capacity 10/300

## Part A — Executive Summary

**分类为 `S5-C-R11-EGRESS-CPU-VERIFIED-NATIVE-PENDING`。** 正式发车入口已能恢复 R10 的早期驶离机会。在封存 post 4507 输入上，r2 保留 global9 绑定，通过完整名义复核并进入 `ROUTE`。r0 的危险驶离继续等待。当 r2 按该参考前进 211 包，post 4718 的 r0 可通过原 planner 和原准入发往 global91。实际首包写入、物理反馈、并行相机交付以及 R11 的 Native 进展均待验证。[发车事务](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/transactions.json)

驶入调查取得一个附有后继离站依据的条件性正例，也保留了一个运输成功但定位失败的负例。普通运输抽查未找到通过完整复核的更短路线。S5-B 的大部分目标拒绝涉及工件。生产变化限于已绑定、已完成 departure、合法停车的单个起点 peer 盘。当前停止于 GPT 独立审阅。[驶入](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/goal_approach.json) · [普通运输](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/ordinary_routes.json) · [历史准备](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/historical_counts.json)

## Part B — Hierarchical Route Design

原链路从同一时钟的实际反馈生成 `peer_disks`。选择器以 AGV 的 0.6801684 m 半径、各同伴当前形状推得的圆盘和工件边界快速判断点和线段，再由原编译器生成 direct 或 detour 的 Carrier 参考。该半径只描述底座的简化范围。正常候选沿用 R8 的 preclaim 和 actual launch 检查。每拍仍由原运行时几何、伺服、Carrier 写入及反馈守卫负责。[选择器](../../../../../../../../scripts/environments/_cr12_point_to_point.py) · [参考编译](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) · [运行时](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

补充入口 `_blocked_route_candidate → egress_candidate → launch` 保留首次 `m2_route_unavailable`，在原 continuation wait 成立后，识别仅覆盖起点的一台 peer。等待资格沿用实际停车、关节速度、运输包络、前路线提交数、交付、请求、相机、pending/command 及 owner 检查。真实 departure 达成时记录来源。首次运输、未收拢/尚在运动、普通等待来源、工件或坐标拒绝、多个起点同伴和证据不足，都不产生补充准入。[候选与实际准入](../../../../../../../../scripts/environments/_cr12_route_admission.py) · [原等待与交接](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

`START_OVERLAP_EGRESS` 描述来源。原 `selection` 决定路径类型。只在生成候选的临时 disk 列表里去掉已识别的一项，再调用原 selector 与 compiler。保留原 Station、工件、运输 latch、profile 和其他占位。证据关联 robot、task、binding、source clock、原拒绝和全部 disks、隔离 disk、waypoints、B0/A0/M0、实际参考 SHA、同伴 phase/剩余包索引与 SHA。轻量日志在 `m2_route_begin` 也保留候选来源。后续可复用“先生成、再恢复全队验证、最后准入”的接口；本轮生产只注册驶离来源。[轻量记录](../../../../../../../../scripts/environments/_cr12_lightweight_recording.py)

## Part C — Start-overlap Egress

| 封存边界与对象 | CPU 正式入口结果 |
|---|---|
| 3635 · r0 → global91 | 原始 `start_blocked`。首次详细检查在 interval 184 的 AGV×AGV 处终止，旧绑定和停驻保持。再次计算时，waypoints 的向内前缀直接排除该路线。 |
| 4507 · r0 → global91 | 已在等待，生产重评以向内前缀早退。用同一实际输入独立走详细检查，仍为 interval 184，r0 endpoint × r2 actual，间隔约 −0.478 mm。 |
| 4507 · r2 → global9 | 原始 `start_blocked`，仅暂时隔离 r0。生成 **2972 包 detour**，24.767 业务秒。整段 SHA 与 R10 相同。两台同伴、工件与终点驻留复核通过，原 `admit_waiting_transport` 生效，route 起点的 submitted 仍为 0。 |
| 条件性 4514 / 4718 · r0 | r2 名义推进 7 包时 r0 继续等待。推进 211 包时，全部原 peer disks 均参与普通 detour，r0 的 5321 包通过 R8 实际发车入口，r2 尚余 2761 包。 |
| 21506 · r2 → global9 | 原始 `start_blocked`。仅隔离 r0 后，r1 触发 `goal_blocked`，流程结束于原等待。没有第二次隔离。 |

r2 参考 SHA 为 `7352ded70be92430c12b992666e71d778494087842181e982ca4cac90f9b5b70`，r0 条件性普通参考为 `dea2afec29f678f520431cabb85465bc990f5c7f106de12e6c7d39c23ca4d307`。约 1.758 业务秒来自 211 个实际频率间隔。在 CPU 反事实中按名义 Carrier/AGV 及 latch 更新 r2，r0/r1 仍取各历史边界的实测姿态。历史 Native 中两台车均未按这些新路线发车。[事务明细](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/transactions.json) · [独立反例及同边界在途路线身份](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/identity.json)

**驶离拓扑。** 对原 waypoints、逐包解码 AGV 中心及实测挂载下的 midpoint/endpoint 折线，逐线段求距原圆心最近点。在盘内检查相对已达最大半径的回退，理想折线要求单调，解码参考只使用编译器已有位置量化上界解释浮点抖动。首次严格出盘后，所有剩余线段按原盘的闭边界排除再次相交。4507 的目标包索引 0–200 仍在盘内，201 首次出盘。证据中含 A0 的点序号为 202。含半步的折线核查了 5944 段。[实现与索引定义](../../../../../../../../scripts/environments/_cr12_route_refinement.py)

**几何范围。** 发车先根据当下所有 slot 构造 R8 实测、midpoint、endpoint 及首段速度投影，逐个对齐全部在途参考，最后一包后继续驻留。整段 broad phase 排除有 WORLD 分离轴的 interval，剩下的使用原 mixed shape 检查，保留每侧 2 mm。对成功候选也检查其余同伴之间的占位、各同伴的实际局部姿态及已知剩余运输。停车同伴采用当前 hold 或当前姿态，未知的后续伸臂、反馈误差和跟踪轨迹留待运行时。[R8 envelope 与比较](../../../../../../../../scripts/environments/_cr12_route_compatibility.py)

本车实测和首段名义/投影的中点、端点交给原 mounted、transport envelope、自碰、Carrier、ground 和 link6/Scanner–workpiece 消费者。固定 latch 和挂载下，后续包的相对自碰及 AGV 系包络保持刚体关系。仍在每个名义半步和端点检查 WORLD 地面间隔与 shape pair。WORLD AABB 无法区分时，用原 OBB/authored 支撑方向或原 Carrier box refiner，逐姿态重新计算 WORLD 双侧 margin 投影。静态工件采用包围全部 authored 三角形的整体和分组盒，按所有移动形状及 Carrier 的 WORLD 界筛查；分组仍无法证明分离就保留等待。这可能遗漏其他可行补充候选。原逐拍运行时检查继续执行。以上证据覆盖离散参考与驻留。[局部批处理](../../../../../../../../scripts/environments/_cr12_route_refinement.py) · [原 mounted consumer](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py) · [工件几何](../../../../../../../../scripts/environments/_cr12_workpiece_pairs.py)

## Part D — Goal-overlap Approach Assessment

planner 的 `goal_blocked` 是路径生成前的目标点粗筛。Dynamic Station Mask 在真实 OPEN 针对未绑定机器人，用目标 AGV 形状与同伴实测/已绑定 Station 的占位比较。Accepted Station conflict 发生在同一轮提案的 Station 兼容性仲裁。到站反馈与末端姿态、后续定位和 Scanner 则各有实际执行守卫。S5-B 的静态 pair 拒绝还取决于准备时的初始布局与有限方案。这些机制所用的时间、几何与决策对象不同。[动态 Station 构造](../../../../../../../../scripts/environments/_cr12_spatial_allocation.py) · [正式运行链路](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

- **21506 的负例。** 生产只得到 C 表所列的第二个拒绝。R10 的双盘隔离仅用于诊断。2972 包和收拢驻留通过，但在定位 interval 282，r2 link4 midpoint × r1 Scanner actual 间隔 −2.057 mm，此后冲突延续到定位终姿。目标侧圆盘在此处保护了后续执行。[R10 定位明细](../../../../../../../../logs/scan_assignment/20261201_s5_c_r10/departure_arrival.json)
- **新的条件性正例。** 在 4507 反事实中让 r2 抵达 global9 并达到已核查的扫描终姿。保持 r2 的伸臂占位，r1 固定于 4507 实测位置和当时姿态。r0 → global91 的起点可用，目标被 r2 半径 1.67461 m 的盘覆盖。单独隔离这个目标盘后，3012 包、25.100 业务秒、三机运输/驻留均通过。冻结相同同伴，原定位 455 个 interval（909 个不同关节姿态）及重复扫描终姿通过，最小 mixed 轴间隔约 +0.900 m。原回收段 459 个 interval（917 个不同姿态）及收拢运输包络也通过。[完整驶入、定位和回收证据](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/goal_approach.json)
- **后继依据。** 回收后前往该 Episode 的 local1/global110，普通 planner 在起点仍被 r2 盘覆盖。只用原盘隔离生成的 2756 包驶离候选通过逐段单调、不重入、全队运输与驻留。这是一条有依据的后继方向。上述扫描姿态属于名义几何终姿，Camera 数据、OFF、交付、Actor 是否选择该后继及未来 r1 动作均未知。[后继参考与几何](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/goal_approach.json)

因此存在从运输、定位到特定后继离站均有几何依据的驶入样本。未来可继续调查单个目标侧 peer 盘、可识别的进入后缀、已知 Station/终姿与后继会车条件。发车前需复核运输到站、展开定位路径、扫描驻留和合理离站依据，并对真实到站反馈重新建证。R8 mixed、R7 定位/工件工具可复用。单一正例、一个明确负例和未知未来占位，尚不足以开启通用生产驶入放行。

## Part E — Route and Task-domain Conservatism

| 样本 | 普通长度 / 参考时间 | 单盘诊断长度 / 参考时间 | 还原实际同伴与已知在途参考后的结果 |
|---|---:|---:|---|
| post 2，r2 原 Native 首运 | 7.337 m / 23.925 s | 7.554 m / 24.225 s | 原 SHA 复现，历史实际起步至到站 23.925001 s。该边界两条名义运输均通过，去掉一个盘后原有限路网选出更长路线。 |
| 条件性 post 4718，r0 | 14.065 m / 44.342 s | 7.481 m / 25.100 s | 原路线通过，较短路线在 interval 383 发生 r0 × r2 AGV mixed 拒绝，−1.730 mm。 |
| 条件性 post 4838，r0 | 14.340 m / 44.825 s | 7.481 m / 25.100 s | 原路线通过，较短路线在 interval 384 触发同一形状对，−1.118 mm。同步纳入 r1 已发车的真实剩余参考。 |

后两行的两台车次序属于 R10 反事实，表中时间均为参考业务时间。三行普通/诊断方案的 compile wall 分别约 3.05/2.92、5.21/3.02、5.34/2.97 s，几何复核分别约 0.10/0.10、0.36/0.32、0.37/0.33 s。每一项保留原始秒数和首次拒绝形状。这三个样本没有支持生产捷径或域平均收益。[逐案词典与计时](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/ordinary_routes.json)

![三种情况的等比例 WORLD XY 路线，分别为起点驶离、goal 驶入与后继、移动同伴前方的捷径](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/route_cases.png)

图中灰框为规划使用的工件 WORLD 边界，橙色点线为 peer 盘，浅橙区再加 mover 半径。左图实色轮廓取自封存姿态下的 authored 形状 XY 投影。右图叉号为较短候选首次拒绝时 r0 的位置。截面投影用于定位，判定取自三维几何。[等比例原图](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/route_cases.png)

**S5-B 的 432 条准备边。** 144 个目标产生 152 条已支持边。其余 280 条的原记录为 156 条目标阻挡、83 条有限 IK 搜索未取得原目标、32 条工件几何反例、6 条跨机包围盒反例、3 条姿态碰撞包围体反例。按原 S5-B Station 平移公式、初始同伴和原 selector，本轮复现全部 156 个目标拒绝：149 仅工件，3 仅同伴，4 两者均有。涉及初始同伴的 7 条中，2 条在准备 Station 的零关节构型下连底座/Carrier 的 WORLD 包围体也违反原跨机判据，5 条与命中的初始同伴在这一端点分离。[逐边 CSV](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/historical_goal_pairs.csv) · [S5-B 原报告](../../202611/20261130/LIFECYCLE_MRTA_S5_B_M3_N50_MEASUREMENT_CONSISTENT_TASK_DOMAIN_AND_NATIVE_TRAINING_INTEGRATION_REPORT.md)

在 149 条仅工件的记录里按原顺序等距抽 6 条，直接测试固定 Station 的 AGV authored 顶点凸包与原工件三角形。g1/r0、g21/r1、g51/r1、g96/r1、g115/r1 出现源几何相交；g77/r0 的三个底座形状和 Carrier cube 均获得分离证明。后者值得后续针对该 Station 继续核查，途经路线、机械臂 IK 与扫描仍未知。六条的比例不外推。v2 维持 144 个候选、71 个可抽目标、152 条许可边，pool SHA 为 `0063670a184d2f6fe26b9f0d403bc433893f9e659d2f2c2ece4a32a9482fa780`。[六个 Station 的 face/support 证据](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/historical_station_sample.json) · [v2 文件指纹](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/environment_identity.json)

## Part F — CPU Verification

两组定向 pytest 共 **38 项通过**。第一组 26 项覆盖新前缀的线段内穿越、出盘后重入、边界相切、量化和非法数值，单/多盘来源、几何不明、正常路线、等待、剩余路线与轻量证据。第二组 12 项覆盖原首运等待、Claim 仲裁、真实 bounded Actor/Collector 的历史采样与奖励消费入口。两组在独立进程运行，因为前一组的 CPU fixture 会阻止 Torch 导入。学习回归在优化入口前截获数据，没有执行 optimizer.step。[新增测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_route_refinement.py) · [完整命令及结果](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/verification.json)

- **真实函数，封存输入。** 回放使用 R9 压缩 Journal 的哈希、实测 AGV、q/dq、root/Carrier、速度，合成与 R10 一致的 FK body poses，并从实测 Carrier 变换重建 float32 四元数包。使用原 slot、session 方法、编译器、几何及 `MultiRobotRuntime._begin_route`；既有绑定/交付按封存状态注入，权限读回由身份断言代替。每次检查 request 和 binding 对象均保留，Carrier 尝试数没有增加。post 4514/4718 回放直接调用 WAIT 重评的生产入口；`_dispatch` 的边界筛选及原停车反馈另由测试覆盖。未推进物理设备或真实发出首包。[事务回放](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/repro/egress.py) · [R10 封存状态](../../../../../../../../logs/scan_assignment/20261201_s5_c_r10/blocking_states.json)
- **失效与重新检查。** 改变 source clock、起步挂载、运输 latch、binding、第三车占位、同伴路线 SHA/索引、参考包字节、宣称 SHA 或解码参考，旧准入均无法通过。缺少第三车工件几何时也不能发车。第三车移到目标后重走完整入口，产生新的 `goal_blocked`。同一边界先准入 r2 后再详查 r0，原 R8 比较看到 r2 的全部 2972 个剩余包和新 SHA，拒绝两条不兼容路线。无需设定机器人优先级。[身份变化结果](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/identity.json) · [复算](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/repro/identity.py)
- **学习与时间。** 补充候选出现在后继绑定完成之后，沿用 Forced Continue、DVM=false 和原 proposal/effective 历史，没有 Actor 重采样、额外 Actor 行、Claim/Release 或 failed-pair。真实 D12 在原 bridge/ledger 记时，奖励仍为 ΔN_complete − 0.004 × Δτ_seconds；无交付的 0.1 业务秒为 −0.0004。Complete 仍依赖原 Camera/Authority 交付。R11 的 CPU 事务证据止于路线准入，完成奖励来自既有学习合同的定向回归。[学习事务断言](../../../../../../../../source/isaaclab_tasks/test/test_cr12_spatial_learning_transaction.py)

## Part G — Computational Cost

以下为本地 Windows CPU 墙钟。现有 R10 微基准取多次分布；R11 封存事务逐项计时，启动和 IO 条件会影响数值。细项存在包含关系。[R10 基线](../../../../../../../../logs/scan_assignment/20261201_s5_c_r10/planner_geometry.json) · [R11 各发车事务计时和内存](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/transactions.json)

| 范围 | 观测 |
|---|---|
| 普通粗筛与拒绝 | R10 warm selector 0.045–0.052 ms，peer disks 0.29–0.32 ms；原完整 compile 到拒绝 r0 约 5 ms、r2 约 10–11 ms。普通成功路线的 compile 示例见 E。 |
| 4507 r2 生成 | 重选 0.470 ms，理想 waypoint 前缀 0.078 ms，原 reference compilation 2.960 s。整个补充候选生成 2.961 s。 |
| 4507 r2 详细复核 | 参考 envelope 47.5 ms。两次 mover-peer broad-phase 分别 0.258、0.182 ms，含 mixed 比较分别 0.265、0.188 ms，本例均可由 broad-phase 分离。解码及实测挂载前缀 1.72 ms。 |
| 局部与工件 | 全队局部及其余两车互检 0.668 s。其中本车局部/首段工件 89.3 ms，全参考工件整体/分组合计 4.12 ms。本车有一组刚体 pair 需要支撑方向证明。整项补充准入复核 0.723 s。 |
| 端到端 | 4507 r2 从原拒绝到 `ROUTE` **3.753 s**。4718 的正常重编、在途同伴比较和发车重评 **5.428 s**。 |
| 负例和复用 | 3635 首次详细负例 3.098 s，其中 R8 详细比较按 32 个 interval 成批，含首冲突 184 的批次后停止。本次实际详查 192 个 interval。相同调用强制重进为 12.7 ms，4507/4514 的 r0 为 11.7/12.4 ms；新 waypoint/disk 的向内关系在整段编译前即可拒绝。21506 r2 第二盘拒绝为 37.5 ms。 |
| 内存 | 正例本车 envelope 4,858,464 B，常驻同伴各约 6.5 kB。以 20 ms 采样本次正例的进程工作集，相对入口增加约 30.0 MiB。独立身份实验的进程峰值约 1.45 GiB，包含加载 R9 大型原结果。采样峰值及 envelope 字节各有统计口径。 |

等待期间 `_dispatch` 比较原输入指纹。完全相同可跳过 `_begin_route`，本地 100 次精确指纹比较平均约 33 µs。细微反馈变化仍触发新判断，之前的成功没有跨边界发车效力。重复的 r0 反例通常可在亚毫秒量级的补充选择/前缀阶段排除。若变化后的候选仍有合格外向拓扑、却在靠后几何处失败，后续仍可能重新付出整段 compile/validation 成本。既有静态工件分组/FK 输入与单次 envelope 可复用；未添加按近似姿态复用的动态准入缓存。[复用和失效测试](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/identity.json)

**时钟。** departure 达到实测 monitor 后进入 `_waiting_main`。普通边界由 `CurrentBoundaryHandoff.finish` 等待原回调/owner 释放，然后 `after_outer_update → _dispatch_waiting → _dispatch → _begin_route`。有绑定的等待在真实 D12 OPEN 由 `open_bounded_d12` 开块后经同一 dispatch 路径重评。它与前置 preclaim 不是同一项计算。W8 固定 8 s 管理 owner/release 等待，在 main service 获准后执行的 3.753 s 不能直接当作 W8 等待时长。同步编译/复核会占用主线程，推迟下一次允许的 Physics 更新；同伴已起算的 capture 60 s、OFF 30 s、活动 completion tail 和交付/退役 10 s 仍有各自的墙钟与起止点。已结算交付之后的 dispatch 不计入已结束的 delivery 区间。资源模式对 task/PLAY 的适用性沿用原配置。尚无 R11 的 Native W8、Camera 或吞吐实测。[主线程与 OPEN](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [W8 交还顺序](../../../../../../../../scripts/environments/_cr12_multi_robot_handoff.py) · [活动时钟](../../../../../../../../scripts/environments/_cr12_failure_closeout_contract.py)

## Part H — Next Research Decision

1. **驶离具备进入受控 Native 验证的 CPU 依据。** 正式事务、完整名义几何、真实输入变化和反例均已覆盖。实际首包、跟踪、第三车运动和 Camera 期限是下一次验证的判据。
2. **R10 早期互阻具有明确的条件性解。** 4507 的 r2 与随后 4718 的 r0 提供具体、无新业务动作的次序。早期时机消失后的 21506 仍有真实定位风险。
3. **主要性能风险是同步 reference compilation。** 该项约 3 s，较长普通路线可超过 5 s。若后续 Native 显示期限或吞吐问题，优先剖析现有编译器的逐包构建/解码，并以完整 SHA、原 mixed 和量化依据验证等价性。
4. **驶入值得扩大定向离线样本。** 一个完整名义正例与一个到站后定位负例，支持将定位、扫描驻留、第三车占位及后继离站纳入同一调查。生产准入仍须更多实际证据。
5. **普通运输样本尚未给出可兑现的缩短收益。** 两条大幅缩短的路线均被移动同伴挡住。当前证据支持保持原 direct/detour。
6. **本次早期互阻无须 Release 或主动腾位。** 关于长期占位、其他任务序列和通用死锁仍留有不确定性。
7. **下一决策为独立审阅后是否进行有界 Native 评价。** 当前未发现必须优先处理的驶离正确性阻断。Native 目标与允许的更新数留给单独决策。

**恢复身份。** 实际 HEAD 为 `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`，分支 main 领先 9，入场已有未提交工作，索引为空。按 R9 pilot 的 53 个直接输入逐项校验，4 项变化为 runtime、route admission、轻量记录和有界训练启动器，另新增 refinement 文件。54 项当前指纹合并 SHA 为 `45feacb97a619b077d66477fbd24c9e2e49224fc471a3ac670126a7098c7c273`。此标识用于后续 environment-revised continuation。R9 U8 manifest SHA 为 `6124e5f38a2c5e775e8e3c5ebc5048d03d2d8406b61299df78c8ebe42223520d`，completed=8、next=9、schedule=24，累计 2048 D12，R9 未消费尾段 0。保留 U1–U8 代及 R5/R7 未消费历史。本轮只读核对 manifest、progression 与历史消费，未加载学习权重执行训练。Git index/历史、本轮优化步、新 checkpoint、Native App 调用均为零次写入或启动。[全部直接输入及域身份](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/environment_identity.json)

**复算入口。** 从仓库根目录，使用项目 CPU Python 执行 `python -B logs/scan_assignment/20261201_s5_c_r11/repro/<脚本>`。封存运行及 R10 本地证据是输入依赖。顺序为 egress.py（正式事务）、identity.py（失效及第三车）、studies.py（驶入/后继/绕行/156 边）、evidence.py（Station 源几何、图与身份）。两组 pytest 的完整命令见收据。[复算目录](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/repro) · [验证收据](../../../../../../../../logs/scan_assignment/20261201_s5_c_r11/verification.json)
