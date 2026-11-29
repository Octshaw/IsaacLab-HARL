# S2 收口后工程资产盘点与保留评估（C1）

**Classification**　`S2-POST-CLOSURE-C1-READ-ONLY-ARTIFACT-INVENTORY-COMPLETE-AWAITING-GPT-REVIEW`  
**盘点范围**　`E:/Project/IsaacLab_HARL`，2026-11-29，Asia/Shanghai。`L/` 表示 `logs/scan_assignment/`，`T/` 表示 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`AR/` 表示 `T/AgentRead/`。GB/MB 为十进制，GiB 为 2³⁰ B。下文运行结论均引用历史证据。本次仅检查资产、身份与读取关系。

## 1. Executive Summary｜结论

盘点基线为 **137,520,336,176 B，27,014 个文件，6,533 个子目录**。NTFS 文件分配量合计 **106,497,781,175 B**。E 盘可用 **110,210,433,024 B（102.64 GiB）**。L 下 247 批占全工程 98.99%；其中主要负担是两套正式证据和大量不同历史试验的完整 Journal。

**推荐 Balanced。** 它保留两套 4/4 完整原流、两套扫描、现有核心回放和训练恢复材料。空间主要来自两份已有控制归约的 M3/N50 研究流，以及一份可按首错精确留尾的无效工程首轮。预计净减约 **10.325 GB 逻辑空间**，按现有分配与不压缩留窗估算，E 盘可用量约增 **4.87 GB**。Conservative 仅净减 **7.281 MB**；Deep 约 **16.693 GB**，还会放弃 W8 和三组不同增益试验的全长复核能力。后两案数字均以完成相应原始留窗为前提。

R2 的 157 项直接输入、32 项资产均存在。29 项提交前未跟踪的仓内依赖已全部入 HEAD。R4 的 145 项直接输入、32 项资产也均存在。两者共同依赖四层本机 USD 和一份安装资产；另需保留 ignored 下的冻结、原始证据及跨批次审阅源码。没有发现当前正式输入路径缺失。较早 Phase B 的九个权重路径确有缺失，单列于 §11。

## 2. Repository Snapshot｜Git 与本地边界

| 项目 | 本轮观测 |
|---|---|
| 分支 / HEAD | `main`，`6099301641825e57b82a2b7e1b4f305b09d2ba24`。本地保存的 `origin/main` 比 HEAD 少 6 个提交，本轮未查询远端。 |
| HEAD 时间及主题 | 作者与提交时间均为 2026-11-29 15:38:36 +08:00。`feat(cr12): complete and validate S2 native multi-robot execution`。提交正文记录 Force Drive、并行运输/定位、起步预算、工件保护、RGB-D/WORLD 交付、4/4/ACK、225.9→53.6 s、R4 与审阅资料留存及 S2 关闭。 |
| 盘点开始时 | `git --no-optional-locks status --porcelain=v2 --branch --untracked-files=all` 仅输出分支行；staged=0、tracked modified/deleted=0、非 ignored untracked=0。旧提交准备报告的 47/191 是旧时点。 |
| 跟踪 / 本地 | 3,514 个 HEAD/index 工作文件均在，工作树逻辑大小 187,197,060 B。除 `.git` 外另有 21,329 个本地未跟踪文件（136,839,356,522 B）；由干净状态可知这些文件均受忽略规则覆盖。`L/` 中 tracked=0。 |
| 正式配置 | `scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r6h_r1_startup_boundary_v1.json` 在工作树、index、HEAD 中存在。index blob `94b61602f702d55d4e7ee8bdffce6a82037a92b2`，工作文件 SHA-256 `9c8906ee862500c4437775dac908906f4c706db1d808cdf0d9c2c03e5755bf51`。 |
| 忽略范围 | `.gitignore` 覆盖 L 全树及其 .py、运行日志、outputs、results、checkpoint、USD、缓存、TEMP。历史已跟踪项仍受 Git 管理，例如 results 指南、`artifacts/cr12_shared_happo_abc_20261115/` 的八件归档。`.git/info/exclude` 另含 `/RAL/` 等本机规则；论文原件与构建输出均在本地。 |
| 交付增量 | 本基线先于写报告。C1 仅新增同目录的本报告和候选 CSV，两件均未暂存。历史报告、索引与进度原位保留。 |

## 3. Storage Inventory｜全工程盘点口径

元数据快照为 **15:59:28 +08:00**。E 盘总容量 **429,495,676,928 B**，已用 **319,285,243,904 B**，可用 **110,210,433,024 B**。先自顶向下列目录，再复用内存中的路径、属性与长度做各表聚合。元数据会话重建后核对了相同总数和字节。包括隐藏项和 Git 对象，不把外部安装及同级备份算入工程。遇到重解析点即跳过，本次为 0；无枚举错误。

对原有文件用仅属性句柄查询 `FileStandardInfo` 的分配量与链接数，对有压缩/稀疏属性的文件取 Windows 报告的压缩占用。159 个压缩文件、0 个稀疏文件，27,014 个文件链接数均为 1，检查中长度无变化。分配合计不含目录、MFT 整体开销、卷元数据及其他进程的写入，因此不能作为清理后的卷空闲读数。没有逐文件做内容哈希。

| 一级位置（含隐藏项） | 逻辑 B | 文件 |
|---|---|---|
| `logs/` | 136,127,229,554 | 16,625 |
| `.git/` | 493,782,594 | 2,171 |
| `results/` | 451,613,912 | 2,336 |
| `source/` | 321,156,901 | 3,165 |
| `assets/` | 51,686,405 | 19 |
| `docs/` | 42,743,575 | 385 |
| `scripts/` | 22,092,537 | 894 |
| `outputs/` | 4,206,776 | 1,232 |
| `RAL/` | 3,455,698 | 63 |
| `artifacts/` | 2,019,269 | 8 |
| `tools/` | 122,717 | 43 |
| `docker/` | 61,251 | 21 |
| `apps/` | 37,474 | 10 |
| `.pytest_cache/` | 18,255 | 5 |
| `.vscode/` | 15,141 | 7 |
| `.github/` | 13,950 | 10 |
| `.aws/` | 5,977 | 3 |
| `.agents/` | 0 | 0 |
| `TEMP/` | 0 | 0 |
| 根目录散文件 | 74,190 | 17 |

### 文件类型与目录内部构成

