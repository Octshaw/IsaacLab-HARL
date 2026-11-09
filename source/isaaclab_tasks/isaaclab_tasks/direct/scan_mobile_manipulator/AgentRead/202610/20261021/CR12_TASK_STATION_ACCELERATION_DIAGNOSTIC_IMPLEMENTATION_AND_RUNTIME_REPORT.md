# CR12 Task-Station Acceleration Diagnostics — Implementation and Bounded Runtime

日期：2026-10-21。仓库：`E:\Project\IsaacLab_HARL`。本轮依据已获限定接受的[加速度合同审查与修订方案](CR12_ACCELERATION_CONSTRAINT_REVIEW_AND_REVISION_PLAN.md)，在新的明确授权下完成正式接线、针对性 CPU 验证及一次 fresh Isaac 仿真判别。本文不标注 GPT／用户 `REVIEW PASS`。

**本轮实施与有界验证已收口：到站运动 PASS，模型预算一致性 DEVIATION，固定 PARK 首样本失败；有效物理失败前缀／MILESTONE_STOP，待 GPT／用户审阅。** 独立 raw 复核确认905份完整 source、903次合格消费及真实 PARK 首错，errors=[]；数据封存和资源关闭通过。使用新独立额度 **1/3 App、226.454s/2700s**，不使用剩余2槽筛选成功。下文结论由运行记录、独立监督结果和退出后的事件提取交叉支持，完整任务协议未通过。

## 1. 八项直接回答

| 问题 | 本轮答案 |
|---|---|
| 1. 新策略是否贯穿 runtime、pair、response 和 reviewer？ | 已贯通同一显式 profile／策略版本，正式 CPU 99 方法、220 子例通过，包含一次完整新路线及 raw 独立重建。真实运行中 row 695、723 的模型偏离均未阻止后续提交；到 row 903 才因原 PARK 门停止。本次真实 raw 独立重算及退出后摘要交叉核对一致。 |
| 2. 输入、任务及物理配置是否保持，fresh 何时准入？ | 保持原 M1N1、robot/task0、`FIXTURE_ONLY`、AGV 站位 `(0.3,0,0.053,π/12)`、原 Scanner 世界目标、N=900 及原物理合同。本次在 fresh completed **b=2** 准入；b 仍使用原 STOP 策略，row 1／completed 3 才启用诊断处置。由本次初态重新编译 903 个目标。 |
| 3. 实际提交、返回、合格消费、测量和停车分别多少？ | 独立确认提交 **903**、返回 **903**、合格消费 **903**、测量 **903**；905 份完整 source 样本、0 份 partial。PARK 已尝试 **1** 个样本，合格连续样本 **0**；真正无提交业务区间 **0**。总物理步906＝初始化2＋测量903＋drain1，pending0。 |
| 4. 偏离多少次、阶段、峰值及连续段如何？ | 已观察并持久记录 rows1…903 共903个区间。线加速度事件 **2** 个，均在 MOVE：row695 为 `0.1030393947562796 m/s²`，row723 为峰值 `0.10447541006365692 m/s²`；角事件0，涉及区间2，最长连续偏离段1个区间，UNKNOWN／缺口0。累计状态 **DEVIATION**。 |
| 5. 平移、yaw、固定 witness 和任务站位是否成立？ | row903 `motion_complete.status=PASS`；固定 rows450…453 四个 witness 均通过，末笔目标已消费。AGV 平移增益 `1.000000001255751`、yaw 增益 `0.9999865380695473`；固定站位位置误差 `2.957502366159663e-7 m`、姿态误差 `3.536510642177788e-6 rad`，均在原门内。独立 raw 复核确认这些阶段结果。 |
| 6. 固定 PARK 与只读 handoff／preview 结果？ | **PARK_NOT_ESTABLISHED**：row903／completed905 的第1个停车样本即失败；未进入 rows904…1023。只读 handoff **NOT_ESTABLISHED**，CPU preview **NOT_RUN**。实际 arm 恒 **BLOCKED**，没有 Camera／Host／MRTA／学习执行。 |
| 7. 实际停止原因？ | 原停车静止门的有效物理拒绝：root world link-origin 线速度范数 `0.0001046058783753927 m/s`、角速度范数 `0.0001809391160123962 rad/s` 均超过原 `1e-4`。carrier 两者0。不是加速度模型事件，也不是目标 API 未工作。首错为 `FIXED_WINDOW_PARK_NOT_ESTABLISHED`，独立判定 `valid_physical_task_station_decision`；无 secondary/native fault，资源关闭 PASS。 |
| 8. 未知与下一步？ | 后120个真停发区间、完整121样本停车、真实只读交接／preview 未取得；硬件安全、任意路径和长期稳定不在本次证据范围。下一步仅评估停车合同的来源、实际消费者需要及本次速度证据，判断是否有充分依据提出后续修订；不默认调门、延长窗口、追加 settling 或启用 arm。当前已取得有效物理判别，不再启动 App 筛选结果。 |

