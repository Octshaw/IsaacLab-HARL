# CR12 Mounted Identifiable Translation — Implementation and Bounded Runtime

**LIMITED_TRANSLATION_PROTOCOL_PASS / MILESTONE_STOP，待 GPT/用户审阅。** 本轮已完成显式实施、真实端口 CPU 检查、一次 fresh Isaac 运行、独立 raw 复核和资源收口。使用 **1/3 App、45.156/2700 s**；已取得有效有限协议判别，剩余两槽不再使用，不自动进入下一阶段。

| 报告开头八项回答 | 本轮实际结果 |
|---|---|
| 1. fresh 启动何时成立？ | `MOTION_START_ADMISSION_PASS`，真实 completed **b=2**、t=0.01666666753590107 s；c1 无前一样本正常未准入。c1/c2 都不满足旧完整 1e−4 静止门，新准入没有冒称修复旧 readiness。 |
| 2. B0/M0、残余预算及编译？ | 全部通过。B0=[0,0,0.05299999937415123,0,0,0,1]；M0 平移=[−3.03611159324646e−7,1.3498356565833092e−7,−2.60770320892334e−8] m，旋转 I。carrier/AGV 线预算=0.0306139865219/0.0459381653443 m/s²，角预算=0.00119999993742/0.0253735154281 rad/s²；float32 command 峰值 a=0.0259688096973 m/s²。 |
| 3. 尝试、返回、消费多少？ | **83 attempted / 83 returned / 83 observed and passed consumptions**；exception=0，P0/P1…P80/P81/P82 全部按固定下一 boundary 消费；91/91 完整测量，8/8 真停发。 |
| 4. carrier/AGV 位移及传播？ | 固定 row83 endpoint：carrier Δx=**2.00000009499 mm**，AGV Δx=**1.99854094535 mm**，gain=**0.999270425213**。全91行冻结 M0 平移误差峰值 **1.73462715035 µm**，低于50 µm。 |
| 5. 固定中央速度证据？ | rows40…43、completed42…45 的 carrier 与 AGV 全部通过；下面逐项列出 FD_x、native_x 与完整三维 native−FD 线范数。未选峰值、平均、平滑或替换窗口。 |
| 6. 停发与旧 readiness？ | 8个区间全部完成；carrier 漂移0，AGV 最大漂移 **0.243683388324 µm**，旋转漂移0。旧1e−4完整观测仅 **2/8**，停发窗内部连续合格 pair=**0**；不授予 PARK。 |
| 7. 原门、禁止写入、关闭？ | 93/93 source检查和92个真实相邻状态对通过；关节目标/状态、root状态、q_ref、commit、外力写入均0。94physics=2初始化+91测量+1drain，pending0。43所属身份（CORE11/AUX30/UNKNOWN2）全部自然exit0，force0、残留0；CORE与资源关闭PASS。 |
| 8. 首个阻断及有限证据？ | 真实实验无首错：first_failure=null，secondary_errors=[]。当前有限2 mm平移、传播、中央native速度、八停发观察直接证据成立。关闭后发现并修复一处旧外层comparison字段映射遗漏，原文件保留，未为标签追加App；这不是native失败。 |

新结果待 GPT/用户审阅，本文不自行标记 REVIEW PASS。`motion_qualification=false`、`qualified_case=false` 等旧通用资格字段仍不授予旧5 mm/5 mrad、R1或PARK；本轮独立的有限协议字段为PASS。

| 本轮独立分类 | 实际结果 |
|---|---|
| MOTION_START_ADMISSION | MOTION_START_ADMISSION_PASS |
| CARRIER_TARGET_CONSUMPTION | CARRIER_TARGET_CONSUMPTION_PASS |
| MOUNTED_AGV_TRANSLATION_PROPAGATION | MOUNTED_AGV_TRANSLATION_PROPAGATION_PASS |
| FIXED_WINDOW_NATIVE_VELOCITY_COMPATIBILITY | FIXED_WINDOW_NATIVE_VELOCITY_COMPATIBILITY_PASS |
| NO_SUBMISSION_OBSERVATION | NO_SUBMISSION_OBSERVATION_PASS |
| ORIGINAL_HARD_AND_MOTION_GUARDS_STATUS | PASS |
| CORE_EXIT_STATUS / RESOURCE_CLOSEOUT_STATUS | CORE_NATURAL_EXIT_PASS / RESOURCE_CLOSEOUT_PASS |
| LIMITED_TRANSLATION_PROTOCOL | LIMITED_TRANSLATION_PROTOCOL_PASS |

上述标签对应监督器独立 `transfer_validation` 和 closeout 字段；没有将旧通用 `target_stage=NOT_RUN` 或 `strong_propagation=NOT_ESTABLISHED` 改成完整机制资格。

本轮日期为 2026-10-20。仓库为 `E:\Project\IsaacLab_HARL`；固定解释器为 `C:\isaacenvs\isaac45_harl\python.exe`。正式入口仅接受新的私有 profile `cr12_mounted_identifiable_translation_v1` 和 case `MOUNTED_IDENTIFIABLE_TRANSLATION`。用户授权的有限目标是：在原 carrier/mounted 机制、原串行 callback owner 和原安全门内，执行一次可辨识的 world-X 2 mm 平移，观察冻结安装关系下的实际传播、同点原生速度及八个真正无提交区间。通过范围最多为 `LIMITED_TRANSLATION_PROTOCOL_PASS`，不扩展为完整移动机构、PARK、导航、扫描或学习资格。

本文路径以仓库根为基准。`S` 表示 `scripts/environments/`，`Q` 表示 `source/isaaclab_tasks/test/`，`R` 表示 `logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/`，`R_plan` 表示 `logs/scan_assignment/20261019_cr12_motion_codesign/repro/`。`logs/` 证据和原 USD 资产均有本机依赖，路径及资产哈希见 preflight 保护清单；新源码不是完整资产备份，本报告不暗示这些文件随新 checkout 自动提供。

## 本轮实际执行、数值和证据

