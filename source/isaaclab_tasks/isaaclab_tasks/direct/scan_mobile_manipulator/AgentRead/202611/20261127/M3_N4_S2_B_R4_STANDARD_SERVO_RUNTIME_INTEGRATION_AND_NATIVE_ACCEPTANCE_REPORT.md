# S2-B-R4 · 标准关节伺服正式 Runtime 接入与 M3/N4 Native 验收

**指定分配下的正式执行集成通过，实际完成、扫描、精确交付和退役均为 4/4。** 唯一一次 App 从正常初始场景启动。r1 完成 t2 后合法接续 t1，实际完成非零离站、运输、再次定位和第二次扫描。独立消费者单遍审阅 4,444,871 条记录，通过源、控制、几何、业务、奖励和交接核验。Terminal ACK 为 1，HAPPO 更新为 0。资源收尾单列：三台 Camera 的 release、source cleanup、Timeline.stop 返回及 STOPPED 均已观察；`App.close` 返回为 `NOT_OBSERVED`。Native 于北京时间 2026-11-26 运行，报告于 11-27 归档。[独立审阅](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/s2_natural_independent_review.json) · [验收判定](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/acceptance_decision.json) · [原生结果与资源记录](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/acceptance_facts.json)

## 1. 基线、来源与正式入口

