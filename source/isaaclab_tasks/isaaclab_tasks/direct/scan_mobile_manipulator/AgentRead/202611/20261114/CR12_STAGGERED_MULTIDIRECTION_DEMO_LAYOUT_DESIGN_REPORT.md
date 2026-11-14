# CR12 四任务高度错落、多方向布局：候选与离线审查

日期：2026-11-14。状态：**CPU_DESIGN_ONLY_NOT_FORMAL_RUNTIME_INPUT，未启用**。

## 1. 推荐结论与阅读入口

推荐一套保留原初态、停车点、五个合法配对和控制参数的候选：蓝白 t1 降低，红白 t0 中位共享，绿白 t2 较高，黄白 t3 低位侧向。最明显的改进是 r1 的 t2→t3：Camera 高度差 19.46 cm、前向夹角 32.67°，同底座基准的肘部位移从当前名义布局 15.89 cm 增至候选 CPU 端点的 32.23 cm。r0 肘部变化仍约 11.93 cm，不宣称两机各部位都大幅改善。

先看 [A 整体三维](../../../../../../../../logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_design/A_overall_3d_layout.png)、[B 俯视](../../../../../../../../logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_design/B_top_view.png)、[C 高度对照](../../../../../../../../logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_design/C_height_comparison.png)、[D 机械臂姿态对照](../../../../../../../../logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_design/D_arm_pose_comparison.png)。均为真实模型 FK 链段和候选几何的离线绘图，底座立柱仅示意；不是 Isaac 截图，不指定实际归属、任务顺序或同时姿态。

本报告用 `D/` 表示仓库根下 `logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_design/`。完整精度候选为 [候选 JSON](../../../../../../../../logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_design/cr12_m2n4_staggered_multidirection_candidate_v1.json)。这些 logs 产物目前为本机材料，不能假定新 checkout 自动包含。

