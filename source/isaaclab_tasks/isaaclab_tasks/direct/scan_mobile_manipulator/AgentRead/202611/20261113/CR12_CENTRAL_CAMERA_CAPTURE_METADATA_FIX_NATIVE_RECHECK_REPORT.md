# 中央相机元数据修复：一次原生采集短测复核

2026-11-13，`main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843` 当前工作树。保留全部已有改动、旧失败和旧4/4成果，无Git写操作。本轮只创建一次App，无重试。

**局部目标取得：首个请求真实RGBA经过正式custody、PNG保存、Complete、交付及双退役，随后自动请求并消费operator-stop。整体独立复核未通过，停止回调/私有清理缺项仍在。** 不把这些结论合并为总PASS。

相对仓库路径：

- `G = logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_519d5db0`
- `R = G/attempt_01`
- `C = R/capture/robot_1/task_2/claim_0/20261113_cr12_fixed5s_handoff_gui_519d5db0_attempt_01_e0_r1_t2_claim0_capture`
- 原图：`C/camera_rgba.png`；同请求记录：`C/metadata.json`。
- 推荐视频：`R/observation_media/central_camera_recheck_review_pts.mp4`。
- 前置：[安装接入、原类型错误及运行后修复](CR12_CENTRAL_CAMERA_MOUNT_INTEGRATION_AND_CAPTURE_CHECK_REPORT.md)。

## 保持的实现与本轮检查

生产代码没有新增修改。`_cr12_multi_robot_runtime.py::_cache_camera_context` 继续使用 `plain(self.camera_config.record())`，文件SHA256仍为 `dde19613e200104f011e206c65e36134e91ce440791fdc3bd87666dd9ae976e0`，等于上轮修复后版本。没有放宽`RawCaptureCustody/_freeze`、删字段、字符串化或旁路保存。

唯一测试修改是 `source/isaaclab_tasks/test/test_cr12_central_camera_check.py` 新增一项生产cache → 正式custody → 正式`_save_delivery`的PNG/metadata往返检查。合成2×3 RGBA在临时目录保存，使用假的时钟/事件端口隔离业务执行；检查数值、PNG解码、不可变custody及保存事件，不是原生证据，也不写入原生capture目录。连同原6项共7项通过（2.728秒）。正式固定入口原有CPU组合实际36项通过（147.235秒，含原19个理想反馈接续前缀），prepare记录`prepared=true, process_created=false`，然后进入唯一App。

场景仍为 `cr12_shared_task_m2n4_central_camera_check_v1`，配置SHA256 `fd6dd52c5cc99037d10815e57b80927c5bb3dbc0ac4ab9b984118354e54c4cb7`。中央名义安装、Scanner WORLD目标、靶板、初态/五个pair、nearest、参考/控制/FD诊断v2、照明、内参/裁剪、预算全部保持。未移动相机、隐藏额外几何或改投影。旧baseline/integrated-demo默认不变。

## 正式请求与停止事实

| 项目 | 实际结果 |
|---|---|
| 初始选择 | nearest自然产生r0/t1、r1/t2 |
| 首个完整请求 | r1/t2、claim0；本次run/goal/capture/attempt身份在metadata和四项完成事件中一致 |
| 原PNG / Complete / receipt | 各1；任务比例1/4，不是完整四任务验证 |
| Camera / adapter退役 | 各1；Camera退役校验`authority_receipt_validated=true` |
| Camera OFF | `confirmed=true, updates_enabled=false, quiet_opportunities=30, in_flight_event_count=0`，保存于Camera退役eligibility |
| 团队terminal ACK | 0；本短测不要求ACK或4/4 |
| 预定停止 | 自动观察器在保存/交付/双退役齐备后请求；未人工补发。请求文件时间17:38:37.100267+08:00，runtime `prior_first_failure=null`、`handling=ORIGINAL_ABORT_AND_FAILED_CLOSEOUT` |
| 首个记录的停止/失败原因 | `OPERATOR_STOP_REQUESTED / gui_operator_stop / User requested end of GUI observation`，source3578、sim29.816668222s；无更早业务首错，runtime secondary_errors、entry failures、native_errors均空 |
| 边界间后续动作 | r1已自然Claim t3（claim1）并提交首个运输target；r0/t1仍定位。不伪造Release、第二次Complete或ACK |

主要时间索引（物理仿真秒）：r1移动完成7.541667、定位开始8.541667；r0移动完成15.750001、定位开始16.750001；r1 Camera ON29.541668、RGBA29.550002；receipt/保存/双退役及operator-stop均在29.816668边界。

`G/planned_capture_stop.json`包含同请求四事实，`R/operator_stop_request.json`为实际请求，`R/result.json.operator_stop`证明runtime消费。停止依据与图像颜色无关。日志中的“User requested”是既有operator-stop类别文案，本次是用户授权的预定自动观察器发出，并非声称用户现场按键。

## 原图内容与几何边界

已实际打开原始PNG：**640×480、uint8 RGBA，可辨认中央t2绿白横纹；红白图案位于前景下方，遮住绿白板下缘。不是全黑、不是完全看不到目标，不能称无遮挡的完整靶板图。** 未见明显机器人本体遮挡，但单张图不能排除所有细小遮挡。保留原alpha（边缘存在226–255的若干值），没有替换像素、合成图或修改透明度。

文件SHA与metadata一致，PNG解码RGBA字节SHA与custody保存记录一致；正式保存消费者也已做逐像素相等检查。请求为r1/t2/claim0，Camera `/World/CR12_1/link_6/SingleViewCamera`，product `/Render/OmniverseKit/HydraTextures/CR12_R1_Capture`；不使用Viewport截图替代原图。

