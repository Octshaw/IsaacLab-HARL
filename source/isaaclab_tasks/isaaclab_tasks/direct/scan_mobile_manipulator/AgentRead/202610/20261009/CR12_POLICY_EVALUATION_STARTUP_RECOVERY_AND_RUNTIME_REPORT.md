# CR12 Policy Evaluation — Startup Recovery and End-to-End Runtime Validation

日期：2026-10-09（Asia/Shanghai）。状态：**CR12_POLICY_EVALUATION_COMPLETE_LOOP_PASS；本轮结果待 GPT 审阅，未自行标记 GPT REVIEW PASS。**

本轮新增预算只使用 **1/3 App**。唯一新 attempt 在固定 seed=20261009 下完成真实 actor→canonical resolver/claim→CR12 运动/采集→C/OFF/receipt/退役→terminal/history/ACK：四任务各完成一次，112 个完整 transitions、1344 个业务 physics ticks、672 次业务 render，初始化 warm2 另计。目标与 Conda 均自然 exit0，监督器 exit0，全所属进程树 229.266 秒退出，无超时、强杀或遗留所属进程。取得完整 PASS 后立即停止，没有 attempt_02/03。

候选条件下真实窗口恢复为 1440×900，**历史 120×0 的唯一根因仍为 UNKNOWN**。本轮证明固定单 episode 的接口与业务闭环；fresh 随机策略的质量、critic 质量和学习效果均不评价。

## 1. 范围、基线与保护

工作目录 `E:\Project\IsaacLab_HARL`；解释器 `C:\isaacenvs\isaac45_harl\python.exe`；Conda `D:\miniconda3\Scripts\conda.exe`。开始及收尾只读确认 HEAD 均为 `main / b8c04d87db4eb720e845b4ebe794761f44d59ea5`，暂存区为空。工作区原本不干净：已有 Host、shared/single 入口、录像、上一轮策略实现/测试/报告及 untracked ZIP。本轮没有 Git add/commit/reset/restore/clean/tag/push。

路径缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`L=logs/scan_assignment/20261009_cr12_policy_runtime_validation/`。本报告中的路径以仓库根为基准，链接相对本报告。

依照适用的 AgentRead/AGENTS.md 阅读交接、索引、[接入方案](CR12_POLICY_EVALUATION_AND_LEARNING_INTEGRATION_PLAN.md)、[上一轮实施报告](CR12_POLICY_EVALUATION_IMPLEMENTATION_REPORT.md)、[20261008 成功启动报告](../20261008/CR12_DUAL_GUI_STARTUP_DIAGNOSIS_AND_RETEST_REPORT.md)，并核对实际代码、命令、console、Kit、冻结输入和监督结果。用户本轮已接受上一轮实现及 CPU 契约成果的报告级结论；旧真实运行仍为 FAIL，旧报告当时待审标签不回写。

本轮保存了开始时 `worktree_before.txt`、11 文件字节哈希和入口修改前副本。唯一既有策略代码变化是入口两处导入/调用共四行；baseline 中 Host、bridge、profile、path preflight、shared/single、visual recording、GUI diagnostics 八份代码字节未变。旧录像三份代码加五份测试 8/8 未变。运行后直接输入 96/96、installed 模型源码 8/8 与冻结哈希一致；旧 FAIL 的 result/supervisor/console/Kit/command/preflight 六份 raw 与旧审计哈希相同，旧 private 副本保持。真实用户配置大小 114100 B、mtime_ns=1790759017622695800、SHA256=`9b3b72015f7e8ca7a74ad179a81329bc3f00966862dd0ce8f831831a12dea625` 均未变。

Phase B COMPLETE / GPT REVIEW PASS / CLOSED、已接受 CR12 双机与共享确定性转交、既有人工观察结论保持。没有改 resolver/claim/Store/P2/authority、动作/logprob/DVM/mask、reward/schema、机器人 root、目标、资产、控制器或安全阈值。没有训练、optimizer 更新、returns/GAE、checkpoint、连续 episode、公共 runner 解封、shared 自主转交或新录像/人工观看；没有系统/驱动/依赖修改。

