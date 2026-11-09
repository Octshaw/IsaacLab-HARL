# CR12 Root–Link Velocity Disagreement — Single Sleep-State Query Implementation and Runtime

日期：2026-10-24。实施、定向 CPU、单次真实 App、独立 raw 复核和资源退出核对完成；**本轮新结果待 GPT／用户审阅**。诊断COMPLETE、原source PARTIAL；所属进程已全部退出，但原role-aware资源总判定FAIL保持。前轮 API 审查第7—8节 C 方案已获本轮指令限定接受；历史报告及其待审文字不回写。

1. **是否接入？** 新显式 `cr12_root_link_sleep_state_diagnostic_v1` 已正式接入实际 App 的 `IPhysxSimulation.is_sleeping`；旧 L→R 补读关闭，额外 velocity getter 为0。旧 profile 保持原行为。
2. **何时首次触发？** fresh b=2，row919／completed921，t=7.675000400282443 s。R0 非零，完整 L0 的7×6为数值零，原包及精确数值见下方。触发来自运行首差异，未硬编码919，也未要求先超过1e-4。
3. **绑定来自哪里？** 当前 Stage ID `9223006` 来自 `runtime.identity.stage_id`；路径 `/World/CR12/agv` 来自 fresh `info['body_paths']['agv']` 与 native映射，`PhysicsSchemaTools.sdfPathToInt` 实际编码为 `67109889`。相同 root/body对象只查询一次。
4. **调用及返回？** attempted1／returned1／exception0；实际原始返回为 `builtins.bool: True`，绑定与 context 成立，解释为 `API_REPORTED_TRUE`。
5. **context与原sample？** owner／Stage／view／PLAY／clock前后一致，原sample逐值未改；无新增 physics、update或控制写入。此证据不证明两个速度包与sleep构成原子快照，也不证明接口内部绝无同步副作用。
6. **原writer？** 原 `root_body_twist_max_abs=0.00014909461606293917 > 0.0001`，writer实际 FAILED、source PARTIAL。此boundary未发source receipt；后续FK/Jacobian/instantaneous twist一致性检查及tracking、FD、base运动检查未执行，详见原计数差分；原8个getter及copy已完成。sleep True没有恢复资格。
7. **结果支持什么？** 仅支持“查询时接口报告sleep，与本次速度分歧共现”。不证明刚进入sleep、sleep为原因、link零正确或root陈旧。
8. **覆盖与权限？** 903提交／返回／合格消费、中央4行witness、平移／yaw／站位PASS；停车16点／15完整停发区间 PREFIX_ONLY、0合格、PARK未建立。2项加速度DEVIATION保留，snapshot／preview NOT_RUN；actual arm BLOCKED，Camera／Host／learning NOT_RUN。
9. **预算与关闭？** 1/1 App，所属树 220.969s/900s；physics 922=2初始化+919测量+1drain，pending0；source921，sleep1。所属身份全部退出，force0、残留0；关闭分层见下表，app.close返回仍UNKNOWN。
10. **下一项最小建议？** 用本轮绑定和7条诊断事件补充前轮维护方问题，优先确认该安装版本在sleep时root/link COM getter的更新与有效性语义，再审议是否需要source合同修订。仅建议，不发送材料、不追加App、不实施sleep-aware零速度或canonical修复。

| 分层字段 | 本轮结果 |
|---|---|
| TRIGGER | OBSERVED |
| SLEEP_QUERY | RETURNED |
| SLEEP_STATE | API_REPORTED_TRUE |
| ORIGINAL_SOURCE | PARTIAL；原root/body门FAILED |
| DIAGNOSTIC_CAPTURE | COMPLETE，独立复核成立 |
| RESOURCE_CLOSEOUT | FAIL；resource_closeout_pass=False，44身份已退出，force0／remainder0 |
| ACTUAL_ARM_ENABLE | BLOCKED |

## 首读、一次查询与原检查

