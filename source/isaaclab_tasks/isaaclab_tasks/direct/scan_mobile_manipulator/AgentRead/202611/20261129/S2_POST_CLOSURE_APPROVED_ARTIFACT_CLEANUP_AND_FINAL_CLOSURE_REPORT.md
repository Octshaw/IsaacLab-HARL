# C3+C4｜已批准的实验产物清理、恢复归档与最终收口

**Classification**　`S2-POST-CLOSURE-C3-C4-APPROVED-ARTIFACT-CLEANUP-AND-RECOVERY-PACKAGING-COMPLETE-AWAITING-GPT-FINAL-REVIEW`

2026-11-29（北京时间） · 工程 `E:/Project/IsaacLab_HARL` · `S2_EXECUTION_LAYER_CLOSURE=CLOSED`。文中 `L/` 为仓库根下 `logs/scan_assignment/`。表内空间以字节计，GB 为十进制。

## 1. Executive Summary｜执行结果

**批准的 970 个文件全部实际删除**，其中历史 Journal 147 份、其他文件 823 个，删除目录 0 个。跳过、占用、失败、执行前缺失及越界删除均为 0。工程前后消失的路径集合与批准集合完全相等。原路径保留的七份完整 Journal 共 30,845,250,292 B。五资产 ZIP 和两份证据窗口均已完成独立落盘读回。[逐文件执行清单](S2_POST_CLOSURE_ARTIFACT_CLEANUP_EXECUTION.csv)

实际毛逻辑减少 **98,686,601,595 B**。计入工程内新文件和工程外同盘恢复包后，同盘净逻辑减少 **98,591,912,583 B**，按逐文件分配量估算净回收 **84,061,303,611 B**。最终采样 E 盘可用 **197,527,957,504 B**，卷变化和逐文件核算见第 9 节。

## 2. Approved Cleanup Scope｜唯一批准清单

本机重新计算 C1-R1 CSV SHA-256 为 `378944f18c9721a5ff2aa44b3f606281f935bf5873eb278ce78fce5759e8ebed`，与用户批准版相同。481 条数据记录中，154 条为 J001–J154，247 条为 B001–B247。动作筛选得到 180 条候选，150 条为单文件，30 条为显式成员集合。按 JSON 解析成员名后共 970 个大小写不重复的仓内字面文件路径。247 个批次行按排除已单列成员后的剩余集合核对，全部只保留。[批准清单](S2_POST_CLOSURE_ARTIFACT_RETENTION_RECLASSIFICATION.csv) · [批准方案及证据边界](S2_POST_CLOSURE_ARTIFACT_RETENTION_RECLASSIFICATION_REPORT.md)

| 批准动作 | 记录 | 实际删除文件 | 其中 Journal | 毛逻辑 B | 毛 NTFS 分配 B |
|---|---:|---:|---:|---:|---:|
| COMPACT | 137 | 137 | 137 | 90,783,132,204 | 80,176,693,248 |
| EXTRACT_AND_COMPACT | 2 | 2 | 2 | 7,508,086,803 | 3,535,011,840 |
| DELETE | 41 | 831 | 8 | 395,382,588 | 396,823,384 |
| 合计 | 180 | 970 | 147 | 98,686,601,595 | 84,108,528,472 |

## 3. Pre-execution State｜执行前

工程根由文件系统及 Git 双重定位。分支 `main`，HEAD `6099301641825e57b82a2b7e1b4f305b09d2ba24`，较本地 `origin/main` 领先 6 个提交。index 暂存 0，tracked 工作树修改 0。原有四份非 ignored 未跟踪文件均在本报告同目录，分别为 C1 主报告、C1 清理候选 CSV、C1-R1 主报告、C1-R1 重新分类 CSV。

- 含 `.git` 和 ignored 文件的整个工程实测 27,041 个普通文件、137,521,223,577 B、6,537 个子目录，重解析点 0。执行前卷可用 111,940,636,672 B。采用本轮实测作为起点。
- 已按当前 3,514 个 Git tracked 路径及批准 CSV 中 P0/P1、KEEP/DEFER、U 的具体成员排除冲突。核对了明确保留的 416 个文件和 247 个批次剩余集合的数量/逻辑总量。970 个候选的长度及分配量按批准行逐文件或逐集合相符。640 个字节码缓存各有对应的同目录 tracked 源码。
- 逐路径检查绝对路径、路径穿越、大小写、路径分隔符、目录、链接、重解析祖先和单链接身份。执行前保存长度、NTFS 分配、时间、卷号、文件 ID、链接数和文件属性。清单生成后，在相关源代码/实验脚本与配置中未发现新增的当前读取方。大型历史 Journal 沿用已有身份、路径和实测元数据，未全量重算 SHA。