| 互斥文件类型 | 逻辑 B | 文件 |
|---|---|---|
| probe_trace.jsonl 运行主流 | 129,161,656,103 | 154 |
| JSON 回执、配置、审阅、诊断/结果 | 3,301,172,713 | 6,811 |
| 模型/优化器等张量文件 | 2,146,806,364 | 375 |
| 其他 JSONL，含账本、启动窗口、sidecar 等 | 643,152,351 | 948 |
| Git 内部全部（含 LFS） | 493,782,594 | 2,171 |
| 普通日志与文本 | 385,907,266 | 1,703 |
| synthetic_trace.jsonl，CPU fixture | 297,844,289 | 168 |
| 机器人/场景/CAD与历史资产备份 | 273,370,142 | 50 |
| CSV 任务输入、诊断、统计及曲线 | 171,602,488 | 568 |
| NumPy 数组（含 Depth） | 128,265,201 | 183 |
| 视频及动图 | 108,601,679 | 1,340 |
| Python 源码与脚本（含历史快照） | 94,191,873 | 5,652 |
| 栅格图像、RGB、图表及帧 | 83,401,473 | 650 |
| 点云 | 65,775,261 | 22 |
| Python 字节码、pytest 缓存 | 57,505,320 | 3,625 |
| 其他文档、源码、配置等 | 54,492,498 | 2,583 |
| 归档和压缩文件 | 52,808,561 | 11 |

`.git/objects` 为 434,635,898 B / 2,105 文件，`.git/lfs` 为 58,533,522 B / 22 文件。`git count-objects -v` 给出 3 个 pack、57,850 个 packed objects、2,094 个 loose objects、garbage=0。三类数据均留在原处。

`source/isaaclab_tasks` 为 315,665,916 B / 2,443 文件，其中 `T/AgentRead` 76,897,970 B / 1,230 文件；`T/assets/rokeaCR12/CR12.STEP` 单件 163,606,674 B，系用户提供的相机几何对照 CAD。`results/isaaclab` 为 298,433,899 B / 1,621 文件，`results/assignment_diagnostics` 为 110,829,012 B / 459 文件，`results/assignment_evaluation` 为 42,243,554 B / 245 文件。`outputs` 的 Hydra 配置含当次 overrides；`artifacts` 有已跟踪的 W0/W1。`RAL/paper/build` 2,580,256 B / 37 文件，连同论文目录原位保留。TEMP 当前无文件。

按实际目录名交叉切片，L 下的 episode_000 合计 62,204,286,183 B / 212 文件（旧 Native 也有直接写到 attempt_01 的布局）；cpu_artifacts 为 297,987,995 B / 650 文件，repro 为 1,009,851,021 B / 10,397 文件。在 L 内按路径段 before/source_before/original_sources/native_version 归集到的历史源码和配置快照为 35,343,834 B / 1,582 文件。这些切片相互可嵌套，不能相加或用作删除选择器。

同一类型可能承担不同证据功能。`depth.npy` 22 件共 24,136,448 B；`pointcloud_world.ply` 22 件共 65,775,261 B；`camera_rgba.png` 234 件共 6,416,487 B。诊断大项包括 `joint_tracking_diagnostic.jsonl` 49,155,714 B、`analysis_02_native.json` 85,101,902 B 和同名 CSV 39,485,022 B。图表、视频、JSON 归约都已计入上表。十一月长 pilot 中 .pt 48 件共 710,969,896 B，C3-C 的三个 CPU/Native/恢复批次各约 397 MB，职责不同。压缩包包括 7 个 ZIP（48,295,198 B）；另有旧源码/配置快照和仓外恢复包，后者单列于 §6。

## 4. Major Space Consumers｜大目录与单文件

下表从目录到单个文件定位，目录已包含该行的最大文件。完整 R4 Journal 占 **16.509 GB 逻辑 / 7.907 GB 已分配**；这项受保护。大文件的类别和用途见 §5–8。

| L 下的实际批次 | 批次 GB | 文件 | 最大文件（批次相对路径） | 单文件 GB |
|---|---|---|---|---|
| `s2_b_r4_standard_servo_runtime` | 16.747 | 60 | `launch01/attempt_01/episode_000/probe_trace.jsonl` | 16.509 |
| `20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward` | 6.855 | 70 | `attempt_01/probe_trace.jsonl` | 6.739 |
| `20261115_cr12_fixed5s_handoff_forced_continue_happo_01` | 6.850 | 67 | `attempt_01/probe_trace.jsonl` | 6.710 |
| `20261114_cr12_fixed5s_handoff_gui_cc0f42eb` | 6.846 | 64 | `attempt_01/probe_trace.jsonl` | 6.728 |
| `20261124_m3n50_m2_b_c1_r1_t13` | 6.420 | 15 | `attempt_01/episode_000/probe_trace.jsonl` | 6.304 |
| `s2_b_assigned` | 6.185 | 20 | `attempt_01/episode_000/probe_trace.jsonl` | 6.101 |
| `20261124_m3n50_m2_b_r2_c1_w8_compact` | 6.059 | 16 | `attempt_01/episode_000/probe_trace.jsonl` | 5.898 |
| `s2_b_r5_b_r4_integrated_native` | 6.031 | 63 | `launch02/attempt_01/episode_000/probe_trace.jsonl` | 4.327 |
| `20261123_cr12_phys_r7_m3n50_d1_k1_t13` | 4.581 | 20 | `attempt_01/episode_000/probe_trace.jsonl` | 4.495 |
| `20261105_cr12_handoff_closeout_recovery` | 4.377 | 371 | `attempt_01/probe_trace.jsonl` | 4.161 |
| `20261123_cr12_phys_r4_m3n50_d1_t13` | 4.352 | 16 | `attempt_01/episode_000/probe_trace.jsonl` | 4.271 |
| `20261105_cr12_fixed5s_handoff` | 4.313 | 310 | `attempt_01/probe_trace.jsonl` | 4.181 |
| `20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking` | 4.230 | 608 | `attempt_01/probe_trace.jsonl` | 4.073 |
| `20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall` | 4.163 | 93 | `attempt_01/probe_trace.jsonl` | 4.062 |
| `s2_b_r6_h_r1_carrier_startup_budget` | 3.772 | 50 | `launch01/attempt_01/episode_000/probe_trace.jsonl` | 3.698 |
| `20261122_m3n50_m2_a` | 3.604 | 32 | `attempt_01/episode_000/probe_trace.jsonl` | 3.535 |
| `20261122_s3_exp_p1_b_10_300_headless_long_pilot` | 3.470 | 91 | `attempt_01/episode_000/probe_trace.jsonl` | 2.729 |
| `s2_b_r3_standard_servo` | 2.819 | 93 | `03_full/attempt_01/probe_trace.jsonl` | 2.507 |

文件密集度最高的批次包括 `L/20261025_cr12_hold_camera`（882 件、567,969,292 B）、`L/20261125_m3n4_r6_r3`（704 件、162,647,483 B）、`L/20261020_cr12_task_station_planar_motion`（638 件、326,412,784 B）和 N21（608 件、4,229,642,739 B）。十月 L 批次合计 8,136 件、4,914,680,165 B，含 mounted、停车、双任务、扫描与 M2 交接等不同里程。清理文件数量与腾出磁盘字节是两个不同的决策尺度。

## 5. Experiment Inventory｜主要实验与继承关系

下表为批次总量，覆盖同一目录下的不同角色或 attempts；与第 4 节重叠。表内状态来自原报告、原审阅及紧凑文件。目录里的个别 A 文件优先于批次 B 建议，精简对象严格限于 CSV 中的文件集合。

