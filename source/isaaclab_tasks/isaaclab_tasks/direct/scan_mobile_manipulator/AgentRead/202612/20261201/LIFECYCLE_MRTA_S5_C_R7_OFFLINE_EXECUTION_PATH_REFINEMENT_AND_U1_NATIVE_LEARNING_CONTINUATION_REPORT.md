# S5-C-R7 · 离线定位主方案修订与 U1 Native 续训

2026-12-01 · E1 / Actual M3/N50 / capacity M10/N300 · Environment-revised continuation

## A. 结果

**离线主方案修复完成，U1 已在新版执行域的 Native App 中恢复并开始真实采样。U2 未完成。** 原有 152 条边全部复查，仅 r0/global12 需要更换 Station 和 endpoint IK，保留原任务、departure 和全部许可边。唯一一次正式 resume 在 draw 1 取得 60 个完整 D12、4 个真实多候选 Actor 样本和 3 次 Claim。三机仍在运输，post 726 的 r0/r2 AGV 跨机 mixed candidate 触发原 AABB 守卫。修订边没有被领取。没有新 Complete、S10、优化消费或新 checkpoint，最后可恢复代仍为 R5 U1，累计消费 256 槽。

分类为 `R7-OFFLINE-152-REVIEWED-ONE-PRIMARY-REPAIRED / ENVIRONMENT-REVISED-NATIVE-RESUME-VERIFIED / U2-COLLECTION-INTERRUPTED-CROSS-ROBOT-GEOMETRY`。监督器关闭完成，未重启。

## B. 离线定位复核与修复

入场 main，HEAD `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`，暂存区为空，保留既有工作树。依据 AGENTS、两份导航、R5 运行与 U1，以及已独审通过的 R6 原始反例，按已许可的边开展复查。[R6 主报告](LIFECYCLE_MRTA_S5_C_R6_SCANNER_WORKPIECE_GEOMETRY_DIAGNOSIS_AND_EXECUTION_FAILURE_ASSESSMENT_REPORT.md)

**152/152 条边完成复查，A=151，B=1，C=0，D=0。** 在正式池中保留原 144 个目标、71 个可抽取目标和全部静态许可关系。未对原不支持的 280 条边重新搜索。先查 r0/global12，再按 draw 1 和其余边排序。每条边的参考数、失败索引和耗时见明细。[逐边 CSV](../../../../../../../../logs/scan_assignment/20261201_s5_c_r7/pairs.csv) · [原逐边整机复核](../../../../../../../../logs/scan_assignment/20261201_s5_c_r7/mounted.jsonl)

**方法。** 离线工具从已封存的同配置 composed USD 记录恢复各机器人原碰撞快照，核对工件 placement、形状身份和 body 绑定。使用正式 ActualStartReference、工况下的 arc 长度、五次关节时间律、标准 servo 的 joint reference 及 NativePositionServo 相同的 float32 量化。从零姿和对应 Pair 的 departure 分别生成轨迹，逐个检查局部参考 0…arc_steps。实际生产第一次从实测运输姿态接管，续接任务从实测到站姿态接管；离站若需要，采用**上一任务**的 departure。两个名义起点分别代表初次运输和有代表性的后续运输；相邻任务的不同 departure 和跟踪误差没有被穷举。标准双目标执行器在 arc 后重复终点关节参考，桥接/保持的重复几何只计一次。[参考核查模块](../../../../../../../../scripts/environments/_cr12_offline_positioning.py) · [池准备入口](../../../../../../../../scripts/environments/prepare_cr12_surface_pool.py)

