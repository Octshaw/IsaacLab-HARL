# S2-B-R6-B · 纯原生隐式 Acceleration Drive 接入与 r1/t1 局部 Native 验证

2026-11-28。**选择 C。纯原生驱动实际生效，r1/t1 定位超时。** 在三组共同覆盖的前 58.59% 名义关节弧内，Scanner 跟踪峰差从快速显式 PD 的 **231.714 mm / 20.594°** 增至 **1154.725 mm / 90.580°**。本次越过了历史接触进度，原生禁止接触力峰值为 **0 N**。到原定位额度结束，Scanner 距固定目标仍有 **398.519 mm / 49.712°**。保留 R4 低速 4/4 基线。

| 本轮决策问题 | 核验结果 |
|---|---|
| 漏掉的工件形状对是否修复？历史首次阻断在哪？ | 已补齐。正式、局部和独立审阅复用同一检查。历史源 6930 一步预测中点的外壳无法证明满足原分离裕量，修复会阻断下一笔提交。到源 6932，实际和预测终点的外壳源几何均已相交。 |
| 三机实际用了哪种驱动？是否存在第二条 effort 路径？ | 18/18 原生 drive type=2，K/D=144/24，六轴使用原批准的完整力矩帽。唯一关节命令 owner 只提交 q/dq 双目标。初始化和每笔下一拍反馈的外部 actuation getter 均为零。 |
| 跟踪、小幅参考轴及回摆是否改善？ | 共同前缀的 Scanner 偏差显著增大，J4 参考最大位移 0.1170 rad，实际偏离起点最多 1.0217 rad。端点末段运动已很小，仍有大幅固定目标偏差。快速显式历史在弧中中断，缺少可配对的端点回摆。 |
| 工件净空是否可验证？ | 实际、相邻、名义及一步预测检查均通过。在与历史 k=249 相近的进度，本次实测外壳到源工件三角面的距离为 259.34 mm。 |
| 运动、保持及停稳用了多久？ | 真实入口生成 424 拍、3.53333 s 参考。随后保持 10.00000 s，在 k=1624、累计 13.53333 s 触发 TIMEOUT。连续 121 样本的原稳定窗口未建立，停稳完成时间未观测到。 |
| 是否已证明应增加重力补偿？ | 持续受载偏差与缺少重力前馈相容，但本次在运动早期也产生大幅误差。现有结果不足以推断单份补偿可恢复在途跟踪或完成定位。实际驱动力矩、饱和状态均为 UNKNOWN。 |

[版本化纯原生配置](../../../../../../../../scripts/environments/configs/cr12_pure_native_acceleration_v1.json) · [冻结输入及源码身份](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/launch01/frozen.json) · [独立审阅](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/launch01/attempt_01/motion_review.json) · [三组数值对照](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/comparison.json)

## 1. 工件形状对与历史定向回放

新检查使用实际 link_6 的两个命名碰撞体 `link_6_collision/mesh`、`scanner_collision/mesh`，对照 `/World/Workpieces/AircraftSkinWithFrame/Mesh`。沿用组合后的 collider-to-body 顶点快照，乘以各机器人的刚体 WORLD 位姿。工件沿用同一 OBJ 身份、烘焙变换、Vec3f 顶点和全部实际三角面。共享入口对每台机器人检查当前实测位姿以及原有 FK 中点、终点；各入口据此检查相邻实测、名义候选和一步预测。新日志保留形状路径、网格身份、分离证据及细化结果。旧日志按原有几何版本回放。[共享队列几何入口](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) · [末端与工件检查](../../../../../../../../scripts/environments/_cr12_workpiece_pairs.py) · [现有分区与粗筛](../../../../../../../../scripts/environments/analyze_cr12_surface_domain.py)

粗筛沿用原分区盒、轴向投影、两形状原 WORLD 裕量及原数值容差。粗筛无法证明分离时，使用外壳凸包与邻近真实三角形的 Minkowski 差支持平面区分细化分离、源几何相交和分离证据不足。后两种结果均在下一笔 setter 前停止，日志保留区别。原 0.1 N 禁止接触阈值独立生效。所有几何结论仅覆盖检查到的离散构型。

| 历史回放 | 结果 |
|---|---|
| R4 低速成功 r1/t1 | 4,501 个入口及实际样本，4,500 笔定位命令。实测、现有相邻区间中点/终点、名义及预测检查均通过；历史 Native 成功结论保留。 |
| 快速显式，源 6930 | 首次阻断在预测中点。Scanner 外壳相对原分离裕量的支持间隙约 −2.417 mm，状态 NOT_ESTABLISHED。此数值不能解释为实际穿透深度。此时已消费定位间隔 247，下一笔命令本会进入间隔 248。 |
| 快速显式，源 6932–6933 | 源 6932 的实际和下一拍预测终点均复现 SOURCE_INTERSECTION，法兰仍可分离。未包含新增形状对的旧消费者在 6930、6932 均通过。历史源 6933 的 276.547 N 是其后独立记录的 Native 接触。 |
| 共享入口及同伴 | 在同一 6930 边界调用正式和局部几何入口，均返回同一外壳和工件身份及阻断原因；回调级替身证明目标 setter 调用次数为 0。快轨紧凑文件只存活动机器人逐拍姿态，另按原索引读取快轨接管附近 161,444,669 字节，核对两台同伴的实际与候选构型，均可分离。 |

