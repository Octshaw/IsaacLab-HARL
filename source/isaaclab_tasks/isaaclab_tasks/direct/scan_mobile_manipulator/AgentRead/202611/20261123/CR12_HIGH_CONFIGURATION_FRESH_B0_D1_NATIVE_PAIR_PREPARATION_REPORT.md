# CR12-PHYS-R3-R2-A · 高构型 fresh B0/D1 Native 配对准备

2026-11-23（Asia/Shanghai）。**PREPARED · B0 INPUT FROZEN · D1_ANCHOR_PENDING · AWAITING USER RUN APPROVAL**。B0 输入已经通过实际监督器的哈希与单次运行准入检查。D1 配置、锚的审阅和冻结流程已实现，正式生成器当前返回 `D1_ANCHOR_PENDING`。两组运行预算可提交 GPT 独立审阅。新组内 Native App=0、Native Physics=0、真实 attempt=0、训练=0、Git 写操作=0。

| Classification | 本轮证据 |
|---|---|
| IMPLEMENTED / CPU_VERIFIED | 新组路径绑定、实际子入口的两层工厂、两臂配置、独立锚及其证据哈希验证，已通过 CPU 检查。 |
| PREPARED | B0 已有完整的监督器准备输入。带 private_config 元数据的 attempt 内部 preflight 由原监督器在未来 `--prepare` 时生成。 |
| D1_ANCHOR_PENDING | 正式 D1 输入依赖这次 fresh B0 的实际 active q/v 和经独立审阅的 get/set/get。当前无正式锚或 D1 preflight。 |
| NATIVE_NOT_RUN / NOT_NATIVE_VERIFIED | 两组自然初态、实际后端、真实限力切换、响应及关闭均待观测。 |
| BLOCKED 状态 | B0 准备无技术阻断。D1 正式冻结仅等待合格 fresh B0 锚。运行等待独立审阅及用户授权。 |

## 实验身份与控制条件

冻结时工作树为 `main`，HEAD `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`。使用磁盘上的未提交实现。准备输入保存了当时的 48 条 porcelain 状态（按 Git 默认目录折叠）。R3-R1 writer SHA-256 为 `829136c9ba838eddef8331008ac6d6f71218b63362b1ccdf5fb6b70dd30318d2`；Probe 和定向分派用例也与 R3-R1 报告逐字节匹配。历史 R3 B0 在 setter 前被只读分派拒绝，原配对结论仍为 PAIR_COMPARISON_INCONCLUSIVE。此次使用全新组，两份配置和冻结依赖均未引用失败 R3 attempt。本轮未回读历史大型 Journal。[R3-R1 CPU 修复](CR12_HIGH_CONFIGURATION_DRIVE_WRITE_INTERFACE_CPU_REPAIR_REPORT.md) · [R3 首错](CR12_HIGH_CONFIGURATION_B0_D1_NATIVE_DRIVE_LIMIT_COMPARISON_REPORT.md) · [R2 候选来源](CR12_MANUFACTURER_DRIVE_INERTIA_CANDIDATE_DESIGN_REPORT.md)

两组唯一预先声明的物理差异为切换时写入的 J2/J3 限力。初始六轴均为 [20,60,30,10,10,5] Nm，B0 仍执行一次 setter 写回原值，D1 请求 [20,100,48.5,10,10,5] Nm。两组使用相同 scoped writer、相同 view 的前后 getter 和同一时间律。D1 属于 **EXPERIMENTAL_DRIVE_HYPOTHESIS**；该数值没有现场持续力矩标定证据。

原单 CR12 七体六轴，S0 扫描仪、I0 质量／惯量、原 AGV/Carrier、碰撞和支撑模型。保留 Kp [200,4000,2000,200,1000,150]、Kd [20,550,166,12,37,7]、maxJointVelocity 0.2 rad/s、原关节限位、0.035 rad、DLS、Integrator 和 PoseMonitor。实际场景作者的 `selected_configuration()` 在 CPU 端核对 PD JSON 和机器人配置，并把其返回的 baseline 存入冻结输入。原 URDF、USD、Physics 层及网格均按哈希验证。独立核对 M2-A 原 110 项直接输入与 32 项资产，差异为 0。仿真合同为原重力、GPU Dynamics/GPU broadphase、TGS、120 Hz、Asynchronous、Fabric off 和同一 NumPy Tensor view。未来仍需保存现场 getter 与后端观测。