## 4. CR12 External Asset Recovery Package｜五资产恢复包

新建并验证 `E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/CR12_S2_R2_R4_ASSET_RECOVERY_20261129.zip`，**4,452,336 B**，NTFS 分配 **4,452,352 B**。整体 SHA-256 为 **`faca533793d6a2b78397cbd85555520c99efed2f74792ed3ce91b189e2a76d3c`**。同目录 `.zip.sha256` 的 108 B 已重读。两个目标原先均不存在。[恢复 ZIP](../../../../../../../../../IsaacLab_HARL_backups/cr12_standard_servo_v1/CR12_S2_R2_R4_ASSET_RECOVERY_20261129.zip) · [整体校验文件](../../../../../../../../../IsaacLab_HARL_backups/cr12_standard_servo_v1/CR12_S2_R2_R4_ASSET_RECOVERY_20261129.zip.sha256)

源文件共 **4,438,711 B**。打包前比对 R2 `formal_candidate.json` 与 R4 `launch01/frozen_before_launch.json` 内的冻结身份，打包后独立打开落盘 ZIP。8 个唯一 STORE 成员的路径通过核对，5 件源资产逐件重读长度、SHA 并与两份冻结记录相符，其余 3 件为 `README.md`、`SHA256.json`、`recovery_manifest.json`，均已重读。五个生产源仍在原位。

| 资产 | 原始 / 解包 B | 源、冻结、包内共用 SHA-256 |
|---|---:|---|
| cr12_fixed_lift0.usd | 3,170 | `c4e055af6761c0320fad4d560b35dd3529d620b86fbb508b0fa7ea18054a2d29` |
| configuration/cr12_fixed_lift0_base.usd | 4,231,823 | `fbd99d337da7da6c43aa88f342386d837bcdc8d3574f4a014983500e2043b0d1` |
| configuration/cr12_fixed_lift0_physics.usd | 4,193 | `510df633a3ea4863518e910c167a9927e64217dad1b42e5f8713b433442c8dd8` |
| configuration/cr12_fixed_lift0_sensor.usd | 670 | `6dfda580d7c232a1955f96ac4077335dc028b8dbf89ddc42a1d62916065774f1` |
| box_high.usda | 198,855 | `fae119da855cad689084fe87d9f0189dd2184d7c2ab1a600a8f14c7b5d88a55e` |

四层原位于任务目录 `assets/rokeaCR12/derived/fixed_lift0_v1/usd/`。保留根层到 `configuration/` 三层以及 physics 到相邻 base 的相对引用。外部箱体位于 `C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/extsPhysics/omni.physx.internal/data/usd/assets/box_high.usda`。安装环境包版本为 `4.5.0.0`，安装 VERSION 为 `4.5.0-rc.36+release.19112.f59b3005.gl`。包内说明给出五资产的恢复目标、操作和哈希核对方式。完整 Isaac Sim 安装、源码、运行及历史版本沿用既有恢复来源。本轮未实际恢复或上传。

## 5. Retained Evidence Windows｜两个原始字节窗口

| 原流与窗口 | 零基绝对半开区间 | 载荷 B | 首末序号 / 完整行数 | 原片段与落盘窗口 SHA-256 |
|---|---|---:|---|---|
| J096 W8 相机 | [5811739954,5842331699) | 30,591,745 | 1786942–1796219 / 9,278 | `1073e8f76ed04830615a7be5d1e0f826dd487aa9f080a76bcc0452dabc787bbf` |
| J141 快速显式工厂 launch01 | [1550793249,1609916642) | 59,123,393 | 397205–411232 / 14,028 | `486f830a08c9d80cefbeffcf5696cf0fcdb23eadf3923a501d40ea1d7363dfe2` |

