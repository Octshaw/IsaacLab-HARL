# S2-B-R5-A-R6 · 公共伺服较长机械臂动作局部 Native 验证

**r1 完成 r1/t2 的完整关节弧，J6 实测峰速 59.767°/s；原停稳窗口在端点后 8 秒内未建立。** 三机共用 R5 增益，r0/r2 全程保持。一次有效 Native，工程重启 0 次。R4 正式验收版和 R5 短子弧结果保留；本次不支持把该档位用于要求在本观察窗内停稳的长动作。

## 路径、档位与启动前证据

从已验收的 R4 索引读取 r1/t2 到站后的 `m2_arm_started` 和同拍三机状态（源 6616，55.133336 s）。沿用原 `ActualStartReference.joint` 的整条六轴关节弧，从运输末态到已求解的 IK 终点，弧内没有中间关节 waypoint。历史关节弧之后的 120 拍 WORLD 微小桥接属于原业务定位流程；本轮冻结同一业务 WORLD 目标并直接观测实测误差。历史 FK 端点相对该目标仅差 1.94×10⁻⁸ m、4.61×10⁻⁸ rad。历史大 Journal 只按索引读取相关事件、紧邻同拍和既有几何上下文。

J6 位移 2.06555 rad，约为 R5 子弧最大位移的 1.77 倍。J2/J3 的位移为 1.2710/1.1815 rad；J4 参考位移仅 −0.03645 rad，其实际响应可观察随其他轴运动产生的偏离。r0/r2 从同一历史源的停放姿态初始化。三机均保留 mounted 物理模型及原资产，STOPPED 下受控设置历史姿态、零初速度，历史残余 dq 单独记录。PLAY 后直接消费真实反馈。

工作档给出六轴共同参考限速 100°/s，未给加减速。沿用同步 quintic，把 R5 的 0.4 rad/s² 按最大行程比折算得约 0.71 rad/s²，取统一对称的 **0.70 rad/s²**，使归一化起停时间接近 R5。九个现成构型的静重力抽查中，J2 峰值约 131.50 Nm、J3 约 48.03 Nm；该量仅描述静载。生成器没有显式 jerk 限制，本段六轴解析峰值为 [0.0033, 1.0799, 1.0039, 0.0310, 1.5531, 1.7550] rad/s³。完整间隔向上取整，生成的最高参考速度为 **53.686°/s**。[启动前六轴表及预算](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/launch01/reference_plan.md) · [落盘参考](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/launch01/reference.npz) · [CPU 核对](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/launch01/cpu.json)

三机共享同一份全精度 R5 增益，J3/J4 Kd 识别值为 17.776661、1.601231 Nm·s/rad。120 Hz 下使用 IdealPDActuator，原生隐式刚度和阻尼为零，一份原生重力向量与 PD 相加后按 [100, 300, 120, 60, 30, 30] Nm 统一限幅。实验单独选择原生轴速限值 1.92 rad/s（参考上限上方约 10%），软件实速保护 2.00 rad/s（原生限值上方 0.08 rad/s）。R5 中 J4 的实际与参考峰速相差约 0.144 rad/s，为跟踪余量提供尺度。两值都低于资产逐轴上限 [2.094395, 2.094395, 3.141593, 4.084070, 4.188790, 4.188790] rad/s，厂家资料对应 [120, 120, 180, 234, 240, 240] °/s。[公共增益](../../../../../../../../scripts/environments/configs/cr12_shared_joint_servo_r5_v1.json) · [实验配置](../../../../../../../../scripts/environments/configs/cr12_long_motion_r6_v1.json) · [档位来源](../../../../../../../../scripts/environments/configs/cr12_proposed_work_motion_v1.json)

