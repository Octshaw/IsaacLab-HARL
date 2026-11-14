# CR12 integrated-demo 根线FD诊断处置与一次原生观察

日期：2026-11-12。接续[必要性评估](CR12_ROOT_VELOCITY_CONSISTENCY_CAUSE_AND_NECESSITY_REVIEW.md)第6节已审决定。实际`main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，全部已有改动/历史保留，无Git写操作。只允许本轮1次新App；不改变用户后续手动入口的使用次数。

最终结果：线FD非阻断处置已实际运行并保留208次偏离；同一demo实际2/4，由未改角FD在50.4333秒停止。两真实图案PNG和约56.43秒实际前缀展示片可看。修正本轮离线任务归属连接后，独立复核verified=true/complete=false，仅有效前缀；资源自然退出PASS、source停止链FAIL。23:07本机只读进程查询无本次App、启动器、编码器或归约进程遗留。本轮已收口，不追加运行。

## 实施范围与版本

新增唯一修订标识`integrated_demo_root_agv_linear_fd_diagnostic_v1`，作为不可变scenario的`root_linear_fd_revision`，纳入scenario identity、execution-contract hash、正式preflight及实际scene/request/source记录。场景JSON、目标、站位、物理、20秒参考/26秒定位、20580业务步、行政预算、W5/Camera/OFF关闭时限均未改变。

没有标识的旧scenario仍为旧硬门语义；通用`load_scenario`默认不启用新处置，只有当前明确demo profile工厂传入该修订。`scenario_from_identity`按记录重建；full reviewer从当次preflight选择，不用今天的demo默认解释旧raw，旧scene-contract同样按旧scenario核对。历史2/4不重签通过。

| 连接 | 本轮修改及保持 |
|---|---|
| `_cr12_demo_fd_diagnostic.py` | 单一修订、有限向量诊断、独立重算记录一致性、按机器人/任务/阶段的紧凑统计；无采样/写控制、无新阈值 |
| `_cr12_shared_task_scenario.py`、`_cr12_integrated_demo_profile.py` | 显式修订绑定/历史隔离；新增标识不改变数值预算或任务JSON |
| `TranslationGuardWriter.check_next` | 原公式/值/0.0017参考线保持；新修订下root线FD不调用硬_metric；继续角向/后续检查、last更新；不改通用RootMotionWriter._metric，不捕获其他异常后继续 |
| `pair_metrics`、`validate_slot_source`、planar admission/response | 只把root/agv线FD从failures分离，其他点/角向/时钟/身份/速度/增量等原判定保留；route/fresh消费者按计划所绑定scenario传递 |
| `_cr12_multi_robot_runtime.py` | 正式source记录带诊断及任务归属，复用既有事件；按物理根样本计数，root/agv不当两个独立故障；汇总接受的source比较 |
| numeric/full reviewer | 从原始sample独立重算，与runtime诊断字段核对，伪称未偏离会拒绝；诊断不进入通用errors；原其他错误/缺失仍拒绝 |
| 准备/测试注册 | 新测试与真实样本小fixture纳入当前CPU输入绑定；不借旧PASS换hash |

规划速度policy与数值未改。原`RouteMotionDiagnostics`继续独立计算主动消费域的FD等前提，分别保留`OFFLINE_PREDICATES_SATISFIED`、`OFFLINE_PREDICATE_FAILURE`和域外`NOT_APPLICABLE_OUTSIDE_ACTIVE_TARGET_CONSUMPTION`；继续执行不等于条件保证成立，ARM域外偏离不计为移动前提失败。

## 针对性CPU与正式准备

新增6项测试实际调用生产writer、source/pair、numeric sink、full reviewer版本选择和route前提消费者。初次测试发现测试桩构造参数/错误类别名不匹配，已修正测试，未改变生产失败条件。针对性6项全部通过约1.9秒：

- 原5834/5835实际样本：旧writer仍抛原fd_linear_mps并poison，新writer保留同值0.0017048128264013952、exceeded=true，last正确前进；source新合同通过，旧合同root/agv仍拒绝。
- 52样本×两机：51次连续比较/机，实际root/carrier数值不改；缺失旧窗口FK/J数组的空间端口在此项明确stub，不能称完整native校验；完整实际pair另走原空间检查。
- 超速、位移跳变、角向、carrier、NaN/Inf、缺sample、身份/时钟错误仍拒绝；writer在线FD诊断后仍会执行角向硬检查，不提前return。
- numeric sink重算并拒绝篡改exceeded；旧/新及缺preflight的full-review选择正确，不将无标识记录默认升级。
- 移动条件成立/失败与ARM等域外状态分开，原前提失败保留且不是新的业务硬停止。

真实fixture仅取原pair必要完整sample及52样本窗口root/carrier子集，约187KB Python文件，有原文件SHA出处；不是重读大raw、动力学或后续运行成功证明。

## 唯一原生运行：2/4，角向FD首错停止

`G=logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_d337ac24`，`R=G/attempt_01`。正式入口29项CPU全部通过（141.691秒，包含原19理想接续前缀），prepare为`prepared=true, process_created=false`；随后唯一App实际运行并退出，1/1额度已用。监督树运行3164.797秒；首次正式归约95.797秒。原监督exit1保留，未追加App。

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario integrated-demo
```

