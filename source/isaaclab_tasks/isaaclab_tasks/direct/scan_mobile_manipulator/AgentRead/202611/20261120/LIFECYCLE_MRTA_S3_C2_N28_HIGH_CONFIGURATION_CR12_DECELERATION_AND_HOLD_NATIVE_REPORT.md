# S3-C2-N28 — 单 CR12 高构型撤速与保持：首回调接口失败，唯一 Native 已结束

归档：2026-11-20。工作区：`E:\Project\IsaacLab_HARL`。状态：**E / HIGH_CONFIGURATION_NOT_REACHED；未取得高构型响应证据。停止等待 GPT 独立审阅。**

## 1. 主要结果与判定

唯一 App 已使用，所属资源墙钟 **25.187 s / 1800 s**，PLAY **0.140 s**；完成 **2 / 5000 Physics**。Physics1 成功创建单台 mounted CR12 并保存一次真实 source，随后因记录回执接口不匹配抛出 `TypeError: 'int' object is not subscriptable`；Physics2 是停止 drain，没有新的控制提交。运行未超时、未强制终止、没有第二 App。

| 目标 | 本轮真实 Native 结果 |
|---|---|
| 原 r1 运输 | 未开始，carrier targets=0；路线尚未从本次 Native B0/A0/M0 编译 |
| 原 task29 定位接管 | 未发生，session=null |
| 原定位 local2925 | 0，未到达 |
| 平滑撤速120 | 0，未开始 |
| 固定位置保持240 | 0，未开始 |
| 完整诊断实验 | false；不能称为高构型保持阴性结果 |
| N21 机制假设 | 本轮没有新增支持或反驳证据 |

这是**新入口实现错误及 CPU 接口覆盖不足**，不是 CR12 驱动、重力、DIVERGENCE、IK 或 task29 可行性结论。当前新增入口保持冻结的失败版本，**尚不可作为可运行交付入口**。后续需要单独修复；本轮不修复后继续、不补跑。

## 2. 实验目的、输入与隔离差异

目的继承 [N27 重力分析](LIFECYCLE_MRTA_S3_C2_N27_CONFIGURATION_DEPENDENT_GRAVITY_TORQUE_ANALYSIS_REPORT.md)：N21 r1 在 Physics3950 的 joint_3 模型重力作用力矩约 +30.174245 Nm，随后增长至 Physics4018 的 +31.949487 Nm；拟通过真实运动前缀、撤速和保持区分持续运动与保持响应。模型力矩不是实测 drive torque。

仅建立 `/World/CR12`（7 rigid bodies、6 DOF、floating articulation）及 `/World/CR12Carrier`；保留原 mount、10 个 robot collider、self/ground/carrier 物理形状与适用检查。未建立另外两台机器人、N50 工件或任务 Camera。与 M3 的接触环境和几何约束不同，不能据此排除原工件接触影响。

输入取正式 `layout-b-m3n50-controlled-long27000` scenario，原身份仅用于获取 r1/task29 目标与控制配置，未建立 MRTA 分配事件。该 selection 的 long-wall 元数据不改变本轮独立的1800秒/5000步上限。

- 原 r1 author AGV：`(-4.72893981915084, -0.08516060375725922, 0.053, yaw=0)`。
- 正式精确 task29 站位：`[-4.853123606282808, -0.0620021737085206, 0.053, 0.0]`；从配置读取，没有采用显示舍入值执行。
- 原 N50 task29 Scanner world goal 来自正式 scenario 与已有 Camera/Scanner/EE 变换链；完整矩阵和 scenario 身份保存在 [本次 preflight](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/attempt_01/preflight.json) 的 `scanner_goal/scenario_identity`。
- 实际 root 从本次 Native source 读取；没有注入 N21 q/dq、强制归零、actual=previous 或根部 world-fixed 改造。
- 实现拟由新鲜 Native B0/A0/M0 调用原轨迹编译器，保留120到站观察；本次首错先于编译，**实际 Native 路线数量与预计 Physics 尚未产生**。CPU 自然几何 fixture 编译903targets，总计划4311（含1drain），仅作启动前预算估算。

## 3. 模型、物理与来源事实

实际 Stage 为 `anon:000001E573880950:World1.usd`，stage_id=9223006，scene=`/World/physicsScene`，play generation=1。原 `fixed_lift0_v1` 资产、URDF 与安装源均由本次冻结身份核对；单实例 Native articulation count=1，NumPy Tensor CPU frontend、GPU dynamics/broadphase、TGS、120Hz、原 solver8/2 保持。Stage gravity=9.8100004196167，方向 `[0,0,-1]`，各 body disableGravity=false。

