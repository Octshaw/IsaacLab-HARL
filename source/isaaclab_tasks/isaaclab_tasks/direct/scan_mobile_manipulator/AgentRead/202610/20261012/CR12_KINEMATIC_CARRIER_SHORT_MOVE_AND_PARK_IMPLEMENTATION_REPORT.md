# CR12 Kinematic Carrier：最小实现与短导航／停车有界验证

日期：2026-10-12。状态：**实现与针对性 CPU 准入完成；真实初始化通过，GPU target API 不支持，短导航／停车未运行；本轮 STOP，待 GPT／用户审阅。**

## 1. 本轮答案与停止依据

当前安装的 GPU `RigidBodyView.set_kinematic_targets` **不能执行本候选的 carrier 目标提交**。attempt_02 的真实插件日志明确报告：

```text
[Error] [omni.physx.tensors.plugin] GPU Rigid Body View kinematic target setting not implemented.
Exception: Failed to set rigid body kinematic targets in backend
```

失败发生于首次 carrier target 调用，尚未进入第一个业务 physics tick。此前真实外部 carrier／floating CR12 composition、两个 native view、原参数读取、floating 六轴 Jacobian、actual 空间／控制准入和合法 claim／一次 q_ref 冻结均已取得证据。**初始化可用和 getter 可用不授予 target setter 可用资格。** 目标经 mount 的动态传播、NAV120 和 PARK121 样本仍未验证。

独立额度 **2/2 已用完**。attempt_01 在 App 构造中发生 `120×0` swapchain／access violation，未进入场景；按本轮明确授权原配置重试一次。attempt_02 得到上述 GPU 实现缺口后停止，没有第三次 App、后端替换、参数调整或额外 physics。原始两次 `CR12_KINEMATIC_CARRIER_SHORT_MOVE_AND_PARK_FAIL`／监督 exit1 保留。

本报告解释分类为 **GPU_TARGET_API_UNSUPPORTED / INITIALIZATION_PASS / MOTION_NOT_RUN / STOP**，不是完整 move-and-park PASS。没有证明所有 GPU／PhysX kinematic 机制均不可用；结论限于本机安装版本、当前 GPU RigidBodyView 接口和冻结候选。

## 2. 授权、环境和历史边界

用户本轮已限定接受[连续底盘运动接口与最小后端方案](CR12_CONTINUOUS_BASE_MOTION_API_AND_MINIMAL_BACKEND_PLAN.md)的源码／CPU结论，并授权“最小实现→CPU准入→最多2次独立App→报告”。本轮未把该前置接受升级为运行通过，也未自行标记 GPT REVIEW PASS。

工作目录 `E:\Project\IsaacLab_HARL`；解释器 `C:\isaacenvs\isaac45_harl\python.exe`，Python 3.10.20；Isaac Sim 4.5.0.0、Isaac Lab 0.36.23、NumPy 1.26.4、PyTorch 2.5.1+cu121。Windows GUI、D3D12、`cuda:0`、`enable_cameras`、显式 external-forces-every-iteration=on、任务私有 user.config 和既有启动观察器保持。

