# S3 Milestone Audit · Repository Inventory, Commit Readiness and Storage Cleanup Planning

2026-11-22 · READ_ONLY · 仓库根目录 `E:\Project\IsaacLab_HARL`

**先备份本机独有模型与关键收据，再由用户按文件审阅并提交源码，最后决定空间整理。** 盘点时有 27,184 个普通文件、5,885 个子目录。逻辑合计 **106,894,385,034 B（106.894 GB / 99.553 GiB）**，NTFS 返回的普通文件主数据流分配合计 **106,942,617,272 B（106.943 GB）**。E: 卷可用 **55,066,537,984 B**。最大的空间来源是 CR12 物理原始流水；排除证据的保守方案只能回收约 7.90 MB 的当前分配空间。

## 一、范围、计量与分布

扫描采用一次 Windows 目录元数据枚举（FileIdBothDirectoryInfo），于本地 13:16:41 取得快照。按文件名位置汇总逻辑 EOF、AllocationSize、LastWriteTime，并按同卷文件 ID 单独去重。目录数不含根，重解析点跳过数 0，访问失败 0，重复或为零的文件 ID 数 0。目录元数据、替代数据流、NTFS 日志及块级去重的卷级净成本 UNKNOWN；删除后的实际 free-space 变化也需届时测量。统计先于本轮交付文件写入，属于同一时间窗口的非原子快照。下表 GB 为十进制，GiB 为二进制。

| 一级目录或根文件 | 文件数 | 逻辑 GB | 占比 |
|---|---|---|---|
| logs | 13,738 | 105.451 | 98.650% |
| .git | 5,522 | 0.549 | 0.514% |
| results | 2,336 | 0.452 | 0.422% |
| source | 3,041 | 0.319 | 0.298% |
| assets | 19 | 0.052 | 0.048% |
| docs | 385 | 0.043 | 0.040% |
| scripts | 729 | 0.019 | 0.018% |
| outputs | 1,232 | 0.004 | 0.004% |
| RAL | 63 | 0.003 | 0.003% |
| artifacts | 8 | 0.002 | 0.002% |
| tools | 43 | 0.000 | 0.000% |
| [root files] | 17 | 0.000 | 0.000% |
| docker | 21 | 0.000 | 0.000% |
| apps | 10 | 0.000 | 0.000% |
| .vscode | 7 | 0.000 | 0.000% |
| .github | 10 | 0.000 | 0.000% |
| .aws | 3 | 0.000 | 0.000% |
| .agents | 0 | 0.000 | 0.000% |
| TEMP | 0 | 0.000 | 0.000% |

AgentRead 位于 source 下，1,135 文件 / 74,792,896 B；.git/objects 为 490,161,565 B，.git/lfs 为 58,533,522 B。logs 的文件都在 scan_assignment 下，其中 190 个 run group 共 105,451,365,703 B，另有 2,595 B 位于 scan_assignment 直属层。不同层级可重复包含同一文件。目录前 30、文件前 50、全部 69 个扩展名、12 个修改月份及 14 个重点路径详见[容量明细](storage_inventory_summary.csv)。

| 扩展名 | 文件数 | 逻辑 GB |
|---|---|---|
| .jsonl | 1,043 | 100.974 |
| .pt | 375 | 2.147 |
| .json | 4,701 | 2.056 |
| .pack | 2 | 0.392 |
| .log | 762 | 0.289 |
| .csv | 512 | 0.165 |
| .step | 1 | 0.164 |
| (none) | 5,548 | 0.156 |

按最后修改月份，2026-11 归属 98.059 GB，2026-10 归属 7.483 GB。复制和修改也会更新 mtime，不能据此反推出逐月净增长。P1-B 另有运行内快照：U1、U4、U8、U11 的 attempt 汇总依次为 0.213、1.200、2.508、3.253 GB。关闭和复核后整个 run group 为 3.470 GB。

## 二、实验日志与证据来源

