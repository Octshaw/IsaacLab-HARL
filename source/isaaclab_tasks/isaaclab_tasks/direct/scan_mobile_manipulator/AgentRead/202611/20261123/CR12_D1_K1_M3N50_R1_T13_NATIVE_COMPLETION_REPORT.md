# CR12-PHYS-R7 · D1+K1 下的 M3/N50 代表性 r1/t13 Native 验证

**r1/t13 未完成。** 在同一 Physics 4849，r1 的 J4 候选与实测位置的距离由 R4 的 35.001855 mrad 降至 23.345639 mrad，成功提交原先被拒绝的 #3825。随后在 Physics 5098，J2 的下一候选与实测角相差 **−35.049976 mrad**，触发原 0.035 rad 保护。有效定位反馈从 R4 的 3824 增至 4073。Scanner 尚未到达 WORLD goal，任务完成增量为 0。运行与独立审阅均于 2026-11-23 结束；11-24 恢复后核对已落盘证据，完成本报告。

| 判定对象 | R7 结果 |
|---|---|
| 实验平台与参数 | Actual M3/N50，Capacity 10/300，`EXPERIMENTAL_D1_K1_CONFIGURATION`，S0/I0 |
| 本轮业务 | `NATIVE_EXECUTION_BLOCKED / PREFIX_ONLY / A2_COMMAND_REJECTED` |
| 定位、采集、业务完成 | POSITIONING_COMPLETE、CAPTURE_COMPLETE、AUTHORITY_COMPLETE 均为 `NOT_REACHED` |
| 资源 | `CLOSEOUT_PARTIAL` |

## 输入、参数来源与一次运行预算

原 M2-A 在 Physics 4029 拒绝 r1/t13 的 #3005。R3-R2 的独立高构型实验支持 D1；R4 将 D1 用于自然运行，使有效定位反馈由 3004 增至 3824，随后 J4 在 Physics 4849 触发原保护。R5 给出 J4 静态保持估算 −7.0647 Nm，R6 受控配对中 K1 的 J4 位置 RMS 下降 33.86%，两组均未达到静态平衡。本轮从实际任务原点自然执行，R6 只提供参数选择依据。[M1-R2-A 控制与 Camera 时间合同](../20261122/M3_N50_M1_R2_A_FORMAL_A2_CAMERA_TIMING_INTEGRATION_REPORT.md) · [原 M2-A](../20261122/M3_N50_M2_A_REPRESENTATIVE_NATIVE_B_C_EXECUTION_AND_REVIEW.md) · [R3-R2](CR12_HIGH_CONFIGURATION_FRESH_B0_D1_NATIVE_PAIR_EXECUTION_REPORT.md) · [R4](CR12_D1_M3N50_R1_T13_REPRESENTATIVE_NATIVE_COMPLETION_REPORT.md) · [R5](CR12_J4_BOUNDED_OFFLINE_ATTRIBUTION_AND_POSE_RECONSTRUCTION_REPORT.md) · [R6](CR12_J4_STIFFNESS_K0_K1_BOUNDED_NATIVE_RESPONSE_REPORT.md)

HEAD 为 `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`。实际使用有未提交工作的磁盘版本，R7 修改前逐项核对了 R4 直接输入，无哈希差异。R4 的 prepared 摘要为 `836d73e848c8f0bf8434227ea48d4b2bb3885fac0fdca35c11d3f7de92da4379`，R7 的为 `8da9e5554066dcb3a7f9b7e611d65a885dce74a19d4e9158a748a8a8de4dee15`。原任务集、50 个视点、工件、站点、唯一执行 Pair、endpoint seed、业务和时间参数均由 R4 原记录继承。Scanner WORLD goal 摘要为 `79a44bdf56b840c3f48eb2273f0ef5a0a177189fe7d0b91341ef307a170845ca`。机器人 r0/r2 继续作为真实 articulation 参与状态与碰撞检查。原实验组保留。[冻结输入](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/preflight/prepared.json) · [启动前工作树及资源快照](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/repro/resource_and_tree.json) · [子进程使用的冻结输入](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/pilot.json)

H=11520，最多 960 个完整 D12，单请求 16200 s，PLAY 18245 s，owned tree 18975 s，原 fixed-5s 活动范围与 Camera、A2 预算沿用。启动前 E 盘可用 84,605,747,200 B，无冲突 Isaac 进程。使用原 NativeTrainingHost、Windows Job 和独立私有 Kit 配置，Headless Isaac Sim 4.5，D3D12，GPU 0。实际 /World/physicsScene 为 GPU Dynamics、GPU broadphase、TGS、Asynchronous、120 Hz、重力 9.81000042 m/s²，Fabric off。实际 Tensor 为 FrontendNumpy，backend ordinal −1。[本次 App](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/native.json) · [场景及设备读回](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/episode_000/result.json)

