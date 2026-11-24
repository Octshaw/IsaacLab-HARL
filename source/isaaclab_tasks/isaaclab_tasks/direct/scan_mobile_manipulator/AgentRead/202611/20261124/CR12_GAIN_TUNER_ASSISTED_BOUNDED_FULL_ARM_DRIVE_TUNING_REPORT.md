# CR12-PHYS-R8 · Gain Tuner 辅助的六轴驱动有界整定


## 完整 A2 与原 PoseMonitor

R7 实际使用的 `MultiRobotArmSession.prepare` 对 ActualStartReference 调用的就是本轮直接复用的 `_cr12_reselected_control.propose`。每一步使用当前 Native q/dq、Jacobian 和 link_6，计算 previous-reference DLS、名义增量、原积分器提议、float32 量化及速度。对实际与预测的中点/终点检查碰撞几何，再经过 Native 双目标 setter、同钟读回和 commit。下一边界重新核对有效目标。支撑、root/Carrier、关节、硬限位、0.035 rad 间距、单步与速度保护保留。隔离入口承接定位控制，业务侧的三机 Claim、运输、相机和 Authority 留给 MRTA 自然复测。

本次解出的名义弧为 8,528 步，加原 120 步桥接得到第 8,648 步的最终参考。第 8,768 个反馈达成定位，共 73.06667048 s 模拟时间。按提交前实际 q 对齐下一边界有效目标，六轴最大已提交间距为 [1.340, 32.780, 23.645, 25.791, 3.611, 0.424] mrad。控制拒绝 0 次，封存时 first_failure 为空。复核通过逐命令速度差分、连续 Native 时钟与真实 Scanner 四元数重新计算了 WORLD 误差及稳定样本数。[A2 数值复核](../../../../../../../../logs/scan_assignment/20261124_cr12_phys_r8_full_arm/02_c1_a2/attempt_01/r8_response.json) · [逐步反馈及 Monitor](../../../../../../../../logs/scan_assignment/20261124_cr12_phys_r8_full_arm/02_c1_a2/attempt_01/r8_feedback.jsonl.gz)

| 最终量 | 原任务条件 | 实测 |
|---|---:|---:|
| Scanner WORLD 位置误差 | ≤ 2 mm | **0.00345146 mm** |
| Scanner WORLD 姿态误差 | ≤ 0.25° | **0.00029057°** |
| 最大绝对关节速度 | ≤ 0.01 rad/s | **0.00531091 rad/s** |
| 连续稳定反馈 | ≥ 121 个，跨度 ≥ 1 s | **121 个，1.000000052 s** |

最终实测 Scanner WORLD xyz 为 [−4.067945957, −0.225236014, 1.248229504] m；目标为 [−4.067946190, −0.225232572, 1.248229619] m。实际四元数 WXYZ 为 [0.707108513, −0.000000472, −0.000000457, 0.707105049]。最终六轴 q 为 [−0.0000010, 1.3088651, 1.7196991, −0.0000191, −3.0285809, −0.7854215] rad，dq 为 [−0.0000394, 0.0053109, −0.0045550, 0.0018064, 0.0035108, 0.0032049] rad/s。

两个 App 经命名 DOF 重排后的实际读回均为 Kp [200,4000,2000,300,1000,150]、Kd [20,550,166,12,37,7]、maxForce [20,150,60,10,10,5]，六轴 maxJointVelocity 均为 0.20000000298 rad/s。C1 已满足工程目标，实际新候选 1 套，C2、C3 未启用。生产 USD/URDF/PD、默认 M3/N50 Host 和原控制代码均保持原样。本轮审阅依据限于 S0/I0、该站位与该代表性目标，未取得实物标定或自然业务完成证据。

## 预算与资源收尾

| Fresh App | 样本依据 | Physics post | owned-tree wall | 进程结果 |
|---|---|---:|---:|---|
| 01 · C1 T1–T3 | 4,088 个受控边界，8 个工况 | 4,089 | 153.031 s | 自然退出，resource_closeout_pass=true |
| 02 · C1 A2/T5 | 1 个实时起点及 8,768 个连续反馈 | 8,769 | 1,635.671 s | 任务终态封存后强制回收，resource_closeout_pass=false |
| 合计 | 1/3 套候选，2/5 个 App | **12,858** | **1,788.702 / 1,800 s** | 两次 all_owned_processes_exited=true |

