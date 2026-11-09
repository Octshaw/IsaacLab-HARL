# CR12 固定规模多机器人 baseline 接入：实施与有界运行报告

日期：2026-10-30（Asia/Shanghai）。**完整 E1/M2/N4 闭环未建立；本次真实失败前缀经独立增量复核成立。新增实现、修复和结果待用户/GPT审阅，不自行标 REVIEW PASS。**

前轮 [M2设计](../20261029/CR12_FIXED_SCALE_MULTI_ROBOT_BASELINE_INTEGRATION_PLAN.md) 已获本轮指令限定接受；本轮明确授权实施、CPU及正常一次＋最多一次工程恢复。已用 **2/2 个 owned 尝试槽、223.438/9000秒**；第1次在 App 构造前失败仍计槽，第2次完成双机真实移动前缀后在 c363 停止。不会追加第三 App。run group沿本轮已存在的20261029目录，报告按执行日期归入20261030，未迁移历史产物。

## 开头十项回答

1. **接通接口**：正式 `dual_m2n4`、原 nearest/I1/I2/resolver/claim、共享 domain/authority/Ak/D12、统一双 slot dispatcher、独立Camera及完成guard、同controller运输/idle权限与独立增量reviewer已接线。运行后另修复摘要兼容字段、离线solver导入和M2私有closeout识别；这些修正未重新运行App。
2. **实际映射**：一个Stage/PLAY/NumPy SimulationView；两个不同articulation与carrier child、各count=1/local row0；16个contact views、两份参数准入及362次共同sync/724个本机份额已独立核验。不能由此推断任意规模支持。
3. **实际提案**：c1两个decision-valid行合法候选分别{0,1}/{2,3}；原欧氏距离nearest选[0,2]，resolver/effective同为[0,2]，一次批量claim、两binding先于c2首carrier写入。后续忙碌行不重新调用nearest，继续原owned task。
4. **重叠/异步**：两机共同ROUTE消费c3–c362，共360区间，窗口交集约3.000000156秒仿真时间；两侧计数一致。尚无任务完成，不能声称观察到异步完成、多C或idle；这些仅有CPU合成覆盖。
5. **逐任务边界**：task0/task2各编译903目标＋首次120观察，实际仅提交/消费360目标；task1/task3未claim。到站、定位、capture、业务OFF、C边界全部未发生。
6. **idle**：参考定义为进入idle前最后一次成功双目标提交、精确读回且取得下一实际反馈的q_cmd独立副本，只锁存一次；后续仍调用原integrator.propose。真实本次未接管arm/进入idle；CPU首输出与actual/previous/端口target差值见后表，未宣称首命令不变。
7. **Camera隔离**：实际两个独立product初始化OFF并各绑定一个请求，最终各release一次；ON、fresh RGBA、业务OFF、receipt/逐请求退役均0。产品存在和release成功不替代采集证据。
8. **四C/ACK**：均未成立。29次authority finalize的完成集合都为空；无completion receipt/delivery/retirement或terminal ACK。authority结果编号1–29不是29个完成receipt。
9. **复核与失败**：原自动review在任务包导入阶段失败，未打开raw；修复后首次完整增量遍历42,234行/187,398,918字节，77.89秒，verified=true、complete=false、errors=[]。RSS采样增长12.988 MiB，OS峰值391.895 MiB。原首错、摘要KeyError、自动review错误及CPU失败全部保留。
10. **预算/产物/关闭**：第2次363个physics、362个source、两机各360carrier、29个已finalize D12，四份图像产物均未创建。第2次40个held身份exit0、force/残留0；原监督exit1、core退出时刻证据缺口、资源合同未通过及STOP_UNCONFIRMED分别保留。

## 十五个独立状态层