## 2. 授权变化与保持的合同

本轮唯一实质变化是新 profile `cr12_task_station_planar_acceleration_diagnostic_v1` 中，**合法 fresh 准入后的 rows1…1023**，将原 root 实际线／角加速度超预算从立即停止改为记录 `MODEL_BUDGET_EXCEEDED`。策略版本为 `cr12_acceleration_model_diagnostic_v1`。旧 profile、未显式传策略的旧调用及本轮 fresh 初始化／准入相邻对仍为 `STOP_ON_MODEL_BUDGET`。

对象仍为 **root、world frame、link origin**；输入仍为相邻 native 速度／角速度，h=`0.008333333767950535 s`。原 writer 的 `norm(after-before)/h` 运算顺序及比较表达式 `.1+.0012`、`.3+.0012` 保持，实际 double 比较值分别为 `0.10120000000000001`、`0.30119999999999997`。旧 pair 的 `norm((after-before)/h)` 数值仍记录；新处置引用 canonical writer 判据，不通过 epsilon 消除1 ULP差别。

命令编译、Aq/Wq、fresh 残余预算、速度／增量、tracking、FD、source／owner／clock、joint／trust、native arm targets、mount、contact、geometry 和包络均保留原语义。没有新增 carrier／AGV 加速度硬门。FD 保留为固定独立工程一致性门 `0.0017 m/s`／`0.0025 rad/s`；本轮不声称离散加速度门证明连续时间加速度上界，也不随当前加速度放大 FD 门。

保留其他合同是为了隔离本轮已批准的处置变化，不表示已证明历史工程阈值永久必要。`DEVIATION` 是粘性模型一致性状态，不是 exception、secondary error 或新的全局失败开关，也不授予实际 arm 执行资格。

## 3. 正式实现与真实调用链

没有第二套 physics loop、轨迹生成器或监督框架。新薄入口／profile 显式选择诊断策略，沿现有 NumPy view、串行 legacy owner、ActualOnly controller、compact journal 和 owned supervisor 接线。