执行配置与已审方案一致：GPU dynamics / GPU broadphase / TGS，Fabric-off，单 CPU NumPy SimulationView、原 floating CR12/excluded mount/carrier shape、米制 Z-up 120 Hz async，GUI/D3D12、私有 user.config、原质量/COM/惯量/gravity/PD/joint/collision。当前 Stage 与 native 配置通过独立 scene check；资产存在本身未被用作场景证据。没有其他候选或参数矩阵。

合并 CPU **56方法 / 95子例 PASS**，耗时150.046 s，error/failure均0，前后源码hash相同；禁止Kit/torch/pxr等原生依赖的import guard生效，App/physics/CUDA操作均0。覆盖6个新正式源码、4个新测试及直接受影响的旧入口/关闭默认；26个必需CPU源均绑定，共107个直接执行输入已冻结。局部测试及反例明细见后文；没有重新运行4980几何矩阵、旧60步runtime或Phase B/L1–L3资格。

实际工作目录 `E:\Project\IsaacLab_HARL`。本轮主执行者的完整命令依次为：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/run_cpu.py' 01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/admit_source.py' 01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/prepare_translation.py' --attempt 1 --reason 'logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/attempt_01_reason.json' --cpu 'logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/cpu_translation_01.json'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -u -X utf8 -B 'scripts/environments/supervise_cr12_mounted_identifiable_translation.py' --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/analyze_translation.py' --attempt 1 --label 01
```

监督器内部实际 child argv 由 `attempt_01/command.json` 原样保存；等价 PowerShell 命令为：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' 'run' '--no-capture-output' '-p' 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' '-u' '-X' 'utf8' '-B' 'scripts/environments/run_cr12_mounted_identifiable_translation.py' '--output-dir' 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261020_cr12_mounted_identifiable_translation\attempt_01' '--preflight' 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261020_cr12_mounted_identifiable_translation\attempt_01\preflight.json' '--case-id' 'MOUNTED_IDENTIFIABLE_TRANSLATION' '--device' 'cpu' '--enable_cameras' '--info' '--mobile-startup-diagnostics' '--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false --/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true' '--run-role' 'MOUNTED_IDENTIFIABLE_TRANSLATION'
```

`--device cpu` 指单 NumPy tensor 前端，不改变 GPU dynamics；继承的 `--enable_cameras` 是既有启动条件，未创建/启用 Scanner或Camera采集。无Lab reset，新增显式simulate/fetch/render=0，一次PLAY。所有App由主执行者串行启动，子agent仅SOURCE/CPU。

### 新鲜准入和实际量化输入

c1 root/link线速度范数0.000107421838748 m/s、角速度0.000172424868267 rad/s；c2分别0.000127701496847和0.000201445972929。第一样本缺previous正常未准入，第二样本先通过原相邻门，再通过两对象独立残余公式，未等历史c7、未重建controller。carrier实际link twist在b为零；AGV六维world link twist为 `[-9.458940837776276e-05, 4.25853495251603e-05, -7.447821242164935e-05, 2.9327140509849414e-05, 0.00019780543516390026, 2.4359980670851655e-05]`。两对象预算均使用自己原生向量，未拿COM速度替换。

fresh M0杆臂范数3.332871294647836e−7 m；20 µm四端allowance之外，旋转参考点项3.332871294633949e−12 m，剩余传播预算29.9999966671 µm。实际83个float32目标的总Δx=0.0020000000949949026 m，峰值v=0.0056226641732554945 m/s，峰值a=0.025968809697305056 m/s²；全域Aq保持0.02941398658447769，中央量化保守余量0.0010086035940034305 m/s。首/末移动增量38.3337415144/38.4170562029 nm，均小于1 µm消费门，不能分别据此宣称每笔纳米增量可辨识；本轮辨识由累计位移及固定中央窗口建立。

P0在b=2同owner提交；P82最后提交在completed84，row83/completed85消费；rows84…91对应completed86…93且不提交。93条source记录含2条初始化和91条测量，drain completed94不充测量。目标数组SHA256=`cb1013620f6b4b3bcc81a1660207222c16125574ba4060612307e729d11e7571`；冻结输入、raw和提交链引用分别存于preflight和journal。

### 四个固定中央速度区间

单位均为 m/s；E为完整三维同link-origin `norm(native_linear−FD_linear)`，不是仅X差。每行两对象FD_x门0.0034，E门0.0017，四行全部成立。

| row / target / completed | time s | carrier FD_x | carrier native_x | carrier E | AGV FD_x | AGV native_x | AGV E |
|---|---:|---:|---:|---:|---:|---:|---:|
| 40 / 39 / 42 | 0.350000018254 | 0.00560860353142 | 0.00560860335827 | 1.73149819135e-10 | 0.00560402840951 | 0.00564806053842 | 7.80067150923e-05 |
| 41 / 40 / 43 | 0.358333352022 | 0.00562266417326 | 0.00562266400084 | 1.7241649948e-10 | 0.00562012166276 | 0.00554802919894 | 7.62257053329e-05 |
| 42 / 41 / 44 | 0.36666668579 | 0.00562265020342 | 0.005622650031 | 1.72417228064e-10 | 0.00562112749109 | 0.00567697702091 | 8.93102569049e-05 |
| 43 / 42 / 45 | 0.375000019558 | 0.00560861051634 | 0.00560861034319 | 1.73149454843e-10 | 0.00561129272521 | 0.00557005180139 | 4.38042054188e-05 |

### 固定三个endpoint与停发窗口

| row / completed | carrier Δx mm | AGV Δx mm | signed gain | AGV lateral µm |
|---|---:|---:|---:|---:|
| 81 / 83 | 2.00000009499 | 1.99855584651 | 0.999277875793 | 0.297193479342 |
| 83 / 85 | 2.00000009499 | 1.99854094535 | 0.999270425213 | 0.267173163593 |
| 91 / 93 | 2.00000009499 | 1.99851673096 | 0.99925831802 | 0.326449906936 |

