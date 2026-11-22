# S3-C3-C Formal-capacity and M3/N50 Native Training Readiness Design Report

2026-11-21 · **DESIGN / READ-ONLY AUDIT，等待 GPT 独立 Review。**

**建议将 10/300 列为正式统一容量的首选候选，保留冻结决定。** 它覆盖研究起点 M3/N50，并为后续更大的同模型实例保留空间。已有 10/300 CPU 模型构造、跨实际规模推理/历史，以及 M3/N50 原生探针分配的证据。当前缺口集中在正式实例的允许 Pair 与站位、训练入口选择和完整优化状态恢复。正式容量下的更新峰值与持续吞吐仍未知。R1 两次原生更新有效，第六槽后的 strict 保存符合 R3-C。

## 1. 基线与核查口径

工作树 `E:\Project\IsaacLab_HARL`，`main`，HEAD `893dd77a318cb922add1e620453fca3137e89353`，领先本地 origin/main 引用 3 个提交，索引为空。以当前工作树为准：既存修改包括 Bridge、Runtime、Handoff、两个 carrier 入口和两份导航，既存未跟踪项包括两个训练模块、原生短测脚本、两份测试及 C3-A/B/B-R1 报告；11 月 18 日一份诊断报告副本已在工作树删除。本轮仅新增本文并前插导航。读取本机 checkpoint 使用 CPU、只读加载 continuation payload；另做整数尺寸复算和实例配置计数。直接导入任务包的首次形状检查因包初始化引用 `omni.kit.app` 结束，改从源码维度公式复算并与历史实际构造对照。没有启动 App、训练或生成视点。

v0.2 确定完整 D12、原 Authority、人工 Horizon、pre-reset bootstrap、固定 K、时间与完成奖励及冻结评估；v0.2.1 确定正式起点 E1/M3/N50；v0.3 确定**固定容量、独立 Actors、集中 Critic、显式 Robot-valid/Task-valid 和同容量 checkpoint 跨实际规模持续优化**。任务所有权及控制消费 Effective Assignment，Actor 只在合法 DVM 行采样，其他业务行仍供 Critic 使用。可分 App 开始新物理 Episode，保留优化连续性。实际后续规模矩阵、候选最大容量、正式 H/K、种子与云资源尚待决定。[v0.2](../20261116/LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md) · [v0.2.1](../20261116/LIFECYCLE_MRTA_S3_RESEARCH_SCALE_SCOPE_AMENDMENT_V021.md) · [v0.3 §§7–9](../20261116/LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md)

C3-A 的证据是 CPU 连续训练，C3-B 首次 Headless 尝试在 Camera 导入时停止，B-R1 已在容量 4/8、M2/N4 上完成 6 槽、72 业务步、3 次换域、2 次 Reviewed 更新，获得了跨 K 的两条活跃 Binding 与两类 checkpoint。B-R1 的全部三个终态均为 TIME_LIMIT。历史演示中的 fresh RGBA 或 Complete 归属各自实例；B-R1 与 C2 的前缀均不能替代正式 M3/N50 的完成结果。[C3-A](../20261121/LIFECYCLE_MRTA_S3_C3_A_BOUNDED_CONTINUOUS_TRAINING_DRIVER_CPU_INTEGRATION_REPORT.md) · [C3-B 原始失败](../20261121/LIFECYCLE_MRTA_S3_C3_B_BOUNDED_HAPPO_NATIVE_CONTINUOUS_TRAINING_INTEGRATION_REPORT.md) · [C3-B-R1 原生通过](../20261121/LIFECYCLE_MRTA_S3_C3_B_R1_HEADLESS_CAMERA_EXTENSION_REPAIR_AND_NATIVE_RETEST_REPORT.md)

## 2. 容量、存储和资源

R1 当前实际采用显式追加 validity 的版本。设容量为 m/n。Actor 输入宽度 A=5mn+25m+15n+1，Critic 输入宽度 C=A−m；每个 Actor 输出 n+1 个离散动作，Critic 输出一个值。原非循环 FP32 MLP 为两层 256，含输入及隐藏 LayerNorm；单网络参数 P(d,o)=258d+67072+257o，总参数 P=m·P(A,n+1)+P(C,1)。下表单位 MiB=2²⁰ bytes。每行 Actor 数等于 m；梯度列按所有参数均有 FP32 梯度，Adam 两矩列按全部参数均有历史步。[R1 实际维度](../../../assignment_bounded_policy_representation.py) · [R2 工厂](../../../assignment_bounded_policy_models.py) · [实际参数计数](../20261116/LIFECYCLE_MRTA_S3_C0_R2_BOUNDED_MODEL_ACTION_CODEC_IMPLEMENTATION_REPORT.md)

