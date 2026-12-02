# S5-C-R4 · 空间冲突感知的 Native on-policy 学习复测

2026-12-01，Actual M3/N50，唯一 fresh attempt。分类 **S5-C-R4-NATIVE-STATION-RESELECTION-VERIFIED / CARRIER-YAW-GAIN-BLOCKED-BEFORE-U1**。等待 GPT 独立审阅。

## A. 运行结果

原 R1 Station 互斥已在 Native 的首个 OPEN、正式 Claim 前解决。空间败方 r1 在下一 OPEN 自主选择了另一个任务并实际发车。运行越过 R1 的 post 1797，在 **post 2807** 因 r2 第二段运输的 Carrier 终点偏航响应比未通过原守卫而停止。

| 计划 | 实得 |
|---|---|
| K256 × U8，2048 个完整 D12 | K1 **233/256**，共 23.3 s 完整学习业务时间。部分 OPEN 234 留在物理记录中 |
| 真实行为与任务 | **6** 个随机 Actor 样本，全部有多个可选任务。三批 **4 Claim、1 Complete** |
| 奖励及优化 | D12 138 的 **+0.9996** 已进入 Collector。完整 rollout、reviewed S10、HAPPO update 和 checkpoint 均为 **0** |

## B. 实验身份与启动

入场核对 AgentRead 规范、导航、R3 正式修改和报告。R3 已获 `S5-C-R3-GPT-REVIEW-PASS-NATIVE-RETEST-READY`，此前已关闭的阶段维持原结论。实际 HEAD 为 `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`，main 领先 origin 9 个提交，工作树含尚未提交的 S5 实施，暂存区为空。R4 的 `pilot.json` 冻结 **49 项直接输入、5 项资产**。事后逐文件重新计算 SHA-256，全部与本次记录一致。R3 空间工厂由本次 bounded Host 创建，Native OPEN 同时记录实际屏蔽原因、仲裁结果及绑定。

| 配置 | 实际值 |
|---|---|
| 实例、模型 | E1，实际 3/50，容量 10/300，fresh draw 0，Actor/instance seed 均为 20261130。Actor/Critic 观测宽度 19751/19741，动作宽度 301，参数 57,562,377，初始行为版本 `bounded-happo-before-update-1` |
| 任务身份 | Pool `574557bdaefaff964f9c511863e037f7f268ac571fc9ef4767703b92283b5374`，taskset `8cb9ed4aed008fc388a7981627c3f4c9896a390a5bee2efbe65426809f9432d2`，execution graph `2f7a43a52709756de8423e578173df060c7c566339a16c1a047a595e0bcbd274`。50 项，114 条许可边，36 项共享 |
| 学习与时钟 | 生产 bounded HAPPO，真实 stochastic Actor，原 GAE、ValueNorm 和奖励。120 Hz，D12=12，H=60000 业务区间即 500 s，K=256，U=8，LR schedule=24，每 reviewed update 保存。计划采集 204.8 s |
| 执行与监督 | Headless、Lightweight、启用相机。Kinematic Carrier、Fixed Joint、Dynamic AGV、六轴 Force Drive、Scanner，normal recovery=None。正式 Carrier 参考档 0.20 m/s²、3 m/s、0.35 rad/s、0.30 rad/s²。原 2 mm margin、mixed variants、碰撞细化及实际反馈守卫均在原路径 |
| 资源计划 | owned/cumulative 28800 s、playing 28680 s；`RESOURCE_ESTIMATES_ONLY`，owned/cumulative hard deadline 均为 null。启动前空闲 RAM 13.64 GiB、E 盘 183.44 GiB、RTX 4060 Ti 空闲 6724/8188 MiB，未检出冲突 Kit/Python 进程 |

在 `E:\Project\IsaacLab_HARL` 下启动的唯一监督器命令如下，stdout/stderr 重定向到独立运行组。由 PID 52400 监督唯一 owned App PID 50484。下文 `G/` 为 `logs/scan_assignment/s5_c_r4_m3n50_u8/`，`A/` 为其 `attempt_01/`。

~~~powershell
& C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 -u scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s5_c_r4_m3n50_u8/attempt_01 --config scripts/environments/configs/cr12_s5_surface_pool_v1/s5_c_u8.json
~~~

## C. 空间分配、重选与并行执行

