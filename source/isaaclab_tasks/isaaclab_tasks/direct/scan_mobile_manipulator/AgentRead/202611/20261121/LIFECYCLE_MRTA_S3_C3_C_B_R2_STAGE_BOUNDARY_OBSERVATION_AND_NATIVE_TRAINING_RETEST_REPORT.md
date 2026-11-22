# S3-C3-C-B-R2 Stage Boundary Observation and Native Training Retest Report

2026-11-21，Asia/Shanghai。**NATIVE_VERIFIED（单次技术短测）**。唯一一次 Headless App 在 Actual E1/M3/N50 上完成七个 Stage 边界、首个 `bounded_parked`、两个完整 D12（24 个业务 Physics intervals）、一次 Reviewed HAPPO S10 和一份 10/300 原生采样产生的完整优化状态 checkpoint。新进程已在 CPU 严格读回。**本次未复现 0xC0000005；历史访问冲突的根因仍为 UNKNOWN。** 两个槽均无任务完成，奖励合计 −0.0008。等待 GPT 独立 Review。[训练收据](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/training.json) · [checkpoint manifest](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/checkpoint_1/generation_00000000/checkpoint_manifest.json)

## 基线、合同与修改

分支 `main`，起止 HEAD `893dd77a318cb922add1e620453fca3137e89353`，领先本地 `origin/main` 引用 3 个提交，起始索引为空。实际工作树已含 Camera、demo spec、Layout-B、共享场景、Bridge/Fixture/Handoff/Runtime/Scene、两个 carrier 入口、容量模型与表示、测试和导航修改。训练 driver/config/host、两套训练配置、技术 Pair 文件、近期测试与当日报告为既有未跟踪内容。11 月 18 日历史报告副本的删除也已存在。

沿用 S3 v0.2、研究规模 v0.2.1、bounded Independent HAPPO v0.3 及 C0 R1/R2/R3-A/B/C、C1 Horizon Last Slot、C3-A 连续训练 driver。历史 M2/N4 已有 6 个 Native D12 和 2 次更新，C3-C-A 已有 10/300 跨 Actual 的 CPU 恢复证据。原 C3-C-B 同配置唯一 App 在 Stage 初始化期退出，D12/更新/checkpoint 均为 0。R1 在历史 PID 28768 的转储中，确认主线程 604 在打开请求后的 `app.update`，异常线程 2192 经过 Kit Exec Core、OmniGraph Image Core，落在 `omni.graph.core.plugin.dll+0xB7C8B`。成功 M2 与失败 M3 的 Fabric 前后快照分别一致，至 World1 的 14 行归一化日志相同。R1 的 **DIAGNOSIS_ONLY** 结论保留；当时缺失的回调事实无法用本轮时序回填。[M2 原生结果](LIFECYCLE_MRTA_S3_C3_B_R1_HEADLESS_CAMERA_EXTENSION_REPAIR_AND_NATIVE_RETEST_REPORT.md) · [10/300 CPU 结果](LIFECYCLE_MRTA_S3_C3_C_A_10_300_UNIFIED_CAPACITY_TRAINING_INTEGRATION_REPORT.md) · [原 C3-C-B](LIFECYCLE_MRTA_S3_C3_C_B_10_300_M3N50_NATIVE_TRAINING_INTEGRATION_REPORT.md) · [R1 转储诊断](LIFECYCLE_MRTA_S3_C3_C_B_R1_NATIVE_STAGE_INITIALIZATION_CRASH_DIAGNOSIS_AND_MINIMAL_REPAIR_REPORT.md)

**IMPLEMENTED**。本轮唯一生产修改位于 `candidate_outer_steps`。第 392–406 行定义按 Episode 计序的轻量写入，第 422–424 行包围现有 `open_new_stage`，第 410、415、417 行记录调用方 `opened` 入口与 `demo.create`，第 431、433 行包围原一次性订阅内的首次 `demo.update`。使用现有 `layout-b-training` 选择值启用；每次向原 recorder 写一条 JSONL，沿用其 lock、flush、fsync，写入异常不参与业务控制。Stage 标识仅取已持有的 Python wrapper 的 `id`。本次增加了少量同步写盘成本，未新增等待、订阅、线程、Stage 查询或额外 App/Physics update。物理、Fabric、Camera、0.035 rad 检查、Authority、Resolver、Reward、学习与保存代码均沿用原路径。[Stage 入口](../../../../../../../../scripts/environments/run_cr12_carrier_transfer.py) · [Host](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py) · [训练入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py)