实际复用了 `_cr12_workpiece_pairs.check` 的 link_6 和 Scanner 筛查/完整 refinement、`validate_current_geometry` 的 mounted/self/ground/envelope，以及 `cross_geometry` 对名义停车同伴和 Carrier 的检查。离站点按 TRANSPORT_JOINT_HOLD 硬验包络；ARM 定位按原相位语义。准备入口保留原 S5-B 的运输、各形状对工件和七点检查，在冻结候选前补充逐项生产参考。使用 `prepare_cr12_surface_pool.py <新准备目录> --scene-result <具有匹配快照的场景结果>` 可用于后续准备。本次定向复查无需重建整池 IK。实际运行使用原 2 mm/侧 WORLD margin、AABB/refinement、actual/projected/nominal 与 mixed candidate、关节限制、Force Drive、实际反馈及 W8 原守卫。这些离散名义结果不覆盖连续扫掠、未来实测跟踪或动态同伴。[筛查复现脚本](../../../../../../../../logs/scan_assignment/20261201_s5_c_r7/repro/audit.py) · [原运行时几何消费者](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py)

| 成本与覆盖 | 本轮实测 |
|---|---:|
| 全 152 边的两个起点，先行 link_6/Scanner 筛查 | 150,000 个参考，8 进程 wall 12.313 s |
| 同一 152 边，逐参考加 mounted/self/静止同伴和各边运输保持检查 | 150,000 个参考，8 进程 wall 179.234 s，路径循环 worker 时间合计 1367.892 s |
| 全检查中的末端形状精查 | 10 个 shape check 越过 screen；统计按形状调用计数 |
| 唯一缺陷边重新准备 | 21.063 s，含新方案定位与反向离站检查 |

150,000 是每一遍的实际检查量。每条失败路径记到首个拒绝，其余路径检查到终点。R6 实测反例另用完整后缀验证。全检查 worker 耗时包含生成/量化关节目标、FK、几何及诊断，未把这些时间拆作独立测量。

**r0/global12。** 旧 Station + 原 seed 从零姿在 352/573、从 departure 在 290/509 首次拒绝。R5 的真实 takeover 输入用同一新检查器精确检出 290–294；原未提交候选的 gap −0.606610744 mm、support −0.517562532 mm 和 face 16796 保持可复现。原 Station 的两条既有 IK 初始分支落回同一关节分支，零姿路径仍违规，仅调 departure 无法消除它。于是取该**同一目标**上已有的另一 Station/endpoint 作为候选，对 r0 完整重验，保留原 departure。两套路径分别通过 541/471 个参考，反向离站到原 waypoint 通过 471 个参考。保持原测量模型、Camera/Scanner 世界目标和 global ID。[搜索及每次结果](../../../../../../../../logs/scan_assignment/20261201_s5_c_r7/repair_12_0.json) · [复算入口](../../../../../../../../logs/scan_assignment/20261201_s5_c_r7/repro/repair.py)

| r0/global12 | v1 | v2 |
|---|---|---|
| Station (x,y,z,yaw)，m/rad | (.933342, −1.843946, .053, 2.268928) | (1.419542, −1.693215, .053, 2.443461) |
| Endpoint seed，rad | (−.260740, 1.491855, 1.141886, −.167702, −2.761864, −1.374623) | (−.013836, 1.617571, .740326, −.173562, −2.446629, −1.772748) |
| Departure，rad | (−.055516, .314228, .246039, −.035480, −.587557, −.292468) | 相同 |
| 准备 FK 位置/角误差 | 7.53e−8 m / 6.39e−8 rad | 2.96e−8 m / 5.07e−8 rad |
| 零姿 reference steps（含 120 bridge） | 693 | 660 |
| 从初始站的代表性 detour 长度 / 规划秒 | 4.277942 m / 15.6906 s | 3.802948 m / 14.6975 s |
| 从 R5 上一站真实路线编译输入（含当时 peer disks） | .102361 m / 210 包，SHA 与原始 run 相同 | .410464 m / 417 包 |

v2 初始运输由正式编译器生成 1767 包，沿原运输采样标准复核 49 个点（含折点邻域）。在 R5 第二请求真实起点的反事实路线，按同一标准检查 12 个运输点；用 R5 实测到站关节和新名义到站 base 重建，471 个定位参考通过。前者变短，后者变长，改动的成本取决于起点。反事实路径只在 CPU 上执行过。[后续路线和姿态对照](../../../../../../../../logs/scan_assignment/20261201_s5_c_r7/continuation_geometry.json) · [代码](../../../../../../../../logs/scan_assignment/20261201_s5_c_r7/repro/continuation_geometry.py)