| 实际批次（L 下） | 逻辑 GB / 文件 | 既有结果及独立证据 | 本次保留判断 |
|---|---|---|---|
| `s2_b_assigned` | 6.185 / 20 | 三机 [0,2,3]，原方案 0/4。P9836 的 J4 候选超过 35 mrad。first_failure_replay 与 timeline 定位原因，原 Journal 仍支撑历史对齐。 | B1 原始失败前缀 |
| `s2_b_r3_standard_servo` | 2.819 / 93 | 隔离伺服验证，r1/t2 到位，同时发现相机冻结。含逐轴曲线、反馈与多次 App 收据。 | B1，在完整集成前解释控制/相机边界 |
| `s2_b_r3_r1_camera_follow_second_trajectory` | 2.593 / 70 | 两条独立扫描与动态 mounted Camera、WORLD 位姿重算。 | B1，早于整机 4/4 |
| `s2_b_r4_standard_servo_runtime` | 16.747 / 60 | 低速指定分配 4/4，ACK=1，225.9 s。保存 Journal、4 组原件、原合同与恢复入口。 | A，仅 ETA 列 C |
| `s2_b_r5_speed_integration` | 2.621 / 60 | A 短弧及 B 运输有实际反馈；C 为 CPU 排程；D 在源 2189 旧门控终止。C/schedule 被 R1 回放读取。 | B1；直接回放依赖 A |
| `s2_b_r5_b_r4_integrated_native` | 6.031 / 63 | launch01 工厂掉合同；修复后的 launch02 出现独立物理碰撞，3/4、ACK=0。两次结论不同。 | launch01 Journal 为 B3；launch02 Journal 和共享审阅代码 A，其余 B1 |
| `s2_b_r5_b_r5_t1_contact_diagnosis` | 0.003 / 9 | fast/slow NPZ、来源及 comparison 索引把接触追到工件形状预检遗漏；承接 R6。 | B1，独立诊断 |
| `s2_b_r6_b_pure_native_acceleration` | 0.502 / 38 | 原生 Acceleration 生效，k1624 定位超时，端误差 398.519 mm、49.712°。F/check_entry.py 需从旧原流取 context。 | B1 原流及 pure_paired.npz |
| `s2_b_r6_c_native_acceleration_gain_tuning` | 0.512 / 65 | 三组有效 gain、共 4,860 配对，受载偏差约 0.28–0.29 m；另有缺 task_id 的工程首错。 | 仅三个有效 Journal 为 B2，数组、失败身份保留 |
| `s2_b_r6_d_arm_gravity_disabled_comparison` | 0.172 / 27 | 同参考对照，臂节关闭重力后的 Acceleration 真实响应。 | B1，完整对照 |
| `s2_b_r6_e_native_force_gravity_disabled` | 0.172 / 26 | 同参考 540 拍，对照 Force，第二周期 RMS 32.847 → 6.302 mm。 | B1；G 所读 loaded_candidate 列 A |
| `s2_b_r6_f_native_force_full_positioning` | 0.211 / 29 | 完整局部 r1/t1，121 合格样本、5.541667 s（R4 37.500 s），无禁止接触；保留 force_paired、waypoint 样本及原流。 | B1；G 所读 loaded_candidate 列 A |
| `s2_b_r6_g_native_force_formal_integration` | 0.011 / 20 | CPU 集成准备、静态形状检查；本目录的 launch01 承载后续原 H 首运失败原流 7,379,825 B。 | A 保护历史输入/回放链 |
| `s2_b_r6_h_native_force_full_acceptance` | 0.000 / 7 | 首运预算 0.10713991983 > 0.1，P2 停止，0/4、ACK=0；此处含结论和独立测量，原运行在 G/launch01。 | A 保护 R1 复核链 |
| `s2_b_r6_h_r1_carrier_startup_budget` | 3.772 / 50 | CPU 重放 r1/t2 修为 0.08874100030；残余速度和 1 mm 扰动负例仍拒绝。其 launch01 才是 R2 正式 Native。 | A，保留 CPU、原源码及 R2 原件 |
| `s2_b_r6_h_r2_native_revalidation` | 0.000 / 17 | OFF 之后的相位转换在原始首遍触发消费者中断；同一原流修复数值边界后联合 PASS，保存首次未完整签核和六个负例。 | A，仅 ETA 列 C |
| `20261123_cr12_phys_r4_m3n50_d1_t13` | 4.352 / 16 | M3/N50 D1，J4 在 4849 首拒，0 完成；独立归约在 r4_control_and_delivery。 | B2 单一原流；D1 对照 |
| `20261123_cr12_phys_r7_m3n50_d1_k1_t13` | 4.581 / 20 | D1+K1，同点误差 35.001855→23.345639 mrad，后于 5098 J2 首拒，0 完成。 | B2 单一原流；保留归约 |
| `20261124_m3n50_m2_b_c1_r1_t13` | 6.420 / 15 | P7090 W5 owner 未释放，0/50；真实窗口是 tracked 测试的 fixture。 | B1 全流，绝对偏移不可挪用 |
| `20261124_m3n50_m2_b_r2_c1_w8_compact` | 6.059 / 16 | W8 下 P9793 达稳、P9836 WAITING_DATA 截止；有效前缀，关闭部分完成。 | B3 仅原流，保留相机原始窗口后才可精简 |
| `20261114_cr12_fixed5s_handoff_gui_cc0f42eb` | 6.846 / 64 | staggered nearest 4/4、ACK，视频与独立事务审阅各有原件。 | B1，旧优先保护原流 |
| `20261115_cr12_fixed5s_handoff_forced_continue_happo_01` | 6.850 / 67 | 878 D12，一次 reviewed HAPPO 更新，W0/W1 权重、严格加载与业务原始流。 | B1，provider 仍读取旧位置 |
| `20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward` | 6.855 / 70 | nearest 3/4、末项 handoff 失败；正奖励、三笔扫描与末边界提供独立对照。 | B1，保留旧保护 |
| `20261119_cr12_fixed5s_handoff_s3_c2_n19_long_wall` | 4.163 / 93 | 334 D12+8，P4018 r1/t29 J3 首错，独审未完整；另有 N20 前缀分析。 | B1，旧逐路径保护 |
| `20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking` | 4.230 / 608 | 实测跟踪、原流与 sidecar；N31 使用紧凑诊断对齐 N30 的 11 个共同 Physics。 | B1，原流保留候选/前次有效目标的再判能力 |
| `20261120_s3_c2_n30_high_configuration_native_retest` | 0.645 / 52 | 高配置 Native 有效前缀 66/120；N31 合并了 67 个边界。audit_cr12_physical_candidate.py 还读 analysis 与 six_axis_response。 | B1，保留原流与回归输入 |
| `20261105_cr12_handoff_closeout_recovery` | 4.377 / 371 | W1 c6683 超时，3/4、ACK=0；已有投影，owner release/deadline 的新时序问题仍需原流。 | B1，延续早期 KEEP_RAW |
| `20261105_cr12_fixed5s_handoff` | 4.313 / 310 | W5 早期共享四任务，557 槽，独审；后续 GUI 复用冻结输入。 | B1，不与 W1 合并为相同证据 |
| `20261122_m3n50_m2_a` | 3.604 / 32 | M3/N50 r1/t13 已运输到站，P4029 命令拒绝、0 完成；D1、D1+K1 继续对齐这段原控制响应。 | B1，保留历史原对照 |
| `20261122_s3_exp_p1_b_10_300_headless_long_pilot` | 3.470 / 91 | 先前 10/300 pilot，374 D12、11 个 S10，含优化状态；早期收口记载无 Native on-policy 正奖励。 | B1，完整更新/恢复链 |

