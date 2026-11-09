# CR12 Linear-Speed Contract and Planning-Margin Review — 源码、CPU与最小修订方案

日期：2026-11-04，Asia/Shanghai。状态：**SOURCE＋CPU完成，唯一规划裕量方案待用户/GPT审阅；未实施、未运行App，不自行签发REVIEW PASS。**

推荐保持原实际速度硬拒绝，将显式版本化共享执行profile的理想AGV规划峰值改为由现有验收谓词推导的 **0.08356571126164536 m/s**。此数不是用c758超界值加epsilon拟合出来的；它预留两端位置误差、目标量化及native–FD差的代数兼容裕量。适用范围仅为相邻主动目标消费端点，既不证明未来动力学必通过，也不把停车尾、arm或连续时间运动纳入该推导。生产阈值仍为 **0.1＋5e−6 m/s**。

## 开头八问

| 问题 | 结论与证据边界 |
|---|---|
| 1. 哪个量触发比较？ | r0 `/World/CR12_0/agv` 的root/AGV **link-origin、WORLD、瞬时三维线速度范数**；由native COM六维速度、当前姿态及COM偏置换点得到。不是carrier、COM、X分量或FD均值。 |
| 2. c758能复算到什么程度？ | 原向量和原表达式精确重现0.100045108213852>0.10000500000000001。原runtime仅保存generic首错；旧writer累计状态及首次Jacobian adapter未恢复。scalar速度与阈值不依赖这些状态，完整原执行状态重放未成立。 |
| 3. 0.1及5e−6来源？ | 0.1是10月10日明确列出的未作硬件标定的工程速度候选，随后有意用于实际包络；5e−6 m/s是历史数值比较假设。本次定向来源中未找到其作为动态跟踪误差界的依据。 |
| 4. 规划和actual同口径吗？ | 规划几何以AGV link-origin定义、通过实际M0转换carrier packet；正确换点后同WORLD/指定AGV点。解析端点导数、量化packet区间均值与native边界瞬时值是不同时间泛函，必须保留一次提交→下一边界消费的偏移。 |
| 5. 原裕量多少？ | r0解析峰0.0999365878991，量化AGV区间峰0.0999373120476 m/s；后者距实际门仅6.76879524e−5 m/s。量化有域内解析界，未来动态响应及持续峰值无可靠实测界。 |
| 6. 是代码错误还是合同问题？ | 未找到明确单位、坐标、参考点或时刻接线错误；actual守卫为有意设计。发现规划输入允许接近actual门、未显式留出响应兼容预算。generic日志遗漏details是诊断缺口，不是超速的物理原因。 |
| 7. 唯一主方案？ | 主动运输规划侧留裕量，actual门及其他保护全部保持；候选28次短编译通过。r0实际初态N1576→1885，r1N900保持。候选仍RUNTIME_UNVERIFIED，不能与原actual拼成新轨迹通过。 |
| 8. 下一轮怎样做？ | 新执行profile/规划策略版本、闭合compiler/reviewer/限额消费者、最小错误详情日志；建议另行授权一次fresh nearest四任务验证，business14100、physics14108、owned13000s。不给本轮或旧App2授权。 |

## 范围、证据与版本

仓库`E:\Project\IsaacLab_HARL`；解释器已确认`C:\isaacenvs\isaac45_harl\python.exe`，通过`D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B`运行纯CPU脚本。

缩写：E=`scripts/environments/`，D=`source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/`，G=`logs/scan_assignment/20261030_cr12_shared_task_evaluation/`，R_old=`G/repro/`，本轮R=`logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/`。授权为用户附件`96e8fda7-a6ec-442a-85a7-2f925e1c73a5/Pasted text.txt`。已读当前AGENTS及两份导航。

主要依据是[共享场景实际运行报告](CR12_SHARED_TASK_SCENARIO_AND_EVALUATION_ENTRY_RUNTIME_REPORT.md)、其attempt preflight/result、已有failure小包与localize helper。历史仅沿速度符号追溯[加速度审查](../../202610/20261021/CR12_ACCELERATION_CONSTRAINT_REVIEW_AND_REVISION_PLAN.md)，以及它直接指向的[10月10日方案](../../202610/20261010/CR12_WHEELLESS_MOBILE_BASE_FEASIBILITY_AND_MINIMAL_INTEGRATION_PLAN.md)和[10月10日实现报告](../../202610/20261010/CR12_NATIVE_ROOT_MOVE_AND_SCAN_IMPLEMENTATION_REPORT.md)。加速度DEVIATION不是本轮速度处置依据。

`sample_review.json`、`route_margin_review.json`核对其直接源码与旧attempt绑定版本，相关hash一致且CPU前后不变。候选仅在新R表达；正式E/Q/profile/scenario没有修改。冻结scenario SHA仍为`4e6663fec01814a0bcf56da8c9487e7e2f2941fc9d3189732bd16298e8c0b6ea`，目标矩阵字节、mask及站位不变。