## 文件与冻结边界

新组为 `logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/`。组内本机准备产物共 7 个文件。B0/D1 各自独立使用输出、日志、单 App ledger、private config、review 和关闭记录。

| 产物 | 当前身份与用途 |
|---|---|
| [B0/config.json](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/B0/config.json) | 新实验 ID CR12-PHYS-R3-R2、B0、输出 B0/attempt_01、原六轴。SHA-256 `b83fcceb10799c83b2917be4a134010514c34cd21521d1fe69b4c609a121eacd`。 |
| [B0/repro/preflight_input.json](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/B0/repro/preflight_input.json) | **正式冻结输入 SHA-256 `0c45404430967695defb0922c4afbe9a86e15029a1af15bccd8d57219dc39e51`**。297 项直接文件、22 项安装源、30 项资产、1 份本轮 CPU 证据。绑定原 writer、Probe、实际 run、supervision、review、当前两臂配置、R2 候选、PD 参考、机器人配置、Kit experience 和私有配置预期。 |
| [D1/config.json](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/D1/config.json) | SHA-256 `ebef142dbacc562858336fab9b400c2ff1437160168f0aae76eb4543ec2a8a79`。D1/attempt_01、J2/J3 请求以及唯一锚路径 B0/repro/native_anchor.json。 |
| [准备程序](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/repro/prepare.py) | B0 从既有 N30 静态设计合同与文件名录重取当前字节及场景输入。D1 以此次 B0 的冻结输入为基线，重验全部共享文件、资产、物理及控制合同，仅加入 D1 身份及真实锚凭据。 |
| [入口预检](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/repro/check_entry.py) · [CPU 结果与 argv](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/repro/cpu_checks.json) | 保存过实际解析器和工厂的结果。D1 的 CPU 选择使用临时合成值。 |
| [独立参数与配对审阅](../../../../../../../../logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair/repro/review_pair.py) | 消费未来新 attempt 的原始 get/set/get 和独立数值重放，生成每组审阅及六轴配对统计。 |

B0/D1 复用的 R2 候选 SHA-256 为 `5d76dd32852061fbf3b23ea8845dc559ef3b7d6d66bae84fa74ccbec1fd53f8e`。本次准备显式补入场景作者实际读取的 PD JSON（`e7a60caae79bf5714c6dd617d96bc41cb726a4afb82747bc517ea02a2ba65677`）。沿用原监督器规定的既有静态依赖，部分位于本机忽略的 logs，准备文件亦为本机证据。正式 B0 四个哈希表的旧 R3 组引用数均为 0。

## 实际调用链与 CPU 验证

`supervise_cr12_high_configuration_probe.main --output …/B0|D1 --attempt 1` → mounted CLI 解析 → `configure` 选择单 App ledger 和 high-configuration review → `shared.build_command` 使用该 reviewer 的 `ENTRY` → 当前工作树的 `run_cr12_high_configuration_probe.main` → mounted child 的 early preflight / `validate_frozen` → `run_probe` → runtime factory 绑定本组 arm → backend factory → `make_probe_adapter` → `DrivePairAdapter`。正常 N30 输入仍构造 `HighConfigurationAdapter`。子入口及监督端分别核对当前组、臂及输出路径。R3-R1 的原 `HighConfigurationRuntime._callback` 在反馈 2925、无 pending/command、generation 已确定后，通过 writer 对同一 ArticulationView 依次 get/set/get，然后才允许原下一命令。

