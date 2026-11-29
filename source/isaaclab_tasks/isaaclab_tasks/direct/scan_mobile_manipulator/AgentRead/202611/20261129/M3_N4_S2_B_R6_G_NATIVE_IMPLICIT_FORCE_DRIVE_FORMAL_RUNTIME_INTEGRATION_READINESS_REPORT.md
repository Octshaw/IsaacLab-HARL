# S2-B-R6-G · 原生隐式 Force Drive 正式 Runtime 集成准备

2026-11-29。**FORMAL_INTEGRATION_READY_FOR_NATIVE**。已冻结一份独立 M3/N4 输入。正式入口、组合 Stage、生产控制 owner 与正式独立消费者均已通过定向 CPU 验证。本轮 Native App 为 0。

| 验收问题 | 结论及边界 |
|---|---|
| 1. 正式各阶段是否接入 | 是。三机共用原 `FormalServoTeam`，每个 mounted view 只有一个命名六轴双目标 writer。从首源持姿到终态封口共用原回调和交接。 |
| 2. 生产工厂能否传递选择 | CPU 通过。正式 CLI 到父进程冻结、子入口读回和生产 Runtime 工厂分别取证。工厂实际组合了正常初态三机 OpenUSD 场景，执行 STOPPED hook 与初始化；Stage 的 18 轴读回为 Force。真实 Tensor 后端读回留待 Native。 |
| 3. 运输、扫描、离站如何接续 | 首运保持首份实际 q。采集期间保持任务端点并检查 Scanner 对固定 WORLD 任务目标。r1 离站按实测入口生成 waypoint 子弧，达稳且实测包络通过后，以同一末源锁定运输持姿。 |
| 4. 是否还有第二条控制路径 | 新分支只在初始化按 articulation 清零一次外部 effort。运行中同一 owner 仅提交 q_ref、dq_ref；无软件 PD、外部重力补偿、DLS、积分或另一条主动 effort 写入。 |
| 5. 资格和保护是否保持 | 原连续窗口、额度、接触和几何保护全部保留。CPU 用历史危险状态重放，Scanner 工件预测在第一笔目标 setter 前拒绝。 |
| 6. 独立消费者是否支持 | 是。已接入正式物理 owner、数值和交付消费者。可区分双目标写入、下一拍真实状态和部分提交。实际隐式驱动力矩、饱和状态均为 UNKNOWN。 |
| 7. H 或阶段额度有无已知缺口 | 未发现具体接入缺口。沿用 6432 / 11016 / 12000 拍计划，算术余量 984 拍。完整并发耗时仍待实测。 |
| 8. 是否可准备一次完整 Native 验收 | 是。下方给出冻结入口。本轮仅完成准备；完整候选四次扫描、交付及 Terminal ACK 的新 Native 结果尚未取得。 |

## 正式阶段实际消费表

各行动行的关节控制模式均为 **PhysX 原生隐式 Force Position Drive**，位置与速度使用两个依次调用的 Tensor setter。原 Carrier writer 单独负责底座路线。表中转换是生产代码消费的条件；本轮传感器及生命周期的业务结果沿用历史证据，CPU 替身只提供相应前置状态。

