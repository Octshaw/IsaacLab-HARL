# CR12 完整任务 demo：目标、自然换姿与采集内容对应方案

2026-11-12，Asia/Shanghai。`main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843` 加现有工作树。本轮仅定向读取、候选设计、纯 CPU 数学与文档；**没有 App、physics、Camera、正式 prepare、Git 写操作，也没有修改正式场景、控制器或执行合同**。此前 B 四任务成功、显示修复及 Phase B 关闭结论保持。

## 1. 推荐的实际演示及范围判断

保留两条南北工作带和中间一个共享工位。r0 从南侧出发，可选择南侧 t1 和中间 t0；r1 从北侧出发，可选择北侧 t2/t3 和同一个 t0。各任务面前增加一块固定、有不同图案的扫描靶面。机器人停车后，机械臂按该任务的固定 WORLD Scanner 目标自然倾斜：t1 较直立，t2 小幅前倾，t0 中等前倾，t3 前倾最明显。**归属、顺序仍由 nearest proposal → resolver → effective assignment → Claim 决定**，不是预设的两条表演轨迹。

用户看同一次执行的全景视频：底座到站、上臂和末端向目标换姿、实际采集图插图、authority Complete 字幕、下一次真实 Claim。末尾显示本轮实际完成数及 terminal/关闭结果。图像内容是否对应靶面与正式 Complete 分开评价；不添加关节运动下限或非黑像素完成门槛。

**结论：不能主要靠替换四个目标 JSON 直接运行。** 当前合同专用于小幅场景；候选需要场景身份接入，以及参考曲线、倾斜姿态几何判定、固定运输包络/阶段时长的局部适配。后两类涉及执行合同，必须审阅后另行授权实施；本轮的 CPU 候选算法不是生产实现。不存在“改哈希后即可用”的启动输入。

## 2. 当前成功运行的目标—动作—采集核对

事实来源：[B 运行报告](CR12_GUI_LIGHTING_STOP_AND_NEAREST_OBSERVATION_REPORT.md)；运行目录 `logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e/`（下称 B）；正式配置 `scripts/environments/configs/cr12_shared_task_m2n4_development_v1.json`；本轮 [小型采集核对表](../../../../../../../../logs/scan_assignment/20261112_cr12_integrated_task_demo_design/baseline_capture_audit.json)。只读取四份 PNG/metadata、一次 endpoint result 及小型媒体索引，没有重读 4 GB raw 或重跑独立复核。

|任务|合法 / B 实际机器人|Scanner WORLD 位置 m|停车 `(x,y,z,yaw rad)`|收图时实际位置误差 / 姿态误差|PNG 对应|
|---|---|---|---|---|---|
|t0|r0,r1 / r0|(.586126,-.023656,2.887966)|(.4,0,.053,.8)，两者相同|8.681 µm / .000158°|r0/t0/claim2，[C0](../../../../../../../../logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e/attempt_01/capture/robot_0/task_0/claim_2/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e_attempt_01_e0_r0_t0_claim2_capture/camera_rgba.png)|
|t1|r0 / r0|(.740259,-1.374619,2.887966)|(.6,-1.25,.053,.2)|24.178 µm / .000840°|r0/t1/claim0，[C1](../../../../../../../../logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e/attempt_01/capture/robot_0/task_1/claim_0/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e_attempt_01_e0_r0_t1_claim0_capture/camera_rgba.png)|
|t2|r1 / r1|(.340259,1.125381,2.887966)|(.2,1.25,.053,.2)|24.665 µm / .000861°|r1/t2/claim0，[C2](../../../../../../../../logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e/attempt_01/capture/robot_1/task_2/claim_0/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e_attempt_01_e0_r1_t2_claim0_capture/camera_rgba.png)|
|t3|r1 / r1|(.630659,1.080599,2.887966)|(.55,1.25,.053,-.2)|8.368 µm / .000115°|r1/t3/claim1，[C3](../../../../../../../../logs/scan_assignment/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e/attempt_01/capture/robot_1/task_3/claim_1/20261111_cr12_fixed5s_handoff_gui_f7e5ac4e_attempt_01_e0_r1_t3_claim1_capture/camera_rgba.png)|

当前四个目标的朝向都为 `Rz(站位yaw) · Ry(0.5°) · Rz(135°)`；完整矩阵保留在正式配置及小表中。它们均由同一名义 q=`[0,.5,-.5,0,.5,0]°` 生成，不能把这组生成参数称作实际关节结果。

