# CR12 Automatic-Sleep-Off Intervention — Implementation and Bounded Comparison

执行日期：2026-10-24（Asia/Shanghai）。**本轮实施、有界真实运行和独立 raw 复核完成；新增结果待 GPT／用户审阅。** 用户本轮明确授权将当前 CR12 articulation 自动休眠阈值改为 0，覆盖旧任务“sleep 参数不改”的边界；这是一项 fresh Stage 临时干预，不是永久默认变更。未标记用户／GPT REVIEW PASS。

## 开头九项回答

1. **改了什么？** `/World/CR12/agv` 的 `PhysxArticulationAPI` float 属性 `physxArticulation:sleepThreshold`，本次 fresh Stage 覆盖前 composed 值为 `4.999999873689376e-05`，在匿名 session 层一次写成 `0.0`。旧值是 AUTHORED 意见，不是本次读到的 schema fallback。
2. **时机与资产？** 原 mounted 场景构造完成后写入，首次 PLAY 前再次只读验证。raw seq5 应用、seq12 验证、seq13 arm PLAY、seq18 创建唯一 SimulationView。原 edit target 恢复，原 USD／installed／真实用户配置保持；没有保存 Stage 到资产。配置意见与 sampled sleep 状态不等于 native 阈值读回。
3. **对照与差异？** 对照沿用已接受的历史故障与 sleep=True 小证据；本轮只改变上述物理属性，另有预先声明的稀疏状态查询调度差异。M1N1、轨迹生成、其余配置和原检查保持；fresh actual／目标无需逐位等于历史。不是随机化成对因果试验。
4. **sleep 读数？** r919/c921 和 r1023/c1025 各一次，真实返回均为 `builtins.bool False`，attempted/returned/exception=2/2/0。无需第三次故障关联查询。两个 False 只覆盖两个采样时点。
5. **分歧是否仍出现？** 已越过历史 r919 并到达固定 r1023。独立复核全部 1025 组原首读：root 与 AGV body COM 六维速度逐分量相等，最大差 0；首次不等、首次超 `1e-4`、完整 7×6 link 速度全零均未出现。这不选择历史哪一路为真值。
6. **执行、停车与分析？** 903 次提交／返回／消费，四个固定 witness 及到站通过；停车观察 121 点／120 真停发区间完成。原 PARK `NOT_ESTABLISHED`（0/121 合格）；snapshot `READONLY_ANALYSIS_EXPORTED`，preview `CPU_PREVIEW_ACCEPTED`。
7. **其他保护、模型和权限？** 原 source、FK/J、瞬时 twist、tracking、FD、mount、geometry、contact、joint/trust、站位与漂移检查持续通过，无首错／partial。两次线加速度 DEVIATION 保留，未成为隐藏全局失败。control_authority=NONE、actual arm=BLOCKED，Camera／Host／学习未运行。
8. **工程意义？** 结果符合本轮 A+D 分层，支持自动休眠路径与此前分歧相关，可保留为当前配置下继续评估的有限绕过候选。不能证明唯一引擎根因、连续时间从未 sleep、永久部署合理性或所有规模／姿态／长期可靠性。
9. **预算和关闭？** 1/2 App，所属树 `217.125s`，physics1026=2初始化+1023measurement+1drain；原 source1025，额外速度 getter／update／physics=0。40 身份全退出、无强制／残留；主 Python／Conda 各 exit0，但 UNKNOWN telemetry exit1 使原资源合同 FAIL，supervisor exit1／MILESTONE_STOP。未用恢复槽。

## 结果分层

