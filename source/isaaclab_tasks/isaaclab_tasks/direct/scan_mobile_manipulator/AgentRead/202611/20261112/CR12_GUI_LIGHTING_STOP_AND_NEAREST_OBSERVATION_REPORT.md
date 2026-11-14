# CR12 GUI 默认照明、主动结束与 nearest 动作观察

执行于 2026-11-11 夜至 11-12，Asia/Shanghai。仓库 `E:\Project\IsaacLab_HARL`，`main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843` 加当前未提交工作树。本轮用户明确授权最多两次串行 App，实际创建 **A、B 各一次，共 2/2**；没有第三次、自动重试或 Git 写操作。

**已收口：默认 Camera Light 有实际画面支持；A 的预定停止经原关闭链完成；B 完成四任务，独立复核 verified=true/complete=true，资源关闭 PASS，监督退出 0。** 真实键盘 Enter 未由本次工具覆盖；视频仅抽看关键帧，动作细节留待用户审阅。下文分别报告这些结果。

## 先看本次动作

仓库根下 `logs/scan_assignment/` 的两个目录：

- **A**：`20261111_cr12_fixed5s_handoff_gui_ed6eccca`，短观察与预定主动结束。
- **B**：`20261111_cr12_fixed5s_handoff_gui_f7e5ac4e`，完整 nearest 观察。

首选 [B 动作视频（5 分 34.3 秒）](../../../../../../../../logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e/attempt_01/observation_media/viewport_sampled.mp4)。[真实启动画面](../../../../../../../../logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e/attempt_01/observation_media/startup.png)、[中段](../../../../../../../../logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e/attempt_01/observation_media/review_middle_frame.png)、[末帧](../../../../../../../../logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e/attempt_01/observation_media/review_end_frame.png) 可直接查看。另保留 [A 短片（3.7 秒）](../../../../../../../../logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui_ed6eccca/attempt_01/observation_media/viewport_sampled.mp4)。这些均为本轮实际视口，不是旧固定底盘录像或离线动画。

Windows PowerShell 播放 B：

```powershell
Start-Process -FilePath 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261111_cr12_fixed5s_handoff_gui_f7e5ac4e\attempt_01\observation_media\viewport_sampled.mp4'
```

| 视频 | 实际覆盖与限制 | 解码/抽看 |
|---|---|---|
| A：37 帧，3.7 秒，28,596 bytes | 约 31.09 秒墙钟抽样；初态至首段移动，末帧 request clock 0.600000 秒；预定停止时 physics 0.625000 秒。38 次请求中 1 次在关闭时尚未回调，未补帧 | 全片解码 exit0；开头/中段/结尾已看，两机完整入镜、照明可见 |
| B：3343 帧，334.3 秒，1,663,411 bytes | 约 3289.84 秒墙钟抽样；启动、两机移动、到站定位、采集所在执行区间及继续下一任务，直到末次完成附近。末帧 request clock 55.700003 秒，最终 physics 6686 步约 55.716670 秒；不声称拍到最后 ACK/GUI 关闭 | 全片解码 exit0，3343 个不同 drawable frame；开头/中段/结尾已看，两机均在画面内，未见严重裁切或这三处的意外换机位；末段两车部分相互遮挡 |

抽看的实际画面支持 Camera Light 下机器人可见、外观正常；这也与用户此前确认 visual 修复有效一致。不是逐帧完整动作审阅，不能仅凭 camera path 相同证明所有中间帧机位不变。末端细节较小、末段车体有遮挡，建议用户重点查看最后约 30 秒并自行调整 GUI 视角复看。

视频是 **墙钟抽样后压缩时间的记录**，不是实时播放：最多每墙钟秒请求两帧，仅随既有 Kit update 捕获；实际接受帧顺序以 10 fps 编码。`PTS=encoded_index/10`，未补帧、重复填充或插值。B 的视频相对墙钟整体约快 9.84 倍，但相对约 55.7 秒仿真动作是慢放，局部比例不保证恒定。请求/回调墙钟、physics clock 和真实 drawable ID 在 `attempt_01/observation_media/frames.jsonl`；API 不提供精确源图像仿真时间，请求 clock 不冒充曝光时刻。

## 两次运行与结果边界

