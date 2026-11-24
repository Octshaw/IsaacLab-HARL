# CR12-PHYS-R3-R1 · 高构型 B0/D1 实验专用限力写入接口与 CPU 验证

2026-11-23（Asia/Shanghai）。分支 `main`，HEAD `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`。本次从已有未提交改动的工作树继续，R3 writer、R3 定向测试和候选配置当时已存在于本机。下面以文件 SHA-256 标识实际版本。

**Classification — CR12-PHYS-R3-R1 CPU SCOPED DRIVE WRITE VERIFIED。** IMPLEMENTED、CPU_DISPATCH_VERIFIED、CPU_BACKEND_STUB_VERIFIED、READ_ONLY_COMPATIBILITY_VERIFIED。两组各自从原 Probe 回调进入同一 writer，CPU 设备端各收到一次 setter，并读回全部六轴。**NATIVE DYNAMIC FORCE UPDATE NOT YET VERIFIED**（NATIVE_DYNAMIC_SETTER_UNVERIFIED、NOT_NATIVE_VERIFIED）。本轮 CPU 接口无未解决的 BLOCKED 项；真实 PhysX 在 PLAY 中能否接受更新及其对响应的影响仍待验证。**CR12-PHYS-R3-R2 FRESH B0/D1 NATIVE PAIR READY FOR GPT REVIEW**，等待独立审阅与用户新授权。

| CPU 臂 | 写前读回（J1–J6，Nm） | 请求与实际写后读回（Nm） | 设备 setter / 返回 / getter |
|---|---|---|---|
| B0 | 20, 60, 30, 10, 10, 5 | 20, 60, 30, 10, 10, 5 | 1 / 1（None）/ 2 |
| D1 | 20, 60, 30, 10, 10, 5 | 20, 100, 48.5, 10, 10, 5 | 1 / 1（None）/ 2 |

两次设备端捕获的 Python 栈均为 `callback → _callback → write_experimental_max_forces_once → ForceDevice.set`，其中 `ForceDevice.set` 绑定到 raw view 的 `set_dof_max_forces`。事务内顺序 `get → set → get`，均在合成 clock [3950, 32.91666838340461]，joint_1…joint_6 对应 [0,1,2,3,4,5]，实例 [0]，输入 float32 (1,6)。两组最后阶段均为 POST_WRITE_READBACK_MATCHED，随后提交原第一个撤速目标。计数不含初始化时的参数读取。4 项定向测试（含逐臂和故障子用例，507.671 s）及 13 项既有回归均通过。

## 原首错与修复位置

历史 B0 从自然初态完成 903 次 Carrier 运输提交、120 步停车观察、2925 个定位反馈。在 Physics 3950、32.916668383 s、generation 2925，已读回六轴 20/60/30/10/10/5 Nm。旧 `switch` 请求将原值写回，`DriveEvidenceNumpyAdapter._call` 抛出 `MountedAdapterError: Drive evidence mode forbids every runtime mutation: articulation.set_dof_max_forces`。底层调用 0、写后读回缺失、撤速和保持反馈均为 0。D1 未启动，历史结论为 **PAIR_COMPARISON_INCONCLUSIVE**。原始 attempt、N30 数据及冻结凭据均保留。本轮复核使用紧凑报告、冻结清单及源码，未回读大型历史 Journal。[R3 原始报告](CR12_HIGH_CONFIGURATION_B0_D1_NATIVE_DRIVE_LIMIT_COMPARISON_REPORT.md) · [R2 候选设计](CR12_MANUFACTURER_DRIVE_INERTIA_CANDIDATE_DESIGN_REPORT.md) · [N30 原运行](../20261120/LIFECYCLE_MRTA_S3_C2_N30_HIGH_CONFIGURATION_NATIVE_RETEST_AFTER_JOURNAL_REPAIR_REPORT.md) · [N31 诊断修复](../20261120/LIFECYCLE_MRTA_S3_C2_N31_HIGH_CONFIGURATION_RESPONSE_ALIGNMENT_AND_SIDECAR_REPAIR_REPORT.md)

当前实际分工如下。

