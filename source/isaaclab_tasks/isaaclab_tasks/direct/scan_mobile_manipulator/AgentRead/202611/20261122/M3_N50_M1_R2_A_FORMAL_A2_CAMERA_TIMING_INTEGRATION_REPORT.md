# M1-R2-A · M3/N50 正式 A2 定位控制与 Camera 时间合同一致性集成

**2026-11-22，供 GPT 独立审阅。** 在 Training 的显式 CPU 执行 map 中，r1/t13 由原 Resolver/Authority 取得 Claim。控制 Session 用到站后的实际夹具状态构造 A2，Camera 在同一已绑定请求上冻结 9241 步定位额度。理想反馈第 8761 步达到原 WORLD 目标，随后同一业务时钟完成合成采集、OFF、Authority Complete、精确交付、双退役和下一 OPEN。此结果支持申请一个独立批准的代表性 Native 单任务验证。全域可执行性、物理到位及学习效果仍是 UNKNOWN。

## 分类与证据单位

| 分类 | 本轮覆盖 |
|---|---|
| IMPLEMENTED | 显式 Training A2 分派、按 Pair 的 seed、接管时一次冻结 Camera 时间、计划与请求身份日志、独立数值审查。 |
| CPU_VERIFIED | 原 3 台机器人、原 50 个任务，策略投影容量 10/300，首请求 t13 的实际 CPU 控制、D12 完成与奖励。另有 t46 正例、t20 负例、A0 和超时端点回归。 |
| SYNTHETIC_DEVICE_VERIFIED | 合成后端的独占 product、fresh RGBA、原请求 custody、30 次安静机会、OFF、收据对象及两次设备退役操作（每类各一次）。 |
| PARTIALLY_VERIFIED | 正常首次接管做了业务闭环。后续 retarget 共用同一工厂和持久 controller，未做第二任务闭环。数值 Reviewer 的 CPU 控制复算与 Native 全流水审查分别记账。 |
| NOT_NATIVE_VERIFIED / UNKNOWN | 未启动 App。实际 PhysX getter、真实驱动跟踪、接触、Camera 外参读回、真实 RGBA、真实 OFF、Native close/exit、实机集成均缺少本轮证据。49 项未完成，无 Team SUCCESS。 |

## 版本和来源

工作根目录为 `E:\Project\IsaacLab_HARL`。分支 main，HEAD `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`，比本地 origin/main 多 4 个提交。工作树已有 M1/R1 未跟踪的 CPU 分析、配置、测试、报告及已修改导航。本轮工作以磁盘源码和实际 CPU 文件为依据，未将脏工作树视为 HEAD 内容。源码、配置、测试与证据的字节 SHA-256 见本轮身份清单。历史 R1 的单独设备时钟和 t13→t41 的运动结果继续归在 R1。[源码与证据身份](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r2_a/final/identity.json) · [M1](M3_N50_M1_CPU_DOMAIN_READINESS_REPORT.md) · [R1 实验](M3_N50_M1_R1_EXECUTION_FEASIBILITY_RECOVERY_REPORT.md) · [R1 提案](M3_N50_M1_R1_MINIMAL_PRODUCTION_CHANGE_PROPOSAL.md)

新的 `cr12_scan_execution_map_v1` 实例标明 **M3/N50 A2 CPU INTEGRATION ONLY**。仅有 (0,20)、(1,13)、(2,46) 三个测试 Pair，保留 r0/t20 是为了复现拒绝。每行保留原站、WORLD 目标摘要，并内嵌 R1 对应 JSON 的 `seed` 六维值、记录名、文件散列和来源。读取 seed 无需历史日志。场景文件 SHA-256 为 `df98551e855e1a364db077c1a8ef18aff6bfbb50adb80a41c94304eda33310f5`；taskset 为 `5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e`；新执行 map 编译身份为 `c345c0f2f3b8c45ec22ea51c307a969602afe065f514cf970939bd2c27b9f263`。显式版本、执行摘要、taskset、H 和原 50 个 WORLD goal 摘要随 Training 身份冻结，Reviewer 可由该身份重读并验证内容。[CPU 执行 map](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_a2_cpu_integration_v1.json)

| 入口 | reference / DLS | Camera 定位 |
|---|---|---|
| 原 Training 默认、原技术验证 map 和 M1 候选 map | TaskJointArcReference，current-reference DLS，原 CommandIntegrator | integrated demo 的 3120，整请求 3960 |
| 原 N15 Controlled | 历史 scenario 选择和 N15 固定 Pair 的 ActualStartReference / previous-reference DLS | 保留原 Camera 选取逻辑 |
| 显式 Training `layout_b_training_a2_v1` | 使用当前 robot-task 的 endpoint seed，调用原 N15 ActualStartReference。用实际基座、q 和控制器 limits 求端点。DLS 反馈参考前一时刻，叠加 nominal increment | 绑定后待接管时，取本次 segment.total_steps |

