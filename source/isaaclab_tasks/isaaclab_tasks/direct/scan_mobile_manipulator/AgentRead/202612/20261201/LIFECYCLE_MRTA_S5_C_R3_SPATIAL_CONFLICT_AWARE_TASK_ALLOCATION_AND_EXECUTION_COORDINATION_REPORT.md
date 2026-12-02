# S5-C-R3 · 空间冲突感知的动态任务分配与执行协调

2026-12-01。E1，Actual M3/N50，bounded capacity M10/N300。分类为 **R1 已知 Station 冲突在 CPU 上已前移至 Claim 前解决。静止首运等待已接入。独立主动腾位仍缺失。Native 学习待验证**。本报告交 GPT 独立审阅。

## A. 实施结论和证据范围

| 项目 | 本轮结论 | 决定结论的证据 |
|---|---|---|
| 任务分配集成 | 已接入普通 bounded 训练的实际入口 | 每个 sampled episode 以当次任务映射和 composed team 建立 Station 几何。Actor、Resolver、Authority 和执行 adapter 共用 OPEN |
| 动态空间 Mask | CPU 已验证临时屏蔽、恢复和 forced 行语义 | 初始三机分别可选 28/37/49。接纳两台后 r1 仍可选 16 项。Complete 后实际占位继续屏蔽 |
| Pre-Claim 仲裁 | CPU 已拦截 R1 的已知终点互斥，并保留并行 | 原提案 `[12,37,16]` 产生 `[12,-1,16]`。独立兼容三提案可在一次事务中全部接纳 |
| 学习一致性 | 真实随机 Actor 和 Collector 的 CPU 事务通过 | r1 下一 OPEN 自主选择 local 9。旧提案、旧 mask、logprob 及 Actor 有效行均可追溯 |
| 等待与腾位 | 实现未绑定等待、已绑定静止首运等待及可确认的无腾位能力诊断。主动腾位未实施 | 原 binding 可跨两个 D12 等待并从 packet 0 起步。任务退役后缺少独立 Carrier 写入与从扫描姿态安全离站的合同 |
| 下一次 Native | 建议独立审阅后授权一次原配置复测。U1、U8、物理净空与训练效果均待真实运行 | 本轮 Native App、实际 Physics、HAPPO optimization、checkpoint 全为 0 |

R2 状态采用本次已给出的 **S5-C-R2-GPT-REVIEW-PASS-CLOSED**。R1 的 149 个完整 D12、4 个 Native Actor 样本、4 次 Claim、1 次 Complete 和 1 次正奖励均属历史运行。R1 对碰撞细化和初始化的验证有效。Phase A、B、S2–S4、S5-A/B 的历史关闭结论保留。入场核对了 AgentRead 规范、两份导航、R1/R2 报告及 R2 诊断。Git 为 `main`，HEAD `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`，已有前序 S5 工作树修改，暂存区为空。[R2 主报告](../../202611/20261130/LIFECYCLE_MRTA_S5_C_R2_CONCURRENT_ROUTE_GEOMETRY_DIAGNOSIS_AND_EXECUTION_COORDINATION_ASSESSMENT_REPORT.md) · [R1 主报告](../../202611/20261130/LIFECYCLE_MRTA_S5_C_R1_COLLISION_REFINEMENT_INTEGRATION_REPAIR_AND_NATIVE_LEARNING_RETEST_REPORT.md)

## B. 从场景到 Claim 的生产路径