| 层 | 对象与调用 |
|---|---|
| 实验选择 | `run_probe` 的 runtime factory 从冻结输入绑定 `drive_pair`。首次回调的 backend factory 调用 `make_probe_adapter`。默认返回 `HighConfigurationAdapter`，显式 B0/D1 返回 `DrivePairAdapter`。 |
| 发起方 | `HighConfigurationRuntime.callback → _callback` 在 `observe` 完成、`begin_deceleration` 记录当前切换之后，且在 `submit_arm` 提交第一个撤速目标之前调用同一 writer。 |
| 实际继承链（Python MRO） | `DrivePairAdapter → HighConfigurationAdapter → ArmPositioningNumpyAdapter → TaskStationPlanarNumpyAdapter → IdentifiableTranslationNumpyAdapter → DriveEvidenceNumpyAdapter → ReadinessNumpyAdapter → MountedNumpyAdapter → object`。 |
| view、关节映射与保护 | 初始化后的 mounted 实例持有 `self.articulation`，原 provider 保存 `joint_ids`，view 的 `shared_metatype.dof_names` 给出 native 顺序。原 mounted guard 将当前 view 身份、元数据、路径、owner 和公共时钟与初始化身份绑定。 |
| 写前/后读 | 实验 writer 两次走继承的通用 `_call("articulation", "get_dof_max_forces", …, array=True)` 及底层 getter，各自复制即时返回值。通用读路径验证 finite、CPU NumPy、float32、连续内存与时钟，writer 核对形状 (1,6)。 |
| 唯一实验写 | `DrivePairAdapter.write_experimental_max_forces_once → self.articulation.set_dof_max_forces(native_values, indices)`。实例号为 uint32 [0]。专用入口自行记录 setter 调用和返回，并在调用前后执行 mounted guard。原 q/v 两目标事务及其计数照旧。 |
| 旧拒绝处 | 原 `DriveEvidenceNumpyAdapter._call` 在调用 operation 前拒绝通用 mutation，保护被动读取与证据采集。旧 R3 测试以转发 lambda 替换它，漏测了这一拒绝。新测试保留 adapter 类、父类、writer 和真实分派。 |

writer 在构造时复核 R2 配置中的 Nm 单位、B0/D1 唯一允许的六轴值、实验身份和锚，并保存独立副本。写入时核实同一 runtime/backend/session、2925 个反馈/提交和 generation、无 pending/command、切换记录的时钟、当前样本、关节名称与 indices，以及已生效 q/v getter 与最后 commit。代码根据当前反馈确定边界。Physics 3950 是历史观测值。B0 同样调用一次 setter。D1 在实际原值核对通过后按模型轴序映射请求，仅 J2/J3 有变化。

`r3_force_request` 开始记录 WRITE_REQUESTED。计数在调用固定的 bound setter 时递增；异常行记录 BACKEND_SETTER_CALLED，正常返回行记录该阶段、BACKEND_SETTER_RETURNED 及实际返回值。返回 False 会走失败收尾。后置 getter 与独立保存的 float32 请求作精确比较，结果为 POST_WRITE_READBACK_MATCHED 或 POST_WRITE_READBACK_MISMATCHED。调用前异常记录 WRITE_FAILED_BEFORE_BACKEND。一次性标记在事务开始时消耗；失败会沿原回调传播并保存首错。后端若在异常前已经部分写入，实际参数状态未知；实现没有自动重试、补写或回滚。所有新增限制仅属于实验实例。

## CPU 验证方法与故障证据

正常路径使用两个独立 CPU 夹具。每个夹具从初始 tick 开始逐步调用原 legacy 回调，执行原路线、停车、接管、全部定位反馈，直到第一个撤速目标提交；D1 读取本次合成 B0 的有效目标锚。adapter 工厂、类与父类方法、owner、命令提交和实验 writer 均来自当前源码。夹具使用合成 NumPy 设备、合成时钟和几何端口，计数 force backend 独立持有六轴状态，保存实际收到的数组并捕获 Python 调用栈。测试的 `None` 是该替身实际返回值，验收另核对 getter 的数组。成功分派的证据边界到达 CPU backend 为止。

| 故障注入／回归 | CPU 实际结果 |
|---|---|
| setter 抛出异常 | `get → set`，setter 调用 1、返回 0、写后 getter 0。原 `RuntimeError("synthetic force port exception")` 成为运行首错；最后阶段 BACKEND_SETTER_CALLED。 |
| D1 setter 返回但设备仍保存原值 | `get → set → get`，写后实读 [20,60,30,10,10,5]。POST_WRITE_READBACK_MISMATCHED，首错为 `Dynamic maxForce getter differs from requested values`。 |
| J2/J3 的 provider 索引交换 | 写请求到达实验入口，名称和索引核对失败，WRITE_FAILED_BEFORE_BACKEND；事务内 getter=0、setter=0。 |
| 失败和重复调用 | 三个故障用例均保留 generation／commits=2925 的合成边界，撤速提交/反馈均为 0；再进一个 tick 无重试。故障用例在真实 CPU 接管后使用明确标记的合成计数 checkpoint，单独验证失败传播。正常用例在成功写回后重入 writer，并重复同一时钟的 legacy 回调，设备 setter 计数仍为 1。 |
| 默认／非法调用 | 默认实例类型为 `HighConfigurationAdapter`，没有专用方法。实验实例通过原通用 `_call` 请求 maxForce、position、velocity、Kp、Kd、friction、armature 及其他 setter，operation 均未执行。专用方法不接受 API 名或任意值，篡改实验身份或请求六轴值在初始化阶段即被拒绝。 |
| 原 N30 与控制 | 完整默认合成回归得到 903 次运输、2925 定位、120 撤速、240 保持，3285 次关节 commit，生成完整预算 4311（含 drain）。原 `CommandIntegrator._proposal_limits` 对 0.036 rad 拒绝，生产阈值仍为 0.035 rad。其余既有用例覆盖 cosine 数学、source/owner 首错、原 Journal 实写／回放和 fsync 失败、sidecar 文件读回和 flush/close。 |