| 层 | 关键实现与行为 |
|---|---|
| 纯数值策略与累计 | [`_cr12_acceleration_diagnostic_contract.py`](../../../../../../../../scripts/environments/_cr12_acceleration_diagnostic_contract.py)，`validate_scope:92`、`evaluate_acceleration:137`、`AccelerationAccumulator:184`；绑定 attempt/profile/version、合法 b、真实相邻 clock、身份及 native raw 引用；线／角分别统计，同一区间重复计算不重复记数，UNKNOWN／缺行断开连续段。 |
| 原 native writer → pair | [`_cr12_mobile_native.py`](../../../../../../../../scripts/environments/_cr12_mobile_native.py) `RootMotionWriter._check_base_motion_limits:439` → [`_cr12_identifiable_translation_runtime.py`](../../../../../../../../scripts/environments/_cr12_identifiable_translation_runtime.py) `TranslationGuardWriter.check_next:50` → [`_cr12_identifiable_translation_contract.py`](../../../../../../../../scripts/environments/_cr12_identifiable_translation_contract.py) `pair_metrics:357`。仅显式新策略改变这两项处置，其余原检查继续执行。 |
| planar contract／profile | [`_cr12_task_station_planar_contract.py`](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) `response_metrics:432`、`parking_metrics:501`；[`_cr12_task_station_acceleration_diagnostic_profile.py`](../../../../../../../../scripts/environments/_cr12_task_station_acceleration_diagnostic_profile.py) 仅转发原合同、覆盖 profile／manifest／结果名。CASE 仍为 `TASK_STATION_PLANAR_MOTION`。 |
| runtime 事件、消费与失败 | [`_cr12_task_station_planar_runtime.py`](../../../../../../../../scripts/environments/_cr12_task_station_planar_runtime.py) `_acceleration_scope:101`、`_record_acceleration:119`、`_receipt:158`、`callback:258`。先持久保存本行诊断事实，继续剩余原检查；通过并保存 response receipt 后才计合格消费，完整 sample 保存成功后才提交下一目标。 |
| PARK 与只读交接 | runtime 先在 row903 保存 `task_station_planar_motion_complete`，随后独立判断停车。原 [`_cr12_task_station_planar_handoff.py`](../../../../../../../../scripts/environments/_cr12_task_station_planar_handoff.py) `export_readonly_handoff:173` 仅在完整 PARK 成立的同一 boundary 导出，并附诊断摘要；不因 DEVIATION 拒绝只读导出，actual arm 仍 BLOCKED。 |
| 独立 reviewer／入口 | [`_cr12_task_station_planar_supervision.py`](../../../../../../../../scripts/environments/_cr12_task_station_planar_supervision.py) `_acceleration_review:143`、`_protocol_checks:312` 从 native 包及 journal 引用重算，不能信任 runtime `passed` 标签；新薄运行／监督入口选择同一 profile，并复用原 owned supervisor 的独立额度。 |

diagnostic source receipt 明确写为 `MEASURED_AND_DURABLY_RECORDED_NOT_ASSERTED_WITHIN_BUDGET`；不会把“已测量并记录”改称“预算内通过”。唯一 `task_station_planar_acceleration_interval` 原始事件携带完整 observation；pair／response 引用同一事实，不另建日志。runtime 只保留当前必要状态与紧凑累计摘要，不在每份 summary 重复903目标或全部事件表。

加速度偏离与其他硬失败共现时，已保存事件和实际 partial 保留；其他硬失败仍关闭后续提交。必要事件或 response 保存失败不能形成合格消费，不能离线补 receipt。`first_model_deviation` 与 `first_execution_failure` 分离，旧 writer 不存在“先 poison、再捕获并清除失败”的绕过路径。

本轮正式差异为 **11 个既有源码文件修改、8 个新源码／Q 文件**，准确路径及 before/after SHA 见[源码差异清单](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/source_changes_01.json)。对应 patch 145,715 B，只保存必要差异；没有批量复制130份直接输入。`_cr12_task_station_planar_adapter.py` 无需变化，原 carrier 单次授权 setter 与禁用 joint/state 写路径继续复用。

## 4. 针对性 CPU 与历史差分

[正式 CPU 结果](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/cpu_diagnostic_01.json)：**99 方法／220 子例，PASS，1200.453 s**；errors0、failures0，AST／py_compile 通过，测试前后源码 SHA 相同。解释器为 `C:\isaacenvs\isaac45_harl\python.exe`；App0、CUDA operations0、physics0、forbidden imports空。

关键覆盖包括：旧默认／fresh STOP 精确保持；b与row1切换；row1、重复终点、row903与PARK末行；线／角及同时偏离、去重、粘性状态、连续段与缺口；偏离后继续 tracking／FD；偏离加独立硬失败；事件或 response 保存失败；source／clock／policy 错误；partial不补资格；controller状态不变；只读 handoff 携带偏离且实际 arm BLOCKED。