1. `SurfaceTrainingContract.build_spatial_allocation` 在实际 episode 装配中取当次 scenario 的 `legal_tasks`、`station` 和团队 composed collider。每条静态许可边缓存 AGV 三个刚性形状到达该 Station 时的世界 AABB，沿用正式各侧 0.002 m 的 margin 与负间隔判据。刚性占位是履行该站任务的必要条件。AABB 相交表示现有守卫不接受该组合，单凭此条件无法判定实体接触。
2. 每个 OPEN 从同一已观测团队时钟读取实际 body/Carrier 位姿和各机当前执行 binding。对尚未绑定的机器人，比较候选 Station 与各 peer 当前 10 个 collider 和 Carrier，以及已绑定 peer 的目标 Station。稀疏原因逐项带有 peer ID、`actual` 或 `accepted_station`。尚未选择的任务、仅相交的路线以及已清出的历史路径均没有预约。测得的机械臂位置进入本拍检查。未来定位、扫描、离站的扫掠空间仍由执行层核查。
3. `capture_learning_bundle` 将当拍布尔屏蔽封存至 physical evidence。决策 bundle 保存 `base_eligibility` 以及实际合法动作。容量层只处理原有索引转换、padding 与采样。Actor 按当拍合法分布提出一个动作。
4. `EventProposalAdapter.resolve` 在提交前先收齐该次 OPEN 的候选，按原 assignment cost 升序，完全同价时按原 robot ID 决胜。逐项检查与已接纳 proposal 的任务身份及 Station 空间关系，同任务与不同任务空间败方分别记录。低代价候选若已被另一 Station 拒绝，后面的同任务候选仍可竞争。相容的赢家合成原 Authority 的一次批量 Claim，随后各自建立真实 binding。代价排序是可复现的贪心仲裁，不保证最大接纳数或长期公平。
5. 真实 Carrier 路线依赖实测起步、当拍 peer disks、SCENE 与 admission，留在合法 Claim 后准备。前置 Station 检查直接复用已准备目标，避免为全部候选创建预执行任务。实际每拍仍经过原 AABB、margin、actual/midpoint/endpoint 混合检查、工件细化和反馈守卫。

