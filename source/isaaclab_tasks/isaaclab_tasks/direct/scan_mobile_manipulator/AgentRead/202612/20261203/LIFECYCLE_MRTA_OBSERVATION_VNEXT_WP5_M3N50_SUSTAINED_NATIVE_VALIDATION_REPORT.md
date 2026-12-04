# Observation vNext WP5｜M3/N50 正式规模持续 Native 验证

## A　当前结论

**同一 M3/N50 Native 回合完成了 500.0 业务秒、5,000 个 D12 与 5,000 次正式 vNext 投影。** 最终交付 21/50，21 项均已收臂并确认 Ready。两项已领取任务仍因真实空间占位而等待，业务在标准 Horizon 截断，旧代终态 ACK 成功。最后 288.7 秒没有新交付。本次核对没有发现生命周期、奖励、Mask 或路线安全合同执行错误。原 attempt 因重复导出业务历史在收尾时强制退出 124。该缺陷已修复，并通过原规模封存重演和独立短回合的真实停机复验，详见 F。建议提交工程收口审阅。[三个截面、终态和首错记录](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/sustained_attempt01.json) · [开发总进度](LIFECYCLE_MRTA_OBSERVATION_VNEXT_DEVELOPMENT_PROGRESS.md)

## B　配置与历史对照

历史 R16 使用 v2 任务池 draw 1、104 个许可 Pair、120 Hz 物理与 D12。外部前缀按全局任务编号分别为 r0 的 138→91、r1 的 62→71→69、r2 的 112→9，首轮按 r2、r0、r1 依次开放，其他初始行可以实际 NO_CLAIM。每机完成前缀后独立转入原 Nearest。R16 在 180 秒行政窗口止步，运行时 episode terminal=false。WP5 保留这套提案来源，将完整作业终点与标准 H=60000 交给 vNext Authority。25.6 秒和 180 秒只是同一任务轨迹的统计边界。[R16 报告](../20261202/LIFECYCLE_MRTA_S5_C_R16_OPERATIONAL_PARKING_NATIVE_AND_SUSTAINED_PROGRESS_VALIDATION_REPORT.md) · [R17 双向等待分析](../20261202/LIFECYCLE_MRTA_S5_C_R17_SPATIAL_BLOCKING_AND_TASK_ALLOCATION_OPPORTUNITY_ASSESSMENT_REPORT.md)

R16 的 provider 会在同伴有决策机会时检查其他无 binding 的机器人。vNext 新增了交付后尚未 Ready 的无主状态。WP5 入口在该机欠收臂期间保留它的未消费前缀；Ready 后仍按原合法性及分叉规则执行。该适配防止单凭同伴 OPEN 把暂时无资格的机器永久切换到 Nearest。[评价入口](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/repro/evaluate_vnext.py)

父子进程以 R16 的 draw 1 和 Lightweight 启动，零优化、零 checkpoint；WP5 使用业务时钟 H=60000，不因 180 秒结束。当前冻结 84 个直接输入和 5 项资产。R16 与 WP5 的场景、求解、任务实例、物理/运动配置和资产哈希复核一致。实际首个物理 post 1 对齐后，三机 AGV 与 Carrier 位姿、关节 q/dq、速度及 root 状态的最大绝对差均为零。启动清单中的运行资源计划从 8 小时调至 18 小时，沿用同一 soft resource wall。修改涉及已审阅的完整作业周期、Observation 和评价记录；性能差异需按所含记录开销解释。[配置与首帧独立核对](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/inputs_at_start.json) · [本轮冻结输入](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/attempt_01/preflight.json)

主运行的仓库 HEAD 为 9231644686222f493e4e06a2cf90cdf18471ac33，启动时已有 WP1–WP4 的工作区实现。原 R16 为 9bed14bb3fcddf8e1031e6df8ac7307b55d8f993。按实际启动字节而非单独按 HEAD 比较，末槽后、关闭修复前再次核验 WP5 的 84 个直接文件与 5 项资产，差异为空。任务池哈希以 0063670a 开头，任务集身份为 61cfda25，执行身份为 9122f1be。直接输入表给出 ordered draw、各 SHA-256、源文件差异和物理首帧对齐。[主回合结束时的输入复核](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/inputs_at_close.json)

## C　团队推进与作业周期

