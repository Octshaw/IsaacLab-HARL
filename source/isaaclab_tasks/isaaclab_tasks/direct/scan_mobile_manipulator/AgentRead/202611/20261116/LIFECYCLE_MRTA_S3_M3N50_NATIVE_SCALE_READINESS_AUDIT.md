# Lifecycle-aware Dynamic MRTA — RA-L Paper 1
# S3-B2：M3/N50原生规模适配审计与S3-C最小实施设计建议

日期：2026-11-16，Asia/Shanghai。只读源码、配置及既有证据审计；未运行生产模块、模型、测试、训练或仿真。

**S3_SCALE_SCOPE_AMENDMENT_V021_DOCUMENTED**  
**S3_M3N50_READ_ONLY_SCALE_AUDIT_COMPLETE**  
**S3_C_MINIMAL_IMPLEMENTATION_PLAN_PROPOSED**  
**AWAITING_GPT_REVIEW**

**结论：当前Shared CR12不能只通过配置从M2/N4扩展至M3/N50。通用Event MRTA的schema、Authority/Resolver、Actor storage、GAE和顺序HAPPO有可复用基础；限制主要集中在原生任务/场景数据、双机器人执行适配和一次性学习入口。** 现有N50 CSV不是已经接入CR12的原生执行任务包。当前不满足`M3/N50_NATIVE_READY`或`FORMAL_TRAINING_READY`。

本报告同时补正原S3审计的Phase B证据遗漏：通用完整优化checkpoint已有最终真实跨进程恢复、继续更新及G1–G10 PASS证据；当前Shared CR12未接入、M3/N50未验证、S3新增RNG/进度/restart要求待补齐，分别陈述。

## 1. 基准、工作树与方法

研究依据为原[v0.2协议](LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md)与本轮先保存的[v0.2.1规模补充](LIFECYCLE_MRTA_S3_RESEARCH_SCALE_SCOPE_AMENDMENT_V021.md)。[原实现差异审计](LIFECYCLE_MRTA_S3_PROTOCOL_V02_IMPLEMENTATION_GAP_AUDIT.md)作为历史版本保留，不覆盖其批准状态、SHA、事实或结论。用户告知GPT已独立审阅，不据此推定实施权限。

| 对象 | 本轮起点 |
|---|---|
| 仓库/branch/HEAD | `E:\Project\IsaacLab_HARL` / `main` / `5673f6cbcf5239cf16212b97885dec3b6b763bf8` |
| tracked dirty | `AgentRead/TASK_PROGRESS.md`、`AgentRead/REPORT_INDEX.md`，已有S2/S3前插 |
| untracked实际文件 | S2脚本`S/analyze_cr12_frozen_no_claim.py`、20261115 S2诊断报告、本日期原S3协议与原审计，共4文件；`git status --short`把本日期目录合并显示 |
| index | 空；本轮无Git写操作 |
| 原v0.2 SHA256 | `50fb15acb569e81a68bd17b5ed8e6f62b4cc198ca7ec723bbc6883d1235b81ac` |
| 本轮v0.2.1 SHA256 | `437bd4d1ddba78c2142ec19b648024eff99fb83e4777f3b7e89ea92165e2cac8` |

路径缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`A=T/AgentRead/`，`S=scripts/environments/`。源码行号对应本轮工作树。先按报告定位正式入口，再查看直接依赖、任务CSV/config及历史关键JSON；没有无差别遍历整个仓库。所有命令仅文本/JSON/CSV读取、AST静态解析、hash和Git只读检查；未import项目、torch或Isaac模块。

分类沿用：`SUPPORTED_AND_RUNTIME_EVIDENCED`、`SUPPORTED_CPU_ONLY`、`IMPLEMENTED_NOT_VERIFIED`、`PARTIALLY_IMPLEMENTED`、`MISSING`、`CONFLICT`、`INSUFFICIENT_EVIDENCE`、`NEEDS_RESEARCH_DECISION`。`MISSING`限定已追踪正式调用链，不代表全仓没有相似代码。每项另列`IMPLEMENTATION_SCOPE`和`EVIDENCE_SCOPE`，避免把可参数化、真实验证及计划目标合并。P0为数据/目标正确性，P1正式规模/连续原生训练，P2公平统计/复现，P3可延后优化；不是新增门控。

## 2. 两条实际执行链及证据身份

当前Shared链仍为：`supervise_cr12_shared_speed_margin` → `run_cr12_integrated_demo` → `run_cr12_shared_speed_margin.main/run_shared` → mounted App入口 → `run_multi_robot_baseline/MultiRobotRuntime` → scene/native/controller/camera → `MultiRobotLifecycleBridge` → 原domain/facade/ProposalAdapter/Authority → shared learner/reviewed transaction。

规模由多个Demo合同共同固定，不是一个`M/N`配置开关。具体锚点：[run_shared](../../../../../../../../scripts/environments/run_cr12_shared_speed_margin.py) L6–37；[runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) L101、L609–623、L969–977、L1285–1306；[bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) L75–80、L404–510；[shared learner](../../../../../../../../scripts/environments/_cr12_shared_learning.py) L31–34、L55–81、L189–253。

另一条是Generic Event环境/Phase B私有正式事务链。它已在真实Isaac App与真实HARL更新中使用M3，但环境数据/执行模型不是本轮要求的CR12 articulation/base/arm/Camera闭环。[ScanMobileManipulatorEnv](../../../scan_mobile_manipulator_env.py) L2157–2158的scene注册为debug visuals，L2210说明相关prim不进入PhysX articulation views，L2961–2975更新base/scanner状态张量；这些proxy状态更新和CR12 native bridge不能互换为同一种执行证据。

