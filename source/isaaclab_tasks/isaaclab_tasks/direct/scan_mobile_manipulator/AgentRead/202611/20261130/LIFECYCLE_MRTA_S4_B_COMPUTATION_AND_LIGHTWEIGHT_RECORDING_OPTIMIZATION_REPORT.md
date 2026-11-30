# S4-B 单环境计算与轻量记录优化

2026-11-30 · `main@7620f5f3740ea86403d85f2a2ec5964d23cbbd02` · 待 GPT 审阅

## 结论与证据范围

三机联合几何的单次侧输入构造从 54 次降到 9 次。Full 的 measured 成功行现在用两个真实源边界独立复算。Lightweight 接到原生产工厂，每个完整 D12 发布一个可恢复的记录块。相同 CPU 业务输入在两种模式下产生相同的四次完成、释放、失败配对、接手和奖励。历史 P1 的三机 120 拍在 CPU 投影后占 180,736 B（含封口时最近真实指令及反馈的源引用和目标读数）。当前分类为 **S4-B-COMPUTATION-AND-LIGHTWEIGHT-RECORDING-OPTIMIZATION-INTEGRATED-CPU-VERIFIED-AWAITING-GPT-REVIEW**。

|证据级别|本轮能支持的结论|
|---|---|
|SOURCE VERIFIED|追踪了父子入口、执行工厂、Bridge、Authority、Camera、独立读者及学习记录消费者。|
|IMPLEMENTED|几何局部复用、Full 双时钟成功记录、Lightweight、D12 发布及有条件的扫描导出已接入。|
|CPU EQUIVALENCE VERIFIED|历史定点几何逐结果一致，Full 新旧行可复算，CPU 事务夹具完成、失败和重分配结果一致。|
|CPU PERFORMANCE MEASURED|下表给出同机同输入的 CPU 时间、字节数及写盘次数。|
|NATIVE NOT RUN|本轮 App、Physics、真实扫描、训练、优化器更新及 checkpoint 写入次数均为 0。|

S4-A 和 P1 经 GPT 审阅后关闭。P1 历史测得 120 业务拍、10 D12、owned 143.609 s；24 拍详细窗中回调、几何和 Full emit 分别为 809.70、425.79、204.61 ms/拍。S3-C 提供自然执行失败与接手的真实状态参照。保留尚未提交的 P1 探针与接线、A/P1 报告、S3/S2 历史证据。S3、S2、Phase B 维持 CLOSED。[S4-A](LIFECYCLE_MRTA_S4_A_INDEPENDENT_PERFORMANCE_ASSESSMENT_AND_OPTIMIZATION_OPPORTUNITIES_REPORT.md) · [P1](LIFECYCLE_MRTA_S4_A_P1_SHORT_NATIVE_PERFORMANCE_PROFILING_REPORT.md) · [S3-C](LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md) · [S3 收口](LIFECYCLE_MRTA_S3_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md)

## 优化结果与 CPU 对照

|项目|生产接入及减少的成本|CPU 对照|业务与安全语义|保留建议及 Native 缺口|
|---|---|---|---|---|
|联合几何|每次验证内复用 mesh 与 Carrier 侧世界包围盒|三机每类 54→9，四类共 216→36，耗时见下表|每类仍有 9 个本机候选、27 个跨机组合，每组合覆盖 121 对逻辑形状|保留，待实测回调占用及反馈时序|
|Full measured|成功行引用相邻两拍真实 team source|约 152–162 kB→6.2–6.4 kB/行|独立重建 FK、混合候选、阈值及工件结果。失败保留诊断|保留，待 Native 连续流独审|
|Lightweight|在事件所有权复制、完整 policy 诊断及成功几何证据展开前分流|历史 P1 77,826,756 B→180,736 B，保留全频率轨迹|控制、保护、学习输入和结算沿原链路|保留，待实测峰值内存与每拍 wall|
|D12 持久化|每个完整块一次数据文件同步及发布|历史 Full 单 D12 1,937 行→实验 27 行、1 个文件|内存序号与 durable prefix 分开。写失败不会第二次提交 Authority|保留，待 Native 写入与退出回执|
|扫描交付|Lightweight 校验已采集内存，Full 继续原件编码与读回|CPU 单有效像素夹具，Full 六个扫描相关文件合计 1,238,806 B；Lightweight 原件 0 B|正常 ON、采集、OFF、收据与退役；无数据取消另计|保留，待真相机成功扫描和 pre-ON 取消|
|Guard|保留动态守卫，取消部分 Full 专用复制|未对守卫单列节省时间|owner、锁、source、设备状态及重绑检查继续执行|维持现状，收益归因待 Native|

