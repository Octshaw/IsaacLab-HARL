# CR12 同一 App、同一 episode 两任务接续：源码方案与 CPU 验证

日期：2026-10-28，Asia/Shanghai。**唯一主方案及CPU结果待用户/GPT审阅；两任务真实组合为RUNTIME_UNVERIFIED。** 本轮只做SOURCE＋CPU；App/attempt、真实physics/native/control/render/Camera、生产/正式Q/profile修改、策略/训练/checkpoint及Git写均0。没有使用前轮剩余App槽，也没有准备可自动启动App的入口。

前轮[单请求运行报告](CR12_SINGLE_REQUEST_EXECUTION_LIFECYCLE_RECONNECTION_RUNTIME_REPORT.md)及本次资源关闭已获用户限定报告级接受；[单请求设计](CR12_SINGLE_REQUEST_EXECUTION_LIFECYCLE_RECONNECTION_PLAN.md)为接口前置。旧报告的待审文字、supervisor/reviewer失败、错误诊断字段及历史预算保留。本轮不向历史App补claim、C或第二任务。

路径：仓库`E:\Project\IsaacLab_HARL`；`E=scripts/environments/`；`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`；`L=logs/scan_assignment/20261028_cr12_lifecycle_reconnection/`；`R=logs/scan_assignment/20261028_cr12_two_task_continuation_plan/repro/`。源码位置按本轮读取版本；输入SHA见R保护与各CPU结果。

证据标签：**SOURCE_CONFIRMED**为当前源码事实；**HISTORICAL_ACTUAL**为前轮真实记录；**CPU_RECOMPUTED**为原纯函数重算；**SYNTHETIC/NOMINAL**为合成事件或点态传播；**DESIGN_PROPOSAL**为待实施接口；**RUNTIME_UNVERIFIED**为尚未取得的真实运行证据。

## 1. 十项直接回答

| 问题 | 本轮结论 |
|---|---|
| 1. 两个固定任务 | 保留task0站位`[.3,0,.053,π/12]`和原Scanner WORLD目标；task1站位`[.45,.10,.053,π/6]`，另一个预先由原FK生成的WORLD目标。站位相差180.278mm/15°，Scanner目标相差231.539mm，包含真实意义上的再运输与再定位。 |
| 2. N2正式能力 | 原domain/facade/authority/terminal及adapter `single_m1n2`已支持E1/M1/N2；当前mobile bridge/profile仍仅M1N1。推荐未来N2移动profile直接复用`single_m1n2`，不增加adapter别名或改身份门。 |
| 3. C0与下一claim | 正式CPU中C0令tasks=[COMPLETED,AVAILABLE]、robot=NEEDS_ASSIGNMENT，原terminated=false；完成receipt及两退役后finish当前Ak，留在下一OPEN再合法选择task1，不逻辑reset。 |
| 4. 退役与延续 | binding0/request0逐项退役，data0/receipt0归档；同App/Stage/PLAY、domain/episode、物理view、session/controller、Camera/product/observer延续。只在C1终端后最终release/seal/退出。 |
| 5. 第二运输保持 | 在C0最新完整actual锁定关节参考q_hold，复用同CommandIntegrator的initial_q/previous/trust/generation，每区间沿原position→velocity→读回→commit→actual事务保持。运输时不追踪旧WORLD goal，不回零。 |
| 6. 三处接点 | A首joint位置目标与previous/native完全相同；B首carrier packet与当前carrier逐值相同；C按原首步reference(DT)计算，NOMINAL首位置目标变化9.095e−13rad。具体原值、假设和拒绝反例见§4。 |
| 7. Camera第二请求 | 同一owner/product上增加窄READY_OFF绑定、连续revision与请求代际、入口事件封套及同域源时间窗口判别；原strict freshness、30/6 OFF、完成guard和receipt退役继续使用。不是只把quota改成2。 |
| 8. D12与权限 | 全episode一个b和连续全局k；C0块末同主线程/同ContextVar完成业务切换，新增physics0。关闭binding0许可，claim1/Ak/binding1后才授新许可；task-local计时不重置全局counter/transition。 |
| 9. CPU范围 | 最终canonical04：13方法PASS；Camera02：10方法PASS；控制03：18项PASS；调度/预算02：3方法PASS。各集合有联测重叠，不累加为总通过数；保留原失败。物理、Camera事件为SYNTHETIC，控制后半段为NOMINAL。 |
| 10. 下一轮内容/预算 | 一个fresh App串行完成两任务；建议业务5544区间/462块、source5548、physics5552、joint命令4521。1主App＋最多1普通工程恢复，每树2400s/累计4800s，仅建议，当前无运行授权。 |

## 2. 唯一主方案与正式业务证据

采用拟议显式profile `cr12_task_station_lifecycle_m1n2_v1`：两个任务在episode开始前冻结，确定性proposal依次task0、task1；仍走原resolver/claim。当前bridge的`assignment_problem`（约119–124）以copied actual到固定目标的欧氏距离生成cost，feasible_mask则是显式fixture True，不能把它写成已计算IK/碰撞可行性。未来两任务按这两个实际来源扩维；具体运动仍另经当前状态、路径及几何准入，不把另一个合法任务标为不可行，不使用actor/critic、logprob或训练器。

### 2.1 已有能力与必须改的窄口

