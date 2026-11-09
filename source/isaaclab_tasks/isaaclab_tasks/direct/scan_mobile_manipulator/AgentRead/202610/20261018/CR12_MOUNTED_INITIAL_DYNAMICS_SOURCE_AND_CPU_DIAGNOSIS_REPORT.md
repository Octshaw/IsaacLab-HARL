# CR12 Mounted Initial Dynamics — Source and CPU Diagnosis

日期：2026-10-18。状态：**SOURCE_AND_CPU_DIAGNOSIS_COMPLETE / PENDING_GPT_USER_REVIEW**。

## 直接回答

| 问题 | 结论与证据级别 |
|---|---|
| 1. 四个原生初始化样本复算一致吗？ | **RUNTIME_RAW / CPU_RECOMPUTED：一致。** 连续 completed 1–4、同 Stage／PLAY／view；68项数据核对通过。完整 readiness 仍为0/4。 |
| 2. COM→link-origin 转换正确吗？ | **SOURCE_CONFIRMED / CPU_RECOMPUTED：正确。** 使用 world angular velocity、link→world 旋转和 body-local COM位置；四次三分量转换差均为0。 |
| 3. 初始关节状态与drive目标一致吗？ | **SOURCE_CONFIRMED：资产状态fallback与目标均为0，没有发现源配置冲突。UNKNOWN：实际 native step-0 q/dq及position/velocity target buffers未采集，最终分类 `INITIAL_DRIVE_TARGET_UNKNOWN`。** 首个post-step q偏离0不能证明初始化接线错误。 |
| 4. mount/world anchor/constraint有明确异常吗？ | **RUNTIME_RAW / SOURCE_CONFIRMED：未发现。** 初始双端变换一致、旧world joint inactive、唯一agv articulation root、外部mount excluded=true。不能由微小约束误差证明动力学正常或异常。 |
| 5. 两类接触力代表什么？ | **SOURCE_CONFIRMED：net汇总该sensor全部接触，matrix只汇总指定filter配对。RUNTIME_RAW：agv net约26–29 N、主要+Z；禁止配对matrix为0。** agv filter未包含Ground，两者不矛盾。 |
| 6. 能定位非零角速度来源吗？ | **UNKNOWN。** 只确认以world Y分量为主、有限窗口非单调；没有实际drive target、隐式drive力矩、mount反力或逐接触力臂，不能分离各项动力学贡献。 |
| 7. 1e-4来自哪里、适合fresh初始化吗？ | **SOURCE_CONFIRMED：最早直接追溯至停车合同，后用于局部短目标初速预算，再由readiness继承。INFERENCE：这是保守工程输入条件；尚无当前floating fresh初始化独立标定或厂商充分性依据。** 本轮数值保持。 |
| 8. 唯一下一步？ | **INFERENCE：选择C——最小正常API补证。** 同一现有articulation view补读两个drive target getter，并补全pre-PLAY composed state/target属性；建议最多原4个初始化区间，零目标，取证后停止。本轮不实施、不运行。 |
| 9. 仍有哪些UNKNOWN？ | step-0 native状态、实际drive targets、drive/外部mount真实作用、接触pair/力臂/separation、sleep状态、长期趋势和fresh门适用性；分别因未采集、API作用范围不足或窗口过短，不能补默认值为实测。 |

本轮 **App=0；真实physics=0；目标调用=0；训练=0；Git写=0**。只新增本报告和本轮repro辅助文件，局部维护两个导航。生产源码、Q测试、执行profile、资产、installed、真实user.config、旧raw/报告/预算/退出码保持；工作区原有修改不属于本轮变更。

## 证据范围与复算

路径缩写均相对仓库 `E:\Project\IsaacLab_HARL`：`E=scripts/environments`；`D=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead`；`A=logs/scan_assignment/20261016_cr12_mounted_readiness/attempt_01`；`R=logs/scan_assignment/20261018_cr12_mounted_initial_dynamics/repro`。

