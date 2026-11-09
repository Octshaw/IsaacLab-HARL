# CR12 M2 D12 Main-Thread Handoff Recovery — 实施、受控交错与有界运行报告

日期：2026-10-30（执行机器 Asia/Shanghai）。仓库：`E:\Project\IsaacLab_HARL`。本轮授权来源为用户最新同名附件；保留原 `cr12_task_station_lifecycle_m2n4_baseline_v1`、E1/M2/N4、nearest/resolver/唯一 authority、控制数学及 D12 合同。

**本轮结果：App 2 从头完成原双机四任务有界仿真闭环；自动独立复核 verified=true、complete=true，资源合同通过。新增实现和本报告仍待用户/GPT审阅，不自行签发报告级 REVIEW PASS。** 新组使用 2/2 owned 尝试，累计 **1815.890/9000 s**；App 1 失败独立保留，App 2 未拼接任何旧 App 任务结果。**PHYSICAL_STOP=STOP_UNCONFIRMED**，不由 exit0、释放或任务完成推出硬件安全停止。本轮执行已结束，不追加 App 或下一实验。

## 开头八问

**1. 当前源码中的具体交接缺口是什么，哪些旧线程细节仍未知？** 修复前，仅等待“此刻已存在的 owner”，无法覆盖 callback 尚未进入而 native 已到新边界的窗口；`after_outer_update` 也可因 owner/source 尚不可服务而正常返回，外层随后继续 update。旧缓存确证 c362 exit 后直接出现 c363 pre，缺少满 D12 的主线程服务；没有 outer enter/return 和完整返回原因，仍不能唯一还原当时是提前返回、同一 native 批次多步还是另一未记录窗口。新 CPU 失败模型不是旧 App 调度事实的替代证据。

**2. 采用什么当前 boundary 握手，谁发布、谁消费？** 原 native pre/post 发布实际边界，原 callback 在完成 source 后写 durable exit；原 writer 在锁内返回该行原子 receipt，`run_legacy` 真正释放后发布关联 clock、sequence、owner token、callback outer 和 receipt 的 release。唯一原外层调用者消费这些事实，核对当前 source、真实释放及主线程服务；满 D12 必须完成原 finalize/交付/下一 Ak 后才能发出 next-update permission。唤醒只提示重新检查，不代表准入；source/acceleration/admission refs 同样绑定各自原子写入 receipt，不采用可能已被 main marker 推进的共享“最新序号”。

**3. 为什么不依赖被阻止的下一 update，如何避免 Camera/反馈死锁？** installed Python callback 链直接调用源函数，没有需要额外 main update 才能执行的 Python await/队列；但这并不证明 native 调度活性，因此保留有限 watchdog。App 1 的窄事件投影显示源已完成，worker 在 timeout/blocked 后仍完成两机首次规划记录，支持把这段纯 CPU/持久写入放到原 callback 释放后的同 c2 main service，保持 1 秒上限。等待不持 callback/domain/Camera/journal 锁；同步 main callback 不自等。握手只要求当前应做的服务完成，不要求未来 frame、OFF 机会、目标反馈或整机任务完成，因此这些状态可以通过下一次合法推进继续。失败时只沿原 deadline 等实际 owner 释放；未释放则不执行 Camera release；terminal 不等下一 Ak。

**4. 哪些受控交错经过实际入口测试？** 已覆盖 native post 后 callback 晚到、durable exit/释放发布延迟、旧 Event、错 callback epoch、重复唤醒、零 physics、returned c0 后才出现 native 标记、同步 main callback、暂缺 source 后同 outer 服务、满 D12 未取得下一 Ak、额外区间、混合 source、callback/Camera/写盘失败、stop/poison、未来 Camera 数据和 OFF 机会、main body 异常退出及原子 source ref 被 main marker 插入的竞争。下面逐项绑定实际测试方法、结果与源码版本；不同版本覆盖不相加。这里的“实际入口”是实际生产 **Python** 外层、callback、控制、authority、main 和 reviewer 的调用链，plant/Camera/完成输入按测试显式提供；**没有真实 native 故障注入、没有测试 App、没有 GPU/PhysX 推进**。


**5. 本次是否正确完成第30块及后续全部 D12？** 是，本次 App 2 独立复核覆盖 3194 个真实 native/source 边界，其中初始化 2、业务 3192、完整 D12/finalize 266、drain 0。compact 第30块由 c350 到 c362，消费 c351…362；第31块由 c362 到 c374，首区间 c363，持下一合法 Ak。全流握手 sink 独立核对 release→main→finalize/admission→permit，未经准入推进事件 0，未遗留收满未 finalize 的块。不是只越过 c363 就结束。

**6. 两机执行及完成到哪里？** r0 执行 t0→t1，r1 执行 t2→t3；每机器人两段各 903 carrier 目标全部消费，四次 arm 定位各 600 feedback，四份 fresh RGBA、四次 OFF、四 C、四次逐绑定 receipt 交付、Camera/adapter 各四次退役、一次团队 terminal ACK/rebuild。实际两轮都是同块双 C；四 delivery 对应两个不同 authority receipt 编号 138、266，不硬凑四个编号。没有以人为延迟制造单 C/peer 等待或共享冲突。

**7. reviewer 导入及 core 退出有无新证据？** 当前 standalone CPU 进口测试不使用 task namespace/cpu_support/native；App 2 自动完整增量 reviewer 已实际成功运行。监督者持有 PID＋creation identity/handle，实际记录 40 个身份 exit0，8 CORE/30 AUXILIARY/2 UNKNOWN；`core_normal_exit_observed` 为 owned 时钟 1771.172 s，距 closing 起点 7.672 s。精确 OS 退出时刻仍 UNKNOWN，不回填旧时刻。

**8. 用量、artifact、资源与停止分别怎样？** App 1 44.703 s，App 2 1771.187 s；PLAY 1734.046 s、3194 outer。四 PNG 均可解码为 640×480 RGBA，metadata、文件 SHA 和 decoded RGBA SHA 一致。单遍复核 472694 行/1878753992 B、268.844 s，资源合同通过、force/owned remainder 均 0。启动器总 elapsed 2044.6057515 s 包含离线复核，不能混成 App2 owned 计费。物理安全停止仍未证实。

