# S3-C2-N31 — High-Configuration Response Alignment and Sidecar Serialization Repair

日期：2026-11-20。工作区：`E:\Project\IsaacLab_HARL`。

## 1. 结论与证据等级

本轮完成现有Native记录离线对齐、一处Sidecar转换修复和13项CPU测试。**App、Native Physics、Camera、训练、optimizer、checkpoint、Git写操作均0**，不进入C3。未重新运行N21/N30或其Native reviewer，两个历史大raw读取/hash均0。

Physics3950的六轴actual q/dq、root、active position/velocity target逐项相等。3950–4016内取得**11个可靠共同样本**；N30有连续67个边界，N21为稀疏证据。joint_3共同样本最大target位置差0.000191033rad、速度差0.001183748rad/s，actual位置差0.000654131rad、dq差0.014083609rad/s。N21持续定位的v_target本身也从0.041753降至0.018793rad/s，因此N30的66步撤速并未形成与其显著分离的joint_3输入。

两次末段都出现约−0.13rad/s的FD−dq差异；joint_2/4/5也同步出现较大差异。对joint_3更接近任务“情况A”：输入判别力不足；对joint_2/5则观察到输入与响应差异并存，接近情况C的描述性现象。不能把整个系统归为“所有输入接近”或“撤速无作用”，也不是严格单变量因果实验。

生产仅在`_cr12_high_configuration_probe.py`的诊断调用处包一层已有`plain(...)`。新真实JSONL CPU测试通过，**未来Native仍未验证**。N30原sidecar缺陷、B类结果、verified=true/complete=false、撤速66/120、保持0/240均保持。

证据分层：N21/N30实际状态来自历史Native；差值/FD来自本轮离线运算；gravity是N27模型在保存状态上的计算；Sidecar测试仅为本轮CPU；饱和、速度约束激活、具体solver原因均UNKNOWN。

## 2. 来源、覆盖与身份

先读适用AgentRead/AGENTS、TASK_PROGRESS和REPORT_INDEX及N30/N29/N27主报告，并定向检查N24/N22提取代码、N25成功诊断调用。遵守约束净增量原则：没有新增控制门槛、等待、getter、同步或停止阈值。

| 来源 | 本轮用途 | 证据边界 |
|---|---|---|
| N21 `repro/tracking_analysis.json` | 原始reduction保存的六轴q/dq、previous committed command、FD和source_ref | 139608 bytes的compact；不是重读4GB raw |
| N22 `state_inputs.json` / `state_analysis.json` | 有界提取后已保存的原source、前一边界commit、link姿态与速度、相邻Physics | 本轮只读compact，保留原byte/sequence引用 |
| N24 `drive_analysis.json` | active target/readback/commit绑定、参数和单位 | 不用candidate替代active |
| N27 `selected_inputs.json` / `gravity_analysis.json` | 原生mass/COM及重力模型缓存 | 模型Nm不是drive实测 |
| N30 `independent_high_configuration_review.json` / `six_axis_response.csv` | 已缓存的4016边界状态及模型结果 | review未重跑；业务complete仍false |

共同Physics为`3950,3951,3970,3971,3980,3990,4000,4001,4010,4011,4016`。其余56个区间内边界没有足够的N21共同active/state组合，列在alignment.json的missing_common_boundaries，**不插值、不补0**。N21另存的前一边界仅用于真实相邻FD，不能自行补出缺少的active命令。

3980与3990的N21六轴q/dq、active和FD确实存在于N21原compact，引用由N24分析代码追溯取得；因此可以列入共同样本。它们的原root/link样本未在本轮可用compact中保存，link交叉核对和gravity填MISSING，未用邻点root替代。9个共同点FD由N22保存的实际相邻q/time重算；3980/3990的FD沿用N21保存的相邻差分记录，明确不声称本轮重算了缺失的前一状态。

N21的3800、4017、4018单列为补充，不把4018与N30的4016伪对齐；N30的4017为关闭drain，不当作撤速状态。两次sim_time都保留，以真实Physics对齐，无墙钟对齐或时间轴平移。

30项共有资产SHA一致，六轴Native drive/limits/friction/armature逐项一致，保存的scene setting字段一致。但N21为完整M3和工件场景，N30为单mounted CR12；Stage对象/prim身份、同场物体不同，不能扩大为所有物理细节相同。

## 3. Physics3950共同状态与active绑定

