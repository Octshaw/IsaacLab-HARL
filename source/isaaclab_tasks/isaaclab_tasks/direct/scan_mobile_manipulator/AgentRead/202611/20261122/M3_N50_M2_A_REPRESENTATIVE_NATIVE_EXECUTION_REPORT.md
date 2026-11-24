# M2-A · M3/N50 代表性 Native 单任务验证

后续 B/C 已按单次授权完成。Physics 4029 出现 A2 命令拒绝，独立审阅确认有效前缀，业务分类 NATIVE_EXECUTION_BLOCKED。下文阶段 A 状态按准备时点保留。[实际运行与审阅](M3_N50_M2_A_REPRESENTATIVE_NATIVE_B_C_EXECUTION_AND_REVIEW.md)

## 阶段 A · 2026-11-22

**M2-A NATIVE PREPARED — AWAITING USER RUN APPROVAL**。结果分类 **NOT_RUN**。本轮 Native App 0 次。建场、三台 CR12 的真实读回、运输、A2 到位、fresh RGBA、Authority Complete、Reward、交付、退役、下一 OPEN、物理停止和 App 退出均为 **NOT_REACHED**。本报告供启动决策和 GPT 独立审阅。

### 冻结对象与来源

工作树 HEAD 为 `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`，分支 main。本轮用工作树内 M1/R1 输入、R2-A 分派、定位、Camera、Runtime 和数值审阅源码。准备清单保存运行输入 SHA-256、32 条历史资产指纹的本地逐文件核对、PD、光学、全精度矩阵与预算。工作树清单可核对未提交文件，索引为空。[准备清单](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/prepared.json) · [Git、资源与历史时间快照](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/resources_and_history.json) · [R2-A 基线](M3_N50_M1_R2_A_FORMAL_A2_CAMERA_TIMING_INTEGRATION_REPORT.md)

单环境 Actual = 3/50，Capacity = 10/300，初始和退役后记录正式有界表示的 1×10×301 动作域。沿用 Layout-B 三台机器人、原始 50 个有序任务及工作件。独立 map 复制 CPU map 中 r1/t13 的完整行，执行许可集为 [[], [13], []]。外部 nearest 按原合法动作产生 proposal，Resolver / Authority 在原 OPEN 窗口创建 Claim。r0、r2 走合法 NO_CLAIM、真实源检查和相互接触监测。原 solver、mask、reward 与 claim 语义保留。[本轮执行配置](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_m2_a_r1_t13_native_v1.json) · [原三 Pair 配置](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_a2_cpu_integration_v1.json)

| 身份 | 冻结值 |
|---|---|
| Stage 场景源 SHA-256 | `df98551e855e1a364db077c1a8ef18aff6bfbb50adb80a41c94304eda33310f5` |
| taskset SHA-256 | `5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e` |
| 工作件 SHA-256 | `9e779f2cfddbb2e9a60691217d2abb7bb780ecb2f5661c666397c55bf6119dc7` |
| 原 CPU map / 本轮 map SHA-256 | `f99da3ca634c12f2718d9bdcc029328c7ad40d9b7bb7bf92ec524a48d76d01f9` / `21dfc8a3e032f3666167cef3302f31170b01b4a85eb81bedd202493638c53dd8` |
| Pair 与定位 | r1/t13，`layout_b_training_a2_v1`，`REPRESENTATIVE_NATIVE_ONLY` |
| WORLD / AGV link 原点 x,y,z,yaw | `[-4.96794619044,-0.07523257190000002,0.053,0.0]` |
| endpoint seed | `[-2.439795747974616e-15,1.3088878949347253,1.719653312867217,2.2280794238265478e-12,-3.028541207801867,-0.7853981633952305]` |
| seed 来源 | `r1_t13_A2.json#seed`，源记录 SHA-256 `ac93e3c291d716c80cfd3f157e373be848dcbf2df3627cbc3a4d3c44b5c6f299` |
| 原 Scanner WORLD goal SHA-256 | `79a44bdf56b840c3f48eb2273f0ef5a0a177189fe7d0b91341ef307a170845ca` |

