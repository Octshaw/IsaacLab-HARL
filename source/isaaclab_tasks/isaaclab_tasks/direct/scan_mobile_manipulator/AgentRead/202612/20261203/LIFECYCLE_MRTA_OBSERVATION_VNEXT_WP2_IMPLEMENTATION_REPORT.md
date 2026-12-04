# Observation vNext WP2｜同拍执行上下文、时间与空间特征实施报告

2026-12-03。基线 main@92316446。本报告记录已执行的 CPU 数值回归和历史实测边界重算。正式 Native 及新策略的学习消费由 WP4 按实际运行另行记录。[研究设计 §5–6](LIFECYCLE_MRTA_OBSERVATION_VNEXT_RESEARCH_DESIGN.md#L117) · [实施规划 C.2–C.3](LIFECYCLE_MRTA_OBSERVATION_VNEXT_IMPLEMENTATION_PLAN.md#L50) · [统一进度](LIFECYCLE_MRTA_OBSERVATION_VNEXT_DEVELOPMENT_PROGRESS.md)

## A　实际范围

实际域现有两个独立名义时间通道、两个带独立有效位的剩余时间通道、七类阶段及连续 WAIT 时钟。空间快照提供三种候选目标最小余量、全部静态许可 Pair 的 Station xy、当拍已承诺 Station xy/valid 和全队有向 Start。数值使用 WORLD 米与业务秒，由 WP3 投影时转换尺度。CPU 已验证实际控制编译器、关节参考和空间比较算法与新查询的对应关系。

## B　主要改动与生产入口

| 生产者或接口 | 已实现的职责 |
|---|---|
| [ExecutionFeatures.candidates / capture](../../../../../../../../scripts/environments/_cr12_observation_features.py) | 每个物理场景/实例一份估计器。合法新任务边才计算候选成本。capture 单独读取本槽已经确认的活动作业阶段、进度和真实等待起点。旧代末态只需要团队动态字段，支持跳过候选估计。 |
| [transport_leg_intervals / compile_trajectory](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py#L483) | 静态路径调用原 select，传空 peers，沿原最短转角、逐腿停稳、线/角限速及加速度计算取整后的 interval 数。累计运动步数加首包、两次终点重复包，首趟再加 OBSERVE。发车仍走原动态规划与完整控制包编译。 |
| [solve_endpoint / joint_arc_intervals / ActualStartReference](../../../../../../../../scripts/environments/_cr12_reselected_control.py#L35) | 共同使用受约束端点 IK、float32 回转、原误差标准与六轴最大角差时间律。站内估计以当前实测 q、名义到站基座和原 Pair seed 分别计算定位与收臂端点，每个必要段计原 120 步 bridge 和 1 秒到位确认。 |
| [CR12SpatialAllocation.snapshot](../../../../../../../../scripts/environments/_cr12_spatial_allocation.py) · [measured_disk](../../../../../../../../scripts/environments/_cr12_point_to_point.py#L58) | 在原盒对比较中保留连续有符号余量，使用相同的负值谓词生成 blocked、保留原 reasons 次序。圆盘按本快照每台实际机器人构造一次，Goal 仅展开合法边，Start 按有序 i≠k 展平。已绑定、收臂与无决策行仍在 Start 域内。 |
| [MultiRobotLifecycleBridge.capture_learning_bundle / _finish_block](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) | 普通 OPEN 从原 I2 已封存行取得合法新任务域，沿用 DVM、原 mask、Resolver、Authority。幕末复制该边界的整队物理量，按本次交付/释放之后的有效承诺生成公共源。原始观察按实例轴取得，随后进入共同的 vNext 数值投影。 |

## C　复用及新增能力

运输目标序列与轻量计时共享同一单腿函数。名义查询保存每机最近一次**精确实测起点及 yaw** 处的结果，键还含目标 task 与首/续趟。工作场景、障碍、规划参数、注册 Station 和运动档属于该估计器的具体实例。实际起点改变会替换该机的路线成本表。新物理场景替换整个实例。端点解缓存在场景/Pair、运动学模型及实际 DOF 限位下，当前 q 则每次用于计算弧长。没有按可能的起终任务组合预编译控制包。

阶段优先读取当拍权威 pending/Ready，再对照 Slot 和 ArmSession。运输使用已确认 route_completed，包含首趟观察交接。定位和收臂读取当前 segment 的反馈 monitor.last_step、stable_count 和 reached。其进度只在真实 observe 时推进。测量/交付在已有明确尾段命令时，以命令终点与已确认反馈的差为剩余。WAIT 取本次连续等待 started 和该拍 post 的差，重评不会把此前等待清零。时间值耗尽不置 Ready。

## D　工程问题与处理依据

位姿 seed 是求解器输入。直接拿 seed 算行程会漏掉有界求解及 float32 回转。此次将原 ActualStartReference 的既有端点解算和弧长步数提取为共享纯函数，并在独立实例化的正式定位、收臂参考上核对数值。原运输编译器的 metrics.duration_s 只计运动 interval，人工 CPU 边界测试改用真实编译器要求的原始 float32 target packet，核对实际需消费的 measurements 数。既有 controlled-first-requests 单测会安装禁止导入 USD 的进程级 CPU 导入器，因此独立 USD 几何测试与这组原回归分进程执行。

## E　自主实施选择

- 使用七类 phase。没有 active owner、也未经实测确认 Ready 的真实机器人，以及取消保持等不属于六种正常作业阶段的情况进入 OTHER。其时间分量按已有证据标记有效性。
- 测量到交付采用冻结的名义开销。R16 的 19 份成功记录按 capture_id 配对，Camera ON 到交付收据的中位数为 9 个物理 interval，范围 3–14。初版取这 9 拍作为采集及交付的基础估计，忽略定位确认后到相机 ON 之前可能存在的额外调度耗时。已知业务 OFF 后按当前 D12 尾余量估计。该开销只服务特征，不进入 deadline。[R16 采集和交付事件](../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/delivery.json)
- 固定 T_ref 取 30 s，L_ref 与 G_ref 取 4 m。下表给出选值依据。保留正负间隙及超出单位尺度的数值，不按 episode 自适应重标定。不存在其余同伴或有效预留时用原实体/预留域识别空集合。两类名义时间的估计失败各自置 invalid。

## F　约束净增量

新代码未增加分配或运动硬性准入、失效终止、阈值、重试或安全裕量。原 AABB 布尔判定、动态路线准入、Camera、关节稳定与真实物理校验仍由原入口消费。时间和连续空间值不修改 Action Mask。工作负载分析及 Scanner 距离排序的原消费者继续使用其原数据。

## G　CPU 验证与实测边界重算

使用 C:/isaacenvs/isaac45_harl/python.exe，以下路径相对仓库根目录。第二条命令需将 scripts/environments 放入 PYTHONPATH。两次 pytest 共 15 个不同测试通过。

| 命令 | 结果与覆盖 |
|---|---|
| python -m pytest -q source/isaaclab_tasks/test/test_cr12_observation_execution_features.py source/isaaclab_tasks/test/test_cr12_spatial_allocation.py | 7 passed。完整运输编译 vs 名义占时、纯转角/零运动、精确起点缓存失效、两个真实 Arm 参考 vs 名义服务时间、双通道独立失效、已消费进度、WAIT/测量/收臂/有效零。在实际 USD 组成的 CPU 场景上比对原 blocked/reasons、三种独立 min、全队有向 Start、全绑定及无预留。 |
| python -m pytest -q source/isaaclab_tasks/test/test_cr12_point_to_point.py source/isaaclab_tasks/test/test_cr12_controlled_first_requests.py | 8 passed。原静态绕行/端点拒绝和准备缓存依赖、现有实际起点关节参考、原 controller 的提交/观察及稳定合同。 |

在 S5 训练域保留的 R16 M3/N50 实例上，复用历史 fetch 和 layers 从 #1、#1032、#1152 三个 OPEN 重建实测基座、关节和同拍占位，复核当时的合法行。以这些实测源调用本次生产时间和空间查询。总共 5 个有效机器人行、133 条合法边。这里的中途 OPEN 来自历史交付后才触发 departure 的时序，不能代表 vNext 执行后的稳态分布。[同拍重建](../../../../../../../../logs/scan_assignment/20261203_spatial_relation_features/repro/rebuild_features.py) · [统计和各边界耗时](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp2/feature_scale_cpu.json)

| 量 | 样本 | 范围 | 中位数 |
|---|---:|---:|---:|
| 名义运输 s | 133 | 0.667–29.000 | 20.008 |
| 名义站内 s | 133 | 9.225–13.217 | 12.208 |
| 两项总时长 s | 133 | 10.883–41.242 | 32.342 |
| Actual AABB m | 133 | 0.120–3.751 | 1.781 |
| Reserved AABB m | 29 | 0.171–1.943 | 1.921 |
| Goal disk m | 133 | −1.039–3.640 | 1.889 |
| 有向 Start disk m | 18 | −0.512–8.103 | 2.427 |

该实例的固定场景原点约为 (0, 0, 1.182483154295) m。完整名义时间 P10/P90 为 18.045/39.892 s。首次 104 条合法边的空间快照加名义查询约 0.70 s，包括端点冷缓存。后两拍各有 28、1 条合法边，对应约 6.5、1.5 ms。各拍仅测一次，没有测 D12 的全链 wall、网络或 Native 吞吐。W8 等原运行时窗口继续按实际运行记录判断。

正式 fresh M3/N50 配置的 CPU 预检通过了 `TrainingConfig.contract()`、任务抽样、实际轴 I2、空间与时间查询和容量投影。draw 0 有序任务集 SHA 以 `8cb9ed4a` 开头。历史 R5 首个 OPEN 记录的 q、基座、Carrier 和任务顺序与此次重算配对，旧池与本轮 v2 池的哈希均已记录。用 URDF 重建的 Scanner 距离逐边与旧 OPEN 相差小于 10⁻⁵ m。以明确给定的初始 Ready 重算后，三机合法数为 28、37、49，和该历史源一致。114 条合法边的两项名义时间均有效。容量 Actor 张量为 `[1,10,16951]`，Critic 为 `[1,19941]`。完整 schema、配置、原始 Journal、张量指纹见记录。此次仅在 CPU 构造观察。[fresh 首拍重算](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp2/fresh_draw0_cpu_open.json)

在同一份实测几何上另行注入 R0/T0 的 C、WAIT 和恢复计数。正式桥在同一物理时钟因 ownership 改变刷新预留，交付前 Station 的 valid=1，交付后全队预留为零。pending 下读得 RETRACTION 和 4.2083 s 的名义剩余。修改原输入并改为 Ready 后，新 OPEN 的三机均为 IDLE，剩余均为零。已封存的旧代 Critic 物理快照保留原来的 phase 和 4.2083 s。WAIT 的 1 个实测时钟间隔对应 0.00833 s。恢复后 WAIT 为零，首趟 20 个运输提交加 120 个观察间隔，以已确认 3 拍求得剩余 1.14167 s。已提交 5 拍没有提前扣除。这些阶段与计数取自 CPU 反事实注入，不能作为一次 vNext Native 交付记录。[同拍与旧代复制数值](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp2/fresh_draw0_cpu_boundary_contexts.json)

### 同版 M3/N4 Native 的 Claim 与剩余时间

本次最近邻运行已封存全部 398 个 D12，末拍为物理 post #4778，封存块 SHA-256 以 `ba601718` 开头。逐块核对 SHA-256 和前块链接，从实际发生的四次 Claim 对应 OPEN 取机器人 q、基座与任务，使用该运行冻结的生产公式重算两项时间。实际定位参考记录的 planning_lower/upper 在每个可用 Pair 上完全一致。轻量记录省略了原始 DOF getter，重算采用能逐位复现这组求解域的等价输入。各 Claim 的 Scanner 距离与其当拍 Journal 数值相差小于 10⁻⁵ m。下表的运输实绩从 Claim 计到 Arm 开始，含首趟的 120 拍观察交接。站内实绩从 Arm 开始计到收臂实测 Ready。误差为估计减实绩，单位均为模拟秒。[逐拍时钟与分项误差](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp2/native_m3n4_claim_time_comparison.json) · [重算程序](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp2/compare_native_claims.py)

| 机器人/任务 | Claim post | 运输估计 / 实绩 | 站内估计 / 实绩 | 总估计 / 实绩 | 总误差 |
|---|---:|---:|---:|---:|---:|
| R0/T0 | 1 | 11.600 / 11.608 | 13.083 / 13.033 | 24.683 / 24.642 | +0.042 |
| R1/T2 | 1 | 9.367 / 9.375 | 11.933 / 11.958 | 21.300 / 21.333 | −0.033 |
| R2/T3 | 1 | 8.425 / 8.433 | 12.142 / 12.125 | 20.567 / 20.558 | +0.008 |
| R1/T1 | 2570 | 7.325 / 7.325 | 11.100 / 11.058 | 18.425 / 18.383 | +0.042 |

前三台机器人从 Claim #1 到路线准入 #2 都经过 1 个物理间隔。R1/T2 在 #1006 到站，#1126 开始定位，#1862 达到测量姿态并开启相机，#1865 收到数据并确认 OFF，#1874 在 D12 提交 C。其 #1862 OPEN 站内剩余估计为 5.800 s，实际到 #2561 收臂 Ready 为 5.825 s。#2570 才是第一个公布该 Ready 的 D12，同时发生 R1/T1 的新 Claim 和路线准入。R0/T0 的 #638 路线 OPEN 估计还需运输 6.300 s，和实际到 #1394 开始定位一致。在 C #2210 以实测 q 重算收臂剩余为 6.2333 s，到 #2958 实测 Ready 也是 6.2333 s，D12 于 #2966 公布。R2/T3 对应三个 post 为 1778、2468、2474。

第四个 Pair R1/T1 在 #2570 同拍 Claim 与发车，#3449 到站并开始定位，#4114 达到测量姿态并开启相机，#4117 接受数据并确认 OFF。最后一项 C 于第 343 个 D12 的 #4118 提交。此时收臂估计还需 5.48333 s，实测到 #4776 的 Ready 为 5.48333 s。又过 2 个间隔，第 398 个 D12 于 #4778 自然终止，三机 Ready、任务均无 owner。终态 ACK 为 1，增加的物理间隔为 0。

四次 Claim 的 `WAIT_FIRST_ROUTE`、`WAIT_CONTINUATION_ROUTE` 实测区间均为零。本次路线没有提供动态等待情况下的误差样本。相机 ON 到 C 按表中顺序分别为 3、12、7、4 个间隔，重算沿用从历史 R16 冻结的 9 拍参数。轻量 Journal 没有逐项保存 Actor 输入，本次比较将同版公式的离线重算和 Native 里程碑配对。以上误差只适用于这四次已执行的 Claim。

### 正式 M3/N50 策略实际采样的 OPEN

标准 H=60000 的 fresh 运行在 `training_slots.jsonl` 的 `behavior.vnext` 直接保存物理单位的阶段、每机剩余时间及有效位、WAIT 时长，以及 DVM 有效且解码为新任务时该条边的两项名义时间与三个目标间隙。下述统计逐拍与本次 Native Journal 的 SHA 链、原 OPEN DVM、合法掩码和 Resolver 解码/生效结果核对。每机可选任务数扣除 HOLD。预留间隙仅在同拍确有其他机器人承诺时计入分布。普通采样行没有保存候选全表或有向 Start disk。旧代超时侧车若保留六条有向 Start，则单独列在对应归档 JSON 中。[正式采样统计](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp2/m3n50_fresh_sampled_open.json) · [复算程序](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp2/summarize_training_slots.py)

首个 OPEN 的三台机器人分别从 28、37、49 个合法新任务中实际抽到 T41、T39、T2。D12 #202 的 R2 从 46 个基础可选、29 个最终合法任务中抽到 T1，D12 #204 的 R1 从 34 个基础可选、18 个最终合法任务中抽到 T34。R1/T34 实际生效，Actual AABB、Reserved AABB 和 Goal disk 依次为 +0.1114、+0.7918、−0.3475 m。使用 G_ref=4 m 后，Goal disk 分量为 −0.08688。该样本直接体现了有符号连续量与正式合法掩码的区别。

256 个 D12 中有 3 个决策窗口，共 5 个 Actor 样本（R0/R1/R2 为 1/2/2）。五行合计 161 个合法新任务选项，五条实际抽中边的两项名义时间均有效。其运输为 3.967–20.600 s，站内为 11.375–13.158 s。Actual AABB 为 0.111–3.355 m，存在同伴预留的两条 Reserved AABB 为 0.792–2.294 m，Goal disk 为 −0.348–3.354 m。768 个真实机器人行的运输和站内剩余均有效。IDLE、TRANSPORT、POSITIONING、MEASUREMENT、RETRACTION、WAIT_ROUTE 分别为 5、403、208、1、129、22 行。全部 WAIT 出现在 R1/T34 的 #205–226 OPEN，从 0.100 增至 2.200 s。在 #227 的已发车 OPEN，WAIT 回到零，正式路线的运输剩余为 35.117 s（除以 30 后为 1.171）。这段采样记录保留了大于单位尺度的值。

按 `PolicyCapacity` 和正式历史缓冲的形状计算，E1、容量 M10/N300 下一个完整 vNext OPEN 的 float32 Actor 和语义 Critic 输入合计 757,804 B。在 K256 的 K+1 时刻历史张量中，两者合计 194,755,628 B（185.73 MiB）。同容量上一版的对应本体为 223,334,028 B（212.99 MiB）。两者差 28,578,400 B。这些字节只包含输入张量，过程中的模型、mask、临时张量和 Isaac 内存各有其他消费者。源码分别在实际实体轴上生成数值，并对当前合法新任务边计算名义值，最后投影到容量。前述 R16 的单次冷/暖缓存 CPU 耗时覆盖不同窗口和不同合法边数，无法据此估算每一拍的增量 wall。

该运行按实际 Collector 的张量与数组逐对象计得 198,188,662 B。完整采集 256 拍耗时 2153.37 s，其中归档的逐 D12 wall 中位 7.897 s、范围 5.873–16.358 s。训练末进程 RSS 为 7,503,167,488 B，peak working set 为 7,505,293,312 B。进程和整卡 GPU 用量均无读数。这些实测包含整条物理与训练链，未在相同轨迹上测量关闭本版观察的对照，无法分离出观察的增量耗时或整机增量内存。[原始采样行](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_m3n50_fresh/attempt_01/training_slots.jsonl) · [真实 update 计量](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_m3n50_fresh/attempt_01/training_updates.jsonl)

独立短 H=3060 的 fresh U1 在 256 拍得到 8 个 DVM 样本，其中 7 个解码为新任务，另 1 个为 HOLD。#255 的 TIME_LIMIT 保存了旧代实际轴 Critic。由该向量的 `start_disk` 块还原的六个有向间隙为 1.264–1.999 m。将旧向量投影到 19,941 维后，1,612 个原数值均可无损取回。使用同版 seed 和正式模型构造顺序重新计算，旧末态归一化 V 为 −0.992059，新幕首 OPEN 日志记录为 −2.061858，按新幕实测几何复算与记录一致。旧幕末拍日志还记录了超时 bootstrap 来源标签，执行时的末态 V 标量未单独留存。[短 H 实际采样](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp2/cross_episode_sampled_open.json) · [旧末态与新 OPEN 的 Critic 对照](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_m3n50_fresh/cross_episode_critic_replay.json)

短 H 的 U2 使用 U1 checkpoint 中实际恢复的 Critic 权重。7 个 DVM 行均抽取新任务，合计 248 个合法选项。R2/T35 从 #445 到旧幕最后一个 OPEN #511 连续等待，已观察到的 WAIT 为 0.100–6.700 s。随后的旧末态向量保留 WAIT_ROUTE 和 6.800 s，六个有向 Start 为 1.165–4.933 m。其 1,612 个实际数值经正式容量投影后全部可取回。该权重下旧末态归一化 V 复算为 3.309357，新幕 #512 首 OPEN 记录的 V 为 3.860170，独立重建新幕首值的绝对差为 4.77×10⁻⁷。U2 的旧末态 V 也来自离线重算。[U2 实际采样与旧末态通道](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp2/cross_episode_resume_sampled_open.json) · [U2 旧末态与新 OPEN 的 Critic 对照](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_m3n50_fresh/cross_episode_resume_critic_replay.json)

## H　结论边界

CPU 对照和 M3/N4 的四次实测 Claim 给出了数值合同和逐例误差。M3/N50 已记录本轮策略实际采到的时间、连续间隙与一次路线等待。现有样本还无法估计等待、绕行或定位重试的整体预测误差，也无法估计多次独立训练下的特征分布。完整 Native 运行结论与训练更新见 WP4。

## I　下游使用

WP3 可以使用上述实际轴、独立有效位、phase 顺序和固定尺度接入容量张量与旧代末态投影。WP4 按统一进度记录实际 Native 与 M3/N50 学习证据。
