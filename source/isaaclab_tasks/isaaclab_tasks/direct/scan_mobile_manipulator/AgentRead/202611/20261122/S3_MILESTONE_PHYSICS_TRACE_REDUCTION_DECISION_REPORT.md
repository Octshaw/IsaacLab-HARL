# S3-MILESTONE-CLEANUP-R1 · Physics Trace Reduction Decision and Exact Deletion Plan

2026-11-22 · **待用户按文件决定。实际删除 0 B。**

首批 15 个运行组共有 **17 个现存 raw 文件、43,787,844,193 B**。其中 **6 个文件、18,162,627,336 B** 已有足够结果和保留收据，可交用户选择。本次积极情景的预期工程体积为 **88.732 GB**；首批可决策部分不足 30 GB。其他 11 个文件用于尚在比较的控制、交接、封存或 reviewer 问题，或缺乏足以解释其用途的文档。

| 第一批判断 | 文件数 | 精确字节 | 十进制 GB |
|---|---|---|---|
| READY_FOR_USER_DECISION | 6 | 18,162,627,336 | 18.163 |
| KEEP_RAW | 8 | 15,999,323,919 | 15.999 |
| REVIEW_REQUIRED | 3 | 9,625,892,938 | 9.626 |

## 基准与核查方法

以[上阶段盘点](S3_MILESTONE_REPOSITORY_INVENTORY_AND_STORAGE_CLEANUP_AUDIT_REPORT.md)及其五份既有清单为起点。根目录逻辑大小 **106,894,385,034 B**，logs/scan_assignment 105.451 GB，Physics raw 100.106 GB，共 190 个运行组。仅从原运行组清单选择 group_disposition≠PROTECT 且 physics_raw≥1,000,000,000 B，再按上一轮相同 raw 文件名口径到指定组内定位。十进制 1 GB=10⁹ B。各组实查文件大小之和逐组等于原清单。未重新遍历项目或全日志树，未读取任一 Physics raw 正文，未对大文件重新计算哈希。

定向读取相关阶段报告、已有 review、任务/退出收据和小型状态记录。对于首批 15 份具有原 reviewer 前缀绑定的文件，已核对相同 attempt、相同相对文件名及原 byte_end 落在当前大小之内。CSV 保留原记录中的 prefix SHA，未把此次元数据比对写成重新验证原字节。其余两份分别用 CPU 合成生产者或旧缓存审阅合同定位。正式报告链接影响限定在 AgentRead 的本地 Markdown 文档；一次性脚本、外部笔记、命令行书签或间接读者可能另有依赖。

## 逐组与逐文件判断

下表 T/F 为历史独立审阅的 verified/complete；它与是否拿到某个任务的真实收据分开。首批没有现役 HAPPO 恢复模型作为清理对象。N7、N16 保留了未更新的学习采样前缀；正常任务完成后的下一次领取不能算作故障 Release/Reassign。每个文件的任务 ID、ACK、冻结配置、命令、原图、收据、review 和未决问题均列在[精确候选清单](physics_trace_deletion_candidates.csv)。

