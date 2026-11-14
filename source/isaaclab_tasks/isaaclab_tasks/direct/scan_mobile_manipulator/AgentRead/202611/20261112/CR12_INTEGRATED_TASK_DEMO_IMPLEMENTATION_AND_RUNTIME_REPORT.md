# CR12 integrated task demo：局部实施与唯一一次原生观察

日期：2026-11-12。实际分支/HEAD 为 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，保留已有未提交工作，无 Git 写操作。设计依据：[已审阅候选](CR12_INTEGRATED_TASK_DEMO_SCENARIO_PLAN.md)。本轮 App **1/1 已用并退出，没有补跑**。

**交付为部分结果，完整 demo 未成功。** 独立新场景、局部参考/几何/预算接线已实施；正式 nearest 认领 r0→t1、r1→t2，录像记录两机移动。r1 到站、完成停车观察后，首个任务 IK 参考编译被本轮新增的过严残差判据拒绝。没有定位动作、真实扫描图、Complete 或下一任务。旧正常四任务成功、Phase B CLOSED 不受本次新场景失败影响。

## 1. 直接观看与真实覆盖

以下路径均相对仓库根 `E:\Project\IsaacLab_HARL`：

- `G = logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_071dd25f`
- `R = G/attempt_01`
- `M = R/observation_media`
- `I = logs/scan_assignment/20261112_cr12_integrated_demo_implementation`

推荐打开 **`M/integrated_demo_display_reviewed.mp4`**：约14.53秒，其中约8.52秒是真实移动前缀按请求仿真时钟近似1×重定时，末尾6秒是实际失败/进程退出结果页，不冒充现场画面。原片 **`M/viewport_sampled.mp4`** 保留，1280×720、512帧、51.2秒；原片10fps是墙钟抽样的播放速率，不是仿真实时速度。

```powershell
Start-Process -FilePath 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261112_cr12_fixed5s_handoff_gui_071dd25f\attempt_01\observation_media\integrated_demo_display_reviewed.mp4'
```

| 展示片位置/请求仿真时刻 | 实际内容及限制 |
|---|---|
| 0–0.02秒 | 初始画面，0.008333秒正式绑定 r0/t1、r1/t2；0.016667秒开始两条实际路线 |
| 0.02–7.54秒 | 两底座移动；四块固定靶面及 Scanner 目标/方向使用当帧实际 view/projection 投影标注 |
| 7.541667秒 | r1/t2 `m2_route_complete`，随后为停车 OBSERVE；不是 ARM_POSITIONING 或 Complete |
| 8.30–8.516667秒 | r1 在停车观察，r0 仍 ROUTE；最后一帧在首错之前 |
| 约8.53–14.53秒 | 结果页说明8.541667秒 IK 首错、Complete 0/4、退出和补充资源归约；未声称拍到关闭过程 |

原视频横跨434.435秒墙钟采样，513次请求、512帧编码，结束时尚有1个未完成捕获请求；记录 dropped=0 不等于所有请求均入片。512个请求时刻均递增，最大相邻间隔0.025秒；无插值、无运动补帧，墙钟慢执行被按仿真请求时钟折叠。请求时钟不等于精确曝光时刻。514个解码帧包含512真实帧和结果页的两个时间锚点。

全片解码退出0，采用1/120000解码输出时基后无告警，输入 PTS 严格递增。初次默认 null 输出产生的同 DTS 舍入告警保存在 `decode_checks.json`，没有改原片；`display_reviewed_decode.json` 记录明确时基的复核。已抽看0.1、4、8.3、10秒：两机、靶面可见，未严重裁切或意外换机位；底座变化可辨。机械臂未进入新参考动作，不能声称大幅换姿已被看到。部分靶面在该全景有遮挡，细部和材质观感留待用户查看；本轮不存在可供核查的扫描图。

## 2. 四任务目标—动作—采集对应

WORLD矩阵、原站位和静态靶面采用正式 JSON 完整精度，未从报告小数重建。名义关节解只用于候选来源，不下发为实际命令。

| 任务/目标内容 | 合法机器人 | 本次实际机器人与动作 | 原始采集 PNG | authority Complete |
|---|---|---|---|---|
| t0：红白斜纹，唯一固定 WORLD 共享目标 | r0、r1 | 未认领/未执行 | 无 | 否 |
| t1：蓝白竖纹 | r0 | 已认领、实际移动，首错时仍 ROUTE | 无 | 否 |
| t2：绿白横纹 | r1 | 已认领、903个路线目标、到站及120步停车观察；编译定位参考失败 | 无 | 否 |
| t3：黄白棋格 | r1 | 未认领/未执行 | 无 | 否 |