| 最大 run group（相对 logs/scan_assignment） | 文件 | 总 GB | Physics raw GB |
|---|---|---|---|
| 20261115_cr12_fixed5s_handoff_frozen_w1_01 | 51 | 13.602 | 13.347 |
| 20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward | 70 | 6.855 | 6.739 |
| 20261115_cr12_fixed5s_handoff_forced_continue_happo_01 | 67 | 6.850 | 6.710 |
| 20261114_cr12_fixed5s_handoff_gui_cc0f42eb | 64 | 6.846 | 6.728 |
| 20261113_cr12_fixed5s_handoff_gui_e39f2a8f | 82 | 6.816 | 6.702 |
| 20261114_cr12_fixed5s_handoff_gui_4729b331 | 68 | 4.577 | 4.485 |
| 20261105_cr12_handoff_closeout_recovery | 371 | 4.377 | 4.161 |
| 20261105_cr12_fixed5s_handoff | 310 | 4.313 | 4.194 |
| 20261111_cr12_fixed5s_handoff_gui_f7e5ac4e | 65 | 4.249 | 4.184 |
| 20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking | 608 | 4.230 | 4.073 |

| 最大单文件（均相对 logs/scan_assignment） | 逻辑 B |
|---|---|
| 20261115_cr12_fixed5s_handoff_frozen_w1_01/attempt_01/probe_trace.jsonl | 13,346,666,474 |
| 20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/probe_trace.jsonl | 6,739,203,795 |
| 20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/probe_trace.jsonl | 6,728,254,899 |
| 20261115_cr12_fixed5s_handoff_forced_continue_happo_01/attempt_01/probe_trace.jsonl | 6,710,166,798 |
| 20261113_cr12_fixed5s_handoff_gui_e39f2a8f/attempt_01/probe_trace.jsonl | 6,701,606,231 |

190 组的互斥字节分类为 Physics raw 100.106 GB、模型/Checkpoint 1.945 GB、console/Kit 0.286 GB、图像/视频 0.089 GB、CPU/repro 剩余输出 0.919 GB、其他 2.106 GB。分类按保存路径与名称识别，先识别模型和 raw，再识别媒体等；CPU 运行的模型归模型列。review 列表示发现原结果文件，部分失败也有 review。报告列按 772 份 AgentRead/RAL 文本中的独立组名匹配，0 表示未查到明确字面引用，间接依赖为 REVIEW_REQUIRED。每组日期、分项字节、报告/review 定位及保留意见见[运行组清单](large_run_groups.csv)。

**原始证据依赖**　保护按业务来源和报告用途确定。351 个重点报告 Markdown 目标已按原相对位置检查。6 个未解析目标全部位于 9 月 24 日的一份历史导航快照，重复了月/日路径；当前 Phase B 正式报告及其收据单独核对，历史链接保持原样。论文 TeX 的显式本地 bibliography 能定位；通过正文、外部论文材料或人工选图建立的其他依赖仍可能存在。[精确报告—路径映射](protected_artifacts.json)