| 运行组及流 | GB | 审阅与业务事实 | 建议及理由 |
|---|---|---|---|
| 20261113_cr12_fixed5s_handoff_gui_e39f2a8f / attempt_01 | 6.702 | True/True。4/4、4 次交付及双退役、ACK1；单遍数值复算 21,050 次比较，线/角偏离 4,687/1,034。 [报告](../20261113/CR12_DEMO_ROOT_TWIST_FD_DIAGNOSTIC_V2_IMPLEMENTATION_AND_RUNTIME_REPORT.md) | READY_FOR_USER_DECISION。分任务 FD 统计、首次与最大值、图像和视频足以保留本次展示与计数；积极情景接受放弃用其他公式重算整条轨迹。 |
| 20261105_cr12_handoff_closeout_recovery / attempt_01 | 4.161 | True/False。3/4，3 笔交付，ACK0；c6683 的 1 秒等待超时，独立已发生前缀通过。 [报告](../20261105/CR12_ACTIVE_SCOPE_AND_FAILURE_CLOSEOUT_IMPLEMENTATION_AND_RUNTIME_REPORT.md) | KEEP_RAW。保留 callback、owner release、deadline 的原始相对顺序。现有投影不够回答新时序问题。 |
| 20261111_cr12_fixed5s_handoff_gui_f7e5ac4e / attempt_01 | 4.184 | True/True。4/4、4 笔交付、ACK1，独立复核和资源收尾通过。 [报告](../20261112/CR12_GUI_LIGHTING_STOP_AND_NEAREST_OBSERVATION_REPORT.md) | READY_FOR_USER_DECISION。正式报告、四张真实图、任务收据、媒体和既有复核完整；当前正式 11-14 对照另有保护原件。 |
| 20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking / attempt_01 | 4.073 | True/False。0 Complete；Physics4018 再现 0.035 rad 累积误差拒绝；单遍前缀通过。 [报告](../20261120/LIFECYCLE_MRTA_S3_C2_N21_JOINT_TARGET_READBACK_AND_NATIVE_DYNAMICS_OBSERVATION_REPORT.md) | KEEP_RAW。末次已提交目标与候选需回到原 journal；保留全量作为 N19/N20 之外的独立诊断输入。 |
| 20261112_cr12_fixed5s_handoff_gui_d337ac24 / attempt_01 | 3.765 | False/False；归属修正后 True/False。2/4；线 FD 越线 208 次，source6052 改由角 FD 停止。首次独立复核 F/F，修正任务归属后 T/F。 [报告](../20261112/CR12_DEMO_ROOT_LINEAR_FD_DIAGNOSTIC_IMPLEMENTATION_AND_RUNTIME_REPORT.md) | REVIEW_REQUIRED。数字、两图和修订前后结果都在；尚需判断后续是否还要在同一旧输入重做角 FD 及任务归属对照。 |
| 20261112_cr12_fixed5s_handoff_gui_87f7ddd8 / attempt_01 | 3.601 | False/False。2/4；跨过旧 IK 拒绝，r1/t3 在 48.625 s 的速度一致性检查停止，ACK0。 [报告](../20261112/CR12_DEMO_IK_NECESSITY_REVIEW_AND_RUNTIME_REPORT.md) | REVIEW_REQUIRED。是否保留旧判据的完整反事实比较尚不明确；两个任务交付不能补齐退出序列。 |
| 20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests / attempt_01 | 2.380 | True/False。0/3，201 D12/Reward/Collector，0 次更新；Physics2416 被活动任务剩余 2.86 s 限制等待。 [报告](../20261119/LIFECYCLE_MRTA_S3_C2_N16_CONTROLLED_FIRST_REQUESTS_NATIVE_RETEST_REPORT.md) | KEEP_RAW。保留两端回调、主线程和原业务工作量，使后续可以重新对齐。 |
| 20261112_cr12_fixed5s_handoff_gui_0e9980c3 / attempt_01 | 2.260 | False/False。三条 Authority receipt 和三张原图，ACK0。记录有 keyboard-interrupt 请求；首错为 legacy 回调跨 Physics identity。 正式归属待定 | REVIEW_REQUIRED。能确认三笔业务收据，但原运行目的与剩余故障分析用途不明。 |
| 20261113_cr12_fixed5s_handoff_gui_519d5db0 / attempt_01 | 2.163 | False/False。r1/t2 获 fresh 图、Complete、交付及双退役，达预定观察停止条件；业务复核通过、整体 F/F。 [报告](../20261113/CR12_CENTRAL_CAMERA_CAPTURE_METADATA_FIX_NATIVE_RECHECK_REPORT.md) | KEEP_RAW。留下这一份已定位边界的原始反例，支持停止链重算；与下一条 optics 短测的图像结论分开。 |
| 20261113_cr12_fixed5s_handoff_gui_49671d6a / attempt_01 | 2.164 | False/False。r1/t2 获 1 次完整业务采集；保留修复后 fresh PNG 和投影结论。按预定条件停止，整体 F/F、业务通过。 [报告](../20261113/CR12_DEMO_CAMERA_OPTICS_COMPATIBILITY_FIX_REPORT.md) | READY_FOR_USER_DECISION。光学判定依赖保存图像、元数据和投影分析；接受失去本次专属退出时序，不能用另一场运行代替本次全流证明。 |
| 20261113_cr12_fixed5s_handoff_gui_b9a07034 / attempt_01 | 2.162 | True/False。0 Complete；source3578 的 numpy.float64 metadata 无法进入 custody，未生成交付图。独立复核确认失败前缀。 [报告](../20261113/CR12_CENTRAL_CAMERA_MOUNT_INTEGRATION_AND_CAPTURE_CHECK_REPORT.md) | READY_FOR_USER_DECISION。安装证据、绑定源码/修复记录和失败报告可独立保留；后续正常保存已有另一真实实验验证。 |
| 20261104_cr12_shared_speed_margin / attempt_01 | 1.905 | False/False。3/4；c3261 handoff 超时。原独立复核因 Wrong raw prefix sequence 中断。 [报告](../20261104/CR12_SHARED_TASK_SPEED_MARGIN_IMPLEMENTATION_AND_RUNTIME_REPORT.md) | KEEP_RAW。保存原字节才能重做封存/序号法证；摘要已知最后可靠位置，无法代替失败尾部。 |
| 20261030_cr12_m2_handoff_recovery / attempt_01 | 0.002 | False/False。App 1 首次 dispatch 失败，0 Complete、ACK0；原 guard 拒绝退出。 [报告](../../202610/20261030/CR12_M2_D12_MAIN_THREAD_HANDOFF_RECOVERY_AND_RUNTIME_REPORT.md) | KEEP_RAW。仅 2.38 MB，是首错最直接的对照；不能把 App 2 的 true/true 赋给它。 |
| 20261030_cr12_m2_handoff_recovery / attempt_02 | 1.879 | True/True。App 2 完成 266 个 D12、4/4、ACK1；独立 T/T。与 App 1 分开起算。 [报告](../../202610/20261030/CR12_M2_D12_MAIN_THREAD_HANDOFF_RECOVERY_AND_RUNTIME_REPORT.md) | READY_FOR_USER_DECISION。完整报告、四图和签发结果保留。积极情景才放弃原第 30/31 块、线程交接与 3,194 个边界的重新核验。 |
| 20261030_cr12_m2_handoff_recovery / repro/synthetic_producer14 | 0.008 | CPU prefix PASS；Native N/A。CPU 独立审阅 PASS；无 App 或原生任务完成 [报告](../../202610/20261030/CR12_M2_D12_MAIN_THREAD_HANDOFF_RECOVERY_AND_RUNTIME_REPORT.md) | KEEP_RAW。7.72 MB 合成回归输入；不属于本轮拟减的重型 Native 流水。 |
| 20261118_cr12_fixed5s_handoff_s3_c2_n7_layout_b / attempt_01 | 1.309 | False/False。0/3，116 D12/Reward/Collector；Physics1397 r1/t1 定位 DIVERGENCE，整体复核 F/F。 [报告](../20261119/LIFECYCLE_MRTA_S3_C2_N7_LAYOUT_B_FIRST_REQUEST_NATIVE_RETEST_REPORT.md) | KEEP_RAW。当前仍要整理 N50 Pair/Station，保留精确控制输入与端点反馈，避免把技术输入缺口误判为物理不可行。 |
| 20261028_cr12_two_task_recovery / attempt_01 | 1.072 | 原自动审阅未通过；最终缓存审阅通过（报告口径）。2/2；第 138、266 块各产生 C，ACK1。离线接线修复后的缓存审阅通过；原 supervisor exit1。 [报告](../../202610/20261028/CR12_TWO_TASK_ENGINEERING_RECOVERY_AND_RUNTIME_REPORT.md) | READY_FOR_USER_DECISION。两份原图与业务收据、两代缓存结果和版本记录覆盖报告结论；清理将失去从原字节重新建立缓存的能力。 |

