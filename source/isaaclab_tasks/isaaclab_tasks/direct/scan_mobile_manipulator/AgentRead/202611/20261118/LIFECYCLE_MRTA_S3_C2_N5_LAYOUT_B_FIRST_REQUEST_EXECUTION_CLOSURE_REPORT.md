# S3-C2-N5 — Layout-B 三机器人首请求执行闭环验证

状态：**S3_C2_N5_NATIVE_FIRST_REQUESTS_BLOCKED / AWAITING_GPT_REVIEW**。CPU63/63通过；唯一App在Physics905因r0运输端点yaw gain检查停止。三请求完成0/3、N50完成0/50；完整D12/Reward/Collector各75。独立审阅verified=true、complete=false，不宣称三机器人首请求闭环通过。

## 1. 起点与授权范围

N4 H24 已完成，本轮不重跑 H24，不补写 N4 报告。沿用实际 E1/M3/N50、capacity M_max=10/N_max=300、Layout-B、component_mesh_jittered_n50 原始任务及已接受坐标注册/Camera mount。

本轮仅验证 r0→t0、r1→t1、r2→t2 三项已有首请求授权。仍经原 Actor→codec→Resolver→Authority→binding→执行链；不强制 Claim。49 个几何候选 Pair、101 个未判定 Pair 的原解释不变；另外 147 个 Pair 不因本轮未授权而成为能力失败。三项请求闭环不等于 N50 SUCCESS。

最多 1 次 App，构造失败也消耗额度。原固定 5s 等待、关闭、Physical Stop 和运动/成像判据保持；首错停止，无重试，无训练/optimizer/checkpoint/C3，无 Git 写操作。

起始 branch=main，HEAD=c7758f9ae77ca65bfb2474b91d2a09da0eae99d9，index 为空，工作树已有 83 条修改/未跟踪记录。基线保存为本轮 `repro/baseline.json`，历史 N2/N3/N4 123 个文件已留 SHA 用于结束核对。

## 2. 本轮修改及必要性

以下均为相对于任务开始状态的增量；不能把当前整个 git diff 误算为 N5 修改。

| 文件（scripts/environments/ 下，除另注明） | 本轮必要变化 |
|---|---|
| `_cr12_layout_b_scenario.py` | 新 first_requests_v1 身份；按三条初始路线和原后续阶段推导有限并行预算。原 H24 分支保留。 |
| `configs/cr12_layout_b_m3n50_first_requests_v1.json`（新） | 仅由旧配置版本化 scenario_id 与业务 H=9972；布局、50 任务和 Pair 证据不改。旧 JSON 原字节保留。 |
| `_cr12_layout_b_profile.py` | 原合同接受明确 scenario，Collector/H/source/Physics 资源跟随新身份。 |
| `_cr12_layout_b_collection.py` | 原 ledger 与 BoundedHistoryCollector 容量取合同槽数，N4 仍 2，N5 为 831；无更新和新分段框架。 |
| `_cr12_demo_spec.py`、`_cr12_shared_task_scenario.py` | 复用原选择及 canonical identity 重建，识别新配置。 |
| `_cr12_gui_preparation.py`、`_cr12_integrated_demo_supervision.py` | 新 selection 接入原冻结/校验机制。 |
| `run_cr12_shared_speed_margin.py`、`run_cr12_layout_b_probe.py` | 原入口从冻结 preflight 取得 Layout-B selection，不建立平行 Runtime。 |
| `supervise_cr12_shared_speed_margin.py`、`supervise_cr12_carrier_poisson_reference.py` | 原 Supervisor 选择新合同，仍使用同一 Layout-B entry。 |
| `_cr12_multi_robot_runtime.py`、`_cr12_arm_positioning_contract.py` | 活跃控制 receipt 传播 actual_scene，并据此校验 r2 身份及原 joint 资源预算；修复原固定 M2 索引，不改变数值阈值。 |
| `_cr12_multi_robot_business_review.py` | 原业务审阅使用当前 scenario 对应的 H/Collector 合同。 |
| `_cr12_multi_robot_numeric_review.py` | 仅 N5 按三个声明的首请求检查完整 route coverage；保留原各项 native/control/feedback 检查，其他身份原 coverage 不变。 |
| `_cr12_multi_robot_review.py` | 分开呈现 FIRST_REQUEST_EXECUTION 与 N50_EPISODE；有限 Probe 完成和请求完成分别判断。 |
| `source/isaaclab_tasks/test/test_cr12_layout_b_integration.py` | 既有 fixture 可传 scenario 并保留原默认。 |
| `source/isaaclab_tasks/test/test_cr12_layout_b_first_requests.py`（新） | 版本、预算、831 次原生产链提交、三请求退役后 NO_CLAIM、exactly-once reward、末槽 TIME_LIMIT 和原业务审阅。 |
| `source/isaaclab_tasks/test/test_cr12_layout_b_active_receipts.py`（新） | 原 r2 Arm Adapter/写入端口与 Runtime receipt 的合成阶段身份测试。 |

