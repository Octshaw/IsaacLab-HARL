# S3-C2-N6 — agv_yaw_gain 必要性核对与最小修正

状态：**CPU 修正与验证；等待 GPT 审阅；不代表 Native 复验通过**。采用分支 B：取消 AGV yaw gain 的硬停止作用，保留有符号原始比值作为诊断。原完整姿态传播、绝对站位、carrier yaw gain、两个 translation gain 和来源/时钟/运动检查继续执行。本轮 App=0、Physics=0、训练更新=0、Git 写操作=0。

所有下列路径均相对项目根目录；源码行号对应本轮最终代码。证据目录 `D=logs/scan_assignment/20261118_s3_c2_n6_yaw_gain/repro`。只读取 N5 四个精确 raw 行窗口，不进行第二次全量 N5 解码或审阅。

## 1. 原增益定义、来源、角度规则与执行时序

生产实现为 `scripts/environments/_cr12_task_station_planar_contract.py:753 endpoint_metrics`。令运输基准的实际 AGV 位姿为 A0，当前实际 AGV 为 Ak，冻结规划命令为 d：

```text
d = wrap_to_[-pi,pi)(station_yaw - atan2(A0[1,0], A0[0,0]))
n = Log(R_Ak R_A0^T)_world_z
agv_yaw_gain = n / d  (d 严格非零时)
```

`compile_trajectory:480` 从实际原生 float32 carrier packet 和实际 AGV pose 构造 C0、A0、M0=C0⁻¹A0；不把 A0 改成配置初始角。理想 AGV 使用 world-Z 左乘旋转；实际可提交 carrier 目标经过 float32 量化与 quaternion 符号连续处理，参考 AGV 为 Ck·M0。d 是上述实际 AGV 起点到任务固定站位的短角命令，不是实际 carrier 转角。

分子由 `_cr12_mobile_native.py:91 interval_twist(A0,Ak,1.)[5]` 计算，来自 `sample['body_poses']['agv']`，是世界坐标下相对 SO(3) rotation vector 的 Z 分量。其四元数由 `_cr12_pose_control.py:184 pose_to_wxyz` 规范化，取最短旋转；不是逐帧累加、展开成多圈的 yaw，也不是 AGV/carrier 实际转角之比。相同循环还分别计算 carrier 自身的响应增益，carrier gain 本轮保留。

N5 的 A0 来自 Physics2，上一原生边界 Physics904，当前 Physics905，对应本地 route row903、最后重复目标消费检查。`_cr12_multi_robot_runtime.py:647 _source_checks` 调用 `validate_slot_source:36` → `_response_metrics:800` → `endpoint_metrics`；row==target_count 时端点失败进入 response.failures，再经 Runtime:678 的 `NATIVE_SOURCE_CONSISTENCY_FAILED` 停止。后续 :747 的 route_complete/OBSERVE/120步观察逻辑尚未执行，故这项检查具有真实硬停止作用。

## 2. 绝对站位及配套保障确实在同一 Runtime 链生效

`station_metrics:457` 使用同一次实际 AGV body pose 与该 scenario、robot_id、task_id 的固定站位 `se2_pose(*station)` 比较。`_cr12_pose_control.py:234 pose_error` 返回欧氏位置距离与完整三维最短 SO(3) 角误差，原上限分别 .0005m、.001rad；不是只比较 yaw。`endpoint_metrics` 无条件调用 station_metrics，即使 gain 已失败也保留站位结果；其失败同样进入上述 Runtime require。

`_response_metrics:800–889` 还保留：基准/当前 articulation 与 carrier 身份、绝对 b+row 时钟和相邻来源、冻结 B0/M0；目标消费位置1µm/姿态1µrad；carrier/root 对目标跟踪500µm/1mrad；实际 AGV 对 actual-carrier·M0 的完整传播50µm/1mrad；原 root/agv 一致性、native/FD twist、中央运动见证及后续停发漂移检查。当前 scenario 原有诊断适用范围均保持，不将旧演示 witness 重新提升为 Layout-B 准入条件。