| 层 | 本轮状态 | 直接结论与限制 |
| --- | --- | --- |
| SHARED_SCENE_AND_NATIVE_MAPPING | PASS（当前固定场景） | 双namespace/精确view/参数/同步/16contact views独立重算成立 |
| NEAREST_PROPOSAL_AND_RESOLUTION | PASS（首claim及忙碌续行） | 一次真实nearest，30个OPEN记录；无共享竞争实测 |
| CLAIM_BEFORE_CONTROL | PASS（两首任务） | c1正式claim/binding，c2首次任务目标写入；不追认claim |
| COMMON_D12_EXECUTION | PREFIX_VERIFIED / 全链失败 | 29个finalize/348区间；第30块12个区间已收集但未finalize；c363拒绝 |
| PER_ROBOT_CONTROL_AND_CONTINUATION | ROUTE_PREFIX_ONLY | 两机各360目标真实消费；arm/第二路线/任务接续未运行 |
| CROSS_ROBOT_GEOMETRY_AND_CONTACT | PREFIX_PASS | 722共同几何包、16真实contact views及前缀source重算；非连续扫掠证明 |
| DEVICE_MAINTENANCE | CPU_ONLY | 实际generation0、arm session未建、维护命令0 |
| CAMERA_PRODUCT_AND_REQUEST_ISOLATION | INITIALIZATION_AND_BINDING_ONLY | 两product/两请求，采集与完成隔离尚无runtime样本 |
| TEAM_AUTHORITY_COMPLETIONS | NOT_ESTABLISHED | C=0/4，不用四PNG或源码存在替代 |
| RECEIPT_DELIVERY_AND_RETIREMENT | NOT_RUN | completion receipt/delivery及Camera/adapter请求退役均0 |
| TEAM_TERMINAL_HISTORY_ACK | NOT_RUN | terminal/rebuild/ACK均0 |
| FOUR_ARTIFACTS | NOT_CREATED | 0/4 PNG与metadata，无伪造空产物 |
| INDEPENDENT_STREAMING_REVIEW | VERIFIED_FAILURE_PREFIX | 全文件完整性、source/数值/身份/业务前缀通过，complete=false |
| RESOURCE_CLOSEOUT | CONTRACT_INCOMPLETE / 原判FAIL保留 | owned全退出、40exit0；缺core_normal_exit_observed时刻，不回填PASS |
| PHYSICAL_STOP | STOP_UNCONFIRMED | timeline STOP/cleanup/进程退出不等于独立物理安全停止证明 |

## 正式接线及检查边界

生产入口为 [run_cr12_multi_robot_baseline.py](../../../../../../../../scripts/environments/run_cr12_multi_robot_baseline.py) 和 [supervise_cr12_multi_robot_baseline.py](../../../../../../../../scripts/environments/supervise_cr12_multi_robot_baseline.py)。[_cr12_multi_robot_profile.py](../../../../../../../../scripts/environments/_cr12_multi_robot_profile.py) 固定E1/M2/N4及预算；[_cr12_multi_robot_scene.py](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) 一次author world后创建两实例；[_cr12_multi_robot_native.py](../../../../../../../../scripts/environments/_cr12_multi_robot_native.py) 生成共同sync receipt、各自getter/copy及peer filters；[_cr12_multi_robot_runtime.py](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) 保持原唯一physics owner、共同source和候选检查、串行目标写入及主线程业务/Camera服务。

[_cr12_multi_robot_bridge.py](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) 使用原authority/resolver/Store与NearestAssignmentSolver，统一Ak及D12；[_cr12_multi_robot_camera.py](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) 隔离设备、proof对象/revision、请求、buffer/custody及逐请求退役；[_cr12_multi_robot_control.py](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) 持续同controller及原DLS/积分器，分开actual、previous、task reference、transport hold与idle reference。必要适配限定在旧mounted scene/adapter、phase/source receipt、planar compiler、sleep-off注册及owned入口。生产模块不导入日期repro。

完整Scanner WORLD输入与float64字节/hash来自冻结fixture，t2/t3为原两任务Y+2m刚体变换；未从实际到站姿态反造goal。分区只是本次实验范围，不是天然不可达或失败pair。当前代码、原设计原型CPU、实际仿真证据与硬件能力分别标记；未连接实体设备。

源码/CPU细节材料见 [report_notes_source.md](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/report_notes_source.md)、[report_notes_numeric.md](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/report_notes_numeric.md)。这些材料不能替代下列真实失败记录。

## CPU、原失败和运行版本

