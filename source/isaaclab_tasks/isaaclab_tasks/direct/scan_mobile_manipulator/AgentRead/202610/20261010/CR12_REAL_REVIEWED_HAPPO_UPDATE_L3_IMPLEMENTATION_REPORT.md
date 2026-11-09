# CR12 Learning L3：真实 on-policy rollout 与一次 reviewed HAPPO 更新

日期：2026-10-10。工作区：`E:\Project\IsaacLab_HARL`。**整体 PARTIAL，待 GPT/用户审阅：真实 K8、exact seal 和唯一 reviewed 更新已完成；原监督器误判一项，实际退出 1，不能满足本轮完整 PASS 所要求的监督 exit0。**

## 1. 授权、源码身份与证据边界

用户本轮明确接受 L2 的真实 K2 采集结果，授权新 App 内 K8 连续采集、一次原 reviewed HAPPO 更新及针对性 CPU 检查。L2 独立额度 2/2 为历史事实；本轮独立最多 2 次 App、最多一次成功更新。Phase B COMPLETE / GPT REVIEW PASS / CLOSED 保持，不重新验收历史阶段。

开始时只读记录：branch `main`，HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index 为空。真实输入为当前含既有修改及未跟踪文件的工作树，不是纯 HEAD。`logs/scan_assignment/20261010_cr12_learning_l3/repro/workspace_before.json` 在本轮编辑前保存状态及 171 份相关文件摘要。既有录像、CR12、L1/L2、历史 FAIL 和文档修改保留；本轮不执行 Git 写操作或清理。

本文使用：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`R=logs/scan_assignment/20261010_cr12_learning_l3/repro/`。`logs/` 证据受现有忽略规则影响，当前仅本机可取，未提交、未制作 ZIP；新 checkout 不自动包含。JSON 是审计材料，不能恢复已退出进程的 canonical 训练对象。

前置：[L2 实施及连续采集](CR12_CONTINUOUS_EPISODE_AND_COLLECTOR_L2_IMPLEMENTATION_REPORT.md)、[L1 reward/seal](CR12_LEARNING_CONTRACT_AND_PREFIX_SEAL_L1_IMPLEMENTATION_REPORT.md)、[学习就绪设计](../20261009/CR12_LEARNING_READINESS_AND_CONTINUOUS_ROLLOUT_DESIGN.md)。这些报告保留形成时状态，当前接受依据本轮用户明确授权。

## 2. 分层结果

| 层 | 本轮结论 | 证据含义 |
|---|---|---|
| A Real Rollout Collection | PASS | 同一 App 完成 K8、32 个 owner-qualified C、907 transitions、8 次 terminal/history/ACK及全部物理守卫 |
| B Exact Seal / Training Admission | PASS | 实际 T_eff907、908 state slots、数量门、同进程资源见证及一次真实 permit 申请/消费 |
| C Reviewed HAPPO Update | PASS（事务及数值证据） | 原 returns/plan、两 actor/factor、critic/VN/Adam、audit、rollover、S10、progression 全部完成；与原监督器退出失败分开记录 |
| D Strategy Quality | NOT EVALUATED | 一次工程更新不证明策略更优 |

App 实际消耗 **1/2**，没有第二次 App、第二次更新或 checkpoint。本轮原监督分类为 `CR12_LEARNING_L3_FAIL`，31 组中仅 `critic_and_valuenorm=false`；其原因是新增监督器对原描述字段 `remainder_safe` 的误读，详见第9节。原 FAIL、监督进程真实 exit1 和冻结输入均保留。修正后的离线复核不改写原退出码，因此不宣称 `CR12_LEARNING_L3_REAL_REVIEWED_UPDATE_PASS` 整体验收；CPU/fake physics/mock permit/名义路径也不代替真实运行。

## 3. 实施范围与复用关系

| 文件 | 本轮变化及责任 |
|---|---|
| `E/_cr12_learning_l3_profile.py` | 显式私有 K8/T2048 profile、预算、样本门和 frozen manifest |
| `E/_cr12_event_learning_update_backend.py` | 复用连续采集；实际 sealed tensor 数据门；唯一 binding 调用；只观察原调用的数值及失败审计 |
| `T/assignment_cr12_event_training_adapter.py` | CR12 backend 身份/证书/真实计数绑定；single-use permit；原 real/full transaction；原成功顺序下的 progression |
| `E/run_cr12_learning_update.py` | 私有 GUI/CUDA 入口；资源初始化、K8/update、最终业务检查和自然清理 |
| `E/supervise_cr12_learning_update.py` | 固定任务根目录、预算事实、独立进程树、180/4200 秒上限和分层完成判据 |
| `E/_cr12_learning_l3_path_preflight.py` | 原运动学/控制数学下的 K8 全局部前缀资格检查，不采样策略、不启动 PhysX |
| `E/_cr12_event_learning_backend.py` | L2 默认不变；将 profile 名、容量、回合数显式参数化，由 L3 子类选择 K8 |
| `E/_cr12_lifecycle_host.py`、`E/_cr12_camera_capture.py`、`E/run_cr12_single_view_capture.py` | 仅显式 L3 启用 K8/Camera lifetime16 的已有 continuation 接口 |
| `T/assignment_cr12_rollout_seal.py` | 提取可在更新前后调用的真实资源/身份/物理计数边界校验；原 preflight 仍保留全部学习状态和 slot digest 检查 |
| `Q/test_cr12_learning_l3_*.py` | 分别验证 Host、路径、canonical 数据/adapter、私有入口和监督器；证据类型分开记录 |

