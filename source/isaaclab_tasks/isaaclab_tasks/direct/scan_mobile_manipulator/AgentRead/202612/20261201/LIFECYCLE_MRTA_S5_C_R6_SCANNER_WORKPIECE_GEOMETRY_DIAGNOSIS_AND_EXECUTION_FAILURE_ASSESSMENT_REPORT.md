# S5-C-R6 · Scanner–工件几何诊断与局部执行失败评估

2026-12-01 · Actual M3/N50 · 离线复算及只读优化状态恢复 · 待 GPT 独立审阅

## A. 结论

**post 4064 唯一命中的是 r0 第二次定位的第 290 个 nominal 关节目标终点。** 在原始反馈、原始快照和当前生产函数上，完整异常字符串逐字相同。未加 margin 时，凸包与三角网格的最近欧氏距离为 **4.016143 mm**。原合同对两物体各加 WORLD 轴向 2 mm 立方体。最近点沿该合同的 L∞ 距离为 **3.543365 mm**，小于合计 4 mm。有相交见证，因而守卫拒绝了一个确实违反安全余量的候选。Native 已接纳本拍三机反馈，实际姿态及上一反馈区间几何通过；实际 Scanner–工件接触与接触力为 **UNKNOWN**。

**主因是原离线主方案的中间路径漏检。** 使用冻结 Station、原 departure 和原 endpoint 也能复现，实际接续误差并非必要条件。名义终点有测量意义且通过本次几何检查。根因分类 **C + E（候选加 margin 几何）**，B 描述守卫的有效保守语义。本轮未发现可作小型正确性修补的生产缺陷。当前方案仍阻断安全推进。局部取消与 Release 是独立的可恢复性问题。

**U1 已完整发布，正式 CPU restore 通过。** 实际优化消费 256 个 D12，K2 的 82 槽只保留为历史证据。已有合同支持以新物理 Episode、draw 1 启动下一次收集。Native resume 与 U2–U8 待验证。最终分类为 `R6-OFFLINE-PATH-DEFICIENCY / NOMINAL-MARGIN-VIOLATION-REPRODUCED / U1-CPU-RESTORE-VERIFIED`。

入场核查了 AgentRead 规则、进展、索引、R5 主报告、pilot、Native 首错、result、压缩块、原审阅脚本和两份审阅结果、训练流水与已发布代。实际分支 main，HEAD `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`，已有未提交工作，暂存区为空。R5 近零偏航修正保持 NATIVE VERIFIED / CLOSED。早期已验收阶段沿用原结论。[R5 主报告](LIFECYCLE_MRTA_S5_C_R5_NEAR_ZERO_MOTION_RESPONSE_GUARD_ASSESSMENT_MINIMAL_CORRECTION_AND_NATIVE_LEARNING_RETEST_REPORT.md) · [R5 封存运行](../../../../../../../../logs/scan_assignment/s5_c_r5_m3n50_u8/attempt_01) · [R5 审阅入口](../../../../../../../../logs/scan_assignment/s5_c_r5_m3n50_u8/review_run.py)

## B. Native 原始状态、候选与几何

### B1. 时钟和数据来源

Stage ID 9223001，generation 1，/World/physicsScene。Episode `s5_c_r5_m3n50_u8_attempt_01_episode_000`，draw 0，local 20 → global 12，r0，claim token 3，store 238→239。r1 正在为 local 9/global 43 定位，r2 正在为 local 26/global 17 离站。包装类别 `OBSERVATION_CONTRACT_NOT_ESTABLISHED`，slot association 为 `NO_SINGLE_SLOT_ASSOCIATION`，异常中的 mesh namespace 确定为 CR12_0。终块 339 的 SHA-256 为 `2b4ddacee0b68fe4e08acbb04b3ec38498b0243e02c84c21750ebafbe8265946`，与 probe seal 及相邻块指针核对。定向复核涉及请求接续和定位前缀的块，未重新哈希整个历史目录。[原始首错](../../../../../../../../logs/scan_assignment/s5_c_r5_m3n50_u8/attempt_01/episode_000/probe_result.json) · [块、绑定和矩阵](../../../../../../../../logs/scan_assignment/20261201_s5_c_r6/geometry.json)

