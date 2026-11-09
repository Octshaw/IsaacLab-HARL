# CR12 Fabric-off 串行 Legacy Callback 合同与完整目标协议报告

日期：2026-10-15（本机 Asia/Shanghai）。状态：**实施及有界真实验证完成；MILESTONE_STOP；PENDING_GPT_USER_REVIEW**。本报告不授予 REVIEW PASS 或后续运行权限。

## 1. 结论与本轮范围

本轮新 profile `cr12_fabric_off_sequential_legacy_v2` 完成 **Fabric-off、非项目原生诊断插桩、原 NumPy frontend、完整 Poisson 场景的三目标与两个 no-submission hold**。一次 fresh App 即得到有效完整判别：**`OBSERVATION_CONTRACT_PASS` / `FABRIC_OFF_NUMPY_TARGET_POSE_PROTOCOL_PASS`**。实际观察到 **4 次 legacy callback 间线程迁移**，6 次调用均有独立且完整、不重叠的 entry/exit；未观察到真实重入。T1/T2/T3 都在下一次合法原 legacy callback、下一个目标提交之前得到 native actual 精确响应，两次 hold 均保持 T3。

新独立预算实际使用 **1/4 Apps，所属树累计 47.281/3600 秒**；物理事件 **started=7、completed=7、pending=0，即 init1 + measurement5 + drain1**。40 个 owned 身份全部自然退出码 0，无强制终止和最终残留。得到有效判别后停止，剩余 3 槽不使用。

旧03的 c3仍只能确认复合门拒绝，**无法确认旧 c3属于线程迁移、真实重入还是入口状态残留**。旧03 `RECOVERY_PENDING`、监督 exit1、T2 UNKNOWN、完整协议 INCONCLUSIVE 及旧3/4预算不变；本次正例不追认旧读取。新结果也不证明原 Fabric-on R1、GPU tensor pipeline 通用支持或 CR12 carrier 挂载移动。native raw速度的单位、参考点和速度相位仍 UNKNOWN。

本轮用户已明确授权源码审计、合同实施、定向 CPU、fresh 完整目标 App 和收尾；没有停在设计稿。工作目录 `E:\Project\IsaacLab_HARL`。下文路径缩写均相对仓库根：

- `E = scripts/environments/`，`Q = source/isaaclab_tasks/test/`。
- `T = source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`。
- `L = logs/scan_assignment/20261015_cr12_sequential_legacy/`，`R = L/repro/`，`A = L/attempt_01/`。
- 历史执行目录 `H = logs/scan_assignment/20261013_cr12_fabric_off_execution/`。没有创建 `H/attempt_04`，没有挪用任何旧额度。

## 2. 旧 c3 源码还原与证据限度

当前未改动的 `E/_cr12_carrier_reference_runtime.py` 的 `run_legacy` 使用 `threading.get_ident()`，在状态锁下读取 `_legacy_busy`、已有 `_legacy_thread` 和 target closed。首次合法入口保存线程，后续要求相同线程。关键控制流如下：

1. 未关闭且当时非 busy 时，入口先设置 `_legacy_busy=True`，并把当前线程写入 `_legacy_thread`。
2. 随后复合条件检查 reentrant 或 wrong_thread。非重入但 wrong_thread 的路径会 fail 并直接 return，尚未进入 dispatch 的 `try/finally`。
3. 正常 dispatch 和 dispatch 内异常都经过 finally 清 busy；上述入口拒绝路径可能留下 busy。外部 fail/seal/stop 和 late 路径没有替它补清。
4. 嵌套入口在旧 owner 未退出时由 busy 识别；旧 raw 缺少独立 c3 thread/reentrant 与完整 exit 证据，不能把源码中“可能残留”写成旧运行中已发生的原因。

旧 c1/c2 legacy 线程 11456；第三次公开 pre/post 的 18940 是公开事件自己的线程，不能代替旧 c3 legacy 线程。已知旧 T1 精确响应、T2 setter 返回 None；c3在 getter 前失败，因此 T2实际响应 UNKNOWN、T3及两hold未运行。完整旧结论见[前轮执行报告](../20261014/CR12_FABRIC_OFF_EXECUTION_AND_TARGET_RESPONSE_REPORT.md)。

