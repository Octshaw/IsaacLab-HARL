# M2-B-R6 · 测量一致的视点集合与任务执行域建设

2026-11-25。32 个不同光心的中心射线均在原工件选定曲面上约 0.300 m 首交。正式 N4 覆盖三台机器人，六条实验许可边均完成首站路线编译与理想反馈 A2。真实三机 Headless 场景内，两次 r1 受控保持均在 Camera ON 之前停止。当前阻断位于近距离扫描姿态的物理保持。四任务自然执行及训练均未启动。

| 里程碑 | 本轮判定 |
|---|---|
| MESH_SURFACE_VIEWPOINT_PREPARATION_IMPLEMENTED | 已实现。复用历史生成器、CSV 与真实 loader |
| MEASUREMENT_CONSISTENT_VIEWPOINT_POOL_PREPARED | 已建立。32 个候选，完整工件首交与有限视场采样 |
| M3N4_EXECUTION_DOMAIN_CPU_PREPARED | 已建立。12 对盘点、6 对许可、双侧站位及理想运动证据。四个 baseline 终姿有静态力矩缺口 |
| M3N4_REPRESENTATIVE_NATIVE_SCAN_VERIFIED | 未通过。业务帧、点云、独立 custody 和正常业务 OFF 均为 0 |
| M3N4_NATURAL_EXECUTION_CONFIG_READY | 配置加载层通过。正式消费者可构造 M3/N4、选用外部 nearest、发布初始策略掩码。物理可执行性及完整 episode 未验证 |

## 输入与坐标

基线为 `main`，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，领先本地 origin/main 五个提交，已有未提交成果，暂存区为空。沿用 M1 的站位与路线工具、M1-R1 的几何与运动恢复、M1-R2-A 的实际起点 A2 和当期多任务 CPU 方法。旧 45 条边及 t13 的历史实测姿态均未进入新域的证据。[M1](../20261122/M3_N50_M1_CPU_DOMAIN_READINESS_REPORT.md) · [M1-R1](../20261122/M3_N50_M1_R1_EXECUTION_FEASIBILITY_RECOVERY_REPORT.md) · [M1-R2-A](../20261122/M3_N50_M1_R2_A_FORMAL_A2_CAMERA_TIMING_INTEGRATION_REPORT.md) · [多任务 CPU 基线](M3_N50_MULTI_TASK_EXECUTION_CPU_PREPARATION_REPORT.md)

冻结 `trackscan_sharp49_ideal_v1`，640×480，HFOV/VFOV 为 61.9275°/48.4555°，名义距离 0.300 m，测量光轴深度 [0.100, 0.500] m，渲染裁剪 [0.01, 10] m。0.300/0.500 m 面幅分别为 360×270/600×450 mm。沿用 `owned_drawable_rgbd_v1`、`rgbd_pointcloud_v1`、`accepted_window_v1`、T3 有限预热与请求代际隔离。R5 固定参考、历史 t13 mounted 读回各自保留原证据归属。旧 N50 用代理外包围盒及 0.8 ± 0.12 m 生成，50/50 超出新量程；本轮用原 YAML 重生成并对比全部 CSV 文本。[R5 报告](M3_N50_M2_B_R5_SCANNER_MEASUREMENT_MODEL_AND_VIEWPOINT_CONSISTENCY_REPORT.md) · [N50 逐行几何](M2_B_R5_N50_GEOMETRY.csv) · [历史 Headless 读回](M3_N50_M2_B_R3_R4_HEADLESS_SCAN_READBACK_RECOVERY_REPORT.md)

### 选定曲面及采样