| 容量 | A / C / 动作 | 单 Actor / Critic 参数 | 总参数 | 权重 / 梯度 / Adam 两矩（MiB） | checkpoint 权重+两矩上界主项（MiB） |
|---|---|---:|---:|---:|---:|
| 4/8，现有试点 | 381 / 377 / 9 | 167,683 / 164,595 | 835,327 | 3.19 / 3.19 / 6.37 | 9.56 |
| 3/50，仅覆盖起点 | 1576 / 1573 / 51 | 486,787 / 473,163 | 1,933,524 | 7.38 / 7.38 / 14.75 | 22.13 |
| 5/100，缩小研究上限的备选 | 4126 / 4121 / 101 | 1,157,537 / 1,130,547 | 6,918,232 | 26.39 / 26.39 / 52.78 | 79.17 |
| **10/300，首选候选** | **19751 / 19741 / 301** | **5,240,187 / 5,160,507** | **57,562,377** | **219.58 / 219.58 / 439.17** | **658.75** |

**STATICALLY_DERIVED。** 权重、梯度与两矩分别为 4P、4P、8P bytes。ValueNorm(1) 的三个 FP32 状态另计 12 bytes。10/300 全部活跃过时，上述训练常驻张量主项合计 878.33 MiB；若仅前 3 个 Actor 和 Critic 曾更新，checkpoint 权重加实际两矩主项约 378.89 MiB。各 Actor 都有权重，未更新的 Adam 可为空；序列化、step、RNG、provenance 和原子保存空间另计。4/8 实际两目录大小分别为 7,410,898 与 7,410,962 bytes，来自本机原生短测产物的离线文件求和。

**固定 E/K 的 Collector。** 按 R3-A 当前直接分配的 Actor/EP Critic 张量（含 Critic RNN 占位、timeout、ready/written 位）计，单个 Actor 为 `E[(K+1)(4A+4(n+1)+5)+21K]` bytes；集中 Critic 为 `E[(K+1)(4C+4×256+16)+18K]+K` bytes。E 为并行环境数，末项为按时间的 written 标志。下表为 E=1 的算术示例，含 m 份 Actor、一份 Critic。K 是完整 D12 数。[R3-A 存储源码](../../../assignment_bounded_policy_history.py) · [EP 终态字段](../../../assignment_event_critic_buffer.py)

| 容量 | K=3（MiB） | K=128（MiB） | K=256（MiB） |
|---|---:|---:|---:|
| 4/8 | 0.034 | 1.096 | 2.184 |
| 3/50 | 0.103 | 3.316 | 6.606 |
| 5/100 | 0.390 | 12.575 | 25.052 |
| 10/300 | 3.366 | 108.552 | 216.262 |

完整 Rollout 还保留每槽 current/next decision、capacity 观察与 mask、actual snapshot、映射、effective/ledger/terminal 和历史身份，部分对象交叉引用。R3-B 按历史行重评、冻结输入、复制 Critic 训练切片、构造顺序 factor、做状态指纹/突变归因；前一 rollout、下一 rollout 及历史引用可能重叠存活。加载/原子保存还涉及读回、rollback 和磁盘 staging。物理端另有 USD/碰撞网格、articulations、PhysX、RTX、每台实际机器人独立 render product 和 annotators。物理资源随**实际**规模与并发采集变化；填充的 7 个 Actor 槽不会创建额外相机。[R3-B 更新与复制](../../../assignment_bounded_policy_update.py) · [Host 留存与写盘](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py)

