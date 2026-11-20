# S3-C2-N10 — 两项首请求终点与精确关节域 CPU 核对

日期：2026-11-19（Asia/Shanghai）。范围：r0→t0、r1→t1；独立 CPU 分析，等待 GPT 审阅。

## 1. 结论与证据等级

**精确关节域已统一；两项新站位均得到满足原真实 goal 的运动学终点，并完成 N9 首选控制方案的完整理想模型递推。但候选终点未通过现有自碰撞包围体检查，整体场景可执行方案仍未成立，不能部署。**

| 项目 | r0→t0 | r1→t1 |
|---|---|---|
| A：原生精确边界、0.02 rad 余量与 float32 命令域 | 已统一，原拒绝检查保持 | 同左 |
| B：原站位九项有限复算及归一化对照 | 未找到合格终点 | 未找到合格终点 |
| C：局部站位候选 | 平移约 0.298828 m，运动学终点合格 | 平移约 0.112582 m，运动学终点合格 |
| C：现有场景条件 | link_3–Scanner 包围体未分离 | AGV–link_2 包围体未分离 |
| D：完整控制/位姿 CPU 递推 | 9,167 步通过，真实 goal、原命令/监测/稳定/保持检查通过 | 同左 |
| D：包含场景几何条件的整体执行合同 | **未通过** | **未通过** |
| E：生产站位/控制/预算变更 | 未实施；当前候选不建议直接接入 | 同左 |
| F：Native 到位、动力学、Capture、Authority Complete | 未验证 | 未验证 |

`prototype_results.json.complete=true` 只表示 N9 原型的命令与位姿模型递推完成；`trace_checks.json.full_scene_pass=false` 与场景失败共同决定整体结论。原型将 `guards_passed=True` 传入 PoseMonitor，**没有逐步执行真实接触、力矩、全部几何或 Native 空间监测**，不能将该字段读为所有生产守卫通过。场景检查独立执行并揭示阻断，没有把失败几何条件改成通过。

本轮 App=0、Native Physics 新增=0、原生 getter=0、生产代码/配置/测试预期修改=0、训练/优化/checkpoint 操作=0、Git 写操作=0。r2 机械臂请求仍未验证。没有生成静态 Mask、永久不可达结论或 Episode failed-pair。

## 2. 输入、源码与目标身份

路径约定，均相对项目根 `E:\Project\IsaacLab_HARL`：

- `T`：`source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator`。
- `D10`：`logs/scan_assignment/20261119_s3_c2_n10_endpoint_domain/repro`。
- `D9`：`logs/scan_assignment/20261119_s3_c2_n9_reference_design/repro`。
- `D8`：`logs/scan_assignment/20261119_s3_c2_n8_arm_diagnosis/repro`。
- `G7`：`logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_n7_layout_b`。

读取适用 AGENTS、TASK_PROGRESS、REPORT_INDEX，沿用 [N9 方案](LIFECYCLE_MRTA_S3_C2_N9_REFERENCE_COMMAND_ENDPOINT_CPU_DESIGN_REPORT.md)、[N8 归因](LIFECYCLE_MRTA_S3_C2_N8_ARM_POSITIONING_DIVERGENCE_OFFLINE_DIAGNOSIS_REPORT.md)和 [N7 原生失败](LIFECYCLE_MRTA_S3_C2_N7_LAYOUT_B_FIRST_REQUEST_NATIVE_RETEST_REPORT.md)。这些历史文件与 D9 全部已有分析产物保持字节不变。

开始 HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，branch=`main`，index 为空，94 项已有工作树状态。D10/baseline.json 保存实际清单及冻结输入身份；未恢复或覆盖既有未提交工作。沿用 238 项冻结源码/输入保护，最终记录见 preservation_check.json。

模型：`T/assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf`，SHA256=`7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9`。升降固定为 0，仍为六轴，米/rad，joint1–6 顺序。N8 已有 actual-q FK 与原生 Scanner 微米级对应，本轮复用，不重新全系统坐标审计。

CSV 为 `T/configs/viewpoints/component_mesh_jittered_n50.csv`，SHA256=`f18ee898395e872037e93ff80659e6d480dc89b92460aee8da42bcbb7e2351eb`。场景加载器重新核对原 N50 taskset、注册、50 个 goal hash；CPU 候选场景与原场景的全部 goal、工件注册和三机初始布局相同。