没有复制 HAPPO/GAE/authority/collector。原 `assignment_event_training_real_isaac_adapter.py`、`assignment_event_training_full_transaction.py`、actor/factor/critic 数学、L1 reward、v2 schema、CR12 资产/root/目标/控制器均作为被复用输入，不能把它们的既有工作树修改误算为本轮改动。

## 4. 固定配置和时间语义

私有 profile 为 `cr12_partitioned_m2n4_learning_l3_v1`。E1/M2/N4，r0→task0/1、r1→task2/3。预声明 K8；在线 T_max2048；每 episode420 完整 Host transitions；process2048；D12、physics dt=1/120s、business 上限24576 ticks。失败 partial ticks 仍计消耗。warm/setup 单列，不制造训练槽。

每 robot/episode 新 request≤2，每 Camera lifetime≤16，全进程≤32。沿用原新 request reserve1812 ticks，并独立检查 episode/process 余额。App constructor180秒、完整所属树4200秒。保留 GUI、D3D12、cuda:0、enable_cameras、私有 user config、external-forces-every-iteration=on 和已成功窗口候选；不宣称历史 120×0 故障唯一根因解决。

Fresh actor 两份独立 `145→256→256→5`，critic `143→256→256→1`，float32、ReLU、输入/hidden LayerNorm、orthogonal 初始化/gain.01、无 recurrent/share_param。正式 seed20261009 只初始化一次，K8 间 RNG 连续，模型/Adam/ValueNorm 在采集期冻结。

原 L1 model_args：actor/critic LR=.0005、Adam eps=.00001、weight_decay=0；epochs各1、minibatches各1；gamma=.999、lambda1、GAE/proper-time-limits/ValueNorm 开启；clip=.2、entropy_coef=.01、value_loss_coef1、max_grad_norm10、Huber delta10、policy active masks开启。实际 Adam groups/parameter ownership 和 installed HARL 源码另行冻结核对。无学习率调度、超参数搜索或 optimal 配置声明。

Reward 保持 `ΔC − 0.004 × 实际业务physics秒数`，team broadcast。一个完整 D12 槽时间代价 .0004；NO_CLAIM 的合法等待不删、不填充、不换 seed。C 必须由同 retained domain 的 authority 产生且 owner-qualified、每 episode/task 去重。R、failed-pair 和 robot-unavailable 事件直接从同一 authority result 统计；没有把工程诊断推测成独立原始 U 信号。

## 5. 数据准入、seal 和唯一所有权

同一 Host/domain/model/camera 连续执行。原 learned route 生成 proposal/envelope，facade 使用 effective assignment 执行，原 collector 保存 raw action、原 behavior logprob、DVM/active、完整 actor/critic 时间序列。forced 行仍保留在 critic 时间线上，仅 actor loss 由 active∩DVM 控制。

K8 完整 terminal/history/ACK 后停止业务 physics。`seal_completed_prefix()` 以实际 committed slots 得到 T_eff；不按896历史估计截断，不 padding2048，不压缩 DVM，不从 L2 JSON 构造 storage。source→SEALED_TRANSFERRED，exact target→SEALED_READY，同一套原模型引用保留。

准入检查：K8/32C、每回合四任务/单一真实 completion terminal、无 timeout bootstrap、完整 T/T+1 槽、current/next 对象连续、终端键与 collector 一致、原 envelope/raw/logprob/mask 一致、reward 与 C/时间逐槽严格对应、两机 reward 相等、所有 reward/value 有限、reset1/rebuild8/physics12T/consumeT/importT 分开、无 poison。每 actor active∩DVM≥16、真实 task proposals≥8、至少4行有≥2个真正合法 task 候选。

证书原 preflight 再核模型/optimizer/VN、每槽 digest、profile/schema、实际 counters 和当前资源边界；数据门前后均调用只读 preflight，防止 validator 自身改变数据。实际 Camera OFF、requests/bindings/receipts/terminal slots 清空、healthy/no poison 是 live supplier 的事实；对象 id 字符串仅供审计，许可依赖原内存对象身份。

CPU synthetic 证书仅能 mock permit，不能转换成 real。real permit 绑定 exact target/seal token，申请和消费各一次。失败冻结同 batch，不能重取许可或重新调用。成功 target 为 UPDATE_CONSUMED、`next_rollout_ready=False`，这是本次 imported one-use owner 的正确关闭状态，不要求旧可续采路线的 True。

## 6. 原 reviewed 链与 mutation 边界

