# 共享任务评估：指标、数据合同与 CPU 证据

本文件供本轮主报告引用。所有新增代码只在本轮 repro，未改 production/Q/profile，未调用 App/native/Camera/control/model。原正式业务 CPU 数据只读 `business_cpu_04.json` 的小型投影；没有读取任何历史 raw。

## 当前组件可以复用什么

| 当前源码定位 | 已有能力 | 本轮处理 |
|---|---|---|
| `scripts/environments/_cr12_event_policy_bridge.py:255`，`metrics()` | valid_decisions、multiple_task_decisions、no_claim、task_proposals、forced_rows 按机器人计数，并保存 terminal history | 沿用这些字段含义；从当前正式决策投影取 decision-valid/forced，而不把每个 physics tick 或持续 assignment 当新策略样本。未加载 actors。 |
| `scripts/environments/_cr12_multi_robot_business_review.py:298–326` | authority receipt 严格递增消费，逐 binding 交付与原 outcome、capture custody 对应 | 保留既有独立复核职责。完成数取 authority 的不同 task C；同一 receipt id 可以有多个 binding delivery，不按 receipt 不同编号数代替 C。新指标不成为第二 authority。 |
| `assignment_lifecycle_diagnostics.py:1–5,54–72` | 明确 passive/proxy 诊断：attempt/release/conflict 等 proxy 事件 | 可沿用日志字段组织，但 `release_proxy`、`exact_claim_conflict_proxy` 不能当实际 release 或 resolver 仲裁事实，也不把其中 hypothetical winner 当真实 effective。 |
| `scripts/environments/evaluate_assignment_methods.py:44,3984,4044,4854,6762` | 旧扫描环境统一 evaluator；coverage_auc 每步累加 coverage 再除 episode length；每机完成是覆盖增量的 fractional credit | 顶层导入 AppLauncher，本轮不导入该脚本。其 coverage/step 均值与分摊归属不等于当前 authority C 的共同时间积分，因此仅复用已有字段/统计分层思路，新增窄 repro reducer。旧流程不回写。 |

当前输入已经有 authority 归属、固定 task identity、共同 source clock、phase、逐请求 receipt。缺口主要是统一评估元数据和若干明确的起止投影，不需要另建任务状态机或通用实验平台。

## 指标定义

令固定任务集合 `T={0,1,2,3}`，`C_unique` 为已观察到原 authority 返回 C 的不同 task 集合。business 原点 `t0` 是首个获准业务区间的共同 source 时刻；本轮软件子例源原点 c2。initial claim 可以先在 c1 发生，保留其负的相对 business timestamp，不将它伪移到 t0；ownership 的业务时间积分从 max(claim_time,t0) 开始。

