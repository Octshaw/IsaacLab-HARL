# S3-C2-N11 — 终点几何证据与有限构型修正

日期：2026-11-19，Asia/Shanghai。状态：**r0 获得精细源几何支持的 CPU 候选，原生产几何判据仍待审阅；r1 保留明确干涉阻断。停止等待 GPT 审阅。**

## 1. 本轮结论

| 项目 | r0→t0 | r1→t1 |
|---|---|---|
| N10 原终点 | 三组原包围体未分离；源碰撞凸包均有满足原 margin 的分离平面 | 六组原包围体未分离；AGV–link_2、elevate–link_2 存在源碰撞三角面交叉 |
| 有限修正 | 同一 N10 执行站位，反向肩/肘及腕俯仰构型 | 反向构型、向车体前方弯臂并微调站位各一项 |
| 修正终点 | 原真实 goal、精确关节域、原终点几何检查通过 | 两项均满足位姿/关节要求，但几何失败，排除长控制递推 |
| 完整控制/位姿递推 | 9,155 步通过，原稳定及保持检查通过 | 本轮未运行 |
| 实际 CPU 轨迹几何 | 全部 9,155 个 actual 边界检查；原 OBB 在 4,325 个边界拒绝 link_4–link_6；源凸包对全段提供满足原 margin 的支持平面 | 无新长轨迹 |
| 可交付判断 | **精细分析支持，原生产判据尚需审阅**，不是生产全 PASS | 仍有源碰撞几何干涉，未得到合格执行候选 |

两机不能合并为总 PASS。r0 新构型的终点通过不代表原生产判据允许整个运动；后续逐步检查明确揭示了运动中的另一组包围体拒绝。r1 不是仅凭包围盒作不可行推断，本轮保存了可复算的三角面交叉坐标，但仍不作全局不可达或永久 Pair 禁用结论。

App=0、Native Physics/getter/Capture 新增=0、生产源码/配置/测试预期修改=0、训练/优化/checkpoint 操作=0、Git 写操作=0。未安装依赖、未切换渲染后端、未启动 GUI/headless App、未进入 C3。

## 2. 输入、身份与保留范围

项目根为 `E:\Project\IsaacLab_HARL`。本报告路径约定：

- `T` = `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator`。
- `ENV` = `scripts/environments`。
- `D11` = `logs/scan_assignment/20261119_s3_c2_n11_endpoint_geometry/repro`。
- `D10` = `logs/scan_assignment/20261119_s3_c2_n10_endpoint_domain/repro`。
- `D9` = `logs/scan_assignment/20261119_s3_c2_n9_reference_design/repro`。
- `G7` = `logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_n7_layout_b`。

依据适用 AGENTS、当前导航、[N10 报告](LIFECYCLE_MRTA_S3_C2_N10_ENDPOINT_FEASIBILITY_AND_JOINT_DOMAIN_REPORT.md)、[N9 报告](LIFECYCLE_MRTA_S3_C2_N9_REFERENCE_COMMAND_ENDPOINT_CPU_DESIGN_REPORT.md)和 [N8 报告](LIFECYCLE_MRTA_S3_C2_N8_ARM_POSITIONING_DIVERGENCE_OFFLINE_DIAGNOSIS_REPORT.md)。没有从零重查已经成立的全局坐标或控制归因。

