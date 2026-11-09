# CR12 Shared-Task Scenario and Evaluation Entry — 正式实施与有界运行

日期：2026-11-04，Asia/Shanghai；本轮工作由 2026-10-30 已建立的独立运行组恢复继续。仓库 `E:\Project\IsaacLab_HARL`，固定解释器 `C:\isaacenvs\isaac45_harl\python.exe`。

**本轮正式实施、定向CPU、一次真实nearest App及独立全流复核已完成；真实结果为有效失败前缀 `MILESTONE_STOP / M2N4_SHARED_EVALUATION_PREFIX_ONLY`，四任务闭环未建立（0/4 C）。** App1在c758触发原`MOBILE_NATIVE / PoseCheckError: Native mobile consistency failed`并停止；不放宽保护或启动App2筛成功。独立复核确认记录和已发生前缀，`verified=true/complete=false`；资源关闭PASS，物理停止仍`STOP_UNCONFIRMED`。本轮1/2 owned尝试、419.859 s。结果待用户/GPT审阅，不自行签发REVIEW PASS。

长CPU03曾到达四C/交付/退役/唯一ACK，但末日志在owner外读native clock使整体FAIL，原结果保持；最小日志修复后独立短seam03通过。二者不能合并称长集成重新PASS，也不能代替本次真实早停结果。

E=`scripts/environments/`；Q=`source/isaaclab_tasks/test/`；T=`source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`；D=`T/AgentRead/`。运行组 G=`logs/scan_assignment/20261030_cr12_shared_task_evaluation/`，R=`G/repro/`；R_plan=`logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/`。下文相对仓库路径均使用这些缩写。

## 开头十问

| 问题 | 当前可确认的答案 |
|---|---|
| 1. 不可变 scenario 是否贯穿正式消费者，旧 partition 是否保持？ | 正式parser/config贯穿scene/problem/request/路线/Camera/profile/reviewer/metrics，直接CPU与真实初始化/claim/首段MOVE前缀支持相应接线；第三接续仅CPU。旧分区主服务有版本化CPU回归。未将本轮早停包装成native全链。 |
| 2. 实际 nearest 与 t0 归属？ | 实际source c1的Scanner欧氏cost产生proposal/effective `[1,2]`；r0 claim t1、r1 claim t2，均claim_token0。t0未claim，归属未建立；不是强制分给某台。 |
| 3. 实际2/2或1/3、单C/idle/peer继续？ | `NOT_ESTABLISHED`。两机都只启动首请求并处于ROUTE，C0，无单C、idle或C后peer继续。长CPU03的1/3与idle只保留为synthetic软件证据。 |
| 4. 第三请求哪些实际发生？ | 正式controller/mobile Camera及长CPU数值链覆盖第三请求；本次native未进入任何arm接管，更未到ordinal2，`RUNTIME_NOT_EXERCISED`，不使用恢复槽补覆盖。 |
| 5. 长路线/arm/几何？ | 26正式route编译通过；native每机提交/返回756 carrier，合格消费755，首段未完成，arm/后续接续未执行。原source一致性保护在c758停止；共同几何已发生前缀独立复核，不是全路线通过。 |
| 6. C、交付、退役、数据、terminal？ | Native C/PNG/交付/两类退役/rebuild/ACK全部0，闭环未成立。两个活动claim保留，不补release/C；CPU四C不用于补真实结果。 |
| 7. 指标来源？ | 单遍raw独立投影成立，Tobs=6.291666994802654s，makespan=null/right-censored、AUC_H=null、observed AUC0；actual里程与MOVE phase仅覆盖已接受source窗。 |
| 8. 局部wall/outer？ | 两个request start实际存在，均无matching end；wall/outer/source_ticks输出null及`MISSING_MATCHING_END`。position/capture/OFF/tail/idle未进入，不补0时长。 |
| 9. 全流、预算、资源、停止？ | 94374行/396782684字节一次解码，integrity/semantic verified、errors[]，业务complete=false；1/2、419.859s，资源PASS、41实际所属身份全自然exit0、无force/残留，STOP_UNCONFIRMED。 |
| 10. 新增与限制？ | 新增正式共享接线、第三请求CPU、真实nearest初始共享候选选择与失败前缀、可复算指标和资源证据。未建立真实四任务执行、第三native、算法优越、失败接管、学习、扫描质量或实体安全。 |

## 授权、依据与本轮状态

当前实施和本轮有界运行权限来自用户新附件 `C:\Users\33506\.codex\attachments\e69f7733-08fa-41c6-b33d-ae7f47ca09c9\Pasted text.txt`，SHA256=`ceb5bef32dfd058cc56d9b1b46341b0f5903199e6f909270a02d29422178e85a`。唯一设计依据是[已限定接受的共享场景方案](../../202610/20261030/CR12_SHARED_TASK_SCENARIO_AND_EVALUATION_ENTRY_PLAN.md)，直接后端依据为[分区 M2 D12 主线程交接恢复报告](../../202610/20261030/CR12_M2_D12_MAIN_THREAD_HANDOFF_RECOVERY_AND_RUNTIME_REPORT.md)。旧报告形成时的待审文字、失败、预算和 UNKNOWN 原样保留。

本轮固定 E1/M2/N4、原 `dual_m2n4`、原 resolver/Store/P2/facade/唯一 authority、共同 D12 与已接受的当前 boundary 交接。真实只运行 nearest；seeded_random seed17 只用于 CPU。授权为正常 1 次 fresh App 加至多 1 次普通工程恢复，每次 owned≤11500 s、累计≤23000 s。有效物理/几何/任务失败或超时不通过同配置再运行筛成功。没有授权训练、真实 random、多 seed、多场景、额外任务/机器人、下一物理 episode 或实体设备。

恢复工作沿用原20261030运行组，未复制为另一组继承或增加预算。早期draft01仅CPU校验；长CPU前缀及定向终端修复之后，final01冻结并prepare/launch。外层launcher创建于2026-11-04 16:48:02.4266766+08:00，PID34564；内部owned target PID33712/Conda PID31332实际运行于16:48:04.706至16:55:04.568+08:00，419.859s。随后才完整离线review。没有attempt_02；有效原source一致性失败不属于普通工程恢复资格，剩余数值余额不构成再次运行许可。

## IMMUTABLE_SCENARIO_BINDING

正式配置为 [E/configs/cr12_shared_task_m2n4_development_v1.json](../../../../../../../../scripts/environments/configs/cr12_shared_task_m2n4_development_v1.json)，与冻结 R_plan/shared_fixture.json 完整字节一致。文件 SHA256：`4e6663fec01814a0bcf56da8c9487e7e2f2941fc9d3189732bd16298e8c0b6ea`。scenario id=`cr12_shared_task_m2n4_development_v1`，schema=`cr12_shared_task_candidate_v1`，新显式 profile=`cr12_task_station_lifecycle_m2n4_shared_eval_v1`。运行元数据在配置外记录。

