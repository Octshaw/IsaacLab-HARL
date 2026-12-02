# S5-C-R12 · Native 驶离与持续任务推进验证

## Part A — Executive Summary

**R11 在真实 Native 物理 Episode 中解除了 R9 的 r0/r2 后继起步互阻。** r2/global9 驶出原同伴盘，完成 2972 包运输并进入 ARM positioning。r0/global91 保留原绑定，在 r2 已推进 211 包时获得普通路线，实际执行了 3153/5323 包。停止时，两项后继扫描均未交付。

一次 Headless attempt 封存 **655 个完整 D12、65.5 业务秒、9 次 Claim、6 次 Authority Complete**。r1 完成自己的历史前缀后，用 Nearest 从两个真实 OPEN 依次领取 global47、global93，前一项已交付。后一项在 post 7871 从 departure 转入后继路线等待时触发原停车守卫，作业提前结束。R12-A 取得驶离、运输和解阻证据，后继双交付仍待验证。R12-B 已进入混合阶段，全队 Nearest 及 180 秒持续性未观察到。

**Classification** `S5-C-R12-NATIVE-EGRESS-AND-PEER-RELAUNCH-VERIFIED-PARTIAL-PROGRESS-STOPPED-AT-CONTINUATION-PARKING-GUARD`。[监督结果](../../../../../../../../logs/scan_assignment/s5_c_r12_egress_progress_m3n50/attempt_01/owner.json) · [封存首错与分量复算](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/stop_evidence.json) · [实测跟踪](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/tracking.json)

## Part B — Experiment Identity

| 项目 | 实际输入及核查 |
|---|---|
| 源码 | HEAD `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`，main ahead 9，入场 index 为空，工作树含既有阶段改动。R11 的 54 项直接输入聚合 SHA 为 `45feacb97a619b077d66477fbd24c9e2e49224fc471a3ac670126a7098c7c273`。R12 固化 59 个直接文件与 5 个资产，收尾逐项重算匹配。 |
| 任务域 | `cr12_s5_surface_pool_v2`，144 个候选、71 个可抽目标、152 条静态许可边。E1，实装 M3/N50，容量 10/300。相同 draw 1 有 50 项、104 边，实例 seed 20261130。 |
| Pool / Viewpoints SHA-256 | `0063670a184d2f6fe26b9f0d403bc433893f9e659d2f2c2ece4a32a9482fa780` 与 `f92cfd85474e6a3c28287bf477702d0f582f960ad469f95903e0374b21688210` |
| Taskset / Execution graph SHA-256 | `61cfda2538eb173b420827574e81302a810118d4b69d0cc5f980968367f68345` 与 `9122f1be76dff61584568ea756908bfa88e1403ed248d6150c374eaa6430a212` |
| 初态及执行 | 原场景初始 Station 与关节。R9/R12 第一个 Native post 的三台 AGV、Carrier、q、dq、Carrier twist 记录逐值相同。Kinematic Carrier、FixedJoint、Dynamic AGV、CR12 Force Drive、Scanner；原 `cr12_carrier_direct_v1.json` 档位为 0.20 m/s²、3 m/s、0.35 rad/s、0.30 rad/s²。 |
| 时间与守卫 | 120 Hz，12 interval/D12，逻辑 0.1 s/D12，H=60000 interval，即 500 秒。计划收集 1800 个完整 D12 后在行政边界停车。实际 `administrative_horizon=null`，`execution_recovery=None`。保留 2 mm/侧 WORLD、actual/midpoint/endpoint、细化、Scanner/工件、W8、Camera/OFF 和交付合同。 |
| 模式 | 一个 Headless App，启用相机，D3D12，Lightweight。运行时契约由 R9 draw 1 工厂建立，preflight 里的历史训练 profile 名称仅标识工厂来源。实际入口断言 collection、learning、frozen_policy、probe_collection 均关闭，使用独立 nearest reward ledger。 |

