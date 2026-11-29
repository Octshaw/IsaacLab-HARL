# S2-B-R6-E · 无臂节重力的纯原生 Force Drive 同参考比较

**结论 A。推荐将本次 Force Drive＋mounted C1 公共增益、仅臂节关闭重力的配置，作为等待另行授权的完整 r1/t1 局部定位唯一候选。** 一次 Native 完成与 R6-D 逐值相同的 540 拍参考；18 轴 Force、增益、原限力和重力范围均由真实 getter 核实。

固定持姿保持在微米量级。第二周期 Scanner 位置 RMS 从 32.847 降至 6.302 mm，J2/J3 滞后从 77.27°/128.07° 降至 11.57°/7.85°，J4 摆幅减少约 86%。返回保持末拍误差降至 0.639 mm / 0.075°。仍有约 21% 的振幅放大，固定参考 J1 摆幅增大。证据支持一次更完整的定位验证；正式执行继续保留 R4，本轮到此停止。

## 候选依据与实际加载

唯一候选复用历史 mounted C1 的 Native 实测增益。历史初筛的冻结配置与按关节名重排的实际 getter 在 J1–J6 逐项相等。早期固定底盘的 J4 刚度为 200 Nm/rad，mounted C1 两份记录均为 300 Nm/rad。本轮的参数依据限于已做过的 mounted 保持、小步和局部正弦；不将其归为厂家伺服参数。历史 A2 还使用 DLS 和累计位置修正，其长程结果有不同的执行条件。[C1 冻结输入](../../../../../../../../logs/scan_assignment/20261124_cr12_phys_r8_full_arm/01_c1_screen/frozen.json) · [C1 历史 Native 读回](../../../../../../../../logs/scan_assignment/20261124_cr12_phys_r8_full_arm/01_c1_screen/attempt_01/r8_response.json) · [R6-A 历史对照](M3_N4_S2_B_R6_A_NATIVE_IMPLICIT_JOINT_SERVO_ASSESSMENT_AND_MINIMAL_INTEGRATION_DESIGN_REPORT.md)

| J1–J6，三机共用 | R6-E 首笔提交前的实际读回 |
|---|---|
| angular drive type | 18/18 为 Force，Tensor 类型 1 |
| stiffness，Nm/rad | 200 / 4000 / 2000 / 300 / 1000 / 150 |
| damping，Nm·s/rad | 20 / 550 / 166 / 12 / 37 / 7 |
| maxForce，Nm | 100 / 300 / 120 / 60 / 30 / 30；历史 C1 的帽为 20 / 150 / 60 / 10 / 10 / 5 |
| 轴速与实速保护 | 原生六轴 1.919999957 rad/s，实速保护 2.00 rad/s |
| 外部 effort | 初始化按机清零并读回；正常提交只写位置和速度目标 |

实际工厂在 STOPPED session layer 选择 angular force，写 USD 增益时乘 π/180 一次。CPU 使用三份真实资产引用核对全部 18 轴的角驱动属性，Native 启动后读取 SI 数值。沿用原双目标 owner，未接入软件 PD、重力补偿、DLS、积分或 35 mrad 命令间隙保护。[版本化诊断配置](../../../../../../../../scripts/environments/configs/cr12_native_force_arm_gravity_disabled_v1.json) · [CPU 属性核对](../../../../../../../../logs/scan_assignment/s2_b_r6_e_native_force_gravity_disabled/controlled/cpu.json) · [逐机参数与首帧对照](../../../../../../../../logs/scan_assignment/s2_b_r6_e_native_force_gravity_disabled/initial_comparison.json)

## 同参考、重力及比较范围

