# CR12 Shared HAPPO Learning Integration — B-Native Recovery Verification

日期：2026-11-14，Asia/Shanghai。仓库：`E:\Project\IsaacLab_HARL`。

## 1. 结论与停止依据

**B-R1 发现首次运动准入合同的直接阻断，B-R2 尚未启动。** 本轮不是新的原生失败尝试：新原生 App=0、原生 episode=0、reviewed update=0、新原生 W0/W1=0。授权的一个 App 额度尚未消耗。不能标记 `B_NATIVE_LEARNING_TRANSACTION_VERIFIED`，没有进入 C 的新依据。

初始 NO_CLAIM 的空 plan source-check 修复仍在，且文件与上一轮最终验证版本完全一致。新增一条 CPU 回归发现：r1 等待一个完整 D12 后仍能决策，合法提出 t2，经原 Resolver/Authority 成功建立新 Claim/binding；但 `_begin_route` 调用的原 `admission_metrics` 要求首次 route 的**全局 physics step 在 [2,4]**。此时已经是 step 14，所以准入失败。当前源码并未完整支持 `NO_CLAIM → 延后首次 Claim → route`。

用户本次附件明确要求：“若必须修改Authority核心语义、控制合同、安全门限或重构执行状态机，停止相关实施并提交设计问题，不得自行扩大范围。” 此次拒绝来自正式控制合同中的硬性准入谓词，不能仅靠空值修复解决；本轮未删除、放宽、旁路该谓词，未伪造时钟，未强制初始领取。按上述明确停止条件提交本报告，等待 GPT 审查。

## 2. 开始状态、历史及版本边界

分支 `main`，HEAD `0349eea53cea95607656f578d41695e702785fe5`，暂存区为空。开始时已有上一轮 A+B 的 20 个 tracked 修改、7 个 untracked 文件，另有用户既有 `.gitignore` 修改；准确清单保存在本轮 `repro/starting_state.json`。这些工作树实现不是已提交版本。

前置报告：[A+B 实施与唯一原生尝试](CR12_SHARED_HAPPO_LEARNING_AB_IMPLEMENTATION_REPORT.md)。上一轮真实 raw `[1,4]`、effective `[1,-1]`，native step 3 因 `_acceleration_scope` 解引用不存在的 plan 抛出 TypeError，完整 D12/collector/update 均 0。这是旧运行事实，本轮未将其改为通过。

本轮开始逐文件对照上一轮 `post_fix_cpu.json` 的最终 SHA256，三个文件精确匹配：

| 文件 | 开始时 SHA256 |
|---|---|
| `S/_cr12_multi_robot_runtime.py` | `269c67e9f611d5722872f034b5054d222c11ffe7df7cdbd39ea7f9654eda8f56` |
| `S/_cr12_shared_actor_snapshot.py` | `4b31b4186c2c70246e3187d90f6133c37466db82e1053cfd49a130c20b8d360e` |
| `Q/test_cr12_shared_learning.py` | `2cde69ecc6364a115f6353c5e1306ad3270b4e5222c13260928d606d013cbbee` |

`S/`=`scripts/environments/`；`Q/`=`source/isaaclab_tasks/test/`；`T/`=`source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`。

旧运行组、W0、失败日志、修复前 native source snapshot、A+B 主报告均保留原位；没有写入旧运行组。历史 37 项及修复后 7 项 PASS 只作为原版本证据，本轮没有重复这两个集合。

## 3. 原修复的当前语义

当前 `MultiRobotRuntime._acceleration_scope` 在 `session is None and plan is None` 时返回 `None`。随后 `_source_checks` 仍执行原 fresh/passive source、真实/合成端口反馈、mount、source receipt 等检查；无 route 不获得 post-admission acceleration scope。原始 passive provider/writer 初始化不等于创建了任务 route 或 arm session。

`_dispatch` 初始只对有 binding 的 slot 调用 `_begin_route`；后续 `CLAIMED` slot 也调用同一原函数。已有活动 route 仍使用原 admission reference、执行 phase 和 response 检查。没有新增 NO_CLAIM 冷却、UNAVAILABLE 分支或强制任务选择。