从仓库根目录执行了一次下列命令。外层建立 original Windows Job，子进程使用生产 `run_multi_robot_baseline` 与原关闭监督。先前仅做 CPU 输入核查。实验胶水负责提供 proposal、保存观测、处理第 1800 个完整边界，R8/R11 在每次实际 Claim/发车时按当前源重新判断。[冻结配置、直接输入与资产 SHA](../../../../../../../../logs/scan_assignment/s5_c_r12_egress_progress_m3n50/attempt_01/preflight.json) · [启动与切换驱动](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/repro/evaluate.py) · [监督实参及软资源合同](../../../../../../../../logs/scan_assignment/s5_c_r12_egress_progress_m3n50/attempt_01/owner.json)

```powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 -u 'logs/scan_assignment/20261201_s5_c_r12/repro/evaluate.py'
```

## Part C — Historical Prefix and Reproduction

| 机器人 | 按真实 OPEN 发生的绑定，global/local，括号为本 Episode 的 D12 |
|---|---|
| r2 | 112/5（1）→ 9/34（316） |
| r0 | 138/41（2）→ 91/11（241） |
| r1 | 62/18（3）→ 71/9（154）→ 69/13（344）→ **Nearest** 47/10（473）→ **Nearest** 93/6（599） |

首次 OPEN 读取 post 1，r2 在 post 2 建立业务起点并发车；另两次首批 OPEN 读取 post 14、26。7 次历史指定绑定全部通过 mask、Resolver、Authority 和正式执行入口。3 个有资格的 external NO-CLAIM 行用于还原首批顺序。R9 原 Actor 的落选 proposal 及其训练语义没有进入本轮。各后继仅在前项真实 Complete 之后的合法 OPEN 提出，divergence 为零，物理 Episode、占位、ownership 和奖励连续。R9 累计优化槽号比两个 Episode 的本地 D12 大 256，例如 r0 本地 Complete 240、Claim 241 对应历史槽 496、497。[逐项绑定与 token](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/claims.csv) · [OPEN 的原始输入、候选、有效动作与来源](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/allocation_events.csv)

## Part D — Native Egress Verification

| Source post | 观测 |
|---:|---|
| 2882 / 3635 | r0 交付 global138 并在后继 OPEN 绑定 global91。departure 到达后，普通 planner 给出 `start_blocked`，唯一盘为 r2，起点有符号间隙 −0.759789 m。r0 的 detour 补充候选在原跨机复核第 184 interval 与 r2 冲突，继续保留任务等待。 |
| 3782 / 4507 | r2 交付 global112 并在后继 OPEN 绑定 global9。departure 到达后，普通 planner 的两个原盘分别为 r0 (0.775893, −1.843047, R=0.979633) 与 r1 (−2.481965, 0.854109, R=0.973647)，只有 r0 阻挡起点，间隙 −0.179216 m。 |
| 4507 → 4508 | r2 的实测 AGV 为 (2.249884, −1.703457, 0.053000) m。Carrier twist 为零，AGV 线/角速度模为 0.00004388 m/s、0.00005352 rad/s，最大关节速度 0.000252 rad/s。正式发车复核接纳 2972 包 detour。第一个提交边界为 4507，第一份对应反馈在 4508；实际 Carrier 与 AGV 从 4537 开始位移超过 1 mm。 |
| 4709 | r2 实测 AGV 首次越出原 r0 盘，XY=(2.434488, −1.757447) m，间隙 +0.001000 m；到本次 route_complete 为止，后续逐 post 未重入该冻结起点盘。行进中的同伴另外受在线守卫约束。 |
| 4718 → 4719 | r0 在 D12 #394 的 OPEN 重评，以保留全部 peer disks 的普通 detour 发车。r1 当时为 DEPARTING，r2 已完成 211 包，准入比较其剩余 2761 包。r0 首次对应反馈在 4719，4754 的实际位移超过 1 mm。自 post 3635 等待 **9.025 s**；自 r2 发车经过 1.7583 s。 |
| 7479 / 7871 | r2 的 2972/2972 包均获相邻 post 反馈，正常 route_complete 后进入 ARM positioning。两机后继包的实测反馈重叠于 4719–7479（含首尾，2761 interval，23.008 s）。停止时 r0 已提交并完成 3153/5323 包，r2 仍在 ARM，两个原绑定都在。 |

