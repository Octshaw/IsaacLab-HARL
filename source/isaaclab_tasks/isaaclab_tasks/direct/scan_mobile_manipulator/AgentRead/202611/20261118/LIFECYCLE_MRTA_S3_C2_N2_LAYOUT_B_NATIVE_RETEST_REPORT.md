# S3-C2-N2：Layout-B Native 执行复验

日期：2026-11-18。用户授权附件：`11bad16f-d0cd-4fd7-b770-a6eddc28b94a`。本轮实际 **Native App 1/1**，没有自动重试、C3、优化更新或 Git 写操作。

## 1. 结论与停止点

**S3_C2_N2_APP_CONSTRUCTOR_NATIVE_PASS / THREE_ROBOT_NATIVE_INITIALIZED / THREE_CAMERA_NATIVE_INITIALIZED / NATIVE_EXECUTION_PREFIX_BLOCKED / AWAITING_GPT_REVIEW。**

App 正常构造，D3D12 默认窗口初始化成功，进入真实 Layout-B Stage、三套 Articulation/Carrier/Controller 和三套 Camera/Render Product 初始化。未训练 bounded actor 实际提出 `[0,1,2]`，原 Resolver/Authority 建立三条对应 binding；每台提交一次 Carrier target。

随后在第三个 Physics step、首个业务测量 interval 的 r2 源检查处停止。直接错误为 `M2 diagnostic robot/phase missing`：既有加速度诊断仍限定 `robot_id in (0,1)`，拒绝合法的第三机器人 `robot_id=2, phase=MOVE`。这是 M3 适配遗漏，不是本次 D3D12 故障，也没有证据说明 r2 实际超速、加速度超限或任务不可行。

退出后的独立审阅器另有适配遗漏：`bounded_probe` 被送入仅接受 nearest/seeded_random 的 ProposalProvider，产生 `SUPERVISOR_REVIEW_ERROR`。保留该原始结论与 exit 1，不将专项初始化证据改写为整体成功。

| 必须分别报告的能力 | 本次证据 |
|---|---|
| APP_CONSTRUCTOR_NATIVE_PASS | PASS：constructor_return、app_ready、1440×900 native getter、D3D12 日志 |
| THREE_ROBOT_NATIVE_INITIALIZED | PASS：三个独立 native articulation/carrier view、三个独立 Controller、共同 Physics source |
| THREE_CAMERA_NATIVE_INITIALIZED | PASS：三套真实 Camera 初始化为 ready_off，独立 Render Product 和 owner/binding |
| M3N50_NATIVE_D12_PREFIX_PASS | NOT_ESTABLISHED：完整 D12=0 |
| BOUNDED_NATIVE_HISTORY_PASS | NOT_ESTABLISHED：Collector committed_slots=0 |
| NATIVE_CAMERA_CAPTURE_PASS | NOT_ESTABLISHED：graphics_queries=0，没有完成采集或 fresh RGBA 证据 |
| NATIVE_TASK_COMPLETE_PASS | NOT_ESTABLISHED：completion_count=0、receipt_count=0 |

本次初始化 PASS 是对原始记录的限定事实核对，不替代尚未完成的独立全事件审阅。App 额度已用尽；本轮不实施修复后复跑，等待 GPT/用户审阅。

## 2. 起点、源码身份与修改范围

