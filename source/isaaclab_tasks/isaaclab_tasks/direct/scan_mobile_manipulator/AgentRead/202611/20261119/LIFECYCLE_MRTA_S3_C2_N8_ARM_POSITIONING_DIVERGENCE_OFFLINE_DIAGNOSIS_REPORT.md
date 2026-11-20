# S3-C2-N8 — 机械臂定位 DIVERGENCE 定点离线归因

状态：**离线归因完成，AWAITING_GPT_REVIEW**。现有证据最支持：**时间推进的Scanner参考与实际命令生成律之间形成持续跟踪滞后；误差主要已存在于下发关节命令对应的位姿中**。当前控制器逐步计算DLS修正，但将修正乘以 `2×DT=1/60` 累加到上一条命令，没有参考速度前馈；这不是每步将IK解直接下发，也不是限速器截断导致的滞后。

r1/local372：原生Scanner距参考 **31.812534 mm**；同一反馈基座下，已下发命令FK距参考 **38.390194 mm**，命令FK与实际关节FK相差 **6.579012 mm**，实际关节FK与原生Scanner仅差 **0.001007 mm**。本步DLS候选FK距其求解参考仅 **0.136160 mm**。向量核对显示原生关节相对命令的偏差在主要平移方向上抵消了一部分参考误差，而非造成全部31.8 mm。不能把这些标量直接相加，也不作“贡献百分比”。

这支持对当前参考/命令衔接合同进行最小修正设计，不证明某个尚未实施的控制方案必然通过。终点IK还存在独立残差，不能宣称r1最终任务可达或不可达。App=0，Physics新增=0，原生getter调用=0，生产代码/配置/测试预期修改=0，训练/optimizer/checkpoint操作=0，Git写操作=0。

## 1. 范围、身份及证据

依据 [N7正式报告](LIFECYCLE_MRTA_S3_C2_N7_LAYOUT_B_FIRST_REQUEST_NATIVE_RETEST_REPORT.md)、当前AGENTS/TASK_PROGRESS/REPORT_INDEX，以及N7冻结输入和实际记录。本轮只解释N7已有的机械臂定位前缀，不处理Camera release实现、关闭管理或C3。

以下路径相对项目根 `E:\Project\IsaacLab_HARL`：

- `G7=logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_n7_layout_b`。
- `D8=logs/scan_assignment/20261119_s3_c2_n8_arm_diagnosis/repro`。
- `ENV=scripts/environments`，`AR=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead`。

起始branch=main，HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，index为空，工作树92条；既有未提交开发内容保留。当前238个N7注册源码输入哈希一致，无需选择另一历史实现。FK实际使用 `assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf`（相对任务模块），SHA256=`7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9`，与N7 preflight资产身份一致。

先使用G7已有 `failure_window_refs.json`、`failure_analysis.json`、`observation_arm_refs.json`、`n7_evidence.json`、`preparation_identity.json`、probe/preflight/command结果。为补充中段和命令输入，仅在raw定位区间byte `[917000000,1300800000)` 搜索指定事件文本，再按local_step解析所需行；source按已有journal_sequence二分定位原行。最终选取390行：proposal/commit/feedback各46、readback/target_return各92、原生source64、transfer/arm_started各2。没有重新全量JSON解码、语义重放或建立全量索引。

N7 raw SHA仍为 `25ce437a4a5214af1e55921338bcc3eb323de5bfd5c894cd618bef4cbe87cf8c`；最终保护检查的流式哈希不等于再次解码或审阅。N7原monitor=null、首错、报告及独立审阅全部保留。

## 2. 真实控制架构与时序

