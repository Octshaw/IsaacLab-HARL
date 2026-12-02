# S5-A · M3/N50 任务域与有效 Native on-policy 学习准备评估

2026-11-30 · Lifecycle-aware Dynamic Multi-Robot Task Allocation · 独立研究准备评估与实施方案

**S5-A-M3-N50-TASK-DOMAIN-AND-EFFECTIVE-LEARNING-READINESS-ASSESSMENT-COMPLETE-AWAITING-GPT-REVIEW**

## 1. Executive Summary

**10/300 的学习器已经在 Actual M3/N50 采过真实动作并更新过一次。现在缺的是一个能让策略通过分配选择改变真实扫描结果的 N50 任务实例，以及在同一训练入口里使用 S4 正式执行合同的接线。** 历史 N50 训练只走了两个 D12，五条 Actor 样本都只有“唯一任务或 NO-CLAIM”，没有完成收益。增加更新数不能使一个没有量程内蒙皮目标的实例变成正常扫描任务。

- **50 个旧目标身份明确，正式测量资格为 0/50。** 按实际布局配准，全部工件顶点相对各冻结光心的轴向深度下界是 0.841359–2.118345 m。当前 TrackScan 模型的有效上限为 0.500 m。旧域的 45 个首站 CPU Pair、6 个更深的 A2 备选 Pair 和 5 个有 Native 执行前缀的 Pair 各有价值，但都不能证明原位姿可交付量程内的蒙皮扫描。
- **有竞争的执行域仍须冻结。** 旧 45 边覆盖 34 个任务，11 项有两个候选，16 项没有候选；历史 N50 Native 训练实际只开放三条互不竞争的边。已验收的近表面 N4 则有 12 条配置边及一条完整外部恢复实证。两套任务的 ID 不能互换。仓库已有 32 个近表面光心、可处理任意任务行数的离线准备器及点到点执行链，可在这些成果上准备 N50。
- **建议下一步直接面向 M3/N50。** 由用户与 GPT 确定新的、测量一致的 50 项来源；在 CPU 上核实任务覆盖、竞争关系及正式执行合同，然后批准一次 Lightweight、真实随机 Actor、跨多个固定 K 的 Native pilot。先看 Claim→真实交付→同槽奖励→S10 和有真实替代方案的 Actor 行，再按结果决定续训。保留 HAPPO、集中 Critic、奖励、GAE、D12 和 NO-CLAIM。无需另跑 M2/N4 资格赛，也无需逐边运行 150 个 App。

## 2. 本次检出、入口与证据口径

工作目录 `E:/Project/IsaacLab_HARL`，解释器 `C:/isaacenvs/isaac45_harl/python.exe`。只读 `git rev-parse HEAD`、`git log -5`、`git show --stat -1`、`git status --porcelain=v2 --branch` 和 `git diff --cached` 显示，当前为 **main@9bed14bb3fcddf8e1031e6df8ac7307b55d8f993**，相对本机 `origin/main` 引用 ahead 9、behind 0。S4 的手动提交为 `feat(mrta): optimize native execution and consolidate CR12 motion contracts`，45 个文件，父提交为 S3 的 `7620f5f3`。入场时 index、已跟踪工作树及非忽略未跟踪清单均为空。S4 Final Closure 已获 GPT REVIEW PASS / COMMIT READY，本次看到的是已提交版本。运行产物在本机忽略目录；四个派生 USD 在本机可见，按既有方式由用户管理。

