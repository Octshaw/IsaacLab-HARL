# CR12 nearest GUI 再次启动失败：两次调用分离诊断

2026-11-11，检查至北京时间 22:29。**第二次直接异常已保存：私有配置与启动前冻结快照不一致，在创建 Isaac 子进程之前被拒绝；不是首先报“attempt 已使用”。** 第一次已退出并完成结果归约，但没有完成四任务。仅检查现有小记录、配置、源码及当前进程；未执行启动入口、prepare、reconcile、测试或全流复核，未读取 probe_trace.jsonl，未修改运行记录。

本地仍为 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，原有未提交文档保留，无 Git 写操作。下文 `G=logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui/`，`A=G/attempt_01/`，`R=G/repro/`，均相对仓库根。原[启动准备说明](CR12_SHARED_GUI_LAUNCH_PREPARATION.md)保留当时状态，不能再将其中命令视为可重复使用的启动器。

## 1. 第一次实际运行及关闭

| 记录 | 实际内容及边界 |
|---|---|
| `R/app_ledger.jsonl` | 同一 attempt_index=1/preflight SHA 的三行：21:52:45.652 reserved，21:52:45.670 process_created，22:06:56.007 completed。只有这一轮物理进程登记。completed 表示监督处理结束，不表示四任务成功。 |
| `A/command.json`、`A/attempt_end.json` | 21:52:45.490 开始，22:06:49.685 owned 结束，844.203 秒。Conda PID12228、target PID26436；held 身份 creation_filetime 分别 134388787656568005 / 134388787676346405，均 actual_exit_code=0。不能把子进程 exit0 当业务通过。 |
| `A/result.json` | `classification=M2N4_SHARED_SPEED_MARGIN_PREFIX_ONLY`；`runtime.physics.total_completed=1716`，142 个完成业务块；`runtime.multi_robot.business.counts` 中 completion/receipt/Camera retire/adapter retire 各1、terminal ACK=0、finished=false。存在 r1/t2 的一份 RGBA 文件；失败时 r0 在 t1 ROUTE，r1 已转到 t3 ROUTE。以上是运行摘要记录，未重放原始流独立确认。 |
| `A/result.json:runtime.first_failure` | `OBSERVATION_CONTRACT_NOT_ESTABLISHED`，`where=sequential_legacy_callback`，`type=ReferenceFailure`，原文 **`Native operation left its legacy entry physics identity`**；clock 为1716步、约14.300000746秒。`console.log:10343` 的停止标记为 `source_kind=FIRST_FAILURE_SOURCE`。 |
| `A/supervisor_result.json` | `advance_allowed=false, passed=false, supervisor_exit_code=1`；`resource_closeout_pass=true, all_owned_processes_exited=true, remaining_owned_pids=[]`，`timed_out=false, budget_stop_reason=null, supervisor_errors=[]`。归约约6.25秒；`remaining_app_slots=0`。 |
| `A/m2_independent_review.json`、`A/review_result.json` | `verified=false, complete=false`；保存 `KeyboardInterrupt`（last_decoded_sequence=1434），以及读取前缀末尾的 owner/handoff 不闭合错误。不能把这个中断直接归因于用户按键，也不能据此声称完整 raw 已被复核；本轮不补跑。 |

首次已确认是有限前缀运行及关闭，不是四任务成功，也不能笼统改写为人工关窗。首次 guard 的源码是 `scripts/environments/_cr12_sequential_legacy_runtime.py:159–168`：时钟与 owner 时钟不同，或身份匹配失败，都会给同一消息。本次没有进一步判定是哪一个条件或哪种交互导致；不把 Camera Light、视角操作或机器人外观与它强行关联。

## 2. 第二次异常及真实调用顺序

`A/review_error.json` 保存完整 traceback，关键原文：

```text
type: ValueError
phase: BEFORE_ATTEMPT_END
message: Source or private config changed before App
supervise_cr12_carrier_poisson_reference.py:2883  supervise -> _supervise
supervise_cr12_carrier_poisson_reference.py:2890  frozen = check_frozen(index)
supervise_cr12_carrier_poisson_reference.py:2327  raise ValueError(...)
official_supervisor_exit_code: 1
```