Runtime 的原 writer、adapter 和 scene owner 继续承担 getter/cache、joint/J/FK、drive targets、接触/几何等检查；`_source_checks:648–677` 中 writer.check_next、被动/主动目标检查与 authored mount 检查均未修改。`validate_slot_source` 的 docstring 明确区分数值 reducer 与原生来源/接触证明：局部 CPU 调用 reducer 不能证明所有 owner 检查在 Native 中执行过。

## 3. 必要性判断：不是数学等价，而是没有额外比例精度需求

历史依据为 [2026-10-20 原任务导向平面运动计划](../../202610/20261020/CR12_TASK_ORIENTED_PLANAR_MOTION_AND_ARRIVAL_HANDOFF_PLAN.md)，尤其 §3.4、原文113–119行：固定0.3m/15°辨识运动、固定row903、carrier/AGV响应增益[.9,1.1]，并同时保留 M0 传播与固定站位检查。这解释了比值用于显著运动响应辨识的来源，不能由“旧文件曾列为 gate”反推它是当前任意小转角的必要要求。

对起点、世界坐标、时间和角度分支一致的纯平面运动，最终 heading 残差才与 n−d 对应；有初始 roll/pitch、量化和三维旋转时不能直接把两个标量相减等同完整 pose_error。当前保留完整姿态实现，不作该缩减。

对原15°转向，10%相当于约0.02618rad，原站位/M0的0.001rad已能拒绝缺失、反向或一半转向。对0.0001rad命令，10%却仅为0.00001rad，gain 要求比绝对执行要求更严格。新增测试构造实际 AGV 保持初始角、carrier 到目标、gain≈0，而原完整站位与逐边界数值 response 全部通过：这证明两者并非所有角度上数学冗余，也展示了本次明确放弃的额外比例校准要求。

本次直接依赖与已确认 MRTA 执行要求中，没有找到“在绝对完整姿态及传播均满足时，任意小命令还必须达到±10%相对精度”的独立任务要求。原来要防的真实缺失/错误传播与不到站，仍由同次实际源上的完整姿态检查检测。故选择分支 B，取消该项阻断；依据是独立执行职责及历史辨识用途，而非为 N5 的负值单独放行。

## 4. 最小修改范围

以下为相对于本轮开始工作树的增量，不能把已有整个 Git diff 算作 N6 修改。

| 文件 | N6 改动 |
|---|---|
| `scripts/environments/_cr12_task_station_planar_contract.py:768` | 仅 AGV 的 yaw_gain 不再产生失败；真实分子、分母、有符号比值保留。新增 `yaw_gain_role`：AGV 为 DIAGNOSTIC_ONLY，carrier 为原硬检查或严格零命令 NOT_APPLICABLE_ZERO_COMMAND。 |
| `scripts/environments/_cr12_task_station_planar_supervision.py:598` | AGV_YAW_PROPAGATION 汇总改用实际完整 M0 旋转传播与 AGV 固定站位旋转失败，不再用 yaw_gain 子串误归类 carrier gain。carrier gain 原失败仍在总体 failures 中阻断。 |
| `source/isaaclab_tasks/test/test_cr12_task_station_planar_contract.py:277` | 在相邻现有模块增加 EndpointYawDutyTests 六项测试，复用原编译、完整姿态、response 与 Runtime 共用 reducer。 |
| 本报告、TASK_PROGRESS、REPORT_INDEX | 新增报告及导航前缀，历史正文逐字节保留。 |

没有新增 epsilon、分母夹取、gain=1、取绝对值、r0/t0 特例、scenario 名称特例、catch-and-pass 或新阈值。取消适用于该端点函数的 AGV yaw gain 阻断本身，包含显著转角；不能声称仅在 N5 极小角适用。严格零仍保留 None，不伪造可测比值；carrier 的原零命令适用规则不变。相关脚本和 JSON 仅写入 N6 独立 D 目录。

## 5. N5 原输入修改前复现

`D/recompute_endpoint.py before` 在生产修改前运行；`D/endpoint_before.json` 保存原函数结果与五个生产文件的 SHA256，且 `historical_endpoint_equal=true`，完全复现 N5 保存的原 endpoint。

