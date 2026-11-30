# S4-A · Native 执行效率与训练吞吐量独立评估

**S4-A-INDEPENDENT-PERFORMANCE-ASSESSMENT-COMPLETE-AWAITING-GPT-REVIEW**

2026-11-30 · `E:/Project/IsaacLab_HARL` · `main` / `7620f5f3740ea86403d85f2a2ec5964d23cbbd02`。已核实 S3 的人工提交，开始时相对本地 origin/main 领先 8，暂存区及工作树干净。S3、S2、Phase B 维持 CLOSED。本次仅用历史 Native 回执、少量定点原始记录、当前源码和两组离线测量。全文的毫秒数凡指 CPU 实验均标出测量区间；所有 Native 数字均来自此前运行。

## 1. 调查结论

1. **主要墙钟区间已经定位到每拍共享回调。** S3-C 的 9,388.453 s owned 墙钟中，同一回调入口到 owner 释放累计 8,770.664 s。其内获取本拍实测源用去 2,355.120 s，源到释放的余段为 6,415.544 s。主线程等候与此并行；从 wait 总和推算“可消除的空等”会严重高估收益。已有数据足以缩小调查范围，尚不能给出 GPU、getter、几何、JSON 和磁盘各自的 Native 独占占比。
2. **至少两项每拍成本有独立实测依据。** 用原三机状态重跑正式联合几何，四个检查合计中位 184–284 ms/拍。另一实验取原流三个回调窗口，用正式 writer 逐行写本机 NVMe，中位 82–90 ms/窗口；同一批行一次落盘模型为 7.8–8.0 ms。前者支持复用重复变换，后者支持轻量提交边界设计。两组测量均未运行仿真。
3. **最高确定性的节省是验收数据与事后审阅。** 两个场景的 Full Journal 都约 574 kB/业务拍。S3-C 的四组扫描原件合计仅 19.22 MB；完整 Journal 为 5.43 GB。成功 measured geometry 的源钟与提交钟相差一拍，走了完整诊断投影，三个成功样本每行 152–162 kB。这里有一个无需降低安全检查频率即可调查的具体改进。
4. **有效分配机会是另一种稀缺资源。** S3-C 788 个 D12，78 个 OPEN 至少有一个 DVM 有效行，合计 81 行；其中 76 行是 r2 可选 t1 时按外部计划选择 NO-CLAIM，5 行领取了任务。本例 on-policy Actor 样本为 0。增加 D12/s 对有意义竞争、成功样本与策略改进的贡献，应在真实策略和任务实例上另计。
5. **Carrier 值得独立评估。** 7,115 个团队业务步处于运输窗口。五条原路线的六段都由线性加速度项限时；只调最高线速对本例编译步数无收益。提高运动效率能同时改变任务时序、合法集合和时间奖励，应与同轨迹下的每拍计算优化分别验收。

## 2. 从正式入口到一次 D12

