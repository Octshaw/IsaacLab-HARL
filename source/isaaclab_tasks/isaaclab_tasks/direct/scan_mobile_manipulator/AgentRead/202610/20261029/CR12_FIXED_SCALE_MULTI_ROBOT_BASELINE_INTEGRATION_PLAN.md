# CR12 固定规模多机器人 baseline 接入：源码设计与 CPU 验证

日期：2026-10-29（Asia/Shanghai）。本任务从 2026-10-28 的 repro 目录延续，产物仍留在原目录。范围：SOURCE＋CPU；新增设计与 CPU 结果待审。**NEW_COMBINATION_RUNTIME_UNVERIFIED**。

## 1. 唯一推荐与十个直接答案

推荐 `cr12_task_station_lifecycle_m2n4_baseline_v1` 的候选设计：一个 App/Stage/PLAY/episode、一个正式 `dual_m2n4` domain/Store/P2/authority、一个串行 physics owner，两个 mounted NumPy CR12 执行上下文及两套持续 Camera。采用现有 `NearestAssignmentSolver`，先共同取得当前合法 OPEN 和 copied actual，再一次 proposal/resolver/claim；共同 D12 末只 finalize 一次。本轮不创建这个生产 profile。

| 问题 | 本轮确定的答案 |
|---|---|
| 1. 移动后端接 M2 缺什么？ | 最重要的接口是 **M1 `LifecycleReconnectionBridge` 到同一 Ak 下两个独立执行槽的 plural bridge**：共同 source、report、完成集合、逐 receipt 退役和唯一团队 terminal。还需 namespace scene、一次 scene sync/两 child views、任意合法站位路线、NumPy idle 维护和双 Camera 主循环接线。原 authority 本身无需重建。 |
| 2. 哪个 adapter/baseline？ | 原 `dual_m2n4`＋原 nearest。profile 仅限制 E1/M2/N4 尺寸；nearest 按 robot index 逐行、在同一 proposal 批中排除已选 task，同值取低 task index。它不是独立逐行争抢，也不是全局最优匹配。 |
| 3. 完整数值配置？ | robot0 AGV WORLD `[0,0,.053,0]`；robot1 `[0,2,.053,0]`。沿原两任务几何作 Y＋2m 平移；四个冻结 Scanner WORLD SE(3) 与四个合法 pair、站位及矩阵见第3节和 fixture JSON。 |
| 4. 分区还是共享竞争？ | **分区接入验证**：r0→{t0,t1}，r1→{t2,t3}，每行两个候选，顺序仍由当前 cost 决定。共同任务池/authority是真实软件路径；物理场景没有共同可行候选。另用 SYNTHETIC 业务 fixture 验证原 resolver 的冲突仲裁，不称实测竞争。 |
| 5. 一次推进怎样服务两套状态？ | 一个 common SimulationView、两个 exact articulation/carrier child views；同 boundary 一次 scene sync，读取两台 actual，先计算全部候选及共同几何，再按 r0→r1 串行写，只有唯一 owner 使 global physics＋1。各 controller/previous/trust/generation/route/pending/source 独立。 |
| 6. 单完成、peer继续？ | 每个 Ak 恰好12个共同区间。r0 C/receipt/retire 后下个 OPEN 可重新分配；r1保留原 binding/request/controller 和自己的 local时钟。没有同步结束、固定错峰或同伴空闲门。 |
| 7. 多C、receipt、terminal？ | 同块完成集合一次进入原 report/producer/authority；逐 binding delivery 可共享同一 authority receipt ID。只有四个任务达到原团队终止条件，才一次 pre-reset history/copy、logical rebuild、ACK。 |
| 8. idle怎样保持？ | 必须新增明确的 **device maintenance scope**。首次 claim 前保持初始化 authored drive参考并持续读 actual/contact；首次 arm 接管后保留同一 controller 和最后已接受 joint参考，在 idle 继续反馈保持、检查 carrier/health/OFF。旧 binding 不得借用，维护权限无 task/claim/Camera ON/C资格。 |
| 9. 两Camera怎样隔离？ | 各 robot 一个具名 Camera/product/owner，独立 ingress/request/custody/retire；同frame不同产品合法，交叉buffer非法。一个global机会广播两monitor，各自最多计一次；保留原30/6、revision/sticky与晚到判定。多C稳定锁序0→1。 |
| 10. CPU、实施、预算？ | 最终定向套测见第7节；正式业务链＋真实纯几何/Camera FSM，native/图像/物理边界均SYNTHETIC。最小修改清单见第8节。建议未来正常1 App、最多1次有依据工程恢复；每App business≤5676、total physics≤5684、PLAY≤4000s、owned tree≤4500s；本轮不授额度。 |

本轮真实 App/physics/native/control/render/Camera 调用、真实 App 内 claim/C/receipt/退役、生产/正式Q/profile修改、策略推理/训练/checkpoint、Git写操作均为0。CPU Camera 构造及 FSM 是纯软件执行，设备方法由明确边界替身提供；不代表 installed Camera 被初始化。本轮无 attempt，无薄运行入口，无旧 raw hydrate/解码/重放。

证据词义：**SOURCE_CONFIRMED** 是当前直接源码事实；**HISTORICAL_RUNTIME** 是前轮已存在实际结果；**CPU_CANONICAL** 是本轮正式软件接口实际执行；**SYNTHETIC/NOMINAL** 是 CPU 设备输入与有限几何样点；**DESIGN_PROPOSAL** 是下一轮最小接线与预算；新的双移动 NumPy 组合始终为 **NEW_COMBINATION_RUNTIME_UNVERIFIED**。本文不自行签发 REVIEW PASS。

## 2. 直接依据与当前接口差距

用户已限定接受的 [单App双任务工程恢复结果](../20261028/CR12_TWO_TASK_ENGINEERING_RECOVERY_AND_RUNTIME_REPORT.md)：同App/episode完成 C0/c1658→claim1→第二运输903区间→C1/c3194/ACK，266个D12/3192业务区间、2169笔关节提交/反馈、两份RGBA；本轮只读 compact evidence。原 supervisor/reviewer失败与exit1、旧26退出码UNKNOWN、旧poison失败/账本缺口保留。40个held身份实际exit0与force/残留0属于该次已接受范围；PARK未建立、DEVIATION、STOP_UNCONFIRMED和未观察app.close返回也保持。

[旧固定双机报告](../20261008/CR12_DUAL_GUI_STARTUP_DIAGNOSIS_AND_RETEST_REPORT.md)有同domain/双Camera/共同循环/四C/唯一ACK的历史运行证据：118 transitions、1416受控physics，初始化另2；其旧固定底盘/Lab控制器、72tick错峰和窗口条件不等于当前移动NumPy组合。只复用直接可核对的接口与思想，不迁移错峰、不重跑旧case。[两任务设计](../20261028/CR12_TWO_TASK_SAME_APP_CONTINUATION_PLAN.md)的 M1 连续控制参考、原相机合同和完成尾部是本轮最短前置。