| 证据级别 | 已知量与可作出的决定 |
|---|---|
| CPU_MEASURED | R2 实际建立 10/300 的 57,562,377 参数模型，M3/N50 和 M5/N100 共用模型；R3-A 的 K4 混合实际实例历史通过。R3-B 的真实 backward/Adam、R3-C 跨进程续训使用较小容量。不能外推 10/300 完整更新峰值。[R1](../20261116/LIFECYCLE_MRTA_S3_C0_R1_CAPACITY_IDENTITY_VALIDITY_IMPLEMENTATION_REPORT.md) · [R3-A](../20261116/LIFECYCLE_MRTA_S3_C0_R3A_BOUNDED_COLLECTOR_HISTORY_IMPLEMENTATION_REPORT.md) · [R3-B](../20261116/LIFECYCLE_MRTA_S3_C0_R3B_BOUNDED_RETURNS_REVIEWED_HAPPO_IMPLEMENTATION_REPORT.md) |
| NATIVE_MEASURED | N19 的实际 10/300、M3/N50 **探针**分配了 K=2059 的 92 个数组字段，共 **1,817,667,551 逻辑 bytes**，与上述公式一致；334 槽实际有数据。该数只算数组，训练更新 0。原 raw 约 4.06 GB，说明长窗日志也是实际成本。B-R1 的 167.469 秒覆盖启动、四个小 Stage、两更新和退出，不能换算为 N50 稳态吞吐。[N19 §5](../20261120/LIFECYCLE_MRTA_S3_C2_N19_LONG_RUN_WALL_BUDGET_AND_FIRST_REQUEST_NATIVE_RETEST_REPORT.md) · [B-R1](../20261121/LIFECYCLE_MRTA_S3_C3_B_R1_HEADLESS_CAMERA_EXTENSION_REPAIR_AND_NATIVE_RETEST_REPORT.md) |
| UNKNOWN | 本地 RTX 4060 Ti 8 GB / RAM 32 GB 下，10/300 **更新时**的进程树峰值、显存峰值、长 K 的对象驻留和多相机吞吐均未测。现有 R3-B rollout 和 R3-C checkpoint 要求 CPU 模型；GPU 用于仿真/渲染，不能把以上 CPU 张量总量直接扣减 8 GB 显存。云端硬件、可用 RAM、后端与持续成本未验证。[CPU learner 条件](../../../assignment_bounded_policy_returns.py) · [CPU checkpoint 合同](../../../assignment_bounded_policy_checkpoint.py) |

**冻结建议。** 若后续研究范围需要覆盖至 10/300，保留该首选，在代表性更新和云端目标环境取得 RAM/显存峰值、D12/s、update 时间及 checkpoint I/O 后再冻结。5/100 仅适用于审阅后确认最大实际规模落在该范围的研究；3/50 只适合作起点成本对照。超容量意味着新的输入、头、Actor 数和 optimizer 身份，需要另建并训练模型。云服务器可先沿用 CPU learner + GPU Native；若另选 CUDA learner 或 Linux 取代 Windows D3D12/WindowsJob，需要分别验证设备、RNG/恢复和启动监督适配。暂缓张量去重、缓存和加速器移植，按实测瓶颈决定。

## 3. M3/N50 接线差异，沿一次真实决策读取

