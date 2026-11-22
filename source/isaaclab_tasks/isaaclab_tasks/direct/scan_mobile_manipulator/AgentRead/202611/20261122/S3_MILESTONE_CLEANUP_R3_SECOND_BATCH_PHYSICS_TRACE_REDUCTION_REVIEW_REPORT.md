# S3-MILESTONE-CLEANUP-R3 · Second-Batch Large Physics Trace Reduction Review

2026-11-22 · **文件级审阅完成，实际删除 0 个、0 B。** 建议优先批准两份已有独立故障归约的 FD 原始流，共 7,366,112,970 B。另两份原受保护轨迹共 17,832,118,229 B，可分别决定是否放弃其完整物理复核。建议保留一份未归因的回调失败原件。四份均获准时，工程估算仍有 **63.534 GB**。

**交付**　[五份精确文件及判断](physics_trace_cleanup_r3_candidates.csv) · [收据、报告和读取依赖](physics_trace_cleanup_r3_impact.csv) · [继续保护的原件与 Checkpoint](physics_trace_cleanup_r3_protection.csv)。CSV 路径均相对项目根目录。申请删除的对象只限下表逐字列出的单个文件。

## 一、基准与证据口径

上次全仓盘点为 106,894,385,034 B。R2 执行记录的正式分类为 APPROVED_DELETION_COMPLETE，实际删除 6 份 raw、18,162,627,336 B；同一执行窗口 E: 卷可用空间实测增加 18,162,630,656 B。R2 核对的登记保留项为 93/93。106,894,385,034 − 18,162,627,336 = **88,731,757,698 B** 是本轮全部方案的逻辑基准。未重新测量全仓大小或卷空间；新文档及其他工作树变化未进入旧基准。GB 统一按 10⁹ B 计算。[R2 报告](S3_MILESTONE_CLEANUP_R2_APPROVED_PHYSICS_TRACE_DELETION_REPORT.md) · [R2 执行回执](physics_trace_deletion_execution.json)

本次查五个精确路径的文件大小、独立 reviewer 保存的前缀绑定，读取逐任务收据、PNG/metadata 路径、冻结决策、诊断切片与相应正式报告。impact 表保留原 prefix SHA、字节终点及任务收据的字节区间。哈希是历史记录，本轮未重算。五份 raw 正文字节读取量为 0。历史 verified/complete 沿用对应 attempt 的结论；本轮的新核对仅及元数据和紧凑证据。

输入沿用[原盘点](S3_MILESTONE_REPOSITORY_INVENTORY_AND_STORAGE_CLEANUP_AUDIT_REPORT.md)及其 [large_run_groups.csv](large_run_groups.csv)、[cleanup_candidates.csv](cleanup_candidates.csv)、[protected_artifacts.json](protected_artifacts.json)；R1 的[文件级决策](S3_MILESTONE_PHYSICS_TRACE_REDUCTION_DECISION_REPORT.md)及其 [physics_trace_deletion_candidates.csv](physics_trace_deletion_candidates.csv)、[physics_trace_protected_list.csv](physics_trace_protected_list.csv)、[physics_trace_reference_impact.csv](physics_trace_reference_impact.csv)。R2 已删除的文件仅从执行回执引用，本轮未访问其目标路径。

## 二、逐文件决定

| 运行标识 | 精确路径（相对项目根目录） | 实查 B | 原分类 | 建议 |
|---|---|---:|---|---|
| d337ac24 | `logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_d337ac24/attempt_01/probe_trace.jsonl` | 3,765,124,590 | REVIEW_REQUIRED | RECOMMEND_DELETE |
| 87f7ddd8 | `logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_87f7ddd8/attempt_01/probe_trace.jsonl` | 3,600,988,380 | REVIEW_REQUIRED | RECOMMEND_DELETE |
| 0e9980c3 | `logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_0e9980c3/attempt_01/probe_trace.jsonl` | 2,259,779,968 | REVIEW_REQUIRED | KEEP_RAW |
| Frozen W1 | `logs/scan_assignment/20261115_cr12_fixed5s_handoff_frozen_w1_01/attempt_01/probe_trace.jsonl` | 13,346,666,474 | PROTECT / KEEP_RAW | CONDITIONAL_DELETE |
| 4729b331 | `logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01/probe_trace.jsonl` | 4,485,451,755 | PROTECT / KEEP_RAW | CONDITIONAL_DELETE |

