# CR12 Two-Task Same-App Continuation — Implementation and Bounded Runtime

日期：2026-10-28。**正式接线及运行后修复已实施，最终定向 CPU 通过；真实两任务闭环未建立，完整 raw 独立复核未完成。新增实现、运行权限及结果待用户/GPT审阅，本报告不签发 REVIEW PASS。** 前轮双任务设计已获本轮指令限定接受，其原报告形成时待审文字保持。

本轮实际使用 **2/2 App**。App01 构造阶段发生窗口/graphics native 崩溃；唯一同配置恢复 App02 完成 task0 第一段移动及停车观察，在 c1025 首次 arm 预测检查中因阶段接线错误停止，尚未进入 native joint 写口。没有 arm setter/commit、C0、claim1、第二段、第二次采集或图像。随后复核器空 artifact 分支崩溃，使 App02 最终 supervisor 汇总及 completed ledger 行未落盘。相关源码错误已修复并通过 CPU，**修复后真实运行 NOT_RUN**；本轮不再使用第三 App。

## 1. 对本轮十项问题的直接回答

| 问题 | 当前结论与证据边界 |
|---|---|
| 正式 N2/profile、session、Camera 改了什么 | 显式 `cr12_task_station_lifecycle_m1n2_v1`、正式固定 fixture、原 single_m1n2 bridge 接续、不可变 preclaim、原锁同边界 scope、同 controller joint hold/retarget、同 Camera 两请求隔离和逐任务保存均已接线。见 §3。 |
| 两固定任务、同 App/episode 是否实际执行 | 两目标始终固定。App02 实际只执行 episode0/task0 的移动前缀；task1 未到达。不能称同 App 两任务成功，也未拼接不同 App。 |
| C0、两退役、下一 OPEN/claim1 | CPU 通过；本次真实 C0 未发生，后续均 NOT_RUN。 |
| preclaim→claim→bind 同版本 | 真实 task0 保留 c1/source78、proof object `1710655225152`、revision48 和实际 binding；task1 fence 只有软件 CPU 证据。完整 raw 对该版本链的独立重建结果未落盘。 |
| 实际末态 joint hold 与首 joint/carrier | 本次未到 C0，第二段首写未发生。同边界新 owner 及 joint→carrier 链由实际软件/SYNTHETIC CPU 验证。 |
| 第二段903、到站与再定位 | 真实 NOT_RUN；完整 NOMINAL CPU 方法穿过903反馈、retarget和第二完成。 |
| controller/global/task-local 时钟 | 正式实现分开维护；真实 controller 于 c1025 建立，proposal1、generation0、commit/feedback0，未形成跨任务连续命令。 |
| 第二请求 baseline/window/fresh data | 正式隔离接口及负例 CPU 已验证；真实 Camera initialize OFF 后没有 ON，两个请求的数据均不存在。 |
| 两次 C/receipt/退役、唯一 terminal ACK | 真实各0；仅 CPU 完整链成立。普通无结果 finalize85，不等于完成 receipt85。 |
| 文件、末反馈、物理停止与资源 | 图像/metadata均0；无 arm pending，原 source STOP cleanup 返回、Camera release完成；App02全部40原进程身份当前不存活，但26个辅助身份最终退出码 UNKNOWN。资源完整判定未成立，`STOP_UNCONFIRMED`保持。 |

## 2. 固定输入、授权与实际预算

唯一设计为 [CR12_TWO_TASK_SAME_APP_CONTINUATION_PLAN.md](CR12_TWO_TASK_SAME_APP_CONTINUATION_PLAN.md)，直接前置为同日单请求运行报告。授权附件 SHA、直接源码、installed、资产、CPU及配置绑定见两个原 `preflight.json`。未改 authority/Store/P2/adapter 支持表；未添加 mobile_m1n2 别名、学习器或第二物理循环。

