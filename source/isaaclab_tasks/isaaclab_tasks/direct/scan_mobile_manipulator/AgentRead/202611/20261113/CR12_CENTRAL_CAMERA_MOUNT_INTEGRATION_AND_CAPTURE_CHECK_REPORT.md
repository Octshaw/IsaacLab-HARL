# 中央相机名义安装接入与正式采集短测

2026-11-13。实际 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，使用当前工作树并保留全部已有改动；无 Git 写操作。用户已确认[原候选](CR12_CENTRAL_CAMERA_MOUNT_CANDIDATE_REVIEW.md)蓝点与 F/U，原报告“待确认”仅为历史状态。本轮以当前 OBJ/派生 USD 为准，不处理 STEP/OBJ 导出差异，不做实物标定；旧 4/4 成果保持。

路径均相对仓库 `E:/Project/IsaacLab_HARL`：

- `G = logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_b9a07034`
- `R = G/attempt_01`
- `D = logs/scan_assignment/20261113_cr12_central_camera_mount_integration`
- `S = scripts/environments`

## 实施与边界

独立选择 `--scenario central-camera-check`，仍使用 integrated-demo 执行 profile、根线/角 FD 诊断 v2、nearest、E1/M2/N4、五个合法 pair。新场景身份 `cr12_shared_task_m2n4_central_camera_check_v1`，文件 SHA256 `fd6dd52c5cc99037d10815e57b80927c5bb3dbc0ac4ab9b984118354e54c4cb7`。

原 Scanner WORLD 目标、初态、站位、路线、参考/定位时长、控制、到位/保持、Camera/OFF、W5 和行政预算均保持。未改资产、碰撞、裁剪、内参、材质或照明方案。蓝点仍在当前中央前框实体表面，没有外移或隐藏几何。

`T_AB` 表示 B 在 A 中，列向量，平移 m：

- `T_ES = [Rz(135°), 0]` 保持。
- `T_SC = [Rz(-90°), (0, -0.29635580444, 0.2455)]`。
- `T_EC = [Rz(45°), (0.20955519896351835, 0.20955519896351832, 0.2455)]`。
- Camera WORLD-style +X 前、+Z 上、+Y 左；原 WORLD-style→USD 转换只乘一次。

| 直接修改位置 | 内容 |
|---|---|
| `_cr12_camera_mount.py`、`_cr12_central_camera_check.py` | 显式名义安装选择，旧默认 record/变换保持；一次请求后的事件停止观察器及非阻断只读诊断 |
| 独立 `configs/cr12_shared_task_m2n4_central_camera_check_v1.json` | 同四个 Scanner 目标，只改变测试靶面及声明安装；无运行时重摆 |
| `_cr12_shared_task_scenario.py`、`_cr12_integrated_demo_profile.py`、`_cr12_demo_spec.py` | 新场景身份/安装贯通，复用同一执行预算；历史 identity 无新字段时恢复原安装 |
| observer、preparation、两层 supervisor、两个 run 入口 | 显式 CLI、真实源码与测试绑定、子入口按冻结选择；仍正式监督，无直接绕过或自动重试 |
| `_cr12_multi_robot_runtime.py` | 两台 Camera 的 author/expected/metadata 使用同一选择；沿原图形服务时机，每请求最多一次靶板/补充 view 读回 |
| `_cr12_multi_robot_business_review.py` | 新选择复核实际 Camera/native 组合与局部安装，复用原 1e-4 m/rad、1e-6 矩阵比较口径；不改变运行判据。历史默认分支不增加新安装判定 |
| `_cr12_demo_media.py` | 原小事件投影增加 Camera 退役；离线图标区分 Scanner goal / Camera goal / surface，原图插图注明最近一次已保存图及缓存时间 |
| `source/isaaclab_tasks/test/test_cr12_central_camera_check.py` | 5 项新增接线 CPU 检查，无 native 操作 |

停止观察器只在同一 capture 的 `m2_receipt`、`m2_artifact_saved`、`m2_camera_retired`、`m2_adapter_retired` 事实齐备后，通过原 `operator_stop_request.json` 生产接口请求结束。图像像素不是停止依据。使用原 runtime 消费/abort/关闭机制，不伪造 Complete、Release、ACK，也不把所有非零退出归为取消。

