# CR12 Learning L2：连续真实 Episode 与 Canonical Collector 接入

日期：2026-10-10。仓库：`E:\Project\IsaacLab_HARL`。解释器：`C:\isaacenvs\isaac45_harl\python.exe`。

## 1. 当前结论与授权边界

**本轮实施与真实验证完成：`CR12_LEARNING_L2_REAL_COLLECTION_PASS`，待 GPT/用户审阅。** 同一 App 内完成两个真实 episode、8/8 C、224 transitions、2688 业务 physics ticks；原 collector、exact T_eff=224 seal、十项只读 reviewed preflight 和自然退出通过。监督器及退出后的只读复算均为19类完成检查全部通过。最终针对性 CPU 为61个独立方法、129个 subtests通过。本报告不自行声明 GPT REVIEW PASS。

独立 App 额度已用 **2/2**：首次在 CUDA ValueNorm 构造准入失败，业务0步；局部构造修复、相关CPU回归及重新冻结后，第二次完整通过。首FAIL证据原样保留。本轮优化为 **NOT RUN**、策略质量为 **NOT EVALUATED**；已停止，不进入L3。

本轮目标是在同一个真实 App、Host、domain 与双机 Camera 上连续采集两个完整 episode，把每个完整 transition 在线交给原 learned route/collector，然后以真实资源见证封存 exact `T_eff` 并执行只读 reviewed preflight。策略性能和训练更新不属于本轮验收。

Phase B 保持 COMPLETE / GPT REVIEW PASS / CLOSED；已接受的 CR12 执行、策略评估及 L1 CPU 契约保持。旧 App 额度不继承。本轮独立最多 2 次 App，第二次仅用于有证据的局部工程修复，不能用于更换 seed、重试随机动作结果或放宽执行守卫；首次完整 PASS 即停止。

起始分支 `main`，HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index 为空；工作区已含录像、策略评估、L1 route/collector/adapter 和文档修改，不能把这些工作区内容冒称 HEAD 源码。未执行 Git 写操作、历史清理、资产或 installed HARL 修改。

## 2. 固定配置、输入保护与实现范围

显式私有 profile：`cr12_partitioned_m2n4_learning_l2_v1`；E=1/M=2/N=4，r0 仅 task0/1、r1 仅 task2/3。保持原固定 root、四个冻结目标、资产、控制器、PD、contact freshness、实际几何及 canonical action mask。

正式 fresh 模型为两份独立 HAPPO actor `145→256→256→5`，central critic `143→256→256→1`；float32、feed-forward、LayerNorm、`share_param=false`，正式 device=`cuda:0`。沿用原 v2 字段顺序和 normalization，未增加 execution phase/elapsed 字段。ValueNorm enabled，但本轮禁止更新统计。

正式 seed 固定 `20261009`，每个 App 仅初始化一次；成功采集要求两个 episode 共享网络和连续 RNG 流。CPU 模型检查使用独立 `12345`，未提前采样正式 seed 或筛选任务顺序。允许真实 NO_CLAIM；不覆盖 raw proposal，也不为 effective assignment 重算行为概率。

固定 K=2、每 episode≤420 transitions、进程≤840、D=12、dt=1/120 秒，业务 physics≤10080 ticks。在线 `T_max=840` 恰好覆盖本轮全部允许完整 transitions；用户提供的 1024 是容量建议，本轮没有运行中扩容。每 robot 每 episode≤2 requests、同一 Camera lifetime≤4，全进程≤8；每次新 request 的原 reserve1812 ticks 和 process 剩余预算分别检查。

配置保留 gamma=.999、GAE lambda=1、proper-time-limit；actor/critic epoch 和 minibatch 各1仅供 preflight 配置验证，本轮不计算正式 GAE/returns。App constructor 上限180秒、所属进程树 wall time 上限1800秒，warm/setup 与真实业务时钟分列，partial tick 计入实际消耗。

首次运行冻结了 **163 个仓库输入与 11 个 installed 模型输入**。起始清单中 **11 个保护文件 SHA256 未变**：旧 bridge/profile/evaluation、capture runner、scan executor，以及 L1 reward/profile/sealer 和原 route/collector/real adapter。Host 与双机初始化属于本轮明确允许的局部修改，不计入这 11 个保护文件。第二次另行冻结 **174 个仓库输入与相同11个 installed 输入**，加入修复/CPU证据；两次清单共有路径中仅 backend、entry、supervisor及其三个测试发生修复，未回写首次清单。第二次运行前后全部174+11输入保持，真实用户配置保持，11份起始保护文件保持。

