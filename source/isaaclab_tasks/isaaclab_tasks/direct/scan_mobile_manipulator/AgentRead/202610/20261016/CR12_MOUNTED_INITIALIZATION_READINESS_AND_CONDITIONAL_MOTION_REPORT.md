# CR12 Mounted Initialization Readiness and Conditional Short Motion

日期：2026-10-16，本机 Asia/Shanghai。状态：**实施、针对性 CPU 和一次 fresh App 已完成；MILESTONE_STOP，等待 GPT／用户审阅。不是 REVIEW PASS。**

## 本轮十项结论

1. **B frame 修复在 fresh runtime 成立。** 四个新原生样本均以 `body_poses['agv']` 定义 B，原包络、碰撞及独立 root/agv 检查通过；未放宽 `1e-10 m` 几何容差或 `1e-5 m` root/agv 门。
2. **原生速度没有单调下降。** 四次 link-origin 线速度为 `1.074218387、1.277014968、0.915036608、0.929905958 ×10⁻⁴ m/s`；角速度为 `1.724248683、2.014459729、1.298602117、1.573613064 ×10⁻⁴ rad/s`。线速度后两次合格，角速度四次均不合格。
3. **未取得连续两个完整合法 readiness 样本。** 完整合格次数 `0/4`，连续计数始终 0；第 4 个全局完成区间立即封存停止。第一运行阻断为 `MOUNTED_INITIALIZATION_READINESS_NOT_ESTABLISHED`。
4. **q_ref 未冻结。** 原控制器在第一个样本创建一次，object、initial_q、previous、trust、generation 在四样本中保持；generation／commit 均为 0。未进入当前 actual q 的冻结与 preview 阶段。
5. **5 微米目标未提交、未消费。** carrier target attempts/returns 均为 0。这是初始化资格未成立，不能分类为 target API 失败。
6. **有被动初始化的原生位姿和速度证据，没有目标运动证据。** carrier 四次 pose 和 raw twist 不变；agv 存在约亚微米的被动位置差异和上述非零 native twist。不能将它们记作命令传播或运输。
7. **两个 hold 均 NOT_RUN。** 原 arm joint target 提交也是 0，没有主动稳定化、归零或速度清除。
8. **已执行的 joint、mount、root/agv、FK、Jacobian、瞬时 twist、禁止接触对和完整包络检查通过。** 目标后的 tracking、FD、速度增量／加速度和 hold 验证未进入，不能给这些项 runtime PASS。
9. **本轮只建立 fresh 初始化几何及合法被动原生观察前缀。** readiness、q_ref、短目标、hold 和强传播资格均未建立；完整 NAV/PARK 未获资格，扫描和学习未运行。
10. **下一项最小工作是利用本轮四样本做初始化来源诊断。** 当前没有已确认可直接实施的物理修复。建议先只读／CPU 分解原初始装配、gravity／原 joint drive、mount 约束与 root/link 速度证据，定位是否存在确切初始状态接线不一致；只有出现源码依据后再审最小修改。不能自动延长至第 5 个初始化区间、改 PD／门限、扩大目标或回到已关闭的 Poisson／Fabric／旧 GPU target 排查。

本轮独立额度实际使用 **1/4 Apps、28.531/3600 s**。获得有效判别后停止，余下 3 槽及 3571.469 s 不再使用。历史任务的 2/4 账本没有转入或改写。

## 范围、依据与实际配置

