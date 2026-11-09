# CR12 Acceleration Constraint Review and Revision Plan

日期：2026-10-21。范围：**SOURCE + CPU DESIGN ONLY**，待 GPT／用户审阅。本轮 App、真实 physics、runtime getter/setter／目标写入、生产源码／正式 Q／已有 profile／数值门修改、Git 写操作均为 **0**；没有创建 attempt，没有使用旧剩余 App。本文提出的执行语义尚未接入运行。

## 1. 直接结论与唯一建议

| 审阅问题 | 本轮回答 |
|---|---|
| 1. 原加速度门保护什么？ | 当前直接检测 root **世界系 link-origin** 相邻 native 速度向量变化是否超出早期运动模型预算，并作为有限协议的 fail-fast 停止条件。它提供实际响应异常线索；未找到当前挂载配置的硬件损伤、负载或“该数值一超就必须停”的独立标定。不能反向声称它没有任何安全意义。 |
| 2. 0.1／0.1012 属于哪类？ | 0.1 m/s²（角向 0.3 rad/s²）首先有据可查的是未经硬件标定的**工程候选值**，同日设计／实现已明确用于 actual 单步守卫。0.1012 是 0.1 加两端速度比较 allowance 0.0012；不是另一项硬件额定值。不是已查明的“纯命令参数后来意外接错”。 |
| 3. 谁触发，哪两个向量？ | c696／row694 至 c697／row695，`RootMotionWriter._check_base_motion_limits` 的线加速度断言先失败。root link 线速度由 `[0.03822789528303319, 0.00014210647328808125, -0.00021007951718996634]` 变为 `[0.03741737895130892, -0.000050171245515661246, -0.000001771057145792295]` m/s。旧函数精确得到 **0.1030393947562796 > 0.10120000000000001 m/s²**。 |
| 4. 三轴、COM、命令和实际响应？ | root／AGV 的三轴 a 为 `[-0.09726195473430621, -0.023073325053081423, 0.02499701390160502]` m/s²。COM 项减参考点项精确重建，最大分量残差 1.95e−16；同期 carrier 线加速度主要是 −X 的 0.03089904624。映射到同一 AGV 点的命令及 carrier 名义模型也约 −0.030899，不能解释为命令本身发出了 0.103。详见第 3 节。 |
| 5. 找到软件错误了吗？ | 在本次首错的 packet、dtype、复制、COM 换点、相邻身份、h 和比较次序中**未发现足以解释首错的明确实现错误**。存在需要澄清的合同语义：FD 注释中的参考加速度不构成 actual 连续时间上界。隐式 drive、约束求解、挂接反力各自的因果份额仍 UNKNOWN；本轮不扩大为完整动力学调查。 |
| 6. 单步超门就停是否合理？ | 对旧冻结协议，停止正确，旧 FAIL 必须保留。对于当前任务执行研究，未找到足以把工程候选永久当作硬安全线的独立依据；因此可审阅一个**有界模型诊断合同**。建议不以这两个 actual 加速度比较独自提前截断新有限仿真，但必须保留每步原始偏离，且其他停止条件不变。这是处置语义变更，不是修正旧失败。 |
| 7. 唯一推荐？ | 新显式 `cr12_task_station_planar_acceleration_diagnostic_v1`：输入／fresh 准入不变，仅 post-admission rows1…1023 的 root 线／角 actual 加速度超原线时记 `MODEL_BUDGET_EXCEEDED`，累计 `DEVIATION` 不可消除；其他必需守卫失败仍停止。无滤波、无新高门限、无加长 N。 |
| 8. FD、启动、消费者如何处理？ | FD 0.0017／0.0025 保留为独立工程一致性验收门，撤回其由离散 actual≤0.1 严格保证的解释；启动 Aq／Wq＋残余速度预算保留为保守输入兼容条件，不能担保未来 actual。writer、pair、response、离线 reviewer、摘要和只读交接必须使用同一显式策略；不能只改一个断言。 |
| 9. 下一轮需批准什么？ | 只批准第 7 节列出的新 profile／显式策略接线、事件和分离 verdict、定向正式 CPU 测试，以及第 8 节独立新预算。默认旧 profile、数值、任务站位、N900、物理和 arm 禁止保持。**本轮没有批准实施或新 App**，交付后等待审阅。 |

缩写：`E=scripts/environments/`；`D=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/`；`L=logs/scan_assignment/20261020_cr12_task_station_planar_motion/`；`R=logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/`。以下源码行号指 App02 冻结副本；本轮直接保护检查确认相应当前文件与冻结输入相同。

历史不变：[10/20 任务站位真实报告](../20261020/CR12_TASK_STATION_PLANAR_MOTION_AND_READONLY_HANDOFF_RUNTIME_REPORT.md)的完整协议 FAIL、695 尝试／返回而仅 694 合格消费、PARK 未到达、handoff 未执行；旧 2 mm 有限平移 PASS、已接受关闭成果也不重验。本次 candidate 局部输出不改旧 supervisor、first_failure、退出码或预算。

## 2. 来源、对象与依赖

### 2.1 最早证据与当前消费者

定向检查了用户指定五份报告、App02 冻结输入和直接调用链，没有广泛搜索厂家资料或追溯全部诊断历史。[10/10 可行性设计](../20261010/CR12_WHEELLESS_MOBILE_BASE_FEASIBILITY_AND_MINIMAL_INTEGRATION_PLAN.md)第 304 行把 0.1／0.3 列为 CPU 参考轨迹工程候选；同文第 212 行已规划实测 root 速度／加速度守卫。[同日实施报告](../20261010/CR12_NATIVE_ROOT_MOVE_AND_SCAN_IMPLEMENTATION_REPORT.md)第 46–55 行列输入候选并明确未经硬件标定，第 94–96 行明确相邻 native Δv/Δt＋allowance，NAV／停车／arm 阶段均检查。这支持“有意采用的早期协议假设”，不支持“已经标定的实体损坏边界”。

