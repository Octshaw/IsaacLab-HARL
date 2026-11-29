# M2-B-R1 · 运行关键路径、交接预算与证据记录精简审查

**建议下一轮显式选择 8 s 的有限交接预算，沿用 5 s 作事后慢等待统计，同时精简两处高频工作：普通 Journal 行的重复编码、成功几何检查的完整中间结果写盘。** 三项可在同一次 r1/t13 复测中验证。本轮是离线审查，实施、Native 复测及训练均未执行。

Physics 7090 到期时，当前回调仍持有 owner。它取得了真实 source、完成 #6065 反馈，并形成 #6066 候选和预测。超时锁存后，owner 在截止后 0.656 s 释放，7090 的 durable exit 和 release 得到发布。该边界没有取得正常 READY、主线程服务和下一次推进许可。数据支持重选软件等待容忍度；单次 getter、调度或存储的独占耗时仍为 UNKNOWN。

## 基线与研究边界

2026-11-24，`main`，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，领先本地 origin/main 5 个提交，暂存区为空。起始工作树已有 5 个 tracked 修改（原代表性准备器、multi-robot runtime/review、两份导航）及 4 个 untracked 文件（C1 接入、C1 reviewer、测试、M2-B 报告）。本轮只新增本报告并补两份导航。

R8 的 C1 已在单机隔离试验取得 Scanner WORLD 稳定窗口。实际 M2-B 由同一 C1 驱动 r1，r0/r2 维持 baseline，Actual M3/N50、Capacity 10/300、nearest、唯一 r1/t13。903 个 Carrier target、120 个停车观察区间，A2 取得 6065 个提交反馈，越过历史三个拒绝点。六轴已提交峰值为 [1.340127, 32.780051, 23.644805, 25.791899, 3.610849, 0.239663] mrad，保护为 35 mrad。首错时尚未采集；590 个 D12 完成增量均为零。物理首错复核和关闭的既有结论分别为 PREFIX_ONLY 和 CLOSEOUT_PARTIAL。[M2-B 实际运行](M3_N50_M2_B_C1_REPRESENTATIVE_NATIVE_TASK_COMPLETION_REPORT.md) · [R8 隔离验证](CR12_GAIN_TUNER_ASSISTED_BOUNDED_FULL_ARM_DRIVE_TUNING_REPORT.md) · [版本化输入来源](CR12_R1_R8_MILESTONE_CLOSURE_AND_PERSISTENT_CONFIG_DEPENDENCY_CLEANUP_REPORT.md)

## A · 为什么要等，为什么用过 1 s 与 5 s

| 时点与实际范围 | 当时解决的问题及能够核实的依据 |
|---|---|
| 10-29/30，固定 M2 的 D12 集成 | c362 exit 后直接出现 c363 pre，满 D12 的 main 服务缺失。只等“已经进入的回调”会错过 native 边界已出现、回调尚未取得 owner 的窗口。旧轨迹缺完整 outer 标记，无法唯一复原线程交织。10-30 将“当前真实 clock/source、durable exit、同 outer release、main 服务和下一 Ak”接到下一次 update 前。Kit 内部调度的活性缺少保证，故保留有限等待。|
| 1 s 的来源 | **最迟 10-30 已使用**。当日 attempt01 执行版 `_owner_wait_timeout` 明写 `timeout=1.` 并以活动期限裁剪；正式恢复报告称其承接原 owner wait 上限。App1 在 c2 已获两机 source，串行首次规划和记录跨过等待，后改为同 c2 的 main 服务，仍用 1 s。最早写下此常数的日期、选择恰好 1 s 的推导或 SDK 规范为 UNKNOWN。本次 Git 路径最早可见的整合提交为 11-09 的 `cffb9653`，实验归档先于 Git 整合。|
| 11-04，c3261 | 3 项交付后旧等待实测约 0.265 s，失败退出沿用已耗尽的 deadline。源码还会取已退休请求的旧 OFF 截止；缺该次完整预算采样，不能指定唯一裁剪项。处理是在预算中辨认当前活动代际、单独计算失败收尾期限。|
| 11-05，c6683 | 修正活动 scope 后仍有一次真正的 W1 超时。wait 39749.062→39750.062 s，正常工作指向同一源，六项谓词不成立；release 在 wait 起点后 1.344 s 出现，当时 OFF 还余 13.797 s。该版本决策至 failure 锁存另有 0.328 s，后续版本改为先锁存再写诊断。|
| 11-05，W5 设计与实跑 | 固定 5 s 是有限离线仿真可接受的挂起检测延迟。设计权衡过保留 W1、优化同步写入等路径，最终先单独改行政预算；未找到对 2、5、10 s 做 Native 扫描或按时延分位数标定的证据。旧报告估算最坏名义多等 4 s，占当时 13000 s 预算约 0.031%。M2/N4 实跑覆盖运输、A2、采集、OFF、4 次完成交付与退役、ACK。6686 个预算，6685 次 READY，最大 0.922 s；此次全部选 W5，活动 scope 比 W5 更早的情况由 CPU 测试覆盖。|
| 后续 M3/N50 | bounded training 监督器和 M2-A prepare 显式写入 W5/failed closeout；R4/R7 继承冻结的代表性设置，M2-B 从当前代码生成新凭据，父子输入及 reviewer 核对同一值。M2-A、R4、R7 在 A2 控制边界停下，只给出各自前缀。M2-B 的 7089 次 READY 中 2120 次超过 1 s（ROUTE 5、OBSERVE 69、ARM 2046），最大 2.828 s。5 s 沿用自版本化合同，三机长程尾部过去没有获得标定。|

