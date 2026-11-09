# CR12 Shared-Task Scenario and Evaluation Entry — 源码设计与CPU验证

日期：2026-10-30，Asia/Shanghai。仓库 `E:\Project\IsaacLab_HARL`；固定环境 `C:\isaacenvs\isaac45_harl`。新产物仅在 `logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/` 与本报告/导航。E=`scripts/environments/`；T=`source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`。

**唯一建议是固定 E1/M2/N4 的一个共享任务＋三个声明工作区任务，主方法保留原 nearest；下一轮最重要的实施点是把不可变 scenario 的 task→WORLD goal 与 (robot,task)→执行站位接入原入口，并兑现其允许的第三次移动请求。** 本轮已完成具体输入、正式软件CPU链、有限纯数值检查、指标原型和有界建议；新场景始终为 **NEW_SCENARIO_RUNTIME_UNVERIFIED**。本报告待用户/GPT审阅，不自行签发 REVIEW PASS 或运行许可。

前轮分区M2完整结果已获本次用户/GPT限定接受：3194真实边界、266 D12、四C/四RGBA/逐请求退役/唯一ACK及独立复核和资源收口。它作为 **ACCEPTED_RUNTIME_REFERENCE**，不回写其形成时待审文字、App1失败、旧额度、相同PNG像素、局部wall UNKNOWN或STOP_UNCONFIRMED。

## 开头八问

| 问题 | 本轮答案 |
|---|---|
| 工程成功为什么不足以比较策略效果？ | 原pair分区每机恰好两任务，固定时长强对称；已证明共同时间和执行链，却没有跨机器人共同候选、明确分配代价差或多实例统计证据。工程可靠性不是算法性能优势。 |
| 新增哪种合法选择？ | 固定task0同时对r0/r1合法，目标完全相同；其余t1只r0、t2/t3只r1。完整归属可为2/2或1/3，不能由quota2暗中排除后者。 |
| 共享pair有执行输入吗？ | 有，五pair均给出WORLD站位、同源近零q见证、固定Scanner SE(3)及原FK/限位/5°trust/首proposal、原路线数值检查；有限原AABB样点包含替代归属。均为NOMINAL，不能称native动态验证。 |
| 哪些差异会被固定阶段抹平？ | .3m与.35m路线均落N=900；不能由距离差断言完成错开。主线两条初始路线targets1578/903差675，经名义600定位、1capture、30OFF和D12后，首C差684区间；实际定位/Camera可改变顺序，不能保证单C必然出现。 |
| baseline与resolver分别做什么？ | nearest按robot index、当前cost、批内去重给proposal；原resolver做当前资格与冲突仲裁；唯一authority维护ownership/C/terminal。只在合法decision-valid行调用方法，forced continuation不是新决策。 |
| 不均衡是否被硬编码阻止？ | canonical domain/adapter支持1/3，CPU已执行；当前真实runtime、arm continuation和mobile Camera仍只支持两请求/一次续接，必须显式扩展，不能改数字就宣称第三请求已支持。 |
| 哪些已真实执行软件，哪些是候选？ | 原domain/facade/solver/resolver/adapter/authority及SingleViewRequest FSM为CPU_CANONICAL；physical/time/frame/OFF/设备guard为明确SYNTHETIC端口；FK、路线和有限几何为NOMINAL；生产入口/评估schema/预算均DESIGN_PROPOSAL。 |
| 下一轮最重要实施点？ | 同一immutable scenario贯穿原problem、claim→request、pair station、轨迹、Camera quota及reviewer，并保留同controller第三次transport/retarget身份连续性。不是另写authority或重做握手。 |

本轮 App、真实physics/native/render/Camera/控制提交、真实App内claim/C/receipt/退役、生产/Q/profile修改、策略网络forward/训练/checkpoint/Git写均 **0**。调用了获准的纯FK `KinematicModel.forward` 与数值控制预览，不能把它与神经网络forward或真实控制执行混为一谈。没有创建attempt、重跑旧266块或完整raw、继承旧2/2额度。

## 从工程参考到实验问题

| 层次 | 已有/本轮含义 | 不作的推论 |
|---|---|---|
| ACCEPTED_RUNTIME_REFERENCE | 同一物理时钟、独立控制、同块双C、连续两请求和data/receipt归属 | 原partition不证明共享竞争、1/3执行或策略优越 |
| 本轮实验条件 | 一个真正共同候选、不同合法归属/顺序有可算成本差、名义非对称时长、空闲行重选时peer继续 | 共享候选不等于nearest必有raw冲突；名义错开不等于native必错开 |
| 后续独立主线 | 执行无进展后的release/failed-pair/reassign，多实例/固定规模/seed，学习策略与lifecycle消融 | 普通C后领新task不叫失败任务重分配；这些不是本次正常共享场景的前置 |

## 唯一主数值场景

![NOMINAL共享任务站位示意](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/shared_scenario.svg)

## 输入与一次有据的开发修订

初始 AGV link-origin `(x,y,z,yaw)` 为 r0 `(-.1,-1.25,.053,0)`、r1 `(-.1,+1.25,.053,0)`，单位 m/rad。候选初始carrier与AGV名义重合，`M0=I`；实际运行仍必须从原getter取得M0，CPU没有把名义关系当实际mount证据。

| task | 合法机器人 | AGV link-origin WORLD站位 | 固定Scanner WORLD目标来源 |
|---|---|---|---|
| 0 | r0、r1 | `(.4,0,.053,.8)` | 同一站位和同一q的原FK；两pair只引用同一个task goal hash |
| 1 | r0 | `(.6,-1.25,.053,.2)` | 同下 |
| 2 | r1 | `(.2,1.25,.053,.2)` | 同下 |
| 3 | r1 | `(.55,1.25,.053,-.2)` | 同下 |

所有task采用同一名义q(deg) `[0,.5,-.5,0,.5,0]`，只是固定目标的来源与可达见证，不是runtime直接joint命令。原 `KinematicModel.from_derived_urdf → forward → scanner_from_ee` 生成一次完整 `T_WS`，记录16个float64、little-endian bytes和SHA；坐标采用列向量 `T_AB` 表示B在A中，WORLD Z-up，Scanner目标WXYZ与carrier包XYZW明确区分。每个pair保存站位和目标hash，不允许winner-specific goal覆盖。合规配对范围为固定工作区实验选择，不宣称另外三个禁配pair在硬件上不可达。

最初开发提议保持这些XYZ、所有yaw=0。实际源码 `_cr12_task_station_planar_contract.compile_trajectory` 会拒绝M2零dyaw，并要求中央线/角witness。故在冻结目标前，唯一输入修订为上述yaw；没有改变XYZ、q、trust、PD、目标容差、N公式或witness阈值，没有以算法优劣筛场景。原零yaw被同一数学函数的方向guard拒绝的CPU负例仍保存。该witness服务当前“可辨识planar motion”执行协议，不是一般MRTA合法性或普遍物理安全定律。

## 成本与执行依据

初始 NOMINAL Scanner WORLD 欧氏距离矩阵(m)：

