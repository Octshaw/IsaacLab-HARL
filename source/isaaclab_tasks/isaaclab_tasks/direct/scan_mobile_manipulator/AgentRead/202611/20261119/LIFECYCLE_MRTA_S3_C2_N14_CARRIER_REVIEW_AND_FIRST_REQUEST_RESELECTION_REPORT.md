# S3-C2-N14：carrier 定点处理与三机首请求重新选配

日期：2026-11-19。状态：本轮源码修改与 CPU 验证完成，停止等待 GPT 审阅。**不是三首请求 Native 闭环，也不是 C2 完成。**

## 1. 结论与交付范围

保留 N13 self 几何细化。r0 旧 CPU 轨迹 local step3167 的 carrier 拒绝来自世界 AABB 的保守性；没有发现重复变换、错误对象身份或实际穿透证据。carrier 是启用的真实 authored Cube collider，独立物理关系仍需要检查。本轮采用原 Cube 参数、当前姿态和原 body enclosure 的 OBB 分离复核，保留原 margin、原拒绝记录及所有其他检查，不增加忽略对。该分支只随新的显式场景启用。

保留 r0/t0 的 N11 候选；r1 改选原 N50 的 **task 29**，r2 仍为 task 2。新 Probe 身份、真实任务绑定与消费者接线已经写入源码和配置。r0/r1 分别完成 9,155/9,167 个实际 CPU 控制状态的完整单机几何检查；工件、peer 和预测混合仅作下文注明的有限采样。原 t1 数据、目标和失败/未决证据保持，未继续搜索或宣判永久不可达。

**已接入的是任务身份和几何分支；N9 控制算法、候选站位/构型以及长时限预算尚未接入生产。** 这些参数保存在明确标记为非活动的候选 manifest 中。r2 定位仍未验证，不能把两条 CPU 轨迹或三项 synthetic Camera completion 写成 M3 可执行证明。

App、Native Physics/getter/Capture 新增、训练/优化/checkpoint 操作、Git 写操作均为 0。无外部安装文件修改。未生成 Native invocation/preflight，未启动 GUI/headless/Kit，不进入 C3。

## 2. 输入、规则和保留基线

工作目录 `E:\Project\IsaacLab_HARL`；解释器 `C:\isaacenvs\isaac45_harl\python.exe`。本文 `ENV` 表示 `scripts/environments/`，`T` 表示 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`。一次性脚本 `R`、本机证据 `O` 分别为：

```text
R = logs/scan_assignment/20261119_s3_c2_n14_carrier_reselection/repro/
O = logs/scan_assignment/20261119_s3_c2_n14_carrier_reselection/attempt_01/
```

核对适用 `AgentRead/AGENTS.md`，内容未变化；沿用月份/日期目录和正文图规则。读取当前导航及 [N13 主报告](LIFECYCLE_MRTA_S3_C2_N13_GEOMETRY_INTEGRATION_AND_R1_ARM_DOMAIN_REPORT.md)，复用 N13/N11 CPU fixture、N10 精确域与 bounded refs、[N9 控制原型](LIFECYCLE_MRTA_S3_C2_N9_REFERENCE_COMMAND_ENDPOINT_CPU_DESIGN_REPORT.md)。没有全量重解码 N7 raw 或重跑历史总审阅。N11 合规图片原位保留，本轮数值分离证据足以定点判断，没有新增图片或 ZIP。

开始时 HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`、branch=`main`、index 为空，已有工作树状态 104 条。`O/baseline.json` 保存本轮涉及身份、129 个历史文件引用及原 238 项输入的当前基线。对授权改变的源码记录本轮前后身份，不改 N13 原 hash 清单或冻结副本。`O/before/` 仅保存本轮实际修改文件的修改前字节；`production_N14_only.patch` 从这些字节生成，避免将已有未提交改动误算为 N14。

## 3. carrier 的实际对象、变换和独立要求