R5-A 各轮测试了不同时间律、终点保持和 J1 阻尼，R5-B-R1 用 79 个反馈复现旧门控，R5-B-R2 的受控 r2/t3 用 11.116667 s 达稳。R5-B-R3 形成正式点到点合同。R5-B-R4 的两轮、R5 旧 D 虽出现相近的源步或失败标签，合同和执行身份各异。普通调参/工程重测留在相应批次；本轮没有证据证明所有近似名称的 Journal 互为副本。

11 月以前的批次沿用已有历史清单的项目身份。11 月 22 日旧全库盘点给出 190 个整组条目，本次逐目录重新计量；旧表的 190 个批次本轮均定位到；现有 L 共 247 批。10 月 30 日 M2 是分区运行、266 D12、4 RGBA/ACK 的对照，不能替代后来的共享多机原件。早期 `results` 的 Fixed12、100k best/final、cooldown 消融和 contract_c 后期退化用于不同研究判断。对未逐 attempt 复核的组，本表只给批次级保留建议。

## 6. Core Evidence and Reproduction Dependencies｜正式执行、复核与恢复

### 最终 R2 的输入、实跑与签核分布在不同位置

| 用途 | 当前实际位置与证据 |
|---|---|
| 再次执行的源码与配置 | 入口 `scripts/environments/run_cr12_native_bounded_training.py`，正式 surface 见第 2 节。`L/s2_b_r6_h_r1_carrier_startup_budget/formal_candidate.json` 的 `direct_input_sha256` / `asset_sha256` 分开登记 157 / 32 项，两表无重叠。清单实测 SHA-256 为 `cb90791db330c7d3fac534dee1b4a1cf23441147939bcb548bf6276ecbf9a76a`。 |
| 当前 Git 状态 | 157/157 均存在且已在 HEAD/index；32/32 资产存在，27 项已在 HEAD/index，4 项仓内 ignored，1 项外部。`L/s2_b_r6_h_r2_native_revalidation/commit_inventory.json` 的 `untracked_frozen` 共 34 个当时未入索引的身份，扣除四层 USD 和外部文件，原 29 个仓内提交候选现为 **29/29 tracked**。逐项查路径、HEAD 与索引；未对全部输入逐个重新做哈希。 |
| 当时启动的身份 | `L/s2_b_r6_h_r1_carrier_startup_budget/launch01` 下 40 文件、3,771,978,342 B。父 `attempt_01/pilot.json` 和子 `attempt_01/episode_000/preflight.json` 的文件哈希相同，但 `review_run.py` 需要两条路径；它们与独立的候选登记清单分别保留。R2 目录另有 `launch_record.json`、`child_environment.json`、`wall_clock.json`。 |
| 原始 Journal | 上述 `launch01/attempt_01/episode_000/probe_trace.jsonl` 为 **3,698,159,399 B**。历史审阅读取 1,012,661 行，记录 SHA-256 `93b7cbf8ea1b758d6925f172bd2fd32acaee69cd5ff7e9b902faec96fde98bb7`。它支持逐事务/Physics 复核、数值消费者和扫描业务关联。本次核对文件长度、NTFS 分配量（1,782,702,080 B）及已有身份，未重读整流。 |
| 扫描与业务 | 同一 `episode_000/capture/` 有四组、24 件、19,209,216 B。每组 `camera_rgba.png`、`capture.png`、`depth.npy`、`pointcloud_world.ply`、`metadata.json`、`capture_metadata.json` 均保留。四对 PNG 各自字节一致；交付审阅分别打开账本引用原图与交付副本，核对像素、文件身份及两份元数据。`nearest_reward.jsonl`、`entry_trace.jsonl`、`result.json`、`probe_result.json` 与父级 `native.json`、`owner.json` 连接扫描、OFF、交付、退役、ACK 与资源关闭。 |
| 独立审阅与 OFF 修复 | `launch01/attempt_01/s2_natural_independent_review.json` 保存首遍读取和数值消费者 INCOMPLETE。`L/s2_b_r6_h_r2_native_revalidation/{numeric_replay.json,acceptance_facts.json,reopened_scans.json}` 支持修复后同流重放、联合 4/4/ACK=1、四个 WORLD 点云独立复算。`check_hold_transition.py` 保留 6 个 OFF 转换反例，`review_numeric_repair.py` 导入 `review_run.py`，后者跨目录从 `L/s2_b_r5_b_r4_integrated_native/review_once.py` 导入 `MeasurementReader`。`verify_outcome.py` 的重开图像/点云逻辑也保留。 |
| 运行时源码与当前版本 | `post_review_source_delta.json` 记载唯一的离线审阅器版本差。`L/s2_b_r6_h_r2_native_revalidation/native_version/review_cr12_formal_servo.py` 实核为 `87b70dac23496b3c2fb97f690db57104fcaebc0744e2c9c8137c01f4a44c9c7d`；已提交的 `scripts/environments/review_cr12_formal_servo.py` 实核为 `447d9fcd077b22209f2389b4fb0f6b1f51e41cc946eb4c2e8e0da81200d161f6`。复原当时的字节需要旧件与原清单；重做修复后的签核需当前消费者。其余项的一致性依据原始冻结/差异记录，本次未独立重复全清单字节核验。 |

历史验收适用于正常初态、外部指定 [0,2,3]、r1/t2 后接 t1、M=3/N=4、容量 10/300。53.6 s、完成/扫描/WORLD/OFF/精确交付/双退役各 4/4、Terminal ACK=1、Native App=1、工程 Native 复测=0、HAPPO 更新=0。原记录区分业务签核与物理结束，`PHYSICAL_STOP=STOP_UNCONFIRMED`，`App.close` 的 Python 返回未观察到。主验收与阶段收口位于本报告同日目录，独审的机器原件如表所示。

### R4 低速 4/4 的历史对照与仓外恢复条件

