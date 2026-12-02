# S5-C-R8 · 并发运输路线兼容性与任务分配集成

2026-12-01 · Actual M3/N50 · 离线复算、生产接入及 CPU 验证

## A　结论

**R7 的两个终点可以同时驻留，但先后顺序会改变通行条件。** 三条实际发车路线均已按原始包 SHA 重建。原时序下 r0 与 r2 在途中交叉。r0 先到站还会持续封住 r2 的早期路段。反过来，r2 先通过冲突区后，r0 可以在 r2 到站前发车。本例存在保留原任务的名义安排。

R8 把已知路线冲突接入了正式 SurfaceTraining 的两处决策：Actor 提案之后、Authority Claim 之前，以及真实起步状态建立后、首个 Carrier 包提交之前。恢复的 U1 Actor 在 CPU 回放中重现了原始动作，原危险组合被提前拆开。分配层没有按上述时间错开方案指定发车时刻。**当前结论为生产路线仲裁与发车准入已接入并通过定向 CPU 验证，可提交下一次 Native continuation 的独立审阅；实际运行验收待做。**

| 检查层 | R8 结果 |
|---|---|
| 路线诊断 | 三条原包重建、原守卫首错复现、终点和第三车反事实完成 |
| Preview 和兼容性 | 首运按实际提案编译，比较当前反馈、剩余包、同拍 mixed 组合和末端驻留；后继任务在真实起点复查 |
| Claim 前仲裁 | 真 Actor、Resolver、Authority、Collector 的 CPU 链路通过，保留落选样本 |
| 动态路线屏蔽 | **部分**。R3 动态 Station mask 继续生效。新增路线拒绝只适用当次提案，逐笔保留证据，跨 OPEN 的路线 mask 排除数为零 |
| 发车与等待 | 首运和后继运输均重编、复查。已绑定静止等待及恢复有 CPU 证据 |
| 真实执行及学习 | R8 新 App、Physics 区间、优化、checkpoint 均为 0。U1 仍为最后的已验证学习代 |

入场为 `main`，HEAD `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`，已有多阶段工作树修改，暂存区为空。沿用 R2 的几何诊断方法、R3 的空间分配和 S4 的 Carrier/Force 执行合同。R2 的两终点互斥结论属于当时的路线对，本次根据 R7 的独立证据重新判定。[R7 主报告](LIFECYCLE_MRTA_S5_C_R7_OFFLINE_EXECUTION_PATH_REFINEMENT_AND_U1_NATIVE_LEARNING_CONTINUATION_REPORT.md) · [R3 分配](LIFECYCLE_MRTA_S5_C_R3_SPATIAL_CONFLICT_AWARE_TASK_ALLOCATION_AND_EXECUTION_COORDINATION_REPORT.md) · [R2 诊断](../../202611/20261130/LIFECYCLE_MRTA_S5_C_R2_CONCURRENT_ROUTE_GEOMETRY_DIAGNOSIS_AND_EXECUTION_COORDINATION_ASSESSMENT_REPORT.md) · [S4 执行合同](../../202611/20261130/LIFECYCLE_MRTA_CR12_MOTION_EXECUTION_AND_S4_FINAL_CLOSURE_MAINTENANCE_GUIDE.md)

## B　三条原始路线与首错

读取 R7 attempt 的 pilot、Native、resume、slot/event、instance、result、probe 和 experiment 分块。逐块核对压缩字节 SHA、前驱及封存末块。按各自 route_begin 的 native float32 B0、实测 A0、同拍 peer disks、Station 和既有 planner/profile 重编；三条 M0、整段 target SHA 和最后已提交包逐项吻合。三个出发点的重建 peer disks 与留存数值最大差均为零。

| 机器 / local / global | 出发 post | Carrier 起点 XY（m）| AGV Station XY / yaw（m / rad） | 路径 / 总包 | post 726 已提交且已完成 | 整段 target SHA-256 |
|---|---:|---|---|---|---:|---|
| r0 / 23 / 107 | 2 | 4.727599, −0.434977 | 0.928760, 1.524913 / −1.222525 | detour / 2015 | 724 | `937da2df6f01781d6ce21563e1fdb860c0911656f750b3d8f34d640b91071226` |
| r1 / 42 / 94 | 14 | −4.728940, −0.085161 | −2.699110, −0.974442 / 0.261718 | direct / 963 | 712 | `e70270178d9e3b92947dc3a5cfbb8d2238ca6ce7eaf045ffb15c8c1491d8a784` |
| r2 / 5 / 112 | 2 | −0.263331, 2.703825 | 2.249884, −1.703459 / 2.443461 | detour / 2871 | 724 | `29de6fe19b6925251e6f0ca67d21f64fcc34e5487a259c99b25e9413803236c9` |

