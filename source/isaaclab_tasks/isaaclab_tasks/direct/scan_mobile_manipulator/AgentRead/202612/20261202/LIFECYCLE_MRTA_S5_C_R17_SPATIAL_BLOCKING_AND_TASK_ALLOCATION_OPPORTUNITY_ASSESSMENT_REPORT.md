# S5-C-R17 · 长期空间阻挡、分配机会与里程碑提交准备

2026-12-02 · Lifecycle-aware Dynamic MRTA · 离线评估 · 待 GPT 独立审阅

## A · 结论

**优先方向 A。建议审阅通过并完成用户手动里程碑提交后，在冻结的 R16 执行环境上从 U8 继续 Native on-policy 学习。此次分析未发现必须先修改的训练正确性问题。** 本轮发现了可研究的分配效率问题，也查明了当前规划器拒绝原任务的几何原因。两者对训练的意义不同。

- **r2 的选择有改进空间。** 选择 global21 时有 28 个合法任务。Scanner 距离最小使它成为 Nearest 的确定性选择。已知的同伴占位和预留站就足以提示这项目标的圆盘阻挡风险。排名第 5 的 global25 在可预见的同伴驻留条件下通过 366 包运输检查。真实 Claim 同拍的四个替代均有起点阻挡，收益取决于同伴随后如何移动。
- **r0 当时只能在 global107 和 NO_CLAIM 之间选。** r2 正在等待 r0 的证据已存在。r0 能预见附加阻挡，却没有另一项可立即 Claim 的任务。即使拒绝这次 Claim，r0 仍占据刚交付 global35 的站点。
- **互阻来自当前目标圆盘准入。** 在双向等待的同一拍，用实测同伴几何和任务目标构型复核，两侧均有正间隙。保留原几何保护的单车条件路线也能通过离线检查。实测只包括合法等待，不能据此签发运行时发车许可。
- **学习机会稀疏且不均。** 七个完整 K256 窗口都有有效分配机会，最后两个窗口只剩 r1 有机会。R16 的 25 个有效行来自非学习评价，整段数据的实际 on-policy 优化消费为零。

R16 已获独立审阅通过，业务停车专项 CLOSED。以下结论基于同一 E1、M3/N50、容量 M10/N300、v2 draw 1、104 条许可边、120 Hz 和 D12 的 180 秒评价。R16 完成 19/50 项，Coverage AUC 0.19138889，1800 个完整 D12，行政截止时 episode terminal 为 false。R17 仅使用封存数据、生产消费者及有限 CPU 反事实。[R16 主报告](LIFECYCLE_MRTA_S5_C_R16_OPERATIONAL_PARKING_NATIVE_AND_SUSTAINED_PROGRESS_VALIDATION_REPORT.md)

## B · 两次 Claim 与双向等待的形成

时间零点是业务 origin post 2，业务秒数为 (post − 2)/120。表中 # 指 OPEN 对应 D12，前一块结算与下一 OPEN 可以使用同一源 post。OPEN 汇总在事务结束时落盘，其写入顺序晚于 Claim 和 binding，内含的决策仍取自 Claim 前的快照。CSV 保留原事件序号、三机实测 WORLD 基座位置和朝向、六关节 q、刚执行的 interval 阶段、边界后绑定及目标 Station、最近到站和剩余活动路线。实际见证中的 peer disks 与由同拍 AGV/q 经 FK 复算的 disks 分列。[联合时间线](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/blocking_timeline.csv) · [复算脚本](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/repro/timeline.py)

