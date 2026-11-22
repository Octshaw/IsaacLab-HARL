# S3-C3-B-R1 Headless Camera Extension Repair and Native Retest Report

2026-11-21 · Lifecycle-aware Dynamic MRTA

**NATIVE_VERIFIED（M2/N4 短测）。** 已解除 Camera SDK 依赖阻断。唯一一次 Headless App 完成 72 个业务 Physics intervals、6 个完整 D12、3 次真实 Episode 换代和 2 次 Reviewed HAPPO 更新。C3-B 的原生连续训练目标已达到，可提交独立收口审阅。

## 范围与复验条件

工作树位于 `E:\Project\IsaacLab_HARL`，分支 `main`，HEAD `893dd77a318cb922add1e620453fca3137e89353`，领先本地 origin/main 引用 3 个提交，起点索引为空。运行依据包含尚未提交的 C3-A/B Driver、Host、短测入口、测试、两份阶段报告及导航；Bridge、Runtime、Handoff、carrier 外层和关闭入口已有改动，另有既存的 11 月 18 日诊断报告副本删除。R1 只改了短测入口，文档交付为本报告和两份导航的前插条目。[上轮 C3-B 报告](LIFECYCLE_MRTA_S3_C3_B_BOUNDED_HAPPO_NATIVE_CONTINUOUS_TRAINING_INTEGRATION_REPORT.md)

复验沿用冻结 staggered 单环境 M2/N4、容量 4/8、seed 20261114。H24 每个 Episode 最多两个 D12，K3 收集三个完整 D12 后才有 Reviewed Update 资格，目标为六槽、72 个业务 intervals 和两个更新。策略为每容量机器人独立 Actor、共享一个集中 Critic，沿用原 C3-A Driver、C3-B Host、C1 末槽和 R3-C checkpoint 合同。[C3-A](LIFECYCLE_MRTA_S3_C3_A_BOUNDED_CONTINUOUS_TRAINING_DRIVER_CPU_INTEGRATION_REPORT.md) · [C1](../20261116/LIFECYCLE_MRTA_S3_C1_NATIVE_HORIZON_LAST_SLOT_IMPLEMENTATION_REPORT.md) · [v0.3 容量协议](../20261116/LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md)

## 原因与最小修复（IMPLEMENTED）

上轮 Headless App 创建 Stage 并通过 scene_exact、geometry_valid。PLAY 前，原 `OwnedCameraCapture.prepare` 导入 `from isaacsim.sensors.camera import Camera` 时抛出 `ModuleNotFoundError`，尚未创建 render product。原 pre_play 快照已列出 Replicator，未列 Camera SDK。可见窗口 experience 显式依赖 Camera SDK，所选 Headless rendering experience 的直接依赖只有 headless 基础、Replicator、material.library 和 viewport.rtx；原基础与运行时扩展集合也未提供该 SDK。[上次原始异常](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_native/attempt_01/native.json>) · [Headless experience](../../../../../../../../apps/isaaclab.python.headless.rendering.kit) · [GUI 基础 experience](../../../../../../../../apps/isaaclab.python.kit)

本地 Isaac Sim 4.5 的 `C:\isaacenvs\isaac45_harl\Lib\site-packages\isaacsim\exts\isaacsim.sensors.camera\config\extension.toml` 声明版本 **0.2.9**，公开模块为 `isaacsim.sensors.camera`。其直接依赖为 `isaacsim.core.deprecation_manager`、`omni.graph`、`isaacsim.core.nodes`、`isaacsim.core.api`、`omni.kit.numpy.common`、`omni.kit.pip_archive`、`omni.replicator.core`、`omni.syntheticdata`、`omni.timeline`、`isaacsim.robot.schema` 和 `omni.usd`。上轮快照中未列出的 core.nodes 与 robot.schema 均有本地 manifest，由 Kit 解析依赖。