`T/assignment_cr12_execution_adapter.py:171–205`支持`single_m1n2`、`dual_m2n4`、`shared_m2n1`、`mobile_m1n1`。`single_m1n2`的差异是尺寸验证；没有静态底座、冷启动或站位限制。额外shared clear/peer条件仅属于`shared_m2n1`（约469/489），不能迁移成此N2移动方案前置。无需新`mobile_m1n2` adapter别名。

当前`E/_cr12_lifecycle_reconnection_bridge.py`的domain尺寸、单个goal/binding/custody/receipt与任务0proposal是N1实现；`_finish_block`在非terminal后无条件`begin_without_new_claim`。普通未完成块可继续这样做，**完成且非terminal的块必须改为finish后停在OPEN，由任务dispatcher选择task1**。不能把完成后分配给task1写成旧binding的continuation，也不能重建domain/Store绕过旧任务。

原facade/coordinator窄begin/finish、结果factory、entry/finalization一次性latch、同ContextVar、异常poison和terminal helper已可直接复用，当前没有证据要求再改authority、Store、P2状态集或同步默认接口。

### 2.2 正式CPU中的两次完成

`R/canonical_n2_04.json`通过正式E1/M1/N2 domain、resolver、claim、admission、adapter report、producer、唯一authority、真实receipt和terminal helper。4个D12共48个**SYNTHETIC执行区间**；没有重跑历史138块或物理轨迹。

| 正式投影时点 | episode/transition/Store | task state | completion_count | terminal/history |
|---|---|---|---:|---|
| C0后 | 0 / 1 / 4 | [4,0]，owner均−1 | 1 | 原terminated=false；robot NEEDS_ASSIGNMENT；terminal history/ACK为0，authority delivery ack/receipt0已完成 |
| C1后、rebuild前 | 0 / 3 / 7 | [4,4]，owner均−1 | 2 | 原terminated=true；robot WAITING_FOR_TASK |
| 唯一最终逻辑rebuild后 | 1 / 3 / 8 | 新episode [0,0] | 新episode为0 | 旧episode历史保留[4,4]、coverage[T,T]、count2；copy/ACK各1 |

最后history的completed_delta=[F,T]、released_delta=[F,F]；后者不是Camera/adapter退役次数。两份receipt分别来自两个实际outcome，task0/1、goal/capture/binding均区分，同run/attempt保持；本次CPU实际claim tokens为0/1，但主方案不将数值必须不同作为新合同。身份按domain/episode/env/robot/task/claim/binding组合判断。

CPU正例两项feasible=true是显式SYNTHETIC输入，没有为了选择顺序把另一任务伪装成不可行，也不代表已计算几何/IK可行性。距离cost首次约[.0547723,.203686]m，选择task1时约[.0159929,.222374]m，按原来源由当时SYNTHETIC copied actual与固定WORLD目标计算。选择顺序是测试proposal，不表示最优分配；COMPLETED task0的重选由原生命周期资格拒绝。

### 2.3 claim前的真实资源前置与失败保真

必须在下一proposal/claim之前检查：实际receipt0及outcome关联、Camera请求0有效退役、adapter binding0有效退役/无pending delivery、data0仍保留、设备当前健康/OFF/可用额度、完整当前source/无joint或carrier pending及下一段输入预算。它们保护的是下一请求资源和运动准入，不是新增任务完成标准。

CPU刻意绕过候选门时，真实facade先提交claim1，随后adapter因旧delivery未退役拒绝新bind并poison（actual_claims=2）。所以不能宣称原authority自动知道Camera退役，也不能把“bind里再检查”当作claim前检查。当前联测在OPEN先检查；bind内重新取得当时readiness并核对receipt/revision，未跨proposal/claim保留同一份preclaim revision。未来正式接口应携带这份revision到bind，并拒绝中途失效；这项跨claim一致性尚未由当前联测证明。检查后仍可能发生新设备错误；若claim已生效而绑定检查失败，保留claim1、C0和数据，阻止任务写入并沿原异常处置，不rollback、不造R、不换domain重试。

迟到事件反例已验证在claim1前阻止继续，claims仍1、C0/receipt0/custody0保持；task1失败不会撤销task0完成。C1后保存失败已在CPU注入并保留两次C；关闭失败也不得回滚C是设计合同，本套未注入关闭FAIL。

当前bridge的`domain_identity=id(self.domain.identity)`还有诊断粒度问题：该property每次生成DomainSpec投影，不能作为稳定opaque身份。未来日志应取`current_read_port.domain_identity`；CPU01的错误身份断言保留。历史错误window_identity和旧0计数字段仍采用前轮已定位的resolver/Ak、真实业务块及02/03正确来源，不改历史文件。

## 3. 两个预先固定的任务输入

完整精度、字节编码、URDF hash、关节轴/限位与T_ES在`R/two_task_fixture.json`；文件SHA256为`338249b5931760cad4da43ab7630512bc2fc0ba45afd8e64ab41fb4282d0ff67`。该fixture的描述性goal/capture标签不是adapter产生的业务身份。

站位为WORLD坐标下**AGV link origin**，位置m、yaw rad；不是carrier origin。未来carrier终点通过当次实际挂接M0换算。task0保留`[0.3,0,0.053,0.2617993877991494]`，名义q_deg=`[0,.5,-.5,0,.5,0]`。task1取`[0.45,0.10,0.053,0.5235987755982988]`，名义q_deg=`[0,.75,-.5,0,.5,0]`，即q_rad=`[0,.013089969389957472,-.008726646259971648,0,.008726646259971648,0]`。

