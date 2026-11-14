# CR12 integrated-demo：任务、Scanner、Camera 与视频坐标语义核查

2026-11-13，Asia/Shanghai。SOURCE＋已有原生小记录＋离线数学/图像核对；**没有修改生产、正式测试、配置、资产，没有 prepare、新 attempt、App 或 Git 写操作。**

## 1. 结论与范围

任务要求 **Scanner 工作 frame S** 到达固定 WORLD 目标，不是把 Camera 光心放到 Scanner 标记上。S 与 link_6 的 E **同原点、轴向相差 Z 轴135°**。IK 用 S 残差；DLS 将 S 参考正确换为 E 参考；实际到位及保持将 native link_6 反馈换为 S 后比较原任务目标。未发现遗漏、重复外参或错误逆变换，也未发现四次采集的机器人/Camera 绑定串位。

Camera 是由 scanner visual 包围盒构造的**虚拟安装**，不是物理标定光心。其相对 S 平移约 `(0.169,-0.129,0.192)m`，距离约287mm，轴向与 S 一致。四任务保存的 **Camera 自身 getter 读回**与 `S_goal × T_SC` 接近；t1 光轴在这些读回中几乎穿过蓝白板心。不能据球笼外形或标记贴近末端，断言“控制错末端”。

但发现一个必须单列的未闭合项：**四张实际 PNG 的靶板尺寸约为记录内参预测的1.6倍**。这不是微米级位姿误差可解释的量。当前证据支持姿态/安装一致，尚不足以宣称实际成像投影与声明内参完全一致；也不能把全部疑问归为标签。本文不猜测具体渲染后端根因。

因此：主要解释属于用户所列 **C/D（工作frame与光心定义不同、标注/外观和历史插图）**；同时保留 **E（实际渲染投影缺关键读回）**。未证实 A 的控制frame错配，现有独立读回不支持 B 的刚性安装/Camera prim 绑错。原4/4、四次采集/交付/退役和ACK事实保持，不将其升级为光学标定通过。

路径缩写（均相对 `E:/Project/IsaacLab_HARL`）：

- `S/ = scripts/environments/`
- `G/ = logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_e39f2a8f/`
- `R/ = G/attempt_01/`
- `D/ = logs/scan_assignment/20261113_cr12_frame_semantics_review/`
- `I/ = C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/`

分支/HEAD实查 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`；已有开发工作树全部保留。直接核对的执行/相机/场景/控制源码、URDF、scanner OBJ及本地Camera/xforms安装源码与 `R/preflight.json` 绑定相符。唯一预期差异是 `_cr12_demo_media.py` 的运行后结果页修订：运行版保存在 `G/repro/demo_media_runtime_version.py`，哈希仍等于preflight；后处理版由 `G/repro/media_postprocess_revision.json` 说明。不是用当前未绑定代码冒称运行证据。

## 2. frame字典、外参与轴约定

全文 `T_AB` 表示 **B在A中的位姿**，列向量 `p_A=T_AB p_B`；平移m，运算角rad，表格角deg。WORLD为Z-up。这里WORLD物理坐标不是假定任意 `/World` 变换都为单位：现有样本与场景矩阵均已经是WORLD量。

| frame | 真实对象/路径 | 原点、轴与证据来源 |
|---|---|---|
| W | WORLD、`/World` 下的当前场景 | 场景JSON的WORLD目标、native link WORLD反馈；Z-up |
| E | `/World/CR12_{r}/link_6`，链末端link原点；不是COM或mesh中心 | `_cr12_mobile_native.py::sample` 的 `get_link_transforms`，按body名称映射；FK的最后link亦为link_6 |
| S | `/World/CR12_{r}/link_6/tool/scanner` 对应工作frame | `prepare_cr12_fixed_asset.py` 的tool单位变换、scanner Z旋转135°；实际控制反馈由E乘 `pc.T_ES` 派生，不另读这个Xform当传感器 |
| C | `/World/CR12_{r}/link_6/SingleViewCamera` 的WORLD-style frame | +X为前方光轴、+Z为上方、+Y向左；Camera自身 `get_world_pose(camera_axes='world')`。USD原生为−Z前、+Y上 |
| V | `/World/CR12_{r}/link_6/visuals/scanner_visual/mesh` | URDF visual origin与S相同，OBJ顶点乘0.001成为m；visual几何分布并不以该原点为中心。该mesh/路径在本次result显示修复记录中存在 |
| P | `/World/DemoTargets/t{t}`，子Mesh `Pattern` | 静态靶板中心；局部X为厚度、Y水平、Z竖直，0.6×0.42×0.008m；前表面在X=−0.004，正面法向−X；两面有图案、doubleSided，无碰撞/刚体 |

固定关系来自正式JSON完整精度、URDF、`_cr12_camera_mount.resolve_virtual_mount`，本轮实际重读OBJ并调用纯CPU安装解析确认一致：

```text
T_ES = [ Rz(135°), (0,0,0) ]
T_SC = [ I, (0.16892172241000003, -0.12942924499500003, 0.192403900145) ]
T_EC = T_ES T_SC
     = [ Rz(135°), (-0.027925398586003056, 0.21096599222564216, 0.192403900145) ]
