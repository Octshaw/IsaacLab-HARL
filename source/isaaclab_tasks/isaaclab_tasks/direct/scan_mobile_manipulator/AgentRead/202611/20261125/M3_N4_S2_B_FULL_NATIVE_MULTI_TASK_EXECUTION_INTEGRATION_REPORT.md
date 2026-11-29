# S2-B · 完整自然多任务执行集成验证

**唯一一次 Native 自然运行完成了三机合法分配和并行执行，最终 0/4 交付。** r1/t2 在 Physics 9836 准备第 3,221 个 A2 候选时触发原 35 mrad 保护。两条路线已运输到站，两台机械臂均未满足 PoseMonitor。独立审阅完整读取本次 Journal，验证范围为截至全队停止的执行前缀。下一步建议只离线分析 r1/t2 的 joint_4 跟踪误差。

实验组为 `logs/scan_assignment/s2_b_assigned`，唯一一次正式启动为 `attempt_01`。本报告使用 Physics 源步、D12 业务块和单调墙钟三个独立量。CPU 排程、历史受控扫描和本次自然运行分别取证。

## 运行前依据

分支为 `main`，HEAD 为 `23770d9d83781d49c6a3ac345773b48ca8ddfb08`。启动时保留既有工作树修改，暂存区为空。完整工作树输入由 `attempt_01/pilot.json` 的 `direct_input_sha256` 与 `asset_sha256` 定位。启动前同卷可用 76,670,021,632 字节，目标目录空缺，未发现其他 Isaac App。解释器、监督器和子进程均使用同一个 Windows 环境。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONPATH="$pwd/scripts/environments;$pwd/source/isaaclab_tasks/test;$pwd/source/isaaclab_tasks;$pwd/source/isaaclab"
& C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s2_b_assigned/attempt_01 --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/s2a_assigned_input.json --surface-horizon 30000 --surface-request-wall-s 28800 --surface-owned-wall-s 46800
```

输入 `s2a_assigned_input.json` 指向 `s2a_execution.json`、`s2a_departures.json` 和 `route_planner.json`。正式入口重新校验完整精度输入、资产 SHA 和全部四个派生 USD，使用 S1-R1 的单 Stage 转发。实际规模为 3/4，容量为 10/300，保留 12 条名义边。方法为 `EXTERNAL_INITIAL_ASSIGNMENT_INTEGRATION`，`on_policy=false`，首轮 [0,2,3]，接续配置 [null,1,null]。H 为 30,000 个业务 Physics 区间，对应 2,500 个 D12，另有既有初始化和排水资源。单请求、PLAY 和 owned-tree 上限分别为 28,800、46,680、46,800 s。三机同一 C1，力矩上限 [20,150,60,10,10,5]，Kp [200,4000,2000,300,1000,150]，Kd [20,550,166,12,37,7]，物理关节限速 0.2 rad/s。命令间隙 35 mrad，PoseMonitor 为 2 mm、0.25°、0.01 rad/s、连续 1 s。场景、控制、测量及奖励配置沿用 S2-A。

## 正常 OFF 后的 10 s

2026-10-28 的 `CR12_SINGLE_REQUEST_EXECUTION_LIFECYCLE_RECONNECTION_PLAN.md` 第 279、294、304 行把末反馈并入到下一合法 D12 的完成保持，规定最多 12 个受控区间和 10 s。采集的 60 s 和 Camera 关闭的 30 s 分别由自己的墙钟管理。旧执行器在 Camera 已 `SUCCEEDED_OFF`、收据交付尚未发生时读取单调时钟。此后每个 outer、D12 结算前和交付归档回调均检查余量，owner 等待选择器也取该期限与其他活动期限的最小值。返回 `finish_block` 并退役后清除该请求的尾部时钟。旧代码最后一次显式检查在退役返回之前。后续 OPEN 和最后 ACK 由生命周期合同检查。

三台机器人共用同一个物理推进与主线程服务边界。同伴的回调、服务、归档和正常 D12 等待均消耗请求的墙钟。S2-A 的独立受控 Native Journal 中，Physics 50 至 61 的正常 READY 边界用时 13.422 s。该数据证明 11 次合法推进即可超过旧上限，不能据此推断历史上曾发生 OFF 后业务故障。

本轮只在正式 assigned 输入上使用固定期限 `OFF 时刻 + (12 − 当前块已收区间数) × 8 s + 10 s`。每一边界仍执行 W8，真实结算、交付和退役返回仍单独限定在 10 s 内，原请求和全局预算持续计时。各请求保留各自的 OFF 起点。运行器、活动 owner 等待和独立 handoff reviewer 使用同一合同身份，reviewer 从原 Journal 的 D12 计数独立复算剩余区间。变更位于 `_cr12_surface_contract.py`、`_cr12_multi_robot_runtime.py`、`_cr12_failure_closeout_contract.py`、`_cr12_multi_robot_handoff_review.py`。正式冻结清单包含以上四份源码。未修改场景 JSON、控制器、动作选择器或奖励计算。

四个 CPU 测试文件合计 **41 项通过，23 个 subtests 通过，90.93 s**。新增的 `test_cr12_surface_integration.py` 用可控单调时钟覆盖剩余 0、1、11 个边界、正常推进超过 10 s、D12 结算超时、总期限耗尽和旧输入固定 10 s。既有 `test_cr12_failed_closeout_runtime.py`、`test_cr12_multi_robot_bridge.py` 和 `test_cr12_nearest_reward_observation.py` 覆盖真实 owner 无进展、部分 D12、已持有数据、并发交付、奖励和退役。修复验收为 `POST_OFF_CLOSEOUT_BUDGET_REVIEW_COMPLETE` 和 `POST_OFF_CLOSEOUT_SEMANTICS_RECOVERED`（定向 CPU）。

## Native 初始分配与运输

Journal 序号 312 记录第一个 OPEN 的源步 1。三个有效决策行收到 `external_task_ids` 的 [0,2,3]，Resolver 给出三个 `NEW_CLAIM_SELECTED`，winner_mask 全真，effective 为 [[0,2,3]]。序号 305、308、311 对应三个真实绑定。下一块源步 14 的动作源为 `forced`。Ledger 首行记录本次外部诊断方法与 `on_policy=false`。

| 机器人 / 任务 | 路线记录序号 | 运输起始 Physics | 当期规划路径 | 规划长度 m | 编译提交数 |
|---|---:|---:|---|---:|---:|
| r0 / t0 | 474 | 2 | direct | 3.872793857 | 10,443 |
| r1 / t2 | 476 | 2 | direct | 2.407906036 | 6,494 |
| r2 / t3 | 478 | 2 | direct | 1.894277069 | 5,110 |

上表末两列取自 `m2_route_begin` 的规划合同。设备运动距离和实际提交需要沿本次运行反馈另行统计。

按相邻实测 Carrier WORLD 位置累加，从路线开始到路线完成或最后有效源，r0/t0 为 **3.865832748 m**（9,834 个区间），r1/t2 为 **2.407907623 m**（6,494 个区间），r2/t3 为 **1.894278088 m**（5,110 个区间）。累计长度包含实测位置的微小变化。

## 自然运行结果与首错

**Authority Complete 为 0/4。** Physics 9836（仿真 81.966670942 s）发生 `COMMAND_REJECTED / PoseCheckError / Accumulated command error exceeds 0.035 rad`。Journal 序号 1877272 是第一次 failure。全队按原合同终止。首错发生在正常 OFF 之前，因而本次无法用 Native 数据验证新的完成尾期限。

| 机器人 / 任务 | 自然执行前缀 | 到位 / Camera ON / OFF | Complete / Exact Delivery / 退役 |
|---|---|---|---|
| r0 / t0 | 已 Claim。运输开始于 2，已提交并返回 9,834/10,443 个目标，停止时仍在 ROUTE | 均未到达 | 均为 0 |
| r1 / t2 | 已 Claim。运输开始于 2，第 6,496 步完成 6,494 次运输提交，驻稳观察 120 步。第 6,616 步进入 A2，3,220 次提交及反馈 | 均未到达 | 均为 0 |
| r2 / t3 | 已 Claim。运输开始于 2，第 5,112 步完成 5,110 次运输提交，驻稳观察 120 步。第 5,232 步进入 A2，4,604 次提交及反馈 | 均未到达 | 均为 0 |
| r1 / t1 | t2 尚未完成。t1 的 Claim、非零离站、当期实测起点重规划及接续运输均未发生 | 均未到达 | 均为 0 |

第一现场记录为 `NO_SINGLE_SLOT_ASSOCIATION`。序号 1877230 和 1877231 分别保留两台 A2 的同时刻实测状态。两台机械臂先完成上一条命令的反馈（1877266、1877268），9836 对应的业务区间已记录（1877271）。调度器按机器人顺序准备候选，通过全队检查后才进入写入。该边界未写入新的 Carrier 或 A2 目标。

使用本次真实接管参考、原冻结 URDF、末次已提交命令、同一步实测 q/dq 与原 DLS/Integrator 只读复算。r1/t2 的候选 3221 在 joint_4 复现同一异常。实测 −0.020103659481 rad，前次已提交目标 −0.055120017380 rad，新候选 −0.055164235491 rad，候选减实测 **−0.035060576010 rad**，绝对值超过 35 mrad 约 0.060576 mrad。r2/t3 的离线候选 4605 最大间隙为 33.055849 mrad，原 propose 返回正常。该候选只在事后计算。复算提供拒绝归属，尚不足以归因于某个 PD 参数、Station/IK 或物理建模误差。详见 `attempt_01/first_failure_replay.json`。

## 业务、扫描和关闭

Physics 总数 9,836，含初始化 2、业务区间 9,834、排水 0。819 个 D12 完整结算到 Physics 9830，末尾 6 个区间未结算。819 条奖励各为 −0.0004（Δτ=0.1 s），总计 −0.3276，ΣΔN_complete=0。账本未出现正奖励、重复完成、完成后的 next_open 或 terminal_ack。最后已结算块的 terminated 与 truncated 均为 false。首错后的停止不产生新 D12。业务计数为 bind=3，complete=receipt=camera_retire=adapter_retire=terminal_ack=0。本轮没有 accepted scan、独立 custody、正常业务 OFF 或 Exact Delivery，因此没有可交付的任务 PNG、NPY、PLY 或 Metadata。三个 Camera 的初始化及 T3 预热单独保存在 `episode_000/initial_warmup`。

| 资源 / 关闭项 | 本次实测 |
|---|---|
| App / 训练 / 重试 | 1 次 fresh App，0 次训练更新，0 次重试 |
| Native owned-tree | 7,842.375 s（2 h 10 min 42.375 s），监督器未强制终止 |
| 构造 / Stage / PLAY | 7.390788 s / 13.109 s（7 outer）/ 7,799.672 s（9,836 outer） |
| 首错到 owned-tree 清空 | 27.765 s。App.close 发起后约 4.234 s 树清空，方法返回时间缺少记录 |
| 内存 | 关闭前 RSS 6,038,867,968 B，峰值工作集 6,185,058,304 B |
| Journal | 逻辑 6,101,209,970 B，Windows 压缩文件实际占用 2,806,689,792 B |
| 初始退出凭据 | 模拟 stop 请求、返回、STOPPED 事件和源清理已观察。设备级 Camera release 为 `NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE`；physical stop 为 `STOP_UNCONFIRMED` |
| App / owner | App.close 已调用，返回为 `NOT_OBSERVED`。子进程退出码 0，Job 剩余 PID 列表为空。自然业务条件未达到，正式监督入口退出码 1 |

S2-A 的四个参考交付步依次为 11,820、12,672、18,576、27,108。本次在这些参考交付步之前实际触发保护，完成时刻均为空。无普通 Release、failed-pair、Reassign 或安全停车凭据。

下表使用对应 Physics 的 `m2_source_boundary.source_record_started_at_s` 相减。三条任务并发，墙钟区间相互重叠。末列截止于最后一次实测源，首错在该源之后 0.281 s 登记。

| 任务 | 运输源边界墙钟 s | 120 步驻稳观察墙钟 s | A2 已执行区间墙钟 s | 离站 / 业务采集 |
|---|---:|---:|---:|---|
| r0/t0 | 7,790.469（部分） | 未进入 | 未进入 | 未发生 |
| r1/t2 | 4,707.844 | 89.562 | 2,993.063（部分） | 未发生 |
| r2/t3 | 3,649.453 | 84.031 | 4,056.985（部分） | 未发生 |
| r1/t1 | 未开始 | 未开始 | 未开始 | 未发生 |

## 独立审阅与阶段判定

子进程关闭后，原 `_cr12_m2_a_representative.py --review <attempt_01>` 消费真实冻结输入、owner 及完整 Journal。组内的 `review_timeline.py` 复用同一批已解码行提取时间线、路线长度和等待统计，沿用正式五个审阅消费者的判定。独立审阅总墙钟 **1,571.125 s**（26 min 11.125 s），其中流式处理 1,567.984 s。单遍校验 1,877,285 行、6,101,209,970 字节，SHA-256 为 `fecbfcca653a3ccd5e25b8d3aec405c713dd55585feeb204569a73effa16d014`。源数据封存、外部检查点、父子行政预算一致；RAW_PREFIX=PASS，INDEPENDENT_SEMANTICS=PREFIX_ONLY。五个消费者均通过已有前缀审阅，错误列表为空。正式业务终态标志为 false。

| 审阅层 | 核实范围 |
|---|---|
| 场景、来源与物理所有权 | 场景与 provenance 通过，9,836 次源边界、9,836 对原回调进出，禁止写入 0。三台关节 getter 读取的 C1 参数均通过 |
| 数值与几何 | NumericSourceSink 独立核对 9,836 个源边界、19,670 条公共几何记录及 Carrier 写入。21,438 次 Carrier setter 返回；A2 7,824 次提案、提交和反馈，15,648 次双目标 setter 返回及 15,648 次目标 readback |
| 生命周期与数据 | 初始 `external_task_ids` 1 块，后续 `forced` 819 块（含最后未结算块），同一首批 3 个绑定持续有效。819 条奖励核对一致。实际帧、WORLD 点云、Complete、退役和终态各 0。文件复核清单为空 |
| 等待与关闭 | READY 9,835 次，TIMEOUT 0 次。等待合计 6,769.938 s，中位数 0.672 s，P95 1.032 s，P99 1.172 s，最大 2.234 s。最后失败边界走首错关闭分支 |
| 磁盘 | 含审阅及首错复算在内，正式 attempt 的 18 个文件逻辑合计 6,184,654,134 B，文件数据实际占用合计 2,848,902,728 B。按 Windows 压缩分配量及普通文件实际分配量读取，不含目录元数据 |

本轮确认 `M3N4_NATIVE_ASSIGNMENT_VERIFIED`、`M3N4_NATIVE_PARALLEL_EXECUTION_VERIFIED`，以及上文两项 OFF 合同的定向 CPU 结论。连续任务执行、四任务完成、扫描交付、终态 ACK 和完整自然执行独立验证均未达成。S2-B 在一次原定 Native 和事后审阅后停止。

下一步只需围绕本次 r1/t2 joint_4，把拒绝前一段的已提交位置/速度目标、真实 q/dq、DLS 修正和名义增量按同一 Physics 对齐，查清已有约 35 mrad 跟踪偏差如何累积。现有 Journal 已保存所需前缀，本轮保留原控制与保护。

## 原始证据入口

- [正式实验目录](../../../../../../../../logs/scan_assignment/s2_b_assigned/attempt_01/)、[正式输入](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_assigned_input.json)、[实际冻结清单](../../../../../../../../logs/scan_assignment/s2_b_assigned/attempt_01/pilot.json)。
- [原始 Journal](../../../../../../../../logs/scan_assignment/s2_b_assigned/attempt_01/episode_000/probe_trace.jsonl)、[Reward Ledger](../../../../../../../../logs/scan_assignment/s2_b_assigned/attempt_01/episode_000/nearest_reward.jsonl)、[任务完成及各槽计数](../../../../../../../../logs/scan_assignment/s2_b_assigned/attempt_01/episode_000/probe_result.json)、[末边界候选复算](../../../../../../../../logs/scan_assignment/s2_b_assigned/attempt_01/first_failure_replay.json)。
- [Native 状态](../../../../../../../../logs/scan_assignment/s2_b_assigned/attempt_01/native.json)、[设备及 App 关闭记录](../../../../../../../../logs/scan_assignment/s2_b_assigned/attempt_01/episode_000/result.json)、[owned-tree 账本](../../../../../../../../logs/scan_assignment/s2_b_assigned/attempt_01/owner.json)。
- [正式独立审阅](../../../../../../../../logs/scan_assignment/s2_b_assigned/attempt_01/s2_natural_independent_review.json)、[按原 Journal 序号的任务时间线、路线与扫描文件清单](../../../../../../../../logs/scan_assignment/s2_b_assigned/attempt_01/review_timeline.json)。