表中停车点是配置值；本次未逐任务提取实际 AGV 停车反馈。所列误差是收图时 Scanner 反馈相对任务目标的误差，不冒称首次进入 POSE_REACHED 的误差。

真实接收时反馈 q（度，joint1–6）分别是：t0 `[-.0051,.1969,.2260,.0182,.0771,-.0130]`；t1 `[-.0020,.2072,.2004,.0102,.0915,-.0080]`；t2 `[-.0023,.2070,.2009,.0105,.0913,-.0080]`；t3 `[-.0069,.1968,.2264,.0187,.0768,-.0119]`。r0 两次采集间最大单轴反馈差 .02556°，r1 为 .02552°。这直接支持“终点姿态很接近”，**不代表整个途中最大运动只有这个量**；本次没有提取实际起始→采集的全段极值。误差和 q 来自 `metadata.received_context`，不是精确曝光姿态，也不是用控制命令充当反馈。

C0–C3 的精确 PNG/metadata 路径、capture_id、claim_token、goal_sha 和时钟在小表每行中；均位于 B 的 `attempt_01/capture/robot_R/task_T/claim_C/<capture_id>/camera_rgba.png`，未修改原图。B 实际顺序 r0:t1→t0、r1:t2→t3，完成时钟分别 t2≈13.8167、t1≈22.0167、t3≈27.0167、t0≈55.7167 秒（精确值以小表 history 为准）。

### 黑图能够说明什么

- 四张均为 **640×480 RGBA uint8，RGB 最小/最大/均值全 0，非零 RGB 像素 0**；Alpha 各有非零值（t0 最小232，t1最小201，t2最小222，t3最小245，最大均255）。PNG 字节哈希及解码 RGBA 哈希均匹配原 metadata。不是查看器透明背景或重新保存引起的黑色；保存函数 `_cr12_camera_capture.save_rgba_png` 不进行调色/通道重排。
- `_cr12_multi_robot_runtime.py::prepare_camera`（约930行）使用 `create_camera_only`。`_cr12_multi_robot_scene.author_mounted_scene` 只创建地面与两机器人；旧 `create_shared_fixture/_create_fixture` 彩板没有接入当前 M2/N4。没有声明“任务要拍的对象”。地面视觉网格为 WORLD `[-5,5]²,z=0`，不能把无限碰撞平面当成无限可见地面。
- `_cr12_camera_mount.resolve_virtual_mount` 从真实 scanner visual 顶点得到 `T_SC.translation=(.168921722,-.129429245,.192403900)m`，朝向为单位阵。Camera WORLD 风格 **+X 向前、+Z 向上**，作者转换到 USD 的 **−Z 向前、+Y 向上**，不是 Scanner +Z 看向目标。相机位于 scanner 几何局部 +X 极值外 20mm；前向射线不会穿回该 scanner 本体包围盒，不等于全场无遮挡。
- 原相机世界高度约3.080615m，前向 z 分量仅≈.00617，中心线近水平略向上。640×480、水平60°/垂直≈46.83°、近远裁剪 .01–10m、fx/fy≈554.256px；实际安装与原组合矩阵吻合至亚微米量级。无指定被测目标落在中心视野。
- 65×49 名义像素射线与有限地面网格相交检查：t0/t2/t3 为0，t1为28条。这只检查几何射线，不检查遮挡或材质。**t1 边缘仍可能看到地面，因此不能把“缺少对象”认定为全部黑色的唯一原因。** Camera Light 已有旁观视口亮图，并不证明四个 capture render product 已得到正确照明/材质输出。剩余假设包括渲染产品的照明/背景/可见性差异；本次未定位到足以确定唯一渲染原因的实际证据。
- 不修改安装外参“对准一个亮东西”来掩盖问题，不新增发光材质。新靶面仅补上明确拍摄语义。后续同一集成运行的原始图像仍需检查，黑图不自动判采集链失效，Complete 也不自动判采集内容正确。

## 3. 独立候选布局

候选：`scripts/environments/configs/cr12_shared_task_m2n4_integrated_demo_candidate_v1.json`，状态 `CPU_DESIGN_ONLY_NOT_FORMAL_RUNTIME_INPUT`。完整 T_WS、图案、表面变换和五对站位在同一 JSON；下表仅为可读舍入。保留原初态、E1/M2/N4、五对 mask、nearest、场景不依赢家改变目标；停车点保持上表，因此路线不因展示需求增大。

