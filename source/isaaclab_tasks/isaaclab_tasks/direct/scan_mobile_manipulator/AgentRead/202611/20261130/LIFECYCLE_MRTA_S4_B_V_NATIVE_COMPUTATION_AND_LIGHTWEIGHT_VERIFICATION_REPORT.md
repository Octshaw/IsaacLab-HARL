# S4-B-V · Native 计算性能与 Lightweight 动态恢复验证

2026-11-30 · Windows / Isaac Sim 4.5 · 三台 CR12 仿真机器人，实际 M/N=3/4，策略容量 10/300，120 Hz，D12=12。

**两次授权 App 均已完成。分类为 S4-B-V-NATIVE-COMPUTATION-AND-LIGHTWEIGHT-VERIFIED-AWAITING-GPT-REVIEW。** Full 在同规格首运实测几何均值下降 44.16%，并完成全部双时钟行复算。Lightweight 自然完成 4/4，原失败、释放与跨机接手链成立，788 个业务块及封口可完整读回。与历史 S3-C 同为 9,456 个业务间隔，owned 从 9,388.453 降至 5,404.750 s，完整业务吞吐为原来的 1.737 倍。

## 实验身份与对照条件

起始分支 main，HEAD `7620f5f3740ea86403d85f2a2ec5964d23cbbd02`，领先本地 origin/main 8 个提交，index 为空。S4-B 的工作树实现与 CPU 证据已经 GPT 接受。两次实验均使用原 surface 父入口、child 重建、同一 runtime 工厂；全新输出组在本机 Git 忽略区。运行前确认 E 盘可用 183.74 GiB，GPU 为 NVIDIA GeForce RTX 4060 Ti，驱动 610.60，板卡空闲显存 6,236 MiB。与各自历史基线比对，32 个冻结资产哈希以及 scenario、scene_contract、Force Drive、重力、时间律、定位、扫描、accepted window、失败配对、surface_budget、limits 相符。Full 冻结 160 个直接输入，Lightweight 159 个；Full 多一个 P1 探针。Full 短流采用行政终止，Lightweight 使用 H=14,400 的自然合同。外部 proposal、0 on-policy；未启动学习器更新。

```powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s4_b_v/full_prefix/attempt_01 --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json --surface-horizon 120 --surface-request-wall-s 14400 --surface-owned-wall-s 25200 --recording-mode full --s4-a-p1
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s4_b_v/lightweight_recovery/attempt_01 --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json --surface-horizon 14400 --surface-request-wall-s 14400 --surface-owned-wall-s 25200 --recording-mode lightweight
```

[Full 冻结输入](../../../../../../../../logs/scan_assignment/s4_b_v/full_prefix/attempt_01/pilot.json) · [Lightweight 冻结输入](../../../../../../../../logs/scan_assignment/s4_b_v/lightweight_recovery/attempt_01/pilot.json) · [S4-B 实现与 CPU 依据](LIFECYCLE_MRTA_S4_B_COMPUTATION_AND_LIGHTWEIGHT_RECORDING_OPTIMIZATION_REPORT.md) · [历史 P1](LIFECYCLE_MRTA_S4_A_P1_SHORT_NATIVE_PERFORMANCE_PROFILING_REPORT.md) · [历史 S3-C](LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md)

## Full 同规格 Native 性能

|指标|A 历史 P1 Full|B 本次 Full|测量分母|
|---|---:|---:|---|
|业务间隔 / D12 / 观察时长|120 / 10 / 1.0 s|120 / 10 / 1.0 s|均正常 TIME_LIMIT|
|Owned / playing wall|143.609 / 113.078 s|124.563 / 98.437 s|1 个 App，含相应固定开销|
|App 构造|11.425 s|7.779 s|child 计时|
|首末业务根计时跨度 / 每拍|101.327 s / 844.39 ms|86.949 s / 724.57 ms|首个根开始至最后一个根结束 / 120|
|回调均值 / p50 / p95|809.70 / 753.64 / 1025.81 ms|629.85 / 602.73 / 792.57 ms|P1 详细窗，同为 24 拍|
|回调范围|489.46–1141.97 ms|471.25–834.82 ms|详细窗|
|联合几何 / 本机 / 跨机|425.79 / 162.91 / 229.36 ms|237.74 / 150.82 / 55.29 ms|每详细拍包含时间|
|Full emit / 其中 fsync|204.61 / 125.67 ms|207.75 / 129.25 ms|每详细拍，父子区间有包含关系|
|owned packet / JSON 编码|9.99 / 12.87 ms|8.86 / 11.36 ms|每详细拍|
|源采集 / runtime guard|237.61 / 59.67 ms|246.67 / 61.37 ms|每详细拍，含嵌套调用|
|原 owner 入口→release 均值|806.62 ms|626.42 ms|详细窗原生产时钟|
|主线程详细窗均值 / p95|14.69 / 144.21 ms|11.58 / 116.57 ms|每窗各 24 拍，含 D12 结算|
|Full Journal 行数 / 字节|19,850 / 77,826,756|19,850 / 60,159,443|每行同步合同|
|measured geometry 字节|18,392,516|758,264|同为 121 行|
|峰值进程工作集，close 前|6,124,158,976 B|6,161,047,552 B|Native 回执|

