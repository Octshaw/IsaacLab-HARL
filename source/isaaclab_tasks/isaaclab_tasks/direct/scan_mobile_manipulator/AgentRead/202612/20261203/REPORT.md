# Lifecycle MRTA｜离线评估与基线调研阶段归档

第一篇 RA-L 论文 · 离线评估完成于 2026-12-03，2026-12-04 归档，专题暂停。

**交付指标已经能从事件复算。** R16 在 180 s 行政窗内交付 19/50 项；WP4 小场景自然成功，最后交付与全队完成物理收尾相差约 5.48 s。**正式联合分配基线首选 rolling LSAP**，可以固定距离、合法动作和执行链，只改变同拍内多机如何选任务。五份 M3/N50 记录的 9 个多机窗全在各幕开头，LSAP 与原 Nearest 全部同解；小场景留下了一个两者分歧的真实快照。现阶段能确认选择何时不同，策略优劣和故障恢复收益仍缺成对运行证据。恢复专题时，低成本的第一步是查可完整还原候选预计工时的单机窗。

## 两个封存案例

| 运行与提案来源 | 完整 D12 / 业务时长 | Claim / 唯一 Authority Complete | 最后交付 | 结束原因与工期 | 观察窗任务 AUC |
|---|---:|---|---|---|---:|
| S5-C-R16，M3/N50，draw 1。外部指定前缀，各机独立转 Nearest | 1,800 / 180.0 s | 22 / 19，完成率 38% | #1781，post 21374，178.1 s；r1/local33/global52 | #1800/post 21602 行政窗结束，terminated=false、truncated=false、ACK 0。环境 H 为 500 s，完整作业工期留空 | 0.19138889 |
| Observation vNext WP4，M3/N4。外部初始提案 [0,2,3]，后继指定 r1/local1 | 398 / 39.8 s | 4 / 4，完成率 100% | #343，post 4118，34.3 s；r1/local1 | 自然成功。全队物理 Ready 在 post 4776，完整作业工期 **39.783333 s**；成功发布和 ACK 均在 post 4778，**39.8 s** | 0.47801508 |

**R16 的策略身份。** 外部前缀按 global ID 为 r0 的 138→91、r1 的 62→71→69、r2 的 112→9。首轮依次开放 r2、r0、r1。25 个有资格的机器人行中有 7 次外部指定、3 次外部 NO_CLAIM、15 次 Nearest。r0/r1/r2 首次实际使用 Nearest 分别为 #896/#474/#683。核对策略时读 OPEN 的 `solver_measurement.source`；独立奖励账本的总标签 `EXTERNAL_NEAREST` 无法辨认这些阶段。[封存评价 provider](../../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/repro/evaluate.py) · [R16 运行记录](../../20261202/LIFECYCLE_MRTA_S5_C_R16_OPERATIONAL_PARKING_NATIVE_AND_SUSTAINED_PROGRESS_VALIDATION_REPORT.md)

**WP4 的三个终点。** post 4118 已无 owner，r1 仍欠收臂，此后 55 个完整 D12 的奖励合计 −0.022。对承担过作业的机器人取最后一次必要 Ready，与最后交付取较晚者，得到 `T_cycle`。终槽内先出现 r1 的物理 Ready，随后 P2 发布自然成功并产生独立 ACK。两例均从 post 2 开始计业务时间，`t = (post − 2)/120` 秒；398 槽累计 4776 个业务 interval，与 Ready 的绝对 post 编号恰好相同。WP4 无已证实的 global 映射，按运行、env、episode 和 local task 标识交付。[vNext 工期定义](../LIFECYCLE_MRTA_OBSERVATION_VNEXT_RESEARCH_DESIGN.md) · [WP4 封存复核](../LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP4_NATIVE_AND_LEARNING_VALIDATION_REPORT.md)