总计：2个有效绑定、1批Claim，**0个不同任务Complete、0 delivery/receipt、0 Camera退役、0 adapter退役、0 terminal ACK**。没有拍摄目标正确/非黑的证据，不把可见靶面当作相机 render product 已正常。旧B四张黑图没有被替换或重新标注成本次采集。

唯一 App 于本地12:22:06开始所属运行，12:29:50结束，所属运行耗时463.391秒；PLAY在所属时刻23.625秒。首错位于 physics/source 1025、仿真8.541667秒，`where=m2_main_service`，`operation=_begin_arm`，r1/t2，`PoseCheckError/SETUP: Demo WORLD goal IK did not converge`。没有向失败请求提交新定位命令。

## 3. 首错的实际原因与边界

从本次新 raw 的唯一全流归约中同时提取 r1/source1025 实际样本，未重放仿真。使用相同 FK、实际停车 base/q、同一 WORLD 目标和同一两个种子做纯CPU诊断：

| 项目 | 结果 |
|---|---|
| 实际停车 base 与名义站位差 | 位置约5.65e-7 m，角度约0.000123° |
| 两次 scipy 求解 | 均 `success=true`、`gtol termination`，26/22次函数求值 |
| 端点位置残差 | 约1.921e-7 m，即0.0001921 mm |
| 端点角度残差 | 约0.00001233° |
| 当前实现综合残差范数 | 约2.885e-7，大于新增 `1e-8` 接受值 |
| 邻近解 | 约q2=6.00011°、q3=3.99980°，其余近零；仅离线解，不是实际关节反馈 |

直接原因是 `_cr12_demo_reference.TaskJointArcReference.__init__` 将“数值端点一致性”写成了过严硬拒绝，报错文字也将“残差未达自定门槛”混写成“求解未收敛”。**这是本轮实现新增、没有从用户接受的2mm/0.25°实际到位合同得到依据的约束，不应作为合理新门槛继承。** 19个理想名义CPU前缀没有覆盖实际停车微差，不能证明该判据适用于原生数据；不能将本次失败解释为模型目标不可达、底层控制失败或 CPU 成功被原生“推翻”。

本轮首错后只做记录/离线处理，没有修改参考判据再试。下一步直接问题是审阅并修正该端点接受定义：区分位置与角度、复用既有任务到位与模型数值精度依据，保留实际反馈到位检查；不要把混合单位的1e-8推广为通用门限，也不要以放大运行时域、改目标、回零或逐tick重锚绕过。具体修订及任何新 App 由后续任务决定，本报告不新增准入或运行授权。

r1进入定位前实际关节为 `[0.002766, 0.049095, 0.123179, -0.015290, 0.127016, -0.004340]°`。这是停车时反馈，不是任务完成姿态；没有收图姿态或整段定位极值可报告。

## 4. 实施范围和保留的原合同

新增常规文件位于 `scripts/environments/`，运行时不导入 logs/repro：

| 局部能力 | 主要文件/连接 | 本次证据范围 |
|---|---|---|
| 显式场景选择和真实绑定 | `observe_cr12_shared_gui.py --scenario integrated-demo`、`_cr12_gui_preparation.py`、`_cr12_integrated_demo_profile.py`、`_cr12_integrated_demo_supervision.py`、`run_cr12_integrated_demo.py` | 新目录/私有配置、正式prepare和1次正式监督执行；旧裸命令默认baseline |
| 独立任务/表面 | `configs/cr12_shared_task_m2n4_integrated_demo_v1.json`、`_cr12_shared_task_scenario.py`、`_cr12_demo_spec.py`、`_cr12_demo_surfaces.py`、`_cr12_multi_robot_scene.py` | 候选完整矩阵/尺寸/图案保持，正式身份/hash单独注册；原JSON不变；表面真实出现在视口 |
| 任务参考与范围 | `_cr12_demo_reference.py`、`_cr12_multi_robot_control.py`、`_cr12_arm_positioning_session.py`、`_cr12_identifiable_translation_adapter.py`、`_cr12_pose_control.py` | actual q/base→邻近IK→20s quintic→FK→原DLS；clone/handoff相同initial_q trust；CPU成立，原生端点接受有上述阻断 |
| 几何/运输 | `_cr12_runtime_support.py`、`_cr12_mounted_transfer_scene.py`、`_cr12_transport_envelope_contract.py` | 新profile AABB重叠才调用已有OBB分离，保留2mm WORLD padding；固定包络upper-x=1.05、其余及20mm内余量不变；无新豁免 |
| 派生时域、Camera及生命周期传参 | `_cr12_demo_spec.py`、新profile、`_cr12_multi_robot_camera.py`、`_cr12_single_view_capture.py`及正式run/supervisor/contract传参 | 总定位26s含20s参考，3120步；不累加成46s；原Camera/OFF/W5/关闭保留 |
| 显示、事件、录像 | `_cr12_gui_observation.py`、`_cr12_gui_media.py`、`_cr12_demo_media.py`、`_cr12_multi_robot_runtime.py` | 同一实际视口，一次性机位/Camera Light；实际事件和每帧view/projection；离线叠加不进扫描图 |
| CPU与独立复核 | `source/isaaclab_tasks/test/test_cr12_integrated_demo.py`、`_cr12_multi_robot_numeric_review.py`及下节reviewer | 运行前19个方法PASS，含19理想接续前缀；运行后离线修复另记，不声称原生已跑修复版 |