短前缀 owned 下降 13.26%，业务根跨度下降 14.19%，24 拍几何均值下降 44.16%。跨机分支从 229.36 降到 55.29 ms/拍。measured 行总字节下降 95.88%；全 Journal 减少 17,667,313 B。Full emit 和 fsync 的实际均值略升，不能把节省的存储字节换算为此次同步耗时节省。36 拍参考窗回调均值由 767.95 降到 648.19 ms，36 拍粗测窗由 778.72 降到 659.61 ms。探针版本一致；两次板卡采样分别 51 / 43 个，平均板卡忙碌率 22.84% / 27.63%，平均显存占用 3380 / 3808 MiB。两次独立运行的主机负载、启动时长、实例身份均有差异。[原 P1 汇总](../../../../../../../../logs/scan_assignment/20261130_s4_a_p1/timing_summary.json) · [本次原始计时](../../../../../../../../logs/scan_assignment/s4_b_v/full_prefix/attempt_01/s4_p1_timing.json) · [Full 数值与计时读回](../../../../../../../../logs/scan_assignment/s4_b_v/full_prefix/review.json)

## Full 连续流的数值复算和行政结束

正式 `NativeAndNumericSink` 重建场景上下文及 `FormalNumeric`。以 Journal 实际行序号和字节偏移供给源流。122 个真实 team source、122 次 actual、各 121 次 nominal / predicted / measured，共 485 次。121 个 measured 行全部为 `compact_measured_v2`，从 prior #246 / step 1 到 current #445 / step 2，最后一对 #19659 / step 121 → #19820 / step 122。核对时钟、实际 q、carrier pose、机器人与候选，重算形状及工件结果，数值读者首错为空。错误时钟、缺引用及失败诊断已有 S4-B CPU 反例。三机各有 121 次双目标提交和 121 次真实反馈；19 项独立短前缀核查均通过。三组 binding 保留，0 Complete / Release / failed-pair / 扫描，truncated=true、terminated=false，行政 ACK=1。相机释放、timeline STOPPED、退出码 0，监督树无残留。App.close 开始可见，Python 返回值无单独回执。独立读取、计时汇总和数值复算合计 28.449 s。[数值读者](../../../../../../../../scripts/environments/review_cr12_formal_servo.py) · [本次读回入口](../../../../../../../../logs/scan_assignment/s4_b_v/repro/verify_full.py) · [Native 结束](../../../../../../../../logs/scan_assignment/s4_b_v/full_prefix/attempt_01/native.json) · [监督退出](../../../../../../../../logs/scan_assignment/s4_b_v/full_prefix/attempt_01/owner.json)

## 动态恢复的因果链

业务原点是 Physics 2。以下序号为完成的 Physics step。r2/t3 于第 240 块（2882）先完成；r0/t0 于第 315 块（3782）完成、随后领取 t1。在此期间 r1 原 r1/t2 binding 一直有效。原 ARM monitor 的起点是 2363，参考段的 IK 终点和实际入段 q 保存在 m2_arm_started。4059 到期时，原监视器记录 deadline=1696、fixed_feedbacks=1696、目标误差比 948.404。失败窗口携带三机最近一次真实 position commit / feedback、目标读回和源引用。Lightweight 记录支持核对监视器的实际计数与边界，未对 1696 拍的每一条名义和受限指令独立重放。

