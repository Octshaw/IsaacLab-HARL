# S3-C2-N21：目标读回与 Native 动力学定点观测

日期：2026-11-20（Asia/Shanghai）。工作区：`E:\Project\IsaacLab_HARL`。**本轮唯一诊断及独立审阅完成，控制根因仍UNKNOWN，观测缺陷保留，停止等待GPT审阅。**

## 1. 本轮结果与边界

唯一一次 Native 在 Physics4018 再次触发原 `COMMAND_REJECTED / Accumulated command error exceeds 0.035 rad`。r1/t29 候选2994 的 joint_3 差值为 −0.03536039196550983 rad；原始首错关联仍为 `NO_SINGLE_SLOT_ASSOCIATION`，r1 定位来自真实事件顺序及两项末边界的原公式离线复算。r0 候选2959已生成、未提交。

已落盘的两种原生 target 读回与软件实际提交值逐关节一致；新增直接 q/dq getter 与原 source snapshot 一致。实际位置超前和 q 差分／dq 分离仍存在，**物理根因、独立 PD drive 输出、饱和及子步状态仍 UNKNOWN**。新取得的投影关节受力不能代替独立 drive torque。

本次观测有两处明确缺陷：sidecar 关闭未完成导致8条缓冲记录缺失；owner 标签把真实主线程同边界提交也标成 callback。原 journal 可核对末次提交与主线程提交，但不能恢复未落盘的新增力矩数据。报告保留这些缺口，不将本次观测实现写成完整通过。

App 使用1/1；未重启、预热或补跑。控制数学、0.035条件、驱动、速度、精度、站位、完整运输、目标、模型、挂载与几何 margin 未修改。训练／optimizer更新／checkpoint操作／Git写操作均为0。三首请求完成0/3，N50完成0/50；不宣称C2完成或C3 Ready。

前置结论见 [N20报告](LIFECYCLE_MRTA_S3_C2_N20_JOINT_TRACKING_REVIEWER_AND_PROBE_CLOSEOUT_REPORT.md) 与 [N19报告](LIFECYCLE_MRTA_S3_C2_N19_LONG_RUN_WALL_BUDGET_AND_FIRST_REQUEST_NATIVE_RETEST_REPORT.md)。旧报告、原审阅和大raw均保留。

## 2. 本机 API 与语义核对

启动前仅阅读安装源码／docstring，没有构造App查询API、升级或重装。解释器为 `C:\isaacenvs\isaac45_harl\python.exe`；Isaac Sim / isaacsim-core 4.5.0.0，Physics Tensors extension 106.5.7，Torch 2.5.1+cu121，NumPy 1.26.4，HARL 1.0.0。

下表低层实现位于安装目录 `isaacsim/extsPhysics/omni.physics.tensors/omni/physics/tensors/impl/api.py`；高层解释位于 `isaacsim/exts/isaacsim.core.prims/isaacsim/core/prims/impl/articulation.py`。路径、行号、源码片段及文件hash见辅助证据 `api_inventory.json`。

| 量／实际接口 | 安装实现与来源 | 单位、shape与含义限制 |
|---|---|---|
| `get_dof_position_targets` | api.py:1645；每次调用 backend getter，复用输出buffer | rad，原生(1,6)，按provider的命名索引映射；不是controller last_action。证明读取时的原生目标数组，不能证明所有子步内部消费状态 |
| `get_dof_velocity_targets` | api.py:1674；同样每次backend刷新 | rad/s，(1,6)；与position target分别读取，不能包装成原子快照 |
| `get_dof_positions / get_dof_velocities` | api.py:1379/1408；原生状态getter | rad / rad/s，(1,6)；保留source副本，另标新增getter时点；不据边界dq推断子步轨迹 |
| `get_dof_actuation_forces` | api.py:1703；高层 `get_applied_joint_efforts` 文档对应外部set_joint_efforts输入 | 转动DOF的Nm；不是PD实际输出。当前采到全零，只能说明该外部输入量为零 |
| `get_dof_projected_joint_forces` | api.py:1731；高层 `get_measured_joint_efforts` 调用它，说明为求解器测得／计算的DOF方向关节受力 | 转动DOF的广义力矩Nm，(1,6)；不能分离PD、其他主动作用及求解约束贡献，不能按max force判断饱和 |
| 接触 | 复用原 `capture_contacts` 的force_matrix/net_forces及filter身份 | N；没有新增sensor、碰撞报告配置或接触查询；只覆盖所记录边界及过滤对象 |
| 子步／独立drive输出／饱和标志 | 未找到本轮可直接使用且语义明确的独立读回 | 未author新观测设施；均保持UNKNOWN／未取得 |