`_cr12_kinematic_carrier.author_carrier_topology` 创建原 articulation 外部的 kinematic carrier Xform；AGV 仍为动态刚体，经 excluded fixed mount 与 carrier 相连。carrier 原 mass=1 kg、diagonal inertia=(0.01,0.01,0.01)，joint 上既有碰撞设置不变。`_cr12_mounted_transfer_scene.author_mounted_instance` 在 carrier 下创建 `Collision` Cube：边长 `SIZE=0.02 m`，局部中心 `SHAPE_CENTER=(-0.35,0.30,2.0) m`，原局部旋转为单位阵，`physics:collisionEnabled=true`，contactOffset=0.002 m、restOffset=0。

它不是 AGV/elevate/body 外观网格，也不是运输包络。独立检查覆盖 carrier collider 对 robot collider、地面和原 envelope 的关系；本轮解决的是其中 carrier–body 比较。删除 carrier 检查会失去对这个实际额外形状的约束。现有 AGV–body self 检查不能代替它，运输包络也不能代替实体间分离。

本轮使用 N7 有限记录中的 `geometry.objects[shape]` Cube 参数、所属 carrier 和启用状态；未新读 Native。局部变换由 `inverse(T_WCarrier_recorded) @ T_WShape_recorded` 得到；当前比较使用 `T_WCarrier_current @ T_CarrierShape`。Cube 角点为真实局部 `±size/2`，link_2 使用原 `raw.colliders` 的 body-local bounds 及当前 link pose。刚体变换校验复用既有接口，没有用外观 OBJ 替代 Cube，也没有重复应用 body/mesh 变换。

调用链为 `scene.validate_slot_geometry → mounted.validate_current_geometry → check_native_geometry`。route/post-route 观察使用运输/被动阶段，定位、保持和维护使用对应活动阶段；carrier 物理关系在这些阶段均存在。本轮不引入 phase 豁免。用 step3167 的伸臂状态作阶段对照，`ARM_POSITIONING/HOLD_CAPTURE/IDLE_MAINTENANCE` 通过；`PASSIVE/TRANSPORT_JOINT_HOLD` 仍因原 `original_envelope_not_contained` 不通过。此结果保留原阶段语义，不将伸臂状态冒充有效运输状态，也未把活动阶段的 envelope 诊断升级为硬门控。

## 4. step3167 的复算与最小生产处理

此步来自 **N11 保存的旧 CPU 模型轨迹**，不是 N7 的 Physics step3167，也不是新 Native 实测。

| 比较项 | 数值/结果 |
|---|---|
| 对象 | `/World/CR12_0Carrier/Collision` 与 `/World/CR12_0/link_2/collisions/link_2_collision/mesh` |
| 原世界 AABB 最佳轴 | y |
| 原轴向 gap | −0.004051327935152282 m |
| 原两侧 contact reserve 后 | −0.008051327935152282 m |
| 当前 Cube–body OBB 最佳轴 | AxB22，约 (−0.6659905012, 0.7459602217, 0) |
| 原 WORLD cube margin 后分离 gap | +0.2235547509957689 m |
| 修改前/旧 context | NOT_ESTABLISHED，原 carrier 拒绝 |
| 新显式 context | PASS，保留原 AABB 结果及 OBB 证明 |

负 AABB gap 是投影包围表示的结果，不是网格穿透深度。新分离证据甚至不需要进一步网格顶点细化：真实 Cube 与 link_2 的有向 enclosure 已有充分分离方向。

新增 `_cr12_carrier_box_refinement.py`，mode=`carrier_authored_cube_obb_v1`。新 snapshot 绑定 shape/carrier path、scene、size、局部变换、collision enable 与 offset，比较时绑定当前 carrier/body pose。仅当原 AABB 不能证明分离时调用既有 `box_from_bounds/pair_separation`；仍按每物体 WORLD 轴向 ±0.002 m 立方体余量和既有 1e−6 m 分离容差，不放宽原阈值。缺失/改变 snapshot 或当前姿态确实重叠均不继承旧 PASS；不能分离仍保留原拒绝。地面、envelope、peer、原 self 分支和原快速通过路径均保留。

对 r0 实际受影响的全部 9,155 行复核，旧 AABB 拒绝 534 次，全部为 link_2；新 OBB 未决为 0，细化最小 gap=0.19110701312501224 m。未改 N13 原 step3167 失败结果。runtime `_common_geometry`、正常 prediction/M3 mixed、序列化 context 后 numeric reviewer 使用共享实现；step3167 CPU 消费者结果一致。旧 context 保留旧失败。这里只证明记录的 Cube + 原 body enclosure 在 CPU 姿态下分离，不证明 cooked Native contact 或新场景中的真实初始化状态。