**`L/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/probe_trace.jsonl` 为 16,508,894,900 B**。历史独审读取 4,444,871 行，记录 SHA-256 `300e9455976d85843c570c26b296eaca1134120a9610ca3dfa17232fc55a6437`。`launch01/attempt_01/acceptance_facts.json` 的 blocks、delta_tau_s、reward_sum 和 terminal_ack 给出 2,259 D12 / 27,108 Physics、225.9 s、3.0964、ACK=1；同级 `s2_natural_independent_review.json`、`native.json`、`owner.json` 及 `episode_000/{capture,nearest_reward.jsonl,entry_trace.jsonl}` 给出原始交付链。四组扫描同样有 24 件，共 19,191,499 B。保留 `acceptance_decision.json`、`review_after_owner.py`、`evidence.py` 以及启动前清单与独审输入。

`launch01/frozen_before_launch.json` 登记的 145 个直接输入路径当前 145/145 存在且 tracked；32/32 资产存在，其中 27 tracked、4 ignored USD、1 外部。已定向核对两份 Git 配置的字节。`scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r4_standard_servo_input.json` SHA-256 为 `d917c753324fcdbb63b3e0e2eda75726d050ce6c24c8005161c7d99a391d6dd2`，`scripts/environments/configs/cr12_standard_joint_servo_v1.json` 为 `72839d035b8ca1dcc66da13b3843cd5bbf5df2ec1c355fa3f275f71e4aa5203f`。历史版本的其余源码仍应按当时快照恢复，当前 tracked 状态本身不能保证字节相同。

只点查报告列出的 `E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/`。`20261126_111934/isolated_verified` 和对应 ZIP（8,016,823 B）、`20261126_113544/launch01_candidate` 和对应 ZIP（8,069,967 B）及 `launch01_candidate_support.zip`（4,715 B）、`20261127_000017/runtime_verified` 和对应 ZIP（19,915,120 B）均存在。最后一组含 `RESTORE_AND_COMPARE.md`、`PARAMETERS_AND_PROVENANCE.md`、`SHA256.json`。历史 `launch01/archive_verification.json` 记载主包 175 项、支持包补 1 项解析重力源码 `scripts/environments/audit_cr12_physical_candidate.py`，另有外部 box。恢复包排除了原 Journal 及安装环境；本次未解包试还原或复算 ZIP 整包哈希。它们位于工程目录之外，不计入本报告收益。

### 两套正式合同共用的五份 Git 外资产

四层 USD 的根为 `T/assets/rokeaCR12/derived/fixed_lift0_v1/usd/`。下表列出现盘字节及本轮与冻结清单实核的完整 SHA-256。

| 实际位置（USD 相对上文根） | B | Git | SHA-256 |
|---|---|---|---|
| `C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/extsPhysics/omni.physx.internal/data/usd/assets/box_high.usda` | 198,855 | 仓外 | `fae119da855cad689084fe87d9f0189dd2184d7c2ab1a600a8f14c7b5d88a55e` |
| `configuration/cr12_fixed_lift0_base.usd` | 4,231,823 | ignored | `fbd99d337da7da6c43aa88f342386d837bcdc8d3574f4a014983500e2043b0d1` |
| `configuration/cr12_fixed_lift0_physics.usd` | 4,193 | ignored | `510df633a3ea4863518e910c167a9927e64217dad1b42e5f8713b433442c8dd8` |
| `configuration/cr12_fixed_lift0_sensor.usd` | 670 | ignored | `6dfda580d7c232a1955f96ac4077335dc028b8dbf89ddc42a1d62916065774f1` |
| `cr12_fixed_lift0.usd` | 3,170 | ignored | `c4e055af6761c0320fad4d560b35dd3529d620b86fbb508b0fa7ea18054a2d29` |

四层 USD 共 **4,239,856 B**。根 USDC 的资源引用指向 `configuration/` 下的 base、physics、sensor 三层，physics 又引用同目录 base。已只读检查文件中这些相对路径，2026-09-29 派生资产报告另有四层组合解析记录。应按原目录结构保留。`scripts/environments/prepare_cr12_fixed_asset.py`、原始与派生 URDF、20 条网格引用、`usd/config.yaml`、`.asset_hash` 可解释转换来源；同字节再生成尚无证明。`box_high.usda` 来自匹配的 Isaac Sim `omni.physx.internal` 安装，列在资产清单中；本次只查已知文件，未扫描安装目录或验证新机可恢复性。其 198,855 B 不在本工程总量内。

完整克隆后的恢复仍需四层本机 USD、匹配安装、ignored 清单及回放材料。若今后需要迁机，最小独立保留对象是上述五份身份、四层的目录结构、本节列出的原运行及审阅链、R4 历史源码包和恢复说明。C1 没有另建副本。

## 7. Historical Evidence Retention Assessment｜精简后能回答什么

| 代表项 | 复现能力 | 原始复核能力 | 研究解释能力与取舍 |
|---|---|---|---|
| R2/R4 配置、冻结清单、USD 与恢复包 | 给出运行输入、版本和路径；原始 R4 源码可走仓外启动快照 | 验证输入身份，还需原运行输出说明当时发生了什么 | 解释处理组与差异，A 保护 |
| R2/R4 Journal、RGB-D、WORLD、业务账本、独审及消费者 | 为离线重放提供输入 | 保留事务、相机同帧、四个槽位、交付与 ACK 的全链复核 | 可继续核对 53.6/225.9 s 的计时边界，A 保护 |
| D1 / D1+K1 两份 M3/N50 原流 | 生产配置、持久输入和预检继续保留；旧独审需各自全流 | 精简后可读现存审阅、控制/交付结果、两侧失败边界；无法另选任意 Physics 从头验证 | 两组首拒从 J4 移到 J2，保留已有关键数值及比较；归为 B2。不是 S2 的低速 R4 |
| 快显式工厂无效首轮 | 保留 launch01 旧工厂、pilot、冻结、修复记录及 launch02 完整运行 | 已有首错引用能定位 seq397205。需保留从合同首次缺失到关闭的原始尾窗；整次 182 个 D12 的从头重放能力随整流精简而损失 | 仍可解释源 2110 的合同缺失及后来 2189 拒绝，不能把第二次物理碰撞并为相同失败。B3 |
| R6-C 三个 gain | 参数、frozen、getter 与已配对 NPZ 保留 | 保留各组 motion_review、response 及曲线重算。三组原始 setter、接触及 closeout 的新逐行复核需全流 | 可比较同一指标与增益；三组有不同处理，Deep 只精简各自 Journal。B2 |
| M2-B-R2 W8 真实扫描前缀 | 保留 `preflight/prepared.json`，tracked 相机隔离入口仍可读；早一代 C1 的测试 fixture 单独保留 | 现有 `r2_camera_window.json` 是 43 次查询的归约。需保留原始 ON/查询窗口、偏移关系和首错收据，之后可核对选定时段；全长消费者及按原路径 seek 的提取脚本失去整流输入 | 仍可解释 ACTIVE_CAPTURE 截止以及后续为何隔离相机；其他区间的新问题无法追溯。B3 |
| N19/N21/N30、展示、训练更新及 resume | 运行入口、未同步的旧 repro 与优化状态各有依赖 | N31 的 11 个同 Physics 比较不足以替代全部旧流；旧 GUI 4/4、nearest 3/4、W1/W5 与续训是不同观测 | 旧 `physics_trace_cleanup_r4_execution.json` 逐路径保护若干 Journal。C1 沿用其范围，未计过去已删原件，也不把不完整运行归作重复。B1 |

