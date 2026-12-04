# Observation vNext WP1｜交付、主动收臂、Ready 与完整作业终止

2026-12-03。开发基线 main@92316446。WP1 的交付事务、无主收臂和终止消费者已接入 vNext 入口。下述 CPU 证据覆盖状态和反馈合同。代表性 Native 运行单独标明实测进度。[开发总进度](LIFECYCLE_MRTA_OBSERVATION_VNEXT_DEVELOPMENT_PROGRESS.md) · [实施规划 C.1、D.1](LIFECYCLE_MRTA_OBSERVATION_VNEXT_IMPLEMENTATION_PLAN.md)

## A　已实施范围

- 有效扫描 C 在原 guard 内一次提交，新发布清空 task owner，同时发布本机 Ready 与欠收臂事实。相机在交付收据后按原序结束请求。无新任务的机器人继续在完整 D12 下收臂。
- 原末端反馈确认后，Runtime 记录实际 Ready post 并保持测得的关节构型。之后第一个符合合法域的 OPEN 才有新 Actor 决策机会。其他机器人的真实占位、原路线准入和协同检查继续生效。
- 成功要求全部扫描已完成，且没有剩余的必要收臂。到 Horizon 时尾段尚未完成，按 TIME_LIMIT 走旧代终态与截断。同拍完成完整作业时，真终止优先。完成奖励按实际 C 归因，后续尾段按原业务时间计费。

## B　主要源码