安装 AsyncDemoBase 只保留一个 legacy 订阅，首次同步执行 tensor_start，再执行 on_physics_step；shutdown 清除订阅引用。本轮继续包装同一原 dispatch，没有新增第二份 physics 订阅或重新 PLAY。旧记录没有证明重复订阅或跨代际是 c3原因。新合同显式检查单 PLAY、Stage/view 和退出序号，不能靠“通常只有一个订阅”替代运行证据。

旧默认 guard 的实现及其限制按授权保留原字节；新 profile 以窄子类替换入口所有权合同，不复制整个 ReferenceRuntime，也不重写物理循环。

## 3. 安装接口线程语义审计

只读检查固定安装中的 8 个直接相关源/绑定文件，记录绝对路径、SHA256、大小、mtime、行号于 `R/installed_thread_semantics.json`；没有加载被审计 native 库，没有扩成全安装清单。

| 证据层 | 本次明确可确认的内容 | 不能据此推出的结论 |
|---|---|---|
| 安装源码警告 | AsyncDemoBase `utils/__init__.py:256–267` 明示 async physics callback 不应直接写 USD，建议跨线程交换数据 | 不能将原 STOPPED 的 USD 清理搬到 physics worker |
| Python 源码行为 | 同文件 373–407：单 legacy 订阅、tensor_start→on_physics_step 顺序调用；302–309：shutdown 释放订阅引用 | 未给出固定 worker 线程或跨所有订阅的全局串行保证 |
| 接口说明 | `_physx.pyi:1845–1870` 描述 pre/post 阶段、优先级、每步 legacy 事件，以及 callback 内修改订阅的限制 | 未明确保证所有 legacy 同线程，也未明确禁止不同 callback 串行迁移 |
| Tensor wrapper | `impl/api.py` 的 view validity、getter 缓冲区和 setter native 转发；NumPy frontend 的 CPU ordinal −1 与 contiguous descriptor | wrapper 没有建立 Python owner/锁，也没有给出可直接引用的 native 线程亲和保证 |
| 编译绑定 | `_physicsTensors.cp310-win_amd64.pyd` 只核对字节身份；扩展入口文件只读审计 | native 内部上下文、GIL行为、一般线程安全范围 UNKNOWN |
| 本机实测 | 当前版本、原场景、原合法 callback 中，4次跨调用迁移且6对完整 owner 窗口，目标协议通过 | 不推广到任意线程并发、其他平台、长期运行或其他场景 |

没有发现要求本场景全部 legacy 固定线程的明确安装说明，但“没有写禁止”不是线程安全证明。本轮采用的是受控原 callback 上下文、非阻塞排他 owner、固定单次调用物理身份和独立 raw 复核共同成立的有限正例。

## 4. 新合同与最小实施

正式新增 `E/_cr12_sequential_legacy_contract.py`、`E/_cr12_sequential_legacy_runtime.py`；入口和监督器各增加显式 `--sequential-legacy-milestone` 分支。新 profile 仅接受 `OFF_NUMPY_TARGET`。旧 Fabric-off、Fabric-on R1及原 ReferenceRuntime 默认仍使用原同线程门。新增3份测试位于 `Q/test_cr12_sequential_legacy_{entry,runtime,supervisor}.py`。

`SequentialLegacyRuntime(FabricOffTargetRuntime)` 复用原初始化、目标公式、提交、原生采样、误差门、hold 和计数，只适配 guard、entry/exit、首错封存与停止所有权。旧 core、FabricOffTargetRuntime、initialization、intervention、owned-process 和 role-aware closeout 文件字节均未变；入口/监督器的共同初始化与关闭关键函数 AST 未变。精确差异和逐符号审阅记录在 `R/source_compatibility_review_02.json` 及对应两份 patch 中。