| 固定任务 | AGV WORLD link-origin 站位 `[x,y,z,yaw]` | 名义 q_deg（只构造目标） | WORLD Scanner目标字节 SHA256 |
|---|---|---|---|
| task0 | `[0.3,0,0.053,π/12]` | `[0,0.5,-0.5,0,0.5,0]` | `086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b` |
| task1 | `[0.45,0.10,0.053,π/6]` | `[0,0.75,-0.5,0,0.5,0]` | `600488100a2c9f58254dfb17abf5acd1a14a1a6b6968a914af8c4d727feb0591` |

[_cr12_two_task_fixture.py](../../../../../../../../scripts/environments/_cr12_two_task_fixture.py) 保存完整 little-endian float64 row-major T_WS 字节；CPU与已审 fixture 精确核对。站位是 AGV link origin，不是 carrier origin；名义 q 不直接作为定位命令。runtime不读取日期 repro，不用 actual 到达姿态反造目标。

| 额度/计数 | 本轮授权上限 | 实际记录 |
|---|---|---|
| App | 正常1＋普通恢复至多1 | 2；无第三 attempt |
| 所属树墙钟 | 每树2400s、累计4800s，closing60s包含其中 | App01精确7.594s。App02最终elapsed汇总缺失；最后核心正常退出事件约279.25s，随后所属窗口快照owned_pids为空；不伪造精确累计值。 |
| Constructor/Stage | 180s；120s/120outer | App02构造约12.488s；Stage8.5s/11outer |
| PLAY | 2000s/6400outer | App02253.359s/1025outer |
| 每任务路径 | task0≤850s、task1≤1100s，服务/保存计入 | task0失败前缀受PLAY墙钟覆盖；成功路径计时记录为空，task1未开始 |
| physics/source/view | 5552；5548；5548 | 1025=init2+measurement1023+drain0；source/view各1025，pending0 |
| carrier | 每段903、合计1806 | 第一段attempt/return/consume各903；第二段0 |
| arm position/velocity/commit/feedback | 各4521 | 各0；proposal1、generation0 |
| target getters | 每类10069，合计20138 | position1025＋velocity1025=2050；无交接免费读回 |
| 原周期getter / static COM | 每类周期≤5548；静态articulation/carrier get_coms各1另计 | 周期每类1025；两类get_coms各1026=1025周期＋1静态 |
| D12 | 完整块≤462；业务≤5544 | 完整85块/1020区间＋partial2；c1025未交付bridge |
| Camera | 单device/product/initialize；请求/ON/OFF/RGBA/retire各至多2 | prepare/initialize一次；ON0；失败收口OFF attempt1（非成功采集后OFF，未confirmed）；RGBA/请求retire0；最终release完成 |
| C/完成receipt/terminal ACK | 2/2/1 | 0/0/0 |

定位960、capture600/60s、OFF240/30s、普通request1800、完成尾12/10s、post-position outer1200等局部门均保留；实际未进入这些成功阶段。原稀疏sleep点位未新增。source view、controller和Stage未重建，无reset、回零、清实际速度、额外simulate/fetch/render或免费drain。

## 3. 正式实现与必要性