以下编号依上表顺序。所有 PNG、metadata、视频、独立审阅、收据、模型和小型诊断均保留。删除 raw 后仍可阅读原判决，按原 byte_begin/byte_end 取证及校验对应前缀 SHA 的输入将消失。即便保有 raw，故障后未观测到的状态仍属 UNKNOWN。

### 1. d337ac24 · 线 FD 诊断，建议删除

两笔 Authority 收据 298、380 对应 t2、t1，两张 PNG 均在，ACK 0。实际穿过旧线 FD 参考线 208 次；r1/t3 在 source 6052、50.4333 s 改由角 FD 硬门停止。第一版 reviewer 因线 FD 任务归属与 route binding 不一致而 false/false。原版、修正连接后的独立 true/false（errors 为空）、数值摘要和 source 停止链失败均保留。

6051/6052 的原 getter 四元数相同，姿态推导角 FD 为零，native 角速度约 0.002500785 rad/s，旧参考线 0.0025。连续窗口中 51 对有 50 对原旋转相同。[保存的角向窗口](../../../../../../../../logs/scan_assignment/20261112_cr12_root_angular_fd_review/source_window.json)、[首错相邻样本](../../../../../../../../logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_d337ac24/attempt_01/angular_failure_actual_pair.json)和[修订摘要](../../../../../../../../logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_d337ac24/attempt_01/fd_and_closeout_summary_v2.json)支撑原分析。后续显式 v2 合同下，另一运行 e39f2a8f 有 4/4、ACK 1 和独立 true/true，其全量 raw 已经 R2 批准删除。两份报告及其切片仍可比较。若未来重连整条轨迹的任务归属，或逐 tick 复算控制误差，将失去同次输入。后端 pose/twist 分歧的内部原因仍 UNKNOWN。

原报告与后续收口　[原 Native 报告](../20261112/CR12_DEMO_ROOT_LINEAR_FD_DIAGNOSTIC_IMPLEMENTATION_AND_RUNTIME_REPORT.md) · [角 FD 原因评估](../20261113/CR12_ROOT_ANGULAR_FD_INCREMENTAL_CAUSE_AND_NECESSITY_REVIEW.md) · [v2 Native 观察](../20261113/CR12_DEMO_ROOT_TWIST_FD_DIAGNOSTIC_V2_IMPLEMENTATION_AND_RUNTIME_REPORT.md)

### 2. 87f7ddd8 · IK 必要性和线 FD 拒绝，建议删除

原测试移除混合单位 IK 残差 norm < 1e-8 的额外硬拒绝后，同一 demo 实际越过旧 IK 边界，在 source 5835、48.625 s 因 r1/t3 根线速度一致性检查停止。收据 298、380，t2、t1，ACK 0。独立 false/false；在 failed-closeout 开始处，审阅器未取得所需的原始失败或显式合同。Native 数值子审阅与退出失败各自保留。

已保存[5834/5835 实测样本](../../../../../../../../logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_87f7ddd8/attempt_01/native_consistency_failure_pair.json)、[时间窗积分](../../../../../../../../logs/scan_assignment/20261112_cr12_root_velocity_review/window_integration.json)和[退出事件顺序](../../../../../../../../logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_87f7ddd8/attempt_01/failure_closeout_event_order.json)。约 0.61 m 的 COM 偏移使换点项贡献约 1.09 mm/s，根原点残差约 1.705 mm/s。后续 d337 在同一初始偏离处继续并记录 208 次，v2 又完成四任务。已有材料足以复核旧 IK 门和 FD 硬停止的工程处置。删后不能在原全过程试新的时序配对、计算任意控制残差或复查完整失败尾部。两份 FD raw 一并释放后，两次失败均只余归约及切片。