```text
         t0              t1             t2             t3
r0  1.493998107952  0.735697272347  2.547537781128  2.558284463904
r1  1.265033747939  2.581539220692  0.336218705172  0.625959258723
mask r0=[T,T,F,F], r1=[T,F,T,T]
```

它由各初始q0的Scanner点与固定task Scanner点计算；不是AGV路径距离，不是导航可行代价。未来必须从两份同boundary复制actual Scanner数据重算。当前nearest初选应为 `[1,2]`，由正式solver的独立业务CPU验证确认。

五个合法pair逐个执行原纯FK和首个控制预览：名义q对应goal位置误差0、旋转误差数值零；扣除原`.02rad`关节命令边界后最小joint margin `2.9383733537400283rad`；原5°initial-anchor trust余量 `0.07853981633974483rad`。原四秒 `FrozenPoseSegment` 在1/120s的reference进入原 `numpy_dls_actual` 和 `CommandIntegrator.propose`，五pair首proposal均被原数学接受，generation仍0，commit/setter均0。这个很小的初始reference只支持首proposal有依据，不证明完整DLS收敛、连续动力学或实际600步定位。

## 原路线数学与必要输入接口差距

现生产代码把task域限定为`(2*r,2*r+1)`，当前/终点查旧partition fixture；first/continuation target cap为1042/903，fixed-station白名单也绑定旧fixture。因此新输入不能直接交现入口并声称已支持。

repro `scenario_geometry.py` 提取当前真实 `compile_trajectory` AST，仅将两处输入域替换为显式scenario lookup和由N公式推得的route cap；station whitelist由候选站位列表提供，`.0005m/.001rad`阈值不变。原quintic、native H、M0、float32量化、速度/加速度、Log域、中央witness、identity和final-repeat数学全部原样执行；没有monkeypatch原module，没有替换controller或把新profile写入生产。详细来源及SHA在各CPU结果 `compiler` 中。

`N=max(900,ceil(max(900*H,1.875*d/.1,1.875*abs(dyaw)/.15)/H))`，targets=N+3，H=`0.008333333767950535s`。13条合法有向路线全部执行原数值guards通过：

| robot | from→to | 距离m | dyaw rad | N | targets |
|---|---|---:|---:|---:|---:|
| 0 | initial→0 | 1.346291202 | .8 | 3030 | 3033 |
| 0 | initial→1 | .7 | .2 | 1575 | 1578 |
| 0 | 0→1 / 1→0 | 1.265898890 | −.6 / +.6 | 2849 | 2852 |
| 1 | initial→0 | 1.346291202 | .8 | 3030 | 3033 |
| 1 | initial→2 | .3 | .2 | 900 | 903 |
| 1 | initial→3 | .65 | −.2 | 1463 | 1466 |
| 1 | 0→2 / 2→0 | 1.265898890 | −.6 / +.6 | 2849 | 2852 |
| 1 | 0→3 / 3→0 | 1.258967831 | −1 / +1 | 2833 | 2836 |
| 1 | 2→3 / 3→2 | .35 | −.4 / +.4 | 900 | 903 |

数值检查中最大linear Aq=`.0597099471663m/s²`，最大angular Aq=`.0685491146652rad/s²`，最低中央angular witness正余量`.007370960218rad/s`。没有为这些结果增加N或降低某台速度。first nominal最大3033、continuation最大2852；`.5mm`实际起点位置和`.001rad`姿态容差的逐route上界，以 `d+.0005` / `abs(dyaw)+.001` 进入同一个N公式，记录在 [geometry_route_inputs.json](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/geometry_route_inputs.json)。保守统一candidate cap为3035/2854（nominal最大+2）；这是预算，不替代新actual源的逐项guard。严格carrier |XYZ|<4m和原量化域保留。

## 有限占用与同时运动检查

使用源URDF/原OBJ AABB数据、原 `validate_slot_geometry`、`cross_geometry`、`validate_team_candidates`，未关闭碰撞或加filter。不是仅检查预定赢家：

- 所有13路线，u=0/.25/.5/.75/1，q0及名义完成q两姿态，130次local检查；对peer初始和所有相关合法驻留站位350次cross检查，包括peer完成后仍停留、共享task由r0或r1取得。没有把C当空位。
- `[1,2]`、`[0,2]`、`[1,0]` 三个事先指定初选，原simultaneous/mixed midpoint-endpoint检查各9配置。
- 主nearest和一条共享替代1/3名义过程，分别取各路线quarter、阶段/完成边界及arm midpoint并集，各39个共同clock姿态点；涵盖r0后取共享时r1第二路线/驻留，以及r1取得共享后执行两个私有任务、r0驻留。

上述已检查点的原10×10 cross mesh AABB最小axis gap为`.04224200789397m`；carrier跨机21对最小gap`.793993942m`。两个过程的39共同点均通过，最小mesh gap同数量级。

所有姿态、q与时间都是NOMINAL；arm途中q仅为明确标注的q0→q_nominal线性样点，不是DLS轨迹。未检验5°trust内的全部q、连续扫掠、实际碰撞/contact或任意额外任务/布局。未来每boundary的actual/current候选几何guard必须继续，少量样点的正间隔不等于连续安全证书。对同一shared task的双重同时占位不作为“合法替代”检查；普通task唯一claim仍不能代替不同任务间原动态几何保护。

## 名义时间与非退化性

时间线假设每次position=600、capture=1、OFF=30个区间，沿原首路线后观察120、原共同D12及至少一次完成尾反馈。600来源为原四秒reference加一秒稳定计数结构和已接受分区参考，不保证本候选实际DLS/Camera刚好相同；实际上限仍由原local合同和新预算管辖。Camera未来帧/完成时刻不可提前保证。

| 名义过程 | r0顺序 | r1顺序 | C共同source_step（括号task） | planned路线总长m | team makespan s |
|---|---|---|---|---:|---:|
| nearest主线 | 1→0 | 2→3 | 1658(t2),2342(t1),3194(t3),5834(t0) | 2.615898890117 | 48.600002535 |
| 关键替代归属 | 1 | 0→2→3 | 2342(t1),3794(t0),7286(t2),8822(t3) | 3.662190091901 | 73.500003833 |

业务原点c2，第一过程5832业务区间/486D12。c1658只有r1完成，r0在首路线后OBSERVE；c2342只有r0完成并可领shared t0，r1仍在第二路线TRANSPORT_JOINT_HOLD（1658→2561），不是已完成或idle。r1 c3194完成自己的两项后，在t3站位idle维护2640区间至team终点。替代过程r0在t1驻留6480区间；请求3归r1的工作历史不能被quota2暗中挡住。

初始路线1578与903目标相差675区间，经固定阶段和D12对齐后第一C差684区间，名义上足以跨D12。反例是r1初始→t2距离.3与t2→t3距离.35，虽距离不同，两者都落N=900下限；不能由距离变化直接断言完成错开。两条合法归属/顺序得到不同可计算成本，证明存在选择问题；这不是某算法实测更优，更不把显式替代顺序冒充seeded random的结果。