**实测首错。** 在 post 726、6.050000316 s，r0 实测 AGV × r2 下一包 index 724 endpoint 的两侧矩阵与异常记录逐元素一致。原跨机守卫复现同一异常。r0 actual 对 r2 actual / midpoint / endpoint 的膨胀 AABB 间隔为 +4.151046 / +1.723767 / **−0.703090 mm**。两侧各保留 2 mm margin。对于这一组被拒姿态，authored AGV 凸包沿证书分离轴的裸间隔为 422.768 mm，扩张几何仍有 417.141 mm。该证据没有更改生产拒绝条件。**真实 PhysX contact、contact force 为 UNKNOWN。**

**条件性后续。** 按出发 post 对齐、保持运输关节构型并在末包留站。r0 与 r2 中心线交于世界 XY (1.995455, 1.720285) m。最不利同时刻两车平移方向夹角约 153°。首个名义拒绝位于相对 post 2 的 interval 724（−0.703145 mm）。若沿原参考继续，到名义 post 904，两车裸 authored 凸包包含半径 325.886 mm 的共同内球。真实运行已经在 post 726 停止；共同内球只证明该后续参考几何重叠。r0/r2 最终 Station 中心相距 3.488231 m，三对末端驻留均通过当前跨机合同。

| 条件性安排，r1 始终按原时刻晚 12 拍 | r0/r2 结果，区间相对 post 2，含首尾 |
|---|---|
| 原始三车发车 | 724–1559 不兼容；在 post 14 从实测剩余进度 12 / 0 / 12 重算，第一次拒绝仍是 14 + 712 = 726 |
| r0 先到站，r2 在起点等待 | 2238–2797 不兼容；r0 留站封住 r2 自身 index 223–782，继续等待 r0 保持原驻留不能解除 |
| r2 先行，r0 等到 r2 第一个转折点（延迟 1221 拍） | 1636–1797 仍不兼容 |
| r2 先行，r0 等到第二个转折点（延迟 2367 拍） | 三对均兼容，r0/r2 有 504 个并行运输区间 |
| r2 先到站，r0 再发车 | 三对均兼容，r2 留站时 r0 可通过 |

r1 的原动态路线及名义终点不会阻挡上述 r0/r2 安排。图中实线为 R7 留存实测轨迹，虚线为完整名义参考。延迟案例沿用原包，用于隔离时序影响；真实延迟发车还需按当时占位重新规划。没有据此建立在途停车、提前腾位或固定等待合同。

![R7 三条路线和首错 AGV 几何](../../../../../../../../logs/scan_assignment/20261201_s5_c_r8/routes.png)

## C　无业务副作用的预览与兼容性

原链路先在共同 OPEN 生成动态 Station mask，Actor 采样，Resolver 选胜者，Authority 一次 Claim，adapter 和相机据真实绑定建立请求。完整路线此前到 Runtime 的 `_begin_route` 才形成。新 `TeamRouteAdmission.proposal` 只处理通过廉价同任务及 Station 仲裁的真实候选。它核对采样 OPEN 和各机已校验的同一时钟，用当前实测 Carrier/AGV、Station、`peer_disks` 和原 `compile_trajectory`（内含 `select`）生成参考。预览只写诊断与当次 OPEN 缓存，不建 Claim、binding、相机请求，不写 Carrier、关节或执行进度。

当次比较记录 robot/task、source、phase、clock、运输关节参考、Station、peer disks、profile、scenario、B0、M0、包 SHA、剩余索引和冲突证据。已接纳的同槽提案使用该 OPEN 的缓存；已有执行从当前反馈及下一可提交 index 切片。对仍在等待或留站的已绑定机器人，用实测几何及已知保持参考，保留其绑定身份。无法给出出发时刻的未来运输、扫描后的腾位与还没生成的任务保留为未知。完成路线的机器人继续占据空间。