原生关节名为joint_1…joint_6，joint_3对应命名向量索引2；每条记录同时保留provider joint_ids。四项新增getter在落盘样本中均为AVAILABLE，shape均(1,6)，不需要额外启用功能。本轮没有新增App.update、world.step、physics tick、render、Camera capture或等待阶段，没有改dt、substeps或solver。

## 3. 接线、身份与记录范围

新增 [只读诊断模块](../../../../../../../../scripts/environments/_cr12_tracking_diagnostic.py)；在 [共同运行时](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) 的现有路径挂接，正式控制／adapter目标提交实现未改。

其余接线位于 `_cr12_demo_spec.py`、`_cr12_layout_b_scenario.py`（选择及预算派生），`_cr12_gui_preparation.py`、`_cr12_integrated_demo_supervision.py`（来源与CPU测试冻结），以及现有两个run入口、两个supervisor入口的selection注册。合计修改9个现有生产文件，新增诊断模块和1个可复用测试文件；没有修改控制数学、原目标setter/getter检查或机器人配置。

| 记录相位 | 实际顺序与数据 |
|---|---|
| A：`SOURCE_AFTER_ORIGINAL_TARGET_READS_BEFORE_FEEDBACK` | 原capture boundary、原source/target检查之后，feedback之前；保存原q/dq、last_committed和已有原生target读回packet |
| `ACTUAL_ARM_TAKEOVER` | 真实接管后保存reference与当前q/dq基线；r1为Physics1025，r0为1060 |
| `PREPARED_NOT_COMMITTED` | 每台prepare成功后、共同几何及任何实际提交之前；committed明确为false；原prepare拒绝仍直接传播 |
| B：`POST_COMMIT_AFTER_ORIGINAL_TARGET_READBACK` | 原两次setter、原position/velocity getter与原检查、session commit全部成功后；复用transaction中的readbacks，无新增target getter |

核心小数组在定位阶段连续记录；较贵的q/dq、外部effort、投影关节受力读取限于各相位接管附近基线及Physics3800–4200。接触仅复用A相位已有packet。每条有robot/task/binding/request ordinal、command/generation、source clock/ref、journal byte anchor、调用时点；新增getter另有before/after clock与调用耗时。顺序调用不是原子快照。

sidecar使用64KiB缓冲，不逐步强制flush；新增观测异常只记诊断并可禁用对应getter，不成为新的执行失败条件。原source、控制、共同几何、提交和关闭异常没有被包入观测异常隔离。原dispatch仍先准备所有候选、共同检查、再逐台提交。

**owner字段限制：**本轮用 `_seq_owner is not None` 区分callback/main，这是错误判别，因为 `same_boundary_owner()` 同样设置 `_seq_owner`。所以sidecar原标签全部为CALLBACK，不得按该字段统计真实线程归属。共同dispatch钩子确实经过两条路径：原journal在Physics4010记录 `context.owner.scope_kind=SAME_BOUNDARY_HANDOFF`，r0/r1提交2951/2986；Physics4017的callback提交为2958/2993。这四项真实transaction的两种target读回均逐关节精确一致。数据原标签未回写。