## 三机实例覆盖、原生读回与限力时序

原场景作者创建共享世界、工件和三台 CR12 USD 引用。原始资产与三机 baseline 场景通过原检查后，R7 在 pre-PLAY hook 使用已解析的 J4 prim，并核对其 namespace、RevoluteJoint 类型及 link_3→link_4 的 body 关系。只对 `/World/CR12_1/joints/joint_4.drive:angular:physics:stiffness` 写一次匿名 session layer opinion。三机 USD 写前为 3.490658522 Nm/degree，写后依次为 3.490658522、5.235987663、3.490658522。r1 最强来源为该 session layer，r0/r2 为匿名 Stage 原层。r1 的 Native admission 使用冻结的实例期望；三机原质量、COM、惯量、限位、阻尼、限力与其他检查继续执行。[R7 配置](../../../../../../../../scripts/environments/configs/cr12_m3n50_r1_t13_r7_d1_k1_v1.json) · [实例覆盖与冻结实现](../../../../../../../../scripts/environments/_cr12_r7_d1_k1.py) · [R6 刚度来源](../../../../../../../../scripts/environments/configs/cr12_j4_stiffness_candidate_r6_v1.json) · [R4 限力来源](../../../../../../../../scripts/environments/configs/cr12_m3n50_r1_t13_r4_drive_v1.json)

| 生命周期边界（轴序 J1…J6） | r0 和 r2 | r1 |
|---|---|---|
| PLAY 后首次原生 Kp（Nm/rad） | [200, 4000, 2000, 200, 1000, 150] | [200, 4000, 2000, **300**, 1000, 150] |
| 三机原生 Kd（Nm·s/rad） | [20, 550, 166, 12, 37, 7] | 同左 |
| 三机 Native maxJointVelocity（rad/s） | 六轴各 0.200000003 | 同左 |
| 初始化及接管写前 maxForce（Nm） | [20, 60, 30, 10, 10, 5] | [20, 60, 30, 10, 10, 5] |
| 接管写后 maxForce（Nm） | [20, 60, 30, 10, 10, 5] | [20, **100**, **48.5**, 10, 10, 5] |

CPU 在真实的三机内存 USD Stage 上比对全部关节属性和质量属性，唯一变化为目标刚度；共享生产 USD 哈希和 Stage 根层字节相同。原 R4 writer 的正常提交、setter 异常、读回不匹配三项测试同时通过。预检中先修正安装版 USD 的 `GetPropertyStack` 需要显式 TimeCode，以及旧 CPU 夹具的进程级 pxr import guard；四项回归全部通过后才冻结和启动。没有第二个 Native attempt。[定向检查](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/repro/cpu_tests.txt) · [真实 Stage 回归](../../../../../../../../source/isaaclab_tasks/test/test_cr12_r7_d1_k1.py)

工作目录 `E:\Project\IsaacLab_HARL`。CPU、冻结、执行及独立审阅入口如下。外层命令在监督器退出后启动 reviewer。

```powershell
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
$group = 'logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13'
& $py -B -X utf8 -m pytest -q -p no:cacheprovider --disable-warnings source/isaaclab_tasks/test/test_cr12_r7_d1_k1.py source/isaaclab_tasks/test/test_cr12_r4_d1_representative.py
& $py -B -X utf8 scripts/environments/_cr12_r7_d1_k1.py
& $py -B -X utf8 scripts/environments/run_cr12_native_bounded_training.py "$group/attempt_01" --representative-preflight "$group/preflight/prepared.json"
& $py -B -X utf8 scripts/environments/_cr12_m2_a_representative.py --review "$group/attempt_01"
& $py -B -X utf8 "$group/repro/reduce_result.py"
```

## Claim、运输与实际驱动切换

Physics 1 的三机参数读回与表中初态一致。唯一外部 nearest 提案的原始编号为 [50, 13, 50]，解码、Resolver 和实际分配为 [−1, 13, −1]。Authority 建立 r1/t13 的合法 Claim，claim_token=0，请求数为 [0,1,0]。r1 提交并返回 903 条 Carrier 目标，完成运输和 120 步停车观测。Physics 1025（8.541667112 s）从实测 q/dq/root 自然接管 A2。到站 AGV 原点为 [−4.967944622, −0.075233497, 0.053000748] m。原 ActualStartReference 重新计算得到 arc=8528、bridge=120、settle=600，定位总额 9248 步、Camera 总额 10088 步。[绑定、到站状态与 Camera 时间合同](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/m2_a_independent_review.json)

