# S2 执行层最终阶段状态与人工提交准备

2026-11-29。**S2 执行层已收口，S2_MILESTONE_COMMIT_READY_AWAITING_USER_REVIEW。** 将 R6-H-R1 修复后的 Force Drive 配置登记为已验收的指定分配 M3/N4 执行方案，可供后续 MRTA 主线选择。原 R4 低速 4/4 仍可独立恢复。本轮停在人工审阅及提交准备。

4/4 完成、真实扫描与 WORLD 点云重建、OFF、Authority Complete、精确交付和双退役。Terminal ACK=1。包括非零离站在内的五段定位均达成原连续稳定窗口，每台机器人 6433/6433 笔双目标反馈封口。完整业务耗时 53.6 s，较 R4 的 225.9 s 缩短 76.27%。实际耗时比 4.21；奖励 3.7856。原生禁止接触力峰值 0 N。Camera、source、private cleanup 和进程树均有回执，App.close 的 Python 返回未观察到。[完整 Native 验收及分段对照](M3_N4_S2_B_R6_H_R2_NATIVE_FORCE_DRIVE_FULL_REVALIDATION_ACCEPTANCE_REPORT.md)

## 执行方案与复现边界

三台 mounted CR12、各自的 Carrier、AGV 与 Scanner 共用正常三机初态。运动始于当拍真实位姿，使用指定 Station 和主 IK。运输采用同步 quintic、实际 float32 包、两个 WORLD 原点各自的起步边界和整路 Aq。新候选只对线性量取两者较大值加原容差。原角向联合预算、相邻反馈、运输包络、挂载和禁止接触按原合同生效。法兰和 Scanner 外壳对静态工件的检查覆盖实际、相邻实测、名义和一步预测的离散构型。

公共原生 Force Drive 使用位置和速度双目标，Kp=[200,4000,2000,300,1000,150]，Kd=[20,550,166,12,37,7]，力矩帽=[100,300,120,60,30,30] Nm。仅 18 个运动臂节关闭重力，Scanner 并入 link_6。全局重力、AGV、Carrier、固定基座和升降的原属性保留。该简化服务于任务级仿真；真实 CR12 动力学、实际隐式驱动力矩、饱和、能耗、底座承载与抗倾覆能力均无实物证据。

定位保留 2 mm、0.25°、0.01 rad/s、连续 121 个真实样本及约 1 s 的稳定标准。采集保留同帧 640×480 RGB-D、真实 view/projection、WORLD PLY、帧与请求身份、custody、OFF 与精确交付。正式分配为首轮 [0,2,3]、后续 r1/t1，on_policy=false，HAPPO 更新为 0。本轮证据适用于该指定分配。自由策略、所有分配组合、普通失败后的团队持续执行、完整 Release/failed-pair/Reassign、更大规模与 on-policy 学习均留在本轮范围外。

生产入口 `scripts/environments/run_cr12_native_bounded_training.py`，解释器 `C:/isaacenvs/isaac45_harl/python.exe`。实跑的 157 项直接输入和 32 项资产由 R1 冻结清单绑定，清单 SHA-256 为 `cb90791db330c7d3fac534dee1b4a1cf23441147939bcb548bf6276ecbf9a76a`。本机保留原绑定目录、父子 preflight、Journal、四份 RGB-D/PLY 原件、业务账本和资源关闭回执。历史 R4 使用独立低速入口 `s2a_r4_standard_servo_input.json`；R6-G/H 旧配置和 H 的失败结论按各自历史版本解释。[实跑输入清单](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r1_carrier_startup_budget/formal_candidate.json) · [本次原始数据](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r1_carrier_startup_budget/launch01/attempt_01/episode_000) · [实际父子 argv 和环境](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/child_environment.json)

## 运行版本与整理版本

Native 退出后仅修复离线消费者 `scripts/environments/review_cr12_formal_servo.py` 对同一拍提交后的相机阶段转换的判读。原版 SHA-256 为 `87b70dac23496b3c2fb97f690db57104fcaebc0744e2c9c8137c01f4a44c9c7d`。原版按哈希留存在本地，首次消费者中断回执保留。当前工作树的其余冻结输入与全部资产仍与 Native 相符。需要恢复实跑字节时，应在独立副本内使用原审阅源码及对应清单；当前审阅版本与原清单有一处按设计可见的哈希差异。当前版本可用相同 surface 正式工厂为新输出目录建立准确身份。本轮未变更生产执行逻辑、控制器、默认入口、USD、运动或业务配置。[唯一源码差异](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/post_review_source_delta.json) · [实跑版本留存](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/native_version/review_cr12_formal_servo.py) · [真实边界定向检查](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/check_hold_transition.py)

## 人工建议提交边界

