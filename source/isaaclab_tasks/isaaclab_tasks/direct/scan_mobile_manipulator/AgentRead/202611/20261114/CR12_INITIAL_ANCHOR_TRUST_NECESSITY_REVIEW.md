# CR12 Initial-anchor Trust：独立必要性审查

2026-11-14，Task B：SOURCE＋历史证据＋隔离CPU反事实。**生产trust/控制/配置未改，无prepare、App、physics或新Camera；不是删除后原生验证。** 当前 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843` 的既有未提交工作全部保留。Task A仅改离线显示，见[显示实施报告](CR12_DEMO_CAMERA_GOAL_VISUAL_SIMPLIFICATION_REPORT.md)。

## 1. 结论与推荐

**推荐方案B：按有证据的执行合同收窄，取消其在当前移动共享长时任务中的全阶段通用硬拒绝职责；保留确实依赖信任域证明的旧限定合同。仅为建议，本轮不实施。** 不是只豁免IDLE/r1/第3轴，也不是放宽到6°或逐tick重锚。

1. trust有独立数学作用：把actual、q_IK、累计驱动位置命令限制在整轮initial_q的轴对齐盒内；限速和单步限幅不能替代这个累计范围。
2. **当前移动共享的5°/25°盒缺少独立的全流程物理/任务必要性依据。** 它来自小目标开发范围和demo候选余量；未找到线缆、机械奇异区、厂家安全范围或当前移动几何模型有效域要求该盒的直接依据。FK、实际Jacobian适配、当前/预测几何、WORLD到位合同没有把“必须距整轮初态这些角度”当计算前提。
3. 不能得出全仓无消费者。**旧固定底盘、固定分区的policy/L2/L3名义预检，用±5°整盒旋转位移上界证明两机任意相对进度/等待的包络间隔。** 删除那里trust却继续沿用原整盒证明不成立。这是源码中真实的条件依赖，不是今天补造的安全理由；该固定root证明不能推广到移动共享。
4. 当前真实r1失败：仅在CPU派生对象中禁用 `_trust`，原 `propose` 通过全部其余数值检查；复用当前实际两机和r1预测中/终点几何消费者也通过。仅支持“该单步被trust单独拒绝”，不支持“删除后必4/4/全工作空间安全”。

移除当前全局盒会失去**相对初态的累计运动域兜底**，包括缓慢漂移/绕行及累计驱动偏置超盒的早停；其他守卫不会原样重建此职责。现有运动/几何/任务检查仍有各自范围，不能称为充分安全证明。另一方面，额外排除一批有限、关节合法、当前几何通过的命令，不足以证明这些排除对当前任务有必要。

## 2. 历史来源：工程范围、后续扩展与真实依赖

下文 `E/ = scripts/environments/`，文档相对路径按当前AgentRead层级。

| 时间/材料 | 当时范围与已实现事实 | 对必要性的含义 |
|---|---|---|
| [9/30首次方案§5.2、§6.2](../../202609/20260930/CR12_SINGLE_TARGET_POSE_EXECUTION_PLAN.md) | “本次小目标信任范围”：actual、q_IK、q_proposal距初始化actual每轴≤5°；目标约10.699mm/1°；明确不是重设硬限位。积分器previous累积是为保留静载位置偏置 | 首次小目标功能测试的工程范围，不是厂家阈值；不能按后来任务倒推原意 |
| [9/30实施§4–7](../../202609/20260930/CR12_SINGLE_TARGET_POSE_EXECUTION_IMPLEMENTATION_REPORT.md) | 原5°检查落地；单次600steps/5s到达，未触trust | 证明该小目标运行，不证明多任务全程必须5° |
| [10/8共享转交方案](../../202610/20261008/CR12_SHARED_TASK_FEASIBILITY_AND_HANDOVER_PLAN.md)、[10/9实施§2–4](../../202610/20261009/CR12_SHARED_TASK_HANDOVER_IMPLEMENTATION_REPORT.md) | 另一固定底盘M2/N1 profile为 `[5,30,5,5,30,5]°`；q2/q5约28°进退，24s参考；保留同一初始anchor/previous。代码 `E/_cr12_shared_task_profile.py::TRUST_DEG` | 并非项目历来所有场景都5°；这里是限定轨迹/clear转交合同，不能替代当前移动场景证明 |
| [10/9策略评估报告§CPU预检](../../202610/20261009/CR12_POLICY_EVALUATION_IMPLEMENTATION_REPORT.md)、[10/10 L2报告名义预检](../../202610/20261010/CR12_CONTINUOUS_EPISODE_AND_COLLECTOR_L2_IMPLEMENTATION_REPORT.md) | 固定root、分区任务；独立±5°盒覆盖100对跨机shape任意进度，扩margin后最小Y gap0.270116059m，原要求0.25m；L2保持原anchor跨episode | **确有整盒空间证明的前提依赖**；不是全信任盒自碰撞或原生可达证明 |
| [10/25接管方案§原合同/一次克隆](../../202610/20261025/CR12_POST_ARRIVAL_ARM_TAKEOVER_AND_BOUNDED_POSITIONING_PLAN.md) | 到站fresh c0仅接管，继承first-fresh initial/previous/trust/generation，不以停车q重锚；仍±5° | 延续已有小目标约束，未给当前大姿态、多任务的额外5°必要性证明 |
| [11/12 demo方案§5](../20261112/CR12_INTEGRATED_TASK_DEMO_SCENARIO_PLAN.md)、[实施报告§实现表](../20261112/CR12_INTEGRATED_TASK_DEMO_IMPLEMENTATION_AND_RUNTIME_REPORT.md) | 方案建议仅q2±25°以容纳候选主要姿态和名义余量，其余±5°；前者形成时未生效。后者已实现20s参考/26s窗口和同anchor接管，但首轮被后来删除的IK门拦住。当前 `MotionProfile.trust_degrees`及本轮原生状态均为 `[5,25,5,5,5,5]` | 不能把建议当已运行；当前实现与实际状态可分别确认。未找到其余五轴5°在移动共享中的新独立依据，不推测历史作者动机 |
| [11/14布局报告§4](CR12_STAGGERED_MULTIDIRECTION_DEMO_LAYOUT_DESIGN_REPORT.md)、[原生报告](CR12_STAGGERED_MULTIDIRECTION_DEMO_NATIVE_RUNTIME_REPORT.md) | 19理想接续前缀通过；采样最大绝对角约(4.200,21.823,4.775,3.964,4.677,4.521)°。早期t0接续q6≈−5.92°曾因此改目标。当前实际3/4后IDLE失败 | 理想反馈与受trust筛选后的目标可行性，不能反向证明trust必要，也未覆盖真实静载/idle响应 |

当前profile：`formal`和`manual_visible_local_v1`各轴5°；`shared_m2n1`另用5/30/5/5/30/5；`integrated_task_demo_v1`用5/25/5/5/5/5。`E/_cr12_demo_spec.motion_for`将当前integrated/staggered的执行profile映射到后者，baseline仍原路径。没有用今日默认值改写旧运行。

## 3. 数据与控制作用链

`E/_cr12_identifiable_translation_adapter.py::start_controller`（约52行）在每台机器人首个fresh native sample创建 `ActualOnlyController`：initial_q是该时刻实际q的float64不可写副本，不是零位常量、停车姿态或当前任务目标。真实起点有微小非零值。profile、trust及controller身份由adapter保留。

到站 `E/_cr12_arm_positioning_session.py::__init__` 克隆原controller，并要求initial/previous/trust/generation/limits/DT一致。第一次允许驱动后，`MultiRobotArmSession`接续任务、运输、retarget及idle均沿用该controller；不是每个任务重新初始化。

正式 `E/_cr12_pose_control.py::CommandIntegrator`（490–570行）：

```text
fresh actual q/dq + q_IK/reference
  → _check_actual: actual hard limit、actual dq、trust(actual)
  → _command_limits(q_IK): hard margin、trust(q_IK)
  → |q_IK - actual| ≤ .035 rad
  → proposal64 = previous_float32_as_float64 + 2*DT*(q_IK - actual)
  → _proposal_limits: hard margin、trust(proposal)、cmd-actual、cmd-step
  → float32量化 → 同一_proposal_limits再次检查 → dq_cmd检查
  → 当前/预测几何及正式目标写入资格 → 实际写入/readback
  → commit(同owner/generation且提交值逐项相等) → previous/generation更新
