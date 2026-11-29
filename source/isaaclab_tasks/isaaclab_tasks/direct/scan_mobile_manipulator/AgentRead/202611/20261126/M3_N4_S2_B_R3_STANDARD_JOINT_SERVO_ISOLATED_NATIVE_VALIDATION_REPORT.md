# S2-B-R3 · 标准关节伺服隔离 Native 验证

**r1/t2 的完整物理定位通过，扫描交付未通过。** 方案 C 在原增益下完成运输终姿至目标的整条关节轨迹，原 PoseMonitor 实测位置误差 0.04366 mm。真实相机仍从初始位姿取景。第四次 App 在 PLAY 前暴露了修复中的 Carrier 图层问题，最终修正已由实际资产离线复现验证。独立隔离额度 4/4，正式 Runtime 0/1。

## 原高负载窗口的独立结论

同一配置的第二次 App 完成 k=3001…3600，600 笔提交均有相邻 Native 反馈。J1…J6 最大跟踪误差依次为 [0.297,0.595,0.923,0.828,0.440,0.549] mrad，最大 |dq| 为 [0.00035,0.04944,0.04848,0.00304,0.07248,0.08273] rad/s。J4 最大总 effort 10.487 Nm，六轴裁剪计数均为零。k=3220 时 J4 的 q_ref−q_actual=+0.0825 mrad，实际 dq=−0.000875 rad/s；原 A2 此时已出现反向运动。该实验同时更换伺服、增益及上限，只能评价组合方案的执行效果。[局部独立审阅](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/02_local/attempt_01/independent_servo_review.json) · [J4 与原历史叠图](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/02_local/attempt_01/j4_history.png) · [六轴跟踪](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/02_local/attempt_01/tracking.png) · [六轴力矩](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/02_local/attempt_01/effort.png)

实际一步相对速度预测的最大关节偏差为 0.040 mrad，最大实际一步位移 0.688 mrad。原全队三姿态组合几何消费者完成 600 次预测、600 次名义检查与 600 次实测区间回查；审阅器还从三机原始源独立重算了 6 个代表性边界。600 次官方重力 getter 累计 0.012 s，转换 0.050 s，PD 计算 0.088 s，effort 写入和读回 0.127 s；三类几何检查合计 214.34 s。进程树共 441.468 s，退出码 0、强制终止 0、残留 0；App.close 返回未观测。隔离进程没有产生业务完成或奖励。

在局部 k=3220，J2/J3 实际速度为 +0.04855/+0.04448 rad/s，对应名义速度 +0.04804/+0.04461 rad/s，实际总 effort 为 −117.722/−48.599 Nm。J4 在同拍沿负向跟随参考。局部与完整运行中已记录的禁止接触对最大力均为 0 N，基座相对固定 Carrier 目标的最大平移偏差分别为 0.01840、0.01875 mm。这些速度、误差与最终收敛记录支持保留原增益。

## 实验对象与证据口径

2026-11-26，Asia/Shanghai。起始仓库 main，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，暂存区为空，保留既有工作树。隔离入口借用三台 mounted CR12、真实 Carrier 支撑、S0/I0、GPU Dynamics/Broadphase、TGS、120 Hz 和原相机合同；选中机器人的六轴由新伺服接管，旁机保持原配置。源记录、当期提案、已提交 actuation、下一物理边界反馈分别保存。effort getter 反映显式 actuation 通道的请求，求解器内部驱动力矩和实体电机力矩均未观测。隔离夹具不持有真实 MRTA Authority。[R2 评估](../20261125/M3_N4_S2_B_R2_STANDARD_CONTROLLER_REUSE_AND_DRIVE_CONFIGURATION_ASSESSMENT_REPORT.md) · [历史 S2-B 首错](../20261125/M3_N4_S2_B_R1_LONG_HORIZON_A2_TRACKING_DIAGNOSIS_REPORT.md)

## 实现与参数

`cr12_standard_joint_servo_v1` 采用用户选定的六轴总 effort 上限 **[100,300,120,60,30,30] Nm**。显式 Kp 约 [26.08,240.58,22.46,4.08,15.95,2.95] Nm/rad，Kd 约 [4.35,40.10,3.74,0.68,2.66,0.49] Nm·s/rad。正式配置从 R2 的 free_min 按 144、24 倍得到完整精度，官方 actuator 以 float32 执行。原 angular drive 为 force 型，选中六轴隐式 stiffness/damping 均置零；按轴读回物理上限和 0.2 rad/s 限速。三机使用同一候选参数来源，隔离阶段仅对活动机器人启用。[配置](../../../../../../../../scripts/environments/configs/cr12_standard_joint_servo_v1.json) · [伺服与提交](../../../../../../../../scripts/environments/_cr12_standard_joint_servo.py)