| 文件/接口 | 本轮实现与默认边界 |
|---|---|
| `E/_cr12_learning_l2_profile.py` | 无运行副作用的固定 L2 manifest、预算及正式 seed |
| `E/_cr12_event_learning_backend.py` | fresh 模型、原 route callbacks、reward/collector 接线、资源/计数 supplier、紧凑 trace、只读 seal/preflight |
| `E/run_cr12_learning_collection.py` | 私有入口、冻结输入校验、唯一 Host/facade、两 episode 业务和 custody/Camera 终检 |
| `E/supervise_cr12_learning_collection.py` | 本轮独立预算、owned-process 监督、自然退出与完整业务分开判定 |
| `E/_cr12_lifecycle_host.py` | 仅显式 learning profile 启用连续 episode、reward、process quota、真实资源见证与时钟 |
| `E/run_cr12_single_view_capture.py`、`E/_cr12_camera_capture.py` | 显式 L2 Camera lifetime 参数；旧双机默认仍为2，不降低 OFF/freshness/retirement 判据 |
| `E/_cr12_learning_path_preflight.py`、`Q/test_cr12_learning_l2_*.py` | 有限跨 episode 名义路径准入及针对性 CPU 检查；Camera 另有定向用例 |

此处 E=`scripts/environments/`，Q=`source/isaaclab_tasks/test/`，T=`source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`。L1 canonical 三份兼容扩展及 sealer 直接复用，没有复制另一套学习算法或 authority。

## 3. Host 连续性、Camera 与实际业务时钟

初次只允许一次 admitted standalone reset。双机初始化继续验证独立固定 root spec、native mapping、同一 SimulationContext 和共同 clock；相机在物理初始化前建立，warm ticks 单列。任务目标在初始 guarded scanner 状态冻结一次，logical rebuild 不重新定义目标。

每个 terminal 的顺序保持：authority finalize → receipt/custody 核对与合法 retirement → 无 runner/binding/pending 且实际 OFF/hold → 原 safe logical rebuild → Host 返回 → synchronous runtime 打开 OPEN → facade 复制旧 terminal history/sidecar并执行 ACK → facade 返回 → 新 decision boundary。ACK 是 terminal 消费协议的一部分，不是创建 OPEN 的操作；新的业务决策仍须在ACK完成后才能进行。

learning 分支在第一次完成后设置 continuation pending；新的 I1 capture 必须通过真实 OPEN、无旧 pending terminal 和资源检查才解除该 gate。第二次完成后禁止新的业务 step/claim，但仍允许捕获原 storage 所需的最后一个 `T_eff+1` boundary state。

rebuild 前后比较同一 session/controller/integrator、q/dq/q_cmd/dq_cmd、scanner/target/root、controller command/reference、积分器 generation/previous/原始 trust anchor、Camera 完整 summary 及原生 physics clock。只重建 authority 任务状态和 episode 局部计数；不 teleport、不重建 Camera、不重新 seed、不插入隐藏 physics tick。两次实际完整快照比较均相等，两个机器人的 q/dq/q_cmd/dq_cmd 最大绝对差均为0。

第一次 generation0→1 的 native clock 前后均为 `[1346,11.21666725166142]`；第二次 generation1→2 均为 `[2690,22.41666783578694]`。第一边界r0的 q 为 `[-0.000368086,-0.001019419,0.017575311,0.003048396,0.000902130,-0.002628665]` rad，q_cmd为 `[-0.000546294,-0.002124020,0.014964524,0.002936989,-0.001416794,-0.002375263]` rad，最大|dq|约0.003411847rad/s；r1最大|dq|约0.003414957rad/s。这里展示的向量已四舍五入，原始快照未截断。两机scanner位置分别约 `[0.115714259,-0.150002807,2.887898922]`、`[0.115714513,1.849997282,2.887899160]` m。第二episode在business tick1344新claim时的q_cmd和actual scanner精确匹配此继承状态，并未回到零初态。

业务 tick 取实际 native clock 减初始 warm 完成后的 origin；episode_steps 在 rebuild 归零，process transitions、collector slot、request lifetime 和源帧历史不归零。若 `sim.step` 已前进后抛错，异常路径仍读取 native clock 保留实际 partial ticks；失败不构造完整训练 slot或假 terminal。

相机复用原 begin/OFF/receipt-retire 协议：下一次 begin 的 source baseline 来自当前 frame 与历史最高 frame 的最大值，保留 request 历史、独立 product/annotator 身份和既有 custody。最终才 release。旧 eval 仍单 episode 结束、reward 为零；旧默认不进入连续模式。

## 4. Reward、原 Learned Route 与 Terminal 身份

`Cr12TeamRewardLedgerV1.begin_transition` 在 claim/resolution 已提交、physical finalize 之前读取同一 admitted P2。`complete_transition` 接收同一次 immutable authority outcome，并在 logical rebuild 覆盖旧 episode 状态前生成 receipt。公式保持 `r_team=ΔC−0.004×实际业务秒`，两机器人严格同值。

ΔC 只认真实 owner-qualified authority completion；R、U、到位、相机 ON/OFF 或 PNG 存在不单独发 completion reward。相同 task_id 在新 episode 是新的合法实例，history/ACK/rebuild 不重复发奖。NO_CLAIM 和 forced continuation 仍承担真实时间代价并占 critic/reward slot。