接管事件 seq 171259；原 D1 writer 请求 171260，三机写前读回 171264，setter 调用 171265、返回 171266，三机写后匹配 171270。第一条 A2 intent 为 171273，随后提交。上述事务同在 Physics 1025。r1 的原生 articulation 为 `/World/CR12_1/agv`，view `0x236923c2080`，共享 SimulationView `0x236923c2380`；joint_1…joint_6 对应列 0…5，唯一实例索引 0。一次 float32 (1,6) 写入、uint32 (1,) 索引，一次返回。Physics 1026 和 4029 的后续真实读回仍为 B0/D1/B0；5098 没有新的限力 getter。实验只改变了一个刚度属性和获准时刻的 r1 限力，没有写入历史 q/dq。[writer 原始请求、getter 与 setter 序列](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/episode_000/probe_trace.jsonl)

## 两个历史边界的逐步对照

各次原点对齐到相同的 Physics 与实际 sim_time，并核对相同的上一条已提交命令及下一候选编号。下表使用**量化前候选减当前实测角**，单位 mrad。每次的名义关节参考来自各自到站状态生成的弧。

| 历史边界 | 原 M2-A | R4，D1 | R7，D1+K1 |
|---|---:|---:|---:|
| Physics 4029，33.575001751 s，#3005，J3 | −35.005601，拒绝 | −16.655363，提交 | −16.652505，提交 |
| Physics 4849，40.408335441 s，#3825，J4 | 未到达 | −35.001855，拒绝 | −23.345639，提交 |

Physics 4029 的 R7 J3 实测 q/dq 为 0.412643462 rad、0.035977289 rad/s。有效 #3004 的 q/v 为 0.395684928 rad、0.036714077 rad/s，下一提交目标 0.395990968 rad。D1 在原 J3 首错处的改善得以保留。[R4 与原 M2-A 同步对照](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/attempt_01/r4_control_and_delivery.json) · [R7 同步对照](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/r7_control_and_delivery.json)

Physics 4849 的 R7 J4 实测 q/dq 为 +0.000340015 rad、+0.000881244 rad/s，名义角为 −0.000105183 rad。活动 #3824 的 q/v 为 −0.022998188 rad、−0.000894740 rad/s，下一实际提交的位置目标为 −0.023005623 rad。R7 活动命令减名义参考为 **−22.893005 mrad**，R4 为 −34.3185 mrad。R7 的 J4 raw DLS 修正为 −0.448559 mrad，积分增量约 −0.007476 mrad，名义前馈增量约 +0.000040 mrad。新候选与实测位置的间距比 R4 缩小 **11.656216 mrad（33.30%）**。同时刻 R7 实际 q/root 的 J4 静态保持估算为 −7.06357 Nm，与 R4 的 −7.06467 Nm 接近。R7 的 J2 候选间距此时已达 −28.002884 mrad。[R7 六轴参考、反馈、提交与静态负载](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/r7_control_and_delivery.json)

## Physics 5098 的首错与六轴状态

源时钟为 **5098 / 42.483335549 s**，执行阶段 ARM_POSITIONING。最后有效的 #4073 于 Physics 5097 提交，在 5098 收到反馈（seq 922398）。下一条 #4074 在原控制器量化前被拒绝，没有目标 setter 或提交记录。表中候选为根据本轮实际到站弧、上一提交、当前实际样本和原 DLS/积分算法的离线重建值。位置为 rad，速度为 rad/s。

| 轴 | 实测 q | 实测 dq | 有效 q 目标 | 有效 v 目标 | 名义参考 q | 未提交候选 q | 候选−实测（mrad） |
|---|---:|---:|---:|---:|---:|---:|---:|
| J1 | −0.000057125 | −0.004169 | −0.000197500 | +0.000187 | +0.000026290 | −0.000195901 | −0.138776 |
| **J2** | **0.604495883** | **+0.088875** | **0.569234967** | **+0.025721** | **0.600017269** | **0.569445907** | **−35.049976** |
| J3 | 0.788923979 | −0.003385 | 0.765571535 | +0.045218 | 0.788873454 | 0.765948439 | −22.975540 |
| J4 | +0.000036796 | −0.004166 | −0.024496431 | −0.000278 | −0.000095201 | −0.024498687 | −24.535483 |
| J5 | −1.386118889 | −0.084409 | −1.388881803 | −0.079622 | −1.386058856 | −1.389545386 | −3.426497 |
| J6 | −0.359764695 | −0.015915 | −0.359795839 | −0.020735 | −0.359800291 | −0.359968624 | −0.203929 |