| 直接文件/接口 | 行为与边界 |
|---|---|
| [_cr12_two_task_continuation_profile.py](../../../../../../../../scripts/environments/_cr12_two_task_continuation_profile.py) / fixture / run、supervise薄入口 | 新profile显式启用，旧N1及quota1默认保留；固定两个任务及独立预算。 |
| [_cr12_lifecycle_reconnection_bridge.py](../../../../../../../../scripts/environments/_cr12_lifecycle_reconnection_bridge.py) | 原 resolver/claim/binding、producer/authority/C/receipt；C0非terminal后 OPEN，C1才rebuild/history ACK；稳定身份来自 `current_read_port.domain_identity`。 |
| [_cr12_two_task_continuation_runtime.py](../../../../../../../../scripts/environments/_cr12_two_task_continuation_runtime.py) | 同一不可变proof跨claim/bind；当前receipt/custody、source、budget准入；按task保存，C0保存失败不启动后续；原业务主线程/ContextVar保持。 |
| [_cr12_same_boundary_handoff.py](../../../../../../../../scripts/environments/_cr12_same_boundary_handoff.py) | 原串行锁内新scope和独立token，旧callback已退出；无source重取/physics推进，原joint事务后carrier提交。此scope解决授权后的真实写口所有权，不冒充callback。 |
| [_cr12_arm_positioning_session.py](../../../../../../../../scripts/environments/_cr12_arm_positioning_session.py) / arm runtime / planar contract | `complete_request→begin_transport_hold→retarget_positioning`；q_hold锁一次；previous/trust/generation持续，903实际消费后新Scanner起点及reference(DT)。 |
| [_cr12_camera_capture.py](../../../../../../../../scripts/environments/_cr12_camera_capture.py) | 显式 `mobile_request_limit=2`；exact readiness/revision、不可变IngressLease、源窗口和旧duplicate归属；设备sticky/history不清，逐请求retire、最终release。 |
| [_cr12_two_task_continuation_supervision.py](../../../../../../../../scripts/environments/_cr12_two_task_continuation_supervision.py)及直接reviewer | 原物理/Camera检查上增加多任务D12、scope、control与receipt关联，partial/失败不冒充完整结果。 |

新phase仅按已审运输/主动定位用途路由。没有增加回零、±0.1°运输带、旧PARK PASS或精确零速条件；原根体/source/挂接/接触/FK/J/twist/FD及硬失败保持。实际加速度偏离继续记DEVIATION。最终源变化清单见保护记录，未借本轮修改PD/solver/sleep/DLS/trust/目标/完成阈值。

## 4. CPU证据与覆盖缺口

全部Python使用 `C:/isaacenvs/isaac45_harl/python.exe` 经固定conda启动。CPU屏障禁止Kit/PhysX/CUDA初始化，业务Torch仅CPU；物理/Camera/graphics事件明确为 SYNTHETIC/NOMINAL。

| 证据 | 结果和含义 |
|---|---|
| [cpu_two_task_02.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_02.json) | 运行前64方法/107子例PASS，源码稳定；正式业务、Camera、reviewer、旧默认及A/B/C。 |
| [cpu_two_task_32.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_32.json) / [cpu_two_task_32.txt](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_32.txt) | **整批FAIL保留**；其中完整双任务方法 `test_full_nominal_two_tasks_C0_handoff903_retarget_C1_and_two_artifacts` 明确ok，穿过实际runtime/原authority、903 NOMINAL消费、retarget、合成第二采集、C1、两receipt/退役、唯一ACK及两组文件。另一末反馈fixture缺synthetic前缀plan而失败。 |
| [cpu_two_task_33.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_33.json) | 修复末反馈fixture后10方法/10子例PASS；实际最后反馈→C0→claim1→新owner首写→下一callback和局部artifact复核。32→33未改生产代码。 |
| [camera_formal_04.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/camera_formal_04.json) | 77方法PASS，包括旧Camera默认；与上述重叠，不累加。 |
| [candidate_math_01.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/candidate_math_01.json) / [cpu_two_task_83.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_83.json) | A/B/C以当前纯函数重算3/3；仅19KB历史compact actual作点输入，B903包及C NOMINAL，非本次动力学。已包含于02/03。 |
| [cpu_two_task_84.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_84.json) | 实际启动闭包＋真实源几何3方法/2子例PASS，覆盖初次admission、transport、旧N1及硬失败；修复真实发现的phase错误。 |
| [cpu_two_task_70.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_70.json) / [review_fix_wrapper_cpu.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/review_fix_wrapper_cpu.json) | 未生成artifact的真实canonical partial fixture及正常完成回归3/3；wrapper异常保留专项CPU通过。 |
| [cpu_two_task_86.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_86.json) | 24方法/12子例PASS；实际N1/N2失败分支走原poison，保留已提交C0/receipt/custody及claim1。85中的新Q计数快照错误保留。 |
| [cpu_two_task_03.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_03.json) | **最终源码绑定：71方法/109子例PASS，AST PASS，前后源码哈希一致，App/native/CUDA/physics0。** 不重复慢速903方法冒充新动力学验证。 |