r1/t2 在同拍进入 pre-ON 取消。最初取消事件请求 OFF；后续独立 OFF 观测确认 updates_enabled=false、product_event_count=0，Camera 退役回执确认 cancelled_before_on、当前请求无数据、Authority receipt 已验证。失败后的 11 拍走 CANCEL_HOLD，4070 在第 339 个完整 D12 由原 Authority 结算，唯一新增 failed-pair 为 (r1,t2)。这次尝试无成功扫描或原件。同伴窗口中 r0 在为 t1 离站，r2 保持可分配状态。未发生全队终止。

同一 4070 边界的下一 OPEN（块 340）保存了领取前的状态：ownership=[−1,0,−1,−1]，t2 未完成，三个机器人均有效；DVM=[false,false,true]。r1/t2 mask=false、r2/t2=true。raw action IDs=[1,4,2]，NO-CLAIM 解码为 −1，effective=[1,−1,2]。原 Resolver 的唯一 winner 是 r2；旧 r1/t2 与新 r2/t2 的机器人、claim token、capture ID 均可区分。生产路线入口用此时的队友实际源生成 peer disks。轻量块保留 route 起止、源引用和运输轨迹；完整规划输入树及逐形状中间量由 Full 保存。取消至释放 11/120=0.09167 s，释放至新领取同一 Physics 边界为 0 s。[实际业务链和收据](../../../../../../../../logs/scan_assignment/s4_b_v/lightweight_recovery/review.json) · [执行链与路线入口](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)

## Lightweight 自然终态与扫描交付

4 个不同任务、5 次尝试、5 个 binding，5 份精确收据逐份匹配 Authority、Camera 及 Adapter 退役。4 份为正常完成，1 份为无数据取消。每项成功均能联结 ON、fresh 帧、实际深度过滤和 WORLD 点云摘要、内存 custody 哈希、正常 OFF 观察与交付。扫描源对应的实际关节状态与同拍轨迹逐值一致。校验读者核对内外参维数、源身份、像素和点数摘要、RGBA 哈希及交付时序。实际内容校验和点云计算发生在运行时；事后保留的摘要不支持逐像素重开。[正式轻量记录](../../../../../../../../logs/scan_assignment/s4_b_v/lightweight_recovery/attempt_01/episode_000/experiment) · [完整读回数据及扫描元数据](../../../../../../../../logs/scan_assignment/s4_b_v/lightweight_recovery/review.json)

|机器人 / 任务|请求 generation|实际渲染源帧|收到帧时的已完成 Physics|Complete / 交付 Physics|有效 WORLD 点|
|---|---:|---:|---:|---:|---:|
|r2/t3|0|2892|2871|2882|307,200|
|r0/t0|0|3800|3779|3782|307,200|
|r2/t2 接手|1|7722|7701|7706|283,323|
|r0/t1|1|9477|9456|9458|262,341|

四组均为 640×480。帧时钟、接收时的已完成 Physics、交付 Physics 分列。扫描元数据保留源时钟分子/分母、固定目标、实际 Scanner WORLD、ROS optical→WORLD、内参、深度及点云哈希。r2/t2 与原 r1/t2 的定位参考给出相同的固定 WORLD 目标，接手到真实完成用时 (7706−4070)/120 = 30.300 s。失败到释放的 11 拍内，r1 的实际关节相对起点最大位移 1.3133×10⁻⁷ rad，峰值 |dq| 为 7.6700×10⁻⁵ rad/s，Carrier 位姿各分量保持；同窗 r0 实际关节最大位移 0.08585 rad。失败拍的 r1 控制反馈 #4059 对应 prior step 4058，position getter 等于入段受限 q，velocity target getter 为六个零。

最终 owner=[−1,−1,−1,−1]，terminated=true，truncated=false，Terminal ACK=1，逻辑重建 1 次。788 次 finalize，每块 12 拍；4−0.004×78.8=**3.6848**，逐块账本核对无差异。进度 0→1/4→2/4→3/4→4/4 的业务秒为 0、24.0、31.5、64.2、78.8，与历史 S3-C 的实际完成块相同。按块初完成率积分到终态得到 **29.175 s**，占观测窗平均进度 37.02%。该指标描述任务完成进度。[奖励原始账本](../../../../../../../../logs/scan_assignment/s4_b_v/lightweight_recovery/attempt_01/episode_000/nearest_reward.jsonl)

|机器人|实际 AGV 路程 m|完成量|运输目标数 / 对应秒|有绑定执行秒 / idle 等待秒|合法选择行|
|---|---:|---:|---:|---:|---:|
|r0|8.774016|2|7115 / 59.292|78.8 / 0|2|
|r1|2.409076|0|2241 / 18.675|33.9 / 44.9|1|
|r2|4.323522|2|4238 / 35.317|54.3 / 24.5|78|

