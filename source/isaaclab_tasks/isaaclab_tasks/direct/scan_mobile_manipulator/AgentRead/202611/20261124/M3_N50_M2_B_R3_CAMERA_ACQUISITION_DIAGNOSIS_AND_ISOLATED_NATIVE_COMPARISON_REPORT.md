# M2-B-R3 · Camera 采集故障诊断与隔离式 Native 对照

**判定为 `CONTROLLED_HOLD_NOT_ESTABLISHED`。** 自然运行 R2 已有 121 个稳定反馈并真实打开 r1 产品。本轮两次 Headless 在 Camera ON 前分别触发隔离夹具的 owner 和初始化计数保护。第二次有四个独立 Native 源边界，三个处于新请求开始之后。两次都没有到达可用于判定 Headless 采集能力的边界。生产 Camera 根因、受控稳定保持、fresh RGBA 和请求后 quiet OFF 仍待验证。[本轮独立审阅](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/independent_review.json)

## R2 的 43 次查询与最早证据缺口

从 R2 首错 receipt 的字节范围向前定位，只读取原 Journal 的 [5811739954, 5842331699) 共 30,591,745 字节。逐查询索引保留 Physics、outer、仿真时刻、序号、偏移、来源、设备和顺序，同时列出未记录字段。另核对了紧凑首错、审阅、probe 和入口记录。没有重扫或重算 5.90 GB Journal 的摘要。[逐查询索引](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/r2_camera_window.json) · [原始首错](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r2_c1_w8_compact/attempt_01/r2_failure_boundary.json) · [提取脚本](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/repro/extract.py)

| 自然运行边界 | 实际记录 |
|---|---|
| 9793，81.608337590 s | 第 8768 个定位反馈，原 PoseMonitor 的 121 个稳定反馈跨度 1.000000052 s。Scanner 误差 0.003088 mm、0.000348°，最大关节速度 0.00538019 rad/s。 |
| 9793 main | 第一次 graphics 在 ON **之前**，状态 ARRIVED_HOLD_OFF。其后同一边界确认 r1 专属 `/Render/OmniverseKit/HydraTextures/CR12_R1_Capture` 更新已启用。ON 的主机单调时刻 540485.312 s，请求局部步 8768，source time 基准 3271/10，source frame、product event 与 unique product event 基数均为 0。 |
| 9794–9835 | 42 次 ON 之后的查询，全部 WAITING_DATA。最后一次在 81.958337608 s。共 43 次边界均 current、owner 已释放，图形 pose 与局部 mount 相符。共用同一 r1/t13、claim 0、请求代和原产品，完整 goal/capture ID 见索引的 `on.ids`。 |
| 9836，81.966670942 s | 本步有 HOLD 反馈，main 未得到第 44 次查询机会。W8 被 ACTIVE_CAPTURE 余额裁至 1.125 s，原 `M2_HANDOFF_NOT_ESTABLISHED` 触发，回调约晚 0.031 s 释放。9793→9836 为 43 个物理区间、0.358333 s 仿真时间，约 60 s 墙钟。 |

**最早缺少可核实的证据，是 ON 后属于当前请求的产品 NEW_FRAME 及其 source frame/time。** ON 时有开关读回；每次查询没有重新记录实际开关、产品完成事件、SDK rendering frame/time、RGB getter 进入/返回或逐帧拒绝原因。实际可确定的下游结果是截至失败未建立业务可接纳的 snapshot/custody。R2 的 `opportunity_consumptions=0` 来自 OFF 观察计数器，只有进入关闭阶段后才会增加。此窗口没有进入关闭阶段。[正式查询、接收与关闭路径](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) · [R2 自然复测](M3_N50_M2_B_R2_HANDOFF_BUDGET_EVIDENCE_COMPACTION_AND_NATIVE_RETEST_REPORT.md)