R1 在短测入口原有的单个 `--kit_args` 字符串内增加 `--enable isaacsim.sensors.camera`。AppLauncher 在 headless + enable_cameras、无直播时选择原 Headless rendering experience。Windows 参数准备保留私有配置路径并追加 D3D12 参数；AppLauncher 分词后加入 argv，SimulationApp 将未消费的参数转给 Kit。扩展在启动时加载，任务端仍在 Stage 创建后按原路径导入 Camera。入口登记最终 Kit 参数和管理器返回的已启用扩展 ID。没有修改安装环境、SDK、experience、物理配置或 Camera 业务代码，没有增加训练、采集或关闭门槛。[短测入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [AppLauncher](../../../../../../../../source/isaaclab/isaaclab/app/app_launcher.py) · [原 Camera prepare](../../../../../../../../scripts/environments/_cr12_camera_capture.py)

## CPU 与启动前检查（CPU_VERIFIED）

静态检查从实际入口提取启动参数，执行原 Windows 参数准备和 AppLauncher 的分词方法。所得 Kit 参数依次为私有 userConfigPath、`--enable`、`isaacsim.sensors.camera`、`--/app/vulkan=false`；headless、enable_cameras 和 CPU 模型设备配置均保留。核对本机 manifest、Python 模块文件与原 Host/Runtime/Bridge/Handoff 四份源码摘要。R1 入口 SHA-256 为 `f2f52c080256ae690408f6c4a6b34b9487bb9d097f11f5a1dfd995081e0270cd`。启动配置验证没有构造 Kit App。

```powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 -m pytest -q -p no:cacheprovider source/isaaclab_tasks/test/test_cr12_native_bounded_training.py source/isaaclab_tasks/test/test_cr12_bounded_continuous_training.py
```

**4 passed in 103.00s**。范围包括连续两个更新、terminal/bootstrap、checkpoint、活跃或零样本 Actor、步进暂停及 partial 槽拒绝。

## 本轮唯一一次 Headless App（NATIVE_VERIFIED）

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p C:/isaacenvs/isaac45_harl python -B -X utf8 -u scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01
```

1/1 次。与上轮逐字段比较，pilot.json 只有证据目录 run_group 不同。实际 experience 为仓库的 `apps/isaaclab.python.headless.rendering.kit`，扩展管理器返回 `isaacsim.sensors.camera-0.2.9`，headless=true、enable_cameras=true、Vulkan=false、renderer GPU=0。四个 Stage 均通过 scene/geometry admission，每个 Stage 都从原 `OwnedCameraCapture.prepare` 返回并留下两次单 Camera 初始化和一次初始化 OFF 事件。两台机器人的 Camera prim 分别为 `/World/CR12_0/link_6/SingleViewCamera`、`/World/CR12_1/link_6/SingleViewCamera`，对应 `/Render/OmniverseKit/HydraTextures/CR12_R0_Capture`、`CR12_R1_Capture`（同目录）。各自的 Camera、product、Hydra texture、observer、RGB/reference-time annotator 身份通过隔离校验。原 SDK 导入和真实产品初始化的阻断已解除。[启动实测](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/native.json>) · [冻结配置](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/pilot.json>) · [Stage、资源身份与训练账目](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/training.json>)

| 槽 | 来源 | 业务区间（步号） | 终态及 bootstrap 来源 | 更新边界 |
|---|---|---|---|---|
| 1 | E0 | 2→14 | NEXT_CURRENT | |
| 2 | E0 | 14→26 | TIME_LIMIT，旧域 pre-reset Critic | 换 E1 |
| 3 | E1 | 2→14 | NEXT_CURRENT | Update 1，两条活跃 Binding 保持 |
| 4 | E1 | 14→26 | TIME_LIMIT，旧域 pre-reset Critic | 换 E2 |
| 5 | E2 | 2→14 | NEXT_CURRENT | |
| 6 | E2 | 14→26 | TIME_LIMIT，旧域 pre-reset Critic | 换 E3，Update 2 |

- **物理与收集。** 四个 Stage ID 依次为 9223020、9223060、9223099、9223138，各有独立 namespace、真实 source 回读和初态。E0–E2 各完成 2 个初始化与 24 个业务 Physics intervals，E3 仅完成 1 个初始化步；共 79 个完整物理步，其中业务 72、初始化 7、drain 0、pending 0。6 个完整 D12、0 个 partial。6 份 Reward Ledger 收据均为 −0.0004，累计 −0.0024。离线逐项核对 `receipt == collected_key == update.key` 的有序序列和唯一性，6 个样本只消费一次。三处 TIME_LIMIT 的旧 terminal 均有 Authority receipt、consume token、store version、143 维 pre-reset actual Critic 和一次 ACK。E3 已初始化，业务槽为零。[E0 原始结果](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/episode_000/result.json>) · [E2 原始结果](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/episode_002/result.json>)
- **决策与所有权。** 三个有业务的 Episode 各有 1 个 claim batch、2 条 Binding。原决策记录含 raw、decoded、Resolver、effective 和 store version，method 为 bounded_happo。E0/E1 的 r0、r1 分别绑定 t1、t0；E2 分别绑定 t1、t2。第一次更新在 E1 中间，两个 Binding 都在场，前后 Stage、namespace、两个 Controller、Camera、store version 和时钟完全相同（pre/post 14/14）。第二次更新在 E3 新初态，Binding 为空，前后 pre/post 均为 1/1。没有额外业务步或由 K 引发的重置。[E1 决策与绑定](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/episode_001/result.json>) · [两次边界快照](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/training.json>)
- **两次 Reviewed HAPPO。** 每次 3 个 Critic slots，累计消费 3→6。Actor 0–3 的累计 DVM 样本依次为 `[2,2,0,0]`、`[3,3,0,0]`，对应累计 optimizer 步 `[1,1,0,0]`、`[2,2,0,0]`。Critic 步数 1→2，两次更新均记录 Actor 0/1、Critic、ValueNorm 变化，Actor 2/3 正常 skip。行为版本依次为 `bounded-happo-before-update-1/2`（后缀分别为 1 和 2），每槽采样时 raw/logprob/mask 摘要与更新记录一致，宿主在第二次更新后复核了第一批历史。[训练与事务摘要](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/training.json>)
- **Checkpoint。** 第一次在 E1 活跃时保存 R3-C `optimization_state`，第二次按末槽的真实资格保存 `strict_boundary`。两个 checkpoint 均通过原 R3-C 磁盘校验，收尾后独立复算两份 manifest 与各 14 个 artifacts 的 SHA-256 全部匹配。本轮未执行跨进程续训或物理恢复。[Checkpoint 1 指针](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/checkpoint_1/latest.json>) · [Checkpoint 2 指针](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/checkpoint_2/latest.json>)

## 关闭、结论及研究边界

三次换代均观测到 timeline.stop 返回、STOPPED 事件、旧 Stage 两个 Camera 的释放和 source on_shutdown 返回，新 Stage 随后提供真实初态。E3 最终也观测到 STOPPED 和两个 Camera 完整释放；私有退出路径返回，订阅、source views、tensor API 已释放，Fabric 按原最终退出合同保持关闭。最终 App.close 已调用，Python 返回未观测；原 runtime 的 physical_stop 字段为 STOP_UNCONFIRMED。子进程 PID 36060 自然退出，耗时 167.469 秒，退出码 0，未强杀，受管树余 0。各 Stage 旧演示摘要保留 PREFIX_ONLY，训练入口独立记录最终业务阶段 **two_updates_completed**。[最终 Stage 关闭记录](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/episode_003/result.json>) · [App.close 调用](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/episode_003/entry_trace.jsonl>) · [进程结果](<../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/owner.json>)

**C3-B 在此次 M2/N4 有界连续训练目标内达到 NATIVE_VERIFIED，可提请正式收口。** 上轮的 PARTIALLY_VERIFIED 与 Camera KNOWN_BLOCKER 仍对应上轮原始尝试。完整 Camera 扫描业务链为 PARTIALLY_VERIFIED：本轮覆盖 SDK、产品、OFF、隔离与资源释放；短窗内 fresh RGBA、任务级 retire、Authority Complete、SUCCESS 与成功 makespan 均为 NOT_VERIFIED。业务完成数为 0，H24 三次终止原因为 TIME_LIMIT。运行证据位于本机被 Git 忽略的目录。

正式 M3/N50 还需要能表示实际 N50 的统一容量配置、该规模的真实运行与执行可行性、端到端任务结果、训练更新和同容量 checkpoint 在不同 Actual M/N 下持续优化的证据。4/8 仅为本次试点，10/300 仍为候选。高构型下既有 0.035 rad 执行问题保留在原证据范围。本次未修改控制、Authority、Resolver、Reward、HAPPO 数学或研究门槛。两份导航已更新；本轮止于 R1，等待 GPT 独立 Review。
