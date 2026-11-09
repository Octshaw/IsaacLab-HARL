# CR12 到站后 Arm 接管与有界定位方案

日期：2026-10-25。任务于 2026-10-24 23:58 创建 repro，跨午夜完成；保留起始日 repro 路径。**SOURCE + CPU DESIGN 完成；唯一候选待用户设计审阅。生产、正式 Q、运行 profile 未实施，App/physics/native 调用/真实 commit 均为 0。** 本报告只推荐 `cr12_task_station_arm_positioning_v1`（拟定名称）：沿当前 sleep-off 前缀，在同一个 fresh App 内切换到单 NumPy view 的有限 POSITIONING。

## 1. 九个问题的直接回答

1. **最新首 proposal 是下面完整六关节表**，来源 r1023/c1025 的实际保存事件，原 `CPU_PROPOSAL_ACCEPTED`。首命令不是 actual q，也不是当前 native 零目标；相对 previous 几乎不变。这由原积分器的 initial-anchor 命令累计语义产生，不改 previous 来消除差值。原限位、步长、速度、trust 检查及余量见 §2 与小型分析 JSON。
2. **还缺的接线**是当前 ActualOnly 后端中的显式定位阶段、一次 controller 转交、有限 joint 写口/读回事务、连续反馈与 PoseMonitor，以及阶段相关 source/geometry/acceleration 语义。native API 本机存在；当前生产链仍禁止这些 arm 写入。
3. **唯一优先路径**：当前 NumPy actual → 原 FrozenPoseSegment → 已存在 `numpy_dls_actual` → 原 CommandIntegrator → 现有 articulation 的 position/velocity target setter → native target 读回 → commit → 下一原 serial callback actual。保留一个 SimulationView；不接旧 Torch CUDA session，不另建定位控制框架。
4. **转交一次且保留上下文**：同一 fresh App 的 c0 完成边界，完成全部观察/源检查及持久记录后、旧终态 stop/seal 之前关闭旧只读使用；新 integrator 保留本 App initial_q/previous/trust/generation/limits/DT，旧新 object_id 分开。两 setter 都正常返回、必要记录完整、同边界读回精确匹配后才 commit，一笔一次 generation+1。
5. **旧 PARK 仍 NOT_ESTABLISHED**。拟议新 profile 依据固定站位/903目标已消费且 carrier pending=0、完整121点观察、当前可信 actual、必要 mount/contact/collision/joint 与首 proposal，准入一个有限定位实验。旧四项 1e-4/121 证书不作为这一新实验的前提，这是待审的合同变化，不修改旧 PARK，也不授予采集资格。
6. **阶段检查必须改解释**：native targets 与已提交命令对应；generation 按成功事务推进；ActualOnly 限旧阶段；运输包络和短停发漂移改为诊断、不冒充主动定位保护；必要碰撞、站位、挂接及 source 检查保留；rows1024…1983 必须有明确加速度诊断策略，不能意外回落原默认即停。
7. **分层判定**：setter 返回、native targets 匹配、下一边界 actual 已观测、最终定位成立各自记录。任何部分写入或读回失败保留可能生效的目标、禁止下一笔，不 rollback/retry；若 commit 已完成而 ack 日志失败，必须保留已递增 generation，不谎称未提交。
8. **下一轮一次 App 完成整个闭环**：fresh 原路线/固定观察 → 准入/一次转交 → 最多960命令与960消费反馈 → POSITIONED/具体失败/超时 → 停写封存。b≤4，source≤1987，physics≤1991（含≤4 drain）；720s PLAY、1200s owned-tree，主 App 1，普通工程恢复最多1，累计2400s。均只是待审建议，本轮没有创建 attempt。
9. **仍须实测**：写口在当前后端的支持行为、双 setter 的实际目标/反馈、主动 arm 对底座的影响、目标收敛及停止状态。待批准的是实际权限、有限定位准入和阶段语义、独立新 profile 及新预算；不需要先完成全场景认证或消除 telemetry UNKNOWN。