| 实际运行的 CPU 检查 | 结果 |
|---|---|
| 监督器真实 parser、command builder、child parser 路由、真实 run/runtime/backend factories | B0 与 D1 都实际实例化 DrivePairAdapter，绑定原方法并选择各自请求；未选实验的 N30 实例为 HighConfigurationAdapter。进程创建与 App runner 由测试拦截，设备为 NumPy 替身，诊断输出重定向至临时文件。B0 最终 frozen 输入生成的 child argv 与测试记录逐项相等。 |
| 旧路径与锚的故障注入 | 新 B0 配历史输出路径被拒绝；锚的错误 source 引用、clock、generation、目标或源文件哈希均触发拒绝。正式调用 D1 生成器实测返回 `D1_ANCHOR_PENDING`，退出 1，未留下正式 D1 输入。 |
| D1 成功路径 | 在单独临时 CPU 组用明确合成数据，核对六轴 position/velocity 结构、独立源哈希、切换 readback、D1 配置及 writer 消费。另走完真实 `build("D1")` 和共享监督器哈希检查。临时目录已释放，正式组中没有合成锚。 |
| 私有 Kit 配置 | 实际用 `private.prepare` 在临时目录生成副本，对比冻结的源与预计输出 SHA-256 均一致。源摘要 `9b3b72015f7e8ca7a74ad179a81329bc3f00966862dd0ce8f831831a12dea625`，预期私有字节摘要 `8bfc571cb3a4501897f2b2bf9f4a40e53862d5eadca77326c91bd32013f70468`。未来真实 `--prepare` 还会绑定目标路径及当时元数据，随后再次检查。 |
| 定向回归 | 本轮另跑 4 项，全部通过（1.996 s）。覆盖通用只读、默认模式、非法请求／身份、原 0.035 rad 和预算，以及 120+240 步标量时间律。首次入口夹具少传两个已有 runtime 参数，已修正并重跑；首次入冻结的 AgentRead 报告不属于监督器允许的证据路径，最终使用本轮 CPU 结果并保留原哈希检查。 |

R3-R1 已运行的 4 项定向及 13 项既有回归单列为**沿用证据**。当时两臂在合成 Physics 3950 实际观测到 getter=2、setter=1、写后 readback 匹配；还覆盖索引错序、setter 异常、mismatch、重复调用及默认 N30 完整轨迹。本轮仅适配组选择与证据来源，writer、Probe 回调及长轨迹用例哈希不变，因此未重跑整条长轨迹。PLAY 中真实 setter 的返回、写后值及持续效果均为 UNKNOWN。

## 正式运行顺序与可复核命令

以下命令在仓库根的 Windows PowerShell 使用。**本轮只执行过 CPU 准备与检查。下面的 staging 与启动命令仅供后续获批时使用。** B0 的 `--prepare` 会创建此前不存在的独立 attempt 并写入私有配置和最终 preflight；下一条命令才会创建真实进程。

```powershell
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
$group = 'logs/scan_assignment/20261123_cr12_phys_r3_r2_fresh_drive_pair'
$supervisor = 'scripts/environments/supervise_cr12_high_configuration_probe.py'
& $py -B -X utf8 "$group/repro/prepare.py" verify
if ($LASTEXITCODE -ne 0) { throw 'B0 frozen inputs changed' }
& $py -B -X utf8 $supervisor --output "$group/B0" --attempt 1 --prepare --preflight-input "$group/B0/repro/preflight_input.json"
if ($LASTEXITCODE -ne 0) { throw 'B0 staging failed' }
& $py -B -X utf8 $supervisor --output "$group/B0" --attempt 1
```

B0 结束并封存后单独审阅，同时核对退出码、首错和资源关闭。监督器退出 1 时应检查实际前缀与停止原因。若未生成足够的原始文件，应先以 supervisor/entry 首错收尾。已有足够文件时，执行下列离线命令。

```powershell
& $py -B -X utf8 "$group/repro/review_pair.py" B0
```

锚发布要求当前 B0 的自然运输 903 次、已核对的 2925 个定位反馈、当前 source/clock/generation、原命令与 active getter 相符，验证原值重设的调用、返回及写后读回，并核对 replay 的同一六轴 q/v。保存目标、source 引用、readback 序号和本组 command、最终 preflight、result、supervisor_result、主 trace、独立数值重放与 arm_review 的哈希。正式 D1 读取固定位置，重算证明与哈希，并把锚文件本身加入 D1 冻结清单。持久化目标仅用于同一名义撤速时间律；两组都从各自自然状态运行运输、停车和定位。禁止移植历史 q/dq。

**D1 是单独的运行决定。** B0 在有效锚形成前失败则配对停止。若已形成锚而后续原保护提前停止，需审阅已证实的输入、响应窗口和关闭结果，在批准范围内决定 D1。得到继续决定后才使用以下步骤。

```powershell
& $py -B -X utf8 "$group/repro/prepare.py" D1
if ($LASTEXITCODE -ne 0) { throw 'D1 anchor or frozen input unavailable' }
& $py -B -X utf8 $supervisor --output "$group/D1" --attempt 1 --prepare --preflight-input "$group/D1/repro/preflight_input.json"
if ($LASTEXITCODE -ne 0) { throw 'D1 staging failed' }
& $py -B -X utf8 $supervisor --output "$group/D1" --attempt 1
```

