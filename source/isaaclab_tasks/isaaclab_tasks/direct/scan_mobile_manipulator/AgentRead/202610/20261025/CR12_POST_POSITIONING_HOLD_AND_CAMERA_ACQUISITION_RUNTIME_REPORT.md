# CR12 定位后持续保持与单请求 Camera 采集：实施及有界真实运行

日期：2026-10-25，Asia/Shanghai。工作目录：`E:\Project\IsaacLab_HARL`。本轮实施与真实运行已执行，**结果待用户/GPT审阅**；本报告不签发 REVIEW PASS。

唯一设计依据为已限定接受的[保持与采集方案](CR12_POST_POSITIONING_HOLD_AND_CAMERA_ACQUISITION_PLAN.md)，实际定位前置为[到站后 Arm 接管与定位报告](CR12_POST_ARRIVAL_ARM_TAKEOVER_AND_BOUNDED_POSITIONING_RUNTIME_REPORT.md)。旧报告形成时的待审文字、失败和预算保持。当前用户附件明确授权了本轮实施、定向 CPU 和独立 2-App 预算。

路径缩写：`E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`L=logs/scan_assignment/20261025_cr12_hold_camera/`，`R=L/repro/`。下述这些路径均相对仓库根；日志和未提交文件仅在当前本机工作区存在，不保证新 checkout 包含。

## 1. 先回答本轮十个问题

1. **正式接线与权限隔离**：已实现显式 `cr12_task_station_hold_camera_v1` 和薄 run/supervise 入口。旧默认不启用保持采集；继续复用原单项目 NumPy 控制 view、串行 legacy owner、单 PLAY 和原 `app.update` 循环。Camera-only 安装、engine-published 图形检查、单请求采集、全局真实 OFF 机会、不可变 custody、末反馈与独立 reviewer 已接线。运行仍为 `M1N1 / robot0 / task0 / FIXTURE_ONLY`。
2. **fresh POSITIONED 与 controller 延续**：App02 的初始化 `b=2`，前缀 1023，`c0=1025`；实际首次 POSITIONED 在 `nP=600 / c1625 / t=13.541667372919619 s`。稳定计数 121、跨度 1.0000000521540642 s 来自本次实际状态。原 active controller `0x241388352a0` 从 generation 600 继续至 632，没有再次转交、重锚、重置 generation 或重启 reference。
3. **当前保持与事务**：采集、OFF、末反馈的 actual 保持检查全部成立。保持后段最大位置误差 0.0243047354 mm、最大角误差 0.0000145999435102 rad、最大 `abs(dq)=0.000543490459677 rad/s`，分别低于 2 mm、0.25°、0.01 rad/s。632 笔双目标事务、632 commit 和 632 actual 反馈可独立重建；末尾 pending 为空。
4. **实际 Camera 与 native 预期**：在 c1625 和 c1626 进行两次合法主线程查询。实际 `get_world_pose(camera_axes="world")` 使用从 Camera 到 `/World` 的 `USD_LOCAL_PARENT` lineage；native link6×安装矩阵仅作独立 expected。最大位置差 `1.0187536400039326e-6 m`、角差 `8.311463483046717e-7 rad`，均低于原 `1e-4` 阈值；安装、光学和分辨率检查成立。两次查询前后 physics clock 不变、owner 空闲。
5. **ON 与本次请求来源**：ON baseline 为 0，ON 同域源时刻 `1649/30`；接受的真实 Camera buffer frame 为 1650，同域源时刻 `1650/30=55`，严格晚于 ON。身份为 `attempt_02 / attempt_02_capture_1`，goal_id 与 fresh 编译目标绑定，完整值见第 5 节。
6. **接受的数据与资格**：只接受一帧 `uint8 RGBA 640×480×4`，原像素 1,228,800 bytes。正确 product、正整数 frame、同域严格 freshness、buffer/event frame 一致、有限时间、当前 hold 和实际图形资格均被独立复核。PNG 外观为黑色；按本轮明确要求，没有增加非黑、纹理或特定物体质量门。这证明本次采集接口与数据链，不证明 depth、点云、覆盖或三维测量质量。
7. **OFF**：业务 OFF 一次。首次确认发生于 outer1656，共 30 个实际新增 global NEW_FRAME 机会、quiet=30；末反馈后保留 observer，再观察到 31/31。无在途、无晚到 owned completion、无关闭后新增 completion；一个跨 product 重复 global 通知没有多算机会。未用 physics/outer 数冒充 render 机会。
8. **保存与对应**：独立 readonly bytes-backed custody 已固定；在控制/OFF收口后独占创建 `attempt_02/capture/rgba.png` 与 `metadata.json`。独立解码像素 SHA 与 custody SHA 一致，三 ID、frame/time、event 与资格关联一致。PNG 2516 bytes，metadata 41126 bytes。
9. **最后命令、停止与资源**：命令632在 c1656 已提交，c1657取得唯一 FINAL_FEEDBACK；该反馈没有调用 terminal request tick、没有命令633。Camera release 完成，simulation stop 返回且停止事件已观察；`app.close` 调用已观察、返回尾部未观察。40个 owned 进程全部退出，无强杀/残留；telemetry exit1，原 `CORE_EXIT=FAIL / RESOURCE_CLOSEOUT=FAIL` 保留。物理停止仍 `STOP_UNCONFIRMED`。
10. **预算、失败与建议**：实际使用 2/2 Apps，owned tree 合计 453.563/2500 s。App01 因主线程未等待原异步 owner 释放而无法获得合法初始化边界，原 FAIL/STOP 保留；经限定调度接线修复和定向 CPU 后，App02 完成可信单请求闭环。当前最小动作是审阅本报告、PNG/metadata及资源失败边界；不再运行、不进入第二请求或下一任务。

## 2. 分层结论及实现范围

App02 入口分类为 `LIMITED_HOLD_CAMERA_ACQUISITION_COMPLETE`；原 supervisor 仍为 `MILESTONE_STOP`、`passed=false`、exit1。独立 `transfer_validation.complete=true / protocol_complete=true / errors=[]`，16项完成检查成立。这是有限数据链复核结果，不能把 supervisor 或资源层改成全绿。

| 层 | 本次实际结果 | 证据及边界 |
|---|---|---|
| POSITIONED_HISTORY | POSITIONED | 本次 n600/c1625；历史事实锁存 |
| CURRENT_HOLD | PASS | c1625 至末反馈保持逐点检查；不重复申请121点资格 |
| GRAPHICAL_POSE_VALIDATED | PASS | 两次当前 actual/expected 与安装、光学对照 |
| CURRENT_REQUEST_DATA | ACQUIRED、qualified=true | 一帧真实 RGBA，fresh/身份/资格成立 |
| OFF_CONFIRMED | CONFIRMED | 首次30/30、末尾31/31；持续观察无失效事件 |
| ARTIFACT_SAVED | SAVED_AND_DECODED | PNG、metadata和像素哈希独立对应 |
| FINAL_FEEDBACK | VERIFIED | 命令632→c1657；不发下一命令 |
| MODEL_CONSISTENCY | DEVIATION | 本次两条 MOVE 线加速度偏差，原诊断处置继续 |
| FIXED_WINDOW_PARK | NOT_ESTABLISHED | 被动观察完成；未把 PARK 重新设为 ON 前置 |
| RESOURCE_CLOSEOUT | FAIL | 所属进程已清空，但 telemetry非零退出及原角色判据不通过 |
| PHYSICAL_STOP | STOP_UNCONFIRMED | 无物理安全停止凭据；不能以进程退出替代 |
| HOST / MRTA / LEARNING | NOT_RUN | 无 claim、authority token/receipt、C/R、训练或 checkpoint |

新生产模块为 `E/_cr12_hold_camera_profile.py`、`_cr12_hold_camera_runtime.py`、`_cr12_hold_camera_supervision.py`、`run_cr12_hold_camera.py`、`supervise_cr12_hold_camera.py`。正式 Q 为对应 registration、supervision、runtime、session、capture 文件；生产 runtime 不依赖日期 repro 脚本。

直接共用修改围绕以下接口完成：

| 模块组 | 正式变化与用途 |
|---|---|
| `_cr12_arm_positioning_session/runtime/contract/adapter/supervision` | 同一 active controller 增加 HOLD_CAPTURE/HOLD_OFF/FINAL_FEEDBACK；当前保持、历史定位和阶段上下文分离；保留原非原子事务和真实 generation |
| `_cr12_camera_mount` | 机械提取 camera-only 安装；新显式 engine-published 模式记录实际 transform lineage并独立比较；旧 Fabric 模式默认不变 |
| `_cr12_camera_capture` | 保留 SingleViewRequest/OwnedCameraCapture/validate_frame/save_rgba_png；新增有界 global NEW_FRAME机会端口、只读custody、晚到失效与独占保存 |
| acceleration / planar handoff / mounted adapter、scene与sleep注册 | 扩展获批阶段域、active几何保护和新profile准入；原物理参数、source守卫及稀疏sleep语义不变 |
| mounted/planar/carrier入口及compact/role-aware supervision | pre-PLAY准备、原outer返回服务、幂等资源关闭；具名final endpoint与一次独立原始事件复核 |
| `R/prepare_hold_camera.py`及有限恢复准入 | 绑定CPU、当前指令、已接受设计/前置、直接输入和单次调度诊断；只负责准备，不承担运行时控制 |

保持原固定 AGV站位、Scanner WORLD goal、N900、903 carrier目标、DLS/FrozenPoseSegment/CommandIntegrator/PoseMonitor及trust；PD、质量、惯量、重力、碰撞、solver、stabilization未改。仅沿用本轮准许的 articulation session `sleepThreshold=0`；不保存原USD。GPU dynamics/TGS、Fabric-off、`updateToUsd=True / updateVelocitiesToUsd=False`保持。Camera频率−1、640×480、水平FOV60°、原aperture/clip/pinhole及resolver安装；未新增 ColorPlate 或测试物体。

Camera构造自身在PLAY前有安装API的pose-preserving变换规范化；本轮没有自定义运行时Camera世界pose追随写入。Camera API的 `initialize(physics_sim_view=...)` 参数存在，不等于其Prim实现实际绑定项目NumPy frontend；本报告只对项目控制view计数作声明，不对Kit全部内部对象作总数推断。

## 3. 定向 CPU、初始化失败和唯一恢复

### 3.1 CPU记录

CPU均使用固定解释器，无 App、physics或CUDA；禁止导入 omni/carb/isaacsim/torch/pxr等运行时包。语法检查为 AST＋定向py_compile，导入与synthetic端口测试都不算 native证据。各次源码绑定及日志哈希保存在对应JSON；方法与subtest分列、重叠执行不相加。

| 记录 | 方法 / subtests | 结果 | 解释 |
|---|---:|---|---|
| cpu_hold_camera_01 | 90 / 192 | PASS | 主短CPU覆盖：阶段、事务、fresh/OFF/custody、注册及旧默认隔离 |
| 02 | 1 / 0 | FAIL | 新末反馈反例只改合成dq，未同步COM twist，被原source一致性保护提前拒绝 |
| 03 | 1 / 0 | PASS | 修正Q合成plant一致性；末actual hold失败撤销资格，custody保留，command/generation/request tick不增加 |
| 04 | 7 / 31 | PASS | prior/offline-review绑定、新profile/预算及独立reviewer |
| 05 | 27 / 63 | FAIL | 26方法通过；新线程Q一个子例重复已消费的nP clock，被原exact-next-clock准入拒绝 |
| 06 | 4 / 2 | PASS | 两个owner调度Q、正常闭环、末保持失败；相对05只改Q的synthetic next-clock |

06最终绑定131个直接Python输入，执行中哈希稳定；没有声称最终版本再跑90方法。开发辅助Camera端口54方法和随后8方法、control组34/108、8/18、18/49、8/0、5/0均PASS，覆盖有重叠。13次执行记录及26份JSON/TXT哈希见 `R/cpu_validation_summary.json`；全部原FAIL记录保留。

### 3.2 准备接线与 App01

首次prepare使用CPU03时因旧前置supervisor保留的投影失败而拒绝，未创建App。修复只把已接受前置的 `offline_review_02.json` 与原preflight/result/supervisor三件哈希同时绑定，未改旧失败、未重新读475MB历史raw。CPU04后正式App01获准启动。

App01拥有树49.360 s、physics122，Camera initialize=0、ON=0、无数据。首错 `CAMERA_INITIALIZATION_TIMEOUT`：原 `app.update` 已返回，但legacy owner仍在工作；主线程严格要求owner空闲且source为当前边界，因此连续错失合法初始化时点。原计数器在第121次检查触发超时，**实际 initialization_returns=121，超过120行政计数一格**；这项失败没有被写成“所有子预算通过”。

最小诊断只读App01新raw尾1MiB。owner120已退出，owner121于post121仍active；主线程失败后原deferred fail提前封存/关gate，随后owner121记录closed-gate次错及一条封存后的UNKNOWN区间。原自动reviewer报 `Sticky model deviation or first execution failure differs from raw history`，原因是seal内118 observed/0 unknown与封存后追加的UNKNOWN不一致。该现象不构成Camera、freshness或物理准入通过。

原 `MILESTONE_STOP`、preflight/result/supervisor及raw均保留；`R/attempt_01_scheduler_diagnosis.json`绑定原三件哈希、尾部offset/bytes/SHA及事件序列。未覆盖原reviewer错误，也未把App01改为成功。

### 3.3 同范围调度修复

新profile在原owner退出后设置Python Event；主线程原 `app.update` 返回后，只等待该既有owner完成并释放锁，再执行严格current-source/idle检查。每次wait至多1 s且受原初始化/采集/OFF/末反馈剩余墙钟约束；1 s不是新增物理硬失败阈值。wait不取得控制锁、不读native source、不推进physics/render、不新增controller listener、不移动或重复dispatch。

若owner仍忙，本次不做Camera/FSM查询与阶段修改；主线程fatal暂存，等原owner完整退出再封存，避免在事务中途关闭gate。初始化计数改为达到原120机会即受控结束，不检查到第121次；包含wait和Camera方法的原30 s窗口仍检查。原exact-next-source要求、物理/采集语义和预算均未放宽。

App02准入严格绑定该诊断、CPU06、原失败三件哈希、13项直接输入差异（5项生产/Q、8项证据/repro）和不变公共条件；不是对任意timeout开放重跑。唯一恢复槽已用完。App02 initialization在首次合法返回outer1/c1执行，前后counter/time相同，方法0.032 s、机会计数1；fresh b仍为2。

## 4. App02：同controller保持与末反馈

actual source为1657/1657完整、partial0；原 `simulation.update_articulations_kinematic` 1657次且全部返回。c0=1025一次 ActualOnly→active 转交后，generation从1连续至632；原actual-only实例retired，active identity不变。原reference四秒后clamp至固定WORLD goal，initial_q、previous继承与trust不重置。

下表按**反馈时的phase**归类；generation对应其已提交命令。误差均为实际固定goal误差，表中取该段最大值。

| phase | 命令 / generation | 提交c → actual c | 位置误差max mm | 角误差max rad | abs(dq)max rad/s | 事务与source引用 |
|---|---|---|---:|---:|---:|---|
| ARM_POSITIONING | 1…600 | 1025…1624 → 1026…1625 | 4.821338110；终点0.024482702 | 0.003492948526；终点0.0000145481040921 | 0.003809873248；终点0.000498307229 | source seq66283…114258；末commit114277、feedback114337；positioned114341 |
| HOLD_CAPTURE | 601 | 1625 →1626 | 0.0243047354 | 0.0000145682581267 | 0.000505005184095 | source114338；commit114361、feedback114424 |
| HOLD_OFF | 602…631 | 1626…1655 →1627…1656 | 0.0240340399 | 0.0000145999435102 | 0.000543490459677 | source114425…116778；commit114444…116797、feedback114509…116858 |
| FINAL_FEEDBACK | 632 | 1656 →1657 | 0.0152898337 | 0.00000792333331576 | 0.000504528405145 | source116859；commit116878、feedback116940；final source116941 |

632行独立重算表见 `attempt_02/arm_interval_table.json`。所有source COMPLETE、hold_failed=0；双setter各632次且返回，post-submit两类target读回匹配后commit，actual反馈各跨一个物理区间。必要identity、finite、geometry/contact、source/控制守卫未失败；没有replay、rollback、重发或归零velocity target。

**FINAL行的committed=true表示命令632在c1656已经提交，不表示FINAL_FEEDBACK又发了一笔。** 主线程在c1656确认OFF时看到pending632，设置stop-next；c1657只处理其actual，普通request仍为631 tick，不调用已terminal request.observe_tick、不增加稳定窗口。final endpoint seq116943、terminal116944、seal116945；native final clock为 `[1657,13.808334053494036]`。具名末端证据已独立绑定，旧last_sample标记未被推断补齐；单次末sample duration为NOT_RECORDED。

控制source失败会阻止依赖其状态的后续joint写入；Camera-only或当前hold失败保持sticky，阻止/撤销请求资格，有效source允许时仅有界OFF保持。CPU负例验证了这些分流；本次App02未触发它们，不能把synthetic异常覆盖称为真实故障演练。

## 5. Camera图形、fresh RGBA及OFF证据

安装只在当前fresh Stage的 `/World/CR12/link_6/SingleViewCamera` 创建Camera child，一个product为 `/Render/OmniverseKit/HydraTextures/CR12SingleViewCapture`。Stage ID为9223006，进程内对象身份被记录并持续核对；ID只作本次对象一致性，不能当永久native handle。

实际位姿读取从Camera、link_6、CR12至World的每级均为 `USD_LOCAL_PARENT`，各级Fabric world/local不存在；这是本次engine-published读回证据，不是从参数名 `usd=True`推论。没有manual publication、refresh、flush或动态写Camera世界pose。两次查询分别绑定arm source seq114338及114425，clock保持在c1625/c1626；expected始终独立由当前native link6与T_EC计算。

| 查询用途 | outer / c | 图形事件seq | actual/expected位置差 m | 角差 rad | 当前hold与资格 |
|---|---|---:|---:|---:|---|
| ON前 | 1625 /1625 | 114364 | 1.0187536400039326e-6 | 8.311463483046717e-7 | PASS |
| 接受数据前 | 1626 /1626 | 114447 | 2.012746501865231e-7 | 3.695127785327802e-7 | PASS |

原安装无resetXformStack，两次local矩阵相同，与期望的最大元素差约1.3160854e-7，低于原1e-6安装容差。两次optics/resolution相同：640×480、pinhole、fx=fy=554.2562866210938、cx=320/cy=240，clipping约0.01…10m；focal=0.031176915764808653m，aperture约0.036×0.027m，fStop=0。原helper及独立review逐项检查通过；actual/expected位姿容差为1e-4m/1e-4rad，与Scanner任务2mm/0.25°判据各司其职。曝光精确pose仍UNKNOWN；metadata中的receive-time actual/图形上下文不是精确曝光pose。

请求身份为：

```text
goal_id    = 086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b
attempt_id = attempt_02
capture_id = attempt_02_capture_1
```

源frame与rational source time、physics time、Camera rendering_time和receive wall分别保留，未混为同一时钟：

| 事件 | outer / native c | 原始事件seq | 关键事实 |
|---|---|---:|---|
| pre-PLAY prepare OFF | 0 /0 | 13 | product立即false，prepare false；原Camera与独立observer各保留 |
| initialize_off | 1 /1 | 118 | 方法前后physics不变；readback false，初始化业务事件0 |
| POSITIONED / capture_starting | 1625 /1625 | 114341 /114342 | monotonic 68261.593 /68261.609；采集窗在图形准入前开始 |
| 唯一begin/ON | 1625 /1625 | 114366 | baseline0；ON rational1649/30；monotonic68261.687 |
| 唯一数据接受 | 1626 /1626 | 114448 | frame1650、rational1650/30，buffer rendering_frame1650；monotonic68261.953 |
| 唯一业务OFF | 1626 /1626 | 114449 | false＋pause；global baseline frame1650，OFF同域源时刻55/1，Stage9223006；monotonic68261.968 |
| 首次OFF确认 | 1656 /1656 | 116881 | 30实际机会、quiet30；最高token1680@1680/30；OFF后约8.032s |
| 末反馈与terminal | 1657 /1657 | 116940 /116944 | 不发下一命令；继续监视至31机会/31quiet、inflight0 |
| 保存 / release | 1657 /1657 | 116951 /116952 | monotonic68270.406 /68270.421；有效release一次 |

数据在capture_starting后约0.344 s收到。Camera rendering_time为 `13.55000070668757`，像素接收wall为 `1792911148.004343`；observer同事件记录接收wall `1792911148.0073442`，两者角色不同。SDG rational55 s不被换算为physics55 s。没有修改时间戳制造freshness。

OFF机会来自当前Stage既有GUI product的真实global事件；OFF baseline的global_notification_index为1627，后续消费frame1651…1681。一个完整outer最多消费一个新增token，同outer多余token不留待以后补quiet。首次确认30/30，末尾31/31；global重复最高通知1、discarded_candidates0；owned notification1/unique completion1/duplicate0/late0/confirmed后新增0。关闭期间没有新owned completion使quiet归零，也没有用release或退出充当OFF确认。一次请求不意味着整轮只render一帧。

prepare/product/Camera/initialize/begin/业务OFF/release有效次数各1，RGB和ReferenceTime对象各一次绑定；原Camera回调与独立observer保持。switch记录依次为 created_immediate_off=false、prepared_off=false、initialized_off=false、capture_on=true、capture_off=false、release_off=false，六条requested均等于actual：底层false写入/读回记录5条、true1条，业务OFF仍为1。

lifecycle直接计数 request_resume=1、request_pause=1；初始化pause和release pause在正常完成路径各执行1次。因此项目接线的pause路径合计3次由源码路径及返回证据支持，**不是全installed pause计数器实测**，prepare不调用pause。首次PLAY前及initialize前没有独立is_paused快照，实际paused状态及PLAY-resume次数为UNKNOWN；installed Camera的timeline订阅在initialize时才注册，本次PLAY先于initialize，不能虚构一次pre-init PLAY resume。初始化返回实际updates=false；ON前实际assert paused、resume后实际assert not paused均通过。初始化owned product事件为0，未将初始化帧作为业务数据。

## 6. 不可变数据、文件和独立复核

实际文件：[rgba.png](../../../../../../../../logs/scan_assignment/20261025_cr12_hold_camera/attempt_02/capture/rgba.png)；[metadata.json](../../../../../../../../logs/scan_assignment/20261025_cr12_hold_camera/attempt_02/capture/metadata.json)。

接受时先从实际Camera buffer独立copy，再转成bytes-backed readonly RGBA及metadata副本；后续buffer不能覆盖该custody。完成控制与OFF后保存，独占创建防止覆盖。正式PNG没有加工、替换或合成。

| 对象 | 字节数 | SHA256 |
|---|---:|---|
| 原RGBA像素 / 独立解码像素 | 1,228,800 | `108d06f87c46e533051e21f421012240b7f1cc0d3aa055a938f1e7861875bc8c` |
| `attempt_02/capture/rgba.png` | 2516 | `55cc9edee96c8a1de209f5bf1f2fd63abc68cce69bf413891d620593065b74bd` |
| `attempt_02/capture/metadata.json` | 41126 | `0a8bf2a8c4b95f5326dcbe7b7e0c0af00f2b29ab7a63acd1d56bfd7e2d2bb615` |

独立Pillow解码为640×480 RGBA uint8，像素hash一致。报告投影11项交叉检查包括三ID、ON baseline/time、源frame/time、metadata资格及像素对应，全部成立。PNG人工查看为黑色外观，这个观察不追加质量验收门；也不能由接口PASS反推有场景纹理或物体可见。

App02所属树退出后，原supervisor对489,026,484 bytes新raw进行一次完整独立解码，重建632事务、阶段、实际source、保护、图形、ON/data/OFF、末端及seal。CPU后处理178.625 s单列。seal前缀byte_end488,693,755、lastseq116944、SHA `f3b801e3d652ec18be37aeab21e769199bb8f97a87abaad98d9be9ce54288a37`；完整raw未被报告脚本重复全扫。

为补充自动reviewer未导出的ON baseline，报告投影仅再读**本次新raw首2MiB＋尾16MiB，共18,874,368 bytes**，记录offset/length/SHA，不当成另一轮完整独立验收。`camera_event_projection.json` SHA为 `47ae198ec2f8cdf0d2ca3f0e92a9a6768eb06d39d755af031cb5fe5bb8054c33`。运行中另有少量有界尾读用于进度检查。没有重新提取旧475MB raw、600旧事务或全历史source。

## 7. 实际预算、诊断及资源收口

| 时间/阶段 | 原上限 | App01实际 | App02实际 |
|---|---:|---:|---:|
| App名额 | 2 | 1 | 1；累计2/2 |
| constructor | 180s | 11.859s | 8.859s |
| Stage准备 | 120s /120updates | 9.438s | 8.406s /11updates |
| PLAY | 850s /3720outer | 23.234s | 381.906s /1657outer |
| closing | 60s，包含于tree | 2.250s | 2.500s |
| 单App owned tree | 1250s | 49.360s | 404.203s |
| 两App tree累计 | 2500s | — | 453.563s |
| 退出后CPU独立复核 | 不属于owned tree | 6.656s | 178.625s |
| Camera初始化机会 | 120 /30s | **121，FAIL保留**；initialize0 | 1；方法0.032s |
| 定位 | 960ticks | NOT_RUN | 600 |
| HOLD_CAPTURE | 600ticks /60s，含图形 | NOT_RUN | 1tick；到数据0.344s |
| HOLD_OFF | 240ticks /30s | NOT_RUN | 30普通ticks；到首次确认8.032s |
| FINAL_FEEDBACK | 1区间 /10s | NOT_RUN | 1区间；请求至terminal约0.250s |

累计精确值为453.56299999999464 s，剩余墙钟2046.4370000000054 s，但**App槽为0，不得启动第三次**。阶段计时不是全部互斥区间，不能将各列简单相加。App02 owner等待1654次、351.435 s已包含在PLAY381.906 s和tree404.203 s内，不作免费warmup，也不再次累计。

| App02计数 | 实际 | 批准上限 /说明 |
|---|---:|---|
| fresh init b /前缀 | 2 /1023 | b2…4；前缀固定1023 |
| 普通request /含末反馈arm | 631 /632 | 1800 /1801 |
| measurement /drain | 1655 /0 | 2824 /4 |
| physics started/completed/pending | 1657 /1657 /0 | 2832；初始化/隐式推进均计入 |
| source acquisition / `simulation.update_articulations_kinematic` | 1657 /1657 | 每项2828；不是app.update的3720上限 |
| carrier目标提交/返回/消费 | 903 /903 /903 | 每项903 |
| position /velocity setter | 632 /632 | 每项1801；均正常返回 |
| commit /actual反馈 | 632 /632 | 每项1801 |
| position /velocity target getter | 2289 /2289 | 每项4629；1657 source读＋632提交后读 |
| 原8项source getter | 各1657 | 各2828；get_coms另列static1，总1658 |
| 稀疏sleep native query | 2 | ≤3；固定row919/1023均API_REPORTED_FALSE，不代表持续保证 |
| 项目simulation控制view /articulation view | 1 /1 | 原view；不清点Kit内部manager |
| PLAY /Lab reset /显式simulate-fetch-render | 1 /0 /0 | 无新增推进或发布循环 |
| post-positioning outer /图形查询 | 33 /2 | 各≤1200；图形每outer最多1 |

App01 physics122，已durable的120条source均完整，sample_coverage.partial也是0；第121次source失败，实际覆盖不足，另有关闭/未完成记录。不能把这120条的零partial解释为覆盖全部122步。原计数差异与封存后UNKNOWN保留于诊断和原结果。

App02加速度诊断独立覆盖1655区间、gap0、unknown0；两次MOVE偏差均为 `base_linear_acceleration_mps2`，限0.1012：row695/c697为0.1030393947562796，row723为0.10447541006365692。依原已接受诊断处置记录DEVIATION后继续；没有临时改阈值。PARK仍NOT_ESTABLISHED，被动观察、只读handoff、实际arm transfer与定位成立；各层不能互相代换。

| 关闭事实 | App01 | App02 |
|---|---|---|
| owned进程 /角色 | 41：CORE9/AUX30/UNKNOWN2 | 40：CORE8/AUX30/UNKNOWN2 |
| 全owned退出 /残留 /强杀 | true /0 /false | true /0 /false |
| target /Conda退出 | 0 /0 | 0 /0 |
| 唯一非零进程 | telemetry PID26308，exit1 | telemetry PID1172，exit1 |
| 原core/resource结果 | FAIL /FAIL | FAIL /FAIL |
| app.close返回尾部 | NOT_OBSERVED | NOT_OBSERVED |

App02 39个exit0、1个exit1。telemetry镜像为本机 `.../omni.kit.telemetry-e51c7dc167fb713d/omni.telemetry.transmitter/omni.telemetry.transmitter.exe`，ownership经本attempt job确认，purpose仍UNKNOWN；没有为了通过而改角色、加白名单、禁用telemetry或另开App。`process_exit_pass=true`与`all_processes_natural_exit=false / resource_closeout_pass=false`分别保留，不把“全退出”写成“全自然0”。

App02 Camera release complete/errors=[]，source cleanup观察到；private整个App退出没有调用可复用Host释放协议。simulation stop返回和停止事件已观察，app.close仅观察到begin；末PD目标可能继续生效，未追加归零、刹车、wake或rollback。PHYSICAL_STOP仍STOP_UNCONFIRMED。

## 8. 命令、保护与交付范围

以下记录已执行的命令，**不是再运行授权**。工作目录固定为仓库根；Python实际为 `C:\isaacenvs\isaac45_harl\python.exe`，通过以下固定前缀执行。prepare和supervisor的运行输入、实际子进程argv及哈希见各attempt preflight/frozen文件。所有App均由root经现有owned supervisor串行创建。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera/repro/run_cpu.py 01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera/repro/run_cpu.py 04 test_cr12_hold_camera_registration.HoldCameraRegistrationTests test_cr12_hold_camera_supervision.HoldCameraSupervisionTests
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera/repro/prepare_hold_camera.py --attempt 1 --reason logs/scan_assignment/20261025_cr12_hold_camera/repro/attempt_01_reason.json --cpu logs/scan_assignment/20261025_cr12_hold_camera/repro/cpu_hold_camera_04.json
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_hold_camera.py --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera/repro/run_cpu.py 05 test_cr12_hold_camera_runtime test_cr12_hold_camera_supervision test_cr12_hold_camera_registration test_cr12_hold_camera_session
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera/repro/run_cpu.py 06 test_cr12_hold_camera_runtime.HoldCameraServiceRegressionTests.test_existing_owner_release_publishes_current_source_then_initializes_same_outer test_cr12_hold_camera_runtime.HoldCameraServiceRegressionTests.test_owner_wait_timeout_never_queries_or_mutates_source_commands_or_active_phase test_cr12_hold_camera_runtime.HoldCameraRuntimeTests.test_same_controller_position_hold_fresh_data_off_and_final_feedback_save test_cr12_hold_camera_runtime.HoldCameraServiceRegressionTests.test_final_actual_hold_loss_revokes_capture_without_request_tick_or_new_command
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera/repro/prepare_hold_camera.py --attempt 2 --reason logs/scan_assignment/20261025_cr12_hold_camera/repro/attempt_02_reason.json --cpu logs/scan_assignment/20261025_cr12_hold_camera/repro/cpu_hold_camera_06.json
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_hold_camera.py --attempt 2
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera/repro/protect.py
```