## 5. r1 从原 N50 选择 task 29

查看全部 50 项轻量目标/站位元数据；工程初筛优先非 0/1/2、EE 高于 1.4 m 且靠近 r1 的任务。该高度仅为本次可选搜索排序，不写入生产资格门槛。满足此排序的 task29 与 task10 中，29 目标 XY 到 r1 初始 base 约 0.7214 m，10 约 4.22 m；优先选择 29 的附近站位和较高目标，避免原 t1 的极端下探。task10 仅作元数据比较，未求解或判失败。

完整求解只检查 **task29 一个定向候选**，不做 50/150 Pair 认证。选用 β≈3、q2≈1.034 的解析几何 seed，再作有界最小二乘，nfev=3。得到合格终点并完成控制后停止搜索。没有新增 t1 候选；原 t1 保持未决。

原 `component_mesh_jittered_n50.csv` 第 30 条数据（含 header 的文本第 31 行），CSV id=29、Episode/task slot=29。CSV header 原文仍为 `scanner_pose_in_world`、+X forward/+Z up；本轮不重新解释或改写它，沿用已明确的成像 registration，将该外部视点与内部 CR12 Scanner 分开。

| task29 输入/候选 | 数值（m、rad） |
|---|---|
| 原视点/期望 Camera world-style 成像位置 | (−3.722421454, −0.2120009484, 1.687501036) |
| 原成像轴四元数 wxyz | (1,0,0,0)，+X/+Z；USD Camera 轴仍由原转换处理 |
| 内部 Scanner goal | (−4.01877725844, −0.2120009484, 1.442001036)，Rz(+π/2) |
| EE goal | 同上位置，Rz(−π/4)，沿原固定挂载推导 |
| 候选 base xyz | (−4.853123606282808, −0.0620021737085206, 0.05300039052963257) |
| 候选 yaw | 约 2.6771135865e−7；完整 base 矩阵保留旧观测微小倾角 |
| float32 后 q | (1.2164716168e−7, 1.03408575058, 1.96591222286, 5.1115021051e−6, −2.99999856949, −0.78539347649) |
| float32 终点误差 | 4.9520179215e−8 m，3.3984763334e−8 rad |

使用 N10 原精确 joint 域及 representable lower/upper，不使用四舍五入的近似 ±175° 边界。保留原 joint margin、goal tolerance、固定升降、模型和挂载。原完整单机 self/ground/carrier 分支、工件 source boxes 在该终点均通过；这加上后续实际递推支持工程候选，不能用 IK success 或旧粗 `SUPPORTED_CANDIDATE` 单独替代。

## 6. r0/r1 实际控制轨迹和几何覆盖

r0 保留 N11 已支持的反向肩/肘/腕候选与保存轨迹，不重新优化。候选 base xyz=(5.006507128119, −0.640877900775, 0.052999496460)，yaw≈π；q 候选约 (2.640895079, −1.489576673, −1.510423521, 6.7415293e−7, 3.000000151, 2.856892767)。完整精度、初始 actual、controller previous 和目标记录在新候选 manifest 中。

r1 复用原 N9 首选命令方案（名义增量＋上一参考 DLS），使用 N7 原 actual q/dq 与 previous command，不将两者强行对齐。CPU 理想 plant 为 `q_next=q+0.5*(q_command-q)`，不是 PhysX/实际驱动。保存的是逐步控制实际递推结果，后续几何直接读取该 trace，不另取插值路径冒充执行。

| 检查 | r0/t0 | r1/t29 |
|---|---:|---:|
| 定位/保持总步数 | 9,155 | 9,167 |
| reference / total seconds | 71.291667 / 76.291667 | 71.391667 / 76.391667 |
| 完整单机离散检查 PASS / FAIL | 9,155 / 0 | 9,167 / 0 |
| carrier 细化 pair 次数 | 534 | 0 |
| N13 self 细化 pair 次数 | 4,325 | 8,570 |
| reference 后稳定样本/跨度 | 601 / 5 s | 601 / 5 s |
| reached 后保留样本 | 481（4 s，含端点） | 481（4 s，含端点） |
| 最终 goal 位置误差 m | 4.5905492305e−7 | 2.2982133393e−7 |
| 最终 goal 姿态误差 rad | 8.1949459824e−7 | 1.6375210837e−7 |

