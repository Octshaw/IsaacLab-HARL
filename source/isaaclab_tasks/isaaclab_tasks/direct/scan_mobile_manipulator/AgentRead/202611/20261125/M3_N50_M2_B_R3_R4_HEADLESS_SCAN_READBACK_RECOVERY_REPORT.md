# M2-B-R3-R4 · 原三机场景 Headless 扫描数据读回恢复

2026-11-25，Windows、D3D12。使用 `main` 的未提交工作树，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，保留前期开发成果。实验对象是 Layout-B 原飞机蒙皮和三台 mounted CR12。所有业务采样均以 r1/t13 受控隔离入口进行。标准立方体和原奖励链的 CPU 基线沿用上轮证据。[R3 扫描合同和基线](M3_N50_M2_B_R3_R3_HEADLESS_RGBD_AND_POINT_CLOUD_ACQUISITION_REPORT.md)

**原三机 Headless 隔离扫描通过。** T3 用 r1 专属 drawable 的同帧颜色与光轴深度生成 115,342 个 WORLD 点。请求独立持有数据，在 Physics 125 完成 accepted_window_v1 正常业务 OFF，并导出全部文件。标准 SDK 在本实验序列中的 RGB 和 Depth getter 仍为空。选定的显式扫描后端为 `owned_drawable_rgbd_v1`。

| T3 实际文件 | 内容 |
|---|---|
| [capture.png](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/attempt_01/capture.png) | 原始 640×480 RGBA |
| [depth.npy](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/attempt_01/depth.npy) · [深度预览](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/attempt_01/depth_preview.png) | float32 光轴深度，单位 m，保留无效值。预览中深灰为无效区域 |
| [pointcloud_world.ply](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/attempt_01/pointcloud_world.ply) | little-endian binary，115,342 个 float32 WORLD XYZ |
| [capture_metadata.json](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/attempt_01/capture_metadata.json) | K、Camera ROS→WORLD、来源、request/goal/capture、代际、三份数组摘要 |
| [独立文件核验](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/attempt_01/scan_independent_review.json) · [完整审阅](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/independent_review.json) | 文件解码、全量重投影、工件射线、请求身份和 OFF |

## T1 的启动异常

T1 使用原 I2 读回选择、已修复的原子 JSON 写入和新目录。Windows 5/32/33 错误的修复仍为对同一已 fsync 临时文件等待 20 ms、重试一次，定向 CPU 检查通过。T1 已写出 Fabric 干预后的记录和 Stage 打开请求返回；此前的文件替换异常未复现。随后在 Stage 更新中发生 0xC0000005，Windows 事件 1000 指向 `omni.graph.core.plugin.dll+0xB7C88`，PID 与 owner 记录相符。未进入 PLAY、Camera ON 或纹理读取。仅有三行未封存的 probe 前缀，无法取得正常停止、设备释放或 App.close 凭据。文件原占用方、DLL 异常的底层原因均未知。[Windows 事件](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T1/windows_event_1000.xml) · [T1 控制台](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T1/attempt_01/console.txt) · [未封存前缀的独立审阅](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T1/independent_review.json)

## T2 的预热与两条独立观测

T2 使用原 Headless rendering experience，随包扩展已加载 renderer capture。仅对 r1 先启用原 Render Product、恢复原 Camera，并在其上重绑原 RGB 与轴向 Depth annotator。8 次纯渲染更新前后时钟相同，Physics 均为 1。预热取得本产品 SWH 22–29，每帧 SDK ReferenceTime 与 SWH 对齐，RGB、Depth 均返回空数组。随后 pause、关闭产品并实读 OFF。此时业务请求数 0、snapshot 不存在。真实业务窗口在此之后单独建立。固定初态采用 R2 Physics 9793 的 q、Carrier/root 和前一 Physics 9792 已提交命令 #8768 的活动目标；原重力、碰撞、S0/I0、120 Hz、GPU Dynamics/Broadphase、TGS、NumPy、C1/W8、光学及外参沿用原配置。[预热逐帧结果](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T2/attempt_01/initial_warmup.json) · [冻结输入](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T2/attempt_01/preflight.json)