工作目录 `E:\Project\IsaacLab_HARL`；解释器 `C:\isaacenvs\isaac45_harl\python.exe`；Conda `D:\miniconda3\Scripts\conda.exe`。开始时只读核对 HEAD、index、dirty/untracked、适用 AGENTS 和导航；HEAD 为 `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index 为空。原有工作区改动全部保留。

直接前置为[上一轮载体迁移与挂载探针报告](CR12_RIGID_CARRIER_MECHANISM_TRANSFER_AND_MOUNTED_PROBE_REPORT.md)、[串行 legacy 正例](../20261015/CR12_SEQUENTIAL_LEGACY_CALLBACK_AND_TARGET_PROTOCOL_REPORT.md)及[原 carrier 实施报告](../20261012/CR12_KINEMATIC_CARRIER_SHORT_MOVE_AND_PARK_IMPLEMENTATION_REPORT.md)。旧 B 的实际首错仍是几何坐标接线；旧速度超门只是当时封存样本的离线补充。本轮用 fresh App 重新取得四个几何合格样本，才将初始化速度明确为本轮阻断，不回写旧 FAIL。

新显式 profile：`cr12_mounted_carrier_numpy_readiness_v2`，case/role `MOUNTED_READINESS`。实际保持 GPU dynamics、GPU broadphase、TGS、Fabric-off、CPU NumPy `FrontendNumpy` ordinal `-1`、单 SimulationView、m/Z、120 Hz Asynchronous、GUI/D3D12 和任务私有配置。`--device cpu` 选择 NumPy tensor 路径，不表示改为 CPU dynamics。原 floating agv 唯一 ArticulationRoot、普通 excluded fixed mount、7 刚体／6 轴／10 份 collision、Scanner 安装、原 baseline drives、质量／COM／惯量及关节参数保持。carrier 的 20 mm shape 和原安全安装偏移保持。

没有第二 physics world/view，没有 Lab reset、额外 simulate/fetch/render、root pose/velocity 或 joint-state 写入。`--enable_cameras` 沿用 GUI 启动条件，本轮没有启动 Scanner Camera 采集。

证据根目录记作 `L = logs/scan_assignment/20261016_cr12_mounted_readiness/`，一次性复现脚本和 CPU 证据为 `R = L/repro/`。只有 `attempt_01` 被创建并执行。`logs/` 受既有忽略规则影响，这些是本机证据，不承诺普通新 checkout 自动带入。

## 实施及审阅修正

代码位于 `E = scripts/environments/`，测试位于 `Q = source/isaaclab_tasks/test/`。

| 文件／接口 | 本轮变化及边界 |
|---|---|
| `E/_cr12_mounted_readiness_contract.py` | 新显式 profile；全局 completed≤4、首个连续完整通过对、原 1e-4 静止门、原相对 5 微米候选及六时钟语义。 |
| `E/_cr12_mounted_readiness_adapter.py` | 继承原 NumPy adapter；分离首样本 controller 创建和 ready 后 q_ref 冻结；原 propose/submit/readback/commit 不变。 |
| `E/_cr12_mounted_readiness_runtime.py` | 复用原 mounted／serial runtime；被动窗口保持 `_initial_post=None`，只有 ready 边界才绑定运动计量起点；同一 writer 保留初始证据、J adapter、累计检查与 maxima。 |
| `E/_cr12_mounted_readiness_supervision.py` | 独立新账本、历史 A/B 四文件及旧运行源码快照绑定、当前 CPU/source/asset 准入、原生 getter 重建、实际 geometry、公共物理计数和 durable owner/exit/STOPPED 独立复算。 |
| `E/run_cr12_mounted_readiness.py`、`E/supervise_cr12_mounted_readiness.py` | 新入口明确注入新 contract/adapter/runtime；复用原 Stage/PLAY/关闭循环与 owned-process 监督，不创建第二执行框架。 |
| 旧 `run_cr12_mounted_transfer.py`、`supervise_cr12_mounted_transfer.py` | 仅增加显式可选注入参数，默认仍为旧 B。 |
| 旧 `_cr12_mounted_transfer_supervision.py` | 将冻结校验、原参数/contact 校验和原数值重放做显式参数化；旧默认四样本／同账本 A 前提保持。 |
| 共享 `supervise_cr12_carrier_poisson_reference.py` | 新 candidate 分派、独立目录／schema／role；`target0→NOT_RUN` 只用于 v2，旧 B 标签保持；owned/role 收口模块未修改。 |
| `Q/test_cr12_mounted_readiness.py`、`Q/test_cr12_mounted_readiness_supervisor.py` | 使用实际 runtime/adapter/controller 端口及分析型 CPU doubles，覆盖就绪、拒绝、时钟、原数值门、独立 raw 复算及失败前缀。 |
| `Q/test_cr12_mounted_transfer_supervisor.py` | 测试 fixture 增加显式工厂／callback count／contract 参数，旧默认测试不变。 |

原 `_cr12_pose_control.py`、`_cr12_mobile_native.py`、`_cr12_mounted_numpy_adapter.py`、`_cr12_mounted_transfer_runtime.py`、`_cr12_mounted_transfer_scene.py`、`_cr12_kinematic_carrier.py` 相对本轮基线字节保持。frame 修复是本轮开始时已经存在的上一轮改动，本轮做当前源码重放和真实复验。

源码审阅确认：旧 writer 记录 carrier/root 的 mount 分量，但没有独立同名阈值调用；新 profile 显式按原总 tracking 预算 `.0005 m/.001 rad` 判定该相对位姿，未增加宽松预算。ready 时原 controller 的 preview 可保持首次 previous，并不保证输出等于新的 q_ref；实现不通过重置 previous/anchor 来强制相等。

运行前修正了 R4 封存时钟偏晚、首样本硬门失败前合法采集时钟缺失、attempt 数与完整 decision 数混淆、NaN 时钟、实际运动接受后下一 joint 命令拒绝的时钟保留、旧 A 模式选择隔离、旧 B 标签隔离及恢复准入的退出字段层级问题。所有修正都发生在本轮 fresh App 之前；没有真实运行后换源码再重试。一个 repair journal 保留这些工程过程，原 CPU01–04 和审阅产物不删除。

## CPU 检查与源码绑定

最终用于 preflight 的两个报告：

| 检查 | 方法／子例 | 结果与证据范围 |
|---|---:|---|
| `R/cpu_mounted_readiness_04.json` | 27／97 | PASS；新 readiness/runtime/adapter、raw reviewer、受影响旧 B entry/supervisor 默认检查。分析型 native doubles，不是 PhysX 验证。 |
| `R/cpu_mounted_transfer_scene_01.json` | 9／50 | PASS；实际 core USD 组合、负例及旧 App02 封存原生样本的 agv-frame 重放；没有创建 App 或运行 physics。 |
| 合计 | **36／147** | source hashes unchanged；App/CUDA/physics 操作均为 0。 |

readiness 正例覆盖在第 2、3、4 次取得首个连续通过对；反例含单次通过、FFFP/PFPF、第四步耗尽、COM 不能替代 link-origin、向量模、stale/skip/dt/nonfinite/代际、真实重入、串行线程迁移、未 ready 零冻结／零提交／零 commit、保持 controller、relative 5um、三新 measurement／两 hold、原加速度失败、drain/总步数、独立 raw 篡改及关闭资格。成功路径 owner 数为 `N_readiness+3`，R1–R4 仍为四个协议节点。它们是 CPU 验证，本轮真实 App 未进入这些条件运动节点。

开发期 CPU01 为 10／34 PASS，CPU02 为 24／94 PASS，CPU03 为 27／97 PASS；后续监督接线修正使部分旧绑定不再代表最终字节，故正式运行只绑定 CPU04。未重跑 Phase B、CR12 L1/L2/L3 或 Poisson／独立 carrier 的真实正例。

本轮开始保存了 86 个直接源码／导航／报告基线快照。正式 attempt 冻结 **80 份 repo 输入、60 份 installed 源输入、30 份资产**，保留逐文件 SHA 和运行源码快照。基线所保护的 **59 installed／30 资产／806 历史文件**、真实 user.config 的 SHA/size/mtime、HEAD/index 均通过结束复核。60 是本轮 preflight 的 installed 覆盖集合，59 是继承基线的保护集合，不能混称。

## Fresh 原生初始化序列

所有样本来自同一 Stage、同次 PLAY、同一 NumPy view、合法 OUTSIDE_STEP 边界，pre=post、pending=0，真实 `h=0.008333333767950535 s`。表中时间是从本次 PLAY 的公共 physics 完成事件累计所得，没有改换起点。

| completed index | 原生累计时间 s | link-origin ‖v‖ m/s | root ‖ω‖ rad/s | 线速／角速门 | 完整通过／连续数 | geometry | 禁止对最大力 N |
|---:|---:|---:|---:|---|---|---|---:|
| 1 | 0.008333333767950535 | 0.00010742183874819751 | 0.00017242486826686204 | FAIL／FAIL | false／0 | PASS | 0 |
| 2 | 0.01666666753590107 | 0.00012770149684698128 | 0.00020144597292859608 | FAIL／FAIL | false／0 | PASS | 0 |
| 3 | 0.025000001303851604 | 0.00009150366077636335 | 0.00012986021174936173 | PASS／FAIL | false／0 | PASS | 0 |
| 4 | 0.03333333507180214 | 0.00009299059583430975 | 0.00015736130638161538 | PASS／FAIL | false／0 | PASS | 0 |

原速度门均为向量模 `≤1e-4`。计算采用 world link-origin twist；同时独立保留 COM twist 和所有 link twist，不用 COM、FD、USD、命令或 GUI 回显替代。四行原始 readiness 证据在 `probe_trace.jsonl` 行 **100、149、198、247**，不是挑选出的末尾好样本。

两个速度序列均为先增加、再减少、再增加；线速度第 3/4 次虽然通过，角速度始终失败。窗口总计 33.333335 ms，首末样本间隔 25.000001 ms，证据不足以确认持续振荡、长期不收敛或最终一定收敛。FK/J/twist 一致性通过，也没有证明本窗口发生状态投影失配；初始化瞬态的物理来源仍 UNKNOWN。

### 几何、接触、关节与原生状态

四次包络 `frame_source=native_sample.body_poses.agv`；固定部分最低 margin 为 0，原数值容差 `1e-10 m` 保持。可动部分最低 margin 依次为 `0.060184184639、0.060171286758、0.060157792154、0.060145931073 m`，原 20 mm 内部预留及完整当前 native 几何检查保留。

| 已实际执行的量 | 本窗口最大值 | 原门／含义 |
|---|---:|---|
| root/agv 位置差 | `9.3857033042e-10 m` | `1e-5 m`，独立检查保留 |
| FK 位置误差 | `9.3541330636e-7 m` | `1e-4 m` |
| FK 角误差 | `5.4153704904e-7 rad` | `1e-4 rad` |
| Jacobian 最大绝对误差 | `6.0438322058e-7` | `1e-4` |
| instantaneous twist 最大绝对误差 | `3.7809525292e-8` | `1e-4` |
| mount 相对位置误差 | `3.3331070821e-7 m` | 原 `.0005 m` 总 tracking 预算 |
| mount 原生角误差度量 | `0 rad` | 原 `.001 rad`，不外推为零物理误差 |
| max abs(dq) | `0.03653302044 rad/s` | 原 `.25 rad/s` actual joint guard |
| 禁止配对 force matrix 最大范数 | `0 N` | 原 `.1 N` 门，32 个 body/clock 矩阵 |

**禁止配对矩阵为零不表示全部净接触力为零。** 同时取得的 `get_net_contact_forces` 中仅 agv 净力非零，四次范数约 `26.015102386、27.369888306、27.339626312、28.827510834 N`，主要沿 +Z；其余七个 body 的净力为零。agv 的原禁止对过滤列表为 link2–6 与 carrier，明确不含 Ground。净力与冻结禁止配对矩阵是不同的观测，不能替换门或抹去读回，也不能将净力直接归因到某个未记录的接触对。原地面／碰撞几何检查通过，不据此宣称不存在任何接触或已建立动态安全。

carrier 四次 native pose 都为 `[0,0,0.05299999937415123,0,0,0,1]`（XYZ＋XYZW），raw twist 六分量均为 0。agv root XYZ 从 `[-2.36555934e-7,1.04308128e-7,0.0529997944832]` 变为 `[-2.03028321e-7,1.27591193e-7,0.0530000925064]`，属于本窗口被动原生变化；没有 carrier 命令，不能作为 target response。

六关节 q/dq、COM/link-origin twists、每个 link pose、getter dtype/shape、身份及 contact 原始矩阵均已保存。四个样本的 max abs(dq) 为 `0.03385907039、0.03653302044、0.03261812031、0.02772551775 rad/s`。原 controller 实际状态检查通过，initial_q/previous 始终是首次 native q，未归零、重建、更新 q_ref 或重置 trust。

FD、base native speed/increment/acceleration 的原运动 writer 检查计数仍为 0；本轮实际执行的是 readiness 静止门与 spatial/joint/contact 检查。不得把“保护代码保留且 CPU 覆盖”写成“真实运动 FD/加速度验证通过”。

## 六时钟、协议及关闭

| 字段 | 实际值 | 解释 |
|---|---|---|
| `last_valid_readiness_clock` | null | 没有任一完整合格 readiness 样本 |
| `q_ref_frozen_clock` | null | 冻结未发生 |
| `target_submitted_clock` | null | native setter attempt 未发生 |
| `last_legitimate_actual_clock` | completed 4，`0.03333333507180214 s` | 完整合法采集仍保留，数值不合格不抹去 actual |
| `last_accepted_motion_clock` | null | R2/R3/R4 未发生 |
| `drain_end_clock` | completed 5，`0.041666668839752674 s` | 仅为封存后的真实 drain |

公共物理计数 **started=completed=5、pending=0、init=4、measurement=0、drain=1**，低于 11 总量和 4 drain 上限。第 5 个完成事件不是第 5 个初始化样本，也不用于补 readiness。外层 app.update 与物理区间分别记账。

四对 accepted entry/exit、两次已完整退出后的串行线程迁移、零重入／拒绝；独立复算为 `VALID_SERIAL_FAILURE_PREFIX`。关键顺序：raw seal 行 250 → owner exit 行 251 → 实际 stop 请求行 252 → drain post 行 254 → late no-target callback 行 255 → 原 STOPPED cleanup 行 256。只有零目标 late callback，没有停止后采样补资格。

| 预算／退出项 | 实际 | 上限／结论 |
|---|---:|---|
| App 构造 | 12.109 s | 180 s |
| Stage/readiness 外层 | 11 updates／8.922 s | 120／120 s |
| PLAY 外层 | 5 updates／0.907 s | 60／30 s |
| 关闭 | 4.344 s | 60 s；从最早停止请求到 owned 全部退出 |
| 所属进程树 | 28.531 s | 每 App 900 s；本轮累计 3600 s |
| owned identities | CORE 8＋UNKNOWN 2＋AUXILIARY 30＝40 | 全部 held-handle actual exit 0 |
| force | 请求 0、实际强制 0 | 没有 exit124、没有残留 |
| target／Conda／supervisor exit | **0／0／1** | 物理前提未成立仍保持监督失败／STOP |

STOPPED 已观察，stop 调用返回，`source_on_shutdown_returned=true`，全部 owned 自然退出，`resource_closeout_pass=true`。`app_close_returned=NOT_OBSERVED` 和 result 缺失 `entry_exit_code` 仍原样保留：fast shutdown 尾部未写这些 Python 字段；实际 target/Conda 退出 0 由 held handles 证明。`status=PROBE_FINISHED_PENDING_CLOSEOUT` 是 entry 阶段标签，不能覆盖 runtime 首错或 supervisor exit1。

外层 11 项 completion checks 中，readiness 和 raw conditional motion 为 false，其余配置／历史绑定／native clean／预算／scope／stop／哈希／startup 项为 true；`transfer_validation.valid_failure_prefix=true`、`errors=[]`，独立 reconciliation 一致。这是可审阅的初始化不合格结果，不是完整运动 PASS。

## 阶段资格与后续边界

| 层级 | 本轮结论 |
|---|---|
| 初始化几何 | `MOUNTED_INITIALIZATION_GEOMETRY_PASS` |
| 初始化静止资格 | `MOUNTED_INITIALIZATION_READINESS_NOT_ESTABLISHED` |
| q_ref | `MOUNTED_Q_REF_FREEZE_NOT_RUN` |
| carrier 短目标消费 | `MOUNTED_CARRIER_SHORT_TARGET_CONSUMPTION_NOT_RUN` |
| CR12 短目标位姿 | `MOUNTED_CR12_SHORT_POSE_NOT_RUN` |
| native/FD 运动一致性 | `MOUNTED_NATIVE_FD_CONSISTENCY_NOT_RUN` |
| 两次 hold | `MOUNTED_HOLD_NOT_RUN` |
| 强传播 | `MOUNTED_STRONG_PROPAGATION_NOT_ESTABLISHED` |
| 完整移动／停车 | `CR12_FULL_NAV_PARK_NOT_QUALIFIED` |
| 扫描／学习 | `SCANNING_AND_LEARNING_NOT_RUN` |

outer 原字段 `target_stage=NOT_RUN`、`cr12_mounted_motion=NOT_RUN` 已持久化；q_ref/FD/hold 的表内状态由无对应 raw 事件、零计数和 null reference 推导，未补写原始 outer。阶段投影保存在 `R/attempt_01_review.json`，不冒充原运行字段。

5 微米候选仍小于原 10 微米双端保守位置预算。本轮连候选都未提交；即使以后另行授权取得小位姿正例，也不能由此自动授予强传播、长距离运输、连续停车或实机动态安全。

本轮没有修改系统／registry／驱动／CUDA／Isaac／PhysX 安装、真实 user.config、资产、PD、mass/inertia、mount 拓扑或生产默认。没有 MRTA/reward/claim/resolver 改动，没有训练/checkpoint/策略评估，没有 Git add/commit/tag/push/reset/restore/clean。子 agent 只做只读源码审阅或纯 CPU 检查；唯一真实 App 由主执行者经原 owned supervisor 串行启动。该阶段完成后停止。

## 实际验证命令

以下全部在 `E:\Project\IsaacLab_HARL` 执行。代码块展示实际命令；旧标签保留当时检查结果，正式运行只使用最终 CPU04 与 scene01。`freeze_review.py` 运行前后分别形成早期和最终 `_04` 审阅，不修改旧审阅 JSON。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -c 'import sys; print(sys.executable)'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261016_cr12_mounted_readiness/repro/freeze_baseline.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261016_cr12_mounted_readiness/repro/run_readiness_cpu.py 01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261016_cr12_mounted_readiness/repro/run_scene_cpu.py 01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261016_cr12_mounted_readiness/repro/run_readiness_cpu.py 02
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261016_cr12_mounted_readiness/repro/run_readiness_cpu.py 03
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261016_cr12_mounted_readiness/repro/freeze_review.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261016_cr12_mounted_readiness/repro/run_readiness_cpu.py 04
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261016_cr12_mounted_readiness/repro/freeze_review.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261016_cr12_mounted_readiness/repro/prepare_readiness.py --attempt 1 --reason logs/scan_assignment/20261016_cr12_mounted_readiness/repro/attempt_01_reason_04.json --cpu logs/scan_assignment/20261016_cr12_mounted_readiness/repro/cpu_mounted_readiness_04.json --cpu logs/scan_assignment/20261016_cr12_mounted_readiness/repro/cpu_mounted_transfer_scene_01.json
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/supervise_cr12_mounted_readiness.py --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261016_cr12_mounted_readiness/repro/review_attempt.py
```

