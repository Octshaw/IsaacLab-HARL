# S3-C3-C-C Native Checkpoint Resume and Cross-Actual Continuation Report

2026-11-21，Asia/Shanghai。**NATIVE_VERIFIED**。R2 的真实 M3/N50 Native checkpoint 在新 Headless 进程中经 R3-C 完整恢复。同一组容量 10/300 的模型在新 M2/N4 物理 Episode 上取得两个完整 D12，并从全局更新 1 推进到 **更新 2、S10**。新 checkpoint 经独立 CPU 进程严格读回。已在新 Actual 中移除的 Actor 2 保留了全部权重、原 Adam 矩和历史 step 1。全程启动 **1 次 App**，父目录 28 个文件的字节摘要在运行前后全部相同。[父指针](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/checkpoint_1/latest.json) · [Native 恢复收据](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/resume_load.json) · [训练收据](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/training.json) · [子指针](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/checkpoint_2/latest.json) · [独立读回](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/repro/readback.json)

## 输入身份与恢复顺序

| 项目 | 父运行 | 本轮新运行 |
|---|---|---|
| 物理 Episode | R2，PID 29776，E1/M3/N50，Layout-B 技术 Pair | PID 15028，E1/M2/N4，原 staggered 场景、初态、合法 Pair 与执行站位 |
| 模型 | 10 个独立 Actor、1 个集中 Critic，57,562,377 参数 | 同一组优化参数；Actor/Critic 输入 19,751/19,741，动作 301 |
| Episode namespace | `20261121_s3_c3_c_b_r2_stage_boundary_attempt_01_episode_000` | `20261121_s3_c3_c_c_native_resume_attempt_01_episode_000` |
| Taskset SHA-256 | `5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e` | `f2abd958fc1b2dc911f7d294c4ba6f376b68a73d2af04773c0f784e9ebf07d7b` |
| 源文件与场景 | R2 冻结的 N50 与原工件 | `cr12_shared_task_m2n4_staggered_multidirection_v1`，场景文件 SHA-256 `74cc14b45f956e8105515e3cf6526626fdcd684d4c8c51c42519482cba8910d3`，四个目标和完整场景合同与 C3-B-R1 一致 |
| 训练配置 | fresh，H120，K2，更新 1 | resume，H120，K2，仅追加 1 次更新，总调度 8，原 order seed base 20261114 |

版本化配置指向父 checkpoint 根目录。R3-C 通过该根的 `latest.json` 解析 `generation_00000000`。父类型为 `optimization_state`，共 397,418,687 B，manifest SHA-256 为 `62b246e97edd66891b1429631b37c059bd84e5a57c1eed8ba77ab75e16207ee4`，与 R2 Native 训练收据相符。新配置以原 M2/N4 scene contract 为准，未传入 execution override；该场景原业务间隔上限为 20,580，H120 符合其合同。H 为 Episode 业务预算，K2 要求两笔完整 D12。[本轮配置](../../../../../../../../scripts/environments/configs/cr12_bounded_training_10_300_m2n4_native_resume_v1.json) · [父代 manifest](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/checkpoint_1/generation_00000000/checkpoint_manifest.json) · [本轮冻结输入](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/pilot.json) · [原 M2/N4 场景](../../../../../../../../logs/scan_assignment/20261121_s3_c3_b_r1_headless_camera/attempt_01/pilot.json)