基于独立Camera读回和固定场景矩阵，t0板心在该Camera WORLD-style坐标为约 `(0.3442, 0.0649, −0.2587)m`，t2板心约 `(1.2000, 0, 0)m`。颜色和相对位置支持红白前景来自更近、偏下的t0板。此为本次图像＋固定几何的解释，不是新渲染器遮挡ID证据；没有为消除遮挡改场景或再拍。

| 比较 | 实际读回误差 |
|---|---|
| native E派生S vs原S目标 | 0.015719mm、0.000869° |
| Camera独立getter vs原S目标×新安装 | 0.017856mm、0.000867° |
| Camera独立getter vs native E×新安装 | 0.000602mm、0.00000379° |

native缓存和图形读回均为source3545 /29.541668207s；RGBA `rendering_time=29.550001541s`，相差一个物理步。`source_frame=rendering_frame=3570`的通知时钟为119s，不能与物理29.55s混同。OFF boundary中的2521是请求局部step。以上不是精确曝光同步或实物标定，绿白对称横纹本身也不能独立证明U方向；U依据仍是已确认安装和独立getter。

投影新增观察：640×480是整图；绿白颜色区域x约96–543，可辨左右边界宽约448px（边缘/抗锯齿估计不确定性约±2px）。属性K与实际板前面四角预测宽278.054px、高194.640px，**横向比约1.611**，仍见与此前约1.6倍一致的差异。颜色mask可见高度255px受遮挡，不是完整板高，不采用其1.31倍比值作为整板投影结论。`capture_review.json`保留自动mask原数值，`native_recheck_review.json`明确其高度不可用于该判断。

记录K为由USD光学属性推得的fx=fy≈554.256px；Camera view也来自USD变换，不是最终renderer projection。最终投影字段仍未获得，本轮没有反算K或修焦距/靶板，不能确定倍率差异的唯一原因。

## 独立复核、停止链与进程分别结论

正式新raw单遍归约 `verified=false, complete=false`，错误唯一定位于 `m2_next_update_blocked`（journal518047）：`M2 current-boundary handoff: Missing or foreign active outer epoch`。**业务子复核自身`verified=true, errors=[], tasks=[2], retirements=1`**；不是整体复核通过，也不抹去正式采集事实。

按错误byte offset只读取前64KiB，确认顺序：`m2_next_update_permitted`518043（outer3578）→operator-stop failure518044→failed closeout begin/end518045/518046→`m2_next_update_blocked`518047（同outer3578）。因此复核拒绝位于已获下一update许可之后的预定停止记录，不是旧metadata错误重现。`_cr12_multi_robot_handoff_review.py:407`的blocked分支调用`_epoch`（:89），而permitted分支已设置`active=false`；runtime `_cr12_multi_robot_runtime.py:317`原关闭路径写入blocked。若下一轮处理，应定向讨论“已许可边界后到达停止”的记录/复核语义，不能直接跳过验证；本轮未改生产或reviewer，也未重跑复核改判。

| 停止/资源层 | 结果 |
|---|---|
| 通用timeline stop | 返回，顶层`simulation_stopped_event_observed=true` |
| runtime source STOPPED | `NOT_OBSERVED_NO_FAILURE_RECOVERY_UPDATE`；`physical_stop=STOP_UNCONFIRMED` |
| 私有source cleanup | 资格不成立，`NOT_EXECUTED`，缺source STOPPED回调上下文 |
| App close调用 | 已发起，但`RETURN_NOT_OBSERVED`；不以进程退出代替回调返回 |
| 监督停止证据 | `simulation_stop_status=FAIL` |
| 所属进程/资源 | 全部自然退出、无强杀、remaining_owned_pids=[]，`resource_closeout_pass=true`；结束后只读进程查询为空 |
| 原退出码 | target0、owned conda0；supervisor1、外层观察/conda命令1。保留真实退出，不统一改为取消成功 |

所属App树运行1861.031秒；CPU准备和后续归约另计。没有超过一次App额度，无隐藏smoke、重试或完整四任务补跑。

## 可回看媒体与保留范围

原片及`frames.jsonl`保持：1789实际帧，墙钟跨度1819.890秒。展示副本按请求仿真时钟近似1×映射0–29.800002秒，最大请求间隔0.025秒，不插值补动作；6秒结果页另标，合计约35.82秒。交付发生在最后帧之后，故本次原图仅出现在明确的结果页，未提前放入运动帧；该页标注Actual r1 t2 capture。

复用原媒体实现；离线使用显式1/120000时基、无B帧重编码，避免原稀疏结果页容器时长偏差。最终`central_camera_recheck_review_pts.mp4`与原展示副本1791帧的所有PTS一致，完整解码exit0。抽看0.5、17、29.5、33秒：两机/靶板可见、无明显裁切或机位跳变，标签局部重叠保持；未完整逐帧人工审阅。结果页的资源PASS不覆盖本报告的整体复核失败。

小证据：`G/repro/cpu_observation.{json,txt}`、`capture_review.json`、`native_recheck_review.json`、`stop_review_tail.json`、`video_decode.json`、`video_contact_sheet.png`。`review_native_recheck.py`和`check_video.py`保存本轮离线处理；原图分析复用前轮`20261113_cr12_central_camera_mount_integration/review_capture.py`，只读取本轮metadata/PNG/小事件。未重扫历史raw、未全仓归档或清理。logs产物仅本机保留，未Git提交。

## 使用方式与停止位置

固定命令不变：

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario central-camera-check
```

本轮已完成一次元数据修复原生复测：保存/交付/双退役和自动停止意图实际成立；图像部分被另一靶板遮挡，整体handoff复核及source清理缺项留待用户/GPT审阅。没有解决1.6倍投影原因，没有宣称中央安装四任务或实物标定通过。当前任务结束，不自动修关闭链、改场景或再开App。
