# S3-C2-N29 — 单 CR12 Journal 返回合同修复与真实 Writer CPU 集成验证

日期：2026-11-20。工作区：`E:\Project\IsaacLab_HARL`。

**分类：N29_JOURNAL_CONTRACT_CPU_REPAIR_PASS_NOT_NATIVE。** 两处错误消费已修复；真实writer的source、route admission与首carrier目标提交通过CPU验证。App=0、Native Physics=0、Camera=0；停止等待GPT独立审阅，不启动N30、不进入C3。

## 1. 原因与最小生产修改

[N28历史报告](LIFECYCLE_MRTA_S3_C2_N28_HIGH_CONFIGURATION_CR12_DECELERATION_AND_HOLD_NATIVE_REPORT.md)所记事实保持：App1、Physics2、首个Native source sequence28，运输/接管/定位/撤速/保持均0；complete=false，原review verified=true/complete=false，supervisor实际exit1。N29的CPU通过不追溯改变这些结果。

原错误发生在source已写入后：单机`DurableJournal.write(row)`返回整数序号，N28消费者却访问`record['last_sequence']`。另一个同类位置是route admission的`r['last_sequence']`。

本轮**生产源码只修改** [_cr12_high_configuration_probe.py](../../../../../../../../scripts/environments/_cr12_high_configuration_probe.py) 的上述两处：将返回值命名为`sequence`，直接填入`journal_sequence=sequence`。四行替换，没有更改事件名、事件字段、source/Physics clock、robot/task、owner、generation或提交顺序；没有新增类型兼容层、manager、失败条件或门槛。

[_cr12_carrier_reference_runtime.py](../../../../../../../../scripts/environments/_cr12_carrier_reference_runtime.py) 的 `DurableJournal.write` 及 [run_cr12_carrier_transfer.py](../../../../../../../../scripts/environments/run_cr12_carrier_transfer.py) 的 `_write_runtime_evidence` 均未修改。通用writer原合同正确：在原锁范围内递增sequence，复制记录、写入JSONL、flush、fsync；成功返回该记录的整数序号。单机 `_write_runtime_evidence(..., compact=False, multi_robot=False)` 原样返回整数。写入失败仍抛原异常，不伪造成功回执；失败文件可能已有写入字节，不能把文件中存在记录当成成功fsync确认。

## 2. 限定调用链核对

| 调用方/事件 | 实际writer及返回类型 | 修改前消费 | 当前消费/CPU证据 |
|---|---|---|---|
| 首个及后续`mounted_native_sample` | 单机DurableJournal，经真实writer返回int | `record['last_sequence']`错误 | 直接sequence；3边界真实日志逐条回查source引用 |
| `task_station_planar_admission` | 同上，int | `r['last_sequence']`错误 | 直接sequence；admission序号46绑定本次记录 |
| `n28_route_begin` | 同上，int | 不使用返回值 | 保持；位于admission之后、target attempt之前 |
| `n28_carrier_attempt/commit` | 同上，int | 不使用返回值 | 保持；调用真实入口closure与合成carrier端口 |
| `n28_initialized/boundary/takeover` | 同上，int | 不使用返回值 | 保持；source、接管、前3条关节提交覆盖 |
| `n28_acceleration` | 同上，int | 直接保存`last_acceleration`，无字典下标 | 保持原整数保存 |
| arm transfer/proposal/commit/feedback/switch | 最终落到同一writer；adapter/session `_emit`本身返回None | 不消费`_emit`返回值 | 保持；真实writer有限后续测试覆盖 |
| `n28_prediction`、正常`probe_sealed`及drain | 单机writer返回int；封存仍写原probe_result | 不要求团队回执 | 保持；有限保持完成后原seal/drain通过 |
| 被原emit过滤的冗余getter事件 | 不写journal，返回None | 返回值不作引用 | 保持原过滤行为 |
| 独立数值审阅 | 读取持久化行中的`journal_sequence`，无writer回执消费 | 原行合同 | 新CPU日志审阅通过；未改reviewer |
| 真实团队compact接口（隔离对照） | `TrackedDurableJournal.write(..., return_prefix=True)`返回dict | `last_sequence`合法 | 原样保留，真实团队writer对照验证 |

未设置虚假的MULTI_ROBOT_BASELINE；当前单机仍为false。carrier提交函数返回的是原设备端口结果，非Journal回执。没有将其他合法dict接口统一改为int，也没有扫描/重构全项目Journal。

## 3. 修改前真实错误复现与fixture修正

修改前在临时目录实际执行`DurableJournal → _write_runtime_evidence → N28真实callback`，明确使用SYNTHETIC source/设备端口。返回类型为int；首source在本次合成日志中的序号为20，持久化后触发同一 `TypeError: 'int' object is not subscriptable`，target=0。**合成序号20与N28 Native序号28属于不同日志，不作跨日志等同。** 新证据保存于 [before_reproduction.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/before_reproduction.json) 与 [before_journal.jsonl](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/before_journal.jsonl)，未覆盖N28 repro。

