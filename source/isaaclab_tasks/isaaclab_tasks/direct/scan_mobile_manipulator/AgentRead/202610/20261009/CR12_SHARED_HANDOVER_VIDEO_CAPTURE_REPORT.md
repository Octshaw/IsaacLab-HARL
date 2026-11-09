# CR12 共享任务转交观察录像报告

首先观看：[中文字幕审阅视频（79.933秒）](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/video/shared_handover_review.mp4)；[无字幕源视频（77.933秒）](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/video/shared_handover_raw.mp4)。**文件可解码、时间连续，但约47秒后机位改变，70秒后底盘出画面；本次未满足全程固定全景要求。** 可先离线观察实际动作，不要求用户再启动GUI。完整业务已通过；人工观感待用户反馈。

日期：2026-10-09，Asia/Shanghai（UTC+08:00）。仓库：`E:\Project\IsaacLab_HARL`。本轮只读核实的已提交基线为 `main`、完整 HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`。解释器为 `C:\isaacenvs\isaac45_harl\python.exe`。

路径缩写：E=`scripts/environments/`；Q=`source/isaaclab_tasks/test/`；T=`source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`；L=`logs/scan_assignment/20261009_cr12_shared_handover_video/`，均相对仓库根。

## 1. 当前状态与授权范围

**本轮已使用 1/2 个 App 完成既有共享转交 case，并取得时间/帧序列完整的同次源录像；固定全景构图检查未通过。** 业务入口 PASS、目标 Python/Conda 自然 exit0、所属进程树全部退出。原监督器因将一条 INFO 音频设备移除通知误匹配为原生故障而 exit1；原记录保留，另行离线复用原完整谓词核对通过，详见第 6 节。审阅版的最终解码与画面检查见第 7–8 节；用户人工观感仍 PENDING，不写新的 GPT REVIEW PASS。录像帧计数通过不等于完整交付要求通过。

本轮目的为观察已接受的固定 `shared_m2n1 / shared_cancel_clear_handover`：A 到共享任务位，实际 ON 后取消并确认 OFF；A 保留原绑定实际退出，在 clear 窗口及 R/receipt 后退役；B 新 claim 同一任务并实际采集、保存、OFF、C；共同 terminal/rebuild/ACK 后自然退出。既有 [共享转交接触精度复测报告](CR12_CONTACT_FRESHNESS_PRECISION_AND_HANDOVER_RETEST_REPORT.md)及[提交准备说明](CR12_DUAL_EXECUTION_AND_HANDOVER_COMMIT_READINESS.md)是已接受基线，不重新 qualification 或回写历史失败。

仅增加默认关闭的旁观视口录像、同次输出与离线审阅版。保留原布局、非零初态、三段 24 秒 FK 运动参考及各自原到位保持、PD、effort、contact 数值契约、actual tube、clear/OFF、扫描产品、claim/receipt、成功和退出条件。没有训练、旧资格复验、依赖/驱动/系统配置修改或 Git 写操作；Phase B 仍 COMPLETE / GPT REVIEW PASS / CLOSED。

## 2. 观察实现与时间语义

录制使用既有 `/OmniverseKit_Persp` 旁观相机和既有 viewport，目标同时覆盖两台完整机械臂及交接区域。它不是第三个扫描 Camera/产品，不用旁观图像充当 A/B 扫描采集结果。

新开关为 `--record-handover-video --recording-ffmpeg <本机既有二进制>`，默认关闭。1280×720、30 fps；原物理步长 1/120 秒，正常每两 tick render，录像每四 tick 请求一次。Host 仅在既有 render 前后提供上下文，没有为录像增加 `step/render/app.update/pause` 或新等待窗。首 claim 前必须已有真实非黑、独立复制的 setup 图像且已向编码器提交；否则以 `recording_preclaim` 停止。构造阶段录像局部错误为 `recording_preparation`。

捕获回调在原调用线程复制 buffer、像素格式及真实 drawable frame identity；有界 CPU 队列和 worker 负责排序、写日志、编码。worker 不读 Kit/native/业务状态。记录 request/drawable/completion 的 global step、原物理 clock 与上下文区间；**callback 时刻不冒充图像的精确源仿真时刻**。本地 API 未提供精确 source simulation timestamp，这一项保持限制。

输出 PTS 固定为 `frame_index/30`，同时保留实际物理 clock。原生 clock 的 float32 dt 累积与理想有理数时钟存在微秒级差异，不能以整段累计误差超过 1µs 就宣布缺帧。helper 按相邻四 tick 的实际加法表示核对采样节拍，并记录实际 elapsed 与 PTS 的偏差；物理安全 clock 检查不因此改变。

缺槽只能明确沿用上一真实帧，并逐项记录；首个有效图像前的 unavailable 槽可显式裁去，不能裁去业务关键动作后压缩时间。成功要求已请求槽全部解决：`encoded_frames + leading_unavailable_frames == requested_frames`；总 missing≤3、连续≤2。缺帧过多、无可用首帧、队列/编码错误均锁存录像失败。业务中的录像 hook 异常保存在辅助字段，不改写扫描成功、authority 或安全失败。

在原 `sim.stop()` 前完成录像 finish，最多 10 秒排空与编码收尾；不为补尾帧再 render/step，不在 stop 后补 native 读取。原始 MP4 是未叠字幕的源画面，编码为 H.264，不声称无损原始像素档案。中文阶段字幕、图例与时间索引离线生成，不改变业务时间轴。

## 3. 关键文件与当前接口

| 文件/符号 | 作用 |
|---|---|
| [E/_cr12_visual_recording.py](../../../../../../../../scripts/environments/_cr12_visual_recording.py)，`VisualRecording`、`copy_rgba`、`sample_timing` | 真实视口异步捕获、独立像素、source frame 和区间、bounded queue/worker、MP4/JSONL/preview、辅助失败锁存。 |
| [E/_cr12_lifecycle_host.py](../../../../../../../../scripts/environments/_cr12_lifecycle_host.py)，初始化处约 217 行、`_video_boundary` 约 683 行 | 共享 Host 按开关构造一次录像资源；在原 render 两侧传递同 tick 的两机阶段、claim/delivery 数与原时钟。 |
| [E/run_cr12_shared_task_handover.py](../../../../../../../../scripts/environments/run_cr12_shared_task_handover.py)，`configure_parser:23`、首 claim 门槛约 171 行 | 默认关闭 CLI、显式现有编码器路径、`visual_recording_ready_at_first_claim` 及严格 ready 检查。 |
| [E/run_cr12_single_view_capture.py](../../../../../../../../scripts/environments/run_cr12_single_view_capture.py)，`_set_recording_view:366`、共同 finally 约 905 行 | 旁观取景、同次录像 summary；录像 finish 在原 stop 前，旧业务清理继续。 |
| [L/repro/supervise_cr12_handover_video.py](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/repro/supervise_cr12_handover_video.py)，`shared_preflight:78`、`recording_checks:146`、`retry_safety:223` | 复用已提交的完整业务/退出/Job/drain/private 检查；单独计算 business、recording、video 三种结果；最多两个明确选择的 App。 |
| [L/repro/prepare_video_preflight.py](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/repro/prepare_video_preflight.py)，`prepare:14` | CPU-only 创建本轮独立 preflight；不创建 attempt/private/App，不覆盖已有预检。 |
| [Q/test_cr12_handover_video_supervisor.py](../../../../../../../../source/isaaclab_tasks/test/test_cr12_handover_video_supervisor.py) | 录像与业务分离、原监督等价、时轴/缺帧/文件、重试拒绝、新目录/CPU 预检等针对性反例。 |
| [L/repro/render_handover_review.py](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/repro/render_handover_review.py) | 离线审阅版与阶段信息处理；不属于 runtime 输入冻结，不启动 Isaac。实际执行见第 8 节。 |

旧监督文件和历史日志不修改。新监督器在私有导入的工具模块内接线新的输出根和录像层；原 `completion_checks`、`supervise`、Windows Job 与 byte drain 实现复用。生产代码不导入 logs/repro。

## 4. CPU 证据与输入冻结

监督组最终 **17/17 通过，0.112 秒，exit0**；其中 16 项 CPU 行为/文件 fixture 检查，1 项原业务谓词/监督函数 AST 等价及 Job/drain 对象复用检查，不是 17 次 App。早期 15 项通过后补了离线可修复拒重试、独立预检落盘检查；只累计最终 17 个独立项。

本轮 [cpu_checks.json](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/repro/cpu_checks.json) 已记录最终 **52 个独立方法通过：48 个 CPU 行为方法、4 个 AST 检查方法**，子项和重复执行不另计。它们不等同于 52 次真实仿真/GPU 验证。

| 分组 | 最终方法数 | 耗时 | 内容 |
|---|---:|---:|---|
| helper | 20（19 CPU+1 AST） | 0.910 s | buffer/队列/时间/缺帧等；13800 名义 tick、3450 采样槽分别覆盖 double 与 float32 表示 dt；真实 CPU H.264 编码和全片解码。 |
| hooks/wiring | 15（13 提取函数 CPU fake+2 AST） | 0.322 s | 默认关闭、原 render 两侧接线、首 claim ready、观察故障与业务结果隔离及原清理顺序。 |
| supervisor | 17（16 CPU+1 AST） | 0.112 s | 本节上述完成、拒绝与原实现复用检查。 |

编码检查只使用 4 帧合成 CPU 图片，1280×720、30fps、libx264；全片解码通过，首解码 RGB `[159,28,18]`。这是编码链可用证据，不是机器人录像、构图或真实视口捕获通过。主执行者另以标准库 AST 解析九个本轮直接文件，九项通过；不计入 52 个测试方法。

已执行监督组命令（cwd=`E:\Project\IsaacLab_HARL`）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -B source/isaaclab_tasks/test/test_cr12_handover_video_supervisor.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -m py_compile logs/scan_assignment/20261009_cr12_shared_handover_video/repro/supervise_cr12_handover_video.py logs/scan_assignment/20261009_cr12_shared_handover_video/repro/prepare_video_preflight.py source/isaaclab_tasks/test/test_cr12_handover_video_supervisor.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -B logs/scan_assignment/20261009_cr12_shared_handover_video/repro/supervise_cr12_handover_video.py --help
```

