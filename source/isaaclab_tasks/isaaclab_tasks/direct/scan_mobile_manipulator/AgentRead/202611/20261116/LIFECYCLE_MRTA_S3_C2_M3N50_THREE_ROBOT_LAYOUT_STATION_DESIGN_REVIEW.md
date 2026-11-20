# S3-C2 M3/N50 三机器人布局与任务站位设计审阅

2026-11-16 分析与建档；2026-11-18 中断恢复后完成核验，保留原归档位置。

DESIGN / OFFLINE ANALYSIS / REVIEW ONLY

**S3_C2_M3N50_LAYOUT_STATION_DESIGN_READY_FOR_REVIEW**

建议优先审阅 **B（+X、−X、+Y 三侧起点）**。它在本报告明确限定的几何筛选下，得到 49 个 SUPPORTED_CANDIDATE Pair、覆盖 48 个任务；101 个 Pair 保持 UNDETERMINED。A 保留旧 M2 起点，但这两个起点与新增工件的 AABB 存在约 23 mm 交叠，不能继承旧场景通过结论。所有 50 个站位仍为 PROPOSED / UNVERIFIED，**没有任何 Native 已确认允许 Pair**。

这是完整的设计交付，不是实施许可或 Native 就绪证明。尤其是当前运输合同的 ±4 m 坐标域、同朝向拒绝条件与旧路线预算尚不适合直接承接这些坐标；不得按本报告直接启动。

## 1. 工作区与证据边界