两者Scanner WORLD变换T_WS采用列向量，位置m；由当前derived URDF的原`KinematicModel.forward`与`scanner_from_ee/T_ES`在执行前计算，未来不从到达actual反造goal。名义q用于构造fixture及可达性检查，不要求actual等于该关节解。

```text
T_WS(task0) =
[-0.8659993967536185, -0.4999739929691800, 0.008429186011907732,  0.44768803977424476]
[ 0.5000069685629059, -0.8660184352215328, 0.0022585935847423922,-0.11571853607226805]
[ 0.006170592427165337,0.006170592427165338,0.9999619230641713,   2.8879663780656633 ]
[ 0, 0, 0, 1]

T_WS(task1) =
[-0.9658733628568910, -0.25876658167034355,0.01133592229004857, 0.6279828045894649  ]
[ 0.2588493348792111, -0.9658955365123780, 0.006544797785672221,0.029553339383964327]
[ 0.009255741791487054,0.009255741791487056,0.9999143275740070, 2.8879192108370450  ]
[ 0, 0, 0, 1]
```

goal0 SHA=`086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b`保持；goal1 SHA=`600488100a2c9f58254dfb17abf5acd1a14a1a6b6968a914af8c4d727feb0591`。编码均为little-endian float64 row-major 4×4。两个站位差0.18027756377319948m/0.2617993877991494rad；Scanner目标差0.23153859773932742m/0.26183553841282625rad。

FK输入来自`T/assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf`，SHA=`7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9`。原hard limits、0.02rad命令限位余量、原initial-anchor ±5° trust、source/Jacobian和几何函数均保留；没有大关节网格搜索、任意“大动作”门或新增视点算法。

## 4. 从扫描末态进入运输和下一次定位

### 4.1 历史实际输入与时刻区分

`R/history_terminal_cache.json`仅从本次前轮小result和末块endpoint提取，**raw打开/解析0**。actual为mounted_native_sample seq118162、c1658/t13.816667387261987；末command633于c1657提交并取得exact native targets读回。native target数值明确属于c1657读回，c1658反馈/无后续写及此前source审查支持其保持适用；本轮没有冒称又独立读了一份c1658 target packet。未来必须在任务切换的当次fresh source中重新核对native targets与previous，不使用这些历史值初始化运行。

历史carrier xyz/xyzw为`[.3000003397464752,-5.180376305702339e-8,.05299999937415123,0,0,.13052618503570557,.9914448857307434]`。AGV origin xyz为`[.2999999523162842,-3.6298297345638275e-7,.052999913692474365]`；Scanner xyz为`[.44767653942108154,-.11572219431400299,2.8879759311676025]`。link6/Scanner完整姿态、carrier/AGV挂接、COM/J和七link twist均留在小缓存。AGV link-origin twist约`[9.40823e-5,2.93680e-5,-7.96935e-5,8.69399e-5,-1.78248e-4,-1.25034e-4]`，不是零；root COM twist另存，不能混当link-origin速度。

```text
actual q (rad) = [-.0000631432776572, .0036022246349603, .0035490498412400,
                  .0002053486532532, .0015676830662414,-.0001385049399687]
actual dq (rad/s) = [-.0002680113248061, .0003839617711492,-.0000148338731378,
                     .0004878499312326,-.0001070580910891, .0003182276559528]
previous = native position target (rad) =
[-.0001405559451086, .0025758193805814, .0012625399976969,
  .0003526175278239,-.0006770408363082,-.0000117997396956]
native velocity target (rad/s) =
[-.0000240508234128,-.0000421609729528, .0001378543674946,
  .0000448920764029,-.0000801379792392,-.0000239139626501]
```

原controller generation633，joint/carrier pending均空。initial_q、previous、trust、limits及原controller对象身份分别留存，不能以同goal或同task代替。initial_q约`[-3.45225e-5,-1.44974e-5,3.06146e-5,-5.36036e-5,2.00325e-4,1.64314e-4]`；并非把初始actual当零向量。

### 4.2 主运输方式与三个接点

**唯一推荐TRANSPORT_JOINT_HOLD**：C0末完整actual锁定q_hold；同一积分器每区间调用原`propose(current_q,current_dq,q_hold)`，经原目标事务和下一actual反馈。q_hold为关节参考，随底座运输，不是继续保持task0的WORLD Scanner pose。不自动折臂、归零、改PD或把actual dq清零。

原积分器（`E/_cr12_pose_control.py:486–565`）使用
`q_cmd=float32(previous + 2*DT*(q_ref−q_actual))`，`dq_cmd=(q_cmd−previous)/DT`，而不是直接令q_cmd=q_ref。保留原0.00125rad每步命令限制、0.035rad误差/更新上限、命令速度0.15rad/s、actual速度0.25rad/s和原trust。