原挂载链保持：

```text
T_WC(desired) = T_WF × T_FV × T_VC
T_WS(goal)    = T_WC(desired) × inverse(T_SC)
T_WE(goal)   = T_WS(goal) × inverse(T_ES)
T_BE(goal)   = inverse(T_WB(actual AGV)) × T_WE(goal)
```

原配置 T_WF、T_VC 为单位变换；T_ES 为 Z 轴 +135°、无平移。Camera 挂载 `central_camera_obj_nominal_v1`：T_SC 为 Z 轴 −90°，平移 `[0, -0.29635580444, 0.2455] m`；挂载记录 SHA256=`7a35167d1b1f9c654e31f94cbf3731e23cca4653c4ec9a346424f6b66a172aef`。这是现有 Runtime 配置证据，未新读 Stage 或修改安装参数。

| 固定目标 | r0/t0 | r1/t1 |
|---|---|---|
| Scanner world position m | `[4.09814038044, -0.3722580662, 1.115062663]` | `[-4.11689065144, -0.07981835836, 0.5477609104]` |
| Scanner world rotation | Rz(−90°) | Rz(+90°) |
| 原实际 AGV 系 EE position m | `[0.624961233544, -0.173858255986, 1.062063153050]` | `[0.624960322064, -0.173857369042, 0.494760785730]` |
| 原实际 AGV 系 EE rotation | 约 Rz(−45°)，保留实际微小倾角 | 同左 |
| goal SHA256 | `d525e44d3dfd839fd19b73130e1df1c1d42f6a5e7c5f5a400ca095cb0878f702` | `a5aea9ae01f07bba12796e2b9e144ca0cde1e6b6b6f23fc991d2d000eea7d006` |

完整 4×4 矩阵在 endpoint_analysis.json/robots/geometry，未经 Euler 舍入参与求解。原两笔 source 的 root getter 和 AGV 矩阵数值相同，但此处是核对该记录所得事实，不是通用原点假设；执行站位始终表示 AGV link origin。路线编译保留 N7 实际 carrier B0、AGV A0 和 `M0=inverse(C0)×A0`，没有将 carrier/root prim 放置原点充当 AGV 站位。

N7 raw 仍位于 G7/attempt_01/probe_trace.jsonl，历史完整 SHA256=`25ce437a4a5214af1e55921338bcc3eb323de5bfd5c894cd618bef4cbe87cf8c`。本轮没有重新全量解码或重跑完整独立审阅。只定位读取原 native context `[292223,490105)`、场景配置 `[88102,212876)`、seq431 初态和 seq472/474 原路线；后两类复用 initial_route_refs.json 的已存偏移/hash。各行 SHA 与字节引用保存于 scene_and_budget.json/bounded_refs。

## 3. 精确关节域及量化

两机器人原 native/readback 与继承 controller limits 相同；solver 原常量来自 URDF 十进制字面量。原 controller 在 float64 上执行 `limits[:,0]+0.02`、`limits[:,1]-0.02` 检查，最终命令为 float32。

| 关节 | URDF/旧 solver 硬边界 ±rad | N7/controller 精确硬边界 ±rad | 原余量后连续边界 ±rad | 向内 float32 可表示边界 ±rad |
|---|---:|---:|---:|---:|
| J1 | 3.0543 | 3.054299831390381 | 3.034299831390381 | 3.034299612045288 |
| J2 | 2.9671 | 2.967099666595459 | 2.947099666595459 | 2.947099447250366 |
| J3 | 3.0543 | 3.054299831390381 | 3.034299831390381 | 3.034299612045288 |
| J4 | 3.0543 | 3.054299831390381 | 3.034299831390381 | 3.034299612045288 |
| J5 | 3.0543 | 3.054299831390381 | 3.034299831390381 | 3.034299612045288 |
| J6 | 3.0543 | 3.054299831390381 | 3.034299831390381 | 3.034299612045288 |

构造：先得到原连续区间，将端点 cast 为 float32；若下端舍入落在区间外，对它 `nextafter(+inf)`，上端同理向 −inf 取值。求解器 float64 bounds 使用这些可表示数的精确 float64 值。任何区间内候选舍入后的 float32 命令仍在原连续区间内。逐步命令仍由原 `_proposal_limits` 检查，未加 epsilon、未减余量、未扩大硬界限、未静默 clip 最终命令。