- **J096** 的原件为 5,898,170,161 B。逐个核对相机定位回执的 43 个查询偏移、相应序号与相机 ON，另保留原失败边界。二进制窗口从 `m2_common_geometry` 到 `m2_callback_released`。另一个旧 C1 测试源 J095 仍完整。[J096 窗口](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/attempt_01/episode_000/retained_evidence/camera_query_window.jsonl) · [来源与偏移映射](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/attempt_01/episode_000/retained_evidence/camera_query_window_provenance.json)
- **J141** 的原件为 1,609,916,642 B。独审 `raw.errors[0].reference` 指向 seq397205 的 `m2_arm_started`，窗末 `source_STOPPED_cleanup` 位于原 EOF。launch02 对应物理碰撞的 J142 仍完整。[J141 窗口](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r4_integrated_native/launch01/attempt_01/episode_000/retained_evidence/factory_failure_to_close_window.jsonl) · [来源与偏移映射](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r4_integrated_native/launch01/attempt_01/episode_000/retained_evidence/factory_failure_to_close_window_provenance.json)

两窗按原始字节偏移读取，未转换编码、行尾或序列化。对原片段及重新打开的落盘窗口分别计算 SHA 并逐块逐字节比较，长度及首末行边界一致后才删除对应原流。两份 provenance 均已落盘读回，内含来源文件 ID、历史整流 SHA 及其独审出处、首末事件和新路径。窗口相对偏移等于原绝对偏移减去表中的起点。

## 6. Actual Cleanup Execution｜实际删除

970 个普通文件均记为 `DELETED`。137 份 COMPACT 对应的 519 条紧凑证据引用（500 个不同文件）及 192 条有值的报告引用（117 个不同文件）在删除前后都可访问。核对覆盖批次根、仓库根及跨批次路径；J018 与保留的 J016 还逐件核对相同 SHA。两个 EXTRACT_AND_COMPACT 分别在各自窗口读回后完成。

831 个 DELETE 包含 8 份已批准的 Journal、640 个字节码缓存、10 个 pytest 缓存文件、3 张展示抽帧、168 条合成测试流文件、2 个旧写盘计时文件。原视频、帧时间表、抽帧脚本、固定测试输入、源结果和诊断均留存。AgentRead 历史验证目录中的两份明确列名的 `.pyc` 也各自有 tracked 源码；历史报告删除数为 0。

按批准路径逐件取得普通文件句柄，在同一句柄核对卷号、文件 ID、最终绝对路径、长度、修改时间、属性及单链接后标记删除并关闭。再次检查路径消失后逐行写入、刷新执行 CSV。所有 970 行包含动作、执行前元数据、归档条件、执行结果和执行后存在性；Journal 行还记录实验批次、保留证据、原报告和已失去的复核能力。执行 CSV 的 SHA-256 为 `d67d18ac277196967587a36f874c613f3d8be878d29f27aa183521318ee31665`。

## 7. Protected Evidence and Dependency Verification｜保护核对

对 **644 个独立保护文件**，逐个复核原路径、文件 ID、逻辑长度和修改时间；在所记录的文件身份及元数据范围内全部相符。此项包含仓外资产与历史恢复文件。七份完整原流的最终路径、长度及依赖如下。

| 原流 | 原路径（相对于 L） | 逻辑 B | 完整保留的用途 |
|---|---|---:|---|
| J016 | [20261016_cr12_carrier_transfer/attempt_01/probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/attempt_01/probe_trace.jsonl) | 328,904 | Carrier supervisor 对 REFERENCE_FILES 检查整件 SHA |
| J017 | [20261016_cr12_carrier_transfer/attempt_02/probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/attempt_02/probe_trace.jsonl) | 389,451 | Carrier scene 测试重读 mounted_geometry 与原样本 |
| J095 | [20261124_m3n50_m2_b_c1_r1_t13/attempt_01/episode_000/probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/episode_000/probe_trace.jsonl) | 6,303,556,820 | 旧 C1 测试分别 seek 到 2420004、6261700787 |
| J132 | [s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/probe_trace.jsonl](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/probe_trace.jsonl) | 16,508,894,900 | 低速 R4 正式验收及 R1 起步回放 |
| J142 | [s2_b_r5_b_r4_integrated_native/launch02/attempt_01/episode_000/probe_trace.jsonl](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r4_integrated_native/launch02/attempt_01/episode_000/probe_trace.jsonl) | 4,326,540,993 | 快显式 launch02 的三机首运准入回放 |
| J153 | [s2_b_r6_g_native_force_formal_integration/launch01/attempt_01/episode_000/probe_trace.jsonl](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/launch01/attempt_01/episode_000/probe_trace.jsonl) | 7,379,825 | 原 H 拒绝起步的两个源边界，供 R1 重放 |
| J154 | [s2_b_r6_h_r1_carrier_startup_budget/launch01/attempt_01/episode_000/probe_trace.jsonl](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r1_carrier_startup_budget/launch01/attempt_01/episode_000/probe_trace.jsonl) | 3,698,159,399 | R2 正式验收及 OFF 修复后的独立重放 |

