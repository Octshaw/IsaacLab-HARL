# CR12 staggered demo：Camera goal 精简显示实施

2026-11-14。Task A 已完成，仅修改离线显示代码；Task B 的 trust 审查另见[独立报告](CR12_INITIAL_ANCHOR_TRUST_NECESSITY_REVIEW.md)。本轮无 prepare、App、physics、Camera请求或 Git 写操作。实际分支/HEAD仍为 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`；保留已有未提交工作。

## 1. 直接观看

- [新版近似1×视频](../../../../../../../../logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01/observation_media/staggered_demo_camera_goal_only_1x.mp4)
- [新旧同一真实帧对照，35 s](../../../../../../../../logs/scan_assignment/20261114_cr12_demo_visual_simplification/same_real_frame_comparison.png)
- [精简静态画面](../../../../../../../../logs/scan_assignment/20261114_cr12_demo_visual_simplification/clean_camera_goals.png)

视频沿用上轮真实运动前缀：t2、t1、t3分别完成，r0/t0仍在运输；**3/4、ACK0、原trust错误和关闭证据缺项均保持**。新版显示不意味着重新运行或完成4/4。旧 `staggered_demo_display_1x.mp4` 原位保留。

PowerShell播放（不启动Isaac）：

```powershell
Start-Process 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261114_cr12_fixed5s_handoff_gui_4729b331\attempt_01\observation_media\staggered_demo_camera_goal_only_1x.mp4'
```

## 2. 实际修改与坐标语义

仅生产文件 `scripts/environments/_cr12_demo_media.py` 改动：新增局部 `camera_goal_triads` / `draw_goal_markers`，复用 `render_copy`。原 Scanner/Camera 目标标记原本就是**离线后处理**；`viewport_sampled.mp4` 不含这些标记，可以从原片重新叠加，不需遮盖或修补机器人画面。真实板体由 `_cr12_demo_surfaces.author` 在历史运行中创建，本轮未改。

只有正式场景 `layout_selection == 'staggered-multidirection-demo'` 采用新样式，来自冻结输入对应的正式场景，不按视频文件名猜选择：

| 项目 | 处理 |
|---|---|
| Camera目标 | `T_WC_goal = T_WS_goal @ T_SC`；与配置 `camera_world_goal` 一致，不使用当前实际Camera姿态 |
| 三轴 | 从上述旋转的三列绘制；红X前、绿Y左、蓝Z上，长度0.12 m仅为旁观投影图形，线宽2px；不再转换USD轴 |
| 标签 | 每任务一个 `t0 Cam`…`t3 Cam`，沿用任务颜色 |
| 删除的新样式元素 | Scanner圆点、文字、方向线、旧长Camera光轴及surface文字；无新增连接线 |
| 保留 | 原真实四板、状态条、authority Complete、实际采集插图、首错及最终结果页 |
| 其他场景 | baseline、integrated-demo、central-camera-check及缺选择字段仍走原分支，原空间标记语义不变 |

新输出及其 `_frames.jsonl`、`_timing.json`、`_encode.log` 使用独立前缀。新样式编码使用 `-bf 0`，避免上轮已定位的长结果静帧与容器时长问题；旧分支编码选项不变。没有新状态机、USD实体、扫描Camera对象或写入原RGBA的标记。

## 3. 检查结果与媒体边界

新增 `source/isaaclab_tasks/test/test_cr12_demo_camera_goal_visual.py`：**4项CPU测试通过**，覆盖目标矩阵/三轴、仅四组Cam标记、显式选择及旧样式、原时序/实际receipt计数。修改源码、测试及两份本轮诊断脚本语法检查通过。

新旧两片全部解码成功，各3555帧（3553真实帧＋结果页编码帧）；**所有解码PTS逐项相等，全部展示帧索引JSON逐项相等**，末PTS=65.208333 s，约65.22 s总时长。真实采样请求仿真跨度0–59.200003 s，原墙钟跨度3796.871 s；保留原异步曝光/请求时间限制、近似1×及6 s结果页，不插值，不补动作。

已实际打开0、35、58 s及结果页截图：Scanner标记消失，四个小三轴和Cam文字可辨，两机器人及四板仍在画面中，图像插图和3/4结果保留。这里只审查显示改动和抽帧，未重新人工逐动作审阅整片。t0没有采集图，不补造；t3原图只在实际保存后出现。

对本轮开始时保存的小清单逐项比较SHA256：控制/session/runtime/adapter/reviewer、Camera安装、场景/板代码与相关正式JSON均未变化；原片、原索引、旧展示/时序、事件及三份PNG/metadata均未变化。未对大raw重新hash或全流复核。

## 4. 可复算命令与证据

工作目录 `E:\Project\IsaacLab_HARL`，已核对解释器为 `C:\isaacenvs\isaac45_harl\python.exe`。本轮实际执行的主要CPU/离线命令：

```powershell
Set-Location 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -B -X utf8 -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_demo_camera_goal_visual.py -v
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -X utf8 scripts/environments/_cr12_demo_media.py logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -B logs/scan_assignment/20261114_cr12_demo_visual_simplification/repro/review_media.py
```

第二条是已执行的生成命令；成片现在已存在，原有防覆盖行为会拒绝再次使用同名输出，不需用户重跑。Python `py_compile.compile(..., doraise=True)` 的四个输出放本次诊断 `repro/`，没有改控制缓存或资产。

下表 `A = logs/scan_assignment/20261114_cr12_demo_visual_simplification/`，`R = logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01/`，均为本机路径，logs不保证随checkout提供。

| 结论/检查 | 文件 | 定位与限制 |
|---|---|---|
| 新空间样式 | `scripts/environments/_cr12_demo_media.py` | 两个局部函数及render_copy新样式分支；旧代码快照 `A/repro/before_cr12_demo_media.py` |
| 坐标/兼容CPU | 新测试文件；`A/cpu_checks.txt` | 4项；非原生 |
| 新旧同帧与抽看 | `A/same_real_frame_comparison.png`、`clean_camera_goals.png`、`begin.png`、`late.png`、`result_page.png` | 真实源帧的离线显示 |
| 解码/全部PTS和索引 | `A/media_verification.json`、`A/repro/review_media.py` | `checks_pass=true`，无动作插值 |
| 历史及控制未改 | `A/unchanged_inputs_before.json`、`existing_media_before.json`及verification.preserved | 仅直接相关小范围文件 |
| 成片/原索引 | `R/observation_media/staggered_demo_camera_goal_only_1x*`；原 `viewport_sampled.mp4`/`frames.jsonl` | 新独立成片，原媒体保留 |

Task A到此完成；人工观察入口命令不变。Task B结论不随此显示实施自动生效。