该记录及 `supervisor_incomplete.json` 的文件时间约22:09:27，晚于首次 completed；文件本身没有第二次 invocation ID、PID或内嵌时间，故这里时间只作辅助。它的 **入口首个 check_frozen traceback**、第一次完整结束记录和用户“再次调用”回执共同区分这次预启动拒绝，不能把首次 result 的 runtime failure 充当第二次原因。

源码顺序明确：入口参数/环境检查 → `supervise` 创建本调用的内存 persistence → `_supervise:2890` → `check_frozen:2320` 中 `_validate_common` → 源/私有配置 snapshot 比较 → `admit_case:2328` → 后续 reservation/`Popen:3029`。异常位于 snapshot 比较，早于桌面检查、reservation 和子进程创建。第二次有单独错误文件，但没有第二组进程记录或 ledger 行，**没有启动新的 Isaac App**。

`supervisor_incomplete.json` 的 `No trustworthy physical attempt-end checkpoint` 来自 `_cr12_supervision_persistence.py:79` 的“本次 persistence.result 为空”分支；同时它写着 `physical_attempt_end_recorded=true`。它不能证明第一次还在收口或已丢失结果。首次 preflight 与 supervisor_result 当前 SHA 均仍等于 completed ledger 中保存的值。

## 3. 哪个配置改变了

只调用了源码确认无写入副作用的 `_cr12_private_user_config.snapshot/semantic_diff`，没有调用监督器 check_frozen 或任何运行分支。

- 全局源配置 `C:\isaacenvs\isaac45_harl\Lib\site-packages\omni\data\Kit\Isaac-Sim\4.5\user.config.json` 的完整 snapshot **仍等于** `preflight.private_config.source_before`。
- **本次私有配置** `A/private_config/user.config.json` 不等于 `private_pre_app`：冻结时84107字节、SHA `8bfc571cb3a4501897f2b2bf9f4a40e53862d5eadca77326c91bd32013f70468`；当前114704字节、SHA `2c3d59b641bfbe30cd3f5cd25a66199253d42c2ed294c51bcb1d80cb33219ce4`，mtime为22:06:48.832，处于第一次关闭阶段。窗口1440×900/maximized=false保持不变。
- 根据仍未变的源配置与原三字段准备逻辑，在内存比较原准备语义与当前私有 JSON：9项 console sources 增项，以及 `/persistent/simulation/minFrameRate:60→120`。没有写回或生成替代配置。该变化符合运行期间 Kit 持久化配置的现象，但本轮没有定位每项写入者，不断言是 Camera Light 或用户修改造成。
- 第二次 traceback 已经过 `_validate_common` 后才触发上述检查；没有源码绑定失败先发生的证据。这不需要全仓重 hash 来论证。

另外，**重复 attempt 的确也不合法，但这是后续检查，不是本次实际首错**：`admit_case:1926` 要求新 index 及前序收口；当前已完成的 index1 不能再用。共享入口 `_cr12_shared_speed_margin_supervision.py:127–130` 还限定单 group 唯一 attempt。改成 attempt2或只恢复配置都不是合法再运行办法。

## 4. 当前进程、最小后续处理

22:29:05只读 Win32_Process 查询未发现 Python/Kit/Isaac/Conda，亦无本 run-group 的其他相关进程。结合 held exit 事实及22:06:56 completed ledger，首次仿真和结果归约均已结束；没有需要本轮终止的进程。

再次观看所需最小操作是：**用户另行授权准备一个唯一新 run-group，在新目录按现有逻辑生成当前绑定 preflight及新的私有配置，保留本 G 全部原件，再由用户启动。** 此启动阻断不需要修改业务代码，不需重装环境、清账本、改哈希或绕开监督器；本轮不生成新输入。新一次能否完成四任务仍未知，首次 runtime 身份异常是另一个待定问题，不以新阈值或额外准入阶段掩盖。

发现的诊断表述问题仅是 persistence 在预启动拒绝时输出泛化 `INCOMPLETE`，容易被误读为旧运行未结束。若以后修诊断，最小建议是区分“本次尚未创建进程”与“旧 attempt 已有结果”，添加调用身份并保持旧记录；不改执行许可和控制逻辑。这不是再次观看必须先完成的工程，本轮不实施。

仅新增本说明及必要导航，原报告、账本、私有配置及历史成功证据均保持。机器人外观问题单独保留；未启动 App、未补复核、未创建新 attempt，任务到此停止。