初始 AGV link-origin WORLD `(x,y,z,yaw)`：r0 `(-0.1,-1.25,0.053,0)`，r1 `(-0.1,+1.25,0.053,0)`。列向量 `T_AB` 表示 B 在 A 中，WORLD Z-up；位置 m、角 rad；Scanner goal WXYZ 与 carrier packet XYZW 明确分开。q_deg=`[0,0.5,-0.5,0,0.5,0]` 仅为固定 goal 的 FK 来源/CPU 见证，未作为真实 joint 命令。

| task | 合法 robot | AGV WORLD pair 站位 `(m,m,m,rad)` | 固定 float64 goal SHA256 |
|---|---|---|---|
| t0 | r0、r1 | `(0.4,0,0.053,0.8)` | `d2411425508acb4ec8cfb18d9f09592739e6adeeaddbd9eedad49253e37f1a98` |
| t1 | r0 | `(0.6,-1.25,0.053,0.2)` | `3381227d155c5e725ef32fdfcb205c7535ad99e8e8df94e94f39d92d5e6eb3be` |
| t2 | r1 | `(0.2,1.25,0.053,0.2)` | `7c6cc27550c85f3f74e2ae251290f17145f240e05ce5699a64d4397785f17a6f` |
| t3 | r1 | `(0.55,1.25,0.053,-0.2)` | `d2df1cb1d5623b855b43ebcbd11d266babc34686be300d8004822a8f82e9ee6b` |

mask 为 r0=`[T,T,F,F]`、r1=`[T,F,T,T]`。目标矩阵使用冻结完整 float64，不按显示小数重新构造；t0 两 pair 引用同一 goal，不随赢家变化。工作区配对声明不是全部物理可达性结论。r0/r1 请求上限从合法任务集合派生为 2/3，总唯一任务仍为 4。

`_cr12_shared_task_scenario.py` 提供正式 `world_goal(task)`、`station(robot,task)`、`initial_station(robot)`、`request_limit(robot)`、`require_pair`、`make_request/validate_request` 和 `assignment_problem`。原 fixture 显式接受 `scenario=None` 保留旧默认；shared 缺失 pair/goal 不 fallback。原 `_cr12_shared_task_profile.py` 的 shared_m2n1 保持独立，本轮新建 `_cr12_shared_eval_profile.py`，未把其取消/clear 规则引入正常 dual_m2n4。

## 正式文件与版本边界

| 责任 | 本轮正式文件（E 下） | 主要改变 |
|---|---|---|
| 不可变输入 | `_cr12_shared_task_scenario.py`、configs 新 JSON、`_cr12_multi_robot_fixture/scene/native.py` | 同一 scenario 贯穿输入、scene 初态、实际 cost 与 native source 身份；旧默认隔离。 |
| 路线与数值消费者 | `_cr12_task_station_planar_contract.py`、`_cr12_multi_robot_numeric_review.py`、`_cr12_acceleration_diagnostic_contract.py`、`_cr12_mounted_numpy_adapter.py`、`_cr12_mounted_transfer_scene.py`、`_cr12_sleep_off_override.py` | 正式 scenario 参数化、较长索引/数量、原 DEVIATION 处置、新显式 profile 注册；不改原数学和物理输入。 |
| 控制与 Camera | `_cr12_multi_robot_control/camera.py`、`_cr12_arm_positioning_session/adapter/contract.py`、`_cr12_camera_capture.py` | ordinal 与 task 分离、2/3 请求、同 controller 两次续接、mobile rearm 身份和上限、调用前预算。 |
| runtime | `_cr12_multi_robot_runtime.py` | candidate contract/scenario 显式贯穿，实际 first-arm 边界、局部 scope/phase 事件、团队末反馈后的双写口关闭。 |
| provider / authority 接线 | `_cr12_shared_evaluation_provider.py`、`_cr12_multi_robot_bridge.py` | 原 nearest/random 窄入口、current actual problem、真实 horizon 与原终止映射，authority 不重写。 |
| 纯评价 / 全流复核 | `_cr12_shared_evaluation.py`、`_cr12_shared_evaluation_stream.py`、`_cr12_multi_robot_review/stream/business_review/provenance_review.py` | schema/reducer、相邻实际轨迹、同一遍 raw sink、partial/异常结构化和预算重算。 |
| 新入口与监督 | `_cr12_shared_eval_profile.py`、`_cr12_shared_eval_supervision.py`、`run_cr12_shared_evaluation.py`、`supervise_cr12_shared_evaluation.py`、`_cr12_multi_robot_supervision.py`、`supervise_cr12_carrier_poisson_reference.py`、`_cr12_two_task_run_group.py`、`_cr12_role_aware_closeout.py` | 新 profile/独立额度/owned 注册、原运行循环与角色关闭复用，旧 profile 默认和分类保持。 |

R/baseline.json 和 baseline_extension_01.json 保存本轮开始及扩展授权前的直接输入/原文件快照。before 目录是本轮直接改动文件的小范围原版本，不是整套源码复制。当前 CPU 报告保存加载源文件 hash；`scenario_cpu_01`、`scenario_consumers_cpu_01` 只有 after-test hash，不能补称 before/after stable。其余报告若含 before/after，稳定性仅按实际记录检查。旧版本 CPU 仍作为该版本的证据，不通过改写 hash 冒充当前重跑。

正式`preflight_input_final01.json`绑定162项direct input、2份当前定向CPU结果（rootfinal03、terminalseam03）、12份明确原版本的prior CPU记录、冻结配置、授权文件、9项直接设计/后端引用、原安装/资产和关闭合同。prior列表保留原PASS/FAIL和逐文件source_differences_from_current；CPU03仍为FAIL，不能因加入preflight改名为当前完整PASS。draft01不是运行输入，正式源版本以attempt_01/preflight.json为准。App运行期间生产/Q及绑定repro源码冻结，只更新本报告等未绑定交付文档。

## SHARED_TASK_SELECTION

provider 版本为 `cr12_original_solver_provider_v1`。nearest 保持原按 environment/robot index、同批排除已选 task、有限 cost 最小和同值低 task index；resolver/claim 和 forced continuation/NO-OP 仍用原路径。只有至少一行 decision-valid 才调用 provider。cost 使用同 boundary copied actual Scanner 与固定 task Scanner 位置，不用 AGV 路长冒充。

