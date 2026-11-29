# M2-B-R2 · 交接预算修订、证据精简与代表性 Native 复测

实验对象为 Layout-B 自然初始化的 M3/N50，Capacity 10/300，外部 nearest 只允许 r1/t13，r0/r2 继续参加原生采样、接触和几何检查。三项实施完成。r1 在 Physics 9793 通过原 PoseMonitor，到 9836 在 WAITING_DATA 状态触及原 ACTIVE_CAPTURE 截止。代表性业务为 PREFIX_ONLY，单遍审阅验证有效前缀，资源为 CLOSEOUT_PARTIAL。

## 冻结输入与执行身份

2026-11-24，分支 `main`，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，领先本地 origin/main 五个提交。起始暂存区为空。保留上一轮 3 个代表性/runtime/review 已跟踪脚本修改、2 份导航修改、3 个 C1 源码/测试和两份未跟踪历史报告。启动时的完整工作树清单见 prepared。此次新建独立组，启动前可用 80,726,028,288 B，未发现冲突的 App。130 个直接输入和 32 项资产通过 SHA-256 核对。prepared 文件 SHA-256 为 `686be90903ad1b47f36c91f2d927d44e24ba46d11f2f95cd4a581f4d0165a09f`。[冻结清单](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/preflight/prepared.json) · [实际 supervisor 输入](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/attempt_01/pilot.json)

与原 M2-B prepared 逐字段比较，仅 wait_policy、normal_watchdog_s、evidence_revision、run_group、direct_input_sha256 和 worktree_status 有差异。原预算 H=11520、完整 D12=960、单请求 16200 s、PLAY 18245 s、owned 18975 s、closing 60 s。r1 的 C1 六轴 maxForce 为 [20,150,60,10,10,5] Nm，Kp 为 [200,4000,2000,300,1000,150] Nm/rad，Kd 为 [20,550,166,12,37,7] Nm·s/rad，速度上限 0.2 rad/s。r0/r2 使用原 PD。三处 r1 Session Layer 属性、自然停车、原端点 seed、A2 双目标、35 mrad 保护、Camera 外参、质量/COM/惯量、Authority/Reward/HAPPO 配置沿用 M2-B。[C1 配置](../../../../../../../../scripts/environments/configs/cr12_full_arm_drive_tuned_r8_v1.json) · [原代表性报告](M3_N50_M2_B_C1_REPRESENTATIVE_NATIVE_TASK_COMPLETION_REPORT.md)

## 三项实现与证据边界

| 项目 | 生产路径与验证能力 |
|---|---|
| P0 | `fixed_8s_active_scope_v1` 显式冻结，父进程生成环境绑定，子入口、runtime 和 reviewer 验证同一身份。每 outer 沿用原起点和绝对截止，取 W8 与适用活动 scope 的最小剩余量；READY 后再次等 owner 时再裁到原截止。保持 ready-first、owner、source、clock、durable receipt、release、D12 消费和失败锁存。W1 缺省、W5 历史输入、训练默认值沿用。共享 speed-margin、角色关闭与 GUI 的 W5 历史分支不参与本次 Windows owned-job 代表性入口。同步 Native、writer 和 fsync 没有硬抢占保证。|
| 原 5 s 线 | reviewer 从既有 wait-end 统计 READY/TIMEOUT、READY 分位数和 >5 s 的执行阶段，按已核实的 budget 归集裁剪。统计只在离线解码时进行。|
| P1-A | 只对显式 R2 runtime 新构造、已脱离调用者的 JSON 树使用普通行快速路径。标量、字符串键字典、列表/元组及受支持的数值 NumPy 输入在 producer 原本需要的复制过程中规范化。特殊键、特殊对象、object 数组、保留字段、seal 及其他调用者走原路径。writer 锁内保留原 JSON 选项、UTF-8/LF、序号、首行身份、append、短写处理、flush/fsync 和增量 SHA。编码异常和持久化异常沿用原 poison 与最后成功前缀。|
| P1-B | 完整运行 `validate_team_candidates`，每台机器人均保留实际、中点、终点局部检查，三机三个 pair 共 27 个混合构型，每组 121 对形状。实际和候选两次调用各自执行。仅完整 PASS 投影 result 的状态、检查数、形状数、evidence_kind、physics_operations；原 clock、phase、q_commands、carrier_poses、owner/accepted sequence 仍在。非 PASS 或结构不完整保留 full，计算抛错沿原调用链传递。|
| 独立几何审阅 | full 保留 `FULL_RESULT_EQUALITY`。compact 根据 frozen 选择，从保存的原生 source、独立加载的模型和当前候选重新计算完整几何，再比摘要，能力为 `INDEPENDENT_GEOMETRY_RECOMPUTATION_AND_SUMMARY_MATCH`。成功事件内未持久化 producer 的 local/cross 中间矩阵，无法逐项比对这些矩阵。|

