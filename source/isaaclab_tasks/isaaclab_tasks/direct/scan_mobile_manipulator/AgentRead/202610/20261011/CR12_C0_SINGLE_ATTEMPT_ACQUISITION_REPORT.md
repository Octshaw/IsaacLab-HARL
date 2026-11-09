# CR12 C0 唯一余额获取：同配置 attempt_04

日期：2026-10-11（本机 Asia/Shanghai）。本轮结果待 GPT/用户审阅，不自行声明 REVIEW PASS。

## 1. 结果与边界

**本轮唯一 attempt_04 已取得 C0 静止运输的真实 11 tick 前缀：业务 root setter 为 0，joint_5 在第 11 tick 超过原 0.1° 运输门，立即停止。当前静止运输配置自身也会违反该包络。** 全 120 tick 未完成，运输约束不能记为 PASS；原移动资格仍未完成。

运行后诊断汇总遇到 coordinator poisoned，原监督分类为 `CR12_TRANSPORT_HOLD_DIAGNOSTIC_INCOMPLETE`、监督退出码 **1**。保留原始输出；独立离线分析区分已保存的有效物理前缀与不完整的终态汇总。H0 缺少独立初态字段只限制 H0/C0 因果比较，不抹掉 C0 自身运输越界事实。

| 分层项 | 本轮事实 |
|---|---|
| startup_result | App 构造返回、app_ready、原窗口候选核对和 CR12 初始化到达；本次成功不证明历史窗口故障修复 |
| c0_intervention_valid | C0_NO_ROOT_SETTER；末态 native writer 的 root pose attempts/calls、root velocity、额外 joint-state 写入均 0 |
| diagnostic_evidence_valid | 已保存 t0 + 连续 11 tick 的物理前缀可独立核查；完整终态诊断汇总未完成 |
| full_120_tick_window_completed | false；仅 11 业务 tick，前 10 tick 完整通过所有原守卫 |
| transport_constraint_pass | 独立前缀判定 false；原陈旧 `transport_diagnostic.transport_constraint_pass=null` 保留 |
| first_stop_reason / first_failure_tick | 原 `MobileBaseError / mobile_transport`；业务 tick 11；无更早守卫失败 |
| H0_comparability | 原冻结合同对齐共同观测前缀；完整独立初态可比性 INCONCLUSIVE，详见第 6 节 |
| process_exit / owned_tree_closed | target 0、内部 Conda 0、监督 1；全所属树关闭，console drain 完成 |
| App 额度 | 原 3/4 → **4/4**，本轮只创建 1 次；额度耗尽，未创建 05 |

## 2. 本轮授权、复用与最小变化

最新用户指令明确允许剩余 attempt_04 在**没有启动修复、新观测或执行代码变化**的情况下同配置获取缺失 C0。本轮只改变这一余额的使用条件，不增加额度，不伪造 engineering_fix。运行前核实 04 目录/冻结/账本不存在，旧 03 的 10 个所属 PID 均不在运行。

简短补充记录为 `L/authorization_c0_acquisition_20261011.json`，绑定用户本次请求、03 preflight/result/supervisor、旧授权及创建账本。SHA256：`a944bb69179d3d5ff9703ad5be7902af5736e4e453f16e9c34b52383ff883b9d`。旧授权、创建事实及旧 3/4 记录均未修改。

仅生产文件 `E/supervise_cr12_mobile_base_scan.py` 增加本次准入窄分支：精确 attempt_04、C0、实际已用 3/4、03 尚无 C0 物理数据、历史身份链/源码配置匹配、原关闭条件成立。额度计算、互斥锁、启动命令及原完成判据保持；不将例外推广给 C1 或其他尝试。本轮差异单独保存为 `R/supervisor_authorization_delta.patch`，不以整个工作区 diff 代表本轮修改。

执行入口 `E/run_cr12_transport_hold.py`、控制 `E/_cr12_transport_hold.py`、比较合同模块 `E/_cr12_transport_hold_analysis.py`、原 Host/初始化/物理/同步/Camera 路径均未修改。原 C0 CPU **14 方法/42 子例、17 份对应源码哈希**直接复用；前轮 46 方法/116 子例的报告级接受保留，未重跑整套。