backend 直接调用原 `_compose_dormant_event_learned_policy_route_v2`，绑定 `facade.reset`、canonical I1 capture/I2 seal、当前 publication/window validator、原 I3 sampler、I4-2 capture、raw-tensor step callback 和 Host action builder。callback 对 tensor layout/dtype/device/finite/integer range 做校验，再进入原 facade resolve/claim/step；没有从评估 JSON 重建 envelope。

`EventTerminalLearnerCollectorV2`、actor storage、critic buffer 和 terminal transport 按原链工作。HARL step validator 在 collector 前检查 team reward 与最新 receipt 一致。raw action、behavior logprob、DVM/active、mask、effective、critic value、reward、done/reason 和 current→next bundle 保持 canonical 对象链；busy forced 行不重新 begin，actor loss 仍由原 active×DVM 语义决定。

每个完整 transition 经 L1 committed-prefix journal 记录 exact receipt/batch 与 tensor digest，terminal key 单次消费。trace 提案记录发生在 facade 调用前，已提交槽记录包含长身份、reward receipt、authority summary 和 next bundle；失败保留提案/实际副作用，不能以缺少正常 return 掩盖已提交 claim。

run/domain、episode generation、publication/window/transition、claim/request、facts token、authority receipt、terminal key及collector slot分别保留。本轮为一个source rollout迁移到一个exact target，episode generation不被当作rollout generation；没有执行rollover，JSON也没有额外独立的rollout generation数字字段，不能补造其运行计数。rollout绑定由canonical对象、journal及seal指纹约束。两个 episode 的 old pre-reset sidecar 仍为143维；不从新 P2 重建旧完成数，也不跨 true terminal bootstrap。

## 5. 真实 Resource Witness 与 Exact Prefix Seal

| 见证字段 | 实际只读来源与检查 |
|---|---|
| run/domain/publication/OPEN | Host attempt 名称、retained domain/current-read port 的真实 identity、fence window；拒绝 active step/reset |
| live request/binding/pending receipt | 各 context.runner、adapter.binding_for/pending_result；adapter 没有公开 delivery 投影，定向只读 retained `_deliveries` |
| pending terminal/ACK | 原 terminal consumer port 当前 pending artifacts；非空禁止 continuation/seal |
| OFF/retirement/接收门 | 同一 OwnedCameraCapture 实际 updates_enabled readback、`_accepting`、retirement、独立 completion observer 与原 OFF quiet/排空协议 |
| 健康与 hold | 原 native_validity、guarded session current_state、check_arrived_hold、Camera identity/initialized/not released、sticky errors、OFF 后无新增 unique product completion |
| learner/reward 健康 | route、collector、reward ledger 的实际 poison 状态；不是人工固定 True |
| 计数 | Host admitted reset/rebuild/process/native ticks；collector public consumption_count/imported_slot_count；不以 journal 长度替代独立消费数 |

`no_inflight_capture` 的含义严格限定于上述**软件接收门关闭及原独立 OFF/排空协议成立**；本实现没有硬件 GPU 队列探针，不能把它宣传为测得 GPU/驱动所有内部队列为零。资源见证只在实际无 live/pending 工作的安全边界采集。

完成两 episode 后停止业务 physics，L1 journal 验证完整前缀、terminal receipts、原 storage、模型/optimizer/ValueNorm 状态摘要和真实计数，再导入全新 exact `T_eff` canonical target。保留 T_eff transitions 与 T_eff+1 states；不原地改 T/cursor、不 padding、不丢 forced 行、不再次 actor sampling/terminal consume/ACK/timeout forward。

source 正常进入 `SEALED_TRANSFERRED`，target 为 `SEALED_READY`；source 禁止继续 collect/returns/update，迁移异常双方 freeze。target 的单次未来 ownership 不等于本轮获准执行更新。

适用的原 reviewed preflight 核对 config、reset==1、real steps==T_eff、完整 actor/critic slots、terminal keys、canonical actor evidence、当前绑定、rollover compatibility、critic 参数版本、同一个 live ValueNorm 及 actor/critic partitions。封存与 preflight 前后同时比较 Host counters 和实际 model forward counters，禁止其推进物理或额外 forward。

正式 returns/advantages、依赖它们的完整 immutable update plan、HAPPO factor/update、ValueNorm update、after_update/rollover 和 checkpoint progression仍未执行。本轮 operation guard 对 backward、Adam.step、ValueNorm.update、returns、finish_rollout、real permit、after_update、torch save/load 设置失败计数器；forward hook 仅计数、不修改输出。它不替代原 validator。

## 6. 有限跨 Episode 名义路径准入

`NOMINAL_LEARNING_PATH_PREFLIGHT_PASS`：覆盖两机器人各正反序的 **4 个 Episode 1 名义终态代理**，从每个终态到下回合两个合法首任务及 remaining 的 **8 条 Episode 2 完整顺序候选**，以及 **16 种双机顺序组合**。24段路径共14400 ideal ticks、43200次原生产 AABB 检查；每段600 ticks满足原稳定到位判据，未筛 seed、缩 mask 或强制顺序。