此前完整软件fixture替换了预测几何函数，未覆盖首次 `begin_arm` 的真实启动闭包；前期源码审查也漏掉该顺序。这是CPU通过而真实首arm被拒的覆盖缺口，不能用完整NOMINAL方法的ok覆盖。新增84使用实际闭包/源几何重现并修复该缺口。CPU故障交错不宣称native故障注入。

早期CPU及preflight错误均原样保留：Camera测试API名、fixture状态/参数、递归不可变metadata序列化、compact reviewer作用域等定向修复见repro原日志。preflight01把AgentRead设计放进只接受机器证据的字段，未创建App；改用已审CPU JSON且保留独立设计SHA后通过。未把前置准备错误计为实际App。

## 5. 两次实际App与运行后修复

### 5.1 App01：构造失败，7.594秒

Kit实际参数已经包含1440×900。owned window sample35的同一HWND `0x50488` 为1440×900，sample36缩为120×0；同期monitor几何2560×1440→1920×1080、DPI96。日志随后为invalid descriptor、swapchain120×0失败、access violation。未出现app_ready、Stage/PLAY或probe raw。两样本均非iconic/zoomed，不能认定是最小化导致；缩窗调用方及根因UNKNOWN。

10所属身份全部退出，无强杀/残留；4非零（target和cmd `0xC0000005`，conda链两项`4294967295`），其余6为0，包括telemetry。RESOURCE_CLOSEOUT FAIL，app.close未观察。原结果及exit1保持。

原supervisor依据构造未返回、无执行证据、所属树已退出确认一次 `same_configuration_constructor_recovery`。App02源码/直接输入及配置与App01完全相同；未使用noResize、未改真实用户配置或系统设置。恢复依据见 [constructor_recovery_evidence.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/constructor_recovery_evidence.json)；一次恢复不是根因证明。

### 5.2 App02：真实移动前缀，首arm接线失败

16:49:01构造开始，约12.488s返回；窗口1440×900。Stage11outer/8.5s，PLAY1025outer/253.359s。task0合法claim后原903 carrier区间消费，到站后121点/120停发区间观察完成。

原PARK未建立（0/121整体合格），两条加速度DEVIATION保持，均不被临时升级为本轮停止条件。c1025的实际停止原因是 `ARM_PREDICTED_GEOMETRY_FAILURE`：midpoint/endpoint均返回 `Geometry phase requires the explicit positioning profile`。此时runtime记账为 `ARM_ADMISSION`，新session已为 `ARM_POSITIONING`，错误闭包取了前者。没有数值几何越界证据，不能把它描述成物理包络FAIL；也不能因此宣称真实定位通过。

| 实际/运行后问题 | 保留事实与修复 |
|---|---|
| 首arm预测phase错接 | 逐字节归档运行入口并核对App02 preflight SHA。N2闭包改读实际session.phase；原源码CPU重现同错，修复后84通过。没有改几何门或控制数学。 |
| 业务异常交付类型错误 | 原 `first_failure` 字典传给要求BaseException的端口，产生secondary `physical-step failure cause must be a BaseException`；实际canonical poison未完成。现在以RecordedRuntimeFailure承载记录并保留结构化副本，走原poison；86通过。未回写本次claim状态、补C/R或伪造成功abort。 |
| 自动reviewer空artifact崩溃 | `_cr12_two_task_continuation_supervision.py` 对None调用.get，原supervisor异常exit1，最终supervisor_result和completed ledger均缺失。现按未保存处理，并补partial回归。 |
| CPU cache wrapper未兜住official.main异常 | 原缓存随异常退出丢失，不能声称可复用。修复未来包装器以独立异常记录保留真实traceback frame的部分状态和缓存，不伪造原supervisor结果/ledger；本次缺失事实不补填。 |
| N2继承摘要仍写903 | 实际控制上限LIMITS.target_calls已1806；四处全App摘要字段运行后统一1806并注明每段903，旧N1仍903。仅摘要修正，原preflight保留。 |

