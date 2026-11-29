# M2-B · C1 驱动下的 M3/N50 代表性 Native 扫描任务

**r1/t13 未完成。业务分类为 `NATIVE_EXECUTION_BLOCKED / PREFIX_ONLY`，资源分类为 `CLOSEOUT_PARTIAL`。** 三机自然执行越过三个历史命令拒绝边界。Physics 7090 的 A2 反馈返回后，当前回调在原 5 秒交接期限内仍持有 owner，触发 `M2_HANDOFF_NOT_ESTABLISHED`。Scanner 仍在定位，完成计数 0/50。

## 实验身份与输入差异

2026-11-24 开始，分支 `main`，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，领先本地 `origin/main` 五个提交。开发前无已跟踪文件改动、无未跟踪文件，暂存区为空。运行时六个源码或测试文件的工作树状态列在 fresh prepared 的 `worktree_status` 中。126 项直接输入与 32 项资产通过运行前 SHA-256 核对。新 prepared 的 SHA-256 为 `535ee633bc708261d2e93dd3a4704eb5a4627ab2267be13fcfdfd78a838523d2`。[新冻结输入](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/preflight/prepared.json) · [实际子进程输入](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/pilot.json)

| 项目 | 原代表性输入与 M2-B 逐字段对照 |
|---|---|
| 规模和 Claim | Actual 3/50、Capacity 10/300，唯一 Pair r1/t13，r0/r2 仅可 NO_CLAIM。外部 nearest。|
| 场景与任务 | 相同 Layout-B、50 个有序视点、原工作件、初态、资产摘要。taskset SHA-256 为 `5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e`。|
| 停车与目标 | WORLD Station xyzyaw 为 [−4.96794619044, −0.0752325719, 0.053, 0]。完整 Pair 含原六轴 endpoint seed，WORLD goal 摘要 `79a44bdf56b840c3f48eb2273f0ef5a0a177189fe7d0b91341ef307a170845ca`。|
| A2 与 Camera | 原 `layout_b_training_a2_v1`、0.035 rad 保护、PoseMonitor、imaging 和 mount。实际停车后用 Native 反馈构造 segment。|
| 预算 | H=11520，960 个 D12，单请求 16200 s，PLAY 18245 s，owned tree 18975 s，closing 60 s，fixed-5s active scope。启动前 E 盘可用约 72.3 GiB。|
| 物理差异 | 只在 r1 匿名 session layer 写入 J2/J3 maxForce 和 J4 Kp。S0/I0、原 PD 来源、URDF、共享 USD、质量、COM、惯量沿用原场景。|
| 凭据与代码 | 新 HEAD、实验组、源摘要和独立 C1 身份。准备器从代码区读取代表性资产索引及 R8 参数。原 M2-A 参考仅供离线差异对照。|

## 三机驱动与物理身份

C1 的唯一数值来源为版本化 R8 JSON，SHA-256 为 `40a8e518adc5dc259306e3363ea9a7e31f21a5ed502cdaf3aba6938c5c492bb4`。实验类直接继承原代表性合同。M2-B 分支排除 D1/R7 实验标记，并保留原三机 adapter 的完整参数准入。[C1 来源](../../../../../../../../scripts/environments/configs/cr12_full_arm_drive_tuned_r8_v1.json) · [原 PD](../../../../../../../../scripts/environments/configs/cr12_pd_runtime_reference_v1.json)

| Native 初始化 | maxForce，Nm | Kp，Nm/rad | Kd，Nm·s/rad |
|---|---|---|---|
| r0 · baseline | 20, 60, 30, 10, 10, 5 | 200, 4000, 2000, 200, 1000, 150 | 20, 550, 166, 12, 37, 7 |
| r1 · C1 | 20, 150, 60, 10, 10, 5 | 200, 4000, 2000, 300, 1000, 150 | 20, 550, 166, 12, 37, 7 |
| r2 · baseline | 20, 60, 30, 10, 10, 5 | 200, 4000, 2000, 200, 1000, 150 | 20, 550, 166, 12, 37, 7 |

三机六轴最大速度实测均为 0.20000000298 rad/s。PLAY 前 r1 J4 的 USD 刚度从 3.49065852 变为 5.23598766 Nm/degree。三条属性均由同一匿名 session 层提供。仿真使用 Isaac Sim 4.5.0.0、headless D3D12 和 NumPy 张量前端。建场读回 GPU Dynamics、GPU Broadphase、TGS、120 Hz、重力 9.81000042 m/s²；scene 和 geometry admission 均通过。