第二次启动前剩余 1,646.969 s，单次监督硬上限取 1,642 s。Supervisor 于约 1,632.078 s 进入 `milestone_cumulative_cleanup_reserve`，TerminateProcess 的目标 PID 身份经 owned Job 核实，主进程退出码 124。内层记录保留 `POSE_REACHED` 与随后 `probe_sealed.status=COMPLETE`。外层未形成正常 entry 结果，`total_physics=null`；表内第二行由逐条连续 physics_post 计数。两次 App.close 返回均未被观测，第二次不能记作自然关闭。两组原配置和冻结输入检查通过。累计余额 **11.298 s**，账面预算未超限，第二次已触发监督器的预留阈值。以定位成功为停止条件，无追加 App、无完整 M3/N50 或训练。[App 01 监督记录](../../../../../../../../logs/scan_assignment/20261124_cr12_phys_r8_full_arm/01_c1_screen/attempt_01/supervisor_result.json) · [App 02 监督记录](../../../../../../../../logs/scan_assignment/20261124_cr12_phys_r8_full_arm/02_c1_a2/attempt_01/supervisor_result.json) · [App 02 强制回收记录](../../../../../../../../logs/scan_assignment/20261124_cr12_phys_r8_full_arm/02_c1_a2/attempt_01/force_events.jsonl)

## 复现与离线复核

从仓库根目录使用原 Windows 环境。两次已执行的调用如下；当前预算已结算，复核现有证据只需后面的 CPU 命令。运行依赖本机原物理资产、SDK 和未跟踪的 R6/R7 紧凑证据。两次冻结时的运行脚本副本已按 `direct_input_sha256` 校验归档。现行监督入口还可通过 `--settings scripts/environments/configs/cr12_full_arm_drive_tuned_r8_v1.json` 读取交付配置。[监督入口](../../../../../../../../scripts/environments/supervise_cr12_full_arm_tuning.py) · [Native 实验](../../../../../../../../scripts/environments/run_cr12_full_arm_tuning.py) · [CPU 复核](../../../../../../../../scripts/environments/review_cr12_full_arm_tuning.py) · [两次冻结源代码](../../../../../../../../logs/scan_assignment/20261124_cr12_phys_r8_full_arm/repro/sources)

```powershell
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
& $py -B -X utf8 scripts/environments/supervise_cr12_full_arm_tuning.py 01_c1_screen C1 screen
& $py -B -X utf8 scripts/environments/supervise_cr12_full_arm_tuning.py 02_c1_a2 C1 a2
```

```powershell
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
$group = 'logs/scan_assignment/20261124_cr12_phys_r8_full_arm'
& $py -B -X utf8 scripts/environments/review_cr12_full_arm_tuning.py "$group/01_c1_screen/attempt_01"
& $py -B -X utf8 scripts/environments/review_cr12_full_arm_tuning.py "$group/02_c1_a2/attempt_01"
```

**推荐 C1，六轴驱动整定结束。** 单机原 r1/t13 A2 已通过，Scanner WORLD 在原精度和速度条件内连续稳定 121 个反馈。定位封存后监督器因累计墙钟的清理预留强制终止进程，资源关闭判定失败，全部 owned 进程已退出。综合处置为 `R8_DRIVE_TUNING_COMPLETE`、`ISOLATED_A2_POSE_VERIFIED`、`READY_FOR_M3N50_REPRESENTATIVE_RETEST`；第二次 App 的监督器状态为 `MILESTONE_STOP`。建议下一次单独授权后使用 C1 回到 MRTA 代表性自然执行。[独立六轴配置](../../../../../../../../scripts/environments/configs/cr12_full_arm_drive_tuned_r8_v1.json)

## 任务与起点

