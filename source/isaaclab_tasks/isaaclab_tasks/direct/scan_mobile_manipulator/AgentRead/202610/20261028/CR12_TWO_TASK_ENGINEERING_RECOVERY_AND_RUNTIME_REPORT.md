# CR12 Two-Task Engineering Recovery — 实施、失败证据收口与有界运行报告

日期：2026-10-28。任务授权为本轮 `fd3b778a-46e1-402e-a380-6f4e585d72c6/Pasted text.txt`，独立 run group 为 `logs/scan_assignment/20261028_cr12_two_task_recovery/`。

## 结论与六项直接回答

本轮用 **1 棵 fresh App** 完成同 App、同 episode 的两固定 RGBA 任务；经两处离线 reviewer 接线修复后，保留缓存的完整独立复核通过。原自动复核失败和 supervisor exit1 保留，不能写成原 supervisor 全绿。所属树计费 **804.875秒 / 4800秒**，40个持有身份退出码均0，force/残留0。停止物理安全性仍为 **STOP_UNCONFIRMED**。

1. 首次 arm phase、结构化首错到 BaseException、空 artifact 归约及全 App 1806 摘要修复在本轮启动前已存在。本轮新增退出/计费先落盘、失败收口、新 run group、一次流式解码与失败前缀投影；运行后另修 N2 多 endpoint 路由和运输预测附加包的离线重建。实际运行绑定 App01 preflight 与 CPU01 的206项 direct inputs；运行后修复仅用于独立离线复核，原运行版已归档。
2. 首 arm 从真实 c1025 入口成功发起原生双目标事务并得到下一 physics 反馈，随后持续至全局2169笔提交/反馈。不是仅通过 CPU 或只越过首 proposal。
3. 实际监督器外层 CPU 已覆盖 reviewer 异常、摘要序列化异常和最终写入失败，保留原首错、真实退出码与计费；异常交付测试覆盖正式 poison、secondary 独立记录和 C0 不回滚。本次真实自动 reviewer 返回非成功结果时，attempt_end、40身份退出事实、最终结果和 completed ledger 均保存。CPU故障交错不是 native 故障注入。
4. 旧 App02 完成一次版本绑定 raw 解码和限定失败前缀语义复核；原错误、未完成 poison、26个退出码 UNKNOWN、精确 elapsed 缺失及原 completed ledger 缺失保持。补证不计新运行，也不回填历史。
5. 新 App 实际完成 C0/c1658 → claim1/同边界交接 → 第二运输903区间 → task1定位/采集 → C1/c3194及唯一最终 ACK。266个连续D12块覆盖3192个业务区间，没有跨 App 拼接。
6. 两份 PNG/metadata 已保存，分别绑定 frame1650/3186与请求代际0/1。40个所属进程全部实际exit0，原 supervisor及最终缓存wrapper保留exit1。已用1/2 App，未使用剩余槽；Camera OFF/release、owner清除和进程退出均不升级为物理安全停止。

本报告中的 PASS/VERIFIED 是工程检查或独立证据结论；新增实现与结果仍待用户/GPT审阅，不签发 REVIEW PASS，不自动进入下一阶段。

## 分层结果

| 环节 | 最终证据结论 |
|---|---|
| 首次 arm 实际入口、提交及后续反馈 | VERIFIED：原 c1025 故障边界已越过 |
| task0 实际执行与 C0 | PASS |
| 非 terminal 接续 | PASS |
| 当前 preclaim-to-bind | PASS |
| 同 controller 交接 | PASS |
| 第二段运输 | PASS |
| task1 定位与采集 | PASS |
| Camera 两请求隔离 | PASS |
| C1 与 authority 完成 | PASS |
| 两次 receipt 与两类退役 | PASS |
| 最终 terminal history / ACK | PASS |
| 两份 artifact | PASS |
| 独立完整 raw 语义复核 | VERIFIED；原失败与新修正结果分存 |
| 资源关闭 | PASS |
| 物理安全停止 | STOP_UNCONFIRMED |