## 源码与定向验证

改动包括显式 C1 选择与 fresh prepare、r1-only Session Layer、阶段 getter、流式独立审阅和三机 Stage 回归。代表性启动入口、Carrier、A2、相机、Resolver、Authority、Reward 与 HAPPO 源码沿用当前 HEAD。7 项定向 CPU 测试通过，覆盖原 R4 接管、R7 USD、无历史数据准备，以及新 C1 真实 Stage 和启动消费者。CPU 比较全部关节和惯性属性，恰有三处变化，根层内容逐字一致。[C1 接入](../../../../../../../../scripts/environments/_cr12_m2_b_c1.py) · [C1 审阅器](../../../../../../../../scripts/environments/_cr12_m2_b_c1_review.py) · [三机回归](../../../../../../../../source/isaaclab_tasks/test/test_cr12_m2_b_c1.py)

## 从 Claim 到实际 A2 接管

初次 nearest proposal、decoded proposal 和 Resolver effective 均为 `[-1,13,-1]`，实际动作 ID 为 `[50,13,50]`。Resolver 仅选中 r1，Authority 生成 claim token 0，store version 从 1 变为 2。同一 run 下的 goal 与 capture 身份分别以 `e0_r1_t13_claim0_goal`、`e0_r1_t13_claim0_capture` 结尾。r0/r2 保留三机 Native 采样与接触检查，均未取得任务。

Physics 2 开始运输，r1 的 903 个 Carrier target 均返回，随后完成 120 个停车观察区间。Physics 1025（8.541667112 s）以当前 Native 状态构建 A2，实际得到关节弧 8528 步、bridge 120 步、定位总额度 9248 步。接管和首次提交前各做一次原生驱动读回，J2/J3 maxForce 均为 150/60 Nm，J4 Kp 均为 300 Nm/rad。首错时取用最后已验证的驱动身份及后续写入事件审阅。Physics 7090 有实际位置和速度目标读回，当钟没有新的驱动参数 getter。完整同钟 C1 持续性在该点保留此证据限制。

| 历史首错 | 本轮 Physics | A2 命令 | 该轴 candidate − actual，mrad | 结果 |
|---|---:|---:|---:|---|
| M2-A · J3 | 4029 | 3005 | −16.652495 | 已提交 |
| R4 · J4 | 4849 | 3825 | −23.345638 | 已提交 |
| R7 · J2 | 5098 | 4074 | −29.856503 | 已提交 |

独立审阅逐条配对同钟六轴实测 q 与已提交目标，得到截至 #6065 的最大绝对间距。J2 峰值出现在 Physics 6017，距原 35 mrad 边界尚余 2.219949 mrad。#6066 单独计入未提交候选。R8 完整隔离 A2 的峰值仅作对照，本轮自然运行止于不同进度。

| | J1 | J2 | J3 | J4 | J5 | J6 |
|---|---:|---:|---:|---:|---:|---:|
| 本轮已提交峰值，mrad | 1.340127 | 32.780051 | 23.644805 | 25.791899 | 3.610849 | 0.239663 |
| 峰值 Physics | 3105 | 6017 | 5376 | 5520 | 6091 | 1025 |
| 对应命令 | 2081 | 4993 | 4352 | 4496 | 5067 | 1 |

## 首错与 Scanner WORLD

在 Physics 7090（59.083336415 s），原 handoff 的等待区间为 monotonic 521451.140 至 521456.140 s。到期时 `current_source=true`、pending=0、时钟一致；owner 7090 仍占用，最近已发布的 release 是 7089。缺项为 owner_absent、owner_lock_free、legacy_not_busy、release_clock、callback_outer、accepted_exit_sequence。该回调从进入到 capture 完成耗时约 4.203 s，之后完成区间记录，owner 至 521456.796 s 才释放，晚于期限约 0.656 s。具体哪个底层调用或系统资源造成延迟仍为 UNKNOWN。[首错、原生目标和时序](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/m2_b_failure_boundary.json)

最后已提交的是 Physics 7089 的 #6065。7090 的六轴原生 active q/v 与它一致，#6065 取得反馈；#6066 仅有 proposal 和 prediction，随后停止。其六轴 candidate − actual 为 [−0.089292, −30.414701, −14.102221, −14.768419, −3.506899, −0.122309] mrad。首错时 q/dq、active q/v、未提交的 q/v 和完整 Scanner WORLD 矩阵保存在上述紧凑文件。

