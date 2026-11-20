# S3-C2-N3 — Three-Robot Runtime Diagnostic and Bounded Probe Reviewer Adaptation

日期：2026-11-18（机器本地 Asia/Shanghai）。范围：最小生产适配、CPU 定向验证、N2 原始记录只读复审。Native App=0，训练/参数更新=0，Git 写操作=0。

状态：

- `S3_C2_N3_RUNTIME_DIAGNOSTIC_CPU_PASS`
- `S3_C2_N3_BOUNDED_PROBE_REVIEW_CPU_PASS`
- `AWAITING_GPT_REVIEW`

上述 PASS 仅指本轮两项修复的 CPU 定向验证。核心定向测试最终 86 项通过；补充运行的旧 speed-margin 套件 8 通过、1 失败，其旧 Horizon 预期与 C1 冲突，详见测试章节。不能宣称全部仓库测试通过，更不能宣称 M3/N50 Native D12、Capture、Complete、Resource Closeout 或 C3 Ready。

## 1. 起点、依据和历史保护

起点 `main`，HEAD `c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`；index 空；35 tracked dirty、35 untracked，合计 70 条 `git status --porcelain=v1 -uall`。完整起点、77 个相关文件 SHA256 和 N2 attempt 下 18 个文件 SHA256 保存到本机 ignored 目录 `logs/scan_assignment/20261118_s3_c2_n3/baseline.json`。

依据为当前 N3 用户任务、AgentRead/AGENTS.md、TASK_PROGRESS/REPORT_INDEX，以及：

- [N2 原生复验报告](LIFECYCLE_MRTA_S3_C2_N2_LAYOUT_B_NATIVE_RETEST_REPORT.md)
- [Layout-B 集成报告](LIFECYCLE_MRTA_S3_C2_LAYOUT_B_NATIVE_INTEGRATION_REPORT.md)
- [D1 启动诊断](LIFECYCLE_MRTA_S3_C2_D3D12_APP_CONSTRUCTOR_DIAGNOSIS_REPORT.md)
- [C1 Horizon 末槽](../20261116/LIFECYCLE_MRTA_S3_C1_NATIVE_HORIZON_LAST_SLOT_IMPLEMENTATION_REPORT.md)

未改 N2 报告正文或历史运行输出。N2 原始流 SHA256 为 `16f1417f042a05ec4ba4a161090d8892b479b65d42f4d0ce6bad7c5918ab5093`。只读复审输出写入本轮新目录，没有调用会在旧 attempt 中写 cache/metrics 的 Supervisor 包装函数。

## 2. 两个真实故障及修复范围

N2 首错发生于第 3 个物理步的 r2 源检查：`MultiRobotRuntime._source_checks → TranslationGuardWriter.check_next → Acceleration Diagnostic`。原 `phase_for_row` 对 multi/shared profile 固定要求 `robot_id in (0,1)`，因而拒绝真实 r2 MOVE，抛出 `ValueError: M2 diagnostic robot/phase missing`。该失败在 Bridge 接受第一个业务 interval 之前，不能用初始化成功推导业务成功。

第二个错误发生于物理尝试退出后的离线 review：`BusinessCameraSink` 把 `bounded_probe` 交给只支持 nearest/seeded_random 的 `ProposalProvider`，产生 `SUPERVISOR_REVIEW_ERROR`。它不是第 3 步源检查失败的原因。

本轮改动以下 7 个生产文件，前缀均为 `scripts/environments/`：

| 文件 | 本轮增量及必要性 |
|---|---|
| `_cr12_acceleration_diagnostic_contract.py` | 从已有 canonical actual-scene identity 解析实际 robot_count 与业务行范围；把该 identity 留在诊断记录中 |
| `_cr12_multi_robot_runtime.py` | 仅在 Probe 的现有 acceleration scope 加入 `self.scenario.identity()`；本轮不改 `_source_checks` 的数值/控制流程 |
| `_cr12_multi_robot_business_review.py` | 明确处理 bounded_probe、实际 M/N、capacity/actual/effective、原 D12 与 collector/terminal/Camera 事实 |
| `_cr12_multi_robot_numeric_review.py` | 同一次 raw 遍历中的数组、机器人/任务数量和所有 peer/contact 映射适配实际场景；原数值计算保留 |
| `_cr12_multi_robot_provenance_review.py` | 同一 SimulationView 下 M 个独立 child、8M contact views、逐机器人参数/getter/同步来源检查 |
| `_cr12_multi_robot_review.py` | 依据 frozen preflight/scenario 选择 Probe 评价范围、恢复场景的静态工件 contact 来源、输出分层事实并保留实际首错 |
| `_cr12_multi_robot_handoff_review.py` | 实际机器人 phase 统计、Probe 的第三台任务预算索引、既有 Horizon ACK 事件解释；不改关闭流程 |