另两组最后实际命令（同一 cwd，无 `--no-capture-output`）：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B source/isaaclab_tasks/test/test_cr12_visual_recording.py
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B source/isaaclab_tasks/test/test_cr12_video_wiring.py
```

以上均 exit0。此前按规范核对 `sys.executable` 为指定 harl Python；无 App/CUDA。预检包含本次 11 个直接代码输入、完整接受 HEAD、固定共享 profile、既有 FFmpeg 二进制及真实 CPU 证据的 hash。沿用原 protected asset 检查，不重做历史 23/45 项审计，也不恢复或生成资产。

预检所需六类布尔项为 `video_helper_cpu`、`video_hooks_cpu`、`video_supervisor_cpu`、`encoder_cpu`、`syntax_checks`、`no_runtime_started`。真实 CPU 证据完整通过后，首 App 前实际执行以下命令，exit0：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261009_cr12_shared_handover_video/repro/prepare_video_preflight.py --attempt attempt_01 --cpu-evidence logs/scan_assignment/20261009_cr12_shared_handover_video/repro/cpu_checks.json
```

## 5. 启动、预算及配置保护

本轮只能由主执行者明确启动一次主试验；第二次仅限已证明的录像/视角/采集/编码接线局部修复。监督器没有自动重试循环。即使有剩余额度，已有完整运动素材、字幕/封装可离线修复时也不得开新 App。native/未知 GPU、contact/geometry/tube/控制、扫描新鲜度或 authority 失败均停止。