运行前后精确源码分别保存在 `repro/runtime_source_before_phase_fix/`、`runtime_source_before_failure_fix/`、`runtime_source_before_review_fix/`、`runtime_source_before_metadata_fix/`。只保存真正修改的直接文件，不复制整套源码。以上运行后修复无真实复测，两个App槽已用完。

### 5.3 独立复核的实际边界

所属树退出后的原reviewer做过**一次完整有序raw解码**，随后在未生成artifact的汇总分支崩溃。原缓存未能保留，故没有再次hydrate/replay当前或历史大raw。现存空 `arm_interval_table.json` 不构成定位成功证据。

后续仅复核compact、role/identity日志及字节hash：raw共286,379,702 bytes/67,428记录，完整SHA `a1dbd54802af68bf7a478e45c784420568709f6be9cad6af81a88059238bc248`；封存前缀截止67419，SHA `e88ee0e5a09beb5e3ce286a9c7cb8ac098d68960d2eee5b33f5b0d1c4ba50e9c`。一次字节流hash匹配两份引用，JSON额外解码0。hash只绑定字节，不能证明compact推导或物理数值正确。

[compact_failure_prefix_review.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/compact_failure_prefix_review.json) 的113项内部/跨投影检查通过，状态严格为 `COMPACT_INTERNAL_CHECKS_PASS_RAW_SEMANTIC_REVIEW_INCOMPLETE`。没有把此结果命名为完整物理、业务或Camera独立PASS。原raw、result、seal、错误及未完成ledger保持。

## 6. 全局业务块与实际交接表

全局原点b=2，native DT=0.008333333767950535s；同episode0/task0/claim0。每个完整块仍消费真实软件的report/finalize及无结果交付。完整表见 [compact_business_block_table.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/compact_business_block_table.json)；Window/Ak token未保留在compact中，完整raw独立关联本次无法交付，明确标为 `NOT_RETAINED_IN_COMPACT_SUMMARY`。

| 全局块 | 区间/消费 | admitted store/transition | outcome transition/facts token/authority outcome ID | raw source引用 |
|---|---|---|---|---|
| 1 | (2,14]，12 | 2 / -1 | 0 / 0 / 1 | c3 seq214 → c14 seq940 |
| 2…84 | 连续12区间，各自原始字段见完整表 | 逐块递增，无重置 | 原outcome逐块保留，C=false | 完整表逐项首末引用 |
| 85 | (1010,1022]，12 | 86 / 83 | 84 / 84 / 85 | c1011 seq66495 → c1022 seq67177 |
| 86 partial | 预期(1022,1034]；只消费c1023/1024 | 未完成，不补finalize | 无该块完成outcome | seq67241、67303 |
| 失败boundary | c1025存在但未交付bridge | 不补签Ak、不padding | 无C或完成receipt | native seq67365；drive evidence seq67415 |

这85个authority **outcome** ID不是采集完成receipt；completion receipt实际0。完整业务区间1020，partial2，measurement1023中的末一项未business消费，不混算drain。

| 交接位置 | 本次实际事实 | 关联/限制 |
|---|---|---|
| claim0前 | c1 copied source、Camera OFF及proof | source seq78；proof object1710655225152/revision48；task0 binding合法端口生成 |
| 第一段carrier | 903提交/返回/消费，原owner/source循环 | 不等于第二段903或arm命令 |
| 停车观察末 | c1025，121点；PARK未建立 | 原几何/源保护继续，DEVIATION2保留 |
| 初次session | c0=1025，proposal1，gen0；双setter/commit/feedback0 | 错误phase先于native joint写口 |
| C0→claim1/same-boundary owner | 未发生 | scope0，C0/receipt0/custody0均不存在 |
| 第二段/retarget/请求1/C1 | 未发生 | 无第二任务结果可拼接 |
| 封存与最终清理 | seal时entry1025/exit1024；final为entry=exit1025、ownerNone、write_closed=true | seal与最终状态分开；不能回填seal当时owner已退出 |