## 4. 显式观察合同与CPU验证

selection：`layout-b-m3n50-tracking-diagnostic-4320`；observation_window：`controlled_tracking_4320_v1`；保留N20显式三请求目标完成版本。原(r0,t0)、(r1,t29)、(r2,t2)、完整路线、真实初态、Camera／Authority／Resolver／能力配置及N18静态复用不变。

| 项目 | 本轮合同 |
|---|---|
| 业务H／D12／Collector K | 4320／12／360 |
| source上限／三机source行／Physics上限 | 4324／12972／4328，来自原预算的初始化4、drain4；不是猜测实际初始化次数 |
| task／PLAY／owned／cumulative | 27000／27900／28800／28800秒 |
| owner watchdog | 原5秒；不滚动续期，无新增外部强杀定时器 |
| 正常观察结束 | 原C1最后真实完整D12、Reward、Collector之后TIME_LIMIT，保留ownership和pre-reset来源 |
| 执行首错 | 原失败路径立即收尾，partial保留，不继续凑D12 |
| PROBE_GOAL_COMPLETE | 仅原N20三项真实交付／退役且完整D12提交满足时可用；观测Horizon不足三请求时业务complete仍false |

H24708/K2059的原长程版本保留。新window进入scenario identity、contract hash和相关缓存身份。K变化导致Collector分配不同，本轮不用于证明单一因素加速、总内存或硬件性能。r2原运输5880次提交大于观察H，未缩短以凑窗口。

约束净增量：仅增加已授权selection／版本组合和身份一致性接线，新增硬物理失败条件为0。读回差异和可选观测不可用均为诊断信息，不增加IK、Camera、可行性或精度门槛；原正式检查保持。

启动前28项针对性CPU检查通过（新增6项、同轮必要回归22项）；195项当前源码／测试绑定通过AST。6个旧selection的scenario identity、profile和limits与本轮基线逐项相同。真实CLI走到App-owning port之前的mock确认实际消费者取得H4320合同；预冻结direct inputs为235项，installed model/API sources为76项。

CPU覆盖观测开／关同输入控制输出、generation、提交次数；同一adapter的候选／提交关联；可选getter不可用；peer propose失败不得提交；真实reviewer取得完整冻结contract；新Horizon不得满足三请求目标；N20正常封存与旧C1回归。H4320尾槽fixture仅把业务前缀计数置4308、分配一个槽，然后执行12个合成interval，经真实Authority／Reward／Collector／TIME_LIMIT／ACK并保留binding；不声称重跑前359槽或真实物理轨迹。CPU图像、时钟和物理均为合成。

初测的夹具导入屏障、首commit前读取last_committed、尾槽容量等问题已在App之前修正。**这些通过项没有覆盖真实same_boundary_owner的标签语义，以及无owner状态下的诊断close，故未发现上述两处观测缺陷。**退出后增加一次小型CPU源码复现，仅解释诊断关闭缺陷，没有生产修改或额外App。

## 5. 唯一Native执行与实际范围

run group：`logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking`，新 `attempt_01`。2026-11-20 09:44:37启动监督器；wrapper PID37204、Conda launcher38216、supervisor37956、target37976。GUI/DX12/tensor CPU配置沿用冻结入口；从原初态执行，没有导入N19中途状态。

实际监督器命令（完整target子进程命令另存attempt_01/command.json）：

```powershell
D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/supervise_cr12_shared_speed_margin.py --scenario layout-b-m3n50-tracking-diagnostic-4320 --run-group E:\Project\IsaacLab_HARL\logs\scan_assignment\20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5 --attempt 1
```

最终preflight SHA256为 `8ae3bd52d6ca4197ed8556b2ec7b2ab07f47a71e4ef2deac39ac55d9d13231da`。HEAD基线为 `c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`、branch main、index空；沿用原106条dirty/untracked工作树状态，没有用HEAD覆盖。