按最后测得 Scanner WORLD 与冻结目标矩阵重算，位置误差 **280.157895 mm**，姿态误差 **6.718789°**，最大绝对关节速度 **0.05036927 rad/s**。PoseMonitor 为 RUNNING，稳定计数 0、跨度 0 s，仍在名义关节弧中。原条件为 2 mm、0.25° 和 0.01 rad/s。

## Camera、Authority 与 D12

请求获得 capture ID，业务 ON、fresh RGBA、采集后 OFF、custody、PNG、Authority Complete、exact delivery、Camera/Adapter 退役、完成后下一 OPEN 均未到达。r1 仍持有 t13，其余 49 项未领取，0 项完成。590 个完整 D12 各有 Δτ=0.1 s、ΔN=0、reward=−0.0004，累计 −0.236；末个完整槽结束于 Physics 7082。其后 8 个区间未产生下一笔 D12 奖励。无正完成奖励、无 terminal ACK、无第二任务。nearest 证据只支持执行验证，HAPPO 样本、训练更新和新 checkpoint 均为 0。[独立奖励账本](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/episode_000/nearest_reward.jsonl)

## 运行与资源收尾

1 次 App，构造耗时 14.559 s，7090 个 Physics 步，owned-tree 墙钟 **7179.234 s（1 小时 59 分 39 秒）**。原始 Journal 共 **6,303,556,820 字节**。首错后停止意图、probe 写入返回、Timeline stop 调用返回、STOPPED 事件均有记录；源回调的 source_cleanup 字段为 OBSERVED。封存时刻的 `physical_stop=STOP_UNCONFIRMED` 与随后入口记录的 STOPPED 分属不同时点。

主清理路径的 private source cleanup 为 NOT_EXECUTED，actual_attempt=false。Camera release 记录为 `NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE`，`actual_attempted=false`。可核对最终结果写入返回和已落盘 Journal 前缀；独立的日志对象 close 返回凭据缺失。App.close 有实际调用，返回为 `NOT_OBSERVED`。owned PID 18376 退出码 0，未强制回收，剩余 PID 为空。监督器的业务结果为失败。无重试。[原始 Journal](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/episode_000/probe_trace.jsonl) · [入口时序](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/episode_000/entry_trace.jsonl) · [App 状态](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/native.json) · [owned-job 收据](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/owner.json)

## 独立审阅与下一步

原 M2-A 审阅入口与本轮 C1 sink 单遍解码 **1,289,768 行**，耗时 **2299.906 s**，审阅中 Native 操作 0。完整文件 SHA-256 为 `258b09994e0aa2a012887b907cf296b382553e2d24bd103f98f07626ca9f3343`。文件完整性、Physics、Native、业务、handoff 与 C1 证据均通过前缀审阅，最后有效 source 边界为 7090。分层结果为 RAW_PREFIX=PASS、INDEPENDENT_SEMANTICS=PREFIX_ONLY、PHYSICAL_STOP=STOP_UNCONFIRMED。业务完成审阅标志为 false。[独立审阅 JSON](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_c1_r1_t13/attempt_01/m2_b_independent_review.json)

三台 articulation 路径依次为 `/World/CR12_0/agv`、`/World/CR12_1/agv`、`/World/CR12_2/agv`，DOF 为 joint_1 到 joint_6，顺序索引 0–5。独立 JSON 的 `raw.representative.c1.children` 和 `.initial` 保存各实例路径、DOF、各刚体质量、COM、完整惯量、关节限位、驱动和速度的 Native 读回。三个实例各自总质量约 82.860366 kg。审阅验证了 session 层与实际 DOF 路径、初始化准入和 Journal #171264、#171271 两次读回；R4 D1 写入事件为 0，禁止的状态写入为 0。冻结输入与本次 episode 实际消费的 preflight 逐字段一致。

**本次尚未取得 M3/N50 首个代表性 Native Complete。** 下一步最小建议是离线对齐 Physics 7089/7090 的 callback、source capture 和 release 时序，定位 7090 的 4.203 s 采样段耗时来自哪里。保留 C1 数值与原 5 s 合同，交 GPT 和用户决定后续实验。本轮 Git 写操作 0，暂存区为空。