r1 于 step8687、72.391667 s reached；初始 actual-minus-previous 保留，最大 command delta=0.00066637993 rad，最大 command velocity=0.07996559143 rad/s，无控制失败。表中 self 次数是 pair 记录数，不能一概读成不同状态数量。

每机 79 个代表边界（每 120 步、step3167、末步）执行工件 source boxes、实际 command 的 midpoint/endpoint prediction，以及 M3 27 种 mixed combination 检查。peer 分别停在原初始站位和候选任务站位，关节保持各自旧 q0；两种占据假设均通过。候选 route 另取 start/mid/end 作运输阶段完整单机、工件和 peer 初始占据检查，全部通过。

上述覆盖不是三臂同时运动全过程，不是连续扫掠，也没有验证 r2 的定位姿态。self 精细数据来自源 collision 模型派生的 CPU fixture，Cube 参数来自有限历史 authored 记录；新 Native authored 数组、cooked 形状、动力学、反馈、真实相机及关闭均未获取。`PASS` 限于相应模型、离散状态和明确采样范围。

## 7. 新 Probe 身份、配置和真实任务归属

新增场景：`cr12_layout_b_m3n50_reselected_first_requests_v1`。

新增选择入口：`layout-b-m3n50-reselected-first-requests`。

配置：`ENV/configs/cr12_layout_b_m3n50_reselected_first_requests_v1.json`。

一次性请求为 **(r0,t0)、(r1,t29)、(r2,t2)**，r1 的 robot/Actor/controller/Camera resource slot 仍为 1。50 项任务顺序、world goals、原注册/挂载、初始布局和任务站位表与旧配置逐项相同，t29 不重命名为 t1。旧两个 scenario ID/config 保持原义。新授权集只限制此次 Probe 请求；它不是正式静态 Mask，也不生成 t1 failed-pair、失败释放或完成事件。

必要消费者修改共 14 个既有文件：

- carrier/self 版本与接线：`_cr12_authored_collision_refinement.py`、`_cr12_mounted_transfer_scene.py`。
- 场景与合同身份：`_cr12_layout_b_scenario.py`、`_cr12_shared_task_scenario.py`、`_cr12_layout_b_profile.py`、`_cr12_demo_spec.py`。
- 入口和 source/preflight 注册：`_cr12_gui_preparation.py`、`_cr12_integrated_demo_supervision.py`、`run_cr12_layout_b_probe.py`、`run_cr12_shared_speed_margin.py`、`supervise_cr12_carrier_poisson_reference.py`、`supervise_cr12_shared_speed_margin.py`。
- Probe 覆盖审阅：`_cr12_multi_robot_review.py`、`_cr12_multi_robot_numeric_review.py`，依实际配置的三项任务判断，不硬编码完成 [0,1,2]，不声称 N50 成功。

N13 self 细化仅在原两个明确场景外增加这个新 ID；carrier mode 只在新 ID 添加。context snapshot/恢复、scenario identity roundtrip、合同 roundtrip 与 required source 注册均作 CPU 核对。没有全局放宽任意场景/profile。

`check_identity.py` 使用现有真实 bounded Actor（seed=20261114、fresh untrained、确定性推理）、action codec、Resolver、Authority、adapter binding、Camera FSM、collector 和 BusinessCameraSink。首笔 raw capacity=[0,29,2,−1…]，actual raw/decoded/effective=[[0,29,2]]，不是脚本替换 controller goal，也不是训练所得性能。r1 request 的 task ID、goal hash 和 claim/binding 指向 29；Camera 路径仍为 `/World/CR12_1/link_6/SingleViewCamera`。