r2 的实际参考 SHA 为 `7352ded70be92430c12b992666e71d778494087842181e982ca4cac90f9b5b70`，与 R11 CPU 的同一参考一致。隔离 r0 盘只用于生成候选。实际准入再次检查解码前缀（exit 202）、实测安装变换半步前缀（exit 403/5944）、本机逐包工件/局部几何、两台同伴的局部几何及整队跨机包围体。r1 当时处于 DEPARTING，没有已发运输路线，按实测占位参加检查。r0 在 4718 的 Native 参考为 **5323** 包，SHA `fb3e08df7b8e0d1000be1ee7c33ea27b9e8155fa16d558918c833fca89c6badc`。R11 CPU 反事实的 5321 包及 SHA `dea2afec…` 只作历史对照。[原始拒绝、候选、launch 及逐机几何](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/egress_events.json) · [停车实测 q/dq、盘与等待重评](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/waiting_summary.json)

首包证据由正式 setter 成功返回后递增的计数、实际 packet SHA、逐包解码与连续 Native 反馈闭合。Lightweight 没有逐次导出 SDK setter-return 原行。两条路线的 Carrier 最大平移误差均为 0 m（按所存精度）；AGV 最大平移/姿态误差分别为 r2 **2.80 µm / 3.69 µrad**、r0 **3.35 µm / 2.90 µrad**。r2 的 endpoint 通过，r0 的数字仅覆盖实际 3153 包。已执行的在线 mixed geometry 保留原判据；停止前没有该守卫首错。两项后继任务均未产生扫描、Complete 或完成后的自由 OPEN。[首包数值、反馈及全前缀最大误差](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/tracking.json) · [精确 SHA 重编脚本](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/repro/tracking.py)

## Part E — Sustained Progress

Nearest 取当前 Native Scanner 世界坐标到 viewpoint 世界坐标的三维欧氏距离。先屏蔽非法、已完成、已占用目标，依次处理 r0、r1、r2，屏蔽同次已选项。并列有限代价由 `torch.min` 选第一个 local ID，无有限候选时返回 −1。Station 与路线由生产 mask 和仲裁处理。混合阶段仍有指定 proposal 时，胶水给本次 external 目标保留优先权。两个实际 Nearest OPEN 都只有 r1 自由，分别有 20、19 个合法目标。[正式 Nearest 实现](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/solvers/nearest_solver.py) · [分配流水](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/allocation_events.csv)

- **受控前缀**覆盖 D12 1–472。7 次指定 Claim、5 次 Complete，r1 在 47.2 s 完成 global69。
- **混合阶段**覆盖完整 D12 473–655。r1 选 global47，在 59.8 s 取得 fresh RGB-D、OFF 和 receipt，继而领取 global93。r0/r2 继续原绑定。全队 Nearest 阶段采集量为零。
- 六个完成时点为 **15.3、24.0、31.5、34.3、47.2、59.8 s**。每项均可按 capture ID 对齐 ON、fresh 数据、OFF、Authority receipt 和原任务。D12 完整窗口内，Station 排除累计 121 个候选行内条目，9 次 Claim 前路线检查、0 次拒绝；发车层另有 r0 的实际拒绝。WAIT_FIRST_ROUTE 为零，WAIT_CONTINUATION_ROUTE 的占时集中于 r0。没有无任务可选的空闲机器人行。[逐项交付及数据摘要](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/delivery.json) · [完成事件](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/completion_events.csv)
- 停止时自由选择为零，三车各有绑定，41 项尚未领取。此时 r0 正运输、r2 正定位。全队无限期互锁、主动腾位的必要性、global93 的最终可服务性均未由这段观测确定。新阻断见 Part H。[最终 OPEN](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/waiting_summary.json)