两次对应原r1/task29；N21 `/World/CR12_1` 与N30 `/World/CR12` 的六轴顺序保持。共同clock为`[3950,32.91666838340461]`，actual q为：

```
[-1.1239431785270426e-7, 0.23846013844013214, 0.4532792568206787,
 0.0007459314074367285, -0.6865528225898743, -0.18024221062660217]
```

actual dq为：

```
[-0.003420744789764285, 0.02500094845890999, 0.048822008073329926,
 -0.0024578894954174757, -0.07017860561609268, -0.013565868139266968]
```

两次root全4×4矩阵逐项相等；平移`(-4.853124618530273,-0.06200258433818817,0.05300074815750122)`，完整矩阵在alignment.rows[physics=3950]。这不是强制初始化或假定两场景确定性。

active来自Physics3949成功commit，command_id/generation2925。N21 source序号799108、前一commit798977；N30 source109920、boundary109930及switch.last_committed确认同一作用目标。六轴q/v target逐项相等；joint_3为0.4368608295917511rad与0.04175305366516113rad/s。

在边界n，active目标作用于已完成的(n−1,n] interval；边界n的新candidate/commit只作用于下一interval。N21有前一commit原事件时检查committed、generation和两setter readback；其余点保留原compact previous与source equality来源，注明没有独立per-call packet。N30沿用已通过的当前运行review绑定，并独立重算全部实际66个cosine目标及量化差分速度，与缓存active逐项一致；不重新调用reviewer。

N30 k67在Physics4016被拒绝，不能用于该边界响应。e_q统一为`active target−actual q`，e_v统一为`active velocity target−actual dq`；所有Delta统一为`N30−N21`。

## 4. joint_3输入与响应对比

单位rad、rad/s；表中每项都有保存的source_ref/commit或缓存boundary/source序号，见alignment.json。完整11点主表见joint3_alignment.csv。

| Physics | N21 active q | N30 active q | Δq target | N21 active v | N30 active v | Δv target |
|---|---:|---:|---:|---:|---:|---:|
| 3950 | 0.436860830 | 0.436860830 | 0.000000000 | 0.041753054 | 0.041753054 | 0.000000000 |
| 3970 | 0.443706691 | 0.443651021 | -0.000055671 | 0.039829016 | 0.038956404 | -0.000872612 |
| 3980 | 0.446896553 | 0.446753085 | -0.000143468 | 0.036706924 | 0.035637617 | -0.001069307 |
| 4000 | 0.452068359 | 0.451913327 | -0.000155032 | 0.025734901 | 0.026282072 | 0.000547171 |
| 4016 | 0.454976588 | 0.454805344 | -0.000171244 | 0.018793344 | 0.017609596 | -0.001183748 |

| Physics | N21 actual q | N30 actual q | Δactual q | N21 actual dq | N30 actual dq | Δactual dq |
|---|---:|---:|---:|---:|---:|---:|
| 3950 | 0.453279257 | 0.453279257 | 0.000000000 | 0.048822008 | 0.048822008 | 0.000000000 |
| 3970 | 0.461677611 | 0.461789250 | 0.000111639 | 0.114109933 | 0.121420965 | 0.007311031 |
| 3980 | 0.467054129 | 0.467433006 | 0.000378877 | 0.163359955 | 0.177443564 | 0.014083609 |
| 4000 | 0.480172276 | 0.480826199 | 0.000653923 | 0.198038951 | 0.198182210 | 0.000143260 |
| 4016 | 0.489702851 | 0.490307033 | 0.000604182 | 0.198513657 | 0.198547766 | 0.000034109 |

最大position target差出现在3990：−0.000191033rad。速度目标差并非始终同号：3970为−0.000872612，4000为+0.000547171，4016为−0.001183748rad/s。最大actual q差出现在4001：+0.000654131rad；最大dq差出现在3980：+0.014083609rad/s，约为该点N21 dq的8.62%，不能称为逐值相同。末边界dq差已缩至+0.000034109rad/s。

末端e_q：N21 −0.034726262、N30 −0.035501689rad；e_v：−0.179720312与−0.180938169rad/s。N30更早触发原候选条件，但两次停止时刻本身不是严格因果比较。

关键区别是“持续定位”不意味着速度目标保持不变：N21 joint_3 active v也大幅下降。N30在实际66步内的joint_3输入与它接近，不能声称完成了“正速度目标vs零速度目标”的对照。观察支持两次末段演化相近，并存在可量化的瞬态差异；不支持“撤速没有物理作用”。