ActualStartReference 沿用原 Station、实测基座、q0、endpoint seed 和有界端点重求解。按原五次时间律，q_ref 取下一相位，dq_ref 用相邻参考差分；关节弧结束后保持 q1 和零速度。监测使用同一末端原 WORLD 目标。每拍读取官方 get_gravity_compensation_forces() 后，以当前 view 的 DOF 名称映射六轴，交给实际安装的 IdealPDActuator.compute。此处裁剪 PD 加重力的总和。只向指定 articulation 行调用 set_dof_actuation_forces()，立即读回并核对当前时钟。旧 A2 的位置/速度 setter、DLS、累计偏置及 35 mrad 提案保护留在旧路径。定位、扫描和 OFF 完成前的保持共用原时钟。[隔离定位与相机接线](../../../../../../../../scripts/environments/run_cr12_standard_servo.py)

用当前 q、dq 与物理速度界得到一步预测；分别对预测和名义关节参考运行原全队几何消费者。下一反馈再用两端实际机器人及 Carrier 姿态检查已发生区间，保留当前接触、关节硬限、实际速度、源及支撑检查。中点和终点的离散检查有明确采样范围；它们没有提供连续扫掠体的数学证明。独立审阅从原始 mounted 源取数，另算五次参考、静载、原始 PD、逐轴总限幅、setter/getter 重排、下一拍响应与 WORLD 到位稳定样本，并在代表边界复算实际场景几何。[独立审阅器](../../../../../../../../scripts/environments/review_cr12_standard_servo.py)

## 初态、CPU 检查与首次 Native

历史 Camera 入口的 `positioning_version` 仍标识 ActualStartReference 的来源，`m2_b_c1_readback` 是该入口既有的参数观察事件名。判断活动机器人实际模式时，应读取 `setup.parameters.joints` 中的六轴零隐式增益、力矩上限与逐拍 effort 事务。原 S2-B 所用 Camera 入口已按 pilot 内的 SHA-256 单独保留，可复核新旧源码身份。[原入口的精确字节](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/repro/baseline/run_cr12_isolated_camera.py)

轻量 NPZ 未保留的 Carrier 与基座 COM 速度，按 source_seq 在原 6.10 GB Journal 内二分定位对应行。局部窗口采用 r1/t2 的 Physics 9616、k=3000；完整参考以 Physics 6616 为原点，不从 k=3000 重新生成短弧。恢复了可获取的 q/dq、root/Carrier 和根部速度；接触缓存及求解器热启动不可恢复。CPU 正负与逐轴饱和测试直接执行已安装 actuator 的 compute 及 _clip_effort 方法体；外层 Kit 构造设施替代，实际构造与写入另由 Native 覆盖。定向检查包括乱序 DOF、总限幅、输入留存、同钟回读、k+1、交接、拒绝旧 owner、重复边界与 setter 返回后 getter 错误的提交前缀。[CPU 检查](../../../../../../../../scripts/environments/test_cr12_standard_joint_servo.py) · [冻结输入与进程监督](../../../../../../../../scripts/environments/supervise_cr12_standard_servo.py)

首次 App 的浮动 view 为一行 12 项，根部竖直广义力约 812.86 N。按命名 DOF 取后六项，首拍 J2/J3/J4 重力为 −109.54461、−47.10709、−9.39035 Nm。与独立质量/COM/Jacobian 模型的六轴最大绝对差为 0.000069 Nm。首笔只有显式 effort 通过 setter 并与 getter 逐位一致。下一拍实测基座线加速度 0.63343 m/s²，超过近目标隔离入口继承的运输模型预算 0.1012 m/s²；当拍基座线速度已回落至约 0.00023 m/s。复测沿用 R8 已采用的 mounted 定位判据，仅将两项有限的运输模型加速度超额记作观测；其余实际源、位移、速度、接触、几何和到位判据继续执行。首次 App 独立复核 1 笔提交及其下一拍，进程树 23.829 s，退出码 0，剩余 PID 为空，App.close 返回未观测。[首次有效前缀与失败原文](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/01_local/attempt_01/independent_servo_review.json)

## 完整 r1/t2 定位

App 03 从原 S2-B Physics 6616 的运输终姿和驻稳反馈启动。初态 q 为 [0.000048, 0.000857, 0.002150, −0.000180, 0.002217, −0.000076] rad，dq 为 [−0.000729, 0.000529, −0.000194, 0.000645, −0.000162, 0.000208] rad/s。实测基座平移 [−2.520748, 0.874992, 0.053000] m，Carrier 为 [−2.520746, 0.874992, 0.053000] m。完整矩阵、根部 COM 速度、原始 Journal 序号和目标 Scanner WORLD 保存在冻结输入。实测起点重新求得 q1=[−0.003892, 1.271034, 1.181595, −0.036608, −1.827379, −2.065048] rad。5810 拍五次关节弧后保持 q1，原参考余下 120 拍也采用零参考速度。[完整冻结输入](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/03_full/attempt_01/preflight.json)