| 参数／公式 | 对象、参考点与用途 | 定义／直接调用 | 依据类别与适用前提 | 现行违反后行为／独立即停依据 |
|---|---|---|---|---|
| 线 0.1 m/s²；角 0.3 rad/s² | 参考输入运动能力；planar 对 carrier 和冻结 M0 映射 AGV 的 float32 目标序列检查 | `_cr12_mobile_base_profile.py` 的参考限制；`_cr12_task_station_planar_contract.py` 的 compile／量化／residual | 工程候选；量化、坐标域、固定任务与时间律约束。无厂家数据 | compile／fresh 预算不合格则不准入；这是输入合同，未找到相同数值对应损坏边界 |
| actual 0.1＋0.0012；0.3＋0.0012 | **root world link-origin** 的 `norm(v_k−v_prev)/h` 与角向对应量；三维范数，不是仅 X／yaw | `_cr12_mobile_native.py:40–45,438–474`；`_cr12_identifiable_translation_contract.py:356–382` 的 pair；planar admission／response 复用 | 工程模型预算＋比较 allowance＋历史继承；同点、相邻、有来源 native 数据 | 首次失败抛错／poison，后续提交与合格消费停止。协议 fail-fast 有实现依据；未找到独立硬件／负载立即停止标定 |
| 单端 `epsilon_velocity=5e−6 m/s`；角端 `5e−6 rad/s` | root native 速度比较与两端差分误差 allowance | `_cr12_mobile_native.py:38–45,460–473` | 明示数值比较假设，未见测得的误差分布认证；`2ε/(1/120)=0.0012` | 用于原速度／加速度门；不是 pose allowance，不是可用命令加速度余量 |
| `epsilon_pose=5e−6 m`；角 pose `5e−6 rad` | 两端 pose 差分，及 root 位姿增量比较 | `_cr12_mobile_native.py:31–36,465–469,524–532`；pair | 工程 pose 比较 allowance；与同数值的速度误差**单位不同** | 增量超过原门硬失败；不因本轮候选改变 |
| FD 0.0017 m/s；0.0025 rad/s | 端点 native link twist 与前后 pose 生成的区间 twist；root、AGV、carrier 各自同点 | `_cr12_mobile_native.py:33,524–532`；`pair_metrics`；planar response／central witness | 现有工程一致性门；注释使用参考 A，严格 actual 连续推导前提未建立，详见下节 | 现行及拟议合同均失败即停；固定门不能随测得加速度扩大 |
| `Aq+norm(v_X)/h+allowance≤0.1`；角 `Wq+norm(ω_X)/h+allowance≤0.3` | fresh **carrier＋AGV** 各自 link 点；量化命令与当前残余的保守兼容预算 | planar `compile_trajectory`／`residual_budget`／`admission_metrics`；源于 [10/19 联合设计](../20261019/CR12_MOUNTED_MOTION_ADMISSION_AND_IDENTIFIABLE_TRAJECTORY_PLAN.md)及 [10/20 设计](../20261020/CR12_TASK_ORIENTED_PLANAR_MOTION_AND_ARRIVAL_HANDOFF_PLAN.md) | 输入／消费者推导，fresh 时刻预算；不是未来实际动力学定理 | fresh 不满足不发目标；本候选原值、原角色均保留，不把通过写成未来 actual 保证 |

这些用途不是一个可安全全局替换的 `a_max`：参考 profile、native THRESHOLDS、planar compile／residual 中有分别定义的数值；FD 是独立字面量，`reference_*acceleration` 定义本身没有另一个动态更新 FD 的消费者。pair 记录三个对象的加速度，但 actual 硬比较仍直接针对 root；不能把三个对象的诊断都描述成原来各有同一加速度硬门。旧通用 writer 可跨阶段执行；本次 planar callback 又通过 writer→pair→response 形成重复检查。本候选必须明确 phase 和 policy，不能全局改常量或只绕过 writer。

### 2.2 FD 的数学前提与候选保留方式

在线性同一点、同一世界系的理想连续情形，令 `v̄=(p(t+h)−p(t))/h`。若区间内速度绝对连续且对**每个时刻**有 `||a(τ)||≤A`，则

`||v(t+h)−v̄|| ≤ (1/h)∫[t,t+h]∫[s,t+h] ||a(τ)|| dτ ds ≤ Ah/2`。

每端 pose 误差范数≤`epsilon_pose` 时再加 `2epsilon_pose/h`；若测得端点速度自身还有误差，严格定理还需显式加入对应速度误差，不能和 pose 误差混用。以 nominal `h=1/120` 计算，线项为 `0.0012+0.0004166667=0.0016166667 m/s`，角类比为 `0.0012+0.00125=0.00245 rad/s`，现门是 0.0017／0.0025 的工程取值。SO(3) Log 区间角速度也不是任意旋转情形下未经条件的世界角速度算术平均；固定同轴时可用标量类比，一般改变旋转轴的情形须独立区间界，不能仅由小转角保证。本次源数据的小转角不能替未来一般连续运动证明该式。