| 环节 | 本次实际实现与数据含义 | 直接源码 |
|---|---|---|
| 定位接管 | Physics1025；r0/r1均为request_index0、task0/1、segment ARM，命令初始generation0。继承原控制器initial/previous/limits，不将previous强制改成到站actual q | `_cr12_multi_robot_runtime.py::_begin_arm`；`_cr12_arm_positioning_session.py::__init__` |
| 终点IK | 到站actual q为q0，actual AGV世界位姿为固定base；对Scanner最终world goal，两个seed仅joint3偏移±.001 rad，bounded least_squares各求一次。选距离q0较近的解q1，不按最小残差选择 | `_cr12_demo_reference.py::TaskJointArcReference.__init__` |
| 每步参考 | `u=min(t/20,1)`，`h=10u³−15u⁴+6u⁵`；q_ref=q0+h(q1−q0)，再由FK及T_ES得到世界Scanner位姿；位置与旋转均由该关节曲线FK产生，不是笛卡尔直线/Slerp。u=1时直接返回最终goal | 同文件 `reference` |
| 每步DLS | 输入当前原生q、AGV/link_6、COM、Jacobian和下一间隔参考；在actual base中比较EE位姿，使用六臂列Jacobian与λ=.01，单次 `delta=Jᵀ(JJᵀ+λ²I)⁻¹e`，返回 `q_ik=q_actual+delta`。这是差分修正候选，不是收敛IK解 | `_cr12_task_station_planar_handoff.py::numpy_dls_actual` |
| 下发命令 | `q_cmd=f32(q_previous+2×DT×(q_ik−q_actual))`；`dq_cmd=f32((q_cmd−q_previous)/DT)`。并非q_ref或q_ik直接下发；dq_cmd是已量化位置命令差分，不是参考轨迹导数 | `_cr12_pose_control.py::CommandIntegrator.propose` |
| 原生写入与commit | position后velocity两端口各一次，分别为 `set_dof_position_targets`、`set_dof_velocity_targets`；同边界get-target readback精确匹配后commit，生成pending | `_cr12_arm_positioning_adapter.py::_submit_arm_command`；session `committed` |
| 下一Physics反馈 | `pending.clock+1`才消费该命令；observe的local_n与proposal相同，用同一 `reference(local_n×DT)`；从该次原生link_6生成Scanner并监测 | `_cr12_multi_robot_control.py::prepare/observe` |

终点IK和每步DLS是两种不同角色。中间q_dls与终点q1或q_ref关节值不同，本身不构成IK错误；应将q_dls的FK与它本次求解的参考比较。以下已按此实施。

本次23个选定local_step为1、2、30、60、120、180、240、300、340、359–372；两机逐一同local_step对齐。命令n在Physics `1024+n` 的已完成边界提出、写入并commit，反馈在Physics `1025+n`。例如最后命令372在1396下发，1397反馈使用它，未拿尚未施加的373号命令比较。

原生callback DT为0.008333333767950535 s，控制/参考DT为1/120 s。local372对应参考3.1 s、实际累计3.100000161677599 s，差约0.162 μs；该差异按原时钟合同保留。所有46组proposal→commit→feedback的source digest、command/generation、pending、reference及两种实际readback核对一致。

### 表达与模型

T_AB表示B在A中；计算使用世界坐标齐次矩阵，原pose四元数转换为WXYZ约定、姿态误差取最短角。六关节为joint_1…joint_6，均revolute，q为rad、dq为rad/s；本次实际native列映射为[0,1,2,3,4,5]，未做角度绕回以掩盖差值。读取native float32值后提升到float64；命令经float32量化。

`T_WS=T_WE×T_ES`，`T_ES`来自原 `_cr12_pose_control.py`：绕局部Z旋转3π/4，无平移；`ee_from_scanner`使用其逆。Scanner与实际Camera的安装映射未改；本轮控制/监测目标是已注册的内部Scanner目标，不把Scanner当Camera改写。参考固定base来自Physics1025的实际AGV；DLS采用各步actual base；实际q的FK与原生Scanner比较时采用同一反馈actual base，未用配置站位冒充实测。

## 3. 原始、CPU派生与缺失字段

| 来源 | 本轮使用内容 | 限制 |
|---|---|---|
| A 原始记录 | arm_started中的q0/q1/base/goal、两seed solver诊断；proposal中的reference/q_ik/DLS/J/raw_delta/q_cmd/dq_cmd；commit前后controller与target readbacks；source中的q/dq/AGV/link_6/COM/J；feedback中的scanner/monitor；request与source关联 | 390条选定行均保存sequence、byte与原行SHA；不代表重放全部372步 |
| B 原CPU函数 | 原URDF FK、make_reference、numpy_dls_actual、CommandIntegrator.propose、pose_error；dq_ref为已知五次时间律解析导数；一致坐标下误差向量及旋转复合 | 为本轮离线派生，不冒充native测量。积分器副本previous/generation从同笔commit前状态恢复，不推进全轨迹 |
| C 未恢复/不可宣称 | 新控制律下闭环响应、后续20–26s执行、最终Capture、全部Pair可达性；关节小偏差的力矩/接触/重力等动力学归因 | 当前数据足够定位主误差所在环节，无需为这些未知启动App或新观测框架 |

