# M2-B-R5 · 扫描仪测量模型与视点几何一致性

2026-11-25。显式选择 `trackscan_sharp49_ideal_v1` 后，原 Layout-B 蒙皮上的独立固定相机在真实 Headless/D3D12 中交付了 307,200 个有效 WORLD 点，光轴深度 0.299727–0.330962 m。原 N50 的 50 个任务全部超出测量距离，继续保留作历史执行框架输入。此次参考相机请求的 task_id 为 `manual_reference`，CR12 业务到位与任务完成均无本轮凭据。[扫描文件目录](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/) · [全量 50 行盘点](M2_B_R5_N50_GEOMETRY.csv)

## 设备参数与选定的成像模型

| 层次 | 定义和用途 |
|---|---|
| manufacturer_specification | TrackScan-Sharp 49 基准距 300 mm，景深 400 mm，最大面幅 500 × 600 mm。最高精度 0.025 mm，最高分辨率 0.020 mm，最大扫描速率 2,600,000 次/s。后三项仅记录背景。 |
| simulation_assumption | 以虚拟光心为原点，以光轴 Z 作为测量距离。假定景深关于基准距对称，最大面幅落在远端，水平取 600 mm、垂直取 500 mm。厂家未给出这些对应关系、光学 FOV 或本机手眼标定。 |
| derived_simulation_parameter | 有效 Z 为闭区间 [0.100, 0.500] m。理想完整矩形对应水平 61.92751°、垂直 53.13010°。选定 640 × 480 方形像素，保留完整水平宽度，远端垂直取 450 mm，垂直 FOV 为 48.45549°。 |

