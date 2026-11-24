# R1–R8 手动提交清单

**直接建议审阅 66 个路径，共 2,092,286 字节。** 当前 HEAD 还缺少前置组 P 的工作树版本。P 单列 24 个路径、622,298 字节；如用户决定一次包含两组，共 90 个路径、2,714,584 字节。H 的 13 个较早阶段路径保持在工作树。I 为 0 项。大小按当前文件完整逻辑字节计算，包含本清单、正式报告及两份完整导航文件，并非补丁大小。

建议先逐项核对 A–F，再决定 P 是已在前置提交中交付，还是本次随同提交。P 包含已存在的业务与控制适配；本次只改了其中 M2-A 的资产参考。R4 的 CPU 测试直接导入前置 preclaim，后者所在模块导入 Study 和 M1 分析模块。R4/R7 准入还固定了代表性场景和 A2 映射。共同文件 _cr12_multi_robot_runtime.py、_cr12_multi_robot_review.py 和 _cr12_m2_a_representative.py 跨阶段。逐个审阅完整功能差异，勿遗漏配对的接口与审阅逻辑。

H 中两份 M1 数值表及两套 M1 测试用于重跑更早的域分析；若希望同时交付整个 M1 历史分析套件，由用户另行决定。两个导航文件已有 11 月 22 日 M 系列条目。H 的旧报告留在工作树时，仅选 R1–R8 与本轮导航段落；提交完整导航则须同时处理旧报告链接。R1–R8 归档继续保留指向原始本地实验证据的链接。

状态沿用 Git porcelain。M 表示已跟踪修改，?? 表示新路径。前缀均相对仓库根目录。

## A · 里程碑源码及 reviewer 模块

8 个路径。

- `??` · 7,679 B · `scripts/environments/_cr12_high_configuration_drive_pair.py`
- `??` · 6,120 B · `scripts/environments/_cr12_high_configuration_fresh_pair.py`
- `M` · 20,324 B · `scripts/environments/_cr12_high_configuration_probe.py`
- `M` · 14,587 B · `scripts/environments/_cr12_high_configuration_supervision.py`
- `??` · 8,971 B · `scripts/environments/_cr12_r4_d1_representative.py`
- `??` · 5,151 B · `scripts/environments/_cr12_r4_d1_review.py`
- `??` · 5,962 B · `scripts/environments/_cr12_r7_d1_k1.py`
- `??` · 3,161 B · `scripts/environments/_cr12_r7_d1_k1_review.py`

## B · 独立版本化配置

6 个路径。

- `??` · 543 B · `scripts/environments/configs/cr12_full_arm_drive_tuned_r8_v1.json`
- `??` · 1,040 B · `scripts/environments/configs/cr12_j4_stiffness_candidate_r6_v1.json`
- `??` · 480 B · `scripts/environments/configs/cr12_m3n50_r1_t13_r4_drive_v1.json`
- `??` · 542 B · `scripts/environments/configs/cr12_m3n50_r1_t13_r7_d1_k1_v1.json`
- `??` · 5,722 B · `scripts/environments/configs/cr12_physical_candidate_r1300_v1.json`
- `??` · 17,164 B · `scripts/environments/configs/cr12_physical_dynamics_candidate_r2_v1.json`

## C · pre 数据、来源与字节属性

17 个路径。

- `??` · 424 B · `scripts/environments/configs/.gitattributes`
- `??` · 7,464 B · `scripts/environments/configs/pre/README.md`
- `??` · 6,185 B · `scripts/environments/configs/pre/representative/asset_reference_v1.json`
- `??` · 143,882 B · `scripts/environments/configs/pre/representative/m2_a_reference.json`
- `??` · 145,830 B · `scripts/environments/configs/pre/representative/r4_reference.json`
- `??` · 11,144 B · `scripts/environments/configs/pre/scene/carrier_transfer_scene_fixture_03.json`
- `??` · 104,037 B · `scripts/environments/configs/pre/scene/mounted_transfer_scene_fixture_02.json`
- `??` · 206,794 B · `scripts/environments/configs/pre/station/failure_pair.json`
- `??` · 48,437 B · `scripts/environments/configs/pre/station/first_boundary_checks.json`
- `??` · 19,325 B · `scripts/environments/configs/pre/station/history_terminal_cache.json`
- `??` · 26,939 B · `scripts/environments/configs/pre/station/planar_candidate.json`
- `??` · 71,941 B · `scripts/environments/configs/pre/station/terminal_cache.json`
- `??` · 249,061 B · `scripts/environments/configs/pre/station/trajectory.csv`
- `??` · 1,501 B · `scripts/environments/configs/pre/tuning/common.json`
- `??` · 25,151 B · `scripts/environments/configs/pre/tuning/isolated_inputs_v1.json`
- `??` · 142,287 B · `scripts/environments/configs/pre/tuning/nominal_arc.csv`
- `??` · 1,552 B · `scripts/environments/configs/pre/tuning/r7_station_reference_v1.json`

