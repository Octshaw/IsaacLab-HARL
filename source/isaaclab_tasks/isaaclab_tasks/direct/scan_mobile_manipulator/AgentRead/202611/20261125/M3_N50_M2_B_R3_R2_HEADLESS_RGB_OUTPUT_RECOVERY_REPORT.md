# M2-B-R3-R2 · Headless RGB 输出实测

2026-11-25，Windows/D3D12，main，HEAD `23770d9d83781d49c6a3ac345773b48ca8ddfb08`，以含 M2-B 未提交工作的工作树运行。**官方最小场景取得真实图像，原三机场景停在读取像素。** C 的启动条件未满足，完整自然 App 使用 0/1，无新的自然 Journal、Complete 或奖励。

## App 账本

本轮联合工作按请求抵达的 00:30:04 起计。至 00:56:46 完成 A/B 独立审阅、CPU 分析、配置加载测试及报告核对，实用约 1601 s，预算 32,400 s（北京时间）。最终收口时暂存区为空。

|实验|输入与更新方式|专属产品证据|业务结果|owned-tree 秒|
|---|---|---|---|---:|
|A1|官方 SDK Camera、单立方体和顶灯、World.reset 与 World.step(render=True)|第 2 次 step 的产品事件与 SDK frame 均为 18|256×256×4 uint8 PNG|19.656|
|B1|原三机；RGB 的 CUDA buffer，读回 CPU|58 次专属 NEW_FRAME、58 次更新及 getter，58 次 buffer 拒绝；警告 LdrColorSDbuff|Physics 180 停止|206.672|
|B2|原三机；直接 attach 官方 LdrColor CPU annotator|56 次专属事件、更新及 getter，56 次 buffer 拒绝；警告 LdrColorhost|Physics 178 停止|217.734|
|B3|原三机；SDK 默认 RGB，交替使用原 outer 与纯渲染 outer|100 次专属事件、更新及 getter，100 次 buffer 拒绝；警告 LdrColorSDhost|Physics 172 停止|213.469|

合计 4/4 次、657.531/1800 s，单次均低于 600 s。四个 Windows Job 均 exit 0、无强制终止、无残余 PID。三个 B 的业务首项缺失都是当前请求的有效像素，记录的运行首错均为 `M2_HANDOFF_NOT_ESTABLISHED`。进程返回码只用于资源账本。[A1 owner](../../../../../../../../logs/scan_assignment/20261125_m3n50_headless_rgb_recovery/A1/owner.json) · [B1 审阅](../../../../../../../../logs/scan_assignment/20261125_m3n50_headless_rgb_recovery/B1/independent_review.json) · [B2 审阅](../../../../../../../../logs/scan_assignment/20261125_m3n50_headless_rgb_recovery/B2/independent_review.json) · [B3 审阅](../../../../../../../../logs/scan_assignment/20261125_m3n50_headless_rgb_recovery/B3/independent_review.json)

## 图像与调用链

A1 采用当前安装的 `isaacsim/exts/isaacsim.sensors.camera/isaacsim/sensors/camera/tests/test_camera_sensor.py` 的 World/Camera 创建方式，增加独立产品事件订阅、有限循环、像素一致性核对和 PNG 输出。Isaac Sim 4.5.0，Isaac Lab 0.36.23，Camera 0.2.9，Replicator 1.11.35，SyntheticData 0.6.10。四次均使用 `isaaclab.python.headless.rendering.kit`，`--headless --enable_cameras --device cpu`，独立用户配置，`/app/vulkan=false`、offscreen=true、active_viewport=false。A1 第一次 step 虽已有像素形状，但 rendering_frame=0，无匹配产品事件，故跳过。第二次产品 `/Render/OmniverseKit/HydraTextures/Replicator` 源时间为 18/30，SDK rendering_time 为 0.0666666701 s。SDK 缓存与 getter 像素一致，已解码 RGBA 的 SHA-256 为 `ff8ae3d8c2b564667eb653653bfa905ea9975b70bafe96e44a0eeb459c771cc4`。[实际 PNG](../../../../../../../../logs/scan_assignment/20261125_m3n50_headless_rgb_recovery/A1/capture.png) · [帧和 settings](../../../../../../../../logs/scan_assignment/20261125_m3n50_headless_rgb_recovery/A1/standard.json) · [有界示例](../../../../../../../../logs/scan_assignment/20261125_m3n50_headless_rgb_recovery/repro/standard.py)

