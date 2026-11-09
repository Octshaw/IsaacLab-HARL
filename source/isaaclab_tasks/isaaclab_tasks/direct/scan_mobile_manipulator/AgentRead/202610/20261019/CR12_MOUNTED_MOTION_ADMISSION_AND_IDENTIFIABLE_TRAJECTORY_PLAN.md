# CR12 Mounted Motion Admission and Identifiable Short-Trajectory Co-design

日期：2026-10-19，本机 Asia/Shanghai。状态：**JOINT_DESIGN_AND_CPU_CHECK_COMPLETE / CANDIDATE_FEASIBLE_UNDER_STATED_ASSUMPTIONS / PENDING_GPT_USER_REVIEW**。

本轮是 SOURCE + CPU DESIGN ONLY。**App=0、真实 physics=0、runtime 目标写入=0、Git 写=0**。没有准备 attempt，没有使用旧预算，没有修改生产代码、Q、profile、资产、物理参数或数值门。本报告给出可审阅的后续实验，不授予运行资格。

## 先回答八个问题

1. **唯一推荐**：保持原已 author 的 arm position/velocity targets 不变，在 fresh 两个连续合法状态通过候选启动谓词后，以实际 carrier B0 为起点，沿世界 +X 平移 **2 mm**；使用 **80 区间五次曲线**，原 h=`0.008333333767950535 s`。先提交一次 B0，随后80个移动目标，再明确重复最终目标2次，最后8个真正停发区间。只隔离 carrier→CR12 的传播响应。
2. **改变了什么**：旧5 µm单目标改为83次提交的有限轨迹；旧 fresh 初始化的两次 `1e-4` 静止门不作为新实验 motion-start 必要条件，改提独立的“原硬保护有效 + 原相邻运动守卫有效 + 初态残余/命令/误差预算”谓词。旧 readiness、旧短 hold 和全部历史 FAIL 原样保留。新方案不是修改旧门后重算旧 PASS。
3. **定量依据**：当前原点的 float32 序列峰值速度 **0.00562266417 m/s**、加速度 **0.02596880970 m/s²**；全允许坐标域的保守量化加速度上界 **0.02941398658 m/s²**，均小于额外保留半额预算的0.05及原物理0.1。中央4区间最低命令 FD 扣双端位置 allowance 后仍为 **0.00440860359 m/s > 0.0034**。这些数字支持有限输入与辨识设计，不预测 PhysX 动力学。
4. **控制器能否连续接入**：60个记录状态的原 `CommandIntegrator` CPU preview 都通过，未 commit、未重置 previous/trust。`q_ref=q_actual` 时首笔输出实际是 **previous**，不是普遍等于当前 actual；最大首笔目标与原 native 0 目标差0.000200324765 rad，与当前 actual 差0.00226312208 rad。没有发现原软件 preview 拒绝，但真实首命令作用未验证。因此本候选选择**不发 joint 命令、不 freeze q_ref、不 commit**，继续原已 author 的 drive；正常 hold 分支留作非优先方案。
5. **动态约束和可辨识性是否共同可行**：在明确的量化域、fresh 输入检查和理想刚性跟随条件下共同可行；实际加速度、接触、包络、mount、dq、native↔FD必须逐边界保留。CPU不能证明未来运动不会触发这些守卫。
6. **能否拒绝两类关键假象**：实际执行的 CPU 反例已拒绝“carrier动而agv不动”和“pose变化但native速度全0”；17个主响应负例、3个旧输入补充负例全部拒绝。判据同时要求冻结 mount 的位移传播、方向/幅度、固定中央窗口非零 FD 和原 native↔FD 一致性。fixture 的来源标签检查不等于证明实际 getter 来源，后续须绑定原受控读取路径。
7. **需要明确批准的合同**：新 motion-start 谓词；保持 authored targets 的新控制分支；2 mm/80区间/83提交/8停发的协议；50 µm传播与停发漂移、中央速度证据、gain等新实验判据；新 profile、最大99 physics及未来 App 预算。原安全/运动门、旧1e-4/PARK门不改。本轮没有获得这些实施或运行授权。
8. **是否有进入实施的 CPU 依据、缺什么**：有，作为有限实验设计可进入审阅。缺的是一次另行授权的 fresh 场景检查：按原 owner/clock，确认83个目标按下一个原物理边界消费，CR12实际传播，以及 carrier/agv 同参考点 native速度在固定相位与FD相容。原4步关闭只提供其限定覆盖；不是本次91区间运动及关闭通过的证据。

## 1. 范围、路径与证据类别

工作目录 `E:\Project\IsaacLab_HARL`；解释器 `C:\isaacenvs\isaac45_harl\python.exe`，通过 `D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl` 调用。以下 `E/` 指 `scripts/environments/`，`R/` 指 `logs/scan_assignment/20261019_cr12_motion_codesign/repro/`，`D/` 指本 AgentRead。