下表中 `S/` 表示 `scripts/environments/`，`T/` 表示 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`。本轮文件归属按新增功能列示。同一工作树文件也可含前序阶段修改。

| 修改位置 | 具体职责 |
|---|---|
| `S/_cr12_spatial_allocation.py` | `CR12SpatialAllocation.snapshot/conflicts/occupied_by/parked_base_blockers` 分别处理当拍动态屏蔽、同槽 Station、首运复核、停驻刚性阻挡证据 |
| `S/_cr12_surface_contract.py`、`S/_cr12_multi_robot_runtime.py` | episode 工厂、正式等待入口、真实边界重试、无辅助运动时的原因记录与既有失败收口 |
| `S/_cr12_multi_robot_bridge.py`、`S/_cr12_lightweight_recording.py` | 当次 evidence/bundle 身份检查、每行基础与可选数、阻挡来源、败方所冲突赢家、原 OPEN 与等待事件留证 |
| `T/assignment_event_policy_evidence.py`、`T/assignment_event_policy_decision.py` | 可复制的当拍空间布尔量、实例 Station 查询、基础资格、DVM 和历史合法动作 |
| `T/assignment_event_proposal_adapter.py`、`T/assignment_event_runtime_facade.py` | 采样/仲裁使用同一次窗口，构造正式事务前的赢家集合 |
| `T/assignment_bounded_policy_actions.py`、`T/assignment_event_learned_route.py`、`T/assignment_harl_wrapper.py` | bounded 正常入口与现有替代 policy 调用方传递同份 geometry 证据。保持原采样/执行分离 |
| `S/run_cr12_native_bounded_training.py` | 将新几何及直接依赖的 policy 源文件纳入下一次运行的输入摘要 |

## C. 原始 R1 反例与可选空间

R2 在 Physics post 1797 定位到 r0 实际 × r1 下一参考中点。扩张 AABB 的 X 间隔为 −0.057774 mm。同一候选下 authored 凸包仍有 158.457 mm 分离轴间隔。真正影响调度的是两个目标 Station 中心仅距 0.203991 m，名义凸包有共同内部体积。两条单机路线分别可行，任一先到并持续留站都会阻挡另一车到站。这给出了在首个 OPEN 处理互斥的独立依据。

| 首个 OPEN | Base / 空间屏蔽 / 可选 | 原 local / global | 原代价 | 本次 CPU 重放的 effective |
|---|---:|---|---:|---|
| r0 | 28 / 0 / 28 | 12 / 88 | 4.311471 | Claim 12 |
| r1 | 37 / 0 / 37 | 37 / 52 | 5.234882 | 空间败方，保持未绑定 |
| r2 | 49 / 0 / 49 | 16 / 103 | 2.780799 | Claim 16 |

R1 原始首拍反馈和提案在 CPU 上重放。按代价先接纳 r2，再接纳 r0。r1 与 r0 的目标互斥。新跑的 CPU 随机 Actor 用同一种子恰好也得到这三个首拍动作，两种证据分别保留。两者均未增加 R1 的 Native 样本数。

首抽 50 项的三行**初始基础合法集**如下，均为 local ID。local/global 全映射随诊断 JSON 提供。

| 机器人 | 初始 Base |
|---|---|
| r0 | 0,4,7,8,10,11,12,13,14,15,16,17,18,20,25,27,28,30,33,34,36,37,39,40,41,42,45,47 |
| r1 | 0,2,4,7,8,9,10,11,12,13,14,15,16,17,18,20,21,25,27,28,30,31,32,33,34,36,37,39,40,41,42,43,44,45,47,48,49 |
| r2 | 0–47,49 |

保留相同实测位置，仅将 r0/12、r2/16 更新为已接纳任务。r1 的两项已被领取，Base 从 37 变为 35。以下 19 项受 r0 的 `accepted_station` 暂时屏蔽，分别为 `0,8,10,14,15,17,18,20,21,25,27,30,31,32,36,37,41,44,49`。剩余 **16/35（45.7%）** 可选，local 为 `2,4,7,9,11,13,28,33,34,39,40,42,43,45,47,48`，依次对应 global `101,93,91,43,20,35,57,94,29,126,69,118,11,46,47,85`。其中 15 个也有其他机器人的静态主方案，local 48 为 r1 独有。该快照上这 16 个目标均通过已知 Station/实际占位筛查。完整并行轨迹尚需按所选任务准备。

随机 Actor 在下一 OPEN 自主选择 **local 9/global 43**，有效分配成为 `[12,9,16]`。针对这次实际重选，另用 R1 step 2 实测起点、原 planner 与 12 区间延迟复算。其绕行主方案长 11.608 m，编译 3,778 个目标包。对照 3,790 个条件时刻，每个时刻每对车检查 121 个形状对，零拒绝。r0/r1、r0/r2、r1/r2 的最小间隔依次为 **+2.034 m、+1.432 m、+0.323 m**。r2 历史上后来也选 local 9，新分配下该段只能作为占位参考。

另以剩余集中原代价最低的 **local 33/global 94** 作代表性数值复核。使用 R1 起步反馈（step 2）、原 planner/peer disks 和 12 区间延迟，编译 963 个 float32 目标，直接路线长 2.216 m，原计划 7.998 s。原主方案 FK 位置/姿态残差为 3.77×10⁻⁸ m / 5.13×10⁻⁸ rad。目标序列 SHA-256 为 `a031d90d2802d9a5e4dfa5bd714966f60bbd44c9d0ce1a8d118579fd3841e438`。r0 编译序列 SHA 与 R1 相同。取三对车、每个离散时刻 121 个 shape 对，最小间隔 r0/r1 **+2.442 m**、r0/r2 **+1.432 m**、r1/r2 **+0.416 m**。r0/r1 使用运输臂角并在终点延续，r2 用可得实测前缀，末拍之后保持末姿。这里没有穷尽 3×3 混合候选，延长末姿也没有观测到后续实际扫描/离站。独立定向重放 `[12,33,16]` 可在一个 OPEN 中建立三条 binding。

## D. Mask、生命周期与学习语义

基础层沿用 NEEDS_ASSIGNMENT、静态 Pair、AVAILABLE、无 owner、无 episode failed-pair。新任务合法集合为此集合扣除当拍已知阻挡的部分。执行中的绑定继续占目标 Station。运输、定位、扫描与离站的实测 peer 几何均随时钟更新。原任务退役后释放其目标预约，车仍停在原站时由 `actual` 继续屏蔽。已经取消的目标和已经实际清出的空间在下一 OPEN 重评。历史 Mask 不参与重建。

| 当拍情形 | Actor 与 DVM | Authority 与 Collector |
|---|---|---|
| 有合法任务，Actor 选择 NO-CLAIM | 主动决策，DVM=1 | 无 Claim。记录采样与 logprob |
| Base 非空，当前空间候选全被挡 | forced idle，DVM=0 | 记录需求和逐任务阻挡者。没有 Actor loss |
| 持有任务，含合法静止等待 | forced Continue，DVM=0 | 同一 ownership、task/binding，保留 Critic 时槽 |
| 没有基础合法任务 | forced idle，DVM=0 | 基础候选数为零，可与空间受阻区别 |
| 合法 proposal 输掉同槽仲裁 | 保留行为样本，DVM=1 | 保存当拍 raw 与 mask/logprob，effective 无新任务。无 Claim/Release/failed-pair |

冻结 policy version 内，两个 OPEN 的 r1 记录分别保留 local 37 和 9，当初能选择 37 的历史 mask 仍为真，后一次对应位为假。完整 D12 均供 Critic 使用，capacity padding 与 forced 行沿用原 Actor loss 筛选。团队奖励为 `ΔN_complete − 0.004 × Δτ_seconds`，0.1 s 的无完成 D12 实计 −0.0004。扫描成功仍需真实 RGB-D、OFF 与 Authority receipt 走完原流程。普通 Release 后同 Pair 再领的既有 S5-B 执行身份缺口仍在，没有将普通 Release 用作协调操作。

网络维度、GAE、HAPPO 与奖励合同沿用原配置。Actor 的当拍合法分布反映空间可选性，原观测提供位置、成本和生命周期信息。Critic 无独立的逐项阻挡原因、实际臂包络或预计腾位时长输入。相似观测可能对应不同后续等待成本。这会限制价值估计，本轮没有学习曲线可以量化该影响。

## E. 静止等待、阻挡需求与自主腾位边界

**尚未 Claim。** 全部基础候选暂时被挡时保留其 Base、peer 和几何来源。只要其他机器人能执行，或下一 OPEN 有任务重新可选，就继续原有决策。三机全空闲且有未满足需求时，记录 `needs_clearance`。一个真实完整等待 D12 之后，在下次 bounded OPEN 用最新状态再次检查。只有每个 Base 候选都具有实测刚性底盘阻挡证据，所有槽都在合法空闲阶段、无 binding/待启动臂、源有效且 Carrier 和 AGV 的实测线/角速度满足原停车界限，才记录逐项需求并报告 `SPATIAL_CLEARANCE_UNAVAILABLE`。使用 host 既有 failure closeout。不会伪造业务终止、扫描完成或新的训练样本。臂单独阻挡、peer 正离站、仍有可选任务或实际底盘尚在运动时允许继续重评。

**已 Claim、首次发车前。** 使用 `WAIT_FIRST_ROUTE` 仅保留已接纳的首运请求。必须有相邻有效源、当前位姿仍在原始 Station 允差内、实测 AGV/Carrier 静止，且没有既发 Carrier 指令或活跃 route/session。测到目标被 peer 占用，或现有 planner 的 start/goal 被单独的 peer 原因挡住时才等待。每拍继续原反馈、servo hold 与几何守卫。到下个实际 D12 交接点重新观察全部 peer、重新编译并通过原起步 admission 后，才从 packet 0 开始运输。不会对已运动的 Carrier 冻结索引。CPU 场景中 step 2 与 14 等待，step 26 首次提交，另一台能正常前进，原绑定、请求计数与已过去的 24 个业务区间均可核对。

若所有已绑定车辆连续两次发车准备均能各自指认持续存在的刚性阻挡者，每个见证底盘反馈满足停车阈值，且空闲 Actor 没有可选任务，则记录各条绑定及其阻挡者并报告同一个缺失能力。其他车辆可动或仍能选任务时，等待方继续让出调度机会。已知的实际目标占位在编译前复核。仍被占用的 Station 无需反复编译。

**进展与时钟。** 等待中 `route_start` 尚未建立，`route_submitted/route_completed` 均为零。已启动运输的跟踪、进展和期限不延长，原有逐请求 wall 检查沿用 profile 的软/硬语义。首运等待没有 Camera ON、扫描或 OFF 请求，已开始的采集/OFF/交付时钟保持原语义。未绑定等待与已绑定等待都消耗业务时间并受原 H 限制。后续运输段、到站定位及已启动运动遇到运行期危险仍交给原守卫。某些不可恢复的组合，如多车混合等待、合法 Actor 持续主动 NO-CLAIM 或持续仅由臂遮挡，仍可能耗尽 horizon。没有普适无死锁证明。

**单独辅助运动。** `_carrier_submit` 要求当前有效 task binding、当次 Ak 和 slot 所有权。原 `DEPARTING` 依赖下一真实任务及上次交付、当前臂姿和运输包络。退役之后的 `require_idle` 只授权现有 idle maintenance。已有 parking/hold 给出当前位置静止条件，不能凭此签发一条独立腾位路线。R2 逆向退回转折点仅为条件性反事实。依据任务 §9.5，本次保留上述可恢复等待与明确能力缺口。完成扫描但停驻的空闲阻挡者仍可能使正式实验无法继续。后续最小扩展需独立于扫描 token 的辅助运动身份、在其有效期内暂时移出可分配行、从实测扫描姿态准备离站构型和短路线、检查每个 peer 与原运动守卫、实测清出后退役。其业务时间应照常计费，不能产生额外扫描或奖励。

## F. CPU 验证与复现

在 `E:\Project\IsaacLab_HARL` 使用 `C:\isaacenvs\isaac45_harl\python.exe`。USD 用内存 Stage，真实 Actor 指生产 stochastic policy。输入时钟、运动和等待的推进来自 CPU fixture。七份文件联合运行 **37/37 通过，56.34 s**。其中 26 项覆盖四项 S5 场景、六项碰撞细化、三项空间几何及十三项 bounded action。另有八项空间学习及无绑定阻挡检查和三项首运等待。团队用例含实测来源几何的数值重放、合成恢复反例以及生产学习事务。针对性复验命令如下。

~~~powershell
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
$testDir = 'source/isaaclab_tasks/test'
$cases = @('test_cr12_s5_surface_training.py', 'test_cr12_surface_refinement_integration.py',
           'test_cr12_authored_collision_refinement.py', 'test_cr12_spatial_allocation.py',
           'test_assignment_bounded_policy_actions.py', 'test_cr12_spatial_learning_transaction.py',
           'test_cr12_spatial_first_route_wait.py') | ForEach-Object { Join-Path $testDir $_ }
& $py -B -X utf8 -m pytest -q --tb=short @cases
& $py -B -X utf8 logs/scan_assignment/20261201_s5_c_r3/repro/replay.py
& $py -B -X utf8 logs/scan_assignment/20261201_s5_c_r3/repro/replay.py --actor-local 9
~~~

- 空间几何用例验证 `accepted_station → actual → 可选`、历史快照独立、单臂与刚性底盘的区分以及团队时钟不一致的拒绝。把两台车放在同一实际位置，原 `validate_team_candidates` 仍报 `Forbidden cross-robot AABB overlap`。前序工件细化的首拍、旧 cache 和不合法数据等用例也通过。
- Collector 用例覆盖 active NO-CLAIM/forced 区分、真实采样概率、不同历史 mask、败方有效样本、同槽三 Claim、全部无绑定暂时受阻后恢复，以及 Critic 对完整 D12 的保留。共享已绑定等待夹具在原 dispatcher、bridge、route admission 上运行，绑定不变、其他车照常发车、没有虚假 Release。
- 首运等待、既有 delayed-first-route、bounded action、空间学习四个文件的交叉回归另得 26 项及 6 个子测试通过（52.11 s，与上述计数有重叠）。
- 独立历史脚本 `test_assignment_phase_b1w_i4_2_proposal_effective_commit_pure.py` 为 22/22。另两份冻结阶段的脚本 I1 为 13/14、I2 为 16/17。各有一个 `test_scope_static_oracle_and_protected_hashes` 未通过。I1 首个差异为 wrapper，I2 首个差异为 policy evidence。断言比较历史整文件 SHA，R3 已修改这两个接口。其余被执行用例通过，历史摘要和断言均保留原值。

~~~powershell
& $py -B -X utf8 scripts/environments/test_assignment_phase_b1w_i4_2_proposal_effective_commit_pure.py
& $py -B -X utf8 scripts/environments/test_assignment_phase_b2_i1_immutable_policy_evidence_current_projectors_pure.py
& $py -B -X utf8 scripts/environments/test_assignment_phase_b2_i2_lifecycle_legality_dvm_row_plan_decision_bundle_pure.py
~~~

## G. 计算与存储成本

实际 114 条静态许可边缓存三个刚性部件，每个 AABB 以六个 float64 表示，纯数值部分 **16,416 字节**。另有任务映射、每 OPEN 的实际 M×N 布尔量与稀疏原因，不分配 assignment × assignment 的全局矩阵。缓存构造一次 9.305 ms。60 次 CPU 数值测量得到下表，仅计 `snapshot`，不含完整 Actor、USD 装配、记录或 Native Physics。

| 实测状态 | 候选与 peer box 比较数 | 中位数 | p95 |
|---|---:|---:|---:|
| 首拍三机全空闲 | 114×3×2×11 = 7,524 | 0.943 ms | 1.176 ms |
| r0/r2 已接纳，仅 r1 空闲 | 37×3×2×(11+3) = 3,108 | 0.779 ms | 1.034 ms |
| 全部在执行 | 0 | 0.0031 ms | 0.0033 ms |

只在未绑定机器人对应的静态许可边上成组比较。已被占有的任务在 lifecycle 层排除。单次 Station 相容查询最多 3×3 个部件对。贪心仲裁每 OPEN 最多检查 M(M−1)/2 对实际 proposal，败方诊断再查询对应赢家。每次普通 Mask 构建编译 **0 条**路线。实际准备按获准且需要起步的请求进行。两组离线对照各编译两条（r0 原线及相应的 r1 替代线）。M10/N300 增长项来自实际许可边数 × peer 数、原因记录与稀疏程度。既有固定容量张量仍存在。当前数字不外推为十机吞吐量、全 D12 墙钟或 Native 速度。

## H. 下次 Native 复测建议与停止点

建议 GPT 审阅通过并获另行授权后，直接以原配置做一次监测下的 K256×U8 尝试，无需为重现历史提案干预 Actor。配置为 E1、Actual M3/N50、capacity M10/N300、Actor/instance seed 20261130、fresh draw 0、120 Hz、D12=12、H=60000 区间/500 s、K=256、U=8、LR schedule=24、每次更新保存 checkpoint、Lightweight。任务池和 global 88/52 均保留。正常完成 U8 仍是目标。10 小时不作为本轮新增的硬终止门槛。

复测中将每个 OPEN 的历史 mask、raw/logprob、败方和 effective Claim 对齐至真实 binding、Station、实际几何和首包时间。记录可选数、重选率、并发执行数、等待理由/时长、实际清出与再次开放，以及 RGB-D/OFF、真实 Complete、正奖励、每个完整 K、有效 Actor 样本、优化代和 checkpoint。若遇刚性无解阻挡或新的在途首错，保留首个真实守卫/缺失能力与前缀。CPU 证据支持针对已知反例发起这次实验。完整物理跟踪、普适腾位、U8 学习效果及 M10 泛化均有待单独验证。

交付时再次核对 HEAD、暂存区及当前补丁。按仓库现行换行配置执行 `git diff --check` 通过，暂存区为空。R0/R1/R2 的既有报告与产物保留。本轮在 CPU 验证后停止。

## 辅助证据对应表

| 结论／检查项 | 根相对文件位置 | 定位 | 用途及限制 |
|---|---|---|---|
| 原始碰撞、路线证据及边界 | `logs/scan_assignment/20261130_s5_c_r2/attempt_01/diagnosis.json`、同目录 `routes.png` 与相邻 `repro/diagnose.py` | step 1797、两最终 Station、路线 SHA | R2 历史只读证据 |
| R3 重放、逐项候选、代表性路线和耗时 | `logs/scan_assignment/20261201_s5_c_r3/attempt_01/spatial_replay.json`、相邻 `repro/replay.py` | `base`、`next_unbound`、`geometry_cost`、`representative_alternative` | 本机忽略目录。数值反事实 |
| Actor 实际重选的条件路线 | `logs/scan_assignment/20261201_s5_c_r3/attempt_01/actor_alternative.json` | `local=9`、`target_count=3778`、`sequence_sha`、`screened_121_shape_pairs_per_clock` | 本机离线替代几何反事实，下一 OPEN 的真实采样来自独立 Collector 测试 |
| 静态池与实验身份 | `S/configs/cr12_s5_surface_pool_v1/{pool.json,s5_c_u8.json}` | `plans`、`instance_seed`、`pool_sha256` | 执行准备和冻结参数 |
| 当前可复用 CPU 回归 | `source/isaaclab_tasks/test/test_cr12_spatial_allocation.py`、`test_cr12_spatial_learning_transaction.py`、`test_cr12_spatial_first_route_wait.py`、`test_assignment_bounded_policy_actions.py` | 当次 OPEN、实际/合成几何、事务、学习、首运等待 | 需要仓库所用的外部 USD 资产和本机 Python 环境。不启动 App |
