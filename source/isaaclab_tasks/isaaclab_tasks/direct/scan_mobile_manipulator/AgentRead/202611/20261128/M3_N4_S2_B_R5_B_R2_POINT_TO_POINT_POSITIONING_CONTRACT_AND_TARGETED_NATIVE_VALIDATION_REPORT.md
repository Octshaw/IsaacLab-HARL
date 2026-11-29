# S2-B-R5-B-R2 · 点到点定位合同与 r2/t3 受控局部验证

日期 2026-11-28。独立输入 `s2a_r5b_point_to_point_v1.json` 选择 `cr12_explicit_point_to_point_v1`。研究对象是固定 Station 上的一次关节定位。R4 的 4/4 正式验收与 R5-B 的 D 历史首错各保留原结论。

## 两项旧规则的直接消费者

| 直接检查 | 实际输入与责任 | 两项判据的作用 |
|---|---|---|
| 几何、工件、地面和挂载 | 每个已完成时钟的实际 q/dq、刚体 WORLD 位姿、Carrier–AGV 变换、碰撞形状和阶段。相邻实测检查使用上拍实测与本拍实测。名义检查使用即将提交的关节目标，预测检查使用实际 q 加按原生轴速限幅的 dq × dt。每台机器人检查实际、FK 中点与末点，三对机器人各检查 3×3 个组合。 | 几何计算直接使用上述构型。30 mm/5° 没有进入几何边界或形状膨胀。离散检查的覆盖范围是这些构型组合，连续扫掠最小间距仍未知。 |
| 运动保护与提交权 | 三机共同时钟、Stage/PLAY/视图身份、关节范围、实测速率、挂载、原生接触读回、owner、提交对象与源身份、下一拍 effort getter。任一硬故障走原失败与关闭路径。 | 各检查自行读取物理或接口输入；两个误差结果均不提供许可。 |
| 固定终点、扫描与业务 | Scanner 实测 WORLD 和固定目标误差，六轴实测速度，阶段与连续样本跨度。正式扫描另外要求定位到达、采集与 OFF、交付回执。 | 两项提前失败曾阻断继续定位。稳定、扫描与交付各自有独立的正向证据。当地任务没有另行指定必须沿参考保持精度的工艺操作。 |

直接源码位于 `scripts/environments` 的 `_cr12_multi_robot_scene.validate_team_candidates`、`_cr12_mounted_transfer_scene.validate_current_geometry`、`_cr12_multi_robot_native.capture_boundary`、`_cr12_formal_servo.FormalServoTeam`、`_cr12_multi_robot_control`、`_cr12_single_view_capture` 与 `run_cr12_bounded_motion.MotionRuntime.callback`。这项核查支持在指定的点到点定位模式内改变两项经验判据的终止效力。

## 合同与计时

`PoseMonitor` 保留原误差计算、超界计数、终点归一化误差 ρ、初值与逐秒比较基准。显式选择的 `PointToPointMonitor` 仅在原两处判断成立时记录诊断。其余异常仍锁存。正式 ARM 入口与本地 waypoint 共用 `make_monitor`、`feedback_reference`、`observe_positioning`。原 A2、默认 R4、运输、离站、idle 和采集保持沿用原语义。局部运行没有 MRTA 完成事件。

以实际入口为 k=0，第 k 笔目标在下一已完成物理边界消费。显式伺服在关节弧后保持末端关节参考，120 拍保留原桥接计时。k=弧长+120 起允许累计固定终点稳定窗口，最晚定位反馈为弧长+120+1080。成功要求位置 ≤2 mm、姿态 ≤0.25°、最大 |dq| ≤0.01 rad/s，连续至少 121 样本且实测跨度至少 1 s（沿用原时钟容差）。首次满足即封口；同拍满足优先于额度耗尽，否则末拍 TIMEOUT。源取得 W8 和独立关闭时钟沿用 R5-B 的 soft_resource_wall 配置。

## 历史实测回放与 CPU

| 记录 | 原合同首错源 | 候选额外诊断 | 候选在原实测序列上的结果 |
|---|---:|---|---|
| R8 | 314，DIVERGENCE | NO_PROGRESS 源 1097、1337 | 源 1584，k=1343，11.191667 s，原窗口 121 样本 |
| A | 344，DIVERGENCE | NO_PROGRESS 源 983 | 源 1267，k=1026，8.550000 s，原窗口 121 样本 |
| D r2/t3 | 2189，DIVERGENCE | 第 79 拍的参考位置误差 43.26757 mm；尚在关节弧 | 已记录 79 拍全部消费；之后的运动与结局无历史样本 |

R8、A 的历史局部通过保持原结论。逐秒 ρ 的原值、基准与是否触发见 `launch01/cpu.json`。CPU 另覆盖同拍实速/外部保护失败、非有限值、跳拍、下一拍接口拒绝、旧模式选择、首个可达窗口成功及最末拍超时。原伺服测试共 4 项通过。

## Native 夹具

源自 D 的 r2/t3 合法定位入口 2110（17.583334250 s）。保留三台机器人的实测关节、Carrier／AGV WORLD 和相关速度于冻结输入；STOPPED 时恢复实际关节位置、根和 Carrier 姿态，r2 恢复历史关节速度，r0/r1 在同源占位以零初始关节速度进入公共伺服保持。基座速度采用隔离夹具默认值。引擎求解器与接触缓存、历史并发运输及其动态状态未恢复。PLAY 后由首份实测反馈、原生关节限位 getter、原选定 Station/主解种子及固定 Scanner WORLD 目标重建参考。历史入口先用同一生成器复现完整 segment，并检查 17 个计划构型的团队占位。此结果限定于受控局部定位。