仅覆盖单机器人、两固定站位与RGBA接口。未验证三维扫描质量、任意目标/规模、失败重分配、多机器人、策略推理、学习或长期运行。原 PARK 未建立及加速度 DEVIATION 按原合同保留，未新增停车门或放宽数值条件。

## 实施、CPU 与版本绑定

本轮复用了前轮已经落入当前源码的修复：`run_cr12_mounted_transfer.py` 的预测闭包从已建立的 arm session 取得真实执行 phase；`_cr12_lifecycle_reconnection_bridge.py` 以 `RecordedRuntimeFailure` 承载结构化首错并向正式异常端口传递 `BaseException`；N2 reviewer 对空 artifact 的归约不再调用 `None.get`；全 App carrier 摘要为1806、每段903。此前异常记录/缓存包装也继续沿用。这些修复在本轮启动前已存在，不计为本轮新增控制算法。

本轮直接生产变更为：

- 新增 `E/_cr12_supervision_persistence.py`，并修改 `E/supervise_cr12_carrier_poisson_reference.py`：按 PID＋creation identity 持久保存已观察退出事实；所属树清理后先保存小型 `attempt_end.json`，再执行离线 reviewer；reviewer、摘要序列化或最终写入出错时保留独立错误、已知资源事实和额度；无法合法写完整终态时保存明确 INCOMPLETE，仍返回非零。
- 新增 `E/_cr12_two_task_run_group.py`，并修改 `E/run_cr12_carrier_transfer.py`、`E/supervise_cr12_mounted_transfer.py`、`E/supervise_cr12_two_task_continuation.py` 及上述共享 supervisor：显式选择本轮新目录和独立账本，父子入口均核对 run group、原 N2 profile 和当前授权哈希。
- 修改 `E/_cr12_compact_evidence.py` 与 `E/_cr12_two_task_continuation_supervision.py`：一次 JSONL 流式解码同时取得前缀字节/哈希检查点，复用解码结果完成旧失败前缀复核；保留完整块、部分已交付区间、未交付实际 source、首错及 secondary 的区别；绑定本轮新增定向 Q。没有修改目标、控制数学、几何阈值、D12、authority 完成条件或物理参数。

正式 CPU 结果为本轮 `repro/cpu_two_task_01.json`：**PASS，48方法／62子例，9.172秒**；固定解释器 `C:\isaacenvs\isaac45_harl\python.exe`，AST检查通过，运行前后源码哈希一致，App/native/CUDA 均未运行。实际选择的9个模块是 prediction_phase、lifecycle_runtime_failure_wiring、recovery_entry_integration、failure_safe_supervision、role_aware_closeout、compact_evidence、two_task_continuation_supervision、two_task_run_group 和 recovery_artifact_shapes；完整名字及每个方法见该 JSON 的 `selected_test_ids` / `method_ids`。不将上轮71方法／109子例视为本轮重跑结果，也未重复慢速903 NOMINAL 方法。

本轮新增 Q 为 `test_cr12_two_task_recovery_entry_integration.py`、`test_cr12_failure_safe_supervision.py`、`test_cr12_two_task_run_group.py`、`test_cr12_recovery_artifact_shapes.py`。直接扩展的原 Q 为 `test_cr12_two_task_prediction_phase.py`、`test_cr12_lifecycle_runtime_failure_wiring.py`、`test_cr12_compact_evidence.py`、`test_cr12_two_task_continuation_supervision.py`。

定向覆盖包括：实际启动入口构造的预测闭包；外层 ARM_ADMISSION、session ARM_POSITIONING 的原故障顺序；TRANSPORT_JOINT_HOLD 和第二次 retarget 的真实 phase 路由；非法 phase、缺 source 和几何不合格拒绝。短集成从实际 N2 callback／begin_arm 进入真实纯几何，经受限双 setter 替身、读回与 commit，再取得9次后续 callback 反馈并向原 canonical authority 交付第86个 D12 块。首错测试验证 N1/N2 合法 poison、原异常对象/类型保留、secondary 独立记录且不重试，以及 C0/receipt0/custody0 不回滚。监督器测试用受控 reviewer 异常穿过实际外层，核对退出码、creation identity、额度和首错的持久保留，另覆盖正常收口、序列化失败和最终写入失败。artifact 归约覆盖未进入 Camera、仅 data0、有数据未保存和两份已保存；实际 PNG 校验保留，非物理准入使用明确 SYNTHETIC 接口，空缺不转为整体 PASS。