开始及结束 HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`、branch=`main`、index=[]。开始已有 95 条工作树状态。D11/baseline.json 沿用 238 项冻结输入及历史保护清单，并纳入全部 D10 文件和主报告；旧文件不改。

固定升降六轴模型仍为 `T/assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf`，SHA256=`7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9`。原 N50 CSV、50 项 world goal、工件注册、Scanner/Camera/EE 安装关系、机器人绑定及初始三机 Layout-B 不变。

复用 D10/scene_and_budget.json 中字节偏移和逐行 SHA256，只定点读取 G7 原 authored geometry context、场景配置、初态、两项原路线。common.py 对读取行核对 hash；未全量解码 N7 raw、未重跑历史完整审阅、未复制完整日志。

所有候选均沿用 N10 原精确域、0.02 rad 余量和向内 float32 可表示边界：J1/J3–6 为 ±3.034299612045288 rad，J2 为 ±2.947099447250366 rad。没有增加 epsilon、裁剪最终命令或改变原限位。

## 3. 实际使用的几何表示与变换

### 3.1 四层表示分开记录

1. **visual OBJ**：仅用于追溯身份与区别，本轮碰撞计算和图使用 collision OBJ，未用可视网格“替代碰撞体通过”。
2. **URDF collision OBJ**：原始顶点单位经 `.001` 缩放到米，按 URDF collision origin 变换到所属刚体 link 系。固定升降/底座聚合依旧：elevate、base_link 归 AGV；Scanner 归 link_6。
3. **N7 Stage authored geometry**：已有记录为 10 个启用的 mesh collider，`approximation=convexHull`，contactOffset≈0.002000000095 m、restOffset=0。它描述 authoring 输入和原字段，不是 cooking 后形状顶点。
4. **原生产检查代理**：从 Stage mesh points 经 collider→rigid-body 变换取 body-local AABB，再由当前 body FK 转成 world OBB。先检查 world AABB，未分离时用原 15 轴 OBB 细化。该盒并不等于源 mesh 或其凸包。

本环境已有 NumPy/SciPy/trimesh/matplotlib；没有可直接导入的 pxr、fcl 或 rtree，未安装它们。使用已有 N7 authored 记录和源 OBJ 完成分析；**实际 PhysX cooked convex hull、量化/简化参数及运行接触未取得**。这不阻断离线工作，但不能宣称 Native 碰撞形状通过。

| 主要 source collision | OBJ 顶点/三角面 | trimesh 原文件属性 | 源 body bounds 与 N7 authored bounds 最大差 m |
|---|---:|---|---:|
| agv_collision | 234 / 464 | watertight、convex | 5.6403e−8 |
| link_2_collision | 2656 / 4000 | 原索引拓扑非 watertight、非 convex | 3.9844e−8 |
| link_3_collision | 1494 / 2000 | 原索引拓扑非 watertight、非 convex | 9.9096e−9 |
| scanner_collision | 451 / 898 | watertight、convex | 1.8676e−8 |

源文件以 `process=False` 读取，未合并/修复顶点拓扑来改变历史几何；“非 watertight”不自动解释为物理开孔。完整 visual/collision 路径、SHA256、面数、变换、authored point count/hash 保存于 geometry_diagnosis.json/identities。新增涉及的 elevate、link_4、link_6 身份在 evidence_checks.json。

### 3.2 局部变换核对

主要链为：`v_world = T_WBody(q,base) × T_BodyMesh × (.001 × v_OBJ)`。

- AGV、link_2、link_3 的 collision origin 为零。
- Scanner 的 collision origin 为 Rz(+135°)，无平移，所属 body 为 link_6；只应用一次，未再叠加 Camera 安装变换。
- elevate collision origin z=.314 m，属于 AGV；base_link origin `[.105,0,1.062] m` 同属 AGV。
- body world pose 使用原 URDF 六关节 FK；基座明确取 AGV link pose，保留 N10 的实际微小倾角和高度假设。

源 bounds 和 authored bounds 的小差异与 importer/float32 表示相容；本轮核对未发现米/毫米、重复缩放、Scanner 重复安装变换或 body 绑定错误。**bounds 接近不证明每个 authored 顶点或 cooked hull 完全相同**，报告不作该推断。已有 N8 微米级 FK 依据继续沿用。

### 3.3 原 margin 和例外

原 profile 保持 `cr12_task_station_lifecycle_m2n4_integrated_demo_v1`；同 body、相邻 body 的既有例外保持，没有新增忽略对。

原细化将每个 OBB 加上 WORLD 轴向立方体 `[-.002,.002]^3`。对单位方向 n，两物体合计支持项为 `0.004×||n||_1`；原 gap tolerance 为 1e−6 m。本轮精细支持平面沿用**同一个 WORLD cube 支持项及原 tolerance**，没有偷换为“欧氏距离≥4 mm”。负 OBB gap 是该代理/方向集未分离，不是实际穿透深度。

## 4. N10 两项终点的完整失败对与精细证据

对 N10 q1 和 N10 CPU 最终 actual q 均执行原终点检查，再枚举所有非相邻部件对，未只读取首个异常。精细分析使用源 collision 顶点凸包和三角面：

- 分离：用现有 SciPy 凸优化获得候选单位方向，再直接在**全部源顶点**上计算 min/max 投影并扣原 cube margin。通过来自可独立复算的支持不等式，不来自 optimizer success。
- 干涉：保存严格位于三角面内部的横穿边/三角面交点、顶点索引、重心坐标；另用两源凸包半空间的公共内接球作辅助证据。未将凸包交叠单独当作非凸源网格相交证明。
- 没找到三角面交叉本身不证明分离；若有正支持 gap，则源凸包以及包含于其内的三角面分离。coplanar/包含情形不靠“无交叉”宣告通过。

### r0：原终点主要是保守包围体拒绝

| N10 q1 原未分离对 | 精细支持 gap，已扣原 margin |
|---|---:|
| link_3–Scanner | +0.034362377 m |
| link_4–link_6 | +0.015846391 m |
| link_4–Scanner | +0.009439292 m |

最终 actual q 得到相同分类，分别约 +.034362263、+.015846395、+.009439230 m；未找到对应源三角面交叉。分离依据是正支持 gap，不是图像或“没有找到交点”。原 OBB 拒绝结果完整保留，精细分析不能追溯改写 N10 的生产判据失败。

![r0 原终点与反向肘构型，真实源碰撞三角面与原包围盒](N11_r0_endpoint_geometry.png)

图为实际 collision OBJ 经过本轮已核对变换的离线绘图；实色为源碰撞三角面，虚线为 N7 authored bounds 定义的 OBB。世界轴不变，坐标原点平移到 N10 AGV，单位米。图用于解释，不单独证明分离。

### r1：两组源碰撞面有干涉证据

N10 q1 和最终 actual q 都有六组未分离对：AGV–link_2、elevate–link_2、base_link–link_2、link_3–Scanner、link_4–link_6、link_4–Scanner。

前两组找到源 collision 三角面横穿交点，且源凸包交叠。后四组的源凸包支持 gap 分别约 +.038866628、+.039146921、+.016085369、+.012321716 m，支持原 margin 下分离。因此不能把 r1 所有拒绝都归因于保守 OBB，也不能因为其中四组可分离就宣称终点通过。

共 8 个历史/新候选交叉见证在 verify_evidence.py 中重建，边插值与三角面重心插值差小于 1e−10 m，且参数在面/边内部。这里证明的是**源 collision 表面几何相交**，不是 Native contact、接触力或 cooked penetration depth。

![r1 原终点与向前弯臂候选，红叉为源三角面交叉](N11_r1_endpoint_geometry.png)

两图使用相同尺度作前后比较；r1 新候选的红叉仍存在，体现局部修正未排除干涉。

## 5. 有限构型与站位修正

本轮只新增 **3 次定向终点求解**：r0 一项，r1 两项；分别 2、3、3 次函数评估。没有随机 seed 批次、全域网格站位搜索或全部 N50/150 Pair 资格判定。

原 q4≈0、β=3.0 没有被当作研究限制。第一类候选基于原链的对称分支：反转肩/肘弯曲与腕俯仰，重算 q1、q6 保持完整 EE/Scanner world goal；这会改变靠近工件的连杆方向，又不移动已审阅的 N10 执行站位。采用该分支是本轮候选选择，不排除未来其他构型。

| 候选 | 变化依据 | 原位姿/精确域 | 原终点几何 | 处置 |
|---|---|---|---|---|
| r0 reflected_elbow_same_N10_station | 翻转弯臂方向，远离原 link_3–Scanner 盒重叠 | 通过 | 通过，其他相关对也检查 | 保留，运行完整 CPU |
| r1 reflected_elbow_same_N10_station | 检查 AGV/lift 干涉是否随弯臂分支解除 | 通过 | 失败，AGV–link_2、AGV–link_3 等 | 排除长递推 |
| r1 forward_shoulder_best_height_local_station | 朝车体 +X 弯臂，并增加前臂下探分量以减少肩部下垂；局部重算停车 XY | 通过 | 失败，AGV–link_2、elevate–link_2 仍相交 | 排除长递推，停止搜索 |

### r0 保留候选

执行站位仍是 N10 的 `[5.006507128119, -.640877900775, .053, π]`（AGV 名义 xyzyaw）；CPU 基座 z=.052999496460 m 和原微小倾角不变。相对原 N7 实际停车位仍是 XY `[+.283405512213, -.094761667903] m`，本轮无新增站位偏移。

```text
q1 = [2.640895078577, -1.489576673394, -1.510423521057,
      .000000674153, 3.000000150885, 2.856892767071] rad