从 R6-D 的已配对记录读取 r1 的两个 540×6 数组，位置在前、解析速度在后，按小端 float32 编码。参考 SHA-256 为 `6066fe4520a751e7ec04da519858519261ec3eec782e070420da82771c918bde`。独立停车位与 STOPPED 初态沿用历史冻结值。r0/r2 从各自首次真实反馈持姿。与 R6-D 首帧相比，r0/r1/r2 最大轴差分别为 0.00001033 / 0.00000875 / 0.00000925 rad，速度差为 0.001462 / 0.001334 / 0.001441 rad/s。指标按实际消费目标后的下一边界计算，两组采用同一物理时钟口径和同一 Scanner 位姿计算。

R6-D 的选择器按六个转动关节的父子刚体解析三条运动链。在每台机器上，仅 link_1–link_6 的 disableGravity 为 1，包含固定并入 link_6 的 Scanner。AGV 和 Carrier 的后端标志为 0，升降、固定基座和挂载关系保持原设置。后端全局重力为 [0, 0, −9.81000042] m/s²。与 R6-D 比较的 21 个 articulation 刚体质量、质心及完整惯量读回一致，三机的 link_6 各为 3.652558804 kg。保留 GPU/TGS、120 Hz、原求解迭代设置和每次迭代施加外力的配置；未更改磁盘资产。独立消费者以序号 137 的重力回执及此前三机驱动读回核对序号 265 的首笔提交。[USD 组合属性](../../../../../../../../logs/scan_assignment/s2_b_r6_e_native_force_gravity_disabled/controlled/attempt_01/gravity_usd.json) · [Native 重力读回](../../../../../../../../logs/scan_assignment/s2_b_r6_e_native_force_gravity_disabled/controlled/attempt_01/gravity_native.json) · [R6-D 对照](M3_N4_S2_B_R6_D_ARM_GRAVITY_DISABLED_NATIVE_ACCELERATION_RESPONSE_COMPARISON_REPORT.md)

T1 为 2 s 固定目标，T2 为 J2/J3 各以 0.012/0.014 rad 半振幅进行两个 1 Hz 周期，T3 为返回固定目标后保持 0.5 s。角度与相位表中的正滞后表示实测响应落后。该比较同时改变驱动类型和与之对应的物理增益，归因仅限两套完整配置。关闭臂节重力会改变支撑、挂载与接触反力；真实工业机器人的动力学、能耗、负载能力及补偿精度超出本次试验。实际隐式驱动力矩与实际饱和状态均为 UNKNOWN。

## 同时钟动态响应

| 同参考指标 | R6-D Acceleration 576/72 | R6-E Force mounted C1 |
|---|---:|---:|
| T1 最后 0.5 s Scanner RMS，mm / ° | 0.00423 / 0.00035 | 0.00192 / 0.000074 |
| 全段 Scanner RMS，mm / ° | 20.858 / 1.665 | 4.002 / 0.271 |
| 全段 Scanner 峰值，mm / ° | 49.635 / 3.967 | 8.936 / 0.606 |
| T2 第二周期 Scanner RMS，mm / ° | 32.847 / 2.629 | 6.302 / 0.427 |
| J2 / J3 第二周期振幅比（理想值 1） | 0.644 / 1.758 | 1.209 / 1.213 |
| J2 / J3 第二周期相位滞后，° | 77.27 / 128.07 | 11.57 / 7.85 |
| J2 / J3 第二周期去均值跟踪 RMS，rad | 0.00903 / 0.02478 | 0.00258 / 0.00259 |
| 固定参考 J1 / J4 / J5 / J6 第二周期峰峰摆幅，mrad | 3.645 / 42.365 / 27.573 / 8.339 | 8.992 / 6.001 / 2.777 / 1.991 |
| T3 返回保持 J4 峰峰摆幅，rad | 0.02722 | 0.00311 |
| T3 r1 最大轴速峰值 / 末拍，rad/s | 0.11682 / 0.02565 | 0.02427 / 0.00192 |
| T3 末拍 Scanner 误差，mm / ° | 20.598 / 1.639 | 0.639 / 0.075 |
| 三机全段最大实际轴速，rad/s | 0.15892 | 0.10740 |
| 三机禁止接触峰值，N | 0 | 0 |