synthetic device ports 产生三笔测试 completion，review 的 completed_tasks_by_robot=[[0],[29],[2]]、retirements=3、request_counts=[1,1,1]；下一块 effective=[−1,−1,−1]。collector 只提交 2 个 D12 slot，24 个 interval、update=0；t1 untouched，Episode 非 terminal。review 使用 `require_complete=False` 验证这一前缀，**没有跑完 H/K 或证明 Native capture**。`make_request` 的 FIXTURE_ONLY 元数据不独自代表 claim；真实 ownership 由同一测试的 Authority/adapter 链验证。

source/preflight 入口已识别新版本，但没有生成或认证完整 Native preflight。既有 preparation 中 installed-model source binding 仍须未来实际冻结准备补齐；本轮的 source 注册/roundtrip 通过不等于启动条件已全部建立。

## 8. 活动配置与候选控制清单分开

候选 manifest：`ENV/configs/cr12_layout_b_m3n50_reselected_candidate_cpu_v1.json`。记录原 task ID/goal hash、候选完整 base/q、q0/previous、参考时间和条件预算；`production_control_station_budget_integration=false`、每个候选 `production_active=false`。

新活动场景配置只引用此文件名称作审阅导航，不消费它来改变 controller/station/budget，也不将它伪装为活动冻结执行输入。活动场景的 r1/t29 原 station 仍为 (−4.643737508, −0.038142422, 0.053, 0)，而 CPU 候选为上文约 (−4.853123606, −0.062002174, 0.053)。其余任务 station 表同样未动。活动生产仍是原 20 s reference / 26 s positioning、H=9,972/K=831；不宣称该旧控制窗口可执行新候选。

下一步具体差异是：审阅后将 N9 命令生成、候选站位/关节终点选择及相关派生窗口作为一致变更接入；同时先补 r2 endpoint/control/geometry，随后才可能准备获授权的真实 authored/Native 验证。不能仅改长窗口或站位而继续用旧 controller 宣称通过。

## 9. 条件预算（尚非 M3 已成立预算）

复用原路线编译器和旧 bounded route 的 B0/A0 输入；不改速度、watchdog、Camera 或关闭合同。r0/r1 route target_count=938/903，cap=939/903，时长约 7.791667/7.500000 s，距离 0.34667754/0.12632447 m。route endpoint 相对候选站位误差约 7.71e−7/8.10e−7 m，满足原 tolerance；仍只是编译数学和采样几何，不是 Native 到站反馈。直线段旧 angular witness 负 margin 保持诊断，不升格为 admission。

| 派生量 | r0/t0 | r1/t29 | r2/t2 |
|---|---:|---:|---:|
| route cap | 939 | 903 | 5,870 |
| positioning steps | 9,155 | 9,167 | 3,120（未验证占位） |
| normal request = positioning+841 | 9,996 | 10,008 | 3,961 |
| request tail = positioning+852 | 10,007 | 10,019 | 3,972 |
| full = route+120+tail | 11,066 | 11,042 | 9,962 |

条件 H=`12*ceil(max(full)/12)`=11,076，D=12，K=923；source_limit=11,080、source_robot_rows=33,240、Physics_limit=11,084、carrier_total=7,712。这些值按并行三首请求派生，没有运行对应额度。r2 仍沿用未验证的 3,120 步定位占位，控制/站位也未生产接入，因此 **不能宣称已成立 M3 可执行预算**。原活动配置的 caps 与 H/K 在 `candidate_budget.json` 同时保留供对照，不回写旧配置。

## 10. CPU 命令、检查和结束边界

以下均为本机 CPU 命令；先前 N9–N13 的本机忽略证据是一次性分析依赖，新 checkout 不自动包含。正式生产模块和新增 3 项 regular tests 不依赖这些 dated repro。`wire_entries.py` 为本次一次性修改记录，不作为可重复运行的验证命令。

