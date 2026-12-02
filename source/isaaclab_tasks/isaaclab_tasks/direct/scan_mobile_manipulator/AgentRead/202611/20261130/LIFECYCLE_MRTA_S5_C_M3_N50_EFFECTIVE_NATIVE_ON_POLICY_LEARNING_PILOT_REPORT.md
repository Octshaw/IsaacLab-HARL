# S5-C · M3/N50 真实 Native on-policy 学习首试

2026-11-30，北京时间。**S5-C-NATIVE-INITIALIZATION-BLOCKED-BEFORE-FIRST-OPEN**。唯一一次 fresh attempt 于 22:49:13 启动，22:50:03 已留下监督器关闭记录。实际 Headless App 和三台机器人的 Native views 已建立。第一个 Physics post 边界进行工件几何检查时，执行上下文缺少 `_collision_refiner`，训练 Host 因而未获得首个 OPEN。完整 D12、真实 Actor 样本、完成任务、S10 更新和 checkpoint 均为 **0**。Owned wall **48.766 s**。本轮据此结束。[紧凑统计与证据 SHA](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/review.json) · [首错及完整 Native 结果](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/episode_000/result.json) · [监督器退出记录](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/owner.json)

## 实验身份与启动核查

HEAD 为 `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`，main 较本地 origin/main 领先 9 次提交。入场索引为空，工作树保留 S5-B 的未提交源代码、配置、测试，以及 S5-A/B 报告和导航。用户确认 S5-B-GPT-REVIEW-PASS-CLOSED。实际执行身份应结合 pilot.json 中的 40 条直接输入 SHA 记录、5 条资产 SHA 记录与任务实例核对。历史阶段均保持 CLOSED。[冻结 pilot](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/pilot.json) · [S5-B 主报告](LIFECYCLE_MRTA_S5_B_M3_N50_MEASUREMENT_CONSISTENT_TASK_DOMAIN_AND_NATIVE_TRAINING_INTEGRATION_REPORT.md)

| 项目 | 本次冻结值及来源 |
|---|---|
| 执行入口 | 普通 bounded training supervisor，单一 WindowsJob 子进程，E1、M3/N50、capacity M10/N300、fresh、Lightweight、Headless。使用 C:/isaacenvs/isaac45_harl/python.exe，Python 3.10.20；Isaac Lab 来自工作树，HARL 来自该环境的 site-packages。 |
| 学习配置 | Actor/实例 seed 均为 20261130，draw 0；K256 × U8 = 2048 个完整 D12 = 204.8 业务秒。总 LR schedule 24，每次 reviewed update 发布完整优化代。H=60000 个业务 Physics intervals，即 500 业务秒 / 5000 个 D12；Physics 120 Hz、D12=12。奖励为 ΔN_complete − 0.004 × Δτ_seconds。 |
| 配置变更 | 保留 S5-B 的 training.json。新增 s5_c_u8.json，调整更新数、保存间隔及 owned 软计划。在原配置工厂添加可选 owned_wall_plan_s，使父监督器、子进程复建及后继 Stage 一致读取该计划。Actor、Resolver、Authority、GAE、HAPPO 和安全守卫沿用原实现。 |
| 首抽身份 | pool SHA `574557bdaefaff964f9c511863e037f7f268ac571fc9ef4767703b92283b5374`，taskset SHA `8cb9ed4aed008fc388a7981627c3f4c9896a390a5bee2efbe65426809f9432d2`，执行图 SHA `2f7a43a52709756de8423e578173df060c7c566339a16c1a047a595e0bcbd274`。从 Stage 写出的完整局部/全局映射回查得 50 个不同目标、114 条边、36 个共享任务，各机 28/37/49 项，r2 独占 13 项。 |
| 物理合同 | S4 Kinematic Carrier、Fixed Joint、Dynamic AGV、CR12 六轴 Force Drive 与 Scanner。Carrier 参考 0.20 m/s²、3 m/s、yaw 0.35 rad/s、0.30 rad/s²。选择正式 Camera、RGB-D、OFF 与交付工作档。策略来源为 bounded_happo，execution_recovery=None，无脚本首领、外部提案或受控故障。 |

实际命令为 `C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 -u scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s5_c_m3n50_u8/attempt_01 --config scripts/environments/configs/cr12_s5_surface_pool_v1/s5_c_u8.json`。启动前未见冲突 Python/Kit/Isaac 进程。E 盘可用 196,909,064,192 B（183.39 GiB）；物理 RAM 可用 14,688,500 KiB（14.01 GiB），RTX 4060 Ti 总显存 8,188 MiB、可用 6,866 MiB，满足本次八代 checkpoint 约 2.85 GB 加记录与临时写入的规划。使用隐藏窗口及原监督器独立运行，未修改 Windows 设置。[S5-C 配置](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v1/s5_c_u8.json) · [S5-B 基线](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v1/training.json) · [实际 Stage 映射](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/episode_000/instance.json)