本轮准入 CPU **8 方法/32 子例 PASS**，3 文件 AST 检查通过；9 个原启动/完成/额度/锁函数 AST 不变。新离线分析先完成 **5 方法/6 子例 PASS**；运行后只针对实际汇总缺失做局部离线修正和检查，最终证据见第 5 节。无新 App 验证任何离线修正。

## 3. 输入版本、同配置及实际命令

路径缩写（均以仓库根为基准）：

- `T = source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator`
- `E = scripts/environments`
- `L = logs/scan_assignment/20261010_cr12_native_root_move_scan`
- `R = L/repro/c0_acquisition_20261011`

工作目录 `E:\Project\IsaacLab_HARL`；解释器已核实为 `C:\isaacenvs\isaac45_harl\python.exe`。branch `main`、HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`；index 无本轮写入，原未提交工作区保留。运行前相对 03 的 209 项旧输入只允许监督授权接线和既有两份导航更新；04 冻结 **219 项直接输入、23 项 installed 源码**。

原 profile/path/startup_recovery/startup_diagnostics/transport_diagnostic/installed 字典完全相同。04 子进程 argv 与 03 逐项相等，仅 `attempt_03` 路径替换为 `attempt_04`。保留 GUI/D3D12/cuda:0/enable_cameras、external-forces-every-iteration=on、原 import/CUDA 顺序、原窗口 CLI、原私有配置规则。新的 private 来自原始 source，不复用 03 崩溃后的 private；准备时哈希与 03 初始 private 相同：`8bfc571cb3a4501897f2b2bf9f4a40e53862d5eadca77326c91bd32013f70468`。

保持 fixed_lift0_v1/world-fixed、一台 CR12、M1/N1、B0=(0,0,0.053), WXYZ=(1,0,0,0)、六轴零运输目标、原 PD/targets/integrator/trust、±0.1°+1e-12 rad、原几何与 native 检查。horizon360、claim admission3132、dt=1/120、D12 不变。诊断 cap120、warm2、constructor180 秒、全树900 秒均不改变。

以下为 ROOT 实际执行命令（不是待执行建议）：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/freeze_attempt04.py --cpu-summary logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/cpu_supervisor_01/summary.json
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_mobile_base_scan.py --prepare --attempt 4
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_mobile_base_scan.py --run --attempt 4
```

冻结和 prepare 均 exit0、没有创建 App；只有最后一条创建本轮唯一 App。冻结前 SHA `ecaaea535b0f282b65a6db49426fdd01bd67964f625e2f5d0ce7dd80f5a1bd8b`；prepare 按原规则补入 source/private 元数据，原冻结文件及实际 prepared 文件均保留。

完整实际子命令保存在 `L/attempt_04/command.json` 与 supervisor 的 `argv/windows_command_line`，包含全部资产、输出、诊断、private 和 Kit tokens；可执行复现入口已完整列在上方。没有先启动空 App 或预热演示。

## 4. C0 自身物理结果与业务停止语义

实际初始化：reset1，时钟 0→2，原 warm2 后执行一次 q/dq joint-state 初始化；root-state 初始化写入0、hidden settle0、Jacobian extra step0。没有改为写零后稳定两步。t0 的 native q/dq、q_cmd/dq_cmd、integrator previous 与 trust_anchor_q 均六轴0，generation0；trust_radians 仍为原每轴5°，不与零锚点混淆。native clock=[2, 0.01666666753590107]。native provider 每个原 getter 最终各12次（初态1+业务11）、同步12次且不推进时钟。

真实业务 11 tick，最后 native clock=[13, 0.10833333898335695]，受控总计13 tick（warm2+业务11）。Host global/task/partial block 都是11；普通 transition0，transaction0，没有补第12步凑 D12。原 targets 提交检查 `pose_summary.submitted_target_checks=11`；逐 tick command_input generation 为0…10，独立最终 integrator generation 没有成功序列化，不能把陈旧汇总0当末态。