**RUNTIME_RAW：** `A/probe_trace.jsonl` journal 100/149/198/247是四个完整readiness样本；38是参数准入、8是pre-PLAY场景、76/125/174/223是agv接触。其SHA256为 `15062fccafc700a3973c4ee008381cdbdc0b88a20e89c5501f959ba1b32f9fed`。复算同时使用原始getter packet，未把旧报告标题当原始证据。

Stage=`anon:00000286725AD4A0:World1.usd`，stage_id=9223006，scene=`/World/physicsScene`，PLAY generation=1；NumPy simulation view=`0x2865e9dba00`、articulation native view=`0x2865e8fa020`，四样本身份一致。getter前后clock相等、pending=0；4对串行owner entry/exit在同一既有执行中成立。h=`0.008333333767950535 s`，最后时间33.333335ms，首末跨度25.000001ms。

| completed | native time (s) | link-origin线速度模 (m/s) | COM线速度模 (m/s) | root角速度模 (rad/s) | 线／角／完整 |
|---|---:|---:|---:|---:|---|
| 1 | .008333333767950535 | .00010742183874819751 | .00008127472790053655 | .00017242486826686204 | FAIL / FAIL / FAIL |
| 2 | .01666666753590107 | .00012770149684698128 | .00008449583569601629 | .00020144597292859608 | FAIL / FAIL / FAIL |
| 3 | .025000001303851604 | .00009150366077636335 | .00003623939093709452 | .00012986021174936173 | PASS / FAIL / FAIL |
| 4 | .03333333507180214 | .00009299059583430975 | .00007333108704767673 | .00015736130638161538 | PASS / FAIL / FAIL |

**SOURCE_CONFIRMED：** `E/_cr12_mobile_native.py:204–247`读取实际后端getter并复制为float64计算；不是command cache。raw为CPU NumPy float32：root pose `[1,7]` XYZW、root velocity `[1,6]`、link pose `[1,7,7]`、link velocity `[1,7,6]`、COM local pose `[1,7,7]`、q/dq `[1,6]`、floating J `[1,7,6,12]`，arm columns 6:12。stage单位1m；q/dq是rad、rad/s。

安装 `omni.physics.tensors/omni/physics/tensors/impl/api.py:1185–1322,1379–1435,2123–2148`给出shape及COM-local定义；`source/isaaclab/isaaclab/assets/articulation/articulation_data.py:366–400,430–468`明确同组getter的world COM速度和link-origin换算。安装api的简短“link velocities”名称本身没有完整说明参考点，不能只按名称判断。carrier原通用packet中`velocity_units/reference_point=UNKNOWN`标签保留；本次carrier COM=0且twist六项0，不靠它反推非零速度标度。

**CPU_RECOMPUTED：** 从raw XYZW归一化构造`R_WB`。四个root quaternion均`[0,0,0,.9999999403953552]`，故实际换算旋转均为I。`c_B=[.009847509674727917,.0006037831190042198,.6100607514381409] m`；`r=R_WB*c_B`四次相同。COM packet另外四项是局部惯性主轴旋转，不能再次作用到已在body frame的COM位置。

`v_link,W = v_COM,W − ω_W × r_W`。下表三分量线速度采用 **µm/s**，角速度采用 **µrad/s**，仅显示舍入值；原精度全部保存在`R/analysis.json`。

| 样本 | 原COM v | 原world ω | ω×r | 复算link-origin v |
|---|---|---|---|---|
| 1 | [30.980238,24.818692,-70.921356] | [22.996435,169.559469,21.238775] | [103.428754,-13.820074,-1.655854] | [-72.448516,38.638765,-69.265503] |
| 2 | [26.069216,24.933897,-76.408396] | [29.327141,197.805435,24.359981] | [120.658624,-17.651452,-1.930184] | [-94.589408,42.585350,-74.478212] |
| 3 | [-1.652626,27.700846,-23.307197] | [24.600464,125.144448,24.440926] | [76.330959,-14.767095,-1.217508] | [-77.983585,42.467941,-22.089689] |
| 4 | [33.591648,20.000745,-62.040468] | [27.865128,153.787842,18.314344] | [93.808868,-16.819070,-1.497603] | [-60.217220,36.819815,-60.542865] |