## 2. 启动证据与局部候选

| 对照项 | 20261008 成功双机入口 | 上一轮 20261009 policy FAIL | 本轮 attempt_01 |
|---|---|---|---|
| Windows / GUI / GPU / API | GUI、cuda:0、D3D12 | 相同 | 相同，Kit 确认 D3D12 |
| source/private 来源 | 同一真实 source，task-private copy | source 字节一致；启动前 private 字节一致 | 新 attempt 独立 private；未修改真实 source |
| 启动前 private | 84107 B，SHA256 `8bfc571cb3a4501897f2b2bf9f4a40e53862d5eadca77326c91bd32013f70468`；1440×900/maximized=false | 相同 | 沿用相同复制及三字段隔离规则 |
| SimulationApp 基础参数 | app 1440×900，renderer 1280×720 | 相同 | 相同 |
| 原显式 DPI | scaleToMonitor=false，dpiScaleOverride=1.0 | 相同 | 保留 |
| pre-App 顺序 | 参数/冻结检查→CUDA→AppLauncher 构造 | 共用原 main，未发现 CUDA/原生初始化顺序差异 | 保留；新增纯 Python token 校验，无 Kit 导入 |
| 进程创建 | 同属 Popen suspended→Windows Job→resume；stdio/env | 未发现相关差异 | 保留 owned-process 路径 |
| native window | 1440×900 | **120×0**，swapchain 失败、0xC0000005；未 app_ready | **1440×900**，app_ready；console 第3402行 |
| 唯一根因 | 不能由一次成功推定 | UNKNOWN | **仍 UNKNOWN** |

只读 GUI diagnostics 还核对了目标进程实际 STARTUPINFO flags=0、raw size=100×100 但尺寸字段未启用、相同 desktop/session1、DPI unaware/96 与显示器记录。没有证据证明参数漏传、真实 user.config 被改写或 actor/Host 导致旧崩溃；旧故障发生在两者构造前。实际 child argv 和 Kit 拼接结果已逐项比较，不能把已有 `--/app/window/width=1440 --/app/window/height=900` 说成旧入口缺失。

本地安装的 `isaacsim/extscache/omni.appwindow-1.1.9+d02c707b.wx64.r.cp310/docs/SETTINGS.md:69–79` 与 `omni/dev/include/omni/kit/IAppWindow.h:23–46,123–138` 记录了 x/y 的未设置哨兵和显式位置、normal-state/persistent 尺寸设置。本轮据此测试唯一候选 `explicit_window_placement_and_restore_cli_v1`：

```text
--/app/window/x=64
--/app/window/y=64
--/app/window/maximized=false
--/persistent/app/window/width=1440
--/persistent/app/window/height=900
--/persistent/app/window/maximized=false
```

这六项只加到本 App 的 kit_args。保留原 private 路径、DPI、窗口/渲染基础尺寸、D3D12 和 pre-App CUDA 顺序；不改共享 AppLauncher、installed 文件、Windows DPI/显示配置。该候选覆盖此前未显式给定的位置分支及窗口恢复状态，但尚不能证明哪一项是必要条件，也不能证明长期复现率。

AppLauncher 返回后、Host 导入/构造前，新增只读采样：六项 composed setting 分别为 64/64/false/1440/900/false；native width/height=1440/900，is_maximized=false，全部通过。采样没有 set/resize/update/render/step。**这些是 post-App 读数，不是创建前内部设置快照；没有读取 native 实际位置，不能把 composed x/y 当成 native position 证据。** 没有增设 pre-native hook。

## 3. 修改及修复对应

