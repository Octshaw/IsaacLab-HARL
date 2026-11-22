# S3-L2-B Native Normal Completion and Reward Verification Design Report

2026-11-21 · DESIGN / TARGETED READ-ONLY AUDIT · **DESIGNED_ONLY，等待 GPT 独立 Review**

**建议下一次优先 A**。在已有 4/4 先例的 staggered E1/M2/N4 上，用 nearest 自然分配，取得同一次运行中首笔 Native Complete、原 Reward Ledger 收据和紧随其后的合法 OPEN。这个小目标可以逐笔验明真实正奖励的来源。历史记录已经覆盖四任务执行，缺的是当场结算的收据。B 留给下一项明确需要证明「正完成项进入实际 HAPPO 更新」的 L2 验证。若审阅决定直接承担 B 的长运行和零完成风险，一次 B 的成功也覆盖共用的业务—奖励链，可跳过 A 专场。

本轮仅做静态核对和文档交付。Native App 0，正式训练更新 0，新 CPU 实验 0，生产代码、配置、Git 索引及引用写入均为 0。候选预算供技术验证审阅，正式论文超参数、L3 评价和 Native 运行授权均留待后续。

## 1. 基准及证据边界

仓库 `E:/Project/IsaacLab_HARL`，本地 `main@893dd77a318cb922add1e620453fca3137e89353`，领先本地 `origin/main` 引用 3 个提交，暂存区为空。工作树有既有 Camera、Bridge、Runtime、handoff、carrier 及 policy 表示等修改，也有未跟踪的 bounded 连续训练、配置读取、Native host、CLI、配置、测试与报告。11 月 18 日历史副本删除和较早实验改动亦已存在。HEAD 本身不足以复现此次审查的完整源码。实验树 `logs/scan_assignment/` 仍由 .gitignore 整体排除；本轮只读取其中指定证据。C3 手动里程碑文件范围沿用 L2-A 报告，Git 提交由用户决定。[L2-A]

| 等级 | 可独立复核的结论 |
|---|---|
| IMPLEMENTED | 原 Camera FSM、Authority/Resolver、Adapter、Facade、团队 Ledger、10 个独立 Actor 与 1 个集中 Critic、固定 K collector、Reviewed update、R3-C checkpoint 和 Native host 均有当前工作树源码。 |
| CPU_VERIFIED | L2-A 的 9 项定向检查通过。实际 10/300 Actor 在 M2/N4 CPU fixture 自然取得 r1/t3。模拟 RGBA 经原 FSM，第二槽 (15,27] 的 Authority receipt 3 与同槽 Critic 奖励 0.9996 对上。K3 的团队奖励依次为 −0.0004、0.9996、−0.0004，下一槽排除 t3。独立 nearest 测例取得 r1/t2 非终态业务收据，重复结算被拒。Reviewed 更新抵达 S10。物理与 RGBA 输入均来自 CPU fixture。[L2-A] · [CPU 定向测试] |
| NATIVE_VERIFIED（历史） | 11 月 14 日 GUI/D3D12 的 staggered nearest 完成 4/4，四个匹配的原图及独立归约留存。11 月 21 日 R2 在 M3/N50、C3-C-C 恢复到 M2/N4，各运行两个 D12 并完成一次 10/300 S10 及 checkpoint。四槽均为 ΔComplete=0，各 −0.0004。两个场景、两次启动、不同 Episode。[四任务报告] · [R2] · [C3-C-C] |
| KNOWN_BLOCKER | 默认 nearest CLI 没有独立业务 Ledger 的 admission/settlement 发布。现有 K2 子代的剩余优化预算也无法覆盖历史参照长度。这两处有明确原因，均不构成物理完成故障。 |
| DESIGNED_ONLY / NOT_VERIFIED | 本文设计的 A 接线、可选非终态前缀收尾及 B 长配置尚未实施验证。当前没有同一次 Native 正完成与原 Ledger、下一合法窗口的对账，也没有 Native 正完成进入 10/300 Collector/Critic/S10 的实证。 |
| UNKNOWN | 当前工作树是否重现 r1/t2、Headless 长扫描中独立渲染机会及 OFF 能否如期取得、B 的自然分配与首正奖位置、长 K 的耗时/峰值，以及策略收益均未知。历史成功只属于所记录的运行。 |

