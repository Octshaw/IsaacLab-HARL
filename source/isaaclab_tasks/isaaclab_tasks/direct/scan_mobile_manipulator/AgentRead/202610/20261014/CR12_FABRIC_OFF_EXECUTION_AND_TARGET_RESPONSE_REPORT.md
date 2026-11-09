# CR12 Fabric-off Execution：非插桩初始化、角色关闭与目标响应

日期：2026-10-14（Asia/Shanghai）。状态：**实施及有界验证完成；目标协议 INCONCLUSIVE；在观察合同边界停止，待 GPT／用户审阅**。

## 1. 本轮结论

1. **非插桩初始化成立。** fresh attempt_02 取得 `FABRIC_OFF_UNINSTRUMENTED_INITIALIZATION_PASS`：完整 Poisson、Fabric=false、原 NumPy view、合法原生 B0／参数、target0，以及 STOPPED／source shutdown／核心退出均成立。attempt_01 的记录与关闭失败保持，未用离线重分类代替 fresh 确认。
2. **核心正常退出，辅助进程已有可执行的有界收口。** 02 的 41 个所属身份全部自然 exit0。03 的核心与 UNKNOWN 身份全部自然 exit0；辅助进程受控回收，13 个实际 exit124，最终无所属残留。03 必须同时保留 `forced_termination_any=true`、`all_processes_natural_exit=false`，不能写成全树自然退出。
3. **已实际检验目标响应，但未完成三目标／两 hold。** 03 的 T1／T2 均由原方法生成、真实 setter 正常返回 None；c2 的合法 pre-write actual 精确响应 T1。c3 在 native 读取之前触发原 legacy“重入或线程改变”门，T2 下一边界响应未知，T3／两个 hold 未执行。最终为 **`FABRIC_OFF_NUMPY_TARGET_POSE_PROTOCOL_INCONCLUSIVE / OBSERVATION_CONTRACT_NOT_ESTABLISHED`**，不是已证明的物理目标失败。
4. **真正阻断是冻结的 legacy 观察合同。** 原已审计划明确要求原 callback 同线程／无重入；当前核心检查的也是 legacy 自身线程。继续需讨论该合同，而不是进一步处理 helper。原始拒绝包没有区分两个布尔条件，不能断言真实重入，也不能断言只有线程迁移。本轮不删除此门、不选择另一个相位、不原样重跑以筛选有利调度。

新增独立额度使用 **3/4 Apps，累计所属树 70.750s/3600s**；剩余 1 次未使用，不创建 attempt_04。所有执行串行且仅由主执行者通过 owned-process 监督器启动。旧 Fabric 干预的 **2/4、151.923s、旧 G 失败／CLOSEOUT_PARTIAL** 保留。前轮有限初始化证据依据本轮用户说明获报告级接受，旧报告当时的待审标签不回写。

`ORIGINAL_R1_NOT_ESTABLISHED`；`D1_NOT_RUN`；`CR12_MOTION_NOT_RUN`；`SCANNING_AND_LEARNING_NOT_RUN`。本轮所有新结果 `original_r1_qualification=false`、`original_d1_qualification=false`。Phase B CLOSED、固定执行与共同 authority、L1/L2、L3 已接受核心事务及原 PARTIAL、空间包络／有限静止保持、全部历史移动失败均保持。

## 2. 实际工作区、配置与资格绑定

