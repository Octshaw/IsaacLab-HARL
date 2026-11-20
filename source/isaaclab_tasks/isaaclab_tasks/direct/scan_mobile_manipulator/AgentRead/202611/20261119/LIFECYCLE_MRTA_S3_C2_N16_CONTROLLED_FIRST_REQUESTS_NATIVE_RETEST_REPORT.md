# S3-C2-N16：Controlled First Requests 单次 Native 复验

日期：2026-11-19（Asia/Shanghai）。工作目录：`E:\Project\IsaacLab_HARL`。状态：一次 Native 已结束，三首请求闭环未完成，停止等待 GPT 审阅。

## 1. 结论与范围

本轮使用 N15 当前工作树实现，唯一 App 在 Physics **2416** 停止。r0/t0、r1/t29 已完成运输和 120 边界到站观察并进入机械臂定位；r2/t2 尚在运输。三机有效采集、Authority completion、receipt、retire、ACK 均为 0。201 个完整 D12、201 条 Reward、201 个 Collector 槽保留，训练更新 0。

直接首错为 `M2_HANDOFF_NOT_ESTABLISHED`，位置 `m2_current_boundary_handoff`，原文：`Current native callback/source/durable release did not arrive within original owner wait`。当次等待取活动任务剩余墙钟 2.86 秒，未等到 Physics 2416 的 durable owner release。它不是 Horizon 耗尽，也不是本次已证明的 DIVERGENCE、目标永久不可行或新 failed-pair。关闭及审阅的独立限制见下文；目标进程 exit0 不代表业务或资源关闭通过。

App 使用 **1/1**，attempt 仅 `attempt_01`，未预热、重启、补录或重试。生产修改 0；未改算法、站位、目标、安装变换、几何判据、硬阈值、预算、wall/watchdog 或关闭机制；optimizer/checkpoint/Git 写操作均 0，未进入 C3。约束净增量为 0。本次失败不改写 N15 CPU 结论，亦不证明 C2 完成、N50 全可执行或 C3 Ready。

## 2. 运行对象与准备

- scenario：`cr12_layout_b_m3n50_controlled_first_requests_v1`。
- selection：`layout-b-m3n50-controlled-first-requests`。
- control：`actual_start_ff_previous_reference_dls_v1`；两机 Native proposal 的 `dls.command_algorithm` 明确记录此版本。
- scenario 文件 SHA256：`380b207402cd7e84610d9ef3ce01ca181e32123db973dba9cd25d7a02b0922a3`；执行合同 SHA256：`c44a4294598c979f065ba42fbf536c1455ea8fa650acff623b260cfac2d6fa0a`。
- H=24708、D12=12、K=2059；定位 cap17854、参考 cap17254，运输 caps939/903/5882；source24712、机器人 source rows74136、Physics24716、playing updates25624。它们是上限，不是实际产量。
- N15 已有 13 项测试、38533 CPU 步、191 个团队采样及24次同输入比较复用；本轮未重跑这些 suite 或长递推。必要 builder、正式 prepare、`validate_frozen(index=1)` 已通过。
- 实际 attempt preflight 冻结 192 项 direct inputs、73项 installed model source、22项 installed native source、32项资产。使用当前未提交实现，不以旧 HEAD 替换；没有修改外部安装。
- N16 独立 invocation 为 App1/authorized；N15/P15 历史 `maximum_apps=0`、`native_execution_authorized=false` 与旧证据保持。

冻结 preflight SHA256：`7e58f4299b6a28a97229edbbf38edff992696bbb1701d2f2e80a9a8e80514213`。run group 为 `logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests`，以下简称 G；A=G/attempt_01，D=G/repro。N15 主报告：[控制、站位与预算统一接入](LIFECYCLE_MRTA_S3_C2_N15_CONTROL_STATION_BUDGET_INTEGRATION_REPORT.md)。

## 3. 实际命令、环境与唯一启动

Supervisor 完整实际命令（cwd 如上）：

```text
D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -u -X utf8 -B scripts/environments/supervise_cr12_shared_speed_margin.py --scenario layout-b-m3n50-controlled-first-requests --run-group E:\Project\IsaacLab_HARL\logs\scan_assignment\20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5 --attempt 1
```