| 记录 | 结果 | 用途 |
| --- | --- | --- |
| [cpu_final01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_final01.json) | PASS 54方法/58子例，107.719s | 首次统一实现检查；随后发现延迟导入sleep源码缺哈希绑定 |
| [cpu_sleep01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_sleep01.json) | PASS 1方法 | 同原用例显式预载，补齐当前源码绑定；不是新增native验证 |
| [cpu_final02.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_final02.json) | PASS 58方法/89子例，126.625s | **实际attempt02所绑定的最终启动前套测** |
| [preapp_prepared02.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/preapp_prepared02.json) | PASS，App=0 | 实际prepared输入→frozen/command/early_preflight/参数/D3D12检查；未执行AppLauncher parser |
| [cpu_post01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_post01.json) | PASS 3方法/4子例 | 退出后摘要兼容与reviewer失败前缀/篡改检查 |
| [cpu_offline02.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_offline02.json) | PASS 5方法/10子例 | 独立进程完整reviewer/延迟sink及原nearest leaf导入；无cpu_support或任务namespace替身 |

各记录有重叠，**不累加方法数**。CPU使用固定C:/isaacenvs/isaac45_harl、UTF8、-B，native/App/physics/CUDA操作0；真实积分器和正式业务端口仍使用明确合成plant/时间/Camera输入。CPU异步完成批次[1,2,1]、四artifact/唯一ACK、保存失败保留C等均为合成覆盖。首轮production suite没有实际异步调度或独立进程包导入覆盖，这两个缺口在本次运行暴露。

以下失败未删除或改判；详细异常以各JSON及同名TXT为准。源码测试期间变化的两项即使功能用例通过，也不作为稳定PASS：

| 原CPU记录 | 方法/子例 | 首个异常或失效原因 |
| --- | ---: | --- |
| [cpu_business01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_business01.json) | 7 / 0 | _cr12_camera_capture.CameraCaptureError: Camera resources alias or are uninitialized |
| [cpu_business02.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_business02.json) | 7 / 0 | AttributeError: 'PendingExecutionResult' object has no attribute 'summary' |
| [cpu_business04.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_business04.json) | 9 / 0 | KeyError: 'num_envs' |
| [cpu_business06.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_business06.json) | 11 / 4 | _cr12_compact_evidence.EvidenceIntegrityError: M2 business/Camera: authority cumulative C differs |
| [cpu_business07.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_business07.json) | 11 / 4 | _cr12_compact_evidence.EvidenceIntegrityError: M2 business/Camera: authority per-task cumulative C differs |
| [cpu_business08.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_business08.json) | 2 / 4 | _cr12_compact_evidence.EvidenceIntegrityError: M2 business/Camera: receipt not exact authority outcome |
| [cpu_business11.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_business11.json) | 2 / 6 | _cr12_compact_evidence.EvidenceIntegrityError: M2 business/Camera: authority robot completion signals differ |
| [cpu_control01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_control01.json) | 4 / 8 | _cr12_mounted_numpy_adapter.MountedAdapterError: Joint control sample differs from its copied native getter: q |
| [cpu_control02.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_control02.json) | 4 / 8 | ValueError: Unknown fixed task station |
| [cpu_dispatcher01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_dispatcher01.json) | 3 / 0 | TypeError: resolve_virtual_mount() missing 1 required positional argument: 'derived_urdf' |
| [cpu_native01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_native01.json) | 8 / 9 | AssertionError: True is not false |
| [cpu_numeric05.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_numeric05.json) | 4 / 5 | 源码在测试期间变化，不能作为稳定绑定 PASS |
| [cpu_review01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_review01.json) | 2 / 4 | 源码在测试期间变化，不能作为稳定绑定 PASS |
| [cpu_source01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_source01.json) | 2 / 0 | TypeError: 'TrackedDurableJournal' object is not callable |
| [cpu_summary01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_summary01.json) | 1 / 0 | RuntimeError: Business origin is established exactly once under the first Ak |
| [cpu_supervisor01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/cpu_supervisor01.json) | 12 / 6 | AssertionError: False is not true |

actual attempt02运行的runtime SHA为 `8ef4f909c7d7cbcdba22a8d1ad4f1709cb6c644eff101bb6be8657d2dd4e507b`，退出后修改前已按字节存为 [runtime_at_attempt02.py](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/runtime_at_attempt02.py)，与其preflight一致。启动时完整source、installed、asset、CPU绑定见 [preflight.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/attempt_02/preflight.json)；退出后修复不能描述为当时已运行。