正式JSON SHA256：`f8393d0b3c0b1a0d06637c386338adddda0252434181583569cf6ed402e09f2b`。与候选的主要差别是正式场景/profile身份；四个WORLD目标、靶面矩阵、.60×.42×.008m尺寸、原初态/站位/五对原样复用。静态靶面不跟随相机、不参与碰撞、无刚体/质量，哑光非发光；没有关闭原机器人碰撞。不因此宣称连续动力学无碰撞或无穿面。

预算在App前固定并记录于 `I/budget_before_app.json`：每请求增加2160定位步，最长单机3请求，业务14100+6480=20580步（171.5仿真秒）、D12=1715、source20584、physics20588；joint `[18573,19557]`、getter每类 `[39161,40145]`、getter总158612。行政运行按同业务比例派生 owned/cumulative18975s、PLAY18245s、active task7298s；closing60s、W5=5s及Camera/OFF原值保持。不是失败后追加额度，也不把本轮1次App写成所有未来手动观看总额度。

Camera Light 请求/读回均为 `camera`，`/rtx/useViewLightingMode=true`；两根机器人pre-init各apply/seal一次，物理snapshot一致，collision渲染叶隐藏、正确visual可见。机位一次性 eye `[5.5,-6.5,5]`、target `[.25,.2,1.75]`。真实 `startup.png` 和抽帧支持明亮可见；光照及可见性可能影响扫描图像，非旁观窗口专用。本次无真实图像，不能判断扫描质量或旧黑图根因已解决。

## 5. 归约、退出与未完成的关闭证据

必须分开看三个结果：

1. **执行失败**：上述IK首错，0/4，原 target/conda退出0不代表任务成功；supervisor/launcher退出1，保留原值。
2. **进程资源已退出**：41个所属身份全部自然退出、无强杀、无剩余PID；CORE 8、AUXILIARY 30、UNKNOWN 3均有持有句柄退出事实。离线绑定实际角色记录与本次冻结/command身份后 `derived_resource_closeout.json.result.resource_closeout_pass=true`，`advance_allowed=false`。
3. **source停止/清理链证据未通过**：外层 `simulation_stop_requested/returned/stopped_event_observed=true`，但 `runtime.stopped_event_observed=false`；`source_exit_cleanup.status=NOT_EXECUTED`，资格原因含 `SOURCE_STOPPED_NOT_OBSERVED`、callback上下文缺失。因此补充关闭结果仍 `simulation_stop_status=FAIL`。`app_close_started=true`、`app_close_returned=NOT_OBSERVED`。进程资源PASS不能抹掉该项，不宣称完整正常关闭链通过。未扩展底层关闭修复，也无遗留App。

原监督器在运行结束后、读取 raw 之前另报 `Administrative packet is for another owned attempt`：reviewer硬编码旧profile，非本次最先运行首错。按授权修复离线选择器后，对**本次新raw仅做一遍**全流校验/归约（552,524,013字节、128,177行、14.812s），同遍提取实际IK样本；`integrity_verified=true`，但 `verified=false/complete=false` 保留。

该遍定位到另两处新profile消费者漏接：handoff reviewer仍用旧PLAY12500/ACTIVE_TASK5000；numeric reviewer重建robot context漏传scenario，回落旧运输包络。已分别改为外部绑定的新profile额度及同一scene身份。只重读前197行、约0.76MB验证相关位置，handoff/native/numeric错误均为空；**没有再全流扫描，不把短前缀通过写成全段verified=true**。

