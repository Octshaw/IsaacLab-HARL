# S2-B-R5-A-R1 · 速度限制一致性与代表性局部 Native 复测

**A 取得接近 30°/s 的真实运动证据。502 个关节运动间隔全部配对，J6 实测峰值 29.71°/s，参考峰值 29.97°/s。** 完整短测窗口未通过：末端保持配对了 112/120 拍，PLAY 时间耗尽，末笔缺少下一拍的完整反馈。B 完成有实质提速的局部候选核算，未启动 Native。R4 继续保留原低速验收口径。[前轮基线与修复记录](M3_N4_S2_B_R5_A_SPEED_CONFIGURATION_AND_BOUNDED_NATIVE_MOTION_CHECK_REPORT.md)

## 冻结输入与执行顺序

本次只启动了 A。r1 起点来自 R4 已审阅的公共源边界 14521，终点采用同一条六轴离站弧的已存非零端点，最长位移在 J6，为 1.1669359 rad。r0、r2 在对应历史位姿停放。STOPPED 阶段按实测姿态构造受控静止起点，将初始速度设为零以适配静止起止时间律。PLAY 后 q、dq、三个底座运动通道及 effort getter 均由真实 Native 边界获取。历史读取仅涉及既有索引、相关局部记录和几何上下文。[冻结输入与切片身份](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/launch01/frozen.json)

从最终落盘文件重建的 646 个参考与冻结前逐项一致。CPU 负对照重现原第 5 拍计数失败；使用已修复的释放边界交接后，原 4 拍初始化保护下可计 1 拍初始化、646 个测量间隔。子进程核对实际导入路径和运行源码哈希；交接函数与 R5-A 修复版一致。两个 R4 基线配置哈希、32 项冻结资产清单均相符。[CPU 与全部计划拍数](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/launch01/cpu.json) · [子进程读取的源码及配置](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/launch01/attempt_01/loaded_inputs.json) · [版本对照](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/source_identity.json)

## 实测结果与首错

| 已执行相位 | 计划 / 已配对间隔 | 配对模拟时间 | 首末源墙钟 | r1 实测结果 |
|---|---:|---:|---:|---|
| 静止初始化保持 | 24 / 24 | 0.2000 s | 27.859 s | 此段最大轴速度 0.12267 rad/s，运动峰值另计 |
| A 固定底座运动 | 502 / 502 | 4.1833 s | 714.438 s | 参考峰值 0.523029 rad/s，J6 实测峰值 0.518489 rad/s；在参考峰值对应的下一拍实测 0.517858 rad/s |
| A 末端保持 | 120 / 112 | 0.9333 s | 185.500 s | 已提交 113 笔保持命令/机。完整保持样本最大轴速度 0.262108 rad/s，最后样本 0.151847 rad/s |
| B 运输 | 0 个实测间隔 | 0 | 0 | 中间候选峰值 0.12857 m/s 为 CPU 结果；B 的 Native 实测范围为空，1 m/s 未验证 |

A 的关节参考加速度上限为 0.4 rad/s²，实际生成峰值 0.384983 rad/s²。J6 在第 270 个物理边界达到 29.7072°/s，冻结参考峰值 29.9674°/s。运动期间最大轴位置跟踪误差出现在 J3 第 476 拍，为 0.17518 rad（10.04°）；最大轴速度跟踪误差 0.21167 rad/s。末端第 639 拍最大轴位置误差仍为 0.07265 rad（4.16°）。近目标速度已实测，端点精度和达稳尚未取得通过证据。全段未调参或追加补偿。[逐拍数值、相位与配对](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/launch01/attempt_01/motion_review.json)

目标计划为 647 个公共源边界。实际公共源为 1–639，第 640 拍有 pre/post 和 r0 的部分原生读取。首错是 `m2_current_boundary_handoff / M2_HANDOFF_NOT_ESTABLISHED`：930 s PLAY 硬期限为 763595.406，交接判定发生在 763595.437，此时可用等待为 0 s。前一个已完成的等待为 1.578 s。因此这次首错发生在 PLAY 预算截止处；旧第 5 拍计数错误未再出现。[原生首错](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/launch01/attempt_01/native.json) · [截止时钟及第 640 拍残留 getter](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/timing_review.json)

启动时用 R4 历史吞吐预测 647 拍加预留约 956.39 s，单次 owned 冻结 1050 s，其中 PLAY 上限 930 s。本次 638 个完整源间隔平均 1.45423 s，末 120 个平均 1.64858 s，p95 为 1.703 s。收尾后已对该局部入口修正预算估算：取 1.71 s/边界，并显式计入末笔反馈、原 W8 交接及 120 s 启动/收尾余量。同样长度的 CPU 复算得到 PLAY 1115 s、owned 1235 s。修复后验证到 CPU；该估算不构成耗时保证。[运行版至预算修复差异](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/launch_to_budget_repair.diff) · [修复后计数与预算](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/timing_review.json)