六轴 Native 参数：

| 参数 | joint1→joint6 |
|---|---|
| Kp | 200, 4000, 2000, 200, 1000, 150 |
| Kd | 20, 550, 166, 12, 37, 7 |
| maxForce / Nm | 20, 60, 30, 10, 10, 5 |
| maxVelocity / rad/s | 全部约0.200000003 |
| friction / armature | 全部0 / 全部0 |

Native质量/COM逐值与N27保存的N21 r1来源一致，总质量82.8603663444519 kg。关节 limits 仍来自 Native 原读回，command margin=.02 rad、actual hard-limit allowance=.001 rad、actual速度=.25 rad/s、命令速度=.15 rad/s、相邻命令=.00125 rad、command−actual=.035 rad均未修改。

这次已达到初始化与 source 读取，但错误发生在本次 `capture_drive_targets/read_contacts/current_geometry` 调用之前。不能将预播放场景检查、CPU定点几何或代码中保留的检查写成本次完整 Native 控制边界全部通过。

## 4. 新增接线与冻结内容

仅新增实验专用文件，既有正式控制、N25/N26模式、MRTA/HAPPO代码和资产没有本轮修改：

- [_cr12_high_configuration_probe.py](../../../../../../../../scripts/environments/_cr12_high_configuration_probe.py)：原单机 owner/source、原运输编译、`HighConfigurationAdapter/Session`、原 reference/命令端口及有限撤速目标。
- [run_cr12_high_configuration_probe.py](../../../../../../../../scripts/environments/run_cr12_high_configuration_probe.py)：原GUI/DX12构造链、单实例场景、原 target setter/readback/commit、原几何检查、N18静态场景复用。
- [_cr12_high_configuration_supervision.py](../../../../../../../../scripts/environments/_cr12_high_configuration_supervision.py) 与 [supervise_cr12_high_configuration_probe.py](../../../../../../../../scripts/environments/supervise_cr12_high_configuration_probe.py)：复用Windows Job监督器和N26尾部资格false字段，新增当前短记录审阅器；没有第二进程框架或Physics watchdog。
- [定向 CPU 测试](../../../../../../test/test_cr12_high_configuration_probe.py)：数学、调用边界、有限结束、source异常、观测开关及监督器兼容测试。

预定控制逻辑：原 `actual_start_ff_previous_reference_dls_v1` 从本次实际状态接管；在成功完成 local feedback2925、无pending/candidate时，采用最后已提交并读回一致的六轴 q_start/v_start。

```text
w(k) = (1 + cos(pi*k/120))/2, k=1..120
q(k) = float32(q_start + (1/120)*float64_cumulative_sum(v_start*w))
v(k) = float32((float64(q(k))-float64(q(k-1)))/(1/120))
hold: 240 intervals of q(120), v=0
```

撤速/保持沿用原数值与单机物理检查；不再使用失去扫描目标适用对象的Scanner参考DIVERGENCE/任务到位条件。该区分只在N28显式实验版本，不改变正式M3控制。上述链路仅有CPU证据，Native未执行至此。

## 5. CPU 准备、首错及遗漏归因

启动前完成：N28六项测试（191.214s）、N25/N26十项相关回归（14.896s）、core USD单机场景检查、5项历史实际构型/假想撤速的定点几何检查，以及1027合成边界/903运输提交/3关节提交的审阅器消费测试。完整synthetic fixture走完4310边界与3285提交，local2925→120→240计数正确；**synthetic plant不是Native响应保证**。

准备阶段修复了真实source/admission记录名称、N18静态场景复用遗漏，以及单机未像N15一样显式传入 `motion_for(profile, scenario=...)` 导致落回 initial-anchor profile的问题。仅转接原scenario选择，未放宽原控制条件。缺少复用时停止了一次过慢的CPU测试；这些均发生在App前。

**本次 Native 首错**：

1. [run_cr12_carrier_transfer.py](../../../../../../../../scripts/environments/run_cr12_carrier_transfer.py) 的 `_write_runtime_evidence` 对单机分支调用 `journal.write(row)`。
2. [_cr12_carrier_reference_runtime.py](../../../../../../../../scripts/environments/_cr12_carrier_reference_runtime.py) 的 `DurableJournal.write` 返回整数 `journal_sequence`。
3. N28 `_callback` 在 source 已持久化后使用 `record['last_sequence']`，误将整数当作M3 compact回执字典。首个 source 记录的真实 journal_sequence=28，随后抛错，原停止链立即封存。
4. 预运行 fixture 的 `sink` 返回 `dict(last_sequence=...)`，继承了不适用的团队回执形状，因此完整CPU调用测试及审阅器CPU测试均漏掉该接口差异。它们的通过记录保留，但不再被解读为Native入口兼容性已建立。