以已提交 S3 的函数作为旧实现，按原独审 checkpoint 索引定位 30、338、642 三个窗口，只读入对应源与候选。每点每侧先预热，再按交替顺序各测 5 次。比较四类生产验证的整个返回结构，包括首次强制重叠拒绝的例外类型、形状路径和数值。一次调用内按具体活跃 pose/variant 和实例身份复用，两次调用的缓存独立。三个源窗口、不同候选与阈值两侧均覆盖。没有跨拍缓存，也没有改变 AABB、接触、法兰/Scanner、工件检查及原阈值。[几何生产者](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) · [跨机检查](../../../../../../../../scripts/environments/_cr12_runtime_support.py)

|Physics step|四类合计，旧中位 [范围] ms|四类合计，新中位 [范围] ms|measured 旧→新 B|投影+编码、解码旧→新 ms|
|---:|---:|---:|---:|---|
|376|187.36 [180.64–530.77]|114.83 [111.17–315.84]|152210→6201|1.937→0.147，1.187→0.056|
|4072|791.48 [750.31–819.96]|584.42 [552.91–619.50]|162191→6282|2.555→0.154，1.582→0.061|
|7720|582.19 [464.20–607.25]|363.22 [357.64–390.71]|154666→6374|2.546→0.162，1.180→0.061|

投影+JSON 编码、解码分别每点 21 次，字节为对同一行外层字段使用同一编码器所得。D12 对照取 P1 第三块原事件，一次预热、三次实测，交替写入同卷新临时目录。旧 Full 1479.59 [1390.15–1870.48] ms、6,737,987 B、1,937 次逐行数据同步；Lightweight 8.48 [7.81–8.50] ms、14909–14918 B、1 次数据文件 fsync 后 write-through 发布。旧 Full 输入包含当时的 measured 展开行；该对照一起包含事件投影、编码、压缩、同步和发布，不能与 Full 行节省重复计入。它没有计量减少上游对象构造的独立耗时。未测得同负载 Native 端到端加速比。[测量原值](../../../../../../../../logs/scan_assignment/20261130_s4_b/cpu_metrics.json) · [可复现实验](../../../../../../../../logs/scan_assignment/20261130_s4_b/repro/bench.py)

## Full 双时钟证据