实际初始化2、业务interval4016、Physics completed4018、pending0、drain0。业务为334个完整D12／Reward／Collector，余8个interval保留；claim/binding=3，completion/receipt/Camera retirement/adapter retirement/reset/terminal ACK全部0。r0/r1定位、r2运输；r2已提交4016/5880次运输目标。H4320未达到，行政Horizon与PROBE_GOAL_COMPLETE均未触发。本轮没有Native验证N20目标完成正常封存分支。

## 6. 目标—q/dq—受力分析

当前sidecar只做一次流式全文分析／同遍hash，49,155,714字节、17,849行。落盘B相位5949条、A相位5948条：两种target的六关节最大绝对差均为0；可取得的875组新增q/dq读数与source逐关节差均为0，读取前后Physics clock未变化。四项getter各875次有效读数，无落盘的不可用项；这些是顺序观察的一致性，不能外推为求解器子步原子性。

| r1 Physics | 上条target−actual q3 (rad) | actual dq3 (rad/s) | q3位置差分速度 (rad/s) | 投影关节受力3 (Nm) |
|---|---:|---:|---:|---:|
| 3800 | −0.015053064 | +0.039822683 | +0.040651558 | −12.525149 |
| 3950 | −0.016418427 | +0.048822008 | +0.044599769 | −12.779039 |
| 3970 | −0.017970920 | +0.114109933 | +0.057363507 | −12.438575 |
| 4000 | −0.028103918 | +0.198038951 | +0.076614614 | −13.468083 |
| 4016 | −0.034726262 | +0.198513657 | +0.066171881 | −13.759355 |
| 4018（原journal局部） | −0.035508782 | +0.198518917 | +0.064973828 | 新观测未落盘，UNKNOWN |

差分使用相邻实际Physics时间，不用墙钟。r1的直接新增q/dq/受力最终落盘到4016，r0到4017；4018 q/dq来自原journal source，不冒称新增getter的4018证据。

Physics4018：previous3=0.4552813470363617，actual3=0.49079012870788574；nominal增量+0.0003650959632143236、feedback项−0.0002167062572000796，candidate−previous=+0.00014838970601421808，candidate−actual=−0.03536039196550983。候选增量减小已有负差，仍触发原0.035条件。只复算两项末边界原proposal，未重跑长轨迹、IK端点求解、commit或物理。

r0不是默认健康基线：Physics4018 q3差分−0.03249406645105433 rad/s，而原生dq3=+0.012696556746959686。其候选最大gap在joint_2（0.02322914017515809 rad），不是joint_3；joint_3候选gap约+0.013524553 rad。r0生成候选2959时r1随后拒绝，真实最后提交停在2958；r1最后提交2993，均为Physics4017。

所有已采外部actuation effort六关节为0；投影关节受力非零。r1 joint_3上述负值并不单独证明PD的方向、输出或是否饱和；joint_2出现更大的投影合力也不能解释为max-force条件失效。没有独立drive torque或直接饱和flag，不把dq接近0.2 rad/s当成饱和证据。

接触数据为r0 219个、r1 218个A相位样本（含各自基线），每样本8个现有body；已存filtered matrix非零项为0。agv净接触力非零，r1观测范数约44.265–99.518N，r0约12.848–74.328N；其他已存body net为0。范围仅限这些边界及现有filter，不能推断全过程无接触或排除子步接触。

## 7. 观测缺口及影响

运行在关闭前保存的诊断summary记录17857行、准备候选5952、提交5951、A相位5951、接管2；sidecar实际17849行，相差8：候选3、提交后2、A相位3。原summary errors/optional_disabled均空，累计调用耗时4.406337901秒；最慢单次观测约8.519ms。它是close之前的计数／耗时，不能写成完整关闭耗时或全过程最终错误数。没有新的全面性能审计。