App 构造≤180 秒、所属完整进程树≤2400 秒（含编码子进程）；工作阶段预留末尾 10 秒给 owned cleanup/drain。原 profile 上限不变：setup≤360、Host≤1120 transitions、任务≤13440 tick、总受控≤13800 tick，初始化 warm2 另计。离线后处理每次≤600秒。用 suspended Popen→assign Job→resume，持续排空合并 stdout/stderr，禁止按进程名杀进程；成功必须自然退出、全 owned tree 已退、无超时/强杀/原生 fault。

每个 App 独立新 attempt 和 private user.config。真实 source config 仅只读；private 只准既有窗口三项 0–3 子集变化，保留 source bytes/hash/mtime 与语义保护。GUI、`cuda:0`、cameras、UTF8、D3D12、DPI 两项沿用已接受条件；不改持久环境。已有 attempt、跨主题或跳号目录均拒绝。

本轮实际执行的主监督命令如下，工作目录为仓库根；原监督 exit1 与离线复核的区别见第 6 节。此处是历史执行记录，不授予再次运行：

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -u logs/scan_assignment/20261009_cr12_shared_handover_video/repro/supervise_cr12_handover_video.py --attempt-dir logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01 --integration-case shared_cancel_clear_handover --preflight logs/scan_assignment/20261009_cr12_shared_handover_video/repro/preflight_attempt_01.json
```

监督器使用继承并合并的子进程环境：`PYTHONUTF8=1, HEADLESS=0, ENABLE_CAMERAS=1, LIVESTREAM=0, XR=0`；实际目标解释器 utf8_mode=1。完整子命令为：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -u scripts/environments/run_cr12_shared_task_handover.py --usd-path 'E:\Project\IsaacLab_HARL\source\isaaclab_tasks\isaaclab_tasks\direct\scan_mobile_manipulator\assets\rokeaCR12\derived\fixed_lift0_v1\usd\cr12_fixed_lift0.usd' --output-dir 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261009_cr12_shared_handover_video\attempt_01' --device cuda:0 --external-forces-every-iteration on --enable_cameras --info --integration-case shared_cancel_clear_handover --gui-startup-diagnostics --record-handover-video --recording-ffmpeg 'C:\isaacenvs\isaac45_harl\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe' '--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0'
```

