# CR12-PHYS-R3-R2 · 高构型 B0/D1 全新 Native 配对实验

2026-11-23，Asia/Shanghai。**PAIR_COMPARISON_VALID AND RESPONSE_IMPROVED**，限定于本次单 CR12、r1/task29 高构型窗口。两臂在 PLAY 中均完成一次真实 PhysX 限力 get/set/get。在同目标的 66 个反馈内，D1 将 J3 最大位置超前从 35.502 降至 17.103 mrad，位置 RMS 下降 31.0%，J2 速度误差 RMS 下降 75.5%，J2 位置 RMS 略升 1.1%。D1 随后完成全部 120 步撤速和 240 步保持，B0 在第 67 个撤速候选处触发原保护。此次支持继续独立验证 D1；其身份仍为 EXPERIMENTAL_DRIVE_HYPOTHESIS。

## 实验身份与 B0 → D1 决策

两臂使用独立的 fresh Isaac Sim App 和 attempt_01，同属本地实验组 `logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/`。工作树为 main，HEAD `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`。执行前按已批准命令验证 B0 原始冻结 SHA-256，监督器核对磁盘上的 297 项直接输入、22 项安装源、30 项资产以及 CPU 入口证据；当时 E 盘约 86.1 GiB 可用，未发现冲突 Isaac 进程。writer SHA-256 为 `829136c9ba838eddef8331008ac6d6f71218b63362b1ccdf5fb6b70dd30318d2`。两臂共用同一 Probe、scoped writer、控制器、场景、限位和监督器。[冻结准备报告](CR12_HIGH_CONFIGURATION_FRESH_B0_D1_NATIVE_PAIR_PREPARATION_REPORT.md) · [R3-R1 writer 审阅](CR12_HIGH_CONFIGURATION_DRIVE_WRITE_INTERFACE_CPU_REPAIR_REPORT.md)

| SHA-256 | B0 | D1 |
|---|---|---|
| 独立冻结输入 | `0c45404430967695defb0922c4afbe9a86e15029a1af15bccd8d57219dc39e51` | `2d90cdb820d8f03815b0186e9b8581683482c60a7f825b8f6bb3f10134693c2a` |
| attempt 内最终 preflight | `cc240d8d02344236fd697993e4b9583aea577a202919546ceb15672161f69d44` | `f6653022dcb6ce892e63982754c5cd305d45430baacfa04f86fb3cc40043c8ce` |
| 各自私有 Kit 配置 | `8bfc571cb3a4501897f2b2bf9f4a40e53862d5eadca77326c91bd32013f70468` | 同一字节摘要，各自路径独立 |

B0 自然初始化，完成 903 次 Carrier 提交及 120 步无提交停车观察，Physics 1025 由实际姿态接管，1026–3950 完成 2925 个定位反馈。切换的 source 序号 109920，switch 109931。命令 #2925 于 Physics 3949、32.908335050 s 提交；在 3950、32.916668383 s，当前 active position/velocity getter 与该提交和独立重放一致，generation=2925。真实事务依次记录 WRITE_REQUESTED（109932）、写前 getter（109933）、底层 setter 调用后返回（109934）、POST_WRITE_READBACK_MATCHED（109935）。B0 写回原值；setter 实调 1 次、返回 1 次，其返回值为 None，事务内两次 getter 分别记录写前和写后六轴值。

B0 的独立 reviewer 验证 2991 次 arm commit，verified=true、complete=false、errors=[]。首错发生在有效锚形成之后。按已批准协议，B0 有效前缀及目标锚足以继续 D1。锚文件 SHA-256 为 `387b03f94e58b9ca5d98596cee6ce33058ede70f75a039dcc35f753fb25b20b1`，含 clock、source、generation、readback 序号、有效 q/v，并绑定该组 command、最终 preflight、result、supervisor_result、主 Journal、独立数值重放及 arm_review 共七个来源的哈希。D1 正式生成器重算该证明后才冻结自己的输入，监督器 staging 成功。目标锚用于生成共同名义目标，各自实际 q/dq 仍来自本次 App 的自然执行。[B0 原生锚](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/B0/repro/native_anchor.json) · [B0 审阅](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/B0/repro/arm_review.json) · [D1 冻结输入](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/D1/repro/preflight_input.json)

