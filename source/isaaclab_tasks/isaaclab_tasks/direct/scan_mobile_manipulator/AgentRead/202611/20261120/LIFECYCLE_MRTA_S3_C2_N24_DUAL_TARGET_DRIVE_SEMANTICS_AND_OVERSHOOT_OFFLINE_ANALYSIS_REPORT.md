# S3-C2-N24：CR12 双目标驱动语义与 joint_3 超前离线分析

日期：2026-11-20（Asia/Shanghai）。工作区：`E:\Project\IsaacLab_HARL`。**离线分析完成，主分类 C：配置、单位与目标时序一致，物理超前原因仍 UNKNOWN。输出限制属于未证实的 B 类候选解释。停止等待 GPT 独立审阅。**

## 1. 结论、范围与历史起点

| 问题 | 本轮结论 |
|---|---|
| angular force / 双目标 | N21 实际 composed Stage 为 angular force；正的 Kp、Kd 同时对 position 与 velocity 目标起作用，不是互斥控制模式 |
| 单位 | 配置 rad 系增益 → Stage 每 degree 增益 → N21 Native rad 系读回一致；Kp/Kd 均转换，maxVelocity 反向转换，target 直接走 Tensor rad / rad/s |
| 软件错误 | 未发现本次检查范围内的单位、符号、六目标映射或配置消费错误；没有可据此实施的修正 |
| r1 误差 | e_q 早于后段 dq 快升已为负；e_v 在3800负、3900微正，3950至4018已保存样本均负且扩大 |
| 实际饱和 | UNKNOWN；没有独立 drive torque、饱和标志或分项约束冲量。−100.963 Nm 是边界需求代理 |
| 跨步差异 | N22 的位置／速度各自独立表达一致性保留；dq与位置差分分离不能由代理需求唯一解释 |
| 下一步 | 优先设计单台真实 mounted CR12、原驱动、有限722步以内的自然起点短输入实验；本轮未实施 |

保留 [N21](LIFECYCLE_MRTA_S3_C2_N21_JOINT_TARGET_READBACK_AND_NATIVE_DYNAMICS_OBSERVATION_REPORT.md)、[N22](LIFECYCLE_MRTA_S3_C2_N22_JOINT_STATE_CONSISTENCY_AND_DIAGNOSTIC_REPAIR_REPORT.md)、[N23](LIFECYCLE_MRTA_S3_C2_N23_NATIVE_SYNC_INTERFACE_AUDIT_AND_PASSIVE_OBSERVATION_PREPARATION_REPORT.md) 已成立的事实。N21 Physics4018 的 r1/t29 previous3=0.4552813470363617、actual3=0.49079012870788574、拒绝候选差=−0.03536039196550983 rad；r0候选未提交。原0.035 rad规则不改。N21仍为334完整D12+8 partial、三首请求0/3、任务0/50，不构成C2闭环。

本轮只新增报告、两处导航前缀及本机离线材料；生产代码、资产、依赖、控制和参数修改均0。App=0、Physics=0、新Camera=0、训练=0、optimizer=0、checkpoint=0、Git写=0、约束净增量=0。N18复用、N20审阅与有限Probe收尾、N22诊断v2、Lifecycle/Resolver/Assignment/D12/Reward/Collector/HAPPO接口保持。

## 2. 证据等级、版本与读取范围

本文分开使用：**A** 当前安装源码／schema明确内容；**B** 匹配版本官方说明；**C** 其他版本官方一般机制；**D** 本轮据实际数据提出的推断；**E** Native内部未知。另用 **R** 标当前项目源码、**H** 标历史实测，避免把这两类原始证据混入D推断。A/B不代表本轮运行。数值表的“历史Native”只属于N21/N19，不属于N24新Physics。

本机包metadata为Isaac Sim / core 4.5.0.0；Physics Tensor、PhysX Tensor及PhysX schema扩展为106.5.7。安装文件前缀 `P=C:\isaacenvs\isaac45_harl\Lib\site-packages\isaacsim`。身份sha256保存在 `drive_analysis.json.source_identities`；N23安装Tensor文件身份与当前核对一致。当前核心控制、authoring、URDF、根USD与N21 preflight所绑定字节一致；未被N21 preflight绑定的高层Articulation和schema只称当前安装证据，不声称其历史DLL实现已逐字确认。