- **R2/R4 验收与回放**。R2 实跑在 R1/launch01，签核和重放在 R2 目录。R2 和 R4 各四组六件真实扫描，合计 48 件，含 RGB-D 和 WORLD PLY。业务账本、交付/双退役、Terminal ACK、独审、数值消费者、原版/修复版审阅器与冻结输入均在。旧 C1-08 的 R4 `launch01/monitor.jsonl`（158,238 B）及 C1-09 的 R2 `progress.jsonl`（58,704 B）原位。
- **正式输入**。R2 的 157/157 项直接输入和 32/32 资产在位，R4 为 145/145 和 32/32；直接输入均 tracked，各组 32 资产中 27 tracked。曾未跟踪的 29 项仓内冻结输入已在当前 HEAD。已知离线消费者修复前后的源码和差异回执均在，仍可依原版本复核。仓外 R4 三个历史版本目录、四个旧 ZIP/配套 SHA 以及 runtime_verified 恢复说明均在。
- **现行依赖**。R1 `check_startup.py` 对原 H、R4、快显式 launch02 仍可寻址。R2 `review_run.py` 引用的 `s2_b_r5_b_r4_integrated_native/review_once.py` 中的 MeasurementReader 原位。C/schedule、R5/R6 的轨迹及候选、固定 `trace.jsonl`、10/19 的状态和轨迹、停车与相机的旧 JSON，以及三个旧 supervisor 引用的 ignored 辅助脚本均在。核对的是当前本机文件和静态读取关系。

## 8. Historical Learning Results Preservation｜学习成果

| 成果或事务 | 清理后核实的材料 |
|---|---|
| Fixed12 与早期 M3/N50 | Fixed12 的 per_episode.csv、summary.csv 在位。9d3、9e2、9g8i1 的 seed 配置、best/final 权重、结果等分别 14、14、22 个明确保留文件，每组 10 个 .pt。旧 proxy 的评估与后期退化证据仍可引用。 |
| W0/W1 与真实学习事务 | 原目录 8 件含 W0/W1、manifest、学习结果和加载/事务证据；tracked ABC 8 件和当前 W1 provider 的三项输入原位。旧 B 的 878 个槽、4/4 和一次 S10 依其原有实验范围使用。 |
| U1→U2 恢复 | S067–S070 各组 checkpoint、加载及读回材料保留，另核对三份原始事务/读回文件。 |
| 长 pilot 的 U4/U8 | 两套各 28 件、355,493,305 B；共 48 个 .pt，另有 5 个关键账本/进度文件。优化器、训练配置、训练槽/更新及独审可定位。 |

此次逐路径核对保留了早期真实学习数据及其适用条件。模型加载、策略效果重测、HAPPO 更新和 S3 训练执行次数均为 0。

## 9. Actual Storage Savings｜实际空间收益

| 口径 | 逻辑 B | NTFS 分配 B |
|---|---:|---:|
| 实际删除 970 件 | 98,686,601,595 | 84,108,528,472 |
| 新增 J096 窗口 / provenance | 30,591,745 / 2,991 | 14,598,144 / 2,991 |
| 新增 J141 窗口 / provenance | 59,123,393 / 3,070 | 27,648,000 / 3,070 |
| 新增仓外 ZIP / SHA | 4,452,336 / 108 | 4,452,352 / 112 |
| 新增执行 CSV / 主报告 | 492,964 / 22,405 | 495,616 / 24,576 |
| 工程自身净逻辑减少 | **98,596,365,027** | — |
| 同盘全部新增开销抵扣后的净回收估算 | **98,591,912,583** | **84,061,303,611** |

