# CR12 Mounted Native Drive Target Evidence — Scheme C Implementation and Bounded Capture

日期：2026-10-19。状态：**NATIVE_DRIVE_TARGET_CAPTURE_COMPLETE / SAMPLED_NATIVE_DRIVE_TARGETS_MATCH_SOURCE / MILESTONE_STOP，待 GPT／用户审阅**。本报告不标 REVIEW PASS。

1. **两个正常API均取得有效native读回**：同一原floating CR12 articulation view的 `get_dof_position_targets()`、`get_dof_velocity_targets()` 各attempt4、success4；不是提交目标后的回读，也不是controller缓存。
2. **completed=1、2、3、4的六轴position targets与velocity targets均为 `[0,0,0,0,0,0]`**，分别为rad与rad/s，原始CPU NumPy float32 `[1,6]`。
3. **与当前Stage的pre-PLAY composed目标精确一致**：六轴position target为authored 0°，velocity target为schema fallback 0°/s；48个native目标标量与源值换算后均数值相等，未使用readiness的1e-4作为比较容差。
4. **原readiness仍未成立，完整通过0/4**：link-origin线速度仅样本3、4≤1e-4 m/s；root角速度四次均>1e-4 rad/s。实际q/dq非零，详见下表；q偏离目标不是目标加载差异。
5. **四样本取证、零runtime目标写入与资源关闭成立**：物理5=init4+measurement0+drain1；42个PID＋creation-time身份全部自然exit0，force0、残留0。真实App只使用1/3次、57.969/2700秒；target/Conda/supervisor退出码均0。
6. **这排除了所采样时刻“非零／不同的native目标导致该偏差”这一解释**，并将目标值从假设推进为正常API证据；不证明step-0 native状态、未采样时刻、实际隐式drive力矩或唯一角速度根因。非关键property stack/source-layer元数据本次UNKNOWN，原因见下文。
7. **下一步唯一优先动作**：另行审阅一次最多60个completed区间、约0.500000026秒的零runtime目标被动稳定实验；保持现有配置、原硬保护和1e-4观察门，到界即停。本轮未执行该实验，不要求先解释全部耦合动力学或补step-0。

## 范围、前提与实现

工作目录 `E:\Project\IsaacLab_HARL`。沿用[2026-10-18源码／CPU诊断](../20261018/CR12_MOUNTED_INITIAL_DYNAMICS_SOURCE_AND_CPU_DIAGNOSIS_REPORT.md)的Scheme C，以及[2026-10-16挂载readiness运行前置](../20261016/CR12_MOUNTED_INITIALIZATION_READINESS_AND_CONDITIONAL_MOTION_REPORT.md)。旧报告、旧FAIL、旧1/4 App和旧退出码保持。本轮不重做68项历史复算或Poisson/Fabric调查。