每机 48 条边界记录：六关节×上下界×端点/内邻点/外邻点/连续端点量化。原检查接纳向内端点和内邻点，拒绝真正外邻点；连续合法边界直接舍入可能失败的情况如实记录。共 96 条通过预期。J5 下界外邻点 `−3.034299850463867` 仍被拒绝；N9 的约 1.90735e−8 rad 越界未被容忍。

允许仅将旧候选投影到统一求解域作为初值；每次保存原 seed、projected_seed、是否投影。投影不是命令，也不是终点资格判定。原命令计算仍为 float64 proposed→float32 q_cmd→float64 差分/DT→float32 dq_cmd；量化前后都保留原检查。

## 4. 原站位有限候选分析

每机复算 N9 已有九个候选的最终 q，不新增 seed 批次。保留原无权残差：`[goal_position−FK_position (m), log(R_goal×R_FK^T) (rad)]`，代价为半平方和；没有将 rad 当成度或用位置代价掩盖姿态失败。下表单位为位置 mm / 完整旋转误差 rad，L/U 表示活跃下/上界：

| 原候选 | r0 位置 / 角度 | r0 活跃界 | r1 位置 / 角度 | r1 活跃界 |
|---|---|---|---|---|
| original_minus | 64.294254 / .076551717 | J5 L | 32.635492 / .038024875 | J5 L |
| original_plus | 64.294210 / .076551754 | J5 L | 32.635489 / .038024877 | J5 L |
| old_wrist_flip | 64.294304 / .076551876 | J5 U | 75.468891 / .020696817 | J4 L, J5 U |
| old_elbow_reflection | 73.040749 / .084044030 | J2,J4 U | 56.964877 / .005603880 | J2 U |
| old_elbow_reflection_wrist_flip | 69.497128 / .007082345 | J2 U | 56.029031 / .082021008 | J4 L, J2 U |
| elbow_-1_90deg | 69.497128 / .007082345 | J2 U | 56.964877 / .005603879 | J2 U |
| elbow_1_90deg | 64.294236 / .076551733 | J5 L | 32.635489 / .038024877 | J5 L |
| opposite_base_saved | 64.294294 / .076551884 | J5 U | 32.636394 / .038025634 | J5 U |
| opposite_base_reflected | 131.777051 / .085517380 | J2,J6 L | 56.964877 / .005603880 | J2 L |

18 项均以 ftol 停止，3–5 次函数评估，不代表合格。原验收仍为位置≤2 mm 且完整旋转≤0.25°（0.00436332313 rad）。上述全部未满足双条件。

以 original_minus 为例：

| 量 | r0 | r1 |
|---|---|---|
| world 位置残差向量 m | `[.060797643, -.020328783, -.004913076]` | `[-.022935102, .007668801, .021914514]` |
| world SO(3) 残差向量 rad | `[.075575443, -.012186790, -3.28e-9]` | `[-.037298658, -.007396026, -3.01e-11]` |
| J5 的 Jᵀr | +.023759530 | +.024801520 |
| 投影梯度无穷范数 | 1.74e−8 | 1.99e−9 |

J5 已在下界，负梯度要求继续减小 J5；该主要局部下降方向不合法。其余轴的局部梯度很小。脚本保存六维梯度、上下界距离及所有可用正/负微小合法轴步的代价变化。1e−6 rad 差分和 1e−7 rad 活跃界识别仅作诊断，未加到执行门槛。微小代价下降和停止条件均不能证明全局最优或全局不可达。

每机再做一次容差归一化对照，以 `[.002m,.002m,.002m,.25°,.25°,.25°]` 缩放残差，回答“是否主要是位置/角度权重取舍”。r0 得到 30.318015 mm / .110480327 rad；r1 为 8.644903 mm / .056922831 rad，仍不合格。它们是诊断对照，不替换原验收。

**原站位结论：有限证据支持受限几何与关节边界是重要因素，精度失败不是单纯 float32 边界表示误差；尚不能确定原站位是否存在其他合格、无碰撞分支。** 没有将“未找到”升级为永久不可达。

## 5. 有几何依据的局部站位候选