`main` 的 HEAD 为 `23770d9d83781d49c6a3ac345773b48ca8ddfb08`。HEAD 与工作树共同构成实际源码，暂存区为空，tracked modified 47，tracked deleted 0，non-ignored untracked 191。tracked diff 合计新增 1791 行、删除 248 行；该统计不含未跟踪文件内容。逐文件清单记录状态、类别、冻结依赖标记、字节数和逐文件 diff 行数，供人工核对。[当前工作树清单](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/commit_inventory.json) · [上一轮 H 的清单](../../../../../../../../logs/scan_assignment/s2_b_r6_h_native_force_full_acceptance/commit_inventory.json)

| 建议审阅组 | 本阶段直接相关的文件或内容 |
|---|---|
| 正式运行及控制 | `run_cr12_native_bounded_training.py`、`_cr12_multi_robot_runtime.py`、`_cr12_multi_robot_control.py`、`_cr12_formal_servo.py`、`_cr12_native_position_servo.py`，保留 R4 原入口。 |
| 机器人、场景与重力 | `_cr12_multi_robot_scene.py`、`_cr12_layout_b_scenario.py`、`_cr12_arm_link_gravity.py`、挂载与原始物理配置。 |
| 运输、几何及物理保护 | `_cr12_task_station_planar_contract.py`、`_cr12_point_to_point.py`、`_cr12_workpiece_pairs.py`、运输包络与原碰撞细化。 |
| 传感器、交付 | `_cr12_rgbd_scan.py`、`_cr12_drawable_scan.py`、`_cr12_scanner_measurement.py`、相机采集与原始测量配置。 |
| 生命周期接口 | `assignment_cr12_execution_adapter.py`、多机 bridge、Authority/回执、奖励和双退役接口。 |
| 正式配置与实验入口 | R1 的 `s2a_r6h_r1_startup_boundary_v1.json`、公共 Force/重力、运动档、scene、route planner、departure、`cr12_skin_n4_v1.csv`，以及 `_cr12_surface_contract.py` 和 `_cr12_m2_a_representative.py`。 |
| 独立审阅、测试 | `review_cr12_formal_servo.py`、`_cr12_multi_robot_review.py`、`_cr12_surface_delivery_review.py` 及已有定位、运输和扫描定向测试。本轮新增的真实 OFF 边界重放位于本机证据目录。 |
| AgentRead | 本轮两份报告、TASK_PROGRESS、REPORT_INDEX；保留 R4、H、R1 的历史结果与复现路径。 |
| 单独决定 | 历史显式/Acceleration/C1 和早期诊断，`generate_mesh_viewpoint_csv.py`、`analyze_cr12_m3n50_recovery.py`、M3/N50 CPU 配置与测试等跨阶段修改。现有 diff 无法判定作者与提交归属，勿按文件名批量纳入或删除。 |

新清单有 **29 项未跟踪且未忽略的仓内冻结依赖**。与 H 相比，旧 surface `s2a_r6g_native_force_integrated_v1.json` 在当前 29 项中由 R1 surface 取代；旧 surface 仍用于恢复 H。人工选择范围时应逐项核对 `untracked_frozen`，包括审阅工具、配置和任务 CSV。另有四份本地派生 USD 和一份外部安装资产，均不在 Git 索引内。

| 需本地恢复的文件 | 实跑 SHA-256 前 16 位 | 恢复来源 |
|---|---|---|
| cr12_fixed_lift0.usd | c4e055af6761c032 | 用户保留的 fixed_lift0_v1/usd 同一套派生层 |
| cr12_fixed_lift0_base.usd | fbd99d337da7da6c | 同套 configuration 层 |
| cr12_fixed_lift0_physics.usd | 510df633a3ea4863 | 同套 configuration 层 |
| cr12_fixed_lift0_sensor.usd | 6dfda580d7c232a1 | 同套 configuration 层 |
| box_high.usda | fae119da855cad68 | 本机 Isaac Sim 的 omni.physx.internal 安装资产 |

原派生 URDF 及 `prepare_cr12_fixed_asset.py` 可说明来源。恢复同一次验收时应取原资产并对照清单的完整哈希；没有重新生成 USD。干净 checkout 尚须上述资产与匹配的安装环境。忽略目录 `logs/scan_assignment` 下没有已跟踪文件，历史原始实验、冻结回执及仅本地的重放脚本需要独立保留。无需将原始 Journal、点云、图像、缓存或大备份提交。没有改动忽略规则、清理历史或执行 Git 写操作。

## 提交准备的待决事项

当前本机具备人工审阅和选择提交的条件。用户需要决定 29 个仓内冻结依赖、相关共享设施和跨阶段历史修改的提交边界，并保留旧审阅源码的恢复路径。当前工作树无已暂存大文件；受检变更中最大文件约 0.31 MB，内容哈希筛查未发现整文件重复，常见凭据特征未命中。机器专属路径逐项列在清单的 machine_paths，需区分历史出处与本机安装设置。用途未确认的文件原位保留。

本轮工程整理包括一项离线消费者修复、两份报告、两处导航和本地必要证据。实际运行与当前工厂的输入差异仅为该审阅文件；已验收执行行为完整保留。Git 写操作为零，S3、S4 和训练均未启动。