已读取适用 AGENTS、当前 TASK_PROGRESS/REPORT_INDEX、用户指定五份直接前置报告及相关源码；没有重开初始化根因、Fabric、Poisson、关闭优化或学习专项。当前 HEAD=`b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index hash=`b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`。起始 `_cr12_pose_control.py` 已 dirty，相关 CR12 文件多为 untracked；本轮不恢复、不提交这些内容。

| 类别 | 本文含义 |
|---|---|
| SOURCE_CONFIRMED | 当前仓库及必要安装接口源码的定义/调用事实 |
| HISTORICAL_RAW | 原60样本及直接前置的实际记录；不扩充原覆盖 |
| CPU_RECOMPUTED | 从上述向量重算的范数、FD、余量、preview和谓词结果 |
| NOMINAL_MODEL | 理想刚性传播或人工故障 fixture；不是 PhysX 预测/native观测 |
| DESIGN_PROPOSAL | 新启动、输入、判据、预算及实施分支，等待审阅 |
| RUNTIME_UNVERIFIED | 新目标消费、实际挂载运动、速度相位、完整PARK与关闭组合 |

旧60样本观察完整与旧3 CORE force124/关闭FAIL并存；旧readiness仅6…11合格，c12回落。最新4步原生关闭通过有其局限，未回写旧FAIL。Phase B、固定执行/学习链等已接受成果不重验。原始报告中的待审措辞保留形成时事实，当前限定接受来自本轮用户任务。

## 2. 当前约束、用途与实际调用

以下均为 SOURCE_CONFIRMED。共同采样约定：同一 fresh Stage/scene/view、串行 owner、原 legacy callback 完整边界，`OUTSIDE_STEP/pending=0`，pre/post clock一致、相邻实际区间为h。pose在世界坐标；速度按对象自己的 COM/link origin 分列。六轴 q/dq 在关节坐标。**COM→link 转换沿用已核实实现** `v_link=v_COM−ω×(R c)`，不作为本轮主要根因假设。

表中“60硬检查”表示旧运行执行过相关采样保护；“59 CPU对”表示本轮重算，旧 writer 的 motion FD/加速度等计数实际为0。各项精确源码路径、定义行、调用行、单位、阶段、覆盖及候选用途完整保存在 `constraint_audit.json` 的25行，不能把这些行全部当 fresh 静止要求。

| ID/用途 | 数值、对象与参考点 | 当前定义→调用 | 实测覆盖与候选使用 |
|---|---|---|---|
| A01 finite/布局/来源 | native CPU float32；q,dq[1,6]，body[1,7,7]，J[1,7,6,12]；独立copy | `_cr12_mobile_native._get:175`→`read:201`、mounted `_read:144` | 60硬检查；fresh逐样本严格保留，禁止command代替actual |
| A02 身份/clock/重入 | h如上；time residual≤1e-12 s；PLAY generation1，原view/owner一致 | `_cr12_native_time:14`、`_cr12_sequential_legacy_runtime._guard:159`→mounted callback:211 | 60硬检查；真实重入或错位立即拒绝 |
| A03 joint limits/dq | 六轴硬限：J2±2.9671，其余±3.0543 rad；实际比较allowance1e-3 rad；abs(dq)≤0.25 rad/s | `_cr12_pose_control:32,509`→readiness adapter `check_passive:25` | 60硬检查；即使不发joint命令也保留 |
| A04 参数身份 | 原K=[200,4000,2000,200,1000,150]，D=[20,550,166,12,37,7]；drive max velocity0.2 rad/s，rtol1e-4/atol1e-6 | `rokea_cr12:23`→mounted adapter:258 | 原参数读取；原mass/COM/inertia/gravity等身份保留，不与实际dq门混淆 |
| A05 禁止接触 | 每个原过滤pair力范数≤0.1 N；不是net接触力必须0 | mounted adapter:23→`read_contacts:303` | 60硬检查，禁止pair实测0；原过滤集合及0.1 N不变 |
| A06 原碰撞几何 | 十个原collider的world AABB，每侧contact offset2 mm；arm-ground下界容差−1 µm | `_cr12_runtime_support._check_geometry:290`→mounted scene:386 | 60硬检查；保留非邻接/ground检查，几何失败不等于实测接触 |
| A07 全部运输包络 | B=实际agv body；bounds下[-.527,−.430000031,−.053]、上[.527,.43000006104,3.3] m；fixed余量0，moving要求20 mm，数值容差1e-10 m | envelope contract:12→mounted scene:390 | 60 PASS；全部原parts保留；不声称覆盖未建模线缆 |
| A08 carrier形状 | 独立20 mm cube，C系center[−.35,.3,2] m；world pair/ground轴分离>4 mm | mounted scene:34,258→383 | 60硬检查；不删除carrier碰撞/包络 |
| A09 authored mount | 原名义T_CB=I；相对平移≤500 µm、转角≤1 mrad；root/agv一致性另查 | mobile native:30→readiness runtime `_mounted_checks:75,78` | 60硬检查；每个运动callback必须显式执行；generic writer仅记mount诊断，不足以替代 |
| A10 运动学一致性 | root/body≤10 µm/10 µrad；FK≤1e-4 m/rad；J与瞬时COM twist各分量≤1e-4（各自单位） | mobile native:26,399→drive runtime:167 | identity/root-body/FK/J/twist等各60；全程保留，不使用混合单位6D范数代替 |
| B01 base速度 | root/agv世界link-origin范数≤0.1 m/s、0.15 rad/s；实际比较各加5e-6 | mobile native:40→438 | 原运行0，59 CPU对；命令不使用比较allowance增额 |
| B02 pose增量 | 每原区间≤0.0008433333333 m、0.00126 rad =速度×1/120+双端pose allowance | mobile native:465→519 | 原运行0，59 CPU对；保留实际守卫及命令独立检查 |
| B03 native加速度 | 物理0.1 m/s²、0.3 rad/s²；双端速度allowance0.0012；原比较0.1012/0.3012 | mobile native:44,452→470 | 原运行0，59 CPU对；0.1012不是可用命令加速度预算 |
| B04 target tracking | root/carrier各自对reference≤500 µm/1 mrad；不能两者相加成为放宽门 | mobile native:30→521 | moving未实测；保留并另加敏感传播判据 |
| B05 native↔FD | 同对象同世界link origin，线≤0.0017 m/s、角≤0.0025 rad/s | mobile native:33、base profile:81→native:530 | 原运行0，59 CPU对；移动与停发逐区间保留 |
| B06 trust/command | anchor固定±5°；命令距硬限20 mrad；raw/累计误差≤35 mrad；step≤1.25 mrad；cmd dq≤0.15 rad/s | pose control:520,530,537→adapter:360 | 被动actual检查与本轮preview；不发joint时仍保留actual trust |
| B07 提交事务 | propose→position setter→velocity setter→两readback→同clock→commit→carrier target | pose control:546、adapter:380→transfer runtime:203 | 本轮纯preview，无真实提交；选择不进入此joint事务 |
| B08 旧完整机制资格 | 120tick，要求reference平移≥5 mm **且**旋转≥5 mrad | mobile native:541→538 | 当前2 mm纯平移不满足；明确NOT_RUN，不宣称完整机制资格 |
| C01 旧fresh readiness | root线/角范数各≤1e-4，连续2次，初始化最多4 | readiness runtime:12,23 | 旧60仅6…11合格；新motion-start独立提案，不改此门 |
| C02 PARK | root/carrier≤1e-4 m/s及rad/s；121样本/120新区间，final tracking500 µm/1 mrad，0提交 | carrier motion:58,184、kinematic carrier:441 | 挂载未建立；本次8停发不等于PARK |
| C03 scanner稳定 | joint abs(dq)≤0.01 rad/s；EE≤2 mm/0.25°；121样本且≥1s | pose control:28,626,644 | 当前不扫描，不要求移动全过程满足 |
| D01 旧局部输入 | 世界X5 µm；实际可表示4…6 µm；next carrier1 µm/1 µrad；旧raw传播>1 µm | transfer contract:22,56→runtime:222,230 | 挂载目标未建立；保留旧合同，新实验改用明确独立轨迹 |
| D02 旧短hold | 2停发区间，漂移≤1 µm/1 µrad，root线/角≤1e-4 | transfer contract:27→runtime:239 | 挂载hold未执行；不偷换为本次8区间观察 |
| D03 工程allowance | 单端pose5 µm/5 µrad、速度5e-6；双端位移10 µm | mobile native:34,466、base profile:39 | 合同比较预算，**不是厂家传感器分辨率/校准实测** |
| D04 旧局部预算 | init≤4、1次目标、1响应+2hold、drain≤4、physics≤11 | transfer contract:125→runtime:176 | 不沿用额度；新99预算须另审 |

FD门来源：线 `2·5e-6/(1/120)+0.5·0.1·(1/120)=0.0016166667`，上取0.0017；角对应0.00245上取0.0025。它们是比较预算，不能仅凭低速时native全0也落在此门内就宣布速度可用。

## 3. 60样本的已观测范围

输入为旧 `20261019_cr12_mounted_passive_settling/attempt_01/probe_trace.jsonl` 原raw，SHA256=`0e62670fb2382063a66342e4a30a26c3807da329899e110cd003a42085c27fd1`。本轮直接抽取，没有重跑旧审计或App。`states60.json/CSV` 保留全部原始向量、各参考点、getter packets、native targets、controller、checks与时钟。范围的范数/差分/余量为 CPU_RECOMPUTED；`state_ranges_interpretation.json` 明确原 `historical_ranges` 字段表示输入来源，不把新范数冒称原运行检查。

carrier全部60次同一B0=`[0,0,0.05299999937415123,0,0,0,1]`，原raw twist全0。agv/root却有非零残余，不能把该残余赋给carrier命令初速。每样本保留 root COM、root link、agv COM、agv link、carrier COM/link、所有body pose和twist，不能合并对象或参考点。

| 状态段 | root link线速度范数 m/s，min…max | root角速度范数 rad/s，min…max | 原readiness |
|---|---|---|---|
| c1，t=.008333333768 | .000107421839 | .000172424868 | FAIL |
| c6…11，t=.05000000261….09166667145 | .000041895736… .000086246862（max c11） | .000028747283… .000089487540（max c11） | 连续6样本，首次pair6/7 |
| c12…60 | .000098094931… .000169681154（c26，t=.21666667797） | .000118718914… .000247234502（c22，t=.18333334289） | c12回落后无恢复 |
| c60，t=.50000002608 | .000110884735 | .000158334563 | FAIL，末尾合格段为空 |
| 全窗极值 | min .000041895736；max .000169681154 | min .000028747283；max .000247234502 | 不能作为新安全上界 |

六轴首末向量如下（rad / rad/s）；每轴全窗口min/max及对应index/time见范围文件，没有丢弃原分量。

| 状态 | q（J1…J6） | dq（J1…J6） |
|---|---|---|
| c1 | [−3.4522473e−5,−1.4497415e−5,3.0614592e−5,−5.3603613e−5,2.0032476e−4,1.6431359e−4] | [−.00596811,−.00325905,.00660419,−.00718823,.03385907,.02355669] |
| c60 | [.00010457849,.00091344956,.00220020860,−.00023644854,.00222177431,−.00008886243] | [−.00102534075,−.00015450973,−.00076875527,−.00033136856,−.00023821350,.00049737492] |

最大abs(q)=.002293736674 rad；最大abs(dq)=.036533020437 rad/s（c2）；actual dq余量至少.213466979563 rad/s。controller `initial_q=previous=c1 q`、generation0；anchor为源码中固定initial_q的语义，**raw没有另一个叫anchor的字段**。最小trust余量.085003340518 rad，最大actual−initial差.002263122082 rad（c41）。六轴native position/velocity targets全60次均0；pre-PLAY authored position0、velocity fallback0，720项精确对照的旧证据保留。

| 轴 | 全窗max abs(q)，rad / c | 全窗max abs(dq)，rad/s / c |
|---|---|---|
| J1 | .000272860460 / c10 | .005968110636 / c1 |
| J2 | .000945372332 / c48 | .005563925952 / c17 |
| J3 | .002293736674 / c41 | .013221674599 / c6 |
| J4 | .000567116076 / c12 | .009479078464 / c4 |
| J5 | .002293393249 / c31 | .036533020437 / c2 |
| J6 | .000445597601 / c4 | .023556685075 / c1 |

相对c1的已观测位置漂移：carrier link/COM全0；agv link最大**0.450741609 µm**（c18，t=.150000007823），agv COM **0.540563016 µm**（c26，t=.216666677967）；root link/COM对应0.448990217/0.539637438 µm。root/agv旋转最大3.736811002e−7 rad的首次发生在c19。**link6 link/COM漂移却达3.137235336/3.784340132 mm**（c44，t=.366666685790），link5旋转最大.005283526876 rad（c42）。因此2 mm信号相对本条历史轨迹的基座背景有尺度分离，不能推广为压过整个机械臂所有点的背景，也不能把0.54 µm当未来漂移上界。

mount误差最大3.963787681e−7 m（c38，t=.31666668318），转角最大3.736811002e−7 rad（包含c60）；它们只描述被动观测，不证明未来运动约束传播。原禁止pair force全0 N，不把agv约26…31 N净力误报为禁止碰撞。完整包络fixed最小余量**0**，moving最小.059997387818 m；carrier包络最小.120000073846 m，扣contact offset后的collider最小分离.348244432637 m。

59个相邻样本对的原motion数值门离线比较均通过：同参考点native−FD线误差最大.000189643376 m/s（c23），角误差.000273643395 rad/s（c19）；native线/角加速度最大.006594897166 m/s²、.008737752427 rad/s²（均c3）。**旧runtime对这些motion分支的计数为0**，不能回写为旧运行PASS。raw漂移与逐参考点FD保留在 `states60.cpu_recomputed`；有限单条被动轨迹不提供统计安全上界，不与另一场运动直接相减作为严格因果证据。

## 4. 选择控制上下文与 fresh 启动谓词

### 4.1 原controller的真实首命令

`CommandIntegrator.propose`（当前 `_cr12_pose_control.py:485–564`）为：`q_cmd=float32(previous+2·DT·(q_ref−q_actual))`，`dq_cmd=float32((q_cmd−previous)/DT)`，DT为1/120。冻结当前actual为q_ref时误差为0，所以q_cmd回到记录previous。它不会自动把previous改为本次actual；actual dq参加检查，但propose没有新增速度阻尼项。

本轮用记录initial_q调用原构造器，只在生成的previous/trust/generation与记录**逐项完全一致**时重建副本；60/60 original check_actual+preview通过，未commit，preview前后状态完全一致，四个controller负例被拒绝。最大首target−native0为.000200324765 rad；首target−actual最大.002263122082 rad，累计命令误差余量.032736877918 rad。不能从这些CPU结果推导“发一次hold就消除残余角速度”。

原 `submit_hold` 顺序是position setter、velocity setter、readback两者、同clock保护、commit，之后才提交carrier。joint成功而carrier失败时原joint目标/commit事实已存在，不得回滚软件字段伪装没有发生。`freeze_q_ref`最多一次，不随actual滚动刷新。

**唯一选择：UNCHANGED_AUTHORED_TARGETS。**保持fresh读取并绑定的原author/native targets，controller在第一份fresh合法native样本只初始化一次，之后仅用于原actual/trust检查；不能在选中的准入tick重建anchor/previous。不freeze q_ref、不propose joint submission、不调两个joint setter、不commit。原PD、重力、接触仍在作用，不能称为arm完全静止。本分支改变控制上下文，需要显式新profile审阅，不能伪装成旧hold adapter参数接线。正常姿态保持在软件上可preview，但其真实首命令耦合并非本次需要引入的变量。

### 4.2 三个独立状态

`SOURCE_STATE_VALID`：当前原始native状态和参数、同源身份/clock/owner、full geometry/contact/mount、joint/dq/trust、运动学一致性全部通过。前一状态也必须独立合法；缺失、NaN、异常或来源不明均拒绝。fresh preplay/native targets冻结并精确一致，controller generation保持0，不硬编码旧App的零数组。

`MOTION_START_ADMISSIBLE`：上述两个相邻合法样本，加原速度/增量/native加速度/FD比较通过；fresh B0为原float32 XYZ、有限、每分量abs≤1 m，保持其实际quaternion；本次精确编译序列通过第5节全部检查，冻结同一个M0并通过原authored mount门。随后分别对X∈{carrier link,agv link}检查：

```
u0 = [0,0,0]       # 第一目标P0=B0；不拿agv残余当carrier命令初速
w0 = [0,0,0]
Aq = 0.02941398658447769 m/s²  # 包括整个允许坐标域的量化上界
eps_v = 5e-6 m/s; eps_w = 5e-6 rad/s
Aq + ||u0 - v_X||/h + 2*eps_v/h <= 0.1 m/s²
     ||w0 - w_X||/h + 2*eps_w/h <= 0.3 rad/s²