J2 从参考振幅的 64.4% 变为 120.9%，对目标幅值的绝对偏差由 35.6% 收窄为 20.9%；J3 的放大由 75.8% 收窄至 21.3%。两轴的滞后及去均值误差同时下降。固定参考轴中，J4、J5、J6 的摆动减小，J1 摆幅则约为原来的 2.47 倍。两个周期仍不足以确定严格稳态频响。表中持姿误差描述有限时间窗；它没有提供无限时稳态结论。

返回固定目标后的首、末各 12 拍，Force 的位置 RMS 从 6.445 降至 0.677 mm，Acceleration 从 30.111 降至 18.448 mm。Force 的末拍六轴位置误差为 [1.067, 0.118, 0.155, 0.106, 0.029, 0.110] mrad。按既有三个瞬时条件（2 mm、0.25°、0.01 rad/s）回看，Force 在保持段最后 13 拍连续满足，Acceleration 为 0 拍。这个 60 拍窗口无法验证正式要求的连续 121 个样本。更小的残差、较少的回摆与更低的末速共同支持该段收敛改善。

![Force 与 Acceleration 的同参考真实响应](../../../../../../../../logs/scan_assignment/s2_b_r6_e_native_force_gravity_disabled/response.png)

对照图的末行按各自周期去均值，便于单独观察振幅和滞后。原量纲逐拍两组 q/dq、已消费双目标和实际/参考 Scanner 位姿均可追溯。新数据以独立消费者验证的同源时钟及下一拍反馈配对，540 组位置和解析速度与 R6-D 逐值相等。[本轮逐拍数组](../../../../../../../../logs/scan_assignment/s2_b_r6_e_native_force_gravity_disabled/controlled/paired.npz) · [历史逐拍数组](../../../../../../../../logs/scan_assignment/s2_b_r6_d_arm_gravity_disabled_comparison/controlled/paired.npz) · [分段六轴统计](../../../../../../../../logs/scan_assignment/s2_b_r6_e_native_force_gravity_disabled/controlled/response.json) · [对照指标](../../../../../../../../logs/scan_assignment/s2_b_r6_e_native_force_gravity_disabled/comparison.json)

## 保护、独立审阅与关闭

实际几何检查 541 次，相邻实测、名义和一步预测几何各 540 次，包含原法兰和 Scanner 外壳对工件的检查。两组均无保护首错；Force 的 root 与 Carrier 最大位置/角度差为 3.876 µm / 3.748 µrad，对照为 2.950 µm / 3.016 µrad。原 0.1 N 禁止接触保护及 2.00 rad/s 实速保护均保留。Camera 业务 OFF，Carrier 提交数、业务转换数均为 0。

唯一一次 Native 取得 541 个源，三机共 1,620/1,620 笔双目标逐笔核对真实 owner、command_id、setter/getter 和下一拍反馈；零外部 effort、失败写入 0 次，末笔已消费并封口。Timeline.stop 返回、STOPPED 已观察，3/3 Camera 完成释放，source 与 private cleanup 均返回。App.close 调用已记录，返回未观察。监管墙钟 1085.218 s，进程自然退出，退出码 0，无残留 PID，工程复测 0 次。[独立审阅](../../../../../../../../logs/scan_assignment/s2_b_r6_e_native_force_gravity_disabled/controlled/attempt_01/motion_review.json) · [App 账本](../../../../../../../../logs/scan_assignment/s2_b_r6_e_native_force_gravity_disabled/app_ledger.json)

候选独立标记为 `DIAGNOSTIC_NATIVE_FORCE_GRAVITY_DISABLED_CANDIDATE`、`NOT_PRODUCTION_DEPLOYED` 和 `FULL_TASK_POSITIONING_NOT_VALIDATED`。本轮未追加增益整定、完整 r1/t1、M3/N4、R4 重跑或训练。原 R4、R8、R6-B、R6-C、R6-D 配置及历史结果保留。