**两项后置归档只涉及已知字节区间。** C1-12 的旧独审 `raw.errors[].reference` 给出首个异常行的开始 1,550,793,249 和结束 1,550,800,076，原文件结束于 1,609,916,642。若批准，保留半开区间 `[1550793249,1609916642)`，59,123,393 B。C1-16 的 `L/20261124_m3n50_m2_b_r3_camera_isolated/r2_camera_window.json` 已登记 `[5811739954,5842331699)`，30,591,745 B。两者均应随窗口记录原路径、旧身份、绝对起止、事件/序号对应和新窗口身份，使审阅者能在小文件中定位。保留原 JSON、独审、配置及同组其他文件。本轮没有生成窗口。若用户需要首尾之间任意事务的再次复核，该条保留完整原流，收益按该条扣除。

### 历史与工程脚本

| 角色 | 实际例子及本轮处理 |
|---|---|
| 正式运行、审阅与重放 | `scripts/environments/run_cr12_native_bounded_training.py`、`review_cr12_formal_servo.py`、`_cr12_surface_delivery_review.py`；R2 的 ignored review_run、review_numeric_repair、native_version；R4 的 evidence/review_after_owner。全部保留。 |
| 跨批次长程依赖 | R1 `check_startup.py` 回读 G 所承载的 H、低速 R4 以及快速显式 **launch02** 的 Journal。历史 CPU 结果给出后两者实际消费前 17,120,824 / 9,112,461 B；当前脚本仍按原路径打开整流。G 的 `check_formal.py` 读取 E/F 的 loaded_candidate、R5-B-R3 的 formal_candidate 与 R4 的 acceptance_decision。 |
| 仍用旧 ignored 输入的回归 | `source/isaaclab_tasks/test/test_cr12_m2_b_r2.py` 对 `L/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/episode_000/probe_trace.jsonl` 执行真实 seek，包括 2,420,004 和 6,261,700,787。删去 6,303,556,820 B 原件会使两项测试跳过。三个旧 tracked supervisor（learning_collection、learning_update、mobile_base_scan）仍经 `L/20261009_cr12_policy_evaluation/repro/supervise_cr12_policy_evaluation.py` 访问帮助代码。均保留。 |
| 资产恢复与历史修复 | 保留 `prepare_cr12_fixed_asset.py`、对应 URDF/mesh、`L/s2_b_r5_b_r4_integrated_native/{factory_check.py,launch01/runtime_before_repair.py}`、原始审阅器与一次性修复回执。 |
| 单次分析、工程复测与旧快照 | R6-C 的 `response_metrics.py` 用 motion_review/frozen 归约；`review_media.py` 能从留存 MP4 导出抽查图；`inventory.py` 为旧提交准备工具。各自保留。经修复的正式实现与旧版本仍有解释关系；没有把任何 .py、正式测试或 checkpoint 本体列入清理。`L/` 内有 3,880 个 .py（67,782,542 B），不少是 repro 或源码快照。 |
| 普通 CPU 临时输出与缓存 | `test_cr12_fixed5s_fixture.py` 会在临时目录下写 synthetic fixture。11/05 `repro/cpu_final01.json` 保存 22 方法、42 子测试的历史结果。全工程 168 份 synthetic_trace 随历史组保留，其输入/失败差异没有逐项核清；只将有 tracked 源文件对应的活动字节码、两处 pytest 缓存列入 C，历史工程快照中的 .pyc 未纳入。 |

## 8. Retention Classification｜互斥空间账

| 分类 | 逻辑 B | 文件 | 全工程占比 |
|---|---|---|---|
| A | 24,880,745,410 | 354 | 18.09% |
| B1 | 95,150,670,738 | 21,198 | 69.19% |
| B2 | 9,266,693,574 | 5 | 6.74% |
| B3 | 7,508,086,803 | 2 | 5.46% |
| C | 7,497,447 | 655 | 0.01% |
| D | 92,650,621 | 75 | 0.07% |
| 基础工程 | 613,991,583 | 4,725 | 0.45% |

**A** 按保护范围计量：两套正式输入与报告的并集、R4/R1/R2/G/H 的保护目录、已辨识的跨批次脚本/输入和快显式 launch02 原 Journal；目录内两份可选 ETA 单列 C。这个口径包含留在保护目录中的辅助回执。**B1** 是本方案原位保留的历史批次及其余材料，包括阶段档案、模型、原始失败、历史检查点和对照；对普通旧 attempt 依据批次清单判定，本次没有逐件证明永久保存的必要性。**B2/B3** 仅计 CSV 定位的 7 份 Journal。**C** 包括全部三方案范围内的 C 候选。**D** 项当前用途或替代关系仍不明，均排除在清理方案之外。“基础工程”单列 .git、一般源码/测试、工具、文档、论文工作区等，保证分母与全工程一致。类别优先按精确候选、正式保护、D、已辨识历史区域分配，同一路径只计一次。

| D 的现存位置 | 逻辑 B / 文件 | 调查结果及处置 |
|---|---|---|
| `assets/` 中未跟踪的 USD/USDA、纹理及 .thumbs | 43,916,056 / 17 | tracked `assets/assets.zip` 的中央目录有 22 条，18 个普通成员在仓内均有同路径同长度文件，含部分钢琴资产；未比较成员内容。未证明完整版本、材质与缩略图均可恢复；不属于正式冻结 32 项。原位保留。 |
| `results/isaaclab/Isaac-Scan-Mobile-Manipulator-Direct-v0/happo/` 下三个训练 ZIP | 40,402,462 / 3 | 实际文件名 `trainData.zip`、`assignment_happo_n50_phase9e4a_budget_m15_slack5_d5_train_100.zip`、`06292322.zip`；中央目录分别有 25/17/17 条，普通成员分别为 22/14/14 个，各自均能在同 seed 的展开目录按路径和长度对应，含 best_model/actor/critic 等；未校验成员字节及独立备份用途。无整包等价证据，保留；以后若需清理，仅核对对应训练配置与解压成员身份。 |
| `T/assets/scene/robots/robot_visual/ScanRobot.usd.back` | 6,732,988 / 1 | 受 Git 管理；历史阶段将它列为保护资产，旧交接只确认 USDC 身份。等价来源和完整内部语义未确认，保留。 |
| `L/20261111_cr12_fixed5s_handoff_gui_` 后缀 `158633ae`、`20c4796d`、`cc9fbb85` 的三个实际目录 | 1,599,115 / 54 | 各自 launcher_exit 标出 prepare_only；含私有配置、预检与 CPU 回执。同类启动意图已有证据，三份是否可互替未确认。没有当前 R2 依赖，收益很小，维持原位即可。 |

## 9. Cleanup Options and Estimated Savings｜三个可审批范围