25.6 秒截面取同一 Episode 的前 256 个 D12。WP5 已交付 2/50，逐机 1/1/0，AUC 0.009296875。共 4 次 Claim，4 个决策窗含 7 个有效机器人行，1 次物理 Ready，路线 WAIT 为 0。R16 同窗也是 2 次交付，有 5 次 Claim。两版的 r1/global62 在 post 1838 交付并开始收臂。R16 当时即领 global71，post 2495 发车；vNext 在 post 2495 达到 Ready，post 2498 才领 global71 并当拍发车。该例的领取时间推后 660 拍，实际发车推后 3 拍。所有数字均为非学习评价。[截面评价与曲线](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/sustained_attempt01.json) · [逐任务同拍比较](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/pair_clocks_0256.json)

| 同一 Episode 的累计值 | 25.6 s | 180 s | 500 s |
|---|---:|---:|---:|
| 交付 / 覆盖率 | 2 / 4% | 18 / 36% | 21 / 42% |
| 逐机交付 r0 / r1 / r2 | 1 / 1 / 0 | 5 / 10 / 3 | 5 / 13 / 3 |
| 固定窗归一化 Coverage AUC | 0.009296875 | 0.187400 | 0.334132 |
| Claim / 实测 Ready | 4 / 1 | 21 / 18 | 23 / 21 |
| 有效评价行 / 决策窗 | 7 / 4 | 24 / 21 | 26 / 23 |
| 工作 / 路线 WAIT（robot·s） | 76.467 / 0 | 387.175 / 111.300 | 424.167 / 751.300 |
| 团队奖励 | 1.8976 | 17.2800 | 19.0000 |

固定窗 AUC 按交付阶梯曲线积分，使用实得奖励 ledger 的 C 时钟独立复算。23 个决策窗内的 26 个有效提案行包含 3 个外部 NO_CLAIM、7 个外部任务前缀、16 个 Nearest 选项。23 个任务提案均生效，仲裁落选为 0。逐机首次之后再领 5、12、3 次。以 capture、Pair、claim token、Authority receipt 和 binding 对齐，21 次有效 C 均唯一，旧 owner 在 C 后清除，随后 21 次物理 Ready 各有旧 Pair 证据。无主 C→Ready 共 122.342 robot·s；带 RETRACTING 区间标签的累计时间为 122.167 robot·s，前者按事件边界、后者按逐 interval 阶段计量。5,000 个 D12 的奖励逐个匹配，未见提前再领或收臂重复奖励。[覆盖率阶梯曲线](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/sustained_attempt01_coverage.png) · [逐 Claim 与奖励复核](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/sustained_attempt01.json)

业务由物理 post 2 起算，末槽从 post 59990 到 60002，累计恰为 60,000 个物理 interval。Authority 旧代 receipt 5000、consume token 4999、发布版本 5024 含 reason 3，terminated=false、truncated=true。末态 r0/global38、r2/global37 仍持有绑定，三机均无 pending，只有 r1 Ready。一次 Horizon ACK 追加 0 个物理 interval，未发生 reset 或新场景重建。两项待执行 Claim、全体扫描 makespan 和完整作业 makespan 在 500 s 右删失。本次最后一次 C 后的必要收臂已完成。[旧代 ACK、逐机器人 owner 与截断](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/sustained_attempt01.json)

在相同物理 post 上，可见两次本机 Ready 后立即领取下一项的交接。post 14558 为 r0 的 global35→107，post 24458 为 r1 的 global110→74。按 23 次 Claim 和 21 对 C/Ready 的物理 post 交叉核对，跨机器人没有两种此类事件恰好落在相同 post。机器人在同一 D12 中继续执行与同一 post 发出新的生命周期事件采用各自时钟。[逐 Pair 时钟](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/sustained_attempt01.json)

## D　动态空间协调

在准备 WP5 时复核 WP4 标准 H 的原始 Journal，发现 #202 的物理 post 2414 确有此前报告遗漏的 Station 排除。r1 正在无主收臂，r2 的 46 个基础可选项中有 29 个实际合法。global20、94、118、46 的唯一排除来源均为 r1 的实际几何，四项的正式 mask 均为假；r2 随后选择另一项合法任务。此项来自 WP4 的 draw 0，另表核算 WP5 的 draw 1。[旧运行复核证据](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/wp4_pending_station_recheck.json)

