# Lifecycle-aware Dynamic MRTA — RA-L Paper 1
# S3-C0：固定规模配置、身份一致性与原生任务输入契约设计

日期：2026-11-16，Asia/Shanghai。本轮为文档设计与定向源码读取。

**S3_C0_FIXED_SCALE_AND_NATIVE_TASK_CONTRACT_DESIGN_COMPLETE**  
**AWAITING_GPT_REVIEW**

建议采用一个由既有场景/任务输入解析得到的只读配置视图，复用 v2 scale/schema 工厂、CSV loader、CR12 scenario 查询接口和 canonical binding。不要新建六套配置类。模型维度、动作编号、资源顺序、任务计数均从同一已解析实例派生；任务几何、Pair 站位及静态可行性各有明确来源，运行中的 owner/failed-pair/Complete 继续由 Authority 维护。

设计目标为 E1/M3/N50，并适用于后续分别构建、训练和评估的更大固定 M/N。**DESIGN_COMPLETE 不表示 C0_IMPLEMENTED、M3_N50_NATIVE_READY 或 FORMAL_TRAINING_READY。** 本文所有接口草图均未写入生产代码。

## 1. 研究依据、工作树与证据用语

依据：[v0.2 九项训练/评估协议](LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md)、[v0.2.1 规模补充](LIFECYCLE_MRTA_S3_RESEARCH_SCALE_SCOPE_AMENDMENT_V021.md)、[原实现差异审计](LIFECYCLE_MRTA_S3_PROTOCOL_V02_IMPLEMENTATION_GAP_AUDIT.md)、[M3/N50 专项审计](LIFECYCLE_MRTA_S3_M3N50_NATIVE_SCALE_READINESS_AUDIT.md)。用户已告知这些材料获独立审阅；原文、历史状态和结论均保留。遵守 [AGENTS.md](../../AGENTS.md) 的约束必要性与文档边界。

正式训练仍要求完整 CR12 native Isaac physics、Articulation/PhysX、底座/机械臂控制及反馈、Authority/Resolver、必要 Camera/RGBA、真实 Complete/Reward。M2/N4仅为工程集成规模。不给定视点生成、NBV、信息增益或重建质量增加研究贡献；不更换 MLP/HAPPO 架构，不要求单 checkpoint 跨规模泛化。机器人始终可用，busy 不是机器人故障。

| 起点对象 | 本轮只读记录 |
|---|---|
| 仓库、branch、HEAD | `E:\Project\IsaacLab_HARL`；`main`；`5673f6cbcf5239cf16212b97885dec3b6b763bf8` |
| index | 空 |
| tracked dirty | `A/TASK_PROGRESS.md`、`A/REPORT_INDEX.md`，已有 S2/S3 导航 |
| untracked | `S/analyze_cr12_frozen_no_claim.py`；20261115 S2 诊断报告；本日期上述四份 S3 文档，共6文件 |
| 本轮新增/允许修改 | 仅本文；两份导航最小前插，保留旧字节内容 |
| 原协议 SHA256 | v0.2：`50fb15acb569e81a68bd17b5ed8e6f62b4cc198ca7ec723bbc6883d1235b81ac`；v0.2.1：`437bd4d1ddba78c2142ec19b648024eff99fb83e4777f3b7e89ea92165e2cac8` |

路径缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`A=T/AgentRead/`，`S=scripts/environments/`。源码行号为当前工作树定位；只补查 C0 所需接口、CSV、挂载/坐标、资源及任务编译入口，没有重新全仓审计。

| 标签 | 本文含义 |
|---|---|
| EXISTING_IMPLEMENTATION | 当前源码已有行为，未据此声称新规模运行通过 |
| STATICALLY_DERIVED | 由源码 shape、公式或只读数据推导 |
| PROPOSED_CONTRACT | 本轮建议，尚未实现 |
| DATA_DEPENDENCY | 需外部/后续场景数据填充，不伪造默认事实 |
| NEEDS_RESEARCH_DECISION | 数据或研究选择需研究者决定 |
| NOT_VERIFIED | 尚无对应原生验证证据 |

本文普通类型、顺序和模型兼容检查用于避免错配输入，不是新增机器人执行准入、物理停止或研究成功条件。数据未填不阻止无关接口设计；不能将开放问题汇总成新的全局门槛。

## 2. 可复用实现及设计落点

| 入口/定位 | EXISTING_IMPLEMENTATION | C0 设计落点及限制 |
|---|---|---|
| [v2 schema](../../../assignment_event_profile_schema_contract_v2.py) `build_event_policy_scale_contract_v2` L397–464、dimension L647–653、descriptor L693起 | 固定 M/N、有序 agent names、规范 task IDs、dt/decimation/H；按 block 推维度 | 复用原工厂。scale 本身不含 E、taskset、native 场景映射；由薄的组合视图关联，不扩充 observation |
| [CSV loader](../../../viewpoint_csv.py) L15–112 | 唯一 scanner world WXYZ 格式，按文件顺序连续 ID，返回 poses/ids/conventions | CSV 为 pose 权威；增加外围任务实例/场景引用，不改 CSV 列定义 |
| [SharedTaskScenario](../../../../../../../../scripts/environments/_cr12_shared_task_scenario.py) L70–214 | `identity/world_goal/station/legal_pair/initial_station/task_input/make_request`；immutable goal bytes | 查询接口适合复用；原实现绑定 E1/M2/N4、固定 hash/profile/5 pair，不能直接作通用 loader |
| [I1 projector](../../../assignment_event_policy_evidence.py) L550–621、951–978；[I2 decision](../../../assignment_event_policy_decision.py) L569–580、630–655 | M/N 动态投影和 mask，数值输入来自 canonical snapshot | 原字段/顺序保持；新 identity 留 metadata，不加入 Actor 特征 |
| [ProposalAdapter](../../../assignment_event_proposal_adapter.py) L517–565、612–634 | raw=N 解码为内部 NO_CLAIM；按 task 仲裁全部候选 | 继续传规范整数索引与同 Pair 成本；不另造 Resolver |
| [ExecutionBinding](../../../assignment_cr12_execution_adapter.py) L48–67、257–275 | run/domain/env/episode/robot/task/claim token/birth artifact/goal/capture/attempt | 原 canonical identity 足够承接任务，不另造运行身份数据库；profile/双机分支需后续适配 |
| [model factory](../../../../../../../../scripts/environments/_cr12_event_learning_backend.py) L47–81 | 原 HAPPO/VCritic；目前 Box145/143、Discrete5、2 Actors | 接收 schema/space 和 M，保留模型结构与 reviewed 更新核 |
| [optimization checkpoint](../../../assignment_optimization_checkpoint.py) L510–632、727–891 | 多 Actor 组件、semantic config、原子发布、strict load/rollback | 补统一身份投影，复用已有系统；C4 负责 RNG/进度/空 Adam/边界，不在 C0 实施 |

