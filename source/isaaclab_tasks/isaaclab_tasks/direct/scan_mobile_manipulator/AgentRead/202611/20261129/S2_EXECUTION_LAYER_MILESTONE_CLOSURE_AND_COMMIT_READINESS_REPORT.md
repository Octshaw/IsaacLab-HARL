# S2 执行层阶段状态与人工提交准备

2026-11-29。**S2_EXECUTION_LAYER_CLOSURE=NOT_CLOSED，COMMIT_READINESS=AWAITING_USER_DECISION。** R4 继续作为指定分配 M3/N4 已验收、可恢复的执行配置。R6-H 正常初态下产生 3 个 Claim，首运准入在第 2 个 Physics 源拒绝 r1/t2，尚无 Carrier 提交或已结算 D12。0/4 完成、扫描、OFF、交付及双退役，Terminal ACK=0。没有将 Force 候选升级为新的已验收配置。[本次验收与关闭](./M3_N4_S2_B_R6_H_NATIVE_FORCE_DRIVE_FULL_INTEGRATION_ACCEPTANCE_REPORT.md)

## 目前可依赖的证据

| 范围 | 当前证据与适用边界 |
|---|---|
| R4 完整业务 | mounted CR12、Carrier、AGV、Scanner、实际起点、指定 Station/主 IK、四次定位及真实扫描、WORLD 点云、OFF、精确交付、退役与合法接续。4/4、ACK=1，业务 225.9 s。R4 工程入口与配置保留。 |
| R6-E/F | E 的小幅动态响应和 F 的完整 r1/t1 局部定位仍成立，F 在 5.541667 仿真秒达成原稳定窗口。R6-B 修复的法兰及 Scanner 外壳对工件的离散检查继续使用。 |
| R6-G | 正式工厂、双目标 owner、四次 ARM 与非零离站的点到点合同及独立消费者已有 CPU 证据。五段共 2464 个构型。原两项定向测试结果沿用 G 的记录。 |
| R6-H | 三机真实读回 Force 类型、公共六轴参数、18 个臂节重力位与零外部通道。仅初始持姿双目标及下一拍反馈形成 3 对。完整 Journal 顺序审阅到首错及关闭。后续物理阶段、扫描、交付、终态、完整耗时与奖励未获本次 Native 证明。 |

该分支使用原生隐式位置与速度目标。三机均仅关闭 link_1 至 link_6 的重力，Scanner 并入 link_6；这属于任务级仿真假设。实际原生扭矩和饱和状态 UNKNOWN。本次结果仅覆盖指定分配的启动前缀；自由策略、Release/failed-pair/Reassign、失败后团队持续运行、on-policy 学习、更大规模、硬件动力学和承载能力均无本轮证据。[R6-G 工厂及合同核对](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/cpu_results.json)

## 实验与恢复材料

正式入口为 `scripts/environments/run_cr12_native_bounded_training.py`，surface 输入为 `scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r6g_native_force_integrated_v1.json`，伺服为 `scripts/environments/configs/cr12_native_force_arm_gravity_disabled_v1.json`。身份以实跑冻结清单的 157 项直接输入和 32 项资产哈希为准，SHA-256 为 `3766201c5147e3666c6ba719d3be5ecc382c14e2c57000042efa3bd8999c202f`。HEAD 本身无法标识此次运行。H 只新增证据、报告和导航，正式源码及配置未改。[冻结清单](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/formal_candidate.json) · [实际 argv 与启动环境](../../../../../../../../logs/scan_assignment/s2_b_r6_h_native_force_full_acceptance/launch_record.json)

保留原 attempt 下的 Journal、父子 preflight、账本、entry_trace、owned-job 回执，以及唯一一次正式独立消费者结果。H 的独立辅助复算和 Git 清单保留在本地忽略目录。本次没有业务扫描原件。历史 R4 的实际扫描、历史 CPU 工具、冻结回执等也应保留原址。源码可用于重新编译输入；同一历史 Journal、原始采集和关闭回执需从本地证据恢复。[Native 原目录](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/launch01/attempt_01) · [独立审阅结果](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/launch01/attempt_01/s2_natural_independent_review.json) · [前缀数值与首错](../../../../../../../../logs/scan_assignment/s2_b_r6_h_native_force_full_acceptance/acceptance_facts.json)