| 保护链 | 原始来源及用途 |
|---|---|
| 10-09 固定双 CR12 | shared_task_handover 与 contact_precision_retest 的原决策、Release/Reassign、验证脚本和收据；shared_handover_video 的 raw/review MP4 各有用途。[双机交接](../../202610/20261009/CR12_SHARED_TASK_HANDOVER_IMPLEMENTATION_REPORT.md) |
| 11-05 H2 六组 | 20261105_lifecycle_h2_pilot/run_01 的配置、results.json / CSV、各条件事件 JSONL 及曲线支撑六组 CPU 软件执行模型。[六组报告](../20261105/LIFECYCLE_STALL_RELEASE_REASSIGN_PILOT_REPORT.md) |
| Phase B CLOSED | 20260924/phase_b_final_closure_artifacts，保存 process_a 保存收据、a_to_b_gate、跨进程状态等值、process_b 加载与后续更新及 final_result.json。当前本地张量缺口见下节。[最终关闭](../../202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md) |
| 11-14 原生 4/4 对照 | 以 gui_cc0f42eb/attempt_01 的 complete=true、独立复核、四任务收据及原 Camera PNG 为准。gui_4729b331 的 complete=false，另有原视频、展示投影与报告；两组均保留。[P0 对照](LIFECYCLE_MRTA_S3_EXP_P0_NATIVE_HANDOFF_DIFFERENTIAL_AND_EXPERIMENT_READINESS_REPORT.md) |
| N19 / N20 | 20261119_…_n19_long_wall 的原 trace、控制输入与失败边界，20261120_s3_c2_n20_tracking_review_probe 的派生关节分解和 reviewer。三 Pair 配置直接引用 N19 报告及冻结站位。[N20 审阅](../20261120/LIFECYCLE_MRTA_S3_C2_N20_JOINT_TRACKING_REVIEWER_AND_PROBE_CLOSEOUT_REPORT.md) |
| 11-21 L2-A / L2-B | 20261121_s3_l2_a_normal_completion_cpu 为学习链 CPU 正例。A2-R1/attempt_01 的 nearest_reward.jsonl、原图、Authority/retire、独立审阅为 Native 3/4、三笔 +0.9996 的依据。最后一项故障仍具对照价值。[L2-B](../20261121/LIFECYCLE_MRTA_S3_L2_B_A2_R1_CPU_PREFLIGHT_FIXTURE_REPAIR_AND_NATIVE_RETEST_REPORT.md) |
| C3 Native 父子 | R2 U1 的 manifest/latest、完整权重和优化状态是 C3-C-C U2 的父来源。保留两侧 pilot、training、原始复核与 resume_origin。[跨 Actual 续训](../20261121/LIFECYCLE_MRTA_S3_C3_C_C_NATIVE_CHECKPOINT_RESUME_AND_CROSS_ACTUAL_CONTINUATION_REPORT.md) |
| 11-22 P1-A / P1-B | P1-A CPU 保留多 K、恢复、注入导出失败的 fixture。P1-B 保留 preflight、一次性调用、374 槽/12 个行为分段、11 条更新、41 个事件、original probe、独立审阅及 U4/U8。[P1-B](LIFECYCLE_MRTA_S3_EXP_P1_B_HEADLESS_MULTI_UPDATE_NATIVE_PILOT_REPORT.md) |
| 11-09 与 11-15 交接 | 11-09 阶段边界、11-15 S1 的 A/B/C 原始组、W0/W1 模型包与既有 46 项提交范围继续保留。历史 W1 frozen 部署有原始 13.347 GB 单 trace。[11-09](../20261109/MRTA_STAGE_SUMMARY_AND_HANDOFF.md) · [S1](../20261115/CR12_SHARED_HAPPO_ABC_STAGE_CLOSURE_REPORT.md) |

## 三、训练模型与恢复状态

C3-C-B 首次 Native 训练、Stage 初始化故障诊断和 R2 重测分别回答“在哪里失败”和“修复后推进到哪一更新”。L2-B 的 A2 与 A2-R1 也保留各自的失败、修复与原生证据。两对试验均按独立组登记。若历史 reviewer 需要原始字节前缀，后续成功记录无法重建前次失败的回调时序。

发现 11 份 R3-C/Phase B 优化 checkpoint_manifest.json。所有 11 个指针均与小型 manifest 的 generation、SHA-256 匹配，其中 10 代的清单组件路径全部存在。下列四个重点 Native 根合计 **1,505,817,620 B**，全部在 ignored logs。仅检指针、小型 JSON、已有验证收据与文件元数据，本轮没有加载模型或重算张量文件摘要。每代组件、完整路径、manifest SHA、父输入、文件数和大小见[保护登记](protected_artifacts.json)。

| 谱系 | Actual | 更新 / 已消费 D12 | 根目录文件 / B | manifest SHA-256 前缀 |
|---|---|---|---|---|
| 20261121_s3_c3_c_b_r2_stage_boundary | [3, 50] | 1 / 2 | 28 / 397,418,687 | 62b246e97edd6689 |
| 20261121_s3_c3_c_c_native_resume | [2, 4] | 2 / 4 | 29 / 397,412,323 | 92fbcef4724485a7 |
| 20261122_s3_exp_p1_b_10_300_headless_long_pilot | [2, 4] | 4 / 128 | 28 / 355,493,305 | 4c7960fcc3f88eb3 |
| 20261122_s3_exp_p1_b_10_300_headless_long_pilot | [2, 4] | 8 / 256 | 28 / 355,493,305 | 7a935a4b64672463 |