Supervisor 创建的实际 Native entry 完整命令：

```text
D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl C:\isaacenvs\isaac45_harl\python.exe -u -X utf8 -B scripts/environments/run_cr12_layout_b_probe.py --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests\attempt_01 --preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests\attempt_01\preflight.json --case-id TASK_STATION_PLANAR_MOTION --device cpu --enable_cameras --info --mobile-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false --/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true" --run-role TASK_STATION_PLANAR_MOTION --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5.0
```

解释器为 `C:\isaacenvs\isaac45_harl\python.exe`，Conda 为 `D:/miniconda3/Scripts/conda.exe`。`--device cpu` 是 tensor 设备；仍开启 Camera/图形。实际环境 `HEADLESS=0, ENABLE_CAMERAS=1, LIVESTREAM=0, XR=0, PYTHONUTF8=1`。console 第2696行记录 `[Graphics API] DX12`。沿用 N15 GUI/render/private-user-config 设置，完整 child environment、移除项和来源见 A/command.json；没有为提速关闭渲染。

启动 wrapper 使用 `CREATE_NO_WINDOW` 隐藏 supervisor 控制台，不改变 Native GUI 合同。启动前独占写 N16 身份，原 ledger 记录一次 process_created。wrapper/launcher Conda/supervisor Python PID 为16088/12472/12716；目标 Conda/App PID 为16336/26420。原 supervisor 持有 Job/进程句柄并管理关闭；本轮没有额外终止操作。

owned attempt 时间：`2026-11-19T17:25:20.518+08:00` → `2026-11-19T19:27:51.181+08:00`，7350.438 秒。constructor begin/ready 为3.656/14.985秒；PLAY26.500秒；停止请求7335.703秒；App.close begin7347.141秒。早期 UI 日志中的 `No default or provided Viewport` 没有阻止实际 App ready、PLAY 和下述前缀，不能替换正式首错。

## 4. 三机实际执行与接管

| 请求 | 运输目标提交/计划 | 完整到站观察 | 接管 c0 | 定位 commit/feedback | 最终阶段 | 采集/completion/receipt/retire/ACK |
|---|---:|---:|---:|---:|---|---|
| r0/t0 | 938 / 938 | 120 | 1060 | 1356 / 1355 | ARM / 未到位 | 0 / 0 / 0 / 0 / 0 |
| r1/t29 | 903 / 903 | 120 | 1025 | 1391 / 1390 | ARM / 未到位 | 0 / 0 / 0 / 0 / 0 |
| r2/t2 | 2414 / 5880 | 0 | 未接管 | 0 / 0 | ROUTE / 未到位 | 0 / 0 / 0 / 0 / 0 |

r0 的运动目标938个、r1为903个，后各120个观察边界；session c0分别1060、1025，未人为同步。r2已提交2414个目标，但已接受运输反馈2413；不能把提交计数当反馈完成。最后边界出现局部处理前缀，r0/r1 commit 比反馈各多1，未补造 observe。r0 slot 的 `phase_intervals.ARM_POSITIONING=1356`、r1为1390，保留原计数，不强制对齐。原 `route_completed=1058/1023` 包含运动后的观察计数，不能误称为938/903以外的额外路径。

进一步区分最后边界：runtime的r2 route_completed停在2413；numeric reviewer利用已记录Physics2416的真实source验证carrier consumed=2414。这是source数值验证与runtime完整业务处理的不同进度，不据此补写第2414个业务interval。reviewer的`third_mobile_request_exercised=false`原字段指同一机器人的第3条连续route history，不指robot2是否运行；本次三机request_counts=[1,1,1]。

接管记录绑定实际 Native source：r1 journal181200/Physics1025、r0 Physics1060；包含实际 base/q/dq、old/new controller previous/generation/limits、原 world goal。两次 controller generation 初始0，但实际 q 不等于 previous，未归零或替换为 CPU 初态。关键数值与完整4×4变换在 D/handoff_n16.json，以 byte range、SHA256 和 journal sequence 回链 raw。