11-12 的 d337ac24 必须区分两份独立记录。原 m2_independent_review.json 为 false/false，修正任务归属后的 postprocess_review_v2 为 true/false，终态仍未发生。0e9980c3 的三份任务与图像记录可定位，但没有查到明确连接该 run group 的正式阶段报告。它还记录了键盘中断请求，原观察摘要的 operator_was_primary=false，不能把它归为正常主动停止。10-30 的两次 Native 和 repro/synthetic_producer14 是三个不同输入；合成前缀的 PASS 只属于 CPU。10-28 的最终缓存审阅通过也不改变原 supervisor exit1。

## 可供审批的三个情景

以下是互斥的增量文件集合，用户可以选单个路径，也可以选某一级的累计集合。预计体积均用原盘点的精确逻辑字节做减法，未计盘点后产生的小报告；实际卷剩余空间变化留到执行后测量。

| 情景 | 本级新增文件 / B | 累计文件 | 累计拟减 B | 预计剩余 |
|---|---|---|---|---|
| 保守 | 2 / 5,256,313,179 | 2 | 5,256,313,179 | 101,638,071,855 B（101.638 GB） |
| 中等 | 2 / 4,325,953,934 | 4 | 9,582,267,113 | 97,312,117,921 B（97.312 GB） |
| 积极 | 2 / 8,580,360,223 | 6 | 18,162,627,336 | 88,731,757,698 B（88.732 GB） |

