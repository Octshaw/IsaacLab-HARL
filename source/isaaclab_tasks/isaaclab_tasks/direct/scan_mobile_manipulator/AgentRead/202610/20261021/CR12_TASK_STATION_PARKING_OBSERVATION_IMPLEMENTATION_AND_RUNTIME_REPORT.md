# CR12 Task-Station Parking Observation：正式实施与有界真实验证

日期：2026-10-21。候选：`cr12_task_station_parking_observation_v1`；停车消费者政策：`cr12_parking_observation_consumer_v1`；case：`TASK_STATION_PLANAR_MOTION`。本报告承接[停车消费者合同审查与修订方案](CR12_PARKING_CONSUMER_CONTRACT_REVIEW_AND_REVISION_PLAN.md)，只汇总本轮获准的实施、CPU 检查和两次有界 App。

**当前事实：新处置已实施并通过针对性 CPU 检查。App02 的 runtime 封存了任务运动完成和 16 个完整停车观察样本，四项停车速度不合格没有在首点终止观察；row919 遇到未修改的原生状态一致性硬错误而停止。完整 121 点观察未完成，原固定 PARK 证书未建立，终态分析 snapshot 与 CPU preview 均未运行。实际 arm 仍被阻止，没有形成机械臂闭环控制。**

App02 退出后的独立 raw 复核已完成：`errors=[]`、`valid_failure_prefix=true`、`physical_decision_obtained=true`、`compact_seal_verified=true`，完整里程碑 `complete=false`。运动的八个分项独立通过，停车观察为 `PREFIX_ONLY`、原 PARK 为 `NOT_ESTABLISHED`；CORE 自然退出与资源收口通过。**有效硬失败前缀得到确认，不等于完整观察通过。**

## 1. 开头八问

| 问题 | 本轮回答与证据层级 |
|---|---|
| 1. 新停车处置是否贯通 runtime、计数、snapshot 和 reviewer？ | 正式代码已按新 profile 分支接通：四项速度失败可记录并继续有限观察；完整观察、原 PARK 资格、分析导出、preview 分别判定。CPU 的唯一完整 synthetic 路径覆盖了“观察完整、原 PARK 不合格、无权限分析导出、独立 raw reviewer”。真实 App02 已证明首点速度不合格后继续观察；真实完整终点导出未到达。 |
| 2. fresh 准入、903 次目标消费和实际任务站位怎样？ | fresh admission `b=2`；903 次 carrier 提交、903 次返回、903 次合格消费，最终 `P902` 于 `c905 / row903` 消费，motion_complete=`PASS`。实际 AGV 站位位置误差 `2.957502366159663e-7 m`、角误差 `3.536510642177788e-6 rad`；独立运动八分项均 PASS，见 §7。 |
| 3. 得到了多少停车样本和真正停发区间？ | 完整 source 支持停车 `row903..918` 共 **16 点**，其中 **0 点四项速度同时合格**；相邻完整点形成 **15 个完整停发区间**。第 16 个停发区间推进到 `row919 / c921`，但 source 为 partial，不计入完整观察或合格停发前缀。未取得计划的 121 点 / 120 区间。 |
| 4. 四项停车速度条件与原固定 PARK 是否成立？ | 数值与算子未放宽：root link-origin / carrier 的世界线速度范数各 `≤1e-4 m/s`，角速度范数各 `≤1e-4 rad/s`。首点 root 线、角速度均不合格；完整前缀的 carrier 两项各合格 16 点，root 线速度合格 1 点、角速度合格 0 点。原固定 PARK=`NOT_ESTABLISHED`，不能以部分观察替代证书。 |
| 5. 漂移、q/dq 与其他原守卫怎样？ | 完整前缀保持原 source、目标、controller、关节 trust、几何、接触、mount、tracking、FD 与固定站位检查；禁止写入为零、controller generation=0。完整停车前缀 AGV 漂移峰值 `3.614107619415195e-7 m / 1.0652916446295428e-6 rad`、carrier 为 0。q/dq 范围见 §6。首错是 row919 的 root/body COM 六维 twist 一致性，随后未执行的门保持未知。 |
| 6. 到了 row1023 snapshot / 首笔 proposal 吗？ | **没有。** 停在 row919，`handoff.status=NOT_ESTABLISHED`、snapshot 引用为空、`preview_status=NOT_RUN`。CPU 对导出与 preview 的检查不替代本次真实终点执行；不以旧历史状态补齐。 |
| 7. 加速度模型诊断覆盖与偏离怎样？ | runtime 记录 **918 个可评价且持久化的 native 区间**，线加速度模型事件 2 个：row695、row723；角加速度事件 0 个；状态保持 `DEVIATION`。row919 为 `UNKNOWN`，不是“无事件”或预算内。偏离没有成为停车或分析的隐藏硬停止。 |
| 8. 为什么停、如何关闭、额度是否还有下一次？ | 原硬错误 `MOBILE_NATIVE / root_body_twist_max_abs`：`0.00014909461606293917 > 0.0001`；不是四项停车速度失败。App01 构造失败后，同配置恢复 App02；App02 41 个 owned 身份全部自然 exit 0、force / 残留均 0，tree=232.297 秒；两次累计247.438秒。supervisor 因有效硬失败返回1。**2/2 Apps 已使用，硬失败后不再重跑。** |

