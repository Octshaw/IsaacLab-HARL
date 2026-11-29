# M2-B-R3-R3 · Headless RGB-D 与三维点云采集

2026-11-25，Windows，Headless/D3D12，`main`，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`。使用含此前 M2-B 工作的工作树。**标准场景取得了三份可独立核验的仿真 RGB-D 和 WORLD 点云，其中一份来自同产品 OFF→ON 后的新帧。原三机 r1/t13 取得稳定保持及专属产品新帧，但没有取得可交付的 RGB-D。** 新合同的业务交付单独以 CPU 合成相机端口验证。此前 GUI 的 RGBA 和正常 OFF 仍有各自的历史证据。[R3-R2](M3_N50_M2_B_R3_R2_HEADLESS_RGB_OUTPUT_RECOVERY_REPORT.md) · [R3-R1](../20261124/M3_N50_M2_B_R3_R1_ISOLATED_CAMERA_CONTINUATION_AND_ACQUISITION_CONTRACT_SIMPLIFICATION_REPORT.md) · [R2 初态来源](../20261124/M3_N50_M2_B_R2_HANDOFF_BUDGET_EVIDENCE_COMPACTION_AND_NATIVE_RETEST_REPORT.md) · [多任务 CPU 基线](M3_N50_MULTI_TASK_EXECUTION_CPU_PREPARATION_REPORT.md)

## 判定及可打开的数据

| 判定 | 本轮范围和依据 |
|---|---|
| HEADLESS_RGB_VERIFIED | 标准 A1、A2。256×256×4 uint8，PNG 解码后与持有的 RGBA 摘要相符。 |
| HEADLESS_DEPTH_VERIFIED | 标准 A1、A2。float32 光轴深度，单位 m，保留无效背景。 |
| POINT_CLOUD_GEOMETRY_VERIFIED | 标准 A1、A2。三份 binary PLY 各 30,276 个 WORLD XYZ，已复算立方体顶面及重投影。 |
| RGBD_FRAME_ASSOCIATION_VERIFIED | 标准 A1 frame 18，A2 frames 18、23。同 Camera、同产品、同一次 SDK 数据更新；PLY 由该份 Depth 生成。验证范围为 RGB-D 同帧及 XYZ 几何。 |
| ISOLATED_HEADLESS_SCAN_ACQUISITION_VERIFIED | 未取得。I1 的 RGBA getter 返回空，轴向深度值 UNKNOWN；I2 在 PLAY 前终止。三机没有业务扫描包。 |
| SCAN_PACKET_INTEGRATION_CPU_VERIFIED | 合成相机、原生产请求和交付消费者。无效深度无法取得新版扫描资格；有效包完成一次交付、奖励和退役。 |
| ACCEPTED_WINDOW_OFF_NATIVE_VERIFIED | 本轮三机 Headless RGB-D 未到达业务 OFF。A1/A2 观察到的是 Hydra 产品关闭和 Camera pause。此前 GUI RGB-only 的正常业务 OFF 见 R3-R1。 |

三份原始数据均在本机忽略目录 `logs/scan_assignment/20261125_m3n50_r3_r3_rgbd`。PNG 保留 alpha，NPY 保留 float32 原值，PLY 为 little-endian float32 XYZ。Metadata 保存 K、位姿、来源、生成方法和三份数组的 SHA-256。以下链接直接指向文件。

| 场景与帧 | RGBA | 原始 Depth | WORLD XYZ | 参数与核验 |
|---|---|---|---|---|
| A2 重开，23 | [PNG](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/rebind_on/capture.png) | [NPY](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/rebind_on/depth.npy) | [PLY](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/rebind_on/pointcloud_world.ply) | [Metadata](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/rebind_on/capture_metadata.json) · [独立复算](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/rebind_on/scan_independent_review.json) |
| A2 连续，18 | [PNG](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/continuous/capture.png) | [NPY](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/continuous/depth.npy) | [PLY](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/continuous/pointcloud_world.ply) | [Metadata](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/continuous/capture_metadata.json) · [独立复算](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/continuous/scan_independent_review.json) |
| A1 连续，18 | [PNG](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A1/continuous/capture.png) | [NPY](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A1/continuous/depth.npy) | [PLY](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A1/continuous/pointcloud_world.ply) | [Metadata](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A1/continuous/capture_metadata.json) · [独立复算](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A1/continuous/scan_independent_review.json) |

## 本机 SDK 和采集路径

安装环境为 Isaac Sim 4.5.0、Isaac Lab 0.36.23、Camera 0.2.9、Replicator 1.11.35、SyntheticData 0.6.10。标准实验使用安装版 `World.reset()` / `World.step(render=True)`、Camera 与 VisualCuboid，场景和生命周期对照由本轮脚本搭建。相机是仿真渲染的针孔相机。两组实验都使用 `isaaclab.python.headless.rendering.kit`，窗口与 active viewport 关闭，offscreen 开启。系统报告 RTX 4060 Ti 和 D3D12。[A1 入口](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/repro/standard.py) · [A2 入口](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/repro/standard_rebind.py) · [A2 实际启动记录](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/console.txt)

| 本机查到的接口 | 实际语义及取舍 |
|---|---|
| `Camera.get_rgb()`、`get_rgba()`、`get_depth()` | 4.5 Camera 读取当前 frame，`get_depth` 取 `distance_to_image_plane`。采集入口在同一专属产品的 SDK 回调后对整帧取副本。 |
| `add_distance_to_image_plane_to_frame(init_params=None)`、`add_distance_to_camera_to_frame(init_params=None)` | 前者给光轴 Z（m），后者是到相机的径向距离。本轮使用前者，保留原无效值，只将有限、正、在当前裁剪范围内的样本送入反投影。 |
| `get_pointcloud()`、`get_world_points_from_image_coords(points_2d, depth)` | 本机 `get_pointcloud` 的 docstring 写 camera frame，但实现创建整数像素网格、再次读取 depth，直接调用后者，结果实际在 WORLD。主路径对已复制的同帧有效像素调用同一官方几何函数。无需语义标签，避免无穷背景及再次读缓存。 |
| `add_pointcloud_to_frame(include_unlabelled=False, init_params=None)` | 原生 annotator 默认有未标注对象筛选语义。工作件可无标签，故扫描使用上面的轴向深度路径。 |
| `get_intrinsics_matrix()`、`get_view_matrix_ros()`、`get_world_pose(camera_axes='ros')` | K 来源于当前针孔相机；后两项分别提供 WORLD→光学变换和已发布的 Camera WORLD 位姿。本机 Camera 没有 `get_camera_points_from_image_coords` 同名方法。 |
| 本地 Isaac Lab `create_pointcloud_from_depth(intrinsic_matrix, depth, keep_invalid=False, position=None, orientation=None, device=None)`、`unproject_depth(depth, intrinsics, is_ortho=True)` | 已有转换工具；本轮主路径直接复用 Camera 已有 WORLD 反投影。未新增点云库。 |

源码依据见 [安装版 Camera](C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/exts/isaacsim.sensors.camera/isaacsim/sensors/camera/camera.py)、[本地 Lab 相机工具](../../../../../../../../source/isaaclab/isaaclab/sensors/camera/utils.py) 和 [本地数学工具](../../../../../../../../source/isaaclab/isaaclab/utils/math.py)。论坛的轴向深度示例与本机实现方向相符。关于 Fabric Scene Delegate 的帖子使用较旧的软件组合；本轮 A1、A2、I1、I2 实读 `/app/useFabricSceneDelegate=false`，成功和失败都出现于此设置下。无需据此变更全局渲染配置。5.1 文档和 Lab main 仅作 API 方向与输出格式参考。[点云讨论](https://forums.developer.nvidia.com/t/how-to-get-pointcloud-of-cameras/286892) · [Fabric Scene Delegate 讨论](https://forums.developer.nvidia.com/t/replicator-empty-data-if-fabric-scene-delegate-enabled/294366) · [Isaac Sim 5.1 Camera API](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/py/source/extensions/isaacsim.sensors.camera/docs/index.html) · [Isaac Lab main 导出示例](https://github.com/isaac-sim/IsaacLab/blob/main/docs/source/how-to/save_camera_output.rst)

## 标准场景的 OFF→ON 对照与几何复算

A1、A2 的首帧均为 18。两次均先关同一 Hydra 产品、pause 原 Camera，运行 4 次带渲染的 World.step，读回 `updates_enabled=false`、`is_paused=true`、缓存 frame 仍为 18。A1 直接 resume 并开产品，在之后 40 次带渲染的 step 内未收到完整新包，出现 `SdRenderVarPtr missing valid input renderVar LdrColorSDhost` 和 `SdPostRenderVarToHost missing valid input renderVar DistanceToImagePlaneSD`。[A1 结果](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A1/standard.json) · [A1 日志](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A1/console.txt)

A2 唯一新增的恢复操作是在 ON 后将原 RGB 和 Depth annotator 从原产品 detach，再将相同对象 attach 回去。实际产品和两个 annotator 对象身份跨 OFF 保持一致，orderedVars 含 LdrColor、LdrColorSD、DistanceToImagePlaneSD。重开后第一个显式 World.step 即得到 23。ReferenceTime 和产品 SWH 均为 23，产品源时间为 23/30 s，SDK 仿真时间 0.150000008 s。首帧的对应值为 18、18/30 s、约 0.06666667 s。两种时钟分别保留。A2 没有继续尝试其他配置。这个差异在标准场景足以恢复一次采集；首次产品即关闭、无历史成功帧的三机 I1 结果见下节。[A2 结果和对象身份](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/standard.json) · [重开帧元数据](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/rebind_on/capture_metadata.json)

安装版 Camera 先过滤产品，再同步执行该产品 SDG，取 ReferenceTime 帧号和对应 sim time，在同次更新内依次读取 rgba 和每个已附加 annotator。保存时以该产品 NEW_FRAME 的 SWH 与 Camera frame 对齐，要求超过 ON 基线，然后复制原始数组。Depth annotator 没有另外报告独立帧号。该关联依赖实际图执行、事件过滤、同次 getter 和独立复制。标准夹具中 request 是局部采样标签，标准样本没有三机业务身份。彩色点云的逐像素纹理配准未单独标定，因此导出 WORLD XYZ。

相机位于 WORLD (0,0,4) m，观察中心在原点、边长 1 m 的静态立方体；首个可见表面高度应为 0.5 m，中心光轴深度应为 3.5 m。stage 为 1 m/unit，K 的 fx=fy=610.832764 px、cx=cy=128，裁剪范围 [1, 10⁶] m。整数 (u,v) 与 SDK 的行优先网格一致；ROS 光学 +X 向右、+Y 向下、+Z 向前。当前 Camera 的 +Z 光轴沿 WORLD −Z，光学右、下分别约沿 WORLD −Y、−X。USD 相机为 −Z 向前、+Y 向上；保存的 4×4 矩阵对列向量做 Camera ROS→WORLD。[完整 K 与外参](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/rebind_on/capture_metadata.json)

离线重新打开全部三套 PNG/NPY/PLY 并核对数组摘要。每帧共 65,536 像素，有效 30,276、无效 35,260；有效 Z 范围 [3.499999762, 3.500000238] m。WORLD 包围盒从 (−0.492770, −0.492770, 0.49999976) 到 (0.498500, 0.498500, 0.50000024) m。独立针孔公式与 PLY 最大差 2.694×10⁻⁸ m，全部有效点投回原像素的最大分量误差 3.612×10⁻⁶ px，内部顶面与已知平面最大差 2.385×10⁻⁷ m。这些数字用于验证轴向深度、单位、变换方向与文件一致性；其精度范围限于该静态简单几何。[独立复算脚本](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/repro/review_scan.py) · [复算结果](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/rebind_on/scan_independent_review.json)

立方体正面还有一个独立的横向尺度检查。按边长 1 m、距离 3.5 m 与 SDK 焦距计算，正面应宽 174.524 px。实际深度有效区域横纵各覆盖 174 个像素，索引均为 41–214；35,260 个背景样本在 NPY 中均为正无穷。SDK 使用的整数索引和主点 128 已随包保存。这里的重投影误差衡量数值往返，已知几何另行核对尺度，未作亚像素级光学校准。

## 原三机受控隔离与剩余阻断

I1 从 R2 Physics 9793、9792 已提交的 active target #8768 和相应 q、Carrier/root 重建 CONTROLLED_INITIAL_STATE。保持原 Layout-B、Actual M3/N50、原工作件、三台 mounted CR12、r1/t13、r1-only C1、r0/r2 baseline、W8、compact 几何及 640×480 挂载和光学。原 Scanner 目标和 PoseMonitor 重新测得 Physics 2–122 的 121 个样本，跨度 1.000000052 s；末端 0.003093 mm、0.000332°，终点最大 |dq| 0.005081 rad/s。随后 r1 Camera ON。没有恢复历史稳定凭据。[I1 准备](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/I1/attempt_01/preflight.json) · [独立原始前缀审阅](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/I1/independent_review.json)

I1 采用 A2 的 annotator 重绑。r1 专属 `/Render/OmniverseKit/HydraTextures/CR12_R1_Capture` 收到 51 个不同 NEW_FRAME，51 次 SDK 更新、51 次 RGBA getter、51 次无有效颜色；末次 shape [0]、float64。日志再次出现 LdrColorSDhost 缺输入。实读 drawable 同时列出 LdrColor、LdrColorSD、DistanceToImagePlaneSD；首个记录的 renderer frame=142、SWH=143，原产品事件与 SDK 对齐使用 SWH。实际投影 P00=1.732050774、P11=2.309401032，按 640×480 换算 fx/fy 约 554.256 px，与原 60° 水平视场的标称焦距一致。原裁剪范围 [0.01, 10] m。渲染端有资源名称和矩阵；I1 的采集拒绝发生在颜色校验，独立的深度原值未落盘，三机深度数值、点数及包均无可报告样本。[专属产品矩阵与回调记录](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/I1/attempt_01/camera_result.json) · [I1 日志](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/I1/attempt_01/console.txt) · [挂载与光学来源](../../../../../../../../scripts/environments/_cr12_camera_mount.py)

I1 的运行时首错为 Physics 173 的 `M2_HANDOFF_NOT_ESTABLISHED`，记录原 owner 等待内没有收到下一交接。它解释停止边界；相机窗口内另有直接可见的空 RGB 和 host RenderVar 警告。原三机中究竟是哪一段图执行或纹理转 host 导致空值，仍为 UNKNOWN。I1 没有接受 snapshot、业务 custody、正常 OFF 或第二次请求。[I1 独立结论](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/I1/independent_review.json)

I2 单独选择同一专属 Hydra drawable 的纹理读回候选。入口 traceback 显示在 `observer.apply_before_stage` 记录 Fabric 状态时，已 flush 的 `result.json.tmp` 替换 `result.json` 遇到 `PermissionError [WinError 5]`。封存结果里的通用关闭原因是 `Entry closing without a completed probe`。没有进入 PLAY、Camera 初始化或任何纹理复制；无法评价读回是否有效。修复限定为上述 JSON 原子替换在 Windows 5/32/33 错误上等待 20 ms 并重试同一已 fsync 文件一次，持续失败仍会抛出。已用 CPU 模拟拒绝及旧结果保留，真实占用方和 Native 修复效果未知。[I2 traceback、封存与时钟](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/I2/independent_review.json) · [原子写入](../../../../../../../../scripts/environments/_cr12_compact_closeout_io.py)

直接读回仅由显式 I2 配置启用。依据是本机 Kit viewport capture 对已选 AOV 资源使用的五参数回调接口，以及 hydra_texture 的 DRAWABLE_CHANGED/result_handle。代码从 r1 自有 texture 取 handle 当次描述、SWH、view、projection 与 rp_resource，仅在回调内复制 capsule，按 size/height 处理行跨度；匹配同一产品 NEW_FRAME、SDK ReferenceTime、请求代际和 ingress。优先采用同事件 SDK 轴向深度；纹理候选接受 RGBA8 颜色和 R32 浮点的 DistanceToImagePlaneSD。CPU 已检查行填充、异源事件、不同帧计数、代际和投影公式。真实字节关联、D3D12 行方向和在原三机工作件上的几何仍需 Native 核验。[纹理诊断实现](../../../../../../../../scripts/environments/_cr12_drawable_scan.py) · [安装版 Kit capture 实现](C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/extscache/omni.kit.widget.viewport-107.0.7+d02c707b/omni/kit/widget/viewport/capture.py)

独立复核还将 8 个实际 drawable 的 SWH 对齐到该产品的 SDK frame 和随后记录的 Physics 观测，再比较该边界的 Camera WORLD 读数。实际投影焦距与 SDK 焦距最大差 2.206×10⁻⁵ px。将 Hydra 行向量 view 转为 Camera ROS→WORLD、将 Camera world-style 读数换到同轴后，位置最大差 9.638×10⁻⁸ m，旋转矩阵分量最大差 9.475×10⁻⁸。该对照支持原三机稳定保持中的焦距和坐标方向；尚无同一工作件实际深度可核验。SDK 的整数像素主点为 (320,240)，直接纹理候选把 NDC 像素中心换算到整数索引，中心为 (319.5,239.5)，其图像行方向留待实际读回确认。[逐帧几何对照](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/I1/projection_review.json) · [复核脚本](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/repro/review_projection.py)

## 扫描合同、业务资格与 CPU 证据

`rgbd_pointcloud_v1` 是显式选择项。OwnedCameraCapture 只在当前采集窗口处理同帧 RGB-D；有有效深度才生成 WORLD XYZ。每个被接收的包携带 K、clip、单位、Camera ROS→WORLD、来源产品/帧/时间、身份与摘要。安装相机仍沿原 link₆→Scanner→Camera 外参取得位姿。挂载主路径使用同一相机、同一回调的 `get_world_pose(ros)` 将 SDK 默认 USD WORLD 解算修正到当前已发布的 Camera WORLD；CPU 用不同的两种位姿验证方向，三机实际点云尚无 Native 样本。读回时的位姿时间语义保留在包中。诊断 drawable 路径使用同一 handle 的实际行向量 view/projection，将 USD 眼坐标转为 ROS，按像素中心计算。[采集 owner](../../../../../../../../scripts/environments/_cr12_camera_capture.py) · [光轴深度与点云](../../../../../../../../scripts/environments/_cr12_rgbd_scan.py)

SingleViewRequest 在接受前核对包、readonly 数组和请求身份；接收及类型化 RawCaptureCustody 都持有独立 bytes，源数组复用后数据仍可访问。原产品 OFF 回读、停止接收、代际和迟到帧规则继续由 accepted_window_v1 执行。桥接使用原 receipt、Authority、Reward Ledger 和退役顺序。Journal 只传元数据与摘要。隔离入口在正常业务 OFF 后才归档扫描包，并单列导出成功或失败；自然业务旧 PNG 路径继续按原策略运行，新增 NPY/PLY 归档没有加入任务完成资格。隔离诊断支持单独保留可用的部分模态，I1 的历史文件只能按当次采集能力解释。[请求与 custody](../../../../../../../../scripts/environments/_cr12_single_view_capture.py) · [请求选择](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) · [类型化执行适配](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_execution_adapter.py) · [交付桥接](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [业务审阅](../../../../../../../../scripts/environments/_cr12_multi_robot_business_review.py) · [运行时绑定](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [隔离入口和归档](../../../../../../../../scripts/environments/run_cr12_isolated_camera.py)

CPU 用原 r1/t13 代表性链和生产消费者，通过合成端口先发全无穷 Depth，再发一个有效深度像素。前者无法取得 snapshot，后者取得 readonly 扫描包、正常 OFF 和一份精确交付，原 Authority 产生一次 Complete，团队奖励 +0.9996，Camera 和 adapter 各退役一次，下一 OPEN 的 t13 已屏蔽。旧 RGB-only、取消与 post-OFF、新包缺模态、无效深度、源缓冲复用、独立 PLY 数值及 reviewer 缺失 manifest 均分别检查。CPU 合成帧只用于验证合同和行为。[本轮测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_rgbd_scan.py)

在另一个生产双请求夹具中，旧来源在第二代请求被排除。两份 RGB-D 的 request、generation 和 WORLD 点云存储均独立，先后完成正常业务 OFF；改写第二份 receipt 的点云摘要时业务 reviewer 拒绝。模拟 OFF 后目标归档路径被文件占用，独立导出标记 FAILED，原请求仍为已取得数据且 SUCCEEDED_OFF。该双请求的相机端口为 CPU 合成。[双请求、篡改和归档失败测试结果](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/cpu_final/two_requests.xml)

四个定向测试文件覆盖扫描合同、原 Camera、accepted_window_v1 和最近邻奖励观察。含代表性生产链的一次回归为 56 passed、14 subtests passed（479.64 s）；加入双请求检查后，快速组为 56 passed、1 deselected、14 subtests passed。两组合计覆盖 **57 个不同测试和 14 个子测试**。代表性合成链最终 Physics 9795，816 个 D12，receipt 816 对应一条非零完成奖励；818 行奖励日志最后的 next_open 引用同一 receipt。该链最终为 acquired=true、custody_held=true、artifact_saved=false、SUCCEEDED_OFF。CPU 预检曾因 pytest 临时父目录缺失而无法创建夹具，创建证据目录后完成复跑。[CPU 合成链摘要](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/cpu_final/chain/chain.json) · [逐项 Reward Ledger](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/cpu_final/test_runs/test_rgbd_through_representati0/nearest_reward.jsonl) · [完整回归 JUnit](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/cpu_final/pytest.xml) · [含双请求的快速回归 JUnit](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/cpu_final/targeted.xml)

## Native 账本与停止位置

| App | 实际 Physics 证据 | owned-tree | 收口 |
|---|---|---:|---|
| A1 | reset 后显式 46 次 World.step(render=True)，其中 2 次首帧、4 次 OFF、40 次重开观察 | 24.437 s | 连续包已导出，重开超出本地采样窗口；调用 App.close，返回未观察。 |
| A2 | reset 后显式 7 次 World.step(render=True)，其中 2+4+1 | 21.437 s | 连续包及重开包已导出；调用 App.close，返回未观察。 |
| I1 | 原时钟 173 started/completed，1 init、172 measurement、0 pending | 220.890 s | simulation.stop 返回，STOPPED 与 source cleanup 已观察；device release 上下文不具备，physical stop 为 STOP_UNCONFIRMED，App.close 返回未观察。 |
| I2 | 原时钟 0 started/completed、0 pending | 24.532 s | simulation.stop 返回；STOPPED、source cleanup 和 App.close 返回未观察；无 Camera team 可 release，physical stop 为 STOP_UNCONFIRMED。 |

A1/A2 的计数只覆盖 reset 后脚本显式调用，不能换算成全部引擎内部 Physics。四次均低于 600 s，累计 **291.296 / 1800 s，4/4 fresh Apps**，owned process tree 均自然退出、exit=0、remaining 为空。进程退出码只证明进程收口。独立单遍审阅 I1 的 26,155 行 / 75,369,984 字节以及 I2 的 10 行 / 48,200 字节，核对封存摘要与 Physics。各个进程的资源资格按表中真实回读记录。[A1 owner](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A1/owner.json) · [A2 owner](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/A2/owner.json) · [I1 owner](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/I1/attempt_01/owner.json) · [I2 owner](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/I2/attempt_01/owner.json) · [I1 reviewer](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/repro/review_isolated.py) · [I2 reviewer](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r3_rgbd/repro/review_preplay.py)

三机首次隔离扫描仍是下一步。若另行授权，最小复测为一次相同 I2 受控初态，先核实已能越过 pre-PLAY，再分别记录专属产品的 SDK 深度与颜色纹理回调、SWH、方向和保存的原始字节。若取得同帧扫描包，再检验正常 OFF 与可打开的归档。本轮止于隔离及 CPU，未运行自然 r1/t13、完整 M3/N50 生命周期、第二次自然任务或训练。任务域及光学配置均沿用原值，未执行 Git 暂存、提交或推送。