协议gain在事先固定row83核定；row81和row91没有用于事后挑选。全段AGV横向峰值0.411556306376 µm，carrier横向0；authored carrier-root mount平移峰值2.0288250886263134 µm、旋转1.1176869579481457e−6 rad；root/AGV位置峰值9.599853366654507e−10 m、旋转0。冻结M0传播旋转峰值1.1176869579481457e−6 rad。

| 停发row / completed | root线速度范数m/s | root角速度范数rad/s | 旧完整1e−4 | AGV相对row83漂移µm |
|---|---:|---:|---|---:|
| 84 / 86 | 7.08909584163e-05 | 5.92401555653e-05 | PASS | 0.101789605811 |
| 85 / 87 | 5.82750787961e-05 | 0.000109299193373 | FAIL | 0.122027151734 |
| 86 / 88 | 6.14332836586e-05 | 8.04313872365e-05 | PASS | 0.128211328636 |
| 87 / 89 | 6.51496472119e-05 | 0.000159626371834 | FAIL | 0.132142826174 |
| 88 / 90 | 5.11074717573e-05 | 0.000126706930999 | FAIL | 0.241625833768 |
| 89 / 91 | 0.000177341225966 | 0.000308622154248 | FAIL | 0.133325495467 |
| 90 / 92 | 6.95498573198e-05 | 0.000173285939346 | FAIL | 0.128620545166 |
| 91 / 93 | 0.00022647578043 | 0.000369947014563 | FAIL | 0.243683388324 |

停发窗内仅rows84/86（completed86/88）合格，2个观测、0个内部连续pair。全93样本的旧合格completed为 `[6, 80, 81, 82, 83, 85, 86, 88]`，全程邻接pair为 `[(80, 81), (81, 82), (82, 83), (85, 86)]`，与停发窗计数不可混用；其中(85,86)跨row83→84边界，不属于8个停发观测内部pair。该并列观测不改变motion-start谓词，也不构成121样本PARK或稳定扫描。

### 原始守卫、来源和controller连续性

原空间/FK/J/瞬时twist、完整geometry/envelope、关节/trust、接触、authored mount及目标source一致性93/93通过，92个相邻对原运动门通过。下列全段峰值包含初始化第一可比较对；阈值不放宽。

| 量 | 实际峰值 | 原门 |
|---|---:|---:|
| root线速度m/s | 0.00567718189418 | 0.100005 |
| root角速度rad/s | 0.000660022146397 | 0.150005 |
| 位置增量m | 4.6842142144e-05 | 0.000843333333333 |
| 旋转增量rad | 3.73561721828e-07 | 0.00126 |
| 线加速度m/s² | 0.0823465331512 | 0.1012 |
| 角加速度rad/s² | 0.0749025920787 | 0.3012 |
| carrier native/FD线范数差m/s | 2.53798583712e-10 | 0.0017 |
| AGV native/FD线范数差m/s | 0.000501625817855 | 0.0017 |
| AGV native/FD角范数差rad/s | 0.000704486992077 | 0.0025 |

禁止配对力峰值0 N（原门仍0.1 N）；net ground/constraint force并非全0，未混作禁止接触。93次位置target和93次速度target getter共1116标量均fresh MATCH，实际本次为0，但代码从当前source/native读取并冻结，没有历史零数组输入。controller对象 `0x2115dcf1840`、initial/previous/trust始终相同，generation0；实际|q|max=0.0022694612853229046 rad、|dq|max=0.03653302043676376 rad/s，原drive仍作用，不能称arm完全静止。83个setter均仅carrier，禁止写入项全0。

93对合法owner entry/exit、78次有完整前次退出的串行线程迁移、rejections/真实重入/exit记录错误0；没有通过最终busy=false替代entry/exit证据。first_failure=null，最后good与observed均completed93，最后原生测量t=0.7750000404193997 s；drain completed94/t=0.7833333741873503 s不补采数据。

### 紧凑封存、实际资源收口和预算

仅一次App：2026-10-20 09:17:59.693 +08:00记录process_created，owned-tree 45.156 s；constructor12.953 s，停止态Stage11 updates/9.437 s，PLAY94 outer updates/18.125 s。outer update与physics单独计数；physics94=init2+measurement91+drain1、started=completed=94、pending0。各项均在本轮3/2700、单树900、constructor180、Stage120/120、PLAY240/120、close60、physics99上限内。

停止计时从42.797 s的实际closing起点开始，到所属树全退出2.359 s；停止意图到主线程接收0.125 s，到app.close调用0.297 s。原始最后样本落盘约0.031 s、compact seal约0.031 s；owner释放后才交付主线程stop，随后STOPPED/source清理返回。43个PID+creation identity均自然exit0（CORE11、AUX30、UNKNOWN2）；Conda/target/supervisor退出码均0，force事件文件为空，最终残留0。`CORE_NATURAL_EXIT_PASS`、`RESOURCE_CLOSEOUT_PASS`；不是把核心强杀改称helper回收。

私有整个App退出采用IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF：原views/订阅释放、tensor restore及tensor API release返回；不在关停中重新开启Fabric。app.close调用前标记已记录，entry返回状态NOT_OBSERVED，Python返回与post-close clock仍UNKNOWN；外部自然退出不补造Python尾部。外部独立重建在owned remainder=0后耗时9.938 s，不属于仍存活进程树预算，也未延后close计时。

`probe_trace.jsonl`=24,451,010 B，`probe_result.json`=110,723 B，`result.json`=390,392 B，summary build3次、full_history_summary_build_count0、seal1次。原始动态数据只由journal持久保存；runtime/probe/result没有重新内嵌完整93行。进程结束后的supervisor统计3,647,762 B及本轮CSV/JSON属于独立分析材料。

### 发生过的修复、保存边界和未运行项

本轮真实App没有失败或复测。实施/CPU期修正包括：120 Hz entry校验与新95/99计数接线、原tracking参考点及mount门精确保留、before/return/exception序列绑定、失败raw/计时封存、frozen target schema的native_mapping_metadata、监督器完整/partial源复放，以及补齐旧drive入口源码的CPU覆盖；统一登记在repair journal，未改物理条件、D/N、窗口或阈值。