## 两次实际尝试与首错

| owned尝试 | 实际阶段 | elapsed / slot | 原结果 |
| --- | --- | --- | --- |
| 01 | App构造前early_preflight | 2.547s / 1 | 新builder额外写了diagnostic_environment={}，原入口禁止该key；ValueError/entry与监督exit1。10held身份全部退出，其中4个exit1、6个exit0 |
| 02 | App ready24.359s；PLAY38.625s；c363停止 | 220.891s / 1 | D12主线程服务未完成前下一区间已到；随后摘要KeyError；自动review导入失败。40held身份全部exit0，监督exit1 |

第1次只在新输入中移除空诊断声明，原禁令未改。[attempt01_entry_preflight_reclassification_01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/attempt01_entry_preflight_reclassification_01.json) 独立绑定原错误/退出/账本，限定这条已证实的pre-App工程错误；原STOP/exit1/已计槽不回写。第2次是fresh同完整配置流程，没有拼接历史成功段；两次累计223.438秒，剩余App槽0，剩余墙钟不授第三次App。

第2次首错为 `M2_INTEGRATION_NOT_ESTABLISHED / ReferenceFailure / sequential_legacy_callback`：`A physics interval advanced before required common main-thread service`。最后合法common source c362（3.016666824s）；c363（3.025000158s）在新capture/source/dispatch之前被拒绝，故没有将该区间补算为业务反馈或C。`main_failures=[]`，native_errors=[]；原摘要还记录 `KeyError('blocks_completed')`，顶层business_transitions因此仍为0，正式bridge counts实际为29。两者分别保留。

独立缓存可见c362 interval #42221→durable exit #42222→c363 pre #42223/post #42224→entry #42225→failure #42227→seal #42228→exit #42229→stop #42230；中间没有第30块complete/handoff。原运行未记录每次after_outer_update返回分支，不能仅凭这些事件认定唯一线程交织。完整诊断见 [post_attempt02_entry_diagnosis.md](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/post_attempt02_entry_diagnosis.md) 与 [post_attempt02_timeline_findings.md](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/post_attempt02_timeline_findings.md)。

## 实际mapping、提案和业务块

| 对象 | robot0 | robot1 |
| --- | --- | --- |
| articulation | /World/CR12_0/agv；view 0x1bbda055300 | /World/CR12_1/agv；view 0x1bbda055570 |
| carrier | /World/CR12_0Carrier；view 0x1bbd9fe0ca0 | /World/CR12_1Carrier；view 0x1bbd9fe0dc0 |
| 共用SimulationView | 0x1bbd9fbf550，FrontendNumpy，backend=-1 | 同一个真实view；各自child count1/local row0 |
| bodies/joints/J | 7 bodies、6 arm joints；浮动基[1,7,6,12] | 独立实名映射；未复用robot0 actual |
| 真实source/contact | 362 copied samples；8contact views | 362 copied samples；8contact views |
| 目标/arm | carrier360；arm双setter/commit/feedback0，generation0 | 同左；保持authored passive drives |

Stage独立组成检查为16 rigid bodies、14 joints、23 colliders、2 articulations、唯一physics scene；没有添加collision filtering。362次scene sync被两机各消费一次，724个本机source receipt；722共同几何包按原mesh/包络方法重算。跨机100 mesh pairs与21 carrier相关pairs、128有向peer body filters分别记账，不混称一类；离散actual/mid/end/mixed检查不构成全局避障或连续扫掠保证。

初始合法距离（m）：r0到t0=0.3443874717、t1=0.5529365540；r1到t2=0.3443873823、t3=0.5529364944。两行decision-valid，legal mask分别[T,T,F,F,T]、[F,F,T,T,T]（末位NO_CLAIM）。原nearest→raw→effective为[0,2]，Store version1→2，同批两binding claim_token=0。两preclaim proof在当前OFF/额度/输入检查后原对象消费。domain identity始终1906381389504。

后续29个OPEN忙碌行decision-valid=false，nearest哨兵[-1,-1]，恢复真实owned continuation为[0,2]，不把它写成有合法空闲候选却故意NO_CLAIM。实际proposal冲突0/effective冲突0；分区没有共同候选，不能称共享任务竞争通过。

