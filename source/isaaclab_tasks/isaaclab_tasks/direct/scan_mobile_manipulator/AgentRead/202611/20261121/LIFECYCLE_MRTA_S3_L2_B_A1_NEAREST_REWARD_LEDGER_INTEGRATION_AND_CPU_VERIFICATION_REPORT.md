# S3-L2-B-A1 Nearest Reward Ledger Integration and CPU Verification Report

2026-11-21 · **CPU_VERIFIED** · CPU_SYNTHETIC_PHYSICAL_FEEDBACK · 等待 GPT 独立 Review

外部 nearest 现可逐个完整 D12 取得原 `Cr12TeamRewardLedgerV1` 收据。定向 CPU 运行中，r1/t2 在第二槽完成，旧 Authority receipt 2、facts token 5、Ledger 的 0.9996、exact delivery 和下一 OPEN 的禁领状态均能对应。全队最后一项完成后，旧 generation 的奖励先于逻辑 rebuild 结算，真实 terminal ACK 可追溯到同一笔旧收据。**16 passed，26 deselected，17.40 s**。本轮 Native App 0、Native Physics 0、正式训练更新 0、Git 写操作 0。[实际 pytest 输出](../../../../../../../../logs/scan_assignment/20261121_s3_l2_b_a1_nearest_reward_cpu/cpu_tests.txt) · [实测 JSONL](../../../../../../../../logs/scan_assignment/20261121_s3_l2_b_a1_nearest_reward_cpu/cpu_synthetic_nearest_reward.jsonl)

## 1. 起点与改动

仓库 `E:/Project/IsaacLab_HARL`，`main@893dd77a318cb922add1e620453fca3137e89353`，本地领先 origin/main 3 个提交，起始暂存区为空。起点已有 Camera、Bridge、Runtime、carrier、policy 代码和导航修改，未跟踪的 C3 模块、训练配置、测试及报告，以及一项 11 月 18 日旧副本删除。A1 在该工作树上局部实施，C3 父子 checkpoint、历史尝试和报告均保留。协议继承 v0.2 的真实终态和时间预算、v0.2.1 的研究/技术规模区分、v0.3 的容量及行为来源。A1 实际最近邻实例为 E1/M2/N4。[协议 v0.2](../20261116/LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md) · [v0.2.1](../20261116/LIFECYCLE_MRTA_S3_RESEARCH_SCALE_SCOPE_AMENDMENT_V021.md) · [v0.3](../20261116/LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md) · [L2-B 设计](LIFECYCLE_MRTA_S3_L2_B_NATIVE_NORMAL_COMPLETION_AND_REWARD_VERIFICATION_DESIGN_REPORT.md)

| 生产改动 | 范围 |
|---|---|
| [Runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) | 从冻结配置顶层读取布尔值 `nearest_reward_ledger`，缺省 false。开启时，run_multi_robot_baseline 的工厂把本 attempt 的收据路径传给 Runtime 和 Bridge。已有 integrated-demo 入口及 run_shared 传递完整 frozen 对象，无须新开启动器。 |
| [Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) | 仅在显式指定收据路径时创建观测 owner；接入首槽 origin、后续 admission、finalize 后结算、下一真实 OPEN、终态历史及既有异常收尾。原 Facade 返回值保持 reward=None。 |
| [nearest 收据适配](../../../../../../../../scripts/environments/_cr12_nearest_reward.py) | 一个 Bridge 持有一个原 Ledger，使用其 run_instance_id 与 domain.current_read_port。此模块保存原 admission/receipt，输出小型 JSONL 及导出状态；原奖励算法、Authority 和相机代码均无改动。 |
| [下次 Native 配置片段](../../../../../../../../scripts/environments/configs/cr12_staggered_nearest_reward_observation_v1.json) | 为新 attempt 的现有 staggered preflight 提供场景选择和观测开关。任务、相机及资源参数继续从完整原合同取得。 |

