# CR12 运输准备契约设计与失败记录修复

日期：2026-10-11，本机 Asia/Shanghai。本轮结果待 GPT/用户审阅；不自行声明 REVIEW PASS。

## 1. 结论、接受范围与实际改动

**推荐保留原六轴零参考、CommandIntegrator、PD及±0.1°运输门，增加 claim 后、底盘静止的有界准备与实测 READY 资格。** 唯一准备外包络候选为零参考±0.5°；它已通过现有纯 CPU 保守几何计算，但控制是否能够在其中回到并连续保持原±0.1°仍需真实验证。没有发现足以支持直接修改反馈公式的接口接线错误，本轮不修改生产物理行为。

| 层次 | 本轮分类 | 实际范围 |
|---|---|---|
| A. Failure-recording fix | **CPU PASS：12方法 / 8子例** | 仅记录代码及针对性测试；不修改authority或物理执行，未做新runtime验证 |
| B. Transport contract | **CONDITIONAL** | 单一、可实施、可否定的候选；几何成立不等于动力学成立，尚未冻结生产契约 |
| C. Actual readiness/hold | **NOT RUN** | 没有 App、准备动作、C0/C1或真实保持 |
| D. Native移动/完整扫描 | **仍未完成** | pose-only速度一致性独立未决，未被准备设计代验 |

用户已接受上一轮 C0 有效物理前缀及限定诊断结论：原 warm2 后独立 t0、11业务tick；初始化后 root pose/velocity/额外joint-state写入均0；joint_5 tick11为 **0.101328304266° > 0.1°**，原安全停止立即生效。它证明当前静止起步配置也会越过旧包络，不能推出之后收敛、发散或稳态值，不能指定重力/PD/初始化或root setter为唯一原因。

旧 `result.json`、原 raw、S=INCOMPLETE、监督exit1、运输FAIL、120tick未完成及原移动资格未完成全部保留。H0/C0共同11tick接近与H0独立初态不完整并存。Phase B CLOSED、固定CR12执行、L1/L2和L3核心事务的接受范围不重验；L3原PARTIAL/exit1不回写。

工作目录 `E:\Project\IsaacLab_HARL`，branch `main`，HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`；初始index为空，工作区已有大量执行/学习/录像相关修改与untracked，均保留。解释器实测 `C:\isaacenvs\isaac45_harl\python.exe`。仅按既有清单建立本轮保护基线：219直接输入、29资产、23 installed 源码、81历史证据；相对04冻结的旧差异仅两份已授权导航。

缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator`，`E=scripts/environments`，`Q=source/isaaclab_tasks/test`，`L=logs/scan_assignment/20261010_cr12_native_root_move_scan`，`R=logs/scan_assignment/20261011_cr12_transport_readiness/repro`。本轮只新增R，不创建空runtime attempt目录。

本轮实际改动范围如下；与第8节的未来计划分开。

| 文件 | 本轮实际改动 |
|---|---|
| `E/run_cr12_transport_hold.py` | 仅失败/完成诊断保存路径：先持久化physical，再隔离optional查询；异常分支传入原primary |
| `E/_cr12_transport_recording.py`（新增） | 小型记录helper：受控缓存复制、时刻/缺失标签、单调保存、strict JSON预检及secondary去重；无物理或authority操作 |
| `Q/test_cr12_transport_failure_recording.py`（新增） | 调用实际preserve入口与Recorder的定向CPU测试 |
| 本主报告、`TASK_PROGRESS.md`、`REPORT_INDEX.md` | 本轮结果与限定接受状态；导航仅局部新增/替换，旧正文保留 |
| `R/`（新增） | 直接保护基线、入口/导航修改前字节副本、独立CPU原型/几何/预算、测试输出和收口审计 |

`logs/`为忽略的本机证据目录，报告链接供当前工作区审阅，不能假定Git提交会携带这些证据。原生产控制、29资产、installed源码、真实user.config和历史账本不改；本轮未stage/commit。

## 2. 控制接口适配：源码事实与证据层级

