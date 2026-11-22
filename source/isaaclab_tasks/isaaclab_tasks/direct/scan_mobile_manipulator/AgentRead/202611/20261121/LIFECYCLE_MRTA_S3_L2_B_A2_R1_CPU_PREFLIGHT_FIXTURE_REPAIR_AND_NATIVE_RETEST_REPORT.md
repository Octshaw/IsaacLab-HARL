# S3-L2-B-A2-R1 CPU Preflight Fixture Repair and Native Retest Report

2026-11-21 · **CPU_FIX_VERIFIED；首笔完成到下一 OPEN：NATIVE_VERIFIED；本次全队运行：PARTIALLY_VERIFIED（3/4）**

唯一一次 GUI/D3D12 Native 运行取得三笔真实交付。首笔 r1/t2 的 fresh RGBA、Authority Complete、同槽奖励 **+0.9996**、exact delivery、Camera/Adapter 退役以及下一合法 OPEN 对应同一请求。r0/t0 在第四笔交付前触发原 handoff 错误，原 Episode 未达到 SUCCESS。此次未重试，HAPPO 更新 0。旧 A2 在 CPU preflight 停止、实际 App 为 0 的结论仍独立有效。[本轮 Ledger 原件](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/nearest_reward.jsonl) · [逐槽复核与首笔关联](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/repro/native_reward_review.json) · [原 A2 失败报告](LIFECYCLE_MRTA_S3_L2_B_A2_NATIVE_NEAREST_COMPLETION_TO_REWARD_VERIFICATION_REPORT.md)

## CPU 修复及正式输入

本地 `main@893dd77a318cb922add1e620453fca3137e89353`，领先本地 origin/main 引用 3 个提交，暂存区为空。起点已有 Camera、Bridge、Runtime、carrier、policy 和导航改动，C3 模块、A1 收据适配、配置、测试与阶段报告尚未全部提交，另有一项 11 月 18 日旧副本删除。本轮对可执行的仓库代码只改一份 CPU 测试。生产 Runtime、独立复核器、Camera、Controller、Authority/Resolver 和 Ledger 均沿用原实现。未调整任何执行阈值、资源预算或停止条件。