|任务|Scanner WORLD 位置 m|WORLD RPY xyz，度|固定表面中心 WORLD m|预期采集内容|生成目标的名义 q2/q3，度|
|---|---|---|---|---|---|
|t0|(.8182,.2153,2.8457)|(11.46,-11.24,179.71)|(-.4919,.3871,3.2722)|红白斜纹，共享靶面|12 / 4|
|t1|(.8509,-1.3522,2.8820)|(4.96,-4.94,146.24)|(-.1892,-.4820,3.1798)|蓝白竖纹，南侧靶面|3 / 4|
|t2|(.5234,1.1625,2.8738)|(7.11,-7.05,146.02)|(-.5003,2.0360,3.2154)|绿白横纹，北侧第一靶面|6 / 4|
|t3|(1.0967,.9861,2.8025)|(15.94,-15.36,121.38)|(.5814,2.1716,3.3092)|黄白棋格，北侧第二靶面|18 / 4|

这些角度从当前 fixed-lift0 URDF 的 FK 生成目标，不是 runtime 关节指令；其他名义轴为0。实际 IK 可能选择邻近等价解，不能要求逐轴达到此表。重点是 q2 的不同任务解带来上臂和末端整体倾斜，t1/t0 相差约9°、t2/t3约12°，无需六轴都明显动。它们没有新增任何角度下限。站位相同而目标相对 AGV 明显不同，因此不是同姿态平移。

四块表面：各 `.60m × .42m × .008m`，局部 X 为厚度轴、Y/Z 为板面；`T_panel = T_WS · T_SC · TransX(1.2m)` **只在设计时计算，保存固定 WORLD 值**，不是运行时跟随相机。正面法向为 `-T_WS[:,0]`，哑光非发光、不同色块/纹理；是无支架的静态虚拟扫描表面，不宣称机械构件实物建模。建议暂不参与碰撞、不增加刚体/质量；CPU 已检查与所采样的原机器人可见几何的关系，实际视频若发生穿面仍属于 demo 问题，不能称物理无碰撞通过。

名义相机距离板心1.2m，整板落在近远裁剪内；投影约277×194px，约在 `(u=181–459,v=143–337)`，足以辨别图案且保留周边。继续使用原相机安装、FOV、采集身份和 Camera Light，记录显示 helper/照明条件，不宣称这些只影响旁观窗口。真实渲染内容仍未验证。

五个合法配对的板心/四角射线，未与自身及另一机器人初态/合法停靠姿态的源几何外包盒相交，见 [光学与固定包络小检查](../../../../../../../../logs/scan_assignment/20261112_cr12_integrated_task_demo_design/optics_and_bounds_checks.json)。scanner 用安装计算同源的 Scanner 坐标盒；过粗的 link6 坐标盒会把相机所在的空隙也包进去，不能据此判相机埋在实心物体里。该检查不覆盖全像素、对方移动中所有遮挡或实际光照。

![候选布局与四任务名义骨架](../../../../../../../../logs/scan_assignment/20261112_cr12_integrated_task_demo_design/candidate_layout.png)

左图是**同两台机器人的四个任务姿态示意，不是四台机器人同时执行**，也不是原生画面。方块为停车点，叉/箭头为 Scanner 目标，矩形为被测表面。推荐一次性全景机位覆盖 x≈[-1,1.5]、y≈[-1.8,2.6]、z≈[0,3.6]，初始 eye≈(5.5,-6.5,5)、look-at≈(.25,.2,1.75)；只属显示候选，允许用户自由改变，不每帧锁位。

## 4. 离线结果与最小执行适配

脚本复用原 `KinematicModel`、Scanner 变换、真实源网格包围盒、原 DLS λ=.01 / 增益2 / DT=1/120 / float32命令量化。数学跟踪假设是“反馈立即等于上一命令”，**不是动力学模型或真实执行反馈**。枚举 r0 的4个、r1的15个不重复任务前缀，共19个，覆盖 t0 两种归属及前任务解继续运输、再定位；两机同时认领 t0 的非法组合不列入。