固定 world goal、工件、挂载、模型、实际底座高度和完整旋转。以近乎直立的 EE 目标和 q4=0 分支推导，原 URDF 肩偏置为 x=.105、z=1.062+.35=1.412 m；臂长 .76/.54 m，腕横向偏置 −.15 m，工具高度 .123 m。设 β=q2+q3=−q5，目标 EE 在原实际 AGV 系中的高度为 z_E：

```text
z = z_E − 1.412 − .123
q2 = acos((z − .54 cos β)/.76)
q3 = β − q2
rx = .76 sin q2 + .54 sin β
rho = sqrt(rx² + .15²)
```

保持肩至目标的水平射线方向，以 rho 重新确定目标相对底座的水平半径，再反推 world XY 平移；并非把旧末端残差任意搬到底座。β=3.0 rad 是从受限腕俯仰向内部移动的工程候选，低于原 3.034299612 界限，不是新增阈值。完整目标重新转换后用同一精确域求解，吸收实际微小倾角。

每机实际只求解一个新站位候选。脚本上限原为 β=3.0/2.9 两个，首个运动学解已合格，第二个未执行。总计 22 次有限求解（18 旧候选复算+2 归一化对照+2 站位）。后续发现自碰撞检查失败，保留该明确阻断，不以追加 seed/全域站位搜索追求通过。

| 量 | r0 | r1 |
|---|---|---|
| 相对 N7 实际 AGV 的 world XY 平移 m | `[+.283405512213, -.094761667903]` | `[-.106771120673, +.035700665643]` |
| 平移模长 m | .298828475980 | .112581569260 |
| 原配置站位 XY m | `[4.723100629997, -.546116592443]` | `[-4.741850900997, .094040167883]` |
| 候选站位 XY m | `[5.006507128119, -.640877900775]` | `[-4.848622450476, .129739152124]` |
| 名义站位 z/yaw | .053 m / π | .053 m / 0 |
| CPU 保留的实际 z | .052999496460 m | .053000390530 m |
| 最大 q0→q1 运动量 rad | 3.002216681296 | 3.002215800416 |
| 解的位置/完整姿态误差 | 2.51e−14 m / 1.30e−13 rad | 9.49e−16 m / 2.29e−16 rad |
| 终点 float32 后误差 | 3.68e−8 m / 1.15e−7 rad | 5.80e−8 m / 9.99e−8 rad |

```text
r0 q1 = [-.144664835490, 1.489576673394, 1.510423128381,
           .000000739481, -2.999999794101, -.640732561367]
r1 q1 = [-.093699799559, 2.298718743419, .701279707334,
           .000005504176, -2.999999006586, -.691693182458]
```

原 margin 内仍留约 .0343 rad，距硬限约 .0543 rad；并没有借提高底座/改变目标姿态来达到精度。三机**初始** Layout-B 完全不变，候选只改变两个请求的执行停车 XY。

新站位没有 Native 接管样本。CPU 将 N7 原实际 q0、dq0、controller previous、initial_q、generation 和 limits 原样放入平移后的模型基座，实际与 previous 未人为对齐；两机初始最大差分别 .002119375265/.002119086679 rad。新运输是否仍形成这些 q0/previous、底座倾角与位姿，需要后续验证，不能称为新站位实测。

## 6. 路线与现有场景条件

使用原 `LayoutBScenario` 的独立内存实例，仅改变 t0/t1 执行站位 XY 及构造器要求的路线派生 H；原文件不动。原 N7 B0/A0 输入经未修改 `compile_trajectory`，继续检查 full M0、float32 targets、原平面转场、站位/朝向、8 m 坐标域、速度和加速度合同。

| 路线量 | r0 原→候选 | r1 原→候选 |
|---|---|---|
| 位移 m | .111230414→.346677541 | .179665141→.245979141 |
| 实际编译 target 数 | 903→938 | 903→903 |
| 候选含原起点误差预算的 cap | 939 | 903 |
| movement intervals / s | 935 / 7.791667 | 900 / 7.5 |
| float32 线速峰值 m/s | .083429799 | .061497518 |
| float32 线加速度峰值 m/s² | .040037965 | .030212674 |
| 相对 CPU 假设基座的最终位置差 | 3.17e−7 m | 4.37e−7 m |
| 最终姿态差 | 3.75e−7 rad | 9.92e−7 rad |

