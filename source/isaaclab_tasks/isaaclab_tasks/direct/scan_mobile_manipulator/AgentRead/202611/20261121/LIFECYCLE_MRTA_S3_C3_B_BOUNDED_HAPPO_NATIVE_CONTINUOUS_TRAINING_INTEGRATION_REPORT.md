# S3-C3-B Bounded HAPPO Native Continuous Training Integration Report

2026-11-21 · **PARTIALLY_VERIFIED**。C3-A Driver 已接入 CR12 原生宿主。CPU 夹具走完 6 个 D12 和 2 次 Reviewed HAPPO 更新。唯一一次 Headless App 成功建立 Stage，随后在 PLAY 前导入任务 Camera SDK 时失败。Native 实际为 **0/6 个完整 D12、0/72 个业务 Physics intervals、0/2 次更新**。本阶段停在此处，等待 GPT 独立 Review。

## 1. 基线与改动范围

起点为 `main`，HEAD `893dd77a318cb922add1e620453fca3137e89353`，领先本地 origin/main 引用 3 个提交，索引为空。运行使用含 C3-A 未提交工作的工作树。起点已有 Bridge、两份导航、C3-A Driver、测试和报告，以及一份 11 月 18 日诊断报告副本的工作树删除。该删除属于原有状态。

继承 v0.2 训练评估协议、v0.2.1 规模修订、v0.3 有界 Independent HAPPO 及 R1 至 R3-C、C1 和 C2。策略以 Robot-valid / Task-valid 屏蔽填充行，保留容量与实际身份、Policy/Resolver 双坐标编码、每个容量机器人一个 Actor 和一个集中 Critic。短测使用冻结 staggered 场景，单环境、实际 M2/N4、容量 4/8、H24、K3、单 seed 20261114。[C3-A 基线](LIFECYCLE_MRTA_S3_C3_A_BOUNDED_CONTINUOUS_TRAINING_DRIVER_CPU_INTEGRATION_REPORT.md) · [本次冻结场景与 HEAD](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_native/attempt_01/pilot.json>)

| 本轮源码及 SHA-256 前 12 位 | 改动职责 |
|---|---|
| [原生协调模块](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py) `B6BF5FA80E64` | 接 C3-A 的两个回调，记录每槽 ledger、状态、terminal 与换代 |
| [短测入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) `C158947BC721` | 单 App 所有权、Headless 启动、有界策略、两次更新与 R3-C 保存 |
| [Runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) `D06842F88104`、[Handoff](../../../../../../../../scripts/environments/_cr12_multi_robot_handoff.py) `9904E8F91175` | 原生决策边界停驻、OPEN 和外层物理步许可 |
| [Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) `253A59059249` | 训练入口可选对齐完整 D12 的 Episode horizon |
| [原有外层循环](../../../../../../../../scripts/environments/run_cr12_carrier_transfer.py) `8C88FB388EC9`、[原有关闭入口](../../../../../../../../scripts/environments/run_cr12_carrier_poisson_reference.py) `752FB8A28059` | 逐个 outer update 驱动原循环，支持换代时保留 App |
| [针对性 CPU 测试](../../../../../../test/test_cr12_native_bounded_training.py) `5E427DB43CD2` | 两次更新正例、丢失步许可及 partial D12 反例 |

文档改动限本报告、TASK_PROGRESS 和 REPORT_INDEX。未执行 Git 写操作。

## 2. 完整 D12、Episode 和 K 的所有权（IMPLEMENTED）

