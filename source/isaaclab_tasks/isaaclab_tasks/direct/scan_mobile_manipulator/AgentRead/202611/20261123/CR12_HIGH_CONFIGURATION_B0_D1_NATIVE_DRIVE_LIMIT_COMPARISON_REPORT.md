# CR12-PHYS-R3 · 高构型 B0/D1 驱动限力配对 Native 验证

2026-11-23，Asia/Shanghai。**PAIR_COMPARISON_INCONCLUSIVE。** B0 从自然初态完成运输、停车与 2,925 个定位反馈，在 Physics 3950 进入合法切换点。B0 真实读到原六轴限力；项目适配器在向 PhysX 分派 setter 之前拒绝了写操作。两组共同撤速观测为 0，D1 没有启动。现有数据无法判断 D1 对 J2/J3 跟踪、超前或稳定保持的影响。

| 证据 | 分类与实测结果 |
|---|---|
| B0 场景、自然执行前缀 | NATIVE_VERIFIED / PREFIX_VERIFIED。独立回放 verified=true、complete=false、errors=[]。 |
| B0 初始化与切换前参数 | PARAMETER_READBACK_VERIFIED（仅写前）。六轴均为 20/60/30/10/10/5 Nm。 |
| B0 动态参数切换 | 记录请求；底层 setter 未被调用，无成功返回，无写后 getter。动态修改能力 UNKNOWN。 |
| D1 | NOT_RUN。配置中的 20/100/48.5/10/10/5 Nm 是拟测值。无 fresh App、冻结凭据或实际参数。 |
| 配对响应与原保护 | 无共同有效响应窗口。RESPONSE_IMPROVED 与 NO_CLEAR_IMPROVEMENT 均无测量基础；首错是实验接口拒绝，原 0.035 rad 命令拒绝未发生。 |
| 收尾 | 监督器的进程资源收尾通过，仿真停止事件可见；物理停止的独立证据及 App.close 返回未确认，生命周期证据 CLOSEOUT_PARTIAL。 |

## 实验身份、冻结与预检

工作树 main，HEAD `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`，在既有 dirty 工作树上实施。完整状态、逐文件指纹、输入控制合同、App 启动参数和独立组身份分别保存在 B0 的 preflight 与 command。沿用 N30 单机和 r1/task29 输入，重新冻结当前 289 项直接文件、22 项安装源及 30 项资产；安装源与资产匹配历史基准，B0 所用的并非历史运行凭据。B0 准备输入 SHA-256 为 `930cb9d6a71e188bc53e1ff79336e53cf14f914d419330c4b449b51fc6bec568`，包含独立 private-config 记录的最终冻结 SHA-256 为 `7d6eaf8d758f705800bfcd97cb074e2aff18ca21d228a3400873e82260242158`。D1 的冻结设计要求绑定 B0 已读回且完成写入核对的目标锚，本次没有形成相应基线。[实际冻结凭据](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/B0/attempt_01/preflight.json) · [启动命令](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/B0/attempt_01/command.json) · [R2 候选及来源](CR12_MANUFACTURER_DRIVE_INERTIA_CANDIDATE_DESIGN_REPORT.md) · [R1 质量账本](CR12_AGV_PHYSICAL_PARAMETER_AUDIT_AND_CANDIDATE_REVISION_REPORT.md)

原 URDF / 主 USD SHA-256 分别为 `7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9`、`c4e055af6761c0320fad4d560b35dd3529d620b86fbb508b0fa7ea18054a2d29`。scanner visual 为 `284e925e0fb874bc98104b9f439c44bccb0e2850fe3dba7380b54d91dc5e9db5`。两组的设计均为 S0/I0、原 AGV/Carrier、相同 PD、速度、重力与初始安装。D1 为 EXPERIMENTAL_DRIVE_HYPOTHESIS。现场持续能力、热降额、峰值持续时间和实际 drive 饱和仍为 UNKNOWN。[冻结的 R2 设计](../../../../../../../../scripts/environments/configs/cr12_physical_dynamics_candidate_r2_v1.json)

启动前查阅本机 Isaac Sim 4.5 Tensor ArticulationView 的 setter/getter 实现。setter 接受整实例的 float32 (1,6)，实例号 uint32 [0]，按 native joint indices 排列；getter 提供驱动上限。R3 在 N30 已完成上一反馈、无 pending/command 的 switch 分支请求更新，两臂共用接口，B0 也请求写入原值。120 步 cosine 撤速与 240 步保持保留原 float32 量化、速度检查及命令事务。已实现按 B0 锚定义 D1 名义序列，此路径本轮没有 Native 覆盖。

**预检存在具体遗漏。** 12 个 CPU 用例全部通过，包括两臂数值差异、打乱关节顺序、getter 不匹配、真实 journal 合同、sidecar 和原控制保护。R3 新用例把 adapter._call 替换成直接调用 operation 的转发函数，因此没有走真实适配器的继承链。虽然安装版 API 存在，预检没有证明从隔离 probe 能到达它。这一遗漏使本次 B0 在切换点才暴露接线错误。[启动前测试日志](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/repro/cpu_tests.log) · [用例](../../../../../../../../source/isaaclab_tasks/test/test_cr12_high_configuration_drive_pair.py)