[原固定规模集成](../../202610/20261030/CR12_FIXED_SCALE_MULTI_ROBOT_BASELINE_INTEGRATION_RUNTIME_REPORT.md) · [10-30 原始交接设计及运行](../../202610/20261030/CR12_M2_D12_MAIN_THREAD_HANDOFF_RECOVERY_AND_RUNTIME_REPORT.md) · [当时执行的 1 s 源码](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/attempt01_source_archive/_cr12_multi_robot_runtime.py) · [11-04 旧超时](../20261104/CR12_HANDOFF_WAIT_AND_FAILURE_CLOSEOUT_REVIEW_PLAN.md) · [活动 scope 与失败收尾](../20261105/CR12_ACTIVE_SCOPE_AND_FAILURE_CLOSEOUT_IMPLEMENTATION_AND_RUNTIME_REPORT.md) · [W5 原始设计](../20261105/CR12_HANDOFF_WATCHDOG_AND_CRITICAL_PATH_REVISION_PLAN.md) · [W5 实际覆盖](../20261105/CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md)

### 现行合同和消费者

1. **选择与传递。** 本轮实际入口 `run_cr12_native_bounded_training.supervise/child`，从 `_cr12_m2_a_representative.prepare/contract_from_record` 读取选择。父进程独立预算经 `supervise_cr12_carrier_poisson_reference.build_child_environment` 发送，`run_cr12_carrier_transfer.read_wait_policy_entry` 核对 frozen、环境及显式参数，runtime 配置发生在首个 outer 前。普通 bounded training 同样显式生成 W5。另有 shared speed-margin CLI/监督器、shared learning prepare、GUI prepare/observe、two-task run-group 路径；其中输出目录、source 绑定、监督分类及 role-aware closeout 有按 **W5 字符串** 分支的代码。新代表性入口应单独绑定新身份，原历史入口和审阅仍按其记录解释。
2. **消费。** `_cr12_failure_closeout_contract.validate_wait_policy` 只接受未选/W1 或固定 W5 的准确配对。`active_owner_wait_budget` 采样各当前操作期限。正常 `CurrentBoundaryHandoff.finish` 在 outer-return 记录返回后取起点 b，以稍后的 s 取 scope 余额，实际 deadline 为 `b + min(W, max(0,D₁−s), …)`。未活动及退休 Camera 不参与。活动 request、Camera 初始化、capture 60 s、OFF 30 s、completion tail 10 s、PLAY 按各自起点运作。owned/cumulative 是外层硬上限；失败时沿用独立 closing 与剩余预算/预留，不能把它们当正常 W 的续期。
3. **放行。** 同 outer 重入复用原 deadline，重复通知只重查谓词。先查停止与当前资格，再查剩余时间；同步 I/O 和调度可让观察晚于名义期限。条件变量短等不持 owner、Camera 或 writer 锁。READY 后 main 仍需复核 clock、完成 D12 和下一 Ak，才允许下一 update。`MultiRobotRuntime._wait_for_original_owner` 由 `after_outer_update` 调用，owner 空闲立即返回，竞争分支会重算等待；本次该额外等待事件为 0。新政策若触及该分支，以当前 outer 的剩余时间为界。
4. **兼容。** 无显式选择的 failed-closeout 路径仍以 W1 计算活动预算；未选 failed-closeout 的旧 runtime 仍有以 1 s 起算的历史分支。review 入口 `_cr12_multi_robot_review.review_attempt_raw` 传入外部期望，`HandoffReviewSink._review_budget` 独立核对选择、scope、min、clock/receipt、次数和 outcome。现有 `test_cr12_fixed5s_policy_entry.py`、`test_cr12_fixed5s_handoff.py`、`test_cr12_failed_closeout_runtime.py`、`test_cr12_m2_a_native_preflight.py` 覆盖不同层。只替换一个常数会造成选择拒绝或对历史结果的错误解释。