| 接口 | 本轮改动 |
|---|---|
| Runtime 与原控制器 | 首个物理 OPEN 从已接纳的初始化样本和 Camera OFF 获得就绪。Slot 在 C 后保留原 delivery receipt、Pair 和阶段。start_delivered_departure 从实际样本建立旧 Pair 的 departure reference，保持原 request index、controller 和全局命令序号。无主尾段使用当前 Ak 授权，Force Drive 将该段与普通 idle 或新任务区分。每步仍通过 prepare、共同几何、提交、回读和下一步实测 observe。[物理运行](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [ArmSession](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) · [正式关节驱动](../../../../../../../../scripts/environments/_cr12_formal_servo.py) |
| Authority/Adapter | 执行事实、Store、独立校验、P2 快照、选中行复制与 reset 传递逐机 robot_ready 和 retraction_pending。Direct Claim 复核 Ready，成功后只清获准行的 Ready。I2、Resolver 按相同权威事实判资格。无 binding 的运动 D12 使用 old Pair 控制段、实际配对反馈、资源和 OFF 事实，不签发静止扫描凭据。[Adapter](../../../assignment_cr12_execution_adapter.py) · [状态事务](../../../assignment_lifecycle_transaction_runtime.py) · [直接 Claim](../../../assignment_initial_claim_runtime.py) · [I2](../../../assignment_event_policy_decision.py) · [Resolver](../../../assignment_event_proposal_adapter.py) |
| Bridge、Domain 与终止 | Bridge 先将本次 C 和已确认尾段交给同一次 finalize，再结算奖励、生成 receipt 和退役旧请求。require_retraction_write 校验当前未拥有任务的 admission、同一已交付 receipt 和权威 pending。will_finish、physical_terminated、独立终止推导、stopped_horizon、logical rebuild 和 ACK 共同采用完整作业口径。永久 TEAM_INFEASIBLE 仍以实际任务证据判定。[Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [Domain](../../../assignment_event_profile_runtime_domain.py) · [事实合同](../../../assignment_lifecycle_transition_contract.py) |
| WAIT 和记录 | W8 仍按实际停车、Carrier/AGV 反馈、已完成段与当前来源检查。下一 Claim 可继承与最新已退役 Pair 一致的 departure 证明。未完成收臂的同伴不能作为“所有人都静止”的见证。Lightweight 记录 vnext_retraction_start、vnext_robot_ready 及现有 D12/receipt/路线事件。[现有路线准入](../../../../../../../../scripts/environments/_cr12_route_admission.py) · [Lightweight](../../../../../../../../scripts/environments/_cr12_lightweight_recording.py) |

## C　复用与工程决定

沿用原 departure waypoint、ActualStartReference、稳定确认、全队实测及预测几何、相机 OFF 和交付收据。已经处于 departure 构型时，Runtime 用同一 Pair 的 FK 构造目标，在每次真实已配对反馈上复用 stable_waypoint_sample。连续 121 点且跨度达到原 1 秒、当拍亦通过原运输构型检查，可在 C 同拍发布 Ready。单点低速或只满足运输包络的情况继续执行尾段。真正需要收臂的行使用原监视器，在其 POSE_REACHED 的物理拍切换实测保持。此物理拍可以早于下一个 D12 的 Authority 发布。

初始事实、测量后的离站事实和一次真实取消后的原保持各有来源。历史日誌和旧权重仍归原合同。vNext 通过正式配置中的 observation_vnext 激活。两种运行共用原执行器，旧实验仍可按其原定义解释。

## D　排障证据

旧 ArmSession 的 start_departure 只允许已经进入下一请求的 transport hold。将创建实际 departure 参考的部分提取复用，新增“精确旧收据 + 当前 Ak”的启动路径。收臂时仍处于原控制器允许的 ARM_POSITIONING 阶段，用 segment_kind=DEPARTURE 区分。清理原扫描的 historical_positioned，避免将收臂位移当作丢失相机扫描保持。原终止条件中 all_terminal 且存在真正 infeasible 项继续独立计算，避免在所有扫描完成但收臂待办时误入永久不可行。

## E　验证与适用范围

| 层次 | 已核对内容 |
|---|---|
| CPU 事务 | 双机 Adapter、空间学习、Horizon 旧用例 36 项及 13 个子例。新用例覆盖一机收臂时同伴可领取、受保护机器拒绝直接领取、尾段 Ready 后新 Claim，以及最后 C 到后续成功或 TIME_LIMIT 两种结果。另有两个 vNext 主用例及两个子例。B0-2 Authority 主套件 18/18。[Adapter 直接测试](../../../../../../test/test_cr12_dual_execution_adapter.py) · [末槽](../../../../../../test/test_cr12_horizon_last_slot.py) |
| CPU 物理接口 | 测得的旧 Pair 目标满足完整稳定窗才跳过，单个偏离样本撤销该窗。运动反馈不报告静止。到位后保留旧 task/capture 与实际 post。合成 NumPy 设备通过真实 session、departure reference、一次关节提交/回读/反馈验证。缺少当前 Ak 或使用旧写权不能生成下一命令。停车/W8、egress 继承和无进展诊断使用独立 CPU 用例。[目标及收臂反馈](../../../../../../test/test_cr12_departure_wait_handoff.py) |
| Native | 已完成有正式 Force Drive、Carrier 和完整 Pair waypoint 的 M3/N4 代表性场景。初始预检验证 3 台、4 项及对应资源。实际 C、相机、收臂、重领与末态以本次运行记录为准。[代表性启动入口](../../../../../../../../scripts/environments/prepare_cr12_vnext_cycle.py) · [该次场景预检](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cycle_m3n4/attempt_01/episode_000/preflight.json) |
| 学习 | 本包验证作业/奖励语义。有效 Actor 优化、紧凑 terminal Critic 和 vNext checkpoint 由 WP3/WP4 给出直接证据。 |

CPU 使用 C:/isaacenvs/isaac45_harl/python.exe，模块路径包含 scripts/environments。由仓库根运行 python -m pytest -q，涉及的入口和结果如下。

- test_cr12_departure_wait_handoff.py、test_cr12_formal_servo.py 的绑定/回读用例及 test_cr12_s4b_recording.py 的混合 D12 数据用例合计 16/16，通过时间 17.28 秒。test_cr12_spatial_first_route_wait.py 为 3/3。[收臂与停车](../../../../../../test/test_cr12_departure_wait_handoff.py) · [正式 servo](../../../../../../../../scripts/environments/test_cr12_formal_servo.py) · [混合 D12](../../../../../../test/test_cr12_s4b_recording.py)
- 同时运行 test_cr12_multi_robot_bridge.py 与 test_cr12_departure_wait_handoff.py，共 26 个测试和 6 个子例通过（6.29 秒）。针对未 Ready 行还检查了其相机 preclaim 的 hold_verified 与 motion_ready 均为假。真实 Bridge、Camera、Adapter、Authority 链在合成帧/样本下完成四次 C。两个连续 D12 使用不同 Ak，只有该机本次交付收据有收尾写权；错误机器人、过期物理拍、上一 Claim 的收据、Ready 后及最终 logical rebuild/ACK 后的写申请均被拒绝。[Bridge 收据及 admission 回归](../../../../../../test/test_cr12_multi_robot_bridge.py)
- 历史 departure 数值回放整组初跑 6/7（719.74 秒），六个直达、绕行与收臂案例完成。最后一个 routed_no_path 用例的旧替身缺少 Runtime 既有的 _blocked_route_candidate，无法到达原端点拒绝。将测试替身接回实际方法并补齐其旧字段后，单例重跑通过（3.52 秒），仍得到原 goal_blocked/peer 结果。[逐步数值回放](../../../../../../test/test_cr12_departure_numeric_replay.py)
- B1 首轮未满足旧版 transition 文件的固定哈希。该文件是本次获准扩展的合同，保留旧哈希说明后更新该项现行摘要，其余冻结文件和副作用检查照常核对。隔离副本复核 B1 为 23/23、B0-3I1 为 12/12、B0-2 为 18/18、B0-3I4 为 16/16。历史 B0-3I3 为 15/16；其中 T15 检查早先阶段不存在 finalize_execution_transition，该方法在本轮启动前的基线已存在。[B1 审计入口](../../../../../../../../scripts/environments/test_assignment_phase_b1_initial_claim_transaction_pure.py) · [I3 旧阶段断言](../../../../../../../../scripts/environments/test_assignment_phase_b0_3i3_staged_prereset_facts_adapter_pure.py)

**Native 源码身份。** 代表性轮次由 pilot 的直接输入清单冻结。_cr12_multi_robot_runtime.py 的启动 SHA-256 为 6C1FC90F733C97D36603DBA0AF251281DB98C7B6F82195BAC72FED0DB1F2A0B9。开跑后先调整旧 CPU 替身缺失属性时的 callback 访问顺序，并将旧回放替身的 departure_wait_deferred 对齐真实 Slot 初值。真实 Slot 始终有该字段。此时文件为 968F3A657325CE7CCED23663B9725AD72190839D4DEBBD2C0DFA2B199CC948BC。最后将相机 preclaim 的两个资格凭据取自同拍 P2 Ready，同时标明尚待首次收臂写入的行亦不提供 idle 保持凭据。最后修改后的 SHA-256 为 214418F8F83D61124317E39EB1FE62965B9AEE90C106B964535B51420BB40727。以原 CRLF 编码在内存回放上述差异，复得启动摘要。代表性轮次的所有有效提案原本已消费同一 P2 Ready；代表性 M3/N4 的封存证据按启动版本解释。正式 M3/N50 fresh 的 pilot 列出 66 项直接输入和 5 项资产，实际使用末版 214418F8…，覆盖了两次完成收臂后的有效新 Claim。[正式规模启动清单](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_m3n50_fresh/attempt_01/pilot.json)[本次启动清单](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cycle_m3n4/attempt_01/pilot.json)

## F　约束及交接

资格和成功条件的变化来自已接受的 v1.0。原碰撞、W8、停车、相机、关节保护、稳定时长及团队 Reward 数值均沿用。欠收臂时禁止新 Claim，解除需本机真实反馈，未引入新的距离阈值、等待时限或控制参数。WP2 可直接使用实际 Slot 阶段和 P2 中的同拍事实。WP3 和 WP4 已分别记录普通/终态投影及真实学习验证。

**本次代表性 Native 结果。** M3/N4 四次扫描均正常完成，四次旧 Pair 的收臂终点均有真实反馈。r1/t2 在物理 post 2561 达标，post 2570 回到可分配状态并再次领取 t1。末项 C 后持续结算 55 个 D12，第 398 槽终止并 ACK。占位拒绝的具体分支仍沿用 CPU 证据。[WP4 独立复核](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cycle_m3n4/attempt_01/cycle_review.json)