只测 `||(v_k−v_prev)/h||≤A`，不能证明步内加速度受界。CPU 用步内脉冲及整周期信号检验此限制：端点差可为零而 FD 不合格；也可使端点速度、位移和 FD 都相同，但步内加速度很大。这是观测不可辨识性，不是靠再调一个离散阈值能消除的缺口。

**候选处理：**保留固定 FD 数值及同点独立比较，明确标记 `ENGINEERING_CONSISTENCY_GATE`；不再宣称“actual 离散门通过，所以连续 FD 预算严格成立”。不使用当前 a 放大 FD 门，不用 FD 回填 native，不平滑 raw。中央 witness、真实 source/owner/getter 身份、COM→link 同点转换、native 与 FK/J 的瞬时一致性共同保留。native 全零在有可辨识运动时会被 FD／witness 拒绝；错误 COM 点有时仍小于 FD 门，必须由参考点身份和同点一致性拒绝；完美同值的 command 回显不能单靠数值识别，须真实采样出处链。

### 2.3 启动预算与后续消费者

App02 fresh b=2 的量化预算 `Aq=0.03673843913883292 m/s²`、`Wq=0.05436426373046532 rad/s²`。carrier 总预算线／角约 0.03793843907624805／0.05556426366788045；AGV 总预算约 0.0532626178986676／0.07973777915856489，均通过原输入准入。它们说明新命令与 fresh 残余在该保守组合中兼容，**不说明 actual 以后受该界**。本候选保留 fresh pair 的旧加速度停止语义和原残余公式，不改 Aq／Wq，不拿 actual 0.1012 当命令可用上限。

速度、位姿增量、tracking、mount、contact、joint、几何、source、固定站位和 PARK 的数值比较不依赖“把本步加速度设为 warning”而自动改变。只读 handoff 仍必须位于完整 fixed PARK 后的同一合法 boundary，附带 model-budget 偏离状态；不授予 arm、Scanner、Camera、Host 或学习执行。Scanner 的残余底座速度／杠杆臂解释仍以 actual 状态为准，不从命令 A 或本次小几何误差推动态负载安全。

## 3. 首错的原始依据与向量复算

### 3.1 身份、顺序与数值路径

raw 为 `L/attempt_02/probe_trace.jsonl`，182,424,179 B／43,967 行，SHA256 `d6a7fa1e94136c423bb87769536a373525ea2bd4f49e57a43ff1b9ac4d8c3324`。流式解析一次，认证原两处封存边界：sequence43960／byte182314977／SHA `57d753fc79e99058b6981885a2900f9d71949bd424cdf7c8055fcee2f111b691`，及最终43967边界。697 个实际采集对应 completed1…697，无 drain 数据混入。旧 JSON 的 clock／raw refs／三对象 pose／COM／link／q/dq，以及旧 CSV 的 clock／三对象 link twist 均逐样本精确一致。

| 项 | 前一合法状态 | 首错 partial |
|---|---|---|
| completed／relative row | 696／694 | 697／695 |
| sample sequence／decision sequence | 43859／43896 | 43922／43958 |
| 完成时钟 s | 5.800000302493572 | 5.808333636261523 |
| 当前观察的目标 | P693 | P694 |
| 随后提交 | P694 已正常返回 | 不提交 P695 |
| 资格 | COMPLETE，694 次消费中的最后一笔 | PARTIAL，无 source receipt／合格消费 |

`h=0.008333333767950535 s`，与 App02 clock、冻结合同 H 相同。packet 的 before/after clock、accepted owner token、样本哈希和相邻 completed 均核对；没有重复 clock 或跨目标配对。packet 原 dtype 为 CPU contiguous float32，旧 `_get` 路径 `raw.copy()` 后 `np.array(..., dtype=float64, copy=True)`；COM 换点和后续运算为 float64。用冻结函数（仅 CPU 数学方法，不构造 App／provider）先计算 `float(norm(v_cur−v_prev)/h)`；独立数学复算先算 `(v_cur−v_prev)/h` 再取范数，本失败对的最终浮点值完全一致。范数之差或命令误差都不是原判据。

root／AGV 此对 native link twist 相同，但这是数据结论，不是假定所有 root／AGV pose 永远同一点：失败状态两者位置仍有 2.3283064365386963e−10 m 差异，导致 FD 末位不同。冻结 `_check_base_motion_limits` 明确读取 root 字段；同值的 AGV 复算不能改写触发对象。

### 3.2 原始速度、COM 和同点分解

以下所有三维向量按 world XYZ，长度 m，速度 m/s；角速度 rad/s。

| 字段 | c696 root／AGV | c697 root／AGV |
|---|---|---|
| 原 COM 线速度 | `[.037690017372369766,.00029341885237954557,-.00020249755471013486]` | `[.037318699061870575,.00025794660905376077,-.0000017264187590626534]` |
| world ω | `[.00026343579520471394,-.0007228253525681794,.03311394900083542]` | `[.0000005275373382573889,-.000004573760634229984,.032736726105213165]` |
| body-local COM `c_B` | `[.009847509674727917,.0006037831190042198,.6100607514381409]` | 相同 |
| world offset `r=R_WB c_B` | `[.009422742513672798,.0029265776111695257,.6100607391998969]` | `[.009421824387622414,.0029291144547426164,.6100607412051996]` |
| world link 线速度 | `[.03822789528303319,.00014210647328808125,-.00021007951718996634]` | `[.03741737895130892,-.000050171245515661246,-.000001771057145792295]` |

用原关系 `v_link=v_COM−ω×r`，本步得到：