| 文件/接口 | 本轮行为及边界 | 验证 |
|---|---|---|
| `E/_cr12_policy_startup_recovery.py`（新增） | 固定六项候选、严格 manifest 类型/值、CLI 每键恰好一次；post-App getter 记录并在不匹配时先保存再拒绝 | 15 项 CPU；真实 composed/native 通过 |
| `E/run_cr12_policy_evaluation.py` | `validate_case` 增加 token 校验；`run_policy` 首部增加 post-App 记录，共四行导入/调用。原执行循环不变 | 旧入口14项回归及新顺序检查；真实完整链通过 |
| `L/repro/supervise_cr12_policy_runtime_validation.py`（新增） | 新任务3槽账本和固定命名 mutex；每 attempt 独立目录、private、preflight；复用旧 owned Job/trace/完整业务谓词；追加候选 readback、自然退出及任务预算限制 | 15项 CPU；唯一真实进程树/10项完整谓词通过 |
| `L/repro/freeze_recovery_attempt.py`（新增） | 核对旧输入只允许入口局部变化，执行受影响 CPU/语法检查，冻结本次输入及六份实际运行版本；拒绝覆盖已有 attempt | 本轮实际执行完成，96+8 输入运行前后相同 |
| `Q/test_cr12_policy_startup_recovery.py`、`Q/test_cr12_policy_runtime_validation_supervisor.py`（新增） | 针对上述新接口的 CPU fake/异常/AST 检查；不创建 App | 各15项通过 |
| `L/repro/summarize_attempt.py`（新增，运行后离线） | 从本次不可变 raw 提取统计和四条身份链，不导入模型、不补采样、不回写 raw | 提取与独立只读复核一致 |
| 本报告、TASK_PROGRESS、REPORT_INDEX | 新主报告及局部状态/导航更新；历史文件原位保留 | 新链接、内容及 scoped diff 检查 |

实现期间发现一处新 helper 的边界问题：初稿 `.get('startup_recovery') is None` 会把显式 null 当作旧 preflight。已在 App 前改为“键不存在才走旧入口”；显式 null、bool 冒充 int、float 冒充 int、NaN、缺失/重复/冲突参数均拒绝。该修正不改变正常参数和初始化顺序，最终 CPU 通过；真实 App 走的是已冻结合法候选，null 拒绝分支只有 CPU 证据。测试开发中修正了一个顺序 AST 测试对原入口回调表达式的定位；这属于测试定位修正，没有修改原回调执行顺序。

没有发生本轮 App 内 Python 接线失败，也没有 App 后再修运行代码/重试。新监督器使用独立账本，不改旧 supervisor 和旧 1/1 ledger。实际创建事件消耗额度；未知创建状态保守停止，Popen 未创建单列，reservation 不覆盖复用；已 PASS、未排空、业务 guard/预算/合法策略结果均阻止后续重试。未来普通工程重试也须同一任务剩余额度和新的冻结依据。本次只触发第一槽，未触发第二/第三槽。

## 4. 针对性 CPU 与冻结

| 本次实际执行 | 数量 | 结果/适用范围 |
|---|---:|---|
| startup_recovery | 15 | PASS；严格参数、legacy、只读 getter、异常记录及源顺序 |
| 原 policy_evaluation_entry | 14 | PASS；受影响入口的既有参数/生命周期/执行保护 |
| 新 runtime_validation_supervisor | 15 | PASS；预算、冻结、重试停止、natural exit、trace/成功谓词接线 |
| Python py_compile | 6 文件 | PASS；入口/helper/监督/freeze/两份新测试，仅语法 |

合计 **44/44 测试方法：6项纯AST/source、38项含CPU行为**（其中1项为AST提取后fake执行；三分类为6静态+37CPU+1混合）。三文件分别为2+13、3+11、1+14，不把这些检查说成真实Kit行为。上一轮51项中的入口14项本次重跑，其余37项依据unchanged bridge/profile/Host/canonical输入复用，不宣称“本次另跑51项”。旧11份语法及正反序/允许并行名义路径PASS保持历史证据；本次source/assets哈希一致后复用路径预检，未把离线名义轨迹当作新的PhysX实验。未重跑Phase B或旧CR12全资格套件。