证据层级分别为：当前源码事实、CPU synthetic 行为证据、App02 runtime 封存事实、退出后的独立复核。前一层不能自动替代后一层。旧 App 的失败、当时政策和原始文件均保留。

## 2. 授权范围、四项变化与保持项

本轮用户明确授权直接完成实施、必要 CPU 检查、fresh 有界真实验证、独立复核与报告，无须重复请求同范围许可。批准的变化只有下列四项。

| 批准变化 | 正式实现及实际边界 |
|---|---|
| 新 profile 的四项停车速度不合格不单独终止观察 | 仅从停车结果中分出四个具名速度条件，分别记录 `speed_failures` 与 `sample_qualified`。其他 source、clock、finite、station 等失败仍为硬失败；没有全局 `skip_parking` 或 catch-all 吞错。 |
| 观察完整性与原 PARK 资格分开 | `observed_count`、`last_observed_clock` 对合法观察递增；`qualified_count`、`all_samples_pass`、`first_speed_failure` 独立且不可被后续合格点洗掉。窗口固定，不滑动、不提前成功、不延长。 |
| 完整终点允许无控制权限 snapshot 和条件式 CPU preview | 只在 row1023 的同边界 source、身份、controller、目标与计数完整时导出。原 PARK 可未成立；snapshot 与 preview 的状态分开。没有通过 snapshot 使能 arm、Camera 或 Host。 |
| 新的两 App / 累计 1800 秒额度 | 新 profile 显式绑定 owned supervisor 额度；旧 profile 默认不变。每 App 900 秒树预算，构造 / stage / PLAY / 关闭仍各有界。只授权一次正常尝试和一次有证据的工程恢复。 |

停车速度门的用途是描述原固定 PARK 证书是否成立；观察本身仍须能取得真实、连续、同一身份的 actual 数据。因此本轮改变“速度失败如何处置”，并未修改四项阈值。其他原检查暂时保留，是为了隔离这次已批准的处置变化，**不表示所有历史工程数值都是不可修改的物理安全真值**。本次发生的 COM twist 一致性错误仍按已批准合同停止；是否应修订它属于后续有依据的合同审查，不能在这次硬失败后临时跳过。

保持的运行对象和输入包括：M1N1 的 robot/task `0/0`、`FIXTURE_ONLY` 请求、AGV 固定任务站位 `(0.3, 0, 0.053, π/12)`、Scanner 完整世界目标和原任务模型。世界目标 SHA256 为 `086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b`；不会从当前末端姿态反造任务目标。N=900 quintic、float32 目标、fresh `C0/A0/M0` 和原量化预算保持。

GPU dynamics / broadphase / TGS、Fabric-off、floating CR12、excluded mount、原资产与物理参数、GUI / D3D12、单 CPU NumPy 原生 view、120 Hz 单一串行 legacy callback owner、private config 路径均保持。`--device cpu` 指该 tensor frontend，不应被解释为把整个 PhysX / 渲染切成 CPU。启动参数中的 `--enable_cameras` 也不等于产生 CameraCapture 请求或执行 Host acquisition。

允许的唯一业务写入是 carrier kinematic target 提交。joint target、joint state、root pose/state、q_ref、运行时 controller commit、速度清零、force / torque 等写入均未获准。App02 runtime 的禁止写入摘要为零；独立核验结论见 §7。没有训练、MRTA、公用 route、Camera/Host 任务或 Git 写操作授权。

## 3. 正式源码与最小接线

本轮 footprint 为 **7 个既有文件修改、9 个新增文件**，详见[逐文件 before/after SHA 清单](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/repro/source_changes.json)。没有复制物理循环或轨迹生成器，原 planar / acceleration profile 默认行为保留。

### 3.1 修改的 7 个既有文件

| 文件 | 本轮职责与保留边界 |
|---|---|
| [_cr12_task_station_planar_contract.py](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) | `parking_metrics(..., parking_policy=None)` 在显式新政策下分出四项速度条件；原数值运算与无参数默认不变；沿用原 trajectory / station / response 函数。 |
| [_cr12_task_station_planar_runtime.py](../../../../../../../../scripts/environments/_cr12_task_station_planar_runtime.py) | 显式新 profile 分支更新观察状态、保存 motion 后再进停车、按完整观察触发只读分析；保留原 source 和前后 owner/context/controller 硬检查。 |
| [_cr12_task_station_planar_handoff.py](../../../../../../../../scripts/environments/_cr12_task_station_planar_handoff.py) | 新增独立 `export_readonly_analysis`，原 `export_readonly_handoff` 继续要求其旧 PARK 合同。snapshot 先建立，preview-only 缺失 / 数值拒绝不抹去合法 snapshot；必需 source 缺失仍抛 `AnalysisSourceError`。 |
| [_cr12_task_station_planar_supervision.py](../../../../../../../../scripts/environments/_cr12_task_station_planar_supervision.py) | 根据新政策从 raw 独立重建观察与资格、复算分析输出；旧 PARK 首错逻辑保留在旧 profile。partial 前缀不提升为合格消费或完整观察。 |
| [_cr12_acceleration_diagnostic_contract.py](../../../../../../../../scripts/environments/_cr12_acceleration_diagnostic_contract.py) | 把新 profile 加入明确适用集合；原 STOP / RECORD 的阶段边界、canonical 算术、阈值表达式、去重与诊断语义保持。 |
| [supervise_cr12_carrier_poisson_reference.py](../../../../../../../../scripts/environments/supervise_cr12_carrier_poisson_reference.py) | 新 profile 绑定既有 owned supervisor、2 App / 1800 秒预算及同配置构造恢复入口；没有另起一套进程监督循环。 |
| [_cr12_role_aware_closeout.py](../../../../../../../../scripts/environments/_cr12_role_aware_closeout.py) | 在现有 private-config / source cleanup 明确允许集合中加入新 profile；不改角色归属、退出状态或 force 的判定原则。 |