```powershell
Set-Location 'E:\Project\IsaacLab_HARL'
$n14Python = 'C:\isaacenvs\isaac45_harl\python.exe'
$n14Repro = 'logs/scan_assignment/20261119_s3_c2_n14_carrier_reselection/repro'
& $n14Python -X utf8 -B "$n14Repro/diagnose_carrier.py"
& $n14Python -X utf8 -B "$n14Repro/carrier_range.py"
& $n14Python -X utf8 -B "$n14Repro/select_task.py"
& $n14Python -X utf8 -B "$n14Repro/run_selected.py"
& $n14Python -X utf8 -B "$n14Repro/verify_trajectories.py"
& $n14Python -X utf8 -B "$n14Repro/check_consumers.py"
& $n14Python -X utf8 -B "$n14Repro/check_identity.py"
& $n14Python -X utf8 -B "$n14Repro/budget_manifest.py"
& $n14Python -X utf8 -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_layout_b_reselection.py -v
& $n14Python -X utf8 -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_authored_collision_refinement.py -v
& $n14Python -X utf8 -B "$n14Repro/finalize_n14.py"
git diff --check
git diff --cached --check
```

新增 3 项测试通过：旋转长盒 AABB 假阳性分离；当前 overlap/改变或缺失 snapshot 不放行；新/旧场景映射、原任务/goal、原 profile scope 和 source 注册。N13 的 5 项 snapshot/pose cache/transform/margin/fast-path 测试通过。实际 CPU 消费者一致性、全轨迹及预算结果如上。测试驱动曾将 `validate_request` 参数次序写反，按既有签名更正后重跑身份链通过，未因此改生产接口。

最终检查通过：27 个 Python 文件 AST、结果一致性、报告新增链接/编码、129 个历史文件身份、旧导航正文保留和授权前后源码身份均一致。238 项当前输入中 225 项未变、13 项为授权源码变更；另一个修改文件是 N13 新增的 self 细化模块，故既有生产文件修改合计 14 项。工作树由 104 条变为 109 条，新增项为正式 carrier 模块、两个配置、测试和本报告；原工作树内容未被覆盖。`git diff --check` 与 cached 检查通过，仅有既有 LF/CRLF 提示，HEAD/branch/空 index 保持。收尾脚本首次使用错误的编码别名 `utf8-sig`，改为 `utf-8-sig` 后检查通过。结果记录在 `preservation_check.json`。历史报告和旧失败均不重写。本轮到此停止等待 GPT 审阅，不自动开展控制接入、Native 或 C3。

## 11. 辅助证据对应表

下表使用本文开头定义的仓库根相对 `O/R/ENV`，`logs/scan_assignment` 下材料仅本机保留，受既有 Git ignore 规则影响。

| 结论/检查项 | 文件位置 | 关键字段/定位 | 用途及限制 |
|---|---|---|---|
| 原对象和 step3167 | `O/carrier_diagnosis.json` | box_record、local、original、obb | 旧记录+CPU当前姿态，不是新增 Native |
| r0 carrier 受影响范围 | `O/carrier_range.json` | 9155、534、min_refined_gap | 原 trace 离散状态 |
| 筛选和终点 | `O/n50_metadata.json`、`O/task_selection.json` | 50 元数据、唯一 task29、nfev=3 | 不构成所有 Pair 认证 |
| 实际递推与几何 | `O/r1_control.json`、`O/r1_preferred.npz`、`O/trajectory_geometry.json` | complete、trace hash、samples、counts | ideal plant/source fixture；peer 为停车假设 |
| actual/prediction/reviewer | `O/consumer_checks.json`、`R/check_consumers.py` | legacy/new、phases、prediction、numeric_reviewer | CPU真实消费者，旧语义仍拒绝 |
| 请求至采集身份 | `O/identity_checks.json` | first_policy_call、bindings、review | 2 slot synthetic Camera，非 Native采集 |
| 生效配置和非活动参数 | `ENV/configs/cr12_layout_b_m3n50_reselected_first_requests_v1.json`、`ENV/configs/cr12_layout_b_m3n50_reselected_candidate_cpu_v1.json` | revision_scope、production_active | 任务绑定生效；候选控制尚未接入 |
| 条件额度 | `O/candidate_budget.json`、`R/budget_manifest.py` | conditional_H/K、existing_production_budget | r2 未验证占位，非执行授权 |
| 本轮修改与历史保留 | `O/baseline.json`、`O/production_changes.json`、`O/production_N14_only.patch`、`O/preservation_check.json` | before/after、history、index、checks | 不回写历史 hash，不包含已有改动 |