| post | 业务边界 | 当时实际发生的事 |
|---:|---|---|
| 12302 | r0 前一绑定 | r0 已领取 global35，从 global29 的站点开始离站。 |
| 12374 | r2 · #1032 · 103.1 s | global23 在 #1031 Complete。下一 OPEN 的 Nearest 提议 local45/global21，Resolver 接受，Authority token 15，binding 建立并开始离站。r0 仍在 DEPARTING，已预留 global35。r1 在执行 global94 的已准入路线。 |
| 12991 → 13080 → 13083 | r2 首次等待 | r0 开始 global35 的 92 包运输。r2 离站 706 个 interval 后具备实测运输构型，普通路线首次因目标侧 r0 被拒，在 13080 进入 WAIT。3 拍后 r0 到站。 |
| 13202 → 13802 | r2 等待 r0 | r2 对 r0 的见证切换为 `start_blocked`。13802 是 r0 下一次 Claim 前最后一份已记录的 r2 拒绝。 |
| 13814 | r0 · #1152 · 115.1 s | global35 在 #1151 Complete。下一 OPEN 的 Nearest 提议 local23/global107，Resolver 接受，Authority token 17，binding 建立并开始离站。r2 仍持 global21，r1 已持 global86。 |
| 14186 → 14534 | 双向边形成 | r2 对 r0 恢复 `goal_blocked`。r0 完成 720 个离站 interval，普通路线首次因目标侧 r2 被拒，于 14534 进入 WAIT。两车此时首次都有指向对方的实际拒绝见证。 |
| 16430、18146、19826、21374 | r1 独立推进 | r1 相继交付 global86、114、14、52。其领取和运输改变了第三台机器人的占位，两条长期等待边均未解除。 |
| 21590 → 21602 | 运行结束 | 21590 是末次实际重评。21602 是 #1800 行政截止的实测反馈，两车仍 WAIT，r1 已持 global38。 |

**可预见性按证据对象区分。** 对 r2，post 12374 同拍重建已能发现当前同伴圆盘遮挡目标，而且 r0 已承诺的 global35 站点使后续风险有据可估。此时 r0 尚未发起前往 global35 的实际路线，更未选择 global107。对 r0，post 13814 的反向风险已可用 r2 的实测驻留构型、当前 binding 和既有等待见证识别。按原规划器的圆盘量度，两次 OPEN 均已存在阻挡（A）。未来仍可能受阻有当时信息支持（B）。实际双向等待则是执行中形成的关系（C），始于 14534。时长、r1 后续动作和在改选任务下会发生的结果都不是历史 OPEN 的已知量。

## C · 当时能选什么

| 原生产决策的逐层计数 | r2/global21 · #1032 | r0/global107 · #1152 |
|---|---:|---:|
| 50 项中尚未完成 | 37 | 35 |
| 其中未被其他机器人占有 | 35 | 33 |
| 该机静态许可总数（含已完成或已占有） | 49 | 22 |
| 未占有且静态许可 | 34 | 10 |
| 本次 failed-pair 进一步排除 | 0 | 0 |
| 动态 Station 排除 | 6 | 9 |
| 最终合法任务 / 另有 NO_CLAIM | 28 / 是 | 1 / 是 |

#1032 已占有任务是 r0/global35 和 r1/global94。动态排除的 6 项均同时命中 r0 当前实测空间与已接受的 Station。#1152 已占有任务是 r1/global86 和 r2/global21，动态排除的 9 项均命中 r1 的预留 Station。两个 OPEN 的实际任务掩码无其他净排除。逐层 global ID 集合、排除原因和完整成本以 JSON 为准。[Claim 候选与成本](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/claim_opportunities.json)

生产 Nearest 使用封存快照中**实测 Scanner WORLD 位置到目标 viewpoint 的三维欧氏距离**（米）。它按机器人顺序，从可用且未被本批前机选走的目标中取最小有限成本。Station 层先按可选任务的必要 AGV 占位对照同伴实测几何和已接受的 Station。Resolver 再对已提议的任务处理冲突。这两次都是续运，原 `TeamRouteAdmission.proposal` 记录 `continuation_needs_measured_transport_configuration` 并延后路线证明。此处的仲裁计数 1、拒绝数 0 表示该提议经过检查。没有获得后继发车的承诺。实际路线要等离站收拢和新鲜反馈后再编译、准入。[Nearest](../../../solvers/nearest_solver.py) · [Station 快照](../../../../../../../../scripts/environments/_cr12_spatial_allocation.py) · [提议及发车准入](../../../../../../../../scripts/environments/_cr12_route_admission.py)