起点 `main`，HEAD `c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，index 空，**35 tracked dirty / 34 untracked**。均为既存工作；本轮记录逐文件字节 hash，保留用户已有报告副本和所有 R1–R3-C、C1、C2、D1 文件。

本轮生产源码、配置、测试、资产、安装包修改 **0**。只新增本报告、两份导航前置摘要及当前 ignored Run Group 的准备/核对脚本与正常运行产物。没有新增门控、阈值、Windows hook、App 包装器或 UI/Renderer 配置修复。

准备时核对上一轮冻结记录中的 **364 个唯一文件身份**（源码/直接配置、资产、安装源码及模型源码），差异为0；已有 CPU report 的 source map 也全部匹配。25项 CPU 结果按原字节复用，清楚标记为历史结果，**本轮未重跑25项或历史大矩阵**。原 USD CPU 组合结果仍是历史证据，§4另列本次真实 Stage 读回。

| 输入 | 本次身份 |
|---|---|
| Selection / Scenario | `layout-b-m3n50-probe` / `cr12_layout_b_m3n50_probe_v1` |
| 场景配置 SHA256 | `df98551e855e1a364db077c1a8ef18aff6bfbb50adb80a41c94304eda33310f5` |
| 原 CSV SHA256 | `f18ee898395e872037e93ff80659e6d480dc89b92460aee8da42bcbb7e2351eb` |
| Taskset SHA256 | `5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e` |
| OBJ SHA256 | `9e779f2cfddbb2e9a60691217d2abb7bb780ecb2f5661c666397c55bf6119dc7` |
| 执行合同 SHA256 | `1a89412bc7be1e7adf9b0018d01306d269ca830001e9e4fe22f6806ad0d06cac` |

原候选字符串含 `m2n4`，是继承的控制 profile 身份；本次实际场景身份、槽位和 taskset 明确为 M3/N50，不能仅凭旧字符串判断规模。原始结果中的旧分类名保留。

## 3. 单次命令、启动继承与窗口观察

工作目录 `E:\Project\IsaacLab_HARL`；解释器已实查为 `C:\isaacenvs\isaac45_harl\python.exe`。本报告以下 `G/` 为仓库根相对路径：

`logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_n2_layout_b/`

正式输出只有 `G/attempt_01/`。没有覆盖原 `20261118_cr12_fixed5s_handoff_s3_c2_layout_b/attempt_01`。

实际命令，顺序执行；**记录供审阅，App 命令已消费额度，不得直接重跑**：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_n2_layout_b/repro/prepare_n2.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/supervise_cr12_shared_speed_margin.py --scenario layout-b-m3n50-probe --run-group logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_n2_layout_b --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5 --attempt 1 --prepare --preflight-input logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_n2_layout_b/repro/preflight_input.json
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/supervise_cr12_shared_speed_margin.py --scenario layout-b-m3n50-probe --run-group logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_n2_layout_b --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5 --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_n2_layout_b/repro/inspect_n2.py
```

准备脚本首次在解析 Git 的中文文件名时失败，发生于任何冻结文件/进程创建之前；改为 NUL 分隔 porcelain 读取后成功。该修改只在本轮一次性准备脚本中，App次数仍为0。最终 supervisor prepare 返回 `prepared=true, process_created=false`。正式 App 命令最终 exit1，离线提取/纯谓词复现 exit0。

沿用 C1/C2 同一 Isaac Sim 4.5 / AppLauncher→SimulationApp、非 Headless、Camera enabled、D3D12 `--/app/vulkan=false`、窗口1440×900、Renderer1280×720、DPI1.0、x/y64、maximized=false 和独立私有配置机制。没有独立 startup-only App。

pre-App 私有配置 SHA256 与 C1/C2 相同：`8bfc571cb3a4501897f2b2bf9f4a40e53862d5eadca77326c91bd32013f70468`。原全局 User Config SHA256 仍为 `9b3b72015f7e8ca7a74ad179a81329bc3f00966862dd0ce8f831831a12dea625`；未改写它。各 run 使用自己的私有文件，运行后 Kit 保存不当作启动前内容。

| 本次实际启动证据 | 观测 |
|---|---|
| Kit `kit_20261118_181818.log:3336` | 1,056ms：appwindow 创建1440×900 |
| 同日志:3499、4018 | Graphics API=D3D12；2,069ms挂接默认窗口 Isaac Sim 4.5.0 |
| Startup diagnostics | constructor_return、app_ready；返回后 settings1440×900、renderer1280×720、vulkan=false |
| 原 native appwindow getter | native_size=[1440,900]、native_maximized=false；非创建时快照 |
| Win32 sample36 | 隐藏 HWND `0x190562`，client120×0、outer136×39 |
| sample41→50 | 另一 HWND `0x1e0890`，client1440×900、outer1456×939，从隐藏变可见 |
| Session/DPI | 目标PID11336，Session1；上述窗口DPI96、iconic=false |
| 启动时间 | process_started2.984s、constructor_begin3.750s、app_ready15.734s；相对Supervisor起点 |

本次仍出现隐藏120×0，但未触发任何新门控，且默认应用窗口成功初始化。这再次说明单独出现120×0不足以判失败。未观察到原 createSwapchain failed/access violation。**只证明本次构造成功，不证明旧故障根因已修复或排除间歇性问题。**

复用既有只读观察器，未新增 Title/Class 采集；精确默认 HWND→swapchain 关联、创建瞬间有效 settings、远程线程即时DPI和完整继承环境仍 UNKNOWN。Win32 rect 不是 Renderer 像素证明。没有为补齐这些可选字段新增实验。

## 4. 本次 Stage、三机和 Camera