冻结：`attempt_01/preflight.json` SHA256=`df8b15cdb73ca19cdf4f469fa3033f1323b835d0a83e391eefc4c443fe1d3b1d`；比较证据 SHA256=`9d1069bdfde2d1c340c226da9130edd8844ca713be8094364816ea7caa836b43`；helper SHA256=`36c195c267cdbe6257be647f4a60f16367b4dd279366107a32505262b4e46f23`。完整直接96项/installed8项身份与六份本次变更版本保留在 preflight 和 `repro/attempt_01_source/`；未以当前修后版本覆盖旧 FAIL。

## 5. 实际命令、预算与 attempt

以下为已执行命令记录，cwd 均为 `E:\Project\IsaacLab_HARL`。本轮已成功停止，**不要求再次运行这些命令**。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -I -B -c 'import sys; print(sys.executable)'

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261009_cr12_policy_runtime_validation/repro/freeze_recovery_attempt.py --attempt 1 --reason-file logs/scan_assignment/20261009_cr12_policy_runtime_validation/repro/attempt_01_reason.json

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261009_cr12_policy_runtime_validation/repro/supervise_cr12_policy_runtime_validation.py --prepare --attempt 1

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261009_cr12_policy_runtime_validation/repro/supervise_cr12_policy_runtime_validation.py --run --attempt 1
```

freeze 实际通过 `C:\isaacenvs\isaac45_harl\python.exe -B -m unittest discover -s source/isaaclab_tasks/test -p <filename> -v` 依次执行上述三文件；完整展开如下。执行环境设置 PYTHONUTF8=1、PYTHONDONTWRITEBYTECODE=1；语法 cache 仅在本任务 repro。

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_policy_startup_recovery.py -v
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_policy_evaluation_entry.py -v
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_policy_runtime_validation_supervisor.py -v
& 'C:\isaacenvs\isaac45_harl\python.exe' -X pycache_prefix=E:\Project\IsaacLab_HARL\logs\scan_assignment\20261009_cr12_policy_runtime_validation\repro\syntax_cache -m py_compile E:\Project\IsaacLab_HARL\scripts\environments\run_cr12_policy_evaluation.py E:\Project\IsaacLab_HARL\scripts\environments\_cr12_policy_startup_recovery.py E:\Project\IsaacLab_HARL\logs\scan_assignment\20261009_cr12_policy_runtime_validation\repro\supervise_cr12_policy_runtime_validation.py E:\Project\IsaacLab_HARL\logs\scan_assignment\20261009_cr12_policy_runtime_validation\repro\freeze_recovery_attempt.py E:\Project\IsaacLab_HARL\source\isaaclab_tasks\test\test_cr12_policy_startup_recovery.py E:\Project\IsaacLab_HARL\source\isaaclab_tasks\test\test_cr12_policy_runtime_validation_supervisor.py
```

监督器创建的完整 child 命令（原 `command.json` 的 Windows command line）：

```text
D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u scripts/environments/run_cr12_policy_evaluation.py --usd-path E:\Project\IsaacLab_HARL\source\isaaclab_tasks\isaaclab_tasks\direct\scan_mobile_manipulator\assets\rokeaCR12\derived\fixed_lift0_v1\usd\cr12_fixed_lift0.usd --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261009_cr12_policy_runtime_validation\attempt_01 --device cuda:0 --external-forces-every-iteration on --enable_cameras --info --integration-case cr12_partitioned_m2n4_policy_eval_v1 --policy-seed 20261009 --policy-preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261009_cr12_policy_runtime_validation\attempt_01\preflight.json --gui-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false"
```

child 环境覆盖仅 `PYTHONUTF8=1, HEADLESS=0, ENABLE_CAMERAS=1, LIVESTREAM=0, XR=0`。原入口追加 `--/app/vulkan=false`；SimulationApp 自身提供窗口1440×900/renderer1280×720参数。实际加载的 user.config 为上述独立 private 文件。新监督器无自动 retry 循环。