本次 WP5 的 #943（post 11306）也自然出现了这一分支。r0 当拍无 owner、pending=true，r2 则已 Ready，可以从 38 个基础候选中选择 29 个。在 9 项被排除的选择里，global35、127、29、107、11、43、101、97 均仅由 r0 的实测几何排除；r2 对 local16/global37 的提案实际生效。该实证是 Station mask 过滤，有别于提案后的仲裁落选。[8 条当拍 Station 证据](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/pending_station_witness.json)

前 1,800 槽合计 1,300 条“某候选在某拍被收臂同伴单独排除”的记录，分布在 186 个 OPEN、22 个不同的（决策机器人、任务、阻挡同伴）组合，同一候选可连续多拍被排除。有 970 个 OPEN 至少一台机器人欠收臂，4 个 OPEN 同时存在有决策机会的同伴。r0 有 401 行实测 Ready 但 DVM 为假，这些行合计 2,686 个基础候选、零合法候选。r2/global37 到截面已实等 85.8 s，最近的目标及起点阻挡见证均指向 r0；r0/global38 已等 3.4 s，目标受 r1 阻挡。该时序与 R16 的 r0/g107 和 r2/g21 互等不同。r0/g91 的 R11 egress 候选曾被并发路线 AABB 拒绝，最后在原准入允许后发车；r2/g9 在 post 4514 的 egress 原位与同伴检查均通过，同一拍发车，实际 WAIT 为零。[180 秒空间复核](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/space_1800.json)

**终点的两个持续等待可由实际站位解释。** r2/global37 从 post 11306 等到 H，405.800 s；其目标或起点持续受 r0 阻挡。r0/global38 从 post 21194 等到 H，323.400 s，目标受 r1 阻挡。最后 OPEN 中 r1 已 Ready，14 个基础候选里的 9 个被 r0 的预留 Station 排除，其余 5 个被 r0 的实际占位排除；实际合法数和三机 DVM 均为零。最后 33,951 个物理 interval（282.925 s）只出现 r0 路线等待、r1 空闲、r2 路线等待的组合。按交付、按选择、按物理工作统计得到不同长度的尾段，末 288.7 s 无新 C，最长连续 2,961 个 D12 无真实选择。原有全队等待或全队空闲的无推进判据没有触发。[终点合法集、WAIT 见证与逐 interval 后缀](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/space_final.json)

全程共 7 组带 WAIT 见证的任务，其中 3 组实等后发车（r0/g91 9.1 s、r1/g93 5.4 s、r2/g49 7.6 s），2 组同一 post 重评即发车（0 s），2 组到 H 仍未解除。相加为 751.3 robot·s。27 次记录到的 team route 检查、451 次 egress 候选评估产生 5 次 validation、2 次实际采用 egress 发车。1,149 个 OPEN 有收臂中的机器人，4 次同伴有真实决策机会。未自然出现多机同拍由收臂恢复 Ready 后相互冲突的例子。实际 WAIT 持续、正确写权和原路线复查均有记录。单凭这条轨迹无法判断改选哪一项可消除最终停滞。[发车、几何排除和资格](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/space_final.json) · [逐任务等待与路程](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/sustained_attempt01.json)

21 次交付与收臂启动的 capture_id 及 post 各自一一对应。21 个 segment 采用冻结 departure 表对应 Pair 的六轴端点，逐分量最大差为 0；21 次 Ready 均由 POSE_REACHED、物理 guards 和 121 个稳定样本确认。C→Ready 为 5.308–6.275 s。7 组 continuation WAIT 的 7,518 次重评全部带有 after_departure=true。末次工程 watchdog 实际选取 W8=8.000 s，post 60002 的回调释放距截止尚有 7.453 s；该数只覆盖最后一次等待预算。[检查过的 departure 来源](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/attempt_01/preflight.json) · [发生过的 WAIT 及发车](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/space_final.json) · [末次 watchdog 原始封存，大文件](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/attempt_01/probe_result.json)

## E　时间与空间表示

首 256 槽均成功经过正式 vNext Actor/Critic 投影，包括 252 个三机全 forced 槽。768 个真实机器人行的两项剩余时间均有效，7 个有效行有 165 个合法候选，名义运输 1.267–29.000 s、名义站内 10.692–13.217 s。r1/global62 的完整作业估计与实绩均为 20.575 s。尚未 Ready 的三项 Claim 在该截面右删失。投影单项墙钟中位数为 2.568 ms，此值只含容量投影。后续截面继续采用相同来源和固定尺度。[25.6 s 特征和实绩](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/attempt_01/part_e_256.json)