两次终点求解复算的q1与原记录一致；46组参考、q_ik、DLS Jacobian、raw_delta、q_cmd、dq_cmd最大数值差均为0。重建命令与commit实际readback一致；反馈Scanner由同笔link_6复算精确一致。已有monitor的误差与原pose_error复算一致；r1末笔monitor仍是null，只有N8派生结果保存其31.812534 mm / 0.001893486 rad。

## 4. 同local_step的误差增长

下表全部为位置误差，单位mm；“命令→参考”为反馈actual base下FK(q_cmd)对该笔reference，“DLS→参考”使用该笔proposal actual base及原DLS候选。两者不混成严格同刻分解。

| local_step / Physics反馈 | r0实际→参考 | r1实际→参考 | r0命令→参考 | r1命令→参考 | r1 DLS→参考 |
|---|---:|---:|---:|---:|---:|
| 1 / 1026 | 0.000497 | 0.000808 | 2.873576 | 2.872468 | 0.000443 |
| 60 / 1085 | 0.389866 | 0.423930 | 3.254942 | 3.283897 | 0.000498 |
| 120 / 1145 | 2.374150 | 2.563185 | 5.212087 | 5.399717 | 0.001515 |
| 180 / 1205 | 6.267740 | 6.770138 | 9.257963 | 9.773124 | 0.004050 |
| 240 / 1265 | 11.919889 | 12.918389 | 15.440545 | 16.443049 | 0.020485 |
| 300 / 1325 | 19.091210 | 20.725702 | 23.666213 | 25.265208 | 0.052642 |
| 340 / 1365 | 24.563103 | 26.681414 | 30.193165 | 32.238407 | 0.090806 |
| 360 / 1385 | 27.464767 | 29.857142 | 33.748230 | 36.026046 | 0.117494 |
| 361 / 1386 | 27.613896 | 30.017515 | 33.932020 | 36.220452 | 0.119033 |
| 372 / 1397 | 29.256115 | 31.812534 | 35.970473 | 38.390194 | 0.136160 |

r1 local361–372全部12笔连续位置误差>.03m，姿态误差仍远低于5°；前11笔原count1–11，最后原异常支持第12笔，未回填monitor。r0同段也有类似增长，但末笔29.256115 mm、2.16706°、count0，不能因共享停止而给r0补记独立DIVERGENCE，也不能认定r0后续必然通过。

两机q_cmd相对actual的初始偏差最大约.002119 rad，来自继承运输阶段previous与到站actual q不同。local1时命令FK约2.873 mm偏离参考，而actual几乎与参考重合。初始偏差存在且被保留，但其规模与后续持续增长不同，不能单独解释末端31.8 mm，也不能未经设计强制回零/重锚。

## 5. 分环节定量判断

### 5.1 终点IK不等于每步参考实现

原两seed均报告solver_success=true、ftol终止，但选中终点FK相对最终goal：r0位置64.294073 mm、姿态.076551749 rad；r1位置32.635293 mm、姿态.038024792 rad。两机q1的joint5均约−3.0343 rad，处于求解器下界（硬限位+.02）；选择索引r0=0、r1=1。原记录明确这些只是diagnostic_only，并无新增模型残差准入。

因此不能将solver_success解释为目标精确实现；也不能将局部两seed残差当成全局不可达证明。本次3.1s参考是q0→q1五次曲线的FK，不是最终goal，已精确复原；其DLS候选误差分别仅0.263097 mm（r0）和0.136160 mm（r1），明显小于实际29–32 mm。终点残差不是本次30mm监测所直接比较的量。