| R2 待区分环节 | 结论及边界 |
|---|---|
| A 无实际渲染更新 | UNKNOWN。已执行原 outer update，缺窗口内全局渲染完成序列。 |
| B 有渲染、当前 Camera 无新帧 | UNKNOWN。缺当前产品的逐事件证据。 |
| C 有新帧、未通过 freshness | UNKNOWN。只有 ON baseline，没有候选帧与谓词结果。 |
| D 已 fresh、其他资格未通过 | UNKNOWN。请求/产品绑定成立，缺逐帧归属及校验结果。 |
| E 已调用 RGBA getter、未取得有效内容 | UNKNOWN。graphics 查询没有调用该 getter，异步 SDK 回调在此窗口是否调用它未记录。 |
| F 已取得数据、业务未接收 | 业务未收到符合条件的数据已知。设备是否提前持有未交付的有效数据 UNKNOWN。 |

## 历史对照与本机源码

下表使用各次 App 实际启动记录。S 和 L2 还重开原 PNG，逐图比较解码 RGBA 与原始像素摘要。F1/F2 的紧凑 result 里没有产品帧、更新或拒绝计数器，无法补全其回调历史。[启动参数、设置及逐图身份](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/historical_comparison.json) · [S 四任务报告](../20261105/CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md) · [F1 首错](../20261122/LIFECYCLE_MRTA_S3_EXP_P1_B_HEADLESS_MULTI_UPDATE_NATIVE_PILOT_REPORT.md)

| 案例 | 实际入口 | ON 后可证明的结果 |
|---|---|---|
| S，11 月 5 日 M2/N4 | GUI/D3D12，rendering.kit，enable_cameras。显式窗口参数，启动时延迟显示 viewport，历史主入口恢复 viewport。 | 四张 640×480 RGBA，四个 source frame 1650、2635、3229、6679 均与本帧 Camera reference 相等，四次 Complete。两机 graphics [4,4]，OFF outer readback [62,62]、OFF 机会 [60,60]。|
| F1，P1-B M2/N4 | Headless/D3D12，headless.rendering.kit，enable_cameras，private config。 | r1/t3 在 WAITING_DATA，Physics/outer 4502 时 ACTIVE_CAPTURE 仅余 0.156 s，裁剪 W5。r1 的 106 次 graphics 是槽累计。没有 fresh/custody 交付证据。|
| F2，R2 M3/N50 | 同系 Headless rendering/D3D12、private config，原 bounded host 运行 C1/nearest。| r1/t13 的第一次查询、ON 与后续 42 次 WAITING_DATA 见上。共同缺项是请求窗口内可接纳的图像。 |
| L2-B-R1 | 实测 GUI/D3D12，rendering.kit。| 三个原件的 source/rendering frame 分别为 3570、4555、7069；三个像素摘要吻合，并有正奖励记录。|
| 11 月 13 日集成演示 | 作为补充历史证据，未重审整次运行。 | 四个不同 task/capture 的 640×480 RGBA、Complete、交付、退役见原报告。[四任务明细](../20261113/CR12_DEMO_ROOT_TWIST_FD_DIAGNOSTIC_V2_IMPLEMENTATION_AND_RUNTIME_REPORT.md) |

这里比较的是 Isaac Sim 4.5、Windows D3D12，Camera 扩展 0.2.9。GUI 成功组有 Kit 扩展启动记录，F1/F2 有启用扩展 ID。原三组显式 simulate/fetch/render 计数均为 0，各有 `/persistent/simulation/minFrameRate=120`、updateToUsd=true、updateVelocitiesToUsd=false 的源设置。每个请求的实际渲染间隔和 render/physics 比例 UNKNOWN；Native Physics 120 Hz 和 SDK source timestamp 的分母均不能替代 rendering_dt。图形查询次数随主服务次数变化，不能换算为曝光次数。与 S 首次**可观察**的差异是 S 留下了 ON 后匹配的专属产品事件、SDK 帧及可交付像素，F1/F2 只留下等待。GUI、场景、运行时长、请求上下文、吞吐和 W5/W8 存在混杂。本轮没有得到 ON 后的配对数据。[L2 奖励审阅](../20261121/LIFECYCLE_MRTA_S3_L2_B_A2_R1_CPU_PREFLIGHT_FIXTURE_REPAIR_AND_NATIVE_RETEST_REPORT.md)