Scanner WORLD goal 的四行如下。每个运行时 goal_id、capture_id、claim token、ordinal 将从本次真实绑定取得。

```text
 0  -1   0  -4.06794619044
 1   0   0  -0.2252325719
 0   0   1   1.248229619
 0   0   0   1
```

本地派生 USD 根文件及 base、physics、sensor 三个 sublayer 均与 N21 preflight 对应 SHA 一致。版本化 PD 通过 robot 配置源 SHA 和六轴数值核对。stiffness = [200,4000,2000,200,1000,150]，damping = [20,550,166,12,37,7]，effort = [20,60,30,10,10,5]，velocity_limit = 0.2。Native 初始化从 articulation 读 limits、stiffness、damping 等参数，控制器继承读回的 limits。后续按实际 q/dq、基座、body pose 和 Jacobian 闭环，保存 setter 与读回。Camera 选 `central_camera_obj_nominal_v1`、`rtx_optics_scale100_v1`，RGBA 640×480，水平 FOV 60°，near/far 0.01/10 m，Scanner→Camera 平移 [0,-0.29635580444,0.2455] m。完整 T_SC、各目标矩阵、四份 USD SHA 与 PD 来源均在准备清单中。[PD 选择](../../../../../../../../scripts/environments/configs/cr12_pd_runtime_reference_v1.json) · [原 Native 参数读回](../../../../../../../../scripts/environments/_cr12_mounted_numpy_adapter.py)

### 预算及先到的停止条件

| 消费者 | 本轮合同 |
|---|---|
| Episode / D12 | H=11,520，960 个完整槽，约 96 s 仿真时间。原开发配置仍为 H120，长期 K/schedule 沿用原值。 |
| 运输与道路容量 | CPU 参考 903 + 120 = 1,023；按场景跨度和既有规划策略计算第一段可预检 27,477 次提交，每机器人 38,997，总 116,991。每机器人 request ordinal 容量为 H/12，实际仅一个合法 Pair。 |
| 实际 A2 | 到站采样后用 seed 与实际 limits 解 q1，由 q0/q1 生成弧段步数并加 bridge/settle，得到该请求的 P。Camera 在定位前一次冻结 P 和 P+840。Session 普通最多 P+841，含最宽 D12 尾段 P+852。静态关节域的 P 上界 17,854，单次业务仍受 H 限制。 |
| 预算推导 | CPU arc=8,521、P=9,241、到位=8,761、Camera 总=10,081。1,023+9,241+600+240=11,104，向上取整 D12 为 11,112；按 Session 最宽尾部为 11,116，向上取整为 11,124。本轮余 396 intervals，即 33 个完整槽。 |
| Native 源、Physics 与目标 | H+4=11,524 个源边界，最多 34,572 条机器人源记录；H+8=11,528 总 Physics；每机器人关节命令/反馈上限 11,524，两类 target getter 各 23,048。PLAY outer 上限 25,624。 |
| Camera 独立预算 | 单设备初始化 30 s，三台总共 90 s / 240 outer；在等待 owner 时，原 active-scope 另从初始化起点取 60 s 上界。capture 600 intervals 或 60 s，OFF 240 intervals 或 30 s，completion tail 至多 12 intervals 且最多 10 s。保留真实 fresh、quiet opportunity、custody 及原查询上限。 |
| Wall / supervisor | 单次活动请求 16,200 s，自 Claim 起；该测试专用。PLAY 18,245 s；owned-tree 与累计均 18,975 s（5 h 16 min 15 s），同一父进程单调钟。构造 180 s，Stage 120 s / 120 次更新，close 60 s。原失败收口保留 closing 5 s、owned/cumulative 各 10 s 的预留。 |