`E/_cr12_pose_control.py:522–538` 的 `CommandIntegrator.propose` 把第三参数校验为 **absolute q_IK**。其行为是：先核actual q/dq、q_IK硬限与初始trust，再算 `delta=q_IK-q_actual`，用 `q_previous + 2*dt*delta` 形成候选，量化float32并复核，最后用相邻已提交命令差计算dq_cmd。它不是直接把q_IK作为drive target，也不是把q_IK当增量相加。`commit:540–549` 仅在目标实际提交并逐项核验后推进previous/generation。

Scanner路径在 `E/_cr12_scan_executor.py:626–648::prepare_tick` 内按当前实际Scanner、局部参考和native Jacobian调用DLS。`source/isaaclab/isaaclab/controllers/differential_ik.py:174` 实际返回 `q_actual + Δq_DLS`（DLS式见227–236），是当步绝对形式的局部解，并非已求出的完整目标IK终点；integrator在Scanner路径累积的是当步DLS residual。运输分支把固定 `transport_q=0` 作为同一个接口的绝对参考。二者类型语义合法，但Scanner每步更新局部IK解，运输每步朝固定关节参考积分纠偏，任务适配目标不同。公式按源码计算正确不能证明0.1°保持能力。

| 量 | 本轮含义与不可混淆项 |
|---|---|
| q_transport | 预声明、冻结的六轴零关节参考；不随actual漂移，不是Scanner世界目标 |
| q_cmd / dq_cmd | 实际提交的位置/速度targets；允许原反馈生成非零值，不强制等于参考或actual |
| native q / dq | post-physics独立getter所得实际状态；与缓存、目标值分开，需时钟一致 |
| integrator previous | 上一次已提交float32 q_cmd；不是上一actual q或新的运输中心 |
| initial_q / trust_anchor_q | 原初始关节锚点；本次零锚点不等于trust半径0 |
| 约5° trust | 原命令/实际相对初始锚点的控制保护域；没有被证明是可运输几何包络 |
| ±0.1°运输误差 | actual q相对固定零参考的关节邻域，参与几何扫掠；不是Scanner定位精度 |
| Scanner目标误差 | 世界Scanner位姿相对不可变任务目标的误差；到位、稳定、fresh/OFF条件不随运输设计放宽 |

| 事项 | 已证源码事实 | 已有runtime支持 | 本次推断 | 仍需验证 |
|---|---|---|---|---|
| 运输接口 | constant0输入absolute q_IK；原propose→targets→commit复用 | C0已有11tick实际命令/读回；先前公式复核已接受，本轮不重算 | 未发现绝对/相对接线错误，无依据先改控制器 | 原反馈能否在准备窗口内建立窄邻域保持 |
| 进入状态 | warm2在joint q/dq写入之前；不另settle；初始t0可零 | C0 t0为零但tick11越界 | t0零不足以READY，需要多步独立实测资格 | 准备时长、峰值、持续窗口能否满足候选 |
| 已接受保持组件 | Scanner收尾及shared setup具有连续稳定窗口；固定状态/目标与当前运输不同 | 只承接其已接受范围，不新验收9月驱动 | 可复用稳定窗口结构，不直接搬用其资格结论 | 运输专用q/速度窗口与全程tracking |
| 几何范围 | 原whole-q-box/杠杆界、禁pair、contact/base误差余量 | 不是动力学证据 | ±0.5°静止外盒可作为一个候选安全前提 | 实际运动留在盒内、步间行为和原接触/几何守卫 |
| root移动 | 原pose-only route有native/FD/frame门 | H0仅11tick前缀，未完成机制资格 | 准备成功也不能解答速度接口问题 | 之后另行短而有区分能力的机制验证 |

不使用世界Scanner `idle_hold` 抵消底盘运动。原固定保持逻辑的可用部分是限幅、提交核验与稳定窗口组织；其世界目标、阈值资格及稳态结论不直接转为运输证明。

## 3. A：失败记录调用链与修复规则

