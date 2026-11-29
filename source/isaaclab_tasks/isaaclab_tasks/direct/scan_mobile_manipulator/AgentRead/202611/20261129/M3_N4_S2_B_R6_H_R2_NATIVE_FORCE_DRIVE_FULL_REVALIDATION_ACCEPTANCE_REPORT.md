# S2-B-R6-H-R2 · 原生 Force Drive 完整 M3/N4 复验

**完整 M3/N4 Native 复验通过，S2 执行层收口。** 三机首运已解除原 H 阻断。4/4 实际完成、扫描、OFF、精确交付与双退役，Terminal ACK=1。业务 makespan 从 R4 的 225.9 s 缩至 **53.6 s**，团队奖励 **3.7856**。结论合并首遍全量审阅已通过的证据与同一 Journal 上修复后的数值审阅。

## 实跑身份与真实后端

2026-11-29，正常三机四任务场景，容量 10/300，H=12000、D12=12。首轮 proposal [0,2,3]，r1 后续接 t1。外部指定，on_policy=false，HAPPO 更新 0。使用 `C:/isaacenvs/isaac45_harl/python.exe` 和正式父子入口，启动前核对了 157 项直接输入、32 项资产、全新输出位置及磁盘空间。父进程 pilot、子进程 preflight 与新清单一致，SHA-256 为 `cb90791db330c7d3fac534dee1b4a1cf23441147939bcb548bf6276ecbf9a76a`。保留 soft_resource_wall、正常 W8 和独立关闭预算。Native App **1**，Native 工程复测 **0**。[实际 argv、工作目录与磁盘](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/launch_record.json) · [子进程实读环境与 Kit 参数](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/child_environment.json) · [原始冻结清单](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r1_carrier_startup_budget/formal_candidate.json)

首笔提交前 18/18 个命名轴均实读 Force 类型 1。每台六轴 Kp 为 [200,4000,2000,300,1000,150] Nm/rad，Kd 为 [20,550,166,12,37,7] Nm·s/rad，maxForce 为 [100,300,120,60,30,30] Nm，轴速帽 1.92 rad/s。初始位置与速度目标均为零，随后按实际 q 建立持姿。三台 AGV 及 Carrier 的 disableGravity 均为 0，18 个 link_1…link_6 为 1，Scanner 合并进 link_6。全局重力 [0,0,−9.81000042] m/s²。质量、质心、惯量、轴序均由 mounted admission 及实际 getter 核对。共同 Physics 为 120 Hz，GPU Dynamics/TGS，保留原 solver、挂载与几何配置。原生双目标由单一 owner 提交；外部 actuation effort 读回为零。实际隐式驱动力矩、饱和与真实能耗仍为 UNKNOWN。

## 三机首运的实测预算

三机均在 Physics 2、约 0.016666668 仿真秒准入。源 446/447/448 的相邻实际间隔均为 0.008333333768 s。按各自 WORLD link-origin 计算 u0 和 v，三机两种参考点的 u0 均为零。下表边界项含义为 ‖u0−v‖/h；总量为 max(边界项,Aq)+0.00119999994，单位均为 m/s²。原角向联合预算单独列出，单位 rad/s²。

| 任务 / 源 | AGV 实测 v，mm/s | AGV 边界项 | 整路 Aq | Carrier / AGV 线性总量 | 相对 0.1 余量 | Carrier / AGV 角向总量 |
|---|---|---:|---:|---:|---:|---:|
| r0/t0 · 446 | [0.007331, 0.004685, −0.013412] | 0.00191840 | 0.08754844 | 0.08874844 / 0.08874844 | +0.01125156 | 0.03770120 / 0.03873881 |
| r1/t2 · 447 | [−0.055886, 0.028584, −0.139886] | 0.01839892 | 0.08754100 | 0.08874100 / 0.08874100 | +0.01125900 | 0.03304664 / 0.06971120 |
| r2/t3 · 448 | [0.021080, −0.027143, −0.087145] | 0.01124121 | 0.08754126 | 0.08874126 / 0.08874126 | +0.01125874 | 0.03604177 / 0.05219623 |

Carrier 线速度向量及边界项均为零。三机分别用本次源编译出目标包，SHA-256 前缀为 `9af76764aa90`、`6769cd8f5a13`、`26eb65b1914d`。首笔 setter 发出 P0，全部返回，第 3 个源收到对应反馈。r1/t2 的旧联合公式在原 H 得到 0.10713991983，此次实测修正口径为 0.08874100030。保留两个版本各自的历史结论。准入衡量输入能力，AGV 初始残余的动力学成因仍未知。[逐机原始回执、独立计算及首包反馈](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/acceptance_facts.json)

## 扫描、奖励与终态

扫描原件逐份重开。RGBA 和深度为 640×480 同帧，使用实际 drawable 的 view/projection、像素中心和 0.1–0.5 m 有效深度重建 WORLD 点云。四份 PLY 的 float32 顶点、点数、capture_id、任务与 Authority 回执一致。完成顺序为 t3、t2、t0、t1。下列 Physics 编号包含初态的 2 拍；结算秒数从业务原点计。

