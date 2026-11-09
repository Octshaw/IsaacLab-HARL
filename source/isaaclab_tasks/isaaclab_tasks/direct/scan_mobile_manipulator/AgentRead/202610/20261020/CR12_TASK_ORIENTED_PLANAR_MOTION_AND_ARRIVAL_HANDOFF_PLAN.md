# CR12 Task-oriented Planar Motion and Arrival-to-Arm Handoff Design

日期：2026-10-20。本轮是 **SOURCE + CPU DESIGN ONLY**；App、真实 physics、native getter/setter、runtime 控制写入、生产代码/Q 修改、Host authority 事务、训练/推理及 Git 写操作均为 **0**。没有创建 attempt、App 启动命令或借用历史额度。新结果待 GPT／用户审阅，不自行授予 REVIEW PASS。

**TASK_MOTION_AND_HANDOFF_DESIGN_COMPLETE / PLANAR_INPUT_CPU_FEASIBLE_UNDER_ASSUMPTIONS / ARRIVAL_CONSUMER_CONTRACT_PROPOSED。** 真实终点的原控制器预览受支持，**实际 arm 接管仍 BLOCKED，新路线 RUNTIME_UNVERIFIED**。

| 开头直接回答 | 本轮结论 |
|---|---|
| 唯一推荐的下一项实测是什么？ | 原M1N1任务的固定AGV站位：约0.3m直线平移＋world-Z 15°，同一五次相位、N=900（7.500000391s），之后固定121样本停车判别及条件式只读交接。不是把2mm常量放大，而是到已有任务真正指定的站位 |
| 补哪个任务能力？ | 非零yaw与原任务站位距离的真实输入/响应、最后消费与到位事实、actual交接。没有为凑旧5mm/5mrad标签追加无任务用途的动作 |
| 谁接收actual？ | 原 `Cr12PoseControlSession.prepare_tick` 最终需要actual AGV/link6、q/dq、六arm列Jacobian和controller上下文；优先下一里程碑只交给只读snapshot/CPU preview端口。原NumPy→CUDA/Torch session尚需另审适配 |
| arm与Camera各受什么条件约束？ | arm保留原固定121样本静止前提及原actual/命令守卫；Scanner再需2mm/0.25°、dq≤.01、121样本/≥1s；Camera另需actual pose/optics、严格fresh frame、正确request、OFF和真实custody。不得跨级替代 |
| 旧PARK未建立如何处理？ | 事实保持；提出一次有界、不可滑窗的原门判别，任一样本不满足就记录PARK未建立并停止，不永远等待，也不发arm命令 |
| CPU已成立、主要未知是什么？ | 两个时长候选比较、903个float32目标、原运动函数/几何/控制器preview及接口反例完成；真实yaw/长距离动力学、121停车、arm耦合和Fabric-off Camera输出仍须各自验证 |
| 要批准什么？ | 新任务关联的planar输入/转心/线角响应合同、到位与只读交接接口、新1031physics与3App/2700s上限建议。没有提出放宽旧静止门、改物理输入或直接启动arm/Camera/Host |