Binding 调用原 `execute_real_isaac_single_transaction_v1`，由其调用原 `execute_full_learner_transaction_v1`。没有 `runner.train()`、`route.finish_rollout()`、stock returns、预先手算正式 returns 或第二次优化。

合法顺序由当前源码决定：原 preflight/permit消费 → final value → 唯一 `compute_event_returns()` → 原 advantages/归一化 → 固定 actor 顺序及 immutable actor/critic plan → full S0–S4 → 原 pre-mutation observer → S5 ordered actors/factors → S6 critic/ValueNorm → S7 audit → S8 rollout mode → critic/terminal ledger/actor storages rollover → S9 → S10 quiescence → imported target消费关闭。

在第一步参数 mutation 前，observer 核真实资源/physics 不变、source hashes、原参数和 Adam 初态不变、计划非空，保存完整实际 plan、actor顺序、batch/有效行覆盖、behavior证据、returns/advantages统计、expected backward/step/VN 次数。预期值来自本次 plan，不硬编码旧 Phase B 的5/10。CPU 可走原 returns/plan/S0–S4 后主动停止，不能据此宣称 optimizer PASS。

新增观测 wrapper 每次委托原函数一次：记录 actual backward/Adam/ValueNorm/returns/rollover；区分 behavior、factor_pre、loss_current、factor_post logprob；记录 entropy、ratio、DVM 外恒等/原 factor 保留；没有额外模型 forward 或重算 behavior。VN shadow 只在独立小 tensor 上按 installed 源码的同顺序 recurrence 计算期望，与唯一原 VN.update 的实际结果精确比较，不调用 shadow update。

后审要求每 actor及critic真实有效梯度有限且非零、参数实际变化、Adam step 与 plan 一致、moments有限且确实形成、VN recurrence一致、原 factor/audit/rollover/S10 全部通过。compact partial-state audit 在异常时保留参数变化/当前梯度/Adam/VN/因子/计数；不保存 checkpoint tensor、不回滚、不再训练同 batch。

完整成功之后才调用原 `progression.record_completed_update()`，再 `guard.mark_update_complete()`。四组真实 calls/returns 分别覆盖 permit、reviewed transaction、progression、guard；成功各1，失败保留 calls1/returns0等区别。progression 初态 completed0，horizon1；不调用会把单次 horizon 的 LR 降至0的旧线性调度。原 checkpoint 成功边界借鉴而 checkpoint I/O 完全禁止。

## 7. CPU 验证与实现期修复

解释器已核为 `C:\isaacenvs\isaac45_harl\python.exe`，使用 `D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl`。CPU 使用显式 seed12345，不使用正式20261009采样、不启动 CUDA/App。

App前 CPU 准入 **PASS：61 个独立 L3 方法、134 个 L3 subtests，另10个 L2默认回归方法，共71方法**。subtests单列，不当作独立方法重复加总；18文件 `py_compile`、17份生产/测试源码最终AST通过，最后失败序列化小补丁涉及文件也单独重做语法检查。App前最终聚合 `R/cpu_admission_summary_02.json` 绑定当时受测源码及各证据；初版总表保留。聚合脚本只读汇总，不执行模型。这些CPU检查的真实App/CUDA/正式seed采样/CPU完整optimizer事务均0。App后监督局部修复的增量检查另见9.5，不将其倒算为App前准入。原日志保留：

| 组 | 证据种类 | 主要证据 |
|---|---|---|
| Host/profile/Camera：9方法/17subtests | 真 CPU authority/reward/Camera FSM；fake physics/render events；新增真实Host+fresh canonicalCPU K8/seal/data gate对接 | `R/host_path_contract_cpu_summary.json`、`host_backend_k8_incremental_01.json/txt` |
| Path contracts：6方法/9subtests | 合成 advance 验证穷举/计数/失败传播 | 同上及 `R/path_contracts_cpu_01.txt` |
| Backend：13方法/14subtests | fresh真实CPU HAPPO/VCritic/VN、canonical K8 collector/seal/data gates；fake physics；非有限失败证据序列化 | `R/backend_cpu_05.txt`，04等先前记录保留 |
| Adapter：10方法/13subtests | canonical/mock permit；原 CPU returns/immutable plan/S0–S4后主动Stop；9行为+1AST | `R/adapter_final_cpu_01.json/txt`，先前诊断记录仍保留 |
| Entry/supervisor：23方法/81subtests | 纯Python入口/预算/失败/离线结果判据；合成JSON；未导入torch/Isaac/Omni | `R/cpu_entry_supervisor_01/summary.json`、`tests.log` |
| L2默认回归 | 原10方法，默认K2/840、零更新护栏仍成立 | `R/l2_backend_regression.txt` |

