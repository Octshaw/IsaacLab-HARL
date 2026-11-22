# S3-MILESTONE-CLEANUP-R4 · Approved Second-Batch Physics Trace Deletion

2026-11-22 · **APPROVED_DELETION_COMPLETE**。四份授权原始流水均已删除，逻辑大小减少 **25,198,231,199 B（25.198 GB）**。统一 Preflight 4/4 通过，删除后四个目标路径均已不存在，四个父目录均存在；错误 0，白名单外删除 0。

## 执行对象与文件身份

用户批准前两份 FD 诊断原件，并对 Frozen W1 和早期 3/4 GUI 各自的一份 raw 明确解除保护。下表顺序为实际执行顺序。时刻采用北京时间 UTC+08:00。全部原始 File ID、卷序列号、NTFS 分配字节和各项检查均可由机器记录定位。[执行 JSON](physics_trace_cleanup_r4_execution.json) · [R3 批准对象与审阅依据](S3_MILESTONE_CLEANUP_R3_SECOND_BATCH_PHYSICS_TRACE_REDUCTION_REVIEW_REPORT.md)

| 精确相对路径 | 逻辑 B | NTFS 分配 B | 删除时刻 |
|---|---:|---:|---|
| `logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_d337ac24/attempt_01/probe_trace.jsonl` | 3,765,124,590 | 3,765,125,120 | 15:15:31.827 |
| `logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_87f7ddd8/attempt_01/probe_trace.jsonl` | 3,600,988,380 | 3,600,990,208 | 15:15:31.831 |
| `logs/scan_assignment/20261115_cr12_fixed5s_handoff_frozen_w1_01/attempt_01/probe_trace.jsonl` | 13,346,666,474 | 13,346,668,544 | 15:15:31.843 |
| `logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01/probe_trace.jsonl` | 4,485,451,755 | 4,485,451,776 | 15:15:31.848 |

四个路径与 R3 文件级清单、大小、处理建议及原 reviewer 记录中的 attempt、序列区间、前缀终点和已存摘要逐项一致。R3 未登记 NTFS File ID 或最后写入时刻。本轮采集的文件 ID 在独占打开及处分前均相符，前两项另与 R1 登记的最后写入时间一致。未读取 Physics 正文或重算原文件哈希。

先逐层检查项目根至目标的路径、普通文件类型和 reparse 属性，再用 Win32 OPEN_EXISTING、OPEN_REPARSE_POINT、共享模式 0 同时持有四个排他句柄。全部四项通过最终路径、身份和元数据复核后，才在相同句柄设置删除标记并关闭。每次关闭后立即检查路径消失与父目录存在，并将结果刷新至执行 JSON。四项均一次完成。

## 空间核算

| 指标 | 字节 |
|---|---:|
| E: 可用空间，删除前 | 73,234,522,112 |
| E: 可用空间，删除后 | 98,432,757,760 |
| E: 可用空间实测净增 | 25,198,235,648 |
| R4 逻辑减少 | 25,198,231,199 |
| R4 原 NTFS 分配总量 | 25,198,235,648 |
| 最初全仓盘点 | 106,894,385,034 |
| R2 逻辑减少 | 18,162,627,336 |
| R2 后逻辑估算基准 | 88,731,757,698 |
| R2 + R4 累计逻辑减少（10 份） | 43,360,858,535 |
| R4 后剩余工程逻辑估算 | 63,533,526,499 |

卷级采样从 2026-11-22T15:15:31.824+08:00 到 2026-11-22T15:15:31.849+08:00。实测净增与原 NTFS 分配总量相同，较逻辑减少多 4,449 B。R2 当时独立观测的卷净增为 18,162,630,656 B。两轮累计逻辑减少 **43.361 GB**。剩余 **63.534 GB** 由原盘点减去两轮实际删除的逻辑大小推算，本轮未遍历全仓重新测量。[R2 执行报告](S3_MILESTONE_CLEANUP_R2_APPROVED_PHYSICS_TRACE_DELETION_REPORT.md)

## 保留证据及回放能力损失

删除后按 R3 impact、protection 以及对应的配置、身份、4/4 对照和行为分段路径定向核对。去重后 **158/158 个 PATH_EXISTS**，含 154 个文件及 4 个 10/300 Native Checkpoint 根目录。C3-C-B-R2 U1、跨 Actual U2、P1-B U4/U8 的根目录、manifest 和 latest.json 均在。P1-B 的 374 个 D12 对应的训练证据、12 份 rollout 分段及 WAITING_DATA 所属 episode 原流，N19 raw、N20 切片、11 月 21 日正奖励、Forced Continue、Fixed5s、0e9980c3、10 月 9 日交接及 H2 六组 CPU 的登记入口均在。逐路径结果列于执行 JSON。**CONTENT_REVERIFIED 本轮未执行**，未重新加载模型/优化器张量或重跑独立数值审阅。

| 运行 | 删除后仍可定位的证据 | 永久失去的同次复核能力 |
|---|---|---|
| d337ac24 | 2/4 收据、PNG/metadata、原版及修订版独立审阅、角 FD 首错样本与诊断窗口 | 失去按旧源完整重连 task/route、独立重算 208 次线偏离和所有角 FD／控制误差，以及两版 reviewer 的全流对照。 |
| 87f7ddd8 | 2/4 收据、PNG/metadata、既有独立审阅、5834/5835 相邻样本及失败关闭顺序 | 失去对原 IK/FD 合同、异常前完整控制轨迹与失败关闭先后次序的任意全流反事实复核。 |
| Frozen W1 | W0/W1 权重、1715 个 D12 摘要、含 1420 个主动选择的决策记录与概率、S1/S2 报告、策略归约和关闭收据 | 失去由 Physics 独立重建 1715 块合法性、位移与关闭尾部的能力；无法再把紧凑决策、三次交付逐字节锚回 raw。 |
| 4729b331 | 该次 3/4 收据、三对 PNG/metadata、原视频、首错与 IDLE 趋势、单步反事实；cc0f42eb 的独立 4/4 对照另行保留 | 失去旧合同下两机全运输、IDLE 漂移、previous/actual/proposal 序列与关闭尾部的完整对齐能力。 |

四组原报告、独立 review、任务收据、配置与调用身份继续保留。历史报告中的 raw 偏移量与前缀摘要仍描述当时输入，本机已无法按该路径取回原字节。早期 4729b331 的历史结果仍为 3/4。[R3 影响表](physics_trace_cleanup_r3_impact.csv) · [R3 原保护表](physics_trace_cleanup_r3_protection.csv)

## 停止边界

本轮文件删除仅作用于四个已核对的句柄。未删除其他文件或父目录，未修改历史报告、生产源码、配置、任务输入、训练入口或 Checkpoint。无 Git 操作、无 Isaac App、无训练。执行到 R4 为止，等待 GPT 独立 Review。