父/子入口 `run_cr12_native_bounded_training.py` 读取显式 surface、冻结并重建 Force/重力、路线、ARM、Camera、观察与设备合同，初始化一次 headless App、场景、views、Camera 和当前域。S3-C 选 `s3b_arm_deadline_v1.json`，首轮外部 [0,2,3]、后续 [1,null,2]；S2-R2 选正常执行配置。两者都是 M3/N4、120 Hz，不同业务路径。M_max/N_max=10/300 是策略容量，未在这两个 episode 执行 HAPPO 更新。[正式入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [候选与冻结工厂](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [S3-C 原验收](LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md)

| 发生时机 | 关键路径上的实际工作 | 规模和证据范围 |
|---|---|---|
| 初始化/结束 | App、Stage、资产及真实设备初始化，建立同步 owner 和各机视图；最后 ACK、封印结果、停止 Timeline、释放设备和进程退出 | 每 App/Stage/episode 或设备一次。S3-C 构造 12.192 s、playing 9,341.531 s、进程峰值 working set 6.34 GB。构造、playing、业务及 owned 的起止不同。已观测 STOPPED 和自然退出，App.close Python 返回仍 UNKNOWN。 |
| 每拍 | outer 更新、Physics pre/post、取得共同边界。TeamNative 一次场景同步后为 M 台机器人取刚体/关节/挂载/接触的真实读回，校验 source/clock；消费前一笔 target 与实际反馈 | 9,458 次源边界、28,374 个每机 sample。共有 766,143 条 mounted_native_getter、226,992 条 contact_sample。每机 8 个 body 的接触视图；日志行数不是 SDK 耗时或 GPU kernel 数。 |
| 同一回调内 | 原控制器按 ROUTE、ARM、保持或 idle 生成本拍参考；执行当前/实测转移/预测/名义联合几何；prepare/commit 双目标、getter、Carrier setter 和下一拍回读；按原 owner 发布退出 | S3-C actual 9,458 次，另外三类各 9,457 次，共 37,829 次联合检查。三机各 9,457 次关节写入/配对反馈。路线活跃时才提交 Carrier 目标，idle 仍占位、产生实测并保持。关节操作近似随 M，双机几何候选随 M(M−1)/2；单候选实际细查量取决于几何及相位。 |
| 每完整 12 拍 | Bridge 在 OPEN 构造当前实际问题、封装 observation/合法集、按行为来源选择 proposal，Resolver/Authority 确定 effective；逐拍执行后在边界结算 C/R/F、reward、terminal/pre-reset，按 receipt 退役并开启下块 | S3-C 788 次结算、3 批新 Claim、5 个 binding。合法性与代价含实际 M×N 配对；Pad 到容量属于 bounded policy 分支；物理逐拍没有 300 个实际任务。真实 on-policy 才有行为 logprob、Collector、Critic 与 fixed-K 更新。 |
| 任务边界 | Claim 时依据当拍同伴位姿编路、构建离站/ARM 段；到站和连续稳定后 ON，渲染、取同源 RGB-D、WORLD 回投、custody、OFF、完整 D12 交付；失败保留旧 owner 安全保持 | 路线编译随路径边和目标数；控制随步数；采集/回投随捕获帧和像素，4 次成功而非 788 次扫描。受控取消 11 拍，零数据关闭。 |
| 记录/审阅 | 运行时生产数据、组装 Python/NumPy 投影、编码、写入、确认前缀；主服务与回调交接。Full 事后顺序读流，正式消费者复算控制/交付/扫描 | 写入与调用者嵌套。事后审阅在 Native 进程之外，另计墙钟、容量及磁盘带宽。正式学习的 rollout/update/恢复点也需单列。 |

[共享回调与主服务](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [共同 Native 取数](../../../../../../../../scripts/environments/_cr12_multi_robot_native.py) · [原几何与候选](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) · [D12 与交付](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [S3-B 的 CPU 事务边界](../20261129/LIFECYCLE_MRTA_S3_B_NATIVE_EXECUTION_FAILURE_RECOVERY_INTEGRATION_AND_CPU_VERIFICATION_REPORT.md)

## 3. 历史墙钟、有效决策与规模

| 历史 Native 或其收据派生量 | S2-R2 正常执行 | S3-C 动态恢复 |
|---|---:|---:|
| 业务时间 / intervals / D12 | 53.6 s / 6,432 / 536 | 78.8 s / 9,456 / 788 |
| Owned 墙钟 / 业务拍平均墙钟 | 7,664.703 s / 1.192 s | 9,388.453 s / 0.993 s |
| 回调入口→源完成 | 1,509.911 s | 2,355.120 s |
| 源完成→owner release（区间差） | 5,613.076 s | 6,415.544 s |
| Owned 扣除上述两段 | 541.716 s | 617.789 s |
| 并行主线程 READY wait 总和 / 次数 | 6,826.089 s / 6,434 | 8,442.504 s / 9,458 |
| READY wait p50 / p95 / max | 0.984 / 1.797 / 2.219 s | 0.859 / 1.362 / 2.453 s |
| 原 Journal / 行数 | 3,698,159,399 B / 1,012,661 | 5,426,449,253 B / 1,493,491 |
| 离线审阅及纠错成本 | 3,080.109 s，含历史修复重放 | 2,429.734 s 首遍 + 6.187 s 定向复核 |
| 至少一行 DVM 有效的 OPEN / 有效 robot 行 / 成功 Claim | 21 / 24 / 4 | 78 / 81 / 5 |
| 每 owned 小时 D12 / DVM 有效行 | 251.8 / 11.3 | 302.2 / 31.1 |

前两段回调时间来自正式独审 `raw.handoff.w8_observations.phase_timings`，各拍窗口串行。源码用 source_capture_completed−callback_entry 和 owner_released−callback_entry 聚合；表中对后者做差。源段含同步、getter、Python 处理和记录。余下 617.789 s 包含主服务、引擎及回调以外的启动关闭等。GPU 可与 CPU 重叠，不能用该余量表示 GPU 总耗时。以 r1 相位归组时，S3-C 的 5,388 个 idle 回调占 4,763.469 s，计时涵盖整队；r0、r2 当时仍在执行。S2 与 S3 的 wall/拍差异不能归因于 S3 改动。[历史 S2 审阅](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r1_carrier_startup_budget/launch01/attempt_01/s2_natural_independent_review.json) · [S3-C 审阅及计数](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/s2_natural_independent_review.json) · [聚合方法](../../../../../../../../scripts/environments/_cr12_multi_robot_handoff_review.py)

**学习效率的分母。** 本轮仅读取两份 `probe_result.json` 的 `decisions` 数组，按实际机器人对每个 `decision_valid[0][r][0]` 求和，并在 true 行比较 legal_mask、raw_action_ids 与 followup proposal。S3-C 每槽有效行数 0/1/2/3 的槽数分别为 710/76/1/1；按机器人为 [2,1,78]。76 次 NO-CLAIM 的真实合法集合均为 {t1, NO-CLAIM}。这解释了为什么“收据数”“合法选择数”“真正被策略采样数”会差得很远。可复算的简式为 `sum(flag[0] for row in decisions for flag in row["decision_valid"][0])`。reward ledger 的 next_open 只在特定完成后导出，不能作为全部 OPEN 的计数器。[S2 决策](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r1_carrier_startup_budget/launch01/attempt_01/episode_000/probe_result.json) · [S3 决策](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/probe_result.json) · [奖励观察器](../../../../../../../../scripts/environments/_cr12_nearest_reward.py)

训练吞吐宜同时报告每小时 Physics、完整 D12、各机 DVM-valid 的实际 on-policy 样本、含至少两个合法任务的竞争机会、完成/恢复 episode，另报 NO-CLAIM、冲突/仲裁和零样本更新。固定 K 每槽保留完整团队 reward、Critic 和 bootstrap。当前采样器在 DVM 与 robot_valid 交集上调用实际 Actor；不能再次将跳过 forced 行推理当作尚未实施的新加速。无效槽仍消耗物理执行和集中价值学习。按墙钟比较时另列采集、更新、checkpoint 和评估占用；改变采样分布要看独立实例/seed 的回报和完成率。

历史 M3/N50 技术短测在相异任务域/旧版本只跑两个 D12，5 个 Actor 行、2 个 Critic 槽，Reviewed 更新 8.955 s，checkpoint 397,418,687 B/1.891 s。它证明学习侧也有成本，不能用于推算本次 788 槽更新耗时。当前 10/300 Actor/Critic 输入维度 19,751/19,741，动作宽 301；每环境每槽如将全部 10 行 float32 Actor 观测和集中 Critic 观测原样长期保存，仅这两项即约 0.87 MB，不计掩码、RNN 或重复副本。历史实现有 10 个独立 Actor、1 个集中 Critic；optimizer 与区间采样负担依 K、容量、实际有效行/参与更新的 Actor 与检查点频率而变。[技术短测及原口径](../20261121/LIFECYCLE_MRTA_S3_C3_C_B_R2_STAGE_BOUNDARY_OBSERVATION_AND_NATIVE_TRAINING_RETEST_REPORT.md) · [采样代码](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_actions.py) · [训练 driver](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py)

## 4. 本轮 CPU 与本地存储测量

环境为本机 Windows build 26100、i7-13700（24 个逻辑 CPU）、Python 3.10.20、NumPy 1.26.4；E 盘为 UMIS NVMe。串行执行两种实验。历史 Native 使用 RTX 4060 Ti，此处无 GPU 计时、无 Physics 推进。脚本从仓库根用固定解释器运行，不依赖改过的生产文件。两次独立命令如下。

~~~powershell
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
$repro = 'logs/scan_assignment/20261130_s4_a_performance/repro'
& $py -B -X utf8 "$repro/bench_s3_team_geometry.py"
& $py -B -X utf8 "$repro/measure_journal_window.py"
~~~

**三机联合几何。** 从原始 #28 上下文和 3 个既有 checkpoint 定点读取共 7,688,493 B，用原三机相邻实测位姿、q、Carrier 命令、阶段与场景几何恢复数值计算。每个样本串行运行实际、实测转移、预测、名义四次生产 `validate_team_candidates`，预热一组，同输入连续测五组，附加独立 cProfile 一组。函数内部缓存保留，计时排除取样解码、上下文恢复、归档与 SDK。四次合计如下。

| 实际 Physics / 情况 | 墙钟 min / median / max（ms） | 进程 CPU 中位（ms） |
|---|---:|---:|
| 376，三机首运 | 183.47 / 183.66 / 187.30 | 187.50 |
| 4072，r0/r2 离站臂运动、r1 idle | 282.72 / 283.60 / 288.08 | 281.25 |
| 7720，r0 运输、两机 idle | 197.95 / 199.75 / 202.79 | 203.13 |

每组 36 个机器人本地变体、108 个跨机变体对，`_bounds` 调用 3,168 次。4072 另有 12 次 authored pair 精查、936 次 evaluate。单次联合检查共 27 个跨机变体对，构建 54 个侧输入，只有 9 个机器人/变体组合；在同一数值输入下复用这些 bounds 的**构建次数**最多可由 54 降至 9，仍须比较全部候选与 body 对。禁止把跨拍或 actual/predicted 相异输入误命中同一缓存。此样本给出可重复的局部问题；现场相同三拍 callback 约 1.110/1.015/1.125 s，不能从中直接减去离线毫秒数预测新 wall。[几何复算脚本](../../../../../../../../logs/scan_assignment/20261130_s4_a_performance/repro/bench_s3_team_geometry.py) · [逐次计时和输入序号](../../../../../../../../logs/scan_assignment/20261130_s4_a_performance/geometry_cpu.json)

**Journal 写入。** 从三个 checkpoint 后各取首个完整的 legacy entry→callback released 窗口，用已脱离原状态的真实行重建 writer 自有序号/身份，不取全流。每窗口三种方式交错轮换，1 轮预热、5 轮测量、每次新建同盘临时文件。三者走同一生产 JSON 编码、锁和增量哈希，验证同窗口输出身份摘要和字节数一致。正式 writer 每行 open/append/flush/fsync/close；仅编码对照把写字节函数换为空操作；一次 flush 模型从一个句柄写入、整窗末尾 fsync。后两者分别改变或取消落盘确认，只作离线对照。测量从 writer 创建后至末行及相应刷新返回，不含样本提取、构包或运行侧 `emit` 的 prefix 复制。文件系统/设备缓存未清，普通串行负载，非崩溃耐久验证。

| 窗口起始 Physics / 行数 / 编码 B | 正式逐行 ms，中位 [min,max] | 仅编码 ms，中位 | 一窗一次 fsync ms，中位 [min,max] |
|---|---:|---:|---:|
| 1203 / 154 / 549,609 | 90.24 [89.47,91.90] | 6.77 | 8.00 [7.65,8.24] |
| 4071 / 145 / 549,872 | 82.44 [80.72,96.69] | 6.46 | 7.88 [7.60,8.54] |
| 7803 / 149 / 557,307 | 83.91 [82.84,124.04] | 6.49 | 7.81 [7.47,8.09] |

同一数据改写入粒度，本机窗口墙钟中位差约 75–82 ms。该差包含开关文件、校验文件位置、调用与等待刷盘等，不能全归为磁盘物理延迟。进程 CPU 样本粒度约 15.6 ms，短窗口甚至报 0，因此报告墙钟与原样本；不当作准确 CPU/IO 拆分。后续若盘、机器、并发 writer 或负载改变须复量。即便此局部差全部可得，也没有证据表明它能消除长达约 1 s 的整拍成本。[写入实验](../../../../../../../../logs/scan_assignment/20261130_s4_a_performance/repro/measure_journal_window.py) · [各轮墙钟与进程 CPU](../../../../../../../../logs/scan_assignment/20261130_s4_a_performance/journal_window_timing.json) · [现用 writer](../../../../../../../../scripts/environments/_cr12_compact_evidence.py)

**记录放大的位置。** 正式收据的 getter 和 contact 两类占 993,135 行（66.5%）。另按 checkpoint 下标 30、200、250、320、337、350、500、640、740，分别从首个 outer_enter 到下一 outer_enter 之前计字节，9 个非随机窗口共 1,406 行、5,080,729 B。measured_geometry 占 27.8%，getter 18.7%，slot_source 14.0%，source_boundary 10.4%，contact_sample 8.0%。这些是切片字节份额。源码 `geometry_record` 仅在 result.clock 与当前 clock 一致时选紧凑成功投影；measured 转移使用上拍 sample，三个实际成功行因此进入 full_diagnostic_v1，每行 152,211 / 162,192 / 154,667 B。若 9,457 条同量级，仅这一类约 1.44–1.53 GB。可显式记录源/目标双钟与复算所需输入，失败仍保留诊断树，并验证旧/新消费者对相同转移的判断。三个样本仅离线按源钟调用现有紧凑投影、另记目标钟，统一 compact JSON 编码后约 5.7–5.9 kB/条；独审语义等价仍须另证。当前时间戳有真实语义，不能改写时钟求命中。只在最终 writer 丢字段也省不了上游构造成本。

## 5. Lightweight 与 Full Verification 的共同运行逻辑

记录模式和行为来源分别作为运行身份的两个字段。训练、冻结策略、baseline、消融与多 seed 统计使用 Lightweight；机制验收、需要原始采集和深度诊断的代表性个案使用 Full Verification。两种模式共用设备、时钟、控制、保护、Authority、Resolver、Reward、Collector、终止与扫描状态机。Full 保留当前版本及读回能力。轻量化有三处需要先明确生产语义。

- **源与交接。** 当前 runtime 在 emit 时组包、等同步 writer 返回、更新 prefix。sequential exit 提供末笔耐久收据，owner 释放且锁空后，handoff 先写 `m2_callback_released`，再在 condition 下发布并唤醒主线程。ready 检查绑定真实 clock、pending、owner/序号及 outer。Light 可用同一物理事实及相邻 source ID 建立不可变的内存收据，单列“可继续执行的已发布边界”和“已落盘边界”；故障/退出标明最后完整位置。不能将队列入队标为 fsync 成功。按 D12/关键边界小批顺序写、有界缓冲与落后计数，先采用单写者；若排队证据充分再考虑异步。实际必需证据未齐时遵循原故障处置；统计记录失败须标记 run/区间 incomplete，不能静默进入成功样本。[回调](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [handoff 发布与等待](../../../../../../../../scripts/environments/_cr12_multi_robot_handoff.py)
- **扫描与交付。** 真正的 fresh 帧先经 SDK/owned drawable 获取，按渲染源时钟、view/projection、深度与坐标系过滤、回投 WORLD 并校验 link6/Camera；随后 publish snapshot、accept/retain custody、原 D12 守卫和 Authority settlement。当前交付回调还保存/读回 PNG，验证 RGB-D/XYZ，写深度、点云与元数据，再退役。最小方案保留真实传感器、校准、回投和内容检查，先让 mode 只选择**交付端的导出及证明方式**：两种模式都关联同一已验证 custody 和精确 receipt；Light 持久化摘要、统计与内容摘要，Full 另保存原件供独审重算。先证明对正常 C、无数据 R/F、迟到/无效帧和重复交付的判定一致。以后若要省数组拷贝或释放旧 snapshot，先定位 preclaim/rearm 持有的对象、回调别名和最后使用者；不因禁存文件而绕开无效深度、真实 OFF、设备错误或交付保护。[真实 Camera 回调](../../../../../../../../scripts/environments/_cr12_camera_capture.py) · [团队接收与交付](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) · [数据校验与导出](../../../../../../../../scripts/environments/_cr12_rgbd_scan.py)
- **从生产者节省工作。** 当前 Full 既有 owned plain row 和紧凑成功投影；同一值仍可能在逐 getter、每机 sample、团队边界、每槽决策和最终结果中重复。Light 应在昂贵诊断树构造之前选择必需字段，保留学习/守卫所需内存对象，压缩相同来源的引用；现有 `TrainingJournal.slot/reviewed`、reward ledger、receipt 和轨迹 source 可复用。每个 update 的 `directory_stats(attempt)` 还遍历累计文件，长训练宜用写入增量计量加抽核。需检测 `optional_export` 的错误，区分物理业务成功和统计证据完整。无需先建设数据库、新 wrapper 或第三种模式。[训练归档](../../../../../../../../scripts/environments/_cr12_training_journal.py) · [完整训练 Host](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py)

### 从论文问题反推的轻量数据合同（讨论稿）

| 需要回答的问题 | 实际来源与建议粒度 | 长期保留、规模与可恢复性 |
|---|---|---|
| 不同策略/实例能否公平比较？ | run/episode manifest 一次。冻结工厂、scenario、学习 Host 提供源码及配置/资产/任务图哈希、实际/容量、版本环境、随机种子分流、策略或 baseline 参数/权重标识、模式、修订、超时、初始位姿/任务，必要时保留可获得的快照位置 | 保存不可变 manifest、实例和映射；每行引用 ID，KiB 级起，权重/静态 mesh 单独寻址。按同实例/seed 配对，长任务未完、TIME_LIMIT、设备故障、统计缺失分别列出，防止只统计成功案例。 |
| 哪些动作是策略选的，哪些真正生效？ | 每个 D12 的前/后 Physics、业务钟、episode/transition、发布版本、DVM 与 forced、合法集、raw proposal/decoded/effective、resolver conflict/拒绝、实际策略 logprob 仅在 sampled 行有值，NO-CLAIM 与 forced Continue 分开；取 preclaim bundle、resolver 与 Authority | actual M/N 记录，首个合法集完整、之后位图或差分+锚点，保存 canonical→capacity 映射；3×51 动作位图约 20 B/OPEN（未计字段）；十机容量 10×301 约 377 B。不要用改后的 owner 倒推原 mask。需比较选中成本与备选时，保存源位姿、目标、计价版本及动态代价输入，不能由最终 Claim 反演 proposal。 |
| 多周期占有、冲突、释放与接手？ | 每个 Claim/到站/入段/开始扫描/Complete/Release/新 F/新 Claim/退役/终态，起止钟、robot/task、相连的 binding/claim token/goal/capture/receipt ID，前后 ownership、原因、精确旧/新份数，保留失败到发布、可用到再领、再领到完成 | 稀疏事件加每槽代号；可事后重算分工、持有/等待、恢复延迟、重分配成功率、利用率、有效工作量。用任务固定 WORLD ID 关联失败和替代成功；F 的持久性受 episode 边界限制。 |
| 学习事务是否一致、训练有无效果？ | 运行内保留实际决策/合法 mask、行为概率与版本、policy state/RNN（适用时）、value、全槽 reward/done、终态 pre-reset/bad masks 与 bootstrap、returns/advantages 和已有 rollout 对齐。每 D12 存 Δτ、ΔC、reward、terminated/truncated、Authority 与学习 transition key；每 update 存 K、各机样本数/跳过、Actor/Critic step、归一化/损失、LR、耗时/内存及 checkpoint 身份 | K 槽学习对象按原生命周期使用，日常落盘以紧凑行为/更新记录为主；若要求重现某次精确梯度，还需对应权重、RNG、完整训练输入及库版本，摘要不足以重算。评估/基线按同 schema 记录行为来源；外部 proposal 禁止计作训练样本。 |
| 路线、运动回放与工作量？ | 共同源按每 D12（10 Hz）记录每机实测 base/Carrier 位姿、六轴 q/dq，静态坐标系、单位与四元数次序，事件精确拍补样，扫描时保留真实 Scanner 位姿及源时钟、标定。每拍在线累计实际路长、关节行程及各阶段步数；保留规划路径长度、转折点、候选成本 | 例：2×7+6+6 个 float32/机，三机 788 槽约 246 kB；每拍全记约 2.95 MB，另加时间键、索引、异常窗。可先比较 10 Hz 与更密记录的回放误差；分段插值不能跨故障/重置/归属变化。稀疏折线会低估实走距离，不能代替在线累计值。 |
| 是否发生过有效扫描，如何展示？ | 每次请求的设备/代、目标、源帧与时钟域、真实 pose、分辨率/内外参、有效像素/总数、WORLD 点数/范围、深度等内容摘要、custody、OFF、guard/交付结果 | 常规每请求约 KiB 级，不长期保存原始 RGB-D/PLY。实际检查及回执使论文可统计成功率；必要时按保留轨迹/场景重渲染作示意。历史像素、遮挡细节、噪声和逐点 WORLD 独立复算需要 Full 原件。 |
| 故障、统计缺口和资源开销？ | 在线计数、分位数和阶段 wall；定期记录队列高水位、丢失/不完整、未配对反馈、GPU/CPU/RSS/I/O、有效行/小时。局部 R 与 poison 分开保存首错、绑定/时钟、最近真实写入/双 getter/反馈、guard、Camera 与 owner 状态 | 有界环缓冲在事件处固化上下文，按最大预计故障窗口试定容量；硬停止只保存已有前缀。保留发生次数、丢失范围和可用证据等级。Full 才长期保存逐拍全流、全部候选、原图与点云及完整验证链。 |

量级例：仅重复 100 个与 S3-C **同长度**的 Full episode，就约需 543 GB 原 Journal 和 261 个 Native 进程小时，另约 68 个首遍独审小时。它解释了两种模式的实验价值；M3/N50 目前没有可直接代入的 episode 长度、失败率或样本密度。应对实际 N50 训练记录 bytes/D12、bytes/有效 actor 行、steps/s、每个完成任务和每个独立实例的墙钟，供论文实验预算使用。

## 6. Carrier 业务时间与控制边界

当前生产器按同伴真实占位选路线，编译 AGV/Carrier 目标和 float32 执行包，逐拍提交、停站、再经关节离站/定位与扫描合同。对时间线五次 `m2_route_begin` 的实际 waypoints 及 Native dt=0.008333333768 s 作确定性重建。每条边距离 d、最短偏航角绝对值 θ，对 quintic 取 T=max(1.875d/v, √(5.7735d/a), 1.875θ/ω, √(5.7735θ/α))，路线目标数为 3+Σceil(T/dt)。生产工作档有效线速上限约 2.98347 m/s，线性参考加速度 0.04 m/s²，yaw 0.15 rad/s 和 0.3 rad/s²。以下右列仅为固定路线将 *a* 乘 1.10 后的算术，不改变文件、不做物理准入。

| 尝试 | 路长 | 实际/原式复算步数 | 灵敏度步数 |
|---|---:|---:|---:|
| r0/t0 | 3.8728 m | 2,841 | 2,709 |
| r1/t2 | 2.4079 m | 2,241 | 2,137 |
| r2/t3 | 1.8943 m | 1,988 | 1,895 |
| r0/t1 | 4.9004 m，两条边 | 4,274 | 4,076 |
| r2/t2 | 2.4282 m | 2,250 | 2,146 |

五条路线共 13,594 次 Carrier 目标提交。并发运输窗口的并集等于关键机 r0 的 [Physics 2,2843) 和 [4530,8804)，共 **7,115/9,456 业务拍（75.2%）**。对应 source_record_started_at 墙钟并集约 6,752.1 s（含全队计算与写盘）。首运三机各有 120 拍停车观察，并发执行；r0、r2 的接续离站分别 748、690 拍，承担真实收臂、保持及安全义务。运输结束后仍有 ARM 窗口、扫描和 D12 对齐。

六段当前均由线性加速度项限时，提高单一线速上限不能减少本组目标数。示例中在**关键机、路线、并发位姿和其他阶段不变**的假设下，r0 两段少 330 拍，约 2.75 s，即约 3.5% 团队业务时间；若四任务仍完成、未计 D12 对齐，奖励时间项变化约 +0.011。r0/t1 长边的线性加速项约 23.88 s，yaw 速度项约 20.23 s，加快后可能换成偏航限时。由此不能得到现场墙钟加速或硬件能力。实际验证要覆盖重新编路、D12 取整、失败接手窗口、真实 trajectory 和末拍稳定/停车。更快也可能减少重复合法 NO-CLAIM 或改变后续竞争机会，Actor 行/小时需实测。

可先用冻结起点在 CPU 比较可行路线的 ΣT 与现有距离最短选路，等价地加快编译需另测编译本身。跨拐点非零速度或平滑路径会改变扫掠包络与保护成本；提高线性参考加速度要重新核对启动实测边界、Carrier/AGV 实际姿态、量化误差 4ε/h²、偏航及原项目 0.1 m/s² 准入预算。该预算不是厂商额定能力。OPEN 的正式 cost_matrix 是当前 Scanner 到 WORLD 目标的欧氏距离；报告选中成本、规划长度、实走路程、占用时间四者应分列。动力学改变后未来 OPEN 读到的真实位置也会改变。先 CPU 编译/原保护，再按获批范围做一段代表性 Native 运输到交付；若改动会影响并发接手，才补覆盖相交时段的验收。[实际时间线](../../../../../../../../logs/scan_assignment/s3_c_recovery/independent_timeline.json) · [生产时间律](../../../../../../../../scripts/environments/_cr12_bounded_motion.py) · [路径编译与准入](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) · [运动参数](../../../../../../../../scripts/environments/configs/cr12_m3n4_speed_r5b_v1.json) · [代价构造](../../../../../../../../scripts/environments/_cr12_multi_robot_fixture.py)

## 7. 供讨论的优化机会

优先级表示当前证据支持的**讨论或验证动作**。只有已经对齐来源的耗时或数据量才给数字。每项收益的分母不同，不将它们相乘。

| 方向 | 实际问题、依据 | 预期收益 | 语义影响 | 复杂度 | 验证成本 | 依赖 | 证据可信程度 | 建议优先级 |
|---|---|---|---|---|---|---|---|---|
| 两模式与生产端投影 | 每拍约 574 kB，source 多次展开，逐行同步落盘 | 显著减日志与常规独审；本机三个窗口少 75–82 ms 的写入对照 | 需分开内存交接与耐久水位，守卫/Actor/Critic 相同 | 中 | 中，CPU 失败注入+定向 Native | 先定轻量必记字段和坏尾语义 | 行数、字节、局部墙钟高；整机速度未知 | 可直接讨论合同 |
| 双钟几何成功投影 | 上拍 sample/当前 target 的成功结果退回完整投影，三样本约 150 kB/条 | 此类 Full 数据约 GB 量级；减少构包有额外潜力 | 显式保留双时钟、相邻输入、失败上下文与可复算性 | 低–中 | 低–中，原流定点/错误时钟负例 | 新旧独审兼容 | 三处直接观测；全局量级外推 | 可先独立小验证 |
| 几何等价复用 | 同一调用的侧 bounds 重复，四次检查 184–284 ms | 先降侧构建/细查候选重复；整拍节省未知 | 保留每个变体、跨机对和原错序，可按需同批向量化 | 中 | 中，比较全部候选/失败边界 | 用相同源、相位、版本和不可变输入定缓存范围 | CPU 同源重放强 | 可并行做等价性原型 |
| 真实源 getter/设备同步 | 源段实占 2,355 s；共享同步已一次/拍，net 与矩阵分项查询 | 若 SDK 支持批量，可能减少跨设备同步、临时数组/重复投影 | 必须同一真实拍/映射/错误传播；跨拍缓存有风险 | 中–高 | 高，CPU 无法核实 SDK fence | Native 细分取数、锁与 I/O | 总段高，内部份额未知 | 先测再改 |
| 扫描导出/内存寿命 | 双 PNG、深度/点云、重复校验和 custody 留存 | 省约 19.22 MB/本例与峰值对象；不解释数 GB Journal | 实际捕获、标定、回投、数据有效性、OFF/退役不变 | 中 | 中，正常/无数据/设备故障与再绑定 | 先分开 acquisition、custody 与交付导出 | 文件与调用证据强，速度未知 | 与轻量合同合并 |
| 渲染调度 | Headless 仍用渲染与真实回调；初始化预热、ON 与 OFF 观察各有条件 | 减少无关渲染须先证实当前 GPU 或主线程耗费 | 大范围降频会改变 fresh frame、设备健康、观察机会与 deadlines | 高 | 高，需 Native 特定 Camera 窗口 | 先查实际 GPU 活动、render product、frame 时间线 | 场景事实强，闲时可省量未知 | 暂缓全局停渲染 |
| OPEN 与 N50 数据构造 | Bridge 多处重建 assignment_problem；`legal_pair` 为每个 M×N 格重建 P 对 tuple 并查询，静态部分 O(MNP)；重复 clone、转 CPU、plain 及存整槽 | 缓存静态 goal/可行 mask、单一边界内共用 actual problem 可降低长任务 OPEN 成本及内存 | 保留真实 Scanner cost 与每次新发布的 owner/F、mask、DVM；区分 reset | 低–中 | 低–中，N4/N50、F 前后、new generation 对照 | 新实例及版本身份明确 | 源码强，wall 未量 | N50 采样前定向测量 |
| 训练归档与收益密度 | 更新目录反复遍历；技术短测 checkpoint 约 397 MB；forced 密度高 | 计数增量化、稀疏行为归档、按恢复要求设置 checkpoint 周期；改进有效样本/小时的可见性 | 不跳过 Critic 槽或改 K/时钟；任务分布、课程与策略更改须另立实验 | 低–中 | 低–中，恢复读回、对齐行为与终态 | 实际 on-policy 计数、曲线/能力域 | 实现与历史强，未来占比未知 | 先保留计数，按训练观测再简化 |
| Carrier 时间律/选路 | 首运/续运占 75.2% 团队步，六边由线加速限时 | 可减少业务拍；固定情形 a×1.1 的关键机估算 −330 拍 | 改变实际运动、争抢、奖励与路径代价 | 中–高 | 高，先 CPU 准入再真实运输/并发 | 作为独立动态版本，全组 baseline 一致 | 原步数验证强，调参仅灵敏度 | 独立讨论，速度上限单调暂缓 |
| 设备并行与服务器 | 每个 episode 保持一个原物理 owner，当前桥 E=1，单进程峰值约 6.34 GB 主机 working set | 独立实例并行可能提升总有效样本或评估 runs/day；单例不会因此自动更快 | 需隔离 stage、Camera、输出、RNG、policy version；HAPPO 同版采样/更新屏障，按实例保留完整生命周期 | 多进程中；同 Stage 向量化高 | 中–高，单/双 worker 比较有效行/s、p95、占用及失败率 | 先看 CPU/GPU/VRAM/磁盘饱和与服务器实际环境 | 有规模机制，线性收益无证据 | 可与单机调查并行规划 |
| 启动、主等待与历史验证 | 全部回调之外 S3 仅 617.8 s；READY 与回调重叠，既有原子同步/缓存已经启用 | 复用同 App 跨 episode 对短实验可能划算；对本例只摊薄启动的收益有限 | 保留每 episode 域/设备代际和必要 watchdog；避免静态资源污染 | 单纯计数低；重写调度高 | 需跨 episode 泄漏/身份检查 | 按长短作业区分 | 窗口边界强 | 不优先改 watchdog、删除安全读回或重写主循环 |

## 8. 下一步的选择与最小 Native profiling 建议

**可供选择的路线。** 若近期压力是大批 baseline/消融的数据量，先确定 Lightweight 合同、故障边界和统计读回，与 Full 的诊断双钟投影、扫描导出解耦可并行；选小规模实际输入，逐槽比较 DVM、resolver、reward、C/R/F 与 guard，经授权做真实正常扫描和取消各一个相关窗口。若压力是每个 worker 的耗时，先在下述短前缀细分回调，再选择几何缓存、源取数或写入层；同输入 CPU 等价性可以先做，不必等 GPU。若可用多机资源较早，先在冻结策略/外部 baseline 上比较独立进程的总完成率、字节/s、内存与稳定性，待 on-policy 聚合与版本边界明确再扩训练。现用 supervisor 采用 WindowsJob，正式 child 要求 headless D3D12、Vulkan=false 并启用 Camera 扩展。若服务器为 Linux，还需明确等价的进程树管理、图形后端、RTX/传感器支持、SDK 与外部资产路径；Windows 本机计时不能代表该服务器。独立 worker 共用 GPU 时同时测显存峰值、CPU/IO 争用、W8 尾延迟和聚合有效行/s，不能用主机 working set 代替显存预算。Carrier 的确定性编路筛选可与任一条路线并行，正式修改和验收需单独决策。无需为每个小优化重复整集五消费者审阅。

**建议的首次 profiling 预算（本轮未执行）。** 另行授权后可只用 **1 个 App，M3/N4 原生产起点，H=120 业务拍**，10 个完整 D12，以既有 TIME_LIMIT 收尾。前 24 拍区分初始化/热身，其后按 D12 交错对照低扰动计数开/关（记录哪个边界参与，比较 p50/p95 与字节/行数，披露相位变化）；仅 2 个左右短块开较细探针。按已知 0.99–1.19 s/业务拍估计，120 拍核心约 2–2.4 min，另预留构造、Stage、首运编译与关闭，总体约数分钟；按原平均约 69 MB 逐拍 Journal，固定头尾及 profiling 输出另计。当前 supervisor 对该显式 S3 候选期望 natural_terminal_complete；若用短 H 做获批 profiling，应单独按已有 administrative_horizon、完整 D12、有效前缀及正常资源回执解释观测，不能沿用全任务成功标签或把未完成任务记作 Release。该前缀可回答首运三机的每拍问题，不能检验 ARM/扫描/取消或学习更新。若讨论的关键决定只关心扫描/取消，应直接选择一次覆盖相应真实时序的配置，避免先花一遍仅运输的 App。原 S3 起点要到首次正常交付约 2,882 拍，取消/Release 约 4,070 拍；按 S3 均速核心约 48 / 67 min、1.65 / 2.34 GB，仅在短窗打开细采，分别在完整 D12 对齐停止。若必须看接手扫描则约 7,701 拍。上述为软估，不获自动启动许可。

**探针放在哪里。** 使用每线程单调墙钟与 thread CPU 计数，按 outer/Physics/robot/source/阶段关联；分别计共同同步、取 getter/接触、数组构造、四次几何及细查、prepare/commit/getter、投影/JSON、写入/刷盘、锁队列/owner release、D12 OPEN/finalize 和 Camera service。子调用记差值或独占区间，嵌套父项只作校验；GPU 另用短窗口设备事件/已有 profiler，显式报告 CPU 等待与设备执行的重叠，避免每 getter 强制同步。累计在内存，块末导出；另提供计数器自身开销和初始化/尾部事件，留住未解释残差。不要在每个探针再生成一条同步 Journal。比较相同源/相位、数据大小、热身和 guard 结果，匹配的窗口太少时报告范围。若 CPU 几何独占显著且等价原型有效，再改数值实现；若主要时间在同步写/构包，先实施两模式；若 wall 高而 thread CPU/磁盘低，检查 SDK fence/GPU timeline 再决定批量读或渲染调度。短前缀未产生更新，训练阶段用以后获批的既有固定 K rollout 原边界计 collection/update/checkpoint，不将它列为这次 1 App 测量的产出。

**建议 S4 完成条件。** 由用户和 GPT 选定目标实验组合（实例数、seed 数、比较方法和可用机器时间/容量），用实测每实例采集、学习/恢复和归档成本编制可执行预算。相同输入下，计算或记录方式改变后，轨迹容差、source/将提交的目标、必要保护、C/R/F、有效合法集、episode 边界与逐槽奖励/学习键应能针对性核对；行为来源独立、失败和缺失有可追溯标记，轨迹回放与对比统计可实际生成。Carrier 改动按新动态在同一实验组冻结并比较分配/完成/安全结果。报告真实 on-policy 有效行及完成经验的墙钟、波动和资源代价，同时保留 Full 的代表性机制复核能力。达到研究实验预算即可停止，无需预先承诺固定加速倍数。

**待共同决定。** （1）优先解决存储/独审周转、单环境墙钟还是并发总产出，以及计划的实验矩阵；（2）轻量模式可接受的故障前缀损失、轨迹频率、哪些个案全量留存、恢复点频率；（3）是否授权上述短前缀 profiling、要区分的第一项成本；（4）是否为 Carrier 另开参数/选路资格研究，以及服务器上的资源配额。普通 Release 后同一 pair 的 Authority 与 session/Camera 执行资格差异、自然失败终结性和完整 M3/N50 任务域继续登记；本轮评估未解决这些研究边界。未修改生产源码、测试、控制/物理配置、资产或安装包，未运行 Native、训练、更新、完整 Journal 重审或 Git 写操作。停止于 S4-A 待审。

## 证据入口

| 结论 | 复核入口与限制 |
|---|---|
| 已提交的生产基准 | [S3 关闭](LIFECYCLE_MRTA_S3_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md) · [S2 关闭](../20261129/S2_EXECUTION_LAYER_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md) · [S2-R2 正常验收](../20261129/M3_N4_S2_B_R6_H_R2_NATIVE_FORCE_DRIVE_FULL_REVALIDATION_ACCEPTANCE_REPORT.md)。保留原历史状态与原始版本。 |
| Native 时间与源 | [S3-C owned](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/owner.json) · [Native 摘要](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/native.json) · [独审阶段时间与事件数](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/s2_natural_independent_review.json) · [纠错后业务结论](../../../../../../../../logs/scan_assignment/s3_c_recovery/targeted_review.json)。原首遍附加错误与已验证 handoff 消费者分层。 |
| 局部对照与复现 | [几何样本、profile 与波动](../../../../../../../../logs/scan_assignment/20261130_s4_a_performance/geometry_cpu.json) · [写入对照与每轮耗时](../../../../../../../../logs/scan_assignment/20261130_s4_a_performance/journal_window_timing.json)。两个小脚本、两个 JSON 保存在本机已忽略的分析目录；均使用已索引的原始样本，不是 Native 速度 A/B。 |
