# C1-R1｜面向研究价值的实验产物重新分类与保留方案

**Classification**　`S2-POST-CLOSURE-C1-R1-RESEARCH-ORIENTED-ARTIFACT-RECLASSIFICATION-COMPLETE-AWAITING-GPT-REVIEW`

2026-11-29，`E:/Project/IsaacLab_HARL`。本文中的 `L/` 表示 `logs/scan_assignment/`，`AR/` 表示 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/`。GB、MB 均为十进制。机器可读边界见[重新分类 CSV](S2_POST_CLOSURE_ARTIFACT_RETENTION_RECLASSIFICATION.csv)。

## 1. Executive Summary｜一份推荐方案

建议对 **147/154 份**同名 Journal 精简原流，保留 **7 份**原路径完整文件。147 份中，137 份可直接依靠既有紧凑证据，2 份应先留原始窗口，8 份为可直接去除的 CPU 临时流或空负例。7 份原流占 **30.845 GB 逻辑、14.777 GB NTFS 分配**，用于两次正式验收、当前 tracked 测试或 R1 起步预算回放。R2/R4 的 ETA 同正式扫描、账本与签核资料一起完整保留。

含非 Journal 项，推荐范围共 **970 个文件、0 个目录**，毛逻辑 **98.687 GB**。扣除两个窗口、定位记录与五资产恢复 ZIP，预计同盘净减 **98.592 GB 逻辑**，约释放 **84.014 GB NTFS 分配空间**。工程本身预计剩 **38.924 GB** 左右，恢复包计划单独放在工程外的 E 盘。实际清理、提取、打包均为零。

原 C1 的 **143 份 B1 Journal** 合计 **87,845,900,609 B**。其中 **3 份 / 6,304,275,175 B** 因真实测试继续完整保留；**132 份 / 81,516,438,630 B** 可 COMPACT；**8 份 / 25,186,804 B** 可 DELETE。C1 对 B1 的 95.151 GB 还包含非 Journal 材料。新方案保留账本、学习事务、配置、诊断及真实模型，接受结束的开发试验失去逐拍重分析能力。

## 2. C1 Results Reused and Current Scope｜基线、覆盖与计量

继承已通过审阅的[C1 主报告](S2_POST_CLOSURE_ARTIFACT_INVENTORY_AND_RETENTION_ASSESSMENT_REPORT.md)和[原 16 项清单](S2_POST_CLOSURE_ARTIFACT_CLEANUP_CANDIDATES.csv)。C1 交付后基线为 **137,520,392,085 B**，含 C1 两件交付；C1 初始全工程分配量为 106,497,781,175 B。本轮未重扫整个工程，也未把旧分类当作保留授权。

- 本轮于 16:51 +08:00 仅从 L 实际批次和目录项补列路径、长度；现为 **247 批、16,625 文件、136,127,229,554 B**，其中 **103 批**有 `probe_trace.jsonl`，共 **154 路径、129,161,656,103 B**，与 C1 同口径一致。另覆盖 L 根三个旧基线 CSV。没有跟随重解析点或读取这些 Journal 的完整载荷进行统计。
- 为所有 Journal 和明确清理对象查询文件分配大小和链接数。对压缩/稀疏文件采用 NTFS 压缩占用，普通文件用 `FileStandardInfo`；候选均为单链接普通文件。单位簇实查 4,096 B。少量关键核对包括 10/16 的 328,904 B 冻结副本与其原件身份。其余沿用现有回执、冻结清单、旧盘点/审阅以及本次确认的消费者路径。
- CSV 中 `J001–J154` 各对应一个实际 Journal；`B001–B247` 各覆盖一个批次中扣除已单列对象后的其余文件，只作 KEEP。其余行定位确定的文件或成员清单。`member_names` 为相对 `actual_path` 的 JSON 数组，适用于显式文件集合。Journal 的紧凑证据路径按本批次根解释，跨批另标。已列路径和批次剩余集合互斥。
- 六级账共 **17,351 文件、136,268,648,607 B**，覆盖整个 L、原缓存候选及抽查的本地模型、场景和资产等。按 C1 交付后基线计算，其余 **1,251,743,478 B**（含 .git、tracked 工程内容及本次未逐项重盘的其他区域）排除在此分类分母与候选之外。保留集合的小文件没有逐件重查分配量，CSV 空白表示未补测；所有 Journal 和拟清理行都有现测分配量。
- Git 为 `main` / `6099301641825e57b82a2b7e1b4f305b09d2ba24`。开始时 index 和 tracked 工作树无差异，旧 C1 两件未跟踪。用实际 `git ls-files` 集合排除了全部 tracked 文件。没有修改 AgentRead 原报告、进度或索引。

## 3. Final Retention Policy｜分类与动作

**P0** 保留正式完整原始证据、运行监视和重放。**P1** 具体到现行测试、回放和恢复确实读取的对象。**P2** 保留研究与学习成果本身、比较条件以及必要数据。**P3** 将结束的开发验证收敛到配置、诊断、实际结果与原报告。**P4** 对已有产生机制或用途已结束的临时输出建议直接清理。**U** 表示替代关系尚不确定，暂缓。

判断顺序从需要保真的研究结论出发，再查现有紧凑证据、实际消费者和原流承担的额外功能。因此同一个 P2 批次可以完整保留优化器，精简物理流；P3 批次中的测试输入可单项提升为 P1。小型有价值证据宽留。往期 KEEP_RAW、PASS 及旧 reviewer 可读取的事实都继续留在历史报告中。

| 新级别 | 计量文件 | 已分类逻辑 B | 其中 Journal 数 / 逻辑 GB | 其中 Journal 现分配 GB | 拟移除毛逻辑 GB |
|---|---|---|---|---|---|
| P0 | 113 | 20,519,363,655 | 2 / 20.207 | 9.690 | 0.000 |
| P1 | 55 | 10,678,012,712 | 5 / 10.638 | 5.087 | 0.000 |
| P2 | 693 | 21,938,088,237 | 16 / 19.345 | 14.756 | 19.345 |
| P3 | 15,639 | 82,653,482,897 | 123 / 78.946 | 68.955 | 78.946 |
| P4 | 831 | 395,382,588 | 8 / 0.025 | 0.025 | 0.395 |
| U | 20 | 84,318,518 | 0 / 0.000 | 0.000 | 0.000 |

表中 P2 的 19.345 GB 毛减少全部来自 16 份 Journal；保留的非 Journal P2 成果在本账内为 **2,592,853,126 B**。tracked 中的正式源码、模型和报告另行受保护。

## 4. P0/P1 Protected Evidence and Dependencies｜为何留下完整原流

| CSV / 等级 | L 下原路径 | 逻辑 B | 分配 B | 完整保留的直接依据 |
|---|---|---|---|---|
| J016 / P1 | `20261016_cr12_carrier_transfer/attempt_01/probe_trace.jsonl` | 328,904 | 331,776 | test_cr12_mounted_transfer_supervisor.py:148–154 对原位 REFERENCE_FILES 全件 SHA 并调用 read_minimal_reference；身份含 probe_trace_sha256。 |
| J017 / P1 | `20261016_cr12_carrier_transfer/attempt_02/probe_trace.jsonl` | 389,451 | 393,216 | test_cr12_mounted_transfer_scene.py:155–177 原路径 read_text，重算 mounted_geometry / mounted_native_sample 的 envelope。 |
| J095 / P1 | `20261124_m3n50_m2_b_c1_r1_t13/attempt_01/episode_000/probe_trace.jsonl` | 6,303,556,820 | 3,012,870,144 | test_cr12_m2_b_r2.py 真实打开旧 C1 并按绝对偏移 2420004、6261700787 seek，缺失将跳过两项回归。 |
| J132 / P0 | `s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/probe_trace.jsonl` | 16,508,894,900 | 7,907,328,000 | 原 4/4 基线全流是独审和 R1 首运读取源，需保留完整样本/哈希/事务。 |
| J142 / P1 | `s2_b_r5_b_r4_integrated_native/launch02/attempt_01/episode_000/probe_trace.jsonl` | 4,326,540,993 | 2,069,008,384 | R1/check_startup.py:174–188 从 launch02 原路径读三机首运准入；当前路径和输入格式仍受回放使用。 |
| J153 / P1 | `s2_b_r6_g_native_force_formal_integration/launch01/attempt_01/episode_000/probe_trace.jsonl` | 7,379,825 | 4,681,728 | R1/check_startup.py:45 读取 G/launch01 中原 H 失败的两源边界，重现预算首错。 |
| J154 / P0 | `s2_b_r6_h_r1_carrier_startup_budget/launch01/attempt_01/episode_000/probe_trace.jsonl` | 3,698,159,399 | 1,782,702,080 | R2 的全流供原始签核与 OFF 修复后重放，重建每笔事务、相机和 4/4 交付。 |

- **R2 和低速 R4。** 正式 R2 原运行在 `L/s2_b_r6_h_r1_carrier_startup_budget/launch01`；R2 重放与签核在 `L/s2_b_r6_h_r2_native_revalidation`。保留 R2/R4 共八组、每组六件的 RGB-D/WORLD 原件、业务账本、交付/退役、ACK、原版消费者与修复后联合签核。R2 `progress.jsonl` 58,704 B 和 R4 `launch01/monitor.jsonl` 158,238 B（旧 C1-09、08）列 P0。R4 历史完整源码恢复包仍由 C1 所列仓外路径保存。
- **真实输入与测试。** R2 冻结清单 157 直接输入 / 32 资产，R4 为 145 / 32。C1 确认两组直接输入全部 tracked、各 32 项资产中 27 tracked、4 仓内 ignored、1 仓外；本轮核对相同 HEAD、清单计数与五资产现盘长度。R2 旧提交准备的 29 项已入 Git。J095 的 6.304 GB 全流在当前测试中由两个绝对偏移读取。J016 与 J017 分别走整文件身份与原始样本读回。J018 是 J016 的字节相同副本，SHA-256 为 `2ff8d68ca9ff811a18b8560ee7ba81b49e60692098d846378c2a2a3e4898b61f`。建议精简 J018，保留 J016 和原 preflight 映射；旧 readiness 快照的原位核验需要恢复那条副本路径。
- **跨批次边界。** `R2/review_run.py` 从 `L/s2_b_r5_b_r4_integrated_native/review_once.py` 导入 MeasurementReader。R1 `check_startup.py` 读 G/launch01 的原 H 首错、R4/launch01 及快速显式 **launch02** 的三机首运，旧 speed_integration 仅需 C/schedule.json。G 的正式集成检查另读 R5-B-R5/fast.npz、R5-B-R3/formal_candidate.json 与 E/F 的 loaded_candidate.json。历史 R6-F 准备脚本能重读 R6-B 原流，但当前正式验收与测试读取的是相应身份/配置，R6-B 可精简。处置只作用于明确的单文件。
- **早期测试及脚本。** 保留 `L/20261019_cr12_motion_codesign/repro/{states60.json,trajectory_v2.json,check_response_criteria.py,design_trajectory.py}`、L2 固定旧 `trace.jsonl`、各停车/根速度/相机测试实际读取的 prior JSON，及旧 supervisor 从 ignored 区导入的脚本。11 月的随机 `synthetic_trace.jsonl` 与这些固定 fixture 分别处理。W1 provider 从旧位置读 W1_manifest、W1_actors、learning_result，三件在 P1；W0、加载收据和学习事务在 P2。没有借机修改测试、来源路径或接口。

## 5. Native Journal Reclassification Summary｜154 个路径的具体去向

154 个 `probe_trace.jsonl` 合计 **98,514,223,104 B NTFS 分配量**。137 COMPACT、2 EXTRACT_AND_COMPACT、8 DELETE、7 KEEP、0 DEFER。每条均给出实验目的/本次结果、现存紧凑证据、当前依赖、原流用途、研究损失及各自的逻辑/NTFS 收益。

其中识别出 **13 份**具有不同来源：10/16 的一个冻结副本，10/19 的四个历史数据 CPU 派生重建，10/30 的一个 synthetic producer，11/04 的两个 late_exit，11/05 的四个 entry-prefix fixture，以及 11/25 的一个零字节 CPU 负例。其他同名原流中也有 PLAY 前失败或只有初始化的 attempt。CSV 的计数单位为实际文件，不能据此计算成功或独立 Native App 数量。

按运行的主要用途互斥计数，控制/物理/执行基础设施共 114 份，建议清理 **109 份，毛 51.487 GB**；扣所需窗口后净约 **51.398 GB 逻辑 / 40.113 GB 分配**。生命周期及学习工程共 38 份，建议清理 **38 份，46.829 GB 逻辑 / 43.535 GB 分配**。另两份为正式 4/4。前两类含其对应的合成或初始失败流；非 Journal 的普通临时产物另外计量。

## 6. Historical Controller and Physics Artifact Assessment｜控制器与物理开发

| 原流或系列 | 建议保留的可核对结果 | 接受的能力损失 |
|---|---|---|
| 十月 Carrier、停车、root/link、臂定位、相机 | 保留实际目标/几何、states60、trajectory、parking/sleep 归约、配置和失败收据。10/19 四次历史重建分别记录字段层级、量化、容差错误和最后精确重建。两个真实测试输入 J016/017 除外 | 不再能从其余旧流补取任意 Physics；若重跑以旧流 SHA 绑定的历史后继 supervisor，当时的冻结准入也不能原样复现 |
| N19、N21、N30 | N19 的 failure_prefix/closeout/预算事件，N21 的 tracking_analysis/诊断 sidecar，N30 的 analysis、six_axis_response、独审及 N31 的 joint3_alignment 继续保留。N19 在 P4018 首拒，N30 有效前缀 66/120；11 个共同 Physics 的对比不支持唯一根因 | 放弃旧流任意时刻的新对齐，仍可复看已存的目标、候选和真实回读。`J069/J070/J074` 全部 COMPACT |
| M3/N50 M2-A 与 D1/D1+K1 | M2-A 在 P4029 命令首拒；D1 在 4849 被 J4 拒绝，D1+K1 同点误差从 35.002 降至 23.346 mrad 后于 5098 被 J2 拒绝。保留独审、r4/r7_control_and_delivery、输入与对照配置 | 不能任取新控制窗口；现行正式工厂可用持久配置，无须上述物理流。M3/N50 的“R4”与低速正式 R4 是不同批次 |
| S2 初始 assigned、R3、R5 | assigned 在 P9836 因 J4 超过 35 mrad 停止，保留 first_failure_replay、review_timeline、reward 与独审。R5 保留 J1/J6 响应、受控轨迹、fast/slow NPZ、工厂修复与碰撞收据。仅 launch02 和其他 P1 原路径继续完整读取 | 结束的调参试验难以从头重判所有等待、接触和 setter；旧工厂无效首轮 J141 仍先留精确尾窗 |
| R6 Acceleration / Force / 增益与局部定位 | R6-C 三份 gain 均有各自的 frozen、paired.npz、response 和 motion_review；三组共 4,860 配对。R6-D/E 同参考 540 拍的第二周期 RMS 32.847→6.302 mm；R6-F 在 5.541667 s 完成 121 样本局部定位。保留真实 getter、参考数组、误差与工件检查 | 不能对任意未归约的关节/碰撞阶段从整流重判。现有比较已能解释驱动选择；三份 C 组及 D/E/F 均直接 COMPACT，无需逐组制作窗口 |
| 相机与 WORLD | 保留真实 RGB-D、PLY、相机参数和身份、副本读回、失败边界及成功收据。W8 的 43 次查询另留 30.59 MB 窗口 | 失去 W8 全长 owner/业务交错。测量和读取通路的有限成功不能替代完整任务验收 |

## 7. Historical Lifecycle and Learning Artifact Assessment｜生命周期与学习工程

| 批次 | 实际身份和结果 | 原位留下什么 |
|---|---|---|
| Phase A / Phase B | Phase A 的 pure/static 接口身份、诊断及 manifest 留有明确边界。Phase B 有真实更新与 A→B 严格加载收据；它们回答工程事务和续训能力问题 | 历史 AgentRead、配置、训练事务及现存优化状态。Phase B 某历史 generation 的 11 项中，2 个 JSON 在、9 个 .pt 在 C1 时已缺失；不假定能够从现盘完整恢复。该旧专项不重开 |
| 10/28–11/05 生命周期与 handoff | M1 真实 claim/continue/complete、M2 首次 dispatch、W1 c6683 超时 3/4、W5 共享 557 槽等是不同观测。10/30 的 266 D12/4 扫描归属 attempt_02；实存 J040 属于失败的 attempt_01 | 业务账本、首错与 owner 投影、独审、正式/失败前缀结论。精简后不能重新排序收据之外所有 callback、deadline 与 owner release |
| 11/14 GUI 4/4 与 11/21 nearest reward | GUI 证明可展示的真实交付；nearest 为外部指定、876 槽、三笔 +0.9996、3/4、末项失败，HAPPO=0 | GUI 原片/成片、时间索引、业务账本，nearest 的 nearest_reward.jsonl、demo_events、原始图像和 native_reward_review。两份原流合计约 13.467 GB，直接 COMPACT，不再要求凭旧 KEEP_RAW 保全逐源步序列 |
| A+B+C、forced continue | A/B 的早期接口失败与后续 B 事务分开。B 的 878/878 槽、4/4、ACK=1、一次 S10，W0/W1 严格加载；C Frozen W1 在 1,715 D12 截断，3/4、ACK=0 | 保留 `attempt_01/shared_learning` 中的 committed_slots、actual_dvm_probes、learning_result、CPU reload、W0/W1、manifest；保留 tracked `artifacts/cr12_shared_happo_abc_20261115/`。J061 COMPACT。C 的原 Journal 在本次盘点中已不存在，不计回收 |
| 多 episode、容量与恢复 | C3-B-R1 的前三个 episode 各 26 Physics、2 D12，末 episode 仅初始化一步，两次 S10 属于整组。C3-C-B-R2 的 U1 实际 M3/N50，2 D12、0 完成；C3-C-C 跨 Actual 到 U2 保留 Actor2、Adam step | 保留训练块、checkpoint_1/2、resume_load、readback 和实际 owner/Native 收据。原流精简后不能从 Physics 重建每个训练槽 |
| 10/300 长 pilot | 实际 M2/N4，374 槽、11 次真实 S10、U8/D12=256。保留 U4/U8 两套 checkpoint，各 28 文件、355,493,305 B。没有 Native on-policy 正奖励或策略性能鉴定 | 保留 `attempt_01/{training_slots.jsonl,training_updates.jsonl,training_events.jsonl,training_progress.json,checkpoints/}`、rollout 与 `repro/independent_review.json`。J085 COMPACT；更新、恢复、论文性能三种结论分别陈述 |

## 8. Valuable Learning Results Retention｜实际研究成果

**A 类研究结果。** 旧 proxy/简化环境确有训练与评估数据。Fixed12 四种方法各 5 集，最终覆盖均为 1；RL 用 118 步、AUC 0.485、重复率 0.415，nearest/greedy 用 126 步、AUC 0.612。这是有价值的对照，并不支持全面优胜。M3/N50 无 cooldown 时 final/best 覆盖 0.50/0.40；弱与激进 cooldown 的回放亦有实际差异。contract_c 的 fresh 训练为 99,900 步、333 次更新、seed 1；三类初态 best→final 完成为 20→20、22→19、17→15，训练后期退化也保留。[旧研究结果与证据表](../20261110/MRTA_CURRENT_STATE_AND_REMAINING_WORK_REVIEW.md)

`results/assignment_eval/fixed12_phase5/{per_episode.csv,summary.csv}` 和 `results/isaaclab/Isaac-Scan-Mobile-Manipulator-Direct-v0/happo/` 下 9d3、9e2、9g8i1 各自的实际 seed、best_model、models、训练配置、曲线与 TensorBoard 收据原位保留。三组各有 10 个 .pt；对应完整 seed 路径见 CSV。没有清理任何权重、优化器、checkpoint、训练账本或图像原件。这里的策略结果只适用于当时环境、对照和训练 seed。[9d3](../../202606/20260630/PHASE9D3_100K_TRAINING_AND_PLAYBACK_DIAGNOSTIC_ANALYSIS_REPORT.md) · [9e2](../../202606/20260630/PHASE9E2_COOLDOWN_100K_TRAINING_AND_PLAYBACK_ANALYSIS_REPORT.md) · [contract_c](../../202607/20260720/PHASE9G8I1_FRESH_100K_CONTROLLED_TRAINING_EXECUTION_AND_OFFLINE_AUDIT_REVIEW.md)

**B 类学习事务与 C 类 smoke。** W1 的一次真实更新、U1→U2 跨规模恢复、10/300 优化历史保留代表性权重、optimizer、progression、账本和独审。普通 wrapper、collector、Resolver、短窗或初始化失败只保留诊断和输入，未把一次更新提升为策略已有效。未来论文使用最终环境和统一协议；这些历史结果仍能解释方法选择与工程演进。[A+B+C 收口](../20261115/CR12_SHARED_HAPPO_ABC_STAGE_CLOSURE_REPORT.md) · [长 pilot](../20261122/LIFECYCLE_MRTA_S3_EXP_P1_B_HEADLESS_MULTI_UPDATE_NATIVE_PILOT_REPORT.md)

## 9. Recommended Cleanup Plan｜单一推荐范围

| 动作 | 文件 | 其中 Journal | 该动作逻辑 B（现存） | 本动作毛减少 NTFS B |
|---|---|---|---|---|
| KEEP | 16,361 | 7 | 37,497,728,494 | 0 |
| COMPACT | 137 | 137 | 90,783,132,204 | 80,176,693,248 |
| EXTRACT_AND_COMPACT | 2 | 2 | 7,508,086,803 | 3,535,011,840 |
| DELETE | 831 | 8 | 395,382,588 | 396,823,384 |
| DEFER | 20 | 0 | 84,318,518 | 0 |

**拟清 970 件 = 147 份 Journal + 823 件其他文件。** 非 Journal 中 640 份活动 CPython 缓存有同目录 tracked 源码，10 件为两个 pytest 缓存，3 个为可重新从成片提取的展示 PNG，168 份为 CPU `synthetic_trace.jsonl`。另两份共 65,070,990 B，是 `L/20261019_cr12_compact_closeout/repro/historical_60_compact_04/` 中用于旧 atomic_json 写盘计时的 `cpu_old_full_probe.json`、`cpu_old_full_result.json`。生成器 `reconstruct_historical_60.py` 会从原 result 与 sealed_probe 产生计时文件；原件和计时结果保留。上述非 Journal 合计 **370,195,784 B**。

专门评估了其他大件。R4 的 144.37 MB `result.json` 属正式证据；W8 的 106.62 MB result 及冻结 W1 的 107.25 MB result 可在物理原流精简后支撑回顾，保留。10 月平面运动 `analysis_02_native.json` 和 CSV 是诊断归约；同组有脚本可读，保留。旧 ZIP 的同名同长度成员不作为重复证明。没有提出删除 ignored 历史脚本或整个运行目录；已确认可丢弃的生成型产物已精确列名。

| 原 C1 编号 | 本轮结论 |
|---|---|
| C1-01～04；05～07 | P4 DELETE。分别为可再生缓存及三个展示截图，原测试与视频保留 |
| C1-08～09 | P0 KEEP。低速 R4 与最终 R2 的真实 ETA 全部保留 |
| C1-10～11 | J089、J092，P2 COMPACT。两组关键对照值、原参数和独审原位 |
| C1-12 | J141，P3 EXTRACT_AND_COMPACT。首错至关闭窗口留存后精简 |
| C1-13～15 | J147/J148/J149，P2 COMPACT。依据各自的 NPZ、frozen、motion_review 与 response 单独判断 |
| C1-16 | J096，P3 EXTRACT_AND_COMPACT。保留 W8 真实相机记录；之前的 C1 测试 fixture J095 不受影响 |

## 10. Required Evidence Extraction｜仅两份原始窗口

| CSV / 实际来源 | 半开字节区间与载荷 | 保留用途及定位依据 |
|---|---|---|
| J141，`L/s2_b_r5_b_r4_integrated_native/launch01/attempt_01/episode_000/probe_trace.jsonl` | `[1550793249,1609916642)`，**59,123,393 B** | launch01 独审 `raw.errors[].reference` 标识 seq397205，首行结束于 1,550,800,076。保留工厂合同缺失到关闭的全部原始行、原 pilot、旧源码及修复记录。之前的全局事务与整流前缀不再可独立复算 |
| J096，`L/20261124_m3n50_m2_b_r2_c1_w8_compact/attempt_01/episode_000/probe_trace.jsonl` | `[5811739954,5842331699)`，**30,591,745 B** | `L/20261124_m3n50_m2_b_r3_camera_isolated/r2_camera_window.json` 已登记区间及 43 次查询。保留选定相机 ON/查询原始记录和 r2_failure_boundary；原绝对 seek 不能直接对裁短文件运行 |

批准后可将两窗分别放在各自实验目录中。每份附原路径、原有整流身份、原绝对起止、首末记录或序号、窗口 SHA-256。核对长度等于 end−begin，比较原文件指定片段与落盘窗口的 SHA，保留绝对位置映射即可。两窗载荷共 **89,715,138 B**；两份小型身份记录预计再增 **2–8 KiB**。现有截图、事件账本、诊断数组已能支持的其他批次不再提取。

## 11. CR12 External Asset Recovery Package Plan｜五件 Git 外资产

建议后续在既有备份目录保存 **`E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/CR12_S2_R2_R4_ASSET_RECOVERY_20261129.zip`**。原资产继续原位保留，用户可另存该 ZIP 的云端副本。该包的恢复范围为这五件资产。源码、Journal、完整安装环境、正式审阅数据及 R4 历史版本包仍各走原有恢复途径。

下表 `USD/` 指 `E:/Project/IsaacLab_HARL/source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/usd/`。哈希取自实跑 `L/s2_b_r6_h_r1_carrier_startup_budget/formal_candidate.json`；C1 已逐件核哈希，R1 仅核对源路径、长度与现存清单。环境根为 `C:/isaacenvs/isaac45_harl`，Isaac Sim 包版本 **4.5.0.0**，安装 `VERSION` 值为 `4.5.0-rc.36+release.19112.f59b3005.gl`，正式入口使用 `apps/isaaclab.python.headless.rendering.kit`。

| 原路径（亦为恢复目标） | ZIP 内成员（省略共同顶层） | 原 B | 已登记 SHA-256 |
|---|---|---|---|
| `USD/configuration/cr12_fixed_lift0_base.usd` | `cr12_fixed_lift0_v1/usd/configuration/cr12_fixed_lift0_base.usd` | 4,231,823 | `fbd99d337da7da6c43aa88f342386d837bcdc8d3574f4a014983500e2043b0d1` |
| `USD/configuration/cr12_fixed_lift0_physics.usd` | `cr12_fixed_lift0_v1/usd/configuration/cr12_fixed_lift0_physics.usd` | 4,193 | `510df633a3ea4863518e910c167a9927e64217dad1b42e5f8713b433442c8dd8` |
| `USD/configuration/cr12_fixed_lift0_sensor.usd` | `cr12_fixed_lift0_v1/usd/configuration/cr12_fixed_lift0_sensor.usd` | 670 | `6dfda580d7c232a1955f96ac4077335dc028b8dbf89ddc42a1d62916065774f1` |
| `USD/cr12_fixed_lift0.usd` | `cr12_fixed_lift0_v1/usd/cr12_fixed_lift0.usd` | 3,170 | `c4e055af6761c0320fad4d560b35dd3529d620b86fbb508b0fa7ea18054a2d29` |
| `C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/extsPhysics/omni.physx.internal/data/usd/assets/box_high.usda` | `isaacsim_external/box_high.usda` | 198,855 | `fae119da855cad689084fe87d9f0189dd2184d7c2ab1a600a8f14c7b5d88a55e` |

ZIP 内共同根为 `CR12_S2_ASSET_RECOVERY/`。根下放 `README.md`、`SHA256.json`、`recovery_manifest.json` 和表中五个成员。manifest 记录归档相对路径、原来源和恢复目标、大小、SHA、对应 R2/R4、环境及组件版本；README 说明恢复顺序。根 USD 相对引用 `configuration/` 下的三层，physics 还引用同级 base。先按原目录结构恢复这四件，再在匹配安装下定位 `omni.physx.internal/data/usd/assets/box_high.usda`。恢复时对目标现有文件先查身份，仅缺失或不匹配者才需要另行处置。

建议使用 ZIP 的 **STORE** 方式。打包时核对五个源成员与正式 SHA，完成后重新从 ZIP 逐成员读回，校验五个路径、原长度及 SHA；另保存最终 ZIP 的整体 SHA 供用户校验云端副本。实际恢复后只读复核目标五件身份与相对引用即可。原始载荷 **4,438,711 B**，按 ZIP 头/目录及三份短文档增加 4–32 KiB，估算 **4,442,807–4,471,479 B**。本轮未新建 ZIP、未动安装、未上传。

## 12. Estimated Logical and Allocated Space Savings｜空间收益

| 项目 | 估算依据与结果 |
|---|---:|
| 原始移除范围 | 970 文件，0 目录；毛逻辑 **98,686,601,595 B** |
| 当前候选文件 NTFS 分配 | **84,108,528,472 B**；不同压缩状态已按现盘处理 |
| 新增窗口 + 两份记录（工程内） | **89,717,186–89,723,330 B** 逻辑；若按未压缩单独写入，约 **89,726,976 B** 分配 |
| 五资产包（工程外，同 E 盘） | **4,442,807–4,471,479 B** 逻辑，约 **4,444,160–4,472,832 B** 分配 |
| 工程目录自身净逻辑减少 | **98,596,878,265–98,596,884,409 B**；工程内只扣窗口和定位记录 |
| 同盘总体净逻辑减少 | **98,592,406,786–98,592,441,602 B**，约 **98.592 GB** |
| 预计同盘净释放分配空间 | **84,014,328,664–84,014,357,336 B**，约 **84.014 GB（78.24 GiB）** |
| 清理后工程逻辑大小 | 按 C1 交付后基线，为 **38,923,507,676–38,923,513,820 B**，另加本轮报告和 CSV 的实际字节，合计约 **38.924 GB** |

本轮交付大小亦计入工程预测：在上述基线上加本报告及 CSV 后，预计剩余 **38,924,202,188–38,924,208,332 B**。工程外其他区域沿用 C1 基线，本数值不是清理后实测。

两窗分别按现盘 4,096 B 簇向上取整，每份小型定位记录估计一簇。CSV 逐项逻辑净额按每份定位记录 2 KiB 的中值；CSV 的净额和需再扣仓外同盘 ZIP 才是上表的同盘总体收益。包、窗口与文件系统元数据的实际占用、期间其他写入以及用户选择的云端本地同步方式都会影响卷空闲量。所有预测都以本清单获批并完整实施为条件。

以 C1 的原方案为参照，Balanced 约 10.325 GB 逻辑 / 4.868 GB 盘位，Deep 约 16.693 GB 逻辑 / 8.132 GB 盘位。新推荐分别多约 **88.267 / 81.900 GB 逻辑**、**79.146 / 75.882 GB 盘位**。主要差异来自旧 B1 的真实重分类，模型和两套正式原件没有贡献任何删除收益。

## 13. Remaining Major Space Consumers｜清理后主要构成

- L 预计约 **37.537 GB**（含窗口）；其中七份完整 Journal **30,845,250,292 B**，可辨识到的当前分配为 **14,777,315,328 B**。低速 R4 是最大单件；旧 C1 测试 J095 和 J142 快显式 launch02 是最大的两个 P1。两个消费者只需有限区间，继续维持原路径及原件身份符合本轮完整保护要求；没有把改 fixture 或截短原路径列为方案。
- L 内保留的 JSON 约 3.140 GB，.pt 约 1.944 GB，另有账本/事件流、对诊断有价值的数组、扫描、点云、图像与视频。工程外部排除量、L 的总量、Journal 和各类型为不同口径，不能相加。C1 记录的非 L 大头仍为 .git、results、source/资产。此前缺失的物理原流和 Phase B 张量均未计入收益。
- 此轮未识别到需要仅凭历史 PASS 或“未来可能分析”而留下的大型原流。部分历史 JSON 仍达百 MB；它们是整流精简后可直接阅读的业务或控制摘要，保留的研究解释价值高于再压缩它们的收益。现有正式执行、已识别测试及模型加载输入继续可用；S3 本轮没有启动，也未被重新验证。

## 14. Unresolved Items and User Decisions｜审阅重点

| 暂缓对象 | 文件 / 字节 | 已知情况与后续选择 |
|---|---:|---|
| 三个历史训练 ZIP | 3 / 40,402,462 | C1 已对中央目录和同 seed 展开目录核对路径、长度；未验证完整字节身份及是否另承担独立备份。路径逐件见 CSV U 行，保留至确有需要再查 |
| 根 `assets/` 中未跟踪的场景 USD、纹理、缩略图 | 17 / 43,916,056 | 与 tracked `assets/assets.zip` 部分重叠，材料来源和可恢复性仍不充分。与正式四层 CR12 USD 分开处理，暂缓 |

三个旧 GUI prepare_only 批次仍原位保留其小型输入、CPU 回执及退出记录；已跟踪的 `ScanRobot.usd.back` 和全部 AgentRead 原件排除在清理选择之外。U 不妨碍审阅其余范围。

**需要用户决定的是整份推荐清单及两项留窗后的证据损失是否可接受。** 若确需保留能按任意新 Physics 重新分析的特定旧实验，可在审批时按 J 编号剔除；无需重新选择三档方案。五资产包的具体位置按第 11 节建议，后续由用户自行保存云端副本。只有 GPT 审阅及用户明确批准之后才进入实际清理。届时可用一份统一清理记录说明失效的原流引用和仍可复核的证据，历史报告保持原文。

## 15. Scope Compliance｜复核与停止边界

唯一新增交付为本报告和同目录 CSV。逐项核对 CSV 全部 Journal 的唯一路径、原 C1 类别、新等级与动作，验证全部 247 个批次扣除已列成员后的集合互斥。候选不含 Git tracked 文件，P0/P1、两次 ETA、模型、优化器与固定测试输入全部与拟清集合分离。候选文件数、NTFS/逻辑毛额、两窗及 ZIP 的新增估计已独立加总。

本轮为只读证据调查与方案设计。实际删除、移动、解压历史包、提取窗口、创建 ZIP、上传、Git 写操作及 CPU/Native 业务实验均为零；没有修改源码、配置、测试、checkpoint、历史报告或资产。S2 维持 CLOSED。本轮到 C1-R1 停止。

| 辅助证据 | 对应结论及范围 |
|---|---|
| [C1 盘点](S2_POST_CLOSURE_ARTIFACT_INVENTORY_AND_RETENTION_ASSESSMENT_REPORT.md) · [R2 阶段收口](S2_EXECUTION_LAYER_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md) · [低速 R4](../20261127/M3_N4_S2_B_R4_STANDARD_SERVO_RUNTIME_INTEGRATION_AND_NATIVE_ACCEPTANCE_REPORT.md) | 全工程基线、正式输入和历史恢复条件 |
| [旧分组清单](../20261122/large_run_groups.csv) · [历史逐路径保护记录](../20261122/physics_trace_cleanup_r4_execution.json) | 复用实验身份与来源；本轮以现存路径与新原则另行定级 |
| [快显式工厂首错与碰撞](../20261128/M3_N4_S2_B_R5_B_R4_FULL_INTEGRATED_NATIVE_ACCEPTANCE_AND_EXECUTION_LAYER_CLOSURE_REPORT.md) · [W8 有效前缀](../20261124/M3_N50_M2_B_R2_HANDOFF_BUDGET_EVIDENCE_COMPACTION_AND_NATIVE_RETEST_REPORT.md) | 两窗的历史身份、可保留的原始时段及其局限 |
| [Phase A 纯接口诊断](../../202608/20260809/PHASE_A_PURE_INTERFACE_IDENTITY_DIAGNOSTICS_IMPLEMENTATION_REPORT.md) · [Phase B 收口](../../202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md) | 阶段边界、回放与旧优化状态，未追溯重跑 |