Phase B 最终真实跨进程恢复成功范围按专项审计 §9：E2/M3/N12 的 generic event 环境，非 CR12 M3/N50。不能再以早期 R6 STOP 概括最终能力；也不能把最终成功当作 S3 全状态恢复已完成。

## 3. A：最小固定规模配置

**PROPOSED_CONTRACT**：`FixedScaleConfig` 只是逻辑名称。建议在现有 scenario 加载边界形成一个只读 mapping（必要时一个薄 dataclass），组合现有 scale、任务实例和 native scenario。尽量沿用 `SharedTaskScenario` 查询方法；其旧版本保留，正式固定规模输入使用独立版本选择及通用解析路径，不能放宽旧 hash 检查来冒充兼容。

来源只有三类持久输入：运行配置的 E/时钟/profile 引用；任务源的 ordered tasks/poses；场景源的 ordered robots/初态/几何/挂载/Pair 数据。组合结果供所有消费者引用，不要求另建一个保存派生值的配置文件。M/N 是固定解析结果，构造后不动态改变；入口可给 `expected_M=3/expected_N=50` 作为选择核对，不能成为第二份权威数量。

```text
# PROPOSED_CONTRACT；逻辑结构，不是生产配置或已实现类
resolved = {
  E: run_config.num_envs,                     # 当前选择1
  robots: scenario.ordered_robot_records,    # 明确顺序；含外部robot key
  taskset: loaded_task_instance,             # 有序tasks及唯一pose来源
  scenario: native_scenario_view,            # geometry/mount/pairs/initial state
  scale: existing_v2_scale_contract,         # 从上面与time config构造
  schema: existing_v2_descriptor,            # 已有block定义
  identity: derived_identity_projection      # metadata，非观测字段
}
M = len(resolved.robots)
N = len(resolved.taskset.tasks)
ordered_robot_ids = tuple(range(M))
ordered_task_ids = tuple(range(N))
required_task_ids = ordered_task_ids          # 本研究当前全部给定任务均required
```

不引入 optional-task 子集或额外 required mask；若未来改变研究任务定义，应单独修订。Required Task Count 从该集合取长度，不从 Demo 常量4或成功次数反推。以下消费者路径按 §2 与后文证据表展开。

| Field | Meaning | Source of Truth | Derived or Supplied | Existing Consumer | Required Change |
|---|---|---|---|---|---|
| E | 环境数 | 运行配置 `num_envs` | Supplied | domain、critic storage | 与实例映射核对；当前 native 目标E1 |
| ordered robot records / external keys | 机器人实体及明确模型位置 | scenario 的有序机器人记录 | Supplied | scene、native、actor names | 禁止目录/字符串排序推身份 |
| M / ordered_robot_ids | 固定机器人数量及规范索引 | 上一行 | Derived | domain/model/slots | 消除重复的2 |
| task source + conventions | 原始有序扫描目标 | 选定CSV或旧scenario任务表，二者择一权威 | Supplied | viewpoint loader、world_goal | 建立显式source kind和来源版本 |
| N / ordered_task_ids | 固定任务数量、动作列次序 | loader结果 | Derived | schema、I2、Authority | 消除重复的4 |
| required_task_ids/count | 全部required任务及分母 | 正式taskset | Derived | bridge成功、evaluation | count=len(required集合) |
| taskset identity | 有序任务内容及坐标定义身份 | source bytes/规范解析内容及转换版本 | Derived | 旧goal hashes、snapshot manifest | 关联源文件与解析结果；不依赖文件名 |
| scenario identity | 物理场景/机器人初态/Pair/挂载/执行profile身份 | 所选native scenario及引用资产 | Derived | scenario.identity、TeamNative | 泛化旧完整场景身份，不复制goal事实 |
| schema identity | v2字段顺序、dtype、展开与维度定义 | 原schema descriptor/version | Derived | I1、model、manifest | 使用当前v2，不采用旧1692/1751 |
| action identity | raw task列及NO_CLAIM规则 | N、有序taskIDs、原decode语义 | Derived | I2、ProposalAdapter、Actor | 记录N+1/raw N，无新增Continue动作 |
| actor/critic dimensions | 固定输入宽度 | schema dimension函数 | Derived | Box、profile、snapshot、collector | 单一计算源，移除145/143复制 |
| actor count/order | M个独立Actor及其robot语义 | ordered robot mapping | Derived | HAPPO、route、checkpoint | actors[i]对应robot_id=i；更新排列另记 |
| time config | sim_dt、decimation、H及spacing | 已选择运行/场景时间配置 | Supplied | scale、C1、evaluation | H未定不偷用1715；不与K混合 |
| StaticFeasible / allowed pairs | 实例的静态执行关系 | scenario pair来源及明确依据 | Supplied或已确认生成机制输出 | I2/Resolver/scenario | 一处权威生成mask，未知不冒充false |
| station(r,t) | Pair的目标AGV站位 | Pair数据或明确定位provider | Supplied/后续provider输出 | planar compiler | 不由CSV pose直接猜测 |
| cost provider identity | 成本类型、单位、版本 | scenario选定的成本机制 | Supplied | assignment_problem/Resolver | 当前欧氏成本如实命名 |
| cost(r,t,boundary) | 当前Pair排序数值 | 同boundary实际scanner/目标与cost provider | Derived at runtime | I1/Resolver | 不把动态值复制成静态常量 |
| native resource mapping | 逻辑robot到实际对象句柄 | scenario路径意图 + scene实际构造/readback | Derived at runtime | TeamNative/Controller/Camera | 记录实际对象身份，非仅路径字符串 |
| env/episode/transition | 当前运行周期 | 原domain/Authority发布 | Runtime | evidence/collector/ledger | 复用generation，不由loader创建 |
| owner/lifecycle/failed-pair | 当前动态执行状态 | Authority | Runtime | I1/I2、binding | 不写入静态scenario冒充实时状态 |
| claim/session/capture/evidence | 当前执行及数据归属 | canonical binding、原Controller/Camera | Runtime | execution adapter/Complete | task引用+当前binding关联 |
| model/checkpoint/eval identity | 模型构造、训练来源及本次评估实例 | 上述身份的只读投影 + 实际进度 | Derived/Runtime | checkpoint、冻结provider、metrics | 兼容性与实例来源分开，见§9 |

taskset hash 与 scenario hash 分工：taskset描述有序目标及其坐标语义；scenario引用taskset并描述机器人/几何/Pair等执行条件。含 E、M/N、schema/action、执行profile和时间配置的组合身份由它们生成，不手写多份。可复用原 JSON digest/goal bytes 机制；新版本应明确 UTF-8、稳定键顺序、保留数组顺序和禁止非有限值的序列化规则。旧goal float64 row-major bytes算法保持版本身份，不把新hash反写旧数据；绝对路径仅作定位，不作为跨机器唯一身份。

