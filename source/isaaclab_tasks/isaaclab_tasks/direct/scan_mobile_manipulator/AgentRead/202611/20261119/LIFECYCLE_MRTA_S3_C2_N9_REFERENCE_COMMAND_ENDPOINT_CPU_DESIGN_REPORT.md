# S3-C2-N9 — 参考、命令与终点一致性的最小方案及CPU原型

状态：**CPU原型与方案评估完成；整段方案未成立，等待GPT审阅**。首选方案为“名义参考增量＋上一参考的DLS误差反馈”，按现有运动界限重新定时，量化后统一生成位置/速度目标；终点以连续位姿桥接回原始world goal。没有更换任务、站位、真实goal或监测对象。

首选命令律在明确的理想执行模型中显著降低了参考跟踪误差，**但不能交付为已解决的完整方案**：有限终点候选无一满足原2mm/.25°精度；保留原不合格q1进行诊断递推，两机均在终点前被原关节余量检查拒绝，仍距真实goal约64.3/32.6mm。终点桥接与保持没有执行到，不能用前段改善宣布通过。当前最小下一步是核对固定任务/站位/关节边界下的完整目标位姿解及边界表示一致性，而非立即接入控制器或放宽检查。

App=0，Native Physics新增=0，原生getter=0，生产代码/配置/生产测试预期修改=0，训练/optimizer/checkpoint操作=0，Git写操作=0。原型仅在本轮logs目录，生产入口不导入它。

## 1. 输入、源码身份与证据范围

依据 [N8归因报告](LIFECYCLE_MRTA_S3_C2_N8_ARM_POSITIONING_DIVERGENCE_OFFLINE_DIAGNOSIS_REPORT.md)、[N7原生报告](LIFECYCLE_MRTA_S3_C2_N7_LAYOUT_B_FIRST_REQUEST_NATIVE_RETEST_REPORT.md)及适用AGENTS和当前导航。

以下路径相对 `E:\Project\IsaacLab_HARL`：

- `D9=logs/scan_assignment/20261119_s3_c2_n9_reference_design/repro`。
- `D8=logs/scan_assignment/20261119_s3_c2_n8_arm_diagnosis/repro`。
- `G7=logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_n7_layout_b`。
- `ENV=scripts/environments`。

起始branch=main，HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，index=[]，工作树93条。N8所绑定的238个N7源码输入仍一致；没有用变化后的生产实现解释旧数据。使用N8保存的Physics1025实际r0/r1接管q/dq、actual base、继承controller previous/limits，以及原Scanner world goal；r2无同等级原生初态，本轮不纳入控制/IK验证。

模型仍为任务模块 `assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf`，SHA256=`7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9`。米/rad/rad·s⁻¹、joint1–6顺序、WXYZ姿态转换、EE→Scanner的原T_ES保持一致。N7 raw未重新解码；所需输入均来自D8已选记录与G7冻结小文件。

## 2. 原20秒参考的全段精确核对

使用未四舍五入q0/q1。五次律 `h(u)=10u³−15u⁴+6u⁵`，`q_ref=q0+h(t/T)(q1−q0)`，其解析速度峰值在u=.5：`1.875(q1−q0)/T`。T=20s，峰值时刻10s；120Hz离散步长在第1200附近达到峰值。

| 关节 | r0有符号峰速(rad/s) | r1有符号峰速(rad/s) | 原命令速度界限 |
|---|---:|---:|---:|
| joint1 | −.0458941252 | −.0061758743 | ±.15 |
| joint2 | .1399103289 | .2177608895 | ±.15 |
| joint3 | .1640869842 | .0679507909 | ±.15 |
| joint4 | .2249930330 | .0328406457 | ±.15 |
| joint5 | −.2846734582 | −.2846734494 | ±.15 |
| joint6 | .1975872161 | −.0347938212 | ±.15 |

joint5最大未量化相邻步长：r0 .0023722777198438294 rad、r1 .0023722776469023987 rad，均超过.00125 rad；float32量化后两者最大步长均为.002372264862060547 rad。joint5解析最大加速度约.04382835 rad/s²，仅作为变化率诊断，未新增加速度门槛。

仅使这条原关节曲线峰速≤.15，T至少为37.9564611s（r0）/37.9564599s（r1），还没有为反馈保留余量，已超过原26s定位总窗口。GPT关于约.285 rad/s的估算得到原数据确认；这是**模型参考峰值，不是N7原生实测峰值**。

N7前372步未触限、原整条关节参考不能直接满足现有命令限制、其他关节分支可能实现同一笛卡尔路径，是三个不同结论；本轮不据此宣布任务全局不可达。