原报告与后续收口　[IK 原报告](../20261112/CR12_DEMO_IK_NECESSITY_REVIEW_AND_RUNTIME_REPORT.md) · [线速度一致性评估](../20261112/CR12_ROOT_VELOCITY_CONSISTENCY_CAUSE_AND_NECESSITY_REVIEW.md) · [线 FD 实施](../20261112/CR12_DEMO_ROOT_LINEAR_FD_DIAGNOSTIC_IMPLEMENTATION_AND_RUNTIME_REPORT.md) · [v2 Native 观察](../20261113/CR12_DEMO_ROOT_TWIST_FD_DIAGNOSTIC_V2_IMPLEMENTATION_AND_RUNTIME_REPORT.md)

### 3. 0e9980c3 · 手动 nearest GUI，保留唯一的同次 owner 失败输入

本轮从无参数 observe_cr12_shared_gui.py 调用、preflight、command 和 311 行 method=nearest 决策，定位为 M2/N4 shared_eval_speed_margin_v2 的手动 GUI 观察，等待合同 fixed_5s_active_scope_v1。未定位到可归属该 attempt 的正式阶段报告。11 月 11 日的入口文档说明用途；同日另一次在 Physics 1716 有相同错误文本，两者运行身份和业务前缀不同。运行者更具体的研究动机仍 UNKNOWN。

本次 t2、t1、t3 的收据为 138、220、270，三对 PNG/metadata 可定位。09:47:01 的 LAUNCHER_KEYBOARD_INTERRUPT 留有请求；observation_summary 保存 operator_was_primary=false、operator_stop_observed=null。首错在 Physics 3734（pre=post，31.116668 s），sequential_legacy_callback 报 Native operation left its legacy entry physics identity。独立 reviewer 又在 journal sequence 548524 的 sequential_legacy_exit 拒绝 original exit guard；business 子审阅通过，整体 false/false，监督退出码 1、资源关闭通过。

**保留理由**　现有小文件能区分请求、首错和审阅失败，但无法还原这一回调之前和退出时的 owner/clock 交错。原流对该项调查仍有精确读取位置（2,252,154,767 至 2,252,156,724 B，右端不含）。RAW_REQUIRED_FOR_FUTURE_DIAGNOSIS。此决定限于本次 2.260 GB 反例，无需为它重开 Native 或阻塞当前训练。[运行与停止摘要](../../../../../../../../logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_0e9980c3/observation_summary.json) · [原独立审阅](../../../../../../../../logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_0e9980c3/attempt_01/m2_independent_review.json)

入口与另一运行的背景报告　[手动 GUI 入口](../20261111/CR12_SHARED_GUI_MANUAL_OBSERVATION_ENTRY.md) · [11 月 11 日另案诊断](../20261111/CR12_SHARED_GUI_REPEAT_LAUNCH_DIAGNOSIS.md)

### 4. Frozen W1 · 策略可独立复核，全量原件有条件删除

冻结 W1 在这次部署完成 t2、t1、t0，三笔收据 298、380、877。t3 持续未领取，1715 D12 到 Horizon 截断，ACK 0。独立审阅 true/false。该次无训练更新；11 月 15 日另一个 Forced Continue 训练组的 878 槽、4/4 与更新另行保护。

**本轮实际核对**　evaluation_decisions.csv 有连续 1–1715 块的 raw/effective/DVM 摘要。7,468,236 B 的 frozen_policy/decisions.jsonl 有 1418 个不同的主动决策窗口，保留联合 [1,2,145] 观测、历史合法 mask、五动作概率、logprob、绑定和观察身份。其余 297 块两机均 forced，可由逐块摘要区分。逐块对照 DVM、raw、effective；1420 个有效 Actor 行按 block/actor 对齐 S2 的 counterfactual_decisions.csv，保存的观察 digest、W1 动作一致，五项 W1 概率最大差 0。主动 NO_CLAIM 为 1417；1334 个 r1 仅 t3/NO_CLAIM 合法的选择中，W0/W1 均选 NO_CLAIM。两个 .pt 各 853,574 B，manifest、CPU load verification、S2 diagnosis 现存。历史 S2 从权重重推所得概率及 logprob 最大差为 0；R3 只核对保存值，未加载模型或重跑推理。

