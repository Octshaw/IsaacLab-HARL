# S5-B · M3/N50 测量一致任务域与 Native 训练入口实施报告

2026-11-30。**S5-B-IMPLEMENTED-CPU-VERIFIED / READY-FOR-S5-C-PILOT-REVIEW**。在扩大后的 144 个独立蒙皮表面参考目标中，71 个至少有一条可信离线主方案。首个正式抽取覆盖全部 50 项，有 114 条许可边。普通 bounded 入口已能冻结该实例、选择 S4 执行合同并走真实随机 Actor 的策略路径。CPU 合成 D12 已验证领取及跨任务实例的固定 K 收集。新组合的真实 RGB-D 交付、完成奖励、S10 与学习收益仍待 Native 实验。[正式训练配置](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v1/training.json) · [CPU 复核数据，含两个实例的完整映射和名义排程](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v1/cpu_review.json)

## 入场、范围与证据

实际 HEAD 为 `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`。入场时索引为空，工作树已有 S5-A 的未跟踪主报告和两份导航修改。用户本轮通告 S5-A-GPT-REVIEW-PASS-CLOSED。沿用 AgentRead 月份/日期归档及 Phase A、Phase B、S2、S3、S4 结论。历史 N50、N4、旧训练配置保留。当前验证规模 Actual M3/N50、Capacity M10/N300，M10/N300 的 Native 场景和真实训练属于后续实验。本轮没有启动 Isaac App、执行优化、发布 checkpoint 或写 Git 索引。[S5-A 评估](LIFECYCLE_MRTA_S5_A_M3_N50_TASK_DOMAIN_AND_EFFECTIVE_LEARNING_READINESS_ASSESSMENT_REPORT.md) · [S4 执行系统维护手册](LIFECYCLE_MRTA_CR12_MOTION_EXECUTION_AND_S4_FINAL_CLOSURE_MAINTENANCE_GUIDE.md)

## 表面目标与离线执行图

沿用 `visible_skin_region`、原 OBJ 的 WORLD 注册、真实 Camera 安装变换和 TrackScan Sharp49 理想测量模型。在已标识蒙皮组件的 X/Z 分区内交错抽取前后侧，生成种子 20261130；组件 40，定位锚点面 15840，完整网格首交检查过滤 23 个遮挡候选。最终候选两侧各 72 项。表面参考点 XYZ 范围分别是 [−1.417,1.393]、[−0.297,−0.193]、[0.709,1.841] m。最近的两个不同参考点相距 12.70 mm。每一参考点选择一次绕光轴的 roll，冻结同一 Camera 6-DoF 目标，所有机器人共享由安装变换反解的 Scanner WORLD 目标。生成时的九条射线记录属于初选姿态；对最终滚转姿态另外用完整 OBJ 回投中心光轴，144/144 命中原目标面，深度均为 0.300 m，正式范围 [0.1,0.5] m。交点距原表面参考最大 6.86×10⁻¹⁰ m。这项检查证明中心视线的测量意义，不能给出实际帧有效点率。[生成配置](../../../configs/scenarios/generate_cr12_skin_region_v1.yaml) · [生成清单及初选射线](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v1/generation.json) · [初选 CSV](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v1/candidates.csv) · [冻结姿态 CSV](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v1/viewpoints.csv)

从 S4 同侧最近的参考任务复用站位、roll 和离站构型，按新 Scanner 目标平移站位 XY。每个候选对三台实际机器人逐一调用原路线选择器、实际起步 IK/FK 和离线几何工具；考虑初始同伴、静止工件、离站运输包络，并在零位至终点及离站构型至终点两段各取七个关节样点。保留所有通过的主方案，每对只注册一个 Station、endpoint seed 和 departure。152 条支持边的最大 FK 位置/姿态误差分别为 0.344 mm、0.0363 mrad。完整候选每项均保留结果，包括未获得支持的 73 项。280 条未选边分别记录 156 次目标站受阻、83 次该 IK 搜索未恢复原目标、32 次工件几何反例、6 次跨机包围盒重叠和 3 次实际姿态碰撞包围体重叠。反例针对试过的站位、构型和占位。其余站位、真实接触及在线轨迹的普遍可行性未知；没有依据宣告永久物理不可行。[准备器](../../../../../../../../scripts/environments/prepare_cr12_surface_pool.py) · [逐目标主方案、反例和输入指纹](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v1/pool.json)