实际变更位于 `scripts/environments/` 下的 `_cr12_failure_closeout_contract.py`、`_cr12_multi_robot_runtime.py`、`_cr12_multi_robot_handoff_review.py`、`_cr12_compact_evidence.py`、`_cr12_multi_robot_scene.py`、`_cr12_multi_robot_numeric_review.py`、`_cr12_multi_robot_review.py`、`_cr12_m2_a_representative.py` 和 `_cr12_m2_b_c1.py`。原 handoff、Carrier 入口、owned supervisor 继续共用。另增加 R2 定向测试并补齐 W5 测试子进程的两个几何依赖源码摘要。[R2 定向测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_m2_b_r2.py)

## 定向 CPU 结果

共 59 项独立测试通过（R2 10、W1/W5 handoff/entry/failed-closeout 24、writer/atomic seal 12、numeric 4、nearest reward 7、C1 2）。W5 fresh reviewer 首次返回 verified=true，但测试发现两个延迟导入的几何模块未进入其开始前哈希清单，补齐后 3 项入口测试和 15 个子用例通过。numeric fixture 的 torch 禁用钩子与奖励测试的真实 torch 导入冲突，分进程后两套通过。覆盖旧 W1/W5、合成时钟 0.2/5.7/8.0 s READY、8 s 未就绪及迟到 release、重复通知、剩余 deadline、active/retired scope、错误身份和原 failed closeout。合成时序不计入 Native 样本。

生产 writer 对旧 Physics 7089 的 176 条真实行，在原序号 1289412–1289587 下写出与旧文件一致的 889,223 B，窗口 SHA-256 为 `3a042c3f5a047995dc866bde076b8e33b89637df946a066ed53c69cd8fc63c3a`；检查了实际前缀、逐次 receipt、首行身份、特殊值/键、可变输入隔离、并发序号和短写/flush/fsync 故障后的 seal。三组交错计时，含 producer 规范化、真实文件和每行 fsync，进程 CPU 中位数从 109.375 降至 62.500 ms，墙钟中位数从 163.506 降至 134.707 ms。Windows 进程 CPU 时钟粒度、文件系统和其他负载均影响小样本。该比较仅覆盖此窗口。旧三机真实 context 与 7089 的两条实际/预测几何记录在有限读取中通过 full 复算及 compact 审阅；另覆盖摘要篡改、输入缺失、错误模式与几何失败。[生产 writer benchmark](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/preflight/writer_benchmark.json)

## 性能对齐口径

历史 7090 为失败步；最后正常 READY 为 7089。旧 Journal 到该 wait-end 恰有 1,289,589 行、6,262,596,812 B；从首次 callback entry 514360.296 到该 READY decision 521450.937 为 7090.641 s。全程历史基准含失败和 seal，为 1,289,768 行、6,303,556,820 B、owned 7179.234 s、reviewer 2299.906 s。历史几何事件 14,178 次，成功行约 153 KB 来自有限采样。原 7089 个 READY 最大 2.828 s，2120 个超过 1 s，7090 超时。未全文重读历史 Journal。[历史计数与有限样本](M3_N50_M2_B_R1_RUNTIME_CRITICAL_PATH_AND_EVIDENCE_SIMPLIFICATION_REVIEW.md)


## Native 业务链与首错

实际 App 采用 Isaac Sim 4.5、Headless/D3D12、GPU Dynamics、GPU Broadphase、TGS、120 Hz 和 NumPy 前端。相机扩展为 isaacsim.sensors.camera-0.2.9。r1/t13 使用同一 run 的 claim token 0，goal/capture 以 `e0_r1_t13_claim0_goal`、`e0_r1_t13_claim0_capture` 结尾。r0/r2 的 requests_started 均为 0。r1 的 903 个运输目标均返回，120 个停车观察区间完成，Physics 1025 从实际停车状态接管。