| 项 | 精确复算向量 |
|---|---|
| Δv_link，m/s | `[-.0008105163317242703,-.0001922777188037425,.00020830846004417405]` |
| a_link，m/s² | `[-.09726195473430621,-.023073325053081423,.02499701390160502]` |
| Δv_COM/h，m/s² | `[-.04455819493601199,-.004256668977091589,.024092535057605044]` |
| Δ(ω×r)/h，m/s² | `[.052703759798294406,.018816656075989834,-.0009044788439999717]` |
| a_link − (COM项−换点项)，m/s² | `[1.942890293094024e−16,0,3.469446951953614e−18]` |
| Δω/h，rad/s² | `[-.031548989298566775,.08619018653690541,-.04526674511382568]`；范数 `.10233848344697948` |

换点项不可忽略，但它不是“错误修正后应删去的噪声”，更不是力的贡献。若仅作方向比较，定义投影 `dot(component,a_link/||a_link||)`，COM 项为 `.048857760583008905`、**负**换点项为 `.05418163417327087 m/s²`，两者重建总范数；这不是范数相加的百分比，也不是动力学因果份额。没有添加重力、推算 IMU specific force、从 contact net force 反推 mount 反力或把 Kp×误差当实测隐式 drive 力矩。

carrier 的 COM 在原点，`c_B=r=0`，COM 与 link 线速度相同：c696 `[.0377654992043972,-6.2158274083401466e−9,0]`，c697 `[.037508007138967514,-6.173621169835997e−9,0]`；加速度 `[-.03089904624005166,5.0647483563507836e−9,0]`，范数 `.030899046240052075 m/s²`，角加速度 `[0,0,-.026607512040044485]`。

三对象前后完整 pose、原 COM twist、local COM、world r、link twist、差值、加速度、target、FD、q/dq、已有 contact 和原 guard 执行状态均保存在 [failure_pair.json](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/failure_pair.json)；精确数字不是只保存在正文的舍入显示中。

### 3.3 命令、carrier 实测、AGV 实测的对齐

本区间观察 P694，位于 N900 五次时间律减速段；carrier 命令差分按实际 float32 P692/P693/P694 计算。冻结 `M0=C0⁻¹A0` 的旋转为 I、平移 `[-3.03611159324646e−7,1.3498356565833092e−7,-2.60770320892334e−8] m`。命令 pose 以 `T_WA_nom=T_WC_cmd M0` 换到 AGV 点；carrier 实测 twist 以 `v_A_nom=v_C_native+ω_C_native×(R_WC M0.translation)` 换点，再做相邻差分。二者均标 **NOMINAL_MODEL**，不会替换 AGV native，也不逐步重估 M0。

完整903包的 float32 命令 CPU 序列峰值为：carrier／AGV 线速度 `.0749999245628765/.07499991840312727 m/s`、线加速度 `.03132819802615987/.031328196342709155 m/s²`；角速度 `.065450844171999 rad/s`、角加速度 `.027252406165101398 rad/s²`。这只覆盖已冻结的命令输入，包括未实际提交的尾部；不构成后半段 actual 证据。

| 本区间量 | AGV 同点 world XYZ 线加速度 m/s² | world Z 角加速度 rad/s² |
|---|---|---|
| 实际 float32 命令→冻结 M0 | `[-.030899042705279368,1.3706226938138587e−8,0]` | `−.026621848970142605` |
| carrier actual→冻结 M0 名义刚性映射 | `[-.030899044320631303,1.370201596773913e−8,0]` | `−.026607512040044485` |
| AGV native link 实测 | `[-.09726195473430621,-.023073325053081423,.02499701390160502]` | `−.04526674511382568`（还有 X/Y 角分量） |
| 实测 AGV 减同点 carrier 名义模型 | `[-.06636291041367491,-.02307333875509739,.02499701390160502]` | `−.018659233073781197` |

冻结世界路线方向来自 A0 到固定站位的 XY 直线，横向为 `[-d_y,d_x,0]`，竖直为 world Z。首错沿线／横向／竖直为 `[-.09726194435257457,-.02307336881558631,.02499701390160502] m/s²`。主方向沿路线减速，存在非零横／竖分量；没有在变化的车体系直接作差，也没有将两个不同 origin 的差全部命名为动态误差。

### 3.4 同期守卫与 partial 限制

| 检查 | c696 | c697 |
|---|---|---|
| 原 source spatial／contact／geometry／mount／joint／native drive target 读侧 | runtime 已执行 | 首错前 runtime 已执行；禁止配对 contact 最大值 0 N，两行均如此 |
| 相邻 clock／owner／身份、writer spatial；速度／位姿增量 | runtime 已执行 | runtime 已执行并到达线加速度断言 |
| root 线加速度 | `.050510023892347496`，通过 | `.1030393947562796`，runtime 首错 |
| root 角加速度 | `.09211837360085523`，断言通过 | `.10233848344697948` 的 metric 已算，但角断言**尚未执行**；本轮离线可比较原线 |
| 后续 root target tracking／root FD／pair／response | runtime 完整通过 | 首错后**未执行**；本轮仅用已保存字段离线补算 |
| source receipt、合格消费、下一 target | 有 receipt／消费并提交 P694 | 无 receipt／不计消费／不提交 P695 |

离线可算的 c697 root／AGV／carrier 线 FD 差分别为 `9.924859199572036e−5`／`9.923687822522127e−5`／`1.769095196724195e−9 m/s`；角差 root/AGV `6.360673991339167e−5`、carrier `5.112343138963249e−7 rad/s`。root 速度 `.03741741262936784 m/s`、角速度 `.03273672642897159 rad/s`；位移增量 `.00031253701415345103 m`、转角 `.0002733095898621043 rad`。离线 pair／response 的失败列表仅含原线加速度项，但**这不是 runtime 已执行的完整合格 response**。