### 3.2 新增的 9 个文件

| 文件 | 职责 |
|---|---|
| [_cr12_parking_observation_contract.py](../../../../../../../../scripts/environments/_cr12_parking_observation_contract.py) | 纯数值观察 reducer：`initial_state`、`advance`；固定 121 点、观察时钟、四项资格、首速度失败及首硬失败分别记录。 |
| [_cr12_task_station_parking_observation_profile.py](../../../../../../../../scripts/environments/_cr12_task_station_parking_observation_profile.py) | 薄 profile：标识、政策、预算与 manifest 显式化，委托原 planar 数值实现。 |
| [_cr12_task_station_parking_observation_supervision.py](../../../../../../../../scripts/environments/_cr12_task_station_parking_observation_supervision.py) | 薄监督适配：分别输出 observation、原 PARK、model deviation、execution failure 与 analysis 结果。 |
| [run_cr12_task_station_parking_observation.py](../../../../../../../../scripts/environments/run_cr12_task_station_parking_observation.py) | 薄运行入口，传入新 candidate contract，复用原 factory、compact recorder、preplay 和 runtime 接线。 |
| [supervise_cr12_task_station_parking_observation.py](../../../../../../../../scripts/environments/supervise_cr12_task_station_parking_observation.py) | 本轮 owned supervisor 入口，显式配置新 profile 与预算。 |
| [test_cr12_task_station_parking_observation_contract.py](../../../../../../../../source/isaaclab_tasks/test/test_cr12_task_station_parking_observation_contract.py) | 四项速度 / 非速度失败分离、时钟与计数、固定窗口和旧默认回归。 |
| [test_cr12_task_station_parking_observation_runtime.py](../../../../../../../../source/isaaclab_tasks/test/test_cr12_task_station_parking_observation_runtime.py) | 部分窗口、硬失败、motion 保留、分析分支及错误隔离。 |
| [test_cr12_task_station_parking_observation_handoff.py](../../../../../../../../source/isaaclab_tasks/test/test_cr12_task_station_parking_observation_handoff.py) | source 与 preview-only 输入分离、snapshot 权限、controller 继承 / 不提交、旧导出边界与 CPU 数学路径。 |
| [test_cr12_task_station_parking_observation_supervision.py](../../../../../../../../source/isaaclab_tasks/test/test_cr12_task_station_parking_observation_supervision.py) | 独立 reviewer 与完整 synthetic 路径、partial / 缺失 / 身份等反例。 |

### 3.3 source、原停车证书、分析消费者分别保护什么

`row903` 必须先完成原 motion 判定并持久化，再冻结当时 actual carrier / AGV 的停发漂移参考，记为停车第 1 点。`row904..1023` 是 120 个新时钟的真正无提交区间。既不继续提交最后一个 target 冒充停发，也不把关闭 drain 算作业务观察。Stop 期两对象各自相对 row903 actual 的漂移限制为 `50 µm / 1 mrad`，同时保留固定世界站位检查；不把移动阶段的 1 µm 消费门偷带入 stop 阶段。

原 PARK 仍要求固定 121 点全部同时满足四项速度条件。新观察状态的 `last_observed_clock` 跟随每个合法观测，而非“最近合格速度点”；否则首速度失败后的相邻时钟会被错误断开。`first_speed_failure` 和 `all_samples_pass=false` 是不可逆的本窗口事实。其他硬失败不会被 speed-only 分支吞掉。

分析导出要求同一终态边界的 source / view / owner / request / clock、原始 q/dq/J/COM、完整 native target 比较、controller snapshot、最终目标 902 已消费且无 pending、观察 121 点完成。缺少这些必需事实仍为 source 失败。preview 才需要的 model / joint limits 或纯数值拒绝，只影响对应 preview；可选诊断缺失保留 `UNKNOWN`，不会无依据升级为业务硬门。

snapshot 明示 `actual_arm_enable=false`、`control_authority=NONE`、`use=READONLY_ANALYSIS`。preview 采用原 float64 NumPy DLS 与 6 关节 Jacobian 适配、明确 reference point 的 COM 换点一次、固定世界目标和原 4 秒参考首步；controller 的 `initial_q / previous / trust / generation` 从原 snapshot 继承，不重锚。CPU integrator 副本不可 commit，不把运行时 ActualOnlyController 变成可写控制器。snapshot 存在、CPU proposal 被数值接受与实际 arm 可执行是三个不同结论。

## 4. 针对性 CPU 结果