每次原运行link向量与复算向量三分量差均`[0,0,0]`。**CPU反例：** 若误以COM线速度代替原门，线速度会从2/4通过变成4/4；角速度仍0/4，不能借此取得readiness。

root与agv pose为link frame，root/body COM twist逐分量相同；最大位置差`9.385703304198744e-10 m`。瞬时检查使用同一采样时刻的base link-origin twist、真实q/dq和各link的COM位置，叠加关节速度贡献；它不要求机器人静止，也不是pose FD检查。离线重放使用纯NumPy旧FK/J模型，不求解动力学。

| 样本 | FK位置max(m) | FK旋转max(rad) | J max abs | 瞬时twist max abs | mount位置误差(m) |
|---|---:|---:|---:|---:|---:|
| 1 | 4.3380073e-7 | 3.4793291e-7 | 2.1398348e-7 | 1.0730675e-8 | 3.2987756e-7 |
| 2 | 5.6488151e-7 | 2.8254052e-7 | 5.2544808e-7 | 1.5196525e-8 | 3.3331071e-7 |
| 3 | 3.8669929e-7 | 3.4184867e-7 | 3.2551816e-7 | 1.1349322e-8 | 2.4219771e-7 |
| 4 | 9.3541331e-7 | 5.4153705e-7 | 6.0438322e-7 | 3.7809525e-8 | 2.5724235e-7 |

**CPU_RECOMPUTED：** 上表是每个样本的残差；原writer记录的是累计max，复算累计值与原记录一致。FK/J/twist原门保持1e-4；mount保持.0005m/.001rad。四次mount旋转原指标0；fixed包络margin0、moving margin从`.06018418464`降至`.06014593107 m`，均通过，原`1e-10`几何容差保持。

## 初态、drive与控制器链

**SOURCE_CONFIRMED：** 当前链为原7DOF URDF→既有fixed_lift0六轴派生URDF/USD四层→当前scene引用和会话层drive/拓扑意见→PLAY/PhysX→首个completed sample→创建controller。`E/_cr12_mounted_transfer_scene.py:52–73`从既有carrier结果选baseline，核对当前`rokea_cr12.py`常量和历史preflight哈希；`:137–178`直接author场景。通用Lab `InitStateCfg(joint_pos=0,joint_vel=0)`并未在这条路径实例化或写入native状态，不能据它宣称测得q0。

本轮Sdf只读四层，**没有创建Usd Stage或App**：六个`/cr12_fixed_lift0_visual_box_v1/joints/joint_i`均应用`PhysicsJointStateAPI:angular`及`PhysicsDriveAPI:angular`；physics层明确author position target=0°；四层都没有author `state:*`或velocity target。安装PhysxSchema `generatedSchema.usda:1421–1467`给state position/velocity的0 fallback；安装usdPhysics schema `:892–934`给drive position/velocity的0 fallback及PD定义。这是**SOURCE_CONFIRMED的默认/author值**，不是runtime实际native初态。

**RUNTIME_RAW：** pre-PLAY composed snapshot也记录六轴position target=0；其筛选器`_cr12_mounted_transfer_scene.py:202–211`只保存authored physics/physx/xform/drive属性，不含state命名空间。初态getter列表`_cr12_mounted_numpy_adapter.py:23–27,191–272`没有position/velocity target；这两个getter仅在未执行的`submit_hold`之后读取。因而不能把缺失targetVelocity填成“实测0”。

| 轴 | Kp(native) | Kd(native) | effort(Nm) | native速度上限(rad/s) | source position/velocity目标 | actual native目标 |
|---|---:|---:|---:|---:|---|---|
| 1 | 200 | 20 | 20 | .20000000298023224 | 0° authored / 0°/s fallback | UNKNOWN / UNKNOWN |
| 2 | 4000 | 550 | 60 | 同上 | 同上 | UNKNOWN / UNKNOWN |
| 3 | 2000 | 166 | 30 | 同上 | 同上 | UNKNOWN / UNKNOWN |
| 4 | 200 | 12 | 10 | 同上 | 同上 | UNKNOWN / UNKNOWN |
| 5 | 1000 | 37 | 10 | 同上 | 同上 | UNKNOWN / UNKNOWN |
| 6 | 150 | 7 | 5 | 同上 | 同上 | UNKNOWN / UNKNOWN |