在局部步 6050、当前 Physics 6051、仿真时间 50.425003 s，原 PoseMonitor 首次报告 POSE_REACHED。位置误差 **0.04366 mm**，姿态误差 **0.003265°**，最大 |dq| **0.0001723 rad/s**，连续 121 个样本跨越 **1.00000005 s**。冻结标准为 2 mm、0.25°、0.01 rad/s、1 s。独立复算得到最长连续稳定段 206 个样本。全程相对当期名义 Scanner 的最大位置与姿态误差分别为 1.337 mm、0.1240°。[实际到位记录](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/03_full/attempt_01/camera_result.json) · [WORLD 误差和稳定段](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/03_full/attempt_01/scanner_window.png)

| App 03 独立复算 | J1 | J2 | J3 | J4 | J5 | J6 |
|---|---:|---:|---:|---:|---:|---:|
| 最大关节跟踪误差 (mrad) | 0.225 | 0.501 | 1.205 | 1.253 | 0.828 | 0.586 |
| 最大实际速度 (rad/s) | 0.00061 | 0.04991 | 0.04598 | 0.00205 | 0.07072 | 0.08022 |
| 最大绝对总 effort (Nm) | 0.00664 | 131.667 | 48.879 | 10.487 | 5.651 | 1.746 |
| 配对样本裁剪次数 | 0 | 0 | 0 | 0 | 0 | 0 |

6136 笔完整 setter/getter 提交中，6135 笔具有下一拍已释放的 mounted 反馈。最后一笔保留为已提交。重力 getter 与独立模型的最大偏差为 0.0001351 Nm；另以势能差分在 53 个源边界核对符号和轴序。实测区间、预测、名义几何分别运行 6135、6136、6136 次；53 个代表性边界独立重算预测与名义几何，52 个另有完整的下一拍三机状态可复算实测区间。最大实测一步相对预测偏差 0.01267 mrad。统一增益从 App 01 至 04 没有修订。[逐拍独立复核](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/03_full/attempt_01/independent_servo_review.json) · [六轴跟踪](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/03_full/attempt_01/tracking.png) · [重力与裁剪前后 effort](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/03_full/attempt_01/effort.png)

## 真实相机与修复边界

到位后仅 r1 的专属产品进入采集。85 个新 drawable 产生了实际颜色及深度读数，保存了其中 8 组 view/projection。已保存的 SDK 深度和 drawable 深度各有 14,347 个有限正值，范围 2.3062–8.2921 m，原 0.1–0.5 m 测量窗口内各为 **0**。设备保持 WAITING_DATA，未产生合格 WORLD 点云、独立 custody 或正常业务 OFF。Physics 6137 的交接首错为 M2_HANDOFF_NOT_ESTABLISHED，预算账本在当拍给出 ACTIVE_CAPTURE 剩余 0 s、W8 剩余 8 s、实际可等待 0 s。采集超时与最后未配对的物理响应分别记录。诊断 NPY 保留为原始读回，不能充当成功扫描。[drawable 读回](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/03_full/attempt_01/drawable_readback.json) · [实际深度 NPY](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/03_full/attempt_01/diagnostic_DistanceToImagePlaneSD_swh6156.npy) · [窗口与设备记录](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/03_full/attempt_01/camera_result.json)

在 Physics 6094，同一服务回调的相机 WORLD 与实测 link_6 × 固定外参相差 **2.030245 m / 2.105764 rad**。局部安装矩阵通过，渲染位姿与控制初始化姿态相差仅 0.000000208 m / 0.000000079 rad。隔离入口将初态矩阵及 xformOpOrder 写在 USD session layer，较弱的 PhysX translate/orient 发布无法改变组合后的有效顺序。用实际引用 CR12 资产、原入口副本、实测 link_6 和冻结外参在 OpenUSD 中复现了同一 2.030 m 偏差。[图层与实际 drawable 的离线比对](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/pose_layer_replay.json)

App 04 用于从相同运输终姿复测相机修复。首次修改把活动机械臂和 Carrier 都写入场景编辑层，而 Carrier 已由 session 子层建立。在 /World/CR12_1Carrier 清除 xformOpOrder 时出错，PLAY 前结束，Physics、提交和反馈均为 0。退出码 0 来自工具进程，Native 错误保存在状态文件。随后将活动刚体初态设在物理发布编辑层，静止 Carrier 恢复原 session 初始化。实际资产离线用例重现 App 04 异常，并验证修正后的 Carrier 初态和固定外参。用记录的实测 link_6 模拟 USD 发布后，相机 WORLD 与预期的平移、旋转误差均小于 4×10⁻¹⁶；该数值衡量 USD 组合运算，真实 Hydra 渲染、测量点、custody 和 OFF 仍待 Native 复测。[App 04 原始异常](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/04_full_repair/attempt_01/native.json) · [App 04 零前缀审阅](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/04_full_repair/attempt_01/independent_servo_review.json) · [回归用例](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/review_pose_layers.py) · [修正后的入口](../../../../../../../../scripts/environments/run_cr12_isolated_camera.py)