开发期 CPU80、CPU83、CPU84 均保留原失败产物：分别为新夹具诊断 accumulator profile 不匹配、PNG helper 导入模块写错、夹具在第二次 claim-bound 日志前截断；均修正测试夹具后定向通过，没有据此修改生产合同。启动前 CPU 验收采用 CPU01 的实际48／62范围；运行后离线修复另以 CPU65 绑定。

Fresh App01 的 `attempt_01/preflight.json` 冻结206个 direct inputs，并以 `cpu_evidence_sha256` / `cpu_source_ownership` 绑定上述最终 CPU 及其源码版本。该 preflight SHA-256 为 `deb6c7d30643503ad7df75ef460f644b9f73788cb8faf18ff9fd946929c8f839`；CPU01 JSON SHA-256 为 `547dc9459e8e9ee20ecae29eb3e80155d9d3dde9e641961246253aa465ab99b9`。所属 App 树运行期间未修改冻结源码；退出后仅作下列离线 reviewer 修复，preflight 未回写。

上述结论属于 SOURCE／CPU_SUPPORTED。CPU 的1023物理前缀、retarget 前903历史和 native 端口均显式 SYNTHETIC；短集成执行的是当前软件调用链，不证明原生写口、动力学、Camera 实际采集或完整双任务已在本轮通过。真实提交、反馈、C0→C1、两份数据及资源关闭，应由本轮 App 原始证据和独立复核分别填写。

运行后的必要离线修复另列：

- `_cr12_mounted_readiness_supervision.py` 的共享 endpoint 分支漏掉 N2，误要求单 endpoint；现按已有精确 raw sequence resolver 选择 prefix/任务 endpoint，原快照、clock和prefix保护继续检查。
- `_cr12_arm_positioning_supervision.py` 原来仅重建基础两点预测，遗漏运行时在 N2 `TRANSPORT_JOINT_HOLD` 增加的 `transport_envelope_samples` 与 `execution_phase`。现独立重建附加两包并逐字段精确比较；未删除字段或只比较 PASS 标签。
- N2 reviewer 只在显式保留缓存复核分支刷新已加载的精确 readiness 依赖并记录其SHA，正常自动复核不做模块刷新。
- 新增 `test_cr12_recovery_endpoint_review.py` 与 `test_cr12_recovery_prediction_review.py`。CPU65统一覆盖两处修复、缓存刷新与真实入口 phase：**11方法／19子例 PASS，8.516秒**，AST与源码哈希稳定。CPU64的12/21与CPU65存在重叠，不相加。CPU62的错误测试方法名/loader失败保留，纠正后通过。

运行版 readiness、arm 和 N2 reviewer 均在 `R/source_before_offline_fix/` 按 App01 preflight SHA核对归档。CPU65保存最终离线源码/测试哈希；修复未修改运行时控制器、目标、PD/solver/sleep/DLS/trust、几何阈值、D12或完成门。

## 新 App 的跨任务实际链

本节来源为 `cached_01_tables.json`、`cached_01_facts_00.json` 和 App01 两份已保存 metadata；精简提取及输入哈希见 `two_task_business_facts.json`。提取没有再次读取 raw 或完整 supervisor JSON。原缓存中 canonical business 独立检查已给出 `verified=true, complete=true`；以下进一步核对投影内的连续性和身份关联。它不代替控制、运输、几何及 Camera 数值复核；提取时该层仍受旧单 endpoint reviewer 分支阻断，应与随后缓存复核结果分开列示。

同一 attempt、env0、robot0、episode generation0 内，业务原点 b=2，266个普通 D12 块连续覆盖 c3…c3194，共3192个业务区间；每块恰为12。task0 为138块／1656区间，task1 为128块／1536区间。仅 block138 和 block266 产生 C；block138 为非terminal，只有 block266 为terminal。缓存独立业务结果为 claim/binding/C/receipt/Camera退役/adapter退役各2，最终 terminal ACK 1，无 failure 或未获准区间。