协议 v0.2 定义完整 D12、终态及人工 H 预算；v0.2.1 区分技术实例与正式研究规模；v0.3 区分固定 capacity 与可变 Actual、有效行及历史行为。本文使用 E1/M2/N4 作技术取证，开发容量 10/300，正式研究起始规模 E1/M3/N50。L1 已验证优化闭环，L2 追踪任务事件，L3 再检验策略效率。[协议 v0.2] · [研究规模 v0.2.1] · [容量修订 v0.3]

## 2. 历史完成的可定位证据

11 月 14 日原运行的代码基线为 `5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843` 加当时工作树。最早的 r1/t2 为 claim 0，真实 transport 自约 0.016667 至 7.541667 仿真秒，8.541667 秒开始 arm positioning。下表区分仿真、产品和墙钟三个时钟。[历史事件] · [任务索引] · [四任务报告]

| r1/t2 事实 | 原始定位 |
|---|---|
| ON、fresh | Physics 3545 / 29.541668 s 发出 ON，3546 / 29.550002 s 有 `m2_camera_data`。任务 Camera 为 `/World/CR12_1/link_6/SingleViewCamera`，产品尾名 `CR12_R1_Capture`，source/rendering frame 3570，ReferenceTime 3570/30，rendering_time 29.550002 s。元数据保留 ON 后 NEW_FRAME、SWH/ReferenceTime 对齐和 post-super clone。接收时姿态不能外推成精确曝光姿态。 |
| OFF 请求与确认 | 原 trace 的 `m2_camera_off_requested` 记录仿真 29.550002 s，requested_wall_time 1794636956.810594。序号 517698 的 OFF observation 已为 SUCCEEDED_OFF，outer 3576，累计 30 个真实 quiet opportunity，confirmed_wall_time 1794636973.133954，距请求约 16.32 墙钟秒。这里的 30 是历史观测值。历史全局 opportunity token 来自 viewport 产品，和任务 RGBA 的产品可分别追溯。 |
| 完成交付 | 起点 Physics 2，结束 Physics 3578 / 29.816668 s，相差 3576 个间隔，即 298 个完整 D12。Authority receipt 298。`evaluation_tasks.csv` 指向 `probe_trace.jsonl` 序号 517982 的 `m2_block_complete`，字节区间 [2159644218,2159651856)。同一请求随后保存 PNG、Camera retire、Adapter retire。独立复核 verified=true、complete=true。 |
| 其余交付 | r0/t1 在 Physics 4562、38.016669 s、收据 380；r1/t3 在 7082、59.016670 s、收据 590；r0/t0 在 10526、87.716671 s、收据 877。只在全队完成处观察到一次 terminal ACK。 |

原图、metadata、原始 trace 定位与独立审阅可用于挑选下一次场景和核对读取器。当前 C3 M2/N4 配置用按任务顺序计算的 taskset SHA-256 `f2abd958fc1b2dc911f7d294c4ba6f376b68a73d2af04773c0f784e9ebf07d7b`。11 月 14 日 metadata 的 scenario 文件 SHA-256 为 `74cc14b45f956e8105515e3cf6526626fdcd684d4c8c51c42519482cba8910d3`。两种摘要的输入不同。新运行应各取自身 scenario、taskset 和 goal 身份，历史图像或序号不能签发新运行的 Ledger 收据。[子代原配置] · [任务索引] · [独立复核]

## 3. 路线选择