| 直接接口 | 当前事实 | 最小设计接线 |
|---|---|---|
| `_cr12_mounted_transfer_scene.py:26,76,133` | 固定 `/World/CR12`、Carrier/Mount；author 要求 fresh empty Stage，一次创建全场 | 拆分一次 world/ground/physics author 与两次显式 namespace 实例 author，保留原资产及参数；不能两次调用整个 author |
| `_cr12_runtime_support.py:428,479,510` | 旧双机固定布局能独立检查 path/name/object；旧 preinit 仅 legacy/shared_m2n1 固定世界根 | 复用实例与 cross AABB 保护思想；旧 fixed-root/两米历史不能代替当前移动 NumPy 接线 |
| `_cr12_mounted_numpy_adapter.py:137,190,494` | 可接 caller-owned SimulationView；每 adapter 创建 exact child articulation view；count1、7/6/10、floating 保持 | 一个 common SimulationView，两个独立 adapter 与 exact carrier child views；不批量化原 M1 数组 |
| `_cr12_mobile_native.py:116,150,228` | `NativeBaseProvider` 正式构造核对 exact roots、body/joint names/paths；每 capture 通过 synchronize callback 调用 scene 更新 | 统一 owner 先一次 `update_articulations_kinematic`，发本 boundary 同步 receipt；每台 capture 检查 receipt，仅各自 getters，不能两个 M1 capture 静默更新两次 |
| `_cr12_pose_control.py:342,360` | floating mapping 是 `[1,7,6,12]`；row=`link_6 body index`，arm columns=`6+joint_ids` | 两个 exact 子view 都合法使用 instance row0；robot1 使用 robot0 子view 的 row0 必须拒绝。实例行与 joint列明确分离 |
| `_cr12_mounted_numpy_adapter.py:579` | 七 CR12 body filters 只含本机非邻接体、ground及本carrier；carrier filter只本机+ground | 为每个机器人与carrier加入另一台全部7 bodies+carrier；保留本机邻接例外但跨机无例外；验证实际sensor/filter路径、数量、clock，禁止碰撞过滤获得通过 |
| `_cr12_mounted_transfer_scene.py:368,416` | geometry profile/phase 支持表仍为 M1；本机两点预测不覆盖 peer candidate | 新 profile 未来显式接入；统一计算双方 proposed q 与 carrier 后，在任何写入前检查共同actual/midpoint/endpoint构型 |
| `_cr12_task_station_planar_contract.py:470` | hardcoded initial→task0、task0→task1，正 `π/12`，XYZ<1，900+3 targets | 当前实际base→任一合法固定stance；task/request-local route时间；对两种次序及负yaw合法检查；按下面唯一duration规则保持原速度界 |
| `_cr12_arm_positioning_session.py:52,145,158,192` | 初次转交 `b+1023`；仅task0 complete→task1，controller/feedback关系含一个连续command-origin | 参数化robot/request，区分init/global clock与本机claim/route/command origin；继承本机controller/previous/trust，不能任务间reset或复建 |

唯一推荐 exact 子view方案的实例表：

| 对象 | robot0 | robot1 |
|---|---|---|
| root namespace | `/World/CR12_0` | `/World/CR12_1` |
| articulation prim | `/World/CR12_0/agv` | `/World/CR12_1/agv` |
| carrier / mount | `/World/CR12_0Carrier` / `/World/CR12_0CarrierMount` | `/World/CR12_1Carrier` / `/World/CR12_1CarrierMount` |
| body paths | root+`/agv`,`/link_1`…`/link_6` | 本机同名独立路径 |
| joint paths | root+`/joints/joint_1`…`joint_6` | 本机同名独立路径 |
| exact child instance row | 0 | 0（仅本机 childview） |
| body IDs / joint IDs | named `[0…6]` / `[0…5]` | 独立 named resolve后同数值 |
| Jacobian | `[1,7,6,12]`，row6，columns6…11 | 本机独立同shape |
| Camera prim | root+`/link_6/SingleViewCamera` | 本机独立同suffix |
| product name | `CR12_R0_Capture` | `CR12_R1_Capture` |

产品完整路径必须绑定初始化create实际返回并复核Camera关系，不把CPU合成路径当installed实际路径。共同SimulationView/Stage/physics owner不共享controller、phase、pending、route、q/dq命令数组、request、custody或receipt。`NativeBaseProvider` 当前 root/link/COM 检查保留：body-local COM到WORLD的旋转、`v_link=v_COM−ω×(R*c)`，Jacobian actor/COM参考点只能各实例经原检查确定，不能给robot1直接抄robot0的actual packet。carrier是articulation外独立kinematic body，local COM `(0,0,0)`、mass1kg，mount excluded fixedjoint的两local frame为identity；carrier/AGV即使名义重合也必须来自各自实际getter。场景合计16 rigid bodies、12 revolute joints+2 excluded mount fixedjoints、22 modeled colliders+1共同ground collider，不另建物理世界。

补充移动业务层差距：`LifecycleReconnectionBridge` 当前仍构造 M1、持有单 binding/custody/request/source；`_cr12_two_task_continuation_runtime.py` 的 N2 是同一机器人两请求，并非 M2。旧 `_cr12_lifecycle_host.py` 有读全部→prepare全部→cross检查→逐台写→一次step→观察全部的范式，也有legacy idle，但与当前NumPy/main-thread split接口尚未组合。不能运行两次M1 loop再汇总；不能通过两个domain绕过plural接线。

## 3. 冻结 fixture、对象映射与有限几何证据

本方案固定 E1/M2/N4，选择分区接入验证：robot0 的候选为 task0/task1，robot1 的候选为 task2/task3。分区是本轮明确选择的工程范围，不能称为跨区任务天然不可达。每个机器人仍有两个候选，任务顺序由当前 copied actual Scanner 与两个固定 Scanner WORLD goal 的欧氏距离及正式 nearest/resolver 决定，不预设任务列表或改变目标。这个 cost 单位为 m，不是导航路径成本；未来站位几何可行性也不能由欧氏代价代替。

两个实例采用同一派生资产、配置和六轴模型。robot0 初始 AGV WORLD `(0,0,0.053, yaw=0)`；robot1 为 `(0,2,0.053, yaw=0)`。第二实例和其两目标均由 `T_Y(2m)` 对当前单机 N2 fixture 作刚体变换，全部四个目标在 episode 开始前冻结。

| robot | task | AGV link-origin WORLD 站位 `(x,y,z,yaw)` | 固定 Scanner WORLD 位置 `(x,y,z)` m |
|---|---|---|---|
| 0 | 0 | `(0.3,0,0.053,π/12)` | `(0.447688039774245,-0.115718536072268,2.887966378065663)` |
| 0 | 1 | `(0.45,0.10,0.053,π/6)` | `(0.627982804589465,0.029553339383964,2.887919210837045)` |
| 1 | 2 | `(0.3,2,0.053,π/12)` | `(0.447688039774245,1.884281463927732,2.887966378065663)` |
| 1 | 3 | `(0.45,2.10,0.053,π/6)` | `(0.627982804589465,2.029553339383964,2.887919210837045)` |