名义终态代理是第二任务的原 PoseMonitor arrival 与 check_arrived_hold 状态；跨界保留 q/dq/q_cmd、controller/integrator generation、clock 和原 zero-q trust anchor，目标保持初始冻结。独立完整 trust-box enclosure 同时约束两机任意相对进度和等待，并非仅验证同步时刻。

本次 CPU 名义统计：最小 arm-ground 1.239997059m、最小禁止 self gap0.014575638m、最大 |q|0.022584129rad、最大 raw DLS0.002796566rad、最大 command step0.000046610rad、最大 command speed0.005593188rad/s；cross margin-expanded gap0.270116059m满足0.25m要求。

这些结果采用解析 FK、NumPy DLS 与理想 command tracking，**不是实际 PhysX、contact force/freshness、相机 C/OFF、receipt 或额外保持时长验证**。真实终态偏差与跨回合执行仍由保留的 actual joint/contact/native/geometry/cross/hold guards约束，真实 App 只证明它实际走到的有限轨迹。

## 7. CPU 验证、命令与局部修复

首次 App 前累计 **54 个独立测试方法、106 个 subtests 通过**，14份相关 Python 语法检查通过。最终 backend 诊断 deepcopy 修正后另复测已有 Host/fresh-model 集成方法1次通过；它已属于14个 Host 方法，**不能再加成55个独立方法**。未重跑 Phase B 全资格套件或 CR12 历史物理验收。

| 组别 | 方法 / subtests | 证据性质 |
|---|---:|---|
| backend | 8 / 5 | 真实 canonical learner、fresh CPU模型、明确 synthetic physics；不是 PhysX |
| Host | 14 / 7 | 生产 Host 与实际 resource/reward 接线，fake physics/Camera；含 fresh CPU models→seal/preflight |
| paths | 10 / 23 | CPU 名义轨迹/几何、失败 candidate 拒绝及 import 副作用检查 |
| entry/supervisor/Camera | 22 / 71 | CPU 参数/冻结/分类验证、真实 canonical CPU trace 投影、fake Camera，加源码 AST 检查 |

覆盖两次 terminal/ACK、状态继承、Camera四次合法复用及第五次拒绝、NO_CLAIM时间代价、每 episode C 去重、旧eval零reward、budget/partial/post-authority failure、未OFF/live binding拒绝、所有权迁移、终态资源见证和禁止操作。方法与 subtest 分列，不能相加宣称160个独立测试。

全部命令 cwd 为仓库根；解释器先经 `conda run ... python -I -B -c "import sys; print(sys.executable)"` 确认。以下列出针对性检查的完整复现命令；各组实际执行结果及已保存的原命令见辅助证据，不涉及 App：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -B scripts/environments/_cr12_learning_path_preflight.py --output logs/scan_assignment/20261010_cr12_learning_l2/repro/path_preflight.json
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -B source/isaaclab_tasks/test/test_cr12_learning_l2_paths.py -v
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -I -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_learning_l2_host.py -v
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_learning_l2/repro/validate_backend_cpu.py cpu_backend_03
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_learning_l2/repro/run_cpu_entry_supervisor.py
```

paths 测试139.156秒、Host 53.278秒；最终 Host 集成复测约10.17秒。paths 日志中的临时 `PREFLIGHT_BLOCKED` 是故意注入失败的 CLI 拒绝用例，不是正式路径准入失败。一次多行 Conda 参数调用在 Python/测试启动前失败，原错误单独保留，随后定向复测通过；不计为模型或 App 尝试。

pre-App 独立 review 补强 raw callback 的严格数值/device准入、封存前后 forward计数范围及诊断 deepcopy；对应CPU最终记录保留版本hash。首次正式 CUDA 构造暴露的问题另列于第9节，不能用先前CPU PASS掩盖。

修复后最终准入为 **61个独立方法、129个subtests**：backend10/8、Host14/7、paths10/23、entry/supervisor/Camera27/91。Host/paths未改变的组沿用上述证据；Host已有集成方法再次通过，不重复计数。10份受影响Python再次语法通过。新增CPU包括原ValueNorm跨设备复制导致Parameter注销的meta复现、修复构造/统计只读，以及只允许本次精确0业务步构造失败的监督器重试准入；不是放宽所有学习失败重试。

修复后的实际定向命令为：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_learning_l2/repro/validate_backend_cpu.py cpu_backend_04
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_learning_l2/repro/run_cpu_entry_supervisor_02.py
```

## 8. 真实运行命令与输入条件

正式入口为 `E/run_cr12_learning_collection.py`，由本轮 owned-process supervisor 启动；Windows GUI/D3D12、cuda:0、enable_cameras、external-forces-every-iteration=on。沿用成功过的显式窗口候选 x/y64、normal-state、persistent1440×900及 task-private user config；这只是输入条件，不证明旧120×0唯一根因。