实际分支/HEAD 为 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`；已有大量未提交工作保留，暂存区为空。本轮仅新增独立候选、CPU 脚本/结果/图和本报告导航；未改生产源码、正式配置、资产、控制/约束或 Camera 参数，未 prepare、创建 attempt、运行 App/physics/Camera 或执行 Git 写操作。

依据是当前 `central-camera-check` 配置与中央安装、RTX ×100 表示。前序 [光学兼容正式接入](../20261113/CR12_DEMO_CAMERA_OPTICS_COMPATIBILITY_FIX_REPORT.md) 取得一个正式 t2 原图；[旧完整四任务](../20261113/CR12_DEMO_ROOT_TWIST_FD_DIAGNOSTIC_V2_IMPLEMENTATION_AND_RUNTIME_REPORT.md) 使用当时安装，两者证据不混用。本轮不重新验收旧成果或处理独立关闭问题。

## 2. Camera → Scanner → 固定靶板

使用 `_cr12_integrated_demo_profile.CameraCheckContract().load_scenario()`、`_cr12_camera_mount.resolve_scenario_mount()` 读取当前完整精度安装 `central_camera_obj_nominal_v1` 和 `rtx_optics_scale100_v1`。当前 T_SC：

```text
[ 0  1  0   0             ]
[-1  0  0  -0.29635580444 ]
[ 0  0  1   0.2455        ]
[ 0  0  0   1             ]
```

列向量约定 `p_W=T_WC*p_C`；Camera +X 前、+Y 左、+Z 上。先用实际 FK 探查原站位下的可达光学位姿，选定并保存 `T_WC_goal`，再显式计算 `T_WS_goal=T_WC_goal*inverse(T_SC)`；板 `T_WP=T_WC_goal*TransX(1.2)`。设计探查关节值只解释可达区域来源，不作为运行命令或 IK 种子；正式 CPU IK 从各次输入姿态独立求解。未在任务矩阵重复乘 USD 相机轴转换。

下表仅为阅读舍入，实施应读取 JSON 完整矩阵。单位 m；方位从 WORLD +X 向 +Y，仰角向上为正。合法关系仍为 r0:{t0,t1}、r1:{t0,t2,t3}。

|任务/图案|Camera WORLD xyz|Scanner WORLD xyz|Camera 方位/仰角|
|---|---|---|---|
|t0 红白斜纹，共享|(0.8136, 0.4368, 3.0675)|(0.7418, 0.1146, 2.8696)|82.76° / −8.36°|
|t1 蓝白竖纹，r0|(1.4295, −1.0609, 2.9649)|(1.1798, −1.3099, 2.8108)|55.43° / −14.68°|
|t2 绿白横纹，r1|(0.3754, 1.3527, 3.1395)|(0.2420, 1.0984, 2.8833)|60.50° / +2.12°|
|t3 黄白棋格，r1|(1.4254, 1.0914, 2.9449)|(1.0946, 0.9603, 2.7983)|32.81° / −15.70°|

|任务|前向单位向量 F_W|固定板心 WORLD xyz|合法底座站位 (x,y,z,yaw rad)|
|---|---|---|---|
|t0|(0.12466,0.98150,−0.14531)|(0.9632,1.6146,2.8931)|r0/r1 均 (0.4,0,0.053,0.8)|
|t1|(0.54894,0.79652,−0.25340)|(2.0882,−0.1050,2.6608)|r0 (0.6,−1.25,0.053,0.2)|
|t2|(0.49211,0.86975,0.03701)|(0.9659,2.3964,3.1839)|r1 (0.2,1.25,0.053,0.2)|
|t3|(0.80915,0.52159,−0.27060)|(2.3964,1.7174,2.6202)|r1 (0.55,1.25,0.053,−0.2)|

初始站位仍 r0=(−0.1,−1.25,0.053,0)、r1=(−0.1,1.25,0.053,0)。t0 只有一个固定 WORLD 目标，两机器人可分别达到，不依赢家改变目标。JSON 的 `task_sequence=null`；表中代表性接续不是调度预置。

四板保持 0.6×0.42×0.008 m、原图案/材质描述、非发光、非碰撞、固定属性。前面为局部 X=−0.004，朝外法向 `−F_W`，图案横向/上向跟随板的 Y/Z。板心距 1.2 m，前表面距 1.196 m；板姿态在场景创建前固定，不随实际 Camera 移动。板心高低跨度比 Camera 大，原因是各光轴俯仰不同，不把两种高度混为一谈。

## 3. 与当前中央布局相比，改善与取舍

对照基线是当前 `cr12_shared_task_m2n4_central_camera_check_v1.json` 加当前 T_SC，不是旧虚拟 Camera。机械臂基线使用其名义 FK，候选使用连续 CPU 端点；都不是本轮实测反馈。

|量|当前布局|候选|解释|
|---|---:|---:|---|
|四 Camera 总高度跨度|14.85 cm|19.46 cm|增加 4.61 cm，非所有相邻任务都差 15–25 cm|
|四 Scanner 总高度跨度|7.95 cm|8.51 cm|仅小幅增加；光学偏置/姿态变化使 C 与 S 高度差不同|
|t2→t3 Camera 高度差|12.75 cm|19.46 cm|主要高低换姿|
|t1/t2 前向夹角|2.12°|17.53°|方位差 5.07°，同时有约 16.80°俯仰差|
|t2/t3 前向夹角|22.36°|32.67°|方位差 27.69°，俯仰差 17.82°|
|t0/t1；t0/t2 前向夹角|35.48°；34.85°|27.50°；24.55°|共享目标仍有区别，未追求所有角度最大化|

t1 Camera 相对当前降低 13.53 cm，t0 升高 4.36 cm，t2 升高 6.03 cm，t3 降低 0.68 cm。t1 与 t3 都属低位，相差仅约 2.0 cm；方案是低/中/高分组，不是四级等距阶梯。所有方向仍朝 WORLD 正 X/Y 象限；最大两方向夹角反而从 54.77°降至49.30°。接受这一取舍是为了保留停车点、已有控制范围及遮挡改善，不将用户建议角度变成门槛。

同一个 AGV 坐标基准下比较，去掉停车平移/yaw，避免把底座移动算成机械臂变化。上臂中点定义为 link_2/link_3 原点中点，肘为 link_3，腕为 link_5，末端为 link_6；不是轮廓最大点或光心。

|接续|上臂中点位移，旧→新|肘位移，旧→新|腕位移，旧→新|末端位移，旧→新|
|---|---|---|---|---|
|r0 t1→t0|5.96→5.97 cm|11.93→11.93 cm|20.39→22.19 cm|22.32→24.33 cm|
|r1 t2→t3|7.94→16.11 cm|15.89→32.23 cm|27.16→53.26 cm|29.73→58.69 cm|

r0 主要把任务高低关系反转，q2 从约17°到8°，不是增加大幅摆臂。r1 连续解 q2 从约−2.68°到21.82°，q1 约4°到−3°；上臂和肘的变化明确增加，并非仅最后两轴转动。图D展示实际链段关系，但肉眼可读性、双机全景中的遮挡仍需后续原生观看。

## 4. CPU 可达、接续与几何结果

### 4.1 IK 与连续控制

全部五个合法配对在原站位经正式 `TaskJointArcReference` 求解，均在现有关节限位和初始 anchor trust 内。独立零初态求解只覆盖初次任务，不替代接续检查。代表结果（度）：

|配对|独立初次定位 IK q1…q6|
|---|---|
|r0/t0，r1/t0|(−4,8,3,−2.3,0,−2.3)|
|r0/t1|(−3,17,4,0,0,0)|
|r1/t2|(4,−2.677,−4,0,3.677,0)|
|r1/t3|(−3,18.5,4,0,0,0)|

复用原 19 个不重复任务前缀：r0 长1/2共4个，r1 长1/2/3共15个。执行当前 `TaskJointArcReference → numpy_dls_actual → CommandIntegrator → PoseMonitor`；反馈明确假定为上一次提交的 float32 命令，FK/Jacobian 为模型计算，COM 使用自洽合成偏移，不是 PhysX 反馈。仅 episode 初始化用零关节，后续复制整个积分器、保持其最初 anchor，沿用前一端点 q；假定运输期间姿态保持，到下一站开始时 dq=0，不插回零。

19/19 为 `PASS_IDEAL_FEEDBACK`。t1→t0、t2→t3 以及两种 t0 归属相关前缀均覆盖；所有前缀首个 reached 在21 s，原20 s参考＋稳定保持，仍使用26 s定位总窗口（不是再加26 s）。关键汇总：

- 最大原始 DLS 增量 0.022527 rad；最大实际命令步长0.00037545 rad；最大命令速度0.045054 rad/s，未调整原限制。
- 最大参考位置跟踪误差27.20 mm；终点最差模型误差0.06023 mm / 0.0019725°。这些是理想反馈模型量，不是实际到位精度。
- 全路径所采样最大绝对关节角约(4.200,21.823,4.775,3.964,4.677,4.521)°，仍在原 trust (5,25,5,5,5,5)°与硬关节限位内。
- r1 t2→t3 连续解最终为(−3,21.823,−4,0,4.677,0)°，与初次 t3 的另一 IK 分支不同，指向同一固定目标；无异常整圈回转。

一次早期候选 t0 在 t1→t0 等连续求解时出现 q6≈−5.92°，被原 trust 拒绝；保留 `early_candidate_rejection.json`。修订的是候选光学位姿而非放宽控制。当前候选的最终19前缀另存，未把首次失败改写成通过。

### 4.2 运输、机器人及板面

13条原站位间路线由原 `compile_trajectory` 编译，原 route cap 内成立。编译调用使用真实当前场景身份，因为路线/站位未变；没有把候选伪装成已获正式准入。运输保持前一任务端点姿态，定位沿 CPU 轨迹；运输每段42个站位样本，定位每前缀79个保留样本（约1/3 s间隔）。

- 现有 `check_envelope` 下，待运输姿态全部 contained；扣除原20 mm moving margin后的最小余量约14.13 mm。
- 复用 `_check_geometry(..., refine=True)`，采样自几何无拒绝；原模型部件包围盒对四个板体的保守检查无重叠。
- 两机分别485/1816个状态，保留初始及已结束姿态；对397607个不违反“t0正常无Release时只能归一机”的异步组合作比较。粗整机 AABB 存在重叠，故对11232个粗筛组合调用原 `check_cross_geometry`，均未拒绝。不能把粗AABB重叠当作真实碰撞，也不将保留的分离下界解释为最近真实表面间隙。

以上是离散源几何检查，未证明样本之间连续碰撞安全、真实漂移、接触响应或实际双机调度；没有修改碰撞、运输包络或任务非碰撞属性。

## 5. 成像与遮挡

当前光学 K 为 fx=fy≈554.256 px，640×480；×100为生产后端表示，名义 FOV/K 不变。四板均正对对应目标 Camera，板心沿相机+X 1.2 m，表面四角约为(u,v)=(180.97/459.03,142.68/337.32)，名义宽高278.05×194.64 px，面积约5.412万px²，全部在视场内。这是名义投影，不是本轮新采集。

每板81×57=4617个前表面采样点，逐条射线检查其他固定板厚体：当前 t2 有673点（14.58%）被 t0 遮挡；候选四任务均0点。比例是板面网格采样，不是原图像素比例或绝对无遮挡证明。

另对五个合法配对，在独立名义 IK 端点各取板心/边角等25条射线，使用当前 URDF visual 真实三角网格；检查本机及另一机器人初态/合法任务端点，均未发现遮挡。未隐藏 scanner 网格、修改碰撞显示、移动光心或调整裁剪；这些射线不覆盖所有接续 IK 分支、运动中的另一机器人或所有像素，也未模拟RTX材质/照明。仍需原生确认四种图案真实可见、前景遮挡和机械臂实际换姿。

## 6. 最小后续接入范围与审阅点

**CPU证据支持不改任何停车点、移动速度、参考时长、DLS、trust、运输包络或到位标准。** 主要变更是四个 C/S WORLD 目标及随之重新确定的固定板位姿。

但不能直接将候选 JSON 当正式输入：当前 `_cr12_shared_task_scenario.SharedTaskScenario.__post_init__` 固定检查场景身份、目标字节/hash与配对资料；`_cr12_demo_spec`、中央场景/profile及 GUI preparation 还选择明确合同。后续获授权实施时，需要增加独立场景身份/正式目标资料及观察入口选择，接到原任务请求/场景构造/绑定流程；保持旧身份和成功配置原样，不能替换旧文件后复用旧 preflight。当前候选的 based_on.identity 只表示来源，不是候选运行身份。目标标记和板面应继续读同一新配置。

无需新规划器或独立摆臂演示。新的场景身份接入属于局部输入适配，仍需实际实现后确认正式消费者；当前CPU检查没有替代 prepare或原生执行，也没有确认新四任务总时域的实际余量。现有26 s定位窗口和原路线预算在本轮理想反馈下够用，无依据要求延长。

请审阅图A/C/D所示幅度是否满足演示意图：推荐保留当前方案，不追求四级等距或最大角差。若接受，再另行授权场景接入和同一正式链的原生观察；本轮不预置运行额度，不把新原生验证或全部UNKNOWN清零变成额外硬门。原4/4、Phase B关闭、相机尺度修复事实保持；独立停止/cleanup问题不在本轮处理。

## 7. 可复查方法与辅助证据

实际纯CPU命令，工作目录 `E:\Project\IsaacLab_HARL`，解释器 `C:\isaacenvs\isaac45_harl\python.exe`。以下按依赖顺序可复算本候选，不创建App：

```powershell
Set-Location 'E:\Project\IsaacLab_HARL'
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -X utf8 'logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_design/repro/design.py' --transitions
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -X utf8 'logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_design/repro/spatial_review.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -X utf8 'logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_design/repro/figures.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -X utf8 'logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_design/repro/check_candidate.py'
```

19前缀检查及空间检查已实际完成。最后修正独立候选板面的 `front_normal_world`/文字说明使其与矩阵一致，并调整图排版；目标、站位和CPU轨迹未变化。随后重新生成轻量几何/IK结果，检查保存的19端点与最终目标仍匹配（误差差异≤7.64e−17），全部候选一致性检查通过；未重跑无变化的长CPU轨迹。四图已打开查看构图，未作为原生画面证据。

|结论/检查项|文件或源码定位（D见§1）|关键字段/消费者|用途及限制|
|---|---|---|---|
|完整候选/原站位与新身份|D/cr12_m2n4_staggered_multidirection_candidate_v1.json|camera、tasks、surfaces、pairs、enabled=false|完整精度，未启用|
|坐标、投影、板遮挡|D/per_task_geometry.json|rows、comparisons|模型/网格射线，不是像素实测|
|五配对初次IK|D/robot_task_ik_review.json|q_deg、ik_diagnostics、限位/包络|名义初态，不替代接续|
|全部接续及失败→修订|D/transition_review.json；early_candidate_rejection.json；final_transition_cpu_console.txt|19 rows、首reached、增量/误差|正式数学实现＋理想反馈|
|空间与原路线|D/spatial_and_route_review.json；offline_joint_samples.npz|routes、geometry failures、包络|离散几何，无动力学|
|自身/另一机器人视线|D/visibility_review.json|robot_rows、visual_triangle_hits|每配对25射线、有限名义姿态|
|高度/姿态对比及四图|D/layout_summary.json；A/B/C/D PNG|structural_changes、height_and_angle_comparison|精确FK链段，图为离线示意|
|最终序列化一致性|D/candidate_consistency_review.json；repro/check_candidate.py|checks、goal_hash_correct、pass_all|仅候选文件检查，不新增运行准入|
|安装/正式输入|scripts/environments/_cr12_camera_mount.py resolve_scenario_mount；_cr12_central_camera_check.py；_cr12_shared_task_scenario.py __post_init__|完整T_SC、当前光学表示、身份/目标绑定|本轮只读|
|正式数学与几何消费者|scripts/environments/_cr12_demo_reference.py TaskJointArcReference；_cr12_pose_control.py CommandIntegrator/PoseMonitor；_cr12_task_station_planar_handoff.py numpy_dls_actual；_cr12_runtime_support.py _check_geometry/check_cross_geometry|D/repro/design.py、spatial_review.py直接调用|未修改生产代码或阈值|

交付到候选设计与CPU审查为止；等待用户/GPT审阅，不自动接入或运行。