原 OBJ 有 26,959 顶点、60,664 三角面，单一对象 obj1，缺少可用的 group、材质和法向语义标签。按共享顶点索引得到 174 个连通部件。原 Layout-B 一次应用 mm→m 比例 0.001、单位旋转、平移 (−1.709500, −0.830778, −3.089816) m。R5 固定相机中心在 z=1.10 m 看向 +Y，先遇到窄横条组件 145（面 47127，z 约 1.072–1.124 m）。把参考射线升至 z=1.18 m，在 0.330719 m 首交面 15840，对应组件 40。邻近横向、纵向射线和投影图共同显示跨越工件宽度的连续曲面与两个开口。该部件含 6,676 面，WORLD 边界为 (−1.500,−0.423,0.294) 至 (1.500,−0.193,2.146) m。本轮把其中指定区域解释为待扫描蒙皮，未对其余部件赋予逐面语义。Native 继续加载完整原 OBJ 和支架的静态 triangle mesh 碰撞。[场景与工件注册](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/scene.json) · [WORLD 投影图](M2_B_R6_VIEWPOINTS_WORLD.png)

显式模式 `visible_skin_region` 按 X–Z 分格作种子抽样，从指定 Y 侧投向曲面；根据观察侧选择三角法向符号，沿法向外移 0.300 m。对**全 OBJ** 检查首交，跳过中心被其他面遮住的候选；以 WORLD 上向确定 roll，使用既有 look-at 备选轴。首批 24 点 seed 7，X∈[−1.44,1.44]、Z∈[0.70,1.85]。为给位于工件右侧的 r0 提供候选，只补充一次右上区域 8 点，seed 17，X∈[0.68,1.44]、Z∈[1.48,1.85]。实得目标 X∈[−1.3882,1.3277]、Z∈[0.7233,1.8399]，两侧各 16 个光心。另对首批 3、4、12、19 在同一光心、同一光轴评估 0°、±35°、±90° 的 roll；这 20 个方向选项未计入 32 个空间位置。[生成器](../../../../../../../../scripts/environments/generate_mesh_viewpoint_csv.py) · [首批 YAML](../../../configs/scenarios/generate_cr12_skin_region_v1.yaml) · [补充 YAML](../../../configs/scenarios/generate_cr12_skin_supplement_v1.yaml) · [完整 32 点 CSV](../../../configs/viewpoints/cr12_skin_all32_v1.csv) · [候选编号映射](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/pool_index.json) · [roll 来源](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/roll_sources.json)

每个候选的面索引、参考点、修正法向、光心、WXYZ 四元数、距离、seed、测量模型与 3×3 光轴深度首交保存在 manifest。32 个中心均命中选定部件；288 条代表射线中 281 条量程内，239 条首交该曲面。其他射线可见支架等部件或越过轮廓。它们描述 CPU 有限机位采样，不给出像素覆盖率，也未考虑运动中的机器人遮挡。输入保留 WORLD 米制、Camera +X 前向、+Z 上向，真实 loader 采用固定外参 `T_WS = T_WC · inv(T_SC)`。最终四行从实际 loader 回读，以 `T_WS · T_SC` 重建 Camera，矩阵逐元素在 1e−12 内一致。[首批 manifest](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/pool_manifest.json) · [补充 manifest](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/supplement_manifest.json) · [最终两套 WORLD 位姿与射线](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/final_targets.json)

| 任务 | 来源 | Camera WORLD 光心 (m) | 中心首交面 | 邻域含中心，蒙皮 / 量程内 |
|---|---|---|---:|---:|
| t0 | 补充 0，整体编号 24 | (0.746, −0.519, 1.486) | 16267 | 6/9，9/9 |
| t1 | 首批 4，roll +35° | (−1.154, −0.496, 1.224) | 15721 | 6/9，8/9 |
| t2 | 首批 19，roll −35° | (−1.212, 0.084, 1.532) | 18265 | 6/9，9/9 |
| t3 | 补充 5，整体编号 29 | (1.209, 0.054, 1.698) | 18689 | 9/9，9/9 |

t1 有一条角点射线未命中。四个目标兼顾前后两侧、左右不同运输距离、r1 的近程保持候选及两个共享任务。该选择用于集成调试，未来训练和评估仍需要更广实例。[最终 N4 CSV](../../../configs/viewpoints/cr12_skin_n4_v1.csv)