目标是让一台安装在原 Carrier 上的 CR12 在重力下完成 r1/t13 扫描定位。历史 M2-A、R4、R7 在自然执行中依次由 J3、J4、J2 触发保护。R7 的 J2 在 Physics 5098 达到 35.049976 mrad，当时离线静态需求约 102.204 Nm。R6 对完整名义弧的离散采样得到六轴静态需求峰值约 [0.000057, 119.268, 46.145, 7.789, 3.077, 0.0114] Nm。实际驱动力矩和饱和时长仍未知。[R6 负载分析与短时 Native 保持](../20261123/CR12_J4_STIFFNESS_K0_K1_BOUNDED_NATIVE_RESPONSE_REPORT.md) · [R7 自然任务与首错](../20261123/CR12_D1_K1_M3N50_R1_T13_NATIVE_COMPLETION_REPORT.md)

## 4.5 工具与实际复用

本机 Isaac Sim 4.5 的 `exts/isaacsim.robot_setup.gain_tuner/config/extension.toml` 声明 2.0.3。兼容扩展 `extsDeprecated/omni.isaac.gain_tuner` 为 2.0.2。本机 `gains_tuner.py` 提供 `setup(articulation_path)`、`initialize_gains_test`、`update_gains_test`、逐 DOF 目标/反馈数组及误差计算。完整测试器会建立 SingleArticulation、初始化关节状态并分发 ArticulationAction；独立增益写入路径还可保存 USD。它的接口没有项目 Carrier、支撑接触、A2 命令事务或 PoseMonitor 的合同。完整官方测试器对 mounted CR12 的端到端兼容性未验证。[本机 4.5 官方实现](C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/exts/isaacsim.robot_setup.gain_tuner/isaacsim/robot_setup/gain_tuner/gains_tuner.py)

T3 从安装源码原样提取并执行 `GainTuner.get_sinusoidal_joint_commands` 的函数体，调用它返回的位置和速度函数。用预定任务区间提供中点与幅值，采用同一个 R6 Native view 下发并读回双目标。此函数产生以任务中点为中心的余弦位置及对应正弦速度。这样只复用真实轨迹生成代码，物理接触、六轴映射、最大力矩、最大速度及重力仍由原场景负责。T2 是项目侧平滑单轴测试。T4 使用项目实际控制代码，单独考核真实 Scanner WORLD 反馈。没有 GUI 自动操作或新依赖。

指定的两个 4.5 在线入口本轮均返回 HTTP 404，版本接口判断使用本机安装源码及随附文档。5.1 文档只用于对照多轴分组、连续正弦和测试结束保持的方法。社区中关于带载静差、增益过高导致响应变差及规划与驱动误差应分开测量的经验，只作为试验设计线索。Issue #2614 是其他机械臂的调参问题，本轮参数来自 CR12 自身证据。[4.5 Robot Setup](https://docs.isaacsim.omniverse.nvidia.com/4.5.0/robot_setup/index.html) · [4.5 Editor Tools](https://docs.isaacsim.omniverse.nvidia.com/4.5.0/robot_setup/editing_tools.html) · [5.1 Gain Tuner](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/robot_setup/ext_isaacsim_robot_setup_gain_tuner.html) · [5.1 Joint Tuning](https://docs.isaacsim.omniverse.nvidia.com/5.1.0/robot_setup_tutorials/joint_tuning.html) · [Position is not correct](https://forums.developer.nvidia.com/t/position-is-not-correct-in-isaac-sim/228529) · [Imprecise control via RMPflow](https://forums.developer.nvidia.com/t/imprecise-control-via-rmpflow/253139) · [Isaac Lab #2614](https://github.com/isaac-sim/IsaacLab/issues/2614)

## 初态、物理和控制