原 runtime mount 位置／转角误差 c696 为 `1.988868064729153e−6 m / 3.031862199076057e−6 rad`，c697 为 `2.0168292959690137e−6 / 2.465972910521327e−6`；冻结 M0 传播位置误差离线为 `1.6716993414268176e−6 → 1.704364938179613e−6 m`。两行六轴 native 位置／速度 target 仍匹配原零 targets，q/dq 原值已封存。小几何误差及禁止接触为零并不量化 mount 反力或动态负载。candidate replay 不会给 c697 补 source receipt，也不会把目标已到达的局部观测改成第 695 次合格消费。

## 4. 保存前缀与局部时序

全前缀共 697 次采集、696 个相邻区间，含 fresh/init 和 partial；不含 c698 drain。数据由旧门在首错处截断。下表是保存范围内的峰值，**不是无偏自然分布、安全分位数或未来上界**。

| 对象 | 线加速度峰值 m/s²，completed／time | 角加速度峰值 rad/s²，completed／time |
|---|---|---|
| root | `.1030393947562796`，697／5.8083336363 s | `.10233848344697948`，697／5.8083336363 s |
| AGV | 与 root 此峰值相同 | 与 root 此峰值相同 |
| carrier | `.03089904624005209`，694／5.7833336350 s | `.026903002051107478`，196／1.6333334185 s |

| 保存范围内其余趋势 | root／AGV | carrier |
|---|---|---|
| native 线／角速度峰值 | `.0754614260165 m/s @c449`／`.0656138561623 rad/s @c453` | `.0749999210238 @c453`／`.0654512569308 @c454` |
| pose FD 线／角速度峰值 | `.0750446340920`／`.0654794917275`，均 c455 | `.0749999245629 @c453`／`.0654508441720 @c454` |
| native−FD 线／角误差峰值 | root `.0006710368435 @c162`，AGV `.0006710358351 @c162`；角 `.0009274765197 @c423` | `4.1879239521e−9 @c586`／`1.6780644607e−6 @c567` |
| runtime 已合格694条 response 的 target tracking 峰值 | root `2.4638265898 µm @c162`／`3.7963898641 µrad @c15` | 位置0；角 `7.2845242893e−9 rad @c562` |

同一694条 runtime response 的冻结 M0 传播峰值为 `2.1716547384 µm @c162`／`3.7963898641 µrad @c15`。这些已执行趋势与 c697 的离线后门值分开存储；小误差不替代动力学负载测量。

仅作描述，取“≥原比较线的 90%”列出接近线的位置（不作新判据）：root／AGV 线项 c571、579、610、647、655、697，之前最高为 c647 的 `.09426959579244786`；角项和 carrier 均无该范围记录。[prefix_overview.json](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/prefix_overview.json)及 [CSV](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/prefix_overview.csv)给出精确峰值时间、主要方向、native/FD、同点命令模型差值。

详细窗口为 c678…697 的 20 个区间，并附 c2/3/4 初始化和中央 witness c452…455（relative rows450…453）。下表给 root／AGV 相同的线范数简览，完整三轴和三对象见 [local_window.csv](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/local_window.csv)。

| completed | 678 | 679 | 680 | 681 | 682 | 683 | 684 | 685 | 686 | 687 |
|---|---|---|---|---|---|---|---|---|---|---|
| a m/s² | .014672 | .064120 | .042756 | .026358 | .060602 | .057590 | .014042 | .032287 | .056577 | .035164 |

| completed | 688 | 689 | 690 | 691 | 692 | 693 | 694 | 695 | 696 | 697 |
|---|---|---|---|---|---|---|---|---|---|---|
| a m/s² | .029794 | .080398 | .033438 | .072583 | .038838 | .014631 | .047710 | .048837 | .050510 | **.103039** |

初始化 c2/3/4 的 root 线范数约 `.002770/.006595/.005096`；中央四区间约 `.023163/.011079/.003778/.001317`。局部变化不是命令平滑性本身的拷贝：例如 c696 沿线为 `+.0370609268`，c697 转为 `−.0972619444`，而命令／carrier 均处减速段。FD 差和跟踪误差仍提供独立观察，但不足以把这种变化解释为某一个唯一力学机制。

末20区间命令／carrier actual 的线加速度范数约 `.02961158… .03089905 m/s²`；AGV actual 为 `.01404219… .10303939`，角范数 `.02569497… .10233848 rad/s²`。同点 NOMINAL_MODEL 与 native 的各轴和每行采样相位保留在 CSV，不从这些有限范围推出未来分布。

不能从终点前缀声称“只是孤立尖峰”“下一步恢复”或“会持续若干步”。首错之后没有同合同有效连续采集，任何持续时间／未来最大值／路线剩余段／固定站位／PARK／handoff 结果均 UNKNOWN 或 NOT_REACHED；STOP/drain 不能填入。

## 5. 唯一候选合同

有限比较：保留旧门可继续执行同一模型一致性试验，但会在实际偏离处截断，不能提供未观测的任务后段；直接把阈值略调高缺依据；加长 N 只能改变输入，不能由命令峰值证明 actual 同比降低；本次未查到明确读取／时钟／换点 bug，因此不提出虚假的窄修复。**推荐只分离一个监测处置因素，输入不变。**

新候选名 `cr12_task_station_planar_acceleration_diagnostic_v1`，角色如下：