原线速 .1 m/s、角速 .15 rad/s、线加速度 .1 m/s²、角加速度 .3 rad/s² 未提高。候选 yaw 未改变；r0 编译的微小 yaw 修正约 1.54e−8 rad，r1 为 0。

复用原 N7 authored 几何 context、模型碰撞网格包围体和原 OBJ world bounds；使用现有地面/自碰撞、carrier、运输包络、工件 source-box、三机 cross_geometry 函数。有限采样如下：

- 两条运输路线各取归一化进度 0/.5/1，原运输关节状态不变，r2 留在初始位置。
- 新执行站位 q0→q1 取关节插值 0/.5/1，r2 取其原任务停车位与原运输关节状态作为占据假设。
- 再检查两机完整 CPU 递推的末个 actual q，r2 占据同上。

共 7 个三机模型快照。采样均通过工件盒分离与 peer 检查；运输快照通过原运输包络、carrier、地面和自碰撞条件，臂中点也通过。**终点和 CPU 最终 actual q 的现有自碰撞检查均失败：**

| 机器人 | 首个未分离部件对 | 15 轴 OBB 细化最佳 gap（含原 margin） | 结论 |
|---|---|---:|---|
| r0 | link_3_collision ↔ scanner_collision | −.013029884 m | OVERLAP_OR_UNRESOLVED |
| r1 | agv_collision ↔ link_2_collision | −.205961300 m | OVERLAP_OR_UNRESOLVED |

仍用原 .002 m margin 与原允许相邻部件例外，未新增例外或删除检查。包围体未分离**不是真实网格穿透/接触证明**，但按当前合同不能宣称通过。没有计算全段首个碰撞失败步；仅终点已有反证，足以否定整体场景通过，不能把 PoseMonitor 的模型到位当作生产到位。

两项终点的活动臂 Scanner 超出运输包络：moving margin 最小分别 −.280865/−.104229 m。原合同在 ARM_POSITIONING 将该包络作为 `ACTIVE_DIAGNOSTIC`；本轮没有将运输包含条件新增为活动机械臂硬门控。真正阻断是原自碰撞包围体未分离。即使包络单独标记 not contained，也不能将它和自碰撞证据混为一项。

未覆盖：连续 swept path、异步三机占据全过程、新运输后实际到位/关节状态、Native 接触和实际动态包络。r2 快照仅为 peer 占据假设，不证明 r2 请求可执行。

独立脚本调通时修正了模块导入名、JSON configuration 到属性对象的恢复及原 integrated-demo profile 的传递；最终用原 profile 的 OBB 细化重新核对。未修改生产模块或判据。stock 函数输出中存在 “native” 字样，外层 `CPU_MODEL_FINITE_POSES_NO_SWEPT_OR_NATIVE_CLAIM` 明确其本轮输入是模型位姿。

## 7. 完整 CPU 控制与终点递推

原样导入 D9/prototype_n9.py，仅将输出目录切到 D10、输入换为本轮合格运动学 q1 和假设基座；原文件未改。方案仍是名义关节参考增量＋**上一参考**的 DLS 校正，最终量化位置差分产生速度。DLS λ=.01、反馈增益 2、DT=1/120、.035 rad raw delta/command-actual、.00125 rad 单步、.15 rad/s 命令速度、.25 rad/s actual 速度、原关节 .02 rad 余量和原监测要求保留。

理想执行模型仍为 `q_next=q+.5*(q_cmd−q)`、`dq_next=(q_next−q)/DT`；每一步使用递推的新 q 重新计算 FK、COM Jacobian、adapter、DLS。没有把 N7 已发生轨迹作为新控制反馈，没有拟合/模拟真实双目标驱动、力矩、重力、接触或 Native 动力学。

沿用 N9 规划余量：名义峰速 `.15−2×.035−2^-22/DT = .0799713897705078 rad/s`，五次时间律峰速系数 1.875。两机由新 q0/q1 得到相同整数步数：