本机 `Camera.initialize` 在同一产品 attach RGB 和 ReferenceTime。SDK NEW_FRAME callback 识别产品后读取两者；项目再核验 source identity、请求窗口并独立复制。Replicator 的 `annotators.py` 将默认 rgb 映射到 LdrColorSD，依据 attach device 选择 hostPtr 或 buffPtr。`annotators_default.py` 另行注册 LdrColor AOV。SyntheticData 的 SdRenderVarPtr 消费相应的 host/buff 导出。A1 同一路径可工作，并给出直接纹理复制到 host 的性能提示。B1、B2分别检验替换导出设备和 AOV 名称；两者最后实读均为 float64、shape=[0]。

B3 参照本机 `isaacsim.core.api/.../simulation_context.py::render`，在原交接入口用 `/app/player/playSimulations=false` 驱动纯渲染 update，随后恢复原设置。50 次返回时 Physics 时钟均未推进。使用随包 `omni.kit.hydra_texture` 测试的 DRAWABLE_CHANGED/result_handle 查询方式，原 r1 产品报告了 99 个 drawable 通知；末次 frame_number=240、swh_frame_number=241，LdrColor 与 LdrColorSD 均启用，均报告 640×480 的 RGBA8_UNORM。SDK 仍未交付可接受的数组。纹理属性说明上游存在颜色资源，具体的传输、图执行或读取环节仍待定位。[B3 产品读回](../../../../../../../../logs/scan_assignment/20261125_m3n50_headless_rgb_recovery/B3/attempt_01/native.json)

## 三机业务边界与收口

Headless rendering experience 显式依赖 isaaclab.python.headless、omni.replicator.core、omni.kit.viewport.rtx 和材质库；GUI experience 继承 isaaclab.python，并显式引入 PhysX property 扩展。本轮三机 Headless 实际生效的 renderer/hydraEngine waitIdle 均为 true，Replicator asyncRendering 为 false。原产品的相机姿态、挂载和像素来源检查贯穿全部比较。[Headless Kit](../../../../../../../../apps/isaaclab.python.headless.rendering.kit) · [GUI Kit](../../../../../../../../apps/isaaclab.python.rendering.kit)

三次 B 均冻结原 Layout-B、M3/N50、r1/t13、r1-only C1、W8、紧凑几何、原安装及外参；使用 R2 Physics 9793 的受控初态与 9792 已提交目标 #8768。独立消费者分别单遍核对 27,212、26,910、26,354 行及各自的封存摘要，并用 link_6 与原 Scanner WORLD 目标复算 Physics 2–122 连续 121 个样本。终点误差 0.003093 mm、0.000332°，最大关节速度 0.005081 rad/s，稳定跨度 1.00000005 s。三次均到达 POSE_REACHED、Camera ON 及本产品回调。B 中没有 snapshot、custody、实际 PNG、原始 RGBA 或正常业务 OFF。跳过同 App 第二请求。此前 GUI 的正常 OFF 结论仍来自 R3-R1。[独立消费者](../../../../../../../../logs/scan_assignment/20261125_m3n50_headless_rgb_recovery/repro/review_isolated.py) · [历史 GUI 实测](../20261124/M3_N50_M2_B_R3_R1_ISOLATED_CAMERA_CONTINUATION_AND_ACQUISITION_CONTRACT_SIMPLIFICATION_REPORT.md)

三个 B 均观察到 simulation stopped 和 source cleanup；设备 release 因原 main cleanup 上下文资格不足记录为 NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE，physical stop 为 STOP_UNCONFIRMED，App.close 返回均为 NOT_OBSERVED。A1 记录了调用 close，未观察到返回。业务 OFF、诊断 quiet、设备 release 各按自身证据记录。没有启动自然复测、第二次完整任务或训练；本轮无 Authority Complete、Exact Delivery、双退役及下一 OPEN 可供审阅。

复现实验使用 `C:/isaacenvs/isaac45_harl/python.exe -B -X utf8`。A1 入口为本组 `repro/run_standard.py`，B 入口为 `scripts/environments/run_cr12_isolated_camera.py --mode B1|B2|B3`，每个模式独立冻结与封存。已有目录受 fresh attempt 保护。代码变更涉及隔离入口、`_cr12_camera_capture.py` 的显式 annotator 选择和 `_cr12_multi_robot_runtime.py` 的选择传递；B3 观测局限于隔离入口。生产默认继续使用 SDK Camera。下一次最小实验是在该专属产品的 drawable 回调中，使用本机 Kit 的纹理资源读回 API，并验证其 result_handle 对应的源帧、时间、请求代际和冻结像素。该路径尚未得到业务验证。