## 3. 有限终点候选

沿用原bounded least_squares、相同完整SE(3)残差、原q0/base/goal、每次max_nfev=500及原求解收敛设置。先检查7个有来源的seed：原q0±.001 joint3、旧解ZYZ腕翻转、旧解肘反射及其腕翻转、两种±90°肘构型；发现这些未覆盖相反基座朝向后，仅补两个旧构型的相反基座反射，随后停止。共每机9个不同seed，无随机/无界搜索；最终脚本第二次执行复算前7个，实际两轮为14+18次求解，不伪称只调用18次。

腕/肘反射只是几何来源明确的初值，考虑实际连杆偏移后并非解析等价IK证明。超出求解器合法范围的seed仅投影到原边界内作为初值，完整seed/投影/求解器状态/输出均保存；没有把投影当实际命令。候选比较以原2mm/.25°位姿精度为局部CPU依据，再在满足者中选最大关节行程较小者；不是新增生产全局IK准入或Pair Mask。

| seed | r0位置残差(mm) | r0姿态(rad) | r1位置残差(mm) | r1姿态(rad) |
|---|---:|---:|---:|---:|
| original_minus | 64.294073 | .076551749 | 32.635294 | .038024791 |
| original_plus | 64.294087 | .076551738 | 32.635293 | .038024792 |
| old_wrist_flip | 64.294149 | .076551886 | 75.468742 | .020696760 |
| old_elbow_reflection | 73.040359 | .084043771 | 56.964608 | .005603855 |
| old_elbow_reflection_wrist_flip | 69.496757 | .007082304 | 56.028756 | .082020772 |
| elbow_-1_90deg | 69.496757 | .007082309 | 56.964608 | .005603855 |
| elbow_1_90deg | 64.294087 | .076551738 | 32.635294 | .038024792 |
| opposite_base_saved | 64.294158 | .076551878 | 32.636201 | .038025546 |
| opposite_base_reflected | 131.776717 | .085517226 | 56.964608 | .005603855 |

两机eligible候选均0、chosen=null。候选最大绝对关节行程约2.946–3.037rad；仅按.15rad/s计算的五次最短时间约36.828–37.957s。即使只选行程最小，也仍有明显真实goal误差。原两个seed的solver_success/ftol只是求解器终止事实，不替代实际目标精度。

**诊断递推继续使用原N7选中q1，明确标记 `ORIGINAL_UNQUALIFIED_ENDPOINT_DIAGNOSTIC_ONLY`。它不是首选方案的合格终点，不把FK(q1)重命名为扫描goal。**完整候选q、关节余量、行程和求解状态见 `D9/candidates.json`。

## 4. 首选命令方案、单位与时序

设n号命令在当前已完成Physics边界提出，当前实际关节为q_actual,n−1，继承的上一条已下发命令为p_n−1。R_n为下一间隔结束应比较的Scanner参考。D(q_actual,R)表示原numpy_dls_actual输出减去q_actual，单位rad；仍使用λ=.01、当前actual base/EE与当前Jacobian。

### 4.1 名义运动与校正分离

关节参考阶段：

```text
delta_fb = D(q_actual,n−1, R_n−1)               # 对已过去参考的误差，rad
delta_nom = q_ref(n) − q_ref(n−1)             # 名义运动增量，rad
q_unquantized = p_n−1 + delta_nom + 2/s × DT × delta_fb
q_cmd = float32(q_unquantized)
dq_cmd = float32((float64(q_cmd) − float64(p_n−1)) / DT)
```

反馈使用R_n−1，名义运动只在delta_nom出现一次。没有把“朝R_n的DLS修正”与完整名义增量重复叠加，没有删除1/60反馈系数或把增益乘60。没有直接全量下发q_ik。每步actual进入反馈，previous只在成功commit后更新。

终点位姿桥接阶段没有可直接相减的关节参考增量，因此采用同一actual、同一J下的 `delta_nom=D(q_actual,R_n)−D(q_actual,R_n−1)`，然后加上原 `2×DT×delta_fb`。这把DLS输出中的既存误差从名义移动项扣除；它是局部一阶近似，仍需完整命令边界检查，不宣称对所有位姿运动精确逆解。保持阶段R固定为真实goal，delta_nom=0，继续原增益反馈。

proposal→position/velocity写入→精确readback→commit→下一Physics反馈顺序不变。监测该笔实际Scanner与R_n，同时始终核对原world goal；不让monitor只看q_cmd自身。速度使用量化位置差分，不用另一套解析dq_ref冒充实际速度目标。

### 4.2 复用原限制，不额外验证未下发中间命令