**首个越界是 joint_5、业务 tick11：native q=0.0017685125349089503 rad（约0.1013283043°），对六轴零目标的绝对误差超过 0.0017453292519943296 rad + 1e-12。** tick10 q5=0.001726139453239739 rad，仍在门内。原反馈产生非零 q_cmd/dq_cmd，未强制写零、未重新定义运输目标；本轮不重算历史反馈公式或速度条件分析。

tick1–10 fully_guarded；tick11 clock/joint/contact 通过，运输门拒绝后 geometry/frame/render-clock 标为 NOT_RUN。原 native root/body/FK/Jacobian/instantaneous twist 检查已有实际读回，不能把未到达的后续守卫填 PASS。根部 native pose 在已观察前缀保持，路径长度0，已观察 root twist/FD0只限本次前缀。

业务 root pose attempts/calls=0，root velocity writes=0，额外 joint-state writes=0，以末态 `mobile_execution.native` 及每行 `write_calls=0` 为据。`native.physics_step_calls=0` 是 writer 自己没有推进物理，并非 Host 业务步数0。root command/B0 字段只是静止参考，不代表调用 setter。

Camera 没有 ON 或实际采集 begin/request；Host `request_count=1` 的源码来源是 `len(self.claims)`，即 claim 记录数1，`bind_count=1`；原 `result.requests=[]` 保持，均不等于 Camera 实际 request_count0。业务 render5；没有扫描 C/R/F、delivery、退役或完成的普通 transition。claim/binding 保留，`STOP_UNCONFIRMED`、finished=false、pending_result=false；admitted publication 是历史准入快照，不冒充当前 authority。

Camera 资源 release 有效1次、resources_released=true，先 release 后 sim.stop；业务 OFF quiet 没有确认（confirmed=false、quiet opportunities0）、retire0。原终态 capture 查询因 poisoned 抛错，最终 pending-terminal/terminal/ACK 汇总缺失，不伪填0或完成。资源清理与扫描任务完成分开。

## 5. 原记录错误与离线分层

原控制已将失败 tick 写入 `transport_hold_ticks.jsonl`，原 `preserve_mobile_failure` 已保存11步的 Host/mobile/native 末态。随后 `run_cr12_transport_hold.py::preserve_diagnostic` 在局部计算诊断 summary 后，构建 lifecycle 字段时调用 `capture_pending_terminal_artifacts()`；coordinator 已因 physical_step 的原 mobile_transport 异常 poisoned，查询抛出 `LifecycleCoordinatorRuntimeError`。因此后面的 `recorder.result.update(transport_diagnostic=diagnostic, ...)` 未执行。

这解释了原 `result.transport_diagnostic` 为什么仍是 t0：completed_business_ticks0、RUNNING、counters0、native reads1、transport null。它的初态快照可用，末态字段陈旧。另一个 `pose_summary.final_q/final_dq` 是 tick10 的旧成功快照，最后 q/dq 必须取 raw tick11/native last_record。

原 result.status=FAILED，primary failures 中保留 mobile_transport；secondary_failures 单列汇总异常。原 result.classification=`CR12_TRANSPORT_HOLD_WINDOW_COMPLETED_FAIL` 是失败标签，不证明120完成。原 S 九个业务完成检查 false、E_natural_exit 与 S_instrumented_startup true；不能解读为九项真实物理门都失败。没有为 exit0 修改判据、原 result、原 supervisor 或原 raw。

离线修正仅从各自保存的真实来源检查 C0 前缀，终态字段缺失继续披露；不执行控制、不补读 native、不补物理、不构造 authority/terminal。分析脚本和受影响 CPU 证据位于 R，原始文件前后哈希保护。