| 运行 | 实际版本/主要变化 | 启动及最远阶段 | 业务/进程结论 | 继续决定 |
|---|---|---|---|---|
| 历史旧 task attempt_01，**不计新预算** | 上一轮已冻结实现；旧1/1 ledger不变 | 120×0/0xC0000005，未 app_ready/Host/模型 | 0业务步、0采样；全树20.531秒、旧真实FAIL | 作为原始失败保留 |
| **新 task attempt_01，1/3** | 本轮96+8冻结输入、六项窗口候选、入口四行与新监督；seed不变 | 31.172秒构造成功；正式GPU模型/真实采样/四C/terminal/ACK全部到达 | **完整PASS**；112 transitions/1344 physics；目标/Conda/监督0，自然退出229.266秒 | **成功立即停止，不补跑** |

| 固定预算 | 上限 | 本次消耗 |
|---|---:|---:|
| 新任务实际进程创建 | 3 App | 1，unknown creation=0 |
| App 构造 | 180秒 | 31.172秒 |
| 完整所属进程树 | 900秒 | 229.266秒 |
| 完整 Host transition / D | 420 / 12 | 112 / 12 |
| 业务 physics（含失败半块） | 5040 | 1344；partial_block=0 |
| 新 request | 每机器人2/总4 | 各2/总4 |
| 新 request reserve | 1812 ticks | 保持；两批准入时剩余5040/4368，未拒绝 |
| warm/setup | 与业务分列 | reset warm2；Host setup_ticks=0；hidden_settle_steps=0 |

监督保留原owned Job/close/drain方式：890秒开始清理，所属进程等待截止898秒，随后日志线程最多等待1秒，完整上限900秒。此次没有走超时收尾：Conda PID228，target PID26368，均exit0；all_owned_processes_exited=true、remaining_owned_pids=[]、console_drain_complete=true、termination_requested=false、timed_out=false、supervisor_errors=[]、native_fault_evidence=[]。没有清理其他程序。

## 6. 正式模型、真实决策及完整身份链

正式 profile 为 `cr12_partitioned_m2n4_policy_eval_v1`，E1/M2/N4，seed20261009，fresh initialization、stochastic、cuda:0/float32/eval。两个独立 HAPPO actor 各为145→256→256→5、105767参数；centralized critic为143→256→256→1、104223参数。沿用 canonical v2 字段顺序/固定归一化、input LayerNorm及hidden LayerNorm、ReLU、orthogonal和gain0.01；不共享 actor 参数。RNN仅[1,256]接口占位，非 recurrent。HARL构造自然创建 optimizer 对象，**optimizer updates=0**；ValueNorm未创建。没有预采样挑 seed/顺序。

每个 transition 经 actual CR12/P2→I1→I2→actor/forced→I4-2→原 resolver/claim→effective assignment→Host。唯一 Host 推进两机器人共同 physics/render clock；control_context_count=2 不等于两个时钟；proxy_env_constructed=false。原始 raw/logprob/mask/DVM 与 effective 分列保留；本样本有效决策均获对应 claim，数值恰好相等不表示两层合并。

224行 trace =112 `proposal_start` +112 `transition_complete`，无 aborted 行。112个 proposal 时点不等于112次有效采样。两机器人各有效决策2、task proposal2、NO_CLAIM0、forced110；合计 **4有效决策、4task、0NO_CLAIM、220forced**。其中各一次同时有两个合法 task 候选；第二次仍保留 NO_CLAIM。action4在 mask 中合法但本样本未选中，未从动作集删除。

| trace index / source P2 | robot | raw→decoded / effective | 原 logprob | 原 mask（task0,1,2,3,NO_CLAIM） |
|---|---:|---|---:|---|
| 0 / store1, episode0, transition−1 | 0 | 1→1 / 1 | −1.1190794706344604 | [1,1,0,0,1] |
| 0 / 同上 | 1 | 3→3 / 3 | −1.095847249031067 | [0,0,1,1,1] |
| 56 / store58, episode0, transition55 | 0 | 0→0 / 0 | −0.6942415833473206 | [1,0,0,0,1] |
| 56 / 同上 | 1 | 2→2 / 2 | −0.6857102513313293 | [0,0,1,0,1] |