原 Cartesian 参考即使放慢到16秒，仍出现中途腕部补偿、原始 DLS 更新最大 .07290rad（现有界 .035rad），并触发世界 AABB 重叠。只看每个目标独立可达会漏掉这一问题。候选改用：**从请求开始真实 q / 停车实测 base 求固定 WORLD 目标的 IK → 从该真实起点到该解的 quintic 关节弧 → FK 得到 Scanner 参考 → 原 DLS/CommandIntegrator 跟踪**。不下发预存名义 q，不绕过反馈控制，不插入回零、摆臂、瞬移或逐 tick 重锚。CPU 使用 SciPy 最小二乘求端点解、正负微扰种子比较邻近分支；它是候选目标编译算法，不冒称现有生产 IK 已提供同一能力。

最终 CPU 数值与几何结果见 [nominal_checks.json](../../../../../../../../logs/scan_assignment/20261112_cr12_integrated_task_demo_design/nominal_checks.json) / [小摘要](../../../../../../../../logs/scan_assignment/20261112_cr12_integrated_task_demo_design/compact_summary.json)：

|检查|结果与证据范围|
|---|---|
|19个接续前缀，20秒参考＋26秒观察|最大终点误差4.511µm / .000291°；各末段至少721个理想稳定样本；参考偏差最长连续超限计数0。不是完整 PoseMonitor 原生调用，也不含实际跟踪误差。|
|原控制数值界|最大原始DLS .014957rad＜.035；命令步 .0002493rad＜.00125；理想命令速度 .029914rad/s＜.15；最大参考位置误差23.007mm＜30mm。|
|全段名义关节范围|各轴最大绝对角≈[.0094,17.9999,4.1142,.4696,.4896,.4680]°；仅q2超出原±5°。其他轴仍在原范围；没有要求最终解等于生成种子。|
|自几何|原 WORLD AABB 报 link4/link6、link4/scanner 重叠；同一源 body box 的 OBB 分离轴间隔最小12.822mm，已含两侧原WORLD .002m padding，所采样非相邻对均可分离。这证明本次这些 AABB 报告不能直接当真实接触，不证明连续动力学无碰撞。|
|两机器人 / 靶面|不同合法归属下任意异步采样姿态组合的全机器人 WORLD 包围盒最小分离轴间隔37.977mm（未加padding，扣双方共4mm仍为正）；包括运输、定位及终点占位，不把完成机器人移走。机器人可见几何包围盒与四表面采样相交0；未进行连续扫掠/真实渲染验证。|
|运输旧盒|最小内部余量−.489247m，确实不适用这组前倾姿态；不能把它写成碰撞或本体不可达。|
|候选固定运输盒|upper-x=1.05m，其他边界不变；保存的全部名义 q 样本在保留20mm移动件内余量后，最小剩余33.753mm（r1前缀2→3的scanner）。这是离散几何余量，不是实际偏差容限保证。|
|13条路线|[正式 CPU 编译结果](../../../../../../../../logs/scan_assignment/20261112_cr12_integrated_task_demo_design/route_checks.json)全数 COMPILED，首次903–3628个target，接续946–3412个，均在原3630/3413上限内。只证明**未变的停车路线**，没有伪装加载候选目标。|

几何取样：每条运输41个 quintic 位置；定位每40个120Hz数学步取一次，加首样本。源碰撞/可见网格来自已接受 URDF 及直接 OBJ；载体原2cm方块保持。没有把离散分离推广成连续碰撞保证。首版较大腕部目标被舍弃，简短失败依据保留；没有修改现有守卫来让 CPU 表显示通过。