本次局部 callback 通过 `ActualOnlyController.check_actual` 读取软件保护，运动阶段没有调用历史 `PoseMonitor.observe` 的 0.25 rad/s 检查。原关节位置、实际轴速、实际/预测/相邻几何与禁触检查继续生效。准备阶段的一次 CPU 核查误用通用固定起点 profile，改用 Native 夹具实际选择的 `motion_for(..., scenario=...)` 后，整段参考通过原场景保护。此次修正发生在首次启动 App 之前。末笔计数、8 s W8、软 ETA 与独立清理预算均通过 CPU 核对。最长每机 1696 笔提交、1697 个源，近期平均吞吐 1.2385 墙钟秒/源，含收尾预计约 2222 s，整树资源兜底 3438 s，独立审阅预留 2100 s。[冻结输入](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/launch01/frozen.json) · [子进程实际加载](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/launch01/attempt_01/loaded_candidate.json) · [源码与配置身份](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/launch01/attempt_01/loaded_inputs.json)

## 真实运动与逐轴结果

源 241（2.008333438 s）开始提交运动参考。此时实测 q 为 [−0.000071, 0.000036, 0.000023, −0.000274, 0.000371, 0.000581] rad，dq 为 [0.000203, −0.000153, −0.000360, −0.000185, 0.000136, −0.000171] rad/s；AGV WORLD 平移为 [−2.520746708, 0.874991536, 0.053000271] m。完整姿态矩阵、根和 Carrier 变换随该源保存。独立消费者对三机逐一核对命名轴、软件增益及实际 float32 执行器张量，原生 getter 读回 18 轴限速均为 1.919999957 rad/s、隐式刚度阻尼均为 0，三机实速保护均为 2.00 rad/s。[入口、端点及逐轴结果](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/six_axis_results.json)

| 轴 | 参考峰速 °/s | 运动实测峰速 °/s | 参考峰加速度 °/s² | 运动最大偏差 rad | 端点反馈偏差 rad | 全段请求峰值 Nm | 裁剪轴次 |
|---|---:|---:|---:|---:|---:|---:|---:|
| J1 | 0.101 | 6.083 | 0.075 | 0.05172 | 0.00779 | 1.541 | 0 |
| J2 | 33.034 | 37.901 | 24.609 | 0.05633 | 0.01342 | 146.737 | 0 |
| J3 | 30.709 | 39.316 | 22.877 | -0.16083 | 0.09460 | 50.604 | 0 |
| J4 | 0.947 | 17.633 | 0.706 | 0.22935 | 0.18828 | 10.381 | 0 |
| J5 | 47.507 | 41.263 | 35.391 | 0.07492 | 0.00223 | 7.880 | 0 |
| J6 | 53.686 | 59.767 | 39.994 | 0.11258 | -0.01820 | 2.006 | 0 |

误差取同一实际反馈的 q 减已消费的参考 q，运动最大偏差保留绝对值最大处的符号。effort 包括初始化保持、运动及终点保持；本次限幅前后峰值相同。J4 的实测峰速达 17.633°/s，而参考峰速仅 0.947°/s，运动最大偏差 0.22935 rad（13.14°）。J1 也有显著超出自身微小参考的运动。实测速度包含偏离参考的响应，不能把这些峰速作为各轴精确跟踪能力的证明。

## 终点、停稳与截止

终点目标取原任务冻结的 WORLD Scanner 矩阵。每个真实源用同拍物理 link_6 和固定扫描器外参计算实际位姿。源 737 消费末笔运动提交，源 1697 消费末笔保持提交。从源 737 到 1697 含端点共 961 个真实观测。

| 指标 | 实测 |
|---|---|
| 运动入口至参考端点 | 4.133334 s（参考 496/120 s） |
| 端点时的位置、姿态误差及最大轴速 | 90.367 mm、12.465°、0.222767 rad/s |
| 端点后首次三项同时合格 | 8.000000 s 内未观察到 |
| 连续 121 个真实样本、跨度约 1 s | 最长合格段 0 个样本 |
| 运动开始至稳定窗口完成 | 在 12.133334 s 右截尾，完成时间未知 |
| 截止时的位置、姿态误差及最大轴速 | 20.903 mm、1.61124°、0.004303 rad/s |