原失败测试手工构造 `m2_slot_source`，缺少复核器必读的 `source_receipt`。生产 Runtime 从当前 slot 的 sample 拷贝 clock/identity，带 OUTSIDE_STEP、pending=0、当前 owner token 与 checks；有活跃控制会话时另附阶段、命令/控制器代数和加速度区间来源。NumericSourceSink 按 robot 保存前、后两笔收据，按相邻真实数值样本独立核算 FD 诊断和绑定归属。测试模拟的是该消费者的有限输入，没有活跃的控制器会话。修复复用了已有 numeric replay 使用的 CPU `receipt(self.b)` 构造器：Physics 5835 的 clock、r1 的 articulation/view identity 均取自同一 `self.b`，owner token 取模拟 tick，checks 取原规范集合。新增两个测试断言检查复核器实际收到的 identity、clock。原 forged task 仍因 lifecycle binding 不符被拒；翻转 root exceeded 标志仍因独立线性 FD 诊断不符被拒，测试显式核对了错误文本。[修复用例](../../../../../../../../source/isaaclab_tasks/test/test_cr12_demo_fd_diagnostic.py) · [CPU 收据构造器](../../../../../../../../source/isaaclab_tasks/test/test_cr12_arm_positioning_adapter.py) · [生产 Runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [独立复核器](../../../../../../../../scripts/environments/_cr12_multi_robot_numeric_review.py)

| 按顺序执行的 CPU 检查 | 实际结果 |
|---|---|
| 原失败用例单独执行 | 1 passed，0.53 s，无 skip。[原始输出](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/repro/fixture_cpu.txt) |
| A1 nearest Ledger 直接回归 | 7 passed，2.59 s，覆盖默认行为、来源、完整槽、非终态/终态、异常收尾与原返回接口。[原始输出](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/repro/a1_cpu.txt) |
| 正式 GUI 输入生成 | 读取旧 A2 的 input_command.json，只替换新的 `--cpu-input` 输出组。原 47 项全部执行，0 errors、0 failures，报告计时 162.625 s。检查期间 App 0、物理步 0；输入命令 exit 0。[实际命令](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/input_command.json) · [正式 CPU 报告](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/repro/cpu_observation.json) |

本次新运行组为 `20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward`，使用 `attempt_01`。A1 的两字段片段合入新建完整输入，formal prepare 成功后再次读回核对。最终 preflight SHA-256 为 `8a665f8e5ad9c14d3c86a01ea4ab58455c67b4965e9115a0d2e839760f726579`，实际 `profile.method=nearest`、`nearest_reward_ledger=true`。E1、两台 CR12、四任务；staggered 场景 SHA-256 为 `74cc14b45f956e8105515e3cf6526626fdcd684d4c8c51c42519482cba8910d3`。相对 11 月 14 日，场景、原目标/合法 pair/站位、几何、运动、后端、GUI 观测、资源 limits 及已安装源码/资产合同等对照通过；运行组、私有配置、诊断开关、CPU 证据和源码绑定按本次生成。历史 direct input 中 48 项当前哈希变化，新增 8 项，无历史路径遗漏。单 App、H=20580、playing ≤25624 updates / 18245 s、owned tree ≤18975 s、constructor 180 s、stage 120 updates / 120 s、closing 60 s，沿用 failed_closeout_v1 和 fixed_5s_active_scope_v1。[完整冻结配置](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/preflight.json) · [配置对照](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/repro/freeze_comparison.json) · [App 预算收据](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/repro/attempt_01_process_created.json)

## 首笔同源证据

下列序号、物理时钟和产物均属于本次 attempt。业务原点为 Physics 2。首笔从 binding 到 exact receipt 实测 1772.770 墙钟秒（29.55 分钟），11 月 14 日参考值约 28.9 分钟。[业务事件](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/demo_events.jsonl) · [首笔原始字节定位](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/repro/first_native_capture_raw_refs.json)

| 环节 | 本次 r1/t2 的原始证据 |
|---|---|
| 分配与执行 | 第 1 块 OPEN 在 Physics 1，nearest Proposal 与 Effective 均为 [1,2]，r1/t2 的 claim token 0，binding store 1→2。r1 从 Physics 2 开始 Transport，905 到站，1025 开始 Arm Positioning。本槽继续任务的 forced 行沿用原 binding。 |
| Camera 与 hold | Physics 3545 ON，3546 收到 fresh RGBA。prim 为 `/World/CR12_1/link_6/SingleViewCamera`，独立产品 `/Render/OmniverseKit/HydraTextures/CR12_R1_Capture`，source/rendering frame 3570，ReferenceTime 3570/30，rendering time 29.550002 仿真秒。owned product NEW_FRAME 在 ON 之后，SWH 匹配 ReferenceTime。序号 512886 请求 OFF，517698 已 SUCCEEDED_OFF，累计 30 次 quiet opportunity。guard 序号 517981，r1 revision 21826；完成边界记录 continuous_hold、holding 和 off_confirmed。 |
| Authority 与原奖励 | 第 298 个完整 D12 为 **(3566,3578]**，终点 29.816668 仿真秒。admitted store 299、admitted transition 296；旧 run/env/episode 内的 transition key [0,0,297]，facts token 297，Authority receipt 298。原 Ledger 的 completed_task_owners=[[2,1]]、Δ完成=1、Δt=0.1 s、team_reward=0.9996。Authority 已清除 t2 的 ownership。 |
| 交付与退役 | 原始块序号 517982，exact receipt 序号 517983。以 run/env/episode、robot/task、claim、goal/capture/attempt、transition、token 和 Authority receipt 联接；exact delivery 的确认、原 PNG 及 metadata、Camera retire、Adapter retire 按原顺序出现。离线读回 PNG，同时核对文件摘要及解码后 RGBA 像素摘要与 fresh 来源。该槽非终态，未签发 terminal ACK。 |
| 下一合法 OPEN | 第 299 块，store 300，新 Proposal 前 task state [0,1,4,0]、ownership [−1,0,−1,−1]。按 [t0,t1,t2,t3,NO_CLAIM]，r0 mask=[0,1,0,0,0]，DVM=false；r1 mask=[1,0,0,1,1]，DVM=true。t2 在两台机器人的实际动作集合均被排除，r1 仍有其他合法选择。 |

首笔请求标识以 `_e0_r1_t2_claim0_capture` 结尾。同目录保留此次捕获的 RGBA 和对应的 request、receipt、像素及文件摘要。[首笔原始 PNG](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/capture/robot_1/task_2/claim_0/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward_attempt_01_e0_r1_t2_claim0_capture/camera_rgba.png) · [首笔 metadata](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/capture/robot_1/task_2/claim_0/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward_attempt_01_e0_r1_t2_claim0_capture/metadata.json)

## 全部任务与未完成槽

| 任务 / owner | 完成块 · Physics | Authority receipt / facts token | 原 Ledger 及后继 |
|---|---|---|---|
| t2 / r1 | 298 · 3578 | 298 / 297 | +0.9996，下一 OPEN store 300 |
| t1 / r0 | 380 · 4562 | 380 / 379 | +0.9996，下一 OPEN store 383，DVM=[true,false] |
| t3 / r1 | 590 · 7082 | 590 / 589 | +0.9996，下一 OPEN store 594，两行均 forced；保存原任务状态和 mask |
| t0 / r0 | 末槽未 finalize | 无第四笔 Complete | claim token 2。Physics 7974 到站并开始定位，10494 ON、10495 有 Camera 数据。最后一笔 OFF 观测仍为 CAPTURE_CLOSING，29 次 quiet opportunity，confirmed=false。未获 exact delivery、退役或完成奖励。 |

每个已完成 D12 均以同一 run、episode/transition、token 和 Authority receipt，与 Bridge 块、admitted store、12 个逐步 Physics 边界、原 outcome 和 delivery 对账。**876 个完整块、876 笔唯一收据**；873 笔 −0.0004，3 笔 +0.9996。对三笔完成分别验证原始 PNG、fresh custody 来源、exact ACK、Camera/Adapter 退役及下一 OPEN；本次小型归约未发现键冲突、重复或遗漏。最后一个已结算块止于 Physics 10514；原计数 business_intervals=10522，较 876×12 多 10 个已记业务间隔。全局 Physics 到 10525 时回调交接未完成，不能从全局时钟差补出一笔完整业务 transition。Ledger 状态 settled=876、error=null、export_error=null，无额外奖励。终态 ACK 0、逻辑 rebuild 0，无可比较的新 generation 或 TIME_LIMIT。[原生业务快照](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/probe_result.json) · [逐槽审阅脚本](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/repro/review_nearest_rewards.py) · [审阅结果](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/repro/native_reward_review.json)

原生主错误为 `M2_HANDOFF_NOT_ESTABLISHED`，位置 `m2_current_boundary_handoff`，Physics 10525 / 87.708338 仿真秒。原预算记录在该边界选中 r0 的 ACTIVE_OFF，剩余 0 s；普通管理 watchdog 项仍为 5 s。wait_end 为 TIMEOUT，当时 pending=0、outside step，但 owner、release clock 与 current source 等交接条件未齐。与之相随的回调错误记录了 target gate 已关闭。以上定位到实际失败边界；底层时序成因未另行实验。11 月 14 日旧运行在 Physics 10526 完成第四项；这个历史事件不能补入本次运行。[末段原始定位](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/repro/last_native_boundary.json) · [历史 4/4 报告](../20261114/CR12_INITIAL_ANCHOR_TRUST_NARROWED_NATIVE_DEMO_REPORT.md)


## 资源与退出

唯一一次 App 在 19:57:52（北京时间）创建。Stage 用时 10.172 s，Playing 10525 次 outer update、7241.672 s。受管树在 21:59:16 结束，占用 7284.110 s。持有句柄记录 target PID 32212 和 conda PID 21816 均返回 0，remaining_owned_pids=[]，无强制终止请求或实际强制终止，剩余 App 配额 0。[进程句柄收尾](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/attempt_end.json)

Timeline stop 调用在单调时钟 286689.484 返回。主清理资格检查时尚未观察到所需 STOPPED 上下文，Camera release 未执行（NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE），source_exit_cleanup 为 NOT_EXECUTED。286694.796 开始调用 app.close()，随后在 286695.812 记录 STOPPED_observed 和 simulation_stopped。原始 source_STOPPED_cleanup 回调记录 owner 已不存在、probe 已封存、cleanup context 已保留。最终 result 的 simulation_stopped_event_observed=true 和 source_cleanup=OBSERVED 记录了这个较晚回调。Python 层 app.close() 返回为 UNKNOWN，物理停止沿用 STOP_UNCONFIRMED。三笔任务级 Camera retire 和这次 App 级设备清理分别计数。[关闭事件时间线](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/entry_trace.jsonl) · [主结果和清理资格](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/result.json) · [末段原始事件](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/repro/last_native_boundary.json)

正式监督器读回冻结输入，frozen_inputs_unchanged=true、source_config_unchanged=true。受管树获 CORE_NATURAL_EXIT_PASS 和 resource_closeout_pass=true。监督器及原 run 命令退出码均为 **1**，业务未完整；operator_stop 未触发。进程退出码和业务结果分别保留。[监督器结果](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/supervisor_result.json) · [原运行退出](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/run_exit.json) · [观测摘要](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/observation_summary.json)

正式独立归约用时 991.078 s（16.52 分钟），原始流单遍解码，Native 操作 0。复核执行状态 COMPLETE、错误列表为空；轨迹前缀 verified=true、complete=false。独立业务复核认定 876 块、10522 个业务间隔、任务 [1,2,3] 与三笔退役。分层结果 RAW_PREFIX=PASS、INDEPENDENT_SEMANTICS=PREFIX_ONLY、PHYSICAL_STOP=STOP_UNCONFIRMED。完整场景映射、完整独立语义、stop_and_recording、source_exit_cleanup 检查均为 false，semantic_complete=false。本报告的首笔奖励判定取自前述 Ledger 与同源事件逐槽核对。[原始流独立复核](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/m2_independent_review.json) · [正式复核检查表](../../../../../../../../logs/scan_assignment/20261121_cr12_fixed5s_handoff_s3_l2_b_a2_r1_native_nearest_reward/attempt_01/review_result.json)

## 阶段判定与后续证据

| 范围 | 等级与依据 |
|---|---|
| Fixture 与 CPU | **CPU_FIX_VERIFIED / CPU_VERIFIED**。同源收据能够被严格消费，绑定和数值负例仍被拒；单项、A1 及正式 GUI CPU 检查依次通过。 |
| A2 首笔正常完成到下一 OPEN | **NATIVE_VERIFIED**。同一真实 attempt 的 r1/t2 已贯通 fresh RGBA、Authority Complete、同槽 +0.9996、exact delivery、双退役和下一 OPEN 禁领 t2。 |
| 本次全队自然业务 | **PARTIALLY_VERIFIED，3/4**。前三笔均有独立来源；末项停在原 ACTIVE_OFF/handoff 边界。全队 SUCCESS、终态 ACK 与逻辑 rebuild 在本次未发生。末项争用或时序的底层成因为 UNKNOWN。 |
| 10/300 on-policy Native 正奖励 | **NOT_VERIFIED**。本次 policy_source=EXTERNAL_NEAREST、on_policy=false；默认 nearest facade 继续返回 reward=None，原 Ledger 作独立业务观测。Actor 采样、behavior logprob、Bounded Collector Actor 历史、Reviewed HAPPO Update 及新增训练 checkpoint 均无。L2-A 的 CPU 正奖励、C3 的 Native 训练和 checkpoint 各保留原证据等级。 |

下一步为 GPT 独立 Review 本轮收据、首笔链和末槽失败边界。若后续单独验证 10/300，仍需在同一真实 10/300 on-policy transition 对齐 Actor 行为及 logprob、完整 D12 的 Authority Complete 与正奖励、Collector 入库及对应的训练消费。本轮以原运行及离线报告结束。