|必要适配|具体依据与最小处理|保留的机制 / 边界|
|---|---|---|
|独立场景身份与输入贯通|`_cr12_shared_task_scenario.SharedTaskScenario` 固定文件 hash、scenario_id、goal hash；`scenario_from_identity` 固定重载旧场景。为审阅后的候选显式选择配置和身份，贯通 observe/preparation/supervisor/runtime/复核消费者；添加静态靶面作者。|旧 JSON/运行/默认入口不覆盖；不得仅替换旧 hash；5对/任务真值/Claim/authority 不变。|
|目标驱动参考曲线|`_cr12_pose_continuation.FrozenPoseSegment` 固定4秒 Cartesian；`_cr12_multi_robot_control.MultiRobotArmSession` 初次与 retarget 都用它。新增受任务目标约束的 FK 参考选择，以上一次真实姿态开始。|DLS、命令积分、原生双目标写入、真实反馈和成功精度不改。此项属于局部核心参考生成适配，待审阅。|
|初始锚点与阶段预算|`CommandIntegrator._trust` 是全程同一 initial_q±5°；session clone 和 mounted adapter 保持同一 anchor。候选主要需 q2 扩展；建议仅新 demo 配置 q2±25°、其余±5°，含名义余量，非本体能力上限。必须在fresh初始化前选定同一profile，clone/handoff及`_cr12_task_station_planar_handoff`原FORMAL trust读回检查一致消费，不能在移交时偷换anchor/trust。参考建议20秒、定位观察26秒；旧960命令/8秒、1801/1812请求预算及 monitor/profile/复核计数需一致派生。|锚点不移动，不以增大每 tick 更新/速度/扭矩或物理步长解决；.035rad原始DLS、.00125rad命令步、.15rad/s命令、.25rad/s实际速度及2mm/.25°/稳定窗口保持。新范围/时长仅候选，未生效。|
|倾斜姿态的几何判定|`_cr12_runtime_support._check_geometry` 把非相邻连杆的 WORLD AABB 重叠直接拒绝，旋转使宽包围盒产生假阳性。建议保留其广相，再以同一源 body box 的 OBB 分离轴检验消除可证明分离的重叠，保留原每碰撞体 .002m WORLD padding。|不是对 link4/link6/scanner 添特殊豁免，也不关碰撞。未分离的保守盒继续原处置，原接触/地面/两机检查不取消；需审阅此核心几何改动。|
|运输空间范围|`_cr12_mounted_transfer_scene.validate_current_geometry`：定位/保持时旧盒仅诊断，TRANSPORT_JOINT_HOLD 时越界阻止。旧 AGV 轮廓盒 x≤.527m，不适合本次前倾继续运输；候选固定盒 upper-x=1.05m，其余旧边界和20mm移动件余量保持。|必须按候选整个接续域预先固定，不逐 tick 扩盒；仍保留每次运输的真实 q_hold、站位/载体/碰撞检查。其必要性来自实际名义前倾几何，不是放宽机器人真实碰撞条件。|

这不是通用路径规划平台。若参考/OBB/合同贯通实施中超出上述范围，尤其需要改资产、接触滤波、驱动或控制数学，应把具体超出部分交回讨论。替代选择是维持旧小幅场景，但它不满足此次可辨动作目标；不采用强制回零来迁就旧包络。候选不需要恢复 H2、接 H3 或重新资格验收。

身份/预算的直接消费者还包括 `_cr12_shared_speed_margin_profile`、`_cr12_multi_robot_numeric_review` 和 `_cr12_shared_speed_margin_supervision`。它们必须与新输入和阶段参数一致，不能只在 runtime 改常量、再把旧检查的 PASS 换成新源码 hash。主体 lifecycle、resolver、Camera 采集/退役、关闭和媒体循环可复用；前述局部核心适配是本方案真正需要用户/GPT判断的增量。

## 5. 目标、动作、图像、视频最小对应

1. **标记**：从同一 JSON 投影停车方框、Scanner 三轴箭头/t0–t3、靶面边界。优先旁观叠加/视频后处理，不向扫描视野放任务文字/轨迹 mesh。新增靶面本身是明确记录的场景条件。
2. **状态**：复用 runtime slot.phase、binding task 和 bridge/authority 事件。字幕区分 ROUTE、ARM_POSITIONING、HOLD_CAPTURE、Complete/receipt、下次 Claim；Complete 来自正式事件，不能按计划时间或画面“停住”推断。现有 `ViewportMedia.context` 已有两机 task/phase/counts/physics clock，可复用；无需第二套状态机。
3. **图像**：保留原 PNG/metadata，以 run/robot/task/claim_token/capture_id/world_goal_sha 对应表面和实际收图反馈；后处理在采集之后显示原图小窗及图案预期，不替换黑图、不合成采集结果。不保证每次采集有可见闪光。
4. **时钟**：原 `viewport_sampled.mp4` 是墙钟抽样后固定10fps，保留作源证据。展示副本使用 `frames.jsonl` 的 `request.clock.completed_time_s` 作为近似仿真时刻，按相邻差值生成 VFR 时间轴（可用已有 FFmpeg 和压缩帧 concat，避免大量无压缩图）；目标近似1×仿真速度，片头和水印写明时间基准/倍率。重复时刻仅选一个真实帧并记录原 encoded_index，缺帧按原时差显示“观察间隙”，不插值造动作。
5. **异步限制**：request clock 不是 drawable 精确曝光时间；保留 request/callback 墙钟与原 frame identity，说明延迟。仿真时钟不推进的墙钟等待在副本中可能被折叠，应显示墙钟跳变/等待注记并保留原源片，不能掩盖停滞/失败。Camera metadata 的 `source_frame/30`（如t0=222.633s）不是55.45s物理时钟；事件关联用正式 source_clock/rendering_time，并明确接收时语义。
6. **结尾**：单独显示真实 Complete 数、终态 ACK、异常与资源关闭状态。最后一帧若早于 ACK，只能显示带事件时刻的结果页，不能称“拍到了 ACK”。必要的末端裁切和扫描插图都来自这一次运行。