| 接点 | CPU输入/方法 | 实际计算与边界 |
|---|---|---|
| A：扫描末态→首运输joint | HISTORICAL_ACTUAL；q_ref=q_hold=末actual；保留previous/initial_q/trust/generation | q_cmd−previous/native逐轴0；max\|q_cmd−actual\|=0.002286509843543172rad。dq_cmd全0，max目标变化0.00013785436749458313rad/s；actual dq保持上述非零向量。命令trust剩余0.08467614580446724rad。 |
| B：当前carrier→第二段首target | fresh C0/A0、M0=C0⁻¹A0；原quintic和float32 packet数学 | 第一packet逐值复制当前carrier，位置/转角差均0。终点由固定AGV站位与M0换算，不瞬移；N900＋index0及末端两次重复，共903提交/消费。 |
| C：第二站位→task1首arm | NOMINAL固定q刚性运输点态、历史非零dq输入；新FrozenPoseSegment从名义到达Scanner开始，目标为固定T_WS1 | 按原n=1使用reference(DT)，max\|q_cmd−previous/native\|=9.094947017729282e−13rad、max\|dq_cmd\|=1.0913936421275139e−10rad/s。单个t=2s点态preview的非零DLS更新0.001883831240160951rad、命令步长0.00003139721229672432rad也通过原门。 |

上述数值副本用真实CommandIntegrator构造，再显式复制历史previous/generation进行**只读公式计算，commit0**；不是生产转移接口。原`reconstruct_original_integrator`只接受generation0，不能借它伪称633已合法重建。未来直接保留正在使用的同session/controller，不在task1重新构造积分器。

C的固定q和非零dq是分别提供的NOMINAL点态输入，没有积分903步动力学，也不声称到达时dq将等于历史值或为零。历史native Jacobian按COM约定比较的线/角最大差分别5.068585e−7/3.072231e−7，低于原1e−4；到达后仍需当时native J/actual，不能拿analytic NOMINAL替代真实来源。

反例：直接把q_cmd设为actual会跳0.00228651rad，大于原0.00125rad；actual dq=.251被原.25门拒绝。第二站继续追踪旧WORLD目标产生最大原始DLS更新1.1148686478652572rad，被原trust拒绝。这些结果说明为何要改变运输参考，不支持放宽控制门或重锚previous/trust。

### 4.3 第二段路径、包络与准入消费者

第二段仍N=900，903个carrier目标与903个joint保持反馈同步；不重复App冷启动b∈[2,4]，也不再追加120个无提交观察区间。末三个相同目标提供原理想零差分；**不证明actual零速或PARK PASS**。最后运输joint903先完成actual反馈、pending清空，同边界再准备task1首arm命令；没有多一个joint命令或免费physics间隙。

当前session的构造（约49–72）强制cold b/c=b+1023、ActualOnlyController并新建generation0积分器，不能再次调用。`prepare/observe`又把同一个n同时用作全局command与局部reference/monitor时钟。未来须窄分离：全局command_id/generation始终前进；任务段local_step/time及reference起点只为新段建立；新PoseMonitor针对新固定goal，但原failure/poison、expected_controller和旧退休controller快照保持。历史例仅用于说明索引：633＋903=1536，task1首arm commit1537；未来不硬编码633。

原runtime已有当前已验actual/receipt/source_ref和相邻配对检查，但完整两条三元组的live缓存尚未由本CPU证明。未来切换口须显式保留最后两条相邻已验三元组，在C0后同boundary重验current native targets；第二段entry据此核对source、当前mount、q/dq、geometry/contact、挂接与剩余加速度预算，不新增physics窗口。第二站消费者仍核对固定station误差≤500µm/1mrad。没有消费者要求再做一份121点静止证书，故不重复120观察；task0原121观察保留。目标/index本地原点可以重建，原跨段actual差分参考不能清掉。

纯float32路径峰值为v=0.0450703437070024m/s、ω=0.065451475341961rad/s、a=0.018985191722805533m/s²、α=0.028309698333704378rad/s²；量化上界Aq=0.024450177721976378、Wq=0.05436447973252903。历史非零AGV twist参与原fresh残差预算后为0.04085991594406727m/s²、0.08369788414682676rad/s²，仍低于原0.1/0.3；不是要求实际速度精确为零。未来从新fresh actual重新编译、计算，不使用这些历史预算替代准入。

原车体固定包络lower=`[-.527,-.430000031,-.053]`、upper=`[.527,.43000006104,3.30]`m，moving reserve20mm保持。历史actual link姿态最小剩余空间**59.904406mm**；同q FK59.904079mm；首q_cmd FK60.082634mm；task1名义goal59.816164mm，均已扣reserve。独立carrier几何最小净offset间距337.749837mm。五个FK检查点沿原geometry/ground门通过；固定体相对几何在理想刚性SE2搬运下不变。

以上仅支持当前fixture可作为运输候选，**不证明真实动态跟踪、连续扫掠、实际接触或第二次定位收敛**。真实关节偏移仍由现有body envelope/碰撞/挂接/源门保护；不新增每轴±0.1°带或回零流程。旧加速度DEVIATION继续按已接受诊断语义记录，不用重建局部参考隐藏跨段异常。

## 5. Camera同设备第二请求与异步归属

### 5.1 当前能力和唯一候选

`E/_cr12_camera_capture.py:147–165`当前mobile_single_request只允许quota1，而global机会和completion guard又依赖mobile模式；旧integration quota2虽已有多请求begin/retire能力，不能直接声称覆盖当前mobile全套条件。`begin_capture:513+`有旧槽reset，但当前callback没有不可变的请求代际封套；延迟完成时读取当时self._request贴ID会混淆跨请求归属。

