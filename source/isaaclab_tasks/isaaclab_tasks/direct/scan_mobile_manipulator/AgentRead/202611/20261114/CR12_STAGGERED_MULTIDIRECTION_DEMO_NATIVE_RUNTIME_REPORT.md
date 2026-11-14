# CR12 高低错落、多方向 Demo：正式接入及唯一原生观察

日期：2026-11-14（Asia/Shanghai）。本轮使用 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843` 的实际开发工作树；保留此前未提交工作，无 Git 写操作。用户授权的唯一 App 已用完并退出，未重试。

## 1. 先看结果与媒体

**独立正式场景已接入；本次原生取得 t1/t2/t3 三任务的真实定位、采集、Complete、exact delivery 和双退役，t0 在运输途中随整轮首错停止。不是四任务完整成功。** 独立 review `verified=true, complete=false, errors=[]`，支持有效失败前缀，不能改写成4/4。

- 推荐观看：[近似1×展示视频（约65.22秒）](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01/observation_media/staggered_demo_display_1x.mp4)。0–59.2秒为本次实际动作，之后为明确标注的结果页。
- [八帧真实动作对照](../../../../../../../../logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_native/media_review/actual_motion_contact_sheet.jpg)；[真实启动画面](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01/observation_media/startup.png)。
- 原始采集：[r0/t1 原始PNG](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01/capture/robot_0/task_1/claim_0/20261114_cr12_fixed5s_handoff_gui_4729b331_attempt_01_e0_r0_t1_claim0_capture/camera_rgba.png)；[r1/t2 原始PNG](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01/capture/robot_1/task_2/claim_0/20261114_cr12_fixed5s_handoff_gui_4729b331_attempt_01_e0_r1_t2_claim0_capture/camera_rgba.png)；[r1/t3 原始PNG](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01/capture/robot_1/task_3/claim_1/20261114_cr12_fixed5s_handoff_gui_4729b331_attempt_01_e0_r1_t3_claim1_capture/camera_rgba.png)。**本次没有 t0 原图**；其他图里的红板背景不是 t0 的独立采集。
- [原始抽样录像](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01/observation_media/viewport_sampled.mp4)、同目录 `frames.jsonl` 原样保留。

下文路径均相对仓库根：

- `G = logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/`
- `R = G/attempt_01/`
- `D = logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_native/`

这些日志/媒体为本机产物，不能假定新 checkout 包含它们。旧正常4/4、Phase B关闭及既有相机修复结论保持。

## 2. 实际接入与验证

新增正式配置 `scripts/environments/configs/cr12_shared_task_m2n4_staggered_multidirection_v1.json`，身份同文件主名。SHA256：`74cc14b45f956e8105515e3cf6526626fdcd684d4c8c51c42519482cba8910d3`。独立 `_cr12_staggered_demo.py` 复用既有 demo 合同；正式运行不导入 logs 设计脚本。配置中的候选出处仅作溯源，创建时的 `NOT_YET_RUN_AT_FORMAL_CONFIGURATION_CREATION` 是历史创建标签，本报告记录运行事实。

完整精度 Scanner、Camera、固定板矩阵与已接受候选逐项一致；没有用展示舍入值重建。E1/M2/N4、五合法pair、机器人初态和站位、图案/板尺寸/材质保持；central_camera_obj_nominal_v1、rtx_optics_scale100_v1、640×480/HFOV60°/fStop0、原near/far保持。20秒参考/26秒定位、原路线/控制、trust、运输包络、root线角FD诊断v2、原业务与行政预算保持。

必要接线文件：`_cr12_shared_task_scenario.py` 增加可选 layout 身份并贯穿 load/identity/历史恢复；`_cr12_demo_spec.py` 选择合同；`observe_cr12_shared_gui.py`、`supervise_cr12_shared_speed_margin.py`、`supervise_cr12_carrier_poisson_reference.py`、`run_cr12_shared_speed_margin.py` 传播新选择；`_cr12_gui_preparation.py`、`_cr12_integrated_demo_supervision.py` 绑定新配置、模块和检查。缺 layout 的旧身份保持原语义；未改旧两份 demo 配置、旧目标字节或 reviewer 的成功规则。`central-camera-check` 的首采集停止没有迁移到新选择。

新增 `source/isaaclab_tasks/test/test_cr12_staggered_demo.py` 的9项检查通过；入口随后实际执行38项CPU检查（157.656秒）通过，包含既有相关检查及新选择。覆盖精确矩阵/hash、相机/板/合法关系、初态/站位/路线、新旧身份恢复、正式 request/assignment消费者、入口 prepare/run传播及不启用首采集停止。最初一项测试把物理 carrier 的 `scene_contract` 错当场景身份容器而 KeyError；改为检查正式 `geometry_contract(scenario=...)` 后通过，未为该测试更改生产语义。

前轮5配对IK、19/19连续前缀理想反馈、13路线及离散几何证据按原范围复用；本轮新接线检查不能将理想反馈提升为动力学通过。正式prepare成功且未创建App；冻结输入的211项直接绑定与当时工作树一致，运行后 `frozen_inputs_unchanged=true, source_config_unchanged=true`。新场景身份经preflight、runtime和独立review一致，`scene_verified=true`。

本轮增量补丁见 `D/repro/this_task_changes.patch`（现有文件的任务前后差异），新模块/配置/测试单独保留；没有把此前未提交工作归入本轮改动。

## 3. 唯一 App：真实任务流程

从仓库根运行的完整 PowerShell 命令，也是用户以后手动选择该场景的入口：

```powershell
Set-Location 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario staggered-multidirection-demo
```

入口自动创建新目录/独立私有配置，通过正式supervisor，GUI/D3D12、Camera Light、双机pre-init visual修复和既有全景机位。每次手动调用是一轮新观察，不自动重试。当前命令仍带本次发现的空闲保持问题，不能承诺下一次4/4；本轮交付后不再运行。

运行约64.0分钟墙钟，单次正式归约约10.73分钟；总外层00:48:11–02:05:37（包含CPU与prepare）。实际7106个物理间隔，首错59.216670仿真秒，没有用尽预算或主动 operator-stop。

|任务|实际机器人/claim|认领或接续|到站/开始定位|Camera ON/元数据缓存时钟|Complete交付及双退役|结果|
|---|---|---:|---:|---:|---:|---|
|t2 高位绿白横纹|r1 / 0|0.008333|7.541667 / 8.541667|29.541668|29.816668|完成|
|t1 低位蓝白竖纹|r0 / 0|0.008333|15.750001 / 16.750001|37.750002|38.016669|完成|
|t3 低位侧向黄白棋格|r1 / 1|29.816668|37.700002 / 37.700002|58.700003|59.016670|完成|
|t0 中位红白，共享|r0 / 2|38.016669|未到站、未开始定位|无|无|运输2544/3412目标后随首错停止|

表中单位秒，时钟来自业务事件/元数据，缓存姿态不是精确曝光同步。nearest/resolver自然形成 r0:t1→t0、r1:t2→t3，没有预置归属或顺序。三次真实fresh RGBA、PNG、authority Complete、exact delivery、Camera retire、adapter retire均为3；terminal ACK=0。

## 4. 实际换姿：与候选CPU预测分别报告

从三份实际采集的source_ref二分定位对应 native sample，只读取相关原始行及定位片段（约2.83MB，51个解码行），没有第二次全流复核。保存原始实际 q、body_poses、Camera矩阵与source身份于 `D/task_native_endpoint_review.json`。

三任务采集时实际关节反馈（度）：

|任务|q1|q2|q3|q4|q5|q6|
|---|---:|---:|---:|---:|---:|---:|
|r0/t1|−3.0013|16.9893|3.8663|0.5505|0.1421|−0.5489|
|r1/t2|3.9992|−2.6781|−3.9966|−0.0004|3.6749|0.0008|
|r1/t3|−2.9990|21.8233|−4.0099|−0.0007|4.6837|0.0004|

r1的t2→t3关节变化约 `[-6.9981, 24.5014, -0.0132, -0.0003, 1.0088, -0.0004]°`。下表使用每个端点的**实际 AGV 逆变换**，消除底座平移和yaw；上臂中点=(link_2+link_3)/2，肘=link_3，腕=link_5，末端=link_6，沿用设计定义。

|r1 t2→t3端点指标|候选CPU理想反馈|本次native反馈|
|---|---:|---:|
|上臂中点位移|16.11 cm|16.115 cm|
|肘部位移|32.23 cm|32.230 cm|
|腕部位移|53.26 cm|53.253 cm|
|link_6位移|58.69 cm|58.676 cm|
|Camera WORLD高度下降|19.46 cm|19.456 cm|
|Camera前向夹角|32.67°|32.665°|

实际Camera高度 t1/t2/t3=2.964867/3.139470/2.944908m；方位约55.4268/60.4979/32.8071°，仰角−14.6784/+2.1207/−15.6984°。此处是实际端点变化，不是全轨迹最大动作幅度。全景抽帧可见r1换姿；r0只有t1完成端点，**不能填写本次r0 t1→t0端点对照**。理想CPU通过并未覆盖本次native保持偏差。

## 5. 三张原图与姿态核对

|任务|Scanner对固定WORLD目标缓存误差|实际Camera对光学目标缓存误差|彩色区包围盒|直接看到的内容|
|---|---|---|---|---|
|t1|0.03622mm / 0.001795°|0.04476mm / 0.001819°|279×194px|蓝白竖纹清晰；左侧黄色板背景，底部灰色几何接近目标下沿|
|t2|0.00618mm / 0.000518°|0.00883mm / 0.000534°|279×196px|绿白横纹完整可辨；红白板在右下方，未见遮住目标主体|
|t3|0.05040mm / 0.002255°|0.06402mm / 0.002301°|280×196px|黄白棋格完整可辨；灰色几何在下方|

这是实际反馈/图形getter与固定目标的比较，不是IK残差，也不是精确曝光时刻的光学标定精度。三组缓存native/graphics时钟相同；固定板readback与配置矩阵一致；robot/task/claim/capture/goal/run身份、PNG文件hash、RGBA像素hash核对均成立。正式独立业务review支持fresh/OFF/交付/退役链。

名义投影约278.05×194.64px，与约±2px边缘判读相符；没有重做A/B、调整内参或增加图像Complete硬门。三张均非黑且对应正确图案，未见明显主体遮挡；没有逐像素证明无遮挡，也未进一步确认灰色背景的几何归属。黑背景不等于采集链失效。照明和visual条件可能影响扫描图像，本轮保持原Camera Light与已有显示修复。

## 6. 首错与最窄后续建议

原首错：`COMMAND_REJECTED / m2_main_service / PoseCheckError: q_proposal exceeds the fixed initial-anchor trust region`，source7106，59.216669755s。原failure上下文同时列两机、`NO_SINGLE_SLOT_ASSOCIATION`，未改写该原始记录。

有限离线核对使用 result中r1 controller快照、idle_q_reference和source1090946的真实q/dq，调用未改动的正式 `CommandIntegrator.propose`，复现相同异常：r1于59.016670s完成t3后转 `IDLE_MAINTENANCE`，24次维护提交后，下一proposal第3轴相对initial_q为−5.008172°，越过原±5°。该时刻实际第3轴−4.212222°，idle参考−4.740364°，拟提交绝对命令−5.006418°；**被拒绝proposal不是已执行反馈**。r0当时仍运输t0，未开始其定位。诊断仅重放一次纯CPU命令计算，不推进物理、不改阈值。

直接代码为 `_cr12_multi_robot_control.py::enter_idle`（冻结末次q_cmd作为idle参考）、`prepare`（固定参考进入原积分器），以及 `_cr12_pose_control.py::CommandIntegrator.propose/_proposal_limits/_trust`。此事实解释了“哪个消费者、哪个量拒绝”，尚不足以判定trust应删/放宽或所有动力学原因。

最小后续讨论点是**任务完成后的idle参考选择与既有积分保持行为，及该阶段trust的独立职责**；先使用本次保存样本审查，不默认更大trust、回零、改控制数学或再次App。本轮没有修此问题，没有重跑，未改变场景设计。旧成功事实保持。

## 7. 复核、停止与进程分开记录

|层面|本次事实|
|---|---|
|业务|3个不同Complete/交付/Camera退役/adapter退役/PNG；ACK0；t0未完成|
|独立review|transport integrity=true、semantic=true；overall verified=true、complete=false、errors=[]；native verified=true/complete=false；business verified=true；scene_verified/zero_forbidden_writes=true|
|归约范围|正式一次decode_passes=1，读取本次4,485,451,755字节、1,090,997行；没有重扫旧raw|
|真实首错|上述r1 idle proposal trust拒绝；entry failures/native_errors及runtime secondary_errors为空不消除first_failure|
|停止|timeline stop调用请求/返回且entry侧stopped标记true；runtime source stopped_event_observed=false，STOPPED_observation=NOT_OBSERVED_NO_FAILURE_RECOVERY_UPDATE|
|私有清理|source_exit_cleanup=NOT_EXECUTED（原callback上下文不具备）；entry通用source_cleanup=OBSERVED不能替代该事实|
|Camera最终release|未调用，NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE；不否定前三次请求已完成OFF与退役|
|App close|发起，RETURN_NOT_OBSERVED|
|退出/资源|target与内层conda退出0；supervisor、观察入口及外层conda退出1；全部所属进程自然退出，无强杀，无剩余PID，resource_closeout_pass=true|
|总停止判断|simulation_stop_status=FAIL，advance_allowed=false；资源PASS不覆盖停止缺项或3/4|

02:07:48本机只读进程复查：本轮Python/Kit与观察入口相关查询为空；归约及外层已结束。停止/清理问题保留，没有新增关闭机制或修改reviewer。

## 8. 视频边界及使用

3553个真实抽样帧，采样请求时钟0–59.200003s，墙钟跨度3796.871s；原片10fps时长355.3秒，不能称原片是正常动作速度。近似1×使用原请求仿真时钟，最大请求间隔0.025000s；本轮无同钟折叠、倒退剔除或记录丢帧，异步采样仍不是逐物理步/精确曝光录像，无插值。

原 `integrated_demo_display.mp4` 的末尾结果页使MP4头部显示59.24秒，而最后帧PTS65.208秒；纯remux未修正。仅离线生成 `staggered_demo_display_1x.mp4`，采用passthrough时间戳、H264 bf=0：**3555帧（3553动作+2结果页图）、全部PTS逐项完全相同**，头部65.22秒，完整解码退出0。原片、第一次展示、remux副本都保留。结果页不是现场动作帧。

已抽看原片八帧、展示片开头/中段/末段/结果页及三张原图；所有已记录旁观view/projection矩阵一致、路径/OmniverseKit_Persp一致。两机无严重裁切、目标可见、照明可辨；黄色t3板在全景侧立，t0/t2标签较密集。没有逐帧人工审完全部细节，完整肉眼体验留待用户观看。

建议观看位置：0–8.54秒两机移动；8.54–29.82秒r1高位定位/首采集；16.75–38.02秒r0低位定位/采集；29.82–37.70秒r1接续运输；37.70–59.02秒r1明显换姿/黄板采集；38.02–59.2秒r0向共享t0运输；59.2秒后是独立标记的结果页。状态/Complete取自正式记录，原图插入不早于实际保存事件。

当前已满足“新布局正式接线、真实多方向换姿和三任务图像可对应”的部分目标；**四任务整轮结束尚未实现**。没有将幅度、非黑比例或录像质量设为新硬门。本轮完成交付并停止，后续处理由用户/GPT决定。

## 9. 必要证据对应

|结论/检查项|文件位置|定位|用途及限制|
|---|---|---|---|
|正式接线与CPU|`D/targeted_cpu.json`；`G/repro/cpu_observation.txt`；`D/frozen_input_review.json`|9项、38项、精确矩阵与绑定|CPU/准备，非动力学证明|
|唯一运行与错误|`R/result.json`；`D/first_failure_limited_review.json`|runtime.first_failure；纯CPU原样propose|实际首错与有限定位，不改原始结果|
|业务和独立复核|`R/m2_independent_review.json`；`R/supervisor_result.json`|result.transport/native/business；退出/关闭字段|有效3任务前缀与未完成分别记录|
|实际端点|`D/task_native_endpoint_review.json`；`D/repro/summarize_run.py`|source_ref、native_body_poses、transitions|少量精确行读取，非轨迹最大值|
|原图与安装/投影|`D/capture_review.json`；各PNG旁metadata.json|身份/hash、实际C/S/固定P、像素包围盒|真实原图，非实物标定|
|媒体|`R/observation_media/frames.jsonl`、`display_timing.json`；`D/playback_timestamp_review.json`|真实帧索引、PTS完全一致、解码0|近似1×与结果页边界|
|关闭及进程|`D/execution_and_closeout_summary.json`；`D/related_processes_after_closeout.json`|STOPPED缺项、无所属PID|进程释放不代表正常停止|

`D/repro/` 保留本轮提取/播放检查脚本；归约脚本的编码拼写和离线ffmpeg select表达式曾本地纠正后重做，未触及生产或增加App。没有业务判据、物理、控制器、目标、安装、阈值修改；没有H2/H3或Git写操作。