| 层 | 本轮结果 | 解释边界 |
|---|---|---|
| SLEEP_OVERRIDE | COMPOSED_CONFIGURATION_ESTABLISHED | 正确 articulation、一次 session 意见、PLAY 前核验；非 native 参数读回 |
| SLEEP_OBSERVATIONS | r919=False；r1023=False | 真实 bool，两个时点，非连续全域保证 |
| ROOT_LINK_CONSISTENCY | 原门 PASS；1025 组精确相等 | 六分量最大差均 0；没有 canonical 替换 |
| PARKING_OBSERVATION | COMPLETE | 固定121点／120区间，未滑窗或延长 |
| ORIGINAL_FIXED_PARK | NOT_ESTABLISHED | root 速度资格未成立，与 source 完整分开 |
| READONLY_ANALYSIS / CPU_PREVIEW | EXPORTED / ACCEPTED | 当前终态 snapshot 与纯 CPU proposal；无提交权限 |
| MODEL_CONSISTENCY | DEVIATION | 两次已审线加速度预算偏离仍保留 |
| RESOURCE_CLOSEOUT | FAIL | UNKNOWN telemetry exit1；所属树已全部退出 |
| ACTUAL_ARM_ENABLE | BLOCKED | control_authority=NONE；Camera／Host NOT_RUN |

`transfer_validation.errors=[]`、complete=true、protocol_complete=true、sleep_off_intervention.independently_verified=true，全部16项 completion_checks=true。整体 `passed=false`、`execution_completion_status=INCOMPLETE` 保留；后者继承按 `advance_allowed=false` 聚合的处置，资源 FAIL 影响总体状态，同时 `original_business_complete=true`、`protocol_complete=true`。物理协议完成不覆盖资源 FAIL。`sleep_off_bypass_candidate=SUPPORTED_IN_THIS_BOUNDED_RUN` 只是有限候选判断。

## 本机依据、临时意见与最小实现

本机 `omni.usd.schema.physx/config/extension.toml:14` 为 **106.5.7**；`generatedSchema.usda:1481` 定义该 articulation float 属性，fallback `0.00005`、单位 distance²/seconds²。安装测试 `articulationTestBase.py:61–67` 在浮动 base link 的 articulation API 上以 `CreateSleepThresholdAttr(0.0)` 禁用 sleep；`PhysxMimicJointAPI.py:255` 使用 `GetSleepThresholdAttr().Set(0.0)`。仅静态读取，没有 native 探针 App。精确本机路径、行号及 SHA 见 [local source audit](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/repro/source_audit_local.json)。