| r0 原始值 | post 4063 | post 4064 |
|---|---|---|
| 完成时间 s / source sequence | 33.858335099 / 627274 | 33.866668433 / 627424 |
| q，rad | −.176540, 1.047533, .803584, −.117929, −1.939337, −.965187 | −.177375, 1.051734, .806778, −.118378, −1.947062, −.969032 |
| dq，rad/s | −.100350, .504005, .385582, −.053454, −.932353, −.461408 | −.100440, .502910, .384753, −.053317, −.930385, −.460453 |
| Carrier 原点 WORLD m | .933340549, −1.843947291, .052999999 | 同前，原始六维速度均为零 |
| AGV / articulation root 原点 WORLD m | .933343232, −1.843948364, .052999616 | .933343410, −1.843948245, .052999496 |
| 反馈经 FK 的 link_6 / Scanner 原点 WORLD m | .399803, −.680683, 1.834094 | .400409, −.679811, 1.827513 |

Lightweight 在 trajectory 保留实际 q、dq、Carrier、AGV 与 root。表中末行以及 JSON 的 `scanner_fk` 是基于反馈的 FK。独立原生 link_6 body getter 的这一拍矩阵和该对象对的 contact/force 样本未见封存。运行时对实际 body pose 的检查已完成，可由后续事件顺序确认。生产以 `T_WE · T_ES` 得到 Scanner frame，T_ES 为局部 Z 轴转 135°；Camera 为 `T_WS · T_SC`，在 Scanner 系平移 (0, −.29635580444, .2455) m。碰撞顶点直接使用刚体 link_6 系。[位姿定义](../../../../../../../../scripts/environments/_cr12_pose_control.py) · [相机安装](../../../../../../../../scripts/environments/_cr12_central_camera_check.py) · [记录投影](../../../../../../../../scripts/environments/_cr12_lightweight_recording.py)

### B2. 实际消费者和数值指纹

post 4063 最后一次双目标提交 command 4064、局部参考 289，位置与速度 setter/getter 字节值相同。post 4064 在原 target getter 再次读回两者。位置为 (−.182839, 1.050984, .806481, −.118173, −1.947660, −.969348)，速度为 (−.088611, .501486, .381521, −.056337, −.926150, −.460995)。本拍实际 q 相对这个位置目标最大偏差 .005464 rad。未提交的 290 号位置候选为 (−.183576, 1.055158, .809657, −.118642, −1.955369, −.973185)，速度候选为 (−.088416, .500382, .380681, −.056213, −.924112, −.459980)。完整六维向量与矩阵在 JSON 中。

trajectory #627423 → interval_phase #627444 → failure #627449 → seal #627456。callback 先执行各机 source、同拍实际几何、前拍至本拍 measured mixed 检查，再消费反馈并写 interval_phase。随后 `_dispatch → _effort_geometry` 先测试 `q + DT·clip(dq, ±1.92)`，再测试 Force Drive 准备的 float32 q_ref。两次都调用 `validate_team_candidates`，每机先 actual，再 midpoint，再 endpoint。停车 r0 的 c1=c0，实际 AGV 的挂载由 inv(c0)·b0 得到。中间与终点关节用 q + u(q1−q)，按对应 Carrier、挂载和关节 FK 得到 link_6。检查全部在 drive commit 之前。异常经 `require_pairs → validate_team_candidates → _common_geometry → _effort_geometry → _dispatch → sequential_legacy_callback` 上抛，host.pump_to_pause 看到已失败的 runtime。[运行时](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [候选生成](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) · [原生双目标事务](../../../../../../../../scripts/environments/_cr12_native_position_servo.py)

| 同一反馈下的几何 | Scanner screen gap mm | 原判定 |
|---|---:|---|
| 同拍 q+AGV 的 FK 对照 | +2.021518 | 分离 |
| projected 中点 / 终点 | +1.648372 / +1.284434 | 均分离 |
| nominal 中点 | +0.695745 | 分离 |
| **nominal 终点** | **−0.606610744** | **NOT_ESTABLISHED；face 16796，support −0.517562532 mm** |

