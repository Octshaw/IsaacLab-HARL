# S3-C3-C-A 10-300 Unified-Capacity Training Integration Report

2026-11-21 · **CPU_VERIFIED** · 单环境、单种子、合成物理反馈 · 待独立审阅

容量 10/300 的 57,562,377 参数模型完成了两次真实 Reviewed HAPPO 更新。进程 A 在 Actual M3/N50 上更新并保存完整优化状态。进程 B 在读取该状态后创建 M2/N4 新 Episode，以同一容量推进到全局更新 2。M3/N50 Native 入口已完成软件接线，本轮 Isaac App 启动数为 0。

## 基线与实施

起点为 `main`，HEAD `893dd77a318cb922add1e620453fca3137e89353`，领先本地 `origin/main` 引用 3 个提交，索引为空。开发使用当时的实际工作树，包括既有的 C3-A/B 未跟踪训练模块、入口、测试和近期报告，已修改的 Bridge、Runtime、Handoff、两个 carrier 入口及两份导航，以及先前删除的一份 11 月 18 日诊断报告副本。本轮保留这些状态，没有暂存或提交。10/300 是本阶段开发容量，论文最终上限仍待研究决定。[C3-C 设计基线](LIFECYCLE_MRTA_S3_C3_C_FORMAL_CAPACITY_AND_M3N50_NATIVE_TRAINING_READINESS_DESIGN_REPORT.md)

| 源码或配置 | 本轮实施与复用 |
|---|---|
| `_cr12_bounded_training_config.py` 和两份 `cr12_bounded_training_*.json` | 统一提供有序 Actual 身份、规范 taskset、容量、场景、H、K、本次更新数、总调度长度、seed、fresh/resume、checkpoint 输入输出和独立执行文件。 |
| `run_cr12_native_bounded_training.py`、`_cr12_native_bounded_training.py`、`_cr12_bounded_continuous_training.py`、`_cr12_demo_spec.py` | Supervisor 冻结配置，子进程和既有管理预算读回同一场景。Host 复用 C3-B-R1 headless Camera 配置和物理边界暂停；C3-A 独占收集并在完整 K 后调用 R3-B、R3-C。记录全局序号、来源、行为摘要、阶段收据与耗时。 |
| `assignment_bounded_policy_representation.py`、`assignment_bounded_policy_models.py` | 复用 R1 容量投影和 R2 独立 Actor/集中 Critic 工厂，提取同一 schema 构造过程，使恢复可先创建空目标网络再严格加载。模型绑定新 Episode 时复查 schema、实际有序映射和 H。 |
| `_cr12_layout_b_scenario.py`、`_cr12_layout_b_profile.py`、`_cr12_shared_task_scenario.py` | 复用原 N50 CSV、注册、目标和 C2 执行输入编译器。正式训练合同依据显式 Pair/站位和 H 配置每机资源，保留完整运输计划的准入余量。可按训练身份重建。 |
| `_cr12_multi_robot_scene.py`、`_cr12_multi_robot_fixture.py`、`_cr12_multi_robot_runtime.py`、`_cr12_multi_robot_bridge.py`、`_cr12_camera_capture.py` | 按 Layout-B 几何选择工件、碰撞资源和场景来源收据；按运行模式选择探针或训练 owner。Camera 读取该场景请求额度，沿用既有采集时序。 |
| `test_cr12_unified_capacity_training.py`、`test_cr12_layout_b_integration.py` | 两个独立 CPU 解释器复用真实 Bridge、Authority、Resolver、Ledger、C3-A/B 与 R1–R3-C。fixture 提供合成位姿、设备和时钟；构造测试设备时可将唯一 Bridge 交给训练 Host。 |