## C. 正式执行域 v2

| 冻结身份 | v1 | v2 |
|---|---|---|
| Pool SHA-256 | `574557bdaefaff964f9c511863e037f7f268ac571fc9ef4767703b92283b5374` | `0063670a184d2f6fe26b9f0d403bc433893f9e659d2f2c2ece4a32a9482fa780` |
| Viewpoints SHA-256 | `f92cfd85474e6a3c28287bf477702d0f582f960ad469f95903e0374b21688210` | 相同字节 |
| draw 0 taskset，50 任务/114 边 | `8cb9ed4aed008fc388a7981627c3f4c9896a390a5bee2efbe65426809f9432d2` | 相同 |
| draw 1 taskset，50 任务/104 边 | `61cfda2538eb173b420827574e81302a810118d4b69d0cc5f980968367f68345` | 相同 |
| draw 0 execution | `2f7a43a52709756de8423e578173df060c7c566339a16c1a047a595e0bcbd274` | `3ce35bd813874b10e169fec971715273a89674a1cce5a49887d2c0101b86f808` |
| draw 1 execution | `5bd78c9bfdca5ed4c1f98e4d01ac2900e8d1e9f7132e7e5bc661c5701d602685` | `9122f1be76dff61584568ea756908bfa88e1403ed248d6150c374eaa6430a212` |

通过正式 TrainingConfig 和 materialize 创建两个 draw，逐项比对 local/global 映射、所有目标矩阵和每机 legal_tasks。global 12 在 draw 0 为 local 20，在实际续训 draw 1 为 local 48。对每个版本独立构造 CR12SpatialAllocation，再比较候选 Station 的碰撞包围盒，只有发生修订的 Station 改变。这两个 draw 上与其他许可 Station 的成对冲突布尔矩阵恰好未改；对同一组静止同伴观测，可以分别构造 v1 阻塞/v2 放行和 v1 放行/v2 阻塞，证明实际同伴与候选 Station 的临时占位使用的是新位置。同槽空间冲突照原 Resolver 顺序处置。全局仍为一边一个主方案。[版本 manifest、快照及源码 SHA](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v2/manifest.json) · [版本化和正式 compiler 检查](../../../../../../../../logs/scan_assignment/20261201_s5_c_r7/repro/version.py)

## D. U1 兼容性与 Native 入场

v2 只修订一个执行方案。正式恢复配置保留 E1、Actual 3/50、capacity 10/300、seed 20261130、120 Hz、D12、H=60000、K=256、总 schedule 24、checkpoint_interval 1、Lightweight、原 Carrier 和 Force Drive。正常 recovery=None。输入 U1 manifest SHA `e07f0184966fb37264e9a6ecd17e62dc4eb55244eae4671aecb1a43415bdd1d8`，新增 updates=7。旧 K2 的 82 槽始终归 R5 未消费证据。CPU 从新配置经正式 learner 建模及完整 load 至新 Episode 请求，对照 R6 的 10 组 Actor、Critic、Adam digest 及实际消费进度。CPU 检查在物理 Stage 创建前返回。15 项定向 pytest 通过（35.01 s），涉及实际池/多 stage 输入、固定 K 采集、空间占位和策略事务。[v2 正式配置](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v2/s5_c_resume_u2_u8.json) · [CPU 恢复记录](../../../../../../../../logs/scan_assignment/20261201_s5_c_r7/resume_load.json)

启动前可用 RAM 约 14.44 GiB、RTX 4060 Ti 可用 VRAM 6641 MiB / 8188 MiB、E 盘可用约 182.92 GiB；未见冲突 Isaac/Kit 进程，独立 attempt 路径此前不存在。正式运行采用 headless D3D12 / camera、原 RESOURCE_ESTIMATES_ONLY 和受控关闭，未新增墙钟限制。原优化状态和源执行环境均可追溯，本次属于 **Environment-revised continuation**。[Native pilot](../../../../../../../../logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/attempt_01/pilot.json) · [实际恢复身份](../../../../../../../../logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/attempt_01/resume_load.json)