## 5. FD−dq增长、真实时间与独立link核对

本轮从保存相邻q及sim_time计算FD，H实际为0.008333333767950535秒。N30重算3800–4016的217个FD，和缓存逐项一致；未将命令名义1/120当作已有实际时间。N21可重算的点也与N22/N24缓存一致。

| Physics | N21 FD3−dq3 | N30 FD3−dq3 | N30 FD3 | N30 dq3 | N30 v target3 | N30 model gravity3 Nm |
|---|---:|---:|---:|---:|---:|---:|
| 3950 | -0.004222239 | -0.004222239 | 0.044599769 | 0.048822008 | 0.041753054 | 30.174244725 |
| 3970 | -0.056746426 | -0.061679232 | 0.059741732 | 0.121420965 | 0.038956404 | 30.589784643 |
| 3980 | -0.092943031 | -0.102685038 | 0.074758526 | 0.177443564 | 0.035637617 | 30.848033559 |
| 4000 | -0.121424336 | -0.121556867 | 0.076625343 | 0.198182210 | 0.026282072 | 31.457764824 |
| 4016 | -0.132341776 | -0.132780004 | 0.065767762 | 0.198547766 | 0.017609596 | 31.883145378 |

N30 3800–3950尚有正负小幅波动，3950已达−0.004222239；不是到3980突然出现单点跳变。3950–3970的20次、3970–3980的10次变化均向更负发展；3980–4000为19次更负、1次轻微回退；4000–4016的16次均更负。共65/66次向负方向发展，最大单步变化−0.004977211发生在3979→3980。差异主要在3950–3980快速增长，之后持续累积但增幅变小。该分段是描述，不是新增异常阈值。

N30 FD3先从0.04460升至约0.082，随后降至0.06577；Native dq升至约0.19855并接近原maxVelocity0.200000003，而目标速度持续下降。N21共同稀疏点显示同向发展，3980分离较N30小约0.009742，4000以后非常接近。N21并非完整逐Physics数据，不能从这些点证明其每一步都单调。

位置侧和速度侧分别交叉核对。N21有link原样本时直接复用原URDF轴和SO(3)算法，重算link角速度投影及相对姿态差分；N30使用原始数值review缓存的独立link结果，与本轮q差分比较，没有假装从缺失link原字段重算一遍。

| Physics | 实验 | joint FD3 | link相对姿态FD3 | Native dq3 | link相对角速度3 |
|---|---|---:|---:|---:|---:|
| 3950 | N21 | 0.044599769 | 0.044588552 | 0.048822008 | 0.048821989 |
| 3950 | N30 | 0.044599769 | 0.044588552 | 0.048822008 | 0.048821989 |
| 3970 | N21 | 0.057363507 | 0.057343039 | 0.114109933 | 0.114109904 |
| 3970 | N30 | 0.059741732 | 0.059724334 | 0.121420965 | 0.121420942 |
| 4000 | N21 | 0.076614614 | 0.076579431 | 0.198038951 | 0.198038886 |
| 4000 | N30 | 0.076625343 | 0.076628930 | 0.198182210 | 0.198182181 |
| 4016 | N21 | 0.066171881 | 0.066204290 | 0.198513657 | 0.198513638 |
| 4016 | N30 | 0.065767762 | 0.065746121 | 0.198547766 | 0.198547751 |

例如4016，两次速度侧差均约1–2e−8rad/s，位置侧差约2–3e−5rad/s，但位置与速度两组相差约0.132rad/s。3980的N21 link值MISSING，不以N30补齐。

瞬时/边界速度与interval平均位移速度在数学上不要求相等；持续大幅分离值得解释，却不是PhysX Bug的充分证据。约束位置修正、隐式drive、多关节耦合、速度约束和状态发布离散时序仍是候选机制，本轮没有直接solver/substep/drive输出以区分它们。

## 6. 多关节关联与重力边界

11个共同样本的六轴最大绝对差如下；这些是样本统计，不是对缺失56点的全轨迹上界。