## 6. 后续建议与收口（本轮不授权运行）

建议先审阅上述**参考生成、OBB 和范围/时长的局部核心适配**，再实施同一候选的一次集成 nearest 观察；不默认拆成多轮模块 GUI。针对性 CPU 检查围绕新身份贯通、19个接续前缀、原守卫的数值保持及图像/事件/媒体时间映射，不重跑旧资格全集。

建议预算 **1 次独立 App**，原固定观察入口扩展显式候选选择后使用新目录/私有配置/当前真实绑定；不预定第二次，不因黑图/未4/4自动重试。首次正式采集就同时回答“固定靶面在当前 render product 是否可见”的具体缺口，不另设短 Camera App 为硬前置。若审阅者选择短检查，它也应在同一集成场景、相同相机/表面条件下，替代该次预算或另行授权，而不是一组模块演示。

原定位960步→候选3120步，每任务增加2160步。最长允许机器人可有3任务，原团队14100业务步的保守初算为 `14100+3×2160=20580`，约171.5秒仿真时域；来源、joint/idle、getter、监督复核的派生额度需随同一执行合同一致计算，不能只改一个timeout。现有 route/capture/OFF 时长及速度不变。**这是新 demo 时长建议，不是已修改的 watchdog 或永久机器人失败条件**；若保留117.5秒原时域，最坏接续预算不足，不能声称所有合法顺序均有完整预算。

B 55.7秒物理过程约55分钟墙钟、归约约9.3分钟，仅作本机估算基线：候选较可能约1.5–3小时动作墙钟，另留约10–30分钟结果归约/编码；不是性能保证、不作为新停止阈值。既有 constructor/关闭/资源机制保留；若预算推导要求改变其他硬约束，应另列依据审阅，不默认扩大。

取得一次实际执行的视频、四任务实际结果和实际采集内容对应表即可按事实收口；没有完整结果就报告已取得前缀与直接问题。正式任务完成、肉眼可辨性、图案可见、时钟近似回放、资源关闭分别评价，允许其中部分未完成，不以“无异常总PASS”代替。

## 辅助证据与本轮文件

|文件|用途 / 边界|
|---|---|
|`scripts/environments/configs/cr12_shared_task_m2n4_integrated_demo_candidate_v1.json`|独立设计候选，不可直接传给当前正式场景解析器|
|`logs/scan_assignment/20261112_cr12_integrated_task_demo_design/repro/design_check.py`|纯 CPU 像素核对、FK/IK/DLS、接续/几何、候选示意；有 NoNative 导入屏障|
|同目录 `repro/route_check.py`|原配置的13条未变停车路线使用正式 CPU 编译器；无当前候选运行资格含义|
|同目录 `repro/optics_and_bounds_check.py`|同一候选和已保存q样本的板面投影、五射线、固定运输盒复核；无渲染|
|`baseline_capture_audit.json`|四张图的精确原路径/身份/反馈/哈希/像素/地面视野小表|
|`nominal_checks.json` / `nominal_joint_samples.npz`|最终19前缀的理想跟踪/采样几何，非原生证明|
|`cartesian_reference_checks.json` / `rejected_first_layout_summary.json`|保留候选修订依据，避免把旧参考的拒绝藏掉；没有原生失败|
|`candidate_layout.png`|从同一候选矩阵生成的名义预览，不是采集图|

实际执行 CPU 命令使用 `D:\miniconda3\Scripts\conda.exe run -p C:\isaacenvs\isaac45_harl python ...`；解释器已确认为该环境。仅新候选/本次证据/本报告及必要导航发生写入，已有未提交业务源码、旧报告和历史结果全部保留。下一步停在用户/GPT审阅，不自动实施或启动。