## 4. B：Robot/Task 的有序身份与生命周期

**PROPOSED_CONTRACT**：外部实体key可以是任意明确字符串；内部整数索引仍连续。最小方案不改现有 tensor/Authority/Resolver 的索引语义。顺序来自显式序列表；只有在已有文件合同明确要求顺序时才沿用其顺序。

| 对象 | 规范映射及现有依据 |
|---|---|
| Robot ID | 内部`robot_id=0..M-1`；外部key不要求数字连续。`ordered_agent_names`在v2工厂L413–424要求唯一且长度M；将显式robot records顺序投影到这些名字 |
| Task ID | 内部`task_id=0..N-1`；v2工厂L426–435严格要求该顺序。当前CSV loader L86–95要求CSV id与文件顺序一致，task t对应数据行t（含表头的物理行t+2），不是按字符串排序 |
| 外部任务key | 当前CSV的id已足够，不新增列。其他来源若用非连续外部key，在外围显式对应内部t并保存映射，不静默重排CSV |
| Actor index | `actors[i] ↔ robot_id=i ↔ ordered_agent_names[i]`；HAPPO训练时的随机/指定更新排列只是遍历顺序，不改变Actor模型归属 |
| Native instance / camera owner | `(env_id,r)`查资源表，返回同robot的root/articulation/carrier/controller/slot/camera；不得按Stage遍历顺序zip |
| Resolver / mask | 使用内部r,t；mask task列t绑定同taskset的t。外部字符串/CSV行号不直接作动作值 |
| Task goal / Pair | task t唯一scanner目标；Pair `(r,t)`引用它并提供对应站位/静态依据，不再独立复制一份可编辑goal |
| Episode | 同taskset的task t在新Episode可复用ID，以`(run_instance_id, env_id, episode_generation, t)`区分完成/Reward；换taskset时附实例身份 |
| 执行尝试 | `(env,episode,r,t)`仍不足以区分同Episode的合法重新开放尝试；沿用claim_token、birth artifact、attempt_id/capture_id，不以四元组替代binding |
| Checkpoint | ordered external robot keys及内部ID映射、task slot顺序、schema/action版本和构造shape；训练taskset/scenario来源另记。详见§9 |

EXISTING_IMPLEMENTATION：`ExecutionBinding` L48–67已具备run/domain/env/episode/robot/task/claim/birth/goal/capture/attempt；`_active_matches` L257–275核对真实Authority ownership及birth artifact。`EventPolicyEvidenceIdentityV2` L170–201保存M/N及episode/transition/publication/window身份，并明确不是数值模型特征。继续使用canonical capture factory，不能自行拼四元组当作Authority授权。

新实例初始化时解析映射，Episode内固定任务顺序；collector把实际publication identity与本次taskset引用关联。跨rollout不换mapping；Episode结束后若换同固定N的新实例，在下一Episode采样前切换实例引用。不同进程generation可能重用，因此日志还须有run identity；不要求每个既有tensor重复存完整元组。

M2/N4适配从原有整数ID、robot顺序、goal bytes生成视图，保持旧路径/模型身份。M3/N50使用明确的3项机器人记录和50项任务记录；更大M/N同规则。未来E>1还需环境资源namespace，当前不宣称全局`/World`路径已支持并行环境。

## 5. C：v2 Schema、Action与Model构造

**STATICALLY_DERIVED**：沿用当前 `_ACTOR_BLOCK_ROWS`/Critic去identity及dimension函数：

| 固定规模 | Actor维度 `5MN+24M+14N+1` | Critic维度 `5MN+23M+14N+1` | Discrete `N+1` | raw NO_CLAIM |
|---|---:|---:|---:|---:|
| M2/N4 | 145 | 143 | 5 | 4 |
| M3/N50 | 1523 | 1520 | 51 | 50 |

来源为v2源码L508–653、742/754与专项审计§6；不是本轮构造模型/运行投影结果。保持现有所有字段、dtype、block顺序、one-hot含义。Actor为`[E,M,Oa]`；集中Critic语义状态为`[E,Oc]`，runner可投影`[E,M,Oc]`，EP buffer为`[K+1,E,Oc]`，不能将M个Actor观测拼成Critic维度。

```text
# PROPOSED_CONTRACT；工厂名称标注已有，下面调用链尚未接入Shared
M, N = len(robots), len(taskset.tasks)
scale = build_event_policy_scale_contract_v2(       # existing
    M=M, N=N, ordered_agent_names=explicit_names,
    ordered_task_ids=tuple(range(N)),
    scene_env_spacing=time_config.spacing,
    sim_dt_seconds=time_config.dt,
    control_decimation=time_config.decimation,
    episode_time_limit_seconds=time_config.H_seconds)
schema = build_assignment_event_profile_schema_v2_descriptor(scale_contract=scale)
Oa = event_policy_actor_observation_dimension_v2(M=M, N=N)
Oc = event_policy_critic_observation_dimension_v2(M=M, N=N)
actor_space = existing_Box_constructor(shape=(Oa,), existing_dtype_and_bounds)
critic_space = existing_Box_constructor(shape=(Oc,), existing_dtype_and_bounds)
action_space = Discrete(N + 1)
actors = [existing_HAPPO(approved_model_args, actor_space, action_space)
          for r in ordered_robot_ids]              # 独立网络/optimizer对象
critic = existing_VCritic(approved_model_args, critic_space)
```

H尚未决定时可先利用已有dimension函数设计/未来CPU核对空间，不给完整scale工厂塞假H。现有完整工厂要求正数H且对应整数control steps（L436–451）；这些是已有时间合同，不借C0新增阈值。学习率/K/H等研究取值继续引用原OPEN_DECISIONS。

NO_CLAIM raw=N经原ProposalAdapter解码为内部sentinel；effective assignment由Resolver/Authority产生。保持三个独立概念及字段：`raw_proposal`、`decoded_proposal`、`effective_assignment`。冲突输家不能将effective NO_CLAIM写回Actor raw action/logprob。EXECUTING行的owned-task Continue由原I2强制、DVM=false；没有额外第N+2个Continue类别。NEEDS_ASSIGNMENT中的合法NO_CLAIM仍是真实Actor样本。mask形状`[E,M,N+1]`，任务列继续按AVAILABLE/unowned/静态feasible/非failed/原窗口语义构造；不更改空候选或forced语义。

`build_fresh_learning_models`、Shared profile/critic Box、snapshot loader、prefix shape校验的硬编码必须最终共用这些派生空间；仅改一处Box不够。按每个固定M/N构造和训练新模型，旧M2/N4 W1不能通过非strict加载或扩头冒充M3/N50。所有Actors独立实例化，维度相同不代表共享权重；Critic维持原集中共享状态模型。

## 6. D：原生任务输入、Frame与物理扫描对象

### 6.1 最小数据流及结构