旧调用链为 Host 单次真实physics→post-physics运输门异常→Host/control保存mobile/raw→coordinator poison→entry异常分支 `preserve_diagnostic`。旧函数先产生局部diagnostic，再在lifecycle字典构造中查询 `capture_pending_terminal_artifacts()`，该受保护查询抛错，后面的result.update没有执行。于是transport_diagnostic仍为t0，mobile/native/raw已到tick11，pose_summary的final_q/dq仍是tick10最后成功快照。

原外层 `Recorder.fail` 才负责登记 `failures[]`、FAILED和work_failed；修复不在中间再次登记同一primary。poison保护、current/terminal接口、owner、receipt和任务状态均不改。

新增 `diagnostic_recording_version=2`，兼容保留旧manifest/计数及摘要字段，并扩展`physical_evidence`、`last_observed_physics_tick`、`primary_failure`和optional来源。入口先缓存原primary与FAILED，复用原Host/mobile保存，再对这两份缓存作tick/native-clock单调保护；随后只从已保存mobile/native、t0、Host计数、control/session缓存及既有raw构造physical。**不再调用会混入Camera.summary的原control.diagnostic_summary**。

`commit_physical`先严格序列化候选并复制，再调用真实Recorder.save；该次保存完成后才依次尝试cached lifecycle、pending terminal、Camera、初态对比及成功边界的current publication。poisoned pending查询失败会产生独立secondary及UNKNOWN/null，已落盘的tick11物理摘要不受阻断；失败分支不调用current authority，不用旧publication代替它。正常完成仍保留原terminal0/ACKfalse语义，但明确来源为成功有界循环禁止terminal receipt并完成合法pending查询，而非把失败缺项默认成0。

t0单独保留；last-good来自fully_guarded raw，last-observed来自实际业务计数，并记录native/raw各自可用性、clock/tick及stale。仅有root snapshot clock不能冒充完整native sample。相同/更早失败保存不能覆盖已存较晚失败；`transport_primary_failure`只保留首错，原外层`failures[]`仍只由Recorder.fail登记，重复secondary按phase/type/message去重。

序列化预检失败不先截断已有文件；磁盘写失败只能在内存保留primary、physical和`transport_recording_incomplete`/`durable_output=UNKNOWN`。不保证底层部分写入失败后的result文件完整，也不开发通用原子事务。旧raw保持；原监督器未修改，新记录与未来监督的实际运行兼容性仍须另验。

记录规则必须同时保留以下语义，不能压成一个模糊的final：

| 字段层次 | C0数据驱动CPU示例 | 来源/限制 |
|---|---|---|
| initial_snapshot | business0，native clock2 | 原t0复制；native与command缓存来源标签保留 |
| last_fully_guarded_tick | 10 | 所有原guard完成的最后tick；旧pose_summary.final字段不无说明替换 |
| last_observed_physics_tick | 11 | 已发生的业务physics；不能因事务失败改成10或0 |
| last native sample | native clock13对应业务11；stale负例仍保留原clock | 只用已有native snapshot/raw，不在失败后补getter |
| partial_block_ticks | 11，普通完整transition0 | 真实未完成D12块，不补一步凑事务 |
| pending terminal / terminal / ACK | 不可合法查询时null/UNKNOWN及原因 | 不用空列表、0、False补造失败终态，不用admitted历史快照冒充current |
| 原始输出完整性 | 查询/序列化/磁盘失败分别记录 | raw不改；不保证进程崩溃或磁盘失效仍能完整保存 |

非有限诊断数值不替换成0：单独保留路径和值类型标签，合法数值位置为null，并明确numeric evidence无效。strict JSON与写入失败不能让primary变成普通成功。对已存在更晚的物理摘要，重复保存、cleanup和secondary不能退回t0或旧成功态。

## 4. A：针对性CPU验证与实际输出形态

最终 `R/cpu_recording_03/summary.json`：**12方法/8子例PASS，0失败/错误/跳过**，实际用时1.110秒。真实`preserve_diagnostic`、原`preserve_mobile_failure`及原`Recorder.save`被调用；Host/control/query collaborators由CPU doubles提供，comparison helper仅stub，不重新做历史H0资格。4个相关Python文件AST检查通过；13份直接源码和4份A04输入在测试前后hash相同；未导入Torch。

