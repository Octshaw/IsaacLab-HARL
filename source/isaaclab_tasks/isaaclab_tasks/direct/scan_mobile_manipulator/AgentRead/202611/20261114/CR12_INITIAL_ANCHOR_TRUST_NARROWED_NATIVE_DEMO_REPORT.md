# CR12 新Initial-anchor Trust合同原生验证：Staggered四任务完整Demo

日期：2026-11-14。**本次唯一App实际4/4完成，独立复核verified=true、complete=true；新policy已原生执行。**

## 1. 结论及观看入口

nearest自然产生r0:t1→t0、r1:t2→t3。四个不同任务均取得真实RGBA/PNG、authority Complete、exact delivery、Camera retire和Adapter retire；87.716671仿真秒产生唯一terminal ACK。没有执行首错、人工结束或强杀。r1完成t3后按原IDLE保持28.7仿真秒，r0完成此前缺失的t0。

优先观看本机文件：

- [Camera-goal-only近似1×完整视频](E:/Project/IsaacLab_HARL/logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/observation_media/staggered_demo_camera_goal_only_1x.mp4)
- [本次四张真实采集对照页](E:/Project/IsaacLab_HARL/logs/scan_assignment/20261114_cr12_trust_narrowed_native_demo/four_actual_captures.png)

正文缩写（均以仓库根为基准）：

```text
G = logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb
R = G/attempt_01
D = logs/scan_assignment/20261114_cr12_trust_narrowed_native_demo
```

本次满足已限定的同场景四任务业务与可回看demo目标。STOPPED、私有source cleanup及所属进程资源均有本次正向证据；App close调用返回仍未观察，通用review中的固定PHYSICAL_STOP标签仍为STOP_UNCONFIRMED，详见§6，不能用总PASS覆盖。完整动作逐段人工审看仍交给用户；本次不是全工作空间、长时稳定性或实物机器人验证。

## 2. 当前版本、冻结合同及唯一启动