逐 interval 对两侧全部 authored 碰撞形状（每机 10 个 mesh 加 Carrier）按同一 2 mm margin 构造包围盒，先筛掉同拍总包围盒分离的区间，对剩余区间交叉检查 3×3 actual/midpoint/endpoint 变体和形状对。首区间 actual 取反馈，后续 actual 使用前一个名义端点。当前反馈支持的 FormalServo 速度投影也在首区间按同一模式配对。nominal 和 projected 使用各自的团队组合。末端驻留持续至比较时域结束。这里是离散名义合同；跟踪误差、未来关节速度、扫描占位变化和连续扫掠仍由实际证据区分。原每拍 prepare → 全队实际/投影/名义 validate → commit、局部 scanner/workpiece、collision refinement、Force Drive 和反馈保护继续执行。[几何实现](../../../../../../../../scripts/environments/_cr12_route_compatibility.py) · [准备与准入接口](../../../../../../../../scripts/environments/_cr12_route_admission.py)

CPU 学习夹具从 post 1 留存的 Carrier 矩阵转回 float32 XYZW。矩阵不能唯一恢复原四元数的符号。该夹具 r0/23 的 preview SHA 与历史发车包一致，r2/5 的 preview SHA 为 `2c2cac0dd474255b6a6180930d4b6d8c6657a89fc0f2e3fd0119d0fba8f2f774`，不同于表 B 的实际 post 2 SHA。两组输入均独立发现 interval 724 的不兼容。启动时机与参考身份的区别由实际发车重编覆盖。

## D　任务分配、历史 mask 和自主重选

保留原贪心顺序（距离成本、现有 tie-break）。候选只和**此前实际获准的**同槽提案及当前团队占位比较。较早的路线败方不会占用任务或阻挡后来本可接纳的候选。每个 OPEN 只采一次。路径规划器在当前输入无可用路线，或存在明确 mixed AABB 见证时，拒绝该次提案，保留阻挡来源。新请求不能撤销既有路线。Station mask、准备器静态图、历史 mask、action/logprob 和 decision-valid 语义各自保留。

R7 首个 OPEN 的成本次序为 r2 4.108651、r0 4.286090、r1 5.309081 m。R7 的实际 effective 为 `[23,-1,5]`。R8 从 U1 恢复，在 CPU 复用 R7 初始 AGV、Carrier、q 和原任务图，以 FK 恢复缺失的各 link 姿态；同一初始合法 mask 下，真实随机采样再次得到 `[23,41,5]`。CPU 对自身采样的 logprob 和历史 mask 与 Actor storage 完全一致；与 R7 原始三个 Native logprob 的最大绝对差约 5.01×10⁻⁶。

| CPU 合成 OPEN | 三机 sampled actual | effective | Base → Station 可选任务数（r0 / r1 / r2） | 结果 |
|---|---|---|---|---|
| 1 | [23,41,5] | [−1,−1,5] | 22→22 / 33→33 / 49→49 | r2 获准；r0 与 r2 名义 interval 724 冲突；r1 与 r2 的 Station 冲突 |
| 15 | [41,0,5] | [41,−1,5] | 21→16 / 32→16 / 0→0 | r0 自主重选 local41 并获准，r1 的 Station 提案落选 |
| 27 | [41,18,5] | [41,18,5] | 0→0 / 31→15 / 0→0 | r1 自主重选 local18 并获准，另两车保持绑定 |

表内 0→0 的绑定行执行 forced Continue。第一次分岔后使用 CPU fixture 的合成时钟与获准路线的名义反馈。三块 Actor 有效样本数分别为 3、2、1，七个 padded robot 从未进入 Actor loss。三个完整合成 D12 全部写入 Critic buffer，奖励各 −0.0004；整个片段使用同一 behavior version。没有虚假 Claim/Release/Complete 或 failed-pair。CPU 槽与 Native 未消费尾段分别保存。