| 关节 | max abs Δq target | max abs Δv target | max abs Δactual q | max abs Δactual dq |
|---|---:|---:|---:|---:|
| joint_1 | 0.000132534 | 0.000483308 | 0.000079249 | 0.001241067 |
| joint_2 | 0.002712205 | 0.012078881 | 0.002628863 | 0.012575068 |
| joint_3 | 0.000191033 | 0.001183748 | 0.000654131 | 0.014083609 |
| joint_4 | 0.000237042 | 0.002030432 | 0.000297082 | 0.006542698 |
| joint_5 | 0.008315504 | 0.039875507 | 0.008362651 | 0.039702937 |
| joint_6 | 0.002133846 | 0.009843707 | 0.002045065 | 0.011644389 |

joint_2/5输入差并不小。4016 joint_5的Δv_target=+0.039875507、Δactual dq=+0.039702937、ΔFD=+0.039818285rad/s；但两次FD−dq仍约+0.0989。joint_2的Δv_target=−0.012078881、Δactual dq=−0.012575068、ΔFD=−0.012500881，其FD−dq也均约+0.0377。说明输入差异与响应差异并存，不能说系统普遍对输入不敏感；两场景和其他轴输入差异阻止了单变量因果归因。

| Physics | 实验 | joint_2 FD−dq | joint_3 FD−dq | joint_4 FD−dq | joint_5 FD−dq |
|---|---|---:|---:|---:|---:|
| 3950 | N21 | -0.002802988 | -0.004222239 | 0.001821431 | 0.004289251 |
| 3950 | N30 | -0.002802988 | -0.004222239 | 0.001821431 | 0.004289251 |
| 3970 | N21 | 0.013114258 | -0.056746426 | 0.037609534 | 0.048065576 |
| 3970 | N30 | 0.014841356 | -0.061679232 | 0.040458890 | 0.051419194 |
| 3980 | N21 | 0.025234462 | -0.092943031 | 0.060315453 | 0.075219515 |
| 3980 | N30 | 0.028266489 | -0.102685038 | 0.066943619 | 0.082646924 |
| 4016 | N21 | 0.037619956 | -0.132341776 | 0.086376065 | 0.098832655 |
| 4016 | N30 | 0.037694143 | -0.132780004 | 0.087676400 | 0.098948003 |

末边界必要量（rad、rad/s、Nm）：

| 轴 | 实验 | e_q | actual dq | v target | FD | model gravity |
|---|---|---:|---:|---:|---:|---:|
| joint_2 | N21 | -0.018156707 | -0.013759026 | 0.021089315 | 0.023860930 | 56.717925758 |
| joint_2 | N30 | -0.018240049 | -0.026334094 | 0.009010434 | 0.011360049 | 56.447935746 |
| joint_4 | N21 | -0.023841284 | -0.086080156 | -0.002838001 | 0.000295909 | 4.839195170 |
| joint_4 | N30 | -0.023901324 | -0.086046539 | -0.000807568 | 0.001629861 | 4.825596715 |
| joint_5 | N21 | -0.002634406 | -0.166195437 | -0.067527294 | -0.067362782 | 2.691134262 |
| joint_5 | N30 | -0.002681553 | -0.126492500 | -0.027651787 | -0.027544497 | 2.738409718 |

因此严重差异不是joint_3独有。joint_2/4甚至出现dq负而位置FD正的末状态。相关增长集中在相似高构型区间，但不由此确定某一种solver错误。

重力沿用N27模型；N30优先使用现有CSV。N21已有N27缓存直接复用，其余仅在完整q/root可用时调用同一N27模型，不新建Jacobian；缺root的3980/3990填MISSING。3950 gravity3均为+30.174244725Nm；4016为N21 +31.898930270、N30 +31.883145378Nm，对应静态hold均取负。相对maxForce30的模型比值分别约1.06330和1.06277。

N21补充点：3800 gravity3=+27.393502468；4017=+31.924303763、FD−dq=−0.132951606；4018=+31.949487144、FD−dq=−0.133545089。后两点超出共同撤速范围，不能填作N30响应。

`MODEL_GRAVITY_GENERALIZED_TORQUE`、`MODEL_GRAVITY_HOLD_COMPENSATION`、`DIAGNOSTIC_PD_PROXY_NOT_ACTUAL_TORQUE`分别标识。重力正向与超前方向一致，负载随构型增大；这支持重力参与，但不证明实际drive饱和。实际drive torque、饱和标志、速度限制激活均UNKNOWN。dq接近0.2和模型保持需求超过30Nm也不足以替代直接证据。

## 7. Sidecar最小修复与真实CPU回归