## D · 定向 CPU 测试

12 个路径。

- `M` · 15,236 B · `source/isaaclab_tasks/test/test_cr12_acceleration_diagnostic_contract.py`
- `M` · 7,714 B · `source/isaaclab_tasks/test/test_cr12_arm_positioning_session.py`
- `M` · 15,924 B · `source/isaaclab_tasks/test/test_cr12_carrier_transfer_supervisor.py`
- `M` · 4,948 B · `source/isaaclab_tasks/test/test_cr12_delayed_first_route.py`
- `??` · 9,026 B · `source/isaaclab_tasks/test/test_cr12_high_configuration_drive_pair.py`
- `M` · 7,821 B · `source/isaaclab_tasks/test/test_cr12_high_configuration_probe.py`
- `M` · 12,764 B · `source/isaaclab_tasks/test/test_cr12_mounted_transfer_supervisor.py`
- `??` · 2,713 B · `source/isaaclab_tasks/test/test_cr12_persistent_inputs.py`
- `??` · 4,908 B · `source/isaaclab_tasks/test/test_cr12_r4_d1_representative.py`
- `??` · 2,516 B · `source/isaaclab_tasks/test/test_cr12_r7_d1_k1.py`
- `M` · 26,166 B · `source/isaaclab_tasks/test/test_cr12_task_station_planar_contract.py`
- `M` · 7,160 B · `source/isaaclab_tasks/test/test_cr12_two_task_candidate_math.py`

## E · 阶段报告、历史失败记录与导航

15 个路径。