原 Controller 检查实际 q/dq、raw DLS ≤0.035 rad、候选与实际差、单步位置、float32 量化后速度和关节向内余量。转交沿用原 previous、generation、dt、limits，在读回成功后 commit。PoseMonitor 的 DIVERGENCE、121 个稳定样本、满一秒、WORLD 位姿与速度条件均按原实现执行。保留资产、目标、PD、运输包络、局部/工件/多机几何及奖励公式。没有新几何阈值或第二套运动 deadline。版本匹配和计划归属只服务新 map 的原请求身份；旧入口继续原路径。Allowed set 只用于本次 CPU 测试，未改正式技术验证 map 或 M1 的 45 条候选边。

## 定位、Camera 和各时钟

1. Claim 成功后 `MultiRobotCameraTeam.bind` 消费原 preclaim proof，用本次 goal_id、capture_id、token 和 ordinal 建立一个 READY_OFF 请求。Runtime 在 Claim 开始 request wall 计时。运输与停车消耗完整业务 Physics interval；Camera 局部 step 此时仍是 0。
2. Station 边界进入 `_begin_arm`。初次走 adapter.begin_arm，后续走 session.retarget_positioning。后者在前一运输 hold 的最后反馈后，以当前 base/q 重新建段，保留 generation 和既有 previous。初次接管可以预计算首个 proposal，首条反馈尚未消费。
3. 仅新版本在该边界将已建 Session 交给原 Camera owner。请求在原来的 READY_OFF→MOVING_OFF 转换中一次取段长，核实 OFF，原 binding、请求对象、年龄、frame/custody 所有者不变。重复 start 由原状态机拒绝；迟到时无法增加额度。绑定时的默认数值没有消费，运行时有效值以此转换后的记录为准。
4. 每次提交后下一条反馈由 Session.observe 消费，Runtime 用 command_id 减 segment_start_command_id 得到局部步数。只有 PoseMonitor 首次实际到位才产生到位 tick。Camera 沿用相邻步检查、原 fresh 条件和独立 OFF 观测。OFF 后仅 Session 消费最近完整 D12 的剩余 hold。
5. NumericSourceSink 从冻结场景与独立控制状态重建实际段、逐步命令和 monitor。在 m2_arm_started 对照先前 m2_camera_bound 的身份、接管钟、完整 reference record、Camera 冻结额度和 start_step。定向试验将记录中 pose_steps 换回 3120 后，Reviewer 在接管事件拒绝。原 stop/finalize 仍要求完整反馈、无 pending、原 hold/OFF、有效 custody、完整 D12、Authority 收据匹配；单 Pair 不满足全 N50 的审查覆盖条件。

| r1/t13 的量 | 步数 | 解释 |
|---|---:|---|
| 运输 / 停车 | 903 + 120 | 初始 Carrier 目标序列及末端无提交观测。 |
| 计划定位 / Camera pose | 8521 + 120 + 600 = **9241** | 实际 q0、求得的 q1 决定弧长；桥接到原 WORLD goal，预留 600 步定位。Session 和 Reviewer 的 positioning_limit 均读该段。 |
| 理想反馈观测定位 | **8761** | 73.0083 s 逻辑定位时间；参考结束后满足稳定窗口。 |
| Camera 总请求额度 | **10081** | 9241 定位 + 600 采集 + 240 OFF。后两段各自仍有独立的 60 s / 30 s wall 限制。 |
| Session 普通 / 带 D12 尾部上界 | 10082 / 10093 | 原 session 消费口径为 plan+841 / plan+852，允许边界反馈与最后整槽；这些步不延长 Camera 窗口。 |
| CPU fixture Horizon | 12000 intervals / 1000 D12 | 仅本测试，执行到 816 个 D12 后观察 OPEN。正式 Training 配置的 H、K 和 schedule 未改。 |
| 业务 / 控制 / 管理时间 | 每 D12 12 个 interval | Camera controlled time = local/120；合成源读回用原 float32 NATIVE_DT；账本每个完整槽结算 0.1 s。总计时还包括运输。请求 wall 从 Claim 起算，和 App/进程关闭预算各自独立。 |