| 场景 | 直接断言与结果 |
|---|---|
| 正常完成查询 | 合成120摘要和一条合成末行验证原window-complete/current-read/terminal0语义；没有执行120步 |
| 原tick11 + poisoned pending | pending fault回调先从磁盘读到tick11/primary；随后抛错仍保留physical与null pending/ACK，current未读 |
| 初态/最后成功/末观察 | clock2/tick0、clock12/tick10、clock13/tick11分别保留；原pose_summary不改 |
| Camera/domain/control未构造 | physical仍能提交；缺失query/counter为null/UNKNOWN；无native与Camera时不补0 |
| native过期、native缺失但有snapshot clock | 原clock12/tick10显式stale；没有完整sample时其clock/tick/freshness为null，另存snapshot clock来源 |
| raw早于已观察tick | raw10与native11分开标available/tick/stale，evidence_complete=false |
| 重复/较旧保存 | 保留tick11、原t0与mobile/Host较晚缓存；primary不追加，secondary不重复 |
| 非finite/不支持的JSON对象/写盘失败 | 非finite变null并列invalid路径；strict序列化拒绝保留此前文件；注入写盘失败明确durable UNKNOWN，primary/raw不改，optional未继续 |
| 实际geometry_guard分类 | 记录为OTHER_PHYSICAL_GUARD，未改原守卫执行 |
| 副作用与authority | fake对象禁止step/reset/render/setter/Camera控制/clear-poison/ACK，检查均未调用；poison保持，failures[]原primary计数不变 |

首轮 `cpu_recording_01` 的1个失败是stale fixture未清掉已存clock13，单调保护正确拒绝用clock12回退；仅修夹具后 `02` 为9/8 PASS。独立源码审阅发现完整native缺失与snapshot clock混用、geometry_guard标签两点，再作小范围记录修正并补raw来源，最终 `03` 为12/8 PASS。01/02原输出保留，不将它们重复相加为更多独立测试。

展示文件 `03/actual_attempt04_cpu_recording.json` 显式列出fixture provenance：t0、raw和已序列化native/Host计数来自04副本；fake integrator generation=11、retained binding、query ports及poison异常为合成输入。原04没有序列化最终generation，本轮没有据命令数补造它的runtime终态。

这些测试使用实际记录入口、真实Recorder及显式fake/fault-injection对象；历史JSON副本只是输入数据，不是恢复canonical运行对象。新输出全部写R，原attempt_04不修补，修复尚无新App验证。

## 5. 唯一推荐契约：静止准备、内包络READY、原运输保持

设计名称仅用于本文和离线原型，不新增可启动profile。没有必要保留第二个候选：当前没有明确控制调用错误，唯一外盒几何已准入，先用一个有硬上限的实验判断原控制是否能够建立READY；失败后不自动扩门或换控制器。

```mermaid
flowchart LR
  C[合法claim与不可变世界目标] --> P[静止PREPARING\n外盒±0.5°，最多360 tick]
  P --> R[READY\n内盒±0.1°与速度窗\n连续fresh样本，D12边界]
  R --> N[原NAV\n仍受运输与native速度门]
  N --> B[原BASE_HOLD]
  B --> A[原Scanner定位与采集闭环]
  P --> S[首错停止，保留claim和证据]
  R --> S
  N --> S
```

图是待审设计；本轮没有运行任何阶段。下一建议验证只到READY后的120tick静止保持，不进入图中NAV及之后阶段。

### 5.1 准备入口及安全条件

准备由**合法领取当前任务后**触发，不作为免费一次性setup。当前M1/N1从原初始化后实际状态开始：一台原CR12、B0不动、原q/dq初始化与native同步顺序不变、Camera disabled、无request、目标/claim固定。必须真实验证finite、新鲜时钟、原native/joint/contact/frame/FK/Jacobian保护健康，实际q已经位于预审±0.5°外盒；不允许从任意超盒姿态直接开始准备或假设一条未审回零路线。