Backend 的命令示例（其余完整命令在对应 summary/command 文件）：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -I -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_learning_l3_host.py -v
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -I -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_learning_l3_paths.py -v
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_learning_l3_backend.py -v
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_learning_l2_backend.py -v
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -I -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_learning_l3_host.py -k actual_host_fresh_cpu -v
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261010_cr12_learning_l3/repro/run_cpu_entry_supervisor.py' --output-name 'cpu_entry_supervisor_01'
```

原Host8方法126.057秒、路径契约6方法1.649秒；增量实际Host+CPU模型对接1方法169.185秒；backend最终13方法4.625秒、L2回归10方法2.914秒；adapter最终完整10方法28.582秒；entry/supervisor计时0.727秒。并行资源负载会影响这些CPU耗时，不把它们解释为真实App吞吐。增量Host对接已断言K8/32C/reset1/rebuild8/exactT/physics12T及数量门；未持久化该fake batch的精确T_eff，不补造数值。

Adapter最终10方法实际以同一conda前缀及`python -X utf8 -I -B -c`内联计数runner执行：CPU单线程、`loadTestsFromModule(test_cr12_learning_l3_adapter)`完整加载、自定义TextTestResult记录method/subtest、8份源码前后hash相等后exit0，exclusive写出上述日志/JSON。内联runner没有单独保存为py；以下是**方法级等价复现命令**，不包含原subtest计数及source guard，不能当作原完整命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -I -B -c "import sys,torch,unittest; torch.set_num_threads(1); sys.path.insert(0,'source/isaaclab_tasks/test'); import test_cr12_learning_l3_adapter as cases; r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(cases)); sys.exit(not r.wasSuccessful())"
```

最后补强仅处理失败日志：NaN/Inf在FAIL分支表示为明确`nonfinite`标签，防止严格JSON再次异常遮住部分更新；正常成功路径仍拒绝非有限值。补丁删除新增serializer及唯一异常分支调用后，逐字节SHA恢复为此前受测backend，证明未改变采集/数学/成功路径；13方法回归通过。此前实际Host/adapter检查的原hash和新hash均保留，无需重跑整项fake物理检查。

实现期问题均发生在 App 前：backend 两个负例最初修改了 public getter 返回的 clone，未注入 storage，改为明确 private fault injection 后通过；adapter 初始 AST 规则误匹配状态工厂，缩窄测试后通过；外围一次通配 discover误覆盖别组，在三项完成后中断，未计入最终通过数；真实 Host 没有顶层 run_instance_id，跨接口审查将 update_id 改为 reward ledger 的真实身份并新增回归。原失败/中断记录保留，不能算作 App 启动或优化失败。

## 8. K8 名义路径资格

**NOMINAL_LEARNING_L3_PATH_PREFLIGHT_PASS**，原进程自然exit0，4 workers，总耗时3,235.119857秒（53.92分钟，CPU资格耗时，不计作App墙钟）。枚举每 robot 的两种首任务顺序及跨8回合实际末态继承的完整二叉前缀树；共1,020个 local episode-prefix、2,040个原数学 task segment，512个local K8末叶。深度1至8节点数4/8/16/32/64/128/256/512；完整唯一树、父子exact状态/代数连续和摘要核对通过。双机全65,536种末叶组合由原全trust-box cross envelope覆盖，没有逐一启动65,536次双机仿真。无策略 sampling/seed搜索/近似状态合并。

原AABB检查3,672,000次、连续区间1,224,000；最小arm-ground下界1.239995907507m、自碰撞禁止对间隔下界0.0145756381855m；cross margin-expanded Y gap0.270116058526m，高于0.25m要求。最大abs(q)=.02550184913rad、raw DLS=.0027965663643rad、command step=4.66099008918e-5rad、command velocity=.00559318810701rad/s。四份现有USDC header及20个direct mesh引用检查通过；没有重做USD composition。路径JSON SHA256=`753717184b11159d7dd7afa59db7ab4cc0e6e2789c0ad2f19d2497324990ee0d`；prefix digest=`8b046613c21af1f3bc7fa06d830d64e2f9f2e2a7599f55ba105eb1908dcd4730`。

此检查使用原 NumPy FK/DLS/control/geometry；不是 PhysX、相机接收、OFF hold或实际关节偏差的运行证明。真实 App 保留全部原守卫。长期clock仍检查原逐tick Δt与每goal local clock，不放宽任何阈值。

实际命令（cwd为仓库根，stdout/stderr另tee到`R/path_preflight_cpu.txt`）：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -B scripts/environments/_cr12_learning_l3_path_preflight.py --workers 4 --output logs/scan_assignment/20261010_cr12_learning_l3/repro/path_preflight.json
```

## 9. 冻结、App 命令与实际运行

`R/freeze_l3_inputs.py`以固定解释器执行、exit0，独占创建`R/attempt_01_preflight.json`；220项仓库源码/资产/证据、75项installed HARL导入源码冻结，10个保护输入不变、唯一授权protected扩展为seal的资源边界接口。显式保留原HEAD/dirty状态及5份已有文件的本轮差异；25资产与原11项HARL输入不变。扩展HARL清单含实际package registry导入闭包，冻结其他算法源码不表示启用它们。App退出时监督确认全部冻结输入未变；随后仅修正新监督器及其测试，另存旧字节和新检查证据，不将修正后源码冒称实际App使用的版本。

`--prepare --attempt 1` exit0，创建独立attempt/private config，无App。随后`--run --attempt 1`实际Popen创建Conda PID2212，2026-10-10T16:05:37.240+08:00；目标PID15908。预算事实立即写入固定`app_budget`，已用1/2。App constructor begin3.391秒、ready18.672秒。私有配置、完整实际Popen argv见`attempt_01/command.json`及`source_private_config_summary.json`，均与输入冻结绑定。唯一App已自然退出，后续未再启动。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'scripts/environments/supervise_cr12_learning_update.py' --prepare --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'scripts/environments/supervise_cr12_learning_update.py' --run --attempt 1
```

