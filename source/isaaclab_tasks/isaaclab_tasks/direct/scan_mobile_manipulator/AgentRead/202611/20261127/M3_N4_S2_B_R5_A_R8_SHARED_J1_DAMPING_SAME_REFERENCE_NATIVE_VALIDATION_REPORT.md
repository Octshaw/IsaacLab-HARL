# S2-B-R5-A-R8 · 公共 J1 阻尼候选的同参考 Native 验证

**通过本次 r1/t2 完整长弧的原稳定判据。** R8 从实际运动入口到窗口完成为 **11.19167 s**，其中运动参考 4.13333 s，端点后 7.05833 s。三机共用 R7 候选，R6 同路径、同参考的历史对照在运动开始后 12.13333 s 截止时仍未建立窗口。本轮完成 1 次有效 Native，结果限定于此参考、初始化过程及 mounted 场景。

| 独立复算指标 | R8 实测 |
|---|---|
| 首次同时满足位置 ≤2 mm、姿态 ≤0.25°、最大实际轴速 ≤0.01 rad/s | 源 1229，端点后 4.10000 s |
| 首次合格段 | 源 1229–1302，共 74 拍，随后中断 |
| 首个完整稳定窗口 | 源 1464–1584，端点后 6.05833–7.05833 s，连续 121 个真实样本，跨度 1.00000005 s |
| 窗口完成时 | 位置 0.27838 mm，姿态 0.04167°，最大实际轴速 0.0012173 rad/s |

`motion_complete_verified=true` 确认运动参考、执行前缀与末笔反馈封口。稳定通过由独立重算的 WORLD 误差、六轴速度和上述真实时长确认。本轮在 8 s 观察范围内提前结束；R6 截止后的实际稳定时间未知，无法计算精确的完整提速比例。[本轮独立审阅](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/launch01/attempt_01/motion_review.json)

## 对照输入、候选与启动前核查

r1 执行 R6 已有的 r1/t2 定位关节弧，r0、r2 保持原停放姿态。三机从 STOPPED 下的同一组三机受控历史姿态、同一声明的零初速度开始，共用一套增益，从第一笔保持提交生效。实际运动由第 241 个真实源开始提交，源 737 消费末笔运动参考。每个源的 Scanner 位姿来自同拍物理 link_6 和固定外参，沿用 R6 冻结的 WORLD 目标。

以 R6 子进程实际加载配置和 R7 全精度草案为依据逐字段核对。唯一物理参数变化为 **J1 Kd 4.34745310495818 → 15.669083617937714 Nm·s/rad**。全部 Kp、J2–J6 Kd、120 Hz、IdealPDActuator、单份原生重力补偿、合成后的总 effort 上限 [100,300,120,60,30,30] Nm、1.92 rad/s 原生限速和 2.00 rad/s 实速保护一致。继承 R6 的资产、载荷、挂载和求解器，运动期间的关节位置、实际速度、几何和禁触检查沿用原回调。R8 通过独立实验选项加载本机候选。[本轮配置](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/cr12_shared_j1_damping_r8_v1.json) · [R7 原草案](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r7_shared_servo_review/shared_servo_draft.json)

将 R6 的 `reference.npz` 原字节复制到本轮目录，子进程验证文件身份后，直接从命名数组按提交序号读取 q_ref、dq_ref、ddq_ref。三组 float64 数组各为 1697×6，含序号 0 的初始行。CPU 将运行夹具实际输出的每行与 R6 归档逐值比较，全部相等。两个文件 SHA-256 均为 `1d6c1afd32b81ca3898877f82c61f1a0b561057d1913c9de68943cd82ff9b168`。同一同步 quintic、加速度上限 0.7 rad/s²、240 拍起点保持、496 拍运动及最多 960 个终点保持区间。测试覆盖最长每机 1696 笔提交、最后源 1697，以及从端点即合格时源 857 完成最早窗口的合成 CPU 样例。独立 reviewer 按冻结文件读取参考。[冻结输入](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/launch01/frozen.json) · [实际加载参考](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/launch01/reference.npz) · [逐值、计数及 W8 核查](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/launch01/cpu.json)

R6 最近实测吞吐约 0.835 墙钟秒/区间，按最长路径并计入启动、收尾约需 1537 s。沿用 3438 s 整树兜底，独立审阅预留 1800 s。1567 s 软 ETA 只作记录，每次正常交接的 W8 和清理的独立预留沿用 R6。