## Git 只读核对与建议提交边界

本轮检查时分支 `main`，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`。暂存区为空，tracked modified 47，tracked deleted 0，non-ignored untracked 187（含本轮两份主报告）。tracked diff 合计新增 1744 行、删除 240 行。完整路径、分类、逐文件 numstat、忽略依赖、机器路径和体积详见清单。此处分类供人工选择，单个混合文件仍需逐 diff 核对。[工作树逐文件清单](../../../../../../../../logs/scan_assignment/s2_b_r6_h_native_force_full_acceptance/commit_inventory.json)

| 建议人工审阅组 | 主要内容 |
|---|---|
| 正式执行及控制 | `_cr12_native_position_servo.py`、`_cr12_formal_servo.py`、`_cr12_multi_robot_control.py`、`_cr12_point_to_point.py` 及共享运行时。保留 R4 显式分支。 |
| 机器人与场景 | `_cr12_arm_link_gravity.py`、三机场景工厂、Layout B 场景与对应配置，保留 mounted 质量惯量和加载资产身份。 |
| 物理与几何 | `_cr12_workpiece_pairs.py`、碰撞形状与细化核验、运输包络和起步平面预算。H 的首错使用现有合同。 |
| 传感器与扫描交付 | `_cr12_rgbd_scan.py`、`_cr12_drawable_scan.py`、Scanner 测量、相机 capture、`_cr12_surface_delivery_review.py` 及标定输入。 |
| 生命周期接口 | 多机 bridge、`assignment_cr12_execution_adapter.py`、奖励与回执，保留 proposal、Claim、Complete、双退役及合法 OPEN 接续语义。 |
| 实验入口与配置 | 正式父子入口、运行监督、上述 surface/Force/重力配置、route planner、departure、实际视点 CSV；R4 和历史 Acceleration 配置保留各自身份。 |
| 独立审阅和测试 | `review_cr12_formal_servo.py`、多机独立消费者、相关定向测试。H 的顺序审阅和实测首错复算属于本轮证据，G 的工厂与参考弧测试属于历史 CPU 证据。 |
| AgentRead | 本轮两份报告与 TASK_PROGRESS、REPORT_INDEX；以原日期保留各阶段历史记录。 |
| 其他由用户决定 | 如 `generate_mesh_viewpoint_csv.py`、`analyze_cr12_m3n50_recovery.py`、`cr12_m3n50_multitask_cpu_v1`、`test_cr12_m3n50_cpu_domain.py`，以及早期 C1、Acceleration、显式伺服诊断和历史报告。当前工作树跨阶段，来源及提交归属须人工判断。 |

冻结集合中有 **34 个路径缺少 Git 索引记录**。其中 29 项为尚未跟踪且未忽略的仓内输入，含执行模块、配置、审阅工具和 `cr12_skin_n4_v1.csv`。四份派生 CR12 USD（root、base、physics、sensor）由用户在本机维护，另有一项 Isaac Sim 安装提供的 `box_high.usda`。应将 29 项纳入正式复现依赖核对；四层 USD 与外部安装资产按冻结身份单独恢复。现有 `logs/scan_assignment` 下 tracked 文件为零。干净 checkout 无法单独恢复此次候选的全部输入或历史原始证据。

当前变更文件按内容哈希筛查，无整文件重复；扫描范围内最高文件约 0.31 MB，暂存区无大文件。常见凭据特征扫描未命中，机器路径位置见清单的 `machine_paths`。历史命令与安装路径须按用途人工审阅。本轮保留原始实验产物和历史修改，未清理文件、改变忽略规则或执行 Git 写操作。

从记录正式启动到报告核对共 538.198 s（含文档整理）。其中 Native owned 31.937 s、正式独立审阅 8.656 s。[分段墙钟](../../../../../../../../logs/scan_assignment/s2_b_r6_h_native_force_full_acceptance/closeout.json)

**待决事项。** 业务首错阻断 Force 方案的完整验收。建议人工对照首运同源路线的量化余量与正常初态实测 AGV 残余速度，再决定是否另行立项。提交方面由用户决定本次失败证据、29 个未跟踪依赖和其他历史改动的边界。本轮结束，无后续自动工作。
