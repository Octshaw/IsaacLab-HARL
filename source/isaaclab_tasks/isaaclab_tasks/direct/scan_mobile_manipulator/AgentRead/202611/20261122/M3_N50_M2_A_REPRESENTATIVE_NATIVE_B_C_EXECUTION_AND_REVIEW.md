# M2-A B/C · M3/N50 代表性单任务 Native 执行与独立审阅

**NATIVE_EXECUTION_BLOCKED**。2026-11-22，唯一一次 fresh App 已执行。r1/t13 合法领取、完成运输与停车，进入基于实际到站状态的 A2 定位。Physics 4029 拒绝下一条命令，业务完成数为 0。以下为本次运行证据。

## 输入、建场与执行身份

按阶段 A 原命令运行 `run_cr12_native_bounded_training.py`，目标目录 `attempt_01`。HEAD `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`，使用当时工作树。启动前核对 110 项直接输入、32 项资产指纹和 HEAD 均匹配；准备凭据 SHA-256 `64835ec903e1818d98460bd20395c061208bb60d723c7ac9ecc77618cae7392b`，执行 map SHA-256 `21dfc8a3e032f3666167cef3302f31170b01b4a85eb81bedd202493638c53dd8`。Actual 3/50、Capacity 10/300、唯一 Pair r1/t13、`layout_b_training_a2_v1`、原 station、seed、goal 与 PD。H=11,520，960 个 D12。训练更新、checkpoint、重试均为 0。[冻结输入](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/prepared.json) · [子进程实际输入](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/pilot.json)

| 本次实际读回 | 结果 |
|---|---|
| App / 渲染 | Isaac Sim 4.5 环境，headless rendering experience；vulkan=false，D3D12，renderer GPU 0，Camera 扩展 0.2.9。 |
| PhysicsScene | /World/physicsScene；GPU Dynamics=true、override=−1（按 schema）、GPU broadphase、TGS，120 Hz，Asynchronous；实测 dt=0.008333333767950535 s。 |
| 重力、外力、输出 | 米制，Z up，重力沿 −Z，9.8100004196167 m/s²；每迭代外力开启，Fabric=false，suppressReadback=false。 |
| Articulation / Tensor | 三台真实命名空间完成初始化，关节位置/速度迭代 8/2，三实例配置 admission_problems 均为空；共享 NumPy 视图，FrontendNumpy、backend ordinal −1。独立读回 4,029 个共同源边界。 |

后端值取自组装后的场景及原运行时读回，和 M2-A-R1 预期一致。[App 记录](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/native.json) · [场景、源、控制与收尾结果](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/episode_000/result.json) · [M2-A-R1 核对](M3_N50_M2_A_R1_PHYSICS_BACKEND_CONSISTENCY_REVIEW.md)

## Claim、运输与 A2 首错

- 原 nearest 在 Physics 1 提议 `[−1,13,−1]`，经 Resolver/Authority 取得一个 r1/t13 binding，claim token 0、请求 ordinal 0。命名空间 `20261122_m3n50_m2_a_attempt_01_episode_000`，goal/capture 后缀分别为 `_e0_r1_t13_claim0_goal` 和 `_e0_r1_t13_claim0_capture`。r0、r2 请求数均为 0，保留了被动源和几何检查。
- Physics 2 编译首段（journal sequence 463）。AGV 起点约 [−4.72894001, −0.08516048, 0.05300081] m，规划位移 0.2392123 m。903 次 Carrier 提交并返回，随后 120 个无提交停车间隔。Physics 1025 实测基座位置 [−4.9679441452, −0.0752333552, 0.0530003905] m，进入原目标的 A2 定位。
- segment 由实际 base、q、六轴 limits 与冻结 seed 求解，实际 dq 同步保留。一次冻结结果见下表。用保存的 Native 初态离线重建，segment 记录与 journal 中 `m2_arm_started`（seq 171258）完全相等。此重建没有驱动物理状态。[实际初态、矩阵、limits、绑定和逐轴数据](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/m2_a_control_boundary_review.json)