同E1/M2/N4、nearest/五合法pair、四原WORLD目标/固定靶面、Camera Light、机位与近似1×媒体。新目录/私有配置，不复用旧attempt；未硬编码归属/顺序。监督结束检查`frozen_inputs_unchanged=true, source_config_unchanged=true`；本轮后处理修复发生在App和原监督全部结束之后。

**实际2/4，不是完整demo成功。** t2/t1各实际定位、采集、authority Complete、exact delivery、Camera与adapter退役，随后分别接t3/t0。共2张PNG、2次交付、各2次退役，ACK0。r1/t3在source6052、50.433335964秒触发未改的根角FD：`fd_angular_rps=0.002500785380510241 > 0.0025 rad/s`，`_source_checks → TranslationGuardWriter → 原RootMotionWriter._metric`拒绝。r0/t0仍在移动；本轮不评估/修改角门，不把该量称为实际超速、碰撞或不可达。

| 任务/预期图案 | 实际机器人与次序 | 定位、采集（仿真秒） | Complete/交付/退役 | 本次原图 |
|---|---|---|---|---|
| t0 红白斜纹 | r0第二项，38.0167认领 | 仍在运输；未开始定位，无采集 | 无 | 无 |
| t1 蓝白竖纹 | r0第一项 | 16.7500开始定位，37.7583收到采集 | 38.0167；各1次 | `R/capture/robot_0/task_1/claim_0/20261112_cr12_fixed5s_handoff_gui_d337ac24_attempt_01_e0_r0_t1_claim0_capture/camera_rgba.png` |
| t2 绿白横纹 | r1第一项 | 8.5417开始定位，29.5500收到采集 | 29.8167；各1次 | `R/capture/robot_1/task_2/claim_0/20261112_cr12_fixed5s_handoff_gui_d337ac24_attempt_01_e0_r1_t2_claim0_capture/camera_rgba.png` |
| t3 黄白格纹 | r1第二项，29.8167认领 | 37.7000开始定位，50.4333因角FD拒绝；无采集 | 无 | 无 |

两张实际640×480 RGBA逐张查看；t2为绿白横纹，t1为蓝白竖纹且右侧包含邻近红白靶面，不能称视野只有目标。metadata的robot/task/claim/capture/goal/attempt/run身份、固定WORLD目标、PNG文件hash和解码像素hash均一致。非黑比例分别t1=0.52013、t2=0.46040，仅作图像描述，不是Complete门。照明/几何显示条件可能影响扫描图像；本轮未做扫描质量评估。

实际定位起点到采集接收时的q变化：t1主要q2 +2.9503°、q3 +3.7434°；t2 q2 +5.9483°、q3 +3.7412°。接收时缓存反馈相对原WORLD目标：t1 0.01030mm/0.000651°，t2 0.01572mm/0.000869°；这不是精确曝光时刻，也不是全轨迹极值。t3缓存q2从5.9942°变为14.3702°，说明实际换姿，未到位/未完成；IK模型端点另存，未冒充实际反馈。