R2 调用链为 bounded training 入口 → NativeTrainingHost → multi-robot scene/Runtime → candidate_outer_steps → 原 handoff 的 `app.update()`。原主服务在当前边界 owner 退出后运行。`_graphics` 查询 engine-published pose、mount、optics、设备及适用的场景读回。`begin_capture` 使专属产品 ON，`accept_snapshot` 轮询 owner 保留的快照。产品事件接收器校验身份、source time、请求代并调用 SDK；本机 `isaacsim.sensors.camera/camera.py` 的 `_data_acquisition_callback` 第 462–475 行读取 ReferenceTime 与 RGB annotator。项目在 SDK 回调返回后核对 source frame 大于 ON baseline、source time 严格晚于 ON、产品与 Camera reference 一致以及有效 buffer，再构成快照。消费者校验同 owner、产品、prim 及各请求字段并保留 custody。OFF 检查消费独立全局渲染帧。没有发现以 Physics index 充当 Camera 帧的证据。[原 update](../../../../../../../../scripts/environments/_cr12_multi_robot_handoff.py) · [Runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [Camera backend](../../../../../../../../scripts/environments/_cr12_camera_capture.py)

GUI 的历史入口带 deferred viewport 恢复；bounded/representative 在 carrier runner 的条件分支跳过恢复，Headless 选择 offscreen rendering。运行模式确有差异，但源码未显示成功案例在每次 ON 后额外执行过一条独有的显式取帧/render 指令。H/H2 在 OFF 阶段也见到全局 viewport 产品 frame 21/25。现有证据不足以确定 R2 停在 A–F 哪一底层环节，未修改生产渲染选择、freshness、owner 或 Camera 服务，也未增加物理或渲染更新。[实际 host](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py) · [viewport 条件](../../../../../../../../scripts/environments/run_cr12_carrier_transfer.py)

## 时间合同

10 月 7 日 single-view 实验已把采集 600 intervals/60 s、OFF 240 intervals/30 s 列为授权上限。其真实成功值分别为 2 步/0.141 s 和 60 步/1.344 s。后续 SingleViewRequest 与 M1-R2-A 延续了这些有限执行预算。达到任一上限即受限。在 120 Hz 下分别对应最多 5 s 和 2 s 仿真时间。真实采集语义另有产品身份、ON 后新帧、有效像素、custody 和 OFF 之后至少 30 个可消费机会、末段至少 6 个 quiet 的要求。原物理到位条件为误差 ≤2 mm、≤0.25°、最大关节速度 ≤0.01 rad/s，121 个连续反馈跨至少 1 s。本机 SDK 没有为本项目规定 600/240 或 60/30。R2 的墙钟先耗尽，增加时限不能保证产生首个合格帧。本轮原 W8、capture/OFF 合同均沿用。[最初额度与实耗](../../202610/20261007/CR12_SINGLE_VIEW_CAMERA_CAPTURE_REPORT.md) · [SingleViewRequest](../../../../../../../../scripts/environments/_cr12_single_view_capture.py) · [M1-R2-A](../20261122/M3_N50_M1_R2_A_FORMAL_A2_CAMERA_TIMING_INTEGRATION_REPORT.md)

## 受控输入、路径与实验范围

两个 App 各自新建 Layout-B Actual M3/N50 场景，保留原三台 mounted CR12、工件、任务集、S0/I0、原碰撞和重力。使用原 10/300 配置的场景选择，未运行训练的张量槽、策略或 D12。冻结场景为异步 120 Hz、GPU dynamics/GPU broadphase、TGS、9.81000042 m/s²；原 NumPy frontend、Camera 安装和分辨率保持。各次三台设备均完成独立初始化 OFF。r0/r2 使用原 baseline，r1 读取 R8 C1 配置，H2 在 Physics 2 由 owner 回读六轴 maxForce [20,150,60,10,10,5]、Kp [200,4000,2000,300,1000,150]、Kd [20,550,166,12,37,7]、maxJointVelocity 全部 0.200000003。[H 冻结输入](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/H/attempt_01/preflight.json) · [H2 冻结输入](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/H2/attempt_01/preflight.json) · [C1 来源](CR12_GAIN_TUNER_ASSISTED_BOUNDED_FULL_ARM_DRIVE_TUNING_REPORT.md)

夹具从 R2 Physics 9793 提取 root、carrier、六轴实测 q/dq、Scanner、Native 目标读回和前一时刻已提交目标。该时刻有效 command 是 Physics 9792 的 **#8768**。例如 joint_2 实测 q=1.308861971 rad、有效 q_target=1.282395720 rad，差 26.466 mrad。六轴位置、速度目标与独立 native getter 相符。9836 的 #8811 与未提交候选 #8812 均未用于初始化。[全精度向量、矩阵、反馈与提交来源](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/controlled_initial.json)

在 stopped Stage 的 session layer 依据测得 root/q 设置起始 body 变换及关节状态，人工将初始关节速度置零。启动时一次性安装上述 float32 位置/速度目标，原重力下由实际 drives 保持。位置判定使用 Native link_6 与原外参，逐步回读真实 q/dq、carrier/root 与驱动目标，保持 35 mrad 保护。未逐步重写状态。独立 CPU 的 stopped USD 检查得到初始 Scanner 误差 3.107 µm、5.16 µrad；Native 反馈另见下表。[初态构造验证](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/repro/check_stage.py)

复用原 scene、三机 native source/contact、候选几何、owner/W8/current boundary、真实 Camera 对象、独立产品、初始化、绑定、SDK 及 SingleViewRequest。用新的 run/goal/capture 身份构造 r1/t13 合法请求，独立保持控制参考、固定历史 active targets 和本轮重新开始的 PoseMonitor 替代运输和 A2 定位。隔离主服务只接 Camera 子链，不导入旧 Claim、receipt、token、时钟、Authority 状态或到位凭据。未重现长程加热、持续位置命令和完整调度/负载。真实执行覆盖初始化 OFF、绑定和短物理前缀；ON、接纳、保存、OFF 与 quiet 在入口有调用路径，本轮未覆盖。[隔离入口](../../../../../../../../scripts/environments/run_cr12_isolated_camera.py)

## 两次 Native 及资源

| 项目 | H 首次 Headless | H2 修正后 Headless |
|---|---|---|
| 独立进程与参数 | headless.rendering.kit，D3D12、enable_cameras、cpu tensor、private config | 同样配置，新的 App、Stage、请求身份 |
| 实测 settings | offscreen=true、active_viewport=false、skipWhileMinimized=false、renderer/hydra waitIdle=true、replicator asyncRendering=false | 同左 |
| 初始化与首错 | Physics 1，三机 OFF、r1 已绑定。主线程夹具随后调用需 sequential legacy owner 的 C1 getter，触发 OBSERVATION_CONTRACT_NOT_ESTABLISHED。 | C1 getter 已在 callback owner 内读回。初始化源完成后，夹具漏设物理测量起点；到 Physics 5，计数为 initialization=5、measurement=0，超过原 init_physics=4，触发 BUDGET_OR_CLOSEOUT_FAILURE。 |
| 物理源及稳定窗口 | 1 个源样本，0 个请求开始后的保持样本 | Physics 1–4 四个源样本，2–4 三个请求后样本，5 只有配对 pre/post。第 4 步误差 0.001743 mm、0.000254°，最大关节速度 0.005172 rad/s。 |
| Camera | 三个初始 OFF，专属产品事件 0、ON 0、图像 0 | 同左。约束内的三个短时样本不足以发起 ON。 |
| Stage / PLAY / owned-tree | 5.641 / 1.703 / **25.016 s** | 5.718 / 3.953 / **27.063 s** |

两次的第一个物理反馈均重现近目标构型，最大实测 q 与历史初态之差约 1.79 µrad。H2 独立复算的 q_target−q 最大绝对值始终约 26.47 mrad。两次都没有观测到超 35 mrad、稳定保持失败或 Camera ON 超时。H 首错提供了可定位的夹具修复依据，因此第二次用了 Headless；GUI 未运行。最终为 2/2 fresh App、**52.079/1200 s** owned-tree，总计 6 个配对 Physics 步。两棵树自然退出，exit=0、forced=false、remaining=[]。二者 timeline stop 返回，均观察到 STOPPED 和 source cleanup；主清理时设备 release 资格尚未建立，`NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE`，Python 层 app.close 返回均 `NOT_OBSERVED`，物理停止沿用 `STOP_UNCONFIRMED`。初始 OFF 不能充当请求后的 quiet 证明。[H 监督](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/H/attempt_01/owner.json) · [H2 监督](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/H2/attempt_01/owner.json) · [独立关闭和源样本复算](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/independent_review.json)

## 修正、CPU 检查与版本

- H 实测入口 SHA-256 为 `bd92fade715ae15984a8753bde61976100c9e8a99a91cb603ba0de24445d0d8e`。H2 将 C1 getter 移至绑定后的首个真实 callback，明确 request/position/capture/OFF scope，并沿用到位后的原保持检查。H2 实测入口为 `6adada7ed8a4af315941f40cb3f840c71cfcb28185949ae95f9f8680b24ca893`。两个版本均按冻结摘要核对。[H 实测入口](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/H/attempt_01/tested_entry.py) · [H2 实测入口](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/H2/attempt_01/tested_entry.py)
- H2 后做了一处 **仅 CPU 验证** 的修正。夹具在真实初始化、请求绑定返回的 released boundary 设置 `_initial_post`，供原 `physics_counts()` 划分初始化和测量。不创建业务起点、不改变 init_physics=4。工作树版本 `76cf93ccbeb0c8706dd60cd65c4a49b1b0bd563440e038e8c299672d208c39cf`。使用 H2 的真实初始化边界和末态计数重现原错，再用配对 CPU 计数验证 121 个后续区间全部记入 measurement。尚无该版本的 Native 结果。[夹具回归](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/repro/check_owner.py)
- 共享 Camera 的请求/产品隔离、W8/owner 和 policy entry 定向集 **8 passed，19 subtests passed**；stopped Stage 和 callback 归属检查通过。Camera、dual、single-view 三个相关模块合计 **93 passed，21 subtests passed，2 failed**。一个旧 dual partial-finally 测试预期每个已构造 owner 执行 release，实得 0；另一个源码结构测试预期 2 处候选，实得 1。相关原模块与测试本轮无改动，这两项仍是未通过的测试。CPU 合成帧未纳入 Native 证据。[定向结果](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/cpu_shared_owner.txt) · [两个失败的断言和完整计数](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/cpu_camera.txt)
- 独立审阅按新 Journal 的序号、原始字节及 seal 哈希验证 H 的 296 行、H2 的 762 行，重新投影原生 Scanner、读取 C1、盘点 ON/帧/receipt、关闭与进程状态。所有自然 Complete、reward 和 HAPPO 结论均不在本轮实验内。[审阅脚本](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/repro/review.py)
- 工作树本轮新增隔离入口，实验提取、版本冻结、CPU 输出和两次 Native 原件在本轮 logs；正式报告及两处导航更新。原 R2 prepared、报告和实验产物保留。基线 `main`、HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`、ahead 5；原 M2-B/R1/R2 未提交内容保留，暂存区空，未执行 git add/commit/push。没有更改生产驱动、控制器、渲染或 Camera 配置。

复核入口使用 `C:/isaacenvs/isaac45_harl/python.exe -B -X utf8`。两次实际监督命令的脚本参数分别为 `scripts/environments/run_cr12_isolated_camera.py --mode H` 和 `--mode H2`，相应 owner.json 记录实际 child argv 和硬截止。离线脚本为本轮组的 `repro/extract.py`、`history.py`、`check_stage.py`、`check_owner.py`、`review.py`；Python import path 包含 `scripts/environments` 与项目源目录。查看现有归档不需要启动 App。

**下一步最小建议**：另行授权一次采用计数修正的 Headless 隔离复测，先取得真实 121 个稳定反馈，再检查专属产品 ON 后的首个事件、fresh RGBA 与 quiet OFF。本轮没有可展示的 Native 图像，也未取得支持数小时自然 r1/t13 全链路复测的新采集证据。