[统一 CPU JSON](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/repro/cpu_observation_01.json)与[文本输出](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/repro/cpu_observation_01.txt)记录：**65 methods / 184 subtests，PASS，1174.859999999986 秒（约 1174.86 秒）**。解释器为 `C:\isaacenvs\isaac45_harl\python.exe`；源码检查包括 AST / py_compile，测试前后绑定源码 SHA 未变；禁止导入集合无命中。App、CUDA 操作和 physics step 均为 0。

投入只包含 **一次必要的 synthetic 完整观察路线及其独立 raw reviewer**：`test_full_native_replay_complete_observation_with_failed_certificate_and_no_authority_analysis`。该测试证明代码可以同时保留“完整观察”“原证书不成立”“无权限分析输出”，并让 reviewer 从 synthetic 原始记录独立重算。其余为相关短边界 / 反例与旧默认回归，没有再运行历史 native 验收，也没有重复旧 acceleration 全路线。

覆盖重点是：四项速度不合格继续观察与非速度硬失败区分、观察 / 资格 / 时钟分离、row903 motion 先保存、固定计数与末端条件、source 失效硬停止、合法 snapshot 不被 preview-only 缺失或数值拒绝抹去、controller 不重锚 / 不 commit、权限字段、旧 profile / 旧导出默认、独立 reviewer 的 partial 与缺失证据处理。CPU 合成数据不证明真实停车稳定，也不证明本次真实 row1023 导出发生。