源码中的首次 arm session 创建仍位于 `_begin_arm`：`session is None` 时调用 `adapter.begin_arm`，已有 session 才走 retarget。此次延后首次领取在 route 准入处被挡住，**未运行到新 arm session 创建**，不能声明该后续路径已验证。

## 4. 唯一新增 CPU 测试与结果

新增 `SharedLearningTests.test_no_claim_then_legal_first_claim`，复用正式 `MultiRobotRuntime`、原 Resolver、Lifecycle Authority、canonical learning route/collector 和既有 `SharedRuntimeFixture` synthetic ports。只在 CPU 测试内指定 proposal：先 r0→t1、r1→NO_CLAIM；下一决策 r1→t2。其 logprob 由原网络对指定 action 计算。**这些动作不是原生随机采样证据。**

本轮只增加这一条测试，执行两次，均失败于同一合同：

1. `prepare_cr12_shared_learning.py --recovery`：1 test、1 failure、0 errors；unittest 12.587 秒，准备器记录 elapsed 12.937 秒。registered inputs 做 AST/current-byte 绑定，不代表运行所有注册测试。源码在该次执行前后 hash 未变。未生成 preflight，未进入 supervisor。
2. 为准确定位已完成边界，在同一测试的失败断言之前补充 D12、collector、reward、DVM、binding、Claim 计数断言；定向 pytest 再运行这一条：`1 failed in 14.56s`。所有新增前置断言通过，最终在 `assertTrue(advanced, r.first_failure)` 失败。没有再次运行 37/7 项集合。

没有将该测试标记为 xfail/skip，也没有删除其期待的正常 route 行为。它是当前已知缺陷的可重现失败测试，交付状态不是全绿。

### 4.1 CPU 中已观察到的状态转移

| 时点/字段 | 实际 CPU 结果 |
|---|---|
| 初始 r0 / r1 | r0 Claim t1；r1 NO_CLAIM |
| step 13 的 r1 | binding/plan/session 均 None；carrier returns=0；acceleration scope=None |
| 完整业务区间 | setup=2 后完成 12 business intervals，完整 D12=1 |
| canonical collector / reward | insert=1、reward receipt=1；team reward=-0.0004，ΔC=0、名义 Δτ=0.1 秒 |
| 下一决策 r1 | DVM=true，raw=2，effective=2，成功绑定 t2 |
| Claim/binding 总数 | Claim batches=2，bindings=2；分别初始 r0 与延后 r1 |
| r1 身份 | request ordinal=1，claim token=1，store version 3→4；有独立 goal/capture identity |
| 完成及终态 | Complete=0、terminal ACK=0 |
| r1 准入失败处 | phase=CLAIMED，source accepted=true，当前/前一 source clocks=14/13 |
| r1 route | route_ref/start/target_count=None，route submitted/completed=0；未创建 route/session |

这些事实说明 NO_CLAIM 没有使机器人永久失去决策资格，也未在重新领取前错误强制 Continue 或标记 UNAVAILABLE；Resolver/Authority 已经接收合法新 Claim。不能据此声称完整的“新 binding/route/session”链条已成立。后续正常执行及不重复领取的成功路径断言尚未到达。

### 4.2 最早阻断

`category=PLANAR_MOTION_START_ADMISSION_NOT_ESTABLISHED`，`where=m2_main_service`，`operation=_begin_route`，robot=1。

```text
admission.passed = false
admission.failures = [{gate: fresh_baseline_index, value: 14, limit: [2,4]}]
admission.pair.passed = true
admission.budgets = {}
```

全部已运行 source/pair 检查没有另一个失败项。`budgets={}` 表示源码在此前已有失败时没有继续计算 residual budget，**不是 residual budget 已通过**。不能把这个未计算项转为物理安全结论。

## 5. 合同问题及建议审查范围

