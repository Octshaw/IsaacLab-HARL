# S3-C3-A Bounded Continuous Training Driver CPU Integration Report

**CPU_VERIFIED · 等待 GPT 独立 Review**
归档日期 2026-11-21（Asia/Shanghai）。实施从 11 月 20 日的工作树开始。

C3-A 已完成。一次 E1/M2/N4 CPU 运行中，同一组有界 HAPPO 参数和优化器收集了两个连续 K4。第一个 K 跨过一次 SUCCESS 和一次 TIME_LIMIT，在两个 binding 仍存活时更新。第二个 K 从该执行边界继续，直到第三个 Episode 成功。8 个完整 D12 对应 8 个 Critic 槽、8 个不同的 transition key 和 8 张 Reward Ledger 凭证。另从第一个 K 的 checkpoint 恢复，在新 Episode 完成一次更新。C3-A 的 Native 训练状态为 **NOT_VERIFIED**。

## 1. 基线、协议与交付版本

工作目录 `E:\Project\IsaacLab_HARL`，分支 `main`，起止 HEAD `893dd77a318cb922add1e620453fca3137e89353`。运行的是此 HEAD 加下表三处工作树源码。Git index 起止为空，既有的 11 月 18 日 App constructor 报告“副本”删除状态保留。归档仅新增本文并前插两处导航。仓库外 HARL 使用现有安装。

| 本次实际代码 | 职责 | 最终测试工作树 SHA256 前 12 位 |
|---|---|---|
| [连续训练入口](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py)（新增） | `BoundedTrainingEpisode` 对接一次实际执行域，`BoundedContinuousTrainingDriver.run_update` 协调一段固定 K 及一次 Reviewed update | `f3f8d1421a17` |
| [MultiRobotLifecycleBridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py)（修改） | 暴露第一次 OPEN 前的 canonical decision，复用原 collection 钩子，保留有限 Probe、原 learned route 与求解器入口 | `2411cb9fab63` |
| [CPU 集成测试](../../../../../../test/test_cr12_bounded_continuous_training.py)（新增） | 两个针对性用例，覆盖多 Episode、活跃 K 边界、保存和恢复、NO_CLAIM、部分 D12 | `2e550764a6f1` |

研究范围遵循 v0.2 的生命周期与评价语义、v0.2.1 的正式起始规模 E1/M3/N50，以及 v0.3 的单容量 checkpoint 路线。固定容量有 M_max 个独立 Actor、一个集中式 Critic 和显式 robot/task validity。actual M/N、任务集及映射归实例所有。10/300 仍是候选容量，4/8 是这次 fixture 的配置。研究对象仍是 Claim、Continue、Complete、Release、Reassign 中决策与执行的一致性。[训练与评价协议](../20261116/LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md) · [规模补充](../20261116/LIFECYCLE_MRTA_S3_RESEARCH_SCALE_SCOPE_AMENDMENT_V021.md) · [有界独立 HAPPO 修订](../20261116/LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md)

## 2. 接手时的连接缺口与复用

原 Event route 可以从实际动作采样到提交 transition。R3-B 已有 freeze、Reviewed transaction、Critic after_update、terminal 消费记录 rollover 和 Actor slot 0 重建。R3-C 可以接受调用方提供的完整 rollout，按 progression 执行一次更新及保存状态。Layout-B 的 collection 则服务于有限 Probe。原先 **MISSING** 的是保存当前执行域和当前 capacity decision 的调度者，使完整 D12、Episode 换代和下一个 K 都能进入同一个优化状态。此次补上该连接。C1 已修复原 Horizon 末槽，早期 R3 报告提到的该缺口已按 C1 的后续证据更新。