来自 N5 `repro/endpoint_evidence.json.refs` 的四条原行如下，范围为 byte_start inclusive / byte_end exclusive；每条均核对原行 SHA256 和 journal_sequence，总计844727字节。

| 原记录 | sequence | byte_start | byte_end |
|---|---:|---:|---:|
| source_2 | 431 | 1586707 | 1645204 |
| source_904 | 160539 | 810091166 | 810150445 |
| source_905 | 160716 | 810977424 | 811036697 |
| route_0 | 472 | 2046663 | 2714341 |

分母 d=1.5425015931214148e−08rad，分子 n=−1.9033925608405855e−08rad，gain=−1.2339647293257376；原 endpoint、response、validate_slot_source 均只有 agv_yaw_gain [0.9,1.1] 失败。绝对站位位置1.2391694070871862e−06m、完整姿态1.1016533928597348e−07rad，均通过原限制。carrier yaw gain=1.0000000079393556，AGV translation gain=0.9999959053239099。

## 6. 同一原输入的修改后局部 CPU 复算

`D/endpoint_after.json` 明确标注 **“修正后规则下的局部 CPU 复算”**。`D/endpoint_comparison.json` 由 compare_endpoint.py 对 before/after 原行引用及结果递归核对：除删除 AGV yaw_gain 失败、相应 passed 与新增角色字段外，所有保留数值与检查完全相同。

| 生产路径 | 修改前 | 修改后 |
|---|---|---|
| endpoint_metrics | 唯一 agv_yaw_gain 失败 | passed=true，failures=[] |
| response_metrics(row903) | 同一失败传入 response | passed=true，failures=[] |
| validate_slot_source（Runtime 共用） | 同一失败传入 source | passed=true，failures=[] |
| NumericSourceSink 局部 endpoint consumer fixture | Independent route endpoint differs | 接受同一新规则端点结果 |

reviewer fixture 明确人为种入此前 route/source/count 状态，构造本地 m2_route_complete 事件以执行真实消费者；输出 scope 为 `SEEDED_LOCAL_CONSUMER_ONLY_NO_NATIVE_PROVENANCE_OR_N5_COMPLETION_CLAIM`。N5 没有发出该事件。此测试不重放完整历史、不证明消费历史，也不等于完整 Runtime `_source_checks` 或完整独立审阅已通过。

## 7. 反例、边界与最终回归

新增六项测试覆盖：严格零、正负1e−8rad、正负1e−4rad；原15°显著转向缺失/反向/一半；roll/pitch各0.002rad；±179°最短差为2°及从±π两侧逼近实际编译目标；原位置、横向、carrier yaw gain、carrier/AGV translation gain；错误 articulation/carrier 身份、错误clock、pose/twist NaN与Inf。真实违规仍由保留的固定站位/M0/来源等检查拒绝，非有限数据沿用原 PoseCheckError/ValueError，而不是吞掉异常。

CPU 使用 `C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B`，先执行既有 cpu_context 禁止 Native imports；多机器人套件复用既有 torch CPU线程2与 lifecycle test bootstrap，纯几何测试保持自己的 CpuOnly 禁止导入 Torch/Isaac。Layout-B Collector CPU fixture 需要 HARL buffer 库，仅在其测试子进程内允许该库导入，全部 Isaac/Kit/GPU runtime 导入仍禁止；不修改生产 guard 或依赖。执行器为 `D/run_tests.py`，每模块独立进程，不调用 AppLauncher、SimulationApp 或 Isaac App。

工作目录 `E:\Project\IsaacLab_HARL`，实际主要命令如下；before 仅在修改前执行，两个端点输出用独占创建保留，不能在当前源码上覆盖旧复现。

```powershell
& C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B logs/scan_assignment/20261118_s3_c2_n6_yaw_gain/repro/recompute_endpoint.py before
& C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B logs/scan_assignment/20261118_s3_c2_n6_yaw_gain/repro/recompute_endpoint.py after
& C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B logs/scan_assignment/20261118_s3_c2_n6_yaw_gain/repro/compare_endpoint.py
& C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B -u logs/scan_assignment/20261118_s3_c2_n6_yaw_gain/repro/run_tests.py
& C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B -u logs/scan_assignment/20261118_s3_c2_n6_yaw_gain/repro/run_tests.py test_cr12_layout_b_integration
& C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B logs/scan_assignment/20261118_s3_c2_n6_yaw_gain/repro/verify_protection.py
```