四有效行 DVM=true、policy_active_mask=1；busy forced DVM=false、logprob=0、policy_active_mask=1，沿用 owned task/action，不重复 actor 采样或 request begin。长 claim/request 身份跨 transition 不变；trace source episode均0、transition依次−1…110，publication/open-window身份随窗口验证。机器人实际顺序是 r0:1→0、r1:3→2，来源为真实 actor。

代表性完整记录（r0/task1）：

1. trace0：source P2 store1/episode0/transition−1，publication=`0x14269e6b200`，open_window=`0x141aec7ff00`。I1/I2提供145维actor/143维critic及mask `[1,1,0,0,1]`；真实raw1、logprob−1.1190794706344604、DVM=true，经I4-2送原resolver得到effective1。
2. 原claim提交store2：`run_instance_id=attempt_01, env_id=0, episode_generation=0, robot_id=0, task_id=1, claim_token=0, source_store_version=1, committed_store_version=2`；goal=`attempt_01_e0_r0_t1_claim0_goal`，capture=`attempt_01_e0_r0_t1_claim0_capture`，attempt_id=`attempt_01`。这些身份贯穿claim/request/custody/delivery，业务起点global0。
3. MOVING_OFF至global599；global600到位，稳定121样本约1秒，ON→WAITING_DATA；global602取得fresh RGBA，native physics604、sim time5.033333595842123、render frame735，source frame匹配，相机640×480×4 uint8。custody readonly且对应本claim/goal/capture，数据不以PNG落盘判成功。
4. global602发OFF进入CLOSING，global662为SUCCEEDED_OFF；原close证据30 render opportunities/30quiet、inflight0。Host继续到块末global672，OFF复核35quiet、inflight0，然后将真实C送authority。
5. transition55：facts_consume_token55、authority_receipt_id56，r0/task1与r1/task3各产生一次C增量；r0结果completed/acquired=true，receipt回指上述完整长身份，成功交付后退役。完成数此时[1,1]；随后才准入下一批新claim。
6. 第二批完成后进入旧episode0 terminal111，历史累计[2,2]/143维sidecar→facade copy/ACK，pending0；第一份custody及文件仍保留。逻辑rebuild后没有下一episode采样。

| robot/task/claim token | source→committed store | start / fresh / SUCCEEDED_OFF / receipt后retire 全局tick | C transition / receipt | PNG与metadata |
|---|---|---|---|---|
| r0/t1/0 | 1→2 | 0 / 602 / 662 / 672 | 55 / 56 | [PNG](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/robot_0/task_1/claim_0/camera_rgba.png) · [metadata](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/robot_0/task_1/claim_0/capture_metadata.json) |
| r1/t3/0 | 1→2 | 0 / 602 / 662 / 672 | 55 / 56 | [PNG](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/robot_1/task_3/claim_0/camera_rgba.png) · [metadata](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/robot_1/task_3/claim_0/capture_metadata.json) |
| r0/t0/1 | 58→59 | 672 / 1274 / 1334 / 1344 | 111 / 112 | [PNG](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/robot_0/task_0/claim_1/camera_rgba.png) · [metadata](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/robot_0/task_0/claim_1/capture_metadata.json) |
| r1/t2/1 | 58→59 | 672 / 1274 / 1334 / 1344 | 111 / 112 | [PNG](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/robot_1/task_2/claim_1/camera_rgba.png) · [metadata](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/robot_1/task_2/claim_1/capture_metadata.json) |

第二批fresh native step1276、sim time10.633333887904882、frame1071。各request本地600运动/稳定、2采集、60关闭，共662到SUCCEEDED_OFF，余10 ticks为D12块末保持/OFF确认；每批占共同672业务ticks，两机器人不重复累计同一physics clock。四条实际C均有合法owner/fresh custody/OFF/receipt/退役，唯一task集合{0,1,2,3}；R=0，failed_pairs全false，没有取消/竞争样本，相应成功率分母0、N/A。trace未独立保存原始U数组，因此不虚构一个原始U计数；可复核的所有updated_robot_state均未进入UNAVAILABLE，结果也没有不可用失败。