关闭后发现原supervisor外层继承字段`comparison_status=COMPARISON_UNKNOWN`，而同一文件的`transfer_validation.native_target_evidence.comparison_status=SAMPLED_NATIVE_TARGETS_MATCH_SOURCE`、93份raw复算全MATCH。原因是父类读取旧`target_evidence`键，新reviewer使用`native_target_evidence`。只修正新helper的outcome字段映射，做针对性CPU检查并另存offline_outcome_correction侧证；原result、supervisor、raw、ledger与执行源码snapshot保持，不重新采集物理数据。旧外层`readiness_established=false`、runtime全程`OBSERVED_PAIR`、停发窗2/0具有不同/旧兼容语义；本报告以逐样本重算和明确窗口为准。继承的`evidence_clocks.last_valid_readiness_clock=null`未用于新准入或资格；不能把该旧bookkeeping字段当作不存在合格观测。

该关闭后修正的针对性 CPU 为独立 **1方法 PASS**，不并入冻结前56/95计数；再次完整 raw replay 用时15.140 s，errors=[]、seal/source/83次消费及91行响应均通过。修正侧证断言外层 outcome 唯一差异为 comparison_status，原通用 readiness 和所有旧资格字段保持。侧证 SHA256 为 `cd3f40423b93f99e136b36e39db43a00d92903fdadcbf3c270bd87fa6e925ada`。

旧共享源码仅三处窄改：shared supervisor新增显式profile分派、role-aware cleanup精确allowlist新增本case、compact timing增加默认仍严格的require_final_sample参数；新失败分支可没有成功终点样本标记，但所有实际存在的标记pair及原seal/stop/cleanup顺序仍必须通过。旧_zero_writes保持原样。冻结快照保留App当时源码，关闭后仅新outcome投影及相应测试存在注明的离线修正，不声称当前每个源码hash都等于运行快照。

最终仅对直接保护清单核验：22份installed、30份资产、35份直接历史材料、真实user.config的hash/size/mtime、HEAD/index保持；47项原直接source/navigation基线中，仅上述三处shared源码和两份局部导航允许变化。新增6份正式源码/4份测试、repro/本报告单列。`TASK_PROGRESS`以新状态前缀保留原文字节，REPORT_INDEX仅更新本主题当前入口和日期。未执行Git写操作、installed修改、资产修改或用户其他进程清理。

`final_integrity.json` 已执行并为 PASS：unexpected_changed=[]、failures=[]、cached_diff为空、原TASK_PROGRESS字节后缀保持。HEAD=`b8c04d87db4eb720e845b4ebe794761f44d59ea5`；index SHA256=`b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`。此处只覆盖直接清单，不宣称整个原工作区字节未变。

**到此停止，待审阅。** 结论仅当前配置、2 mm world-X纯平移、固定四区间native速度及八停发观察；不证明任意姿态/路径、长期稳定或实机安全。旧fresh readiness未修复，旧c6…11后回落、旧CORE124、四步compact关闭限定和原Fabric-on R1历史保持。旧120tick且至少5 mm/5 mrad完整机制、PARK/NAV、旋转、Scanner/Camera采集、MRTA/学习/训练/checkpoint/实体设备均未运行，不自动启用下一阶段。

## 正式源码及复用边界

本轮使用显式新入口与新 profile，不把历史四样本或六十样本的零 carrier-write 合约放宽。以下为新实现的职责划分；具体源文件冻结值及 combined CPU 结果见本轮 admission、原执行snapshot与最终完整性证据。

| 文件 | 本轮职责 | 与既有路径的关系 |
|---|---|---|
| [S/_cr12_identifiable_translation_contract.py](../../../../../../../../scripts/environments/_cr12_identifiable_translation_contract.py) | 固定常量、manifest、轨迹编译、当前/前一有效 source receipt、运动 admission、逐样本响应及完成计数 | 正式纯 NumPy 模块；不导入日期目录脚本，不创建 native 对象、不推进 physics、不调用 getter/setter |
| [S/_cr12_identifiable_translation_adapter.py](../../../../../../../../scripts/environments/_cr12_identifiable_translation_adapter.py) | 唯一 carrier mutation port；初次实际 q 创建只读控制器；冻结 native arm targets；紧凑当前记录 | 复用原 `DriveEvidenceNumpyAdapter` 的同 view getter、复制、metadata、映射与 source comparison；不修改旧 adapter 默认接受范围 |
| [S/_cr12_identifiable_translation_runtime.py](../../../../../../../../scripts/environments/_cr12_identifiable_translation_runtime.py) | 原 serial owner 中的初始化、P0..P82、91 行、首次失败停止、紧凑 seal | 显式替换旧四/六十样本结束检测；复用原 identity/clock/空间/关节/接触/geometry/closeout 机制，不新建 physics 主循环 |
| [S/_cr12_identifiable_translation_supervision.py](../../../../../../../../scripts/environments/_cr12_identifiable_translation_supervision.py) | 进程结束后的严格重建和独立数值复核 | 从原始 getter packets、实际 setter before/return/exception、clock 和静态 plan 重建；不把运行时 `passed` 字段当最终证明 |
| [S/run_cr12_mounted_identifiable_translation.py](../../../../../../../../scripts/environments/run_cr12_mounted_identifiable_translation.py)、[S/supervise_cr12_mounted_identifiable_translation.py](../../../../../../../../scripts/environments/supervise_cr12_mounted_identifiable_translation.py) | 明确入口、冻结来源、预算、process tree 与 closeout | 仅新 profile 激活本轮有限 carrier 写权限；旧入口和旧任务历史结果保留 |
| [Q/test_cr12_identifiable_translation_contract.py](../../../../../../test/test_cr12_identifiable_translation_contract.py) | 正式纯函数的迁移、边界及负例测试 | 日期目录只作为只读输入 oracle；结论来自当前正式函数的执行，未调用旧 oracle 的 `evaluate()` 或复用其 `passed` |
| [Q/test_cr12_identifiable_translation_runtime.py](../../../../../../test/test_cr12_identifiable_translation_runtime.py)、[Q/test_cr12_identifiable_translation_supervision.py](../../../../../../test/test_cr12_identifiable_translation_supervision.py) | 真实项目调用端口的 CPU doubles、首错前缀、compact 重建和监督分支 | 这些测试仍是 CPU fixture；其最终执行数量和结果由 combined CPU 记录提供 |
| [Q/test_cr12_identifiable_translation_entry.py](../../../../../../test/test_cr12_identifiable_translation_entry.py) | 新入口显式分派、120 Hz、83/91及95/99上限接线 | 与直接受影响的旧入口/default隔离检查一起纳入合并CPU记录 |