只运行 **一次完整新 profile 路线＋原始包独立 reviewer＋固定 PARK＋真实只读 helper**，证明 CPU 合成正模型中执行完成可以与 DEVIATION 并存。其余为针对性原端口／旧默认回归。没有重复旧完整路线、Poisson、2 mm、被动 settling、关闭 smoke、Phase B 或学习验收。CPU 日志中的模拟 owned PID `77` 和模拟 force 行属于关闭逻辑单元测试，**不能计为本次真实进程 force／App／物理记录**。

历史回放使用已认证的小型 `packet_prefix.json`，不是 fresh 输入，也没有重读旧182MB raw。[最终历史 compiler replay](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/historical_replay_02.json) 中，历史同一 b2 初态经当前正式 compiler 生成的 **903／903 float32[7] 包逐包 bit-exact**，目标 SHA 为 `3b81cac4eb70341f4ec4b59e98ca7276d0b5c4eecbdc259d2b863f369ed6311f`。原先 `historical_replay.json` 保留为冻结前工程检查；`_02` 绑定最终正式源码。

旧真实任务仍是：row695／completed697 首错、695提交、694合格消费、该行 PARTIAL、无 receipt、PARK未到达、handoff未运行、旧 FAIL／退出码不变。新策略的 CPU 反事实检查不能回填旧缺失检查，也不能把旧 partial 升级为合格消费。

运行 CPU 的命令（工作目录均为仓库根）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/run_cpu.py 01
```

## 5. fresh 配置、额度与准备修正

只创建本次 `attempt_01`。新独立额度最多3 App／累计所属树2700s，正常计划1次；本次取得有效物理判别后不使用剩余额度筛选成功。每 App 上限：constructor180s，Stage120 outer／120s，PLAY2400 outer／360s，所属树900s，closing60s包含于900s；初始化4、测量1023、真停发120、source1027、drain4、总started/completed1031、carrier提交903、一次PLAY。

[preflight](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/attempt_01/preflight.json) 绑定130个直接输入、原资产／installed／配置证据及正式 CPU。保持 Fabric off、原 GPU async physics／CPU NumPy tensor backend、原质量／惯量／PD／gravity／mount／collision／solver及物理步长；`--device cpu` 表示该执行接口配置，不能把真实 Isaac 仿真称作无GPU的纯CPU检查。没有 CUPTI、CUDA_LAUNCH_BLOCKING 或新增显式 simulate／fetch／render、Lab reset。

原真实 user.config 不改；私有副本仅使用已审窗口 width=1440、height=900、maximized=false，源文件准备前后 SHA 一致。启动 `--enable_cameras` 是原 App 配置参数，**不表示本轮执行了 Scanner／Camera 采集任务**。

启动前两项普通准备问题已当轮修正：新 prepare helper 未导出 `read_json/sha`，一次性 `R/prepare_diagnostic.py` 改为显式引用 `checks.planar`；原 evidence path 检查拒绝 AgentRead 报告路径（`Evidence escapes direct scope`），保留原 `attempt_01_reason.json`，改用 `attempt_01_reason_02.json` 绑定设计 `candidate_cpu_results.json`，第二次 prepare 成功。这些准备操作均 App0，没有额外 attempt，没有生产代码修复或因此重复物理运行。

主执行者通过 `supervise_cr12_task_station_acceleration_diagnostic.py --attempt 1` 启动，未直接绕过监督器运行子进程。实际子进程命令由 owned supervisor 创建，冻结在[reserved 记录](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/attempt_01_reserved.json)。下面是该记录的完整命令，**是发生过的命令，不是本报告追加启动指令**：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/run_cr12_task_station_acceleration_diagnostic.py --output-dir 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261021_cr12_task_station_acceleration_diagnostic\attempt_01' --preflight 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261021_cr12_task_station_acceleration_diagnostic\attempt_01\preflight.json' --case-id TASK_STATION_PLANAR_MOTION --device cpu --enable_cameras --info --mobile-startup-diagnostics '--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false --/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true' --run-role TASK_STATION_PLANAR_MOTION
```