```

`DT=1/120 s`。初态、previous及trust数值进入session快照/adapter身份校验，并由 `E/_cr12_multi_robot_numeric_review.py` 435附近重建、`_proposal`再次调用正式数学实现。`_cr12_task_station_planar_handoff` 的clone/legacy分析、mounted readiness/translation监督器也检查该元数据连续性。**记录初态和防状态偷偷重置**有独立用途，不等于必须用初态盒否决每条合法命令。

本次各量（第3轴）：

| 量 | 含义 | 度 |
|---|---|---:|
| initial_q | 整轮首个fresh实际值 | +0.00175436 |
| actual q | source7106真实反馈 | −4.21222248 |
| idle reference / 本阶段q_IK | 7082退役边界锁定的最后已提交q_cmd；非新的IK解 | −4.74036430 |
| previous q_cmd | 7105已提交驱动目标 | −4.99761526 |
| proposal64 | 尚未通过检查的累计命令 | −5.00641763 |
| proposal32反事实 | 仅CPU允许后量化值 | −5.00641767 |
| proposal64−initial | 原实际触发量 | −5.00817199 |

所以actual和idle reference尚在盒内，previous也尚在盒内；首先被拒绝的是proposal64。原实现没有提交该命令。上层 `E/_cr12_multi_robot_runtime.py::after_outer_update` 1216附近捕获，调用 `bridge.fail`（关闭writes/失败pending）及 `runtime.fail(where='m2_main_service')`，进入原整轮failed-closeout；不是一个机器人局部忽略此任务。旧首错/退出/关闭缺项不变。

## 4. 各执行阶段及现有消费者

表中“可独立拒绝”指与其他数值检查数学上不等价，不代表每阶段都发生过；本轮仅IDLE有真实反事实。其余为SOURCE关系及已注明的历史证据。

| 阶段 | trust实际调用/继承 | 累计域职责与替代消费者边界 |
|---|---|---|
| A 初态、首次运输/到站接管 | fresh建anchor；passive `check_actual`；到站clone不重锚，首次propose检查三类q | passive还冻结原drive target、检查source/根运动/运输几何；当前未定位到必须initial盒的额外物理消费者 |
| B 多周期ARM_POSITIONING | 每个live boundary actual检查；DLS→propose检查IK/proposal，可独立拒绝 | 实际Jacobian/模型FK使用当前q/base；DLS小步约束局部线性更新，不依赖距初态5°。PoseMonitor仍对原WORLD目标/参考检查 |
| C 到位稳定保持 | 同controller继续propose/check_actual | 原2mm/0.25°、速度≤.01rad/s及121样本/1s由真实反馈负责，不由trust保证 |
| D Camera采集、HOLD_OFF/尾部反馈 | 仍有命令和实际检查，不在Camera启动时换anchor | 到位保持、source身份、请求/采集/OFF资源机制独立；trust不是图像或OFF合格判定 |
| E Complete/交付/双退役 | final反馈及边界检查；Complete由authority/receipt处理，本身不直接写q | 不能靠移除trust伪造Complete。下一段仍保留controller，已完成任务不自动终止本机维护 |
| F 任务间运输保持 | `begin_transport_hold`取当前actual q作transport_q_hold，但initial/previous不变；propose照常 | transport阶段还硬检查实际AGV系包络、carrier响应、根运动和两机几何；这些不是初态角度盒 |
| G 下一任务retarget | 由当前actual S/q/base建新参考/monitor，旧controller不换；与B相同三类检查 | 新目标还是固定WORLD任务；initial盒不是该目标/参考定义的一部分 |
| H 退役后IDLE_MAINTENANCE | `enter_idle`锁最后q_cmd作反馈reference；每tickpropose/check_actual，已证实独立触发 | idle只记录joint-reference误差，不运行WORLD PoseMonitor/到位保持判定；actual/command/几何仍工作。此例是r1已无自有任务而r0未结束，**并非全队terminal ACK之后无限idle**；全队终结分支会stop/seal |
| I 失败、取消/Release、重分配 | 当前移动共享首错→team writes关闭，不存在失败后换anchor继续原生恢复；不能臆造H2路径 | 旧固定共享 `Cr12PoseControlSession.submit_bound_segment` 在no-data cancel后保留claim、按退让参考控制并沿用anchor，clear后才R/转交；下一机器人有自己的controller。adapter release语义不是移动H2已实施证据 |

所有有持续命令的当前移动阶段都可被累计域独立拒绝；没有发现仅IDLE应豁免而其他阶段必需5/25盒的任务语义。因此建议按合同分界，不加针对本次轴/阶段的例外。

**真正依赖盒的旧消费者**：`E/_cr12_policy_path_preflight.py::_cross_trust_envelope`（128–147行）用 `2*sin(angle/2)*lever` 的串联旋转位移上界扩张固定root下各shape，再要求跨机Y分离；`run_policy_path_preflight`约264行、`_cr12_learning_path_preflight`约119行及`_cr12_learning_l3_path_preflight`约123行调用它。固定分区名义证据写明“whole trust boxes / arbitrary progress and waits”。当前移动几何改由实际carrier/AGV与9种actual/mid/end组合评估，不能拿那份固定root证明作本轮取消依据，也不能拿它当移动5/25°的必要性证明。

## 5. 与其他保护的职责对照

| 检查/直接消费者 | 保护对象、错误类型 | 依赖initial anchor？与trust关系及独有覆盖 |
|---|---|---|
| `CommandIntegrator._check_actual/_command_limits`硬限位/0.02rad command margin | 关节机械范围及驱动留量；actual允许原1e−3rad容差 | 否。trust通常更小但不能代替绝对机械限位；二者可同时拒绝 |
| `numpy_dls_actual`＋propose raw≤.035rad | 当前actual到单步IK增量过大/异常Jacobian结果 | 否。局部步约束不约束长期累计 |
| `_proposal_limits` cmd−actual≤.035rad | drive目标与实际跟踪差过大 | 否。可限制积分偏置相对actual，不限制actual与cmd共同缓慢离开initial |
| 同函数相邻cmd≤.00125rad | 单次位置突跳 | 否。与累计域不等价，且当前增益下raw界往往先约束；不把层叠检查都说成互相独立必要 |
| command≤.15、actual≤.25rad/s | 命令/实际速度异常 | 否；trust内也可超速，慢速也可出trust |
| `_array`、commit及source/session身份 | NaN/shape、过期/串台、命令与readback不符、偷换state | finite不依赖；身份快照保留initial/trust元数据。禁止改state与禁止超初态盒是不同职责 |
| FK/Jacobian/source姿态一致性 | frame、native反馈与模型/身份错误；任务WORLD坐标 | 直接使用当前q/base，不使用5°作为模型公式有效域；信任盒不能保证坐标正确 |
| `validate_current_geometry` / `_check_geometry` / `validate_team_candidates` | 当前self/ground/carrier、预测中/终点及两机9种混合组合 | 不依赖anchor；本轮调用了这些真实CPU消费者。离散包围几何不是连续扫掠/PhysX接触证明 |
| native contact/source检查 | 实际接触、反馈身份、时钟及原生有效性 | 不由trust推出；本轮不重验native contact |
| `check_part_bounds`/运输包络 | AGV系运动部件是否在运输范围 | 不依赖initial；PASSIVE/TRANSPORT硬检查，ARM/hold/IDLE仅`ACTIVE_DIAGNOSTIC`，不能说“全阶段包络硬门覆盖trust” |
| `PoseMonitor` / `check_arrived_hold` | 原WORLD到位/保持、参考偏离、进展/超时 | 不依赖initial；定位有，transport/idle不适用；不能把任务到位门当idle累计关节域兜底 |
| trust自身 | actual/IK/驱动命令相对整轮initial的累计姿态盒 | **独有累计域覆盖**。也可能限制多解绕行/慢漂移，但其数值未从当前目标风险预算推导 |

现有四板为`collision=False/rigid_body=False`（`E/_cr12_demo_surfaces.py`），离线布局检查有板面几何分析，运行时上述几何守卫不等于所有可见板的碰撞保护。5/25盒本身也没有全盒板面无碰撞证明。删除它不能被描述成“全工作空间仍然安全”；不在本轮追加新的板面硬门。

## 6. 真实失败与短窗口CPU反事实

`D = logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_native/`，原证据 `first_failure_limited_review.json`；`R = logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_4729b331/attempt_01/`。

本轮独立诊断 `B = logs/scan_assignment/20261114_cr12_initial_anchor_trust_review/`。`NoAnchorOnly(CommandIntegrator)` **仅在该脚本中**覆盖 `_trust`，不monkeypatch生产module；复原真实initial/float32 previous/generation/limits/profile，原propose先精确复现原错误，候选再走原计算和其他判据。没有clamp、放宽阈值或伪造实际feedback。

| 原单步量 | 复算值 | 原既有判据/结果 |
|---|---:|---|
| max actual dq | .03473327 rad/s | ≤.25，通过 |
| max raw reference−actual | .01325178 rad | ≤.035，通过 |
| max proposal32−actual | .01983029 rad | ≤.035，通过 |
| max proposal32−previous | .000220865 rad | ≤.00125，通过 |
| max command dq | .02650380 rad/s | ≤.15，通过 |
| 离硬关节边界最小距离 | 2.609709 rad | command需≥.02，通过 |
| 原正式propose | q_proposal trust拒绝 | 与历史首错相同 |
| 仅CPU去trust的propose | 返回有限float32 q/dq | 其余正式数值路径通过，未提交native |
| 原正式几何消费者 | PASS | 真实两机当前样本＋r1候选中/终点，9混合组合；r0固定于该刻q/carrier，不冒充整个下一移动carrier dispatch已通过 |

几何上下文使用本次运行 `result.carrier_configuration` 保存的真实collider readback及现有URDF/FK，未用空geometry或mock PASS。诊断脚本初次组装时修正了model构造、CONTACT_OFFSET上下文及JSON→NumPy矩阵恢复后运行完成；没有因此改生产消费者。

为解释累计命令，仅从**已知失败byte offset前24MiB**定位并读取有限片段，实际读取25,175,276字节，保存7081–7106所需小字段和末端两机样本；复算后来全部使用小缓存，未全流扫描/重hash 4.5GB raw。7082–7106共25个idle边界：

| source | actual q3° | previous q_cmd3° | 固定idle reference° | 下一proposal64° |
|---:|---:|---:|---:|---:|
|7082|−4.011217|−4.740364|−4.740364|−4.752517|
|7088|−4.044021|−4.812333|−4.740364|−4.823939|
|7094|−4.098765|−4.879734|−4.740364|−4.890428|
|7100|−4.155926|−4.941512|−4.740364|−4.951253|
|7106|−4.212222|−4.997615|−4.740364|−5.006418，未提交|

**直接证实**：idle reference取退役时最后驱动命令，而不是该刻actual；每tick保留previous积分，所以只要reference比actual更负，下一驱动命令仍继续向负方向累积。这个0.2s窗口actual向reference接近，误差约0.729→0.528°，命令却跨过initial盒边界，两者不矛盾。**未确定**：真实静载/PD/约束响应的完整因果及后续是否收敛；不能把它直接命名为底层失稳、保证永久漂移，或声称取消trust已修复idle参考语义。接下来若出现cmd−actual、真实速度/几何等异常，其原检查仍可能停止；本轮没有未来样本。

## 7. 有区分力的反例与已有合法接续

`B/counterexamples.json`保留11个小检查，其中10个为独立合成/数值例子及1个真实pose换阶段检查；不当作11次原生运行或统计样本。对数值例同时调用原formal与NoAnchorOnly，并单独调用trust判定以区分先触发顺序。

| 类型/输入 | 结果 | 能/不能证明 |
|---|---|---|
| A：合成actual超绝对上限；或q_IK进入0.02 margin | trust也会拒绝，但正式首错是硬限位/margin；NoAnchorOnly仍拒绝 | 删除trust不取消绝对关节保护 |
| B：理想跟随320tick，q6每步约.000333rad、速度.04rad/s，持续离开初态 | 正式第203tick首先拒绝q_IK=5.00382°，当刻actual仅3.85790°；无trust最终q6=6.11153°，其他数值界通过 | 累计域与速度/步长独立；理想反馈非动力学，未声称此轨迹几何全部可用 |
| B：本次真实idle proposal | trust单独数值拒绝；局部几何反事实通过 | 本次不是实际关节超硬限/速度超限；不能推出下一原生步或4/4 |
| C：合成raw DLS=.04rad；或previous−actual=.04rad；actual dq=.26；NaN | trust盒可放行，其他正式消费者分别拒绝raw/累计tracking/actual speed/finite | trust不能代替这些检查；NaN比较本身不能作为finite验证 |
| C：真实关节值不变，整体robot/carrier合成下移4m；或两机合成重叠 | trust实际检查通过；ground/carrier或cross AABB消费者拒绝 | 空间错误与关节累计域不同；是合成非法空间，不是本次真实接触 |
| A及阶段差异：相同实际base/carrier，合成FK q2=.55rad | 超25°trust；运输包络也拒绝`original_envelope_not_contained`；同pose在IDLE几何PASS且包络只诊断 | 不能把运输包络保护扩称全阶段硬保护；未改变其现有适用范围 |
| 真实t3 pose改按运输阶段评价 | 当前包络PASS | 仅该pose检查，不表示实际发生后续运输 |
| 合法多任务接续，复用既有小结果 | `20261114_cr12_staggered_multidirection_demo_design/transition_review.json`的19条均`PASS_IDEAL_FEEDBACK`，同anchor、无回零，t1→t0/t2→t3已覆盖 | 本轮读取既有结果，不重跑资格矩阵；未模拟真实gravity、idle或全部动态误差 |

D类边界贯穿全部反例：CPU不能独立证明未来连续动力学、安全性或任务完成。保留历史 `verified=true/complete=false`，不重新签发verified/Complete。

## 8. 待审的具体修改位置和影响

推荐的**一项处理方向**是合同级收窄：当前移动共享/显式demo不再把整轮initial盒当独立硬停止；旧固定root整盒证明及明确小目标试验仍按其已有合同解释，不能全局删除 `_trust` 或改 `FORMAL_PROFILE` 后让旧证明静默失效。

后续若批准，最小连接集中在：

1. `E/_cr12_pose_control.py::MotionProfile/CommandIntegrator._check_actual/_command_limits`：将当前长时移动合同的范围政策与历史profile明确区分；去掉该合同对actual/q_IK/q_proposal的累计盒否决，不保留轴3/IDLE例外，不改硬限、finite、积分器数学或任何现有其他数值。
2. `E/_cr12_demo_spec.motion_for`及当前baseline映射、session clone/adapter/controller-state继承：保持initial作为来源记录、previous/generation及身份连续性，不每tick重锚；显式版本化所批准的执行语义，不能靠把旧trust数组换成巨大数值。
3. `E/_cr12_multi_robot_numeric_review.py`与直接source/supervision合同：按**本次运行冻结的政策**解释，避免新runtime与旧reviewer一边通过一边拒绝；已有日志继续按原合同，旧失败不重写。旧policy/L2/L3整盒证明及固定共享退让合同不自动改变。
4. 回归只需本次真实反例、已有合法接续和保留保护；不是重验全部Phase B。新绑定和后续原生观察须用户另行授权，本轮没有prepare。

不能承诺该修改“无损保留一切保护”：累计姿态盒会明确失去；现有独立保护及原范围不变，实际任务时域不延长。对固定板非物理、主动阶段包络仅诊断、离散几何非连续证明、idle累积响应未观测后续等限制，应据实保留，不能叠加新门来交换删除旧门。若用户的真实需求是有明确理由的绝对工作域/线缆范围，需要其具体几何/硬件依据；本轮没有此依据，也不新增该任务为运行前置。

无需另开App来决定当前5/25°缺少通用必要性这个结论。后续实际取消是否使idle稳定、能否完成t0，是实施后观察的问题，不能靠本轮单步反事实回答。本轮审查结束，生产trust仍原样生效。

## 9. 复算命令与辅助证据

实际CPU命令（解释器已核对；脚本有CPU导入屏障，不创建App）：

```powershell
Set-Location 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -B logs/scan_assignment/20261114_cr12_initial_anchor_trust_review/repro/review_trust.py
```

诊断脚本语法通过；最后一次检查断言：原trust错误复现、其余原数值反例仍拒绝、实际局部几何反事实PASS、ground/cross反例拒绝。再次复算读取 `short_idle_source.json`，不再访问大raw片段。输出仅在本轮B诊断目录更新，不写历史或生产。相关生产源与正式配置本轮前后SHA256一致，见Task A的小范围清单；不做全仓hash。

| 结论/检查 | 文件位置 | 定位及用途/限制 |
|---|---|---|
| 历史首错及真实controller | `D/first_failure_limited_review.json`；`R/result.json` | source7106、实际q/dq、initial/previous/reference、generation6081；未提交拒绝proposal |
| 小片段来源 | `B/short_idle_source.json` | byte offset、读取量、7081–7106字段、两台末样本；保留原source/journal身份 |
| 单步反事实/余量/实际几何 | `B/real_counterfactual.json` | 原formal失败、NoAnchorOnly返回及9组合；r0冻结当前位置限制明确 |
| idle趋势 | `B/idle_trend.json` | 25边界；首错无submitted值 |
| 反例及消费者 | `B/counterexamples.json`、`B/repro/review_trust.py` | 生产函数调用；仅独立子类去trust |
| 合法19前缀 | `logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_design/transition_review.json` | 既有理想反馈结果复用；没有再跑 |
| 当前阶段/硬门 | `E/_cr12_pose_control.py`、`_cr12_multi_robot_control.py`、`_cr12_arm_positioning_session.py` | 本文§3–5符号/行号；源码存在与原生运行分开 |
| 旧固定域证明 | `E/_cr12_policy_path_preflight.py::_cross_trust_envelope`及L2/L3调用点；本文§2报告 | 支持按合同收窄，不能用于移动root |
| 原结果边界 | [本次3/4原生报告](CR12_STAGGERED_MULTIDIRECTION_DEMO_NATIVE_RUNTIME_REPORT.md) | Complete/交付/双退役3，ACK0；进程退出资源PASS与source STOPPED/cleanup缺项分开，未重审或修改 |

日志/诊断为本机证据，不保证随新checkout提供。本轮无Git写操作、历史清理或其他控制守卫调整。