源审阅已核对新 runtime/adapter 中不存在独立 App/physics loop、额外 native view、root/joint state writer 或 force/torque writer。新 guard writer 禁止 `prepare/submit`；其职责仅是执行原 `RootMotionWriter._check_spatial`、`_check_base_motion_limits`、原 tracking 和 FD 判据。唯一允许的原生 mutation 是原 CPU NumPy carrier `RigidBodyView.set_kinematic_targets`，须同时通过 adapter 与 runtime 的一次性 scope、参数对象身份和固定 target index 校验。

本轮手臂策略是 `UNCHANGED_AUTHORED_TARGETS`。controller 在第一份实际 native q 上只初始化一次；后续初始锚点、previous、trust、generation 和完整 controller state 持续与首次状态比较，generation 保持 0。`propose`、`commit`、q_ref freeze、hold、joint target、root pose/velocity、joint state 和外力/外力矩写入不进入允许路径。历史 native target 恰为零不是本轮常量：每个新 App 都从当前 pre-PLAY composition 和两项实际 native getter 建立 MATCH，再冻结当前 position/velocity 数值、映射和身份；任何后续变化立即拒绝。

两项 getter 的完成条件已比历史采集任务更严格：顶层 `comparison` 与 `protocol.comparison` 均由当前 `comparison_contract()` 构造，`equality_required_for_capture_completion=true`、`equality_required_before_motion=true`，不存在沿用历史“采集完成不要求相等”的矛盾字段。局部 manifest 一致性检查通过时的 manifest SHA256 为 `8345bb6d6dbc97761f60f1068fb80a8bbd619dc17dec5bb2f6efc4819d3821d6`；这是 manifest 内容哈希，不是 Python 文件哈希，最终执行源仍以 admission 绑定为准。

## 实际输入、参考点及同一时钟

原 provider 读取路径继续是独立 native getters，不取 `robot.data` command cache 或提交目标作为 actual。carrier 使用原 `get_transforms/get_velocities/get_coms`；articulation 使用原 `get_root_transforms/get_root_velocities/get_link_transforms/get_link_velocities/get_coms/get_dof_positions/get_dof_velocities/get_jacobians`。两项 drive target 使用同一 articulation view 的 `get_dof_position_targets/get_dof_velocity_targets`。返回后立即复制，再记录 raw dtype/device/shape、getter 成功或异常及部分前缀；没有由后读覆盖前读的共享缓冲假设。

| 输入/证据 | 来源及格式 | 正式处理和约束 |
|---|---|---|
| Carrier pose | 原 NumPy getter，float32 `[1,7]`，XYZ + XYZW | actual B0；有限、精确 float32，初始 XYZ 各分量绝对值不超过 1 m；保留真实 quaternion，包括等价 q/−q 的原始符号 |
| Carrier velocity / COM | 原 getter，float32 `[1,6]` / `[1,7]` | raw COM twist 和局部 COM 保留；转换为同一 carrier link origin 的 world twist |
| Articulation root / 7 bodies | 原 pose、COM velocity、COM getters；body/joint 路径及索引独立映射 | root、AGV 和其余 arm links 的来源保持可追溯；不得用 carrier command 填充 AGV actual |
| q/dq/J | 原 `[1,6]` q/dq；floating Jacobian 原 layout 及映射 | 使用实际值检查关节 limits/trust、FK/Jacobian 和 instantaneous twist，不回写控制量 |
| Arm native targets | 两项实际 getter，各 float32 CPU ndarray `[1,6]` | 必须完成 mapping、joint type/path、一次单位转换及固定量化比较；freeze 后逐样本精确相同 |
| Pre-PLAY composition | 当前已加载 Stage、STOPPED 状态、真实属性解析 | authored/fallback/blocked/missing、值和 property stack 原证据保留；不以缓存或资产文件存在代替当前 Stage |
| Clock / owner / identity | 原 pre/post counters、completed time、Stage/PLAY/view/body 和 serial owner | 每个合法采样处于 `OUTSIDE_STEP`，pending=0；相邻 completed index 精确 +1，时间差 H 的误差不超过 1e−12 s |
| Contacts / geometry / parameters | 原 mounted guard 与 admitted native 参数 | 必须实际调用成功，才可形成 source receipt；不能以任意 fixture boolean 跳过检查 |

这里的 CPU NumPy 是原生 tensor 前端和返回数组的设备事实，不表示关闭 GPU dynamics。当前安装路径 `C:\isaacenvs\isaac45_harl\Lib\site-packages\isaacsim\extsPhysics\omni.physics.tensors\omni\physics\tensors\impl\frontend_np.py` 的 `FrontendNumpy` 明确使用 `device="cpu"`、TensorDesc device −1 和 contiguous float32/uint32；对应 `api.py` 提供本轮使用的 getter 与 carrier setter。此处只读取安装源码，未修改 site-packages。

同点速度语义复用仓库现行 `S/_cr12_mobile_native.py::com_to_link_twist`，并与本地 `source/isaaclab/isaaclab/assets/articulation/articulation_data.py`、`rigid_object/rigid_object_data.py` 的 COM/link 转换路径一致：