## 6. 本次真实运行：已保存的阶段事实

以下来自本次[运行结果](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/attempt_01/result.json)与[封存结果](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/attempt_01/probe_result.json)，并已由第7节的独立重算确认。绝对 completed 记为 c，业务相对 row 为 r；本次 c=b+r，b=2。

### 6.1 准入、写入及数据覆盖

fresh准入 `[c2,0.01666666753590107s]`，原实际 root 线／角加速度分别 `0.0027703292420048213 m/s²`、`0.00349374030419514 rad/s²`，仍按原 STOP 门通过。fresh量化预算 Aq=`0.03673843913883292 m/s²`、Wq=`0.05436426373046532 rad/s²`；carrier线／角总预算 `0.03793843907624805`／`0.05556426366788045`，AGV为 `0.0532626178986676`／`0.07973777915856489`。这些是编译与启动输入兼容性预算，不是未来 actual 加速度保证。

本次重新编译目标 SHA 恰与历史同输入 replay 一致；没有以历史SHA强制修改 fresh 初态。固定世界目标 SHA `086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b`。

| 项目 | 已保存值 | 边界 |
|---|---:|---|
| carrier目标 attempt／return／qualified consumption | 903／903／903 | 最后 index902 已在 c905 消费，pending target=null；无setter exception |
| 完整测量／source样本 | 903／905 | source覆盖c1…c905；complete905、partial0；实际b2下全协议期望1025份，后120份未取得 |
| 原相邻运动检查 | 904 | c1仅建首样本，c2含fresh相邻对，c3…c905含903个测量相邻对 |
| native position／velocity target getter成功 | 各905 | 原source/native映射及目标冻结检查沿每个完整样本执行 |
| NumPy simulation view创建 | 1 | source create=1、tensor_start=1、原source target callback=0 |
| controller | 同一object，generation0 | initial_q／previous／trust不变，q_ref=null、hold0；未重置controller制造通过 |
| 禁止写 | runtime `forbidden_runtime_writes_zero=true` | 仅carrier setter903；joint／root state／参数／外力等写入不得由此实验授予 |
| 封存时physics | 905／905，pending0 | 初始化2＋测量903；seal不包括后续drain |
| 关闭后runtimephysics | 906／906，pending0 | 额外drain1，不补测量／PARK／诊断统计 |

### 6.2 模型偏离独立结果

诊断已观察／持久覆盖 `[r1,c3]…[r903,c905]`，903区间；unknown0、gap0。两个事件均为原 root world link-origin **线**加速度，角事件0。

| 相对row／绝对相邻c | 阶段 | 范数 m/s² | 原比较值 m/s² | 超出量 m/s² | 比值 |
|---|---|---:|---:|---:|---:|
| r695，c696→697 | MOVE | 0.1030393947562796 | 0.10120000000000001 | 0.0018393947562795887 | 1.0181758375126442 |
| r723，c724→725 | MOVE | 0.10447541006365692 | 0.10120000000000001 | 0.0032754100636569056 | 1.0323657120914713 |

事件2、涉及区间2、最长连续段1；两段不相邻，不能拼成连续2段。峰值即第二个事件。第一次事件 interval raw sequence44652，native前后引用44552／44616；最后完整诊断 interval sequence57965。首次偏离为 `first_model_deviation`，首个执行失败另在r903。

首次事件恰落在历史r695并复现相同线数值，只说明本次记录；不是实施成功的必要前提，也不证明物理原因已经修复。新策略允许本行剩余检查继续且合格后推进，因而取得历史首错后的208个已完成测量行（r696…903）。