以下完整紧凑表中两机均为ROUTE；local消费编号为global−2；binding始终r0/t0与r1/t2、claim0，carrier反馈源引用按r0/r1排列。每个已finalize块完成集合∅、completion delivery0、terminal=false；本轮没有arm命令引用。window/Ak使用实际对象标识，domain如上。

| D12 | global消费范围 | end time(s) | window / Ak | source journal首→末(r0/r1) | authority结果ID | C / delivery / terminal |
| ---: | --- | ---: | --- | --- | ---: | --- |
| 1 | 3–14 | 0.116666673 | 1905793214720 / 1961829892640 | 410/411 → 1686/1687 | 1 | ∅ / 0 / false |
| 2 | 15–26 | 0.216666678 | 1965802413376 / 1906223432896 | 1807/1808 → 3083/3084 | 2 | ∅ / 0 / false |
| 3 | 27–38 | 0.316666683 | 1905641351168 / 1906407064864 | 3204/3205 → 4480/4481 | 3 | ∅ / 0 / false |
| 4 | 39–50 | 0.416666688 | 1965802912000 / 1906224409152 | 4601/4602 → 5877/5878 | 4 | ∅ / 0 / false |
| 5 | 51–62 | 0.516666694 | 1965802418560 / 1906223431840 | 5998/5999 → 7274/7275 | 5 | ∅ / 0 / false |
| 6 | 63–74 | 0.616666699 | 1962230206720 / 1906224178432 | 7395/7396 → 8671/8672 | 6 | ∅ / 0 / false |
| 7 | 75–86 | 0.716666704 | 1965803162624 / 1906219845472 | 8792/8793 → 10068/10069 | 7 | ∅ / 0 / false |
| 8 | 87–98 | 0.816666709 | 1965802901312 / 1965803290688 | 10189/10190 → 11465/11466 | 8 | ∅ / 0 / false |
| 9 | 99–110 | 0.916666714 | 1965802771520 / 1906219854016 | 11586/11587 → 12862/12863 | 9 | ∅ / 0 / false |
| 10 | 111–122 | 1.016666720 | 1906349039360 / 1906407513856 | 12983/12984 → 14259/14260 | 10 | ∅ / 0 / false |
| 11 | 123–134 | 1.116666725 | 1905765635136 / 1906220268608 | 14380/14381 → 15656/15657 | 11 | ∅ / 0 / false |
| 12 | 135–146 | 1.216666730 | 1962333754432 / 1906407064864 | 15777/15778 → 17053/17054 | 12 | ∅ / 0 / false |
| 13 | 147–158 | 1.316666735 | 1965802438080 / 1906223432416 | 17174/17175 → 18450/18451 | 13 | ∅ / 0 / false |
| 14 | 159–170 | 1.416666741 | 1962091005440 / 1906219852864 | 18571/18572 → 19847/19848 | 14 | ∅ / 0 / false |
| 15 | 171–182 | 1.516666746 | 1905765635136 / 1906407513376 | 19968/19969 → 21244/21245 | 15 | ∅ / 0 / false |
| 16 | 183–194 | 1.616666751 | 1965802931840 / 1906223433568 | 21365/21366 → 22641/22642 | 16 | ∅ / 0 / false |
| 17 | 195–206 | 1.716666756 | 1906288647040 / 1965803294144 | 22762/22763 → 24037/24038 | 17 | ∅ / 0 / false |
| 18 | 207–218 | 1.816666761 | 1905765635136 / 1906224108768 | 24158/24159 → 25434/25435 | 18 | ∅ / 0 / false |
| 19 | 219–230 | 1.916666767 | 1961829216064 / 1906224175456 | 25555/25556 → 26831/26832 | 19 | ∅ / 0 / false |
| 20 | 231–242 | 2.016666772 | 1965802826688 / 1906386591968 | 26952/26953 → 28228/28229 | 20 | ∅ / 0 / false |
| 21 | 243–254 | 2.116666777 | 1905767618176 / 1906407510688 | 28349/28350 → 29625/29626 | 21 | ∅ / 0 / false |
| 22 | 255–266 | 2.216666782 | 1961829555840 / 1965803293280 | 29746/29747 → 31022/31023 | 22 | ∅ / 0 / false |
| 23 | 267–278 | 2.316666787 | 1965802826688 / 1965803027712 | 31143/31144 → 32418/32419 | 23 | ∅ / 0 / false |
| 24 | 279–290 | 2.416666793 | 1965803122496 / 1906406975008 | 32539/32540 → 33815/33816 | 24 | ∅ / 0 / false |
| 25 | 291–302 | 2.516666798 | 1961829038976 / 1906223485024 | 33936/33937 → 35212/35213 | 25 | ∅ / 0 / false |
| 26 | 303–314 | 2.616666803 | 1906233644672 / 1965803293568 | 35333/35334 → 36609/36610 | 26 | ∅ / 0 / false |
| 27 | 315–326 | 2.716666808 | 1962333900800 / 1906223999264 | 36730/36731 → 38006/38007 | 27 | ∅ / 0 / false |
| 28 | 327–338 | 2.816666814 | 1906287130944 / 1965803021760 | 38127/38128 → 39403/39404 | 28 | ∅ / 0 / false |
| 29 | 339–350 | 2.916666819 | 1965803164928 / 1906406979424 | 39524/39525 → 40799/40800 | 29 | ∅ / 0 / false |
| 30（未finalize） | 351–362已收集12 | 3.016666824 | 1906411865728 / 1906223432896 | 40920/40921 → 42196/42197 | 无新结果 | 无C/无delivery/未terminal |
| 额外未准入物理边界 | 363 | 3.025000158 | 无新合法块提交 | 未读取新source | 无 | 首错后seal |