### 完整可机读输入与固定目标身份

[完整fixture](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/shared_fixture.json)保存两机器人初始AGV/carrier/Scanner 4×4变换、四个固定WORLD Scanner SE(3)、五pair的AGV link-origin站位、nominal q、原始cost/mask、能力假设、请求上限[2,3]、终止定义、单位与目标bytes/hash。固定fixture SHA256：`4e6663fec01814a0bcf56da8c9487e7e2f2941fc9d3189732bd16298e8c0b6ea`。以下显示位置与完整目标hash；所有旋转矩阵及未舍入float64以该JSON为准，绝不按winner另造目标。

| task | Scanner WORLD xyz（m，显示值舍入） | 完整T_WS SHA256 |
|---|---|---|
| 0 | (0.586126113155, -0.023656007372, 2.887966378066) | `d2411425508acb4ec8cfb18d9f09592739e6adeeaddbd9eedad49253e37f1a98` |
| 1 | (0.740259323538, -1.374618854286, 2.887966378066) | `3381227d155c5e725ef32fdfcb205c7535ad99e8e8df94e94f39d92d5e6eb3be` |
| 2 | (0.340259323538, 1.125381145714, 2.887966378066) | `7c6cc27550c85f3f74e2ae251290f17145f240e05ce5699a64d4397785f17a6f` |
| 3 | (0.630658524300, 1.080598880934, 2.887966378066) | `d2df1cb1d5623b855b43ebcbd11d266babc34686be300d8004822a8f82e9ee6b` |

输入的五pair资格不是all-True mask：shared t0的两个pair分别检查，其他pair是当前工作区实验scope的声明，不以“reach约3m”证明它们可达或不可达。原URDF关节origin范数和＋Scanner偏移为2.990178054497m，只作当前观测feature；真正名义执行依据是固定q/姿态/站位/FK及明确几何范围。runtime必须重读实际M0、joint/source/contact并继续原动态几何保护。

任务合同仍为预先给定Scanner视点的一次合法RGBA请求；不是表面覆盖率、视点生成或重建质量研究。Camera/product每机器人一套；本轮新请求上限由可选pair推导r0≤2、r1≤3，总唯一task/C/请求仍4。成功业务episode结束需要四个不同task C、四逐binding交付/数据/两类退役、唯一团队terminal；资源与物理停止分开。正常C释放逻辑task owner，身体仍留在站位，不要求回零/先离开/旧PARK PASS。

## 统一评估入口和准确源码差距

## 当前最小分层

本节接口与硬编码定位为 `SOURCE_CONFIRMED`；候选适配仍为 `DESIGN_PROPOSAL`，正式软件CPU覆盖另列为 `CPU_CANONICAL`。

`immutable scenario → current same-boundary problem/cost → proposal provider → 原resolver → 唯一domain/authority → 原CR12 adapter → 原执行后端 → 结果/指标`。

既有 `_cr12_multi_robot_bridge.MultiRobotLifecycleBridge` 已提供 `problem_provider` 和 `on_new_binding`；canonical domain、adapter、facade及同步runtime通过现有合法构造组合，E1/M2/N4固定。需要向正式入口增加声明式scenario和proposal provider参数，而不是新建任务真相或全局实验平台。repro只是把该实例的 `solver` 指向包装原solver的provider；原 `begin_block`、resolver、claim、adapter、report factory、`finalize_execution_transition`、delivery与terminal仍直接执行当前生产函数。

当前 `_cr12_multi_robot_bridge.py:128–131` 的环境返回observation只是每robot Scanner position+quaternion的7D拼接，不能当成正式学习策略的actor observation。nearest消费的是明确problem/cost/mask，不读这个7D向量。

## 原算法与路由语义

| 方法/组件 | 确认的真实语义 | 当前候选用途 |
|---|---|---|
| `solvers/nearest_solver.py:17–45` | 按environment、robot index迭代；同批排除之前robot已选task；有效cost最小；`torch.min`同值首task index；不是全局匹配 | 主参考方法，不改名、不额外匹配 |
| `solvers/random_solver.py:18–43` | 同样按robot index、批内排除已选task；对剩余合法task用`torch.randint`均匀抽一个 | 唯一额外对照，预先固定solver seed17；CPU RNG作用域隔离，环境/实例seed另存 |
| `solvers/greedy_solver.py:20–46` | 相同顺序/去重，最大化`1/(distance+1e-6)` | 对有限非负成本、同mask/order且浮点变换不压成新tie的范围，与nearest等价；当前实例已直接核对相同，不拿来充当第三独立方法 |
| 原resolver | 对原raw actor IDs/decoded proposal、当前OPEN/P2与合法性作校验；共享task冲突按有限几何cost、再robot ID | solver内去重不保证会产生raw冲突；另用显式SYNTHETIC `[0,0]`验证仲裁，不篡改nearest/random输出 |

在 `_cr12_multi_robot_bridge.py:171–243` 的原 `begin_block` 中，evidence/decision bundle来自同一个P2/OPEN；`decision_valid_mask`只允许合法NEEDS_ASSIGNMENT行，busy行由原forced continuation覆盖，waiting/no-candidate行由forced NO-OP覆盖。provider仅在至少一行合法时调用，输入`available_mask`已与valid rows相交。新的合法窗口按D12而非每physics tick产生，执行中的同一binding不重领。原日志字段`nearest`在random原型仍是沿用的字段名；新增旁路字段`proposal_method`区分它，未来正式schema应使用通用`solver_proposal`加method，不能静默把random记录称nearest。

## 具体源码硬编码和最小未来改动