| 业务环节 | 本次证据 |
|---|---|
| A2 与稳定窗口 | A2 第 8768 个反馈，Physics 9793，sim_time=81.608337590 s，PoseMonitor 返回 POSE_REACHED。实际 Scanner WORLD 位置误差 0.003088 mm，姿态误差 0.000348°，最大绝对关节速度 0.00538019 rad/s。121 个稳定反馈跨 1.000000052 s，原阈值为 2 mm、0.25°、0.01 rad/s。|
| 定位后 | 进入 HOLD_CAPTURE，继续取得 43 个区间反馈。总计 8811 个已提交命令及 8811 个反馈。9836 的最后 hold 样本位置误差 0.002604 mm，姿态误差 0.000148°。|
| Camera 与 Authority | 9836 的 Camera tick 为 WAITING_DATA，r1 graphics_queries=43，封存 artifacts 为空。没有得到同一请求的 fresh RGBA 回执。完成、精确交付、Camera/Adapter 业务双退役及完成后的下一 OPEN 均为 0。|
| D12 与奖励 | 819 个完整 D12，共 9828 个已结算区间，末笔至 Physics 9830。6 个后续区间进入首错前缀。完成增量均为 0，每槽 −0.0004，累计 −0.3276。无 +0.9996 完成奖励。|

**Physics 9836 的首错为 `M2_HANDOFF_NOT_ESTABLISHED`。** 当前 clock 为 81.966670942 s。W8 看门狗仍有 8 s，PLAY 剩余 5569.984 s，ACTIVE_TASK 剩余 3529.156 s，r1 原 ACTIVE_CAPTURE 期限仅余 1.125 s，故选后者。wait 起点 540544.187，deadline 与超时观察同为 540545.312。pending=0、当前 source 和 clock 有效；当前 owner、锁与 legacy busy 尚未释放，已发布的 release 对应 9835，缺当前 release_clock、callback_outer、accepted_exit_sequence。回调进入 540544.156，capture 完成 540544.390，owner 至 540545.343 才释放，晚 0.031 s。失败已锁存。#8811 为 9835 的最后提交，9836 两个 Native getter 的六轴位置/速度目标与其一致；#8812 已产生候选，未提交。Scanner 稳定和本次采集未完成分别保留。底层未产出合格帧的原因 UNKNOWN。[首错、六轴实测/在用/候选、Scanner 与等待预算](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/attempt_01/r2_failure_boundary.json) · [奖励账本](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/attempt_01/episode_000/nearest_reward.jsonl)

## 同阶段性能比较

对两个 Journal 的 Physics 2、905、1025、7089，定位到同一 `m2_callback_released` 的实际字节结束位置、序号和 callback 的 owner_released_at_s。下表使用相邻端点差，因此排除 Physics 2 之前的初始化。旧文件的四个端点含定位探读总共读取 22,966,333 B。新文件只对端点做有限核对，完整语义审阅单独使用一次流式解码。

| 相同阶段及 Physics | 步数 | 两次行数 | 旧 → 新逻辑字节 | 减幅 | 旧 → 新 owner release 间隔墙钟 |
|---|---:|---:|---:|---:|---:|
| 运输 (2, 905] | 903 | 151,183 | 736,823,316 → 473,845,551 | 35.69% | 669.610 → 668.766 s |
| 停车观察 (905, 1025] | 120 | 19,609 | 97,188,067 → 62,442,914 | 35.75% | 143.125 → 87.218 s |
| 共同 A2 前缀 (1025, 7089] | 6064 | 1,118,337 | 5,422,908,639 → 3,635,966,733 | 32.95% | 6275.359 → 7499.375 s |
| Camera / HOLD_CAPTURE | 新 43 | 旧未进入 | 只报告新组 | — | 旧无对应区间 |
| 完成后业务收尾 | 0 | — | 两组均未 Complete | — | 无可比区间 |

逻辑字节的减少来自成功几何表示。普通行逐字节等价，实际几何仍完整运行，每行 fsync 次数沿用原 writer。墙钟表现随阶段不同。单次联合运行无法分离序列化、磁盘持久化、Native、调度等因素的因果贡献。

## W8、写入量与审阅成本

9836 个 outer 的配置都交叉绑定到实际 W8。最小期限 9831 次来自正常 watchdog，5 次来自 ACTIVE_CAPTURE；后者包含终止的那一次。其他活动 scope 未成为最小项，本次没有已退役 Camera scope。READY 共 9835，TIMEOUT 共 1。READY 的中位数 1.078 s、P95 2.110 s、P99 2.547 s、最大 3.609 s。5788 次超过 1 s，超过原 5 s 的次数为 0/9835（0%，各阶段均为 0）。旧运行亦无超过 5 s 的 READY。实际 Native 证实了 W8 配置及活动期限裁剪，5–8 s 的正常迟到交接证据来自 CPU 合成时钟。