- r0：base xyz=[5.00650787, -0.640877366, 0.0529991388] m；actual q=[4.82721771e-05, 0.000856816012, 0.00214992929, -0.000266931194, 0.00221681641, -7.61663032e-05] rad；previous=[-3.47462228e-05, -1.4354523e-05, 3.05749818e-05, -5.34039427e-05, 0.000200099006, 0.000164460071] rad；max abs actual dq=0.000170017825 rad/s。
- r1：base xyz=[-4.85312176, -0.0620032139, 0.0530003905] m；actual q=[4.80216549e-05, 0.000856978761, 0.00214997632, -0.000266652147, 0.00221683341, -7.57100788e-05] rad；previous=[-3.50470509e-05, -1.42681165e-05, 3.08088529e-05, -5.32988051e-05, 0.000200403301, 0.000164297351] rad；max abs actual dq=0.000177918875 rad/s。

生产 transfer 没有直接序列化完整 `ActualStartReference.record()`。为说明参考长度，本轮只用这两条当前 Native sample、实际 limits/goal、正式模型和原 seed 进行两次短端点求解，**不重放轨迹、不注入 Native、不算第二次全量 reviewer**；以下为离线重建值，不能写成 Native 直接记录：

| 机器人 | arc steps | reference steps（含120 bridge） | positioning steps（含600 allowance） | 端点误差 m/rad |
|---|---:|---:|---:|---|
| r0 | 8435 | 8555 | 9155 | 8.51073876e-08 / 1.77608304e-07 |
| r1 | 8447 | 8567 | 9167 | 2.31729072e-08 / 8.97299231e-08 |

r2未接管，因此本轮没有其实际 q0/base 下的定位求解结果。N15 的 r2 CPU 计划不冒充当前结果。600 positioning allowance 与真实 Camera fixed5s 分离；本次没有进入 bridge、最终保持、Camera fixed5s 或完成后 maintenance。

最后完整定位反馈：

| 机器人 | Physics/local step | 原目标误差 m/rad | 当前参考误差 m/rad | max abs dq rad/s | status/divergent/stable |
|---|---|---|---|---:|---|
| r0 | 2415 / 1355 | 1.97806493 / 0.961245866 | 0.000775130361 / 0.000787843043 | 0.0229678694 | RUNNING / 0 / 0 |
| r1 | 2415 / 1390 | 1.57945475 / 0.758659034 | 0.000714492567 / 0.00075788636 | 0.0244465321 | RUNNING / 0 / 0 |

两机 monitor guards_passed=true、final_phase=false。小参考跟踪误差不能证明原目标已到位；后段跟踪、终点稳定及剩余路径尚未得到 Native 验证。正式 propose→预测/检查→commit→observe 的已有数值前缀，由独立 reviewer 的对应层评价。

## 5. 当前几何来源、Camera 与任务身份

本次 `m2_native_context` 在 raw byte2433866–4240744，记录三机各10份 authored snapshot 和真实 carrier Cube 字段。细化配置为 `authored_body_vertex_support_v1` / `current_hull_normals_then_world_cube_support_lp_v1`、`NONADJACENT_SELF_OBB_UNRESOLVED_ONLY`；carrier模式 `carrier_authored_cube_obb_v1`。源顶点/local transform、当前body变换和Cube属性来自本次 Stage，未使用CPU fixture代替。正常 actual/prediction/mixed geometry 走 N13/N14 接线；只证明本次已执行前缀，不证明未走到的后段，也不把 authored geometry 当作独立 cooked shape 或全面接触证明。接口未提供的 cooked shape/额外接触事实保持 NOT_OBSERVED。

三套正式 Camera 初始化为 ready_off/updates_enabled=false，product 分别 `/Render/OmniverseKit/HydraTextures/CR12_R0_Capture`、`CR12_R1_Capture`、`CR12_R2_Capture`；独立 owner/device IDs 及 session generation0 保留。三条真实 claim/binding 为 r0/t0、r1/t29、r2/t2，r1始终资源slot1，goal/capture ID含 `_r1_t29_claim0_`。任务CSV顺序、目标及资源没有重编号。

三机 graphics_queries=0、artifacts=[]；没有有效新鲜帧、capture completion、业务 receipt/retire/ACK。不能把 ready_off、普通 spectator GUI录像或Camera资源创建当成扫描采集。本轮不补图、不搬动历史图片；原GUI观察产物留在A/observation_media，仅作原运行附件，不作采集闭环证据。