| 阶段/检查 | 两机结果 |
|---|---|
| 关节参考弧 | 8,447 步 / 70.391666667 s |
| 原型 SE(3) 平滑 goal 桥接 | 120 步 / 1 s，step 8448–8567 |
| reference 结束 | step 8567 / 71.391666667 s |
| 首次满足原 121 样本、1 s 稳定观察 | step 8687 / 72.391666667 s |
| 全窗口结束 | step 9167 / 76.391666667 s |
| reference 结束至窗口结束 | 601 个连续合格样本，跨度 5 s |
| 首次 reached 后保持检查 | 481 个样本，跨度 4 s |

桥接依然保留；由于 q1 已合格，桥接量接近数值零。5 s 是原型的 reference 后窗口，包含 1 s 稳定观察和随后 4 s hold；不是完成了另一个 5 s Camera 采集阶段。Camera/fixed5s/Capture/Complete 全部未运行。

| 全段数值 | r0 | r1 |
|---|---:|---:|
| raw DLS 最大 rad | .002068359 | .002067972 |
| 最终量化命令单步最大 rad | .000666379929 | .000666379929 |
| 命令速度最大 rad/s | .07996559143 | .07996559143 |
| actual 速度最大 rad/s | .12716251440 | .12714520009 |
| command−actual 最大 rad | .002119375240 | .002119086668 |
| 参考跟踪最大位置误差 m | .002680711171 | .002680129992 |
| 参考跟踪最大角误差 rad | .004684232780 | .004683380104 |
| 量化命令距原余量边界最小 rad | .034299592972 | .034300308228 |
| 末个真实 goal 位置误差 m | 2.66629758e−7 | 6.85626502e−8 |
| 末个真实 goal 完整姿态误差 rad | 8.69813782e−8 | 4.63730333e−7 |
| 5 s 稳定段 actual 速度最大 rad/s | 1.08372173e−9 | 9.90051912e−10 |

原 30 mm/5° 连续 12 步 DIVERGENCE、final-phase NO_PROGRESS、时间预算及原 stable/hold 函数均未拒绝。运动早期的参考误差并非终点验收窗口；未以峰值超过终点 2 mm/.25°就新增停止条件。

独立 verify_traces.py 检查全部 18,334 行的递推代数、float32 命令和速度差分、精确域、原 `_proposal_limits`/`check_actual` 及稳定段 `check_arrived_hold`；跨过 N9 曾失败的 step8509，没有跳步或裁剪。两项**控制/位姿模型递推通过，包含几何条件的整体 CPU 执行合同未通过**，不将局部改善写成完整可执行结果。

## 8. 条件资源预算与预计修改身份

以下仅为已验证运动学/控制候选的资源算术，**不是可执行或部署预算批准**；自碰撞阻断解决后的终点/站位若改变，必须重算，不能冻结本表。

| 量 | r0 | r1 | r2（旧值，未验证） |
|---|---:|---:|---:|
| positioning steps | 9167 | 9167 | 3120 |
| positioning seconds | 76.391667 | 76.391667 | 26 |
| normal request = positioning+841 | 10008 | 10008 | 3961 |
| completion-tail request = positioning+852 | 10019 | 10019 | 3972 |
| first-route cap | 939 | 903 | 5870 |
| post-route observation | 120 | 120 | 120 |
| route+observation+tail | 11078 | 11042 | 9962 |

三请求并行的条件 H=`12×ceil(max(11078,11042,9962)/12)=11088`；Collector K=924；source limit=11092，三机 source rows=33276；Physics limit=11096；carrier limits `[939,903,5870]`、总量 7712。参考 `scene_and_budget.json/budget`。

当前 joint limits `[19557]*3` 与 target-getter limits `[40145]*3` 已覆盖该 H 及初始化/收尾数量；不能拿 request 尾长直接当 joint 总额度，因为还存在 peer 等待维护。保持现有这些较大的 cap，无需为本候选无依据增加。墙钟/watchdog/playing 等运行管理合同、关闭、Camera 预算未调整；CPU 时间不用于估算真实 App 墙钟。

预计未来最小生产变更应单独审阅：统一实际 limits 派生规划域；接入 N9 名义增量/上一参考反馈与量化速度；批准后的执行站位数据；定位参考和窗口；request/H/Collector/source/Physics/carrier 的一致预算；相应 scenario file、execution contract、control revision 的身份及消费者/审阅器适配。不得把本轮独立内存场景的 route-only identity 当完整新生产合同——它只为复用原编译器而保留旧 positioning 时间。