- `??` · 27,817 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261123/CR12_AGV_PHYSICAL_PARAMETER_AUDIT_AND_CANDIDATE_REVISION_REPORT.md`
- `??` · 16,800 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261123/CR12_D1_K1_M3N50_R1_T13_NATIVE_COMPLETION_REPORT.md`
- `??` · 15,154 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261123/CR12_D1_M3N50_R1_T13_REPRESENTATIVE_NATIVE_COMPLETION_REPORT.md`
- `??` · 13,988 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261123/CR12_HIGH_CONFIGURATION_B0_D1_NATIVE_DRIVE_LIMIT_COMPARISON_REPORT.md`
- `??` · 16,913 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261123/CR12_HIGH_CONFIGURATION_DRIVE_WRITE_INTERFACE_CPU_REPAIR_REPORT.md`
- `??` · 15,445 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261123/CR12_HIGH_CONFIGURATION_FRESH_B0_D1_NATIVE_PAIR_EXECUTION_REPORT.md`
- `??` · 15,559 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261123/CR12_HIGH_CONFIGURATION_FRESH_B0_D1_NATIVE_PAIR_PREPARATION_REPORT.md`
- `??` · 12,247 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261123/CR12_J4_BOUNDED_OFFLINE_ATTRIBUTION_AND_POSE_RECONSTRUCTION_REPORT.md`
- `??` · 16,131 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261123/CR12_J4_STIFFNESS_K0_K1_BOUNDED_NATIVE_RESPONSE_REPORT.md`
- `??` · 23,672 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261123/CR12_MANUFACTURER_DRIVE_INERTIA_CANDIDATE_DESIGN_REPORT.md`
- `??` · 13,276 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261124/CR12_GAIN_TUNER_ASSISTED_BOUNDED_FULL_ARM_DRIVE_TUNING_REPORT.md`
- `??` · 13,389 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261124/CR12_R1_R8_MANUAL_COMMIT_MANIFEST.md`
- `??` · 13,174 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261124/CR12_R1_R8_MILESTONE_CLOSURE_AND_PERSISTENT_CONFIG_DEPENDENCY_CLEANUP_REPORT.md`
- `M` · 99,555 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/REPORT_INDEX.md`
- `M` · 281,976 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/TASK_PROGRESS.md`

## F · 复算、运行与监督工具

8 个路径。

- `??` · 10,832 B · `scripts/environments/audit_cr12_dynamics_r2.py`
- `??` · 11,805 B · `scripts/environments/audit_cr12_physical_candidate.py`
- `??` · 6,879 B · `scripts/environments/review_cr12_full_arm_tuning.py`
- `??` · 12,598 B · `scripts/environments/run_cr12_full_arm_tuning.py`
- `M` · 5,787 B · `scripts/environments/run_cr12_high_configuration_probe.py`
- `??` · 10,816 B · `scripts/environments/run_cr12_j4_stiffness_probe.py`
- `??` · 7,302 B · `scripts/environments/supervise_cr12_full_arm_tuning.py`
- `??` · 4,875 B · `scripts/environments/supervise_cr12_j4_stiffness_probe.py`

## P · 前置或混合功能，须人工确认

24 个路径。

- `M` · 31,326 B · `scripts/environments/_cr12_arm_positioning_session.py`
- `M` · 3,925 B · `scripts/environments/_cr12_demo_reference.py`
- `M` · 9,935 B · `scripts/environments/_cr12_demo_spec.py`
- `M` · 12,810 B · `scripts/environments/_cr12_layout_b_profile.py`
- `M` · 22,900 B · `scripts/environments/_cr12_layout_b_scenario.py`
- `??` · 16,779 B · `scripts/environments/_cr12_m2_a_representative.py`
- `M` · 43,686 B · `scripts/environments/_cr12_multi_robot_business_review.py`
- `M` · 19,972 B · `scripts/environments/_cr12_multi_robot_camera.py`
- `M` · 41,920 B · `scripts/environments/_cr12_multi_robot_handoff_review.py`
- `M` · 61,136 B · `scripts/environments/_cr12_multi_robot_numeric_review.py`
- `M` · 32,674 B · `scripts/environments/_cr12_multi_robot_review.py`
- `M` · 111,658 B · `scripts/environments/_cr12_multi_robot_runtime.py`
- `M` · 10,094 B · `scripts/environments/_cr12_native_bounded_training.py`
- `M` · 11,477 B · `scripts/environments/_cr12_reselected_control.py`
- `M` · 21,919 B · `scripts/environments/_cr12_single_view_capture.py`
- `??` · 23,329 B · `scripts/environments/analyze_cr12_m3n50_domain.py`
- `??` · 20,144 B · `scripts/environments/analyze_cr12_m3n50_recovery.py`
- `??` · 3,171 B · `scripts/environments/configs/cr12_layout_b_m3n50_a2_cpu_integration_v1.json`
- `??` · 1,668 B · `scripts/environments/configs/cr12_layout_b_m3n50_m2_a_r1_t13_native_v1.json`
- `??` · 19,050 B · `scripts/environments/configs/cr12_m3n50_m1_cpu_v1/cr12_layout_b_m3n50_cpu_candidate_v1.json`
- `M` · 38,685 B · `scripts/environments/run_cr12_carrier_transfer.py`
- `M` · 24,717 B · `scripts/environments/run_cr12_native_bounded_training.py`
- `??` · 23,641 B · `source/isaaclab_tasks/test/test_cr12_m3n50_a2_integration.py`
- `M` · 15,682 B · `source/isaaclab_tasks/test/test_cr12_multi_robot_native.py`

## H · 更早阶段，默认不纳入

13 个路径。

- `??` · 338,829 B · `scripts/environments/configs/cr12_m3n50_m1_cpu_v1/pair_evidence.json`
- `??` · 380,652 B · `scripts/environments/configs/cr12_m3n50_m1_cpu_v1/reference_schedule.json`
- `??` · 26,624 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261122/M3_N50_M1_CPU_DOMAIN_READINESS_REPORT.md`
- `??` · 22,586 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261122/M3_N50_M1_R1_EXECUTION_FEASIBILITY_RECOVERY_REPORT.md`
- `??` · 6,098 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261122/M3_N50_M1_R1_MINIMAL_PRODUCTION_CHANGE_PROPOSAL.md`
- `??` · 20,842 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261122/M3_N50_M1_R2_A_FORMAL_A2_CAMERA_TIMING_INTEGRATION_REPORT.md`
- `??` · 9,261 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261122/M3_N50_M2_A_R1_PHYSICS_BACKEND_CONSISTENCY_REVIEW.md`
- `??` · 10,797 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261122/M3_N50_M2_A_REPRESENTATIVE_NATIVE_B_C_EXECUTION_AND_REVIEW.md`
- `??` · 14,125 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261122/M3_N50_M2_A_REPRESENTATIVE_NATIVE_EXECUTION_REPORT.md`
- `??` · 37,803 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261122/M3_N50_TASK_DOMAIN_AND_EFFECTIVE_NATIVE_TRAINING_DESIGN.md`
- `??` · 6,716 B · `source/isaaclab_tasks/test/test_cr12_m2_a_native_preflight.py`
- `??` · 8,819 B · `source/isaaclab_tasks/test/test_cr12_m3n50_cpu_domain.py`
- `??` · 9,688 B · `source/isaaclab_tasks/test/test_cr12_m3n50_recovery.py`

## I · 用途待确认的工作树路径

0 个路径。


## G · 继续保留在本地

整个 logs/scan_assignment/，包含各轮 prepared、preflight、逐步物理日志、reviewer、Kit 配置、图片和视频；四个用户管理的派生 USD、缓存及训练 checkpoint 均排除。原报告和版本化参考另列于 E、C。没有修改 .gitignore。

建议集合（含 P）中最大的五个文件为：

- 281,976 B · `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/TASK_PROGRESS.md`
- 249,061 B · `scripts/environments/configs/pre/station/trajectory.csv`
- 206,794 B · `scripts/environments/configs/pre/station/failure_pair.json`
- 145,830 B · `scripts/environments/configs/pre/representative/r4_reference.json`
- 143,882 B · `scripts/environments/configs/pre/representative/m2_a_reference.json`