以下为本轮实际监督入口命令，依次在首次冻结后运行attempt1，再在修复/CPU/重新冻结后运行attempt2。**属于历史执行记录；本轮2/2已耗尽且已经PASS，不能再执行追加App。** cwd=`E:\Project\IsaacLab_HARL`：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_learning_collection.py --prepare --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_learning_collection.py --run --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_learning_collection.py --prepare --attempt 2
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_learning_collection.py --run --attempt 2
```

第二次监督器实际child完整命令如下（仅为可读性分行）；child环境覆盖为 `PYTHONUTF8=1,HEADLESS=0,ENABLE_CAMERAS=1,LIVESTREAM=0,XR=0`。首次相同固定参数使用`attempt_01`自己的输出、preflight和private_config；原始两个argv分别保存在command.json。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -u scripts/environments/run_cr12_learning_collection.py `
  --usd-path 'E:\Project\IsaacLab_HARL\source\isaaclab_tasks\isaaclab_tasks\direct\scan_mobile_manipulator\assets\rokeaCR12\derived\fixed_lift0_v1\usd\cr12_fixed_lift0.usd' `
  --output-dir 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261010_cr12_learning_l2\attempt_02' `
  --device cuda:0 --external-forces-every-iteration on --enable_cameras --info `
  --integration-case cr12_partitioned_m2n4_learning_l2_v1 --policy-seed 20261009 `
  --policy-preflight 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261010_cr12_learning_l2\attempt_02\preflight.json' `
  --gui-startup-diagnostics `
  '--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261010_cr12_learning_l2/attempt_02/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false'
```

## 9. 真实结果与失败记录

### 9.1 首次失败、局部修复与第二次准入

attempt_01 为 `CR12_LEARNING_L2_FAIL`：App 构造22.031秒，全所属进程树30.421秒；实际 native window1440×900/D3D12及启动候选只读检查通过，目标和Conda自然exit0、监督exit1，无超时、强杀或残留所属进程。`process_exit_pass=true` 不等于业务通过。

首个失败发生在 fresh models 准入：`Cr12LearningContractError: live_valuenorm: ValueNorm statistics must have the expected finite dtype/device/shape`。actor/critic构造已发生，整组模型尚未通过严格准入；Host物理initial reset、正式actor采样、claim/request及业务physics均未开始。trace文件为空、`completed_physics_steps=0`、`controlled_step_attempted=false`。旧failure诊断又访问尚不存在的robot0 context，产生secondary `KeyError: 0`；原始两项错误均保留，不覆写首attempt为成功。

已安装HARL的 `ValueNorm.__init__` 采用 `nn.Parameter(...).to(**tpdv)` 后赋属性。跨设备复制返回普通Tensor，统计属性存在但不再注册进 `state_dict()`；CPU同设备返回原Parameter，因此此前纯CPU检查没有暴露它。repo-local `build_readonly_valuenorm()` 改为先CPU构造已注册模块，再 `Module.to(device=target,dtype=float32)`，同时更新普通dict `tpdv`，迁移完成后才进行原live model校验和journal指纹。installed HARL、L1严格三键/shape/dtype/device/finite校验及统计公式均未修改。

定向CPU使用meta设备强制复制，实际复现原构造 `state_dict()=={}`，修复后exact ValueNorm类、三个registered Parameter、dtype/shape/device及requires_grad=False保持；另一用例确认CPU normalize/denormalize不改变统计。修复版backend10方法/8subtests通过，生产Host+fresh CPU backend集成方法单项10.273秒再次通过。meta仅证明注册迁移机制；随后第二次真实cuda:0构造、采集、seal和preflight全部通过，才构成本轮实际CUDA修复证据。

entry同时修复尚无Host contexts时的失败诊断。supervisor仅为本次准确的ValueNorm错误、0physics/未controlled step/无setup/空history和trace、自然退出无nativefault、修复证据hash及CPU通过开放第二次准入；其他业务/守卫/契约失败仍不能借此重试。已使用原seed和原物理/数据判据重新冻结后运行，没有进入首次随机动作结果选择。

### 9.2 第二次实际业务、Reward 与 Collector

attempt_02 为 **`CR12_LEARNING_L2_REAL_COLLECTION_PASS`**。App构造14.218秒，全所属进程树193.391秒，target/Conda/supervisor均exit0；无timeout、强杀、残留owned PID或nativefault。业务完成、history/authority/custody、预算、连续性、Camera、storage/seal/preflight、冻结模型、trace、setup/guard/配置、启动/自然退出及双terminal transport共19类谓词全部通过，退出后从原result/trace只读重算仍全部通过。