| 实际扫描 | 采集 Physics | WORLD 点数 | 交付结算 Physics | 业务完成时间 |
|---|---:|---:|---:|---:|
| r2/t3 | 2871 | 307200 | 2882 | 24.0 s |
| r1/t2 | 3102 | 283058 | 3110 | 25.9 s |
| r0/t0 | 3779 | 307200 | 3782 | 31.5 s |
| r1/t1 | 6426 | 262407 | 6434 | 53.6 s |

三机共 4 次 Claim、4 次 Authority Complete、4 次正常 OFF、4 次精确交付、Camera 及 adapter 各退役 4 次。末次 Authority 回执 536，四个任务状态均为 4，ownership 均为 −1，terminated=true、truncated=false。团队奖励逐个结算 D12 核对，4−0.004×53.6=**3.7856**。Terminal ACK=1。四份原件共 1,159,865 个 WORLD 点。[点云独立重建、帧与回执及文件哈希](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/reopened_scans.json) · [原始业务账本](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r1_carrier_startup_budget/launch01/attempt_01/episode_000/nearest_reward.jsonl)

## 运输、定位及末笔反馈

| 任务 | 实际首笔源→停车末源 | 运动间隔 / 提交数 | 实际源间运输 s | R4 同口径 s |
|---|---|---:|---:|---:|
| r0/t0 | 2→2843 | 2838 / 2841 | 23.6750 | 87.0250 |
| r1/t2 | 2→2243 | 2238 / 2241 | 18.6750 | 54.1167 |
| r2/t3 | 2→1990 | 1985 / 1988 | 16.5667 | 42.5833 |
| r1/t1 | 3797→5758 | 1958 / 1961 | 16.3417 | 41.4583 |

运输源间时长包含首笔身份包及两个末端重复包。三段首运另按合同观测 120 拍，后续 r1/t1 由同源离站持姿接入并在真实停车末源建立 ARM 参考。

| 定位段 | 实际入口→达稳 Physics | 弧 / 桥接 / 桥后达稳拍 | 本次 / R4 总时长 s | 运动参考峰差 mm / ° | 达稳误差 mm / ° | 达稳最大关节速度 rad/s |
|---|---|---:|---:|---:|---:|---:|
| r2/t3 ARM | 2110→2868 | 518 / 120 / 120 | 6.3167 / 54.8833 | 10.032 / 0.654 | 0.612 / 0.0372 | 0.000145 |
| r1/t2 ARM | 2363→3099 | 496 / 120 / 120 | 6.1333 / 50.4333 | 6.982 / 0.408 | 0.394 / 0.0211 | 0.001339 |
| r0/t0 ARM | 2963→3776 | 573 / 120 / 120 | 6.7750 / 66.7083 | 10.725 / 0.680 | 0.459 / 0.0280 | 0.000377 |
| r1/t1 DEPARTURE | 3110→3797 | 447 / 120 / 120 | 5.7250 / 41.3000 | 6.202 / 0.376 | 0.001 / 0.0001 | 0.000166 |
| r1/t1 ARM | 5758→6423 | 425 / 120 / 120 | 5.5417 / 37.5000 | 8.581 / 0.541 | 0.210 / 0.0111 | 0.001871 |

达稳以 121 个连续合格实测样本、约 1 s 的跨度判定；运动参考峰差按各定位段实际 Scanner WORLD 与同拍参考复算。原 R6-F 的 5.541667 s 是独立局部记录。

| 机器人 | 关节参考 / 实际峰速 °/s | Carrier 已提交参考 / 实测峰速 m/s | AGV 实测相邻源线加速度峰值 m/s² | 关节双目标提交 / 下一拍反馈 |
|---|---:|---:|---:|---:|
| r0 | 62.079 / 62.320 | 0.307061 / 0.307061 | 0.065391 | 6433 / 6433 |
| r1 | 53.673 / 53.615 | 0.242093 / 0.242093 | 0.074882 | 6433 / 6433 |
| r2 | 56.121 / 56.278 | 0.214719 / 0.214719 | 0.077561 | 6433 / 6433 |

机械臂参考上限 100°/s，参考加速度 0.7 rad/s²，实速保护 2.00 rad/s；Carrier 参考上限 3 m/s，参考加速度 0.04 m/s²。三机单一 owner、提交后读回、下一拍实测和末笔反馈已封口；部分提交为零。实际/相邻、名义及一步预测几何保留法兰与 Scanner 外壳对静态工件的形状检查。禁止接触阈值 0.1 N，实测峰值 0.0 N；原模型预算事件三机均为 0。上述净空证据只覆盖被检查的离散构型。

| 任务 | Camera ON→采集→业务 OFF→精确交付 Physics | ON→OFF / OFF→交付 s |
|---|---|---:|
| r2/t3 | 2868→2871→2871→2882 | 0.0250 / 0.0917 |
| r1/t2 | 3099→3102→3102→3110 | 0.0250 / 0.0667 |
| r0/t0 | 3776→3779→3779→3782 | 0.0250 / 0.0250 |
| r1/t1 | 6423→6426→6426→6434 | 0.0250 / 0.0667 |