## 十二层结论

| 层 | 当前 App 2 事实及裁决 | 证据边界 |
|---|---|---|
| CURRENT_BOUNDARY_CALLBACK_HANDOFF | required/observed/verified/complete 全 true；3194 native pre/post、callback exit、release、wait begin/end | 当前真实边界、原子 durable receipt 和实际 owner 释放共同关联；不只看 ready 布尔值 |
| MAIN_SERVICE_BEFORE_NEXT_ADVANCE | main enter 3194，normal done/permit 各3193；terminal blocked1；unadmitted0 | 最后一次 main 完成终止链后进入 TERMINAL 分支，没有伪造普通 done/下一 Ak |
| COMMON_D12_COVERAGE | 3192 interval、266 begin/complete/finalize；common source/sync3194；两机 source6388 | c2业务原点；每块固定12；#30及后续全程独立验证 |
| DUAL_ROBOT_EXECUTION | 两 exact槽，各两路线903+903、carrier attempt/return/consume1806；各2169 joint commit/feedback | 共同 NumPy SimulationView1；两 child份额；同clock/共同几何/串行写；本轮不是任意规模MRTA |
| CAMERA_AND_COMPLETION_CHAIN | 设备/product/init/release各2；ON/data/OFF各4；两类请求退役各4 | 四独立请求窗口/两产品；原有效性与OFF规则；无新增非黑图像要求 |
| FOUR_TASK_AUTHORITY_COMPLETIONS | tasks=[0,1,2,3]；C4、binding4、逐binding receipt4 | authority receipt不同编号仅138与266；两次同块双C，无事后补C |
| TEAM_TERMINAL_HISTORY_ACK | history4、ACK1、logical rebuild1，finished=true | 最终c3194封存并停止；不启动下一episode |
| ARTIFACTS | 4 PNG＋4 metadata；文件与RGBA字节校验一致 | artifact不替代C；文件可解码不等于视觉内容或扫描质量验收 |
| INDEPENDENT_INCREMENTAL_REVIEW | 全流verified=true、complete=true、errors=[]；单次完整decode | 仍独立重算source/控制/几何/业务/Camera；没有第二次完整raw遍历 |
| OWNED_EXIT_FACTS | App2 40 held实际exit0；App1 41实际exit0；两次均force0/剩余0 | 保留各自真实core观察；UNKNOWN角色不改名成CORE/AUX |
| RESOURCE_CONTRACT | App2 resource_closeout_pass=true；CORE_NATURAL_EXIT_PASS；simulation stop PASS | 已知退出、attempt_end、计费先持久化，之后才离线review；app.close返回单独记录 |
| PHYSICAL_STOP | STOP_UNCONFIRMED | 无独立物理安全停止证据；不补回零/刹车/清速度/wake取得标签 |

核心机器可读依据：[App 2 封存事实投影](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/attempt02_closed_facts_01.json)、[唯一完整独立复核缓存](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/m2_independent_review.json)、[监督复核结果](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/review_result.json)、[最终资源监督结果](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/supervisor_result.json)。

## 实际运行与预算

| 量 | App 2 已保存实际值 | 原上限 |
|---|---:|---:|
| owned树 / 两App累计 | 1771.187 / 1815.890 s | 4500 / 9000 s |
| constructor（monotonic） | 14.813 s（对应wall差14.814993 s） | 180 s |
| stage墙钟 / PLAY墙钟 | 13.156 / 1734.046 s | 120 / 4000 s |
| stage outer / closing outer | 11 / 1 | stage≤120；closing受60s墙钟约束 |
| closing起点至owned树结束 | 7.687 s（1771.187−1763.500） | 60 s |
| PLAY outer / generation | 3194 / 1 | 6800 / 1 |
| init / business / drain physics | 2 / 3192 / 0 | 4 / 5676 / 4 |
| 总physics started/completed | 3194 / 3194 | 5684 / 5684 |
| D12 / finalize | 266 / 266 | 473 / 473 |
| 共同source / scene sync / 两机source行 | 3194 / 3194 / 6388 | 5680 / 5680 / 11360 |
| 每机carrier首段 / 第二段 / 总量 | 903 / 903 / 1806 | 1042 / 903 / 1945 |
| 每机position/velocity setter，各commit/feedback | 每种2169 | 每种4653 |
| 每机每kind target getter / 两kind两机总量 | 5363 / 21452 | 10337 / 41348 |
| 每请求positioning / capture / OFF / completion-tail反馈tick | 600 / 1 / 30 / 2 | 960 / 600 / 240 / 12 |
| Camera设备/product/init/release | 每种2 | 每种2 |
| ON / RGBA / OFF / Camera retire / adapter retire | 每种4 | 每种4 |
| 已接受RGBA未压缩字节 | 4915200 | 4915200 |
| reset / 显式simulate-fetch-render / force / owned remainder | 各0 | 各0 |

上表 tick 是原 session feedback phase_context 的实际计数，不等于 outer 或局部墙钟。原 capture≤60s、OFF≤30s、普通request≤1800tick、completion尾≤10s、post-position outer≤1200、首/次request≤1800/2100s 等保护仍在实际源码路径中执行。compact/cache 未保存每请求 capture/OFF 墙钟 duration 和完整 post-position outer总数，这些精确实际量记 **UNKNOWN/未保留**，不由模拟时间反推，也不为填表再读全 raw。完整冻结 limits 见 [实际 App2 preflight](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/preflight.json)。更细预算/第30块/控制器连续性投影见 [局部运行事实](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/attempt02_runtime_details_01.json)（仅小文件投影）。

原数值sink保存：source两槽各3194检查，共同几何6386；每机2169 proposal/commit/feedback、两类目标attempt/return/readback各2169；carrier每机1806全部消费，最终pending=null，phase=REQUEST_COMPLETE。加速度 DEVIATION r0=2、r1=3，保留原处置；没有改变加速度合同或将全任务完成扩张成全部运动质量、PARK或安全保证。首路线在c2建立，第二路线同在c1658建立；同controller运输接续与重新定向各2次，没有重建controller来清状态。每机完成快照的active controller generation为633→2169，对象、initial_q、trust连续，previous按实际反馈演化且由数值sink逐步重算。adapter的readiness摘要字段controller_generation=0属于初始化控制器，不能误当active session被重置。