四个根分别为 C3 两组的 attempt_01/checkpoint_1、checkpoint_2，以及 P1-B 的 attempt_01/checkpoints/checkpoint_4、checkpoint_8。各自发布代均为 generation_00000000。10/300 模型共用 10 个独立 Actor、一套集中 Critic；恢复应保留 Adam、ValueNorm、LR、Actor 顺序、RNG、消费计数、schema 及整个 generation/latest 结构。C3 从 M3/N50 U1 恢复到 M2/N4 U2。P1-B 为独立 fresh 谱系，同进程 U4→U8。最新可恢复点 **U8 / 256 D12**，U9–11 虽完成了 Reviewed Update，K12 也有 22 个完整槽，均无新的发布代。11/12 S10、374 槽的 PARTIALLY_VERIFIED 边界及 Native on-policy 正奖励尚未验证的事实应随基线保存。

另外六个路径齐全的发布代为早期 Native 容量 4/8 的 U1/U2（U2 为 strict_boundary）、C3-C-A 10/300 CPU U1 和 P1-A 的三份 CPU U2。三份 CPU U2 的 manifest SHA 完全相同，分别记录不同 fixture 执行与 legacy/new 路径，保留其出处。原生 U4/U8 各为 355,493,305 B，但 manifest 不同。Phase B 历史 U1 目录现仅四文件、5,769 B；原 manifest 中的 3 Actor 权重、3 Adam、Critic 权重/Adam、ValueNorm 共 9 个 .pt 路径缺失。本轮能确认历史真实恢复证据和当前元数据，当前这份目录无法单独恢复。外部可还原副本 UNKNOWN。

另登记 44 个带历史模型文件的目录，包括 results 中的 best_model/models、历史 shared_learning、正式 artifacts/cr12_shared_happo_abc_20261115 的 W0/W1 及仓库示例模型。W0/W1 为 Actor 部署包，保留已有 SHA256SUMS、manifest 和 CPU 加载收据；其他历史权重的完整优化状态合同未确认，均排除回收。

## 四、Git 里程碑就绪度

分支 main，HEAD `893dd77a318cb922add1e620453fca3137e89353`，比本地 origin/main 引用领先 3 个提交。扫描前暂存区为空，19 个 tracked 修改、1 个 tracked 删除，36 个非 ignored 未跟踪文件。只读核对 status、逐文件 diff/numstat、index 路径与 LFS 清单。下表按实际存在的工作树文件计量，删除项不占工作树字节，.git 本体单列。

| Git 口径 | 文件数 | 逻辑 B | 分配 B |
|---|---|---|---|
| ignored | 18,437 | 106,163,454,671 | 106,197,937,824 |
| git_internal | 5,522 | 549,266,132 | 556,887,832 |
| tracked | 3,189 | 181,214,076 | 187,273,392 |
| untracked_nonignored | 36 | 450,155 | 518,224 |

git-lfs 3.5.1 在当前树列出 28 个 LFS 路径。.gitattributes 已对 .pt、部分 USD/网格和媒体设置 LFS；已完整忽略的 logs/scan_assignment 没有因此进入 LFS。Git 对象库有 5,444 个 loose objects、2 个 pack、55,821 个 packed objects。remote LFS 存续和异介质备份均 UNKNOWN。

**建议提交范围**　[逐文件候选](milestone_commit_scope.csv)覆盖盘点前的 56 个变化路径。另列已在 HEAD 的直接依赖、本机 ignored 输入和历史模型以说明新 checkout 的边界。此次审计生成的文档与清单在这些数字之外，可另批审阅。应先挑选源码与测试，再补共享文件中的配套改动，最后纳入相应报告与导航。