| 当前位置 | 当前限制 | 下一轮最小适配；本轮未写入生产 |
|---|---|---|
| `_cr12_multi_robot_fixture.py:17,29–33,40–92,94–118` | 固定partition；按task%2平移goal；station只按task查；初始r0/r1 y=0/2；cost仅固定goal集 | 保留旧fixture，新增不可变scenario解析/validator；task→固定WORLD goal，(robot,task)→station/route input；从actual同clock Scanner计算cost；pair范围由本次名义证据声明 |
| `_cr12_multi_robot_scene.py` / `_cr12_multi_robot_native.py`的fixture导入 | 固定实例初始场景和mapping使用旧fixture函数 | 只把新scenario的初始变换注入原双实例、exact views及共同几何；当前唯一scene/physics/view模型不变 |
| `_cr12_task_station_planar_contract.py:459–518` | 终点必须属于原station表；M2 pair必须`task in (2*r,2*r+1)`；起点来自该robot两task；first/continuation≤1042/903 | 参数化受验证的scenario start/goal/pair和本次推导route caps；原数值公式、witness、tracking、AABB保护保持。不能仅改计数绕过新的目标映射 |
| `_cr12_multi_robot_runtime.py:340–365,371–401` | bind count≤2、preclaim budget `<2`；route caps1042/903，首次观察与续接分支 | 由scenario派生最大请求r0=2/r1=3、任意允许task的pair输入；保留第一次passive transport/观察、后续同controller transport/retarget含义 |
| `_cr12_multi_robot_runtime.py:572,600` | `TASK_EXECUTION_SECONDS[requests_started-1]`为二元tuple索引 | 请求ordinal对应明确预算数组，禁止第三次IndexError或继承无边界wall；起止计量输出明确 |
| `_cr12_multi_robot_control.py:14,120,211–218,251–286` | lifetime MAX_COMMANDS4653；`begin_transport_hold`要求`request_index==0`和route_targets≤903；只有一次续接 | 增加同episode第三次合法transport/retarget的receipt、own final feedback、pending-clear检查；持续同controller previous/trust/generation；由新预算覆盖transport、task与idle维护。仅增quota数字不等于此能力成立 |
| `_cr12_arm_positioning_session.py:72–73`及`_cr12_multi_robot_control.py:12,257` | 直接导入原fixture request validator | 接受新scenario-bound immutable request，goal不随robot/赢家改变；保留原DLS/PD/trust/目标完成门 |
| `_cr12_multi_robot_camera.py:26–36,65–76` | prepare固定`max_requests=mobile_request_limit=2`；preclaim分区r0(0,1)/r1(2,3) | scenario pair及按robot派生quota；设备/product保持每robot一套；第三请求的generation/rearm/receipt/custody需在原所有者入口明确支持 |
| `_cr12_camera_capture.py:230–246,415–423` | 移动模式严格limit2，`_rearm_idle_locked`同样要求2；generic integration的3/4 quota不自动具有移动completion guard/全局render机会合同 | 扩展经审阅的mobile多请求合同，保留guard、owned ingress、source窗口和本机receipt rearm；不可切换到另一generic mode冒称已支持 |
| `_cr12_multi_robot_bridge.py:73–77,193–243` | fixed scale time horizon5676/120；solver固定nearest；日志字段nearest | 注入新H/scale及一个provider；原合法mask/forced/resolver/claim/finalize不变；将原proposal+method/seed/solve三钟耗时作为小型记录 |
| `_cr12_multi_robot_profile.py` | limits、两请求、旧route/command/getter/owned预算和partition scope | 新独立候选profile/输入绑定，旧profile不替换；各cap依据所有允许归属/顺序而不是2/2假定 |
| `_cr12_multi_robot_camera.py:233–235`、adapter:333–338 | 保存path/IDs包含robot/task/claim/capture、run/episode；adapter生成唯一token identity，无每机2-request上限 | 复用身份语义；future run id用短稳定ID/输出根分离，避免绝对run_id嵌套目录；不增加并行保存真相 |
| 数值/business/handoff reviewer | 当前imports固定fixture/limits及route历史参数 | 绑定同一immutable scenario及method信息；保留全流数值/关系复核，不降成总数或删除日志；handoff机制不重设计 |

现有 `Cr12ExecutionAdapter` 在 `assignment_cr12_execution_adapter.py:189–205`将`dual_m2n4`约束为E1/M2/N4，`291–348`依据真实effective claim创建或延续每robot binding；`356–417`生成pending/report；`419–545`认证原authority结果与每binding receipt；`547–553`按exact receipt退役。没有内置“每robot只能2任务”的业务限制。本次CPU实际演示1/3合法归属和r1第三个不同capture ID，但这个事实不替代上述物理session和mobile Camera缺口。

`shared_m2n1`旧clear/peer park条件在adapter:469–488只绑定特定cancelled release；其489–491还有“仅r1完成该单共享task”的专用约束，不能整套搬到本轮正常dual_m2n4 C路径。正常C只确认该task完成、owner解除；机器人身体仍在当前站位。当前`bridge.require_idle`与`MultiRobotArmSession.enter_idle`提供任务空闲维护scope，但不表示占用空间清空；需由场景几何/实际source guards处理。



### 最小方法端口与公平性

未来同一入口仅增加 `scenario_path/hash`、`method=nearest|seeded_random`、`solver_seed`、独立的 `instance_id/seed` 和预定评价H。provider消费当前OPEN/P2同一封存problem/cost/mask/decision bundle。当前baseline provider返回shape `[1,2]` 的decoded task proposal（0…3或−1）；原bridge:193–197将合法行的−1转换为raw actor ID4、合入forced action，再decode交给resolver。未来actor输出的raw IDs（0…4）需在端口显式适配并与decoded proposal分别记录。原resolver、claim、连续占有、完成/receipt与执行保护不换。不能每physics tick重开任务，也不能在random之后补matcher。

repro实际使用原nearest及原random（seed17预先固定，CPU RNG作用域隔离并恢复外部状态）。random同样robot顺序/批内去重，不是独立逐行采样。greedy只在有限非负cost、相同mask/order、逆距离变换未制造新浮点tie的范围等价nearest；当前实例实算相同，不列成第三独立方法。明确SYNTHETIC重复raw [0,0]单独测试原resolver，不能声称nearest本轮产生冲突。

保存raw proposal、decision-valid、forced continuation/NOOP、mask/cost来源、resolved/effective、claim/binding以及实际WORLD goal。旧bridge日志键名`nearest`需改为通用proposal键并保留method，不能将random挂在nearest标签下。求解耗时记录须区分单调wall、调用线程CPU及进程总CPU；后者在真实App中可能包含并发引擎线程，不视作solver独占成本。

未来学习端口只作为proposal候选消费者：M2/N4 v2 actor宽145、critic宽143；actor[1,2,145]，central[1,143]/runner shared[1,2,143]，action mask[1,2,5]，decision-valid[1,2,1]；任务ID0…3、NO_CLAIM actor ID4/decoded−1。bridge当前Scanner7D observation不是这个正式actor向量。checkpoint需绑定机器人/task顺序、schema、scale/H及输入语义，不能假定旧checkpoint兼容新H或任意M/N。本轮不加载网络或重新验收Phase B。

### 正式软件短链与真实执行能力分开

受控短CPU日程中，nearest初选[1,2]，r0/t1保持原SingleViewRequest的WAITING_DATA；r1先完成t2，再选t3、再选共享t0；第三块同时完成r0/t1和r1/t0。实际调用原bridge begin/finish、resolver、claim、adapter报告工厂、唯一authority finalize、exact delivery/adapter retire和terminal，最终1/3、C4、delivery4、ACK/rebuild各1。三个D12/36区间均为SYNTHETIC，其C源步为14/26/38/38，不能与上文物理名义c1658/2342/3194/5834混用。

device readiness/fresh frame/OFF30/6/completion guard及Camera retire供应自明确候选证据端口，未调用或认证真实OwnedCameraCapture；其计数不证明原mobile第三请求已支持。真实业务生成四不同capture identity，同像素不合并请求，四delivery对应三个不同receipt编号1、2、3。decision-valid行4、forced continuation行2，不把forced行算新策略样本。原mobile limit3在native导入前被拒绝的负例也保留。

seeded_random seed17通过同一入口、同一fixture和显式相同SYNTHETIC完成日程，初选[1,0]、随后r1选择3、2，仍形成合法1/3及唯一terminal。该日程不按plan duration推进，不能用其0.3s合成业务时长比较算法物理性能。上文几何的替代顺序[1]/[0,2,3]是明示合法反事实，并非这个seeded random的实测顺序。