没有修改 ProposalProvider、Supervisor、SharedEvaluationSink、Bridge、Reward Ledger、Bounded Collector 或 Shutdown Manager 的生产实现。前三个 reviewer companion 原先也固定双机器人；不改它们就无法让原唯一 raw-review 入口审阅 M3。没有建立平行 Runtime、Source Diagnostic、Robot Registry 或 Review 系统。

测试文件增量：新增 `source/isaaclab_tasks/test/test_cr12_layout_b_review_adaptation.py`；复用并最小适配同目录 `test_cr12_multi_robot_native.py`、`test_cr12_multi_robot_source_dispatch.py`、`test_cr12_multi_robot_handoff.py` 的 CPU fixture，使其可显式接收场景/合同；`test_cr12_layout_b_integration.py` 增加可选延后 Camera 初始化及其事件记录；`test_cr12_multi_robot_numeric_review.py` 补齐旧 fixture 漏掉的当前 `source_receipt/checks` 字段。默认旧 M2 fixture 保留。

文档仅新增本报告并前置 TASK_PROGRESS/REPORT_INDEX 导航，旧导航正文保留。

## 3. A：Actual Identity 与真实 Runtime 调用链

Probe runtime 把现有 `LayoutBScenario.identity()` 传入 acceleration scope。诊断调用原 `scenario_from_identity` 核验 canonical identity 和 profile，合法机器人来自 `range(scenario.robot_count)`，行上限来自原 execution contract。当前得到 r0/r1/r2 与 H24，不会把 M_max=10 的 padding actor 视为物理机器人。

不带 actual_scene 的旧 M2 记录继续按原 profile 和两机器人范围解释；不会仅凭 profile 名称中包含 m2n4 猜测 M3，也不会对缺失 identity 的 r2 自动放行。错误 scene/task hash、profile、r3/r9、负数/布尔 ID、非法 phase/row 都被拒绝。

保留：原 Phase 检查、Source/Carrier Identity、previous/current 连续时钟、baseline/row 对应、原生 getter 来源、admission/raw refs、`h=0.008333333767950535`、速度与加速度计算、非有限数拒绝及异常/记录语义。加速度仍为 `norm(native_after-native_before)/h`，原阈值表达式 `.1+.0012` / `.3+.0012` 未变；Fresh/Legacy STOP 与已准入 RECORD_MODEL_BUDGET_EVENT 的区分未变。没有 catch-and-pass。

CPU 真实调用覆盖：复用 HandoffFixture 的合成 NumPy 物理/相机端口，构造原 `MultiRobotRuntime`、三套 `TeamNative` child/adapter/provider、原 owner/source/writer/bridge，推进前三个合成源边界。r0/r1/r2 在第 3 步均得到 MOVE 源检查与有效 receipt；三个 acceleration interval 记录全部存在，writer 原 acceleration check count 增长，r2 的 `m2_slot_source(clock=3)` 存在。没有替换 `_source_checks`、TranslationGuardWriter 或加速度函数。

同一 CPU 原始事件再进入原 NumericSourceSink：M3 前缀通过；把 r2 source articulation 改成 r0 后拒绝。另用这次真实 Runtime 产生的 previous/current/scope 验证错 Source、Identity、Clock、Row、raw ref、NaN/Inf 继续拒绝；0.18 m/s² 仍产生原诊断事件和 fresh STOP hard failure。此处“真实调用”指生产代码路径；设备、物理结果仍为 SYNTHETIC，Native App 没有运行。

## 4. B：Probe 审阅语义与动作身份

`bounded_probe` 是独立的、显式限定到当前 Probe scenario 的审阅分支，不改名为 nearest/seeded_random，不执行旧 solver 来重建或代替 Actor 原选择。