| 指标 | 公式/算法 | 事件来源 | 单位 | 缺失或失败处理 |
|---|---|---|---|---|
| 唯一任务完成率 | `len(C_unique)/4` | 原 authority result 的 completed_tasks/completion_signals 与 exact binding | 比例 | 只有未确认的 C 摘要且无 authority 引用时另列 UNKNOWN，不计作已确认 C；重复 C 去重但记一致性错误。 |
| 完整 episode 成功 | 四 C＋四逐 binding delivery＋四 artifact＋两类退役各四＋唯一 ACK＋原失败/资源结果均满足 | authority、custody/保存、退役、terminal、supervisor 分层 | bool/null | 算法/执行/工程/行政/资源分别保存；C4 不抹掉资源失败。仅投影部分事件时 full-episode verdict=null，而非判 producer 失败。 |
| 团队 makespan / time-to-all | 最后不同 task 的有效 C 时刻减 t0，只计团队一次 | 共同 business clock 的 authority C | s | 未 C4 为 null/right-censored，同时保留观测时长和完成前缀；不能填0或仅选成功样本。 |
| 最后 C / delivery / retire / terminal | 各自最后一条真实事件时刻，分别保存 | 原完成、receipt、两退役、ACK | business s | 不把 ACK、日志 fsync 或进程关闭时长并入最后 C 的 makespan。缺事件为 null。 |
| 完成曲线 | `C(t)=#{task:C_time<=t}/4` | task C 的共同时间 | 比例 | 同块多 C 在同一时刻一次跳变；重复 receipt id 不重复跳变。RGBA 任务完成率不叫表面覆盖率。 |
| 固定 H 的 normalized AUC | `sum_task max(0,H-C_time)/ (4H)`，仅对 H 内 C | 同上；H 在方法结果前固定 | 无量纲 | 观测到 H 时直接计算；已确认 C4 可按明确的吸收统计约定补 C=1 到 H，不声称额外 physics。未完成且未观测到 H 则 null，不补0，不填未来成功。 |
| 已观察前缀积分 | `integral_0^Tobs C(t)dt`；可另除 Tobs | 实际观测终点＋C | s / 无量纲 | 这是前缀统计，不冒充固定 H 可比得分；Tobs未建立或为0时 normalized前缀为null。 |
| policy 欧氏代价 | 只对 decision-valid 中新 effective task，取该窗口当前 cost_row_m 对应值 | 当前真实/显式NOMINAL Scanner→固定WORLD goal cost；原resolver effective | m | forced continuation不重复加成本；不是可行导航路径长度；不可把指标成本改写成准入条件。 |
| planned 路线长度/时长 | 原 planner 输出分别相加并按 robot/request 保存 | route plan/target输入身份 | m、s 分列 | 不把 m、rad、s 无权重混加；未来如加权必须独立公开权重和单位。 |
| actual AGV 里程/yaw | 连续同机器人 source 的 link-origin WORLD 3D位置增量范数之和；最短wrapped yaw增量绝对值之和 | 相邻 actual source packet、明确phase | m、rad 分列 | 缺任何相邻 source 则全程实际量UNKNOWN；仍保存已观察相邻段小计。不能用终点直线或计划长度填缺口。 |
| MOVE与idle微动 | 上述增量按当前前一→后一真实 interval 的phase分组 | 实际 source＋明确interval phase | m、rad | IDLE/HOLD驻留变化独立保存，不算有效任务进展；没有source不默认0。 |
| 决策窗口/行数 | `decision_valid` 的窗口/行计数，另列forced continuation和forced NO-OP | 正式window/decision bundle | 次、行 | 不以所有 raw动作/所有physics tick作决策分母。 |
| 有候选 NO_CLAIM | 仅 decision-valid 且 task mask 至少一项合法，而 decoded proposal=-1 | 原task mask/decoded proposal | 行 | 无候选或forced行不混入；NO_CLAIM不是执行失败自动判据。 |
| raw冲突 / 仲裁 / effective冲突 | 合法决策行 raw重复task的pair数；原resolver拒绝raw行数；effective重复task pair数 | 原raw/decoded、winner/interpretation、effective | 次/对/行 | nearest批内去重不意味着场景无共享；forced rows不是新raw提案。effective冲突单独作一致性错误。 |
| claim/持续占有 | 实际新binding数；各claim到C/release/观测终点的业务时间积分 | 原claim、authority C/release、当前持有记录 | 次、robot·s | 占有时间是工作状态诊断，不是团队makespan；没有正常release事实不从完成推导release。 |
| release/reassign | 只数带authority引用的真实release和其后claim；与正常C后下一任务分开 | 原release及其后binding | 次 | 无事件只表示本观测前缀未出现；不宣称能力已验证，不从proxy取消/新任务推导失败重分配。 |
| 分工与phase时间 | 每机C归属数；不重叠的MOVE/POSITION/HOLD/CAPTURE_WAIT/OFF_WAIT/IDLE interval时长 | 原归属与phase边界 | 任务数、s | 不以命令/getter数量或busy时长作有效工作量；2/2不自动优于1/3。 |
| 一致性 | 无当前claim写入、重复C、重复/缺失D12、错binding/receipt/artifact、重复ACK等逐项 | 原证据引用；独立review仍保留 | bool＋具体错误 | 已发生且有authority证明的C副作用保留；审计错误不静默rollback或补C。 |
| 计算与工程成本 | provider调用的perf_counter_ns差为wall；process_time_ns差为进程CPU；thread_time_ns差为调用线程CPU；PLAY/owned/log bytes/review墙钟和RSS分别记录 | solver调用、原监督、journal、incremental reviewer | 各自s、B | process CPU含测量窗口内全进程工作，不是solver独占归因；thread CPU不含其他worker。三钟不能互换或加进simulation makespan。缺测量UNKNOWN，短调用测得0可来自钟分辨率。 |

实际归约器为 `metrics_prototype.py::reduce_trace`；它消费事实投影，不创建/重放 authority事务，也不修改domain。`metric_schema.json` 为候选合同，不宣称已被生产入口接受。全程numerical reviewer、原source/控制/几何和资源验证仍保留。