唯一候选是**同一个OwnedCameraCapture、同product/observer上的窄rearm与代际隔离**。`R/camera_rearm_candidate.py`只在repro派生候选prepare，把显式mobile quota合同由1扩为1或2，并增加以下请求接续方法。未来正式接口应由新profile显式传入`mobile_request_limit=2`，保留旧`mobile_single_request`的quota1默认；不把repro源派生改动直接当作旧布尔开关放宽。它没有修改生产支持表；保留原构造、严格freshness、OFF/global机会、guard和receipt退役方法。quota扩展及新方法是DESIGN_PROPOSAL，不是当前正式API已支持两请求的证明。

1. C0、真实receipt0之后，原Camera retire和adapter retire各一次；保存不可变data0/metadata0/receipt0关联。
2. 下一proposal前`preclaim_readiness`只读当时OFF、paused receiver、设备错误、额度、active callback/operation及上次退役；不ON、不重新initialize设备。
3. claim1产生binding1后，`bind_request`核对当前revision、exact receipt0和保留custody，发布新的READY_OFF意图；运输和定位期间不采集。
4. 到task1 POSITIONED后才`begin_capture`：从当时真实buffer/observer读取新的frame、source-time baseline，建立新的ON窗口并ON。不能复用请求0 baseline或清空全局frame历史。
5. 原strict frame/product/Stage/rational、安装/光学/图形、30个真实OFF机会/末6quiet及完成guard继续使用；C1/receipt1后退役请求1，最终一次设备release。

### 5.2 代际、晚到事件与资格

保留连续device evidence_revision、observer历史、device errors和活动计数；请求generation与三ID同时绑定。入口保存不可变IngressLease/Envelope，再按同product/Stage、ON/OFF源时间窗口及frame baseline唯一归属。事件延迟处理不能重新读取active request贴新ID；已经进入的callback会阻止rearm，开始/切换期的模糊事件不能合格。

请求0旧封套晚处理、旧窗口事件在请求1开启后首次到达、OFF gap、缺失或矛盾来源都拒绝新请求资格，保留事件/错误及data0。已由独立observer登记的同frame/same rational旧duplicate保持旧归属、排除为新数据，不额外增加sticky；未知旧completion、OFF gap等则保留故障。没有假造引擎request token。若来源无法唯一归属，不默认属于最新请求；设备sticky故障不清除。已确认C0不回滚，失效设备不能继续claim/ON/完成C1。新请求合法初始化自身FSM、局部stable/accepted状态，不能重置revision使旧proof重新匹配。

该方案保证的是**项目可见事件入口代际和同域source-window归属**；当前NEW_FRAME schema不提供精确曝光请求ID，不能声称已经证明native曝光归属或所有未来旧事件均已到达。跨rearm的真实异步时序仍需下一轮有界验证。preclaim检查到bind之间发生新错误时，revision fencing拒绝；若claim已发生，保留真实claim并停止该任务写入，不声称两次Python检查等价于原子native事务。

### 5.3 资源与状态保留表

| 对象/状态 | C0后保留 | 合法新建/初始化 | C1终端后 |
|---|---|---|---|
| App/Stage/PLAY、NumPy view、serial owner | 同一实例/代际 | 不STOP/PLAY、不sim.reset、不建第二view | 原bounded关闭 |
| domain/episode/Store与task0状态 | 同一domain/epoch，task0 COMPLETED | 下一OPEN合法claim1 | 原terminal后唯一逻辑rebuild/history ACK |
| binding/request0 | 退役，旧写许可永久关闭 | adapter产生binding1，新SingleViewRequest1 | binding1/request1退役 |
| controller/session | initial_q、previous、trust、generation、命令历史、failure与expected状态 | q_hold参考；到站新FrozenPoseSegment/任务monitor及局部时间 | 最后一笔反馈后停止写 |
| carrier轨迹 | 原段证据、末态、挂接和相邻source | 当前起点/M0与固定station1的新段；不能清历史差分 | pending为空再关闭 |
| Camera/product/observer | 同一所有者；device错误、revision、源历史、活动计数连续 | 新generation/三ID/当时ON baseline/request局部资格 | 设备有效release1 |
| data0/receipt0 | 不可变持有，与旧claim绑定 | data1/receipt1独立对象 | 两份数据均保留 |
| 文件 | `capture/task_0/rgba.png`与metadata0 | `capture/task_1/rgba.png`与metadata1，不覆盖 | 最终保存结果单独确认 |
| seal/App停止标志 | C0不seal/stop/release设备 | 新binding单独授写许可，不清全局失败 | C1交付后唯一seal/停止 |

两份像素可以相同或黑色；CPU联测也没有要求hash不同。数据fresh由身份/时钟/窗口确定，不能作为扫描质量证明。文件保存不进入authority事务；推荐每项在receipt/退役及Ak交付后保存，均在原PLAY墙钟内，不推进physics。保存失败保留已发生C与数据并结束当前验证，不为了启动下一项掩盖交付失败。

## 6. 控制、Camera与业务的统一时序