`TrackingDiagnostic.close()` 调用 `runtime.native_clock()`，该接口需要原sequential owner；收尾时owner已退出，原guard拒绝。新增诊断捕获了此异常，但 `file.close()` 也在同一try之后，因此未执行flush/close；随后fast App关闭使缓冲尾部丢失。小型CPU夹具用真实 `_guard` 和 `native_clock` 复现closed flag=true、实际file.closed=false、错误 `Native operation lacks the current sequential legacy owner`。**Native close异常本身未持久化，以上原因由源码及CPU复现支持，不能称为现场捕获的异常栈。**正式控制首错没有被吞掉。

第一次仅取当前raw末8MiB未找到目标source（关闭记录位于后段）；随后按sidecar byte anchor精确读取1.5MiB与4MiB两段，取得Physics4010、4017、4018的原source／proposal／transaction。末两项已提交target读回再次逐关节匹配。新增力矩的未落盘尾部无法由原journal补回；原末候选身份及原控制输入可核对。没有重写sidecar、关闭summary或旧报告。

owner错误标签、关闭缓冲缺陷均保留在本次冻结实现；运行后未修改生产源或重跑。下一项最小修正应先用已复制clock生成收尾记录、确保文件关闭在finally执行一次，并按真实scope_kind识别main/callback；CPU要覆盖真实same_boundary_owner及无owner失败收尾。它们是诊断可靠性修正，不是新的物理门控或控制调参。

## 8. 正式独立审阅与分层关闭

唯一正式完整raw审阅的原始结果：**verified=true、complete=false、errors=[]、review_scope=CONTROLLED_FIRST_REQUESTS_PROBE**。raw_decodes=raw_decodes_this_call=decode_passes=1；813549行、4,072,526,927字节，reviewer给出的SHA256为 `cc121bcabf2ffc8c077f8df097aaa9840e9c23b7c3e5ad0406093d31856b199e`，未额外全文hash。

handoff子审阅verified=true、complete=false、errors=[]；4018条active_scope_budget均消费，administrative_budget_cross_bound和wait_policy_cross_bound均true，4018次选择原5秒watchdog。早期实际wait记录的PLAY为27900秒、三机首请求task为27000秒；**N20冻结合同／wall修复在本次真实完整记录中生效**，没有N19旧PLAY算术错误。Native只覆盖各机ordinal1，不外推后续多ordinal运行。N19当时false/false结果不改写。

独立层级RAW_PREFIX、SCENE、CAMERA_INITIALIZATION、D12、REWARD_COLLECTOR为PASS；INDEPENDENT_SEMANTICS为PREFIX_ONLY，RUNTIME为FAILED，TERMINAL未观察，FIRST_REQUEST_EXECUTION、FINITE_PROBE_GOAL未建立，N50_EPISODE为INCOMPLETE。verified确认有限失败前缀证据可审阅，不代表三请求、N50或诊断sidecar缺陷已解决。

| 关闭层级 | 本次实际证据 |
|---|---|
| timeline.stop调用／返回 | 均观察到；monotonic=160276.578 |
| STOPPED | 观察到160286.953，晚于App.close调用；不能回填更早的清理资格 |
| Camera release | 未尝试；NOT_EXECUTED_CONTEXT_NOT_ELIGIBLE，清理时STOPPED及原回调上下文尚未成立 |
| 显式source exit／private cleanup | NOT_EXECUTED，资格不足 |
| 原source STOPPED回调cleanup | 后到记录source_STOPPED_cleanup=1，entry source_cleanup=OBSERVED；与上行分开 |
| App.close调用／返回 | 调用160285.859；返回NOT_OBSERVED |
| target／supervisor退出 | target exit0，supervisor exit1；entry仍M2N4_INTEGRATED_DEMO_PREFIX_ONLY，supervisor为BOUNDED_ATTEMPT_CLOSED、passed=false |
| 强杀／超时／残留 | forced=false、timed_out=false、all_owned_processes_exited=true、remaining_owned_pids=[] |
| 资源层级 | supervisor resource_closeout_pass=true只确认其拥有进程范围；独立语义RESOURCE_CLOSEOUT仍NOT_ESTABLISHED，不能替代Camera／SDK释放证据 |
| Physical Stop | STOP_UNCONFIRMED |