| 图 | 表面任务 / 已覆盖 | 度 0 / 1 / 2 / 3 | 许可边 / 密度 | r0 / r1 / r2 可选数 | 共享数 / 比例 | 交集 01 / 02 / 12 |
|---|---:|---:|---:|---:|---:|---:|
| 全部候选 | 144 / 71 | 73 / 24 / 13 / 34 | 152/432，35.19% | 35 / 47 / 70 | 47/144，32.64% | 34 / 35 / 46 |
| 正式可抽池 | 71 / 71 | 0 / 24 / 13 / 34 | 152/213，71.36% | 35 / 47 / 70 | 47/71，66.20% | 34 / 35 / 46 |
| 种子首抽 | 50 / 50 | 0 / 14 / 8 / 28 | 114/150，76.00% | 28 / 37 / 49 | 36/50，72.00% | 28 / 28 / 36 |

正式池两侧 32/39，首抽两侧 25/25。选择 144 个候选使这次有界站位搜索得到比单实例多 21 个已支持目标，足以换代抽取；此次以该实际余量停止扩池。首抽 14 个单边任务中，13 个只支持 r2，1 个只支持 r1，r0 的全部选择均可共享。任务数与路径代价共同决定负载，调度过程中宜观察 r2 独占任务的等待。局部 t0/g104、t4/g93、t7/g91 均有三机主方案，可用于后续释放接手研究。首个 OPEN，36 个共享任务真的同时出现在不同机器人合法集合内；该次 CPU 随机提案为局部 [12,37,16]，均得到绑定，实际同提冲突 0。集合交集和实际同提分别计数。生产 `cost_matrix` 仍取当前 Scanner 至任务目标的欧氏距离，首抽许可边最小/中位/最大为 2.517/3.979/6.407 m；共享任务上最远与最近许可者的代价差为 1.119/2.337/3.480 m。

## 首抽的名义排程和占位反例

以各机已有名义结束时刻为起点，在剩余许可边中选择最早结束的一项，加入离站关节行程、点到点路线与定位参考时间。规划时同伴采用初始停放足迹，三台机器人的负载时钟分别累计。50 项均进入排程，r0/r1/r2 分别安排 15/17/18 项，最后一项目标参考结束于 177.6/202.8/174.5 s。行程模型不含相互等待、反馈收敛、采集、OFF、D12 交付及策略的主动空提案。它给出了路线和负载基准，不能证明三机同时执行此表可以完成 N50。[逐项 start/end、离站、运输和定位秒数](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v1/cpu_review.json)

| 机器人 | 首站局部任务，名义耗时 | 后继任务，离站 + 路线 + 定位 | 实际生产路线编译输出，首段 / 后继 Carrier intervals |
|---|---|---|---:|
| r0 | t36，15.54 s | t18，4.26 + 0.71 + 4.30 s | 1172 / 88 |
| r1 | t39，12.73 s | t33，3.45 + 1.66 + 3.31 s | 943 / 202 |
| r2 | t38，10.61 s | t1，3.33 + 1.53 + 3.71 s | 692 / 186 |

这六段另外用 float32 Carrier 起步包和正式轨迹编译器复算。首段实含额外 120 个测量 intervals，后继携带前一任务离站构型；每 40 个路线点及末点检查运输几何，再检查七个到位关节样点。六段均未报告采样几何问题，终点最大差 0.096 µm。独立改变同伴位置，把 r0 放到其 t39 主方案的终点，r1→t39 从可达变成 `start_blocked`，阻挡源为 peer。实际占位变化仍由运行时路线和物理守卫处理。这个反例也限定了静态图和理想排程的解释。

## Episode 任务实例与普通 bounded Host

全局 ID 属于冻结池，局部 t0…t49 同时索引注册、执行图与策略真实任务；后续 250 个 task slots 由容量投影填充。采样器只从当前机器人子集仍有主方案的目标中无放回取配置的 N。固定模式使用 draw 0；随机模式使用独立的 `Random("seed/episode")`，初次 draw 0 已预声明，Stage 换代按序进一。未消费 Torch 行为 RNG，也不在 Episode 内重复求 IK。选择其他固定 seed 时应同步登记其首抽 taskset SHA。训练、验证、测试可分别提供配置和 seed；不同 seed 的任务可能重叠，若需全局互斥分割可分别提供过滤后的已准备池。准备场景把注册的机器人及任务数传给现有执行 adapter，并与 Authority 域维度核对，使实际 N 可配置。实际 Native 布局和已准备机器人仍由 M3 场景给出。[采样、身份与不可变缓存](../../../../../../../../scripts/environments/_cr12_surface_instances.py) · [普通配置工厂](../../../../../../../../scripts/environments/_cr12_bounded_training_config.py)