仅最后一行同时精确复现两种实体的数值，独立的 link_6_collision 为 part 289、+174.449690 mm。其结果与 Scanner 单独计算。拒绝时 Scanner frame WORLD 原点为 (.407060, −.676785, 1.821976) m。JSON 提供拒绝的 link_6、Scanner、Camera、含 mesh scale 的 collider 世界矩阵及两拍的观测输入。[生产复算和独立对照](../../../../../../../../logs/scan_assignment/20261201_s5_c_r6/repro/geometry.py)

### B3. 三角形、包络和原守卫

工件路径 `/World/Workpieces/AircraftSkinWithFrame/Mesh`，原 OBJ SHA-256 `9e779f2cfddbb2e9a60691217d2abb7bb780ecb2f5661c666397c55bf6119dc7`。26,959 顶点、60,664 三角形，毫米乘 .001，单位旋转，加 (−1.709499729155, −.830778200625, −3.08981591797) m，转 float32 WORLD 点后写入 identity Xform。原生为静态双面三角网格。几何准备按连通分量及三角形中心所在 .25 m 格子将所有三顶点包入分组，part 编号属于此筛查索引。[工件 author 和尺度](../../../../../../../../scripts/environments/_cr12_layout_b_workpiece.py) · [part 与筛查](../../../../../../../../scripts/environments/analyze_cr12_surface_domain.py)

- 任务中心射线命中 face **16267**，component 40、part 304，法向 (0, −.989275, −.146068)。拒绝 face **16796** 在同一面板连通分量靠近折边的位置，实际属于 **part 289**。顶点索引 (7924,7985,7986)，WORLD m 分别为 (1.500000, −.356349, 2.000393)、(.655000, −.398318, 2.094822)、(−.615000, −.398318, 2.094822)，面法向 (0, −.913810, −.406143)。相邻面 16792、16797 共面，13496 的法向为 (0, −.428577, .903505)，最近特征在其与 16796 的共享边上。两面所在 OBJ 对象名均为 obj1，没有更细的命名子结构支持将其单独认作某根支撑梁。
- 原输出 **part 260** 是筛查器最终 gap 数组的 argmin，该组只有 3 面，component 40，bin (−1,−2,8)，含邻面 16792。筛查器会将全局三角形筛查下界与各 part 的下界逐项取 max，精查随后遍历全网格候选面。原记录的 part 和 face 来自不同 reduction，不能按父子 ID 解释。该报告字段的歧义未影响安全判定。
- Scanner 的路径为 `/World/CR12_0/link_6/collisions/scanner_collision/mesh`，451 个 authored 点，convexHull。运行前 composed USD snapshot 身份 `f46e3c80d919d458d8a3d1d32845462c48031f156c6552548c9aa5ab8def2628`，与首块 runtime context 的 shape IDs 和 refiner 总身份相符。collider→body 已含约 .001 缩放和 Z 轴 135° 旋转，快照顶点已在 link_6 米制坐标，生产只再应用一次刚体变换。局部 bounds 为 (−.03740448, −.03740448, −.000000183) 至 (.28460243, .28461575, .38480800) m。顶点原始索引、字节及校验留在 result 的 snapshot；复算脚本直接解码并验身份。[运行快照](../../../../../../../../logs/scan_assignment/s5_c_r5_m3n50_u8/attempt_01/episode_000/result.json) · [快照解码](../../../../../../../../scripts/environments/_cr12_authored_collision_refinement.py)

screen gap 是在包围盒和已有分离轴上扣除 margin 后的带符号下界，单位米。refine 将凸包顶点减去每个候选三角形顶点，对差集凸包单位外法线平面 (n,b) 求 max(b)，再对 margin 求 max(b−.004·‖n‖₁)。与原 1 µm 容差比较。support 汇总最小证书值，face 记录未确证的面；负 gap/support 本身不能给出实体穿透深度。[生产精查](../../../../../../../../scripts/environments/_cr12_workpiece_pairs.py) · [原 margin](../../../../../../../../scripts/environments/_cr12_collision_refinement.py)