```

最终 float32 q1 的真实 goal 误差为 5.8230e−8 m、1.1532e−7 rad，满足原 2 mm/.25°。原 `_check_geometry`、工件盒和全部终点非相邻部件对通过；没有以首个失败对消失替代全终点核对。

### r1 两项排除候选

反向构型 q1–6 约为 `[2.589932356,-2.298718743,-.701283091,.000006679,3.000001990,2.907861132]`；float32 后 goal 误差 7.7585e−8 m / 1.9013e−7 rad。原未分离对共四组，源几何见证至少包括 AGV–link_2 和 AGV–link_3，故不继续控制递推。

向前弯臂候选使 q1≈0、q2≈2.294879298、q3≈.737418442、q5≈−3.032298366 rad。β 选择在精确域内部；额外 .002 rad 只用于该 seed 的数值内移，不是新执行余量。平面站位相对 N10 为 `[-.001490819694,-.059558063668] m`，新 XY=`[-4.850113270170,.070181088456] m`，高度/yaw 不变。float32 终点误差 1.2603e−7 m / 9.0026e−8 rad。

该变化仍出现 AGV–link_2 源交点 `[-4.498676831,.324208076,1.204475383] m` 和 elevate–link_2 源交点 `[-4.545115529,.224893306,1.239500027] m`。因此低目标下当前两类弯臂方案仍有具体干涉；没有证据支持继续用同类微小调整无限搜索。此结论不证明所有构型或所有站位无解。

## 6. r0 完整控制、稳定与实际轨迹几何

### 6.1 原型和数值结果

原样导入 D9/prototype_n9.py，采用 N10 精确域及“名义参考增量＋上一参考 DLS 反馈”，由最终量化位置差分生成速度。没有控制器竞争、增益搜索或任意延长窗口。

基座使用候选；原 actual q0/dq0、controller previous/initial_q/generation/limits 和 goal 原样保留。initial actual−previous 最大约 .002119375265 rad，未人为对齐。新站位接管状态仍是 CPU 假设，非新运输后 Native 样本。

模型仍为 `q_next=q+.5*(q_cmd−q)`、`dq_next=(q_next−q)/DT`；每步用新 actual q 重算 FK/Jacobian/DLS。无真实双目标驱动、重力、力矩、接触模型。

| r0 量 | N11 实测 CPU 结果 |
|---|---:|
| 五次关节参考弧 | 8435 步 / 70.291666667 s |
| 平滑 goal 桥接 | 120 步 / 1 s |
| reference 结束 | 8555 步 / 71.291666667 s |
| 原 121 样本、1 s 稳定到位 | 8675 步 / 72.291666667 s |
| 完整定位窗口 | 9155 步 / 76.291666667 s |
| 最终真实 goal 误差 | 4.59054923e−7 m / 8.19494598e−7 rad |
| raw DLS 最大 | .00206836335 rad |
| 命令单步最大 | .000666379929 rad |
| 命令速度最大 | .07996559143 rad/s |
| actual 速度最大 | .12716251746 rad/s |
| command−actual 最大 | .002119375291 rad |
| 参考跟踪最大位置/角误差 | .002680705602 m / .004684232248 rad |
| 命令距原余量边界最小 | .034299116135 rad |

沿用 N9 名义峰速规划 `.15−2×.035−2^-22/DT` 与五次曲线 1.875 系数，根据新 q0/q1 重算时间，未固定沿用 N10 的 76.391667 s。原命令 .035/.00125/.15、actual .25 rad/s、关节余量、DIVERGENCE、NO_PROGRESS 与到位要求均未放宽。

reference 后有 601 个合格样本、跨度 5 s；首次 reached 后 check_arrived_hold 检查 481 个样本、跨度 4 s。稳定段最高速度 2.56948e−9 rad/s。此窗口包含 1 s 稳定观察，**不等于独立完成了 Camera fixed5s 采集**；Capture/Complete 没有执行。

### 6.2 全部 actual 边界的原几何检查

check_trajectory.py 对实际产生的 9155 行 trace，逐行取 actual q，调用原 `GeometryGuard.inspect`，检查全部非相邻碰撞对和原地面规则；没有用 q0/q1 插值轨迹冒充实际控制轨迹。全部输入有效，最低 arm enclosure world z≈.864892403 m。

**原几何判据仍拒绝 4325 个边界，均为 link_4_collision–link_6_collision。** 首次 step2184（18.2 s）、最后 step7554（62.95 s）；中间并非每步都失败，4325 是实际计数。最负 OBB gap≈−.008390479 m，发生在 step3167，不能解释为实际穿透深度。

这是原 endpoint 筛查通过后发现的运动中阻断，已明确保留；`prototype_results.complete=true` 仅表示控制/位姿层递推完成。原型 `guards_passed=True` 不构成生产几何全部通过的证据。

### 6.3 对拒绝区段的精细支持平面复核

以首次/最负/区段中点/最后拒绝步共四个代表姿态，用源 collision 凸包求支持方向，再将方向表示在 link_4 系。在**全部 9155 个新 actual 姿态**重新变换这些方向，对两源 mesh 的全部顶点计算投影支持值，并扣原 WORLD cube margin；不是将代表点的结果直接外推为全段通过。

全部 actual 边界都至少存在一个满足原 gap tolerance 的分离方向；最小剩余支持 gap=**.013703196772 m**，step3814。其余非相邻对已通过原 GeometryGuard。因而源碰撞几何层面的离散边界证据支持该候选；原生产 OBB 的 4325 条拒绝依然有效，不改写为 PASS。

该证据不依赖源 mesh watertight：分离全部顶点的平面同时分离其凸包与所有三角面。但 source hull 不等同于未读出的 PhysX cooked hull，也不证明两个离散控制边界之间的连续 swept volume。

### 6.4 完整场景条件的有限采样

在实际 trace 的 step1 起每 120 步及最终步，共 **78 个姿态**运行原 current geometry、工件 source-box 和三机 peer 检查。peer 分别采用两组已有假设：r1/r2 初始站位、原任务停车位，关节使用原运输姿态；两组都通过 peer 分离，78 点工件分离通过。自碰撞失败仍按上述事实记录，未被“peer通过”覆盖。

ARM_POSITIONING 的运输包络保持 ACTIVE_DIAGNOSTIC，未升级为硬门控。运输阶段另取原编译路线的 0/.5/1 点检查原运输包络、ground/self/carrier、工件和 peer，见第7节。没有全段工件/异步 peer 连续证明、没有检查全部命令中间 swept pose 或 Native 接触；r2 仅占据输入，机械臂请求未验证。

## 7. 原路线与条件预算

对 r0 保留站位和 r1 被排除的局部站位分别构建独立内存 LayoutBScenario，重新调用原 compile_trajectory；全任务 goal bytes 与三机初始布局核对相同，保留原 N7 B0/A0/M0。没有写回场景 JSON。

| 编译结果 | r0 保留候选 | r1 被排除的局部站位（仅运输影响） |
|---|---:|---:|
| AGV 平面位移 | .346677541 m | .197012592 m |
| 实际 target 数 / cap | 938 / 939 | 903 / 903 |
| yaw / 高度变化 | 无新增 | 无新增 |
| 原 8m 域、float32、速度/加速度、固定站位合同 | 通过 | 通过 |
| 0/.5/1 运输模型快照 | 原几何/工件/初始 peer 通过 | 同左，但不能消除机械臂终点干涉 |

原线速 .1 m/s、角速 .15 rad/s、线加速度 .1 m/s²、角加速度 .3 rad/s² 保持。r0 与 N10 站位相同，路线数值一致；新构型改变机械臂定位段，不改变运输初始布局。

r0 的有效条件算术：positioning=9155 步，normal request=9155+841=9996，completion-tail request=9155+852=10007；加 route cap939 和 observation120，共11066 intervals。

为展示聚合接口影响，**仅用 r1/r2 旧26s窗口作未验证占位**，得到：

| 条件量 | 数值 |
|---|---|
| route caps | `[939,903,5870]` |
| request tails | `[10007,3972,3972]` |
| 完整每机需求 | `[11066,4995,9962]` |
| H = 12×ceil(max/12) | 11076 |
| D12 Collector K | 923 |
| source limit / 三机 rows | 11080 / 33240 |
| Physics limit | 11084 |
| carrier total | 7712 |

**r1 没有合格终点，因此这不是已成立的 M3 可执行 Horizon。** r1 最终方案出现后仍须重算；r2 的旧预算也不表示通过。现有 joint caps `[19557]*3`、target-getter caps `[40145]*3` 充分覆盖此条件数量，未提高它们。watchdog、墙钟、关闭、Camera 和运动速度合同保持，CPU 时间不用于估算真实 App 时长。

## 8. 最小接入审阅建议与剩余阻断

### r0：可进入几何细化及候选接口的最小设计审阅

原 OBB 检查保障的是非相邻碰撞形状在原 margin 下可分离，不能因代理保守而直接删掉该独立需求。本轮支持的最小方向是在 OBB 无法分离时，使用身份绑定的 collision 顶点/凸包支持平面作下一层证据，继续扣相同 WORLD cube margin、保留原 tolerance；证明不了分离就保留拒绝。不增加忽略部件对，不将本次碰到的 link_4/link_6 写成永久豁免。

本轮只是针对性离线对照，未开发通用碰撞框架或接入生产。未来若获授权，需明确原 authored 输入与源几何的绑定/量化误差处理，统一 runtime、prediction 与独立审阅器的几何消费者，保留原检查结果与细化依据；不能仅改一处返回值。cooked 形状未知应作为证据边界，不能把源 hull 通过写成 Native contact 通过。

同时需要审阅 r0 新 q1、N10 候选执行站位、N9 名义增量/上一参考命令方案、重新派生时间和资源身份。上述仅为影响清单，不是实施授权。当前不能直接进入 Native。

### r1：仍需针对源干涉的有限几何方案

本轮两项替代方案均存在源 collision 交叉；原低目标高度、固定升降、完整目标姿态与现有构型共同导致的干涉尚未解除。下一步应围绕已保存的 AGV/lift–link_2/3 交点和可用构型/站位范围提出有根据的有限方案，而非延长控制窗口、修改目标、换 Camera 挂载或放宽碰撞 margin。未证明原目标全局不可达，不生成正式 mask 或 failed-pair。

两机都仍缺新站位实际运输后接管状态、真实双目标驱动/动力学、连续接触及 Capture/Complete 证据。本轮完成后停止，等待 GPT 审阅，不自动继续搜索、接入生产、启动 App 或进入 C3。

## 9. 复现、修改范围和保护核对

解释器 `C:\isaacenvs\isaac45_harl\python.exe`。项目根执行，顺序如下：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n11_endpoint_geometry/repro/diagnose.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n11_endpoint_geometry/repro/candidates.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n11_endpoint_geometry/repro/run_candidate.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n11_endpoint_geometry/repro/check_trajectory.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n11_endpoint_geometry/repro/refine_trajectory.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n11_endpoint_geometry/repro/route_budget.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n11_endpoint_geometry/repro/plot_geometry.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n11_endpoint_geometry/repro/verify_evidence.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n11_endpoint_geometry/repro/finalize_n11.py'
```