上方为本轮实际执行的supervisor命令。只创建实际发生的attempt_01；没有自动重试、换seed、增加K或挑选样本。此次监督命令实际返回1，目标及其Conda返回0，分别记录如下。

实际内部Popen argv展开如下（仅复核记录；本轮由supervisor执行，未绕过额度单独启动）：

```text
D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u scripts/environments/run_cr12_learning_update.py
--usd-path E:\Project\IsaacLab_HARL\source\isaaclab_tasks\isaaclab_tasks\direct\scan_mobile_manipulator\assets\rokeaCR12\derived\fixed_lift0_v1\usd\cr12_fixed_lift0.usd
--output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261010_cr12_learning_l3\attempt_01
--device cuda:0 --external-forces-every-iteration on --enable_cameras --info
--integration-case cr12_partitioned_m2n4_learning_l3_v1 --policy-seed 20261009
--policy-preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261010_cr12_learning_l3\attempt_01\preflight.json
--gui-startup-diagnostics
"--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261010_cr12_learning_l3/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false"
```

子进程环境覆盖：`PYTHONUTF8=1, HEADLESS=0, ENABLE_CAMERAS=1, LIVESTREAM=0, XR=0`；cwd为仓库根。D3D12以实际post-App setting/native窗口证据校验，CLI没有切换headless/Vulkan。

### 9.1 真实 K8 与 reward

下表 episode 为 generation0至7；task/NO_CLAIM/forced 统计两机器人时间行。每回合恰好4个 owner-qualified C、r0/r1各2，R/U/new_failed_pairs均0；终止均为合法完整任务完成，不是timeout。每回合一次143维terminal history复制与ACK，未丢弃任何回合。

| episode | transitions | 业务ticks | C | NO_CLAIM / task / forced | 按公式的team reward |
|---|---:|---:|---:|---|---:|
| 0 | 112 | 1344 | 4 | 0 / 4 / 220 | 3.9552 |
| 1 | 112 | 1344 | 4 | 0 / 4 / 220 | 3.9552 |
| 2 | 117 | 1404 | 4 | 5 / 4 / 225 | 3.9532 |
| 3 | 114 | 1368 | 4 | 3 / 4 / 221 | 3.9544 |
| 4 | 113 | 1356 | 4 | 2 / 4 / 220 | 3.9548 |
| 5 | 112 | 1344 | 4 | 0 / 4 / 220 | 3.9552 |
| 6 | 115 | 1380 | 4 | 3 / 4 / 223 | 3.9540 |
| 7 | 112 | 1344 | 4 | 0 / 4 / 220 | 3.9552 |
| 合计 | **907** | **10884** | **32** | **13 / 32 / 1769** | **31.6372** |

每槽实际Δphysics=12、Δt=.1秒，两机器人float32 reward逐值相等，且精确等于该dtype下的`ΔC-.004Δt`。存储float32值逐槽求和为31.63720045602531；公式实数和为31.6372，差异来自float32表示，不是漏记C或时间。907槽的current→next同对象身份链、consume1..907、单一domain、32个唯一(ep,task,owner)及owner=task//2均由完整trace独立复核。额外等待造成实际T907，不以历史896估计裁剪。U统计真实`ROBOT_BECAME_UNAVAILABLE`事件，与R和new_failed_pairs分开。

### 9.2 物理连续性、Camera 与资源边界

业务10884ticks、render5442，初始化warm2另计，setup0、partial0；native累计10886。reset1、safe logical rebuild8（Host列表另有初始reset项，不将其算成第9次rebuild）。八次rebuild前后clock、q/dq/q_cmd/scanner完全相等，状态差最大0；同一simulation/domain、每robot同一session/controller/integrator/Camera跨K8保留，模型只fresh初始化一次、RNG连续。

每robot的clock/joint/contact/geometry/frame/render_clock守卫均覆盖10884业务ticks，提交10884、sanity21768、render5442；forbidden contact最大0N，root位移/转角0。最小arm z为r0=1.239998763600324m、r1=1.2399987636131602m。跨机检查32653次（actual10884+command21768+initial1），逻辑pair计3265300，coarse32653/fine0，最小whole-robot AABB axis gap1.1359997480628685m。原阈值保持，未为吞吐关闭渲染、Camera或守卫。