[开发配置](../../../../../../../../scripts/environments/configs/cr12_bounded_training_10_300.json) · [原短测配置](../../../../../../../../scripts/environments/configs/cr12_bounded_training_pilot.json) · [训练入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [CPU 测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_unified_capacity_training.py)

## 两个进程的实际学习事务

主取证使用 CPU、Torch 2 线程、seed 20261114、E1、H120、K2、8 步 LR 调度，每个进程各执行一次更新。每个容量模型包含 10 个独立 Actor、1 个集中 Critic，输入分别为 19,751 和 19,741 维，每 Actor 的动作维度为 301。有序前缀映射保留 robot-valid、task-valid；容量 NO_CLAIM 为 300，Actual Resolver 分别取 50 和 4。

| 观测 | A · M3/N50 | B · 从 A 恢复至 M2/N4 |
|---|---|---|
| 全局更新、行为版本编号 | 1 | 2 |
| 两个完整 D12 的合法 DVM 槽 | 第一槽 0/1/2，第二槽 0/1 | 第一槽 0/1，第二槽 1 |
| 当次有效样本数，按 Actor 0–9 | 2,2,1,0,0,0,0,0,0,0 | 1,2,0,0,0,0,0,0,0,0 |
| 更新后各 Actor Adam step | 1,1,1,0,0,0,0,0,0,0 | 2,2,1,0,0,0,0,0,0,0 |
| 集中 Critic 当次样本数 / 累计 step | 2 / 1 | 2 / 2 |
| 实际发生变化的组件 | Actor 0–2、Critic、ValueNorm | Actor 0–1、Critic、ValueNorm |
| Actor 顺序 | 0,1,7,8,4,5,6,3,9,2 | 3,5,8,2,7,1,6,0,9,4 |
| R3-B 完成边界 / 累计 D12 | S10 / 2 | S10 / 4 |

采样时保存的 policy raw、behavior logprob 和动作 mask 在 Resolver 与更新前后通过摘要比对。原 codec 将容量动作映射至 Actual，测试检查 padding task 在真实机器人上全部被屏蔽、无效机器人 DVM 为假、Resolver 输入在 Actual 域内。R2 的调用计数回归还覆盖 forced/inactive 行直接跳过 Actor。R3-B 使用原 S0–S10 路径；10 个顺序段的 factor 收据可逐段比对，非 DVM 比率为 1，跳过段保留累积 factor。R3-B 的原数值回归另用真实更新校验 factor 与 logprob。主取证共 4 个 D12、48 个合成反馈 intervals，每槽由原 Ledger 结算 −0.0004，均无 completion。奖励仍为 ΔN_complete − 0.004 × Δτ_seconds。

## Checkpoint 与恢复边界

A 在活跃 Episode 的 S10 静止边界写入 R3-C `optimization_state`，generation 0。保留 28 个文件，合计 **397,418,687 字节（379.01 MiB）**。主证据 manifest SHA-256 为 `3465e9b389d3224d369eb61a45e854b80aec2e35c0ef3d12a22f378bc0b9471f`，B 加载摘要一致。两进程共用 policy schema `2103af6745625a09c3637c92d0e5ab007976ae4d2ce4367b55ea4b08d5a64b96`。

R3-C 保存容量、slot 顺序、codec、有效性和映射协议、训练参数、LR 调度、ValueNorm、各 Actor 与 Critic 权重及 Adam、消耗来源和 RNG。A 保存后的 progression 为 completed=1、next=2、linear LR position=2、total=8。独立恢复核验逐张量比较所有网络、Adam（含 param group 的 LR、step、moments）、ValueNorm、continuation、Torch CPU RNG、下一次顺序种子和 progression。3 个 Actor Adam 有历史，7 个保持空；B 新 Actual 不含的 Actor 2 保留已训练状态。4/8 目标拒载 10/300 文件，且未进入 Episode 创建。原负例还覆盖错误 schema、codec、slot 顺序和不完整文件。

B 在加载完成后才建立未步进的 Actual Episode。Host 初始化位于独立的 Torch CPU RNG 上下文，返回时恢复学习器的 RNG 位置。restart 收据记录旧 M3 来源和新 M2 来源、旧活跃 Episode 中断 1 次、额外 reward 0、额外 terminal 0。全局序号接续为 2。B 的输出配置关闭 checkpoint，仅保留 A 的一份完整文件。逐组件与 factor 的重复验证使用系统临时目录，完成后释放临时 checkpoint。

## 场景、Pair 与入口

开发配置选择 `layout-b-training`、M3/N50、10/300、H120、K2、1 次更新；旧试点配置保留 M2/N4、4/8、H24、K3、2 次更新。训练入口参数为 `attempt --config 配置文件 --execution-file 版本化执行文件`，attempt 沿用仓库内运行组下的 `attempt_01`。配置文件中的相对 checkpoint 输入和 execution_file 相对于配置目录，CLI 的执行文件相对于调用目录，checkpoint 输出相对于 attempt。恢复时设置 `mode=resume` 与 `checkpoint_input`，复用原 schema、K、seed 和 LR 调度，`updates` 表示本次追加数。实际构造了 supervisor 冻结输入和子进程管理环境，验证停在创建原生作业之前。

| 输入身份 | A 主取证 |
|---|---|
| 规范 N50 taskset SHA-256 | `5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e` |
| Layout-B 基础场景 JSON SHA-256 | `df98551e855e1a364db077c1a8ef18aff6bfbb50adb80a41c94304eda33310f5` |
| 工件 SHA-256 | `9e779f2cfddbb2e9a60691217d2abb7bb780ecb2f5661c666397c55bf6119dc7` |
| 临时执行配置规范 SHA-256 | `983a1589ec7f901406cf05f54167a82bef08d6bd3077b787a04fef1e0d926bf0` |
| Actual 映射 | cr12_0–2，原任务 0–49，按序映射到容量前缀；R3-C 记录每槽实际实例和映射身份 |

训练场景标记 `BOUNDED_TRAINING`，沿用 C2 基础几何 ID 和三机工件资源；C3-A Episode 唯一持有 proposer、Collector 和 Ledger。原 Probe 仍独立使用 `PROBE_ONLY`、自己的 Collection 及原请求终止语义。CPU 测试重建训练身份，检查三机和 35 个碰撞体的**场景合同**，并仅移动一个站位，验证执行摘要改变、50 个目标和规范 taskset 摘要保持一致，旧执行身份被拒。USD Stage 实际加载须另取 Native 证据。

A 的临时 Pair 只有 r0/t0,t4、r1/t1,t5、r2/t2,t6，来源字段为 `SYNTHETIC_CPU_FIXTURE_ONLY`。原 49 个 SUPPORTED_CANDIDATE、101 个 UNDETERMINED、t23/t43 缺粗筛候选及 r1/t29 已知高构型执行阻断维持原证据等级。正式开发配置将 execution_file 留空，运行时独立传入选定的有版本 Pair/Station 文件。保留已有 identity、mask、exactly-once 与 checkpoint 正确性条件。本轮没有新增研究或物理门槛，也没有修改 Authority、Resolver、HAPPO 数学、控制器、速度、力矩、0.035 rad 检查或原始 CSV。

## CPU 资源实测与复现

| 主取证，Windows CPU | A（PID 36148） | B（PID 18688） |
|---|---:|---:|
| 模型构造 | 1.997 s | 1.805 s |
| K2 Actor storages + Critic buffer 逻辑数组 | 2,646,860 B | 2,646,860 B |
| Reviewed Update 耗时 | 9.299 s | 11.110 s |
| 进程峰值工作集 | 1,348.40 MiB | 1,361.78 MiB |
| 进程末工作集 | 1,346.42 MiB | 1,342.50 MiB |
| R3-C I/O 耗时 | 保存 1.603 s | 加载 0.738 s |

Collector 计数按数组对象身份去重，涵盖 10 个 Actor storages 和 Critic buffer 的直接数组；视图按逻辑大小计，整进程指标另列。更新计时包围 `state.update`，与采样、checkpoint 写入和独立校验分开。每个进程仅一次更新，末工作集低于各自峰值；长期单进程内存累积为 NOT_VERIFIED。数字不作为资源准入阈值。

在仓库根目录用现有 Isaac45 HARL Python 执行以下 **CPU** 入口。首条命令要求使用新的输出目录，组内 A/B 分别写入运行 JSON；第二条运行同一跨进程测试、场景身份与无 App 的 supervisor 检查。

```powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 -u source/isaaclab_tasks/test/test_cr12_unified_capacity_training.py logs/scan_assignment/<新的CPU运行组>/attempt_01 both
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 -m pytest -q -p no:cacheprovider source/isaaclab_tasks/test/test_cr12_unified_capacity_training.py
```

主取证 A/B 承载上表的计时和唯一保留的 checkpoint。最终复核另起两个 CPU 进程（PID 33592、30492），对该次生成的 checkpoint 做逐张量比较，并核对 factor 收据；两次取证的 Actor/Critic 步数和顺序一致。中间一次测试父进程运行期间配置文件新增 taskset 字段，旧解释器拒绝读取；另一次手工预检的临时 attempt 路径不符合原 supervisor 合同。最终使用同一版配置和真实 supervisor 路径复核通过。

最终工作树合并运行新增的 3 项和原 C3-A/B、Layout-B Probe、R3-C 的 14 项，pytest 返回 `17 passed in 133.16s`。另有 R2/R3-B 三项定向回归通过，覆盖 codec 拒绝 padding、forced/inactive Actor 调用和真实 factor 数值。固定 K、跨 Episode、活跃 Binding 跨更新、末槽 bootstrap、partial D12 不入账及失败后的 progression 使用原回归覆盖。主取证目录中的文件为本机运行产物，`logs/scan_assignment` 沿用现有忽略规则。[A 学习记录](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_a_unified_cpu/attempt_01/A/training.json) · [B 恢复与更新记录](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_a_unified_cpu/attempt_01/B/training.json) · [A checkpoint 指针](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_a_unified_cpu/attempt_01/A/checkpoint_1/latest.json) · [最终 CPU 复核](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_a_unified_cpu/attempt_01/restore_audit.json)

## 证据等级与下一次单次验证

| 等级 | 结论 |
|---|---|
| IMPLEMENTED | 配置驱动的 M3/N50 Native Host、独立 Pair/Station、唯一训练 owner、完整 fresh/resume 入口。 |
| CPU_VERIFIED | 10/300 两次真实更新和跨 Actual 完整恢复；Native 前置配置、场景合同、探针隔离及原有固定 K / Episode 回归。 |
| NATIVE_VERIFIED（历史） | C3-B-R1 在 4/8、Actual M2/N4 的一次 headless App 内完成 6 D12、72 个 intervals、3 次真实 Episode 换代和 2 次更新。[历史 R1 报告](LIFECYCLE_MRTA_S3_C3_B_R1_HEADLESS_CAMERA_EXTENSION_REPAIR_AND_NATIVE_RETEST_REPORT.md) |
| PARTIALLY_VERIFIED | M3/N50 端到端接线覆盖到 CPU Host 和启动前配置。实际 Stage、Camera、物理边界与训练 owner 的联动尚待运行。 |
| NOT_VERIFIED | 10/300 + M3/N50 Native 更新、Native checkpoint 重启、长期资源趋势、策略收敛和任务完成率。 |
| KNOWN_BLOCKER | 正式 Native 实例的 Pair/Station 版本尚未选定，r1/t29 的历史原生执行阻断仍在。CPU 软件事务已完成。 |

建议独立审阅后，选定一个注明来源和覆盖范围的实际 Pair/Station 文件，**仅进行一次 fresh、E1/M3/N50、10/300、K2 的 headless Native 短测**。核对真实 Stage 的三台机器人、原工件和 Camera，再沿同一 namespace 核对两个完整 D12 的 Authority/Ledger 收据、唯一 Collector、S10 和可读 checkpoint。按真实 DVM 记录更新或 skip，保留失败位置。该单次验证不要求正奖励、扫描完成或 150 对穷尽。本阶段停止于独立审阅。