## 固定测试靶面及 CPU 检查

每块板启动前固定为 `P = S_goal * T_SC * TransX(1.2m)`；板的 X=0 为中面，前表面 X=−0.004m，故板心距离 1.2m、前表面距离 1.196m。尺寸 0.60×0.42×0.008m、四种图案、哑光无发光/无碰撞属性保持。

| 任务 | 新板中心 WORLD (m，展示舍入) | 对应图案 |
|---|---|---|
| t0 | (0.814908, 1.730599, 2.790051) | 红白斜纹 |
| t1 | (1.699255, −0.100617, 2.996739) | 蓝白竖纹 |
| t2 | (1.376209, 2.414982, 2.931800) | 绿白横纹 |
| t3 | (2.358515, 1.809949, 2.633784) | 黄白棋格 |

完整矩阵和前法向保存在独立配置和 `D/geometry_and_cpu.json`。CPU 核对四条名义中心光线均未穿过其他靶板；不是全视锥或机器人网格遮挡证明。原属性 K 预测正对前表面约 278.055×194.638px，不能以此替代实际投影。

新增 5 项 CPU 通过：变换往返/旧默认；固定场景与 identity；两机器人真实 author 函数（fake USD 端口）；生产 getter expected、metadata、独立 review；保存/交付/双退役齐备才停止，部分 JSON 行不提前消费，不看像素。第一次测试夹具误用了不存在的四元数函数，修正夹具后通过；未改生产求解/到位标准。

正式入口 34 项 CPU 通过，142.135 秒，包含原 19 个理想反馈接续前缀。`G/repro/cpu_observation.json` 保存真实检查及当前源码绑定；模型/合成反馈不是动力学证明。正式 prepare 返回 `prepared=true, process_created=false`，随后只创建本轮唯一一次 App。

## 原生结果

**本次未达到“保存、交付并退役一个真实请求”的目标。** 唯一 App 在 r1/t2 实际到位、保持、收到 RGBA 并确认 OFF 后，被本轮新增 metadata 的类型接线错误阻断；不是预定停止、不是黑图判失败，也不是控制/可达性失败。没有原始 PNG，不能判断图像内容。没有补跑 App。

优先观看 `R/observation_media/central_camera_check_review_pts.mp4`；安装关系看 `D/camera_panel_readback_overlay.png`。图中实际 Camera 来自 getter，靶板来自实际 Stage 读回，旁观帧与读回相差约一个物理步，明确非曝光同步叠加。

| 结果维度 | 本次实际结果 |
|---|---|
| 选择与动作 | nearest 自然产生 r0/t1、r1/t2；两机移动并定位，r1/t2 达到原 Scanner 到位/保持合同；r0/t1 停在定位中 |
| Camera | r1/t2 ON 29.541668s；29.550002s 接受一帧 480×640×4 uint8 RGBA，记录 source_frame=3570 及像素 SHA；OFF `confirmed=true, updates_enabled=false, quiet_opportunities=30, request_state=SUCCEEDED_OFF` |
| 原图、authority、交付 | PNG 0；Complete/receipt/Camera退役/adapter退役/ACK 全为0。像素在内存接收过，不等于有可查看的持久化原图 |
| 首错 | 29.816668s、source3578、`m2_main_service`：`Cr12ExecutionAdapterError: metadata_type: Unsupported metadata value: <class 'numpy.float64'>` |
| 预定停止 | 没有发出/消费 operator-stop；因为保存、交付、双退役的触发事实没有成立 |
| 独立复核 | 本次新 raw 单遍复核 `verified=true, complete=false, errors=[]`；只是失败前缀有效，不是短测成功。新安装两次 graphics 查询的独立核对通过 |
| 停止链 | 通用 timeline stop 返回及 STOPPED 记录存在；但 runtime source 的 STOPPED 回调未观察，`source_exit_cleanup.status=NOT_EXECUTED`、`physical_stop=STOP_UNCONFIRMED`、监督停止证据FAIL。不能用顶层 `source_cleanup=OBSERVED` 覆盖这一缺项 |
| 进程资源 | `resource_closeout_pass=true`、所属进程全部自然退出、无强杀、remaining_owned_pids=[]；target/owned conda exit0，supervisor及外层观察命令exit1。没有残留 App |