本轮未修改冻结生产文件。事后使用**真实 DurableJournal + 真实 `_write_runtime_evidence` 单机分支**做一个CPU首边界重现，得到完全相同TypeError、0运输、无session；结果见 [真实记录接口归因](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/repro/journal_interface_failure_cpu.json)。另一个尚未执行的同类位置是 route admission 对 `r['last_sequence']` 的读取，后续必须一起处理。不能通过伪设MULTI_ROBOT_BASELINE来获取字典回执。

## 6. 唯一实际样本、模型重力及不能回答的问题

只有Physics1（Native时间0.008333333767950535s）的一个source样本；Physics2 drain没有第二个完整机器人样本。没有当前command pair读回、有效commit或反馈序列。

| 轴 | actual q / rad | actual dq / rad/s | 模型 tau_gravity_applied / Nm |
|---|---:|---:|---:|
| joint_1 | -0.0000350471 | -0.0058665229 | +0.000000000 |
| joint_2 | -0.0000142681 | -0.0033266987 | +2.173599517 |
| joint_3 | +0.0000308089 | +0.0066490932 | +2.176158711 |
| joint_4 | -0.0000532988 | -0.0072706332 | +0.000111078 |
| joint_5 | +0.0002004033 | +0.0338109285 | +2.176625923 |
| joint_6 | +0.0001642974 | +0.0233964324 | -0.000472066 |

joint_3模型作用力矩 **+2.176158711 Nm**，模型保持补偿 **−2.176158711 Nm**，`abs(tau_hold_3)/30=0.072538624`。这是自然初态负载，远非已到N21 Physics3950高构型的证据。实际q3仅+0.000030808853rad、dq3=+0.006649093237rad/s。

复用N27同一运动学模型与 `sum(Jv.T*m*g)`，采用本次Native q/root及本次质量/COM；未增加Native力矩getter。单样本的独立body角速度投影与dq3差约−4.616e−10rad/s，FK最大位置误差4.27e−7m；这只说明这一帧空间/瞬时关系，不说明跨步关系。

| 分析问题 | 结论 |
|---|---|
| 高构型达到、切换状态、与N21高构型比较 | 未到；没有切换状态 |
| joint_3超前、e_q/e_v变化 | 无已确认active command序列，不能评价 |
| 撤速是否有效、保持是否漂移/振荡 | 未执行 |
| 其他五轴响应相关性 | 仅初始六轴值，无趋势证据 |
| FD−dq及link2→link3相对姿态差分 | 一个样本，不可计算；不能称为未复现 |
| 实际drive torque / saturation | **UNKNOWN / UNKNOWN** |

本轮属于情况E；不判A/B/C/D，不根据模型负载比例或任何PD/projected proxy宣称驱动饱和。不生成曲线图，避免将一个初始样本伪装为响应轨迹。

## 7. 独立短记录审阅与关闭

针对当前约692KB短trace自动执行独立审阅**一次**，缓存于 [independent_high_configuration_review.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/attempt_01/independent_high_configuration_review.json)；未重新运行M3 reviewer或读取/hash N21大raw。

审阅结果 `verified=true, complete=false, errors=[]`，Physics2、carrier0、commit0、derived边界行0。其true只表示现存的冻结身份、单实例初始化和时钟前缀没有触发该审阅器断言，**绝不表示实验通过**。路线、接管、命令/readback、撤速和保持校验分支均未由本次Native覆盖；后续审阅应避免把这个聚合字段脱离计数使用。初始化单样本重力计算属于报告分析，未重跑该缓存审阅。

| 关闭/资源项 | 真实记录 |
|---|---|
| timeline.stop请求/返回 | true / true |
| STOPPED | observed |
| source cleanup / on_shutdown返回 | OBSERVED / true |
| diagnostic flush / file close | 均返回；closed=true；只有配置与关闭记录，无boundary |
| Camera release | NOT_APPLICABLE |
| App.close | supervisor观察到app_close_begin（21.640s）；返回NOT_OBSERVED |
| 持久化entry的app_close_started | false（关闭前快照）；与后续begin标记分别保留，不改写 |
| Native target / Conda exit | 0 / 0 |
| supervisor实际exit | **1**，正常任务失败分类MILESTONE_STOP，非尾部异常 |
| supervisor_errors / 强制终止 | [] / false |
| 所属进程 / 残留 | 全部自然退出 / [] |
| resource_closeout_pass | true；不等于experiment PASS |
| Physical Stop | **STOP_UNCONFIRMED**；不由exit0替代 |