## 根线FD诊断与移动条件

runtime在局部source数值检查通过后累计12101次比较，独立review按最终`m2_slot_source`凭据重算12100次；两者不能笼统称为相同的“完整源接受数”。差1次仅为r0/t0 source6052：r0局部检查/统计已完成，随后r1角检查失败，两机该边界最终source凭据未发出。独立r0/t0为1489次，runtime为1490次，其余各项计数、全部偏离数和最大值完全一致；不补写缺失凭据。root/AGV别名每机器人边界只计一次。

仅r1/t3 `ARM_POSITIONING`有偏离：runtime和独立review均为1527次有效比较中208次超过原0.0017m/s参考线；首次source5835、48.625002536秒，值与上轮实际样本相同`0.0017048128264013952m/s`，继续执行未因线FD失败。该阶段最大`0.0023905592535595375m/s`在source6051、50.425002630秒。r1新角首错6052未接受，不混入该表；其他任务/阶段没有该项超线。

| runtime局部检查后的机器人/任务/阶段 | 比较数 | 超线数 | 最大线残差mm/s |
|---|---:|---:|---:|
| r0/t1 MOVE / PARK / ARM | 1889 / 120 / 2520 | 0 / 0 / 0 | 0.74295 / 0.18888 / 0.66903 |
| r0/t1 capture / OFF / completion hold | 1 / 30 / 1 | 0 / 0 / 0 | 0.61754 / 0.66622 / 0.62907 |
| r1/t2 MOVE / PARK / ARM | 904 / 120 / 2520 | 0 / 0 / 0 | 0.71556 / 0.35752 / 1.10591 |
| r1/t2 capture / OFF / completion hold | 1 / 30 / 2 | 0 / 0 / 0 | 1.07526 / 1.08433 / 1.07333 |
| r1/t3 transport / ARM | 946 / 1527 | 0 / 208 | 1.06464 / 2.39056 |
| r0/t0 transport | 1490 | 0 | 0.65561 |

原`RouteMotionDiagnostics`独立重算移动主动目标消费域：r0/t1 1888、r1/t2 903、r1/t3 946、r0/t0已观察1490个区间，原前提均成立，failure/unknown均0。四段记录的native速度峰值依次0.0840840、0.0755358、0.0835192、0.0808871m/s，保留原0.100005比较。t0末边界6052的离线前提可计算，但该边界runtime源接受/后续检查未获得完整凭据；不能据此补作通过或推断t0余下路线。ARM/Camera/idle等域外分别保留不适用，尤其208次ARM偏离不算移动前提失败。这里只支持已记录离散主动域的条件计算，不宣称连续时间速度上界、PhysX差异已修复或实体安全已证明。

## 独立复核与停止事实

第一次正式独立归约因本轮新增任务归属核对缺陷而早停numeric：journal328 `Linear FD task attribution differs from actual route binding`。真实顺序是`m2_binding`在217，首次任务source在328，路线稍后建立；旧实现误用route缓存代替当前生命周期binding。App已结束后，仅修numeric统计归属：消费正式`m2_binding`/`m2_adapter_retired`，业务sink仍独立验证这些身份/退休事件，不更改raw、authority或门槛。6项针对性CPU重测通过（1.944秒），新增pre-route、retire/rebind及伪造任务反例。

运行版numeric文件保留在`G/repro/numeric_review_runtime_version.py`，原`m2_independent_review.json`与supervisor结果不改；修正归约写入`R/postprocess_review_v2/`（550.765秒，transport.decode_passes=1）。这是一处明确后处理错误导致的必要第二遍新raw归约，不是追加原生运行、历史全流复核或重新签发旧成功。

修正后`integrity_verified=true, semantic_verified=true, verified=true, complete=false, errors=[]`；scene_verified和zero_forbidden_writes均true，numeric `independently_recomputed=true, prefix_verified=true, complete=false`。结论明确为`INDEPENDENT_SEMANTICS=PREFIX_ONLY, PHYSICAL_STOP=STOP_UNCONFIRMED`。业务独立确认tasks=[1,2]、retirements=2、terminal_acks=0；其`failed_runtime=false`是该业务sink的事件投影字段，不覆盖`result.json`中的真实角向执行首错。新处置的208次偏离、首次原值、最大值全部独立复算一致，未信任runtime的passed/exceeded标志。本次handoff复核errors为空，未复现前轮failure/failed-closeout先后错误；没有更改其原判定/顺序逻辑，也不改写历史错误。