| A2 指标 | R2-A CPU 参考 | 本次 Native |
|---|---:|---:|
| arc_steps | 8,521 | 8,528 |
| pose_steps / Camera 总额度 | 9,241 / 10,081 | 9,248 / 10,088 |
| 到位 / 实际反馈 | 第 8,761 步到位 | 收到第 3,004 次反馈，positioned=false |
| 原 WORLD goal | 同一 SHA-256 | 末次位置误差 1.473123 m、姿态误差 0.598411 rad，stable_count=0 |

首个反馈上已能分辨真实关节状态与理想参考。以 joint_3 为例，Physics 1026 的 actual q=0.0021475193 rad，参考 q=0.0021499000 rad。以下按相同 Physics 边界对齐。参考速度按相邻两步弧段位置差 / 控制 dt 计算。候选为原积分器量化前的值；已成功的候选经 float32 转换与真实 proposal 相等。

| joint_3 | Physics 4028 | Physics 4029 |
|---|---:|---:|
| 返回的 A2 feedback 步 | 3,003 | 3,004 |
| actual q / dq（rad / rad·s⁻¹） | 0.4254375100 / 0.2000018060 | 0.4261195958 / 0.2000019550 |
| 当前参考 q / dq | 0.4117614697 / 0.0377288477 | 0.4120759724 / 0.0377403194 |
| 前一已提交位置目标 | 0.3909215927 | 0.3910204768 |
| 下一候选位置 | 0.3910204852 | 0.3911139951（离线复算，未下发） |
| 候选与 actual 的绝对误差 | 0.0344170248 rad | **0.0350056007 rad** |
| 命令结果 | #3004 两类 setter 和 target readback 后提交 | #3005 在 setter 前拒绝 |

**直接首错**为 `COMMAND_REJECTED / PoseCheckError: Accumulated command error exceeds 0.035 rad`。Physics 4029 的 source seq 725201，反馈 seq 725237；比较使用当步 actual 和原算法的下一候选。原始错误记录在 sequential callback 层，单槽关联标为未直接指定；r1 的实际源、唯一活动 session 与逐轴复算将超限定位到 joint_3。该步 joint_3 的 DLS 修正为 −0.0132647972 rad。最后的真实 setter 对应 #3004，写于 Physics 4028，位置目标 0.3910204768 rad、速度目标 0.0118660927 rad/s；其 proposal/commit 序号为 725057/725076。该步结果支持定位拒绝条件，驱动响应偏差的根因尚未确定。[真实首错](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/native.json) · [边界复算](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/m2_a_control_boundary_review.json)

## Camera、Authority 与奖励

三台 Camera/product 分别初始化为 ready_off；r1 的实际产品为 `/Render/OmniverseKit/HydraTextures/CR12_R1_Capture`。本次达到 positioning-start 和额度冻结；业务 ON、fresh RGBA、采后 OFF、quiet opportunity、有效数据 custody 均为 **NOT_REACHED**。已初始化的 OFF 与完成采集后的 OFF 分别计证。

335 个完整 D12，最后一个结算于 Physics 4022，335 条原账本的 ΔCompleted 均为 0，每槽奖励 −0.0004，合计 −0.1340。另有 7 个业务 interval 进入未结算槽，共 4,027 个；本次 completed_count 保持 0。Authority Complete、完成奖励、exact delivery、Camera/Adapter 退役以及**任务退役后的下一 OPEN**均为 **NOT_REACHED**。账本中序号 335 是普通 transition 的 Authority 收据，无任务完成收据、终局 ACK 或图像交付。[实际账本](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/episode_000/nearest_reward.jsonl) · [封存快照](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/episode_000/probe_result.json)

## 资源关闭与费用