```text
一次App初始化 / c1 initialize_OFF / 合法claim0 + Ak + binding0
  -> task0原903目标 + 120观察 -> 原定位/保持/采集/OFF
  -> 全局D12最早完成尾，最后实际反馈，无pending，关闭binding0写许可
  -> 主线程当前guard -> report/finalize C0 -> receipt0
  -> Camera请求0退役 -> adapter0退役 -> finish非terminal Ak -> 下一OPEN
  -> 保存data0 -> 当前source/targets/挂接/Camera/预算准入
  -> proposal1/resolver/claim1 + Ak + binding1 -> READY_OFF绑定
  -> 同边界首joint保持事务 + 首carrier目标（失败不rollback）
  -> 第二段903区间：joint hold与carrier消费由同owner执行
  -> 末transport反馈清pending -> 同边界首arm proposal(local n1)
  -> task1定位/保持/新ON/新数据/OFF -> 全局D12尾 + 末反馈
  -> 当前guard -> C1 -> receipt1 -> 两退役
  -> 原终态逻辑rebuild/complete/history copy/ACK -> 保存data1
  -> 唯一seal / Camera设备release / bounded关闭
```

每个任务内EXECUTING使用no-new-claim continuation；两个task之间是新的合法claim。每个普通块仍正式report/finalize/无结果ack，不只有两次finalize。全局块k覆盖`(b+12(k−1),b+12k]`，b只建立一次；任务局部计时映射到global counter，不能重置k/transition/Store或业务时间。

设任一请求OFF时全局业务完成W、joint pending为p，最终端点`B=12*ceil((W+p)/12)`。每次尾部≤12区间/10s且含最后反馈，无额外FINAL1；不滚动延长。C0完成于某个完整块，task1可在该同一稳定native边界完成纯业务/绑定服务，新增physics0。若实际outer跨过未经准入边界，按原记录真实越界、封锁相关写入和异常收口，不能事后补Ak或把间隙当drain。

“没有显式sim.step”不是时钟不变的证明：切换前后均核对原owner退出、clock/source及native target证据。native只由原callback/source端读写；authority和Camera服务仍在合法主线程/原ContextVar。第一笔joint与carrier写入也不是新原子事务：部分成功保留可能已生效target/last commit/pending，停止后续依赖操作，不重发、不补零速、不生成R。

## 7. CPU结果、反例与未验证范围

| 最终证据 | 实际覆盖 | 结论/限制 |
|---|---|---|
| `canonical_n2_04.json/.txt` | 13方法、0.420s；24直接源码+固定fixture SHA稳定 | 正式domain/resolver/claim/facade split/authority/receipt/terminal；两任务dispatcher与preclaim门是repro候选。48执行区间SYNTHETIC。 |
| `camera_cpu_02.json/.txt` | 10方法PASS；真实guard/原fresh/OFF/retire方法与候选rearm，受控线程交错 | 其独立receipt seam为SYNTHETIC；canonical04联测另用真实authority receipt。native Camera调用0。 |
| canonical04的Camera联测 | 一个prepare/product/Camera/observer/initialize，两次begin/OFF/退役、一次release | 合成frame101/201、generation0/1、guard revision520/1031、sequence1/2，60个SYNTHETIC机会；不计为48真实物理区间或运行预算。 |
| `control_handoff_cpu_03.json` | 18项PASS、exit0；14直接源码+2小历史证据SHA稳定 | 历史末态重算、A/B/C纯函数及少量geometry/NOMINAL点态；native/physics/commit/raw读取0。不是第二段动力学或收敛仿真。 |
| `schedule_budget_cpu_02.json/.txt` | 3方法PASS | 全余数D12尾、同边界/新许可、global时钟/epoch/pending反例及具体预算算术；修正图形读回上限后定向重算，不是第二authority或正式资源门。 |

新增反例覆盖：C0错误终端rebuild/stop/release；未退休或错误receipt0开始task1；重选completed task0；旧binding/custody/qualified状态跨任务使用；同attempt不同请求混同；晚到旧事件/OFF gap/未知归属；active callback阻止rearm；sticky错误不清、旧revision proof无效；错误零targets/generation0、旧WORLD goal跟踪；直接命令跳到actual/超速/未确认pending；task-local时钟污染global D12；task1失败保C0、C1后保存失败保两次C。关闭失败保C是设计合同，未注入关闭FAIL。每项按正式组件或候选门的实际测试范围标记，不把SYNTHETIC保护写成真实native已触发。

保留失败→修复：canonical01为9/10，错误把每次创建的DomainSpec当opaque identity；只改repro断言，02的10/10为早期toy输入。canonical03为11/13，两项错误源于Camera候选把正式receipt的pending.outcome/acquired当顶层字段；修repro候选后04的13/13为固定fixture最终联测。Camera01为9方法，02扩为10方法并含正式receipt结构兼容；各轮不累加。

控制01因JSON还原J时误用float64而被原float32检查拒绝；仅按已存dtype恢复。02曾写数值PASS但进程因np.bool_输出序列化exit1，且C接点误按reference(0)描述；03改为原n1/reference(DT)、原planar.H和普通标量输出，是唯一最终控制结果。未放宽原门，01/02原文件均保留。

调度预算01的图形读回字段误用了历史实际2次，不能作为未来cap。按当前`_cr12_hold_camera_runtime.py:237–240/372`，每请求post-position outer上限1200、每outer最多一次图形查询；候选改为每请求≤1200、合计≤2400，02定向重算3方法PASS。01原结果保留，02为最终预算；业务/source/physics和joint计数不变。

没有执行：真实第二移动/定位、第二次真实ON/OFF与异步时序、真实同App非terminal物理切换、连续扫掠/碰撞证明、任意任务/长期多episode、多机器人冲突、失败重分配、策略性能/训练、扫描质量或实体安全认证。

## 8. 最小正式改动与一次App验证建议