修改前用实际高构型CPU fixture运行4个合成boundary，真正的ProbeDiagnostic→TrackingDiagnostic→JSONL路径均遇到`Object of type ndarray is not JSON serializable`，文件只有CONFIGURATION/CLOSE。新增测试的修改前结果为1项预期失败（1.363秒），原错误和小JSONL保存在本轮before，不修改N30旧sidecar。

N25原成功调用先做`plain(row)`；该helper递归将ndarray转list、NumPy scalar转Python scalar，保持字典和原有值。N31只在高构型入口原diagnostic调用处复用同一转换：

```python
self.diagnostic.observe_boundary(self, plain(dict(...)))
```

它转换新建的诊断记录，不修改sample q/dq、target数学、setter/readback/commit、Journal整数合同或owner/close机制。没有全局Encoder、新Manager、字段删除、新getter或同步；没有把可选诊断改为控制门槛。原控制、drive、物理、120撤速/240保持、0.035条件均不改。

新增`source/isaaclab_tasks/test/test_cr12_high_configuration_sidecar.py`包含3项真实文件测试：

1. 实际高构型调用写入4条boundary，加CONFIGURATION/CLOSE共6条；检查顺序、唯一性、q/dq值与shape、source/owner、flush/close、sync仍4。
2. 真实ProbeDiagnostic/TrackingDiagnostic使用嵌套float32/float64数组、NumPy scalar、六轴q/dq及1×6 position/velocity target、source clock和boundary identity；写入3条、重读逐值核对。合成CPU关节target/commit在诊断开关两种路径相等，输入数组未变。
3. 实际文件流注入一次OSError，原非阻断语义保持，错误可见；诊断关闭、开启、写入失败三种模式的carrier target/返回/回调/source同步相等，关闭正常。没有mock json.dumps伪造成功。

最终3项均通过（10.503秒）；N25/N26原短回归10项通过（28.739秒）。其中旧测试输出的722 Physics等为SYNTHETIC fixture计数，不是本轮Native Physics。设备/几何/Physics端口均明确标注合成；真实的是诊断类、文件写入、flush/close和CPU控制数学。该修复尚未经过Native验证。

## 8. 唯一后续实验建议（未实施）

建议在**同一N30单CR12条件下，仅将joint_3的velocity target在local2925切换后置0**，与N30保存基线比较。理由来自本轮数据：原66步的joint_3 v差最多只有0.001184rad/s；零目标将制造明确不同的该轴速度输入，而非再比较两个本身都在下降且相近的v曲线。

所有六轴position target仍按原N30 cosine位置公式从本次最后committed q/v生成；其他五轴velocity target保持原量化位置差分。机器人、自然初态方法、原903运输/120观察/2925定位、质量/COM/重力、挂载/碰撞、PD/maxForce/maxVelocity/solver、原0.035等条件保持。不能把historical q/dq写为新初态；若切换状态有差异，报告差异并限制比较解释，不新增强制逐值相等门槛。

这**有意改变隔离Probe中joint_3的velocity-input实验定义**，不再对该轴宣称v_target是position target差分；下一轮必须明确授权这一实验分支及相应review期望，不能静默绕过现有120步数学合同，也不修改正式MRTA控制。本轮未实现该分支。其目标幅值0在既有命令速度范围内，position步长照旧；仍按原有效首错停止，不为取得完整窗口放宽条件。

建议预算至多App1、completed Physics5000、所属wall1800秒；沿用原监督/关闭及原120/240有限时域，到首错或资源额度即结束，不自动补跑。这是后续建议额度，不是本轮授权。

若零v输入使q3/FD/dq或分离增长明显变化，支持velocity输入参与；若仍接近N30，只能说本条件下对该输入变化敏感性有限，不能据此确定force饱和、速度限幅或solver位置修正。零v也不能单独区分这些机制，仍无直接drive输出。使用N30历史基线而非同时配对运行，还需保留场景/版本/切换状态及Sidecar修复的差异说明。仅提出此一项，不同时建议改重力、PD、力上限或solver。

## 9. 执行、保护与交付检查