`v_link_world = v_COM_world − ω_world × (R_world_link · c_link)`。

FD 比较使用同一 link origin 的连续世界位姿和原 `interval_twist`：线速度为位置差/H；角速度为 `R_current · R_previousᵀ` 的世界旋转向量/H。carrier、AGV 与 root 分别保留自身 raw COM、转换后 link velocity 和同点 FD；不混用 COM 与 link origin，不用 mixed 6D norm 充当线速度或角速度阈值，不做相位拟合、平滑或用 FD 冒充 native velocity。

## 有界初始化与固定轨迹

初始化最多四个实际 completed interval，第一份样本不能构造虚假的 step 0/previous。最早在 completed b=2、最迟 b=4，由当前和前一合法样本形成真实连续对。两份 source receipt 均绑定自己的 sample clock、identity、严格递增的 owner token、OUTSIDE_STEP/pending=0 和已执行检查项。纯函数可以拒绝缺项或不一致的 receipt，但 receipt 本身不是 native 真伪鉴别器；真实性仍由受控 getter/owner 端口和外部 raw 重建建立。

admission 保留原相邻运动门，并对 carrier 与 AGV 各自的 world link-origin 原生速度独立应用以下残余预算：

`a_q + ||v|| / H + 2 ε_v / H ≤ 0.1 m/s²`

`||ω|| / H + 2 ε_ω / H ≤ 0.3 rad/s²`

其中 `H=0.008333333767950535 s`，`a_q=0.02941398658447769 m/s²`，`ε_v=ε_ω=5e−6`。旧 `1e−4 m/s / rad/s` readiness 仅记录，不替代上述 admission，也不自动形成 PARK。允许的原 forbidden-contact-pair 上限仍为 0.1 N；未增加“必须严格零接触力”的门。

admission 在同一 owner 冻结实际 `B0` 与 `M0=inv(T_C0)·T_A0`，随后编译 world-X `D=0.002 m`、`s(u)=10u³−15u⁴+6u⁵` 的 80 个移动区间。P0 保持初始 pose；P1..P80 使用固定曲线；P81=P82=P80。目标为 contiguous float32 `[1,7]`，indices 为 contiguous uint32 `[1]=[0]`，姿态全部保持初始四元数。正式编译重算 finite/layout、单调 X、YZ/姿态不变、repeat、末尾速度/加速度、实际 float32 command velocity/acceleration 和量化上界；运行时将 plan 数组设为只读。

全域初始坐标绝对值不超过 1 m 的量化加速度上界固定为上述 a_q；command acceleration 仍要求不超过 0.05 m/s²。历史 v2 输入在 CPU 迁移测试中用于逐字节比较 targets、offsets、design、velocity、acceleration 五项数组；真正运行时不取历史 B0，也不从 R_plan 导入生成器。

| 观察时点 | 实际 completed clock | 已消费目标 | 本 callback 末端允许提交 |
|---|---|---|---|
| Admission baseline | b，仍属于初始化 | 无 | P0 |
| Row 1..80 | b+1..b+80 | P0..P79 | P1..P80 |
| Row 81 | b+81 | P80 | P81 |
| Row 82 | b+82 | P81 | P82 |
| Row 83 | b+83 | P82 | 无；冻结 stop baseline |
| Row 84..91 | b+84..b+91 | 无新提交 | 无 |

因此目标提交为 83 次、实际测量为 91 个区间、stop window 为 8 个真正无提交区间；最大采集 4+91=95，另容许最多四个 drain completed interval，总数不超过 99。drain 不混入测量或 stop readiness。b=2、3、4 三种 admission 的全部索引均由纯函数测试覆盖。central target indices 39..42 对应实际 rows 40..43；不能把相对 target index 当 absolute physics clock。

## 原门与新增响应门同时保留

| 检查 | 本轮要求及参考点 |
|---|---|
| 原空间及模型 | root-AGV 位姿 10 µm/10 µrad；root/body COM twist 一致性、FK、Jacobian、instantaneous twist 原阈值；每步实际 q/dq、limits/trust、参数、contact 和 geometry/envelope |
| 原 carrier 与 root tracking | 各自直接对本次 command carrier pose，500 µm/1 mrad；rows 84..91 继续对 final target 检查 |
| 原 authored mount | actual carrier 与 actual articulation root 之间 500 µm/1 mrad；再独立检查 root-AGV 10 µm/10 µrad，不擅自收紧为额外 carrier-AGV 500 µm |
| 原实际运动 | root/AGV link-origin 原生速度、实际位姿增量及原生相邻加速度均保留原方法与 allowance；线/角速度上限分别为 0.1+5e−6 m/s、0.15+5e−6 rad/s；线/角加速度比较上限为 0.1012 m/s²、0.3012 rad/s² |
| 原 same-point native/FD | carrier、AGV、root 按各自连续实际位姿比较；线速度范数差 ≤0.0017 m/s，角速度范数差 ≤0.0025 rad/s，不以 tracking tolerance/H 放宽 |
| 每次 target consumption | P0..P82 后恰好一个实际 physics boundary；carrier actual 对 consumed target ≤1 µm/1 µrad；return 本身不证明消费 |
| 冻结 M0 传播 | 所有实际观测按 `T_C(actual)·M0` 预测 AGV，平移误差 ≤50 µm、旋转误差 ≤1 mrad；M0 只能在 admission 冻结一次，禁止每步 recenter |
| 工程预算 | 四端位置 allowance 固定 20 µm，另计算完整 SE(3) 安装平移杆臂引起的 `2 sin(5e−6)·||M0.translation||`；50 µm 剩余预算必须为正。此预算不是测得的物理精度 |
| Central witness | rows 40..43 四行的 carrier 和 AGV `FD_x≥0.0034 m/s`，且同点 native-to-FD 范数差仍 ≤0.0017 m/s；位姿移动但 native velocity 全零不能通过 |
| 协议 endpoint | Row 83：AGV/carrier 有符号 X 位移比在 [0.9,1.1]，二者方向为正，carrier 实际 D 与 float32 planned D 在消费容差内，横向偏移 ≤50 µm |
| Stop window | Rows 84..91 相对冻结 row83 的 carrier 与 AGV 漂移 ≤50 µm/1 mrad；同时保留原 tracking/运动/FD 门；不以最后一次 setter return 代替八次观测 |