[预算实现](../../../../../../../../scripts/environments/_cr12_failure_closeout_contract.py) · [outer 交接与 ready-first](../../../../../../../../scripts/environments/_cr12_multi_robot_handoff.py) · [独立预算审阅](../../../../../../../../scripts/environments/_cr12_multi_robot_handoff_review.py)

### 等待和正确性的边界

| 类别 | 每个消费者实际需要什么 | 修订含义 |
|---|---|---|
| 物理与控制 | 真实 q/dq、限位、速度、35 mrad 间距、碰撞几何、Scanner WORLD、PoseMonitor、Camera 采集条件 | 原位执行，保留原失败处理。|
| 事务与并发 | 当前 owner/lock、非 busy、真实 clock/source/identity、callback exit、durable receipt、同 outer、先提交后反馈、D12/Ak 一次消费 | 等待同一个 owner 时 main 不前进。禁止强制解锁、跳步、重提命令或跨源使用旧 release；native 自行跨边界仍按原 guard 失败。|
| 行政时间与资源 | W 约束一个未取得资格的正常 outer；活动业务期限、PLAY、owned-tree 和失败收尾防止无限占用 | 在这些更早期限内继续等待，仅增加占用与真卡死发现延迟。没有证据表明第 5 秒本身触发物理危险。若真实操作耗尽自己的预算，仍按该消费者合同处置。|
| 诊断与证明 | 全量中间矩阵、详细 getter 与每次判断的副本支撑独立数值复算；原子 exit/receipt 同时支撑运行时事务 | 可改变可选明细的持久化表示；原 writer 失败、短写或必要 receipt 缺失仍按现有合同处理。缺少可选诊断单列未测。|

### 四个等待方案

以下名义最长等待均受当轮活动期限裁剪，不能抢断同步 native 调用、writer 锁或 fsync。各方案均保留相同 READY 与 D12 事务条件，Camera/PLAY/owned 上限保持原值。

| 方案 | 误终止与卡死 | 实现、测试、review 与长期适用性 |
|---|---|---|
| A · 保留 5 s | 当前成本最低，已经在 7090 停止；真卡死名义等 5 s。局部优化对尾延迟的效果未知。| 原入口/审阅均可直接使用。保留作历史与 diagnostic 对照。|
| B · 更长固定 W | 以 8 s 为例，持续慢回调多 3 s；10 s 则多 5 s。两者都可能再次误终止。 | 新显式版本、准确配对及边界测试即可。长期使用简单，单看 TIMEOUT 容易漏掉性能退化。|
| **C · 固定 8 s，保留 5 s 慢样本统计** | 与 B 的 8 s 相同；7090 的迟到释放在该名义窗口内，成功交接的反事实仍未知。 | **首选。** 用既有 wait-end 的 elapsed/outcome 在 reviewer 统计 READY 超过 5 s 的次数、阶段及最大值。正常等待中不加定时写盘、门控或续期。比较长期尾延迟只多一个事后统计。|
| D · progress/heartbeat | 现有 capture/interval、exit/publication 是离散完成标记，无法证明未返回的 getter、锁或 fsync 仍在前进。按进度续期可能掩盖卡死。 | 保留固定绝对上限才能限定死锁占用。新心跳、跨线程发布/读取、假进度与并发回归成本较高，本轮建议搁置。|

**8 s 是供审阅的离线工程取舍。** 正常样本最大 2.828 s，唯一失败的 release 在 wait 开始后 5.656 s 才出现。以可接受的单次卡死检测额外 3 s 为设计选择，比 10 s 少占 2 s；此值没有置信上界或硬实时含义。在原 PLAY 18245 s、owned 18975 s、单请求 16200 s 中，真实累计等待照常计费。5 s 慢样本从已有记录计算，不增加运行硬条件。未来即使采用新值，再次 TIMEOUT 也保留真实首错。

## B · Physics 7089 与 7090 的有限归因

下表为同一系统 monotonic 秒。entry 标记位于取得锁并设定 owner/busy **之后**；原始 callback 进入 SDK、锁请求/获得、独立 capture start 均无单独墙钟标记。相同显示值受时钟粒度限制。