首拍实测 AGV 世界位置（m）依次为 r0 (4.727601, −0.434977, 0.052999)、r1 (−4.728940, −0.085161, 0.053001)、r2 (−0.263331, 2.703825, 0.053001)。同钟的 Carrier 矩阵、关节反馈和历史 Mask 见首个压缩物理块与第一条学习流水。下表列出全部 DVM=true 行，proposal 为实际任务索引，NO-CLAIM 在容量层编码为 300，解码前实际任务空间的哨兵为 50。

| D12 / post | 机 | Base / 空间阻挡 / 可选任务 | 原始选择 local / global | logprob | 实际结果 |
|---|---|---|---|---:|---|
| 1 / 1 | r0 | 28 / 0 / 28 | 12 / 88 | −3.356590 | Claim，token 0，post 2 首运 |
| 1 / 1 | r1 | 37 / 0 / 37 | 37 / 52 | −3.631018 | 与 r0/12 的 Station 互斥，保持无绑定 |
| 1 / 1 | r2 | 49 / 0 / 49 | 16 / 103 | −3.932609 | Claim，token 0，post 2 首运 |
| 2 / 14 | r1 | 35 / 19 / 16 | 9 / 43 | −2.832231 | 重选成功，token 1，post 14 首运 |
| 139 / 1658 | r2 | 46 / 28 / 18 | NO-CLAIM | −2.944907 | 有可选任务，主动空闲一个 D12 |
| 140 / 1670 | r2 | 46 / 28 / 18 | 5 / 7 | −2.939334 | Claim，token 2，后续正常离站，post 2348 开始第二次运输 |

首个 OPEN 的 DVM 为三机全真，effective 为 `[12,-1,16]`。同任务争领 0，不同任务 Station 互斥 1，败方原样本进入 Collector。下一 OPEN 仅 r1 有决策权，effective 为 `[12,9,16]`。该车实测起点编译出的序列 SHA 为 `03287ac3581b97deffdb72d6854958398c029bbaaa8e949e7c503d13dcac92a3`，3778 包。停机时已提交 2793 包，尚未完成这项任务。R3 条件性 CPU 重放的路线 SHA 与实际不同。全程无因冲突产生的 Release、failed-pair 或再次争领失败。

r1 的 19 项阻挡均源于 r0 已接纳 Station。r2 的后两次决策中，19 项同时具有 r0 实际占位与已接纳 Station 证据，另 9 项来自 r1 已接纳 Station。按去重后的任务计，六行分别屏蔽 0%、0%、0%、54.3%、60.9%、60.9%。全部实际选择仍有 16–49 个任务可选。观察期未自然取得同一自由决策行的完整“预约→完成后实占→重新可选”链，不能据此估计长时限制。逐项 local ID、阻挡者、剩余集合及行为版本保存在 `G/review.json` 和原流水。r2 的 13 项专属任务中，实际选到了 global 7。

按 2804 个**已记录业务区间**计（含未完成 D12 尾段），三机同时持有任务 2780 拍，两机持有 24 拍。按原 `slot_phase=ROUTE` 统计，同时运输 3/2/1 台分别为 **779/1540/485 拍**，即 6.492/12.833/4.042 s。至少两台运输共 19.325 s。该指标取自执行阶段，包含路线内静止包。按 session 标记分项如下，r2 后续离站与定位可共用臂阶段标签。

| 机 | 运输 / 到站观测（拍） | 臂定位 / 保持采集（拍） | 其他 |
|---|---:|---:|---|
| r0 | 1862 / 120 | 819 / 3 | 已取得数据与 OFF，尾段未获 Authority Complete |
| r1 | 2792 / 0 | 0 / 0 | 首个 OPEN 落选后初始静止 12 拍 |
| r2 | 792 首运 + 458 续运 / 120 | 1415 / 3 | 完成交接保持 4 拍，主动 NO-CLAIM 空闲 12 拍 |

未绑定且 Base 全部空间受阻的等待为 0，已绑定 `WAIT_FIRST_ROUTE` 为 0。没有触发 `SPATIAL_CLEARANCE_UNAVAILABLE`，本次没有产生独立腾位需求的实证。

## D. 逐 rollout 学习流水

| K/U | 完整 D12 | 实际行 / padding | Actor / 多候选 / 单候选 | 主动 NO-CLAIM / forced Continue / forced idle | Claim / Complete | 净奖励 | Critic 收集 / 消费 | S10 / checkpoint |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| K1 / U1 | 233/256 | 699 / 1631 | 6 / 6 / 0 | 1 / 693 / 0 | 4 / 1 | +0.9068 | 233 / 0 | 未启动 / 0 |
| K2–K8 / U2–U8 | 0 | 0 | 0 | 0 | 0 | 无 | 0 / 0 | 未启动 / 0 |

