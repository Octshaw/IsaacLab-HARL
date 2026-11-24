# CR12-PHYS-R5 · J4 首错有界离线归因与静态姿态复现

**结论：J4 名义参考到命令的偏移，构成了保护间距的主要部分。** 在 Physics 4849，J4 的活动目标比同期关节弧参考低 **34.3185 mrad**，实际角只比参考高 **0.6722 mrad**。两者合成活动目标与实际角的 **−34.9907 mrad** 间距。下一候选沿负方向又移动 0.0112 mrad，以 **−35.001855 mrad** 触发原保护。末段数据直接支持 A2 修正项逐步累积；静态重力负载也能解释为何系统会需要较大的位置偏置。现有证据无法把物理根因单独归给命令生成、增益阻尼或驱动力饱和。

**分类**　`BOUNDED_OFFLINE_ATTRIBUTION`、`STATIC_POSE_RECONSTRUCTED`。本轮基于 R4 的 r1/t13（Actual M3/N50，Capacity 10/300，S0/I0，r1 已切到实验 D1）。R4 的业务结果仍为 `NATIVE_EXECUTION_BLOCKED`。R5 短时静态 Kit App 1 次，新 Native 任务、Physics 推进、训练、参数搜索均为 0。[R4 正式结果](CR12_D1_M3N50_R1_T13_REPRESENTATIVE_NATIVE_COMPLETION_REPORT.md) · [R3-R2 配对范围](CR12_HIGH_CONFIGURATION_FRESH_B0_D1_NATIVE_PAIR_EXECUTION_REPORT.md) · [原 M2-A 基线](../20261122/M3_N50_M2_A_REPRESENTATIVE_NATIVE_B_C_EXECUTION_AND_REVIEW.md)

## 25 个反馈怎样对齐

采用命令 #3800–#3824 的 25 个连续有效反馈，即 Physics 4825–4849、sim_time 40.208335430–40.408335441 s。每行以反馈边界为准：`q_actual/dq_actual` 是该步原生状态，`q_cmd/dq_cmd` 是上一个 Physics 提交、在该间隔生效的目标。下一候选使用这一行的新反馈。前 24 个下一候选随后实际提交，末行的 #3825 只做离线复算。R4 独立数值审阅已核对命令提交及其原生位置、速度读回。R5 逐行交叉核对 proposal 与反馈内的 last_committed、命令编号和相邻时钟。

紧凑证据提供末帧、接管时冻结的关节弧及 #3825 复算。为补齐连续窗口，使用 R4 已审阅的字节检查点，单次 seek 后从 4,212,463,460 读到 4,243,705,940（右端不含），共 31,242,480 B，占整份日志 0.7315%。末条保留反馈 seq 876476。未全量重读 4.27 GB Journal。窗口哈希、各行序号及来源均随结果保存。[R4 紧凑边界数据](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/r4_control_and_delivery.json) · [R4 独立重放和字节索引](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/m2_a_independent_review.json) · [25 行对齐 CSV](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/repro/j4_window.csv) · [复算脚本](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/repro/analyze_window.py)

关节弧 `q_ref` 可由原实际到站 `q_start`、`q_endpoint_ik`、8528 步和原 smooth 函数唯一重建；`dq_ref` 为相邻名义参考的 120 Hz 差分。它们是**离线重建的名义关节参考**。Scanner current reference 则直接来自对应反馈记录。DLS 的中间 `q_ik` 及积分后的关节命令另有含义。#3825 的位置使用 float64、量化前的 guard 输入；保护先于量化和速度计算，因而该候选速度只能给出按原 float32 规则的假设差分，实际速度命令不存在。

| Physics（实际 sim_time，s） | 当前反馈命令 | J4 名义参考 / 活动目标 / 实际角（mrad） | 下一候选位置（mrad，量化前） | 下一步 |
|---|---:|---:|---:|---|
| 4825（40.208335430） | #3800 | −0.158644 / −34.203075 / +0.529490 | −34.214541 | #3801 随后提交 |
| 4848（40.400002107） | #3823 | −0.157305 / −34.464497 / +0.516409 | −34.475723 | #3824 随后提交 |
| 4849（40.408335441） | #3824 | −0.157246 / −34.475721 / +0.514933 | −34.486922 | #3825 被拒 |