证据标签：`SOURCE_CONFIRMED`为当前且版本核对过的源码事实；`PERSISTED_NATIVE_OBSERVATION`为旧运行实际保存的数值；`SOURCE_MATCHED_CPU_RECOMPUTATION`为原数学的离线计算；`NOMINAL/SYNTHETIC`为构造输入；`DESIGN_PROPOSAL`为待审未来行为；`UNKNOWN/RUNTIME_UNVERIFIED`不补成通过。

本轮没有重新遍历396,782,684字节raw。先查result/probe_result/review/metrics、现有小包及缓存，确认缺初始B0/A0/M0/plan后，仅一次读取当前raw的`[0,4194304)`，解析706条完整行，尾部6670字节不完整行跳过。提取c1/c2/c3样本、两次route_begin的固定参数/metrics/选定packets、admission及native context；没有复制整套targets/C/A数组。原整行range/SHA与缓存全流binding保存于`route_input_extract.json`。随后全部计算仅读取小包。没有第二次全流decode/hash，旧约1.879GB raw及其他历史raw内容读取0；本轮不创建attempt或额度。

## 原首错、对象和状态依赖

| 层次 | 本轮确认的事实 |
|---|---|
| 原runtime | c758、t=6.316666996106505s，`MOBILE_NATIVE / sequential_legacy_callback / PoseCheckError / Native mobile consistency failed`；没有持久化具体exception.details。 |
| 旧离线定位 | c757→c758 copied samples与已返回target755，经原TranslationGuardWriter数学首先拒绝`base_linear_speed_mps`；重新在c757选择COM Jacobian adapter，使用STOP分支以便诊断，不能称完整writer重放。 |
| 本轮独立算术 | 对原三维分量计算平方和平方根，与原`np.linalg.norm`一致；比较表达式保持`.1+5e-6`，不显示舍入、不以isclose改变判定。 |
| 原runtime顺序 | 共同capture原contact检查→slot clock/identity→root/body及COM一致性→FK/Jacobian/instantaneous twist→carrier检查→加速度RECORD事实→线速度→角速度/增量→root tracking/FD→slot receipt。 |
| 可分离状态 | scalar速度只使用当前root link三维向量，threshold是直接常量；不依赖Jacobian选择、writer maxima、历史计数或STOP/RECORD加速度处置。重算空间检查通过并不恢复原实例全部状态。 |
| 后序与r1 | r0速度拒绝后的tracking/FD等仅作离线计算；加速度RECORD事实此前已形成，离线STOP分支的加速度硬比较不代表原runtime处置。r1同样本离线通过，也不能补作r0先拒绝后原runtime未执行的验证。 |

身份为r0 root/body0路径`/World/CR12_0/agv`，carrier路径`/World/CR12_0Carrier`，local instance row0。`sample.identity.view_object_id`是读取代理，common_sync记录的articulation view是底层view；两种ID不同符合源码构造，不能互换判错。r1为相应`CR12_1`路径。getter原始float32经shape/dtype/finite校验，独立复制为float64；COM换点、pose及范数使用float64。JSON没有dtype属性，dtype结论来自原复制路径和已缓存758边界provenance验证，未声称摘取中的每行重新保有原getter descriptor。

r0 c758原link线速度向量（WORLD，m/s）：

```text
[0.1000449105679775,
 0.00008096962455258745,
 -0.00018163393581303796]
```

三维范数`0.100045108213852`；门限`0.10000500000000001`；超界`0.000040108213851988705 m/s`，为门限的`0.04010620854%`。相对名义0.1的差为`0.000045108213852 m/s`。XY范数`0.10004494333365738`也超界，Z分量增加范数约`1.6488e−7 m/s`，不是只因三维范数才失败。c757范数`0.09986530578827765`处于原门内。

last accepted仍c757；c758是已推进但未被原source合同接受的边界。755 accepted业务interval=62完整D12×12＋末块11；物理measurement756包含最后失败区间。C0、活动claim、makespan/AUC_H=null、第三请求仅CPU覆盖、资源PASS/41自然退出、STOP_UNCONFIRMED全部保持。旧长CPU03整体FAIL及独立短seam PASS保持。

## 速度量、参考点与时刻对应

所有下表三维分量都在WORLD；位置为m，线速度m/s，角速度rad/s。三维norm不等于XY norm或路线方向投影。

