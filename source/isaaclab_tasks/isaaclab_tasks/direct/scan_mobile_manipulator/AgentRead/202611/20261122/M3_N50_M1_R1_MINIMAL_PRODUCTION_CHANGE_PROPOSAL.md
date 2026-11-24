# M1-R1 · MINIMAL_PRODUCTION_CHANGE_PROPOSAL

**状态：仅供审阅，生产接线待用户批准。** 建议先审议 r1/t13 的首任务定位及其请求计时合同，再单独审议 t13→t41 的 B2。前者解决单任务时间轴断点，后者解决上次交付后机械臂如何回到运输包络。全 50 域训练仍需额外证据。[M1-R1 主报告](M3_N50_M1_R1_EXECUTION_FEASIBILITY_RECOVERY_REPORT.md)

### 1. 单任务采用独立版本的 A2

- **依据。** t13、t46 以原 WORLD 目标在相同输入下取得理想反馈稳定到位，t13 的全命令中点/终点源几何通过。原 Training 三个代表例均在局部步 382–398 失败。A1 调慢后仍有跟踪拒绝或独立几何失败；t20 即使采用 A2 也在第 8541 步触及 qIK 向内余量。
- **分派。** 在 `LayoutBTrainingScenario` / Training 配置冻结一个显式运动版本及每对有来源的 endpoint seed。扩展 `_cr12_demo_reference.make_reference` 的候选版本分派，传入当前实际 base/q、limits 及对应 seed，复用 `ActualStartReference`。现有 `MultiRobotArmSession.prepare` 对此类型已有 N15 previous-reference/ff 分支；审查首接管及 retarget、`positioning_limit`、`request_limit`、numeric reviewer 和配置身份重建是否消费同一版本。避免用 controlled scenario_id 冒充 Training 或移动历史三请求选择。
- **时间合同。** 控制采用实际规划出的 arc+120 桥接+600 定位额度。当前 Camera bind 固定选择 integrated demo 的 3120 定位 / 3960 总步；真实代码试验在 3121 已拒绝。若批准新版本，可在 `_begin_arm` 构建已绑定的本次 segment 后、首次 arm feedback 前，由请求所有者一次接收该 segment 的确定定位额度；同步计算其总定位加原有采集/关闭额度，并在 reviewer 记录关联。这个改变**会延长该版本的定位行政窗口**，必须明示批准。原 Camera 开启前的稳定、fresh、保持、OFF 条件以及独立采集/关闭时限均继续使用。若用户选择保留固定 3120，则本次 A2 轨迹不能作为完整请求；可另行在原预算内找近距离/短关节弧代表例，当前尚无见证。
- **预算影响。** r1/t13 理想定位需 73.008 s，r2/t46 需 70.542 s；还须为实际运输、采集和退役另计预算，复核 session/command 上限、H、wall、资源及 numeric replay。延长单个控制窗口不自动延长训练或获得 Native 授权。不把 N15 的固定首请求、诊断窗、Probe 封存和长墙钟接入训练。[N15 数值方法](../../../../../../../../scripts/environments/_cr12_reselected_control.py) · [Camera 绑定](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) · [Camera 实际超时](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/device_boundaries.json)

### 2. 连续任务采用新请求下的受控离站过渡

- **触发与所有权。** 先按既有路径完成上次采集/OFF、Authority finalize、exact delivery、双退役，照常开放下一次 Claim。下一任务取得真实 binding 后，由 `_begin_route` 所属 slot 在原地执行业已审阅的 B2。候选落点取有来源的非零收纳姿态，由实际 q 生成有时序的受控过渡；目标带新请求所有权、控制器连续、底盘保持、Camera OFF。新扫描 goal 保留作新站的定位目标，不用收臂参考替换。
- **最小接线。** `MultiRobotArmSession.enter_idle` 仅固定上次已提交目标；`begin_transport_hold` 仅在已交付边界锁住当前实际 q。须在新任务的 `CLAIMED` 与 `_begin_route` 开始提交 Carrier 之间扩展一个**执行会话相位**，允许已有预测/实际几何路径审查原地收臂；设备 FSM 在该段尚不开定位时钟，见证相位反馈应可重放。运输开启时仍取实时同边界 sample、原包络及当前新 owner，保留上一笔 delivery 的因果关联。原同边界 receipt 检查不能拿较早的 sample 冒用，需明确“上笔交付来源”和“本次运输切入的当前 source”两者。若扫描终态已合法，可保留直接运输。失败沿原失败收尾记录，无自动取消/重派。
- **工作量与约束。** 该样本收臂 7372 步，约 61.43 s，仅底盘运输另加 903 步。新任务的实际占有时间及由此产生的原时间成本会增加，需预算。新增一个执行阶段及其完成切换是生产行为变化；提出的是用原运输包络和原命令/几何保护验证切换，不增加全局硬准入、动态 Action Mask、物理阈值、Authority 状态或奖励项。若不批准 B2，可保留单任务验证，或先找能在扫描终态直接满足包络的其他站。现有 B1 小样本未取得这种解。[原运行接续](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [t13→t41 的运动证据](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r1_recovery/attempt_01/chain_r1.json)

### 3. 建议的回归及最小 Native 范围

先验证原 Training 与历史 N15 版本按原身份继续分派；同一输入用原 reviewer 读回新版本的目标、generation、float32 q/dq 和 stop。对 t13 同时驱动新版本定位与原设备证据，直到同钟稳定、合成收据、下一 OPEN。对 t13→t41 补整段真实设备模型时间、非零收臂、原地保持、第二次 Claim、编译起点、真实/预测几何及失败收尾。t20 的余量拒绝应继续可见。重点核对不同步暂停/重试不能重复提交，不用静态 map 替代运行时证据。

仅在审阅、批准并通过以上针对性 CPU 回归后，再考虑一次 M3/N50 代表性 Native 任务，在 t13 对齐实际 drive q/dq、前一已提交目标、候选、守卫、实际扫描位姿、fresh RGBA/OFF 和 exact delivery。若另批准连续段，再取同机第二任务的实际离站反馈和运输边界。行政预算应覆盖选定段；当前两任务运动模型已约 210.28 s，不含第二次采集。尚无依据推广到 45 条边或判定能完成 50 项。