| 证据ID | 已读取材料 | 精确范围 |
|---|---|---|
| B/C | [B真实共享学习](../20261115/CR12_SHARED_HAPPO_CPU_LIFECYCLE_AND_B_NATIVE_REPORT.md)、[C冻结W1](../20261115/CR12_SHARED_HAPPO_FROZEN_W1_NATIVE_DEPLOYMENT_REPORT.md)、[S1](../20261115/CR12_SHARED_HAPPO_ABC_STAGE_CLOSURE_REPORT.md)、[S2](../20261115/CR12_SHARED_HAPPO_W1_NO_CLAIM_OFFLINE_DIAGNOSIS_REPORT.md) | CR12 native E1/M2/N4；B 4/4、878 D12、一次更新；C 3/4/Horizon及关闭FAIL保留。无M3/N50证据 |
| I0/I1 | [v2 schema](../../202608/20260824/PHASE_B2_I0_VERSIONED_NO_TICK_CONTRACT_RECONCILIATION_IMPLEMENTATION_REPORT.md)、[实际projector](../../202608/20260825/PHASE_B2_I1_IMMUTABLE_POLICY_EVIDENCE_SNAPSHOT_AND_CURRENT_PROJECTORS_IMPLEMENTATION_REPORT.md) | v2维度/投影基础及M3/N12受控证据；本轮M3/N50是源码静态求和，不是新runtime测试 |
| R3/R5 | [零DVM Actor/factor](../../202609/20260901/PHASE_B2_R3_CONTROLLED_ACTOR_OPTIMIZER_MUTATION_AND_FACTOR_ATTRIBUTION_REPORT.md)、[完整事务](../../202609/20260901/PHASE_B2_R5_CONTROLLED_PRIVATE_FULL_LEARNER_TRANSACTION_INTEGRATION_REPORT.md) | CPU T2/E3/M3/N4受控fixture，单Actor零DVM、factor不变及Critic/ValueNorm顺序；不扩张为M3/N50全队零DVM原生验证 |
| GAE | [I5b](../../202608/20260826/PHASE_B2_I5B_TIME_LIMIT_GAE_AND_VALUENORM_SEMANTICS_IMPLEMENTATION_REPORT.md) | 历史CPU timeout/pre-reset bootstrap/GAE，当前Shared Horizon提交缺口仍存在 |
| PB-FINAL | [Phase B最终收口](../../202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md)及§9列出的原JSON | 真正跨进程完整优化状态恢复与继续更新；T2/E2/M3/N12、cuda:0，非CR12原生M3/N50 |
| OLD-N50 | [历史研究状态梳理](../20261110/MRTA_CURRENT_STATE_AND_REMAINING_WORK_REVIEW.md)、[旧schema descriptor](../../202608/20260803/PHASE_A3X1_EVENT_PROFILE_SCHEMA_DESCRIPTOR_IMPLEMENTATION_REPORT.md) §6–7 | 旧proxy N50研究和旧接口证据有保留价值；旧1692/1751维不是当前v2维度，旧descriptor明确不是runtime tensor证明 |

## 3. 任务输入：有50行CSV，没有完整N50原生任务包

**N50_NATIVE_TASK_INPUT_MISSING**，这里指“当前CR12正式链可消费并有原生执行依据的完整N50任务/场景输入缺失”，不表示仓库没有N50 CSV。

本轮用标准库CSV只读计数：

| 已有输入（T下） | 行数/性质 | 当前消费者与限制 |
|---|---:|---|
| [synthetic_smoke_n50.csv](../../../configs/viewpoints/synthetic_smoke_n50.csv) | 50，synthetic smoke | proxy scenario引用；没有CR12 pair station/执行场景接线 |
| [component_mesh_jittered_n50.csv](../../../configs/viewpoints/component_mesh_jittered_n50.csv) | 50，基于构件proxy生成的扰动视点 | `algorithm_proxy_component_mesh.yaml` L129–132引用；不是已验证CR12目标集 |
| `synthetic_smoke_n100.csv` / `synthetic_smoke_n200.csv` | 100 / 200，synthetic | 证明已有较大数据表，不证明native执行规模 |
| `real_component_bbox_sample.csv` / `sample_bbox_fixed6_qwxyz_world.csv` | 24 / 6 | 也是输入位姿，不是N50 native验证 |

两份N50 CSV都有：`id`、pose/frame/units/quaternion-order/forward-axis/up-axis/orientation-meaning约定，以及`x,y,z,qw,qx,qy,qz`。它们包含世界系scanner pose，**没有单独的CR12 base station、逐robot-task可行关系、真实路径/执行代价或对应原生任务表面身份**。这些字段可由其他配置/适配器提供，不要求全部塞进CSV。不能因字段缺失断言这些位姿物理不可执行；当前缺的是映射/场景/证据。

[viewpoint_csv.load_fixed_viewpoint_csv](../../../viewpoint_csv.py) L56–112校验约定、连续零起点ID和单位四元数；[ScanMobileManipulatorEnv](../../../scan_mobile_manipulator_env.py) L1151–1160加载CSV，L1551–1555从任务数生成noop ID。其`configs/robots/robots_real_proxy.yaml` L1–12明确task-space proxy、visual USD metadata不生成真实articulation；文件有robot_0/1/2，不是第三台CR12已经存在。`generate_component_mesh_jittered_viewpoints.yaml` L19–34明确`proxy_surface_radial/proxy_side_balanced`，不是真实扫描位姿可达性结论。本轮未运行任何生成器。

当前CR12输入来自`S/configs/cr12_shared_task_m2n4_*.json`及[_cr12_shared_task_scenario.py](../../../../../../../../scripts/environments/_cr12_shared_task_scenario.py)，本轮读取的development/integrated/central/staggered配置均为2机器人、4任务、5个允许pair（candidate也为这一规模）。原生task记录有WORLD scanner 4×4 goal、frame、目标hash/bytes及名义关节参考；pair记录有robot/task ID、WORLD AGV station xyzyaw/transform、目标引用及eligibility/evidence。staggered另有camera_world_goal。名义关节值不自动等于实际执行命令。

硬编码沿链传播：scenario `_robot/_task` L33–39只接受0/1和0..3；`__post_init__` L151–168要求固定feasibility、5 pair、4 goals和[2,3] request limits；L186–208返回pair-specific station和world goal；[_cr12_multi_robot_fixture.assignment_problem](../../../../../../../../scripts/environments/_cr12_multi_robot_fixture.py) L122–147只读两个native samples、构建4个目标和2×4 feasibility，成本为真实scanner到目标的欧氏距离，不是已经求解的路径代价。当前没有CSV→任意N CR12 request转换入口。

[_cr12_demo_surfaces.py](../../../../../../../../scripts/environments/_cr12_demo_surfaces.py) L6–9使用4种task颜色/图案；`author`从Demo定义建立靶面。板面视觉不是任务生成研究，但新场景必须有与任务输入一致的被摄对象/几何。不能仅把CSV换成50行继续索引4色表或4个goal hash。

后续数据准备需求：选定已有或外部给定的50个任务、对应物理构件/场景与坐标约定；提供或经既有定位/运动机制确定CR12 base-station及scanner/Camera frame映射、M×N静态允许pair的依据、机器人初态和任务身份顺序。具体位置/可达性当前`INSUFFICIENT_EVIDENCE`，不由本轮设计第三机器人位置或生成新视点。CSV可作为候选输入复用，视点生成不纳入论文贡献。