| joint | q_cmd rad | dq_cmd rad/s | q_cmd−actual | q_cmd−previous | q_cmd−native position | dq_cmd−actual dq | dq_cmd−native velocity |
|---|---|---|---|---|---|---|---|
| 1 | -3.452247256063856e-05 | 0.0 | -8.278138557216153e-05 | 0.0 | -3.452247256063856e-05 | 0.00019938804325647652 | 0.0 |
| 2 | -1.4497410120384302e-05 | 5.456968210637569e-10 | -0.0008713633060324355 | 4.547473508864641e-12 | -1.4497410120384302e-05 | -0.0003527320586727001 | 5.456968210637569e-10 |
| 3 | 3.0614592105848715e-05 | 0.0 | -0.0021192828025959898 | 0.0 | 3.0614592105848715e-05 | 0.00014047243166714907 | 0.0 |
| 4 | -5.360361319617368e-05 | 0.0 | 0.0002132450717908796 | 0.0 | -5.360361319617368e-05 | -0.0004100371734239161 | 0.0 |
| 5 | 0.00020032476459164172 | 0.0 | -0.002016524478676729 | 0.0 | 0.00020032476459164172 | 4.714799069915898e-05 | 0.0 |
| 6 | 0.00016431359108537436 | 0.0 | 0.00024014895461732522 | 0.0 | 0.00016431359108537436 | -0.0002927927707787603 | 0.0 |

## 2. 本次历史 actual 与首命令核对

小结果只保存 snapshot 引用，因此本轮只对 **20261024 sleep-off attempt_01 的 raw 做一次流式定向提取**，由事件类型与小结果引用共同确认 seq65307，随后全部复用 `[terminal_cache.json](../../../../../../../../logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/terminal_cache.json)`。未重跑1025组验收或121个 preview，也未读取旧 c905/row83/91 补值。完整 raw 65317行/282818533字节和 sealed 前缀65310行/282648750字节分别核对摘要；这不是重新验收全协议。

终态 clock=`[1025,8.541667112149298]`，r1023，owner token/accepted sequence均1025，OUTSIDE_STEP、pre=post、pending=0，PLAY generation=1。Stage、view、articulation、body/joint 映射、request identity、完整 source receipt 均在小缓存；历史 object_id 仅作历史溯源，绝不构成未来 App 权限。旧 controller object_id=`0x1da7d132fe0`、generation=0，trust 六轴均 `0.08726646259971647 rad`。原 native position 与 velocity targets 两者均为六轴精确零，来自实际 getter 包。

- `actual q rad` = `[4.8258913011522964e-05, 0.0008568658959120512, 0.0021498973947018385, -0.0002668486849870533, 0.0022168492432683706, -7.583536353195086e-05]`。
- `actual dq rad/s` = `[-0.00019938804325647652, 0.00035273260436952114, -0.00014047243166714907, 0.0004100371734239161, -4.714799069915898e-05, 0.0002927927707787603]`。
- `initial_q = previous rad` = `[-3.452247256063856e-05, -1.4497414667857811e-05, 3.0614592105848715e-05, -5.360361319617368e-05, 0.00020032476459164172, 0.00016431359108537436]`。
- `q_IK rad` = `[4.825892430582139e-05, 0.0008568661566811561, 0.0021498974897629416, -0.00026684866021324034, 0.0022168492032241293, -7.583537283595511e-05]`。
- `CommandIntegrator raw_delta = q_IK−actual rad` = `[1.1294298429712166e-11, 2.607691048771982e-10, 9.506110308643567e-11, 2.4773812938149592e-11, -4.004424136033746e-11, -9.30400424943318e-12]`。

`q_cmd` float32、`dq_cmd` float32；表内以 JSON 保存值完整展开。数学为 `q_IK=q_actual+Jᵀ(JJᵀ+0.01²I)⁻¹e`，`q_proposal=previous+(DT×2)(q_IK−actual)`，再量化 float32，并以量化后的 previous 差算 dq。首次 reference 在实际 Scanner 起点后 DT=1/120s 的四秒 quintic/geodesic 上；goal 从未移动到 actual。首步积分器 raw_delta max 约2.61e-10rad，而 q_cmd−actual 最大0.0021192828025959898rad、q_cmd−native target 最大0.00020032476459164172rad。**小 DLS 更新不意味着对原 PD 目标没有变化**。

原检查逐项以当前纯函数复算，`terminal_analysis.json` 保存完整逐关节余量：actual hard limit允许1e-3rad边界、actual速度≤.25rad/s、initial trust±5°；q_IK 与 q_cmd 距硬限位≥.02rad；raw DLS≤.035rad、q_cmd−actual≤.035rad、q_cmd−previous≤.00125rad（量化前后均检查）、dq_cmd≤.15rad/s。最关键余量：累计命令误差0.032880717197404014rad、previous步长0.0012499999954525265rad、命令速度0.14999999945430317rad/s、q_cmd trust0.087266462595169rad；不会重锚 previous。

最新实际 Scanner 到固定 WORLD goal 的误差为 **0.004821504162375519m / 0.0035157529641117015rad（0.20143780665420968°）**；位置尚大于原2mm门。首次reference距actual仅 `4.3461093229764244e-10m / 3.169103906339676e-10rad`，并未改变固定goal。actual/reference/goal变换、六列 native/adapted J 和全部余量以 `terminal_analysis.json` 为精确数值入口，正文最终数值见下方自动摘录。AGV 固定站位误差为 `[3.9141521146312663e-07 m,2.4758343496814266e-06 rad]`，它与 Scanner 定位误差是两个量。