最终离线分类为 `VALID_C0_TRANSPORT_FAILURE_WITH_INCOMPLETE_FINAL_DIAGNOSTICS`：六组独立物理前缀检查全部通过，`valid_c0_observation=true / transport_constraint_pass=false`；严格终态 summary 检查仍未通过。补充的真实已保存 JSON 只读检查及两个克隆负例为 **3 方法/2 子例 PASS**；与运行前不重复计数后，离线检查共 **8 方法/8 子例**。旧测试快照01保留，不重复计入。以下实际 CPU/分析命令全部 exit0，没有 App/CUDA/physics：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/run_supervisor_cpu.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/test_offline_analysis_cpu.py cpu_offline_analysis_02
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/test_offline_analysis_cpu.py cpu_offline_analysis_03
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/analyze_attempt04.py
```

下面仅是实际11 tick的各轴最大绝对误差/速度，不是完整120 tick通过表。六轴运输目标为0，故 max|q|就是绝对运输误差；q_cmd/dq_cmd另列于CSV/JSON和曲线，不与实际q/dq混用。

| 关节 | 最大绝对 q (rad) | 最大绝对 dq (rad/s) |
|---|---:|---:|
| joint_1 | 0.000230779289268 | 0.00630340771750 |
| joint_2 | 0.000078922894318 | 0.00466980319470 |
| joint_3 | 0.001003447920084 | 0.01275625638664 |
| joint_4 | 0.000513022299856 | 0.00898022577167 |
| joint_5 | **0.001768512534909** | 0.03620471060276 |
| joint_6 | 0.000426818733104 | 0.02351943217218 |

已保存紧凑 [六轴 CSV](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/attempt_04_six_joint_observations.csv) 和 [六轴实测曲线 PNG](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/attempt_04_six_joint_observations.png)。图为已有 H0/C0 绝对 q/dq 及各自命令，左右列单位分别 rad / rad/s；虚点水平线表示运输界限。已实际打开检查可读性，接近重合不等于因果等价。没有制作缺失 t0 曲线或120tick外推。

## 6. H0 对照及归因限制

沿用原冻结 comparison_contract，rtol0、joint/command atol2e-6、root pose/twist1e-5、clock1e-7；按同 business tick/native clock 对齐，没有重置零点、时间平移、插值或轨迹拼接。

共同业务tick1–11全部对齐；四种量各自六轴的 numeric_close 均为 true。跨六轴/11tick的最大绝对差如下（原容差均2e-6；角位置单位rad，角速度单位rad/s）：

| 比较量 | H0/C0 最大绝对差 |
|---|---:|
| native q | 2.255546860396862e-10 |
| native dq | 2.3283064365386963e-08 |
| q_cmd | 2.9103830456733704e-11 |
| dq_cmd | 1.862645149230957e-09 |

12组冻结配置条件 MATCH，包括控制、PD、初始化、native mapping、Camera配置/时钟、physics、目标hash与运输零目标；`available_observations_match=true`。但完整初态比较仍为 **INCONCLUSIVE**：H0 缺失 `dq_cmd`、`root_link_velocity_w`、`root_com_velocity_w`、`integrator_generation`、`integrator_previous`、`trust_anchor_q` 六项；其 t0 `q/dq` 是初始化缓存来源，不是独立 native 初态。可观察的 clock/q/dq/q_cmd/root pose数值相符与“完整初态独立可比”分开报告，未从tick1反推缺失量。

即使共同前缀数值接近，也不能由此断言 H0 偏移完全与 root setter 无关，更不能指定 PD、重力或初始化为唯一根因。本轮证据支持优先处理静止运输保持前提。历史 pose-only 速度接口问题继续独立保留；未重算旧条件分析，不把历史11tick twist0外推到后续。

## 7. 退出与保护核对

2026-10-11 20:38:09 启动监督，20:38:40 结束；constructor **21.562秒**、全所属树 **30.781秒**。target PID28140、内部 Conda PID10916 均自然 exit0；ROOT 实际监督命令 exit1。43 个曾见所属 PID 全部退出，remaining=[]、console drain=true、supervisor_errors=[]、timeout=false、termination_requested=false。ROOT 随后用 Get-CimInstance 核对该43 PID，无存活匹配、未终止其他程序。

运行后、导航更新前：219 frozen inputs 全匹配，29资产/23 installed/58历史文件全部一致，旧01–03六份预算账本未变，04 reservation→preflight→process_created 身份链完整。真实 user.config 的 SHA/size/mtime 不变。04 private 正常退出写回单列，不作为新启动输入，也不冒充准备时字节不变。HEAD/main/index保持。

本轮仅新增04及本轮授权/repro/report，局部更新两份导航；旧报告、raw、账本不覆盖不移动。导航更新后冻结差异仅 TASK_PROGRESS/REPORT_INDEX 两份文档，执行输入仍对应运行字节。9份Python语法、24处新链接与保护检查通过，摘要在 `R/closeout_audit.json`。随后仅精确化本文 trust_anchor_q 与 Host request_count 的措辞；最终文档哈希、链接和原输入未变核对单独保留在 `R/closeout_document_audit.json`，不重复CPU或App。原收口实际命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/closeout_audit.py
```