缩写：`E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`L=logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/`，`R=L/repro/`，`A=L/attempt_01/`，均相对仓库根。

新增显式profile `cr12_mounted_native_drive_evidence_v1`，case/role `MOUNTED_DRIVE_TARGET_EVIDENCE`。新增 `E/_cr12_mounted_drive_capture.py`、`_contract.py`、`_runtime.py`、`_supervision.py`（后三者完整前缀均为 `_cr12_mounted_drive_`），及薄入口 `run_cr12_mounted_drive_evidence.py`、`supervise_cr12_mounted_drive_evidence.py`；新增4个定向测试文件 `Q/test_cr12_mounted_drive_{capture,runtime,supervision,entry}.py`。

旧代码仅3处窄接线：`run_cr12_carrier_transfer.py`增加默认None的pre-PLAY只读hook；`run_cr12_mounted_transfer.py`仅在显式提供时转发；`supervise_cr12_carrier_poisson_reference.py`增加新profile路由、独立3/2700预算及诊断结果投影。旧readiness runtime/adapter/contract/supervision、原mounted adapter与scene均保持原字节。旧profile的早期readiness通过和四样本失败行为由定向CPU检查覆盖。

pre-PLAY hook位于原场景author、设置和configuration snapshot之后、首次PLAY之前，使用当时Stage和实际joint paths；不Create/Set属性，不更改edit target。运行模式复用原serial owner与硬保护，readiness仅记录。即使第2样本连续通过，仍采到第4样本；合法source/native DIFFERENCE同样允许采满。runtime的target/submit与adapter的freeze/hold/setter入口显式拒绝，不依赖本轮速度恰好失败。

保留GPU dynamics／GPU broadphase／TGS、Fabric-off、单CPU NumPy SimulationView、120Hz异步、floating CR12与excluded fixed mount、原carrier shape、质量／惯量／重力／PD／限制／碰撞／包络、GUI/D3D12及私有配置。未修改sleep/stabilization、门限或任何物理条件，未加非项目CUPTI/driver插桩；无Lab reset、手动step或额外warmup App。

## Pre-PLAY composed属性及映射

24项关键属性均通过真实schema getter取得有限值；6个position target有authored opinion，其余18项为schema fallback。没有blocked、missing或None值被补成0；这些源值不是native实测状态。

| 属性 | 实际属性名 | 类型／单位 | 六轴Get值 | HasAuthoredValueOpinion | Resolve source |
|---|---|---|---|---|---|
| state position | `state:angular:physics:position` | float / degree | 全0 | false | Fallback |
| state velocity | `state:angular:physics:velocity` | float / degree/second | 全0 | false | Fallback |
| drive position target | `drive:angular:physics:targetPosition` | float / degree | 全0 | true | Default |
| drive velocity target | `drive:angular:physics:targetVelocity` | float / degree/second | 全0 | false | Fallback |

来源快照保存当前Stage root/session layer、edit target前后值及stopped context。**可选元数据限制**：本次24次 `GetPropertyStack()` 无参调用收到当前绑定的 `ArgumentError`，其签名要求显式 `UsdTimeCode`。因此property stack和source_layers均保留None＋具体异常，解释为UNKNOWN；不能声称“没有来源层”或“API没有该功能”。`Get()`、HasAuthoredValueOpinion、GetResolveInfo/GetSource/ValueIsBlocked均有效。该非关键缺口不影响本次目标比较，未为补它创建第二App或重写当前Stage的历史值。

映射由当前original articulation的names、dof_paths、rotational types和原provider joint_ids独立建立，未从六列零值反推排序或单位：

| joint name | 当前prim / native DOF path | composed joint type | native index | native type |
|---|---|---|---|---|
| joint_1 | `/World/CR12/joints/joint_1` | PhysicsRevoluteJoint | 0 | 0 / Rotation |
| joint_2 | `/World/CR12/joints/joint_2` | PhysicsRevoluteJoint | 1 | 0 / Rotation |
| joint_3 | `/World/CR12/joints/joint_3` | PhysicsRevoluteJoint | 2 | 0 / Rotation |
| joint_4 | `/World/CR12/joints/joint_4` | PhysicsRevoluteJoint | 3 | 0 / Rotation |
| joint_5 | `/World/CR12/joints/joint_5` | PhysicsRevoluteJoint | 4 | 0 / Rotation |
| joint_6 | `/World/CR12/joints/joint_6` | PhysicsRevoluteJoint | 5 | 0 / Rotation |

本机冻结的 `omni.physics.tensors/impl/api.py` 中position getter（1645起）、velocity getter（1674起）明确rotational单位为rad、rad/s；backend返回false时wrapper先抛异常，随后才可能返回预分配数组。CPU检查覆盖该实际wrapper路径，未要求ndarray API返回不存在的成功布尔值。type0=Rotation见同文件677起。上述installed文件SHA绑定在preflight中；行号仅便于导航。

## 四个固定时刻：source / native / actual

`h=0.008333333767950535 s` 在App前冻结；采样是合法legacy callback的OUTSIDE_STEP，pre=post=1…4。每次getter保存原view、owner、Stage/PLAY和clock，实际调用后立即复制原buffer packet，再检查后clock/context。八个原始packet均为CPU NumPy float32 `[1,6]`，strides `[24,4]`、C-contiguous、finite，无CUDA复制、reshape、排序补列或默认返回。

| completed | native completed time (s) | native position targets (rad) | native velocity targets (rad/s) | 对source |
|---|---:|---|---|---|
| 1 | 0.0083333337679505348 | `[0,0,0,0,0,0]` | `[0,0,0,0,0,0]` | MATCH |
| 2 | 0.01666666753590107 | `[0,0,0,0,0,0]` | `[0,0,0,0,0,0]` | MATCH |
| 3 | 0.025000001303851604 | `[0,0,0,0,0,0]` | `[0,0,0,0,0,0]` | MATCH |
| 4 | 0.033333335071802139 | `[0,0,0,0,0,0]` | `[0,0,0,0,0,0]` | MATCH |

source→native规则预先冻结为float64(source)×π/180一次，再按float32表示比较；零值采用精确数值零，+0/-0等价。非零规则通过不同值、置换轴CPU反例核对，运行后未选epsilon。本次48项 `native−source_converted`、`native−source_quantized` 均0。

以下是同期实际状态（显示10位有效数字，完整float32→JSON值保存在raw及analysis）；顺序由上表独立映射。每轴 `target_position−actual_q = −q`，`target_velocity−actual_dq = −dq`，对应完整差值逐轴保存在 `R/analysis.json → independent_comparison.rows`，不把实际状态偏差改写成目标差异。

| completed | 实际量 | joint_1 | joint_2 | joint_3 | joint_4 | joint_5 | joint_6 |
|---|---|---:|---:|---:|---:|---:|---:|
| 1 | q (rad) | -3.452247256e-05 | -1.449741467e-05 | 3.061459211e-05 | -5.36036132e-05 | 0.0002003247646 | 0.0001643135911 |
| 1 | dq (rad/s) | -0.005968110636 | -0.003259054385 | 0.006604185794 | -0.007188230753 | 0.03385907039 | 0.02355668508 |
| 2 | q (rad) | -9.0395195e-05 | -4.028794501e-05 | 0.0001030283529 | -0.0001131466415 | 0.000503480318 | 0.0003283749102 |
| 2 | dq (rad/s) | -0.005931379739 | -0.003445846261 | 0.01011069585 | -0.008006281219 | 0.03653302044 | 0.01589143835 |
| 3 | q (rad) | -0.0001368289668 | -6.118369492e-05 | 0.0001947667624 | -0.000183336073 | 0.0007913940935 | 0.0004183193378 |
| 3 | dq (rad/s) | -0.004778656177 | -0.002284170594 | 0.0117214974 | -0.00906583108 | 0.03261812031 | 0.007182293106 |
| 4 | q (rad) | -0.000173286986 | -7.232852658e-05 | 0.0002965505992 | -0.0002594049147 | 0.001040149946 | 0.0004455976014 |
| 4 | dq (rad/s) | -0.003491220064 | -0.001154575846 | 0.0126069719 | -0.009479078464 | 0.02772551775 | 0.0006899058353 |

| completed | link-origin线速度norm (m/s) | root角速度norm (rad/s) | 线速度≤1e-4 | 角速度≤1e-4 | 完整readiness / 连续次数 |
|---|---:|---:|---|---|---|
| 1 | 0.000107421838748 | 0.000172424868267 | FAIL | FAIL | FAIL / 0 |
| 2 | 0.000127701496847 | 0.000201445972929 | FAIL | FAIL | FAIL / 0 |
| 3 | 9.15036607764e-05 | 0.000129860211749 | PASS | FAIL | FAIL / 0 |
| 4 | 9.29905958343e-05 | 0.000157361306382 | PASS | FAIL | FAIL / 0 |

完整readiness0/4，连续两样本条件未满足。root/COM/link-origin速度、carrier actual、root/agv、FK/J、瞬时twist、mount、joint、包络及禁止接触门全部保留并复核通过；原controller仅初始化一次，initial_q/previous/anchor/trust/generation不发生提交变化。这些四样本数值与前轮封存数值一致，不推出长期收敛或振荡结论。

## 取证完成、零写入与关闭分层

| 层级 | 本轮结论 |
|---|---|
| PREPLAY_COMPOSED_STATE_AND_TARGET_EVIDENCE | 24项关键值成立；property stack/source layers UNKNOWN |
| NATIVE_DRIVE_TARGET_CAPTURE_COMPLETE | 两API各attempt4/success4；完整4，PARTIAL0 |
| SAMPLED_NATIVE_TARGETS_MATCH_SOURCE | 四时刻六轴两目标，48项精确MATCH |
| READINESS_OBSERVATION | NOT_ESTABLISHED，0/4；不影响诊断完成 |
| ZERO_RUNTIME_TARGET_WRITES | 成立；q_ref、joint/carrier target、commit、root/joint-state/外力写入均0 |
| RESOURCE_CLOSEOUT_STATUS | PASS / OWNED_REMAINDER_ZERO；42身份自然exit0 |

原场景author初始drive参数，以及原停止态cleanup属于原场景生命周期，不计作新增runtime控制写入，也未为零写入改变它们。第4样本后先封存入口，再请求停止；target sample journal109/170/228/286均在seal290之前。4对owner entry/exit完整、串行线程迁移1次、重入／重复／跳步拒绝记录0；drain未补第5样本。

| 预算项 | 本轮实际 | 上限 |
|---|---:|---:|
| fresh App / 累计所属树 | 1 / 57.969 s | 3 / 2700 s |
| constructor | 23.406 s | 180 s |
| 每App所属树 | 57.969 s | 900 s |
| closing（包含在所属树） | 16.250 s | 60 s |
| stopped Stage | 11 outer updates / 13.547 s | 120 / 120 s |
| PLAY | 5 outer updates / 1.985 s | 60 / 30 s |
| initialization / measurement / drain | 4 / 0 / 1 | 4 / 0 / 4 |
| total started / completed / pending | 5 / 5 / 0 | 8 / 8 / 独立记录 |

**drain上限为4，实际为1**；方案C旧文稿将旧实际1误称上限的原文不回写。outer update不等于physics步。本轮一次PLAY，无reset，不借用任何历史额度；剩余2槽不使用。

关闭复用 `cr12_role_aware_closeout_v1`：CORE10／AUXILIARY30／UNKNOWN2共42个PID＋creation-time身份，实际持有句柄exit code全0；force requests/force events均0、无所属残留。target/Conda/supervisor均exit0。`app_close_returned=NOT_OBSERVED`、`post_close_clock_evidence=UNKNOWN`、Python entry尾部退出字段未写回／`output_complete=false`保持原事实；自然退出0不补造这些字段。

共享框架的 `advance_allowed=true` 只表达本轮诊断及收口通过；同时 `qualified=false`、`motion_qualification=false`、`milestone_stop_required=true`，不授予下一阶段资格。

明确保留：`STEP_ZERO_NATIVE_STATE_UNKNOWN`；`MOUNTED_Q_REF_FREEZE_NOT_RUN`；`MOUNTED_CARRIER_TARGET_NOT_RUN`；`MOUNTED_MOTION_AND_HOLD_NOT_RUN`；`CR12_FULL_NAV_PARK_NOT_QUALIFIED`；`SCANNING_AND_LEARNING_NOT_RUN`。本轮无MRTA、authority事务、训练、checkpoint或Git写入。

## CPU检查、工程问题与复现命令

最终针对性CPU **31方法／56子例PASS**，AST＋py_compile通过，source hash稳定，App/CUDA/physics均0。覆盖真实schema authored/fallback/blocked/missing/None、非零换算／置换、原getter转发与失败缓存、shape/dtype/非有限值、buffer复用、部分成功、owner/clock/跳步/重入、速度全失败与提前readiness通过、有差异仍完成、零写入、采样/drain互斥、旧profile行为及关闭分层。只运行两项受影响旧入口检查，没有重跑历史完整资格。

工程记录集中在 `R/repair_journal.jsonl`：开发期间修复USD CPU fixture插件注册路径、manifest重复keyword与合成fixture buffer生命周期；CPU01断言30/30方法通过，但监督器来源完整性修正发生在该轮期间，hash稳定性false，因此保留FAIL、不用于App准入。冻结后CPU02为31/56 PASS。第一次prepare在App创建前拒绝过期历史conhost哈希；只重新审计原两种helper的当前签名/哈希，当前conhost微软签名Valid，路径、版本与角色用途保持，未修改任何系统文件。历史SHA差异原因UNKNOWN，旧证据不改。修正后的prepare通过，没有消耗额外App。

解释器固定为 `C:\isaacenvs\isaac45_harl\python.exe`，通过下述Conda执行；工作目录固定为 `E:\Project\IsaacLab_HARL`。以下为本轮实际命令，**展示供审查，不授权重放真实App**：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/run_cpu.py 01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/run_cpu.py 02
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/admission_review.py 02
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/prepare_drive.py --attempt 1 --reason logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/attempt_01_reason.json --cpu logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/cpu_drive_02.json
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/supervise_cr12_mounted_drive_evidence.py --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/analyze_drive.py
```