[低速回放](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/slow_geometry.json) · [快速回放及 6932 细化](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/fast_geometry.json) · [同伴与真实入口回放](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/team_geometry.json) · [提交顺序 CPU 检查](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/check_candidate.py) · [历史接触诊断](M3_N4_S2_B_R5_B_R5_R1_T1_CONTACT_DIAGNOSIS_AND_CONSERVATIVE_MOTION_ASSESSMENT_REPORT.md)

## 2. 唯一候选与实际运动入口

局部工厂显式选择纯原生配置。STOPPED session layer 的三机六轴使用 angular acceleration，按本机写入约定仅换算一次角增益；实际 Tensor 读回均为 144 s⁻²、24 s⁻¹，驱动帽按 J1→J6 为 [100,300,120,60,30,30] Nm，轴速上限 1.92 rad/s。原重力实读 9.8100004 m/s²，GPU/TGS、120 Hz、原 solver 配置。ωₙ=12 rad/s、ζ=1 是名义设计值。参考沿用 100°/s、0.7 rad/s²、实速保护 2.00 rad/s。三机实测速率峰值为 1.83911 rad/s。

按源 6683 的原任务、Station、主 IK 种子和固定 WORLD 目标建立一次局部实验。STOPPED 恢复三机 q/dq、Carrier/AGV 姿态和可取的 root COM 速度，初始角目标用真实记录 q、目标速度为零。所缺的 root twist 从同一索引入口定向取回。PLAY 后由第一拍实测绑定 ActualStartReference：与历史入口相比，r1 最大轴位置差 0.000634 rad、速度差 0.12136 rad/s、基座位置差 0.01149 mm、Carrier 位姿差为零，IK 终点最大轴差 0.00004542 rad。新弧比历史少 1 拍。初始速度、驱动机制、增益语义和重力处理均影响对照，历史求解器缓存未恢复。

原 station/IK → 同步 quintic → 原生位置与解析速度目标 → 下一拍实际 q/dq 和 Scanner WORLD。运输未启动，r0/r2 全程持姿。每一笔双目标均记录 owner、命令 ID、Physics 步和两个 setter/getter；底层调用逐个返回，第二个 setter 故障的 CPU 注入保留第一个的读回。正常 PLAY 中没有关节状态重置。软件 PD、外部重力、力矩预算拆分及 A2 DLS/积分均未参与命令生成；零外部 effort 由 getter 逐笔核对。实际驱动力矩与饱和时间缺少独立观测。[局部工厂与真实入口](../../../../../../../../scripts/environments/run_cr12_pure_position.py) · [共享配置与 owner](../../../../../../../../scripts/environments/_cr12_formal_servo.py) · [双目标事务](../../../../../../../../scripts/environments/_cr12_native_position_servo.py) · [CPU 放行回执](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/launch01/cpu.json)

## 3. 运动结果

| r1/t1 方案 | 生成参考 | 已观测 Scanner 跟踪峰差 | 真实结果 |
|---|---:|---:|---|
| R4 低速显式 | 4,260 拍，35.500 s | 2.435 mm / 0.222° | 37.500 s 完成原稳定窗口 |
| 历史快速显式 | 425 拍，3.54167 s | 231.714 mm / 20.594° | 249 个完整反馈，2.075 s；第 250 个边界部分读数出现禁止接触 |
| 本次纯原生 | 424 拍，3.53333 s | 1154.725 mm / 90.580° | 全部 1,624 个反馈；13.53333 s 超时，末端稳定计数 0 |

三组的上述峰值也均落在前 58.59% 的共同运动范围。共同范围各取实际样本，低速 2,495 拍、快速显式 249 拍、纯原生 248 拍。图按归一化弧进度作图；数值文件还保留每组自己的物理时间、同一经过时间的前缀及 101 个共同进度点的插值对照。插值只用于绘制或对齐，验收全部使用真实样本。

![共同关节弧进度下的 Scanner 位置姿态误差和 J2、J3 有符号跟踪误差](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/common_progress.png)

下表为共同范围内的最大绝对误差处的**带符号值**（实测减已消费参考）。各列按各自峰值所在物理拍取值。最后两列给出从纯原生实际起点算起的最大参考和实际位移，以辨认参考很小的轴。