r0/global91 从 Claim 到实测 Ready 用了 65.1167 s，Claim 时静态名义时间为 36.775 s。额外实测等待 9.100 s，真实准入路线较同一发车姿态的无同伴路线多 19.275 s，姿态到位至交付比估计少 0.0333 s，三者合计 28.3417 s。r1/global93 则等待 5.4 s 后成功发车，准入路线没有增加耗时。瞬时重评但在同一 post 即获准的案例，等待计为 0。[逐 Claim 分项与删失状态](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/attempt_01/part_e_latest.json)

至 180 s 共 1,800/1,800 次正式投影（1,779 个全 forced），5,400 个真实机器人行均有两项有效剩余时间。24 个有效行上的 421 项合法候选，运输名义时间 0.717–29.000 s，站内名义时间 10.442–13.217 s。共核对 1,111 个 WAIT OPEN 的累计历时，按同一等待起点逐拍重算差为零。对 32 个有代表性的同拍快照重算 192 个有向 Start 和 21 条选中边，最大几何差 1.37×10⁻⁶ m。全部 18 个已 Ready 的 Claim 有完整实绩。无等待且路线相同的 12 项总误差为 −0.033 至 +0.050 s；另有两项同拍重评后直接发车，实际 WAIT 为零。3 项活动 Claim 在本截面右删失。容量投影耗时中位 2.721 ms。[180 秒逐 Claim 与存续上下文](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/attempt_01/part_e_1800.json)

全程 5,000/5,000 次在同一真实 OPEN 通过 M10/N300 正式投影，含 4,977 个全 forced 窗。15,000 个真实机器人行均有有效的剩余运输及站内时间。OPEN 对应 3,256 行 Ready/IDLE、1,752 行运输、1,244 行定位、3 行测量、1,234 行无主 pending 收臂、7,511 行已绑定 WAIT。等待历时 7,511/7,511 与实测起点一致，恢复运输的 794 行等待值均归零。末个 OPEN 的 r2、r0 已等 405.7、323.3 s，距截断各余一个 D12；它们的剩余名义运输／站内作业分别为 3.425／10.842 s 和 25.833／12.658 s。1,752 个运输行的剩余运输时间对齐实测交接，1,234 个收臂行的剩余作业时间对齐实测 Ready，最大绝对差约 3.3×10⁻⁷ s。[正式来源、阶段与时钟](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/attempt_01/part_e_final.json)

26 个有效决策行按 r0/r1/r2 合计含 99/364/171 个基础候选，筛后各有 73/218/133 个实际合法候选。424 条合法边的名义运输为 0.717–29.000 s，名义站内为 10.442–13.217 s。候选 Station 至同伴 Actual AABB 的有效余量为 0.014–4.077 m（424 项），至 Reserved AABB 为 0.014–3.738 m（320 项具有效预留）。Goal disk 为 −0.865–4.592 m，全队 30,000 个有向 Start disk 为 −0.856–8.103 m。46 个选取的同拍窗口独立重建了 276 个有向 Start 及 23 条实际选中边，最大差 1.37×10⁻⁶ m。r0/r1 分别有 401/2,829 行实测 Ready 却无合法候选，基础候选合计 2,686/39,606 个。[几何复算、有效性和行内候选数](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/attempt_01/part_e_final.json)

21 个 Claim→Ready 完整样本中，有 15 项无等待且路线一致，2 项同拍重评零等待且路线一致，2 项实等且路线一致，1 项无等待但改线，1 项实等且改线。名义总时长减实际时长为 −28.342 至 +0.342 s。逐项从实际减名义中扣除实等和同一发车姿态的有符号改线路程时间，剩下 −0.050 至 +0.033 s，中位 −0.008 s。逐项数据保留运输、到站交接、定位、测量至 C 和 C 至 Ready 时钟。两项仍在 WAIT 的 Claim 仅计已经观察到的等候。[21 项分解与 2 项右删失](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/attempt_01/part_e_final.json)

## F　运行接入与工程问题