首次新用例试跑暴露两处测试夹具问题：将量化重建 A[0] 当作真实 A0 导致冻结 M0 精确比较失败，以及 pose NaN/Inf 原异常类型应为 PoseCheckError。只修正夹具来源和异常断言；六项定向测试随后通过，下面最终回归在该测试修正之后运行，未据此放宽生产检查。

首轮补充 Layout-B 套件为3通过/1导入错误：cpu_context原本还禁止HARL，Collector fixture在导入buffer时被拦截，尚未运行到业务断言。仅调整上述测试进程导入许可，单独重跑该4项套件；失败日志 `D/test_cr12_layout_b_integration_225253.txt` 保留。其余生产/测试源码未变，无需重复已通过的其他套件。最终汇总按各模块最后完成的日志选择，原首轮和复验JSON均保留。

<!-- N6_TEST_RESULTS -->
| CPU模块 | 通过/执行 | 耗时(s) |
|---|---:|---:|
| test_cr12_task_station_planar_contract | 15/15 | 21.7 |
| test_cr12_task_station_planar_runtime | 11/11 | 375.7 |
| test_cr12_task_station_planar_supervision | 11/11 | 472.92 |
| test_cr12_multi_robot_control | 8/8 | 13.22 |
| test_cr12_multi_robot_numeric_review | 4/4 | 2.83 |
| test_cr12_multi_robot_source_dispatch | 2/2 | 10.91 |
| test_cr12_layout_b_integration | 4/4 | 15.39 |

最终共 **55/55 通过**，0 failures、0 errors、0 skipped。结果 `D/tests_final.json`；最后一次源码/测试修改后执行，测试开始/结束的before/after_source_sha256相同，且与当前文件一致。修改后端点复算记录的生产源码身份亦与最终生产代码一致；修改前复现保留当时旧代码身份。
<!-- N6_TEST_RESULTS_END -->

本轮不运行 N5 完整831槽合成测试、全仓或学习/GAE/checkpoint测试。原日志内 fixture 是明确的 CPU synthetic plant，不能作为 Native 执行证明；测试名称中的 native 表示端口形状或审阅对象，不意味着启动 App。

## 8. Runtime / reviewer 一致解释与历史保护

Runtime:674 与 `_cr12_multi_robot_numeric_review.py:410` 共用 validate_slot_source；Runtime:752 的 route_complete 与 numeric_review:443 共用 endpoint_metrics；`_cr12_task_station_planar_supervision.py:490/504` 也直接重算同一 response/endpoint。没有新增平行算法。直接总结层只同步其职责归类；未执行仍为 NOT_ESTABLISHED，严格零比值仍为 None。

新诊断字段与源码身份属于当前规则，未来运行应按原机制生成新的 preflight/manifest；不能拿 N5 原冻结身份宣称适配新代码。原审阅结果保持为当时规则下的结果，不对历史记录补写新字段、改写失败或重新认证。

[N5 正式报告](LIFECYCLE_MRTA_S3_C2_N5_LAYOUT_B_FIRST_REQUEST_EXECUTION_CLOSURE_REPORT.md) 的事实保持：Physics905 首错；原端点失败；75个完整D12/Reward/Collector，无第76个完整槽，无 Horizon terminal ACK；三机 Capture/Complete/receipt/retirement均0；r0的120步观察未开始；r1/r2是同一次回调被中断，不能写成各自独立同类失败。Bridge接纳902个业务interval，Physics905来源未被接纳，不能因新CPU结果补算一次业务消费。

N5 独立审阅 verified=true/complete=false 与原关闭分层不变：进程资源口径通过不等于原生 RESOURCE_CLOSEOUT 成立；Camera release NOT_EXECUTED、App.close 返回 NOT_OBSERVED、Physical Stop STOP_UNCONFIRMED 均保留。CPU结果也不证明新运行在 Physics905 后会发生什么。