32份真实PNG/metadata存在；复合请求身份唯一，ON baseline、capture、receipt的九项身份一致，owner归属正确。32条均 acquired→independent OFF确认→SUCCEEDED_OFF→authority receipt→retired，immutable custody完整。32份metadata的fresh均true；每robot source_frame严格递增且大于自身ON baseline，source rational time严格晚于ON；ON frame baseline为0及该Camera前15份接收frame，没有复用旧frame。每robot Camera/product/observer/init各一次，begin/OFF/resume/pause/retire各16，退出时effective release各1且无错误；每robot 17次身份快照相同。每份最终OFF记录35次quiet opportunity、inflight event0、updates disabled。此OFF证明独立事件drain与实际软件gate，不扩大为GPU硬件队列穷尽证明。

seal前后及update后资源见证均为同一domain/publication/window907，episode8/OPEN；active requests/live bindings/pending receipts/pending terminal均0，Camera OFF且healthy、无poison。更新前后Host physics/reset/rebuild/source collector counter逐项相等；证书边界中的source consume907/import0不变。target import907为seal的独立导入计数，不由Host counter冒充，也不声称target storage在rollover后内容不变。优化墙钟不计入业务physics。

### 9.3 Exact seal、actor数据与真实许可

source原collector consumption907，target由原insert导入907，target collector consumption0，三者不互相冒充。actor/critic共907 transition slots及908 state slots；没有padding或只保留DVM行。source `SEALED_TRANSFERRED`，target更新前 `SEALED_READY`，numeric equivalence通过；8组source/target terminal keys完全相同。十项原只读preflight通过，采集期间权重/VN/Adam均冻结、formal returns和全部forbidden mutation计数为0。

| actor | active∩DVM | task proposals | ≥2真实task候选行 | NO_CLAIM | forced | raw support |
|---|---:|---:|---:|---:|---:|---|
| r0 | 21 | 16 | 10 | 5 | 886 | t0:8, t1:8, NO_CLAIM:5 |
| r1 | 24 | 16 | 9 | 8 | 883 | t2:8, t3:8, NO_CLAIM:8 |

两actor均满足16/8/4门槛，forced时间行仍保留给critic，未进入actor loss。原raw proposal、available mask、behavior logprob及effective assignment可按slot在`learning_update_trace.jsonl`和`admission.policy_rows`对照，不用effective动作重算概率。r0有效behavior logprob范围[-1.11910069,-.677486718]，所选动作概率[.326573372,.507891893]；r1分别[-1.10689855,-.684876800]及[.330582649,.504152358]。

`l3_data_admitted`事件时permit仍0/未消费；后续真实permit申请1、消费1，绑定同进程certificate/target。最终result.admission的permit字段已更新为1，不能将其当作准入前快照。唯一原real/full transaction完成后target为`UPDATE_CONSUMED`，source仍`SEALED_TRANSFERRED`。

### 9.4 正式 returns、plan 和一次数值更新

唯一正式returns计算1次，907行均有限：min=.9940102100、max=3.8688542843、mean=2.8250743039、总体variance=.8515557115。采集冻结critic的normalized值范围[-1.500502706,-.3869169652]、mean=-.9447283987；用更新前fresh VN得到的baseline范围[-.1500502676,-.03869169578]、mean=-.09447284155。这里不是更新后critic质量评价。

| actor有效行advantages | r0 | r1 |
|---|---|---|
| raw mean / 总体variance | 2.8438009818 / .7649463597 | 2.7024724682 / .7125719017 |
| raw min / max | 1.9189835787 / 3.7515978813 | 1.9337296486 / 3.7344186306 |
| 原归一化mean / 样本std | 2.8438010216 / .8962106705 | 2.7024726868 / .8622954488 |
| normalized mean / 总体variance | -3.40598e-8 / .9523597851 | -2.54562e-7 / .9583108744 |
| normalized min / max | -1.0319081545 / 1.0129166842 | -.8914973736 / 1.1967289448 |

全部raw/normalized值有限。统计表的高精度聚合mean与原float32归一化mean分别标出；原规则为`stock_unbiased_std_plus_1e-5`，未另设归一化数学。immutable plan和实际actor顺序均[0,1]；每actor epoch1/minibatch1，精确覆盖907 slots、loss有效行分别21/24；critic epoch1/minibatch1覆盖0..906各一次。expected次数由该plan派生，实际如下。

| 实际数值 | actor0 | actor1 | critic |
|---|---:|---:|---:|
| backward / Adam step | 1 / 1 | 1 / 1 | 1 / 1 |
| loss（actor含entropy项） | -.00886134524 | -.02664038911 | 1.18544030190 |
| loss_current entropy | .88613802195 | .84517210722 | 不适用 |
| 原聚合gradient norm（clip前） | 1.94178509143 | 1.81812543588 | 22.89633781522 |
| 参数Δ L2 | .09355327927 | .09347476986 | .12399529936 |
| 参数非零变化元素数 | 61373 | 63341 | 63547 |
| Adam state数 / 最终每参数step | 0→12 / 1 | 0→12 / 1 | 0→12 / 1 |
| Adam exp_avg全网L2 | .19417851139 | .18181254106 | .99999985835 |
| Adam exp_avg_sq全网L2 | .00032303861344 | .00030558309368 | .00734558523454 |