### 8.1 实施清单（本轮未修改）

| 直接位置 | 必要变化及保持项 |
|---|---|
| `E/_cr12_lifecycle_reconnection_bridge.py` | 参数化两固定任务/domain N2；复用single_m1n2；完成非terminal后留OPEN、精确preclaim交付门、新claim dispatcher；请求级记录与全局计数分开；稳定domain identity日志。原authority/result factory/terminal规则不改。 |
| `E/_cr12_lifecycle_reconnection_runtime.py`、`_cr12_hold_camera_runtime.py` | binding级写许可、request切换、每任务保存；C0不触发最终stop/seal/release；同边界fresh source/targets与resource检查；每请求graphical/post-position outer计数单列且全局累计不断；最后C1才关闭。不得清全局failure。 |
| `E/_cr12_arm_positioning_session.py`、`_cr12_arm_positioning_runtime.py`及直接contract/adapter | 保留同session/controller；窄joint_hold和retarget；显式保留最后两条相邻已验actual/receipt/ref用于切换；分离global command/generation与segment local reference/monitor/phase计数；原双setter/读回/commit/反馈数学与门不变。 |
| `E/_cr12_task_station_planar_contract.py`、`_cr12_task_station_planar_runtime.py`及必要handoff | 显式任务站位、fresh起点/M0、段local原点；只一次cold b；第二段903，无新增120窗口；source/pair/mount/残差和station消费者检查保留。 |
| `E/_cr12_camera_capture.py` | 新profile显式`mobile_request_limit=2`、旧single默认quota1；窄rearm/bind readiness、入口代际及source-window fencing、连续revision和不可变退休数据；原OFF/fresh/guard/锁方向/receipt语义不变。 |
| 新显式N2 profile及薄注册/预算 | `cr12_task_station_lifecycle_m1n2_v1`，本文固定输入和预算；旧N1默认、旧profile保持。不是本轮创建入口。 |
| 原active-phase/source/acceleration/geometry注册与独立reviewer、直接Q | 新TRANSPORT_JOINT_HOLD及跨任务reference域；运输targets须匹配last commit而非零target/gen0；两次完成的时钟/身份/尾部与一次最终关闭复核。 |

不需修改adapter支持表、canonical authority/Store/P2、奖励/观测/collector算法、PD/solver/sleep/DLS数学或安装依赖。若实施中发现真实额外需求，应说明具体消费者，不凭旧规则或“更保守”增加前置。

最关键的新接口是**同一ArmPositioningSession的请求完成→joint_hold→下一FrozenPoseSegment接续口**：现构造只支持cold generation0，不能直接复用。本文明确了保留状态、A/B/C命令、global/local映射和903段消费者；Camera rearm和N2交付已在同一方案给出具体候选。没有留成开放式“继续研究多任务”清单。运输参考切换、session新段语义、Camera资源复用和下述预算均为重要待审变化。

### 8.2 一套具体预算推导，仅建议

每请求原定位≤960、capture≤600tick/60s、OFF≤240tick/30s，普通request≤1800；尾部含末反馈≤12tick/10s。task0前缀1023；task1前缀903且每个区间还要joint hold。每次C均在全局完整D12边界。

```text
task0最大业务端点 B0 = 12*ceil((1023+1800+1)/12) = 2832
task1全局最大端点 B1 = 12*ceil((2832+903+1800+1)/12) = 5544
第二段新增区间 = 2712；全局D12块 = 5544/12 = 462
source/view update上限 = 初始化4 + 5544 = 5548
physics started/completed上限 = 5548 + 唯一最终drain4 = 5552
joint命令/反馈上限 = (2832−1023) + 2712 = 4521
每类target getter = source5548 + postwrite4521 = 10069
```

这是两个具体段的推导，不是将旧2840乘2；第二段取消重复120观察，但增加903个运输joint事务；尾部已包含最后反馈，任务间逻辑交付和Camera READY_OFF绑定新增physics0。

| 范畴 | 建议上限与计数域 |
|---|---|
| carrier | 每段提交/返回/消费≤903，总≤1806；所有next-boundary消费单独证明 |
| joint | position setter、velocity setter、commit、actual反馈各≤4521；task0≤1809，task1含运输≤2712 |
| getter | target getter每类≤10069、两类≤20138；原周期source getter每类≤5548；articulation/carrier static get_coms各1另记 |
| 业务 | claim/binding/C/完成receipt/Camera请求退役/adapter退役各2；普通finalize≤462、中间无结果ack按实际块数；terminal history/ACK及逻辑rebuild各1 |
| Camera设备 | Camera/product/prepare/initialize各1；RGB/ReferenceTime绑定各1；ON/OFF/接受RGBA各2；有效设备release1；每任务post-position outer≤1200，图形读回每outer≤1、每任务≤1200、合计≤2400，按实际发生计数；历史实际2次仅参考 |
| 文件 | task_0、task_1各PNG和metadata1；不要求像素hash不同，保存失败不回滚C |
| 保留诊断 | 原稀疏sleep查询最多3，沿原已接受点位，不增轮询或新sleep专项；旧PARK/DEVIATION独立 |
| App额度 | 普通1次；最多另1次有依据工程恢复；总≤2，每owned tree≤2400s、累计≤4800s。当前额度0，须下一轮明确授权 |
| 启动/关闭 | constructor≤180s；stopped Stage≤120s/120 outer；初次Camera初始化≤30s/120机会；closing≤60s，包含在tree上限 |
| PLAY/局部行政 | PLAY≤2000s/6400 outer，包含逻辑、rearm、保存；task0执行≤850s、task1≤1100s；相应局部与全局上限先到即止，不能借余量绕过阶段失败 |