## E. Native 续训、行为与学习信用

**U1 的优化状态进入了真实 Native 采集。** `RESUME_FROM_CHECKPOINT` 指向原 manifest，Native `resume_load.json` 的 10 组 Actor 权重/Adam、Critic 权重/Adam、ValueNorm 和 RNG digest 逐项等于 v2 CPU 正式加载结果。父代 Actor slot 0–2 的 Adam step 均为 1，其余为 0，Critic step 1；历史 Actor 样本 2/2/3。父代保存 LR .0004791666667，生产 begin_rollout 按 global position 2/24 对模型应用 .0004583333333；本次没有 U2 optimizer step 或 update 级 LR/ValueNorm 回执。父代的 torch RNG 与顺序种子合同继续使用，全局 U2 的顺序种子为 20261131，未进入实际 Actor 更新排序。

新 namespace 为 `s5_c_r7_u1_resume_m3n50_u8_attempt_01_episode_000`，实际 ordinal=1，pool/taskset/执行身份与 CPU materialize 一致。host 在 fork_rng 内建立新 Stage；新初始域没有旧 owner、旧请求或已完成任务。第一条 transition 的 episode/transition generation 为 0/0；其初始 OPEN 在未步进域建立。旧 U1 checkpoint 有一个活动 Episode，生产 begin_rollout 的 restart 分支在内存记录旧代 interrupted、新来源、零奖励且无虚假 terminal。磁盘可核对父/新 namespace、resume 事件和 rollout_begin；没有 reviewed update 将这次内存 restart_events 再持久化为新 checkpoint。首槽为 global D12 **257**，slot 0，behavior version `bounded-happo-before-update-2`，策略 schema `2103af6745625a09c3637c92d0e5ab007976ae4d2ce4367b55ea4b08d5a64b96`。[新实例](../../../../../../../../logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/attempt_01/episode_000/instance.json) · [学习事件](../../../../../../../../logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/attempt_01/training_events.jsonl) · [实际 Collector 槽](../../../../../../../../logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/attempt_01/training_slots.jsonl)

| 迭代 | 完整 D12 | 真实行 / padding | DVM / 多候选 / 单候选 | 主动 NO-CLAIM / forced spatial idle / forced continue | Claim / Complete / 奖励 | 优化消费 |
|---|---:|---:|---:|---:|---|---|
| 本次 global U2 采集，未满 K | 60/256，global 257–316 | 180 / 420 | 4 / 4 / 0 | 0 / 0 / 176 | 3 / 0 / −0.0240 | Critic collected 60、consumed 0；三机 Actor collected 1/2/1、consumed 0/0/0 |
| U3–U8 | 0 | 0 | 0 | 0 | 0 / 0 / 0 | 均未开始 |
| 历史 U1（累计实际消费） | 256/256 | 768 / 1792 | 7 / 7 / 0 | 主动 NO-CLAIM 1 | 2 Complete / +1.8976 | Critic 256、Actor 2/2/3、S10、父 checkpoint |

本次没有完整新 rollout、K 末 bootstrap、GAE/return、advantage、loss、Actor/Critic 更新或新 ValueNorm。60 槽分别获得团队时间项 −.0004；0 个完成奖励。行为模型进入 Collector 和未满 K 的历史存储后，优化没有消费这些样本。R5 U1 发布后的 82 槽和 R7 的 60 槽属于不同的中断物理历史，各自保留。可恢复状态仍是 U1。累计已优化的正完成奖励仍是 U1 的两笔。