| 比较项 | A · nearest Native + 业务 Ledger | B · fresh 10/300 Native on-policy |
|---|---|---|
| 实际新增结论 | 已知分配方式下，一次自然真实完成被原 Ledger 恰好记一次，下一 OPEN 排除已完成任务。 | 若 Actor 自然完成，同一条行为历史可从真实正奖追到集中 Critic、returns 和包含该槽的 S10，同时取得共用的业务证据。 |
| 软件增量 | 增加可选的 nearest 业务 Ledger 所有者，在 Bridge 三类生命周期接点调用原 API，写最小差异收据。下一窗口复用既有快照。 | 学习接线已有。另建版本化 fresh 配置与独立输出根，复用训练入口；若现有序列化缺少身份/下一掩码/完成槽 Critic 值，只投影现存对象。 |
| 行为来源 | 原外部 solver、原 mask/Resolver。无 Actor behavior logprob、ratio、Actor loss 或训练更新。 | 真实 Actor 在当次 mask 采样，含合法 NO_CLAIM、冲突和 forced 行；仅 DVM 有效行参加原 Actor loss。Critic 消费每个完整团队槽。 |
| 成本与风险 | 历史 r1/t2 有先例，首笔的历史墙钟已接近半小时。可复用相同 GUI/D3D12 执行路径；当前版本、相机时序、关闭与负载仍有差异。 | 需要连续数百槽的机会、固定 K 的更新与存盘。可能选择其他 pair、延后 Claim 或始终无正奖；长 K 的内存、吞吐和 Headless OFF 均待测。 |
| 重复与取舍 | 四任务 4/4 并非 A 的新增成果，只为首笔实时 Ledger 及下一 OPEN 取证。 | 无需重做 K2 技术 smoke；B 只在确需 on-policy 正完成项时运行。同一 B 若已提供全链，可直接结案共用部分。 |

优先 A 的原因是当前待判定的问题可以用一个有历史定位的 Native 交付回答。若 B 到预算上限仍无 Complete，只能说明该预算内的实际选择、覆盖和零完成奖励，无法据此诊断 Ledger。A 对未知结果的定位更清晰。后续 B 可沿用同一收据格式和物理场景，不能导入 A 的动作、logprob 或奖励作训练样本。

## 4. 最小软件工作及业务顺序

1. **登记 admission。** 未来可在历史入口 `run_cr12_integrated_demo.py` 的运行配置中显式启用业务观测选项，经现有 `run_multi_robot_baseline` 传到 Runtime 创建 `MultiRobotLifecycleBridge` 的位置（约 1157 行）。每个运行域在首个业务 transition 前构造一个 `Cr12TeamRewardLedgerV1(run_instance_id=bridge.run_instance_id, current_read_port=bridge.domain.current_read_port)`，借用与学习路径同一 domain。Bridge 的 `set_business_origin`（约 354–364 行）登记首槽；后续 `begin_block` 在获得 `_pending.runtime_pending.admission` 后、只在已有 origin 时登记（约 308–311 行）。均以 `_admission.admitted_publication`、真实业务起步 physics 执行 `begin_transition`，逐完整槽配对。第一笔 OPEN 可能早于业务原点，按 OPEN 时间记首槽会多算或重复。未启用的 baseline 仍沿现有 facade reward=None 语义工作。[Bridge] · [Ledger] · [CPU 定向测试]
2. **只结算原 outcome。** `_finish_block` 验完真实 12 个间隔，在原 completion_guard 内取匹配的 prepared revision/custody，调用 Adapter.record_pending/build_report、port.finalize_execution_transition。退出 guard 后与当前学习路径的 complete_reward 同位（约 486–490 行），调用同一 Ledger 的 `complete_transition(admission, outcome, physics_step_after)`（按现有关键字接口），保有返回 receipt 对原 result 与 admitted publication 的引用。每个无完成槽同样结算，partial、异常中止按现有错误路径保留证据。I/O 在 guard 外。业务收据走独立输出，nearest 不挂载 collection/learner。[Bridge] · [Adapter] · [Ledger]
3. **交付、保存和退役。** Bridge 按 outcome 调用 `ack_authority_deliveries`，拿 exact delivery receipt；`on_delivery` 以该 pending custody 写原 PNG/metadata；Camera 先 retire，同一 binding 和 receipt 再交给 Adapter retire。Ledger 的结算点早于这两个 retire。若落盘或退役失败，分别报告已发布 Authority、已结算 Ledger 和未完成环节，不能补发完成或补奖。[Bridge] · [Runtime] · [Camera team]
4. **观察下一状态。** 非终态时 `facade.finish_pending_step` 消费当前 pending，随后清理本槽。待 fence 回到 OPEN，用 `capture_learning_bundle()` 或紧随其后的 `begin_block` 已取得的 bundle，在新 Proposal/Claim 前复制 current publication、task state、ownership、DVM 和合法 mask。比对 t 已 COMPLETED、owner 为 −1、相关实际行均不可领取；保留其他任务及有效行。不可只看某个当时为 forced 的机器人整行。业务观察可写在新 OPEN 生成的原日志，另引用前一 transition key。[Facade] · [Bridge]
5. **全队终态另取证。** SUCCESS 先结算原 outcome、逐项 exact ACK/退役，再逻辑 rebuild（不加 Physics），`finish_pending_step` 才产出终态历史及 terminal ACK。最终任务状态从旧 outcome/pre-reset 读；rebuild 后的 AVAILABLE 属新 generation。真实 H 上限未完成时走原 TIME_LIMIT、terminal_without_reset 及 pre-reset bootstrap 支路。首笔普通非终态无 terminal ACK，bootstrap 读 NEXT_CURRENT。GPU/业务释放、逻辑重建及 App 关闭分别记账。[Bridge] · [Facade] · [Returns]