工作目录 `E:\Project\IsaacLab_HARL`；实际解释器 `C:\isaacenvs\isaac45_harl\python.exe`，经 `D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl` 调用，`-X utf8 -B`。当前 HEAD 实查为 `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，开始／结束 index 均空；既有 dirty／untracked 保留，无 Git 写操作。

本文缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`L=logs/scan_assignment/20261013_cr12_fabric_off_execution/`，`R=L/repro/`。任务基线开始于 10 月 13 日晚，真实 Apps 发生于 10 月 14 日凌晨；沿用同一 L／repair journal／账本，报告按实际交付日放在 `AgentRead/202610/20261014/`，没有跨日另开预算。

唯一新 profile 为 `cr12_fabric_off_reference_exec_v1`，关闭策略为 `cr12_role_aware_closeout_v1`。新 INIT／TARGET 有独立 case 和精确 Fabric=false 合同；原 R1 仍要求 Fabric=true，旧 G／旧零目标诊断闩不变。

| 条件 | 本轮实际条件／覆盖 |
|---|---|
| 场景 | 原 Poisson 完整两 Cube、beam、本地网格、attachments、过滤、材料、ground/light；厘米制、Z-up；无删减 |
| 物理 | GPU dynamics=true、broadphase=GPU、solver=TGS、60Hz、Asynchronous；原 settings 和源加载链 |
| native view | 原独立 NumPy SimulationView，`FrontendNumpy`、ordinal−1、count1，`/World/MovingBody`；不建 shadow view |
| Fabric | 原构造／on_startup 后、Stage 与首次 PLAY 前单次 true→false；after-stage、pre-play、初态实际 false，10 个关键依赖保持；03 未到 c6，因此没有完整目标终点设置资格 |
| 非插桩 | 项目 capture adapter 实际未加载、resource 未创建、CUPTI 注册 false；`CUDA_LOG_FILE`／`CUDA_LAUNCH_BLOCKING` 实际 UNSET；无本项目 driver logger、profiler、GPU 健康算子或新增 CUDA context |
| 工具覆盖 | `project_native_capture=NOT_APPLICABLE`；普通 console／PhysX error／native raw 保留。外部第三方注入 `UNKNOWN_NOT_AUDITED`，无日志不当完整 CUDA 无错证明 |
| 关闭 | 显式恢复原默认 fast_shutdown=True，实际 `/app/fastShutdown=true`；未再次运行前轮 False 变体 |
| 启动 | 原延迟 Viewport、浮动窗口／D3D12、任务私有配置、250ms 停止态 readiness；不改真实 user.config |

03 使用 fresh App／Stage，重新实际读 B0。02→03 的 40 项直接输入哈希完全相同，installed／资产、profile、startup、观察规则、关闭策略一致；只改变授权的 case／计数上限。03 的 `init_reference` 精确绑定 02：

| 02 文件 | SHA256 |
|---|---|
| result.json | `39b3c9c0e0ea0c223a4778897d08a9d43d2f0b4e03a5ca89b9070a60848f640d` |
| supervisor_result.json | `f5a64b7871148ab7a1fcef9f91eec4cd5ed966c1fb32afddf768c9b0fe67220e` |
| probe_trace.jsonl | `f9779048e86ac368994e8432c8a3279a1547e077cfa5616b7197b52a91bdfd22` |

旧插桩 01／02 和历史 Fabric-on 文件仅作源场景／保护依据，不提供新 INIT 资格。

## 3. 最小实施及定向 CPU 检查

| 文件／接口 | 本轮变化 |
|---|---|
| `E/_cr12_fabric_off_execution_contract.py`（新） | 唯一 profile、INIT／TARGET、8／13 physics 上限、非插桩条件、旧资格 false |
| `E/_cr12_fabric_initialization.py`、`_cr12_fabric_intervention.py` | 显式 opt-in 新 case；精确 false 干预、原参数／raw／view 读取及 endpoint guard；旧默认保持 |
| `E/_cr12_fabric_off_target_runtime.py`（新） | 组合初始化身份检查与原 ReferenceRuntime 六 callback／原 setter；首错闩、raw-first、c6 封存；不复制 physics 循环或目标公式 |
| `E/run_cr12_carrier_poisson_reference.py` | 新入口 gate、实际未插桩见证、fast_shutdown 真值、fresh INIT 三哈希绑定；最早 stop 请求真实 monotonic 时间 |
| `E/_cr12_owned_process.py` | opt-in 已持有 Job 句柄的 image／hash／parent／bounded command-line 元数据，不按全局进程名发现或终止 |
| `E/_cr12_role_aware_closeout.py`（新） | 冻结角色策略、首次发现／修订依据、核心自然0、helper grace、独立角色收口复核 |
| `E/supervise_cr12_carrier_poisson_reference.py` | 独立4 App账本、环境移除、两阶段准入、角色回收；01后修持有身份检查、停止写入后读结果、完整紧急动作记录及严格补充审计准入 |

原 `E/_cr12_carrier_reference_runtime.py` **未改**，本轮各快照及当前 SHA256 均为 `b0437b91845b8254fb73aaf975a2745715170c6a9666ff37ba9833778a115721`。原目标函数／输入生成、观察相位与误差门没有为本次结果修改。正式模块不依赖 AgentRead 或日期 repro 脚本；R 中准备器只负责本任务的冻结／证据组织。

| 保存的 CPU 结果 | 方法／subtests | 范围 |
|---|---:|---|
| `cpu_fabric_off_runtime_02` | 11／41 PASS | 新适配器、原三目标五 interval 两 hold fake、初态／参数／phase／跨步／首错闩、raw-first、旧角色默认、owned metadata |
| `cpu_fabric_off_execution_entry_04` | 12／125 PASS | 实际入口 gate、未插桩模块／resource 见证、fast_shutdown、INIT 绑定、最早 stop 时间及两个直接受影响旧默认 |
| `cpu_fabric_off_supervisor_01` | 16／62 PASS | 初版角色／关闭合同及新 INIT／TARGET 监督；这是01当时版本的检查，不冒充修复后全量检查 |
| `cpu_fabric_off_supervisor_02` | 11／43 PASS | 01工程修复、held identity／退出列表、活核心不读 result、紧急API失败记录、补充审计反例、两个受影响准入回归；20项源码绑定 |

复用测试在 Q 下新增 `test_cr12_fabric_off_runtime.py`、`test_cr12_fabric_off_execution_entry.py`、`test_cr12_fabric_off_execution_supervisor.py`、`test_cr12_role_aware_closeout.py`、`test_cr12_fabric_off_closeout_races.py`、`test_cr12_fabric_off_recovery_admission.py`。方法和 subtests 不相加伪装独立物理覆盖；CPU fake 仅验证软件关系。所有正式 CPU 记录 App/CUDA=0、禁止导入／诊断 native load 为空；源 AST／相应 py_compile 通过。另一次普通 CPU Python 子进程验证 owned metadata 的当前 OS 查询，自然0，无 Kit／CUDA／App；普通临时文件实验复现 read／replace 冲突。

保留开发失败：runtime CPU01 的旧角色 fixture 错写 `ON_MATCH`，改为既有 `DIAG_FABRIC_ON_MATCH` 常量后 CPU02 通过；没有为该 fixture 改物理代码。入口01→04依次补比较标签、真实 stop 时间、实际模块见证，每份输出保留。早期 unittest discovery 意外发现9个旧 Fabric 方法（全通过），改为显式类列表；没有反复运行历史全套验收。

## 4. 三次真实尝试、计数与工程恢复

| attempt／case | 本地开始 | constructor／所属树／close 秒 | init／measurement／drain；总 started/completed/pending | target 尝试／返回；已验证响应／hold | 结论 |
|---|---|---|---|---|---|
| 01 INIT | 00:18:29 | 8.843／19.687／1.546 | 1／0／0；1/1/0 | 0/0；0/0 | 原生初态成立；记录／监督关闭失败，资格 false |
| 02 INIT | 00:34:59 | 7.812／21.641／4.531 | 1／0／1；2/2/0 | 0/0；0/0 | 新非插桩 INIT PASS |
| 03 TARGET | 00:36:26 | 7.828／29.422／12.140 | 1／2／1；4/4/0 | 2/2；1/0 | c3 观察组合门拒绝；完整协议 INCONCLUSIVE |

停止态 outer updates 分别14/14/15，墙钟7.547/7.563/7.563s；PLAY outer updates1/2/4，墙钟0.140/0.140/0.172s；关闭 outer updates0/1/1。各次 PLAY代际1、Lab reset0、新增显式 simulate/fetch/render0。outer update 不当 physics。全部未超过 constructor180／tree900／close60s、Stage120updates/120s、PLAY60updates/30s，以及各 case 的互斥计数门。

03 的 measurement completed=2 是封口前两个新的公开物理完成事件；实际取得合法 interval evidence 只有1，不能称已验证两个响应。运行时 `protocol_callbacks=2`、`protocol_callback_attempts=2`，legacy 总入口4＝c1、c2、c3拒绝入口、封口后 late入口；第三个入口在正式 callback 计数／native读取之前拒绝。第四个物理事件只计 drain，没有删掉或当 hold。STOPPED 回零只记 source cleanup，不充作 T3／T4 或末态实际响应。

### 4.1 attempt_01：两个有直接依据的关闭工程问题

原 raw 已取得 B0 和参数、target0，但 `secondary_failures` 记录 `stop` 阶段 `result.json.tmp → result.json` 的 WinError5。保存异常跳过原 STOPPED 等待，closing updates0；STOPPED cleanup 后来在 app.close 内出现，entry 的 runtime stopped 投影仍false，`source_on_shutdown_returned` 缺失。这些证据不足不因目标 Python exit0而消失。

新监督器原 guard 又把“held handle 已退出、同 PID 仍在 Job 列表”直接解释成 PID 复用，正常路径／cleanup／job-close三处重复异常。最终记录 `CloseHandle(KILL_ON_JOB_CLOSE)` 返回true但 targets=UNKNOWN、record_complete=false；`forced_termination_any=null`、`all_owned_processes_exited=null`、core／stop资格FAIL，监督外部exit1。40个已持有身份的实际exit均0，不足以抹掉未知群体关闭记录。

修复仅在新 opt-in 监督分支：保持原 handle，核 `GetProcessId + creation time`；退出仍列在 Job 中只记录事实，身份真不符仍拒绝；紧急 group action 不再递归调用失败的 role observe，已知／未知对象及 API 请求返回分别保存。微软说明 PID 在全部进程句柄关闭前不会被复用，这支持纠正原推断。[PROCESS_INFORMATION](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/ns-processthreadsapi-process_information)

同时，helper 准备逻辑改为所有 CORE／UNKNOWN 确认自然exit0后，才读取已停止写入的 result.json。CPU实际复现普通 reader 未关时 os.replace 报相同 WinError5、reader关闭后成功；这是有源码和实验支持的竞争机制修复，**01具体占用句柄身份仍UNKNOWN**。[Windows 文件共享规则](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew)

主执行者随后只读查询40个原 PID／creation 身份，40个均 OpenProcess error87、已不存在；结合原成功关闭的无 breakaway、KILL_ON_JOB_CLOSE Job，保存独立补充审计。该审计绑定原 preflight／result／outer／force／roles 哈希、40条身份、修复源码与测试文件；02 preflight另绑定相应CPU结果。它只允许 **fresh INIT 工程恢复**，不提升01资格、不直接解锁TARGET。02实际重新通过全部条件，01原始文件未改。

## 5. 原生初始化及实际目标证据

02 和03均在首次合法 legacy 内执行原 tensor_start一次，创建原独立 NumPy view一次；实际路径 `/World/MovingBody`，初态 `B0=[115,0,150,0,0,0,1]`（XYZW，world，stage cm），twist六零。getter 实际 float32原值：mass=`[[300000]]`；COM=`[[0,0,0,0,0,0,1]]`；inertia行展开=`[[500000000,0,0,0,272500000,0,0,0,272500000]]`。这些是本次 raw，未把历史数值填入 actual；质量／惯量未额外换算到SI或另作物理合理性验收，位置单位依据源 stage 的0.01m/unit。

初态、参数、getter前后 clock 均为 pre1/post1/pending0、`OUTSIDE_STEP`；h=`0.01666666753590107s`，名义60Hz。03继承02该相位，正式边界固定为下一次同 legacy 的写入前；时间门1e−12s、位置门1e−4 stage cm=1e−6m、旋转门1e−6rad（q和−q同旋转）。不由失败值拟合h／单位／容差。

实际提交仍调用原方法：`_time += dt; x=115+125*(sin(2*pi*0.2*_time-pi/2)+1)`，y0/z150/单位旋转。setter前独立复制目标及index，保存requested原方法结果与submitted buffer。两份实际目标均float32、shape(1,7)、strides(28,4)、CPU连续；index原存储int32、shape(1)、值[0]，原 frontend 逻辑／native descriptor为uint32，未换来源或格式。

| 目标 | 实际 submitted X（cm） | setter正常返回 | immediate actual X（cm） | 下一合法 callback pre-write actual X（cm） | 判定 |
|---|---:|---|---:|---:|---|
| T1 | 115.02741241455078 | None | 115.0 | 115.02741241455078（c2） | 位移响应成立；位置／旋转误差0 |
| T2 | 115.10964965820312 | None | 115.02741241455078 | UNKNOWN：c3读取前拒绝 | 仅调用与非即时跳变已观察，不能判未响应 |
| T3 | 未生成／未提交 | NOT_RUN | NOT_RUN | NOT_RUN | 115.24665832519531只是冻结的计划输入校验值 |
| hold1／hold2 | 不应新提交 | NOT_RUN | NOT_RUN | NOT_RUN | 未完成 |

T1/T2 原double公式值为115.02741456850377／115.10964624907803，float32量化差分别−2.1539529910796773e−6／+3.409125099551602e−6 stage cm；正式比较对象始终是实际submitted float32，不是double近似。

c1→c2 的 Δpre=Δpost=1、pending0、time=h、同Stage/PLAY/view，getter与setter各自前后时钟没有跨步。actual直接来自 `RigidBodyView.get_transforms/get_velocities` 的复制；不使用 `_currentPos`、USD Xform或target getter充当actual。“独立”指其独立于目标生成和输入缓存，不把同一观测包的多个字段当作多份独立物理证明。T1 raw native twist=`[1.6447447538375854,0,0,0,0,0]`；独立actual差分FD=`[0.016447447872667498,0,0] m/s`。raw未缩放、未被FD覆盖；native速度单位、参考点与采样相位仍UNKNOWN，不能因数值关系宣称速度传播通过。初态及T1 immediate 的零速度没有单独阻断位姿协议；未涉及dynamic agv／CR12 FD保护。

03 `probe_trace` 的关键行：26–28为T1输入／提交／None；31为immediate B0；34–38为c2入口、actual与独立interval；39–41为T2；44为T2 immediate；45/46为第三步公开pre/post；47为首错；48封存；49–51为drain／late禁目标；52为原STOPPED cleanup。

### 5.1 首错、覆盖缺口与停止决定

原[参考例计划](../20261012/CR12_CARRIER_REFERENCE_EXAMPLE_AND_DIFFERENTIAL_PROBE_PLAN.md)第172行明确规定原 callback“同一线程/无重入”。未改的 ReferenceRuntime:353–387 比较 legacy 自身的 thread_id，并与 `_legacy_busy` 作组合拒绝；公开 pre/post仅记录线程，不要求全部公共事件线程相同。原 CPU测试也明确覆盖前一 callback 已结束后换线程仍拒绝的语义。

03 c1/c2 legacy线程均11456；第三步公开pre/post线程18940。首错为 `Legacy reentry or thread changed`，where=`legacy_entry`、clock3/3/0、时间3h=0.05000000260770321s。拒绝发生在该入口 `legacy_enter`／getter之前；原包没有 `current_thread/previous_thread/reentrant/wrong_thread` 分项，也没有完整legacy exit事件，因此**不能将公开18940等同该次legacy线程，不能确证真实重入或只有线程变化**。这一缺口不靠离线补值填平。

最新实际读取仍是c2，`last_observed/last_accepted`及immediate packet均为2/2；c3没有新的actual可保存，失败clock3/3另存，不是把一次失败raw退回旧成功值。封口后target gate关闭，T3与晚到目标均0；最后公开时钟4/4/0只作drain/STOPPED，不能升级为新测量。未到c6的 `execution_endpoint_checked=false` 保留，完整相位链与完整终点资格没有建立。

本轮附件第九节免除“所有公开事件同线程”的机械要求，并未撤销已冻结的legacy门；第十节规定需改变观察合同时收口。删除此门并追加目标尝试会改变准入。本轮因此停止，不称target API未实现／T2物理失败，也不用最后一次App试调度运气。

03外层原始分类为通用 `RECOVERY_PENDING/evidence_based_engineering_recovery_only`，监督退出1；保留该raw。根基于合同审阅在统一repair journal另记 `milestone_stop_at_observation_contract_boundary`，本文最终结论为INCONCLUSIVE／STOP。通用软件分类不是继续授权。

## 6. 角色依据、真实退出与回收

角色策略在App前冻结，首次发现即记录 PID＋creation FILETIME、Job归属、实际image／hash／command／parent identity、role与依据。后续修订必须保存原因，不因活着不退出而降级。本轮没有按basename通配；未知身份不能享helper豁免，UNKNOWN若需强杀则不推进。

核心固定为目标Isaac Python、启动Conda／D:miniconda Python、cmd／PowerShell控制链及任何必要worker／writer。辅助限定为：原目标的直接子NGX updater，路径／hash／实际命令和父身份吻合；或该已核updater的conhost子身份，路径／hash／命令和父创建时间吻合。nvidia-smi和telemetry未获得helper证明，保持UNKNOWN，自然0后可关闭。

| 辅助image精确依据 | SHA256／目的 |
|---|---|
| `C:\Windows\System32\DriverStore\FileRepository\nvle.inf_amd64_e558d6817454b223\nvngx_update.exe` | `d1abc4a7e2b7896acdb4c719bbb190cdffbc5dd84899b55dda4680654e4ae441`；NVIDIA Corporation／NGX Updater，32.0.16.1060；有效Microsoft Windows Hardware Compatibility Publisher签名；实际`-api update -cmsid … -feature … -bootstrap -gpuarch 352` |
| `C:\Windows\System32\conhost.exe` | `e449bce01f275cd08f3d4e64bb73b3b43ae845a0dbdb3e6131426e66537705e5`；Microsoft Console Window Host，10.0.26100.8875，有效Microsoft Windows签名；实际`conhost.exe 0x4`，父为上述已确认helper |

发行者签名在App前只读审核，运行时同image hash绑定。运行metadata内的 `publisher=UNKNOWN` 不伪造为实时签名结果；详细依据见 frozen helper evidence。命令查询采用有界 `NtQueryInformationProcess` class60，失败为UNKNOWN；它不是新增CUDA诊断，亦不声称微软稳定公开API保证。

| 分层事实 | 01 INIT原始 | 02 INIT | 03 TARGET |
|---|---|---|---|
| experiment_evidence_status | FAIL_OR_INCONCLUSIVE | PASS | FAIL_OR_INCONCLUSIVE |
| simulation_stop_status | FAIL（shutdown记录缺口） | PASS | PASS |
| core_exit_status | FAIL；已持有核心实际0 | CORE_NATURAL_EXIT_PASS | CORE_NATURAL_EXIT_PASS |
| auxiliary_reclaim_status | 原标签AUXILIARY_NATURAL_EXIT，受未知Job-close限制 | AUXILIARY_NATURAL_EXIT | AUXILIARY_RECLAIMED_CONTROLLED |
| owned_remainder_status | 原NOT_ZERO／all_owned=null；补充当前关闭审计另列 | OWNED_REMAINDER_ZERO | OWNED_REMAINDER_ZERO |
| all_processes_natural_exit／forced_termination_any | false／null | true／false | false／true |
| advance_allowed | false | true（只支持fresh TARGET） | false（实验不完整） |
| 目标／Conda／外部监督退出 | 0／0／1 | 0／0／0 | 0／0／1 |

03首stop在17.282s；全部8核心自然0观察在19.282s；helper宽限到29.282s（10s，未到55s边界），此时已封存、STOPPED、source shutdown，决策绑定核心出生身份和entry SHA。16次逐身份终止请求／16次返回：13次成功，对应11个NGX和2个conhost实际124；3次API返回false/WinError5，对应PID8752、26784、28280已经实际exit0，原请求／失败返回／0码均保留。最后返回29.297s，树结束29.422s，closing12.140s。无紧急group fallback、无unidentified Job close、所有身份最终关闭。此处的WinError5是helper结束竞态，与01结果文件WinError5分别记录，不能合并归因。

下面逐身份列出所属角色和退出码。`PID←parent:exit`；image缩写的精确路径、SHA、完整命令和creation FILETIME见各attempt的不可变roles／exit records。两种Python分别为D:miniconda控制链与C:isaacenvs目标，以目标PID标明；外部监督器自身单列退出，不纳入等待自身循环。

| attempt | role／image | PID←parent:exit（全部登记身份） |
|---|---|---|
| 01 | CORE / conda.exe | 18424←15604:0；26040←27332:0 |
| 01 | CORE / Miniconda Python | 2480←18424:0；27152←26040:0 |
| 01 | CORE / cmd.exe | 27332←2480:0；28232←27332:0 |
| 01 | CORE / powershell.exe | 27280←28232:0 |
| 01 | CORE / Isaac Python（目标） | 23592←27332:0 |
| 01 | UNKNOWN / nvidia-smi.exe | 5176←23592:0 |
| 01 | UNKNOWN / omni.telemetry.transmitter.exe | 18300←23592:0 |
| 01 | AUXILIARY / nvngx_update.exe | 576←23592:0；25672←23592:0；24988←23592:0；20472←23592:0；27176←23592:0；22108←23592:0；18428←23592:0；27848←23592:0；27944←23592:0；28596←23592:0；24940←23592:0；9704←23592:0；5072←23592:0；8200←23592:0；17272←23592:0 |
| 01 | AUXILIARY / conhost.exe | 7776←576:0；18484←25672:0；7200←24988:0；26188←20472:0；10584←27176:0；24708←22108:0；8152←18428:0；19608←27848:0；19788←27944:0；16536←28596:0；26696←24940:0；16744←9704:0；27064←5072:0；21564←8200:0；17748←17272:0 |
| 02 | CORE / conda.exe | 11196←16592:0；4388←21012:0 |
| 02 | CORE / Miniconda Python | 12804←11196:0；27712←4388:0 |
| 02 | CORE / cmd.exe | 21012←12804:0；25452←21012:0；6084←26728:0 |
| 02 | CORE / powershell.exe | 26496←25452:0 |
| 02 | CORE / Isaac Python（目标） | 26728←21012:0 |
| 02 | UNKNOWN / nvidia-smi.exe | 20364←26728:0 |
| 02 | UNKNOWN / omni.telemetry.transmitter.exe | 10212←26728:0 |
| 02 | AUXILIARY / nvngx_update.exe | 25984←26728:0；6696←26728:0；26644←26728:0；18340←26728:0；7292←26728:0；26384←26728:0；16848←26728:0；19132←26728:0；14492←26728:0；25820←26728:0；20824←26728:0；28404←26728:0；25268←26728:0；26196←26728:0；16480←26728:0 |
| 02 | AUXILIARY / conhost.exe | 27704←25984:0；21480←6696:0；23584←26644:0；26352←18340:0；18028←7292:0；26960←26384:0；21424←16848:0；3460←19132:0；25608←14492:0；26844←25820:0；26160←20824:0；14532←28404:0；16700←25268:0；27068←26196:0；27280←16480:0 |
| 03 | CORE / conda.exe | 21588←25788:0；28660←18616:0 |
| 03 | CORE / Miniconda Python | 21820←21588:0；7180←28660:0 |
| 03 | CORE / cmd.exe | 18616←21820:0；24428←18616:0 |
| 03 | CORE / powershell.exe | 7744←24428:0 |
| 03 | CORE / Isaac Python（目标） | 27820←18616:0 |
| 03 | UNKNOWN / nvidia-smi.exe | 18296←27820:0 |
| 03 | UNKNOWN / omni.telemetry.transmitter.exe | 21308←27820:0 |
| 03 | AUXILIARY / nvngx_update.exe | 14496←27820:0；22116←27820:0；26740←27820:0；9384←27820:0；18672←27820:124；2512←27820:124；19108←27820:124；28616←27820:124；23188←27820:124；25132←27820:124；14444←27820:124；25192←27820:124；21484←27820:124；28588←27820:124；25716←27820:124 |
| 03 | AUXILIARY / conhost.exe | 21564←14496:0；4888←22116:0；26964←26740:0；14452←9384:0；13212←18672:124；10532←2512:0；17620←19108:0；18184←28616:0；8752←23188:0；26784←25132:0；28092←14444:0；2480←25192:0；25612←21484:0；27724←28588:124；28280←25716:0 |

01的40条已知exit0与后来40/40 PID缺失仅支持资源安全恢复，不改其unknown force／失败资格。02共41条自然0；03共40条＝27×0＋13×124。三轮当前身份复核均无所属存活，121是三轮登记数，不是121个同时进程或一个合并资格。旧“全部自然”谓词保持：03为false，未因新策略把旧G改PASS。

## 7. 完整执行命令与保护

下列命令均在仓库根执行，CPU输出按当时源码／快照解释；已有结果使用exclusive写入，**不是当前要求再次运行**。

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/run_fabric_off_runtime_cpu.py 02
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/run_fabric_off_execution_entry_cpu.py 04
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/run_fabric_off_supervisor_cpu.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/run_fabric_off_supervisor_repair_cpu.py
```