B0 在 Physics 4016（33.466668412 s）完成第 66 个撤速反馈。原控制器准备第 67 个候选时触发 `COMMAND_REJECTED / PoseCheckError / Accumulated command error exceeds 0.035 rad`。从当前合法锚离线重建 J3 候选 0.454947621 rad，actual 为 0.490307033 rad，candidate−actual 为 −0.035359412 rad；候选没有提交。保持反馈 0，保持误差未观测。Physics 4017 为 drain。

## 实际参数切换与自然前缀的可比性

| 实测项 | B0 | D1 |
|---|---|---|
| 切换 Physics / sim_time / generation | 3950 / 32.916668383 s / 2925 | 3950 / 32.916668383 s / 2925 |
| 写前六轴 maxForce（Nm） | [20,60,30,10,10,5] | [20,60,30,10,10,5] |
| 请求与实际写后读回（Nm） | [20,60,30,10,10,5] | [20,100,48.5,10,10,5] |
| 六轴顺序与实例 | joint_1…joint_6 → [0,1,2,3,4,5]，实例 [0] | 同顺序、同实例索引 |
| 原生 view 身份 | /World/CR12/agv，进程内 ID `0x1fc9d66e6b0` | /World/CR12/agv，进程内 ID `0x282da81e710` |
| 事务内 getter / setter / setter return | 2 / 1 / 1，返回 None | 2 / 1 / 1，返回 None |
| 事务终态 | POST_WRITE_READBACK_MATCHED | POST_WRITE_READBACK_MATCHED |

两个独立 App 均在 Physics 1 取得初始实际 q/dq/root，完整重放的 Physics 1–3950 共 3950 个公共边界，其 q、dq、root 全矩阵、active q/v 的最大绝对差均为 0。两次均自然运输 903 次、停车观察 120 步，在 1025 接管，在 3950 完成 2925 个定位反馈。两次进程的控制器采用同一冻结版本和实际状态接管逻辑。切换前上一 commit 的时刻、命令 #2925、generation、有效目标六轴数组与本次 B0 锚逐值一致。原生关节状态写入计数均为 0。共同标称目标按原 120 步 cosine、float64 积分、float32 位置差分速度生成。

两次切换 root 平移均为 (−4.853124619, −0.062002584, 0.053000748) m，完整旋转见每组 arm_review。下表是两次相同的切换反馈和有效目标。

| 轴 | actual q（rad） | active q（rad） | actual dq（rad/s） | active v（rad/s） |
|---|---:|---:|---:|---:|
| J1 | −0.000000112 | −0.000908187 | −0.003420745 | +0.000107896 |
| J2 | +0.238460138 | +0.221108079 | +0.025000948 | +0.021364689 |
| J3 | +0.453279257 | +0.436860830 | +0.048822008 | +0.041753054 |
| J4 | +0.000745931 | −0.021552904 | −0.002457889 | −0.001914874 |
| J5 | −0.686552823 | −0.689108431 | −0.070178606 | −0.065553188 |
| J6 | −0.180242211 | −0.180188641 | −0.013565868 | −0.017169714 |

D1 实际 scene 与 B0 一致，重力 9.810000420 m/s²，GPU Dynamics、GPU broadphase、TGS、120 Hz、Asynchronous、Fabric off。两次 Native 参数 admission 的七体与六轴读数逐值相同，总质量 82.860366344 kg。保留原扫描仪 S0（约 2.422758 kg，设计质量）、I0、安装、支撑和碰撞。生产参考及实际 getter 的 Kp 为 [200,4000,2000,200,1000,150]，Kd 为 [20,550,166,12,37,7]，六轴 Native maxJointVelocity 均为约 0.200000003 rad/s。两次使用相同的先前提交与实际独立关节反馈，post-write 读回证明运行时驱动上限可设置。实验未测量实际输出力矩、饱和占空比、热降额或厂家连续能力。