每机graphics_queries=4；idle maintenance commit/feedback均0。原adapter.calls保留静态与periodic读数：每机articulation与carrier的COM getter各3195（初始静态1＋source3194），root/link/DOF/Jacobian等相应source getter各3194，质量/惯量及各静态DOF参数读取各1；target getter5363=3194源读＋2169提交后读回。握手依据已有clock/receipt，没有以追加native getter或scene sync轮询制造当前状态。请求最早binding快照为c1/c1658，完成为c1658/c3194，源边界差1657/1536；最后admission为c1646/c3182，至完成各12区间。这些是compact decision source差，不能写成局部wall/outer或普通request计时器的实测duration。

本次真实覆盖两轮同块双C、两机同时继续下一个任务，没有单C而peer继续整任务或idle维护的真实样本，也没有人为冲突proposal。相关异步Camera/peer/idle/单次消费关系的CPU证据明确列于下文，不能写成真实native故障注入。

## 四份artifact与完成关联

以下均属于 App2 自己的输出。现有 artifact 路径接口把绝对run-instance字符串编码进子目录，形成 `attempt_02/Project/IsaacLab_HARL/logs/...` 嵌套；已核对仍在本次attempt内，没有写入旧组。保留实际位置，不移动或改名。

| robot / task / claim | authority receipt | PNG | metadata |
|---|---:|---|---|
| r0 / t0 / 0 | 138 | [PNG](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02_e0_r0_t0_claim0_capture/camera_rgba.png) | [metadata](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02_e0_r0_t0_claim0_capture/metadata.json) |
| r1 / t2 / 0 | 138 | [PNG](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02_e0_r1_t2_claim0_capture/camera_rgba.png) | [metadata](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02_e0_r1_t2_claim0_capture/metadata.json) |
| r0 / t1 / 1 | 266 | [PNG](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02_e0_r0_t1_claim1_capture/camera_rgba.png) | [metadata](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02_e0_r0_t1_claim1_capture/metadata.json) |
| r1 / t3 / 1 | 266 | [PNG](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02_e0_r1_t3_claim1_capture/camera_rgba.png) | [metadata](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02_e0_r1_t3_claim1_capture/metadata.json) |

[四文件独立核对](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/artifact_files_audit_01.json)使用现有PIL verify/load及字节哈希：全部RGBA 640×480、每图1228800 decoded bytes，record与result、robot/task/claim/goal/capture/receipt对应。没有新增非黑或视觉质量门；截图内容不在本轮接受范围中。

四套路径、binding与metadata独立，但保存的四个PNG文件SHA彼此相同，四个decoded RGBA SHA也彼此相同。本轮fresh frame成立依据原请求源窗口与采集规则；不据文件数量声称图像内容有差异或视觉质量已通过，也不新增非黑图像门。

## 独立增量复核与关闭

App2 raw 的唯一完整复核：472694行、1878753992字节，SHA256 `04ba35fcb7595d119f8862a9984958b7ada9e0ade83d947d090545ebd72706f2`；`raw_decodes_this_call=1`。流式遍历268.844s，监督总postprocess270.719s。每256行与起止采样RSS：初始433618944B、采样峰466276352B、增长32657408B；OS process peak_wset477843456B。transport最多1个完整live row，最大编码行5781761B、269个prefix checkpoints；sink保留少量状态/投影，**不宣称严格常量内存或OS峰值全由review独占造成**。native、physics、business、handoff、seal与全部监督checks通过。

core观察由原role-aware监督者生成并持久保存。本轮复用已接好的M2 private-cleanup候选识别，不把历史已有修复冒充新增观察器。App1真实core观察44.703s（closing后6.703s）；App2真实core观察1771.172s（closing后7.672s）。它们是持有handle的观察时刻，精确OS时刻UNKNOWN。App2 held launcher PID3380也实际观察exit0；2044.6057515s为含CPU后处理的launcher经过时间，与owned账本分列。

App2原始entry状态仍为 `PROBE_FINISHED_PENDING_CLOSEOUT`，它在监督收口前封存，不回写为新状态；最终分类由独立review及supervisor共同给出。entry中 `failures/secondary_failures/native_errors=[]`，sim.stop请求、返回和STOPPED事件均成立，private source exit为RETURNED，subscriptions/source views/tensor API释放已记录；沿原 `IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF` 合同，原on_shutdown未调用、fabric restore未运行。`app_close_started=true`，但 **`app_close_returned=NOT_OBSERVED`**，不由40个exit0改成已观察返回。原资源判据接受实际core自然退出；该资源通过与尾部返回未知同时保留。

旧组2/2、223.438s、40 exit0但缺core观察造成的资源FAIL/UNKNOWN均保持。旧187398918B raw已接受的失败前缀缓存直接复用，未再次完整decode或hash；更早约1GB raw未读/未hash。当前App1自动单遍346行2379673B，另按已有seq299 byte offset定向读取至文件尾1407268B，仅保留seq299…345的47条投影（读取还含未投影seq346的1794B），只为定位c2规划/写盘仍在执行；不是第二次全流复核。该窄投影未划分compile/JSON/fsync独占耗时。CPU synthetic producer14曾两次明确小流对照，不冒充真实App或历史raw。

## 本轮实现、失败保留及CPU

## 旧缺口与历史解释边界

旧执行版本只在观察到已有 callback owner 时等待 `_camera_owner_idle`。若 callback 尚未进入，owner 看起来空闲，`_wait_for_original_owner` 可以直接返回；随后 `_idle_stamp` 因 native clock 与 `_current` 不一致而返回 None，外层仍可调用下一次原 `app.update()`。单独的 Event、owner 空闲或上一个 sample 均不能证明当前真实 native boundary 已完成 source、durable exit 和必要主线程服务。