## 4. 三台及更多CR12：可复用单机机制，当前组装层固定两台

| 实际源码位置 | 参数化基础 | 当前M限制及M3所需适配 |
|---|---|---|
| [_cr12_mounted_transfer_scene.author_mounted_instance](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py) L162–202 | 接受robot_root、initial_position和plural_instance，装载原asset/挂载结构 | 可复用单实例创建，不代表现成三台入口；新初态/布局应由场景数据提供 |
| [_cr12_multi_robot_scene.author_mounted_scene](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) L26–41、L74–99 | world创建一次、每个实例独立context | `range(2)`、robot_author_count=2、context长度2及固定拓扑计数；需按配置构造M与真实readback计数 |
| [fixture.paths](../../../../../../../../scripts/environments/_cr12_multi_robot_fixture.py) L22–44 | 命名模板`/World/CR12_r`、独立articulation/carrier/camera/render product | robot_id拒绝2，不能只加一行配置；未来E>1还需环境namespace，当前是全局World路径 |
| [_cr12_multi_robot_native.TeamNative](../../../../../../../../scripts/environments/_cr12_multi_robot_native.py) L26–61、L69–95 | 每robot独立MountedNumpyAdapter、同一scene sync receipt的消费份额 | 长度2、`peer=paths(1-r)`、sync ID0/1、仅两child别名检查；需M份额和所有peer映射，不能让r2的peer误指r-1 |
| [MultiRobotRuntime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) L101、L609–623、L976–977、L1395 | Slot持有binding/plan/session/sample等局部状态，单机controller可复用 | `Slot(0),Slot(1)`、(0,1) controller hooks/camera/carrier views；需M个独立slot与统一映射/事件次序 |
| [_cr12_multi_robot_control.validate_slot_source](../../../../../../../../scripts/environments/_cr12_multi_robot_control.py) L36–82 | 原数值控制/反馈及slot session state | robot_id限0/1；(1,6)是单台六轴关节packet，**不是**机器人数量，不能机械替换所有常量2/4/6 |
| [MultiRobotCameraTeam](../../../../../../../../scripts/environments/_cr12_multi_robot_camera.py) L17–49、L94–111 | 独立owner、request/id/proof/custody/history，真实RGBA与退休流程 | owners={0,1}、双循环、固定counter字典、按Demo限制2/3请求；N50及多Episode需处理request lifetime/reset |
| [_cr12_camera_capture.verify_camera_isolation](../../../../../../../../scripts/environments/_cr12_camera_capture.py) L1344–1363 | 校验Camera/render product/annotator/observer/texture身份隔离 | 明确只接受2个captures并逐对比较；需覆盖M个实际资源，保留原成功语义 |
| [multi_robot_scene.cross_geometry/validate_team_candidates](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) L119–151 | 复用单机几何与跨机候选检查 | 只比较scene0/1，双元素phase/command/carrier tuples；M3需覆盖机器人对及候选映射，不推导已解决任意多机器人运动冲突 |

现有机器人各有独立Camera owner，不是把一个相机后端串行冒充多台；它们共享同一App/scene/render调度，相关同boundary所有权和OFF机会仍需正确映射到M台。任务分配冲突仲裁只解决谁领task，不能证明三台机器人路径不会相交。当前布局/允许pair由双机器人workcell确定，对M3的空间可达性、运动交互、渲染资源并发均缺证据。

建议是参数化已有组合层和数据接口，继续使用原CR12六轴/移动底座控制、native读写与Camera完成条件；不重新设计底层控制器，不新增碰撞硬停止阈值、强制回零或随意第三台站位。IMPLEMENTATION_SCOPE=`CR12_SHARED_NATIVE`，EVIDENCE_SCOPE=`NATIVE_E1_M2_N4`；M3端到端为`PARTIALLY_IMPLEMENTED`基础加`MISSING`场景接线/输入。

## 5. Lifecycle、Resolver和mask：通用核与CR12适配分开

当前实际Resolver由[event facade.resolve_proposals](../../../assignment_event_runtime_facade.py) L598–618调用[EventProposalAdapter.resolve](../../../assignment_event_proposal_adapter.py) L484起，**不是因为文件名相似就把legacy resolver当当前入口**。

- ProposalAdapter L517–534检查raw ID范围0..N，并把raw=N解码为NO_CLAIM；L544–565按state.num_envs/num_robots/num_tasks遍历。L612–634对某task所有候选机器人取有限cost最小、robot ID打破平局，无有限cost时按ID；三个robot同时选同一task也进入同一个候选列表，不是固定r0/r1优先级表。此为源码参数化结论；未运行新的三路冲突测试。
- [Authority transaction](../../../assignment_lifecycle_transaction_runtime.py) L872–931从state推导M/N并校验failed-pair `[E,M,N]`；L1662–1677 OR累计失败并释放；L1739–1755按任务维判断完成；L3778–3800按选中env清零failed pairs/counts及更新Episode identity。task IDs及owner不是固定四格数组。
- [I2 decision](../../../assignment_event_policy_decision.py) L569–580使用AVAILABLE、unowned、`~failed_pairs & explicit_feasibility`；L630–655构造`[E,M,N+1]` mask/forced/DVM。失败后其他合法机器人可成为候选，这是generic机制；当前native真实失败事实的入口仍缺。
- [CR12 execution adapter](../../../assignment_cr12_execution_adapter.py) L188–212虽按`self.num_robots`分配binding/pending/delivery数组，却由固定profile表只允许M1N2、M2N4、M2N1、M1N1；L282、L328的idle/NO_CLAIM分支特判M==2。不能只修改profile表就认为M3 idle/Continue都接通。
- [bridge](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) L77固定domain M2/N4，L416与L484直接比较completion_count和4；原生成功判定须随required task集合更新。

不可恢复问题与规模无关而在M3/N50更明显：Authority L1698–1707用`updated_failed.all(dim=1)`即所有机器人维，不是所有静态可行且无允许恢复的pair证据；L1742–1753要所有task terminal才NO_FEASIBLE_TASKS_REMAIN。v0.2要求至少一个required task已被证明不可恢复即可真失败，且不能伪造静态不可行pair的失败或穷尽所有机器人。该项为`CONFLICT/NEEDS_RESEARCH_DECISION`，不能靠增大M/N自动解决。

