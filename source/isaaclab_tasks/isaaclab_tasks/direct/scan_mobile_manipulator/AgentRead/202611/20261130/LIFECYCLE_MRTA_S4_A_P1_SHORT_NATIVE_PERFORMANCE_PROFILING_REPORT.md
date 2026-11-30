# S4-A-P1 · 三机首运短前缀 Native 性能测量

**日期**　2026-11-30，北京时间。**基准**　`main@7620f5f3740ea86403d85f2a2ec5964d23cbbd02`，相对本地 origin/main 领先 8。开始时暂存区为空，工作树已有 S4-A 主报告及两份导航修改。S4-A 已通过 GPT 审阅，S3、S2、Phase B 已关闭。

**S4-A-P1-SHORT-NATIVE-PERFORMANCE-PROFILING-COMPLETE-AWAITING-GPT-REVIEW**

唯一一次正式 Native App 达到 **120 个业务 Physics intervals、10 个完整 D12、1 s 逻辑业务时间**。Owned 墙钟 **143.609 s**。在两个详细测量块的 24 个业务拍中，共享回调平均 **809.70 ms/拍**，其中联合几何计算 **425.79 ms**、生产记录入口 **204.61 ms**。两项处于同一回调的不相交调用分支，合计约占 77.9%。主线程在 D12 边界承担少量额外几何及记录工作。这个比例可用于选开发切入点；完整 episode 的加速比仍待实际改动后验证。

源采集平均 237.61 ms，其中 **137.81 ms 在产生 Full 记录、63.32 ms 在两层守卫**；81 次已包裹的实际 getter 返回合计仅 0.57 ms。此窗口首先值得讨论的是记录路径以及守卫中可复用的纯数据。单独将 getter 合并成批或调整渲染缺少收益依据。若重点是 worker 墙钟，优先在同输入上验证几何复用。若重点是实验规模和独审周转，优先讨论双时钟成功记录与 Lightweight 必记及耐久合同。这两项决定可并行。[计时汇总](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/timing_summary.json) · [前缀独立核查](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/prefix_review.json) · [S4-A 离线评估](LIFECYCLE_MRTA_S4_A_INDEPENDENT_PERFORMANCE_ASSESSMENT_AND_OPTIMIZATION_OPPORTUNITIES_REPORT.md)

## 测量设计与版本边界