HEAD保持`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`、branch main、index SHA256 `3dbfea261a220e2729ceb26c89610875081fd6283484e84971e57dbbfae6d6bb`。已有dirty/untracked保留。启动时285项direct inputs与N30冻结字节完全一致；修复后允许的生产差异只有上述一行，补充一个测试文件。runtime SHA256从N30的`3cf02e092c9cdbd20420846104ff4d09a2b92b9499ec92245921d3493ce587cd`变为`453362d176e8f065d15514460c0ee4efa350592545dc894d22ac6a6f475a72cc`。N30原冻结源码与原preflight/raw/review/result/sidecar/正式报告未改；未来获授权运行需生成新的当前源码freeze，不能回写旧preflight。

主要命令（工作目录为仓库根，解释器实际`C:\isaacenvs\isaac45_harl\python.exe`）：

```powershell
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/capture_baseline.py
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/analyze_alignment.py
$env:CR12_SIDECAR_CPU_EVIDENCE_DIR='E:/Project/IsaacLab_HARL/logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/after'
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_high_configuration_sidecar.py -v
$env:PYTHONPATH='E:/Project/IsaacLab_HARL/source/isaaclab_tasks/test'
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B -m unittest test_cr12_isolated_drive_probe test_cr12_isolated_drive_zero_gravity -v
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/final_checks.py
```

修改前真实失败使用同一discover命令加`-k actual_high_configuration_boundary_writer`，evidence目录为本轮before；日志保存为before_test.log。修改后最终日志为after_test.log，旧入口回归为compatibility_tests.log。

最终检查通过：来源/active绑定、FD/delta核算、66目标重算、生产单行差异、6个Python文件AST、16个报告相对链接、`git diff --check` exit0、HEAD/branch/index不变。104项历史身份无变化，其中97项小文件核对hash，7项null-digest大文件仅核对size/mtime，不重新hash。详情保存在final_checks.json。导航只前置N31摘要，旧正文逐字节保留。无图片，表中仅呈现真实保存点；不将稀疏折线冒称完整观测。生产不依赖本轮dated repro脚本。

## 10. 辅助证据对应

logs证据仅本机可取，遵守既有ignore规则；新checkout不自动包含。

| 结论／检查 | 文件 | 定位与限制 |
|---|---|---|
| 完整样本/六轴/来源/时钟 | [alignment.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/alignment.json) | summary、rows、supplement、N30_dense_window；MISSING保留 |
| joint_3对比 | [joint3_alignment.csv](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/joint3_alignment.csv) | 11个共同真实点；Delta=N30−N21 |
| 计算与定向核对 | [analyze_alignment.py](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/analyze_alignment.py) | 只读compact；不打开raw、不调用Native reviewer |
| 来源计算检查 | [analysis_checks.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/analysis_checks.json) | 3950身份、active、66cosine及217相邻FD |
| N21原compact | [tracking_analysis.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/repro/tracking_analysis.json) | selected_source_boundaries[1]；3980/3990可靠来源 |
| N22原有界样本 | [state_inputs.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/state_inputs.json) | 已保存source/commit与byte引用，无新raw读取 |
| N24 active绑定 | [drive_analysis.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n24_dual_target_drive/repro/drive_analysis.json) | r1 rows与参数 |
| N27模型依据 | [gravity_analysis.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n27_gravity_torque/repro/gravity_analysis.json) | model applied/hold，不是实际drive |
| N30原缓存review | [independent_high_configuration_review.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/attempt_01/independent_high_configuration_review.json) | verified=true、complete=false历史保留 |
| 修复前CPU失败 | [actual_entry.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/before/actual_entry.json) | 4条serialization TypeError；before JSONL仅config/close |
| 修复后真实writer | [actual_entry.jsonl](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/after/actual_entry.jsonl) | config+4 boundary+close；非Native |
| 嵌套NumPy与关节数学 | [nested_numpy.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/after/nested_numpy.json) | 实际JSONL读回及3次合成commit |
| 非阻断写入失败 | [optional_failure.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/after/optional_failure.json) | 实际file流OSError；执行不变 |
| 新测试/兼容结果 | [after_test.log](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/after_test.log) | 3项PASS；另compatibility_tests.log为10项PASS |
| 当前源码增量 | [source_changes.patch](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/source_changes.patch) | 单行生产转换与新增测试；N30冻结不变 |
| 保留/语法/链接/Git | [final_checks.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n31_response_alignment/repro/final_checks.json) | 历史与nav字节；null digest不全文hash |

完成本轮离线分析、最小修复和CPU验证后停止，等待GPT独立审阅。不启动下一次Native，不调驱动/控制，不进入C3。