原启动 helper 在 App 前补入 `--/app/vulkan=false`；保留原 pre-App CUDA 顺序。该命令不是可任意重复使用的无限预算接口。

## 6. 实际运行与原监督误报的离线纠正

仅 App01，2026-10-09 **15:13:12.573–15:39:10.179 +08:00**；App 构造 **23.891 s**，所属全树 **1557.594 s（25分57.594秒）**，包含流式编码与退出，不是 78 秒墙钟实时执行。Conda PID27908、目标 Python PID21160，均自然 exit0；all_owned_processes_exited=true、remaining_owned_pids=[]，无超时、强杀或监督异常。experience 为 `apps/isaaclab.python.rendering.kit`，实际 D3D12，native 主窗口1440×900、旁观 product1280×720，GUI/cuda:0/cameras、UTF8和原 pre-App CUDA 路径通过。同次 Kit 文件为 `kit_20261009_151316.log`；日志行内 UTC 与文件名本地时间相差8小时。

入口 `CR12_SHARED_TASK_HANDOVER_INTEGRATION_PASS`，`case_work_pass/business_execution_pass/work_completed=true`，failures/secondary_failures 均空。受控 **9353 tick＝setup221＋task9132**，初始化 warm2 另计；**761 transitions、4676 render**，没有录像补步。setup 121稳定样本/约1秒；A 接近、A 退出、B 接近各3000 tick（24秒参考加原到位稳定过程）。原14个 float32/cuda:0 contact sensor 各覆盖9353步、9354次更新，实际跨32/64秒，原contact、geometry、actual tube、pose/physics及authority谓词均通过。本轮不以30fps录像替代120Hz守卫。

A 在第一次可能有效采集前取消，实际扫描更新/有效产品事件均0，未保存PNG；ON之后独立OFF确认成立，再保留claim完成退出、fixed clear、R/receipt退役。B新claim同task0、同冻结目标，取得一次640×480 RGBA uint8；source frame4862严格晚于ON4861，fresh=true、artifact_saved=true，随后OFF/C。首次OFF各30次quiet机会。terminal完成归属[0,1]，critic sidecar71维、ACK完成且pending0；安全逻辑rebuild前后物理时钟不变，资源按原顺序关闭。

11份冻结runtime代码运行前后未变；原8份保护资产通过。source user.config 字节/hash/mtime和语义均不变。private运行后由Kit新增一个 `/persistent/app/extensions/console/sources/omni.usd-abi.plugin` 布尔键，三项窗口值仍1440/900/false；这是本次private的正常写回，不能报告private字节未变，也未影响source保护。

**原监督失败必须保留：**原 `supervisor_result.json` 分类 `CR12_SHARED_HANDOVER_VIDEO_ATTEMPT_FAILED`，business=false、recording=true、video=false，外层监督 exit1。唯一失败项 `work_and_exit=false` 源于旧通用故障扫描匹配 `DEVICE_REMOVED`，匹配到 console:7200 / Kit:7033 的同一行：