T_WP = T_WS_goal T_SC TransX(1.2m)
```

安装helper先对OBJ应用scale及visual origin，再转回S，取 `x=maxX+0.02m`、`y/z=包围盒中心`。S中OBJ边界约 `[-.148956,-.296358,-.000000183]` 至 `[.148922,.0375,.384808]m`。V与S的frame原点一致，**几何中心并不等于S原点**；球笼外观对称轴也没有被证明是实际设备光轴。本次虚拟C刻意处于壳体的+X侧，不能把它称为真实设备标定。

轴变换是右乘
`A = [[0,0,-1],[-1,0,0],[0,1,0]]`：`T_WC_usd=T_WC_world·A`。本机Camera实现的 `W_U_TRANSFORM` 与A相同，getter乘 `U_W_TRANSFORM=A^-1`，没有再多转一次。`_author_transform` 向Gf写入矩阵转置，对应USD行向量语义；读回再转置。native link quaternion XYZW由 `_pose_xyzw` 重排为WXYZ；Camera getter本身返回WXYZ；未发现混用。

### 正确比较

`S_actual` 对 `G=T_WS_goal`；`E_actual` 对 `G·inverse(T_ES)`；独立 `C_actual` 对 `G·T_SC`。安装一致性另比 `C_actual` 与 `E_actual·T_ES·T_SC`。

反例说明：t1若错误地直接比较C与G，会得到约 **286.885mm**，主要就是正常安装偏置；直接比较E与G角度约 **134.9998°**，主要就是工作frame旋转。这两项都不是实际到位错误。正确往返变换的CPU数值误差为0mm、约3.3e−15°。

## 3. 执行、到位、采集与标记链

| 环节 | 具体消费者与已核对语义 |
|---|---|
| 输入 | `_cr12_shared_task_scenario.py` 解析并校验 `world_goal_frame='WORLD scanner origin and axes; T_WS column-vector transform'`，固定任务目标bytes/hash；`world_goal()/make_request()/validate_request()`把同一目标送入session |
| IK/参考 | `_cr12_demo_reference.py::TaskJointArcReference` 以 `FK(q,actual_base).link_6·T_ES` 对G构造残差；按实际初态求解，生成关节弧FK的S参考。20秒端点直接返回原G，不把近似IK端点改写成任务真值；没有Camera look-at替换 |
| DLS | `_cr12_task_station_planar_handoff.py::numpy_dls_actual`：实际E、参考 `S_ref·T_ES^-1` 都转入当前实际base坐标；用E位姿误差和E点Jacobian。`select_jacobian_adapter/adapt_jacobian`确认actor/COM语义，COM时加 `skew(R_WE·r_ECOM)·J_ω` 换至E点，再旋转入base，六臂列。S与E原点相同，不需再加S平移点项；C不参与此误差 |
| 到位/保持 | `_cr12_multi_robot_control.py::observe` 用 `scanner_from_ee(native link_6)`；`PoseMonitor.observe` 实际S对原G的2mm/0.25°、实际dq≤0.01rad/s，最终阶段121样本/≥1秒。reference误差用于独立跟踪诊断/守卫，不替代G到位。到位后 `check_arrived_hold` 仍比原G；retarget仍调用同一make_reference和monitor |
| Camera ON | `_cr12_multi_robot_runtime.py::_camera_tick` 将同一实际S对G误差、实际dq、stable_count/span送 `SingleViewRequest.observe_tick`，到位证据进入ARRIVED_HOLD_OFF；`_graphics` 又对当前反馈检查hold，安装/Camera关系读回后才服务既有ON流程。不是仅检查模型IK成功 |
| 实际图像 | `_cr12_camera_capture.py`以唯一product绑定 `Camera(prim_path=...,render_product_path=...)`；回调匹配product/frame和独立复制RGBA；`_save_delivery` 保存后逐像素验证PNG等于custody buffer。四份metadata有匹配robot/task/claim/product，未由Viewport截图代替 |
| 视频 | `_cr12_demo_media.py::render_copy` 的“tN Scanner”锚点为G平移，方向线为G的+X，长度0.23m；surface文字锚P中心。不是C光心或相机到靶心射线。投影用每帧drawable记录的view/projection/UV conform；无机器人反馈反向改任务目标 |

对应PNG来自r0的 `/Render/OmniverseKit/HydraTextures/CR12_R0_Capture`（t1、t0）与r1的 `.../CR12_R1_Capture`（t2、t3），Camera prim分别位于各自link_6。旁观视频则来自 `/OmniverseKit_Persp`，二者不是同一个Camera/product。

## 4. 保存读回的四任务复算

E：native实际getter经quaternion换算；S：该E乘固定T_ES的派生反馈；C：metadata `received_context.graphical_query.query.pose.actual_world_style_matrix`，来自Camera自身getter；G/P：配置名义固定WORLD量。C不是由同一个S乘外参算完再冒称独立验证。其getter通过本机xforms（Fabric-aware；当次lineage记录走USD local-parent组合）读取发布到图形侧的Camera，不是另一套物理测量或精确曝光pose。

| 任务/机器人 | S对G mm / ° | E对换算目标 mm / ° | C对换算目标 mm / ° | C与nativeE安装组合差 mm / ° |
|---|---:|---:|---:|---:|
| t1/r0 | 0.010300 / 0.000651 | 0.010300 / 0.000651 | 0.012439 / 0.000672 | 0.000747 / 0.0000249 |
| t2/r1 | 0.015719 / 0.000869 | 0.015719 / 0.000869 | 0.017951 / 0.000871 | 0.000669 / 0.00000731 |
| t3/r1 | 0.024876 / 0.001110 | 0.024876 / 0.001110 | 0.028899 / 0.001147 | 0.001114 / 0.0000442 |
| t0/r0 | 0.019185 / 0.000841 | 0.019185 / 0.000841 | 0.021546 / 0.000866 | 0.000995 / 0.0000354 |

原报告“微米级Scanner误差”就是上述 **接收缓存native link_6→S派生反馈**相对固定G，不是FK解残差，也不是直接Camera误差。四份缓存fixed_world_goal与正式JSON目标完全一致，S与E·T_ES一致；local USD mount记录pass且reset_xform_stack=false。这里没有引入Camera专用任务到位容差，也未把2mm/0.25°移作新Camera硬门。

### 时刻不能混称曝光同步

| 任务 | ARM开始 sim s | 缓存source/Camera图形读回（同clock） | Camera ON sim s | 图像rendering_time sim s | Complete/保存 sim s |
|---|---:|---|---:|---:|---:|
| t1 | 16.750001 | 4530 / 37.750002 | 37.750002 | 37.758335 | 38.016669 |
| t2 | 8.541667 | 3545 / 29.541668 | 29.541668 | 29.550002 | 29.816668 |
| t3 | 37.700002 | 7044 / 58.700003 | 58.700003 | 58.708336 | 59.016670 |
| t0 | 66.450003 | 10494 / 87.450005 | 87.450005 | 87.458338 | 87.716671 |

`PoseMonitor`的最终稳定窗口合同为20秒参考后1秒；result保留的最后任务t3/t0 positioned_feedback实际均是local step2520、stable_count121、span1.000000052s，与各自ON时刻相同。t1/t2早期positioned_feedback不在最终session小摘要中独立保留；本轮未为其扫描raw，不能把由代码合同/ON和旧复核支持的稳定过程写成新提取了121个实际样本。“第一次瞬时进入容差”的确切tick本轮未定位。

t1 source_frame=4555，源事件有理时间4555/30=151.833333；t2=3570/30、t3=7069/30、t0=10519/30。这是渲染源事件时间域，**不是37.7583等物理仿真时间，也不是视频播放秒**。本机Camera回调通过 `get_sim_time_at_swh_frame(frame_number)`另取rendering_time。各PNG的该时间比缓存反馈晚一个约1/120秒；接收时复制缓存，不能补称同一曝光pose。

t1 Viewport原编码帧2265请求 `completed_time=37.750002`、`started_time=37.758335`，当时pending=1；请求墙钟1794504130.769663，回调1794504131.335260。t1数据接收墙钟1794504130.865679。旁观回调并不与Camera曝光同步。本轮下面的旁观叠图只画固定**目标**，不把它当同步实际pose读回。

## 5. t1 光轴、靶面与原PNG

按独立C读回、P配置（本次result保存的authored_world_matrix也与之相同）计算：

- C→P板心约1.2m，光轴与板心方向夹角 **0.001074°**；与P的+X夹角约 **0.00067°**，与正面法向−X约 **179.99933°**，即从正面朝板照射，而非背向靶板。
- 中心射线与P中心平面交点的板内偏移 `(Y,Z)=(+0.015082,-0.016682)mm`，合长约0.02249mm。轴向符合换算后的目标关系；t0/t2/t3中心夹角同为0.0014°量级至0.00192°。
- 以记录内参 `fx=fy=554.2562866px, cx=320, cy=240`、640×480、front face X=−0.004m投影，t1板心约 `(320.007,239.992)`；四角外框 **u=180.979…459.035，v=142.672…337.312**。CPU具体四角保存在D JSON，不能把预测画框当实际渲染读回。
- 原PNG蓝色像素包围框为 **u=96…543，v=84…395**（含边界抗锯齿/降噪，约1–2px测量不确定）。其他三图同样约447×313px，对照预测约278×195px；约1.60–1.61倍，远大于这些边界不确定。原PNG未裁切/缩放后保存，metadata shape为480×640×4， `_save_delivery`逐像素检查保留像素。这不能归因于展示插图缩放。
- t0红白邻板按记录K投影四角约 `(520.240,288.121),(404.388,264.422),(428.203,135.634),(539.538,179.460)`，本就与t1视场相交，部分被较近的蓝板遮挡。实际原图右侧出现红板符合“邻板在视场中”的方向/遮挡关系；**精确边界仍受上述投影差异限制**，不以邻板入镜证明光轴歪，也不宣称记录K已准确解释它每个像素。

![离线诊断：原始t1 PNG、记录K预测与S/E/C/P关系](../../../../../../../../logs/scan_assignment/20261113_cr12_frame_semantics_review/t1_frame_semantics_diagnostic.png)

左图原始像素保持；黄色是记录K的预测板边界，橙色是邻板预测，青色为图像中蓝色区域边界；右侧是明确标注的CPU顶视关系，不是新的仿真画面。

### 当前投影证据边界

Camera API `get_intrinsics_matrix()`只是用USD focal/aperture和resolution计算K；`get_vertical_aperture()`又按水平aperture及长宽比推导。metadata同时保存USD raw值：focalLength约0.31176916、horizontalAperture约0.36000001、verticalAperture约0.27000001，比值相符。**这些属性/getter不能独立证明渲染器最终使用了同一投影。** 现存media view/projection属于旁观Camera，不能拿来替代扫描product投影。

本轮未定位到相同PNG source_frame的扫描product实际投影矩阵、畸变/裁切与有效光学状态、以及该帧靶板实际WORLD顶点读回。静态helper author记录说明创建值，但不是曝光时几何读回。故“effective FOV较窄/有效焦距较大”只能作为图像尺度支持的解释层级，尚不能唯一认定某个focal clamp、单位问题、renderer override、几何scale或时序根因；没有为迎合图片反算一套K后宣布正确。姿态读回和PNG基本居中共同反对大幅光轴朝错的解释，仍不等价于曝光级完整外参/内参验证。

## 6. 为什么旁观画面容易被误读

![实际旁观帧上的固定目标离线投影](../../../../../../../../logs/scan_assignment/20261113_cr12_frame_semantics_review/t1_viewport_diagnostic.png)

本图使用原视频帧2265与该帧保存的drawable投影，画的是配置目标：S/E原点约 `(565.627,284.837)px`，换算C目标约 `(580.452,248.205)px`，P板心约 `(538.296,195.320)px`。Camera光心标记应落在壳体附近；Scanner标记落在更下方的link_6原点是当前定义的结果。S+X方向虽与C光轴平行，却因C有Y/Z平移，**从S画出的短方向线不必经过板心**；两者在旁观投影中不应强求重合。

视频右下角不是实时Camera feed：`latest`仅在 `m2_artifact_saved` 更新，之后持续使用该PNG。t1插图的源请求sim区间是 **38.016669–59.000003**，59.016670开始改为t3；r0早在38.016669已认领t0并进入下一段。此时“r0 t1 capture”说明旧采集图身份，不代表主画面仍在对t1拍摄。t0采集/保存发生在最后运动帧之后，仅出现在明确的结果页。对应关系没有伪造，但当前简短标签容易使人误认为实时画面。

## 7. 推荐及最小补证（均未实施）

**不建议改控制末端、任务WORLD目标或相机安装。** 先保留S控制合同；若以后改善术语，可把视频标记明确写成“Scanner工作frame目标”，另标注“虚拟Camera光心/光轴”；插图写“最近一次已采集图 r/t，采集sim时间”。只涉及离线媒体说明，不应重构控制器。若用户将来要求直接输入光学frame目标，应显式定义 `S_goal=C_goal·T_SC^-1`，这是另一项待审接口决定，不能本轮暗改。

对独立的投影尺度差异，最小补证是：在以后**另行授权的同一集成场景、一次到位采集边界**，保存产生该PNG的专属扫描product实际view/projection、resolution/裁切/有效相机光学状态，以及同边界P的WORLD矩阵/四角；与已存在的source_frame/Camera getter/原RGBA关联。尽可能复用现有回调，不另开physics循环，不需要为了取这一组量默认再跑整轮一小时。未有授权时不启动；若现有API不能取得实际投影，应明确它仍只是属性读回，不再循环验证。

这项缺口服务于光学解释，不新增运行准入、Complete像素质量门或以后的固定资格流程。没有修改任何硬约束。四任务执行事实有效；“完整相机成像参数与声明一致”当前仍未证实。

## 8. 复算、证据定位与交付范围

实际执行的CPU复算命令（不会导入Isaac/pxr或读取大raw）：

```powershell
Set-Location 'E:\Project\IsaacLab_HARL'
& 'C:\isaacenvs\isaac45_harl\python.exe' -B 'logs/scan_assignment/20261113_cr12_frame_semantics_review/repro/review_frames.py'
```

取单个现有视频帧的实际命令（只解码旧视频，不运行仿真）：

```powershell
Set-Location 'E:\Project\IsaacLab_HARL'
& 'C:/isaacenvs/isaac45_harl/Lib/site-packages/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe' -v error -i 'logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_e39f2a8f/attempt_01/observation_media/viewport_sampled.mp4' -vf 'select=eq(n\,2265)' -frames:v 1 -update 1 'logs/scan_assignment/20261113_cr12_frame_semantics_review/t1_viewport_source_frame_2265.png'
```

复算调用正式纯CPU `scanner_from_ee/ee_from_scanner/pose_error/resolve_virtual_mount`，记录真实样本、配置与独立getter来源。没有动力学或新原生验证；没有重放/重hash 6.7GB raw。原PNG、视频、metadata及旧报告未覆盖；本轮新增脚本/JSON/诊断图/四图联系表、本文和必要导航。D中产物受logs忽略规则影响，属本机证据，不暗示新checkout自动含这些图片。

| 结论/检查 | 文件与定位 | 用途和限制 |
|---|---|---|
| 当前成功结果/历史边界 | [v2实施与运行报告](CR12_DEMO_ROOT_TWIST_FD_DIAGNOSTIC_V2_IMPLEMENTATION_AND_RUNTIME_REPORT.md)；R/result.json | 保持4/4；不是内参标定证据 |
| 原设计意图 | [integrated-demo方案](../20261112/CR12_INTEGRATED_TASK_DEMO_SCENARIO_PLAN.md)；[旧单视点安装说明](../../202610/20261007/CR12_SINGLE_VIEW_CAMERA_CAPTURE_REPORT.md) §3 | 设计/历史依据，当前值重新读源码与metadata |
| frame与固定目标 | S/configs/cr12_shared_task_m2n4_integrated_demo_v1.json；S/_cr12_shared_task_scenario.py:132–145；S/_cr12_pose_control.py:204–215 | 原S目标、T_ES、pair站位frame |
| 控制/到位 | S/_cr12_demo_reference.py::TaskJointArcReference；S/_cr12_task_station_planar_handoff.py:148；S/_cr12_pose_control.py::PoseMonitor；S/_cr12_multi_robot_control.py::observe/retarget_positioning | E控制与S判定一致，不是把模型解当真实到位 |
| 独立Camera读回/PNG | R/capture/robot_0/task_1/claim_0/20261113_cr12_fixed5s_handoff_gui_e39f2a8f_attempt_01_e0_r0_t1_claim0_capture/{metadata.json,camera_rgba.png}；其余三任务精确路径在D JSON | metadata.metadata.received_context；不是精确曝光同步pose |
| 安装与绑定 | S/_cr12_camera_mount.py::resolve_virtual_mount/create_camera_only/actual_camera_pose/read_optics；S/_cr12_camera_capture.py::prepare/validate_frame；S/_cr12_multi_robot_runtime.py::_graphics/_camera_tick/_save_delivery | 固定安装及真实product身份；getter内参非最终渲染矩阵 |
| 本机API | I/exts/isaacsim.sensors.camera/isaacsim/sensors/camera/camera.py:463/508/1070/1118/1453；I/exts/isaacsim.core.utils/isaacsim/core/utils/xforms.py:84 | 相机轴、SWH时间、属性K与图形transform语义，安装源码与preflight绑定一致 |
| 外观/面板 | derived/fixed_lift0_v1/cr12_fixed_lift0.urdf的link_6/scanner_visual；S/prepare_cr12_fixed_asset.py:287；S/_cr12_demo_surfaces.py::author；R/result.json.carrier_configuration.evidence.demo_surfaces | visual/S原点与板创建值；没有原生曝光时顶点补证 |
| 复算与投影疑点 | D/repro/review_frames.py；D/frame_semantics_review.json；D/t1_frame_semantics_diagnostic.png | 完整数值、四图像素边界、正确frame误差、绑定检查；诊断输出不重签verified |
| 视频时序/对应视角 | R/observation_media/{frames.jsonl,display_frames.jsonl,display_timing.json}；R/demo_events.jsonl；D/t1_viewport_diagnostic.png | 原帧、回调投影、历史插图区间；不声称曝光同步 |

工作停在评估交付。是否改媒体标注、是否补扫描product投影，由用户/GPT审阅；本轮没有自动进入修改或原生运行。
