# M3/N50 · 连续、并行与重分配的 CPU 执行准备

2026-11-25。**M3N50_MULTI_TASK_CPU_PREPARATION_COMPLETE**。本轮产出可由现有 Layout-B loader 读取的六对 A2 候选、六自由度 endpoint seeds、参考排程及 150 对证据盘点。实际运行的自然代表性配置仍仅允许 r1/t13。实验配置按场景单独选用，每项有自己的初态与占位条件。[候选 Pair/Station map](../../../../../../../../scripts/environments/configs/cr12_m3n50_multitask_cpu_v1/candidate_pairs.json) · [参考排程](../../../../../../../../scripts/environments/configs/cr12_m3n50_multitask_cpu_v1/reference_schedule.json) · [150 对清单](../../../../../../../../scripts/environments/configs/cr12_m3n50_multitask_cpu_v1/pair_inventory.json)

## E1 · 执行域

|范围|覆盖与证据|
|---|---|
|原场景|3 台 mounted CR12，50 个原始 Scanner WORLD 目标，150 对；策略容量 10/300|
|正式代表性实验|1 对 r1/t13。R2 自然运输、A2、Physics 9793 到位与 Camera ON；历史本场景 Native Complete 0。此次没有自然 App|
|首站几何候选|45 对，覆盖 34/50。r0 有 20、r1 有 18、r2 有 7；余下 105 对未取得 M1 首站支持|
|双机器人候选任务|11 项，t2、11、15、23、27、31、35、38、39、43、47|
|无首站候选任务|16 项，t1、3、5、6、8、12、14、16、17、18、19、30、33、34、40、45|
|有界反例|r0/t20 的已选站位和分支在 A2 出现 q_IK 违反硬限位余量；本次改为验证 r0/t48|
|其他 Native 前缀|历史 r0/t0、r2/t2、r1/t29、r1/t1 在各自历史站位有运输或定位前缀，逐对保存原始范围|

M1-R1 的理想反馈 A2 为 r1/t13、r2/t46 提供运动依据。M1-R2-A 接通了代表性 r1/t13 的 CPU 合成 Camera 和交付链。此次没有沿用合成 Complete 作为 Native 初态。[M1-R1 报告](../20261122/M3_N50_M1_R1_EXECUTION_FEASIBILITY_RECOVERY_REPORT.md) · [M1-R2-A 报告](../20261122/M3_N50_M1_R2_A_FORMAL_A2_CAMERA_TIMING_INTEGRATION_REPORT.md)

## E2 · 从实际扫描姿态离站

自然复测 C 未启动，故保存 R2 Physics 9793 的 r1 实测 q、dq、root、AGV、Carrier、Scanner 以及 9792 已提交 #8768 的 position/velocity targets。实际 AGV 原点约 (−4.967948, −0.075233, 0.052999) m，Scanner 原点约 (−4.067945, −0.225233, 1.248232) m。CPU 回放首次反馈取实际 q/dq，积分器以前次 active position target 初始化；从下一条命令起使用理想跟随。首条命令与实测 q 最大相差 0.026466 rad，实际系统收敛过程仍待验证。[独立扫描参考](../../../../../../../../scripts/environments/configs/cr12_m3n50_multitask_cpu_v1/r2_scan_reference.json) · [离站回放与起点包络](../../../../../../../../logs/scan_assignment/20261125_m3n50_multitask_cpu/attempt_01/consecutive.json)

在 t13 原扫描构型直接运输时，移动包络余量为 **−0.272482 m**。复用 M1-R1 的非零运输 waypoint，保持底座在站，A2 原地运动 7,372 步后达到稳定窗口，运输包络余量变为 **+0.126508 m**。随后从实测 Carrier 与 AGV 编译到 t41 的 0.130259 m 路线，903 个提交，抽样几何未报告失败。t41 站位约 (−5.088200, −0.125304, 0.053) m，A2 在 7,154 步达到原目标，终点连续 121 个稳定样本。离站、运输、定位共 15,429 个理想运动步，未包含 Camera、任务切换及下一 OPEN。t41 扫描终点再次直接运输的余量为 −0.272478 m。后续任务需从当时的真实状态评估离站姿态。[驻站动作](../../../../../../../../logs/scan_assignment/20261125_m3n50_multitask_cpu/attempt_01/r1_t13_B2.json) · [t41 A2](../../../../../../../../logs/scan_assignment/20261125_m3n50_multitask_cpu/attempt_01/r1_t41_SECOND.json)