r1 的原 PoseMonitor 在 Physics 122 取得 121 个连续有效反馈，跨度 1.000000052 s。末次位置误差 0.003093 mm、角度误差 0.000332°。随后本产品有 51 个不同 NEW_FRAME 和 SDK 更新。RGB 与 Depth getter 各调用 51 次，末次均为 shape [0]、float64，未得到有效 SDK 图像或深度。T2 仅允许标准 SDK 数据进入业务；直接纹理回调作为独立观测保留。原窗口止于 Physics 173，运行时首错为 `M2_HANDOFF_NOT_ESTABLISHED`，当期 owner 尚未释放。无业务 snapshot、OFF 或 Complete。[T2 逐边界双模态记录](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T2/attempt_01/camera_result.json) · [T2 独立审阅](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T2/independent_review.json)

| T2 同一 drawable 的实读 | 颜色 LdrColor | 颜色 LdrColorSD | 光轴 DistanceToImagePlaneSD |
|---|---|---|---|
| 原生回调格式 | RGBA8_UNORM | RGBA8_UNORM | R32_SFLOAT |
| 尺寸 / 行跨度 | 640×480 / 2,560 B | 640×480 / 2,560 B | 640×480 / 2,560 B |
| 复制字节 | 1,228,800 | 1,228,800 | 1,228,800 |
| 离线原文件 | [RGBA PNG](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T2/attempt_01/diagnostic_LdrColor_swh151.png) | [RGBA PNG](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T2/attempt_01/diagnostic_LdrColorSD_swh151.png) | [原始 NPY](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T2/attempt_01/diagnostic_DistanceToImagePlaneSD_swh151.npy) |

三份回调来自 `/Render/OmniverseKit/HydraTextures/CR12_R1_Capture`，同一 handle、renderer frame 150、SWH 151、generation 0。独立产品事件给出源时间 151/30 s。每个 callback 在返回前复制 capsule 字节，核对实际格式、宽高和报告字节数，再按 stride 剥离可能的行填充。只保留数组和描述数字。两个颜色 AOV 全数组相等，轴向深度有效 115,342、无效 191,858，范围 2.001591–8.761170 m。原始深度包括环境内的其他可见表面。[逐资源回调参数](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T2/attempt_01/drawable_readback.json)

## 几何和图像行方向

离线以实际相机的 view/projection、原 OBJ、原缩放和 WORLD 放置独立计算参考射线。195 条规则网格射线中 32 条命中飞机蒙皮，32 条在原始行方向都有实际深度。实测光轴深度对 OBJ 最近交点的绝对误差中位数 2.03×10⁻⁷ m，90 分位数 6.55×10⁻⁷ m。上下翻转对照只有 20 条匹配到有效深度，中位差 0.00999 m，90 分位差 0.44344 m。参考几何仅用于核验。颜色另与历史同姿态 GUI 实图比对，RGB 通道逐值平均绝对差在原行方向为 0.454，翻转后 39.645，交换 R/B 后 1.603（uint8 量级）。绝对字节顺序还来自实际 RGBA8_UNORM 回调。该对照支持保持原行序。[独立射线程序](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/repro/review_geometry.py) · [逐样本结果](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T2/independent_review.json)

光轴使用 `DistanceToImagePlaneSD` 的 float32 米制 Z；无穷、非正及原相机裁剪范围 [0.01, 10] m 以外的值不进入点云，NPY 保留原值。Hydra view 是行向量矩阵，用其转置及 USD 眼坐标→ROS 的轴变换得到实际 Camera ROS→WORLD。实际 projection、640×480 尺寸、像素中心给出可用于整数索引的主点 (319.5,239.5)；SDK 的 (320,240) 对应其自身投影定义。焦距约为 554.256 px。本轮输出是仿真单视点 WORLD XYZ，未做表面融合或 XYZRGB 标定。