| 类别 | 候选内容与边界 |
|---|---|
| A　生产源码 | 未跟踪的 run_cr12_native_bounded_training.py、_cr12_native_bounded_training.py、_cr12_bounded_continuous_training.py、_cr12_bounded_training_config.py、_cr12_training_journal.py 是可运行基线的核心缺口。现有 bounded representation/models、场景/实例还原及部分共享训练接口也有未提交修改。原 Codec、Collector、Returns、R3-B/C 等已有实现已在 HEAD。 |
| B　直接测试 | 7 个新增 CPU 测试覆盖 continuous/native Host、10/300、Stage、正常奖励、nearest 以及 Journal；另有 2 个已跟踪的 Layout-B/Camera fixture 适配。 |
| C　技术输入 | 6 个未跟踪 JSON：pilot、统一容量、C3 resume、P1-B fresh、三 Pair 及 nearest 观测。三 Pair 对应 3/150 个技术配对，47 个任务没有在该输入中获准领取，147 个缺失配对无物理可行性结论。N50 正式输入另行准备。 |
| D　正式记录 | 17 份未跟踪阶段报告及两份 tracked 导航。保留从失败首错到修复、恢复及 P0/P1 审阅的历史。 |
| E　共享及归属待审 | Bridge 同时承载 bounded 初态及 nearest Ledger；Runtime 同时接入 open/park、Stage 与 L2。run_cr12_carrier_transfer 改 outer generator、headless viewport 与 Stage 观测。Camera 改 Layout-B 工件判定；_cr12_nearest_reward.py 是第六个未跟踪生产模块，应与其可选调用分支配套。 |
| F　其他历史变更 | test_cr12_demo_fd_diagnostic.py 的 source receipt/FD 校验与本次训练主线分开审阅。 |
| G　Git 外证据 | 四个重点 Native 模型根、实验 raw、repro、图像及日志独立备份；已有 artifacts 下 tracked/LFS 资产保留原策略。 |

共享文件还有具体的训练依赖：handoff 在 bounded_parked 时校验并交还已释放的业务边界；run_cr12_carrier_poisson_reference 的 retain_app 支持终态 Episode 更换；scene/fixture/profile 传递 Layout-B 工件与可行性来源。上述改动影响原调用方，建议逐 hunk 合审。Native supervisor 使用已有 WindowsJob、build_child_environment 与受管预算；当前 dirty 列表中没有独立 CR12 controller 生产文件或该 supervisor 的改动。

工作树删除了 11-18 D3D12 constructor 报告的“ - 副本.md”。HEAD 的副本与原名正文 blob 都是 `2db46a85dcdb6cf64a8c3c0ec152a4ba52e8e3e5`，原名仍在。可确认此前正文相同，删除意图仍须用户判断。旧 collection/update/mobile_base_scan supervisor 还通过 OLD_PATH 加载 ignored 的 10-09 repro/supervise_cr12_policy_evaluation.py；C3 resume 配置直接指向 ignored 的 R2 checkpoint。P1-B 149 项本地冻结摘要也应随证据备份。纯 Git checkout 无法给出这些历史输入、权重及原始训练结果。

## 五、候选、重复与回收方案

全树默认处理：源码、正式配置、场景输入、文档、模型及关键实验原始链 PROTECT；其他 tracked 工程材料和 .git 原位 KEEP。results、outputs、其他模型或历史实验未明确用途的文件 REVIEW_REQUIRED。运行组中 25 组 PROTECT、135 组 KEEP、30 组 REVIEW_REQUIRED。对少数非保护组提出的局部可归档文件在[清理候选](cleanup_candidates.csv)单列；整组 hold 行不计空间。A 的选择器限定 ignored、已有对应源文件的 Python 缓存及 pytest 缓存，不含实验目录内的脚本或测试结果。