App所属运行约1762.234秒；没有改变预算。CPU准备、归约/视频时间另计。停止链缺项保留，没有开展关闭重构或修改reviewer。

### 新安装的独立读回

本次 metadata 在 `m2_camera_data` 事件中保存，虽未到 PNG 落盘，仍可核对软件安装。相机为 `/World/CR12_1/link_6/SingleViewCamera`，扫描product为 `/Render/OmniverseKit/HydraTextures/CR12_R1_Capture`。`Camera.get_world_pose(camera_axes='world')` 是独立 getter，未将 E×安装推导值冒充它。

| 比较（29.541668207s，global source3545） | 位置误差 | 朝向误差 |
|---|---:|---:|
| native E 派生 S vs 原固定 S_goal | 0.015719mm | 0.000869° |
| 独立 C vs S_goal×T_SC_new | 0.017856mm | 0.000867° |
| 独立 C vs native E×T_EC_new | 0.000602mm | 0.00000379° |

读回 C 在 S 中约 `(-0.000000118, -0.296355627, 0.245500563)m`，F_S≈(0,−1,0)、U_S≈(0,0,1)，支持接受的名义位置/方向已正确软件接入。细小误差是仿真反馈/图形读回比较，**不表示实物光学标定达到这些精度**；也不以对称条纹证明传感器U方向。

缓存 native 和图形读回的clock同为3545/29.541668207s；下一步接收RGBA的 `rendering_time=29.550001541s`，相差0.008333334s，不是精确曝光同步。source_frame=3570，通知时钟为3570/30=119s，不能与物理29.55s混为同一时钟。OFF记录中的局部请求step2521也不替代global source。所选旁观帧1772的请求clock为29.533334873s，是异步近邻帧。

新增有效投影材料：真实靶板 WORLD矩阵、mesh 5056点的实际local bounds和前面四角、扫描product身份、640×480、原光学属性/K及该Camera的 `get_view_matrix_ros`。本机API的view来自USD `ComputeLocalToWorldTransform` float32求逆，不是渲染器最终投影。最终renderer projection仍未取得；没有PNG，无法测本次靶板像素尺寸。属性K＋实际几何预测约278.054×194.640px，仅预测，不能据此修复或否定历史1.6倍差异。

### 类型错误定位与运行后修复

直接链为 `_cache_camera_context` 新增 `camera_installation=config.record()` → 接收metadata → bridge准备 `RawCaptureCustody` → `assignment_cr12_execution_adapter.py::_freeze`。新增记录含 NumPy 标量（translation/rotation及原bounds）；JSON日志能写入不代表正式不可变metadata消费者接受其Python类型。本轮最初测试只比较记录值，没有覆盖这个真实消费者，这是新增接线的测试遗漏。

App及原复核全部结束后，仅改为 `camera_installation=plain(config.record())`，复用runtime原有递归数值归一化，保留内容/单位，不放松 `_freeze`、安装容差或任何任务判据。补充正式 `RawCaptureCustody` 消费者测试：原NumPy记录实际拒绝；生产cache输出实际接受，矩阵值保持、custody像素不可写。6项CPU回归通过（2.537秒），像素为明确合成2×2数组，非原生/图像质量证明。

**此一行修复尚未原生复测，不能声称真实交付/PNG保存/预定停止已通过。** 失败运行版runtime与测试原字节保存在 `G/repro/runtime_bound_*`，哈希等于原preflight；`G/repro/post_runtime_metadata_fix.json` 记录旧/新SHA和CPU结果。原preflight、raw、错误、退出、账本均未改写，没有新prepare/attempt/App。

### 视频与可见范围