没有新增请求额度执行门控。生产链 CPU 测试显示，首请求完成后原 action mask/Resolver 自然产生合法 NO_CLAIM，不创建新请求再靠 Host 额度报错。活跃 receipt 测试中的保持/OFF/idle 阶段上下文是明确标注的合成值，只验证调用/身份，不能证明 Native 到位或真实保持。

## 3. 三请求预算、Collector 与内存

`repro/route_budget_inputs.json` 用原 compile_trajectory 对实际配置的 float32 初始位姿及原站位做 CPU 计划重建，原速度/时间律未改：

| 请求 | 原计划距离 m | target 数（含末端重复） | 加原 120 步到站观察 | 资源 target cap |
|---|---:|---:|---:|---:|
| r0→t0 | 0.111230568955 | 903 | 1023 | 903 |
| r1→t1 | 0.179665279314 | 903 | 1023 | 903 |
| r2→t2 | 2.175652892543 | 5868 | 5988 | 5870 |

cap 使用原起点位置/yaw 容差 .0005 m/.001 rad 计算资源余量，没有新设执行阈值。NATIVE_DT=0.008333333767950535，planning_v_max=0.08346660252462093 保持。

原 positioning_limit=3120；原完整 request 预算已包含定位、保持/采集/OFF 与完成边界尾部，request_limit(PROFILE, True)=3972，不能再次把 positioning 重复加进去。各机资源上界为 `[903+120+3972, 903+120+3972, 5870+120+3972]`=`[4995,4995,9962]`。共享 World 并行取 max，不串行相加；向上对齐 D12 得 **H=9972、K=831**。

初始化上限 4、业务 H=9972、source cap=9976、三机 source row cap=29928、总 Physics cap=9980（初始化 4 + 业务 9972 + drain 4）分别保存。实际计数要按运行日志另列，不把资源上限当成实际执行。

本轮无适用的提前行政结束新机制；三请求完成后原合法 idle/NO_CLAIM 推进到固定 H，末完整槽才 TIME_LIMIT/Horizon ACK，不伪造 N50 SUCCESS，不做 reset。所有完整 D12 都提交原 ledger 和 Collector，无静默丢弃、无训练释放内存。831 是本次有限 Probe 存储容量，正式训练 K 未定版。

内存测量来自原 Collector 实际分配和两个生产路径合成历史槽：Actor/Critic 缓冲 Tensor storage 共 66,653,907 bytes；两槽 dataclass/container/Torch storage 去重后线性外推 831 槽约 1,208,363,333 bytes。测量时 Python RSS≈1.54 GB，系统可用≈16.81 GB，E 盘可用≈80.77 GB。估算未覆盖任意 Authority 对象图、Native USD/PhysX/render、全部进程开销及 raw 日志，不作新增准入阈值。详见 `repro/budget_memory.json`。

业务资源变化与原墙钟/等待/关闭预算区分：原 task execution、PLAY/owned-tree/closing、fixed-5s 保持不变；若墙钟先到，只能按原规则停止，不能延长追求完成。

## 4. 最终源码对应 CPU 验证