测试侧仅给现有 shared camera fixture 增加可选输出路径，并新增一份定向用例。默认关闭时不创建 Ledger、不写 sidecar、不增加业务事件；开关两侧的两槽 CPU 对照逐项核对 Proposal、Effective、合法 mask、Authority outcome 的业务字段、Camera/Bridge 事件序列、全部计数及 reward=None。两个独立运行域各有自己的事实 token。[Fixture](../../../../../../../../source/isaaclab_tasks/test/test_cr12_shared_requests_camera.py) · [A1 测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_nearest_reward_observation.py)

## 2. 业务收据如何产生

1. **划定原业务起点。** 第一次 `begin_block` 可以先做 Proposal、原 Resolver 和 Claim。直到 `set_business_origin` 建立真实业务时钟，才把 `_admission.admitted_publication` 与真实 physics_step_before 交给原 Ledger。后续 `begin_block` 在获得 Facade 新 pending 的原 admission 后登记。CPU 首 OPEN 在 Physics 1，实际首槽只计算 (3,15]。每个后续槽沿前一真实边界继续，无附加 tick、app.update 或 transition。[Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py)
2. **结算。** 完整 D12 经既有物理/Camera 检查和 completion_guard，Adapter 取原 custody、建报告，Authority `finalize_execution_transition` 发布。离开 guard 后、交付 ACK 前，业务 owner 将保留的 admission、原 outcome 对象与真实末步交给 `complete_transition`。原 Ledger 检查 domain、当前已发布 result、代数、owner 与完成事件，按 transition 与每 Episode/task 去重，计算 `ΔN_AuthorityComplete − 0.004 × Δτ_seconds`。正负槽均走同一接口。每个正常 receipt 持有原 result 和 admitted publication 引用。[原 Ledger](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_learning_contract.py)
3. **交付与退役。** 沿原 `ack_authority_deliveries → on_delivery → Camera.retire → Adapter.retire_request` 取证。交付收据中的 binding、claim token、capture/goal/attempt、pending.custody 与 Authority result 的对象身份仍由原 Adapter 持有。真实 Native 的原图保存仍属于原 on_delivery 路径。测试用同一 result/receipt id/token 对账，验证归档 custody 与交付对象相同。原图回调若在 Authority 之后失败，已结算奖励和已发 exact receipt 留存，两项 retire 与后续 OPEN 均不会凭空出现。[Adapter](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_execution_adapter.py) · [Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py)
4. **非终态与全队终态。** 非终态槽按原路径 `finish_pending_step`；下一次合法 `begin_block` 取出原 bundle，在求新 Proposal 前输出 source_publication 的版本、任务状态、ownership、DVM 与完整合法 mask。实际机器人/任务 ID 列表来自本场景，无 capacity padding。SUCCESS 时先结算旧 outcome、交付并退役，再按原路径 rebuild、由 Facade 完成 terminal history/ACK。从这个旧 historical row 复制终态任务状态及 published store version。终态不登记待观察 OPEN，不能用新 generation 的 AVAILABLE 代替旧终态。[Facade](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_event_runtime_facade.py) · [收据适配](../../../../../../../../scripts/environments/_cr12_nearest_reward.py)

每个启用的 attempt 在自身目录写 `nearest_reward.jsonl`。首行 `source` 含 run、attempt、scenario 文件及有序 goal 摘要、实际 robot/task IDs、`policy_source=EXTERNAL_NEAREST` 与 `on_policy=false`。每个 `reward` 的稳定连接键为 run、(env, episode, transition)、facts_consume_token 和 authority_receipt_id，另存 block_index、admitted store version、物理双端、Δ秒、(task,owner) 和团队奖励。用该键连接原 `m2_block_complete` 与 exact receipt，再以 binding/claim/capture 关联 `m2_binding`、Camera 元数据、原图、`m2_camera_retired` 和 `m2_adapter_retired`。这样能跨多个 D12 追溯当初的 Claim，无须复制像素或控制轨迹。收据号码只在相应来源内解释。