WP5 从 R16 的实际 Sources 与同一 Native 监督器接入现有 vNext 生产 Bridge。除了暂时无资格时保留外部前缀，还在评价 wrapper 中保留原每槽 settlement 并忽略 R16 在 #1800 返回的行政停止标志。Horizon 及真正业务终止仍由原生命周期事务执行。非阻断观测器从同一 sealed OPEN 调用正式容量投影，轻量保存投影身份、来源时钟、选中边、连续间隙、真实 WAIT 与阶段。评价没有构建学习网络，亦没有生成 Actor 训练样本。这些是该评价的接入与观测改动，现有运行截至 180 秒未发生需修改运动、生命周期或学习代码的首错。[前缀适配 CPU 核验](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/repro/check_source.py) · [投影检查](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/repro/check_observation.py) · [正式 OPEN 轻量采集](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/repro/wp5_observation.py)

**原运行的首个工程故障位于业务结束后的 Lightweight 封存。** Journal 的 5,000 次结算均已封存，first_failure=null。随后 stop intent 关闭目标写入，+0.093 s 开始写 probe，+17.140 s 写完 406,219,631 B，+38.453 s 主线程收到停止。原封存的 multi_robot.business 与 lifecycle_reconnection.business 各含一份 5,000 行 decisions 及一份 5,000 行 blocks。后续主线程还要深复制并保存 result。原 trace 到监督器 60 秒边界都未记录 simulation_stop_before。监督器强制结束，exit=124，remaining=[]。原运行的物理 STOPPED、Camera 资源销毁、App.close 开始或返回均缺少肯定证据。原 stop intent、写出完成和主线程接收三个时间由同一 monotonic 时钟测得，余下时间无法再细分到某一行 Python。[原始关闭 trace](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/attempt_01/entry_trace.jsonl) · [原监督器退出](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/attempt_01/owner.json)

