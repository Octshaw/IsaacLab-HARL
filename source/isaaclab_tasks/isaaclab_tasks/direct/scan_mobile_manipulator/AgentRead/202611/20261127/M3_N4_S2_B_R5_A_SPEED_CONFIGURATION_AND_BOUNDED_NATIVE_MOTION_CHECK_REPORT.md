# S2-B-R5-A · 工作速度配置与有界局部 Native 运动检查

**定向 CPU 通过，三机原生参数读回通过，局部运动验收未完成。** 第二次 App 在初始化保持阶段第 5 个 Physics 边界触发计数保护。关节片段 A 和 Carrier 片段 B 实际运动均为 0 拍。计数修复取得 CPU 回归证据；本轮两次 App 已用完。R4 仍是完整 M3/N4 的低速验收基线。[短日志独立审阅](../../../../../../../../logs/scan_assignment/s2_b_r5_a_bounded_motion/review.json) · [R4 验收](M3_N4_S2_B_R4_STANDARD_SERVO_RUNTIME_INTEGRATION_AND_NATIVE_ACCEPTANCE_REPORT.md)

## 速度与时间参数

| 参数和单位 | R4 | R5-A 候选 | 生效位置与核对 |
|---|---:|---:|---|
| Carrier 平移参考上限，m/s | 0.08346660252462093 | 1.0 | R4 用 Layout-B 的 `planning_v_max` 计算每条路段时长。局部输入用该上限与加速度共同计算时长，Native 只收到离散位姿包 |
| Carrier 平移加速度，m/s² | 输入检查上限 0.1 | 局部连续参考 0.04，输入检查上限 0.1 | 0.04 给 8 m 坐标域的 float32 量化留余量。所选段按原公式计算的含量化上界为 0.08749 m/s² |
| yaw 速度、加速度，rad/s、rad/s² | 0.15、0.3 | 0.15、0.3 | 平移和最短角转向各算时长，取较长者。局部转角 0.009944 rad，含量化角加速度上界 0.03884 rad/s² |
| 底座实际速度及每拍位姿保护 | 线速度 0.1 m/s、角速度 0.15 rad/s，加原生分辨率余量 | 同 R4 | 实测 root/AGV、Carrier、相邻位姿与 twist 核对。1.0 m/s 是参考配置；当前实际底座保护仍会阻止把该上限直接用于高速运行 |
| 六轴参考速度，rad/s | 0.0799713897705078 | π/6 = 0.5235987756 | R4 用 `arc_steps` 的速度项定时。局部沿原五次曲线同时计算 q、dq、ddq |
| 六轴参考加速度，rad/s² | 由各弧位移和时长导出 | 0.4 | 工程初值，按恒加速度尺度升至参考上限需约 1.31 s。所选弧离散峰值 0.394295 rad/s² |
| 六轴 PhysX 速度上限，rad/s | 0.2 | 0.8 | 只在 STOPPED Stage 对三机命名六轴写入 45.83662 °/s。18 个 `get_dof_max_velocities` 读数均为 0.8000000119 rad/s |
| 六轴实测速度保护，rad/s | 0.25 | 0.85 | 保留高于原生上限 0.05 rad/s 的绝对余量。样本用独立原生 dq 检查；软件取值 0.85 与 PhysX getter 分开记录 |
| A2 位置命令与扫描稳定 | A2 每拍 0.00125 rad，累计误差 0.035 rad；扫描稳定 0.01 rad/s | A2 限值留在原位置通道；扫描阈值 0.01 rad/s | 本地方案 C 经 effort 通道；Camera 业务 OFF。正式 PoseMonitor 仍有原 0.25 rad/s 异常保护，本轮没有调用扫描流程 |

资产 URDF 的 J1–J6 速度声明为 [2.094395, 2.094395, 3.1415926, 4.084070, 4.1887901, 4.1887901] rad/s。项目采用的厂家资料给出 [120, 120, 180, 234, 240, 240] °/s。0.8 与 0.85 均低于最小轴限值，属于工程候选。三机复用原 JSON 完整精度的 Kp、Kd，120 Hz、原质量惯量与载荷、接触及求解配置。Native 读回隐式刚度与阻尼全零，effort 上限为 [100, 300, 120, 60, 30, 30] Nm。官方浮基重力 getter 加到 IdealPD 的 PD 请求后统一限幅。[候选配置](../../../../../../../../scripts/environments/configs/cr12_bounded_motion_speed_v1.json) · [完整精度伺服配置](../../../../../../../../scripts/environments/configs/cr12_standard_joint_servo_v1.json) · [Layout-B 速度来源](../../../../../../../../scripts/environments/_cr12_planning_speed_margin_policy.py) · [厂家限值与资产来源](../20261125/M3_N4_S2_B_R2_STANDARD_CONTROLLER_REUSE_AND_DRIVE_CONFIGURATION_ASSESSMENT_REPORT.md)

