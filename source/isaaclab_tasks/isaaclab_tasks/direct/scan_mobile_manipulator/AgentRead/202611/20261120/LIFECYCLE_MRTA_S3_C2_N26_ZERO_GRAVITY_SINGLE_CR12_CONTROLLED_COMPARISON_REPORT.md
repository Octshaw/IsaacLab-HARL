# S3-C2-N26：单 CR12 零重力单变量原生对照

日期：2026-11-20，Asia/Shanghai。工作区：`E:\Project\IsaacLab_HARL`。

**唯一Native已完成，120/480/120全部执行；结果属于情况A：零重力显著减小N25的A/C位置偏置，对重力负载解释提供较强支持。N21原M3严重末段异常的根因仍UNKNOWN，不修改正式控制，停止等待GPT独立审阅。**

## 1. 结果摘要

| 项目 | N25原基线 | N26本次零重力 |
|---|---:|---:|
| 实际PhysicsScene gravityMagnitude / m/s² | 9.8100004196167 | **0** |
| joint_3 A末 actual−target / rad | +0.002148914384 | **+0.000000039323** |
| B最大正侧超前 / rad | +0.007341779768 | **+0.000273585320** |
| B最小actual−target / rad | +0.001937747933 | −0.000283697154 |
| C末 actual−target / rad | +0.007115811110 | **−0.000000208616** |
| B段FD−dq最小 / rad/s | −0.000217969387 | −0.000275329533 |
| B段FD−dq最大 / rad/s | +0.001279772793 | +0.000529332069 |
| 完成Physics | 722 | **722** |
| A/B/C区间 | 120/480/120 | **120/480/120** |
| 所属Native资源墙钟 / s | 93.187 | **78.016** |
| PLAY墙钟 / s | 65.078 | **56.219** |
| 独立数值审阅 | verified/complete=true | **verified/complete=true，errors=[]** |
| Native target / Conda退出 | 0 / 0 | **0 / 0** |
| supervisor实际退出 | 1（已保留尾部KeyError） | **0，原尾部completed ledger正常落盘** |

N26只消耗1次App，无预热、重启或补跑。总722步为 **1初始化+720实验+1原关闭链drain**，资源额度为1800秒。没有运行时首错，未达到资源强停。训练、optimizer、checkpoint、Git写操作、新任务Camera均0。

本报告以两次各自通过的真实短记录审阅为依据，按 `experiment_interval` 配对，不按进程绝对monotonic时钟配对，不从图像估值。两次仅各一条轨迹，不作多seed统计显著性结论。

## 2. 单变量配置及实际来源

实验标识：`cr12_isolated_drive_zero_gravity_v1`；CLI显式选择 `--experiment zero_gravity_v1`。冻结manifest `cr12_isolated_drive_condition_v1` 保存基线目标序列版本 `cr12_isolated_dual_target_drive_probe_v1`、gravityMagnitude=0、gravityDirection=(0,0,−1)、诊断v2、原资源上限和源码／资产映射。

N25默认路径仍为 `baseline_v1`，不传参数时原重力仍为9.81；不会默认零重力。N26使用全新run group与preflight，未改写或复用N25旧preflight进行新运行。

最小接线在原 `IsolatedMounted.create` 内：原 `author_mounted_world(stage)` 之后、`author_mounted_instance`及Physics开始之前，仅对 `/World/physicsScene` 已有 `physics:gravityMagnitude` 属性Set(0)。旧模式不做该额外写入。未在PLAY后切换条件，没有同App内串接9.81与0两段轨迹。

实际pre-PLAY观测：Stage只有一个PhysicsScene `/World/physicsScene`；carrier的simulationOwner明确指向它，articulation各body未另设simulationOwner（空列表，使用唯一场景）；原拓扑检查确认仅该场景及原mounted articulation。因此没有修改一个不被使用的旁路场景。gravityDirection仍(0,0,−1)，七个CR12刚体disableGravity全部false；carrier及其余对象属性与N25相同。

完整 `carrier_configuration` 在两次原生结果中递归比较，只有三处差异：

1. `/evidence/geometry/objects//World/physicsScene/attributes/physics:gravityMagnitude`；
2. `/evidence/raw_settings/gravity_m_s2`；
3. `/observed/gravity`。