| 层 | 当前身份与检查 |
|---|---|
| Policy capacity | M_max=10、N_max=300；读取原 `solver_measurement.raw_capacity/decision_valid_mask`；padding 非采样，不能凭空生出 Actor 样本 |
| Actual resolver raw | M=3、N=50；合法容量 NO_CLAIM=300 映射 actual NO_CLAIM=50；不能接受容量中的 padding task 50..299 |
| Effective assignment | 从记录的 actual raw、原 mask、几何 cost/robot-id 仲裁和 retained binding 核对，不能反写为 Actor raw |
| Probe authorization | 原三项 request authorization 与 49/101/0 pair 证据不变；不是正式 static feasibility mask |

输出 `bounded_proposals` 分开保留 capacity raw、actual raw 和 effective。N2 为 capacity `[[[0],[1],[2],[-1]…]]`、actual `[[0,1,2]]`、effective `[[0,1,2]]`。纯 forced-only block 的旧 emitter 把 solver_measurement 省略为 None；review 仅在 DVM 全 False 时允许这一历史格式，按 retained ownership 核对 actual，明确输出 `NOT_RECORDED_FORCED_ONLY`，不补造 capacity 原采样历史。

原 Camera preclaim/binding、数据身份、独立 RenderProduct、ON/data/OFF、completion guard、authority completion/ownership/receipt/retirement 检查保留，并按实际 M/N 索引。Probe 的三 Camera 初始化还核对 ready_off/updates disabled 与产品独立性。发生实际 failure 时保留 failed_runtime/first_runtime_failure。

每个 collector commit 必须对应唯一已审阅完整 D12，逐项核对 slot、原 transition key、M/N/capacity、update_count=0、scope、terminal_count 和原 `DeltaCompleted - .004 * elapsed_steps/120` team reward。重复 commit、缺 commit、错误 reward/key、错 source/ref、effective、Camera、terminal 或 ACK 均不能通过。未改生产 Reward 公式或新增 Reward 项。

Probe 不生成旧 M2/N4 正式评价 metrics，也不要求完成 50 项任务。原 complete/receipt/Camera 检查仍检查已经发生的事件；Probe 的整体 complete 另要求其已观察 D12/collector/terminal 与原资源关闭链成立。Probe 已发生的任务完成仍须有相应 retirement，三 Camera 初始化仍须成立；这些条件也用于 BusinessCameraSink 的显式 require_complete Probe 分支。M2 完整 demo 仍使用原四任务/四退休/ACK 及 numeric/physical complete 条件。N2 D12=0 可形成“可核对的失败前缀”，不能变成完整执行 PASS。

## 5. N2 原始记录只读复审

输入：`logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_n2_layout_b/attempt_01/`。直接调用原 `review_attempt_raw`；传入原 sealed/runtime raw prefixes、原命令的 fixed wait identity 和 administrative budget，复用 frozen preflight。未调用 App 或重放物理步。

输出：`logs/scan_assignment/20261118_s3_c2_n3/n2_readonly_review.json`。最终 `verified=true, complete=false, errors=[]` 表示当前代码可以核对原失败前缀，不替代 N2 当时的 Supervisor 结果。

| 层 | 本轮对原记录的结果 |
|---|---|
| Raw prefix | PASS，原字节/封存 prefix 核对 |
| Scene / Native initialization | PASS，三 child/参数/拓扑/共同来源 |
| Camera initialization | PASS，三个 ready_off/product |
| Independent semantics | PREFIX_ONLY |
| D12 | NOT_OBSERVED，0 |
| Reward/Collector | NOT_OBSERVED，0 |
| Capture / Task Complete | 原记录仍为 0 / 0 |
| Terminal | NOT_OBSERVED |
| Runtime | FAILED；原 r2 acceleration ValueError 保留 |
| Camera release | NOT_EXECUTED |
| Resource Closeout | NOT_ESTABLISHED |
| Physical Stop | STOP_UNCONFIRMED |
| Formal static feasibility | NOT_APPLICABLE_PROBE_ONLY |

App Constructor 的 N2 PASS 来自原 entry/N2 报告；该 raw-review 输出不另外伪造 App 构造事件。原 Physics 3（初始化 2、测量 1）仍为原历史事实，业务 interval/D12 仍为 0。N2 的 `SUPERVISOR_REVIEW_ERROR`、Supervisor exit1、目标 exit0、owned remainder0 和当时保存的审阅状态均未改写。