从正式父入口选择原 S3 `s3b_arm_deadline_v1.json`，只在显式 `--s4-a-p1` 下冻结 `s4_a_p1_first_transport_v1` 与探针源码，传入同一 child 和 runtime factory。actual M/N=3/4、capacity=10/300、Force Drive、120 Hz、D12=12、Full Verification、external proposal [0,2,3]。首运使用真实路径、控制目标与反馈；实验身份及 120 拍行政 horizon 用于分类，不触发自然成功、release、任务失败、更新或扫描。原 W8、设备及所有物理保护继续执行。parent/child 的短前缀收口与自然终态判据分别匹配自己的显式身份。[正式父子入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [surface 冻结](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [合同重建](../../../../../../../../scripts/environments/_cr12_m2_a_representative.py)

每个线程保留一棵嵌套调用树，分别记录 QPC 墙钟和 `GetThreadTimes` 线程 CPU。独占时间为父调用扣除同线程已包裹子调用之和，未包裹的子工作仍计入上层，锁等待与设备返回期间仍推进墙钟。调用计数及小数组均保存在 RAM，子进程在 teardown 前写一次，未额外逐行记 timing Journal。详细模式局部代理 writer 所用 JSON 编码与 fsync，计量 guarded native callable 的原始返回；未全进程替换标准库或强迫 GPU 同步。线程 CPU 时钟公布的分辨率为 100 ns，但在本机 0.25 s 忙循环中实测非零跳变为 15.625 ms，短小叶节点应按多拍累计解读。主线程 root 与回调 root 可同时在途，其墙钟不能相加。外部每 2 s 采样 NVIDIA 板卡利用率/显存，包含共享显卡上的其他活动，仅作背景。[探针实现](../../../../../../../../scripts/environments/_cr12_s4_p1_profiler.py) · [精确时钟与调用树](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/attempt_01/s4_p1_timing.json) · [板卡样本](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/board_sample.csv)

以真实 origin 后的 `post` 划分业务块：1、2 热身；3、6、9 参考，仅保留 root；4、7、10 粗测；5、8 详细。参考窗仍有 wrapper 旁路。粗测覆盖 source、每机样本/接触、几何、控制、emit/Journal、D12。细测继续拆 local/cross geometry、guard/identity、SDK callable、源/证据打包、JSON、append 与 fsync。原 Journal 的 owner 时钟（系统 monotonic）独立于新增 QPC；两者边界相近但函数范围和时钟分辨率不同。本轮并未生成 GPU kernel 级或逐 PhysX 步的设备时间。

启动前校验 158 项直接输入、32 项资产，父子重建相符。定向原 CLI/TIME_LIMIT 回归 3 passed、21 deselected；P1 行政结果正例与 6 项负例覆盖结束状态、绑定与计数。CPU 检查安装前后 3 条相同 owned 行所得字节及前缀 SHA 相同，异常对象原样传播、计时栈可恢复。启动命令如下，工作目录 `E:/Project/IsaacLab_HARL`。

~~~powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/20261130_s4_a_p1/attempt_01 --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json --surface-horizon 120 --surface-request-wall-s 14400 --surface-owned-wall-s 25200 --s4-a-p1
~~~

## 运行、终止与资源

| 实际观测 | 数值及解释 |
|---|---|
| 入口与进程 | 父进程仅发起 1 条 App 命令，child PID 35156、App attempts=1、exit=0、forced=false、owned tree 剩余 0。headless D3D12，Vulkan=false，Camera 扩展 0.2.9、GPU 0。 |
| 物理与事务 | pre/post 各 122，origin=2，第 3–122 拍构成 120 个业务区间，末源 sim_time=1.016666720 s。10 次 finalize、10 笔奖励结算，奖励合计 −0.004。首次外部分配 r0/t0、r1/t2、r2/t3；对应三个 binding 留存，末状态 [1,0,1,1]、所有者 [0,−1,1,2]。 |
| 行政结束 | 最后 authority_receipt_id=10、facts_consume_token=9，终态历史 ACK=1、无逻辑重建，terminated=false、truncated=true。C/R/新 failed-pair、扫描交付、任务 Camera/adapter 退役、学习更新均为 0。 |
| 保护与反馈 | 三机各有 121 笔位置/速度双目标提交与下一拍真实反馈配对，未配对 0。actual 几何 122 次、measured/nominal/predicted 各 121 次，全部通过。现有接触守卫、源检查及目标链实际运行。 |
| 启动与关闭 | App 构造 11.425 s。Stage open request 调用 6.375 s，至 OPENED callback 共 8.047 s；随后 demo create 3.625 s。stop intent 至 STOPPED 0.437 s，至进入 App.close 0.656 s。三路渲染资源均释放且错误表为空，source shutdown 返回，子进程自然退出。App.close 的 Python 返回及独立物理停稳证明仍为 UNKNOWN。启动日志记录一条 omni.usd level 1 “Stage opening or closing already in progress”，随后观察到 OPENED、实际读取和行政结束。 |
| 内存与存储 | 子进程关闭前 RSS 5,723,947,008 B，历史峰值 working set 6,124,158,976 B。Full Journal 19,850 行、77,826,756 B；QPC 原始汇总 312,987 B。两者各保留一份。 |

19 项独立短前缀检查全部通过。可从原始 Journal 追溯 clock、feedback、geometry、ACK 和资源事实。Journal SHA-256 为 `3f5c21bade13c0168af9c27938ab3aa0880bb6fa42db3c41833612313b5497c2`。生产父子回执与独审脚本可分别定位。[冻结与配置](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/attempt_01/pilot.json) · [Native 回执](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/attempt_01/native.json) · [Owned 进程回执](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/attempt_01/owner.json) · [关闭与 Stage 事件](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/attempt_01/episode_000/entry_trace.jsonl) · [奖励明细](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/attempt_01/episode_000/nearest_reward.jsonl) · [前缀复核](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/prefix_review.json)

## 墙钟、探针扰动与历史比较

原生产时钟覆盖 122 个回调，包括两个初始化边界。入口→真实源完成累计 **27.949 s**，真实源完成→owner release **65.875 s**，合计 **93.824 s**。其中业务 120 拍占 91.668 s。主线程 READY 等候 **86.957 s** 与回调并行，重复累计会高估成本。Owned 余下 **49.785 s** 包含启动、Stage、outer update、主线程工作及关闭等。劈分到 CPU 调度、PhysX、GPU 等各自的独占成本仍为 UNKNOWN。S3-C 完整历史的相同两个回调区间为 2,355.120 s 和 6,415.544 s，合计 8,770.664 s；READY 8,442.504 s，owned 9,388.453 s / 9,456 业务拍。短任务放大固定成本，也缺少 ARM、近距离与采集相位。[生产时钟分组](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/prefix_review.json) · [S3-C 完整运行报告](LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md)

下表每行均为业务拍。回调 root 为 `run_legacy`，含实际交回 owner 的外围逻辑；主线程 root 为 `after_outer_update`，独立的交接等待取自原日志。单位 ms/拍。CPU 为该 root 所在线程的累计执行时间均值。

| D12 块 / 模式 | 拍数 | 回调均值 / p50 / p95 | 回调最小–最大 | 回调 CPU 均值 | 主线程均值 / p95 | 原生产入口→release 均值 |
|---|---:|---:|---:|---:|---:|---:|
| 1、2 热身 | 24 | 700.46 / 617.01 / 929.51 | 587.00–937.66 | 634.77 | 13.67 / 139.05 | 700.42 |
| 3、6、9 参考 | 36 | 767.95 / 693.62 / 977.70 | 578.41–980.20 | 695.31 | 14.14 / 165.79 | 767.33 |
| 4、7、10 粗测 | 36 | 778.72 / 708.04 / 1039.15 | 591.89–1058.83 | 700.95 | 14.90 / 171.80 | 774.31 |
| 5、8 细测 | 24 | 809.70 / 753.64 / 1025.81 | 489.46–1141.97 | 732.42 | 14.69 / 144.21 | 806.63 |

按 QPC 均值，粗测相对参考多 10.77 ms/拍（1.4%），细测多 41.75 ms/拍（5.4%）。原生产时钟同向。参考、粗测、细测每 12 拍在 outer→release 范围均为 1,864 行，平均每块分别为 6.590、6.593、6.586 MB；数据量接近。块内运动状态、首尾事务、线程调度与磁盘条件仍有差异，所得差值只能作扰动量级指示。CPU 空调用校准的中位数为直接调用约 47 ns、旁路 225 ns、详细探针 1,483 ns，相对直接调用增加约 0.18 / 1.44 µs。该校准覆盖空函数的计时框架；生产 wrapper 的开销还随调用深度、路径和载荷变化。单次 Native 内所有参考窗皆启用了 root 及 wrapper 旁路，绝对零探针开销未知。

用 S3-C 已有索引仅读 10 个 D12 末端各 128 KiB。旧生产计时的 Physics 14、26、38、50、62、74、86、98、110、122 约为 671/656/672/656/500/750/500/563/734/516 ms；本次相同位置 QPC root 为 606/605/578/686/489/611/743/503/665/646 ms。不同式样的耗时在逐块比较中双向变化；旧 H=14400、本次 H=120，部分规划预算与 H 有关，时钟、版本及机器负载也不同。该点查用于说明波动，未重审历史 5.43 GB Journal。[历史端点与统计口径](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/repro/summarize_timing.py) · [分布及逐块结果](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/timing_summary.json)

## 详细窗口中的生产调用链

下表为 D12 5、8 两块，共 24 拍的回调。调用数为每拍平均，包含时间是该线程同一标签的各次调用之和，self 扣除已装探针的子调用。p50、p95 对每拍累加值取分位数。单位 ms/拍。父子行之间不能累计。

| 生产位置 / 作用 | 次/拍 | 包含墙钟均值 | p50 / p95 | self 均值 | 包含线程 CPU 均值 |
|---|---:|---:|---:|---:|---:|
| TeamNative.capture_boundary，三机真实源 | 1 | 237.61 | 233.90 / 287.84 | 0.29 | 180.34 |
| NativeBaseProvider.capture_post_physics，机器人状态 | 3 | 92.42 | 86.73 / 111.80 | 10.28 | 70.31 |
| MountedNumpyAdapter.read_contacts，接触 | 3 | 142.05 | 141.59 / 158.24 | 6.30 | 106.77 |
| guarded_native_call，含保护、快照与产生日志 | 83.75 | 196.64 | 195.36 / 238.55 | 10.60 | 148.44 |
| runtime._guard，含当前 owner/clock/identity | 526.75 | 59.67 | 60.14 / 70.40 | 59.67 | 13.02 |
| runtime._source_checks，检查三机动作后实测 | 3 | 69.50 | 66.67 / 87.10 | 57.28 | 66.41 |
| validate_team_candidates，联合几何 | 3.83 | 425.79 | 377.68 / 582.91 | 33.52 | 419.92 |
| validate_slot_geometry，本机候选 | 34.50 | 162.91 | 145.36 / 216.38 | 162.91 | 164.06 |
| cross_geometry，跨机候选 | 103.50 | 229.36 | 204.02 / 324.46 | 229.36 | 233.07 |
| runtime.emit，构包并产出 Full 证据 | 149.33 | 204.61 | 201.84 / 244.22 | 16.93 | 218.75 |
| TrackedDurableJournal.write | 149.33 | 177.69 | 173.60 / 212.35 | 2.87 | 210.29 |
| _append_bytes，实际逐行同步 | 149.33 | 154.91 | 150.22 / 184.55 | 29.24 | 195.96 |
| os.fsync，逐行持久化调用 | 149.33 | 125.67 | 122.41 / 146.56 | 125.67 | 181.64 |

**不重复计数的回调分解。** 从调用树叶子向上归属 self，先归联合几何 425.79、emit 204.61，再归 runtime guard 59.67、剩余 source_checks 59.16、两种 guard 和数组快照以外的 capture_boundary 工作 27.88、其余 adapter guard 子树 14.66、array_snapshot 8.61、其他 9.32 ms，合计约 809.70。几何及 emit 占总量的 52.6% 与 25.3%。这个划分用于表达调用包含关系；其中守卫和 source_checks 仍含实际检查，不能将整段视为可删除。两线程每个业务 root 的独占墙钟与独占 CPU 分别闭合到各自根，时钟分辨率和采样位置限制了短叶节点 CPU 的解释。

**几何的作用。** actual、measured、nominal 和 predicted 分别覆盖现场与将提交目标的不同安全输入，回调内相关外层调用均值约 111.55、119.23、105.14、104.69 ms。部分 D12 边界派发移至主线程，主线程平均还有 0.17 次/拍、9.72 ms/拍；两侧合计每个业务拍约四次校验，几何工作约 435.51 ms/拍。后者是函数工作量，不能从 owner 总时间直接扣减。S4-A 的同源 CPU 离线四次检查中位 184–284 ms，样本、当前几何与运行环境不同。本轮确认几何处于 Native 关键路径，已有 54 次侧构建对应 9 个唯一机器人/变体的源码事实，尚未测量复用后的加速率。[联合与跨机几何](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) · [离线几何样本与计时](../../../../../../../../logs/scan_assignment/20261130_s4_a_performance/geometry_cpu.json)

**真实源的内部。** 在 237.61 ms 的 source 子树内，用不交叠叶子归属，emit 137.81、runtime guard 49.73、adapter guard 其余部分 13.59、快照 8.61 ms，其余约 27.87 ms，含原始 getter、接触及采样逻辑。已覆盖的 81 次 getter callable 返回合计 0.57 ms。source 以外还有真实的 _source_checks。全部回调的 adapter guard 含子项约 56.48 ms/拍（182.2 次），当前 identity 调用约 9.53 ms。prepare/commit/feedback 分别约 3.82 / 6.06 / 4.82 ms；kinematic-target hook 约 9.49 ms，含自己的检查。共享同步、未包裹的 scene update、驱动提交至 GPU 完成的间隔及 PhysX/kernel 执行都未独立定时，无法由 getter 返回快推得零设备等待。[三机采集](../../../../../../../../scripts/environments/_cr12_multi_robot_native.py) · [挂载 SDK 及守卫](../../../../../../../../scripts/environments/_cr12_mounted_numpy_adapter.py) · [采集后的源检查](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

**记录的作用。** 在 emit 内，owned_packet 约 9.99 ms，Journal.write 的后代包括 _write_unlocked 174.82 ms、_append_bytes 154.91 ms；所有已包裹 dumps 约 12.87 ms，fsync 约 125.67 ms。主线程每业务拍另有约 2.08 行、append 1.69 ms。原始记录中 measured geometry 为 18,392,516 B（23.63%），其后为 mounted getter 12,912,716 B、slot source 10,319,747 B、source boundary 7,259,131 B、contact sample 5,494,662 B。predicted/nominal 各约 0.74 MB，可用于比较记录形状。双时钟 measured 成功投影值得单独处理；单由字节规模无法推算其节省的 wall。S4-A 的逐行写入离线中位数 82–90 ms，同窗一次 fsync 为 7.8–8.0 ms。本次运行实际 Journal 带 NTFS 压缩属性，旧离线测试目录没有此属性。调用范围、文件系统与实时负载也不同，所列差异不能归因于压缩或某一硬件等待。本机线程 CPU 以约 15.625 ms 跳变，许多 fsync 短调用的累计 CPU 甚至大于其墙钟，不能按差值推断磁盘等待；write/flush/fsync 的内核及设备内部分摊为 UNKNOWN。[Journal 生产实现](../../../../../../../../scripts/environments/_cr12_compact_evidence.py) · [逐事件原始字节](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/prefix_review.json) · [离线写入对照](../../../../../../../../logs/scan_assignment/20261130_s4_a_performance/journal_window_timing.json)

**D12、GPU 与未覆盖相位。** 主线程多数 after_outer_update 只花约 0.04 ms，包含 D12 服务时出现长尾。细测的两个 begin_block / finish_block 分别平均约 9.0 / 18.1 ms/次，其余主线程工作包括边界控制与几何派发。单独修改 D12 解决不了逐拍几何或证据路径。本机 RTX 4060 Ti（8,188 MiB）在业务窗内取得 51 个板卡样本，GPU busy 均值 22.84%、p50 15%、p95 70.5%、最大 100%，显存 p50 3,358 MiB、范围 3,325–4,047 MiB，memory busy p50 17%。共享板卡、2 s 采样不能归因到当前进程和指定 SDK 调用。真实 RGB-D、任务内 Camera 取消/OFF、Release/再分配、ARM 全弧、近距复杂几何、实际 N50 OPEN、HAPPO 更新和多环境竞争均超出本次短前缀。设备 teardown 与任务内 Camera 退役具有不同身份。[板卡采样](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/board_sample.csv) · [D12 与调用路径明细](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/timing_summary.json)

## 后续 S4 优化机会与选择

A 表示证据足以讨论具体实施合同，B 表示先做同输入原型或局部验证，C 表示决策还依赖特定业务相位或真实负载，D 表示当前收益有限或语义代价过大。任何节省都以所列调用或数据规模为分母；候选的父子耗时有交叉，整机收益需要改后实测。

| 类别、方向与源码 | 当前依据及可减少的成本 | 复杂度、依赖及需核对的语义 |
|---|---|---|
| **A · Full 双时钟成功记录**，`geometry_record` 及其独审 | measured 单类 18.39 MB / 121 条，另两类约 0.74 MB/类。清晰记录 source 与 target 各自时钟，可先改善存储、转录及读回；按同类相近尺寸估计本前缀约有十余 MB 的空间，实际字节及 wall 尚待定。 | 低–中。先定版本与复算引用，逐条对齐 sample、candidate、target、序列/哈希；错误时钟、保护失败及不完整输入继续有完整上下文。CPU 可先验证旧流兼容和坏引用。 |
| **A · Lightweight / Full 在生产端分流**，runtime.emit、owned_runtime_packet、TrackedDurableJournal | 首运每拍 emit 204.61 ms，含实际耐久调用 125.67 ms，源子树内已发生大量记录。轻量产物在构造大型投影前分流可同时减构包、行数、持久化及独审负担。Full 代表性样本继续逐项可追溯。 | 中。先由用户/GPT 确定必记字段、耐久水位与掉电/坏尾容许范围。保留实际业务守卫和物理输入、因果与策略键、DVM、Critic、逐槽 reward、失败/扫描收据。两模式做相同输入对账、恢复及短写负例。可在 CPU 开始合同与等价验证。 |
| **B · 每次联合检查内复用 bounds**，validate_team_candidates、cross_geometry | 几何 425.79 ms/回调，跨机 229.36 ms。M 机、每机 V 变体的跨机组合按机器人对数与 V² 增长；三机三变体有 27 对，54 侧构建只对应 9 个唯一侧。可省重复构建，所有候选仍需检查。 | 中。限定在同一调用、同一不可变输入及相位，核对全部候选/顺序、最小净空、首错与阈值邻域。先试同输入缓存并计数，再根据剩余开销决定是否向量化。单 worker 墙钟优先时可先做。 |
| **B · 分批持久化与证据生成时机**，Journal._append_bytes、handoff 水位 | 本次 149.33 次 fsync/回调，调用在 owner 释放前，离线合并写有明显局部差距。行数与记录类型决定收益。原始可触及上限与 A 的 emit、构包同源，收益不能叠加。 | 中。须有上项轻量耐久合同，区分内存已交接、磁盘已确认、故障最后一条可复核记录；先测短写、异常、flush 与 D12/退出前缀。Full 的持久化承诺单独决策。 |
| **B · 守卫中的不可变身份与重复投影**，MountedNumpyAdapter._guard、runtime._guard | 新发现。runtime guard 约 527 次、59.67 ms/回调；adapter guard 内又验 view/identity，部分路径重复 plain/deepcopy。先计相同不可变输入和复制次数；只有去掉这些重复的部分能转化为收益。 | 中。按同一 API 边界验证 current view、owner/lock、generation、时钟前后与异常路径，对源更新、设备重绑和失配作负例。保留现场读取与前后保护，不按整拍缓存 guard 结果。 |
| **B/C · OPEN 与 N50 构造**，LayoutBTrainingScenario.legal_pair、MultiRobotBridge | S4-A 发现某些静态 pair 查询在 M×N 上反复遍历 P 对，以及同一边界重建 problem。当前 M3/N4 D12 begin/finish 各约 9/18 ms/次。CPU 可先做 N4/N50 同边界收据与 mask 对照；实际 N50 净收益须用对应采样。 | 低–中。仅共享同次已发布 problem；保留真实 Scanner cost、owner/F 版本、generation、mask、DVM、Critic 全槽与新 reset。当前首运优先级低于每拍两大项。 |
| **C · SDK 批读、设备同步与渲染调度**，TeamNative、mounted adapter、multi_robot_camera | 81 次已测 getter callable 总返回 0.57 ms/拍，不能据源段 237.61 ms 推算 SDK 批处理收益。板卡采样见峰值但无法拆 fence、PhysX、相机或其他进程。 | 中–高。只有需选 GPU/渲染方案且能改变决策时，才在真正 ARM/ON/OFF 相位关联设备事件与帧。保留同一 Physics 身份、接触映射、freshness、deadline 和设备故障传播。 |
| **A/C · 扫描导出与内存寿命**，rgbd_scan、capture、交付 custody | 轻量模式可先定义只对真实收据导出什么；历史同例约 19.22 MB 的可选导出规模。本轮实际扫描为 0，端到端耗时与峰值收益未知。 | 中。可先讨论格式和保留期；采集/交付/取消时机改动须真实验正常、无数据与重绑定，保留标定、回投、OFF 与退役。 |
| **C · 训练归档、checkpoint 及有效策略行/小时**，bounded_continuous_training、training_journal、actor/critic collector | 本轮为外部指定，HAPPO=0。S4-A 的旧技术短测有约 397 MB checkpoint；高 forced 密度影响有效 Actor 样本。成功经验数、DVM 有效行与固定 K 的 Critic 槽和原始业务拍应分别计数。 | 低–中。只有正式 on-policy 负载出现后才知道归档/更新份额，可按需增量计数和控制存档频率并检验恢复。保留每个学习槽、策略版本和计算顺序。 |
| **C · 独立 Carrier 运动效率**，planar_contract / bounded_motion | 历史首运和续运占 75.2% 团队步，S4-A 给出加速度灵敏度。可能减少任务所需业务拍，进而影响墙钟；P1 的 120 拍由行政上限给定，无法验证路线或 makespan 改善。 | 中–高。独立冻结运动版本，先做 CPU 准入，再按授权观察满程与并发，复核加速度、轨迹、保护、抢占和奖励。与计算/写盘优化分开比较。 |
| **C · 多 worker / 服务器**，bounded child、collector 与策略版本屏障 | 单进程峰值约 6.12 GB 主存，本机板卡峰值样本 4,047 MiB。独立实例可能提高聚合有效行/小时；单例时钟及共享显存都不足以预测并发倍数。 | 中–高。等到有目标硬件、任务域与计划采样规模，再比较固定策略单/双 worker 的主存、显存、I/O、尾延迟与有效样本，隔离设备、Stage、RNG 及归档。 |
| **D · 缩短 READY/watchdog、去掉保护、整局降渲染、仅提高速度上限或改主循环** | READY 与回调重叠；实际源正确性、每拍几何、D12 和控制反馈属于业务合同。S4-A 历史全回调以外仅 617.789 s。既有阶段未显示这些措施能在维持行为的同时释放主要成本。 | 当前不建议。短 episode 的启动固定成本可在日后实际连续作业中按代际摊销，重写调度或跨代复用需独立验证资源寿命；单纯按 wall 降低 timeout 或修改业务尺度没有计时依据。 |

**把局部收益换算到本次窗口。** 以 24 个细测拍为分母，若等价实现将回调内几何墙钟降低 25%，其余工作固定，每个回调约少 106 ms（13.1%），此窗口累计约 2.55 s。若另一个记录方案把 fsync 调用区间降低一半，相同口径约少 63 ms/拍（7.8%）。这两个例子是供选目标用的条件算术。达到该比例的可能性、工作是否移至主线程或退出阶段、以及完整任务缩短多少，均须改后观察。

**推荐顺序及备选。** 单 worker 每拍墙钟为首要目标时，先对联合几何做等价原型，并行确定双时钟成功记录的 Full 读回格式；随后按轻量合同验证生产端投影和持久化策略，再看 guard 纯复制占比。若近期受存储和独审周转限制，则先做双时钟记录、轻量必记与耐久合同，把几何原型作为并行选项。先前优先调查的 SDK 批读和渲染可后移。Carrier 的目标是减少完成任务所需的 Physics 数，多环境和训练衡量的是同一策略版本的有效 Actor 行或完成经验/墙钟；这三个指标各自评价，不将未知加速比相乘。

现有证据足以选择第一项 CPU 等价原型和记录合同，无需再做广覆盖 Native profiling。有待用户与 GPT 决定的事项是先优化 worker 墙钟还是存储/独审预算、Full 是否接纳可独立复算的双时钟成功摘要、轻量模式故障时可容忍的最后耐久水位，以及是否单列 Carrier。只有某项选择确实依赖未发生的扫描、N50、训练或并发时才补该相位的证据。本轮止于待审。

## 实际文件、读回与权限

生产侧只新增 [可选探针](../../../../../../../../scripts/environments/_cr12_s4_p1_profiler.py)，修改 [父子入口与行政回执](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py)、[显式 surface 身份](../../../../../../../../scripts/environments/_cr12_surface_contract.py)、[从冻结配置重建](../../../../../../../../scripts/environments/_cr12_m2_a_representative.py)。探针源 SHA-256 为 `e50b0e330a6b175f749c37fd3a968467d3ca458b8ea946477b95e81c832a4f1e`。历史 surface 默认分支继续使用原终止判据。

本机独立输出组为 `logs/scan_assignment/20261130_s4_a_p1/`，按仓库现行规则被 Git 忽略。锚点为[原始 Full Journal](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/attempt_01/episode_000/probe_trace.jsonl)、[业务结果](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/attempt_01/episode_000/result.json)、[原探针运行摘要](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/attempt_01/episode_000/probe_result.json)、[原始 QPC 计时](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/attempt_01/s4_p1_timing.json)、[统计汇总](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/timing_summary.json)、[前缀核查](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/prefix_review.json)、[板卡 CSV](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/board_sample.csv)、[进程输出](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/attempt_01/console.txt)。分析与采样有三个本地脚本：[短流核查](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/repro/check_prefix.py)、[时钟/历史点查汇总](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/repro/summarize_timing.py)、[板卡采样器](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/repro/sample_board.py)。前两者可在仓库根目录离线复算；第二条会按历史索引点读约 1.25 MiB。命令默认输出 stdout。

~~~powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 logs/scan_assignment/20261130_s4_a_p1/repro/check_prefix.py logs/scan_assignment/20261130_s4_a_p1/attempt_01
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 logs/scan_assignment/20261130_s4_a_p1/repro/summarize_timing.py logs/scan_assignment/20261130_s4_a_p1/attempt_01
~~~

工程变动限于测量与此次行政结束接线、上述本机证据、本报告及两份导航。实际消耗 1/1 App，0 次额外 Camera 实验，0 次训练/更新/checkpoint；无 installed package、资产、控制/物理参数或历史产物清理变动，无 Git 暂存、提交或历史操作。S4-A 原评估、脚本与结果保留，S3、S2、Phase B 维持 CLOSED。