最终 11 组、63/63 PASS，0 failure/error/skip，App/Physics/Native/CUDA 操作均 0。关联 236 个源码文件测试前后 SHA 一致。`repro/cpu_observation.json` 记录完整 suites、原始日志和 source_sha256；registered 文件只保证当前字节/AST 绑定，未声称执行全部历史测试。

| 测试模块 | 用例 | 结果 |
| `test_cr12_layout_b_active_receipts` | 1 | PASS |
| `test_cr12_layout_b_integration` | 4 | PASS |
| `test_cr12_layout_b_review_adaptation` | 9 | PASS |
| `test_cr12_horizon_last_slot` | 6 | PASS |
| `test_cr12_arm_positioning_contract` | 7 | PASS |
| `test_cr12_multi_robot_numeric_review` | 4 | PASS |
| `test_cr12_multi_robot_bridge` | 12 | PASS |
| `test_cr12_multi_robot_review` | 2 | PASS |
| `test_cr12_multi_robot_handoff_review` | 7 | PASS |
| `test_cr12_layout_b_first_requests` | 2 | PASS |
| `test_cr12_shared_speed_margin_review` | 9 | PASS |

831 槽用例使用原 Bridge、bounded actors、Resolver/Authority、Camera FSM、completion guard/receipt/retirement、reward ledger 和 Collector。三次合成完成依次 r2/r0/r1 后仍保留 N50，余 47 项未完成，直到 H 才 TIME_LIMIT/ACK1；bind/Complete/retire 各3、无第二请求，reward 总和=3−0.0004×831，transition key 无重复，末槽 next_decision=None，reset/update0。原 BusinessCameraSink 重放通过。

r2 原 Arm Adapter 合成边界上实际通过定位接管及两个 target writer 端口；原 Runtime receipt 路径验证 ARM_POSITIONING/HOLD_CAPTURE/HOLD_OFF/COMPLETION_BLOCK_HOLD/IDLE_MAINTENANCE 身份，拒绝错误 robot/scene/generation/checks/clock，保留旧 M2 默认。它不等于真实定位、保持或成像。

开发过程曾因测试流缺少 m2_source_boundary 导致一次测试错误；只补齐 fixture 原事件投影后重测，最后全部相关修改后执行上述最终回归。失败日志保留，未以修改生产判据使其通过。

## 5. 唯一 Native 尝试：命令和冻结身份

本轮 run-group（仓库根相对路径）：
`logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_n5_layout_b/`