源码`source/isaaclab_assets/isaaclab_assets/robots/rokea_cr12.py:23–26`、preflight绑定、raw参数三者的baseline一致；当前config文件SHA与本次旧preflight一致。USD author Kp/Kd乘`π/180`、速度上限乘`180/π`，native读回为上表；没有把USD degree参数直接当rad参数。friction/armature均为0。六轴首个状态发生在已完成一次physics之后。

| 轴 | q1,q2,q3,q4 (mrad) | dq1,dq2,dq3,dq4 (mrad/s) |
|---|---|---|
| 1 | [-.03452247,-.09039520,-.13682897,-.17328699] | [-5.96811064,-5.93137974,-4.77865618,-3.49122006] |
| 2 | [-.01449741,-.04028795,-.06118369,-.07232853] | [-3.25905439,-3.44584626,-2.28417059,-1.15457585] |
| 3 | [.03061459,.10302835,.19476676,.29655060] | [6.60418579,10.11069585,11.72149740,12.60697190] |
| 4 | [-.05360361,-.11314664,-.18333607,-.25940491] | [-7.18823075,-8.00628122,-9.06583108,-9.47907846] |
| 5 | [.20032476,.50348032,.79139409,1.04014995] | [33.85907039,36.53302044,32.61812031,27.72551775] |
| 6 | [.16431359,.32837491,.41831934,.44559760] | [23.55668508,15.89143835,7.18229311,.68990584] |

**RUNTIME_RAW / CPU_RECOMPUTED：** 六轴q在此窗口均沿初始同号方向继续偏移；dq幅值并非全轴同步下降：1/6下降，2/5先升后降，3/4上升。最大dq=.03653302044rad/s，原joint门通过。这不能支持统一增减PD。

controller创建于首个native sample之后，id=`0x2865f0c1750`，`initial_q=previous=q1`、每轴trust=`.08726646259971647 rad`、generation=0，四样本不变（`_cr12_mounted_readiness_adapter.py:9–30`；`_cr12_pose_control.py:486–503`）。controller anchor与source零目标确有数值差，但未冻结q_ref、未提交该anchor；不能把软件controller创建当作drive目标写入。

**CPU_RECOMPUTED，条件近似而非实测力矩：** 若实际native position/velocity targets确实等于source的0/0，逐轴误差为`-q`，`τ_nom=Kp*(-q)-Kd*dq`。首样本为`[+.12626671,+1.85046957,-1.15752403,+.09697949,-1.45311037,-.18954383] Nm`，末样本为`[+.10448180,+.92433082,-2.68585853,+.16562992,-2.06599410,-.07166898] Nm`。四次方向均为`[+,+,-,+,-,-]`，反抗当前q/dq偏离。完整误差/四次条件值保存在JSON；该式没有还原隐式drive、solver约束、接触或重力，更不能解释root角速度的唯一来源。

最终为 **`INITIAL_DRIVE_TARGET_UNKNOWN`**；source/default匹配可确认，`INITIAL_DRIVE_TARGET_MISMATCH_EVIDENCED`不能成立，实际native层面的`INITIAL_DRIVE_TARGET_MATCHED`也尚不能宣布。

## mount、重力、地面与接触

**RUNTIME_RAW / SOURCE_CONFIRMED：** pre-PLAY carrier/agv均为world `(0,0,.053)`、identity旋转；普通FixedJoint body0=`/World/CR12Carrier`、body1=`/World/CR12/agv`，两侧localPos=0、localRot=identity、enabled=true、excludeFromArticulation=true、collisionEnabled=false。旧world joint inactive，唯一ArticulationRoot=`/World/CR12/agv`；7 CR12 bodies+carrier、6 revolute+1 mount。对应`_cr12_kinematic_carrier.py:104–139,175–178`及scene`:286–293`，raw未见第二个world固定连接或重复root。