源码在20s直接切换到goal，而20s左极限为FK(q1)，故残差还意味着潜在终点参考不连续；这是由函数和已保存q1支持的后续风险，不是本次已经发生的事件。本轮不更换seed、不增加IK门槛、不修改目标。

### 5.2 命令形成：固定比例积分，无运行时clip

原实现对每步DLS修正 `delta=q_ik−q_actual` 乘以1/60，累加到previous。它是既定反馈增益2 s⁻¹对应的命令律；不能把该乘法称为“限幅了98%”或擅自删除。参考按20s时间律独立推进，命令中没有q_ref速度前馈。记录中不存在限制前/限制后clip分支，只有不满足就拒绝的检查。

| 选定23点每机的最大值 | r0 | r1 | 原界限 |
|---|---:|---:|---:|
| DLS raw_delta绝对值(rad) | .034200735 | .025408188 | .035，超限拒绝 |
| 相邻下发位置步长(rad) | .000570010 | .000423469 | .00125 |
| dq_cmd绝对值(rad/s) | .068401247 | .050816238 | .15 |
| q_cmd−本步下发前actual q绝对值(rad) | .003181033 | .003213600 | .035 |
| actual dq绝对值(rad/s) | .068657503 | .053669352 | .25 |

选点q_ik离硬限位至少2.925902 rad（r0）/2.888809 rad（r1），无初始anchor box；最大位置量化误差分别1.862e−9/1.727e−9 rad。当前数据不支持限位/限幅/限速器饱和为本次主因；未把选点统计扩大为全程新审阅。r0 raw_delta接近原界限是事实，不预测未发生的后续失败。

### 5.3 已下发命令与原生关节

以下是r1/local372，反馈1397对已在1396提交的372号命令；q_ref/dq_ref仅为参考生成曲线的模型值，不冒充命令。