| 复用层 | 本次调用和数据责任 |
|---|---|
| [R1](../20261116/LIFECYCLE_MRTA_S3_C0_R1_CAPACITY_IDENTITY_VALIDITY_IMPLEMENTATION_REPORT.md) | 从 bridge 的实际 ordered agent/task 表、调用方的 taskset_id、run_instance_id 及 canonical identity 构造 prefix mapping。投影为 capacity Actor observation 和 semantic shared observation，保留有效位。 |
| [R2](../20261116/LIFECYCLE_MRTA_S3_C0_R2_BOUNDED_MODEL_ACTION_CODEC_IMPLEMENTATION_REPORT.md) | 复用非 recurrent 模型、随机采样、冻结历史 mask 和版本化 codec。容量动作 N_max 映至实际 Resolver 的 N，再解码 NO_CLAIM。forced 行沿用实际域动作；未采样的 raw=-1、logprob=NaN。 |
| shared CR12 | 原 EventProposalAdapter 在当前 publication 和 OPEN window 仲裁，原 facade、Authority、执行 adapter 和 Camera team 处理 effective assignment、binding、完成、receipt、retire 与 terminal ACK。Reward Ledger 从同一 admission 的 publication 和 D12 前后 clock 计算团队奖励。 |
| [R3-A](../20261116/LIFECYCLE_MRTA_S3_C0_R3A_BOUNDED_COLLECTOR_HISTORY_IMPLEMENTATION_REPORT.md) | 每次传入 slot、effective、原 ledger receipt 的 typed evidence、原模型的当前价值、next decision/namespace 和 behavior version。原 collector 验证来源、映射、codec、历史 mask、terminal correlation 以及重复 key，写入有界 Actor storage、Critic buffer 和 history record。 |
| [R3-B](../20261116/LIFECYCLE_MRTA_S3_C0_R3B_BOUNDED_RETURNS_REVIEWED_HAPPO_IMPLEMENTATION_REPORT.md) | `BoundedLearningRollout.append/freeze_returns` 和 `BoundedReviewedUpdate.execute_once` 负责价值、GAE、factor、Actor/Critic 更新和 after_update。完整事务到 S10 quiescent，保留已消费 journal。 |
| [R3-C](../20261116/LIFECYCLE_MRTA_S3_C0_R3C_BOUNDED_FULL_CHECKPOINT_CONTINUATION_REPORT.md) | 同一 `BoundedOptimizationState` 负责 begin_rollout、按索引设置 LR/Actor 顺序、update、save 和 load。沿用其格式、优化器、RNG 和 discontinuity 元数据。 |
| [C1](../20261116/LIFECYCLE_MRTA_S3_C1_NATIVE_HORIZON_LAST_SLOT_IMPLEMENTATION_REPORT.md) | 完整 D12 后的 TIME_LIMIT 使用旧域 pre-reset sidecar，按原 `terminal_without_reset` 路径完成 facade 交接。SUCCESS 沿用原逻辑 rebuild/ACK。 |

## 3. Episode、K 与 checkpoint 的调用合同

宿主构造一个新 bridge，传入当前实际 samples、capacity 和 taskset_id 创建 `BoundedTrainingEpisode`。Driver 接受该 Episode 和 R3-C state。宿主每调用一次 `run_update(advance_d12=..., next_episode=...)`，即请求一次固定 K 更新。`advance_d12(episode)` 推进一步完整的实际 OPEN → 12 个 interval → finish_block。宿主负责设备与时钟，训练入口负责从 sealed decision 经 resolver 到 reward/effective 的配对。当前实现沿用 shared CR12 的 E1 执行合同，M/N 从场景获取。

| 边界 | 消费顺序及所有者 |
|---|---|
| Episode 在 K 中间结束 | 旧域先 finalize、计算一次奖励，facade 留存 terminal 历史并 ACK。Driver 保持旧 effective、receipt 和 sidecar 的引用。宿主的 `next_episode(ended)` 上下文提供独立、未步进、具有新 namespace 的初态。R3-A 在同一槽关联旧 terminal 与新 initial decision，append 返回后宿主可清理旧域。在旧域的 TIME_LIMIT 上，generic bridge 的 `administrative_horizon.collector_committed` 为空，C3-A 的权威提交证据是随后生成的 bounded history record。 |
| GAE 跨越 Episode 边界 | 真终止的 bootstrap 为零。TIME_LIMIT 从旧 transition 的 pre-reset actual Critic sidecar 按旧映射投影，并由本轮冻结的 Critic 估值。两者均切断 GAE trace，新初态仅供下一决策。 |
| 达到 K，Episode 仍活跃 | 原 bridge、Authority、adapter、Camera owner、binding 和任务进度继续存活。最后一次 finish_block 的实际 next observation 供本轮 bootstrap，并作为下一轮 slot 0 的同一个 decision。更新期间宿主不推进 interval。下轮合法动作在新的行为版本上随机采样。旧 journal 内的 raw、logprob、mask 继续指向原样本。 |
| 达到 K，恰好 terminal | 同样消费一个真实 terminal。宿主可先准备下一初态，更新前不在新 Episode 采样或前进；本轮最后 transition 已关闭，可保存 strict boundary。 |
| 部分 D12 或交接失败 | 拒绝将其视为完成槽，失败的 rollout 标记 poisoned。完整 Reviewed update 之前无法发布该窗口的 checkpoint。后续从已有完整优化 checkpoint 开始新 Episode。 |