**CPU_VERIFIED**。在 `C:/isaacenvs/isaac45_harl/python.exe` 下，本轮新增的两个测试对实际回调代码使用延迟 CPU 事件源，核对调用前的标记已经落盘、正常返回顺序、首次更新只执行一次，以及写入失败时原 create 异常仍由原路径传播。另执行历史小容量 Host 两项回归和统一容量三项预检，覆盖部分槽、停驻时钟、CPU 更新、身份/几何、无 App 的 supervisor 冻结以及真实 Pair 配置的 owner 隔离。合计 **7 passed，1 deselected，78.33 s**，跳过完整 10/300 跨进程实验。命令为 `python -B -X utf8 -m pytest -q source/isaaclab_tasks/test/test_cr12_stage_boundaries.py source/isaaclab_tasks/test/test_cr12_native_bounded_training.py source/isaaclab_tasks/test/test_cr12_unified_capacity_training.py -k "not cross_process_unified_training"`。离线剥离七次观测调用和局部 writer 后，入口文件 AST 的 SHA-256 与本轮动手前一致，均为 `332bb8646a465577a4e60d6d74b0482e609bf84b32706355442cf331538bbb70`。[新增测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_stage_boundaries.py) · [Host 回归](../../../../../../../../source/isaaclab_tasks/test/test_cr12_native_bounded_training.py) · [统一容量预检](../../../../../../../../source/isaaclab_tasks/test/test_cr12_unified_capacity_training.py)

Native 前以历史 pilot 验证完整训练配置、scene contract 和 scenario identity。运行后逐字段比对两份 pilot，唯一差异为输出组 `run_group`。配置为 fresh、seed 20261114、H120/K2、一次更新、原三机初始状态、50 个任务、10/300 容量。`TECHNICAL_VALIDATION_ONLY` 完整允许集为 r0/t0、r1/t29、r2/t2。任务集 SHA-256 为 `5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e`，场景原文件为 `df98551e855e1a364db077c1a8ef18aff6bfbb50adb80a41c94304eda33310f5`，Pair/Station 文件字节为 `672c2963bd943f2a30ffbc88f799aacb617c1c5bc250ea1e95db8244479e4d1f`，运行 execution identity 为 `bd37977cf3d11710b5c5020af8337bfc7329ed381776598a75dfdf693cc903c1`。[本轮 pilot](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/pilot.json) · [首次 pilot](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_native_training/attempt_01/pilot.json)

## Stage 真实时序与场景

父进程启动命令 1 次，子进程 App 尝试 1 次，PID 29776。Headless rendering experience 构造 15.024 s，D3D12、GPU 0、enable_cameras=true，Camera SDK `isaacsim.sensors.camera-0.2.9`。七行均来自 `20261121_s3_c3_c_b_r2_stage_boundary_attempt_01_episode_000`，Python ident 和 native TID 均为 34548。表内毫秒相对首行的 `monotonic_ns=243075187000000`。相同时间戳由持久化序号区分，无法据此测得零耗时。[App 状态](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/native.json) · [原始边界行](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/episode_000/entry_trace.jsonl)

| 序号 | Stage 边界 | 相对时间 ms | 当时持有的 Stage wrapper |
|---:|---|---:|---|
| 1 | STAGE_OPEN_REQUEST | 0 | NOT_AVAILABLE |
| 2 | STAGE_OPEN_REQUEST_RETURNED | 31 | NOT_AVAILABLE |
| 3 | OPENED_CALLBACK_ENTERED | 125 | NOT_AVAILABLE |
| 4 | DEMO_CREATE_ENTERED | 125 | 0x1fe2b91a1f0 |
| 5 | DEMO_CREATE_RETURNED | 4047 | 0x1fe2b91a1f0 |
| 6 | FIRST_SOURCE_UPDATE_ENTERED | 4078 | 0x1fe2b91a1f0 |
| 7 | FIRST_SOURCE_UPDATE_RETURNED | 4078 | 0x1fe2b91a1f0 |

Stage 观测范围的 **LAST_PERSISTED_EVENT** 与 **LAST_CONFIRMED_RETURN** 均为序号 7。序号 2 仅确认异步请求返回。后续已有场景核验和停驻收据：Stage ID **9223020**，根层 `anon:000001FD82E4CA90:World1.usd`，generation 1，物理场景 `/World/physicsScene`。原入口记录 `stage_elapsed_s=5.921`、7 次 Stage outer update，Host 从 Episode 启动到首次停驻为 **7.034 s**。两段计时起止不同。[Stage 结果](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/episode_000/result.json) · [原生 journal](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/episode_000/probe_trace.jsonl)