02/03同一末保持反例的完整选择器为 `test_cr12_hold_camera_runtime.HoldCameraServiceRegressionTests.test_final_actual_hold_loss_revokes_capture_without_request_tick_or_new_command`，用上述 `run_cpu.py 02`及`03`后接该选择器执行；03仅修Q数据。全部辅助CPU命令与来源在 `R/cpu_validation_summary.json`，按各自版本解释。

输入保护 `R/final_protection.json=PASS`：30个直接资产、15个已读installed输入、真实用户配置内容/size/mtime、已接受方案及其repro、历史报告等直接输入保持；旧大raw仅核对size/mtime，不重新读取。HEAD为 `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index SHA为 `b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`，均未变化。只允许本轮相关生产/Q及导航修改；未安装/升级依赖、修改installed/DLL/系统设置或AGENTS，未Git add/commit/tag/push/reset/restore/clean，未清理旧日志或恢复已删资产/checkpoint。

导航旧字节存于 `R/navigation_before/`。TASK_PROGRESS只新增本次交接，其后旧正文按字节保留；REPORT_INDEX只局部更新CR12当前状态/主报告并保留已接受设计入口。最终源码绑定、文档链接与导航范围检查见 `R/navigation_delta.json`。

当前需要用户/GPT审阅有限结果及其边界，不存在本轮继续运行所需的内部待办。资源FAIL、STOP_UNCONFIRMED、PARK未建立和两次模型DEVIATION继续明确保留；没有自动进入第二请求、完整Host/MRTA、扫描质量或训练任务。

## 9. 辅助证据对应

以下文件位置以仓库根为基准；原raw仅用于必要核验，通常先读小结果及本报告即可。

| 结论/检查 | 文件位置 | 关键字段/定位 | 用途与限制 |
|---|---|---|---|
| 正式权限与生产接线 | `E/_cr12_hold_camera_profile.py`、`E/_cr12_hold_camera_runtime.py`、`E/_cr12_hold_camera_supervision.py`及两个入口 | 显式profile、after_outer_update、run_legacy、final endpoint | 源码存在不单独证明运行成功 |
| CPU与失败修复 | `R/cpu_validation_summary.json`；`cpu_hold_camera_01…06.json/txt` | 各自source_sha256、方法ID、FAIL/PASS | SYNTHETIC；不累计重复覆盖 |
| App01原失败与诊断 | `L/attempt_01/preflight.json`、`result.json`、`supervisor_result.json`；`R/attempt_01_scheduler_diagnosis.json` | 初始化timeout、owner121、seal后UNKNOWN、尾1MiB绑定 | 原STOP和reviewer失败保持 |
| 唯一恢复准入 | `R/attempt_02_reason.json` | SHA `729b154b855bda35ddb4ebbe9581edd2e120328b83b915d0d323a1008ef03a16` | 只准许本次调度接线恢复，不开放任意重跑 |
| App02完整独立验真 | `L/attempt_02/supervisor_result.json`、`result.json`、`arm_interval_table.json` | transfer_validation、hold_camera、terminal proof、632行 | 有限真实闭环；资源仍FAIL |
| Camera详细事件与ON/OFF | `R/camera_event_projection.json`、`report_numbers.json` | bounded raw ranges、event_nodes、11项交叉检查 | 有界报告投影，不替代完整review |
| 真实保存数据 | `L/attempt_02/capture/rgba.png`、`metadata.json` | 三ID、frame/time、qualified、像素SHA | 只验证RGBA接口与数据链 |
| 预算/退出 | `R/runtime_budget_closeout_summary.json`、`R/app_ledger.jsonl` | 2/2、453.563s、原角色与exit、两条DEVIATION | 无剩余App；不以全退出替代资源或物理停止 |
| 输入/历史保护 | `R/baseline.json`、`final_protection.json`、`navigation_delta.json` | 直接输入、HEAD/index、旧导航字节/局部链接 | 非全仓/全安装库存 |