[社区案例](https://forums.developer.nvidia.com/t/physx-surface-velocity-bug-parcel-freezes-after-belt-stops-and-restarts/357351) 是 Isaac Sim 5.1 的传送带刚体 sleep 问题，NVIDIA 回复支持该案例禁用 sleep；它不直接证明 CR12 root/link 故障同因。[107.0 Sleeping 文档](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/dev_guide/simulation_control/simulation_control.html#sleeping)说明将阈值置零可关闭对象自动 sleep，并提示 sleep 可能影响有效 GPU 求解迭代。它是邻近版本参考，本机定义优先。用户给的107 articulation schema页面本次抓取失败，未据其作额外版本推断。

原场景将 articulation 参数从 fixed-root 迁到 fresh `/World/CR12/agv`；API 与 ArticulationRoot 均绑定该 AGV。原 robot Xform 的 `physxRigidBody:sleepThreshold=0` 是不同对象／API 的既存属性，本轮未改，也没有逐 link 设置。

| 项目 | 本次实际记录 |
|---|---|
| 原 composed 值／分类 | `4.999999873689376e-05`；AUTHORED，`Usd.ResolveInfoSourceDefault` |
| 原最强层 | `anon:000001E73B6C9B40:cr12_kinematic_carrier.usda` |
| 覆盖层／值 | `anon:000001DA282FA9B0:World1-session.usda`；float `0.0` |
| 原 edit target／恢复 | `anon:000001DA282FA380:World1.usd`；前后相同、restored=true |
| 调用账目 | setter_count=1、physical_property_write_count=1、setter_succeeded=true、asset_save_calls=0 |
| 预PLAY复核 | 同一真实 stopped Stage、session 为最强意见，composed 仍0 |
| 非目标 articulation | enabled/self-collision、solver8/2、stabilization `9.999999747378752e-06` 均保持 |

实际序列：seq5 `sleep_off_override_applied` → seq6 `source_create_return` → seq9 场景配置 readback → seq12 `sleep_off_override_verified` → seq13 `play_armed` → seq14 首 physics_pre → seq18 `simulation_view_create_attempt` → seq19 tensor-start 返回。应用及验证时 playing/armed=false、pre/post/pending=0、SimulationView/tensor-start计数0，原有 native view 均尚未创建。这是原构造链及 caller 时序证据，不虚构 backend generation 或 native 阈值 getter。

两份新旧小 result 的完整 recorded composed geometry 递归比较，仅 `objects['/World/CR12/agv'].attributes['physxArticulation:sleepThreshold']` 有差异。原 body 参数保护本就不把 articulation 属性纳入 body hash；没有关闭保护或增加宽泛白名单。新 helper 另外核对该 articulation 其余属性不变。以上只覆盖实际记录范围，不冒称全部引擎内部参数审计。详见 [覆盖与历史配置对照](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/attempt_01/override_comparison.json)。

正式新增6个生产文件：`_cr12_sleep_off_override.py`、`_cr12_sleep_off_observation.py`、独立 profile／supervision、薄 run／supervise 入口。现有12个文件仅接入 scene hook、查询端口、profile 注册／无权限 handoff、原 owned supervisor 候选和 reviewer 复用。未复制物理循环或轨迹生成器。旧单查询事务与 reviewer 提取了带旧默认值的参数化复用，旧 profile 不写 sleep 属性，仍沿原 preplay hook 和原停止语义。新增5个直接 Q 文件；日期 repro 不作为生产 runtime 依赖。

## 查询、原始来源和历史比较

固定 row919／1023；另允许停车域其他位置的首次原 root/body >1e-4 硬错关联查询，边界去重、总≤3。“row919前不额外插入”按不加常规查询实施；仅用户明确允许的原硬错关联例外可更早执行，并随原失败停止。本次该例外未发生。

查询前已取得原 update一次、原8 getter独立 copy及现有前置检查，先 durable 保存原包，再 query，最后原 sample 进入原 writer。True／False／UNKNOWN和容差内差异均非新业务门；context失效／严重native错误仍按原保护停止。旧L→R补读关闭，没有 refresh／flush／额外 fetch／第二 view。

| 实际点 | 真实clock | 绑定 | 返回与原source |
|---|---|---|---|
| r919 | c921，7.675000400282443s | Stage9223006，`/World/CR12/agv`，实际编码54526209 | builtins.bool False；原guard PASSED，source COMPLETE |
| r1023 | c1025，8.541667112149298s | 同一本轮Stage及对象，实际编码54526209 | builtins.bool False；原guard PASSED，source COMPLETE |

Stage整数ID是各进程内实际取得的值；与历史数字相同不代表复用旧 Stage。新匿名 Stage标识、attempt、原owner/view与 fresh path编码共同绑定。查询前后 context 和 sample 保持，2次attempt/return、0异常；第3次未调用。几个离散查询不是完全无内部副作用的保证，也不是 velocity 与 sleep 的原子同时快照。

| 对照项 | 历史原配置 App | 本次 sleep-off App |
|---|---|---|
| 保存的 prePLAY composed 阈值 | 4.999999873689376e-05；旧来源stack未保存 | fresh覆盖前同值，session覆盖后0 |
| native 阈值读回 | UNKNOWN／未取得 | 未取得；配置与状态旁证分列 |
| sleep覆盖 | r919 bool True，一次 | r919及r1023 bool False，两次 |
| 首不等／首超原门 | r919/c921；max=1.4909461606293917e-4 | 1025组内均未出现；max=0 |
| 完整7×6 link首次全零 | r919/c921，root非零 | 全部1025组内未出现 |
| source | 920完整+1partial，无失败行receipt | 1025完整、0partial，原pair1024 |
| 903消费／到站 | PASS | PASS；4个固定witness通过 |
| 停车观察 | 16点／15区间，PREFIX_ONLY | 121点／120区间，COMPLETE |
| 四速度通过数（carrier线/角，root线/角） | 16/16、16/16、1/16、0/16 | 121/121、121/121、3/121、0/121 |
| 原PARK | 未建立，0合格 | 未建立，0合格，最长连续0 |
| 加速度 | r695/723两次DEVIATION；918可评价，r919 UNKNOWN | 相同两次DEVIATION；1023完整，UNKNOWN/gap0 |
| snapshot／preview | NOT_RUN | EXPORTED／ACCEPTED，无权限 |
| 资源 | 44全退出；UNKNOWN telemetry exit1；FAIL | 40全退出；UNKNOWN telemetry exit1；FAIL |

历史r919原R0为 `[-2.63559686573e-5,-2.18504246732e-5,-7.43482960388e-5,7.20900134183e-5,-1.49094616063e-4,-1.45517289639e-4]`，L0完整7×6为零；当时原门失败保持。本次六个分量的全程最大绝对差 `[0,0,0,0,0,0]`；原门通过与精确相等分别核验，未增加epsilon。全link零本身不是独立业务错误门。

本次末态 c1025 root COM与AGV COM共同为 `[-2.400539233e-05, -2.16155986e-05, -7.395934517e-05, 7.208806346e-05, -0.0001476197212, -0.0001455140737]`（前三m/s、后三rad/s），仍有非零速度，不能将来源一致性恢复等同安全停车。终点相对r903：carrier漂移/转角0；AGV漂移2.8298110378264017e-7m、转角1.0652916446295428e-6rad。历史最后完整r918对应2.760377896602986e-7m／1.0652916446295428e-6rad；这是不同终点的值，不是全窗漂移峰值。

本轮原样本终态 q(rad)=`[4.825891301e-05, 0.0008568658959, 0.002149897395, -0.000266848685, 0.002216849243, -7.583536353e-05]`，dq(rad/s)=`[-0.0001993880433, 0.0003527326044, -0.0001404724317, 0.0004100371734, -4.71479907e-05, 0.0002927927708]`。本轮121个停车点逐关节绝对峰值 q=`[5.127495388e-05, 0.0008851528401, 0.002163154772, 0.0002705949009, 0.002218520967, 7.8646779e-05]`，dq=`[0.0004899537889, 0.0003793986398, 0.0002505663724, 0.000459752453, 8.809394785e-05, 0.0004289947392]`。历史小result只保留失败c921的partial q/dq：最大绝对q≈0.00221539033rad、dq≈0.000363159459rad/s；未重新解析旧raw补出历史全窗峰值，不能作同boundary成对轨迹比较。

两次线加速度偏离：r695/c697=0.1030393947562796、r723/c725=0.10447541006365692m/s²，原含allowance限值0.10120000000000001；角加速度偏离0。继续有限观察是已审处置，不是放宽数学门或改写actual。原arm authored/native targets、controller generation0和q_ref未冻结的条件保持；终态分析引用原source receipt及完整观察，snapshot raw seq65307，CPU preview仅产生不可提交proposal。

## 约束用途、检查与实际执行

本轮保留其他已审条件用于隔离干预，并非认证每个历史门限为永久物理安全线。唯一新配置核对用于确认本次有限实验确实改变正确对象：原值已0、错误prim、覆盖无效或PLAY后才生效，都不能称成功sleep-off对照。该核对只影响干预真实性；可选来源元数据UNKNOWN不阻断无关业务。稀疏查询上限用于限制观测扰动与预算，不把状态返回升级为安全门。其余硬检查、固定窗口和加速度／PARK处置来自当前用户明确保留范围，本次未顺手修订。

固定条件：M1N1 FIXTURE_ONLY，task0，AGV站位(0.3,0,0.053,π/12)，不可变Scanner世界目标；N900与903个fresh编译carrier目标，fresh C0/A0/M0；GPU dynamics/TGS、CPU NumPy单SimulationView、Fabric-off、floating CR12及excluded fixed mount，原carrier/单owner/120Hz、GUI/D3D12。无arm、Camera、Host、MRTA、训练或硬件接入。

定向source-bound CPU：**32 methods／63 subtests PASS**，errors/failures=[]，检查前后源码hash一致；AST/py_compile通过，禁止native模块导入的CPU guard通过，App／physics／CUDA操作0。覆盖旧profile无写、session单项/时机/edit target恢复、原0/错prim/覆盖无效、query去重/UNKNOWN/context失效、容差内差异与原硬错区分、row1023实际无权限export/preview与PARK false／DEVIATION并存、独立review及注册。

开发期修正了新preplay wrapper未返回旧snapshot及verified事件未入raw两处接线；恢复原返回，并仅新profile使用wrapper、将验证写入原journal，补了mock集成检查。短fixture另修正未消费初始化缓存的问题，没有因此改物理逻辑。最终统一CPU后才准备／运行；未发生App恢复或离线reviewer修补。本次没有重跑Phase B、Poisson、旧2mm、历史921组source或关闭smoke。

工作目录／解释器：`E:\Project\IsaacLab_HARL`；`C:\isaacenvs\isaac45_harl\python.exe`。实际主命令：

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261024_cr12_sleep_off_intervention/repro/run_cpu.py 01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261024_cr12_sleep_off_intervention/repro/prepare_sleep_off.py --attempt 1 --reason logs/scan_assignment/20261024_cr12_sleep_off_intervention/repro/attempt_01_reason.json --cpu logs/scan_assignment/20261024_cr12_sleep_off_intervention/repro/cpu_sleep_off_01.json
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_sleep_off_intervention.py --attempt 1
```

profile=`cr12_task_station_sleep_off_intervention_v1`；监督器按冻结输入生成私有用户配置并串行启动。精确child argv、D3D12／窗口／私有配置参数见 [command.json](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/attempt_01/command.json)，138项direct输入及26项有限installed来源绑定见 [preflight.json](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/attempt_01/preflight.json)。不以138项绑定冒称全仓清单。

| 预算项 | 实际／上限 |
|---|---|
| App／累计所属树 | 1/2；217.125/1800s；本App上限900s |
| constructor | 9.344/180s |
| stopped Stage | 11/120 outer updates；8.235/120s |
| PLAY | 1026/2400 outer updates；195.156/360s |
| closing | 2.203/60s，计入所属树；未触发应急回收 |
| physics | started=completed=1026/1031；init2/4、measurement1023/1023、drain1/4、pending0 |
| source | 1025/1027；每个原8 getter各1025，原同步1025 |
| 业务写／干预写 | PLAY carrier903；其他控制写0；prePLAY授权配置写1单列 |
| 额外调用 | sleep2/3；额外velocity getter／update／physics均0 |

停止提交本身不证明安全停车。未追加等待、微冲量、wake/sleep、清速度、root/joint写入、q_ref冻结或补目标；关闭后不调用native补状态。

## 独立复核、资源与保护

原reviewer重算本轮全部source、原数学与控制边界，新reviewer复用原首包/对象/返回类型/context验证，核对两次查询、原guard计数、配置时序和全source差值。旧raw未重新hydration；历史比较用已认证小result/supervisor/sleep_projection及报告。新raw为282818533bytes、65317行，完整journal SHA256 `ed04835212811374cc426f52eec8c6b9ed7d57e5a46f353137bbfbf1c36f2bc0`；compact seal verified，原值及退出码未改写。独立复核耗时 `449.500s`，在所属树退出后执行，postprocess_started_owned_remainder为空，不是另一次App/物理。

实际40个所属身份：CORE8、AUXILIARY30、UNKNOWN2；39个exit0、1个exit1。主Python PID14592及Conda均exit0；8个CORE成员和30个AUX成员各自全0。UNKNOWN telemetry PID23328、parent14592、实际镜像来自用户ov缓存而command指向安装路径，按既有identity规则仍UNKNOWN，退出1；内部退出原因UNKNOWN。另1个UNKNOWN退出0。既有RoleTracker将非AUX非零视为关闭阻断，所以 **CORE汇总FAIL不表示8个CORE成员中有非零退出**；RESOURCE_CLOSEOUT=false、all_processes_natural_exit=false保持。

all_owned_processes_exited=true、remaining_owned_pids=[]、force/termination=false、process_exit_pass=true；app.close已开始但返回未观察到，仍为UNKNOWN。supervisor exit1／MILESTONE_STOP（conda报命令失败）是真实汇总结果。未重分类telemetry、未加白名单／禁用它，未为关闭问题追加App；历史同类FAIL保持。剩余恢复额度未使用，也不因结果有效自动推广参数。

最终保护以 [final_integrity.json](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/repro/final_integrity.json) 为准：原资产30项、原有限installed22项及本次另核对5项本机依据（1项重合、实际新增4项绑定）、12份直接历史证据、真实用户配置字节/mtime、AGENTS、HEAD/index和两段原guard AST保持；生产/Q的本轮改动明确列出。没有Git写操作、installed/DLL/系统设置修改、旧日志清理、源码镜像或对外发送。导航仅局部追加当前结果，旧TASK_PROGRESS正文按字节保留，旧报告和旧预算不回写。

## 有限解释与停止点

在本次固定配置、姿态和有限路线中，自动休眠阈值置零后越过历史失败区间并完成固定终点，两个采样时点未报告sleep，原一致性与其余source检查持续成立。这支持自动休眠路径相关的工程绕过候选；来源问题与停车资格是分开的，本轮仍不满足原PARK。建议保留独立实验profile供后续审阅，**不永久应用到项目默认或其他机器人**。

禁用sleep可能通过持续求解等路径改变actual响应、计算开销和有效GPU求解行为；保持其他配置并不保证这些行为不变。历史对照、查询调度差异、单次运行及缺少native阈值读回共同限制因果与泛化结论。不证明唯一内部根因，不裁定旧root/link真值，不推断长期可靠性；本轮在报告、导航与保护封存后停止。

## 辅助证据对应

| 结论／检查 | 文件 | 定位、用途与限制 |
|---|---|---|
| 本轮授权、基线、定向CPU | [authorization](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/repro/authorization.json)；[baseline](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/repro/baseline.json)；[CPU](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/repro/cpu_sleep_off_01.json) | 新2App预算与单参数授权、修改前hash、32/63；CPU不代替native效果 |
| 本机106.5.7依据 | [local audit](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/repro/source_audit_local.json)；[web audit](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/repro/source_audit_web.json) | 本机schema/API用法优先，107/社区仅参考 |
| 配置、输入与真实主运行 | [preflight](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/attempt_01/preflight.json)；[command](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/attempt_01/command.json)；[result](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/attempt_01/result.json) | frozen profile、私有配置、1025source/121观察/两sleep点 |
| 独立物理与sleep复核 | [supervisor result](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/attempt_01/supervisor_result.json) | transfer_validation.sleep_off_intervention、complete/errors/parking/readonly_handoff；资源另层 |
| session覆盖与唯一记录差异 | [override comparison](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/attempt_01/override_comparison.json) | 仅最前40行raw及小result比对；不替代全raw复核 |
| 原始来源、分析snapshot | [durable raw](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/attempt_01/probe_trace.jsonl)；[probe seal](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/attempt_01/probe_result.json) | seq5/12配置、两query事务、seq65307终态无权限分析；不复制全轨迹 |
| 角色关闭 | [process roles](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/attempt_01/process_roles.jsonl)；[entry trace](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/attempt_01/entry_trace.jsonl) | 配合supervisor actual退出记录；app.close返回UNKNOWN |
| 历史直接对照 | [前轮一次sleep查询报告](CR12_ROOT_LINK_SLEEP_STATE_IMPLEMENTATION_AND_RUNTIME_REPORT.md)；[前轮API审查](../20261023/CR12_ROOT_LINK_VELOCITY_API_VALIDITY_AND_RECOVERY_PLAN.md) | 旧source PARTIAL／sleep True／资源FAIL保持 |
| 最终保护和导航 | [integrity](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/repro/final_integrity.json)；[navigation](../../../../../../../../logs/scan_assignment/20261024_cr12_sleep_off_intervention/repro/navigation_check.json) | 字节与链接检查；不代表用户审阅通过 |

`logs/`材料受既有忽略规则影响，当前为本机工作区证据；未声称新checkout自动包含，也未发布或发送维护方材料。