原 `fixed_5s_active_scope_v1` 从当前 owner 的候选期限取最小值。5 s 是单次 handoff 等待上限；一次超期即可先停。正常速度下，长时间未达标可能先触发 P、守卫或 H；按整段慢至 1.4 s/interval 估计，H 约需 16,128 s，已接近活动请求上限。Camera 等待、10 s D12 尾部、资源写入、阶段限时均可能更早结束。即使真实 P 大于 CPU P，当前请求也只按真实 segment 初始化一次。触发任何原停止条件时保存可审阅前缀。

| 历史 M3/N50 | 完整 D12 / intervals | 实际 PLAY | 秒/已完成业务 interval | 单份 raw |
|---|---:|---:|---:|---:|
| N18 短窗 | 10 / 120 | 105.188 s | 0.877 | 119.4 MB |
| N19 长窗 | 334 / 4,008 | 3,786.078 s | 0.945 | 4.062 GB |
| N21 tracking | 334 / 4,008 | 4,009.875 s | 1.000 | 4.073 GB |

以上是一次 PLAY 总耗时除以完整业务槽的均值，包含初始化或未成槽的尾部成本。近期两条长窗外推，若重现 CPU 的 9,792 个业务 intervals，PLAY 约 2.57–2.72 h；跑满 H 约 3.02–3.20 h。另计建场、收口与离线数值审阅。Native 到站初态、三台源检查、A2 跟踪、文件写入与 fresh 帧等待会改变耗时。单次 owned-tree 上限用于资源监督。

按历史逻辑字节线性外推，运行到 CPU 完成点约 10 GB，满 H 约 11.7 GB 原始 journal；另有结构化记录、封存快照和一张 RGBA。建议预留约 15–20 GB。仅输出一份高频 journal，以便按源步复算 q/dq、前一已提交目标、当前候选、真实 setter/readback、轨迹、碰撞及首错。新 episode 目录尝试 NTFS 透明压缩，容量估计使用未压缩字节。阶段 A 快照 E: NTFS 可用约 91.7 GiB，RAM 可见 31.7 GiB、可用约 16.4 GiB，RTX 4060 Ti 显存总 8,188 MiB、可用 6,471 MiB，驱动 610.60。Native 与独立审阅的峰值仍待测。CPU physics 仍使用 GPU 渲染三份 Camera/product。[资源证据](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/resources_and_history.json)

### CPU 证据与实际入口

R2-A 定向 7 项通过，覆盖原三 Pair 分派、实际初态扰动、限位与 DLS 拒绝、一次冻结和完整 D12。单 Pair 测试另用真实 nearest 与正式 bridge，逐步复算运动与合成 Camera，从 Claim 到奖励、收据和下一 OPEN。CPU synthetic 的收据 816、ΔCompleted=1、0.9996 只作复算参考。Host CPU 测试验证预算的父子绑定、park 后不再请求下一次 outer update、seal、关闭 generator、进入原 close_reference；App/设备关闭的实际返回仍须阶段 B 观察。[R2-A 7 项](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/r2a_pytest.txt) · [代表性检查](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/representative_final.txt) · [入口检查](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/final_entry_checks.txt)

本轮有 4 项不同的代表性 CPU 检查通过。全链批次 3 项通过（461.79 s），补充及复核批次 3 项通过（3.59 s），其中两项重复。单 Pair 实际结算 816 个 D12、9,792 个业务 intervals；一次 proposal 调用、一个有效 binding、一次完成、一次 receipt、各一次退役、零 terminal ACK 和零逻辑 reset。账本尾行对应同一收据，下一 OPEN 的三个 task13 动作均不可选。复用夹具的外层循环上限字段 `chain.horizon` 为 12,000，执行域自身的 `scenario.horizon` 为 11,520。CPU 跑到 9,792 即停止。[CPU 全链](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/representative_cpu/chain.json) · [实际 CPU 账本](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/representative_cpu/nearest_reward.jsonl)