实际顺序为 App ready → 建立 10/300 模型 → `BoundedOptimizationState.load` → 写入恢复收据 → 在 `torch.random.fork_rng(devices=[])` 内创建新 Native Episode → 校验 Actual/Capacity → `begin_rollout(restart=True)` → 首次 Actor 采样。恢复模式未调用 fresh 分支的 `manual_seed`。全部 Actor 与 Critic 的参数和 Adam 先于 Stage 构造完成恢复，R3-C 同时恢复 ValueNorm、声明的 Torch CPU RNG、顺序种子、Actor 样本数、消耗过的 rollout 来源和全局 progression。两代严格语义配置逐字段相等，包括 policy schema `2103af6745625a09c3637c92d0e5ab007976ae4d2ce4367b55ea4b08d5a64b96`、slot 顺序、codec、Reward、K/E、GAE 和 LR 调度。[训练入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [R3-C 恢复合同](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_checkpoint.py)

## 工作树与 CPU 前检

`main` 起止 HEAD 为 `893dd77a318cb922add1e620453fca3137e89353`，领先本地 `origin/main` 引用 3 个提交，索引为空。起点继承 Camera、demo spec、Layout-B、Bridge/Fixture/Handoff/Runtime/Scene、共享场景、两个 carrier 入口、容量模型/表示、测试与导航的工作树修改，以及训练 driver/config/host、训练入口、配置、技术 Pair 文件、R2 测试和当日报告等未跟踪内容。11 月 18 日历史报告副本的删除在起点已存在。沿用 S3 v0.2、规模 v0.2.1、bounded Independent HAPPO v0.3、C0 R1/R2/R3-A/B/C、C1 Horizon Last Slot 与 C3-A driver。[M2 原生基线](LIFECYCLE_MRTA_S3_C3_B_R1_HEADLESS_CAMERA_EXTENSION_REPAIR_AND_NATIVE_RETEST_REPORT.md) · [C3-C-A 跨 Actual CPU 基线](LIFECYCLE_MRTA_S3_C3_C_A_10_300_UNIFIED_CAPACITY_TRAINING_INTEGRATION_REPORT.md) · [R2 原生父运行](LIFECYCLE_MRTA_S3_C3_C_B_R2_STAGE_BOUNDARY_OBSERVATION_AND_NATIVE_TRAINING_RETEST_REPORT.md)

**IMPLEMENTED**。新增本轮版本化 JSON，在现有训练入口补充三项取证：R3-C 成功返回后立即持久化父代路径及模型/Adam/ValueNorm/RNG 摘要；新 Episode 初始化后记录学习 RNG；独立 child root 按已发布 generation 写父来源文件。来源文件记录父、子 manifest 摘要，位于严格 generation 目录外。R3-C 发布格式、校验器、HAPPO、Reward、Authority/Resolver、控制器与 0.035 rad 检查均沿用原实现。未增加采样、物理、恢复或退出准入条件。

**CPU_VERIFIED**。在 `C:/isaacenvs/isaac45_harl/python.exe -B -X utf8` 下执行本阶段 `repro/preflight.py`。经真实 R3-C 加载与张量比较验证父代全部 10 个 Actor/Adam、Critic/Adam、ValueNorm、完整 continuation 和 progression。核对父代的三个有状态 Adam 与七个空 Adam、原样本计数 (2,2,1)、累计两槽和 LR。随后以 M2/N4 CPU fixture 核对新 namespace、一次中断、无附加 reward/terminal、唯一训练 owner、10×301 mask 和动作映射，收满两个合成槽即在 optimizer 前停止。另运行 Host 的 `test_parked_update_permission_and_partial_slot`，1 passed，5.89 s。CPU 未重跑跨进程学习实验，Native 结果来自下述独立物理进程。[前检脚本](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/repro/preflight.py) · [父文件哈希与严格恢复快照](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/repro/preflight.json)

唯一一次原生命令使用上述解释器和 `-u`，运行 `scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01 --config scripts/environments/configs/cr12_bounded_training_10_300_m2n4_native_resume_v1.json`。原私有 userConfig、headless rendering experience、enable_cameras 和 D3D12 参数均保留。

## 新物理 Episode 与优化重启

App 构造 17.373 s，GPU 0、Vulkan=false、Camera SDK `isaacsim.sensors.camera-0.2.9`。模型建立 1.005 s，R3-C load 0.762 s。新根层为 `anon:00000209062AE050:World1.usd`，物理场景为 `/World/physicsScene`。本机两个独立进程碰巧都给出数字 Stage ID 9223020；新 PID、不同根层、新 namespace、两机初态收据共同标识本轮实例。入口 Stage 用时 4.391 s（7 个 Stage outer update），Host 启动 Episode 到首次停驻 4.936 s。场景和几何核验通过：2 台 CR12、16 个刚体、14 个关节、23 个 collider，4 个原 staggered demo 扫描面（t0–t3）；该场景的独立 `workpiece` 字段为 null。两套 link_6 Camera 与独立 `CR12_R0_Capture`、`CR12_R1_Capture` Render Product 通过隔离检查。Physics 为 120 Hz、GPU/TGS；首个停驻 pre/post=1/1，pending=0，sim_time=0.008333334 s，两机初态分别来自 journal #171、#172。[Stage/几何证据](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/episode_000/result.json) · [原生 journal](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/episode_000/probe_trace.jsonl)

父 Episode 在保存时活跃。新 checkpoint 的 continuation 持有 **一次** `optimization_restart`，前源为父代 final_source，新源为 M2/N4 初始 transition generation −1，两者可分别追溯到各自任务映射。旧 Episode 只登记 interrupted=1、generated_reward=0、generated_terminal=false；无旧业务终态、Complete、Release、Horizon 截断或失败事务。新 Stage 从源采样和新的 Authority domain 起步，旧物理状态、控制器句柄、Camera、绑定和任务占有均未恢复。新源身份的建立与学习 RNG 隔离：load 后及新 Episode 建立后的 RNG 摘要同为 `e19d338ca049e50abd68ecc7e196ad79da20bce9b77afa33218720dca8318fc5`。[原生加载收据](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/resume_load.json) · [restart 与两槽收据](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/training.json)

## 两个原生 D12 与 Global Update 2

新 rollout 的行为版本为 `bounded-happo-before-update-2`。初始决策源 Physics 1，业务原点 Physics 2（0.016666668 s）。容量 robot slots 0–1、task slots 0–3 有效；其余 robot slots 两槽均无 proposal、logprob 或 DVM，task slots 4–299 均非法。表中动作只列出两个实际机器人；Ledger/Collector 完整键的前缀为本轮新 namespace。

| 槽 | 业务 Physics（终点计入）/ 终点 sim_time | 有效 DVM / 历史合法动作 | 容量 raw / logprob | Resolver raw → decoded/effective | Authority / Ledger 键尾 | Reward / 墙钟 |
|---|---|---|---|---|---|---|
| 1 | (2,14] / 0.116666673 s | r0、r1 / {0,1,300}、{0,2,3,300} | [0,300] / [−1.088318,−1.374146] | [0,4] → [0,−1] | 1 / (0,0,0) | −0.0004 / 12.607 s |
| 2 | (14,26] / 0.216666678 s | r1 / {0}、{2,3,300} | [−1,3] / [null,−1.101969] | [0,3] → [0,3] | 2 / (0,0,1) | −0.0004 / 8.309 s |

首槽实际走过 policy NO_CLAIM 300 → Resolver NO_CLAIM 4。次槽 r0 按 Authority 继续 t0，该行未贡献 Actor 样本。两个完整 D12 各 12 步，两笔 Authority facts consume token 为 0、1。独立复核逐一解析 **48/48** 个两机原始反馈引用，对齐 robot、journal sequence、Physics index 和 sim_time。两笔唯一 Ledger/Collector 键与 Reviewed 输入相同，两个 Critic slot 均采用 NEXT_CURRENT bootstrap。两个槽的 raw、逐 Actor logprob 和完整 bool mask 独立重算摘要，与采样时及更新后保留的摘要一致。无 Complete、Release、terminal，奖励合计 −0.0008。[原生采样](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/episode_000/probe_trace.jsonl) · [训练收据](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/training.json)

原 R3-B 事务经过 S0–S10，于最后停驻处完成 **Global Update 2**，更新前后物理签名相等。更新耗时 10.648 s，事务摘要 `d76062f89bcaee99cb10c8bd040cc449b225c58206a68d64d154665399193cd2`。Sequential Factor 顺序为 [3,5,8,2,7,1,6,0,9,4]，链相接、off-DVM 恰为 1、skip 保留先前累积。Critic 使用本轮两槽，累计 step 1→2；Critic 权重、Adam 和 ValueNorm 均发生变化。累计消耗 D12 为 2→4，两个进程的四个槽通过各自 namespace 区分。

| Actor slot | 本轮有效样本 | 累计样本 | Adam step 父 → 子 | 独立读回 |
|---|---:|---|---|---|
| 0 | 1 | 2 → 3 | 1 → 2 | 权重和 Adam 矩更新 |
| 1 | 2 | 2 → 4 | 1 → 2 | 权重和 Adam 矩更新 |
| **2** | **0** | **1 → 1** | **1 → 1** | 权重逐张量相等，12 组已有 Adam 状态全部相等 |
| 3–9 | 各 0 | 各 0 → 0 | 各 0 → 0 | 各 slot 权重相等，保留各自空 Adam 状态 |

Actor 2 的父子 Adam 内部状态摘要均为 `56bdd501f8ce7eb80a1724ee0e2e5af515a41017c31abae52e5c9d94333d18b4`。其参数组 LR 随全局调度从 0.0004375 推进到 0.000375，与其余 Actor 及 Critic 相同；参数组 LR 的推进与分量发生 Adam step 可分别验证。Actor order seed 由父更新 20261114 推进到本次 20261115，下次为 20261116。子代 completed=2、next=3、LR 位置 3、总调度 8。真实采样后 Torch CPU RNG 摘要推进到 `359a1b36d308fbcb6e36633591eaf47e597e19f25ecd8e7b9626a4c7720236b6`。[按 slot 的父子对照](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/repro/readback.json) · [子代进度](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/checkpoint_2/generation_00000000/progression.json)

## 子代发布、严格读回与关闭

S10 时 M2/N4 Episode 仍活跃，保存 `optimization_state`，耗时 1.530 s。子 manifest SHA-256 为 `92fbcef4724485a7eb8059ec4c03fa1e597bbce9dbafecf667085642ff69f09a`。新根为本轮 `checkpoint_2/`，其首次发布按 R3-C 原规则也编号 `generation_00000000`。父子代由不同的根、manifest 摘要及全局进度唯一标识。严格 generation 与指针合计 **397,411,967 B**，另有 356 B 的来源文件。来源文件在 generation 外，独立审阅已按内容核对其父、子摘要；R3-C 内部保留旧源、新源和 restart 事实。[子代 manifest](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/checkpoint_2/generation_00000000/checkpoint_manifest.json) · [父子来源文件](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/checkpoint_2/generation_00000000.resume_origin.json)

Native 退出后另起 CPU 进程执行 `repro/readback.py`。它使用 R3-C 严格加载子代，在创建物理 Episode 或采样前结束，通过原 `validate` 与逐张量比较核对全部 10 个 Actor/Adam、Critic/Adam、ValueNorm、RNG 和 progression。它还核对了 Native 刚恢复时的全部模型/优化器摘要与前检中从父代严格恢复的摘要相等、父目录字节未变、Actor 2 及所有缺席 slot 的保留情况，以及原生 source 与训练收据。原始 checkpoint 和日志均保留在本机被 Git 忽略的目录，新的 checkout 需要另外取得父代文件才能使用此版本配置。[读回脚本](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/repro/readback.py) · [读回结果](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/repro/readback.json)

Job 记录 app_launch_commands=1、forced=false、exit_code=0、remaining=[]，总耗时 61.406 s；本次未发生致命访问冲突。收尾前工作集 6,177.59 MiB，记录峰值 6,179.66 MiB。RTX 4060 Ti 整卡容量 8,188 MiB，启动前 14:39:19 已用 1,562 MiB，退出后 14:40:30 已用 1,570 MiB；无本次进程级 GPU 峰值。26 次 playing outer update 中，Physics 1 为初始化，2 为业务原点，(2,26] 为训练。另有 1 次 closing outer update。timeline stop 返回、STOPPED 已观测，两套相机释放 complete、private source cleanup 返回。最后的 entry trace 为 `app_close_call_begin`，Python `app.close()` 返回 **UNKNOWN**。Episode 快照保留原 recorder 的 RUNNING / PREFIX_ONLY 标识；实际训练结论取 Host、S10 和 checkpoint，进程退出结论取 Job。[App 状态](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/native.json) · [Job](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/owner.json) · [关闭 trace](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/episode_000/entry_trace.jsonl) · [Console](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_c_native_resume/attempt_01/console.txt) · [本机 Kit 日志](<C:/isaacenvs/isaac45_harl/lib/site-packages/omni/logs/Kit/Isaac-Sim/4.5/kit_20261121_143928.log>)

## 审阅结论与后续系统问题

| 分类 | 本轮边界 |
|---|---|
| IMPLEMENTED | 版本化 resume 配置、加载摘要与独立根的父子追溯。 |
| CPU_VERIFIED | 原生父代严格恢复、M2 配置预检及原生子代退出后的严格读回。 |
| NATIVE_VERIFIED | 新进程以同一容量从 M3/N50 切换至新 M2/N4 Episode，取得真实 K2、全局 Update 2 和子代 checkpoint。 |
| PARTIALLY_VERIFIED / UNKNOWN | 关闭已证实到 App.close 入口和受管树清空；Python 正常返回与进程级显存峰值未知。 |
| KNOWN_BLOCKER | 本次续训事务无阻断。历史 M3/N50 Stage 访问冲突的触发条件仍未知。 |
| NOT_VERIFIED | 更长原生序列的反复启动/恢复稳定性、长期资源趋势、正式 N50 执行覆盖、扫描完成率和策略效果。 |

单次跨 Actual 原生优化连续性成立。进入更长训练前仍需独立审阅本轮父子指针、中断记录、Actor 2 对照和两个原生槽；后续系统验证应覆盖多次恢复和长时资源表现，并明确正式场景的任务执行覆盖。父代 M3/N50 的三个技术 Pair 仅支撑该次技术验证。本轮到此停止，等待 GPT 独立 Review。