**重复与派生。** 对少量疑似重复报告做了定向检查；当前 AgentRead 同名归一化且同长的小型 Markdown 中未查到字节相同的副本；已删除的旧报告副本另由 Git blob 对账。对 11-14 两组同名等长的小图做定向 SHA-256，3 对 RGBA PNG 各自匹配（33,249、28,667、27,783 B），它们各属于原 attempt 的 request/receipt，保留两侧路径。10-09 raw/review 视频和 11-14 viewport/display/1× 视频有采样与时基差异，文件名相似或同时保留帧不能证明内容冗余。N19 原 trace 与 N20 诊断投影、中间 CSV 和 review JSON 也分别承担原始证据与归约角色。未实际压缩，JSONL 压缩比、媒体再编码空间及最终档案体积 UNKNOWN。

| 备选层级 | 本层新增文件 / 逻辑 B | 含前级文件数 | 累计逻辑上界 B | 本机现有分配上界 B |
|---|---|---|---|---|
| A | 645 / 6,722,077 | 645 | 6,722,077 | 7,895,360 |
| B | 19 / 4,344,640,950 | 664 | 4,351,363,027 | 4,352,575,808 |
| C | 3 / 11,005,248,402 | 667 | 15,356,611,429 | 15,357,831,488 |

**A · 保守。** scripts 的 106 个 .pyc、source 的 534 个 .pyc、5 个 pytest 缓存文件。逻辑 6.72 MB、当前分配 7.90 MB；缓存可由现有源码和测试工具重建，pytest 历史选择信息会消失。恢复与论文原始路径不受影响。空间收益很小。

**B · 适度冷归档。** 比 A 多 19 个文件，7 份旧 raw、12 个展示/观测视频。最大的两份来自 10-30 m2_handoff_recovery（1.879 GB）和 10-28 two_task_recovery（1.072 GB）。完整保留收据、摘要、报告和原文件独立备份，失败或不完整评审的原 trace 同样需要保真。只有完整副本在另一卷或另一介质且可按原路径还原，才可能从项目所在卷取得约 4.35 GB 的累计收益。模型恢复游标没有变化；在归档挂回前，历史链接和需要全量 raw 的 reviewer 会受影响。

**C · 高风险收缩。** 比 B 多 3 个历史 trace，位于 11-11 gui_f7e5ac4e、11-13 gui_e39f2a8f 和 11-19 N18。已按同 attempt 核对独立结果的 verified 与 complete 均为 true；这是当次复核合同的结论。三份现有全量 trace 合计 11,005,248,402 B。原 reviewer 可绑定完整前缀，切窗后的本地副本无法直接重放完整合同。须先验证完整异介质档案、明确论文/历史审阅需要的窗口及收据、验证可还原，并由用户逐路径决定。累计 15.36 GB 为未扣除保留窗口的上界，窗口大小和实际可释放量 UNKNOWN。N19/N20、11-14 4/4、A2-R1、C3、P1-B 的关键链均排除。未同时满足 verified 与 complete 的其他 trace 保留在 hold 行。

层 A、B、C 的增量路径互斥。累计行不可再相加。B/C 的异介质容量、可还原备份和全部下游依赖尚未核实，因此其增量计入**确定可回收容量为 0 B**。回收数字描述未来从工作卷移出后的空间，本轮实际释放 **0 B**。

## 六、用户决策与停止边界

1. 先决定独立备份目的地，以及四个 Native 发布根、C3 恢复来源、P1-B 原始日志、AgentRead 和未跟踪源码的备份范围。建议以原路径清单、manifest 校验和小规模试还原确认可用性。Phase B 的缺失 .pt 另查历史保管介质。

2. 用户审阅共享文件、L2 nearest 子链、FD 测试与旧报告删除，再手动分批提交训练基线。提交与 LFS 远端状态不能替代 ignored 日志的备份。

3. 若仅整理缓存，A 的收益约 7.90 MB。若需要 GB 级收益，先审 B 的精确文件列表与原路径恢复方式。C 等待对全量 trace 的用途和备份作出明确决定。

本次只写本报告、五份小型清单及两份导航。没有删除、移动、重命名、压缩、修改 ignore、暂存、提交、推送、Git GC 或历史改写；Isaac App、训练和 Checkpoint 张量加载均为 0。审计至此停止，等待用户与 GPT 独立审阅。