## 机器人执行域

对每个光姿势检查 7 个相对朝向（0°、±25°、±50°、±75°）与 4 个站位伸距（0.90、1.10、1.25、1.40 m）。首站检查沿用直达站位的工件/停车机器人间距，实际编译器给出运输代价。通过路线筛查后检查原 IK 分支、FK、关节限位、腕部、scanner、连杆和中间构型。发现单一工件外包围盒把弯曲面前的空隙算为占用后，在**离线**检查中按部件与 0.25 m 网格对三角形分组，每组包住其所有三角顶点，再用原碰撞顶点与实际三角形在候选分离轴上的投影检查；无法证明分离即保留未决。沿用每侧 2 mm 外扩与原分离容差。没有更改 Native 几何保护、动力学、A2 或 C1。一个未选首批候选 12 在 A2 第 4080 步的 scanner 仍无法证明与工件分离，记录对应路径和具体碰撞体。[筛查实现](../../../../../../../../scripts/environments/analyze_cr12_surface_domain.py) · [未选轨迹证据](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6/rejected_r1_pool12.json) · [原始候选试验目录](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6/)

**全部 12 对**。表中数字是该站位的首站路线长度、运输测量步数和之后的 A2 步数。U 表示 28 个采样站位的首站直达路线均未通过，该对在本配置未许可，其他路线、站位或执行方式的物理可行性为 UNKNOWN。

| 机器人 | t0 | t1 | t2 | t3 |
|---|---|---|---|---|
| r0 baseline | 3.365 m / 9195 / 7128 | U | U | 3.454 m / 9435 / 4986 |
| r1 C1 | U | 2.360 m / 6486 / 5468；S1 停止 | 2.408 m / 6614 / 6051；S2 停止 | U |
| r2 baseline | U | U | 1.407 m / 3915 / 6538 | 1.937 m / 5345 / 6004 |

六条数值边均在实验 map 获得许可，理想反馈达到原 PoseMonitor。每条路线保存了目标、站位、branch、六关节 seed、路线代价与终站误差，实际轨迹证据含逐步命令与两类 base 矩阵。运输及 A2 各按约每 40 步抽查并含端点。运输共 1,015 个移动轨迹样本；A2 共 914 个几何样本。抽样间隔内的连续接触、真实 AGV 误差及动态安全尚未获证。[Pair/Station 许可与 seeds](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/execution.json) · [全部 12 对及静力矩](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/pair_inventory.json) · [路线与 A2 回放](../../../../../../../../scripts/environments/analyze_cr12_surface_schedule.py)

**静载限制直接影响后续决策。** 按原 COM、质量、FK 与重力计算，r0/t0、r0/t3、r2/t2、r2/t3 的 joint_2 保持力矩绝对值依次为 132.63、144.81、131.40、130.48 Nm，均超过 baseline 的 60 Nm；joint_3 分别为 32.81、45.69、34.40、37.90 Nm，均超过 30 Nm。该结论限定于冻结站位与分支的模型静载，未实测这四对的 Native 力矩。r1 两个站位在 C1 的 150/60 Nm 范围内，但随后均出现实际保持失败。因而目前四项任务都有 CPU 运动依据，**已验证物理可完成的任务数为 0/4**。

### 连续、并行与共享