原 [test_cr12_high_configuration_probe.py](../../../../../../test/test_cr12_high_configuration_probe.py) 的磁盘隔离fixture从`dict(last_sequence=...)`改为整数，保留轻量单元测试的公开返回类型。原错不能仅靠替身修复验收，因此新增 [test_cr12_high_configuration_journal.py](../../../../../../test/test_cr12_high_configuration_journal.py)：

- 实际使用DurableJournal和真实`_write_runtime_evidence`，不mock其成功返回。
- 通过拦截App runner取得 `run_cr12_high_configuration_probe.run_probe` 创建的真实carrier提交closure；从真实N28 runtime/adapter走该函数，只有设备/物理/几何端口为SYNTHETIC。
- source和admission都需要真实整数回执后才能继续；任一消费者恢复字典下标，实际集成测试会失败。
- 序号和持久化行逐一对应；source引用、admission、route begin、target attempt、target commit顺序独立检查。

## 4. 修改后真实Writer集成结果

四项新增集成测试通过（87.077秒）。

**source/admission/首target：** 合成边界1–3，首次source正确继续；边界2完成原r1编译（903targets、120到站观察）、admission持久化序号46，首carrier commit序号49、target_index=0、clock=2。边界3后共2次真实生产提交函数返回（端口为合成设备）。目标与原编译结果float32逐值一致；最后source引用序号57。完整短日志和回执对照见 [source_admission_target.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/after/source_admission_target.json)、[真实writer CPU JSONL](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/after/source_admission_target.jsonl)。

**失败传播：** 分别在source、admission、carrier attempt的真实writer `os.fsync` 注入一次OSError。三者均由原异常链停止，target_returns=0、route_submitted=0，没有carrier commit，也没有为失败事件返回成功sequence。保留失败后可能已追加的记录与原停止/封存事实；没有吞错或继续提交。

**不同合同隔离：** 单机实际返回int1；独立团队compact writer实际返回含last_sequence1的dict。生产writer均未改变；对照仅验证接口，不给单机场景伪造团队身份。

## 5. 有限后续回归与审阅边界

原N28局部测试5项通过（6.702秒），保留原撤速120步float64累加/float32位置与相邻量化差分速度、240步保持数学、source/owner失败、观测开关及原.035检查。未运行完整4310步CPU测试，未跑N15三条长轨迹或MRTA/HAPPO全套。

真实writer的一个连续合成前缀到1027边界：903运输目标完成，保留120到站观察；原session在1025接管，从fixture当次source构造`actual_start_ff_previous_reference_dls_v1`，完成3条setter→readback→commit，得到2条反馈。不是注入N21历史q/dq；也不是Native高构型证据。

对这个**新临时测试目录**运行当前独立短记录reviewer：verified=true、complete=false、903carrier commits、3joint commits、1027derived行，重算route/reference/命令与读回关联。fixture的Stage/设备均SYNTHETIC；此接口消费测试明确mock了`validate_frozen`，因此**不证明Native资产/物理准入**。未重跑或覆盖N28原review缓存，reviewer生产代码无需修改。

随后使用同一fixture的明确标记`CPU_SYNTHETIC_SESSION_CHECKPOINT`跳过长定位前缀，仅设置合成session计数到待切换状态，不宣称执行过2925步定位。原切换函数拒绝feedback2924；local2925时从最后已提交目标建立撤速，实际合成switch clock=1028，说明选择依赖session local条件而非硬编码global3950。后续执行120撤速+240保持，真实writer、原两类setter/readback/commit贯通，共363条实际CPU关节事务（3前缀+360实验），保持阶段240条v=0，末尾原probe seal及1 drain通过，没有Camera/Authority/Collector事件。此不连续检查点后缀**未送入Native数值审阅器冒充连续前缀**。

测试开发时，首次有限切换检查误用了较早的fixture owner clock，被原owner检查拒绝；修正测试为使用最后一次真实合成事务保存的完整context后通过，未修改生产owner/source规则。首轮测试日志也保留。

旧N25/N26相关10项CPU回归通过（15.651秒）；其入口、监督器、重力选择、sequence与正常尾部兼容代码未修改。全部共**19项定向测试通过**，并非Native通过。

## 6. 历史保护与本轮源码范围

启动前记录HEAD、branch、index、dirty/untracked及修改对象身份；5份N28入口/监督器/测试的当前字节均先与N28 preflight digest比对一致，再保存到 [N28匹配的修改前源码快照](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/before)。由于生产工作文件正是本轮授权修复对象，历史失败版本由这些匹配快照保留，**不覆盖N28 logs或更改其冻结清单**。

N28原preflight、trace、review、结果、报告及其repro均保持原身份；N25/N26/N27必要历史记录同时核对。本轮总共核对89项历史文件，大文件仅size/mtime，不把null digest升级为全文hash。N21大型raw读取/hash=0。