| 量 | 对象／参考点 | 三维分量与范数语义 | 时刻／采样 | dtype与来源 |
|---|---|---|---|---|
| ideal AGV reference | `A_i`的AGV link-origin | `s'(u)*delta/T`；全三维范数 | 按packet日程延迟一step的解析端点 | float64；原quintic及实际A0 |
| ideal carrier reference | `C_i=A_i inverse(M0)`的carrier origin | AGV端点速度减去对应`ω×lever` | 同一理想端点 | float64；实际M0 |
| float32 packet reference | `C^q_i`及`A^q_i=C^q_i M0` | 相邻pose差/H，linear部分是区间均值 | packet i−1→i；不是瞬时getter | packet float32，规范化转换/差分float64 |
| native carrier COM/link | carrier刚体COM及link-origin | native COM值，经当前COM偏置换点 | source boundary瞬时值 | getter float32→复制float64；本样本carrier COM偏置为0 |
| native root/AGV COM | articulation root/映射AGV body的COM | 原native线速度三分量 | c757/c758边界瞬时值 | float32 getter→float64；两路独立获取 |
| native root/AGV link | root link-origin／body0 link-origin | `v_COM + ω×(p_link−p_COM)` | 同boundary姿态/COM换点后的瞬时值 | float64派生；本次r0两路向量相同 |
| actual root/AGV/carrier FD | 各自相邻actual pose的同一link-origin | `(p_k−p_prev)/H`，角项为原SO(3) interval_twist | c757→c758平均值 | float64；H=`0.008333333767950535` |
| `base_linear_speed_mps` | **root link-origin** | **native换点后三维norm** | 当前c758端点 | RootMotionWriter._check_base_motion_limits |

根COM换点的正负号为`p_COM=p_link+R*c_local`，所以`v_link=v_COM−ω×(R*c_local)`。r0 c758：

| 数量 | 值 |
|---|---|
| local COM（m） | `[0.009847509674727917,0.0006037831190042198,0.6100607514381409]` |
| native COM v（m/s） | `[0.099591925740242,0.00027491041691973805,−0.00017487288278061897]` |
| native ω（rad/s） | `[0.00013783320900984108,−0.0006720701931044459,0.028513040393590927]` |
| `p_link` WORLD（m） | `[0.2225477397441864,−1.2499998807907104,0.052999913692474365]` |
| `p_COM` WORLD（m） | `[0.23229862628582185,−1.2484924586466923,0.6630606535669966]` |
| 换点项（m/s） | `[0.00045298482773549443,−0.0001939407923671506,−0.000006761053032419002]` |
| 换点项norm / COM norm | `0.0004928021884495451 / 0.09959245869498523 m/s` |
| link norm − COM norm | `0.0004526495188667684 m/s`，不同于换点向量norm |
| 重建残差 | 三分量全0；root/body COM、link两路数值也相等 |

ω_y与约0.610m的WORLD高度项给x方向贡献`0.00041000363925291133 m/s`；这是当前观测的算术分解，不解释小roll/pitch角速度的动力学成因。COM速度更小不能成为改选真值的理由。这里0.610m的COM杆臂与路线冻结M0的`3.35875776277069e−7 m`是不同参考点之间的量，不可混用。

实际初始M0不是单位阵：两机旋转部分本次为I，平移为`[−3.129243850708008e−7,1.1920928955078125e−7,−2.60770320892334e−8] m`。本轮从原route_begin提取而非用名义值补齐。

## packet日程与局部残差

route_begin为c2，t=0.01666666753590107s；packet0在c2提交、c3消费。对一般已记录index i：提交在b+i，下一边界b+i+1消费；对应理想轨迹参数为iH。c758的index755来自原target_return行，不由`completed−2`猜测。

| source | 原提交边界／packet | 对应packet区间 | 理想时间τ | 距c2实际时间 | r0 u / r1 u |
|---|---|---|---:|---:|---|
| c757 | c756／754 | 753→754 | 6.283333661034703s | 6.291666994802654s | 0.478426395939 / 0.837777777778 |
| c758 | c757／755 | 754→755 | 6.291666994802654s | 6.300000328570604s | 0.479060913706 / 0.838888888889 |

r0 source行sequence94237/94361、target755返回sequence94268；r1返回sequence94272，原byte range/SHA见小包。r1 c757 quaternion readback不与target逐位相同：z差1.490116119e−8、w差1.192092896e−7，XYZ相同；用原规范化pose计算rotation error为6.643364414138375e−9 rad，仍处原contract内。不能把正常小差异写成packet bit-exact。

原H用于native/FD/packet时间；逻辑业务dt=`1/120`只用于原逻辑映射和明确仍采用它的增量门；outer计数不替代任一dt。本轮没有为减小残差改分母。

r0 c758各向量比较如下；“差”保留所比较时间泛函，不统一命名为已识别tracking error：

| 量／比较 | 数值（m/s）与解释 |
|---|---|
| 同日程ideal AGV端点v | `[0.09958636143300952,−1.6959448661542566e−8,0]`；目标日程的解析导数，不是引擎保证的瞬时导数 |
| native − ideal端点 | `[0.0004585491349679838,0.000080986584001249,−0.00018163393581303796]`，norm0.000499816989114028 |
| quantized AGV packet均值 | `[0.09957610785598021,−9.17679218049764e−9,0]`；754→755 |
| native − packet均值 | 向量norm0.0005092390751721429；瞬时与区间均值不同，虽已对齐日程仍不是已标定动态误差界 |
| actual root FD | `[0.09957074599716648,0.000014305114000023916,0.00003576278500005979]` |
| native − actual root FD | norm0.0005258683593827471，原FD门0.0017；角残差0.0006892565888661397<0.0025 |
| native carrier换至冻结理想AGV点 | `[0.09957610559979031,−9.177090886457443e−9,0]`；使用actual carrier ω/R和原M0，点移项约`[−2.55784e−9,−9.17709e−9,0]` |
| root actual − 上述理想刚性映射 | `[0.0004688049681871864,0.00008097880164347392,−0.00018163393581303796]`，norm0.0005092411522565087；真实相对运动未假定为零 |