| 证据 | 内容与定位 | 等级／限制 |
|---|---|---|
| 安装USD schema | `P/extscache/omni.usd.libs-1.0.1+d02c707b.wx64.r.cp310/bin/usd/usdPhysics/resources/generatedSchema.usda:892–939` | A；drive是隐式、force-limited的阻尼弹簧，双目标公式；angular target为degree、degree/s，maxForce为力矩量纲 |
| 安装PhysX schema | `P/extsPhysics/omni.usd.schema.physx/plugins/PhysxSchema/resources/generatedSchema.usda:1239–1285` | A；armature角向单位kg·m²；friction无量纲；maxJointVelocity为deg/s，求解器施加关节空间冲量约束速度 |
| 安装高层Articulation | `P/exts/isaacsim.core.prims/isaacsim/core/prims/impl/articulation.py:2965,3076–3098,3211–3219,3236` | A；USD路径Kp/Kd均乘π/180，读回乘180/π；明确隐式PD。本生产Tensor链不再调用该高层转换 |
| 安装Tensor包装 | `P/extsPhysics/omni.physics.tensors/omni/physics/tensors/impl/api.py:807,833,859,911,1379,1408,1530,1563,1645,1674` | A；参数getter委派backend，maxForces指drive输出；目标setter只转float32/uint32并委派，无角度转换，且不是状态setter |
| 4.5官方API检索摘要 | [Isaac Sim 4.5 Core Prims](https://docs.isaacsim.omniverse.nvidia.com/4.5.0/py/source/extensions/isaacsim.core.prims/docs/index.html?highlight=UsdGeom%2520Xformable) | B有限：检索摘要写明implicit PD；直接open返回404。不将缺失网页正文作额外保证，主要依据安装同名源码 |
| PhysX 5.4.1机制 | [Articulation Joint Drives](https://nvidia-omniverse.github.io/PhysX/physx/5.4.1/docs/Articulations.html#articulation-joint-drives) | C；未证明该SDK版本与本机插件一一对应。文档描述末时间步隐式约束、rad系单位、force/impulse SDK flag和耦合约束，不把其详细顺序当本机已测事实 |

106.5官方schema网页请求返回403；不以107/110文档补写成106.5的执行保证。另有一个文档层面的细节：安装USD schema的angular damping单位字符串写成 `mass*distance²/second/second/degrees`，与其velocity-error公式量纲不自洽。按该公式、installed Kd换算及Native166读回，本文使用 **Nm·s/rad / Nm·s/degree**；这属于schema说明文字的量纲问题，不是发现生产Kd换算错误，不改安装依赖。

主要输入为N22 `state_inputs.json` / `state_analysis.json`、N21 `tracking_analysis.json`、N20 `physical_summary.json`。N21 compact `probe_result.json` 中本轮所需初始化参数未保留，故另做一次原raw前缀提取：**[0,5205689) bytes**，上限8MiB，遇Physics2停止；Stage事件seq10、三机初始化参数seq42/76/110。保存仅约106KB的关节／articulation／设置字段投影及byte引用，不保存整场景mesh。未扫描后续4GB，未全文hash／review／解码raw。N20的读回明确来自N19，本轮另取得的是已有N21日志，不是新Native。

## 3. 实际生产消费链、参数和单位

### 3.1 从导入资产到提交

`rokea_cr12_7DOF.urdf → derived/fixed_lift0_v1/cr12_fixed_lift0.urdf → 已导入cr12_fixed_lift0.usd → author_mounted_instance → composed Stage → _read_parameters → MultiRobotArmSession / writer → Tensor targets`。

源／派生URDF保留六转动关节rad限位；URDF的joint_3 effort=300、velocity=3.1415926、dynamics damping=0.7不能当作当前drive值。[prepare_cr12_fixed_asset.py](../../../../../../../../scripts/environments/prepare_cr12_fixed_asset.py):357–383 的 ApprovedCr12Converter 使用 force / position、显式六关节增益；现有 `usd/config.yaml` 记录同一选择。`target_type=position` 是导入配置，不会使后续非零velocity target失效。原fix_base导入资产在mounted拓扑中解除旧world joint、接现有carrier；不得在隔离实验中悄悄改成固定世界基座。

[_cr12_mounted_transfer_scene.py](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py):53–75 的 `selected_configuration` 实际消费20261012 attempt_02的baseline选择，核对当前 `rokea_cr12.py` 数组及历史preflight配置hash；不是仅直接读URDF。:197–201 对每个joint author force、两增益×π/180、effort不变、velocity×180/π。[_cr12_multi_robot_scene.py](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py):27–38逐个实例调用同一author函数，没有r0/r1专属增益。N21实际Stage seq10确认对应属性。

[_cr12_mounted_numpy_adapter.py](../../../../../../../../scripts/environments/_cr12_mounted_numpy_adapter.py):544,562–602在初始化时从实际NumPy articulation getter读取并按六关节名顺序核对。N21 Physics1参数事件：r0 seq42 byte4266874–4270532；r1 seq76 byte4296741–4300399；r2 seq110 byte4326618–4330277。三机完全一致，也与N20保存的N19初始化读回一致。**没有3800–4018的Kp/Kd/maxForce运行期参数读回**；源码没有该链的运行期参数setter，不等于获得逐步参数观测。

实际受控分支是 [_cr12_multi_robot_control.py](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py):166 → [_cr12_reselected_control.py](../../../../../../../../scripts/environments/_cr12_reselected_control.py):101–113；不能用base session的另一条`CommandIntegrator.propose`分支冒充此运行公式。当前位置参考修正加feedforward后，先量化q为float32，再以相邻量化q差除`DT=1/120`，最后量化dq。[_cr12_arm_positioning_adapter.py](../../../../../../../../scripts/environments/_cr12_arm_positioning_adapter.py):79–80,198–247把六列写入同一实例position/velocity target，经原始getter核对后才session commit；没有设置实际q/dq。Tensor setter无degree换算；再加一次转换会破坏已验证目标。

### 3.2 数值来源表

下表每行均为 **R-源码配置 → H-N21实测Stage → H-N21初始化Native**，其单位合同由A支持。全部六关节maxVelocity Native=0.20000000298023224 rad/s、Stage=11.459156036376953 deg/s。

| joint | 配置/Native Kp Nm/rad | 配置/Native Kd Nm·s/rad | Stage Kp Nm/deg | Stage Kd Nm·s/deg | maxForce Nm |
|---|---:|---:|---:|---:|---:|
| joint_1 | 200.0 | 20.0 | 3.490658522 | 0.349065840 | 20.0 |
| joint_2 | 4000.0 | 550.0 | 69.813171387 | 9.599310875 | 60.0 |
| joint_3 | 2000.0 | 166.0 | 34.906585693 | 2.897246599 | 30.0 |
| joint_4 | 200.0 | 12.0 | 3.490658522 | 0.209439516 | 10.0 |
| joint_5 | 1000.0 | 37.0 | 17.453292847 | 0.645771801 | 10.0 |
| joint_6 | 150.0 | 7.0 | 2.617993832 | 0.122173049 | 5.0 |

| 参数 | 声明／author来源与Stage | 历史Native与时点 | 单位／证据限制 |
|---|---|---|---|
| drive type | 每joint angular force；seq10逐实例确认 | 未额外取得Native drive-type getter | A单位、R源码／H-Stage实测；不是acceleration |
| position target | Stage初始targetPosition=0 degree | 运行期active q*见后表；实际Tensor rad读回 | H运行目标；不是当前位置 |
| velocity target | seq10未保存该attribute；安装schema默认0 degree/s | 运行期active v*非零，Tensor rad/s读回 | 默认声明与已观测运行值分开；不将缺失attr写成直接Stage读回0 |
| joint limits | URDF j2±2.9671，其余±3.0543 rad；Stage j2±170.002288818，其余±174.998489380 degree | j2±2.967099666595459，其余±3.054299831390381 rad，Physics1 | R源码／H实测。本文j3运动远离硬限位；不由此排除其他关节约束 |
| armature / friction | 未在mounted函数中追加值；配置None保留导入默认，安装schema默认均0 | 六轴均0，Physics1 | angular armature kg·m²；friction无量纲。不是把URDF damping0.7当jointFriction |
| solver | Stage TGS、articulation position8 / velocity2 | 本轮无内部iteration/substep trace | H-Stage；这两个iteration数不等于两个物理子步 |
| dt | 配置1/120s、Stage120Hz | Native相邻完成时钟0.008333333767950535s | 命令差分仍使用精确1/120；相对差约5.22e−8，不解释q差分/dq的大差异 |
| scene / gravity | metersPerUnit1、Z up、gravity9.8100004196167；GPU dynamics=true、broadphase=GPU、Asynchronous、externalForcesEveryIteration=true | H-seq10 actual设置；NumPy Tensor device−1 | CPU张量前端不等于CPU Physics；不能改写为GPU dynamics关闭 |
| articulation状态 | enabledSelfCollisions=true、sleepThreshold=0、stabilizationThreshold≈1e−5、重力启用 | seq10实际root attrs；每步内部效果未知 | 不把稳定化或接触当作已证明原因 |

joint_3示例：2000×π/180=34.90658503988659，float32 Stage为34.906585693359375；166×π/180=2.897246558310587，float32 Stage为2.8972465991973877。Native分别读回2000和166。若直接把2000写成per-degree，将产生约57.3倍关系错误；当前没有此错误。Kp、Kd均转换一次。30Nm不做角度换算。

## 4. 双目标、隐式求解与可计算量的边界

根据A级schema与安装API，当前同一angular force drive同时使用position与velocity两目标；Kp对位置误差、Kd对速度误差。Kd不只是阻尼actual dq：只有v*=0时才退化成−Kd·dq。设置非零v*并不会自动关闭位置项。

maxForce定义为drive能施加的最大输出力／力矩，不是关节总广义力、重力、接触力或其他约束的总上限。maxJointVelocity是求解器施加关节空间冲量的状态速度限制，**不是对v*的Python裁剪**；该实现另有原0.15 rad/s命令检查，二者不同。SDK层force-vs-impulse flag由C文档提及，本轮未取得该内部flag；使用已安装USD maxForce力矩合同，不推算或宣称每个迭代的实际冲量。

drive属于隐式求解（A schema与安装Articulation明确），C文档进一步说明内部约束面向步末状态迭代。边界q/dq不足以确定每个迭代的状态、有效惯量、约束耦合、drive冲量、限制是否激活及其顺序贡献。**不能把边界PD表达式当作真实PhysX输出。** 未取得匹配Native求解器函数体，也不宣称确认具体TGS子步积分／投影机制。

本轮只定义：`e_q=q*_active−q_actual`、`e_v=v*_active−dq_actual`；`P=2000e_q`、`D=166e_v`、`P+D`。标签一律 **DIAGNOSTIC_PROXY_NOT_ACTUAL_DRIVE_TORQUE**，量纲Nm；不做clip(±30)来伪造电机测量。N21 `get_dof_actuation_forces=0`是外加effort通道；projected joint force为独立的求解器广义／incoming量，均不等于独立drive输出。

## 5. 真实命令生效时间轴

边界b的source对应完成的区间(b−1,b)。计算误差使用**b−1完成setter/readback/commit的命令**；在b上新proposal须经过common geometry和两setter读回、commit，才用于下一段。表中gen为新candidate生成前当前controller generation，完整source clock、command id、六目标、来源byte、原readback packet以及当前candidate/commit状态保存在`drive_analysis.json.rows`。共34行，从原紧凑记录和连续小窗口合并，不插值缺口。

### r1/t29，joint_3

| Physics | active q* rad | active v* rad/s | actual q rad | actual dq rad/s | e_q rad | e_v rad/s | q差分 rad/s | 前边界dq rad/s |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 3800 | +0.385897547 | +0.039671659 | +0.400950611 | +0.039822683 | -0.015053064 | -0.000151023 | +0.040651558 | +0.039723840 |
| 3900 | +0.419575691 | +0.041123629 | +0.435507506 | +0.040954951 | -0.015931815 | +0.000168677 | +0.042139290 | 未保留 |
| 3950 | +0.436860830 | +0.041753054 | +0.453279257 | +0.048822008 | -0.016418427 | -0.007068954 | +0.044599769 | +0.047329798 |
| 3970 | +0.443706691 | +0.039829016 | +0.461677611 | +0.114109933 | -0.017970920 | -0.074280918 | +0.057363507 | +0.108860895 |
| 4000 | +0.452068359 | +0.025734901 | +0.480172276 | +0.198038951 | -0.028103918 | -0.172304049 | +0.076614614 | +0.197950363 |
| 4016 | +0.454976588 | +0.018793344 | +0.489702851 | +0.198513657 | -0.034726262 | -0.179720312 | +0.066171881 | +0.198479503 |
| 4017 | +0.455130309 | +0.018446445 | +0.490248680 | +0.198451146 | -0.035118371 | -0.180004701 | +0.065499541 | +0.198513657 |
| 4018 | +0.455281347 | +0.018124580 | +0.490790129 | +0.198518917 | -0.035508782 | -0.180394337 | +0.064973828 | +0.198451146 |

### r0/t0，对照

| Physics | active q* rad | active v* rad/s | actual q rad | actual dq rad/s | e_q rad | e_v rad/s | q差分 rad/s | 前边界dq rad/s |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 3800 | -0.285194814 | -0.029851198 | -0.297179759 | -0.029230941 | +0.011984944 | -0.000620257 | -0.031049250 | -0.029004496 |
| 3900 | -0.310557783 | -0.030995607 | -0.323545635 | -0.030210869 | +0.012987852 | -0.000784738 | -0.032229422 | 未保留 |
| 3950 | -0.323590457 | -0.031542778 | -0.337077737 | -0.030537307 | +0.013487279 | -0.001005471 | -0.032726525 | -0.030441049 |
| 3970 | -0.328867167 | -0.031764507 | -0.342554510 | -0.030686386 | +0.013687342 | -0.001078121 | -0.032944678 | -0.030640537 |
| 4000 | -0.336876810 | -0.032361746 | -0.350683391 | -0.010679092 | +0.013806581 | -0.021682654 | -0.032465456 | -0.011805064 |
| 4016 | -0.341221333 | -0.032805204 | -0.355025053 | +0.010127926 | +0.013803720 | -0.042933131 | -0.032751559 | +0.009011395 |
| 4017 | -0.341494828 | -0.032819510 | -0.355296582 | +0.011262800 | +0.013801754 | -0.044082309 | -0.032583473 | +0.010127926 |
| 4018 | -0.341768652 | -0.032858849 | -0.355567366 | +0.012696557 | +0.013798714 | -0.045555405 | -0.032494066 | +0.011262800 |

3900的q差分取自N21原紧凑诊断；3899的dq未保留在这些输入，标“未保留”，不以3900dq补写。其他前dq／差分复用N22相邻窗口。未保存额外目标setter精确seq的3900使用N21 `previous`命令及source target equality汇总，不伪造commit seq；active clock3899明确，来源精度限制不等于把候选当active。

| robot / boundary | source journal seq | active commit seq | active clock step / generation |
|---|---:|---:|---|
| r0 / 3800 | 767385 | 767238 | 3799 / 2740 |
| r0 / 3900 | 788533 | 紧凑记录无commit seq | 3899 / 2840 |
| r0 / 3950 | 799107 | 798960 | 3949 / 2890 |
| r0 / 3970 | 803339 | 803192 | 3969 / 2910 |
| r0 / 4000 | 809687 | 809540 | 3999 / 2940 |
| r0 / 4016 | 813069 | 812922 | 4015 / 2956 |
| r0 / 4017 | 813280 | 813133 | 4016 / 2957 |
| r0 / 4018 | 813491 | 813344 | 4017 / 2958 |
| r1 / 3800 | 767386 | 767255 | 3799 / 2775 |
| r1 / 3900 | 788534 | 紧凑记录无commit seq | 3899 / 2875 |
| r1 / 3950 | 799108 | 798977 | 3949 / 2925 |
| r1 / 3970 | 803340 | 803209 | 3969 / 2945 |
| r1 / 4000 | 809688 | 809557 | 3999 / 2975 |
| r1 / 4016 | 813070 | 812939 | 4015 / 2991 |
| r1 / 4017 | 813281 | 813150 | 4016 / 2992 |
| r1 / 4018 | 813492 | 813361 | 4017 / 2993 |

所有精确commit引用均保存原position与velocity读回，并逐关节核对等于model_q/model_dq。26条已保存commit还核对了当前生产AST速度表达式与`float32((float64(q_new32)−float64(q_prev32))/(1/120))`完全一致。无需重新调查已成立的索引／挂载，也没有重跑长控制轨迹。

4018：r1在proposal持久化之前即被原检查拒绝，r0虽有proposal但common事务未完成commit。两机active均为4017提交：r1 generation2993，r0 generation2958。r1在4017的active误差已为−0.035118371，但当时新候选向前推进后仍通过原candidate-vs-actual检查；不能把active差替代原判据而声称应该提前停止。4018的新候选拒绝事实保持。

## 6. 有符号作用、速度差异和归因

以下P/D/合计为 **DIAGNOSTIC_PROXY_NOT_ACTUAL_DRIVE_TORQUE**；右列才是另一个历史Native观测，量纲也为Nm但语义不同。

| robot / Physics | Kp×e_q | Kd×e_v | 合计代理 | Native projected joint force |
|---|---:|---:|---:|---:|
| r0 / 3800 | +23.969889 | -0.102963 | +23.866926 | +4.705090 |
| r0 / 3900 | +25.975704 | -0.130267 | +25.845438 | +4.782812 |
| r0 / 3950 | +26.974559 | -0.166908 | +26.807651 | +4.809753 |
| r0 / 3970 | +27.374685 | -0.178968 | +27.195717 | +4.826135 |
| r0 / 4000 | +27.613163 | -3.599320 | +24.013843 | +4.375989 |
| r0 / 4016 | +27.607441 | -7.126900 | +20.480541 | 未保留 |
| r0 / 4017 | +27.603507 | -7.317663 | +20.285844 | +4.043966 |
| r0 / 4018 | +27.597427 | -7.562197 | +20.035230 | 未保留 |
| r1 / 3800 | -30.106127 | -0.025070 | -30.131197 | -12.525149 |
| r1 / 3900 | -31.863630 | +0.028000 | -31.835629 | -12.801880 |
| r1 / 3950 | -32.836854 | -1.173446 | -34.010301 | -12.779039 |
| r1 / 3970 | -35.941839 | -12.330632 | -48.272472 | -12.438575 |
| r1 / 4000 | -56.207836 | -28.602472 | -84.810308 | -13.468083 |
| r1 / 4016 | -69.452524 | -29.833572 | -99.286096 | -13.759355 |
| r1 / 4017 | -70.236742 | -29.880780 | -100.117523 | 未保留 |
| r1 / 4018 | -71.017563 | -29.945460 | -100.963023 | 未保留 |

1. **e_q起点**：r1首次紧凑接管后1026样本已为−0.002116819；3800起所有保存样本为负。1026到3800未连续保留，不能声称已确定“首次开始持续为负”的精确步。后段位置超前早于3950–3970明显dq快升，不能把快升说成所有位置超前的初始原因。
2. **e_v不是从3800一直负**：3800为−0.000151023，3900为+0.000168677；3950已−0.007068954，3970为−0.074280918，4018为−0.180394337。3950以后每个保存样本负，不保证未采间隙无短暂变化；没有精确过零步。1026的e_v为正。
3. **目标方向与actual**：r1 active q*仍正向增加，v*也始终正；v*从3950的0.041753054下降至4018的0.018124580，而actual dq从0.048822008升到约0.1985。actual q持续增大，但dq并非逐步单调（4016→4017略降）。故目标正推进与当前误差的制动方向可以同时成立。
4. **r0不同组合**：3800以后e_q正、e_v负；P正而D负，合计仍正。actual q继续向负方向变化，dq在4010已转正，末端dq正但q差分负。不能把r1／r0同参视为同响应；构型、其他轴轨迹、惯性／负载和约束不同。
5. **量级比较**：r1合计代理3800约−30.13、3950−34.01、4000−84.81、4018−100.96，超过30的数值量级只提示“需要检查drive受限及耦合作用”；不能推成实际−30Nm、confirmed saturation或instability。r0合计约20–27仍小于30，同样不能证明其从未饱和。
6. **dq与q差分**：r1 4000的q差分0.076614614 vs dq0.198038951；4018为0.064973828 vs0.198518917。两者都正但量值相差明显；r0末端甚至异号。N22已经证明q/相对姿态、dq/body angular projection和辅助Jacobian关系分别一致，本轮不重复全部FK计算。command差分dt的float32差别远小于此偏差；简单把dq改成q差分将丢弃真实状态证据。
7. **0.2附近**：r1 4018 dq比配置上限低约0.001481086 rad/s。安装schema证明该速度约束存在，但没有逐步active-limit flag／冲量；“接近上限”不是“该步速度限制确定激活”。
8. **projected受力**：已保存r1值约−12.4至−13.8，符号与负代理相容；r0约+4至+4.8与正合计相容。数值不相等不构成矛盾，且不能据符号相容分离PD份额。4017 r1及4018两机该值未保留，不补造。现有动量、重力／耦合负载、carrier约束、接触／速度约束、内部位置速度更新均仍是可考虑解释。

**主分类C，兼记未证实B假设；不是A，也没有足够依据判D为多个已发现问题。** 在核对范围内排除的是：漏转／重复转angular gains、仅转一个增益、Tensor velocity target额外degree换算、目标速度符号相反、用当前candidate替代上一commit、把导入URDF effort300当当前30等具体解释。没有排除全部Native时序或动力学问题。继续用同一批边界标量做理想PD仿真不能唯一分离drive输出限制、步内位置／速度更新、约束修正和负载；缺少独立drive输出、各约束冲量、步内积分状态，保留UNKNOWN。

## 7. 下一次最小隔离物理实验：仅设计、未实现

建议先做**一次App、单台r1真实mounted CR12、≤722个完成Physics步**的短序列。它检验相同drive和双目标输入在自然起点附近是否产生超前／状态分离，不能直接复现原4018高构型和多机负载。此设计需要用户另行授权；本轮没有增加入口、selection或生产分支。

**场景**：复用相同CR12资产、六轴、实际质量惯量、原carrier与mount、碰撞细化、重力、ground、r1原author初始站位和姿态。carrier保持该初始位置的既有kinematic target；不换成世界固定机械臂、不向joint state注入历史q/dq、不创建Camera。其余机器人／工件可从隔离副本省去，因目的首先是drive/状态机制；去除peer/contact及原运输、改变姿态历程均可能改变载荷，阴性结果不能排除原场景问题。正式Layout-B文件及配置不动。

**基线冻结**：六轴force、原六组Kp/Kd、effort、0.2rad/s、限位、friction/armature、TGS8/2、120Hz、GPU dynamics=true/broadphaseGPU、原更新／输出设置、sleep-off及mount均复用，Native参数在初始化读取一次确认。NumPy frontend不等于改用CPU Physics。没有新substep设置，不把求解迭代数换算成子步。

**输入**：自然初始化最多2步；随后720步（6仿真秒）内，120步保持原初始target，480步平滑推进，120步保持终点。六轴方向／速度向量v取N21 r1 Physics3949已提交、在3950生效的完整`active_command.dq_cmd`；j3为+0.04175305366516113rad/s。令推进n=1..480：前120步权重w=(1−cos(πn/120))/2；121..360为1；最后120步w=(1+cos(π(n−360)/120))/2。q_target(n)=float32(q_target_initial+v·DT·Σw)，dq_target按相邻量化q差/DT生成。j3总目标推进约0.125259161rad。初始target取该试验真实原保持命令，不用历史actual q作状态初值。六轴一起温和推进以保留真实耦合结构，但它不是原N21参考轨迹的缩时重放。

沿用原实际状态、命令幅度、0.035rad及common geometry检查和合法owner，某步被原规则拒绝即记录原拒绝，不能放宽以完成720步。有限步数是试验资源额度，不增生产资格或物理失败门槛；无强制回零／新力矩速度阈值。构型准备不走数千步长CPU／Native轨迹；若无法在这些原条件下执行此短输入，如实保留有限前缀。

**观察位置**：复用当前共同capture后的source与原target getter、setter/readback/commit事务；保存每步clock、generation、q/dq、已提交两target、相邻dq/q差分、link_2/link_3 pose/angular velocity，及原可用projected force、外加effort。复用N22 v2 close/owner标记；不插同步前getter、不恢复N23未证实的PRE/POST模式。每步数据是独立观测项，不把其额外调用预设成原子快照。无训练／Collector需求，无4GB全场景重复日志。

**比较与判别**：

| 结果 | 支持或削弱什么 | 不能证明什么 |
|---|---|---|
| 自然起点短试验也出现actual超前、q差分/dq分离 | 削弱“必须依赖完整M3/N50任务”解释；支持进一步集中drive／状态机制 | 不能仅用代理断定饱和或PhysX错误 |
| 双目标推进段偏差出现，v*=0的终点保持段变化 | 给出输入通道／历程敏感性的线索 | 不同时间段q／动量不同，不是单变量因果对照 |
| 短试验无该现象 | 限定此起点和短序列内未复现 | 不排除原r1高构型、其他轴负载、三机／工件及transport历程影响 |
| proxy超30、dq近0.2仍无独立冲量读回 | 保留输出／速度限制候选 | 无法直接证实哪个限制激活 |

若首个基线有判别价值，才另行审阅一个**单变量诊断对照**：同一自然author起点、完全相同预先固定q_target序列，仅把velocity target设0，其他配置不变；可以在后续获授权的一次App内用fresh Stage重建，两条件分别自然演化，不从历史中途状态注入。该对照不是本轮实现，也不建议现在自动连续开App。仅改velocity通道可检验敏感性，不能替代独立drive torque；如果两条件都分离，削弱“非零velocity target是必要条件”，仍须查约束／更新。若要确证输出受限，仍需取得语义明确的独立drive冲量／饱和量；当前API中未找到，不把projected force充当它。

资源提案：首个基线最多2+720=722步，比4320步减少约83%；不渲染／采图，不运行MRTA训练或全任务。墙钟预估5–20分钟量级，建议另行授权时给总额度30分钟并复用现有有限Probe正常收尾，实际启动成本未知，不能把该估计视为性能保证。该额度不写入现有生产watchdog。没有大规模gain搜索，也没有同时改Kp/Kd/force的方案。任何需要解释原4018的肯定／否定结论，最终仍要原三机、工件与构型历程的有界确认。

## 8. CPU验证、变更与历史保护

解释器实际为`C:\isaacenvs\isaac45_harl\python.exe`，使用`-X utf8 -B`；本轮不导入isaacsim/omni/pxr。工作目录为仓库根。复核命令：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261120_s3_c2_n24_dual_target_drive/repro/analyze_drive.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261120_s3_c2_n24_dual_target_drive/repro/check_delivery.py
git diff --check
```

10项定向检查通过：三机六轴配置/Stage/Native单位限位、N19/N21参数相同、实际author AST表达式、前一commit生效时序、26条六轴量化差分及readback、4018不生成虚假commit、符号／degree等价代理、N21 preflight绑定、installed angular gain表达式和AST/无Native导入。34行离线派生，不跑N15长轨迹／完整raw reviewer／HAPPO／checkpoint。一次测试初稿使用Python float严格相等比较两种乘除结合顺序失败；改为1e−15相对数值容差后通过，实际float32 Stage和已提交目标仍要求逐值相等。不是改物理判据。

开始基线：branch=`main`，HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，index SHA256=`3dbfea261a220e2729ceb26c89610875081fd6283484e84971e57dbbfae6d6bb`，dirty/untracked共133条、staged diff为空。保存完整status文本和相关源码／历史身份；没有用HEAD覆盖当前未提交成果。结束核对见`delivery_checks.json`：HEAD/branch/index及既有status保留，增加N24报告；两个导航以原bytes为后缀；N20–N23报告与必要小证据hash不变，大raw/sidecar/result只核对stat，不重新全文hash。

实际新增：本报告；`repro/analyze_drive.py`、`extract_initialization.py`（仅供有界重现，本轮CPU验证不调用它）、`write_report.py`、`check_delivery.py`及baseline/extract/analysis/checks JSON、两导航原bytes。实际修改：TASK_PROGRESS和REPORT_INDEX前缀。没有生产／可复用测试／资产／安装修改，没有Git写。`logs/scan_assignment`现有ignore继续有效：辅助材料仅本机可取，新checkout不自动包含，生产不依赖dated logs。

## 9. 辅助证据对应

下面以`N24=logs/scan_assignment/20261120_s3_c2_n24_dual_target_drive/repro/`作为仓库相对路径缩写。

| 结论／检查 | 文件位置 | 关键定位 | 用途及限制 |
|---|---|---|---|
| N21 Stage及初始化 | [initialization_extract.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n24_dual_target_drive/repro/initialization_extract.json) | seq10、42、76、110及byte边界 | 既有Native的字段投影，未新增Physics |
| 参数链／时间轴／代理 | [drive_analysis.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n24_dual_target_drive/repro/drive_analysis.json) | parameters、source_identities、N21_preflight_matches、rows | 含原引用和CPU派生；proxy不是测量 |
| 10项CPU | [cpu_checks.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n24_dual_target_drive/repro/cpu_checks.json) | checks、34rows、26commits | 不证明Native内部drive torque |
| 起止保护 | [baseline.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n24_dual_target_drive/repro/baseline.json)、[delivery_checks.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n24_dual_target_drive/repro/delivery_checks.json) | source/history身份、status/index、导航原文 | 大raw仅stat |
| 原样本／窗口 | `logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/state_inputs.json`、`state_analysis.json` | 每行journal sequence、byte、26相邻区间 | 本轮没有重复FK或完整raw审阅 |
| 原目标及可选力 | `logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/repro/tracking_analysis.json` | selected_source_boundaries、previous、optional | 3900前dq和部分commit seq缺失明确保留 |
| N20历史参数 | `logs/scan_assignment/20261120_s3_c2_n20_tracking_review_probe/repro/physical_summary.json` | native_parameter_getters | 来自N19，不能冒充N21／N24新读回 |

**N24到此停止，等待GPT独立审阅；不自动修驱动、不启动Native、不进入C3。**