```text
2026-10-09 07:32:13 [1,136,924ms] [Info] [carb.audio.notify] audio device notification DEVICE_REMOVED {device = 0xc57bd221, direction = playback, context = 0000029DA6708E00}
```

它明确属于 INFO 级音频通知，不能据此归为GPU设备丢失。新增仅CPU的 `L/repro/review_video_supervision.py`：全行严格识别这一类通知，重扫本次两份日志，重新调用原完整 completion/contact/recording 谓词。GPU/未知模块、Error、DEVICE_LOST或同一行附加故障内容均不排除。仅 `work_and_exit false→true`；其余10项原本即true。新 `supervisor_offline_review.json` 得到 **CR12_SHARED_HANDOVER_VIDEO_OFFLINE_REVIEW_PASS**，business/recording/video均true、remaining_native_fault_evidence=[]。14份相关原始证据前后hash一致，原监督/业务结果/日志不覆盖；原监督exit1与离线复核exit0分别记录。未修改历史监督器，未重跑机器人。

实际离线命令（仓库根）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -B source/isaaclab_tasks/test/test_cr12_video_offline_review.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -B logs/scan_assignment/20261009_cr12_shared_handover_video/repro/review_video_supervision.py --attempt-dir logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01 --original-supervisor-exit-code 1
```

新增6/6定向CPU反例通过，0.006秒；复核命令约1.993秒、exit0。它不生成视频或代替视频解码检查。

## 7. 取景、原始视频及事件时间

初始使用既有旁观 Camera `/OmniverseKit_Persp`，product `/Render/OmniverseKit/HydraTextures/omni_kit_widget_viewport_ViewportTexture_0`。初始 eye=(2.001657,-6.374946,3.471233)，target=(0.549169,-0.15,1.5)；原读到 focal18.147562、aperture20.955×15.2908，初始化代码未修改镜头参数。初始化时仅沿同一视线略后移，使五个名义路径采样所得视觉包络加余量入镜；不是新碰撞审查。源码未安排运行中换机位，但实际视频后段机位发生改变，见下一节；两台scanner Camera保持原配置。没有桌面、其他窗口或音频采集。

源视频 **2338帧、1280×720、30fps、H.264/yuv420p**，2338/30＝**77.933333秒**。request/completed/encoded均2338；missing、重复保持、leading unavailable、late callback均0，编码器exit0。首帧global4/native6/time0.050000003，末帧global9352/native9354/time77.950004065；采样跨度77.900004063秒，加末帧显示间隔构成MP4时长。实际clock对理想PTS最大偏差约4.063µs。PTS按frame_index/30排列；不是把25分多钟的墙钟录屏简单压速。

全2338条JSONL检查：索引及请求/完成顺序连续，global每4步、source frame16…4690每2帧、SWH222…4896每2帧；product相同，格式RGBA8_UNORM。request/drawable/completion所复制的时钟区间全部相同，延迟步数0；回调墙钟22.018–92.511ms，队列和pending峰值各1。实际源帧仿真曝光时间未由API提供，故只确认这些区间和帧标识，不将回调时刻称为曝光时刻。

以下视频时间为 `本次实际仿真时钟 − 首录像时钟`，显示到毫秒；字幕向后对齐30fps帧格，不能提前。clear、R及B claim分别保留，同tick按因果顺序列出。事件记录只含step时，用本次实际时钟步长插值得到表中仿真时间；不照抄上次预期时刻。

| 视频时间 | global step | 仿真时间/s | 本次事件 |
|---|---:|---:|---|
| 00:00.000 | 4 | 0.050000 | 双机setup保持的首张真实画面 |
| 00:01.808 | 221 | 1.858333 | setup完成；A claim并接近，B保持 |
| 00:26.808 | 3221 | 26.858335 | A到位、ON、无数据取消、请求OFF（同tick不同事件） |
| 00:27.300 | 3280 | 27.350001 | A OFF确认；保留claim开始实际退出 |
| 00:52.300 | 6280 | 52.350003 | A fixed clear成立 |
| 00:52.308 | 6281 | 52.358336 | A释放R/receipt退役，随后B新claim同一任务 |
| 01:17.308 | 9281 | 77.358337 | B到位并开启本次采集 |
| 01:17.317 | 9282 | 77.366671 | B实际获得本次RGBA并请求OFF |
| 01:17.817 | 9342 | 77.866671 | B OFF确认，最终保持 |
| 01:17.900 | 9352 | 77.950004 | 最后真实录像帧 |
| 01:17.908（日志） | 9353 | 77.958337 | B的C/receipt退役、terminal/rebuild/ACK |

**最后业务事件在最后真实sample之后1tick（8.333334ms），没有新增render。** JSON索引另标 `after_last_recorded_sample`；原MP4最后显示间隔不表示拍到了这一步。尾卡仅冻结最后真实画面并呈现日志结果。frame context里的runner粗略phase可能仍是WAITING_DATA，B真实FSM已在9342为SUCCEEDED_OFF；字幕按request events/FSM生成，不用粗略phase猜OFF。

## 8. 审阅版、离线检查与收口

后处理使用本机既有 imageio-ffmpeg 自带FFmpeg7.1、CPU libx264与ASS/Microsoft YaHei，没有安装、下载或GPU编码。实际命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261009_cr12_shared_handover_video/repro/render_handover_review.py --attempt-dir logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01 --ffmpeg 'C:\isaacenvs\isaac45_harl\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe' --supervision-review logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/supervisor_offline_review.json
```