```

使用每个对象完整三维向量范数，不混合线/角单位。所得允许初始线速范数≤**.00057821680914 m/s**、角速≤**.00249000013039 rad/s**，是上述命令/残余/allowance分配的推导结果，**不是历史最大值乘系数，更不是已证明的动力学安全阈值**。这是保守兼容性预算；实际运动仍须逐步原守卫验证。fresh原点若超出分析坐标域或精确float32编译检查失败，拒绝本profile，不自动扩大域或门限。

`PARK_STABLE`：按原121样本/120区间、root/carrier1e-4及相应tracking判定，和本次8停发观察分开。新motion-start可在不满足旧PARK时成立，不能因此写成旧readiness已修复。

最多4个初始化completed，选择第一个满足**全部在线谓词**的边界，不等c7，不承诺哪个步一定成功。历史分类v2为c1缺前一合法样本；c2…60均满足候选条件，最小线性预算余量.049024276016 m/s²（agv）。这是59个旧状态的分类，不能作为任何历史/未来运动资格。`admission_checks_v2.json` 中当前和前一状态的保护来自已验证raw；未来必须调用原native完整guard，不能把replay helper或保存的PASS布尔值作为运行准入。

## 5. 唯一离散轨迹与量化检查

`D=.002 m, N=80, h=.008333333767950535 s`。世界+X、实际B0姿态恒定，`s(u)=10u³−15u⁴+6u⁵`，0≤u≤1。对k=0…80：`p_design[k]=p0+[D s(k/N),0,0]`；P81=P82=P80。所有实际提交P均先转换float32，再转float64作差：`u[k]=(P[k]−P[k−1])/h`、`a[k]=(u[k]−u[k−1])/h`。u0/a0为命令序列的零初值，实际残余由准入单独预算。

| 项目 | 确定值 / 结果 |
|---|---|
| 移动阶段 | 80区间，.666666701436 s；前半加速、后半减速 |
| 提交/观察 | P0身份目标1次+P1…P80移动80次+P81/P82重复2次=83次；随后8新区间0提交 |
| 物理边界映射 | observation row1消费P0；row81消费P80；row82/83消费两个重复；row84…91才是真正停发 |
| 测量窗口 | 91区间，.758333372883 s；准入B0是此前基准，不计为这91行 |
| 首移动增量 | 3.83337415144e−8 m，约38.3337 nm |
| 末移动增量 | 3.84170562029e−8 m，约38.4171 nm |
| 实际float32总位移 | .0020000000949949026 m，世界+X |
| 当前原点峰值命令速度 | .005622664173255 m/s；距原物理.1余量.094377335827 |
| 当前原点峰值命令加速度 | .025968809697305 m/s²；距原物理.1余量.074031190303；距额外半额命令预算.05余量.024031190303 |
| 当前原点最大位置量化误差 | 9.4994902569e−11 m；不是整个坐标域的误差上界 |
| 末两次提交 | ΔP81=ΔP82=0，u81=u82=0；a81=−.000553205552 m/s²，a82=0 |
| 首停发区间 | 命令延续最终位置，名义u=0/a=0；实际native不预设0 |
| 重复目标 | 当前原点仅k81/82增量0；其他fresh原点可能出现早/末重复，必须记录并重新检查 |

这证明离散末尾需要计入两次重复；不能由连续导数端点0直接声称a81也为0。首/末约38 nm低于1 µm消费比较门，不能独立证明每个微小增量都产生可辨识运动；辨识依靠中央窗口和整段2 mm传播。

对fresh abs(p0)≤1 m、轨迹各坐标abs<2 m，float32半ULP保守界ε=2^-24 m=5.96046448e−8 m。由差分有速度量化误差≤2ε/h=.000014305114 m/s，加速度≤4ε/h²=.003433227181 m/s²。连续解析amax=`10/√3·D/(Nh)²=.025980759404`，据此离散全域上界=.029413986584；速度上界=.005639304821。另在X=−1,−.5,−.002,0,.5,1六个float32原点实算通过，但六点本身不当作穷举证明。fresh仍编译全部序列检查最大值、中央witness余量、方向、停止项和表示性。

同一轨迹族只比较三项：

| D / N | 峰值v m/s | 峰值a m/s² | 中央FD扣双端10 µm/h后 m/s | 相对.0034 witness余量 |
|---|---|---|---|---|
| .5 mm / 60 | .00187361370 | .01153182118 | .000665291235 | −.00273470877，不选 |
| 1 mm / 60 | .00374722741 | .02306364236 | .002530582407 | −.000869417593，不选 |
| **2 mm / 80** | **.00562266417** | **.02596880970** | **.004408603594** | **+.001008603594，选定** |

这是否定前两项对**当前保守强速度证据**的余量，不证明它们在任何实验都不可用。旧5 µm不超过双端10 µm预算；旧100 µm单步在h下命令a约1.43999985 m/s²，远超原.1012比较门，不能直接拿来替代。补充fixture的float32实算为1.439999825656 m/s²，同样被拒绝。

## 6. 响应合同与误差预算

### 6.1 carrier消费与冻结mount传播

未来每次原owner读取真实carrier/Articulation getter，复制原数据后封存，再进行判定；setter返回和缓存target不作为actual。P[k]只在准入后的合法边界提交一次，预定下一个原物理边界读取，carrier与P[k]位置差≤**1 µm**、姿态差≤**1 µrad**。这是沿用旧局部消费精度的实验门，不声称厂家绝对测量精度。clock residual≤1e−12 s、同Stage/view/body/PLAY generation和owner连续，禁止事后换采样相位。

在准入基准只冻结一次 `M0=inv(T_C0)·T_A0`（A为agv body）。每步计算完整SE(3) `T_expected=T_C(k)·M0`，实际agv与expected平移误差≤**50 µm**、转角≤**1 mrad**。M0 identity/hash冻结；禁止每步重算参考吸收脱离。**另保留原authored mount≤500 µm/1 mrad及root/body10 µm/10 µrad门**，不允许冻结一个原本非法的初态。root、agv分开取证；本协议不宣称末端扫描器刚体平移。

位移比较涉及C0、Ck、A0、Ak四个位置端点，保留4×5 µm=**20 µm**工程allowance。旋转造成的参考点项按`2 sin(5e−6)·||M0.translation||`计；历史CPU基准lever=.330564424753 µm，对应约3.30564425e−12 m，50 µm预算仍余约**30 µm**实验储备。fresh必须重新计算lever和正余量，不硬编码历史值。这个储备是可接受实验误差分配，不是PhysX跟踪精度预测。完整SE(3)计算实际旋转效应，不能只比较三维平移而遗漏lever。

末端还要求carrier实际总位移与本次编译的float32 D一致于消费门、carrier及agv均沿+X，`gain=Δx_agv/Δx_carrier ∈[.9,1.1]`；两者lateral位移≤50 µm。50 µm冻结M0条件比2 mm×10%=200 µm gain误差更严，两者用途不同并同时保留。旧500 µm tracking单独能接受15% lag（300 µm），新增判据拒绝。原geometry更不能代替传播：实际CPU测试carrier+2 mm、agv不动时几何仍PASS。

### 6.2 同参考点native速度证据

carrier、agv、root分别保留world COM raw twist、原COM→link结果、同点相邻pose FD、native−FD。原线.0017/角.0025门全段保留。固定**target k39…42（observation row40…43）**，对carrier和agv分别要求：

```
actual_FD_world_x >= .0034 m/s
||native_link_linear - same_link_FD_linear|| <= .0017 m/s
```

两条件推出native_world_x至少.0017 m/s；native全0无法通过。中央最小命令FD=.005608603531，扣双端5 µm/h后的下界=.004408603594，尚有.001008603594余量。该位置预算没有覆盖任意高频跟踪误差；实际固定窗口FD不达标时即实验失败，不能换到更好区间或放宽门。准入时应对fresh量化序列重新做同样检查。

两个NOMINAL_MODEL正例分别采用区间FD一致的速度、解析曲线端点速度；后者最大native−FD=.000108218296 m/s<.0017，说明判据不强迫native精确等于区间FD。二者只是明确相位的条件模型。历史独立carrier raw metadata的reference/units曾为UNKNOWN，不能从零速度辨认移动时语义；当前provider的COM/link换算源码已确认。未来应在同一原callback记录实际API、view、reference、单位及phase，并以实际向量检查；不能平滑、重采样、注入速度或事后移动观察点。真实相位仍为RUNTIME_UNVERIFIED，届时不兼容则速度资格不成立。

### 6.3 停发观察

row83已消费最后重复目标后冻结停发基准；row84…91八个新物理区间，不再提交任何carrier/joint目标。carrier/agv相对各自停发基准漂移≤**50 µm/1 mrad**；原actual速度、增量、加速度、FD、contact、joint、geometry及两个mount检查继续执行。旧1e−4每样本结果并列记录，不作为本短观察的成功条件、不删除其FAIL；未满足完整121样本协议就不写PARK_STABLE。

## 7. CPU执行结果与拒绝反例

**控制**：60个原controller副本preview通过，4个故障输入拒绝，无state mutation/commit。**名义几何**：60套历史q/geometry×83个量化平移=4,980次条件模型检查，通过原几何函数；使用raw已封存的hull/collider bounds，未加载USD或Kit。共同左乘平移保持body-fixed包络，最小余量见第3节，arm最小world Z=1.239998486293 m。fixed余量0合法，不能宣称全部严格正。该检查不预测未来q、不保证离散边界之间的连续碰撞安全。

**准入v2**：旧c2…60分类通过，c1因缺前一状态拒绝；8个负例全部拒绝：agv残余过大、独立carrier残余过大、目标改变、错误phase、不安全mount、controller generation改变、pair时间+1 ns、前一geometry FAIL。另0.01 N允许接触正例通过，保持原≤0.1 N而非偷偷收紧成0。

**响应**：两个91行条件模型正例通过，17个主负例如下；补充3个旧输入模型另行拒绝。负例保留全部原始输入描述、具体failure gate和有限失败明细，没有只写“应当拒绝”。

| 主负例 | 实际CPU结果 / 关键拒绝门 |
|---|---|
| carrier按目标，agv始终不动 | REJECT；固定M0误差终点2 mm、gain0、agv中央FD不足 |
| agv仅旧被动量级变化 | REJECT；固定M0、gain及中央FD不足；不称跨运行背景相减为因果证明 |
| 方向相反 | REJECT；正向位移、gain、固定M0、中央FD |
| 幅度只有一半 | REJECT；gain、固定M0、中央FD |
| submitted cache冒充actual | REJECT；actual source / not_command_cache |
| native clock滞后 | REJECT；before/after clock |
| Stage身份错误 | REJECT；identity |
| body身份错位 | REJECT；identity |
| 每步重新计算M0 | REJECT；frozen_mount_not_recentered及真实固定参考误差 |
| pose变化但三个对象native速度全0 | REJECT；carrier/agv/root native↔FD（中央FD>.0056） |
| 真实callback重入 | REJECT；depth / true_reentry |
| owner token不连续 | REJECT；owner_token |
| native velocity reference UNKNOWN | REJECT；carrier_native_reference；不能授予速度资格 |
| 缺失原hard checks | REJECT；original_hard_checks_required |
| 停发窗口继续提交 | REJECT；submission_count/index |
| 停发后共同漂移 | REJECT；carrier/agv漂移及原加速度守卫 |
| 原mount/tracking允许的15%滞后 | REJECT；固定M0与gain |

补充3例：5 µm单步、agv不动时旧mount误差仅约5.2425 µm且旧FD可能放行，但新gain/witness拒绝；100 µm单步模型被原加速度门拒绝；5 µm沿83提交节奏也因gain/witness拒绝。输入、输出均标为synthetic/NOMINAL_MODEL，不写入旧raw或历史结果。

CPU协议中的baseline clock0、owner1…91是**相对窗口索引**。未来须绑定fresh绝对clock/owner起点，不重置真实时钟。`source_class/is_command_cache/identity`等标签的负例只证明检查逻辑；实际来源真实性必须由现有受控getter、view身份、立即copy和owner调用链保证，不能接受任意自称native的字典。baseline与前一状态的完整合法性由独立准入负责；missing/异常/nonfinite在实施中必须fail closed。

fixture中的`source_state_valid=True`是已通过其他硬检查的条件前提，这17例没有模拟完整接触/native认证故障集。原结果字段`park_old_1e4_pair_pass_count=8`实际统计**8个合格观测**，不是8个连续样本对；该字段名保持原输出，本文按真实计算含义解释，不用于PARK资格。

## 8. 明确的合同改动与最小实施里程碑（本轮不执行）

| 旧定义 | 候选定义 | 理由 / 风险 / 验证 |
|---|---|---|
| fresh两次root线/角≤1e−4 | 两个SOURCE_STATE_VALID+原相邻motion门+双对象完整残余预算 | 区分停车与有限运动启动；预算不是动力学保证，fresh实际逐步验证 |
| freeze/current q_ref后joint hold | 原authored targets不变，controller仅检查actual/trust | 隔离carrier传播；原drive仍可能激励关节，dq/geometry不删 |
| 5 µm一次提交/2短hold | 2 mm、80移动+身份1+重复2、8停发 | 增强可辨识性且控制加速度；消费节奏/次数需新profile |
| 旧短hold1 µm/1 µrad+1e−4 | 新短观察50 µm/1 mrad并保留原动态硬门，旧PARK另列 | 是不同实验合同，不冒称旧hold或完整PARK通过 |
| 局部传播>1 µm/原500 µm tracking | 固定M0≤50 µm、gain[.9,1.1]、中央FD/native证据 | 拒绝不动/lag/pose-only；可能被真实约束误差或速度相位拒绝 |
| 旧120tick同时≥5 mm/5 mrad机制 | 本次只做2 mm纯平移诊断 | 不能满足或替代旧完整机制/NAV/PARK资格 |
| 原≤11physics局部探针 | 独立最大99physics、单次PLAY | 预算与状态机语义改变，须明确批准；旧额度不继承 |

建议只实施一个私有新profile（名称待实施统一，不在本轮注册）：复用原mounted scene/参数核对、原NumPy native adapter/数据读取、原drive目标捕获、mobile numeric/geometry/envelope函数、sequential legacy owner、当前compact raw封存与严格hydration、role-aware closeout。不得更改mount、PD、gravity、sleep、mass/inertia或collision。

需要的最小改动分为：

- **语义改动，须审阅**：新增三态准入；新“原targets不变”分支；多区间输入队列；固定M0/中央窗口/停发计数；明确通过与失败终点。旧compact被动profile的`acquisition_window_complete`含`_zero_writes()`条件，不能原封套用到新83提交分支：应独立定义目标before/return/消费链、83次提交与91测量行及8停发完整性，joint/其他状态写入仍必须0；复用封存机制不等于复用旧业务成功谓词。旧profile和旧Q不重写。
- **记录/参数接线**：D/N/h/阶段上限、float64设计与float32实参、before/return/exception、actual getter副本及原source/clock/owner、逐项门与余量、frozen IDs/hash、目标native readback、原readiness并列结果。不得用摘要字段代替raw事实。
- **setter白名单**：唯一业务运动setter为已有rigid carrier `set_kinematic_targets` NumPy/CPU兼容路径，每个合法owner边界最多一次、仅83次协议提交；实际签名/返回/消费沿现有路径。运行中joint position/velocity setter均0次，root pose/velocity/外力/状态覆盖均0次。原scene构造仅复用已接受author，不借此新增物理参数写入。
- **fresh重新准入**：原view配置/targets实读；两个合法连续状态；初始B0/q/dq/native twists、M0从本App冻结；完整编译所有float32目标并检查全域及实际序列预算、中央witness与末尾；最大4初始化区间内不成立则0业务target封存退出。

| 建议阶段 | 有界上限 / 计数 |
|---|---|
| App constructor | 180 s；不以restart自动继承预算 |
| Stage准备 | 120次update / 120 s，先到者为限 |
| PLAY readiness | 一次PLAY，240次update / 120 s；不得无限等待 |
| 初始化physics | 最多4，足够两个合法状态就按谓词决定；不另加60步等待 |
| motion测量 | 83目标消费区间 + 8停发区间 = 91；已消费P0也计数 |
| drain | 最多4，单独标识，不计入成功运动/停发样本 |
| 总physics | ≤4+91+4=99；仿真时间上界.825000043027 s |
| App/进程树墙钟 | 每App tree≤900 s；closeout≤60 s，其中末5 s留监督回收 |
| 正常/工程恢复建议 | 正常1 App；至多3 App/2700 s仅为未来另审工程恢复封顶，业务/数值失败不自动重试 |

**以上是建议预算，不是本轮运行授权。没有创建attempt、预算账本或App运行命令。** CPU命令只见第9节。

首次拒绝在写目标前锁存原因，封存已取得raw后结束。中途失败先锁存禁止后续业务提交，再记录最后一笔target的before、返回/异常、参数、owner/clock、是否有合法消费观测；抛异常也不能反推“未写入”。已接受target可能仍保留在kinematic backend，公共 `set_kinematic_targets` 包装没有cancel/rollback契约；不能重写B0或补一笔“刹车”冒称撤销。

原arm author的drive继续作用至timeline停止；停发本身**未证明安全停车**。沿当前`_cr12_compact_closeout_runtime.py:242–290`顺序，在合法owner内完成endpoint（仅成功且可读时）、持久化raw前缀与`probe_sealed`，再queue stop；异常保留有效前缀和部分事实，不伪造完整endpoint，封存失败记EVIDENCE_SEAL_INCOMPLETE。释放owner后才由原主流程flush实际stop、至多4个已声明drain边界并走role-aware关闭。stop/drain只追加关闭事实，不改变已封存的采集窗口。真实重入、身份/clock失效、native异常、硬保护失败、部分提交状态不明都要求结束当前App，不在同App reset/rebuild恢复；不得新建view继续探测。选定分支无joint提交；若后续另选正常hold，joint成功/carrier失败必须保留已commit事实，不能回滚controller制造完整事务假象。

`IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF`只用于整个App立即退出，**不用于普通episode reset/rebuild**。复用最新compact evidence的原始前缀/严格hydration/summary绑定，不重复4步关闭资格、不生成巨大summary。分别报告输入/原始事实、carrier消费、CR12传播、native速度、停发观察、过程退出；某层FAIL/UNKNOWN不得被closeout PASS或setter返回覆盖。新的运动保护效果、消费后的停止行为、完整91区间与关闭组合仍需真实验证。

## 9. 本轮文件、CPU命令、修复与完整性

新增仅本主报告、R下CPU脚本/参数/结果，局部更新TASK_PROGRESS和REPORT_INDEX。未修改任何E/生产模块或正式Q。源/直接历史输入hash在分析前后绑定；当前读取的安装 tensor API仅静态读取，未import原生模块。无USD读取、GPU/CUDA运算、Kit、physics或native setter调用。

实际CPU调用形式如下，工作目录均为仓库根；这些是本轮离线命令，不是后续App启动步骤：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B -c "import sys; print(sys.executable)"
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261019_cr12_motion_codesign/repro/freeze_inputs.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261019_cr12_motion_codesign/repro/extract_state_ranges.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261019_cr12_motion_codesign/repro/preview_control_handoff.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261019_cr12_motion_codesign/repro/design_trajectory.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261019_cr12_motion_codesign/repro/check_nominal_geometry.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261019_cr12_motion_codesign/repro/check_response_criteria.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261019_cr12_motion_codesign/repro/check_response_phase_variants.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261019_cr12_motion_codesign/repro/bind_response_current_sources.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261019_cr12_motion_codesign/repro/final_integrity.py
```