[domain](../../../assignment_event_profile_runtime_domain.py) L1575–1603默认terminal_pair_failure_signals=false；L1427–1442仅从CR12 adapter覆盖completion/release/unavailable。adapter `record_pending` L356–376只接受completed/cancelled/completed_unavailable，取消不写永久failed pair。因此真实失败→Release→failed-pair→重分配仍是所有M/N共用的接线缺口。Paper 1不要求新增机器人自身故障；保留旧UNAVAILABLE代码不意味着新增该研究轴。

## 6. Actor/Critic/Action：从真实v2 schema计算

### 6.1 静态计算方法与结果

源文件[assignment_event_profile_schema_contract_v2.py](../../../assignment_event_profile_schema_contract_v2.py)，SHA256 `9fb64e62f1fff8b2ad9eafd8137f8d71b8912464e4c859e2b8b395421c37f955`。本轮仅用stdlib AST读取L508–575 `_ACTOR_BLOCK_ROWS`每块name/shape字面量，按L601–644相同轴替换/乘积求和；Critic按L597–598去掉Actor identity块。**没有import/执行schema函数或构造tensor/model，没有新CPU测试。** 同时核对L742/L754的公式字符串及实际projector，避免只相信历史外推。

| Block | shape | M2/N4宽度 | M3/N50宽度 |
|---|---|---:|---:|
| actor_robot_identity_one_hot | M | 2 | 3 |
| global_robot_physical_state | M×16 | 32 | 48 |
| global_robot_lifecycle_state | M×5 | 10 | 15 |
| task_pose | N×7 | 28 | 350 |
| task_lifecycle_state | N×6 | 24 | 300 |
| task_ownership | N×(M+1) | 12 | 200 |
| current_robot_owned_task | M×(N+1) | 10 | 153 |
| failed_pair_state | M×N | 8 | 150 |
| explicit_physical_feasibility | M×N | 8 | 150 |
| geometric_pair_ranking_cost | M×N | 8 | 150 |
| robot_workload | M×1 | 2 | 3 |
| episode_physical_progress_fraction | 1 | 1 | 1 |
| **Actor total** | **5MN+24M+14N+1** | **145** | **1523** |
| **Critic total（减identity M）** | **5MN+23M+14N+1** | **143** | **1520** |

M3/N50每个Actor输入1523，集中Critic语义输入1520；不是拼接3个Actor得到4569。runner share projection可为`[E,M,1520]`，EP Critic存储为`[K+1,E,1520]`。Actor联合观测为`[E,3,1523]`。这些是当前代码定义的固定shape静态结论，标为`IMPLEMENTED_NOT_VERIFIED / STATIC_V2_M3_N50`，**不是**CR12 M3/N50原生投影通过。

[actual projector](../../../assignment_event_policy_evidence.py) `_project_common_blocks` L550–621使用M/N，owner one-hot M+1、owned-task one-hot N+1；L951–978按block flatten并校验schema尺寸。robot one-hot的4是生命周期枚举数，task one-hot的6是状态种类，quaternion4和pose7不是N4硬编码。旧schema descriptor里`projector_implemented=False`是该descriptor层的历史声明；实际projector已在独立模块实现，不能据此误判缺失。旧Phase A的1692/1751使用不同字段布局，不与当前v2混用。

### 6.2 动作身份与模型构建

M3/N50 raw离散动作应为task **0..49** 加NO_CLAIM **50**，共51；解码后NO_CLAIM为原内部sentinel，effective仍是原Resolver/Authority身份。I2 mask最后一列N供policy NO_CLAIM/forced noop，EXECUTING只允许owned-task Continue，DVM=false。不存在独立的第52个Continue动作；raw、decoded、effective必须分别保存。不能把W1的5输出头改名为51输出头。

通用HARL `StochasticPolicy.__init__`（安装文件`C:/isaacenvs/isaac45_harl/Lib/site-packages/harl/models/policy_models/stochastic_policy.py` L33–46）从obs_space选MLP并创建action layer；`models/base/act.py` L24–26用Discrete.n。原MLP架构可按固定1523/51空间重新构造，Critic按1520构造；不需要提出Transformer/GNN。Phase B最终构造器实际已有三个独立HAPPO Actors（[harness](../../../../../../../../scripts/environments/test_assignment_phase_b_final_closure.py) L261–285），但该harness仍固定N12/Discrete13，不是可直接作为M3/N50正式入口。

当前CR12学习层有明确限制：[_cr12_event_learning_backend.build_fresh_learning_models](../../../../../../../../scripts/environments/_cr12_event_learning_backend.py) L77–81是2×HAPPO、Box145、Discrete5、Critic143；[Cr12LearningProfileV1/Shared](../../../assignment_cr12_learning_profile.py) L61–67、L99、L152–176、L259–265重复绑定M2/N4/网络shape；shared session L31–34、L69–78硬编码scale和Critic143；[prefix seal](../../../assignment_cr12_rollout_seal.py) L310–315检查E1/M2/N4及Actor145。[_cr12_shared_actor_snapshot.py](../../../../../../../../scripts/environments/_cr12_shared_actor_snapshot.py) L46保存固定dimensions，L82要求两个states及[145,143,5]，L87构造Box145/Discrete5，L99检查LayerNorm145；FrozenW1也按两Actor调用。适配须覆盖模型重建/manifest全部维度消费者，不能只替换一处Box。

最小方向：让同一份固定规模配置/ordered identities驱动schema、空间、M个Actor构造、profile验证、buffer、保存与冻结加载；每配置独立训练。不得放宽strict load以兼容旧5动作权重，不能保留隐藏reshape再伪称参数化。具体训练超参数仍未定。

## 7. Collector、GAE、Reward与Reviewed HAPPO

### 7.1 通用可复用基础

[I3a actor storage](../../../assignment_event_actor_collection.py) `create_event_policy_actor_slot_storage_v2` L889–957按当前bundle E/M/N/obs_dim建立每Actor：obs `[K+1,E,O]`、historical available `[K+1,E,N+1]`、DVM `[K+1,E,1]`、raw ID/logprob `[K,E,1]`。N增加扩大mask和obs，单个Categorical logprob仍是一标量，不应改成N个logprob。

[event learned route](../../../assignment_event_learned_route.py) L601–617按len(actors)创建storage/RNN，L716–766保持每槽raw envelope、historical mask、Episode/transition身份及Critic消费；L834–869有final-state rollover。没有通用“Actor只能两个”的限制。Critic [EventOnPolicyCriticBufferEPV2](../../../assignment_event_critic_buffer.py) L89–110从share_obs_space和K/E分配，reason/timeout为`[K,E,1]`，不因N变成50条时间行。