CPU runner 在 `R/cpu_syntax/` 做 source-bound AST、`py_compile` 和导入检查，明确阻止显式 native DLL loader；scene runner 允许既有 core USD extension，不把它写成“无 native 扩展”。每份 CPU JSON 保留实际 source hashes、transcript 和零 App 计数。最后一条原生监督命令 exit1 是预期保留的真实 readiness STOP，不是把失败修饰成 exit0。

文档和最终范围检查使用以下命令，不创建 App；`TASK_PROGRESS` 仅插入当前摘要，原历史正文逐字节保留，索引只更新对应主题入口。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261016_cr12_mounted_readiness/repro/update_navigation.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261016_cr12_mounted_readiness/repro/final_integrity.py
```

监督器实际创建的子进程 argv 完整保存在 `attempt_01/command.json`，等价 PowerShell 展示如下；仅用于审阅，**当前 STOP 后不得直接重跑这条子入口，新的实际 App 必须经独立账本准入与 owned supervisor**：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl C:\isaacenvs\isaac45_harl\python.exe -u -X utf8 -B scripts/environments/run_cr12_mounted_readiness.py --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261016_cr12_mounted_readiness\attempt_01 --preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261016_cr12_mounted_readiness\attempt_01\preflight.json --case-id MOUNTED_READINESS --device cpu --enable_cameras --info --mobile-startup-diagnostics '--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261016_cr12_mounted_readiness/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false --/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true' --run-role MOUNTED_READINESS
```