保留 `viewport_sampled.mp4` 原片及 `frames.jsonl`，1789个真实视口帧、墙钟跨度1728.852s。近似1×按请求仿真时钟映射0–29.800002s，最大请求间隔0.025s；不插值、不补造动作。结果页明确呈现29.816668s的类型首错，不添加成功片段或扫描图插图。

最终推荐 `central_camera_check_review_pts.mp4`：1280×720 H.264，约35.82秒，1791帧（1789实际帧＋两个静态结果页端点），实际帧PTS与原展示副本逐项相同。原展示副本的稀疏6秒结果页受B帧DTS影响，容器时长报告偏短；第一次离线重编码还因隐式60Hz时基合并一帧，保留但不推荐。最终显式1/120000时基、无B帧重编码修正容器时长，未改动作时间或生产媒体代码。`D/video_final_decode.json` 保存完整命令、解码和PTS一致性结果。

已抽看最终视频0.5、17、29.5、33秒：机器人及靶面可见、两机未严重裁切，机位无明显跳变。目标区多组文字较密，精确安装关系请看单任务标注图；未完整逐帧审阅。没有PNG意味着**自遮挡、是否拍对绿白板、黑图与像素尺寸均未能检查**，不能把未保存图称为黑图。

| 近似视频/仿真时间 | 实际事件 |
|---|---|
| 0.008/0.017s | Claim/正式移动开始 |
| 7.542 / 8.542s | r1到站 / 开始t2定位 |
| 15.750 / 16.750s | r0到站 / 开始t1定位 |
| 29.542 / 29.550s | r1 Camera ON / 真实RGBA到达、随后OFF |
| 29.817s | custody metadata类型首错，无Complete/保存/交付；视频末页说明 |

本次新raw由正式监督单遍复核；为确认OFF只按已保存byte offset读取其后1MiB及首错前2MiB，未重扫全流、未读取旧历史大raw。


## 可重复手动短测命令

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario central-camera-check
```

当前命令包含上述运行后类型修复；CPU已通过，真实交付/保存仍待新的用户运行授权或用户手动观察确认。每次新目录/私有配置，只启动一轮。该独立选择预定在首个完整采集请求退役后结束；仍可回启动终端按 Enter 请求原关闭链提前结束。等待关闭和归约后再手动运行。裸命令 baseline 与 `--scenario integrated-demo` 的旧默认安装及完整运行方式保持。本轮一次 App 额度不改变以后用户手动调用次数。

## 辅助证据

| 结论/检查 | 文件 | 用途与限制 |
|---|---|---|
| 几何及新增 CPU | `D/geometry_and_cpu.json`、`D/targeted_cpu.txt` | 名义几何及 fake-port 接线；不证明 native 可见性 |
| 正式输入和运行身份 | `G/repro/preflight_input.json`、`R/preflight.json`、`G/invocation.json` | 新场景/安装及真实源码/检查绑定 |
| 正式 CPU 和 prepare | `G/repro/cpu_observation.json`、`G/prepare_exit.json` | 34 项实际检查及无 App 准备 |
| 原始退出与关闭 | `G/launcher.log`、`G/observation_summary.json`、`R/result.json`、`R/supervisor_result.json` | 不能把资源退出与任务/停止回调混为一项 |
| 独立读回，无原PNG | `D/received_camera_event.json`、`D/review_received_prefix.py`、`D/capture_review.json` | 从本次已保存Camera数据事件提取；不是补造capture文件 |
| OFF证据 | `D/off_prefix_extract.json` | 原offset与3MiB定向片段；末条SUCCEEDED_OFF/confirmed=true |
| 运行后局部修复 | `G/repro/post_runtime_metadata_fix.json`、`D/post_runtime_metadata_cpu.txt` | 6项CPU，不修改旧绑定/结果，不含新App |
| 最终视频检查 | `D/video_final_decode.json`、`D/final_video_contact_sheet.png` | 所有PTS相同，抽看首中尾/错误页，非完整逐帧人工审阅 |
| 动作与时间 | `R/observation_media/`、`R/demo_events.jsonl` | 本次真实视口；近似仿真 1×，异步曝光与抽样限制保留 |