## 真实执行与原始参数

B0 fresh App 进入 Isaac Sim 4.5、DX12（vulkan=false）、GPU 0。已组装场景为 /World/physicsScene，stage_id 9223006，Z up、米制、重力 −Z 9.8100004196167 m/s²；GPU Dynamics、GPU broadphase、TGS、120 Hz、Asynchronous、Fabric=false。公共 Tensor 视图 FrontendNumpy、backend ordinal −1，与 GPU 物理场景分别记录。/World/CR12/agv 为浮动动态根，另有真实 Carrier；单实例、七体、六轴，Native 质量合计 82.860366344 kg。初始化来自实际仿真，未写入历史 q/dq。Kp=[200,4000,2000,200,1000,150]，Kd=[20,550,166,12,37,7]，各轴速度上限 0.200000003 rad/s，friction 和 armature 为零。角限为 J2 约 ±2.96710 rad，其他轴约 ±3.05430 rad。[场景及运行结果](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/B0/attempt_01/result.json) · [初始化 q/dq、矩阵、完整参数和切换记录](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/B0/repro/arm_review.json)

| B0 实际阶段 | Physics / 时间 | 证据 |
|---|---|---|
| 运输与停车 | 自然初始化后至 1025 | 903 次真实 Carrier 提交，120 步无提交停车观察；独立 reviewer 从当前输入重建原路线。 |
| Arm 接管 | 1025 / 8.541667112 s | 以实际姿态与 q 接管，沿原定位控制推进。 |
| 定位 | 1026–3950 | 全部 2,925 个提交和后续反馈，独立检查预测、原几何保护、目标 getter、generation 以及实际 FK。 |
| 切换 | 3950 / 32.916668383 s | OUTSIDE_STEP，pre=post=3950、pending=0。上一命令 #2925 于 3949 提交，当前 active getter 与其一致。 |
| 撤速、保持 | 0/120、0/240 | 首次撤速目标提交前停止；没有配对后的误差、保持末端位置或速度测量。 |
| drain | 3951 | 一步关闭推进，不计入响应窗口。 |

切换时 root 平移为 [−4.853124619, −0.062002584, 0.053000748] m，完整旋转及源路径见紧凑审阅。当前 B0 与历史 N30 同一切换点的 q、dq、root 矩阵逐值相等（从 N30 紧凑摘要核对）。本次 D1 的自然初态、源身份、active、generation 和切换时间全部未观测，不能据历史 N30 构造本轮配对。[N30 紧凑对照](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/repro/analysis.json)

## 首错与参数读回事务

| journal sequence | Physics | 记录 |
|---:|---:|---|
| 109920 | 3950 | r1/task29 实际 source；关节、基座与当前反馈属于同一边界。 |
| 109931 | 3950 | 原 session 进入 switch，反馈数和控制 generation 均为 2925。 |
| 109932 | 3950 | 原 getter 返回 [20,60,30,10,10,5] Nm；实验请求的六轴数组相同，实例 [0]、joint indices [0…5]，名称 joint_1…joint_6。记录 active/actual、previous 和 view 身份。 |
| 109933 | 3950 | **MOUNTED_BACKEND_NOT_ESTABLISHED / MountedAdapterError**。原消息为 `Drive evidence mode forbids every runtime mutation: articulation.set_dof_max_forces`。 |

HighConfigurationAdapter 继承的通用 `_call` 落入 drive-capture 的只读路径，该路径在分派操作前就拒绝 `set_`。底层 PhysX setter 调用次数为 0；写后记录缺失不是“写回成功且值未变”。事后用**真实适配器的方法分派**配合计数替身重放同一请求，得到相同异常，底层回调次数为 0。既有 arm position/velocity setter 有自己受校验的专用写入口；它们在前缀中工作正常。该错误由本轮实验接线产生，与业务原命令保护及 PhysX 是否支持 PLAY 中动态切换分开判断。[R3 调用处](../../../../../../../../scripts/environments/_cr12_high_configuration_drive_pair.py) · [只读分派](../../../../../../../../scripts/environments/_cr12_mounted_drive_capture.py) · [已有专用目标写入口](../../../../../../../../scripts/environments/_cr12_arm_positioning_adapter.py) · [事后 CPU 复核与数值结果](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/repro/comparison.json)

B0 的成功重设、后续撤速和保持均未测得。使用同一分派的 D1 无法弥补缺失的 B0 对照；单独改动 D1 的路径也会破坏配对语义。本轮已停止，没有第二个 App，没有修改参数重试或移到 PLAY 前写入。

## B0 切换前的真实六轴响应

以下为 Physics 3950 的实际反馈、有效目标与速度。位置为 rad，速度为 rad/s。FD 来自相邻实际 q 除以实际 sim_time 差，故可与该边界 dq 分开检查。最后一列为 1026–3950 定位前缀的 actual−active 位置 RMS。后续撤速和保持窗口没有样本。