| 分类 | 新合同判据与行为 |
|---|---|
| `SAME_THREAD_SERIAL` | 非阻塞取得锁；上次 entry/exit/last_exit 对齐，旧 owner 已释放；当前 thread 与前次相同，再检查物理合同 |
| `THREAD_MIGRATED_SERIAL` | 同上，但 Python/native thread 与前次不同；只授予候选串行入口，仍须全部 Stage/PLAY/view/clock/native 门通过 |
| `TRUE_REENTRANCY` | 前 owner 仍活动，非阻塞 acquire 失败；立即关提交闩并返回，不等待 owner、日志或 native；记录拒绝，不能延后当正常 callback 放行 |
| `STALE_OR_INCOMPLETE_GUARD` | busy、owner、control owner、entry/exit/last_exit矛盾，或无法证明锁身份；停止，不自动清理残留后继续 |
| `PHASE_OR_GENERATION_VIOLATION` | Stage/scene/PLAY/view变化、非法阶段、重复或跳过 interval、native前后clock变化、调用内部线程变化；拒绝且保留首错 |

entry 包含该调用自己的 Python/native thread ID、owner token、`perf_counter_ns` 时序、实际 timeline playing、Stage/PLAY/view、pre/post/pending与协议阶段。每个调用内保持 thread、Stage/PLAY、view和clock固定；c1仅允许一次从无 view到原 tensor_start 创建的 fresh view，之后禁止换 view。后续每个 callback 必须与前次同相位、Δpre=Δpost=1、Δtime=h，无新增消费等待。

所有 native getter/setter、协议状态更新和 seal 都由同一 owner 保护。外来失败只排入不可变拒绝包并关闭目标闩；接受者在串行路径记录首错，避免外来线程同时读 native 或封存。先发生的重入拒绝先于随后 owner 异常记录。正常和异常均经 finally 写 exit，核对 owner与身份后仅释放本次 acquire一次；退出记录失败或不完整不能获得 PASS。

c6仍在原位置保存协议前缀，再写完整 exit并释放 owner，同一 dispatch尾部立即发停止请求一次。没有等待额外 physics、sleep、调度轮询、固定线程池或优先级改写。停止后闩永久关闭，late callback不能生成目标。STOPPED回零仅为 source cleanup，不能计为目标/hold或 native post-stop 样本。

**启动前发现并修复的工程问题：**首版设计可能把与 owner重叠的 STOPPED清理延迟到 owner线程执行。安装 Poisson `on_simulation_event` 的 STOPPED分支（190–193行）会重写 USD，违反上节调用上下文限制。因此在任何 App 之前改为：正常清理只在原 STOPPED调用线程执行；若与 owner重叠则明确拒绝、`NOT_EXECUTED`，绝不转交 callable。补做 runtime02/监督器02 CPU并重新绑定冻结版本；没有消耗 App。旧 CPU01及 patch01保留，不当作最终版本资格。

正式关键字节：

| 文件 | 最终 SHA256 |
|---|---|
| `_cr12_sequential_legacy_runtime.py` | `92b7b93db3eb84bec2153f313841caea92451aadc94cafc99ecdaaef71f9d00c` |
| `_cr12_sequential_legacy_contract.py` | `d387a8e5a84710bb0bab367597b5a9acda82f5ebddedd95b6e436782709a471c` |
| `run_cr12_carrier_poisson_reference.py` | `df8f2aecd982f0fabd6970c599c277c8b8563a47cd31c62bd5488dd963150b1b` |
| `supervise_cr12_carrier_poisson_reference.py` | `4f5b008c7ac2368831adfdfbb4ebb27ef7e9bbfd98c1598022eb135d60de2e06` |

## 5. 针对性 CPU 证据

最终 App 绑定的 CPU 结果合计 **37方法 / 166子例，全部通过，errors/failures均0，执行期间源字节稳定**。各组只运行新增合同与直接受影响旧路径，没有跑全历史测试。

| 证据 | 方法 / 子例 | 主要范围 |
|---|---:|---|
| `R/cpu_sequential_entry_01.json` | 11 / 99 | 新flag/合同、旧默认、四个旧INIT原件摘要绑定、当前fresh准入、禁止采集工具、入口实际分支及3个旧入口方法 |
| `R/cpu_sequential_legacy_runtime_02.json` | 16 / 28 | 真实Python线程，fake physics/native端口；串行迁移、重入、stale、finally、clock/view、停止与原协议 |
| `R/cpu_sequential_supervisor_02.json` | 10 / 39 | 实际新runtime+安装原dispatch AST连接fake端口；完整raw重放、停止/角色关闭、多门拒绝和独立预算 |