## 指标、结果schema及缺失处理

## 当前组件可以复用什么

| 当前源码定位 | 已有能力 | 本轮处理 |
|---|---|---|
| `scripts/environments/_cr12_event_policy_bridge.py:255`，`metrics()` | valid_decisions、multiple_task_decisions、no_claim、task_proposals、forced_rows 按机器人计数，并保存 terminal history | 沿用这些字段含义；从当前正式决策投影取 decision-valid/forced，而不把每个 physics tick 或持续 assignment 当新策略样本。未加载 actors。 |
| `scripts/environments/_cr12_multi_robot_business_review.py:298–326` | authority receipt 严格递增消费，逐 binding 交付与原 outcome、capture custody 对应 | 保留既有独立复核职责。完成数取 authority 的不同 task C；同一 receipt id 可以有多个 binding delivery，不按 receipt 不同编号数代替 C。新指标不成为第二 authority。 |
| `assignment_lifecycle_diagnostics.py:1–5,54–72` | 明确 passive/proxy 诊断：attempt/release/conflict 等 proxy 事件 | 可沿用日志字段组织，但 `release_proxy`、`exact_claim_conflict_proxy` 不能当实际 release 或 resolver 仲裁事实，也不把其中 hypothetical winner 当真实 effective。 |
| `scripts/environments/evaluate_assignment_methods.py:44,3984,4044,4854,6762` | 旧扫描环境统一 evaluator；coverage_auc 每步累加 coverage 再除 episode length；每机完成是覆盖增量的 fractional credit | 顶层导入 AppLauncher，本轮不导入该脚本。其 coverage/step 均值与分摊归属不等于当前 authority C 的共同时间积分，因此仅复用已有字段/统计分层思路，新增窄 repro reducer。旧流程不回写。 |

当前输入已经有 authority 归属、固定 task identity、共同 source clock、phase、逐请求 receipt。缺口主要是统一评估元数据和若干明确的起止投影，不需要另建任务状态机或通用实验平台。

## 指标定义

令固定任务集合 `T={0,1,2,3}`，`C_unique` 为已观察到原 authority 返回 C 的不同 task 集合。business 原点 `t0` 是首个获准业务区间的共同 source 时刻；本轮软件子例源原点 c2。initial claim 可以先在 c1 发生，保留其负的相对 business timestamp，不将它伪移到 t0；ownership 的业务时间积分从 max(claim_time,t0) 开始。

| 指标 | 公式/算法 | 事件来源 | 单位 | 缺失或失败处理 |
|---|---|---|---|---|
| 唯一任务完成率 | `len(C_unique)/4` | 原 authority result 的 completed_tasks/completion_signals 与 exact binding | 比例 | 只有未确认的 C 摘要且无 authority 引用时另列 UNKNOWN，不计作已确认 C；重复 C 去重但记一致性错误。 |
| 完整 episode 成功 | 四 C＋四逐 binding delivery＋四 artifact＋两类退役各四＋唯一 ACK＋原失败/资源结果均满足 | authority、custody/保存、退役、terminal、supervisor 分层 | bool/null | 算法/执行/工程/行政/资源分别保存；C4 不抹掉资源失败。仅投影部分事件时 full-episode verdict=null，而非判 producer 失败。 |
| 团队 makespan / time-to-all | 最后不同 task 的有效 C 时刻减 t0，只计团队一次 | 共同 business clock 的 authority C | s | 未 C4 为 null/right-censored，同时保留观测时长和完成前缀；不能填0或仅选成功样本。 |
| 最后 C / delivery / retire / terminal | 各自最后一条真实事件时刻，分别保存 | 原完成、receipt、两退役、ACK | business s | 不把 ACK、日志 fsync 或进程关闭时长并入最后 C 的 makespan。缺事件为 null。 |
| 完成曲线 | `C(t)=#{task:C_time<=t}/4` | task C 的共同时间 | 比例 | 同块多 C 在同一时刻一次跳变；重复 receipt id 不重复跳变。RGBA 任务完成率不叫表面覆盖率。 |
| 固定 H 的 normalized AUC | `sum_task max(0,H-C_time)/ (4H)`，仅对 H 内 C | 同上；H 在方法结果前固定 | 无量纲 | 观测到 H 时直接计算；已确认 C4 可按明确的吸收统计约定补 C=1 到 H，不声称额外 physics。未完成且未观测到 H 则 null，不补0，不填未来成功。 |
| 已观察前缀积分 | `integral_0^Tobs C(t)dt`；可另除 Tobs | 实际观测终点＋C | s / 无量纲 | 这是前缀统计，不冒充固定 H 可比得分；Tobs未建立或为0时 normalized前缀为null。 |
| policy 欧氏代价 | 只对 decision-valid 中新 effective task，取该窗口当前 cost_row_m 对应值 | 当前真实/显式NOMINAL Scanner→固定WORLD goal cost；原resolver effective | m | forced continuation不重复加成本；不是可行导航路径长度；不可把指标成本改写成准入条件。 |
| planned 路线长度/时长 | 原 planner 输出分别相加并按 robot/request 保存 | route plan/target输入身份 | m、s 分列 | 不把 m、rad、s 无权重混加；未来如加权必须独立公开权重和单位。 |
| actual AGV 里程/yaw | 连续同机器人 source 的 link-origin WORLD 3D位置增量范数之和；最短wrapped yaw增量绝对值之和 | 相邻 actual source packet、明确phase | m、rad 分列 | 缺任何相邻 source 则全程实际量UNKNOWN；仍保存已观察相邻段小计。不能用终点直线或计划长度填缺口。 |
| MOVE与idle微动 | 上述增量按当前前一→后一真实 interval 的phase分组 | 实际 source＋明确interval phase | m、rad | IDLE/HOLD驻留变化独立保存，不算有效任务进展；没有source不默认0。 |
| 决策窗口/行数 | `decision_valid` 的窗口/行计数，另列forced continuation和forced NO-OP | 正式window/decision bundle | 次、行 | 不以所有 raw动作/所有physics tick作决策分母。 |
| 有候选 NO_CLAIM | 仅 decision-valid 且 task mask 至少一项合法，而 decoded proposal=-1 | 原task mask/decoded proposal | 行 | 无候选或forced行不混入；NO_CLAIM不是执行失败自动判据。 |
| raw冲突 / 仲裁 / effective冲突 | 合法决策行 raw重复task的pair数；原resolver拒绝raw行数；effective重复task pair数 | 原raw/decoded、winner/interpretation、effective | 次/对/行 | nearest批内去重不意味着场景无共享；forced rows不是新raw提案。effective冲突单独作一致性错误。 |
| claim/持续占有 | 实际新binding数；各claim到C/release/观测终点的业务时间积分 | 原claim、authority C/release、当前持有记录 | 次、robot·s | 占有时间是工作状态诊断，不是团队makespan；没有正常release事实不从完成推导release。 |
| release/reassign | 只数带authority引用的真实release和其后claim；与正常C后下一任务分开 | 原release及其后binding | 次 | 无事件只表示本观测前缀未出现；不宣称能力已验证，不从proxy取消/新任务推导失败重分配。 |
| 分工与phase时间 | 每机C归属数；不重叠的MOVE/POSITION/HOLD/CAPTURE_WAIT/OFF_WAIT/IDLE interval时长 | 原归属与phase边界 | 任务数、s | 不以命令/getter数量或busy时长作有效工作量；2/2不自动优于1/3。 |
| 一致性 | 无当前claim写入、重复C、重复/缺失D12、错binding/receipt/artifact、重复ACK等逐项 | 原证据引用；独立review仍保留 | bool＋具体错误 | 已发生且有authority证明的C副作用保留；审计错误不静默rollback或补C。 |
| 计算与工程成本 | provider调用的perf_counter_ns差为wall；process_time_ns差为进程CPU；thread_time_ns差为调用线程CPU；PLAY/owned/log bytes/review墙钟和RSS分别记录 | solver调用、原监督、journal、incremental reviewer | 各自s、B | process CPU含测量窗口内全进程工作，不是solver独占归因；thread CPU不含其他worker。三钟不能互换或加进simulation makespan。缺测量UNKNOWN，短调用测得0可来自钟分辨率。 |