Ledger 按 admitted owner、completion signals、completed_tasks 与 TASK_COMPLETED 事件取 ΔCompleted，奖励为 `ΔCompleted − 0.004 × Δτ_seconds`。D12 为 0.1 s：一项新完成得 0.9996，无完成得 −0.0004；同一槽两项新完成按原计数。Ledger 自带已消费 transition 和每 Episode 的已完成任务集合。L2-A 已验证重复拒绝，Native 核对连续收据及下一槽（如实际执行到），不主动重复投递真实请求。学习路径已经在 `BoundedTrainingEpisode.begin_reward/complete_reward/complete`、`owner.append` 实现这条链。B 无须另挂 A 的 Ledger。[Ledger] · [学习 driver] · [Collector]

## 5. 首笔交付的最小收据

建议输出一条小型关联记录，指向已有 evidence 文件、行或 byte offset。下表是离线审阅用字段，不构成新的执行判据。相同 request 可跨许多 D12，Claim 所在槽通常早于 Complete 槽；跨 Episode、跨运行都不能只按 task ID、收据号或 Python 对象地址关联。

| 证据及最小字段 | 观测位置及关联方法 |
|---|---|
| 运行、Episode、任务集 | 记录 run/attempt、Stage/namespace、env、episode_generation、版本与工作树基准、scenario 身份/摘要、taskset 摘要与 ordered robot/task IDs。B 附 capacity/actual、配置版本、fresh/parent manifest 来源。[训练配置读取器] · [Native host] |
| 决策到执行 | OPEN/P2 publication/store version 与 window、robot/task、DVM、可选任务、raw proposal、decoded、resolver winner/effective、Claim token、claim 前后 store version、goal/capture/request ordinal/attempt。原 binding 把早期 Claim 连到本槽正在执行的任务；同时记录本槽可能为 forced Continue 的行为。[Bridge] · [Adapter] |
| 物理和图像 | 原 transport 开始/到达、arm 定位/hold、共同 physics step/sim time、D12 双端与完整间隔。Camera prim、owned render product、ON 基准、NEW_FRAME/SWH/reference time、rendering frame/time、请求 generation、fresh custody/revision、OFF 请求与真实机会/确认、原 RGBA 与 PNG 各自摘要、shape/metadata 路径。定位终端与相机记录按 binding 与来源时钟相连。[Runtime] · [Camera owner] · [Camera team] |
| Authority 与交付 | 原 finalize result 的 env/episode/transition generation、facts_consume_token、authority_receipt_id、completion signals/events、completed task/owner、terminated/truncated/reason；exact receipt 与 pending/custody 对同一 result/binding，原图回执、Camera 和 Adapter 各自 retire。另存 terminal ACK 数及关联的旧终态历史（若有）。[Bridge] · [Adapter] |
| Ledger 与下一 OPEN | `Cr12TeamRewardReceiptV1` 的 contract_version、run_instance_id、transition_key、token、authority_receipt_id、completed_task_owners、physics_step_before/after、delta_seconds、delta_completion、team_reward。运行内保留 `receipt.result is outcome` 及同一 admitted publication 关联的事实，持久化用上述稳定键。指向下一 OPEN 的 publication/version、task state、ownership、DVM、原始合法 mask/shape；终态单列 pre-reset 和下一 namespace。[Ledger] · [Facade] · [Bridge] |
| 仅 B 的学习历史 | rollout/update index、slot、pre-update behavior_policy_version、actual/capacity 编解码、robot_valid/task_valid、历史 mask/合法下标、raw/logprob、DVM、effective、behavior digest 与原 Ledger key。用相同 namespace/key 对齐 collector record 和本槽 critic_buffer 的实际 reward、bootstrap/returns 来源，索引至 S10 事务摘要、actor order/factor、checkpoint manifest。团队奖励广播给实际 agent，Critic 每环境每槽取一次。本槽完成机器人的 forced/padding 行不进入 Actor loss，早期 Claim 保留其当时行为版本。[Native host] · [训练入口] · [Collector] · [Returns] |