旧缓存中，c362 callback exit 与 c363 physics pre 是相邻 journal 事件，中间没有 owner wait、block 30 complete 或 same-boundary handoff；c363 的等待发生在首错和 stop 之后。已能排除“c362 有一条记录下来的等待超时却被忽略”的具体解释。但旧日志没有每个 outer enter/return、outer 对应 native 区间和所有 main-return 原因，不能唯一判断旧失败是 callback 尚未进入时的早退、同一 native 批次多推进，还是其他未记录的主线程返回窗口。CPU 可控交织验证修复的判别能力，不反向证明旧 App 恰好执行了该模型。

## 实际等待依赖

| 实际环节 | 支持的依赖关系 | 不可扩大为的结论 |
|---|---|---|
| 原 `SimulationApp.update()` | installed wrapper 直接调用 `_app.update()`，返回后项目主线程处理当前边界。 | 一个 application frame 不保证恰好一个 physics interval；Python wrapper 没有 callback join。 |
| native pre/post | 原 public subscriptions 标记实际开始/完成；实际计数先记录，再作越界检查。 | 最新 sample 不是 native 当前目标的替代物；没有观测到新 pre/post 不等于 native 队列已被证明清空。 |
| installed `AsyncDemoBase` | `_on_physics_step` 直接进行 tensor-ready 检查并调用原 `on_physics_step`；源码明确允许异步跨线程。 | installed Python 源码未保证尚未进入的 callback 必定在下一次 main update 之外自行完成。 |
| 原 callback | source/readback、几何、反馈和必要控制处理结束后，先写 durable exit，再释放 owner/lock/busy；退出事件原本仍带 `release_pending`。 | durable exit 本身不能替代实际释放；失败通知也不能替代释放。 |
| 当前 main service | 只在当前真实 source、对应 callback exit 和实际 owner 释放全部成立后执行；D12 满块时必须 finish/finalize 并取得下一合法 Ak。 | 不要求未来帧、未来 OFF 机会、未到期目标反馈或另一台机器完成整个任务之后才准许下一次推进。 |
| 当前首轮规划 | fresh c2 源和 receipt 完成后，首次 route 编译及大证据记录放到已有同 c2 主线程服务；没有需要泵送的 Kit/main queue 调用。 | 不能由此保证其他 callback 工作总能在 1 秒内结束，也不能声称已经证明 native 内部调度活性。 |

installed 源码定位和哈希核对见 [依赖审计](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/current_boundary_dependency_audit.md)；本轮 App 1 的具体定位见 [c2 dispatch 诊断](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/attempt01_independent_c2_dispatch_diagnosis.md)。

## 最终唯一交接方案

外层保留唯一原 `app.update()` 调用点。每个 outer 先记录 native 起点，返回后按真实 pre/post 重新确定目标。放行链为：当前 native boundary → 对应原 callback/source → 原子绑定的 durable exit → owner 实际释放 → 当前必要 main service → 必要时完成 D12、交付及下一合法 Ak → 允许下一次既定 update。Condition 只负责唤醒，放行重新核对整个关系，不以 Event 状态作结论。

`TrackedDurableJournal.write(..., return_prefix=True)` 在原 writer 锁内返回该行的真实 prefix receipt，默认 `write()` 返回序号的行为保持不变。callback exit 使用这份原子 receipt，避免 main 的 outer marker 夹入后把较新的 prefix 误称为 exit 自身。最终版本进一步让 `emit/event` 返回该局部 receipt，`source_ref`、acceleration reference 和 first-admission reference 使用各自事件的实际序号，避免把随后插入的主线程 marker 当作 sample 引用。独立 sink 依据原始事件、序号、字节边界和增量 SHA 校验这些关系，不导入执行端 readiness 谓词。

零 physics 与已有真实工作分开处理。最初没有真实 native boundary 时不等待不存在的 callback；若 returned c0 后观察到实际 pre，则转入该真实目标的等待。已有 source 且本 outer 没有新增 physics 时，可在同一 native boundary 复用已经认证的 release，但主线程 Camera 机会只按新的 outer 服务一次。同步在主线程完成的 callback 自然返回，不等待自身退出。一次 outer 发生多个实际区间、主线程服务期间 native 边界变化或未经准入的额外推进均保留真实计数并失败，不截断、不取最后一个 source 掩盖中间区间、不补签 Ak。

失败、poison、external stop 或 terminal 关闭继续路径。若失败通知先到而原 owner 尚未释放，收口仅使用同一个已经起算的单调时钟 deadline 的剩余额度等待释放，不另开 1 秒。到期仍未释放时，Camera release 明确记录 `NOT_EXECUTED_OWNER_NOT_RELEASED`，不并发 pause/detach/destroy。terminal 不等待不存在的下一 Ak；失败关闭之后，同一旧 outer 后到的真实 exit/release 仍可作为失败收口证据，但不能重新放行 update。只记录 blocked 而没有原 failure/seal 佐证，不足以独立认证停止前缀。

首轮 dispatch 的调整只改变执行位置：callback 已完成 c2 两机源检查、共同几何和 receipt 后设置 `_waiting_main`，正常退出；原 `after_outer_update → same_boundary_owner → _dispatch` 用原 c1/c2 样本、既有 Ak、原 planner/准入数学及目标序列在同 c2 完成首次规划和首目标。business origin 仍为 c2，首个消费反馈仍为 c3，D12 仍收齐 12 个区间。same-boundary main owner 的 body 抛错时也先记录真实异常 exit，再由原 finally 释放；保留原异常与已返回的前一机器人写入，不能因漏 exit 把合法失败前缀误作没有释放。删除该 exit 的负例仍须被原 reviewer 拒绝。

## Watchdog 与不变预算

有限 watchdog 是当前异步依赖不具备源码级活性保证时的停止边界，不是用等待时间证明成功，也不是为满块多加一个 interval 的许可。callback owner 等待仍以原 1 秒为上限，并进一步受剩余 PLAY、request、Camera 初始化、capture/OFF 和 completion-tail 预算约束。首次规划移出 callback-release 等待之后，CPU 规划、序列化和持久写入仍计入原 task、PLAY 与进程树 wall budgets，没有暂停计时或改变起点。