工厂验证 pool SHA、冻结姿态 CSV、S4 准备输入及 Carrier 选择；按同一 `local_to_global` 重排 CSV、目标 SHA、Station、endpoint 和离站文件，复用生产注册/执行编译。缓存目录按四份输出内容寻址，临时目录完成后发布，同名并发结果校对。每个物理 Stage 写自身的 `instance.json`，收据和学习观测保留本代 namespace/taskset。首抽 taskset 为 `8cb9ed4a…f9432d2`，下一抽为 `61cfda25…7f68345`；重叠 35 个独立目标，逐项复核两抽的局部和全局目标 SHA、主执行者、站位和 endpoint。优化状态 resume 从已完成 Episode 数、以往中断数及 checkpoint 中的 active Episode 数推导新 draw；每次新物理 Stage 重新建立 Authority、adapter、Camera owner 和 ledger。严格或中途恢复均沿用原 optimizer/RNG 加载协议。本轮验证了非零 draw 的实际 Host 输入交接，未新建检查点进行跨进程学习恢复。[Host 与 Stage 交接](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py) · [CPU 验证](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v1/cpu_review.json)

普通入口继续由 `run_cr12_native_bounded_training.py --config …/training.json` 读取 fresh/resume；新的 SurfaceTrainingContract 在原 LayoutBTrainingContract 上复用 S4 preplay Drive 配置和真实 Camera 预热。Carrier + Fixed Joint + Dynamic AGV、六轴 Force Drive、arm-link 重力选择、实际状态起步、点到点定位、离站、每机 slot、真实 Camera、WORLD RGB-D、OFF 与 Authority 交付继续使用原消费者。Carrier 参考线加速度 0.20 m/s²、速度上限 3 m/s，yaw 速度 0.35 rad/s、加速度 0.30 rad/s²。沿用 S4 输入及实测运动守卫。普通训练方法固定为 bounded_happo，S4 外部初领/后继表、固定入段故障参考及代表性停车回调均未带入。Actor 的 raw proposal 经原 Resolver、Authority 与 Collector，独立 Actors、中心 Critic、GAE 和奖励合同沿用。两次 CPU 初始 Actor 输入 [1,10,19751]，Critic [1,19741]，mask [1,10,301]，DVM 仅前三行有效；每个任务对应一个真实前缀 slot，NO-CLAIM 为容量索引 300。两次真实随机 Actor 各完成一个合成反馈 D12，均三次领取，零完成，team reward −0.0004，符合 ΔN_complete − 0.004×0.1。[普通入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [物理合同](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [Carrier 工作档](../../../../../../../../scripts/environments/configs/cr12_carrier_direct_v1.json)

## Horizon、换代与资源消费者

H=60000 个业务 Physics intervals，120 Hz、D12=12，为 500 s、5000 个决策槽。场景给出 physics limit 60008、source limit 60004、每台机器人 5000 次请求、单段 Carrier 上限 39874、每机累计 99874，覆盖在 H 前已接受但尚未走完的路线。每机 graphics/OFF 查询的累计上限 6000000，三机 team 上限 18000000；已把新训练合同接到 graphics 和 OFF 两个实际消费者。playing updates 取至少 H+8。保留新路径以外既有选择。初始化/Stage/关闭窗口分别为 180/120/60 s；沿用 W8、capture 60 s、OFF 30 s、交付尾段 10 s 及物理/接触守卫。每请求 wall 7298 s、playing 18245 s、owned 18975 s 在正式软资源机制中用于报价，独立硬关闭和业务边界继续生效。[场景预算](../../../../../../../../scripts/environments/_cr12_layout_b_scenario.py) · [Graphics 与执行消费者](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [OFF 消费者](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py)

普通 Episode 终结完成 ACK 后，Host 先记本代 60 s teardown 时钟，再 seal、关闭旧资源、保留 App 和建立新 Stage。父进程逐个读取各代 trace；保留 App 的正常 stop intent 由本代关闭时钟承担，不会继续压缩后续 Job deadline。真实失败和最终 App.close 保留关闭计时。普通训练的 close_call_returned 现在也从原 recorder 的实际返回收据读取，区分关闭助手结束和 App.close 返回。CPU 用实际 CompactRecorder 写入和读回两个 stop intent；另以 H=12、K=2 在生产连续 Collector 中跨两个 TIME_LIMIT，两个完整 D12 关联三个不同初始实例，检查新代零 births 和空 failed-pair，填满 K 后在任何更新之前截停。真实 Stage 销毁与 App.close 返回仍须新组合 Native 观测。[关闭时钟](../../../../../../../../scripts/environments/_cr12_failure_closeout_contract.py) · [连续 Collector](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py) · [定向回归测试](../../../../../../test/test_cr12_s5_surface_training.py)

## 普通 Release 与不可恢复终止

正常动作仅在合法 OPEN 提案，执行中的机器人 forced Continue。当前新场景的 `execution_recovery=None`。运行时从 CANCEL_HOLD 发出 pre-ON cancel，生成它的已实现分支要求显式 arm_deadline_v1 和实际末拍 timeout。正常执行错误走原失败/关闭路径。没有找到该配置通向无终结失败证据普通 Release 的业务生产者。若以后引入普通释放，Authority 可在清除 owner 且无 failed-pair 后重新放行，mask 与 Resolver 会接受合法的新提案；执行 session 的 used_task_ids 以及 Camera 对历史 binding 中相同 task ID 的检查却会拒绝同一 Pair。已有 token、generation 和 OFF 证据能用于区分新请求；启用该分支时仍需一并验证旧请求已退役、旧收据拒收和新一代 Camera 绑定。本轮保留这项可定位的合同缺口，未改失败黑名单、重复请求和收据保护。[运行时取消源](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [Camera 历史绑定](../../../../../../../../scripts/environments/_cr12_camera_capture.py) · [Authority 执行交付](../../../assignment_cr12_execution_adapter.py)

现有 Authority 对某未完成任务的所有实际机器人累计 F 为真时可判 TEAM_INFEASIBLE；在稀疏图上与“所有静态合法边已失去”存在差异。首抽所有 required task 均有边，正常训练没有新增冻结失败生产者，本轮未见此差异直接阻断普通入口。忙碌、待结算、资格待恢复、合法 NO-CLAIM 均不能作为新失败门控。全完成、真正失败、H 截断、Job 行政停止仍分别解读。失败终止的统一协议后置至动态恢复研究。

## CPU 复现

在仓库根目录与项目 Python 环境中运行以下命令。用实际准备器重建池并核对训练配置中的 pool SHA。CPU review 对两个实例走生产注册、OPEN、Actor、Resolver 和合成 D12，输出紧凑 JSON；定向测试包含普通 supervisor 冻结和按代 Host 传参。它们均无需 Native App。一次首抽、一次后继抽取、一个短 K 的换代覆盖了本轮实际修改。六个定向 pytest 用例通过。除两个 N50 实例和跨代 Collector 外，还将配置改为固定 N=7，保留同一 M10/N300 容量，验证生产 OPEN、随机提案和完整合成 D12。[准备代码](../../../../../../../../scripts/environments/prepare_cr12_surface_pool.py) · [复核代码](../../../../../../../../scripts/environments/review_cr12_surface_pool.py)

```powershell
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
$folder = 'scripts/environments/configs/cr12_s5_surface_pool_v1'
$env:PYTHONPATH = "$PWD/scripts/environments;$PWD/source/isaaclab_tasks/test;$PWD/source/isaaclab_tasks;$PWD/source/isaaclab"
$env:OPENBLAS_NUM_THREADS = '1'
& $py -B scripts/environments/generate_mesh_viewpoint_csv.py --scenario_config source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/configs/scenarios/generate_cr12_skin_region_v1.yaml --num_viewpoints 144 --seed 20261130 --output_csv "$folder/candidates.csv" --output_json "$folder/generation.json"
& $py -B scripts/environments/prepare_cr12_surface_pool.py $folder
& $py -B scripts/environments/review_cr12_surface_pool.py $folder
& $py -B -m pytest -q source/isaaclab_tasks/test/test_cr12_s5_surface_training.py source/isaaclab_tasks/test/test_cr12_unified_capacity_training.py::test_supervisor_prepares_training_without_app source/isaaclab_tasks/test/test_cr12_unified_capacity_training.py::test_training_identity_and_geometry
```

## S5-C 首试建议

| 项目 | 首试选择与估算依据 |
|---|---|
| 入口与随机性 | E1、fresh、Headless Native、Lightweight、真实扫描；Actor seed 和实例 seed 均为 20261130。正常配置从声明的 draw 0 起步，整个 Episode 冻结，若提前真实终结才换实例。需要跨 Episode 复用相同 N50 时可选 fixed。无指定首领任务。 |
| H、K、U 与 LR | H=500 s，约为理想排程末项 202.8 s 的 2.47 倍，给扫描、占位和行为差异留出空间。K=256 为 25.6 s，U=3 收集 768 个 D12 / 76.8 s，总 LR schedule=24 次 reviewed update。本次消费 schedule 的前三次；按 U 停 Job 不生成 TIME_LIMIT 或虚构 terminal。 |
| 实际完成机会 | 首抽许可边按首站路线加定位参考估得 10.61–36.83 s，中位 23.65 s；长首领可跨一个 K。理想排程在 25.6/51.2/76.8 s 有 6/14/22 项到达参考终点。历史 S4 外部 N4 是 46.1 s 内 4 次实际交付；整窗同比例仅约 6.7 次，不能移植为 N50 预测。首试预期有数次完成机会，0 次也应据实诊断。K 尾端的 Claim 可能在后一 K 才有 Complete，记录真实 bootstrap、GAE 消费窗与政策版本；没有把之后的奖励回填到先前已优化的 K。 |
| 时间 | 历史 S4-R3 502.45 D12/owned h，768 槽的基准约 1.53 h，另有普通 Actor/Critic、优化、保存、不同占位与 I/O 成本。沿用该配置的 owned 软计划 18975 s（5.27 h），分开记录 setup、采样、S10、保存及 teardown。全 H 约 5000 槽，与本次 Job 窗相互独立。 |
| RAM / VRAM | K256 Collector 直接数组约 216.26 MiB。历史 10/300 K32 子进程工作集峰值 7.295 GiB，K256 多约 188 MiB 的数组量，另有 N50 Authority 历史、三台 Camera 和临时训练张量；首试以约 8–12 GiB 子进程 RAM 作规划量。S4 短窗整卡均值约 3.3–3.7 GiB，以约 4–6 GiB 整卡占用作规划量；进程专属显存及 N50 峰值未知，CPU learner 与渲染卡分别观测。 |
| 磁盘、保存、恢复 | 当前间隔 2，总 schedule 24，预计只在 U2 发布并验证一个 checkpoint，U3 记录优化，未发布 U3 代。按原代码也会在 schedule 最末保存。从已发布 U2 继续时重新采样 U3，计入新物理代。历史 P1-B 两代约 711 MB；S4 R3 Lightweight 整个 attempt 为 57.68 MB / 461 槽，线性换算 768 槽约 96 MB，叠加约 356 MB 单代、M3 行为分段、较大掩码与临时发布，规划 1–2 GiB 磁盘。以上均为报价，实际以目录与监控读数为准。 |

S5-C 应从每槽真实 DVM 和历史 mask 分出多任务、单任务、主动 NO-CLAIM、forced Continue 与 padding；用 raw 提案、Resolver 结果及 Authority bindings 区分共享机会、实际争领与有效 Claim。按 namespace、全局/局部 ID、请求身份和完成收据配对 Claim→Complete，按 K 分列同窗与跨窗时延、正奖励、未结请求。用 owned wall 报每小时有效 Actor 行与 Critic 槽，对照 Journal 已提交数、每次 S10 实际消费数和余下槽；分报每机工作量及 r2 专属任务的剩余数。检查真实 Force/getter、实际扫描帧及 OFF/交付，观察动态占位、首次真实完成进入哪次 reviewed rollout。若观察到多次合法选择但行为含义不清，可在少量相同 OPEN 的合法选项上比较冻结策略概率。现有轻量级行为和收据流足以开展首试，不要求持久化全部观测或 RGB-D 原件。单次随机轨迹、样本量和 loss 变化不能支持“已经学会分配”的结论。[历史 S4-R3 计时与存储](LIFECYCLE_MRTA_S4_C_R3_CARRIER_MOTION_PROFILE_NATIVE_VERIFICATION_REPORT.md) · [B-V 显存观测](LIFECYCLE_MRTA_S4_B_V_NATIVE_COMPUTATION_AND_LIGHTWEIGHT_VERIFICATION_REPORT.md) · [P1-B 资源及检查点](../20261122/LIFECYCLE_MRTA_S3_EXP_P1_B_HEADLESS_MULTI_UPDATE_NATIVE_PILOT_REPORT.md)

**停止点。** S5-B 已实现并有 CPU 集成证据，提交 GPT 独立审阅。新 N50 域的 Native 实际完成率、首个正奖励的时间、Actor/Critic 实际吞吐、真实 Stage 换代以及持续优化收益均待后续授权实验。当前最小 Native 检验是上述一次普通入口首试，按实际完成的槽、扫描和保存边界报告；没有预设全池逐边 Native 验收。