| 层级／阶段 | 拟议处置 | 必须保留的记录／限制 |
|---|---|---|
| 命令 compile／fresh admission row0 | 原输入能力、Aq/Wq、残余预算、原 fresh pair 全部仍是准入门 | 不准入不提交；不将 admission 通过宣称为未来实际上界 |
| post-admission rows1…1023 的 root 线／角 actual 加速度 | 原 `.1012/.3012` 数值仍比较；超过时记 `MODEL_BUDGET_EXCEEDED`，这一项单独不提前终止有限采集 | 每步原速度、向量、h、reference point、time/raw ref、原比较线、超出量、比值；计数／连续长度／峰值／首次末次事件及不可清除 latch。root predicate 不偷偷扩为新 carrier／AGV 硬门 |
| identity／clock／非有限值／非法写／source无效 | 立即 STOP；缺必要证据为 UNKNOWN，禁止合格消费及后续提交 | 不能通过“只有加速度改诊断”容忍数据不可信；不采用 command 或 FD 替换 native |
| 原固定 FD、速度、增量、tracking、mount、contact、joint、几何、witness、任务站位、PARK、关闭与资源门 | 保持原数值及失败停止 | 任一失败均优先于 acceleration diagnostic；UNKNOWN 不等 PASS |
| 固定结束边界 | 完成最多1023测量行或更早硬失败／预算停止；不延长、不筛选重跑 | model consistency 有事件即 `DEVIATION`，以后回到旧线内也不转 PASS；输出采集范围、后段缺失和其他 verdict |

没有滑窗平均、滞回或延迟确认；单点突变不能被平滑消失，持续异常逐步保留并增长 run/count。**不新增另一条无依据的硬加速度线。** 若高频／持续变化恰好没有触发其他离散门，本候选会记录离散偏离并在固定预算结束，不能宣称全部异常会被提前停止，更不能保证步内负载或硬件安全。CPU 反例专门保留这一能力缺口；只有独立负载／连续测量依据才能将来提出额外物理硬线，本轮不要求先补完整动力学模型。

post-admission 包括 MOVE、末端重复和固定 PARK 采集；否则 response 中重复 pair 或进入 PARK 时会意外恢复旧 actual 停止规则。PARK 本身的 root/carrier 1e−4 静止门、121样本固定窗／120真停发间隔及站位条件不变。未来即使这些独立条件完整通过，也要分列 route/parking 的观测结论与 `acceleration_model_consistency=DEVIATION`，不可用一个整体绿色 PASS 擦掉偏离。只读 handoff 必须携带偏离摘要及原事件引用，actual arm enable 仍 BLOCKED。

在旧 c697 上，候选最多把**该加速度项**从终止改为诊断；未执行 source receipt／完整消费链保持 UNKNOWN，不生成后续样本，不推出新路线会通过。

## 6. CPU 原型与反例

最小纯函数为 [candidate_contract.py](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/candidate_contract.py)，冻结参数／语义见 [candidate_contract.json](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/candidate_contract.json)。两套具名版本分别是 `cr12_actual_acceleration_stop_replay_v1` 和 `cr12_acceleration_model_diagnostic_candidate_v1`。原型复用未修改的数学检查；独立 frozen writer 负责旧首错的精确标量复现。它们只计算 Python／NumPy 数据，没有构造 App、provider 或调用 native 接口。

最终 [candidate_cpu_results.json](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/candidate_cpu_results.json)记录 **55／55 项符合预期：40 项负例、11 项 UNKNOWN 用例、4 项正例**；这些分类是 CPU 测试预期，不是55个真实物理成功。人工故障均标 synthetic，未删去不能给安全保证的反例。

| 覆盖 | 结果与边界 |
|---|---|
| 相邻 sample 跳号／重复 clock／错误 h／单位、getter stale、身份或 source 错误 | 拒绝；缺原 packet／必需字段为 UNKNOWN，不以默认值补齐 |
| COM 当 link、command pose 缓存与独立 packet 冲突、运动时 native 全零 | 同点身份／原固定 FD 等拒绝；完全伪造同值和身份标签仍无法靠数值辨认，保留外部 controlled getter/raw 认证要求 |
| 命令合格但 actual root 加速度 .18 m/s²；单点偏离 | 旧规则停止，新候选保留同一超界事件；不改变原比较线，fresh 阶段仍按旧规则停止 |
| 连续6步交替异常及后来恢复到线内 | 每步事件不被平均，精确连续长度保留；累计 DEVIATION 不消除。其他离散门均合格也不能保证没有异常动态负载 |
| 挂接／tracking／禁止 contact／joint limit、trust、speed／geometry／J／参数／controller／native targets／非法写 | 原数值输入下失败仍 STOP；加速度事件不能压过其他硬失败 |
| NaN／Inf、采集与目标／physics预算越界、PARK速度超限 | 拒绝；原 PARK 数值不变，不为本候选增加宽限 |
| 缺未来数据、缺其他检查、窗口重复／缺行／错序／UNKNOWN行凑足数量 | 不授予完整窗口／路线。摘要完整性要求精确顺序、唯一行号、相邻clock、稳定身份及所需数值证据，单凭数量不成立 |
| FD 连续前提反例 | `v(t)=.01 sin²(πt/h)` 两端速度0／离散a=0，但 FD均速=.005>.0017，步内峰值a约3.76991 m/s²；整周期正弦可使端点速度和位移均0但步内峰值约7.53982，离散检查无法辨认，连续actual界保持 UNKNOWN |
| 历史分类与实际权限 | 原完整FAIL、2mm有限PASS、PARK NOT_REACHED、partial不合格消费、actual arm disabled均保持 |