task0/task2 的 Scanner WORLD 旋转矩阵为
`[[-.8659993967536185,-.49997399296918,.008429186011907732],[.5000069685629059,-.8660184352215328,.0022585935847423922],[.006170592427165337,.006170592427165338,.9999619230641713]]`。
task1/task3 的旋转为
`[[-.965873362856891,-.25876658167034355,.01133592229004857],[.2588493348792111,-.965895536512378,.006544797785672221],[.009255741791487054,.009255741791487056,.999914327574007]]`。
采用 column-vector `T_WS`，矩阵最后一行为 `[0,0,0,1]`。完整 float64 bytes/SHA、全部 pair 与初始矩阵保存在 [fixture_geometry.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/fixture_geometry.json)。task0/1 SHA 与原正式 `_cr12_two_task_fixture.py` 完全相同；task2/3 分别为 `9baa3b7e353785aec1bd8cbffa9cd666d46c17e051c836ed34fd1a11314ccce3`、`b355b5186ae78b2c20b1b72c55703f3ef88e08f3377a20f2b839a043e8641cca`。

原名义 q 分别为 degree `[0,.5,-.5,0,.5,0]` 和 `[0,.75,-.5,0,.5,0]`，仅解释固定 goal 的 FK 来源，不作为运行关节命令。以当前派生 URDF 正式 `KinematicModel.forward` 重算四目标，位置最大差 `4.44e-16 m`、旋转差0。每 task 的目标与赢家无关；此主物理 fixture 没有共同可行候选，CPU 共享候选冲突例应单独标记 SYNTHETIC。

当前source的10份碰撞mesh body-local AABB，经正式FK生成各body WORLD变换；原 `_check_geometry` 检查本机self/ground，原 `check_native_geometry` 检查本carrier，原 `check_cross_geometry` 覆盖100个跨CR12 pair；候选窄补充再检查双方carrier对peer各10shape与carrier，共21个pair。contact offset仍每侧2mm。两种任务顺序各机器人32个名义状态（每运输5个quintic进度点、每arm段3个q插值点），64本机样点及全部1,024个独立peer进度组合全部通过；最小原shape axis gap `0.708139555 m`，跨carrier `1.134030532 m`，arm-ground最小Z `1.239999229 m`。这是一次明确布局的有限采样，未做布局搜索、不证明连续扫掠、动力学或native接触安全。

跨机保护之所以新增，是第二台真实运动对象会进入原本不存在的碰撞对；只重复两份单机检查会漏掉共同冲突。未来每global boundary先共同读两台fresh actual/末反馈，计算双方候选，对本机两FK样点和双方共同候选检查，再按robot ID串行提交；必要时还检查mixed old/new姿态，不能robot0写完后才发现robot1冲突。AABB拒绝表示保守几何资格未建立，不等于已发生碰撞。部分提交失败必须保留已发生写入，不能rollback、重发、清速度或伪造双方均未写。真实cross contact filters保持接线；不能用本CPU间隙取消实际检查。

能力字段沿 host 的正式构造来源：derived URDF各段origin translation norm之和加Scanner offset norm，几何reach上界约2.990178m；Camera near=.01m、far=10m、horizontal FOV=60°来自正式 `resolve_virtual_mount` 配置。这些不是硬件标定或IK可达性证明。`feasible_mask`仅表达本次选定物理pair范围；正式 source validity、到位/hold与实际碰撞资格在未来运行逐次核验，不能由fixture True替代。

## 4. nearest、合法 proposal 与同一团队 authority

**SOURCE_CONFIRMED**：采用原 `Cr12ExecutionAdapter(execution_profile='dual_m2n4')`，一个 E1/M2/N4 domain、Store、P2、producer、authority、facade；两个执行槽并不创建两个业务真相。adapter 的 profile 表只限定尺寸，不硬编码 robot0→task0/1 或 robot1→task2/3。本轮分区明确由固定 fixture 的 `feasible_mask` 提供，不能把分区描述成天然不可达。

`assignment_cr12_execution_adapter.py:291` 的 plural binding 先验证整个 admitted batch，再安装各槽；`:387` 构造全环境 report，`:440` 要求两机器人使用同一 global physics boundary；`:510` 对一次真实 authority outcome 产生逐 binding 的 delivery；`:547` 按确切 receipt 逐请求退役。`assignment_event_runtime_facade.py:631` 的 begin 和 `:744` 的 finish 已支持保留同一主线程 ContextVar 的 split sequencer；原 coordinator 的 entry validation 每个共同 Ak 只消费一次。

唯一 baseline 是原 `NearestAssignmentSolver`。`solvers/nearest_solver.py:27–39` 按 robot index 依次选择，已经选择的 task 在同一批后续 robot 中排除；`torch.min` 的同值取较低 task index。因此它不是各机器人独立最近选择，也不是全局最优匹配。原 `greedy` 是 inverse-distance scoring 的顺序版本；`conflict_aware` 另加 top-k 组合和接近罚项，本轮均不采用。

候选只适配真实 I1/I2 mask 与 forced rows：共同当前 P2／OPEN 加一次 copied physical problem → `capture_current_event_policy_evidence_snapshot_v2` → `seal_current_event_policy_decision_bundle_v2` → decision rows 的 legal task mask → 原 nearest → 将忙碌行恢复为原 owned task continuation、无候选行映射原 NO_CLAIM → 原 facade resolver／claim。这里运行纯 evidence/legality 软件，没有 actor、critic 网络、采样、logprob、训练样本或 learned-route 构造。

`assignment_event_proposal_adapter.py:619` 对人为共同任务 proposal 使用 finite cost 最低、继而 robot ID 的确定性仲裁。原 nearest 自身去重的结果通常不会触发这个冲突分支；本轮单独 SYNTHETIC 共同可行 fixture 送 `[0,0]`，实际 resolver 让 cost 更低的 robot1 claim0，robot0 保持无 binding，下一 OPEN 再选择。不能据此声称未来分区物理场景实际发生共享竞争。

具体分层示例：初始 copied actual 的本区 Scanner距离为约 `[.344398469,.552947044]` m；nearest原proposal `[0,2]`，legal decision rows两行均有效，resolver effective assignment `[0,2]`，仅这两个原claim产生binding/request。首块仅t0完成后，下一OPEN decision-valid为`[true,false]`；nearest只影响r0的合法候选t1，r1由原task2 continuation恢复，最终effective `[1,2]`。此时r1更近的新候选也不得抢占。再下一OPEN为`[-1,3]`：r0无剩余合法任务，原NO_CLAIM；r1获得t3。初态合成actual改到两个后站后原nearest变成`[1,3]`，说明源码没有硬编码0→1、2→3顺序。

独立共同候选CPU例送入原proposal `[0,0]`，正式resolver按finite cost再robot ID仲裁；该例r1代价更低，仅r1有claim0，r0无binding、Camera请求或任务写许可。禁止同窗口重抽；下一合法OPEN再决定。available mask、feasible、decision eligibility、resolver结果、effective、claim/binding和执行目标分别留证，不能混为一个“assignment”。nearest内部去重与resolver仲裁是不同层。