## 与 R4 的同口径对比

| 口径 | R4 已验收低速方案 | R2 |
|---|---:|---:|
| 完成 / ACK | 4/4 / 1 | 4/4 / 1 |
| 业务 makespan | 225.9 s | 53.6 s |
| 业务 Physics / D12 | 27108 / 2259 | 6432 / 536 |
| 包含初态的 Physics | 27110 | 6434 |
| 团队奖励 | 3.0964 | 3.7856 |
| Native owned 墙钟 | 35045.828 s | 7664.703 s |
| 独立审阅墙钟 | 9563.953 s | 3080.109 s（含消费者修复后的数值回放） |

业务 makespan 缩短 **172.3 s（76.27%）**，同任务耗时比 **4.21 倍**。业务源 2→6434，实际时钟跨度约 53.600003 s；53.6 s 为 D12 结算口径。驱动、重力处理、增益、时间律及执行合同均有差异，结果衡量整套执行方案。奖励增加 0.6892，来自相同完成数下的时间项。

## 独立审阅与工程处置

Journal 共 1,012,661 行、3,698,159,399 字节，SHA-256 为 `93b7cbf8ea1b758d6925f172bd2fd32acaee69cd5ff7e9b902faec96fde98bb7`。完整顺序审阅的原始完整性、物理 owner、Native 来源、业务、交接和扫描交付检查均通过。原数值消费者在序号 460148 报阶段名不符：r2/t3 的源 2871 已以 HOLD_CAPTURE 提交，随后同一源的 scope 记录请求 OFF 和完成保持，2872 反馈处于 COMPLETION_BLOCK_HOLD。commit 和下一拍实际反馈对应同一命令，传感器与 Authority 回执支持这次转换。

离线修复验证每一步 scope 的合法前驱、时钟、机器人、任务、session command_id；继续核对实际状态、owner、双目标 getter 和 Scanner 保持。以真实错误窗口重放通过，缺失或篡改的六个反例均拒绝。仅重放受影响的正式 Native/数值消费者，重算到末源。两次读取的字节身份一致，首遍错误证据未覆盖。首遍完整顺序审阅用时 **795.765 s**，定向消费者回放 **2284.344 s**，合计 **3080.109 s**；Native 与审阅合计 **10744.812 s**。从正式启动记录到交付报告核对共 11054.279 s（北京时间 10:42:21 至 13:46:35，含工程诊断、CPU 核对与整理）。[累计墙钟](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/wall_clock.json)。最终 RAW_PREFIX=PASS、INDEPENDENT_SEMANTICS=PASS。首次审阅文件保留其当时的 INCOMPLETE 判定。[首遍正式审阅](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r1_carrier_startup_budget/launch01/attempt_01/s2_natural_independent_review.json) · [正式数值消费者修复后结果](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/numeric_replay.json) · [联合验收事实](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/acceptance_facts.json)

r1/t2 的 Camera/adapter 在 3110 同源完成退役。后续合法 OPEN 领取 t1，离站从实测 q=[−0.003450,1.271036,1.181590,−0.036642,−1.827376,−2.065040] rad 开始。3797 达到原窗口且运输包络合格，同一源接续运输。5758 实际停车后接入 t1 ARM。全队实际几何 6434 次，相邻实测、名义及一步预测各 6433 次，均完成对应复算。

## 资源关闭

北京时间 12:50:04.198835 调用 Timeline.stop，12:50:04.199335 返回，12:50:06.057087 观测 STOPPED。三个 Camera release 均返回 complete，source cleanup 已观察，private source cleanup 返回，已释放订阅、source views 与 tensor API。当前立即退出模式按原合同跳过 Fabric 恢复。12:50:10.088656 记录进入 App.close 调用，其 Python 返回未观察到。该观察取自 entry trace；磁盘上的较早 result 快照仍显示 app_close_started=false。子进程 PID 41668、退出码 0，父监督器退出码 0，无强杀，owned tree 已清空、无残留 PID。正式审阅层的 PHYSICAL_STOP 保留其 STOP_UNCONFIRMED 标签；Timeline 的 STOPPED 有单独的实测回执。[关闭顺序](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r1_carrier_startup_budget/launch01/attempt_01/episode_000/entry_trace.jsonl) · [资源资格与释放](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r1_carrier_startup_budget/launch01/attempt_01/episode_000/result.json) · [owned 回执](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r1_carrier_startup_budget/launch01/attempt_01/owner.json)

## 证据与登记

| 交付 | 位置及用途 |
|---|---|
| 原始业务与物理证据 | [实际 Native 目录](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r1_carrier_startup_budget/launch01/attempt_01)。保留 Journal、RGB-D/PLY、冻结输入、监督回执及首次审阅原件。 |
| 修复后审阅及人工恢复 | [收口与 Git 清单](S2_EXECUTION_LAYER_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md)、[源码身份差异](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/post_review_source_delta.json)、[业务阶段结果](../../../../../../../../logs/scan_assignment/s2_b_r6_h_r2_native_revalidation/acceptance_facts.json)。 |