r2 全部合法任务按原 float 成本从低到高为 **21、61、143、17、25、79、67、75、117、49、37、129、86、114、60、38、52、14、12、40、54、36、134、24、32、74、136、110**。global21 排第 1，0.318543 m，global61 排第 2，0.321783 m。r0 的唯一合法任务 global107 成本 0.538707 m。两项选择都符合原 Nearest 目标函数。

**有限反事实。** 分别只改 r2 或 r0 的单项提议。CPU 内存域按真实历史 Claim/Complete 顺序重建。用于历史变更的物理样本为夹具，复核 OPEN 的 ownership、robot_state、task_state、failed_pairs 四个数组与封存值一致。再使用该拍封存的成本、合法掩码、实测 AGV/Carrier/q 重建的 Station 快照和生产 Resolver 检查选项。没有提交反事实 Claim。r0 无其他合法任务，独立检查了自愿 NO_CLAIM。r2 选择原任务与四个替代分别检验。[替代任务逐项结果](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/alternative_task_assessment.csv) · [复算入口](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/repro/opportunities.py) · [成本输入](../../../../../../../../scripts/environments/_cr12_multi_robot_fixture.py)

对 r2，第一种计算冻结 post 12374 的实测同伴。起点均被 r0 圆盘覆盖，原选择器对五个任务全部返回 `start_blocked`。第二种计算以当时已知的任务信息构造条件姿态。r2 在旧站使用 global23 的离站 waypoint。r0 在已预留的 global35 站使用从 global29 离站的名义收拢 q。r1 在 global94 站使用已发路线的 q_hold。此条件只验证同伴完成上述移动并驻留时的候选。r2 和 r0 在各自原 OPEN 的实测机械臂均未满足运输包络，实际发车仍需新的合格构型。

| r2 选项 | 排名 / Scanner 距离 m | 目标对 r0 盘间隙 m，当前 / 条件 | 条件候选与原几何 |
|---|---|---:|---|
| global21，真实选择 | 1 / 0.318543 | −0.792035 / −0.155818 | 目标仍被拒 |
| global61 | 2 / 0.321783 | −0.672720 / −0.036496 | 目标仍被拒 |
| global143 | 3 / 0.383571 | −0.462116 / +0.174307 | 直线 80 包，0.0140 m，通过 |
| **global25** | **5 / 0.525570** | **−0.160639 / +0.475984** | **直线 366 包，0.3161 m，通过** |
| global86 | 13 / 1.377179 | +0.948338 / +1.608976 | 绕行 4605 包，13.3763 m，通过 |

“通过”包含原逐包运输局部几何、停驻同伴和混合 `TeamRouteAdmission.launch` 比较。四个替代在实际 OPEN 均合法，原 Resolver 均可接受该单项提议。实测同伴条件下均未取得即时路线。**global25 最值得保留作比较**，因为按当时信息估算的目标侧余量与条件运输长度同时有利。另做一次明确的事后敏感度计算，若 r2 此后在 global25 收拢驻留，后来 r0/global107 的目标盘间隙为 +0.176376 m。若停在 global143，则仍为 −0.124745 m。r0 的这次后继选择当时未知。global86 后来被 r1 实际领取，不能既让 r2 占有它，又假定 r1 完全复现原轨迹。替代任务的 Native 发车、扫描、交付及整队 Coverage 改变量均未验证。

## D · 原目标是否真正几何互斥

圆盘间隙按目标或起点到同伴盘心的平面距离，减去移动方基座半径和同伴实测盘半径计算。负值会触发原规划器拒绝。原实现先测起点，再测目标。因此某拍标记 `start_blocked` 时，目标处也可能被同一圆盘覆盖。以下保留触发点，最后一次实际规划见证与行政截止反馈独立处理。[目标几何及原始半径、位姿、关节和分块身份](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/goal_blocking_diagnostics.json) · [几何复算](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/repro/geometry.py)