**PROPOSED_CONTRACT**：`Given Viewpoints → taskset只读视图 → scenario.task_input(r,t) → 原request/Claim Binding → 原native route/arm/camera → Authority Complete`。先绑定真实有效assignment，再由原执行适配完成实际任务；读取一个静态task record不产生Claim或Complete。

```text
task[t] = {task_id, source_row_or_external_key, scanner_pose_WXYZ,
           convention_ref, scan_object_ref, optional_target_region_ref}
pair[(r,t)] = {static_feasible, basis_ref,
               station_ref_or_provider_ref_if_feasible}
scenario = {task_source_ref, ordered_robots, physical_scene_ref,
            world_registration_ref, mount_profile_ref, pair_source,
            cost_provider_ref, execution_profile_ref}
# world_goal(t) 派生T_WS与goal digest；task_input(r,t)组合目标+站位+引用
# capture_id/session/claim_token不在此静态输入中，来自真实执行
```

上述是逻辑字段，不要求全部独立存储。所有任务可继承同一个scan_object_ref，无须给50行重复同一asset路径；多个task观察同一构件/同一区域也合法。`target_region_ref`可用于已有区域标识，不要求为每个任务新增靶板、独立mesh或预设像素ROI。最小关系是任务属于哪个实例/对象、目标pose在哪个世界/挂载约定下解释。

| 信息归属 | 需要/允许内容 | 不承担的事实 |
|---|---|---|
| A 外部任务文件 | 给定N个有序scanner pose、task身份、frame/单位/四元数/轴约定；当前CSV已表达 | 不存owner、failed-pair或Controller当前状态 |
| B 场景配置 | 构件asset引用/版本/单位/放置、机器人顺序/初态、mount/profile、Pair可行依据及站位来源、成本机制、task source引用 | 不独立重写CSV目标；不把proxy几何诊断当原生可行证据 |
| C 原执行/数学层 | pose→T_WS、T_WE/T_WC转换、站位→AGV目标、fresh sample→既有轨迹编译/控制、实际反馈/Camera证据 | 当前没有任意viewpoint→合法站位的自动求解证明；FK/轨迹候选不是实际执行 |
| D Authority | Claim/owner/lifecycle、episode/transition、真实Complete/Release/failed-pair与Reward去重的权威事件 | 静态文件不能提前宣称任务已完成或动态失败 |
| E Actor | 原v2投影中的task pose、robot状态、静态feasibility、几何cost、lifecycle/failed-pair等已有字段 | 不直接读未来成功、离线执行证据、goal hash、资产路径、RGB图像或新增特征 |

### 6.2 已有Frame链与明确的待定部分

两份N50 CSV本轮只读核对全部50行：`pose_type=scanner_pose_in_world`，`coordinate_frame=world`，`units=meters`，`quaternion_order=qw,qx,qy,qz`，scanner `+X forward/+Z up`，orientation meaning为`scanner_frame_orientation_in_world`。loader L15–43定义同一格式；L97–112保留[x,y,z,qw,qx,qy,qz]。不能将这些值解释为目标物表面点或机械臂关节角。

采用已有列向量约定 `T_AB` 表示B坐标系在A中的pose。W=world，S=scanner，C=Camera world-style axes，E=link_6末端，B=AGV/base station frame（避免把环境数E和此处frame E混淆）。

| 转换 | EXISTING_IMPLEMENTATION / PROPOSED_CONTRACT |
|---|---|
| CSV pose→T_WS | `_cr12_pose_control.pose_from_wxyz` L169起可复用；CSV的scanner frame必须与所选机器人scanner定义对应，不能只凭字段名断言原点一致 |
| scanner↔末端 | [pose control](../../../../../../../../scripts/environments/_cr12_pose_control.py) L216–230已有T_ES、`scanner_from_ee/ee_from_scanner/in_root`；`T_WE = T_WS · inverse(T_ES)`，绝非T_WE=T_WS |
| scanner→Camera | [camera mount](../../../../../../../../scripts/environments/_cr12_camera_mount.py) L61–87 `T_EC=T_ES·T_SC`；故期望`T_WC=T_WS·T_SC`。`resolve_scenario_mount` L99–113显式选择已存在mount/optics版本，不能凭空加外参 |
| Camera world-style→USD | 同文件L154–157使用`WORLD_TO_USD_AXES`；world-style为+X前/+Z上，USD为-Z前/+Y上（L85–87）。不是交换四元数元素即可完成 |
| station→机械臂局部目标 | 场景提供WORLD/AGV link origin的站位T_WB；执行时使用实际base反馈，`T_BE=inverse(T_WB_actual)·T_WE`。`numpy_dls_actual`在[planar handoff](../../../../../../../../scripts/environments/_cr12_task_station_planar_handoff.py) L148–166已有此组合 |
| 实际Camera pose证据 | camera mount `actual_camera_pose` L392–425比较Camera读取与native link组合并记录clock/lineage；它明确是read-time pose，不能冒充精确曝光pose |

**已有明确关系不再统称UNKNOWN**：T_ES、T_SC选择入口、world/USD轴转换、native actual姿态读取都存在；VirtualCameraConfig.record L85还明确是虚拟接口测试、非厂商或手眼标定。**DATA_DEPENDENCY / NEEDS_RESEARCH_DECISION**是正式N50使用哪个既有mount/optics版本、CSV所指scanner原点/轴与CR12 scanner资产如何注册、目标对象在同一world中的位置及选定Camera能否观察对应对象。若源frame确实不同，由外部给定有依据的frame注册转换并记录派生来源，不静默移动/重定向CSV视点。

CSV world目标不因component的mm→m导入再次乘0.001。对象导入变换只施于对象几何；若新实例整体刚体变换，应以明确实例变换同时关联任务及对象，不能只挪mesh保持目标不变。未提供这种变换时沿用任务文件的world语义，不自行推定。

### 6.3 构件、靶板与Camera语义

EXISTING_IMPLEMENTATION：`T/Model/aircraft_skin_with_frame.obj`本机存在（2,277,090 bytes）；[algorithm_proxy_component_mesh.yaml](../../../configs/scenarios/algorithm_proxy_component_mesh.yaml) L29–45配置OBJ、mm、scale=.001、单位四元数、base-center对齐world。`T/component_mesh.py`的`load_obj_mesh` L157、`compute_component_mesh_bounds` L219、`compute_base_center_alignment_translation` L284、`transform_vertices` L327可复用导入/变换与边界计算。文件存在及配置引用不证明它已加载到当前CR12场景，更不证明collision/可达/成像通过。

当前CR12 [multi_robot_scene.author_mounted_scene](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) L26–41建立原World、CR12/Carrier与demo surfaces；并非导入上述航空构件的N50场景。原[mounted scene](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py)包含机器人原始碰撞几何和ground，它们是执行物理基础，不自动构成扫描任务对象。