r1 c758同日程ideal端点速度norm0.021920050407992192，packet AGV均值0.02204239169976538；native root速度0.022006151092912648。native减解析端点／packet均值向量norm分别0.00009512391968159182／0.00005438743612454609；native–actual FD为0.00011160532865159015。r1这些数据只作离线对照。

`native−packetFD=(native−actualFD)+(actualFD−packetFD)`按向量分解成立；不能用两个norm直接相减代替。全局峰减c758 actual只能作裕量账目，不能叫c758跟踪误差。两点样本不足以确定持续超速、未来振荡峰值、唯一引擎原因或碰撞。

## 速度门、allowance及依赖

| 定义 | 最早直接确认出处／当前符号 | 用途、阶段和处置 |
|---|---|---|
| 0.1 m/s reference | 10/10可行性报告§候选限制（约212/304行）；E/_cr12_mobile_base_profile.py:26；planar compiler:536/571 | 未标定工程候选；现用于ideal时间律及float32 carrier/AGV输入speed检查。编译不满足即拒绝。 |
| 0.1＋5e−6 m/s actual | 10/10实现报告94–96行；E/_cr12_mobile_native.py:41–45,453–510 | 有意检查实际root link-origin绝对包络，覆盖transport及后续source；硬拒绝/poison，未改为DEVIATION。 |
| 5e−6 m/s | 同上及10/21审查33/46行 | 单端native速度比较假设；两端差/H产生约0.0012 m/s²加速度allowance。本次链条未找到测量误差分布或跟踪标定。 |
| 5e−6 m | native_pose_resolution_m；compiler/增量/中央witness等 | 不同量纲的pose数值假设；不能与5e−6 m/s互换。 |
| pose增量 | `.1*pc.DT+2*5e−6=0.0008433333333333334m` | 约束相邻实际位移；平均速度界约0.1011999947 m/s，不能单独给出0.100005瞬时上界。 |
| FD 0.0017 m/s、0.0025 rad/s | native THRESHOLDS；pair_metrics:374–379 | 同点native端点与pose区间差分的工程一致性门；不是绝对速度门。 |
| tracking 0.5mm/0.001rad | writer及planar.response_metrics:740–744 | root/carrier对carrier目标pose的误差管；不是packet@M0真值，也不由小pose误差推出小瞬时速度误差。 |
| consumption 1µm/1µrad；传播50µm | planar.response_metrics:735–749 | 主动目标消费及冻结M0映射一致性；前者仅row≤target_count，观察尾/arm不能借用。 |
| Aq、Wq及fresh residual | planar:564–574,628–673 | `Aq+||fresh v||/H+2*5e−6/H≤0.1`的单位是m/s²；命令初态兼容预算，非速度或未来动态误差界。 |
| 角速度0.15 rad/s | 原时间律与actual门`.15+5e−6` | 同路线的独立角速度预算，本轮不修改。中央signed ω需超过`.02+2*5e−6/H≈.0212`。 |

没有硬件标定不说明速度门毫无作用。保留它的本轮理由是：它直接限制当前实验声明的实际低速包络，能拦住各对象一致地快速运动而仍满足FK/contact/FD的情况；现有任务没有要求提高执行速度，规划侧存在可验证的兼容修订。其代价是较长路线、更多idle/source/joint预算；未来若另有任务依据仍可独立重审，不把工程线永久称为安全极限。

具体消费者如下，改变处置不能只绕过writer第一处：

| 消费者 | 当前路径与行为 | 本候选影响 |
|---|---|---|
| writer | mobile_native._check_base_motion_limits；TranslationGuardWriter.check_next | 原speed、increment、finite/identity/clock及poison保持。 |
| pair／response | identifiable_translation_contract.pair_metrics；planar.response_metrics | 重复消费实际速度门，且FD/身份/传播各自保持；不catch-and-continue。 |
| fresh admission | planar.admission_metrics先source/pair再plan equality/residual | 新plan需显式传入；原fresh拒绝不变。 |
| M2 dispatcher | multi_robot_runtime._source_checks先writer再validate_slot_source | 原失败顺序与source资格不变。 |
| M2独立reviewer | numeric sink在route_begin重新编译，在slot_source调用validate_slot_source | 必须按新policy重建相同N/packets；common源采集验证不等于被writer拒绝行已完成speed/response验收。 |
| snapshot／preflight | writer thresholds；mounted_transfer_contract.native_thresholds；shared profile manifest和源码hash | actual常量不改；新规划常量、推导版本、N/cap/H进入新manifest。 |
| 旧interval几何 | transport_envelope_interval.CachedEnvelopeGeometry.interval使用`.1*duration`条件包络 | 是旧motion路径直接消费者，未发现当前M2调用它；不能声称当前M2共同几何依赖此式。 |