接入范围为显式选择的局部运动入口。三机同用一份候选；既有正式 R4 输入和伺服 JSON 的 SHA-256 均与 R4 启动清单相符。R4 每条 Carrier 路段至少 900 拍，关节桥接 120 拍、原到位余量 600 拍，均属执行时间预算。局部段继续使用静止起止的五次函数、同段同步 yaw 和原浮点包格式。时长取速度项 `1.875·|Δ|/v` 与加速度项 `sqrt((10/√3)·|Δ|/a)` 的较大值，向上取整至 Physics 拍。[时间参数化](../../../../../../../../scripts/environments/_cr12_bounded_motion.py) · [短测入口](../../../../../../../../scripts/environments/run_cr12_bounded_motion.py) · [基线哈希与量化复算](../../../../../../../../logs/scan_assignment/s2_b_r5_a_bounded_motion/cpu_crosscheck.json)

## 起点、CPU 覆盖与实际运动范围

R4 索引给出 r1 在 t2 离站完成、开始 t1 路线时的第 17630 拍，模拟时间 146.916674329 s，准入为 `measured_envelope`。实测六轴约为 [−0.000736, 0.239555, 0.222629, −0.006941, −0.344388, −0.389113] rad。通过索引读取该路线、邻近同拍 team 样本，以及首个索引边界前的几何上下文。三个原始记录各自有字节偏移、长度与切片哈希。受控场景在 STOPPED 阶段恢复三机位姿，r1 使用该拍 q/dq，停放同伴按历史 q、零关节速度初始化，底座按静止起点处理。PLAY 后由原生 getter 提供实际反馈。[起点、路线切片与运行参数](../../../../../../../../logs/scan_assignment/s2_b_r5_a_bounded_motion/launch02/frozen.json)

为共用一次初始化，顺序选为静止保持、B、A。定向 CPU 检查覆盖单位、配置传递、R4 默认值、全部 550 拍的序列化往返、解析与离散起停、float32 平移和转向指标，以及 19 个选定几何位置，每次含 27 组跨机组合。三机端到端运行时序不在该 CPU 检查范围内。[CPU 逐项结果](../../../../../../../../logs/scan_assignment/s2_b_r5_a_bounded_motion/launch02/cpu.json)

| 片段 | 受控参考与计划时间 | 生成参考峰值 | 已执行 Native、实测峰值 |
|---|---|---|---|
| B · 非零持姿运输 | 原 1.8443 m 直达路线首 0.035 m，沿原转向比例。270 个曲线间隔，含起包、重复终点和停车保持共 303 拍，2.525 s | 解析平移 0.0291667 m/s，float32 包 0.0291698 m/s，转向 0.0082862 rad/s | 0 拍、0 s，未提交 Carrier 运动包，实测峰值缺失 |
| A · 静止底座关节运动 | B 停车后沿原离站关节弧反向截取末端邻近 3%，六轴最大位移 0.0503192 rad；103 拍运动、120 拍保持，共 223 拍，1.8583 s | 最大关节速度 0.109900 rad/s | 0 拍、0 s，实测峰值缺失 |
| 初始化保持 | 计划 24 拍，参考速度为零 | 0 m/s、0 rad/s | 4 个公共源边界，r1 实测关节速度峰值 0.155148 rad/s，Carrier twist 全零；首末源墙钟相隔 2.985 s |

两个运动段的生成峰值均由短位移和加速度限制。初始化保持时，r1 最大轴速度由首拍的 0.155148 降至第 4 拍的 0.055610 rad/s，第四拍最大姿态偏差为 0.0031193 rad。这些值属于静止起点的动态响应。目标工作速度下的轨迹跟踪、运输中支撑和停车均待实测。

## Native 尝试、配对与收尾

