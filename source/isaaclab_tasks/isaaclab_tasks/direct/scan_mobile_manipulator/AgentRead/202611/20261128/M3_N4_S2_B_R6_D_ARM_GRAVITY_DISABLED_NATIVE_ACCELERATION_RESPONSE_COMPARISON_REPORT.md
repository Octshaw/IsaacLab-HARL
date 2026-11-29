# S2-B-R6-D · 局部关闭机械臂重力的原生驱动对照

**结论 B。受载下垂在关闭臂节重力后基本消失，但小幅运动仍存在严重的振幅和相位误差。本轮不建议直接进入完整 r1/t1 定位，保留已验收的 R4。**

- 三机各关闭 J1–J6 子刚体的重力，共 18 处，包含并入末节的 Scanner。全局、AGV、Carrier 和固定结构保持原设置；冻结参考与实际消费均逐拍匹配历史 576/72。
- 持姿末段 Scanner 位置 RMS 从 293.881 mm 降至 0.00423 mm，姿态 RMS 从 23.74579° 降至 0.00035°。重力及相关载荷响应对该持姿问题有重要影响。
- 正弦第二周期 Scanner 位置 RMS 从 318.66 降至 32.85 mm，J4 摆幅约减半；J2 幅值偏小、J3 仍放大，二者滞后均增大。返回保持 0.5 s 后仍差 20.60 mm / 1.64°。
- 挂载位姿偏差减小，全部原几何、接触及实速检查完成。1 个 App 完成 540 个物理间隔，无保护首错。支撑及挂载反力变化缺乏独立直接观测。

## 重力范围及实际加载

比较对象为 R6-C 的正常重力 576/72 实测，与本轮唯一新候选。三台机器人均保留原生 Acceleration Position Drive。选择器在 STOPPED 场景逐轴解析实际 `UsdPhysics.RevoluteJoint` 的 body0/body1 关系，检查连续的父子刚体及 Scanner 的固定合并归属。仅向 session layer 的 18 个布尔属性写入 true。下表中的路径以 i = 0、1、2 展开。[局部候选](../../../../../../../../scripts/environments/configs/cr12_r6d_arm_link_gravity_disabled_v1.json) · [选择器、实际工厂及消费入口](../../../../../../../../scripts/environments/run_cr12_arm_gravity_comparison.py)

| 对象 | 实际刚体身份及重力证据 |
|---|---|
| J1 至 J6 | 各指向 `/World/CR12_i/link_1` 至 `link_6`，直接父体依次为 agv、link_1 至 link_5。18/18 组合属性从 false 到 true，实际 articulation Tensor 按 link_names 重排后全部读为 1。 |
| Scanner 与 tool | 固定帧位于 `link_6/tool/scanner`，载荷已并入 link_6，随末节关闭重力。三个 link_6 的合并质量均为 3.652558804 kg。 |
| AGV、base_link、升降 | 各机实际刚体为 agv，base_link 和 elevate 为其固定子帧。三台 AGV 的组合属性均保持 false，后端标志均为 0。 |
| Carrier 与安装 | 三个独立运动学 Carrier 的属性前后均未显式设置，RigidBodyView 后端均读为 0；CarrierMount 为固定挂载约束。 |
| 工件、地面和其余场景 | 静态几何无独立运动刚体。逐项比较整场 24 个刚体，属性有变的恰为 18 个指定运动刚体。物理场景重力方向及大小原样保留，SimulationView 的世界向量为 [0, 0, −9.81000042] m/s²。 |