| 实际统计 | Episode generation 0 | Episode generation 1 | 全进程业务合计 |
|---|---:|---:|---:|
| r0任务顺序 / r1任务顺序 | 1→0 / 3→2 | 1→0 / 2→3 | 每机器人4次合法任务实例 |
| C / released tasks / new failed pairs | 4 / 0 / 0 | 4 / 0 / 0 | 8 / 0 / 0 |
| transitions / collector slots | 112 / 0…111 | 112 / 112…223 | 224 |
| 业务physics ticks / dt折算秒 | 1344 / 11.2 | 1344 / 11.2 | 2688 / 22.4 |
| policy rows（r0,r1） | 2,2 | 2,2 | 8 |
| forced rows（r0,r1） | 110,110 | 110,110 | 440 |
| NO_CLAIM policy rows | 0 | 0 | 0 |
| exact formula team reward | 3.9552 | 3.9552 | 7.9104 |
| float32 stored reward之和 | 3.9552001067786478 | 3.9552001067786478 | 7.9104002135572955 |

业务render1344次，warm2 physics另列，setup0、partial0；终止native总tick2690。业务秒按实际tick差×固定dt计算，与浮点native clock约22.400001秒的表示差异不混用。全部448个actor行保留，actor有效loss行active×DVM为8，密度1.786%；真实actor forward各4次，critic forward224次。I3 route阶段224次包括forced续行，并不等于每个actor执行224次采样。

220个无新增C槽的精确reward为−0.0004；4个双C槽为1.9996，float32存储分别约−0.000399999989895、1.999600052834。最后C与terminal同槽，reward receipt在rebuild前取得旧owner/task，两个机器人同值；无history/ACK重复奖励。原始U布尔事件没有独立落盘，不能将表中的failed-pair0直接称为“独立实测U=0”；实际没有UNAVAILABLE结果状态、八个delivery均completed，结合adapter只在completed_unavailable分支发U可作源码归因，但与直接记录U分开。

真实 admitted reset=1、logical rebuild=2；source collector消费224，target消费0/import224；每份actor及critic各225个state slots。没有丢弃440个forced行，也没有padding至840。实际T_eff224来自两次真实完成，并未写死为112×2。

### 9.3 Terminal、身份与四组代表性 Raw→Claim→C 链

两个true terminal均为 `ALL_TASKS_COMPLETED`（reason1），`terminated=true,truncated=false`；keys分别 `(env0,episode0,transition111)` 与 `(env0,episode1,transition223)`。各次history的旧completion_count=[2,2]、coverage四任务全true，critic和audit sidecar均143维，无bootstrap。facade复制两份history并完成各自ACK，最终pending terminal=0。最后current P2为store231、episode2、transition223、completion_count=[0,0]、任务重新AVAILABLE且无result；这个新P2只用于最终合法boundary，不能替代旧sidecar。

同一 `run_instance_id=attempt_02`、retained domain进程内identity=`0x130e5715f00`。首current publication/window为 `0x13e87ef6240 / 0x130b91a9a40`；slot111的next与slot112的current均为 `0x13e4dc50780 / 0x13e4dd10ac0`，最终为 `0x13e501e9300 / 0x13e5006dc40`。这些是不透明Python对象身份的日志表示，不是跨进程可恢复地址。原canonical链校验每个next/current；输出共有224条提案、224条commit和最终seal记录。

| episode / proposal slot | raw动作（r0,r1） | 原behavior logprob（r0,r1） | claim源P2→提交P2 / token | C slot = facts token / authority receipt |
|---|---|---|---|---|
| 0 / 0 | 1,3 | −1.1190794706344604, −1.095847249031067 | 1→2 / 0 | 55 / 56 |
| 0 / 56 | 0,2 | −0.6942415833473206, −0.6857102513313293 | 58→59 / 1 | 111 / 112 |
| 1 / 112 | 1,2 | −1.1191006898880005, −1.093129277229309 | 116→117 / 2 | 167 / 168 |
| 1 / 168 | 0,3 | −0.6945193409919739, −0.6871342658996582 | 173→174 / 3 | 223 / 224 |

表中每行对应两个独立robot request，共8条完整任务链；当次raw均合法并成为相同effective，DVM均true、active均1。首任务mask分别允许r0{0,1,NO_CLAIM}、r1{2,3,NO_CLAIM}，剩余任务由canonical mask约束，没有覆盖选择或重算logprob。起始business tick为0、672、1344、2016，receipt后retire分别在672、1344、2016、2688。

例如首回合r0 task1的goal/capture为 `attempt_02_e0_r0_t1_claim0_goal` / `attempt_02_e0_r0_t1_claim0_capture`：slot0 raw1/logprob−1.1190794706344604→claim token0→fresh frame526→OFF→slot55事实token55→authority receipt56→reward owners含(task1,r0)→retire672。第二回合同一task1是新实例 `attempt_02_e1_r0_t1_claim2_goal` / `attempt_02_e1_r0_t1_claim2_capture`：slot112 raw1/logprob−1.1191006898880005→claim token2→fresh frame1198→OFF→slot167/token167→receipt168→本episode新增C→retire2016。二者都由同一原collector实时接收；请求长身份和独立PNG/metadata随各episode保留。

