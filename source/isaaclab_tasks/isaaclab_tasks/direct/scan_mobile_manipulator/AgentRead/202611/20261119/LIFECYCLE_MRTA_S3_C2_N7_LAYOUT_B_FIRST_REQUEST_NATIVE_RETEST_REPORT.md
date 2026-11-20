# S3-C2-N7 — N6 修正后的 Layout-B 三首请求 Native 复验

状态：**NATIVE_FIRST_FAILURE / 单次独立审阅已完成 / AWAITING_GPT_REVIEW**。唯一App在Physics1397因r1→t1机械臂定位DIVERGENCE停止；三首请求闭环0/3，Capture/Complete0，完整D12/Reward/Collector各116。r0/r1已通过N5原端点及120步观察并进入定位，r2尚在运输。原审阅verified=false、complete=false；原始数据完整性与业务子审阅通过，不升级为整体验证通过。越过N5阻断点不等于三请求闭环。

## 1. 范围与历史边界

本轮一次 Native App，沿用 `layout-b-m3n50-first-requests`、实际 E1/M3/N50、capacity10/300、三项首请求 r0→t0、r1→t1、r2→t2、H9972/K831。保留 Layout-B、工件/任务/坐标注册、站位、速度、控制器、Camera mount、seed20261114、deterministic bounded Probe 与原策略/Resolver/Authority/执行链。无强制 Claim、任务替换、新提前终止或重试。

采用 [N6 最终代码与CPU结论](../20261118/LIFECYCLE_MRTA_S3_C2_N6_AGV_YAW_GAIN_NECESSITY_AND_MINIMAL_FIX_REPORT.md)：AGV yaw gain 为 DIAGNOSTIC_ONLY；其余完整站位/M0传播、carrier/translation gain、来源、时钟、运动检查保留。N5 Physics905原失败、75完整槽、Capture/Complete0与关闭未确认事实不变；N6未运行Native的事实不变。

本报告路径按实际归档日2026-11-19；run-group在2026-11-18创建，保持原名称。下文路径相对项目根目录，`G=logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_n7_layout_b`，`A=G/attempt_01`，`D=G/repro`。证据位于本机被Git忽略的logs目录，不代表新checkout自带。

## 2. 当前身份与准备核对

开始 branch=main，HEAD=c7758f9ae77ca65bfb2474b91d2a09da0eae99d9，index=[]，工作树91条。`D/baseline.json` 保存既有工作树与N5/N6共82个文件SHA。当前N6最终6个源码/测试哈希全部匹配，复用最终7组55/55；本轮CPU测试执行0。其余N5已注册源码保持原身份，合并绑定238个当前输入，不宣称本轮重新运行所有注册测试。证据：`D/cpu_observation.json`、`D/preparation_identity.json`。

原 `_cr12_gui_preparation.build` 与原 `validate_frozen` 生成并验证新冻结；profile/protocol/motion/scene/geometry/backend/limits/execution_conditions、等待与关闭合同逐项与N5一致。已核对原单请求退役后的合法 idle/NO_CLAIM 路径及原831槽CPU证据；不在本轮重跑该合成测试，不增加第二请求拦截规则。生产代码/配置未改。

## 3. 唯一命令、attempt与预算

工作目录 `E:\Project\IsaacLab_HARL`。先以同一Supervisor加 `--prepare --preflight-input G/repro/preflight_input.json` 准备，明确返回 `process_created=false`。随后唯一实际启动：

```powershell
& D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/supervise_cr12_shared_speed_margin.py --scenario layout-b-m3n50-first-requests --run-group E:\Project\IsaacLab_HARL\logs\scan_assignment\20261118_cr12_fixed5s_handoff_s3_c2_n7_layout_b --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5 --attempt 1
```

外层stdout/stderr保存到 `D/supervisor_stdout.txt`、`D/supervisor_stderr.txt`。child仍为 `run_cr12_layout_b_probe.py`，完整argv与环境见 `A/command.json`；唯一attempt_01，无重启。prepare及最终落盘preflight SHA均为 `933fe61a4d8720aad6f44c2a57ffa48d731870049747a2d9f99fddb52e1734f4`；最终command SHA为 `426c8195bd6a3ed3424f242e564e393ae5250855aad470b8d445919a3618c21f`。原行政时钟字段按实际command/环境记录，未改变冻结输入。Supervisor确认 `source_config_unchanged=true`、`frozen_inputs_unchanged=true`，最终本地核对238个输入哈希也一致。