| 冻结约束 | 保持值 |
|---|---|
| 新组 App / owned tree | 最多 2 次；单次 4500 s；累计 9000 s；没有第三次 |
| constructor / stage / closeout | 180 s / 120 s / 60 s；stage 最多 120 updates |
| PLAY | 最多 4000 s、6800 原 outer updates；单次 PLAY generation |
| 物理与 source | 原 120 Hz；init ≤4、measurement ≤5676、drain ≤4、总 physics ≤5684；共同 source/scene sync ≤5680，两机 source 份额 ≤11360 |
| 业务块 | 固定 D12；business transitions ≤473；无 final1 或可变块长 |
| 执行预算 | 每机器人 arm command/feedback/setter 每种 ≤4653；carrier 每机器人 ≤1945；首段 ≤1042、续段 ≤903 |
| 请求 wall budget | 第一次请求 1800 s，第二次 2100 s；原 positioning、hold、OFF 和 completion-tail 上限保持 |
| Camera | 原两套独立产品；初始化 60 s/240 updates；capture 60 s、OFF 30 s、completion tail 10 s；每请求 post-positioning ≤1200 outer；四份 RGBA 的总预算 4915200 bytes |
| 禁止新增的推进 | lab reset 0；显式 simulate/fetch/render 0；不递归 update，不暂停重 PLAY，不改 dt/substeps |

数值来源为已冻结 `attempt_02/preflight.json.limits`；这是授权上限表，**不是 App 2 的已发生计数**。

## CPU 证据的精确版本矩阵

每一行只表示该文件绑定的源码版本。重叠方法不相加；较早 38-boundary 结果不得改写为最新源码重跑。所有 CPU 行均为无 App、无 native operations 的软件或明确 synthetic plant/ports 证据。

| 阶段与结果文件 | methods / subtests | 源码关系与可支持结论 |
|---|---:|---|
| App 1 冻结前 `cpu_finalhandoff02.json` | 10 / 4 PASS | runtime `655f30e7f772…`；当时原外层、owner 等待、zero/late/multi-native、故障/poison、38 boundaries/3 D12、控制与摘要检查。 |
| App 1 冻结前 `cpu_sup04.json` | 12 / 33 PASS | supervision `1cf42be86788…`；ledger、关闭和 once-only review 的当时版本。 |
| App 1 冻结前 `cpu_offline03.json` | 10 / 25 PASS | 独立进程 import barrier；无 `cpu_support`、无 task namespace；whole import、nearest leaf 与小流负例。 |
| 冻结候选共用 `cpu_lazy01.json` | 1 / 2 PASS | 原 sleep-off session attribute 精确恢复及 pre-PLAY 只读检查；该已绑定叶子证据由 App 2 preflight 继续引用。 |
| 首次 dispatch 移动后 `cpu_firstdispatch02.json` | 7 / 0 PASS | runtime `1c8361454e9d…`；真实 compiler 在 c2 release 后的原 main owner 执行，首目标 c2、反馈 c3，并有当时版本的 38 boundaries/3 D12。 |
| 异常 main-owner exit 修复后 `cpu_firstdispatchreview02.json` | 6 / 5 PASS | runtime `fa894a562702…`；当时版本 38 boundaries/3 D12、两机各 37 个 setter return；原 whole reviewer 接受真实执行入口生成的失败前缀，且拒绝五类篡改，包括删除 handoff exit。 |
| 当前 atomic source reference 版 `cpu_sourcereference01.json` | 6 / 5 PASS | runtime `fc5313c0b8a9…`；强制 sample 写入后、原子 receipt 返回前插入 main marker，两个 source refs 仍指向各自真实 sample；同时复核 c2 首次规划、异常前缀/负例、首 arm phase 与摘要。**当前这 6 方法没有重新跑 38 boundaries/3 D12。** |
| App 2 当前监督 `cpu_suprecover01.json` | 14 / 44 PASS | supervision `13c5b3ccf006…`；精确 App 1 恢复资格分类和篡改反例、ledger/closeout/review 检查。 |
| App 2 当前独立进口 `cpu_offlinerecover01.json` | 10 / 25 PASS | 当前监督和独立 review 绑定；仍无 task namespace、`cpu_support` 或 native imports。 |

上述几版共同 helper SHA 为 `0212f480df9e61d13fd30ef3bdac03bdcf3e8739505a3aae7c847ec67ffc10b7`；当前 handoff review SHA 为 `908bf762281e23690dc2d9b2214269a54ca5535197369596c119b1aec734e473`。完整路径哈希以各 CPU JSON 和两次 preflight 为准。版本差异说明已分别写入 [旧握手覆盖](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/cpu_handoff_coverage02.json)、[首次 dispatch/异常退出覆盖](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/cpu_first_dispatch_review_coverage.json) 和 [当前 atomic source reference 覆盖](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/cpu_source_reference_coverage.json)。

新 synthetic producer14 的独立进程复核保留：14 boundaries/1 D12 的握手前缀可验证，actual whole entry 因缺 terminal seal 正确保持 incomplete。它是生产/消费 schema 的 synthetic 对照，不是完整任务或物理运行证据；首次 source-hash 枚举碰到 torch 虚拟 `_ops.py` 的 setup error 发生在任何 raw decode 前，修复与原错误文件均保留。

## 预检 FAIL 全部保留

| 保存文件 | 当时失败与处理边界 |
|---|---|
| `cpu_handoffinitial.json` | synthetic fixture 缺少 `get_dof_position_targets` 计数入口，产生 KeyError；修复 fixture 后另存 `cpu_handoffinitialfix.json`，不改原 FAIL。 |
| `cpu_handoffedges.json` | Camera future-data/OFF 测试出现 `CLOSE_TIMEOUT`，且源码在运行中变化；不能作为冻结版本通过证据。 |
| `cpu_handofffailureports.json` | 方法没有 assertion failure，但 source hashes 在运行中变化，整体正确标为 FAIL；不能据方法表面通过忽略版本绑定。 |
| `cpu_offline02.json` | 独立 sink 对 stop-only→blocked→原 exit/release→后续 seal 的合法失败收口过严，仍强求不存在的 main service；仅修正该已佐证停止分支，`cpu_offline03.json` 另存通过。 |
| `cpu_firstdispatch01.json` | 新 Q 把 carrier target 的 `[step,time]` clock 错当 dict，产生 TypeError；修正断言后另存 `cpu_firstdispatch02.json`。 |
| `cpu_firstdispatchreview01.json` | 真正暴露生产端异常 same-boundary body 路径漏写 `m2_handoff_exit`；原 reviewer 正确拒绝。修 producer 的异常 exit 证据，不放宽 reviewer；另存 review02 及“删除 exit 仍拒绝”负例。 |
| `synthetic_producer14/independent_review_setup_error01.json` | 新独立脚本对虚拟模块路径做 hash 导致 setup failure，尚未读 raw；按已有 runner 的 `is_file` 规则修复，另存独立结果。 |