生产者保留上一拍和当前拍 `m2_source_boundary` 的实际 Journal 返回序号；`compact_measured_v2` 持有 prior/current 的 step、sim_time、sequence，原事件保留候选、phase、q 和 carrier 信息。只有成功、字段完整、两个时钟按原精度相邻且引用有序，才进行此投影。异常或不完整输入走完整诊断。独立数值读者从流中获取相邻源，核对两个序号和时钟，核对当拍候选对应的实际 q 与 carrier，再重算联合几何与工件摘要。真实样本旧行、新行都通过，错引用、缺引用及错拍被检出。历史 `compact_pass_v1`、`full_diagnostic_v1` 仍由原格式消费。Full 每行同步和原始扫描文件沿用原合同。[运行时](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [独立审阅器](../../../../../../../../scripts/environments/review_cr12_formal_servo.py)

## 两种模式、实际数据与耐久性

- **入口与身份。** surface 父入口支持 `--recording-mode full|lightweight`，冻结到配置，经 child 重建，实际执行工厂选择 writer。bounded on-policy 配置和 CLI 使用相同选择，未显式选模式的旧配置仍走 Full。外部提案、baseline 由原方法提供；现有 W1 冻结策略准备入口也可显式选择。首块保存 frozen 配置、episode 目录等身份，可与 run 内的任务实例、配对、seed、资产与源码哈希、M/N、capacity、H 与运行回执关联。配置有 checkpoint 时使用原 checkpoint 来源。未建立的 S5 冻结策略比较入口、任意模型版本与多种子管理仍属未来工作。[父子入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [surface 冻结](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [训练配置](../../../../../../../../scripts/environments/_cr12_bounded_training_config.py) · [实际工厂](../../../../../../../../scripts/environments/run_cr12_carrier_transfer.py) · [W1 准备](../../../../../../../../scripts/environments/prepare_cr12_shared_learning.py)
- **OPEN 与 Authority。** 在 Claim 前保留实际 publication、合法动作、robot/task validity、DVM、forced 与 NO-CLAIM、raw/effective、Resolver 结果与原因、可行性/代价、owner、累计失败配对。外部提案的实体 mask 按实际实体顺序，bounded 采用实际容量 mask。通过 episode、block、binding、receipt、Authority/transition 键关联各次尝试、释放、退役和接手。每个完整块保留业务时长、完成增量、团队奖励和终态。[Bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py)
- **轨迹。** 每次实际 team source 留有 Physics step/sim_time、机器人序号、AGV 和 Carrier 的 WORLD 3×4 刚体矩阵（行主序，平移 m）、六轴 q/dq（rad、rad/s）、Carrier 的 WORLD 线/角速度。按原 120 Hz 取已有源，关联 interval phase 和 binding；每个 episode 独立，发现缺拍或断点只统计已观察段。zlib 压缩的数值 JSON 分块保留原浮点表示，无额外 SDK getter。[投影与读回](../../../../../../../../scripts/environments/_cr12_lightweight_recording.py)
- **发布与恢复。** 单 writer 在锁内分配事件序号。每拍动作、反馈与 handoff 可引用内存事件序号。D12 在 Authority finalize、交付/退役及 pending step 收口后，以序号、前块 SHA-256、block、运行时 wall 和内容 SHA-256 链接。先写独占 partial，检查写入长度、flush/fsync，Windows 同卷 write-through 改名，POSIX 改名及同步目录。文件读者只信连续校验通过的块。seal 与最后业务块分别保存。故障时丢弃未提交的缓冲，保留最后可信块及错误，后续业务结算不重做。阈值前后、短写、同步失败、发布失败、损坏及无封口有 CPU 反例；未实施破坏性掉电实验。
- **分类。** `experiment_status` 区分完整终态、TIME_LIMIT、记录中断、执行失败及只停止收集。逐步读回受损块之前的完整 D12。若投影在产生 partial 前失败，冷启动仅凭块可见中断，具体异常需结合运行结果中的 recorder failure。业务 terminal ACK、记录完整性、Native 进程/资源关闭回执各自独立。中断实例须保留到统计分母。训练的 Collector 有单独的 slot/更新收据，支持已提交物理块与实际学习槽的关联。[训练 Journal](../../../../../../../../scripts/environments/_cr12_training_journal.py)
- **扫描。** 从实际成功 receipt 所持的内存 custody 读取 RGBA、深度与 WORLD XYZ。按原 validator 核对 dtype、形状、哈希、有效深度、点数、测量配置与内外参，记录源帧、generation、Scanner WORLD 变换、绑定与摘要。Full 照常导出并重开。pre-ON 无数据取消只交付取消收据，不产生成功摘要。保留给 preclaim/rearm 的上一次精确收据和成功采集历史；Lightweight 去掉额外退休快照，保留仍有消费者的数组，未测量 Native 峰值内存。[Camera 所有权](../../../../../../../../scripts/environments/_cr12_camera_capture.py) · [团队 Camera](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) · [内容校验](../../../../../../../../scripts/environments/_cr12_rgbd_scan.py)
- **学习。** 采集、固定 K、GAE、reward、terminal/pre-reset 和行为版本沿用现有对象。真实 Collector append 后保存每机 DVM、实际 action、有效 logprob、value、一个集中 Critic 槽和对应物理 prefix；forced 行空 logprob，external 行零 on-policy 样本。update 级读取原本的 actor/critic minibatch loss、actor 已计算 entropy、更新/跳过、学习率、归一化、成本、归档及 checkpoint 身份。已测 CPU 采样与标量观察接线。真实 update、checkpoint 恢复和整次训练吞吐仍待有权限的后续运行。[训练 host](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py) · [actor 标量](../../../../../../../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_event_training_actor_mutation.py)

## 业务等价与论文统计

|数据或指标|实际读回及计算|证据边界|
|---|---|---|
|完成数、进度、makespan|相同 M3/N4 CPU 事务的四块完成增量 [1,1,0,2]，4/4，观测至终态 0.4 s。进度曲线按块初值积分、除以 4，得 0.125 s|这是完成进度 AUC。工件几何覆盖、重建质量需另行定义和采集|
|奖励、截断|四块 reward 为 [0.9996,0.9996,−0.0004,1.9996]，总和 3.9984。P1 的 10 块完成增量全零，1 s、−0.004、TIME_LIMIT，makespan 缺失|两组都遵循 Δ完成数 − 0.004 × Δ业务秒|
|路径、工作量和运输时间|P1 历史源在新格式中有 122 个 team frame，含业务原点后共 121 个连续状态，覆盖 120 个业务间隔。三机各 120 个 ROUTE 间隔；实际 AGV 距离依次 0.002680、0.003336、0.003723 m。逐轴关节总行程见机器结果|相邻实测位置累加，和规划路长、策略 cost_matrix 分列。轨迹/阶段/owner 可分别归集每机运输、执行、等待及完成量|
|提案、竞争与接手|真实 P1 首个 OPEN 三机各有一行合法选择，effective [0,2,3]，on-policy 0。CPU 混合事务有 5 次绑定及精确退役、4 次成功及 1 次无数据取消/Release 与 failed-pair。每机成功量 [2,0,2]；r1/t2 在 step 27 pre-ON 取消、39 释放，r2 在 39 接手、51 完成，三个间隔依次为 12/0/12 拍（取消为此夹具可观测的失败边界）。后续 OPEN 屏蔽旧 pair|使用 OPEN 前合法集合、raw/effective、阶段、失效与收据时钟可分解失败→释放→接手→完成。P1 无该类自然事件|
|学习与吞吐|CPU 实际 bounded 模型三次 Collector append 的有效 Actor 数 [2,0,2]、Critic 槽 [1,1,1]，forced 没有有效 logprob。按真实事件键与物理块配对。块头 monotonic wall 和 Physics/D12 用于区间吞吐|CPU 回放 wall 仅代表读写；真实 episode 墙钟须读对应 run 的时钟/父进程回执。无 update 实测速率|
|扫描与异常|CPU 相机 640×480、1 个有效深度及 WORLD 点；两次请求 generation 不同、拒收旧帧、数组隔离、篡改哈希被拒。Lightweight 中可联结扫描位置和轨迹|无永久图、深度、点云或逐拍 Full body tree，无法重新检查每个原始像素或执行 Full 法证重算|

两种模式使用真实 Bridge、Authority、Camera/Adapter 事务；该组的 Physics、SDK、姿态及扫描像素来自 CPU 替身。第三块结算后注入发布失败，业务仍完成四块，读者仅承认前两块。普通 Release 与带终结证据的 failed-pair 分开核对。历史 P1 的新格式回放为 10 个 D12 文件加一个封口；重读涵盖启动源、业务原点、分块及 TIME_LIMIT。历史记录只读，未对 S3-C 的 5.43 GB Journal 作全量重审。[事务测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_s4b_recording.py) · [RGB-D 测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_rgbd_scan.py) · [P1 投影数据](../../../../../../../../logs/scan_assignment/20261130_s4_b/cpu_replayed_p1_metrics.json)

## 复现与验证范围

在仓库根目录使用指定的 Isaac 环境运行以下 CPU 命令。第二条基准依赖本机保留的 S4-A 脚本及 S3 索引证据，第三条应使用新的空闲输出路径。运行时测量和回放脚本按项目约定存放于 Git 忽略的本地实验目录。

```powershell
$py = 'C:/isaacenvs/isaac45_harl/python.exe'
& $py -B -X utf8 -m pytest -q source/isaaclab_tasks/test/test_cr12_s4b_recording.py
& $py -B -X utf8 logs/scan_assignment/20261130_s4_b/repro/bench.py
& $py -B -X utf8 logs/scan_assignment/20261130_s4_b/repro/prefix.py (Join-Path $env:TEMP ('s4b-replay-' + [guid]::NewGuid()))
```

定向 S4-B 与 RGB-D 快速组 14 passed、4 deselected（含 10 项 S4-B）。几何/既有支持、M3 与 S3 回归的独立选择组分别通过 27、7、1 项。另复测两个修正了输入前置条件的既有夹具，含一次较长的 representative CPU 扫描事务。部分选择有重叠，不按总体测试数累加。合并收集 RGB-D 模块时旧准备夹具会安装禁止 HARL 导入的守卫，学习事务在独立 CPU pytest 进程中执行。未运行全仓回归。[复算脚本](../../../../../../../../logs/scan_assignment/20261130_s4_b/repro/prefix.py)

## 待审的最小 Native 验证设计

建议后续批准 **2 个 App**，均沿用已验收 M3/N4、capacity 10/300、D12、Force Drive、120 Hz 和 `s3b_arm_deadline_v1.json`。以下为预算估算。

1. **Full 同规格短前缀。** 显式 Full 和 P1 探针，H=120，10 个完整 D12。对照既有 143.609 s，预留约 3–5 分钟及 100 MB 量级记录空间。观察 24 拍同窗几何/emit/fsync、回调分布、采集扰动、实际编解码大小；逐行复核 source/target、三机反馈、保护、TIME_LIMIT 与 ACK。记录主机负载和探针版本。
2. **Lightweight 自然恢复完整回合。** 同一 S3-C 场景和配置，以原行政 H=14,400 为上界，运行至真实业务终态；历史 S3-C 在 9,456 拍收口、owned 约 9,388 s。按历史约 2.6 小时，建议安排约 3–4 小时观察窗并沿用原资源策略。预计实验记录为十至数十 MB 量级，受阶段、深度数据及事件密度影响；另给运行环境、相机和原始日志留空间。验证新模式能在真实 RGB-D、正常 OFF、pre-ON 无数据、同块其他机器人工作、failed-pair、下一 OPEN 合法接手、真正 Complete 和 terminal ACK 上闭环；独立读回所有块、轨迹、每机工作、奖励与扫描摘要，核对进程关闭回执。首 120 拍可提供新模式实际性能，但探针、负载和自然轨迹差异需披露。

若上述两次仍不能区分记录模式本身的墙钟贡献，再讨论独立的同探针 Lightweight H=120 配对；不需要为每个改动各开一个 App。未做跨拍动态缓存、整段 Guard 成功缓存、近似几何、点云降采样、异步 writer、Carrier 时间律优化或 N50/S5 训练系统。前三项缺少动态等价依据，点云属于当前真实交付合同，D12 同步方案已有直接收益。普通 Release 同 pair 的后续资格、自然失败终结性和完整 M3/N50 域维持原研究边界。

本轮未创建 Native attempt，未启动 App、推进真实 Physics、执行 HAPPO 更新、写正式 checkpoint、改变已安装依赖、清理历史产物或执行 Git 写操作。工作停在 S4-B 的 GPT 审阅点。