原上限：App1、H9972、D12/Collector831、总Physics9980、source9976、request_limits=[1,1,1]；原constructor180s、PLAY18245s、owned/cumulative18975s、closing60s、fixed5s/watchdog5s不变。实际执行数量另据最终结果列出，不能把上限当实绩。

## 4. 三机运输端点与120步观察

本次实际route_begin（sequence472/474/476）确认targets=[903,903,5868]，任务=[0,1,2]，基准source Physics2/sequence431。`D/initial_route_refs.json` 保存精确byte范围/原行SHA/route摘要，读取范围仅最初16MiB。

Physics905的三机 `m2_slot_source` 均passed=true；随后r0、r1分别产生 `m2_route_complete` sequence160754、160755，完整endpoint passed=true。`D/endpoint_905_refs.json` 保存该6MiB局部窗口内的原记录及精确引用，不是离线补造完成事件。

| 端点量 | r0→t0 | r1→t1 |
|---|---:|---:|
| AGV yaw分子(rad) | −1.9033925608405855e−08 | 1.6657577361910148e−07 |
| 命令yaw分母(rad) | 1.5425015931214148e−08 | 0 |
| AGV gain（DIAGNOSTIC_ONLY） | −1.2339647293257376 | null |
| AGV translation gain | 0.9999959053239099 | 0.9999888322465018 |
| carrier yaw gain | 1.0000000079393556 | null，原严格零命令不适用 |
| carrier translation gain | 1.0000000000000002 | 0.9999999999999999 |
| 绝对站位位置误差(m)，上限.0005 | 1.2391694070871862e−06 | 2.073435834606789e−06 |
| 完整站位姿态误差(rad)，上限.001 | 1.1016533928597348e−07 | 1.0026716885117086e−06 |

两机完整M0/source/route检查的实际passed结果保留于同一 `m2_slot_source.checks`；并非仅凭gain诊断放行。r0负值偶然与N5一致，不作为验收要求。r2此时仍为长路线中的中间源检查，不宣称其运输端点已到。

Physics1025：r0/r1的 `PARK`、route_row1023检查通过（sequence181093/181094），完成原端点后120步区间；随后原 `arm_positioning_transfer`（181106/181111）成立。Physics1026起两机 `ARM_POSITIONING` source检查通过，r2仍为MOVE。证据 `D/observation_arm_refs.json` 是固定12MiB窗口及原行引用；原独立全流审阅在后续Physics1397的定位反馈复现异常，整体结果见第9节。

## 5. 定位、保持、Capture、OFF、Complete、receipt与退役

实际首次Actor raw/decoded/effective及raw_action_ids均为 `[[0,1,2]]`，method=bounded_probe、update_count=0；原Claim batch1、binding3，对应三项请求。没有手工覆盖Actor或改换任务。最终各机状态如下（`probe_result.multi_robot`与定点原记录）：

| 执行证据 | r0→t0 | r1→t1 | r2→t2 |
|---|---|---|---|
| Claim/binding | 已发生 | 已发生 | 已发生 |
| carrier target attempt/return | 903/903 | 903/903 | 1395/1395，计划5868 |
| 运输端点接纳 | Physics905，通过 | Physics905，通过 | NOT_OBSERVED |
| 原120步观察 | Physics906–1025，原检查通过 | Physics906–1025，原检查通过 | NOT_OBSERVED |
| 定位接管 | Physics1025 | Physics1025 | NOT_OBSERVED |
| 定位proposal/commit/feedback | 372/372/372 | 372/372/372，末笔失败 | 0/0/0 |
| 最后session状态 | ARM_POSITIONING，无独立首错 | STOPPED，DIVERGENCE | 尚无arm session，ROUTE |
| positioned / historical_positioned | false / false | false / false | NOT_OBSERVED |
| 保持/fresh RGBA/业务OFF | NOT_OBSERVED | NOT_OBSERVED | NOT_OBSERVED |
| Authority Complete/receipt/Camera退役/Adapter退役 | 0/0/0/0 | 0/0/0/0 | 0/0/0/0 |

本次并未完成定位，故没有把目标写入或372次反馈当作到位。r0最后监测仍未触发自身DIVERGENCE；r1首错导致共享回调停止，r0/r2不得各记一次独立同类故障。r2的原summary `route_completed=1394`，最后一个1395号目标已写入且在Physics1397获得source检查，随后回调因r1反馈失败，未进入正常route/业务计数推进；区分目标写入、数值来源接纳与整个业务区间接纳。