旧 Camera / N15 Controlled / M2 控制回归为 **48 passed / 1 failed，17 subtests passed**，仍是 `test_reached_holds_skip_only_old_monitor_timeout` 的 AST 计数 1 与期望 2。额外 Host/handoff/关闭组为 **19 passed、5 subtests passed、2 failed**。两条失败属于同一个旧 entry-budget 夹具，构造的旧 preflight 缺 candidate，外层审阅器拒收，随后测试引用未赋值的 source_binding。用 HEAD 中的运行模块复现相同两条失败，保留原断言。本轮自己的代表性 supervisor→environment→child 预算测试通过。[旧回归](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/legacy.txt) · [额外关闭组](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/host_checks.txt) · [HEAD 同例](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/entry_fixture_head.txt)

运行复用 `run_cr12_native_bounded_training.py`、Windows owned job、原 Stage/源创建、NativeTrainingHost 和原物理回调。代表分支仅调用 start_episode。无优化器、采样更新或 checkpoint。单任务由同一 D12 的原 Camera/Adapter 退役返回后停驻，观察下一 OPEN，停止更多物理更新，沿原有限封存与 STOP 路径退出。另保留 H 到期、异常和 supervisor 终止的原始结果。其余 49 项的正常结果为未完成。一次运行不会形成全队终局或学习结论。

准备所需增量为独立 map、显式入口分派、外部 nearest 的有界 OPEN 观察、代表性完成后停驻、证据关联与测试。A2 的只读 seed 表改为不可变元组存储，对外仍返回只读映射，解决 Native/独立 reviewer 的静态场景 deep-copy 错误。新审阅使用原物理与数值 sinks，同步检查 D12、账本和退役，并核对 PNG 字节与解码后像素。运动、实际控制接口、几何/PD、Camera 时限和风险阈值无需额外生产修改。[适配与审阅入口](../../../../../../../../scripts/environments/_cr12_m2_a_representative.py) · [CPU 测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_m2_a_native_preflight.py)

### 待批准命令与阶段 B/C 记录

在项目根目录，使用原 Isaac Sim 4.5.0.0 环境。父进程核对 frozen 指纹和 fresh attempt 路径；子进程请求 headless、D3D12、Camera 扩展、CPU Physics 和原 Kit experience，实际 backend 及 Camera 读回在构造后记录。唯一启动命令如下。

```powershell
& C:/isaacenvs/isaac45_harl/python.exe -B scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/20261122_m3n50_m2_a/attempt_01 --representative-preflight logs/scan_assignment/20261122_m3n50_m2_a/preflight/prepared.json
```

阶段 B/C 读取 `native.json`、`owner.json`、`episode_000/result.json`、原 journal、ledger、capture 和回放输出。退出后以同一解释器运行 `scripts/environments/_cr12_m2_a_representative.py --review logs/scan_assignment/20261122_m3n50_m2_a/attempt_01`。审阅将分别给出业务、证据完整性和资源关闭结论，逐项记录首错及 NOT_REACHED。Physical Stop、Timeline STOPPED、Camera/source cleanup、App close 调用、返回、owned-tree exit 各按其自身证据报告。授权门为用户明确回复 **“执行本次 M2-A 单次 Native 验证”**，最多一个 fresh attempt。

### 2026-11-22 · M2-A-R1 后端术语修订

本文资源估算与启动说明中的两处“CPU Physics”更正为 **GPU Dynamics、GPU broadphase、TGS、120 Hz，配 NumPy CPU Tensor 前端**。原三机器人建场函数显式写入这些场景属性。N21 使用相同的 `--device cpu`，同时读得 GPU Dynamics=true、GPU override=−1、FrontendNumpy / ordinal=−1。本次 Native 有效值仍待获批运行读回。原预算、冻结输入和启动命令继续有效。[后端一致性核对](M3_N50_M2_A_R1_PHYSICS_BACKEND_CONSISTENCY_REVIEW.md)