| 边界 | native completed clock | 原 journal sequence |
|---|---:|---:|
| claim0提交／request0绑定／claim0发布 | c1 | 120／121／122 |
| task0 arm request开始 | c1025 | 67439 |
| task0定位／ON／data0 | c1625／c1625／c1626 | 115522／115547／115629 |
| task0最终反馈／完成块／C0消费／receipt0 | c1658 | 118211／118216／118217／118218 |
| Camera0退役／adapter0退役／非terminal交付 | c1658 | 118220／118221／118222 |
| claim1提交／request1绑定／claim1发布 | c1658 | 118227／118228／118229 |
| same-boundary owner进入／退出 | c1658不变 | 118232／118259 |
| 第二运输完成／task1 retarget | c2561 | 196042／196043 |
| task1定位／ON／data1 | c3161／c3161／c3162 | 244144／244169／244251 |
| task1最终反馈／完成块／C1消费／receipt1 | c3194 | 246832／246837／246838／246839 |
| Camera1退役／adapter1退役／唯一rebuild／唯一ACK | c3194 | 246841／246842／246843／246844 |

两个 claim 均使用 domain identity `2520561679936`。claim0 的 Store version 为1→2，claim1 为140→141。claim1 的 preclaim、committed claim、runtime bind 和 claim-bound 投影均保留同一个 proof object `2517527872320`；资格 revision10346、绑定后 revision10347。它们关联 Window identity `2520684143424`／serial138 和 Ak identity `2518993129568`／serial139，正是 block139 的首次资格。C0块的 Window/Ak serial 为137/138；C1块为265/266；全部原 object identity、admitted版本和 outcome保存在 JSON 中。

同边界接续 owner token 为1000000001，accepted_sequence和previous_exit_sequence均为1658；进入前633笔joint事务／controller generation633，退出时634及pending command634，native clock和physics计数未推进，`legacy_callback=false`、`physics_unchanged=true`。command633 的commit/feedback sequence为118145/118207；首运输command634为118253/118320，其后一命令635为118339/118406。第二运输记录903提交、903返回和903消费，到站c2561；最后运输command1536的commit/feedback为195974/196041，retarget后的command1537为196063/196124。请求采集上下文与接续pending均记录 controller `0x249ac905ea0`。这些是缓存身份与时序事实；完整previous/trust数值连续性和运输响应仍由独立物理复核负责。

receipt0 的 authority_receipt_id138、facts_consume_token137、transition_generation137；receipt1分别为266、265、265。最后ACK记录history_count1、pending_artifacts0、physics_added0；其后 publication 为 episode generation1／transition_generation265／Store270。这一次最终逻辑rebuild发生在两任务C和退役之后，不代表任务间重建episode或controller。

两份数据均为640×480 RGBA，独立task_0/task_1文件路径。data0/data1分别关联source/rendering frame1650/3186、source time1650/30和3186/30、project_request_generation0/1、ingress serial1628/3167，且goal/capture/claim身份与各自binding一致。接收缓存的actual source为c1625/sequence115519及c3161/sequence244141；对应feedback command600/2136，随后最终completion source分别为c1658/command633和c3194/command2169，pending均为空。两次request均记录SUCCEEDED_OFF；最初OFF确认各30次机会，最终metadata继续记录到32次。两份metadata中的Camera/product/observer/annotator对象身份一致，product均为 `/Render/OmniverseKit/HydraTextures/CR12SingleViewCapture`。

两份PNG均为2516字节，文件SHA-256相同（`55cc9edee96c8a1de209f5bf1f2fd63abc68cce69bf413891d620593065b74bd`），记录的像素SHA-256也相同（`108d06f87c46e533051e21f421012240b7f1cc0d3aa055a938f1e7861875bc8c`）；本提取仅核对文件哈希与metadata关联，没有重复PNG解码或作图像质量判断。freshness须依据各请求源窗口、frame和代际判定，不能从相同像素推断重放。metadata明确保留“receive-time cached state; not an exact exposure pose”和“project-visible source window; not native exposure request identity”。Camera OFF、请求退役、terminal ACK和release不证明物理安全停止，仍为STOP_UNCONFIRMED。