[event GAE](../../../assignment_event_gae_returns.py) L346–418按transition reason、mask和真实next/timeout value计算；M/N只通过观测/value来源间接影响，无N4公式。必须保留所有完整D12给Critic，DVM只筛Actor。更长Episode不要求把整个Episode塞进一个buffer，固定K应与任务数解耦。

[HAPPO sequence](../../../assignment_event_happo_policy_math.py) L1067–1083使用M=len(actors)及完整Actor排列；[reviewed plan](../../../assignment_event_training_plans.py) L352–402、L499–545按expected_actors规划；[reviewed actor mutation](../../../assignment_event_training_actor_mutation.py) L886–939按order执行，零expected_steps保持factor并continue，empty-loss minibatch跳过。CPU R3/R5已覆盖M3中的单Actor零DVM；Phase B最终真实更新覆盖三个Actor及不同step数。多个/全体Actor整rollout零DVM并结合M3/N50连续恢复的组合仍`INSUFFICIENT_EVIDENCE`，不是算法数量上限，也不授权最低DVM门槛。Critic/ValueNorm有独立更新段（[full transaction](../../../assignment_event_training_full_transaction.py) L953–993）。

### 7.2 Shared层仍存在的语义和规模限制

- `SharedLearningSession`绑定H容量prefix journal；[profile builder](../../../../../../../../scripts/environments/_cr12_shared_learning_profile.py) L54–62把collector/process/episode limit都设为H的D12数，episode_count=1。[reviewed adapter](../../../assignment_cr12_event_training_adapter.py) L105总update=1、L188限定单个完成Episode，runtime要求_complete才更新。M3/N50不能继承1715作为定案，更不能用50次Complete代替K个D12。
- bridge L435–451形成pre-reset snapshot、Authority outcome和Reward；L483–493 Horizon异常先于L503–509 facade/collector提交。该P0缺口对所有M/N成立。当前C有1715业务D12不等于1715训练槽。
- [CR12 Reward ledger](../../../assignment_cr12_learning_contract.py) L44–52固定`[1,2,1]`，L147–148固定task `[1,4]`/robot `[1,2]`，L196固定E1/M2/N4。公式及按`(env,episode,task)`去重可复用（L219–242），只是广播/identity/容量需适配；不能将完成量除以50或按M重复加时间成本来“扩规模”。Reward继续共享`ΔComplete−.004Δτ`。
- max_transitions限制journal长度（ledger L152）；route有slot0 rollover，但当前shared exact-prefix转移和无live-binding封存要求不是活动任务跨rollout继续的合同。需要K循环、跨Episode物理reset、保留pending/session状态及多次reviewed update；不能为K切割强制Release。

结论：generic collector/GAE/HAPPO可以复用；需要改变的是固定规模构造与shared训练驱动/数据边界，不能重写HARL或用synthetic执行替代正式训练。更长Episode的内存压力必须按K、journal留存和日志策略控制，而不是要求所有N50 Episode先成功才更新。

## 8. 正式评估与Baseline

[_cr12_shared_evaluation.reduce_trace](../../../../../../../../scripts/environments/_cr12_shared_evaluation.py) L115–139初始化双机器人phase/source/cost数组；L313–323用`C==4`和`/4`积分；L360–375有正确makespan null/删失和成功吸收尾部，但统计规模写死。[_cr12_shared_frozen_policy.py](../../../../../../../../scripts/environments/_cr12_shared_frozen_policy.py) L7固定原B W1路径、L18–35绑定一次B更新身份，L136–149按两Actor且deterministic=True运行。现有归约/冻结链`SUPPORTED_AND_RUNTIME_EVIDENCED`仅指M2/N4。

M3/N50需从同一scale/taskset取得Nrequired=50、M=3、任务ID、H及对应checkpoint，完成率=Ncomplete/50；只有全部required Complete才给实际makespan；共同业务Horizon内按Complete fraction积分AUC。提前成功可数学延拓C=1；提前不可恢复AUC尾规则仍待决定，不能默填0或改分母。路径代价保留单位/来源；有效负载均衡需研究定义，现有ownership秒数不自动等于有效工作量。

主冻结评估deterministic=True；辅助False需独立受支持的真实分布采样模式/seed记录，不能绕过当前专用guard后称完整支持。按固定M/N加载对应模型/schema，保留零训练更新。nearest/greedy等baseline复用同任务、初态、feasibility、Authority/Resolver及动态执行条件；policy comparison与lifecycle ablation分开，不削弱baseline安全机制。三机器人共同候选/失败重分配指标要按M/N扩展，不据旧Demo提出正式结论。本轮没有新统计实验或规定seed数。

## 9. Phase B最终成功证据补充与修正

原S3审计只引用CKPT1 CPU成功及CKPT2-R6 STOP，遗漏随后[PHASE_B_FINAL_CLOSURE_REPORT](../../202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md)的成功运行，因而对通用checkpoint已有证据的描述不完整。**本报告以最终成功证据补正；R6 STOP保留为该历史尝试的事实，不代表整个Phase B恢复失败。** 原S3文档保持原样。

本轮实际读取原目录`A/202609/20260924/phase_b_final_closure_artifacts/`中的`final_result.json`、`effective_config.json`、`cross_process_state_equality.json`、A save result、B load/continuity result以及checkpoint manifest/semantic_config；没有反序列化权重或重做load/update。

| 环节 | 历史实际证据 |
|---|---|
| 配置/环境 | T/E/M/N=2/2/3/12，cuda:0，真实Isaac Gym环境与HARL/private event route；harness `construct` L245–285，固定N12/3 Actors，非CR12 articulation执行场景 |
| Process A | PID23380，一次真实S0–S10；Actor0/1/2各5 steps，Critic10、ValueNorm10；completed0→1 |
| 保存 | 恰好一代完整优化checkpoint；Actor/Critic weights、各Adam、ValueNorm、progression、semantic_config；staging验证后原子发布。manifest SHA256 `118faf9bd94164835fe2479d8b59dc14009bbfcb8a5e6371482943771c6c706c`与原报告相同 |
| Fresh Process B | PID36724，与A不同；严格load在reset/collection/update前；JSON `before_any_collection=true`、collection_steps=0；weights/Adam/VN/progression/config等10项exact_checks全部true |
| 继续更新 | B消费第2次update、完成一次真实S0–S10；Actor Adam 5→10/10/15、Critic10→20；ValueNorm连续10次更新，completed1→2，next3 |
| LR | base .0005，update1=.0004583333333333333，B update2=.0004166666666666667；load先比较保存状态，再应用next LR，未重启进度 |
| 最终归档 | `final_result.json` G1–G10全部PASS，A/B real_updates各1、both_workers_inactive=true；SHA256 `78c0c47b51c9ba1edab6125c168becab4fae57efa93c616d688dabdb5958f2db` |