实际 branch=`main`，HEAD=`b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index 为空。开始时已有大量 tracked dirty／untracked；本轮基于直接相关文件的逐字节 before 快照分辨新增改动，未清理、暂存、提交或覆盖无关工作。`repro/baseline.json`保存开始时 status、解释器、版本和保护清单。

保护范围：原资产 **29** 份、安装源码 **26** 份、旧运行／预算证据 **21** 份、前轮设计证据 **6** 份；原 user.config 的 hash／size／mtime、HEAD／index 保持。原 `KinematicModel`、`CommandIntegrator`、native `THRESHOLDS` 的 AST 保持。原移动 **4/4**、静止 **1/2**、pose-only **1/2** 账本不变，不转用余额。

Phase B COMPLETE／GPT REVIEW PASS／CLOSED、固定 CR12／Camera／共同 authority、L1／L2／L3 已接受范围保持；L3 原 PARTIAL／监督 exit1 与离线纠正不改。[旧 pose-only tick26 FAIL](CR12_TRANSPORT_ENVELOPE_NATIVE_MOTION_AND_PARK_REPORT.md)和[初始化范围静止保持](CR12_TRANSPORT_ENVELOPE_RUNTIME_HOLD_IMPLEMENTATION_REPORT.md)的限定结论保持。本轮没有回到零位运输门、准备／收拢、PD 调参或世界 Scanner idle_hold。

本文缩写：`E=scripts/environments/`；`Q=source/isaaclab_tasks/test/`；`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`；`L=logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/`；`R=L/repro/`，均相对仓库根。

## 3. 实际实现及默认兼容

新增7个正式源码模块、4个针对性测试；局部修改7个既有模块。正式入口执行核心不加载 AgentRead 或日期 repro 脚本；日期目录仅承载本任务配置、冻结和证据。

| 文件／接口 | 本轮变化与作用 |
|---|---|
| `E/_cr12_kinematic_carrier.py` | cfg spawn 后、首次 reset 前 author 独立匿名层；composition 复验；共享 SimulationView 一次初始化；独立 carrier provider；carrier-only writer 与 raw-first 缓存。 |
| `E/_cr12_carrier_motion_profile.py` | 唯一私有 `cr12_kinematic_carrier_short_move_m1n1_v1`；冻结路线、时钟、采样位置、总误差预算、NAV／PARK和App cap。 |
| `E/_cr12_carrier_motion_runtime.py` | 复用实际包络／区间和原控制；短路线、场景 allowlist、初始失败缓存、一次 q_ref、停车和未推进失败 attempt 记录。 |
| `E/run_cr12_carrier_move_park.py` | 原 capture／Host／canonical facade 的显式入口；只执行合法 live binding 的诊断窗口，复用 v2 physical-first 收口。 |
| `E/supervise_cr12_carrier_move_park.py` | 独立2次账本、冻结／CPU核验、Windows owned Job、180s constructor／600s全树边界、分层完整结果与失败前缀判定。 |
| `E/_cr12_owned_process.py`、`E/_cr12_private_user_config.py` | 将本入口实际需要的既有 owned-process／配置辅助逻辑放在正常源码位置；不通过旧日期脚本执行核心功能。 |
| `E/_cr12_mobile_native.py`、`E/_cr12_pose_control.py` | 显式 `carrier_floating` layout；body_id 行、6+joint_id 列、COM／actor唯一适配；原 fixed 默认和数值门保持。 |
| `E/_cr12_runtime_support.py` | carrier profile 显式门；cfg 后 author、reset 前复验、跳过旧 world-anchor 校准，warm2 后初始化独立 view；原关节初始化顺序保持。 |
| `E/_cr12_lifecycle_host.py`、`E/_cr12_scan_executor.py` | 仅新 profile 增加240 cap、一次尝试边界、原始双 view 包在数值守卫前复制；唯一 Host physics 不变。 |
| `E/_cr12_transport_recording.py`、`E/run_cr12_single_view_capture.py` | v2 接受显式240诊断 cap（旧120／840保持）；新 profile Camera 白名单及可选参数转发，旧默认调用形状保持。 |
| `Q/test_cr12_kinematic_carrier.py`、`test_cr12_carrier_motion_runtime.py`、`test_cr12_carrier_motion_host.py`、`test_cr12_carrier_entry_supervisor.py` | author／native mapping、控制与canonical事务、首错、旧默认窄回归、入口／监督／独立预算。 |

### 3.1 独立派生拓扑

```text
/World/CR12Carrier     外部 kinematic RigidBody，无 collider／mesh
         |
/World/CR12CarrierMount  普通 FixedJoint，excludeFromArticulation=true
         |
/World/CR12/agv        dynamic floating ArticulationRoot
         └─ 原六轴链、Scanner、link_6/SingleViewCamera