原型复用原 `_check_actual` / `_command_limits` / `_proposal_limits` / `CommandProposal` / `commit`：actual关节与.25rad/s、DLS绝对候选硬限位余量.02rad、raw_delta≤.035rad、最终命令相对actual≤.035rad、相邻命令≤.00125rad，量化前后均检查；最终dq_cmd≤.15rad/s。NO_INITIAL_ANCHOR_BOX保留。

第一版原型曾调用原 `propose` 获得反馈delta，同时检查了其未下发的“仅反馈中间命令”。复核后移除该冗余检查，只保留输入合同与实际最终FF+反馈命令检查；命令公式不变。仅重跑两条受影响首选递推，四条未变基线复用，初次结果保存于 `prototype_first_pass.json`。生产源码和判据未修改。

### 4.3 起点、终点及保持

起点保留N8实际q0与继承previous差异（两机最大约.002119rad）；不回零、不覆盖previous、不把actual改成previous。五次参考从实际q0缓起，误差反馈负责接管偏差。原型最初命令仍连续于继承previous。

名义关节段结束时参考取FK(q1)，而不是突跳到goal。其后用1秒五次时间律做位置插值与SO(3)相对旋转插值，连续连接到**原始真实goal**，首尾速度/加速度为零；剩余5秒用于原最终收敛/稳定观察，合计沿用6秒末段时长作为本轮规划选择，非新增硬停止阈值。若合格q1仅有容许范围内数值残差，也不要求浮点精确等于goal。

原.03m/5°连续12笔监测、原2mm/.25°真实goal精度、dq≤.01rad/s、121笔且跨度≥1秒稳定、终段每秒10%进展与到位后逐笔hold检查均保留。原型只是把final_phase/总窗口改为所提时间表；生产时间合同未动。当前无合格终点，桥接能否满足关节/命令限制和真实保持**尚未建立**。

## 5. 时间选择与预算影响

原raw修正上限.035rad、反馈增益2s⁻¹给出每关节反馈速度保留量.07rad/s。对|q|<4rad的float32命令，按一ULP `2⁻²²/DT=.0000286102295 rad/s` 留量化余量。名义关节峰速规划为：

`v_nom=.15−.07−2⁻²²/DT=.0799713897705 rad/s`。

这是一项明确保守规划选择，未收紧生产速度门槛；不声称实际反馈总会用满.07。五次轨迹时间 `T=ceil((1.875 max|q1−q0|/v_nom)/DT)×DT`，对当前诊断q1两机均为71.2s（8544步）。这保证关节名义增量的余量来源，但不单独证明完整反馈命令、终点桥接或所有状态可行；递推仍逐笔检查。

规划reference末端为72.2s（含1s桥接），定位总窗口77.2s/9264步。比现有26s/3120步多51.2s/6144步，**不能直接沿用当前生产预算**。本轮没有改预算或把CPU超时改写为现有合同通过。

| 项目 | 当前合同 | 若对r0/r1采用本次诊断时间表，r2暂保留原预算 | 若将相同窗口统一用于三机（仅条件估算） |
|---|---:|---:|---:|
| r0/r1定位上限 | 3120 | 9264 | 9264 |
| 普通request / 含completion tail | 3961 / 3972 | r0/r1为10105 / 10116 | 各机10105 / 10116 |
| H / Collector K | 9972 / 831 | 11148 / 929 | 16116 / 1343 |
| source / total Physics | 9976 / 9980 | 11152 / 11156 | 16120 / 16124 |
| source robot rows | 29928 | 33456 | 48360 |

推导沿用原 `ceil(max(route_cap+120+request_tail)/12)×12`：r0/r1 route_cap903，r2为5870。只扩r0/r1时最大 `903+120+10116=11139`，取D12整槽为11148；若r2也扩，最大16106，取16116。后一列没有r2原生初态或端点验证支撑，不是获准部署预算。

最小联动范围包括profile定位/参考时间、session定位/request上限、scenario的H及其冻结身份、Collector容量/source/Physics上限和最终阶段起点；不应只改一个20秒常数。当前较大的joint/getter等资源cap应按实际调用计数复核是否已覆盖，不机械给所有cap加同一倍数。Horizon/terminal/Reward语义不变。

业务Physics资源与墙钟不同：本轮不延长fixed5s、watchdog、constructor、PLAY/owned或closing预算，也不能保证新时长在旧墙钟预算内完成。需待可行终点与生产方案审阅后单独确认，不能用CPU执行耗时推定Native墙钟。

## 6. CPU原型、模型与局部接口