现有输入足以支持该次策略排序、mask、主动与强制动作及单轨迹统计；未来论文引用可限定在这些已验证结论。原独立 reviewer 还从 Physics 重建合法性并核对行为绑定。删除后，无法再独立验证逐物理步来源、路径长度、关停前最后一次回调，或响应新定义的物理指标。原监督器在 closing_cleanup_reserve 强制终止；STOP_UNCONFIRMED，App.close 返回未观测。摘要能证明这段不完整的收尾，不能补出其后的物理状态。**若接受只用归档输入复核策略、放弃同次全流物理法证，可单独批准 13,346,666,474 B；批准前继续 PROTECT。**

原报告与后续收口　[冻结部署原报告](../20261115/CR12_SHARED_HAPPO_FROZEN_W1_NATIVE_DEPLOYMENT_REPORT.md) · [S1 模型与独立加载](../20261115/CR12_SHARED_HAPPO_ABC_STAGE_CLOSURE_REPORT.md) · [S2 NO_CLAIM 分析](../20261115/CR12_SHARED_HAPPO_W1_NO_CLAIM_OFFLINE_DIAGNOSIS_REPORT.md)

### 5. 4729b331 · 早期 3/4 GUI，有条件删除

收据 298、380、590 对应 t2、t1、t3；三对 PNG/metadata、近 1× 展示视频和独立 true/false 均在。r0 正运输 t0；source 7106、59.21667 s，r1 完成 t3 进入 IDLE_MAINTENANCE 后，累计命令的第三轴相对初始角拟达 −5.008172°，旧盒为 ±5°。实测角 −4.212222°，被拒 proposal 未提交。保存的 controller 状态和相邻输入可用原 propose 复现；CPU 的单步反事实只去除 anchor 检查，其余数值/几何检查通过。

当前可由[首错归约](../../../../../../../../logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_native/first_failure_limited_review.json)、[IDLE 趋势](../../../../../../../../logs/scan_assignment/20261114_cr12_initial_anchor_trust_review/idle_trend.json)、[单步反事实](../../../../../../../../logs/scan_assignment/20261114_cr12_initial_anchor_trust_review/real_counterfactual.json)及[原场展示片](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01/observation_media/staggered_demo_display_1x.mp4)支撑三次业务交付与这一个拒绝。新合同下的 cc0f42eb 另行真正完成 4/4，严格保留其原件。早期 3/4 仍是旧盒累积效应的原始失败对照。**在接受失去全运输段实际/命令对齐、任意 anchor/漂移反事实和退出时序重审后，可单独批准 4,485,451,755 B。** 已有归约比 W1 的关停归因更完整，若只放开一个保护项，建议先选此项。

原报告与后续收口　[早期 GUI 原报告](../20261114/CR12_STAGGERED_MULTIDIRECTION_DEMO_NATIVE_RUNTIME_REPORT.md) · [旧锚点必要性审阅](../20261114/CR12_INITIAL_ANCHOR_TRUST_NECESSITY_REVIEW.md) · [合同收窄实施](../20261114/CR12_INITIAL_ANCHOR_TRUST_POLICY_NARROWING_IMPLEMENTATION_REPORT.md) · [后续 4/4 原报告](../20261114/CR12_INITIAL_ANCHOR_TRUST_NARROWED_NATIVE_DEMO_REPORT.md)

## 三、容量与批准选择

| 五份重点 raw 分类 | 文件数 | 精确 B | 十进制 GB |
|---|---:|---:|---:|
| RECOMMEND_DELETE | 2 | 7,366,112,970 | 7.366 |
| CONDITIONAL_DELETE | 2 | 17,832,118,229 | 17.832 |
| KEEP_RAW | 1 | 2,259,779,968 | 2.260 |
| REVIEW_REQUIRED | 0 | 0 | 0.000 |
| 合计 | 5 | 27,458,011,167 | 27.458 |