prepare命令在helper证据修复前后各执行一次；首次未建立attempt或创建App。App实际派生启动参数（包括GUI、D3D12、camera/window/private config、原启动恢复）在 `A/command.json`。`analyze_drive.py` 从raw独立比较24轴时刻／48目标标量，并重跑只读监督复核；无新增physics。

运行冻结87份直接repo输入、22份必要installed接口、30份资产；运行快照及CPU绑定均通过。受保护19份直接历史证据、真实user.config、资产／installed、HEAD/index保持；HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index原为空且字节哈希不变。未建立全仓库或全安装库存。导航修改前的TASK_PROGRESS/REPORT_INDEX字节副本在R，历史正文不回写。

## 证据解释与唯一后续建议

当前证据支持“原native drive在四个合法边界返回的关节位置目标及速度目标均为零”，且与最终composed配置一致。无法据此证明实际隐式力矩、每个solver子步的目标、step-0状态、mount反力分配或唯一非零角速度根因；本轮不新增PD近似力矩、反力、力臂或GPU trace。源fallback不是native状态，后续实际q/dq也不能倒推step-0。

唯一建议是另行审阅**最多60个completed区间（60h=0.5000000260770321 s）的被动稳定窗口**：使用相同挂载配置和原零runtime目标路径，硬几何/native/owner/joint/mount/接触保护不变，保存速度及原连续两样本readiness时序，硬失败即时停、到界必停；无自动q_ref／目标／hold／NAV晋级。它用于观察短窗口内是否出现稳定趋势，不预承诺一定收敛，不改变成功门限。本轮到此停止，未执行该建议。

