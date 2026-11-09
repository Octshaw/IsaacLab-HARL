# CR12 当前执行链门控精简审计

日期：2026-11-05。SOURCE＋已有有效证据；仅审计，候选待人工审查。未修改生产代码、阈值、成功判定或执行合同，未新增测试、运行 App 或复验成功基线。

本轮形成 **9 个精简候选**：3 个有源码覆盖证明的重复实现，6 个仍需限定验证的可疑实现/处置。没有证据支持删除一整条独立保护约束。完整定位与逐项必要性说明仅保存在一个[明细表](CR12_EXECUTION_GATE_SIMPLIFICATION_DETAILS.csv)，不建立新框架。

## 范围与版本

正式入口为 `supervise_cr12_shared_speed_margin.py → run_cr12_shared_speed_margin.main/run_shared → run_multi_robot_baseline → run_cr12_carrier_transfer.run_candidate`。当前配置为 `cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2`，规划 `active_consumption_linear_margin_v1`，收口 `failed_closeout_v1`，显式 watchdog `fixed_5s_active_scope_v1`。沿当前 M2 分支审查 original outer/legacy callback、双机器人 source/planar/arm、lifecycle bridge/Camera、失败收口和 owned-process 回收；未将其他 profile、历史入口、SDK 内部或离线最终验收器算作当前业务门控。

当前 M2 `run_candidate` 经 `advance_original_outer_update` 调用 main service；同文件非 M2 分支直接调用 `after_outer_update` 不构成第二个当前入口。实现继承链上的必要 source/owner/STOPPED 分支纳入，当前不可达的旧 parking helper 不纳入。

与[最近成功运行报告](CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md)的执行快照相比，当前差异是 `_cr12_role_aware_closeout.py`、`supervise_cr12_carrier_poisson_reference.py` 及对应 Q 中已完成的 helper grace 窄修补：全部非 AUX 零退出及 sealed stop 后起计，已有 CPU 支持、未 native 复验。当前 19 项源/Q 绑定与该报告交付时的 current binding 一致。旧退休 Camera deadline、先诊断后锁存、seal 前缀以及 helper grace 提前消耗问题均不重复列为当前缺陷。

已有运行完成 4C、4delivery、两类退役各4、4PNG、ACK1；6685 次 READY 等待最大 0.922 秒，资源 PASS、40 身份自然 exit0、force0。它支持原路径能够完成，不证明下面候选已误阻断，也不证明删除安全。本轮未重读完整 raw 或重新验收；物理停止仍是原记录的 `STOP_UNCONFIRMED`。

## 计数及保留语义

| 口径 | 数量 |
|---|---:|
| 明确覆盖的源码条件/复合校验检查点，按文件＋行去重 | **377** |
| 其中执行门控及状态迁移检查点 | 330 |
| 执行相关但必要性待定的检查点 | 5 |
| 普通输入校验检查点 | 29 |
| 非阻断诊断检查点 | 13 |
| 归并后的逻辑门控/状态约束，含待定 | **115** |
| A：核心安全或执行正确性 | **79** |
| B：必要状态转换 | **25** |
| C：可疑附加、过严或处置不当 | **9** |
| D：可删除/降级的独立逻辑门控 | **0** |
| 待定，不强行归类 | **2** |

明细覆盖40个文件。检查点是人工确认的条件位置或复合校验调用，不是全仓 `if` 数、每项指标展开数或每帧次数；共享校验入口只计一次。同一语义的不同对象、阶段、有效期和处置仍在明细中保留，不能跨 native getter、owner 变化或不同 deadline 合并。115 中包含89个已分类硬门控组、24个正常状态迁移组和2个待定组。

**实现与约束分层计数**：另外标注7个附属实现候选（C4、D3），均附着于保留的约束，不重复增加115。下文的“D实现”指同一约束的重复计算/拒绝点可合并，不表示撤掉A类语义。普通输入10组、诊断8组、离线验收1组、合同调用关系观察1组也不加入115；明细总142行不可直接当门控总数。