三处是**同一重力属性的原始值及摘要投影**，不是三个实验变量。其余Stage属性、collider、body、mount、solver、单位、初始author姿态等均相同。Native参数完整递归比较 `parameter_differences=[]`；没有质量、COM、惯量、drive、关节域、friction或armature差异。

没有补偿力矩注入；两次原生external actuation getter均为0。未修改根部固定方式、carrier/mount、各body disableGravity、dt、substeps、碰撞形状／contact offset或正式控制器。三机、N50工件、MRTA任务和采集模块未进入此场景。

## 3. 模型、驱动与Physics

| 项目 | 两次实际相同设置 |
|---|---|
| 模型 | 原fixed_lift0 URDF及USD、7body/6DOF mounted CR12，自碰撞、ground和carrier真实碰撞 |
| 初始author AGV | (−4.72893981915084, −0.08516060375725922, 0.053)，yaw=0 |
| 驱动 | angular force，未设新控制补偿 |
| Kp | [200,4000,2000,200,1000,150] |
| Kd | [20,550,166,12,37,7] |
| maxForce / Nm | [20,60,30,10,10,5] |
| maxVelocity / rad/s | 六轴0.20000000298023224 |
| friction / armature | 六轴均0 |
| limits / rad | joint_2 ±2.967099666595459，其余 ±3.054299831390381 |
| Native总质量 | 82.8603663444519kg；质量／COM／惯量全部逐值一致 |
| solver / rate | TGS，position8／velocity2，120Hz，Asynchronous |
| GPU / Tensor | GPU dynamics、GPU broadphase；NumPy CPU frontend ordinal−1，仍为原GPU Physics |
| Fabric / readback | Fabric=false；suppressReadback=false |
| 环境 | Isaac Sim4.5、PhysX/Tensor106.5.7、GUI/DX12/GPU0，原解释器 |

Stage实际joint_3 stiffness=34.906585693359375、damping=2.8972465991973877（角度单位），maxForce=30、maxJointVelocity=11.459156036376953°/s；Native仍为2000／166／30／约0.2rad/s，单位链延续N24。

核心资产根目录：`source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/`。`cr12_fixed_lift0.urdf` SHA256=`7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9`；`usd/cr12_fixed_lift0.usd` SHA256=`c4e055af6761c0320fad4d560b35dd3529d620b86fbb508b0fa7ea18054a2d29`。30个资产和22个安装源码映射沿用N25身份并核对相同，没有修改外部包。

Stage核对在PLAY前进行；真实Native参数、q/dq和target在原接口要求的首次合法Physics1初始化边界读取。没有为了提前取值调用未初始化getter或增加PRE同步前观测。

## 4. 自然初态与目标一致性

两次自身读取的初始position target和velocity target均为六个0；完整720个六轴active position/velocity目标逐项一致，`target_differences=[]`。没有用历史q/dq注入新articulation。

```text
N25 q_initial  = [-3.504705091472715e-05, -1.4268116501625627e-05, 3.08088528981898e-05, -5.3298805141821504e-05, 0.00020040330127812922, 0.0001642973511479795]
N26 q_initial  = [-1.3867501991171594e-07, 1.7239301541849272e-08, 7.334902107913877e-08, 4.1884215540299863e-10, 1.0963037766487105e-07, -6.107551797640554e-08]
N25 dq_initial = [-0.005866522900760174, -0.003326698672026396, 0.006649093236774206, -0.007270633243024349, 0.03381092846393585, 0.023396432399749756]
N26 dq_initial = [0.00010471783753018826, -6.258255598368123e-05, 1.3844832210452296e-05, -6.692152965115383e-05, -3.6928475310560316e-05, -0.00010734261741163209]
```

这些自然初态差异予以保留，是重力干预后系统响应的一部分。没有强制actual=target或回零。

author Stage的AGV/base、carrier、mount原始姿态逐值相同。本轮额外保存首次合法样本的natural_root_pose/natural_carrier_pose，仅作被动观测。两次直接Native carrier首姿态均为位置 `[-4.728940010070801,-0.08516060560941696,0.05299999937415123]`、xyzw=[0,0,0,1]；N25依据有界664,205字节初始化前缀的原get_transforms及零速度getter。N26自然root的z=0.053000688552856445，记录实值；N25原隔离记录没有同名直接natural_root_pose字段，本报告不把author姿态或FK重建冒充其Native根部getter。

沿用六轴v_ref：