233 项全部 fsync。第 234 个 OPEN 三行均为 forced Continue，没有生成第 234 条 Collector transition。有效样本按机器人为 1/2/3，实际机器人行密度 **6/699 = 0.858%**。连续主动 NO-CLAIM 的最长串为 1。无基础候选、全空间阻挡这两类 forced idle 均为 0。三机与 padding 的优化消费均为零，没有执行一次可判定“无样本 Actor 跳过”的优化事务。

## E. 奖励与信用

r2/local16 的完整 binding 为 `s5_c_r4_m3n50_u8_attempt_01_episode_000_e0_r2_t16_claim0_capture`。D12 1 的真实随机提案与 Claim 对齐，post 794 到站、914 开始臂定位、1651 Camera ON、1654 收到数据并确认 OFF、1658 在 D12 138 取得 Authority receipt 138（facts token 137）。采集与交付的 RGBA SHA 均为 `48a668d0bb7cb890cf2cd81a4c0dc4d0a4901d700cf4bdb08dac16d4850f1d0d`。Claim post 1 至 Complete 约 13.808 s，业务起点 post 2 至 Complete 为 13.8 s。

该条奖励按 `1 − 0.004 × 0.1 = +0.9996` 进入 Collector，其余 232 条各 −0.0004。Claim 与 Complete 同属尚未填满的 K1。完整 rollout 对正奖励的消费为 0，原 Claim Actor 动作未获得一次已实施的优化信用。233 条 bootstrap 均标记 NEXT_CURRENT，真实业务 terminal 为 0。Critic 原始预测在 D12 1、138、233 分别为 2.988642、2.785186、2.126759。没有已计算并由 S10 消费的 advantage、return 或梯度。r0 的另一份实际采集在 post 2806 有数据与 OFF，故障时尚未交付，完成及奖励仍只计 r2 一项。

## F. 策略行为

同一 U0 策略做出了空间败方重选、一次主动 NO-CLAIM 和一次专属任务选择。其余收集行由已绑定任务占用。全程没有参数更新，故没有同 observation/mask 的更新前后概率、loss、梯度、优化 LR 或 ValueNorm 变更可以报告。学习配置、fresh seed、policy schema、原 raw/logprob、每条历史 mask 与行为摘要均可核验。六个不同时刻/机器的 logprob 不能用来推断策略改进。

## G. 吞吐与资源

| 指标 | 本次实测 |
|---|---|
| 总 owned wall | **1927.968 s**，约 32.13 min。启动至 rollout_begin 45.942 s（App 构造 17.142 s），采集起点至首错 1864.917 s，首错至 owned 退出 17.109 s |
| 每 owned 小时 | 完整 D12 **435.07**，真实 Actor 与多任务 Actor 各 **11.20**，Critic 收集 **435.07**、消费 0，Complete **1.87** |
| 时间成本 | 实际 playing wall 1871.297 s。计入 Collector 的业务时间 23.3 s，含未完成尾段的已记录业务时间 23.367 s。S10/optimization 和 checkpoint wall 均为 0 |
| 内存与 GPU | 65 次采样，监督进程树最大工作集 7,024,852,992 B，子进程峰值工作集 6,911,889,408 B。整卡采样最高 4120 MiB，单进程专属 VRAM 未取得 |
| 文件 | attempt 文件逻辑长度合计 66,376,892 B，NTFS 文件分配量 66,913,040 B。其中 Lightweight 压缩块 4,572,475 B，训练流水及归档 1,580,273 B，checkpoint 0 B。包含监督日志及复核材料的整个运行组文件逻辑长度 66,520,193 B，NTFS 文件分配量 67,064,592 B |

墙钟主要花在实际执行采集，独立 Mask/仲裁耗时没有 Native 计时分项。以上为故障前缀的实测吞吐，U8 总耗时未知。

## H. 首错、关闭与 checkpoint 状态

首错为 `NATIVE_SOURCE_CONSISTENCY_FAILED / carrier_yaw_gain`，来源 `sequential_legacy_callback → _source_checks`。post 2807（23.391668 s），精确关联 r2/local5/global7，第二次请求，TRANSPORT_JOINT_HOLD。post 2348 编译 459 包直线路线，SHA `5f4ea782e1aaef62cfe7519aba647b04f2f14062140d6859ab10525bcd4a704d`。post 2806 的 packet index 458 已提交并返回，post 2807 的新反馈未被接纳。计数为 submitted 459、completed 458。此时 r0 正处于扫描交付尾段，r1 仍在执行改选路线。