contact约束当前接触对，FK和两路twist约束来源／运动一致性，tracking约束位置管，FD约束两类估计差；它们均不能单独代替绝对瞬时速度上界。原generic“consistency failed”在此对应的是**实际运行包络拒绝**，不是已证明的传感来源错误或命令本身越界。

## 原路线裕量

原quintic为`s=10u³−15u⁴+6u⁵`，`s'=30u²(1−u)²`；直线理想峰`1.875d/T`。原正式compiler两次重建，目标完整float32 SHA、保存的metrics/quantization/M0及全部选定packet均精确一致。

| 原实际路线 | d（m） | N／targets | T（s） | ideal AGV峰（m/s） | float32 AGV区间峰（m/s） | 距actual门（m/s） |
|---|---:|---:|---:|---:|---:|---:|
| r0 initial→t1 | 0.7000003144145114 | 1576／1579 | 13.133334018290043 | 0.0999365878991 | 0.0999373120476 | 0.0000676879524 |
| r1 initial→t2 | 0.3000003144145249 | 900／903 | 7.500000391155481 | 0.0750000746921 | 0.0749999201976 | 0.0250050798024 |

r0量化AGV峰在packet787→788附近，c758消费的是754→755，并非峰点；局部packet均值0.099576107856距actual门约0.000428892144，仍小于本次native与该均值的向量差。该观察说明当前预算不足以从输入上推出实际门通过，不是一个可推广的误差标定。

原4m坐标域给carrier位置量化界`√3·2^-24·4=4.1295309247228556e−7m`；归一化quaternion角误差界`4.768372150465518e−7rad`；经实际M0得到AGV界`4.129532526303553e−7m`。这些量化界覆盖声明域，和5e−6 m/s allowance不是同一推导。未来真实相对运动、瞬时响应和连续时间峰值仍UNKNOWN。

## 唯一主候选：保持actual门，为主动运输规划留出兼容裕量

先定义相互独立的已存在数值谓词，避免用包含速度门的总`response.passed`作循环前提。在相邻主动目标消费端点k−1/k，设量化理想AGV参考为`a^q_i=C^q_i M0`，实际root位置为`r_i`。

由原carrier↔root≤0.5mm、root↔AGV≤10µm，baseline冻结M0杆臂满足`L≤0.00051m`。每个主动消费端点由root↔AGV≤10µm、AGV↔actual carrier@M0≤50µm、actual carrier↔packet≤1µm且旋转≤1µrad，得到：

```text
E_obs = 10e-6 + 50e-6 + 1e-6 + 2 L_max sin(1e-6/2)
      = 0.00006100051 m
||r_i - a_i^q|| <= E_obs

||v_root_native(k)||
 <= ||(a_k^q - a_(k-1)^q)/H|| + 2 E_obs/H + 0.0017
```

最后一项需要原same-point native–actual-FD谓词独立成立。首端baseline由`M0=C0^-1 A0`和packet0=B0精确冻结给出更紧root误差≤10µm，统一E_obs是保守包含。最后两个重复packet仍属于主动消费；之后无提交观察尾没有1µm消费谓词，不推广此证明。

为把ideal AGV峰值转为quantized AGV区间速度，再单列原量化层：

```text
e_theta = 4 asin((2*2^-24)/(1-2*2^-24))
e_q = sqrt(3)*2^-24*4 + 2 L_max sin(e_theta/2)
    = 4.131962794519593e-7 m
2 E_obs/H = 0.014640121636458156 m/s
2 e_q/H   = 0.00009916710189650283 m/s

V_plan = (0.1+5e-6) - 0.0017 - 2(E_obs+e_q)/H
       = 0.08356571126164536 m/s
允许的quantized AGV interval上界 = V_plan+2e_q/H
                                 = 0.08366487836354186 m/s
```

第一项位置误差是quantized reference到实际root，第二项是ideal reference到quantized reference；不是重复扣同一误差。公式给出既有验收集合的充分兼容界，不是PhysX未来响应预测或动态误差标定。0.0835657也不是新actual阈值。float64标量分解已核对，未声称覆盖所有浮点运算的定向舍入证明；逐次正式编译仍需验证实际序列及原严格比较。

候选只把新profile的N规则线速分母改为V_plan：

```text
N=max(900, ceil(max(900H, 1.875d/V_plan, 1.875|shortest_dyaw|/0.15)/H))
targets=N+3
```

actual `.100005`、angular门、pose/FD/contact/source、PD/DLS/trust、quintic、float32转换、M0、末重复、中央witness及原加速度处置保持。N由一个预先计算的V_plan一次求得，没有扫N或阈值寻找历史通过点。相同旧c758向量仍被原守卫拒绝；不能用加长后的reference减旧actual构造“新轨迹成功”。