Stage ID=9223006，`anon:00000246BB0D62A0:World1.usd`，Physics Scene=`/World/physicsScene`，play generation=1。原 `scene_admission` 为 PASS；`m2_preplay_composed` seq11 从本次 Stage 读取24 rigid bodies、21 joints、35 colliders、3 articulations、1 physics scene。

工件 `/World/Workpieces/AircraftSkinWithFrame/Mesh` 已在本次 App Stage 创建并读回 points/CollisionAPI。26959顶点、60664面，static triangle mesh、collision_enabled=true。world bounds 为 `[-1.8000000715255737,-0.8429999947547913,0]` 至 `[1.8000000715255737,0.8429999947547913,2.36496639251709]`，与float64源的最大差8.392709e-8m。这里是本次运行内 USD 几何读回，**不是 PhysX 接触正确性/全部路径无碰撞验证**。

`multi_robot_native_initialized` seq130 和各 slot adapter summary 给出真实 getter 身份；所有 articulation 均count1、7links/6DOF、valid，三个机器人共享simulation view `0x246df5491b0`，子视图独立：

| Robot | Articulation Prim / view ID | Carrier view ID | Controller object ID |
|---|---|---|---|
| r0 | `/World/CR12_0/agv` / `0x246df4bc100` | `0x246df549180` | `0x246df285bd0` |
| r1 | `/World/CR12_1/agv` / `0x246df5490f0` | `0x246df54bc10` | `0x246df151780` |
| r2 | `/World/CR12_2/agv` / `0x246df54bc70` | `0x246df517790` | `0x246df153ca0` |

Carrier Prim 分别为 `/World/CR12_rCarrier`。Controller 初始化不等于机械臂定位成功；此次 arm transactions=0，尚未到 arm positioning。三台各有一次 `carrier.set_kinematic_targets` 返回，route_submitted=1、route_completed=0。没有重新布局、移动任务或改变速度。

Camera seq289–291 分别完成 `ready_off` 初始化，seq292 isolation.pass=true：

- Camera Prim：`/World/CR12_0/link_6/SingleViewCamera`、`/World/CR12_1/link_6/SingleViewCamera`、`/World/CR12_2/link_6/SingleViewCamera`。
- Render Product：`/Render/OmniverseKit/HydraTextures/CR12_R0_Capture`、`CR12_R1_Capture`、`CR12_R2_Capture`；camera/product/annotator/observer对象均独立。这些对象ID是进程内Python身份，不冒充持久native handle。
- seq301/304/307 的 Camera binding 分别为 r0t0/r1t1/r2t2，run/episode/claim_token/goal_id/capture_id/attempt_id有各自对应关系。仅绑定请求，不是完成采集。

复用原 Camera Mount、光学表示和原成像→Scanner/EE转换；本轮源码/config身份核对无变。Camera安装在本次Stage真实建立，尚无到达目标后的Camera外参/成像读回或capture成功证据。初始化时 updates_enabled=false、product_event_count=0，三槽graphics_queries=0；不得称 fresh RGBA 或 Camera Capture PASS。

## 5. Domain、动作与未完成的 D12

实际Domain E1/M3/N50，50个有序goal hash和50行viewpoint输入；实际任务0…49，legal action宽51且末列NO_CLAIM保持合法。容量10/300，capacity NO_CLAIM300映射actual50；本次未选NO_CLAIM，因此没有Native NO_CLAIM执行结果可报告。

首决策来自 Physics step1，fresh untrained deterministic bounded actors、seed20261114。capacity raw前三槽为0/1/2，其余七个padding槽为-1且DVM=false；actual raw=`[[0,1,2]]`、actual DVM全true、forced_action_ids全-1。Resolver三个NEW_CLAIM_SELECTED、winner_mask全true，effective=`[[0,1,2]]`。Authority store_version=2，三个binding的claim_token=0、episode_generation=0、source_store_version=1、committed_store_version=2。没有强制Claim，也不是学习性能证据。

原49 SUPPORTED_CANDIDATE / 101 UNDETERMINED / 0 EVIDENCED_INFEASIBLE保留。实际请求仅三条PROBE_ONLY授权。旧字段名feasible_mask中的二值此时表示Probe请求范围，不成为正式Static Feasibility，也不能把其他147Pair或101未知Pair记为失败。