## 6. Physics、D12、Reward 与 Collector

Physics started/completed=2416/2416、pending0，initialization2、measurement2414、drain0。业务 origin2、last_step2415，接受2413个interval，其中201×12=2412形成完整D12，余1个未完成槽。最后完整槽索引200，范围(2402,2414]，Authority receipt201，transition generation200。Physics2416未成为完整业务interval；不能以measurement计数替代已提交业务计数。旧顶层 `measured_intervals=0` 保留，其字段不是这里的多机业务计数。

Reward receipts=201、Collector committed_slots=201、update_count=0、K2059未填满。每槽 DeltaCompleted=0；按原公式 `DeltaCompleted - 0.004 × elapsed_seconds`、12/120秒计算约−0.0004，201槽约−0.0804。逐槽原生dt尾数以raw Reward/reviewer为准，不篡改成整齐小数。最后完整槽已finalize并进入collector，未把尾部1个interval补成D12。

last_outcome terminated=false/truncated=false、三机completion_count均0；任务状态47项AVAILABLE、3项CLAIMED，原t1保持AVAILABLE/未决。没有新的静态不可行标记、failed-pair、全部完成terminal或reset。本次尚未到H，不是C1 Horizon末槽分支运行验证。D12有效前缀与原reviewer整体标签分列如下。

## 7. 首错、墙钟证据与一次独立审阅

请求 started_at=97502.828、原 task wall cap7298秒、deadline104800.828（统一 monotonic 域）。最后 wait sampled_at104797.968；fixed watchdog剩5秒、PLAY剩10938.672秒，活动三请求各剩2.86秒，原策略选ACTIVE_TASK最小值。首错 decision104800.843，较任务deadline晚约0.015秒。owner已有2416 entry但durable release仍2415，目标门被原机制关闭。随后 secondary为 `OBSERVATION_CONTRACT_NOT_ESTABLISHED: Sequential ownership failure has closed the target gate`。原首错类别原样保留；证据支持活动任务墙钟额度先耗尽，而非控制DIVERGENCE或位置不可行。

该时刻仿真20.1333秒、业务仅2414个Physics measurement；不得把H/120≈205.9仿真秒当作可用墙钟。r0/r1参考需要8555/8567个本地定位步，本次仅收到1355/1390反馈；r2运输需要5880目标。下一项有证据支持的阻断是当前Native推进速度与未改动7298秒请求墙钟的适配。性能瓶颈未被本轮定点剖析，不凭体感归因某个renderer、日志、几何或SDK；若后续修订，应另行审阅，不在本App中放宽或重试。

最后callback在104797.921进入，source记录于104798.156返回，owner实际在104801.125才释放，晚于首错decision约0.282秒、晚于活动任务deadline约0.297秒。最终raw的entries/exits因此均2416，和首错瞬间2416/2415并不矛盾。没有因为这个后到release继续业务。

原 supervisor 已执行唯一全量独立raw审阅；`m2_independent_review_started.json`和最终cache保留。raw共474721行、2379690822字节，decode_passes=1，raw_decodes=1。本轮定点读取prefix、接管和tail只用于说明，不另跑全量review。raw完整性=True，语义=True；整体 verified=True、complete=False，scope=`BOUNDED_PROBE_PREFIX`。

| 原始 reviewer layer | 原始结论 |
|---|---|
| `RAW_PREFIX` | `PASS` |
| `INDEPENDENT_SEMANTICS` | `PREFIX_ONLY` |
| `PHYSICAL_STOP` | `STOP_UNCONFIRMED` |
| `SCENE` | `PASS` |
| `CAMERA_INITIALIZATION` | `PASS` |
| `D12` | `PASS` |
| `REWARD_COLLECTOR` | `PASS` |
| `TERMINAL` | `NOT_OBSERVED` |
| `RUNTIME` | `FAILED` |
| `CAMERA_RELEASE` | `NOT_EXECUTED` |
| `RESOURCE_CLOSEOUT` | `NOT_ESTABLISHED` |
| `FORMAL_STATIC_FEASIBILITY` | `NOT_APPLICABLE_PROBE_ONLY` |
| `FIRST_REQUEST_EXECUTION` | `NOT_ESTABLISHED` |
| `N50_EPISODE` | `INCOMPLETE` |

