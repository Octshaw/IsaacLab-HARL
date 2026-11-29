# S2-B-R6-H · 原生 Force Drive 完整 M3/N4 集成验收

2026-11-29。**完整验收未通过。** 第 2 个 Physics 源上，r1/t2 首运的 AGV 起步线性预算为 **0.107139920 m/s²**，超过原上限 **0.100000000 m/s²**。正式独立消费者验证了从初始化到故障关闭的整个 Journal 前缀，另从实测 AGV 速度与同源编译的路线复算出相同首错。该结果是冻结执行合同下的有效失败。本轮 1 次 Native App、0 次工程复测。R4 继续作为已验收的低速 4/4 配置。

## 实际运行及配置

使用 R6-G 指定的独立输出 `s2_b_r6_g_native_force_formal_integration/launch01/attempt_01`。启动时 E 盘可用 115,764,609,024 字节。冻结清单 SHA-256 为 `3766201c5147e3666c6ba719d3be5ecc382c14e2c57000042efa3bd8999c202f`。157 项直接输入、32 项资产已逐项核对；父进程 pilot、子进程 episode preflight 与清单内容一致。正常三机场景、外部指定分配、D12=12、H=12000、W8 和 soft_resource_wall 均按冻结入口加载。owned 行政硬截止为 null。解释器、实际 argv、工作目录及子进程环境选择见[启动记录](../../../../../../../../logs/scan_assignment/s2_b_r6_h_native_force_full_acceptance/launch_record.json)。[父进程输入](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/launch01/attempt_01/pilot.json) · [子进程输入](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/launch01/attempt_01/episode_000/preflight.json)

首笔正常提交前，三套 mounted articulation 均完成质量、质心、惯量与关节参数核对，每台七刚体质量合计 82.860366 kg。18 个命名轴的 drive type 实读均为 1。J1–J6 公共 Kp 为 [200, 4000, 2000, 300, 1000, 150] Nm/rad，Kd 为 [20, 550, 166, 12, 37, 7] Nm·s/rad，maxForce 为 [100, 300, 120, 60, 30, 30] Nm，轴速帽 1.92 rad/s。三机开播位置、速度目标均为六个零。随后各自的持姿位置参考取自第一份实际 q，速度参考为零。

全局重力实读 [0, 0, −9.81000042] m/s²。三机均为 AGV=0、link_1…link_6=1、Carrier=0 的 disableGravity 位；Scanner 并入 link_6，固定基座和升降随 AGV。正常工位与路线、120 Hz、GPU Dynamics/TGS、迭代、质量惯量及接触选择沿用冻结场景。外部 actuation effort 初始化清零并在下一拍实读为零。实际隐式驱动力矩与饱和状态为 UNKNOWN。关闭臂节重力是任务级仿真假设，真实电机能耗、基座载荷及抗倾覆性能未经验证。[逐机 getter、重力及初始目标](../../../../../../../../logs/scan_assignment/s2_b_r6_h_native_force_full_acceptance/independent_measurements.json)

## 真实时间线与首错

| 边界 | r0/t0 | r1/t2 | r2/t3 |
|---|---|---|---|
| Physics 1，约 0.008333 s | 初态持姿事务 #2 | 初态持姿事务 #2 | 初态持姿事务 #2 |
| 首轮 OPEN | Claim，绑定序号 317 | Claim，绑定序号 320 | Claim，绑定序号 323 |
| Physics 2，约 0.016667 s | 实测配对，首运获准，路线事件 463 | 实测配对，源 447 的首运准入失败 | 实测配对，停在 CLAIMED |
| 首错后 | Carrier 提交 0 笔 | Carrier 提交 0 笔 | Carrier 提交 0 笔 |

首轮 proposal [0,2,3] 形成三个实际绑定。三笔初态双目标事务属于各自机器人当拍的空 capture owner，位置和速度 setter 分别读回；下一拍逐一配对。独立统计写入 1/1/1、反馈 1/1/1、未配对 0/0/0、部分提交 0。首运准入发生在整队该拍提交之前。r0 已有路线记录，全队均无 Carrier 目标写入。正常终态封口没有发生。

独立复算对当前 AGV 链节原点 WORLD 速度使用原 `residual_budget`。r1 的同源路线给出线性量化项 **0.08754100036 m/s²**；实际 AGV 速度模为 **0.0001533243375 m/s**，除以实际 Physics 间隔 **0.008333333768 s** 得 **0.01839891954 m/s²**。再加原容差项 **0.00119999994 m/s²**，总计 **0.10713991983 m/s²**，超出 **0.00713991983 m/s²**。同一时刻 Carrier 速度为零，其预算为 0.08874100030 m/s²。相邻源检查通过。失败量是起步前预算；本次没有实测运输加速度超限或禁止接触。已确认的首错没有显示 Force 参数、工厂、单位或目标配对错误，故结束有效实验。[数值复算与路线包 SHA-256](../../../../../../../../logs/scan_assignment/s2_b_r6_h_native_force_full_acceptance/acceptance_facts.json) · [原准入计算](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py)