common.py 提供阻止 Native 模块的 CPU context 和定点证据加载。依赖本机 ignored logs 中 N9/N10 和 G7 raw 的必要行，fresh checkout 不自带全部输入。脚本仅写本轮结果/图/导航，不覆盖历史。首次诊断脚本的一处括号语法错误已在执行前修正，后续语法与结果核查通过；未修改环境或生产实现。

新增范围：本报告、两张局部图、D11 一次性脚本和紧凑 JSON/单份约1.9 MB trace。已有文件仅 TASK_PROGRESS、REPORT_INDEX 新增本轮入口，旧正文按字节 hash 保留。保留 N7/N8/N9/N10 必要历史、全部 D10 产物及 238 项冻结输入；HEAD/branch/index 不变，工作树95→98条仅多本报告和两图。脚本 AST、交叉见证/支持平面/trace 一致性、当前报告链接、`git diff --check` 与 cached check 通过。实际清单见 D11/preservation_check.json。

## 辅助证据对应

| 结论 | 文件（路径缩写见第2节） | 关键定位 | 证据限制 |
|---|---|---|---|
| 原源几何、authored 表示与所有终点失败对 | D11/geometry_diagnosis.json；diagnose.py；common.py | identities、rows/original/fine | 既有 Stage 记录，非新 cooked shape |
| 三项有限候选 | D11/candidates.json；candidates.py | name/reason/base/solution | r0终点通过；r1两项排除 |
| r0 完整控制/位姿 | D11/prototype_results.json；r0_preferred.npz；run_candidate.py | runs、trace/columns | 理想模型；不是 Native |
| 全实际边界原几何与78场景采样 | D11/trajectory_geometry.json；check_trajectory.py | failed_boundaries/self_failure_pairs/current_scene_samples | 原4325条拒绝保留，无连续 swept 证明 |
| wrist 对精细支持证据 | D11/trajectory_refinement.json；refine_trajectory.py | axes、minimum_support_margin_gap、actual_boundaries_checked | 源凸包，同margin，不等同cooked hull |
| 三角面交叉及支持平面复核 | D11/evidence_checks.json；verify_evidence.py | crossing_witnesses_reconstructed、additional_geometry_identities | 8个见证重建，非Native接触力 |
| 局部图 | 本目录 N11_r0_endpoint_geometry.png、N11_r1_endpoint_geometry.png | collision三角面/OBB/交叉点 | 绘图辅助解释，不作独立通过依据 |
| 原路线和条件资源 | D11/route_budget.json；route_budget.py | routes/samples/budget | r1/r2占位未验证，无可执行M3预算 |
| 原检查实现 | ENV/_cr12_collision_refinement.py、_cr12_runtime_support.py、_cr12_mounted_transfer_scene.py | pair_separation、GeometryGuard、_check_geometry | 只读，原margin/profile/例外保持 |
| 资产变换与authoring | ENV/_cr12_asset_math.py、prepare_cr12_fixed_asset.py；原固定升降URDF | geometry_body_bounds、inspect_usd_stage、convexHull | 原缩放/固定原点，未重建PhysX |
| 历史与工作区保护 | D11/baseline.json；finalize_n11.py；preservation_check.json | history/frozen/status/diff_checks | 无Git写操作、无历史改写 |
