# CR12 根线速度一致性：差异原因与硬停止必要性评估

日期：2026-11-12。**SOURCE＋既存样本＋CPU，未实施候选。** `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，保留全部已有工作树改动。无App、prepare、physics、Camera、新attempt、生产修改或Git写操作。

接续[IK评估与2/4原生观察](CR12_DEMO_IK_NECESSITY_REVIEW_AND_RUNTIME_REPORT.md)。旧正常成功、Phase B关闭、IK修复、已接受布局/速度/媒体均不重开。`E=scripts/environments`；`R=logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_87f7ddd8/attempt_01`；`D=logs/scan_assignment/20261112_cr12_root_velocity_review`（纯诊断材料目录，不是新运行group/attempt）。

## 1. 两个独立结论与推荐

**为什么不同：**本次不是两种速度模长差，也不是移动超速。native返回的根COM线/角速度，与相邻实际根位姿表现出持续不相容；正确换算到根link原点时，约0.61m的COM偏移使角速度项对线速度有约1.09mm/s贡献，从而形成1.705mm/s差向量范数。COM点自身也有0.611mm/s差异，所以不能通过不做换点“解决”。已排除本段应用层错机器人/跳帧、简单±1帧配对、仅float32位置舍入足以解释全部差异等解释；未定位到明确的复制/符号错误。**尚不能唯一归因于PhysX内部的积分、约束修正或getter后端更新语义，更不能认定哪一路是真值。**

**比较有价值，当前硬停止依据不足。**它能发现只看绝对限速、FK/J和瞬时twist未必发现的有限共同偏差，不能说完全重复；但0.0017的历史工程预算缺少实际连续运动/后端速度语义的保证，当前DLS、几何预测、Scanner到位都不直接依赖这个残差小于该数值。未找到“一次超过它就必须中止整轮”的独立依据，不能据旧合同标签代替论证。

**唯一推荐（待审，不生效）：**在当前显式 integrated-demo 合同内，将同一根原点的 **root/AGV线速度FD残差**改为非阻断诊断，保留两路原值、差值、原0.0017参考线及超出事实；不改阈值、不按t3特判、不平滑/替换native、不改控制。同步处理writer、pair/source及独立review中的同一语义，不能只删首个throw。移动阶段仍计算原规划速度裕量的条件前提；若FD前提不满足，只能标该条件推导不适用，不能报告其保证成立。实际速度/增量、身份、角向/其他点检查、目标到位、几何和接触等本次不动。其他历史profile保持原语义。

这是接受一项明确的**诊断覆盖缺口**而非证明任何偏差都安全：小的共同native速度偏差可能只由本比较发现，降级后不立即截断，但必须留在结果里。不会把原运行重新签成verified=true。用户/GPT需审阅的是此处置变更及对规划前提结论的影响，不是选择一个更宽数值。

## 2. 实际数据路径、对象与时间

```text
同一Host completed physics boundary（post_count、completed_time_s）
  → TeamNative.capture_boundary：一次scene kinematic sync
  → 两个独立provider各消费本机sync份额
  → get_root_transforms：/World/CR12_1/agv 的root link WORLD pose
  → get_root_velocities：root COM WORLD twist
     get_coms[agv]：link-local COM offset c
  → float32 getter立即clone/copy → 独立float64 NumPy副本
  → v_link = v_COM − ω × (R_WL c)
  → slot1专属writer.last / 当前sample的两个实际pose
  → fd = (p_k − p_(k−1))/H
  → e = ||v_link,k − fd||₂
  → TranslationGuardWriter._metric → 原首错/poison/整轮关闭