不选“超界值加epsilon”，因为缺测量或跟踪标定；不选全局warning/复制DEVIATION，因为改变实际包络及重复消费者语义且无本轮必要性；不选保持饱和输入再重跑，因为没有处理输入与实际验收之间的预算缺口。若未来在此候选下仍失败，只需由同一四任务运行已保存的相邻source/packet/真实exception.details判别哪个前提或phase失败，不预先拆出新的孤立App或进行动力学参数搜索。

## 候选CPU与有限预算传播

当前正式compiler**没有**proposal参数。本轮新R通过AST仅复制该单一函数到候选命名空间：增加两个必需kw参数`proposal_v_plan/proposal_route_cap`、替换N分母、替换显式route cap三处；其余函数体和辅助函数仍使用原实现。保存可审阅diff及源码hash，原正式函数对象和文件未改。该原型不是生产可接入接口，下一轮须用正式参数和版本选择替代AST。

候选共28次短编译：2个保存的真实c2初态＋13合法边各名义/外向原容差边界，共26个SYNTHETIC初态。后者位置为0.5mm以内、yaw为0.001rad以内的边界见证，有限样例而非全部容差域穷举；其fresh residual使用显式零初速假设，不能代替未来实际初速。

| 两个实际初态候选 | r0→t1 | r1→t2 |
|---|---:|---:|
| N／targets／含首次观察measurements | 1885／1888／2008 | 900／903／1023 |
| T | 15.708334152586758s | 7.500000391155481s |
| ideal AGV峰 | 0.08355440982970647m/s | 0.07500007469207251m/s |
| float32 AGV区间峰 | 0.08355616878984742m/s | 0.07499992019756674m/s |
| 原linear Aq / angular Wq | 0.0401647029731 / 0.0321728837548 | 0.0545780110331 / 0.0480212009994 |
| 真实c2 AGV fresh线加速度预算余量 | 0.043283040157m/s² | 0.028869732097m/s² |
| ideal＋全部兼容项的条件root界 | 0.09999369856806112m/s | 0.09143936343042716m/s |
| 实际packet峰＋观测/FD项的条件root界 | 0.09989629042630557m/s | 0.09134004183402489m/s |

除显式采用候选route cap外，其余原数值guard（输入speed/Aq/Wq、Log域、固定站位、首次packet身份、末重复和中央witness）通过；未称候选通过旧3035/2854 cap。28例最小linear witness margin=0.0437981364787m/s、最小angular margin=0.00267170017076rad/s，均为扣原阈值后的余量；不能因减速忽略角witness。r0原T增加约2.5750001343s，r1不变。没有新native source、业务消费或C。

13边的纯计数传播如下。上界采用原位置/yaw容差，未扩起点域；candidate compiler在对应名义/外向例上作了实际量化检查。

| robot | from→to | 候选名义targets | 原容差上界targets |
|---|---|---:|---:|
| r0 | initial→t0 | 3628 | 3630 |
| r0 | initial→t1 | 1888 | 1890 |
| r0 | t0→t1 / t1→t0 | 3412 | 3413 |
| r1 | initial→t0 | 3628 | 3630 |
| r1 | initial→t2 | 903 | 903 |
| r1 | initial→t3 | 1754 | 1755 |
| r1 | t0→t2 / t2→t0 | 3412 | 3413 |
| r1 | t0→t3 / t3→t0 | 3393 | 3395 |
| r1 | t2→t3 / t3→t2 | 946 | 947 |

冻结目标和pair允许两种共享归属、共10种“归属＋合法顺序”组合。逐链延续原预算式`end=12*ceil((previous_end+bounded_targets+first_only120+1800+1)/12)`；团队取两链最大值。1800仍是960定位＋600采集＋240 OFF，tail1…12含末反馈。原方法对v=.1复算回12696/12704及96160 getter，确认口径一致。

| 额度／口径 | 旧v1 | 唯一候选建议（非授权） |
|---|---:|---:|
| first / later route cap | 3035 / 2854 | 紧上界3630 / 3413，显式新执行policy持有 |
| business / D12 | 12696 / 1058 | 14100 / 1175 |
| source / 两机source rows | 12700 / 25400 | 14104 / 28208 |
| physics，含init4与drain4 | 12704 | 14108 |
| 每机carrier lifetime | [5887,7157] | [7043,8563] |
| 联立carrier aggregate | 8737 | 10453；不是把每机独立最大值相加 |
| 每种joint setter/commit/feedback | [10999,11673] | [12093,13077]，含本人完成后的idle |
| 每机每种target getter | [23703,24377] | [26201,27185] |
| getter总额，两机×两kind | 96160 | 106772 |
| 最早首次arm业务区间 | [1697,1023] | [2007,1023]；用于保守joint额度，非预测发生时刻 |
| 原逻辑时长 / native评价H | 105.8 / 105.8000055179s | 117.5 / 117.50000612810254s |
| request wall（各ordinal） | [4500,4500,4500]s | [5000,5000,5000]s |
| PLAY / owned / PLAY outer | 11000s / 11500s / 17740 | 12500s / 13000s / 19144 |