### 9.4 Camera、Custody 与原物理守卫

| 每台Camera lifetime请求 | episode | r0 task / r1 task | ON frame baseline→实收frame | business begin→retire |
|---|---:|---|---|---|
| 1 | 0 | 1 / 3 | 0→526 | 0→672 |
| 2 | 0 | 0 / 2 | 526→862 | 672→1344 |
| 3 | 1 | 1 / 2 | 862→1198 | 1344→2016 |
| 4 | 1 | 0 / 3 | 1198→1534 | 2016→2688 |

两台Camera/product相互独立；同步运行可具有相同全局source frame，身份并未混用。八次source time均严格晚于ON、frame高于baseline、ReferenceTime匹配、长身份一致，OFF均confirmed。request成功时OFF为30 render机会/30 quiet，继续到receipt/retire边界时记录35/35，OFF后在途事件计数0。每台prepare/initialize/product create/Camera create/observer create各1次，begin/OFF/retire各4次，最终release各1次，error列表为空。8份immutable readonly RGBA custody及640×480 PNG/metadata实际存在；frame context为receive-time cached state，不宣称精确曝光pose。

两机各自clock/joint/contact/geometry/frame/render_clock六guard均执行2688次；command/sanity/render各2688/5376/1344次。14个contact sensors均baseline1、advance2688、attempt2689，float32/cuda:0身份/generation保持，无first failure；最大禁止接触力0N、root最大平移/转动0。最低arm collision world Z为r0 1.239998763600324m、r1 1.2399987636131602m。cross geometry8065次（initial1+actual2688+command5376）、806500 logical pairs，whole-robot AABB轴间隔下界1.1359997480628685m；fine pairs0，因此该值不是逐网格精确最小距离。

这是本次实际任务顺序、状态继承与相机协议的真实Isaac运行证据，不扩展为全部策略轨迹PhysX资格或实体机器人集成证明。

### 9.5 真实 Seal、只读 Preflight 与禁止操作

两份seal资源快照均取真实OPEN、episode2，active runner/live binding/pending receipt/pending terminal均0，OFF/healthy成立，route/collector/reward无poison；数据来源见第5节。`source_kind=cr12_runtime`，`numeric_equivalence_pass=true`，source=`SEALED_TRANSFERRED`，target=`SEALED_READY`，exact T_eff224。采集前、封存及只读preflight的学习状态digest一致：`21f13570c17280b99c21583db57a07c848be44cc9145938dcdd10162a9dd5611`。

十项原read-only preflight为 owner、real_counts、complete_slots、terminal_keys、canonical_actor_evidence、current_identity、rollover_digest、critic_guard、valuenorm_interface、exact_partitions，全部PASS；actor/critic partition count各1。seal/preflight没有额外physics或model forward。实际CUDA ValueNorm三个registered统计Parameter及其dtype/device/shape通过原strict validator，统计、网络权重和optimizer状态保持。

returns_and_advantages、advantage-dependent immutable plan、mutation authority/audit、optimizer/ValueNorm执行、rollover执行、S10 quiescence六类后续能力仍deferred。guard实测 `Tensor.backward`、`torch.autograd.backward`、`Adam.step`、`ValueNorm.update`、buffer两种returns、buffer.after_update、route.finish_rollout、route.acquire_reviewed_update_permit、torch.save、torch.load共11项计数全部0；source/target returns flags均false，execution permit未请求/未授予。构造optimizer对象不等于执行optimizer step。

本轮物理业务、canonical在线数据、seal/preflight、正常退出均PASS；**正式学习更新NOT RUN，策略性能NOT EVALUATED**。两次独立App额度已耗尽，同时满足首次完整PASS停止条件；没有追加App、第二轮采样、视频、checkpoint或Git写操作。

业务完成、collector契约、seal/preflight、正常退出分别判定；合法TIME_LIMIT未完成四任务、仅一episode完成、或两episode完成但seal失败，均不能给整体 `CR12_LEARNING_L2_REAL_COLLECTION_PASS`。不补造 raw U=0，也不从机器人状态列表直接冒称独立U事件计数。

## 10. L3 前的数据寿命与未验证事项

本轮 canonical route、receipt/envelope、journal、current/window身份和 sealed target 是同一 App 内的真实 Python对象。App退出后这些对象及单次所有权不再存活。磁盘JSONL、slot摘要、hash和证书用于审计本次数据正确性，**不是已实现跨进程可恢复的训练rollout**。

本轮没有通用checkpoint、canonical对象重建或行为概率再构造接口。未来L3应在新授权的真实采样运行中重新采集并在同一进程执行reviewed update，或先独立审阅明确的持久化/恢复合同；不能直接把本轮JSON重建为新envelope后训练。

L3仍需在实际安全terminal/OFF/no-binding边界验证真实执行许可、正式returns/advantages、完整immutable plan、HAPPO factor/优化、ValueNorm更新、rollover/quiescence和checkpoint progression。L2即使完整PASS也只证明连续真实数据产生与精确封存，优化为NOT RUN、策略质量NOT EVALUATED；不自动开启L3、长期训练、多seed实验或公共train/play gate。