组合 Stage 回读通过，含 3 个 articulation、24 个刚体、21 个关节、35 个 collider 和 1 个物理场景。工件 `/World/Workpieces/AircraftSkinWithFrame` 及静态三角网格碰撞均有回读，原 OBJ SHA-256 为 `9e779f2cfddbb2e9a60691217d2abb7bb780ecb2f5661c666397c55bf6119dc7`。运行初态携带的 50 个任务 goal hash 和完整 scenario 与 pilot 一致。三套 link_6 Camera 分别绑定独立 `CR12_R0/R1/R2_Capture` Render Product，隔离检查通过，三套均在 ready_off 初始化。PhysX 读回为 120 Hz、Asynchronous、GPU/TGS、Fabric off。首个停驻为 pre/post=1/1、pending=0、0.008333334 s，原生机器人采样 journal #242–244；三套 mounted adapter、readiness controller 和每机 source receipt 记录了真实 view、控制器一致性及关节/target/FK 检查。首块 Authority 将 t2 绑定至 r2。[原生场景与控制来源](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/episode_000/probe_trace.jsonl) · [初始化资源身份](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/training.json)

## 两个 Native D12 与 Reviewed HAPPO

唯一 Episode 成功构造 10 个独立 Actor 和 1 个集中 Critic，57,562,377 参数，Actor/Critic 输入 19,751/19,741 维，动作 301 维，构造 0.796 s。完整 `10×301` 历史掩码中，前 3 个 robot 和前 50 个 task 有效，task padding 50–299 未进入 Resolver，容量动作 300 映射为 Actual NO_CLAIM 50、decoded −1。相机初始化和停驻先于训练模型构造。[学习器与槽收据](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/training.json)

| 槽 | 决策来源 Physics step | 业务起止（终点计入） | 墙钟 | 有效 Actor | 容量 raw 前三位 | Actual raw → effective | Authority / Ledger 键尾 | Reward |
|---|---:|---|---:|---|---|---|---|---:|
| 1 | 1 | (2,14]，12 步 | 21.501 s | 0、1、2 | 300, 300, 2 | 50,50,2 → −1,−1,2 | 1 / (0,0,0) | −0.0004 |
| 2 | 14 | (14,26]，12 步 | 7.057 s | 0、1 | 300, 300, −1 | 50,50,2 → −1,−1,2 | 2 / (0,0,1) | −0.0004 |

两个槽共用同一 Episode namespace 和 `bounded-happo-before-update-1`。两个槽的 Actor 0/1 logprob 依次为 (−0.700489, −0.693956)、(−0.700131, −0.694909)。Actor 2 首槽为 −0.687570，次槽按 Authority 原绑定强制保留 t2，原始策略样本为 −1/null，历史合法集合为 {2}。Actor 3–9 两槽均为 −1/null、空合法集。首槽三个真实 Actor 的合法集分别为 {0,300}、{29,300}、{2,300}。两槽均无 Complete、Release 或 terminal，仅有时间惩罚。两笔 Reward Ledger、两笔唯一 bounded collector 键、两笔 Critic slot 与原 journal 对齐；`NEXT_CURRENT` bootstrap 两次。业务起点为 Physics 2，记录的 24 个 interval 逐步解析出 **72/72** 个三机原始采样引用，robot、序号、Physics index 和实际 sim_time 全部匹配。初始化 Physics 1 和建立业务原点的 Physics 2 单列。最后业务停驻在 Physics 26，0.216666678 s。[原生 interval 与 Authority](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/episode_000/probe_trace.jsonl) · [行为和奖励](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/training.json)

原 R3-B Reviewed 路径完成 S0–S10，事务摘要 `e2e6df5bb88d2936b0ed8321196823cbb082904ece1956e38de9dcb2f3cf7259`，耗时 **8.955 s**。更新前后的停驻签名全等。Actor 样本数为 `[2,2,1,0,0,0,0,0,0,0]`，三个有资格 Actor 各一步且权重发生变化，另外七个跳过；Critic 使用两槽更新一步，Critic 和 ValueNorm 均发生变化。Actor 顺序为 `[0,1,7,8,4,5,6,3,9,2]`，Sequential Factor 链相接，off-DVM 恰为 1，跳过 Actor 保留此前累积。Collector 计量为 2,646,860 B。离线从容量 raw int64、logprob float32（null 恢复为 NaN）与完整 bool 掩码重算两槽 SHA-256，逐槽等于采样摘要及 Reviewed 后历史摘要。[Reviewed 收据](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/training.json)

## Checkpoint、退出与审阅边界