下表简称对应第二节逐行精确路径。后三种批准组合彼此独立；方案 3 以方案 2 全选作起点，单列还有多少可合理追加。所有数值为情景推算，目前获批集合为空。

| 情景与具体文件 | 假设减少 B | 估算剩余 B | 剩余 GB | 永久损失 |
|---|---:|---:|---:|---|
| 当前，无 | 0 | 88,731,757,698 | 88.732 | R3 未新增损失 |
| 1：d337ac24、87f7ddd8 | 7,366,112,970 | 81,365,644,728 | 81.366 | 两次 FD 全流、旧任务归属和控制反事实 |
| 2a：方案 1 + 4729b331 | 11,851,564,725 | 76,880,192,973 | 76.880 | 另失旧锚点完整运输/IDLE 对照 |
| 2b：方案 1 + Frozen W1 | 20,712,779,444 | 68,018,978,254 | 68.019 | 另失 W1 物理来源、完整决策绑定和关停尾部复核 |
| 2 全选：方案 1 + 4729b331 + Frozen W1 | 25,198,231,199 | 63,533,526,499 | 63.534 | 以上四份同次 raw 的验证能力 |
| 3：在 2 全选外复议旧保护项，本轮无新增路径 | 新增 0，合计 25,198,231,199 | 63,533,526,499 | 63.534 | 与 2 全选相同 |

两个原 PROTECT 是 2a/2b 的单独提案，保护调整及删除路径须一并明确批准；其余保护数据没有进入任何拟执行集合。即使四项都批准，距 40 GB 仍有 **23,533,526,499 B**，距 30 GB 仍有 **33,533,526,499 B**。没有把五份审阅总量 27,458,011,167 B 当作可释放量。

## 四、原件保护与第三批判断

按旧 large_run_groups.csv 过滤，首批 15 组以外、组内累计 Physics raw 超过 1 GB 的只有八组，原登记全部 PROTECT。本轮只审了其中 W1 和早期 GUI 两个指定对象。其余六组分别为 Forced Continue（单个训练 raw 6,710,166,798 B）、真正的 cc0f42eb 4/4、11 月 21 日 L2-B 正奖励、11 月 5 日 Fixed5s（主 raw 4,181,194,745 B，连同四份 CPU 前缀共 4,193,870,823 B）、N19、P1-B。各自承担训练来源、正例、W5/Camera 对照或首错诊断。第三批目前无已具备同等替代证据、可再提出的重型文件。

第一批原有八个 KEEP_RAW（15,999,323,919 B）保持原判，未重审整批。closeout recovery、N16 仍需 owner/callback/deadline 对齐；N21 需按实际物理索引分清末次提交与候选控制目标；519d5db0 是停止链反例；11 月 4 日 speed_margin 的封存顺序、N7 的 Pair/端点反馈及 10 月 30 日的小型失败/合成输入仍有明确用途。保留清单另覆盖 N19 的故障 raw 与 N20 从相应历史输入取得的 tracking 切片，二者保留不同证据层级。

保护 CSV 是关键入口索引。四个 10/300 Native 发布（C3 父 U1、跨 Actual 子 U2、P1-B U4/U8）列出精确 manifest 与 latest.json，全部 generation 和优化状态受保护。P1-B 的 374 D12、逐 rollout 行为和 WAITING_DATA 对应的 episode 原流，10 月 9 日 Native Release/Reassign、11 月 5 日 H2 六组 CPU 结果均保留。其余 Checkpoint、优化器、PNG、重要视频、metadata、生产源码、配置、测试、工件及正式报告继续按既有登记保护；Phase B 已获准移除的旧张量维持原状。CSV 中索引文件的大小不能相加当作完整模型体积。

**建议到此停止扩大范围。** 先按第二节的精确路径决定两份 FD 是否可删，再分别决定是否接受旧 GUI、W1 的损失。0e9980c3 留作可定位的失败反例。没有足够证据支撑按目标体积继续削减第三批。全部清理结束后由用户统一整理 Git 并手动提交，最后将精简工程整体压缩备份到另一块硬盘。本轮无 Git 操作、无 App、无训练、无删除，等待用户与 GPT 独立审阅。