四层结论必须分开：

| 对象 | 分类 | IMPLEMENTATION_SCOPE | EVIDENCE_SCOPE |
|---|---|---|---|
| 通用完整优化状态保存/跨进程恢复/继续更新 | SUPPORTED_AND_RUNTIME_EVIDENCED | GENERIC_EVENT_OPTIMIZATION_CHECKPOINT | REAL_ISAAC_EVENT_E2_M3_N12；非CR12物理机器人集成 |
| 当前M2/N4 Shared CR12两类checkpoint调度 | MISSING（仅Actor快照已接） | CR12_SHARED_NATIVE | B/C_ACTOR_ONLY |
| M3/N50连续原生恢复 | INSUFFICIENT_EVIDENCE，当前接线缺失 | PLANNED_CR12_M3_N50 | NONE |
| S3实际RNG、Episode/sample、restart/discontinuity | PARTIALLY_IMPLEMENTED（原update/LR进度可复用） | GENERIC_CHECKPOINT_PLUS_FUTURE_DRIVER | NEW_REQUIREMENTS_NOT_VERIFIED |

[assignment_optimization_checkpoint.py](../../../assignment_optimization_checkpoint.py) L510–607按actor_modules/optimizers序列存储，无双Actor限制；L727–770按manifest actor_order/组件数严格验证，L805–891加载前验证并rollback。semantic config精确匹配及module shape能拒绝不同M/N/尺寸。最终历史config实际含M/N/T/E、architecture、model/algo、LR等；未单列当前v2 ordered task/schema identity及完整运行code身份，应由新的固定规模构造契约补齐，不能以“已有M/N字段”代替全部S3身份要求。

原格式没有保存全部当前RNG、Episode/sample计数和restart；保存优化状态不等于保存旧物理轨迹。L407–412还要求Adam.state已填充，合法零DVM Actor在首次未产生optimizer状态时会被拒绝。后续须支持合法空state并严格恢复其语义，不能造step或新增最低样本门槛。

对实施计划的影响：**复用并扩展已有真实验证的checkpoint模块，不从零重建，不重跑旧Phase B以证明其存在**。后续重点为新状态覆盖、固定M/N/schema身份、两类真实保存边界、shared驱动接入，以及中断后新Episode的明确记录；不宣称原历史实验已验证这些新增要求。

## 10. 模块规模差异矩阵

以下先列实际差异，再用同一ID独立标注实现与证据范围。C=可由通用接口配置；D=新固定维度/重新训练；R=Shared/native适配；I=新原生输入；U=证据不足；O=可选优化。一个模块可有多个类别，C不表示整个系统只改配置即可。

| ID / Module | Current M2/N4 Behavior | M3/N50 Requirement | Parameterized or Hard-coded | Existing Evidence | Gap | Priority | Minimal Change Direction |
|---|---|---|---|---|---|---|---|
| 01 任务输入 | 固定4 goal/5 pair station | 50个给定任务及原生场景映射 | CSV通用；CR12输入硬编码 | CSV静态；B/C四任务 | I/U：native任务包缺失 | P1 | 复用CSV约定，准备外部既定任务/场景/pair数据，不生成新视点 |
| 02 三机器人场景 | 两namespace/articulation | M个独立CR12与共同world | 单机构造可复用；group写死2 | B/C | R/I：初态、布局、拓扑、peer映射 | P1 | 用M驱动实例表，读取已提供初态 |
| 03 Controller | 2 Slot/session/hooks | M个独立控制状态与目标映射 | 单机数值核通用；编排双机 | B/C | R/U：r2 ID/source/运动交互 | P1 | 参数化组合层，保留六轴控制算法 |
| 04 Camera | owners0/1、两资源隔离、request quota | M个owner/会话及长期请求 | 双机硬编码 | B/C真实RGBA | R：M资源隔离/轮转/生命周期 | P1 | 复用OwnedCameraCapture，推广身份与遍历，不改成功阈值 |
| 05 Authority | generic M/N state + native固定4完成 | 50-task状态/完成及failed-pair | 核参数化；终止语义差异 | generic受控/Phase B；B/C | C/R：不可恢复及失败来源 | P0/P1 | 原Authority接新shape/证据，独立修正谓词 |
| 06 Resolver | 按task候选列表仲裁 | 三路竞争/重分配 | generic任意M/N | 源码、既有event链 | C/U：M3N50 native未证 | P1 | 原ProposalAdapter复用，传3×50成本/feasibility |
| 07 Action Mask | `[E,2,5]` | `[E,3,51]`，DVM不变 | I2按M/N；bridge固定 | I2/B/C | C/R：数据来源与ID贯通 | P0/P1 | 原I2生成，NO_CLAIM=N，保留raw/effective |
| 08 Actor | 2个145→…→5 | 3个1523→…→51 | generic空间可变；CR12构造写死 | B/C、PB-FINAL三个Actor | D/R | P1 | scale驱动重建固定模型并重新训练 |
| 09 Critic | 143维集中状态 | 1520维集中状态 | schema通用；Box143写死 | I1/PB-FINAL/B | D/R | P1 | 复用projector，按schema建EP buffer/model |
| 10 Collector | H容量、成功前缀 | K完整D12、跨Episode | storage参数化；shared单次 | B878、R5 rollover | R：边界/容量/identity | P0/P1 | Horizon末槽先入库，K循环与Episode分开 |
| 11 GAE | event reason/timeout侧值 | 同数学、较长任务过程 | 与M/N解耦 | GAE CPU/Phase B | R：native timeout transport | P0 | 保留公式，补实际末状态/重置顺序 |
| 12 Reward | 同步两行、固定四task验证 | 3行同team reward、50task去重 | 公式通用；adapter写死 | B真实 | R：shape/计数/journal生命周期 | P0 | 参数化验证和广播，保持ΔC−.004Δτ |
| 13 HAPPO | shared一更新 | 三Actor多更新及零样本skip | reviewed序列generic；binding总数1 | R3/R5与PB-FINAL | R/U：continuous/全零组合 | P1 | 复用reviewed核、统一progression，不加门槛 |
| 14 Checkpoint | W0/W1 Actor-only | 两类完整优化状态/新Episode恢复 | generic多Actor已实证；shared未接 | PB-FINAL | R：RNG/计数/空Adam/身份 | P0/P1 | 扩展原format+driver，不新建系统 |
| 15 评估 | C==4、/4、2负载、固定W1 | N50/M3三主指标+同条件baseline | reducer/provider硬编码 | C归约/冻结 | R/D：配置/模型/统计 | P2 | 按taskset/M归约、主辅冻结模式分开 |
| 16 Headless | mounted拒绝headless | 保留真实Camera的headless | 当前合同冲突 | 源码、B/C GUI | R：窗口依赖/相机接线 | P1 | 修改正式入口合同及消费者；视频O/P3 |
| 17 长期Episode/App | 成功即停、logical reset一次 | 同App多Episode、跨K活动任务继续 | 单次native设计 | B/C单次 | R/U：physical reset/资源长期所有权 | P1 | 复用runtime，分开reset和App退出；吞吐优化O/P3 |