## 独立数值与语义复核

新 raw 为 1,072,048,421 bytes、246,852 行；只做1次流式解码并同步哈希，SHA256 `4e57e25bfc2908a29eff8b76febc7b28f4751110a1d497fbe886dd1218083fab`。seal/final引用、序号与compact重建已验证。没有生成raw副本或全量解码磁盘镜像。

自动复核先返回单 endpoint 错误；缓存review01越过该处后返回预测几何记录重建缺项。两份失败结果保留。修复后缓存review02耗时 260.875 秒，`errors=[]`、`complete=true`、`protocol_complete=true`，全部completion checks成立，original_artifacts_unchanged=true；新增raw解码为0。旧raw语义复核、新raw解码、哈希一致、compact一致及完整语义通过分别有记录，不互相代替。

独立复核重建 2169 个实际关节命令、2169 个commit、2169 个下一间隔反馈，并核对控制状态连续性、当前/预测几何、原native目标读回、source/owner、第二段903消费、两请求freshness/OFF/不可变artifact以及authority交付。首次入口、同边界运输起笔、retarget和末反馈均包含在该连续链内。两次任务定位均为各段600反馈；两个PNG相同像素不用于判断重放，freshness按各自源窗口/frame/代际核验。

| 数量预算 | 独立复核实际值 / 上限 |
|---|---:|
| 总 physics | 3194 / 5552；init2、measurement3192、drain0、pending0 |
| 业务区间 / D12块 | 3192 / 5544；266 / 462 |
| carrier目标提交/返回/消费 | 各1806 / 1806；每段903 |
| 每类joint setter / commit / feedback | 2169 / 4521；返回2169、异常0 |
| 每类joint target getter | 5363 / 10069 |
| source与update同步 | 各3194 / 5548 |
| 周期原始getter | 每项3194 / 5548；COM额外静态读取1单列 |

详细原生API数量、执行分段预算及逐命令表以缓存review02与其 `arm_interval_table.json` 为准。原模型加速度 DEVIATION、PARK未建立、`app.close`返回未观察和STOP_UNCONFIRMED没有被离线PASS覆盖。

## 资源、时间与关闭

本轮新 run group 的 App01 资源事实独立通过：40 个持有句柄身份均按 PID+creation_filetime 保存实际退出码 0，包含 CORE 8、AUXILIARY 30、UNKNOWN 2。40 条唯一 HELD_IDENTITY_EXIT_OBSERVED 与 attempt_end.json 逐一一致；2 个 UNKNOWN 仅表示角色未知，其身份和退出码已直接观测，不变更角色白名单。受管身份完整，残留 PID=[]，force_events 为空，forced/requested 均为 false，无超时或 budget stop。

| 阶段/预算 | 当前本轮证据 |
|---|---:|
| constructor | 9.328 s |
| Stage | 8.453 s / 11 outer updates |
| PLAY | 781.578 s / 3194 outer updates |
| task0 / task1 reported path time | 360.391 / 420.625 s |
| owned tree | 804.875 / 2400 s |
| closing budget window | 3.453 / 60 s |
| cumulative owned tree | 804.875 / 4800 s |
| App slots | 已用 1/2；剩余 1 |
| offline original review | 195.312 s；不计入 owned-tree 预算 |

原始入口与 probe 均报告 LIMITED_TWO_TASK_SAME_EPISODE_COMPLETE；总 physics=3194（init2+measurement3192+drain0，pending0），carrier attempt/return/response 各1806，second transport 各903。compact lifecycle 报告 claim/bind=2、completion/receipt=2、camera/adapter retire=2、business blocks=266、business intervals=3192、terminal history/ACK=1。这些是 compact 报告事实；exact 首提交、handoff、D12 与 authority 因果关系由保留缓存独立复核，不在本资源片段中冒充已核验。

