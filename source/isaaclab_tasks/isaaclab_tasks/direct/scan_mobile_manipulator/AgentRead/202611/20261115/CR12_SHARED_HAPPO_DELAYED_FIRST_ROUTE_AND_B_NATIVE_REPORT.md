# CR12 Shared HAPPO — Delayed First-Route Admission Repair + B-Native Verification

报告日期：2026-11-15，Asia/Shanghai；工作跨越 11 月 14 日晚至 15 日凌晨。仓库 `E:\Project\IsaacLab_HARL`，分支 `main`，HEAD `0349eea53cea95607656f578d41695e702785fe5`；工作树实现，未暂存、未提交。

## 1. 结论与停止位置

**延后首次 route 准入修订已通过针对性 CPU 验证，并在唯一新原生 App 中实际执行；完整共享 HAPPO 学习事务仍未完成。**

原生初始 raw `[1,4]`，r0 Claim t1、r1 NO_CLAIM。step14 时，r1 自然随机采样 **t3**，经原 Resolver/Authority 建立 Claim/binding，并使用当时真实 actual 状态通过新版首次 route admission。随后 r1 实际提交并消费 24 个 carrier target，r0 消费 36 个；两者都还处于 route，尚未建立首次 arm session。

在 step38，第三个完整 D12 已经被 Authority finalize，但全队 forced Continue 的 facade 返回普通 `EventFacadeStepResult`，canonical learned collector 要求 `EventFacadeProposalStepResult`，因此报 `i42_step_result_type`。实际为 **3 个完整 D12、2 个已提交 collector 槽、0 Complete、0 reviewed update、无 W1**。这不是本轮 admission 修订失败，也不是策略质量或学习收敛结论。

原生退出后，对这个明确的局部接口缺陷及初始 idle 的离线 phase 统计缺项完成最小修复；2 项相关 CPU 测试和 8 个 subtests 通过。**修复后的 collector 路径未再原生验证**。本轮唯一 App 额度已消耗，不启动第二个 App，不进入 C，不能标记 `B_NATIVE_LEARNING_TRANSACTION_VERIFIED`。

## 2. 历史依据、授权与开始状态

直接前置报告：

- [A+B 实施、首次原生失败和 W0](../20261114/CR12_SHARED_HAPPO_LEARNING_AB_IMPLEMENTATION_REPORT.md)。原生 step3 空 plan 首错；修复后 CPU 通过，但完整共享学习未成立。
- [B 恢复的 CPU 准入阻断](../20261114/CR12_SHARED_HAPPO_LEARNING_B_NATIVE_RECOVERY_REPORT.md)。旧 `fresh_baseline_index` 拒绝 step14；当轮未启动 App。

本次用户明确批准区分 Team Fresh Initialization 与 Delayed First Route Admission，保留物理安全约束及控制器数学；R1/R2 无阻断后最多一个新 App、一条 on-policy episode、最多一次 reviewed update。执行遵循当前 `AGENTS.md`，没有再做 Phase B/L3、nearest 原生实验或长期训练。

开始时 HEAD 如上，暂存区为空；继承 21 个 tracked 修改（含既有 `.gitignore`）及 8 个 untracked 文件。准确清单和历史文件 hash 在 `G/repro/starting_state.json`。旧失败测试完整字节另存 `G/repro/prior_failing_test_snapshot.py`，SHA256 `18719c1268f3c89e5faf3e0406f4dd681fc3721204acf0e8e20b4bbfc91081f0`，与上一报告最终版本一致。原测试保留并增强，未 xfail、skip 或降低原 route 成功期望。

本文 `S/`=`scripts/environments/`，`Q/`=`source/isaaclab_tasks/test/`，`T/`=`source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`。

`G/`=`logs/scan_assignment/20261115_cr12_fixed5s_handoff_delayed_first_route_happo_01/`。准备记录始于 11 月 14 日 23:58，正式原生运行在 11 月 15 日；这是全新运行组，未复用或覆盖旧 attempt。

## 3. R1：合同适用范围修订

### 3.1 原 [2,4] 的用途与保留