本轮一次 App 含启动与退出共 962.016 s，工程复测 0 次，剩余 837.984 s。B 候选需要 24 拍保持、595 个运动间隔、原起包和重复终点、30 拍停车保持及最后一拍反馈，共 653 个公共边界。即使用较快的 R4 吞吐估算，单是物理边界已需 844.15 s，加预留则为 964.15 s。未启动 B，也没有用另一次短保持补写 A 的跨运行反馈。

PID 49340 自然退出，退出码 0，Windows Job 未强制终止，剩余 PID 为 0。观测到 stop intent、STOPPED 事件和 source cleanup。失败收尾记录把本次显式 Timeline.stop 与 App.close 两项操作标为 `NOT_EXECUTED / OWNER_ACTIVE_OR_ORIGINAL_SOFT_DEADLINE`，两者的调用返回均无观测。独立物理停止状态记为 UNKNOWN。[原始资源处置](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/launch01/attempt_01/result.json) · [owned 进程账本](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/launch01/attempt_01/owner.json)

## 独立短日志审阅

消费者读取本轮 187,046,261 字节 Journal，逐拍重建实际 getter、六轴映射、参考、PD 和重力合成请求。三机的 18 个原生轴速上限均为 0.8000000119 rad/s，软件实际保护均为 0.85 rad/s，隐式刚度和阻尼全零。三机合计 1,917 笔 effort 提交均有同拍 getter，1,914 笔有完整下一拍反馈。各机第 639 拍的末笔共 3 笔未配对；第 640 拍 r0 的部分原始 getter 不足以完成这项配对。写入失败 0，裁剪轴次 0，请求绝对峰值 132.29216 Nm，原生重力与独立模型最大轴差 0.0001232 Nm。**仿真器实际驱动力矩为 UNKNOWN。** [独立复算与末笔清单](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/launch01/attempt_01/motion_review.json)

实际、名义、预测几何各重算 639 次，相邻实测几何重算 638 次。已覆盖样本中禁触力峰值 0 N，三机最大挂载偏移 0.02155 mm、旋转误差 1.7492×10⁻⁶ rad。A 运动期间 Carrier 位移和原生 twist 均为零，r1 root 与 AGV 的实测线速度峰值均为 0.0004444 m/s。三机各有一条第 2 拍静止初始化的线加速度模型诊断。最后一个完整 r1 样本在定位相位的运输包络诊断为 **未包含**，因此该实测姿态也不能作为已通过包络检查的 B 起点。Camera 业务保持 OFF。[原生前缀与状态](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/launch01/attempt_01/motion_status.json) · [短 Journal](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/launch01/attempt_01/probe_trace.jsonl)

## 限值沿革与作用对象

| 限制、单位 | 来源及生效阶段 | 本轮处理与依据 |
|---|---|---|
| Carrier 平移 0.1 m/s | 10 月 10 日无轮底座设计的工程候选，未经硬件标定。原编译器检查 WORLD 包及其冻结挂载映射；原生相邻样本检查 root 链接原点的三维速度范数和每拍平移量。R4 Layout-B 为跟踪、同点 FD 和坐标误差留量，规划上限 0.0834666 m/s | R4 默认值保留。B 的离线候选取局部参考上限 0.13 m/s、拟用实际线速度保护 0.15 m/s；按同一 Layout-B 公式可用参考上界 0.1334666 m/s。本轮 Native 仍用原底座保护。未来若启用该候选，需在活动运输区间同步接入线速度和对应每拍平移上限，保留原速度分辨率 5×10⁻⁶ m/s |
| 平移加速度 0.1 m/s² | 同一历史工程候选，在编译阶段约束参考及量化包。原生比较用相邻同点速度增量除以 h，对应比较值 0.1012 m/s²，含两端速度分辨率 0.0012 m/s²；正式协议还按准入和相位区分模型诊断与硬检查 | 离线候选保持输入上界 0.1 和独立的运输实测比较口径。R5-A 的 0.04 是给 8 m 全域 float32 误差预留空间的连续参考选择。B 在确定坐标和挂载的 0.34 m 局部段取 0.08，逐包计算的加速度输入上界为 0.086924 m/s² |
| yaw 0.15 rad/s、0.3 rad/s² | 历史底座参考与实际角运动检查 | 保留最短角转向、起停以及原角速度、角加速度比较值。平移与 yaw 分别计算时长 |
| 六轴参考 π/6 rad/s、0.4 rad/s²；PhysX 0.8 rad/s；软件实际 0.85 rad/s | R5-A 共用关节候选，三个环节依次约束参考、原生关节和实际 dq | 由一条五次时间律生成 q、dq、ddq；三机共用完整精度原增益、命名六轴重力 getter 与 IdealPD。PD 与一份重力合成后统一限幅 [100,300,120,60,30,30] Nm。A2 的 0.035 rad 累计命令差保护只用于原位置通道 |
| PoseMonitor 0.25 rad/s 异常保护 | 正式方案 C 的离站段及首次到位前，每个已提交且有下一拍反馈的定位运动间隔均调用 observe。它先检查最大轴实测速度，然后才判断是否进入终端达稳时间窗。运输持姿和空闲维持走不同分支 | 相同第一拍 CPU 输入，0.249 rad/s 得到 RUNNING，0.251 rad/s 触发 PHYSICS_GUARD。局部夹具由实际样本保护 0.85 rad/s 和几何检查直接监控，未调用正式扫描监视器。保留正式默认值与 0.01 rad/s 达稳、2 mm 和 0.25° 到位阈值；正式定位若选高速模式，需要显式协调两个速度保护 |