getter沿原`source+joint+4`保守口径；joint以`business−(最短合法first targets+120)`计，[1887+120,903+120]之前仍被动运输。个体最大值不是一次真实运行的精确用量；不改请求[2,3]、总任务4、Camera query/OFF/opportunity各机[2400,3600]且耦合4800、4份RGBA/4915200字节。constructor180s、stage120s/120outer、Camera init每机30s/120机会、closing60s、capture60s、OFF30s、tail10s和owner释放1s保持。

墙钟建议复用原budget02的工程估算：`ceil(1734.046*max(source/3194,sum(joint)/4338)*1.20/500)*500`得到PLAY12500s，owned再加500s。输入是已缓存历史小结果数字，没有重读旧raw；这不是吞吐保证。建议**新独立组一次fresh App、累计owned上限13000s**，不设本轮额度、不借旧App2；未来是否授权仍由新任务决定。旧H和旧null指标永久保持；未来版本H不同须在评估身份中披露，不能混成同一公平基线或事后改H改善AUC。

## CPU执行、失败修复与保护

| 本轮证据 | 范围与结果 |
|---|---|
| sample_review.json | 38项短检查PASS：两机两边界原/独立norm、WORLD换点；原threshold内/等/nextafter外；NaN/±Inf；float32独立复制、错dtype/shape；错clock/view/path；纯平移和旋转偏置SYNTHETIC。旧c758仍原拒绝。 |
| contact_review.json | 2个SYNTHETIC端口例：原MountedNumpyAdapter.read_contacts接受0.05N，拒绝0.2N，原线0.1N不改。不证明真实接触mapping或碰撞自由。 |
| route_margin_review.json | 未修改正式compiler 2次，3.905s；旧targets SHA及固定参数精确匹配。 |
| single_margin_candidate_cpu.json | 唯一候选、28编译、65.0366s，通过上述原数值guard；生产函数未改、参数搜索0。 |
| margin_budget.json | 12项短算术/反例及13边10组合传播PASS；包含旧预算复现、D12、四唯一task、finite域、FD本身不能限制绝对速度的反例。 |
| reference_quantity_alignment.json | 对同boundary、日程解析端点／packet均值／冻结M0刚性映射作独立向量差，原输入hash绑定。是数值归约，不另计为native验证。 |
| source_contract_audit.json | 12项消费者的源码审计、两个独立标量断言，未运行正式suite。 |

这些检查有重叠，不累加为一个“全链测试总数”，未重跑8798步CPU或旧suite。候选只变输入时间律，原source/finite/contact/clock/实际包络检查函数未改；AST diff及上述拒绝例共同约束“候选不掩盖其他错误”，不将无碰撞或未来成功写成已验证。

普通工具失败保留：sample脚本01曾错误要求r1 quaternion逐位相等，改为记录真实差并调用原pose门；02为脚本参数重名，03成功。route脚本曾语法错误及carrier字段名错误，均只修新R脚本，失败日志保留，03成功。一次conda多行`-c`和一次嵌套shell引号导致的纯算术命令失败，改文件式脚本后完成；没有改样本/旧结果或隐去物理错误。候选28编译本身无调参重试。