**指标与固定时限。** Claim 计 Authority 实际提交的 robot/task 边，按 claim token、robot、task 去重，并与 binding 对账。交付取首次有效 Authority Complete，逐项核对 P2 的 `completed_tasks`、completed 收据和独立账本的 `completed_task_owners`。设 N 为该幕实际任务数，C(t) 为到业务时刻 t 的唯一交付数，归一化任务 AUC 为 `Σ max(0,H−tⱼ)/(N·H)`。两例用累计交付阶梯独立积分，与表中结果一致。[论文积分及自然终止定义](../../../../../../../../../RAL/paper/root.tex#L390)

`--auc-horizon H` **只改变 AUC 的积分窗**。汇总中的交付数、完成率、结束原因和成功时刻仍描述完整观察记录。固定 H 的完成率须另按 `tⱼ ≤ H` 计数并除以 N；固定 H 的成功状态须核对 Authority 成功发布时刻是否 ≤ H，若比较物理完工则另查 `T_cycle`。例如 WP4 在 H=35 s 已交付 4/4，成功尚未发布。H 超过自然终止时，AUC 依论文约定维持最终 C；超过行政、TIME_LIMIT 或异常截断的可观察区间时留空，届时的交付或成功状态也不能补作零。

## 现有选择规则与决策机会

Native M3/N50 的学习入口由 `run_cr12_native_bounded_training.py::child` 经 `NativeTrainingHost.advance_d12` 到 `MultiRobotLifecycleBridge.begin_block`。实际比较点是同一份 OPEN 快照发布后、提交 Claim 前。只看真实机器人中 `decision_valid_mask` 为真的行。该行须能接单且 Ready，有至少一项未被占有、许可 Pair 可行、无 failed-pair、通过当拍 Station 检查的 AVAILABLE 任务。继续执行和强制空动作排除在分母外；有资格而主动 NO_CLAIM 仍算一次机会。[正式入口](../../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [决策桥](../../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [合法性投影](../../../../assignment_event_policy_decision.py)

| 规则 | 在一个合法 OPEN 上如何选 |
|---|---|
| Native Nearest | 按 robot ID 升序，各机屏蔽同窗前序机已选任务，取剩余合法边中实测 Scanner 到 WORLD 视点的三维欧氏距离最小者（m）。同价取首个 local ID，无有限候选返回 −1。 |
| Native seeded Random | 同样按机序去重，在本行剩余合法任务中均匀抽一项，无可选项返回 −1。共享 provider 固定 solver seed=17，随机状态跨窗延续。两种规则在有候选时都不会主动抽 NO_CLAIM；该 provider 可调用，M3/N50 的纯 Random 成绩未核实。 |
| 旧 Greedy | 早期 `evaluate_scan_assignment.py` 和 GUI 的 solver 工厂在简化环境使用。以同样机序、同样去重方式最大化 `1/(distance+1e−6)`，同分取首个 local ID。在非负有限距离且无额外浮点并列时与 Nearest 同解。正式 Native provider 只接入原 Nearest 与 seeded Random。 |
| Rolling LSAP | 在同一组有效行及合法距离边上，**先最大化不同任务的领取数，再最小化总距离**。每机有私有 NO_CLAIM 列，非法边为 +∞，私有空动作代价大于整窗合法距离和上界。同等最优按 robot ID、local ID、最后空动作破平局。输出团队提案。 |

规则内去重之后，正式 Resolver 仍按提案成本、robot ID、local task ID 排序，裁决重复任务、站位及已配置的路线冲突。WP4 短 H 续训累计 #512 的三项提案 [31,19,47] 互不相同，r0 因路线、r1 因站位落选，只有 r2 领取。此类拒绝在 Claim 前发生；有 owner 之后的路线 WAIT 也须与失败触发的 Release 分开计数。[Native provider](../../../../../../../../../scripts/environments/_cr12_shared_evaluation_provider.py) · [旧 Greedy](../../../../solvers/greedy_solver.py) · [简化评价](../../../../../../../../../scripts/environments/evaluate_scan_assignment.py) · [正式 Resolver](../../../../assignment_event_proposal_adapter.py)

| 封存身份 | 结算 D12 | 0 / 1 / 2 / 3 台可决策的窗数 | 有效窗 / 有效机器人行 | r0 / r1 / r2 有效行 |
|---|---:|---|---:|---|
| R16 评价 M3/N50 | 1,800 | 1778 / 20 / 1 / 1 | 22 / 25 | 6 / 14 / 5 |
| WP4 标准 H fresh U1 M3/N50 | 256 | 253 / 2 / 0 / 1 | 3 / 5 | 1 / 2 / 2 |
| WP4 短 H fresh U1 M3/N50 | 256 | 252 / 2 / 0 / 2 | 4 / 8 | 2 / 3 / 3 |
| WP4 短 H resume U2 M3/N50 | 256 | 253 / 1 / 0 / 2 | 3 / 7 | 2 / 2 / 3 |
| R9 旧版 on-policy U2–U8 M3/N50 | 1,792 | 1778 / 12 / 1 / 1 | 14 / 17 | 3 / 12 / 2 |
| WP4 外部评价 M3/N4 | 398 | 388 / 8 / 1 / 1 | 10 / 13 | 1 / 2 / 10 |

**M3/N50。** 五份记录的 4,360 个 D12 中有 **46 个有效 OPEN**。9 个多机窗都有候选重叠，且**全部发生在各自 episode 的第 1 或第 2 个 D12**（7 次 #1、2 次 #2）。按机器人、局部/全局任务号和每条合法边距离精确去重，只有 **5 份不同输入**。独立逐机最低与 LSAP、原版顺序 Nearest 与 LSAP，实际均为 **0/9 次分歧**。余下 37 个单机窗中 **34 个至少有两个合法任务候选**（不计 NO_CLAIM）。现有样本有较多单机择项机会，尚未覆盖作业中后期多机联合选择的差异。

**M3/N4。** #1（post 1，seq 324）三机各有 4 个候选。历史指定 [0,2,3]；同拍独立最低为 [3,2,2]，顺序 Nearest 为 [3,2,0]，LSAP 为 [3,1,2]，后两者距离和分别为 11.348158 m、10.421532 m。#215（post 2570，seq 393192）只有 r1/r2 能选同一个 local1，独立最低给 [1,1]，顺序与联合均给 [1,NO_CLAIM]。故两个多机窗中，独立最低有 2/2 次分歧，顺序 Nearest 有 1/2 次。六份记录的 11 个多机窗中，历史实际提案的同任务重复为零。

以上比较使用 `m2_block_begin` 的同拍 `decision_valid`、`legal_mask` 和 `problem.cost_matrix`。全体 56 个有效 OPEN 共 1,372 条合法边；独立穷举 288,667 个可行指派向量，56 窗最优解都唯一，三种规则逐窗核对通过。**这些数值只回答在历史快照上会选什么。** 实际路径、等待、交付及下一次 OPEN 会随后改变，更换策略后的完成率或工期须用独立轨迹验证。[R9 原始运行报告](../../20261201/LIFECYCLE_MRTA_S5_C_R9_ROUTE_AWARE_NATIVE_ON_POLICY_LEARNING_CONTINUATION_REPORT.md)

## 外部基线的取舍

论文与作者代码按 2026-12-03 已核版本归档。表中“适配”指送入 CR12 共同 Resolver 的方案；本专题未移植或训练外部模型。

| 候选与位置 | 比较价值及主要适配差异 | 论文与实现依据 |
|---|---|---|
| **Rolling LSAP · 正式联合分配基线，首选** | 反复求二分指派。本项目用有效 OPEN 触发、以当拍距离集中出价，保留既有 owner 和空间仲裁。SciPy 1.13.1 提供矩形求解器；触发规则、空动作和代价是本项目适配。 | [反复指派原文 `5.1.1](https://robotics.usc.edu/publications/media/uploads/pubs/347.pdf) · [SciPy 求解器](https://docs.scipy.org/doc/scipy-1.13.1/reference/generated/scipy.optimize.linear_sum_assignment.html) · [SCoBA 作者的反复匹配基线](https://github.com/sisl/SCoBA.jl/blob/e66633dcf044decfb63b2d3cb1b5b059f79cd6ea/src/domains/routing/routing_baselines.jl#L1) |
| **CapAM，ICRA 2022 · 异步单机策略参照** | 单机器人指针输出任务 1…N，公开评测逐步更新状态生成序列。作者按路程及工作量/能力估计下次决策时刻，含逐任务截止期，公开 MRTA 分支屏蔽 depot 0。适配需明确任务编号、NO_CLAIM、Ready 和多机同时可选时的处理。 | [论文](https://arxiv.org/pdf/2205.03321) · [作者评测入口](https://github.com/adamslab-ub/CapAM-MRTA/blob/7a3800c3e0657b03b20bda5070d2d8a8f9c44f66/eval.py#L109-L178) · [状态与 mask](https://github.com/adamslab-ub/CapAM-MRTA/blob/7a3800c3e0657b03b20bda5070d2d8a8f9c44f66/problems/mrta/state_mrta.py#L225-L245) |
| **PARCO，NeurIPS 2025 · 并行提案与冲突处理参照** | 通信层和多指针产生同时提案，默认 handler 按概率保留赢家，落选者回填当前节点。只允许 DVM 有效行提出新任务。截取 handler 前 raw 动作或保留作者 handler 再送共同 Resolver，应作为不同变体标明。 | [论文](https://openreview.net/pdf?id=9F2Cmgo17M) · [作者推理入口](https://github.com/ai4co/parco/blob/a118c704ff10539560578f886bce909ebfe55f94/parco/models/policy.py#L139-L229) · [raw 与 handler 输出](https://github.com/ai4co/parco/blob/a118c704ff10539560578f886bce909ebfe55f94/parco/models/decoding_strategies.py#L155-L204) |
| **SCoBA，RSS 2020 / 期刊 2022 · 失败恢复机制参照** | 条件策略树和跨机协调支持尝试成功或失败后的重新规划。原方法需要机会时间窗与成功概率，作者 benchmark 还按离散步更新；当前 OPEN 缺独立标定的概率，迁移须另接安全退役与 Release。 | [原论文 `4.4](https://iliad.stanford.edu/pdfs/publications/choudhury2022dynamic.pdf#page=8) · [作者分配入口](https://github.com/sisl/SCoBA.jl/blob/e66633dcf044decfb63b2d3cb1b5b059f79cd6ea/src/domains/routing/routing_scoba.jl#L25) |
| **Qin 等，RCIM 2024 · 工业相关工作** | 白车身焊点打磨涉及共享工区、运动包络和新增任务。R16 任务集在回合开始已确定。出版商预览可核对预分配和在线选项；全文成本与包络参数、作者公开实现均未能确认，暂缓数值对照。 | [发表 DOI](https://doi.org/10.1016/j.rcim.2024.102808) · [出版商预览](https://www.sciencedirect.com/science/article/abs/pii/S0736584524000954) |

## 暂停位置与恢复条件

**任务选择（H3）。** 首先可在能还原**该 OPEN 全部合法候选**时间估计及其有效位的历史窗口中，用同一合法集比较“最近距离”与“最短预计执行时间”。两者均须取决策时可见量，注明时间组成和缺失窗；仅有被选边的名义时间或事后实际工时的记录不足以排序。本次只归档该想法。正式比较仍需所有策略使用相同实例、初态、信息、评价时限、mask、Resolver、生命周期和控制链，各自执行；外部前缀统一或分段报告，输出固定窗完成率、AUC、成功率及成功作业工期。

**占有与失败恢复（H1/H2）。** 固定提案规则、相同故障暴露与安全保护，对照持续占有、安全切换、执行失败后是否 Release 并重开。按任务和 claim token 连接失败、旧绑定安全退役、Release、下次可领取、同机重试或异机接手、最终交付，注明哪些失败任务有合格接手机会、哪些在窗末被删失。历史 S3-C 留有 #339 r1/local2 释放并记 Pair 失败、#340 r2 接手后交付的专例；R16 配置 `execution_recovery=None`。尚缺用同一选择规则隔离上述机制效果的成对轨迹。[S3-C 封存见证](../../../202611/20261130/LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md) · [Authority 事务](../../../../assignment_lifecycle_transaction_runtime.py)

## 证据位置与复算

以下路径以仓库根 `E:\Project\IsaacLab_HARL` 为起点。已归档的结论基于当时的工作树（`main@9231644686222f493e4e06a2cf90cdf18471ac33`，含 vNext 工作树改动）及各旧运行自己的冻结输入。每行的目录名与公共前缀 `logs/scan_assignment/`、后缀 `/attempt_01` 拼出完整仓库相对路径。

| 用途 | 封存运行目录名 | 关键定位 |
|---|---|---|
| R16 主评价、OPEN | `s5_c_r16_operational_parking_progress_m3n50` | attempt 根的 `experiment/`。最后交付 #1781 seq 3262862，最后结算 #1800 seq 3296794；`preflight.json` 提供 local→global。 |
| WP4 M3/N4 主评价、OPEN | `20261203_observation_vnext_cycle_m3n4` | `episode_000/experiment/`。#343 seq 627160 交付；#398 seq 724824 物理 Ready，seq 725130 P2 成功，seq 725132 ACK。 |
| WP4 三个 K256，OPEN | `20261203_observation_vnext_m3n50_fresh`；`20261203_observation_vnext_cross_episode`；`20261203_observation_vnext_cross_episode_resume` | 各 `episode_*/experiment/`；`training_slots.jsonl` 映射累计 D12。短 H fresh 的 episode_000 在 #255/post 3062 环境 TIME_LIMIT，P2 seq 471046、ACK seq 471047。 |
| R9 U2–U8，OPEN | `s5_c_r9_u1_resume_m3n50_u8` | `episode_000/experiment/`，1,792 个完整 D12。 |
| R14，异常分类核验 | `s5_c_r14_parking_progress_m3n50` | attempt 根的 `experiment/`。#656/post 7874 为最后结算，post 7881 为后续首错，seal seq 1221413，ACK 0。 |

**持久依赖与专用工具。** 生产 `scripts/environments/_cr12_lightweight_recording.py::read_batches` 逐块核验 SHA-256、前驱链、序号与封存；`scripts/environments/_cr12_shared_evaluation_provider.py::original_solver("nearest")` 加载原版 Nearest。历史 `logs/scan_assignment/20261201_s5_c_r12/repro/review.py::metrics` 有 50 项固定口径的积分，R16 用 `logs/scan_assignment/20261202_s5_c_r16/repro/review_r16.py::main` 调它。它们可作交叉核对。通用运行评价、逐窗完整提案提取、独立穷举及本组运行命令只在专题中找到，四份完整源码见[折叠附录](#restore-source)。复算它们时直接重用上述生产入口。[生产 Journal reader](../../../../../../../../../scripts/environments/_cr12_lightweight_recording.py) · [历史积分实现](../../../../../../../../../logs/scan_assignment/20261201_s5_c_r12/repro/review.py) · [R16 原复核入口](../../../../../../../../../logs/scan_assignment/20261202_s5_c_r16/repro/review_r16.py)

从头生成评价表需要封存的压缩 Journal、`nearest_reward.jsonl`、`preflight.json` 及宿主 `native.json`；提取决策窗需要对应 Journal 内完整 mask 与成本。仅有源码的克隆不含这些本机实验材料。缺 Journal 时无法重建事件或逐窗全边；只剩历史摘要时应标“从摘要读取”。全量评价入口适用于 E=1、有独立账本的已封存单幕；仅查终止可用 `--terminal-only`。穷举校验读重新生成的 CSV。环境使用已有 CPU Python、NumPy、SciPy 1.13.1 和 Torch。

**恢复命令。** 从仓库根运行。下段从本文提取四个代码块至 `temp/replay/`，逐个校验 SHA-256；最后一行重建两份主评价、两次终止核对、六次运行的 OPEN 表及穷举结果。输出在恢复目录的 `results/` 内。只读归档无需执行。

~~~powershell
$topic = 'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202612/20261203/MRTA_EVAL_BASELINES'
$report = Join-Path $topic 'REPORT.md'
$work = Join-Path $topic 'temp/replay'
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
@'
from hashlib import sha256
from pathlib import Path
import re
import sys

report, work = map(Path, sys.argv[1:])
text = report.read_text(encoding="utf-8")
pattern = r"^<!-- source: ([\w./-]+) sha256: ([0-9a-f]{64}) -->\n~~~~\w+\n(.*?)^~~~~$"
blocks = re.findall(pattern, text, re.M | re.S)
expected = {"reproduce.ps1", "scripts/evaluate_runs.py", "scripts/open_windows.py", "scripts/check_window_results.py"}
if len(blocks) != len(expected) or {name for name, _, _ in blocks} != expected:
    raise ValueError("Missing or unexpected source blocks")
for name, digest, body in blocks:
    data = body.encode("utf-8")
    if sha256(data).hexdigest() != digest:
        raise ValueError(f"Checksum mismatch: {name}")
    target = work / name
    if target.exists() and target.read_bytes() != data:
        raise FileExistsError(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    print(name, digest)
'@ | & $py -B -X utf8 - $report $work
if ($LASTEXITCODE -ne 0) { throw 'Source recovery failed.' }
& (Join-Path $work 'reproduce.ps1') -Python $py
~~~

例如只核对 R16 的 120 业务秒 AUC，可在恢复源码后从仓库根执行以下命令。独立的 `--out` 避免覆盖默认两例汇总。只读 `eligible_windows.csv` 即可复查 34/37 的分母与分子，按 episode 局部 `block` 查看 9 个多机窗的位置。

~~~powershell
$r16 = 'logs/scan_assignment/s5_c_r16_operational_parking_progress_m3n50/attempt_01'
& $py -B (Join-Path $work 'scripts/evaluate_runs.py') $r16 --auc-horizon 120 --out (Join-Path $work 'results/H120')
$w50 = @(Import-Csv (Join-Path $work 'results/windows/eligible_windows.csv') | Where-Object { $_.run -notlike '*cycle_m3n4*' })
$solo = @($w50 | Where-Object { [int]$_.n -eq 1 })
$solo.Count
@($solo | Where-Object { @(ConvertFrom-Json -InputObject $_.legal_counts)[0] -ge 2 }).Count
$w50 | Where-Object { [int]$_.n -gt 1 } | Group-Object block | Select-Object Name,Count
~~~

也可以独立调用历史积分实现核对 R16。以下只读原始输入并把结果输出到终端，从仓库根运行，无需先恢复附录。

~~~powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -c "import sys; from pathlib import Path; sys.path.insert(0,'logs/scan_assignment/20261201_s5_c_r12/repro'); import review; run=Path('logs/scan_assignment/s5_c_r16_operational_parking_progress_m3n50/attempt_01'); cfg=review.read(run/'preflight.json'); ids=cfg['instance']['instance']['local_to_global']; print(review.metrics(review.analyze(run,ids,cfg['job']['blocks']))['normalized_completion_auc'])"
~~~

<a id="restore-source"></a>

## 附录 · 可恢复的复算源码

每个折叠块保留一个原文件的完整 UTF-8 文本，使用 LF 换行并保留末尾换行。路径相对于复算工作目录。归档时重新打开本文，执行文内恢复命令，四个提取文件与原件逐字节一致。随即使用恢复出的入口读取原始封存 Journal，重新生成的 10 张 CSV 及穷举校验输出均与清理前文件的 SHA-256 一致。

<details>
<summary><code>scripts/evaluate_runs.py</code> · 结算、交付、AUC 及终止分类</summary>

<!-- source: scripts/evaluate_runs.py sha256: a52a6965577c05f41982cc5ccd8aaa5a013f0f062c8b906cfd4044f3402ca10b -->
~~~~python
"""Reduce sealed, single-episode E=1 Native lightweight experiments and their reward ledgers."""
import argparse
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

TASK = Path(__file__).resolve().parents[1]
ROOT = next(p for p in TASK.parents if (p / "scripts/environments/_cr12_lightweight_recording.py").is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "scripts/environments"))
from _cr12_lightweight_recording import read_batches


def require(condition, message):
    if not condition:
        raise ValueError(message)


def relative(path):
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def read_ledger(folder):
    rewards, acknowledgements = {}, []
    source = None
    with (folder / "nearest_reward.jsonl").open(encoding="utf-8") as f:
        for line_number, line in enumerate(f, 1):
            row = json.loads(line)
            if row["event"] == "source":
                require(source is None, "More than one policy/episode header")
                source = row
            elif row["event"] == "reward":
                block = row["block_index"]
                require(block not in rewards, f"Repeated settled reward at block {block}")
                rewards[block] = row, line_number
            elif row["event"] == "terminal_ack":
                acknowledgements.append(row)
    require(source is not None and source["scenario"]["E"] == 1, "Expected single-env evaluation source")
    return source, rewards, acknowledgements


def episode_folder(run):
    if (run / "experiment").is_dir():
        return run
    children = [p for p in sorted(run.glob("episode_*")) if (p / "experiment").is_dir()]
    require(len(children) == 1, f"{run}: select an individual episode for a multi-episode or unsupported recording")
    return children[0]


def ending(seal, final, ack_reason, phase, planned_blocks):
    host_failed = bool(seal.get("first_failure") or phase == "failed")
    if final is None:
        return "ABNORMAL_STOP" if host_failed else "NO_SETTLED_D12"
    out = final["outcome"]
    reason = (final.get("vnext_cycle") or {}).get("termination_reason", [None])[0]
    if reason is not None and ack_reason is not None:
        require(reason == ack_reason, "Terminal reason differs between P2 and ACK")
    reason = reason if reason is not None else ack_reason
    terminated, truncated = out["terminated"][0], out["truncated"][0]
    require(bool(terminated or truncated) == final["terminal"], "Inconsistent terminal flags")
    if truncated and reason == 3:
        return "ENV_TIME_LIMIT"
    if terminated and reason == 1:
        return "NATURAL_SUCCESS"
    if terminated and reason == 2:
        return "NO_FEASIBLE_TASKS_REMAIN"
    if final["terminal"]:
        return "TRUNCATED_REASON_UNKNOWN" if truncated else "TERMINATED_REASON_UNKNOWN"
    if host_failed:
        return "ABNORMAL_STOP"
    if phase == "administrative_job_boundary":
        if planned_blocks is not None:
            require(final["block_index"] == planned_blocks, "Administrative cap differs from settled block count")
        return "ADMINISTRATIVE_BUDGET"
    return "SEALED_NONTERMINAL_REASON_UNKNOWN"


def event_time(row):
    clock = row.get("clock") or row["source_clock"]
    return clock[0], clock[1]


def inspect_terminal(run):
    """Sealed raw-journal check, also usable when no D12 settled or no evaluation ledger exists."""
    folder = episode_folder(run)
    exp = folder / "experiment"
    files = sorted(exp.glob("*.z"))
    last = seal = ack = last_ref = seal_ref = ack_ref = None
    ack_count = 0
    for header, rows in read_batches(exp):
        for row in rows:
            if row["event"] == "m2_block_complete" and header["kind"] == "d12":
                last = row
                last_ref = files[header["chunk"] - 1].relative_to(run).as_posix()
            elif row["event"] in ("m2_terminal_ack", "m2_horizon_terminal_ack"):
                ack = row
                ack_count += 1
                ack_ref = files[header["chunk"] - 1].relative_to(run).as_posix()
            elif row["event"] == "probe_sealed":
                seal = row
                seal_ref = files[header["chunk"] - 1].relative_to(run).as_posix()
    require(seal is not None, f"{folder}: no seal in the supplied archive")
    native_path = folder / "native.json"
    if not native_path.is_file():
        native_path = folder.parent / "native.json"
    native = json.loads(native_path.read_bytes()) if native_path.is_file() else {}
    out = last["outcome"] if last is not None else {}
    stop = ending(seal, last, None, native.get("phase"), None)
    failure = seal.get("first_failure") or {}
    return dict(episode_directory=relative(folder), stop_reason=stop, host_phase=native.get("phase"),
        last_complete_d12=last["block_index"] if last else 0,
        end_step=last and last["end_step"], end_sequence=last and last["sequence"], source=last_ref,
        terminal=last and last["terminal"], terminated=out.get("terminated", [None])[0],
        truncated=out.get("truncated", [None])[0],
        reason_code=((last or {}).get("vnext_cycle") or {}).get("termination_reason", [None])[0],
        authority_receipt_id=out.get("authority_receipt_id", [None])[0],
        facts_consume_token=out.get("facts_consume_token", [None])[0],
        ack_count=ack_count, ack_event=ack and ack["event"], ack_post=ack and event_time(ack)[0],
        ack_sequence=ack and ack["sequence"], ack_source=ack_ref, seal_source=seal_ref, seal_sequence=seal["sequence"],
        first_failure_category=failure.get("category") if isinstance(failure, dict) else str(failure),
        first_failure_post=(failure.get("clock") or {}).get("post_count") if isinstance(failure, dict) else None)


def evaluate(run, requested_horizon):
    folder = episode_folder(run)
    source, rewards, ledger_acks = read_ledger(folder)
    uid = source["run_instance_id"]
    actual = source["actual_task_ids"]
    robots = source["actual_robot_ids"]
    n = len(actual)
    require(n > 0 and n == source["scenario"]["N"], "Actual task denominator mismatch")
    frozen = json.loads((folder / "preflight.json").read_bytes())
    job = frozen.get("job", {})
    mapping = (frozen.get("instance") or {}).get("instance", {}).get("local_to_global")
    if mapping is not None:
        require(len(mapping) == n and len(set(mapping)) == n, "Invalid local to global mapping")
    native_path = folder / "native.json"
    if not native_path.exists():
        native_path = folder.parent / "native.json"
    native = json.loads(native_path.read_bytes()) if native_path.is_file() else {}
    exp = folder / "experiment"
    chunks = sorted(exp.glob("*.z"))
    seen_blocks, claims, bindings = set(), set(), set()
    delivers, method, origins = {}, set(), []
    endpoints, source_counts = {}, Counter()
    source_extents = {}
    latest_binding, ready_by_robot = {}, {}
    acks = []
    end_time = 0.0
    business_dt = origin = seal = last = last_capture_state = None
    last_delivery_owners = None
    env = generation = None
    for header, rows in read_batches(exp):
        block = header["block"]
        chunk = chunks[header["chunk"] - 1].relative_to(run).as_posix()
        ends = [e for e in rows if e["event"] == "m2_block_complete"]
        require(len(ends) == int(header["kind"] == "d12"), f"Unexpected number of settled D12 in {chunk}")
        if ends:
            last = ends[0]
            w, line = rewards[block]
            out = last["outcome"]
            env_i, gen_i, trans = w["transition_key"]
            if env is None:
                env, generation = env_i, gen_i
            require((env_i, gen_i) == (env, generation) and w["run_instance_id"] == uid, "Episode/ledger mismatch")
            require(gen_i == out["episode_generation"][0] and trans == out["transition_generation"][0],
                    "Transition identity mismatch")
            start, post = last["start_step"], last["end_step"]
            receipt_id = out["authority_receipt_id"][0]
            require(block == last["block_index"] and post - start == 12 and
                    (start, post) == (w["physics_step_before"], w["physics_step_after"]) and
                    receipt_id == w["authority_receipt_id"] and out["facts_consume_token"][0] == w["facts_consume_token"],
                    f"Unpaired authority and reward records in D12 {block}")
            if origin is None:
                origin = start
                business_dt = w["delta_seconds"] / (post - start)
            require(business_dt > 0 and math.isfinite(business_dt), "Invalid reward clock")
            require(math.isclose(w["delta_seconds"], (post - start) * business_dt) and
                    start == origin + 12 * (block - 1), "Nonuniform or discontinuous business clock")
            end_time = (post - origin) * business_dt
            seen_blocks.add(block)
            complete_ids = {i for i, yes in enumerate(out["completed_tasks"][0]) if yes}
            completed = [r for r in last["receipts"] if r.get("outcome") == "completed"]
            pairs = {(r["task_id"], r["robot_id"]) for r in completed}
            require({t for t, _ in pairs} == complete_ids and len(complete_ids) == len(completed) and
                    {r for _, r in pairs} == set(last["complete"]) and pairs == set(map(tuple, w["completed_task_owners"])) and
                    len(pairs) == w["delta_completion"], f"D12 {block}: completion identities differ")
            spot = dict(post=post, sim_s=last["end_time"], business_s=end_time, block=block,
                        sequence=last["sequence"], source=chunk, event="m2_block_complete")
            endpoints["last_settled_d12"] = spot
            for receipt in completed:
                t, r = receipt["task_id"], receipt["robot_id"]
                require(t in actual and r in robots and receipt["run_instance_id"] == uid and
                        (receipt["env_id"], receipt["episode_generation"]) == (env, generation) and
                        receipt["authority_receipt_id"] == receipt_id, "Delivery receipt mismatch")
                key = env, generation, t
                if key not in delivers:
                    delivers[key] = dict(run_id=uid, env=env, episode_generation=generation, local_task=t,
                        global_task=mapping[t] if mapping is not None else None, robot=r, **spot,
                        authority_receipt_id=receipt_id, facts_consume_token=w["facts_consume_token"],
                        claim_token=receipt["claim_token"], capture_id=receipt["capture_id"], reward_ledger_line=line)
                    endpoints["last_valid_delivery"] = spot
                    last_capture_state = last.get("vnext_cycle")
                    last_delivery_owners = out["updated_ownership"][0]
            if last["terminal"]:
                endpoints["environment_terminal"] = spot
        for row in rows:
            event = row["event"]
            if event == "m2_business_origin":
                origins.append(row["physics_step"])
            elif event == "m2_claim_committed" and ends:
                for robot, proof in row["proofs"].items():
                    claims.add((row["token"], int(robot), proof["candidate_task"]["task_id"]))
            elif event == "m2_binding" and ends:
                b = row["binding"]
                require(b["run_instance_id"] == uid and (b["env_id"], b["episode_generation"]) == (env, generation),
                        "Binding identity mismatch")
                bindings.add((b["claim_token"], b["robot_id"], b["task_id"]))
                latest_binding[b["robot_id"]] = b["capture_id"]
            elif event == "m2_block_begin" and ends:
                provider = row.get("method") or source["policy_source"]
                method.add(provider)
                meas = row.get("solver_measurement") or {}
                labels = meas.get("source")
                for robot, valid in zip(robots, row["decision_valid"][0]):
                    if valid[0]:
                        label = labels[robot] if labels is not None else row.get("proposal_source") or provider
                        key = (robot, label)
                        source_counts[key] += 1
                        first = source_extents.get(key, (block, block))[0]
                        source_extents[key] = first, block
            elif event == "vnext_robot_ready":
                post, sim = event_time(row)
                ready_by_robot[row["robot_id"]] = (row["capture_id"], dict(post=post, sim_s=sim,
                    business_s=(post-origin)*business_dt, block=block, sequence=row["sequence"], source=chunk, event=event))
            elif event in ("m2_terminal_ack", "m2_horizon_terminal_ack"):
                post, sim = event_time(row)
                acks.append(dict(post=post, sim_s=sim, business_s=(post-origin)*business_dt,
                                 block=block, sequence=row["sequence"], source=chunk, event=event))
            elif event == "probe_sealed":
                require(seal is None, "Multiple seals")
                seal = row
    require(seal is not None, f"{exp}: no seal in the supplied archive")
    require(last is not None and seen_blocks == set(rewards), "No settled D12 or missing/unmatched reward")
    require(origins == [origin], "Business origin missing or differs from first settled interval")
    require(claims == bindings, "Committed robot/task proposals differ from physical binding identities")
    require(len(acks) == len(ledger_acks) <= 1, "Terminal ACK evidence differs")
    ack_reason = None
    if ledger_acks:
        a = ledger_acks[0]
        require(last["terminal"] and a["run_instance_id"] == uid and
                a["authority_receipt_id"] == last["outcome"]["authority_receipt_id"][0], "Unmatched terminal ACK")
        ack_reason = a["termination_reason"]
        endpoints["terminal_ack"] = acks[0]
    stop = ending(seal, last, ack_reason, native.get("phase"), job.get("blocks"))
    if stop == "NATURAL_SUCCESS":
        require(len(delivers) == n, "Success count differs from actual task domain")
        endpoints["success_publication"] = endpoints["environment_terminal"]
    # Final P2 confirms the full team. Only robots that worked owe a physical return receipt.
    cycle = last.get("vnext_cycle") or {}
    if len(delivers) == n and cycle.get("robot_ready") and all(cycle["robot_ready"][0]):
        if latest_binding and all(r in ready_by_robot and ready_by_robot[r][0] == cap
                                  for r, cap in latest_binding.items()):
            latest = max((ready_by_robot[r][1] for r in latest_binding), key=lambda e: e["post"])
            if latest["post"] >= endpoints["last_valid_delivery"]["post"]:
                endpoints["team_physical_ready"] = latest
            elif last_capture_state and all(last_capture_state["robot_ready"][0]):
                endpoints["team_physical_ready"] = endpoints["last_valid_delivery"]
    d = list(delivers.values())
    h = end_time if requested_horizon is None else requested_horizon
    auc_ok = h <= end_time or stop in {"NATURAL_SUCCESS", "NO_FEASIBLE_TASKS_REMAIN"}
    auc = sum(max(0.0, h - row["business_s"]) for row in d) / (n*h) if auc_ok else None
    last_c = endpoints.get("last_valid_delivery", {})
    ready = endpoints.get("team_physical_ready", {})
    term = endpoints.get("environment_terminal", {})
    success = endpoints.get("success_publication", {})
    ack = endpoints.get("terminal_ack", {})
    tail_reward = math.fsum(row["team_reward"] for b, (row, _) in rewards.items()
                            if last_c and b > last_c["block"])
    summary = dict(run_id=uid, run_directory=relative(run), episode_directory=relative(folder),
        scenario=source["scenario"]["scenario_id"], env=env, episode_generation=generation, actual_robots=len(robots),
        actual_tasks=n, methods="|".join(sorted(method)), ledger_policy_label=source["policy_source"],
        on_policy=source["on_policy"], complete_d12=len(seen_blocks), business_origin_post=origin,
        business_physics_intervals=last["end_step"]-origin, nominal_seconds_per_interval=business_dt,
        evaluated_business_s=end_time, final_post=last["end_step"], committed_claims=len(claims),
        authority_complete_unique=len(d), delivered_fraction=len(d)/n, stop_reason=stop, host_phase=native.get("phase"),
        terminal=last["terminal"], terminated=last["outcome"]["terminated"][0], truncated=last["outcome"]["truncated"][0],
        last_delivery_d12=last_c.get("block"), last_delivery_post=last_c.get("post"), last_delivery_business_s=last_c.get("business_s"),
        physical_ready_post=ready.get("post"), physical_ready_business_s=ready.get("business_s"),
        terminal_post=term.get("post"), success_post=success.get("post"), terminal_ack_count=len(acks),
        terminal_ack_post=ack.get("post"), success_publication_business_s=success.get("business_s"),
        successful_scan_makespan_s=last_c.get("business_s") if success else None,
        successful_job_makespan_s=ready.get("business_s") if success else None,
        full_d12_after_last_delivery=len(seen_blocks)-last_c["block"] if last_c else None,
        settled_reward_after_last_delivery=tail_reward if last_c else None,
        last_delivery_owner_count=sum(owner >= 0 for owner in last_delivery_owners) if last_delivery_owners is not None else None,
        last_delivery_retraction_pending=(last_capture_state or {}).get("retraction_pending", [None])[0],
        auc_horizon_business_s=h, auc_scope="observed_run" if requested_horizon is None else "explicit_horizon",
        normalized_task_coverage_auc=auc, auc_evidence="integrated" if auc_ok else "unobserved_beyond_recorded_prefix",
        seal_sequence=seal["sequence"], first_failure=seal.get("first_failure"))
    end_rows = [dict(run_id=uid, endpoint=label, **spot) for label, spot in endpoints.items()]
    counts = Counter(row["business_s"] for row in d)
    count = 0
    curve = []
    for t in sorted({0.0, end_time} | set(counts)):
        count += counts[t]
        curve.append(dict(run_id=uid, env=env, episode_generation=generation, business_s=t,
                          authority_complete_unique=count, actual_tasks=n, coverage=count/n))
    policies = [dict(run_id=uid, robot=r, source=label, eligible_rows=cnt, first_d12=source_extents[r,label][0],
                     last_d12=source_extents[r,label][1]) for (r,label),cnt in sorted(source_counts.items())]
    print(f"{uid} | sealed D12 {len(seen_blocks)} | committed {len(claims)} | delivered {len(d)}/{n} | {stop}")
    return summary, d, end_rows, curve, policies


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runs", nargs="+", type=Path, help="Archived run/attempt or individual episode directories")
    p.add_argument("--out", type=Path, default=TASK / "results/evaluation")
    p.add_argument("--terminal-only", action="store_true", help="Inspect termination from a sealed Journal even without a reward ledger")
    p.add_argument("--auc-horizon", type=float, help="Common business seconds. Default integrates the observed job window.")
    args = p.parse_args()
    if args.auc_horizon is not None and not (math.isfinite(args.auc_horizon) and args.auc_horizon > 0):
        p.error("--auc-horizon must be finite and positive")
    if args.terminal_only:
        rows = [inspect_terminal(path.resolve()) for path in args.runs]
        args.out.mkdir(parents=True, exist_ok=True)
        with (args.out / "termination_checks.csv").open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        for row in rows:
            print(f"{row['episode_directory']} | {row['stop_reason']} | seal {row['seal_sequence']}")
        return
    runs = [evaluate(path.resolve(), args.auc_horizon) for path in args.runs]
    require(len({r[0]["run_id"] for r in runs}) == len(runs), "Duplicate episode identity across inputs")
    args.out.mkdir(parents=True, exist_ok=True)
    names = ["run_summary", "deliveries", "endpoints", "cumulative_deliveries", "policy_sources"]
    delivery_fields = ("run_id env episode_generation local_task global_task robot post sim_s business_s block sequence "
                       "source event authority_receipt_id facts_consume_token claim_token capture_id reward_ledger_line").split()
    policy_fields = "run_id robot source eligible_rows first_d12 last_d12".split()
    for i, name in enumerate(names):
        rows = [r[0] for r in runs] if i == 0 else [row for r in runs for row in r[i]]
        fields = {1: delivery_fields, 4: policy_fields}.get(i) or list(rows[0])
        with (args.out / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()

~~~~

</details>

<details>
<summary><code>scripts/open_windows.py</code> · 逐窗 DVM、重叠、仲裁与匹配</summary>

<!-- source: scripts/open_windows.py sha256: fa2f8d420edd204d86df758dce268f7cbbe1df495e65ad6bd447eea8728ed5d0 -->
~~~~python
"""Compare proposals on sealed Native OPENs, using the recorded decision-time mask and cost.

Example (repository root): python -B path/to/open_windows.py path/to/attempt_01 ...
Only settled D12s enter the denominator. Output arrays are in eligible robot ID order.
"""
import argparse
from collections import Counter
import csv
from itertools import combinations
import json
import math
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import linear_sum_assignment
import torch

TASK = Path(__file__).resolve().parents[1]
REPO = next(p for p in TASK.parents if (p / "scripts/environments/_cr12_lightweight_recording.py").is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "scripts/environments"))
from _cr12_lightweight_recording import read_batches
from _cr12_shared_evaluation_provider import original_solver


def encode(value):
    if isinstance(value, (dict, tuple, list)):
        return json.dumps(value, separators=(",", ":"), ensure_ascii=False)
    return value


def save(path, rows, fields):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: encode(v) for k, v in row.items()})


def assignment(matrix):
    try:
        _, columns = linear_sum_assignment(matrix)
    except ValueError:  # No assignment under a temporary tie-breaking restriction
        return None
    return columns.tolist()


def matching(cost, mask):
    """Maximum cardinality, then minimum distance; resolve exact ties by robot/task ID."""
    m, n = cost.shape
    matrix = np.full((m, n + m), np.inf)
    matrix[:, :n][mask] = cost[mask]
    # All recorded distances are nonnegative. Losing one real match costs more
    # than the largest possible total distance across this OPEN.
    penalty = (m + 1) * (float(cost[mask].max()) + 1.0)
    matrix[np.arange(m), n + np.arange(m)] = penalty
    chosen = assignment(matrix)
    def objective(cols):
        return (sum(t >= n for t in cols),
                math.fsum(cost[i, t] for i, t in enumerate(cols) if t < n))
    optimum = objective(chosen)
    tied = False
    for i, t in enumerate(chosen):
        guarded = matrix.copy()
        guarded[i, t] = np.inf
        other = assignment(guarded)
        if other is not None and objective(other) == optimum:
            tied = True
            break
    if tied:
        restricted = matrix.copy()
        for i in range(m):
            for t in np.flatnonzero(np.isfinite(restricted[i])):
                trial = restricted.copy()
                trial[i] = np.inf
                trial[i, t] = matrix[i, t]
                other = assignment(trial)
                if other is not None and objective(other) == optimum:
                    restricted = trial
                    chosen = other
                    break
    return [t if t < n else -1 for t in chosen], tied


def task_ids(episode):
    path = episode / "instance.json"
    if path.is_file():
        return json.loads(path.read_bytes()).get("instance", {}).get("local_to_global")
    path = episode / "preflight.json"
    if path.is_file():
        return json.loads(path.read_bytes()).get("instance", {}).get("instance", {}).get("local_to_global")


def global_slots(attempt):
    slots = {}
    path = attempt / "training_slots.jsonl"
    if path.is_file():
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                row = json.loads(line)
                key = (row["episode_folder"], row["block"])
                if key in slots:
                    raise ValueError(f"Duplicate learning slot {key}")
                slots[key] = row["global_d12"]
    return slots


def subset(values, robots):
    return [values[0][r] for r in robots] if values is not None else None


def duplicate(values):
    tasks = [t for t in values if t >= 0]
    return len(tasks) != len(set(tasks))


def analyze_open(begin, key, mapping, nearest):
    row = dict(key, post=begin["source_step"], seq=begin["sequence"],
               method=begin.get("method"), on_policy=begin.get("on_policy"))
    valid_rows = begin.get("decision_valid")
    if valid_rows is None:
        return dict(row, evidence="DVM unavailable"), [], []
    robots = [r for r, flag in enumerate(valid_rows[0]) if flag[0]]
    row.update(robots=robots, n=len(robots))
    if not robots:
        return row, [], []
    raw = subset(begin.get("raw"), robots)
    decoded = subset(begin.get("decoded"), robots)
    reason = subset((begin.get("resolution") or {}).get("interpretations"), robots)
    measured = (begin.get("solver_measurement") or {}).get("source")
    row.update(raw=raw, decoded=decoded, effective=subset(begin.get("effective"), robots),
               resolutions=reason, source=[measured[r] for r in robots] if measured else
               [begin.get("proposal_source") or begin.get("method")] * len(robots),
               actual_duplicate=duplicate(decoded) if decoded is not None else None)
    problem = begin.get("problem") or {}
    n = problem.get("num_viewpoints")
    masks = begin.get("legal_mask")
    if n is None or masks is None:
        return dict(row, evidence="full action mask unavailable"), [], []
    if any(len(masks[0][r]) != n + 1 for r in robots):
        raise ValueError(f"Unknown actual action-space shape at {key}")
    mask = np.asarray([masks[0][r][:n] for r in robots], dtype=bool)
    legal = [np.flatnonzero(x).tolist() for x in mask]
    if not all(legal):
        raise ValueError(f"DVM row with no selectable task at {key}")
    if decoded is not None:
        for r, t, choices in zip(robots, decoded, legal):
            if t < -1 or (t >= 0 and t not in choices) or (t == -1 and not masks[0][r][n]):
                raise ValueError(f"Illegal historical proposal at {key}, r{r}, t{t}")
    pairs = []
    for a, b in combinations(range(len(robots)), 2):
        first, second = set(legal[a]), set(legal[b])
        pairs.append(dict(key, r_a=robots[a], r_b=robots[b], size_a=len(first),
                          size_b=len(second), intersection=sorted(first & second),
                          intersection_count=len(first & second), union_count=len(first | second)))
    row.update(legal_counts=[len(ts) for ts in legal], overlap=any(p["intersection_count"] for p in pairs))
    recorded = problem.get("cost_matrix")
    if recorded is not None and problem.get("source_clock") != begin.get("source_clock"):
        raise ValueError(f"OPEN and cost clocks disagree at {key}")
    costs = np.asarray([recorded[0][r] for r in robots], dtype=float) if recorded is not None else None
    edges = [
        dict(key, robot=r, local=t, global_id=mapping[t] if mapping is not None else None,
             cost=None if costs is None else costs[i, t])
        for i, (r, choices) in enumerate(zip(robots, legal)) for t in choices
    ]
    if (costs is None or not np.isfinite(costs[mask]).all() or (costs[mask] < 0).any()
            or problem.get("cost_units") != "m" or not problem.get("source_clock")):
        return dict(row, evidence="legal sets only; complete OPEN distance unavailable"), pairs, edges
    independent = [min(ts, key=lambda t: (costs[i, t], t)) for i, ts in enumerate(legal)]
    # Forced rows have no real candidates at this interface. Compact eligible
    # rows in ascending ID preserve the original solver's selection order.
    order = nearest.solve(dict(num_envs=1, num_agents=len(robots), num_viewpoints=n,
                               available_mask=torch.as_tensor(mask[None]),
                               cost_matrix=torch.as_tensor(costs[None])))[0].tolist()
    joint, tied = matching(costs, mask)
    def distance(proposals):
        return math.fsum(costs[i, t] for i, t in enumerate(proposals) if t >= 0)
    row.update(cost_source=problem.get("cost_source"), evidence="full OPEN mask and recorded costs",
               independent=independent, sequential=order, lsap=joint, lsap_tied=tied,
               independent_duplicate=duplicate(independent), independent_diff=independent != joint,
               sequential_diff=order != joint, sequential_real_m=distance(order), lsap_real_m=distance(joint))
    return row, pairs, edges


KEY = ["run", "episode", "block", "global_d12"]
WINDOW = KEY + ["post", "seq", "method", "on_policy", "robots", "n", "source", "raw", "decoded",
                "effective", "resolutions", "actual_duplicate", "legal_counts", "overlap", "evidence",
                "cost_source", "independent", "sequential", "lsap", "lsap_tied", "independent_duplicate",
                "independent_diff", "sequential_diff", "sequential_real_m", "lsap_real_m"]
PAIR = KEY + ["r_a", "r_b", "size_a", "size_b", "intersection", "intersection_count", "union_count"]
EDGE = KEY + ["robot", "local", "global_id", "cost"]


def summarize(identity, all_rows):
    known = [r for r in all_rows if "n" in r]
    valid = [r for r in known if r["n"] > 0]
    multi = [r for r in valid if r["n"] > 1]
    dec = [r for r in valid if r.get("decoded") is not None]
    resolved = [r for r in valid if r.get("resolutions") is not None]
    res = Counter(reason for r in resolved for reason in r["resolutions"])
    def count(rows, field):
        observed = [r[field] for r in rows if r.get(field) is not None]
        return sum(observed) if observed or not rows else None
    result = dict(run=identity, settled=len(all_rows), known_dvm=len(known), unknown_dvm=len(all_rows)-len(known),
                dvm_histogram=dict(sorted(Counter(r["n"] for r in known).items())),
                valid_windows=len(valid), valid_rows=sum(r["n"] for r in valid),
                by_robot=dict(sorted(Counter(i for r in valid for i in r["robots"]).items())),
                multi_windows=len(multi), multi_with_full_mask=sum("overlap" in r for r in multi),
                multi_with_overlap=count(multi, "overlap"),
                multi_with_decoded=sum(r.get("decoded") is not None for r in multi),
                multi_with_actual_duplicate=count(multi, "actual_duplicate"),
                valid_with_costs=sum("lsap" in r for r in valid), multi_with_costs=sum("lsap" in r for r in multi),
                multi_independent_duplicate=count(multi, "independent_duplicate"),
                multi_independent_diff=count(multi, "independent_diff"), multi_sequential_diff=count(multi, "sequential_diff"),
                valid_independent_diff=count(valid, "independent_diff"), valid_sequential_diff=count(valid, "sequential_diff"),
                decoded_rows=sum(r["n"] for r in dec), actual_task_proposals=(
                    sum(t >= 0 for r in dec for t in r["decoded"]) if dec or not valid else None),
                resolved_rows=sum(r["n"] for r in resolved),
                resolutions=dict(sorted(res.items())) if resolved or not valid else None)
    if not known:
        # No OPEN offered evidence for even the denominator of these questions.
        # Preserve the ledger size and DVM availability only.
        for field in result.keys() - {"run", "settled", "known_dvm", "unknown_dvm"}:
            result[field] = None
    return result


def run(attempt, nearest):
    episodes = [attempt] if (attempt / "experiment").is_dir() else sorted(
        p for p in attempt.glob("episode_*") if (p / "experiment").is_dir())
    if not episodes:
        raise ValueError(f"No episode D12 journal in {attempt}")
    identity = f"{attempt.parent.name}/{attempt.name}"
    slots = global_slots(attempt)
    windows, pairs, edges = [], [], []
    for episode in episodes:
        mapping = task_ids(episode)
        sealed = False
        ep_name = "." if episode == attempt else episode.name
        for header, records in read_batches(episode / "experiment"):
            if header["kind"] == "seal":
                sealed = any(r["event"] == "probe_sealed" for r in records)
                continue
            block = header["block"]
            begin, = [r for r in records if r["event"] == "m2_block_begin"]
            end, = [r for r in records if r["event"] == "m2_block_complete"]
            if (begin["block_index"] != block or end["block_index"] != block
                    or end["end_step"] - end["start_step"] != 12):
                raise ValueError(f"Unsettled D12 in {episode}, block {block}")
            key = dict(run=identity, episode=ep_name, block=block, global_d12=slots.get((ep_name, block)))
            row, pair_rows, edge_rows = analyze_open(begin, key, mapping, nearest)
            windows.append(row)
            pairs.extend(pair_rows)
            edges.extend(edge_rows)
        if not sealed:
            raise ValueError(f"Journal seal missing in {episode}")
    return summarize(identity, windows), [r for r in windows if r.get("n") != 0], pairs, edges


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("attempts", nargs="+", type=Path)
    parser.add_argument("--out", type=Path, default=TASK / "results/windows")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    summaries, windows, pairs, edges = [], [], [], []
    nearest = original_solver("nearest")()
    for attempt in args.attempts:
        summary, w, p, e = run(attempt.resolve(), nearest)
        if any(old["run"] == summary["run"] for old in summaries):
            raise ValueError(f"Duplicate run identifier {summary['run']}")
        summaries.append(summary)
        windows.extend(w)
        pairs.extend(p)
        edges.extend(e)
        print(summary["run"], summary["settled"], "D12", summary["valid_windows"], "eligible OPENs", flush=True)
    save(args.out / "summary.csv", summaries, list(summaries[0]))
    save(args.out / "eligible_windows.csv", windows, WINDOW)
    save(args.out / "candidate_overlap.csv", pairs, PAIR)
    save(args.out / "legal_edges.csv", edges, EDGE)


if __name__ == "__main__":
    main()
~~~~

</details>

<details>
<summary><code>scripts/check_window_results.py</code> · 从合法边穷举核对</summary>

<!-- source: scripts/check_window_results.py sha256: 437575115f684d940ea7fb3892c117a0ab60224f5f22e06e8580b386cc7a2b7c -->
~~~~python
"""Exhaustive, standard-library check of the saved assignment comparisons on small OPENs."""
import argparse
from collections import Counter, defaultdict
import csv
from itertools import product
import json
import math
from pathlib import Path


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def key(row):
    return row["run"], row["episode"], int(row["block"])


def reference(choices):
    """Enumerate all feasible actions, with -1 the private NO_CLAIM of each robot."""
    none_last = max(t for costs in choices for t in costs) + 1
    best, vector, optimum_count, feasible = None, None, 0, 0
    for tasks in product(*(list(c) + [-1] for c in choices)):
        real = [t for t in tasks if t >= 0]
        if len(real) != len(set(real)):
            continue
        feasible += 1
        score = -len(real), math.fsum(c[t] for t, c in zip(tasks, choices) if t >= 0)
        rank = tuple(none_last if t == -1 else t for t in tasks)
        if best is None or score < best:
            best, vector, optimum_count = score, rank, 1
        elif score == best:
            vector = min(vector, rank)
            optimum_count += 1
    return [t if t != none_last else -1 for t in vector], optimum_count, feasible


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?",
                        default=Path(__file__).resolve().parents[1] / "results/windows")
    folder = parser.parse_args().folder
    costs = defaultdict(lambda: defaultdict(dict))
    identities = defaultdict(list)
    for e in rows(folder / "legal_edges.csv"):
        r, t = int(e["robot"]), int(e["local"])
        edges = costs[key(e)][r]
        if t in edges:
            raise ValueError(f"Duplicate edge {key(e)}, {r}, {t}")
        edges[t] = float(e["cost"]) if e["cost"] else None
        identities[key(e)].append((r, t, e["global_id"], edges[t]))
    totals = Counter()
    repeated_inputs = defaultdict(list)
    for w in rows(folder / "eligible_windows.csv"):
        if not w["lsap"]:
            totals["unavailable"] += 1
            continue
        c = [costs[key(w)][r] for r in json.loads(w["robots"])]
        if list(map(len, c)) != json.loads(w["legal_counts"]):
            raise ValueError(f"Legal edge count disagreement at {key(w)}")
        independent = [min(v, key=lambda t: (v[t], t)) for v in c]
        sequential = []
        for v in c:
            sequential.append(min(set(v) - set(sequential), key=lambda t: (v[t], t), default=-1))
        joint, n_opt, n_feasible = reference(c)
        if (any(vec != json.loads(w[name]) for vec, name in zip(
                [independent, sequential, joint], ["independent", "sequential", "lsap"]))
                or (w["lsap_tied"] == "True") != (n_opt > 1)):
            raise ValueError(f"Assignment disagreement at {key(w)}")
        totals["checked"] += 1
        totals["multi"] += len(c) > 1
        if len(c) > 1:
            repeated_inputs[tuple(sorted(identities[key(w)]))].append(key(w))
        totals["feasible_vectors"] += n_feasible
        totals["nonunique_optima"] += n_opt > 1
    print(json.dumps(dict(totals), sort_keys=True))
    print(json.dumps({"distinct_multi_edge_tables": len(repeated_inputs), "repeated": [
        keys for keys in repeated_inputs.values() if len(keys) > 1]}, sort_keys=True))


if __name__ == "__main__":
    main()
~~~~

</details>

<details>
<summary><code>reproduce.ps1</code> · 六份运行与两次终止分类的统一入口</summary>

<!-- source: reproduce.ps1 sha256: 60b280dfe415236a8757caa8e996dae6d083dc3a29bc3f032694b6efce6c217c -->
~~~~powershell
[CmdletBinding()]
param(
    [string]$Python = 'C:\isaacenvs\isaac45_harl\python.exe'
)

$ErrorActionPreference = 'Stop'
$repo = Get-Item -LiteralPath $PSScriptRoot
while ($repo -and !(Test-Path (Join-Path $repo.FullName 'scripts/environments/_cr12_lightweight_recording.py'))) {
    $repo = $repo.Parent
}
if (!$repo) { throw 'Cannot find the repository journal reader.' }

$archive = Join-Path $repo.FullName 'logs/scan_assignment'
$caseNames = @(
    's5_c_r16_operational_parking_progress_m3n50',
    '20261203_observation_vnext_cycle_m3n4',
    '20261203_observation_vnext_m3n50_fresh',
    '20261203_observation_vnext_cross_episode',
    '20261203_observation_vnext_cross_episode_resume',
    's5_c_r9_u1_resume_m3n50_u8'
)
$cases = @($caseNames | ForEach-Object { Join-Path $archive "$_/attempt_01" })
$resultDir = Join-Path $PSScriptRoot 'results'
$localTemp = Join-Path $PSScriptRoot 'temp'
[void][IO.Directory]::CreateDirectory($localTemp)
$envSaved = @{}
$settings = @{ 'TEMP'=$localTemp; 'TMP'=$localTemp; 'TMPDIR'=$localTemp; 'PYTHONDONTWRITEBYTECODE'='1'; 'OMP_NUM_THREADS'='1'; 'MKL_NUM_THREADS'='1' }
try {
    foreach ($name in $settings.Keys) {
        $envSaved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $settings[$name], 'Process')
    }
    $evalTool = Join-Path $PSScriptRoot 'scripts/evaluate_runs.py'
    $openTool = Join-Path $PSScriptRoot 'scripts/open_windows.py'
    $evalCases = $cases[0..1]
    & $Python -B -X utf8 $evalTool @evalCases --out (Join-Path $resultDir 'evaluation')
    if ($LASTEXITCODE -ne 0) { throw "Evaluation exited $LASTEXITCODE." }
    $endCases = @(
        (Join-Path $cases[3] 'episode_000'),
        (Join-Path $archive 's5_c_r14_parking_progress_m3n50/attempt_01')
    )
    & $Python -B -X utf8 $evalTool --terminal-only @endCases --out (Join-Path $resultDir 'evaluation')
    if ($LASTEXITCODE -ne 0) { throw "Terminal evidence check exited $LASTEXITCODE." }
    & $Python -B -X utf8 $openTool @cases --out (Join-Path $resultDir 'windows')
    if ($LASTEXITCODE -ne 0) { throw "OPEN analysis exited $LASTEXITCODE." }
    & $Python -B -X utf8 (Join-Path $PSScriptRoot 'scripts/check_window_results.py') (Join-Path $resultDir 'windows') | Tee-Object -FilePath (Join-Path $resultDir 'windows/exhaustive_check.txt')
    if ($LASTEXITCODE -ne 0) { throw "Independent matching check exited $LASTEXITCODE." }
}
finally {
    foreach ($name in $envSaved.Keys) {
        [Environment]::SetEnvironmentVariable($name, $envSaved[$name], 'Process')
    }
}
~~~~

</details>