| 实测 post | 移动方 / 阻挡方 | 原见证 | 起点盘间隙 m | 目标盘间隙 m |
|---:|---|---|---:|---:|
| 13080 | r2 / r0 | goal_blocked | +0.162231 | −0.154039 |
| 13202 | r2 / r0 | start_blocked | −0.010278 | −0.326549 |
| 14186 | r2 / r0 | goal_blocked | +0.025796 | −0.290474 |
| 14534 | r2 / r0 | goal_blocked | — | −0.155818 |
| 14534 | r0 / r2 | goal_blocked | — | −0.138653 |
| 21590 | r2 / r0、r0 / r2 | 两次 goal_blocked | — | −0.155817 / −0.138653 |

**两个目标在所测边界均属几何分类 B。** 以 post 14534 的实测同伴构型、移动方 WAIT 锁存 q、目标 Station 与既有 IK 构造运输端点与扫描端点，保留 WORLD 每侧 2 mm 余量。r2/global21 对 r0 的最小轴向间隙为 **+0.481667 m**，r0/global107 对 r2 为 **+0.487543 m**。其他同伴也通过检查。复算不是对机器人已到达目标的现场测量。

进一步把两项原任务**逐一**放入既有编译器，只在候选生成时隔离其阻挡圆盘。验证时纳回另一个等待机器人及 r1/global86 已承诺的 1171 个剩余运输包。r2 的 366 包直线候选和 r0 的 363 包直线候选均通过原局部及混合队伍几何。分别固定到站同伴后的名义定位弧也通过。两条路线没有同时发车，r1 后续定位状态没有提前作为事实。正常生产端的目标侧准入仍然拒绝，对真实行驶、停车、扫描和交付没有新增 Native 证明。[单车条件诊断](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/goal_blocking_diagnostics.json)

因此，R16 的 121.917 robot·s / 80.2% 只表示按最近生产见证归类的 `goal_blocked` 等待。能从这里得到的是**粗略圆盘在这些姿态中过于保守**。若以后单独研究执行层，可复用 R10/R11 的候选生成与原几何守卫复核的分工。R11 的现行驶离资格只覆盖符合条件的起点阻挡。

## E · 有效学习机会

R16 以 1800 个完整 D12 独立分窗。下表的有效行取真实 DVM，机器人行可在同一 OPEN 并存。`全队无有效行` 是当个 D12 下三机均无 Actor 决策资格，表示学习合同里对应的 Critic-only 时段。此次没有运行 Actor、Critic 或优化。每机每窗的 NO_CLAIM、Resolver、Claim、Complete、Forced Continue、部分/完整 WAIT 次数及物理 interval 可在 CSV 逐行核对。[分窗明细](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/decision_density_k256.csv) · [统计口径与条件候选](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/decision_density_summary.json)

| D12 | r0 / r1 / r2 有效行 | 多任务 / 单任务 | 选择 NO_CLAIM | Claim / Complete | Forced Continue 机器人行 | 全队无有效行 D12 | WAIT robot·s |
|---|---|---:|---:|---:|---:|---:|---:|
| 1–256 | 3 / 4 / 1 | 8 / 0 | 3 | 5 / 2 | 760 | 251 | 0 |
| 257–512 | 0 / 2 / 1 | 3 / 0 | 0 | 3 / 3 | 765 | 253 | 9.025 |
| 513–768 | 0 / 1 / 1 | 2 / 0 | 0 | 2 / 2 | 766 | 254 | 8.100 |
| 769–1024 | 1 / 2 / 1 | 4 / 0 | 0 | 4 / 4 | 764 | 252 | 4.900 |
| 1025–1280 | 2 / 1 / 1 | 3 / 1 | 0 | 4 / 4 | 764 | 252 | 25.917 |
| 1281–1536 | 0 / 2 / 0 | 2 / 0 | 0 | 2 / 2 | 766 | 254 | 51.200 |
| 1537–1792 | 0 / 2 / 0 | 2 / 0 | 0 | 2 / 2 | 766 | 254 | 51.200 |
| 1793–1800（尾 8） | 0 / 0 / 0 | 0 / 0 | 0 | 0 / 0 | 24 | 8 | 1.600 |