## 5. 公共boundary、idle、失败及完成保护

唯一串行主入口的时序如下；实际执行时仍沿原主线程ContextVar，physics callback不等待Camera/render或peer任务：

1. 在共同OPEN复制两台actual与当前任务状态，计算cost/feasible/legal mask。pure resolution得到拟获claim者；各自原Camera preclaim readiness先准备，正式claim/bind消费该证明，团队begin admission一次。
2. 每个共同interval先一次scene同步、各child view读actual/上一笔反馈。校验global counter、source frame/对象/COM/mount/关节映射；idle也读，不冻结其actual。
3. 各槽按自身phase计算q/dq与carrier候选。先对双方actual、共同中点/端点及必要old/new组合检查原本机和跨机几何，再逐robot提交。候选跨机检查必须包含两台本轮carrier变化。一次scene更新不等于一次physics推进；两者分别计数。
4. 一个owner允许下一global interval发生，分别确认本机pending；source clock应同为g+1。每台local request/route计时独立，controller generation/command与global counter建立显式映射，不能继续假设`c0+command_id`对含idle/延后claim的全生命周期恒成立。
5. 主outer返回后处理各Camera自己的FSM。到位者启动其fresh请求，peer继续；OFF monitor共享global机会但独立消费。同一D12末聚合所有source事实，并对本块拟C集合准备资格。
6. 稳定顺序获取各completion guard，重新验证revision/operation/callback/sticky/request/custody/OFF/hold。guard内仅pending/report/一次正式finalize，不做native/physics/render/回调等待/保存。guard退出后真实ack→各receipt→对应retire；terminal只走一次团队原流程，artifact保存位于窄guard之外。

每robot在local OFF/data合格后仍保留当前binding和固定参考，沿共同global origin保持到最近合法D12块末；只由本机最后command的反馈清pending。peer继续自己的phase，不能拿peer反馈证明本机已清。

普通C依然需要本机完整边界、合法binding、typed custody、OFF/continuous_hold/resource_healthy、source/native有效、末joint反馈已清。`no_pending_data=False`表示已有待业务消费的数据；`joint_pending=False`是关节事务事实。PNG不是普通C前提，旧PARK、精确零速度、STOP_CONFIRMED也不新增为普通C条件。非C的忙碌peer可以尚在采集，其事实必须按实际FSM填写，不能因为不在completion集合就伪造OFF。

旧 Torch `_cr12_scan_executor.py:507` 的 `enter_idle_hold` 已保留冻结target和原integrator，不追actual、不重新锚定；`_cr12_lifecycle_host.py:495` 持续读actual/native/OFF/health并确认已退役请求，证明“无新claim仍需维护”已有语义。但这不是当前mounted NumPy session已具备idle。`MountedNumpyAdapter.freeze_q_ref/submit_hold` 会创建它自己的controller并冻结当时actual，不可直接在任务退役后调用它来偷偷替换原继承controller；当前 `ArmPositioningSession` 没有合法无绑定idle phase。

建议新增显式场景设备维护capability：绑定本robot/view/current boundary，scope仅本机已冻结joint参考/last command、必要原控制器反馈保持以及OFF/health读取；它没有task ID、claim、Camera ON或authority完成资格。未获首次claim时，保留初始化authored drive参考并每global boundary读actual/contact；已退役时保留原controller、previous/trust/generation及本机末命令，maintenance命令另计数。任务命令只能持当前binding capability；旧binding退役后不可复用，idle权限不能变成假claim。global clock持续推进，本机task-local时钟与idle区间明确记账，不能因跳过idle命令让原 `c0+command_id` freshness关系悄悄失效。该新维护入口为 DESIGN_PROPOSAL，未实现生产，不要求actual速度精确零或旧PARK/STOP_CONFIRMED。

维护capability建议绑定scene-owner identity、robot/exact views、当前boundary和冻结reference的generation，校验当前确实无binding/未退役pending；不向业务Store写假task。第一次arm接管之前保留authored native drive，不为idle重新创建数值controller；接管之后所有合法task/transport/idle保持都继承同一个controller。冻结的是last accepted reference，不追着actual重新锚定。若actual/feedback健康失效可停止整场并如实收口，不要求实现自动故障接管或永久failed-pair。

[cpu_boundary01.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/cpu_boundary01.json) 为6方法 PASS（8.125s）；AST、运行前后直接源哈希不变，禁止native模块导入为0，App/native/真实physics/CUDA操作为0。只新增/修改本轮repro的 `team_boundary.py` 与 `test_team_boundary.py`，没有生产、正式Q、profile或运行入口改动。

实际组合：`CanonicalTeamDispatcher` 正式domain/nearest/resolver/adapter/authority/facade → 候选 `SharedBoundaryDispatcher` → 明确的 SYNTHETIC 双设备端口与现有纯几何 → `CameraTeam` 的正式两个owner与请求FSM。没有mock phase选择、robot分发、authority返回或Camera归属。每区间只调用一次共同同步与一次全局推进替身，两机器人在同一clock下读取，双方actual/midpoint/endpoint包含两carrier的共同几何都在首写前检查。108次共同构型检查各覆盖100原shape pair及21跨carrier pair。

| global区间 | baseline/绑定与实际Camera状态 | 一次正式业务finalize |
|---|---|---|
| 1…12 | 原nearest提`[0,2]`；两请求正式ON，但仅robot0收到合成图像事件并OFF；robot1实际FSM=`WAITING_DATA`、无custody、OFF=false | 只有task0 C；peer原claim/request/controller继续，无team terminal |
| 13…24 | 下一窗口robot0选task1；robot1保持task2；仅robot0开启新request，peer没有再次begin；随后两产品分别收到事件并OFF | task1与task2在同一次团队消费中C，两份receipt关联同一个真实authority结果及同一个receipt编号 |
| 25…36 | robot0无新claim，用独立设备维护权限；robot1选task3并完成采集/OFF | task3 C，四任务唯一完成；1次逻辑rebuild、1份团队history ACK |

以上36个短区间仅用于SYNTHETIC接线，不代表原960步定位、30/6关闭机会或实际移动耗时缩短。30个OFF机会仍通过正式owner/monitor分别计数；这些图形事件替身不额外推进physics。主例36次全局推进、36次共同同步、每robot36份source；task成功写入计数 `[24,36]`，maintenance `[12,0]`，两独立controller身份保持；4个authority完成历史、每Camera退役2次，所有joint pending清空。详情见 [team_boundary_summary_boundary01.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/team_boundary_summary_boundary01.json)。

首块不是“两个已合格C人为只提交一个”：peer没有图像事件，没有custody，正式请求仍在WAITING_DATA。原早期其他CPU样本可能有“双方先SUCCEEDED_OFF但只提交C0”的延迟情形，不能用它代替这个最终异步事实，也不能据本CPU合成时长宣称真实双机异步或吞吐。