J2 的有效命令比名义参考低 30.782302 mrad，实测角比名义参考高 4.478614 mrad。原活动命令减实际角为 −35.260916 mrad。下一条命令加上约 +0.286442 mrad 的前馈和 −0.075502 mrad 的 DLS 积分修正后，仍超过原保护 **0.049976 mrad**。J3 和 J4 在该步均处于原保护内。使用 N27 模型和本轮实测 q/root 复算，J2 保持需求从 Physics 4029 的 −62.138 Nm、4849 的 −93.956 Nm 增至 5098 的 **−102.204 Nm**。末帧静态需求的绝对值比 D1 限力高 2.204 Nm。实际电机输出力矩及是否发生饱和为 UNKNOWN。R6 所见人工初态下的 1.03 rad 漂移不参与本次首错判定。[六轴重建、修正分量和末帧实际 WORLD 变换](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/r7_control_and_delivery.json) · [复算实现](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/repro/reduce_result.py)

## Scanner、Camera 与任务账本

末帧 Scanner WORLD 平移为 [−3.898566, −0.225305, 2.308587] m，目标为 [−4.067946, −0.225233, 1.248230] m。距**最终目标** 1.073801 m / 0.425646 rad，距**当步参考** 0.005788 m / 0.004478 rad。stable_count=0，尚在关节弧段。三台 Camera 已初始化，r1 没有进入 Camera ON、fresh RGBA、采后 OFF 或图像交付，captures=[]。Authority Complete、相机与适配器退役均为 0。r1 的 Claim 仍绑定 t13，完成后下一 OPEN 没有发布。

5096 个业务间隔结算了 **424 个完整 D12**，最后一槽 Physics 5078→5090，末尾 8 步未结算。全部 ΔCompleted=0，每槽 team reward −0.0004，总和 **−0.1696**，末槽 terminated=false、truncated=false。有效定位反馈为原 M2-A 3004 → R4 3824 → R7 **4073**。只执行一个代表性 Pair，没有第二个任务、训练更新或 checkpoint。[逐槽 reward 账本](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/episode_000/nearest_reward.jsonl) · [Camera、Authority 和下一 OPEN 审阅](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/m2_a_independent_review.json)

## 独立审阅、物理成本与关闭

原 M2-A/R4 流式 reviewer 对 R7 Journal **单遍解码 922,415 行、4,495,462,538 B，用时 784.437 s**。SHA-256 为 `1d9ed72b278932d6bff425c151fb0c9a7119dddc531c5f2c64394c7500ecc964`。五个审阅器均 verified，errors=[]，预算绑定一致。额外的 R7 核对确认了 USD 实例、三台实际参数与 R4 writer 事务；r1 的 4073 组 proposal、两类 setter 返回、两类目标读回、commit 和 feedback 计数一致，r0/r2 的 A2 计数均为 0。完整性 PASS、独立语义 PREFIX_ONLY，representative_business_reviewed=false。运行后复核冻结的 124 项直接输入、32 项资产均匹配，pilot 内容与 prepared 一致。[单遍审阅](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/m2_a_independent_review.json) · [紧凑数值摘要](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/r7_control_and_delivery.json)

| 实际资源与关闭项 | 本轮结果 |
|---|---|
| Headless Native App / 重试 | 1 / 0 |
| Physics | 5098；初始化 2、有效观测 5096、drain 0、pending 0 |
| 构造 / PLAY / owned-job wall | 15.142 s / 4363.187 s（72 分 43 秒）/ 4404.906 s（73 分 25 秒） |
| Timeline stop / STOPPED | 请求和返回均有记录。STOPPED 于单调时钟 451468.703 s 才被观测 |
| Camera device release / private source exit cleanup | 主清理检查时尚未收到 STOPPED，两项均未执行；随后源 STOPPED 回调得到观测 |
| App.close / 关闭后物理时钟 | 于 451467.593 s 开始；返回未观测；关闭后时钟 UNKNOWN |
| owned job | 子进程退出码 0，强制终止 0，remaining=[]；代表性监督入口返回 1 |

关闭分类为 **CLOSEOUT_PARTIAL / PHYSICAL_STOP=STOP_UNCONFIRMED**。最终 result 写入返回已观测。运行与独立审阅都在额度中断前结束，恢复后仅使用既有证据。生产 USD/URDF、正式 PD、原 D1、原任务与控制保护均无本轮修改，Git 写操作为 0。[关闭时序](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/episode_000/entry_trace.jsonl) · [owned-job 结果](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/owner.json)

**下一步最小建议**：由 GPT 和用户先复核 Physics 5097→5098 的 J2 反馈、上一提交、未提交候选及静态保持需求，共同决定是否值得设计统一负载补偿。现有证据支持 K1 在原 J4 边界的改善；r1/t13 的业务闭环仍未建立。本轮到此停止。