## 8. 命令、复现边界与下一步

在项目根目录使用 `C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B`。本次实际执行命令：

```powershell
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_high_configuration_probe.py -v
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B -m unittest discover -s source/isaaclab_tasks/test -p 'test_cr12_isolated_drive*.py' -v
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B logs/scan_assignment/20261120_s3_c2_n28_high_configuration/repro/check_reviewer.py
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B logs/scan_assignment/20261120_s3_c2_n28_high_configuration/repro/prepare.py
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B scripts/environments/supervise_cr12_high_configuration_probe.py --output logs/scan_assignment/20261120_s3_c2_n28_high_configuration --prepare --preflight-input logs/scan_assignment/20261120_s3_c2_n28_high_configuration/repro/preflight_input.json --attempt 1
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B scripts/environments/supervise_cr12_high_configuration_probe.py --output logs/scan_assignment/20261120_s3_c2_n28_high_configuration --attempt 1
```

最后一条已经消耗唯一App，**不得重跑本attempt**。完整实际Conda/GUI启动argv保存在 [command.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/attempt_01/command.json)；保留`--enable_cameras`是原UI启动链，未创建任务Camera或采集RGBA。

最小下一步建议：单独修复N28两处记录回执消费，直接采用真实单机writer返回的整数序号；让CPU fixture使用真实durable writer，覆盖初始化source、路线admission、接管、首提交及完整阶段边界。先验证接口，再由后续授权决定新run group的Native。不要为此修改控制增益、maxForce、重力、.035、Scanner目标或任务可行性。当前只提出方案，未实施运行后源码修正，等待GPT审阅。

## 9. 保留、约束与交付检查

启动前冻结当前dirty工作树的284项直接输入，并校验既有资产/安装源。Native结束后 `frozen_inputs_unchanged=true, source_config_unchanged=true`。无启动后源码、资产、goal、控制版本、数学、预算、诊断字段或review规则改动。

HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，branch=`main`；index SHA256=`3dbfea261a220e2729ceb26c89610875081fd6283484e84971e57dbbfae6d6bb`，均与启动前相同。1235项相关历史身份保留：1222项已有小文件digest比对，13项仅size/mtime比对；null digest未被重新hash。未删除旧证据，旧导航正文按字节保留，仅前置本轮摘要。

定向CPU、实际单机journal错误重现、源码AST、冻结检查、报告链接、`git diff --check`完成。最终细项见 [final_checks.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/repro/final_checks.json)。N21大型raw读取/hash=0。logs目录依既有规则忽略；报告中的一次性脚本依赖本地证据，fresh clone不自动具备这些实验数据。

约束净增量0：未新增通用硬停止、性能阈值或强制归零；原物理条件不改。Lifecycle Authority、Proposal/Effective Assignment、Resolver/Action Mask/validity、Claim/Continue/Complete/Release/Reassign、Failed Pair、Reward/D12/Collector/HAPPO/N50/正式能力配置无本轮修改。Claim/Authority Complete/Camera receipt/业务transition=0，未伪造任务完成。训练/optimizer/checkpoint/Git写操作=0。C2仍未完成，不进入C3。

## 10. 必要辅助证据

| 检查项 | 位置 | 定位与边界 |
|---|---|---|
| 真实首错、单样本、drain | [probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/attempt_01/probe_trace.jsonl) | source序号28；第一错误Physics1；末尾Physics2与STOPPED cleanup |
| Native状态与参数 | [result.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/attempt_01/result.json) | runtime.first_failure、preplay_drive_evidence、carrier_configuration；关闭前快照 |
| 进程与资源结果 | [supervisor_result.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/attempt_01/supervisor_result.json) | App1/2Physics/25.187s，exit0/0/1，完成性false |
| 一次审阅 | [独立审阅缓存](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/attempt_01/independent_high_configuration_review.json) | verified=true仅现存前缀，complete=false，derived=[] |
| 预运行CPU结果 | [cpu_result.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/repro/cpu_result.json)、[scene_cpu.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/repro/scene_cpu.json) | 合成调用链通过；未覆盖真实journal返回型 |
| 精确接口错误重现 | [journal_interface_failure_cpu.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/repro/journal_interface_failure_cpu.json) | actual writer CPU首边界，不是第二App |
| 单样本重力及归因脚本 | [initial_state_analysis.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/repro/initial_state_analysis.json)、[analyze_failure.py](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/repro/analyze_failure.py) | N27模型复用；无动态/饱和结论；脚本只读已缓存审阅 |
| 历史/源码保留 | [final_checks.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n28_high_configuration/repro/final_checks.json) | HEAD/branch/index、null-safe身份、AST、链接 |