## 时间、执行范围与关闭

| App | 实际阶段 | 启动至 PLAY | owned-tree 墙钟 | Physics / 提交复核 |
|---|---|---:|---:|---|
| 01 | 恢复高负载窗口，运输模型加速度触发旧检查 | 20.34 s | 23.829 s | 1 笔提交有下一拍 |
| 02 | 原高负载窗口完成 | 19.80 s | 441.468 s | 600/600 配对 |
| 03 | 完整定位通过，采集超时 | 20.30 s | 4477.953 s | 6135/6136 配对 |
| 04 | 复测停在受控初态写入 | 未到 PLAY | 23.031 s | 0/0 |

隔离 App 共 4/4，进程树墙钟共 **4966.281 s（1 h 22 min 46 s）**。App 02 吞吐量约 0.70 墙钟秒/受控拍，完整运行据此预留 5400 s 进程预算。App 03 的物理 horizon 为 7380，PLAY 上限 5280 s；请求采集 60 s，OFF 30 s。原 D12 收尾等待本轮未触发。App 03 从 PLAY 开始至请求停止约 4455.72 s，采集首末观察相隔 59.875 s；官方重力、转换、PD、effort 写读累计各 0.109、0.496、0.865、1.268 s。三类逐拍几何累计 2344.78 s。主 Journal 为 2506.96 MB，结果 JSON 定时写入累计约 0.423 s；整条 Journal 的独立写入耗时未单独计量。App 03 最终独立数值复核耗时 21.88 s。四个 owner 均返回退出码 0、强制回收 0、残留 PID 0，各自从开始 App.close 至进程树退出约 1.7 s。四次 App.close 返回均未观测，前三次有 STOPPED 事件，第 4 次未开始 PLAY。[App 01 监督回执](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/01_local/attempt_01/owner.json) · [App 02](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/02_local/attempt_01/owner.json) · [App 03](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/03_full/attempt_01/owner.json) · [App 04](../../../../../../../../logs/scan_assignment/s2_b_r3_standard_servo/04_full_repair/attempt_01/owner.json)

## 验收与下一项决策

已取得 STANDARD_SERVO_IMPLEMENTATION_COMPLETE、OFFICIAL_GRAVITY_MAPPING_NATIVE_VERIFIED、EXPLICIT_PD_TOTAL_EFFORT_CONTRACT_VERIFIED、HIGH_LOAD_WINDOW_NATIVE_VERIFIED、R1_T2_FULL_POSITIONING_VERIFIED。自然轨迹没有触发总力矩饱和，超限时的逐轴正负裁剪由定向 CPU 输入验证。各 App 源码副本和 preflight 哈希独立保存。旧 A2 的近目标/自然验证记录继续按原输入解释。

计划的下一步是成功的 r1/t2 扫描、第二代表性完整轨迹（优先 r0/t1），再按隔离验收决定 R4。实际停在 r1/t2 到位后的图形与设备交付。第二轨迹未启动，跨构型统一配置尚待验证。正式 Runtime、运输 arm hold、连续双任务、非零离站、退役、Reward、Terminal ACK 均未进入本轮实测，正式 Runtime 的活动定位路径仍为历史 A2。正式集成 App 用量 0/1，未进行完整 M3/N4、S3、S4、训练或 Git 写操作。

正式 Runtime 的接口兼容性审阅限于源码。现有 _begin_arm 持有真实 slot/session，方案 C 的 prepare/commit 使用同一 view 和当前物理边界。在后续有条件接入时，运输期间需由当前合法 owner 保持离站实际 q，驻稳后再切换到实测 q0 的参考段。末端保持、扫描和 OFF 需延续同一 effort 通道，退役时释放旧 owner。隔离 CPU 的 handoff 测试只覆盖事务级所有权，正式 Carrier 运动、业务交接和新任务接管仍需独立证据。

整轮从 2026-11-26 00:01 起至约 01:47（Asia/Shanghai），约 1 h 46 min，含开发、4 次 App、数值复核与文档。停止条件是隔离次数用尽且真实扫描待验证。交由用户与 GPT 决定是否授权新的 r1/t2 完整扫描复测，方案 C 冻结与正式 Runtime 迁移留待后续审阅。