## 辅助证据对应表

| 结论／检查项 | 文件位置 | 关键字段或定位 | 用途 |
|---|---|---|---|
| 独立raw复核／逐轴比较 | [analysis.json](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/analysis.json)；[analyze_drive.py](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/analyze_drive.py) | provenance、independent_comparison、samples、reconcile | 24轴时刻／48目标、差值、readiness及边界 |
| 实际采集原始事件 | [probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/attempt_01/probe_trace.jsonl)；[result.json](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/attempt_01/result.json) | mounted_preplay_composed_evidence、mounted_drive_target_*、runtime | 原view/owner/clock、源元数据UNKNOWN、packet与零写入 |
| 角色关闭／真实退出 | [supervisor_result.json](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/attempt_01/supervisor_result.json)；[process_roles.jsonl](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/attempt_01/process_roles.jsonl) | owned_process_exit_records、closeout、force、remaining | 42身份、实际exit0；不补造app.close尾部 |
| 独立App预算 | [app_ledger.jsonl](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/app_ledger.jsonl)；[preflight.json](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/attempt_01/preflight.json) | reserved/process_created/completed、limits | 1/3、57.969/2700；原drain上限4 |
| CPU与工程历史 | [cpu_drive_02.json](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/cpu_drive_02.json)；[CPU02完整输出](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/cpu_drive_02.txt)；[CPU01保留FAIL](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/cpu_drive_01.json)；[repair journal](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/repair_journal.jsonl) | 31/56、source_sha256、失败→修复 | 针对性检查及普通问题，不抹旧失败 |
| 配置／源码保护 | [baseline.json](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/baseline.json)；[final_integrity.json](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/final_integrity.json)；[helper身份](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/repro/helper_image_evidence.json) | hashes、HEAD/index、before导航副本 | 保护直接输入／旧证据；helper旧hash差异不归因 |
| 入口与实际命令 | [薄运行入口](../../../../../../../../scripts/environments/run_cr12_mounted_drive_evidence.py)；[command.json](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_drive_target_evidence/attempt_01/command.json) | preplay_evidence / run_evidence、argv | 新profile窄接线及派生App参数 |