其他较早 PASS（含 22-method broader handoff、root/arm/source/dispatcher 预检）仅作为其自身源码版本的历史覆盖，不叠加到上述当前方法数量。原失败文件及其时间、源码哈希、断言/异常内容保留。

## 唯一一次工程恢复的具体依据

App 1 原结论保持 `MILESTONE_STOP`、supervisor exit 1、独立 review `verified=false/complete=false`，`Original exit guard rejected` 和 secondary native subscription-change error 均未改写；不声称该 App native-clean 或物理通过。分类器保存原始 `physical_stop=STOP_UNCONFIRMED`，也不以之后的工程分析替代这一历史字段。

重新分类只绑定以下同一次已封存事件：exact candidate/attempt 1；首错为 c2 `M2_HANDOFF_NOT_ESTABLISHED` 当前 callback-release timeout；仅两个初始化 native boundaries，尚无 carrier target、业务 interval、D12 或任务完成；c1 已完成一次主服务/permission；c2 源和 receipt 已返回，而 timeout/blocked/Camera_NOT_EXEC 之后两机 route admission/完整 route 记录仍继续完成。代码对应 `_dispatch` 在建立 business origin 和目标写入前串行完成两机 `_begin_route`，该段是本地 CPU 规划与同步证据写入，没有等待下一次 main update 的 API 依赖。事件排序支持位置调整，不能把它包装成已经测得 compile/JSON/fsync 各自独占耗时。

允许的修复仅为把首次规划/证据/首目标接入已有同 c2 main service，并补齐这一真实 main body 异常的退出证据及跨线程原子 source reference。original source/Ak/目标数学/物理合同、1 秒上限和完整四任务目标不变。精确分类还检查实际 core exit 观测、held process exit 与资源关闭记录、已收费 ledger、cache/entry 绑定、执行源码归档及原 secondary native error；它不是将任意 timeout 自动改判为可重试。

[保存的重分类记录](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/attempt01_handoff_timeout_reclassification_01.json) 绑定 App 1 result/supervisor/end/preflight/cache、唯一窄范围投影、ledger、process roles 和旧监督源码 SHA。原 App 1 已收费；App 2 使用剩余的唯一工程恢复名额。其 recovery preflight 明确：任何新的真实 boundary/source/owner/admission/physical/business/Camera 失败仍 STOP，不存在第三次尝试。新 classifier 和 builder 不修改历史 verdict，旧已耗尽组也不借此获得新额度。



## 方法与版本约定

- `H` = `test_cr12_multi_robot_handoff.MultiRobotHandoffTests`。
- `S` = `test_cr12_multi_robot_source_ref_handoff.MultiRobotSourceReferenceHandoffTests`。
- `R` = `test_cr12_multi_robot_review.MultiRobotReviewTests`。
- `I` = `test_cr12_multi_robot_handoff_review.TestHandoffReview`，仅独立合成流判别，不冒充执行入口测试。
- **V0**：`cpu_finalhandoff01.json`，22 methods/2 subtests；runtime `56680fb4e215…`、helper `e657ea01fa8c…`，较早广覆盖版本。
- **V1**：`cpu_finalhandoff02.json`，10/4；runtime `655f30e7f772…`、helper `0212f480df9e…`，App 1 最终握手冻结版本。
- **V2**：`cpu_firstdispatchreview02.json`，6/5；runtime `fa894a562702…`，首次 dispatch 主线程化并补齐异常 handoff exit 后的版本。
- **V3**：`cpu_sourcereference01.json`，6/5；runtime `fc5313c0b8a9…`，App 2 当前 atomic source-reference 版本；helper 仍为 `0212f480df9e…`。
- **I3**：`cpu_offlinerecover01.json`，10/25；当前独立进程 reviewer/import 检查，handoff review `908bf762281e…`。无 `cpu_support`、无 task namespace/native import。

完整 SHA、选择列表和逐方法结果分别保存在同名 JSON/TXT；下表方法前缀按上述定义展开，即为精确 `unittest` 名称。

## 受控交错 → 方法 → 证据/版本