三档严格嵌套；CSV 一行代表单文件或限于实测匹配的文件集合。父目录只作定位，**三个方案均不删除目录**。每档保留未列入的文件，包括同批次其他原件、脚本、冻结证书、checkpoint、图像和独审。逻辑收益以本快照的字节数计算，不重复累计前一档。

| 方案 | CSV ID | 移除文件 / 目录 | 毛逻辑 B | 新增窗口载荷 B | 净逻辑 B（另扣定位记录） | 候选现分配 B | 磁盘净增估算 GB |
|---|---|---|---|---|---|---|---|
| Conservative | 01–07 | 653 / 0 | 7,280,505 | 0 | 7,280,505 | 8,469,336 | 0.00847 |
| Balanced | 01–12 | 658 / 0 | 10,384,138,246 | 59,123,393 | 10,325,014,853 | 4,927,155,032 | 4.868 |
| Deep | 01–16 | 662 / 0 | 16,782,277,824 | 89,715,138 | 16,692,562,686 | 8,221,379,416 | 8.132 |

“新增窗口载荷”按已有绝对偏移算出。另需每个窗口一份小型定位记录，通常为 KiB 量级，尚未生成；表中的净逻辑 B 是扣除载荷后、扣除该记录前的数值。预计卷收益按当前文件分配量减去未来未压缩载荷估算；卷簇、元数据、压缩状态和其他进程可能改变实际空闲量。没有把未知压缩率计作收益。后续若不实施 B3 留窗，其原件继续保护，不能把那一项收益兑现。

| 方案 | 剩余工程 GB | 其中 L（含留窗）GB | 其中完整 probe_trace GB | L 外其余 GB |
|---|---|---|---|---|
| Conservative | 137.513 | 136.127 | 129.162 | 1.386 |
| Balanced | 127.195 | 125.809 | 118.785 | 1.386 |
| Deep | 120.828 | 119.441 | 112.387 | 1.386 |

其中完整 Journal 是 L 的子集。剩余工程数估计包含在 L 内存放的计划窗口，省略小型定位记录及本次两份报告。L 以外仍以 Git、训练结果、源码/资产为主，三档均不清理模型或源码。

| 候选 ID | 动作对象（见 CSV 实际路径） | 文件 | 毛逻辑 B | 留窗 B | 最早方案 |
|---|---|---|---|---|---|
| C1-01 | `scripts` | 106 | 1,980,562 | 0 | Conservative |
| C1-02 | `source` | 534 | 4,717,823 | 0 | Conservative |
| C1-03 | `.pytest_cache` | 5 | 18,255 | 0 | Conservative |
| C1-04 | `source/isaaclab_tasks/.pytest_cache` | 5 | 46,032 | 0 | Conservative |
| C1-05 | `20261114_cr12_demo_visual_simplification/begin.png` | 1 | 148,617 | 0 | Conservative |
| C1-06 | `20261114_cr12_demo_visual_simplification/late.png` | 1 | 170,969 | 0 | Conservative |
| C1-07 | `20261114_cr12_demo_visual_simplification/result_page.png` | 1 | 198,247 | 0 | Conservative |
| C1-08 | `s2_b_r4_standard_servo_runtime/launch01/monitor.jsonl` | 1 | 158,238 | 0 | Balanced |
| C1-09 | `s2_b_r6_h_r2_native_revalidation/progress.jsonl` | 1 | 58,704 | 0 | Balanced |
| C1-10 | `20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/episode_000/probe_trace.jsonl` | 1 | 4,271,261,619 | 0 | Balanced |
| C1-11 | `20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/episode_000/probe_trace.jsonl` | 1 | 4,495,462,538 | 0 | Balanced |
| C1-12 | `s2_b_r5_b_r4_integrated_native/launch01/attempt_01/episode_000/probe_trace.jsonl` | 1 | 1,609,916,642 | 59,123,393 | Balanced |
| C1-13 | `s2_b_r6_c_native_acceleration_gain_tuning/baseline_repair/attempt_01/probe_trace.jsonl` | 1 | 166,632,927 | 0 | Deep |
| C1-14 | `s2_b_r6_c_native_acceleration_gain_tuning/w24/attempt_01/probe_trace.jsonl` | 1 | 166,625,827 | 0 | Deep |
| C1-15 | `s2_b_r6_c_native_acceleration_gain_tuning/w24_z15/attempt_01/probe_trace.jsonl` | 1 | 166,710,663 | 0 | Deep |
| C1-16 | `20261124_m3n50_m2_b_r2_c1_w8_compact/attempt_01/episode_000/probe_trace.jsonl` | 1 | 5,898,170,161 | 30,591,745 | Deep |

- **Conservative** 仅含活动缓存与可由 0/58/63 s 视频抽取得到的三个展示 PNG。保留成片、原片、提帧脚本、同帧对照和时间轴。无需额外证据归档；少数历史截图链接、pytest lastfailed 和 nodeids 会失效。
- **Balanced** 在此基础上，仅精简两个 M3/N50 物理对照、已知工厂失败首轮及两套正式目录的非必要 ETA。保留双组控制归约、预检、首错、独审、全套快速显式 launch02，并先完成 C1-12 的留窗。全量对照回放能力相应收窄；正式 R2/R4 的业务原件及既有核心回归仍在。
- **Deep** 再加三份 R6-C gain Journal 和一份 W8 Journal。保留三个处理组的原始配对数组/数值审阅，先完成 C1-16 的相机留窗。之后不能对 W8 全业务前缀或三组增益的任意历史新假设逐事务复核。三种方案都未触及后续 S3 正常执行的已识别输入；本轮没有运行或证明未来 S3 实验。

## 10. Recommended Cleanup Strategy｜建议选择

推荐 **Balanced，限 C1-01 至 C1-12**。从 Conservative 升到 Balanced，主要收益集中在三份已解释的历史原流；其中一份工程失败可精确限定需留下的 59.12 MB 尾窗。按当前分配估算，Balanced 能腾出约 4.87 GB 盘位。再升至 Deep 的边际收益约 **6.368 GB 逻辑、3.26 GB 盘位**，代价是 W8 和三个不同 gain 组的全长重放。盘点时可用空间为 110.21 GB，尚无指定的最低释放目标，因此建议先保留这四份原流。若首选“所有旧原流均可完整独审”，Conservative 可满足该偏好。

## 11. Open Decisions and Uncertainties｜需要决定及既有缺口