C1 的 maxForce 从 R7 的 [20,100,48.5,10,10,5] 调为 [20,150,60,10,10,5] Nm。相对离线峰值，J2/J3 分别多出约 30.73/13.86 Nm 名义余量。基线 Kp 为 [200,4000,2000,300,1000,150] Nm/rad，Kd 为 [20,550,166,12,37,7] Nm·s/rad，C1 全部沿用。各候选均使用 S0、I0、原 AGV 与固定安装、原碰撞、原关节限位、0.2 rad/s 速度限制、重力、GPU Dynamics、GPU broadphase、TGS 及 120 Hz。匿名 session layer 在 PLAY 前覆盖 force drive。USD 的每度刚度/阻尼等于每弧度数值乘 π/180，Native PhysX 按命名 DOF 的索引以弧度制重新读回。每个 App 的 `result.json` 保存场景准入，`probe_trace.jsonl` 含原始参数与身份。

各工况预先取 R6 名义弧的首尾及 |τ₂|、|τ₃|、|τ₄| 峰值（命令 5328、4368、4488）。另外保留 R6 Physics 4849 的 q 与原混合目标作近似对照。R8 采用 R7 接管 root 与停车 Carrier，故 4849 工况的 base 初态和接触求解器历史与 R6 略异。短测在同一 App 内进行，切换时恢复 root、q、零速度和当前目标，再按真实时钟积分。各工况都有第 0 行，接触求解器并未逐工况重新启动。T4 单独启动 fresh App，取 R7 到站 q/root、停车 Carrier 及零初速度。进入 A2 时用本次真实读回的 q/dq/root 与 link_6 建立 ActualStartReference，保留原 WORLD goal 和 endpoint seed。接下来仅通过 Native position/velocity targets 作用于物理系统。

## C1 受控保持与动态响应

位置误差为实际值减同期有效目标。表中尾段取最后 120 个样本。每个高负载构型均保持 4 s，R6 对照为 6 s。所有工况被监测的禁碰对最大力均为 0 N，最大 root–Carrier 平移差 9.76 µm。

T3 的第二个完整周期可用于区分初始加载瞬变与周期跟踪。J2/J3 的指令峰峰值分别为 24.00/28.00 mrad，同周期实测为 25.56/29.11 mrad，速度误差 RMS 为 0.00846/0.00558 rad/s。J4 的指令峰峰值仅 0.10 mrad，实测 1.09 mrad。

| 工况 | J2 峰值绝对误差 mrad | J2 RMS mrad | J2/J3/J4 尾段平均误差 mrad |
|---|---:|---:|---|
| 到站 | 1.06 | 0.95 | 1.0 / 2.3 / −0.1 |
| J2 负载峰值 | 32.74 | 31.93 | 32.7 / 19.5 / 21.6 |
| J3 负载峰值 | 32.45 | 31.66 | 32.4 / 24.2 / 26.4 |
| J4 负载峰值 | 32.83 | 32.02 | 32.8 / 24.0 / 26.3 |
| 扫描端点 | 26.32 | 25.65 | 26.3 / 4.3 / 1.2 |
| R6 4849 构型 | 29.52 | 28.88 | 29.4 / 23.5 / 24.3 |

R6 对照构型的 J2 六秒位移为 +0.02935 rad，历史两组约 +1.03 rad。C1 高负载保持末秒各轴位置峰峰值最大 0.281 mrad，仍有微动。T2 在 J3 高负载构型令 J2 在 1.5 s 平滑增加 0.04 rad，再保持 1.5 s。由受控初态至实测末秒均值的 90% 用时 1.033 s，超过该末值的峰值为 0.280 mrad；该响应包括初始加载建立的静差。T3 中 J2/J3/J4 正弦幅值各为 0.012/0.014/0.00005 rad，周期 2 s，运行两周期再保持 1 s。J4 主激励很小，观察主要反映耦合响应。T3 三轴全段位置 RMS 为 31.99/24.04/26.18 mrad，末秒六轴位置变化范围最大 0.692 mrad。完整六轴 RMS、速度误差及 WORLD 位姿见逐步证据。[C1 六轴统计](../../../../../../../../logs/scan_assignment/20261124_cr12_phys_r8_full_arm/01_c1_screen/attempt_01/r8_response.json) · [C1 原生反馈压缩流](../../../../../../../../logs/scan_assignment/20261124_cr12_phys_r8_full_arm/01_c1_screen/attempt_01/r8_feedback.jsonl.gz)

