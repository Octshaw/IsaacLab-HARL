# M2-B-R3-R1 · 隔离 Camera 实验续接与采集合同精简

**HEADLESS_GUI_CAMERA_DIFFERENCE_OBSERVED · CAMERA_OFF_CONTRACT_SIMPLIFIED。** 两次受控 M3/N50 实验都在 Physics 122 重新取得真实稳定窗口。Headless 的专属产品和 SDK 回调正常推进到 RGB getter，54 次更新没有得到有效像素。GUI 在第一个合格帧取得真实 RGBA，原业务消费者建立独立 custody，随后一次真实 OFF 读回就结束了请求。新版正常关闭已获得 GUI Native 和多请求 CPU 证据。Headless 尚未获得有效图像。[独立审阅](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/independent_review.json) · [GUI 实拍 PNG](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/G/attempt_01/capture.png) · [原始 RGBA 字节](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/G/attempt_01/capture.rgba) · [图像元数据](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/G/attempt_01/capture_metadata.json)

## 同一受控初态的两次实测

| 证据 | H · Headless/D3D12 | G · GUI/D3D12 |
|---|---|---|
| 真实场景 | Layout-B，Actual M3/N50，r1/t13、C1，三台 mounted CR12，三产品初始化 OFF | 相同场景、初态、C1、产品、代码、资产与预算摘要 |
| Kit | headless.rendering.kit；offscreen=true，active_viewport=false | rendering.kit；offscreen=false，active_viewport=true |
| 稳定保持 | Physics 2–122 连续 121 个源反馈，跨度 1.000000052 s | 同左 |
| 到位误差 | 0.003093 mm、0.000332°，最大关节速度 0.005081 rad/s | 同左 |
| 产品 ON | Physics 122，专属产品读回 true；source frame baseline=0，ON source time=71/15 | Physics 122，读回 true；baseline=0，ON source time=68/5 |
| 当前产品 / SDK | 54 个唯一 NEW_FRAME，54 次 SDK 更新、54 次 RGB getter；无有效 buffer | 1 个唯一 NEW_FRAME、1 次 SDK 更新、1 次 RGB getter；返回 uint8 [480,640,4] |
| 业务与图像 | 0 个可接纳 snapshot，0 次正常业务 OFF | Physics 123 的 frame 409，发布 snapshot、accept_snapshot、独立 custody、存图、SUCCEEDED_OFF |
| 成本 | 176 个 Physics，初始化 1，测量 175；owned-tree **216.437 s** | 123 个 Physics，初始化 1，测量 122；owned-tree **187.141 s** |

实际使用 2/2 个 fresh App，累计 **403.578/1200 s**。两次均在单次 600 s 内。H 已有效测试到采集阶段，未发现足以支持修改特定 SDK 设置的直接证据。G 用于区分同一受控场景能否通过同一采集路径产生像素。两种 Kit experience 的依赖、窗口和 viewport 行为随模式变化，因此结果支持模式相关差异，尚不能把唯一底层原因归给某个开关。[H 冻结输入](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/H/attempt_01/preflight.json) · [G 冻结输入](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/G/attempt_01/preflight.json) · [H 原生记录](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/H/attempt_01/native.json) · [G 原生记录](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/G/attempt_01/native.json)

两次均使用原重力、碰撞、GPU Dynamics/Broadphase、TGS、120 Hz、NumPy frontend、Camera/Scanner 外参与光学。r1 的 active targets 取自 R2 Physics 9793 的原生 getter，对应 9792 已提交的 #8768；起始关节速度人工置零，随后由 PhysX 承受重力并保持，无逐步注入。r0/r2 使用 baseline，每个真实边界参加原采样、接触和几何检查。C1 getter 位于 Physics callback owner，新请求绑定后在已释放的初始化边界设置真实 `_initial_post=1`，原 init_physics=4 生效。独立审阅从每次 Journal 的 Native link_6、关节速度和同钟反馈重算 Scanner WORLD 误差及整段阈值，未沿用旧 PoseMonitor 凭证。[初态及有效命令](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_camera_isolated/controlled_initial.json) · [R3 前序首错](M3_N50_M2_B_R3_CAMERA_ACQUISITION_DIAGNOSIS_AND_ISOLATED_NATIVE_COMPARISON_REPORT.md)