实际`main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，使用当前含既有未提交修改的工作树。本轮未修改生产源码、配置、控制数学、守卫、Camera、布局、预算或显示风格；未执行Git写操作，暂存区为空，保留全部既有工作。

| 身份 | 本次实际冻结值 |
|---|---|
| scenario | `cr12_shared_task_m2n4_staggered_multidirection_v1` |
| scenario文件SHA256 | `74cc14b45f956e8105515e3cf6526626fdcd684d4c8c51c42519482cba8910d3` |
| execution contract SHA256 | `e8d80317cebfea57b3d6be472bfc67247a3146de570a7078be0065a665075f27` |
| control revision | `mobile_shared_initial_anchor_policy_v1` |
| MotionProfile / trust policy | `integrated_demo_no_initial_anchor_v1` / `no_initial_anchor_box` |
| layout / mount / optics | `staggered-multidirection-demo` / `central_camera_obj_nominal_v1` / `rtx_optics_scale100_v1` |
| root FD revision | `integrated_demo_root_twist_fd_diagnostic_v2`，沿用已批准诊断处置 |
| candidate | `cr12_task_station_lifecycle_m2n4_integrated_demo_v1` |

运行前核对前轮9项CPU证据对应15份源码/测试哈希未变；固定入口按原准备流程实际执行47项CPU检查，159.648秒全部通过，包含现有19接续前缀相关检查，未另建资格矩阵。前轮70方法扩展检查中的旧`checks`夹具缺项及当时失败保持，不据本次结果改写为全套通过。正式prepare成功且当时`process_created=false`。运行前后214项direct input绑定一致，监督器`frozen_inputs_unchanged=true、source_config_unchanged=true`。

实际唯一启动命令及以后相同人工入口（PowerShell，仓库根）：

```powershell
Set-Location E:\Project\IsaacLab_HARL
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario staggered-multidirection-demo
```

GUI/D3D12、20秒参考/26秒定位窗口、五个合法pair、原站位和目标均保持。入口创建新G/私有配置，`supervisor_invocations=1`，实际App一次，无额外smoke或重试。启动器13:44:04至15:51:29；所属进程运行约6504.485秒，之后正式归约约972.484秒。墙钟开销不作为机器人失败阈值。

## 3. 新合同实际进入控制及r1 IDLE

两机器人first-fresh在source1/0.008333334s读取真实initial q，记录新MotionProfile/policy。r1在source1025、r0在2010首次交接ActualOnly→定位控制器，initial、previous、generation=0、dt、limits保持。后续r1/t3在source4524 retarget保留同一个控制器、generation3499；r0/t0在source7974 retarget保留同一个控制器、generation5964，均记录新policy，无回零或重锚。数值review按本次冻结scenario恢复新版本并通过全程复算。旧缺版本历史解释和旧固定root整盒证明保持原合同。

r1在source7082/59.016669745s进入原IDLE，最后反馈source10526/87.716671241s，实际观察28.700001497秒。最后一次真实命令source10525/87.708337908s，generation9500→9501，`TARGETS_READBACK_MATCHED_AND_COMMITTED`，仍为新policy。终结边界10526没有再提交命令，不补造该命令。

以下为既有raw定向提取的实际稀疏点，误差和速度均取六轴最大绝对分量；不是完整轨迹最大值：

| source / sim s | q3实际° | q3 proposal° | max\|q_ref−q_actual\| rad | max\|q_cmd−q_actual\| rad | max\|dq_cmd\| rad/s |
|---|---:|---:|---:|---:|---:|
| 7082 / 59.01667 | −4.01122 | −4.75252 | 0.0169466 | 0.0172291 | 0.0338924 |
| 7106 / 59.21667（旧首错对应时刻） | −4.21222 | −5.00642 | 0.0132518 | 0.0198303 | 0.0265038 |
| 7202 / 60.01667 | −4.65796 | −5.33675 | 0.00172961 | 0.0160281 | 0.00345826 |
| 7682 / 64.01667 | −4.74035 | −5.41265 | 6.85e−7 | 0.0159072 | 8.94e−7 |
| 9482 / 79.01667 | −4.74037 | −5.41267 | 5.96e−7 | 0.0159073 | 3.35e−7 |
| 10526 / 87.71667 | −4.74036 | 无新命令 | 5.36e−7 | — | — |

原idle reference第3轴为−4.74036430°。命令初期继续累积，随后趋于有限偏置；actual趋向保持参考，command−actual偏差收敛到约0.015907rad，未持续增大。不能把命令约−5.41°称为实际关节角，也不能因actual q接近reference宣称所有实际速度为零：末点max\|actual dq\|仍约0.00502354rad/s。保留该原始反馈，不另作底层原因推断。

新policy仅取消初态累计盒；数值review在10526个source边界、两机各10526次slot检查、21050次共同几何检查中通过。两机proposal/commit/feedback分别8516/8516/8516与9501/9501/9501，pending均空；有限值、硬限位、margin、raw delta、命令/实际偏差与速度、状态连续性、FK/Jacobian、几何/接触、运输和PoseMonitor等仍由原实现检查。未出现其他硬拒绝。已有FD/加速度诊断仍可能记录偏差，不能把“无控制首错”写成“所有诊断值为零”。

## 4. 四任务、真实换姿和采集

时间为实际source仿真时钟；表中完成时刻为receipt/交付、保存及退役所在边界。

| 任务 / robot / claim | 运输开始→到站 s | ARM开始 / Camera ON s | Complete交付及双退役 s | 本次原图人工检查 |
|---|---|---|---:|---|
| t2 / r1 / 0 | 0.016667→7.541667 | 8.541667 / 29.541668 | 29.816668 | 绿白横纹主体完整；右下红白靶为背景 |
| t1 / r0 / 0 | 0.016667→15.750001 | 16.750001 / 37.750002 | 38.016669 | 蓝白竖纹主体完整；左侧黄白板、下方灰色几何可见 |
| t3 / r1 / 1 | 29.816668→37.700002 | 37.700002 / 58.700003 | 59.016670 | 黄白棋格完整，下方灰色几何不遮住主体 |
| t0 / r0 / 2 | 38.016669→66.450003 | 66.450003 / 87.450005 | 87.716671 | 红白斜纹完整；上方绿白板、右侧机器人入镜 |

四张原图均640×480 RGBA、目标图案对应，没有明显主靶遮挡或黑图。背景中的其他板/机器人属于实际成像条件，未裁改或替换原图；这是内容核对，不是标定/扫描质量验收，也未新增图像Complete门。

原图精确位置均在R内：

```text
capture/robot_0/task_0/claim_2/20261114_cr12_fixed5s_handoff_gui_cc0f42eb_attempt_01_e0_r0_t0_claim2_capture/camera_rgba.png
capture/robot_0/task_1/claim_0/20261114_cr12_fixed5s_handoff_gui_cc0f42eb_attempt_01_e0_r0_t1_claim0_capture/camera_rgba.png
capture/robot_1/task_2/claim_0/20261114_cr12_fixed5s_handoff_gui_cc0f42eb_attempt_01_e0_r1_t2_claim0_capture/camera_rgba.png
capture/robot_1/task_3/claim_1/20261114_cr12_fixed5s_handoff_gui_cc0f42eb_attempt_01_e0_r1_t3_claim1_capture/camera_rgba.png
```

同目录metadata及事件关联的robot/task/claim/capture/goal/attempt/run身份、PNG/像素hash、固定WORLD目标和scenario全部匹配。独立业务复核确认fresh采集、ON/OFF、交付与两种retire。

从每次采集metadata指向的精确native source行检查：Scanner WORLD误差t0/t1/t2/t3分别约0.0229/0.0362/0.00618/0.0504mm；对应实际Camera相对固定Camera goal位置误差0.0251/0.0448/0.00883/0.0640mm，角误差约0.00112/0.00182/0.000534/0.00230°。这是**接收时缓存真实反馈及graphics getter**，不是IK端点、精确曝光同步误差或全过程最大值。

r0/t0以运输后实际q约[−3.003,16.990,3.867,0.544,0.141,−0.543]°开始定位，沿用前任务姿态，没有回零。两次真实采集端点在各自actual AGV坐标下比较：r0肘/腕位移11.93/22.18cm、Camera高度+10.26cm、前向差27.50°；r1肘/腕32.23/53.25cm、Camera高度−19.46cm、前向差32.66°。这些剔除了底座平移影响，仍只是端点变化，不称运动全过程峰值。

## 5. 视频及时间索引

复用未改动的`_cr12_demo_media.py`，在原App关闭、监督结果落盘后执行纯离线生成：

```powershell
Set-Location E:\Project\IsaacLab_HARL
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -X utf8 scripts/environments/_cr12_demo_media.py logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01
```

R/observation_media保留`viewport_sampled.mp4`、`frames.jsonl`、`startup.png`及新`staggered_demo_camera_goal_only_1x.mp4`、对应`_frames.jsonl/_timing.json/_encode.log`。原片5263帧/10fps容器约526.3秒，**不称正常动作速度**；新片1280×720，5263个真实动作帧＋结果页编码帧，共约93.72秒、3.85MB。动作按请求仿真时钟映射0→87.7000046s，加6秒结果页；没有物理动作插值、补造或借用历史片段。采样墙钟跨度6458.87秒，最大请求仿真间隔0.0250000013s，equal/backward折叠数均0。异步捕获不是精确曝光时钟，不保证记录所有120Hz物理中间画面。

最后真实视频请求早于87.716671的末次交付约0.01667秒，所以动作末帧仍显示3/4，t0原图及4/4/ACK在明确的结果页展示，未回填到早期帧。

| 近似视频位置 | 观看内容 |
|---|---|
| 0–16.75s | 两机选择/移动、先后到站进入ARM |
| 29.82s后 | t2图像出现，r1接续t3 |
| 38.02s后 | t1图像出现，r0开始t0运输 |
| 59.02s后 | t3图像出现，r1转IDLE，r0仍运输 |
| 66.45–87.70s | r0/t0从实际前姿态定位、采集时段 |
| 87.71s后结果页 | 四次receipt、唯一ACK、4/4和四张实际原图 |

完整解码原片/成片均退出0；抽看0、29.8、45、59、75、87.6、90秒，机器人和靶面可辨、两机均在画内，没有严重边缘裁切；部分姿态在全景中前后重叠。显示仅四组Camera三轴和tN Cam，无Scanner goal标签/线。全部5263条drawable view/projection/camera path一致。没有逐帧人工审完所有动作，细节仍由用户观看。

默认ffmpeg解码到null的60Hz输出换算曾给出重复DTS提示；只读复核保留输入1/120000时间基后，5265个实际解码PTS严格递增、无该提示，末PTS93.708333s。未为此重编码、删帧或改成片。检查脚本/摘要在D/repro及D/media_timestamp_check.json。

## 6. 独立复核、停止与资源分别报告

| 类别 | 本次结果 |
|---|---|
| 业务 | Complete4个不同任务；receipt4；PNG4；Camera retire4；Adapter retire4；terminal ACK1 |
| 完整性/语义 | integrity_verified=true、semantic_verified=true；RAW_PREFIX/INDEPENDENT_SEMANTICS均PASS |
| 独立结果 | verified=true、complete=true、errors=[]、scene_verified=true、zero_forbidden_writes=true |
| native/numeric/business | 各自verified/complete成立；numeric first_failure=null；业务failed_runtime=false |
| 原始执行错误 | runtime first_failure=null、secondary_errors=[]、entry failures=[]、native_errors=[] |
| 物理事件 | pre/post各10526，entries/exits各10526，handoff882，drain0 |
| runtime停止 | timeline stop请求/返回true，STOPPED观察true，supervisor simulation_stop_status=PASS |
| Camera最终释放 | 两机实际调用返回，complete=true、errors=[]，camera prim保留 |
| 私有source cleanup | RETURNED；subscriptions/source views释放true，tensor恢复/释放true |
| Fabric / 原on_shutdown | 原立即退出合同不恢复Fabric，original_on_shutdown_called=false；不补写成完整恢复 |
| App close | entry_trace有app_close_call_begin；最后result写在该调用之前，其app_close_started=false/cleanup NOT_EXECUTED是前置快照；返回NOT_OBSERVED，post-close时钟UNKNOWN |
| review通用停止标签 | `layers.PHYSICAL_STOP=STOP_UNCONFIRMED`原样保留；`_cr12_multi_robot_review.py:360`当前固定写此值，实际physics.stopped=true另有证据；未改reviewer |
| Camera cleanup包装字段 | 外层status=UNKNOWN、SDK dispatch join未宣称；与两机实际release返回/complete及原main cleanup资格分列，不提升为额外全局证明 |
| 进程/退出 | target/conda/supervisor/launcher均0；all_owned_processes_exited=true、natural_exit=true、remaining=[]、forced=false |
| 资源 | resource_closeout_pass=true；结束后只读查询无相关执行/监督进程残留 |

本次原6.728GB raw只由正式监督器全流归约一次：1,635,439行、decode_passes=raw_decodes=1，约969.609秒。后续只读小JSON/事件投影及按序号/字节窗口提取四个native采集点、交接/retarget/IDLE稀疏点，没有重新全流复核或复制raw。诊断初次尾部搜索未找到native末点（尾部为大收口摘要），改用最后业务事件字节位置后提取成功；一次诊断输出打印字段KeyError已修正，只影响本地辅助脚本，原生运行/原记录不受影响。

## 7. 交付边界与剩余事项

历史4729b331仍是旧trust的3/4、ACK0、verified=true/complete=false；前轮9项CPU仍是CPU证据。本次cc0f42eb是在明确新合同下新增的真实4/4，不重新签发旧结果。相比旧运行，本次r1按原IDLE继续、r0完成t0，STOPPED和私有cleanup也获得实际返回；这不证明旧失败路径的关闭缺项已普遍修复。

本轮限定的最终demo业务目标和可播放完整媒体已达成，没有出现必须先处理的新控制错误。App close返回缺项、固定停止标签及全景局部遮挡如实保留，不自动扩展为关闭重构或新的运行前置。接下来只等待用户/GPT审阅影片与记录；本轮App额度已用完，不追加运行、不进入H2/H3。

本轮新增文件仅本次运行产物、D内小型诊断/图/脚本、此报告及必要导航/使用说明增补。日志和媒体仅本机保存，不暗示新checkout自带，也未提交或上传。

## 辅助证据对应

| 结论 | 文件（G/R/D见§1） | 关键定位及限制 |
|---|---|---|
| 当前源码/冻结合同 | D/before_run.json、frozen_and_first_fresh.json、after_source_binding.json；G/repro/preflight_input.json | 15项前轮源匹配；214绑定未变；真实first-fresh，不代替完整运行 |
| 正式CPU及启动 | G/repro/cpu_observation.txt、cpu_observation.json；G/launcher.log、launcher_exit.json | 47 PASS、一次supervisor；真实退出0 |
| 交接/retarget/IDLE | D/native_control_windows_v2.json、retarget_and_final_idle_commit.json、idle_trend_summary.json | 实际source/字节位置、actual/dq、previous/proposal/readback/commit与policy；稀疏点不代表轨迹最大值 |
| 四任务与到位 | D/task_native_endpoint_review.json；R/demo_events.jsonl；R/capture | 四个精确native source、身份/hash、目标、事件时间；接收缓存不冒充曝光时刻 |
| 单次独立复核 | R/m2_independent_review.json；D/final_native_review_details.json | integrity/semantic/native/business、raw_decodes=1及停止标签 |
| 关闭与资源 | R/result.json、entry_trace.jsonl、supervisor_result.json；G/observation_summary.json；D/execution_and_closeout_summary.json、remaining_related_processes.json | STOPPED/cleanup返回、App close前置快照及未观察返回、owned自然退出分列 |
| 视频和原图审看 | R/observation_media；D/four_actual_captures.png、media_review、media_decode_and_samples.json、media_timestamp_check.json | 本次真实素材；抽帧检查与全帧索引机位一致，非完整逐帧人工审看 |
| 可复算小工具 | D/repro/summarize_run.py、control_windows.py、retarget_check.py、capture_sheet.py、review_media.py、check_media_timestamps.py | 仅当前输出离线诊断；不会启动App，不作为未来执行准入 |