同一multi_robot_scene的`inspect_team_topology` L46–70目前按ground、机器人及Carrier精确比较碰撞/关节集合，并返回固定双机计数。因此未来若正式场景加入构件碰撞几何，需从明确场景角色生成相应期望集合并保留实际readback；不能只把mesh导入后删除拓扑检查。这是既有检查与新场景输入的直接接口依赖，不新增碰撞阈值。

[demo surfaces](../../../../../../../../scripts/environments/_cr12_demo_surfaces.py) L1、6–9、12–56明确是四种固定非物理彩色图案面，记录`collision=False/rigid_body=False`；用来提供M2/N4可见目标及成像辨识。它们既不是50个真实任务的来源，也不应通过复制颜色表充当正式N50输入。正式场景可以观察同一静态构件，不要求目标本身有动态RigidBody；其渲染几何、碰撞表示及放置应由选定场景明确，不能以visual bounds充当PhysX碰撞。

**PROPOSED_CONTRACT**：场景一处记录对象asset/单位/变换/渲染与碰撞角色；task引用同对象与自己的T_WS；所选mount派生T_WC；future native证据关联task/binding、实际Camera/product/event、真实RGBA及对象场景版本。目标pose、几何和Camera指向是否相符应在C2使用实际场景/原证据链验证。原Complete含义和Camera成功条件保持；不额外发明“看见指定百分比表面”、重建质量或50块靶板准入条件。

## 7. Static Pair、Base Station与成本

**PROPOSED_CONTRACT**：150是M3×N50的可能索引数，允许pair集合P可以稀疏。静态关系在任务实例初始化时确定，运行中Authority的failed-pair与它分开。

| 项目 | 唯一来源及语义 |
|---|---|
| StaticFeasible(r,t) | 来自选定场景/能力与执行映射的已有依据。来源可为给定的完整bool表，或声明“完整允许集合”的稀疏P；选一种权威表示，由它派生另一视图 |
| false | 明确处于该实例静态允许范围之外；不要求为其准备轨迹/站位，不写动态failure |
| unknown | 数据尚未提供/判断未完成，设计材料标DATA_DEPENDENCY；不能默认true凑150，也不能默认为false并称已证实不可行。当前I2要bool，未来正式实例解析须完成所选关系的语义，不给生产mask添加第三种数值 |
| feasible Pair目标 | 引用task t的唯一T_WS，以及r对应站位或可追溯的station provider结果。可有多Pair共享站位来源，不重复手写goal |
| 动态failed(r,t) | 本Episode真实执行失败证据经Authority处理产生，默认Episode内保持，下Episode清除；允许reopen按原OPEN_DECISIONS。一次NO_CLAIM、普通cancel、busy、静态false均不是动态失败 |
| 当前mask | 使用原I2，把静态关系与当前AVAILABLE/owner/failed/window结合。静态关系本身不随Claim/busy改写 |

EXISTING_IMPLEMENTATION：SharedTaskScenario L186–208按Pair读取station并组合task_input；原JSON给5个合法Pair的`station_xyzyaw`/WORLD AGV frame/goal引用和eligibility来源。名义关节角用于历史来源，不是直接下发控制指令。当前没有通用Scanner Viewpoint→Pair station求解接口的已验证证据。

[planar compiler](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) `compile_trajectory` L480–514取fresh carrier/base反馈，读取`scenario.station(r,t)`并从给定初始/历史station编译route；它**消费站位，不生成站位**。还包含当前shared profile、合法起点和既定运动域等假设，不能仅换M/N数字就保证适用于新布局。后续应在所选数据范围内适配组合接口，涉及真实运动范围改变另按依据审查；C0不放宽任何阈值。

建议最小路径：先外部提供允许Pair的站位/依据，复用原轨迹编译、Controller/IK及实际反馈；如果后续证实已有定位模块可生成站位，可将其输出接到同一station查询并记录provider版本/输入。既不要求150条预存控制轨迹，也不要求每个Pair人工填写关节角。原运输姿态、回零策略、速度与Camera条件不在C0改动范围。

成本必须绑定相同`(env,episode,r,t,boundary)`的状态和目标。当前[fixture.assignment_problem](../../../../../../../../scripts/environments/_cr12_multi_robot_fixture.py) L122–148使用同boundary native scanner位置到goal的欧氏距离，单位m，source明确为`copied actual Scanner WORLD Euclidean distance`。这是已有v2 `geometric_pair_ranking_cost`的可复用来源，不是无碰撞路线长度、耗时预测或实际travel cost。建议首先保留此语义；是否正式采用其他路径成本是研究决定，不悄然替换v2特征含义。实际路线/执行耗时由运行证据另计。

错误静态Pair数据会影响对应任务执行及mask真实性；优先修复数据/引用，不转化为最低DVM、等待次数、全队停止或自动穷尽配对。正常实例初始理论可完成及异常实例单列按v0.2；C0不以试遍150个Pair作为接口定稿条件。

## 8. E：M台CR12原生资源映射与资源生命周期

**PROPOSED_CONTRACT**：保留现有scene context、TeamNative.adapters、Runtime slots、Camera owners容器，用同一ordered robot mapping索引；不为资源管理新建数据库或另一个物理循环。逻辑查询为`resources(env_id,r)`，返回已经构造并核对实际身份的对象。路径是构造意图；实际Articulation/Carrier/Camera对象及Stage/readback才是运行身份。

| 映射项 | 独立/共享及建议接口 | 现有限制/复用入口 |
|---|---|---|
| robot_id→Native Root | 每robot独立namespace，来自显式resource mapping | `fixture.paths` L40–44当前`/World/CR12_0`、`/World/CR12_1`；r2被拒绝。保留M2旧路径；新实例由r派生并写回映射，不靠USD遍历排序 |
| Root→Articulation/Carrier | 每robot独立articulation child view、carrier view、mount/contact身份 | [mounted author_mounted_instance](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py) L162–202可创建单实例；group需按M遍历 |
| Robot→Controller/Runtime Slot | 每robot独立控制状态、setter hook、integrator、反馈/route/session、Slot(r) | [Runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) L61–101、609–623仍双slot；六轴packet维度6不随M改 |
| Robot→Task Camera/Render Product | 每robot独立owner、Camera prim、render product、annotator/observer、帧缓存、request/custody | [CameraTeam](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) L17–49固定owners0/1；按映射构造M份，不能一个后端冒充3台 |
| Robot→Execution Session | session附着robot slot，当前task由真实binding给出；每次Claim/attempt/capture身份独立 | `ExecutionBinding`与`_new_binding`/`_begin_arm`沿用；task t不永久绑定某Camera对象 |
| 全队共享 | 同一个App、Stage/World、Physics/SimulationView、时间推进owner、render调度、静态扫描对象和taskset | scene现有world_author_count=1；每child引用同Stage/clock，不为r2创建第二个World或独立physics循环 |
| Peer集合 | `peers(r)=ordered_robot_ids去掉r`；由映射取得所有peer body/carrier paths | [TeamNative](../../../../../../../../scripts/environments/_cr12_multi_robot_native.py) L26–61的`1-r`须改为集合；M3三对(0,1)/(0,2)/(1,2) |
| 同boundary同步 | 同一scene sync receipt，按M个robot分配/消费各自份额 | TeamNative L69–95双child alias/sync检查推广；不将第三台重复指向第一台 |
| 跨机几何 | 按映射构造全部实际机器人对的候选/几何输入 | multi_robot_scene L119–151双机组合需适配；原检查核可复用，任务Resolver不能代替运动交互验证 |