| OPEN / global D12 | 机器人 | base / blocked / legal tasks | raw → effective（local） | 历史 logprob | 真实结果 |
|---|---|---:|---|---:|---|
| 1 / 257 | r0 | 22 / 0 / 22 | 23 → 23 | −3.155720 | Claim global107，token 0 |
| 1 / 257 | r1 | 33 / 0 / 33 | 41 → −1 | −3.556169 | 与获胜 r2/local5 的 Station 冲突，SPATIAL_CONFLICT_LOSER |
| 1 / 257 | r2 | 49 / 0 / 49 | 5 → 5 | −3.952865 | Claim global112，token 0 |
| 2 / 258 | r1 | 32 / 24 / 8 | 42 → 42 | −2.157153 | 真实 stochastic Actor 重选，Claim global94，token 1 |

首个 OPEN 同槽接纳两机，第二个 OPEN 的 24 个阻塞随当拍实际/已接纳 Station 进入历史 mask。没有同一任务争领、强制空间空闲、NO-CLAIM、WAIT_FIRST_ROUTE 或随后观察到的合法边重新开放。三个机器人各领一项，均未到扫描交付。硬几何阻断位于在途 mixed configurations；现有 Station mask 在本例确实阻止了一个终点冲突。三机同时运输记录 712 个 Physics intervals，两机同时运输 12 个（含未完成的第 61 个 block 的 4 个 intervals）。这些记录证实并发和重选，未建立交付效率提升。每个真实 Actor 的原始提案、可选集合、logprob、Resolver 结果和绑定均可追溯。三个 binding 的链止于运输，因而没有 RGB-D/OFF/Authority Complete、同 K/跨 K 完成信用或可归因的正奖励。无第二个实际策略版本可作同态概率或收敛比较。[决策、binding 与审阅结果](../../../../../../../../logs/scan_assignment/20261201_s5_c_r7/learning.json) · [逐槽行为归档](../../../../../../../../logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/attempt_01/training_rollout_000002.json)

## F. 成本与研究结论

| Native wall / 资源 | 实测 |
|---|---:|
| 正式 U1 load（不含建模） | 1.081 s |
| host_ready → learner_ready（含加载及新 Episode） | 18.065 s |
| rollout_begin → interrupted training_end | 398.677 s，含失败传播；60 个完整 D12 自报 elapsed 合计 392.439 s |
| 实际 reviewed optimization / checkpoint 写入 | 0 / 0 |
| first failure → 监督器结束 | 约 5.797 s（关闭/退出区间） |
| owned wall | 429.719 s，单次 App，资源计划 28800 s，owned/cumulative hard deadline 均为 null |
| 以 owned wall 计 D12/h、Critic collected/h | 均为 502.65；Critic consumed/h 为 0 |
| Actor samples/h、多候选 Actor samples/h、Complete/h | 33.51 / 33.51 / 0 |
| 采集区间口径 D12/h、Actor samples/h | 541.79 / 36.12 |
| 采样到的进程树 RSS 峰值 / 整板已用 VRAM 峰值 | 7,430,225,920 B / 3955 MiB（30 s 采样，整板含其他用户） |
| Native attempt / Lightweight blocks / 本次新 checkpoint | 19,468,849 B / 1,345,257 B / 0 B |
| 父 generation（含 manifest） | 398,585,717 B，原地只读使用 |

**学习样本密度为 4/60=0.0667 Actor 样本/D12，4/180=2.22% 实际机器人行。** 本次验证 U1 行为在修订环境中的合法继续采样。没有 U2 的 Adam/LR 更新连续性、未见重新选中修复的 r0/global12，因而该 Pair 只有离线支持。运行中三条活动边均为未修改边。此轮吞吐描述 6.0 个完整业务秒的真实中断前缀。[资源采样](../../../../../../../../logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/resources.csv) · [监督器结果](../../../../../../../../logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/attempt_01/owner.json)

## G. 首错和停止状态

**首错在 Physics post 726，t=6.050000316 s。** 三机 source 均已接受，slot 均为 ROUTE。r0/local23/global107 和 r2/local5/global112 从 post 2 出发，已分别完成 724/2015 和 724/2871 包；r1/local42/global94 从 post 14 出发，已完成 712/963 包。三组绑定仍活动。callback 先保存 trajectory #114296 和 interval_phase #114312，后经跨机检查抛出 `DriveCheckError: Forbidden cross-robot AABB overlap`，failure #114317，seal #114324。闭合最后一块的 SHA 为 `816500dddd81a3392f86aa0ee7635e3c66c517fa12f59c7dd46b6ebd2f7714db`，61 个块完整校验链与 seal 对齐。[封存首错](../../../../../../../../logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/attempt_01/episode_000/probe_result.json)