| 轴 | 快速显式 Δq (rad) | 纯原生 Δq (rad) | 快速显式 Δdq (rad/s) | 纯原生 Δdq (rad/s) | 纯原生参考位移 (rad) | 纯原生实际位移 (rad) |
|---|---:|---:|---:|---:|---:|---:|
| J1 | −0.01619 | +0.01826 | +0.03471 | +0.08708 | 0.01139 | 0.02197 |
| J2 | −0.06003 | +0.46601 | +0.13323 | +0.81599 | 0.97090 | 1.28999 |
| J3 | −0.19806 | +0.70405 | +0.22393 | +1.09895 | 0.33485 | 0.78237 |
| J4 | −0.19075 | +0.99508 | −0.22831 | +1.80430 | 0.11702 | 1.02166 |
| J5 | −0.07263 | +0.29251 | +0.18224 | +0.53979 | 0.99320 | 0.70069 |
| J6 | −0.08157 | −0.70923 | −0.24372 | −1.55770 | 0.65542 | 0.54453 |

J4 的非期望运动尤其明显。完整纯原生段中，J5 的带符号峰差进一步达到 +0.41057 rad。参考弧结束时 Scanner 对固定目标仍偏离 410.969 mm / 51.261°。之后 10.000 s 的关节位置峰峰值，J1→J6 为 [0.00103,0.00786,0.01327,0.00799,0.01675,0.01603] rad。最后 121 个样本的 WORLD 位姿达到读回精度下的平台，位置误差 398.519 mm、姿态误差 49.712°，这段最大实速 0.0035493 rad/s。末段主要问题是持续受载偏差，前段还存在严重动态误差。原资格仍为 ≤2 mm、≤0.25°、最大实速 ≤0.01 rad/s、连续 ≥121 样本且跨度 ≥1 s；旧在途 divergence/no-progress 仅作诊断。[六轴真实时钟、目标与反馈数组](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/pure_paired.npz) · [完整范围与共同范围对照](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/comparison.json)

**净空。** 包括入口的 1,625 个实测构型全部有正的分离证据。对采样最小源几何距离，外壳的保守下界为 0.624 mm、上界为 96.030 mm；法兰分别为 252.941 mm、396.720 mm。上界取自相应见证构型的真实源三角面距离，不能用作全程最小值。在历史 k=249 对应的相近进度，本次法兰和 Scanner 外壳分别为 467.976、259.343 mm。全队原生禁止接触力最大读数为 0 N。实际轨迹远离了本应跟踪的参考，保住工件净空也没有取得扫描所需的到位精度。

## 4. 独立复核、资源收尾与适用边界

独立消费者顺序读取 **495,883,519 字节**新 Journal，完成 1,625 个三机源边界、4,872 笔逻辑提交和 4,872 笔下一拍反馈配对，未配对 0，部分目标写入失败 0。重算 1,625 组当前实际、1,624 组相邻实测、1,624 组名义、1,624 组预测检查。原 W8 和 soft_resource_wall 保留。原首错为 k=1624 的 TIMEOUT，绝对 Physics 源为 1625；第一个实际起点源为 1，故相对定位时长为 13.53333 s。Camera 业务 OFF，业务转换及 Carrier 提交均为 0，无扫描交付、奖励或训练。[独立消费者](../../../../../../../../scripts/environments/review_cr12_bounded_motion.py) · [Journal 及完整配对、参数与稳定窗口回执](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/launch01/attempt_01/motion_review.json)

一次 App，工程复测 0 次。Timeline.stop 调用及返回均记录，随后观察到 STOPPED。故障收尾在原主线程清理资格采样时尚未观察到 STOPPED 回调完成，因此三台 Camera 的显式 release 没有执行，private source cleanup 为 NOT_EXECUTED；外层 source_cleanup 记录为 OBSERVED。App.close 已调用，其 Python 返回为 NOT_OBSERVED。子进程 PID 16836 自然退出，exit code 0，owned-tree 剩余 PID 为空，owned 墙钟 1,842.203 s。[关闭事件](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/launch01/attempt_01/entry_trace.jsonl) · [各清理消费者](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/launch01/attempt_01/result.json) · [进程树回执](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/launch01/attempt_01/owner.json)

启动前定向 CPU 检查验证了实际工厂、18 个 session 驱动属性、原参考逐值、乱序列映射、第二个 setter 故障、反馈配对和提交前几何阻断。既有显式伺服回归 4 项通过，冻结的 32 项资产哈希全部复核一致。运行端代码与启动冻结一致；补充独立读回及出图时调整了三份审阅代码，原版本按 SHA 保存在本机证据目录，独立审阅另存实际审阅器 SHA。正式默认、R4 及 R8 配置保留。受忽略规则管理的日志、图和快照只在本机证据目录。本轮按一个有效物理结果结束。[身份与资源复核](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/verification.json) · [启动时源码](../../../../../../../../logs/scan_assignment/s2_b_r6_b_pure_native_acceleration/launch01/producer_sources) · [历史 4/4 对照](../20261127/M3_N4_S2_B_R4_STANDARD_SERVO_RUNTIME_INTEGRATION_AND_NATIVE_ACCEPTANCE_REPORT.md)