```

来源：`E/_cr12_mobile_native.py`：`interval_twist`91、`com_to_link_twist`105、`_get`约183–207、`read`209–269；`E/_cr12_multi_robot_native.py::capture_boundary`101–143；`E/_cr12_multi_robot_runtime.py::_source_checks`635、source边界699–714。这9个直接相关生产文件及本机tensor API的小文件SHA与本次preflight绑定一致，见`D/consumer_checks.json`。

| 项 | 核对结果 |
|---|---|
| 对象/参考点 | root path实际为`/World/CR12_1/agv`；root与AGV是同一物理link原点的两条getter读法。carrier是另一个`/World/CR12_1Carrier`，非本次fd_linear的直接被比较点 |
| 换点 | c来自`get_coms`第0个body的局部平移；R来自同次root pose；WORLD角速度叉乘WORLD偏移，减号正确。local COM四元数不参与“原点到COM位置”这一换点 |
| 单位/坐标 | 场景米制，秒制物理时钟；WORLD m/s与rad/s。不是任务target、USD旁观姿态、墙钟或媒体请求时钟 |
| 数值路径 | 安装tensor API分配/复用float32 buffer；provider即时clone/copy，转float64独立副本；COM换点、差分和L2范数使用float64。升精度不能找回getter先前舍入的信息 |
| 時间 | 两sample分别completed5834/5835、48.61666920222342/48.62500253599137s，H=0.008333333767950535s。native速度是当前getter状态，**接口未承诺它等于该区间平均速度或精确连续物理导数** |
| 同步 | 无进行中的Host physics；getter前后clock不变。统一`update_articulations_kinematic()`后顺序读两机、各自复制；应用层同步成立不证明C++内部每个量同一求解子阶段 |
| previous | 每个RobotSlot独有writer/provider/sample/previous；每次boundary先把本机旧sample留存，再置新sample。writer仅检查成功后更新last；ARM/retarget不创建新writer或重置last。52样本内身份不变且逐步相邻 |

本机安装核对：`C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/extsPhysics/omni.physics.tensors/.../impl/api.py`1270–1321分配float32 root pose/velocity缓存，2123起定义link-local COM；扩展版本106.5.7。当前IsaacLab的`source/isaaclab/isaaclab/assets/articulation/articulation_data.py::root_link_state_w`（382–402）同样对native速度做 `ω×(-R c)`；环境使用editable isaaclab安装。tensor getter简短文档称“root link velocity”，仅此字段名不足以确定参考点；这里结合实际adapter和COM接口核对。没有原生运行来重新测定底层API。

## 3. 原样本复算和短窗口

`D/repro/review_velocity.py`直接调用原`interval_twist`、`com_to_link_twist`，不改变dtype/范数以追求通过。首错身份：r1/t3、ARM_POSITIONING、source5835，触发值与记录逐位同值。

| 量 | WORLD X | WORLD Y | WORLD Z |
|---|---:|---:|---:|
| 前位置m | .5499978065490723 | 1.2500004768371582 | .0530012845993042 |
| 后位置m | .5499976277351379 | 1.2500003576278687 | .053001224994659424 |
| 位移m | −1.788139343e−7 | −1.192092896e−7 | −5.960464478e−8 |
| native COM线速度m/s | .000521845592 | −.000293255813 | −.000005641291 |
| ω×(R c)，m/s | −.000981948962 | .000482467773 | .000016819284 |
| native link线速度m/s | .001503794553 | −.000775723586 | −.000022460575 |
| pose差分线速度m/s | −.000021457671 | −.000014305114 | −.000007152557 |
| native−FD，m/s | .001525252224 | −.000761418472 | −.000015308018 |

`||差向量||=0.0017048128264013952 m/s`；两种速度**模长之差**则为0.0016654697230368155，不能互换。c=`[.009847509675,.000603783119,.610060751438]m`，R c=`[.009777616538,−.001367267598,.610060642265]m`；native ω=`[−.000787946919,−.001609998639,.000181268071]rad/s`。本对root旋转矩阵相同，区间角速度为0；native−FD角向范数约.001801614rad/s，未越原.0025线。换点重建差为0。换到COM点的位姿差分仍不能匹配native COM，误差.000610732520m/s。

已有两sample不足以区分单步抖动和持续偏差，所以只按首错已知字节偏移向前读取32MiB窗口：两机各52样本，source5784–5835，48.200002514–48.625002536s。没有失败后样本，没有扫描全raw。首次诊断脚本因预期异常类写得过窄而停在CPU非有限例（生产实际抛ValueError）；修正诊断捕获后重复同一32MiB窗口一次，总定向读取64MiB，不是全流复核。保存的`source_window.json`仅必要字段及逐行字节出处。

| 同一窗口 | r1/t3定位 | r0/t0移动参照 |
|---|---:|---:|
| 51个相邻pair残差范围m/s | .001474206–.001704813 | .000014854–.000089808 |
| 原配对残差均值m/s | .001599029 | .000044290 |
| native提前/滞后一帧配对均值m/s | .001596612 / .001599772 | .000066592 / .000068827 |
| 两端native平均对FD均值m/s | .001598076 | .000050212 |

r1窗口native线速度梯形积分位移约`[.601707,−.314088,−.009170]mm`，实际端点位置只变`[−.0002384,0,0]mm`。这不是只需解释超阈值4.8e−6的尖峰；约1.6e−3的持续基线差异才是主要现象。积分只用于暴露两个观测的不相容，不作为替代轨迹或真值。同步移动r0误差小是参照，不足以证明所有getter无问题或“摆臂导致”这一因果。

## 4. 原因证据分级

| 解释 | 本次证据与结论 |
|---|---|
| COM/link混用、符号/坐标错误 | **本路径已排除可见实现错配**：正式换点与本地adapter一致，解析旋转偏置点例复算正确；COM自身仍不一致。不能把改用COM后数值下降当修复 |
| 应用层错机、跨步、buffer复用 | **本窗口未见且直接链有排除依据**：两slot独立、clone、身份及clock相邻、sync份额绑定；未发现代码持有复用raw当previous。不能据此排除native后端内部状态年代差 |
| 只差一帧/平滑即可 | **本窗口不支持**：±1帧和梯形平均均保留约.0016差异；这些仅反例比较，不提出生产滤波 |
| float32位置量化独自造成 | **量级不支持**：当前位置ULP=`[5.96e−8,1.19e−7,3.73e−9]m`；假定正确位置仅round-to-nearest，两端合计差分误差范数约1.60e−5m/s，约观测的1/107。它只界定存储舍入，不约束求解器内部位置误差。float64不能恢复精度 |
| 端点速度与区间均速时间定义 | **数学上确有区别，但简单光滑端点模型不足以解释本段**：本对两端native变化的一半仅3.58e−5m/s；整个窗口持续偏差。步内未采样速度/冲量仍不明；不能用端点差证明连续加速度受限 |
| native积分/约束修正/同步后的量语义不同 | **最值得进一步核对的候选，但未唯一确定**：固定carrier本对pose/速度均零，root位姿微变而native COM/ω持续非零；当前author路径使用GPU TGS、固定挂接、8位置/2速度迭代，common sync后读取。现有材料没有记录求解中间motion velocity、约束修正或同步前后同点差值，无法分摊因果 |

安装tensor源码只到C++ backend调用，没有给出本版本root速度相对于TGS子阶段的充分保证。在线106.5对应说明访问403；检索到的[其他版本官方求解器说明](https://nvidia-omniverse.github.io/PhysX/physx/5.4.0/docs/RigidBodyDynamics.html)只能帮助定位应问的阶段问题，**不拿它证明本机106.5.7的实际机制**；也不使用新版“非零关节速度”限制直接解释本次根速度。当前明确缺口是后端时序语义，不是再算一次同一残差。

## 5. 0.0017来源、实际消费者与覆盖缺口

本次定位到的最早明确依据是[10/10实施报告第4节](../20261010/CR12_NATIVE_ROOT_MOVE_AND_SCAN_IMPLEMENTATION_REPORT.md)：早期fixed-root pose-only移动验证，区分独立native速度与位姿写入回显，采用两端各5µm位置allowance和最大参考加速度.1m/s²的半步项。

`2εp/H + A_ref H/2 ≈ .0012 + .000416667 = .001616667 m/s`，向上工程取值.0017。5µm不是本次测量得到的实际误差标定；这是工程预算，不是硬件破坏边界或当前反馈的已证理论上限。严格连续推导要求全过程actual加速度有界、同点同frame的速度是位置导数、还需处理native速度自身误差；仅参考A或离散Δv/H均不够。

[10/21约束评估第2.2节](../20261021/CR12_ACCELERATION_CONSTRAINT_REVIEW_AND_REVISION_PLAN.md)已撤回离散actual加速度足以证明FD预算的解释，当时**明确保留工程一致性门**；这说明旧处置是有意识的合同选择，不能据此自动证明当前独立即停必要性。旧writer原设计覆盖NAV/停车/arm；当前源码也无ARM排除，所以本次并非意外调错阶段。适用范围被写入，不等于推导前提在ARM已证实。

| 真实消费者 | 使用什么 / 对FD硬门的依赖 |
|---|---|
| `RootMotionWriter._check_base_motion_limits`459–505 | native link速度做独立绝对速度门；actual pose增量有独立门；native加速度按既有policy处置。它们不要求FD残差≤.0017才可计算 |
| `_check_spatial`414–449 | root/body、FK/J、native link/COM瞬时运动学一致性。使用native根速度与dq推各link速度；不使用位姿差分，可能共同偏差仍自洽 |
| `numpy_dls_actual`，task_station_planar_handoff148–180 | 真实base/EE pose、q、Jacobian构成DLS，`base_twist_compensation=False`。改变native根速度不改变本次CPU输出；不靠残差做控制 |
| `validate_positioning_prediction`，mounted_transfer_scene441–456 | 当前实际base/q与候选q做两点FK几何，无native速度外推，也非连续扫掠安全证明 |
| `MultiRobotArmSession.observe`179–214、PoseMonitor601起、check_arrived_hold27起 | 原WORLD Scanner误差、actual dq、121样本保持及目标/时间规则；native根速度残差不是到位或Complete定义。不能声称这些检查识别全部native速度偏差 |
| `pair_metrics`，identifiable_translation_contract359–405 | 重复计算root、agv、carrier FD；目前各自把线/角超出加入failures。`validate_slot_source`56–66消费，route response再传播；故只去writer首错仍会拒绝 |
| fresh/停车/运输 | admission残余预算和park/handoff使用native root/carrier速度；固定停车、station tracking和增量检查不同于FD。中央witness另比较native/FD方向投影，防止有位移却无可辨识速度；本次不删除这些规则 |
| 规划速度裕量 | `_cr12_planning_speed_margin_policy.py`与[11/4实施报告§2–3](../20261104/CR12_SHARED_TASK_SPEED_MARGIN_IMPLEMENTATION_AND_RUNTIME_REPORT.md)明确依赖主动目标消费两端的root FD≤.0017前提。仅用于条件上界解释；ARM/无提交/Camera/idle明确在保证域外。实际限速门独立，不可用去FD来伪称规划保证仍成立 |
| 独立review | `_cr12_multi_robot_numeric_review.py`367调用同一source检查；187另算route前提。未来处置更改须绑定新记录语义，旧数据继续原判据，不能让新代码替旧失败放行 |

**CPU反例实际调用生产消费者，非只列函数：**同点匀速差为0；旋转COM偏置正确还原固定link原点；光滑步内脉冲`v=.01sin²(πt/H)`两端速度相同而FD=.005，证明端点一致不能保证FD小，但不代表本次发生该波形。`pair_metrics`对.2m/s native异常、2mm pose跳变、跳clock、NaN分别仍有速度/增量/身份时序/有限性拒绝；`check_arrived_hold`拒绝3mm错目标和.02rad/s关节速度。

覆盖不完全的反例也保留：构造静止两pose、所有link/root COM速度一致地共同偏置，原`RootMotionWriter._check_spatial`仍通过；原`pair_metrics`只剩root/agv线FD失败，其他绝对门未触发。因此**不能说其他守卫完全替代它**。它提供有价值的异常观测，但该粗略比较本身也不能鉴别“后端语义差异”与“真实状态损坏”，更不能保证所有真实状态正确或连续碰撞安全。

移动、停车、ARM的职责并不完全相同：移动期FD还用于可辨识性和条件速度界；停车已有独立native残余/pose保持；ARM目前控制与到位依据实际pose/q/dq，native根速度仍有独立监测。该差别来自消费者和原保证域，不是为放过t3新造阶段例外。

## 6. 推荐修改位置与预期影响（未实施）

只对当前 integrated-demo 的root/AGV **线FD处置**作一次明确语义修订，贯穿所有业务阶段；不保留“旧门可开关”的通用管理平台，不把别的profile或角速度、carrier FD一并放宽。

1. `TranslationGuardWriter.check_next`70–80：保留原fd/差值/最大值记录；此合同不因root线FD超过旧参考线调用poison路径。数值输入有限性仍由原provider/pair校验，不能把NaN当普通诊断。
2. `pair_metrics`376–380及`validate_slot_source`：相同root/agv点的线FD记录从硬failures分离，复用已有metrics，不新建逐tick日志。source时钟/身份、native速度/实际位移/角向及carrier等保持原合同。旧独立RootMotionWriter模式不全局改阈值。
3. runtime与numeric reviewer使用同一明确记录版本/处置标记；`m2_slot_source`/现有summary能区分“原FD参考线偏离”和其他真正拒绝。旧raw和旧review仍按旧合同，不把历史失败改成通过。只变新数据处置，不修改已知failure/failed-closeout顺序或stop资格。
4. route诊断保留`.0017`条件前提及`OFFLINE_PREDICATE_FAILURE`事实；前提失效时不输出“速度裕量保证成立”。规划速度数值、目标和执行速度不改；后续仍由原actual speed门直接检查离散native值。条件推导前提失败≠实际速度已超限，更不自动推导额外硬停止。

持续比较不需要新增采样：两路原始数据已经为其他功能采集，现成pair/review可计算，writer重复值可保留用于本地诊断；统计复用既有记录即可。不要以保留诊断为由新增高频事件流、滑窗/迟滞/连续超限门或新的门槛。这里推荐保留诊断计算，**不推荐把差分覆盖native速度**。

预期影响：当前saved5835不再因这一条线FD差异被认定不可执行；但不能据CPU推断下一步、四任务或关闭一定成功。消除该拒绝不证明PhysX语义已解释，不豁免其他守卫，不改变WORLD到位合同。本次不执行任何候选修改。

## 7. 最小补证与交付边界

当前结论足以供处置必要性审阅，不要求先追加一小时完整运行。若用户另授权追问唯一底层原因，最有区分力的缺失观测是：**同一当前完成边界、common sync前后，各读一次原root/link pose和COM twist并保留复制值**，同时记physics phase/sync sequence；仅在已有回调安全读区做少量边界，不另推进物理或改线程所有权。若值随sync改变，可定位到同步/更新链；若不变，问题仍在后端速度/约束积分语义，需要匹配安装版本的官方说明或内部观测，不能靠新增阈值猜测。源码已有`NativeBaseProvider.diagnostic_snapshot`与旧reread工具可供复用，但当前多机共同sync前如何合法接入须单独审阅，不能无上下文调用native。

原52样本已经说明±1帧、端点平均和普通存储量化不是主要解释，不建议为这些方向再开App。未知原因并非自动阻止诊断化，也不构成修改solver/carrier/物理的授权。failure收口记录顺序与runtime STOPPED缺项仍为独立已知问题，本轮未修。

复算命令（本轮已执行，均CPU；脚本结果用exclusive新文件保存，不覆盖已有证据）：

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'C:\isaacenvs\isaac45_harl\python.exe' -B logs/scan_assignment/20261112_cr12_root_velocity_review/repro/review_velocity.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -B logs/scan_assignment/20261112_cr12_root_velocity_review/repro/check_consumers.py
```