原body物理合同hash前后均`9231b8ef6ca719730577c31933071d2e89a5099db4e63a7b6ec578239f67276f`。pre-PLAY composed gravity方向`[0,0,-1]`、幅值`9.8100004196167`，七body disableGravity=false；这是场景配置读回，不是独立native重力测量。CR12 native总质量`82.8603663444519 kg`；agv `63.44075012207031 kg`，COM见上节。agv body-frame惯量约：

```text
[[11.1109523773, -.00245890790, -.19641834497],
 [ -.00245890743,12.7977228165, -.01980041340],
 [ -.19641822577, -.01980041340,8.17358493805]] kg m²
```

其余六body及原COM/惯量均由相同参数getter和原资产校验，完整值保存在`analysis.json.original_parameter_readback`。carrier native mass=1kg、COM=0、惯量约diag(.01,.01,.01)，是既有工程属性，不冒充实体硬件参数。

Ground为启用的Z Plane，world z=0、restOffset=0、每侧contactOffset≈.002m。agv base collider authored local zmin=`-.05299994148220577 m`，加初始root .053后为`+5.8517794e-8 m`：**CPU_RECOMPUTED：几乎贴地，源几何没有明确初始穿透**。真实cooked collision contact separation没有采集，不能用这个AABB数替代。carrier 20mm shape位于carrier-local `[-.35,.30,2]`，几何检查通过。

四次carrier实际pose均`[0,0,.05299999937415123,0,0,0,1]`、twist=0。root XYZ依次为（m）：

```text
[-2.36555934e-7, 1.04308128e-7, .0529997944832]
[-3.03611159e-7, 1.35041773e-7, .0529999732971]
[-1.65775418e-7, 1.00350007e-7, .0529998540878]
[-2.03028321e-7, 1.27591193e-7, .0530000925064]
```

agv与root的细微差和各自原始XY ZW均存入JSON；二者归一化后的姿态在这四个packet中均为identity。这与非零瞬时ω共存不构成已证明的GPU精度故障；没有足够观测分离后端phase、pose存储和solver校正的影响。

**SOURCE_CONFIRMED：** installed tensor `api.py:4592–4604`的net包括filter外接触；`:4624–4640`的matrix按sensor/filter配对求和，传入实际h完成impulse→force换算。`_cr12_mounted_numpy_adapter.py:275–282`中agv filter只有link2–6及carrier，未含Ground；其他arm link包含Ground，carrier包含全部CR12 bodies及Ground。

| 样本 | agv net [Fx,Fy,Fz] N | forbidden matrix最大范数N |
|---|---|---:|
| 1 | [3.49535890e-6,0,26.0151023865] | 0 |
| 2 | [3.67738630e-6,0,27.3698883057] | 0 |
| 3 | [3.67332041e-6,0,27.3396263123] | 0 |
| 4 | [3.87323098e-6,0,28.8275108337] | 0 |

全部8组×4次禁止配对读回为0，小于原.1N；另七组net也均0。**INFERENCE：** agv net与未纳入其filter的接触相容，不能据此唯一指定Ground贡献。net不是总约束力、mount joint反力、总受力或重力平衡残差；不计算“总重力减net”冒充mount反力。

**UNKNOWN：** mount constraint wrench/impulse未采集。安装`:2043–2069`的`get_link_incoming_joint_force()`面向articulation树incoming joint，不保证隔离外部excluded mount；`:4660`起的`get_contact_data(dt)`可给接触点/法线/separation，但当前没有调用，不能补造结果。

另有一项**SOURCE_CONFIRMED作用域差别**：scene`:168`在robot Xform author的是`physxRigidBody:sleepThreshold=0`，captured agv实际articulation仍为`physxArticulation:sleepThreshold≈5e-5`、`stabilizationThreshold≈1e-5`；原articulation属性被保留。不能宣称“articulation sleep已禁用”。这不足以证明readiness失败原因，也未形成要求修改sleep参数的A类证据；native sleep状态及影响仍UNKNOWN。

## 时间趋势与门限适用性