完整getter序列及立即独立copy、公共clock、mounted/contact/passive/drive-target保护完成后，在原writer之前锁存并durable保存首读。raw sequence58943为begin，58944绑定，58945attempt，58946原始returned，58947调用后context，58948end，58949独立native counts。原 sample/getter引用和完整owner／view身份保存在 [sleep_projection.json](../../../../../../../../logs/scan_assignment/20261024_cr12_root_link_sleep_state/attempt_01/sleep_projection.json)；原始事件由该投影中的raw SHA和journal sequence定位。

R0=`get_root_velocities`，shape `[1,6]`；排列 `[vx,vy,vz,wx,wy,wz]`，world COM，单位前三项m/s、后三项rad/s：

```text
[-2.6355968657298945e-05, -2.185042467317544e-05, -7.434829603880644e-05, 7.209001341834664e-05, -0.00014909461606293917, -0.0001455172896385193]
```

L0=`get_link_velocities`，shape `[1,7,6]`。以下列出完整7行，不省略任何link；列内排列及单位同R0：

| 当前body顺序 | 完整六维值 |
|---|---|
| agv | 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 |
| link_1 | 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 |
| link_2 | 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 |
| link_3 | 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 |
| link_4 | 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 |
| link_5 | 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 |
| link_6 | 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 |

AGV对应native body index `0`。max_abs=0.00014909461606293917；linear max_abs=7.434829603880644e-05 m/s，angular max_abs=0.00014909461606293917 rad/s。原1e-4检查保留是为隔离诊断变化，不构成其永久物理安全线认证。

原root/body检查实际失败后停止在该boundary；完整measurement rows只有918，row919是partial。`endpoint_reached=false`表示未走“原检查全通过的诊断成功终点”分支，**不表示sleep事务未执行**：诊断COMPLETE与原执行失败同时成立。未继续补取snapshot、preview、PARK或sleep，不对后续drain作停车状态解释。

## 最小实现、CPU与运行

| 直接文件组（均仓库内） | 变化 |
|---|---|
| `scripts/environments/_cr12_root_link_sleep_state.py`、`_cr12_mounted_numpy_adapter.py` | 纯注入事务、首包保存、实际bool保留、一次锁存及独立计数；无额外view/validity getter |
| `_cr12_root_link_sleep_state_profile.py`、`run_cr12_root_link_sleep_state.py`、`run_cr12_task_station_planar_motion.py`、`_cr12_task_station_planar_runtime.py` | 原App初始化注入，合法首次分歧hook，原sample原writer，原boundary收口 |
| `_cr12_root_link_sleep_state_supervision.py`、`supervise_cr12_root_link_sleep_state.py`、共享planar/owned supervision | 独立raw核对、static/observed identity按schema比较、1-App/900s额度 |
| planar contract、acceleration profile集合、handoff profile集合、role-aware closeout候选集合 | 仅显式profile注册，继承已授权观察处置，原数学、阈值及控制权限不变 |
| `source/isaaclab_tasks/test/test_cr12_root_link_sleep_state_{capture,runtime,supervision,registration}.py` | 短fixture、直接hook、薄入口和raw投影反例 |

定向CPU **29方法／84子例PASS**、AST与py_compile PASS、源码哈希检查前后一致；原 `_check_spatial`／`_check_base_motion_limits` AST未变。覆盖True／False、None／整数／np.bool／异常／无接口、错误绑定和context、持久化／sample变动、一次锁存、原PARTIAL不升级、UNKNOWN不跳过原guard、旧默认及reread互斥、权限不提升。CPU真实native导入、App、physics及CUDA均0；只使用注入替身，未证明GPU sleep行为。未重跑旧28/63、39项补读、旧921raw组或完整1023 synthetic。

无新增重要数值约束。绑定与context检查用于解释查询及保护受影响调用；普通UNKNOWN仍交原writer，失效context／严重native错误／持久化或样本完整性失败才阻止依赖路径。实现存在本身不等于运行验证；本轮的真实证据仅来自下列唯一App。