row81、row83、row91 均保留独立 endpoint 数字。协议 endpoint 资格由 row83 决定；row91 另受 stop drift 和原运动门约束。旧 readiness 合格样本与真实连续合格 pair 分开计数：八个 stop 样本最多形成七个 stop 内部连续 pair，不能把样本数直接命名为 pair 数。

保留原 authored mount 与 root-AGV 两个门的专门边界测试使用 carrier-root 496 µm、root-AGV 9 µm，因此 carrier-AGV 为 505 µm。它应通过原门；不能因多加 carrier-AGV 500 µm 门而被拒绝。其 original root target tracking 仍记录 496 µm，而冻结 M0 propagation 为 0，明确证明 M0 没有替换原 tracking 参考点。

## 已执行的局部 CPU 检查及明确限制

正式 contract 的局部检查使用以下真实命令，从仓库根执行：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'source/isaaclab_tasks/test/test_cr12_identifiable_translation_contract.py'
```

该局部运行结果为 **7 个 unittest 方法 PASS**，unittest 记录 3.776 s，工具 wall time 5.81 s。随后仅修正 profile 顶层 comparison 一致性，执行固定环境轻量 import/assert，确认顶层与 nested comparison 相同且两项 equality_required 均为 true，结果 PASS。后者未改变数值 helper；最终整组56方法/95子例及源码冻结绑定已在前文列明，局部七项不等同于全组数量。

| 局部输入矩阵 | 实际调用 | 覆盖与限制 |
|---|---|---|
| 2 个正向 NOMINAL_MODEL | 正式 `response_metrics`，每模型 91 行 | 一种 native velocity 为区间平均，另一种为解析 quintic endpoint derivative；都检查四个 central 行和八个 stop 行。说明接受合理端点速度差，不能证明真实 PhysX 传播 |
| 8 类 admission 负例 | `admission_metrics`、`source_pose_metrics`、`unchanged_arm_state` | AGV residual 超限、carrier residual 独立超限、冻结 targets 变化、INSIDE_STEP、原 mount 不安全、1 ns 时间误差、controller generation 变化、previous geometry 检查缺失 |
| 20 类 response/协议负例 | 当前正式 response/admission/receipt/count 函数 | 包括实际运动形状、clock/identity、静态 M0、native velocity、stop 和旧小信号漏洞；完整分类如下 |
| Fresh B0 / 编译边界 | `compile_trajectory` | v2 五项数组字节相等，初始 x 为 −1/−0.5/0/0.5/1 m，非恒等 quaternion 及 q/−q 保留，非 float32 精确值/NaN/域外值拒绝 |
| Clock/完成范围 | `row_contract`、`completion_counts` | b=2/3/4 的完整 83/91/8 映射、95 采集/99 总上限；少 return/consume/measurement/stop 不可计 complete |
| Receipt 严格性 | `source_receipt_metrics` | 拒绝仅含 `passed/source_state_valid=true` 的伪标签、bool owner、pending=1、缺失检查及时间错配；不声称纯函数能认证任意原生数据来源 |

20 类负例的具体分组为：五类数值运动（carrier 动而 AGV 静止、仅历史被动尺度变化、反方向、半增益、旧 mount/tracking 可容忍的 15% 滞后）；四类 receipt 缺项（提交 cache 充 actual、native velocity 参考点未知、缺实际 hard checks、真重入缺合法 owner 检查）；四类 clock/identity/owner（陈旧 clock、错 Stage/view、错 body、owner 不递增）；逐步改写 M0；位姿移动而 native velocity 全零；stop 窗口额外提交；stop 后共同漂移；以及旧 5 µm 单步、100 µm 单步、5 µm 配 83 提交调度三种小信号/加速度输入。

其中四类 receipt 测试有意只证明“正式 receipt consumer 拒绝缺少实际检查凭据”，不宣称通过 synthetic flag 就能识别所有 cache 或线程重入。真实项目端口如何产生这些凭据，由 runtime/adapter 的受控调用及独立 reviewer 测试覆盖。负例模型仅是 `NOMINAL_MODEL`/纯 CPU 构造，没有向物理对象注入这些运动，也没有把历史被动变化与命令叠加后冒称 actual dynamics。

本轮源审阅发现并在冻结前修正的两项语义风险是：将 original root target tracking 的参考点从 carrier command 改为 command×M0 会改变旧门；额外对 carrier-AGV 直接施加 500 µm 会比原 carrier-root 加 root-AGV 两门更严。正式函数现已采用前文所述原参考点，七项测试包含针对性回归。另修正顶层 manifest comparison 继承旧字段的问题。以上属于实施期源码修正；不伪造未发生的 App 失败或 CPU 失败记录，也不替换后续真实 attempt 的首次失败。

## 证据、停止及结论边界

源码审核确认首次 guard/response 失败会停止后续协议推进并保留当前 raw/partial prefix；参数、源或身份尚未完整验证的样本不能因数值可读而被写成完整响应通过。一个完整 source acquisition 因物理 response 失败仍可保留其完整 source 数据，但 protocol status 必须为失败。setter 调用前记录、尝试次数、正常返回次数、异常、下一 boundary 消费观察和通过次数分别计数；setter 正常返回 None/False 与 target 被消费均不是同一事实。backend hook 抛错时，内层 native 正常返回计数与外层 adapter hook 正常返回计数也可能不同，失败前缀不得强行合并。

静态 source、参数、B0/M0、compiled plan 仅落一次；每步 raw getters、targets、clock 和比较数据写入 durable journal。执行进程只持有当前/必要上一样本、计数和小型 endpoint 状态，summary 不再反复复制完整历史、重读 native 或重算全历史统计。seal 必须绑定完整 durable prefix；不完整 seal、文件写入失败、partial getter 或 forced closeout 都不能转换为 protocol PASS。external reviewer 在原始记录之外独立重建和计算，而非只查看 execution JSON 的 PASS 字样。

SOURCE 审阅和 CPU fixture 结果是本轮 Codex 的实施检查，不是外部 GPT 已审阅验收的声明，也不代替 real-runtime 资格。本轮受控 real Isaac runtime 通过的是本 profile 的有限平移和停发观察，不等同真实硬件 integration。历史六十样本 raw、历史 closeout FAIL 和既有四样本 compact closeout 的有限 PASS 均保留各自证据域；本轮结果不得倒写历史。

本轮最外层预算是最多三个 fresh App、累计 owned-tree wall time 2700 s，每个 owned tree 900 s；constructor 180 s，stage 120 updates/120 s，PLAY 240 updates/120 s，closing 60 s 且位于每树 900 s 内。本轮监督记录确认实际仅1次、无物理失败/强制终止、所有child exit0，未使用工程恢复App。物理 admission/response 真失败不能换条件重试筛选成功；未完成完整协议时只能给出有界前缀和失败边界，不能从 CPU 正例补足真实缺测。

## 辅助证据对应表

| 结论/检查项 | 文件位置 | 关键字段或定位 | 用途及限制 |
|---|---|---|---|
| 正式纯数值合约 | [S/_cr12_identifiable_translation_contract.py](../../../../../../../../scripts/environments/_cr12_identifiable_translation_contract.py) | `compile_trajectory`、`source_receipt_metrics`、`admission_metrics`、`response_metrics`、`profile_manifest` | 固定算法/阈值；不证明 native 来源或实际运行结果 |
| Carrier-only mutation / authored arm continuity | [S/_cr12_identifiable_translation_adapter.py](../../../../../../../../scripts/environments/_cr12_identifiable_translation_adapter.py) | `ActualOnlyController`、`submit_carrier_target`、`capture_drive_targets` | 源码允许路径和目标冻结；实际83次carrier提交及零禁止写入见本轮raw |
| 83/91 执行与原安全门 | [S/_cr12_identifiable_translation_runtime.py](../../../../../../../../scripts/environments/_cr12_identifiable_translation_runtime.py) | `TranslationGuardWriter`、`callback`、`submit`、`_complete` | 源码索引、首次失败和停止行为 |
| 原生参考点和读取语义 | [S/_cr12_mobile_native.py](../../../../../../../../scripts/environments/_cr12_mobile_native.py)、[S/_cr12_kinematic_carrier.py](../../../../../../../../scripts/environments/_cr12_kinematic_carrier.py) | `NativeBaseProvider.read`、`com_to_link_twist`、`CarrierNativeProvider.read` | raw COM 到同点 world link velocity 的固定转换 |
| 本轮局部 CPU 迁移 | [Q/test_cr12_identifiable_translation_contract.py](../../../../../../test/test_cr12_identifiable_translation_contract.py) | 7 test 方法；2 正模型、8 admission/20 response 分类 | 当前正式函数的有限输入矩阵；日期 fixture 属本机只读测试依赖 |
| 只读批准设计输入 | [R_plan/trajectory_v2.json](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/trajectory_v2.json)、`admission_checks_v2.json`、`response_current_source_binding.json` | v2 固定曲线、预算与 source binding | 历史设计 oracle；不能充当本轮 B0 或真实响应 |
| 合并CPU/源码准入 | [R/repro/cpu_translation_01.json](../../../../../../../../logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/cpu_translation_01.json) | 56方法/95子例、source_sha256与源稳定性；cpu_translation_01.txt保存方法清单 | 本轮可核验材料；logs仅本机 |
| 实际运行输入与命令 | [R/attempt_01/preflight.json](../../../../../../../../logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/attempt_01/preflight.json) | 107输入/真实配置及保护绑定；command.json是实际child argv | 本轮可核验材料；logs仅本机 |
| 原始getter/提交/响应 | [R/attempt_01/probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/attempt_01/probe_trace.jsonl) | journal_sequence、mounted_native_getter、target_before/return、93个sample与91个response | 本轮可核验材料；logs仅本机 |
| 实际独立复核和关闭 | [R/attempt_01/supervisor_result.json](../../../../../../../../logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/attempt_01/supervisor_result.json) | 16个completion gate、transfer_validation、roles、exit/force/budget；原外层comparison映射缺陷保留 | 本轮可核验材料；logs仅本机 |
| 逐区间CSV | [R/repro/analysis_01_01.csv](../../../../../../../../logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/analysis_01_01.csv) | 93行含2初始化+91测量；absolute/relative/target、actual/FD、所有门及raw sequence | 本轮可核验材料；logs仅本机 |
| 逐区间JSON | [R/repro/analysis_01_01.json](../../../../../../../../logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/analysis_01_01.json) | 原字段向量、recomputed metrics、B0/M0/终点/first-last、原文件hash | 本轮可核验材料；logs仅本机 |
| 关闭后字段修正 | [R/repro/offline_outcome_correction.json](../../../../../../../../logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/offline_outcome_correction.json) | 原artifact与before/after源hash、针对性CPU、明确投影纠正；不追加App | 本轮可核验材料；logs仅本机 |
| 单一新App账本 | [R/repro/app_ledger.jsonl](../../../../../../../../logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/app_ledger.jsonl) | 仅attempt01 reserved/process_created/completed，1/3与45.156/2700 | 本轮可核验材料；logs仅本机 |
| 单一修复日志 | [R/repro/repair_journal.jsonl](../../../../../../../../logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/repair_journal.jsonl) | 实施/CPU修复和关闭后普通字段投影，旧产物不覆盖 | 本轮可核验材料；logs仅本机 |
| 最终直接保护核验 | [R/repro/final_integrity.json](../../../../../../../../logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/final_integrity.json) | installed22/资产30/历史35/真实配置/HEAD/index及允许source/nav差异 | 本轮可核验材料；logs仅本机 |