日志将 `solver_proposal`（task0…3 或 −1）、raw action ID（NO_CLAIM=4）、forced、resolved/effective 分开，并记录 method/provider/seed。旧 nearest 字段仅兼容原方法，不把 random 标为 nearest。CPU seed17 的 random 持续保留 provider 自己的 CPU RNG state，并恢复外部 RNG；不每次 OPEN 重新 seed，也不在 random 输出后 matcher/重采样。

preclaim proof 由当前 OFF/健康、额度、先前 exact receipt/退役、pending 与既有预算共同形成，原同版本证明穿过 resolution/claim/bind。claim 后错误保留 claim；不手工 rollback/release。t0 claim 后由同一 authority 的当前状态排除 peer 候选；正常 C 后领取不同任务不称失败重分配。

真实首决策如下，独立business reviewer复算一致；来源是c1实际Scanner，非名义表：

| robot | t0 cost m | t1 cost m | t2 cost m | t3 cost m | decision-valid proposal/effective | claim |
|---|---:|---:|---:|---:|---|---|
| r0 | 1.4939936399459839 | 0.7356862425804138 | 2.5475361347198486 | 2.558281660079956 | 1 / 1 | t1, token0 |
| r1 | 1.2650288343429565 | 2.581536293029785 | 0.33620768785476685 | 0.6259481906890869 | 2 / 2 | t2, token0 |

原4-task pair mask外另有NO_CLAIM动作4合法位；本次raw action和decoded proposal均为[1,2]。只有1个合法决策窗口、2行、1次provider调用，后续124行forced continuation不算新选择；raw/effective冲突、候选存在却NO_CLAIM、resolver拒绝均0。t0仍AVAILABLE，未发生共享赢家或proposal冲突；普通初始claim不构成完整2/2分配。

## SCENARIO_ROUTE_AND_GEOMETRY

正式 compiler 保持 quintic `10u^3−15u^4+6u^5`、float32 量化、actual M0 转换、Log 域、中央 witness 和末重复数学：

```text
h = 0.008333333767950535 s
N = max(900, ceil(max(900*h, 1.875*d/0.1, 1.875*abs(shortest_dyaw)/0.15)/h))
targets = N + 3
```

d/dyaw 来自合法 actual 起点与固定 pair 终点。原起点容差 0.5 mm / 0.001 rad、carrier |XYZ|<4 m 不扩大。新输入 cap first3035/later2854 是保守限制；原容差域紧界最大3034/2853支撑12696全局预算。实际 carrier origin 与 AGV link-origin 由原 getter 的 M0 关联，NOMINAL M0=I 不作为 native 代替。

`scenario_cpu_01` 的 4 方法在正式 parser/fixture/compiler 上通过，26 次完整编译耗时52.6258049 s：

| robot | 起点→task | 名义 targets | 原容差边界 targets | 该边 tight 上界 |
|---|---|---:|---:|---:|
| r0 | initial→t0 | 3033 | 3034 | 3034 |
| r0 | initial→t1 | 1578 | 1580 | 1580 |
| r0 | t0→t1 | 2852 | 2853 | 2853 |
| r0 | t1→t0 | 2852 | 2853 | 2853 |
| r1 | initial→t0 | 3033 | 3034 | 3034 |
| r1 | initial→t2 | 903 | 903 | 903 |
| r1 | initial→t3 | 1466 | 1467 | 1467 |
| r1 | t0→t2 | 2852 | 2853 | 2853 |
| r1 | t0→t3 | 2836 | 2837 | 2837 |
| r1 | t2→t0 | 2852 | 2853 | 2853 |
| r1 | t2→t3 | 903 | 903 | 903 |
| r1 | t3→t0 | 2836 | 2837 | 2837 |
| r1 | t3→t2 | 903 | 903 | 903 |

这覆盖正式route数学及声明容差输入，不证明全程动态碰撞安全。原common actual、混合预测构型、peer mesh/carrier与contact保持；没有改站位、隐藏等待、错峰或关闭碰撞。首次运输保留authored passive targets，原120观察区间/121点后才接管；本次未到该阶段。实际首两路线计划长度0.7000003144145114/0.3000003144145249 m，计划时长13.133334018290043/7.500000391155481 s、target_count1579/903。r0实际1579与名义1578不同，来自实际起点输入，仍在原容差紧界1580内，不硬编码名义点数。每机carrier提交/返回756、合格消费755，停止时还在ROUTE。计划长度不代替实际已走距离。

首错c758、physics time6.316666996106505 s：`MOBILE_NATIVE / PoseCheckError: Native mobile consistency failed`，发生于sequential legacy source检查，last_accepted为c757；target gate随后关闭。原运行事件没有保存exception.details，不能将后续重算字段补写为运行时原始错误。

针对当前raw的一次4 MiB尾读保留c757/c758两机copied sample、c757实际target return及failure行，逐行sequence/byte range/SHA随摘取保存；之后仅读取此小文件。R/failure_source_localization_01.json将原源码及URDF与attempt preflight逐项绑定，以原`TranslationGuardWriter.check_next`作纯CPU重算。r0首先拒绝`base_linear_speed_mps=0.100045108213852 m/s`，原阈值`0.10000500000000001 m/s`，超出`0.000040108213852 m/s`。这是基于持久化native样本的源码匹配推断（`SOURCE_MATCHED_PURE_CPU_RECOMPUTATION_FROM_PERSISTED_NATIVE_COPIES`），不是原runtime保存的具名metric。

重算在速度门前通过root/body、FK、Jacobian、instantaneous twist及carrier检查。r0相邻样本FD线/角误差另算为0.000525868359 m/s、0.000689256589 rad/s，低于0.0017/0.0025；线/角加速度0.022873566747 m/s²、0.022471705448 rad/s²。原writer实例和首次Jacobian adapter状态未保存，重算按原函数在c757选择COM adapter并披露候选误差；诊断调用默认STOP加速度比较，实际profile为RECORD_MODEL_BUDGET_EVENT。额外加速度比较均通过且位于速度门之后，不改变首个共同拒绝项，但不补称这些后续检查在runtime执行过。r1同对样本离线通过也不补作r0拒绝后未执行的native验证。当前证据不解释PhysX内部原因、不证明相撞或永久任务不可达，也不构成放宽阈值的依据。本轮保留有效物理/source保护停止，不改原保护、目标或路线后再运行筛成功。

## ASYNCHRONOUS_EXECUTION_AND_IDLE

原交接序列保持：native boundary → 对应 source/callback durable receipt → owner 实际释放 → 当前 main 服务 → 必要 D12 finalize/下一 Ak → next-update 许可。源引用绑定 writer 返回的本次原子 receipt，不重新读取共享 latest sequence。首次长路线规划仍在合法 main 服务，owner 原1 s释放等待不扩大。