## Headless 的首个实证缺项

在 H 的 ON 边界，全局最高 viewport frame 已为 142。第一个 ON 后主服务在 Physics 123，看到了正确 r1 产品的 source frame 143、source time 143/30；SDK Camera 的 rendering_frame 同为 143、rendering_time 为 1.025000053 s，RGB getter 实际返回 shape [0]、dtype float64。这个返回值无法构成 640×480 RGBA。随后每次主服务都未取得有效图像。最后一次已释放的主服务为 outer 175，对应 frame 195。Physics 176 的 native owner 汇总还记录了 frame 196。累计 54 次 `buffer_not_ready_or_initial_zero` 拒绝；53 次主服务的非初始 RGB 观测和终点第 54 次 getter 读数均为空。没有 snapshot 发布、接收或 custody，也没有进入正常 OFF。首错为 ACTIVE_CAPTURE 剩余期限将 W8 裁至 0.969 s 后的 `M2_HANDOFF_NOT_ESTABLISHED`。[H 逐次观测](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/H/attempt_01/camera_result.json) · [H 终点证据](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/H/attempt_01/probe_result.json)

本机 Isaac Sim 4.5、Camera 0.2.9 在专属产品事件回调中分别读取 ReferenceTime 与 RGB annotator。主服务的 graphics 查询用于位姿、安装及当前设备读回。H 的产品事件、SDK 帧和 getter 都有独立记录；R2 的 43 次 graphics 查询本身没有这些记录。H 的 Kit 同期报告 `SdRenderVarPtr missing valid input renderVar LdrColorSDhost`，R2 原 Kit 日志也有相同警告。G 的 Kit 日志未见该警告，且取得有效像素。这把下一次检查缩小到 RGB annotator 的颜色 RenderVar 和 host buffer 输出。警告本身没有暴露该变量未就绪的唯一原因，也不能替 R2 补出逐帧 getter 返回值。本轮保留原更新节奏和 freshness 判定。[H/G Kit 警告摘录与观测](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/independent_review.json) · [R2 原日志摘录](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/r2_rgb_warning.json) · [项目回调及校验](../../../../../../../../scripts/environments/_cr12_camera_capture.py)

## GUI 的图像与 OFF

r1 产品为 `/Render/OmniverseKit/HydraTextures/CR12_R1_Capture`，prim 为 `/World/CR12_1/link_6/SingleViewCamera`。GUI 数据的 source frame 与 SDK reference frame 均为 **409**，source time **409/30 > 68/5**，SDK rendering time 为 1.025000053 s。捕获身份为 `20261124_m3n50_m2_b_r3_r1_camera_continuation_G_controlled_scan_t13_capture`，请求代 0。独立审阅比较同 owner 的 ON 与 data 身份、PNG 解码、真实 custody 摘要，原始像素 SHA-256 为 `f0736a6b836da8c89fd70462a93bf09df8f51429acfbbcac748be0b5630a7147`。原始 RGBA 文件为经该摘要核验的 1,228,800 字节行优先像素。未校准成像质量。[PNG](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/G/attempt_01/capture.png) · [RGBA](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/G/attempt_01/capture.rgba) · [完整 metadata](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/G/attempt_01/capture_metadata.json)

取得图像后，主服务在 Physics 123 禁用产品、停止业务接收并返回 pause，在同一 released boundary 再次读取 OFF。正常关闭用 **1 次 outer 读回、0 个额外 Physics 区间、0 个渲染机会、0 个 quiet**。从请求 OFF 到该次主服务记录的墙钟差为 **0.015 s**，包含观测开销。状态链为 DATA_RECEIVED → CAPTURE_CLOSING → SUCCEEDED_OFF。证据中的 `diagnostic_quiet_confirmed=false` 如实保留。[G 的开关、阶段和原始读回](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/G/attempt_01/camera_result.json)