## Part F — Exploratory Comparison with R9

两列均复算同一 draw 的 **0–65.5 业务秒、655 个完整 D12**。第 656 个未结算块仅供首错取证。R9 的分配来自连续更新的 HAPPO，R12 有受控前缀、Nearest 和新增 R11 机制；以下差异只能描述这一段实际运行。[公共窗口对照与逐机负载](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/r9_comparison.json)

| 指标 | R9 | R12 |
|---|---:|---:|
| Claim / Complete；完成占全 50 项比例 | 8 / 5；10% | 9 / 6；12% |
| Complete/Claim；按 r0/r1/r2 分解 | 62.50%；1/3/1 | 66.67%；1/4/1 |
| 归一化完成 AUC | 0.053496 | 0.055237 |
| 有选择的 D12 / 有资格机器人行 | 8 / 11 | 9 / 12（其中 Nearest 2 行） |
| 最长连续无选择 D12 / 全队无 Complete 秒数 | 182 / 18.3 | 150 / 15.3 |
| AGV 实测运输 XY 总长 / 运输总 robot-s | 17.783 m / 64.158 | 33.427 m / 108.800 |
| 等待 robot-s，r0/r1/r2 | 35.225 / 0 / 27.958 | 9.025 / 0 / 0 |
| 有效工作秒数，r0/r1/r2 | 30.175 / 65.300 / 37.542 | 56.375 / 65.300 / 65.500 |
| 同时至少两机运输 / 至少两机工作 | 19.158 s / 37.442 s | 42.167 s / 65.400 s |
| 团队时间代价 / 净业务奖励 | 0.262 / 4.738 | 0.262 / 5.738 |
| 从各自 Lightweight 记录起点到块 655 的墙钟 | 7477.38 s | 6931.54 s |

AUC 定义为 `∫ C(t) dt / (50 × 65.5 s)`，仅在真实 Complete 边界上升。无完成区间包含窗首至首次、末次至窗末。有效工作包含运输、观察、定位、扫描/完成 hold 和离站。每机按 interval 计时，团队并行按相同 Physics interval 求交。更多任务交付来自 r1；r0/r2 的增量主要体现为等待缩短和恢复运输。历史 R9 全程 179.2 s、1792 D12、11/9、17 Actor 行、24013.468 s；R12 后续时间没有样本。[逐机时间与距离](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/per_robot.csv) · [绘图数据](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/progress_curve.csv)

![R9 和 R12 在 0–65.5 业务秒内的累计 Authority Complete](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/completion_curve.png)

## Part G — Runtime Cost and Resources

按本机文件与监督时钟，12 月 1 日 23:51:40 收到任务附件，23:58:31 启动监督，相距约 6 分 51 秒，包含阅读、核查和 CPU 入口准备。App constructor 12.359 s。按 Lightweight 封块时钟，纯前缀至 #472 为 4533.05 s（含记录器初始化段），#473–655 混合阶段再用 2398.49 s。唯一 attempt 总 owned wall **6991.375 s**，即 1 h 56 min 31 s，吞吐 **337.27 D12/h、6.18 eligible rows/h、1.03 Nearest decisions/h、3.09 Complete/h**。[阶段边界与墙钟](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/operation_cost.json)