| 阶段 | 关节目标、控制归属 | 阶段合同与成功转换 | 下一阶段实际凭据及失败处置 |
|---|---|---|---|
| STOPPED、首次反馈、idle | 在 session layer 按正常关节初态设置开播目标，速度目标为零。首个合法样本的 q 锁为持姿，dq_ref=0。owner 为本次运行、robot、空 capture | 参数、重力范围、原生初值及无外部 effort 核对；按原初始化时序进入 OPEN | 命名 getters、当前 q/dq 和整队同拍源；初始化失败走首错关闭 |
| 首轮 Claim、三条 Carrier 运输与停车 | owner 绑定各自 capture；保持各车首源关节姿态，原路线 writer 运输 | 路线响应、挂载、接触、实速、包络、原停车观察。沿原实际停车源接 ARM | 同车 Carrier、AGV、关节、Scanner WORLD 和停车回执；未通过不接管 |
| r0/t0、r1/t2、r2/t3、后续 r1/t1 ARM | 当前任务 owner 从该次实际入口、原 Station、主 IK 建立 ActualStartReference，同步 quintic 输出 q_ref/dq_ref，弧后保持 q_end、零参考速度 | 四次共用 `cr12_explicit_point_to_point_v1`。原 30 mm/5° 连续偏差及每秒误差下降比例作诊断；最后允许拍先判断达稳，再判 TIMEOUT | 下一拍实际 q/dq、link_6 推得的 Scanner WORLD、定位窗口和几何/接触。失败不进入采集 |
| HOLD_CAPTURE、HOLD_OFF、交付等待 | 保持原任务端点和零参考速度；任务 capture owner 持续有效 | 原 WORLD 实际持姿、真实 RGB-D、测量范围、WORLD 点云、custody、成功 OFF 和 D12 尾段 | 当前实际保持和业务回执分别核对；丢失保持按原 CAPTURE_HOLD_LOST 处理 |
| r1 完成 t2 后 OPEN/Claim，固定基座离站 | 旧 capture 退役，新 t1 owner 从实测前序姿态走 t2 的固定 waypoint；任务扫描目标仍属 t1 | 点到点离站窗口；达稳后复核实际姿态的运输包络 | 同一时钟、source_ref、实际 q 与底座。窗口未成立或包络失败均不能继续 |
| 接续 Carrier 与 t1 停车 | 使用上一行实际 q 持姿，原 Carrier 工作档和路线 | 原运输响应和停车末源；t1 ARM 从本次末源重新求弧 | 下一拍真实反馈持续配对，原位姿或反馈失败进入原关闭流程 |
| 交付退役、占位 idle、终态 | Camera/adapter 按原业务语义退役；空 capture owner 保持最后任务关节参考。机器人仍占据物理空间 | 合法 idle 维护、末笔反馈、整队关闭写入、Terminal ACK | 原最后实测源、无 pending、交付与奖励账本。部分或异常前缀保留其实际写入及首错 |

## 工厂与独立验证

- 正式 CLI 选择独立 surface 输入，经 `natural_record`、父进程 `pilot.json` 和子进程 `contract_from_record` 加载。CPU 在进程端口和 App 构造前截断；另从生产 `run_multi_robot_baseline` 的真实 runtime/source class factory 进入，完成静态缓存重建、正常场景 author、preplay hook、articulation 初始化和控制 owner 建立。三套生产 mounted adapter 还通过原 TeamNative 对独立 CPU Tensor 端口创建了各自的 articulation view 和共 24 个接触 view，并核对关节 owner 持有同一 articulation。相机准备使用替身。真实组合 Stage 含原工件、挂载、24 个刚体。
- 逐个检查三机 J1–J6 的 Force 类型、Kp **[200, 4000, 2000, 300, 1000, 150]** Nm/rad、Kd **[20, 550, 166, 12, 37, 7]** Nm·s/rad、maxForce **[100, 300, 120, 60, 30, 30]** Nm。USD 角度制增益乘 π/180 一次，1.92 rad/s 轴速帽转为度/s 一次。反序 DOF 替身验证按名称提交、回读。整份伺服配置、运动档和 32 个资产身份已与 R6-E/F 实际加载记录对照。
- STOPPED 复用 R6-D/F 的 revolute body1 选择及 Scanner 合并归属检查，恰好 18 个 link_1…link_6 的 disableGravity 改变。全局重力、AGV、Carrier、固定基座/升降归属、质量和惯量、GPU Dynamics/TGS、迭代和外力设置沿用原场景。冻结记录将重力选择与 Force 增益分开。臂节关闭重力是任务级仿真假设；真实 CR12 动力学、重力补偿、底座载荷及抗倾覆能力均未在此验证。
- 生产 owner 保留整队先准备、先检查再提交。位置已写、速度失败时，记录已返回的 setter、读回、command_id、owner 和当拍 source，停止后续提交。正式消费者用上一笔已提交的两项目标对新读回，并从下一拍实际 q/dq、Scanner WORLD 复算定位/持姿。同一 maxForce 只代表配置上限。CPU 还复核三机正常配对封口、非零持姿、错误物理 owner 拒绝、离站未达稳/包络失败、同一离站末源接续运输、实际停车源进入 t1 ARM、同拍成功/超时、OFF/交付等待/idle，并以旧显式流的 79 条反馈重现源 2189 的首个 DIVERGENCE。R4 既有 4/4 验收记录及默认控制选择保留；原正式伺服 CPU 回归 2 项通过。
- 对原计划的五段弧，逐拍核对新增的法兰与 Scanner 外壳对工件检查，含起止共 **2464 个名义构型**，未发生拒绝。源 6930 的紧凑历史状态进入正式几何路径后，一步预测拒绝，提交次数为零。当前实际、相邻实测、名义和一步预测仍使用同一工件身份及原分离裕量；原禁止接触力阈值为 0.1 N。结果只覆盖离散构型。R5-B-R4 的三次交付与第四次定位接触按当时版本保留。
- 原扫描和离站资格为 Scanner 位置 ≤2 mm、姿态 ≤0.25°、最大实际轴速 ≤0.01 rad/s，连续至少 121 个真实样本，实际跨度至少约 1 s。每段仍为实际关节弧 +120 拍桥接 +1080 拍余量。R6-F 的 **5.541667 s** 只支持该次受控 r1/t1，其它定位、并发运输、非零离站、扫描保持及完整交付均待正式 Native 验证。