已有 `m2_block_complete/m2_receipt/m2_artifact_saved/m2_camera_retired/m2_adapter_retired`、完整原图 metadata 和执行事件直接复用。B 的 `training.json` 已有每槽 reward、authority id、行为/掩码、keys 和每更新 S10、critic_slots。仅凭 critic_slots 数量不能证明具体正值已写入 Critic；从已存在的该槽 buffer、history record 和 next_decision 投影相应值。A 的新增持久化集中在 Ledger 与两个窗口的关联。无需增加一次采样、Camera 读回、控制调用或在物理回调中做序列化。[Native host] · [训练入口] · [历史事件]

## 6. K、H、更新与 checkpoint 的预算

D12 = 12 次业务 Physics 间隔 = 0.1 仿真秒；H 以**每个 Episode 的业务 Physics 间隔数**计，K 以**每次 rollout 收满的 D12 数**计。累计槽数 = K × 实际执行的更新次数。单一任务可用的连续执行时间受 Episode 余量、自然终态、整个执行预算共同限制。跨 Episode 的总槽数不能加到同一个 binding 的运行时间上。[学习 driver] · [训练配置读取器]

| 项目 | 当前 C3-C-C 子代 | B 的独立技术候选（DESIGNED_ONLY） |
|---|---|---|
| 身份与来源 | 10/300，M3/N50 父代恢复至 M2/N4，H120、K2。 | 建议配置名 `cr12_bounded_training_10_300_m2n4_l2_completion_fresh_v1.json`；E1，Actual M2/N4，沿用上述 staggered taskset/ordered IDs，10 个原独立 Actor、1 个原 Critic，seed 20261114 单次，mode=fresh，checkpoint_input=null，独立新 attempt 下 checkpoint_output="."。 |
| H 与 K | H120 = 10 D12 = 1 s；每次 K2 = 0.2 s。 | H6144 = 512 D12 = 51.2 s；K32 = 3.2 s/更新。H 是 12 的倍数且低于原场景 20580 间隔。允许同一 Episode 连续穿过多个 K。 |
| 总调度与本次预算 | 总更新 8、已完成 2、next=3；余 6×2=12 D12，跨 Episode 合计最多 1.2 s。 | 从 update 1 起，updates=12、schedule=12，原线性 LR 公式贯穿全谱系。最多 384 D12 = 4608 个间隔 = 38.4 s 业务时间。连续单 Episode 情况下本次先到优化预算，H 仍有余量。 |
| 解释 | 历史 298 D12 为这份子代**全部剩余采集量**的约 24.8 倍。仅拉大 H 不会创造新 rollout 槽，且恢复时旧物理 Episode 已中断。 | 以历史同进度仅作尺度参照，第 298 槽落在第 10 个 rollout（289–320）；该槽最早随第 320 槽完成 S10。384 比历史首笔多 86 槽（8.6 s）。Actor 的首笔可能更晚或完全不出现。 |

A 复用 staggered 场景原 H 上限 20580 业务间隔（1715 个 D12，171.5 仿真秒），只需一次自然交付及下一 OPEN 作为业务取证目标。A 无 rollout K，更新预算为 0；历史第 298 槽是估算参照，不能充当触发完成或停止的时间阈值。

**连续性有两层。** 单进程内，driver 对非终态沿同一 episode 抬升下一 OPEN；K 满时 Native parked，核对 update 前后相同 stage/clock、binding、controller、camera 和 store version。完成更新后才由新行为版本在下一 OPEN 采样。已占有的任务继续按原状态机执行，K 边界无释放、重置或额外 Physics。一个 rollout 内允许真实 SUCCESS/TIME_LIMIT 后经 terminal history/ACK、更换 Stage/namespace，再收下一 Episode 的足量槽；终态用原 zero/pre-reset bootstrap，未终态保留真实 NEXT_CURRENT 或 K 尾 bootstrap 语义。每个行为版本是各自 rollout 的 `bounded-happo-before-update-{index}`，早期真实 Claim 与晚期 Complete 可能分属不同版本。只能在各自原槽上解释 actor loss、GAE 和 credit，不能把历史 Claim 移到正奖槽或跨版本重算成新动作。[学习 driver] · [Native host] · [训练入口] · [Returns]