1. **请 GPT 审阅，用户再决定具体 ID。** Balanced 的实质决策是是否接受放弃 11/23 两组 D1/D1+K1 的全长独立复核，以及在留存尾窗后放弃快速显式无效首轮的更早原始事务。有一项不接受即可单独排除，其字节收益见第 9 节。
2. **只有额外盘位值得失去 W8 / R6-C 的完整历史回放时才选 Deep。** 选择相应 B3 条目还需决定后续窗口与定位记录的保留位置。技术上可放同批次独立子目录，表中按工程内保存计算。本轮没有确定外部归档目标或执行提取。
3. **正式材料的异机恢复。** 四层 USD、匹配安装、ignored 审阅工具、原始 R2/R4 Journal 和 R4 历史源码包需要持续可取，Git 本身无法覆盖。是否另做异机备份由用户决定；三方案均不依赖先复制整个工程。
4. **先前 Phase B 的既有缺口。** `AR/202609/20260924/phase_b_final_closure_artifacts/checkpoint/generation_00000000/checkpoint_manifest.json` 仍有 11 项记录；本次按实际相对路径确认 progression、semantic_config 两个 JSON 存在，9 份 .pt（3 actor、3 actor optimizer、critic / optimizer、value normalizer）缺失。已有历史跨进程加载收据仍有解释价值；当前这组无法按本地 manifest 完整恢复。它与 R2/R4 的冻结清单无交集，本次没有产生缺失，也未查找或假定外部备份。仅当未来确需该旧训练状态时再定位来源。

D 类的 ZIP 或资产只有在未来考虑精简它们时才需进一步核对；本次审批可直接排除 D。阶段报告对普通旧路径的引用可在具体方案获批后失效，届时用一份统一清理记录注明对应批次、保留窗口和失去的复核能力即可。现有各阶段报告保留形成时的结论。

## 12. Scope Compliance｜交付与证据定位

本次读取适用工程规则、进度、索引、阶段报告、已有清单与少量核心文件；按只读 Git 状态/索引/HEAD、元数据及少量定向身份核查作答。没有读取全部大型流、扫描整个 Isaac Sim 安装、解压历史 ZIP、提取窗口或新建派生业务证据。业务实验、CPU 回归、Native App、训练均为 0；没有删除、移动、重命名、压缩现有文件、修改源码/资产或执行 Git 写操作。S2 维持 CLOSED，C1 停在方案审阅，C3/S3 未启动。

本次交付为 `AR/202611/20261129/` 下本报告和同目录 [候选 CSV](S2_POST_CLOSURE_ARTIFACT_CLEANUP_CANDIDATES.csv)。CSV 的 16 行互斥，含真实定位根、筛选边界、分级、毛字节、分配量、归档要求和三方案成员关系。CSV 没有执行权或删除指令。

交付核对（16:13 +08:00）：因卷空闲量有变化，另用元数据核对工程边界。原有 27,014 个文件的路径、逻辑长度均与基线一致，新增仅本报告和 CSV；交付后工程 **27,016 文件、137,520,392,085 B**。此时 E 盘可用 **111,941,488,640 B**、已用 **317,554,188,288 B**，卷读数的变化不能归为 C1 释放。Git 终态仅两件非 ignored 未跟踪交付，tracked diff 与 staged diff 均为空。19 个报告链接、16 行 CSV 的三档文件数和字节数已从磁盘回读核对。

| 结论／检查项 | 已有证据入口 | 核查字段或能力边界 |
|---|---|---|
| S2 正式状态与输入 | [阶段收口](S2_EXECUTION_LAYER_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md) · [最终验收](M3_N4_S2_B_R6_H_R2_NATIVE_FORCE_DRIVE_FULL_REVALIDATION_ACCEPTANCE_REPORT.md) | 业务背景、Native 身份、首遍与数字复审、性能；旧 Git 状态已按本轮快照更新 |
| 起步预算、历史 H | [R1 修复与负例](M3_N4_S2_B_R6_H_R1_CARRIER_STARTUP_ACCELERATION_BUDGET_ASSESSMENT_AND_MINIMAL_CORRECTION_REPORT.md) · [H 正式失败](M3_N4_S2_B_R6_H_NATIVE_FORCE_DRIVE_FULL_INTEGRATION_ACCEPTANCE_REPORT.md) | cpu_results、historical_review、原 H 首错；R1 与 R2 的实际目录关系 |
| 低速 4/4、快速碰撞、局部 Force | [低速 R4](../20261127/M3_N4_S2_B_R4_STANDARD_SERVO_RUNTIME_INTEGRATION_AND_NATIVE_ACCEPTANCE_REPORT.md) · [快速显式两次启动](../20261128/M3_N4_S2_B_R5_B_R4_FULL_INTEGRATED_NATIVE_ACCEPTANCE_AND_EXECUTION_LAYER_CLOSURE_REPORT.md) · [R6-F](../20261128/M3_N4_S2_B_R6_F_NATIVE_IMPLICIT_FORCE_DRIVE_FULL_R1_T1_TARGETED_POSITIONING_VALIDATION_REPORT.md) | R4 来源与归档，区分工程首错和物理接触，局部 121 样本 |
| 替代驱动及历史归约 | [R6-C 三组](../20261128/M3_N4_S2_B_R6_C_MANUFACTURER_INFORMED_GAIN_TUNER_ASSISTED_NATIVE_ACCELERATION_TUNING_REPORT.md) · [R6-D](../20261128/M3_N4_S2_B_R6_D_ARM_GRAVITY_DISABLED_NATIVE_ACCELERATION_RESPONSE_COMPARISON_REPORT.md) · [R6-E](../20261128/M3_N4_S2_B_R6_E_NATIVE_IMPLICIT_FORCE_DRIVE_ARM_GRAVITY_DISABLED_RESPONSE_COMPARISON_REPORT.md) | 不同处理的原始对照；只有指定的三份 C 组 Journal 进入 Deep |
| M3/N50 与 W8 | [物理参数阶段收口](../20261124/CR12_R1_R8_MILESTONE_CLOSURE_AND_PERSISTENT_CONFIG_DEPENDENCY_CLEANUP_REPORT.md) · [W8 前缀](../20261124/M3_N50_M2_B_R2_HANDOFF_BUDGET_EVIDENCE_COMPACTION_AND_NATIVE_RETEST_REPORT.md) · [相机隔离](../20261124/M3_N50_M2_B_R3_CAMERA_ACQUISITION_DIAGNOSIS_AND_ISOLATED_NATIVE_COMPARISON_REPORT.md) | 两次首拒、真实 C1 测试依赖、r2_camera_window 的字节范围 |
| 先前保护与 N21/N30 | [11/22 盘点](../20261122/S3_MILESTONE_REPOSITORY_INVENTORY_AND_STORAGE_CLEANUP_AUDIT_REPORT.md) · [原逐路径处置](../20261122/physics_trace_cleanup_r4_execution.json) · [N31 同索引复核](../20261120/LIFECYCLE_MRTA_S3_C2_N31_HIGH_CONFIGURATION_RESPONSE_ALIGNMENT_AND_SIDECAR_REPAIR_REPORT.md) | 历史已删除文件排除；保留原保护链、N21 稀疏样本和 N30 边界 |
| 资产与旧 checkpoint | [派生资产及引用](../../202609/20260929/CR12_DERIVED_ASSET_AND_JOINT_DRIVE_IMPLEMENTATION_REPORT.md) · [早期 Phase B 收口](../../202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md) | 来源及历史验证；本轮的存在性、路径与可恢复性分别见第 6、11 节 |