Native层 verified=True、complete=False；numeric verified=True、complete=False。Business层 verified=True，blocks=201、collector_commits=201。原entry status=`PROBE_FINISHED_PENDING_CLOSEOUT`、classification=`M2N4_INTEGRATED_DEMO_PREFIX_ONLY`；原probe status=`M2N4_INTEGRATED_DEMO_PREFIX_ONLY`。不能用RAW_PREFIX或局部数值PASS覆盖业务/关闭失败。

numeric独立重算source boundaries2416、各机slot_source_checks2416、common_geometry4830；r0/r1 proposal/commit1356/1391、feedback1355/1390；两种target端口的attempt/return/readback各与本机commit计数一致。numeric first_failure=null，errors为空，未发现该前缀数值不一致；complete=false及pending末命令保留。审阅native_operations=0，完整decode一次耗时2286.25秒，supervisor总postprocess2290.547秒；其CPU时长不是额外Native。

上述表来自单次raw reviewer cache，尚未合入进程结果，故RESOURCE_CLOSEOUT为NOT_ESTABLISHED。原supervisor随后按既有角色/句柄关闭判据补入RESOURCE_CLOSEOUT=PASS和CORE_EXIT=CORE_NATURAL_EXIT_PASS，不改写raw cache。最终supervisor classification=`BOUNDED_ATTEMPT_CLOSED`、passed=False、experiment_evidence_status=`FAIL_OR_INCONCLUSIVE`、simulation_stop_status=`FAIL`、supervisor_exit_code=1。前缀verified=true不是任务成功。

原reviewer顶层错误（完整原文，子层错误仍在对应JSON中保留）：

无顶层错误；仍以各层 verified/complete 和原始错误为准。

## 8. 关闭事实与进程结果

| 事实 | 本次观察及边界 |
|---|---|
| timeline.stop call/return | 两者已观察，entry simulation_stop_requested/returned=true |
| STOPPED | main cleanup检查时未观察；随后App.close期间观察到STOPPED。后到事件不能倒填先前资格 |
| 回调清理 | raw `source_STOPPED_cleanup` journal474721，owner_absent=true、probe_already_sealed=true，前后Physics均2416 |
| Camera/product/session release | 三套均未执行正式release；`NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE`、`ORIGINAL_MAIN_CLEANUP_CONTEXT_REQUIRED`，不能以进程退出推定释放链通过 |
| source views/private exit cleanup | STOPPED回调source_cleanup=OBSERVED；独立private source_exit_cleanup=NOT_EXECUTED，完整source-view释放返回证据未建立 |
| App.close | 实际调用已观察；returned=`NOT_OBSERVED`，operation RETURN_NOT_OBSERVED |
| target/Conda | PID26420/16336 exit=0/0；process_exit_pass=True |
| Supervisor/wrapper | supervisor_exit_code=1；wrapper保存退出结果见D/supervisor_launcher_exit.json |
| 原监督器强制终止 | forced_termination_any=False；timed_out=False；未额外kill |
| 所属进程残留 | all_owned_processes_exited=True，remaining_owned_pids=[] |
| 原Resource Closeout判据 | resource_closeout_pass=True；按原判据报告，不自设更严启动门槛 |
| Physical Stop | `STOP_UNCONFIRMED`；未证明物理停止 |

owned树自然退出、App.close无返回与Camera release未执行可同时成立。当前沿用的effective_app_fast_shutdown=true；仍不能把退出补写为App.close返回。probe在封存时的stopped_event_observed=false/app_close UNKNOWN与entry稍后STOPPED=true有时间差，全部原标签保留，不回写封存probe。App额度已耗尽，后续本轮仅离线报告与保留核对。

原resource_closeout_pass核对角色、held-handle身份、core/unknown/auxiliary退出、监督记录完整与所属残留；它不等同于Camera SDK release或App.close返回证明。因此本次resource_closeout_pass=true与Camera release NOT_EXECUTED、simulation_stop_status=FAIL及STOP_UNCONFIRMED同时原样报告。

## 9. 文件变化、验证与保留