## 6. 图像与原始证据

本轮 `multi_robot.artifacts=[]`，实际Capture图像为0，fresh RGBA与对应Capture产物绑定均NOT_OBSERVED。没有旧图、初始化图、示意图或人工生成图补充。原业务子审阅记录三套Camera初始化，camera_initialized=3、errors=[]；Camera初始化OFF不等于本次任务采集后的OFF。原聚合CAMERA_INITIALIZATION层仍为NOT_ESTABLISHED，保留其依赖总体verified的原定义，见第9节。

## 7. D12、Reward、Collector

实际 `blocks_completed=finalize_count=116`，Collector committed_slots=reward_receipts=116，容量831，update_count=0。所有完整槽的DeltaCompleted均0，12个业务interval对应团队奖励−0.0004，116槽公式和为−0.0464；不按三机重复。原业务子审阅verified=true、errors=[]、blocks=collector_commits=116。对保存的紧凑block结果逐槽核对：每槽12个interval，各interval含同Physics的三机source，槽index0–115连续，transition_generation0–115无重复或缺口；原始尾部4条Collector记录按已有byte引用直接核对key及奖励。结果见 `D/n7_evidence.json`，未再次全量解码raw。

最后完整槽index115（block_index116）为Physics1382→1394；Bridge最后接纳Physics1396，共1394个业务interval。Physics1395/1396为两个已接纳但未成槽区间，未造第117个Reward/Collector；Physics1397已有实际测量/source与部分反馈，但在r1首错后未进入业务interval提交。

Physics1397=初始化2+实际业务测量1395，drain0。旧通用入口字段 `measured_intervals=0` 原样保留；本轮M3实际量采用physics、multi_robot及Bridge各自记录，不改写旧字段或混用计数。最终 `terminated=[false]`、`truncated=[false]`，无TIME_LIMIT/Horizon ACK，无reset或学习更新。

## 8. Probe结束与N50状态

结束原因是Physics1397的真实首错，未到H9972；有限Probe未完成，三请求闭环0/3，N50完成0/50，50项均未完成。原状态中前三项仍归属r0/r1/r2，其余47项未被隐藏或删除。没有Episode SUCCESS、Horizon ACK或C3 Ready结论；没有用人工行政终止替代原合同。

由于本次没有请求完成或退役，退役后的idle/NO_CLAIM路径未在本次Native中触发；其准备依据仍只是既有源码与N5 CPU结果，不能补写成N7原生验证通过。

## 9. 独立审阅与关闭分层

原Supervisor触发的唯一一次完整独立审阅已结束：`A/review_result.json.status=COMPLETE` 表示审阅作业完成，`semantic_complete=false`；`A/m2_independent_review.json.result.verified=false, complete=false`。原数值审阅在r1反馈sequence259782复现同一 `PoseCheckError: Task-reference error exceeds the fixed bound for 12 steps`，不是原始文件损坏或第二次Native尝试。

原始流259796行、1308952578字节，SHA256=`25ce437a4a5214af1e55921338bcc3eb323de5bfd5c894cd618bef4cbe87cf8c`；integrity_verified=true、semantic_verified=false、compact_seal_verified=true，decode_passes=raw_decodes=raw_decodes_this_call=1。离线后处理1454.985s（约24分15秒），不计入owned tree 3922.469s；该计时排除最终Supervisor JSON/ledger写入，不代表新行政门槛。网络中断后仅读取已完成结果与定点引用，未重跑全流审阅。

| 原审阅层/独立事实 | 实际结果 |
|---|---|
| RAW_PREFIX / SCENE | PASS / PASS |
| INDEPENDENT_SEMANTICS / RUNTIME | INCOMPLETE / FAILED |
| business子审阅 | verified=true，errors=[]；116 blocks/Collector，1394 intervals，Camera初始化3 |
| CAMERA_INITIALIZATION | NOT_ESTABLISHED |
| D12 / REWARD_COLLECTOR聚合层 | FAILED / FAILED，原标签不改写 |
| FIRST_REQUEST_EXECUTION / N50_EPISODE | NOT_ESTABLISHED / INCOMPLETE；0/3与0/50 |
| TERMINAL | NOT_OBSERVED，无Horizon ACK |
| CAMERA_RELEASE / RESOURCE_CLOSEOUT | NOT_EXECUTED / NOT_ESTABLISHED |
| PHYSICAL_STOP | STOP_UNCONFIRMED |
| FORMAL_STATIC_FEASIBILITY | NOT_APPLICABLE_PROBE_ONLY |