交付只读审计确认HEAD/main及空index保持；11份初始保护文件、第二次174+11冻结输入、首次FAIL哈希及空trace保持，所有记录的owned PID已退出。本报告37个相对链接有效，无待填写占位；`git diff --check`通过。TASK_PROGRESS和REPORT_INDEX仅局部更新本轮状态/导航，未改写历史报告或清理工作区。

## 11. 辅助证据对应表

下列 `logs/` 文件为本机证据，可能受忽略规则影响；不能假定新checkout包含。链接从本报告目录解析，未复制整套RGBA或录像。

| 结论/检查项 | 文件位置 | 定位与用途 |
|---|---|---|
| 初始HEAD/worktree/保护文件 | [workspace_before.json](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/workspace_before.json) | 原始dirty/index和保护基线，不用HEAD替代工作区实现 |
| CPU方法/subtest/语法汇总 | [cpu_admission_summary.json](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/cpu_admission_summary.json) | 54/106、14语法；synthetic证据边界 |
| Host连续性与最终集成复测 | [Host日志](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/host_cpu_tests.txt)、[最终复测](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/host_backend_final_check.json) | 14方法及已有方法单独复测，不重复计数 |
| 有限路径准入 | [path_preflight.json](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/path_preflight.json)、[CPU命令/日志](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/path_cpu_tests.txt) | 候选/几何/限制；非PhysX、非正式策略采样 |
| canonical CPU collector/seal | [backend summary](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/cpu_backend_03/summary.json)、[CPU trace](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/cpu_backend_03/trace.jsonl) | 真实canonical类型、synthetic物理 |
| entry/supervisor/Camera CPU | [summary](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/cpu_entry_supervisor_01/summary.json) | 22方法71subtests，含fake Camera和AST |
| 首次输入/实际命令 | [preflight](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_01/preflight.json)、[command](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_01/command.json) | 163+11冻结输入、11保护hash及真实child argv |
| 首次真实失败/退出 | [result](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_01/result.json)、[supervisor](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_01/supervisor_result.json)、[console](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_01/console.log) | 保留首FAIL、0业务步和secondary诊断，不回写分类 |
| 修复与最终CPU准入 | [engineering_fix_01](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/engineering_fix_01.json)、[cpu_admission_after_fix](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/cpu_admission_after_fix.json)、[backend04](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/cpu_backend_04/summary.json)、[外围02](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/cpu_entry_supervisor_02/summary.json)、[Host复测](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/host_backend_valuenorm_fix_check.json) | 精确构造修复、61方法/129subtests、CPU与CUDA证据分开 |
| 第二次输入/完整命令 | [preflight](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_02/preflight.json)、[command](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_02/command.json) | 174+11冻结输入、原seed、修复凭据、private config |
| 第二次完整业务/退出 | [result](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_02/result.json)、[supervisor](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_02/supervisor_result.json)、[console](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_02/console.log) | host_summary.rebuilds、requests、terminal_history、learning_collection、19项完成检查及自然退出 |
| 原始学习trace/退出后复算 | [learning_execution_trace](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_02/learning_execution_trace.jsonl)、[final_runtime_summary](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/final_runtime_summary.json)、[只读复算脚本](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/repro/audit_final_runtime.py) | 224提案/224commit、原始logprob/critic/reward/identity、分episode统计和独立重算；不是恢复接口 |
| 两条跨episode原始采集 | [ep0 r0 task1 PNG](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_02/episode_000/robot_0/task_1/claim_0/camera_rgba.png)、[metadata](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_02/episode_000/robot_0/task_1/claim_0/capture_metadata.json)；[ep1 r0 task1 PNG](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_02/episode_001/robot_0/task_1/claim_2/camera_rgba.png)、[metadata](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/attempt_02/episode_001/robot_0/task_1/claim_2/capture_metadata.json) | source526/1198及claim0/2；其余六份位置由result.requests逐条关联 |
| 本轮独立App预算 | [首次process_created](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/app_budget/attempt_01_process_created.json)、[第二次process_created](../../../../../../../../logs/scan_assignment/20261010_cr12_learning_l2/app_budget/attempt_02_process_created.json) | 2/2已实际创建，旧窗口预算不混用，禁止追加 |
| Host与backend来源 | [Host](../../../../../../../../scripts/environments/_cr12_lifecycle_host.py)、[learning backend](../../../../../../../../scripts/environments/_cr12_event_learning_backend.py) | 连续性、witness来源、reward位置、原route接线 |
| 已审L1实现边界 | [L1主报告](CR12_LEARNING_CONTRACT_AND_PREFIX_SEAL_L1_IMPLEMENTATION_REPORT.md)、[原sealer](../../../assignment_cr12_rollout_seal.py) | 复用exact prefix ownership与适用只读preflight |