运动侧的不可变 task request 保存 attempt、robot、task、WORLD goal 和场景摘要；Authority binding 持有 claim token、goal/capture ID。Runtime 沿用 `require_task_write` 验证本槽的 live binding，Camera 从同一 slot 的 Session 取得段，核对执行 map 摘要、robot/task、run 和 WORLD goal。接管事件同记两侧身份，因此可追溯到唯一 Camera ordinal，无需另造 token。

新版本 profile 的静态定位参考上界为 17854 步，来自既有 N15 关节域推导；每个实际请求使用自己构造的段。执行合同中的 `demo_budget_derivation` 记录继承的旧 demo 行政墙钟推导，其中的 20/26 s 和 3120 不被 A2 Session 或 Camera 当作请求额度。Episode H 仍可在任务结束前截断业务。

## 同一业务时钟上的 r1/t13

Station `[-4.96794619044, -0.0752325719, 0.053, 0]`。实际 CPU 基座取自编译运输末端，x 为 −4.967946338468467 m，y 为 −0.07523257100140747 m。Scanner 的 WORLD 目标摘要为 `79a44bdf56b840c3f48eb2273f0ef5a0a177189fe7d0b91341ef307a170845ca`。零位起始，按原 q/dq float32 命令在下一条 Physics 边界理想读回。每个业务槽持续运行原 Bridge、Resolver/Authority 和 Reward Ledger；脚本只在首个合法决策提出 t13，之后提出 NO-OP。没有接入 Actor、优化器或采样更新。[逐步命令](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r2_a/final/r1_t13_commands.npz) · [请求、收据与复算记录](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r2_a/final/chain.json)

| 全局 Physics 边界 | 定位/请求局部步 | 业务事实 |
|---:|---:|---|
| 1 / 3 | 0 | 首个 OPEN 合法 Claim；业务 interval 原点 b=3。run=CPU_LAYOUT_B_SYNTHETIC、env=0、episode=0、r1、t13、claim_token=0、request_ordinal=0。 |
| 1026 | 0 | 运输和停车 1023 intervals 后接管。Camera 在原请求上冻结 9241 / 10081。 |
| 4147 | 3121 | 同一请求处于 MOVING_OFF。旧窗口在同一步的负向试验触发 POSE_TIMEOUT。 |
| 9787 | 8761 | WORLD 位置误差约 0.000526 mm，角误差约 3.18×10⁻⁷ rad；121 个稳定样本跨度 1.00000005 s。监视器产生第一次 POSE_REACHED，原请求随后开启采集。 |
| 9788 | 8762 | 合成后端发出本机 product 的新 RGBA 回调。原请求接受 fresh 数据并持有 custody，随后关闭。30 个合成安静机会在同一 Physics 边界内被观察到，OFF 确认。 |
| 9795 | Session 8769 | 完成尾部 7 个实际控制反馈。原 Bridge 在 [9783,9795] 整槽 finalize，Authority 收据 816，facts token 815。Camera 和 Adapter 各退休一次。 |

这条链有 9792 个连续业务 interval，816 次 finalize，1 个 Claim、1 个 binding、1 个完成、1 张 exact delivery。奖励键 `(env=0, episode=0, transition=815)`，同槽 ΔCompleted=1、Δt=0.1 s、team_reward=**0.9996**，owner=(t13,r1)。交付当场验证 receipt、live binding、pending 和 Authority result 的对象关联；goal/capture ID 后缀始终为 `r1_t13_claim0_goal` / `r1_t13_claim0_capture`。下一 OPEN 的原 3×50 task mask 与初始 mask 逐元素比对，仅 t13 被关闭；r0/t20 和 r2/t46 仍可提议。t20 的“可提议”只表示测试许可。terminal=false，重建与 terminal ACK 均为 0。

合成来源为解析 FK、actor Jacobian、源模型 COM、理想 q/dq 读回和 fixture-owned RGBA/渲染回调。Camera product、Camera prim、fresh、custody、quiet/OFF 和业务收据由原消费者核对。交付策略为原 raw-held-with-custody，检查实际持有的合成 RGBA 和精确收据，没有保存 PNG 的成功声明。合成 wall/outer 可在同一 Physics 边界服务设备；该例的 OFF 消耗 0 个额外 Physics 步。CPU 没有创建真实 render product、调用 PhysX getter 或生成 Native 截图。

独立数值接收器从重读的场景和另一套控制器开始，重算并对比 **8769 个 proposal 和 8769 条相邻反馈**，最后进入 REQUEST_COMPLETE。原源码几何函数在本次命令的实际 CPU 站位检查了每个中点和终点，包括本机、工件及另两台停驻机器人。定位阶段 17522 点，加上采集及尾部后共 17538 点，失败数 0。NPZ 形状为 [8769,2,6]，内容依次为 float32 q、dq，最大绝对命令速度约 0.079966 rad/s。定位前缀小端 float32 字节 SHA-256 为 `dca4c66e38e380600b4a3b0175de0bb2d0d89ddfa55ebab80c4a0f0ce2ca0144`。这是离散源几何；连续扫掠和实际碰撞/接触未测。