sidecar 首次以排他创建打开，此后每条记录均写入并关闭文件。导出错误记入 `business.nearest_reward.export_error`，账本可继续结算，原业务仍可交付和退役；原 Ledger 拒绝来源时保留 `error`，停止该观测链继续签发收据。原业务失败时，尚未结算的 admission 调用原 abort，只记录实际末步和原因。sidecar 缺行、失败或者进程异常退出而未得到最终 summary，按已落盘事实报告部分证据。新增研究或执行硬约束为 0。nearest 不产生 behavior logprob、Collector 或 Reviewed Update；训练、冻结学习策略与业务观测所有权隔离。

## 3. CPU 实测

以下四槽来自同一个 staggered CPU 集成用例。真实软件 Camera FSM 消费测试设备给出的模拟 RGBA，运输、曝光与关节运动的 Native 可行性不在本次结果内。[实测原始收据](../../../../../../../../logs/scan_assignment/20261121_s3_l2_b_a1_nearest_reward_cpu/cpu_synthetic_nearest_reward.jsonl)

| Physics | Authority receipt / facts token | 完成 | 原团队奖励 | 后继证据 |
|---|---|---|---:|---|
| (3,15] | 1 / 4 | 无，r1 持有 t2 | −0.0004 | 次槽保持同一原 binding |
| (15,27] | 2 / 5 | r1/t2 首次完成，非终态 | 0.9996 | 交付、Camera/Adapter 各退役一次。下一 OPEN store 4，t2 状态 4（COMPLETED）、owner −1；r0 forced，r1 可决策，两行均无法领取 t2。terminal ACK 0 |
| (27,39] | 3 / 6 | r0/t1、r1/t3 同槽完成 | 1.9996 | 下一 OPEN store 6，两个真实行均可决策，三个完成任务的原状态和 mask 可回看 |
| (39,51] | 4 / 7 | r0/t0，全队 SUCCESS | 0.9996 | 旧终态 published store 8，四任务状态 [4,4,4,4]、owners 全 −1。terminal ACK 1，逻辑 rebuild 1，旧 episode_generation 0，新 generation 1，无伪造 next_open |

**本轮 7 项 A1 用例和 9 项 L2-A 直接回归全部通过。** 包括开关对照、配置片段经 integrated child 使用的 run_shared 到 Runtime 工厂的 CPU 路由、四槽集成、重复结算与外域 admission 拒绝、部分槽 abort、导出失败时业务继续，以及 on_delivery 异常时保留已提交事实。真实对象测试在 exact ACK 入口验证同一原 result/原 admission，此时 sidecar 已落盘；在 SUCCESS rebuild 入口验证账本已经结算、四项退役已完成。部分槽用例第二槽只走 (15,19]，账本只保留首个完整槽。L2-A 的独立 10/300 CPU Actor 回归仍由自己的采样与 Collector 驱动至 S10；这次 CPU 回归的更新与 nearest 完全独立。[测试源码](../../../../../../../../source/isaaclab_tasks/test/test_cr12_nearest_reward_observation.py) · [完整命令与输出](../../../../../../../../logs/scan_assignment/20261121_s3_l2_b_a1_nearest_reward_cpu/cpu_tests.txt)

开发中两处测例修正均已复测：两个独立域不能直接比较绝对 facts token，对照改为比较业务字段并在单域内严格核对 token；Native 构造边界的 stub 补齐原 runner 收尾读取的 frozen_policy 字段。最终结果来自完整的同一次定向 pytest 运行。

## 4. 下一次 Native 准备与证据分级