| 已有标记 | 7089 · 正常 | 7090 · 首错 |
|---|---:|---:|
| callback entry / main wait 开始 | 521449.125 / 521449.125 | 521451.125 / 521451.140 |
| 三机 capture 完成 | 521449.812 | 521455.328 |
| 聚合 source 记录开始 / 返回 | 521449.812 / 521449.828 | 521455.328 / 521455.328 |
| control interval 记录开始 / 返回 | 521450.406 / 521450.406 | 521455.906 / 521455.921 |
| dispatch 正常返回 | 521450.937 | 无正常返回标记 |
| main 决策 | READY，521450.937 | TIMEOUT，521456.140 |
| durable exit 写入开始 / writer 返回 | 521450.937 / 521450.937 | 521456.328 / 521456.796 |
| owner 已释放 / release 内存发布 | 521450.937 / 521450.937 | 521456.796 / 521456.796 |

**OBSERVED。** entry→capture 由 **0.687 s 增至 4.203 s**，差 3.516 s。附近同阶段 7087/7088 为 0.563/0.625 s，其 READY 等待为 1.672/1.750 s；7089 为 1.812 s。7090 的 capture→interval 记录开始为 0.578 s，与 7089 的 0.594 s 接近。7090 的 interval 写入标记跨度 0.015 s，其返回到 timeout 约 0.219 s。deadline 时当前 source=true，pending=0，clock 匹配，owner=7090，entries/exits=7090/7089。缺 owner_absent、owner_lock_free、legacy_not_busy、release_clock、callback_outer、accepted_exit_sequence。活动任务尚余 9111.266 s，PLAY 尚余 11153.985 s，选中 W5。没有观察到双提交、锁被越权释放或跨源放行。

**失败后发生的事实。** #6065 有真实反馈；#6066 仅有 proposal 和 prediction，未进入 setter/commit。首错后 exit 写入开始至 writer 返回约 0.468 s，该段包含同步写调用及周围退出工作；不能给单次 fsync 计时。7090 的 exit receipt、release 记录返回、内存发布与 Python wrapper 退出均有记录。owner 比 deadline 晚 0.656 s；这证明了晚释放，失败门已关闭，没有事后补签 READY/交付，也没有证据说明在延长等待的另一条执行历史中 #6066 会提交。[首错与 clock 快照](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/m2_b_failure_boundary.json) · [回调退出与最终 release](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/episode_000/probe_result.json) · [独立事件统计](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/m2_b_independent_review.json)

| 位置与证据等级 | 真实调用、工作与消费者 |
|---|---|
| owner 内，entry→capture 完成 · SOURCE_CONFIRMED | `run_legacy → MultiRobotRuntime.callback → TeamNative.capture_boundary`。原 owner 身份检查、同步日志、同 Stage/PLAY/clock 核对，一次 scene-wide `update_articulations_kinematic`，三个 child 顺序消费各自 sync share。`NativeBaseProvider.capture_post_physics/read` 取得 root/link transforms 与 velocities、COM、q/dq、Jacobian、Carrier，转换坐标并复制；adapter 读取各 body/Carrier 接触。阵列与身份检查、getter/contact 证据 write/flush/fsync 均可在这里发生。7089 的相应前段含 81 个 getter 行、24 个 contact 行、3 个 share 消费；并有 main 写入夹在同一序列中。没有三次独立的 scene sync。|
| owner 内，capture 之后 · SOURCE_CONFIRMED | aggregate `m2_source_boundary` 先写，随后逐机 `_source_ref/_source_checks`、安装与目标比对、实际几何、receipt、反馈与 Camera tick、`bridge.observe_interval`。不需 main 的边界再 `_dispatch`：DLS/候选、预测、共同几何、原子双目标提交；setter 前后和下一边界的目标 getter 观察不同事实。#6066 的 prediction 有顺序无独立时间。将这些后段工作全算入 4.203 s 会错置边界。|
| owner 退出与 main · SOURCE_CONFIRMED | 原 owner 的 finally 才清理 busy/lock。durable exit 的本行 receipt 固定该行前缀，发布逻辑在锁释放后写 release、再以 Condition 发布；main 的 outer-return/budget/wait 也进入同一 writer。释放后 main 才服务需要的 Camera/quiet opportunity、D12 完结、Authority/精确交付及下一 Ak。关闭另有 main/STOPPED 消费资格。|
| 候选解释 · PLAUSIBLE / UNKNOWN | getter 同步、单步状态复制、writer 排队、序列化、fsync、GIL、GPU 或 OS 调度都可影响跨度。没有每 getter/锁/磁盘的墙钟、驱动队列或调度追踪，无法分摊 4.203 s。记录顺序、样本内编码节省、文件大小均不足以认定主因。当前证据未发现必须先修复的事务正确性错误。|