closeout 已观测 simulation stop 请求/返回及 STOPPED、私有 source cleanup RETURNED、subscriptions/source views/tensor API release；compact seal 耗时 0.360s，source shutdown wrapper 0.031s。App.close 调用已观测；fast shutdown 下 app_close_returned=NOT_OBSERVED、post-close clock=UNKNOWN，不能写成 App.close 正常返回。退出码0来自独立 held-handle 记录。

原始 offline review 已完成但 semantic_complete=false，报 ValueError('Exactly one execution_endpoint_state required')；原始 supervisor exit1、MILESTONE_STOP、qualified_case=false 和 completed ledger 均保留。资源 PASS 不覆盖该审查失败。后续同缓存 review02 已通过并另存带版本结果；原 supervisor/ledger 未回写。本片段读取小型入口/探针摘要及 process/ledger 文件，未读取或哈希 raw probe_trace，也未读取大 supervisor_result。

完整40身份、退出观测、原始审查/ledger、阶段时钟与文件SHA见 [native_resource_facts.json](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/native_resource_facts.json)。

## 历史失败前缀补证

### 旧 App02：一次解码的版本绑定失败前缀补证

本节属于旧运行离线补证，不计为本轮新 App。`L_old` 指 `logs/scan_assignment/20261028_cr12_two_task_continuation/`；`R` 指 `logs/scan_assignment/20261028_cr12_two_task_recovery/repro/`。最终限定结论为 **VERIFIED_LIMITED_FAILURE_PREFIX**：已补完旧 App02 可复核的执行前缀、业务区间及失败顺序；旧两任务协议仍未完成，原首次预测失败和未完成的 canonical poison 均未被改成成功。

原 entry、bridge、profile 的直接源码归档 SHA 与旧 `attempt_02/preflight.json` 完全对应。复核使用原 profile 的运行时口径，包括当时摘要中的 903 metadata；新实现的全 App 1806 摘要不被倒用于拒绝或美化旧运行。原几何函数及 arm runtime 文件也按旧 preflight 验证。本轮当前 reviewer 只提供修复后的无 artifact/异常记录能力，旧执行语义仍按当时源码解释。

原 raw 共 **286,379,702 bytes、67,428 行**，只进行 **1 次流式 JSON 解码**，哈希与读取同步完成。final prefix SHA256 为 `a1dbd54802af68bf7a478e45c784420568709f6be9cad6af81a88059238bc248`；seal 截至序号 67419、byte_end 285,845,801，SHA256 为 `e88ee0e5a09beb5e3ce286a9c7cb8ac098d68960d2eee5b33f5b0d1c4ba50e9c`。两个边界、序号及哈希均核对成立。第一次完整复核后，补充 partial/失败顺序投影时复用了同一内存解码缓存；两次 CPU review 分别为 110.782 秒、67.515 秒，不属于旧 App 所属树时间。只保存必要的小索引、选段与结果，未复制 raw 或全量解码镜像，缓存已关闭。

完整原数值/协议 reviewer 对该限定前缀的结果为 `errors=[]`、`valid_failure_prefix=true`、`complete=false`、`protocol_complete=false`。这比上一轮只有 compact 内部一致性检查多出了真实 raw 的 source/target、Window/Ak、D12 与事件顺序核验；不表示旧完整双任务协议或资源收口 PASS。