完整 snapshot 保存 root/AGV/link6 pose、root/link6 COM及 link-origin twist、q/dq、COM local、实际 J 与六臂列映射、controller、目标、request、owner、source receipt、末 carrier target/消费时钟、固定121观察终点。native完整 J 来自 `[1,7,6,12]`，link6 row=6，arm cols=6…11；六列不可与前六浮动基座列混用。COM→link6 origin只转换一次，再旋到actual AGV。未缺失字段用旧数据或名义零补齐；原 targets 为零是实际证据，不是补值。缓存亦保留 native 目标 getter 原包。

本次 preview 的8个直接纯数值文件当前 SHA 与 preflight 绑定相同，故没有跨版本重建歧义。保存 preview 与此次独立重算的 first reference、q_IK、完整 proposal 一致；未来设计使用当前源码。NumPy float64与旧 Torch float32不声明逐位等价，只保留相同几何/DLS公式和原量化命令约束。


### 实际首命令的全部检查最小余量

| 原检查 | 单位 | 六轴最小余量 | 结果 |
|---|---|---|---|
| actual q >= lower-0.001 | rad | 2.968956532491371 | PASS |
| actual q <= upper+0.001 | rad | 2.967242800699547 | PASS |
| abs actual dq | rad/s | 0.24958996282657608 | PASS |
| actual from inherited initial | rad | 0.08514717979712048 | PASS |
| qIK-actual | rad | 0.034999999739230896 | PASS |
| float32 dq command | rad/s | 0.14999999945430317 | PASS |
| ik >= lower+0.02 | rad | 2.94795653275214 | PASS |
| ik <= upper-0.02 | rad | 2.9462428004387777 | PASS |
| ik from inherited initial | rad | 0.08514717970205939 | PASS |
| proposal_before_float32 >= lower+0.02 | rad | 2.9470851691851374 | PASS |
| proposal_before_float32 <= upper-0.02 | rad | 2.9471141640057805 | PASS |
| proposal_before_float32 from inherited initial | rad | 0.08726646259537033 | PASS |
| proposal_before_float32 from actual | rad | 0.032880717198988364 | PASS |
| proposal_before_float32 from previous | rad | 0.0012499999956538483 | PASS |
| proposal_float32 >= lower+0.02 | rad | 2.9470851691853386 | PASS |
| proposal_float32 <= upper-0.02 | rad | 2.9471141640055794 | PASS |
| proposal_float32 from inherited initial | rad | 0.087266462595169 | PASS |
| proposal_float32 from actual | rad | 0.032880717197404014 | PASS |
| proposal_float32 from previous | rad | 0.0012499999954525265 | PASS |


固定WORLD goal SHA256=`086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b`；原request attempt_id=`attempt_01`，request SHA256=`0ba896fe9b6856d4680e3159780c5827ac7b7f133219eb07b49acfabaa7e7839`。末carrier目标index902已在c905消费，c1025 pending=None；该c905仅是本次末carrier消费记录，不是拿旧c905终态替代本次c1025。

| 本次已保存输入 | 精确值/定位 |
|---|---|
| root WORLD COM twist [m/s,rad/s] | `[-2.4005392333492637e-05, -2.161559859814588e-05, -7.395934517262504e-05, 7.208806346170604e-05, -0.00014761972124688327, -0.00014551407366525382]` |
| root WORLD link-origin twist | `[6.559585524010424e-05, 2.37239074506682e-05, -7.556623320190065e-05, 7.208806346170604e-05, -0.00014761972124688327, -0.00014551407366525382]` |
| AGV WORLD COM twist | `[-2.4005392333492637e-05, -2.161559859814588e-05, -7.395934517262504e-05, 7.208806346170604e-05, -0.00014761972124688327, -0.00014551407366525382]` |
| AGV WORLD link-origin twist | `[6.559585524010424e-05, 2.37239074506682e-05, -7.556623320190065e-05, 7.208806346170604e-05, -0.00014761972124688327, -0.00014551407366525382]` |
| link6 WORLD COM twist | `[2.4803912310744636e-05, -7.761275628581643e-05, -6.19038546574302e-05, 3.2002615625970066e-05, 1.257609164895257e-05, 0.0003579218755476177]` |
| link6 WORLD link-origin twist | `[4.998605426782894e-05, -8.941646729141392e-05, -6.374070762228782e-05, 3.2002615625970066e-05, 1.257609164895257e-05, 0.0003579218755476177]` |
| link6 local COM m | `[0.060712672770023346, 0.060718219727277756, 0.11853282898664474]` |
| actual root/AGV/link6、Scanner、fixed goal、first reference 4×4 | `terminal_analysis.json:poses` 六个完整矩阵；不从显示位数逆推 |