在三个非空情景间，预计可减少 **5.256–18.163 GB**，工程约 **88.732–101.638 GB**。不执行则保留原基准约 106.894 GB。离 30 GB 仍差约 11.837 GB，没有为补齐容量而把未决文件纳入。保守层集中在完整可核的 GUI/双任务结果；中等层接受两个已收口 Camera 子问题的本次专属回放损失，并保留 519d5db0 的同类停止问题原件；积极层另外放弃两场完整成功实验的逐 Physics 数值/线程复算。

### 下一阶段可明确批准的路径

以下路径均相对于 E:/Project/IsaacLab_HARL。只列计入回收情景的六个文件；CSV 的其余十一行用于说明排除原因。不得把清单目录、整个 attempt 或同名的其他 raw 一并处理。

| 增量层 | 精确相对路径 | B |
|---|---|---|
| A1 | logs/scan_assignment/20261028_cr12_two_task_recovery/attempt_01/probe_trace.jsonl | 1,072,048,421 |
| A1 | logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e/attempt_01/probe_trace.jsonl | 4,184,264,758 |
| A2 | logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_49671d6a/attempt_01/probe_trace.jsonl | 2,164,280,755 |
| A2 | logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_b9a07034/attempt_01/probe_trace.jsonl | 2,161,673,179 |
| A3 | logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/probe_trace.jsonl | 1,878,753,992 |
| A3 | logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_e39f2a8f/attempt_01/probe_trace.jsonl | 6,701,606,231 |

## 历史报告、收据与回放损失

保留的任务 CSV、Authority receipt ID、原始 PNG/metadata、既有独立审阅与失败结果，可以对照当时已记录的业务事实。删除对应 raw 后，保存的 SHA、journal_sequence 和 byte offset 仍可说明当时绑定的输入，却不能再打开该字节区间、运行依赖它的 full-trace reviewer、重算任意新指标或进行全程逐 Physics 回放。冻结命令和配置描述如何再做同类实验，不能重建原随机行为、调度时序或帧到达。此后再压缩整个精简工程也不会把已删的内容收入备份。

针对两批文件，逐个关联实际报告并解析直接 Markdown 文件目标。**6 个可决策文件均未发现会随删除失效的 AgentRead 直接 raw 超链接**，但原文中的路径、A/R/G 别名、review 里的前缀身份及执行脚本仍可能失去可读对象。查到的直接链接是 N16 正式报告指向其 attempt_01/probe_trace.jsonl，已列 KEEP_RAW。0e9980c3 在影响清单单列为未定位。没有修改既有报告。后续若批准删除，应在新执行记录中列明哪些原始细节是有意停止保留的。[逐文件引用影响](physics_trace_reference_impact.csv)