| 受控交错与观察范围 | 精确方法 | 保存证据 / 版本 |
|---|---|---|
| c14 晚到 callback；c26 durable exit 写入后延迟返回；c38 release 发布延迟；旧 Event、错 callback outer、重复 wake；每次块末服务/下一 Ak 先于继续 | `H.test_actual_three_D12_delayed_callback_exit_and_release` | [cpu_finalhandoff02.json](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/cpu_finalhandoff02.json) V1；[cpu_firstdispatchreview02.json](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/cpu_firstdispatchreview02.json) V2。V2 为 38 boundaries、36 business intervals、3 D12、每机 37 setter returns。**V3 未重新运行这 38 边界。** |
| 无新 physics、同 native boundary 复用 release；同步 main callback；重复 finish/main service 不重复副作用 | `H.test_zero_physics_then_same_thread_and_repeat_service` | V1 |
| 原 update 返回 c0 后才观察到 pre/post，不能按旧 empty 判断跳过当前 callback | `H.test_zero_native_return_late_native_boundary_requires_current_callback` | V1 |
| failure wake 先于 owner 退出；同 deadline 内释放与 deadline 到期两分支；未退出时 Camera release 调用数为零 | `H.test_failure_wakeup_waits_owner_release_or_skips_unsafe_camera_close` | V1 |
| 当前 callback getter 抛错；无 callback 的有界 timeout；external stop；不以额外 update 解锁 | `H.test_current_callback_exception_wakes_and_blocks_next_update`；`H.test_missing_callback_timeout_and_external_stop_are_bounded` | V1 |
| 原 durable writer append 故障/poison；保留最后 durable prefix，禁止伪造 seal 或后续推进 | `H.test_poisoned_actual_durable_writer_blocks_and_cannot_certify_success` | V1 |
| 一个 outer 内额外真实标记；已发生计数不回滚，无后续 setter/update | `H.test_extra_native_interval_rejected_without_counter_rollback` | V1 |
| 原 `after_outer_update` 因暂缺 `_current` 尚不能服务；恢复该 source 后同 outer 完成；不换成 fake `_idle_stamp` | `H.test_main_temporarily_unserviceable_then_original_same_outer_retries` | V0，历史版本覆盖，不列为 V3 新跑 |
| 原 archived outer 失败模型跳过满块服务；已 finalize 但下一 Ak 尚未建立仍禁止继续 | `H.test_actual_archived_old_entry_can_skip_current_block_service`；`H.test_finalized_current_block_without_next_Ak_cannot_advance` | V0；前者仅证明该可控失败模型可出现，不还原旧 App 真正交织 |
| Camera WAITING_DATA 和 CAPTURE_CLOSING 需要未来机会时仍允许合法推进；peer 继续且不伪造 C | `H.test_real_camera_waiting_future_frame_and_OFF_opportunities_allow_progress` | V0；使用原 Camera/authority 逻辑、显式 synthetic positioned/image ports |
| main Camera 初始化部分失败不得重放；两 robot source clock 不同不得部分 dispatch | `H.test_partial_camera_initialization_failure_cannot_replay_service`；`H.test_wrong_robot_source_clock_fails_without_partial_dispatch` | V0 |
| 补充验证双 C、交付、续接、idle、terminal 后不再 update | `H.test_supplemental_actual_outer_dual_C_and_terminal_no_next_update` | V0；显式 synthetic completed-session/control ports，只作业务接线补充，不能当真实 arm/物理完成 |
| 首次 compiler 在 c2 原 callback release 后的 main SAME_BOUNDARY_HANDOFF 执行；首目标 c2、首次消费 c3 | `H.test_first_route_compilation_follows_c2_release_on_original_main` | V2 与 V3 均通过；当前以 [cpu_sourcereference01.json](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/cpu_sourcereference01.json) V3 为准 |
| worker 已写 sample，但原子 receipt 返回前 main 插入 outer_return/wait_begin；source refs 仍指向真实 sample | `S.test_sample_reference_survives_main_markers_before_emit_returns` | V3；当前针对 source-reference 差异的真实生产入口线程交错 |
| 同 c2 main dispatch 的 peer setter 抛错，保留先前返回写入及原异常；真实异常 handoff exit 可独立复核；删 exit 仍拒绝 | `R.test_single_pass_all_semantics_preserve_failed_physical_prefix`；`R.test_owner_counter_and_claim_order_tampering_rejected` | V2 与 V3；当前 V3。原 physical/numeric/business/handoff reviewer 均参与，五种篡改不放宽守卫 |
| 缺整类握手/缺单项关系、stale release、错 epoch、伪 prefix、提前 permit、多余区间、晚到失败 exit/release、stop 后 seal | `I.test_missing_entire_schema_and_each_required_relation_are_rejected`；`I.test_stale_release_forged_prefix_wrong_outer_and_counter_claims`；`I.test_extra_native_interval_and_thirteenth_before_finalize_rejected`；`I.test_original_exit_can_finish_after_failure_block_or_stop_then_seal` | [cpu_offlinerecover01.json](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/cpu_offlinerecover01.json) I3；独立 short-stream 负例，不是 native 运行交错 |

这些表项不等价于所有可能线程调度已经覆盖。没有直接构造实际 Isaac native 线程、GPU、真实 render-product 故障或物理机器人故障；CPU 通过只支持所列软件关系、故障保持和有限等待判别。真实运行的对应关系、全程 D12 和任务完成见本报告前部的 App 2 分层结果；这些结论不依靠 CPU synthetic 完成输入。



## 关键源码与实际命令

| 当前修改点 | 文件 / 入口 |
|---|---|
| 原外层唯一推进接入 | [run_cr12_carrier_transfer.py](../../../../../../../../scripts/environments/run_cr12_carrier_transfer.py)，M2分支调用 `advance_original_outer_update`，其他profile仍保留原入口 |
| 当前边界握手及有限失败收口 | [_cr12_multi_robot_handoff.py](../../../../../../../../scripts/environments/_cr12_multi_robot_handoff.py)，`CurrentBoundaryHandoff.begin/finish` |
| callback release、c2 main首次规划、异常handoff exit及局部source refs | [_cr12_multi_robot_runtime.py](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)，`run_legacy`、`same_boundary_owner`、`after_outer_update` |
| writer锁内原子prefix receipt | [_cr12_compact_evidence.py](../../../../../../../../scripts/environments/_cr12_compact_evidence.py)，`TrackedDurableJournal.write(return_prefix=True)` |
| 独立逐事件握手复核与原增量sink | [handoff reviewer](../../../../../../../../scripts/environments/_cr12_multi_robot_handoff_review.py)、[stream](../../../../../../../../scripts/environments/_cr12_multi_robot_stream.py)、[review entry](../../../../../../../../scripts/environments/_cr12_multi_robot_review.py) |
| 新独立run group与精确工程恢复补充 | [run group](../../../../../../../../scripts/environments/_cr12_two_task_run_group.py)、[M2 supervision](../../../../../../../../scripts/environments/_cr12_multi_robot_supervision.py) |
| 实际core观察复用 | [role-aware closeout](../../../../../../../../scripts/environments/_cr12_role_aware_closeout.py)，`core_normal_exit_observed`，没有放宽自然退出判据 |

工作目录固定 `E:\Project\IsaacLab_HARL`，解释器固定 `C:\isaacenvs\isaac45_harl\python.exe`。原profile、case `TASK_STATION_PLANAR_MOTION`、tensor CPU、D3D12、`--enable_cameras --info --mobile-startup-diagnostics`。完整子进程argv及attempt私有配置参数保存在 [App2 command.json](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/command.json)；实际隐藏窗口启动脚本为 [held launcher](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/launch_owned_attempt.ps1)，其原两次调用参数为 `-Attempt 1`、`-Attempt 2`，没有第三次。