停止后未再调用业务物理；源码异常路径和11行/Host/native计数相互吻合。cleanup后没有独立再读一份 native clock，本报告不将未保存的关闭后时钟包装为直接测量。

## 8. 唯一下一步建议与停止

建议下一轮先限定审阅“当前零目标静止运输保持为何越过0.1°”的机制与可接受修正设计，基于本次已保存 C0 前缀讨论；本轮不实施调参、settle、门限放宽或新实验。记录汇总的 poisoned 查询缺陷一并交接，尚未修 runtime、尚未新 App 验证。

本轮一次获取和离线分析后停止，累计4/4。未进行 C1、动态移动、Scanner采集、velocity注入、carrier/USD重构、双机、HAPPO、checkpoint、视频/重复RGB、Git写操作或额外人工GUI验收。原 H0 FAIL、启动 FAIL、L3 PARTIAL/exit1 及历史审阅边界均保留。

## 辅助证据对应表

| 结论/检查项 | 文件位置 | 关键字段或定位 | 用途 |
|---|---|---|---|
| 原始运行和停止 | [result.json](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_04/result.json)、[ticks JSONL](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_04/transport_hold_ticks.jsonl) | failures、secondary_failures、mobile_execution、host_summary、business_step1–11 | 初态与末态来源分开，保留陈旧字段 |
| 真实退出及额度 | [supervisor_result](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_04/supervisor_result.json)、[ROOT退出记录](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/supervisor_invocation_result.json)、[OS核对](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/owned_process_postcheck.json) | exit1、budget_after4/4、closed/drain | 自然退出与业务结果独立 |
| 实际命令及冻结 | [command](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_04/command.json)、[preflight](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_04/preflight.json)、[同配置核对](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/same_configuration_audit.json) | argv、219 direct inputs、配置字典一致 | 03→04仅允许身份/路径/授权元数据变化 |
| 窄授权与局部CPU | [补充授权](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/authorization_c0_acquisition_20261011.json)、[CPU8/32](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/cpu_supervisor_01/summary.json)、[监督差异](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/supervisor_authorization_delta.patch) | existing balance、exact4/C0、AST unchanged | 不增加App、不改原完成谓词 |
| 复用与保护 | [输入复用审计](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/input_reuse_audit.json)、[运行后保护审计](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/protected_inputs_postrun_audit.json) | 原CPU14/42、29资产、23installed、58历史、source config/index | 未变部分直接复用 |
| 记录错误源码 | [run_cr12_transport_hold.py](../../../../../../../../scripts/environments/run_cr12_transport_hold.py) | preserve_diagnostic，terminal capture先于recorder.update | 源码解释；生产文件本轮未改 |
| C0自身与H0分层分析 | [离线结果](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/attempt_04_offline_analysis.json)、[独立运行审计](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/runtime_independent_audit.json) | c0_own_evidence、strict_final_summary_audit、h0_cross_run_comparison | C0有效越界与终态不完整并存，H0因果边界保留 |
| 离线局部检查 | [运行前5/6](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/cpu_offline_analysis_02/summary.json)、[保存前缀3/2](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/c0_acquisition_20261011/cpu_offline_analysis_03/summary.json) | source_sha256、no App/physics、原始输入未变 | 只读离线修正，非新运行验证 |
| 历史上下文 | [前轮静止诊断报告](CR12_TRANSPORT_HOLD_BASELINE_AND_ROOT_SETTER_DIAGNOSIS_REPORT.md)、[H0报告](CR12_MOBILE_STARTUP_RECOVERY_AND_MOVE_SCAN_RUNTIME_REPORT.md) | 03启动FAIL、H0运输FAIL | 原结论不回写 |