当前生产改动只有一个文件两处回执消费；测试改动为原fixture整数返回加一个新集成测试文件。run入口、通用writer、reviewer、supervisor、正式控制、参考/撤速数学、站位/goal、N18复用、N20有限收尾、N22诊断及N25/N26全部保持。前后差异见 [source_changes.patch](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/source_changes.patch)。

旧N28 preflight不会被改成承认N29新源码。未来Native需要新的当前源码冻结与独立run group，而非重用N28 attempt。历史报告里的旧失败结论保持不变，导航只前置N29摘要。

## 7. 验证命令与交付检查

解释器为`C:/isaacenvs/isaac45_harl/python.exe`，工作目录为项目根；所有动作都是CPU/文件操作，无SimulationApp/Kit/Native Physics。

```powershell
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/before.py
$env:CR12_JOURNAL_CPU_EVIDENCE_DIR='E:/Project/IsaacLab_HARL/logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/after'
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_high_configuration_journal.py -v
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B -c "import sys,unittest;sys.path.insert(0,'source/isaaclab_tasks/test');from test_cr12_high_configuration_probe import HighConfigurationTests as T;s=unittest.TestSuite(T(x) for x in unittest.defaultTestLoader.getTestCaseNames(T) if x!='test_real_route_prefix_switch_and_full_experiment_cpu');r=unittest.TextTestRunner(verbosity=2).run(s);sys.exit(not r.wasSuccessful())"
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B -m unittest discover -s source/isaaclab_tasks/test -p 'test_cr12_isolated_drive*.py' -v
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/finish.py
```

`before.py`是已完成的修改前取证脚本，防止覆盖baseline，不应在当前修复状态重新运行以伪造“before”。19项测试日志、失败注入和有限review结果在本轮repro下，完整长fixture临时日志不复制。生产代码/测试均不依赖dated repro；logs按既有规则忽略，fresh clone不会自动包含本机实验证据。

AST、真实writer测试、相关回归、报告与导航新增链接、`git diff --check`及HEAD/branch/index只读比对完成；旧导航正文按字节保留。HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，branch=`main`，index SHA256=`3dbfea261a220e2729ceb26c89610875081fd6283484e84971e57dbbfae6d6bb`，与启动前一致。

约束净增量0：没有新增物理阈值、资格门槛、等待、强制归零、failed-pair/NO_CLAIM或Journal前置协议。控制/PD/gravity/.035/joint limits/geometry/source同步/Physics配置/任务集合/站位均不改；Lifecycle Authority、Resolver、Proposal/Effective Assignment、Reward/D12/Collector/HAPPO/Checkpoint无本轮改动。App/Native Physics/Camera/训练/optimizer/checkpoint/Git写操作均0。

## 8. 最终分类与剩余验证

| 项目 | 分类 |
|---|---|
| A Journal整数返回消费 | CPU修复通过，原TypeError消除 |
| B route admission | 真实writer CPU通过，序号正确 |
| C 首运输target | 原入口提交事务与真实记录链CPU通过 |
| D 后续阶段 | 连续合成运输/到站/接管及3提交；local条件与合成checkpoint撤速120/保持240/封存有限回归通过 |
| E Native | **NOT_RUN / NATIVE_NOT_VERIFIED** |

当前未发现新的明确Journal接口阻断。下一次获授权的Native仍需验证自然初态路线、真实接管与定位前缀、高构型是否到达、撤速/保持驱动响应、FD−dq及实际关闭。CPU不保证这些物理行为。本轮完成后停止等待GPT独立审阅；不自动启动N30，不调控制或驱动。

## 必要证据表

| 结论 | 位置 | 用途与限制 |
|---|---|---|
| 修改前真实TypeError | [before_reproduction.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/before_reproduction.json) | 真实writer、合成设备；不属于N28 Native |
| source/admission/首target | [source_admission_target.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/after/source_admission_target.json) | 回执与真实CPU JSONL逐行关联 |
| 三处fsync失败 | [source失败](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/after/failure_mounted_native_sample.json)、[admission失败](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/after/failure_task_station_planar_admission.json)、[target失败](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/after/failure_n28_carrier_attempt.json) | 无成功回执、无后续目标提交 |
| int/dict合同隔离 | [writer_contracts.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/after/writer_contracts.json) | 真实单机/团队writer对照 |
| 新合成日志审阅 | [bounded_review.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/after/bounded_review.json) | 903运输/3提交；冻结准入mock，非Native审阅通过 |
| 有限撤速/保持/封存 | [bounded_continuation.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/after/bounded_continuation.json) | 明确跳过定位的CPUcheckpoint，非高构型证据 |
| 测试及源码差异 | [集成测试日志](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/journal_tests_final.log)、[生产及测试差异](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/source_changes.patch) | 新集成4项+旧局部5项+N25/N26十项 |
| 身份与交付检查 | [final_checks.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n29_journal_contract/repro/final_checks.json) | 原始历史保留、快照匹配、AST、links、Git只读身份 |