设备维护入口先执行 `canonical._require_active()` 和原adapter `_idle_matches(current(),robot)`，因此不存在无Ak预写；活跃task binding和idle权限互斥，字典形式maintenance capability不能用作task claim。初始idle使用显式初始化参考；任务退役后保持本机最后成功提交且读回的命令参考，不从当前actual重锚。反例有意让idle实际q偏离0.001rad，仍恢复旧参考，没有追随偏移。成功position/velocity及必要carrier端口返回后才增加对应task计数；每台pending必须由自己的下一个共享clock反馈清除。

反例还覆盖：split source clock在任何写入前拒绝；double global advance保留已经发生的合成目标与实际跳到2的端口clock，但canonical不虚构已消费的区间；两份局部几何各自通过、共同carrier构型重叠时首写前拒绝且零写；旧binding已退役后不能借新Ak写入，维护权限不能覆盖仍活跃的peer。

[team_boundary_partial_boundary01.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/team_boundary_partial_boundary01.json) 保存明确部分作用：先前task0的C/custody/退役已真实进入正式软件状态；下块robot0 position+velocity+carrier成功，robot1 position成功而velocity端口抛出SYNTHETIC异常。global clock仍12，无新推进；robot0成功task写计数增加1，robot1不增加成功计数，两台实际合成q变化保持，robot0 pending=`AWAITING_OWN_NEXT_BOUNDARY`，robot1 pending=`SUBMITTING`且returned只有position。原C数量仍1、task0仍COMPLETED、不可变custody保留，没有rollback、补写、重发、R或failed-pair伪映射。失败scope仅SYNTHETIC端口，不能称为native物理试验。

未来正式实现仍须沿实际授权保留初次运输的authored passive drive及actual观察，不提前造新controller；首次arm以后才由同一已继承controller承担后续task/transport/idle保持。上述36区间通用写口计数只证明候选权限/调度连接，不能用来替换未来实际joint预算或宣称原NumPy session已经支持无绑定idle。

跨机器人写入没有事务回滚：r0写成功而r1失败时，记录每个setter attempted/returned/postread/commit及已变更对象。无法确认的原生效果记UNKNOWN，停止后续写；不清速度、不补写、不把两台写成均未发生。partial D12不补全业务finalize。既有C/custody和未退役pending分别保留，错误/超时不自动映射R、取消或永久不可行。

本轮新增窄候选 `failure_evidence.py` 只把正式dispatcher已经产生的结果投影到小JSON，不产生claim/C/receipt，不读取poison后的current，不修改task状态。`test_failure_evidence.py` 使用真实 `CanonicalTeamDispatcher` 正式构造、resolver/claim、adapter/authority及`fail_pending_step`，设备、图像和错误注入明确为SYNTHETIC。未依赖或修改并行开发的 `team_boundary.py`。

`cpu_failure01.json`：**2方法通过，0.078秒**，源码before/after一致，AST通过，禁止native导入为空，App/native/physics/CUDA操作均0。

- 部分块：首个12区间经正式authority确认一个C；下一块完成5个共同合成区间后，robot0已经多提交一笔，robot1尚未提交，注入中断并走正式异常收口。清单保留全局17区间、1个完整业务块、5区间partial、两机source各17、已写效果[6,5]及最后写入clock[17,16]，不把两机写入当作原子事务，不补完D12，不产生额外C。原真实receipt和typed custody保持同对象。
- 保存失败：此前一个C保持，下一完整块共同确认另两个C并取得真实ack后、退役前注入PNG保存失败。清单保留3个真实C/receipt、任务状态`[4,4,4,0]`、三份不可变custody及两份当前未退役pending；first_failure为实际注入的保存错误，没有伪造rollback、R或failed-pair。团队ACK/rebuild均0。

两分支都实际检查候选artifact路径不存在并记为 `MISSING`，custody另存形状、身份与SHA而不复制整帧数据。缺PNG不撤销已发生C。资源清单明确 `SYNTHETIC_RESOURCE_BOUNDARY_NO_NATIVE_EVIDENCE`：App创建和native操作为0，未观察任何所属进程；native close返回、tree exit、退出码、强制终止和两设备release均为UNKNOWN/None，物理停止保持STOP_UNCONFIRMED。CPU没有真实进程，不能据此填写自然exit0或资源PASS。

辅助产物为 `failure_manifest_failure01_partial.json`、`failure_manifest_failure01_save.json`。测试通过只证明候选能在这些异常边界保存现有事实；未来真实运行仍须由实际owner/进程监督者填写资源结果，不将此合成清单当实际资源关闭证据。

## 6. 两Camera与完成数据隔离

采用两台持续存在的 `OwnedCameraCapture`，各用一个独立具名产品与一个逐请求 `SingleViewRequest`。根路径分别为 `/World/CR12_0`、`/World/CR12_1`，Camera 均在各自 `link_6/SingleViewCamera`，产品请求名分别 `CR12_R0_Capture`、`CR12_R1_Capture`，对象名 `cr12_r0_camera`、`cr12_r1_camera`，观察订阅名 `cr12.r0.completion`、`cr12.r1.completion`。正式产品完整路径应来自 installed prefix 与具名配置，并核对返回路径和唯一 Camera relationship；CPU 使用明确的 `/Render/RP_...` 替身路径，不冒充 Stage 路径读回。

当前 `E/_cr12_camera_capture.py:218` 已支持具名产品、每对象独立 receiver/observer/annotator/texture、global机会、revision 完成锁和两请求 ingress 代际。`verify_camera_isolation:1321` 对两对象的 Camera/product/texture/observer/annotator/prim 及 frame dictionary 查别名。源 frame 可以相同；同一个全局 frame 的两产品合法数据分别保留，不进行全局 frame 去重。

直接缺口是移动 M2 调度怎样持有和消费两份上下文：当前移动 runtime 单 `capture/request` 接点需改成 `robot_id → owner/request/custody/receipt`；M1 bridge 的一次单请求完成保护需改成选择本块 completion 集合并联合守护；共享 D12 末只调用一次团队 finalize。无需为每个机器人重建 authority。

本轮物理 fixture 明确分区，robot0仅 task0/1、robot1仅 task2/3，故每机至多两个合法请求，保留现有 `mobile_request_limit=2` 有直接业务依据。正式构造器及 `_rearm_idle_locked` 当前只支持这个 mobile limit，通用 integration `max_requests=4` 不等于带 ingress/guard 的 mobile 模式支持4。将来若允许0/4或1/3，必须同时扩充显式额度与两处 mobile 校验，不能借每机2限制分配；本轮不做这项生产改动。

## 请求归属与联合资格