## 冻结与下一次验收入口

场景 M=3/N=4、容量 10/300，首轮 [0,2,3]，仅 r1 合法接续 t1。D12=12，H=12000，外部指定分配、on_policy=false、HAPPO 更新为零。原 team reward 为 ΔN_complete − 0.004 × Δτ_seconds。机械臂参考上限为 100°/s、0.7 rad/s²，原生轴速帽 1.92 rad/s，实速保护 2.00 rad/s。Carrier 原工作档为线速度参考上限 3.0 m/s、加速度 0.04 m/s²，沿用原路线及角运动设置。

从仓库根目录，未来另行授权时可使用以下**未执行的参考命令**。清单固定 surface 输入、源码/配置/资产身份及目标输出目录；父、子入口都会核对身份。正常初态不读取局部实验的 parked 状态。清单绑定 157 项直接输入和 32 项资产，清单自身 SHA-256 为 `3766201c5147e3666c6ba719d3be5ecc382c14e2c57000042efa3bd8999c202f`。

```powershell
& C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/launch01/attempt_01 --representative-preflight logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/formal_candidate.json
```

等价的候选选择参数为 `--surface-input scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r6g_native_force_integrated_v1.json --surface-horizon 12000 --surface-request-wall-s 28800 --surface-owned-wall-s 46800`。正式父入口为子进程设置 HEADLESS=1、ENABLE_CAMERAS=1、LIVESTREAM=0、XR=0、PYTHONUTF8=1，并生成 CR12_WAIT_POLICY_JSON 和 CR12_FAILED_CLOSEOUT_BUDGET_JSON。正常 W8 不受 ETA 裁剪。soft_resource_wall 的 owned 硬截止为 null，初始构造、原业务期限、各段执行额度与独立关闭时钟继续生效。

原 CPU 理想终点 6432 拍，含定位余量与业务尾段的额度 11016 拍。对应 120 Hz 的业务仿真时长约 53.6 / 91.8 s，H 对应 100.0 s；单个 Physics 间隔约 8.333 ms。R5-B-R4 有效运行至约第 6932 拍，Native owned 墙钟 8425 s，单遍独立审阅 2524 s。按此前缀吞吐线性折算，6432–11016 拍约需 **2.2–3.7 小时 Native** 和 **0.65–1.11 小时独立审阅**。新增几何、日志、渲染和实际稳定窗口会改变墙钟；这些是资源估算。无运行、排队或预约。

## 证据定位

| 检查项 | 文件 | 关键字段或用途 |
|---|---|---|
| 独立输入与完整冻结 | [候选 JSON](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s2a_r6g_native_force_integrated_v1.json) · [冻结清单](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/formal_candidate.json) | surface_input、standard_servo、arm_gravity、work_motion、两项 positioning 合同、direct_input_sha256 与 asset_sha256 |
| 生产工厂与阶段转换 | [CPU 记录](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/cpu_results.json) · [定向验证代码](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/check_formal.py) · [父子入口读回](../../../../../../../../logs/scan_assignment/s2_b_r6_g_native_force_formal_integration/cli_readback.json) | axes、gravity、partial、departure、subsequent_route、nominal、at_bound、legacy。日志目录为本机证据 |
| 生产控制与复核实现 | [surface 工厂](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [正式控制 owner](../../../../../../../../scripts/environments/_cr12_formal_servo.py) · [正式消费者](../../../../../../../../scripts/environments/review_cr12_formal_servo.py) | 从 STOPPED 到 PLAY、双 setter、下一拍配对及 WORLD 反馈 |
| 历史验收与参考计划 | [R4 验收](../../../../../../../../logs/scan_assignment/s2_b_r4_standard_servo_runtime/acceptance_decision.json) · [R5-B 计划](../../../../../../../../logs/scan_assignment/s2_b_r5_speed_integration/C/schedule.json) · [R6-F 报告](../20261128/M3_N4_S2_B_R6_F_NATIVE_IMPLICIT_FORCE_DRIVE_FULL_R1_T1_TARGETED_POSITIONING_VALIDATION_REPORT.md) | 分别支持历史 4/4、计划额度和受控单段 Native 实测 |