## 3. 最小接口与写口

| 环节 | 输入/输出、类型、索引、单位/坐标 | 时钟与 owner | 当前事实与最小接线 |
|---|---|---|---|
| actual source | 单 NumPy view；原native float32包复制为数值sample；q/dq `[6]` rad/rad/s，7体pose `[4,4]` WORLD，J `[1,7,6,12]`→`[6,6]` | 唯一 serial owner，在OUTSIDE_STEP当前 completed；保持原一次update及8 getter | provider/read、_validate_sample 已存在；active receipt明确替换passive专属check名称，仍证明实际执行了所有必要check |
| reference | actual Scanner `[4,4]`作为起点，固定 WORLD goal不变；NumPy float64；`FrozenPoseSegment.reference(n*DT)` | c0保存起点；每tick目标身份不变 | 复用 _pose_continuation:16–43；无Camera依赖 |
| frame/J | actual AGV/link6、local COM、body/joint实名映射；link6=6、arm=6+joint_ids；WORLD J→link6 origin→actual AGV | 使用同一份当前sample，不以carrier命令替代actual | handoff.numpy_dls_actual:132–162可抽成共享纯数值helper或直接复用；每步验证reference point，不加base六列/额外base贡献 |
| DLS/propose | float64 q_IK `[6]` → 原float32 q_cmd/dq_cmd `[6]` | 当前controller proposal归属、generation及同clock | 复用 CommandIntegrator:485–564；现ActualOnly禁止调用，需新实例 |
| native提交 | C-contiguous float32`[1,6]`，uint32`[1]`=`[0]`为articulation instance；joint_ids仅重排列 | 同owner、同完成边界；position后velocity，各一次 | 本机 ArticulationView.set_dof_position_targets(data,indices), set_dof_velocity_targets(data,indices)；正常隐式None，backend false抛异常，不能要求True |
| native读回/commit | 两 get_dof_*_targets()返回float32`[count,max_dofs]`缓存；立即独立copy，按joint_ids取六轴；与本proposal逐元素精确相等 | 同边界无额外physics/update；先保存transaction必需证据再commit | MountedNumpyAdapter.submit_hold:659–691是顺序模板，但缺细粒度部分失败记录；新窄port补齐，无 robot.write_data_to_sim 这个Torch包装步骤 |
| actual反馈/定位 | 下一边界原sample、必要guards、Scanner WORLD误差、dq；两个target getter与last committed命令比较 | c0+n；上笔消费一次后才能下一笔 | 新profile持久session仅持integrator/reference/monitor/last transaction；不挂旧Host、CaptureRunner或新物理循环 |

旧 `_cr12_scan_executor._native_state/_native_jacobian:57–80` 强制 Torch float32 CUDA:0，旧 session 构造和步进还绑定robot、sim、render/capture上下文。仅把 NumPy 转tensor既不能补齐这些所有权，也不能取得当前受禁写端口。当前 NumPy路径已经有正确frame与DLS纯计算、float32命令检查和 native写口模板，故无需迁移整个session。

installed 静态定义位置：preflight绑定的 `omni.physics.tensors/impl/api.py` ArticulationView setter1530/1563、getter1645/1674；详细绝对路径/摘要在 `ports_audit.json`。本轮未import或调用这些API。getter读回仅证明目标缓冲匹配；不证明引擎消耗、实际力矩或瞬间q到达。

## 4. 一次转交与非原子双目标事务

未来 fresh b∈{2,3,4}，定义 `c0=b+1023`。转交位置是当前 `TaskStationPlanarRuntime.callback` 完成row1023 source/guard/parking/readonly export和该样本持久记录后，**在740–762附近 terminal stop-intent/seal分支之前**。新profile把这一点作为观察阶段结束，不能设置整轮最终endpoint/seal或释放后再恢复。旧profile走原路径；新profile只在合法准入成立时继续。同一个App、同一个已有view、同一个serial owner、唯一physics推进者保持。

转交记录包含旧新实例identity、当前clock/Stage/PLAY/view/owner、request与goal digest、actual source ref、原controller全state及limits/DT/profile。原ActualOnly实例保留只读审计引用，不再进入check_passive或被当作activecontroller；新 pc.CommandIntegrator 使用同App原initial_q，逐字段保留previous/trust/generation（当前转交是0），断言继承一致后替换唯一active指针。构造时生成的新object_id真实不同。不得每callback构造实例，不得从历史snapshot生成可用实时权限，不把snapshot重打时间戳。