## 9. 约束净增量与工作树保护

硬停止净变化：删除 **1项** `agv_yaw_gain∈[.9,1.1]`；新增硬停止/准入/阈值 **0项**。carrier gain、translation gain、完整姿态/位置/横向、来源/时钟/M0/reference、运动/速度/接触、后续停车与成像合同均未删除或调参。诊断角色标记和汇总归类不新增执行门槛。

Layout-B、N50目标、工件注册、Camera mount、站位、三首请求和 Pair 证据、运输速度/控制器、Reward/Collector/GAE/HAPPO/checkpoint、H9972/K831、依赖与后端均不改。Camera release 失败关闭问题保留为独立事项，不扩展 Shutdown Manager。

起始 branch=main，HEAD=c7758f9ae77ca65bfb2474b91d2a09da0eae99d9，index=[]，工作树88条；基线及既有文件SHA存于 `D/baseline.json`。N5 run-group 61文件含raw以流式SHA核对（哈希不是解码或全量审阅），历史报告与既有工作树分别比对。

<!-- N6_PROTECTION_RESULTS -->
最终检查见 `D/protection.json`：HEAD/branch/index 与起始一致；N5 run-group 61文件及原N5报告SHA保持；其余基线文件除明确列出的3个源码/测试文件、2个导航文件外均保持。对3个文件仅在内存中反向剥离本轮精确增量，其SHA恢复到基线，证明先前已有改动未被覆盖；不使用Git恢复源码。两个导航在N6前缀之后的旧正文SHA与基线完全一致。`git diff --check` 与 `git diff --cached --check` 均通过；新增报告本地链接及空白检查通过。
<!-- N6_PROTECTION_RESULTS_END -->

## 10. 未决事项与下一次 Native 建议

本轮提供了针对 Physics905 首错的源码依据、明确最小修正及同源 CPU 证据，可提交 GPT 审阅作为下一次 Native 复验的依据；不构成已完成三请求闭环，也不自动授予下一次 App 额度。

下一次若获明确授权，建议沿用既定三首请求、Layout-B与H9972/K831，在新独立 run-group 依据当前源码重新冻结，观察实际运输端点通过、120步到站观察、后续定位/采集/receipt/retirement链；仍首错停止，不要求N50全部完成。保存负/近零 gain 的真实诊断，仍以保留的完整姿态和其他原检查决定执行结果。carrier yaw gain仍有原硬停止职责，本轮没有宣称所有小转角比值问题均消除。

下一次运行之后的实际可达性、三机采集、Horizon ACK、资源关闭与Camera release均需分别取得新证据；当前为未验证或独立未决。**本轮在 CPU 报告交付后停止，等待 GPT 审阅；App=0，不进入C3，不提交Git。**

辅助证据对应表（D为本机独立N6证据目录，logs/scan_assignment按仓库既有规则忽略；不纳入Git）：

| 结论／检查项 | 文件位置 | 关键定位 | 用途及限制 |
|---|---|---|---|
| 原始失败与同源局部复算 | `D/endpoint_before.json`、`D/endpoint_after.json` | refs、source_sha256、endpoint/response/slot_source | 原四行SHA及结果；不是Native重跑 |
| 保留数值完全一致 | `D/endpoint_comparison.json` | retained_numeric_and_other_checks_identical | 仅排除已明确修订的失败、passed和角色标记 |
| 真实消费者局部练习 | `D/recompute_endpoint.py`、上列JSON | local_endpoint_review_fixture.scope | 人为种入状态，不伪造N5事件或消费历史 |
| 最终CPU回归 | `D/run_tests.py`、`D/tests_*.json`及各模块日志 | tests/failures/errors、before/after_source_sha256 | CPU端口模型和审阅逻辑，不证明物理执行 |
| 既有工作、N5与Git状态 | `D/baseline.json`、`D/protection.json` | exact_n6_delta_reverse_sha_matches、n5_unchanged、navigation_original_body_sha_matches | 原N5 61文件与报告、原导航正文、开始/结束Git身份 |