Camera隔离复用 [_cr12_camera_capture.verify_camera_isolation](../../../../../../../../scripts/environments/_cr12_camera_capture.py) L1344–1363已有资源及帧缓存别名检查，推广到M个实际对象/所有两两关系。M3时检查三组，不仅0/1；同一owner的request必须关联其robot和本次binding、task goal、render product及event。共享App/render调度不等于共享任务数据归属。没有新增曝光/图像成功阈值。

| 生命周期边界 | 保留内容 | 结束/重新初始化内容与限制 |
|---|---|---|
| 同Episode完成一task | robot实例、controller对象、Camera/product可复用 | 原receipt/custody/确认OFF/retire流程结束本次request；新binding retarget，不能复用旧capture证据。现有流程已支持有限后续任务，不代表无限长期复用已验证 |
| 固定K更新边界 | 活动owner/Claim/binding、controller/route/session、Camera状态、场景资源 | 不因为update强制Release、回零、reset；C3接线，不在C0实现 |
| 新Episode | 原则上保留App、World、实例对象、Camera资源、模型/optimizer | 按C1/C2/C3合法处置旧请求/实际物理状态后，重建Authority episode状态，清failed-pair、Complete去重作用域与task session，推进generation；初态来自该实例，不能只清tensor称物理reset |
| App退出 | 无需为新Episode销毁App | 结束运行资源、Camera release及App关闭是另一个边界；不能把reset等同close/relaunch，也不能假设关闭已成功 |

旧Camera的request quotas及scenario task去重按一次Demo设计（capture L429–456，CameraTeam L39–49）。后续需把task/attempt去重与Episode身份衔接、将业务完成历史与资源寿命计数区分，不能把[2,3]或“每robot最多N次”迁移成正式训练停止规则；允许reopen时尤其不能凭task总数限制request次数。保持原receipt/off/归属正确性，具体资源重用/reset在C2/C3验证。本文未设计第三台初始站位、未创建资源、未改M2布局；三机器人空间及运动交互 **NOT_VERIFIED**。

## 9. F：Checkpoint与Evaluation身份

**PROPOSED_CONTRACT**：在原`semantic_config`/manifest扩展统一identity投影，不另建checkpoint系统。将“模型兼容”“任务实例来源”“当前运行进度”分开记录，避免同shape错模型，也避免禁止正式的同规模多实例评估。

| 身份层 | 字段及来源 | 加载/评估含义 |
|---|---|---|
| Model/Schema compatibility | 固定M/N、ordered robot keys/Actor归属、有序task slot规则、v2 actor/critic字段版本与展开顺序、action raw/decode版本、MLP/HAPPO构造参数、shape/dtype | 先比语义再strict state加载；维度相同不足以证明字段顺序相同。不同M/N或robot语义重排不自动加载，不改头不静默重排权重 |
| Training provenance | 训练taskset或多实例集合身份、所用scenario/asset/mount/cost/profile/时间配置、code版本及相关工作树修订身份 | 来源可追溯；代码身份是记录及兼容分析依据，不新增“任意commit不同一律停止”规则。旧checkpoint缺新字段保持历史身份，不伪造 |
| Resume semantics | 原update/LR/optimizer/VN语义，加C4的实际RNG、episode/sample/restart状态与两类保存边界 | 延续原strict semantic匹配；不隐式更换训练配置。当明确设计迁移时另记新运行，不伪称完全连续。C0只提供identity输入 |
| Evaluation instance | 本次taskset/scenario、ordered slots、E/M/N、required集合、初态/feasibility/cost、H、checkpoint identity、主/辅模式、实例/seed标识 | 必须指向本次真实实例；不能将训练集的goal hash复制为测试集。冻结零训练更新 |

固定M/N模型可以评估**另一个同规模任务实例**：task slot仍遵守0..N-1和相同v2语义，但poses/对象/场景身份可以按研究实验设计变化，并记录新instance id。这属于v0.2的多实例评估，不是跨规模零样本承诺。不能要求eval CSV hash必须等于训练CSV hash；也不能在同一Episode中重排task后仍称同一实例。必要比较条件由共同评估实例给baseline共享。

旧优化checkpoint `semantic_config`会严格比较，因此后续应明确构造“resume预期配置”与“冻结eval模型兼容投影”的不同入口；不能简单删除严格校验。eval可以只构造需要的冻结模型，但须核对checkpoint来源及模型/schema身份；不通过宽松state load适配错误维度。M2/N4历史W1继续由旧loader解释；M3/N50新checkpoint保持新配置版本，旧manifest和模型不重写。

episode运行身份仍用run/env/generation及taskset引用；中断恢复新Episode记录restart/discontinuity，不恢复旧Claim/Camera句柄，不伪造Complete或Reward。两类保存边界及所有状态覆盖交由C4，C0不提前实现。

Evaluation reducer从required集合计算分母、从M生成robot数组；完成率、真实完成makespan/未完成删失及共同业务H的AUC按v0.2。不能把H=D12计数与秒混用，也不能继续写`/4`。提前不可恢复AUC尾、有效workload定义仍引用OD12/13，不在C0定案。deterministic主评估与辅助随机评估分开，checkpoint identity与当前实例identity同时输出。

## 10. 已有N50及相关输入的可用性

本轮以stdlib CSV只读统计内容/约定/行数，未运行loader、生成器、模型或场景。两份N50均为ID0..49、world scanner pose、m/WXYZ/+X前/+Z上；单凭文件名不能判定正式适用性。