继续用原关节drive、原`propose(actual q,dq,zero)`和精确targets提交/commit进入或保持零参考，不写joint state，不改PD，不冻结实际关节，不向root写pose/velocity。准备每tick启用原命令步长≤0.00125 rad、dq_cmd≤0.15 rad/s、integrator actual dq guard≤0.25 rad/s、raw delta/command-actual≤0.035 rad、硬限margin0.02 rad及原trust；drive配置中的0.2 rad/s与actual保护门不是同一字段。它们是原控制保护，不替代新外盒guard。

新增设计中的准备actual-q外盒guard为±0.5°，与下面CPU证书完全相同；候选q_cmd提交前也必须位于该外盒，否则拒绝而不clip。原geometry sanity、post-physics actual geometry/contact、native时钟/身份/FK/坐标检查继续执行。准备期间只用“原±0.1°是READY条件”，不再把它当准备首错门；否则无法越过已知的同一tick11阻断。这是明确待审的阶段契约变更，不是偷偷放宽运输门。

准备最多360个真实业务tick；外盒、原guard、stale/重复/跳时钟、非finite、命令/claim/目标/资源不一致任一发生立即停止。窄READY候选窗内失稳只清该连续窗口，不重置360总计时、不延长预算。到360仍未READY即失败，不继续等待“也许稳定”。实际峰值、收敛及步间tracking未知，几何盒不保证执行器能留在其中。

### 5.2 READY定义与数值来源

| 条件 | 推荐值/规则 | 来源及资格边界 |
|---|---|---|
| 关节姿态 | 每轴abs(native q−固定零参考)≤0.1°+原epsilon | 原运输几何内盒；保持原生产门，未获得新保持资格 |
| 实际关节速度 | 每轴abs(native dq)≤0.01 rad/s | 原Scanner稳定结构的工程候选迁用；运输专用充分性待实测 |
| 连续窗口 | 至少121个不同post-physics样本，实际clock跨度≥1秒 | 借用已有稳定窗口组织方式；不计初始t0，不重复读缓存凑样本 |
| 发布边界 | 完整D12业务边界；最早business tick132 | 121样本之后的首个完整块；对齐期间仍正常准备并受所有门约束，无隐藏physics |
| 控制状态 | 同一个integrator、same previous/generation chain、原initial anchor/trust；无pending未提交proposal | 不重新居中，不重建controller，不要求q_cmd等于零或actual |
| 资源/任务 | 同claim/目标/Camera身份，disabled、无实际请求和新数据，原native健康 | 不生成任务完成或terminal；内部READY不是新的P2任务真相 |

0.5°外盒与360tick cap均为**待审工程候选**，不是厂家参数或11tick拟合出的稳态/收敛上限。360采用有限准备预算尺度；READY窗口时间已经包含在360内，不能另外免费计时。

### 5.3 运输保持、失败与扫描接续

READY后参考仍为预先声明的六轴0，不按准备末态再中心化，也不每tick追actual重设。下一静止验证的120tick保持要求内盒及上述低速度/新鲜度条件持续成立；READY一旦失效立即停止，不退回PREPARING重试。

未来移动仅在另行资格确认后采用原NAV/BASE_HOLD：实际q内盒继续为±0.1°，原扫掠几何使用同一范围、同一零参考，q_cmd沿原command limits。推荐将内盒、dq≤0.01及freshness作为READY存续条件；这是待实测的附加资格门，不替代原actual dq硬保护。移动中出现运输或就绪失效直接停止，不能边走边重准备。所有原native速度、FD、frame、root tracking和碰撞门保持；“C0也失败”不意味着root setter无问题。

停车后复用原 `activate_arm`→`_start_capture_runner`→`session.submit_goal`。后者从当前actual Scanner建立FrozenPoseSegment，只更新reference/monitor及局部起时；q、dq、q_cmd、dq_cmd、integrator对象/previous/generation/anchor及claim身份连续。第一笔DLS仍经过原propose和步长/命令核验，不能通过重置q_cmd制造跳变。Scanner原位姿误差、稳定、fresh帧、OFF quiet、custody、receipt及退役条件不变。

物理停止不直接生成R/F或永久failed-pair；没有合法事务时保留STOP_UNCONFIRMED和已生效claim，记录真实partial ticks。重新准备只可在另行明确的合法恢复/新执行边界进入，不在失败内清poison、改owner或重置参考。本候选不承诺从未来任意Scanner姿态回运输盒；超出已审入口集合必须拒绝并另审进入路径。