- **连续 r1/t1 → t2。** 前一任务理想终姿直接运输的最小包络余量为 −0.6582 m，来自 scanner。在 t1 站位从非零终姿回到首段轨迹上实际访问过的非零运输姿态，需要 4,363 步，包络余量 +0.03350 m。随后编译 4,975 个运输测量步，在 t2 再定位 6,413 步。三段通过本轮抽样；自然消费者是否实际执行此离站动作仍待验证。
- **三机并行。** r0/t0、r1/t1、r2/t2 从各自初站同时出发，运输末尾保留 120 步无提交静止区间。三个运动终点在第 16,323、11,954、10,453 步；对齐 418 个时间边界，机器人间最小抽样轴向余量 0.29944 m。排程只提供运动见证，控制策略仍使用 nearest。
- **共享与接手。** t2 可由 r1/r2 选择，t3 可由 r0/r2 选择。对 t2，用 r1/t2 理想终姿占位，r2 从初站沿原轨迹接近，在 265 个边界中 71 个出现跨机器人包围盒重叠，首个为第 7,680 步。让 r1 先执行 t2→t1 的非零收臂、运输与定位（4,956 / 4,975 / 4,499 步），到 t1 后保持，再检查相同的 r2 路径，265 个样本全部通过，最小余量 0.27013 m。r0 在该对照中停于初站。t3 仅有两条独立首站候选；以上均未发生真实 Release/Reassign。[参考排程与退出前后对照](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/reference_schedule.json)

## 两次真实 mounted 验证

实际三机四任务 Stage、r1 C1、r0/r2 baseline、重力、S0/I0、120 Hz、GPU Dynamics/Broadphase、TGS、NumPy、W8。Headless、D3D12，关闭 viewport，使用 r1/link_6 的专属相机与产品。选 r1 的依据是新站位的实际 FK、理想 A2 与静载初筛，并可使用已独立验证过的 C1 实例。两次均在 PLAY 前按新解设置 q、零 dq，位置目标为 q 加解析静载除以相应刚度，速度目标为零。进入验证后只读回实际物理状态，保留活动目标 getter 与原命令间隙保护。S2 选用了另一侧和另一 joint_2 初态。精确 q、q_target、station、T_WS 及静载向量见各次 preflight 和独立复算。[S1 初态](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6/S1/attempt_01/preflight.json) · [S2 初态](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6/S2/attempt_01/preflight.json) · [原始反馈逐步复核摘要](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6/native_review.json)

| 正常 App | 首错及边界 | 末次位置 / 角度误差 | max ∣dq∣ (rad/s) | PLAY / owned-tree |
|---|---|---:|---:|---:|
| S1 r1/t1 | Physics 25，0.208333 s，受控活动目标间隙超限 | 3.33085 mm / 0.20441° | 0.01197 | 13.187 / 36.140 s |
| S2 r1/t2 | Physics 122，1.016667 s，PoseMonitor NO_PROGRESS | 3.22453 mm / 0.21353° | 0.00780 | 69.281 / 91.515 s |

S1 的 joint_2 目标减实测 q，从初始设计 −0.032589 rad 到末次 −0.035049 rad，越过原 0.035 rad 界限。S2 的归一化误差在监测一秒内从 0.061205 升至 1.612263，触发原无进展判断；末次速度已低于 0.01 rad/s，位置仍大于 2 mm。独立读取 S1 的 25 个、S2 的 122 个真实 mounted 样本，用 link_6 实测矩阵复算 Scanner WORLD 与姿态误差。两者都没有满足 2 mm、0.25°、0.01 rad/s 且连续一秒的稳定窗口。现有证据定位到受载近距姿态的保持过程，未隔离引起漂移的单一动力学根因。[S1 首错](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6/S1/attempt_01/native.json) · [S2 首错](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6/S2/attempt_01/native.json)

每次 T3 初始化预热 8 个 update，Physics 时钟前后一致。业务 `begin_calls=0`，当期窗口 0，业务 RGB/Depth reads 均为 0。无可独立打开的本轮 capture、原深度、WORLD PLY 或捕获元数据；没有当前任务 custody、正常业务 OFF、Authority Complete 或正奖励。固定参考图未用于代替实际扫描。两次均观察到物理 stop 返回和 STOPPED 事件；App 关闭已开始，close 调用返回标记为 NOT_OBSERVED。owner 均记录 exit 0、无强杀、无剩余 PID。**正常 2 次，备用 0 次，合计 127.655 s**，单次均低于 600 s、累计低于 1,200 s。两次首错均属于目标技术验证，至此停止 Native。[S1 业务记录](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6/S1/attempt_01/camera_result.json) · [S2 业务记录](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6/S2/attempt_01/camera_result.json) · [S1 owner](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6/S1/attempt_01/owner.json) · [S2 owner](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6/S2/attempt_01/owner.json)