1. **一个 D12 由原 CR12 Runtime 推进。** 协调模块在原候选循环的 outer update 间交回控制。C3-A 的 `run_update` 调用 `advance_d12`，从留存的当前 observation 显式 OPEN，经有界策略、Resolver、Effective Assignment 与 Authority 分派到原 Controller/Binding。原 pre/post Physics 回调推进实际 interval，Bridge 完成第 12 个以后返回 authoritative result 和 ledger receipt。Driver 经原 Collector 消费 transition。底层异常直接中止，未完成的槽没有完整样本。
2. **换代由 `NativeTrainingHost.next_episode` 协调，物理资源归原宿主。** 先结束旧域 D12，完成 terminal ACK，保留旧 namespace、Authority receipt、consume token、store version、reward 和 C1 末槽的 pre-reset Critic observation。C3-A 持有旧有效事务对象。原宿主执行 stop、Camera 释放、原 SDK shutdown 与订阅清理，再在同一 App 创建新 Stage、Runtime 和 namespace，读取新初态。Driver 关联旧 terminal 和新 initial 后 append；TIME_LIMIT 的 bootstrap 引用旧 sidecar，SUCCESS 沿用原终止语义。此序列中的真实 STOPPED、资源释放和新 Stage 初态，本轮均未运行到。
3. **K 边界由外层所有者暂停。** 完整 D12 提交后，handoff 停在 `permit=False`，下一 OPEN 才准许恢复原业务步进。Driver 以相应的后继 observation 做 bootstrap 并调用 R3-B。宿主比对更新前后的 Stage、时钟、namespace、Binding、Controller、Camera owner 和 store version，并复核历史 raw action、logprob 和 mask 的摘要。K 自身没有发出 Release、回零或 Reset。两个 K 与 Episode 边界独立。Actor 更新资格仍由各自 DVM 决定。

## 3. CPU 回归与 checkpoint（CPU_VERIFIED）

使用 Isaac/HARL Python，仅运行相关 pytest。新增正例 1 项通过（68.35 秒），反例 1 项通过（5.95 秒），两项分别执行。既有 C3-A、C1 horizon 与 multi-robot handoff 三个文件合计 24 项及 4 个 subtests 通过（119.13 秒）。新 fixture 复用生产 Runtime、Bridge、Authority、Resolver、Ledger、Collector、HAPPO 与 R3-C。Physics、Camera、设备回读及下一 Stage 的构建由 CPU 夹具提供。

| 观测 | CPU 接线结果 |
|---|---|
| 时间顺序 | E0 普通、E0 TIME_LIMIT、E1 普通并更新；E1 TIME_LIMIT、E2 普通、E2 TIME_LIMIT 并更新。末槽后还建立 E3 初态。两批 reason 为 `[0,3,0]`、`[3,0,3]`。 |
| 收集与更新 | 6 × 12 个业务 intervals，6 个唯一 receipt 身份、6 个 Critic slots，累计 consumed 为 3、6。两次 R3-B 事务通过，更新前后暂停状态相同，历史行为摘要一致。C3-B 正例未单列断言 K 边界有活跃 Binding；活跃绑定跨 K 的定向覆盖见 C3-A CPU。 |
| Checkpoint | 第一次更新后的活跃 Episode 保存 `optimization_state`，第二次达到既有严格边界后保存 `strict_boundary`，两次均通过 R3-C 磁盘校验。使用测试临时目录。独立恢复证据来自 C3-A CPU。本轮 Native checkpoint 数为 0。 |
| partial 反例 | 第 3 个 interval 后打断 outer pump，完成槽 0、Collector 新槽 0、Critic 步数 0，事务进入 poisoned 状态。旧许可不能开启额外 Physics 步。 |

接线期间保留三项纠错。旧 CPU 评估 sink 固定校验 seeded_random 身份，改复用数值来源 reviewer 和正式有界事务身份校验。早期 fixture 加载通用 shared 场景，改为冻结 staggered 场景及其原有延迟准入。将 LR 日程长度同时设为 2 会让第二次更新 LR 降至 0，出现 Adam 步推进而参数未变的 attribution 失败；短测现沿用 C3-A 的 8 次线性日程，仅执行前两次，LR 分别为 0.0004375 和 0.000375。H24/K3、容量与日程均为集成试点选择。

## 4. 唯一一次 Headless Native 验证