这些脚本以独占创建方式保留证据；已有结果不应通过原命令覆盖。最终语法检查对本轮脚本调用`py_compile`，pyc限R内；安全import检查只调用无main副作用的分析模块，禁止omni/carb/isaacsim/isaaclab/torch/pxr导入。本轮没有运行旧Q全套或历史关闭资格。

必要修复已留 `repair_journal.jsonl`：初次轨迹脚本试图赋只读`controller.previous`，AttributeError后停止；改成原构造器并精确比对记录字段，不reset状态。已生成CSV保持字节一致。随后独立复核发现pair时间1e−8过松、contact恰0过严及未检查前一状态；按原1e−12/≤0.1 N及双合法状态修复，增加针对性反例后v2通过。`trajectory.json/admission_checks.json` v1保留，**当前权威为v2**；目标序列完全相同，响应结果另用绑定sidecar核对当前生成器。`constraint_audit.candidate_review`早期使用当前原点的.0006069266初速预算，是名义中间计算；最终采用包含全域量化误差的更保守.000578216809，不混用。

最终 scoped完整性结果由 `final_integrity.json` 给出：保护26个起始相关源码、17个直接历史输入及实际读取的补充源码/安装API，HEAD/index/真实user.config保持；没有全仓/全部安装/全部资产hash库存。资产未读未写，不虚称重哈希30资产。TASK_PROGRESS旧正文完整保留，REPORT_INDEX只改当前CR12入口并保留限定接受前置。logs受当前ignore规则影响，仅本机可取，不暗示新checkout自带这些证据；未修改ignore或Git index。