```

原 `/World/CR12/root_joint` inactive，唯一有效 ArtRoot／PhysxArticulationAPI 在 agv；原7个刚体仍 dynamic，carrier 是 CR12 子树外兄弟。mount body0=carrier、body1=agv，两端 localPos=0／localRot=identity，enabled=true、collisionEnabled=false，无 drive／有限 break override。

carrier 的冻结工程参数为1kg、COM=0、principalAxes=identity、diagonal inertia=(.01,.01,.01)kg·m²；不代表硬件参数或原 CR12 新增动态负载。原7体／6轴／10 collider身份、质量／惯量／COM、joint frame／drive／限位／过滤／Scanner安装保持。原自碰撞、gravity、contact offset／rest、TGS／8-2请求和 external-forces 逻辑不改。

原资产通过 reference 复用，没有URDF重导入、mesh复制、Flatten或原资产写入。保存了独立 CPU composition 使用的紧凑 author 层；真实 App 的匿名 layer identifier 和完整 composition readback 留在 result 中。CPU层是重现 author 的辅助物，不冒称本轮 runtime Stage 的完整导出。

### 3.2 预先冻结的执行合同

`B0=(0,0,.053,yaw0)`，`B1=(.01,0,.053,yaw1°)`，`T_CB=I`。NAV按整数 `k=1..120`、`u=k/120`、`s=10u³−15u⁴+6u⁵`；参考导数用 `T=120*h`。名义控制dt仍1/120，固定 native `h=0.008333333767950535s`，不从本次raw拟合时钟。

预定tick120 post为停车样本1；121..240继续原arm保持、carrier target提交0，形成121样本／120*h。业务≤240、warm2单列／总受控≤242，D=12／最多20普通非终态事务；原horizon360和claim admission3132保持。终点可辨识门为位移≥.009m、旋转≥1°−.002rad，拒绝完全未运动的反例。

唯一包络仍为agv frame：`[-.527,.527] × [-.430000031,.43000006104] × [-.053,3.30]m`；fixed余量0、moving／Scanner内部20mm，visual∪collision来源保持。路径圆半径约.698037766228m；pre-step覆盖actual B/q→本步目标对应B→原总tracking范围，步间动力学界仍 **CONDITIONAL**。

实际agv总tracking仍≤.5mm／.001rad；carrier／mount分项不能各领一份总预算再相加。FD门仍.0017m/s／.0025rad/s；速度／加速度原门.1m/s、.15rad/s、.1m/s²、.3rad/s²。停车实际agv位置／姿态沿用总门，线／角速度分别≤1e-4；carrier也需真实保持。没有新增任意狭窄mount独立门。

原arm `propose(actual_q, actual_dq, frozen_q_ref)`→targets提交及核验→commit一次，之后只给carrier一次target，Host只step一次。S2a为target后未同步snapshot，S4a为physics后同步前snapshot，冻结getter为articulation root transform／twist和carrier transform／twist／CPU COM；S4按原合法同步复制完整双view原始包后才进入joint／contact、FK／J／twist／FD、包络／frame及原render／Camera检查。S2a／S4a不代替S4，也不新增physics或setter。

native target格式为连续float32 `(1,7)` XYZW。API逻辑索引uint32 `[0]`；本机Torch frontend的`as_contiguous_uint32`实际使用同device `torch.int32`存储，已按安装源码实现与冻结。不给CR12 root pose／velocity／完整state写入，也不给carrier联写pose／velocity状态。

## 4. CPU准入：执行了什么、没有证明什么

| 组别与证据 | 结果／边界 |
|---|---|
| `cpu_author_03` | 原USD reference＋当前cfg显式kinematic=false、自碰撞true／8-2；实际生产author／validator完成2个正向结构检查、6个拒绝反例。独立core USD 0.22.11，App／physics／CUDA=0；不是PhysX parser测试。 |
| `cpu_native_03` | 8 methods／7 subtests PASS；实际新provider／writer、floating映射、原FK／COM数学、半包／初始化失败缓存等。fake native view，不证明GPU setter支持。 |
| `cpu_runtime_03` | 14 methods／6 subtests PASS；唯一一次完整fake240／20 D12，目标120、停车新120／样本121、q_ref一次、ready_for_arm=false；raw240和lifecycle20留存。 |
| `cpu_runtime_06` | 修复初始构造失败缓存后的14 methods／8 subtests短测PASS；不重复240。runtime／Host累计唯一15 methods／8 subtests。 |
| `cpu_runtime_07` | 最终两处snapshot说明纠正后的1 method／3 subtests PASS，29个当前源码hash稳定；不是全组最终字节重跑。 |
| `cpu_entry_supervisor_04` | 18 methods／71 subtests PASS；构造失败计费／同配置重试、真实producer的保存结果及逐行监督、未推进失败／初始化缓存／旧cap和入口默认。 |

canonical对象、原controller、provider／writer和entry记录逻辑是真实生产代码；plant／native数组／Camera与部分session为CPU fixture，production raw-capture顺序另作源码核对，synthetic USD不是实际GPU求解。没有重跑Phase B、旧CR12完整验收、旧840路线或姿态搜索。

失败与窄修复均保留：author01夹具缺少当前cfg显式kinematic=false，补齐后02通过，03再明确按实际自碰撞／8-2配置检查；runtime01发现目标前失败仍记上一attempt，补了Host新profile的begin-attempt顺序；runtime05的新增测试误期待DriveCheckError，而实际按原native守卫抛PoseCheckError，纠正测试后06通过。没有将这些CPU失败写成物理失败。

完整240在03只跑一次。其后变化限定为：`initialize_carrier_view`失败finally保存缓存；`CarrierMotionControl.__init__`失败except保存已取得的provider包；profile两处采样说明准确加入CPU COM getter。`runtime_03_07_compatibility.json`绑定原hash和这些差异，确认成功执行路径／数值合同不变。旧源码副本以逆补丁重建后SHA精确匹配原记录，明确标记reconstructed，未伪称当时另存快照。旧03 profile与当前严格profile比较按预期false；原raw运动／停车／authority检查仍通过，不改原03文件迎合比较。

## 5. 两次真实尝试与输入版本

| 项目 | attempt_01 | attempt_02 |
|---|---|---|
| 授权理由 | independent initial | constructor_same_configuration |
| App结果 | 构造期120×0 swapchain／access violation，无app_ready | constructor返回，真实场景／native／claim准入成功 |
| Constructor阶段 | begin后未返回；全树21.000s内异常退出 | 15.860s；相对监督开始19.235s ready |
| 首错 | D3D12窗口构造native异常 | 首次GPU carrier kinematic target API未实现 |
| 受控physics | 0；warm未开始 | warm2＋业务0 |
| 目标／Conda／监督exit | 3221225477 (0xC0000005)／4294967295／1 | 0／0／1 |
| 全所属进程树 | 21.000s，全部退出 | 25.657s，全部退出 |
| timeout／强杀／残留 | false／false／[] | false／false／[] |
| 预算后 | 1/2 | 2/2，remaining0 |

两次均满足180s constructor与600s全树上限。01异常退出不称正常关闭，唯一窗口根因仍UNKNOWN；02启动成功不回写01或宣称永久修复。02执行失败后的target／Conda自然exit0仅表示既有capture入口完成资源关闭，业务与监督FAIL保留。

01原`result.json.status=RUNNING`是native crash前留下的未完成记录，不代表所属进程仍存活；最终异常退出事实由owned supervisor、日志与process handles确立，该原字段未被回写。

冻结依据共345项direct inputs、29资产、26安装源码；独立授权hash `bb3878a7aebd52baf633e162cf687cdc9ff0401142d6a59eaf1ba07f20dc0566`。两次使用相同生产源码、profile、startup配置与安装文件；差异为attempt身份、独立输出／私有配置路径和前次失败证据链接。原source配置保持，两次private配置内容一致；两次input_code_unchanged／source_config_unchanged均true。`attempt_NN/preflight.json`是prepare后实际冻结版本，`R/attempt_NN_preflight.json`为prepare前记录，不混用其hash。

## 6. attempt_02：已观察的层与未运行的层

### 6.1 实际composition与native初始化

真实Stage复验原root inactive、agv唯一ArtRoot、自碰撞true／8-2及普通excluded mount身份。native Articulation报告 `fixed_base=false`、7 bodies、6 DOFs、agv root；carrier不在内部body列表。**10 collider为实际USD CollisionAPI遍历和原路径清单核验**，不是额外宣称独立native shape总数getter。

专用carrier RigidBodyView count=1、path=`/World/CR12Carrier`、max_shapes=0，与Articulation view独立。carrier transform／twist为CUDA float32，COM／mass／inertia属性getter在CPU；实读mass1、COM位置0／姿态identity、惯量对角`0.009999999776482582`。kinematic flag和mount exclude／frame仍仅有authored／composed证据，当前view无对应native flag getter。

共享`initialize_kinematic_bodies()`调用1次，前后clock均`[2,0.01666666753590107]`，无新增physics。原reset1、warm2、初始化joint-state写1保持，root-state初始化写0；业务额外joint-state写0，没有settle／准备／第二reset。

真实J shape=`(1,7,6,12)`／torch.float32／cuda:0；link6行6、arm列6..11。COM参考唯一匹配：COM线误差`4.3159058105e-7`、角`2.9802322388e-7`，原门均1e-4；actor候选线误差`.118532742977`被排除。前6个floating列未送入六轴控制，也未与agv twist重复叠加。初始FK位置误差`9.8758866626e-7m`、旋转`6.6304266398e-8rad`，初始link twist传播误差`6.2523861847e-11`。

### 6.2 actual准入、首命令与失败时序

合法claim／binding各1，store version1→2，task0／robot0；Scanner世界目标hash=`086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b`保持。q_ref是本次warm与原关节初始化后的actual `[0,0,0,0,0,0]`，冻结1次；不是从历史扫描末态加载，也不能称扫描末态继承。

初始包络可动最小余量`.060192016599999856m`，fixed余量0；首次条件区间预算后最小剩余`.043202111621090576m`。原actual／trust／command preview未改变generation或previous；首次真实arm position／velocity targets提交及验证1次，commit使generation0→1，q_cmd／dq_cmd均0。

随后第一次`set_kinematic_targets`进入GPU后端并被明确拒绝：target attempts=1、successful calls=0。Host的唯一sim.step尚未调用，business0、完成D12=0、partial physics=0；没有S2a、S4a或新S4 post样本。原raw仅1行`failed_unadvanced_attempt`，attempted_business_tick=1／business_step=0、target_submitted=false／physics_occurred=false，post_physics_guards=NOT_RUN；没有伪造第1个完成tick。

失败前最后实际clock仍是warm2边界。carrier actual XYZW为`[0,0,.05299999937415123,0,0,0,1]`、native twist全0。agv actual WXYZ为`[-2.9616057873e-7,1.3504177332e-7,.053000032901763916,1,-1.0306136500e-10,1.0365308611e-9,6.3529737027e-12]`；COM twist与link-origin twist分别保存，未互相覆盖。

初始mount平移偏差`3.2721777113e-7m`、旋转`2.0833225687e-9rad`，E_mount方向量保存。**这些是初始对齐证据**。原`carrier_metrics.agv_total_* = 0`使用初始actual root作为reference，只能按该来源解读；不能称对B0或首目标的真实跟踪误差为0。首个目标在区间记录与冻结公式中可定位；失败的setter未保存独立float32输入buffer副本，离线计算值只能标作重建参考，不能冒充成功接受或actual。

只读复算初始agv→冻结B0为`3.2715423733e-7m / 2.0833225687e-9rad`，carrier→B0为`6.2584876864e-10m / 0rad`。初始agv link-origin线／角速度norm分别`.0001277014967m/s / .0002014459729rad/s`；它们不是停车样本，不以此宣称PARK失败。已保存pre-interval中的首参考为x=`5.7149402006e-8m`、yaw=`9.9744523055e-8rad`。双view完整native read／sync各2次且均在同一warm2 clock；失败后没有新native读取。S2a／S4a packets为空，FD及业务速度／加速度／tracking计数均0。

### 6.3 业务、记录与收口限制

arm保持命令已commit而carrier目标拒绝，authority coordinator随后poison。cached admitted publication显示owner0、completion_count0，binding保留；它明确不是poison后的current authority。无扫描C／R／F／U或delivery，没有补齐D12。optional pending-terminal查询被poison拒绝，作为secondary原样保存；terminal slots／history／ACK为UNKNOWN，不补写0、不宣称完成或退役。

Camera沿原`/World/CR12/link_6/SingleViewCamera`初始化，request／begin／ON均0；carrier失败前没有业务render或移动后的Camera frame验证。资源release完成且无error，simulation.stop返回，target／Conda自然退出，全owned tree无残留。Camera初始化／OFF和资源释放不等于fresh扫描、OFF quiet完成或移动随动验收。

原v2将generic Exception归入`ENGINEERING_ERROR`，原监督把D按“physics未开始”记NOT_RUN；二者均保留。结合真实同run插件首错，本报告及新增只读审计明确为**当前GPU target API缺实现**，不授予“普通工程接线修复后可再采一次”的解释。`configuration=false`包含“不得有native fault”的完整成功条件，不表示实际D3D12／cuda:0／输入保护失败。`F_camera_disabled=false`包含240次完整窗口计数，不表示Camera曾ON；`F_recording_resources=false`包含完整成功／无secondary条件，不否定实际保存前缀与资源关闭。

| 验收层 | 本轮有据结论 |
|---|---|
| A CPU／构建前composition | PASS（限定结构、输入和实际加载场景） |
| B parser／floating布局／两个view／参数 | 初始化与getter准入PASS；GPU target能力单独FAIL_UNSUPPORTED |
| C actual空间／控制／claim／q_ref | 初始化和首命令前准入PASS；一次actual q_ref成立 |
| D 短导航／目标消费／agv速度／link传播 | target API首次尝试FAIL；NAV physics、运动FD及动态传播NOT_RUN |
| E 停发后的121样本停车 | NOT_RUN，停车样本0 |
| F Camera／独立守卫／记录／进程 | 初始守卫及Camera初始化证据可用；业务post守卫／移动frame NOT_RUN；首错前缀已保存；02自然退出成功、01异常退出保留 |
| G 长路线／扫描／任务间运输／蒙皮／双机 | 全部NOT_RUN |

没有物理轨迹可供移动tracking、FD、速度／加速度或停车通过／失败判断；没有由本轮得出mount动态稳定性结论。

## 7. 可复核命令

以下均在仓库根使用既有环境；不代表授予再次执行App权限。CPU路径中的编号是已经执行并保存的实际记录。

CPU命令按统一UTF-8／即时输出方式给出等效复核写法，逐字执行参数见各组summary；`cpu_native_03`记录的是`conda run -p ... python -B ...`。这些证据入口会拒绝覆盖已有输出，不能据此重置预算或覆盖原记录。

```powershell
Set-Location 'E:\Project\IsaacLab_HARL'
$cr12Conda = 'D:\miniconda3\Scripts\conda.exe'
$cr12Env = 'C:\isaacenvs\isaac45_harl'
$cr12Repro = 'logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/repro'
& $cr12Conda run --no-capture-output -p $cr12Env python -c 'import sys; print(sys.executable)'
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B "$cr12Repro/check_usd_author.py" cpu_author_03
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B "$cr12Repro/run_cpu_native.py" cpu_native_03
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B "$cr12Repro/run_carrier_runtime_cpu.py" cpu_runtime_03
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B "$cr12Repro/run_carrier_runtime_cpu.py" cpu_runtime_06 --quick
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B "$cr12Repro/check_carrier_profile_description.py"
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B "$cr12Repro/run_entry_supervisor_cpu.py" cpu_entry_supervisor_04
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B "$cr12Repro/audit_scope.py" scope_preflight_01.json
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B "$cr12Repro/freeze_attempt.py" --write-authorization
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B "$cr12Repro/freeze_attempt.py" --attempt 1
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B scripts/environments/supervise_cr12_carrier_move_park.py --prepare --attempt 1
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B scripts/environments/supervise_cr12_carrier_move_park.py --run --attempt 1
# 01构造失败且全树关闭后，同配置唯一重试：
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B "$cr12Repro/freeze_attempt.py" --attempt 2
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B scripts/environments/supervise_cr12_carrier_move_park.py --prepare --attempt 2
& $cr12Conda run --no-capture-output -p $cr12Env python -X utf8 -B scripts/environments/supervise_cr12_carrier_move_park.py --run --attempt 2
```

监督器实际owned child为同环境`python -u scripts/environments/run_cr12_carrier_move_park.py`，参数：

```text
--usd-path E:\Project\IsaacLab_HARL\source\isaaclab_tasks\isaaclab_tasks\direct\scan_mobile_manipulator\assets\rokeaCR12\derived\fixed_lift0_v1\usd\cr12_fixed_lift0.usd
--output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261012_cr12_kinematic_carrier_short_motion\attempt_02
--device cuda:0 --external-forces-every-iteration on --enable_cameras --info
--integration-case cr12_kinematic_carrier_short_move_m1n1_v1
--mobile-preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261012_cr12_kinematic_carrier_short_motion\attempt_02\preflight.json
--gui-startup-diagnostics --mobile-startup-diagnostics
--kit_args="--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/attempt_02/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false"
```

AppLauncher按原Windows入口加入D3D12相关参数；完整最终Kit argv、环境覆盖、PID／时间及私有配置差异保存在各attempt的command／supervisor／startup记录。不改驱动、DPI全局显示、安装文件或缓存。

## 8. 收口和唯一下一步

本轮授权链已完成到明确停止条件：实现存在、CPU接线通过、真实GPU初始化通过、目标API缺实现的首错被保留；原计划的短导航和停车未完成。额度耗尽，所有所属进程已关闭。没有扫描、长路线、任务间运输重入、训练、HAPPO、checkpoint或Git写操作。

收口保护审计`scope_final_01.json`通过：原29资产／26安装源码／21历史运行证据／6设计证据、配置hash／size／mtime及HEAD／index仍保持；只涉及已声明7个既有和11个新Python文件。`delivery_01/summary.json`记录18文件`py_compile`通过和当时15个新本地链接有效；后续仅说明文字与证据导航补充，由`delivery_final.json`另行核对最终文档、局部导航diff和原运行文件hash，不重复物理或CPU业务测试。

继承的345项direct清单也包含两个导航Markdown。它们在两次运行期间保持冻结字节，运行结束后才按本轮授权局部更新；最终审计把这2项文档变化单列，所有执行源码／资产／安装输入仍与冻结版本一致。首次收口审计因把文档也要求为运行前hash而拒绝，纠正审计范围后重新检查；没有改写preflight或原运行证据来消除此差异。

唯一下一步建议：**以这条明确的GPU接口实现缺口为依据，单独审查兼容的连续运动目标后端方案**，先说明具体受支持调用及与既有物理／控制合同的关系，再另行决定是否授权实现／运行。本轮不改成CPU物理、articulation内kinematic、root pose／velocity联写或不同mount，也不自动追加App。

导航：[当前交接](../../TASK_PROGRESS.md)／[报告主题索引](../../REPORT_INDEX.md)。本报告和runtime结果待审，旧报告、FAIL、exit码、raw和旧预算保持形成时事实。

## 9. 辅助证据

| 用途 | 路径及性质 |
|---|---|
| 开始状态／保护／before源码 | `R/baseline.json`、`R/before/`；包含字节一致的原导航副本。 |
| 原资产实际author结构 | `R/cpu_author_03/summary.json`、`carrier_author.usda`；独立USD，非runtime Stage导出。 |
| 最终CPU准入及兼容 | `R/cpu_native_03/summary.json`、`cpu_runtime_03/summary.json`、`cpu_runtime_06/summary.json`、`cpu_runtime_07/summary.json`、`cpu_entry_supervisor_04/summary.json`、`runtime_03_07_compatibility.json`；旧FAIL及中间组原位保留。 |
| 唯一完整fake240 | `R/cpu_runtime_03/fake_complete240/`的result／raw／lifecycle／evidence_kind；CPU fixture，与真实attempt分开。 |
| 授权／冻结／创建事实 | `L/authorization.json`、`L/app_budget/`、两次`preflight.json`／`command.json`；独立2/2。 |
| attempt01原始启动失败 | [result](../../../../../../../../logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/attempt_01/result.json)、[监督结果](../../../../../../../../logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/attempt_01/supervisor_result.json)、同目录console／Kit／startup windows。 |
| attempt02原始运行及首错 | [result](../../../../../../../../logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/attempt_02/result.json)、[监督结果](../../../../../../../../logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/attempt_02/supervisor_result.json)、[未推进attempt raw](../../../../../../../../logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/attempt_02/carrier_motion_ticks.jsonl)；console第7005行、同run Kit第6973行保留GPU未实现原文。 |
| 独立只读解释／数值审计 | [监督解释](../../../../../../../../logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/repro/runtime_supervisor_interpretation.json)、[两次尝试独立审计](../../../../../../../../logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/repro/carrier_attempts_independent_audit.json)；不改原result／raw／exit码，不提升为运行PASS。 |
| 源码／交付审计 | `R/scope_preflight_01.json`、[最终scope](../../../../../../../../logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/repro/scope_final_01.json)及对应patch、[语法与链接](../../../../../../../../logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/repro/delivery_01/summary.json)、[最终文档审计](../../../../../../../../logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/repro/delivery_final.json)；旧记录保持。 |

派生配置重现需要本机原29资产及所记录的安装版本；Git源码本身不携带全部本机资产／Kit二进制。没有逐帧RGB／录像、整个安装目录或历史库存复制。