## 6. CPU安全包络与独立原型

唯一新计算为 **±0.5°、固定零参考、静止B0的完整六维关节盒**。独立repro在私有Python模块命名空间复用原MobileSweptGuard数学，仅替换该私有对象的半宽；生产模块/常数/资产字节不变。没有只挑一个姿态或名义轨迹作为准备全过程证明。

| 检查 | 结果 |
|---|---|
| 禁止自碰撞对 / 原豁免 | 32 / 13，全保留；同body/相邻body豁免规则不改 |
| 总形状 / agv-ground豁免 | 10 / 3；arm-ground仍禁止 |
| 最紧自碰撞对 | link_4–link_6，名义轴向间隔18.888420 mm |
| 准备全盒相对关节杠杆膨胀 | 2.672884088 mm |
| 双形状接触余量 | 2×sqrt(3)×2 mm=6.928203230 mm |
| 最小自分离下界 | **9.287332682 mm > 0.001 mm** |
| 最小arm-ground下界 | **1.231911126 m**；scene总lower-z负值属于允许接触agv，不当成arm穿地 |
| 保留环境余量 | contact2 mm、base平移0.5 mm/转角0.001 rad、原root区间旋转项 |
| 原运输内盒路线 | ±0.1°、0.3 m/15°、720区间已有冻结证据直接复用；未重跑整路线或原arm资格 |

共祖关节刚体运动先因子化，不能当作两形状独立变形。静止B0的区间root旋转项为0是运动条件所致，不是删余量；root tracking与contact余量仍保留。内盒是外盒子集，进入READY/移动的切换必须在内盒实测成立时进行，几何覆盖关系不需要换参考。

这是对“姿态始终在给定盒内”的集合几何证明，可覆盖任何完整留在集合内的路径；**不能独立证明actual在两次采样间未离开集合、PhysX保持稳定、精确cooked mesh接触或CCD**。原实际几何/接触guard不能撤掉；若未来运行保守表示拒绝，先报告未能证明准入，不修改pair、contact offset或几何工具凑通过。本轮无PD网格、姿态搜索或反事实动力学。

独立原型 `R/readiness_contract_cpu.py` 仅为纯stdlib状态门，未被生产入口导入或启用；`R/run_control_contract_cpu.py` 最终 **9方法/23子例PASS**，原01的7/19保留但不重复计数。用合成clock/q/dq/command和三个独立人工输入探针检查原NumPy CommandIntegrator；不使用历史actual重算旧反馈，没有理想执行器或动力学模型。

覆盖入口/command外盒拒绝（不裁剪）、duplicate/stale/跳时钟、身份/anchor/generation一致性、窗口失稳重置但不延长360、最早132发布READY、120tick保持在252结束、READY失效硬停、超时以及propose无提交副作用/commit一次性。132/252只是全稳合成输入的门时序，不是实际CR12收敛预测。结果及对应源码SHA在 `R/cpu_control_contract_02/summary.json`，未导入torch/Isaac/Omni/Carb。

## 7. Lifecycle、时钟与预算设计

准备属于每次相关claim的业务执行，不挪到claim前免费完成。当前内部执行阶段不新增authority/P2状态、reward公式或观测schema。唯一Host仍每真实dt推进一次，D12完整块才形成普通transition；失败partial块保留已经发生的physics，不编造receipt/奖励。

| 项目 | 当前生产 | 推荐设计 | 时间责任 |
|---|---:|---:|---|
| PREPARING含READY窗口 | 0 | ≤360 tick | 新增业务时间；不另外叠加121样本窗口 |
| NAV参考 / 预留 | 720 / 1200 | 保持 | PREP不消耗NAV局部计数，不重规划原路线 |
| BASE_HOLD停车 | 120 | 保持 | 与起步准备不同，不能相互代替 |
| Scanner request总预留 | 1800 | 保持 | 已含arm960 + capture600 + OFF close240 |
| D12 tail reserve | 12 | 保持 | 原一次块尾余量，不再重复加 |
| claim admission总预留 | 3132=1200+120+1800+12 | **3492=3132+360** | 291个D12；不能再次增加960 arm或READY时间 |
| episode/process业务上限 | 360 transitions /4320 tick | 保持 | 3492后余828 tick=69 transitions；最晚可准入episode transition由99变69 |
| warm初始化 | 2，单列 | 保持 | 不在每任务准备时重复warm/reset |