**CPU_RECOMPUTED：** root位置相邻区间FD分别约`[-8.04663,3.68804,21.45767]`、`[16.54029,-4.16301,-14.30511]`、`[-4.47035,3.26894,28.61023] µm/s`。这是历史实际pose的区间估计，native twist是采样时刻状态，phase不自动相同；此离线计算没有回写成当时运行的FD守卫。姿态packet相同，不能以离线旋转FD=0覆盖nativeω。

root线/角速度、mount位置误差和net接触均非单调；ωY最大、所有样本仍超原angular门。首末仅25ms，不能推出持续振荡、必然收敛、永不收敛、PD需改变或mount必有缺陷。gravity、已有drive、ground接触与mount约束耦合是**INFERENCE候选解释**，不是已经定位的原因。

| 门用途 | 直接出处 | 适用性与依据 |
|---|---|---|
| 初始可直接追溯的停车门 | `E/_cr12_mobile_base_profile.py:35–37`；20261010 `CR12_NATIVE_ROOT_MOVE_AND_SCAN_IMPLEMENTATION_REPORT.md:94–102` | 线/角各1e-4，121连续样本跨120tick；用于到终点后的PARK工程合同。 |
| floating carrier停车 | 20261012 `CR12_CONTINUOUS_BASE_MOTION_API_AND_MINIMAL_BACKEND_PLAN.md:149–153,203–210`；`E/_cr12_carrier_motion_runtime.py:68–76` | carrier/agv同时检查，末导航样本+120新tick，arm继续保持；当前未取得PARK资格。 |
| 短目标前静止及局部hold | `E/_cr12_mounted_transfer_contract.py:22–28,74–99`；20261016机制迁移报告:103–109 | 将1e-4冻结为INITIAL_ROOT/HOLD条件，参与5µm单步保守加速度预算`(6e-6/h+1e-4)/h≈.0984<.1012 m/s²`。不是厂商fresh初始化要求。 |
| 当前fresh readiness | `E/_cr12_mounted_readiness_contract.py:19–27`；runtime`:110–118` | 继承上述门，最多4完成区间、连续2完整合格样本；当前0/4，fresh适用性未独立验证。 |
| 扫描前稳定 | `E/_cr12_pose_control.py:626–644` | 关节最大速度≤.01rad/s并结合末端位姿和121样本；不是同一个1e-4 root门。 |

以上均为**SOURCE_CONFIRMED**。定向查阅的源码/设计报告没有给出这两个1e-4的厂商标定来源；“曾用于已到达/受控停车状态”不等于“floating第一次physics后必须满足”。用户冻结它作为本实验条件仍有效，本轮不放宽数值。

**历史RUNTIME_RAW及报告边界：** 20261012 kinematic carrier报告:144已记录floating warm2约`.0001277014967 m/s、.0002014459729 rad/s`，与当前样本2数值一致，并明确不是停车样本。旧fixed-root静止120tick报告:83–85,95,108记录warm2 q/dq=0、q_ref冻结1、120笔targets/commit、generation120，且root速度/FD为0；这是world-fixed拓扑及主动关节保持，不是被动settling。当前是world joint失效、floating agv通过excluded mount连接carrier，四步零业务写入。旧结果既不能证明新四步应稳定，也不能把120tick当充分稳定时间。

## 唯一推荐：C，补全初态drive的正常读回

**INFERENCE / DESIGN_ONLY：** 当前源state/target默认匹配、几何/约束没有明确接线故障，因此A不成立；缺native target和step-0状态，不能把未解释运动归类为正常瞬态并直接延长到任意窗口。优先补最少的缺口，而非重跑相同四步内容。

建议另行审阅一次独立取证合同，**本轮未实现**：