## 7. Terminal、守卫与时间

旧 episode0 在transition111因 `ALL_TASKS_COMPLETED=1` 正常terminated、非truncated。coverage=[true,true,true,true]、累计completion_count=[2,2]，task_state=[4,4,4,4]、owner=[−1,−1,−1,−1]，failed_pairs全false。**最后transition新增完成仅 `[true,false,true,false]`（t0/t2），不是再次完成四任务。** facts_consume_token111、authority_receipt112；terminal143维critic sidecar及143维audit保留，非截断终止没有bootstrap，bootstrap_present=false/projection_valid=false符合该分支，不能将其误读为sidecar丢失。

facade历史1行、ACK完成、pending_slots_after_facade=0。safe_terminal_logical rebuild前后physics clock和机器人q/dq/q_cmd/scanner完全相同；当前P2已到store116/episode1，completion_count重置[0,0]，result_present=false。这是逻辑下一episode初态，**旧成果在terminal history中，不从reset后P2反推旧terminal；也没有执行第二episode**。policy_metrics.stopped_after_terminal=true、aborted=false。

两机器人 clock/joint/contact/geometry/frame/render_clock 六类原guard分别各检查1344业务ticks，all_guards/native/visual-preinit/mount检查通过，native参数未变。跨机器人AABB检查4033次：actual1344、command2688及初态1；逻辑pair403300，coarse4033、fine0，最小coarse gap=1.1359997480628685m。本样本coarse整体AABB已分离，fine0不是关闭守卫。原资产保护通过，无物理失败半块。

actual motion重叠1108 ticks，first1/last1272；两机器人各自相机/product独立且身份三次采样稳定，各prepare/create/init1、begin2、OFF请求/确认2、retire2、有效release1、errors=[]。本样本阶段同步，mixed_stage_observed=false、off_a_fresh_b为空；**不把它宣称为新增“一个OFF另一个fresh”的错峰隔离测试**，旧固定72tick错峰证据仍属于历史已接受运行。

业务受控仿真时间为11.2000005841255秒（1344×1/120名义11.2秒）。warm2为0.01666666753590107秒，最终native clock为1346 / 11.21666725166142秒；不能把warm算成业务步或把真实wall当成欧氏ranking cost。canonical中的scanner到viewpoint欧氏cost仍仅用于ranking，不等于真实轨迹时间、能耗或性能评价。

监督起止：**2026-10-09T21:15:59.123+08:00 → 21:19:48.387+08:00**。

| 同一监督时钟的非重叠区间 | 秒 | 含义 |
|---|---:|---|
| t0→App constructor begin | 4.297 | 进程启动/参数/既有pre-App CUDA |
| constructor begin→app_ready | **31.172** | App构造；未触发180秒上限 |
| app_ready→policy_models_ready | 6.031 | 双机setup、warm2、模型构造等合计窗口 |
| models_ready→policy_episode_completed | 184.359 | 策略循环、真实执行/采集、terminal/ACK、最终native检查及Camera release；不是纯physics耗时 |
| episode_completed→全所属树退出/排空 | 3.407 | 结果保存及自然收尾 |
| 合计 | **229.266** | 900秒预算使用口径 |

阶段标记t：physics_ready=40.313/40.438，models_ready=41.500，首claim=41.984/42.000，首controlled_step=42.891，episode_completed=225.859，work_completed=226.047，STOP返回=226.406，app_close_begin=226.594，全树退出=229.266；close_begin后2.672秒结束。它们是监督接收stage的elapsed时间，不能冒称细粒度函数性能测量。

入口raw result仍为 `WORK_COMPLETED_PENDING_PROCESS_EXIT` / `BUSINESS_PASS_PENDING_NATURAL_PROCESS_EXIT`，这是子进程关闭前的真实记录，未回写成exit已知。最终supervisor补齐natural exit并判定 **CR12_POLICY_EVALUATION_COMPLETE_LOOP_PASS**：business、authority_terminal、capture_off_custody、budget_and_single_episode、setup、policy_trace、safety_and_resources、configuration、natural_exit、startup_recovery **10/10 true**。独立只读复核从224行trace重算4决策/四C及身份、复用完整谓词均一致。