| 候选输入 | 内容与坐标 | 物理场景关联 / Native Adapter / Pair | 角色与主要缺口 |
|---|---|---|---|
| [synthetic_smoke_n50.csv](../../../configs/viewpoints/synthetic_smoke_n50.csv) | 50 pose；x∈[-3.8,3.8]、y∈[-1.8,1.8]、z∈[.75,1.55]m | CSV本身无CR12构件引用/站位/P；当前Shared无N50 adapter | 可作固定规模接口数据候选，也可在场景与执行映射明确后作为外部给定仿真视点候选。synthetic命名不等于禁止正式仿真；尚不能认定已适用 |
| [component_mesh_jittered_n50.csv](../../../configs/viewpoints/component_mesh_jittered_n50.csv) | 50 pose；x∈[-3.918344653,3.904069953]、y∈[-1.915614742,1.848358085]、z∈[.6594803739,1.687501036]m | proxy scenario明确引用航空构件OBJ；[生成配置](../../../configs/scenarios/generate_component_mesh_jittered_viewpoints.yaml) L19–34为proxy_surface_radial/proxy_side_balanced；无CR12 native adapter/Pair站位 | 场景来源较明确的候选，适合后续优先核对对象注册。生成依据是proxy bbox侧面/径向，不证明对真实mesh逐面覆盖/无遮挡/原生可达；不可仅凭mesh字样定为唯一正式集 |
| [real_component_bbox_sample.csv](../../../configs/viewpoints/real_component_bbox_sample.csv) | 24 pose、同格式；关联[visual配置](../../../configs/scenarios/real_component_bbox_sample_visual.yaml)的同OBJ、mm→m和base-center对齐 | 可参考构件关联；当前无CR12原生Pair包 | 格式/坐标与构件导入参考，不是N50，不复制扩充成50任务 |
| [sample_bbox_fixed6_qwxyz_world.csv](../../../configs/viewpoints/sample_bbox_fixed6_qwxyz_world.csv) | 6 pose、同格式 | 没有由文件本身证明的CR12执行映射 | 小型输入格式参考，不代替正式N50 |
| 航空构件OBJ及component_mesh工具 | 资产存在，已有导入单位/变换/边界工具 | 当前proxy引用不等于CR12已装载，碰撞/渲染材料/放置与实际Camera关联待明确 | 可以复用同资产和既有变换工具准备正式场景；本轮没有导入或编辑资产 |
| `S/configs/cr12_shared_task_m2n4_*.json` | 旧4个WORLD scanner目标、5合法Pair、初态/站位/goal引用；部分含Camera目标及surfaces | 已有SharedTaskScenario及历史M2/N4 native执行链 | 适合输入契约/回归参考，数据和坐标源可以复用设计；不等于N50或3机器人场景 |

两份N50文件本轮SHA256分别为：synthetic `19c869f9d4af88572bb96bc72cf03d2200a9517731fe0fd2e0514918c3707d77`；component `f18ee898395e872037e93ff80659e6d480dc89b92460aee8da42bcbb7e2351eb`，与专项审计相符。范围统计仅说明pose内容，不证明IK、碰撞、扫描可见性或原生执行。

结论：**NEEDS_RESEARCH_DECISION**，本轮不选唯一正式N50集。建议研究者选择“给定视点+对应对象/世界注册”这一组输入，然后补Pair与三机器人布局；接口/schema工作可先行。缺的是完整native执行映射，不是必须重新生成视点，也不是应开展新的view planning算法。

## 11. 开放研究决定及影响范围

| 决定 | 已知事实与待决定部分 | 影响类别 / 可继续工作 |
|---|---|---|
| RD1 正式N50来源 | 两份50行pose均存在；正式任务集合尚未选择 | 数据准备依赖；不阻碍固定schema/ID接口定稿 |
| RD2 扫描对象/物理场景 | 航空构件资产及proxy变换有来源；正式CR12场景的几何放置、渲染/碰撞角色未选定 | 后续场景数据可补；C2验证目标/对象/Camera关系 |
| RD3 三机器人初始布局 | 单机创建和M2布局存在，r2布局未提供 | C2实例构造/空间交互依赖；资源表/peer接口可先设计 |
| RD4 静态允许Pair依据 | 已有M2工作域表及schema bool mask；没有M3N50已确认P | 实例填充依赖；不能默认全150true或把unknown写成failure |
| RD5 Scanner/Camera对应 | 现有T_ES、挂载选择和world/USD转换已明确；正式CSV scanner原点对应、mount/optics选择待确认 | 阻碍具体task→native frame绑定定稿；不阻碍通用引用/转换接口及空间维度 |
| RD6 Pair station来源 | 原compiler消费给定station，不自动求解任意viewpoint站位 | 阻碍具体执行输入值定稿；外部给定或后续有依据provider二者接口可先统一 |
| RD7 正式成本定义 | 当前欧氏距离明确可计算；非无碰撞path length | 可先保留v2几何成本接口；若改变特征含义需研究确认，不偷偷换算法 |
| RD8 更大固定M/N数据供应 | 同格式/同mapping可沿用，无单checkpoint泛化要求 | 可后置，不阻碍M3N50；以后每配置提供对应任务、布局、P及独立模型 |

无需研究者重新决定已有的内部连续ID、原v2维度公式、canonical binding构成或已有坐标转换常数。未提供的数据不会阻止完成本文设计，但会阻止相应具体native实例被称为已就绪。C1/C2中要验证的是实际frame读回、资源不别名、同boundary身份和原生执行链，不是用接口文档替代物理证据。学习率、K、H、seed数量及失败/reopen/AUC等继续引用v0.2 OPEN_DECISIONS，不在C0重新扩展任务书。

## 12. 六部分最小接口汇总与C1–C6的输入

以下均为 **PROPOSED_CONTRACT**；逻辑名称不要求六个新类。推荐仅一个resolved view，其他为既有模块的方法/工厂参数。

| 部分 | 复用与最小调整 | 输入→输出 / 消费者 | M2/N4兼容 | M3/N50及更大固定M/N | 数据依赖 |
|---|---|---|---|---|---|
| A 配置 | scenario解析边界组合v2 scale；加task/scenario引用与E | run+task source+scenario→resolved view；供后续各层 | 旧固定输入投影视图，旧版本原样 | 长度派生M/N，配置生命周期固定 | 具体taskset/scene/time配置 |
| B 有序身份 | v2 ordered names/IDs、CSV ids、ExecutionBinding | 显式序列→external↔index映射；Actor/Authority/资源/日志 | 沿用0/1和0..3 | r0..M-1/t0..N-1，不依赖字符串排序 | 外部robot顺序及源task身份 |
| C Native task/Pair | `world_goal/station/legal_pair/task_input/make_request` | task pose+scene+Pair→执行输入；bridge/route/arm/Camera | 旧goal bytes/5Pair保持 | 允许稀疏P，goal引用不重复；不要求全轨迹 | 场景注册、P、站位/mount |
| D Schema/model | 原scale/descriptor/dimension及HARL factory | resolved+已批准model args→spaces/M Actors/critic；collector/manifest | 145/143/5及2 Actors | 1523/1520/51及3 Actors；其他固定规模同函数 | 完整scale需时间配置；空间计算无需正式场景 |
| E Native资源 | 原scene context/TeamNative/Slot/CameraTeam | ordered robots+scene→实际资源映射；Runtime与execution adapter | 保留双机路径/旧profile | M独立资源+同World、全peers；未来E>1另适配namespace | 初态/布局/资产和native验证 |
| F Checkpoint/eval | 原semantic_config/manifest和冻结reducer | model identity+provenance+eval instance→加载校验/指标身份 | 旧W1只按原语义解释 | 按各固定M/N模型；同规模多实例可明确评估 | 训练配置、eval实例；完整状态由C4负责 |