复核命令在仓库根执行。回归套件 13 项全部通过（318.199 s）。测试夹具初版在首 tick 前读取尚未刷新的 fake force 缓冲，产生过 `KeyError`；已改为从同一夹具的正式六轴限力配置初始化独立存储。定向结果取自修正后的版本。

```powershell
$env:PYTHONPATH=(Resolve-Path scripts/environments).Path+[IO.Path]::PathSeparator+(Resolve-Path source/isaaclab_tasks/test).Path
C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 -m unittest -v test_cr12_high_configuration_drive_pair
C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 -m unittest -v test_cr12_high_configuration_probe test_cr12_high_configuration_journal test_cr12_high_configuration_sidecar
```

## R3-R2 fresh Native 配对申请草案

**本节为独立审阅与授权材料。** 建议组名 `logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/`，下设 B0、D1，各自仅一次 fresh App。当前入口、监督器校验及历史准备／审阅脚本仍绑定历史 R3 group。未来先将**实验专用**路径绑定到新组，并核对 B0 锚读取位置和两组冻结身份；旧 attempt 不可复用。本轮没有生成 preflight、创建 attempt 或分配余下的历史 D1 额度。

1. **冻结两次。** 新组 B0 独立生成 frozen preflight，绑定本报告 writer、probe、run、review、候选配置、CPU 证据、源及资产哈希和真实输出路径。B0 现场核对 setter、写后 getter 与最后已读回的 position/velocity，独立审阅生成当前 B0 的目标锚。D1 再生成自己的 preflight，绑定同一代码与配置、自己的 arm 和该锚的来源及哈希。组名适配后的最终入口身份需在两份凭据中重新固定。
2. **输入与执行。** 两次均单 CR12、r1/task29、原质量/惯量 I0、扫描仪 S0、原 AGV/Carrier、原重力、原 Kp/Kd、maxJointVelocity 0.2 rad/s、原 0.035 rad 检查。自然初始化并保存各自 q/dq/root、参数和有效目标；同样的 903 次运输提交、120 步停车及 2925 个真实定位反馈。每组沿自己的实际 owner、source 和反馈到达切换，记录 pre/post 时钟、关节映射、写前力矩上限、一次 setter 的调用与返回、写后 getter 及其 float32 实际值。B0 重设原值，D1 仅设置 J2=100、J3=48.5 Nm。D1 仍属 EXPERIMENTAL_DRIVE_HYPOTHESIS。
3. **共同目标与指标。** 从已审阅的 fresh B0 active q/v 出发，原 cosine120（float64 累积、float32 位置、相邻量化位置差分速度）再保持 240 步。按实际 Physics 与两组 sim_time 对齐，逐步核查各自上一成功 commit 的 active 与本次 candidate、generation 及已提交公共序列。比较 J2/J3 及六轴 actual q/dq、相邻 q 的 FD、actual−active 偏差峰值/RMS、撤速末端与保持偏置/速度、原保护触发轴与步、已完成区间。原质量模型的重力估计单列，实际力矩饱和仍待相应观测。
4. **预算。** 当前入口的 `expected_physics = route_start + measurements + 2925 + 360 + 1`。参照原路线 2 + (903 + 120) + 2925 + 120 + 240 + 1 = **4311/组，8622/对**，含一次 drain；若在切换点失败，约 3951/组，首错还可能更早。原 5000 Physics、1800 s owned-tree 上限和 App 1 次/组沿用，合计最多 2 次 App。按 R3 B0 的 689.719 s / 3951 步及 N30 的 946.390 s / 4017 步线性外推完整窗口，约 **12.5–16.9 min/组，25–34 min/对**。这只是资源估算，含初始化与收尾的固定成本。
5. **日志和收尾。** R3 B0 主 trace 591,455,000 B、sidecar 4,340,395 B；同密度外推至 4311 步约 645 MB + 4.7 MB/组，配对约 1.30 GB（十进制）。旧 attempt 顶层 17 个文件总量 630,240,281 B，等比例约 0.69 GB/完整 attempt、1.38 GB/对，另留预检、配对分析及日志密度变化的空间。各组分别核对 drain、stop 请求/返回、STOPPED、文件 flush/close、App.close 返回、进程退出与 owned PID。独立核查原始 getter 和返回的实际顺序及计数，分开报告参数验证、已执行前缀、完整性和资源关闭。
6. **提前失败／不可比。** B0 若在有效参数读回／目标锚产生前失败，保留首错并停止配对；若有效锚已成立但后续原保护提前触发，只在批准预算内按既定设计评估 D1。D1 提前失败时保留两边真实前缀和单边尾段。初态、切换、source、active 或实际共同指令不匹配时列出差值、缺失样本和可比区间；没有共同有效窗口则 PAIR_COMPARISON_INCONCLUSIVE。均不补跑，不移植历史 q/dq，不以另一组的保持结果填缺失值。