## T3 的业务接受与独立核验

T3 沿用 T2 已实际工作的条件，保留初始化诊断，然后将同一专属 drawable 的数据送入原业务消费者。预热没有取得有效 SDK 数据；本次验证没有单独测量省略预热后的效果。Physics 122 再次满足原稳定窗口。真正采集使用 r1/t13 的独立身份、generation 0、ingress serial 157；被接受的是 renderer frame 150 对应的 SWH 151，产品源时间 151/30 s，Camera ReferenceTime 帧 151 对应仿真时间 1.025000053 s。SDK getter 仍各调用 3 次，末次 shape [0]。三路纹理回调均返回预期格式及字节。颜色来自 LdrColor，Depth 来自同一个 handle 的 DistanceToImagePlaneSD。T2 与 T3 分属不同进程、独立创建的产品和请求，各自有自己的帧与事件记录；两次静态保持的颜色和原深度逐元素相同。[T3 回调证据](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/attempt_01/drawable_readback.json) · [T3 状态转换](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/attempt_01/camera_result.json)

原请求进入 WAITING_DATA 后在 Physics 125 接受一次完整 snapshot、建立独立 custody，随后一次业务 OFF 请求和一次观察即达到 SUCCEEDED_OFF。已回读产品更新关闭、接收停止和确认标志；quiet 的额外观察次数为 0。先完成业务 OFF，再成功归档。隔离场景只建立这一份请求；未运行第二个 Native 请求，未产生自然 Claim、Authority Complete 或 Reward。

独立消费者逐行检查 T3 的 18,910 行 / 55,497,244 字节日志及封存前缀，将采集和 OFF 事件与导出 metadata 的当前请求、产品和源帧核对。PNG 解码后的像素、NPY 原值、PLY 顶点字节均与 custody 的 SHA-256 相符。原始 307,200 像素中 115,342 个有限且在原裁剪范围内。全场可见点 WORLD 包围盒约为 (−1.77000, −4.99765, −0.00000066) 至 (4.98960, 4.82510, 2.35865) m，含地面等可见表面。以独立针孔公式复算全部有效点，最大 XYZ 差 3.344×10⁻⁷ m，重投影最大分量差 3.923×10⁻⁵ px。使用 T3 自己的 K、位姿和原深度重复蒙皮几何检查，32 条命中射线的残差中位数为 2.03×10⁻⁷ m。该检查用于本视点的对象、单位和方向判定。[T3 独立审阅](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/independent_review.json) · [审阅程序](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/repro/review_readback.py)

## 结论、预算及资源关闭

| 分类 | 实际结论 |
|---|---|
| I2_PREPLAY_RECOVERY_VERIFIED | 原文件替换障碍已越过；T1 另遇 Stage 崩溃。T3 采用 I2 的同产品读回实现，越过 pre-PLAY 并执行到采集结束。 |
| HEADLESS_DRAWABLE_READBACK_VERIFIED | T2、T3 均复制了原产品的真实颜色及 float32 光轴深度。 |
| HEADLESS_SDK_OUTPUT_RECOVERED | 未成立。初始化预热、重绑和请求窗口内均未恢复标准 getter 的有效输出。 |
| HEADLESS_RGB_VERIFIED、HEADLESS_DEPTH_VERIFIED | 原三机 T3，PNG 和 NPY 已独立解码，T2 也保留两种纹理的原始字节。 |
| POINT_CLOUD_GEOMETRY_VERIFIED、RGBD_FRAME_ASSOCIATION_VERIFIED | T3 同 handle、产品、SWH 和请求窗口，完整 PLY、实际投影及独立飞机蒙皮射线核验通过。 |
| ISOLATED_HEADLESS_SCAN_ACQUISITION_VERIFIED、ACCEPTED_WINDOW_OFF_NATIVE_VERIFIED | T3 重新获得稳定窗口，接受新版完整包、持有独立数据，业务 OFF 实读成功。 |

