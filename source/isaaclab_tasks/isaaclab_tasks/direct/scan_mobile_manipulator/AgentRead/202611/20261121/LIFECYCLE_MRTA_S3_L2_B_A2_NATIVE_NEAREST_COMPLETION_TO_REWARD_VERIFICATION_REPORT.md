# S3-L2-B-A2 Native Nearest Completion-to-Reward Verification Report

2026-11-21 · **KNOWN_BLOCKER（正式 GUI CPU preflight）** · **NOT_VERIFIED（本轮 Native 完成与奖励）**

**实际启动 0/1 个 Isaac App。** A1 的 7 项定向 CPU 检查全部通过。原 GUI 输入生成器的 47 项 CPU 检查中，46 项通过，1 项在独立数值复核器读取合成事件时抛出 `KeyError: 'source_receipt'`。生成器以退出码 1 结束，未生成完整 preflight 输入，也未进入 formal prepare、App 监督或业务执行。本轮按授权的 preflight 失败停止条件归档。[A1 定向测试](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_native_nearest_reward/repro/a1_cpu.txt) · [正式 CPU 输出](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_native_nearest_reward/repro/cpu_observation.txt) · [输入阶段退出记录](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_native_nearest_reward/input_exit.json)

## 起点、配置及冻结边界

仓库 `E:/Project/IsaacLab_HARL`，本地 `main@893dd77a318cb922add1e620453fca3137e89353`，领先本地 origin/main 引用 3 个提交，暂存区为空。进入本轮时工作树已有 Camera、Bridge、Runtime、carrier、policy 和导航改动，C3 训练模块、A1 观测模块、配置、测试和阶段报告等仍未提交，另有一项 11 月 18 日历史副本删除。本轮只生成 CPU 证据、本报告与两处导航条目，生产源码、测试、配置、历史证据和 checkpoint 均保留，Git 写操作 0。

| 项目 | 本轮实际核对 |
|---|---|
| 场景与策略 | 当前 staggered 合同为 E1/M2/N4，两个 CR12、四项扫描任务，profile.method=nearest。场景 ID 为 `cr12_shared_task_m2n4_staggered_multidirection_v1`，文件 SHA-256 为 `74cc14b45f956e8105515e3cf6526626fdcd684d4c8c51c42519482cba8910d3`。初始站位 (x,y,z,yaw) 为 r0 (−0.1,−1.25,0.053,0)、r1 (−0.1,1.25,0.053,0)。这些是配置身份，实际 Stage 加载次数为 0。 |
| 历史合同对照 | 当前 profile、protocol、运动、场景、几何、后端、观测合同、limits 及 GUI 观测清单共 9 类与 11 月 14 日完整 preflight 相同。历史清单的 22 个已安装源码、30 个资产哈希均匹配；214 个历史 direct input 中有 47 个当前哈希不同，完整路径已列入对照表。工作树有演进，不能概括成所有历史源码字节相同。 |
| Ledger 开关 | A1 配置片段指定 `observation_selection=staggered-multidirection-demo` 及布尔值 `nearest_reward_ledger=true`。本轮 CPU 测试重验配置传到 Runtime 工厂、Bridge 使用同一 domain、首槽 business origin、完整 D12 finalize 后 / exact ACK 前结算、终态与非终态路径，以及诊断导出失败时原业务可继续。默认外部 nearest 返回 reward=None，观测路径使用 EXTERNAL_NEAREST、on_policy=false。 |
| 运行组与冻结 | 已独占创建新组 `20261121_cr12_fixed5s_handoff_s3_l2_b_a2_native_nearest_reward` 并记录一次授权；原组无写入。实际只执行了 A1 CPU 检查和正式 GUI `--cpu-input`。因输入生成失败，片段尚未合并成可执行的完整 frozen 配置，无 `repro/preflight_input.json`、`attempt_01/preflight.json`、私有 Kit 运行配置或本轮冻结摘要哈希。 |
| 原预算 | GUI/D3D12；H 20580 业务 Physics 间隔，playing 25624 outer updates / 18245 s，owned tree 18975 s，constructor 180 s，stage 120 updates / 120 s，closing 60 s；原 failed_closeout_v1 / fixed_5s_active_scope_v1。未消耗 Native 预算。 |

[本轮配置与停止边界核对](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_native_nearest_reward/repro/preflight_boundary.json) · [新运行组授权](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_native_nearest_reward/invocation.json) · [A1 片段](../../../../../../../../scripts/environments/configs/cr12_staggered_nearest_reward_observation_v1.json) · [历史完整 preflight](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/preflight.json)

## CPU 阻断定位