29×12=348个finalized业务区间；当前未finalize块还有12，累计已收集360。不能把计数360写成30次finalize。已有authority状态保持ownership=[0,-1,1,-1]、task state=[CLAIMED,AVAILABLE,CLAIMED,AVAILABLE]；未清owner、伪造release/failed-pair、回滚或补terminal。

## 四任务、Camera与idle

| task / robot | claim/route | 到站/定位 | ON/fresh frame/rational/业务OFF | C/receipt/退役/PNG/metadata |
| --- | --- | --- | --- | --- |
| t0 / r0 | c1 claim；c2 route start；903计划目标，360实际提交/消费 | 均未到达 | 未发生，无frame/rational | 全0 / NOT_CREATED |
| t1 / r0 | 未claim/未route | 未运行 | 未运行 | 全0 / NOT_CREATED |
| t2 / r1 | c1 claim；c2 route start；903计划目标，360实际提交/消费 | 均未到达 | 未发生，无frame/rational | 全0 / NOT_CREATED |
| t3 / r1 | 未claim/未route | 未运行 | 未运行 | 全0 / NOT_CREATED |

两机各INITIAL_AUTHORED1、CLAIMED1、ROUTE360个已采source边界；position/hold/wait-for-data/idle区间0。运输消费窗口交集为全部360个区间，不意味着每个区间位移都非零；无完成makespan、无性能/负载均衡对照。首次120观察未开始，旧PARK不重新成为准入门。

实际products为 `/Render/OmniverseKit/HydraTextures/CR12_R0_Capture`、`…/CR12_R1_Capture`。各initialize_OFF及bind1，各release返回complete=true/errors=[]一次；有效ON、业务OFF、RGBA、graphics pose query、OFF机会消费、逐请求退役均0。release不是请求正常完成，也未凭它撤销/伪造C。四PNG/metadata缺失是未到采集阶段的真实结果，不是被删产物。

idle维护scope必须绑定scene owner、robot、exact view、当前boundary/Ak、冻结reference identity且无活动binding/未交付pending。本次没有maintenance命令；下表仅CPU正式integrator＋合成反馈/端口，单位rad（dq为rad/s）：

| joint索引 | 首q_cmd−actual | 首q_cmd−previous | 首q_cmd−端口旧target | 首dq_cmd |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 5.60604398e-8 | 9.19023080e-10 | 9.19023080e-10 | 1.10282770e-7 |
| 1 | -0.00887135822 | -0.000145432106 | -0.000145432106 | -0.01745185256 |
| 2 | 0.00887035785 | 0.000145415696 | 0.000145415696 | 0.01744988374 |
| 3 | -2.89027582e-7 | -4.73815476e-9 | -4.73815476e-9 | -5.68578571e-7 |
| 4 | -0.00887109345 | -0.000145427756 | -0.000145427756 | -0.01745133102 |
| 5 | 2.26860763e-7 | 3.71902331e-9 | 3.71902331e-9 | 4.46282797e-7 |