### 6.3 移动、yaw、固定窗口与站位

r903/c905时间为 `7.541667059995234s`。runtime先保存移动完成，再判断PARK，结果如下：

| 量 | carrier | AGV／任务站位 |
|---|---:|---:|
| 路线平移投影增益 | 1.0000000000000002 | 1.000000001255751 |
| yaw增量 rad | 0.26179936719494856 | 0.26179586347399847 |
| yaw增益 | 0.9999999212977495 | 0.9999865380695473 |
| lateral m | 5.551115123125822e-17 | 2.77602878202353e-7 |
| 最终carrier目标消费位置／角误差 | 0／0 | 不以carrier等价替代AGV |
| actual AGV对固定站位位置误差 | — | 2.957502366159663e-7 m，原门5e-4 m |
| actual AGV对固定站位姿态误差 | — | 3.536510642177788e-6 rad，原门1e-3 rad |

固定中央witness **r450…453共4行通过**，没有换窗口、平滑或择峰。r903原root tracking位置／姿态误差为 `3.9559553605279993e-7m`／`3.5159778510522053e-6rad`；冻结M0传播位置／姿态误差为 `2.776031338232579e-7m`／`3.5159778510522053e-6rad`。原root／AGV FD误差 `0.00010820506673624924m/s`／`0.0001809391160123962rad/s`，均小于原FD门；carrier FD为0。这些检查通过并不推出更严格的PARK静止门通过。

### 6.4 PARK首样本失败，后续未运行

PARK固定r903…1023，共121样本、首末跨度120h；本次只取得r903样本1。

| 原PARK量 | actual范数 | 原门 | 结果 |
|---|---:|---:|---|
| root线速度 m/s | 0.0001046058783753927 | 0.0001 | 超4.605878375392699e-6 |
| root角速度 rad/s | 0.0001809391160123962 | 0.0001 | 超8.093911601239619e-5 |
| carrier线速度 m/s | 0 | 0.0001 | 该子项通过 |
| carrier角速度 rad/s | 0 | 0.0001 | 该子项通过 |

同一行固定站位门通过，source完整、response通过、末笔已消费，运动完成事实不被PARK失败抹掉。该行线／角加速度 `0.0009565105824798367m/s²`／`0.0021891450788793683rad/s²`，没有新增模型事件。

`first_execution_failure.category=FIXED_WINDOW_PARK_NOT_ESTABLISHED`，clock c905、pending0、OUTSIDE_STEP；message为 `Fixed parking sample rejected; no sliding window`。立即停止当前实验，不延长、不滑窗、不补settling。真停发业务区间0，PARK合格计数0，handoff无snapshot，preview NOT_RUN。drain c906只负责退出，不能解释为第二个PARK样本或把STOPPED状态回填到c905。

## 7. 独立复核、封存与资源收口

[supervisor_result.json](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/attempt_01/supervisor_result.json) 完成严格 hydration 与独立 native 数值重算：`valid_failure_prefix=true`、`physical_decision_obtained=true`、`errors=[]`、`compact_seal_verified=true`。16项 completion checks 中，唯一不成立项为完整 `task_station_planar_protocol`；其余身份、历史引用、fresh scene、零非法写、封存、native clean、物理预算、保护、记录、source退出、生命周期与启动检查均成立。没有把非空模型事件列表并入硬失败。

| 独立结果层 | 最终结果 |
|---|---|
| 新合同下完整执行 | INCOMPLETE／完整协议FAIL；停止原因为PARK首样本，MILESTONE_STOP |
| 目标消费、AGV平移／yaw、固定线／角witness、固定任务站位 | 各项PASS，903目标全部合格消费；row903运动事实保留 |
| 固定PARK | NOT_ESTABLISHED；第1样本FAIL，0合格／1尝试，未观察后120区间 |
| 只读handoff／CPU preview | NOT_ESTABLISHED／NOT_RUN；实际arm BLOCKED |
| 加速度模型一致性 | DEVIATION；903有效区间、2线事件、0角事件、最长连续1、无UNKNOWN／gap |
| 数据与封存 | PASS；905完整source、904相邻pair、有效失败前缀，无离线补资格 |
| CORE／全部所属资源 | CORE_NATURAL_EXIT_PASS／RESOURCE_CLOSEOUT PASS |