`state.save(path, kind=OPTIMIZATION_STATE)` 可在 S10 且 progression 一致后保存，包含活跃 Episode 的优化进度；保存动作本身不触碰设备或 binding。严格保存还要求最后一槽的 Episode 已结束。`state.load(path)` 恢复 capacity 模型、Actor/Critic Adam、ValueNorm、progression 与声明的 RNG。下一次调度从新 namespace 的未步进初态进入原 restart 接口，记录中断数、前后来源、零生成奖励和未生成 terminal。checkpoint 的模型身份由 capacity/schema/codec 等约束，实际实例另记在 manifest。物理状态恢复与 partial buffer 迁移不在本合同内。

## 4. CPU 实验与结果

运行环境为 Windows PowerShell，仓库根目录，`C:\isaacenvs\isaac45_harl\python.exe`，CPU PyTorch 两线程，seed 224。主用例 E1/M2/N4、capacity 4/8、K4，调度总预算参数 8，实际主链更新两次。采用既有非 recurrent [256,256] profile，gamma=0.999、lambda=1、Actor/Critic 各一 epoch 和一个 minibatch，原 ValueNorm 和 Adam。为可复现地访问所需边界，仅在首次采样前设置 fixture 的动作 bias。设备端用既有 synthetic clock、静止位姿、Camera ports/帧与受控 Episode 初始化。采样、Resolver、Authority、Camera 业务状态机、Ledger、collector 和优化事务均运行生产实现。

| 主链实测 | 第一个 K | 第二个 K |
|---|---|---|
| 四个槽的终止原因 | 普通、SUCCESS、TIME_LIMIT、普通 | 普通、普通、普通、SUCCESS |
| Episode 事件 | E0 在第 2 槽完成四项任务；E1 用 12 个业务 interval 达到 TIME_LIMIT；第 4 槽进入 E2 | 继续 E2 的两个 binding，按完成凭证先后退役，最后一槽成功 |
| Critic 累计槽 / Adam 步 / 完成 update index | 4 / 1 / 1 | 8 / 2 / 2 |
| 各 capacity Actor 累计优化步 | [1, 1, 0, 0] | [2, 2, 0, 0] |
| 团队 returns，按 slot 顺序，四舍五入 | [3.997200, 1.999600, 0.038522, 0.039628] | [3.992407, 2.995802, 1.998201, 0.999600] |
| checkpoint 调用 | 活跃保存成功，strict 保存按预期拒绝 | strict 保存成功 |

- 第一个 K 的 trace mask 实测为 [1,0,0,1]。TIME_LIMIT 的旧域 Critic 输入与新域初态不同，归一化估值为 0.389609；第 4 槽实际 next 的归一化估值为 0.400676。
- 两轮共结束 3 个 Episode，产生 8 次任务完成。团队奖励合计 `8 − 8 × 0.0004 = 7.9968`。两次更新共 8 个独立 key、8 张相异 receipt，Actor 的累计有效样本为 [5,5,0,0]。forced continue、forced NO-OP 及第 2 个用例的 active NO_CLAIM 可分别从原分类读出。
- 更新一后观察到活跃 Actor 参数变化。更新二采样时，用当时的 Actor、实际 observation、已选 raw 和历史 mask 重评每个合法行为 logprob，与记录值一致。更新前后检查 binding 对象身份及跨 K 的 decision 身份。第二次更新后旧轮 raw/logprob/mask 与保存副本逐项一致。
- Critic 参数和 ValueNorm running mean 在两次更新间有变化。更新二结束时两个活跃 Actor 及 Critic 的原 Adam step 均为 2，两个零 DVM Actor 的 Adam state 为空。Reviewed receipt 的 off-DVM factor 乘子为 1，skip 段保留先前累积。Factor 按既有 HAPPO 语义在每个新 rollout 从 1 开始。
- 独立恢复分支加载第一个 K 的活跃保存，在新 Episode 再完成 K4。consumed_d12 从 4 到 8，记录 1 个 interrupted episode，旧/新 instance 不同，generated_reward=0、generated_terminal=false。该分支未并入主链计数。跨进程恢复及混合 actual 大小已有 R3-C 的独立 CPU 证据。
- 第二用例用 K2 验证两个实际 Actor 的合法 NO_CLAIM。随后故意只提供 3 个 interval，driver 拒收并标记 poisoned，consumed_d12 保持 2。该失败是负向断言。首轮新用例 2 passed / 5.70s；加强概率、恢复、factor、GAE 与交接顺序后最终 2 passed / 5.72s。开发期间未出现需要改写的失败用例，运行输出有既有 Gym 提示。

最终复现命令与结果如下。三个命令退出码均为 0。