原 mounted 演示入口要求可见窗口，并依赖 viewport 恢复。短测入口直接使用 AppLauncher 的 Headless rendering experience，显式开启任务 Camera，沿用 D3D12 和原场景 PhysX 配置，跳过训练无用的 GUI viewport 恢复。实际调用如下，失败后即停止。

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p C:/isaacenvs/isaac45_harl python -B -X utf8 -u scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/20261121_s3_c3_b_native/attempt_01
```

| 项目 | Native 实测与等级 |
|---|---|
| App 与 Stage | **NATIVE_VERIFIED**。1/1 次，PID 24920，Headless、enable_cameras 均为 true，Vulkan=false，renderer GPU 0。Stage ID 9223020，原 source create 1 次，scene_exact 和 geometry_valid 均通过，进入 preplay 并记录 sleep-off 校验。 |
| Camera / render product | **KNOWN_BLOCKER**。原 `OwnedCameraCapture.prepare` 于 `_cr12_camera_capture.py:268` 导入 `isaacsim.sensors.camera.Camera` 时抛出 `ModuleNotFoundError: No module named 'isaacsim.sensors'`。未到 render product 创建、Camera initialize/off 或首个 OPEN。四处扩展快照含 Replicator，未列 Camera SDK。本机扩展清单声明此 Python 模块，可见窗口 experience 显式依赖该扩展。选用的 headless rendering experience 未显式声明它。单独启用扩展能否完成后续阶段仍待验证。 |
| 物理与训练计数 | 停止态 Stage outer update 7，PLAY/closing outer update 均 0，tensor_start/target 均 0。业务 intervals 0，partial D12 0，完整 D12 0，唯一 transition keys、ledger receipts、Collector slots、Critic slots 均 0。没有 reward 样本。 |
| 策略与业务 | Reviewed update 0。没有采样 DVM，无法判定任一 Actor 的样本资格；无 Actor/Critic/ValueNorm/optimizer 更新事务。真实 Episode 换代、pre-reset bootstrap、K 更新、跨 K 活跃 Binding、fresh RGBA 和 Authority Complete 均 **NOT_VERIFIED**。terminal ACK 0，成功 makespan 无观测。 |
| 异常与收尾 | 原 `timeline.stop()` 调用返回，未观测到 STOPPED 事件。Camera team 未建成，设备释放记录为 NO_CAMERA_TEAM；依赖 STOPPED 的私有 source 清理未执行。`app.close()` 调用开始，Python 返回未观测。owner 记录 24.0 秒、自然退出码 0、无强杀、受管树剩余进程 0。业务判定读取 `native.json.phase=failed`；此入口的进程退出码单独使用会漏报本次失败。 |

核查顺序为 [App 状态与首个异常](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_native/attempt_01/native.json>)、[Stage、扩展与收尾](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_native/attempt_01/episode_000/result.json>)、[原生事件顺序](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_native/attempt_01/episode_000/probe_trace.jsonl>)、[关闭调用](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_native/attempt_01/episode_000/entry_trace.jsonl>)、[进程所有者记录](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_native/attempt_01/owner.json>)。这些是本机被 Git 忽略的运行证据。历史 staggered 演示和 C1 Native 结果只属于各自运行。

## 5. 约束与进入 M3/N50 前的证据缺口

本轮增加的检查用于识别旧 Episode/Stage、完整 D12、步进许可及冻结事务身份，作用于有界训练入口。沿用既有 STOPPED 与资源生命周期条件。控制器参数、0.035 rad、任务失败条件、Reward、Actor 样本资格和研究容量均沿用原合同。

1. **先解决当前实证阻断。** 在后续单独授权的 C3-B 复验中，验证 Headless experience 在 Camera prepare 前已启用正确版本的 SDK、导入成功并能初始化实际 render products。通过状态文件及训练计数判读运行结果。
2. **再取得 M2/N4 Native 连续训练证据。** 真实完成 6 槽、72 个业务 intervals、6 份独立收据及 2 次更新；核对旧 terminal/pre-reset 与新物理 Stage 初态、K 停驻和各 Actor/Optimizer 资格。实际发生的 fresh RGBA、Authority Complete 或活跃 Binding 才计入对应覆盖，真实边界满足时再核验 checkpoint。
3. **规模与执行风险仍单列。** M3/N50 是正式研究起点，试点容量 4/8 无法表示 N50。正式容量须覆盖实际身份，10/300 仍为候选。历史 N19 的首个请求已有 0.03536039 rad 拒绝证据，N31 仍未确定高构型响应差异的物理原因。M2/N4 接线即使通过，也仍需 M3/N50 自身的执行与训练证据。[N19 原生长窗](../20261120/LIFECYCLE_MRTA_S3_C2_N19_LONG_RUN_WALL_BUDGET_AND_FIRST_REQUEST_NATIVE_RETEST_REPORT.md) · [N31 响应对齐](../20261120/LIFECYCLE_MRTA_S3_C2_N31_HIGH_CONFIGURATION_RESPONSE_ALIGNMENT_AND_SIDECAR_REPAIR_REPORT.md)