每个共同 boundary 一次 scene 同步，两份独立 source，共同候选检查后串行写；每12全局区间只一次团队 finalize。单 C 不重启/暂停 peer，也不伪造 peer OFF/holding。无候选机器人仍保留 source/contact 和原 idle maintenance，以最后完全提交、读回且反馈完成的 q_cmd 副本冻结 q_ref_idle；不追着 actual 重锚、不借退役 binding。

最终C4的实现先核对双方各自pending/command为空，再关闭新写口并stop session，不以额外drain补成功业务反馈。长CPU03提供长期idle和末反馈数值证据，末日志整体FAIL及短seam修复独立保留。本次native只有62完整D12加11已接受partial interval，首错在本应成为partial第12个interval的c758采样检查中；未发生single C/idle/peer完成后继续，未为覆盖延迟C或Camera。

## CONTROLLER_REQUEST_CONTINUITY 与 THIRD_MOBILE_REQUEST

后续请求只初始化任务 local reference/monitor/clock；同 controller initial_q、previous、trust、generation、设备错误及已完成任务记录保持。TRANSPORT_JOINT_HOLD 从当前 actual 锁定 q_hold，沿原积分器；到站后以 fresh Scanner 和新固定 goal retarget，首 proposal 仍 reference(DT)。position→velocity 两个 setter、读回、commit、下一 actual 不是原子事务；已生效/UNKNOWN 作用保留，不 rollback、重发或补零速。

当前控制 CPU：r1 tasks 2→3→0，三段600 positioning、两段903 transport、24 idle 的真实生产 session prepare/commit/observe；generation=feedback=3630，maintenance_feedback=24，pending=None。两次续接前 generation 为600/2103，first local proposal为1/120 s；same controller、initial/trust保持，末反馈后 STOPPED 且后续 prepare拒绝。command/source caps为11673/12700。

3630是软件状态事务，不是PhysX调用数。该定向测试共10个adapter端点事务，其余直接走生产session的commit/observe；actual与站位明确synthetic。长CPU03中两机proposal/commit/feedback分别7098/5643，carrier消费1578/6772，pending为空，第三请求走正式生产软件调度；末日志整体FAIL保留。本次native两机arm session均null、position/velocity setter/commit/feedback全0，ordinal2为RUNTIME_NOT_EXERCISED，不用真实random或App2凑覆盖。

## CAMERA_REQUEST_AND_PRODUCT_ISOLATION

每机器人一个 owner/product/observer；r0显式limit2，r1在新profile显式limit3。旧未授权limit3拒绝保持。新请求必须当前OFF/健康/无active callback或operation、前一exact receipt/custody、源窗口、ON baseline、代际与revision连续；sticky不清零，迟到事件不重新贴当前request身份。r0第三次、r1第四次、重复task均拒绝。最终device release一次，不按request重建。

当前Camera CPU 1/3链为r0 t1、r1 t2→t3→t0：r1 custody generations0/1/2，三份不同不可写RGBA且首份持续保留；device_identity保持。r1 product/camera/observer create各1、initialize1、begin/OFF/confirmed/retire effective各3、release effective1，最终guard entries/exits各3、active callbacks/operations0、evidence revision2118。另有2/2与idle/peer-final链及wrong receipt、stale proof、callback活动、late ingress/sticky和旧limit拒绝测试。

上述CPU图像/时间/物理输入均synthetic，不能称真实扫描。本次native确实创建/初始化两个独立Camera/product，绑定各自首request后保持OFF，业务ON/RGBA/OFF闭环均0；关闭时两owner release返回complete=true/errors[]，camera prim保留。设备正常释放不证明采集、C或物理停止；不凭像素不同/非黑判freshness或成功。

## AUTHORITY_COMPLETIONS_AND_DELIVERIES、TEAM_TERMINAL_HISTORY_ACK 与 ARTIFACTS

唯一authority仍根据当前binding/source/custody、OFF/hold/health及原guard确认正常C。PNG落盘、旧PARK、精确零速或STOP_CONFIRMED不成为新C门。receipt编号数与四逐binding delivery分开；C后保存/退役/关闭失败保留C事实。四个不同task才唯一团队terminal，保存pre-reset历史及实际双机snapshot，经原逻辑rebuild/history copy/ACK；不启动下一物理episode。

真实逐task结果如下。没有C的时间为null；t1/t2 claim保留，不补失败release或终止成功：

| task | robot/claim | C source/time | exact delivery | Camera/adapter retired | PNG/metadata | 当前状态 |
|---|---|---|---|---|---|---|
| t0 | 无claim | null | 0 | 0 / 0 | 无 | AVAILABLE；未执行 |
| t1 | r0 / token0 | null | 0 | 0 / 0 | 无 | 首段ROUTE中停止；claim保留 |
| t2 | r1 / token0 | null | 0 | 0 / 0 | 无 | 首段ROUTE中停止；claim保留 |
| t3 | 无claim | null | 0 | 0 / 0 | 无 | AVAILABLE；未执行 |

短稳定run_id=`20261030_cr12_shared_task_evaluation_attempt_01`与独立输出根已接线，身份含robot/task/claim/capture。实际artifact0、completed-task CSV为空，不复制CPU或历史图像补四份。四任务完成率0，唯一团队terminal/rebuild/ACK均0，未启动下一episode。

## EVALUATION_METRICS

纯CPU reducer只消费事实，不创建authority、C、receipt或任务状态。配置事件固定scenario/method/provider/solver_seed/instance/source版本、native h与逻辑dt，H_eval=`12696*h`=`105.80000551789999 s`；原逻辑business dt=`1/120 s`。整数native业务上限仍12696，不能因两dt微差越界。

| 量 | 正式事件/计算 | 部分或缺失行为 |
|---|---|---|
| C阶跃、makespan | 真实共同business origin与authority不同task C的source时间 | 未全C则makespan=null/right-censored，另存Tobs；不硬编码origin counter。 |
| 固定H AUC | `sum(max(0,H-t_Cj))/(4*H)` | 观测到H可算；提前C4仅统计吸收尾至H，不增加physics；未完成早停AUC_H=null，保留observed area/prefix。 |
| 新任务cost | decision-valid effective task的实际Scanner欧氏cost | forced continuation不计新决策或新成本。 |
| planned路线 | 原compiler route metrics | 不代替actual。 |
| actual AGV里程/yaw | 相邻source的AGV link-origin WORLD位置差、wrapped yaw差 | m/rad分别保存；source缺口全程量null，保留连续段小计。 |
| phase | 每robot每实际interval一个主phase | MOVE、POSITION、CAPTURE_WAIT、OFF_WAIT、HOLD、IDLE及首次OBSERVE独立，不重复计同区间。 |
| request/position/capture/OFF/tail/idle三钟 | start/end完整run/episode/robot/task/claim/capture/scope身份、monotonic、outer、source、clock domain | 缺端点/域不明null+reason，不从tick反推wall/outer。 |
| solver计时 | provider内部wall/process CPU/thread CPU三种计时器 | process CPU可能含并发引擎，不称独占solver成本，不与仿真makespan相加。 |
| 工程时钟 | PLAY、owned、launcher、review时间及RSS/bytes分别保存 | 外层launcher含review，不当App owned时间；缺字段不补0。 |