## 正常业务 OFF 的精简依据与边界

11 月 21 日第四项 r0/t0 在 Physics 10495 已取得真实 RGBA、请求 OFF。到 10524 已消费 29 个全局视口帧、29 quiet。10525 的原 30 s 墙钟预算耗尽，第四笔 Authority Complete、奖励、退役未发生。11 月 14 日在相同边界还有 2.094 s，凭第 30 个全局 viewport token 完成确认。30 次用于提供有限观察窗口，最后连续 6 次 quiet 用于判断窗口末段没有新增专属产品完成。这两个数源于项目诊断合同。未找到 Isaac Sim 4.5 SDK 规定这些次数，或表明 viewport 机会是产品 GPU 队列清空的同步凭据。10 月 7 日 single-view 明载实际在途为 0，10 月 8 日集成记录也为 0，本轮 G 亦为 0。在本轮定向核对的历史证据中，未确证非零 Native 在途；非零和跨请求迟到有 CPU 注入覆盖。[P0 同边界差分](../20261122/LIFECYCLE_MRTA_S3_EXP_P0_NATIVE_HANDOFF_DIFFERENTIAL_AND_EXPERIMENT_READINESS_REPORT.md) · [Single-view 原始合同](../../202610/20261007/CR12_SINGLE_VIEW_CAMERA_CAPTURE_REPORT.md) · [保持采集设计](../../202610/20261025/CR12_POST_POSITIONING_HOLD_AND_CAMERA_ACQUISITION_PLAN.md) · [生命周期实测](../../202610/20261008/CR12_EXECUTION_LIFECYCLE_INTEGRATION_REPORT.md)

| 能力 | 本轮实现和证据 |
|---|---|
| A 产品禁用、B 停止接收 | 原 Hydra disable 及实际读回，清除业务 accepting，原 Camera.pause 返回。独立 observer 继续存在。 |
| C 独立 custody | 原路径确认产品、prim、请求、generation、source/frame/time 和 buffer，独立不可写像素与 metadata 由消费者持有。精简只对已接受、正常且未取消的请求开放。 |
| D 下一请求隔离 | 同产品复用时，用设备、Stage、请求代、ON frame baseline 及有理 source 时间窗匹配。窗口为 ON 后至 OFF（含 OFF）。唯一可归给已关闭旧代的迟到帧在发布前隔离；同帧改变来源时间、无归属/歧义、OFF 后新源或假 OFF 保留错误。当前代在途且来源早于或等于 OFF 的事件可以记录；不会重写已持有的像素。归属是项目可见 source 窗口，不是 SDK 提供的曝光请求 ID。 |
| E quiet 诊断 | 显式选择 `accepted_window_v1` 后，30/6 继续按实际机会计算为独立诊断；正常业务关闭可在真实 OFF 读回成立时完成。默认详细模式和异常/取消路径保留原 30/6、240 intervals/30 s。 |
| F 最终释放 | 使用原 STOPPED/main cleanup 等资源资格，业务 OFF 不触发资源销毁。没有将 pause、0 quiet 或 30 quiet 当作设备队列排空证明。 |

隔离入口在新冻结输入中显式选择该策略，并通过当前生产 team、request、owner 和原 snapshot 接收路径执行。正式调用不传该选择时继续使用详细策略。既有 completion guard、精确 receipt、retirement 和 custody 守卫不变；新模式沿用它们读取的业务资格，业务 reviewer 分别复算实际 quiet 数与业务关闭。自然 Authority/Reward 核心未改动。真实 G 只验证一个隔离请求；多请求业务 Complete、后续绑定与迟到帧隔离的验证范围为 CPU。[Team](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) · [请求 FSM](../../../../../../../../scripts/environments/_cr12_single_view_capture.py) · [业务 reviewer](../../../../../../../../scripts/environments/_cr12_multi_robot_business_review.py)

## 回归、版本与资源

最终定向集为 **104 passed、25 subtests passed、1 failed**。唯一未通过项是下述 ScanExecutor 源码结构断言。另行单跑的 4 个新版 OFF 用例均通过，已包含在最终定向集中。