```text
[0.00010789604857563972, 0.021364688873291016, 0.04175305366516113, -0.001914873719215393, -0.06555318832397461, -0.017169713973999023]
```

其来源继续是N21 r1/3949已提交、3950生效的速度目标，经N24/N25核对；没有重新选择历史向量或读取N21 raw。

目标数学未修改：A120保持原初始化target；B480的120/240/120平滑权重、sum(w)=360、DT_math=1/120；q_target=float32(q0+v_ref*DT*sum(w))；dq_target由相邻最终量化位置差分再转float32；C120保持最终q、速度0。最终joint_3目标0.1252591609954834rad。业务区间与真实完成边界：INIT1，A Physics2…121，B122…601，C602…721。

原0.035rad command−actual、0.00125rad相邻命令、关节限位／余量、速度及适用几何/接触条件保持。N26没有新增“超前多少算失败”的阈值。

## 5. CPU准备与唯一运行

本轮修改原4个隔离模块，新增1个定向测试：

- [_cr12_isolated_drive_probe.py](../../../../../../../../scripts/environments/_cr12_isolated_drive_probe.py)
- [run_cr12_isolated_drive_probe.py](../../../../../../../../scripts/environments/run_cr12_isolated_drive_probe.py)
- [_cr12_isolated_drive_supervision.py](../../../../../../../../scripts/environments/_cr12_isolated_drive_supervision.py)
- [supervise_cr12_isolated_drive_probe.py](../../../../../../../../scripts/environments/supervise_cr12_isolated_drive_probe.py)
- [test_cr12_isolated_drive_zero_gravity.py](../../../../../../../../source/isaaclab_tasks/test/test_cr12_isolated_drive_zero_gravity.py)

没有改原M3/N50入口、`_cr12_mounted_transfer_scene.py`、正式pose controller、N22诊断实现或共享Windows Job监督器源码。原N25当前源码编辑前字节保存在N26 `repro/before_*.py`；N25历史产物原位保留。

CPU最终**10项通过**：原6项定向检查加4项N26检查。覆盖720步原owner/provider/commit及721次同步；diag开关与close；原读回拒绝与0.035检查；真实USD两种authoring只差gravityMagnitude；显式CLI与默认选择；零重力标识传到原runtime；监督器实际结果与completed ledger尾部。

监督器兼容测试不是只检查返回字典：从实际 `_supervise` AST中截取最终result写入、completed row构造及原append_ledger语句，在临时目录运行真实文件消费者，确认init_qualification=false、target_pose_protocol_qualification=false且reserved→process_created→completed、退出0。未调用其进程启动部分，更未构造App。该测试防止N25已有兼容修复只存在于未执行的代码路径。

真实USD CPU检查最初因独立Python未找到pxr而失败；补充安装core USD的模块／DLL搜索路径后通过，未安装依赖或启动Kit。最终10项测试约15.586秒；仅相关测试，没有重跑MRTA/HAPPO全体系。另通过720步N25实际提交／active目标对照、AST、真实early_preflight与DX12参数校验。

run group：`logs/scan_assignment/20261120_s3_c2_n26_zero_gravity`，唯一attempt_01。冻结preflight SHA256=`2c441fe81a18b8ae9744b19d816aa50a21aa4bc67daed7a7cd788473346f907b`。