直接公式在 `S/_cr12_task_station_planar_contract.py::admission_metrics`：从真实 sample 取全局 clock，执行 `2 <= step <= 4`；无前置失败才进行 plan baseline identity 及 residual budget。`MultiRobotRuntime._begin_route` 对 `requests_started==1` 一律调用它，因而将团队 fresh 初始化窗口应用到每个机器人的首次领取，即便机器人此前合法 idle。

相关消费者已定向查看：

- `S/_cr12_task_station_planar_runtime.py` 的旧 fresh admission 使用同一函数。
- `S/_cr12_task_station_planar_supervision.py` 独立重算该 admission，不适合直接全局删去窗口。
- `S/_cr12_multi_robot_numeric_review.py` 单独要求 **team business origin** 在 `b=2..4`；这与某机器人延后首次 route 的 clock 是不同事实。其 route response 使用实际 route baseline/local row。
- `Q/test_cr12_task_station_planar_contract.py` 已有 source/pair/receipt 与 residual budget 检查；本轮只读，未重跑或修改。

建议后续设计明确区分“fresh 团队业务起点”和“合法 idle 后首次运动准入”：前者保留 [2,4] 初始化语义；后者是否允许用当时相邻、已验证的真实 samples/receipts 建立独立首次 route baseline，并继续执行原 plan identity、residual budget、source、native 与控制检查。需要同步审查在线消费者与独立 reviewer，不能伪造 step=2、复用初始旧样本或把该 route 当成已有 session 的 continuation。

这是一项建议，**尚未实施**。没有扩展到 Authority 核心、重新设计执行状态机或新建通用资格系统。必须先确定合同修订范围，不能把本次 CPU 失败当成 HAPPO 策略质量失败，也不能断言未经运行的新原生一定会选择同一后续 proposal。

## 6. B-R2、W0/RNG、学习更新与 C 状态

计划仍是用户指定 staggered 场景、E1/M2/N4、r0{0,1}/r1{0,2,3}、145D/143D/Discrete5、`cr12_shared_happo_learning_ab_v1`、seed/order seed=20261114、原控制 `mobile_shared_initial_anchor_policy_v1`、motion `integrated_demo_no_initial_anchor_v1`、trust `no_initial_anchor_box`。没有修改模型结构、参数或 sampling 语义。

| 本轮要求 | 当前实际状态 |
|---|---|
| 新 fresh App / PID / native source identity | NOT_RUN；没有 attempt_01、command/preflight、native PID |
| 新原生 stochastic raw/logprob/mask/DVM/effective | NOT_RUN；第 4 节仅 CPU 指定 proposal |
| 新原生 Claim/Owner/实际任务执行 | 0；不能把 synthetic binding 当成真实执行 |
| 新原生完整 D12/reward/collector | 均 0；CPU 的一个完整槽单独记录 |
| Terminal/retire/ACK/exact-prefix | 新原生未建立；CPU 测试也未成功 seal |
| reviewed update / returns / GAE / sequential factor | 未调用 reviewed transaction；无本轮真实数值结论 |
| Actor/Critic/ValueNorm 优化、rollover、S10/progression | 本轮更新次数 0；没有成功更新后的参数变化/梯度摘要 |
| 新原生 W0、初始/sampling RNG 与旧 W0 精确比较 | NOT_RUN_NO_NEW_NATIVE_W0；不能报匹配或差异 |
| W1 与独立 W0/W1 CPU reload | 未生成 W1、未运行新原生 snapshot reload |
| 原生资源关闭 / physical stop | NOT_APPLICABLE_NO_NEW_APP；不套用旧 App 的关闭 PASS/FAIL |
| C 阶段 | 未运行，无本轮完整学习事务依据 |

CPU fixture 的 `SharedLearningSession` 会在临时目录构建模型及 CPU W0，测试清理随临时 fixture 结束；其 `source_kind=cpu_synthetic`，并非本轮原生 W0，未作为新的 native digest/RNG 比较对象。旧真实 W0 的独立加载结果仍属上一轮报告；没有重新加载旧 W0 来冒充新 W0/W1 核对。