水平角由 `2 atan(0.600/(2×0.500))` 得到。生产选项沿用了现有三机 product 的固定分辨率和业务审阅器的 RGBA、depth 固定形状。保守光学在远端比假定最大高度少 50 mm（10%）。名义 fx = fy = 533.33333 px。原配置和外参继续由原入口读取，新 profile 只显式选择投影和测量约束。[厂家规格表](https://www.3d-scantech.com.cn/product/trackscan-sharp-series-optical-3d-scanning-system/) · [版本化配置](../../../../../../../../scripts/environments/configs/trackscan_sharp49_ideal_v1.json) · [三机产品](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) · [业务审阅器](../../../../../../../../scripts/environments/_cr12_multi_robot_business_review.py)

原始 RGBA 和轴向 float32 Z 保留渲染裁剪 [0.01, 10] m 与可见遮挡。生成点云时先取有限、正值、在渲染裁剪内的像素，再取 0.100 ≤ Z ≤ 0.500。保留原像素行序，以同一帧的 view/projection 反投影，保存有效 WORLD XYZ。近、远排除数只在渲染有效像素内计数，其余计入 raw_invalid。没有有效点沿用原扫描包未就绪处理。模型没有按精度或速率换算像素、点云密度和时间。[选择与筛选](../../../../../../../../scripts/environments/_cr12_scanner_measurement.py) · [生成及归档](../../../../../../../../scripts/environments/_cr12_rgbd_scan.py) · [Native owner](../../../../../../../../scripts/environments/_cr12_camera_capture.py)

## N50 的来源、坐标与逐项结论

实际 CSV 为 `configs/viewpoints/component_mesh_jittered_n50.csv`，SHA-256 为 `f18ee898395e872037e93ff80659e6d480dc89b92460aee8da42bcbb7e2351eb`。生成记录使用原 OBJ、seed 7、proxy_surface_radial 与 proxy_side_balanced。生成器把采样位置投到代理盒侧面，再沿该面法向外移 0.8 ± 0.12 m 并回望盒面。代理盒中心 (0,0,1) m、半尺寸 (3,1,1) m，四侧 +X/−X/+Y/−Y 分别为 13/13/12/12 个任务。生成记录列出的 5 个示例位置与 CSV 全部一致。此距离的参照面解释了跨任务的系统性偏差。[冻结 CSV](../../../configs/viewpoints/component_mesh_jittered_n50.csv) · [生成配置](../../../configs/scenarios/generate_component_mesh_jittered_viewpoints.yaml) · [生成器](../../../../../../../../scripts/environments/generate_mesh_viewpoint_csv.py) · [生成收据](../../../../../../../../results/assignment_diagnostics/component_mesh_jittered_n50_generation.json)

CSV 声明扫描参考点的 WORLD 米制位姿、WXYZ 四元数、+X 前向、+Z 向上。Layout-B 把这个虚拟 look-at 参考点解释为所需 Camera WORLD 位姿。冻结注册中 T_WF = T_VC = I，故 T_WC = T_WF · T_FV · T_VC，物理 Scanner goal 为 T_WS = T_WC · inv(T_SC)。固定 T_SC 的平移是 (0, −0.29635580444, 0.2455) m，旋转是绕 Z −90°。Camera 的 ROS 光轴 +Z 对应 world-style 相机 +X，图像右方与下方分别对应相机 −Y、−Z。逐项读取原 loader 的 world_goal，并检查 T_WS · T_SC 与目标 Camera WORLD。50 个冻结 goal 的哈希均经 loader 校验。[注册与推导](../../../../../../../../scripts/environments/_cr12_scan_task_input.py) · [场景 loader](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py) · [相机挂载](../../../../../../../../scripts/environments/_cr12_camera_mount.py)

`aircraft_skin_with_frame.obj` 的 26,959 个顶点、60,664 个三角形经 mm→m 比例 0.001、单位旋转、平移 (−1.709499729155, −0.830778200625, −3.089815917970) m 后，以 WORLD 米制顶点写入 identity USD Xform。实际包围范围约为 (−1.800,−0.843,0) 至 (1.800,0.843,2.364966) m。已核证的输入、变换和历史实测深度均支持此放置；没有证据支持修正单位、重复 WORLD 变换、反转旋转或调整外参。[工件实现](../../../../../../../../scripts/environments/_cr12_layout_b_workpiece.py) · [冻结工件、注册及完整逐任务矩阵](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/geometry.json)

每个视点在新模型的像素中心范围取 9 × 7 条规则射线，并计算整张蒙皮顶点的最小光轴投影。三角形上的轴向坐标是顶点坐标的凸组合，因此只要此下界超过 0.5 m，即使增加采样也无法在该视点获得量程内蒙皮点。该几何判定只涉及工件，CPU 没有渲染其他物体的遮挡。[CPU 程序](../../../../../../../../scripts/environments/analyze_cr12_measurement_geometry.py) · [简表](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/n50_geometry.csv) · [含 WORLD/ROS 矩阵的可读 CSV](M2_B_R5_N50_GEOMETRY.csv)

| 几何事实 | 任务数 |
|---|---:|
| 有量程内蒙皮命中依据 | 0 |
| 全工件轴向下界超过 0.5 m | 50 |
| 中心射线未命中（与上一行重叠） | 6 |
| 整个采样网格均未命中 | 0 |
| 距离可行性未知 | 0 |

50 个下界为 0.841359–2.118345 m。3,150 条采样射线中有 1,443 条命中蒙皮，全部超量程。任务 1、4、5、24、40、41 的中心未命中，但各有离轴命中。现有证据支持“距离过远”；对这 6 个任务还记录中心指向落空，不单凭有限采样判定整幅方向错误。

## 原 r1/t13 数米深度的原因

t13 的 CSV 光心为 (−3.771590386,−0.225232572,1.493729619) m，朝 WORLD +X。它距代理盒的 x = −3 m 侧面 0.771590386 m。经注册得到的物理 Scanner goal 原点为 (−4.067946190,−0.225232572,1.248229619) m，朝向绕 Z +90°。T3 实测光心与设定相差 0.000004285 m。用实际光心及 ROS→WORLD 在原网格求最近点和首交点，得到以下三个不同的距离。[T3 曝光矩阵和实际投影](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/attempt_01/capture_metadata.json) · [数值及中心四像素逐项对照](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/geometry.json)

| t13 距离 | 结果 |
|---|---:|
| T3 全场渲染有效像素最小光轴 Z | 2.001591 m |
| T3 光心至工件最近三角面点的欧氏距离 | 2.013054 m |
| T3 实际中心光轴至首个工件交点的 Z | 2.729337 m |
| 冻结目标中心光轴至工件首交点的 Z | 2.729338 m |

最近点在 WORLD (−1.760001,−0.301999,1.493734) m。实际主点 (319.5,239.5) 位于四像素之间；四像素的原始 Z 分别为 2.711407、2.729281、2.711387、2.729261 m，各自射线与 OBJ 的差小于 0.000001 m。T3 原始 115,342 个渲染有效像素的范围为 2.001591–8.761170 m，套用新测量范围后为零个。新视场下 t13 网格 8/63 条射线命中蒙皮，旧投影下的原 R4 几何核验也保留在案。中心朝向确实命中；相机与物理 Scanner 的参考点差异已经计入。距离异常来自以代理面和旧工作距离设计视点。[旧原始深度](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/attempt_01/depth.npy) · [R4 历史报告](M3_N50_M2_B_R3_R4_HEADLESS_SCAN_READBACK_RECOVERY_REPORT.md)

## 原场景参考相机的 Native 验证

在原 Layout-B、原工件、三台 mounted CR12、原驱动与物理环境中单独建立固定相机。以 (0,−2,1.1) m 朝 WORLD +Y 的射线定位工件首交点，沿该轴后退 0.300 m，得到参考光心 (0,−0.5267840804,1.1) m。运行时重新读取 Camera WORLD 位姿，再从捕获帧的 view 独立核对。三台真实 mounted source 的接收时快照为 Physics 4，对应 journal 703/704/705。诊断从固定参考位姿开始；请求 arrival 为空，没有复用历史 PoseMonitor 或签发 CR12 任务凭据。[参考入口](../../../../../../../../scripts/environments/_cr12_measurement_reference.py) · [Native 参考相机收据](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/measurement_reference.json)

Windows D3D12、RTX 4060 Ti，驱动 610.60。产品 `/Render/OmniverseKit/HydraTextures/R5FixedReference` 的真实回调报告 640 × 480、RGBA8_UNORM 与 R32_SFLOAT，行跨度均为 2,560 B。8 次绑定前预热维持 Physics 1。正式窗口 generation 0、SWH 30、renderer frame 29；通知 source time 为 30/30，Camera rendering_time 为 0.0166666675 s，各自保留原时钟语义。深度源为同 drawable 的 DistanceToImagePlaneSD，沿用 D3D12 原行序。配置、Stage 属性、实际 product 和投影均已核对。[运行日志](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/console.txt) · [真实预热记录](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/initial_warmup.json) · [扫描元数据](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/capture_metadata.json)

USD composed 原始 focal/horizontal aperture/vertical aperture 分别为 30/36/27，双向 aperture offset 为 0，fStop 为 0，使用现有 RTX optics scale100 表示。SDK K 的主点为 (320,240)；实际 drawable 用整数像素中心表示，主点为 (319.5,239.5)，fx = fy = 533.33331214 px。实际 P00 = 1.6666666004，P11 = 2.2222221339。实际 FOV 为 61.92751507° × 48.45549234°，与选定值的差约 +0.00000201°、+0.00000170°。下表为对应 Z 平面在图像边界上的光学面幅，曲面可见点的 WORLD 包围盒另计。[逐帧 view/projection、K](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/capture_metadata.json) · [独立复算](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/independent_review.json)

| 光轴 Z | 选定面幅，宽 × 高 | 从真实投影复算，宽 × 高 |
|---:|---:|---:|
| 0.100 m | 0.120 × 0.090 m | 0.120000005 × 0.090000004 m |
| 0.300 m | 0.360 × 0.270 m | 0.360000014 × 0.270000011 m |
| 0.500 m | 0.600 × 0.450 m | 0.600000024 × 0.450000018 m |

## 数据交付与独立核验

| 可打开的实际文件 | 含义 |
|---|---|
| [capture.png](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/capture.png) | 640 × 480 原始 RGBA，保留 58 种实际颜色 |
| [depth.npy](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/depth.npy) | float32 原始光轴深度，单位 m |
| [pointcloud_world.ply](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/pointcloud_world.ply) | 307,200 个 binary_little_endian float32 WORLD XYZ |
| [capture_metadata.json](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/capture_metadata.json) | 原帧及代际、真实 view/projection、模型、范围计数、三组数组哈希 |
| [independent_review.json](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/independent_review.json) | 离线重开文件后的点云、面幅、方向与 195 条蒙皮参考射线 |
| [measurement_reference.json](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/measurement_reference.json) | 固定参考相机的 SDK/属性、真实读回、独立 custody、正常 OFF |

该帧全部 307,200 个像素落在有效范围，原始无效 0，近端排除 0，远端排除 0。测得 Z 为 0.299726695–0.330961972 m。首次请求复制出独立、只读的 RGBA/depth/XYZ 后，Physics 4 获得 SUCCEEDED_OFF：receiver_stopped、independent_observer_active、confirmed 均为 true，产品更新关闭。诊断用的完整 owner 在 measurement_reference.json；通用 native.json 的 owner_summary 沿用历史 r1 字段。生效的测量筛选在此帧没有触发排除，因此另用历史全远帧和含近、远、边界样本的定向 CPU 测试验证。

独立程序重新打开 PNG、NPY、PLY 和 metadata。三组数组哈希一致；每个 PLY 顶点按实际 view/projection 正投影，最大像素偏差 0.000103 px，恢复光轴 Z 的最大差 5.02 × 10⁻⁹ m。点云 WORLD 范围为 (−0.198267,−0.227057,0.957479) 至 (0.198267,−0.195822,1.246508) m。15 × 13 条像素射线全部命中实际工件三角面，原行序的绝对深度差中位数 1.75 × 10⁻⁸ m，最大 5.54 × 10⁻⁸ m；倒置行的中位差为 0.008765 m。这些误差描述同一仿真几何的数值一致性。点云全部来自实际可见深度，未混入 OBJ 点。[离线审阅程序](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/repro/review_export.py) · [逐射线数据](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/independent_review.json)

## 定向回归与资源账本

定向 CPU 最终 7 项通过，0 失败。覆盖版本加载、距离单位、方形像素、FOV、USD 光学、量程闭边界、近远排除、非有限值、无有效点、原模式兼容、独立点云及原读回至正常 OFF。较宽的一次 CPU 调用在历史代表性长链中提前停止，未计作通过。本轮没有开展自然运输、长程 A2 或训练。[定向测试机器结果](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/targeted.xml) · [测量模型测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_scanner_measurement.py) · [RGB-D 与 custody 测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_rgbd_scan.py)

| 项目 | M1 |
|---|---|
| 实验类型 | SCANNER_MEASUREMENT_MODEL_DIAGNOSTIC；首次正常 App |
| Physics | 4 pre / 4 post，pending 0；第 1 步初始化，第 4 步正常 OFF |
| owned-tree | 33.078 s；单次限额 600 s，累计限额 1,200 s |
| 预算使用 | 正常 1/2，工程备用 0/1；累计 33.078 s |
| 关闭 | simulation.stop 已返回，观察到 STOPPED；三个 mounted 产品与诊断产品均 release complete；进程退出 0，owned tree 余 0，无强杀 |
| 观测边界 | 原 physical_stop 收据为 STOP_UNCONFIRMED；App.close 已开始，返回值未观察到 |

Git 基线为 main，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，已有未提交工作，暂存区为空。原任务、历史结果和物理外参保留。本轮仅写入工作树、实验文件及文档。[冻结输入与哈希](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/preflight.json) · [监督账本](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/owner.json) · [停止与释放收据](../../../../../../../../logs/scan_assignment/20261125_m3n50_r5_measurement/M1/attempt_01/result.json)

## 分类与下一步

| 分类 | 本轮证据 |
|---|---|
| IDEAL_SCANNER_MEASUREMENT_MODEL_IMPLEMENTED | 已实现并显式选用 |
| SCANNER_PROJECTION_VERIFIED | 已核验实际 drawable 投影及三处面幅 |
| MEASUREMENT_DEPTH_FILTER_VERIFIED | 已核验闭区间、排除计数与实际导出 |
| N50_VIEWPOINT_GEOMETRY_AUDIT_COMPLETE | 已完成 50/50 |
| SCANNER_MEASUREMENT_MODEL_NATIVE_VERIFIED | 原场景独立固定参考位姿已验证 |
| ISOLATED_CR12_VALID_SCAN_VERIFIED | 尚无新模型下 CR12 任务有效扫描凭据 |

下一步由现有 CAD 覆盖规划或人工提供带版本、米制坐标系、光心/轴定义和实际工件工作距离的代表视点，再独立核对 station、FK/IK 和物理到位。原 N50 继续用于历史执行框架复现。M2-B-FINAL 等待新输入和审阅。