三组LR均.0005→.0005；各组件参数增量、梯度和moments的聚合范数非零，数值均finite，不声称每元素非零。所有foreign组件冻结、梯度清理检查为true。critic仍按原maxnorm10裁剪，不因clip前norm大于10判失败。Adam全网moment L2由12份原JSON分量范数平方和开根，仅离线汇总，不改变optimizer。

behavior原始存储为采集时logprob；factor_pre/loss_current/factor_post的logprob分别来自原事务实际forward观测，无额外策略采样。以下概率ratio均为exp(logprob之差)：factor_pre/behavior与loss_current/behavior的有效行ratio，r0范围[.999999880791,1]，r1精确为1，前者仅在浮点容差内吻合，不能声称逐位相等。自身step后的factor_post/behavior范围r0=[.8870953321,1.1217862368]，r1=[.8657127023,1.1059172153]；原factor递推使用`exp(logprob_post−logprob_pre)`。最终完整factor范围[.7806800604,1.1971611977]。DVM外ratio严格1并保留此前累计factor，原递推exact检查通过，不能要求actor1 DVM外累计factor全部重新变1。

ValueNorm实际update1次：before running_mean/running_mean_sq/debias均0；after分别2.825074079737533e-5、8.832600724417716e-5、9.999999747378752e-6，与独立shadow expected逐值精确相等。原receipt的finite/state_mutated/normalize_same_object/normalize_same_digest均true；normalize调用2次不等于update2次。原critic分批描述`remainder_safe=False`含义见下节。

原R5 S0→S10、post-update audit全部完成。critic.after_update1、terminal ledger reset1、actor.rollover2；旧8个terminal keys→0；S10 pending permits/unconsumed terminal/incomplete receipts均0，gradclean、模型恢复rollout、route无poison。一次性target的`next_rollout_ready=False`与S10的`next_rollout_guards_established=True`分别表示owner已关闭与后置守卫建立，不能解释为获准第二轮采样。

progression实际completed index0→1；permit acquire、reviewed transaction、`record_completed_update`、`mark_update_complete`四组真实calls/returns均1/1。checkpoint、finish_rollout、stock returns计数均0；结构上的checkpoint eligibility不是保存发生或后续保存授权。

原immutable plan digest为`8f80266d477c35df73ed5c887f3c48f24f24cfa0b36a2c770dee191d8bdb6320`，authority digest为`d325eba807d25d9b4c2df433f1f63369f40d50da74faea0d7fc63ced7bf64171`；update_id=`attempt_01-cr12-l3-update-0001`。plan完整内容及每batch索引保存于原result/trace；固定order配置为false，实际唯一seed产生[0,1]，不能把实际顺序误写成强制固定order配置。原clip=.2、entropy=.01、maxgrad10、value loss coef1及Huber/clipped value/active masks均按冻结构造执行。

严格解析final result及1835行trace（拒重复键、NaN/Inf/溢出）通过；preplan、returns/advantage统计、postnumeric与最终summary逐项一致。permit acquire/consume各1、preplan1、before Adam3、before VN1、postnumeric1、update complete1；reviewed_factor3/reviewed_critic5为观察阶段事件数，不是优化器次数。

### 9.5 原监督 FAIL、局部修复与离线复核

原监督31组中30组true，唯一false为`critic_and_valuenorm`。新增监督器将critic receipt的`remainder_safe`加入必须True列表，但原`assignment_event_training_critic_mutation.py`用“任一epoch的partition长度不全相等”计算该字段。本轮只有完整907行的一个minibatch，长度集合仅{907}，所以False为正确描述，并非丢样本或VN失效。两份独立源码/结果审查定位同一原因；其余critic/VN计数、finite、状态变化、recurrence、原audit均通过。

本轮成功更新已经发生，故不启动第二App、不重用该batch、不重跑optimizer。仅修正新监督器的字段解释，并检查每epoch精确索引覆盖、分区数与plan一致；保存冻结旧源码、补CPU正负例，使用已结束进程的JSON/trace进行新离线判据复核。原`attempt_01/result.json`、`supervisor_result.json`、preflight、trace、console/Kit均不改写。修复后的监督代码未进行新的真实App验证。

修复仅修改新`E/supervise_cr12_learning_update.py`和`Q/test_cr12_learning_l3_supervisor.py`；冻结旧字节及hash存入`R/supervisor_semantics_fix_01/`。新`critic_partition_checks`核原remainder描述、epoch/minibatch数、每epoch 0..T-1完整无重覆盖、step receipt索引/epoch/minibatch以及per-epoch/backward/step/VN计数，未删原数值守卫。新增实际已保存907/1案例及错误flag/漏重行/bool索引/额外分区/错位receipt/错误计数负例。