原 `S/_cr12_task_station_planar_contract.py::admission_metrics` 从 sample 读取全局 completed physics step，要求 `2 <= step <= 4`，服务于原单机/团队 fresh 初始化与第一组实际运动基准。旧 runtime 在每个机器人的 `requests_started==1` 都调用它，把“第一次领取”错误等同于“团队初始化”。

本轮保持 `admission_metrics` 默认行为及返回结构不变，原单机 task-station runtime 和对应独立 reviewer 继续使用它。`_cr12_multi_robot_numeric_review.py` 中 team business origin 的 `b=2..4` 检查保持。没有改成 [2,14]，没有扩大任意上限、伪造 clock 或全局取消窗口。

### 3.2 新共享首次 route 入口

新增 `shared_first_route_admission_metrics`，标识 `shared_current_state_first_route_v1`。它要求当前 integrated shared first-route plan、已有合法 fresh team origin，以及发生于该 origin 后的真实 sample；不适用于旧单机 profile 或 continuation plan。

两入口调用同一内部数值实现，仅 fresh 入口继续应用全局 [2,4] 条件。其余原检查共同保留：current/previous receipt、clock/identity、相邻实际 samples、source pose、owner sequence、pair metrics、plan execution identity、B0/A0 与当前 actual 的一致性，以及原 residual budget。没有新速度/角度/等待阈值。

runtime `_begin_route` 仍首先调用原 `bridge.require_task_write`，验证当前 Ak、binding 对象、Owner/P2 和当前 boundary；原 preclaim 编译、请求额度、carrier allocation、geometry/contact、passive/native 检查保持。仅当前 shared demo 在 business 已开始、该机器人首次 route、无旧 plan/session 时选择新入口；初始两机正常 Claim 仍走 fresh。后续已有 session 的 transport hold/retarget 分支未修改。

### 3.3 真实 plan 起点与预算

源码确认 `compile_trajectory(sample,...)` 使用当前 `sample['carrier']['pose_xyzw']` 和 `sample['body_poses']['agv']` 构造 C0/A0/M0、位移与 yaw；不是拿初始化固定 actual 替代当前 source。原合法起始 station 的容差检查保留，固定 WORLD task goal/终点和轨迹数学未改，没有重新锚定 controller。

原生 r1 的直接证据：

| 字段 | 实际结果 |
|---|---|
| team origin | step2，native time `0.01666666753590107` |
| 新 route origin | step14，native time `0.11666667275130749`，task3，first_route=true |
| source 对 | 原实际 step13/14 samples/receipts；pair PASS |
| B0/A0 | 与 step14 当前 actual 数组精确一致 |
| AGV 相对 team origin 位移 | `3.816559456248789e-7 m`；采用当前 A0，没有复用旧 A0 |
| route target / measurement 数 | 1754 / 1874，后者包含原 120 个 observation intervals |
| 当时剩余业务 horizon | `20580 - 12 = 20568` intervals，约 171.4 名义秒 |
| residual Carrier linear/angular total | `0.0426116381 m/s²` / `0.0341165299 rad/s²` |
| residual AGV linear/angular total | `0.0570933322 m/s²` / `0.0523658108 rad/s²` |
| 原 residual 上限 | `0.1 m/s²` / `0.3 rad/s²`，均有正 margin |

这里 budgets 是本次实际运行并返回的检查，不再是上一轮失败时的 `{}`。当前 route 小于剩余 horizon；这不是所有后续任务必定完成的保证。全局 horizon/原请求及 carrier 预算继续生效，没有增设“必须能在剩余 H 完成整集”的新动作门。

### 3.4 在线与独立 reviewer

新 admission 及 route 事件保存真实 clock、`admission_kind` 和原 team origin。numeric reviewer 保留相邻 source receipts，对带新标识的事件从原始当前 sample 重新编译 plan、重新计算 admission，要求 route 与已重算的 admission 对应。当前绑定仍由原 BusinessCameraSink 独立验证。

旧 raw 中没有该新标识的事件保持旧解释路径；team origin 检查未放宽。原生最初的独立归约中 native/numeric、business、physics、handoff 各自 verified=true；全局归约的另一个 phase 统计问题见第 7 节，不能隐去。