路径缩写：`E=scripts/environments/`，`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`R=logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/`，`A=logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/attempt_01/`。本机 USD、派生 URDF/OBJ 和 logs 不是新 checkout 自带的完整资源；本报告和新代码原型不是资产备份。

## 1. 已接受的边界与本轮用途

用户已接受上一轮 `LIMITED_TRANSLATION_PROTOCOL_PASS`：原 GPU dynamics/GPU broadphase/TGS、Fabric-off、单 CPU NumPy SimulationView、floating CR12/excluded fixed mount、原 carrier shape 和原 authored/native arm targets 下，2 mm world-X 输入的83提交/返回/消费、91测量、8真停发、中央速度4/4及资源收口成立。AGV 位移1.998540945 mm、gain0.999270425、冻结 M0 平移误差峰值1.734627 µm。原报告保留形成时“待审”文字；当前接受依据是本轮用户指令，不回写旧文件。

停发窗旧静止观测仍是2/8、内部连续 pair0；它不是121样本 PARK。非零 yaw、更多距离/方向、移动后的实际 arm 定位、Camera 随动与采集、扫描末态继承、下一任务运输和 Host/MRTA 组合均未被上述通过覆盖。本轮不重放旧资格，不重新调查 Poisson/Fabric/drive/settling/关闭原因。

本轮证据域严格分开：**SOURCE_CONFIRMED** 是当前函数/字段事实；**HISTORICAL_NATIVE + CPU_RECOMPUTED** 是封存原生包的离线重算；**NOMINAL_MODEL** 是理想刚性传播、历史 q 或人工故障模型；**DESIGN_PROPOSAL** 是待审新接口/轨迹/预算。后两者不能充作未来物理响应、完整PARK或相机数据证据。

## 2. 有来源的任务、站位和真实消费者

唯一任务取自 `_cr12_mobile_base_profile.py` 的 M1/N1 fixture：robot_id=0、task_id=0；`MobileBasePlan.__init__()`（`E/_cr12_mobile_base.py:114`）用**预先配置**的 `END_POSE=(0.3,0,0.053,π/12)` 和 `GOAL_Q_DEG=(0,0.5,-0.5,0,0.5,0)` 计算一次完整 Scanner 世界目标。计算不读取当前末端，不是从当前 actual 反造任务。`world_goal` 由不可变 bytes 持有，每次返回独立副本，SHA256 固定。

该世界目标的位置是 `[0.44768803977424476,-0.11571853607226805,2.8879663780656633] m`，四元数 **WXYZ** 是 `[0.2588165813317513,0.0037787366851590397,0.0021816546423732855,0.9659166313713781]`；矩阵小端 float64 字节哈希为 `086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b`。完整矩阵保存在 `controller_handoff.json`，未来请求引用其不可变身份，不随移动、终点误差或IK失败重定中心。

站位引用 **AGV link origin**。它是执行层已有的唯一确定性配置，不是新的 MRTA action，也不是自动站位搜索器。没有新的覆盖/全局导航算法。最终飞机蒙皮/视点和真实障碍地图没有接入当前 fixture；近期用途是原任务消费者在单CR12+ground的明确场景下的站位输入与交接验证，不能把未知地图当作空场景。未来若换真实任务，只能输入经批准的站位/通道及独立固定世界目标，重新核对有效域。

旧 `ShortPlan` 的10 mm/1°虽然更短，却仍继承上述0.3 m/15°对应的 Scanner world_goal；拿它直接声称任务到位会掩盖未走完的站位差。另一个 shared fixture 有固定目标，但需要 `(0,12,20,0,-32,90)°` 的专用姿态/trust；不适合当前近零、generation0、±5°锚点上下文，未作为第二实验候选。Host 普通默认 `FrozenPoseTarget(current_scanner)` 分支也没有被用作本轮任务来源。

| 真实模块/函数 | 输入 → 输出；frame/单位/clock | 当前来源和前置；已验证/未验证 | 最小适配提案 |
|---|---|---|---|
| `_cr12_mobile_base.MobileBasePlan`：`__init__ / world_goal / base_relative_goal / sample` | 静态profile、原FK → 固定 T_WS、AGV站位和参考；m/rad | 无在线站位选择器；world_goal 不可变。原根写路线的存在不是当前 carrier 资格 | 只复用任务/站位；以新候选生成 carrier 输入，固定 world_goal 保持 |
| `_cr12_lifecycle_host.initialize` 的 mobile 分支 | plan.world_goal → `self.targets`；task_id/binding | `targets` 只读；默认从actual构造目标的分支与mobile不同 | 在请求中复用该target/binding身份，新增运动事实不新增claim |
| `_cr12_mobile_native.NativeBaseProvider.read` 与 mounted NumPy adapter | 单view实际 root/agv/carrier、q/dq/J/COM/targets → copied sample；世界link/COM分列，真实clock | 已验证受控getter/owner方式；当前 ScanExecutor 的CUDA端口并非此端口 | 只读actual snapshot适配；仍一个view、原mapping/来源守卫 |
| `_cr12_identifiable_translation_runtime` | fresh准入、P0…P82 → 下一boundary消费/原守卫/compact记录 | 当前只支持冻结2 mm纯X；不能通过改常量直接授予yaw | 新显式planar profile/contract；旧profile保持 |
| `_cr12_mobile_execution.MobileExecutionControl.after_tick / activate_arm` | actual tracking、hold结果 → BASE_HOLD_READY / ARM_POSITIONING | `activate_arm` 要求完成原120 hold新区间；原transport路径会发joint保持和root命令，不能原样套本后端 | 将任务进展事实与实际writer分离；不复活旧root写/transport_q分支 |
| `_cr12_scan_executor.Cr12PoseControlSession.prepare_tick`：643–655 | actual AGV/link6、六arm列J、固定Scanner世界reference → 原DLS q_IK、CommandIntegrator proposal | 世界目标变换使用actual；没有base-twist补偿。原state/J硬要求Torch CUDA，不能直连NumPy | 后续需单独审阅state/J/command端口；本轮及优先下一里程碑只做CPU preview |
| `CommandIntegrator.propose / commit` | actual q/dq、q_IK、original previous/trust/generation → float32 q_cmd/dq_cmd | `propose`不提交；commit要求真实双target/readback。ActualOnlyController禁止propose/commit | CPU副本按原snapshot检查；未来实例转交须显式继承上下文，不能重锚 |
| `PoseMonitor.observe` 与 Host `_start_capture_runner` | Scanner actual/reference、dq、连续时钟 → POSE_REACHED；绑定request | 4s reference、≤8s/960ticks；2mm/0.25°、dq≤.01、121样本/≥1s | 保留这些条件；B并不替代Scanner稳定C |
| `_cr12_camera_mount.actual_camera_pose` / `_cr12_camera_capture.validate_frame` / `OwnedCameraCapture` | actual Camera world pose、native link6、frame/event/request → pose/fresh RGBA证据 | actual pose函数要求Fabric lineage；0.1mm/0.1mrad；新Fabric-off组合无采集证据 | 后续单独验证输出随动、同request fresh event及OFF，不手写Camera世界pose |
| Host `_record_pending` → adapter `build_report` → lifecycle `finalize_execution_transition` | 真实acquired/custody和边界事实 → 原authority C/R | 到位本身不生成pending/C；释放与停止/数据custody分别判断 | 只送回actual进展和明确失败事实，唯一完成来源不变 |

函数精确定位与直接source哈希另存CPU结果；上述源码事实并不表示新组合已实现。Scanner本地目标表示必须满足 `T_BS_goal=inverse(T_WB_actual)@T_WS_goal`，DLS的末端目标再经原 `ee_from_scanner` 转到link6。不得使用commanded base或随actual更新world_goal。

## 3. 唯一短程平面输入与空间/量化预算

### 3.1 起点、转心和真实float32序列

未来在线先取得至多4个初始化区间中的首个合法相邻对，通过原source/identity/所有数值门后冻结实际 `C0`（carrier）与 `A0`（AGV）。起点AGV需在原START_POSE的500µm/1mrad容差内；冻结 `M0=inverse(C0)@A0` 仍须通过原authored mount，不允许用M0吸收非法装配。保持当时Z、roll/pitch；若保持它们后不能落入原最终站位容差，拒绝该请求，不能写零或换origin。

定义 `s(u)=10u³−15u⁴+6u⁵`，`u=k/900`；AGV世界XY沿从actual A0到固定站位(0.3,0)的直线，Z保持；yaw差采用到15°的短弧 `wrap[-π,π]`。世界Z旋转**左乘**：`R_WA(k)=Rz(s*Δyaw)@R_WA0`，旋转中心是随平移移动的AGV link origin。carrier参考为 `T_WC(k)=T_WA(k)@inverse(M0)`，所以carrier含自身安装杆臂的小弧线；两者不是同一点，也不把AGV残余速度赋给carrier。

每个carrier位姿转为独立 `[1,7]` **XYZ+XYZW float32** 包，indices仍为原 `[1] uint32 [0]`；数学转换用WXYZ时显式换序。相邻quaternion取连续符号、q与−q同一旋转，旋转差采用合法短弧SO(3)差；不把quaternion四个分量直接当角速度。P0为身份目标，P1…P900移动，P901=P902=P900；即使量化导致相邻重复，也按计划逐笔提交，不跳过。

本次CPU实例仅用上轮fresh b2的B0/A0/M0作为**有来源输入**，不是未来App起点。实际向量为 `Δp_AGV=[0.3000003036111593,−1.3498356565833092e−7,0] m`，D=0.3000003036111897m；Δyaw=0.2617993877991496rad。carrier末包为 `[0.3000003397464752,−5.180376305702339e−8,0.05299999937415123,0,0,0.13052618503570557,0.9914448857307434]`。经冻结M0推到AGV后，对原固定站位误差2.90914881e−8m/2.06042008e−8rad。所有903包及速度差分保存在 `trajectory.csv`，加速度/末尾转换汇总见 `planar_candidate.json`，生成规则在本轮纯CPU原型；不是运行时native记录。

### 3.2 时长比较、量化和重新准入

只比较现有6s的N720与较缓7.5s的N900，最终仅推荐N900；没有构建参数矩阵。h固定为0.008333333767950535s，实际motion时长N·h。以下是**真正float32包转回float64解码后的离散量**，不是仅看连续曲线导数。

| 项 | N720（不推荐） | N900（唯一候选） |
|---|---:|---:|
| 时长s | 6.000000312924 | 7.500000391155 |
| carrier峰值线速度m/s | 0.093750352738 | 0.074999924563 |
| 峰值角速度rad/s | 0.081811770730 | 0.065450844172 |
| carrier峰值线加速度m/s² | 0.048494333931 | 0.031328198026 |
| 峰值角加速度rad/s² | 0.042158258791 | 0.027252406165 |
| 新量化线预算Aq，m/s² | 0.054058785996 | 0.036738439139 |
| 新量化角预算Wq，rad/s² | 0.069479100863 | 0.054364263730 |

N900降低命令峰值及量化后准入需求，同时保留任务站位。它不能保证实际加速度同比降低。AGV包对应的峰值线速度0.074999918403m/s、线加速度0.031328196343m/s²；与carrier分别计算。原actual守卫仍为线/角速度0.1/0.15（原比较allowance各5e−6），pose增量0.000843333333m/0.00126rad，actual加速度比较0.1012/0.3012，native/FD线0.0017m/s、角0.0025rad/s。输入准入使用物理预算0.1/0.3，不能把比较allowance当可用命令预算。

新量化域明确收在所有carrier XYZ绝对值<1m、标准化quaternion各分量≤1；不是把旧2mm的全域Aq拿来用。位置误差保守norm界 `sqrt(3)*2^-24=1.03238273118e−7m`；四元数rounding norm `e≤2*2^-24`，SO(3)角界 `4asin(e/(1−e))=4.76837215047e−7rad`。AGV位置界另加M0杆臂旋转项；本实例为1.03238432042e−7m。线预算取carrier/AGV未量化离散加速度较大者，再加 `4*position_error/h²`；角预算加入四端角误差及在相邻rotation<0.1rad域内的Log Lipschitz保守因子1.001。全序列实际位置误差峰值1.487665835e−8m、旋转误差2.181164521e−8rad、四元数norm误差3.004613225e−8。

未来必须按fresh C0/A0/M0、实际完整序列重新算Aq/Wq和所有域检查，不能硬编码本实例数字。分别对carrier/AGV各自的world **link-origin**实际向量检查：

`Aq + ||v_X||/h + 2*5e−6/h ≤ 0.1`，

`Wq + ||ω_X||/h + 2*5e−6/h ≤ 0.3`。

本实例推得初始范数上界约v≤0.000517179701m/s、ω≤0.002036964576rad/s，实际判定仍用公式、不用舍入后的上界放宽。把历史b2向量代入仅演示carrier线/角需求0.037938439076/0.055564263668，AGV0.053262617899/0.079737779159；它不是未来准入PASS。第一样本缺previous仍正常尚不可判断；第4步结束尚未准入时零target退出。

P901/P902两次重复与随后停发均纳入离散检查；最后减速向量线部约 `[−0.000429153398,5.11590716e−11,0] m/s²`，末target及第一no-submission速度为零、首停发加速度为零（均为**输入/名义模型量**）。不从参考导数端点为零推断actual已经停止。

### 3.3 原生峰值定位与几何范围

上一轮root与AGV link-origin加速度峰值0.082346533151m/s²实际出现在completed7→8，时间0.0583333363757→0.0666666701436s，b=2后的row6、消费P5，原raw sequence488→551。向量为 `[0.082139373089,−8.73575917e−6,−0.005837365354]`。carrier自身峰值0.025968811052在completed66→67、row65、消费P64。两者不在同一阶段，不能把峰值之差当固定扰动常数，也不能按D/N比例预测未来PhysX响应。

原几何函数针对新路线执行2709组检查：真实b2、row83、row91三份历史q，各自作为固定形状沿903目标作理想刚性运输。十个原collider、原2mm contact offset、body-fixed运输包络与原carrier附加shape均保留；没有重新运行旧4980矩阵。全部通过，但只是 **NOMINAL_MODEL离散检查**，不是未来q、contact力、连续碰撞或物理轨迹证明。

| 几何量 | 本轮CPU值 |
|---|---:|
| 原arm最小world Z | 1.239998881418m |
| moving body-envelope最小余量 | 0.060000235712m |
| fixed envelope余量 | 0（原定义允许边界贴合） |
| carrier包络最小余量 | 0.119999915488m |
| carrier附加shape contact reserve最小 | 0.337968924568m |
| body-frame不变性最大roundoff | 4.44089210e−16 |

另用原 `swept_aabb_between_roots` 对body-envelope本地点做全部1022相邻区间的保守几何占用union。加原tracking位置0.5mm、角1mrad经最大local lever3.369366269m及自体contact2mm后，总reserve0.005869366128m；提案占用box为lower `[-0.532869973836,−0.557615554813,−0.006788258987]`、upper `[0.926204586965,0.557615583831,3.359788205581]` m。它服务未来通道审核，不代表已批准地图或连续native安全。对外部障碍还须使用其真实形状/contact条件，不能只给此box加个“free”标签。

world AABB仅用于原world守卫和通道报告，没有拿它重新拟合body-fixed hull。通用三维旋转膨胀使box下界略小于地面，不能将此保守box回灌ground门后放宽容差。当前world-Z刚性模型的点Z实际精确保持在 `[-2.67028809e−8,3.352999973297]m`，roundoff0；agv原ground例外与arm-ground原检查分开保留。未知飞机/外部障碍地图仍UNKNOWN。

### 3.4 预先固定的响应与witness

按b+j的真实clock观察目标，不增加消费等待：P0在b提交，row1消费；P900在row901消费，row902消费P901，row903消费P902并冻结终点与停车样本1；rows904…1023是真停发。提交次数903，measurement1023，停车样本121。主gain endpoint固定row903，row901/903/1023分别保留，不能事后选择最优endpoint。

每笔carrier消费≤1µm/1µrad，只适用于rows1…903；rows904…1023停发时，carrier及AGV各自相对row903冻结actual的漂移≤50µm/1mrad，不能继续套用消费门或只查一个对象。冻结M0的AGV传播≤50µm/1mrad；另独立保持authored carrier-root500µm/1mrad、root/agv10µm/10µrad、原root/carrier tracking。方向沿冻结的world位移单位向量，translation gain与yaw gain分别在[.9,1.1]、lateral≤50µm，实际AGV对固定站位再受500µm/1mrad门约束。原瞬时J/twist/reference、geometry/trust/contact和原线角动态门逐边界继续执行，不能用M0改写原tracking参考点。

新固定中央窗口是 **rows450…453、target449…452**。carrier和AGV各自同时要求native及同点FD沿路径投影≥0.03m/s、world-Z角分量≥0.02rad/s；全三维native/FD线/角差仍≤0.0017/0.0025。它们是待审实验witness，不是旧X窗口换名；负方向、只平移不旋转、native全零均不能通过。四行名义AGV投影速度依次约 `[0.074998130241,0.074999918392,0.074999918403,0.074998130276]m/s`，角分量 `[0.065448974741,0.065448974832,0.065450844172,0.065448215256]rad/s`。即使扣双端工程pose allowance引起的0.0012/s差值，仍有充分辨识余量；实际相位相容性必须实测。

13个主响应案例（1正、12负）均得到预期判定；另两种速度正模型（区间平均、解析端点）各1022个**测量内部**相邻对调用原 `pair_metrics` 通过，903个交替q/−q包保持相同pose并通过。负例覆盖carrier动AGV不动、AGV只平移不yaw、native零、错方向/gain/endpoint、动态重算M0、末笔未消费、repeat冒充停发及错误参考点。

初始化基准→row1不是上述1022对之一。独立 `first_boundary_checks.json` 用真实b2的pose、twist及clock，与独立构造的名义row1检查P0消费和原pair门：线/角加速度约0.015324178822/0.024173515491，1正5负符合预期；2µm/2µrad偏离、复用clock、错1ns时间、0.12m/s²均拒绝。因此明确覆盖1个首边界＋1022内部对＝1023 measurement pairs；row1仍是名义模型，不是未来原生实测。

封存主原型v1存在三个消费者层缺口：它在停发段继续套carrier消费门，启动预算只记录布尔结果，未独立检查actual终点对固定站位。原文件保留；本轮 `cpu_planar_stop_response.py / stop_response_checks.json` 为这三项提供明确的新纯函数补充，设计应采用补充的门语义，不能直接把v1整体搬成runtime checker。9个阶段响应、5个严格预算、5个actual站位案例共19项均符合预期：carrier停发2µm通过响应而旧静止窗口只有120/121；两对象51µm或1.1mrad漂移均拒绝；四种超预算实际速度向量分别拒绝。标称站位偏差490µm叠加同向40µm实际传播误差后，M0门虽通过，actual站位530µm仍拒绝。完整PARK、源真实性和原全套安全检查保持独立，不由这些局部纯函数授予。

一个重要限制由真实COM反例量化：row83 AGV COM为 `[.009847509675,.000603783119,.610060751438]m`；在候选中央角速下误用COM产生的同点速度差norm约0.000645834620m/s，**小于**FD门0.0017，故FD门本身不能认证参考点。原同点瞬时一致性最大分量差约0.000633772350，超过1e−4，可拒绝该替换；此反例只比较原同点数值门，没有调用完整 `_check_spatial`。必须保留原COM packet、转换 `v_link=v_COM−ω×R c`、映射和source一致性。完全相同的command回显向量无法仅靠数值测试辨认，未来getter/owner/raw独立证据不可省略。

## 4. 一个请求、逐边界事实和一次可撤销交接

以下是**新纯函数原型/接口提案**，不是仓库已有通用总线。优先复用已有 `ExecutionBinding`、task/robot/request/attempt 和 execution generation；长时任务身份不等于每个physics sample身份。

| 拟议窄payload | 最小内容和责任 |
|---|---|
| MotionRequest | 原binding/request；固定task/world_goal哈希；AGV目标pose/frame；唯一批准的路径/fixture通道ID；profile/条件版本；D/yaw/N、动态限制、坐标域及区间上限 |
| MotionFeedback | 同请求；Stage/scene/PLAY/view/owner及绝对completed/time；copied actual AGV/carrier pose/twist；真实消费进展、原硬门/首错；last_attempt/return/exception、last_consumed、last_good/observed；pending target及STOP_UNCONFIRMED状态 |
| ArrivalHandoff | 实际AGV pose/twist、q/dq、link6/Scanner变换、实际六arm列J及COM参考点；固定世界target；最后carrier target与消费clock；original controller initial_q/previous/trust/generation；121样本范围、条件版本、当前boundary身份 |

交接记录不是永久ready布尔值。只在同一合法完成boundary产生，只供下一位消费者在明确的同clock授权检查中使用；越过一个physics边界必须重新读取actual并重新验证，不能仅更新token时间戳。当前clock不匹配、pending未消费、base再次运动/离站、request或world_goal变更、Stage/view/PLAY代际变化、硬约束/contact失败、controller snapshot/generation不一致均撤销或拒绝消费。真正native来源仍由未来受控getter/owner及raw证明；CPU token不能认证任意外部字典。

顺序不可混用：**接收请求 → 最后目标submitted → 最后目标consumed → BASE_AT_GOAL → READY_FOR_ARM_POSITIONING → arm到Scanner位姿 → READY_FOR_ACQUISITION → 真实有效数据/custody → 原authority决定C**。移动到位不触发C。重复终点target仍是提交，不算停发；最后一笔没有消费时不能交接。首命令前检查和上一位owner退出必须可审计，一个physics区间只能有一个base writer，一个physics推进者。

`cpu_handoff_contract.py` 的本轮 **3个正例、26个负例**全部符合预期。原型使用真实row91的q/dq/controller/J作为有来源的payload，并明确未来站位、零twist窗口和Camera数据是 **synthetic fixture**；旧J只用于payload身份测试，绝不冒充未来站位actual J。原纯数值 `check_arrived_hold`、`validate_frame` 等直接用于相应消费者检查，没有导入或启动Host。

反例不只是读一个false标签：它实际改变target消费index/clock、repeat提交clock、连续样本数、pose/twist、request/world_goal、Stage/view/generation、controller previous/trust、接触力、Camera pose/request/product、frame/source-time和OFF计数，检查具体数值/身份不成立时拒绝。旧8步窗口另从raw复算，合格rows[84,86]、pair0，不能生成121样本证书。没有从这些synthetic通过生成authority事务或真实C。

## 5. 到位、arm接管和采集的三个独立条件

| 层 | 保留的条件/用途 | 本轮判断与拟议边界 |
|---|---|---|
| A：BASE_AT_GOAL | 最后carrier目标已在指定下一boundary消费；实际AGV对预先固定站位≤500µm/1mrad；完整实际source/原硬门成立 | 只证明到位。50µm M0传播门和方向/幅度witness仍分别检查；不由reference积分代替actual |
| B：READY_FOR_ARM_POSITIONING | 原root link-origin与carrier各自线/角范数≤1e−4；AGV与root另受原pose/twist一致性门；固定121连续样本/120新区间；原endpoint tracking、geometry/contact/joint/trust、目标无变化、零未消费base目标；当前有效的request/controller上下文 | 保留旧静止前提，不提出放宽速度的DLS合同。固定窗口任一失败即NOT_ESTABLISHED并结束该候选，不滑窗/无限被动等待。未来首命令及每步重新检查；本轮旧8样本不具此资格 |
| C：READY_FOR_ACQUISITION | 原Scanner2mm/0.25°；actual max\|dq\|≤.01rad/s；最终reference阶段121样本且≥1s；原守卫、当前请求绑定、真实Camera pose/optics、已确认OFF且无未retire旧请求 | B不替代C；Camera读回pose≤1e−4m/1e−4rad。这是允许原请求进入ON的前提，不能先伪造数据证明ready |

本表的层C是采集准入，**不是**authority的完成事件C。进入ON后还要独立验证正确product/request、event/frame一致、source_time严格晚于ON（integration额外门）、真实uint8 RGBA以及关闭后的OFF和custody，才能形成可提交的完成事实。CPU原型的 `acquisition_inputs` 汇总检查的是这些后续证据的组合，不是用未来frame反向证明ON之前ready。

旧各路径需要分清：`BaseHoldMonitor` 默认还调用 `validate_tracking` 的零运输姿态±0.1°门；它已有 `use_actual_envelope=True` 分支，只检查root tracking并由外层保留实际body-fixed envelope。后来的 `AgvParkingMonitor` 同样不要求归零。本候选沿已接受的actual包络/原trust语义；不把旧零姿态邻域偷偷施加给UNCHANGED_AUTHORED_TARGETS，也不修改旧默认。这种最小适配必须显式记录在新profile，不能宣称旧所有路径原样可用。

旧root/carrier停车数值和固定121窗口保持。优先下一里程碑将它作为有界、可失败的到位判别，失败后保留已成立的移动/旋转证据与具体不满足项，收口结束。即使B完整成立，也只交付actual快照与CPU preview；现有NumPy→ScanExecutor端口和浮动底座arm耦合仍未运行验证，不能自动开启joint写入。没有新增全身控制、base twist补偿、主动归零或“刹车”目标。

## 6. 从真实运动终点接管的CPU检查

从上一轮真实运动终点读取两份原 `mounted_drive_evidence_sample`：row83/completed85、t=0.7083333702757955s、raw行/sequence5404；row91/completed93、t=0.7750000404193997s、raw行/sequence5879。各自实际q/dq、agv/link6 pose、native六arm列J、COM、targets、controller完整状态保存在 `controller_handoff.json`；没有以名义值补齐实际字段，也未读失效view。

floating布局为native J `[1,7,6,12]`，body/joint名称按实际metatype映射，link6行及 `6+joint_ids` 的六个arm列单独抽取；base六列不混入arm解。两终点的native J均唯一匹配 **COM reference**：相对原解析COM J最大误差约9.56e−7/9.16e−7；错误地当actor origin时线部误差约0.1182，超过原1e−4。原 `adapt_jacobian` 只做一次COM→link6原点转换，再旋到actual AGV frame；不再次添加base运动贡献。

CPU使用实际copied J与原DLS方程（λ=.01）的float64 NumPy预览，随后调用原 `CommandIntegrator.propose`。没有实例化Torch控制器，没有声称与其float32舍入逐bit等价。原四秒 `FrozenPoseSegment` 从该时刻actual Scanner开始，目标仍是前述固定世界任务；第一参考为t=1/120。这个参考起点与反向生成任务是不同操作。

| 实际终点 | 原四秒参考首proposal | max\|q_cmd−actual\| rad | max\|q_cmd−原native position target\| rad | max\|dq_cmd\| rad/s |
|---|---|---:|---:|---:|
| row83 / completed85 | CPU接受 | 0.00220431119 | 0.000200324488 | 1.25292e−7 |
| row91 / completed93 | CPU接受 | 0.00217480735 | 约0.000200324488 | 1.23546e−7 |

两份 `q_IK=actual_q` preview均明确返回原 **previous**，dq_cmd=0；q_cmd不等于actual，且它会相对当前native零target引入约0.000200325rad变化。初始化锚点/previous来自本App c1真实状态，generation0、trust各±5°，不在运动终点重建。原命令相对previous的步长≤0.00125rad、命令速度≤.15rad/s、actual max|dq|≤.25rad/s、raw增量及command相对actual累计差≤.035rad、joint硬限margin20mrad等仍由原函数检查。表中q_cmd−actual约.0022rad不违反相对previous的步长门；CPU副本commit/setter均0。

两终点距任务Scanner goal仍约0.3393m/0.262rad，距站位约0.298m/15°；把最终world_goal直接交给DLS会被原trust拒绝。首微步可接受不证明当前位置能完成整条任务，更不证明已经到位。16项数值/上下文反例涵盖重置previous/anchor、generation改变、commanded-base替代actual、移动world_goal、dq/raw更新/trust越界，均被相应检查拒绝。

另做一个明确的 **NOMINAL_MODEL站位检查**：原END_POSE+GOAL_Q的FK与固定Scanner goal逐元素一致、pose误差[0,0]，GOAL_Q相对原snapshot trust的最小余量0.0785092017476rad。将row91的实际q作为历史姿态输入，在候选站位用纯FK/J重新计算，初始Scanner误差为4.664248mm/0.003369566rad；首四秒reference及direct-final两笔DLS preview都被原integrator接受，后者最大raw增量0.00280571922rad、dq_cmd0.00561143830rad/s。它支持该站位的任务用途和局部数值接入，不能预测未来actual、全程收敛、PD或arm几何。

实际row83虽单点v/w低于旧静止门，row91已超门；旧8停发窗口仍只有2个合格观测、0个内部连续pair。故分类是 **ARM_HANDOFF_CPU_PREVIEW_SUPPORTED / ACTUAL_ARM_ENABLE_BLOCKED / RUNTIME_UNVERIFIED**，不把preview支持写成实际arm接管已接通。

允许的小残余速度不能被当作未来严格误差上界。Scanner lever 必须从当前actual `||p_WS−p_WB||` 读取；移动底座的瞬时贡献满足 `||v_B||+||ω_B|| L`。初始站位误差500µm与1mrad在L≈2.841m时可对应约3.341mm的位置表示差；正确actual-base目标重表达让DLS处理这个静态差异，不能假设它已消失，也不能直接把它等同最终Scanner误差。

即便假设整段都维持旧速度上限且L恒为2.841m，8s的常twist场景仍可积累约3.073mm，超过Scanner2mm门。该计算只是条件场景，不是从单点速度推导未来界。原DLS每步使用actual base重算坐标，但无base前馈补偿；arm驱动还会产生新耦合，历史零joint提交运行没有给出此耦合的界。因此本报告没有依据放宽B或保证4/8s内保持稳定。未来真正arm命令必须逐步复查base/source/原保护和Scanner actual误差，失效先禁止后续命令、记录可能已生效的末笔并报告停止未确认，不能直接释放claim。

若未来需要从 `ActualOnlyController` 转入可提交实例，必须作为显式生命周期变更：旧只读实例在无pending carrier目标的合法owner边界退役；新实例继承其完整initial_q、previous、trust和generation，禁止用交接actual重置这些字段；DLS参考段可从当时actual Scanner开始插值到**原固定world_goal**，这只改变参考起点，不移动任务目标。首proposal须与原native targets、previous和actual分别比较，所有原限幅与真实setter/readback/commit顺序保留。这个切换尚未实现，本轮CPU副本没有commit。

新实例不能伪造旧object_id。未来端口须记录旧/新controller对象ID、继承数值状态hash和一次性transfer身份，在同owner边界消费旧handoff token后关闭旧提交权限，再核验新实例首proposal。后续只由新实例按真实commit递增generation；旧token不能对新对象重复使用。本轮只设计此必要变化，未建立可写实例或绕过现有对象身份检查。

## 7. Host、时间、失败和Camera组合边界

当前独立后端在原串行legacy callback owner内采样/提交；允许前次完整退出后的线程迁移，禁止重入、跳clock及跨代际。原Host则由 `_advance_physics()` 调用 `sim.step()`，D12的 `_step_physical_block()` 连续执行12物理步后构造execution report并调用唯一 `finalize_execution_transition()`。两者不能同时拥有physics推进权。

最小组合提案是保留新legacy后端作为唯一physics owner，Host消费每12个已完成且复制完毕的actual事实区间；Host适配分支不得再调用sim.step，命令仍只能在原owner的下一合法提交点发出。CPU事实转换成业务Torch tensor不等于再创建原生view；禁止第二SimulationView/世界和shadow actual。该方案尚未实施，本轮不实例化Host或建立claim。独立下一里程碑也不需要把整个carrier实现搬回旧环境类。

移动request/binding生命周期跨多个physics和D12业务周期；sample另有真实absolute completed/time/owner/scene身份。真实进展按实际AGV路径/角度及消费记录取得，不使用reference累计充actual。实际业务时长按原native时间差累计，不将整条移动压成瞬时零成本事件，也不每tick重新claim。未来送回原链的是执行阶段/actual进展、已用真实时间、可行性/失败原因、稳定/停止事实、Camera数据和custody；本轮不改reward、obs、mask/DVM、collector/HAPPO。

`_record_pending()` 的真实acquired与 `RawCaptureCustody` 之后，adapter仍需验证C/R；收到receipt后才retire。C必须由真实Scanner/Camera有效数据完成链产生，不能并行保留旧proxy几何完成或模拟Camera完成。R需原OFF/hold/health/no-data等释放证据；已有数据则按原custody走。一次底盘guard失败是本次执行失败，既不直接证明任务永久不可行，也不证明可安全释放。

取消/失败接口必须报告最后target是否可能已生效、是否未消费、已知actual和停止确认程度。停止新的carrier/arm提交不等于PD不再作用，也不等于底盘已安全停车；不得补写B0/零速度/刹车目标冒称rollback。当前probe的结束App只是实验故障收口，不是同App可复用的cancel/parking协议。未知时报告 `STOP_UNCONFIRMED`，保留custody，由authority依据后续确证事实处理。`IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF` 只用于整个App立即退出，不用于普通任务结束、reset或episode切换。

Camera方面，`actual_camera_pose()` 明确沿installed Fabric-aware lineage寻找 `HasWorldXform`，再对native link6×T_EC做pose比较；它不负责推进Fabric，也不代表曝光pose。Fabric-off native运动通过不能证明图形输出随动，当前原Camera消费者与新后端的组合状态是 **RUNTIME_UNVERIFIED/具体端口阻断**，不是已经证明Camera必然失败。后续最小验证点是原合法发布/render边界下，分别确认actual Camera pose/lineage、光学配置、正确request/product的严格fresh frame、真实RGBA与OFF/custody闭环；不能手动写Camera world pose修饰随动。该验证不在本轮或优先下一运动里程碑中启动。

## 8. 最小生产改动清单与具体批准项

本轮生产源码、已有profile和正式Q均只读。进入实施审阅的最小变更清单为：

1. 新私有planar contract/profile：固定M1N1 world_goal引用、AGV站位→carrier目标映射、量化序列、线/角witness、响应/arrival版本与新预算。不得原地改变2mm profile。
2. 新窄runtime分支复用原mounted scene、NumPy adapter、serial owner、原actual-only arm检查、hard/motion guards和compact journal；增加yaw响应及固定121停车观察，所有新目标仍仅一个carrier setter。
3. 新只读handoff snapshot/export与纯preview适配：绑定最后提交/消费、actual q/dq/J/pose、原controller state与固定任务目标；没有生产joint或Camera使能口。
4. 独立reviewer从原getter packet、提交链和clock重算新轨迹/线角响应/停车/交接条件；继续严格compact hydration、原首错/partial分层与role-aware closeout。薄入口只显式接线新profile，旧defaults保持。
5. 另一个后续阶段才审阅原ScanExecutor NumPy状态/J/command端口、controller上下文转交、Host等待事实的D12适配以及Fabric-off Camera输出验证；当前不把这些缺口顺带实施。

需要明确批准的新合同是：任务来源与确定AGV站位；本报告唯一距离/yaw/N和carrier转心映射；新的量化域/启动预算/固定线角辨识窗口；新profile的有界arrival观察与同boundary只读交接；下节新App/physics/wall预算。保留项是原物理参数、GPU/TGS/Fabric-off/NumPy后端、body-fixed包络、原硬/动态守卫、旧PARK数值、原Scanner门与authority。没有请求放宽旧静止门或批准实际arm/Camera控制。

## 9. 下一轮完整但有限的实施/运行里程碑建议

建议一次正常fresh App，只有普通工程修复才可使用另两个fresh槽：**总App≤3、累计owned-tree≤2700s**，与所有旧余额独立。每树≤900s；constructor≤180s；Stage≤120 outer updates且≤120s；PLAY建议≤2400 outer updates且≤360s；closing≤60s并计入900s，最后5s保留原有应急回收。PLAY墙钟较旧91测量任务增大是为本新1031上限提出的预算，不是对旧超时回写。outer与physics继续独立计数，CPU不能保证这些墙钟上限足够，超时按真实失败收口。

| 阶段 | 最大物理区间 / 写入 / 正常顺序 |
|---|---|
| fresh初始化 | ≤4；第一真实样本建唯一actual-only controller；最早第2样本对原门和新线/角预算重新准入；本次B0/A0/M0一次冻结，不复用历史b2或零向量 |
| 路线及最终重复 | N=900；P0身份+P1…P900移动+P901/P902终点重复，共903次carrier尝试/正常返回和903个指定下一boundary消费；每boundary至多一次setter |
| A与停车样本1 | row903消费P902之后零新提交，核定固定站位/方向/幅度终点；该boundary作为PARK样本1，不重复计物理步 |
| 固定停车窗口 | rows904…1023：120个新、真正无carrier/joint提交区间；连同row903共121样本、120h；任一原门/旧静止门失败立即NOT_ESTABLISHED，不滑窗或再加等待 |
| 只读handoff | 只有全部前置成立时，在row1023同boundary导出actual snapshot并作原CPU preview；新增physics=0、joint提交=0、Camera请求=0；这一步不触发Host claim/C/R |
| 停止/drain | owner退出后由主线程stop，≤4 drain；drain不补测量/停车/交接；compact前缀、独立raw重建和role-aware closeout照实分类 |

最高physics：`4 + 903 + 120 + 0 + 4 = 1031`；实际基准为b时测量row j对应绝对completed=b+j，不重编号原clock。measurement最多1023行，加初始化最多4行，**完整source acquisition上限1027**；另4 drain不采集。carrier最多903次、joint/root-state/force写0。原guard失败立即禁止后续提交；末笔异常或部分成功保留attempt/return/exception及pending消费不确定性，不回滚软件计数。真实可信的未响应、传播/角速度/原保护/停车失败已经形成有效判别，不能原配置重采筛选成功；仅工程路径/类型/记录等普通问题允许在新额度内修复。达到有效判别或预算后结束，不把剩余额度当下一阶段许可。

唯一physics owner仍为当前串行legacy机制；本里程碑不启动Host的sim.step。若移动完成而PARK首样本失败，保留完整移动终点和第一停车失败样本后收口，handoff为NOT_ESTABLISHED。即使所有条件通过，也只把实际快照可靠交给未来消费者的输入端，不启动arm、Camera或学习。

这份建议不是本轮运行授权。新里程碑不先重复2mm、Poisson或关闭正例；新增CPU回归只服务非零yaw/量化、固定停车窗口和handoff身份，原两份短参考通过不能替代新的真实响应。partial成功按已成立的平移、旋转、native线/角速度、到位和PARK分别记；PARK或交接失败不得被运动PASS或进程exit0覆盖。

## 10. 本轮CPU结果、复现和保护

全部分析通过固定环境 `C:\isaacenvs\isaac45_harl\python.exe` 执行，入口为 `D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B`。没有导入Kit/PhysX/CUDA或创建App；CPU原型设置禁止运行时模块的import barrier，最终记录禁用模块加载为空。原始native JSON仅离线读取，不调用native getter。

| CPU证据 | 结果及范围 |
|---|---|
| `cpu_planar_candidate.py` | N720/N900两候选；903包；3份历史q×903＝2709原几何函数检查；1正12负响应符合预期。输出v1的三个门缺口由下方补充明确处理 |
| `cpu_planar_response_extensions.py` | 2种速度相位模型各1022内部pair；903个q/−q等价包；真实COM偏移、未授权yaw及几何占用范围。没有证明未来native速度相位 |
| `cpu_planar_first_boundary.py` | 首边界1正5负，通过原pair函数及P0消费数值/clock检查；补齐基准→row1覆盖 |
| `cpu_planar_stop_response.py` | 9阶段响应＋5严格启动预算＋5actual站位＝19项符合预期。明确停发双对象门、局部门与完整PARK区别 |
| `cpu_controller_handoff.py` | 2份实际终点；6个原上下文proposal（4接受、2远目标拒绝）；16项反例；1个名义任务站位与2个名义proposal。commit/setter=0 |
| `cpu_handoff_contract.py` | 3正26负共29项符合预期；16行真实接口审计；实际row91字段与合成未来窗口/Camera数据分标。authority事务=0 |

以上计数不相加为新的“总资格通过数”：pair、几何姿态、接口反例和proposal是不同检查单位，并有交叉数据。所有接受结果只对应CPU数值与接口设计，真实yaw、121 PARK、arm控制和Camera组合均未获证明。

本轮分析修复如实保留：首版角量化预算补入短弧Log保守因子1.001，旧输出保存在 `R/initial_cpu_pass/`，最终轨迹字节未变；接口夹具读取实际raw的Jacobian字段/layout后修正普通解析错误；停发补充修正了Python重复尾pose引用导致的负例增量累加，改为逐行独立copy。三个v1消费者门缺口采用独立补充文件，没有覆盖原输出或改生产门限。各JSON记录来源hash、假设和修复范围。

上述六个入口均位于R，仅可作CPU复核；已封存输出应保留，不能为重跑删除或覆盖。`finalize_design.py` 只做本轮证据绑定、语法、相对链接和导航范围核对，不重复运行几何或控制矩阵；其 `--navigation` 模式记录本次唯一局部导航更新。最终 `protection.py final` 复核62个直接源码/Q、16个直接历史证据/报告、22个installed文件和30个资产；真实配置的hash/size/mtime、HEAD/index及原导航字节档案保持。详见最终两个核对JSON，保护范围是直接相关输入，没有重建全历史库存。

交付分类：**TASK_MOTION_AND_HANDOFF_DESIGN_COMPLETE；PLANAR_INPUT_CPU_FEASIBLE_UNDER_ASSUMPTIONS；ARRIVAL_CONSUMER_CONTRACT_PROPOSED；ARM_HANDOFF_CPU_PREVIEW_SUPPORTED / ACTUAL_ARM_ENABLE_BLOCKED；RUNTIME_UNVERIFIED。** 新结果等待GPT／用户审阅。App=0、physics=0、runtime控制写入=0、Git写=0；没有attempt、App准备、Host claim/C/R或旧预算消费。交付后停止。

## 辅助证据对应表

| 证据入口 | 用途 |
|---|---|
| [唯一候选与量化/几何](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/planar_candidate.json)；[903目标CSV](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/trajectory.csv)；[生成原型](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/cpu_planar_candidate.py) | 固定任务来源、完整输入、N比较、新预算及2709几何范围 |
| [主响应案例](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/response_cases.json)；[响应/几何补充](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/response_extensions.json) | 固定witness、速度相位、q符号、COM和通道；v1局部门缺口须结合下一行 |
| [首边界检查](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/first_boundary_checks.json)；[停发/预算/实际站位补充](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/stop_response_checks.json) | 基准→row1；阶段消费与双对象停发门；严格预算/actual固定站位拒绝 |
| [actual控制器交接预览](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/controller_handoff.json)；[预览原型](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/cpu_controller_handoff.py) | 两个真实终点、floating J、原previous/trust/generation、首proposal及名义站位用途 |
| [到位/采集接口及29项检查](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/handoff_contract.json)；[窄接口原型](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/cpu_handoff_contract.py) | 真实source行号/hash、可撤销handoff、Camera/authority边界 |
| [输入基线](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/baseline.json)；[最终保护核对](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/final_integrity.json)；[交付范围核对](../../../../../../../../logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/final_delivery.json) | 直接输入保护、语法/绑定/链接、旧导航完整保留与新局部变化 |
| [已接受2mm原报告](CR12_MOUNTED_IDENTIFIABLE_TRANSLATION_IMPLEMENTATION_AND_RUNTIME_REPORT.md)；[原raw](../../../../../../../../logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/attempt_01/probe_trace.jsonl)；[旧离线修正](../../../../../../../../logs/scan_assignment/20261020_cr12_mounted_identifiable_translation/repro/offline_outcome_correction.json) | 历史native事实；接受状态来自本轮用户说明，原报告/失败/预算不改 |
| [前置运动准入方案](../20261019/CR12_MOUNTED_MOTION_ADMISSION_AND_IDENTIFIABLE_TRAJECTORY_PLAN.md)；[关闭复用](../20261019/CR12_COMPACT_SEALING_AND_NATIVE_CLOSEOUT_RECOVERY_REPORT.md)；[原消费者导航](../20261012/CR12_CONTINUOUS_BASE_MOTION_API_AND_MINIMAL_BACKEND_PLAN.md) | 只定向复用当前仍适用的接口/封存/关闭，不恢复旧实现或剩余额度 |