| 正常 App | PLAY / ON / 实际读回 | Physics 与首错 | owned-tree |
|---|---|---|---:|
| T1 | 否 / 否 / 否 | Stage 打开请求后 native 访问冲突，未到物理实验，退出码 0xC0000005 | 50.438 s |
| T2 | 是 / 是 / 是 | 173 完成，1 init、172 measurement、0 pending。标准 SDK 空，直接诊断获得字节。停止于原 handoff 超时 | 235.015 s |
| T3 | 是 / 是 / 是 | 125 完成，1 init、124 measurement、0 pending。无 first_failure | 175.469 s |

共 **3 次正常 App，备用 0 次，累计 460.922 / 1800 s**，各次均小于 600 s。三个 owned tree 均已清空，无强杀。T1 异常退出，无正常关闭证据。T2、T3 均记录 simulation.stop 返回、STOPPED 与 source cleanup，进程退出码 0；T2 因原 main cleanup 上下文不足未调用设备 release，T3 三台 Camera 的 release 均返回 complete=true、errors 为空。两次的 physical_stop 收据仍为 STOP_UNCONFIRMED，App.close 返回均未观察到。[T1 owner](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T1/attempt_01/owner.json) · [T2 owner](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T2/attempt_01/owner.json) · [T3 owner](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/attempt_01/owner.json) · [T3 设备关闭及收据](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/T3/attempt_01/result.json)

## 实现、测试与迁移

沿用现有三机隔离入口与 drawable reader。隔离入口增加独立深度 getter 计数、有效范围、有限预热和 T1/T2/T3 的选择。owner 将绑定前的诊断事件隔离，在业务窗口沿用原代际与 freshness 检查。reader 分别记录三个 AOV 的实际提交、格式、字节和回调，SDK 观测模式保留部分数据。真实请求消费时只选择一个后端。沿用 `rgbd_pointcloud_v1`、原独立 custody、`accepted_window_v1` 和 OFF 后的归档工具。文件写入错误独立报告；未改变原 Authority、Reward 或最终设备释放资格。[隔离入口](../../../../../../../../scripts/environments/run_cr12_isolated_camera.py) · [事件隔离和发布](../../../../../../../../scripts/environments/_cr12_camera_capture.py) · [读回实现](../../../../../../../../scripts/environments/_cr12_drawable_scan.py) · [复用的扫描合同](../../../../../../../../scripts/environments/_cr12_rgbd_scan.py)

CPU 定向检查覆盖原子替换、填充行复制、格式、延迟回调、跨请求数据、坐标、归档失败及正常 OFF。新增测试由实际 owner、请求和直接读回消费者验证预热不会发布 snapshot，正式包使用不同的 SWH 与 renderer 计数，源缓冲区随后覆写而 custody 保持，原正常 OFF 完成。上轮代表性业务链的单次奖励、退役和下一 OPEN 继续引用 R3，未重跑长程 CPU 链。[测试源码](../../../../../../../../source/isaaclab_tasks/test/test_cr12_rgbd_scan.py) · [定向原子写入及扫描测试](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/targeted_scan.xml) · [预热与直接读回至 OFF 的测试](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/warmup_readback.xml)

本轮仅验证 Windows、Isaac Sim 4.5.0、Camera 0.2.9、Kit 106.5 与 D3D12 上的行为。Linux/Vulkan 的 drawable AOV 可用性、纹理格式、回调、行序与 stride 仍须在目标服务器实测。设备选择、驱动和安装包未变更。

最终定向回归为 **50 passed、14 subtests passed**，另有 1 项上轮已验证的长程 CPU 测试按任务范围排除。Camera 专项排障至此停止。下一步待另行授权，在原自然 r1/t13 入口显式选择该后端，验证完整 Claim 至下一 OPEN 的生命周期；沿用已有归档工具。本轮未启动自然任务、训练或 Git 暂存、提交与推送。[最终定向回归](../../../../../../../../logs/scan_assignment/20261125_m3n50_r3_r4_readback/targeted_final.xml)