上述D12/Reward聚合FAILED与已提交116槽的一致性核对是不同层次：原 `_cr12_multi_robot_review.py:371–377` 定义 `clean=b['verified'] and verified`；总体数值verified=false会使这些聚合层失败，也使初始化层NOT_ESTABLISHED。因此既保留真实槽/Camera初始化子证据，也完整保留原聚合结果；不重写为PASS，不把业务子审阅扩大为完整物理语义通过。

timeline.stop调用/返回、STOPPED、Camera release、source cleanup、App.close调用/返回、目标/Supervisor退出、强杀与所属残留均按实际事件顺序核对。进程退出不替代原生释放；晚到清理不回写先前未执行状态。

本次实际关闭顺序（来自 `A/entry_trace.jsonl`、`D/failure_window_refs.json`、`A/attempt_end.json`，时间按各原记录clock domain保留）：

| 事件 | 本次事实 |
|---|---|
| 首错及停止请求 | Physics1397；sequential_stop_requested sequence259786，实际请求返回，owner已释放 |
| timeline.stop调用/返回 | 两条entry事件monotonic_seconds均为36574.765 |
| Camera release资格检查 | observed_at_s=36575.468；timeline_stop_returned=true，但STOPPED尚未观察；sequence259795，actual_attempted=false，NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE |
| App.close调用 | entry monotonic_seconds=36577.484 |
| STOPPED实际观察 | entry monotonic_seconds=36578.531，晚于Camera release资格检查 |
| source cleanup | sequence259796，probe_already_sealed=true，owner_absent=true；cleanup request perf_counter_ns=36578553589400 |
| App.close返回 | NOT_OBSERVED，无返回事件 |
| 目标与所属进程退出 | target_pid23688，target/conda exit0；all_owned_processes_exited=true，remaining_owned_pids=[]，forced_termination_any=false |
| 目标树结束 | 2026-11-19 00:30:35.271+08:00，原elapsed_seconds3922.469；后续独立审阅时间另列 |
| Supervisor结束 | supervisor_exit_code=1，passed=false，classification=BOUNDED_ATTEMPT_CLOSED；结果与审阅文件已落盘，恢复检查确认原PID4500已退出 |
| Supervisor进程资源口径 | process_exit_pass=true，resource_closeout_pass=true；独立原生RESOURCE_CLOSEOUT仍NOT_ESTABLISHED |

Camera release未执行的原context原因包含STOPPED未观察及相应callback字段缺失。后来STOPPED与source cleanup成立不能改写先前Camera SDK release未执行的事实。Physical Stop维持未确认，不以退出码0或零残留替代原判据；Supervisor进程资源口径通过也不替代独立原生资源关闭层。

## 10. 首错、未观察项与后续建议

原首错：category=DIVERGENCE，type=PoseCheckError，where=sequential_legacy_callback，Physics1397，消息 `Task-reference error exceeds the fixed bound for 12 steps`。失败外层context保留 `NO_SINGLE_SLOT_ASSOCIATION`；实际归属由r1的session.first_failure、其反馈原行与相邻监测链共同确认，不回写该context标签。

直接生产链：`scripts/environments/_cr12_multi_robot_control.py:181 observe` 从同次实际 `link_6` 经 `scanner_from_ee` 得scanner，按local_step构造原segment.reference；:204调用原PoseMonitor。`_cr12_pose_control.py:640–643` 在参考位置误差>.03m或参考姿态误差>5°时累计，连续12笔后抛DIVERGENCE。这是实际scanner相对当前参考轨迹的完整位姿误差；与运输AGV yaw gain、最终目标到位误差是不同量。本轮未重新设计其必要性或阈值。

r1 Physics1385/local360的参考位置误差0.029857142388758258m、count0；Physics1386/local361起为0.030017515135727684m、count1，至Physics1396/local371为0.031647796219667505m、count11。Physics1397/local372反馈sequence259782之后紧接failure259783，r1 session STOPPED。r0同边界最后参考位置误差0.029256115079594962m、角误差0.03782238581805431rad、count0，无自身首错。