- 已核对工作树起始入口 SHA-256 为 `76cf93ccbeb0c8706dd60cd65c4a49b1b0bd563440e038e8c299672d208c39cf`。本轮入口新建独立实验组、复用原实测初态并冻结实际依赖、区分运行身份、兼容无 getter 的合成设备端口，选择新版正常 OFF。H/G 测试入口 SHA-256 同为 `7124ad4b162617d671aaba86f4717e9535c16d83e6b91b4c6a065bb3d8350704`。两次 direct/asset、C1、场景与预算清单相同。[隔离入口](../../../../../../../../scripts/environments/run_cr12_isolated_camera.py)
- Native 前贯通 CPU 使用实际隔离入口的 bind、after_outer_update、callback、原 PoseMonitor、真实 Camera owner/FSM 与合成 SDK/物理端口，从初始化到 121 个反馈，再到 ON、图像、OFF、结果记录与合成设备释放。贯通检查覆盖初始/测量分界，未放宽 init_physics=4。补充 CPU 通过真实业务 bridge 的 Complete/退役/再绑定，注入同产品旧缓冲、旧 source、重复及首次迟到的帧、OFF 后新源、错误 OFF 读回，以及有/无 custody 的取消，验证旧像素不可改写，未过资格的请求不能完成。[贯通测试](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/repro/test_continuation.py) · [正常关闭与异常回归](../../../../../../../../source/isaaclab_tasks/test/test_cr12_accepted_window_off.py) · [OFF 定向结果](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/cpu_off_policy.txt)
- R3 的 dual partial-finally 失败已定位到测试执行抽取出来的 finally AST 时未提供 `release_capture_with_record`，其 NameError 被该 finally 按 cleanup failure 收集。测试现提供实际 helper，两个已构造 owner 各 release 一次，保留原主错；未修改 SDK 清理。另一个旧测试按精确 AST 拼写要求两条独立 `if`，现有 ScanExecutor 把其中一处并入复合条件，另一处是 `elif`。该断言仍失败；本轮隔离入口使用自己的实际 callback 及 PoseMonitor，CPU 贯通与两次 Native 分别覆盖到位。此次未重写旧 ScanExecutor 测试。[修正的 cleanup 测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_dual_camera_capture.py) · [定向回归实录](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/cpu_results_final.txt)
- H 和 G 新 Journal 各 26,608、18,609 行，独立校验序号、seal、前缀原始字节散列。H/G 进程均自然退出，exit=0、forced=false、剩余 PID 为空。两次 timeline stop 均返回，最终观察到 STOPPED 与 source cleanup；封存的物理停止判定均为 STOP_UNCONFIRMED，Python 层 app.close 返回均为 NOT_OBSERVED。**H** 主清理时不具备原 STOPPED 上下文，设备 release 未执行。**G** 具备原主清理资格，三产品各自 release 返回 complete=true、errors=[]。[H 监督](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/H/attempt_01/owner.json) · [G 监督](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/G/attempt_01/owner.json) · [独立审阅脚本](../../../../../../../../logs/scan_assignment/20261124_m3n50_m2_b_r3_r1_camera_continuation/repro/review.py)
- 实际命令使用 `C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 scripts/environments/run_cr12_isolated_camera.py --mode H` 及 `--mode G`；child argv 在各自 owner.json。未新增长等待、render/update 或训练区间。Git 基线为 `main`、HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`、ahead 5，暂存区空。修改范围为上述隔离入口、Camera owner/请求/team、业务 reviewer、定向测试、正式报告和两处导航；原 M2-B/R1/R2/R3 成果保留，未执行 git add/commit/push。

**下一步最小建议。** 保留 GUI frame 409 作为正对照，定向检查同一产品的颜色 RenderVar → host copy → RGB annotator 在 Headless Kit 中哪一段没有发布有效数组。优先对照本轮两份 Kit 的颜色变量与 annotator 图连接记录。若需新的 Native 验证，另行授权一次有明确假设的 Headless 隔离复测。当前不具备直接启动数小时 Headless 自然 r1/t13 全链路复测的依据。