## 7. 十三层结果与资源关闭

| 必需层 | 本次真实判定 |
|---|---|
| TASK0_EXECUTION_AND_C | PREFIX_ONLY；903移动/观察有runtime记录，定位前工程失败；C0未到达 |
| NONTERMINAL_EPISODE_CONTINUATION | NOT_RUN；没有C0后的OPEN/claim1 |
| PRECLAIM_TO_BIND_FENCE | task0运行记录保留；两任务完整raw独立验证未建立 |
| SAME_CONTROLLER_HANDOFF | NOT_RUN；仅首次session，gen0 |
| SECOND_TRANSPORT | NOT_RUN |
| TASK1_POSITIONING_AND_CAPTURE | NOT_RUN |
| CAMERA_REQUEST_ISOLATION | CPU验证；真实第二请求NOT_RUN |
| TASK1_AUTHORITY_COMPLETION | NOT_RUN |
| RECEIPTS_AND_RETIREMENTS | 完成receipt/Camera请求retire/adapter retire各0 |
| FINAL_TERMINAL_HISTORY_ACK | NOT_RUN，0 |
| TWO_ARTIFACTS_SAVED | NOT_RUN；两套PNG/metadata均不存在 |
| RESOURCE_CLOSEOUT | App01 FAIL；App02 INCOMPLETE_UNCONFIRMED |
| PHYSICAL_STOP | STOP_UNCONFIRMED |

App02 source STOP cleanup实际返回；Camera最终release complete/errors[]，simulation STOP请求/返回/事件成立，app.close开始而返回未观察。[app02_compact_only_closeout.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/app02_compact_only_closeout.json) 对40个原所属PID＋creation identity做只读核对，当前active0、query unknown0，force日志为空。

其中14个exit0有证据：6条直接held-identity退出记录，以及原 `core_normal_exit_observed` 的non-AUX-zero条件所支持的8个额外身份，去重后14；剩余26个AUX最终退出码未持久化，保持UNKNOWN。不能借前轮全部自然0、窗口消失或App已退出填成exit0。原supervisor异常exit1、最终汇总缺失、ledger最后停在process_created单独保留，没有伪造completed行或新App修复关闭标签。App01及App02没有残留原身份的当前证据不等于物理安全停止。

## 8. 实际命令与复现对应