| 接口 | 当前等级与实证范围 | 正式接入的最小差异 |
|---|---|---|
| 1. Taskset / CSV / scene identity | IMPLEMENTED；C2 的 50 项 ID 为 0–49，有序 6DoF pose、m/WXYZ、CSV 与规范 taskset 分别校验。源 CSV SHA-256 前缀 f18ee898395e，规范 taskset 为 5a50a0ff533e，controlled 场景文件为 380b207402cd。 | 复用原 50 行和注册。正式 manifest 分列规范 taskset、执行场景、资产/碰撞、站位与 Pair 版本。当前 C3-B 把 scenario.file_sha256 传作 taskset_id，变更站位会改变这一标识；正式训练应同时保存两层来源。[输入编译](../../../../../../../../scripts/environments/_cr12_scan_task_input.py) · [探针配置](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_controlled_first_requests_v1.json) |
| 2. 三机原生 Stage | NATIVE_VERIFIED（C2 前缀）。Stage、3 套 articulation/控制回读、Camera/product 与工件已有实际运行。 | 重用原 Stage 构造。现有 scene 以 probe_only 决定加载工件或 demo surfaces，拓扑碰撞计数也读此 flag；精细碰撞配置按 scene ID 选取。应按正式 Layout-B 几何身份选择它们。仅把 probe_only 设为 false 会改变场景。[Stage 分支](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) · [工件](../../../../../../../../scripts/environments/_cr12_layout_b_workpiece.py) |
| 3. Robot/Task 顺序 | CPU_VERIFIED（R1/R2 跨实际规模），NATIVE_VERIFIED（C2 三机探针）。Bridge 从 scenario 获取 M/N 并生成有序 cr12_0..2、0..49；BoundedTrainingEpisode.lift 逐槽投影。 | 传完整 scenario，避免旧无参 M2/N4 fallback，声明稳定的 robot slot 含义；保存 taskset、mapping、run/Episode namespace 和对照表。源文件中“两机器人”字样的诊断标签应随正式来源校正。[Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [Episode.lift](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py) |
| 4. 静态 Pair / station | MISSING（正式集合）。LayoutBScenario 明确要求 formal_static_feasibility=null，仅把 probe_requests 编入 _pairs。 | 由批准的场景版本提供有依据的 allowed set 及每个纳入 Pair 的 station/执行来源。复用 complete_allowed_set 编译器；只在显式定义的实验工作域内解释其 false 值。[探针授权](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py) |
| 5. 路径/可行性输入 | PARTIALLY_VERIFIED。assignment_problem 从原生 AGV/link_6 回读得到 Scanner 位姿，cost_matrix 为 Scanner 到目标的 WORLD 三维欧氏距离（m）；feasible_mask 来自 legal_pair。 | 可保留该代价作为公开一致的决策特征。另从实际 carrier 轨迹统计执行路程/运输时间；如论文要求规划可通行路径长度，需提供指定规划来源、当前位置到配对站位的代价及版本。首程直线筛选、Scanner 欧氏距离和执行轨迹是三种不同量。[实际问题构造](../../../../../../../../scripts/environments/_cr12_multi_robot_fixture.py) |
| 6. Camera/Scanner 与回执 | IMPLEMENTED；成像注册与 CPU 回算有据，C2 有实际装置与定位前缀；正式 N50 fresh RGBA→有效 Complete 为 UNKNOWN。 | 原 OBJ 按历史变换一次装入，CSV 已在米制生成 world；保留 T_WF=T_VC=I、按安装外参反求执行 Scanner/EE。保留每机 owner、fresh frame、原有交付/retire 来源。[C2 输入与坐标](../20261116/LIFECYCLE_MRTA_S3_C2_M3N50_NATIVE_SCENE_EXECUTION_INTEGRATION_REPORT.md) |
| 7. Authority / Resolver / Effective | NATIVE_VERIFIED（C2 claim/运输及 B-R1 持有），正式实例失败后 Release/Reassign 为 UNKNOWN。 | 原 Facade、Adapter、真实 claim/continue 与冲突仲裁可复用。只在实际执行合同能给出合法归因时产生 failed-pair/Release；由后续合法 OPEN 再分配。需要该机制的论文实验单列，避免从异常日志造业务终态。 |
| 8. 容量 Observation / Action | CPU_VERIFIED，且 C2 用 10/300 做过原生推理。实际 NO_CLAIM=N_actual 与策略 NO_CLAIM=N_max 由 codec 转换，padding 不形成实际提案，actual 归一化及历史 mask 保持。 | 不改数学或网络。训练须选择同一容量 schema 的随机行为策略；C2 Probe 的 deterministic、全新未训练模型不充当训练行为来源。[采样与 codec](../../../assignment_bounded_policy_actions.py) · [探针所有者](../../../../../../../../scripts/environments/_cr12_layout_b_collection.py) |
| 9. D12 / Reward / Collector | NATIVE_VERIFIED（C2 探针前缀；B-R1 闭合训练限 M2）。N19 为 334 个完整 D12/Reward/Collector 加 8 个 partial intervals，更新 0。 | 正式 mode 只让 C3-A Episode 拥有 solver/collection/ledger；Bridge 当前在 probe_only 时先装 LayoutBProbeCollection，C3-A 会拒绝重复 owner。移除这一冲突的来源，保持 probe 独立、每个真实末槽与唯一收据只提交一次，K 从 learner 读取。 |
| 10. Driver / Reset / Update | IMPLEMENTED；M2/N4 NATIVE_VERIFIED；M3/N50 连续 K、换代及更新为 UNKNOWN。 | 短测入口硬编码 selection、4/8、H24、K3、两次更新、日程 8、seed；审计摘要还以最近 3 槽切片。用同一运行配置贯穿 supervisor/child、模型、buffer、审核分组及输出，H 与 K 各自独立。注册正式 scenario/profile、适用的 per-request/多次任务预算。复用真实 D12 pump、暂停及原清理后新 Stage 的 Host；保留由场景身份决定的资源复用，探针三首请求完成分支不得结束正式 Episode。[实际入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [Runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [C1 末槽](../20261116/LIFECYCLE_MRTA_S3_C1_NATIVE_HORIZON_LAST_SLOT_IMPLEMENTATION_REPORT.md) |
| 11. R3-C / 冻结评估 | R3-C 保存已在 B-R1 NATIVE_VERIFIED，跨进程加载 CPU_VERIFIED。Native resume 与正式容量冻结评估入口 MISSING。 | 加载见 §5。R2 采样已支持 deterministic；正式评估需按同一 schema 载入冻结模型，零优化，确定性主评估与辅助随机分开。旧 frozen_W1 和统计器的 C==4、除以 4、range(2)、mask[:4] 需换为实际 M/N。[旧 W1](../../../../../../../../scripts/environments/_cr12_shared_frozen_policy.py) · [指标归约](../../../../../../../../scripts/environments/_cr12_shared_evaluation.py) · [流式指标](../../../../../../../../scripts/environments/_cr12_shared_evaluation_stream.py) |

正式 profile 同时需要在 `current_contract` 与场景 identity 重建入口登记；`require_scenario` 对类型有明确分派。核对 `LayoutBExecutionContract.METHOD='bounded_probe'`、一次请求限额、三条固定路线预算及 `probe_completion` 的消费者；这些是有限探针的工程合同。正式 profile 应按批准的执行窗口与允许路线使用原业务条件，不继承一次首请求就结束的限制。原基线/探针配置保留独立入口。[合同选择](../../../../../../../../scripts/environments/_cr12_demo_spec.py) · [探针预算](../../../../../../../../scripts/environments/_cr12_layout_b_profile.py) · [身份重建](../../../../../../../../scripts/environments/_cr12_shared_task_scenario.py)

## 4. 合法输入与 50 项任务的可完成性

直接统计当前 controlled 配置的 150 项 pair_evidence：49 个 SUPPORTED_CANDIDATE、101 个 UNDETERMINED、0 个 EVIDENCED_INFEASIBLE。三机候选数为 20/17/12，覆盖 48 个任务；只有 t2 有两条几何候选，其余有候选的 47 项各一条。**t23、t43 没有通过该初始直线粗筛的候选；t29 仅 r1 是几何候选。** 这些数来自初始路线、站位与包围体筛选。几何候选未给出全臂连续轨迹、不同任务间转场、碰撞可行 IK 分支、稳定采集和完成；本实例全部 50 项均缺原生 Complete。一台机器人可能成为若干任务的唯一获准执行者，因此单次 pair 拒绝的后果取决于替代路径和正式集合。[Layout-B 设计](../20261116/LIFECYCLE_MRTA_S3_C2_M3N50_THREE_ROBOT_LAYOUT_STATION_DESIGN_REVIEW.md) · [站位与首请求候选修订](../20261119/LIFECYCLE_MRTA_S3_C2_N14_CARRIER_REVIEW_AND_FIRST_REQUEST_RESELECTION_REPORT.md)

- **已有实证。** N15 把受控站位/分支及预算接入首请求；N16 三机现场完成 201 槽，先受 wall/handoff 阻断；N17–N18 查明开销并复用冻结场景。N19 中 r0/t0、r1/t29 已运输、到站并进入定位，r2/t2 仍在运输。Physics4018 的 r1/t29 joint_3 候选误差为 0.035360391966 rad，原 0.035 rad 检查拒绝，采集/Complete/retire 为 0。N19 raw 子项 physics/business 有前缀证据，总 reviewer 当时因 wall 算术返回 false；N20 修正审阅/收尾覆盖。N21–N24 的回读、观测修复及离线对照，N25–N27 的单机与重力比较，N28–N31 的日志修复、高构型再现与对齐，均未给出 N50 成功任务或唯一物理根因。[N15](../20261119/LIFECYCLE_MRTA_S3_C2_N15_CONTROL_STATION_BUDGET_INTEGRATION_REPORT.md) · [N16](../20261119/LIFECYCLE_MRTA_S3_C2_N16_CONTROLLED_FIRST_REQUESTS_NATIVE_RETEST_REPORT.md) · [N18](../20261119/LIFECYCLE_MRTA_S3_C2_N18_FROZEN_SCENARIO_REUSE_AND_SHORT_NATIVE_TIMING_REPORT.md) · [N19](../20261120/LIFECYCLE_MRTA_S3_C2_N19_LONG_RUN_WALL_BUDGET_AND_FIRST_REQUEST_NATIVE_RETEST_REPORT.md) · [N20](../20261120/LIFECYCLE_MRTA_S3_C2_N20_JOINT_TRACKING_REVIEWER_AND_PROBE_CLOSEOUT_REPORT.md) · [N31](../20261120/LIFECYCLE_MRTA_S3_C2_N31_HIGH_CONFIGURATION_RESPONSE_ALIGNMENT_AND_SIDECAR_REPAIR_REPORT.md)
- **正式静态可行性的定义需事先声明。** 对给定 taskset、工作域、站位/路线与控制合同，允许指派的 Pair 应有可追溯的几何、IK/关节域、进退与转场及所需采集位姿依据。可将研究实例有意限定在有依据的操作范围内，明确未知项的证据状态、排除范围及其对难度/冲突/冗余度的影响。正常实例须能说明每项 required task 至少有一条理论可执行路径，且这些路径在共享资源和排序下能组成可行的任务安排；无需现场穷尽 150 对。当前 49 个候选无法直接编成这样的正式矩阵。若无法覆盖，报告“实例待定”，保留诊断轨迹，分开统计正常训练与失败压力场景。
- **最小局部候选。** 保持原 CSV、任务号、期望 Camera 位姿和 0.035 rad 条件。优先对 t23/t43 比较替代站位或可绕行进路；对 t29 优先比较同一成像目标下的替代 station yaw/xy 或现有 IK 多解中的另一分支，另可核查其他机器人的几何候选。改变站位/分支会改变运输代价、关节负载、扫掠及邻机干涉，须在新场景版本验证后由所有方法共同使用。能修正此次高构型风险的方案目前为 UNKNOWN。已有运行中的拒绝不能直接写成永久不可行、失败释放或另一台机器人完成。
- **冻结用于比较的实例。** 对齐任务顺序与哈希、frame/外参/工件放置、机器人顺序/初态、允许 Pair 与 station/路线/分支、cost 语义、控制与采集合同、H/评估窗口、实例和策略种子。学习法与 baseline 用同一实际实例和执行层。记录 Claim/Continue/Complete、失败来源、合法 Release 及后续 Effective Assignment，评估完成率、成功 makespan（未完成删失）及共同 Horizon 的完成曲线 AUC；只有时间惩罚的轨迹可用于验证训练链，不能证明有效的学习信号或论文增益。

## 5. strict_boundary 的 E2/E3 定向审计

只读核对 R1 checkpoint_2 的 manifest、semantic_config、progression、continuation/state.pt，以及 training.json 和 E3/result.json。**strict 与 E3 初态一致，无需修正旧 checkpoint 或已完成的更新。**

| 证据位置 | 实际字段与解释 |
|---|---|
| 最后消费的业务来源 | 第六槽唯一键以 `episode_002,0,0,1` 结束。E2 的 reason=3（TIME_LIMIT）、ACK=1，bootstrap 为 TIME_LIMIT_PRE_RESET_ACTUAL_V2，保留 143 维 actual sidecar。strict 资格来自该已提交终态。 |
| 当前物理/决策来源 | 同一 App 已建立 E3（Stage 9223138），取得初始 publication/可决策的 OPEN window view，保留下一决策输入。E3 初始化 Physics=1，业务 Physics=0、decisions=0、bind=0、完整 D12=0；没有调用首个业务 OPEN 分派、采样或消费 E3 transition。其初态作为上一槽的 next decision 入库。 |
| 实际保存的元数据 | 外层 checkpoint_manifest 是组件/哈希清单，源身份在其覆盖的 continuation/state.pt。last_consumed_rollout、actual_instances 最后一行属于 E2。final_source.instance_id 属于 E3，transition_generations=(-1,)；episode_active=[False]，completed_episodes=3、consumed_d12=6、restart_count=0，kind=strict_boundary。 |
| 保存资格与恢复 | R3-C update 用**最后消费槽**的 reason==NONE 计算 episode_active，另外以 history._current 取 final_source；save 要求已消费完整 rollout、S10 quiescent、无 poison 和可用资格。恢复后 load 设置 needs_restart；Driver 要求新 namespace，begin_rollout 要求 transition_generation=-1，按旧 active 位统计中断。这里恢复记录优化 restart，interrupted 增量 0，不生成 reward/terminal。E3 已物理存在与 learner 尚无 E3 在途业务可以同时成立。 |

第一个 checkpoint 可交叉验证：末槽是 E1 普通槽，episode_active=[True]，保存 optimization_state。若改在新运行恢复它，旧 E1 按一条中断计；不会恢复 Claim、Camera 或旧 PhysX 状态。以上为本轮实际文件加源码判读。R1 本身没有发生一次 Native load/restart。[资格、load 与 restart](../../../assignment_bounded_policy_checkpoint.py) · [训练来源](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/training.json>) · [E3 业务计数](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/episode_003/result.json>) · [strict 组件清单](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/checkpoint_2/generation_00000000/checkpoint_manifest.json>) · [持久化 continuation](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/checkpoint_2/generation_00000000/continuation/state.pt>)

### 同一容量跨实际规模的最短验证路线

1. **建立正式容量的首条优化谱系。** 按新容量建全套网络与优化状态。沿用显式 ordered slots、actual/taskset/mapping、real ledger 与版本化 schema。R1 的 4/8 模型、动作头、Adam 均与 N50 不兼容。在保存时使用已有 R3-C，记录 checkpoint generation、父 manifest、来源运行及本次更新；各运行的训练摘要和 checkpoint 指针保留关联。R3-C 的 actual_instances/last_consumed_rollout 是最近一次更新的明细，长期谱系不能只读最后一批。
2. **新进程从新实际实例接续。** 设计上可先以候选容量在 M3/N50 取得一次有效更新和合法保存，再在**同一容量**下选择已有可运行的不同实际实例（例如 M2/N4），创建全新的物理 Stage/初态与唯一 namespace。按相同 semantic config 构造目标对象，调用 `BoundedOptimizationState.load` 后再 `run_update`；加载后的 RNG 不得再被初始 seed 覆盖。使用 C3-A 的 restart 分支；保留前后 actual、映射、行为版本、来源及 discontinuity。跨进程 partial rollout 不参加恢复。
3. **可核对的增量。** R1 strict 文件实读 actor 步数 [2,2,0,0]，Critic=2，两个活跃 Actor 的 Adam 各 12 组状态，后两个为空；已保存 LR=0.000375。顺序为 [1,2,0,3]，order seed=20261115，下一次为 20261116；progression completed=2、next=3、total=8。恢复需校验每个 Actor 权重、已训练 Adam moments/step、从未训练的空 Adam、Critic/ValueNorm、torch CPU RNG、LR 位置、Actor 顺序及累计样本/D12/更新连续。先前训练过但在新 actual 缺席的 Actor 保留历史；有新合法样本时才更新。R3-C 已有 CPU fresh-process/互换 actual 的相应证据。首个 Native 跨规模复验只证明同容量优化与来源连续，不推出性能泛化。[R3-C CPU 恢复](../20261116/LIFECYCLE_MRTA_S3_C0_R3C_BOUNDED_FULL_CHECKPOINT_CONTINUATION_REPORT.md) · [R1 语义配置](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/checkpoint_2/generation_00000000/semantic_config.json>) · [R1 progression](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/checkpoint_2/generation_00000000/progression.json>)

现有 native optimize 每次 seed、建新模型、新 state，直接启动 Driver；虽有 save/validate，尚无可选 checkpoint 输入。新增明确的 fresh/resume 模式、输出命名与 resumed 全局 update index，按 checkpoint 的容量、模型/codec、K/E、奖励及 LR 日程作既有严格校验。短测本轮更新数与总日程独立；不能用本地循环编号覆盖前一代。strict 与 optimization_state 都只在真实合格边界保存，无需等到所有 Actor 有样本或强制结束 Episode。

## 6. 优先级、最小改动与后续授权

| 优先级 | 按依赖排列的工作 | 阻断的具体目标 |
|---|---|---|
| P0 | 确认拟研究的最大实际 M/N、选择覆盖它的候选容量和 slot/codec；确认正式 N50 实例、工作域允许集和每任务可执行路径，尤其 t23/t43/t29。先允许用清楚标识的 fixture 做接口开发。 | 前者决定同一套模型身份；后者阻断把正常 N50 结果解释为各法可比较的完成任务实验。实例未冻结仍可设计软件。 |
| P0 | 分离 Layout-B 场景和 probe owner/首请求终止，接入正式配置、三机原工件、H/K 与按真实 K 统计、唯一 Collector、taskset 和 namespace。 | 阻断无探针替代的 M3/N50 原生完整 rollout/更新。 |
| P1 | 接既有 R3-C load 和实际规模切换；正式候选容量的代表性更新、云端 RAM/显存/吞吐/磁盘测量；按实际 M/N 冻结评估、baseline、完整任务结果及可归因的恢复实验。 | 分别阻断多规模优化谱系、长训成本承诺、论文公平比较与 Release/Reassign 结论；它们不全是首个 M3 更新的前提。 |
| P2 | 按测到的瓶颈处理历史观察重复存储、反复摘要/序列化、长窗日志、缓存或加速；保留行为身份和审阅语义。 | 可能限制规模化效率，目前没有证据要求它们阻止功能接线。 |
| OUT_OF_SCOPE | N32、FD−dq/solver 机理、驱动力矩或阈值修改、NBV/重生视点、Transformer/Shared Actor、同 App 动态增减机器人、跨进程拼 partial rollout。 | 当前设计及第一条同容量原生续训证据均无此依赖。 |

**A．建议先实施软件与容量准备，须经本报告审阅。** 在现有训练入口引入一份配置传到父/子进程；新增一份明确版本的正式场景/执行配置，复用 Layout-B 资产输入、正式注册与既有完整 allowed-set compiler。在 scenario/profile、scene 和 Bridge 上分开选择几何、训练 owner 和探针终止；修正 Runtime 的 N50 taskset 来源。在同一入口接 R3-C load，沿用 Host reset/park、R1–R3 数学与 Camera。初轮不需要改网络、原始 CSV、Controller 或独立重写训练器。实际改动以调用点为准；已有 4/8 短测和 C2 原 selection 的行为应可回归。

CPU 回归可在小 K 检查正式配置构造、3/50 实际身份到统一容量、sentinel/NO_CLAIM、合法 Pair 与 station/工件来源、probe 与 training 唯一 owner、普通槽与 TIME_LIMIT 交错、无重复 receipt、partial 不提交。复用已有 R3-C 负向测试，核对不兼容容量拒绝、非零/空 Adam、严格边界与中断重启。用轻量 fixture 测接线，用候选容量单独测代表性资源；不为生成评审数字增加最低 DVM 或延长控制等待。

**B．另行授权有限 Native 验证。** 在已审阅实例与候选容量上，用真实 M3/N50 走到完整 K 和至少一次 Reviewed Update。分别记录 initialized Physics、业务 D12/unique receipt、Critic slots、Actor 资格、真实 Camera 与 Authority、terminal/pre-reset/Stage 来源。记录实际资源峰值和业务进度，若遇执行拒绝，保留完整前缀及 partial、设备和退出状态，按该次预算停止。跨 Actual 的下一次独立 App 也需单独授权或明确纳入复验预算。允许无 fresh RGBA 的功能前缀如实交付。

**C．正式任务与研究训练另行决定。** 以真实路线/定位/采集时长和资源观测选择 H，另以更新成本及数据量选择 K。完整窗口中核对 fresh RGBA→交付→Authority Complete、真实奖励、失败/删失、吞吐及保存恢复；再按同实例和预算比较既有 baseline、恢复与消融。唯一时间惩罚、成功步数为零的训练前缀无法回答策略优劣。可以继续优化同容量 checkpoint 的命题与泛化性能须各有证据。

本轮研究建议未新增执行硬约束，没有生产、安装、模型或旧报告修改，没有 Native/GPU 试验、优化或 Git 写操作。文中本机 R1 日志和 checkpoint 受原 ignore 规则影响。止于设计与只读核查。