使用新的 attempt 和当前工作树生成原完整 preflight；在冻结前合并上述两字段配置片段，原 profile.method 为 nearest。该片段通过现有 prepare 路径随 frozen 配置传入 child，不能独立用作完整 preflight。沿原来源绑定记录本次实际使用的 Bridge、Runtime、收据适配和输入摘要。A1 只验证到配置传递和 CPU 业务链，未为新 Native attempt 执行 prepare 或启动 App。后续授权需涵盖原 GUI/D3D12 staggered 场景自然收尾，保留原合法 pair、station、任务、Camera、controller、0.035 rad 保护与资源合同。[配置片段](../../../../../../../../scripts/environments/configs/cr12_staggered_nearest_reward_observation_v1.json) · [历史 preflight](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/preflight.json)

历史 r1/t2 在 Physics 3578、仿真 29.816668 秒、第 298 个 D12 获得 receipt 298；binding 至首笔约 **28.9 分钟墙钟**。历史 4/4 所属进程约 108.4 分钟，独立归约约 16.2 分钟，两者约 **2.08 小时**，原始 trace 约 6.73 GB。首笔时间只用于排期。下一次保留原单 App、H=20,580 业务间隔、playing ≤25,624 updates / 18,245 s、owned tree ≤18,975 s、constructor 180 s、stage 120 updates / 120 s、closing 60 s，沿既有 failed_closeout_v1 / fixed_5s_active_scope_v1。首笔之后继续原自然结束流程。近邻采集 K 不适用，训练更新预算为 0。[历史四任务报告](../20261114/CR12_INITIAL_ANCHOR_TRUST_NARROWED_NATIVE_DEMO_REPORT.md) · [任务定位](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/evaluation_tasks.csv)

| 等级 | 当前结论 |
|---|---|
| IMPLEMENTED / CPU_VERIFIED | 可选业务 Ledger、完整 D12 收据、exact delivery/退役关联、非终态下一 OPEN、旧终态历史及异常处理，均已在上述范围验证。 |
| NATIVE_VERIFIED（历史） | 11 月 14 日 nearest 真实 4/4；R2 与 C3-C-C 的 10/300 技术短训及跨 Actual 优化续接有各自原报告。 |
| PARTIALLY_VERIFIED | 新配置从 runner 通往 Runtime 工厂已做 CPU 检查；SDK 构造、真实 Native 回调及长运行由后续尝试取证。 |
| NOT_VERIFIED | 同一次真实 Native fresh RGBA → Authority Complete → 原 D12 正奖 → exact delivery/两项退役 → 下一 OPEN 的全链；HAPPO Native 正完成奖励另属方案 B。 |
| KNOWN_BLOCKER / UNKNOWN | 本轮定向范围内未发现未解决的生产接口阻塞。当前工作树能否重现历史首笔、实际墙钟、长程图形反馈与退出状态均未知。 |

**停止点。** A1 可提交 GPT 独立 Review。下一次 Native 的最小验收是一笔真实非终态 fresh RGBA，其原 Authority/交付/退役与同槽正奖励同源，并在下一合法 OPEN 看到该任务从可领取集合排除。保留自然终态和资源收尾的实际记录。A2 的实施与 App 运行需单独授权。

辅助证据包括 [A1 CPU 收据](../../../../../../../../logs/scan_assignment/20261121_s3_l2_b_a1_nearest_reward_cpu/cpu_synthetic_nearest_reward.jsonl)、[pytest 记录](../../../../../../../../logs/scan_assignment/20261121_s3_l2_b_a1_nearest_reward_cpu/cpu_tests.txt)、[L2-A 报告](LIFECYCLE_MRTA_S3_L2_A_NORMAL_TASK_COMPLETION_AND_LEARNING_REWARD_INTEGRATION_REPORT.md)、[R2 原报告](LIFECYCLE_MRTA_S3_C3_C_B_R2_STAGE_BOUNDARY_OBSERVATION_AND_NATIVE_TRAINING_RETEST_REPORT.md) 和 [C3-C-C 原报告](LIFECYCLE_MRTA_S3_C3_C_C_NATIVE_CHECKPOINT_RESUME_AND_CROSS_ACTUAL_CONTINUATION_REPORT.md)。