在认证的697样本／696区间上独立重放，旧规则唯一首错仍是 c697／row695，`actual` 和原 frozen 表达式的 threshold 逐浮点值相同。候选仅产生 **1条 root 线加速度事件**：超出量 `.0018393947562795887 m/s²`，比值 `1.0181758375126442`，向量、h、clock、raw sequence和prefix SHA均保留。这个比值只是严重程度记录，绝不用于选择新门限。累计结论为 `DEVIATION`，`full_window_observed=false`，`future_persistence=UNKNOWN`。

历史 replay 为避免伪造完整资格，故意没有把其他 production 守卫压成一个 `passed=true` 输入；纯函数对应的外部门证据保留 UNKNOWN。**这不否定历史 row1…694 已执行的原守卫**，其 runtime 执行清单仍是依据；它只说明此数值原型不单独签发 native/source 资格。c697 综合局部输出为 `UNKNOWN_REQUIRED_EVIDENCE`，source receipt／后续 response／消费没有被离线补写，原695提交／694合格消费保持。原型的其他门组合使用结构化数值、冻结预期引用及负例，不是一组永远为真的桩；受控采样来源与完整 geometry／controller 生产检查仍属于后续正式接线的原消费者。

重新从同一历史fresh状态编译903个 float32 目标，与原包逐元素、字节SHA均一致：`3b81cac4eb70341f4ec4b59e98ca7276d0b5c4eecbdc259d2b863f369ed6311f`。因此候选没有同时改变输入；后续物理响应仍未验证。

本轮普通分析修复保留：派生 JSON 恢复后 list 不能直接用于旧函数减法，恢复为原 float64 ndarray 后复验通过；候选 replay 首次断言把 `.1+.0012` 与字面量 `.1012` 误作 bit-exact，同一数的两种表达有1 ULP差异，改为比较**原 frozen 表达式及原 failure 字段**，未加容差。审阅还修正了按结果数量判断完整窗口的原型漏洞，增加重复／缺行／错序／UNKNOWN反例。以上均发生于新 repro，没有变更生产来源或回写历史证据。

## 7. 下一轮最小正式实施清单（待批准）

1. 增加**独立新 profile**及冻结版本／策略：`STOP_ON_MODEL_BUDGET`（原默认、fresh）与 `RECORD_MODEL_BUDGET_EVENT`（新 profile post-admission）。显式传 phase、row、source identity；未知策略／阶段拒绝，不凭全局布尔或捕获所有异常继续。
2. `_cr12_mobile_native.py` 将实际速度／增量等硬检查与两个 actual 加速度结果的处置分开；保留原 norm 顺序和 metric 名称／阈值。`TranslationGuardWriter.check_next` 接受显式策略，仅在指定 profile 和行范围使用；旧默认和其他 profile 不变。
3. `_cr12_identifiable_translation_contract.py:pair_metrics` 及 planar admission／response 的直接调用一致传策略。fresh 仍旧规则；新 post-admission 的重复检查必须产出同一原始诊断事件，不重复计数，不在下游又按旧线抛错。不改 shared THRESHOLDS、命令 compiler、residual 或 FD 数值。
4. planar adapter/runtime 记录 strategy/version、每步事件、不可清除累计摘要、物理/目标/消费身份；原硬失败继续禁止提交。新事件封存失败或必需字段缺失不能当合格消费。区分“单项诊断决策”和“整行全部必需证据成立”。
5. 离线 supervision／reviewer、protocol/manifest/hash binding、compact closeout 序列化与报告 verdict 同步版本化：新 runtime 与 reviewer 不能使用不同 policy；旧 raw 必须仍用旧版本复现 FAIL。首错后未执行项保持 UNKNOWN；不回写旧结果。
6. fixed PARK／同 boundary 只读 handoff 增加累计加速度偏离 provenance，不接实际 arm；原 Scanner／controller／authority 数值与身份合同不变。
7. 下一轮才在正式 Q 增加针对性覆盖：旧默认精确复现、新 profile phase scope、writer/pair/response/reviewer 等价、其他失败优先、unknown阻断、事件去重与封存、partial和历史分类保持。沿用本轮 CPU 反例，不运行无关学习／训练测试。

## 8. 下一次有限验证建议（不是本轮授权）

输入保持固定 0.3 m／world-Z 15° 任务站位、原 Scanner 世界目标、N900／903个 float32 目标、fresh C0/A0/M0、原控制／物理／GPU dynamics／CPU NumPy／Fabric-off。不改 PD、质量、惯量、gravity、mount、solver、collision 或 backend。准入必须 fresh 重新计算；不得拿本轮历史 b2 直接作新 App 状态。

建议新独立额度：**一次计划中的 fresh 有界验证，最多3 Apps／累计 owned-tree 2700 s**；其余两槽仅普通工程恢复，形成有效物理判别后停止，不重采筛选成功。每树≤900 s，constructor≤180 s，Stage≤120 updates且≤120 s，PLAY≤2400 outer updates且≤360 s，closing≤60 s并计入900 s、末5 s留原应急回收。沿用已审输入的有限边界：最多4初始化＋903目标响应＋120真停发＋0额外业务步＋4 drain＝**1031 physics**，最多1027完整source采集；measurement rows1…1023。没有额外平滑观察窗、延长停车或加长轨迹。CPU不能保证墙钟充足，达到任一上限按真实失败关闭。