工作目录 `E:\Project\IsaacLab_HARL`，解释器 `C:\isaacenvs\isaac45_harl\python.exe`。实际执行命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs\scan_assignment\20261024_cr12_root_link_sleep_state\repro\run_cpu.py' 01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs\scan_assignment\20261024_cr12_root_link_sleep_state\repro\prepare_sleep.py' --attempt 1 --reason 'logs\scan_assignment\20261024_cr12_root_link_sleep_state\repro\attempt_01_reason.json' --cpu 'logs\scan_assignment\20261024_cr12_root_link_sleep_state\repro\cpu_sleep_01.json'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'scripts\environments\supervise_cr12_root_link_sleep_state.py' --attempt 1
```

prepare首次在创建attempt/App前遇到旧运行证据字段不允许AgentRead路径的普通路径问题。将重复的主报告引用移出`previous_evidence`／direct运行证据map，仍在`sleep_design_reference`保留精确报告SHA；`fix_reason_scope.py`后同一prepare成功。未修改CPU绑定源码、未改变物理合同、未消耗App；过程记录于`repro/preparation_notes.json`。

监督器生成的完整child argv和私有Kit参数保存在`attempt_01/command.json`：原M1N1 FIXTURE_ONLY／robot-task0、站位(0.3,0,0.053,π/12)、固定Scanner世界目标、N900／903目标、GPU dynamics／TGS、CPU NumPy单SimulationView／Fabric-off、floating CR12与excluded fixed mount。PD、mass/COM/inertia、gravity、sleep/stabilization、collision、solver及GUI/D3D12条件不改。

## 独立复核、实际额度与关闭

独立reviewer从本次raw重新认证完整source及失败前缀，再核对首差异、首包先于查询、实际Stage/path编码来源、严格返回类型、owner/PLAY/view/clock、sample未变、一次query及零补读。`transfer_validation.errors=[]`、`valid_failure_prefix=True`、sleep `independently_verified=true`。保留原业务失败，不以诊断完成改写完整停车协议。

| 项目 | 实际／上限或结果 |
|---|---|
| App／所属树 | 1/1；220.969/900 s；未启第二App |
| constructor | 20.844/180 s；app-ready从所属树起点23.328s |
| 停止态Stage | 12/120 outer；9.672/120 s |
| PLAY | 922/2400 outer；185.844/360 s；一次PLAY |
| closing | 2.203/60s；原关闭起点218.766s |
| physics started/completed/pending | 922/922/0；2初始化+919measurement+1drain；总上限1031 |
| source acquisition | 921/1027；920 COMPLETE+1 PARTIAL |
| carrier target | 903 attempted/returned/consumed；903上限 |
| query／额外读取与推进 | sleep1/1；额外velocity/update/physics/control全0 |
| owner释放 | 921 entry/exit；active_owner null，lock/busy false，rejections空 |
| seal | SEALED；raw SHA `2e6cbf83c1197c3fe1dbbbbefc7528dc486d8fc52f52eaa7eff6fc1fd849e9ad` |
| source stop／cleanup | 原stop/cleanup执行；资源退出不等于安全停车 |
| CORE／helper角色 | `{"CORE": 11, "AUXILIARY": 30, "UNKNOWN": 3}` |
| CORE／auxiliary／remainder | FAIL／AUXILIARY_NATURAL_EXIT／OWNED_REMAINDER_ZERO |
| 退出／force／残留 | 全部自然退出=False；force=False；残留[] |
| app.close返回 | 原字段`NOT_OBSERVED`，解释为UNKNOWN，未伪造尾部返回 |
| supervisor退出码 | 1；原执行/source与关闭失败、诊断成功分别保留 |

44个所属身份中43个退出码0、1个退出码1；目标Python PID17272、外层Conda均0，11个CORE和30个AUX也均为0。唯一非零为`omni.telemetry.transmitter.exe` PID29040（creation_filetime134373189817239921，父PID17272），原角色UNKNOWN，实际exit1。其实际image位于用户ov cache、命令行image位于installed路径，原角色理由为`helper_command_identity_unavailable_or_different`；不在本轮重分类成白名单helper。另2个UNKNOWN为PID30220（image/command未知，exit0）和PID26840（nvidia-smi -q，exit0）。原RoleTracker将非AUX非零身份作为blocker，未产生`core_normal_exit_observed`，因此CORE_EXIT汇总FAIL；不能误写成11个CORE里有非零。原unknown_processes_natural_exit=false、resource_closeout_pass=false及supervisor exit1全部保留；低层process_exit_pass=true和全部进程已退出只证明退出事实。未把telemetry退出归因于sleep查询。

关闭期间只沿既有owner释放、主线程stop、`IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF`和App退出；未主动wake/sleep、清速度、补B0或追加刹车。退出后复核耗时532.578s，`postprocess_started_owned_remainder=[]`；属于CPU处理，不追加物理或App额度。既有compact reviewer对本次raw封存/尾部解析及完整source重算较耗时，未重新解析前轮254MB raw。没有因telemetry非零另开关闭专项或第二App。

两项加速度偏离仍为rows695／723，峰值0.10447541006365692 m/s²，918可计算区间；row919 UNKNOWN不补算成runtime资格。0合格／16停车点、15完整停发区间的覆盖保持PREFIX_ONLY，剩余105个完整停车点没有实证。原source失败未修复，未选择canonical、平均两路或FD回填。没有接入真实arm、Camera、Host、MRTA、训练/checkpoint或实体硬件。

## 保护与辅助证据

本轮保护只覆盖直接相关范围：12份历史小型证据、30项资产、22项installed、真实配置、AGENTS、HEAD/index。开始及运行后检查PASS，最终检查见`repro/final_integrity.json`。9份既有生产文件的允许变更及9份新生产/Q文件单列于交付审计；未回退已有dirty/untracked，未作Git写操作。导航仅添加当前交接和更新CR12当前条目，下方历史交接按字节保留。旧自动reviewer假拒绝和后续离线修正不回写。

本报告中的路径缩写：`L = logs/scan_assignment/20261024_cr12_root_link_sleep_state/`。以下均为仓库根相对路径；raw没有复制为ZIP或完整源码镜像。

| 结论／检查 | 文件位置 | 关键字段 | 用途及限制 |
|---|---|---|---|
| 正式授权与保护 | `L/repro/authorization.json`、`baseline.json`、`final_integrity.json` | 1App/900s、哈希/guard AST | 不代表下一阶段授权 |
| CPU与源码绑定 | `L/repro/cpu_sleep_01.json`、`.txt` | PASS，29/84，forbidden_imports空 | 仅CPU替身 |
| 唯一运行冻结 | `L/attempt_01/preflight.json`、`command.json` | profile、127 direct inputs、actual argv | 本次运行输入 |
| 小型诊断投影 | `L/attempt_01/sleep_projection.json` | 原R0/L0、raw refs、Stage/path、实际bool/context | 引用本次原始包，未补做native调用 |
| 原始首读与查询 | `L/attempt_01/probe_trace.jsonl` | journal58943…58949及其首包引用 | 本次254453641字节原始事实 |
| 原source与封存 | `L/attempt_01/result.json`、`probe_result.json` | PARTIAL／first_failure／SEALED | 保留原门与未执行项 |
| 独立判别和关闭 | `L/attempt_01/supervisor_result.json`、`process_roles.jsonl`、`force_events.jsonl` | transfer_validation／held exits／force0 | 资源关闭与PARK分开 |
| 普通准备修复 | `L/repro/preparation_notes.json`、`fix_reason_scope.py` | pre-native路径归类修正 | App0；正式运行源码未改 |
| 后处理复现 | `L/repro/project_sleep.py`、`write_report.py`、`update_navigation.py` | 本次小投影、单报告、局部导航 | 不运行仿真或改写历史 |

原始证据目录：[attempt_01](../../../../../../../../logs/scan_assignment/20261024_cr12_root_link_sleep_state/attempt_01)；前置：[已审API有效性与C方案](../20261023/CR12_ROOT_LINK_VELOCITY_API_VALIDITY_AND_RECOVERY_PLAN.md)；[前轮一次补读真实报告](../20261023/CR12_ROOT_BODY_COM_TWIST_SAME_BOUNDARY_REREAD_RUNTIME_REPORT.md)。