阶段事件在callback入口冻结本interval所属phase；scope事件使用当前boundary outer和writer原子source引用，不新增native/Camera读取。纯归约已覆盖同块多C、早C4吸收尾、未完成早停/H、重复/重放/重复C、共享receipt、相同像素、缺source、保存与review失败。末合法D12同时C4保持success优先；未完成H按原adapter要求time_limit和physical_truncated一致，保留原authority TIME_LIMIT及活动claim，不伪造release/ACK。

本次同一独立全流sink已写`attempt_01/evaluation_metrics.json`、`evaluation_tasks.csv`、`evaluation_decisions.csv`，metrics verified=true/errors[]。这些来自原始事件投影，不由runtime同名PASS自证。completed-task CSV为0字节，因为没有C；上表保留四任务的未完成状态。原raw-only metrics的resource状态仍UNKNOWN、episode_success=null；R/evaluation_closeout_attempt_01_01.json另以小文件join关联原资源事实，join_errors/missing_evidence为空，joined_episode_success=false，未改写原metrics。R/evaluation_actual_path_scope_attempt_01.json另明确全attempt轨迹UNKNOWN/null与accepted-prefix范围，两个补充均未再次读取raw。

| 本次独立指标 | 值 | 范围 |
|---|---:|---|
| distinct task C / delivery / 两类retire / artifact / ACK | 全0 | 正常完成闭环未建立 |
| Tobs | 6.291666994802654 s | accepted business interval755，source c2…c757 |
| makespan / last C / delivery / retire / ACK time | null | right_censored=true |
| H_eval / AUC_H | 105.80000551789999 s / null | 未观察未来，`UNKNOWN_UNOBSERVED_FUTURE`，不补零尾或成功尾 |
| observed area / prefix AUC | 0 s / 0 | 观测窗C(t)=0 |
| policy cost r0/r1 | 0.7356862425804138 / 0.33620768785476685 m | 仅首次decision-valid新任务 |
| accepted-prefix AGV r0/r1 translation | 0.32172018570617994 / 0.2901073882893097 m | c2…757各756source/755连续segment；不是全attempt或到达目标距离 |
| accepted-prefix AGV r0/r1 absolute yaw | 0.09191867621979567 / 0.19340227589886705 rad | 与m分别记录，不混加 |
| whole-attempt actual translation/yaw | null / UNKNOWN | `FINAL_SOURCE_NOT_ACCEPTED`：最后c758 source未获接受，不补末段或以计划值代填 |
| MOVE phase r0/r1 | 各6.291666994802654 s | 755interval；未进入OBSERVE/POSITION/CAPTURE/OFF/IDLE |
| OPEN / 有效决策窗口/行 / solver调用 | 63 / 1 / 2 / 1 | 其余forced continuation共124行 |
| raw/effective冲突、resolver拒绝、有候选NO_CLAIM | 全0 | 本次没有实际proposal冲突 |
| solver wall / process CPU / calling-thread CPU | 0.000344 / 0 / 0 s | 短调用零CPU差值可能为时钟分辨率，不证明计算成本0 |
| request局部wall/outer/source_ticks | 两机均null | 两个start无matching end，`MISSING_MATCHING_END`；不由tick反推 |

需要区分三种interval口径：physics measurement_completed=756含c758失败采样对应的最后实际推进；bridge已接受interval=755=62完整D12×12+末块11；metrics.lifecycle_counts.business_intervals=744仅统计完整D12归约，不是全部实际推进。actual里程/phase采用c2…757的756份source、755条相邻差，排除c758失败区间。原metrics标签`OBSERVED_COMPLETE_SOURCE_WINDOW`仅表示这段已接受观测窗连续；whole-attempt量必须UNKNOWN/null，不能把该标签解释为覆盖至physical end c758。consistency.errors为空支持内部投影一致，不消除执行首错或补齐末相邻段。

## 定向 CPU、失败与恢复

以下按单次报告列出，重复方法不累加宣传为新覆盖。CPU使用正式Python实现，native/plant/frame/time按测试明确synthetic；没有Kit/PhysX/CUDA App、actor/critic/optimizer或神经网络forward。纯FK/DLS与必要Torch CPU业务计算不等于训练。

| 记录（R 下） | 结果 | methods / subtests | 关键范围 |
|---|---|---:|---|
| scenario_cpu_01 | PASS | 4 / 未单列 | 26正式route编译、输入身份/拒绝，52.626s。 |
| scenario_consumers_cpu_01 | PASS | 6 / 未单列 | 新scene/native/cost/numeric与三个旧默认，JSON3.916s。 |
| requests_cpu_requestsfinal01 | PASS | 6 / 4 | 当前Camera/control，21.629s；替代同范围camera02/control03的当前版本引用。 |
| requests_cpu_requestbudget02 | PASS | 2 / 7 | getter与Camera调用前个体/团队cap，旧默认保持，0.371s。 |
| cpu_metricfinal01 | PASS | 23 / 7 | 当前reducer/provider/stream，1.063s；与旧evaluation01/stream01重复部分不累计。 |
| requests_cpu_evaluationbridge01 | **整体FAIL** | 5 / 0 | 其中random、fresh importer、最后合法D12 C4方法已通过；另两项失败保留。 |
| requests_cpu_evaluationbridge02 | PASS | 2 / 0 | 修复后H未完成截断、1/3链缺artifact保留C，15.017s。 |
| requests_cpu_evaluationfinal01 | PASS | 6 / 4 | 预算计数、random/1:3/fresh entry/旧业务链/transport错误。 |
| requests_cpu_evaluationids01 | PASS | 1 / 3 | 已结束块Python id可复用，错误ordinal/domain/同块Ak拒绝，0.347s。 |
| cpu_rootfinal02 | PASS | 5 / 5 | 新入口/profile/监督、scope、fresh import、失败分类、CPU记录适配，1.985s。 |
| cpu_rootfinal03 | PASS | 5 / 5 | terminal日志修复后当前入口定向复核，1.984s；与rootfinal02重复，不累加。 |
| cpu_rootcompat01 | PASS | 4 / 4 | 原子source引用、旧汇总/handoff额度、held退出持久化。 |
| cpu_oldentry01 | PASS | 1 / 0 | 旧分区实际主服务async C/reclaim/idle/terminal，synthetic设备，6.859s。 |
| evaluation_closeout_join_cpu_01 | PASS | 3 / 未单列 | success/null/failure与C保存的small-file join端口；0.0006204s，不是native资源证据。 |
| runtime_integration_cpu_01 | FAIL_BEFORE_TEST_IMPORT | 0 | Q导入DEFAULT_URDF位置错误，无执行。 |
| runtime_integration_cpu_02 | FAIL | 1 / 未单列 | 98 common source / 8 D12、C0后reviewer误拒绝Python id复用；数值prefix有效。 |
| runtime_integration_cpu_03 | **整体FAIL** | 1 / 未单列 | 4614.650s；8798source/8796业务interval、733D12、四C/交付/退役/PNG/唯一ACK；完整numeric verified=true，但末日志owner错误。 |
| requests_cpu_terminalseam01 | FAIL | 1 / 0 | 25.991s；合成Camera辅助端口与main使用的outer逆序，原guard正确拒绝，只修Q。 |
| requests_cpu_terminalseam02 | FAIL | 1 / 0 | 37.320s；Q的DeclaredCompletedSession未提供summary所需command_limit，只修Q。 |
| requests_cpu_terminalseam03 | PASS | 1 / 0 | 36.997s；50source/48interval/4D12，实际main/Camera/authority与metrics终端收口，控制/完成端口synthetic；不是长数值链重跑。 |