| 运行 | 目的/停止原因 | 本次执行结果 | 关闭/复核 |
|---|---|---|---|
| A | 有画面且首批业务已推进后，发送一次预定 operator-stop | 0/4 Complete、ACK0；6 个完整业务块，73 个业务 interval、75 physics 步。r0/t1、r1/t2 均在 ROUTE | 停止请求被 runtime 接收，prior_first_failure=null；首错为 `OPERATOR_STOP_REQUESTED`，secondary/entry/native errors 为空。资源关闭 PASS，all_owned_processes_exited=true，remaining=[]，无强杀；目标/Conda exit0，监督/启动器 exit1 原样保留 |
| B | 未发送停止请求，按原 nearest 时域自然结束 | 4/4 Complete，receipt/Camera retire/adapter retire 各4、ACK1；4 PNG；557 D12、6684 业务 interval、6686 physics 步；first_failure=null | 独立复核 verified=true/complete=true、errors=[]；资源关闭 PASS；原生目标/Conda/监督/启动器均 exit0，所属进程全部自然退出，remaining=[]、无强杀 |

A owned 时段 `11-11 23:47:06.829–23:48:01.085`，54.25 秒。请求于 `23:47:58.427691` 写入，runtime 以 `gui_operator_stop` 接收，按原失败关闭链处理。交互 PTY 在创建 shell 时被 OS 拒绝，未产生额外 App；随后使用普通启动工具，停止通过同一个 `observe_cr12_shared_gui.request_stop` 接口发出，reason=`AUTHORIZED_A_API_REQUEST_NO_KEYBOARD`。**本次不覆盖真实键盘 Enter 环节**，stdin EOF 也未被当成 Enter。取消不等于正常四任务成功，非零退出没有改写。

B owned 时段 `11-11 23:49:06.545–11-12 00:44:30.155`，3323.61 秒（约 55 分 24 秒）。A 已完成关闭和归约后才启动 B；两者使用全新 group/private config，未修复、删除或复用 A 的记录。两份 preflight 的 **184 个 Python 直接输入完全相同，运行后仍匹配当前字节**。结果中的 r0:t1→t0、r1:t2→t3 是本次正式 nearest/resolver 的实际选择，不是预置顺序。

B 原监督归约耗时 558.109 秒，11-12 00:53:48 落盘；`review_result.json` 的原检查全部通过，`raw_decodes_this_call=1`，未另行重跑 raw 复核。A/B 启动前私有配置均为 SHA256 `8bfc571c…`，运行后分别改变为 `3a379ea5…`、`5d902e31…`；两次的全局源配置运行后仍与准备前一致。这直接支持“新启动不继承上次整份可写私有配置”。

本轮只运行当前 E1/M2/N4、原五个合法 pair、初态、WORLD 目标和正式执行/生命周期。11 月 5 日原正常成功仍成立；本次是新观察证据，不重开旧验收，不将照明/媒体问题转成机器人失败条件。

## 视频定位索引

以下是实际帧请求上下文首次出现该阶段的位置，误差受异步捕获边界影响。完整小表为 B 的 `attempt_01/observation_media/event_index.tsv`。

| 视频位置 | 已记录阶段 |
|---|---|
| 00:00–00:00.1 | 初态；r0/t1 与 r1/t2 开始移动 |
| 00:45.3 / 00:51.3 | r1/t2 到站观察 / 机械臂定位 |
| 01:22.9 | t2 的采集、完成与退役已结束；r1 开始 t3 |
| 01:34.5 / 01:40.5 | r0/t1 到站观察 / 机械臂定位 |
| 02:10.2 | r1 已进入 t3 定位 |
| 02:12.1 | t1 的采集、完成与退役已结束；r0 开始共享 t0 |
| 02:42.1 | t3 完成，r1 转空闲保持 |
| 05:02.7 | r0/t0 最后一次定位 |
| 05:34.2 | 最后一个真实帧，处于末次完成附近；最后 Complete/ACK 用执行记录核对 |

采集过程不保证有可见闪光；“采集已结束”由完成记录和实际 PNG 支持，不把该视频位置称作精确 Camera 曝光帧。本轮不进行扫描图像质量比较。

## 实施内容与使用方式

新增 `scripts/environments/_cr12_gui_media.py`；局部更新 `_cr12_gui_observation.py`、`run_cr12_shared_speed_margin.py`、`observe_cr12_shared_gui.py` 和 `source/isaaclab_tasks/test/test_cr12_gui_observation.py`。保留此前双根 pre-init visual 修复；没有改场景、控制器、物理参数、watchdog、任务集合或扫描相机外参。