exit0。每个FFmpeg子过程timeout600秒，实际字幕编码3.078秒，源/审阅版全片解码0.328/0.360秒，总工具墙钟5.854秒。raw为3,662,768字节、2338帧；review为4,366,979字节、2398帧，**79.933333秒＝原2338帧＋后期冻结尾卡60帧**。两份实际H.264、1280×720、30fps、yuv420p，无音轨；FFmpeg显示时长77.93/79.93为两位小数。主视频保留完整源时序，无删帧、插值、加速或新生成运动。raw仅指未叠字幕，非无损或业务扫描数据。

中文图例标 A/Robot0 左、B/Robot1 右，声明仿真时间1×、计算耗时另列。19个实际事件生成索引；短事件以“刚发生（日志，无额外停顿）”保留约1秒，不增加仿真驻留。尾卡明确后期冻结/业务结果/目标与Conda exit0，同时明确原监督exit1与离线音频误匹配纠正；未掩盖原失败。显式 `--supervision-review` 核对14份原始输入及review脚本、日志行与原退出事实，未提供时仍使用原监督结论。

后处理10/10针对性CPU测试通过（0.005秒）；补充review绑定与尾帧边界5/5通过（0.174秒），只跑新增类，没有重复累计旧10项。加上首App前52项及离线误报反例6项，本轮共73个独立测试方法；其中CPU编码仅证明编码链，真实viewport证据来自本次App。相关语法检查通过，未重跑历史53/64/202/182全套或9000tick名义几何。实际测试命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B source/isaaclab_tasks/test/test_cr12_video_postprocess.py
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B source/isaaclab_tasks/test/test_cr12_video_postprocess.py SupervisionReviewTests
```

### 实際画面检查：发现构图不满足要求

已实际查看源视频解码的4个关键帧（0、701、1402、2337）及少量后段/字幕拼图。初始、A接近、A退出均能看到完整两机、底盘及末端；不是单张静态图循环，未见黑画面或桌面内容。额外离线检查52/60/68/76秒：约47.07–48.17秒附近开始改变视角，70.27–71.30秒附近明显拉近，末段两底盘出界，机械臂上段与scanner仍可见。**因此不能判“固定全景全程PASS”或“始终无裁切”；两份视频作为带限制的实际观察材料交付。** 字幕可读，主运动空间上方无新增实时面板；2秒尾卡覆盖中心只用于结果说明。

定向源码核对：`_set_recording_view` 仅在共同reset前调用；本地 ByteCapture 按该viewport的drawable/result_handle/AOV资源取图，未发现Python层串入扫描Camera或延迟借用buffer的证据。但是同一render product允许改camera绑定，同名camera也可变位姿/FOV。helper只记录启动camera路径，未保留逐帧view/projection；`visual_recording_view.fixed_for_entire_task=true` 是**初始化配置意图，不是全程固定机位的运行证据**。同次日志在首段变化附近有菜单/PrimTransformModel和小型UI窗口记录，没有明确输入来源；不能据此归因用户操作、GPU故障或扫描相机切换。已向用户询问运行中是否调整视角，当前来源待确认。

裁掉的画面范围不能通过后期恢复，也不能用合成/补画伪造；未以另一机位或名义FK替换。由于目前没有证据确定是本轮录像接线导致，没有盲目使用第二App。本轮剩余额度不自动延续为新实验。

若用户后续确需重新取得固定全景，最小候选是在初始化后的**session layer**给旁观prim设置 `omni:kit:cameraLock=true`，并记录源帧view/projection与当前camera路径，检测改变后锁存观察失败。安装的 `omni.kit.manipulator.camera-106.0.3+d02c707b/.../viewport_camera_manipulator.py:214–222` 读取该锁禁用旋转/平移/缩放/飞行，本地test_viewport_manipulator.py:212–217亦使用该属性；不需要每帧回写camera、补render或改扫描Camera。它不能阻止任意外部USD写入/相机重新绑定。这只是针对已发现缺口的候选，**本轮未实施该锁、未启动App02**。

### 文档与修改边界

实际新增1个可复用录像helper，修改3个入口/Host接线文件（第3节）；Q新增5份针对性测试。L/repro新增本任务监督、预检、离线字幕与离线误报复核4个脚本。AgentRead只新增本Markdown，局部更新TASK_PROGRESS/REPORT_INDEX；没有把Python放进报告目录。视频/日志/repro受既有logs忽略规则影响，仅本机可用，不能暗示新checkout自带；未生成ZIP或大量未压缩帧。

本轮基于用户已提交的main/b8c04d87db4eb720e845b4ebe794761f44d59ea5，新增观察修改未暂存/提交；未改模型、扫描参数、动力学、控制/安全/authority、公共gate、依赖、驱动、真实user.config或历史失败证据，未训练。业务与进程退出结论通过，完整固定全景交付仍有上述缺口，用户最终人工观感PENDING。**已停止：先交现有视频供离线观察，不要求用户再跑GUI，不自动新增App/第二机位/实验/Git写操作。**

## 9. 辅助证据对应表

| 结论/检查项 | 文件位置 | 关键字段或定位 | 用途 |
|---|---|---|---|
| 可播放实际画面 | [review](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/video/shared_handover_review.mp4)、[raw](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/video/shared_handover_raw.mp4) | 2398/2338帧，后段机位改变 | 首要交付；非扫描成果，固定全景未通过 |
| 解码/事件映射 | [video_delivery.json](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/video/video_delivery.json)、[event_time_index.json](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/video/event_time_index.json) | metadata/decoded_frames、19events/after_last_recorded_sample | 时间线/离线结论，不替代用户观感 |
| 原帧关联 | [viewport_frames.jsonl](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/video/viewport_frames.jsonl) | request/drawable/completion/source/PTS | 无缺帧和源关联；未记录逐帧相机矩阵 |
| 实际构图问题 | [后段抽帧拼图](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/video/diagnostic_view_change.png)、[字幕检查拼图](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/video/caption_check.png) | 52/60/68/76秒；身份/交接/尾卡 | 显示后段变机位和裁切，不是新render |
| 原业务/退出/原误报 | [result.json](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/result.json)、[原supervisor_result.json](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/supervisor_result.json) | 业务PASS、原work_and_exit=false/exit1 | 保留未经改写的同次事实 |
| 离线纠正来源 | [supervisor_offline_review.json](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/supervisor_offline_review.json)、[复核脚本](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/repro/review_video_supervision.py) | exact audio exclusion、原谓词、14份绑定 | 仅纠正INFO音频误报，不替代构图验收 |
| 原命令与配置保护 | [command.json](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/command.json)、[config_runtime_summary.json](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/config_runtime_summary.json) | argv/env、source unchanged、private差异 | 真实启动参数及配置边界 |
| 同次日志 | [console.log](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/console.log)、[Kit日志副本](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/kit_20261009_151316.log) | console7200/Kit7033；D3D12行 | 原音频通知/业务顺序/实际后端 |
| B真实扫描成果 | [camera_rgba.png](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/robot_1/task_0/claim_1/camera_rgba.png)、[metadata](../../../../../../../../logs/scan_assignment/20261009_cr12_shared_handover_video/attempt_01/robot_1/task_0/claim_1/capture_metadata.json) | fresh/source4862/ON4861/OFF | 与旁观录像分开的真实扫描证据 |