| ID | Classification（计划目标为M3/N50） | IMPLEMENTATION_SCOPE | EVIDENCE_SCOPE |
|---|---|---|---|
| 01 | MISSING原生输入；已有CSV IMPLEMENTED_NOT_VERIFIED用于CR12 | PROXY_DATA / CR12_FIXED_SCENARIO | STATIC_CSV_N50 / NATIVE_M2_N4 |
| 02–04 | PARTIALLY_IMPLEMENTED；当前M3配置直通CONFLICT | CR12_SHARED_NATIVE | NATIVE_E1_M2_N4_ONLY |
| 05 | PARTIALLY_IMPLEMENTED；不可恢复CONFLICT/NEEDS_RESEARCH_DECISION | GENERIC_AUTHORITY + CR12_ADAPTER | GENERIC_EVENT_M3 / NATIVE_M2_N4 |
| 06–07 | IMPLEMENTED_NOT_VERIFIED（精确M3/N50）；通用机制已支持 | GENERIC_EVENT_RESOLVER_I2 | STATIC_MN + EXISTING_EVENT/B_C；无M3N50 native |
| 08–09 | PARTIALLY_IMPLEMENTED；shape静态核实 | GENERIC_SCHEMA_HARL + CR12_MODEL_FACTORY | STATIC_V2_M3_N50 / REAL_EVENT_M3_N12 / NATIVE_M2_N4 |
| 10–11 | PARTIALLY_IMPLEMENTED；Shared Horizon CONFLICT | GENERIC_EVENT_BUFFER_GAE + CR12_COLLECTION | CPU_GAE_R5 / REAL_EVENT_M3_N12 / B_PREFIX |
| 12 | PARTIALLY_IMPLEMENTED | CR12_REWARD_ADAPTER | NATIVE_E1_M2_N4_ONLY |
| 13 | PARTIALLY_IMPLEMENTED；全零组合INSUFFICIENT_EVIDENCE | GENERIC_REVIEWED_HAPPO + SHARED_BINDING | CPU_M3_N4_ZERO_ACTOR / REAL_EVENT_M3_N12 / B_ONCE |
| 14 | generic SUPPORTED_AND_RUNTIME_EVIDENCED；shared MISSING两类接线 | GENERIC_OPTIMIZATION_CHECKPOINT / CR12_SHARED | PB_FINAL_E2_M3_N12 / B_C_ACTOR_ONLY |
| 15 | PARTIALLY_IMPLEMENTED | CR12_EVALUATION_REDUCER_PROVIDER | NATIVE_M2_N4_ONLY |
| 16 | CONFLICT | CR12_MOUNTED_APP_ENTRY | STATIC_HEADLESS_REJECTION |
| 17 | MISSING连续驱动；长期资源INSUFFICIENT_EVIDENCE | CR12_SHARED_NATIVE | SINGLE_EPISODE_ONLY |

## 11. 原生成本与进一步增加M/N的限制

**真实证据**仅为既有B/C与Phase B各自配置；没有M3/N50 native吞吐、显存或长期稳定性测量。不得把M2/N4墙钟乘以50/4、把M乘1.5来预测训练时长，也不声明云加速倍数或选云硬件。

**源码静态推断**：

- 更多机器人增加articulation、carrier、controller、native反馈和task Camera资源；现有peer/contact/geometry只针对两台，推广需覆盖robot pairs，相关两两工作量可能随M²增长，不等于物理吞吐按此公式下降。
- 更多任务扩大goal/场景/feasibility/cost/lifecycle数组；允许更长Episode，但实际时间由任务位姿、路线、并行、等待和失败决定。当前request lifetime、raw/probe累计列表和H容量journal不能原封不动用于长期训练。
- 当前全局固定特征`O_actor=5MN+24M+14N+1`。M个独立Actor存储的主要obs成本约`4(K+1)EM·O_actor` bytes，historical mask约`4(K+1)EM(N+1)`，EP Critic share_obs约`4(K+1)E·O_critic`；还需模型/Adam、RNN、bundle引用/拷贝、日志等，**这些只是部分数组量，不是总内存/VRAM预测**。固定hidden-width时input/output层随维度增长；各固定规模独立checkpoint，旧state不能无条件复用。
- 物理相机仍需RTX/render product、有效RGBA和身份/新鲜度证据。headless关闭GUI不消除必要task Camera渲染成本；现有640×480是Demo配置，不在本轮改分辨率或采集成功条件。
- Generic Event已有E2证据；CR12 native仍env_id=0、全局World paths和单common owner/clock。未来并行E需要场景namespace、资源归属、采样身份和render预算设计，当前不创建并行框架。

**未来才可实测**：完整native业务D12/Episode墙钟、Physics/控制/Camera/update/IO/reset分项、CPU/GPU/VRAM、较长运行释放和关闭行为。先在目标数据/接口正确后按授权测量，再决定资源预算。无证据要求换神经网络架构、重建控制器或切换简化执行模型。

## 12. 研究决定与12项最终回答

继续保留v0.2 OPEN_DECISIONS；新增具体数据/规模适配待明确项是：正式N50任务与物理场景来源、第三台及更多机器人的已有初态/布局数据、静态pair依据与目标frame转换、M3/N50 H预算、后续更大固定M/N组合。K、超参数、seed/实例数量、baseline/ablation矩阵、不可恢复/允许reopen证据、失败AUC尾、checkpoint频率等不由旧Demo常量代定。数据缺口说明不是新建一套批准门控。