App后entry/supervisor CPU **26方法/89subtests PASS，0.615秒**；纯Python，不导入torch/Isaac/Omni、不执行模型或App。此组替代原23方法/81subtests后，本轮独立L3方法为64、subtests142，另有10个L2回归；不把两次运行重复相加。`R/cpu_entry_supervisor_02/summary.json`保留新测试hash与命令。独立离线`R/supervisor_offline_recheck.json`为`OFFLINE_PREDICATE_RECHECK_PASS_ORIGINAL_SUPERVISOR_EXIT_1_RETAINED`，**31/31 true**、六份原attempt关键证据hash相等，明确original_supervisor_exit_code=1、overall delivery PARTIAL。

实际补测/离线命令（均exit0，只代表这些CPU/离线脚本）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261010_cr12_learning_l3/repro/run_cpu_entry_supervisor.py' --output-name 'cpu_entry_supervisor_02'
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261010_cr12_learning_l3/repro/recheck_supervisor_offline.py'
```

### 9.6 实际退出、耗时与证据位置

唯一App constructor耗时约15.281秒（进程起点18.672秒ready），原上限180秒。`learning_update_completed`在1896.469秒，work completed1898.453秒，app close begin1903.172秒，所属树总墙钟1905.734秒（31.76分钟）低于4200秒。目标exit0、内部Conda exit0；所有owned进程退出，无残留、timeout、termination request、native fault或supervisor exception。**原supervisor命令exit1**仅来自上节完成判据false，其外层conda如实返回1。业务完成不等于完整监督PASS。

原生Kit确认D3D12；原日志实际位于`C:/isaacenvs/isaac45_harl/lib/site-packages/omni/logs/Kit/Isaac-Sim/4.5/kit_20261010_160540.log`，本次监督已复制为`attempt_01/kit_20261010_160540.log`。历史120×0窗口故障唯一根因仍UNKNOWN，不扩大本次窗口配置证据。GUI/Camera已经通过现有运行守卫，本轮不要求额外人工录像验收。

| 证据 | 复核内容 |
|---|---|
| `attempt_01/result.json` | 原始业务结果、A/B/C完整嵌套证据；内部classification PASS不覆盖监督FAIL |
| `attempt_01/learning_update_trace.jsonl` | 907槽proposal/commit、8terminal、permit、preplan、原actor/critic/VN/数值审计与完成时序 |
| `attempt_01/supervisor_result.json` | 原30/31、自然目标/Conda退出、资源和冻结输入、原FAIL |
| `attempt_01/command.json`、`preflight.json`、私有config摘要 | 实际argv/environment、220+75输入、源码/worktree身份与固定预算 |
| `attempt_01/console.log`、同次Kit副本、请求PNG/metadata | 实际runtime、图像custody和诊断，不作policy优劣评价 |
| `app_budget/attempt_01_process_created.json` | 新App1/2实际消耗；不存在attempt_02 |
| `R/cpu_admission_summary_02.json`、`path_preflight.json` | App前最终CPU和完整名义路径资格；不被后置修复覆盖 |
| `R/supervisor_semantics_fix_01/`、`supervisor_offline_recheck.json` | App后监督局部修复的旧源码/定向测试与独立离线结果，原exit1保持 |
| `R/final_artifact_audit.json` | 最终工作区范围、冻结输入差异及原始关键证据SHA复核 |

最终静态审计脚本`R/final_artifact_audit.py`以固定Python `-X utf8 -B`执行、exit0：App退出时220+75冻结输入全部不变；最终仅上述监督/测试两项因退出后纠正产生差异，旧副本精确匹配原冻结hash，其余218个直接输入及75个HARL输入未变。开始时171份baseline仅5个授权实现文件与TASK_PROGRESS/REPORT_INDEX两个交接文件变化；HEAD、branch、空index保持，所有其他baseline及历史证据保持。`git diff --check`通过（既有LF/CRLF提示不构成diff错误）。静态审计PASS不是原运行监督PASS。

## 10. 后置内容与收口边界

策略质量始终 NOT EVALUATED；本批真实采集数据及完成/耗时reward参与了一次非零工程更新，不能据此解释为学到了更优任务顺序。没有多seed、baseline、统计优势、长期训练、第二update、checkpoint、fresh-process恢复、公共train/play、一般故障恢复、新共享竞争布局或实体机器人集成结论。

本次并非部分optimizer mutation失败：原完整事务和progression均已成功；整体PARTIAL来自监督exit0条件未满足。原运行监督FAIL保留，局部判据纠正不能追溯改写进程退出码。已停止runtime，不消耗剩余App额度来重做成功优化。下一步最小事项是审阅本报告、原FAIL与离线纠正证据；如需形式上的新监督exit0运行，须单独决定新数据/更新授权，不能在本任务自动重复。

未保存模型checkpoint；App退出后canonical对象身份和本次内存权重不再可用。JSON/PNG仅作审计，不能重建本batch继续更新。最终结果仅为本轮实施与运行证据，**待GPT/用户审阅，不自行标注 GPT REVIEW PASS。**