用封存的 post 2348/2807 Carrier 世界矩阵及原函数 `interval_twist` 重算，起步 AGV yaw 为 −1.5712631453278256 rad，目标为 −1.571263133407286 rad。编译的相对 yaw **+1.19205396665×10⁻⁸ rad**，实测 Carrier 对应分量 **−1.09527594299×10⁻⁴⁷ rad**。两者之比 **−9.18814058451×10⁻⁴⁰**，复现原门限 [0.9, 1.1] 的拒绝。实际 Carrier 平面位移 0.498046316 m，AGV 终点三维位置偏差约 2.41 μm。源码对 Carrier 的非零偏航分母实施相对增益检查。这将首错定位到一次近零转角运输的终点相对响应判断。单次结果不足以判定应采用哪种量化或绝对误差合同。

最后完整 D12 为 233/post 2798。第 234 个 OPEN 已打开，末次有效分配为 `[12,9,5]`。共有 233 个完整但未消费的 D12、8 个额外已记录业务区间，无完整 rollout、reviewed update、优化代或 checkpoint manifest。episode_000 保持活动业务状态，49 项未完成，Terminal ACK=0。物理实验已封存 234 块（233 个完整 D12 加关闭块）。封存时 `physical_stop=STOP_UNCONFIRMED`。随后 result 记录 simulation stop 返回并观察到 STOPPED。App.close 已开始，返回状态 `NOT_OBSERVED`。监督器记录 1 次 App 启动、exit code 0、无强杀、无残留 owned PID。Native 业务状态为 failed。

## I. 研究判断与下一步

1. **已知 Station 冲突得到 Native 验证。** 两个互斥 proposal 在 Claim 前得到处理，r1 的历史样本可追踪，执行越过原 post 1797。
2. **真实重选维持了并行。** r1 在下一 OPEN 实际发车，三台同时处于运输阶段 779 拍。r1 的改选任务未走完。
3. **现有证据不能认定 Mask 过度限缩。** 初始可选度完整，受到空间限制的决策行仍各有 16 或 18 项。后期稀疏任务集与长期恢复尚未覆盖。
4. **仍有实际执行阻断。** r2 第二次运输的近零偏航响应比触发了原守卫。
5. **实际 Complete 和 Collector 正奖励成立。** 完整 rollout 和正奖励优化消费尚未取得。
6. **有效 Actor 行密度低。** 699 个实际机器人行中 6 行是策略样本，其余均为持有任务的强制延续。
7. **当前不宜扩大训练量。** 本次前缀距离 U1 尚缺 23 个完整 D12。
8. **没有修改学习机制的实证依据。** 本次阻断发生在真实执行反馈层，HAPPO 未进入优化。
9. **本次没有新增主动腾位或全局路线协调的实证需求。** 最小下一步建议离线用 r2 的起始姿态、459 个 float32 参考包及末拍反馈，比较名义微转角、可表达的指令转角与原绝对姿态约束，并用非微小转角作对照。待该诊断审阅后再决定有无必要调整守卫。本轮未修改生产代码或再次启动 Native。

## 辅助证据对应表

| 核验项 | 根相对位置（G、A 定义见 B） | 定位与复现 |
|---|---|---|
| 冻结、初始策略及运行 | `A/pilot.json`、`A/episode_000/instance.json`、`A/native.json` | 当前 HEAD 和逐文件指纹、任务映射、Kit 与 headless 参数 |
| 历史 mask、logprob、奖励、前缀对应 | `A/training_slots.jsonl`、`A/training_rollout_000001.json`、`A/training_progress.json`、`A/training_events.jsonl` | 233 条已收集 slot、部分 K1 归档、fsynced 和 reviewed/published 状态；checkpoint manifest 清单为空 |
| 实际运动、Complete 与关闭 | `A/episode_000/experiment/*.z`、`probe_result.json`、`result.json`、`entry_trace.jsonl`（后三者在 episode_000）、`A/owner.json` | 逐块 SHA/previous 链，source/route/packet 引用、几何与相机事件、首错及 owned 退出 |
| 本机研究核对 | `G/review.json`、`G/review_run.py`、`G/resources.csv` | 仓库根执行 `C:/isaacenvs/isaac45_harl/python.exe -B logs/scan_assignment/s5_c_r4_m3n50_u8/review_run.py`。仅重读本次证据并生成紧凑摘要。logs 为本机忽略目录 |