原r1失败反馈保存scanner/reference/q/dq，但 `monitor=null`：该M2 observe在monitor抛出前未完成字段赋值，:220–221仅保留row并stop/emit/rethrow；不能把单机器人session的其他异常记录方式套到本次。`D/analyze_failure.py`仅使用已选原反馈调用原pose_error，最后一笔参考位置误差复算为0.03181253430989925m、姿态0.0018934861187933382rad。之前11笔与日志monitor数值精确一致，12笔连续越界由实际pose+前11笔计数+原异常共同支撑；新JSON明确CPU复算，不填回Native monitor，也不重跑全部raw。

为何该参考位置误差逐步增长尚未还原为控制/参考/IK/实际关节跟踪中的具体根因；本轮只定位直接阻断。建议后续另行审阅r1这段 `reference→q_ik→q_cmd→native q→scanner` 的定点链，比较r0，先区分参考可达性、命令限制与实际跟踪，再讨论是否修正。不要直接放宽.03m、12步或转向诊断，也不据此更换任务。Camera release未执行保持独立未决。本轮无第二App、无修复重跑，最终等待GPT审阅。

## 11. 净增量、工作树与历史保护

本轮未新增执行规则、阈值、mask或NO_CLAIM限制，未改变N6诊断角色。生产代码/配置/依赖变更0，Git写操作0，训练/optimizer/checkpoint操作0。N6最终55/55仅复用，本轮未重跑55项或831槽测试。

相对本轮baseline的项目文件增量仅为本报告，以及 `AgentRead/TASK_PROGRESS.md`、`AgentRead/REPORT_INDEX.md` 的N7前缀。两导航marker之后的历史正文按字节保留；本轮证据和一次性准备/复算/提取/保护检查脚本位于G，不改忽略规则、不提交logs。实际清单与哈希检查见 `D/preservation_check.json`。

最终只读核对：branch=main、HEAD=c7758f9ae77ca65bfb2474b91d2a09da0eae99d9、index=[]与baseline一致；工作树由91条到92条（仅新增本报告路径，导航原已在工作树中）。其余既有文件、N5/N6共82个历史文件和238个冻结输入未变。`git diff --check` 及 `git diff --cached --check` 通过；本报告新增链接有效。未补写N4报告。至此停止，等待GPT审阅；首错根因与Camera release独立未决，不自动修复、重试或进入C3。

## 12. 辅助证据对应

| 检查项 | 本机证据 | 用途与限制 |
|---|---|---|
| 起始工作树与历史保护 | `D/baseline.json` | 本轮前状态，结束后逐项对比 |
| CPU复用与当前冻结 | `D/cpu_observation.json`、`D/preparation_identity.json`、`A/preflight.json` | N6结果复用和当前字节绑定，不伪称N7重跑 |
| 唯一启动 | `D/native_launch.json`、`A/command.json`、原app ledger | 命令与实际App额度 |
| 实际三路线 | `D/initial_route_refs.json` | 本次原始字节引用与目标数量 |
| Physics905端点 | `D/endpoint_905_refs.json` | 实际source与route_complete，不替代后续闭环 |
| 120步观察及机械臂接管 | `D/observation_arm_refs.json` | 实际PARK/transfer/ARM_POSITIONING，不证明定位或成像完成 |
| 首错与关闭原记录 | `D/failure_window_refs.json` | 最后40MiB窗口的精确byte/行SHA；r1反馈259782、failure259783、release未执行259795、cleanup259796 |
| 局部误差复算 | `D/analyze_failure.py`、`D/failure_analysis.json` | 原pose_error复算已选反馈，明确不是Native重跑或新monitor记录 |
| 单次原独立审阅 | `A/m2_independent_review.json`、`A/review_result.json` | 原全流解码1次；整体false与business子结果分列 |
| 116槽与最终紧凑事实 | `D/summarize_n7.py`、`D/n7_evidence.json` | 保存每槽source/key/公式及选取Collector原行，含最终产物SHA，不替代原审阅 |
| 关闭与进程事实 | `A/entry_trace.jsonl`、`A/attempt_end.json`、`A/supervisor_result.json` | 实际事件顺序、exit0/1、无强杀/残留；不补写Camera release或App.close返回 |
| 最终保护与变更清单 | `D/check_preservation.py`、`D/preservation_check.json` | N5/N6及源码/导航历史SHA、HEAD/index、差异检查；Git只读 |