**恢复的是优化状态。** R2 的 checkpoint_1 与 C3-C-C 的 checkpoint_2 各有自己的 latest 指针和 generation_00000000。其 manifest SHA-256 分别为 `62b246e97edd66891b1429631b37c059bd84e5a57c1eed8ba77ab75e16207ee4` 和 `92fbcef4724485a7eb8059ec4c03fa1e597bbce9dbafecf667085642ff69f09a`，子代另存父来源。历史严格读回已完成，本轮核对磁盘上的指针和 manifest，不加载权重。子代累计 4 槽，LR 0.000375，下次 actor order seed 20261116。恢复校验覆盖 capacity、模型/优化设置、buffer K/E、奖励合同、总调度、更新和样本计数等；已消费槽数与已完成更新×K×E 相符。扩大 K、换 schedule 或重置 Adam/LR 后重用子代身份会破坏该解释。[父指针] · [子指针] · [Checkpoint] · [C3-C-C]

B 只从 fresh 的原初始化开始；同 seed 有利于追踪，不继承父模型，也不保证下一次动作。沿现有 R3-C 在完整更新边界保存全部 Actor/Critic、各自优化器、ValueNorm、RNG、顺序/LR/progression、计数与 manifest，在自己的谱系内严格验证和恢复。未终止时类型为 optimization_state，重新开进程只能以记录中断、无额外 reward/terminal、新物理 Episode 的方式继续；不能把前次停机时的占有、相机请求或 Physics 时长接到下一次。历史 M2/N4 曾保留缺席 Actor 2 的 Adam 和参数，原生跨 Actual 的这一项技术证据仍然独立有效。[Checkpoint] · [C3-C-C]

## 7. 墙钟、资源和日志

| 量 | 已观察值与对下一次的意义 |
|---|---|
| 首笔及全程 | 历史 GUI 从首个 m2_binding 到 r1/t2 的 m2_receipt 约 1735 s（28.9 分钟，不含启动及复核）；全队所属进程 6504.485 s（108.4 分钟），独立归约 972.484 s（16.2 分钟），两项合计约 2.08 小时。首次图像与 OFF 之间单是等待确认已耗约 16 秒墙钟。[历史事件] · [四任务报告] |
| 合同与原生资源 | 原 staggered 合同每 attempt 最多 1 App，constructor 180 s，stage 120 updates/120 s，playing 25624 updates/18245 s，owned tree 18975 s，closing 60 s，measurement 20580 间隔；任务仍用原 20 s 参考/26 s 定位窗口、原 hold、尾部、相机机会/反馈及固定 5 s handoff 管理。该合同还分别预算两个 task camera products、4 次 accepted RGBA 和 retire、受管进程清退。保留原 Stage/Physics/摄像头/回调的生存期和上限，管理墙钟不写入任务奖励或 failed pair。[历史资源合同] · [四任务报告] |
| Headless 与训练 | R2 与子代都以 Headless D3D12、enable_cameras、isaacsim.sensors.camera-0.2.9 启动。constructor 分别 15.024/17.373 s，owned 总计 66.516/61.406 s；各自一次 K2 Reviewed update 8.955/10.648 s，checkpoint 写入 1.891/1.530 s（validate 另行执行），收尾前记录的进程峰值约 6185/6180 MiB。均有受管进程退出证据，Python App.close 返回没有相应正向记录。两个 K2 覆盖的是短物理序列，长扫描与渲染机会另计。[R2] · [C3-C-C] · [父代训练记录] · [子代训练记录] |
| 容量与 I/O | 历史 GUI 的 probe_trace.jsonl 为 6,728,254,899 字节，首个完成块结束时已约 2.16 GB；视频另有 5263 个实际采样帧。K2 的 collector 计数字节 2,646,860（只计指定数组），两个 checkpoint 各约 397 MB。按同量级且每次都保存，B 的 12 个输出约 4.8 GB，仅模型目录，不含原始轨迹。长 K 增加历史数组/临时张量，Adam 状态、活动行数、GPU 进程级峰值与 I/O 成本须以实际数据量衡量。[任务索引] · [四任务报告] · [子代训练记录] · [训练入口] |