## 冻结入口、测试与预算

独立的 `natural_input.json` 通过 `run_cr12_native_bounded_training.py --surface-input` 选择。其余三个必填参数为 `--surface-horizon`、`--surface-request-wall-s` 与 `--surface-owned-wall-s`；此外按原入口指定一个新的 `.../attempt_01（位置参数）`。复用 external-nearest 分支，显式选用 N4、三机、容量 10/300、C1 只配 r1、W8、已冻结的测量模型以及 T3/采集/归档/OFF。CPU 复核通过 supervisor 与 child 共用的预检序列化/回读、源码与本地资产摘要，正式输入从版本化目录读取。训练配置、网络及奖励定义未改。[冻结自然输入](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/natural_input.json) · [入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [场景加载与合同](../../../../../../../../scripts/environments/_cr12_surface_contract.py)

改动集中在生成器及其表面模式、离线筛查与排程脚本、独立配置、Layout-B 场景/碰撞上下文 ID、原 IK 分支只读结果、受控相机入口、自然运行的合同选择/相机预热/归档，以及 CR12 桥接器与固定规模适配器。实际 OPEN 测试发现旧桥接器把三机器人一律映射到 N50；现按 (M,N) 选用明确规模。representative 初始记录按实际任务数输出，N4 成功停车要求四项都完成；时限截断沿用原退出。测试在真实初始 OPEN 看到 10×301 动作掩码，第 4–10 个机器人行全无效，第 5–300 个任务全无效，三台真实机器人保留 NO-OP 及各自两条许可。传感器实现沿用冻结工作树。[定向测试源码](../../../../../../../../source/isaaclab_tasks/test/test_cr12_surface_n4.py) · [定向 JUnit](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6/targeted_final.xml)

定向 CPU 检查包含新旧生成器逐行再现、不同 seed/数量、最终四目标光轴及坐标往返、FK/seed、12 对关系、真实 N4/N50 OPEN、时限与完成条件、冻结量程及业务预热/读回合同。首轮 CPU 测试 13 项通过，1 项暴露三机 N50 适配器硬编码；修复后的定向组 12 项全部通过，含三个 Camera owner 的实际配置绑定。保留了受控实验时的直接源码快照与原始结果，后续自然入口适配独立验证。[CPU 审阅脚本](../../../../../../../../scripts/environments/review_cr12_surface_results.py) · [隔离实验及复核原始目录](../../../../../../../../logs/scan_assignment/20261125_m3n4_r6/)

**后续预算建议，仅用于排期。** 六个单首站的运输与 A2 合计 10,453–16,323 步。r1/t1→t2 的示例从初站到第二次到位共 27,705 步，尚未计采集、OFF 和 D12 收尾。若后续顺序与这里的两段运动相近，可先按 **H=30,000–36,000** 个 120 Hz 业务间隔估算，按 12 对齐。S1/S2 的短保持实测 PLAY 均摊约 0.53/0.57 秒每 Physics 步，以此粗估约 4.4–5.7 小时 PLAY；显存、并行请求、长时日志或离站路径可能改变速度。建议单请求预留约 3–4 小时、单次 owned-tree 约 6–8 小时，由下一阶段根据实际路线决定。未冻结此预算，未用该估算启动 App。

**待审阅的最小后续问题**是现有驱动能否保持一个新的 0.300 m mounted 站姿。先对 r1 两次已记录的 joint_2/3、末端漂移与同目标其他站位/IK 的载荷余量作对照，优先找静载更低、原保护有余量的候选；r0/r2 的现有四个 baseline 终姿另行处理。代表位姿取得实测稳定、RGB-D、custody、业务 OFF 后，再决定自然四任务实验及离站动作接入。本轮未为此调参或消耗工程备用额度。