实际归约器为 `metrics_prototype.py::reduce_trace`；它消费事实投影，不创建/重放 authority事务，也不修改domain。`metric_schema.json` 为候选合同，不宣称已被生产入口接受。全程numerical reviewer、原source/控制/几何和资源验证仍保留。

未来生产事件投影的phase映射应显式固定：ROUTE/TRANSPORT_JOINT_HOLD对应MOVE，ARM_POSITIONING对应POSITION，HOLD_CAPTURE对应CAPTURE_WAIT，HOLD_OFF对应OFF_WAIT，COMPLETION_BLOCK_HOLD对应HOLD；实际session的IDLE_MAINTENANCE和profile中的IDLE_JOINT_HOLD均归IDLE；首次OBSERVE另列到站观察。当前repro reducer消费明确规范化的phase投影，不宣称已经接好所有生产phase别名。一个共同interval只有一个主phase，不同时把“保持控制＋采集等待”两次加入总工作时长。没有决策、route或phase投影时，相应成本/时长为null，不以空输入得出的数值0冒充已观察零代价或零耗时。

## 结果与未来计时字段

根身份至少保存 scenario id/hash、固定goal/pair identity、method及provider版本、solver_seed与instance_seed分开、源码版本、初态source引用及证据等级。task记录保留 robot/task/claim/capture/goal、原authority receipt、逐请求数据/metadata引用。终止维度保存 algorithm/execution failure、engineering startup failure、行政wall/horizon中断、resource状态与PHYSICAL_STOP，不用一个总PASS覆盖所有层。

新捕获/OFF/position/request/tail起止投影必须在原代码合法事件入口采集现有monotonic钟、outer counter、common source step/time、event序号及exact raw引用。关键键为(run_instance,episode_generation,robot,task,claim,capture,scope)。仅匹配起止才输出 `wall=end.monotonic-start.monotonic` 与 `outer_delta=end.outer-start.outer`；source tick另列。缺一端或时钟域不明则null＋reason。记录不得触发新的Camera/native查询，不延迟C来补计时。

原App2未保留capture/OFF局部wall与post-position outer精确总量仍UNKNOWN；本轮无回溯补写，也不改变其已接受结论。



### 独立小trace oracle

| 输入 | 可手算结论 | 需要区分的字段 |
|---|---|---|
| t2同块C2、t6同块C2，H10 | 面积 .5×4＋1×4=6，AUC=.6；makespan6 | 四delivery、两个不同receipt；ACK6.1与最后C分开 |
| C时刻2/4/6/7，H10 | AUC=(8+6+4+3)/40=.525 | 单C后peer continuation不增加有效决策代价 |
| t2两C，观测到4后失败/行政中断 | 完成率.5；observed area1、prefix AUC.25；AUC_H=null | time-to-all右删失，工程/执行/行政失败分类分列 |
| t2两C，完整观测到H10 | AUC=.4，time-to-all仍右删失 | 部分完成不意味着AUC_H必未定义，关键是H是否被观察 |
| 业务起点前启动失败 | 业务时长、AUC、makespan均null | 不用0秒制造成功或与已运行样本混比 |
| C4提前完成 | C=1数学补至预定H，保留真实观测截止 | 不宣称额外physics；资源失败时四C仍保留但完整episode false |
| 同event重放 vs新event重复同task C | 重放单独计数；重复C不加第五完成且一致性报错 | 同receipt编号和相同像素均不能替代任务/请求身份 |
| actual折线(0,0)→(1,0)→(1,1)→(1.1,1) | 全长2.1m；MOVE2m、IDLE .1m、yaw .21rad | 与plan1m、终点直线分列；idle不算任务进展 |
| source缺中间帧或OFF缺开始事件 | 全程actual里程/wall/outer UNKNOWN | 仍可保留已观测相邻段小计，不以端点或tick代填 |
| source100→130、outer10→43、monotonic10→12.7 | 30tick、33outer、2.7s | 三种时钟不互换 |
| 同task raw冲突＋合法NO_CLAIM | raw conflict1、resolver拒绝1、effective冲突0、NO_CLAIM1 | forced/无候选行不混入决策分母 |
| current claim结束后写、缺一块、C无authority引用 | 保留已确认前缀并报错；未确认C不计完成 | 不rollback副作用、不补C/interval/release |
| 正式软件C投影 .1/.2/.3/.3，H=.5 | AUC=.55，分工[1,3]、四delivery/三个receipt | CPU_CANONICAL C＋SYNTHETIC时间；未给此子集伪造PNG/资源，full episode=null |

原有旧coverage_auc的step均值、fractional completion和proxy release不迁移成新的任务统计。未来场景评价H必须在方法结果前固定；本候选建议用下节保守物理业务时域 **H_eval=105.8000055179s**。这是评价合同候选，非本轮额外仿真。

## 下一轮最小实施顺序与明确预算

下一轮只验证该scenario＋原nearest的完整执行链：新scenario解析及pair映射→原双实例后端→原合法nearest/claim→非对称实际执行和普通C后新任务→每task数据/C/receipt/两类退役→唯一terminal及统一评估输出。若真实结果没有同时出现单C、多C、idle或某种分工，按实际日志报告，不为凑覆盖反复筛选。

只实施上表实际变化：scenario输入端口；同task不变goal＋pair station；旧partition函数的显式新profile分支；[2,3] quota及第三次同controller运输/retarget/mobile Camera rearm；方法provider；计时/小指标事件；直接reviewer及预算绑定。首请求仍沿原passive运输/120观察，后续沿同controller保持与重定向。第3次请求必须以本机当前最终feedback、exact receipt、pending为空和合法新claim为依据；不能简单删request_index==0或把mobile limit2改3就宣称完整接续。正式原握手、唯一physics推进、D12、PD/DLS/trust和正常C消费不重新设计。

