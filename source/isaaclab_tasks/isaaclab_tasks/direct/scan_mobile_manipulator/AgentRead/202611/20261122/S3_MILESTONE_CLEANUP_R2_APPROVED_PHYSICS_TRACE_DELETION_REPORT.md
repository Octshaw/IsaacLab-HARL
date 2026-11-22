# S3-MILESTONE-CLEANUP-R2 · Approved Physics Trace Deletion and Storage Reclamation

2026-11-22 · **全部完成。** 用户批准的 6 份历史 Physics Trace 均已从本机工程删除，逻辑大小合计 **18,162,627,336 B（18.163 GB）**。删除前 6/6 核查通过；删除后 6/6 路径不存在、各自父目录均存在。错误 0，非白名单删除 0。

## 授权范围与执行

项目根目录为 E:/Project/IsaacLab_HARL。以用户逐项批准的精确路径和字节数为白名单，与 R1 候选及保护清单交叉核对。全部目标均为 READY_FOR_USER_DECISION，均未列入保护清单。保留原始 R1 候选、引用分析及先前报告，供查明审批时的数据状态。[R1 决策报告](S3_MILESTONE_PHYSICS_TRACE_REDUCTION_DECISION_REPORT.md) · [R1 候选清单](physics_trace_deletion_candidates.csv) · [引用影响清单](physics_trace_reference_impact.csv)

核查时未发现 Python、Kit、Isaac 或 SimulationApp 实验进程。对每个文件检查真实绝对路径、父链及文件属性、普通文件类型、R1 保存的最后写入时间及逐字节长度。先以 Win32 OPEN_EXISTING、OPEN_REPARSE_POINT、共享模式 0 获取全部六个句柄；在六项都通过后，按原顺序在同一已核对句柄上复核文件 ID、路径和元数据，设置普通文件删除标记并关闭句柄。每项成功后立即记录并复查路径。全过程没有读取 Physics 正文或重新计算大型文件哈希。[逐项绝对路径、身份及结果](physics_trace_deletion_execution.json)

## 已执行的精确文件清单

路径均相对于工程根。删除时刻为 2026-11-22 北京时间（UTC+08:00）；每行结果均为 DELETED。

| 序号 | 精确相对路径 | 逻辑 B | NTFS 分配 B | 删除时刻 |
|---:|---|---:|---:|---|
| 1 | logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e/attempt_01/probe_trace.jsonl | 4,184,264,758 | 4,184,268,800 | 14:45:28.392 |
| 2 | logs/scan_assignment/20261028_cr12_two_task_recovery/attempt_01/probe_trace.jsonl | 1,072,048,421 | 1,072,050,176 | 14:45:28.396 |
| 3 | logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_49671d6a/attempt_01/probe_trace.jsonl | 2,164,280,755 | 2,164,281,344 | 14:45:28.400 |
| 4 | logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_b9a07034/attempt_01/probe_trace.jsonl | 2,161,673,179 | 2,161,676,288 | 14:45:28.405 |
| 5 | logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_e39f2a8f/attempt_01/probe_trace.jsonl | 6,701,606,231 | 6,701,608,960 | 14:45:28.412 |
| 6 | logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/probe_trace.jsonl | 1,878,753,992 | 1,878,757,376 | 14:45:28.415 |

## 空间核算

| 指标 | 字节 |
|---|---:|
| 六个目标删除前逻辑总量 | 18,162,627,336 |
| 六个目标删除前 NTFS 分配总量 | 18,162,642,944 |
| E: 可用空间，删除前 | 55,072,378,880 |
| E: 可用空间，删除后 | 73,235,009,536 |
| 可用空间实测净增 | **18,162,630,656** |
| 上轮盘点逻辑基准 | 106,894,385,034 |
| 据基准推算的剩余逻辑大小 | **88,731,757,698** |

卷采样分别为 2026-11-22T14:45:28.385+08:00、2026-11-22T14:45:28.416+08:00。可用空间实测净增较文件逻辑大小多 3,320 B，较原 NTFS 分配总量少 12,288 B；卷级分配、记录写入和同期其他活动均可能影响净值。**88.732 GB 为按原盘点减去本次逻辑字节的估算**，未重新测量整个工程。[原盘点](S3_MILESTONE_REPOSITORY_INVENTORY_AND_STORAGE_CLEANUP_AUDIT_REPORT.md)

## 经批准停止本地保留的历史细节

以下序号对应上表。完整逐 Physics 回放、按原字节偏移消费 full-trace reviewer、以新公式重算全程控制误差以及从原回调流水还原时序的能力随各自原文件一并失去。保留的历史报告与收据继续记录当时实际发生的成功、失败与限制。

1. 11-11 GUI 灯光与 nearest 观察。保留 4/4 任务、4 笔交付、ACK、原图和既有独立复核。无法从此次原始回调重新对齐每个动作与画面。
2. 10-28 双任务工程恢复。保留两笔完成、两张原图、初始自动复核失败以及修订后的缓存复核结果。无法从原字节重新建立缓存，或独立重放第 138、266 块交付。
3. 11-13 中央相机光学修复短测。保留 r1/t2 的 PNG、metadata、业务收据和预定停止的原结论。无法从本次全流重新对齐最后的 outer epoch 与停止顺序。
4. 11-13 中央相机安装初测。保留 metadata 类型错误、有效失败前缀的既有复核及修复记录，本次 Complete 为 0。无法按原偏移重查 source 3578 前后的逐步反馈。
5. 11-13 根 twist FD v2 展示。保留 4/4 任务、原图与分阶段 FD 统计。无法采用新公式对全部相邻姿态重新计算线/角误差，或独立重算全程偏离次数。
6. 10-30 双机 D12 主线程握手恢复。仅删除成功的 attempt_02 流水。保留 266 个 D12、4/4、ACK 和原独立复核结果。无法按原字节重审第 30/31 块或全部 3,194 个边界的线程时序。

删除后，对这六行 R1 所列的保留证据做了定向存在性核对，按行去重计 93/93 个路径仍在。此检查未重新验证内容或重跑 reviewer。未来整工程备份将按届时目录状态收录。

## 保护范围与停止点

本次文件删除操作仅作用于上表六个已验证的句柄。C3-C-B-R2 U1、C3-C-C U2、P1-B U4/U8、P1-B 374 槽与 Camera/Handoff 首错流水、11-14 4/4、L2-B 正奖励、N19/N20、10-09 Release/Reassign、11-05 H2 及其他未批准的原始数据均保持原位。没有改动模型、优化器、PNG、已有独立复核、历史报告、生产源码、配置和任务输入。

未执行第二批清理、Git 写操作、训练、Isaac App、替代流水生成或全工程扫描。本轮写入本执行报告、机器记录及两份导航更新，至此停止，等待 GPT 独立 Review 与下一批决策。
