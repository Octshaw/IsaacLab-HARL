# S5-C-R15 · 动态任务执行的业务停车资格重标定

2026-12-02 · CPU 实施与验证 · GPT 独立审阅点

**采用 AGV 三维线速 ≤ 0.0002 m/s、三维角速 ≤ 0.0002 rad/s。** R14 的 r1/global93 在 post 7881 以原始线速 0.000108908 m/s 触发整队停止。用同一封存源和新判据回放，原共享调度通过了固定站、安装、关节和几何检查，向同一绑定提交了下一条六轴保持命令。该命令只写入 CPU 测试端口。R13 已取得的 Native 交接结论继续有效，新限值的长时效果待 Native 验证。[R14 主报告](LIFECYCLE_MRTA_S5_C_R14_NATIVE_PARKING_HANDOFF_AND_SUSTAINED_PROGRESS_VALIDATION_REPORT.md) · [三拍回放](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/sealed_replay.json)

## A · 候选限值的真实窗口与运动尺度

下表的线速和角速单位分别为 µm/s 和 µrad/s。合格要求两个三维范数同时满足对应限值。R12 和 R9 使用 R13-R1 已复核的逐窗极值、原判据计数和连续区间。极值低于某个候选时，可直接得到该窗全部通过、连续失格长度为零。R14 按原 CSV 的逐拍向量范数复算。末段是离站到位前的反馈对照，其中只有到位后的重评边界实际决定是否交接。关节主动收拢期未计入。各重叠窗口单独报告。[四档逐窗计数、比例、线角余量及最长连续失格区间](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/candidates.csv) · [原时序统计](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13_r1/parking_statistics.json)

| 真实窗口 | 线速峰值 / 角速峰值 | 原 100 双合格数 | 原最长连续失格拍数 | 200、500、1000 各档双合格率 |
|---|---:|---:|---:|---:|
| R12 r1/global93 到位末窗 | 120.69 / 149.90 | 24/121 | 28（7810–7837） | 100% |
| R14 延后决策 7871–7879 | 119.53 / 146.18 | 0/9 | 9 | 100% |
| R14 延长离站的 interval 末态 7872–7880 | 118.96 / 146.18 | 1/9 | 8 | 100% |
| R14 WAIT 入场源 7880 | 82.49 / 78.86 | 1/1 | 0 | 100% |
| R14 已入 WAIT 的首个末态 7881 | 108.91 / 95.16 | 0/1 | 1 | 100% |
| R9 r0/global91 实际 WAIT | 37.70 / 87.75 | 17871/17871 | 0 | 100% |
| R9 r2/global9 实际 WAIT | 46.77 / 61.26 | 16999/16999 | 0 | 100% |
| R12 其他成功交接，global71 / 91 / 9 / 69 / 47，各 121 拍 | 逐窗详见 CSV | 115 / 121 / 121 / 120 / 121 | 2 / 0 / 0 / 1 / 0 | 各窗 100% |

工程尺度按 120 Hz、从固定站中心开始的恒速单向运动计算。生产运输包络的保守外角半径取 3.490 m，来自 integrated_demo 包络各轴绝对极值 1.05、0.431（约）、3.30 m。单拍刚体点位移上界为 `(|v| + R|ω|) / 120`，只计底座平移与转动传到包络内一点的运动。关节自身运动另受原关节与几何守卫约束。[包络来源](../../../../../../../../scripts/environments/_cr12_transport_envelope_contract.py) · [尺度复算](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/engineering_scale.json)

| 线、角候选（各自 SI 单位） | 单拍平移 µm / 转角 µrad | 包络点单拍位移上界 µm | 至 0.5 mm 站位边界 s | 至 0.001 rad 姿态边界 s |
|---|---:|---:|---:|---:|
| 1e-4 | 0.833 / 0.833 | 3.74 | 5.0 | 10.0 |
| **2e-4** | **1.667 / 1.667** | **7.48** | **2.5** | **5.0** |
| 5e-4 | 4.167 / 4.167 | 18.71 | 1.0 | 2.0 |
| 1e-3 | 8.333 / 8.333 | 37.41 | 0.5 | 1.0 |