- 照明复用本机 `omni.kit.viewport.menubar.lighting-106.0.2+ub3f` 的 `actions._set_lighting_mode('camera', viewport=...)`，与 UI Camera Light 相同。仅在观察入口 preplay 调用一次；不新增场景灯光、材质或逐帧恢复设置。请求/返回/读回保存在 `result.json:gui_initial_view.lighting`，A/B 均返回 `[true,"camera","stage"]`，`/rtx/useViewLightingMode=true`、stage mode=`camera`。旧 view setter 的 `lighting_changed=false` 只描述相机设置函数本身；上述独立 lighting 记录才是本次照明变化。
- 每次使用新的正式私有配置；运行时照明经合法初始化 API 设置，没有冻结后改配置文件/哈希，也没有写全局源配置。Camera Light 与 collision 渲染可见性均可能影响扫描图像，不是旁观窗口独占设置。用户之后仍可自行调整。
- 录像轻量复用 `_cr12_visual_recording.py` 的既有 ByteCapture scheduler、像素复制、PNG 和 FFmpeg 命令构造；不移植旧四 tick 固定采样合同、首帧准入或旧缺帧失败门槛。仅订阅既有 Kit update，队列最多3帧，CPU worker 编码 1280×720 H.264、CRF24、2线程，无桌面/其他应用/音频/上传。存在捕获、复制和编码开销，不声称零开销。
- 在原 runner 返回后、原资源关闭前停止媒体订阅并有限收尾；沿用旧录像器的最多10秒编码排空范围，仅处理自有编码进程，不改变机器人停止/成功判据。A/B 编码 exit0、未触发媒体强制结束。媒体错误只记录，不改变任务完成。

固定 PowerShell 命令保持不变，每次只启动一个独立观察：

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output `
  -p 'C:\isaacenvs\isaac45_harl' `
  'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B `
  'scripts/environments/observe_cr12_shared_gui.py'
```

默认一次性 Perspective 机位保持，Alt+左键旋转、中键平移、Alt+右键缩放。主动结束仍是返回启动终端按 Enter，等待原关闭/归约和提示符返回后再执行同一命令。新 `observation_media/` 在各次 attempt 下；`launcher.log` 保留准备/启动错误，结果事实分离沿用原入口。此次 2 次额度仅属于本轮任务，不写成未来人工入口永久限额。

## 检查、限制与辅助证据

本轮 **12 个不同 CPU 方法 PASS**：保留原9项，增加 Camera Light 调用/读回、真实 CPU 视频编码与解码、既有视口采样节流/错误隔离。正式 prepare-only 检查目录为 `20261111_cr12_fixed5s_handoff_gui_ac449c6f`，`prepared=true/process_created=false`；A/B 各自重新生成当前 CPU 输入再正式 prepare，均通过。重复执行不累计为不同测试。运行期间未改源码/配置；未额外启动 smoke App。

最终本轮涉及的5个 Python 文件 AST、新报告链接与 `git diff --check` 均通过，暂存区为空。只读进程核对确认本轮新建的 App、编码器、监督器及启动器均已退出。

| 证据 | 位置（A/B 为上方本机目录） | 支持与限制 |
|---|---|---|
| 照明/显示/主动结束/业务摘要 | `A、B/attempt_01/result.json`；`A/observation_summary.json` | 请求、实际读回、真实业务事实；不是单凭设置判断亮度 |
| 进程关闭 | `A、B/attempt_01/attempt_end.json:known_facts`；最终 `supervisor_result.json` | 自然退出、所属进程、资源结论分开 |
| CPU 与实际绑定 | `A、B/repro/cpu_observation.json/.txt`、`attempt_01/preflight.json` | 当前输入与12方法；不泛称全部代码统一验证 |
| 媒体与解码 | `A、B/attempt_01/observation_media/media_summary.json`、`media_review.json`、`decode_review.log`、`event_index.tsv`、三张 `review_*_frame.png` | 解码与实际抽看区别；JSON 的自动 `visual_review=PENDING...` 不替代本报告人工抽看描述 |
| 紧凑归纳 | `B/repro/two_run_compact_evidence.json` | 从本次结果/媒体摘要提取，不重放 raw |
| 配置隔离 | `B/repro/config_isolation_after_native.json` | 两个启动基线相同、当次写回不同、全局源配置未变 |
| 离线媒体整理代码 | `A/repro/review_observation_media.py` | 只处理新媒体；不启动 App，不回查历史 raw |

本机 logs 受现有忽略规则影响，不保证新 checkout 自带。原有未提交工作及历史正文全部保留。用户此前确认模型显示已恢复，以及此前主动结束观看的事实保留；没有将旧运行升级为完整通过。本轮不进入 H2/H3、学习、资产重建或 Phase B 重新验收，已完成归约并停止。运行开始前已有的 23:18 旧 Conda 外壳进程不属于本轮，未操作；本轮新建 App/编码/监督进程均已退出。