本轮新增本报告及G内运行证据/任务脚本，向TASK_PROGRESS与REPORT_INDEX前置N16导航；旧正文逐字节保留。无生产代码/资产/配置/installed修改；无新增测试suite，无Git index写入。一次性脚本用于prepare、唯一启动、有限轮询、端点短重建、已有结果汇总与保留核对；生产实现不依赖它们。辅助提取曾遇事件类型筛选KeyError，已仅修任务脚本后完成，不涉及Native/reviewer重试或原证据改写。

最终检查命令（CPU解释器，均不启动App）：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/repro/summarize_n16.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/repro/check_preservation.py --report 'E:\Project\IsaacLab_HARL\source\isaaclab_tasks\isaaclab_tasks\direct\scan_mobile_manipulator\AgentRead\202611\20261119\LIFECYCLE_MRTA_S3_C2_N16_CONTROLLED_FIRST_REQUESTS_NATIVE_RETEST_REPORT.md'
git diff --check
git diff --cached --check
```

结果一致性检查通过：每个完整块12个interval、每interval三机同Physics source_refs、唯一transition identity，以及201/201/201和update0。10个任务脚本AST、20个报告链接、git diff --check与cached检查均通过；214项历史文件hash、192项direct inputs及全部安装源码/资产hash保持，导航旧正文逐字节保留。详见D/preservation_check.json。HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`、branch=`main`，index保持原空状态；此前116项dirty/untracked工作保留，新增报告后117项。历史原始失败、N15 App0准备和所有旧证据均不改写。

下一步仅等待GPT审阅：先处理已观察到的墙钟/推进速度适配问题及关闭链未建立项，再决定是否授权后续变更或新Native。本轮未授权后续运行、控制优化、全N50搜索或C3。

## 10. 辅助证据对应表

`logs/scan_assignment`按既有规则被忽略，以下运行材料仅本机可取，不保证新checkout包含；未改忽略规则、未提交大日志。无新增正文图片。

| 结论/检查项 | 文件位置 | 关键定位 | 用途及限制 |
|---|---|---|---|
| N16授权/启动身份 | [native_launch](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/repro/native_launch.json)、[app ledger](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/repro/app_ledger.jsonl) | max1、process_created一次 | 消息恢复不增加额度 |
| 正式冻结/环境/命令 | [preflight](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/preflight.json)、[command](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/command.json) | scenario、hash、argv、env | 当前N15工作树，不是旧HEAD |
| 实际三机与业务结果 | [probe_result](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/probe_result.json)、[汇总](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/repro/n16_evidence.json) | first_failure、multi_robot、blocks | 前缀不是三请求成功 |
| Native初始化与几何 | [initial_native_inputs](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/repro/initial_native_inputs.json) | context_reference、authored snapshot/Cube | 大数组保持raw原位 |
| 接管与短端点重建 | [handoff](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/repro/handoff_n16.json)、[提取脚本](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/repro/handoff_n16.py) | actual sample/previous、byte refs | record标为离线重建，非Native直接输出 |
| Camera身份/关闭局部引用 | [closeout_refs](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/repro/closeout_refs_n16.json) | 前8MiB/后20MiB、raw byte SHA | 非第二次全量审阅 |
| 原始执行日志 | [probe_trace](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/probe_trace.jsonl)、[entry_trace](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/entry_trace.jsonl) | Physics、proposal/commit/observe、closeout timing | 不复制到AgentRead |
| 唯一独立审阅 | [review reservation](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/m2_independent_review_started.json)、[review result](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/m2_independent_review.json) | transport/native/business/layers | 原错误/不完整标签保留 |
| 关闭与进程 | [entry result](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/result.json)、[supervisor result](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/supervisor_result.json)、[attempt end](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/attempt_01/attempt_end.json) | release、exit、resource_closeout | exit0不能替代SDK返回 |
| Supervisor结束 | [launcher exit](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/repro/supervisor_launcher_exit.json) | exit code/时间 | 无重启 |
| 历史与最终保留检查 | [preservation check](../../../../../../../../logs/scan_assignment/20261119_cr12_fixed5s_handoff_s3_c2_n16_controlled_first_requests/repro/preservation_check.json) | hashes、导航原bytes、AST/links/Git | 本轮未Git写入 |