7 个完整窗口中零机会窗口为 0。1800 个 D12 中有 22 个 OPEN 含有效行，其余 1778 个三机均无有效行。25 个有效行均可 NO_CLAIM，24 行有多个合法任务。受控前缀实际选择 3 次 NO_CLAIM。其余 22 次任务提议全部获准。按有效行来源，Nearest 为 15。r0、r1、r2 共获 6、14、5 个有效行，分别完成 4、11、4 项。三阶段边界为受控 #1–473、混合 #474–895、全队 Nearest #896–1800。

- **执行占时。** 540 robot·s 中，运输、定位、扫描、离站等实际工作合计 387.758，初始等其他状态 0.300，路线 WAIT 151.942。三段实际解除的 WAIT 共 22.025。两项未解除等待为 71.017 和 58.900，合计 129.917 robot·s，占全部 WAIT 的 85.5%。这些时间度量绑定中的执行容量，不能换算成假想 Actor 样本。
- **机会为何变少。** 在 5400 个实际机器人行中，5375 行均因已有绑定而强制继续，未观察到因无绑定且候选集为空而被迫空转的行。静态许可分别为 22/33/49，已完成、已占有与动态 Station 限制会进一步缩小自由行内的选择范围。r0 在 #1152 被压到 1 个候选，r2 则有实际改选机会。
- **等待时是否还有其他工作。** 保留所有其他绑定、实测占位和预留，仅令被检查机器人在 Station 查询中暂时无绑定。#1091 的 r2 有 33 个未占有静态候选，27 个过 Station。#1213 的 r0 为 9→0，r2 为 31→9。末次 OPEN #1800 的 r0 为 7→0，r2 为 27→8，分别为 global61、37、117、79、67、143、49、25。实际两车仍有绑定，自由行均为 0。这只支持未来研究安全释放后是否能重选。[条件候选复算](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/repro/decision_density.py)

## F · 恢复 U8 的判断与边界

**训练前无需增加空间协调守卫。** 直接理由有三点。原 DVM、生命周期和完成奖励在可解释的时刻提供决策与结果。r2 的早期 OPEN 有充足的真实选择，保留该动作空间有研究意义。固定圆盘在本例会排除通过细几何验证的原任务，直接将它升级为 Action Mask 会把规划保守性传入学习问题。R16 证明环境能持续产生交付和决策机会，未检验学习策略的效果，也未保证后续 on-policy 每窗都有同样的分布。

下一次经授权的学习应先按机器人和 K256 窗口核算实际有效行、多候选行及完成奖励。以真实 on-policy 数据为依据，再决定是否研究利用已有同伴预留信息对可选任务排序。此类比较可复用每个 OPEN 已有的站点与同伴几何，无须编译全部候选路线。本轮没有验证排序对覆盖率的净收益。

若后续研究生命周期重分配，优先关注 r2。现有普通 Release 与新增 terminal failed-pair 是不同事实。CR12 现有取消路径需原 owner/token/request/capture 身份一致、健康驻留与 OFF、无 pending/data/custody、Authority 释放及原绑定/适配器退休，然后才有下一次合法 OPEN。上述路径未在 `WAIT_CONTINUATION_ROUTE` 上证实可以直接中止和重绑。暂时占位没有永久失败证据，本轮不给等待添加超时。R8/R11/R13 的原 Native 结论和 R16 的停车关闭状态沿用。[CR12 事务适配器](../../../assignment_cr12_execution_adapter.py) · [生命周期转换合同](../../../assignment_lifecycle_transition_contract.py)