outer依据：1023＋903＋2×960定位＋2×1200后定位outer＋120初始化机会＋4最终drain=6370，建议总cap6400；这不允许额外未计physics，source/physics仍受更早各自上限。tree分解180＋120＋2000＋60=2360，在2400内留原包装/行政余量，无免费关闭窗口。

墙钟是工程建议，非物理保证：旧真实tree472.765s/PLAY429.422s仅作参考；task1新增903笔joint保持及两类源服务，不能假定与task0等时。task0沿原850s上限，task1建议1100s，PLAY同时容纳一次初始化及服务；真实失败/超时不通过放宽门或原配置筛选成功。原预算与恢复槽不继承。

### 8.3 下一轮一次App验证的判别点

同一App/Stage/PLAY、同一domain episode、同一NumPy view，先完成task0全部原执行；逐事件证明C0非terminal、task0完成保留、receipt0与两退役、下一OPEN/claim1；再从当时fresh actual/targets执行第二运输和定位、新Camera baseline/新帧/OFF、C1/receipt1/退役、唯一terminal和关闭。不能在中间STOP/PLAY、sim.reset、重建资源或借第二App接后半段。

reviewer必须关联最后command0→C0/receipt0/退役→OPEN/claim1→首joint/carrier1→下一actual，贯穿原source序号、domain/epoch/window/Ak、binding、global/local时钟、controller generation、Camera source-window与receipt。分层检查两次C、两份数据和保存、最终ACK及资源；旧PARK和physical STOP_UNCONFIRMED仍独立，不强制变成safe-release证书。

已取得可信物理/业务失败或超时不原配置重跑筛选；普通启动/接口/记录问题才考虑一次有依据恢复。raw足够时离线修复输出新结果，不为了摘要绿色重采；App退出不等于同App取消/重认领协议。

## 9. 本轮命令、保护与交付

所有命令cwd为仓库根、固定解释器。以下已执行的是CPU脚本，不是未来runtime启动命令；编号证据采用exclusive保留，不能覆盖。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_two_task_continuation_plan/repro/protect_inputs.py --before

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_two_task_continuation_plan/repro/camera_rearm_candidate.py camera_cpu_02.json

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_two_task_continuation_plan/repro/canonical_n2.py 04

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_two_task_continuation_plan/repro/control_handoff_cpu.py --run 3

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_two_task_continuation_plan/repro/schedule_budget_cpu.py 01

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_two_task_continuation_plan/repro/schedule_budget_cpu.py 02

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_two_task_continuation_plan/repro/protect_inputs.py
```

本轮只新增repro候选/CPU证据和本主报告，局部更新TASK_PROGRESS/REPORT_INDEX。最终直接保护集186项比较PASS、errors=[]，包含所读生产/正式Q、30直接资产、15 installed输入、真实配置与相关历史小证据；历史大raw/PNG仅stat保护且未变。HEAD保持`b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index SHA256保持`b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`；本轮无attempt。未生成全仓/全安装库存或源码镜像，未恢复checkpoint、修改忽略规则或清理旧文件。导航采用局部前缀/主题替换并保存字节保留及新链接检查结果；旧交接正文保持，不借机整理历史。

本轮完成SOURCE＋CPU方案后停止。没有第二任务真实执行、实体设备或学习授权；建议预算也不构成App额度。历史单任务C/receipt/terminal和当次RESOURCE_CLOSEOUT PASS保持，旧supervisor/reviewer、PARK未建立、DEVIATION、STOP_UNCONFIRMED及更早资源FAIL均不回写。

| 结论/检查 | 本轮辅助证据 | 用途及限制 |
|---|---|---|
| 两固定任务完整输入 | `R/two_task_fixture.json` | 原task0、固定task1 WORLD矩阵/来源/精度；不是运行中目标生成 |
| N2正式业务与候选联测 | `R/canonical_n2_04.json/.txt`、`canonical_n2_facts.json`、`canonical_n2_source_notes.txt` | 原authority实际CPU结果；source与candidate、SYNTHETIC分开 |
| Camera复用/并发候选 | `R/camera_rearm_candidate.py`、`camera_cpu_02.json/.txt`、`camera_cpu_notes.md` | 一设备两请求、事件代际与原guard；native再采集未验证 |
| 末态和三接点计算 | `R/history_terminal_cache.json`、`control_handoff_cpu_03.json`、`control_handoff_notes.txt` | 历史actual/c1657 targets与NOMINAL到站分别标记；原raw未打开 |
| 调度与预算 | `R/schedule_budget_cpu_02.json/.txt` | 全局D12/权限及一套具体预算候选；01保留，不授运行权 |
| 原失败 | canonical01/03、控制01/02、相应txt/json | 原错误和后续修复保留，不累加各轮结果 |
| 保护与导航 | `R/input_protection.json`、`final_protection.json`、`navigation_update.json` | 直接输入/HEAD/index/历史stat及局部链接；非全仓审计 |

`logs/`证据受原忽略规则影响，当前本机可取，不暗示新checkout自动包含。本轮未外发材料，也未自行签发REVIEW PASS。