| 用户要求回答 | 本轮答案 |
|---|---|
| 1 v0.2.1是否保存？ | 是，先于本专项审计保存，原v0.2 SHA不变 |
| 2 是否已有真实M3/N50任务输入？ | 有两份N50 CSV；没有当前完整CR12可执行任务包/映射证据，N50_NATIVE_TASK_INPUT_MISSING |
| 3 当前原生场景支持第三台？ | 单机实例化可复用，shared组装/paths/native/Camera明确限制两台，不能配置直通 |
| 4 Actor/Critic/Action能否适配？ | generic支持固定空间构造，当前v2静态1523/1520/51；CR12工厂/profile/snapshot链需参数化并新训练 |
| 5 Lifecycle/Resolver有M2/N4硬编码？ | generic核按M/N；CR12 domain/adapter/完成判定有；不可恢复语义是另外的共用差异 |
| 6 Collector/HAPPO可复用基础？ | 有，动态storage/顺序factor、三Actor受控与真实事务已有；当前shared仍单前缀单更新，无M3/N50 native证明 |
| 7 正式评估仍写死N4？ | 是，当前reducer C==4、AUC/4、两robot数组、W1专用provider均需适配 |
| 8 连续训练与规模缺口如何组合？ | 先统一固定scale/data/schema接口，所有M/N共用修正Horizon/K/reset；再接M3原生资源、失败与保存/评估，避免再做N4专用长期driver |
| 9 Phase B成功是否补入？ | 是，原报告及final/save/load/equality/continuity JSON确认G1–G10 PASS；不覆盖旧R6 STOP |
| 10 更大M/N主要限制？ | 原生数据/布局、双机编排、资源/peer关系、固定特征/独立Actor存储、长任务日志及H；不是已有算法天然只支持两台 |
| 11 正式训练还缺什么？ | 原生N50输入与M3接线、Horizon末槽、固定K/多Episode/活动任务续执行、真实失败重分配、完整checkpoint新增状态、headless必要Camera、匹配评估 |
| 12 最小阶段怎样划分？ | 见下一节依赖顺序；仅设计建议，不开始实施 |

## 13. S3-C最小实施设计建议（最后一节）

建议把**固定规模配置/数据接口设计前置于连续训练驱动**。维度和identity适配不依赖某个具体K，不能等N4连续训练全部完成后才发现工厂、journal、Camera lifetime和reset都仍固定两台四任务。

| 阶段 | 最小目标与交付方向 | 依赖/性质 |
|---|---|---|
| C0 固定规模与输入契约 | 用一个固定M/N及ordered identities驱动schema/space/model/buffer/manifest；明确外部N50任务、场景/初态/pair station来源，区分配置、模型重训与原生数据 | 所有后续结构设计的共同接口；不新建算法架构。数据准备可与共用语义设计并行，不要求等待全部参数定案 |
| C1 共用数据边界 | 完整Horizon末D12的Reward、pre-reset sidecar/timeout value进入collector；Episode终止/reset、rollout末边界分开；保留原GAE | P0，所有M/N共用；应在连续更新前解决；不能伪造Complete/ACK或删除合法轨迹 |
| C2 原生M3/N50组合层 | 参数化scene/paths/TeamNative/Slot/controller hooks/Camera/adapter/goal mapping/完成数量；复用原六轴、base、feedback、Camera及Authority/Resolver | 依赖C0和实际数据；与C1可独立设计。场景构造和真实任务执行必须保留CR12物理链 |
| C3 连续K驱动 | K完整D12、跨Episode physical reset、多次reviewed更新、活动binding/session跨rollout继续；Reward/journal滚动与已用/未用样本身份 | 依赖C0/C1，native落地依赖C2。K/H仍由研究者决定，不用N4常量；复用generic rollover/HAPPO |
| C4 完整优化恢复 | 接原checkpoint两类边界，合法空Adam、实际RNG、update/Episode/sample和schema/code身份、恢复后新Episode及discontinuity | 依赖C3边界；generic序列化扩展设计可较早进行。复用PB-FINAL成果，不重建或重跑旧闭环 |
| C5 真实pair失败与恢复 | 在真实执行证据下接Release/failed-pair/其他机器人重分配，Episode reset清除；研究者确定允许reopen及不可恢复谓词后同步reason消费者 | 依赖C0/C2，须与C1/C3终态设计协同；可并行于C4，不机械排在最后。无机器人自身故障、主动穷尽或新等待阈值 |
| C6 正式入口与评估 | headless保必要task Camera、长期资源关闭；目标checkpoint主/辅冻结评估、N/M通用指标与公平baseline输入、分层日志 | headless正确性设计随C2进行、正式训练前落实；统计聚合可接C3/C4数据，论文正式评估前完成；视频/云优化后置 |

所有M/N共用的是C1、C3的时间/学习边界、C4优化状态、C5失败语义；Demo规模专有限制主要在C0/C2及评估维度消费者。generic Authority/Resolver/I1–I5/reviewed HAPPO提供可复用核，native scene/controller/Camera提供必须保留的实际执行链。

正式训练需要正确原生输入、相应规模执行、数据与学习边界、恢复/进度及headless相机；论文比较需要公平冻结评估和Episode级统计。可延期的是视频展示、云规格选择、吞吐优化及未来并行框架。不能把规模审计演变为全面历史回归或新增每Actor最低样本等硬门槛。未来验证应按实际修改做最小定向CPU/短native确认，但本轮没有执行任何测试/更新或启动App。

本轮仅新增两份文档和两份导航前插，保留原S2/S3、Phase B、W0/W1及历史checkpoint；没有生产代码/config/tests、场景或Git写操作。实际文档检查：两文档及新增导航共71个本地链接全部可解析，Markdown表格列数一致；起点记录的22个文件内容（导航按原始字节后缀）hash保持，原v0.2和本补充SHA均与报告一致；`git diff --check`通过，HEAD未变、index仍空，原S2/S3未提交项保留。未把这些文档检查作为代码或M3/N50运行验证。推荐commit message（用户自行选择明确路径提交）：

```text
docs(mrta): amend S3 research scale and audit native M3N50 readiness
```

**到此停止，等待GPT独立审查及用户授权；不自动进入任何S3-C实现、训练或仿真。**