## 4. R2：针对性 CPU 验证

所有物理 samples/plant/Camera ports 都明确为 synthetic。调用真实 Python runtime、Resolver、Authority、collector 和数值合同，不代表 PhysX 动力学验证。

正式准备运行 4 项测试，`Ran 4 tests in 33.564s, OK`：

1. 原 `test_no_claim_then_legal_first_claim`：初始 r0→t1/r1→NO_CLAIM；完整 D12 后 r1→t2；DVM 合法、原 resolver/Claim、新 binding、step14 route、当前 B0/A0 一致及下一 boundary 真实 CPU 模型 target consumption 成立。保持一轮 Claim、一个 collector 槽，未创建提前的 arm session。
2. 原 `test_initial_no_claim_survives_next_source_and_complete_d12`：无 binding/plan/session 的 passive/source 路径跨过 12 business intervals。
3. 新 `test_current_nearest_initial_claims_and_original_origin`：当前场景 nearest 初始两机均 Claim、business origin=2、原 route target 提交，numeric/business 无错误。
4. 新 `test_original_fresh_window_and_profile_stay_strict`：默认 fresh 在 2/3/4 PASS，1/5/14 拒绝；旧单机 plan 不能借 shared 新入口放行。

延后 route 测试使用同一实际 CPU fixture 的 step14 状态增加负例：过期 receipt、receipt identity 不匹配、非相邻 samples、错误 plan B0、residual budget 不足均拒绝；错误 team origin、continuation plan、None/外来 binding、错误写入 boundary 均拒绝。没有另建状态机。

既有 `TwoTaskControlTests.test_same_session_joint_hold_and_retarget_keep_global_generation` 也实际运行通过，确认被测旧 continuation 保留 session/controller/global generation。未运行整个旧控制测试集合或 37 项 A 测试。

准备迭代事实保留：最早仅原失败测试在修订后 PASS（16.26 秒）；扩展负例时测试自身对受保护 binding 做 deepcopy 引发 mappingproxy 错误，改为仅复制 binding 外壳来验证对象身份拒绝。首次组合准备的 continuation 模块装载了禁止 torch 导入的测试 finder，导致两个学习测试构造时错误；该次 continuation、fresh、nearest 通过。将有副作用的 continuation 模块从同进程学习组合移出，保留其已有独立结果，随后上述 4 项正式准备全部通过。未修改 installed HARL 或绕过生产检查。

## 5. R3：唯一原生 App、模型与动作

正式 `--prepare` 返回 `prepared=true, process_created=false`。随后只执行一次不带 `--prepare` 的原 supervisor：target PID **24964**，conda PID **17568**。原生开始约 `2026-11-15 00:00:18+08:00`，owned elapsed **47.781 秒**；最终 supervisor exit code=1。

场景保持 `staggered-multidirection-demo`、E1/M2/N4、r0{0,1}/r1{0,2,3}，只有 t0 共享。Actor145/Critic143/Discrete5/NO_CLAIM4，profile=`cr12_shared_happo_learning_ab_v1`。控制=`mobile_shared_initial_anchor_policy_v1`，motion=`integrated_demo_no_initial_anchor_v1`，trust=`no_initial_anchor_box`。预算由当前合同派生：20580 business intervals / 1715 D12；未恢复旧 H117.5。

初始化 seed 和 actor-order seed 均 **20261114**。真实采样 `deterministic=False`，未强制动作、未禁用 NO_CLAIM、未换 seed 或重采样筛选。

| OPEN / D12 | raw | effective | DVM r0/r1 | behavior logprob r0/r1 |
|---|---|---|---|---|
| 初始 OPEN step1，业务 origin step2 | `[1,4]` | `[1,-1]` | true/true | `-1.0944849253 / -1.3918579817` |
| OPEN step14 | `[1,3]` | `[1,3]` | false/true | `0 / -1.3958173990` |
| OPEN step26，全队 Continue | `[1,3]` | `[1,3]` | false/false | `0 / 0` |