脚本内部实际监督命令（两个编号分别只执行一次；以下为历史记录，**不是现在重跑指令**）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_multi_robot_baseline.py --run-group E:/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_m2_handoff_recovery --attempt 1
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_multi_robot_baseline.py --run-group E:/Project/IsaacLab_HARL/logs/scan_assignment/20261030_cr12_m2_handoff_recovery --attempt 2
```

当前atomic source-reference定向CPU的实际选择：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/run_cpu.py sourcereference01 test_cr12_multi_robot_source_ref_handoff.MultiRobotSourceReferenceHandoffTests test_cr12_multi_robot_handoff.MultiRobotHandoffTests.test_first_route_compilation_follows_c2_release_on_original_main test_cr12_multi_robot_review.MultiRobotReviewTests test_cr12_multi_robot_control.MultiRobotControlTests.test_first_prediction_uses_published_session_and_two_preparations_do_not_write test_cr12_multi_robot_dispatcher.MultiRobotDispatcherTests.test_summary_projects_actual_bridge_count_to_original_entry_consumer
```

其余CPU完整方法选择存于各CPU JSON的 `selected_tests`；普通runner为 `run_cpu.py <label> <selected_tests...>`，独立进口用 `run_offline_import_cpu.py`，原方法数量按版本表，不累加。实际prepared输入先经过无App检查；App1 input SHA为 `6c9f20670315531d25bd58e2245521dda752b72fcfdf00af5d0a287a678ffc4f`，App2为 `8e24eab7af54096def7817f4346c5fff8dddc236e32a865e672c587152b90eb1`。App2输入绑定163直接文件、22 installed源和30资产及8条CPU引用；25个相关E/Q当前文件另与冻结版本逐一一致，见artifact核对文件。

## 保护、辅助证据与交接

只局部新增本报告、TASK_PROGRESS前缀和REPORT_INDEX当前主题导航。原TASK_PROGRESS全文先做 [字节一致归档](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202610/20261030/TASK_PROGRESS_ARCHIVE_BEFORE_CR12_M2_HANDOFF_RECOVERY_20261030.md)，旧正文继续作为当前文件完整suffix保留。最终 [保护核对](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/protection_after_final01.json)按任务起点425项已盘点直接输入、历史raw stat-only、HEAD/index及Git状态判别授权差异；这是定向保护，不是全仓字节审计。不得把“已接受前置”或本轮自动复核扩张为用户/GPT已签收。

| 结论 / 检查 | 辅助位置 | 关键字段 / 限制 |
|---|---|---|
| 授权、原型/历史失败界线 | [原固定M2运行报告](CR12_FIXED_SCALE_MULTI_ROBOT_BASELINE_INTEGRATION_RUNTIME_REPORT.md)、[固定M2设计](../20261029/CR12_FIXED_SCALE_MULTI_ROBOT_BASELINE_INTEGRATION_PLAN.md) | 旧失败及旧额度不改写 |
| 本轮两attempt及费用 | [新独立账本](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/app_ledger.jsonl)、[App1事实](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/attempt01_closed_facts_01.json)、[App2事实](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/attempt02_closed_facts_01.json) | reserved/process_created/completed；实际计费先于review |
| App1精确恢复依据 | [重分类补充](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/attempt01_handoff_timeout_reclassification_01.json)、[一次定向事件窗](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/attempt01_targeted_dispatch_window.json)、[执行源码归档](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/attempt01_source_archive/executed_source_manifest.json) | 原STOP与secondary保留；17条件限定唯一剩余槽 |
| App2实际输入与启动 | [input02](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/preflight_input_02.json)、[prepared检查](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/prepared_preapp_02.json)、[实际冻结preflight](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/preflight.json) | 保留diagnostic_environment禁令；无免费App |
| 完整raw独立复核 | [一次遍历预留](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/m2_independent_review_started.json)、[全流cache](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/m2_independent_review.json)、[review结果](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/review_result.json) | raw原地保留；本报告不再完整读取 |
| 原进程退出及资源 | [attempt_end](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/attempt_end.json)、[role观察](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/process_roles.jsonl)、[held退出](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/process_identity_observations.jsonl)、[资源裁决](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/attempt_02/supervisor_result.json) | 观察时刻与OS时刻不同；PHYSICAL_STOP仍UNKNOWN类 |
| artifact与当前E/Q绑定 | [artifact核对](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/artifact_files_audit_01.json) | PNG/decoded bytes与metadata；不判视觉质量 |
| 局部预算 / 第30块 / 连续controller | [运行小投影](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/attempt02_runtime_details_01.json) | 来源为封存compact/cache，缺失duration明示UNKNOWN |
| 当前CPU关系 | [source-ref覆盖](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/cpu_source_reference_coverage.json)、[当前6方法](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/cpu_sourcereference01.json)、[当前监督14方法](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/cpu_suprecover01.json)、[独立进口10方法](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/cpu_offlinerecover01.json) | 不累加重叠方法，不将旧38边界写成当前重跑 |
| 保护 | [任务起点](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/baseline.json)、[结束保护](../../../../../../../../logs/scan_assignment/20261030_cr12_m2_handoff_recovery/repro/protection_after_final01.json) | 旧raw只stat；资产/installed/用户配置/旧报告/账本保持，HEAD/index无写 |

`logs/`及部分运行材料受现有ignore规则影响，仅本机当前工作区可取；本轮未stage/commit或外发，也不暗示fresh checkout包含全部证据。生产/Q文件仍处于原dirty工作区上的局部修改，保护检查保留无关dirty。

本轮完成当前边界交接修复、关键CPU、fresh完整M2/N4与独立复核及资源收口，停在本报告交接。下一步是用户/GPT审阅本次实现和证据；本报告不批准第五任务、第三机器人、下一physics episode、训练/checkpoint、任意规模或长期可靠性实验。旧M1接受范围、Phase B边界和历史PHYSICAL_STOP标签均保持。