### 资源上界的推导

[最终预算候选](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/budget_plan_02.json)与[推导代码](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/budget_plan.py)枚举shared属于r0的4个order组合、shared属于r1的6个order组合，共10个静态归属/次序。它们是work-conserving实际过程的保守超集；不声称每条链同时取满局部上限在真实进程中均可达到。

对每条边以原起点容差 `d+.0005m`、`abs(dyaw)+.001rad` 进入原N公式，first最大3034 targets、later最大2853。fixture中3035/2854是nominal最大+2的保守允许cap；这里是逐边代入后更紧的资源推导值，二者口径不同。边界与合法站位校验必须保留，不能扩大输入域后继续引用紧上界。每机最早arm用于joint/idle总预算，按 `d−.0005` / `abs(dyaw)−.001` 的下界而不是名义值计算。

```text
h_dt = 0.008333333767950535 s
D = 12
ordinary_arm_capture_OFF = 960 + 600 + 240 = 1800
end_k = 12 * ceil((end_prev + edge_targets_upper
                  + (120 if first else 0) + 1800 + 1) / 12)
team_bound = max(chain_r0, chain_r1), then max over 10 static cases
completion_tail = 1..12 intervals; no extra final-feedback quota
```

`budget_plan_02.H`沿旧代码命名指 **h_dt**，不是评价时域H；评价时域对应其中`simulator_time_horizon_s`。ordinary1800从arm开始，按当前session排除TRANSPORT_JOINT_HOLD与IDLE，两者仍计入lifetime命令/共同时钟，不能漏计。

| 对象 | 下一轮建议上界 | 推导/口径 |
|---|---:|---|
| common init / business / final drain | 4 / 12696 / 4 | business=1058完整D12；不是把两链机械相加 |
| total physics / source-scene sync / 两机source行 | 12704 / 12700 / 25400 | drain不补C、不补普通完整块 |
| 每机请求 / 后续transport-retarget次数 | r0:2/1；r1:3/2 | 总task请求仍4，不能把个体上界相加成5 |
| carrier总量 | r0≤5887；r1≤7157；两机耦合≤8737 | 不同归属下各机最大值未必同时发生 |
| 最早首次arm前区间 | r0≥1697；r1≥1023 | 使用接近起点的容差下界，含首观察120 |
| 每机每种joint setter、commit、feedback | r0≤10999；r1≤11673 | 全局12696减最早arm前缀；覆盖transport/hold/peer仍工作时的idle |
| 每kind target getter | r0≤23703；r1≤24377 | 12700 source＋本机命令＋4原handoff读数余量 |
| 两kind两机target getter合计 | 96160 | 静态与其他periodic读取仍单列，不隐去新增调用 |
| Camera设备/product/init/release | 每种2 | 不随请求数重新创建 |
| ON/OFF/accepted RGBA、逐binding delivery、两类退役 | 每种4 | 唯一team ACK/rebuild1；receipt不同编号按实际多C |
| per-request position/capture/OFF/tail | 960 / 600 / 240 / 12 | capture≤60s、OFF≤30s、tail≤10s，先到者优先 |
| post-position outer | 每请求≤1200 | r0≤2400、r1≤3600；全任务≤4800 |
| graphics query/OFF readback/机会消费 | 同上各自上限 | 初始化/退役/释放的固定检查另计；不重查native来制造新状态 |
| 未压缩RGBA字节 | 4915200 | 4×640×480×4；不保证图像内容差异 |
| PLAY outer | 17740 | source12700＋4×1200局部outer余量＋240初始化机会；允许无physics outer，仍受墙钟约束 |
| constructor / stage / closing | 180 / 120 / 60 s | stage≤120outer；Camera初始化每机30s/总60s嵌入原阶段，不额外加到physics |
| PLAY / owned tree | 11000 / 11500 s | 所有CPU规划、握手、保存计入；原owner1秒不扩大 |
| 每次request wall | ordinal0/1/2各4500 s | 由局部worst ticks×PLAY/business、向上500s取整；全局及Camera局部上限先到者优先 |
| future App数 / 累计owned | 正常1＋至多1工程恢复 / 23000 s | 全部为DESIGN_PROPOSAL；本轮0 App、0 attempt，不继承旧余额 |

最坏静态case之一为r0[1]、r1[3,0,2]，对应资源上界12696；它不是实测成功轨迹。新的tuple/quota索引和arm lifetime预算必须一起适配，idle上限不是额外任务命令许可。

墙钟建议来自已接受App2 PLAY1734.046s、source3194、双机joint事务4338。source倍率12700/3194≈3.9762，joint倍率22672/4338≈5.22637；取较大工作倍率加20%余量、向上取500s得到PLAY11000，owned再留500s用于构造/阶段/closing。它是待审工程上限，**不承诺线性耗时或必能成功完成**。同尺度仅作容量参考：raw约9.819GB、单遍review约1405s；真实新日志/序列化/几何/Camera成本UNKNOWN，没有新增日志大小或内存硬门槛。原完整增量复核在owned退出后进行，保留真实时间/RSS和已有计费先落盘顺序。

预算01已保留：首次按名义最短前缀计算r0 command10998，漏掉允许起点靠近时早一interval开始arm；02改为10999并分列per-request wall4500。H/业务/source/carrier等主体上界不变。独立只算术复核与geometry逐边结果一致，没有重编13条路线或调用physics。该独立核对首次多行`python -c`被conda前置拒绝，Python未启动；改用stdin传入同一算术后通过，不计为控制测试或App尝试。

### 后续研究顺序与比较轴

| 后续主线 | 能支持的论断 | 当前不是其前置的事项 |
|---|---|---|
| 正常共享任务与非对称执行 | 真实共同候选选择、普通C后续接、统一结果链 | 不强求一次App覆盖所有单C/多C/idle/冲突/负载组合 |
| 名义可行但执行无进展 | 另设计有证据的release/failed-pair/reassign | 不把本轮普通C当此能力；旧shared_m2n1取消/clear/peer park整套不迁移 |
| 多固定规模、任务实例与seed | 事先固定实例与seed，保留所有尝试/失败/恢复 | 不把同一实例重复或每tick当独立统计样本 |
| 学习策略与效果比较 | 固定版本proposal端口及公平evaluation | 不读旧checkpoint试碰，不先做variable-cardinality架构 |

比较轴A是在相同lifecycle/执行框架中换proposal方法；它不能证明lifecycle自身贡献。轴B需另外明确可执行消融合同，改变决策触发/持续占有/完成消费等被研究层，同时保留底层身份、真实执行保护、唯一authority与相同任务完成证据；不能关闭安全或伪造C制造弱baseline。本轮不实施两轴的大实验。

## CPU版本、命令与交付证据

本轮所有CPU物理/time/image均显式SYNTHETIC/NOMINAL；真实运行的canonical部分见上文。CPU结果按源码版本分别保存，重叠方法不累加。最终复核发现repro旧字段solver_cpu_ns实际来自perf_counter_ns，因此仅修repro计时口径并定向复测；原04及中间05业务结果保留，数值完成轨迹不变。最终三钟为solver_wall_ns、solver_process_cpu_ns、solver_calling_thread_cpu_ns，日志投影不计入求解区间。