授权 App 上限=1，本轮消耗=0；不是额度耗尽，而是用户明确规定的合同设计停止条件已触发。后续不能仅凭此报告自动启动，先审查设计问题。

## 7. 本轮修改和实际命令

本轮代码改动仅两处：`Q/test_cr12_shared_learning.py` 增加上述单个回归；`S/prepare_cr12_shared_learning.py` 增加 `--recovery`，只选择该测试并准确记录 scope/test names/授权用途，旧默认 A+B 测试选择不变。没有修改 runtime、控制合同、场景、Camera、installed HARL、训练数学或 `.gitignore`。

工作目录 `E:\Project\IsaacLab_HARL`。实际命令：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run -p 'C:/isaacenvs/isaac45_harl' python -c "import sys; print(sys.executable)"
# 确认为 C:\isaacenvs\isaac45_harl\python.exe

& 'C:/isaacenvs/isaac45_harl/python.exe' -u -B -X utf8 scripts/environments/prepare_cr12_shared_learning.py 'logs/scan_assignment/20261114_cr12_fixed5s_handoff_shared_happo_b_recovery_01' --recovery
# exit 1；1 test failure；未生成 preflight、未启动 App

& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 -m pytest -q source/isaaclab_tasks/test/test_cr12_shared_learning.py::SharedLearningTests::test_no_claim_then_legal_first_claim *> logs/scan_assignment/20261114_cr12_fixed5s_handoff_shared_happo_b_recovery_01/repro/reclaim_diagnostic.txt
# exit 1；1 failed in 14.56s；补充前置断言均通过，同一 admission 阻断

git diff --check
```

本轮修改 Python 文件 AST 通过，`git diff --check` 通过；功能测试仍 FAIL，不能用语法通过代替状态转移通过。第二次测试使用最终测试 hash `18719c1268f3c89e5faf3e0406f4dd681fc3721204acf0e8e20b4bbfc91081f0`；第一次 CPU observation 绑定较早的同一新增测试版本，未回写其 hash/结果。

## 8. 证据、历史保护及结束状态

`G/`=`logs/scan_assignment/20261114_cr12_fixed5s_handoff_shared_happo_b_recovery_01/`。下列运行材料是本机忽略目录下证据，不暗示随 Git checkout 交付；没有复制大型 raw/weights 到 AgentRead。

| 证据 | 本机路径 | 支持范围 |
|---|---|---|
| 初始状态与旧修复精确对照 | `G/repro/starting_state.json` | HEAD、完整 dirty 清单、旧修复 hash、历史正文 hash/长度 |
| 本轮目的 | `G/invocation.json` | recovery 授权及 seed；不是 App 已启动证明 |
| 首次最小 CPU 失败 | `G/repro/cpu_observation.json`、`.txt` | 1 test、原异常详情、当时源码绑定与环境 |
| 最终单测失败 | `G/repro/reclaim_diagnostic.txt` | 完整前置断言与相同 route 准入失败，14.56 秒 |
| 小型归约 | `G/repro/recovery_result.json` | 从实际 traceback 提取首错、CPU 前缀断言、native 未运行、最终相关源码 hash |
| 结束检查 | `G/repro/final_checks.json` | 历史正文保留、变更语法、导航链接、暂存区、相关进程 |

`TASK_PROGRESS.md` 和 `REPORT_INDEX.md` 只前置本轮结论，原字节正文保留。A+B 主报告及原 `.gitignore` 保持原 SHA256。测试进程自然 exit 1；未启动正式 supervisor/entry、未 force kill；结束检查没有本轮 CR12 Python/Kit 残留进程。此处不作实际物理停机声明。

未执行 git add/commit/push/reset/checkout/clean，暂存区仍为空。保留当前失败测试及两次独立 CPU 失败记录，等待 GPT 对“延后首次运动准入合同”作独立审查；B-R2 与 C 均未完成。