工作目录 `E:/Project/IsaacLab_HARL`。下列为本轮历史命令，运行日志独占编号，不能直接覆盖已有结果，也不授新的App额度。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_two_task_continuation/repro/run_cpu.py 02 test_cr12_two_task_lifecycle_bridge test_cr12_camera_two_request_rearm test_cr12_two_task_continuation_supervision test_cr12_two_task_camera_supervision test_cr12_lifecycle_reconnection_bridge test_cr12_arm_positioning_supervision test_cr12_hold_camera_supervision test_cr12_two_task_candidate_math
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_two_task_continuation/repro/prepare_runtime.py --attempt 1 --cpu logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_02.json --reason logs/scan_assignment/20261028_cr12_two_task_continuation/repro/attempt_01_reason_02.json
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_two_task_continuation/repro/supervisor_cached.py --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_two_task_continuation/repro/prepare_constructor_recovery.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_two_task_continuation/repro/supervisor_cached.py --attempt 2
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261028_cr12_two_task_continuation/repro/run_cpu.py 03 test_cr12_two_task_lifecycle_bridge test_cr12_camera_two_request_rearm test_cr12_two_task_continuation_supervision test_cr12_two_task_camera_supervision test_cr12_lifecycle_reconnection_bridge test_cr12_arm_positioning_supervision test_cr12_hold_camera_supervision test_cr12_two_task_candidate_math test_cr12_two_task_prediction_phase test_cr12_lifecycle_runtime_failure_wiring
```

各阶段完整CPU选择记录在相应JSON的 `selected_test_ids`；慢速32的成功方法与整批FAIL分开引用。每个App的完整实际子进程参数在自身command.json，含CPU frontend、enable_cameras、任务私有配置及原窗口/viewport参数。后处理使用 `app02_compact_only_review.py`、`review_failure_compact.py`，没有再次解码大raw。

## 9. 保护、剩余工作与停止

保护复核见 [final_protection_delivery.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/final_protection_delivery.json)。本轮生产/Q/profile/fixture及两处导航修改按授权单列；原资产、installed、真实用户配置、AGENTS、旧报告/旧raw/PNG、HEAD/index保持。HEAD为 `b8c04d87db4eb720e845b4ebe794761f44d59ea5`；index SHA为 `b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`。无Git写、无安装/系统变更、无历史清理或checkpoint恢复。仅对实际修改的运行源码做必要字节归档；未建立全仓/全安装库存或重复ZIP。

本轮已完成授权范围内实施、必要CPU、两次有界App尝试、失败定位及可行的独立补证。**真实 C0→claim1→903第二段→C1/ACK/两图闭环仍未达成；完整raw语义复核及App02完整资源退出证明仍未建立。** 运行后修复需要未来新的明确有界验证授权，本轮不追加第三App、任务、训练或硬件工作。保留PARK未建立、DEVIATION、原异常、未知退出码和STOP_UNCONFIRMED；不宣称扫描质量、任意任务规模、多机器人/失败重分配或实体安全认证。

## 10. 辅助证据对应

| 结论/检查 | 证据 | 用途与限制 |
|---|---|---|
| 最终源码/CPU | [cpu_two_task_03.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_03.json)、[cpu_two_task_03.txt](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_03.txt) | 软件与源绑定，不是运行后物理复验 |
| 完整NOMINAL链 | [cpu_two_task_32.txt](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_32.txt)、[cpu_two_task_33.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/cpu_two_task_33.json) | 完整方法ok与整批FAIL/后续修复分别保留 |
| App01原始失败 | [attempt_01 supervisor_result](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/attempt_01/supervisor_result.json)、[startup_windows](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/attempt_01/startup_windows.jsonl) | exact exits/窗口变化，不证明根因 |
| App02原运行 | [result.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/attempt_02/result.json)、[probe_result.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/attempt_02/probe_result.json)、[probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/attempt_02/probe_trace.jsonl) | 原首错/计数/字节封存，raw语义独立结果未完整落盘 |
| 原phase/poison重现 | [prediction_phase_before_fix_reproduction.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/prediction_phase_before_fix_reproduction.json)、[failure_wiring_before_fix_reproduction.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/failure_wiring_before_fix_reproduction.json) | 原源码CPU重现，修复不回写运行结果 |
| compact及业务块 | [compact_failure_prefix_review.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/compact_failure_prefix_review.json)、[compact_business_block_table.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/compact_business_block_table.json) | 113内部检查、partial及raw refs；Window/Ak缺失明示 |
| 资源/字节核对 | [app02_compact_only_closeout.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/app02_compact_only_closeout.json) | 40原身份均不存活、14已知0/26未知；不授RESOURCE PASS |
| 原App预算 | [app_ledger.jsonl](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/app_ledger.jsonl) | 2/2已用，App02completed缺失保持 |
| 源保护 | [final_protection_delivery.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_continuation/repro/final_protection_delivery.json) | 授权变更与受保护输入分别检查 |

logs证据受原忽略规则影响，主要为本机材料；本报告不声称新checkout自动包含，也未外发或自行改忽略规则。