用户 A–M 覆盖：A/B同线程与实际CPU异线程串行完整通过；C在 native或journal被阻塞时异线程 contender立即返回；D同线程嵌套拒绝；E异常/exit记录失败仍单次释放；F busy/owner/exit残留拒绝；G迁移不放行重复/跳步clock；H Stage/PLAY/view变化拒绝；I getter/setter内clock推进拒绝；J STOPPED/封存后late零目标；K旧默认拒绝保持、新profile显式选择；L原三目标、五interval、两hold和原误差门；M任何响应、hold、native、退出/owner或资源证据缺失均不能靠迁移标签通过。另覆盖STOPPED原线程、c6前缀6/5与最终6/6、exit后单次请求停止、首错顺序及 acquire后重查关闩。

这些是CPU软件证据，不是 native线程安全或真实目标响应证据。使用NumPy CPU及Python线程；无App/CUDA操作、Isaac/torch导入或被监测的ctypes动态库加载尝试。NumPy本身含CPU扩展，不能把此项写成“全程无任何native机器码”。

开发检查保留两个早期问题：入口fake startup空manifest造成fixture错误，修fixture后通过；Windows `monotonic_ns`粗粒度导致同值时序，guard改为声明使用真实`perf_counter_ns`，未合成递增时间。最终源版本再经上述CPU绑定。runtime01（16/28）和监督器01（9/30）通过的是STOPPED修复前版本，保留但不累计为最终有效测试数量。

## 6. Fresh App 初始化与配置

真实App由主执行者通过现有owned-process监督器串行启动，`A/command.json`记录于2026-10-15 14:44:50（+08:00）。没有单独重跑零目标INIT；历史INIT02只作已限定接受的前置，当前App仍实际重建并重新验收。

- Stage `anon:000002A1AB9281E0:World1.usd`，stage_id `9223006`，scene `/World/physicsScene`，PLAY generation1。
- 原NumPy SimulationView `0x294d81a4040`、RigidBodyView `0x294d815bf40`，`FrontendNumpy`、count1、valid=true、CPU ordinal−1，仅绑定 `/World/MovingBody`。
- raw第14–26行完成factory、原tensor_start返回、当前view/参数和B0，第28行才首次T1提交。B0=`[115,0,150,0,0,0,1]`（世界系位置stage cm、四元数XYZW），raw twist全0。读前后pre/post1/1、pending0、OUTSIDE_STEP不变。
- 当前原生参数raw：mass=`[[300000.0]]`；COM=`[[0,0,0,0,0,0,1]]`；inertia=`[[500000000,0,0,0,272500000,0,0,0,272500000]]`。保留原值，不臆定质量/惯量单位。
- pose=float32、shape1×7、strides(28,4)；twist=float32、shape1×6、strides(24,4)；CPU连续、`cpu_copy_from_cuda=false`。实际数据来自native RigidBodyView getter，非USD、GUI或目标缓存。

原完整14对象描述保持，包含DeformableBeam、Moving/StaticBody、shape、两attachment、材料和ground。有效GPU dynamics=true、GPU broadphase、TGS、60Hz、Asynchronous、gravity0；meters_per_stage_unit=.01、Z-up、time_codes_per_second60。`authored.gpu=false`仅表示没有显式author该属性，不能读成有效GPU dynamics关闭。

Fabric由原constructor后的true执行一次停用变false；after_intervention、after_stage、pre_play、init_endpoint与execution_endpoint均false。10个关键扩展仍启用，两endpoint的8项output settings与pre_play一致；配置干预差异只有停用`omni.physx.fabric`。当前reference_configuration与历史INIT02逐项相同。新Stage/view/B0/参数仍由本次独立证据建立，`historical_initialization_is_current_app=false`、`current_fresh_initialization_required=true`。

GUI/D3D12、render与CUDA GPU0、tensor device cpu、cameras启用；private user.config在A内。项目native capture=`NOT_APPLICABLE`，adapter未载入、capture resource不存在、CUPTI未注册；`CUDA_LOG_FILE`和`CUDA_LAUNCH_BLOCKING`均UNSET。`external_native_injection=UNKNOWN_NOT_AUDITED`保留，不宣称系统内绝无外部注入。普通原生/项目错误记录为空，不宣称本轮开启了全面native诊断捕获。

## 7. 真实 entry/exit、目标与 hold