唯一 attempt：`attempt_01/`。`--prepare` 只生成文件，返回 process_created=false；随后实际调用一次：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/supervise_cr12_shared_speed_margin.py --scenario layout-b-m3n50-first-requests --run-group E:\Project\IsaacLab_HARL\logs\scan_assignment\20261118_cr12_fixed5s_handoff_s3_c2_n5_layout_b --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5 --attempt 1
```

child 仍 `run_cr12_layout_b_probe.py`，device=cpu、enable_cameras，原 D3D12/UI 后端；完整 argv 在 `attempt_01/command.json`，启动前预算和命令在 `repro/native_launch.json`。原 private pre-App SHA 与 N4 一致：`8bfc571cb3a4501897f2b2bf9f4a40e53862d5eadca77326c91bd32013f70468`。原 asset 与 installed model source SHA 实际核对一致，无依赖修改。

原 N4 frozen profile 用当前代码精确重建；未覆盖旧配置。N5 direct/source/config 身份在 `attempt_01/preflight.json` 和 `repro/preparation_identity.json`。运行中不改源码/配置/依赖。实际 Native 数量、首错、关闭和历史保护结果见下节。

## 6. 逐机器人、逐请求实际证据

原 bounded Actor 首块实际 raw/decoded/effective 均为 `[[0,1,2]]`，Authority 建立三项 binding；没有人为替换 Actor 输出。run_instance_id 为 `20261118_cr12_fixed5s_handoff_s3_c2_n5_layout_b_attempt_01`；三项 binding 的 env=0、episode_generation=0、claim_token=0、source_store_version=1、committed_store_version=2。goal/capture identity 各以 `_e0_r{r}_t{t}_claim0_goal/capture` 结尾，彼此独立。

| 证据阶段 | r0→t0 | r1→t1 | r2→t2 |
|---|---|---|---|
| Actor→Resolver→Authority/Claim/binding | 观察到 | 观察到 | 观察到 |
| 实际 route target 写入/返回 | 903/903 | 903/903 | 903/903 |
| 已接纳 ROUTE interval | 902 | 902 | 902 |
| 失败时当前已采集源 Physics | 905 | 905 | 905 |
| 失败时真实阶段 | ROUTE | ROUTE | ROUTE |
| 原端点/到站观察闭环 | 第903步端点 yaw gain 拒绝；120步观察未开始 | 同一回调被r0首错中止，不能宣称其第903步检查通过 | 路线尚未完成，同一回调中止 |
| 机械臂定位/hold/到位 | NOT_OBSERVED | NOT_OBSERVED | NOT_OBSERVED |
| Camera 初始化 | 观察到独立 Camera/product | 观察到独立 Camera/product | 观察到独立 Camera/product |
| 实际 fresh RGBA、请求 Camera OFF | NOT_OBSERVED | NOT_OBSERVED | NOT_OBSERVED |
| Authority Complete / completion receipt | 0 / 0 | 0 / 0 | 0 / 0 |
| Camera / adapter 请求退役 | 0 / 0 | 0 / 0 | 0 / 0 |
| 首请求闭环 | NOT_ESTABLISHED | NOT_ESTABLISHED | NOT_ESTABLISHED |

各机器人 arm transactions、position/velocity target writes、graphics query 均0，task_history 为空。r1/r2 最后 source_valid=false 是共同回调在 r0 检查时中止后的未接纳状态，不能归因为它们各自出现了同一物理错误。

原 CSV SHA=`f18ee898395e872037e93ff80659e6d480dc89b92460aee8da42bcbb7e2351eb`，taskset SHA=`5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e`。原语义仍是 `virtual_scanner_look_at_pose_in_source_world`；沿用已接受 registration 将其作为成像目标，T_WF/T_VC=I，再以实际旧 mount 推导内部 Scanner 目标。这里没有重新宣称 CSV 原本就是物理 CR12 Camera pose。

逐任务内部目标及站位来自原配置/原转换，完整 world_goal 4×4、base_goal_xyzyaw、request_sha256 和 source_ref 见 `repro/endpoint_evidence.json.first_request_inputs`，对应 raw 的 m2_route_begin。目标摘要：

| 请求 | 实际内部目标 SHA256 | 站位 [x,y,z,yaw] |
| r0→t0 | `d525e44d3dfd839fd19b73130e1df1c1d42f6a5e7c5f5a400ca095cb0878f702` | `[4.723100629996995, -0.5461165924427409, 0.053, 3.141592653589793]` |
| r1→t1 | `a5aea9ae01f07bba12796e2b9e144ca0cde1e6b6b6f23fc991d2d000eea7d006` | `[-4.741850900996994, 0.09404016788274079, 0.053, 0.0]` |
| r2→t2 | `235fa36b61e7b715cbc800f22a46ce12c93a11dd5393821bcc374e3e7e3729b7` | `[1.9113251852427413, 2.7696741389969946, 0.053, -1.570796326794897]` |

站位来源保持原配置各 `tasks[t].station_source`：历史 M2 局部 EE 几何来源和已接受 Layout-B 几何余量，不是本轮新增 IK 或能力资格。本轮的相机路径/独立 native namespace 由 preflight fixture 与原 raw 初始化共同关联，资产文件存在本身不作运行证据。

## 7. 实际图像与 Capture 绑定

本次 `multi_robot.artifacts=[]`，三机 graphics_queries=0；没有实际任务 Capture 图像可交付，不能拿初始化 render product、空目录、旧图像或示意图充作本轮 fresh RGBA。三项 binding 中存在 capture_id 只证明请求身份已分配，不证明采集发生。没有 Camera OFF→Complete→receipt→retirement 的请求闭环。

## 8. D12、Reward、Collector 与确认数量

实际 Physics=905=初始化2+业务测量903，无 drain Physics；Bridge 接纳业务 interval=902，完成75个D12（900 interval），另有2个未成槽的已接纳 interval。第903个测量 interval 在源检查中失败，未再提交完整 D12。三机各902个已接纳 ROUTE interval，不能把原生已采集源或已返回 target 数当作接纳数。

| 项目 | 实际 |
|---|---:|
| 完整 D12 / Authority finalize | 75 / 75 |
| 原 reward ledger receipt / Collector commit | 75 / 75 |
| Collector 容量 / 已提交 | 831 / 75 |
| Claim batch / bindings | 1 / 3 |
| Complete / completion receipt | 0 / 0 |
| Camera 请求退役 / adapter 请求退役 | 0 / 0 |
| Horizon ACK / SUCCESS terminal ACK | 0 / 0 |
| reset / optimizer update | 0 / 0 |

团队奖励仍为 `DeltaCompleted - 0.004*elapsed_steps/120`。75个完整槽均无 Complete、elapsed_steps=12，应且须各为−0.0004，合计−0.03；由原 BusinessCameraSink 检查实际 Collector reward、slot、transition_key 与 D12 outcome 的一致性。各槽的源起止、Ak identity、Authority receipt/transition identity 保存在 `probe_result.json.multi_robot.business.blocks`，机器可读摘要 `repro/n5_evidence.json.slots` 已保留75行关联；不把三个机器人各算一次团队奖励，不为未完成的第76块生成 reward/commit。

最终独立审阅及去重结论见第10节。原通用 wrapper 的 `measured_intervals=0` 字段保留；本报告实际业务测量数使用 `physics.measurement_completed=903`，并与 Bridge counts 和 raw 源边界分别对照，不能将该 legacy 字段误作“未执行物理”。

## 9. Probe 停止与 N50 Episode 状态

未到 H9972；固定 Horizon 没有到达，未伪造 TIME_LIMIT、terminal ACK 或 N50 SUCCESS。最后完整 D12 结束于 Physics902，最后接纳业务源为904，失败源为905。最后完整 outcome 的 terminated/truncated 均false、完成数0；ownership仍为 t0/t1/t2分别由r0/r1/r2持有，其余47项未分配，总计50项均未完成。

这是既有 Runtime 源检查首错引起的本次 Probe 中断，不是新定义的机器人故障或不可恢复 Episode 失败。不能把其余两个请求的中止写成各自能力失败，也不能把 Probe 单请求授权固化为正式静态可行性。

## 10. 原始结果、独立审阅和关闭

本轮唯一 App 已使用1/1。目标运行起止：2026-11-18 20:47:37.519—21:29:28.369（Asia/Shanghai），owned attempt elapsed=2510.859s。停止源为实际端点检查，不是资源额度或墙钟耗尽。目标 exit=0；原 Supervisor 完成审阅后 exit=1，classification=`BOUNDED_ATTEMPT_CLOSED`、candidate_stop_required=true；这是失败尝试已关闭，不是业务成功，也不是另一次 App。

原 result status仍为 `PROBE_FINISHED_PENDING_CLOSEOUT`、entry classification=`M2N4_INTEGRATED_DEMO_PREFIX_ONLY`；这些 legacy 标签/快照原样保留，实际维度按冻结 identity 与 raw 明确为 E1/M3/N50。

原完整独立审阅：`verified=true`、`complete=false`、`errors=[]`，scope=`BOUNDED_PROBE_PREFIX`。RAW_PREFIX、SCENE、CAMERA_INITIALIZATION、D12、REWARD_COLLECTOR均PASS；INDEPENDENT_SEMANTICS=PREFIX_ONLY，RUNTIME=FAILED，TERMINAL=NOT_OBSERVED，FIRST_REQUEST_EXECUTION=NOT_ESTABLISHED，N50_EPISODE=INCOMPLETE。

原 numeric sink 对已记录接纳前缀核对通过（verified=true、complete=false），source_boundaries=905，三机slot_source_checks各904、route_rows各902。它不把未通过的末源或未发生的后续阶段补成通过。原业务 sink verified=true，75个完整槽与75个Collector逐槽绑定，transition key无重复；实际reward核对原公式，合计−0.03，update_count=0。最终摘要另保存75个Authority/source关联行和boundary_tail中精确定位的Collector原始记录样本，未进行第二次全量JSON重放。

原 raw共160743行、816453231 bytes，单次完整decode_passes=1，审阅耗时1011.703s；SHA256=`960ac10ddc824c086f141ff994c52aef455dd4925a1b50f05db186a104e2dd8b`。额外端点分析仅使用已声明的头/尾有限窗口和具体byte引用；原文件没有改写。

| 关闭事实 | 实际结果及范围 |
|---|---|
| timeline.stop 请求/返回 | 均观察到 |
| STOPPED | 观察到，但Camera清理资格检查时尚未观察到 |
| Camera SDK release | NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE；actual_attempted=false，原因ORIGINAL_MAIN_CLEANUP_CONTEXT_REQUIRED |
| source cleanup | OBSERVED，保留原STOPPED上下文证据 |
| App.close 调用 | 观察到；app_close_begin在elapsed2508.531s |
| App.close 返回 | NOT_OBSERVED |
| 目标/Conda退出 | 0 / 0，owned残留=[]，all_owned_processes_exited=true |
| Supervisor退出 | 1；完成失败尝试关闭与审阅后停止 |
| 强制终止/超时 | forced_termination_any=false；timed_out=false |
| Supervisor role-aware资源退出 | resource_closeout_pass=true，核心/辅助/未知所属进程退出和零残留这一口径通过 |
| 独立原生资源关闭层 | RESOURCE_CLOSEOUT=NOT_ESTABLISHED，CAMERA_RELEASE=NOT_EXECUTED |
| Physical Stop | STOP_UNCONFIRMED |

两项资源字段是不同消费者的不同范围：`_cr12_role_aware_closeout.py` 的resource_ok核对进程角色、退出和零残留；原独立Physics/Camera关闭层还需要对应Camera释放等执行证据。因此保留二者，不能把Supervisor的true解释为Camera已经释放、App.close已返回或物理停止已证实。Camera清理检查时stopped_observed=false等资格未成立，后到STOPPED不回补其未执行事实。

## 11. 首错、未观察与未决事项

原 `first_failure`：`NATIVE_SOURCE_CONSISTENCY_FAILED` / `sequential_legacy_callback` / `ReferenceFailure`；Physics905，精确关联 r0/t0、ROUTE/MOVE、request ordinal1，当前 mounted_native_sample sequence160717，前一源160540，m2_route_begin sequence472；target_index902 的原写入/返回为 sequence160581/160582。

原错误：`agv_yaw_gain=-1.2339647293257376`，原区间 `[0.9,1.1]`。原 source 检查直接拒绝，本轮没有降低/跳过它，没有修改后重跑。

有限 raw 头/尾窗口保留精确 byte offset、journal sequence、line SHA，使用原 endpoint_metrics 离线重算，复现相同且唯一的 endpoint failure：

- 实际原生 route plan yaw denominator=`1.5425015931214148e-08 rad`；AGV yaw numerator=`-1.9033925608405855e-08 rad`，比值为上述负数。
- carrier yaw gain=`1.0000000079393556`；AGV translation gain=`0.9999959053239099`。
- carrier endpoint position/rotation error均0；AGV横向偏差约`9.44e-7 m`，原上限`5e-5 m`。
- 原绝对站位位置误差=`1.2391694070871862e-06 m`（上限`.0005 m`），姿态误差=`1.1016533928597348e-07 rad`（上限`.001 rad`），该检查通过。

源码 `_cr12_task_station_planar_contract.py:endpoint_metrics` 对 yaw 使用精确 `denominator!=0`，general_station 只跳过严格零分量。本次名义无转向路线的实际浮点初始源使计划 yaw 出现约1.5e-8非零分母。这些证据支持“小分母比值对该路线不稳健”的解释，不支持宣称机器人发生大角度反向运动；仍保留原判据失败事实，未把离线重算的部分通过补成 Native 到站通过。

CPU 预算重建用了配置的 float32 初始位姿，得到名义零 yaw；真实 Native 初始源存在上述细小差异。这是本轮 CPU 没有覆盖的实际端点情形。r2定位/hold/采集路径本轮仅有 CPU 接口验证，尚未获得 Native 后续阶段证据。

## 12. Git 与历史保护

最终检查：`git diff --check`与`git diff --cached --check`均exit0；branch/HEAD未变，index仍为空，未执行任何Git写操作。最终按与基线一致的`--untracked-files=all`枚举88条状态（起点83条）；新增/修改范围均在本轮声明内，没有意外路径。

最终CPU的236个关联源码SHA以及本次冻结direct_input SHA均未改变；N2/N3/N4的123个历史文件SHA全部保持。TASK_PROGRESS/REPORT_INDEX仅前置本轮条目，标记后历史正文按原字节保留，两项校验均true。N4 H24配置、原identity及原失败/成功记录没有改写。

保护脚本初次使用默认untracked目录折叠口径，误将日期目录列为新路径；改用启动基线同一枚举口径后核对通过。此为检查工具表示修正，没有删除/忽略任何路径，记录在`repro/preservation_check.json.verification_tool_adjustment`。

本轮所有运行原始记录、必要端点复算/预算/汇总脚本仍在现有被忽略的`logs/scan_assignment`下，仅本机可取；新配置、测试和正式报告留在工作树，未暂存/提交。未修改安装依赖。

## 13. 下一步建议与停止边界

建议先由 GPT 审阅本次原始首错与端点指标适用性：名义平移/无转向任务应如何区分未命令的 yaw 分量与真实转向传播检查，如何继续保留绝对位姿、站位、速度/接触/运输检查；需要有依据的定义修正，而非为负比值叠加豁免或随意提高阈值。后续若获授权，可使用这次真实初始源/失败源做定向 CPU 回归，再决定新的 Native 尝试。

同时保留失败关闭中 Camera release 的原上下文未就绪事实，与后到 STOPPED/source cleanup 分开审阅，不自行实现新的 Shutdown Manager。墙钟推进耗时是非阻断观察，本次停止由端点检查触发，并非预算到期；后续需要评估它对既有墙钟资源的影响，不据此自动放宽原预算。

本轮 App1/1 已消耗；不启动第二次 App，不修改失败后的生产代码，不进入 C3，不执行 Git 写操作。完成报告与导航后停止，等待 GPT 审阅。

辅助证据（下列 `G/` 为本轮 run-group；logs 全目录现有忽略规则下仅本机可取，不暗示 fresh checkout 自带）：

| 结论/检查 | 文件位置 | 关键字段/定位 | 用途及限制 |
|---|---|---|---|
| 唯一启动及冻结输入 | `G/repro/native_launch.json`；`G/attempt_01/command.json`、`preflight.json` | argv、actual/capacity、source/config SHA | 启动前资源和源码绑定 |
| CPU与预算 | `G/repro/cpu_observation.json`、`budget_memory.json`、`route_budget_inputs.json` | 63 tests、H9972/K831、原route计划 | 合成接口和资源估算，不是Native通过 |
| 原始运行及首错 | `G/attempt_01/probe_trace.jsonl`、`probe_result.json`、`result.json` | Physics905、r0首错、counts、closeout | 原记录不改 |
| 独立单次完整审阅 | `G/attempt_01/m2_independent_review.json` | result/layers、transport hash/decode_passes | 按当前Probe范围，不套用旧四任务或全部50项成功 |
| 真实端点离线复算 | `G/repro/endpoint_evidence.json`、`extract_endpoint.py` | raw窗口/精确refs、原endpoint输出 | 不创建App、不产生运行时接纳 |
| 数量关联与保护 | `G/repro/n5_evidence.json`、`preservation_check.json` | 75槽、逐机、历史/index/source核对 | 汇总入口，原日志仍为事实来源 |