记录独立结论：输入准入；903目标的实际尝试／返回／合格消费；中央线角 witness；完整平移／yaw；固定任务站位；121样本 PARK；同boundary只读预览；actual 加速度 model-budget 事件与持续长度；source、physics、禁止写、资源和关闭。任何硬失败／unknown／预算耗尽立即按原关闭路径收口；加速度偏离仅按上述新限定合同逐步记账，不更改输入或门限。真实 handoff／arm／Camera／Host／MRTA／训练仍不在验证范围。

最关键尚缺证据是：**按新明确处置合同、其余输入不变时，首错之后的实际响应和固定终点／PARK 会怎样。** 最小解决方法就是这一次新有界采集，而非再做同样的来源审查或无限动力学归因。本轮不创建该 App 的 attempt，不预先消费旧余额。

## 9. 运行命令、保护核查与交付

本轮工作目录 `E:\Project\IsaacLab_HARL`，解释器已经核对为 `C:\isaacenvs\isaac45_harl\python.exe`；只用 CPU 数学／文件解析。import barrier 禁止 omni/carb/isaacsim/isaaclab/torch/pxr/warp/cupy/usdrt/cuda，最终禁用模块加载列表为空。实际执行入口如下（PowerShell，`R` 在命令中展开为真实相对路径）：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/protect_scope.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/raw_packet_analysis.py --extract
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/raw_packet_analysis.py --compact
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/raw_packet_analysis.py --finalize
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/candidate_cpu.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/update_navigation.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/protect_scope.py final
```

这些是本轮实际生成与终检命令，不是要求重复覆盖产物。`--extract` 拒绝覆盖已有缓存；后续 compact／finalize 只复用派生packet，长raw仍只解析一次。候选输出采用 exclusive create，已有文件时仅需只读查看结果，或用 `candidate_cpu.py --synthetic-only` 重查不写文件的人工用例；不自动重复昂贵前缀导出。初次派生结构含大量重复字段，随后仅精简本轮缓存；最终 `packet_prefix.json` 为20,821,026 B，相关六项数据产物共23,538,152 B，原182 MB raw及旧85 MB JSON／39 MB CSV均未改。

compact 最终复验 exit0、6.100 s，696区间仍唯一原首错；正式 candidate CPU exit0、6.860 s，55项预期全符合，相关输入hash稳定。终检对本轮全部 Python 做 AST／compile 语法检查（不写 pyc），检查新Markdown表格与链接、导航差异及候选manifest／source／prefix绑定。没有运行正式 Q、全仓测试、训练或任何 native runtime。

保护范围仅直接相关：130份当前输入（含正式Q等）、117份冻结Python快照、18份历史文件、22份installed、30份资产、真实user.config字节/size/mtime及HEAD/index。终检结果为 **PASS**；当前HEAD仍 `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index SHA仍 `b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`。TASK_PROGRESS旧110,711字节正文完整保留，REPORT_INDEX仅CR12当前导航及更新日期变化，其他主题保持。详情记录在 [本轮repro目录](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro) 的 `final_integrity.json`，避免报告hash与其链接形成生成循环。

交付分类：**ACCELERATION_SOURCE_AND_ROLE_REVIEW_COMPLETE；FAILURE_PAIR_REPRODUCED；DEPENDENCIES_IDENTIFIED；REVISION_CANDIDATE_CPU_SUPPORTED；RUNTIME_UNVERIFIED。** 本轮任务在报告／CPU／导航完成后停止。候选与新预算等待审阅，不授予生产变更、实际运行、PARK资格或实体安全结论。

## 10. 辅助证据对应表

`logs/` 为本机证据路径，受现有忽略规则影响；本轮没有修改忽略规则、打包或提交，不承诺新 checkout 自动带有这些文件。

| 结论／检查项 | 文件位置 | 关键定位与用途 |
|---|---|---|
| 原始失败与旧预算 | [旧主报告](../20261020/CR12_TASK_STATION_PLANAR_MOTION_AND_READONLY_HANDOFF_RUNTIME_REPORT.md)；[App02 raw](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/attempt_02/probe_trace.jsonl) | sample43859/43922，decision43896/43958；历史 FAIL 不回写 |
| 本轮保护与有限授权 | [baseline.json](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/baseline.json)；[protect_scope.py](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/protect_scope.py) | 直接源码／快照／历史／installed／资产／真实config／HEAD/index；不是全仓库存 |
| 参数角色和调用依赖 | [constraint_source_audit.json](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/constraint_source_audit.json) | 9项用途表、17份当前／冻结／preflight一致性、5份报告定位、FD与启动假设 |
| 原生 packet、同点数值与窗口 | [raw_packet_analysis.py](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/raw_packet_analysis.py)；[failure_pair.json](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/failure_pair.json)；[CSV](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/failure_pair.csv) | 原始float32复制顺序、冻结函数、f64独立复算、执行／未到达／离线分列 |
| 统一复用输入 | [packet_prefix.json](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/packet_prefix.json) | 单次raw索引后的派生缓存，哈希绑定；不是新runtime采样 |
| 保存范围和局部展开 | [prefix_overview.json](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/prefix_overview.json)；[全前缀CSV](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/prefix_overview.csv)；[局部CSV](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/local_window.csv) | 697采集／696区间、c678…697＋初始化／中央参照；右截断，无未来统计 |
| 唯一候选与反例 | [候选参数](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/candidate_contract.json)；[纯函数](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/candidate_contract.py)；[CPU入口](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/candidate_cpu.py)；[结果](../../../../../../../../logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/candidate_cpu_results.json) | 55用例、696区间重放、1个候选事件、全程DEVIATION／partial UNKNOWN；实现不等运行验证 |