## 真实入口与同参考跟踪

新阻尼从起点保持即生效。源 241 进入首个运动区间时，三机物理配置一致，两次 App 的实际入口存在小幅差异。

| 源 241（六轴按 J1–J6 排列） | R6 | R8 |
|---|---|---|
| 实测 q（rad） | −0.000071, +0.000036, +0.000023, −0.000274, +0.000371, +0.000581 | −0.000064, +0.000031, +0.000024, −0.000273, +0.000370, +0.000599 |
| 实测 dq（rad/s） | +0.000203, −0.000153, −0.000360, −0.000185, +0.000136, −0.000171 | +0.000096, −0.000161, −0.000260, −0.000244, +0.000100, −0.000099 |

最大分轴入口差为 0.00001774 rad、0.00010706 rad/s。R8 的 AGV WORLD 平移为 [−2.520746946, 0.874991715, 0.053000152] m；相对 R6 的位姿差为 0.000321 mm、0.00000269°。Carrier WORLD 位姿相等。完整 4×4 基座矩阵和未舍入的各轴实测值均已保存。[入口与六轴对照](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/comparison.json)

下表使用两次试验共同观察到的源。运动误差覆盖源 242–737，保持误差覆盖源 737–1584（含端点反馈）。误差取实际 q 减已消费的 q_ref，峰值保留绝对值最大处的符号。最后一列为 r1 在本次全部已执行阶段的峰值软件请求和裁剪轴次。

| 轴 | 参考峰速 °/s | 实测峰速 R6 / R8 °/s | 运动误差峰值 R6 / R8 rad | 保持误差峰值 R6 / R8 rad | R8 请求峰值 Nm / 裁剪轴次 |
|---|---:|---:|---:|---:|---:|
| J1 | 0.101 | 6.083 / 3.817 | 0.05172 / 0.03337 | -0.05682 / -0.02929 | 1.259 / 0 |
| J2 | 33.034 | 37.901 / 37.907 | 0.05633 / 0.05625 | 0.01342 / 0.01340 | 146.749 / 0 |
| J3 | 30.709 | 39.316 / 39.327 | -0.16083 / -0.16060 | 0.09460 / 0.09519 | 50.621 / 0 |
| J4 | 0.947 | 17.633 / 17.705 | 0.22935 / 0.23782 | 0.18828 / 0.20601 | 10.319 / 0 |
| J5 | 47.507 | 41.263 / 41.248 | 0.07492 / 0.07498 | -0.00436 / -0.00385 | 7.886 / 0 |
| J6 | 53.686 | 59.767 / 59.708 | 0.11258 / 0.11409 | -0.01820 / -0.02523 | 2.002 / 0 |

**改善集中在后段回摆。** R8 运动端点的 Scanner 误差为 **96.351 mm、13.827°**，分别大于 R6 的 90.367 mm、12.465°；J4 的运动峰值误差也从 0.22935 增至 0.23782 rad。在相同的端点后 7.05833 s（源 1584），R6 误差为 6.085 mm、0.31927°、0.023918 rad/s，R8 已为 0.278 mm、0.04167°、0.001217 rad/s。R6 自己的最终源 1697 在端点后 8 s，误差为 20.903 mm、1.61124°、0.004303 rad/s，全段同时合格样本为 0。[两次试验共同区间的白底对照图](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/tracking_settling_comparison.png)

- **J1。** R6 两个负向回摆峰在端点后 0.942、5.575 s，误差为 −0.05682、−0.02463 rad；R8 对应负峰在 0.742、5.333 s，误差为 −0.02929、−0.00241 rad。后一个同向峰的幅度占前一个的比例从约 43% 降至 8%。区间内的正峰也从 +0.03637 降到 +0.00951 rad。
- **J4。** R8 在 1.275 s 有 −0.02671 rad 的早期负峰，5.100 s 的后段正峰为 +0.00250 rad；R6 在 3.533 s 和 5.842 s 仍分别有 −0.02624 和 +0.01692 rad 的回摆。R8 共同截止时 J1、J4 误差为 +0.00019、−0.00048 rad。这些有符号峰值支持后段回摆减弱。可辨认的同向峰数量有限，无法从本次记录确定实际模态阻尼或普遍适用的衰减时间。

## 原生读回、接口与几何