所有新状态由候选自身上一条命令递推：`q_next=q+.5(q_cmd−q)`，`dq_next=(q_next−q)/DT`。这是时间常数为一个控制tick的隐式Euler理想位置伺服；它允许一个tick量级跟踪偏差，保留最初actual/previous差异。系数.5是该明确模型的定义，未从N7拟合或扫参。原律与首选使用相同模型。

模型不含Isaac驱动、力矩/重力、接触/碰撞、基座变形、通信和Camera；不模拟真实速度端口的独立动力学。模型只读取q_cmd推进状态，dq_cmd作为一致性与边界输出核对；因此即使通过也不证明双目标原生驱动必然通过。`guards_passed=True`只表示本CPU模型的数值检查，没有把缺少几何/接触模型写成真实安全通过。

每步按**新q**由原URDF重新计算全部body FK和六列COM Jacobian，再由原adapter转为base-frame EE Jacobian，使用原DLS函数；没有冻结某一笔J沿用全段。CPU sample明确标记为非原生来源。

46组N8选点的局部接口核对：原DLS与旧命令/readback精确一致；解析COM Jacobian对原生J的最大线性项差1.37633e−6、角项差8.83768e−7，均在原adapter检查容限内；换解析J后DLS关节输出最大差7.98862e−7rad。候选局部新命令46组均通过检查，但这些仍使用原N7 actual，只能证明接口/局部计算，不是新闭环。全段三类运行均改为自己的递推状态。

## 7. 全段尝试结果与未完成阶段

原型规划到参考末端及保持，遇原检查失败即保存第一失败并停止，不伪造未执行状态。下表是CPU结果，不重写N7的Physics1397首错。

| 机器人 | 命令/参考设置 | 已提交步数 | 首个失败local_step / s | 原条件 |
|---|---|---:|---|---|
| r0 | 原律、原20s参考 | 372 | 373 / 3.108333 | raw DLS修正>.035rad |
| r1 | 原律、原20s参考 | 363 | 363 / 3.025000 | DIVERGENCE，连续12笔 |
| r0 | 原律、与首选相同71.2s定时 | 2673 | 2673 / 22.275000 | DIVERGENCE |
| r1 | 原律、与首选相同71.2s定时 | 2527 | 2527 / 21.058333 | DIVERGENCE |
| r0 | 首选、71.2s定时 | 8508 | 8509 / 70.908333 | 最终命令硬限位余量 |
| r1 | 首选、71.2s定时 | 8508 | 8509 / 70.908333 | 最终命令硬限位余量 |

原律与N7失效步不完全一致是模型差异，未要求理想模型复现原生逐值误差。原律仅减速仍失败；增加正确时序的名义运动项显著改善模型跟踪，但两个首选运行均 `complete=false`、`reached=null`，不是全段PASS。

首选已提交前缀峰值如下，未将未执行末段计入统计：

| 量 | r0 | r1 |
|---|---:|---:|
| raw_delta(rad) | .002068359 | .002067972 |
| 命令相邻步长(rad) | .000666380 | .000666380 |
| dq_cmd(rad/s) | .079965591 | .079965591 |
| actual dq(rad/s)，首步接管 | .127162514 | .127145200 |
| 命令与下发前actual差(rad) | .002119375 | .002119087 |
| 参考位置误差(mm)，step6接管 | 2.680712 | 2.680130 |
| 参考姿态误差(rad)，step6接管 | .004684233 | .004683380 |

完整每步q/dq/命令/增量/误差序列保存在两个 `r*_preferred.npz`；逐步递推到8508，不只展示原372步。

末个已提交边界70.9s：r0参考误差约.000406mm、2.93e−6rad，但真实goal误差64.294389mm、.076551679rad；r1参考误差约.002196mm、8.97e−7rad，但真实goal误差32.635417mm、.038025094rad。这直接说明“跟踪名义参考良好”不能替代真实终点精度。

本次拒绝也暴露精确边界表示问题：原终点求解采用常量关节边界±3.0543，q1 joint5约−3.034300000；继承原生float32限位为−3.054299831390381，原.02余量给出可接纳下界−3.034299831390381。q1已在该界外约1.6861e−7rad。失败步两机未量化完整命令joint5分别为−3.0342997667070533/−3.0342997674262824，仍在界内；量化后均为−3.034299850463867，越界约1.90735e−8rad，故在最终量化后检查被拒绝，没有提交8509号命令。不能加epsilon消掉拒绝；应在未来候选求解/命令合同中统一已知边界及量化表示。**即使解决这处数值边界，仍有厘米级真实goal残差，不能因此宣布修复完成。**