## E3 · 三机并行候选

|机器人/任务|首站路程|运输提交 / 含驻稳测量|理想 A2 / 总运动步|
|---|---:|---:|---:|
|r0/t48|0.412512 m|1,116 / 1,236|7,804 / 9,040|
|r1/t13|0.239212 m|903 / 1,023|8,761 / 9,784|
|r2/t46|0.520727 m|1,407 / 1,527|8,465 / 9,992|

三条原生产路线编译器输出按共同起点对齐，加入各自的驻稳区间，随后分别使用新 r0/t48 和已有 r1/t13、r2/t46 的 float32 A2 命令序列，先结束的机器人保持终姿。每 40 步及各路线、驻稳和扫描终点共抽取 258 个边界，用实时场景相同的三组 cross_geometry 检查 Carrier 和各连杆。r0/r1、r0/r2、r1/r2 的最小轴向间隙分别为 **6.86425、3.70624、2.29387 m**，抽样重叠数 0。未覆盖采样之间所有扫掠体、实际接触、动力学跟踪、异步发车和并发设备消费。[三机结果与轨迹摘要](../../../../../../../../logs/scan_assignment/20261125_m3n50_multitask_cpu/attempt_01/parallel.json) · [r0/t48 A2](../../../../../../../../logs/scan_assignment/20261125_m3n50_multitask_cpu/attempt_01/r0_t48_A2.json)

## E4 · 共享 t38

r1 和 r2 可从各自初站到达同一个 t38 候选站位 (−1.603478, 3.200969, 0.053, −π/2)。单独编译的路径分别为 **4.53510 m / 12,229 个提交**、**1.42939 m / 3,857 个提交**。各自以其他机器人停在初站为条件进行 A2 回放，均在 7,754 步达到扫描目标。两个方案使用同一块站位，真正接手还要验证前任退出后的占位、接手机器人的当时路线，以及真实 Release、Reassign、Complete。参考排程未生成故障或生命周期凭据。[共享任务证据](../../../../../../../../logs/scan_assignment/20261125_m3n50_multitask_cpu/attempt_01/shared.json)

## E5 · 未覆盖目标

对 16 个未覆盖 WORLD 目标逐项尝试四种偏航偏移和两个局部伸距，共 128 个站位。随后根据较短伸距的 IK 残差，对每个目标再试 ±30° 和 0.60/0.78 m，共 64 个。沿用首站路线、关节分支、原碰撞包络与工作件筛查。两批分别有 20、16 个站位满足端点位姿误差，同时通过五个构型几何检查的站位均为 0。两批新增候选 **0**，保留 34/50 覆盖；所排除的是这些站位下的特定分支。下一轮可从已满足位姿的 36 个样本提取重叠的具体碰撞体，再决定是否有依据修改站位或验证另一 IK 分支。[第一批 128 个站位](../../../../../../../../logs/scan_assignment/20261125_m3n50_multitask_cpu/attempt_01/coverage.json) · [第二批 64 个站位](../../../../../../../../logs/scan_assignment/20261125_m3n50_multitask_cpu/attempt_01/coverage_closer.json)

## 复核与交付

`scripts/environments/analyze_cr12_m3n50_multitask.py` 支持 consecutive、parallel、shared、coverage、coverage-closer，结果写入指定目录。consecutive 的 `--source` 可直接使用本轮长期配置中的 r2_scan_reference.json。既有 recovery 回放增加可选实际初始 q 和独立 AGV 初始变换。历史命令轨迹和 waypoint 来自本地保留的 M1-R1 日志，重新生成分析时需要这些文件及 CR12 派生资产。候选 map、参考排程、自包含扫描参考和逐对清单已放入 configs。正式代表性配置、N50 目标、控制器、奖励和策略均未改动。

针对 Camera、accepted_window、历史 M1 与 recovery 的四个测试文件合计 **56 passed，14 subtests passed**。新增回归从真实 loader 载入独立配置，用 FK 将六个 endpoint seed 与原 WORLD 目标逐一比对，核验正式代表性许可集、150 对完备性和 9792/9793 状态区分。CPU 结果尚未验证物理并行、连续第二次采集、生命周期重分配或 Native on-policy 学习。[分析工具](../../../../../../../../scripts/environments/analyze_cr12_m3n50_multitask.py) · [独立配置回归](../../../../../../../../source/isaaclab_tasks/test/test_cr12_m3n50_cpu_domain.py)