独立 CPU 对照以全网格 AABB 距离下界裁剪。对欧氏候选六面计算原点到差集凸包三角面的最近点，并以该轴重新投影校验。最近欧氏距离 **4.016142911 mm**，16796 与 13496 在共享边处并列。有效裸几何分离轴约 (0, −.98960344, .14382292)，沿它实际需扣 **4.533705444 mm**，差值正是 −.517562533 mm。进一步对 L∞ 下界入选的四面以 SciPy HiGHS 解凸组合最小距离。16796 上两侧 WORLD 见证点 (.397148549, −.401861298, 2.098365533) 与 (.400691914, −.398317933, 2.094822168)，各分量差绝对值均为 **.003543365 m**。两者中点同时落入各自 2 mm 扩张体，故换轴也无法为这对扩张几何建立分离。至此可分别确定裸 authored 几何分离、加 margin 几何重叠、原守卫拒绝正确。PhysX cooked shape 的运行时接触力仍未知。[几何结果和见证点](../../../../../../../../logs/scan_assignment/20261201_s5_c_r6/geometry.json)

## C. 主执行方案与接续路径

global 12（anchor 0，side −1）的冻结参考点 WORLD (.558405, −.220724, 1.516918) m，Camera 光心 (.558405, −.517506, 1.473098)，Scanner 目标原点 (.558405, −.774824, 1.186943)。中心量程 .300000 m，冻结九射线均命中许可面板且在量程内。该量程描述目标终姿光心到参考面的距离，实体在运动中需另行检查。r0 的 Station 为 (.9333421, −1.8439463, .053, 2.2689280 rad)，冻结 endpoint seed 为 (−.260740, 1.491855, 1.141886, −.167702, −2.761864, −1.374623)，departure 为 (−.055516, .314228, .246039, −.035480, −.587557, −.292468)。原准备有初始停车同伴下的 detour、到站 endpoint IK/FK、运输 waypoint 的几何筛查和两套定位起点（零、departure）各 **7 个线性关节比例 0, 1/6,…,1** 的离散检查。[原始池和各边](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v1/pool.json) · [准备生产者](../../../../../../../../scripts/environments/prepare_cr12_surface_pool.py)

r0 首次请求 local 12/global 88，post 2806 已取得扫描并观察 OFF，2810 的 Authority Complete 属 K1/D12 234。同一边界新任务开始离站，此时实测 q=(−.267947, 1.408118, 1.223480, −.292971, −2.820086, −1.484550)。post 3565 进入运输时姿态已接近 departure，第二条路线实际为 210 包，末包 3774 返回，3775 到站并开始 ARM。到站 q=(−.052705, .314507, .246184, −.035438, −.587527, −.292337)，相对原 departure 最大差 .002811 rad。实际起点与首次任务扫描终姿之间有独立的离站和运输过程。[原请求与收据](../../../../../../../../logs/scan_assignment/s5_c_r5_m3n50_u8/review.json) · [实际接续与绑定](../../../../../../../../logs/scan_assignment/20261201_s5_c_r6/geometry.json)

基于真实 takeover base、q0、原 seed 和冻结目标，生产 ActualStartReference 重建出相同 q1、509 个 arc intervals、120 bridge、1080 positioning allowance，ref_steps=629，总计1709。FK 终点位置/角误差为 2.08×10⁻⁸ m / 7.92×10⁻⁸ rad。CPU URDF 规划上下界相对 Native 封存上下界最大差 4.77×10⁻⁷ rad，其余 segment record 字段完全一致。标准 servo 在 arc 内按五次平滑比例和导数取关节位置/速度，过 arc 后关节参考停在 q1。289 号指令两个 float32 目标均与原 getter 一致。4064 距 ARM 起始 289 个已完成间隔（2.40833 s），下一候选 290/509、关节插值比例 **.629084725**，落在原离线 **1/2 至 2/3** 之间。[参考生成](../../../../../../../../scripts/environments/_cr12_reselected_control.py) · [实际关节参考](../../../../../../../../scripts/environments/_cr12_standard_joint_servo.py)