公共配置 `cr12_shared_j1_damping_r8_v1` 使用冻结的完整精度六轴 Kp/Kd。IdealPDActuator 加一次重力补偿后按 [100,300,120,60,30,30] Nm 限幅，隐式 Kp/Kd 为零。120 Hz、关节参考上限 1.7453292519943295 rad/s、参考加速度 0.7 rad/s²、原生轴速 1.92 rad/s、实速保护 2.00 rad/s。实际电机驱动力矩和饱和状态均为 UNKNOWN。

## 本次 Native 结果与独立复核

**通过受控局部定位。** 从首笔提交源 1 到末笔反馈源 1335，实测仿真时间为 **11.116667246 s**。旧合同原会在 k=80（源 81，连续计数 12）因参考误差 43.584 mm、3.044° 终止。实测相对运动参考的**最大位置偏差为 160.566 mm**（k=192），**最大姿态偏差为 14.001°**（k=205）。这两个峰值发生在不同反馈上。结果支持该 Station 的点到点终点定位；沿途加工或扫描的路径精度须另有证据。

| 时点 | 实测源 / k | 证据 |
|---|---|---|
| 首笔提交、下一拍反馈 | 1 → 2 / k=1 | 新入口相对历史 D 的最大关节角差 0.00048566 rad，最大关节速度差 0.103951 rad/s。Carrier 位姿差为零；AGV 最大比较量为平移 2.98×10⁻⁷ m、转角 6.89×10⁻⁸ rad。终点 IK 最大轴差 5.96×10⁻⁷ rad。历史与新参考均为 518 拍。 |
| 关节弧结束 | 519 / 518 | 自运动开始 4.316667 s。实际峰速 0.871711 rad/s，生成参考峰速 0.979724 rad/s。 |
| 开始允许终点窗口累计 | 639 / 638 | 原桥接 120 拍结束，终点 ρ=19.45168。每秒比较中，k=878 的 6.40352 → 7.01278 和 k=1118 的 0.49221 → 1.96984 触发旧 NO_PROGRESS。其他比较见独立回执。 |
| 连续合格起点、首次达稳 | 1215 → 1335 / 1214 → 1334 | 121 样本的实际跨度 1.000000052 s。末拍固定目标误差 0.679672 mm、0.097323°，最大实际关节速度 0.00118350 rad/s。 |
| 原额度上界 | 源 1719 / k=1718 | 已在 k=1334 消费最后一笔反馈并封口。剩余 384 拍未用。 |

新入口六轴 q（rad）为 `[-0.00003289, -0.00023189, 0.00019437, -0.00118249, 0.00052662, 0.00140186]`，dq（rad/s）为 `[0.00074769, 0.00056168, -0.00517357, -0.05771833, 0.09168476, 0.10350907]`。首个物理步已产生残余运动。历史／新入口的完整精度值与 WORLD 矩阵分别在冻结输入、独立回执内。此差异限制了与 D 首错拍数的直接比较。

独立消费者单遍读取完整 Journal（SHA-256 `de192e373b0805bec1f601ba801829a3bc8bbc69e27e53a129b6a219abc8e028`）。三机实际加载的 IdealPD 参数、张量、原生轴速／effort 限位、零隐式增益均核对通过。加载的伺服 JSON 与 R8 和 A 的 `loaded_candidate.json` 逐字段相等。三台各有 1334 次提交，总计 **4002 次 setter/getter 与 4002 个下一拍反馈配对**，未配对 0，失败写入 0。全程复算实测几何 1335 次、相邻实测 1334 次、名义与预测各 1334 次。禁用接触对实测力矩阵的最大力范数为 0 N，团队最大实测轴速 0.871711 rad/s；Scanner 原生姿态与关节 FK 之间的最大平移差 0.002063 mm。软件请求裁剪轴次为零。Camera 初始化 OFF，Carrier 目标提交和业务转换均为 0。

## 关闭与账本

`launch01/attempt_01` 启动 1 个 App，取得 1 个有效结果，工程复测 0。Timeline.stop 调用及返回、STOPPED 事件均已观察。三台 Camera 设备释放均返回 complete，错误列表为空。source cleanup 已观察；private source cleanup 返回，订阅、source views、tensor API 均已释放，沿用立即退出时 Fabric 保持 OFF 的原路径。入口跟踪已记录 `app_close_call_begin`；最后落盘的 result 对 `app_close_returned` 标注 `NOT_OBSERVED`。owned PID 48036 正常退出，退出码 0，剩余 PID 空，未强制终止。本轮实际运行限于这一次受控定位。

证据见[候选输入](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r5b_point_to_point_v1.json)、[冻结输入与身份](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r2_point_to_point_positioning/launch01/frozen.json)、[CPU 历史回放](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r2_point_to_point_positioning/launch01/cpu.json)、[占位几何预核](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r2_point_to_point_positioning/launch01/geometry_screen.json)、[独立数值审阅](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r2_point_to_point_positioning/launch01/attempt_01/motion_review.json)、[关闭回执](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r2_point_to_point_positioning/launch01/attempt_01/result.json)、[进程账本](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r2_point_to_point_positioning/launch01/attempt_01/owner.json)。