路程按连续实测 AGV WORLD 平移累加。运输目标的实际提交数与返回数相同，对应秒按 120 Hz 换算。执行秒取完整间隔排除 IDLE_MAINTENANCE；工作量包括有绑定的观察、等待扫描、保持和安全取消。原始 slot 和 interval 的相位在状态转换边界有一拍的取点区别。独审保留每机逐相位计数及六轴关节行程。78 个 OPEN 有合法选择，合计 81 个 DVM 有效行；5 个领取和 76 个主动 NO-CLAIM。有效行中 decoded 与 effective 差异为 0。forced 行独立保留，实际 on-policy 样本为 0。

**实际保护与证据等级。** Runtime 计数 9,458 次团队源边界与 scene update、37,829 次联合候选检查，与 9,458 个 actual 加三类各 9,457 次一致。生产链对当前源执行 actual / measured / nominal / predicted 数值检查，接触与 owner 保护继续工作。三机末态 source_valid=true、session 均无 pending；本次末段 session 的 commits/feedback 分别配平于 6495、7095、7348。轻量轨迹保存 9,458 组三机采样，其中 9,457 个从业务原点到终态的连续状态构成 9,456 个业务间隔。数值复算全部几何和原始扫描重开属于 Full 的证据等级。

## 综合性能、文件与关闭

|指标|A 原 P1 Full|B 新 Full|历史 S3-C Full|C 新 Lightweight|
|---|---:|---:|---:|---:|
|业务 intervals / D12|120 / 10|120 / 10|9456 / 788|9456 / 788|
|完成数 / 业务观察秒|0 / 1|0 / 1|4 / 78.8|4 / 78.8|
|Owned wall / playing wall s|143.609 / 113.078|124.563 / 98.437|9388.453 / 9341.531|5404.750 / 5365.250|
|含启动的 owned ms / 业务拍|1196.74|1038.02|992.86|571.57|
|D12 / owned 小时|250.68|289.01|302.16|524.87|
|合法选择行 / owned 小时|75.20|86.70|31.06|53.95|
|完成任务 / owned 小时|0|0|1.534|2.664|
|核心记录逻辑 B|77,826,756|60,159,443|5,426,449,253|9,737,176|
|整个 attempt 文件数 / 逻辑 B|16 / 82,003,598|16 / 64,330,614|40 / 5,526,183,122|803 / 90,414,203|
|整个 attempt NTFS 分配 B|41,152,544|32,268,320|2,670,800,928|52,826,144|

A、B、C 首运 step 1–122 的三机 AGV/Carrier 3×4 WORLD 变换、q/dq、Carrier WORLD 速度逐分量一致。用第 1 块结束到第 10 块结束的 108 拍，A/B/C 分别 **92.386 / 78.877 / 57.626 s**。A/B 取探针该块末次根调用结束，C 取提交块头的 monotonic wall；C 沿用自然合同，未安装详细 P1 探针。C 第 1 块到第 788 块的相同 writer 取点覆盖 9,444 个间隔、5,344.785 s。C 的 playing wall 包括启动 Physics；C 每个业务拍的独立回调、几何与 fsync 分项 wall 未采集。[首运实际状态对照](../../../../../../../../logs/scan_assignment/s4_b_v/first_transport_sources.json) · [原始计时与磁盘汇总](../../../../../../../../logs/scan_assignment/s4_b_v/comparison.json)

C 和 S3-C 的分母、结果、完成时钟一致。C 的 owned 减少 **3,983.703 s（42.43%）**。这支持本代表场景的单环境端到端收益，包含几何、记录、扫描导出以及不同时次的负载差异。Full 同窗可单独观测到跨机计算降时和 measured 行缩小。C 与 S3-C 各运行一次，不能从端到端差值单独估计取消导出或每次 fsync 的墙钟贡献。

**文件与耐久。** 788 个 D12 文件和 1 个 seal，均通过正式读者对连续块号、事件序号、前块哈希和文件内容的验证。最后可信块 788、through sequence 1,455,658、累计 9,737,176 B，seal SHA-256 为 `4db369ffde7586d64b787c937139c79a8363889344c39f4ab70c4085eb258f54`。含封口平均 12,357 B/D12、1,030 B/业务拍。0 个 partial、无坏尾、recorder failure=null，experiment_status=terminated。成功发布的 789 个文件各经过一次短写检查、flush、数据文件 fsync、Windows write-through 改名。计数来自已成功返回的生产代码路径；未做系统调用级计时或掉电测试。