01准备／实际运行：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/prepare_fabric_off_execution.py --case OFF_INIT_CONFIRM --reason logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/initial_reason.json --cpu logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/cpu_fabric_off_runtime_02.json --cpu logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/cpu_fabric_off_execution_entry_04.json --cpu logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/cpu_fabric_off_supervisor_01.json
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_carrier_poisson_reference.py --fabric-off-execution-milestone --attempt 1
```

修复后的只读审计、02准备／实际运行：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/audit_attempt_01_closeout.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/prepare_fabric_off_execution.py --case OFF_INIT_CONFIRM --reason logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/attempt_02_reason.json --closeout-recovery-audit logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/attempt_01_closeout_recovery_audit.json --cpu logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/cpu_fabric_off_runtime_02.json --cpu logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/cpu_fabric_off_execution_entry_04.json --cpu logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/cpu_fabric_off_supervisor_02.json
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_carrier_poisson_reference.py --fabric-off-execution-milestone --attempt 2
```

03绑定02准备／实际运行，以及最终只读核对：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/prepare_fabric_off_execution.py --case OFF_NUMPY_TARGET --init-attempt 2 --reason logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/attempt_03_reason.json --cpu logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/cpu_fabric_off_runtime_02.json --cpu logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/cpu_fabric_off_execution_entry_04.json --cpu logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/cpu_fabric_off_supervisor_02.json
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_carrier_poisson_reference.py --fabric-off-execution-milestone --attempt 3
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/reconcile_task.py
```

监督器实际子命令保存在各 `command.json`：同一原入口，`--case-id/--run-role`为该case，`--device cpu --enable_cameras --info --mobile-startup-diagnostics --fabric-off-execution-milestone`；kit_args只用该attempt私有userConfig、scaleToMonitor=false、dpiScaleOverride1.0、x/y64、maximized=false、1440×900和延迟Viewport。`device cpu`是原tensor/frontend条件，不是改成CPU dynamics；未用headless/Vulkan/Torch。没有 CUPTI／driver工具参数，未传full-extension-shutdown。

最终 `final_reconciliation.json` 的11项完整性／保护／预算检查全部通过：39份直接installed、1份直接资产、139份前轮文件、两helper镜像、真实user.config hash／大小／mtime、HEAD／index保持；三次source snapshots与各自CPU/source绑定完整；统一账本reserved→process_created→completed完整；累计70.750s、实际App3；当前所属身份无存活。此PASS仅为完整性与预算，不提升01或03科学资格。真实user.config SHA256=`9b3b72015f7e8ca7a74ad179a81329bc3f00966862dd0ce8f831831a12dea625`、114100bytes，mtime不变。01冻结35个直接输入，02／03冻结40个，增加的是修复测试／审计组织证据；所有旧快照原位保留。

未改installed／驱动／注册表／TDR／全局环境／资产／物理模型／项目默认Fabric；未安装工具、清缓存、重启或GPU reset，未恢复checkpoint。导航仅本轮摘要与主题入口局部更新。`logs/`按既有规则被忽略，证据当前为本机文件，不暗示新checkout自动包含；本次未打包或提交。

## 8. 后续取舍与辅助证据

本轮已从“读取初态”推进到“非插桩条件下真实提交并验证T1响应”。下一项需要明确审阅：能否用可证串行、无重入、每次调用内固定物理身份的合同允许legacy跨callback迁移工作线程；同时应分开记录失败入口的线程值和两个拒绝条件。当前安装接口只说明每步callback，没有提供所需线程亲和保证；这不自动证明可以放宽，也不能追认03被拒绝的c3。任何此类合同／实现变更和新的完整三目标两hold验证须另定范围及匹配初始化依据；本轮未实施，未使用最后一次App，不自动开展D1、CR12、扫描或学习。

以下为必要辅助证据，链接均为当前本机仓库相对路径；报告正文已经列出主要数字和失败边界。

| 结论／检查项 | 文件位置 | 关键字段或定位 | 用途／限制 |
|---|---|---|---|
| 唯一 profile／原核心与新组合 | [_cr12_fabric_off_execution_contract.py](../../../../../../../../scripts/environments/_cr12_fabric_off_execution_contract.py) | profile/cases/limits；同目录target runtime与原核心 | 实现范围，原核心SHA见正文 |
| 新角色合同与监督修复 | [_cr12_role_aware_closeout.py](../../../../../../../../scripts/environments/_cr12_role_aware_closeout.py) | RoleTracker/summarize_closeout；同目录supervisor | 独立角色／force／advance；不替代真实退出 |
| 正式定向CPU | [cpu_fabric_off_runtime_02.json](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/cpu_fabric_off_runtime_02.json) | runtime 11/41；[entry12/125](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/cpu_fabric_off_execution_entry_04.json)；[初版监督16/62](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/cpu_fabric_off_supervisor_01.json)；[修复11/43](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/cpu_fabric_off_supervisor_02.json) | 各自源码绑定及同名txt；fake不是物理通过 |
| 01原始失败 | [supervisor_result.json](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/attempt_01/supervisor_result.json) | entry [result](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/attempt_01/result.json)；errors/unidentified_job_close/exit records | 失败及未知force保持 |
| 01补充关闭审计 | [attempt_01_closeout_recovery_audit.json](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/attempt_01_closeout_recovery_audit.json) | 40 identities ABSENT／原raw bindings；[文件共享CPU机制](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/result_replace_cpu_diagnosis.json) | 仅支持fresh工程恢复，不升旧资格 |
| 02新INIT资格 | [supervisor_result.json](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/attempt_02/supervisor_result.json) | init_qualification/advance；[30条原始native/clock](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/attempt_02/probe_trace.jsonl)；[entry](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/attempt_02/result.json) | fresh零目标、实际B0／参数、STOPPED／shutdown |
| 03真实响应及首错 | [probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/attempt_03/probe_trace.jsonl) | 26–44输入／actual，47首错，48封存，52cleanup；[entry](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/attempt_03/result.json) | 仅T1完整响应；T2与后续UNKNOWN/NOT_RUN |
| 03角色关闭及真实force | [supervisor_result.json](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/attempt_03/supervisor_result.json) | [roles](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/attempt_03/process_roles.jsonl)；[16请求／返回](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/attempt_03/force_events.jsonl) | 核心0、13实际124、3请求失败后0、owned zero |
| 冻结身份／helper用途 | [helper_image_evidence.json](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/helper_image_evidence.json) | [01角色](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/attempt_01/process_roles.jsonl)；[02角色](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/attempt_02/process_roles.jsonl)；各attempt/preflight.json与command.json | 精确path/hash/creation/parent/command，非basename名单 |
| 统一预算／恢复与最终STOP | [app_ledger.jsonl](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/app_ledger.jsonl) | [repair journal](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/repair_journal.jsonl)；reserved/process_created/completed；观察合同停止决定 | 3/4、70.750s；保留原RECOVERY_PENDING，不再App |
| 保护／快照／当前残留 | [final_reconciliation.json](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_off_execution/repro/final_reconciliation.json) | 11 checks；baseline.json；runtime_sources/attempt_01..03 | 39installed／1资产／139旧文件不变；完整性PASS不升科学资格 |
| 前轮有限接受及历史关闭失败 | [CR12_FABRIC_OFF_INTERVENTION_AND_COMMUNITY_EVIDENCE_REPORT.md](../20261013/CR12_FABRIC_OFF_INTERVENTION_AND_COMMUNITY_EVIDENCE_REPORT.md) | 旧2/4、151.923s、插桩／G失败 | 报告级接受依据本轮用户；旧raw不回写 |