合法提案经纯resolver解析后、claim之前，每个拟申请赢家调用正式 `preclaim_readiness`，取得当下OFF/暂停/旧receipt与custody保留的版本证明；实际取得正式binding后，原 `bind_request` 消费同一 proof。pure resolution不改Store、不启动请求，因此该顺序没有把readiness放到claim之后。request身份保存 robot/task/claim/episode/run/goal/capture，不接收另一对象的 snapshot。候选原型要求传入对象必须是本 owner 的实际 retained snapshot，并复核产品、Camera路径和全套请求身份；于是把 peer buffer连同假造的新字典交给目标request也不能取得custody。这个 Python来源约束保护调度接线，不代替真实产品与annotator映射检查。

原 `SingleViewRequest.retain_custody:198` 与正式 `RawCaptureCustody` 都进行独立不可变字节存储，归档数据不会被下一请求或另一native buffer覆盖。入口 callback lease、product、stage、generation、ON/OFF source window、frame/rational 的正式归属逻辑位于 `_validate_owned_ingress:900` / `recheck_ingress_envelope:926`；晚处理事件按入口事实判断，禁止按当前active request重新贴标签。

本块单完成时只锁该对象；双完成时稳定顺序 Camera0 → Camera1 → domain。实际 OFF/device/hold 与 custody 检查在锁外完成，再由各 `completion_evidence_guard:550` 在锁内重新核对 expected revision、callback/operation、sticky error、当前 request、接受数据、OFF和hold。获得camera0后camera1资格变更，则第二guard拒绝且ExitStack释放第一锁，业务主体未执行。guard 内仅正式 adapter pending/report/finalize，不调用Camera/native、physics/render、等待回调或写文件。外层候选防止误调用事件驱动入口；正式 Camera 自身也拒绝锁内API。

`no_pending_data=False` 表示已取得数据待正式业务消费，`joint_pending=False` 表示对应机器人的最后目标反馈已清；两者分别提供，不能互代。本轮 Camera CPU 的 hold、到位边界为 SYNTHETIC；真实运行仍须从各自当前source/末反馈构造。

## 公共 NEW_FRAME 与局部 OFF

共享 rendering stream 广播给两个独立 observer。每个 owner 保留自己的最高global token、OFF baseline、last_outer、drained frame与quiet计数。`observe_close_at_outer:1176` 在同一outer最多消费一次机会；同frame两个产品通知仅是该monitor的重复通知，不能计两次；camera0消费不修改camera1的已消费位置。30机会及末6quiet来自原OFF合同，直接保护关闭资格；本轮保留它们，无固定错峰。

各request在自己的local boundary开始capture/OFF；CPU用短合成事件在30次公共机会中同时完成两个OFF，不推进真实physics，也不把每台30次相加成60次全局render。真实调度不在physics callback等待这些事件，peer继续提交它自己的区间。

## 正式结果与后处理

联合guard内部的真实完成集合由同一adapter/producer/authority一次消费。guard外才对真实outcome调用 `ack_authority_deliveries`，每份receipt以对应binding/pending/result精确关联来退役该Camera和adapter；同块两C可以共用一个authority receipt编号，但必须有各自真实delivery对象和binding。Camera自身不制造receipt。单个receipt不得关闭peer。

各artifact路径含 `robot_<r>/task_<t>/claim_<claim>/<capture_id>/camera_rgba.png`；metadata同时保留真实身份和来源，四task各有独立路径与custody，像素相同或黑色不影响来源判断。`SingleViewRequest.record_artifact:242` 的 raw-held-with-custody模式可记录保存错误而保留已有acquired/custody状态。业务C已确认后，保存或退役错误应记录独立失败并保留真实C/receipt；不回滚、不变成R或永久不可行。

这里2请求/robot来自明确的partition，不是通过Camera limit暗中均分：若未来pair范围允许0/4或1/3，必须重新审查请求额度与mobile ingress支持，本轮不增加该范围。当前fixture的两个robot各自能选两个task，但不承诺同结束时刻、同时进入POSITIONED/OFF或相同baseline调用次数。C与receipt对象数量、唯一authority结果编号数量分别统计。

## 7. 定向 CPU 证据、失败修复及范围

最终统一记录 [cpu_final02.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/cpu_final02.json) / [cpu_final02.txt](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/cpu_final02.txt)：**42方法、42子例全部PASS，24.438s**；AST通过，运行前后导入项目源码哈希一致，禁止native模块列表为空，CUDA未初始化，App/native/真实physics为0。以上为最终同版本一次套测，不与单项历史run重复累加。

| 测试模块 | 方法数 | 直接覆盖 |
|---|---:|---|
| [test_canonical_baseline](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/test_canonical_baseline.py) | 12 | 合法OPEN/mask/nearest/resolver/claim；异步、多C、terminal；身份/poison/全槽Camera事实 |
| [test_fixture_geometry](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/test_fixture_geometry.py) | 11 | 固定goal/FK/有限共同组合；exact views、joint列、carrier、clock及可变对象别名 |
| [test_camera_team](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/test_camera_team.py) | 8 | 同frame双产品、cross buffer、OFF机会、guard/revision、旧ingress、独立退役/保存失败 |
| [test_team_boundary](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/test_team_boundary.py) | 6 | 统一主入口3D12；真实peer WAITING_DATA；idle保留参考；零写几何拒绝/部分写入 |
| [test_failure_evidence](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/test_failure_evidence.py) | 2 | partial块和C后保存失败；artifact MISSING、资源UNKNOWN、既有C/custody保留 |
| [test_budget_plan](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/test_budget_plan.py) | 3 | 全部合法顺序、共同makespan/D12尾、idle/source/控制/资源维度算术 |

最终主链事实：[team_boundary_summary_final02.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/team_boundary_summary_final02.json)；非原子部分写入：[team_boundary_partial_final02.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/team_boundary_partial_final02.json)；异常/缺artifact：[failure_manifest_final02_partial.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/failure_manifest_final02_partial.json)、[failure_manifest_final02_save.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/failure_manifest_final02_save.json)；固定fixture：[fixture_geometry.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/fixture_geometry.json)；路线与预算：[budget_inputs_geometry.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/budget_inputs_geometry.json)、[budget_plan_02.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/budget_plan_02.json).