phase映射应显式固定：ROUTE/TRANSPORT_JOINT_HOLD对应MOVE，ARM_POSITIONING对应POSITION，HOLD_CAPTURE对应CAPTURE_WAIT，HOLD_OFF对应OFF_WAIT，COMPLETION_BLOCK_HOLD对应HOLD，IDLE_JOINT_HOLD对应IDLE；首次OBSERVE另列到站观察。一个共同interval只有一个主phase，不同时把“保持控制＋采集等待”两次加入总工作时长。没有决策、route或phase投影时，相应成本/时长为null，不以空输入得出的数值0冒充已观察零代价或零耗时。

## 结果与未来计时字段

根身份至少保存 scenario id/hash、固定goal/pair identity、method及provider版本、solver_seed与instance_seed分开、源码版本、初态source引用及证据等级。task记录保留 robot/task/claim/capture/goal、原authority receipt、逐请求数据/metadata引用。终止维度保存 algorithm/execution failure、engineering startup failure、行政wall/horizon中断、resource状态与PHYSICAL_STOP，不用一个总PASS覆盖所有层。

新捕获/OFF/position/request/tail起止投影必须在原代码合法事件入口采集现有monotonic钟、outer counter、common source step/time、event序号及exact raw引用。关键键为(run_instance,episode_generation,robot,task,claim,capture,scope)。仅匹配起止才输出 `wall=end.monotonic-start.monotonic` 与 `outer_delta=end.outer-start.outer`；source tick另列。缺一端或时钟域不明则null＋reason。记录不得触发新的Camera/native查询，不延迟C来补计时。

原App2未保留capture/OFF局部wall与post-position outer精确总量仍UNKNOWN；本轮无回溯补写，也不改变其已接受结论。

## 小trace CPU 验证

完整指标手算集 `metrics_cpu_04.json`：**15 methods / 4 subtests PASS**，当时source SHA256 `87b504393072c881b9b165025d8a800c4074c607a7074f0a6cc433f76b95df16`。该极短子例的内部monotonic差为0.000s（本机计时分辨率下，不当性能测量）；工具命令经过2.066s，包含Conda启动，二者不混。01为13/4、02和03各15/4的PASS，保留各自文件与source hash，**不累加重叠方法数**。02加入正式软件小trace投影，03绑定当时business_cpu_04并明确pre-business claim时间及未确认release/C的处理，04补决策/route/phase缺投影返回null的直接断言；没有CPU FAIL。

随后root发现business旧 `solver_cpu_ns` 实由perf_counter取得。当前 **`metrics_cpu_05.json` 为2个针对性方法PASS（0.0042513s wall），不是15方法重跑**；source SHA256 `7653786d1e916d76ac6ddcf09c8ad43531c69c077cafb24f005be6f86edf12ae`。变更限定三钟命名/透传及当前business_cpu_06绑定、固定H缺失处理的直接验证，原归约算法未更换。旧04从未读取solver_cpu_ns，它的C/AUC结果不受误名影响。新 `solver_clock_costs()` 只读取分别命名的wall/process/thread字段；只有旧误名字段时返回各钟null并标legacy，不能据名字将wall提升为CPU。当前测试runner自身也明确perf_counter wall和process CPU。各版App/native/model/历史raw均0。

当前05只读核对 `budget_plan_02.json`：`H_eval=12696*h_dt=105.8000055179s`，其中budget顶层`H`是物理dt而非评价时域，主报告需明确符号区别。固定H完整观测但仅C2时，AUC_H可计算、time-to-all仍right-censored；行政wall在H之前耗尽时AUC_H=null；已C4才按明确统计约定延长C=1。route的m/rad与s分列；预算的team取两链max，原PLAY/新owned/review的wall估计另列，不把solver钟或各机器人时长加到makespan。新时域是DESIGN_PROPOSAL，不是本轮真实运行时长。