此处是影响清单，不是已授权修改；当前站位首先存在几何阻断，不建议立即开展生产接入、Native 或 C3。

## 9. 未决事项与建议

可保留的成果是精确域构造、原站位受限方向证据，以及 N9 控制方案对合格运动学终点的完整模型结果。下一步建议由 GPT 审阅后，优先围绕已经定位的 link_3–Scanner、AGV–link_2 两组原包围体，区分模型几何限制与保守包围体未分离；必要时有限评估不同构型/局部站位，继续固定真实 goal、安装与原约束，不能先放宽几何判据再称通过。

本轮没有全局不可达证明，也没有全场景可执行证明。若未来采用不同构型或站位，应先核对原场景条件，再以对应输入重算控制全段和资源；新运输后的 actual/previous 差异、驱动双目标、动力学、接触、Camera fresh RGBA、Capture/Complete 与关闭仍须获授权 Native 验证。

停止在本报告与导航交付，等待 GPT 审阅。不自动增加候选搜索、生产站位、门控、正式 mask 或 Native 运行。

## 10. 复现与保护核对

本机解释器 `C:\isaacenvs\isaac45_harl\python.exe`；项目根运行：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n10_endpoint_domain/repro/analyze_n10.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n10_endpoint_domain/repro/run_n10.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n10_endpoint_domain/repro/scene_and_budget.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n10_endpoint_domain/repro/verify_traces.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n10_endpoint_domain/repro/finalize_n10.py'
```

CPU context 阻止 native 模块导入；无 App/getter/Physics。复现依赖本机 D9/D8/G7 原始证据，`logs/scan_assignment` 按已有规则忽略，不能声称 fresh checkout 包含它们。首次四个分析命令会重写本轮自己的结果，不覆盖 N7/N8/N9。

本轮新增：本主报告及 D10 一次性脚本、边界/候选 JSON、两份约 1.9 MB 压缩 CPU trace、场景/预算/复核结果。修改已有文件仅 TASK_PROGRESS.md、REPORT_INDEX.md 的新入口；旧正文通过字节 hash 保留。未复制完整 raw、未生成无关快照或 ZIP。结束检查：238 项冻结输入未改，N7/N8/N9 必要历史与已有其他工作未改；HEAD/branch/index 不变；工作树 94→95 项仅多本报告；脚本 AST、当前文档链接与 `git diff --check`/cached check 通过。详细实际结果记录于 D10/preservation_check.json。

## 辅助证据对应

| 结论/检查 | 本机文件（根相对路径约定见第2节） | 定位 | 用途及限制 |
|---|---|---|---|
| 原始模型、N7 actual/previous/goal | D9/candidates.json；D8/selected_records.json | robots/source/controller/base/goal | 原站位真实输入，非新站位实测 |
| 精确域、九候选复算、有限站位 | D10/analyze_n10.py；D10/endpoint_analysis.json | domain/selftests、original_station_candidates、geometry、selected_station | CPU，非全局可达或碰撞证明 |
| 完整理想模型递推 | D10/run_n10.py；D10/prototype_results.json；D10/r0_preferred.npz、r1_preferred.npz | runs/peaks/reached，trace/columns | 控制与位姿层完整；无 Native |
| 逐步域/递推/稳定复核 | D10/verify_traces.py；D10/trace_checks.json | represented_domain、stable_samples、full_scene_pass | full_scene_pass=false 明确保留 |
| 原路线、场景阻断、预算 | D10/scene_and_budget.py；D10/scene_and_budget.json | bounded_refs、routes、snapshots/collision_failure、budget | 原函数有限模型快照，无 swept/contact 证明 |
| 原始路线输入引用 | G7/repro/initial_route_refs.json；G7/attempt_01/probe_trace.jsonl | seq431/472/474，byte_start/end | 原 raw 不修改、不全量重审 |
| 生产实现依据 | scripts/environments/_cr12_pose_control.py、_cr12_task_station_planar_contract.py、_cr12_layout_b_scenario.py、_cr12_mounted_transfer_scene.py、_cr12_collision_refinement.py | command/monitor、compile_trajectory、budget、geometry/refinement | 只读、原限制不变 |
| 历史与工作区保护 | D10/baseline.json；D10/finalize_n10.py；D10/preservation_check.json | history/frozen/status/trace_checks | Git 只读，旧导航字节保留 |