CPU 源回执、读回与 readiness 的 Native 相关字段均来自测试夹具；Session、Camera、Bridge 和 Ledger 消费这些合成输入。测试直接调用 Runtime 到站接管、Camera tick、数值 Reviewer 的 proposal/feedback 方法，覆盖实际数值状态转移。没有回放带原生 getter/setter 事件的完整 journal，也没有将这条轨迹交给全队 Native success 封存器。

## 定向回归与局限

最终工作树的 R2-A 定向测试 **7/7 通过**，CPU 总墙钟 479.44 s，其中含逐步源几何和数值复算的完整业务链用时 430.20 s。这些是本机测试耗时。[最终 pytest 输出](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r2_a/final/pytest.txt)

| 样本 | 当前结果 |
|---|---|
| 旧 Training A0，r1/t13 | 397 次 commit 后，local 398 原 raw DLS 拒绝。 |
| 新 A2，r2/t46 | arc 8225，计划 8945，第 8465 步到位。单测只覆盖定位。 |
| 新 A2，r0/t20 | arc 8538，计划 9258。8540 次 commit 后 local 8541，原错误 `q_IK violates hard-limit margin`。未以量化例外处理。 |
| Camera 界限 | 旧版本允许 3120，3121 拒绝；A2 样本允许 9241，9242 拒绝。原 READY_OFF 单次转换拒绝在活动请求上重新 start，已耗步数保留。 |
| 版本与绑定 | 正式 TrainingConfig 显式选 map，核对 50 个原 goal；改变接管 q 和 base 后，reference 读入新初态。foreign attempt 在开钟前被拒绝；活动请求尝试重新 bind 触发原 camera_rearm_unretired，旧对象及 binding 数保留。 |
| 旧版本回归 | 旧 Camera、N15、M2 控制相关测试合计 **48 passed，1 failed**，另有 17 个 subtests 通过。失败项为旧测试对 `Cr12PoseControlSession` 源码的 AST 计数，预期 2 处完全相同的 if 条件，当前为 1。该测试与被检查的 `_cr12_scan_executor.py` 均逐行等于 HEAD，在 HEAD 独立计数也为 1。此已存在的红项保留，未改旧执行器或测试预期。 |

回归和超时端点记录均来自本轮。历史 R1 的 dense geometry 只随其原 NPZ 引用，不用于证明本次稍有量化差异的轨迹。[正例](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r2_a/final/r2_t46_numeric.json) · [负例](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r2_a/final/r0_t20_numeric.json) · [A0](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r2_a/final/r1_t13_numeric.json) · [超时](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r2_a/final/deadlines.json) · [旧回归原始输出](../../../../../../../../logs/scan_assignment/20261122_m3n50_m1_r2_a/attempt_02/legacy_regression.txt)

## B2 只读接口核对

上个任务完成后，Bridge 先消费本槽 Authority result、ack exact delivery，随后 Camera 和 Adapter retire，下一次 OPEN 才能由 Resolver 建立新的 Claim。当前 continuation 在 `_begin_route` 的新任务 binding 和上次 delivery 下，立即调用 `begin_transport_hold`，锁住实际 q_hold，与 Carrier 提交数一一对应；没有现成的“新 Claim 后、Carrier 前”的主动收臂段。IDLE_MAINTENANCE 也不持有新任务运动授权。

若下一轮批准 B2，可在新 Claim 下、首次 Carrier 提交前引入一个由同一 slot 所有的固定基座运动段，沿用 persistent controller/generation，并在段结束后按原运输包络切换。离站属于新任务 wall、业务 interval、episode H 和新任务受控运动额度；运输属于 Carrier/业务预算；到站后的定位和采集/OFF 属于 Camera 的原局部时钟。只要保持 Camera READY_OFF 直到到站开始定位，新任务 Camera total_steps 不会在收臂期间提前消费。R1 的 7372 步非零收臂仅有独立运动证据。若离站失败，只记录新 binding 的失败和资源/关闭证据，上一张完成收据和已结算奖励保持有效。需要另审 Runtime 的阶段所有权、命令及预算接口，目前没有证据要求改 Authority 或 Action Mask。本轮未修改 _begin_route。

## 申请下一阶段代表性 Native 验证的最小建议