| 关节 | q_ref(rad) | q_cmd(rad) | actual q(rad) | actual−cmd(rad) | dq_ref(rad/s) | dq_cmd(rad/s) | actual dq(rad/s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| joint1 | −.001870 | −.002007 | −.001865 | .000143 | −.001695 | −.001779 | −.002152 |
| joint2 | .068491 | .050983 | .053784 | .002801 | .059769 | .049881 | .053669 |
| joint3 | .023255 | −.003551 | −.000338 | .003213 | .018651 | −.001277 | −.000727 |
| joint4 | .009933 | .008160 | .009293 | .001134 | .009014 | .007604 | .009924 |
| joint5 | −.086199 | −.048994 | −.046784 | .002210 | −.078135 | −.050816 | −.050909 |
| joint6 | −.010883 | −.008767 | −.008803 | −.000036 | −.009550 | −.008759 | −.008267 |

r0末笔actual−cmd为 `[.000423497,.002665250,.003590964,.001462866,.002152693,−.000156697]` rad；actual dq−dq_cmd为 `[−.000032359,.002735123,.001962893,.002881303,−.000256255,−.000292931]` rad/s。r1对应速度差为 `[−.000373700,.003788758,.000550515,.002320351,−.000093017,.000492023]` rad/s。

非零关节跟踪差是实际现象，但实际q与q_ref不要求处于同一关节分支；关节符号差异不能直接诊断IK失败。所有位置/速度readback与proposal精确匹配，因此没有证据指向下发被改写、错列或未commit。当前主要任务空间误差在命令FK中已经存在，未进一步展开驱动调参或将毫弧度偏差归因于某一动力学因素。

### 5.4 FK、坐标、DLS及向量复合

46个选点中actual-q FK与同笔原生Scanner最大位置差：r0 0.001787 mm、r1 0.001393 mm；最大姿态差分别9.749e−7、7.427e−7 rad。参考冻结base与各反馈base最大位置漂移约0.001455/0.001504 mm；用冻结base替代actual base对FK位置的最大影响约0.005273/0.002939 mm。这些量级明显削弱“世界/基座转换或挂载错位造成30mm”的解释。

r1末笔Jacobian最小奇异值约.0005634，r0约.0092385（此矩阵混合线速度与角速度行，不把奇异值当统一物理单位的可达性指标）。DLS阻尼会影响修正方向/关节分支，但将本步q_dls送入同模型FK后仅剩.136/.263 mm位置差；数据不支持把本次31.8mm主要解释为DLS无法表示当前中间参考。未据此取消阻尼或宣称全路径可达。

严格平移复合使用同一反馈base：设R为参考、C为命令FK、F为actual-q FK、A为原生Scanner，则 `p_R−p_A=(p_R−p_C)+(p_C−p_F)+(p_F−p_A)`。r1末笔世界坐标向量，单位mm：

| 向量 | x | y | z |
|---|---:|---:|---:|
| reference−command FK | 38.306015 | −.115607 | −2.538276 |
| command FK−actual FK | −6.572426 | .005745 | .294257 |
| actual FK−native | −.000425 | −.000029 | .000913 |
| reference−native | 31.733165 | −.109891 | −2.243106 |

向量恒等式在数值精度内成立。第二项主要抵消第一项；这是“命令阶段已有主误差”的直接证据。r0也呈相同抵消方向（主要x分量−35.866399+6.709878−.000933 mm），不强求两机曲线相同。

姿态按 `(R_R R_Cᵀ)(R_C R_Fᵀ)(R_F R_Aᵀ)=R_R R_Aᵀ` 复合验证，不加旋转角标量。r1末笔命令→参考角.007128481 rad、actualFK→命令角.008317262 rad，组合后的原生→参考仅.001893486 rad；r0分别.040561491、.008583255与.037822386 rad。角误差的大小也不能作标量贡献分摊。

## 6. 归因强度、未决项及最小建议

| 解释 | 当前证据结论 |
|---|---|
| 固定增益反馈命令滞后于持续前进的参考 | **最受支持**：命令FK误差随时间增长；DLS候选可大幅接近当步参考，但仅以1/60修正累加到previous；实际速度与命令速度接近，误差在下发前已存在 |
| 限速/限幅截断，单位或command/feedback错位 | **选定区段中排除**：无clip实现、数值未触发对应拒绝条件、readback精确匹配、下一Physics反馈绑定成立 |
| actual-q FK模型、base或Scanner转换错位 | **明显削弱**：同刻FK与原生Scanner为微米级一致，base漂移不足以解释毫米至厘米级误差 |
| 原生驱动完全跟不上命令是主因 | **明显削弱**：命令FK比实际还远离参考；原生偏差主要抵消部分误差。小幅关节跟踪差的动力学原因未归因 |
| 最终IK成功，或最终目标不可达 | **两者均不能宣称**：solver_success伴随32/64mm残差，只有两个局部seed；与本次中间参考首错分开 |
| 单独改变增益、加前馈、改参考时钟即可闭环 | **未验证**：没有新控制律的闭环反事实或后续Native证据，不从本轮数据宣布修复通过 |

当前30mm/12笔检查反映了**真实Scanner相对当前参考的差异**，不是虚假的数值异常；更具体地，主差异已在参考与实际下发命令之间形成。监测是否应约束这条参考，取决于它被定义为必须跟踪的执行轨迹，还是仅作为引导。现有实现对它设置了跟踪停止判据，却没有确保命令能按相同时间律贴合；因此不能仅凭“原合同”证明该组合适用，也不能据此直接删掉检查。

**最小后续修正方向（本轮未实施）：**优先在 `_cr12_demo_reference.py` 与 `_cr12_multi_robot_control.py::prepare` / `_cr12_pose_control.py::CommandIntegrator.propose` 的交界明确“参考运动”与“误差校正”的职责。如果保留该参考为执行轨迹，评估将其已知参考运动增量/速度与DLS反馈校正一致地形成命令，避免当前只有误差校正、参考时钟独立前进。按明确profile限定修改，保持共享消费者一致；不直接将未验证q_ik全量下发，也不只把增益调大。此建议需另轮设计审阅，当前没有承诺具体公式或收益。

若研究语义仅要求最终扫描稳定，而不要求该中间模型曲线，则可另行审阅参考/监测合同的职责；这属于判据语义变化，不能在当前轮将30mm检查迁移到命令轨迹来规避原失败。无论选择哪条方案，保留原actual world目标到位、稳定/保持、关节/命令限制、来源/时序/几何和fresh RGBA/OFF/Authority/退役保障。终点IK残差及20s切换问题须独立说明，不自动追加模型残差硬门槛。

最小针对性CPU验证建议：复用本轮同源选点，先验证新参考运动与命令的单位、时序及位置/速度一致性，并检查原边界限制；再在明确标记的理想执行模型中验证所选参考的跟踪一致性及终点连续性，不能把该模型结果写成原生闭环通过。无需重跑全部55项或831槽。若下一轮专门追究微小关节偏差，再按已知序列补取相同边界的驱动/力矩/接触资料；当前主归因不依赖这些未取得的字段。本轮不启动App补证。

## 7. 实际执行、引用及历史保护

本轮解释器 `C:\isaacenvs\isaac45_harl\python.exe`，工作目录项目根。实际离线命令：

```powershell
& C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B logs/scan_assignment/20261119_s3_c2_n8_arm_diagnosis/repro/extract_n8.py
& C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B logs/scan_assignment/20261119_s3_c2_n8_arm_diagnosis/repro/analyze_n8.py
& C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B logs/scan_assignment/20261119_s3_c2_n8_arm_diagnosis/repro/finalize_n8.py
```

原CPU入口 `cpu_context()` 禁止native模块导入；分析未导入SimulationApp/AppLauncher、未调用任何原生getter。提取器开发中修正了嵌套journal_sequence识别与长行二分边界，停止过一个本轮离线提取进程；未影响或重新运行N7 Native。最终数据来自上述390条原行，分析无失败断言。

关键原记录（其余精确byte/行SHA均在selected_records与analysis.refs）：

| 时点 | r0 sequence | r1 sequence |
|---|---:|---:|
| 首命令proposal/commit | 181104 / 181132 | 181109 / 181149 |
| 首反馈local1 | 181313 | 181315 |
| 末命令proposal/commit | 259575 / 259596 | 259577 / 259613 |
| 末反馈local372 | 259780 | 259782 |
| 末反馈实际source | 259743 | 259744 |

r1末反馈byte `[1300664819,1300672240)`，原行SHA256=`df5ad1f790150dabc37121757926e8466d78b8d9d6d23fd407a9e04b202f87e0`；这是单行hash，与N7独立审阅的累计prefix hash是不同对象。

最终保护检查：HEAD/branch/index不变，工作树92→93（新增本报告）；相对本轮baseline仅两导航增加N8前缀，其余既有文件不变；导航旧正文按字节保留。N7目录内39个JSON/JSONL/Python证据文件（含raw）哈希不变，N7报告未改，238个冻结输入一致。`git diff --check` / `git diff --cached --check`通过；390条选定原行byte/hash核对通过。具体记录见 `D8/preservation_check.json`。

N7历史仍是Physics1397 r1首错、r0无独立同类首错、r2运输中，116完整槽+两个未成槽interval，无第117槽、Capture/Complete0、未到H/无ACK。整体verified=false、业务子审阅通过、Camera release未执行、原生关闭未确认，不改写为PASS。N8没有补写其他阶段报告。

## 8. 辅助证据

| 项目 | 文件 | 作用及限制 |
|---|---|---|
| 初始身份与保护 | `D8/baseline.json` | Git只读状态、既有文件/N7证据SHA、当前238输入对照 |
| 定点原记录 | `D8/extract_n8.py`、`D8/selected_records.json` | 390行精确sequence/byte/行SHA；A类原始证据副本，不是全量索引 |
| 原函数复算 | `D8/analyze_n8.py`、`D8/analysis.json` | 46组对齐比较、终点复算、每关节量、误差向量与旋转复合；B类CPU派生 |
| N7原事实 | `G7/repro/n7_evidence.json`、`G7/attempt_01/m2_independent_review.json` | 沿用原结论，不重新全流审阅或提升通过级别 |
| 最终收尾 | `D8/finalize_n8.py`、`D8/preservation_check.json` | 导航前缀、源码/历史保护、实际新增文件范围与diff检查 |

以上logs证据仅本机可取，受现有Git忽略规则控制；未改变忽略规则或提交大日志。本轮结束，等待GPT审阅，不自动实施修正、Native复验或C3。