参考函数本身无20s式突跳：71.2s处从FK末端连续进入SE(3)桥接，72.2s到真实goal后固定；一侧边界差与相邻样本差详见结果JSON。r0桥接第一采样位置变化约0.000367mm、姿态4.375e−7rad，不是64mm突跳。然而实际递推在70.908s已停止，桥接和终点后保持均 **NOT_REACHED**，只有参考函数连续性的CPU检查，不能标记为已执行的到位/稳定/Capture。

## 8. 最小实施范围与下一项工作

首选方案比保持现状更符合“名义运动＋偏差校正”的职责，在相同理想模型和相同慢参考下优于原反馈积分律；复用现有FK/DLS、命令类型、readback/commit和monitor，不引入新控制框架。但端点输入未合格，且全段原型失败，**当前不建议直接进行生产接入或Native复验**。

最具体的剩余阻断是：固定r0/t0、r1/t1原world goal和实际站位下，在既有关节精确边界及命令表示内，尚无同时满足原目标位姿精度的终点。下一项最小工作应针对这两项输入核对几何/姿态约束及有限分支是否覆盖，统一solver与原生readback边界；如仍无解，明确缺失依据并交审阅，不自动更换站位/任务或判永久不可行。此处不继续新增随机seed、控制器或临时例外。

待终点有依据后，预计最小生产接入范围：

| 文件/接口 | 所需变化（本轮未实施） |
|---|---|
| `_cr12_demo_reference.py` | 返回名义关节增量/连续参考时间表；真实goal保持独立，避免FK(q1)瞬时切换 |
| `_cr12_multi_robot_control.py::prepare` | 使用R_n−1反馈与R_n名义运动，保持local_step及proposal/feedback对齐 |
| `_cr12_pose_control.py::CommandIntegrator` | 显式接受名义增量，保持原校正增益、最终量化及原限制；按profile限定行为 |
| `_cr12_multi_robot_numeric_review.py` | 独立复算同一新参考/命令合同，不把旧N7审阅改成PASS |
| `_cr12_demo_spec.py`、motion timing、Layout-B scenario/profile/config | 版本化参考/定位/request/H/Collector资源身份，按最终时长重新推导 |
| 原生写入适配 | 原position/velocity端口、readback及commit合同原则上不需改动 |

后续针对性CPU验证只需解决后的两个端点、完整量化命令、同模型递推、桥接与至少1秒稳定及保持，再核对预算；不默认重跑55项、831槽或学习/checkpoint测试。Native需单独授权。本轮无备用新控制器，失败触发的是“端点证据核对”，不是自动切换方案。

## 9. 复现、产物与保护

在项目根运行：

```powershell
& C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B logs/scan_assignment/20261119_s3_c2_n9_reference_design/repro/prepare_n9.py
& C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B logs/scan_assignment/20261119_s3_c2_n9_reference_design/repro/prototype_n9.py
& C:\isaacenvs\isaac45_harl\python.exe -X utf8 -B logs/scan_assignment/20261119_s3_c2_n9_reference_design/repro/finalize_n9.py
```

本轮原型修正后实际补跑 `prototype_n9.py --preferred-only`，复用四条未变化基线；重新复现可直接运行最终脚本的默认六条路径。`cpu_context()`阻止Native模块导入。原型文件均留在D9，未修改忽略规则，也不要求生产模块依赖日期目录。

| 证据 | 用途与限制 |
|---|---|
| `D9/baseline.json` | HEAD/branch/index/工作树、238冻结输入、N7/N8历史保护 |
| `D9/prepare_n9.py`、`candidates.json` | 精确参考峰值、18个不同候选的完整输入/输出、chosen=null |
| `D9/prototype_n9.py`、`local_interface.json` | 原记录46组选点与解析J核对；独立命令/理想模型实现 |
| `D9/prototype_results.json`、`r*_*.npz` | 六条递推的第一失败、完整已执行前缀、参考边界、峰值及真实goal误差 |
| `D9/prototype_first_pass.json` | 原型内部冗余检查修正前结果，非N7/N8历史变更 |
| `D9/finalize_n9.py`、`preservation_check.json` | 最终导航、生产/历史保护、实际新增文件清单与diff检查 |

最终保护：HEAD/branch/index与起始一致，工作树93→94；相对本轮baseline仅两导航增加N9前缀、新增本报告，生产文件及测试预期未变。N7/N8报告、原始证据与导航历史正文保留；`git diff --check`、cached diff检查通过。N7原首错/116槽/整体审阅false及关闭未确认、N8归因均未改写。

这些logs产物仅本机可取，不随新checkout自动提供。本轮完成方案与CPU失败证据后停止，等待GPT审阅，不自动生产接入、Native或C3。