新预算Q将counter明确注入limit−1，仅执行最后允许调用和下一次拒绝；不是运行96160 getters或4800 OFF前缀。各getter旧计数源与source/readback实际调用相连，Camera重复outer不增读/机会。三种Camera cap case为r0/r1/team；四个getter case为两robot×两kind。

保留的失败及处理：camera01的3个错误来自scenario/ordinal元信息未进入原`_request_ids`白名单，正式补明确字段而保留身份比较；control01缺synthetic getter初值，control02在首proposal后重新取source触发原一致性保护，均只修Q；requestbudget01导入顺序触发旧测试Torch barrier，调整CPU bootstrap顺序；evaluationbridge01未完成H仅设置time_limit导致原adapter映射不完整，修正为与physical_truncated一致；该次另一方法错误要求未保存PNG的CPU链全metrics成功，改Q预期保留C与artifact缺失，未伪造文件。

CPU02的reviewer错误是要求相邻已结束块window/Ak的Python `id`不同；对象释放后id允许复用，这不是原物理守卫。修复只移除跨寿命id不复用要求，保留当前对象合法、同domain、连续block ordinal、同块Ak、begin/end和D12 source顺序；ids01含正例及三种拒绝反例。旧FAIL不改写。

CPU03采用原random seed17，不改变真实nearest入口；解析plant按前carrier packet更新，q保持明示qnom。USD读IO、帧与时钟synthetic；生产controller/FSM/authority及guard仍执行。copied in-memory journal逐事件送numeric/business/metrics sink，但明确没有durability/full raw认证声称。另一次20-step cProfile仅定位CPU开销，不计业务PASS或新App。

长CPU03实际软件分配r0 `[1]`、r1 `[0,3,2]`，business origin=2。C source为t1/r0 c2342、t0/r1 c3794、t3/r1 c7262、t2/r1 c8798；应从这些source时间减origin计算，不能用receipt generation或名义73.5 s代填。完整numeric sink有8798source、两机各8798 source checks、17594 common geometry、各自pending=None；getter/position/velocity/commit/feedback数值链重算一致，third_mobile_request_exercised=true。四C/四逐binding交付/四退役/四PNG与唯一ACK已发生，不因末错误撤销。

该次首错发生在`m2_main_service`最终事件参数求值：`native_clock()`→`_guard()`，owner已正常释放，抛`ReferenceFailure: Native operation lacks the current sequential legacy owner`；不是纯Python `session.stop()`引发。source c8798、pre=post、pending=0。正式修复只将该事件clock改为`list(self.slots[0].sample['clock'])`并加用途注释，使用已复制同boundary source；未加native读取、owner/反馈/physics，也未放宽守卫。CPU03原JSON仍整体FAIL，business.verified=false、failed_runtime=true；metrics.finish未调用、metrics.result=null，不补发旧最终metrics。

R/terminal_clock_repair_01.json/.diff证明完整源码差异仅该注释与表达式：CPU03 runtime SHA=`0f0b8d46c4328b6afe71b0ba99bdc7958352f4353263d89a70b1d513588620a0`，当前/短seam03 SHA=`661069a5f23be18a54f912477d1d8ed1fce4904a07699c874b7b24cd2f118c58`。在内存逆替换后全文SHA与CPU03 before/after匹配，未伪造历史文件或修改原结果。

修复后的短seam03是新的独立CPU检查：50source/48business=4D12，调用实际main/bridge/Camera/authority、1/3 binding及terminal停写，下一update推进数0；business与metrics verified=true、consistency errors=[]，另存四PNG、evaluation_metrics.json/tasks.csv/decisions.csv。控制与completion端口明确为synthetic，full_numeric_rollout=false、full_raw_authenticated_review=false；不能与CPU03拼接宣传为8798全链重新PASS，自动metrics schema的evidence标签也不把synthetic journal变成native鉴权流。该短seam证明修复点及终端投影，在已有长链事实之上避免无关全长重跑。

## 已执行命令与真实运行启动

工作目录始终 `E:\Project\IsaacLab_HARL`。以下为已执行定向检查的完整可复现命令，结果使用exclusive文件名，不覆盖前次：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/run_requests_cpu.py requestsfinal01 test_cr12_shared_requests_camera test_cr12_shared_requests_control
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/run_requests_cpu.py requestbudget02 test_cr12_shared_request_budgets
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/run_cpu.py rootfinal02 test_cr12_shared_entry
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/run_cpu.py metricfinal01 test_cr12_shared_evaluation_metrics test_cr12_shared_evaluation_provider test_cr12_shared_evaluation_stream
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/build_preflight.py cpu_rootfinal02.json cpu_metricfinal01.json requests_cpu_requestsfinal01.json requests_cpu_evaluationids01.json --label draft01
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B source/isaaclab_tasks/test/test_cr12_shared_runtime_integration.py logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/runtime_integration_cpu_03.json *> logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/runtime_integration_cpu_03.txt
```

draft01首次校验遇到旧`repository_path`拒绝previous_evidence中的AgentRead报告；builder只过滤该CPU-source列表中的文档，9项设计/后端引用仍独立绑定，之后校验通过。draft步骤没有prepare/attempt/App。之后final01明确绑定2份当前结果与12份prior记录，保留源差异及CPU03 FAIL；正式prepare返回`prepared=true/process_created=false`，随后实际launcher启动并完成本次运行/复核：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_shared_evaluation.py --run-group E:/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_shared_task_evaluation --attempt 1 --prepare --preflight-input logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/preflight_input_final01.json
& 'logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/launch_owned_attempt.ps1' -Attempt 1
```