初始 mask 分别 `[T,T,F,F,T]`、`[T,F,T,T,T]`；step14 r0 仅 t1，r1 仍 `[T,F,T,T,T]`；step26 两机分别仅已有 t1/t3。没有 nearest 调用（baseline_calls=0），没有新 Claim 冲突。本轮验证 raw/effective 各自保留，未出现实际冲突 loser，不能把冲突分支说成本次原生已覆盖。

实际有效 DVM 行=3（r0 一次、r1 两次）；network forward 计数 `[2,4]` 含每条 DVM 额外一次确定性 snapshot probe，并非多次随机选动作。critic forward=3。

Claim batches=2、bindings=2：r0 owner t1、r1 owner t3。至失败时二者仍保持真实请求身份与 ownership，未伪造 Release/Complete。r0 route 总计划1888 targets，实际提交/消费36；r1 总计划1754，实际提交/消费24，共60次 target attempt/return。没有到 route endpoint、arm定位、Camera acquisition 或任务完成阶段。

## 6. 原生 Reward/Collector、首错和更新边界

实际 total physics=38，其中 setup=2，business=36；Authority finalize=3，完整 D12=3，区间分别 `[2,14]`、`[14,26]`、`[26,38]`。三个 Authority outcome 均非 terminal、非 truncated、无 C/Release。

`committed_slots.jsonl` 仅两行：slot0/1 的 transition keys `[0,0,0]` / `[0,0,1]`，各 nominal seconds=0.1、ΔC=0、reward=-0.0004，team broadcast；已提交 reward 总和=-0.0008。保留原始 raw action/logprob；无 setup/partial/优化墙钟填充。

第三个 D12 的物理执行和 Authority finalize 已完成，但 collector=2，不能记作第三个训练槽。绑定运行源码中的调用顺序表明第三次 `complete_reward` 已返回，之后才发出第三个 `m2_block_complete`；但第三条 reward receipt 详情没有独立持久化到 committed-slots 文件。其 -0.0004 只能由已完成业务区间和公式推导，不能声称已有第三条持久化 collector reward 记录。没有补造、回放或 padding。

首错：

```text
native step: 38
category: OBSERVATION_CONTRACT_NOT_ESTABLISHED
where: m2_main_service
type: EventDormantLearnedPolicyRouteError
failure_code: i42_step_result_type
expected: EventFacadeProposalStepResult
actual: EventFacadeStepResult
```

根因是 learned bridge 在 DVM 全 false 时走了原 baseline 的 `begin_without_new_claim`。这不会重新 Claim，但返回类型不满足 canonical learned collector。step26/38 间的所有强制 Continue 物理反馈已经发生，失败是接口闭环不完整。

本次没有合法 terminal、retirement、ACK、exact-prefix certificate 或 reviewed permit。`execute_real_isaac_single_transaction_v1` / full learner transaction 未调用。returns/GAE、backward、Adam.step、ValueNorm.update、rollover、S10、progression、reviewed update 均 0；无 Actor/Critic/VN 更新数值、无 W1。没有将失败 episode 冒充可封口数据。

## 7. 原生退出后的有限修复与离线验证

### 7.1 canonical forced-only 路径

`_cr12_multi_robot_bridge.py` 的 learned 路径现在无论 DVM 是否非空都调用原 `resolve_proposals` / `begin_resolved_proposals`。原 adapter 已有 K=0 行为：不提交 Claim、不改变 P2/Store、保留 forced action，并返回正确 proposal result。没有重写 Authority、数学或 collector 类型检查。

BusinessCameraSink 对 learned forced-only 的显式 resolution 核对全 false winner mask；旧 raw 中合法无 resolution 的 baseline/历史 forced-only 记录仍按旧路径解释。没有关闭独立检查。

将原延后首次领取测试继续推进至 step38：3 个 D12、3 次 reward receipt/collector insert、仍只有2次 Claim/binding、3条有效 DVM probe，第三槽无有效 Actor 决策，numeric/business 无错误。另执行现有 `test_current_profile_and_full_async_episode_seal`，验证修复后完整 synthetic episode、合法 seal、mock permit 边界及 snapshot 机制；它不是一次真实 native reviewed update。

