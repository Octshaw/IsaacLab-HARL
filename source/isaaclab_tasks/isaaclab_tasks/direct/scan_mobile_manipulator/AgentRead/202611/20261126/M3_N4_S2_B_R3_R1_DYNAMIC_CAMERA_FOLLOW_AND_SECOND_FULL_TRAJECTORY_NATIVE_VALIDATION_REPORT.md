# S2-B-R3-R1 · 动态相机跟随与第二条完整 Native 轨迹

**两阶段均通过，R4_NOT_STARTED。** r1/t2 从实测短末段验证动态挂载，r0/t1 从受控运输持姿完成整条 5228 拍关节弧。两次实际采集分别交付 283,201 和 262,412 个可逐点重建的 WORLD 点，并完成正常业务 OFF。

## 实验设计与输入

北京时间 2026-11-26 09:23 开始，预算 4 小时。工作树 main，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`。Windows 11、Isaac Sim 4.5、headless、D3D12，解释器为 `C:/isaacenvs/isaac45_harl/python.exe`。本轮沿用三机、各自 Carrier 与原物理接触场景，仅活动臂使用官方 IdealPDActuator 和 gravity compensation getter。六轴总 effort 上限 [100, 300, 120, 60, 30, 30] Nm，Kp/Kd 按原始 JSON 完整精度加载。动力学时间步 1/120 s。监测使用 2 mm、0.25°、0.01 rad/s、连续 121 样本跨 1 s。相机保持 640×480、固定外参和 0.100–0.500 m 有效光轴深度。[控制配置](../../../../../../../../scripts/environments/configs/cr12_standard_joint_servo_v1.json) · [前轮报告](M3_N4_S2_B_R3_STANDARD_JOINT_SERVO_ISOLATED_NATIVE_VALIDATION_REPORT.md)

阶段 A 从 App 03 的 k=5300、Physics 5301 源恢复，距离目标 10.77 mm、姿态相差 0.673°。从紧凑反馈中的 source_ref 定位原始 mounted 记录，恢复实际 q/dq、根部姿态与 COM 速度、Carrier，将参考保持在原 5810 拍关节弧的相位。PoseMonitor 采用剩余参考时长，全部稳定样本重新取得。阶段 B 选择已批准的 r0/t1。此前评估中该轨迹的 J2 模型静载达到 142.157 Nm。其 Station 为 (−2.540619, −0.969190, 0.053000 m，yaw 0.261718 rad)。起点采用冻结运输姿态和 Carrier/基座站位，实际控制从场景中的 Native 实测状态开始。该起点没有此 Pair 的自然运输终姿证明。[本轮监督入口](../../../../../../../../scripts/environments/supervise_cr12_camera_follow.py) · [R2 构型评估](../20261125/M3_N4_S2_B_R2_STANDARD_CONTROLLER_REUSE_AND_DRIVE_CONFIGURATION_ASSESSMENT_REPORT.md)

## 图层与 CPU 复核

共用隔离入口在停止状态初始化时，将方案 C 的活动刚体位姿写入当前场景编辑目标；静止 Carrier 的位姿和有关 drive 初态继续使用 session 层。普通历史入口仍采用原层选择。每 120 拍的定向观察在已释放的外层服务中读取真实 mounted link_6 与 Camera.get_world_pose，保持业务 OFF；首次业务 ON 仍由原 PoseMonitor 驱动。

实际资产回放使用上轮日志归档中的 review_pose_layers.py。旧 session 层遮蔽运动后位姿，重现 2.030245 m / 2.105764 rad 偏差；将 Carrier 一同迁层，重现 PLAY 前无法清除变换顺序的异常。收窄修复后，离线组合与给定位姿在浮点精度内一致。两项伺服定向 CPU 测试通过，两阶段预检读取到相同配置。原始几何、控制和扫描验收继续使用各自既有容差。[本轮离线回放](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/pose_layer_replay.json) · [隔离初始化](../../../../../../../../scripts/environments/run_cr12_isolated_camera.py) · [运动诊断与参考相位](../../../../../../../../scripts/environments/run_cr12_standard_servo.py)

## 阶段 A · r1/t2 实测短末段

恢复源为原 App 03 Journal 序号 784667，Physics 5301、仿真时间 44.175002 s。首个新命令取原参考 k=5301。恢复时 q=[−0.003977, 1.263739, 1.175264, −0.035517, −1.816585, −2.052879] rad，dq=[0.000088, 0.004931, 0.004556, −0.000209, −0.007171, −0.008304] rad/s。接触及求解器缓存经本次 App 重新建立。新 App 局部步 750 达到原 PoseMonitor，位置误差 0.04129 mm，姿态误差 0.002400°，最大 |dq| 0.0001804 rad/s；121 个连续样本跨越 1.00000005 s。独立审阅核对 754 笔 setter/getter 和 753 个下一拍，最后一笔保留为未配对。采样重算 8 个预测及名义几何边界、7 个实测三机运动区间。[冻结初态](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/A/attempt_01/preflight.json) · [数值审阅](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/A/attempt_01/independent_servo_review.json) · [六轴轨迹](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/A/attempt_01/tracking.png) · [力矩曲线](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/A/attempt_01/effort.png) · [稳定窗口](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/A/attempt_01/scanner_window.png)

7 次业务 OFF 运动观测分别绑定原始 mounted source。第 120、240 拍，Camera WORLD 相对初态分别平移 5.86、9.10 mm。最终 SWH 帧 773 的实际 view 相对初始物理挂载平移 10.30880 mm、旋转 0.67107°；对应实测挂载移动 10.30890 mm、0.67107°。用同帧 view 反求的相机与实测挂载差 0.000407 mm、0.0000467°。与任务 WORLD 比较使用原 Scanner 坐标系和原精度合同。所有运动观测均为只读，图形 API 读数与最终曝光帧的结论分别保留。[逐个源样本及实际帧比较](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/A/attempt_01/independent_follow_review.json)

原专属相机及采集窗口交付 283,201 个有效点，深度 0.262479–0.343835 m。从磁盘重开 PNG、NPY、PLY，按 drawable 的 view/projection 和原轴向深度逐点重建，float32 结果逐项相同。独立 custody 的 WORLD 点 SHA-256 为 `f9e0fda1c17a51a9c03e5ee364312dc8a9b0cba71b86dfd5d9b05cc5244ca4fa`。原业务 OFF 已确认。设备 release 另由停止后 Journal 的三台设备回执支持。[RGB 图](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/A/attempt_01/capture.png) · [深度预览](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/A/attempt_01/depth_preview.png) · [原始深度](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/A/attempt_01/depth.npy) · [WORLD 点云](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/A/attempt_01/pointcloud_world.ply) · [采集元数据](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/A/attempt_01/capture_metadata.json) · [独立扫描审阅](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/A/attempt_01/independent_scan_review.json)

## 阶段 B · r0/t1 完整参考与实际起点

A 的 PNG/NPY/PLY、同帧位姿、custody 和正常 OFF 独立复核完成后启动 B。两次预检的 144 项直接输入、32 项资产哈希逐项相同。伺服配置 SHA-256 为 `72839d035b8ca1dcc66da13b3843cd5bbf5df2ec1c355fa3f275f71e4aa5203f`，共用隔离相机入口为 `8be11bd6bd2faad8233df1f009259b2fdfe2abf245d1be46a0554c539b0949d4`。各次实际使用的独立源码副本及 preflight 摘要可由账本定位。[A 冻结输入](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/A/attempt_01/preflight.json) · [B 冻结输入](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/B/attempt_01/preflight.json)

首次 Native 反馈给出六轴 q=0、dq=0，基座原点 [−2.540619135, −0.969190061, 0.052999914] m；该拍 root 和 Carrier 的 COM 速度均为零，禁止接触力为 0 N。ActualStartReference 在此实际基座求得 q1=[0.01569145, 1.71921968, 0.73403442, 0.17169130, −1.85813081, 0.60990852] rad，得到 5228 拍本任务关节弧。原参考的余下 120 拍保持 q1，稳定窗口重新累计。启动时按 A 和上一轮实测吞吐量预估约 75 min，owned-tree 上限为 6250 s，预留了采集、关闭和本轮独立审阅时间。物理 horizon 为 6792 拍，采集窗口和 OFF 继续使用原合同。

B 在本地步 5468（Physics 5469）达到 POSE_REACHED。Scanner 相对 WORLD 目标位置误差 **0.09694 mm**、姿态误差 **0.00835°**，最大 |dq| **0.001131 rad/s**；连续 121 个样本跨 **1.00000005 s**。全部 5472 笔 effort setter/getter 已核对，其中 5471 笔有下一拍物理反馈。末次已提交，保留为未配对。最大实际速度为 J5 的 0.080012 rad/s。整个配对区间的实测 Scanner 相对各拍运动参考最大位置误差 1.981 mm、姿态误差 0.1655°；终端到位按原 WORLD 目标单独判定。[完整控制审阅](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/B/attempt_01/independent_servo_review.json) · [到位记录](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/B/attempt_01/camera_result.json) · [六轴轨迹](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/B/attempt_01/tracking.png) · [六轴力矩](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/B/attempt_01/effort.png) · [稳定窗口](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/B/attempt_01/scanner_window.png)

| r0/t1，按轴绝对峰值 | J1 | J2 | J3 | J4 | J5 | J6 |
|---|---:|---:|---:|---:|---:|---:|
| 关节跟踪误差 (mrad) | 0.200 | 0.866 | 1.742 | 1.356 | 0.905 | 0.764 |
| 官方重力补偿 (Nm) | 0.0001 | 142.157 | 47.378 | 6.811 | 4.989 | 1.766 |
| 显式 PD 分量 (Nm) | 0.0054 | 0.1144 | 0.0440 | 0.0059 | 0.0087 | 0.0029 |
| 总 effort 请求及回读 (Nm) | 0.0054 | 142.242 | 47.390 | 6.812 | 4.991 | 1.766 |

两阶段的活动六轴均从原生 view 回读到零隐式增益，最大关节速度和各轴物理力矩上限也经读回核对。独立 reviewer 从源 q/dq、实测基座、原参考相位复算重力、PD 和逐轴裁剪。表内 PD 由各拍未裁剪总请求减重力得到，各行峰值可发生在不同拍。B 的配对样本六轴裁剪次数均为 0，末次实际提案及读回另有保留。独立重力模型与 getter 最大偏差 0.000136 Nm。这里观测的是显式 actuation 请求及读回；求解器内部驱动力矩和实体电机力矩均未知。

B 的在线几何检查覆盖 5472 拍预测、5472 拍名义构型、5471 个已发生的三机运动区间及初始几何。另对 47 个抽样边界重算预测与名义几何，对其中有完整下一拍的 46 个重算实测区间。原禁止接触对最大读数为 0 N。这些离散几何样本和接触读数限定了可验证的范围。

## 阶段 B · 同帧相机、点云与正常 OFF

业务 OFF 期间记录了 46 个有原生源序号的相机/挂载对照。最终实际 drawable 帧 5491 相对初始物理挂载平移 **2.228631 m**、旋转 **45.896°**。该帧相机与当期实测挂载相差 **0.000716 mm / 0.0000555°**；由渲染位姿反算的 Scanner 与任务目标相差 **0.09674 mm / 0.00835°**。源时序、请求身份、代际及产品对应原专属相机。[跟随与帧源审阅](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/B/attempt_01/independent_follow_review.json)

独立读取原始 RGBA、深度和 PLY，得到 **262,412 个有效 WORLD 点**，深度 **0.242642–0.302911 m**。逐像素重建转 float32 后与 PLY 完全相同，舍入前最大坐标差 5.97×10⁻⁸ m。9 个固定像素的几何射线抽查中，4 个命中选定面板；命中其他面或无交点的像素也按实保留。点数按原测量合同筛选。独立 custody 的 WORLD 点 SHA-256 为 `f80c13f70a11c752b2ed2fd0abc565b140a295c3e892d0d49a69b194c275352c`。设备完成 accepted_window_v1 正常业务 OFF。[RGB 图](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/B/attempt_01/capture.png) · [深度预览](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/B/attempt_01/depth_preview.png) · [原始深度](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/B/attempt_01/depth.npy) · [WORLD 点云](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/B/attempt_01/pointcloud_world.ply) · [元数据](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/B/attempt_01/capture_metadata.json) · [独立扫描审阅](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/B/attempt_01/independent_scan_review.json)

## App 账本与停止点

| 北京时间 2026-11-26 | PLAY / Physics | 实际写入 / 有下一拍反馈 | 业务结局 | owned-tree 墙钟 |
|---|---:|---:|---|---:|
| A · 09:26:30–09:37:26 | 是 / 754 | 754 / 753 | r1/t2 末段扫描、正常 OFF | 655.750 s |
| B · 09:38:18–10:55:12 | 是 / 5472 | 5472 / 5471 | r0/t1 全轨迹扫描、正常 OFF | 4613.672 s |

基础 App 2 次，工程复测 0 次，进程树累计 5269.422 s（1 h 27 min 49 s）。整轮含源码核查、CPU 检查、两次 Native、数值与点云独立审阅及导航整理，约 1 h 34 min。两次均由隔离请求在正常业务 OFF 后收尾。三台设备各自 release 返回且 complete 为真，source cleanup 已观察，Timeline.stop 返回且有 STOPPED 事件。两次都有 App.close 开始标记，返回值均为 **NOT_OBSERVED**；各自进程退出码 0、强制回收 false、残留 PID 为空。以停止后 Journal 的实际 release 事件为准。[完整逐次账本、源摘要及关闭回执](../../../../../../../../logs/scan_assignment/s2_b_r3_r1_camera_follow_second_trajectory/app_ledger.json)

**结论。** 动态 mounted Camera 发布已通过 Native 验证，r1/t2 短末段扫描和 r0/t1 第二条完整定位、扫描均通过。正式 Runtime 仍使用 A2。**R4_NOT_STARTED**。本轮没有自然运输或真实 MRTA Authority，不产生正式 Complete、奖励、退役、Next OPEN 或 Terminal ACK。进入 R4 仍需独立授权，并在正式 Runtime 验证运输持姿与合法接管、扫描后退役和下一任务的控制连续性。按本轮停止条件交付审阅。