7 个样本同时达到位置 ≤2 mm、姿态 ≤0.25°，这 7 拍的最大轴速最低仍有 0.0260145 rad/s。截止时轴速已达到 ≤0.01 rad/s，位姿仍超差。观察到的是参考结束后的真实回摆及有限时间内的停稳不足；单次记录无法把它唯一归因于某一轴的阻尼或惯性耦合。[六轴跟踪及终点误差白底图](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/tracking_and_settling.png)

## 独立审阅、几何与收尾

独立消费者单遍读取完整局部 Journal，按源时钟、owner 和命名轴重算 PD、重力和统一限幅，核对 setter、请求 getter 及下一拍反馈。三机各 1696 笔，合计 **5088/5088** 配对，未配对及写失败均为 0。三机软件裁剪轴次、提交数和最长持续时间均为 0。重力 getter 与独立模型的最大分轴差约 0.0001234 Nm。实际驱动力矩及实际饱和状态均为 **UNKNOWN**。

实际几何重算 1697 次，名义、预测及相邻实测各 1696 次，均通过；禁触力峰值 0 N，实测速保护无触发。三机参数与两台停放机器人的保持得到本次验证，运动范围数据来自指定的 r1。无 Carrier 提交或业务转换。审阅字段 `motion_complete_verified` 对应整段输入、观察及末笔反馈封口，稳定窗口以独立的 `stable_hold_steps`（本轮为 null）判读。[独立审阅](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/launch01/attempt_01/motion_review.json) · [原始 Journal](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/launch01/attempt_01/probe_trace.jsonl)

Physics pre/post 各 1697，pending 0。PID 5624 整树占用 1440.203 s（24 分 0.203 秒），PLAY 用时 1417.0 s。Timeline.stop 调用、返回、STOPPED 均有记录；三个设备 release 均返回，source cleanup 已观察到，private exit 返回。App.close 调用开始有记录，Python 返回为 NOT_OBSERVED。进程退出码 0，无强杀，owned-tree 剩余 PID 为 0。独立物理停止标签为 STOP_UNCONFIRMED。[关闭时序](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/launch01/attempt_01/entry_trace.jsonl) · [设备与源释放](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/launch01/attempt_01/result.json) · [App 整树账本](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/launch01/attempt_01/owner.json)

**结论。** 保留 R5 公共伺服作为已验证短子弧的局部配置，R4 继续作为正式可恢复基线。R6 建立了长弧真实运动、几何和接口的证据，同时记录了 J4 跟踪偏差与端点后停稳不足。六轴各 100°/s、其他机器人执行长弧和任务级吞吐均未验证；缺少同路径同起点的可比 Native 对照，无法给出完整提速比例。此次结果已封口。

## 执行与证据位置

以下为本轮已执行的 PowerShell 调用，工作目录 `E:/Project/IsaacLab_HARL`。首个 prepare 在上述 CPU profile 核对处退出，修正后同一命令通过。Native 仅启动一次。日志与图表保存在本机忽略目录，正式默认入口未变更。

```powershell
$env:PYTHONPATH='scripts/environments;source/isaaclab;source/isaaclab_tasks'
$runtimePython='C:/isaacenvs/isaac45_harl/python.exe'
& $runtimePython -B -X utf8 scripts/environments/supervise_cr12_waypoint_observation.py prepare launch01 --long-motion
& $runtimePython -B -X utf8 scripts/environments/supervise_cr12_waypoint_observation.py launch launch01 --long-motion
& $runtimePython -B -X utf8 scripts/environments/review_cr12_bounded_motion.py --attempt logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/launch01/attempt_01
& $runtimePython -B -X utf8 logs/scan_assignment/s2_b_r5_a_r6_shared_servo_long_motion/repro/summarize.py
```

`CARRIER_NATIVE_NOT_STARTED` · `FULL_M3N4_NATIVE_NOT_STARTED` · `TEN_ROBOT_NATIVE_NOT_STARTED` · `TRAINING_NOT_STARTED` · `NO_AUTOMATIC_FOLLOWUP_JOB`