末帧 J4 的 `dq_ref / dq_cmd / dq_actual` 分别为 **+0.006994 / −1.346916 / +0.812898 mrad/s**。#3825 若经过 float32 量化，差分速度将为 −1.344234 mrad/s。位置、速度的符号以及每个候选的提交状态可在 CSV 中逐行核对。[J4 位置、误差与速度曲线](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/repro/j4_tracking.png)

## 偏差来源与证据强度

下表前三行单位为 mrad，末两行为 mrad/s。「峰值」取绝对值，其余列保留符号；候选间距统一采用原 guard 量化前口径。

| 窗口指标 | 首值 → 末值 | 峰值 | 均值 | RMS |
|---|---:|---:|---:|---:|
| 活动命令 − 名义参考 | −34.0444 → −34.3185 | 34.3185 | −34.1820 | 34.1821 |
| 活动命令 − 实际 | −34.7326 → −34.9907 | 34.9907 | −34.8633 | 34.8634 |
| 下一候选 − 实际 | −34.7440 → −35.0019 | 35.0019 | −34.8746 | 34.8747 |
| 活动速度 − 实际速度 | −2.2610 → −2.1598 | 2.3469 | −2.2349 | 2.2355 |
| 名义参考速度 − 活动速度 | +1.3847 → +1.3539 | 1.3847 | +1.3708 | 1.3708 |

**趋势。** 24 次相邻变化中，活动目标全部向负方向移动，净移 −0.27265 mrad；实测角仅在 +0.51493～+0.52989 mrad 内波动。三项位置间距的绝对值均连续增大。首个反馈时活动命令已偏离名义参考 34.0444 mrad，本窗口只解释末段的继续累积。末帧活动间距中约 98.1% 的幅值可由「活动命令 − 名义参考」解释，这个百分比是同一步的代数分解，不能用作物理成因占比。[完整统计及带符号极值](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/repro/window_summary.json)

**命令生成。** 原更新为上一已提交目标 + 名义前馈增量 + `2 × DT × raw_DLS`。#3825 的 J4 原始 DLS 修正为 −0.675507 mrad，积分后贡献 **−0.0112584 mrad**；名义前馈仅 **+0.0000583 mrad**。25 个下一候选的积分修正始终为负、前馈始终为正。与此同时 Scanner 对当前参考的位置误差在 0.958–0.977 mm，姿态误差在 1.075–1.097 mrad。任务空间跟踪已很近，关节位置目标仍在持续补偿；这一组观测支持「负修正累积推远目标」作为末段的直接机制。

**负载与驱动。** J4 参数仍为 Kp=200、Kd=12、maxForce=10 Nm。以区间实际生效的 #3824 目标计算，末帧名义位置项为 −6.99813 Nm，速度项为 −0.02592 Nm，合计 **−7.02405 Nm**。窗口均值 −6.99947 Nm，最大绝对值 7.02405 Nm（上限的 70.24%）。在同一末帧 root/q，用现有七体 S0/I0 质量、COM、原关节链及 R4 重力计算一次，重力施加在 J4 上的广义力矩估计为 **+7.06467 Nm**，静态保持约需 **−7.06467 Nm**。保持力矩除以 Kp 对应约 −35.32 mrad，已与命令保护的 35 mrad 同量级。这两个模型量相互印证负载补偿的量级，均未测到实际 drive effort、限幅状态、关节摩擦或动态耦合力矩。[重力计算函数](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n27_gravity_torque/repro/analyze_gravity.py) · [本轮单姿态估算](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/repro/window_summary.json)

**判断。** 对“哪一段偏离参考”的回答较强：实际角接近名义参考，活动命令显著偏向负值，DLS 补偿持续扩大目标偏移。对“为什么需要这项补偿”的判断有限：结果与有限刚度下承受重力的跟踪偏置相容，缺少直接证据支持 J4 已耗尽 10 Nm，也不足以判定阻尼不当。真实求解器耦合或短时限幅仍不能排除。仅这 0.20 s 的窗口无法识别较早建立的全部偏置。