| 独立手算/正式来源 | 输入与手算 oracle | 实际检查 |
|---|---|---|
| 同块双 C | t=2时2项，t=6时2项，H=10：面积`.5*(6-2)+1*(10-6)=6`，AUC=.6 | task4、不同receipt编号仅2、四请求同像素仍4artifact；makespan6，ACK6.1另列。 |
| 单 C 后 peer 持续 | C时刻2/4/6/7，H10：AUC `(8+6+4+3)/40=.525` | 3个decision-valid rows、1forced continuation；forced行不追加policy cost。 |
| 提前成功 | 实际观测到6.1，C4于6，H10 | AUC仍.6；3.9s尾部显式统计扩展，observed保持6.1。 |
| 部分失败/行政中断 | t2两项C，观测到4 | 完成率.5；observed area1s、前缀AUC.25；AUC_H和time-to-all均null，right-censored。四种原因分别保留。 |
| 启动失败 | 业务原点未建立，observed=null | time-to-all/观测积分均null，不填零时长成功。 |
| 已完整观测H但只完成一半 | t2两项C，H=observed=10 | AUC=.5*(10-2)/10=.4，任务未全完仍censored makespan。 |
| 重复事件/重复C | 同event id重放 vs新event id重复同task C | 前者单独replay计数且不重复积分；后者C仍4但一致性失败，不伪造第5完成。 |
| 资源失败 | 同四C/四数据完整链，resource=FAIL | C与makespan6保留，full episode success=false，PLAY/owned/review分列。 |
| 实际折线与idle | (0,0)→(1,0)→(1,1)→(1.1,1)，最后段IDLE | actual2.1m、MOVE2m、IDLE.1m、yaw.21rad；plan1m和终点直线均不同；idle无C进展。 |
| 缺source/wall | step0→2跳过1；OFF只有结束记录 | actual全程量UNKNOWN、wall/outer=null，不用端点2m或30tick填补。 |
| 显式wall/outer与tick不同 | source100→130，outer10→43，monotonic10→12.7 | wall2.7s、outer33、source差30，三者不混。 |
| raw冲突/NO_CLAIM | 两valid行同raw task0，resolver只给一台；下一窗口一forced、一合法NO_CLAIM | raw conflict1、resolver拒绝1、effective冲突0、NO_CLAIM1。 |
| 非法写和缺块 | 当前claim已结束后写；D12从2→14再26→38 | 独立报错且不删除已确认四C；不补interval/release/reassign。 |
| C缺authority引用 | 有claim但仅未确认C声称 | UNKNOWN_C计1，不进完成集合；原claim占有保留到观察截止。 |
| 正式软件小trace投影 | 当前05绑定 `business_cpu_06.json`；从真实authority outcome逐task核对completion_signals/receipt，不新造C | C时刻.1/.2/.3/.3；per-robot[1,3]，4delivery/3不同receipt，3D12、4valid rows/2forced；H=.5时手算AUC=.55。 |
| 新三钟与预定H | 手算两调用wall10+20ms、process4+6ms、thread2+3ms；预定H=105.8000055179 | 三成本分别.03/.01/.005s；旧误名不转CPU。未到H行政中断AUC null；已观测H的C2为`.5*(H-2)/H`；提前C4为`(H-4)/H`，均非新物理性能结果。 |

正式软件投影行是 **CPU_CANONICAL authority/receipt + SYNTHETIC physical/time/Camera**：3块/0.3s是受控软件接线子例，**不是主场景真实/名义物理makespan，也不是方法性能分数**。投影有明确scope：只含claim/decision/D12/C/receipt；没有给它伪造saved PNG、native局部duration或资源关闭，full-episode/lifecycle verdict为null。该子例原终态、两类退役等完整正式软件检查仍由 `business_cpu_06.json` 自己记录，本指标子集不重判或擦除它们。

本轮实际命令（固定环境，无App）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/metrics_prototype.py 04
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261030_cr12_shared_task_evaluation_plan/repro/metrics_prototype.py 05 MetricsChecks.test_saved_canonical_uneven_authority_trace_projection MetricsChecks.test_solver_clock_separation_and_fixed_budget_horizon
```

## 公平比较与边界

同一scenario/hash、pair资格、当前合法mask、可观察状态、原resolver/authority、执行保护、共同H与失败/资源口径共享。solver seed不等于instance seed；同一个确定性实例的多次工程恢复不当独立样本，不能只留成功或最优重试。主场景/几何筛查是开发输入核对，不按某方法得分不断调整场景。当前CPU trace不提供任何学习效果、负载均衡更优或失败release/reassign证据。

未来proposal策略比较只替换原合法决策窗口的provider，不能据此证明lifecycle方法本身贡献。若另行做lifecycle消融，应在公开可执行的合同中改变该层决策/状态机制，仍保留底层identity、原物理/Camera保护、唯一claim/authority和相同完成定义；本轮不实现消融、不移除保护、不注入失效。