CPU锁存q_ref_idle后保持独立副本，下一合成actual关节0扰动0.001rad会改变proposal，reference不重锚；两个idle事务/反馈后新任务同controller接续。该结果不证明本次真实维护或采集稳定。反向yaw及4m域也只在CPU完成8组近/远/正/反路线检查；首远路线CPU为1041，上限1042，近/站间为903，原速度及控制数学不变。

## 一次完整增量复核与覆盖

[attempt02_independent_review_recovery_01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/attempt02_independent_review_recovery_01.json) 为独立新补证，不覆盖原 [review_error.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/attempt_02/review_error.json)、[m2_independent_review_started.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/attempt_02/m2_independent_review_started.json) 或监督结果。原ModuleNotFoundError栈止于business reviewer导入，不含review_attempt_raw/review_stream调用，full decode=0；新预留后只完整遍历一次，原small artifacts哈希未变。

新复核读取42,234行/187,398,918字节，SHA `58a2121f1815a3aadb7ac4cbda342393e7dbc6b3a34a7b233898a7d9ce445a08`，32个checkpoint、69类event；全序列/identity/字节前缀一致。唯一一次监控尾读另外记录于 [live_tail_observations.jsonl](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/live_tail_observations.jsonl)：262,144字节、3个末事件，只取状态时钟，不作为完整复核或另一次全raw解码。旧约1GB历史raw没有重读、重hash或reclassify。

数值sink逐包重建root/link/COM twist、q/dq/J实名映射、carrier pose/twist、原source/空间/接触/路线及共同几何；本次各362源检查、360路线行、360attempt/return/consume、authored目标比较，DEVIATION各0、numeric失败0。native provenance各10511个getter包（含静态与接触等多API，不能当成单kind预算），16contact views、两个原参数准入、每次shared receipt份额均核验。业务sink独立原nearest/距离/mask/claim、每个已收集区间和29次authority结果；tasks=[]、retirements0、ACK0、failed_runtime=true。

本次未发生arm、capture、OFF、C、receipt、idle或第二任务，因此这些路径只保留实现与CPU证据，不能从reviewer存在推断runtime已覆盖。physical owner核验363 pre/post、363 entry/exit、29个same-boundary handoff、zero forbidden writes、seal/STOP/cleanup，最后drain0；新保留的256条小字段tail用于失败排序，未保留全source历史。

耗时77.89s；RSS初值372.980 MiB，采样峰值385.969 MiB，增长12.988 MiB，OS进程峰值391.895 MiB。transport同时保留1行，最大编码行652,439字节；numeric最多相邻两boundary与固定路线、business两source投影/两请求/29小块、native80个最新getter包。内存不是严格常量声明，也不是仅用RSS证明语义覆盖。结论为 **verified=true / complete=false**，属于可信失败前缀。

## 实际预算及资源关闭

| 量 | 实际attempt02 | 本轮上限/解释 |
| --- | ---: | --- |
| 所属树elapsed | 220.891s；两次总223.438s | 每次4500s；总9000s；slots2/2 |
| constructor | begin2.391→ready24.359，约21.968s | 180s |
| 停止态stage | 14.171s / 11 outer | 120s / 120 |
| PLAY | 178.781s / 363 outer | 4000s / 6800 |
| closeout | 首stop217.250→树退出220.891，约3.641s；closing outer1 | 60s，包含在树用量内 |
| physics | 363 started/completed，pending0 | 5684；init2、measurement361、drain0 |
| 合法source / scene sync | 362 / 362；本机行724 | 5680 / 5680；行11360 |
| 业务 | collected360；finalized348=29D12 | 5676；473D12；未finalize12单列 |
| carrier | 每机360，总720 | 每机1945；首段1042、次段903；本次首段计划903 |
| joint双setter/commit/feedback | 每机各0 | 每机每类4653；未开始arm |
| position/velocity target getter | 每kind/robot362，总1448 | 每kind/robot10337，总41348；没有postwrite getter |
| COM getter | 每机每类363=静态1＋periodic362 | 静态与periodic分列，不误判单kindperiodic超额 |
| Camera | products2、init2、bind2、ON/OFF/帧/逐请求退役0、release2 | 2产品、最多4请求/4帧、release每机1 |
| 完成 | C0、delivery0、ACK0、artifact0 | 正常目标各4、ACK1，均未达到 |