最终 `2 passed, 8 subtests passed in 24.28s`，exit0。只运行这两个直接受影响测试，没有新 App。

### 7.2 初始 idle 的统计投影

原始在线独立归约整体 `verified=false/complete=false`，原因是 metrics sink 未认识 `INITIAL_AUTHORED` interval phase，随后统计报 event outside observed span。其 native/numeric、business、physics、handoff 子结果原本各自 verified=true；不能把整体旧结果改写为 PASS。

局部修复仅在 `SharedEvaluationSink` 把原始 `INITIAL_AUTHORED` 投影为统计 IDLE，和合法初始无任务状态一致。原始 phase/clock/执行状态不变，未改物理保护。增强 CPU 测试验证该 metrics sink 无错误。

对同一原始 raw 单独离线重算，输出到 `G/repro/post_fix_offline_review_02/`：**verified=true、complete=false、errors=[]**；RAW_PREFIX=PASS、INDEPENDENT_SEMANTICS=PREFIX_ONLY、PHYSICAL_STOP=STOP_UNCONFIRMED。这只说明失败前缀可按修订后的统计解释完整归约，不能修复已经失败的第三个 collector 槽。

第一次离线调用误传 supervisor 初始 administrative packet，缺少原 reviewer 所需的包装/PLAY deadline，触发 `Administrative arithmetic differs`；结果保存在 `post_fix_offline_review/`。改为复用原 `expected_closeout_administrative_budget` 从真实 command/entry 提取相同外部绑定，第二次归约通过。未修改 deadline 或放宽校验。原 attempt 顶层文件前后 hash 全部一致。

修复前 bridge、business reviewer、metrics sink、测试源码已存入 `repro/native_source_snapshot/`，四者 SHA256 与本次 frozen direct inputs 精确一致；修复后源码 hash 单列 `post_native_cpu.json`。不能把当前修复源码当作本次 App 已运行版本。

## 8. W0、RNG 与独立 CPU 加载

新 W0 在第一次采样前导出，`source_kind=cr12_runtime`。与上一轮实际 W0 只读比较：两个 Actor 完整 state digest、模型构造参数、145/143/5 schema、初始化 seed、order seed、完整首次 collection 前 torch RNG state **全部精确匹配**。

| 项目 | SHA256 |
|---|---|
| Actor0 state | `a6f9da34fcc76adf8144cab7a3a304facca40176d727a976c8f182e0b7c16f72` |
| Actor1 state | `7b47f17b1bd1e1ad5ae240d72eff4be92b32fcb42c274adebdbf564ef2376d57` |
| sampling RNG state bytes | `b89f90e0d495d57a92bde7c9d5e5aeacdfa75184edbfd37352fc49d8a8e8ae26` |

初始化仍按原模型构造 seed；sampling 从模型初始化后的 generator state 连续消耗，未为比较重新播种或覆盖权重。模型/源码/场景身份在 native preflight 与 W0 manifest 中保存。

App 退出后，新独立 CPU PID **15524** 使用现有 loader：strict keys/shape/dtype/finite/full weights、LayerNorm、eval mode 均通过；**3 条实际 DVM observation** 的 W0 probability 最大误差=0、deterministic action 相同、historical behavior probability 相符。状态为 `W0_ONLY_PASS_W1_NOT_VERIFIED`。W1 不存在，W0/W1 参数及动作变化比较 NOT_RUN，未运行 W1 原生部署。Actor-only 文件不称为完整优化 checkpoint。

## 9. 资源关闭与事实分层

supervisor=`BOUNDED_ATTEMPT_CLOSED`，entry=`M2N4_INTEGRATED_DEMO_PREFIX_ONLY`；process_exit_pass=true、resource_closeout_pass=true、forced_termination_any=false、remaining_owned_pids=[]、remaining_app_slots=0。正式归约时 frozen_inputs_unchanged=true。

同时保留：`simulation_stop_status=FAIL`、`physical_stop=STOP_UNCONFIRMED`、supervisor `app_close_returned=NOT_OBSERVED`、`post_close_clock_evidence=UNKNOWN`；runtime 的 app_close_returned 字段仍 UNKNOWN，stopped_event_observed=false。自然进程退出不等于已证实物理停止或观测到 App.close 返回。