以下行号均指98行的`A/probe_trace.jsonl`。`monotonic_ns`字段明确使用`perf_counter_ns`；它是排他窗口见证，不是physics时间，不能与入口的`time.monotonic()`秒值混算延迟。

| callback | entry→exit行 | Python/native ID（两者相同） | entry ns | exit ns | 分类 | pre/post |
|---|---:|---:|---:|---:|---|---|
| c1 | 12→33 | 16924 | 187799319302400 | 187799379357400 | FIRST_CALLBACK | 1/1 |
| c2 | 36→48 | 16924 | 187799408167900 | 187799424292000 | SAME_THREAD_SERIAL | 2/2 |
| c3 | 51→63 | 31448 | 187799448812700 | 187799464667400 | THREAD_MIGRATED_SERIAL | 3/3 |
| c4 | 66→72 | 32252 | 187799491173200 | 187799497324700 | THREAD_MIGRATED_SERIAL | 4/4 |
| c5 | 75→81 | 6816 | 187799524585000 | 187799532121700 | THREAD_MIGRATED_SERIAL | 5/5 |
| c6 | 84→93 | 28736 | 187799557067800 | 187799591114300 | THREAD_MIGRATED_SERIAL | 6/6 |

每次内部thread/Stage/PLAY/clock一致；c1唯一fresh view创建后固定，每次前exit严格早于下entry。全部OUTSIDE_STEP、pending0，owner_valid/body_complete/physics_identity_unchanged/thread_identity_unchanged/view_identity_unchanged为true。监督器独立核对6entry/6exit、4migration、0rejection、完整native操作owner标签；并行只读复核逐行确认，没有仅采信摘要PASS。

原协议的`h=0.01666666753590107s`，时间残差门1e−12s，位置门1e−6m=1e−4cm，旋转门1e−6rad，q与−q等价。实际比较对象为submitted float32；目标仍由原Poisson方法生成，没有硬编码actual。调用setter之前保存独立目标与indices副本。

| 目标 | 原方法double X（cm） | requested/submitted float32 X（cm） | setter后immediate native X（cm） | 下一合法callback actual X（cm） |
|---|---:|---:|---:|---:|
| T1（c1提交） | 115.02741456850377 | 115.02741241455078 | 115.0 | 115.02741241455078（c2） |
| T2（c2提交） | 115.10964624907803 | 115.10964965820312 | 115.02741241455078 | 115.10964965820312（c3） |
| T3（c3提交） | 115.24665897218613 | 115.24665832519531 | 115.10964965820312 | 115.24665832519531（c4） |

requested float32与独立submitted副本逐项一致；float32量化差分别为−2.1539529910796773e−6、+3.409125099551602e−6、−6.469908129247415e−7cm。Y=0、Z=150、q=(0,0,0,1)。三次setter均正常返回Python None，immediate均仍是旧位置，没有提前跳变；这与之后独立native消费证据分开记录。提交/immediate/next行分别为T1 28/32/40，T2 43/47/55，T3 58/62/70。

| 区间 | raw行 | native actual X（cm） | native raw vx（未定单位） | 独立FD vx（m/s） | 目标区间参考vx（m/s） | 位置/旋转误差（cm/rad） |
|---|---:|---:|---:|---:|---:|---|
| c1→c2，T1 | 41 | 115.02741241455078 | 1.6447447538375854 | .016447447872667498 | .016447447872667498 | 0 / 0 |
| c2→c3，T2 | 56 | 115.10964965820312 | 4.934234142303467 | .0493423436180025 | .0493423436180025 | 0 / 0 |
| c3→c4，T3 | 71 | 115.24665832519531 | 8.220519065856934 | .08220519590797744 | .08220519590797744 | 0 / 0 |
| c4→c5，hold1 | 80 | 115.24665832519531 | 0 | 0 | 0 | 0 / 0 |
| c5→c6，hold2 | 89 | 115.24665832519531 | 0 | 0 | 0 | 0 / 0 |

其余5个twist分量均0。FD由相邻独立actual、h和.01m/cm计算，参考速度由目标区间计算；数值对应不授予raw单位/参考点/phase资格。最终仍为`VELOCITY_PHASE_UNKNOWN`。c4没有第四目标，c5/c6各自占一个新的无提交interval，不是重复读取同一步。