1. 单fresh App，保持同一场景、原drive/质量/重力/solver/碰撞及GPU dynamics+CPU NumPy+Fabric-off；最多原4个完成初始化区间（约33.33ms），原关闭drain上限1。沿用现有启动/关闭上界，不自动消耗剩余旧额度重试；本建议不授予运行权限。
2. pre-PLAY正常USD只读增加六轴state position/velocity、drive target position/velocity的`HasAuthoredValueOpinion/Get/属性来源`，显式保存fallback与authored区别，记录单位和source layer；不要把缺省字段隐藏在旧snapshot筛选器后面。
3. 在既有单articulation view的每个合法post-step sample中，新增`get_dof_position_targets()`、`get_dof_velocity_targets()`两项读回。安装`api.py:1645–1701`已有接口：float32 `[count,max_dofs]`，本场景应为`[1,6]`，分别rad/rad/s；`_ReadView`允许正常`get_*`，无需新建view、重置、native hook或GPU trace。getter前后保持同clock/owner/Stage/PLAY，立即复制raw和descriptor。
4. 所有原几何、FK/J/瞬时twist、mount、joint、contact和1e-4速度判断逐样本保留；禁止任何active joint/root/carrier写入。**即便速度变为合格，也不冻结q_ref、不进入目标/hold**，这次提案只获取缺失字段。getter异常、shape/单位/身份/clock失败或严重原生错误立即保留raw并停止；不fallback为0、不额外推进physics补采。
5. 沿用当前采样合同，首次计划读取在completed=1；step-0 native读取能力未确立，继续记UNKNOWN。不要为了构造“初态”额外warm/reset/PLAY。比较实际targets与pre-PLAY源目标；若不同，形成可定位的加载/目标链差异；若一致，只能排除该目标不一致假设，不能仅因post-step q偏离目标而宣布bug。

**新增判别力与风险：** 现有四步只看到q/dq，无法知道drive实际追逐什么；两getter可直接回答目标是否与已author值一致。它们会增加CPU buffer分配/后端读取，API存在不保证本组合调用成功；必须受同一序列与退出合同保护。零新业务目标、无额外物理等待，避免混入新的控制干预。取证后再审阅是否有A类窄修复依据或足够理由设计B类有限被动窗口；本报告只推荐本次C取证，不并行实施其他方案。

mount反力、具体接触力臂及长期收敛仍可能UNKNOWN；本最小方案不承诺一次getter补证就能辨识全部耦合动力学。`get_link_incoming_joint_force`或`get_dof_actuation_forces`不能未经参考点/贡献审查就冒充完整外部mount反力或隐式drive力矩。

## 本轮验证、保持项与交付

工作目录固定为`E:\Project\IsaacLab_HARL`，解释器已核对为`C:\isaacenvs\isaac45_harl\python.exe`。实际CPU命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B -c "import sys; print(sys.executable)"
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261018_cr12_mounted_initial_dynamics/repro/analyze_initial_dynamics.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261018_cr12_mounted_initial_dynamics/repro/read_asset_drive_layers.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B -m py_compile logs/scan_assignment/20261018_cr12_mounted_initial_dynamics/repro/analyze_initial_dynamics.py logs/scan_assignment/20261018_cr12_mounted_initial_dynamics/repro/read_asset_drive_layers.py
```

**CPU_RECOMPUTED：** 四样本68核对PASS，转换差0，累计空间残差重放一致；四USD层/六drive只读检查PASS。离线Sdf探索最初仅导入Sdf时缺文件格式注册，补入同包Usd注册后成功；没有启动Kit或修改资产。正式脚本断言未加载torch/omni/isaacsim，所有写入只在本轮R内。Python语法检查及本轮新增文档链接/局部差异检查通过。

定向31个输入文件前后hash保持（四主raw、两旧review、两主前置报告、13直接源码、7派生资产文件、2 installed接口/模式、真实user.config），另Sdf helper核对四USD及两schema读取前后不变；不是重建全仓库/安装/历史清单。HEAD仍`b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index SHA保持，cached diff为空。导航只插入本轮摘要并替换当前主题入口；旧正文与原预算、退出码、历史分类保留。