D1 收尾后分别执行 `review_pair.py D1` 和 `review_pair.py pair`。默认监督器调用原 `numerical_review` 对路线、实际 source、上一 committed q/v、generation、六轴反馈和关闭数量作独立重放。组内 reviewer 读取每臂自己的参数事务、公共源引用和第一项撤速候选。两臂保存六轴 actual q/dq、active q/v、相邻 q 的 FD、超前／滞后、峰值及 RMS、原拒绝时刻、撤速及保持计数。按实际 Physics 与 sim_time 对齐，单列自然初态、切换 root、actual、active、前一 commit、generation 和双方同目标的连续公共区间。初态或输入有差异时说明可比范围；单侧尾段独列，空保持为 NOT_OBSERVED，没有共同窗口为 PAIR_COMPARISON_INCONCLUSIVE。多运行几步不能单独判定性能改善。

## 预算、首错与关闭

| 项目 | 每组 | 两组 |
|---|---:|---:|
| fresh App、原监督额度 | 1 | 最多 2，顺序 B0 → 审阅 → 条件 D1 |
| 完整计划 Physics | 2 初始化 + 903 运输 + 120 停车 + 2925 定位 + 120 撤速 + 240 保持 + 1 drain = **4311** | **8622** |
| 原资源上限 | 5000 Physics、owned-tree 1800 s | 预算合计最多 10000 Physics、3600 s，各组独立 |
| 预估 owned wall | 12.5–16.9 min | 25–34 min，另计准备和独立审阅 |
| 主 trace / sidecar 估计 | 约 645 MB / 4.7 MB | 主 trace 约 1.29 GB，含 sidecar 约 1.30 GB |

预算消费者为 Probe 的 `LIMITS`／`expected_physics`，以及 supervisor.configure 的 `app_limit=1`、`cumulative_tree_limit=1800`。4311 落在 5000 内，保留原上限。运行时按当前反馈确定切换，3950 为历史参考。估算依据是历史 R3 B0 的 3951 步 / 689.719 s 和 N30 的 4017 步 / 946.390 s。按旧 attempt 的文件总量估计每对约 1.38 GB；为两组审阅、CSV 和监督输出，建议预留 **至少 3 GB** 可用空间，准备时 E 盘实测约 **86.1 GiB**。这是容量估计，不新增运行门槛。

任一臂遇首错沿原失败路径停止、封存，保留参数读回与已执行区间。没有自动重试或第三个 App。各臂核对 STOP 请求与返回、STOPPED、drain、source cleanup、sidecar flush/close、App.close 返回、子进程实际退出和剩余 owned PID；业务完成、参数验证与资源关闭分项审阅，缺失证据记 UNKNOWN。

## 修改文件与证据定位

| 修改范围 | 文件与复核点 |
|---|---|
| 最小入口适配 | [run_cr12_high_configuration_probe.py](../../../../../../../../scripts/environments/run_cr12_high_configuration_probe.py) 按 fresh_pair 选择独立输出；[_cr12_high_configuration_supervision.py](../../../../../../../../scripts/environments/_cr12_high_configuration_supervision.py) 将新组交给专用校验；新增 [_cr12_high_configuration_fresh_pair.py](../../../../../../../../scripts/environments/_cr12_high_configuration_fresh_pair.py) 绑定 config、来源证明和冻结身份。 |
| 新组本机文件 | B0/config.json、B0/repro/preflight_input.json、D1/config.json、repro/prepare.py、repro/check_entry.py、repro/cpu_checks.json、repro/review_pair.py，链接见上表。 |
| 文档 | 本报告及 AgentRead 根目录 TASK_PROGRESS.md、REPORT_INDEX.md。 |
| 保留的基线 | [原 scoped writer](../../../../../../../../scripts/environments/_cr12_high_configuration_drive_pair.py)、[原 Probe](../../../../../../../../scripts/environments/_cr12_high_configuration_probe.py)、[原监督器](../../../../../../../../scripts/environments/supervise_cr12_high_configuration_probe.py)、[R2 候选](../../../../../../../../scripts/environments/configs/cr12_physical_dynamics_candidate_r2_v1.json)。生产 USD/URDF/PD、M3/N50 Host、HAPPO/Reward、Scanner 与 AGV/Carrier 变更为 0，生产约束净增量为 0。 |