## 8. 封存、停止、预算与角色关闭

raw92在c6 owner内封存：6entry/5exit、active owner6、physics6/6、init1/measurement5/drain0。`probe_result.json == result.sealed_probe == raw92.probe`，此不可变前缀没有回写成6/6。raw93完成c6 exit（187799591114300ns），释放owner后raw94调用入口`request_stop`：issued187799592063200ns、returned187799592138500ns、last_exit_sequence6。此处是置停止事件的请求函数返回，不能冒称timeline.stop已经返回。

随后raw95/96记录唯一drain physics，raw97是late_legacy_no_target。raw98原STOPPED清理的调用与执行Python/native ID均31312，owner absent、context retained、清理前后clock7/7相同；没有将USD回零移入physics owner。`simulation_stop_returned=true`、STOPPED事件和`source_on_shutdown_returned=true`另行证明停止与source shutdown。最终guard为6/6，owner/control owner为空，busy/lock=false，拒绝/待处理/exit错误均空。

| 资源/边界 | 本次实际 | 上限或要求 |
|---|---:|---|
| App / 累计所属树 | 1 / 47.281s | 4 / 3600s，新独立账本 |
| constructor | 25.062s | 180s |
| 单App所属树 | 47.281s | 900s |
| 关闭阶段 | 10.422s | 60s |
| Stage readiness | 18 outer updates / 9.156s | 120 / 120s |
| PLAY后 | 7 outer updates / .422s | 60 / 30s |
| physics started/completed/pending | 7 / 7 / 0 | 总≤13，pending独立记录 |
| init / measurement / drain | 1 / 5 / 1 | 4 / 5 / 4，互斥计数 |
| targets / protocol callbacks | 3 / 6 | 3 / 6 |
| PLAY / Lab reset / 新显式simulate-fetch-render | 1 / 0 / 0 | 1 / 0 / 0 |

outer updates不是physics steps。总legacy callbacks7含1次停止排空late；正式协议callback仍6。source create1、tensor_start1、view创建1、target attempts/returns3/3、response3、hold2、measurement intervals5。封存最后accepted clock为6/6、time=.10000000521540642s；最终drain后为7/7、time=.11666667275130749s。最终计数另有9次actual读取、18个getter partial，不能混作9个物理步。

关闭复用未修改的`cr12_role_aware_closeout_v1`，不重新调试helper分类。实际结果比“允许确认helper受控回收”的最低门更强：本次所有角色都自然0，无回收请求。

| 角色 | 唯一held identity数量 | 实际退出与范围 |
|---|---:|---|
| CORE | 8 | 全部自然0：Conda2、Python3、cmd2、PowerShell1 |
| AUXILIARY | 30 | 全部自然0：已确认nvngx_update15、conhost15；本轮未强制回收 |
| UNKNOWN | 2 | nvidia-smi、telemetry保持UNKNOWN，均自然0，未降级角色以放行 |

target PID30708、Conda PID28216、监督器退出码均0。force events为空、force requests/returns均0、forced_termination_any=false、force_record_complete=true、remaining_owned_pids=[]、process_exit_pass=true。两次“held身份已退出但枚举仍列出”的滞后如实保留，没有按PID误杀或把复用当旧身份。核心全部自然0的观察点为39.547s；47.281s是所属树/监督收尾总计费时间，不是每个进程的实际退出瞬间。

`effective_app_fast_shutdown=true`；`app_close_returned=NOT_OBSERVED`、`output_complete=false`以及post-close clock UNKNOWN保留。角色关闭资格来自STOPPED/source shutdown、持有进程句柄的真实退出码和全owned闭合，不能补写`app.close()`尾部返回或停机后native采样。16个独立completion checks均true，最终`MILESTONE_STOP / bounded_target_protocol_complete`；内部`advance_allowed=true`表示本轮判据通过，不是下一实验授权。

## 9. 执行命令、冻结与保护性核对