初始封存前缀为 sequence1…57972，byte_end=`250750747`，SHA256=`00fc7c83a19d4ef63d5028dd1cf47df1dfa0a482994dfa9d592e594fdc517a42`；随后7条记录共136956字节只属于封存／失败收口等后缀。最终磁盘前缀为 sequence1…57979，byte_end=`250887703`，SHA256=`9599e943bb8954f2c9e2c9f212e8bd93926e577e3f0c9355b6b7af454b3aa06b`。两层均由独立 verifier确认，最终前缀没有未认证追加字节。c906 drain没有新增source、模型观察或PARK资格。

退出后的 [analysis](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/attempt_01_analysis.json) 用一次 fresh raw 流式读取生成[完整事件JSONL](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/attempt_01_acceleration_events.jsonl)和[逐区间CSV](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/attempt_01_acceleration_intervals.csv)，结果 `REPORT_EXTRACTION_MATCHED`。它核对完整raw SHA／bytes／sequence、两层前缀、runtime与独立reviewer摘要、首事件、source及target计数；源文件和输入文件前后hash一致，未再次hydrate native，也未读取旧182MB raw。完整事件保留前后原始向量、h、单位、值／限值／超出量／比值及raw引用。

本次41个所属身份（CORE9、AUXILIARY30、UNKNOWN2）全部自然退出，实际exit code均0；target／Conda均0，force事件0、残留0，UNKNOWN成员没有借机重分类。监督器exit1对应有效PARK失败，`milestone_reason=valid_physical_task_station_decision`，不是启动或关闭工程故障；两种恢复资格均false。CPU模拟PID77不属于真实进程记录。

额度实际使用 **1/3 App、226.454s/2700s**。constructor11.985s；停止态Stage11 updates／9.5s；PLAY906 updates／200.125s；closing2.625s、1个closing update，均在原上限内。总started/completed906、pending0、source905、carrier targets903；Lab reset和新增显式simulate/fetch/render调用均0。Camera业务请求0；render event count仍UNKNOWN，不把显式调用0扩写为完全没有框架渲染。独立离线postprocess654.312s发生在所属树退出之后，不计入所属树226.454s预算。

运行内记录停止请求与返回、STOPPED已观察、target gate关闭、owner释放。私有source退出记录 `RETURNED`，subscriptions/views/tensor恢复释放返回；Fabric保持off，原source `on_shutdown` 没有被调用。`app_close_returned=NOT_OBSERVED`／post-close clock UNKNOWN仍保留；外部held-handle自然退出事实不补造Python尾部返回，也不另开关闭诊断。`result.json` 的 `PROBE_FINISHED_PENDING_CLOSEOUT` 保留运行内写入时状态，最终关闭以外部supervisor为准。