排期按**几十分钟至数小时**量级预留：A 的可比较下端是 28.9 分钟的已观察业务前缀，完整历史对照约两小时含归约；B 还需多次大容量更新、写盘与可能不同的路线。这个范围只用于安排机器，不能保证到时有 Complete，失败也可更早退出。K2 的每槽平均耗时没有覆盖实际 transport、持续 hold/图形反馈、ON→fresh→OFF、竞争与长日志落盘，直接乘以 298 会误导。遇到 stale frame、OFF 机会不充分、原生异常或关闭未观测，分别保留最后可信边界、原失败收据、STOPPED/cleanup/exit 的实证；不靠重试改写一次实验结果。

A 优先沿历史 GUI/D3D12 渲染路径降低变数；B 沿既有 Headless driver，静态复核该 experience 的真实独立 render opportunity 来源及 OFF 消费路径。仅加载扩展无法证明长程成功。可省去操作员视频编码、逐帧 viewport 图像、副本和二次全量扫描；若同一 viewport 产品提供 OFF 时钟，应保留产品、更新和可审计 token，只关可独立关闭的录制。优先引用已有 byte offset、摘要和业务事件；保留原 Authority/Camera/Reward/行为与资源收尾证据。若现有 reviewer 需要完整 trace，则保留该 trace，只省派生输出。长配置的 `training.json` 会逐槽重写累计内容，不能把最终文件大小当作总写盘量。[Camera owner] · [Native host] · [历史资源合同]

## 8. 停止方式与实施优先级

**首个 Complete 只是取证里程碑。** 完成槽还需结算、交付、两次 retire、facade 完结以及下一 OPEN 的证据才能验收 A。普通 nearest 的 Runtime 在这些操作后同一 main service 会直接 `_begin_block()`。源码的 probe_completion 另有指定请求与 probe collector 语义，不能把它当作任意 nearest 的首笔停止开关。首选复用正常结束流程：先保存这段已验证前缀，若普通入口无法干净地停在此处，沿原流程到真实全队终态或既定 H，并对新增证据仅审阅一次。这样只须一次 Native 尝试。[Runtime] · [Bridge]

若独立 Review 选择节省后段墙钟，最小可选实现是在完整非终态块结束、pending 已清、另一机器人无未完成的控制调用、下一 OPEN 已只读采样且尚未 admit 新动作时，由外层 owner 停止继续取槽；在 main 合法边界复用既有 seal/stop intent、timeline.stop、STOPPED、source cleanup、Camera 资源 release、App.close 和 Job 收尾，并记录“采集前缀结束、Episode 活跃、其余绑定如实保留”。另外核对原 seal 对非终态活跃 peer 和输出标签的行为；若不能保持原语义，就用上段自然结束方案。仅见收据不能立即关 App，资源 teardown 不能代替任务级 ACK/retire。无合格边界时不强行退出。每个结束步骤按实际观察单列；历史 4/4 的 PHYSICAL_STOP 通用标签仍是 STOP_UNCONFIRMED，App.close 返回亦未观察。该前缀方式尚未验证。[Runtime] · [Native host] · [四任务报告]

B 优先使用已声明的 **12 次完整更新** 和 host 正常 close。若将来另行批准在首笔后缩短运行，也应至少采满所属 K、由原 S10 成功消费该槽并保存、核对真实下一窗口，再在 parked 外层结束本次采集。保留原总调度和 active Episode 语义。部分 rollout 不能算作一次更新；行政收尾不签发 SUCCESS、TIME_LIMIT、terminal ACK、额外 reward 或释放。无自然 Claim/Complete 时，照录合法行为与每槽 reward、窗口和实际预算，结论仅为本次未覆盖；没有选中、有绑定但尚在定位、fresh/OFF 失败、Authority 已提交但导出缺项分别定位到最后可核实的环节。[Native host] · [训练入口]