owned实际4067.562秒，目标范围结束于2026-11-20 10:52:29.419；原postprocess独立审阅另1913.735秒，不属于Native请求wall，不作单因素速度比较。Native静态复用42110次查询／42109命中／1构造、OBJ解析1；reviewer独立上下文18153／18152／1、OBJ解析3，各自保留当前状态验证。

## 9. 已确认、未排除与下一步

- 已确认：代表边界和末次提交的position/velocity target读回对应软件真实提交；原命名六关节映射未见错配；观测A/B时点的q/dq副本一致；原joint_3拒绝复现，候选未将已有负差向负方向扩大。
- 在已观察边界可排除：把controller缓存误当本轮目标读回、已观察目标数组与提交值不同、用r0的全关节最大gap冒充joint_3。仍不能排除未观察子步内的目标／内部drive状态变化。
- 仍无法区分：位置积分／投影、速度状态与求解约束、独立drive贡献及子步接触各自的作用；q差分与dq不等尚未获得确定物理解释。受力符号和配置上限均不足以补成根因。
- 下一步建议：先处理上节两个最小观测缺陷；再优先用现有原生边界的link角速度、q/dq与Jacobian做定点离线一致性核对，确定是否需要额外子步证据。没有证据支持本轮调增益、放宽0.035、改目标或新增可行性硬门槛。任何下一次App另行授权。

本轮结束后停止等待GPT审阅，不自动进入C3。

## 10. 辅助证据与保留检查

以下运行材料为本机路径，logs目录保持既有ignore状态，没有批量入Git。

| 用途 | 材料 |
|---|---|
| API定义、语义及安装源码hash | [api_inventory.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/repro/api_inventory.json) |
| CPU结果及当前来源绑定 | [cpu_observation.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/repro/cpu_observation.json)、[新增测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_tracking_diagnostic.py) |
| 最终冻结／完整实际target命令 | [preflight.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/attempt_01/preflight.json)、[command.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/attempt_01/command.json) |
| 一次sidecar分析及原标签统计 | [tracking_analysis.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/repro/tracking_analysis.json) |
| 缺失8条、错误owner解释与关闭CPU复现 | [observation_limits.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/repro/observation_limits.json) |
| 当前原journal精确窗口与原公式复算 | [targeted_boundary.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/repro/targeted_boundary.json)、[failure_explanation.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/repro/failure_explanation.json) |
| 正式独立审阅和关闭摘要 | [原始独立审阅](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/attempt_01/m2_independent_review.json)、[native_evidence.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/repro/native_evidence.json)、[closeout_evidence.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/repro/closeout_evidence.json) |
| 最终源码／历史保留／导航／Git检查 | [delivery_checks.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/repro/delivery_checks.json) |

本轮没有读回N19/N20大raw或重跑其完整审阅，也未对当前大raw另作全文hash。当前raw仅监督器一次正式完整审阅；额外读取为有限进度尾部、早期3条wait（11,489,631字节）、一次末8MiB尝试、两个按anchor定位的小窗口。sidecar全文分析／hash各1遍，启动和晚窗仅有小范围可用性检查。没有截图、render产物或图片归档变更。

交付检查覆盖当前冻结source/config/model/asset hash、定向AST与报告链接、git diff --check、N19/N20共645项文件的size/mtime及两份旧主报告hash、导航旧正文完整保留。未额外全文hash历史大raw。最终结果见delivery_checks；HEAD/branch/index未写入。报告与导航为本轮新增说明，历史正文保持原样。