原fallback outer未保留CORE的外部run绑定，第一次补充关闭摘要因此失败。随后用本次真实frozen/command、实际 `core_normal_exit_observed.run_identity` 和持有句柄记录构造独立派生上下文，重新归约小型退出材料，获得上述资源结果。原 `supervisor_result.json`、`review_error.json`、首次补充摘要、账本与退出码均未改写。

App关闭后只改离线消费者：`_cr12_multi_robot_supervision.py` profile校验、`_cr12_multi_robot_review.py` 场景选择及robot context、`_cr12_multi_robot_handoff_review.py` 额度选择、`_cr12_demo_media.py` 展示结果页/修订副本。它们不是本次已运行的原生源码版本；本次执行源码绑定仍以 `R/preflight.json`、`G/repro/cpu_observation.json` 为准。

## 6. 检查与使用边界

运行前CPU：19个方法（原GUI12+新增7）通过，约142.9秒；新增方法中19个任务接续前缀实际调用常规新增参考、原DLS/integrator/monitor，理想反馈，非原生。覆盖身份隔离、初始化profile/anchor、旧数值界、OBB正反例、固定包络、Camera/预算和媒体时间映射。早期mock/profile及行政tuple传参测试错误已在App前修正，失败记录保留。一次先行prepare-only目录 `..._f9db9df2` 未创建App；正式运行使用随后新建的 `..._071dd25f` 及当时当前源码/19项检查。

运行后：实际样本IK定向数学检查、197行reviewer前缀、既有小型进程退出归约、全部展示帧解码及四处抽看；身份隔离/媒体映射两个针对性CPU方法再次通过，离线改动语法、新导航链接与diff空白检查通过（仅Git行尾提示）。证据见 `I/postrun_checks.json`。结束前只读查询没有本次相关进程。未重跑历史raw、未修改正在运行的源码、未增加App、未修改控制器数学/资产/任务选择，不做H2/H3。

后续用户手动选择新demo的稳定命令如下。**该入口已实现，但当前保留本次IK判据缺陷，命令不承诺完整完成；本轮不执行第二次。** 每次手动调用新建独立group/private config，不复用本次冻结输入；旧裸命令默认baseline不变。

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario integrated-demo
```

用户可自由调整已有Viewport；主动结束仍在启动终端按Enter请求，等待所属进程退出/归约。本轮非主动停止，未新增键盘输入验证。当前需要讨论的是参考端点接受定义及失败后source停止回调/清理事实；不是继续扩大任务规模、重新验收旧闭环或补齐全部UNKNOWN。没有完整动作/采集结果时，以本报告部分证据收口。

## 辅助证据对应

| 结论/检查 | 仓库根相对位置（G/R/M/I见第1节） | 关键字段/限制 |
|---|---|---|
| 正式配置及完整矩阵 | `scripts/environments/configs/cr12_shared_task_m2n4_integrated_demo_v1.json` | 独立profile/hash；候选及旧JSON保留 |
| 运行前真实输入、CPU | `R/preflight.json`；`G/repro/cpu_observation.json/.txt`；`I/budget_before_app.json` | 19方法PASS、禁止原生导入检查；不证明原生动作 |
| 首错、显示、停止事实 | `R/result.json`；`R/console.log`；`R/entry_trace.jsonl` | first_failure、gui_initial_view/gui_display、source_exit_cleanup |
| 实际任务事件 | `R/demo_events.jsonl`；`R/evaluation_decisions.csv` | formal binding/route/failure；没有采集/Complete事件 |
| 实际IK样本及诊断 | `R/ik_failure_actual_source.json`、`R/ik_failure_cpu_diagnosis.json`；`I/repro/targeted_postrun.py` | 实际source1025；只CPU，不下发解 |
| 原始与补充归约 | `R/review_error.json`、`R/supplemental_independent_review.json`、`R/targeted_review_prefix_check.json` | 原错误保留；完整raw仅一遍；后续197行局部检查 |
| 退出与派生资源结论 | `R/supervisor_result.json`、`R/process_roles.jsonl`、`R/derived_resource_closeout.json` | 自然退出/资源PASS与simulation_stop FAIL分开 |
| 可读录像及时间映射 | `M/integrated_demo_display_reviewed.mp4`、`M/display_reviewed_timing.json`、`M/display_reviewed_frames.jsonl` | 近似1×请求仿真时间；无不存在的动作 |
| 原片及解码/抽看 | `M/viewport_sampled.mp4`、`M/frames.jsonl`、`M/startup.png`、`M/display_reviewed_decode.json`、`M/display_reviewed_*.png` | 原像素不改；没有真实扫描PNG |