这些只是预算建议，未改 `_cr12_mobile_base_profile` 常数或Host生产条件。Scanner monitor局部计时只在submit_goal后开始，准备不能误记为Scanner无进展；Camera runner/request继续延迟到停车后，capture60秒与OFF30秒墙钟只从其各自边界计起，准备不消耗尚未启动的Camera请求预算。

未来学习仍按原业务秒计时：原时间代价系数0.004/秒、D12=0.1秒；最大360tick准备增加3秒即0.012时间代价，不另加一份“准备罚项”。当前M1/N1设计并未激活原E1/M2/N4 learner，也未改变其schema或资格；失败partial事务仍不能伪造成功学习样本。

## 8. 最少后续生产改动计划（本轮未实施）

| 计划位置 | 未来必要修改 |
|---|---|
| `_cr12_mobile_base_profile.py` | 显式准备外盒、READY窗口/速度/cap、3492 admission；保留原0.1运输与4320总上限 |
| `_cr12_mobile_execution.py` | claim后PREPARING/READY、零setter静止观察、D12边界资格、失效停止；构造时原0.1°validate_tracking也需按显式阶段接线，不能只增加phase字符串；参考永不重居中 |
| `_cr12_mobile_base.py` | 将准备外盒与运输内盒作为显式不同几何合同参数；不全局把0.1改0.5 |
| `_cr12_scan_executor.py` | 准备使用原关节参考/propose/commit，跳过未启动Scanner monitor；准备命令外盒拒绝与原guards共存 |
| `_cr12_lifecycle_host.py` | 原单physics dispatcher内计准备时间/阶段，沿用同claim、D12、原扫描延迟入口；不改authority |
| 未来验证入口/监督与局部测试 | 仅在另行授权后绑定唯一新候选和新预算；兼容记录v2来源/UNKNOWN，不抹掉原失败 |

不接入独立CPU原型作为生产默认，不在本轮创建新启动profile、App入口或许可。记录修复与未来控制契约实施是不同改动范围。

## 9. 下一阶段唯一推荐验证（待审，未执行）

建议任务：**同一原CR12，静止准备→READY→120tick有界静止保持**。只验证上述单一准备/就绪契约，相对旧C0的明确变化是增加准备阶段合同及其外包络；零参考、控制公式、PD、初始化、root不写、保持内盒和Camera策略全部保留。不能称为单个物理参数的因果试验，而是一个明确声明的阶段合同候选资格检查。

建议在将来明确授予新独立预算后最多一个fresh App：准备≤360tick，READY后保持120tick，总业务≤480、原warm2单列总≤482、最多40完整D12；constructor≤180秒、owned tree≤900秒。旧额度4/4不继承，本轮不申请、不prepare或创建attempt_05。

进入条件为原资产/配置/输入保护、原初始化和native读回成立、实际q/候选命令处于外盒、所有原保护与Camera OFF健康。不满足入口就停止；准备外盒或其他硬门先触发则立即保存first failure；到360无READY为 `READINESS_NOT_ESTABLISHED`，不能自动延长；READY后120tick内窄姿态或速度/新鲜度失效为 `TRANSPORT_HOLD_FAIL`。只有明确READY且120tick保持全通过才给该次短窗口资格，仍不是6秒运输或扫描PASS。

未知量是actual峰值、原积分反馈能否回到0.1°并低速持续、READY时间、命令偏置和后续保持；不要从旧11tick预测答案。候选被外盒/原guard/超时/保持失效否定后停止，交付真实结果，不自动调PD、扩门、增加prepare时间、切C1或重新居中。启动失败亦消耗未来那次额度并停止。