构造 17.450 s，PLAY 3,238.485 s，owned-tree 3,278.36 s（54 min 38 s）。原子进程关闭前 RSS 5,766,066,176 B，进程峰值工作集 5,867,470,848 B。本次运行原生输出逻辑大小 3,602,207,734 B，其中物理 journal 3,535,335,292 B；NTFS 压缩后原生输出约 1.72 GB。GPU 显存峰值未测。错误发生在 23:03:46 上海时间，先于 H、task wall、Camera wall 和 owned-tree 上限。

| 关闭层 | 实测结果 |
|---|---|
| Timeline | stop 调用及返回已记录；外层观察器随后记录 STOPPED。 |
| Camera/source | 主清理资格检查时尚未观察到所需 STOPPED 回调上下文。Camera release 为 NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE，私有 source cleanup 为 NOT_EXECUTED。顶层 source_cleanup=OBSERVED、较晚的 STOPPED 均单独保留。 |
| Physical Stop | STOP_UNCONFIRMED。 |
| App close | 实际调用 1 次。23:04:04.522 进入调用，23:04:05.540 观察到 STOPPED，close 返回为 NOT_OBSERVED。 |
| 进程 / supervisor | 子进程 PID 33764 实际 exit 0，owned job 无残留，forced=false；父启动命令 exit 1。单次 attempt 已消耗。 |

[调用时间线](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/episode_000/entry_trace.jsonl) · [父监督结果](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/owner.json) · [控制台](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/console.txt)

## 独立审阅与收口

按授权运行原 `_cr12_m2_a_representative.py --review`，Reviewer 退出码 0，耗时 611.75 s。它一次流式解码 725,254 行、3,535,335,292 B，整份 journal SHA-256 为 `2ad9e14223c706c706c9729fae93ec72a2c1ae3680ae1d2728f2e49a199713db`。原始前缀完整性、语义和预算包交叉核对通过。五个审阅器均 verified；数值审阅逐台验证 4,029 个源边界，复核 r1 的 1,023 条运输记录以及 3,004 组 proposal、双 setter、双 readback、commit、feedback，r0/r2 各为零组。单份原 journal 内存在一次封存，证据不完整的环节集中在实际收尾确认。[独立审核 JSON](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/m2_a_independent_review.json) · [原始 journal（3.54 GB）](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/attempt_01/episode_000/probe_trace.jsonl)

| 结论层 | 结果 |
|---|---|
| Native 业务 | **NATIVE_EXECUTION_BLOCKED**。r1/t13 的真实执行前缀成立，A2 跟踪触发原命令保护，完成数 0/50。 |
| 审阅 / 封存 | **RAW_PREFIX=PASS，INDEPENDENT_SEMANTICS=PREFIX_ONLY**。业务审阅读得 request_counts=[0,1,0]，335 条 reward，0 条完成、0 条完成后 OPEN、0 个 capture 文件。 |
| 资源关闭 | **部分可确认，PHYSICAL_STOP=STOP_UNCONFIRMED**。Timeline stop 返回、稍后观察到 STOPPED，owned tree 已退出。设备释放及私有 source 收尾未执行，App close 返回未观察到。 |

运行新增 `attempt_01/` 下的原生与监督输出；离线审阅新增该目录内的 `m2_a_independent_review.json` 与 `m2_a_control_boundary_review.json`。文档更新为本报告、阶段 A 报告的结果链接和 AgentRead 两份导航。冻结输入、源码、控制、业务配置和历史数据保留原样；Git 暂存、提交、推送均为 0。

**下一步最小建议**：独立审阅本次 r1/joint_3 的末段反馈，按同一 Physics 索引比较实际 q/dq、前一位置与速度目标、A2 参考以及下一候选，判断误差如何在 4029 首次跨过 0.035 rad。当前证据已定位拒绝条件，尚不能归因到具体驱动力或求解器内部机制。M3/N50 仍缺代表性 Native Complete，以及后续由真实 on-policy 采样产生的 Complete 和有效学习证据。本轮到此收口，等待 GPT 独立审阅。