| 优先级 | 实施顺序与交付边界 |
|---|---|
| P0 · 本轮停止点 | 将本设计交 GPT 独立 Review，确认 A 的业务取证范围及采用原自然收尾或单独审阅前缀收尾。当前不进入 L2-C。 |
| P1 · 审阅后的最小软件工作 | 获实施授权后，只在 nearest owner/Bridge 接入独立原 Ledger、输出身份关联及 next-OPEN 投影，复用原 baseline 主返回值。用 L2-A 已有 fixture 定向检查首槽 origin、非终态、SUCCESS 前结算以及证据写出顺序；无需重跑 L1 矩阵。若选可选前缀收尾，再核对该路径，不为观察结果增加控制 gate。 |
| P2 · 单独授权的 A Native | 新 attempt，原 staggered M2/N4 最近邻、原任务/合同，目标至少一笔真实 Complete → Ledger → 下一合法窗口。审阅一条原始证据链；零完成、部分交付、资源退出不完整均照实报告。授权应明确采用的结束方式；本文不授权启动。 |
| P3 · 后续 L2 的 B | 需要“真实正完成项进入 on-policy 更新”时，审阅并冻结独立 fresh 技术配置与证据输出，再另获 Native 授权。A 已取得的通用证据直接沿用其来源。若先执行 B 且同次已取全链，共用部分不再安排 A。没有最近邻回退、强制 Claim/Release、logprob 替代或干预 mask。 |
| 后续研究 | 长任务序列、多 Episode 中的业务覆盖、更多 pair/任务实例、M3/N50 可完成性及 L3 多 seed、基线、策略有效性和论文消融分阶段处理。 |

研究及执行硬约束净增量 **0**。H/K 和总更新数只界定建议的技术采集预算。上述收据用于解释结果，不改变原任务完成、相机、奖励、执行失败或物理停止规则。

[协议 v0.2]: ../20261116/LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md
[研究规模 v0.2.1]: ../20261116/LIFECYCLE_MRTA_S3_RESEARCH_SCALE_SCOPE_AMENDMENT_V021.md
[容量修订 v0.3]: ../20261116/LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md
[R2]: LIFECYCLE_MRTA_S3_C3_C_B_R2_STAGE_BOUNDARY_OBSERVATION_AND_NATIVE_TRAINING_RETEST_REPORT.md
[C3-C-C]: LIFECYCLE_MRTA_S3_C3_C_C_NATIVE_CHECKPOINT_RESUME_AND_CROSS_ACTUAL_CONTINUATION_REPORT.md
[L2-A]: LIFECYCLE_MRTA_S3_L2_A_NORMAL_TASK_COMPLETION_AND_LEARNING_REWARD_INTEGRATION_REPORT.md
[四任务报告]: ../20261114/CR12_INITIAL_ANCHOR_TRUST_NARROWED_NATIVE_DEMO_REPORT.md
[历史事件]: ../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/demo_events.jsonl
[任务索引]: ../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/evaluation_tasks.csv
[独立复核]: ../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/m2_independent_review.json
[历史资源合同]: ../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/preflight.json
[父代训练记录]: ../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/training.json
[子代训练记录]: ../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/training.json
[父指针]: ../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/checkpoint_1/latest.json
[子指针]: ../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/checkpoint_2/latest.json
[Bridge]: ../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py
[Runtime]: ../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py
[Camera owner]: ../../../../../../../../scripts/environments/_cr12_camera_capture.py
[Camera team]: ../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py
[Facade]: ../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_event_runtime_facade.py
[Adapter]: ../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_execution_adapter.py
[Ledger]: ../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_learning_contract.py
[CPU 定向测试]: ../../../../../../../../source/isaaclab_tasks/test/test_cr12_normal_completion_reward.py
[学习 driver]: ../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py
[Native host]: ../../../../../../../../scripts/environments/_cr12_native_bounded_training.py
[训练入口]: ../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py
[训练配置读取器]: ../../../../../../../../scripts/environments/_cr12_bounded_training_config.py
[子代原配置]: ../../../../../../../../scripts/environments/configs/cr12_bounded_training_10_300_m2n4_native_resume_v1.json
[Collector]: ../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_history.py
[Returns]: ../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_returns.py
[Checkpoint]: ../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_checkpoint.py