时间顺序保留：Camera release 未执行发生于 raw sequence648，检查时尚未观察到 STOPPED；`source_STOPPED_cleanup` 晚到 sequence649。晚到 STOPPED 不证明此前 Camera release 或 main source exit cleanup 已执行。原 Physical Stop 判据和物理关闭流程本轮均未修改。

## 6. CPU 定向验证及实际退出码

解释器 `C:\isaacenvs\isaac45_harl\python.exe`；Conda `D:\miniconda3\Scripts\conda.exe`；所有调用带 `-X utf8 -B`。torch 仅 CPU，线程数 2。原 CPU namespace bootstrap 用来读取生产 leaf 模块，不注册或启动 Isaac App。

实际执行包装脚本位于本机 ignored `logs/scan_assignment/20261118_s3_c2_n3/run_tests.py`，独立子进程执行各套件，避免 acceleration 的 CPU-only import finder 污染其他套件。每套件记录 tests/failures/errors/skipped、实际退出码及完整 stdout/stderr。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B -u logs/scan_assignment/20261118_s3_c2_n3/run_tests.py
# 首批整体 exit1；各模块真实结果见 tests_184951.json。

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B -u logs/scan_assignment/20261118_s3_c2_n3/run_tests.py test_cr12_layout_b_review_adaptation test_cr12_multi_robot_numeric_review test_cr12_shared_speed_margin_review
# exit1：前两模块 exit0；旧 speed-margin 套件剩余一条 C1 前预期失败，见 tests_185058.json。

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B -u logs/scan_assignment/20261118_s3_c2_n3/run_tests.py test_cr12_layout_b_review_adaptation.BoundedReviewTests test_cr12_multi_robot_handoff_review
# exit0；bounded 摘要及 Probe Horizon ACK 修改后复验，见 tests_185204.json。

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B -u logs/scan_assignment/20261118_s3_c2_n3/run_tests.py test_cr12_layout_b_review_adaptation.BoundedReviewTests
# exit0；require_complete Probe 范围及既有完成任务退休/Camera初始化条件保留后的最终 5 项，见 tests_185719.json。

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B -u logs/scan_assignment/20261118_s3_c2_n3/review_n2.py
# exit0；原入口只读审阅、失败/零计数/原动作断言、18 个原文件 hash 核对。
```

最终已通过的核心测试（计数按不同测试去重，新增文件 RuntimeIdentityTests 4 项和最终 BoundedReviewTests 5 项分别执行）：

| 套件 | 项数 | 最终 exit |
|---|---:|---:|
| test_cr12_layout_b_review_adaptation | 9 | 0 |
| test_cr12_acceleration_diagnostic_contract | 11 | 0 |
| test_cr12_multi_robot_numeric_review | 4 | 0 |
| test_cr12_multi_robot_provenance_review | 3 | 0 |
| test_cr12_multi_robot_review | 2 | 0 |
| test_cr12_layout_b_integration | 4 | 0 |
| test_cr12_horizon_last_slot | 6 | 0 |
| test_cr12_multi_robot_native | 10 | 0 |
| test_cr12_multi_robot_source_dispatch | 2 | 0 |
| test_cr12_multi_robot_handoff | 16 | 0 |
| test_cr12_multi_robot_bridge | 12 | 0 |
| test_cr12_multi_robot_handoff_review | 7 | 0 |
| 合计 | 86 | 均 0 |

核心覆盖对应用户 T1–T14：M2 r0/r1；M3 r0/r1/r2；拒绝 r3/负数/非法 phase；原 Source/Row/Clock/数值；实际 Runtime r2 MOVE 链；300→50 与 padding/forced 区别；零 D12 不制造结果；N2 原错保留；原 M2 原入口；C1 TIME_LIMIT/末槽/ACK；Reward、collector、source、Camera、terminal 篡改拒绝。

开发过程中的失败没有被隐藏：新测试第一次把 native clock tuple 当 list 修改，修正测试构造后通过；旧 numeric fixture 缺少原源码已要求的 source_receipt/checks，补齐实际 receipt/validate_slot_source 输出后通过；混合测试的 import finder 冲突及旧 speed-margin 未提前 CPU namespace bootstrap 的导入失败由独立进程/原 bootstrap 解决，没有放宽生产检查。

**仍保留一项补充回归失败**：`test_cr12_shared_speed_margin_review.SpeedMarginEvaluationTests.test_incomplete_exact_v2_horizon_does_not_fake_release_or_ACK` 期待 AdministrativeHorizonReached 与 ACK=0；C1 已让合法完整末槽产生 TIME_LIMIT/ACK。该套件实际 9 项，8 通过、1 失败，exit1。本轮未修改这个旧测试或其生产 Bridge；Bridge 与本轮起点 hash 相同。C1 六项专门回归均通过，包括真实 terminal identity、末槽 commit、无 DVM、成功优先与 Runtime commit 后关闭。本报告不把这条旧预期当作本轮修复通过，也不通过改测试预期掩盖结果；后续可按 C1 合同单独维护它。

测试和离线脚本位于 ignored evidence 目录的包装部分仅本机保留，不作为 fresh-clone 必有依赖；正式新增/修改测试在 `source/isaaclab_tasks/test/`。复现时可由该目录加载 unittest，普通套件先导入原 `test_cr12_lifecycle_reconnection_bridge` CPU namespace bootstrap；纯 acceleration/handoff reviewer 套件单独进程直接加载。未重跑 R1–R3-C 全部学习/Checkpoint 测试。

## 7. 约束净增量、检查及未决事项

没有新增执行门控、速度/IK/Camera/停止阈值、最低 DVM 样本数、连续 NO_CLAIM 限制、强制 Claim/Release/回零或 failed-pair。新增 offline 核对仅解释原 canonical identity、D12/Reward/collector/terminal/Camera 记录的一致性，不把 Probe authorization 升级为物理可行性。

布局、OBJ、50 Task Pose、Scanner/Camera mount、内参、station、49/101/0 pair、cost、Lifecycle Authority、Conflict Arbitration、Reward/GAE/HAPPO/Sequential Factor、Checkpoint、installed packages 均不在本轮修改中。

最终检查记录于本轮 `final_checks.json`：新/修改 13 个 Python 源/测试文件的内存 compile、`git diff --check`、HEAD/branch/index、基线文件保护、N2 18 文件 hash、N2 历史报告和旧导航 suffix 保留。没有 Git staging、commit、push、reset、checkout、clean、stash、rebase 或 cherry-pick。

未决事项：

1. 修复后 r2 MOVE 在 Native 中是否通过、是否取得真实 D12/Reward/Collector，仍待单独授权运行。CPU 合成物理不能证明实际动力学或 Camera 数据。
2. N2 的失败关闭事实仍未解决；本轮只正确解释顺序，没有设计 Shutdown Manager 或更改资源资格/Physical Stop 判据。
3. 旧 speed-margin Horizon 测试的 C1 前预期仍待维护，不能声称全套测试绿色。
4. forced-only 历史 block 未记录 capacity measurement 时保持 NOT_RECORDED；不反推 Actor 历史。
5. 当前 scope 明确为版本化 Layout-B M3/N50 Probe，不声称任意 M/N、正式 static feasibility、50 项全完成或多 episode 训练可用。

## 8. 下一次最小 Native 复验建议与停止

两项已暴露阻断已具备 CPU 修复依据，可以提交 GPT 审阅并准备下一次单独授权的 Native 复验；**本轮没有运行授权，也没有启动 App**。

建议保留同一 Layout-B 场景、现有 Probe/H24、固定等待/关闭合同及单次尝试边界，重新冻结当前源码身份。在原 r2 MOVE 检查通过后，优先取得至少一个真实完整 D12、对应 Reward Ledger receipt 和 Bounded Collector commit。若自然达到 H24，再核对 C1 TIME_LIMIT 最后槽、ACK、无额外 reset/update；关闭时分别记录 timeline.stop、STOPPED、Camera release、source cleanup、App close return 与进程退出，不能互相替代。

不要求 50 项任务全完成，不以强制 Claim 或改变速度来获得结果；出现真实首错或达到原预算时保留失败并停止。下一次 Native 必须由用户另行授权；本轮至此停止，等待 GPT 独立审阅，不进入 C3。