| 离线对照与适用范围 | 结果 |
|---|---|
| 3775–4064 共 290 拍实测 q 和当拍实测 AGV，以 FK 重算 Scanner screen | 全部分离。最小 screen 下界 +.038418 mm 于 4055；各拍下界不等于精确最近距离 |
| takeover base 固定，遍历 0…509 全部离散 float32 位置参考 | 290–294 均未建立分离，其余通过。离散最小裸 L∞ 距离为 **2.308481 mm**，在 292 号、face 16796。290 起均为离线后缀，未在 R5 执行 |
| 冻结 Station + 原 departure + 原 seed | 原七点均过（最小 screen +7.478373 mm）；在 .629084725 同比例处 L∞ 仅 **3.208257 mm**，.633333333 处仅 **2.218261 mm** |
| 冻结 Station + 零姿起点 + 原 seed | 原七点均过（最小 screen +.502706 mm）；.716666667 位于 2/3 与 5/6 之间，L∞ **2.495927 mm** |
| r0 名义终姿 | 冻结 Station 的 Scanner screen +74.860330 mm，实际 takeover base 的终姿 +74.860243 mm；实测扫描终姿、RGB-D 及收据未产生 |
| global 12 的 r1/r2 原许可方案 | 两者使用另一相同 Station (1.4195424, −1.6932153, .053, 2.4434610) 及另一组 IK/departure，各自初始 detour 长 6.862 / 8.154 m。以各自 namespace 对零姿与 departure 各复核 61 个线性比例，Scanner 全过，最小 screen 分别 +2.162341 / +2.538406 mm。有接手依据，实际接续、动态同伴及扫描交付仍待 Native 验证 |

三种路径均指向中段局部接近。原方案在自己的名义起点上已复现违反 margin，实际偏差影响距离，但无需以跟踪失常解释首错。这里采样的是离散参考或反馈点；两拍之间的扫掠空间仍未作连续证明。

![原七点采样位置与第 290 个候选附近的定位参考](../../../../../../../../logs/scan_assignment/20261201_s5_c_r6/positioning.png)

## D. 根因、改动和 CPU 验证

| 根因类别 | 判断 |
|---|---|
| A 几何正确性缺陷 | 坐标、形状身份、关节参考、面索引与真实异常一致。没有支持改变生产算法的反例 |
| B 有效保守拒绝 | 原守卫语义成立；独立见证进一步确定当前 margin 无分离轴 |
| **C 离线准备不足** | **主要根因，强证据**。原两个名义起点都存在被七点网格遗漏的违规区段 |
| D 状态相关执行失败 | 真实接续和跟踪改变局部余量，未发现其为必要触发条件 |
| **E 不安全几何** | **针对未提交候选的原 margin 合同，已证实**。当前实测反馈通过原离散检查 |
| F 证据不足的部分 | Native 实际接触/力、继续运动后的真实轨迹、安全取消能力及其他机器人的 Native 成功率仍未知 |

本轮改动为诊断脚本、紧凑结果、图、待审 resume 配置、主报告及导航。**生产代码修正 0 项**。原反例在真实生产函数上复现，分析明确指向需要重新准备定位主方案。放宽 margin、替换精查器或调整 Drive 均无依据。其他已闭环工作沿用历史结果。复算使用既有解释器，无 App、Physics、optimizer.step 或新训练 checkpoint。[几何 CPU 入口](../../../../../../../../logs/scan_assignment/20261201_s5_c_r6/repro/geometry.py) · [优化状态 CPU 入口](../../../../../../../../logs/scan_assignment/20261201_s5_c_r6/repro/resume.py)

## E. 生命周期与局部失败

R5 建立了“当前实际已通过、下一命令未提交、当前参考无法安全继续”的离散边界。此时机械臂仍运动，|dq| 最高 .930385 rad/s，上一笔有效 Force Drive 的速度目标最高 .926150 rad/s。没有本拍安全制动、零速保持或撤离的 Native 回执。仅丢弃新命令会留下旧位置/速度目标，无法据此宣布机器人已安全停住。两名同伴当时也各自有活动请求。

S3 的生产入口只接受显式 `execution_recovery=arm_deadline_v1`、ARM 段末拍、指定 monitor 的 arrival_window_exhausted TIMEOUT、已反馈的 native 双目标。它进入 CANCEL_HOLD，通过连续保持和同代 Camera 的 pre-ON 无数据/确证 OFF，再按 D12 fence、pending 清空、真实收据、Authority Release、旧请求退役处理。历史受控 pair-specific 输入限制有额外终结性证据，产生一次 episode-local failed-pair，另一机器人以新 token 接手并完成。R5 正常训练 `execution_recovery=None`，本次错误来自 dispatch 前置几何，不满足这条入口。[S3 实证及取消安全条件](../../202611/20261130/LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md) · [实际取消入口](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py)