```powershell
$p = 'C:/isaacenvs/isaac45_harl/python.exe'
$q = 'source/isaaclab_tasks/test'
& $p -B -X utf8 -m pytest -q -p no:cacheprovider -s "$q/test_cr12_bounded_continuous_training.py"
& $p -B -X utf8 -m pytest -q -p no:cacheprovider "$q/test_cr12_multi_robot_bridge.py" "$q/test_cr12_horizon_last_slot.py"
& $p -B -X utf8 -m pytest -q -p no:cacheprovider "$q/test_cr12_layout_b_integration.py" -k three_robot_authority_reward_collector_and_horizon
```

后两组为受 bridge 变更影响的 CPU 回归，分别 18 passed（另有 6 subtests）/ 24.16s、1 passed / 4.58s。合计 21 项测试。临时 checkpoint 由测试写入临时目录，复现无需历史权重或大日志。

## 5. 证据等级与 C3-B 的最小缺口

| 等级 | 可交接结论 |
|---|---|
| IMPLEMENTED | CPU 可调用的连续 driver、Episode 绑定与 host 回调、原 R3-C 保存/恢复接口。没有改动 installed HARL。 |
| CPU_VERIFIED | 上述两个连续 K、两种中途 terminal、带两个 live binding 的更新、跨版本动作概率、零 DVM、优化进度、恢复和 partial 拒收。M2/N4 的执行反馈与换域是受控 fixture。 |
| NATIVE_VERIFIED（历史） | C1 在真实 E1/M2/N4、H24 验证两个 D12 的原 Collector 提交、TIME_LIMIT pre-reset 和清理。C2-N19 有真实 M3/N50 的 334 个完整 D12/Reward/collector 和 8 个 partial interval；N19 的完成和采集回执均为 0。两者都没有运行本 driver 的优化更新。[C1](../20261116/LIFECYCLE_MRTA_S3_C1_NATIVE_HORIZON_LAST_SLOT_IMPLEMENTATION_REPORT.md) · [N19](../20261120/LIFECYCLE_MRTA_S3_C2_N19_LONG_RUN_WALL_BUDGET_AND_FIRST_REQUEST_NATIVE_RETEST_REPORT.md) |
| DESIGNED_ONLY / MISSING | C3-B 的 Native host 还需把一次 D12 的步进与真实 terminal 后的换域/设备清理接到这两个回调，并保证 K 更新时暂停业务步进。当前 Native 入口尚未调用 C3-A。 |
| NOT_VERIFIED | headless 与原生任务相机共同工作、当前 driver 的 Native 连续更新、真实物理 Episode 重启、动态失败释放及跨机接手、M3/N50 全流程与论文训练效果。UNRECOVERABLE_FAILURE 仅沿用已有 typed terminal / 真终止语义，本轮未生成新的物理失败路径。 |
| KNOWN_BLOCKER / UNKNOWN | M3/N50 的三首请求在 N19 的高构型定位出现原 command rejection，N30 的单机撤速复验也停于原条件。N31 已修复诊断记录并完成 CPU 验证。具体 drive/solver 物理原因以及相关 pair 的可执行性仍需证据。此前有限 Probe 的回执与封存结论继续按各自范围解释。[N20](../20261120/LIFECYCLE_MRTA_S3_C2_N20_JOINT_TRACKING_REVIEWER_AND_PROBE_CLOSEOUT_REPORT.md) · [N30](../20261120/LIFECYCLE_MRTA_S3_C2_N30_HIGH_CONFIGURATION_NATIVE_RETEST_AFTER_JOURNAL_REPAIR_REPORT.md) · [N31](../20261120/LIFECYCLE_MRTA_S3_C2_N31_HIGH_CONFIGURATION_RESPONSE_ALIGNMENT_AND_SIDECAR_REPAIR_REPORT.md) |

**重要研究与物理约束净增量为零。** 新入口的来源、行为版本、未步进初态、连续 decision 及完整 D12 校验用于防止重复训练或跨域错配。执行失败判定、回报、Actor 最低样本数、NO_CLAIM、Camera 成功条件、pair failure 与 HAPPO 数学沿用既有定义。

**C3-B 建议。** 待独立 Review 和单独授权后，先在已知 E1/M2/N4 上运行一个短 headless Native 宿主，真实创建任务 Camera。可选 H24、K3、两个 K，共 6 个真实 D12（72 个业务 interval）。用原生日志对齐 terminal 的旧域 sidecar/ACK 与 collector、换域后的首个真实动作、活跃 K 边界的 binding/控制器/Camera 身份，以及两次 S10/update index。该配置用于暴露交错边界，任务完成和 fresh RGBA 仅按实际发生记录。正式 E1/M3/N50 还需可执行的场景与相机回执、同一容量 checkpoint 的该规模接入及端到端预算验证。此次 App、Native Physics 和正式训练运行次数均为 0。阶段停在 C3-A，等待 GPT 独立 Review。