写权限来自**未来明确获准的新profile和runtime的这一次实际转交**，不来自preview/status字段。新profile专用adapter.initialize先执行完整super.initialize，保留原只读代理_setters清空；随后仅把self.articulation.set_dof_position_targets和set_dof_velocity_targets两个当前native view bound methods保存在私有槽。新submit_arm经显式phase/owner/controller/generation/one-use scope检查后，以MountedNumpyAdapter._call记录并调用；这是新profile明确替代的两项写权限，旧DriveEvidence blanket ban和旧_ReadView不修改。旧passive入口保持禁止，不向只读代理暴露通用setters；只有phase=ARM_POSITIONING、当前proposal及一次transaction允许两个指定调用。旧DriveEvidence初始化清除_setters以及_ReadView过滤不能靠父类旁路偷偷绕开，须在新显式子类构造/初始化定义受限口并测试。没有第二个view、root setter、速度清零、effort或state写口。

每笔事务固定顺序：

1. 当前source/goal/controller/context仍匹配，上一笔已被下一actual边界观察；原propose及实际/预测geometry检查通过。复制不可变float32参数、保存command_id/owner/generation/clock与意图；记录失败则未调用setter。
2. 记录position attempt→调用→正常return(None)或exception；成功返回后才记录velocity attempt→调用→return或exception。每个attempt即可能改变目标；异常不等于未生效。
3. 两调用返回后，在同clock读取position及velocity targets，分别copy并核对完整六轴float32参数；无physics/update补步。保存读回、匹配和commit前完整记录。
4. 原 `commit(proposal,readback_q,readback_dq)` 一次；只有成功时previous更新、generation+1。记录commit结果并标pending consumption。postcommit ack失败属于“已commit但记录不完整”，关写且保留真实generation。
5. 下一原physics完成callback获取新actual，先源/接触/几何/挂接/关节/站位检查，再将上笔标OBSERVED_AFTER_ONE_PHYSICS_INTERVAL，记录actual q/dq、Scanner误差和与前样本差。此标签表示时间关联实际响应证据，**不宣称唯一因果或要求下tick精确到达q_cmd**。若无可辨数值变化则报告未观察到辨识性变化，不能加dither制造变化。

position已返回但velocity失败、任意readback失配/异常、记录缺失：保留各调用attempt/return/exception、可知native目标及last committed状态；不commit、不自动重发、不rollback，禁止之后所有命令并进入封存。首setter抛异常也保留可能部分生效。commit前失败时activegeneration不变，但native可能不等于previous，此时绝不能假设旧命令仍是唯一目标。最后目标可能在drain继续被驱动，停止新写入不是停机确认。

## 5. 有限定位准入及直接受影响守卫

准入不是“preview PASS即可控制”，也不是等待旧PARK变绿。必须是获准的新profile、未seal的fresh同App完整原前缀、固定站位、903目标全部消费且无pending carrier、121点观察完整、当前source和必要几何/接触/挂接/关节检查完整、固定goal/context与controller未漂移、当前首proposal和其短预测几何通过。没有新静止阈值；不把1秒被动历史外推成4/8秒主动响应上界。