**下一阶段应先处理可复现的主方案缺陷。** 局部失败恢复可作为独立后续范围。若沿此路径，最小范围是在候选拒绝且零部分写入时保留 ownership，使用既有 actual/projected/mixed 与真实双目标反馈证明可在当前状态安全进入保持，再复用同代 pre-ON/OFF、收据、退役和完整 D12 Release。若实际状态不安全、保持路径验证失败或接触情况使安全处置无法确证，按原安全停止处理。当前没有已验证的制动/撤离路径，也没有终结性 failed-pair 收据。普通 Release 应允许原机器人再次合法 Claim；须同步解决 session.used_task_ids 和 Camera._request_bindings 对历史 task_id 的拒绝，按已退役 token/generation 区分新旧请求、拒绝陈旧回调/收据，并验证同机重领与异机接手的真实行为。只有 RGB-D → OFF → Authority Complete 进入原完成奖励。单次中止、保持和 Release 不记扫描成功。[S5-B 对普通 Release 的审计](../../202611/20261130/LIFECYCLE_MRTA_S5_B_M3_N50_MEASUREMENT_CONSISTENT_TASK_DOMAIN_AND_NATIVE_TRAINING_INTEGRATION_REPORT.md) · [Camera 绑定消费者](../../../../../../../../scripts/environments/_cr12_camera_capture.py)

## F. U1 完整性与合法续训

**只读加载成功。** 独立核验 manifest SHA-256 `e07f0184966fb37264e9a6ecd17e62dc4eb55244eae4671aecb1a43415bdd1d8` 及每个工件字节哈希。唯一发布代是 checkpoint_1/generation_00000000。按生产配置重建 capacity 模型、真实 Adam 与 ValueNorm 后，调用 `BoundedOptimizationState.load`，将 10 套 Actor、Critic、全部优化器 state_dict 与各自磁盘文件逐张量对比，恢复 ValueNorm 和 torch CPU RNG 也逐值一致。没有执行 update。[原 manifest](../../../../../../../../logs/scan_assignment/s5_c_r5_m3n50_u8/attempt_01/checkpoints/checkpoint_1/generation_00000000/checkpoint_manifest.json) · [26 项明细、恢复摘要及 digest](../../../../../../../../logs/scan_assignment/20261201_s5_c_r6/resume.json)

| 工件 | 数量 | CPU 核查 |
|---|---:|---|
| Actor 权重 / Adam | 10 + 10 | 10 个独立 slot，0–2 的 Adam step=1，3–9 无已消费参数状态；实际 Actor 样本 2/2/3 |
| Critic 权重 / Adam | 1 + 1 | 12 个参数 state 的 step 均为 1；256 个真实槽 |
| ValueNorm | 1 | running_mean 1.46199573e−5，running_mean_sq 2.42015758e−5，debiasing_term 9.99999975e−6 |
| progression / semantic_config / continuation | 1 + 1 + 1 | completed=1，next=2，LR position=2/24，下一 Actor 顺序种子 20261131；保存的 torch CPU RNG 字节 SHA 为 `7aec2f64c831e1a6787de8a211f0377237cdf958178ef6f621837648c79ce48b` |

正式 load 对 canonical semantic_config 精确比较，校验容量 10/300、policy schema（Actor 19751、Critic 19741、动作 301）、观察/动作映射、slot 顺序、模型与训练参数、K=256、GAE、reward 版本、Actor 顺序、Adam 绑定、LR 总 schedule 24、声明的 CPU RNG、持续状态及上次 S10。U1 的保存 LR 为 .0004791666667，下一次 begin_rollout 按原公式取 .0004583333333。last_transaction 保留 U1 的 repo HEAD 和 reviewed source hashes，final_source/actual_instances 保留旧实例与映射。**物理源码、场景版本及相同 draw 不属于优化状态 loader 的语义相等键。** 本次另行核对 R5 pilot 的 49 个直接输入、5 个资产、U1 事务 13 个源文件哈希，并以 R5 pilot 与当前 draw 0 的 contract/config 对照。全部相符。新启动按自身冻结输入、pool/preparation 版本、taskset、Carrier 和场景合同校验。这些范围有据可核，不能推演为任意未列文件都相同。[语义与 restart 合同](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_checkpoint.py) · [配置和实例检查](../../../../../../../../scripts/environments/_cr12_bounded_training_config.py)