## 行政预算与实际消费者

Owned / cumulative 均为 28,800 s，playing 为 28,680 s，每请求 wall 7,298 s。实收行政包为 RESOURCE_ESTIMATES_ONLY，父进程 owned/cumulative 硬 deadline 均为 null。原约 5.27 小时的报价已替换；约 9 小时是此次总作业规划，未另设一个到点直接杀进程的计时器。构造 180 s、Stage 120 s、换代及最终关闭 60 s、W8、capture 60 s、OFF 30 s、交付尾段 10 s 保持独立。失败源会建立真正的关闭时钟，本次已实际触发。[运行时接收预算与关闭记录](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/episode_000/result.json) · [父监督器](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py)

每 Episode 的 Physics / playing update 上限 60,008，source 上限 60,004，业务上限 60,000。每台至多 5,000 个请求（每 D12 至多一个），首段和后继 Carrier 路线上限各 39,874，含在途尾段的每机累计容量 99,874。普通请求 tick 预算 18,694。graphics 按每个实际查询计数，OFF 按正在关闭的请求在不同 outer 的观察尝试计数；两处各用每请求 1,200 次 × 5,000 个请求的单机累计额度，团队累计 18,000,000。它们是计数容量，真实读数仍受每请求状态、身份、W8、OFF 时间和物理守卫约束。本次任务请求和任务 graphics 查询均为零。[Graphics 消费者](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [OFF 消费者](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py)

## 首个 Physics 边界与失败传播

1. Headless rendering Kit 构造返回，Vulkan=false，Camera 扩展 isaacsim.sensors.camera-0.2.9，renderer GPU 0。场景准入为 PASS，实际工件路径出现在 readback。三机均有 preplay 六关节 USD 记录，三套 adapter 均已初始化，存在 Carrier / articulation 身份和 Native getter 调用，native_parameters_complete=true。冻结的 Force、Carrier 运动及扫描合同可定位；新域实际运输速度、定位、采集和交付在本次均无业务观测。[App 状态](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/native.json) · [Native 快照](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/episode_000/probe_result.json)
2. 首个 post 的 Physics step=1，时间 0.00833333377 s，pre/post=1/1，pending=0。轻量 seal 保留一条含三机实际姿态的 trajectory。三个 slot 的阶段均为 INITIAL_AUTHORED，source_valid=false；尚无任务 binding、路线提交或 target attempt。初始化边界未获签收，business=null。seal 中的 block=0 是关闭记录，有效业务 D12 为 0。[原始轻量 seal](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/episode_000/experiment/00000001-537931014050fb3e4bee94afdffac56b51ff77bac6fe0898c917e4c449a4132b.z)
3. 首错为 `OBSERVATION_CONTRACT_NOT_ESTABLISHED / sequential_legacy_callback / KeyError('_collision_refiner')`。源码显示 author_mounted_scene 对 Layout-B 工件安装 link6_static_mesh_v1；碰撞细化快照却依赖场景 ID 属于 LAYOUT_B_IDS。该列表包含历史 M3/N4 表面场景，遗漏本次 cr12_layout_b_prepared_surface_v1。无 collision_refinement payload 时恢复函数不能生成 refiner；validate_team_candidates 对工件调用 require_pairs，后者直接读取该上下文的 snapshots。用本次冻结配置与历史 S4 场景只读构造 geometry_contract 对照：两者都有工件，新场景没有 collision_refinement 字段，旧场景有。原日志保留 callback 级异常；更细的函数传播路径来自源码与该对照。[场景装配和几何消费者](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) · [快照身份和恢复](../../../../../../../../scripts/environments/_cr12_authored_collision_refinement.py) · [工件检查读点](../../../../../../../../scripts/environments/_cr12_workpiece_pairs.py)
4. runtime 关闭 target gate；Host 在 start_episode/pump_to_pause 失去首个可采样边界，进入 failed closeout。训练流水仅记录 host_ready、FRESH_START、training_end(interrupted)。分类为 **A 类 Native 场景/运行时几何接线错误**。它发生在任何任务分配之前，缺少判定真实碰撞、动态占位、局部定位失败或普通 Release 的证据。[训练流水](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/training_events.jsonl) · [关闭时间线](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/episode_000/entry_trace.jsonl)

## 分配、奖励与逐 rollout 结果

| 计划区间 | 完整 D12 / Critic 收集 / S10 消费 | Actor 样本 / 多选 / 主动 NO-CLAIM | Claim / Continue / Complete | 奖励、优化与保存 |
|---|---:|---:|---:|---|
| 首个 K256（拟 U1），尚未进入收集 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 条奖励记录，0 次更新，无 checkpoint |
| 拟 U2–U8 | 均未开始 | 均未开始 | 无 | 无策略版本、事务或已发布代 |

实际 robot-D12 行与 padding 行均为 0。DVM、forced Continue/NO-OP、单选、多选、主动等待、raw proposal、有效分配、争领、败方后继、Release 和 failed-pair 新增数均为 0。静态有 36 个共享任务，可观察的真实 OPEN 为 0，故没有共同 OPEN 竞争机会或同提冲突。r0/r1/r2 的请求数、路线提交及完成数分别都是 0；没有在途请求或未消费的完整 D12。r2 是否延迟独占任务、r0/r1 是否失去可选工作，各项均无观测。首个 Physics interval 发生在业务原点之前，未扣时间罚，也未产生终止奖励。[阶段收集进度](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/training_progress.json) · [机器人 slot 状态](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/episode_000/probe_result.json)

本次无法构成 Claim→RGB-D→OFF→Authority Complete→reward 链，未生成任何 advantage、return、bootstrap、Actor/Critic loss、梯度、ValueNorm 变化、LR step 或 checkpoint manifest。三个实际 Actor 的消费数均为 0，未到 S10 的逐 Actor 跳过判定。fresh 入口先等待 host.start_episode 返回，随后才设置 Torch seed 和构建模型。因此 20261130、源文件与模型配置记录的是初始策略的**预声明复现条件**，本次没有物化 U0 权重或行为概率。没有同一 observation/mask 可供跨版本比较，也没有实际跨 K 信用证据。[训练构造和 S10 入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py)

## 成本、关闭与后续决策

| 指标 | 实际结果 |
|---|---|
| 时间分段 | Owned 48.766 s；App 构造 11.987 s，Stage 14.250 s，playing wall 1.078 s。owned 起点至首错 29.610 s，首错至 owned 树退出 19.156 s。上述阶段与总计有包含关系。Collector、S10、checkpoint 均未进入，没有对应阶段 wall 样本。 |
| 业务吞吐 | 业务时间 0 s。以完整 owned wall 为分母，D12/h、Actor samples/h、多选 Actor samples/h、Critic 收集/消费 slots/h、Complete/h 均为 0；本次无法估计正常采样或优化速度。 |
| RAM / VRAM | Native 子进程关闭前 RSS 6,057,242,624 B，当时已观测工作集峰值 6,068,621,312 B（5.65 GiB）。训练资源流无进程专属 VRAM。被动整卡采样只赶上关闭期间，读到 1,000 MiB、GPU 利用率 9%；活动期及全程 GPU 峰值 UNKNOWN。 |
| 磁盘 | attempt 最终逻辑字节 528,310 B，含一个 18,107 B 的 Lightweight seal；训练 events/progress 合计 2,483 B。checkpoint 为 0 B。统计与资源旁路文件放在 attempt 目录外。 |

监督器记录 app_launch_commands=1、forced=false、remaining=[]，子进程退出码 0。业务状态由 native.json 的 failed 和训练端 interrupted 确定。timeline.stop 返回，稍后记录了 STOPPED 事件；失败 seal 的 physical_stop=STOP_UNCONFIRMED。App.close 已调用，Python 返回回执为 NOT_OBSERVED，post-close clock 为 UNKNOWN。Camera release 记为原主线程清理上下文不合资格，source_exit_cleanup 未执行。没有为了取得关闭回执再次启动。该 Episode 未到业务 OPEN，无 ALL_TASKS_COMPLETED、TIME_LIMIT 或 TEAM_INFEASIBLE，亦无可恢复的优化代。[Owner](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/owner.json) · [关闭原始记录](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/attempt_01/episode_000/entry_trace.jsonl) · [资源观察](../../../../../../../../logs/scan_assignment/s5_c_m3n50_u8/resources.csv)

**研究决策。** S5-C 已证实新实例进入了真实三机场景，也暴露了 S5-B 合成 OPEN 和离线 Pair 检查未覆盖的初始化依赖。当前首要问题是让新场景使用已验收的 authored collision snapshots。建议下一项只修复场景选择、快照身份验证与工件消费者的一致性，加一个覆盖真实装配依赖的定向回归，再另行决定相同 seed 和任务集的 Native 复验。应保留碰撞检查及其拒绝语义。当前数据不支持调整策略、奖励、运动参数或扩大训练量。本轮正式 attempt、分析及归档已结束。