用本次实际 route_begin 的 B0/A0/M0 和 peer disks 重编两条 detour，字节 SHA 均与首发包序列相同。异常分别指向 `/World/CR12_0/agv/collisions/agv_collision/mesh` 和 r2 对应 mesh。将原始异常中的左/右刚体矩阵与 actual、mid、end 逐一比对，唯一命中 **r0 actual + r2 未提交的 next index 724 endpoint**，矩阵差均为零。按生产 WORLD AABB 和每侧 .002 m offset，r0 actual 对 r2 actual/mid/end 的轴向 gap 分别为 **+4.151046 / +1.723767 / −0.703090 mm**。完整 3×3 结果、两车实际速度见链接。该负值属于包围盒；PhysX 接触/力及实体穿透深度仍未知。两车正在运动，没有确认安全保持、取消收据、Release 或终结 failed-pair 的依据。[首错复算](../../../../../../../../logs/scan_assignment/20261201_s5_c_r7/first_failure.json) · [复算入口](../../../../../../../../logs/scan_assignment/20261201_s5_c_r7/repro/first_failure.py)

最后完整 D12 为新 Episode block 60，post 722，global 316。block 61 的 4 个已观察间隔留在物理封存中，未伪造第 61 个完整 transition。最后完整 rollout、最后 reviewed update、最后已发布 checkpoint 均属于 R5 U1，累计消费 **256 D12**。R7 的 60 个完整未消费槽已 fsync，训练流水没有 export error。原 manifest 已再次哈希一致，新 attempt 内没有 checkpoint generation。[进度与父代指针](../../../../../../../../logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/attempt_01/training_progress.json)

Timeline stop 请求及返回可见，随后观察到 STOPPED；probe 封存时 physical_stop 为 STOP_UNCONFIRMED。原主线程关闭资格检查时尚未满足 STOPPED 上下文，camera release 未在该入口执行。entry_trace 记录 App.close 开始，Python 返回未观察到。owned 子进程退出码 0、forced=false、remaining=[]，Native 业务状态为 failed。**建议下一步仅针对这两条已选运输路线及其同时推进的冲突做定向研究。** 当前证据不支持删除任务、修改 mask/守卫或按单机执行失败释放任务。按授权停止，等待研究决策，无第二次 Native attempt。[结果及关闭资格](../../../../../../../../logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/attempt_01/episode_000/result.json) · [关闭回执](../../../../../../../../logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/attempt_01/episode_000/entry_trace.jsonl)

### 复核入口

从仓库根使用 `C:/isaacenvs/isaac45_harl/python.exe -B -X utf8`。离线复查依次为 `repro/audit.py`、`repro/audit.py --mounted`、`repro/repair.py 12,0`、`repro/version.py`、`repro/restore.py`；它们生成准备证据。运行后只读审阅入口为 `repro/first_failure.py` 与 `repro/review.py`。全部位于本轮离线目录。定向测试为 `-m pytest -q source/isaaclab_tasks/test/test_cr12_s5_surface_training.py source/isaaclab_tasks/test/test_cr12_spatial_allocation.py source/isaaclab_tasks/test/test_cr12_spatial_learning_transaction.py`。本次唯一正式命令使用 `scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s5_c_r7_u1_resume_m3n50_u8/attempt_01 --config scripts/environments/configs/cr12_s5_surface_pool_v2/s5_c_resume_u2_u8.json`。旧池、原 U1 和 R5/R6 记录保留。原始运行与 CPU 明细在本地被忽略的 logs 目录，正式产物为 v2 配置和准备入口；未作 Git 暂存、提交或推送。[审阅代码](../../../../../../../../logs/scan_assignment/20261201_s5_c_r7/repro/review.py)