## 停止时间线的三维复现

在单个 Isaac Sim 4.5 / Kit App 的临时 USD Stage 中引用 R4 的 `cr12_fixed_lift0.usd`，保留 r1 的 AGV、整条手臂、法兰和原扫描仪视觉网格。按 R4 实测的七个刚体 WORLD 变换静态摆放模型。以实测 root 和六轴 q 调原 URDF 正运动学复核，各连杆原点相对原生样本最大差小于 **1 µm**，旋转差小于 **1 µrad**。场景读回七个刚体矩阵与输入相同，link_6 的安装变换复核得到原 Scanner WORLD 帧。末帧 q（rad）为 [0.000017704, 0.529689610, 0.696301758, 0.000514933, −1.222055316, −0.317307264]。未使用未提交候选来摆姿态。

| WORLD 位置（m） | X | Y | Z |
|---|---:|---:|---:|
| r1 实测 root | −4.967949 | −0.075233 | 0.053001 |
| 实测 Scanner | −3.970174 | −0.225284 | 2.426288 |
| 当前 Scanner 参考 | −3.970803 | −0.225188 | 2.427004 |
| t13 最终 Scanner 目标 | −4.067946 | −0.225233 | 1.248230 |

机械臂从车顶向前上方伸展，腕部和扫描仪支架在前端。Scanner 实测坐标原点位于安装端，外观上的扫描头通过支架与该原点错开。最终目标比当前 Scanner 低约 **1.17806 m**，两帧相距 **1.18211 m**，姿态差 **0.46830 rad（26.83°）**。此时只完成关节弧 3824/8528 步，末次稳定计数为 0，机械臂仍处于途中的定位阶段。[末帧完整姿态、关节与逐步 Scanner 参考矩阵](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/repro/pose_4849.json)

为便于观察，仅加载 r1 机器人及按原 placement 放置的 Layout-B 工件。省略 r0/r2、Carrier 碰撞支撑及任务运行组件；使用展示地面、工作灯和连杆分色。目标对照图中的虚线与坐标轴是测量标记。截图为观察相机输出，非 R4 业务 Camera 采集。所有最终原图均为 1920×1080 无损 PNG。[渲染脚本](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/repro/render_pose.py) · [WORLD 视角、投影标注与 Stage 读回](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/repro/render_evidence.json)

| 视图 | 看点 |
|---|---|
| [左前上方](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/views/pose_front_left.png) · [右前上方](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/views/pose_front_right.png) | 从车体前方两侧观察伸展姿态 |
| [侧视](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/views/pose_side.png) · [顶视](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/views/pose_top.png) | 上臂、前臂与腕部的高度和水平投影 |
| [腕部特写原图](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/views/pose_wrist_closeup.png) · [带 J4/J5 标注](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/views/wrist_closeup_annotated.png) | 关节轴原点、Scanner 坐标原点和扫描头安装关系 |
| [Scanner / 目标原图](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/views/pose_scanner_goal.png) · [带距离标注](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/views/scanner_goal_annotated.png) | 当前及最终目标帧、三维分离距离 |

![Physics 4849 六视图总览](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/views/pose_overview.png)

**执行范围。** main，HEAD `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`，沿用已有未提交工作树。分析、绘图和静态渲染脚本位于本轮实验目录。初次截图遇到 Kit 捕获 future 早于 PNG 完整写盘返回，改为等待 PNG 尾标记后解码，在同一 App 内完成留边、光照和目标标记复核。最终六个视图的渲染更新前后时间线均为 STOPPED、时间 0。记录到 App.close begin，进程退出码 0；控制台未记录 close returned。本轮没有修改生产 USD/URDF、PD、控制、Camera 或业务逻辑，没有 Git 写操作。[本次 Kit 控制台](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r5_j4_offline/repro/kit_console.txt)

**下一步最小候选。** 如果独立审阅后仍需区分“重力补偿导致的稳态偏置”与“实际输出触顶”，最有区分度的新证据是相同边界上 J4 驱动的实际输出及限幅标志，并与当前约 −7 Nm 的估算逐步对齐。本轮无新增阻断，至此停止，等待 GPT 独立审阅。