D1 的 Journal 同样在 109932–109935 依次记录请求、写前 getter、setter 调用并正常返回、写后 getter 匹配。独立数值重放 verified=true、complete=true、errors=[]，共 3285 个 arm commit，首错为空。B0/D1 的公共响应为 Physics **3951–4016**，sim_time **32.925001717–33.466668412 s**。每组均实际提交并反馈同一序列的前 66 个目标，逐轴位置和速度目标之差均为 0。仅在此范围内做双侧误差比较。[D1 审阅](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/D1/repro/arm_review.json) · [共同窗口与单侧统计](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/repro/comparison.json)

## 共同输入窗口的六轴响应

误差符号为 actual−active；active 是前一成功提交并由 getter 核对的目标。每格按 B0 / D1 排列。位置列单位为 mrad，速度列单位为 mrad/s。最大正向超前取 max(0, max(actual−active))，RMS 在各自相同的有效样本上计算。FD 使用相邻实际 q 与实际 sim_time 的差分。

| 轴 | 最大正向超前 | 最大绝对位置误差 | 位置 RMS | dq−active v 的 RMS | 最大绝对 FD−dq |
|---|---:|---:|---:|---:|---:|
| J1 | 0.905 / 1.035 | 0.905 / 1.035 | 0.743 / 0.953 | 11.435 / 2.548 | 15.481 / 2.846 |
| J2 | 18.240 / 18.246 | 18.240 / 18.246 | 17.626 / 17.822 | 25.158 / 6.155 | 37.694 / 4.798 |
| J3 | 35.502 / 17.103 | 35.502 / 17.103 | 24.327 / 16.775 | 135.825 / 0.396 | 132.780 / 2.332 |
| J4 | 23.901 / 23.539 | 23.901 / 23.539 | 22.879 / 22.996 | 60.283 / 4.041 | 87.773 / 2.810 |
| J5 | 2.682 / 2.666 | 2.682 / 2.666 | 2.532 / 2.624 | 74.784 / 0.562 | 98.948 / 0.814 |
| J6 | 0.057 / 0.000 | 0.391 / 0.178 | 0.184 / 0.135 | 23.640 / 1.917 | 35.240 / 2.290 |

共同窗口末端的实际位置、目标和速度如下。位置单位 rad，速度单位 rad/s。

| 臂／轴 | actual q | active q | actual dq | active v | FD |
|---|---:|---:|---:|---:|---:|
| B0 / J2 | +0.2485302 | +0.2302901 | -0.0263341 | +0.0090104 | +0.0113600 |
| B0 / J3 | +0.4903070 | +0.4548053 | +0.1985478 | +0.0176096 | +0.0657678 |
| D1 / J2 | +0.2485362 | +0.2302901 | +0.0145409 | +0.0090104 | +0.0101405 |
| D1 / J3 | +0.4719086 | +0.4548053 | +0.0168208 | +0.0176096 | +0.0183642 |

J3 的共同窗口最大超前从 0.035501689 降至 0.017103225 rad（下降 51.8%），位置误差 RMS 从 0.024326508 降至 0.016774876 rad，速度误差 RMS 从 0.135824989 降至 0.000396048 rad/s。J2 速度误差 RMS 从 0.025158381 降至 0.006154868 rad/s，位置 RMS 从 0.017626361 略升至 0.017822293 rad，最大位置误差近似相同。其余四轴速度误差 RMS 均较低，位置 RMS 有升有降。结论由相同输入下的实测响应支撑。J2/J3 同时改动，单轴因果贡献以及驱动内部实际力矩仍为 UNKNOWN。[六轴逐步数据](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/repro/six_axis_response.csv) · [J2/J3 响应图](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/repro/response.png)

## 原保护与 D1 单侧尾段

Physics 4016，两臂 J3 的 active q 均为 0.454805344 rad。第 67 个候选为 0.454947621 rad；B0 的 actual 为 0.490307033 rad，越过原 0.035 rad 保护。D1 的 actual 为 0.471908569 rad，该候选在 D1 通过并于 Physics 4017 获得反馈。B0 第 4017 步只用于 drain，该步没有 B0 的第 67 项响应。

D1 单侧多观测 **294** 个反馈，Physics 4017–4070 为剩余 54 个撤速反馈，4071–4310 为 240 个保持反馈。撤速终点 Physics 4070，J2/J3 的 actual q 分别为 0.2499661 / 0.4746130 rad，最终 active q 为 0.2317014 / 0.4575634 rad，active v 均为 0，actual dq 为 +0.0039085 / −0.0021096 rad/s。终点后维持同一位置目标与零速度目标。以下为 D1 保持段的单侧观测。