复现入口（本轮已执行一次，不表示还应重复运行）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261021_cr12_task_station_parking_observation/repro/run_cpu.py' 01
```

测试 runner 把临时编译产物放在本轮 repro 下，隔离 forbidden imports；不创建 Kit、PhysX 或 native getter/setter 对象。source SHA 与输入证据绑定见该 JSON，不以本报告措辞代替机器证据。

## 5. App01 构造失败与 App02 同配置恢复

[恢复复核](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/repro/recovery_review.json)保留 App01 的 `CONSTRUCTOR_ONLY_FAILURE`。记录到 `constructor_begin`，未观测 `app_ready`，stage / playing updates 均为 0，`probe_trace.jsonl` 不存在；记录的 physics 总数为 null，不能为了整齐把未产生的记录捏造成实际 0-step raw。入口最后保存的 `RUNNING` 不是进程仍活着的证据。

console 有 window `width=120, height=0`、D3D12 swapchain 创建失败、随后 Windows access violation，栈含 ContentBrowser `window.py::_build_ui`。这些能支持“构造期间失败”，不足以唯一认定底层根因；根因仍为 `UNKNOWN`。原 CORE=`FAIL`、process/resource closeout=`false` 均保留，没有因为进程最后都退出就改写为 PASS。

| App01 已封存项目 | 数值 / 结论 |
|---|---|
| owned-tree 耗时 | `15.14100000000326 s`，计入本轮预算 |
| owned identities | 13：CORE 11、AUXILIARY 0、UNKNOWN 2 |
| 退出码 | supervisor 1；conda `4294967295`；target `3221225477 (0xc0000005)` |
| 全树退出 / 残留 / force | all_owned_exited=true；remaining=[]；force=false |
| 恢复资格 | `constructor_recovery_eligible=true`，只允许一次同配置 fresh 恢复 |

App02 的执行配置与 App01 相同：136 项 direct inputs 映射相等；COMMON/profile/protocol/observation/motion、场景 / 几何 / backend / limits、startup / closeout helper、installed / asset 映射及 CPU 证据一致；规范化 argv 相同。private pre-app config 的 1440×900 / maximized=false 等内容和差异集合相等，真实用户配置未改。恢复原因是 `same_configuration_constructor_recovery`，ordinal=1；没有改源码、阈值、物理、轨迹或渲染配置来制造第二次机会。

App01 没有 raw 的事实与 CORE FAIL 留在旧 attempt 内。恢复复核证明的是再次尝试的工程依据，**不是 App02 运动或资源验收结果**。

## 6. App02 实际运动与停车前缀

本节来自 App02 的[小型 runtime 结果](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02/result.json)、[probe 封存结果](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02/probe_result.json)以及退出后的[定向实际统计](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02/parking_analysis.json) / [逐点 CSV](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02/parking_samples.csv)。报告撰写只读取这些结果，不再重放大 raw；独立监督结论在 §7 单列。

### 6.1 fresh 运动完成

fresh admission 在 `b=2` 完成，baseline clock 为 `(2, 0.01666666753590107 s)`。fresh compiler 生成的 903 包 float32 target SHA 为 `3b81cac4eb70341f4ec4b59e98ca7276d0b5c4eecbdc259d2b863f369ed6311f`。它与已知输入下的数值一致并不表示复用历史命令；本次编译和消费仍绑定 fresh source / attempt / clock。

| runtime 运动项目 | 已封存值 |
|---|---:|
| 提交尝试 / 返回 / 异常 | 903 / 903 / 0 |
| 合格消费 / 最终 pending | 903 / null |
| 中央固定 witness | 4 行通过 |
| 最终消费 | `P902`，`row903 / c905 / 7.541667059995234 s` |
| motion_complete | `PASS`，先持久化，后进入停车 |
| carrier 位移 | `[0.3000003397464752, -5.180376305702339e-8, 0] m` |
| carrier 平移 / yaw gain | `1.0000000000000002` / `0.9999999212977495` |
| AGV 位移 | `[0.3000003155320883, -3.4732511267066e-7, -1.7881393432617188e-7] m` |
| AGV 平移 / yaw gain | `1.000000001255751` / `0.9999865380695473` |
| AGV lateral | `2.77602878202353e-7 m` |
| 固定任务站位位置误差 | `2.957502366159663e-7 m ≤ 0.0005 m` |
| 固定任务站位角误差 | `3.536510642177788e-6 rad ≤ 0.001 rad` |

这建立的是该实际前缀中的有限任务站位运动事实，不是停车证书、机械臂控制授权或扫描完成。后续硬失败不抹去已经封存的 motion；motion PASS 也不能使后续 partial source 自动合格。

### 6.2 16 个完整观察点与 15 个完整停发区间

| 项目 | runtime 封存值与口径 |
|---|---|
| 完整 parking 样本 | row903..918 / c905..920，共 16 |
| 首末完整时刻 | `7.541667059995234` → `7.666667066514492 s` |
| 完整观察跨度 | 15 个 h，约 `0.125000006519258 s` |
| 真正无提交完整区间 | 15；提交总数仍为 903 |
| 第 16 个停发区间 | 到达 row919 / c921，但 source partial，不能算完整观察 |
| 计划终点 | row1023；未到达 |
| observed_complete / observation_status | false / `PREFIX_ONLY` |
| qualified_count / 原 PARK count | 0 / 0 |
| all_samples_pass / passed | false / false |
| 最长 / 尾部连续全合格点数 | 0 / 0 |
| 四项各自合格点数 | carrier linear=16、carrier angular=16、root linear=1、root angular=0 |

row903 首速度失败：root 世界 **link-origin** 线速度范数 `0.0001046058783753927 m/s`，角速度范数 `0.0001809391160123962 rad/s`，分别大于原 `1e-4` 条件。新 profile 没有因此终止，后续又取得 15 个完整观察点。退出后逐点统计确认 carrier 两项在这 16 点均为 0；root 仅 row918 的线速度合格、角速度没有合格点。一个线速度合格点跨度为 0 秒，不能消除 `all_samples_pass=false` 或成为新的停车证书。

下表数值为显示而作舍入，精确原值及每行 raw sequence 见 CSV；carrier 线 / 角速度在所有列出的点均为 0。row919 数值来自 CPU 对 raw link-origin 向量求范数，原 parking calculator 没有执行，故不计入四项 runtime 资格统计。

| row / c | time (s) | source | root linear (m/s) | root angular (rad/s) | 四项同时合格 |
|---|---:|---|---:|---:|---|
| 903 / 905 | 7.541667060 | COMPLETE | 1.046058784e-4 | 1.809391160e-4 | 否 |
| 904 / 906 | 7.550000394 | COMPLETE | 1.061848620e-4 | 1.827380790e-4 | 否 |
| 905 / 907 | 7.558333728 | COMPLETE | 1.075568035e-4 | 1.871994196e-4 | 否 |
| 906 / 908 | 7.566667061 | COMPLETE | 1.090290131e-4 | 1.885026284e-4 | 否 |
| 907 / 909 | 7.575000395 | COMPLETE | 1.071063870e-4 | 1.870251300e-4 | 否 |
| 908 / 910 | 7.583333729 | COMPLETE | 1.098369475e-4 | 2.102099339e-4 | 否 |
| 909 / 911 | 7.591667063 | COMPLETE | 1.078365989e-4 | 2.088876907e-4 | 否 |
| 910 / 912 | 7.600000396 | COMPLETE | 1.102788491e-4 | 2.120157503e-4 | 否 |
| 911 / 913 | 7.608333730 | COMPLETE | 1.146848670e-4 | 2.297619421e-4 | 否 |
| 912 / 914 | 7.616667064 | COMPLETE | 1.156609852e-4 | 2.308213125e-4 | 否 |
| 913 / 915 | 7.625000398 | COMPLETE | 1.136952756e-4 | 2.265480509e-4 | 否 |
| 914 / 916 | 7.633333731 | COMPLETE | 1.131991827e-4 | 2.463917991e-4 | 否 |
| 915 / 917 | 7.641667065 | COMPLETE | 1.012229771e-4 | 2.274903810e-4 | 否 |
| 916 / 918 | 7.650000399 | COMPLETE | 1.007290131e-4 | 2.263607411e-4 | 否 |
| 917 / 919 | 7.658333733 | COMPLETE | 1.002055544e-4 | 2.144169636e-4 | 否 |
| 918 / 920 | 7.666667067 | COMPLETE | 9.837370729e-5 | 2.131724309e-4 | 否；仅线速度合格 |
| 919 / 921 | 7.675000400 | PARTIAL | 1.021649071e-4（CPU） | 2.204573795e-4（CPU） | 未执行，不追授 |

完整 16 点的统计如下。每个峰值附 row / c；不是未来保持或 arm 耦合漂移的上界。

| 量 | 完整停车前缀范围 / 峰值 |
|---|---|
| root linear | `9.837370729416447e-5`（r918/c920）至 `1.1566098519909123e-4 m/s`（r912/c914） |
| root angular | `1.809391160123962e-4`（r903/c905）至 `2.4639179910645385e-4 rad/s`（r914/c916） |
| carrier 两项速度及两项 stop 漂移 | 均 0；16 点连续，各跨度 `0.12500000651925802 s` |
| AGV stop 平移漂移峰值 | `3.614107619415195e-7 m`，r914/c916；原门50 µm |
| AGV stop 角漂移峰值 | `1.0652916446295428e-6 rad`，首次r915/c917；原门1 mrad |
| fixed station 位置误差 | `1.5798253554110095e-7`（r913/c915）至 `3.9389769184629596e-7 m`（r915/c917） |
| fixed station 角误差 | `2.4758343496814266e-6`（首次r915/c917）至 `3.536510642177788e-6 rad`（首次r903/c905） |
| 每样本六关节 `max(abs(q))` | `0.002215363783761859`（r918/c920）至 `0.0022185209672898054 rad`（r903/c905） |
| 每样本六关节 `max(abs(dq))` | `0.00031914812279865146`（r915/c917）至 `0.0004899537889286876 rad/s`（r914/c916） |

这里 q 不是重新加入零位 ±0.1° transport 门的依据；本候选继续使用已接受的 body-fixed envelope / trust 合同。完整逐关节 q/dq 原值留在 CSV，不用单个范数暗示六个关节同向或同速。

### 6.3 首错：COM 六维 twist 一致性，不是停车速度门

`row919 / c921 / t=7.675000400282443 s` 的首执行错误为 `MOBILE_NATIVE`，类型 `PoseCheckError`，位置 `sequential_legacy_callback`。原源码 [_cr12_mobile_native.py](../../../../../../../../scripts/environments/_cr12_mobile_native.py) 的检查是：

```python
max(abs(root_com_velocity_w - body_com_velocity_w[0])) <= 1e-4
```

它比较两个实际 getter 提供的 root 与 AGV body COM 六维 twist 的逐分量差，实际最大绝对差为 `0.00014909461606293917`，阈值 `0.0001`。前三项为线速度、后三项为角速度；这个 six-component max-abs 不是一个具有统一线速度单位的范数。定向 raw 统计定位到 index4，即 `wy`：该 partial 点的 `body0_com_velocity_w` 六项为 0，root COM 非零，差值 `wy=-0.00014909461606293917 rad/s`。这些是包内现象，不能据此断言缓存、休眠或 getter 时序中的某一种是唯一原因。

该门与停车四项虽然共享数值 `1e-4`，对象、reference point、算子和处置完全不同：停车是 root link-origin / carrier 的线、角速度各自三维范数；此门是两个 COM twist 的一致性检查。本轮授权只改变停车四项速度失败的处置，没有取消原 source 一致性硬门。将此次停止称为“原 PARK 速度门仍偷偷硬停”不符合源码和首错记录。

row919 的原生 sample 已留下 partial 证据，但未产生完整 source receipt。当前点前置的接触 / 几何、mount 和 native target 检查已有记录；后续尚未执行的 tracking / FD、pair / response、模型评价和 parking 不得补记为 runtime PASS。已完成的前置检查不等于完整 source 成立，离线可复算的数值也不能追授历史完整资格。parking reducer 的 `first_hard_failure=null` 仅表示错误发生在调用 parking calculator 之前，不能解释为本次没有执行硬错误。

封存时 physics completed=921，其中 initialization=2、measurement=919、drain=0；关闭后的 runtime 摘要为 completed=922、drain=1。`c922` 是关闭 drain，不进入停车观察或加速度模型业务覆盖。source coverage 为 durable=921、complete=920、partial=1；其中完整 source 包含初始化，不等于有 920 个停车点。

## 7. 独立复核与证据完整性

[App02 独立 supervisor 结果](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02/supervisor_result.json)已完成：`errors=[]`、`valid_failure_prefix=true`、`physical_decision_obtained=true`、`compact_seal_verified=true`、`complete=false`。八个运动分项均为 PASS：任务 / 请求绑定、fresh motion admission、carrier target consumption、AGV 平移、AGV yaw、固定线速度 witness、固定角速度 witness、实际任务站位。`PARKING_OBSERVATION=PREFIX_ONLY`、`FIXED_WINDOW_PARK=NOT_ESTABLISHED`、`READONLY_HANDOFF_EXPORT=NOT_ESTABLISHED`、`ARM_CPU_PREVIEW=NOT_RUN`。

该结论确认有可独立证明的物理硬失败前缀，没有把缺少末端窗口归成日志造假或工程未知，也没有把前缀升级为完整里程碑。退出后 postprocess 用时 `772.0320000000065 s`；这是 owned 进程退出后的独立 CPU 复核时间，不能混入本次实际 PLAY / owned-tree 时长。复核不是第二个 App。

已独立核对的**最终完整 raw 文件**为 sequence `1..58952`、58952 行、write_count=58952、`254417335` 字节，SHA256=`d81fff86acea42f2095562c8847ccd5fe957d4897b374b4f5c2f7f97f0a42794`。其中 probe 封存所引用的**sealed prefix**为58945行、`254285137`字节，SHA256=`85f9b7af5b9893d6aca80f2dec2563f063cd5c1a064c4e57e069bfb7a74bd495`；后续关闭记录不追加入业务资格。两种范围均由 `transfer_validation.prefix_verification` 验证，identity 绑定 attempt02 / 新 profile / case，`evidence_seal_status=SEALED`。定向统计绑定最终 raw 的 SHA / 字节 / 行号，parsing_errors=[]；它只投影停车相关数值，不取代完整独立 reviewer。

判定应分别回答：motion 是否可独立成立、partial 停止是否可由原始包证明、观察是否完整、原 PARK 是否成立、分析是否实际执行、owned 资源是否收口。新 reviewer 不会因模型 `DEVIATION` 或停车速度不合格直接拒绝本轮观察政策，也不会因缺少完整窗口而伪造完整合格前缀。实际遗漏或 UNKNOWN 保持原样，不用旧运行结果替代 fresh 数据。

## 8. 加速度模型诊断：已评价区间与未知区间分开

新 profile 沿用上一轮批准的加速度诊断政策 `cr12_acceleration_model_diagnostic_v1`。fresh 准入仍使用 STOP；准入之后合法业务区间使用 RECORD。canonical 事件按原 writer 的 `norm(delta) / h` 与原阈值表达式计算，旧 pair 路径的运算顺序保留，不能为消除 1 ULP 差异添加 epsilon。仅将原 root 两项模型加速度预算改为诊断，其余原 hard guards 不变。

| runtime 模型项 | 已封存结果 |
|---|---|
| 可评价 / 已持久化区间 | 918 / 918，row1..918 |
| 首评价区间 | baseline c2 → c3，row1 |
| 末评价区间 | c919 → c920，row918，PARK |
| 模型一致性 | `DEVIATION`，不被后续无事件覆盖清零 |
| 线加速度事件 | 2，均在 MOVE |
| row695 / c697 | `0.1030393947562796`，limit=`0.10120000000000001`，ratio=`1.0181758375126442` |
| row723 / c725 | `0.10447541006365692`，同 limit，ratio=`1.0323657120914713`；本前缀峰值事件 |
| 角加速度事件 | 0 |
| 最长连续偏离段 | 1 个可评价 native 区间 |
| UNKNOWN | row919 / c921，1 个，原因 `interval_not_evaluable_before_execution_failure` |

918 是可评价 native 区间数量，不等于全 source / PARK 合格区间数量。row919 在进入模型评价前发生 source 硬错误，因此不能填成 0 event 或 within budget。关闭 drain 不统计。上述偏离没有成为停车全局 veto 或 snapshot 的额外必要前提；本次停止原因仍为 §6.3 的原一致性错误。

## 9. 无控制权限分析与实际 arm 的边界

App02 未到 row1023，故真实分析路径没有执行：`handoff.status=NOT_ESTABLISHED`、`snapshot_ref=null`、`preview_status=NOT_RUN`、`first_analysis_error=null`。最后一项只表示没有执行过分析并产生分析错误，不能改写为 preview PASS。

本轮代码与 CPU 证据支持的是条件式行为：若完整观察终点的必需 source 成立，可导出一个 authority-free 副本，再做纯数值 preview；它不依赖原 PARK 先成立。真实运行没有到达这个条件，不能把历史 terminal snapshot、上一轮 CPU proposal 或这轮 synthetic 结果冒称为本次 runtime 导出。

实际 `actual_arm_enable=false`、`control_authority=NONE`。运行时 controller generation=0、q_ref 及其 SHA 为空、hold submissions=0；carrier 以外的业务写入未发生。未运行 arm DLS 控制循环、未 commit proposal、未驱动扫描、未发 Camera 请求、未执行 Host acquisition / completion。即使未来某个 preview 被数值接受，也仍需单独解决实际控制消费者、连续基座约束和权限接管，不能从无权限分析输出直接推导真实闭环能力。

## 10. owned 关闭、预算和停止边界

本轮预算是新的两 App / 累计 1800 秒，不沿用旧任务剩余额度。每 App：constructor≤180 秒，stage≤120 updates / 120 秒，PLAY≤2400 updates / 360 秒，owned tree≤900 秒；关闭≤60 秒并包含在树预算内，最后 5 秒为紧急储备。物理初始化≤4、measurement≤1023、drain≤4、总 physics≤1031。正常目标数903，完整停车目标121点 /120停发区间。

| Attempt | 业务结果 | 资源 / 额度口径 |
|---|---|---|
| App01 | 构造访问冲突，无 PLAY/raw，原 CORE FAIL 保留 | 已计 `15.14100000000326 s`，13 owned 全退出、无残留、无 force；退出码非零，process/resource pass=false |
| App02 | motion 独立通过；16 点 parking 前缀；row919 原 source 硬失败；snapshot / preview 未运行 | 41 owned 全自然 exit0，无 force / 残留；CORE_NATURAL_EXIT_PASS，RESOURCE_CLOSEOUT PASS；有效硬失败使 supervisor exit1 |

App02 外部 supervisor 记录 target=0、conda=0、supervisor=1。41 个 owned 身份分为 CORE 8、AUXILIARY 30、UNKNOWN 3；全部自然退出，remaining=[]，force_requested=false、forced_termination=false，simulation_stop=PASS。supervisor 的非零码表达有效硬失败及完整里程碑未完成，不表示 target 崩溃或资源泄漏。

owner 释放、主线程停止以及 view / 订阅 / tensor 清理已返回。probe 中 `app_close_returned=UNKNOWN`，外部最终结果为 `NOT_OBSERVED`；`post_close_clock_evidence=UNKNOWN` 保持。未观测到 close 返回不能补成已观测；外部所属进程全部自然退出是另一层已确认事实。未因此追加关闭专项或 App。

App02 constructor_begin 约 tree `2.282 s`、app_ready 约 `13.063 s`，app_creation=`10.78100000001723 s`；stage 为11 updates /8.547秒，PLAY 为922 outer updates /208.375秒。closeout 开始于 tree elapsed=`229.84400000004098 s`，全树结束于 `232.2970000000205 s`，相差约 `2.453 s`，在60秒关闭预算内。两次累计 owned-tree=`247.43800000002375 s`，在1800秒内；秒数余额=`1552.5619999999763 s`，App槽位余额=0。业务与关闭 physics 计数为 `2 initialization + 919 measurement + 1 drain = 922`，低于总上限1031。独立监督确认 `source_config_unchanged=true`、`frozen_inputs_unchanged=true`。runtime 的封存 / pending-closeout 快照与这些外部最终退出事实分层保留。

**2/2 App 已用。** App02 的原硬执行错误不符合“为了停车通过再试一次”的恢复理由；本轮没有第三次 App。剩余墙钟预算也不能转换为额外尝试授权。旧失败不回写，当前失败不以变更门限、延长窗口、继续提交 target 或人工归零状态来修复成 PASS。

### 10.1 最终保护与局部交接

[最终保护检查](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/repro/final_integrity.json)为 PASS、errors=[]：沿用的直接范围包括11项历史证据、22项 installed 源码与30项资产，均与本轮基线一致；真实用户配置的字节、长度和修改时间一致，AGENTS 未变。HEAD 仍为 `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index SHA256 仍为 `b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`。这不是全仓或全安装未变声明：本轮7项既有源码修改、9项新增源码/测试、主报告和必要导航单列，既有 dirty/untracked 未回退。