进程与停止分列：监督`all_owned_processes_exited=true, all_processes_natural_exit=true, forced_termination_any=false, remaining_owned_pids=[]`，资源PASS；runtime `stopped_event_observed=false`，source私有清理`NOT_EXECUTED`（缺STOPPED回调上下文），`simulation_stop_status=FAIL`。外层timeline stop返回/外层事件不等于runtime source停止完整证明；原关闭/记录顺序问题没有修正。

## 观看与媒体边界

最直接观看`R/observation_media/integrated_demo_display.mp4`：约56.43秒，包含0–50.4167秒近似1×实际前缀和6秒真实结果页，不是完整四任务录像。原片`viewport_sampled.mp4`为3026帧/302.6秒，墙钟跨度3126.501秒；帧索引和原片保留。展示按请求仿真时钟映射，无插值/补动作，最大请求间隔0.025秒；异步曝光的精确时刻未知，不能称精确连续1×采样。录制器reported dropped=0，不代表无任何观察空隙。

```powershell
Start-Process -FilePath 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261112_cr12_fixed5s_handoff_gui_d337ac24\attempt_01\observation_media\integrated_demo_display.mp4'
```

原片和展示片全量解码均exit0、无解码警告；人工抽看0/20/30/39/49/52秒实际帧，机器人/目标可见，无明显裁切或意外换机位，未逐帧审阅全部动作。全3026帧相机路径、view及projection各唯一。29.55秒t2采集、29.82秒t2交付后接t3；37.76秒t1采集、38.02秒接t0；37.70–50.42秒可看t3换姿，结尾结果页给出角FD首错。图像插图只在本次实际采集后出现，不拼接旧片。

后续仅交用户/GPT审阅新角FD阻断及既有停止/记录问题，不自行实施或再跑。完整demo仍缺t0/t3完成与图像；旧正常四任务和Phase B关闭结论保持。

## 辅助证据

`G/R`均为上述本机路径缩写，logs受忽略规则影响，不暗示新checkout自带。

| 结论/检查 | 文件 | 字段/作用与限制 |
|---|---|---|
| 运行前29项CPU、正式输入 | `G/repro/cpu_observation.json`、`.txt`；`R/preflight.json` | 当前真实输入/版本绑定；无旧PASS改hash |
| 新处置真实统计与首错 | `R/result.json` | runtime.root_linear_fd_diagnostics、first_failure；接受样本与拒绝样本分开 |
| 原独立归约/修正归约 | `R/m2_independent_review.json`；`R/postprocess_review_v2/m2_independent_review.json` | 原错误保留，修正版独立数值重算；运行/后处理源码区分 |
| 归属修正与回归 | `G/repro/review_after_attribution_fix.py`、`cpu_reviewer_fix.txt` | 有依据的同raw第二遍，原输出不覆盖；6项CPU |
| 小型任务对应表 | `R/demo_task_capture_summary.json`，`G/repro/summarize_demo.py` | 原PNG/metadata、实际q和事件，非曝光精确姿态 |
| 小型FD/关闭归约 | `R/fd_and_closeout_summary_v2.json`，`G/repro/summarize_fd_result.py` | 修正原导出漏解包；初版null字段导出保留，不能当缺失证据 |
| 角首错直接样本 | `R/angular_failure_actual_pair.json`，`G/repro/extract_angular_failure_pair.py` | 依据已有byte定位仅读约2MB直接片段，保存6051/6052两实际样本；不评估/放宽角门 |
| 原媒体与视觉检查 | `R/observation_media/frames.jsonl`、`display_timing.json`、`decode_review.json`、`visual_review.json` | 同一次运行、实际帧和解码/抽看范围 |
| 原退出/资源 | `R/supervisor_result.json`、`R/entry_trace.jsonl`、`G/observation_summary.json` | 原exit1、资源PASS与source停止FAIL分列 |