原 Physics callback owner 路径逐机记录 18 个命名轴的显式张量和物理 getter。三机各自的 IdealPDActuator stiffness/damping 张量逐项等于完整精度配置转换为 float32 后的值，J1 Kd 实际张量为 15.669083595275879。原生隐式刚度和阻尼全零，六轴限速读回均为 1.919999957 rad/s，总 effort 限幅与配置一致；实际运行的三机软件保护均为 2.00 rad/s。

独立消费者单遍重读本次完整 Journal，按实际源时钟、owner 和命名轴复算显式 PD、重力与总限幅。**4749 笔 setter / 同拍 getter / 下一拍反馈全部配对，未配对 0，写失败 0。** 三机软件裁剪提交数、轴次、各轴最长连续时长均为 0。请求峰值 146.749 Nm，重力项与独立模型的最大分轴差约 0.0001204 Nm。实际驱动力矩与实际饱和状态仍为 UNKNOWN。

实际几何复算 1584 次，名义、预测及相邻实测各 1583 次，全部通过，禁触力峰值 0 N。三机实测最高轴速为 1.04211 rad/s，本次无物理保护首错、Carrier 提交或业务转换。候选实测通过范围为指定的 **r1/t2 长弧**，r0、r2 只验证了保持。R5 既有短弧通过归属原增益；本轮未验证新候选的短弧、六轴 100°/s 或完整 MRTA，也未切换 R4 正式默认配置。

## App、反馈封口与证据

一次 App，工程重启 0 次。PID 28596，owned-tree 用时 1371.719 s（22 分 51.719 秒），PLAY 用时 1348.984 s。Physics pre/post 各 1584，pending 0；每机 240 笔起点保持、496 笔运动、847 笔终点保持。消费末笔反馈后停止提交，余下计划的 113 个保持区间未执行。Timeline.stop 调用与返回、STOPPED 均已观察到。三台 Camera 设备 release 返回，source cleanup 已观察，private exit 返回。entry_trace 记录 App.close 调用开始，Python 返回为 NOT_OBSERVED。进程退出码 0，无强杀，owned-tree 剩余 PID 为 0；独立物理停止标签为 STOP_UNCONFIRMED。[App 账本](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/launch01/attempt_01/owner.json) · [停止与关闭事件](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/launch01/attempt_01/entry_trace.jsonl) · [设备与 source 释放](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/launch01/attempt_01/result.json)

本轮从 `E:/Project/IsaacLab_HARL` 执行以下命令。局部夹具直接使用冻结数组，reviewer 复用原单遍消费者，另用两份独立审阅生成共同区间对照。日志与候选位于本机实验目录。

```powershell
$env:PYTHONPATH='scripts/environments;source/isaaclab;source/isaaclab_tasks'
$runtimePython='C:/isaacenvs/isaac45_harl/python.exe'
& $runtimePython -B -X utf8 scripts/environments/supervise_cr12_waypoint_observation.py prepare launch01 --shared-j1
& $runtimePython -B -X utf8 scripts/environments/supervise_cr12_waypoint_observation.py launch launch01 --shared-j1
& $runtimePython -B -X utf8 scripts/environments/review_cr12_bounded_motion.py --attempt logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/launch01/attempt_01
& $runtimePython -B -X utf8 logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/repro/compare.py
```

| 证据 | 可核对内容 |
|---|---|
| [实际加载参数](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/launch01/attempt_01/loaded_candidate.json) · [子进程源码身份](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/launch01/attempt_01/loaded_inputs.json) | 候选参数、运动档位、实际参考文件身份 |
| [本轮独立审阅](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/launch01/attempt_01/motion_review.json) · [完整局部 Journal](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/launch01/attempt_01/probe_trace.jsonl) | 命名轴张量、原生 getter、逐源几何、请求配对、末笔反馈与稳定窗口 |
| [六轴对照数值](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/comparison.json) · [白底跟踪与停稳曲线](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r8_shared_j1_damping_native/tracking_settling_comparison.png) | 两次实际入口、共同观察区间、各自运行的运动与停稳时刻 |

`CARRIER_NATIVE_NOT_STARTED` · `FULL_M3N4_NATIVE_NOT_STARTED` · `TEN_ROBOT_NATIVE_NOT_STARTED` · `TRAINING_NOT_STARTED` · `NO_AUTOMATIC_FOLLOWUP_JOB`