原真实结果仍为：`MOUNTED_INITIALIZATION_GEOMETRY_PASS`；`MOUNTED_INITIALIZATION_READINESS_NOT_ESTABLISHED`；`MOUNTED_Q_REF_FREEZE_NOT_RUN`；`MOUNTED_CARRIER_SHORT_TARGET_CONSUMPTION_NOT_RUN`；`MOUNTED_CR12_SHORT_POSE_NOT_RUN`；`MOUNTED_NATIVE_FD_CONSISTENCY_NOT_RUN`；`MOUNTED_HOLD_NOT_RUN`；`MOUNTED_STRONG_PROPAGATION_NOT_ESTABLISHED`；`CR12_FULL_NAV_PARK_NOT_QUALIFIED`。旧1/4 Apps、28.531s及5=init4+measurement0+drain1物理账本不变；原target/Conda exit0、supervisor exit1、40身份自然退出不变。

Phase B CLOSED、Poisson三目标/两hold、独立carrier三目标/两hold和原CR12执行/学习事务的已接受事实保持。本轮不声明物理修复成功、移动PASS或新资格；交付后停止，等待GPT/用户审阅。

## 辅助证据对应表

| 结论/检查项 | 文件位置 | 关键字段或定位 | 用途 |
|---|---|---|---|
| 四原生样本/参数/接触 | [原probe trace](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/attempt_01/probe_trace.jsonl) | journal8/38/100/149/198/247 | 封存RUNTIME_RAW，未改 |
| composed mount/drive及原退出 | [原result](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/attempt_01/result.json)、[原preflight](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/attempt_01/preflight.json)、[原supervisor](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/attempt_01/supervisor_result.json) | carrier_configuration / 参数绑定 / exit | 源与实际配置区别、保持旧账本 |
| 转换/原始向量/逐样本残差/条件PD | [analysis.json](../../../../../../../../logs/scan_assignment/20261018_cr12_mounted_initial_dynamics/repro/analysis.json)、[复算脚本](../../../../../../../../logs/scan_assignment/20261018_cr12_mounted_initial_dynamics/repro/analyze_initial_dynamics.py) | samples / checks / drive_comparison | CPU_RECOMPUTED；保留假设及UNKNOWN |
| authored vs fallback初态/targets | [asset_drive_layers.json](../../../../../../../../logs/scan_assignment/20261018_cr12_mounted_initial_dynamics/repro/asset_drive_layers.json)、[Sdf只读脚本](../../../../../../../../logs/scan_assignment/20261018_cr12_mounted_initial_dynamics/repro/read_asset_drive_layers.py) | 四层joint属性、两schema行号/SHA | SOURCE_CONFIRMED，非native target测量 |
| 定向保持核对 | [before](../../../../../../../../logs/scan_assignment/20261018_cr12_mounted_initial_dynamics/repro/preservation_before.json)、[after](../../../../../../../../logs/scan_assignment/20261018_cr12_mounted_initial_dynamics/repro/preservation_after.json) | 31 input SHA / HEAD / index | 不建立全历史manifest |
| 原readiness事实与门的继承 | [readiness报告](../20261016/CR12_MOUNTED_INITIALIZATION_READINESS_AND_CONDITIONAL_MOTION_REPORT.md)、[机制迁移报告](../20261016/CR12_RIGID_CARRIER_MECHANISM_TRANSFER_AND_MOUNTED_PROBE_REPORT.md) | 四样本、原1e-4局部合同 | 历史失败/预算保留 |
| 门用途及拓扑对照 | [连续接口方案](../20261012/CR12_CONTINUOUS_BASE_MOTION_API_AND_MINIMAL_BACKEND_PLAN.md)、[carrier实施报告](../20261012/CR12_KINEMATIC_CARRIER_SHORT_MOVE_AND_PARK_IMPLEMENTATION_REPORT.md)、[fixed-root静止报告](../20261012/CR12_TRANSPORT_ENVELOPE_RUNTIME_HOLD_IMPLEMENTATION_REPORT.md)、[最早直接停车报告](../20261010/CR12_NATIVE_ROOT_MOVE_AND_SCAN_IMPLEMENTATION_REPORT.md) | PARK / warm2 / 主动120tick | 不外推fresh稳定时间 |

`logs/`证据受现有忽略规则影响，仅本机可取；没有修改忽略规则、打包或提交，不能暗示新checkout自动包含这些JSON。installed源码在本机固定环境内，完整路径及必要hash由本轮JSON记录。