S10 时 Episode 仍活跃，原 R3-C 写出 **1 份 optimization_state**，无强制 reset。写入 1.891 s，含指针、manifest、语义和 progression 文件在内共 **28 个文件，397,418,687 B**。Manifest SHA-256 为 `62b246e97edd66891b1429631b37c059bd84e5a57c1eed8ba77ab75e16207ee4`。[checkpoint 入口](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/checkpoint_1/latest.json) · [manifest](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/checkpoint_1/generation_00000000/checkpoint_manifest.json)

独立 CPU 解释器通过原 `BoundedOptimizationState.load`、`validate` 及既有 `audit_restore` 严格读回，在创建 Episode 前结束。读回和比较耗时 1.274 s。逐张量核对 10 个 Actor、10 份 Adam 参数组与状态、Critic/Adam、ValueNorm、continuation 和 Torch CPU RNG。3 个活跃 Adam 有矩状态，7 个零步 Adam 有完整参数组、矩状态为空。恢复后所有 Actor 与 Critic 的 LR 均为 0.0004375；已完成更新 1、下一更新 2、线性 LR 位置 2/总调度 8，actor order seed 20261114 → 20261115。容量、schema、codec、Actual M3/N50、任务身份、Episode 来源、两笔历史键、S10 与 manifest 均通过原语义校验与收据对照。离线读回未消耗下一个训练槽。[严格读回实现与比较](../../../../../../../../source/isaaclab_tasks/test/test_cr12_unified_capacity_training.py) · [保存语义配置](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/checkpoint_1/generation_00000000/semantic_config.json)

Job 总墙钟 **66.516 s**，启动 1 次、退出码 0、forced=false、remaining=[]。本轮时间窗（本地 09:51:50–09:53:10）Windows Application Error 1000 共 0 条，未发现 PID 29776 对应的 CrashDumps 文件。子进程收尾前工作集 6,183.27 MiB，当时记录峰值 6,185.27 MiB。RTX 4060 Ti 整卡容量 8,188 MiB，整卡已用显存离散取样为 09:51:16 的 1,505 MiB、09:52:00 的 1,888 MiB、09:52:10 的 2,526 MiB、09:52:16 的 2,547 MiB、09:52:57 的 2,704 MiB、退出后 09:53:25 的 1,506 MiB。进程独占 VRAM 峰值为 UNKNOWN。[Job](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/owner.json) · [子进程状态](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/native.json) · [原始 Console](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/console.txt) · [本机原始 Kit 日志](<C:/isaacenvs/isaac45_harl/lib/site-packages/omni/logs/Kit/Isaac-Sim/4.5/kit_20261121_095156.log>)

收尾单列：`closing_outer_updates=1`，timeline stop 返回，STOPPED 已观测，三套相机释放均 complete，private source exit 返回并释放视图与订阅。整个 entry trace 的最后持久化事件为 `app_close_call_begin`，其前最后一次结果写盘已返回。**UNKNOWN_AFTER_LAST_RECORD** 包括 Python `app.close()` 的正常返回及返回后的时钟。Episode 结果快照保留历史 recorder 的 `RUNNING / M2N4_INTEGRATED_DEMO_PREFIX_ONLY` 字段；训练结论取 Host 的两槽/S10/manifest 和独立读回，退出结论取 Job。[收尾 trace](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/episode_000/entry_trace.jsonl) · [资源释放](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/episode_000/result.json)

| 审阅状态 | 证据边界 |
|---|---|
| IMPLEMENTED / CPU_VERIFIED | 七个 Stage 埋点和两项新测试；同一工作树上七项 CPU 回归通过。 |
| NATIVE_VERIFIED | 本次 E1/M3/N50 + 10/300 的首个停驻、K2、S10 和完整 checkpoint；保存状态另经 CPU 严格读回。 |
| PARTIALLY_VERIFIED | 关闭已证实到 App.close 调用入口和受管树清空，Python 返回未获收据。 |
| DIAGNOSIS_ONLY / UNKNOWN | 原 C3-C-B 已证实访问冲突，R1 保留线程栈定位；具体 graph/node/object、失效原因以及本轮成功的原因未知。 |
| KNOWN_BLOCKER | 历史访问冲突曾阻断首次 C3-C-B。本轮短测通过，故障复现条件仍未建立。 |
| NOT_VERIFIED | 跨次启动稳定性、Native Resume、长训练、收敛与完整 N50 扫描表现。10/300 为开发容量，H120/K2 为短测配置。 |

本轮已取得既定单次 10/300 Native 训练闭环的所有技术收据。下一步最小行动为 **GPT 独立审阅**本次 Stage 时序、两个槽的来源与 Authority 键、S10 和 checkpoint manifest，并与首次失败及 R1 转储并列核读。任何后续稳定性试验或训练需另定范围。本轮到此停止。