[导航修改记录](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/repro/navigation_changes.json)确认：TASK_PROGRESS 仅前置本轮交接，原正文按字节完整保留；REPORT_INDEX 只更新对应主题两项及已接受设计引用。当前结果标为待 GPT / 用户审阅，没有自行写成 REVIEW PASS。未批量归档、改写历史或执行 Git 写操作。

`logs/` 中的本轮 raw、JSON、CSV、补丁及 repro 证据受现有 Git 忽略规则影响，当前位于本机工作区；不能假设新 checkout 自动包含这些证据。本报告链接供当前工作区核验，未额外制作完整归档包或修改忽略规则。

## 11. 复现与证据入口

实际 App 由 owned supervisor 串行启动，入口为 [supervise_cr12_task_station_parking_observation.py](../../../../../../../../scripts/environments/supervise_cr12_task_station_parking_observation.py)。以下命令用于说明本轮执行入口，不构成再次运行授权：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'scripts/environments/supervise_cr12_task_station_parking_observation.py' --attempt 1
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'scripts/environments/supervise_cr12_task_station_parking_observation.py' --attempt 2
```

底层 target argv、private config 和直接输入都由各 attempt 的 `command.json` / `preflight.json` 冻结。不能绕过 owned supervisor 直接重启底层 runner。CPU runner、准备脚本和恢复证据位于本轮 repro；本报告不要求重放历史长 raw 或重跑完整路线。

| 证据 | 用途与限制 |
|---|---|
| [source_changes.json](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/repro/source_changes.json) | 7 改动 / 9 新增及 before/after SHA；不是运行通过证书 |
| [cpu_observation_01.json](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/repro/cpu_observation_01.json) / [txt](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/repro/cpu_observation_01.txt) | 65 /184、源码不变、唯一 synthetic 全路径及 CPU 范围 |
| [run_cpu.py](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/repro/run_cpu.py) | 固定环境 / import barrier / source-bound 测试入口 |
| [recovery_review.json](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/repro/recovery_review.json) | App01 原失败、同配置 App02 恢复依据、配置与输入映射一致性 |
| [App01 supervisor_result](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_01/supervisor_result.json) | 构造失败与外部角色 / 退出事实，原 FAIL 保留 |
| [App02 preflight](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02/preflight.json) / [command](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02/command.json) | fresh attempt 身份、profile / contract / limits、源码 / 资产 / 环境与实际 argv |
| [App02 result](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02/result.json) / [probe_result](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02/probe_result.json) | 当前 runtime 封存前缀及首错；独立最终结论不能由其自证 |
| [App02 supervisor_result](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02/supervisor_result.json) | 独立 raw / source / target / observation 复核与最终 owned 退出，完整里程碑 false 与资源 PASS 分开 |
| [parking_analysis.json](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02/parking_analysis.json) / [parking_samples.csv](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02/parking_samples.csv) | 16 个完整点加1个 partial 点的精确统计、原始行引用、四项速度 / 漂移 / q/dq / 首错分量；CPU 补算与 runtime 判定分开 |
| [App02 raw journal](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_parking_observation/attempt_02/probe_trace.jsonl) | 原始持久化证据，后续独立复核绑定；报告撰写不另做大 raw 重放 |

本轮结果的边界是“新消费者处置正式接线 + CPU 行为验证 + fresh 任务站位完成后的有限实际停车前缀”。完整停车观察、原 PARK、真实终态无权限导出、实际 arm / Camera / Host 闭环均未建立；不把它扩写为物理机器人集成或学习链成功。