| 运行计数 | 本次值与意义 |
|---|---|
| Physics | started=completed=3，pending=0；initialization2 + measurement1 |
| 业务原点 | step2 / 0.01666666753590107s，seq477 |
| 首个业务候选interval | step2→3，三个Native源样本已复制；在r2检查处被拒绝，未交给Bridge累计 |
| Bridge business_intervals | 0；不能把已执行的measurement1当成被接受的业务interval |
| 完整D12 / finalize | 0 / 0 |
| Claim / Binding | claim_batches1、bind_count3 |
| Reward / Collector | reward_receipts0、committed_slots0；无同D12 exactly-once成功证据 |
| Critic / Actor history | 无完整transition提交；三条真实DVM proposal尚未成为已提交训练样本 |
| Complete / Release / Receipt / ACK | 无完成/释放事件，receipt0、terminal_ack0、logical_rebuild0 |
| H24 / Pre-reset | 未到Horizon；administrative_horizon=null、last_outcome=null，无TIME_LIMIT/terminal sidecar/ACK |
| 学习 | update_count0；无Optimizer、ValueNorm训练更新、新checkpoint或C3 driver |

## 6. 两个已定位缺口及最小后续方向

### 6.1 Runtime首错：诊断身份仍硬编码M2

原始 seq636 failure：`OBSERVATION_CONTRACT_NOT_ESTABLISHED / sequential_legacy_callback / ValueError`。精确slot为r2，phase=ROUTE，source_check_phase=MOVE，当前源seq615、上一个源seq434；二者physics step为3和2。不是源身份缺失。

调用链为 `_cr12_multi_robot_runtime._source_checks` → `TranslationGuardWriter.check_next` → 原 acceleration diagnostic → `_cr12_acceleration_diagnostic_contract.phase_for_row`。该函数第82–83行检查 `phase_context.get('robot_id') in (0,1)`。本次phase=MOVE有效、row=1有效，r2被旧ID范围拒绝。r0/r1诊断seq616/626先正常记录，未有加速度超限事件。

本轮 `inspect_n2.py` 只调用纯CPU `phase_for_row(1, current_profile, phase_context={robot_id:r, execution_phase:'MOVE'})`：r0/r1返回MOVE，r2精确重现同ValueError。没有重放物理或修改生产函数。

后续最小修订方向是让诊断身份/行域显式接收当前scene的实际M与业务合同，检查调用者和相应消费者，保留真实clock/source及数值检查。不能只为r2删掉身份校验，不能把全部诊断异常吞掉。当前25项CPU虽覆盖资源与Bridge，未覆盖该真实Runtime首移动interval调用路径，需要补一个定向回归；本轮未实施。

### 6.2 Offline review：不识别bounded_probe且仍有M2结构

原 `review_error.json` 栈为 completion_checks → raw_checks → review_attempt_raw → BusinessCameraSink → ProposalProvider。`_cr12_multi_robot_business_review.py:75` 仅把happo/frozen_W1排除出旧provider构造，bounded_probe落入 `_cr12_shared_evaluation_provider.py:48` 的拒绝。该review类紧邻代码仍固定两机器人/四任务结构。

后续应适配实际M/N、bounded raw/actual codec与Probe语义的独立审阅，而非把method改名nearest或仅跳过provider报错。审阅错误发生在物理尝试结束后，不能倒推为App或Physics崩溃。不会在本轮修改旧review、重跑其结果或把新提取器当作同等强度验收。

## 7. 关闭事实与原始退出码

正式运行18:18:14.606至18:19:05.236（Asia/Shanghai），owned elapsed50.625s。目标PID11336，目标exit0，Conda exit0；Supervisor exit1。全部所属进程自然退出、remaining_owned_pids=[]、forced_termination_any=false、timed_out=false。

Timeline stop在monotonic14288.718返回；失败分支按原合同不增加recovery update。main cleanup于14288.734检查时尚未收到源STOPPED，qualification.eligible=false。Camera release未执行，source_exit_cleanup.status=NOT_EXECUTED。随后app_close_call_begin14288.765；**更晚14289.796才记录STOPPED_observed**，raw seq649记录source_STOPPED_cleanup。

因此保留两个时间层次：顶层 `simulation_stopped_event_observed=true` / `source_cleanup=OBSERVED`，以及较早Runtime snapshot `stopped_event_observed=false`、`STOPPED_observation=NOT_OBSERVED_NO_FAILURE_RECOVERY_UPDATE`。后到的STOPPED不意味着先前未执行的Camera release和main source exit cleanup自动补做。`app_close_returned=NOT_OBSERVED`，`physical_stop=STOP_UNCONFIRMED`。