建议只申请 r1/t13，其他两台停驻。沿用上文 Station、原 goal、`layout_b_training_a2_v1` 和配置内 r1/t13 对应的 R1 seed，约为 `[0, 1.308887895, 1.719653313, 0, -3.028541208, -0.785398163]`，执行时使用文件的完整精度。Native 到站后重新从实际 q/base/limits 求段长，当场记录；CPU 的 8521 弧步和 9241/10081 仅用于此次申请估算。

以该 CPU 计划为例，运输/观察 1023 + 定位 9241 + 采集 600 + OFF 240 = 11104 个业务 interval。按最近完整 D12 需容纳约 11112 步；若按 Session 的最宽尾部上界预算，1023 + 10093 = 11116，再向上对齐为 11124。另计初始化、drain、Camera 服务和 App 关闭。当前正式开发 H=120 无法覆盖，建议另批单任务验证窗口或独立执行配置；本轮 CPU fixture 的 H=12000 不能授权变更训练 H。实际到位与设备响应可能不同。估算若实测每 interval 墙钟为 0.25/0.5/1.0 s，11112 步约为 46/93/185 分钟，另加构建、证据 IO 和关闭。这里是条件估算；无本轮 Native 吞吐测量。现有任务墙钟 7298 s、playing 18245 s、owned tree 18975 s 均须与获批方案核对；最后一档已超过任务墙钟。不要把仿真 1/120 s 当墙钟吞吐，也不要复制 N15 长墙钟。

待获得的证据包括实际三机加载和 Station/装配、实际 q/dq 与关节 limits、J/COM/FK、previous target 与 float32 setter/readback/commit、每个相邻 Physics 时钟、原几何和接触、WORLD 稳定条件、引擎发布的 Camera pose/mount/optics、本机新 RGBA/OFF、custody、Authority/奖励/交付、双退役、退出后的 OPEN。单独判定首个原生故障、设备 release、Physics stop、App close 返回和进程退出。任何缺失项只按已有前缀记录。当前 CPU map 中两条其他测试边及全 50 项训练域不在该建议内。Native、后续 B2 和任何新增执行阶段仍需单独批准。

## 修改与复核入口

调试中，直接导入训练收集器触发了原 CPU-only 导入保护。夹具改用正式容量投影、决策 mask 与 Ledger 接口，保留该保护。初版运输回放的目标数组索引提前一项；最终夹具将第一个 interval 对应第 0 项，依序消费 903 个目标再停车 120 步。最终数据使用此顺序，并增加了逐步数值及源几何复算。早期试跑保留在同一证据父目录。

| 路径（前九项在 scripts/environments/） | 变更 |
|---|---|
| _cr12_reselected_control.py | 新 Training 版本标识和精确选择函数 |
| _cr12_layout_b_scenario.py | Training map 版本、按 Pair 的只读 seed 与身份 |
| _cr12_layout_b_profile.py | 新版本的静态上界和动态计划说明 |
| _cr12_demo_reference.py | 初次与 retarget 的公共 actual-start 工厂 |
| _cr12_arm_positioning_session.py | A2 首次转交原 previous/generation |
| _cr12_multi_robot_camera.py | 当前绑定、任务目标和 Session 段的接管 |
| _cr12_single_view_capture.py | 在原 READY_OFF 转换内冻结 pose/total |
| _cr12_multi_robot_runtime.py | A2 到站建段与 Camera 开钟的顺序及证据 |
| _cr12_multi_robot_numeric_review.py | 冻结场景的控制重建、绑定和时间审查 |
| scripts/environments/configs/cr12_layout_b_m3n50_a2_cpu_integration_v1.json | 独立三 Pair CPU map |
| source/isaaclab_tasks/test/test_cr12_m3n50_a2_integration.py | 时钟、设备、奖励、数值、原拒绝及超时回归 |
| AgentRead | 本报告、TASK_PROGRESS.md、REPORT_INDEX.md |

CPU 复核入口为 `C:/isaacenvs/isaac45_harl/python.exe -B -m pytest -q source/isaaclab_tasks/test/test_cr12_m3n50_a2_integration.py`。如需持久保存可指定 `CR12_R2A_EVIDENCE` 指向新的目录；缺省输出在 pytest 临时目录。本机 logs/scan_assignment 为 ignored，复算依赖工作树中的 M1/R1 CPU 分析模块和 M1 候选配置。训练、奖励、Resolver、Authority、mask、原技术 map、50 个任务和设备判据无改动。未运行 App、Native/GUI/headless Physics、M2/N4 新实验、HAPPO 或多规模训练；未执行 Git add、commit、push 或清理历史数据与 checkpoint。[定向测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_m3n50_a2_integration.py)