| 证据 | 文件 / 定位 | 支持范围 |
|---|---|---|
| 失败与原数据身份 | `R/native_consistency_failure_pair.json`、`result.json`、`preflight.json` | 原5834/5835、原首错与绑定，不改旧结果 |
| 原指标/窗口/反例 | `D/analysis.json`、`source_window.json`、`repro/review_velocity.py` | 同公式重现、52真实source×两机、少量解析/消费者反例；非动力学 |
| 短窗积分对照 | `D/window_integration.json` | 只用已提取窗口，不再次读raw；非重建真实轨迹 |
| 直接消费者/版本 | `D/consumer_checks.json`、`repro/check_consumers.py` | DLS独立性、共同偏差覆盖缺口、真实任务保持拒绝、9生产源码与tensor API绑定一致 |
| 本机API | 安装`omni.physics.tensors`106.5.7 `impl/api.py`1270/1296/2123；IsaacLab `articulation_data.py`382–402 | 数据格式/参考点换算支持，不代表C++求解阶段已证实 |
| 历史依据 | 上述10/10、10/21、11/4报告章节 | 工程门起源、推导撤回与规划条件依赖；旧接受结论保持 |

交付后停止。仅新增本报告、诊断脚本/小数据和必要导航；不运行App/prepare，不调整生产、测试、配置、物理、控制器、IK或媒体，无Git写操作。