| 同步计算或资源项目 | 本次实测 |
|---|---|
| post 4507 r2 | 候选生成 3.284885 s（其中 reference compilation 3.283598 s）；补充发车完整验证 0.266198 s（局部/工件段 0.216936 s）。两次记录互不嵌套，合计 3.551083 s，未含普通 planner 首次拒绝及外围回调。 |
| post 3635 r0 及等待 | 首次候选 3.590942 s，发车复核 0.058914 s 后拒绝。后续 90 次危险前缀早退，候选函数合计 0.068975 s，单次 0.000644–0.001317 s。原 planner、重评分派之总包围墙钟未独立记录。 |
| 普通发车、OPEN | post 4718 r0 的 envelope 0.072967 s，逐同伴比较见 launch；整条普通路线编译无独立计时。9 次有检查的 Claim 前仲裁合计 8.320464 s；完整 OPEN 还含求解、Resolver 和 Authority，缺少统一独立计时。 |
| W8 / 相机 | `fixed_8s_active_scope_v1` 的 owner/release 等待按原 8 s 生效。本次首错在主线程已获得服务后的等待准入谓词。同步编译与几何检查各自计时。6 次 ON→fresh 数据 1.054–3.164 s，OFF 请求→确认 0.0010–0.0015 s，6 次交付成功。 |
| 资源 | 入场约 14.34 GiB 可用 RAM、E 盘 198,987,472,896 B、GPU 6549/8188 MiB 空闲；231 次样本中进程树 RSS 峰值 6,413,103,104 B、整卡峰值 3693 MiB、系统最低可用 8,505,020,416 B。 |
| 记录 | 656 个 Lightweight 压缩块（含 seal）12,900,187 B，attempt 目录总 172,858,380 B。RGB-D 仅保留按身份绑定的数据摘要、尺寸、帧和 receipt。 |

[资源采样](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/resources.csv) · [各次计算、相机墙钟和指纹](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/operation_cost.json) · [奖励逐 D12 账本](../../../../../../../../logs/scan_assignment/s5_c_r12_egress_progress_m3n50/attempt_01/nearest_reward.jsonl)

## Part H — Stop State

首错为 **`M2_INTEGRATION_NOT_ESTABLISHED`**，来源 `m2_main_service → _begin_route → continuation wait`，原文 `Continuation cannot wait on moving base or joint feedback`。post 7871，Native sim 65.591670 s，业务原点 post 2；最终物理业务进度为 7869 interval（65.575 s）。已结算边界为 post 7862，随后 9 个 interval 没有结算奖励。周期进度文件最后一次刷新在 #650，Journal 和 Authority 都确认 **#655**。[封存 probe](../../../../../../../../logs/scan_assignment/s5_c_r12_egress_progress_m3n50/attempt_01/probe_result.json) · [停止时的原始计数与实测分量](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/stop_evidence.json)

| 机器人 / 最后绑定 | 首错时的事实 |
|---|---|
| r0 / global91（local11，token 4） | ROUTE，3153/5323 包，未到站 |
| r1 / global93（local6，token 8） | 第 5 次请求，DEPARTING / ARM_POSITIONING，本项尚无发车包。槽内 120/120 属于前项 global47 的已完成运输。 |
| r2 / global9（local34，token 5） | 2972/2972 包到站，ARM_POSITIONING，未收到本项扫描/完成 receipt |

r1 的 Carrier 线/角速度均为 0；最大关节速度 0.00039620 rad/s，限值 0.01。AGV link 线速度 **0.000119529 m/s**、角速度 **0.000130415 rad/s**，均超过各自 **0.000100000** 停车限值。错误绑定唯一定位于 r1。确认的是当前边界的实测残余速度；后续能否自然稳定没有 Native 数据。

用封存的 AGV pose、q 及派生 URDF FK 构造同伴盘，再调用原 planner，返回 `start_blocked`。r2 对 r1 起点的重建间隙 **−0.364373 m**，对目标点 **−0.456835 m**，r0 对两点均有正间隙。该 replay 解释了请求为何需要等待。起点优先检查，不能把目标盘重叠列为一次 Native `goal_blocked` 或真实接触；Lightweight 在首错前未导出该次普通 planner 拒绝的原始独立事件。守卫在进入合法静止等待、提交新包之前生效。末个 OPEN 有 6 已完成、3 绑定、41 未领，三个 mask 仅允许其现有绑定。terminal、truncated、Terminal ACK、Release 与新增 failed-pair 计数均为零。[实际首错与 FK/planner 离线复算](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/repro/stop_review.py) · [局部时间窗、盘及原始状态](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/stop_evidence.json)