结束检查无本轮 CR12 entry/supervisor 残留进程；未 force kill、未启动第二 App。原近邻4/4、旧固定L3或 Phase B 历史证据不能填补本轮未知项。

## 10. 文件改动、命令与证据

本轮代码文件：

| 文件 | 改动 |
|---|---|
| `S/_cr12_task_station_planar_contract.py` | 默认 fresh 保持；显式当前共享首次 route 入口复用数值检查 |
| `S/_cr12_multi_robot_runtime.py` | 合法延后首次 route 分派及真实版本/clock 记录 |
| `S/_cr12_multi_robot_numeric_review.py` | 相邻 receipt 保存、新版 admission 独立重算 |
| `Q/test_cr12_delayed_first_route.py` | 新 fresh/nearest 正例及延后准入负例 helper |
| `Q/test_cr12_shared_learning.py` | 保留原失败用例，增强 actual/budget/Claim/collector/forced-only 检查 |
| `S/_cr12_shared_learning_profile.py`、`prepare_cr12_shared_learning.py` | 注册新测试、限定恢复准备测试组合和源码绑定 |
| `S/_cr12_multi_robot_bridge.py` | 原生退出后修复 learned K=0 proposal result 路径 |
| `S/_cr12_multi_robot_business_review.py` | 原生退出后支持核对 learned forced-only resolution |
| `S/_cr12_shared_evaluation_stream.py` | 原生退出后补充合法初始 idle 的统计投影 |

未修改控制器数学、目标、Camera、场景、installed HARL、论文、`.gitignore`；未执行 Git add/commit/push/reset/checkout/clean。所有旧报告保留；导航只前置当前结果。

实际关键命令（cwd 均为仓库根；记录不构成再次启动授权）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run -p 'C:/isaacenvs/isaac45_harl' python -c "import sys; print(sys.executable)"

# 初次 CPU 准备；上述测试导入冲突在此被保留，未创建 App
& 'C:/isaacenvs/isaac45_harl/python.exe' -u -B -X utf8 scripts/environments/prepare_cr12_shared_learning.py 'logs/scan_assignment/20261115_cr12_fixed5s_handoff_delayed_first_route_happo_01' --recovery

# 正式 supervisor preparation；prepared=true，process_created=false
& 'C:/isaacenvs/isaac45_harl/python.exe' -u -B -X utf8 scripts/environments/supervise_cr12_shared_speed_margin.py --shared-learning --scenario staggered-multidirection-demo --run-group 'E:/Project/IsaacLab_HARL/logs/scan_assignment/20261115_cr12_fixed5s_handoff_delayed_first_route_happo_01' --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5.0 --attempt 1 --prepare --preflight-input 'E:/Project/IsaacLab_HARL/logs/scan_assignment/20261115_cr12_fixed5s_handoff_delayed_first_route_happo_01/repro/preflight_input.json'

# 唯一原生启动；stdout/stderr 保存至 G/repro/native_supervisor_console.txt
& 'C:/isaacenvs/isaac45_harl/python.exe' -u -B -X utf8 scripts/environments/supervise_cr12_shared_speed_margin.py --shared-learning --scenario staggered-multidirection-demo --run-group 'E:/Project/IsaacLab_HARL/logs/scan_assignment/20261115_cr12_fixed5s_handoff_delayed_first_route_happo_01' --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5.0 --attempt 1

& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 scripts/environments/_cr12_shared_actor_snapshot.py 'logs/scan_assignment/20261115_cr12_fixed5s_handoff_delayed_first_route_happo_01/attempt_01/shared_learning' --snapshot W0

& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 -m pytest -q source/isaaclab_tasks/test/test_cr12_shared_learning.py::SharedLearningTests::test_no_claim_then_legal_first_claim source/isaaclab_tasks/test/test_cr12_shared_learning.py::SharedLearningTests::test_current_profile_and_full_async_episode_seal

& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 logs/scan_assignment/20261115_cr12_fixed5s_handoff_delayed_first_route_happo_01/repro/review_preserved_native_prefix.py
```

成功的 CPU preparation 使用 stdin Python 在同一准备组内调用 `prepare(G,recovery=True)`；先将初次 `cpu_observation.json/.txt` 重命名为 `cpu_preparation_import_failure.json/.txt` 保留，再写新结果，没有覆盖历史 CPU 失败。调用只涉及 CPU，不是另一个 native attempt。private user config 在启动前复制到 `repro/private_config_before_app.json`。

该次实际 stdin 命令为：

```powershell
@'
from pathlib import Path
import sys
G=Path('logs/scan_assignment/20261115_cr12_fixed5s_handoff_delayed_first_route_happo_01').resolve()
for ext in ('json','txt'):
 (G/('repro/cpu_observation.'+ext)).rename(G/('repro/cpu_preparation_import_failure.'+ext))
sys.path.insert(0,str(Path('scripts/environments').resolve()))
from prepare_cr12_shared_learning import prepare
prepare(G,recovery=True)
'@ | & 'C:/isaacenvs/isaac45_harl/python.exe' -u -B -X utf8 -
```

| 本机证据 | 支持范围 |
|---|---|
| `G/repro/starting_state.json`、`prior_failing_test_snapshot.py` | 初始 dirty 身份、历史文件和原失败测试版本 |
| `G/repro/cpu_observation.json/.txt`、`cpu_preparation_import_failure.json/.txt` | 最终4项 CPU 与先前导入失败分别保留 |
| `G/attempt_01/preflight.json`、`command.json` | 原生准确输入、模型/资产/源码 identity、完整 argv |
| `G/attempt_01/probe_trace.jsonl`、`probe_result.json` | 原始 source/admission/route/D12/首错；不复制大型 raw 到 AgentRead |
| `G/repro/native_summary.json` | 从真实 raw/结果提取的动作、当前 baseline、residual budget、执行与关闭摘要 |
| `G/attempt_01/shared_learning/committed_slots.jsonl`、`learning_result.json` | 两个已提交槽及真实学习计数；不表示三个槽 |
| `G/repro/W0_comparison.json`、`attempt_01/shared_learning/independent_cpu_W0_reload_result.json` | 两次实际 W0/RNG 对照、独立 CPU 严格加载 |
| `G/attempt_01/m2_independent_review.json`、`supervisor_result.json`、`attempt_end.json` | 原始失败归约、关闭状态和耗尽预算，不回写 |
| `G/repro/native_source_snapshot/`、`native_source_snapshot_hashes.json`、`post_native_cpu.json/.txt` | native 与退出后修复版本分离，最终2项 CPU 证据 |
| `G/repro/post_fix_offline_review_02/review.json` | 仅修复后的离线解释；失败前缀 verified=true/complete=false |
| `G/repro/final_checks.json` | 语法/diff、历史正文、导航、source hash 与进程检查 |

这些 logs/模型/运行材料依原规则仅本机保存，不暗示随 Git 同步。代码和可复用测试仍在正常源码目录，不依赖本次 repro 脚本运行生产路径。

最终检查：本轮10个修改/新增 Python 文件 AST 通过，测试后源码 hash 未变；`git diff --check` 通过；4个新报告/导航链接有效；两份前置主报告、AGENTS、原 `.gitignore` 和导航旧正文 hash 全部保持；暂存区为空、无相关残留进程、W1不存在。

## 11. 交付状态与下一步

R1/R2 的目标在受测范围内成立：原初始化合同保留，合法延后首次 route 得到新的当前 baseline，source/plan/residual 和原执行保护未绕开。原生也实际通过这段路径，但只验证到两个首次 route 的短前缀，尚无 arm/Camera/完整任务闭环。

新的 forced-only collector 缺陷已局部修复并通过 CPU；尚缺其 fresh 原生复验、完整 on-policy 数据、合法 exact-prefix、唯一真实 reviewed update 和 W1。**不建议现在进入 C**，也不声称 W1 优于 nearest 或学习收敛。当前单 App 预算已耗尽，按授权收口，等待 GPT 独立审查与用户决定后续工作。