原Supervisor：`SUPERVISOR_REVIEW_ERROR`、review_status=ERROR、resource_closeout_status=`UNREVIEWED_KNOWN_EXIT_FACTS_PRESERVED`、completion_checks.offline_review_completed=false。其结果没有完整resource_closeout_pass证书，不能用进程自然退出补写PASS。entry classification=`M2N4_INTEGRATED_DEMO_PREFIX_ONLY`，原样保留。

## 8. 剩余工作、约束与交付保护

与上次C2不同，本次已越过App构造、Stage/三机/Camera初始化并执行首批真实绑定与Carrier写入。旧UI故障本次未复现；当前阻断应按诊断ID与离线review适配遗漏处理。没有证据支持改驱动、UI、DPI、Renderer、Camera、任务坐标、IK或运动速度。

C2仍需要补充实施：上述诊断与审阅器适配、实际完整D12/Reward/Bounded History/Horizon验证、失败路径资源清理证据。后续Native必须另行授权。Camera采集与任务完成仍未验证，不因本轮短H要求其全部完成；正式Pair来源、物理执行覆盖和训练接口亦不能用三条Probe替代。

进入C3前，先取得可独立审阅的C2业务前缀和末槽数据；固定K、多Episode/reset、bounded bootstrap/returns/update及checkpoint连续接线仍属后续任务。本轮不声明 ALL_50_TASKS_COMPLETE、ALL_150_PAIRS_FEASIBLE、FORMAL_STATIC_FEASIBILITY_VALIDATED、BOUNDED_HAPPO_NATIVE_UPDATE_PASS、FIXED_K_MULTI_EPISODE_READY、HETEROGENEOUS_CAPABILITY_VALIDATED 或 FORMAL_TRAINING_READY。

没有新增执行门控、NO_CLAIM上限、强制Claim/Release/回零、IK/Camera阈值、Reward惩罚、Task失败条件或Physical Stop成功判据。没有删除现有检查。到一次App边界停止，**AWAITING_GPT_REVIEW**。

收口核对见 `G/repro/final_check.json`：HEAD/index和既存生产文件保持；导航只前置当前摘要，历史后缀字节保留；当前raw与D1登记的历史证据hash核对；本报告链接/空白检查。旧失败目录、原始Result/Trace/Kit日志没有修改。

## 9. 辅助证据

| 结论/检查 | 文件位置 | 关键字段或定位及限制 |
|---|---|---|
| 起点/输入身份 | `G/repro/baseline.json`、`identity_check.json` | 35/34、空index，364身份一致；25测试为历史复用 |
| 唯一授权与命令 | `G/invocation.json`、`G/repro/preflight_input.json`、`G/attempt_01/command.json` | N2附件、max1、原owned入口；不是额外App |
| 启动及窗口 | `G/attempt_01/startup_diagnostics.jsonl`、`startup_windows.jsonl`、`kit_20261118_181818.log` | constructor_return/app_ready、1440×900、D3D12；创建瞬间因果仍未知 |
| Stage/三机/Camera/首错 | `G/attempt_01/probe_trace.jsonl`、`result.json` | seq11/130/289–292/310/477/636；真实单次记录 |
| Resource/退出 | `G/attempt_01/entry_trace.jsonl`、`supervisor_result.json`、`review_error.json` | late STOPPED、Camera release未执行、review error、exit0/1分别保留 |
| 最小离线核对 | `G/repro/inspect_n2.py`、`n2_evidence.json` | 唯一原始文件hash、限定初始化核对、三ID纯CPU谓词；非独立全事件review替代品 |
| 直接首错源码 | [acceleration diagnostic](../../../../../../../../scripts/environments/_cr12_acceleration_diagnostic_contract.py)、[Runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) | phase_for_row与_source_checks；本轮未改 |
| 审阅器缺口 | [BusinessCameraSink](../../../../../../../../scripts/environments/_cr12_multi_robot_business_review.py) | bounded_probe分派与固定M2结构；本轮未改 |
| 前置历史 | [C2集成](LIFECYCLE_MRTA_S3_C2_LAYOUT_B_NATIVE_INTEGRATION_REPORT.md)、[D1诊断](LIFECYCLE_MRTA_S3_C2_D3D12_APP_CONSTRUCTOR_DIAGNOSIS_REPORT.md)、[C1末槽](../20261116/LIFECYCLE_MRTA_S3_C1_NATIVE_HORIZON_LAST_SLOT_IMPLEMENTATION_REPORT.md) | 保留形成时结论，不能用本次成功启动改写旧失败 |

`G/` 属既有ignored本机证据，fresh checkout不自动包含。未生成视频、重复大型日志库存或提交这些运行产物。