## 第二批，仅预备分析

下列 4 个保护组共有 **8 个文件、28,736,155,850 B**，不参与任何情景。固定 W5 组含 1 个 Native trace 与 4 个 CPU 前缀，已分别按真实路径登记，未将后者当作额外 Native attempt。

| 保护组 | 文件 / B | 现存证据能说明什么 | 保留用途及未来决策 |
|---|---|---|---|
| 20261115_cr12_fixed5s_handoff_frozen_w1_01 | 1 / 13,346,666,474 | 3/4，1,715 D12，t3 长期 NO_CLAIM、Horizon 截断，关闭被强制终止；零更新。 S1/S2 已保留 W1、决策/有效样本、概率归约及独立前缀结论。 | 全量可把选择、实际物理响应和被强制关闭的尾部重新对齐；如以后只保留策略统计才值得单独讨论。 |
| 20261115_cr12_fixed5s_handoff_forced_continue_happo_01 | 1 / 6,710,166,798 | 4/4、878 个有效 Collector 槽、单次 Reviewed S10；W0/W1 为历史 Actor 快照。 原 Collector、事务、快照 manifest/CPU 加载和评审记录保存。 | 删除会失去早期真实训练从原物理输入到决策/更新的全链重算；不建议与展示数据合并处置。 |
| 20261114_cr12_fixed5s_handoff_gui_4729b331 | 1 / 4,485,451,755 | 3/4，r0/t0 在运输途中停止；独立 T/F。另一次 cc0f42eb 才是受保护的 4/4。 三笔完成、三张原图、近 1× 展示、故障与关闭摘要。 | 无完整 trace 后不能复核 t0 的运输/锚点边界；若未来只关注展示，本组可独立审批。 |
| 20261105_cr12_fixed5s_handoff | 5 / 4,193,870,823 | Native 4/4，固定五秒预算与逐 outer 选择；另有四个 CPU 前缀。 旧正式报告、6686 笔预算的统计、业务回执和各自测试证据。 | P0/P1-B 的 W5/活动范围仍需历史比较。失去 Native 全流将不能重算逐 outer 的 wait/release，失去 CPU 前缀将不能原样重做该输入的审阅。 |

最大的两份保护流水分别是 13.347 GB 的 frozen W1 与 6.710 GB 的 forced-continue Shared HAPPO B。前者解释部署与 t3 的 NO_CLAIM，后者绑定 878 槽和一次真实更新。11-14 的 4729b331 是 3/4 展示；作为 P0 成功对照的 cc0f42eb 是另一组真实 4/4。它与 11-21 A2-R1 的 nearest 正奖励、P1-B 的 374 D12 和仍待分析的 Camera/Handoff 失败源均继续保护。

## 保护边界与停止点

[精确保护清单](physics_trace_protected_list.csv)列出首批需保留或暂缓的 raw、第二批全部 raw，以及用户明示保护链中的原始文件或关键收据。无同名 Physics raw 的阶段按实际材料登记，包括 10-09 固定双机交接、11-05 H2 六组 CPU 事件、N20 控制归约。其他 PROTECT 组沿用原盘点，未扩展为新的清理评估。

C3-C-B-R2 U1、C3-C-C 跨 Actual U2、P1-B U4/U8 的完整发布目录、最新指针与优化状态都排除在本清单之外。P1-B 的最后恢复点仍为 U8 / 256 D12。所有代码、正式报告、测试、工件和 M3/N50 输入原位保留；Phase B 历史已批准清理的旧张量不追找或重建。

本轮只写本报告、三份决策 CSV 和导航。实际删除 **0 B**，未移动、压缩、生成替代流水、修改历史报告、启动 Isaac、运行训练、加载 Checkpoint 或执行 Git 写操作。下一轮仅按用户明确批准的精确路径执行；所有清理结束后再处理 Git 里程碑和整工程压缩备份。