本轮开始：`2026-11-16T21:51:17+08:00`；分支 `main`，HEAD `c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，index 空。开始时已有 39 个 dirty/untracked 文件（16 tracked dirty + 23 untracked），不属于本轮的新改动。先保存逐文件 SHA256 基线，收尾逐字节比对；只新增本报告并前置两份导航入口。生产源码、CSV、资产、配置、历史报告正文均不改写。

本轮 App=0、Native=0、训练=0；C2 尚未消耗的单次 Native 预算保留。未执行 Git 写命令、未提交，也未清理旧日志。完整性结果见 [verification.json](../../../../../../../../logs/scan_assignment/20261116_s3_c2_layout_design/verification.json)；[基线](../../../../../../../../logs/scan_assignment/20261116_s3_c2_layout_design/baseline.json)。

## 2. 实际读取与使用的依据

| 范围 | 文件/直接用途 |
| --- | --- |
| 任务/导航/前阶段 | AgentRead/AGENTS.md、TASK_PROGRESS.md、REPORT_INDEX.md；C2 主报告 §9–18 |
| 数据与来源 | component_mesh_jittered_n50.csv；synthetic_smoke_n50.csv；aircraft_skin_with_frame.obj；生成 YAML、JSON；generate_mesh_viewpoint_csv.py |
| 输入与挂载 | _cr12_scan_task_input.py；_cr12_camera_mount.py；_cr12_demo_spec.py；既有原始/Camera/Scanner/EE 转换 |
| M2 原场景 | cr12_shared_task_m2n4_staggered_multidirection_v1.json；_cr12_shared_task_scenario.py；_cr12_multi_robot_fixture.py |
| Scene/Native | _cr12_multi_robot_scene.py；_cr12_mounted_transfer_scene.py；_cr12_multi_robot_native.py 的 TeamNative；_cr12_multi_robot_runtime.py |
| 运动与几何 | _cr12_task_station_planar_contract.py；_cr12_multi_robot_control.py；_cr12_arm_positioning_session.py；_cr12_pose_control.py；_cr12_transport_envelope.py / _contract.py；_cr12_runtime_support.py；_cr12_collision_refinement.py |
| 执行/IK | assignment_cr12_execution_adapter.py；_cr12_scan_executor.py 的 DifferentialIKController 创建；原 isaaclab/controllers/differential_ik.py 源码 |

关键入口：[旧 M2/N4 JSON](../../../../../../../../scripts/environments/configs/cr12_shared_task_m2n4_staggered_multidirection_v1.json)；[输入转换](../../../../../../../../scripts/environments/_cr12_scan_task_input.py)；[原几何细化](../../../../../../../../scripts/environments/_cr12_collision_refinement.py)；[原运输编译](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py)；[C2 历史主报告](LIFECYCLE_MRTA_S3_C2_M3N50_NATIVE_SCENE_EXECUTION_INTEGRATION_REPORT.md)。读取范围仅限本设计的直接依赖，没有重新全仓审计。

## 3. 工件、CSV 与 Stage 放置建议

建议 Prim `/World/Workpieces/AircraftSkinWithFrame`，静态工件，Z-up、Stage 长度单位 m。此 Prim **尚未创建**；静态导入/可见 mesh 与物理 collider 的具体 authoring 需实施时确认，不能默认一个可见 OBJ 已具备精确碰撞语义。

| 字段 | 建议/实测来源 |
| --- | --- |
| OBJ 原单位 | mm |
| 导入 scale | (0.001000, 0.001000, 0.001000) |
| rotation WXYZ | (1.000000, 0.000000, 0.000000, 0.000000) |
| translation (m) | (-1.709500, -0.830778, -3.089816) |
| 预期 world min | (-1.800000, -0.843000, 0.000000) |
| 预期 world max | (1.800000, 0.843000, 2.364966) |
| T_WF | I，提议将历史 generation world 显式注册为 Stage world |
| T_VC | I，用户允许的合成视点设计约定；不是实体手眼标定 |

资产 SHA256：`9e779f2cfddbb2e9a60691217d2abb7bb780ecb2f5661c666397c55bf6119dc7`；CSV SHA256：`f18ee898395e872037e93ff80659e6d480dc89b92460aee8da42bcbb7e2351eb`；本次 taskset identity：`5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e`。

CSV 已是 **完成上述 OBJ 缩放、旋转、base-center 平移后的 generation world**，单位 m、WXYZ；不是未放置的 OBJ 局部坐标。导入原 mm OBJ 时执行 `p_W=0.001·p_OBJ+t` 一次；CSV 不再乘 0.001、不再减 base-center。若未来改用已烘焙为 m/world 的资产，不可再应用同一缩放平移。任何后续非 identity 的 T_WF 必须同时作用于模型与任务，而非只改一方。

本轮重新读取实际资产/CSV/生成日志并计算 bounds；此前生成脚本逐行重现证据保留在 C2 §9–18，本轮没有重新生成视点。synthetic_smoke_n50 只核对身份，未替代 component 数据。

## 4. N50 分布、距离及成像语义

50 个唯一位置、仅 4 种旋转；原始 ID 0–49 不变。侧别依据 CSV 朝向/原生成顺序核对，不作新任务编号。原生成使用 proxy 中心 (0,0,1)、半尺寸 (3,1,1)，大于真实 OBJ 的 X 半尺寸 1.8 m；因此 proxy 约 0.8 m 工作距离不能当作真实表面距离。

| 侧别 | 任务数 | Camera xyz min | Camera xyz max | 到 OBJ AABB 下界范围 m | 到最近 mesh 顶点上界范围 m |
| --- | --- | --- | --- | --- | --- |
| +X | 13 | (3.711156, -0.372258, 0.767601) | (3.904070, -0.030311, 1.471108) | 1.9112–2.1041 | 1.9567–2.1468 |
| -X | 13 | (-3.918345, -0.451794, 0.698284) | (-3.722421, -0.079818, 1.687501) | 1.9224–2.1183 | 1.9815–2.1698 |
| +Y | 12 | (-1.753478, 1.711093, 0.707694) | (1.737467, 1.848358, 1.657888) | 0.8681–1.0054 | 1.0746–1.7830 |
| -Y | 12 | (-1.719077, -1.915615, 0.659480) | (1.332645, -1.684359, 1.537166) | 0.8414–1.0726 | 1.3225–1.7157 |

每个任务的真实三角面最短距离满足 `d(AABB) ≤ d(surface) ≤ d(nearest vertex)`；两列是各任务界值的范围，**不是精确 surface distance**。全部 50 条 Camera +X 中轴射线与 OBJ AABB 相交；未做 mesh raycast、可见性/遮挡或图像质量判定。此结果不保证光轴命中真实曲面。±X 的较长工作距离是输入数据特征，保持不变，不新增成像阈值。

Camera 世界范围：(-3.918345, -1.915615, 0.659480) 至 (3.904070, 1.848358, 1.687501)；Scanner/EE 原点范围：(-4.214700, -2.211971, 0.413980) 至 (4.200426, 2.144714, 1.442001)。

原 CSV 是虚拟 Scanner look-at frame（+X 前向、+Z 向上），不改称实测 Camera pose。显式 T_VC=I 后派生期望 Camera：

`T_WC = T_WF T_FV T_VC`；`T_WS = T_WC inv(T_SC)`；`T_WE = T_WS inv(T_ES)`。

使用现有 Runtime Mount Resolver：`T_ES=Rz(135°)`；`T_SC` 为 `Rz(−90°)`、平移 `(0,−0.29635580444,0.2455)` m；`T_EC` 为 `Rz(45°)`、平移 `(0.209555198964,0.209555198964,0.2455)` m。USD Camera 的 −Z 前向/+Y 向上由原转换函数处理。本轮全 50 项重新组合 Scanner→Camera 最大元素差 4.441e-16；只是代数验证。完整矩阵与原始 pose 分开保存在目标 JSON。

## 5. 机器人与几何依据

复用 fixed-lift0 的 6 关节链、10 个 source visual/collision 组件；几何 snapshot `77cf3f3225c4bb3ee8fe72368e217a501bbd9fd1e6980e39ca27f6d8ffafec0f`。原 nominal 初始 q 为六个零（配置假设，非本轮测量）。用原 FK 和源 mesh bounds 得到初始几何；地面 z=0，AGV link 原点 z=0.053。

AGV 聚合组件局部 bounds：(-0.527000, -0.430000, -0.053000) 至 (0.527000, 0.430000, 1.187500)；其 XY 外接圆半径 0.680168 m 是几何推导，**不是新增安全裕量**。Carrier collider 是现有 0.02 m 小立方体，中心相对 Carrier `(-0.35,0.30,2.0)`，不能误当作车辆尺寸。初始 Carrier/AGV nominal 重合仅为沿用原配置，实际绑定/readback 仍需 Native。

已有 integrated_demo 运输盒为 `[-.527,-.430000031,-.053]` 至 `[1.05,.43000006104,3.30]`（AGV frame），moving reserve 0.020 m。它不是任何关节姿态都成立的全臂活动包络。本次转场风险仅筛固定基座，不以此盒替代全机器人 swept 检查。

## 6. 两套初始布局（全部 m / rad）

全部 frame 为 `PROPOSED Stage World / AGV link origin`；独立命名空间建议沿用 `/World/CR12_0`、`/World/CR12_1`，新增 `/World/CR12_2`；各有独立 AGV/root、Carrier、link_6 Camera、render product。未 author 任何资源。

### 方案 A：Minimal-change

| Robot | X | Y | Z | Yaw | 来源/状态 |
| --- | --- | --- | --- | --- | --- |
| r0 | -0.100000 | -1.250000 | 0.053000 | 0.000000 | 旧 M2 JSON 实际 initial_station；PROPOSED / UNVERIFIED |
| r1 | -0.100000 | 1.250000 | 0.053000 | 0.000000 | 旧 M2 JSON 实际 initial_station；PROPOSED / UNVERIFIED |
| r2 | 4.727599 | -0.434977 | 0.053000 | 3.141593 | +X 站位质心；PROPOSED / UNVERIFIED |

### 方案 B：Coverage-oriented

| Robot | X | Y | Z | Yaw | 来源/状态 |
| --- | --- | --- | --- | --- | --- |
| r0 | 4.727599 | -0.434977 | 0.053000 | 3.141593 | +X 站位质心；PROPOSED / UNVERIFIED |
| r1 | -4.728940 | -0.085161 | 0.053000 | 0.000000 | -X 站位质心；PROPOSED / UNVERIFIED |
| r2 | -0.263331 | 2.703824 | 0.053000 | -1.570796 | +Y 站位质心；PROPOSED / UNVERIFIED |

站位质心只取同侧 50 项候选中的该侧 XY 均值，yaw 沿 Camera +X 朝向工件；不是优化任务、修改 Camera 或新路径规划。A 的 r2 复用 +X 质心；B 从四个有数据来源的侧质心中比较三侧组合。

| B 有限备选起点侧别 | 几何候选覆盖任务 | 候选 Pair | 全任务 nearest-start 距离和 m |
| --- | --- | --- | --- |
| +X/-X/+Y | 48 | 49 | 69.462846 |
| +X/-X/-Y | 43 | 46 | 70.082728 |
| +X/+Y/-Y | 38 | 40 | 90.807608 |
| -X/+Y/-Y | 40 | 42 | 94.153020 |

B 推荐 +X/−X/+Y：本次有限候选中覆盖最多、全任务 nearest-start 欧氏估计也最小，无任意加权总分。不是全局最优布局；+X/−X/−Y 仍可作为研究者比较的备选。

## 7. 初始空间关系

A 三机器人之间的 nominal 全组件 AABB 无重叠；但 r0 内侧 y 上界 −0.819999939、r1 内侧 y 下界 0.819999969，与工件 y 范围 ±0.842999998 形成约 **0.023 m** AABB 重叠。它是粗包围盒风险，未证明真实 mesh 接触；也不能视为新工件场景已通过。B 三起点的 source nominal 全组件 AABB 与工件以及彼此均分离。

| 方案 | r0-r1 中心距 m | r0-r2 | r1-r2 | 初始 robot–OBJ AABB 重叠数 | 初始 robot–robot AABB 重叠数 |
| --- | --- | --- | --- | --- | --- |
| A | 2.500000 | 4.895914 | 5.113205 | 2 | 0 |
| B | 9.463007 | 5.895885 | 5.264988 | 0 | 0 |

这些结论只覆盖 source 几何与 nominal q=0。站位时的整臂姿态、碰撞、动力学、实际 ground/contact、Stage 有限工作区和其它障碍物均未建立。A 保留两处旧坐标的实施改动较少，但保留坐标并不保留其加入工件后的物理结论。

## 8. 候选站位推导：由旧站位关系到源几何修正

旧 r0/task1 的实际 station 为 `(0.6,-1.25,.053,.2)`；以原 Scanner→EE 变换求得该站位 frame 中 EE 水平偏移 `h_old=(0.556319912170,-0.173858526243)` m。原目标 EE 高度约 2.811 m，新任务低至 0.414 m，因此仅迁移 XY 模板。直接迁移时，47/50 个目标的已知 link_6/Scanner source 包围盒与固定组件包围盒有重叠；该未修正模板不进入推荐表。

取 proposed root yaw = desired Camera yaw，因此 EE 相对 root yaw 恒为 −45°。从真实 source bounds 求得固定组件最大 x 0.527000 m、EE 组件相对目标的最小 root-x -0.073960 m。采用：

`h_x=max(h_old_x, fixed_x_max − tip_relative_x_min + 2×0.002 + 0.020)`

得到 `h=(0.624960,-0.173859)` m。两个 2 mm 来自原 geometry refinement 每个形体 WORLD margin；20 mm 来自现有 integrated_demo moving reserve，作为本设计沿 x 的工程余量复用，**不是经过标定的新场景安全距离**，不写进运行门控。其影响是基座比未修正模板再向外移 0.068640 m。若研究者不接受这项裕量复用，需重新计算表格，不能默默落实。

每个任务：`station_xy = EE_xy − Rz(Camera_yaw)·h`；`station_z=.053`；`station_yaw=Camera_yaw`。机器人具有相同模型，因此同一任务的候选 station 几何相同，Pair 差别来自初始位置/粗路线关系，并非虚构机器人的能力差异。

50 个候选 station 的固定 AGV AABB 与 OBJ AABB 均不交叠；已知 link_6/Scanner 目标与固定组件也无 source AABB 交叠，原 OBB refinement（原 2 mm margin）对这 2×3×50 个已知 collision 形体对给出分离。这只验证可由目标直接确定的末端与固定部分；中间 link_1…5 不可由 EE 唯一反推，未构造假关节姿态。

必要但不充分的运动学界：肩点 `p_sh=T_WA·(.105,0,1.412,1)`；腕点 `p_w=p_E−.123·R_E[:,2]`；链长三角上界 `.76+.54+.15=1.45 m`。计算的肩腕距离范围 (0.567363, 1.295727) m，50 项均未超界。该界忽略关节限位和姿态耦合，**不证明存在 IK 解**。原正式定位使用运行时 Differential IK；本轮不调用 App，不写替代 IK，不改残差阈值。

## 9. 代表性 Camera / Scanner / EE 与站位

下表 pose 为 xyz + yaw（这 4 类目标均只有纯 Z 旋转；完整 WXYZ/4×4 在 JSON），station 为 xyz+yaw。代表 Pair 用 B；`SC`=SUPPORTED_CANDIDATE，`U`=UNDETERMINED，均为 GEOMETRIC_CANDIDATE 证据级，不是 Native eligibility。

| B Pair | desired Camera | execution Scanner | execution EE | station | 移动估计 m | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| r0/t0 | (3.801785, -0.372258, 1.360563, 3.141593) | (4.098140, -0.372258, 1.115063, -1.570796) | (4.098140, -0.372258, 1.115063, 2.356194) | (4.723101, -0.546117, 0.053000, 3.141593) | 0.111231 | SC |
| r1/t1 | (-3.820535, -0.079818, 0.793261, 0.000000) | (-4.116891, -0.079818, 0.547761, 1.570796) | (-4.116891, -0.079818, 0.547761, -0.785398) | (-4.741851, 0.094040, 0.053000, 0.000000) | 0.179665 | SC |
| r2/t2 | (1.737467, 1.848358, 1.494699, -1.570796) | (1.737467, 2.144714, 1.249199, -0.000000) | (1.737467, 2.144714, 1.249199, -2.356194) | (1.911325, 2.769674, 0.053000, -1.570796) | 2.175653 | SC |
| r1/t3 | (-0.916396, -1.790807, 0.659480, 1.570796) | (-0.916396, -2.087163, 0.413980, -3.141593) | (-0.916396, -2.087163, 0.413980, 0.785398) | (-1.090255, -2.712123, 0.053000, 1.570796) | 4.487868 | SC |
| r0/t23 | (-0.366387, -1.692442, 1.028618, 1.570796) | (-0.366387, -1.988798, 0.783118, -3.141593) | (-0.366387, -1.988798, 0.783118, 0.785398) | (-0.540245, -2.613758, 0.053000, 1.570796) | 5.700638 | U |
| r1/t43 | (0.037932, -1.793888, 1.226963, 1.570796) | (0.037932, -2.090244, 0.981463, -3.141593) | (0.037932, -2.090244, 0.981463, 0.785398) | (-0.135927, -2.715204, 0.053000, 1.570796) | 5.292721 | U |
| r1/t49 | (-3.790332, -0.373452, 1.489133, 0.000000) | (-4.086688, -0.373452, 1.243633, 1.570796) | (-4.086688, -0.373452, 1.243633, -0.785398) | (-4.711648, -0.199593, 0.053000, 0.000000) | 0.115731 | SC |

station_source 对全部表项均为 §8 的源几何修正模板；Frame 均为建议 Stage world。t23、t43 保留目标与候选坐标，只是本筛选下没有支持的首路线 Pair，不能记为 Failed-pair。

## 10. 150 Pair 分类方法及范围

每套布局独立分析 3×50=150 项，合计 300 行；结果标为 **PROPOSED_PAIR_SET**，`production_complete_allowed_set=false`，不调用生产 Execution Map compiler，不写 mask。

SUPPORTED_CANDIDATE 的含义：本站位具有上述几何来源，未超必要运动学界，初始 nominal source AABB 与工件分离，已知站位固定/末端几何未发现粗重叠，而且起点→站位的直线基座外接圆筛选未遇到工件包围盒或其它机器人的初始基座外接圆。这仅支持继续验证该几何候选；IK、全臂 swept、相机采集、旧合同适配仍未验证。

工件路线筛选采用 OBJ XY AABB 向各轴扩张基座外接圆半径后做解析 slab 相交；其它机器人采用段到中心距离 ≤ 两个基座半径。该近似保守，工件角部有过估计，且完全不包含中间机械臂。只是本报告的候选证据分档，**不是新运行准入条件**。

存在粗重叠或信息不足记 UNDETERMINED；无候选和高成本不等于任务失败。没有证据可排除其它合法站位/路线，故 EVIDENCED_INFEASIBLE=0。已有 Native 合同不接受某提议坐标，也只记录实现不兼容，不伪称物理不可达。

| 指标 | A | B |
| --- | --- | --- |
| SUPPORTED_CANDIDATE | 20 | 49 |
| EVIDENCED_INFEASIBLE | 0 | 0 |
| UNDETERMINED | 130 | 101 |
| r0/r1/r2 候选任务数 | [0, 0, 20] | [20, 17, 12] |
| 有 ≥1 候选 Robot 的任务数 | 20 | 48 |
| 候选 Robot 数 0/1/2/3 的任务数 | [30, 20, 0, 0] | [2, 47, 1, 0] |
| 仍存在 UNDETERMINED Pair 的任务数 | 50 | 50 |

A 无候选任务：1, 3, 5, 6, 9, 10, 11, 13, 14, 17, 18, 21, 22, 23, 25, 26, 29, 30, 33, 34, 37, 38, 39, 41, 42, 43, 45, 46, 47, 49。

B 无候选任务：23, 43，均位于 −Y 侧，处于本直线粗筛的任务孤岛；是否可绕行/更换站位仍未知，不升级为 Episode Unrecoverable Failure。

## 11. 50 项站位与候选 Robot 明细

表中的机器人列表是本报告分档的候选，不是生产允许集合；未列出的所有 Pair 都保持 U，而非 false/failed。各项 z=0.053 m。

| Task | 侧 | Station X | Station Y | Yaw | A 候选 Robot | B 候选 Robot |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | +X | 4.723101 | -0.546117 | 3.141593 | r2 | r0 |
| 1 | -X | -4.741851 | 0.094040 | 0.000000 | — | r1 |
| 2 | +Y | 1.911325 | 2.769674 | -1.570796 | r2 | r0,r2 |
| 3 | -Y | -1.090255 | -2.712123 | 1.570796 | — | r1 |
| 4 | +X | 4.792806 | -0.204169 | 3.141593 | r2 | r0 |
| 5 | -X | -4.839661 | -0.277936 | 0.000000 | — | r1 |
| 6 | +Y | -1.542918 | 2.640061 | -1.570796 | — | r2 |
| 7 | -Y | 1.158786 | -2.655759 | 1.570796 | r2 | r0 |
| 8 | +X | 4.825386 | -0.537728 | 3.141593 | r2 | r0 |
| 9 | -X | -4.723167 | -0.149186 | 0.000000 | — | r1 |
| 10 | +Y | -0.888259 | 2.632409 | -1.570796 | — | r2 |
| 11 | -Y | -1.892936 | -2.605675 | 1.570796 | — | r1 |
| 12 | +X | 4.632473 | -0.470964 | 3.141593 | r2 | r0 |
| 13 | -X | -4.692906 | -0.051374 | 0.000000 | — | r1 |
| 14 | +Y | -1.505848 | 2.697199 | -1.570796 | — | r2 |
| 15 | -Y | 0.202343 | -2.650568 | 1.570796 | r2 | r0 |
| 16 | +X | 4.749390 | -0.449193 | 3.141593 | r2 | r0 |
| 17 | -X | -4.742718 | -0.139145 | 0.000000 | — | r1 |
| 18 | +Y | -0.560324 | 2.683795 | -1.570796 | — | r2 |
| 19 | -Y | 0.413987 | -2.789068 | 1.570796 | r2 | r0 |
| 20 | +X | 4.660610 | -0.494261 | 3.141593 | r2 | r0 |
| 21 | -X | -4.663058 | -0.068655 | 0.000000 | — | r1 |
| 22 | +Y | 0.254516 | 2.648855 | -1.570796 | — | r2 |
| 23 | -Y | -0.540245 | -2.613758 | 1.570796 | — | — |
| 24 | +X | 4.782673 | -0.417653 | 3.141593 | r2 | r0 |
| 25 | -X | -4.750104 | 0.076972 | 0.000000 | — | r1 |
| 26 | +Y | 0.984650 | 2.750198 | -1.570796 | — | r2 |
| 27 | -Y | 0.368154 | -2.836931 | 1.570796 | r2 | r0 |
| 28 | +X | 4.822094 | -0.315465 | 3.141593 | r2 | r0 |
| 29 | -X | -4.643738 | -0.038142 | 0.000000 | — | r1 |
| 30 | +Y | -0.865405 | 2.760604 | -1.570796 | — | r2 |
| 31 | -Y | 0.974634 | -2.786842 | 1.570796 | r2 | r0 |
| 32 | +X | 4.642205 | -0.475979 | 3.141593 | r2 | r0 |
| 33 | -X | -4.712200 | -0.036076 | 0.000000 | — | r1 |
| 34 | +Y | 0.319100 | 2.638753 | -1.570796 | — | r2 |
| 35 | -Y | 0.605096 | -2.779143 | 1.570796 | r2 | r0 |
| 36 | +X | 4.752103 | -0.365340 | 3.141593 | r2 | r0 |
| 37 | -X | -4.694606 | -0.183442 | 0.000000 | — | r1 |
| 38 | +Y | -1.579620 | 2.725929 | -1.570796 | — | r2 |
| 39 | -Y | -1.863993 | -2.793673 | 1.570796 | — | r1 |
| 40 | +X | 4.637957 | -0.433001 | 3.141593 | r2 | r0 |
| 41 | -X | -4.813160 | -0.101446 | 0.000000 | — | r1 |
| 42 | +Y | 0.966440 | 2.753986 | -1.570796 | — | r2 |
| 43 | -Y | -0.135927 | -2.715204 | 1.570796 | — | — |
| 44 | +X | 4.774758 | -0.524861 | 3.141593 | r2 | r0 |
| 45 | -X | -4.747401 | -0.033105 | 0.000000 | — | r1 |
| 46 | +Y | -0.653627 | 2.744430 | -1.570796 | — | r2 |
| 47 | -Y | -0.928229 | -2.610191 | 1.570796 | — | r1 |
| 48 | +X | 4.663237 | -0.419971 | 3.141593 | r2 | r0 |
| 49 | -X | -4.711648 | -0.199593 | 0.000000 | — | r1 |

## 12. 移动成本比较及负载倾向

本表为 **GEOMETRIC ESTIMATE**：每个 Pair 的 `||station_xy−initial_xy||`，不是实际导航路径或 episode 总路程。全任务 nearest-start 和将每项任务独立从起点出发，既未计入任务间转场，也未考虑并发/等待；只能比较布局。不得把两套覆盖不同任务子集的 candidate-only 总和直接排名。

原 MRTA cost 仍是 copied actual Scanner WORLD Euclidean distance；本轮没有替换它。JSON 另外存放以 q=0 初始 FK 求得的 `nominal_existing_scanner_distance_cost_m`，标明 nominal，不能冒充 same-boundary 实测值。

| 指标 | A | B |
| --- | --- | --- |
| 全50项 nearest-start 距离和 m | 105.933712 | 69.462846 |
| 该启发式分配数 r0/r1/r2 | [23, 14, 13] | [19, 19, 12] |
| 仅有候选任务的 nearest-start 和 m | 33.917077 | 59.277379 |
| 仅候选启发式分配数 | [0, 0, 20] | [19, 17, 12] |
| 首路线基座–OBJ 粗重叠 Pair 数 | 130 | 97 |
| 首路线与其它初始基座粗重叠 Pair 数 | 77 | 75 |

| 方案/Robot | 全部50项距离 min m | median m | max m |
| --- | --- | --- | --- |
| A/r0 | 1.432830 | 4.708034 | 5.010026 |
| A/r1 | 1.443079 | 4.736288 | 5.239790 |
| A/r2 | 0.026018 | 5.566865 | 9.568549 |
| B/r0 | 0.026018 | 5.566865 | 9.568549 |
| B/r1 | 0.049396 | 5.148583 | 9.565038 |
| B/r2 | 0.297668 | 5.350293 | 6.033465 |

A 的已支持候选集中给 r2，不能当作平衡的三机器人研究实例。B 候选最近起点分配约为 19/17/12，−Y 由两端机器人承担，仍有区域负载集中；该静态数量不是完成配额或训练目标。候选仅体现首路线关系，不支持把整个 episode 预排成固定顺序。

## 13. 站位占用与并发资源风险

50 个静态 AGV 站位中，206/1225 个不同 task 组合的固定基座 AABB 交叠（与哪台机器人到达无关）。同一 task 的 station 对各机器人相同，不能双重占用。source enclosure overlap 仍非 contact proof；完整 task-pair 列表在 analysis.json。不同机器人即使取得不同任务，也可能落在互相重叠的同侧站位，需沿用现有 occupancy/transport 协调处理，而不是给任务另加失败条件。

原 runtime 规定 Completed/Idle 机器人保持最后的实际站位，lifecycle C 不代表空间腾空；continuation 的 `transport_q_hold` 来自前一任务实际 q，没有强制回零。故起点圆盘筛选不能用于后续所有路线，不能推定三条路线同时安全。尚未证明的内容包括：全链关节运动、机械臂跨物体、路线交叉时序、停驻机器人占据通道、Camera/渲染资源独立性。

## 14. 原运输合同的具体不兼容项（未修改）

这些是必须审阅的现有实现边界，不是本轮新增门控，也不自动说明物理不可行。

| 原合同诊断 | A 的150项 | B 的150项 |
| --- | --- | --- |
| 首/末 nominal AGV 坐标超过 \|xyz\|<4m | 102 | 126 |
| 起终点 yaw 相同（原 multi 转场拒绝） | 39 | 38 |
| 按原默认 .1m/s 编译公式估计超 first-route cap | 128 | 113 |

26 个 ±X 任务的本站位本身就在 |x|>4 m；B 的 r0/r1 起点也在该域之外。上表域计数为 nominal Carrier=AGV 的首末估计，原函数最终验证实际 Carrier float32 targets，不能冒充编译器已经运行。

原首路线 cap=3630、continuation cap=3413；dt=0.008333333767950535 s。估计 target_count=`max(900,ceil(max(900*dt,1.875*d/.1,1.875*|Δyaw|/.15)/dt))+3`，保留旧默认 .1 m/s 与 .15 rad/s。cap 只来自旧 M2 实例；本轮不扩预算、不加速、不修改 horizon。原同向 yaw witness 对同一侧任务尤为不适用，不应通过旋转原视点或伪造微小 yaw 来绕过。

因此即使某 Pair 归为 SUPPORTED_CANDIDATE，也不能直接交给当前冻结合同执行。接受设计后的最小实施要明确这些旧探针限制如何按真实 C2 域修订；不复制一套更复杂的例外守卫。本轮未进行该修订。

## 15. 推荐、证据等级与待确认决策

推荐 **B 作为下一阶段布局设计基线**，依据是初始 source 几何分离、49 个几何候选 / 48 任务覆盖、较低全任务首程欧氏估计和更分散的候选负载。A 的优点仅为保留两个旧起点、场景迁移少；新工件下的起点重叠风险与候选集中使其不适合作为默认实施方案。

证据等级：源文件实测坐标/哈希；原变换代数恢复；原 FK/source bounds；已知端部原 OBB 检查；必要链长上界；保守二维首路线近似。**不是 NATIVE_IK_VERIFIED，不是 complete_allowed_set，更不是 ALL_50_TASKS_REACHABLE。**

需 GPT/研究者审阅的具体决策：

1. 是否接受历史 placement、建议 Prim、T_WF=I 与已允许的 T_VC=I。
2. 是否选择 B 的实际三起点，并接受 §8 对既有 20 mm 工程 reserve 的设计复用；全部站位仍未验证。
3. 是否接受把 49 Pair 只作为待验证提案，保留 101 UNDETERMINED；尤其 t23、t43 不自动失败，不要求全部任务可达。
4. 是否授权下一阶段调整旧路线坐标域、同朝向条件与实例预算的适用范围；保持原速度/控制器/Camera，不以扩大硬门槛掩盖域不匹配。
5. 物理 OBJ collider 表示、并发空间占用与最小 Native 检验选点，需要在实施授权中明确。本报告不自动花费 Native 预算。

## 16. 接受后预计涉及的 Native 模块（本轮均未修改）

Shared Task Scenario：原 immutable taskset identity 与显式场景注册，三初始姿态、候选站位来源；仍需决定最终允许 Pair 的证据语义。Scene Builder/Fixture：三独立 namespace、实际 yaw、工件导入与 collider；旧 author_mounted_scene 的 range(2) 和 paths/robot_id 限制需按场景规模处理。TeamNative/Robot Native Context：原 exactly-two children、peer 映射、同边界收据、真实 body/Carrier 绑定扩展至三机。Camera Team：复用三份相同实际 mount、独立 Camera/render product/capture identity，不改安装参数。

Station/Transport：针对本报告数值审阅旧域和预算，仍沿用原控制器和路径形式；不能从几何候选直接制造允许 mask。Bridge/ExecutionAdapter/Collector：连接已存在的 M3/N50 CPU 接口与三个真实 Native slot，保持 authority、reward 和 horizon 语义；本报告不扩大到 C3。三机器人实际 readback、Camera 挂载、工件 world bounds、代表目标 IK/碰撞与真实反馈仍需未来授权下确认。

## 17. CPU 产物、验证与下一步最小建议

[只读分析脚本](../../../../../../../../logs/scan_assignment/20261116_s3_c2_layout_design/analyze_layout.py)；[统计与 source 几何证据](../../../../../../../../logs/scan_assignment/20261116_s3_c2_layout_design/analysis.json)；[50项完整原始/成像/执行目标和 station](../../../../../../../../logs/scan_assignment/20261116_s3_c2_layout_design/task_targets_and_stations.json)；[300行提案 Pair JSON](../../../../../../../../logs/scan_assignment/20261116_s3_c2_layout_design/proposed_pair_set.json)；[紧凑 Pair CSV](../../../../../../../../logs/scan_assignment/20261116_s3_c2_layout_design/pairs.csv)；[CPU 输出](../../../../../../../../logs/scan_assignment/20261116_s3_c2_layout_design/cpu_analysis.log)。这些轻量诊断文件位于既有 ignored logs，未接入生产，也不会随普通 Git clone 自动出现；本报告内已保留所有 50 项站位和两布局候选 robot 列表。

运行：`& D:\miniconda3\Scripts\conda.exe run -p C:\isaacenvs\isaac45_harl python -B logs/scan_assignment/20261116_s3_c2_layout_design/analyze_layout.py`。全50变换恢复、两套150项计数、已知端部 OBB 分离和输出一致性做定向断言；无生产代码改动，不重跑无关回归/旧 Native。

![两套布局CPU俯视图](../../../../../../../../logs/scan_assignment/20261116_s3_c2_layout_design/layout_top_view.png)

最小后续顺序：先审阅本报告数值并选择布局/站位假设；获实施授权后再完成真实 Stage/三 Native slot/Camera 和注册接线，并针对已识别旧域问题作有依据的局部调整；在明确允许 Pair 来源及物理映射后，才考虑使用保留的单次 C2 Native 预算做代表性闭环。无需强制完成全部 50 项，不新增 NO_CLAIM 上限、强制回零、IK/成像硬阈值、Reward 惩罚或新的物理停止条件。

**到此停止，等待 GPT 与用户审阅。没有实施推荐布局，没有启动 Native，没有进入 C3，没有 Git 提交。**