| 后续阶段 | C0需提供的信息 | 不在C0实现的工作 |
|---|---|---|
| C1 Horizon/GAE | E/M/N、required集合、taskset与canonical Episode身份、原时间单位/H引用、schema空间 | 末槽提交、pre-reset末状态、GAE/terminal transport修复 |
| C2 原生M3/N50 | 有序robot/resource映射、task目标/scene/frame/mount、P/station/cost来源 | 场景创建、第三台机器人、实际动作/Camera验证 |
| C3 固定K/连续HAPPO | M Actors/原spaces、slot与episode/transition身份、Reward按episode-task去重身份 | K loop、物理reset、多更新、active session继续 |
| C4 完整checkpoint | 模型兼容投影、配置/schema/action/ordered身份、训练来源/运行计数关联 | RNG/Adam/进度格式扩展、两边界保存恢复与新Episode restart |
| C5 失败/reassign | 静态P与动态failed分离、episode-scoped Pair、真实binding/attempt证据引用 | 失败判定/Release接线/重新分配/允许reopen |
| C6 冻结/headless | M/N/required/H及单位、checkpoint+eval实例身份、task Camera资源映射 | headless入口、真实RGBA及关闭、主辅评估/统计 |

## 13. 本轮交付、检查与未执行事项

本轮只新增本文，最小前插`A/TASK_PROGRESS.md`和`A/REPORT_INDEX.md`。原四份S3依据、S2脚本/报告及导航历史保留；未修改生产Python、配置、CSV/JSON、场景、资产、模型、Checkpoint、AGENTS或Git规则。只读操作为Git状态、文本/CSV读取、标准库hash及文档检查；未import项目/torch/Isaac模块。

未执行CPU训练更新、模型实例化/推理、Isaac Sim/CR12 App、场景生成、第三台站位设计、视点生成、靶面准备、正式数据集创建、C1–C6代码、完整checkpoint恢复、headless入口、性能/多seed/云实验、Git add/commit/push或清理。历史M2/N4及Phase B证据仅引用，未重跑；文档检查不作为native PASS。

实际文档检查：本文及两份新增导航共45个本地链接均可解析，Markdown表格列数一致；起点记录9个文件的内容hash保持（导航按原始字节后缀比较），包括四份S3依据、S2脚本/报告及AGENTS。原v0.2/v0.2.1 SHA与§1一致。`git diff --check`及cached check通过，index仍空，HEAD未变；工作树只新增本文并追加本轮两处导航，原6项untracked保留。Git的既有LF/CRLF提示未触发历史文件重写；未因只读设计运行生产测试。

| 必要证据 | 定位 | 支持及边界 |
|---|---|---|
| 研究语义及既有差异 | §1四份研究依据；专项审计§9的Phase B最终证据补正 | 本轮已读；历史结果不扩张到M3/N50 |
| 统一scale/顺序/维度 | [v2 schema](../../../assignment_event_profile_schema_contract_v2.py) L397–464、647–653、693起 | 已有接口和静态公式；无本轮运行测试 |
| CSV frame/任务顺序 | [viewpoint_csv](../../../viewpoint_csv.py) L15–112及§10所链输入 | 已有严格格式，50行内容只读核对；非可达性证明 |
| Native目标/Pair | [SharedTaskScenario](../../../../../../../../scripts/environments/_cr12_shared_task_scenario.py) L151–214；[planar compiler](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) L480–514 | 目标/站位来源清楚，当前固定Demo假设未解除 |
| Frame/Camera挂载 | [pose control](../../../../../../../../scripts/environments/_cr12_pose_control.py) L169–230；[camera mount](../../../../../../../../scripts/environments/_cr12_camera_mount.py) L61–157、392–425 | 原转换可复用；N50场景注册尚缺 |
| 构件导入基础 | [component_mesh](../../../component_mesh.py) L157、219、284、327；§10配置/资产 | 文件和工具存在，不等于CR12加载/物理验证 |
| 资源及canonical binding | §8链接；[execution adapter](../../../assignment_cr12_execution_adapter.py) L48–67、257–275 | 现有身份可复用；M3组合/多Episode尚未验证 |
| Checkpoint身份落点 | [optimization checkpoint](../../../assignment_optimization_checkpoint.py) L510–632、727–891 | 复用semantic config与strict load；新投影/完整S3状态尚未实现 |

推荐commit message（仅建议，用户自行选择明确文档路径手动提交）：

```text
docs(mrta): design S3 C0 fixed-scale and native task contracts
```

## 14. C0后续最小实施建议与依赖（未授权执行）

先确定每项约束的必要性和实际影响；普通映射/shape校验不升级为机器人准入或全局停止。不得通过把2/4改成3/50并放宽验证来制造成功。

1. **统一解析视图与身份投影。** 最小范围为scenario输入边界、v2 scale调用参数、taskset/robot ordered映射；优先保留旧SharedTaskScenario版本并提供兼容投影。未来CPU可针对M2/N4原映射和M3/N50 shape/顺序/重复ID或重排差异进行定向验证；不需要native场景，也不需训练更新。正式数据尚未选择不妨碍接口层工作；测试fixture不能冒充正式实例。
2. **统一schema/space/model构造参数。** 范围为`_cr12_event_learning_backend`、shared profile/session、snapshot/manifest直接消费者，使用同一派生维度与Actor顺序；复用v2和原HAPPO。未来CPU仅构造/核对空间和独立Actor对象、strict兼容性，保持M2回归身份；不做优化更新。checkpoint语义投影先设计即可，不在这一小步实现C4恢复系统。
3. **Native task adapter与资源映射参数化。** task侧限于`SharedTaskScenario`/fixture的查询与request引用；资源侧限于scene/paths/TeamNative/Slot/Camera组合接口及execution adapter规模分支。先可用已有M2数据检查goal/station/frame引用；正式N50映射需RD1/2/4/5/6，真实第三台创建需RD3。原controller与Camera条件保持；三机native验证留C2按后续授权执行，不在CPU检查中声称通过。

在C1前应稳定E/M/N、ordered identity、taskset/required集合和时间单位接口，使Horizon修复不再依赖N4；H具体值按原协议另定。在C2创建目标场景前需要其具体任务/对象注册、布局与Pair站位数据。task数据准备、资源表设计及schema参数化可以与C1共用边界工作并行，不要求把所有研究开放项先清零；“并行”指依赖关系，不授权本轮启动额外工作或代理。

更大固定M/N直接沿用同一解析、索引、schema、模型工厂、稀疏Pair及identity投影；每配置仍需自己的数据/布局/模型和相应验证。它不承诺当前原生资源已无数量限制，也不要求本轮搭建通用并行环境或可变基数网络。

**本轮到设计文档及导航检查为止，停止等待GPT审查，不自动进入实施。**