| 本次 r1 阶段 | 区间数 | callback entry→source capture 平均 | callback entry→owner release 平均 |
|---|---:|---:|---:|
| ROUTE | 903 | 0.232 s | 0.639 s |
| OBSERVE | 120 | 0.233 s | 0.633 s |
| ARM_POSITIONING | 8768 | 0.482 s | 1.227 s |
| HOLD_CAPTURE | 43 | 0.237 s | 1.289 s |

从文件开头到 **7089 READY**，两组均为 1,289,589 行，旧 6,262,596,812 B，新 4,177,642,498 B，减少 **2,084,954,314 B（33.29%）**。首次 callback entry 到该 READY 的墙钟从 7090.641 s 增至 8259.781 s，增加 **1169.140 s（16.49%）**。两组任务步骤与候选轨迹在该边界可对齐；运行环境的瞬时负载没有配对观测。单项 Native 性能归因仍为 UNKNOWN。

本次全程 9836 Physics，仿真时长 81.966670942 s，owned 墙钟 **12,763.750 s（3 h 32 min 43.750 s）**。Journal 共 **1,796,228 行、5,898,170,161 B**，平均每步 182.62 行、599,651 B，每行对应一次原同步 writer 追加。成功共同几何 **19,670 行、16,628,513 B，平均 845.37 B/行**。同一 source 上实际和候选检查分别保留，首错步按实际完成的工作计数。整份新文件比旧失败文件少 405,386,659 B（6.43%）；两者结束步分别为 9836 和 7090，全文件该比例只说明占用差异。

## 独立验证与关闭分类

- **实施** `M2_B_R2_IMPLEMENTATION_COMPLETE`。真实 scene、C1 的 USD/三机 getter 准入、停车接管、首次提交前和 POSE_REACHED 三个读回点均通过。r1 六轴已提交目标与同钟实测的最大间距为 [1.340127, 32.780051, 23.644805, 25.791899, 3.610849, 0.239663] mrad。r0/r2 关节命令数为 0。
- **业务** `PREFIX_ONLY`，A2/Scanner 已验证，业务 Camera ON 有 1 次，43 次 graphics 查询，opportunity_consumptions=0，fresh RGBA、成功 OFF readback、Authority Complete、exact delivery、业务退役、完成后的 OPEN 均为 0。初始化 OFF 有独立事实。当前代表性任务未完成，全场 0/50。
- **证据** 新 Journal 由独立进程完整解码一遍，耗时 **1965.656 s（32 min 45.656 s）**，旧 reviewer 为 2299.906 s，终止阶段和数据规模不同。全文件 SHA-256 为 `89cb97a155fd875f6d13efa7d70106737867c25b62baa754317a760c6a30ad42`。传输、序号、sealed prefix、父子预算绑定、数值复算、业务和 handoff 的有效前缀均通过。独立语义 verified=true、complete=false；19,670 条成功几何均通过独立计算与摘要比对。没有为不同消费者重复全文解码；另按回执读取终止边界 164 行/596,594 B，提取同钟命令与 Camera 状态。[独立单遍审阅](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/attempt_01/m2_b_independent_review.json)
- **资源** `CLOSEOUT_PARTIAL`。Timeline stop 已请求且返回（540574.765），STOPPED 事件在 540590.390 观测到。清理资格采样早于 STOPPED，业务 Camera 设备 release 的 actual_attempt=false，private source exit cleanup 为 NOT_EXECUTED；顶层 source_cleanup 标签不能替代这两个操作回执。Journal 记录一个有效 seal。App.close 于 540589.296 实际调用，返回未获观测。Windows owned-job 记录子进程 exit_code=0、forced=false、remaining=[]；代表性 supervisor 退出码为 1，离线审阅器退出码为 0。收尾后再次检查无本次 Python/Kit App 进程残留。物理停止仍为 `STOP_UNCONFIRMED`。[owner](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/attempt_01/owner.json) · [Native 状态](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/attempt_01/native.json) · [关闭标记](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/attempt_01/episode_000/entry_trace.jsonl)

本轮 App 启动 1 次，重试 0 次，训练、on-policy 样本、更新和新 checkpoint 均为 0。Git 仅读取，暂存区为空，未提交或推送。建议下一步仅离线核对原 43 次 graphics 查询的 frame/时钟与首个合格采集机会的条件，解释 WAITING_DATA 的直接缺项，再决定是否需要新的 Native 授权。现有证据支持保留 C1、W8 和原 60 s capture 预算。