**动态资格边界。** 各行 Final 可选任务数等于 Station 列，跨 OPEN 的 route-mask 排除数为 0。发车前的路线证据绑定当前起点、同伴参考和进度；在途通常每拍都变。持久套用上次败方证据会把合法动作从后续行为分布移除。此版在下一次真实采到该任务时重评，并保留当前 OPEN 的拒绝理由、阻挡者及时间区间。Actor 可再选原任务、其他任务或主动 NO-CLAIM。Station 屏蔽所有任务时仍按原 forced idle 处理。Actor 观测没有包含整条同伴参考和未来冲突时间，等待价值可能只能间接学习；本次规则拆开危险组合不能作为策略已经学会协调的证据。

## E　真实发车、等待与恢复边界

实际发车采用**重编并复查**。首运需要原相邻 source samples、合法初始站及原始或 delayed admission。初始 OPEN 可发生于 post 1，首个运动包在 post 2 的准入后提交。即使两个包 SHA 相同，发车仍核对当前团队安排。发车时已有 Claim 的相对顺序沿用接纳时钟和原 Resolver 排名；已启动路线优先保持原进度。后继任务从上次完成、真实 receipt 和当前绑定进入。需要离站收臂时先执行原 departure，等实测运输构型与原 envelope 通过后才有实际路线。预览不会拿扫描终姿提前生成完整证明。

| 限制及依据 | 处置和恢复条件 |
|---|---|
| 同 OPEN 候选在当前 planner 无路，或完整名义参考存在同拍跨机负 gap | 当次 Claim 前拒绝；记录 planner 原因或双方来源、包和首次触发 interval。新 OPEN 可再次采样；没有固定冷却或永久封边 |
| 已绑定的首运在发车前遇到新的临时不兼容 | 仅在原起点、无 Carrier 发车记录、相邻有效反馈、基座与 Carrier 速度满足已有停车条件时进入 `WAIT_FIRST_ROUTE`。保持 ownership、binding 和原请求 |
| 已绑定的后继运输在合法驻留状态遇到不兼容 | 复核既有运输已完成、无待反馈命令、原 Station、当前包络、停车反馈及已有 0.01 rad/s 静止关节条件。复用 Force Drive 的运输关节保持，`ADMISSION_WAIT` 单独计数；确认停止条件失败时保留原失败处理 |
| 等待期间出现新的发车机会 | 每次合法 D12 边界基于 pose、q/dq、已知保持、绑定、phase、路线 SHA/index 和目标 Station 核对证据。几何输入或进度改变则从实测状态重编再准入；等待关节写入数不充作 Carrier 进度 |