仅当静止资格成立，才值得另行安排**短、有区分能力**的原root机制验证，保留已知native/FD/frame门，优先判断速度一致性；不先扩展双机、蒙皮或完整导航。不自动C1，不重复原无变化C0，不用新准备门把旧FAIL重新计算为PASS。

## 10. 验证命令、保护与收口

所有命令均在仓库根，解释器已核实；以下只包含本轮实际CPU/离线命令，不包含历史App命令。

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_readiness/repro/record_baseline.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_readiness/repro/geometry_contract_analysis.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_readiness/repro/run_control_contract_cpu.py cpu_control_contract_01
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_readiness/repro/run_control_contract_cpu.py cpu_control_contract_02
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_readiness/repro/run_recording_cpu.py cpu_recording_01
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_readiness/repro/run_recording_cpu.py cpu_recording_02
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_readiness/repro/run_recording_cpu.py cpu_recording_03
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_readiness/repro/readiness_time_budget.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_readiness/repro/closeout.py
```

以上是已执行命令记录，不是重跑要求；runner使用独立输出目录，基线/收口使用排他创建，不能覆盖旧证据。最终有效CPU结果分别以recording03和control02为准，方法与子例不混加。几何仅一个±0.5°候选，预算为整数/单位算术，不是运行结果。

收口结果见 `R/closeout_audit.json`：本轮3份生产/测试Python及R内7份脚本共10文件语法检查通过；219个旧直接输入只有获授权的entry与两份导航改变，29资产/23 installed源码/81历史证据hash全部相同，真实user.config的hash/size/mtime不变。branch/HEAD/index及旧attempt_01–04目录、4/4账本不变；无新attempt目录。报告新增相对链接与两份导航的新主报告链接检查通过。`R/task_changes.patch`仅比较本轮入口与导航相对baseline的差异，不把既有dirty工作冒充本轮修改。

App启动、physics、CUDA执行、训练、checkpoint及Git写操作均 **0**。旧4/4耗尽不变。完成记录补丁、针对性CPU、推荐设计与报告后停止；A通过不表示B已经冻结，B有条件设计不表示C/D通过。

## 辅助证据对应表

| 结论/检查 | 文件 | 用途与限制 |
|---|---|---|
| 本轮直接输入基线 | [baseline](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_readiness/repro/baseline.json) | 219直接/29资产/23installed/81历史、HEAD/index；不替代runtime |
| 已接受C0前缀 | [C0主报告](CR12_C0_SINGLE_ATTEMPT_ACQUISITION_REPORT.md)、[原result](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_04/result.json)、[原ticks](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_04/transport_hold_ticks.jsonl) | 原11tick/FAIL/汇总缺失保留 |
| 唯一外包络CPU | [geometry JSON](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_readiness/repro/geometry_contract_05deg.json)、[脚本](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_readiness/repro/geometry_contract_analysis.py) | 完整±0.5°集合、原pair/margin；非动力学 |
| 时间预算设计 | [budget JSON](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_readiness/repro/readiness_time_budget.json) | 3132→3492建议；未改生产常数 |
| 记录修复最终CPU | [12/8 summary](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_readiness/repro/cpu_recording_03/summary.json)、[数据驱动输出](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_readiness/repro/cpu_recording_03/actual_attempt04_cpu_recording.json) | 实际入口/Recorder与fake collaborators；不是新runtime |
| 记录修复迭代保留 | [01 fixture FAIL](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_readiness/repro/cpu_recording_01/summary.json)、[02 PASS](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_readiness/repro/cpu_recording_02/summary.json) | 不覆盖、不重复计数；03包含独立review修正 |
| 控制契约CPU与定向源码 | [9/23 summary](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_readiness/repro/cpu_control_contract_02/summary.json)、[分析及源码行号](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_readiness/repro/control_contract_analysis.md)、[独立状态门](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_readiness/repro/readiness_contract_cpu.py) | 合成输入、非动力学，无生产导入 |
| 最终保护/语法/链接审计 | [closeout脚本](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_readiness/repro/closeout.py)，同目录`closeout_audit.json` | 保护与CPU源码版本一致性，不给runtime资格 |