## 实测范围与业务结果

| 机器人 | 机械臂参考上限 °/s | 已提交关节参考峰速 rad/s | 实际关节峰速 rad/s | Carrier 参考上限 m/s | 已提交 Carrier 参考 / 实速峰值 m/s |
|---|---:|---:|---:|---:|---|
| r0 | 100 | 0 | 0.000199677 | 3 | 无提交 / 0 |
| r1 | 100 | 0 | 0.001038072 | 3 | 无提交 / 0 |
| r2 | 100 | 0 | 0.001106540 | 3 | 无提交 / 0 |

这两拍仅覆盖初始化和首运准入。四次 ARM、固定底座非零离站、运输接续、扫描保持均未到达；实际 ARM 关节弧峰速、运动参考位置/姿态峰差、最终扫描误差、稳定窗口及分段耗时均无样本。ARM 和 departure 合同已冻结为原点到点合同，其现场启动事件均为零。原 Scanner 2 mm / 0.25°、最大实际关节速度 0.01 rad/s、连续 121 样本和约 1 s 跨度，以及弧 +120 +1080 拍额度均保留。

实际两次整队几何检查及一次相邻实测、一次名义、一次一步预测均通过；相邻检查使用 full_diagnostic 编码，三机各自的三个离散构型均含法兰与 Scanner 外壳的工件形状对。禁止接触峰值实测 **0 N**，阈值 0.1 N。这些源无法给出任何运输、定位或离站全程净空。[几何编码与形状对](../../../../../../../../logs/scan_assignment/s2_b_r6_h_native_force_full_acceptance/acceptance_facts.json)

完成、真实扫描、WORLD 点云、正常 OFF、Authority Complete、精确交付、Camera 退役和 adapter 退役均为 **0/4**，Terminal ACK=**0**。业务 `capture/` 无 RGB、深度、PLY 或 metadata 原件可重开。相机初始化 warmup 不计扫描。账本只有实际外部分配 source 行，on_policy=false，HAPPO 更新 0；已结算 D12 为 0，结算区间 0 s，奖励项空和为 0。完整 episode 奖励、终态 ownership 和 makespan 均未建立。[业务账本](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/launch01/attempt_01/episode_000/nearest_reward.jsonl)

| 时间口径 | R6-H 实际前缀 | R4 已验收完整基线 |
|---|---:|---:|
| 业务仿真时间 / 业务 Physics 间隔 / D12 | 0 s / 0 / 0 | 225.9 s / 27108 / 2259 |
| 含启动观测的 Physics 间隔 | 2 | 27110 |
| 完整 makespan / 完整总奖励 | 未建立 / 未建立 | 225.9 s / 3.0964 |
| Native owned 墙钟 | 31.937 s | 35045.828 s |
| 单遍独立审阅墙钟 | 8.656 s | 9563.953 s |

本次 Native 与审阅合计 40.593 s。R6-F 的 5.541667 s 属于受控 r1/t1 局部定位。H 未形成可与 R4 配对的完整运输、定位、离站或交付区间，整体提速比例不可计算。[R4 完整业务事实](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/acceptance_facts.json)

## 独立审阅与关闭

正式消费者一次顺序解码 **477 行、7,379,825 字节**，SHA-256 为 `1144adf898d5bde56b910451171eb0080178280c004100d88c9c12344464be0c`。RAW_PREFIX=PASS，INDEPENDENT_SEMANTICS=PREFIX_ONLY，PHYSICAL_STOP=STOP_UNCONFIRMED。数值、物理 owner、业务、handoff、交付消费者对实际前缀无审阅错误。[单遍独立结果](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/launch01/attempt_01/s2_natural_independent_review.json) · [同遍首错复算入口](../../../../../../../../logs/scan_assignment/s2_b_r6_h_native_force_full_acceptance/review_prefix.py)

Timeline.stop 已调用并返回；随后调用 App.close，STOPPED 事件在该调用后被观察到。source_cleanup=OBSERVED。关闭资格检查时尚未观察到所需 STOPPED 回调上下文，Camera release 未执行，private cleanup=NOT_EXECUTED，App.close 的 Python 返回为 NOT_OBSERVED。子进程 PID 33908，退出码 0；父监督器返回 1，owned tree 正常清空，未强杀，残留 PID 为 0。资源关闭按部分执行记录。[关闭时间线](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/launch01/attempt_01/episode_000/entry_trace.jsonl) · [资源与首错汇总](../../../../../../../../logs/scan_assignment/s2_b_r6_h_native_force_full_acceptance/acceptance_facts.json) · [owned-job 回执](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/launch01/attempt_01/owner.json)

建议人工审阅**首运量化余量与正常初态实测 AGV 残余速度的预算关系**。当前材料已足以复算拒绝原因；两个源不足以确定残余速度的动力学成因。本轮未改变执行输入或控制代码，没有安排复测。[阶段状态与人工提交清单](S2_EXECUTION_LAYER_MILESTONE_CLOSURE_AND_COMMIT_READINESS_REPORT.md)