[三机 capture 与 sync share](../../../../../../../../scripts/environments/_cr12_multi_robot_native.py) · [owner 取得及 finally 释放](../../../../../../../../scripts/environments/_cr12_sequential_legacy_runtime.py) · [当前 callback、dispatch 与 main 路径](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

## C · 历史九个候选在当前路径的处置

11-05 的 377 个检查点归并为 113 个已分类约束和 2 个待定约束。九个候选含“同一保护的重复实现”，没有九条可直接删除的保护。后续去重只实施 M31、M33，测试覆盖了双异常时的首错。逐项与当前源码对照如下。[原审计与九项明细](../20261105/CR12_EXECUTION_GATE_SIMPLIFICATION_AUDIT.md) · [源检查去重实施](../20261105/CR12_SOURCE_CHECK_DEDUPLICATION_REPORT.md)

| ID | 当前路径、频率与实际处置 |
|---|---|
| M31 | 每机器人 source 的 Carrier/root 安装误差。当前 `_source_checks → validate_slot_source → source_pose_metrics` 传本次 mount_error，保留上游原首错及 root–AGV 独立检查。旧重复计算已消除。|
| M33 | 运输/停车的 pose/pair 归约传给同样本的内部 `planar._response_metrics`。旧重复计算已消除，非 route 分支与公共入口仍独立校验。|
| M32 | ARM 实际 q/dq 的 numeric-first 与 getter 前后的 live/context 审核仍在。数值和身份同时出错时首错不同，历史 CPU 对照已证实。KEEP，不建 skip 开关。|
| LC-C02 | 首路线最后一个 Carrier 目标后再观察 120 个区间，M2-B 实际走过一次。它影响停车初态与 A2 接管，不能按日志重复项消除。KEEP。|
| M28 | `PoseMonitor.observe` 的 DIVERGENCE/NO_PROGRESS 针对持续偏离及末段收敛；本次 6065 个反馈中首错来自 handoff。原保护及稳定窗口 KEEP。|
| CL-C01 | `cleanup_context_eligible` 在失败收尾检查 partial、owner、STOPPED 等资格；低频。7090 后 release 迟到，亦有较晚的 STOPPED；欠缺合法清理时点依据，不能由 Python idle 推出 SDK 可销毁。DEFER。|
| M17 | `compile_trajectory/response_metrics` 中央见证段的正向速度下界检验可辨识运动，运输期命中；本次 Carrier 全部 903 个返回。删除会改变路线验收语义；与 A2 段慢 capture 无直接关系。KEEP。|
| RT14 | READY 之后的 `_wait_for_original_owner` 在无竞争时快速返回，本次 `m2_camera_owner_wait=0`。逻辑竞争分支尚在，无法解释 7090。若扩展 W，仅传既有 outer 剩余额度并复查 owner；不假设已发生两次 W5。|
| LC-C01 | `_begin_block → bridge.begin_block` 的 source_valid、motion_ready、hold_verified 在当前 caller 来自同一个布尔值；仍需独立 pending/budget。每次 block 准入，远少于 getter 频率，删别名涉及其他 caller，节时未知。DEFER。|

### 记录量、消费者与用途

前次完整 reviewer 给出 7090 步、1,289,768 行、6,303,556,820 B，均值 **181.91 行、889,077 B/步**。owned 树墙钟 7179.234 s，离线 reviewer 2299.906 s。下面的全程次数直接取其 `transport.event_counts`。均值来自三段完整、相邻、同阶段的正常 outer 7087–7089，共 **552 行、2,709,574 B**。乘积为**十进制 MB 的估计**，不是按类全文件求和；初始化、运输、D12、失败、seal、字段长度以及 getter API 组合都会造成偏差。原始大小为 JSONL 逻辑字节，不能直接换算 NTFS 实占或磁盘等待。[已有完整计数](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/m2_b_independent_review.json)

| 事件 | 全程行数 | 样本行/步 | 样本均值 B/行 | 全程估计 MB | 实际对象与独立审阅消费者 |
|---|---:|---:|---:|---:|---|
| m2_common_geometry | 14,178 | 2 | 152,741 | 2165.6 | 三机实际与待提交构型的 local/cross 明细。`NumericSourceSink` 重算并比较全部 result；`PhysicalOwnerSink` 核对时钟。|
| mounted_native_getter | 629,007 | 89 | 1,275 | 802.0 | 实际 CPU NumPy packet，含形状、原值及前后 clock；provenance、numeric、C1 各取相应用途的子集。|
| m2_slot_source | 21,270 | 3（每机 1） | 35,513 | 755.4 | 每机 check、source receipt、drive_targets；numeric 核对准入与源。|
| m2_source_boundary | 7,090 | 1 | 59,035 | 418.6 | 三份 sample、contacts、共同 sync；provenance/numeric、business、handoff 使用不同字段。|
| mounted_drive_target_sample | 21,270 | 3（每机 1） | 17,600 | 374.4 | 映射与 q/v 比对证据，同时进入 slot source。|
| mounted_contact_sample | 170,160 | 24（每机 8） | 1,884 | 320.5 | 各刚体/Carrier 联系与过滤对象，验证支撑与接触。|
| arm_positioning_prediction | 6,067 | 1（r1） | 34,806 | 211.2 | 定位预测及几何见证，逐步数值复算。|
| mounted_native_sample | 21,270 | 3（每机 1） | 9,667 | 205.6 | 单机 source 身份与位置，source_ref 绑定本行；本次 C1 reviewer 用它对齐候选与实测。|
| mounted_drive_target_success / raw / attempt | 各 42,540 | 各 6（每机 2） | 4452 / 4396 / 2338 | 189.4 / 187.0 / 99.4 | 目标 getter 过程、原始返回和映射结果；支持既有 drive 诊断与异常定位。|

**哪些重复已经证实。** 在 7089 的三个机器人上，`mounted_native_sample.sample` 与已写 `m2_source_boundary.samples[r]` 内容相等，`m2_slot_source.drive_targets` 与已写 `mounted_drive_target_sample.evidence` 内容相等。两个消费者可引用同一真实 source；两个 receipt 仍标识不同事件。初始静态质量/关节参数准入共 3 行，不宜优先处理；高频目标明细中则包含重复的 mapping、固定身份与上下文。两次 common geometry 的实际/候选输入具有不同含义，尤其在移动或 A2 提交前，不能直接合并计算。被动机器人仍需参加三机接触与几何。

**锁内工作。** `MultiRobotRuntime.emit → run_cr12_carrier_transfer._write_runtime_evidence → TrackedDurableJournal.write/_write_unlocked` 将数据转 plain，在 writer 锁内再次 JSON dump/load，然后注入 sequence、最终编码；逐行打开 append、write、flush、fsync、更新增量 hash 与 receipt。main 与 callback 均调用该 writer，源采样中已发生写入，随后的 source/几何/目标/exit 写入也占 owner 时间。行 receipt 后 emit 又取共享 prefix 快照；并发下“本行已落盘”和“当前最新前缀”可能不同，将后者替换为较旧 receipt 需处理单调性、poison 与 seal 竞争，本轮列 DEFER。没有依据表明每条 receipt 都重新写整份历史，或每行重扫累计 Journal。D12 当前窗口有界；累计 blocks/decisions、失败 summary 与一次 seal 的成本要与每步成本分开。并未证实 7090 发生 writer 锁环。[实际 writer 与原子封存](../../../../../../../../scripts/environments/_cr12_compact_evidence.py) · [数值 reviewer](../../../../../../../../scripts/environments/_cr12_multi_robot_numeric_review.py)

| 类别 | 运行内存、持久化及审阅能力 |
|---|---|
| E1 运行必需 | Native source、关节/速度/几何、当前 owner/clock/Ak、原子 durable exit/release、submit→readback→commit→feedback 在原位消费。维持必要 receipt，不把“物理计算须执行”推广为“每个中间矩阵都须完整写盘”。|
| E2 学习必需 | 实际 on-policy rollout 的 observation、实体/动作 mask、DVM、raw action/logprob、value、transition/终止及 bootstrap、reward、returns/advantage 归入原训练缓冲和 optimizer 消费。长期归档保留策略/任务映射、rollout/update 身份、训练指标、所选 checkpoint 和必要复现样本。当前 `TrainingJournal.slot/before_review/reviewed` 已有按 D12/update 的导出与 flush；它和每 episode 的 probe_trace 是两条链，不能代替物理 receipt。正式 bounded Actor/Critic 插入由 assignment_bounded_policy_history 等缓冲消费者承担，NativeTrainingHost.behavior_digest 关联历史 raw action、logprob 和 capacity mask。本次 nearest 不进 optimizer，无 actor 学习证据。|
| E3 生命周期与论文证据 | 保留 proposal/DVM、effective、Claim token、Continue、绑定、goal/capture ID、fresh RGBA 与 custody、Complete、计时、唯一奖励/交付、双退役、下一 OPEN；未来 Release/Reassign、failed-pair 与 ownership 转换按事件保存。重复无变化状态可通过带版本的标识连接。发表任务完成率、时间、奖励和重分配结论须基于相应真实事件。|
| E4 物理诊断 | 每步 getter/接触、完整预测几何、底层阶段、源/目标双读回支撑 full numeric/provenance 复算。专项 diagnostic 保留原粒度；近期代表性复测仅改成功几何明细，继续保留 C1、真实 Scanner、六轴候选、首错和同钟目标。|
| E5 静态与重复 | 资产、DOF 映射、Scanner→Camera 外参及稳定身份适合初始化/变化时保存；后续可考虑同边界显式引用。单次初始化证据保留。对普通行的重复编码可以单独消除，逐字节验证。|
| E6 用途待定 | 在目标 setter 前后反复 digest、回调与 main 交错的全局 prefix 快照、跨会话引用及失败后资格：除非能证明相同所有者和有效期，否则保留。ring buffer、异步 writer、推迟 fsync、移走 owner 或更建通用日志框架均暂缓。|

[训练导出与缓冲边界](../../../../../../../../scripts/environments/_cr12_training_journal.py) · [有界训练与代表性入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [业务独立审阅](../../../../../../../../scripts/environments/_cr12_multi_robot_business_review.py)

### 有限 CPU 对照与推荐的最小修改

以 `C:\isaacenvs\isaac45_harl\python.exe -B -X utf8` 读取 7089 的共享 writer receipt 窗口，offset 6,261,700,787，长 889,223 B，共 176 行。窗口包含 main 与 callback 交织。去掉已记录的 sequence，再由相同顺序注入；比较生产 `_plain` 后编码与对已归一化对象浅复制顶层后直接编码。两者均用原 JSON 选项、实际 LF 和 UTF-8，预热后逐字节等于原窗口。7 轮交错测试，含组装输出的 CPU 路径墙钟中位 **23.966 ms / 9.318 ms**，差 **14.648 ms/窗口**。没有文件写入、fsync、GPU 或 Native 对照。它只支持消除一次序列化往返。其他 caller 的非字符串键、重复键归一化、无效值、并发可变对象或失败污染行为，尚未经此样本验证。

另对同窗的两条成功几何记录，仅把 result 投影为 status、configurations_checked、shape_pairs_each、evidence_kind、physics_operations，仍保留事件自身 clock、phases、q_commands、carrier_poses 和 owner 身份。原 **152,457 / 152,609 B**，投影 **744 / 868 B**。本例检查 27 个三机配对构型、每组 121 个形状对。以两条大小差的均值乘 14,178，推算可少写 **2.15 GB，约原文件的 34%**。这两条几何记录均在 capture 完成后生成；其体积解释存储成本，不能解释此前 4.203 s 的采样段。这个外推没有改变事件行数、每行 fsync 次数或几何计算量；Native 墙钟和审阅用时改善待测。

| 优先级与落点 | 下一轮具体处理 | 成本收益、验证与能力边界 |
|---|---|---|
| **P0 · 等待合同** | 在 `validate_wait_policy/active_owner_wait_budget` 增加显式新策略；新 M2-B 组 prepare/父子/manifest/reviewer 一致绑定 W=8。保留 W1/W5。复用现有 wait-end，离线计数 >5 s READY。若走 RT14，消费本 outer 的剩余时间。 | 每 outer 仍一个绝对截止；正常快路径不多写行。实际较早 scope、ready-first、立即 fail、关门、独立 closeout 原样保留。CPU 测 stale owner/clock/receipt、5–8 s 正常 release、8 s 未 ready、早到 Camera/PLAY、重复通知/重入、晚 release 禁止续跑、配置串换和旧报告重放。Native 只在同一代表性任务验证。|
| **P1 · 普通行编码** | 在 `_write_runtime_evidence / TrackedDurableJournal._write_unlocked` 的已归一化普通 M2 行路径去掉一次 dump/load，保持锁内同步编码。保留首行 identity、保留字、序号分配、短写 poison、flush/fsync、hash、seal 的原子绑定及现有 caller 的隔离。特殊/非规范输入保留原行为，避免改动全项目序列化。 | 每个适用普通行少一组 JSON dump/load；数据量及 receipt 次数不变。不改 Native 同步、控制、学习、生命周期、owner 的持有范围。CPU 用上述窗口逐字节比对，再测并行 producer、修改传入对象、非法数/键、异常、短写、首行和 seal。独立 reviewer 应给同一语义结果。不要把窗口差值乘行数当端到端节时。|
| **P1 · 成功几何记录** | 在 `MultiRobotRuntime._common_geometry` 对本次显式紧凑表示保留完整计算、原检查顺序与失败拒绝。只投影成功 result，异常/非 PASS 保留原明细；不加 getter 或物理门。把表示版本写进 frozen；在 `NumericSourceSink.consume` 按版本处理。 | 每步约两条变小，估算前缀少 2.15 GB。source 与 proposed q/Carrier 仍保留，reviewer 可独立重建共同几何、核对准入结果/计数。失去逐字段比对 producer 的全部 local/cross 中间矩阵、追溯成功边界内部微小差异的能力。结果明确标注“独立重算结果＋摘要比对”，不能签发 full-result equality。物理、owner/receipt、Lifecycle、HAPPO 语义均不变；新字节对应新 prefix/hash。CPU 比对实际/候选/混合构型、失败原样、输入缺失/摘要篡改、原 full 格式及不同模式误用。|
| **P2 · 同源字段引用** | 后续若仍需降量，考虑 `_source_ref/_source_checks` 仅让单机 sample 或 slot 的 drive_targets 引用同 clock、同 robot、同运行的早先权威行。保留各自事件身份，reviewer 显式解引用并验证。 | 7089 三机内容相等；可移除重复数组与重复映射，减少持锁编码和审阅解码。跨引用版本/缺行与篡改处理有成本，不能把 source 获取或资格复核一起删除，不列入首轮实施。|
| **KEEP / DEFER** | KEEP 原控制、碰撞、每机真实状态、接触、A2、PoseMonitor、Camera、同步提交/读回、D12、Authority 与奖励；DEFER 首错大缓存、全量接触抽样、prefix 锁合并、复杂心跳及框架重写。 | 历史 R4/R7、完整数值相等性及专项物理研究可继续读取原 full Journal；缺失的模式或字段报告“不支持/未验证”。不伪造旧字段，不把训练缓冲改为逐 Physics JSON。|

**最小模式选择。** 现有 `compact` 主要处理 seal/结果输出；NativeTrainingHost 的 NTFS 压缩改变磁盘存放方式，TrainingJournal 另写学习记录，这些都不会使每步共同几何 result 自动变小。复用原 writer 和 reviewers，仅在原显式代表性配置上选择一种成功几何表示；默认详细表示继续可用，未来 training 可复用同一选择。此次无须通用 Diagnostic/Training 两套系统。无需引入新的硬门或保存前后窗口的大型 ring buffer。

## 综合验证与停止点

下一轮如获授权，先执行表中的定向 CPU 对照，再用一个新冻结组执行 **一次** 原自然 C1 r1/t13。相同 Actual/Capacity、唯一 Pair、初态、0.035 rad、任务、Camera、Reward 与总预算，唯一变化集中在等待与证据路径。用同一 run 的真实 token/goal/capture 对齐 Claim→停车→A2→Scanner→fresh RGBA/OFF→Authority Complete→D12 正奖励→精确交付→双退役→下一 OPEN；首错即保存前缀。单列 Timeline/STOPPED、设备清理、App.close 返回与 owned 退出。复测授权与实施由 GPT 和用户决定。

**成本比较方法。** 新旧先对齐共同前缀（至多 Physics 7090）及同一阶段的区间，再单列新跑的完整墙钟与完成数。分阶段比较 READY/TIMEOUT、>5 s 次数、entry→capture、release、行数/步、逻辑字节/步、几何字节/行、writer 次数、审阅秒/千步。比较同类消费者的审阅能力与完整性，注明磁盘、缓存、调度与终点不同。一次联合复测能验证业务和综合成本，不能分离每项改动的因果节时，也不能支持全 N50 或 HAPPO 结论。

**本轮读取与改动。** 复用了原 reviewer 归约、首错 JSON、entry_trace 的既有收尾标记及 probe_result 的最终回调时序。原 Journal 只读取字节区间 [6,259,290,010, 6,263,340,010)，同一 4,050,000 B 窗口用于定位及分类各一次；另精读其中 889,223 B 作真实编码对照。累计读取 8,989,223 B，独特覆盖约全文件 **0.064%**。没有重算整文件 hash 或重跑完整审阅。Native App、Native Physics、训练、checkpoint、Git 写操作均为 0。本轮交付一份报告与两处导航，无生产源码、配置或历史证据更改。

**Classification**　`M2_B_R1_RUNTIME_REVIEW_COMPLETE` · `HANDOFF_BUDGET_RECOMMENDATION_READY` · `CRITICAL_PATH_SIMPLIFICATION_PLAN_READY` · `AWAITING_GPT_AND_USER_REVIEW`