按 R4 的 35,045.828 s / 27,110 个源边界估算，550 拍约 711 s。启动前冻结单次 owned 上限 1050 s、PLAY 上限 930 s、累计上限 1800 s。两次均通过原 Windows Job 启动，初始化和退出计入占用。[首次预算与退出](../../../../../../../../logs/scan_assignment/s2_b_r5_a_bounded_motion/launch01/attempt_01/owner.json) · [复测预算与退出](../../../../../../../../logs/scan_assignment/s2_b_r5_a_bounded_motion/launch02/attempt_01/owner.json)

| 尝试 | 首错与覆盖 | owned、退出、剩余 PID | Timeline.stop / STOPPED / source cleanup / App.close |
|---|---|---|---|
| 1 | PLAY 前构造失败。NumPy yaw 经冻结写入后变为字符串，局部时长计算拒绝该值。改为原生数值，重新读取落盘输入，550 拍与原参考逐项相符 | 13.812 s，退出码 0，剩余 0 | stop 返回；STOPPED、source cleanup 未观察；App.close 已调用，返回未观察 |
| 2 · 唯一工程复测 | 第 5 拍 `physics_post` 触发 `Physics counter limit exceeded`。已得到第 1–4 拍源样本，第 5 拍只记录 pre/post，模拟时钟止于 0.041666669 s | 28.032 s，退出码 0，剩余 0 | stop 返回；STOPPED、source cleanup 已观察；App.close 已调用，返回未观察 |

复测期间，四个公共边界均通过原生 getter、挂载位姿、实际速度、空间运动学和禁触检查。独立重算实际几何 4 次、名义 4 次、预测 4 次、实测相邻区间 3 次；另按运输相位复核 r1 的四个静止样本，非零姿态全部位于包络内。最大挂载位置误差 0.01993 mm、旋转误差 1.213×10⁻⁶ rad，最大禁触力 0 N。第 2 拍 r1、r2 的底座线加速度模型诊断分别为 0.15760、0.12844 m/s²，高于模型比较值 0.10120 m/s²；发生在静止初始化保持。移动支撑、地面受力与 A/B 动态表现不能从该前缀推定。[前缀数值及诊断](../../../../../../../../logs/scan_assignment/s2_b_r5_a_bounded_motion/review.json)

三机各 4 笔 effort 均有同拍 setter/getter。独立核对 12 笔 PD、重力和合成限幅请求，取得 9 笔下一拍配对，**每台第 4 拍各有 1 笔未配对**。裁剪轴次为 0，请求绝对峰值 128.46277 Nm，原生重力与独立模型最大轴差 0.0000917 Nm。仿真器实际驱动力矩为 UNKNOWN。Camera 业务 ON、分配及业务交付均为 0。[原生短 Journal](../../../../../../../../logs/scan_assignment/s2_b_r5_a_bounded_motion/launch02/attempt_01/probe_trace.jsonl) · [独立消费者](../../../../../../../../scripts/environments/review_cr12_bounded_motion.py)

计数首错来自局部夹具跳过已释放首个源边界的计数交接。修复复用既有 `begin_hold_measurement`。CPU 负对照重现第 5 拍首错；修复后沿原计数器走完 551 个边界，得到 1 拍初始化、550 个测量间隔，原初始化上限仍为 4。末笔下一拍的实际取证仍需 Native；本轮在第二次 App 后停止。[首错原件](../../../../../../../../logs/scan_assignment/s2_b_r5_a_bounded_motion/launch02/attempt_01/native.json) · [计数回归与修复版源码哈希](../../../../../../../../logs/scan_assignment/s2_b_r5_a_bounded_motion/review.json)

Native 累计 owned **41.844 s**，App 2 次，其中复测 1 次。两棵进程树均自然退出。项目 HEAD 为 `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，本轮仅保存候选源码、哈希、短日志及审阅文件。完整轨迹、三机并发运动、扫描交付与目标工作速度下的 M3/N4 验收均未验证。

按北京时间 09:10:00 保守起算，09:32:17 封存证据，至封存约 22 分 18 秒，全轮约 22 分钟。两次启动清单各自保存运行版源码哈希；封存清单另列计数修复后的哈希及独立消费者版本。[本轮墙钟与版本清单](../../../../../../../../logs/scan_assignment/s2_b_r5_a_bounded_motion/closeout.json) · [运行版至修复版差异](../../../../../../../../logs/scan_assignment/s2_b_r5_a_bounded_motion/postrepair_source.diff)

`FULL_M3N4_NATIVE_NOT_STARTED` · `TRAINING_NOT_STARTED` · `NO_AUTOMATIC_FOLLOWUP_JOB`