修复复用既有 Lightweight 的 D12 事件投影与已发布的 experiment_prefix，在公共运行时生成两份业务摘要之前先构造小型 business_history。显式记录 OPEN 和结算数、最后一个 OPEN 和最后一个结算块、Journal 目录和两种事件名；故障中允许最后 OPEN 与已结算末块不同。共同入口需要的 blocks_completed 计数、slot、terminal、首错和 prefix 字段继续发布。运行中的 bridge 仍向评价、训练和旧代 ACK 提供原列表。Full 原始数组和既有档案采用旧合同。新 Lightweight 读者按版本和 hash 链使用历史投影，早期 OPEN 的详细 proofs 和逐块完整 boundaries 不属于该投影。[轻量摘要](../../../../../../../../scripts/environments/_cr12_lightweight_recording.py) · [公共运行入口](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [独立短复验入口](../../../../../../../../logs/scan_assignment/20261204_observation_vnext_wp5_closeout_retest/repro/verify_native.py)

录制相关 12 项 CPU 回归及共用 Full/Compact 日志、入口、运行时和监督器 28 项测试、17 个子例均通过。用例覆盖空 Bridge、活动 OPEN 多于已结算块、首错现场、Full 与 Lightweight 两种输出及既有录制合同。另取既有 398 槽 M3/N4 原档案逐键对照末两行和其他字段。对 WP5 原始 406,219,631 B probe 的两个镜像按真实 5,000 OPEN、5,000 已结算块重演，用原 5,000 个只读 D12 块恢复 Journal 游标，由正式 LightweightJournal 写出独立新 seal，再经 CompactRecorder 做结果深复制、保存和读回。原末端 main result 未完整发布，外层对象使用原 probe 构造。新 probe 为 1,106,567 B（约缩小 367 倍），外层结果为 4,584,194 B。seal 加 probe 写入 0.0261 s，外层深复制 0.0186 s，外层保存 0.0673 s。读回确认 5,000 次结算、21 次交付、1 次 ACK、末 post 60002、truncated。原封存 SHA 和新封存 SHA 分别保留。[原规模 CPU 重演读数](../../../../../../../../logs/scan_assignment/20261204_observation_vnext_wp5_closeout_retest/closeout_replay.json) · [重演程序](../../../../../../../../logs/scan_assignment/20261204_observation_vnext_wp5_closeout_retest/repro/bench_closeout.py) · [录制回归](../../../../../../../../source/isaaclab_tasks/test/test_cr12_s4b_recording.py)

独立 M3/N50 将 H 缩为 120 个 interval，保持 draw 1、5 项资产、vNext、原监督器和 60 s 关闭条件。第 10 个 D12 在 post 122 真实 TIME_LIMIT，旧代 receipt 10、token 9、一次 ACK、零额外物理步、零 reset。以停止意图为起点，主线程在 +0.031 s 收到停止，Timeline.stop 在 +0.125 s 返回，+0.187 s 收到 STOPPED，三路 Camera 释放均返回 complete 且无错误，+0.281 s 源端 shutdown 返回，+0.328 s 进入 App.close。监督进程树自然退出 0，forced=false，remaining=[]，总墙钟 102.047 s。Python 侧 App.close 返回标记未落盘，最后保存的 result.output_complete=false；这里按 trace 和监督收据分别报告。与主运行前十槽的 122 份物理轨迹、120 个 interval 阶段及 10 次 OPEN 的原始/有效提案、合法 mask、DVM 逐值相同。两次运行各自封存。[短回合源码指纹](../../../../../../../../logs/scan_assignment/20261204_observation_vnext_wp5_closeout_retest/attempt_01/preflight.json) · [真实终态](../../../../../../../../logs/scan_assignment/20261204_observation_vnext_wp5_closeout_retest/attempt_01/native.json) · [物理停止与 App 调用](../../../../../../../../logs/scan_assignment/20261204_observation_vnext_wp5_closeout_retest/attempt_01/entry_trace.jsonl) · [三路资源释放](../../../../../../../../logs/scan_assignment/20261204_observation_vnext_wp5_closeout_retest/attempt_01/result.json) · [监督退出](../../../../../../../../logs/scan_assignment/20261204_observation_vnext_wp5_closeout_retest/attempt_01/owner.json) · [前缀对齐](../../../../../../../../logs/scan_assignment/20261204_observation_vnext_wp5_closeout_retest/prefix_comparison.json)

## G　R16 对照、逐机工作量与资源开销

R16 在 1,800 个 D12 内交付 19/50，逐机 4、11、4，归一化 Coverage AUC 为 0.19138889。有 22 个决策窗、25 个有效机器人行、22 次 Claim，实际路线距离逐机 18.584、11.226、15.492 m。累计工作 387.758 robot·s、路线 WAIT 151.942 robot·s。历史主阻挡为 r2/global21 与 r0/global107 的相互目标/起点占位。比较的 AUC 由 Authority 的交付时刻分段积分，分母为 50 × 窗长。[重算的历史截面](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/r16_reference.json)

| 180 秒共同业务窗 | R16 | WP5 |
|---|---:|---:|
| 扫描交付与完成比例 | 19/50，38% | 18/50，36% |
| 归一化 Coverage AUC | 0.19138889 | 0.18740000 |
| Claim / 有效行 / 决策窗 | 22 / 25 / 22 | 21 / 24 / 21 |
| 逐机交付 | 4 / 11 / 4 | 5 / 10 / 3 |
| 工作 robot·s | 387.758 | 387.175 |
| 路线 WAIT robot·s | 151.942 | 111.300 |
| 空闲及其他 robot·s | 0.300 | 41.525 |
| 运输实际 XY 距离总和 m | 45.303 | 46.415 |
| 团队收益 | 18.280 | 17.280 |

WP5 在 #1800 未终止，第 1801 槽沿原 App 和业务时钟继续。三个初始外部 NO_CLAIM、7 个前缀和 14 个 Nearest 决策行都出自实际评价 provider；前缀完整消费，零分叉。18 次交付已全部实测 Ready，累计无主 C→Ready 为 104.525 robot·s。7 项前缀按真实交付转交后，Nearest 面对的 Scanner 位姿已改变。r2 第三次 Claim 时两版都是 40 个基础／32 个合法候选，同伴均预留 g91、g93。R16 在 #683 的 g131／g49 距离为 0.128／0.573 m；WP5 在 #744 则为 1.858／1.274 m。两项均合法，各自最近的任务因此不同。r1 的第六次 Claim 也发生了排序变化。这里比较的是给定同一任务实例与提案规则下**完整周期变化后的实测轨迹**。由这一次轨迹无法单独估计各子机制效应或学习收益。[同窗对照](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/sustained_attempt01.json) · [逐任务时钟、真实合法集及选择](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/pair_clocks_1800.json)

| 500 s 累计工作量 | r0 | r1 | r2 |
|---|---:|---:|---:|
| 有效行 / Claim / C / Ready | 7 / 6 / 5 / 5 | 15 / 13 / 13 / 13 | 4 / 4 / 3 / 3 |
| 运输时间 s | 65.533 | 57.425 | 50.108 |
| 定位时间 s | 30.342 | 76.333 | 17.792 |
| observation / scan hold / completion hold s | 1.008 / 0.117 / 0.200 | 1.008 / 0.317 / 0.617 | 1.008 / 0.075 / 0.117 |
| 无主收臂执行 s | 29.800 | 75.042 | 17.325 |
| 路线 WAIT s | 332.500 | 5.400 | 413.400 |
| 空闲及其他 s | 40.500 | 283.858 | 0.175 |
| AGV 运输期间实测 XY 距离 m | 18.906 | 12.340 | 15.325 |

监督器墙钟为 55,763.859 s（15 小时 29 分 24 秒，包含启动与强制回收）。首个 chunk 墙钟 27.229 s，其余 4,999 个相邻 D12 的墙钟中位 11.234 s、P95 14.105 s、最大 30.686 s。投影本身平均 3.120 ms、中位 2.636 ms、最大 13.590 ms，不含物理、特征来源构建及落盘。27 次 team-route envelope 计时合计 0.555 s。5 次 egress 编译合计 9.496 s，5 次 validation 合计 0.763 s。独立采样 1,854 次的进程树 RSS 峰值为 6,446,985,216 B（6.00 GiB），整卡占用峰值 4,511 MiB，采样间隙的峰值与进程专属显存未知。Lightweight 实验链共 78,768,339 B，原末端额外导出的 406 MB probe 另计。[分阶段统计与查询耗时](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/sustained_attempt01.json) · [原资源采样](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/resources.csv)

原 probe 的 frozen_scenario_reuse 记录了 Native 进程 728,811 次冻结场景查询，728,810 次命中、1 次实际构造、0 次失败。构造 0.155 s，其中含一次 mesh 挂载及 OBJ 解析 0.127 s。IK、Station 和 route 各自的独立命中率未记录。[原始场景计数，大文件](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/attempt_01/probe_result.json)

## H　约束净增量与遗留事项

WP5 沿用原 Stage、Pair、W8、egress、Mask/DVM、Resolver、Force Drive、停车条件、120 Hz、H=60000、团队奖励及归一化尺度。运行接入只适配原外部前缀在无主收臂时的暂停、持续至真实终点、同拍非阻断投影和证据采样。长期 WAIT 的约束净增量为零。未据本次覆盖率改变任务优先级、准入、超时释放或死锁恢复。

本回合观察到 21 个完整周期及普通 TIME_LIMIT。50/50 扫描、全部收臂后的成功、同拍成功与 H 的优先级、多机同拍再 Ready 后争抢同一任务均没有在这条轨迹上发生。完整成功和最后一次 C 后继续结算的 Native 证据来自已有 M3/N4，标准 H 的真实 U1、短 H 跨回合及恢复 U2 来自 WP4。WP5 的 26 行是非学习提案机会，本次没有构建网络或更新 checkpoint。原运行与关闭修复的复验各有独立的源码、H 与输出目录。[WP1 周期与终止合同](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP1_IMPLEMENTATION_REPORT.md) · [WP4 Native 和学习边界](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP4_NATIVE_AND_LEARNING_VALIDATION_REPORT.md)

## I　工程收口建议

**建议将 WP5 与 Observation vNext 提交 GPT 和用户作工程收口审阅。现有证据支持在另行授权后开展 M3/N50 标准 H 的正式训练。** WP1–WP4 已覆盖完整成功和真实学习更新，本次以同一 500 秒 Episode 补足了持续执行、观察、动态空间协调和标准 TIME_LIMIT。收尾故障的影响集中在末端记录输出，原规模 CPU 写读和独立同场景短 Native 均已复验。原 500 秒 attempt 的退出码仍为 124。修复版直接观察到的正常监督退出来自短回合，本次未重跑修复版的 500 秒 Native。

这次 Nearest 评价只有 23/5,000 个窗口有实际选择。三机长期 WAIT 和空间封锁已经得到解释，学习能否在可选窗口内提高推进效率留给正式研究。实际 500 s 墙钟约 15.49 小时，也应计入正式训练资源安排。本轮未启动正式训练、U8 续训、多 seed 或消融，现有 checkpoints 和原实验数据均保留。里程碑提交待用户决定。[修复版工程证据](../../../../../../../../logs/scan_assignment/20261204_observation_vnext_wp5_closeout_retest/closeout_replay.json) · [主回合完整截面](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/sustained_attempt01.json) · [开发总进度](LIFECYCLE_MRTA_OBSERVATION_VNEXT_DEVELOPMENT_PROGRESS.md)