## 源码身份、修改文件及资产核对

相对于 R3 B0 的 289 项直接输入，逐项 SHA-256 复核只有下表五项变化。生产控制、默认速度／关节限位、DLS、Integrator 和 PoseMonitor 的原文件均在本轮修改范围之外。另核 R3 冻结资产 30/30、M2-A 原直接输入 110/110 和资产 32/32 全部匹配，覆盖正式 M3/N50 输入与 CR12 资产。R2 配置 SHA-256 为 `5d76dd32852061fbf3b23ea8845dc559ef3b7d6d66bae84fa74ccbec1fd53f8e`，PD 为 `e7a60caae79bf5714c6dd617d96bc41cb726a4afb82747bc517ea02a2ba65677`。历史 B0 冻结凭据自身哈希仍为 `7d6eaf8d758f705800bfcd97cb074e2aff18ca21d228a3400873e82260242158`。本轮未修改 R3/N30 数据、候选与生产配置、USD/URDF、扫描仪、Camera 或 Carrier。

| 本轮源码／测试修改（相对仓库根） | 变更与当前 SHA-256 |
|---|---|
| `scripts/environments/_cr12_high_configuration_drive_pair.py` | 一次性专用 adapter、读写和失败记录，`829136c9ba838eddef8331008ac6d6f71218b63362b1ccdf5fb6b70dd30318d2` |
| `scripts/environments/_cr12_high_configuration_probe.py` | 选择适配器、在原切换位置调用 writer，`e6c15b97a470ba3c5e6762776554c441006ede83f295387f21cfad38d7e745ee` |
| `scripts/environments/run_cr12_high_configuration_probe.py` | 实际 backend factory 使用上述选择，`37558ac5db99c607bee0e20de5f962b20dc99e1423542b9af62ca5f26315807a` |
| `source/isaaclab_tasks/test/test_cr12_high_configuration_probe.py` | 共用同一创建入口的原 CPU 夹具，`a3701c8d40e4cb8dea94a3c51d34c88e721d8d7622c14c8f8c6d152ff1a6db01` |
| `source/isaaclab_tasks/test/test_cr12_high_configuration_drive_pair.py` | 真实 Probe 分派、计数端口、异常和身份回归，`2af7914ac486a95f40e419403e8227fa2d06e689c1ececc66e9daba38f0c386d` |

文档修改为本报告和 AgentRead 根目录的 `TASK_PROGRESS.md`、`REPORT_INDEX.md`。生产约束净增量 0。新 Native attempt=0，Native App=0，Native Physics=0，真实 PhysX setter=0，训练=0，Git 写操作=0。

## 辅助证据定位

| 检查项 | 文件位置 | 核验位置与边界 |
|---|---|---|
| 历史首错 | [历史紧凑比较](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/repro/comparison.json) | 本机已封存，写前 getter 与只读拒绝。 |
| 真实调用与数值 | [实验 writer](../../../../../../../../scripts/environments/_cr12_high_configuration_drive_pair.py) · [定向 CPU 用例](../../../../../../../../source/isaaclab_tasks/test/test_cr12_high_configuration_drive_pair.py) | `write_experimental_max_forces_once`、`ForceDevice` 和 `SwitchTests`，可在 stdout 重现设备调用顺序与异常。 |
| 读保护与 q/v 入口 | [通用只读适配器](../../../../../../../../scripts/environments/_cr12_mounted_drive_capture.py) · [定位专用适配器](../../../../../../../../scripts/environments/_cr12_arm_positioning_adapter.py) | `_call`、`_authorized_arm_target`、`arm_writes_valid`。 |
| Native 申请与路径绑定 | [run 入口](../../../../../../../../scripts/environments/run_cr12_high_configuration_probe.py) · [监督／独立审阅](../../../../../../../../scripts/environments/_cr12_high_configuration_supervision.py) | `run_probe`、`validate_frozen`、`numerical_review`。本轮只读监督器。 |
| 冻结与生产基线 | [R3 B0 preflight](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_drive_pair/B0/attempt_01/preflight.json) · [M2-A 冻结输入](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/prepared.json) | 本机历史输入与资产哈希。 |
