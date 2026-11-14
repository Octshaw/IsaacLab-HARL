# CR12 demo：RTX 兼容光学表示正式接入与一次采集验证

日期：2026-11-13。工作树基点仍为 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`；保留全部既有未提交工作，无 Git 写操作。

## 1. 结论与范围

**正式中央相机路径的投影尺度修复取得本次原生支持。** 唯一新 App 中，nearest 实际选择 r0/t1、r1/t2；r1/t2 到位后取得 fresh RGBA、原始 PNG、authority Complete、receipt、Camera 退役和 adapter 退役各 1。实际绿白靶板横向占 **279px**，名义 K＋本次实际几何/Camera 位姿预测 **278.0542px**，差约 0.95px（边缘识别约 ±2px）。不再出现此前约 1.6 倍宽度。

整体独立复核 **verified=false / complete=false**：预定 operator-stop 后 `m2_next_update_blocked` 缺 active outer epoch。业务子复核 verified=true；source STOPPED 未观察、私有清理未执行，停止证据 FAIL。所属进程自然退出、无强杀、资源关闭 PASS。上述不同事实不能合并为总 PASS。

本次只跑 `central-camera-check` 首个完整请求短测。`integrated-demo` 已启用同一兼容表示、其原安装保持，但本轮未原生运行该入口；不宣称新光学版本已 4/4、所有视点已校准或实物内参已标定。上一轮[静态 A/B 证据](CR12_CAMERA_PROJECTION_AB_NATIVE_RECHECK_REPORT.md)与旧 4/4 证据各自保持，不替代本轮结果。未进一步研究 RTX 内部 clamp。

## 2. 最小实现

| 文件（仓库根相对） | 本轮变化 |
|---|---|
| `scripts/environments/_cr12_camera_mount.py` | `VirtualCameraConfig` 显式 legacy/RTX 表示；`usd_optics` 同比缩放 f/h/v 及已有非零 offset；`create_camera_only` 在 product/init 前 author；`record/read_optics` 区分 nominal、authored、composed、API raw/10 与未读回的 renderer 投影 |
| `scripts/environments/_cr12_shared_task_scenario.py` | 可选 `camera_optics_representation` 沿 scenario/identity 传递；缺字段按 legacy 解释，不给旧 identity 补写新字段 |
| `scripts/environments/_cr12_integrated_demo_profile.py` | 两个显式 demo 工厂选择 `rtx_optics_scale100_v1`；baseline 不变 |
| `scripts/environments/_cr12_multi_robot_runtime.py` | 显式 optics 场景同样保存安装/光学 metadata；继续经 `plain` 进入原 custody，无冻结规则放宽 |
| `source/isaaclab_tasks/test/test_cr12_central_camera_check.py` | 扩展现有 CPU 测试，覆盖表示、历史兼容、真实 author fake USD、非零 offset、metadata 与调用顺序 |

| 入口/记录 | optics 表示 | 安装 |
|---|---|---|
| 裸命令 baseline、缺少新字段的历史 identity | `legacy_usd_optics_v1` | 旧虚拟安装，旧 record 完整保持 |
| `--scenario integrated-demo` | `rtx_optics_scale100_v1` | 原虚拟安装，未切到中央安装 |
| `--scenario central-camera-check` | `rtx_optics_scale100_v1` | 用户已确认的中央名义安装 |

未修改 WORLD 目标、靶板、相机轴转换、T_ES/T_SC/T_EC、裁剪、fStop、分辨率、照明、机器人运动、控制器、nearest/resolver、生命周期或停止合同。offset 如非零，和 aperture 同比乘 100，归一化主点保持；本次实际 offset 为零。无 task/robot/path 特判，无 1.61 补偿。

`prepare_camera` 先对两个独立 Camera prim author，再由原 CameraTeam 创建各自 product/initialize。本机安装 `isaacsim.sensors.camera/camera.py:372` 的 initialize 设置 product/分辨率与 annotator，未重写 f/h/v；本次正式采集读回进一步确认未被覆盖。旧默认读回行为不变；兼容模式按实际选择核对 f/h/v，保留既有 K/分辨率/裁剪检查，不放宽比较。

## 3. CPU、绑定与实际命令

针对性 `test_cr12_central_camera_check` **9 项通过（检查脚本墙钟4.020s）**：legacy 写入/record；新 f/h/v×100 与 K/FOV；非零 offset；两入口的安装/目标不变；正式 author 调用与两机 product 前顺序；正式 custody/PNG 往返及 NumPy 拒绝；旧缺字段 identity 往返。fake USD 和合成输入均非原生证明。

另将本轮修改前模块与当前 legacy `record()` 直接比较，相等；5 个文件 AST 通过。正式观察入口自身原有 CPU 检查 **38 项通过（146.562s）**，随后原 prepare 完成、新目录/新私有配置冻结。未新增资格矩阵。运行后 5 个文件哈希与本轮检查时一致；监督记录 `frozen_inputs_unchanged=true`、`source_config_unchanged=true`。

本轮唯一 App 命令（PowerShell；已执行，不是追加运行建议）：

```powershell
Set-Location 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario central-camera-check
```

沿用 GUI/D3D12、Camera Light 和现有双机显示覆盖；这些渲染条件可能影响扫描图像，不称为旁观窗口专用。外层 stdout/stderr 保存在下述 D；真实完整子命令在 G/run_command.json、R/command.json。23:04:02 启动外层，23:06:37 开始监督调用，23:36:58 所属原生进程结束，23:42:18 外层结束。原生进程树约 1820.828s，原有单遍归约 319.110s，含 CPU/准备总墙钟约 38 分钟；无第二 App、额外拍摄或四任务补跑。

## 4. 正式参数与原图

缩写均为仓库根相对路径：

- **D** = `logs/scan_assignment/20261113_cr12_demo_camera_optics_fix/`
- **G** = `logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_49671d6a/`
- **R** = G 下 `attempt_01/`
- **C** = R 下 `capture/robot_1/task_2/claim_0/20261113_cr12_fixed5s_handoff_gui_49671d6a_attempt_01_e0_r1_t2_claim0_capture/`

最值得查看：**D/task_2_projection_comparison.png**（原尺寸图上绘预测边界）及 **C/camera_rgba.png**（原始 RGBA，未修改）。

| 参数 | 名义模型 | USD authored | 本次 composed |
|---|---:|---:|---:|
| focal | 0.031176914536239792 m | 31.176914536239792 raw | 31.17691421508789 raw |
| horizontal aperture | 0.036 m | 36 raw | 36 raw |
| vertical aperture | 0.027 m | 27 raw（计算值26.999999999999996） | 27 raw |
| offsets | 归一化主点不变 | 0 / 0 | 0 / 0 |
| fx/fy | 554.256258422px | 等比例不变 | Camera 属性派生 K=554.256225586px |
| FOV | 60° / 46.826448893° | 名义不变 | 本轮不称属性 K 为独立 renderer 矩阵 |

640×480、pinhole、fStop=0，裁剪读回约 0.01–10m。Camera API raw/10 长度读回为 3.1176914215 / 3.6 / 2.7，存入 `api_stage_length_values`，没有覆盖名义物理长度。raw 数值只是本机后端兼容表示，不是实物镜头标定。两机 author 记录齐备；只有 r1 product 本次实际完成采集，不能把两机 author 等同两机都实拍通过。

正式身份：r1/t2、claim_token=0、request_ordinal=1；capture 为 C 目录同名 ID；Camera `/World/CR12_1/link_6/SingleViewCamera`；product `/Render/OmniverseKit/HydraTextures/CR12_R1_Capture`。source/rendering frame=3570，rendering_time=29.550001541s，fresh=true。原始 PNG 640×480 RGBA uint8；PNG SHA256、解码 RGBA SHA256 均与正式保存/custody 记录一致，无 resize/crop。

预测用名义 K 与本次记录的 actual world-style Camera 矩阵、t2 固定板四角。图像坐标公式为 `u=cx-fx*y_C/x_C, v=cy-fy*z_C/x_C`（+X前、+Z上）。四角约 `(459.029,337.321)、(180.978,337.317)、(180.981,142.681)、(459.032,142.685)`。绿白靶板左右边缘实际 x=181…459，含端点宽279px；预测宽278.0542px，比值1.00340。已亲自打开原图与叠图，t2 横条可辨、左右边界吻合，下缘被红白前景遮挡，因此不比较完整板高。±2px 是诊断不确定性，不是新 Complete 门槛。

位姿/几何来自原 idle/receive-time 缓存读回（source_clock约29.541668207s），非精确曝光同步；保持阶段 Camera 与 native link 组合读回误差约6.02e-7m、6.61e-8rad。这些只界定位姿来源与时间，不冒称逐光线精确标定。本轮未新增 CameraParams 订阅，**未独立读回实际 product 投影矩阵**；结论来自真实 PNG＋composed＋已有静态 A/B 的限定支持，不把属性 K 当 product 真值。

## 5. 业务、停止和资源分别记录

| 项目 | 本次事实 |
|---|---|
| 扫描业务 | r1/t2 fresh PNG、Complete、receipt、Camera退役、adapter退役各1；业务子复核 verified=true、errors为空；OFF读回保留在原复核 |
| 团队任务 | 1/4、ACK0；r0/t1仍定位，r1已按正式nearest认领t3并进入接续前缀；没有预置任务次序 |
| 预定停止 | 同capture四事实齐备，23:36:48.107发请求；runtime约2.04s后接收，sim29.816668222s、source3578；prior_first_failure=null、首事件为OPERATOR_STOP_REQUESTED，entry/native errors为空 |
| 整体复核 | verified=false/complete=false；`m2_next_update_blocked`，序列518049，`Missing or foreign active outer epoch`；只执行原有单遍raw归约，未二次扫描 |
| 停止链 | timeline stop已调用/返回；通用simulation stopped event观察到，但runtime/source STOPPED未观察，私有source_exit_cleanup NOT_EXECUTED，Camera最终device-release未执行；simulation_stop_status=FAIL。不得混淆通用事件与source回调 |
| 进程资源 | 原生target/Conda退出0；全部所属进程自然退出、remaining=[]、无强杀，resource_closeout_pass=true；App close调用已观察、返回未观察；监督器/外层退出1原样保留 |

23:43:41只读进程查询无相关 Python/Conda/Kit 进程，归约已结束。没有修复 active epoch、source STOPPED、私有cleanup或reviewer规则；资源PASS不覆盖这些缺项。

## 6. 收口与辅助证据

在本机 Isaac Sim 4.5/Kit106.5、当前中央安装、t2正式请求范围内，约1.6倍投影尺度问题可以收口为“兼容表示已正式接入且获得原生成像支持”。两个显式demo的配置接线已完成；未扩大为全部视点、实体标定、内部clamp根因或新四任务运行结论。无待实施的新增硬约束。保留历史A/B、旧4/4及全部工作区；本轮停止，不自动追加实验。

| 结论/检查 | 文件（使用上述缩写） | 关键定位及限制 |
|---|---|---|
| 本轮改动/CPU | D/repro/before/、D/cpu_result.json、D/implementation_check.json；G/repro/cpu_observation.json/.txt | 前字节、9项、legacy相等、5文件哈希；入口原38项，非原生证明 |
| 绑定与启动 | R/preflight.json；G/repro/preflight_input.json、G/repro/private_config_before_app.json | 当前显式选择、新输入/私有配置；未修改旧绑定 |
| 两机author | D/camera_authoring_prefix.json | 本次raw首段有界提取，创建product之前；不是采集时composed |
| 正式原图/身份 | C/camera_rgba.png、C/metadata.json；D/capture_identity_and_source_check.json | 保存/解码hash、receipt、同capture停止身份一致 |
| 像素/参数 | D/capture_projection_review.json、D/task_2_projection_comparison.png、D/repro/review_capture.py | 源几何/位姿、预测四角、279px；非曝光同步、无独立product矩阵 |
| 业务及复核 | R/m2_independent_review.json、R/review_result.json、D/formal_result_summary.json | business verified=true，整体false、原错误未改写 |
| 停止/资源 | G/planned_capture_stop.json、G/observation_summary.json；R/result.json、R/supervisor_result.json；D/final_process_query.json | 停止缺项、自然退出及资源PASS分别保留 |
| 命令/退出 | G/input_command.json、G/prepare_command.json、G/run_command.json；D/observation.stdout.log、D/observation.stderr.log、D/process_exit.json | 完整命令和退出1；日志受本机忽略规则影响，不随新checkout自动出现 |

所有证据保持原位，不复制大raw到AgentRead，不生成全仓归档、不清理历史、不执行Git写操作。