[工程候选原始定义](../../202610/20261010/CR12_WHEELLESS_MOBILE_BASE_FEASIBILITY_AND_MINIMAL_INTEGRATION_PLAN.md) · [历史加速度溯源](../../202610/20261021/CR12_ACCELERATION_CONSTRAINT_REVIEW_AND_REVISION_PLAN.md) · [共同相位与监视器调用](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [PoseMonitor](../../../../../../../../scripts/environments/_cr12_pose_control.py) · [Layout-B 速度余量](../../../../../../../../scripts/environments/_cr12_planning_speed_margin_policy.py)

## Carrier 时长、包差分与原生反馈

所有时长以秒计。对静止起止曲线分别计算 1.875·位移/速度上限和 √((10/√3)·位移/加速度上限)，取平移、yaw 四项中的最长值，向上取整到 120 Hz。两段都由平移加速度决定时长。

| 局部参考 | 平移速度项 | 平移加速度项 | yaw 速度项 | yaw 加速度项 | 离散运动时长 |
|---|---:|---:|---:|---:|---:|
| 上轮 0.035 m、0.009944 rad | 0.065625 | 2.247624 | 0.124299 | 0.437460 | 270 拍，2.250000 |
| 本轮候选 0.34 m、0.096598 rad | 4.903846 | 4.953523 | 1.207478 | 1.363464 | 595 拍，4.958334 |

在 B 候选的连续参考上，AGV 平移速度和加速度峰值为 0.1285714 m/s、0.0798448 m/s²；计入旋转挂载偏移后，Carrier 解析导数在采样网格的峰值为 0.1285710 m/s、0.0798447 m/s²。float32 WORLD Carrier 包差分给出 0.1285745 m/s、0.0807539 m/s²；同包映射到 AGV 后为 0.1285742 m/s、0.0807537 m/s²。

每轴按所在坐标的半 ULP 计算位置误差 ε。相邻三包二阶差分的轴向误差界为 (εᵢ + 2εᵢ₋₁ + εᵢ₋₂)/h²。本段 XYZ 上界分别为 [0.0068665, 0.0017167, 0.0001073] m/s²，实算差分误差峰值为 [0.0062329, 0.0016687, 0] m/s²。冻结挂载的转动偏移单独计入上界。此界只解释位姿包的数值差分；原生 root、AGV、Carrier 的线速度取各自原生通道，实际加速度保留逐拍原始 Δv/h。

上轮静止初始化第 1→2 拍，r1、r2 的 root 链接原点实际 Δv/h 范数分别为 0.157599、0.128437 m/s²，各自 AGV 通道复算相同，Carrier 两拍速度均为零，未发移动包。这两项是静止伺服启动时的原生速度变化，按该相位记录为模型预算诊断。具体动力学成因未辨识。[逐轴误差、原生向量与时长](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/carrier_limits.json) · [计算入口](../../../../../../../../scripts/environments/audit_cr12_bounded_carrier.py)

完整关节轨迹、三机并发运动、扫描交付及实体硬件性能均未在本轮验证。运行源码、修复后代码和离线候选分别记录。[本轮相关代码差异](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/related_source.diff) · [Carrier 离线候选配置](../../../../../../../../scripts/environments/configs/cr12_bounded_carrier_intermediate_v1.json)

北京时间 10:08:45 保守起算，10:40:45 独立审阅封存，含源码核对、CPU、Native、审阅与报告的总墙钟约 **32 分钟**。本轮未执行 Git 写操作。[累计预算与结束状态](../../../../../../../../logs/scan_assignment/s2_b_r5_a_r1_representative_motion/closeout.json)

`FULL_M3N4_NATIVE_NOT_STARTED` · `TRAINING_NOT_STARTED` · `NO_AUTOMATIC_FOLLOWUP_JOB`