| 实测对象 | 执行前 | 执行后 | 变化 |
|---|---:|---:|---:|
| 工程逻辑 B，含 .git、ignored 与本报告 | 137,521,223,577 | 38,924,858,550 | 减少 98,596,365,027 |
| 工程普通文件数 | 27,041 | 26,077 | 减少 964 |
| 工程内子目录 | 6,537 | 6,539 | 新增两个留窗目录，删除 0 |
| E 盘可用 B | 111,940,636,672 | 197,527,957,504 | 增加 85,587,320,832 |

卷可用量按整个 E 盘采样（北京时间执行前 17:32:34，执行后 17:39:30）。卷实测增长比按本轮文件推算的净分配额多 1,526,017,221 B，差额原因未归因。E 盘上其他写入/释放及 NTFS 元数据会影响卷值。按 C1-R1 同口径，普通文件取 FileStandardInfo.AllocationSize，压缩/稀疏属性文件取 GetCompressedFileSizeW；小型压缩标记文件可能返回字节长度。两份 provenance 的 FileStandardInfo 值各为 4,096 B。采用同一文件口径计算预测与实现值，净回收属于估计。

与预测相比，毛逻辑和候选分配字节完全相同，ZIP 在预测范围内。两窗实际继承 NTFS 压缩，载荷合计 89,715,138 B、分配 42,246,144 B，低于此前按未压缩文件估计的占用。执行清单和本报告也有实际开销。故同盘净逻辑约 98.592 GB（预测 98.592 GB），净分配约 84.061 GB（预测 84.014 GB）。工程最终约 38.925 GB（预测 38.924 GB）。剩余同名完整 Journal 七份，30,845,250,292 B 逻辑、14,777,315,328 B 分配。

## 10. Historical Evidence and Reference Impact｜历史引用与复核能力

147 份已清理原流中，109 份属于控制、物理及执行基础设施，38 份属于生命周期与学习工程。历史报告上的对应全流路径现已失效。CSV 可按 `artifact_id`、`batch_root` 和 `actual_path` 找到具体批次，按 `retained_evidence`、`source_report` 与 `lost_review_capability` 找到逐项保留及损失。含 CPU 派生流、快照与空负例，文件数不能换算为成功 Native 运行次数。

普通历史试验仍保有已产出的配置、归约、账本、学习事务、审阅、模型或扫描原件。此前未归约的任意 Physics 时间段、完整事件重排序、依旧原流路径或整流 SHA 的历史复审，已按批准放弃。J018 的字节身份可在 J016 找到，原快照路径已移除。J096 和 J141 仅能按保留窗口及其绝对偏移映射查看对应事件。现有历史报告保留形成时的原文。

## 11. Remaining Items and Exceptions｜遗留事项

20 个 U 类对象共 84,318,518 B 继续保留，包括 3 个旧训练 ZIP 和 17 份根 assets 下的场景、纹理及缩略图。Phase B 旧 checkpoint manifest 的 11 项仍为 2 份 JSON 在位、9 个 .pt 既有缺失，涉及 actor、优化器、critic 和 value normalizer。未计入此次删除或收益。部分更早的原流（如 Frozen W1 C）在本轮开始前已缺失。无待补做的清理、归档或保护异常。外部五资产包由用户自行备份至云端。

## 12. Final Repository State｜最终 Git 与交付

最终 `main` / `6099301641825e57b82a2b7e1b4f305b09d2ba24`，较本地 `origin/main` 领先 6。index 暂存 0，tracked 工作树修改 0。非 ignored 未跟踪文件共 6 个，均在本报告目录：原有 C1/C1-R1 四份，加本报告和执行 CSV。四份窗口/来源记录位于 L 的 ignored 目录。外部恢复 ZIP 与整体 SHA 位于同盘仓外。

整棵工程前后元数据差集为删除 970 文件、新增 6 文件、新增 2 目录、删除 0 目录，其他已有文件的长度、修改时间和属性差异为 0。没有额外大型重复备份。此前 C1、C1-R1、历史报告以及 tracked 的 TASK_PROGRESS、REPORT_INDEX 均原样保留。按本轮显式的 tracked 内容保护要求，最新进度与交接记录在本报告第 13 节。