A类简要保留理由：当前样本/身份/时钟、实际 owner 和写入权限、关节/速度/几何约束、命令提交与反馈、C/custody/receipt 真值、请求隔离及有界执行/合法回收，分别阻止过期源写入、并发写入、实际越界、错误归属、伪完成或无界占用。行政预算归为执行合同，不冒称实时物理安全上界。B类保护 OPEN/claim→route→arm→ON/OFF→C/delivery/retire→D12/ACK 以及 owner 释放/停止的顺序；未满足通常应继续原状态，而非新增全局失败。A/B分类只保留保护目的，不免除其重复实现、参数及适用范围审查。

业务阶段的模型加速度超限目前按 `RECORD_MODEL_BUDGET_EVENT` 记录；初始化阶段的硬拒绝、缺 scope/sink 的合同错误分别处理。未把业务诊断误算成新的加速度硬门。离线独立复核也不作为删除运行时检查的替代机制。

## 优先人工审查的9个候选

排序综合实际阻断影响、覆盖证据与局部修改风险；不补足10项。下列源码路径均相对仓库根目录，完整函数/调用路径在明细同ID行中。

| 顺序／类别／ID | 代码位置、实际效果 | 具体覆盖证据、建议及删除风险 | 证据状态／后续最小验证问题 |
|---|---|---|---|
| **1 · D实现 · M31** | `_cr12_multi_robot_runtime.py`，`MultiRobotRuntime._source_checks:652`。carrier/root 安装误差超过0.0005m或0.001rad立即失败。 | 同一 copied sample 紧接进入 `validate_slot_source → source_pose_metrics:345`，以相同两pose、公式和阈值拒绝，runtime:660在任何新target前消费结果。可复用一次安装误差计算，保留M01。两处首错类别不同，直接删会改变 `MOUNTED_GEOMETRY_FAILURE` 的呈现；不是删除安装保护。 | **同样本覆盖证据足够支持合并候选**。实施前只需确认首错类别/详情/顺序兼容；低物理风险，日志合同风险需处理。 |
| **2 · D实现 · M32** | 同文件 `_source_checks:650`。ARM 每次先检查实际q/dq，随后 capture 再查一次。 | `capture_arm_targets:265 → check_arm → ArmPositioningSession._check_live:156` 在native getter前调用同一只读 `controller.check_actual`，无新增写入缝隙。可删即时额外调用或集中复用，保留M11及getter后的有效期检查。不能删掉整条actual保护。 | **源码足够证明即时重复**。需确认numeric与context错误同时出现时的首错顺序；低物理风险、错误兼容风险。 |
| **3 · D实现 · M33** | `_cr12_multi_robot_control.py`，`validate_slot_source:45,49`。路线阶段外层先算pose/pair，再在 `planar.response_metrics:769,787` 重算并投影失败。 | route分支传入相同previous/sample、policy和scope，pure reducers可计算一次并复用。保留源一致性、FD/速度/增量及route witness；无route分支仍需原检查。未测得实际节时，不归因任何历史watchdog。 | **源码足够支持route-only计算复用**。需验证route/非route两分支输出结构、失败列表和首错不变；风险是错误分支删除或复用不同有效期结果。 |
| **4 · C · LC-C02** | runtime `MultiRobotRuntime.callback:730`。首路线到count后仍等120个physics区间才 `needs_arm`，续请求到count即转交；源码确定增加约1秒延迟。 | `_begin_arm → adapter.begin_arm:84 → ArmPositioningSession.__init__:70` 的M2消费者核验当前边界/passive/source，未另外消费完整120行窗口。建议审查能否由现有当前consumer readiness承担转交，保留真实settling需求。不能因“无窗口消费者”推断物理余量无效。 | **需验证**。现有成功保留120；最小问题是更早转交时现有passive/geometry/hold是否仍满足，是否仍按原标准完成。直接删窗有settling风险。 |
| **5 · C · M28** | `_cr12_pose_control.py`，`PoseMonitor.observe:623,640`。参考误差>3cm/5°连续12步，或final阶段完整1秒rho>1且下降不足10%，锁存DIVERGENCE/NO_PROGRESS。 | 实际关节/速度/几何/source、最终稳定窗口和8秒上限另行保留。安全但非单调或先慢后快的轨迹可能在最终到位前被早停；未证明当前场景实到。建议审查收敛诊断能否在原8秒内仅观测/等待。 | **需验证**。最小问题是能否构造满足全部实际硬约束且8秒内稳定、却触发早停的有效序列。删除风险是增加无效控制时间/资源占用，不能称零风险。 |
| **6 · C · CL-C01** | runtime `MultiRobotRuntime.cleanup_context_eligible:407`。`failed_closeout_partial` 一旦存在，后续合法清理资格永久否决。 | partial可因早期owner/lock暂不可取在deadline前产生；同函数仍独立查当前main、owner idle、STOPPED、callback返回及原deadline。建议仅在证实可达时，把证据不完整与当前清理权限分开；不改seal、不续deadline。 | **需验证，风险较高**。尚缺晚owner释放后、原deadline内、真实原main/SDK允许清理点的证据。Python idle不等于SDK派发已退，不可直接删除。 |
| **7 · C · M17** | `_cr12_task_station_planar_contract.py`，`compile_trajectory:597`、`response_metrics:807`。中央4目标邻域要求carrier/AGV的FD及native线性投影≥0.03m/s、signed world-z角速度≥0.02rad/s，不足会拒绝/失败。 | 这是机制可辨识的正运动下界；packet消费、FD残差、endpoint和实际速度上界保护不同事实，并非完全覆盖。建议审查该实验见证是否仍需每任务硬执行，可能降为观测；实际速度上界保留。 | **需验证及合同审查**。需出现原成功/安全判据全满足、仅witness不满足的当前合法序列。现有固定路线无已证实误拒；直接降级会削弱既有机制证据。 |
| **8 · C · RT14** | runtime `_wait_for_original_owner:1057–1059`、`after_outer_update:1072–1074`。统一handoff READY后仍可能按重新计算的timeout等Event，随后才检查first_failure。 | 当前M2唯一caller为handoff `finish:213`。无竞争时立即返回；中间同步IO窗口若出现新owner/lock，可能产生第二等待，但实际合法可达/延迟未证明。建议审查只消费原outer固定deadline，同时保留当前owner资格复核。 | **需交错证据**。需回答第二等待是否能使合法路径推进、是否重复消耗预算。不能把上游READY当永久有效，也不能直接删owner保护；未声称实测双5秒。 |
| **9 · A内C实现 · LC-C01** | runtime `_begin_block:778–779 → MultiRobotLifecycleBridge.begin_block:226–228`。`source_valid/motion_ready/hold_verified` 三项均由同一个 `s.source_valid` 填充，后端逐项要求全真。 | 当前调用下别名不增加合法拒绝集合，却重复准入语义。建议合并当前source名称/检查，保留独立budget/pending及当前sample；不得把别名包装成完整停车或arm-ready证明。 | **别名已证实，删除仍需验证调用边界**。确认所有直接调用者是否赋予独立含义；最小合法/非法facts检查即可回答接口兼容，暂非D。 |

以上位置前缀均为 `scripts/environments/`。每候选完整的合同、删除后路径、其他覆盖、误阻断依据、处置和风险见CSV；“可能误阻断”均非本轮native事实。前三项证据支持的是局部去重设计，不等于已实施、已测试或批准删除。

## 待定与停止点

两项实际门控暂不归A/B/C/D：`CL-U01`要求已返回的STOPPED callback本身也在main执行，其独立SDK必要性未确定；`LC-U01`在新请求preclaim/bind时遇到旧callback/op忙或revision变化即拒绝，是否可在原预算内重新取得proof并等待，尚缺可达交错证据。两者都保留，不能用过去retire或Python idle取代当前资格。

另有一项不计数的调用关系观察M36：当前M2数值链未调用旧 `parking_metrics/active_response_metrics`，因此不虚构旧低速或121窗口仍在阻断。其合同含义与当前consumer的对应关系未完全证明，不在本轮扩展重设计。

本轮只新增本报告、计数明细及最小交接导航；没有生产/配置/Q修改，没有运行测试、App、native或raw重验，没有Git写操作。已形成最小候选，**停止于人工审查，不自动实施或增加验证阶段**。