## 10. 辅助证据对应表

以下以本报告相对路径链接到必要证据；生产路径/符号见第2节与机器表。新结果等待GPT/用户审阅，至此停止，不继续实施。

| 结论/检查项 | 文件位置 | 关键字段或定位 | 用途与限制 |
|---|---|---|---|
| 原始绑定/工作区基线 | [baseline.json](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/baseline.json) | source/history hash、HEAD/index、config、起始dirty | 仅直接相关输入 |
| 25项用途/源码调用 | [constraint_audit.json](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/constraint_audit.json) | constraints、definitions、actual_callsites | SOURCE_CONFIRMED；早期candidate_review非最终预算 |
| 60样本原向量与重算 | [states60.json](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/states60.json)、[CSV](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/states60.csv) | sample/native_getter_packets/controller/cpu_recomputed | 保留参考点；不伪造新运动 |
| 分段/极值 | [state_ranges.json](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/state_ranges.json)、[字段解释](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/state_ranges_interpretation.json) | first/ready/relapse/end/full、component index/time | 历史范围不是安全界 |
| 控制衔接 | [control_handoff.json](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/control_handoff.json) | 60 preview、source anchors、negative cases | 原纯CPU函数，无真实提交 |
| 最终轨迹 | [trajectory_v2.json](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/trajectory_v2.json)、[trajectory.csv](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/trajectory.csv) | 全部83float32 target、91行、端点/量化预算 | DESIGN_PROPOSAL，fresh重新编译 |
| 最终准入 | [admission_checks_v2.json](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/admission_checks_v2.json) | 60分类、8负例、0.01N正例、budget | 旧状态分类，不是新资格 |
| 名义几何 | [nominal_geometry.json](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/nominal_geometry.json) | 4980条件检查、不动agv反例 | NOMINAL_MODEL，非PhysX预测 |
| 响应/关键故障 | [response_checks.json](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/response_checks.json)、[phase variants](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/response_phase_variants.json) | 17+3负例、两种速度正模型 | 真实CPU执行的人工fixture |
| 普通工程修复 | [repair_journal.jsonl](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/repair_journal.jsonl) | 首次异常、v1→v2修复 | 不覆盖旧成功/失败输出 |
| v2响应来源绑定 | [response_current_source_binding.json](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/response_current_source_binding.json) | 五数组逐字节一致、判据源码未变、M0解释 | 保留旧响应输出，绑定当前生成器；不声称未保存的旧函数文本hash |
| 最终保护/语法/导航 | [final_integrity.json](../../../../../../../../logs/scan_assignment/20261019_cr12_motion_codesign/repro/final_integrity.json) | source、history、config、HEAD/index、links、compile/import | 本轮最终scoped检查 |
| 直接前置 | [紧凑封存/4步关闭](CR12_COMPACT_SEALING_AND_NATIVE_CLOSEOUT_RECOVERY_REPORT.md)、[60步被动观察](CR12_MOUNTED_PASSIVE_SETTLING_WINDOW_REPORT.md)、[drive目标](CR12_MOUNTED_NATIVE_DRIVE_TARGET_EVIDENCE_REPORT.md) | 原raw/关闭分层与旧FAIL | 仅沿用用户限定接受范围 |

最终结果：**JOINT_DESIGN_AND_CPU_CHECK_COMPLETE；CANDIDATE_FEASIBLE_UNDER_STATED_ASSUMPTIONS。** 实施与真实运动验证待独立审阅授权；mounted motion、readiness修复、完整PARK/NAV及新App资格均未建立。