| 轴 | actual q | active q | actual−active | actual dq | active v | FD | 前缀 RMS |
|---|---:|---:|---:|---:|---:|---:|---:|
| J1 | −0.0000001 | −0.0009082 | +0.0009081 | −0.0034207 | +0.0001079 | −0.0001923 | 0.0009597 |
| J2 | 0.2384601 | 0.2211081 | **+0.0173521** | 0.0250009 | 0.0213647 | 0.0221980 | 0.0079315 |
| J3 | 0.4532793 | 0.4368608 | **+0.0164184** | 0.0488220 | 0.0417531 | 0.0445998 | 0.0079562 |
| J4 | 0.0007459 | −0.0215529 | +0.0222988 | −0.0024579 | −0.0019149 | −0.0006365 | 0.0092412 |
| J5 | −0.6865528 | −0.6891084 | +0.0025556 | −0.0701786 | −0.0655532 | −0.0658894 | 0.0023252 |
| J6 | −0.1802422 | −0.1801886 | −0.0000536 | −0.0135659 | −0.0171697 | −0.0167692 | 0.0000745 |

J2/J3 在切换点达到各自定位前缀的最大正侧超前。其他四轴中 J4 的前缀最大绝对位置误差最大，为 0.022299 rad；J1/J5/J6 分别为 0.001480/0.002569/0.000218 rad。独立审阅在该前缀未发现原控制拒绝。D1 响应差、首次 command rejection、共同窗口 RMS、额外执行段和保持末端量均为 **NOT_OBSERVED**。没有用零值补齐未运行的组。[六轴逐步数据](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/repro/B0_prefix_six_axis.csv) · [J2/J3 定位前缀曲线](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/repro/B0_prefix.png)

## 独立审阅、成本与收尾

原 N30 reviewer 对本次新 journal 作独立数值回放，verified=true、complete=false、errors=[]，确认 903 个 Carrier 目标与 2,925 笔有效关节事务。随后按新日志序号独立关联切换前 getter、拒绝记录、最后一次有效目标及实际源。B0 前缀可作为本轮单组证据；比较阶段没有进入。未重新解码历史大型 journal。[原生独立审阅](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/B0/attempt_01/independent_high_configuration_review.json) · [本次原始 journal](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/B0/attempt_01/probe_trace.jsonl) · [审阅脚本](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/repro/review_pair.py)

| 资源 / 生命周期 | B0 实际结果 | D1 |
|---|---|---|
| fresh App / Physics / 资源墙钟 | 1 / 3,951 / **689.719 s（11 分 29.7 秒）**；PLAY 659.562 s | 0 / 0 / 未启动 |
| 主 trace / 诊断 sidecar | 591,455,000 B / 4,340,395 B；sidecar 3,952 条、closed=true、errors=[] | 无 |
| 停止与 cleanup | stop 请求、返回、STOPPED 事件均有记录。source cleanup=OBSERVED，source.on_shutdown 已返回，drain 完成。post-close 独立物理时钟 UNKNOWN，物理停止沿用 STOP_UNCONFIRMED。 | 不适用 |
| App.close | supervisor 记录 app_close_begin（687.516 s），运行结果 app_close_returned=NOT_OBSERVED；无法证明 App.close 调用正常返回。 | 不适用 |
| 进程与监督 | target/conda exit=0，自然退出、无强杀，remaining_owned_pids=[]，resource_closeout_pass=true。实验 sequence_complete=false、advance_allowed=false，监督器 exit=1。 | 不适用 |

[监督器原始结果](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/B0/attempt_01/supervisor_result.json) · [App 与关闭阶段记录](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/B0/repro/supervisor_console.log) · [每组紧凑证据](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/B0/repro/arm_review.json)

## 修改范围与下一步

本轮增加实验专用驱动切换模块与 CPU 用例；在隔离 high-configuration probe、其 run 入口和独立 supervision/reviewer 增加显式 `drive_pair` 分支。保存本轮独立冻结准备、日志、复核脚本、数据、报告与导航。没有改变默认 N30 选择、原命令保护数值、DLS、Integrator、PoseMonitor 或 M3/N50 Host。冻结的 B0 输入在运行后逐项一致；另核 M2-A 原 110 个直接输入和 32 个资产哈希全部匹配。生产 USD/URDF/PD、Scanner、Carrier、业务规则修改为 0；新增生产约束 0；训练 0，Git 写操作 0。失败版本及证据保留。

**下一步最小建议**是先修实验入口的写权限分派：参照已有专用目标写入口，仅在隔离 probe 的已完成反馈边界，为指定实例开放一次有范围的 maxForce 事务，保留原只读适配器语义。先用真实适配器继承链及计数后端验证写前读回、一次 setter、写后读回、边界和失败传播，再决定是否重新授权一对 fresh B0/D1。当前结果支持修复实验接口，不能据此支持部署 D1 或提高限力。M3/N50 Native Complete、真实扫描采集与有效 on-policy 学习证据仍待后续独立验证。