底层authored驱动作用、目标getter事件、真正setter与业务OFF分别计数；未用“drive_target”事件名称虚增arm setter。每机首任务墙钟未越1800s，第二任务未开始；没有借局部/总余量追加App或免费物理区间。

第2次40held PID＋creation identities均实际exit0，roles为8 CORE/30 AUXILIARY/2 UNKNOWN；UNKNOWN是角色，退出码并非UNKNOWN。force0、owned remainder0；两Camera release返回、timeline.stop请求/返回与STOPPED/source私有cleanup均有记录，app.close调用已观察、返回NOT_OBSERVED。监督器启动launcher实测exit1，不能以App子树exit0覆盖它。

原自动resource状态为UNREVIEWED_KNOWN_EXIT_FACTS_PRESERVED。旧closeout helper漏M2 candidate，导致完整private cleanup误落普通on_shutdown分支；退出后只补该候选识别，未改helper白名单或自然退出要求。按当前原role-aware规则离线复算 [actual_facts_02.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/actual_facts_02.json)：simulation_stop_status=PASS，owned remainder0；**core_exit_status=FAIL、resource_closeout_pass=false**，因为原role journal无core_normal_exit_observed时刻，不能补写或由PID消失推断该时刻。40实际exit0事实与此合同缺口同时保留。无独立物理安全停止证据，PHYSICAL_STOP始终STOP_UNCONFIRMED。

## 退出后修正、尚未解决项与保护

已修正并CPU核验：M2 lifecycle摘要平铺blocks_completed（canonical counts/first_failure不变）；reviewer用importlib直接执行真实nearest/base文件，避免环境注册包导入；M2 private cleanup候选识别；失败tail有界投影。修复后的运行版本未经新的App验证。

**共同D12主线程服务时序仍未修复。** 当前after_outer_update在owner/clock尚不可服务时能返回，外层继续app.update；已有Event只确认已经进入的callback退出，不是当前native boundary＋主线程工作均完成的握手。最小后续候选是在下次update前确认当前callback durable exit和待处理main服务完成，有限等待不得请求physics/render/手调callback、暂停重PLAY或修改dt。必须先核对等待是否依赖下一次main update，避免死锁；不建议删除_waiting_main门、允许第13个区间、用旧source或把Camera移到worker。该候选未实施、不授予下一次实验。

本轮scope仅固定分区M2/N4和RGBA接口。四任务正常完成、异步真实C/多C、真实idle、第二路线/到arm/Camera的数据与receipt隔离仍未建立；无共享任务转交、失效重分配、任意布局/规模、策略效果、学习、扫描质量或实体安全结论。

本轮源/Q/profile及有限导航修改单列在 [protection_after_01.json](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/protection_after_01.json)；其范围是起始直接输入hash与有限Git状态，不宣称全仓未知文件逐字节未变。保护原资产、installed源码、真实user.config、旧报告/账本/历史产物及HEAD/index；旧raw仅stat。未Git add/commit/tag/push/reset/restore/clean、未清理旧产物、未变更原authority/resolver/DLS/PD/trust、未写系统/安装参数。[TASK_PROGRESS_ARCHIVE_BEFORE_CR12_M2_RUNTIME_20261030.md](TASK_PROGRESS_ARCHIVE_BEFORE_CR12_M2_RUNTIME_20261030.md) 是导航修改前字节精确档案，SHA `a692360ece559206f2026d236720b151a300f2075cec949306ca0aabb8a886d4`；TASK_PROGRESS只加本轮前缀，旧正文保留。全部本次账本见 [app_ledger.jsonl](../../../../../../../../logs/scan_assignment/20261029_cr12_multi_robot_baseline/repro/app_ledger.jsonl)，两个预算槽均已完成计费并停止。