当前执行环境与优化状态之间未发现独立兼容阻断。若之后改主方案而使 pool、资产或物理执行版本变化，应明确登记旧/新 pool、输入、源码/HEAD、父 U1 和差异原因，并按审阅后的新环境配置冻结新运行；即使语义相同且 state.load 可载入，这也属于**保留优化状态的执行环境版本变更**。旧 pool SHA、首次 taskset 或冻结输入与实际不同会在对应配置检查拒绝；学习 schema/参数/K/schedule 不同会在严格 load 拒绝。原 manifest 和原审阅身份保持历史值。下列配置仅对应本次核对的现有输入。

U1 metadata 的 completed_episodes=0、interrupted_episodes=0、episode_active=[true]。host 根据三项求和得 **first_draw=1**，后续按本次已建 Stage 数递增。CPU 实际 materialize 得新 local 映射首六个 global ID 为 86,110,74,35,61,112，taskset SHA `61cfda2538eb173b420827574e81302a810118d4b69d0cc5f980968367f68345`。旧 namespace、Camera、Carrier/arm 索引、请求、ownership、failed-pair、完成状态均不载入。新 Stage 初始化包在 torch.random.fork_rng；第一次 begin_rollout 要求新的未步进 transition generation −1，登记旧活动 Episode interrupted，restart 生成奖励 0、无 terminal。新历史从本代 OPEN、恢复后的行为模型和原 RNG 收集完整 K256，U2 发布后累计消费 512 槽。上线时应联查 resume_load、restart_events、首 K 行为 digest、Actor/Adam/ValueNorm 及 LR 连续值。[Native host 的 draw 生产者](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py) · [正式加载、循环与保存](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py)

R5 共 338 个完整 D12、8 个 Actor 样本、6 次 Claim、3 次 Complete。K1 的 256 槽、7 个 Actor 和两次完成（净 +1.8976）已消费。K2 的 82 槽、1 个 Actor、1 次 Claim、1 次完成（净 +.9672）只留档。新 K 不拼接旧 K2、不从物理第 83 槽接续。CLI 读取配置中的 updates，检查 `completed_update_index + updates <= schedule` 后执行 `range(config.updates)`，所以这里填 **7 次新增更新**，全局 U2…U8，新增 1792 个 D12 / 179.2 s 业务时间，最终累计优化消费 2048 槽。保持 seed、池、profile、总 schedule=24，checkpoint_interval=1，新输出按全局编号写入新 attempt 的 checkpoints，并记录 resume_origin 父代。

待后续授权且执行方案审阅通过时，以下为当前已解析、**本轮未启动**的正式命令。从仓库根运行，新 attempt 须独立于 R5。若审阅决定换主方案，应先更新和记录相应的环境版本，再给出该版本的运行配置。[现有环境的 resume 配置](../../../../../../../../logs/scan_assignment/20261201_s5_c_r6/resume_u2_u8.json)

```powershell
& C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 -u scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s5_c_u1_resume_m3n50_u8/attempt_01 --config logs/scan_assignment/20261201_s5_c_r6/resume_u2_u8.json
```

## G. 审阅建议与复算入口

**建议 B + D。** 先用本次第 290–294 项和原两条名义路径的实际违规见证，修订 global 12 受影响的离线主执行方案，再核查新方案的执行参考、终姿测量、departure、局部和同伴几何及池身份。保留原任务与动态分配选择。C 可在确有运行中局部失败处置需求时单独评审，重点验证安全保持和普通 Release 的代际身份。现有 U1 可作为后续父代；当前结果不足以签发 Native 续训或局部 Release 验收。

两条 CPU 命令均从仓库根执行，仅在 R6 证据目录更新分析结果。图左为生产筛查 gap；图右在精查发生时显示最终 support。精确距离和交叠见证另存 JSON。复算材料在本地实验目录，仓库按原约定忽略该目录。此处停止，等待 GPT 独立审阅。

```powershell
& C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 logs/scan_assignment/20261201_s5_c_r6/repro/geometry.py
& C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 logs/scan_assignment/20261201_s5_c_r6/repro/resume.py
```