## 8. 结论与停止边界

| 层次 | 结论 | 能证明的范围 |
|---|---|---|
| A 源码/CPU/策略接口 | **PASS** | 新局部工程接线44项与语法通过；正式模型在本App真实构造、采样、I1/I2/I3/I4-2和raw/effective分离运行通过 |
| B 真实业务单episode | **COMPLETE LOOP PASS** | 固定E1/M2/N4/seed20261009、4/4真实C、custody/OFF/receipt/退役、旧terminal143/history/ACK与自然退出 |
| C 算法/学习效果 | **NOT_EVALUATED** | fresh网络、单seed单episode，无更新/returns/GAE/checkpoint，不能证明策略优劣或学习收敛 |

未解决的问题：120×0原生故障唯一原因、候选各项必要性和长期启动可靠性仍UNKNOWN；一般布局/路径/共享竞争、取消/不可用/在途异常、连续collection及学习未由本样本验证。旧窗口FAIL、旧1/1预算和所有原始证据保留；新候选没有自动推广成其他入口默认值。

本轮已满足成功停止条件，只使用1/3，剩余2次不补跑。下一步最小动作是 **GPT审阅本报告及必要raw**；若接受，再单独讨论reward/schema、连续rollout/collector与一次reviewed学习更新的范围。本轮不自动开始这些阶段，不要求用户重看录像，不操作Git。

本报告与代码/测试在当前工作区；`logs/` 的原始日志、JSON、PNG、冻结副本和一次性监督/freeze脚本受既有ignore规则影响，**仅在本机当前工作区可取，不随新checkout自动出现**。本次未打包、上传、提交或修改ignore；需要跨机器审阅时再提供最小相关证据。

## 辅助证据对应表

| 结论/检查项 | 文件位置 | 关键字段或定位 | 用途 |
|---|---|---|---|
| 最终完整PASS/自然退出/预算 | [supervisor_result](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/supervisor_result.json) · [实际创建账本](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/app_budget/attempt_01_process_created.json) | classification、completion_checks、budget_after、exit/drain | 最终判据及1/3实际消耗 |
| 真实业务、模型、terminal | [result](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/result.json) · [trace](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/policy_execution_trace.jsonl) | policy_model、host_summary、requests、terminal_history/transport；trace0/55/56/111 | 原始事实；entry pending由监督补齐，不回写 |
| 身份链与离线重算 | [evidence_summary](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/repro/attempt_01_evidence_summary.json) · [提取脚本](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/repro/summarize_attempt.py) | decisions/chains、224行、四C、raw hashes | 从同一raw提取，无新采样 |
| 启动对照/UNKNOWN | [startup_comparison](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/repro/startup_comparison.json) · [console](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/console.log) · [Kit副本](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/kit_20261009_211603.log) | comparison、native窗口3402行；Kit D3D12 | 成功候选事实，不推定唯一根因 |
| 实际命令/配置/输入 | [command](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/command.json) · [preflight](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/preflight.json) · [config summary](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/attempt_01/source_private_config_summary.json) | argv、96+8 SHA、seed、candidate、source/private | 实际版本及加载身份 |
| CPU/一次性复现入口 | [cpu_checks](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/repro/attempt_01_cpu_checks.json) · [freeze](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/repro/freeze_recovery_attempt.py) · [supervisor](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/repro/supervise_cr12_policy_runtime_validation.py) | 三测试log/exit0、syntax6、固定账本/停止谓词 | CPU与运行编排边界；不能据此追加App |
| 本轮保护/旧FAIL保持 | [post_run_audit](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_runtime_validation/repro/attempt_01_post_run_audit.json) · [旧FAIL监督](../../../../../../../../logs/scan_assignment/20261009_cr12_policy_evaluation/attempt_01/supervisor_result.json) | 哈希保持、旧FAIL及旧额度 | 保护既有工作与失败证据 |