等待机器人仍消费实际时间，保留 forced Continue、W8、相机 capture/OFF、交付、原 horizon 和实际反馈守卫；兼容同伴可以继续。旧的停驻障碍可由其他任务自然离开，也可能需要独立腾位。尤其 r0 留在 global107 时，r2 的原路段会持续被占。只有在证据显示 r0 实际改变占位后才能解除。不存在可选替代或当前准入持续失败时，可能长期等待或到达 horizon；现有已证实全队刚性占用情形仍走原诊断。没有保证一般死锁解除。正常 `execution_recovery=None`；在途守卫拒绝仍保留首错，不能据此把运动中的机器人当作安全停住。[Runtime 准入与 dispatch](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [保持与参考计数](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py)

## F　定向 CPU 验证

在仓库根目录用 `C:\isaacenvs\isaac45_harl\python.exe` 运行。两个 pytest 进程分别验证数值控制和学习链。第一次把运动夹具放在同一进程的首位时，历史夹具的导入守卫拦截了 torch，导致收集失败；分进程后无需修改守卫。运动组 9 项；分配、等待、延迟首运和 bounded action 组 27 项及 6 个 subtest。另对原受监控的数值 departure 与首运等待运行定向选择，4 项通过、6 项未选；与上述覆盖有交集。

```powershell
$py = 'C:\isaacenvs\isaac45_harl\python.exe'
$t = 'source/isaaclab_tasks/test'
& $py -m pytest -q "$t/test_cr12_route_admission.py" "$t/test_cr12_route_compatibility.py"
& $py -m pytest -q "$t/test_cr12_spatial_learning_transaction.py" "$t/test_cr12_spatial_first_route_wait.py" "$t/test_cr12_delayed_first_route.py" "$t/test_assignment_bounded_policy_actions.py"
& $py -m pytest -q "$t/test_cr12_spatial_first_route_wait.py" "$t/test_cr12_departure_numeric_replay.py" -k 'first_route or routed_departure'
$d = 'logs/scan_assignment/20261201_s5_c_r8/repro'
& $py "$d/diagnose.py"
& $py "$d/launch_recheck.py"
& $py "$d/learning_transaction.py"
& $py "$d/continuation.py"
```

- 比较所有 11 个形状和 3 个变体与生产几何消费者的数值，覆盖实测挂载、测量 link 偏差、关节保持、短弧、第三车、延时、部分已走和终点驻留。已知当前投影与名义分别检验，避免跨两种命令假设误配。
- 用 SHA 已核对的原始计划直接调用生产 launch 层。post 2 的 r2 对静止团队通过，r0 对已接纳 r2 在发车前被拒。post 14 的 r1 对两台已走 12 包的同伴通过。检查前后绑定、已提交索引、计划身份及输入姿态相同。
- 原站位已变化、peer 进度变化、旧 OPEN 时钟和等待条件指纹有定向测试。后继路径测试从已完成旧任务进入 departure，在已合格终点注入最后反馈，以实际 session 流程完成 12 次合成 prepare/commit/observe，仍无 Carrier 包；改变条件后重新编译发车。真实 departure 的数值收敛由另一条受监控回归覆盖。两者均无 Native Physics。
- 学习回放使用正式 U1 全状态、真实随机采样、一次 Authority 事务和完整 D12 Collector；在第三次 append 后退出，始终保留正式 K=256，未调用优化。另覆盖单槽拒绝不会挡住后续兼容者、旧 mask/logprob、forced-only 零路线规划、主动 NO-CLAIM 与被动等待的不同 DVM/codec 语义。

## G　计算成本

以下为本机 Actual M3/N50 的 CPU 实测。下载、App 回调及 GPU 时间均不在其中。原路径选择器在 r0/r1/r2 上分别约 1.16 / 0.07 / 1.46 ms；完整参考编译扣除路径选择分别为 1.912 / 0.940 / 2.665 s。原包的名义包围盒准备约 27.5 / 13.5 / 38.9 ms。在新的实际提案回放中，首 OPEN 仅编译 2 条，几何比较 4 对，路线检查合计 4.75 s；第二、三 OPEN 各编译 1 条、比较 2 对，合计 1.92 和 1.03 s。该开销主要来自完整参考编译。全部 forced Continue 的 OPEN 触发 0 次提案路线编译。

- 原 r0/r2 整段 2872 个待比较时刻，836 个进入 broad-phase 后的候选集合。早停以 32 个区间为一批精查，约 1.74 ms 即给出首个拒绝，其中粗筛约 0.19 ms。r0/r1、r1/r2 均无须精查；只取首次冲突时约 0.18 / 0.16 ms。完整冲突区间枚举用于诊断。
- 三次 launch 的重新比较（含从实际源建 envelope，另计参考编译）约 52 / 76 / 87 ms。等待条件指纹的单次重评约 32–35 µs；输入变动后需另付重编、重评成本。当前反馈抖动可能导致下个 OPEN 再算。
- 原三条活动路线含首拍投影的数组分别占 3,296,640 / 1,579,776 / 4,693,632 字节；对应静止侧约 6,528 字节。按需短暂保留获准提案与当前 peer 包络，OPEN 结束清空；发车另据实测重建。这里是数组字节，未计 Python、临时向量和原 planner 内存。
- 若有 P 个需实际预览的提案、M 台机器人、最多 L 个剩余区间、每侧 S 个形状，成对粗筛随 P×(M−1)×L 增长；精查只在候选时刻上支付 9×S² 的形状对成本。未创建任务对全矩阵，原有 Station mask 仍随许可边数增长。M10/N300 的端到端运行吞吐及 W8 主线程余量均待实测。

## H　U1 continuation 准备与停止点

U1 manifest `e07f0184966fb37264e9a6ecd17e62dc4eb55244eae4671aecb1a43415bdd1d8` 的 26/26 件组件哈希匹配。实际 learner 恢复后，10 个 Actor、Critic、各自 Adam、ValueNorm、RNG、步数及消费计数与 R7 已加载收据一致。Actor / Critic 特征维数为 19751 / 19741，capacity 为 10/300，NO-CLAIM 的 capacity ID 为 300。team reward 仍为 ΔComplete − 0.004 × Δτ 秒。没有修改 GAE、HAPPO 或模型架构。

| 身份 | 复核结果 |
|---|---|
| 正式池 v2 / viewpoints | `0063670a184d2f6fe26b9f0d403bc433893f9e659d2f2c2ece4a32a9482fa780` / `f92cfd85474e6a3c28287bf477702d0f582f960ad469f95903e0374b21688210` |
| draw 1 taskset / execution graph | `61cfda2538eb173b420827574e81302a810118d4b69d0cc5f980968367f68345` / `9122f1be76dff61584568ea756908bfa88e1403ed248d6150c374eaa6430a212`，50 任务、104 边 |
| 源码 / 输入集合 | R8 按 R7 pilot 的直接输入并纳入新增生产模块，规范化路径后的 SHA 集合摘要为 `dd1e9571f4fff33bd8caea7b6301e597dc2f015b5569f0aa48131cf75cfaa7db`。逐文件 R7/R8 差异见收据；Git HEAD 相同不足以标识此工作树 |
| 未消费历史 | R5 的 82 槽（257–338）、R7 的 60 槽（257–316），attempt/episode namespace 不同。U1 累计优化消费仍为 256 |

同一父 checkpoint 的 completed=0、interrupted=0、episode_active=[true]。正式恢复以三者求和得到 first_draw=1；新 attempt 的首个物理 Episode 会再次使用 draw 1，须有独立目录和 namespace。沿用 v2 resume 配置，目标 U2–U8、updates=7、schedule=24、K=256，尚待新增实际优化消费 1792 个完整 D12。当前允许进入独立审阅；通过审阅并另获 Native 授权后，重点观察真实 OPEN/launch 身份、W8、等待时实测保持、边界恢复，以及能否持续得到有效 Actor 样本、Complete 和 U2。R8 到此停止。

### 辅助证据

| 核验项 | 入口 | 关键字段与范围 |
|---|---|---|
| 路线与反事实 | [诊断 JSON](../../../../../../../../logs/scan_assignment/20261201_s5_c_r8/diagnosis.json) · [时序 CSV](../../../../../../../../logs/scan_assignment/20261201_s5_c_r8/schedules.csv) · [复算代码](../../../../../../../../logs/scan_assignment/20261201_s5_c_r8/repro/diagnose.py) | routes、measured、cases、remaining_at_post。后半段为名义几何 |
| 发车独立重评 | [准入复算](../../../../../../../../logs/scan_assignment/20261201_s5_c_r8/launch_recheck.json) · [入口](../../../../../../../../logs/scan_assignment/20261201_s5_c_r8/repro/launch_recheck.py) | 实际编译包、历史进度、拒绝 interval、开销 |
| CPU 学习事务 | [采样/Claim/Collector 收据](../../../../../../../../logs/scan_assignment/20261201_s5_c_r8/learning_transaction.json) · [入口](../../../../../../../../logs/scan_assignment/20261201_s5_c_r8/repro/learning_transaction.py) | records、checks、eligibility、原始动作和 mask；合成反馈 |
| 恢复与源码身份 | [身份收据](../../../../../../../../logs/scan_assignment/20261201_s5_c_r8/continuation.json) · [复核入口](../../../../../../../../logs/scan_assignment/20261201_s5_c_r8/repro/continuation.py) · [正式配置](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v2/s5_c_resume_u2_u8.json) | 组件、源码 SHA、draw、独立 namespace；未新建 checkpoint |
| 分配路径 | [Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [Resolver](../../../assignment_event_proposal_adapter.py) · [bounded codec](../../../assignment_bounded_policy_actions.py) | `capture_learning_bundle`、`begin_block`、`resolve`；按 sampled 动作保留 Actor history |
| 原始记录 | [R7 封存运行](../../../../../../../../logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/attempt_01) | 原始 post、route_begin、pilot/instance、slot/event、封存块 |

`logs/scan_assignment` 受本地忽略规则管理。诊断脚本使用本机保存的 R2 几何诊断函数、R7 原始块和 U1 组件；单独新检出源码不能复现这些历史输入。