|C attempt 内容|文件数|逻辑 B|NTFS 文件分配 B|
|---|---:|---:|---:|
|核心 D12 与 seal（含扫描摘要）|789|9,737,176|11,415,552|
|result.json 和 probe_result.json|2|79,856,114|40,857,600|
|冻结输入、奖励、进程、关闭等其他回执|8|808,215|528,416|
|Camera 启动元数据|3|3,628|12,288|
|console.txt|1|9,070|12,288|
|业务扫描 PNG / NPY / PLY、详细探针文件|0|0|0|

按文件句柄读取 NTFS AllocationSize，目录及 MFT 元数据未计；历史 S3 attempt 当前含一份事后独审文件。本次离线审阅、板卡采样位于 attempt 外。Kit 还在原安装环境的日志目录记录了 B 的 830,227 B、C 的 841,092 B，唯一路径可由各自 console 的 Logging to file 行定位。C 的两个现有结果快照约占 attempt 逻辑字节的 88.3%；大量小块的分配粒度也有代价，已登记供真实训练负载评估。C 的细分 writer 缓冲峰值未知；Native close 前进程峰值工作集 6,225,346,560 B，外部 2 s 抽样读取的 OS 生命周期峰值 6,242,111,488 B。[进程资源](../../../../../../../../logs/scan_assignment/s4_b_v/lightweight_recovery/process_sample.json) · [磁盘统计实现](../../../../../../../../logs/scan_assignment/s4_b_v/repro/compare.py)

**读回、资源及边界。** C 对所有轻量块做状态判定和完整顺序读回，并与独立奖励 JSONL 逐块核对，2.033 s，最终 errors=[]。历史 S3-C Full 业务独审用时 2,429.734 s，定点复核 6.187 s；两种读者的验证范围不同。开发本次离线统计时，初版把区间结束步当成起点，另一次对已去掉环境维的 effective 又取了一层索引。两次诊断与修正都有保留，最终复核读取同一份原始证据。运行时代码未改动，也未重复事务或重启 App。[轻量验证脚本](../../../../../../../../logs/scan_assignment/s4_b_v/repro/verify_light.py) · [初次离线诊断](../../../../../../../../logs/scan_assignment/s4_b_v/lightweight_recovery/reader_development.json)

C 原 Physics pre/post 均为 9,458，pending=0。probe 封口时 stop 尚待 owner 返回，后续 result.runtime 中 sequential_contract_complete=true，9,458 对回调进出、无 owner、锁或待处理失败。三台 Camera 资源均返回 complete，STOPPED 已观察，source 订阅释放、tensor 恢复和私有 cleanup 均有实际返回。B、C 监督树均为 exit=0、forced=false、remaining=[]。C 的实验记录已 seal；原进程退出方式使 result 顶层停在 PROBE_FINISHED_PENDING_CLOSEOUT、output_complete=false，App.close 只见调用开始，物理停止诊断标签仍为 STOP_UNCONFIRMED。B 同样未观察到 App.close 的 Python 返回。[C Native 状态](../../../../../../../../logs/scan_assignment/s4_b_v/lightweight_recovery/attempt_01/native.json) · [C 监督回执](../../../../../../../../logs/scan_assignment/s4_b_v/lightweight_recovery/attempt_01/owner.json) · [关闭事件](../../../../../../../../logs/scan_assignment/s4_b_v/lightweight_recovery/attempt_01/episode_000/entry_trace.jsonl) · [C 运行快照](../../../../../../../../logs/scan_assignment/s4_b_v/lightweight_recovery/attempt_01/episode_000/result.json)

建议提交 GPT 审阅后决定 S4-B 收口。Carrier 独立研究可用本回合的每机实际路程、7115 / 2241 / 4238 个运输目标以及 78.8 s 业务 makespan 作为同一运动参数下的起点。本轮授权 **2/2 App**，各 1 episode，无第三次运行、训练、HAPPO 更新、checkpoint、物理/Carrier 参数修改、依赖安装、历史证据改写或 Git 写操作。真实训练吞吐、策略更新、checkpoint 恢复、自然失败终结性及完整 M3/N50 域保留原边界。S3、S2、Phase B 维持 CLOSED。本机 logs 受 Git 忽略；两次实际命令和原位证据见本文。