全部命令cwd为`E:\Project\IsaacLab_HARL`，通过`D:\miniconda3\Scripts\conda.exe`使用`C:\isaacenvs\isaac45_harl\python.exe`，UTF-8及-B。以下是已经执行的最终准入/运行命令，供核验；本轮已STOP，不再重复执行App，原证据输出采用拒绝覆盖语义。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261015_cr12_sequential_legacy/repro/run_sequential_entry_cpu.py' 01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261015_cr12_sequential_legacy/repro/run_sequential_legacy_runtime_cpu.py' 02
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261015_cr12_sequential_legacy/repro/run_sequential_supervisor_cpu_02.py'

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261015_cr12_sequential_legacy/repro/prepare_sequential_legacy.py' --case OFF_NUMPY_TARGET --reason 'logs/scan_assignment/20261015_cr12_sequential_legacy/repro/attempt_01_reason_02.json' --compatibility-review 'logs/scan_assignment/20261015_cr12_sequential_legacy/repro/source_compatibility_review_02.json' --cpu 'logs/scan_assignment/20261015_cr12_sequential_legacy/repro/cpu_sequential_entry_01.json' --cpu 'logs/scan_assignment/20261015_cr12_sequential_legacy/repro/cpu_sequential_legacy_runtime_02.json' --cpu 'logs/scan_assignment/20261015_cr12_sequential_legacy/repro/cpu_sequential_supervisor_02.json'

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'scripts/environments/supervise_cr12_carrier_poisson_reference.py' --sequential-legacy-milestone --attempt 1

& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261015_cr12_sequential_legacy/repro/reconcile_task.py'
```

监督器实际创建的完整child argv/Windows命令行在`A/command.json`。它调用`run_cr12_carrier_poisson_reference.py --case-id OFF_NUMPY_TARGET --device cpu --enable_cameras --info --mobile-startup-diagnostics --sequential-legacy-milestone --run-role OFF_NUMPY_TARGET`并指定A的preflight/output/private user.config；child环境移除两个CUDA诊断变量，HEADLESS=0、ENABLE_CAMERAS=1、LIVESTREAM/XR=0。既有停止态readiness的250ms pacing保持，未在physics callback加入任何sleep。

修改前已保存36份直接相关源码/导航的字节快照。实际App冻结55份direct inputs及对应runtime_sources快照，39份installed输入、1份相关资产、6份最终CPU JSON/TXT绑定；另定向核对8份线程语义安装文件和2个helper image。运行前后/current及snapshot摘要一致，历史INIT02四个原件绑定一致。未重建全仓库或全安装hash。

最终保护核对`R/final_reconciliation.json`的11项检查全部PASS：252份历史文件/旧报告保持；真实user.config SHA256/大小/mtime保持，HEAD/index保持，旧预算/ledger/raw不改。真实配置SHA256=`9b3b72015f7e8ca7a74ad179a81329bc3f00966862dd0ce8f831831a12dea625`，大小114100，mtime_ns1790759017622695800。HEAD=`b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index为空；原有非干净工作区保留，无Git写。owned身份最终按PID+creation time再次只读核对，无原owned身份仍存活，不按进程名字清理。

只维护一个`R/repair_journal.jsonl`、一个新`R/app_ledger.jsonl`和本主报告。除正式代码/测试外，复现必需一次性脚本、精确patch和冻结版本均在R；未创建额外报告或ZIP。导航仅局部更新`AgentRead/TASK_PROGRESS.md`、`AgentRead/REPORT_INDEX.md`。无installed/资产/系统升级、真实配置写入、历史清理或训练操作。

## 10. 最终分层结果与未完成范围

| 分类 | 结果 |
|---|---|
| `LEGACY_SEQUENTIAL_CONTRACT_IMPLEMENTED` | 新profile显式启用，旧默认不变 |
| `LEGACY_THREAD_MIGRATION_OBSERVED` | 4次，均有自身entry/exit与物理身份 |
| `TRUE_REENTRANCY_NOT_OBSERVED_IN_TESTED_WINDOW` | 本次真实窗口0；CPU拒绝路径另行通过 |
| `OBSERVATION_CONTRACT_PASS` | 6对完整owner窗口及原相位、单步clock/native证据 |
| `FABRIC_OFF_NUMPY_TARGET_POSE_PROTOCOL_PASS` | 3目标响应、2hold全部通过 |
| `VELOCITY_PHASE_UNKNOWN` | raw单位、参考点和phase未授资格 |
| `CORE_NATURAL_EXIT_PASS` / `AUXILIARY_NATURAL_EXIT` | 核心8、辅助30、UNKNOWN2均实际自然0 |
| `OWNED_REMAINDER_ZERO` | 无残留，无强制终止 |
| `ORIGINAL_FABRIC_ON_R1_NOT_ESTABLISHED` | 新Fabric-off正例不替代旧R1 |
| `D1_NOT_RUN` / `CR12_MOTION_NOT_RUN` | 无Torch差异实验、无mount/CR12接回 |
| `SCANNING_AND_LEARNING_NOT_RUN` | 无NAV/PARK/Scanner、MRTA Host/authority、HAPPO或checkpoint |