## 辅助证据对应表

以下链接指向本机保留文件，不以本表代替正文结论；旧 raw、FAIL、退出码及账本均未改写。

| 结论／检查项 | 文件位置 | 关键字段／定位 | 用途 |
|---|---|---|---|
| 当前完整原生窗口 | [probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/attempt_01/probe_trace.jsonl) | readiness 行100/149/198/247；seal250、STOPPED256 | getter、几何、contact、controller、owner、公共 physics 原始事件 |
| runtime 分类与六时钟 | [result.json](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/attempt_01/result.json) | `runtime.readiness_samples/evidence_clocks/first_failure` | 四样本完整状态；不能只看 Python exit0 |
| 封存前缀 | [probe_result.json](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/attempt_01/probe_result.json) | active owner、4个完成区间、零 target | 与 raw seal 字节投影一致 |
| 独立监督／所属退出 | [supervisor_result.json](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/attempt_01/supervisor_result.json) | `transfer_validation`、40 exit records、0/0/1 | 合法失败前缀、自然关闭、原始监督 STOP |
| 新运行准入与命令 | [preflight.json](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/attempt_01/preflight.json)、[command.json](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/attempt_01/command.json) | source/installed/asset SHA、CPU04、profile、完整 argv | 冻结当前执行字节及参数 |
| 独立新额度 | [app_ledger.jsonl](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/repro/app_ledger.jsonl) | reserved→process_created→completed，仅attempt1 | 1 App／28.531 s；旧额度不转用 |
| 最终 CPU | [readiness04](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/repro/cpu_mounted_readiness_04.json)、[scene01](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/repro/cpu_mounted_transfer_scene_01.json) | 27/97＋9/50、稳定 source SHA | 有边界的 CPU 与原封存几何重放 |
| 开始保护与工程审阅 | [baseline.json](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/repro/baseline.json)、[最终源码审阅](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/repro/source_admission_review_04.json)、[repair journal](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/repro/repair_journal.jsonl) | 86份基线、806历史、运行前修正 | 保留既有dirty/untracked与全部历史；非GPT REVIEW PASS |
| 收口复核及阶段投影 | [attempt_01_review.json](../../../../../../../../logs/scan_assignment/20261016_cr12_mounted_readiness/repro/attempt_01_review.json) | 17项检查true、独立reconcile、明确NOT_RUN | 派生审阅记录，不修改raw |