| 已复核环节 | 原始事件与数量 | 结论及边界 |
|---|---|---|
| task0 preclaim→claim→bind→首写 | preclaim 119；claim commit 120；request bind 121；claim-bound 122；write-admission 188；carrier target-before 190 | claim/binding 先于首任务写入；同一 proof 的资格版本链得到 raw 核对。只有 task0，未 claim task1。 |
| 业务原点与完整块 | `b=2`；85 个完整 D12 块，共 1020 区间；每块原 Window/Ak、binding、12 个 source 引用与 outcome 已关联 | 85 次普通 finalize 与无结果交付不是 85 次任务完成；普通 outcome receipt ID 不等于采集完成 receipt。 |
| 未完成的第 86 块 | 窗口 serial 85、Ak serial 86；计划 `(1022,1034]`；只交付 c1023、c1024，source 序号 67241、67303 | 实际交付总数 1022＝1020＋2；未补齐其余区间、未补 finalize。 |
| c1025 的物理与业务区别 | 原生 source 序号 67365，实际完成 c1025；首次 proposal 序号 67417 | c1025 实际发生但未交付 bridge；不补签为业务区间，也不改算 drain。 |
| task0 carrier 与固定观察 | 数值 reviewer 从 response 重算提交/返回/消费各 903；1025 source、1024 相邻 pair、120 无提交区间、4 个中心速度见证点；停车观察 c905…c1025 共 121 点 | 原移动与固定观察前缀成立。PARK 仍未建立（qualified 0/121），模型加速度仍为 DEVIATION；这些历史标签未升级为新的 arm 准入门。 |
| arm 与 Camera | proposal 1；成功 prediction、joint setter/commit/actual feedback 均 0；Camera ON、采集图像、C/完成 receipt/退役/terminal ACK 均 0 | 未进入已提交的 arm 控制，更未发生 C0、第二运输或第二采集。 |

首次错误仍为 `ARM_PREDICTED_GEOMETRY_FAILURE`。原 raw proposal 明确记录 session phase 为 `ARM_POSITIONING`；旧入口闭包读取的是外层 runtime phase。将原归档闭包用于该条真实 c1025 source 和 proposal q_cmd，得到与原失败 details 完全相同的几何 phase 拒绝。`ARM_ADMISSION` 的依据是 SHA 绑定的原 `_prefix_complete` 调用顺序：先设置该 phase，再进入 `begin_arm`；原记录尚无 transfer 返回。**它是由精确运行版本与中断边界重建的 runtime phase，不冒称 raw 中另有一个直接 phase 字段。**当前修复后闭包可以正确选择 session phase，不构成旧运行已经合法提交或取得反馈的证据。

| 失败与停止顺序 | 原 raw 序号 | 实际含义 |
|---|---:|---|
| mounted guard 拒绝 → 首错记录 | 67418 → 67419 | 保留原两点预测 phase 错误。 |
| seal | 67420 | seal 绑定前 67419 行；此时 entry 1025、exit 1024，当前 callback owner 仍存在。 |
| callback 退出 → STOP 请求 | 67421 → 67422 | callback 以 `RAISED` 退出且 owner 有效；STOP 在 owner 释放后调用并返回。 |
| 业务异常交付失败 | 67425 | 首错 dict 被旧调用链送入要求 `BaseException` 的端口，记录 `TypeError: physical-step failure cause must be a BaseException`。原 poison 未完成，不能据新修复补作成功。 |
| Camera release → source STOPPED cleanup | 67426 → 67428 | 最终 owner 清除，entry/exit 均 1025；cleanup 前后 clock 一致，无补加 physics。 |

历史资源限制保持：原完整 `supervisor_result.json` 和 completed ledger 行缺失；reviewer 当时的空 artifact 异常及原 wrapper 退出失败不被本轮离线结果覆盖。原已观察的 14 个 exit0 与其余 **26 个退出码 UNKNOWN** 分别保留，精确所属树 elapsed 仍未恢复。旧身份已不在场或已观察到 STOP，不足以补出未知 exit0 或精确 elapsed。`app.close` 返回仍为 `NOT_OBSERVED`；物理安全停止仍为 **STOP_UNCONFIRMED**。这些历史未知不阻止本轮在已修复的记录链下执行新授权实验，也不消耗或释放本轮新的 App 槽。

| 主要补证材料 | 用途 |
|---|---|
| `R/old_app02_failure_prefix_closeout.json` | 限定最终结论、版本绑定、原闭包实际输入复现、失败/停止顺序与历史限制。 |
| `R/old_app02_review_02/review.json` | 完整数值/业务 reviewer 结果；`raw_review.counts` 为逐 raw response 重算计数，`failure_prefix` 保留 2 个 partial interval 及未交付 source。 |
| `R/old_app02_selected_index.json` | 同一次解码产生的 85 块 Window/Ak 表、关键事件选段与 raw 序号。 |
| `R/old_app02_cache_closeout.json` | `stream_decode_calls=1`、`review_count=2`、`cached_rows=67428`、新增 App 0。 |
| `L_old/repro/app02_compact_only_closeout.json` | 原资源事实及 26 个未知退出码的保留依据；本轮没有以 raw 语义复核替代资源未知。 |