本轮目标已完成，结果待GPT/用户审阅。后续若评估速度语义、其他frontend或CR12挂载适用性，应分别明确新的问题、合同和有界授权；本轮未实施，不能直接把本Poisson正例扩展为机器人运动通过。旧Phase B关闭、L1–L3已接受范围、历史失败/退出码和预算不受本次导航变更影响。

## 辅助证据对应表

`logs/`受现有忽略规则影响，下表证据当前保留于本机工作区，未打包或提交；新checkout不会自动包含。Kit原生日志原路径为`C:/isaacenvs/isaac45_harl/Lib/site-packages/omni/logs/Kit/Isaac-Sim/4.5/kit_20261015_144452.log`，已保存[本次Kit日志副本](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/attempt_01/kit_20261015_144452.log)，不补造缺失尾部。

| 结论/检查项 | 文件位置 | 关键字段或定位 | 用途与限制 |
|---|---|---|---|
| 原协议与历史边界 | [原目标/观察设计](../20261012/CR12_CARRIER_REFERENCE_EXAMPLE_AND_DIFFERENTIAL_PROBE_PLAN.md)、[旧执行报告](../20261014/CR12_FABRIC_OFF_EXECUTION_AND_TARGET_RESPONSE_REPORT.md) | 三目标/两hold、旧03组合拒绝 | 历史前置，不追认旧c3 |
| 安装线程审计 | [installed_thread_semantics.json](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/repro/installed_thread_semantics.json) | 8份源路径/摘要/行号/证据类别 | 源码行为与UNKNOWN分开 |
| 合同与实现 | [新合同](../../../../../../../../scripts/environments/_cr12_sequential_legacy_contract.py)、[新runtime](../../../../../../../../scripts/environments/_cr12_sequential_legacy_runtime.py)、[精确兼容审阅](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/repro/source_compatibility_review_02.json) | owner/finally/STOPPED、两份patch02 | 本轮代码变化，不等于用户REVIEW PASS |
| 定向CPU | [entry01](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/repro/cpu_sequential_entry_01.json)、[runtime02](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/repro/cpu_sequential_legacy_runtime_02.json)、[监督器02](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/repro/cpu_sequential_supervisor_02.json) | 11/99、16/28、10/39；source_sha256 | 软件/fake端口，无真实物理资格 |
| 当前启动/冻结 | [preflight](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/attempt_01/preflight.json)、[command](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/attempt_01/command.json) | 55 direct、CPU/installed、实际完整argv | 冻结输入和实际启动条件 |
| 真实callback/目标/停止 | [probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/attempt_01/probe_trace.jsonl)、[probe_result](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/attempt_01/probe_result.json) | 98行、6对entry/exit、raw92不可变前缀 | 直接native与guard证据 |
| 当前初始化/终点/尾部缺失 | [result.json](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/attempt_01/result.json) | native_parameter_packets、Fabric endpoints、STOPPED、NOT_OBSERVED | 当前独立准入；不补写post-close |
| 完整判据/角色退出 | [supervisor_result](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/attempt_01/supervisor_result.json) | 16 checks、40 held exit records、force、MILESTONE_STOP | 全protocol及资源合同 |
| 新预算/工程修复 | [app ledger](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/repro/app_ledger.jsonl)、[repair journal](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/repro/repair_journal.jsonl) | 1/4、47.281s、pre-App STOPPED修复 | 旧账本独立保留 |
| 最终保护核对 | [final_reconciliation](../../../../../../../../logs/scan_assignment/20261015_cr12_sequential_legacy/repro/final_reconciliation.json) | installed/资产/252历史/配置/HEAD/index/身份 | 完整性核对，不额外扩张实验资格 |