## 13. S3 Handover｜交接摘要

- **S2 保持 CLOSED。** 当前正式 R1 Force surface 为 `scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r6h_r1_startup_boundary_v1.json`，SHA-256 `9c8906ee862500c4437775dac908906f4c706db1d808cdf0d9c2c03e5755bf51`。R2 当前验收与 R4 基线、八组扫描、账本、ACK、冻结和恢复链均可定位。
- **完整原流与历史边界。** J016/J017 维持 Carrier 的两项真实测试，J095 维持绝对偏移测试，J132/J154 维持正式两套验收，J142/J153 维持起步回放。109 份控制/物理原流和 38 份生命周期/学习原流已精简。J096、J141 的 `retained_evidence` 窗口及定位记录可直接从第 5 节打开。
- **学习与恢复。** Fixed12、早期 M3/N50、W0/W1、跨阶段恢复和 U4/U8 优化状态保留。五资产恢复包位于 `E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/CR12_S2_R2_R4_ASSET_RECOVERY_20261129.zip`，SHA-256 `faca533793d6a2b78397cbd85555520c99efed2f74792ed3ce91b189e2a76d3c`。旧 R4 历史恢复包继续使用原位置。
- **容量与待办。** 工程净逻辑减少 98,596,365,027 B，同盘净分配估算 84,061,303,611 B，E 盘剩余 197,527,957,504 B。20 个 U 类留置，Phase B 九个旧权重缺口仍按历史登记。清理异常 0。此次交接仅核对文件和依赖，S3 训练有效性未获新的运行验证。

## 14. Scope Compliance｜执行边界

使用批准 CSV、文件元数据、必要的证据身份与只读 Git 检查。未删除目录、tracked、U 或清单外普通文件，未全局清缓存、清回收站、更改权限或处理其他备份。正式源码、配置、测试及生产资产未修改。Native App、业务/回归实验、模型训练、重放和历史审阅运行次数均为 0。Git 写操作、云端上传、S3/S4 开发均为 0。

## 15. Closure Decision｜收口决定

批准范围、两窗、恢复包、逐文件执行及最终保护核对全部完成，S2 保持 CLOSED，等待 GPT 最终审阅。

| 核对主题 | 复核入口 | 关键字段或定位 |
|---|---|---|
| 授权与实际执行 | [批准 CSV](S2_POST_CLOSURE_ARTIFACT_RETENTION_RECLASSIFICATION.csv) · [执行 CSV](S2_POST_CLOSURE_ARTIFACT_CLEANUP_EXECUTION.csv) | 按 artifact_id 及精确实际路径关联。每行均可核对逻辑/分配、归档状态、结果和历史影响 |
| 原始保留窗口 | [J096 provenance](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/attempt_01/episode_000/retained_evidence/camera_query_window_provenance.json) · [J141 provenance](../../../../../../../../logs/scan_assignment/s2_b_r5_b_r4_integrated_native/launch01/attempt_01/episode_000/retained_evidence/factory_failure_to_close_window_provenance.json) | 两组绝对偏移、历史整流身份出处、窗口 SHA、首末记录 |
| 正式输入与验收 | [R2 冻结](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r1_carrier_startup_budget/formal_candidate.json) · [R4 冻结](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/frozen_before_launch.json) · [S2 阶段收口](S2_EXECUTION_LAYER_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md) | 直接输入、asset_sha256、消费者修复边界及旧恢复路径 |
| 仓外五资产及历史边界 | [ZIP](../../../../../../../../../IsaacLab_HARL_backups/cr12_standard_servo_v1/CR12_S2_R2_R4_ASSET_RECOVERY_20261129.zip) · [SHA](../../../../../../../../../IsaacLab_HARL_backups/cr12_standard_servo_v1/CR12_S2_R2_R4_ASSET_RECOVERY_20261129.zip.sha256) · [C1 盘点](S2_POST_CLOSURE_ARTIFACT_INVENTORY_AND_RETENTION_ASSESSMENT_REPORT.md) | 五资产按包内说明核验。历史版本恢复包、Phase B 既有缺口见 C1 |