## 证据入口与实际执行

约定：`E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`R=本轮run group/repro/`。下列均为本轮记录，旧历史文件只读保留。

| 材料 | 用途 |
|---|---|
| [App01 preflight](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/attempt_01/preflight.json) | 原授权、206项源输入、profile/预算及CPU01绑定 |
| [启动前CPU01](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/cpu_two_task_01.json) | 48方法／62子例及源码版本 |
| [最终离线CPU65](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/cpu_two_task_65.json) | 11方法／19子例及两项reviewer修复版本 |
| [旧App02限定补证](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/old_app02_failure_prefix_closeout.json) | 原失败前缀及历史UNKNOWN |
| [原自动复核](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/attempt_01/review_result.json) | 原endpoint错误保留 |
| [原supervisor结果](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/attempt_01/supervisor_result.json) | 原exit1与资源事实 |
| [原completed账本](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/app_ledger.jsonl) | 独立1/2App与实际804.875秒计费 |
| [缓存review01](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/cached_01_review_01/review.json) | 预测附加包重建缺项失败保留 |
| [最终缓存review02](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/cached_01_review_02/review.json) | 完整独立通过，raw_decode_added=0 |
| [逐命令独立表](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/cached_01_review_02/arm_interval_table.json) | 原target/feedback/geometry引用 |
| [最终分层事实](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/cached_01_facts_02.json) | 业务/物理/Camera/API/关闭分层 |
| [跨任务业务索引](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/two_task_business_facts.json) | Window/Ak/claim/C/receipt/ACK及metadata关联 |
| [资源核对](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/native_resource_facts.json) | 40个精确身份、角色/退出与14项一致性检查 |
| [task0 PNG](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/attempt_01/capture/task_0/rgba.png) | 第一份RGBA文件 |
| [task0 metadata](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/attempt_01/capture/task_0/metadata.json) | frame1650，请求代际0 |
| [task1 PNG](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/attempt_01/capture/task_1/rgba.png) | 第二份RGBA文件 |
| [task1 metadata](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/attempt_01/capture/task_1/metadata.json) | frame3186，请求代际1 |

实际使用固定 `D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B`。
准备入口为本轮 `repro/prepare_runtime.py --attempt 1 --cpu .../cpu_two_task_01.json --old-review .../old_app02_failure_prefix_closeout.json`；实际运行入口为本轮 `repro/supervisor_cached.py --attempt 1 --run-group logs/scan_assignment/20261028_cr12_two_task_recovery`。两次离线修正通过 `cached_01_command_01/02.json` 的review命令使用驻留缓存；无新App或额外physics。完整命令在prepare脚本、preflight与command.json。

## 保护与停止边界

直接输入保护以本轮baseline及其小型补充为准，旧大raw采用原stat保护与明确授权的一次解码哈希验证。历史raw/图像/报告/账本、原资产、installed、真实配置、HEAD/index及无关dirty/untracked未改写；改动限定于上述直接生产/监督/Q、当前run group及两份导航。TASK_PROGRESS只加本轮交接，旧正文按字节保留；REPORT_INDEX只局部更新当前入口。保护结果与导航字节/链接核对另存本轮repro。

本轮已取得完整有界结果，停止使用剩余1个App槽，不启动第二恢复App或下一阶段。原失败文件和所有UNKNOWN原样保留；新增实现与独立结果待用户/GPT审阅。没有Git写操作、环境升级、installed/系统修改、训练/checkpoint或对外发送材料。

最终收口依据：[输入保护 PASS](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/protection_final.json)；[导航字节保留记录](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/navigation_update.json)；[缓存关闭记录](../../../../../../../../logs/scan_assignment/20261028_cr12_two_task_recovery/repro/cached_01_closeout.json)。缓存进程已按原 supervisor 返回值以 exit1 退出，新 raw 解码总数1、两次缓存复核、原始产物及raw stat均未改变。