| 轴 | 保持位置误差 RMS（mrad） | 保持末 actual−active（mrad） | 保持末实际 dq（mrad/s） |
|---|---:|---:|---:|
| J1 | 0.841 | +0.843 | −2.716 |
| J2 | 18.150 | +18.145 | +4.708 |
| J3 | 16.979 | +16.978 | −1.506 |
| J4 | 23.426 | +23.427 | +1.737 |
| J5 | 2.589 | +2.589 | +0.261 |
| J6 | 0.072 | −0.072 | +2.103 |

D1 完成保持时仍有位置偏置和残余速度。B0 的保持结果为 NOT_OBSERVED，因此没有双侧保持精度改善百分比。

## 实际成本与关闭证据

| 观测 | B0 | D1 |
|---|---|---|
| App | 1 | 1 |
| 完成 Physics（含 1 步 drain） | 4017 | 4311 |
| PLAY / owned-tree wall（s） | 629.468 / 652.875 | 709.407 / 734.047 |
| 主 Journal / sidecar（bytes） | 601,937,016 / 4,410,939 | 648,149,419 / 4,732,456 |
| supervisor / target / conda 退出码 | 1 / 0 / 0 | 0 / 0 / 0 |
| 剩余 owned PID 数 | 0 | 0 |

合计 2 个 fresh App、8328 Physics，owned-tree wall **1386.922 s（23.12 分钟）**，主 Journal 加诊断 sidecar **1,259,229,830 bytes（1.259 GB）**。两组都在原每组 5000 Physics、1800 s 上限内，均无重试。B0 supervisor=1 反映控制首错导致序列未完成；D1 supervisor=0，完整序列执行通过。

两臂均有 drain=1、pending=0、stop 请求与返回、STOPPED 事件、source cleanup=OBSERVED、source.on_shutdown 返回、sidecar flush 与 file close 返回且 errors=[]。监督器分别在 650.829 s / 732.062 s 观测到 app_close_begin；两组最终结果的 App.close 返回均为 NOT_OBSERVED，post-close 独立物理时钟 UNKNOWN。进程均自然退出、无强杀，resource_closeout_pass=true，完整关闭证据均列 **CLOSEOUT_PARTIAL**。[B0 监督结果](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/B0/attempt_01/supervisor_result.json) · [D1 监督结果](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/D1/attempt_01/supervisor_result.json)

## 证据定位与建议

| 复核项 | 本机记录 |
|---|---|
| 实际启动和冻结 | [B0 command](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/B0/attempt_01/command.json) · [B0 preflight](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/B0/attempt_01/preflight.json) · [D1 command](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/D1/attempt_01/command.json) · [D1 preflight](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/D1/attempt_01/preflight.json) |
| 原始事务、实际状态、命令与反馈 | [B0 主 Journal](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/B0/attempt_01/probe_trace.jsonl) · [D1 主 Journal](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/D1/attempt_01/probe_trace.jsonl)；使用各自 source/sequence 与 clock。 |
| 独立重放 | [B0 数值审阅](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/B0/attempt_01/independent_high_configuration_review.json) · [D1 数值审阅](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/D1/attempt_01/independent_high_configuration_review.json) |
| App 关闭与运行日志 | [B0 实际结果](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/B0/attempt_01/result.json) · [B0 监督日志](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/B0/repro/supervisor_console.log) · [D1 实际结果](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/D1/attempt_01/result.json) · [D1 监督日志](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/D1/repro/supervisor_console.log) |

两组 supervisor 均确认 source_config_unchanged 和 frozen_inputs_unchanged。未改生产 USD/URDF/PD、原保护、S0/I0、AGV/Carrier、M3/N50 Host 或学习配置。本轮只产生本组实际运行及审阅文件、本报告与两份 AgentRead 导航；训练=0，Git 写操作=0。**最小建议**是保留 D1 的实验身份，在单独授权下用另一个预先指定的代表性高负载构型复核 J3 改善与 J2 保持偏置。当前结果支持该独立验证；正式驱动配置保持原状。本轮止于 GPT 独立审阅。