12 月 2 日 01:55:04 监督收尾。首错→owned 进程树退出约 36.97 s；进入 close finally→退出约 23.06 s。Timeline stop 调用返回，独立 simulation STOPPED 事件在 App.close 开始后到达。原 source exit-cleanup 的资格检查较早，状态 `NOT_EXECUTED`，source-on-shutdown 返回未获证明；probe 的物理停止分类为 `STOP_UNCONFIRMED`。App.close 确已调用，返回与 post-close clock 为未观察。Windows Job 记录 child exit=0、forced=false、remaining=[]，外层评价驱动因 Native phase=failed 返回 1。三者的语义独立。现场复核父/子 PID 均已退出。[关闭时序](../../../../../../../../logs/scan_assignment/s5_c_r12_egress_progress_m3n50/attempt_01/entry_trace.jsonl) · [关闭消费者结果](../../../../../../../../logs/scan_assignment/s5_c_r12_egress_progress_m3n50/attempt_01/result.json) · [监督回执](../../../../../../../../logs/scan_assignment/s5_c_r12_egress_progress_m3n50/attempt_01/owner.json)

U8 manifest 运行前后均为 `6124e5f38a2c5e775e8e3c5ebc5048d03d2d8406b61299df78c8ebe42223520d`。U1–U8 八份历史 manifest 在位。completed_update=8、next_update=9、schedule=24，历史优化累计消费 2048 D12、R9 未消费尾段 0；R5/R7 的独立历史保留。此次无 Actor 加载参与分配，无 on-policy 样本、optimizer.step、Adam/ValueNorm/LR/RNG 持久化更新或新 checkpoint；655 条奖励只供评价。[U8 manifest](../../../../../../../../logs/scan_assignment/s5_c_r9_u1_resume_m3n50_u8/attempt_01/checkpoints/checkpoint_8/generation_00000000/checkpoint_manifest.json) · [八代清单与本次 namespace 核查](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/operation_cost.json)

## Part I — Research Assessment

1. **R11 真实驶离已验证。** r2 保留源任务，按实际准入的参考驶出冻结盘，连续跟踪至完整运输到站。
2. **原 R9 的起步互阻已解除。** r0 从同一等待关系通过自然重评获得新的普通路线，两台后继车有 23.008 s 实测并行运输。
3. **r0/r2 后继任务交付尚未验证。** r2 到达 positioning，r0 中途停止。团队另有 6 次真实交付，其中包含混合阶段的 global47。
4. **观察到新的合法分配机会。** r1 两次自由 OPEN 均获得有效 Claim；r0/r2 恢复后的自由 OPEN 尚未到达。
5. **Nearest 可在当前自由度上推进一个完整后继任务。** 第二个自由分配触发另一执行阻断。全队长期 Nearest 能力与正式策略排名仍需独立证据。
6. **当前优先处理 post 7871 的 departure→静止等待交接。** 两项 AGV 实测越限已定位；目标端盘重叠是需要保留的几何条件。现有结果不足以决定新增主动腾位、目标驶入或放宽停车阈值。
7. **S5-C 执行专项暂不能据此关闭。** R11 针对特定起步反例的 Native 证据成立，原任务双交付和持续窗口的验收条件尚有缺口。
8. **下一阶段先定向审阅 r1/global93 的等待交接。** 可用本次封存末状态区分离站结束条件与等待入口停车条件，之后再决定何时开展综合学习与 baseline 评估。本轮到报告及导航更新为止。

复算从仓库根目录使用本次 Python，依次运行 `review.py`、`tracking.py`、`operations.py`、`stop_review.py`。这些脚本只读取封存材料，不启动 Isaac。公共窗口逐块检查 SHA 链，reward 与独立 ledger 核对，首包参考必须重编得到实际 launch SHA。[统计与图表复算](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/repro/review.py) · [资源、来源和闭环账本复算](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/repro/operations.py) · [汇总指标](../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/metrics.json)