同一监督脚本有不同用途。普通 `--config` 的 fresh/resume 分支才创建 bounded learner 并执行 `optimize`。S4 的 `--surface-input` 经 `natural_record → SurfaceContract` 选择 N4、初始与后续外部提案，运行到业务终态；代表性和 probe 入口也各有独立用途。历史 W1 冻结部署绑定旧 Actor 快照。不能凭脚本名、容量或一份 pilot 文件给这些运行归上同一策略来源。[监督入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [训练配置工厂](../../../../../../../../scripts/environments/_cr12_bounded_training_config.py) · [表面场景工厂](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [S4 长期维护手册](LIFECYCLE_MRTA_CR12_MOTION_EXECUTION_AND_S4_FINAL_CLOSURE_MAINTENANCE_GUIDE.md)

正式基准采用 Kinematic Carrier、Fixed Joint、Dynamic AGV、六轴 Force Drive 和独立 Scanner。共享参考线速度/加速度 3 m/s、0.20 m/s²，偏航速度/加速度 0.35 rad/s、0.30 rad/s²。Physics 120 Hz、D12=12，一槽 0.1 业务秒。S4-C-R3 为 M3/N4，5532 个业务间隔、461 槽、46.1 业务秒、3303.016 s owned wall，完成 4/4，Release、failed-pair、跨机接手和 Terminal ACK 各 1。相对 S4 前的 2.842 倍是这次完整任务执行吞吐；实际 Actor 样本、HAPPO 更新均为 0。十个同构工作档和独立 slot 有 CPU 依据，团队几何及资源仍有三机特化。本评估只以三机为执行对象。[冻结运动档](../../../../../../../../scripts/environments/configs/cr12_carrier_direct_v1.json) · [R3 原生验收和时间分解](LIFECYCLE_MRTA_S4_C_R3_CARRIER_MOTION_PROFILE_NATIVE_VERIFICATION_REPORT.md)

下文“本次 CPU”指读取当前文件、用原函数或独立公式复算。“历史 Native”指对应场景/版本的一次真实 Isaac Sim 运行。“许可”是所选 map 允许 Resolver 提交的边，“首站支持”限于当时的站位、名义姿态、路线和几何检查。没有把理想反馈、静态 IK、运行前缀或另一任务集的 Complete 计作本域实际交付。

## 3. 表 A · 任务输入、Pair/Station 与真实执行证据

**正式输入要按任务身份回答。** 现有 N50 使用 `component_mesh_jittered_n50.csv` 的有序 t0…t49，文件 SHA-256 `f18ee898395e872037e93ff80659e6d480dc89b92460aee8da42bcbb7e2351eb`，taskset `5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e`。Layout-B 按冻结注册将 CSV 的 WXYZ 位姿解释为目标 Camera WORLD，再用固定安装变换求 Scanner/EE WORLD 和每任务 hash。原 OBJ 是 `aircraft_skin_with_frame.obj`。三台同型 mounted CR12 分别有本机 Carrier、六轴臂、独立 Camera/请求/收据身份；名义初态无绑定、零关节位置/速度。初站 (WORLD x,y,z 米，yaw 弧度) 为 r0=(4.727599,−0.434977,0.053,π)，r1=(−4.728940,−0.085161,0.053,0)，r2=(−0.263331,2.703824,0.053,−π/2)。实际开局/续接使用当次 getter 的位姿、关节与反馈。三机能力差异来自出发位置、许可、路线、占用和当时状态。[原 CSV](../../../configs/viewpoints/component_mesh_jittered_n50.csv) · [Layout-B 定义](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_probe_v1.json) · [目标注册与 Pair map 编译](../../../../../../../../scripts/environments/_cr12_scan_task_input.py)

| 域或证据层 | r0 / r1 / r2 边数 | 有边任务 / 单机 / 多机 / 无边 | 未覆盖与实际证据 |
|---|---:|---|---|
| 原 N50 历史粗筛 | 20 / 17 / 12 | 48 / 47 / 1 / 2 | 49 条初筛候选，101 对待定；仅 t2 双机，t23、t43 无粗筛边。局部改站可以改变此结论。 |
| 原 N50 M1 首站 CPU | 20 / 18 / 7 | 34 / 23 / 11 / 16 | 45 条有限首站支持；另 16 对仅有粗筛，89 对 UNKNOWN。没有一对被证明在所有站位/分支下机械不可行。 |
| 原 N50 六边 A2 CPU | 1 / 3 / 2 | 5 / 4 / 1 / 45 | r0 {48}、r1 {13,38,41}、r2 {38,46}。有的证据用于接续或分机单独回放。其余 144 对不在这张 map。 |
| 原 N50 C3 历史训练技术 map | 1 / 1 / 1 | 3 / 3 / 0 / 47 | r0/t0、r1/t29、r2/t2。两个真实 D12、一次更新，只有 r2 在这两槽新领任务。原 probe 的初始三请求 (0,1,2) 属另一份实验输入。 |
| 原 N50 自然代表 map | 0 / 1 / 0 | 1 / 1 / 0 / 49 | 仅 r1/t13。不同历史站位和控制版本合计五个 Pair 有 Native 运输/定位等前缀，见下文。 |
| 原 N50 配当前测量与目标工件 | 0 / 0 / 0 个可在冻结位姿扫到量程内蒙皮的 Pair | 0 / 0 / 0 / 50 | 50 个位姿全部有几何反证，波及 150 个机器人×目标组合。**完整 N50 本域 Native 交付验证 0 对**。配置可允许 Claim，不能由此产生合格的目标表面测量。 |
| S4 近表面 **N4**，独立 taskset | 4 / 4 / 4 条配置边 | 4 / 0 / 4 / 0 | N4 的 t0…t3 对三机全开。R3 实际交付 r0/t0、r0/t1、r2/t3、r2/t2；r1/t2 为一次有终结依据的释放。不能并入旧 N50。 |
| 面向 S5 的近表面 **N50** | 待冻结 | 待 CPU 核算 | 现有近表面池 24+8 个不同光心。已验收 N4、5 项工具示例、roll 选项与池有重叠。尚无一份近表面 50 项＋对应 S4 训练许可图。 |

本表各行按不同 map、不同证据问题计数，不能相加。bounded N50 示例本身 `execution_file=null`，没有一个隐式的全 150 对生产许可集。任一 `complete_allowed_set` 的补集仅表示在该文件下不可选。不同地图可对同一个 Pair 指定不同站位。[技术三边](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_technical_validation_pairs_v1.json) · [六边候选](../../../../../../../../scripts/environments/configs/cr12_m3n50_multitask_cpu_v1/candidate_pairs.json) · [代表性单边](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_m2_a_r1_t13_native_v1.json) · [S4 的 N4 map](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r5b_execution.json)

**M1 的 150 对可逐项定位。** 下表未列的本机任务均为 M1 的 UNKNOWN。表内较强标签描述历史首站筛查深度，后续证据可以否定其中某个站位/IK 分支。

| 机器人 | 有首站 CPU 支持的任务 ID | 仅有粗筛的任务 ID | UNKNOWN 对数 |
|---|---|---|---:|
| r0 | 0,2,4,7,11,15,20,23,24,27,28,31,32,35,36,39,43,44,47,48 | 8,12,16,19,40 | 25 |
| r1 | 9,11,13,15,21,23,25,27,29,31,35,37,38,39,41,43,47,49 | 1,3,5,17,33,45 | 26 |
| r2 | 2,10,22,26,38,42,46 | 6,14,18,30,34 | 38 |

M1 无执行者的任务为 **1,3,5,6,8,12,14,16,17,18,19,30,33,34,40,45**。双机为 **2,11,15,23,27,31,35,38,39,43,47**；其中 t2 为 r0/r2，t38 为 r1/r2，其余为 r0/r1；无三机任务。对 16 项缺口的既有两批共 192 个局部站位试算没有新增支持边。三边 A2 集成夹具的 r1/t13、r2/t46 为理想反馈正例，r0/t20 的已选站位/分支有硬限位余量反例；后续六边回放改用 r0/t48。首站标签、分支反例、整项机械不可行应分开登记。[逐 Pair 证据](../../../../../../../../scripts/environments/configs/cr12_m3n50_m1_cpu_v1/pair_evidence.json) · [多任务 150 对盘点](../../../../../../../../scripts/environments/configs/cr12_m3n50_multitask_cpu_v1/pair_inventory.json) · [多任务 CPU 回放](../20261125/M3_N50_MULTI_TASK_EXECUTION_CPU_PREPARATION_REPORT.md)

**旧目标的 Native 实证上界。** r0/t0、r1/t29、r2/t2 在 N19 各有实际运输或后续定位前缀，r1/t1 在 N7 有历史首请求前缀。r1/t13 的自然代表试验在 Physics 9793 实际到稳并开启相机，9836 仍在 WAITING_DATA 时中止，保有 819 个完整 D12、无 Complete。另一次隔离 T3 从受控状态取得 115,342 个 WORLD 点并完成 OFF，原深度 2.001591–8.761170 m；按正式测量范围重筛有效点为零。R5 固定参考相机在另一近表面位姿取得真实量程内点，task 为 manual_reference。以上三个末端不能拼接成一次任务收据。[N7](../20261119/LIFECYCLE_MRTA_S3_C2_N7_LAYOUT_B_FIRST_REQUEST_NATIVE_RETEST_REPORT.md) · [N19](../20261120/LIFECYCLE_MRTA_S3_C2_N19_LONG_RUN_WALL_BUDGET_AND_FIRST_REQUEST_NATIVE_RETEST_REPORT.md) · [r1/t13 自然前缀](../20261124/M3_N50_M2_B_R2_HANDOFF_BUDGET_EVIDENCE_COMPACTION_AND_NATIVE_RETEST_REPORT.md) · [隔离 T3](../20261125/M3_N50_M2_B_R3_R4_HEADLESS_SCAN_READBACK_RECOVERY_REPORT.md)

**量程结论的独立复算。** 读取原 CSV、OBJ 的 26,959 个顶点，以及冻结的 mm→m 比例 0.001、单位旋转和 WORLD 平移。对每个目标光心 C、WORLD 前向单位轴 a 计算 `min_v (v−C)·a`。三角形内点的轴向坐标是顶点轴向坐标的凸组合。最小下界仍大于 0.5 m，故不依赖有限光线网格或机器人能否到达。50 项结果与仓库逐行 CSV 最大绝对差约 1.6×10⁻¹⁵ m。该证明只针对目标工件；场内其他物体的像素不能作为合格蒙皮交付的替代证据。旧目标、变换和历史轨迹可留作输入与执行回归。[测量模型及坐标定义](../20261125/M3_N50_M2_B_R5_SCANNER_MEASUREMENT_MODEL_AND_VIEWPOINT_CONSISTENCY_REPORT.md) · [逐目标几何表](../20261125/M2_B_R5_N50_GEOMETRY.csv) · [TrackScan 仿真配置](../../../../../../../../scripts/environments/configs/trackscan_sharp49_ideal_v1.json)

## 4. 分配选择何时具有业务价值

1. **初始候选与运行时决策不同。** 本次在 CPU 上经当前 `load_training_scenario`、三机合成初始 source、`BoundedTrainingEpisode` 与实际 10/300 投影复算。技术三边、M1、六边、代表性单边的三机任务选项分别为 (1,1,1)、(20,18,7)、(1,3,2)、(0,1,0)。前三图初始三行 DVM 均真，最后一图只有 r1 为真。真实机器人可见第 300 槽，50…299 填充任务及 7 台填充机器人均无可训练动作。这里没有调用 Actor 采样；这些初始机会不能外推 N50 每小时有多少有效决策。
2. **多机可做与实际冲突不同。** 必须在同一 OPEN 有两个空闲、有决策资格的机器人且任务集合相交，才有同槽争领机会；两者实际提出同一任务才算冲突。即使不在同一槽空闲，先领取共享任务也会改变另一台稍后的工作集，这是跨时间的分配协调。M1 若只余 t2 和 16 个零边任务，r0/r2 各只有领 t2 或等待、r1 无 Actor 行；34 个有边任务全做完后，三机均无 Actor 选择。六边图只有 t38 可跨机接手，同一站位还受前任离开与接手时实际同伴占位影响。
3. **有多个按钮不等于有代价差。** 生产 `cost_matrix` 用当前实际 Scanner WORLD 到目标 Scanner 的三维欧氏距离。历史 M1 的 t43 初始距离 r0/r1 为 5.283/5.367 m，特征近似，但名义运输提交数为 12,253/15,002；t23 距离偏好 r1 (5.063 对 r0 的 5.677 m)，运输提交却偏好 r0 (13,085 对 13,644)。t38 首路 r1/r2 为 4.53510/1.42939 m、旧档提交 12,229/3,857。前述差异说明有可研究的排序与协调问题。**当前缺少同起态、同目标、同 S4 合同下两种分配的配对实走成本**，不能据此断言策略能胜过 nearest，也不能把欧氏距离近似等价判为真实代价相同。
4. **负载与时序。** 按 M1 首程短/长分别分配 34 项，得到 (16,11,7)/(14,15,5) 项的反事实工作分布；均从同一初始站计费，没有给出完整 makespan。728 条名义有向转场中 688 条通过当时的底座几何检查。已有 t13→t41 离站/续接以及三机并行 258 个抽样边界的 CPU 证据；还需考虑接续时的扫描姿态、peer 实占、等待及定位时间。对新域只复核代表性的共享与转场边，分别报告可领、名义代价接近、代价明显不同和实走证据。[首站及代价表](../20261122/M3_N50_M1_CPU_DOMAIN_READINESS_REPORT.md) · [参考排程](../../../../../../../../scripts/environments/configs/cr12_m3n50_m1_cpu_v1/reference_schedule.json) · [实际 cost_matrix](../../../../../../../../scripts/environments/_cr12_multi_robot_fixture.py)

**S4 可复用的范围。** 复用取景/外参定义、真实工件、量程检查、ID/目标 hash、缓存、离线 Pair/Station 编译、独立 slot、当前运动与采集消费者，以及既有失败构型的身份。新目标须重绑 WORLD goal、站位、endpoint 和离站；旧 C1/理想反馈时代的时间、静载筛选和缓存 PASS 不能授予新 Force/工作档实际成功。对所选任务抽查最短与较长首运、接续、共享同站/绕行、动态同伴、实际工作时间与测量交付。已有准备器可按 CSV 或指定 Pair 输出单一首选方案，中心射线量程字段需要实际查阅；旧缓存的依赖与现行 Force/重力/速度必须对应。[通用离线准备器](../../../../../../../../scripts/environments/prepare_cr12_execution_domain.py) · [已有准备器与五个额外目标的结果](../20261125/M3_N4_M2_B_R6_R3_AUTOMATED_EXECUTION_PREPARATION_AND_REMAINING_PAIR_RECOVERY_REPORT.md) · [近表面候选来源](../20261125/M3_N4_M2_B_R6_MEASUREMENT_CONSISTENT_VIEWPOINT_SET_AND_EXECUTION_DOMAIN_PREPARATION_REPORT.md)

## 5. 表 B · Native 学习准备状态

| 环节与证据 | 当前真实能力或缺口 | 对本次研究的影响 / 是否阻断 | 最小处置 |
|---|---|---|---|
| 正常 50 项业务实例 · CPU 与历史 Native | 原 50 项与量程不相容；近表面 N4 和 32 个候选光心均已有来源，冻结的正式近表面 N50 缺失 | **阻断正常全任务学习与可比性能评价**；保留旧域可研究采样管线 | 版本化实际 50 项与覆盖图，保留旧 ID/证据；每个 required task 有可信首选执行者，并为协调/接手保留合适的共享边 |
| 入口与正式执行 · 当前 CPU 工厂 | 开发 JSON 为 H120/K2、updates=1、schedule=8、fresh、Full、无 execution file。直接构造报 `Layout-B training requires an explicit Pair/Station execution file`。显式选择 M1 可得 20/18/7；此时没有 formal_force、scan_contract、off_policy。给该 map 叠加 S4 Carrier 档实报 `Shared Carrier selection requires a work-motion execution` | **阻断在题定物理/扫描合同下采样**。S4 外部运行和 bounded 学习分别可进，缺少两者正确组合 | 共用 S4 的工作档、Force/重力、点到点定位/离站、起步、相机/交付和轻量记录选择，在正常 training 工厂保留 bounded Actor/Host；不要把脚本化 task IDs 或受控故障带入普通训练 |
| 固定容量、观测、mask · 当前源码＋N50 CPU/历史前缀 | Actual/Capacity 分开。3/10 robot-valid、50/300 task-valid；10 个独立 Actor＋1 个集中 Critic，19,751/19,741 输入、301 动作、57,562,377 参数。缺席 slot 有稳定身份，实际行再作生命周期筛选 | 此容量已足以研究 M3/N50。支持同一容量内的映射；未验证跨任意任务集表现 | 保留 10/300 和当前顺序，冻结实例与映射；改任务集须以新身份记录 |
| OPEN、Resolver、Controller、Authority · 源码与分域实证 | 实际 OPEN 形成 raw；Resolver 仲裁后有效领取才生成 binding。真实执行、到稳、Camera fresh→custody→OFF/保持→Authority Complete 和精确退役在近表面 N4 有实证 | **新 N50 同一请求贯通待实测**。外部动作可验证执行但不能进入策略损失 | 让同一 run/episode 的 raw、mask、logprob、token、交付、奖励和更新可回连 |
| D12、Reward、Collector、GAE、HAPPO · 多层证据 | 每个完整 D12 一次共享奖励、一个 Critic 槽；仅合格 Actor 行用原提案学习。老 M2/N4 有真实正样本；10/300 N50 有无完成的真实更新 | 没有发现必须改算法的断点。**有替代方案并带来完成收益的 N50 更新未观察** | 首试覆盖可能交付的时窗和完整 K，分别计接收、更新消费和真实 Actor 步数 |
| 固定 K、多 Episode、checkpoint · CPU＋小规模 Native | driver 支持 K 内换 Episode、Episode 跨 K、两类完整 checkpoint；历史 N50→M2 恢复过一次。N50 正式执行＋跨 Episode 持续优化待验证 | 不是首个策略动作的门槛；关系到持续训练/中断恢复 | fresh 首试，边界保存；恢复须匹配 schema、模型、K、reward、算法与总调度等；跨进程从新物理 Episode 开始 |
| 实际预算与证据 · 源码 | 通用 M1 合同继承 playing_updates=25,624、playing_s=18,245、owned_tree_s=18,975、closing_s=60；团队 graphics_queries 仍有 4,800 界。仅调 H 不能放宽这些消费者。S4 单回合 soft wall 关闭监视读取 episode_000 | 首试按实际 H、K×U、请求与 owned wall 定预算；**跨 Episode** 若直接复制 S4 的关闭路由，换 Stage 的 stop_intent 可能误收紧整次 Job 的剩余寿命 | 接入时区分 retain-App 换代和真正 App 关闭；核对当前实际消费者、保留真实安全和关闭边界。是否触及查询上限待测，不能预判全部必须调大 |
| 冻结部署、启发式和动态扰动 · 历史能力 | 旧 W1 provider 固定 M2/五动作、mode 部署；probe 的确定性动作与训练后的 10/300 checkpoint 不同。S3/S4 只对特定外部故障与接手有实证 | 不阻断首批 on-policy 样本；阻断声称“冻结 N50 已优于基线”或“已学会动态恢复” | 首试后将真实 10/300 代只读载入同 N50 执行域，再做配对部署；另设扰动实验 |

入口复核使用了当前 `TrainingConfig.read(DEVELOPMENT).contract()`，第二次在内存替换为 M1 正式文件路径，第三次再传共享 Carrier 的 JSON 内容。代表性 `SurfaceContract` 仅选择有限的 N4 输入，且另行注入 Force、运动臂节重力、离站、测量和采集属性。只换 `scene_ref` 或运行时改一个 `on_policy` 标签不能完成接入。S4 的闭环和相关 CPU 检查应复用。[配置与合同工厂](../../../../../../../../scripts/environments/_cr12_bounded_training_config.py) · [N50 示例](../../../../../../../../scripts/environments/configs/cr12_bounded_training_10_300.json) · [按场景载入 Pair](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py) · [正式物理选择](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [Host 资源与换代](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py)

### 从一次策略决定追到账本与更新

- **观察与动作。** 每个 OPEN 从同一 publication 取当前底座/Scanner、目标位姿、状态、owner、累计 failed-pair、静态可行性及距离、每机完成进度与业务时钟等。集中 Critic 看团队，Actor 另有本机身份。观测有助于区分空闲位置和负载；它不直接给出每个备选动作的未来绕行、定位耗时或真实剩余执行时间。有效任务行来自实际可行性、任务可用且无 owner、配对未失败、机器人需分配等条件。主动 NO-CLAIM=300 是合法策略动作；执行中保留当前绑定，等待/无候选/不可用行走 forced，二者 DVM=false。[观测合同](../../../assignment_event_profile_schema_contract_v2.py) · [容量投影](../../../assignment_bounded_policy_representation.py) · [事件决策](../../../assignment_event_policy_decision.py)
- **学习与执行分别对账。** 在有效行按历史 mask 随机采样，保存 behavior 版本、raw ID 及其 logprob；NO-CLAIM 解码为空请求。对同一任务争领按有限成本、再按 robot ID 仲裁。败方原提案仍是该 Actor 所采样动作；effective 负责执行和诊断。无真实选择与真实选择了等待不可仅凭 decoded 空值辨认。外部计划、nearest 和人工提案独立标注，不能伪装成 Actor。新 binding 的 robot/task/token、当前实际源及站位约束随请求进入控制和相机。业务结算只使用同一 D12 已消费的事实。[Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [实际提案解析及仲裁](../../../assignment_event_proposal_adapter.py) · [Bounded 动作及解析](../../../assignment_bounded_policy_actions.py)
- **奖励和事务。** 团队奖励为 `ΔN_complete − 0.004 × Δτ_seconds`。正常 12/120 s 槽无完成为 −0.0004，一项首次完成为 +0.9996；Claim、Release、等待均无额外奖惩。Collector 保存有效执行关联、旧策略输入、下一状态、Episode/transition 和终态侧带；全队 forced 的完整槽仍供 Critic 和回报计算。整个 K 内固定行为模型、Critic 与 ValueNorm，逐槽存 V。满 K 后计算并冻结 GAE/returns，以 DVM∩active∩真实 proposal 的历史动作更新相应 Actor，顺序因子配合实际参与的 Actor；零样本 Actor 跳过，Critic 仍可更新。单样本/零方差有有限原优势回退。S10 是完整审阅事务收据。[学习时间与超参](../../../assignment_cr12_learning_profile.py) · [连续 driver](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py) · [回报](../../../assignment_bounded_policy_returns.py) · [更新与样本校验](../../../assignment_bounded_policy_update.py) · [优势归一化](../../../assignment_event_happo_policy_math.py)
- **Episode 与 checkpoint。** 成功是本实例全部 required tasks 经 Authority 完成。非终止 K 末持有绑定、物理进度和相机状态继续，bootstrap 取真实下一状态。真终止 bootstrap=0；Horizon 截断用 reset 前末态 V，切断跨 Episode 的 trace；可重建新 Stage 填满当前 K。正常优化 checkpoint 包括 Actor/Critic、优化器、ValueNorm、调度、RNG/进度与身份。严格边界在完整更新且 Episode 结束时；优化状态型允许更新后 Episode 仍活跃，原进程继续。中断重启标记 discontinuity、新 Episode；未消费尾段单列，不补虚假终态/奖励。历史 W0/W1 仅 Actor，旧 K2/schedule8 优化代也不能严格恢复成 K256/另一总调度的实验。[checkpoint 合同](../../../assignment_bounded_policy_checkpoint.py) · [协议 v0.2](../20261116/LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md) · [旧 W1 部署入口](../../../../../../../../scripts/environments/_cr12_shared_frozen_policy.py)

## 6. 有效决策、NO-CLAIM 与信用能走多远

| 样本与口径 | 已观测机会与奖励 | 支持的判断 |
|---|---|---|
| C3-A / B / C 历史连续 Host | A 的 CPU 两个 K4 跨 SUCCESS、TIME_LIMIT 并保持活动绑定；B-R1 的旧 M2/N4 Native 为 6 D12、3 次换代、2 次真实更新；C-A 在 10/300 的 M3/N50、M2/N4 通过 CPU 合成执行与恢复 | 固定 K 与 Episode 已有可复用语义。小规模换代和新 N50 正常换代的证据等级不同。[C3-A](../20261121/LIFECYCLE_MRTA_S3_C3_A_BOUNDED_CONTINUOUS_TRAINING_DRIVER_CPU_INTEGRATION_REPORT.md) · [B-R1](../20261121/LIFECYCLE_MRTA_S3_C3_B_R1_HEADLESS_CAMERA_EXTENSION_REPAIR_AND_NATIVE_RETEST_REPORT.md) · [C-A](../20261121/LIFECYCLE_MRTA_S3_C3_C_A_10_300_UNIFIED_CAPACITY_TRAINING_INTEGRATION_REPORT.md) |
| C3-C-B-R2，真实 **M3/N50**、技术三边 | H=120 Physics intervals 即 10 D12，K2×1 实采 **2 槽/0.2 业务秒**。Actor 样本 r0/r1/r2=2/2/1，5 行均只有 1 个任务；raw 两槽为 [300,300,2]、[300,300,−1]（−1 表示此行未采样）。4 次主动放弃，1 次 Claim，0 次多任务选择/冲突/Complete。两槽合奖 −0.0008，一次 S10 和完整优化代。更早的 C-B Stage 崩溃仍是历史失败 | 已有 N50 真采样和更新。C3-C-C 从这一代在新 Headless M2/N4 恢复至全局更新 2；缺席 Actor 2 的权重及 Adam 状态保留。没有 N50 长期训练或正奖励结论。[R2](../20261121/LIFECYCLE_MRTA_S3_C3_C_B_R2_STAGE_BOUNDARY_OBSERVATION_AND_NATIVE_TRAINING_RETEST_REPORT.md) · [跨 Actual 恢复](../20261121/LIFECYCLE_MRTA_S3_C3_C_C_NATIVE_CHECKPOINT_RESUME_AND_CROSS_ACTUAL_CONTINUATION_REPORT.md) |
| P1-B，10/300，真实 M2/N4，K32 | 374 槽/748 个实际机器人行，4 个 Actor 样本 (3,1)，2 次主动 NO-CLAIM、2 次领；其中 3 行有两个任务、1 行有三个。首 OPEN 有共享候选，未发生同提冲突。744 forced Continue，另计 2,992 个 padding 行。352 槽进入 11 次 S10，后十次仅 Critic；剩 22 槽未更新。Complete=0，U4/U8 发布检查点 | 以 owned 2460.5 s 计，Actor 5.85/h，多任务选择 Actor 同为 5.85/h，Collector Critic 547.21 slots/h，S10 消费 515.02 slots/h。有效 Actor 行占 0.535%。可见“很多更新”与“Actor 有可比较后果的决策”差别。[P1-B](../20261122/LIFECYCLE_MRTA_S3_EXP_P1_B_HEADLESS_MULTI_UPDATE_NATIVE_PILOT_REPORT.md) |
| 早期 M2/N4 正奖励及 NO-CLAIM | 旧五动作 on-policy B 收集 878 槽、4/4、7 个有效 Actor 样本 (3,4)、一次 reviewed 更新。独立 L2-A 为 CPU 正奖励链，L2-B-R1 的 Native nearest 第 298 槽首次 +0.9996，整次 3 笔交付，更新 0。旧 W1 确定性部署 3/4、1715 槽、1420 个真实策略选择，1417 次主动放弃 | 旧架构确有 on-policy 正收益。1334 个只剩 t3 或 NO-CLAIM 的记录中，W0/W1 同态都将后者排第一；W1 的 P(NO-CLAIM) 仅 0.5159–0.5248 即可长期由 mode 选择。不能把它推广到新 N50 的随机策略或认定奖励有错。[旧 Native B](../20261115/CR12_SHARED_HAPPO_CPU_LIFECYCLE_AND_B_NATIVE_REPORT.md) · [L2-A](../20261121/LIFECYCLE_MRTA_S3_L2_A_NORMAL_TASK_COMPLETION_AND_LEARNING_REWARD_INTEGRATION_REPORT.md) · [L2-B-R1](../20261121/LIFECYCLE_MRTA_S3_L2_B_A2_R1_CPU_PREFLIGHT_FIXTURE_REPAIR_AND_NATIVE_RETEST_REPORT.md) · [同态概率复核](../20261115/CR12_SHARED_HAPPO_W1_NO_CLAIM_OFFLINE_DIAGNOSIS_REPORT.md) |
| S4 R3，M3/N4 **外部**提案 | 461 槽中 39 个 OPEN 出现 DVM，合计 42 行 (2,1,39)。3 行有四个任务，39 行仅有一个。2 个 OPEN 有跨机候选交集（第 1、185 槽），实际同提冲突 0；37 行为 r2 在外部安排下对唯一 t1 选择空提案，5 次领取。4 Complete | 每 owned 小时 45.78 个外部合格行、3.27 个外部多选行、502.45 个业务 D12、4.36 次完成。真实 Actor 样本=0，learner Critic 槽=0，S10=0。B-V 同类外部有效行曾是 81，路线缩短也缩短了某些选择窗。[R3 紧凑独审](../../../../../../../../logs/scan_assignment/s4_c_r3_native/business_review.json) · [B-V](LIFECYCLE_MRTA_S4_B_V_NATIVE_COMPUTATION_AND_LIGHTWEIGHT_VERIFICATION_REPORT.md) |

**从 Claim 到延迟收益。** 本次取 R3 紧凑独审中的 decisions 和权属变化，按同一 binding 的 Claim/Complete 对齐。r2/t3 第 1→148 槽，r0/t0 第 1→184，r2/t2 第 237→436，r0/t1 第 185→461。含领取槽和交付槽为 148、184、200、277 个 D12，即 14.8、18.4、20.0、27.7 业务秒。按原 `γ=0.999, λ=1`，假设同一未切断的 trace，完成项抵达领取槽的相对权重 `γ^(完成槽−领取槽)` 约为 0.863、0.833、0.820、0.759；折扣半衰约 693 槽/69.3 s。旧 N50 首站 r0/t48、r1/t13、r2/t46 的 CPU 理想运动分别为 9040/9784/9992 步，向上折算 754/816/833 个 D12，尚未含相机交付；旧 r1/t13→t41 离站、运输与定位共 15,429 步，折算 1286 槽。旧自然前缀 819 槽仍无交付。当前 S4 近表面 N50 的实际时延分布待测，两种历史时标均不能直接用作它的 H。

**跨 K 的含义。** 同一 K 内，`δ=r+γbV(next)−V(s)`、GAE 可沿中间 forced 槽向前传，Claim 所在行取团队优势。任务完成时机器人可以没有决策行。非终止 K 边界有真实下一状态 bootstrap，已审阅的前一 K 不会在未来交付时重算；跨 K 的信用要依赖 Critic 在相似后续状态上逐步学得完成价值。初期价值不准或完成稀少时会削弱信用。团队同时完成的其他任务也进入奖励，不能把一个正槽视为对某台机器人的独立因果归功。若整个 H 中都无完成，努力执行但尚未交付与原地等待均只积累时间成本。这是冷启动假设，验证方式是对真实行为行比较回报、末态 V 和随后同类状态下的选项概率。[GAE 实现](../../../assignment_event_gae_returns.py) · [有界回报与 reset 前投影](../../../assignment_bounded_policy_returns.py)

**离线分箱说明 K 的代价。** 从 R3 第 1 槽切成固定 K，仅作为外部事件的反事实排布。K32 有 14 个满箱＋13 槽尾段，15 段中 11 段无 DVM；仅 1 段含多任务行，4 次成功的自身 Claim/Complete 同箱为 0/4。K256 有 1 个满箱＋205 槽尾段，首箱含全部 42 个外部有效行及 2 次完成，尾段 0 有效行、2 次完成；自身 Claim/Complete 同箱为 2/4。真实训练必须跨 Episode 填满尾段才可作 S10。此计算没有估计 N50 的样本率，也没有给 K256 赋予最优性。实际有多少多选、交付、跨 K 信用以及是否长期等待，只能在新的 N50 on-policy 轨迹中回答。

**现有轻量记录足以定位多数分叉。** 可按 episode / transition / token / rollout slot 对齐 legal indices、DVM、所选 raw/logprob、effective、持有、真实成本与交付、奖励、Critic value、S10 及 Actor steps。采样数同时给分母（实际 robot-D12、合格行、多任务合格行、owned 小时），区别单候选等待、重复闲置、并发候选交集、实际同提冲突和败方。Lightweight OPEN 省去了完整 Actor 观测，所选 logprob 或总体熵不能还原所有替代动作的概率；网络 V 的归一化单位也须对齐。若要诊断行为演变，只对少量代表性 DVM 行保留可复用的观测/历史 mask、策略代与 ValueNorm 身份，离线对同一状态比较各合法任务和 NO-CLAIM 的完整分布；抽查该行 advantage、K 尾 bootstrap、完成槽和所消费的更新。记录缺测如实报告。[物理轻量记录](../../../../../../../../scripts/environments/_cr12_lightweight_recording.py) · [有界行为记录](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py) · [学习流水](../../../../../../../../scripts/environments/_cr12_training_journal.py)

## 7. 动态失败、Release 与同 Pair 再领取

| 情形 | 当前行为与证据 | 影响与处置时点 |
|---|---|---|
| S3 已验证的受控 ARM 期限 | r1/t2 的持续固定入段参考令原 monitor 在真实末拍 TIMEOUT；安全保持，pre-ON 当代无数据取消、OFF 确认，在完整 D12 由 Authority 解除原 owner。满足 `fixed_feedbacks==deadline`、起点与终点不同、误差比>1 时，带身份的证据产生当 Episode 的 failed-pair。下一 OPEN r1/t2 被屏蔽，r2/t2 合法，新 token、真实 RGB-D 和交付。S3-C 的 Release 在第339槽，接手第340槽；S4 换工作档后又完成同类恢复 | S3/S4 能力已验收。新域有共享边才能检验策略是否选择接手。首轮正常学习不注入该定向限制，后续可在同一任务集、相同扰动下做冻结策略/基线配对 |
| 普通 Release，无终结性失败证据 | 任务可回 AVAILABLE，Authority 不新增 F。若仍符合静态关系与状态，旧 Pair 可以再次出现在合法动作。当前执行 session 用 `used_task_ids` 拒绝重复任务，Camera preclaim 也查该机既往绑定过的 task_id。Actor 可能在合法行选中执行层拒绝的动作 | **对允许此类 Release→同机再领的训练分支是真实合同缺口**。在启用该分支前对齐业务资格和执行/相机代际，保留旧收据；普通释放不能自动升级为终结 failed-pair。对无该触发的正常首试可后置；若实际遇到，单列首个失配、最后完整槽与轨迹中止原因 |
| 自然的定位超时、无进展、其他错误 | 现有局部取消由所选 recovery 合同、ARM 段、真实期限末拍、命令模式和 monitor 错误共同决定。该分支中缺少终结证据的自然 deadline 可以普通 Release；未进入该分支的异常走原请求/运行错误。碰撞、部分提交、设备/采集等错误不能一律当作可恢复任务失败。自然失败率、可终结性及跨机可恢复分布均未知 | 记录真实原因、相位、收据、是否实际释放和谁还能领。对确实会破坏当前首试的分支修复具体生产缺口；无需事先设计所有故障类别，不做在线 Station/IK retry |
| 静态无边、全 Pair 有证据失败、Horizon | Authority 以某未完成任务对**所有实际机器人**的累计 F 为真来判 TEAM_INFEASIBLE；所有任务都已处于终态且非全部完成才给 NO_FEASIBLE_TASKS_REMAIN。全完成的 ALL_TASKS_COMPLETED 优先。协议 v0.2 另讨论“某 required task 的全部静态可行边失败即不可恢复”；两者在稀疏静态图上不同。单个任务无边、短时没有合法候选或连续 NO-CLAIM 不会自动触发该失败真终止，可能等到 H | 对正常 50 项先解决任务覆盖。失败实验报告真实终止原因、受阻任务和剩余静态边。只有需要评价不可恢复结局时才决定协议与 Authority 的统一规则；不能用强制失败、伪成功或随意 timeout 填补空洞 |

S3-C 同一真实回合为四任务五次尝试，9456 intervals、788 D12、4/4，外部提案。普通 R 与混合 C/R/F 同槽的证据主要来自 CPU。各 Episode 的 failed-pair、owner 与绑定不跨实例传播；恢复优化状态也不会续上旧物理请求。对论文可分别报告“原机制能接手”和“冻结策略在有替代执行者的窗口实际选择并完成接手”。[S3-C 原生验收](LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md) · [S3 收口](LIFECYCLE_MRTA_S3_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md) · [末拍处置与 session 约束](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [Camera 再绑定资格](../../../../../../../../scripts/environments/_cr12_camera_capture.py) · [失败证据](../../../assignment_cr12_execution_adapter.py) · [Authority 判定与 reset](../../../assignment_lifecycle_transaction_runtime.py)

## 8. 表 C · S5 推进方案比较

| 方案 | 研究价值 | 开发成本 | Native 成本与验证必要性 | 优先级 |
|---|---|---|---|---|
| 沿用旧 50 位姿，延长技术 map 的 K/H/训练 | 可观察单任务领取和等待；原工件量程反证直接限制业务意义 | 低 | 增加墙钟也无法获得所要求的原蒙皮正例 | 不选作正式研究；现有技术前缀已够 |
| **沿用近表面输入与准备器，形成版本化 50 项，集成 S4 合同，直接 on-policy** | 同次看到真实多选、竞争、付出的执行代价、完成奖励与首批学习更新 | 中；任务输入、单首选 map/离站、训练入口和少量 DVM 诊断 | 先 CPU，再一次有研究目标的 M3/N50 完整采样窗口；首个新域成功回放由自然策略路径自身取证 | **首选** |
| 在相同新域先做一次外部参考排程 | 若 CPU 显示某条关键接续、共享工位或扫描路径仍有具体歧义，可把执行问题从策略问题中辨出 | 低至中；复用相同执行合同和现有求解器 | 多一次有界 Native 成本。只在特定不确定性会使策略试验无法解释时选用；这条轨迹不产生 Actor 样本 | 条件备选；无需每类接口先 smoke |
| 直接上多 seed、完整启发式/消融，或先调整奖励、GAE、网络 | 需要先知道有多少有效选择和真实完成，否则优化目标与系统失败难区分 | 中至高 | N50 的每 Episode/每有效样本成本未知，多次原生运行开销最高 | 在冻结部署与实际行为数据支持后决定 |

### 推荐路线与首次 Native 实验

**第一步——先确定什么算 50 个真实任务。** 首选有来源的近表面 50 个独立扫描目标；可使用用户给定的 CAD 任务列表，或沿用现有 `visible_skin_region` 取样/注册方式形成实例。现有近表面 CSV 合并去重为 32 个光心、48 个不同 6DoF 位姿，含 24+8 的池、N4 子集和 roll 选项。若选“每项一个不同光心”的实例定义，即使用满这 32 个，也还要至少 18 个其他光心；不同角度若确有独立业务要求，也可定义为独立任务并注明。没有独立工作量的重复行不能充数。部分旧点若找不到可信站位，还需其他备选。已有 5 个额外近表面点试例中，3 项有限搜索无任何首选方案，2 项仅 r2，有量程只解决成像条件。冻结 mesh/变换、目标 ID 与 hash、量程、机器人初态、实例拆分和静态 map。若用户要求保持旧 CSV，则可保留“原 N50 技术学习”标签，原扫描合同下的有效全任务学习仍受阻。本轮未改目标和生成方法。[近表面池](../../../configs/viewpoints/cr12_skin_all32_v1.csv) · [目标与工件选取](../20261125/M3_N4_M2_B_R6_MEASUREMENT_CONSISTENT_VIEWPOINT_SET_AND_EXECUTION_DOMAIN_PREPARATION_REPORT.md)

**第二步——给策略准备能区分结果的动作。** 对正式 50 项优先找每项一个有依据的主执行者；在有意义的两机选择、近似等价对、异程同任务、忙闲权衡和接手任务上补充第二机，不追求 150/150。沿用 `prepare_cr12_execution_domain.py` 的任意行数 CSV、缓存、一次一条主站/分支与已存在的路线/离站工具。输出坐标、测量面命中、站位/endpoint、可选机器人、失败构型与未知项。用当前工作档重编代表性首段及从扫描终姿出发的续段；用一个覆盖全任务的名义参考排程识别孤立项和负载瓶颈，并标出尚无续接/占位依据的环节。完整 50 项的参考 Native 实走可以后置。冻结图上 50/50 至少有候选是“正常可完成实例”的必要条件，**不是** 50/50 Native 成功的充分证据。若有洞，可止于域准备，或经用户选择作清楚标记的部分覆盖 pilot；不能默删任务、重编号或称为正常全 N50 性能。保留原代理代价，另行统计真实路线与工作负载。

**第三步——在普通训练入口汇合，并直接进行一次真实策略 pilot。** 未来经批准后实施，接入前只需对该新组合做有针对性的 CPU 检查：实际 freeze/重建得到预定 S4 身份，三机 50 个 goal、静态图与初始 DVM 相符，一次真实资格路径能走到原 Bounded Host，区分 Stage 换代/整作业关闭，检查 H/请求/owned wall 的实际配置。复用现有 C3、S2–S4 的证据，不要求重验旧接口。以下为可选择的首试设计，具体参数应在新 map 和 CPU 时序已知后共同冻结。

| 项目 | 建议首试设计与可判读的结果 |
|---|---|
| 采样主体 | 一次独立 fresh attempt，E1、实际 M3/N50、10/300、headless、有任务 Camera、Lightweight、120 Hz/D12，正常场景，预先声明 seed。Actor 在 DVM 真行随机采样，模型版本固定至满 K 的 S10。保存初始模型身份。不要强派首任务、事后挑选种子、重抽或混入 external 样本。 |
| H、K 与更新数 U | 正常训练从 `--config` 读取 `horizon`（H），单位为 **Physics business intervals**，H/12 才是 Episode 可用槽。K 是每次更新的完整 D12 槽数，与单个 Episode 是否结束独立。建议先估计正式图上可实际抽中的首批任务及接续所需槽数 L，按接续、停稳、采集与并行安排给 H 和 K×U 留出看到完成及随后再选择的空间。可先比较 K128 和 K256，**如新域估计允许，首选 fresh K256、一次 attempt 预留 2–4 个完整 K（512–1024 槽，51.2–102.4 业务秒）**。若代表 L 已超出，重估 H 和 U 或预算，而非以旧参数作硬停止/失败线。该范围是首批学习证据窗口，不保证 50 项在此内结束。全任务成功终止、固定 H 截断和行政作业结束分别记录。总 LR schedule 与后续继续训练所需更新数一并预声明。 |
| 资源报价 | E1、10/300 的 Collector 直接数组计算为 K128 约 108.552 MiB、K256 约 216.262 MiB；P1-B K32 测过 29,117,750 B，而进程工作集峰值为 7.295 GiB。以外部 N4 R3 的 owned 时间仅作量级换算，256 槽约 30.6 min；N50 的路线、采集、forward、S10、checkpoint 及小时成本尚无同域实测。按新域估算选一个做得完完整 K 的预算，明确失败/中断时只认已提交槽与最近发布代。 |
| 一次正样本的判读 | 找实际随机 raw、mask、logprob、effective 与绑定；用当次扫描数据/目标一致性、OFF、Authority receipt 和 task ID 对上首次完成的正槽，再跟到 Collector 和包含该槽的 S10。向前标出领取所在 K、间隔和中间 bootstrap，向后看下一合法 OPEN。若正槽在未满 K 的尾段，只报已采，尚未消费。若仅有 Critic 更新，单独报告。 |
| 初次行为及更新 | 逐机计 0、1、≥2 个合法任务的行，区分单选加 NO-CLAIM、多个可比较任务、可争抢与真正冲突。保存 DVM 真行的 rollout/Actor、已消费样本与跳过数、完成时延、每阶段 wall/RSS/输出。用开局、他机忙碌、交付后、共享边/败方等少量相同观测比较更新前后 P(各合法任务)、P(NO-CLAIM)、rank、优势及实际行为。单次概率变化只说明可测，不直接判优。 |
| 首次证据与后继 | 可得到同域真实有选择的样本、完成奖励与若干更新就值得评审；正例、无正例、部分轨迹都保存。若预算只够一个边界，收益只到哪个环节就报到哪里。不把 loss 非零、checkpoint、开跑或一个回合完成当作学会分配。首次评审可依据这一个 attempt 的实际前缀。 |

**失败时先定位哪一环。** (1) 没 DVM/一直仅一个任务，核对 map、实际 ownership、失败边和各机候选；(2) 有多选却持续不领，核对合法概率、随机样本与确定性 mode、重复 OPEN 和本机工作的机会成本；(3) 有效领取后无交付，按实际路线→定位→光轴命中/数据→OFF→Authority 首个缺口定位，区分 H/资源截断；(4) 有 Complete 但没有正槽或未进 S10，按 transition、唯一收据、完整 K 和更新状态定位；(5) 正槽已消费但选择无改善，分析同 K 的资格行/advantage 及跨 K 值函数误差，与同态概率、后续真实成本核对。只有观察支持具体学习机制假设后，再比较单一改动；没有证据要求现在删除 NO-CLAIM、加 Claim 奖励或改 GAE。

## 9. 持续训练、冻结部署与论文评价

- **持续训练。** 从本域实例记录每 K 采样/优化/保存 wall、峰值 RSS、有效选择/h、正槽与真实交付/h，再确定一次连续作业长度和保存频率；CPU 预估不能充当训练吞吐。保留相同 K/调度的优化状态与新 Episode 恢复收据。对相同实例分布观察多个更新阶段，并分别估计随机训练与冻结部署行为。真终止、截断、故障首错、残缺 K 和恢复 discontinuity 分列；训练流水 `episodes_completed` 不能直接充作成功数。
- **冻结比较。** 选择固定版本，在同一任务集、初态、许可和动作 mask、Resolver、Authority、S4 物理/扫描、H、成本和扰动下，与简单 nearest/greedy 做配对。主评估 deterministic，另报随机评估，推理期禁止更新。先给同一预算的 paired 完成数/完成率、真实 makespan（未完成记删失及观察时长）、实际路径 m、分相执行/等待时间、每机器人完成数及有效工作时长分布。必要时给路径/定位/交付分项，不将持有时长当有效工作，也不把未实测能耗做成本。
- **共同 Horizon 的进度。** 定义 `C(t)=已 Authority 完成的不同任务数/50`，用相同业务 Horizon T 报 `(1/T)∫₀ᵀ C(t)dt`。提前成功数学延拓 C=1；提前不可恢复/基础设施中止的尾段口径需预声明，缺失另报，不能比较不同观察时长的原始积分。该量是任务完成进度 AUC，几何表面覆盖和重建质量在本研究范围之外。
- **策略指标。** 逐机报 raw→effective、主动 NO-CLAIM 的机会分母、替代行动概率/排序、多任务样本/h、Actor 样本/h、Critic 已采/已消费槽/h、Complete/h、reward、学习曲线及更新/保存成本。对真正同提的冲突，记录胜负、败方后续动作以及等待造成的实际成本；发生过的 Release、failed-pair、reassign 按原因、接手合法机会、实际选择与交付成功分母报告。跟踪长时延成功的价值传播、冻结策略下正完成数和负载，不以同一批训练轨迹既选模型又报最终性能。
- **论文扩展。** 首个实例用于开发、不能证明泛化。后续冻结多个任务实例/初始条件，分开训练、选模与最终测试，多个 seed 在相同实例上配对；以 Episode/实例为统计单位，报告未完成与不确定区间，不把 D12 或重复等待决策当独立重复。启发式比较测试“分配是否更好”；必要消融测试某项 lifecycle-aware 决策/信用语义的贡献，维持执行安全、真实收据和公共信息一致。动态扰动先选一条有真实接手余地的共享 Pair，按可复现触发、相同扰动与实际 S3 证据规则比较，随后才扩展强度/实例。数量、效应阈值和正式矩阵以先导成本与方差为据。[研究协议 v0.2](../20261116/LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md)

## 10. 待共同决定、复核范围与停止点

1. **任务身份**：是否批准把测量一致、每项有独立含义的近表面 N50 定为正式研究实例；目标由已有业务/CAD 清单提供，还是按现有近表面输入方法补足。旧 CSV 保留为技术历史基准。若静态域仍有洞，需决定继续准备哪一类边或将试验标为部分覆盖。
2. **首批证据的投资**：是否批准“域准备＋最小 S4/bounded 接线”作为下一实施项。待该输入可复核后，再决定一次 M3/N50 fresh Lightweight pilot 的 H、K、U、总调度、合法的墙钟/存储额度及保存频率。默认优先真实随机轨迹，有具体执行歧义时才单列外部对照。
3. **论文边界**：何时加入可恢复扰动、是否允许普通 Release 后同机再领、不可恢复真终止/AUC 尾部口径，以及冻结策略与启发式的正式比较预算。首批正常学习不以解决所有自然故障、扩大到十机或重新优化控制为条件。

**本次验证和复现定位。** 使用指定 Python 的 `-B` 做 JSON/CSV/OBJ 小规模只读归约、上述配置工厂与 CPU 初始 OPEN 检查。表 A 的统计可从 `pair_evidence.json.rows` 以 (robot_id,task_id) 分组；其他 map 按 `pairs` 做相同分组。量程计算使用每个光心与 26,959 个 WORLD 顶点。历史训练样本以每条实际机器人的采样存在、legal indices、raw 与所属 K 计，合格任务数不含容量 300；R3 的重分箱公式为 `1+floor((block−1)/K)`。只读已留存的小型汇总/训练段，未重审大型 Journal；日志在本机，报告、输入和源码链接提供可追溯身份。[C3 原训练收据](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/training.json) · [P1-B 小型训练段与流水](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/attempt_01/) · [R3 业务独审](../../../../../../../../logs/scan_assignment/s4_c_r3_native/business_review.json)

在仓库根目录可用以下只读命令复算决定任务域结论的两组数字。本次输出为 `26959 50 50 0.841359 2.118345`，以及每机 20/18/7 对、0/1/2 个执行者的任务分别为 16/23/11 项。

```powershell
@'
import csv, json
from collections import Counter
from pathlib import Path
import numpy as np

task = Path("source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator")
cfg = Path("scripts/environments/configs")
scene = json.loads((cfg / "cr12_layout_b_m3n50_probe_v1.json").read_bytes())
mesh = scene["workpiece"]
assert mesh["rotation_wxyz"] == [1, 0, 0, 0]
with (task / mesh["path"]).open() as obj:
    vertices = np.array([list(map(float, line.split()[1:4])) for line in obj if line.startswith("v ")])
world = vertices * mesh["scale"] + mesh["translation"]
bounds = []
with (task / "configs/viewpoints/component_mesh_jittered_n50.csv").open(newline="") as src:
    for row in csv.DictReader(src):
        center = np.array([float(row[k]) for k in ("x", "y", "z")])
        w, x, y, z = (float(row[k]) for k in ("qw", "qx", "qy", "qz"))
        axis = np.array([1-2*(y*y+z*z), 2*(x*y+w*z), 2*(x*z-w*y)])
        bounds.append(np.min((world-center) @ axis))
evidence = json.loads((cfg / "cr12_m3n50_m1_cpu_v1/pair_evidence.json").read_bytes())["rows"]
first = [r for r in evidence if r["evidence_status"] == "CPU_SUPPORTED"]
per_task = Counter(r["task_id"] for r in first)
print(len(world), len(bounds), sum(v > 0.5 for v in bounds), round(min(bounds), 6), round(max(bounds), 6))
print(Counter(r["robot_id"] for r in first), Counter(per_task[t] for t in range(50)))
'@ | & 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 -
```

本次交付为一份主报告和两处最小导航更新。正式源码/配置/任务域、依赖、历史产物及 Git index 均未写入；Native App 启动数、实际 Physics 推进数、训练/HAPPO 更新数和正式 checkpoint 写入数均为零。S5-A 到此停止，等待 GPT 审阅和用户选择。