| 检查 | 前缀/被动阶段 | 推荐主动POSITIONING语义及用途/后果（待审） |
|---|---|---|
| 原四项1e-4 / 121 PARK | 原结果和首失败锁存，当前NOT_ESTABLISHED | 不是新有限实验准入证书；仍可记录，不重开无限观察，不伪造PASS。该证书未给出arm损伤或目标收敛标定；实验用当前反馈和有限停止判据 |
| source、时钟、mapping、root/body、FK/J、瞬时twist、FD | 原来源与数值正确性 | 保留；fail/缺必要数据禁止写入，不能降为preview错误或用另一getter替代。连续actual和当前J是DLS及结果真实性必需 |
| authored/native targets与generation | targets恒原source、generation=0、ActualOnly无写 | active targets对本笔读回/last committed命令，generation对成功transaction数；检查被修改/漏commit/重复submit。仅改变阶段语义，不允许任意target |
| transport body-fixed不外伸包络 | 原运输准入/运动/观察继续执行 | active记录其margin但不以外伸单独停止；驻停定位允许臂在车体外工作。保留实际pose下碰撞mesh包围盒的保守AABB地面/非相邻重叠检查（contact另由native矩阵判断）、carrier几何/碰撞关系、contact检查，保留q_actual→q_proposal中点/终点FK sanity；后者非完整swept-volume证明 |
| fixed station `.5mm/1mrad` | actual AGV对预定站位 | 保留为本任务“固定站位”的有界工作域；离域禁止新command，报告BASE_LEFT_APPROVED_STATION；不是静止或硬件损伤阈值。每步用actual base仍必要 |
| carrier-root `.5mm/1mrad`，root-AGV原identity门 | 区分物理挂接和数据一致性 | 保留。偏差可表示挂接/当前模型不再在受测范围，禁止继续依赖该状态定位 |
| row903后50µm/1mrad短停发漂移及50µm M0传播 | 验证被动停发/运输传播 | 不作为主动arm新停止门；主动驱动可能改变形变/响应，旧无arm事实无此保证。继续测量并标ACTIVE_DIAGNOSTIC；由站位、挂接、source及碰撞门承担明确保护，不把几个不同参考点合并 |
| 原base速度/逐步位姿变化上限 | 原有限运动模型域 | 保留`.1+5e-6 m/s`、`.15+5e-6 rad/s`及原DT相关增量界，限制实验离开已定义有限运动域；超界停写，非PARK判据/厂家安全值。FD一致性原值不因arm而放宽 |
| acceleration预算`.1012/.3012` | 已批准rows1…1023记录DEVIATION，fresh初始仍原STOP | 新profile显式把rows1024…1983命名ARM_POSITIONING、继承成对actual和同一source ref，只对这两个模型预算记录偏差；不是损伤阈值，不以单次超预算吞掉其余失败。scope缺失、clock/identity不合格仍失败；不全局改默认，不给drain伪造source |
| joint limits/trust/command-step/actual speed | 原数值保护 | 保留原值，每个proposal与反馈都检查；不为当前首笔或未来收敛改变initial anchor、PD/solver |
| 最终POSITIONED | 不存在于旧被动路径 | 原PoseMonitor：2mm/0.25°、maxabs dq≤.01rad/s、reference完成后121点/至少1秒，8s内；任何必要guard失败锁存失败。仅运动学Scanner定位，不是Camera曝光稳定或任务完成 |

`validate_current_geometry:368–403` 当前把carrier_geometry、original_collision、original_envelope合并为单PASS；新profile需拆分其用途，仅body containment改为诊断，保守AABB检查或native contact失败仍停（AABB重叠不等于真实contact）。`_forbidden_writes_zero`、check_passive、capture_drive_targets/_setters清除、readonly gen0断言、source receipt检查名和硬编码sample/row域必须一起审阅，不可只插入setter然后把原错误catch掉。

carriers保持原物理存在、excluded mount、无新目标、无pose/velocity/state复位；不新增base-twist前馈、主动底座稳态控制或whole-body求解。当前实际误差和首proposal未显示必须引入这些研究才能做一次有限实验；实际耦合仍待下一轮观测。未知不被写成安全或必然收敛。

## 6. 新一轮一 App 有限闭环与预算

沿当前sleep-off候选的匿名session、GPU/TGS/Fabric-off/单NumPy、同一serial legacy owner和原路线，完成固定观察。仅在上述合法位置切入，不运行旧LifecycleHost.activate_arm路径：它仍继承BaseHold，Host后续submit_goal/runner会进入采集/authority上下文。新私有runtime把原 PoseMonitor 的POSE_REACHED映射为新profile的POSITIONED终态，绝不自动创建CaptureRunner/Host claim/C/R。旧入口和旧profile保持。

`n=1…960`，command n在 completed=`c0+n−1` 提交，reference=`n*DT`；其物理消费与actual读回在 `c0+n`。monitor以local step=n、local elapsed=`t−t0`（校验与n*DT误差）运行，native h=`0.008333333767950535s`，控制DT=`1/120s`；960h约8.000000417s，处于原monitor计数/时钟容差内。reference在n=480完成；稳定最早n480…600，成功最早5秒。8秒960包含整个稳定窗，不是8秒再加1秒。末笔反馈本就在n960，无须第961笔或额外成功读回。

成功/失败callback先处理最后命令的已观察或未确认状态、禁止下一笔，再封存和原关闭。失败可能在提交前、部分提交、反馈或日志阶段；分别保留last target/commit/pending事实。drain≤4只是已有关闭机制额度，不得算定位证据或在其中发控制。未有物理停止证明则STOP_UNCONFIRMED；即使POSITIONED成立，也只是在最后有效边界的有限结果，不声明App关闭前永久保持。