实际命令统一在仓库根运行，前缀完整为：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B <script>
```

`<script>`依次为R下`protection.py baseline`、`extract_route_inputs.py`（仅执行一次）、`sample_review.py`、`contact_review.py`、`route_margin_review.py`、`single_margin_candidate_cpu.py`、`margin_budget.py`、`align_reference_quantities.py`；末尾为`protection.py check`和本轮文档检查脚本。对应JSON/日志保存最终范围及失败，不需要运行任何App即可复算；已有exclusive输出不覆盖，重演应另定未占用输出路径。

## 下一轮最小实施清单与一次fresh验证目标

以下全部为DESIGN_PROPOSAL。本轮生产/Q/profile/scenario写入0，App/physics/native getter/setter/render/Camera操作0，策略网络/训练/checkpoint/Git写0。

1. **正式规划输入端口与版本。** 建议显式`cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2`及`active_consumption_linear_margin_v1`，冻结场景JSON/goal/mask仍同一身份。planar compiler新增受版本约束的planning contract，输出V_plan、E_obs/e_q、N、targets、caps及policy hash。保留v1原分母/拒绝行为；正式实现不能导入本轮dated repro或使用AST/monkeypatch。旧scenario类first/later cap、profile/H应与执行policy分离或按显式版本选择，不能修改冻结任务文件来偷渡路线额度。
2. **注册与限额闭合。** 新profile/薄entry/supervision复用原执行循环；修改shared scenario的execution身份解析、planar各分派以及acceleration、arm contract/session/adapter、mounted adapter/scene、sleep override的显式allowlist。更新M2 native/control/numeric reviewer中复制的source/joint/carrier额度、shared evaluation stream中horizon常量。bridge/authority/nearest/D12算法不变，已有contract参数路径优先复用。
3. **独立复核及owned范围。** multi_robot_review按新profile分派；共享监督的ENTRY/SELF/REQUIRED/CPU/direct input和新manifest一致；two_task_run_group、carrier_poisson_reference supervisor、role_aware_closeout登记新显式范围。新1次/13000s不能沿用旧shared的2次/23000s硬编码。数值reviewer按同一planning contract重建targets；评价输出记录新H/执行版本，不改原结果。
4. **最小首错记录。** 在原异常收口处保存真实`exception.details`的metric/actual/threshold、slot robot/phase、当前/previous source引用和已存在target引用；继续保留generic/category/where。只取已复制信息，不新getter、不补写旧exception、不加日志平台、不改变失败顺序或source资格。
5. **正式CPU。** 接入后重做两实际输入重建对照、一个候选的13边名义/容差见证、cap/H/计数前置边界、旧v1默认拒绝、reviewer同policy重建、错误详情保存及有限非finite/clock/identity/contact反例。检查实际M0杠杆域与原量化界前提。无需重开第三请求长链或全部旧suite；若新代码真正触及其合同，再针对那个接口验证。
6. **唯一fresh运行。** 若另获授权，原nearest与冻结四任务场景，按上表新独立额度运行一次，目标仍是合法四C/数据/逐binding交付/两类退役/唯一团队terminal及独立复核/资源收口。实际选择、单C/idle、第三请求由运行决定，不强制覆盖。任一原source/几何/接触/actual速度/控制错误、预算或关闭条件按原合同停止，保留partial；不自动调V_plan、放门或重启筛成功。

关键未验证量很具体：**新时间律下，主动消费端点的实际root相对参考pose与native–FD差能否同时满足原谓词，以及进入观察/arm后原门是否成立。** 同一四任务fresh运行已有相邻source、packet和phase足以判别；补上真实exception.details即可保留首个失败分量，不要求先解释全部PhysX内部原因。未来若失败，再按所属phase和具体谓词决定是否需独立合同审查；本轮不扩大为参数调优。

## 交付保护与停止

本轮定向baseline只覆盖直接源码、小证据、原报告、AGENTS、冻结配置与URDF；保护检查对raw只做stat，不建立全仓/全安装库存。本轮唯一额外取证读取是前述当前raw的4MiB，与保护检查分开记账。最终`protection_final.json`核对这些输入、HEAD/index及历史raw长度/mtime。导航仅新增本轮交接和CR12当前报告，更新前按字节归档TASK_PROGRESS，原正文保持。没有改AGENTS、资产、installed或真实用户配置，没有清理已有dirty/untracked。

本轮结束于SOURCE＋CPU和待审主方案；不进入生产实施或运行。旧运行仍0/4 C有效失败前缀，c758未获原source接受，旧第三请求runtime未执行，旧资源及STOP_UNCONFIRMED不回写。

## 辅助证据

| 结论 | 位置 | 范围／限制 |
|---|---|---|
| 原运行与原首错 | [原主报告](CR12_SHARED_TASK_SCENARIO_AND_EVALUATION_ENTRY_RUNTIME_REPORT.md)、[旧定位](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/failure_source_localization_01.json) | 原generic错误与具名CPU推断分层；旧事实不改 |
| 本轮样本／原边界 | [sample_review.json](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/sample_review.json)、[sample_review.py](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/sample_review.py)、[contact_review.json](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/contact_review.json) | 38＋2各自短检查，非native复跑 |
| 唯一定向提取 | [route_input_extract.json](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/route_input_extract.json)、[提取脚本](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/extract_route_inputs.py) | 一次4MiB，原行range/SHA和全流缓存binding |
| 原路线与时刻对齐 | [route_margin_review.json](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/route_margin_review.json)、[reference_quantity_alignment.json](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/reference_quantity_alignment.json) | 原targets精确重建、端点/均值/刚性映射分开 |
| 来源及消费者 | [source_contract_audit.json](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/source_contract_audit.json) | 当前符号、直接历史出处及适用边界 |
| 唯一候选CPU | [single_margin_candidate_cpu.json](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/single_margin_candidate_cpu.json)、[候选脚本](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/single_margin_candidate_cpu.py)、[单函数diff](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/single_margin_candidate_compiler.diff) | 28编译/原数学保留；不是生产参数端口或动态成功 |
| 裕量与预算 | [margin_budget.json](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/margin_budget.json)、[margin_budget.py](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/margin_budget.py) | 条件推导、13边10组合、旧预算复现、新额度仅建议 |
| 定向保护／文档 | [protection_final.json](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/protection_final.json)、[documentation_closeout.json](../../../../../../../../logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/documentation_closeout.json) | 原输入、HEAD/index、raw stat、归档和本次链接 |

logs证据受原忽略规则影响，属于本机可取材料；未修改ignore或提交，不暗示新checkout自动携带这些文件。