U8 的原 manifest SHA-256 已只读核对为 `6124e5f38a2c5e775e8e3c5ebc5048d03d2d8406b61299df78c8ebe42223520d`。completed_update=8、next_update=9、schedule=24，累计优化消费 2048 D12。R17 未加载权重、未恢复 checkpoint、未运行 Native 或优化。AGV 业务停车 5e-4、Carrier/高精度 PARK 1e-4、关节 0.01 rad/s，以及 Station、Carrier profile、TGS、Force Drive、FixedJoint、120 Hz 和几何余量均按 R16 封存。

## G · 里程碑提交准备

**完成独立审阅后，可由用户按显式文件清单手动提交源码、配置、测试和研究报告。** 当前分支 `main`，相对本地 `origin/main` ahead 9，HEAD `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`，索引为空。工作区有 25 个 tracked 修改。计入本报告后有 51 个非忽略 untracked 文件。清单给出逐路径状态、功能分类、大小、已核验的冻结输入及外部依赖。[完整只读清单](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/milestone_commit_inventory.json) · [盘点脚本](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/repro/inventory.py)

| 提交范围 | 文件及含义 |
|---|---|
| S5 域与配置 | untracked `_cr12_surface_instances.py`、`_cr12_offline_positioning.py`、`prepare_cr12_surface_pool.py`、`review_cr12_surface_pool.py`。v1/v2 目录合计 13 个配置、候选、生成/复核依据与字节格式文件。最大的非忽略新增文件为 v1/generation.json，420,573 B。 |
| 空间分配、准入与 R11 驶离 | untracked `_cr12_spatial_allocation.py`、`_cr12_route_compatibility.py`、`_cr12_route_admission.py`、`_cr12_route_refinement.py`。配套 tracked 修改覆盖 bridge、空间仲裁、场景几何及执行入口。R11 的候选与复核位于准入和精化代码。 |
| R13 交接、R15/R16 业务停车 | tracked 的 `_cr12_multi_robot_runtime.py`、`_cr12_task_station_planar_contract.py` 及同一历史里程碑的控制、相机、学习桥接、动作证据和记录器。完整路径见清单，本轮未编辑这些文件。 |
| 测试 | 新增的 9 个 `test_cr12_*.py` 后缀为 `departure_wait_handoff`、`route_admission`、`route_compatibility`、`route_refinement`、`s5_surface_training`、`spatial_allocation`、`spatial_first_route_wait`、`spatial_learning_transaction`、`surface_refinement_integration`。另有 2 个 tracked 测试修改。 |
| 研究与维护 | 21 篇 untracked 阶段报告覆盖 S5-A、S5-B、S5-C、R1–R17 及 R13-R1。两个 tracked 导航为 TASK_PROGRESS.md 和 REPORT_INDEX.md。报告包含 R17 的主要数值和判断。 |

**新克隆的复现边界。** R16 的 63 项直接输入和 5 项资产在本机均与冻结 SHA 一致。其中 5 个评价/观测脚本在忽略的历史 logs，4 个派生 USD 由用户在 Git 之外管理，对应 URDF 已跟踪。U8 权重、历史收据、原始 Native 数据和 R17 复算材料同样保留在本机忽略目录。现有 v2 的 `s5_c_resume_u2_u8.json` 明确输入历史 R5/U1。它是历史 U2–U8 配置，未来 U8→U9 的输入应核实为本次验证的 U8 generation。完整历史评价无法仅从此里程碑的新克隆重放，源码里程碑的手动提交条件与这一点相容。[历史配置](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v2/s5_c_resume_u2_u8.json) · [冻结依赖清单](../../../../../../../../logs/scan_assignment/20261202_s5_c_r17/milestone_commit_inventory.json)

本轮未暂存、提交或更改 Git 历史，没有清理或移动历史实验资产。R17 停止于 GPT 独立审阅点，R18 和 U8 优化均未启动。