| 预算项 | 推导与建议上限 |
|---|---|
| 初始化 | 保留b∈2…4；不为了复现c1025强制b=2 |
| 移动/观察前缀 | 903 carrier targets/消费，1023 measurement，固定121观察点 |
| arm | ≤960笔position+velocity事务、≤960消费actual反馈；任何失败立即停止后续笔 |
| source/legacy callback | b+1023+N≤1987；同callback不重复8 source getter或update |
| 总measurement/physics | 1023+960=1983；b+1983+drain≤4+1983+4=1991；b=2且drain1、满960时1986 |
| source与目标API | 8个原source getter各≤1987、原update≤1987；target getters在前缀每样本2次，主动每反馈2次加每提交同边界2次：每种≤(4+1023)+2×960=2947，总≤5894；setter每种≤960；成功commit≤960。异常提前停止，不能补读补写凑数 |
| PLAY updates | 保留原2400作为调度上界（不是physics额度）；独立physics1991先管住实际推进，禁止用剩余updates追加物理 |
| wall | 原1026 updates/195.156s≈.19021s/update；1991投影约378.7s。保持原360/195.156的调度余量得到约698.6s，取720s用于新transaction记录；180s构造+120s stage+720s PLAY+60s close+120s监督/IO余量=1200s owned-tree |
| Apps | 1主App+最多1普通工程恢复，总owned-tree≤2400s；一旦取得可信定位失败/物理判别，不用恢复槽筛选成功。新预算待批，不继承或消耗旧剩余槽 |

未来只需一次完整有界里程碑内分别报告：prefix物理协议、准入、first pair submission/readback、每步source与反馈、positioning error/stability、停止/资源。当前历史 telemetry exit1、RESOURCE_CLOSEOUT FAIL、aggregate INCOMPLETE保持；原物理protocol独立完整及终态有限接受亦保持。当前outcome依据outer.advance_allowed决定汇总成功，但不是同App arm切换的入口：新profile应在运行中以fresh前缀合同切换，结果按层汇总，不能以旧aggregate PASS作为读取终态/设计实施的前提。无需改角色白名单、禁telemetry或另开关闭专项。

## 7. 下一轮最小源码改动清单（本轮均未修改）

| 位置 | 具体变更及理由 |
|---|---|
| 新私有profile/entry与既有planar dispatch | 显式选择本候选；复用既有sleep-off前缀、geometry资产、serial机制；预算按§6；旧profile常量/行为保留 |
| _cr12_task_station_planar_runtime.callback及明确子类 | row1023成功分支在stop/seal前一次转交；持久active session；后续callback的source→last command response→monitor→next transaction；终止只在arm结束/失败；不设置旧整轮完成标志后再复活 |
| 新窄NumPy adapter，现 _mounted_numpy_adapter.submit_hold模板 | 复用原view/context/_call记录与guard；初始化保留两个明确native方法，phase合法后才开放；同boundary各调用与readback详录；部分fail锁存；不新增root/effort/state写口 |
| handoff纯math、pose_control、pose_continuation | 优先直接调用现有numpy_dls_actual/FrozenPoseSegment/CommandIntegrator/PoseMonitor；若抽取DLS只移动共享纯函数，不改变公式/限值；新一次状态继承工厂负责可写新实例，不解除ActualOnly禁令 |
| _identifiable_translation_adapter/runtime与source receipt入口 | 被动检查保持；active分支检查last committed/native targets与generation，禁止默认恒零/恒state；新active source checks不虚报旧controller_unchanged/geometry_envelope |
| _mounted_transfer_scene.validate_current_geometry及active predicted geometry | 按§5拆分运输containment与实际collision；保留carrier/arm碰撞及实际contact；preproposal两点FK检查沿旧用途 |
| acceleration diagnostic scope、pair/writer的profile域 | 有界新增ARM_POSITIONING row映射及事件引用；明确记录模型偏差，保持source/identity/FD/速度等其余失败；旧默认STOP不改 |
| bounded supervision/result | 新profile counts/terminal层、setter部分失败及只定位结果；readback≠actual≠positioned；历史资源失败不洗白，不触碰角色策略 |

最关键尚待运行验证的是**当前同一NumPy articulation view的两目标写口在实际active阶段能否返回、读回及产生有效反馈**；静态支持已定位、CPU事务已定义，下一轮在同一完整定位App中分层验证即可，不需再增加“setter单独App”。

## 8. CPU证据、执行与保护

全部用固定 `C:\isaacenvs\isaac45_harl`，通过 Conda运行；repro设native/Torch/CUDA import拦截，数学模块原文件只读。proposal用历史actual；transaction的writes/commit与后续输入是明确 **SYNTHETIC**；monitor输入是SYNTHETIC，不是PhysX轨迹。CPU通过不表示实际转交、驱动、稳定性或闭环收敛通过。