实际执行命令（无App入口）：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/run_cpu.py' final02 test_canonical_baseline test_fixture_geometry test_camera_team test_team_boundary test_failure_evidence test_budget_plan
```

`final02`记录独占，复现应使用新的alnum标签以保留原结果；不会启动App。

CPU正式执行的是domain/Store/P2的合法构造、I1/I2 evidence与decision bundle、原nearest/proposal resolver、claim、adapter、producer/authority、facade split/terminal，以及Camera/request的纯FSM、guard、retire与几何/映射纯函数；没有actor/critic/学习route。隔离只绕过包`__init__`的Kit注册，直接加载真实leaf module；native导入被拒绝。没有`__new__`自行构造、伪造token、fake authority或修改正式合法性门。CPU标记的controller/write/source时长及像素为替身，不能当真实IK收敛、控制提交、动力学/吞吐或资源退出证据。

早期 `canonical60/61/62` 的 split-host step缺失、重复消耗entry validation、poison后误读current；`camera02` 的候选geometry参数改名错误均保存。修复限repro，未放松正式门。`canonical66` 还修正诊断字段：domain身份取真实 retained current_read_port.domain_identity，旧summary的projection-object id不作为共享域证明。早期Camera异步例曾同时完成两相机后只消费r0，属于人为延后一份合格C的合成消费分支；它不证明peer仍在采集。最终公共boundary正例使用不同FSM进度，详见上文及最终summary；最终套测计数不与各历史小runner累加。

## 8. 下一轮最小正式实施清单（本轮未实施）

| 文件/直接模块 | 必要改动与原因 | 实施检查重点 |
|---|---|---|
| `_cr12_mounted_transfer_scene.py` | 拆一次world author和两namespace实例author；每对象显式sleep-off，保留原资产/PD/TGS/物理配置 | exact prim、carrier/mount、两份root属性和共同physics场景；不两次fresh-empty author |
| `_cr12_mounted_numpy_adapter.py`、`_cr12_mobile_native.py` | 注入共同scene同步receipt、exact per-robot child views；扩展peer contact filters | count1/7/6/10映射、实例view身份而非仅row0、source/generation/COM/reference frame与actual peer contact |
| `_cr12_task_station_planar_contract.py`及对应runtime | 从当前actual到任一合法固定stance的route；duration按actual长度与yaw计算，保留起点容差、负yaw方向、+2m坐标量化界 | 不动态改WORLD task goal；仍原v/ω界；固定goal、float32 target与M0映射一致 |
| `_cr12_arm_positioning_session.py`、arm runtime | robot/request局部phase与global/command clock分离；同controller任务续接与明确idle维护入口 | last target保持、无重新锚定，task与device权限隔离；每机末反馈/previous/trust连续 |
| `_cr12_lifecycle_reconnection_bridge.py`及窄M2调度模块 | shared Ak、两source、plural bindings/report、一个finish、逐receipt/唯一terminal；原M1路径保留 | 原正式dual adapter和authority不复制；real claims只在合法OPEN，完成集合/partial事实准确 |
| `_cr12_two_task_continuation_runtime.py`/新窄M2主循环 | 一次physics owner、两slot/Camera phase，prewrite共同proposal、主outer事件分发 | 无robot循环内各step；不同phase并行推进，失败后无rollback/补写；同一context |
| `_cr12_camera_capture.py`、`_cr12_single_view_capture.py`的调用侧 | 两个具名owner；精确robot→产品/request/custody，completion集合联合guard与独立retire | 原30/6/freshness/revision保持；同global机会逐monitor一次、wrong buffer/旧 ingress 拒绝 |
| 新显式M2候选profile及原supervisor/compact reviewer窄分支 | 下节预算，2robots/4artifacts和多C计数；部分失败也输出资源事实；按event引用一次解码、每robot增量复核 | 不复制整轨迹/原始大JSON；资源/业务/物理分开，缺artifact/退出未知不让收口消失 |
| 正式Q的直接接点测试 | 将本轮有效短反例移入相应正式测试范围 | 下一轮实施时再修改；本轮正式Q零改动 |

不需要改nearest评分、resolver冲突规则、claim身份、authority状态机、reward、训练或公共算法支持表来“获得通过”。当前主方案需要实际新增的plural orchestration和idle/device权限必须先按这份具体设计审阅；不能只添加profile名称然后声称已有M2运行能力。

## 9. 约束用途、有限保护与不迁移项目

| 约束/检查 | 必要性与适用阶段 | 不满足时的真实后果 |
|---|---|---|
| partition feasible | 本次选择的有限物理pair范围，开始前冻结 | 不能接跨区请求；不是天然不可达或永久failed-pair |
| exact view/clock/claim/request身份 | 新增第二运动体后防错对象/错源/重复全场step | 拒绝写入或完成；只收口已有事实 |
| 共同候选＋peer contact | 单机原保护未覆盖对方的body/carrier | 预测拒绝不宣称已碰撞；actual contact异常保留真值并收口 |
| 4m target坐标量化域 | 原1m数值误差推导不包含Y+2m；需显式重算 | 超出拟议fixture的误差资格未建立；不解释为物理安全边界 |
| 维护scope | 没任务仍处在共同physics，不能借旧binding写 | 无合法维护能力时不可偷偷发任务外命令，需停在具体实施缺口 |
| Camera30/6及完成guard | 保证当前OFF、晚到无污染、接受数据属于本请求 | 当前C不合格；不得由另一相机/旧snapshot替代 |
| 物理/墙钟/资源上限 | 下一轮一次可审查的有限fresh验证 | 行政停止与partial收口，不自动变R/永久不可行 |

不引入回零、任务同步结束、等待peer空闲、固定72tick错峰、全局避障/连续扫掠证明、旧PARK通过或清除全部历史UNKNOWN的门。原速度/hold/身份检查有明确消费者；不借“更保守”无条件叠加新阈值。保留原acceleration DEVIATION的诊断分类，不修改历史或控制增益。CPU有限AABB样点的通过不会取消未来actual cross contact和本机source检查。

## 10. 下一轮一次完整 fresh 流程与统一预算建议

下一轮在明确授权并完成上述生产实施/直接CPU后：初始化一场景两实例/两Camera→共同OPEN nearest/resolver/claim→两个独立slot在同一global loop持续执行→到位/各自fresh RGBA/OFF→当前块单C或多C→各receipt retire、下一OPEN重分配→四task完成、团队history/rebuild/ACK→保存四份独立artifact及统一自然关闭。正常1 App；只在可具体修复的工程错误且保留首错证据时，最多1次fresh恢复。没有自动重试、沿用旧余额或本轮预热。

预算覆盖本partition允许的两个次序，非强制每台固定两段顺序。保留原quintic `10u^3−15u^4+6u^5`，`h=0.008333333767950535`，按实际路线计算 `N=max(900,ceil(max(900h,1.875*d/.1,1.875*abs(shortest_dyaw)/.15)/h))`，target数=N+3。原`.1m/s`/`.15rad/s`硬速度界不变；按原实际起点位置≤.0005m、旋转≤.001rad容差推算额度，不能要求actual精确等于名义点。

初态→近站与站间正反方向均903 targets；初态→远站名义N1038/1041 targets，允许起点沿远离方向偏.0005m时N1039/最多**1042 targets**。所有8条名义float32路线已检查速度；容差包络这里只确定计数上界，实际target序列仍须原数值保护逐次验证。首到站观察120（121个边界样点）；首次arm接管后每request定位≤960、capture≤600且≤60s、OFF≤240且≤30s，合计1800；末反馈＋D12对齐至多12区间/10s。第二运输903，原第二段直接从current actual重建定位reference，未额外引入第二个120观察窗；后段保持原continuous joint反馈。

令 `align(x)=12*ceil(x/12)`，每机任务链上界：

```
first_end = align(1042 + 120 + 1800 + 1) = 2964
second_end = align(2964 + 903 + 1800 + 1) = 5676
global business = max(chain0, chain1) = 5676 = 473 * 12
```

初路先去近站时first_end=2832、总5544。四种两机次序组合均按max计算，不把两台链相加。每个完成尾部仍peer继续，已包含其interval；若一台先清空本区，仍读actual/维护至global结束。无隐藏sleep/等待；实现时若添加额外阶段必须重新核算，不在运行中伪造mask压缩工作。

| 预算对象 | 一次fresh建议上限及计数口径 |
|---|---|
| 共同初始化/业务/最终drain | ≤4＋5676＋4＝**5684 physics intervals**；source同步/采样≤5680；drain不补C或完整块 |
| 团队业务 | ≤473 transitions，每个共同D12一次finish；claim4、逐任务C4、逐binding delivery4、Camera/adapter retire各4、terminal history ACK1；authority receipt ID数按实际多C结果统计 |
| scene/native读取 | common scene更新≤5680；两机source行合计≤11360。各exact view每种periodic getter≤5680，API调用数与处理body/joint行数分开；静态COM/path初始化读每实例另计，不当physics |
| joint事务与idle | 每robot≤**4653**：最早首次arm在903＋120＝1023之后，后续每global interval都按需计入task/transport/hold/idle，不漏peer等待；两机commit≤9306、position setter≤9306、velocity setter≤9306；无额外idle回零命令 |
| joint目标getters | 每kind/robot≤5680 source＋4653 postwrite＋4 handoff reserve＝**10337**；两kind/两robot合计≤41348。reserve只容纳计数读，不授权额外写或再同步 |
| carrier | 每robot首段≤1042、后段903，总≤1945；两机≤3890 single-row target calls；不可加成global时间。静止期间保留最后target，只读实际映射与健康 |
| Camera设备/请求 | 2 products、2 initialize/release，4请求、各机2 begin/OFF/retire；初始化每机≤120 outer/30s，合计≤240/60s。共同准备不要求固定错峰采集 |
| 机会/Camera读取 | 原每request post-position outer≤1200；每机pose query/OFF readback/机会消费各≤2400，两机各项总≤4800。每个真实global机会对每monitor至多1次；PLAY公共outer/候选global render机会≤6800，不能承诺每outer一定产出有效NEW_FRAME |
| 图像/保存 | 每请求1份640×480×4 uint8 RGBA＝1228800B，共4915200B不可变payload；四份独立PNG/metadata。PNG大小按实际，黑像素不当失败或质量证明 |
| 墙钟 | PLAY≤**4000s**；每机第一个请求全过程≤1800s、第二个≤2100s（是各机局部经过的墙钟，不相加成团队7800）；construct≤180、stage≤120/120updates、Camera初始化总≤60、close≤60，组合4420≤**4500s owned tree** |
| 工程恢复与总账 | 正常1 App＋最多1次有依据fresh工程恢复，各树4500s，累计≤9000s；所有等待和异常关闭计入所属树，不继承历史槽 |

初版`budget_plan.json`仅按名义起点计算1041/1944，已保留。最终`budget_plan_02.json`和同版CPU补入原起点容差witness，改为1042/1945；现有D12余量足够，business/source/joint/getter及墙钟预算不变。

该墙钟是待审的工程资源额度，不是吞吐保证：compact旧证据的PLAY=781.578s、source3194、joint2169；新上界source处理行倍率11360/3194≈3.557，joint倍率9306/2169≈4.290。取较大工作倍率再加15%得到约3856.33s，向上取4000s。增加peer几何/产品后成本仍未知，因此不能称双机速度提升或确信完整运行一定不超时。physics预算推导独立于这个估计。

raw成本参考只读旧small closeout：1072048421B。按上述source/command倍率估计约3.81–4.60GB事件原稿/次，建议资源规划按约5GB raw并保留失败前缀；这是容量估计，不新增扫描质量/业务通过条件。当前 `_cr12_compact_evidence._stream_rows` 虽一次JSONL解码，仍把全部rows/offsets保存在内存，**不是有界内存streaming reducer**。不能直接承诺M2内存足够，也不重新解码旧1GB来测它。

未来只补当前reviewer的M2窄接线：共享raw逐事件robot/view/request/global-clock引用，单遍流式校验序列/滚动SHA及seal checkpoint；按两个robot各保留当前source/command/pending、所需固定窗口与每D12小索引，消费后释放可重建大payload，输出四request与团队结果的紧凑摘要。source/control数值复核仍覆盖所有事件，不抽样代替；不另写全轨迹JSON或重复整帧。内存峰值和实际decode耗时须由未来一次复核记录，本轮未验证该增量reviewer实现。此为直接规模成本适配，不扩成日志平台重构；如果实现仍保留全量rows，须如实报告资源不足/未知而非伪称有界。

最小指标：合法窗口/decision row与nearest proposal数；resolver拒绝/冲突仲裁与effective assignment冲突分列；claims、continuation、新候选可用却NO_CLAIM、每task唯一C及完成归属；global makespan、每机MOVE/POSITION/HOLD/等待/idle区间、两机实际执行交集；各自位姿/速度/保持误差、图像/OFF/receipt/retire身份；部分写入、失败与资源事实。实际执行重叠是覆盖目标，不能先跑完整r0再启动r1；是否真实发生异步、共享proposal冲突或接近按日志报告。分区无竞争样本不称冲突实测；无对照不称负载均衡或性能提升。

## 11. 保护、导航与停止

本轮直接保护清单覆盖 **132项** 源码/正式Q/相关profile/资产/installed/真实配置/历史报告及compact证据；没有全仓或全安装哈希库存。[baseline.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/baseline.json) 与逐项supplement记录起点；[protection_pre_navigation.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/protection_pre_navigation.json)为导航前检查，[protection_final.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/protection_final.json)为交付检查。旧约1GB raw仅核对stat，不读/哈希/解码；旧PNG/metadata等直接保护哈希保持。

HEAD保持`b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index SHA保持`b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`；无stage/commit/checkout，保留既有dirty/untracked。仅新增本报告与本轮repro，并局部更新[TASK_PROGRESS.md](../../TASK_PROGRESS.md)、[REPORT_INDEX.md](../../REPORT_INDEX.md)。TASK_PROGRESS原正文按字节作为后缀保留，导航改前副本在repro/navigation_before；[delivery_audit.json](../../../../../../../../logs/scan_assignment/20261028_cr12_multi_robot_baseline_plan/repro/delivery_audit.json)记录新增链接、导航局部变化、历史正文与最终suite源码版本检查。无attempt；历史CPU失败和历史运行标签保留，不把报告级接受回写进旧主报告。

结论：本轮已给出完整 E1/M2/N4 分区主方案、固定数值fixture、共同baseline/authority入口、两套独立执行状态的共享边界候选、Camera隔离、必要正反例及可审查预算。生产关键缺口是 **共享Ak的移动plural bridge＋其唯一global dispatcher**；最小处理方式已落实到第8节，而不是重建authority或先做通用调度研究。新device maintenance范围与共同native/Camera接线仍属于下一轮待审实施项；当前CPU通过不等于双移动真实运行通过。至此停止，不消耗旧App额度，不自动进入运行、策略或训练。