| 证据 | 当前可支持结论 | 版本/失败边界 |
|---|---|---|
| [geometry01](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/geometry_cpu_01.json) | 五pair FK/trust/first proposal，13条新route原数值guard，schema/zero-yaw负例的成功方法 | 5方法/19子例，整体FAIL；有限几何调用把np.float64传给严格Pythonfloat接口，在几何开始前报Yaw must be finite；不改写FAIL |
| [geometry02](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/geometry_cpu_02.json) | 显式float边界转换后，仅1个有限几何方法PASS | 生产/fixture不改，不重跑13路线 |
| [geometry03](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/geometry_cpu_03.json) | 5方法/6子例PASS，含两个名义过程共同几何样点 | 2.250s；数值编译成功方法仍引用01，不伪称最终03重新执行13路线 |
| [business04](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/business_cpu_04.json) | 原业务主链、nearest/random、1/3、第三binding、terminal，8方法PASS | 01漏source_frame被原custody拒绝；02补metadata；03增加random整链；04修reachfeature为原URDF公式。后续计时误名修正另列 |
| [business06](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/business_cpu_06.json) | 当前9方法PASS，0.337419s；同一正式链及三钟字段/作用域直接检查 | 旧solver_cpu_ns为wall误名，不作为CPU数据；05为两钟中间9方法PASS，06增加调用线程钟后冻结，重叠不累加 |
| [metrics04](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/metrics_cpu_04.json) | 15方法/4子例PASS；手算oracle及真实软件C/receipt投影 | 01–03 PASS保留，逐步增加canonical projection/缺失输入null语义，不累加；本轮不以0.000s短计时声称性能 |
| [metrics05](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/metrics_cpu_05.json) | 当前2项差异检查PASS，绑定business06；三钟分列、H及右删失/吸收尾约定正确 | 0.0042513s wall与0.015625s process CPU分别记录；没有重新跑04的15方法，不把2＋15称新17方法 |
| [预算02](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/budget_plan_02.json) | 全10静态case算术上界与单独独立只读核对 | 非运行或控制测试；01修订原因见上文 |

固定cwd与解释器如下。以下是本轮已执行的CPU命令记录，不是App许可；exclusive输出不能覆盖重跑：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/scenario_geometry.py --prepare
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/scenario_geometry.py 01
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/scenario_geometry.py 02 __main__.CandidateTests.test_finite_geometry_all_routes_peer_stations_and_shared_alternatives
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/scenario_geometry.py 03 __main__.CandidateTests.test_frozen_task_goal_pair_schema_and_negative_inputs __main__.CandidateTests.test_each_allowed_pair_real_fk_limits_trust_and_first_proposal __main__.CandidateTests.test_zero_yaw_development_input_rejected_by_original_direction_guard __main__.CandidateTests.test_finite_geometry_all_routes_peer_stations_and_shared_alternatives __main__.CandidateTests.test_two_predeclared_nominal_schedules_simultaneous_geometry_and_cost_difference
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/evaluation_prototype.py 04
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/evaluation_prototype.py 06
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/metrics_prototype.py 04
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/metrics_prototype.py 05 MetricsChecks.test_saved_canonical_uneven_authority_trace_projection MetricsChecks.test_solver_clock_separation_and_fixed_budget_horizon
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/budget_plan.py 02
```

## 保护、导航与停止边界

本轮起点 [定向保护清单](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/baseline.json)包含231项直接源码/相关既有结果/资产/installed文件；三份历史raw只取stat，不读内容或hash。结束 [保护结果](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/protection_after_final01.json)核对生产/Q/profile、已有报告/缓存/账本及HEAD/index，唯一允许差异是局部导航及本轮新增repro/报告。不是全仓或全安装哈希审计。旧1.879GB raw、失败前缀和两类历史raw均未重新decode/hash；旧局部wall字段保持UNKNOWN。

TASK_PROGRESS新增本轮前缀，保留原正文为完整字节suffix；更新前原文保存为 [字节一致归档](TASK_PROGRESS_ARCHIVE_BEFORE_CR12_SHARED_TASK_EVALUATION_PLAN_20261030.md)。REPORT_INDEX只更新当前主题状态，将前轮M2列为用户/GPT限定接受的参考。保留原dirty/untracked，不清理数据或恢复checkpoint，不修改AGENTS、Git ignore或installed/真实用户配置。

文档收口 [检查01](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/document_closeout_check_01.json)保留FAIL：检查器误要求business06前后源码字典键集完全相等，而测试中新增记录了延迟导入的`_cr12_pose_control.py`；已有键的bytes hash均未变化。修订 [检查02](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/document_closeout_check_02.json)按原有键保持、新增导入与起点保护清单及当前文件一致核对，并记录文档链接、UTF-8/AST/SVG及最终证据版本；不重跑业务或几何测试。

| 结论/核验项 | 证据位置 | 用途和限制 |
|---|---|---|
| 前轮限定接受 | [M2交接恢复运行报告](CR12_M2_D12_MAIN_THREAD_HANDOFF_RECOVERY_AND_RUNTIME_REPORT.md)、[既有compact事实](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/attempt02_closed_facts_01.json) | 只参考旧分区成功，旧失败/UNKNOWN/预算不回写 |
| 唯一完整输入 | [fixture](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/shared_fixture.json)、[13 route输入/上界](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/geometry_route_inputs.json) | 固定目标bytes/hash、pair/units/poses/cost、第三请求scope |
| 数值与几何 | [原型](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/scenario_geometry.py)、[01失败及成功方法](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/geometry_cpu_01.json)、[03定向结果](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/geometry_cpu_03.json) | 原数值数学＋有限NOMINAL样点，不是native安全 |
| 统一方法/正式业务 | [评估原型](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/evaluation_prototype.py)、[源码位置/版本说明](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/business_design_notes.md) | 原canonical链，设备guard为candidate；第三mobile请求尚待正式实施 |
| 指标/schema | [归约器](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/metrics_prototype.py)、[schema](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/metric_schema.json)、[手算与版本说明](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/metrics_design_notes.md) | 原authority事实的投影，不创造第二真相 |
| 未来预算 | [枚举代码](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/budget_plan.py)、[最终02](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/budget_plan_02.json) | 10静态case上界；精确实际新wall/成本UNKNOWN，非本轮授权 |
| 保护 | [结束保护](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/protection_after_final01.json) | production/Q/profile/Git writes0，旧raw stat-only，历史正文保持 |

`logs/`产物受现有ignore规则影响，保存在本机工作区；本轮未stage/commit/外发，不暗示fresh checkout自动包含全部证据。

本轮停在唯一共享场景、评估端口、必要CPU和下一轮最小建议。当前共同候选和不同名义成本已经成立，实际共享场景、第三移动请求、非对称native完成、算法效果、失败重分配和学习效果均未验证。后续必须先审阅本设计及明确授权；不以旧工程成功或本轮CPU通过自行启动新App。