本轮普通工程修正：预算CPU最初误写不存在的异常类名，已按实际函数抛出的ValueError修正并重测；未改生产异常行为。交付汇总校验一度假定所有顶层status均为PASS；事务结果实际采用CPU_DESIGN_SUPPORTED，已改为核对该明确状态与47项passed=true，不更改原结果标签。

执行工作目录 `E:\Project\IsaacLab_HARL`。R=`logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/`。下列命令仅CPU；terminal_extract只执行过一次，复现其后分析优先复用现有cache，不重复raw。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/terminal_analysis.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/adapter_cpu.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/takeover_cpu.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/positioning_budget_cpu.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/protect_scope.py --check
```

源/J适配、事务和counterexample的逐项结果与当前actual数值摘录在本报告末尾完成表。没有对 production 或正式 Q 增加测试/改动，未import native、无GPU、未建attempt。保护仅核直接相关53源码/正式Q、9历史/规则小文件、既有26installed与30资产绑定、真实配置、HEAD/index及旧raw stat，不生成全仓/安装库存。TASK_PROGRESS只加当前交接、REPORT_INDEX只更新该主题局部，旧正文/失败报告不回写。

## 9. 审阅边界及辅助证据

用户本轮明确要求“完成唯一候选、最新终态核对和必要CPU检查后停止”；因此停止在设计审阅点。请审阅§4的实际写入权限转交、§5有限准入/阶段语义及原定位成功判据、§6新预算。只有后续明确批准实施和真实App，才进入生产接线及这一新鲜有界定位里程碑；本报告或导航更新均不授予该权限。

| 证据 | 位置/定位 | 支持与限制 |
|---|---|---|
| 已接受sleep-off前缀 | [历史主报告](../20261024/CR12_SLEEP_OFF_INTERVENTION_IMPLEMENTATION_AND_RUNTIME_REPORT.md)；L/attempt_01小结果 | 1025source完整、固定观察、历史PARK/DEVIATION/资源FAIL保持 |
| 实际终态/preview | [terminal_cache.json](../../../../../../../../logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/terminal_cache.json)、terminal_extract.py；event65307与原小结果引用 | 最新完整保存值；HISTORICAL_ACTUAL，不能当未来控制凭据 |
| 精确首proposal与余量 | [terminal_analysis.py](../../../../../../../../logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/terminal_analysis.py)/json | 原纯数值复算；无写入/响应证明 |
| 当前端口/frame与installed定义 | [ports_audit.json](../../../../../../../../logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/ports_audit.json)、adapter_cpu.py/json | 本机源静态事实与定向CPU数学/映射；真实setter未运行 |
| 转交与非原子事务 | [takeover_cpu.py](../../../../../../../../logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/takeover_cpu.py)/json | SYNTHETIC模拟写入/commit及失败反例；不是真实权限或PhysX响应 |
| 原monitor时间/预算 | [positioning_budget_cpu.py](../../../../../../../../logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/positioning_budget_cpu.py)/json | 8项纯monitor/计数检查；没有动态收敛证明 |
| 范围保护与局部导航 | [baseline.json](../../../../../../../../logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/baseline.json)、final_integrity.json、navigation_check.json | 相关文件保护；logs可能被Git忽略，仅本机可取，不暗示新checkout包含 |

以下为同一报告的最终数值与CPU结果摘录：

| CPU检查组 | 实际结果 | 核心证据与范围 |
|---|---|---|
| c1025精确重建 | PASS，first reference/DLS/两proposal全字段一致，19项原余量均通过 | 8纯数值源及URDF与preflight匹配；缓存未变；不是旧c905 |
| frame/port/必要几何接触反例 | 18/18 PASS | 浮动J/实名重排、COM一次转换、WORLD坐标共变、rad单位、float32/uint32；真实几何函数合成地面/非邻接碰撞失败、read_contacts纯CPU载荷.099N接受/.101N拒绝 |
| 接管与事务 | 47/47 PASS | 两实例、状态继承/跨callback gen2、stale/crossApp/错goal/错controller拒绝、双setter部分失败、readback失配、commit前日志失败以及commit后ack失败；无PARK/Camera/Host升级 |
| monitor与预算 | 8/8 PASS | 最早n600成功、n960未完成稳定则超时、source失败锁存、原1024域拒绝、b2/3/4计数、native h与DT区别 |

这些计数单位不同，不相加成“整套runtime通过”。frame检查在NOMINAL中COM转换误差2.22e-16、故意二次转换误差约0.118214，线J中心差分误差约2.33e-10m/rad，共同WORLD变换的DLS差约2.66e-15rad；只证明局部数学性质。CPU transfer使用明确标SYNTHETIC的context/后续样本，保留历史缓存只读；它不认证任意外部字典，也不表示未来active source receipt已生产接线。