Isaac Sim 4.5 本机 `omni.physics.tensors/omni/physics/tensors/impl/api.py` 提供 ArticulationView、RigidBodyView 的 `get_disable_gravities()` 和 SimulationView 的 `get_gravity()`。先记录 session 写入及 USD 组合后的 before/after，再在首笔提交前读取真实后端。对照两次初始化，三机共 21 个 articulation 刚体的质量、质心与完整惯量读回相同，18 轴的类型、576/72、1.92 rad/s、批准力矩帽 [100,300,120,60,30,30] Nm 及零外部 effort 相同。场景与求解仍为原 GPU/TGS、120 Hz。定向 CPU 检查先处理了本机 OpenUSD 对 `GetPropertyStack` 要求显式 TimeCode 的签名差异，随后在匿名场景中通过真实候选工厂核实写入层、关节归属与参考；这项修复没有启动 App。[NVIDIA 刚体属性定义](https://docs.omniverse.nvidia.com/kit/docs/usdrt.scenegraph/7.5.0/api/classusdrt_1_1_physx_schema_physx_rigid_body_a_p_i.html) · [CPU 检查](../../../../../../../../logs/scan_assignment/s2_b_r6_d_arm_gravity_disabled_comparison/controlled/cpu.json) · [组合属性](../../../../../../../../logs/scan_assignment/s2_b_r6_d_arm_gravity_disabled_comparison/controlled/attempt_01/gravity_usd.json) · [Native 重力读回](../../../../../../../../logs/scan_assignment/s2_b_r6_d_arm_gravity_disabled_comparison/controlled/attempt_01/gravity_native.json)

## 相同参考和可比入口

直接读取 R6-C `w24_z15/paired.npz` 的已消费 q_ref/dq_ref，以连续小端 float32 编码，先位置后速度。两张数组均为 540×6，SHA-256 为 `6066fe4520a751e7ec04da519858519261ec3eec782e070420da82771c918bde`。r1 消费上述数组；r0/r2 按各自首次实际反馈持姿，其保持目标可以随首次反馈略有差异。T1 是 240 拍固定目标，T2 是 J2/J3 半振幅 0.012/0.014 rad 的两个 1 s 周期，T3 是原位返回保持 60 拍。单独重建原三机停车场景，采用相同 STOPPED 初态，PLAY 中未设置关节状态。

首次反馈均为源 1、0.008333334 s。与历史相比，r0/r1/r2 的各轴最大初始 q 差依次为 0.00045700/0.00045712/0.00045776 rad，最大 dq 差为 0.08689/0.08717/0.08738 rad/s；三个 Carrier 首帧变换相同。重力在首个物理间隔已起作用。指标继续采用 R6-C 的下一拍配对、初始实测 AGV 坐标系下的参考 FK 和实际 Scanner 世界坐标。T1 末段取最后 60 拍，正弦振幅比和相位取第二完整周期；单周期拟合只能描述该段响应。[初始化逐机差值、质量与惯量核对](../../../../../../../../logs/scan_assignment/s2_b_r6_d_arm_gravity_disabled_comparison/initial_comparison.json) · [正常重力对照](M3_N4_S2_B_R6_C_MANUFACTURER_INFORMED_GAIN_TUNER_ASSISTED_NATIVE_ACCELERATION_TUNING_REPORT.md)

## 同参考实测

使用同一独立消费者把双目标提交与下一物理边界的实际 q/dq 配对。Scanner 位置以 mm、姿态以 ° 计；正弦滞后为正时表示实际响应落后。表中 J4 峰峰值与 J2/J3 振幅、相位均取第二完整周期。

| 指标 | 正常重力 R6-C | 仅臂节关闭重力 R6-D |
|---|---:|---:|
| T1 最后 0.5 s Scanner RMS，mm / ° | 293.881 / 23.74579 | 0.00423 / 0.00035 |
| T1 最大 J4 偏移，rad | 0.32080 | 0.00000389 |
| 全段 Scanner RMS，mm / ° | 314.914 / 25.456 | 20.858 / 1.665 |
| 全段 Scanner 峰值，mm / ° | 412.823 / 33.529 | 49.635 / 3.967 |
| T2 第二周期 Scanner RMS，mm / ° | 318.663 / 25.768 | 32.847 / 2.629 |
| J2 / J3 振幅比 | 0.913 / 1.955 | 0.644 / 1.758 |
| J2 / J3 相位滞后，° | 73.04 / 111.38 | 77.27 / 128.07 |
| J2 / J3 去均值跟踪 RMS，rad | 0.00970 / 0.02481 | 0.00903 / 0.02478 |
| J4 固定参考峰峰摆幅，rad | 0.08874 | 0.04236 |
| T3 返回保持末拍 Scanner，mm / ° | 292.744 / 23.633 | 20.598 / 1.639 |
| T3 返回保持 J4 峰峰摆幅，rad | 0.06410 | 0.02722 |
| 三机最大实际关节速度，rad/s | 0.61411 | 0.15892 |
| 三机禁止接触力峰值，N | 0 | 0 |

T1 全部 240 拍的六轴平均误差按 J1–J6 排列，定义为实际减消费目标。正常重力为 [0.000223, 0.071358, 0.221070, 0.201349, 0.070156, −0.045224] rad；关闭臂节重力后为 [0.083, 0.307, 1.116, 0.625, 0.217, −0.037] µrad。持姿末段位置和姿态 RMS 的绝对降幅分别为 293.877 mm 和 23.74544°。该数值描述 2 s 持姿的有限观察窗口。

小幅动态仍值得与静态结果分开判断。无臂节重力时，J2 仅跟到 64.4% 的参考振幅；J3 仍达到 175.8%，其去均值 RMS 与正常重力几乎相同。J4 的参考运动为零，实测摆幅 0.04236 rad 仍大于 J3 参考的整个峰峰行程 0.028 rad。返回末拍 J2/J3/J4 误差依次为 −0.00573/−0.01571/−0.00913 rad，r1 最大实际轴速仍为 0.02565 rad/s。首周期与第二周期的逐点实际 q 差异仍存在；两周期数据不足以确定稳态频响或唯一原因。[逐段比较](../../../../../../../../logs/scan_assignment/s2_b_r6_d_arm_gravity_disabled_comparison/comparison.json) · [本轮逐拍 q/dq、双目标及 Scanner 位姿](../../../../../../../../logs/scan_assignment/s2_b_r6_d_arm_gravity_disabled_comparison/controlled/paired.npz)

![同参考 576/72 的持姿、正弦及返回保持对照](../../../../../../../../logs/scan_assignment/s2_b_r6_d_arm_gravity_disabled_comparison/response.png)

## 物理保护、封口及解释边界

两次试验的实际几何各 541 次、相邻实测几何各 540 次、名义和一步预测各 540 次，包括 Scanner 外壳及法兰对静态工件的检查。原生禁止接触力峰值均为 0 N，实速保护均为 2.00 rad/s。root 对 Carrier 的最大位置/转角差由 9.318 µm / 27.251 µrad 降至 2.950 µm / 3.016 µrad。未见挂载或支撑合同失败。这里的位姿和禁止接触力读数不能量化支撑反力；卸去臂节重力同时改变抵抗自重的需求、底座承担的载荷、约束受力和潜在耦合。实测只支持重力相关响应对原问题有重要影响，实际隐式驱动力矩、饱和及各因素的单独贡献均为 UNKNOWN。该结果不能外推为真实硬件重力补偿精度、能耗、承载或抗倾覆能力。

本轮唯一 App 自然退出。541 个源边界、三机共 1,620/1,620 笔双目标均配对到下一拍；逐条核对 owner、command_id、位置与速度 getter、零外部 effort，最后一笔反馈已消费，零失败写入。独立复算确认 r1 已消费的两张参考数组与历史逐元素相等。Camera 业务保持 OFF，Carrier 提交和业务转换均为 0。Timeline.stop 已返回，STOPPED 已观察，三个 Camera 均释放完成，source/private cleanup 均返回；记录到 App.close 调用，返回未观察。监管墙钟 1035.062 s，退出码 0，残留 PID 为空，工程 Native 复测 0 次。[独立审阅](../../../../../../../../logs/scan_assignment/s2_b_r6_d_arm_gravity_disabled_comparison/controlled/attempt_01/motion_review.json) · [关闭账本](../../../../../../../../logs/scan_assignment/s2_b_r6_d_arm_gravity_disabled_comparison/app_ledger.json)

候选版本 `cr12_r6d_arm_link_gravity_disabled_v1` 仅保留为诊断配置，标记 `DIAGNOSTIC_GRAVITY_DISABLED_CANDIDATE`、`NOT_PRODUCTION_DEPLOYED`、`FULL_TASK_POSITIONING_NOT_VALIDATED`。原 R4、R8、R6-B 和 R6-C 配置与结果保留，正式执行默认值继续沿用。本轮未启动完整定位、扫描、M3/N4、训练或后续任务。