监督器实际命令：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/supervise_cr12_isolated_drive_probe.py --output E:\Project\IsaacLab_HARL\logs\scan_assignment\20261120_s3_c2_n26_zero_gravity --experiment zero_gravity_v1 --attempt 1 *> logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/repro/supervisor_console.txt
```

实际Native target完整Windows命令行：

```text
D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl C:\isaacenvs\isaac45_harl\python.exe -u -X utf8 -B scripts/environments/run_cr12_isolated_drive_probe.py --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261120_s3_c2_n26_zero_gravity\attempt_01 --preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261120_s3_c2_n26_zero_gravity\attempt_01\preflight.json --case-id ISOLATED_CR12_DRIVE --device cpu --enable_cameras --info --mobile-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false --/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true" --run-role ISOLATED_CR12_DRIVE --experiment zero_gravity_v1
```

`--enable_cameras`仍只沿用原GUI扩展加载要求，没有创建任务Camera或采集。未通过headless、dt、solver或碰撞变化加速。target PID=29156，构造2.250s开始、11.172s ready、19.578s PLAY、75.781s停止请求；资源墙钟78.016s，PLAY56.219s。这些耗时不用于宣称物理性能优劣。

## 6. 独立审阅、source与真实结束

独立审阅只对本轮短trace调用一次，`verified=true, complete=true, errors=[]`；没有重审N25或N21全raw。N25已通过的review、compact summary及本轮约874KB数值投影用于对照。

721个合法样本（初始化1+实验720），720个joint command generation，提交和读回相等，每个active输入均来自上一完成边界已经成功commit的目标。两次均以各自真实相邻sim time计算FD，DT_native=0.008333333767950535s；比较只按业务区间配对。

Native计数：一个simulation view／articulation，update_articulations_kinematic=721，q/dq getter各721，position/velocity target setter各720、target getter各1442，carrier固定target=1。没有额外同步、实际q/dq状态setter、Physics推进或重复模型解析。720区间完成即seal，第722是原关闭drain，只留pre/post及late_legacy_no_target，不再读取q/dq或写target，不补造第722份反馈。

原source、actual、joint、geometry、contact检查全部通过；forbidden pair最大力0。没有MRTA Claim、D12、Reward、Collector、Camera completion或checkpoint产物。继承的旧four-callback `probe_evidence_complete=false`、`target_attempts=0`不作为本次720对joint提交的计数或验收；独立单机review才是本轮数值证据。

## 7. joint_3逐阶段响应

![N25与N26 joint_3位置及速度](N26_joint3_gravity_comparison.png)

图使用相同目标曲线各一次，横轴为实验步号/120；FD统计另用实际sim time，不从图取数。

**A初始保持。** N25阶段末偏差+0.002148914rad；N26为+3.932305e−8rad。N26区间偏差在[−4.933347e−7,+1.044888e−7]rad内换符号（74正、46负），未保留N25的持续正侧偏置。阶段末dq从N25 −0.000134789变为N26 +0.000047942rad/s；它很小但非严格0，不能把近零位置残留写成所有瞬时速度归零。

**B平滑运动。** 正侧峰值从0.007341780降至0.000273585rad，约减少96.27%；N26负侧峰值−0.000283697rad，最大绝对误差0.000283697，说明剩余响应含跟踪滞后和超前，两侧均应保留。N26共216正、263负、1零，而N25全部480样本为正。N26 e_v范围[−0.000877984,+0.001061640]rad/s；N25为[−0.002507087,+0.001089536]。这支持持续重力相关偏置减小，不能说运动瞬态误差全消失。

**C终点保持。** N26初段仍有约+6.744266e−5rad残留，随后穿过0，范围[−2.235174e−5,+6.744266e−5]；末值−2.086163e−7。最终actual q3为0.12525895237922668，target为0.1252591609954834；N25 actual为0.13237497210502625。N26末dq=+7.122337e−5rad/s，N25为+1.554846e−4。N26残留大幅缩小且有轻微过零，不是严格单调收敛，也不宣称控制达到数学零误差。

## 8. 六轴对照与跨步一致性

下表每格均为 **N25 / N26**；误差为actual−active target，单位rad。最大绝对误差包含初始化及三个阶段。

| 关节 | 全程最大abs误差 | A末偏差 | B末偏差 | C末偏差 |
|---|---:|---:|---:|---:|
| joint_1 | 0.001608617 / 0.000251492 | +4.84211596e-05 / -1.40837557e-07 | +0.00145671132 / +7.80243718e-05 | +0.00136828155 / -7.49132596e-08 |
| joint_2 | 0.006929569 / 0.000332930 | +0.00085526047 / +8.40225951e-08 | +0.00683195889 / +0.000133410096 | +0.00668694824 / -5.21540642e-08 |
| joint_3 | 0.007341780 / 0.000283697 | +0.00214891438 / +3.93230515e-08 | +0.00721226633 / +7.4505806e-05 | +0.00711581111 / -2.08616257e-07 |
| joint_4 | 0.006551439 / 0.000247305 | -0.000267199153 / +1.49202322e-07 | +0.00643862982 / +5.04627824e-05 | +0.00637002417 / -2.72411853e-07 |
| joint_5 | 0.002435282 / 0.000073820 | +0.0022165624 / -1.37963974e-09 | +0.00237134099 / +1.04606152e-05 | +0.00235487521 / +1.49011612e-08 |
| joint_6 | 0.000444933 / 0.000140305 | -7.53214699e-05 / +9.44071203e-08 | -0.00015456602 / -2.13459134e-05 | -0.000123243779 / +1.2665987e-07 |

其他五轴也有明显变化，尤其joint_2、joint_4、joint_5的终点偏置同时缩小；这是整套耦合系统对重力干预的响应，不能仅归为joint_3独立驱动变化。各轴仍有不同的运动瞬态和残余dq，完整数值保存在comparison中。

| 跨步指标 / rad/s | N25 | N26 |
|---|---:|---:|
| A FD−dq范围 | [−0.001435770,+0.000440215] | [−0.000066210,−0.000043344] |
| B FD−dq范围 | [−0.000217969,+0.001279773] | [−0.000275330,+0.000529332] |
| C FD−dq范围 | [−0.000233168,+0.001020514] | [−0.000188766,+0.000380960] |
| dq−独立body角速度投影最大绝对值 | 2.717624e−8 | 2.673219e−8 |
| body相对旋转FD−qFD最大绝对值 | 5.570216e−5 | 5.514821e−5 |

B的最大绝对FD−dq减小，但负端略更负，不能笼统说每个区间差异都减小。body角速度使用原getter COM twist，按link_2世界关节轴投影link_3−link_2角速度，不由dq回算。姿态FD使用原link_2/3相对旋转和实际相邻dt，保留float32 pose量化及有限差分误差。

最后Physics720→721，N26 qFD≈+1.788139e−6rad/s，当前dq≈+7.122337e−5；body相对旋转FD为0，瞬时body投影约+7.122335e−5。较小的区间位移／边界速度差异仍存在；区间平均速度与边界瞬时速度本就不必逐值相等。没有同步前getter、子步轨迹或独立drive输出，不能把这一差异直接判为PhysX bug，亦不能据此宣布N21严重约0.13rad/s的分离已解释。

## 9. 受力代理与解释边界

统一计算 `2000*e_q3 + 166*e_v3`，标记 **DIAGNOSTIC_PROXY_NOT_ACTUAL_DRIVE_TORQUE**。

| 指标 | N25 | N26 |
|---|---:|---:|
| B代理范围 / Nm | [−14.742342,−3.849414] | [−0.521872,+0.573619] |
| C代理范围 / Nm | [−14.290539,−14.001578] | [−0.016266,+0.086312] |
| projected joint_3 force范围 / Nm | [−7.866019,−0.275832] | [−0.438310,+0.444559] |
| abs代理超过30Nm样本 | 0 | 0 |
| external actuation输入 | 0 | 0 |
| 实际drive torque／饱和 | UNKNOWN | UNKNOWN |

projected joint force包含solver约束意义，不等于PD输出；代理低于maxForce不证明实际无饱和，也不能据此调maxForce。

**分类A：较强支持重力负载是N25持续位置偏置的重要来源。** 支持依据是唯一主动改变重力，真实Stage／Native参数一致、720目标逐项一致，A/C偏置由毫弧度缩小到约10⁻⁸/10⁻⁷rad，其他轴终点偏置也缩小。C末微小符号变化属于接近零的剩余响应，不强行归为新异常或修复。

这个对照改变了整个系统的自然初态和后续动力学；不声称q/dq被严格匹配。它不能分离所有轴的耦合／solver约束贡献，不能提供多seed统计显著性，更不能直接解释N21长程高构型、M3任务／接触下的严重末段超前。N21根因仍UNKNOWN。

## 10. 关闭及监督器实际结果

| 事实 | N26记录 |
|---|---|
| timeline.stop调用、返回 | 均true |
| STOPPED / source | STOPPED观察到；source_cleanup=OBSERVED，source_on_shutdown_returned=true |
| 诊断v2 | flush_returned、file_close_returned、file_closed均true，errors=[]；owner标签继承原合法callback |
| Camera release | NOT_APPLICABLE |
| App.close | app_close_begin边界观察到；返回NOT_OBSERVED，post_close_clock_evidence=UNKNOWN |
| target / Conda / supervisor实际exit | **0 / 0 / 0**；工具会话4372实际返回0 |
| 强杀／超时／残留 | 无强杀、未超时、remaining_owned_pids=[]；所属held-handle事实与事后定向查询一致 |
| ledger | 原流程reserved→process_created→completed；remaining_app_slots=0，milestone=MILESTONE_STOP |
| 两个兼容字段 | init_qualification=false；target_pose_protocol_qualification=false，未伪造旧资格 |
| Physics Stop | 原STOPPED合同PASS；独立SDK关闭后原生时钟未观测，PHYSICAL_STOP=STOP_UNCONFIRMED |

监督器修复在本次真实尾部得到验证，无需离线补写N26 ledger，没有尾部KeyError。独立review通过与supervisor退出0仍是两类事实；退出0和无残留不能替代SDK资源释放／App.close返回证据。N25原supervisor exit1、异常console、离线修复和报告保持，不因本次exit0回写历史。

`advance_allowed=true`是原监督器对本次证据/资源收尾的技术字段，不是新实验授权；milestone STOP与唯一slot已消耗仍生效，不进入第二个对照或C3。

## 11. 下一步、修改范围与交付检查

正式CR12 PD、目标生成、0.035rad、力矩／速度限制和MRTA配置不修改；零重力仅限显式隔离条件，不推广到正式训练、扫描或部署。约束净增量0，没有新硬停止、等待或检查范围扩张。

下一步建议先基于已保存的N21/N25紧凑构型及原模型做有限离线负载／方向比较，区分构型相关重力负载与N21后段速度分离；先形成具体假设，再决定是否申请新的单变量Native。当前证据不足以直接加重力补偿或调整PD。该建议本轮不实施，不自动读取N21大raw或开展第二个力矩／速度目标对照。

原4个隔离模块之外的既有源码、原资产和安装依赖未修改；新增测试及本轮材料已归档。Python AST、10项CPU、入口检查、唯一独立review、配对口径、图像检查、链接和git diff --check结果见delivery_checks。HEAD/branch/index只读对照，保留未提交工作。TASK_PROGRESS和REPORT_INDEX仅前置本轮摘要，原历史字节保留。

本轮**没有读取或全文hash N21大raw**；仅size/mtime核对。对历史证据只有非空预存digest且本轮允许的小文件才重新hash，null digest不会触发读取。N25短trace用于必要的compact投影和有界初始化引用，没有复制整份raw；原preflight、命令、trace、review、exit1、修复记录、报告和图片全部保留。logs受原ignore规则影响，仅本机材料，不声称fresh checkout自动带齐。

## 12. 辅助证据

| 结论／检查 | 文件 | 用途与限制 |
|---|---|---|
| N25真实基线 | [N25 review](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/attempt_01/independent_drive_review.json)、[N25 summary](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/native_summary.json) | 原review已通过，历史不重写 |
| 同步骤数值及原引用 | [n25_reference.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/repro/n25_reference.json)、[n25_initial_carrier_source.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/repro/n25_initial_carrier_source.json) | compact投影／有界prefix，无N21raw读取 |
| 冻结输入与命令 | [preflight.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/attempt_01/preflight.json)、[command.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/attempt_01/command.json) | 零重力及基线版本显式冻结 |
| CPU与实际入口 | [cpu_result.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/repro/cpu_result.json)、[cpu_tests.txt](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/repro/cpu_tests.txt)、[entry_cpu.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/repro/entry_cpu.json) | 10tests；CPU不代替Native |
| N26原生序列 | [probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/attempt_01/probe_trace.jsonl)、[drive_diagnostic.jsonl](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/attempt_01/drive_diagnostic.jsonl) | 实际source／commit／readback，722仅drain |
| 一次正式审阅 | [independent_drive_review.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/attempt_01/independent_drive_review.json) | verified/complete；不测实际drive饱和 |
| 配对及物理差异 | [comparison.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/repro/comparison.json)、[compare_native.py](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/repro/compare_native.py) | Stage三投影同一重力变化；Native参数/targets零差异 |
| 原始关闭／退出 | [result.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/attempt_01/result.json)、[supervisor_result.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/attempt_01/supervisor_result.json)、[supervisor_console.txt](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/repro/supervisor_console.txt)、[app_ledger.jsonl](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/repro/app_ledger.jsonl) | actualexit0与App.close未观察分开 |
| 来源与历史保护 | [baseline.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/repro/baseline.json)、[delivery_checks.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n26_zero_gravity/repro/delivery_checks.json) | 允许修改4模块；历史、index、链接核对 |

本轮完成一次实验、审阅和报告后停止，等待GPT独立审阅。C2未完成、三首请求与N50任务状态不因本实验升级，未进入C3。