修改正式接入代码前，已将工作树实物、相关未跟踪源码、配置、资产、既有扫描证据身份、环境和恢复说明封存为 `isolated_verified`。当时 HEAD 为 `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，保存的 Git 状态含 146 条记录。既有 R3、R3-R1 结果用于说明方案 C 的隔离验证范围，本次四项完成均来自新 App。正式输入为 `s2a_r4_standard_servo_input.json`，历史 A2/C1 可由原 `s2a_assigned_input.json` 选择。[新正式输入](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r4_standard_servo_input.json) · [历史输入](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_assigned_input.json) · [隔离整轨与相机证据](../20261126/M3_N4_S2_B_R3_R1_DYNAMIC_CAMERA_FOLLOW_AND_SECOND_FULL_TRAJECTORY_NATIVE_VALIDATION_REPORT.md)

Isaac Lab 提供 `IdealPDActuator.compute` 与总 effort 限幅，PhysX Tensor API 提供浮基 `get_gravity_compensation_forces`。项目按 R2 的构型惯量样本与二阶响应设计选择显式增益（ω = 12 rad/s，ζ = 1）；总 effort 上限采用 R3 已验证的项目选择。三台机器人均从同一 JSON 读取完整精度，按 joint_1 至 joint_6 顺序生效。展示值为 Kp ≈ [26.08, 240.58, 22.46, 4.08, 15.95, 2.95] Nm/rad，Kd ≈ [4.35, 40.10, 3.74, 0.68, 2.66, 0.49] Nm·s/rad。每拍将 PD 与一份当前重力补偿相加，再按 [100, 300, 120, 60, 30, 30] Nm 裁剪。六个浮基广义力分量不进入关节写入行。[完整精度参数](../../../../../../../../scripts/environments/configs/cr12_standard_joint_servo_v1.json) · [官方 actuator 实现](../../../../../../../../source/isaaclab/isaaclab/actuators/actuator_pd.py) · [R2 参数来源](../20261125/M3_N4_S2_B_R2_STANDARD_CONTROLLER_REUSE_AND_DRIVE_CONFIGURATION_ASSESSMENT_REPORT.md)

三个独立 articulation 原生读回的隐式 stiffness/damping 均为零，maxForce 均为上述六轴上限，速度上限均约 0.2 rad/s。初始化及关键接管位置共记录 17 组参数读回。显式 Kp/Kd 的生效由逐拍 PD 和总请求复算支持。effort getter 验证的是已提交请求，仿真器内部实际驱动力矩未单独观测。共享 Carrier 速度、原 120 Hz、五次时间律、名义关节参考速度约 0.07997139 rad/s、质量、载荷和求解器按原配置执行。[三机初始化原生读回](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/initial_native_readbacks.json) · [六轴映射与提交](../../../../../../../../scripts/environments/_cr12_standard_joint_servo.py)

## 2. 控制权与接入

停止状态下在 session layer 选择六轴 drive 参数。第一个 Physics 源到达后，既有 callback owner 为三个真实机器人建立独立 writer，从实测关节姿态保持。首次 Claim 将该 slot 的 owner 交给专属请求。首次 Carrier 运输、驻稳及等待期间继续提供保持和重力补偿。到站后用实测基座、q/dq、原 Station 和 endpoint seed 建立 ActualStartReference。扫描以及 OFF 后的 D12 等待延续同一位置参考。退役与物理保持分别记账；r0、r2 退役后由合法空闲 owner 保持，r1 从 t2 的最终反馈接管 t1 的非零离站。终态收到最后一拍反馈后关闭全队写入。物理对象仅 r0、r1、r2，策略接口容量仍为 10 × 300。[时钟与全队 dispatch](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [effort owner 和整行写入](../../../../../../../../scripts/environments/_cr12_formal_servo.py) · [各阶段参考与反馈](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py)

每个边界先准备整队候选、检查实测和预测几何，再在同一 owner 内逐机提交。实际命名 DOF 的整行 setter/getter 完全相等；下一拍以新的实际源、effort getter 和前次提交配对。提交后读回错误会保存已发生的写入并封闭 writer。C 路径使用固定关节参考或实测起点轨迹；A2 的 DLS 累计偏置、位置/速度 setter 和 35 mrad 命令间隙仅属于历史输入。运输过程仍走原有的支撑、接触、基座跟随、实际速度和几何检查。[模式选择与冻结](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [CPU 事务回归](../../../../../../../../scripts/environments/test_cr12_standard_joint_servo.py) · [正式接管回归](../../../../../../../../scripts/environments/test_cr12_formal_servo.py)

## 3. 指定分配、预算与运行

原 S2-A 外部 proposal 经 mask、Resolver 和 Authority 成立首轮 r0/t0、r1/t2、r2/t3。t2 退役后的下一次合法 OPEN 允许 r1 领取 t1。启动前用当前 C 参考和原路线规划器复核了首轮 477 个同步采样点及接续 365 个采样点，均通过。参考关键链为 27,108 个业务间隔。CPU 时间线用于估算；实际切换均取自当前 Journal。分进程运行的五组定向 CPU/回放测试共 25 个通过，涵盖轴序、限幅、部分提交、过期 owner、重复边界、k+1、离站、历史模式和业务接口。最初合并收集时旧 CPU 测试的导入守卫拒绝加载 HARL，各模块随后在独立解释器完成。[当前方案参考时序](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/reference_schedule.json) · [测试记录](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/cpu_checks.json)

总墙钟从 11-26 11:17:02 起计 57,600 s，至 11-27 03:17:02。启动时剩余约 56,457 s；本次 owned tree 冻结为 46,800 s，PLAY 为 46,680 s。H=30,000，D12=12，单请求期限 28,800 s，正常 W8=8 s；初始化与 drain 各有 4 拍额度。定位按实测轨迹参考加原 600 拍余量，采集保持 600 拍/60 s，OFF 保持 240 拍/30 s。业务 OFF 完成时按当前 D12 已消费进度计算剩余真实间隔；OFF 后期限为“剩余间隔 × 8 s + 10 s”，D12 实际交付、退役另按原 10 s 检查。关闭预算 60 s。27,110 个 READY 等待记录的最大值为 2.453 s。[启动前冻结身份](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/frozen_before_launch.json) · [启动及累计预算账本](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/app_ledger.json)

运行使用 Windows、Isaac Sim 4.5.0.0、Isaac Lab 0.36.23、PyTorch 2.5.1+cu121、RTX 4060 Ti、Headless、D3D12、GPU Dynamics 和 TGS。正式启动命令如下。

```powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01 --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r4_standard_servo_input.json --surface-horizon 30000 --surface-request-wall-s 28800 --surface-owned-wall-s 46800
```

## 4. 实际执行、扫描与结算

三条首轮路线于 Physics 2 开始，Carrier 目标提交数依次为 10,443、6,494、5,110。驻稳后 r2、r1、r0 分别在 5,232、6,616、10,565 拍开始实际定位，关节弧分别为 6,346、5,812、7,765 拍。r1 在 12,674 拍合法接管 t1；实测离站起点最大 |q| 为 2.06503 rad，离站关节弧为 4,716 拍，在 17,630 拍达到原 WORLD 稳定条件。以获准的实测非零姿态保持，提交 4,975 个 Carrier 目标；22,605 拍从新站位实测姿态开始最后一条 4,260 拍关节弧。首轮运输各机最大 |q−q_ref| 分别为 3.361、3.362、3.360 mrad，峰值实际 |dq| 分别为 0.061088、0.061148、0.061123 rad/s；r1 后续运输为 1.158 mrad 和 0.003042 rad/s。[控制与路线独立复算](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/s2_natural_independent_review.json)

| 机器人/任务 | 首次满足稳定窗口的 Physics 拍 | 采集源拍 / SWH 帧 | 请求代际 | WORLD 点数 | D12 块 / 完成拍 | 原始扫描文件 |
|---|---:|---:|---:|---:|---:|---|
| r2/t3 | 11,818 | 11,821 / 11842 | 0 | 307,200 | 985 / 11822 | [RGB](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_2/task_3/claim_0/launch01_attempt_01_episode_000_e0_r2_t3_claim0_capture/capture.png) · [深度](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_2/task_3/claim_0/launch01_attempt_01_episode_000_e0_r2_t3_claim0_capture/depth.npy) · [WORLD PLY](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_2/task_3/claim_0/launch01_attempt_01_episode_000_e0_r2_t3_claim0_capture/pointcloud_world.ply) · [元数据](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_2/task_3/claim_0/launch01_attempt_01_episode_000_e0_r2_t3_claim0_capture/capture_metadata.json) |
| r1/t2 | 12,668 | 12,671 / 12692 | 0 | 283,169 | 1056 / 12674 | [RGB](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_1/task_2/claim_0/launch01_attempt_01_episode_000_e0_r1_t2_claim0_capture/capture.png) · [深度](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_1/task_2/claim_0/launch01_attempt_01_episode_000_e0_r1_t2_claim0_capture/depth.npy) · [WORLD PLY](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_1/task_2/claim_0/launch01_attempt_01_episode_000_e0_r1_t2_claim0_capture/pointcloud_world.ply) · [元数据](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_1/task_2/claim_0/launch01_attempt_01_episode_000_e0_r1_t2_claim0_capture/capture_metadata.json) |
| r0/t0 | 18,570 | 18,573 / 18594 | 0 | 307,200 | 1548 / 18578 | [RGB](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_0/task_0/claim_0/launch01_attempt_01_episode_000_e0_r0_t0_claim0_capture/capture.png) · [深度](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_0/task_0/claim_0/launch01_attempt_01_episode_000_e0_r0_t0_claim0_capture/depth.npy) · [WORLD PLY](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_0/task_0/claim_0/launch01_attempt_01_episode_000_e0_r0_t0_claim0_capture/pointcloud_world.ply) · [元数据](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_0/task_0/claim_0/launch01_attempt_01_episode_000_e0_r0_t0_claim0_capture/capture_metadata.json) |
| r1/t1 | 27,105 | 27,107 / 27129 | 1 | 262,404 | 2259 / 27110 | [RGB](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_1/task_1/claim_1/launch01_attempt_01_episode_000_e0_r1_t1_claim1_capture/capture.png) · [深度](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_1/task_1/claim_1/launch01_attempt_01_episode_000_e0_r1_t1_claim1_capture/depth.npy) · [WORLD PLY](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_1/task_1/claim_1/launch01_attempt_01_episode_000_e0_r1_t1_claim1_capture/pointcloud_world.ply) · [元数据](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/capture/robot_1/task_1/claim_1/launch01_attempt_01_episode_000_e0_r1_t1_claim1_capture/capture_metadata.json) |

五个稳定窗口均按实际 Scanner WORLD 和实测 dq 复核，要求位置误差 ≤2 mm、角度误差 ≤0.25°、最大 |dq| ≤0.01 rad/s，连续 121 个样本跨约 1 s。四任务首次达稳位置误差按交付顺序约为 0.03547、0.06977、0.05428、0.07929 mm；r1 单独离站窗口为 0.00402 mm。每个扫描使用本机固定外参、640×480 同帧 RGB-D、0.100–0.500 m 有效光轴深度；审核了 request/capture ID、代际、原生同帧 drawable、实际 link_6 与挂载位姿、独立 custody 及正常业务 OFF。四份 PNG、NPY、PLY 均已重开，按实际 view/projection 逐点复算 WORLD，float32 坐标全等。请求代际的证据口径为项目可见窗口归属。[文件哈希、实际帧位姿及奖励复核](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/acceptance_facts.json)

2,259 个 D12 块覆盖 27,108 个业务间隔，实测时钟最终在 Physics 27,110。四个完成块各有一个唯一完成增量及对应接收机器人，每次奖励 0.9996。总结算时间 225.9 s，每块均满足原公式，总奖励 **3.0964**。Authority 的 4 次 Complete、4 份交付回执、4 次 Camera 退役、4 次 adapter 退役一一对应。末次 transition key 为 [0,0,2258]，Authority receipt 2259，消费 token 2258。Terminal ACK 后任务状态为 [4,4,4,4]，ownership 为 [−1,−1,−1,−1]。[原奖励与下一 OPEN 账本](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/nearest_reward.jsonl) · [原生终态](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/native.json)

## 5. 独立审阅与资源关闭

消费者单遍读取 16,508,894,900 字节，Journal SHA-256 为 `300e9455976d85843c570c26b296eaca1134120a9610ca3dfa17232fc55a6437`。从原生 getter 重建 27,110 个公共源边界，逐拍重算实际、预测、名义和实测运动区间几何；实际几何 27,110 次，其余三类各 27,109 次。每台 27,109 次 effort 提交均有同钟读回和下一拍反馈，总计 81,327 次；未配对末笔为 0，部分写入为 0，限幅触发轴数为 0。对原生重力命名六轴与独立模型做逐拍比对，最大绝对差为 0.000147 Nm。审阅还复核了四条路线、五条实测起点参考、物理所有权、交接与 W8、五个达稳窗口、四次业务交付和最终 ACK。结果 `verified=true`、`complete=true`、错误列表为空；复算索引含 258 个字节位置记录。[单遍独立审阅与索引](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/s2_natural_independent_review.json) · [复核用时](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/review_timing.json)

唯一一次 App 于 11-26 11:36 启动，21:20 结束，owned tree 35,045.828 s（9:44:05.828）；工程重启 0。原参数、物理、分配和业务期限均按冻结值执行。独立审阅在 21:20:13 至 23:59:37 完成。启动后完善了离线消费者的全边界复算、偏差统计及索引；实际运行版本的源码、输入、哈希与最终消费者版本均可按第 6 节复原。原始 Journal、历史报告和 Git 索引均保留。[监督回执](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/owner.json) · [实际启动及消费者差异](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/app_ledger.json)

| 收尾事件 | 证据结果 |
|---|---|
| 业务 OFF、设备 release | 四项任务均正常 OFF，三套 Camera 的 release 均返回 |
| Source cleanup | source views release、tensor restore、source on_shutdown 均返回 |
| Timeline.stop、STOPPED | stop 调用返回，STOPPED 事件已观察 |
| App.close | 已进入调用，返回 `NOT_OBSERVED` |
| 进程及监督器 | Native 进程退出码 0，强制回收 false，剩余 PID 为空。监督器将未观察到 close 返回计入退出条件，故监督 CLI 返回 1 |

[关闭时序](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/attempt_01/episode_000/entry_trace.jsonl) · [监督器退出依据](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/app_ledger.json)

运行期的 `monitor.jsonl` 只用于 ETA。非终态完成所有者在 reward 和随后的 next_open 各出现一次，且关闭时尾部采样可能保留上次可见拍。以上完成数只计 Authority/reward 的唯一回执，终拍取 Native 源和 Terminal ACK。全轮含准备、唯一一次 App、2 小时 39 分钟的 CPU 审阅、封存与文档归档，约 12 小时 47 分钟，落在 16 小时总额度内。

## 6. 可恢复版本与适用范围

各包均重开验证了 SHA-256 清单及文件字节，外部安装环境和大型原始 Journal 指向其保留位置。启动前冻结清单与子进程 pilot 完全相同。逐项复验涵盖 145 项直接输入与 32 项资产身份。启动主包包含其中 175 项；另 1 项解析重力辅助源码已在启动前冻结哈希，归档核对时发现主包漏收，按该哈希补存原件。还有 1 项为已校验的外部 Isaac Sim 资产。最终 `runtime_verified` 主包已包含该辅助源码和四套原始扫描。[177 项逐文件复验](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/launch01/archive_verification.json)

| 版本 | 目录与压缩包 | ZIP SHA-256 |
|---|---|---|
| 修改前隔离基线（384 项） | [目录](E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/20261126_111934/isolated_verified) · [ZIP](E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/20261126_111934/isolated_verified.zip) | `517abe0a4c82c065de1a0fe3be9cb004fe876fc0af47497d09dc510a729d40ec` |
| 实际 App 启动主包（392 项） | [目录](E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/20261126_113544/launch01_candidate) · [ZIP](E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/20261126_113544/launch01_candidate.zip) | `23a76cc08137b7de1f8abacff77e22828bc575254c4f52088628a2be9c0ae70f` |
| 启动版本配套重力源码 | [补充 ZIP](E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/20261126_113544/launch01_candidate_support.zip) | `f7ab5c2db55db83b32fd1348e01da9f9062eaf2ffa41916ff33911809ccefb60` |
| 正式验收版（437 项） | [目录](E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/20261127_000017/runtime_verified) · [ZIP](E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/20261127_000017/runtime_verified.zip) | `ea613a6fda8f8c669d9793ced83e094eded7ebbe74343abbc668dccfbe8a845a` |

恢复时先停止运行，依据清单逐文件比较并保留用户已有修改，再按需恢复源码和输入。重新运行需具备匹配的外部资产与 Isaac Sim 环境。推荐将本次新输入作为**该指定分配、同一 M3/N4 场景和固定参数下的正式执行基线**。自由 nearest、策略性能、异构速度和实体硬件属于该证据范围之外。下一项需用户决定的是，是否将本次已验收输入登记为后续 M3/N4 正式对照基线；`App.close` 返回保留为单独的资源证据缺项。[参数与来源](E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/20261127_000017/runtime_verified/PARAMETERS_AND_PROVENANCE.md) · [逐文件恢复与比较](E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/20261127_000017/runtime_verified/RESTORE_AND_COMPARE.md) · [正式版 SHA-256 清单](E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/20261127_000017/runtime_verified/SHA256.json)