launcher使用Hidden窗口并持有Conda PID/creation identity及WaitForExit结果；App所属身份仍由原supervisor记录。actual命令完整argv位于`attempt_01/command.json`：固定环境内Python以`-u -X utf8 -B`运行`E/run_cr12_shared_evaluation.py`，case/run-role=`TASK_STATION_PLANAR_MOTION`、`--device cpu --enable_cameras --info --mobile-startup-diagnostics`，preflight/output为本次attempt，Kit仅使用本attempt private_config。以下是该文件记录的实际入口命令，供完整核查：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' 'C:/isaacenvs/isaac45_harl/python.exe' -u -X utf8 -B scripts/environments/run_cr12_shared_evaluation.py --output-dir E:/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_shared_task_evaluation/attempt_01 --preflight E:/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_shared_task_evaluation/attempt_01/preflight.json --case-id TASK_STATION_PLANAR_MOTION --device cpu --enable_cameras --info --mobile-startup-diagnostics '--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_shared_task_evaluation/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false --/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true' --run-role TASK_STATION_PLANAR_MOTION
```

## 新额度、INDEPENDENT_INCREMENTAL_REVIEW、RESOURCE_CLOSEOUT 与 PHYSICAL_STOP

| 口径 | 本轮冻结额度 | 当前native消耗/结果 |
|---|---|---|
| owned尝试 / 累计 | ≤2；单次11500 s，累计23000 s | 1/2、419.859 s；剩余数值22580.141 s但无恢复资格 |
| constructor / stopped Stage | 180 s；120 s / 120 outer | constructor20.063 s；Stage14.281 s/11 outer |
| Camera初始化 | 每机30 s / 120机会，总60 s / 240 | 两台initialize已完成，精确阶段耗时见事件/预算复核；非预算首错 |
| PLAY / closing | 11000 s / 17740 outer；closing60 s含owned内 | entry PLAY378.047 s/758 outer；closing4.875 s/entry1 outer |
| request ordinal0/1/2 | 各4500 s，局部/全局先到者生效 | 两机只ordinal0；无匹配end，局部精确wall=null；无超时 |
| position/capture/OFF/tail | 960 feedback；600tick/60 s；240tick/30 s；tail含末反馈≤12interval/10 s | 均未进入 |
| ordinary / post-position outer | ordinary1800tick；1200 outer/request | 0（未进入arm/post-position） |
| init / business / D12 | 4；12696；1058 | init2；physical measurement756；accepted business755；62完整D12+partial11 |
| source / rows / physics | 12700共同source/scene；25400两机行；12704总physics含drain≤4 | capture/scene尝试758、paired native样本1516；accepted757共同边界；physics758=2+756+0，pending0 |
| requests / continuation | 每机[2,3] / [1,2]；耦合总requests4、continuations2 | requests[1,1]，continuation[0,0] |
| carrier | 每机[5887,7157]，耦合8737；每段first3035/later2854 | 提交/返回[756,756]合计1512，合格消费[755,755]；两段均未完成 |
| 每类joint setter/commit/feedback | 每机[10999,11673]，包含transport/hold/idle | [0,0]，arm sessions均null |
| 每kind target getter | 每机[23703,24377]；两kind×两机总96160 | 每机每类757，总3028，全部为原source读取；postwrite0 |
| Camera query/OFF读/机会 | 各每机[2400,3600]，每类耦合4800 | business query/OFF monitor/opportunity均[0,0]；固定初始化/关闭检查另计 |
| devices / requests / terminal | products/init/release各2；四ON/RGBA/OFF/delivery/两类retire；唯一ACK/rebuild | products/init/release各2；ON/RGBA/C/delivery/两类retire/ACK/rebuild0 |

TRANSPORT_JOINT_HOLD/IDLE不塞ordinary1800，但计入全局physics、lifetime命令和wall。个体最大值不能机械相加成总额。局部scope和目标读回沿既有操作取证，没有新原生polling权限。规划、握手和运行内保存计wall，owner释放1 s合同不扩大。

本次先把held-handle资源/账本/退出事实写入attempt_end，再对raw一次完整增量解码。原transport、owner/handoff、numeric/source/control/route/common geometry、business/Camera与metrics共享遍历；94374行、396782684字节，decode_passes=1，原始文件SHA256=`19055c6d7b6b92fc4c8ab7346d07fdf90e0d444032d291bc08790c12ede975e4`来自该遍历，未另读raw求hash。transport integrity/semantic verified=true、errors[]，总体review verified=true但complete=false，明确是PREFIX_ONLY，不是四任务通过。

单遍review耗时162.640 s；总离线postprocess166.360 s。RSS起始401641472字节、每256行采样峰值417902592、增长16261120，OS process peak_wset421707776；transport最多驻留1个解码行，保留65个checkpoint/81种event名。不是严格常数内存证明；最大单行编码1437388字节。没有复制全流中间JSON或以抽样替代完整复核。完整遍历只有一次；运行中有界尾读以及收口后针对c758的一次4 MiB尾部定位另行记录，不冒称raw总共只读一次。定位读取当前文件字节范围[392588380,396782684)，之后仅使用摘取小文件计算，不第二遍遍历全流。旧约1.879 GB raw只stat保护，内容读取0；9.819 GB设计估计未用作通过门。

review/metrics异常保留partial和已确认C，允许在raw充分时离线另写修复结果；不因此再采集物理。资源结果需区分core退出观察、supervisor退出、app.close调用/返回、所属身份/真实exitcode/force/残留；PID消失不补0。最终Camera释放、C4、无pending和进程退出均不等于独立物理安全停止；无新停止证据保持STOP_UNCONFIRMED，不补回零/刹车/清速度改变标签。

本次原监督给出`resource_closeout_pass=true`、`CORE_NATURAL_EXIT_PASS`、`AUXILIARY_NATURAL_EXIT`、`OWNED_REMAINDER_ZERO`。实际41个所属身份（CORE9、AUXILIARY30、UNKNOWN2）均held-handle观察exit0；无force requested/termination、无remaining、无timeout。target PID33712与内部Conda PID31332 exit0；`app.close`调用已观察，但返回为`NOT_OBSERVED`，不能补成returned=true。simulation stop请求/返回/STOPPED事件均观察到，仍不等于独立物理停止。

外层launcher PID34564实际exit1，观察于2026-11-04 16:57:51.5834452+08:00，总589.1732993 s包含offline review；不把它写成内部target退出码或owned计费用量。监督最终`MILESTONE_STOP`、reason=`valid_physical_or_business_result`、advance_allowed=false、engineering_recovery_eligible=false、constructor_recovery_eligible=false。这是有效原source保护停止，资源PASS没有把执行结果变成PASS，也没有给予App2资格。物理停止保持`STOP_UNCONFIRMED`。

## 保护范围与交付收口

R/protection_final01.json 的最终directed检查PASS：244项既有直接输入，授权源码和导航变化单列，protected输入变更/缺失为空，HEAD/index不变；三份历史raw只stat，长度与mtime不变，内容读取字节0。安装文件、资产、真实用户配置、旧报告/PNG/metadata/账本保留；已有dirty/untracked不清理，不stage/commit、不改AGENTS。R/protection_resume01.json保留为恢复时检查，未覆盖改写。

TASK_PROGRESS仅前置本轮交接，原正文按字节完整保留；修改前已写[字节归档](TASK_PROGRESS_ARCHIVE_BEFORE_CR12_SHARED_TASK_EVALUATION_RUNTIME_20261104.md)，SHA256=`5195746aeac937c5046635461ee1563b06a36096e6a645de8893754bc3b978b5`。REPORT_INDEX仅更新日期和CR12当前主题导航，旧分区后端及历史入口保持。R/navigation_update_01.json记录archive_byte_exact与prior_body_retained_byte_exact均true。最终文档和冻结输入复核见R/documentation_closeout_01.json。

本轮实施、有界运行、独立复核、指标/资源关联、报告与导航收口后停止，不启动App2。后续source分歧研究或新实验需要新的明确任务，不自行扩大范围。CPU03与短seam各自结果保持，历史报告/失败/UNKNOWN不回写；当前结果仍待用户/GPT审阅。

## 辅助证据对应

| 结论/检查项 | 文件位置 | 关键字段 | 用途与限制 |
|---|---|---|---|
| 已审设计与输入 | [设计主报告](../../202610/20261030/CR12_SHARED_TASK_SCENARIO_AND_EVALUATION_ENTRY_PLAN.md)、[冻结原输入](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/shared_fixture.json) | scenario、完整矩阵hash、budget02 | 设计/CPU，不代替本轮native。 |
| 正式scenario/路线 | [scenario_cpu_01.json](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/scenario_cpu_01.json)、[consumers](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/scenario_consumers_cpu_01.json) | formal_routes、source_sha256、numeric_prefix | 26正式编译及消费者；只有after hash。 |
| 当前第三请求/Camera | [requestsfinal01](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/requests_cpu_requestsfinal01.json)、[budget02](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/requests_cpu_requestbudget02.json) | generation3630、custody、lifecycle、counter边界 | 真实软件/synthetic设备，非native。 |
| 当前metrics/provider/stream | [metricfinal01](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/cpu_metricfinal01.json)、[ids01](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/requests_cpu_evaluationids01.json) | oracle、errors、source hashes | 手算/部分流/反例，不证明实际episode。 |
| 新入口/旧默认 | [rootfinal03](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/cpu_rootfinal03.json)、[oldentry01](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/cpu_oldentry01.json) | methods、evidence、versions | 当前入口与原版本旧主服务直接CPU，版本边界见preflight。 |
| 长runtime CPU与短终端回归 | [runtime03原FAIL](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/runtime_integration_cpu_03.json)、[terminalseam03](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/requests_cpu_terminalseam03.json)、[历史CPU02失败](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/runtime_integration_cpu_02.json) | numeric complete、C/ACK、末owner错误；独立短seam finalization | 不将两次不同检查拼为长链重跑PASS。 |
| 正式运行输入 | [final01](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/preflight_input_final01.json)、[attempt preflight](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/attempt_01/preflight.json) | direct162、current2/prior12、版本差异、references | 已freeze/prepare/launch；draft01仍保留。 |
| 保护与导航 | [protection_final01](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/protection_final01.json)、[navigation_update_01](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/navigation_update_01.json)、[documentation_closeout_01](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/documentation_closeout_01.json) | protected_input_changes、raw_stat_only、HEAD/index、归档与链接 | 最终定向保护；原正文按字节保留，旧raw内容读取0。 |
| 实际App与首错 | [result.json](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/attempt_01/result.json)、[command.json](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/attempt_01/command.json) | runtime.first_failure、physics、业务计数、actual argv | c758原source失败前缀，0/4 C；不重跑筛成功。 |
| 首错分量离线定位 | [failure_source_localization_01](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/failure_source_localization_01.json)、[bounded tail extraction](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/failure_source_tail_01.json)、[CPU helper](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/localize_failure_source_01.py) | source/URDF绑定、原行byte/SHA、metric_trace、limits | r0实际线速度超原门的CPU重算定位；原native错误仍只记录generic文本，无第二遍全流。 |
| 独立全流与指标 | [m2_independent_review.json](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/attempt_01/m2_independent_review.json)、[evaluation_metrics.json](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/attempt_01/evaluation_metrics.json) | transport一次decode/SHA、complete=false、metrics source/ref/null | 记录和前缀verified，不表示完整业务成功。 |
| 任务与决策CSV | [evaluation_tasks.csv](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/attempt_01/evaluation_tasks.csv)、[evaluation_decisions.csv](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/attempt_01/evaluation_decisions.csv) | completed task行、OPEN/decision-valid/forced | C0使任务CSV为空；决策CSV保留63次OPEN，上方四任务表保留未完成状态。 |
| 末日志修复版本 | [terminal_clock_repair_01.json](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/terminal_clock_repair_01.json)、[exact diff](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/terminal_clock_repair_01.diff) | CPU03原全文SHA、当前SHA、逆替换一致性 | 只改日志时钟来源；不改变原CPU03 FAIL。 |
| 小文件closeout与轨迹范围 | [evaluation closeout join](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/evaluation_closeout_attempt_01_01.json)、[actual path scope](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/evaluation_actual_path_scope_attempt_01.json) | joined_episode_success=false、全attempt path=null、accepted c757/physical c758 | 保留原metrics和原始失败，不重复raw解码或补末段。 |
| 资源与退出 | [attempt_end.json](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/attempt_01/attempt_end.json)、[supervisor_result.json](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/attempt_01/supervisor_result.json)、[外层退出](../../../../../../../../logs/scan_assignment/20261030_cr12_shared_task_evaluation/repro/supervisor_01_exit.json) | owned419.859、41实际身份exit0、resource PASS、launcher exit1 | 先保存owned事实再review；STOP_UNCONFIRMED。 |