## B · 选择依据

旧 100 门槛在 R12 的到位末窗仅有 19.83% 双合格，在 R14 已实际锁存关节目标后仍出现单拍失格。200 是四个候选里覆盖所有上述驻留对照的最低档，对观察到的最大线速和角速分别留有 79.31 µm/s、50.10 µrad/s 的余量，无需按单个极值拟合小数。500 和 1000 的历史通过率相同，却允许更快的持续漂移。选择 200 同时保留对超限运动的同拍识别能力。新值适用于当前仿真任务执行，未取得厂家物理安全认证。Nav2 的 StoppedGoalChecker 也联合使用到位和速度条件，本次只借鉴该设计原则。本项目使用自身实测尺度和完整三维向量。[Nav2 原实现](https://api.nav2.org/nav2-rolling/html/stopped__goal__checker_8cpp_source.html)

## C · 高精度观测与业务资格

历史固定 121 样本 PARK 的 root/Carrier 线角速度仍按 1e-4 观测和验收。业务停车对同一实际 post 的 Carrier 和 AGV 分别计算各自 link 原点的 WORLD 线、角二范数。Carrier 两项继续使用 1e-4，AGV 两项使用 2e-4，包含竖直线速度和滚转、俯仰角速度。后继 WAIT 另需六轴实测 `max |dq| ≤ 0.01 rad/s`。原固定站、旧末包目标、安装、反馈和空间检查继续共同生效。[历史 PARK 观测](../../../../../../../../scripts/environments/_cr12_parking_observation_contract.py) · [站位和速度定义](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) · [实际源与目标回读](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py)

## D · 两处生产修改及实际消费者

在 planar 合同中单列 `OPERATIONAL_AGV_PARKING_LIMITS`。运行时复用原三维范数函数，分别为 Carrier 和 AGV 传入各自限值。保留现有 R13 离站端点保持、原预算和原调度。[运行时实现](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [路线准入实现](../../../../../../../../scripts/environments/_cr12_route_admission.py)

| 消费者 | 采用的停车语义与处置 |
|---|---|
| R13 延后离站、普通受阻后进入 WAIT | 本车业务限值。先前延后的请求还须当前 POSE_REACHED。停车未满足时，原授权离站段仍按已有条件保持。 |
| 已入 WAIT 的每拍保持、重评、普通恢复发车 | 同一业务限值。实际发车仍需新路线通过并确认锁存关节、相同请求、已结算反馈及发车几何。 |
| R11 START_OVERLAP_EGRESS | 候选入口调用同一个后继 WAIT 检查，发车前再走原 WAIT 交接。前缀出盘、同伴相容、源与路线身份均保留。 |
| 首次运输等待 | 本车也使用业务限值，同时检查从未发过 Carrier 包和初始固定站。首次发车仍用原相邻来源及启动预算。 |
| 两处 SPATIAL_CLEARANCE_UNAVAILABLE 见证 | 判定全队缺少可推进能力时仍要求阻挡者满足原严格双速度。把“可在当前站位等待”的证据直接用于宣告整个任务无路可走，会扩大整队停止条件。 |
| 首次直接可行的普通后继路线、运动响应、拍摄 | 沿用各自原准入、实测运动、相机等合同。已在 WAIT 和尚未因阻挡延后的离站是不同入口。 |

同一 WAIT 执行链中未发现残留的旧 AGV 门槛。运输包络、每侧 2 mm WORLD 几何余量、当前与相邻实测、projected/nominal/mixed geometry 的调用路径保持原样。几何只覆盖其采样构型。AGV 自身未被命令的 twist 没有被这些关节或 Carrier 投影向未来积分。[原保护覆盖与限制](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13_r1/protection_coverage.json)

## E · R14 封存源回放

post 7881 的 Carrier 线角速均为零。AGV 实际单拍平移 0.509 µm，位姿差分线速 61.111 µm/s，固定站位置误差 0.973 µm，Carrier/AGV 原点距离 1.810 µm。生产源分别检查 Carrier/root 安装（0.5 mm、0.001 rad）及 root/AGV 一致性（10 µm、10 µrad）。这两个不同参考点的检查与 AGV 自身速度判据同时生效。

只解压 R14 的 656、657 两块及一块用于恢复 r2 参考的历史分块，核对分块文件 SHA。逐边界保留原时钟、三维 twist、根/车体/Carrier 位姿、关节 q/dq 和真实绑定。CPU 几何使用封存关节与底座位姿做 FK。设备视图与写口由已有 NumPy 夹具提供，同伴关节提交端口为测试替身。每个边界独立恢复。三次均通过相邻源、固定站、安装和既有目标回读检查，并经过共享 dispatch 的 projected 与 nominal 团队几何。[封存回放及事务 ID](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/sealed_replay.json) · [原生交接观察](../../../../../../../../logs/scan_assignment/20261202_s5_c_r14/handoff.json)

| post | 实测线 / 角（µm/s，µrad/s） | 旧判据的实际处置复现 | 新判据经过生产入口的 CPU 结果 |
|---|---:|---|---|
| 7871 | 119.529 / 130.415 | 原离站段延后 | 取得资格，普通路线仍受阻，驶离前缀仍失格。进入 WAIT，提交保持命令 7872。 |
| 7880 | 82.490 / 78.863 | 合法进入 WAIT | 重新规划后仍进入 WAIT。命令 7881 的两个 getter 与 R14 存档一致，接入真实 7881 反馈后 pending 已结算。 |
| 7881 | 108.908 / 95.158 | 复现原异常 `Continuation cannot wait on moving base or joint feedback` | 同一 WAIT 通过，共享调度向 CPU 端口提交命令 7882，并立即读回锁存 q 与零关节目标速度。 |

三次回放均维持 r1/global93/local6、claim token 8 和原 execution request，入场或保持之前 pending 为空。r1 Carrier attempts/returns 为 2149/2149，原路线计数 120，三者均无增量。同拍 r0 的 Carrier 包走独立端口。post 7881 的新命令写后 pending 正常待结算，R14 封存止于 7881，没有它的下一拍 Native 反馈。新判据在 7871 即可能改变控制目标，因此后来两个历史状态只作为独立反例。**R15 尚无连续 Native WAIT 样本。** [CPU 回放脚本](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/repro/replay.py)

## F · 明显运动、慢漂移与原保护的反例

- 对 R13-R1 同一组合成序列重新运行生产谓词。竖直抬升 0.012 m/s、滚转 0.024 rad/s，以及当前位姿仍在原处的 0.012 m/s 启动，在偏移 0 拍即失去业务停车资格。前两例要到偏移 5 拍才由固定站或安装检出。三维合成线速超限、非有限速度同样被拒绝。数值恰等上限时可取得速度资格，下一可表示的超限值被拒绝。[反例收据](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/controls.json)
- **真实低速运动也可能进入新增容许带。** 全三维线速在 (0.0001, 0.0002] m/s 或角速在 (0.0001, 0.0002] rad/s，且另一项及其他条件均合格时，单拍速度守卫允许驻留。0.00012 m/s 持续单向漂移在合成夹具的第 500 拍（约 4.17 s）才触及并越过固定站与 Carrier/root 的实现容差。交替 ±0.00013 m/s 的 12 拍则保持在位置容差内。安装能识别相对分离，整体同向漂移主要依靠固定站和旧运输目标。当前构型几何可在实际间隙耗尽时拒绝，无法保证及早发现每一次慢漂移。[复用的反事实输入](../../../../../../../../logs/scan_assignment/20261202_s5_c_r13_r1/criterion_counterfactuals.json)
- 0.600 mm Carrier/root 错位、固定站偏移 0.600 mm、Carrier 自身 0.00015 m/s 或 rad/s、关节 0.012 rad/s、实际伸展关节构型越出运输包络，分别由对应原检查拒绝。重复 post、失效来源、未结 pending、未发命令、原任务错配及多余 Carrier 尝试也保持原拒绝。[CPU 保护回归](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/repro/controls.py)
- R11 原夹具的驶离与同伴普通恢复发车保留原路线 SHA。另将候选车速度设为带内的非平面残余，post 4507 的 2972 包驶离仍可获得路线。post 3635 的同伴轨迹冲突、21506 的目标侧阻挡均继续等待。CPU 正例验证路线资格，实际包执行沿用既有 R12 的事实范围。[R11 正负例](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/egress_regression.json)

## G · 风险与下一次 Native 条件

CPU 已具备提交下一次 Native 验证的条件。现有反例支持最小参数修正，尚无依据新增滤波、迟滞、稳定窗口或控制器。首次更早锁存的 q 会改变随后反馈。新的同伴占位、长时慢漂移、等待解除及后继扫描交付均待实际观测。速度容差与单拍位移尺度不能推出连续防碰认证。

待独立审阅与另行授权后，建议保留 R14 原始 attempt 和驱动，在独立命名空间冻结获准的新源码、资产和配置，从真实初始化开始。复用 M3/N50、容量 M10/N300、E1、域 v2 draw 1、历史前缀→Nearest、120 Hz、Lightweight、12 interval/D12、1800 个完整 D12 行政窗、500 s episode horizon 及 execution_recovery=None。重点记录首次实际入场、首个完整 WAIT D12、其后稳定/发车和 r0/r2 的后续交付。R14 吞吐约 317 D12/h，只作资源估计。

## H · 源码身份、生命周期与 CPU 验证

最终三个独立 CPU 测试进程分别通过 16、3、7 个 pytest 用例，共 **26 项通过，另有 16 个子测试通过**。首次混合收集时，历史纯数值夹具的进程级导入限制与业务夹具依赖的 Torch/CPU USD 冲突。最终按夹具分进程执行，首运进程预载 CPU 测试所需的 Torch，原夹具和生产门控均保留。

HEAD `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`，本轮 Git index 为空。按 R14 相同的 61 个直接输入复算，仅 planar 合同和 multi-robot runtime 两个生产文件的 SHA 变化，5 项资产均相同。该集合的新摘要为 `d3479b4534cdd5a3e8ca7e970618127907064dae4dcd9fd8af72387a1ae4c80e`。这是当前工作树身份，下次独立评价仍需冻结其实际驱动和所有输入。[修改前后 SHA 与 U8](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/identity.json)

定向 CPU 验证覆盖 R13 原延后分支、带内速度下的 WAIT 入场/逐拍保持/普通发车、首运等待、阻挡者严格见证、高精度 PARK、真实 Resolver/Authority 的 Claim、Forced Continue 与 decision_valid_mask。零完成 D12 的团队奖励为 −0.0004，一次合法完成的 D12 为 0.9996，继续按 `ΔN_complete − 0.004 × Δτ_seconds` 结算。业务夹具在优化前截获结果。回放三拍的物理控制路径没有生成 Claim、Release、failed-pair 或 Complete。[停车与普通发车测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_route_admission.py) · [首运测试](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/pytest_first_wait.txt) · [停车与 PARK 测试](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/pytest_parking.txt) · [业务与奖励测试](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/pytest_business.txt)

U8 manifest SHA 为 `6124e5f38a2c5e775e8e3c5ebc5048d03d2d8406b61299df78c8ebe42223520d`。进度文件给出 completed_update=8、next_update=9、schedule=24，上次优化消费截至 D12 2048。本轮 Native 启动、实际 Physics 推进、优化步骤、新 checkpoint 均为零。复算脚本与封存证据位于本机忽略的 logs/scan_assignment，可用项目 Python 加 `-B` 分别执行 [compare.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/repro/compare.py)、[replay.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/repro/replay.py)、[controls.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/repro/controls.py)、[r11.py](../../../../../../../../logs/scan_assignment/20261202_s5_c_r15/repro/r11.py)。本轮交付止于 GPT 独立审阅。