1. 指定解释器 `C:/isaacenvs/isaac45_harl/python.exe -B -X utf8` 运行 `test_cr12_nearest_reward_observation.py`，**7 passed in 2.53s**。当前 Win32 GUI 上下文采样亦通过已有 pre-context 检查。两项均未启动 App。[A1 本轮输出](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_native_nearest_reward/repro/a1_cpu.txt) · [GUI 上下文采样](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_native_nearest_reward/repro/cpu_gui_context.json)
2. 原 `observe_cr12_shared_gui.py --cpu-input … --scenario staggered-multidirection-demo` 调用正式 GUI preparation。unittest 用时 **164.394 s**，47 项、0 个 assertion failure、1 个 error。CPU 报告记录已检查源文件在检查前后哈希稳定，forbidden imports 为空，App 和物理步均为 0。[实际调用](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_native_nearest_reward/input_command.json) · [机器可读结果](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_native_nearest_reward/repro/cpu_observation.json)
3. `test_version_and_independent_review_cannot_trust_flags` 创建的 `m2_slot_source` 包含 robot_id、clock、route_row、phase、task_id 与 checks。该记录没有 source_receipt。测试第 104 行首次调用 `NumericSourceSink._consume`，当前 reviewer 第 402 行读取 `row['source_receipt']` 时中断。生产 Runtime 对应事件显式提供 `source_receipt=s.receipt`。可以确认本次失败的测试输入与当前消费接口不匹配；这次没有 Native 样本可判断真实运行是否还存在其他问题。[测试构造](../../../../../../../../source/isaaclab_tasks/test/test_cr12_demo_fd_diagnostic.py) · [复核器](../../../../../../../../scripts/environments/_cr12_multi_robot_numeric_review.py) · [Runtime 生产事件](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)
4. 原 `check_current` 写出失败详情并抛错，调用顺序没有到达 `build` 和完整输入的写出。本轮保留失败原件，未补字段、跳过该项、改判或重试。尚无 attempt、prepare/run 命令或 App 账本。收尾时按原 GUI 工具查询现存正式运行进程，结果为空。[准备器](../../../../../../../../scripts/environments/_cr12_gui_preparation.py) · [本轮边界记录](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_native_nearest_reward/repro/preflight_boundary.json)

## 首笔、全队结果与资源

| 验证项 | 本轮结果 |
|---|---|
| nearest Proposal / Effective、Claim / binding、实际任务次序 | 无 Native 决策窗口，r0/r1 尚未领取任务。t0、t1、t2、t3 均未执行。 |
| 运输、Arm Positioning、hold、真实 Camera | 无 Physics、仿真业务时间或实际 Render Product；无 ON、fresh RGBA、帧/ReferenceTime、OFF、原图及 custody 收据。 |
| Authority 与团队奖励 | 已执行完整 D12 数 0，Authority Complete 数 0，无本轮 block、transition key、facts token、admission 或 Ledger 原始奖励。没有 `nearest_reward.jsonl`。奖励去重/遗漏的 Native 判定无样本。 |
| exact delivery、ACK、Camera/Adapter retire、下一 OPEN | 无本轮记录，无法核对复合身份、COMPLETED、ownership 清除或两台机器人的后继 mask。没有生成空的逐槽归约来代替取证。 |
| 全队终态 | 没有启动 Episode，故无 SUCCESS、TIME_LIMIT、terminal ACK、旧终态、逻辑 rebuild 或新 generation。 |
| 资源收尾 | 本组未创建 Native 受管树或 Camera，无运行中的物理异常可归因。最后一次正式进程查询返回空。STOPPED、Camera release、source cleanup、Native owner exit_code、app.close 返回均不适用；退出码 1 仅属于 CPU 输入进程。 |

**历史对照。** 11 月 14 日 nearest 在 r1/t2 得到首笔任务收据 298，Physics 3578、29.816668 仿真秒，随后 r0/t1、r1/t3、r0/t0 完成至 4/4。历史 binding 到首笔约 28.9 分钟，运行约 108.4 分钟，独立归约约 16.2 分钟。本轮停在输入生成阶段，两次运行没有可作物理轨迹或奖励比较的共同业务区间。[历史四任务报告](../20261114/CR12_INITIAL_ANCHOR_TRUST_NARROWED_NATIVE_DEMO_REPORT.md) · [历史任务索引](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/evaluation_tasks.csv)

## 判定与审阅边界

| 等级 | 对应结论 |
|---|---|
| IMPLEMENTED / CPU_VERIFIED | A1 的原 Ledger 可选接线存在，7 项直接回归通过。L2-A 的 10/300 CPU on-policy 正奖励仍属独立证据。 |
| PARTIALLY_VERIFIED | 当前场景、资源合同及可选观测片段已核对；正式冻结与唯一 Native 尝试均未发生。 |
| KNOWN_BLOCKER | 当前 GUI 正式 preflight 的独立复核测试记录缺少 source_receipt，阻断输入生成。 |
| NATIVE_VERIFIED（历史） | 11 月 14 日真实扫描 4/4；不能据此签发 A2 的正奖励或下一 OPEN 收据。 |
| NOT_VERIFIED / UNKNOWN | A2 核心目标未获 Native 验证。当前工作树能否产生一次真实 Complete → 原 Ledger 正奖 → exact delivery / 双 retire → 下一合法 OPEN 仍未知。10/300 真实 Actor 在原生业务中自然完成，使同一正奖励进入其 on-policy 历史、Critic 和 Reviewed 更新，也仍缺实证。 |

本轮没有新增控制、物理安全、奖励、研究准入或结束条件，没有执行 HAPPO 更新。A2 已依 preflight 阻断条款停止，等待 GPT 独立 Review。

辅助证据：[A1 正式报告](LIFECYCLE_MRTA_S3_L2_B_A1_NEAREST_REWARD_LEDGER_INTEGRATION_AND_CPU_VERIFICATION_REPORT.md) · [L2-B 设计](LIFECYCLE_MRTA_S3_L2_B_NATIVE_NORMAL_COMPLETION_AND_REWARD_VERIFICATION_DESIGN_REPORT.md) · [L2-A 既有学习证据](LIFECYCLE_MRTA_S3_L2_A_NORMAL_TASK_COMPLETION_AND_LEARNING_REWARD_INTEGRATION_REPORT.md)。