[最终保护核对](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/final_integrity.json) PASS：29份直接历史证据、22个installed源码、30个资产均未变；真实user.config的bytes／size／mtime保持，AGENTS未改。HEAD仍`b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index SHA256仍`b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`，cached diff保持为空。源码／正式Q差异、当前主报告和局部导航单列，已有dirty／untracked工作保留，没有Git写操作。

## 8. 结论范围、历史保留与下一步

本次经独立复核的有限事实是：新诊断处置允许取得原首错之后的任务响应；903目标提交／返回／合格消费完成，平移／yaw／固定witness／原任务站位成立；模型预算一致性为DEVIATION；原固定PARK首样本拒绝，后续只读handoff／preview没有执行。**完整1023测量／121停车／handoff协议未完成，不写成全任务PASS。** 数据封存与资源关闭均已完成；本轮有界实施、验证与报告工作收口，不自动进入下一实验。

原旧FAIL、旧raw／supervisor／退出码及缺失receipt保持，旧2mm PASS、Phase B CLOSED和已接受关闭成果不重验。源码／Q差异和本次新日志单列；installed、依赖、系统设置、PD、资产或历史数据没有改动，没有Git add／commit／tag／push／reset／restore／clean。第7节与最终保护产物记录实际核对结果。

下一步最小问题是：**原root／carrier `1e-4`、121样本的停车条件分别服务哪个真实消费者，来源与使用阶段是否适合本次任务站位；本次root残余速度和reference-point证据能支持什么判断。** 只评估直接相关的来源、消费者、单位／参考点和已取得actual证据，区分“位置到站”“固定窗口静止资格”“未来arm／扫描要求”。本轮没有充分证据把该门自动放宽，也不能仅以“原守卫”证明它永久适用。

尚未取得的后续状态、连续时间加速度界、完整动力学因果、硬件安全、任意路线／长期稳定保留UNKNOWN或范围外；这些未知不自动扩展成本轮新前置任务。任何阈值、窗口、停止处置或真实arm范围改变都应作为明确后续修订处理；本轮不默认追加settling、调门、重跑筛选、启用Camera／Host／MRTA／学习。

## 9. 辅助证据对应

本地 `logs/` 证据可能受忽略规则影响，不表示新checkout自动包含。以下链接为本机实际产物；原始长raw通过seal引用定位，不复制到AgentRead。

| 结论／检查项 | 文件 | 关键字段／用途与限制 |
|---|---|---|
| 实现源码及必要差异 | [source_changes_01.json](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/source_changes_01.json)、[patch](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/source_changes_01.patch) | 11旧修改＋8新文件、before/after SHA；不是runtime证明 |
| 正式针对性CPU | [cpu_diagnostic_01.json](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/cpu_diagnostic_01.json)、[测试日志](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/cpu_diagnostic_01.txt) | 99／220、单次完整新路径、源码绑定；CPU合成模型不能替代fresh物理 |
| 历史相同输入不变 | [historical_replay_02.json](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/historical_replay_02.json) | 903包bit-exact；历史partial／694消费仍保持，非fresh authority |
| 直接接线审查 | [source_integration_review.json](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/source_integration_review.json) | 显式策略范围、原guard、持久次序及独立重建；不是用户REVIEW PASS |
| fresh输入／额度 | [preflight.json](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/attempt_01/preflight.json)、[账本](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/app_ledger.jsonl) | 当前输入绑定；1次reserved／completed，226.454s，余2槽不使用 |
| 本次阶段结果与首错 | [result.json](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/attempt_01/result.json) | `runtime.task_station_planar`、`acceleration_diagnostics`、`first_execution_failure`、physics；与独立复核交叉支持 |
| 终端有效前缀与seal | [probe_result.json](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/attempt_01/probe_result.json) | c905、905完整source、903测量、raw前缀SHA；不以drain补PARK |
| 独立判别／真实关闭 | [supervisor_result.json](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/attempt_01/supervisor_result.json) | valid_failure_prefix、分层结果、41份held-handle退出记录、force0／残留0；supervisor1与实际进程0分开 |
| 完整事件／覆盖／保护 | [analysis](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/attempt_01_analysis.json)、[final_integrity](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/repro/final_integrity.json) | 事件及区间派生文件SHA、单次stream、摘要一致、当前保护核对 |
| 原已审合同与旧失败 | [修订方案](CR12_ACCELERATION_CONSTRAINT_REVIEW_AND_REVISION_PLAN.md)、[原任务站位报告](../20261020/CR12_TASK_STATION_PLANAR_MOTION_AND_READONLY_HANDOFF_RUNTIME_REPORT.md) | 解释唯一处置变化及历史FAIL保留；不是再次运行或后续arm授权 |

