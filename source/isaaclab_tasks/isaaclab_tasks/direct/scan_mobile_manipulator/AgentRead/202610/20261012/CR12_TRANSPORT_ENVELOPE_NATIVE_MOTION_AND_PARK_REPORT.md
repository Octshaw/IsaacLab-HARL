# CR12 空间包络：原生移动与停车验证

日期：2026-10-12，Asia/Shanghai。本轮新结果待GPT/用户审阅，不自行声明REVIEW PASS。

## 1. 结论与接受边界

**已实施并取得有效真实首错：`CR12_TRANSPORT_ENVELOPE_NATIVE_MOVE_AND_PARK_FAIL`。** 唯一App在正式路线业务tick26触发原`MOBILE_NATIVE / fd_linear_mps`：同一agv link原点的区间FD与native速度差 **0.001750476567732663m/s > 0.0017m/s**。前25tick完整通过，第26tick物理与独立native读回已发生，后续post几何/render检查未运行。根部实际位置改变，而26行native root/AGV速度均为0；这不是旧0.1°门或累计时钟误拒。

本轮新增App **1/2后按真实物理首错停止**，无attempt_02。两组针对性CPU分别17方法/32子例、14方法/52子例通过；假物理完整840仅证明接线，不能替代本次PhysX结果。真实完成warm2＋26业务tick、2个完整D12＋partial2，root pose写26，velocity/额外joint-state写0。前120机制窗口未完成；完整720路线、停车121样本、Scanner/任务完成/任务间运输均NOT RUN。target/Conda自然exit0，监督exit1，原FAIL与raw保持。

用户已限定接受前轮初始化范围内的 `CR12_TRANSPORT_ENVELOPE_STATIC_HOLD_PASS` 和监督时钟CPU/离线修正；前轮原监督FAIL/exit1保持，没有被改写为修复后重跑通过。旧移动4/4、前轮静止1/2账本只读。本轮新额度独立0/2起算，只取得本轮所需的一份有效物理结论。旧零位±0.5°准备→±0.1°READY继续暂缓，不重复C0/C1或静止120前置。

Phase B CLOSED、固定执行/Camera/共同authority、L1/L2与L3核心学习事务接受范围保持；旧H0/C0运输FAIL、startup FAIL和L3原PARTIAL/exit1不回写。

路径：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator`，`E=scripts/environments`，`Q=source/isaaclab_tasks/test`，`B=logs/scan_assignment/20261012_cr12_transport_envelope_native_motion`，`R=B/repro`。日志为本机未纳入Git的辅助证据，新checkout不自动包含；主要数字、命令及限制在正文展开。

## 2. 工作区、最小接线与旧默认

工作目录 `E:\Project\IsaacLab_HARL`，branch `main`，HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，初始index为空。保留既有dirty/untracked与用户修改。解释器核实为 `C:\isaacenvs\isaac45_harl\python.exe`。

复用直接清单冻结259项输入、29资产、23 installed源码、115历史证据及真实user.config的hash/size/mtime。修改前复制直接涉及的共享源码和两份导航；记录器新增840上限接口的before副本及理由单独保存。未重建全仓库库存。

| 改动 | 作用及旧默认 |
|---|---|
| 新 `_cr12_transport_envelope_motion_profile.py` | 固定840/720/120、独立2App、180/1800秒、同包络/路线及禁用采集 |
| 新 `_cr12_native_time.py` | 纯stdlib固定时间表示，runtime/监督共用，不安装callback或修改dt |
| 新 `_cr12_transport_envelope_motion_runtime.py` | `EnvelopeMotionControl`窄继承已验证的actual准入/控制/记录，接原root writer、机制和停车监视器 |
| 新 `_cr12_transport_envelope_motion_scene.py` | 同钟观察当前stage、精确核对robot collider集合、排除未建模外部collider，再作原固定圆路径准入 |
| `_cr12_transport_envelope_runtime.py` | 提取可覆写manifest/writer/clock/interval/admission/after-camera hooks；旧静止默认仍120、无root写入 |
| `_cr12_mobile_base.py` | 拆出纯root tracking，机制与停车使用显式`use_actual_envelope`；默认仍执行旧zero-q门 |
| `_cr12_mobile_native.py` | 新模式显式clock contract，测量分母与原生失败包早存；旧默认writer与阈值保留 |
| `_cr12_transport_envelope_interval.py` | 新opt-in接受本步root command与native测量步长；原静止计算默认保持 |
| `_cr12_lifecycle_host.py`及原Camera初始化入口 | 新profile/case/factory互斥核验，scene准入，840诊断cap和Camera quota1许可；不改任务期限 |
| `_cr12_transport_recording.py` | `physical_diagnostic(..., diagnostic_tick_limit=840)`显式新调用，默认仍120；physical-first和缓存保护复用 |
| 新motion入口/监督及Q下3份针对性测试 | 原Host运行、v2诊断、独立预算、首错记录和正常所属进程收口 |

原executor、关节控制数学、原资产/安装源码、CPU几何合同/checker/path不变。新组合不调用旧moving constructor后捕获0.1°异常冒充准入，也不使用旧零位全盒自碰撞证书。

新显式case为 `cr12_transport_envelope_native_move_m1n1_v1`。MRTA仍只给task/viewpoint ID，路线、root写入及关节保持属于执行层。保留唯一Host、resolver/facade/authority、原控制器和physics dispatcher；不把CPU合同的production字段改成true作为runtime资格。

## 3. 唯一路线、阶段与时间

B0=(0,0,0.053m,yaw0)，B1=(0.3m,0,0.053m,yaw15°)。保持fixed_lift0_v1、world-fixed拓扑，唯一业务API为 `write_root_link_pose_to_sim → ArticulationView.set_root_transforms`；没有root velocity、父Xform/world anchor写入、carrier、joint-state重置或额外刷新physics。

名义路线6秒/720笔，使用原五次律 `s(u)=10u³−15u⁴+6u⁵`，进度 `u=k/720`；路线按整数tick调度，不因float32累计时间超过6秒而提交第721笔root命令。原Z、roll/pitch、控制积分dt和运动阈值保持。

| 阶段 | 冻结规则 |
|---|---|
| ADMISSION | 原warm2后合法claim/binding，空间/原控制/已加载场景及固定圆路径准入；actual q只冻结一次，不settle |
| NAV 1–120 | 正式路线前段，每tick首错停止；满120才评定原可辨识机制窗口 |
| NAV 121–720 | 仅同App前120机制通过后继续，同claim/控制器/q_ref，无重启路线 |
| PARK 721–840 | root写入止于720；tick720 post作为样本1，再推进120新ticks，共121连续实际样本，目标仍B1 |
| DIAGNOSTIC_STOP | 最多840业务/warm2/70个非终态D12，任务horizon360与admission3132不改；不进入Scanner/下一任务 |

请求physics dt与名义控制dt仍为double `1/120=0.008333333333333333`。当前installed `PhysicsContext`将其转换为120Hz，`SimulationManager.get_physics_dt()`返回Python `1.0/physics_hz`；这个配置读回并不证明callback dt表示。`SimulationContext._physics_timer_callback_fn`直接累加收到的step_size、integer step递增1。

结合上一轮已接受120行native原证据，本轮在App前固定 `h_native=float32(1/120)=0.008333333767950535`，用原warm2初态 `[2,2*h_native]`、`expected_time=t0+k*h_native`验证。残差界 **1e-12s**只覆盖该有限842 tick内的double算术，不吸收错误dt造成的系统漂移。installed绑定的float注解本身不证明C++位宽；固定表示依据是当前递推实现与已接受前轮实测，两者分列记录。

每步native index必须+1；runtime还与session业务k核对，clock helper本身是无游标的纯校验函数。FD/原生加速度测量分母与停车持续时间采用固定h_native，原controller积分和路线参考速度仍按名义dt。记录initial/native/expected clock及残差，不把每行actual当expected、不重置累计起点、不拟合本次失败数据。原每步clock/contact新鲜度门保持。新增三份相关installed源仅哈希保护，保护范围由23增至26，未修改源码。

## 4. 空间、路径与移动区间

唯一agv link B坐标系包络为 `[-.527,.527]×[-.430000031,.43000006104]×[-.053,3.30] m`；fixed内部余量0，可动20mm。原10完整部件visual∪collision、安装变换和1e-10m浮点几何比较精度保持；native来源误差单列，不能把float64运算精度当成测量精度。

原初始化场景仅单CR12、支撑地面及原Camera/灯光等资源。新scene准入读取当前stage的CollisionAPI和原world实例注册表，确认唯一robot子树和原Ground/CollisionPlane；遇到其他有效外部collider拒绝。不将未知现场地图登记为空地图。原fixed circle以agv原点为圆心，精确navigation radius约0.698037766228m，20mm不重复叠加；B0→B1一条XY线段覆盖名义yaw变化，无720×全身姿态穷举。

每步pre检查覆盖当前actual B/q、即将提交的root pose、条件性关节一步范围与root跟踪/漂移范围；不会因为当前native twist=0就把pose命令位移当0。当前中心self区间按原common ancestor消去共有刚体运动，B内包络也抵消共同root运动；两者不重复扣全局平移。

arm-ground在actual world关系中计算，单列actual→command的平移/旋转弦长、原0.5mm/0.001rad tracking tube、原速度界覆盖的一步条件漂移和来源不确定量。外部圆余量没有再次叠入内部ground/self预算。NAV有显式root command；PARK无root command，仍保留条件漂移界。所有post检查使用独立actual读回，不能用命令或参考代替。

外部路径、self/arm-body/arm-ground、contact分别检查；相邻/同body豁免、每侧2mm contact offset保持。agv支撑接触沿原豁免，arm-ground不豁免。整个dt内关节速度/root跟踪上界仍为 **CONDITIONAL**，前后读回通过不能证明步间不越界，不构成实机连续安全认证。

## 5. actual参考、控制和native读取

合法binding后以同钟actual q一次冻结参考，保留原q_cmd/dq_cmd、previous、generation、trust anchor与Scanner世界目标hash。仍为原 `propose(actual_q,actual_dq,q_ref) → targets提交/核验 → commit一次`，随后提交本步root pose，再由唯一Host推进一次physics。NAV→PARK不重设参考、不清速度、不写B1拉回，ready_for_arm保持禁用。

本次真实初态clock为`[2,0.01666666753590107]`，actual q/dq、原q_cmd/dq_cmd和previous均六轴0；准入preview generation0→0，未提交、未推进physics。q_ref复制冻结1次，26行内容和hash不变。26次原targets提交/commit对应generation1…26，无控制重建。gain2/s、alpha=1/60、名义dt=1/120保持。actual最大绝对q为tick15 joint_5的 **0.105235552668°**，该tick空间/独立守卫通过；最大绝对dq为0.0362047068775rad/s。实际q_ref为初始化零位，不能声称已经继承扫描末态。

独立provider先`SimulationView.update_articulations_kinematic`（不推进clock），再读backend root/link transforms、COM twists、COM局部偏置、q/dq、Jacobian；不以writer更新的robot.data缓存作actual。28次同步/读回对应原有初态/准入读数加26次业务读回，未增加physics。原生poses/velocities/q/dq/Jacobian为float32/cuda:0，`get_coms`为float32/CPU；native XYZW转导出WXYZ，COM线速度按`v_link=v_COM−ω×R*c`转换至world中agv link原点。实际root与agv body pose/twist一致，root COM与link twist均0，非零COM偏置不能解释零ω下的平移矛盾。

最后完整通过tick25，当前观测tick26。native writer成功observations=25，但getters26已成功并在FD守卫前复制原始包；不能把`last_accepted_clock=[27,0.22500001173466444]`冒充末clock`[28,0.23333334550261497]`。26行严格+1，冻结递推残差均0。初始化及已到达检查中root-body误差0，FK最大位置1.289122e-6m/姿态9.313244e-7rad，Jacobian最大差1.231132e-6，instantaneous twist最大差8.046864e-6，均在原门内；它们通过不表示FD通过。

实际Camera随动检查13次（初始1＋业务render12），最大位置差2.351890e-7m、姿态差2.018716e-7rad。tick26在render前停止，Camera该tick随动NOT_RUN。request/begin/ON、Camera update及产品完成事件均0，没有RGB/fresh采集资格。

root/body位置/朝向、FK、Jacobian、COM→link-origin twist转换、相邻姿态FD、tracking、增量/速度/加速度、render/Fabric/Camera时间边界仍按原阈值。FD线速度门0.0017m/s、角速度门0.0025rad/s；必须比较同一世界参考点和相邻actual时刻，不用FD覆盖native速度字段。

## 6. 针对性CPU与复用

控制/Host最终组 `cpu_motion_01`：**17方法/32子例PASS**，109.949秒，0失败/错误/跳过；输入源码前后hash一致，无App/Kit/CUDA。包含15个新方法及2个受影响原native默认代表性回归，没有重跑旧完整套件。

唯一完整canonical假物理正例运行840tick/70×D12、720次pose写入、840次targets/commit、420次render。tick720是停车样本1，tick840是样本121，120新停车tick跨度1.0000000521540642秒；末clock `[842,7.01666703261435]`。partial0、last-good840、claim1/liveowner保留，Camera采集/任务完成/terminal/history均0，ACK=false；实际新entry的v2保存产物供监督测试复用，不为监督再跑840。

非零准入夹具joint5=0.0024999999441206455rad（0.143239445581°），其余0；q_ref一次冻结，首q_cmd/dq_cmd仍0，沿用原previous/anchor。原0.1°模式拒绝、新模式按空间准入；缺120完整机制 verdict不得进入后段，840后拒绝再推进。

contact反例以原0.10001N在tick5失败：partial5、完整事务0、last-good4、root写入5、native observations4；本tick移动native post未调用，`native_sample_current=false`、后续geometry NOT_RUN，claim保留。零native twist反例证明120之前原FD线速度0.0017m/s门会拒绝位姿移动/原生速度0，并保留当tick完整包、禁止继续step/read；该短例临时raw未持久，不能从PASS日志补报精确tick或FD值。其他反例覆盖anchor拉回、错FK/COM、actual/command来源、原actual速度/contact/getter dtype、未知碰撞体、移动pre区间命令项及固定时间规则。原trust实现未改、anchor保留有断言，本组未重新运行trust超界负例。

CPU使用真实canonical/Host、原integrator、native provider/writer、几何/contact守卫及新入口记录；原executor调度由FakeSession替代，plant/native/Camera为明确夹具，executor真实提交/检查顺序另作AST核查。fake plant按命令解析生成位姿/速度，不模拟fixed-root或执行器动力学。

入口/监督最终组 `cpu_entry_supervisor_01`：**14方法/52子例PASS**，0失败/错误，源码hash稳定；仅消费上述已保存fake840数据，无新增physics/App，也不导入Torch。覆盖实际v2字段、root motion enclosure缺失/伪零命令、同钟native packet/cross-row actual、停车无写入、分层120/720/840、严格profile、旧120默认/新840记录上限、独立2App预算及constructor-only/工程修复重试边界。成功数据的CPU设备和进程退出项保留未获真实资格，不能把逻辑投影称为物理运行。

两层scene摘要按现API定义区分：`motion.scene_scope.scene_identity_sha256`与`path_admission.map_revision`为去掉self-hash字段后的scene revision；`motion/raw.scene_identity_sha256`为包含revision的完整scope内容digest。前者绑定路径，后者冻结后防变；不因命名差异改动已测runtime字节。

原几何12方法/29子例和路径10方法/11子例通过直接输入hash复用，分别37/8项字节一致，不重跑历史资格。受新opt-in hooks影响的旧默认采用定向回归；不把修改后的依赖称为旧结果全字节复用。CPU fake stage/physics/native只证明接线和拒绝行为，不冒充PhysX移动证据。

## 7. 实际App、首错或完成与进程

attempt_01于本机 **10:54:30.508–10:55:18.124** 运行。App构造28.922秒，全所属树47.609秒，41个观测所属PID全部退出；target PID23672/exit0，Conda PID27096/exit0，监督进程exit1。无超时、强杀、残留PID，console drain完成；启动诊断S=PASS。实际D3D12/GUI、cuda:0已成立，一次成功不证明历史120×0启动问题永久修复或唯一原因。

实际scene在warm2后确认单CR12、原10collider与地面，原`CameraInterfaceFixture`、Light保留；无其他已加载外部collider。路径半径 **0.6980377662281465m**，单XY线段准入；`empty_scene_declared`仅指该已加载collision范围，未知实物地图NOT_ASSESSED。scene revision=`4bf67ca0…ed672`，完整scope digest=`4038ce00…fd01b`，path digest=`aa35886e…8f07bf3`，逐tick绑定不变。

| 实际计数/覆盖 | 结果 |
|---|---|
| 业务/初始化/总受控physics | 26 / 2 / 28；无额外settle/刷新step |
| 完整非终态事务/partial | 2×D12 / 2；不补第3个事务 |
| root pose / velocity / 额外joint-state写 | 26 / 0 / 0 |
| joint targets / integrator commits | 26 / 26，generation26 |
| pre包络/移动区间，post包络 | 26 / 26，25；tick26 post未到达 |
| fully guarded / observed | 25 / 26，native机制120 verdict缺失 |
| NAV已完整检查/停车新ticks/停车样本 | 25 / 0 / 0；第26次root提交和物理单列保留 |
| 已检查pre/post可动余量最小值 | 60.048129202mm（tick25）；不外推第26tick post |
| 条件一步预算后余量最小值 | 43.058234421mm（tick26 pre） |
| pre self / arm-ground区间最小距离 | 10.928830131mm / 1232.043883408mm |

tick26 commanded x=0.000133726516358501m，actual x=0.000133731402456760m，actual yaw=0.006686324134°；相对初始实际位置总平移0.133726759mm。该前缀远未达到完整120tick机制资格，但单tick原FD合同已能判别。位置tracking误差9.263653e-8m、朝向3.794181e-9rad通过；不是root被完全拉回B0的观测。

| tick | native clock/time(s) | actual x(m) | native root link vx(m/s) | FD线速度差范数(m/s) |
|---|---|---|---|---|
| 24 | 26 / 0.2166666779667139 | 0.000105632469058037 | 0 | 0.00149521968912819 |
| 25 | 27 / 0.22500001173466444 | 0.000119144096970558 | 0 | 0.0016213952654818454 |
| 26 | 28 / 0.23333334550261497 | 0.000133731402456760 | 0 | **0.001750476567732663 > 0.0017** |

tick25→26实际位置增量范数1.4587305491892751e-5m，以冻结`h_native=0.008333333767950535s`作分母，FD平移向量为`[0.0017504765670498016,4.8894432617269245e-8,0]m/s`；native COM和转换后link线/角速度均`[0,0,0]`。相邻实际四元数得到FD角速度约`[3.686964e-8,5.590234e-7,0.0015278453677357]rad/s`；角差范数0.0015278454704511低于0.0025，但线门先抛错，不能称该tick后置角门已执行。tick26参考瞬时vx=0.0018173011867m/s、wz=0.0015858944604rad/s，仅作参考，不冒充native或区间平均值。

ROOT离线脚本从相邻raw actual位置/四元数独立复算全部26行FD，使用冻结时间与初态，和记录值相符（逐分量差<1e-8）；首错和最后三行上下文保存于runtime_audit_01。未修改生产/原raw，未追加读取失败后native，未使用第2次App。此次没有运行后的工程修复或监督修正。

沿原Windows GUI/D3D12/cuda:0/enable_cameras、external-forces-every-iteration、task-private配置和启动诊断。每App constructor≤180秒、所属树≤1800秒；全部App创建包括构造失败均计费，只由ROOT经owned-process supervisor启动。子agent只CPU。

已核实版本：Python3.10.20、PyTorch2.5.1+cu121、Isaac Sim4.5.0.0、IsaacLab0.36.23、NumPy1.26.4；RTX4060Ti、driver610.60。这里没有把nvidia-smi CUDA UMD标注当作Toolkit版本。

以下命令cwd均为`E:\Project\IsaacLab_HARL`。CPU准入实际执行命令：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/run_motion_runtime_cpu.py cpu_motion_01
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/run_entry_supervisor_cpu.py --output cpu_entry_supervisor_01
```

ROOT冻结→只准备私有配置→实际启动的顺序如下；freeze记录306直接输入、29资产、26 installed，freeze SHA256=`0ac0d0ba21916cfc2359a8c0d8f29be6a9c2632643e83882eef3b11c65a5a13b`。只有最后的supervise `--run`创建App；本节是执行记录，不授权重放或使用余额。

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/freeze_attempt.py --attempt 1
& 'C:/isaacenvs/isaac45_harl/python.exe' -X utf8 -B scripts/environments/supervise_cr12_transport_envelope_motion.py --prepare --attempt 1
& 'C:/isaacenvs/isaac45_harl/python.exe' -X utf8 -B scripts/environments/supervise_cr12_transport_envelope_motion.py --run --attempt 1
```

监督器实际创建的完整Windows子命令（逐字取command.json；非另一次运行）：

```text
D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u scripts/environments/run_cr12_transport_envelope_motion.py --usd-path E:\Project\IsaacLab_HARL\source\isaaclab_tasks\isaaclab_tasks\direct\scan_mobile_manipulator\assets\rokeaCR12\derived\fixed_lift0_v1\usd\cr12_fixed_lift0.usd --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261012_cr12_transport_envelope_native_motion\attempt_01 --device cuda:0 --external-forces-every-iteration on --enable_cameras --info --integration-case cr12_transport_envelope_native_move_m1n1_v1 --mobile-preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261012_cr12_transport_envelope_native_motion\attempt_01\preflight.json --gui-startup-diagnostics --mobile-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false"
```

子环境明确`PYTHONUTF8=1, HEADLESS=0, ENABLE_CAMERAS=1, LIVESTREAM=0, XR=0`。原private config派生过程没有修改真实user.config。只读算术复核与局部收口命令：

```powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -X utf8 -B logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/audit_actual.py 1
& 'C:/isaacenvs/isaac45_harl/python.exe' -X utf8 -B logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/closeout.py cpu_motion_01 cpu_entry_supervisor_01
```

`record_baseline.py`保存修改前直接输入/局部before副本，`verify_reuse.py`核对未变几何/路径，`read_versions.py`读取版本，`write_authorization.py`形成用户本轮独立2App记录；它们不创建App。一次性工具保存在R，正式入口/测试不依赖AgentRead中的日期脚本。

## 8. authority、失败记录、监督与停止

v2 physical-first保存initial、last-good25、observed26、首错native packet及26行raw，数值均finite；`runtime_summary_status=AVAILABLE`、`numeric_evidence_valid=true`。S独立prefix为`SAVED_PREFIX`，计数对齐、顺序、native clock、已通过前缀、首错持久化、末native包当前性六项均true。tick26 clock/joint/contact先通过；native FD失败；geometry/frame/render_clock后续为NOT_RUN，而非实测FAIL。pre区间通过也不能替代未执行的post。原`pose_summary.final_q/dq`精确等于raw25，是旧last-good摘要；observed末态引用raw26及v2 current native packet。`diagnostic_evidence_complete=false`来自原记录器对`OTHER_PHYSICAL_GUARD`的保守分类，不意味着第26行缺失；没有transport_recording_incomplete，末native/raw均非stale。

authority只有一次合法claim/binding；缓存最后已接受publication为store_version4/transition_generation1，owner0、completion_count0、failed_pair=false，明确`admitted_snapshot_is_current_authority=false`。失败partial2未形成新事务，绑定保留，stop为STOP_UNCONFIRMED。optional `pending_terminal_slots`查询遇poisoned coordinator，记录为secondary `LifecycleCoordinatorRuntimeError`；原MOBILE_NATIVE primary及物理证据已先落盘，未被覆盖。terminal/history/ACK为UNKNOWN/null，不补成0或PASS，也不以缓存publication证明poison后的current authority。

Camera release complete、errors为空、产品已关闭/资源释放；业务OFF quiet未确认（0机会），不能拿release代替OFF quiet或任务结束。未运行扫描C/R/F/U、扫描完成/失败的authority-delivery receipt或terminal ACK；两个完整D12已产生普通非终态facade step receipt。没有清owner或退役。最后camera switch实际disabled，begin/request/ON均0。

原S总完成谓词为FAIL，其中A/B与natural exit/startup instrumentation true。`completion_checks`走完整成功路径时访问缺失的`current_at_diagnostic_stop`并fail-closed，authority及其后的camera/F_recording/configuration/startup_recovery保留默认false；这些不是各项独立物理失败。报告采用原S的`prefix_evidence/layered_results`及保存字段区分：实际配置/源码hash未变、Camera disabled、资源release及启动诊断均有直接证据；整窗未完成仍不可写PASS。无需为改变汇总颜色修改S或重跑App，原S/exit1保持。

claim/binding、Camera request和任务完成分别统计。诊断允许live owner，不制造扫描C/R/F/U、扫描完成/失败的authority-delivery receipt、terminal/history/ACK或退役；资源release不等于任务完成。poison后不清poison、不读旧publication冒充current，不追加physics凑停车或OFF quiet。

## 9. 分层限制与唯一下一步

| 层 | 本轮结论与限制 |
|---|---|
| A 实现/CPU/路径/时间准入 | PASS；冻结306直接输入、29资产、26 installed；CPU不代表PhysX完整路线 |
| B 启动/初始化/claim/actual准入 | PASS；初始化附近、一次q_ref，已加载声明场景 |
| C 前120tick机制 | **FAILED_PHYSICAL_GUARD**：tick26原FD线速度门首错，完整机制窗口未完成 |
| D 完整720路线 | NOT_RUN；只运行上述前缀 |
| E 停写后121样本停车 | NOT_RUN；无停车样本或新停车step |
| F 记录/自然退出 | SAVED_PREFIX，原首错及当前包可审；target/Conda自然exit0，S业务FAIL/exit1；终态optional仍UNKNOWN |
| G Scanner/任务完成/任务间运输 | NOT_RUN |

**唯一下一步建议：限定在设计/源码层审计当前fixed-root是否存在受支持、能同时满足位姿与速度一致性的原生连续运动API。** 当前pose setter实现本身未承诺由位姿写入生成连续速度；本轮证据应作为该资格审计的反例，不授权新运行或替代实现。本轮不实施velocity/carrier或其他候选，不回到0.1°静止精度调试。此次结论仅否定当前API/同步/拓扑组合在原FD合同下的完整移动资格；不能证明全部fixed-root方案不可能，也未定位底层唯一物理原因。连续步间假设、任意姿态、真实轮式动力学和实机安全仍未验证。

结束时执行局部源码差异、语法、CPU输入hash/复用、报告新增链接、原始证据和保护文件检查；结果见closeout_audit。首轮链接检查因待生成的task_changes.patch尚不存在而停止，随后由已保护before副本生成该局部差异，再运行相同收口命令；没有更改运行源码、监督器或原始证据。29资产、26 installed、115历史证据、真实user.config hash/size/mtime、HEAD/index以及旧移动4/4/静止1/2保持。只局部更新两份导航，保留历史原文与原FAIL。此处收口PASS仅指保护/交付完整性，不改业务FAIL；本轮结果待GPT/用户审阅，已停止。

本轮没有root velocity注入、carrier/USD改造、回零/收拢/新READY、PD调参、包络扩张、扫描采集、任务间重入、蒙皮/双机、baseline/HAPPO/checkpoint或Git写操作。旧账本和历史报告保持；新结果不自动授予后续候选实施或扫描资格。

## 辅助证据对应表

| 结论/检查项 | 文件位置 | 关键字段或定位 | 用途 |
|---|---|---|---|
| 最小实现与旧默认 | [motion组合](../../../../../../../../scripts/environments/_cr12_transport_envelope_motion_runtime.py)、[native writer](../../../../../../../../scripts/environments/_cr12_mobile_native.py)、[时间](../../../../../../../../scripts/environments/_cr12_native_time.py)、[scene/path准入](../../../../../../../../scripts/environments/_cr12_transport_envelope_motion_scene.py) | EnvelopeMotionControl / RootMotionWriter / NativeClockContract / admit_motion_scene | 正式源码；当前物理失败不等于未实施 |
| 源码差异与保护 | [baseline](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/baseline.json)、[局部差异](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/task_changes.patch)、[收口](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/closeout_audit.json) | changed inputs / protected / index / original evidence hash | 不比较或撤销既有无关dirty，收口非业务PASS |
| 两组CPU | [控制/Host](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/cpu_motion_01/summary.json)、[入口/监督](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/cpu_entry_supervisor_01/summary.json) | methods/subtests/source_sha256；fake_complete840 | 假物理逻辑资格，日志及复现命令随summary关联 |
| 未变CPU复用/时间依据 | [复用核对](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/accepted_cpu_reuse.json)、[时间源码依据](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/time_source_audit.json) | 37/8输入；new_installed_source_sha256 | 未重跑历史，dt预先冻结而非本轮拟合 |
| App前冻结与实际命令 | [preflight](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/attempt_01/preflight.json)、[command](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/attempt_01/command.json)、[独立授权](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/authorization.json) | profile/direct_input_sha256/argv/maximum_apps | 原配置、输入及本轮2App边界 |
| 实际首错与v2诊断 | [result](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/attempt_01/result.json)、[逐tick原raw](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/attempt_01/transport_envelope_motion_ticks.jsonl) | transport_diagnostic；行25/26、native_packet、first_failure | 首错与last-good/current分开；未改原始结果 |
| 独立算术 | [runtime_audit_01](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/runtime_audit_01.json)、[复核脚本](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/repro/audit_actual.py) | failure_context / clock residual / original_evidence_sha256 | 相邻actual独立重算FD，无新App或raw修改 |
| 分层、启动及自然退出 | [原监督结果](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/attempt_01/supervisor_result.json)、[console](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/attempt_01/console.log)、[本轮Kit副本](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_native_motion/attempt_01/kit_20261012_105435.log) | prefix_evidence / layered_results / exit codes / owned PIDs / budget_after | S原false谓词与实际未运行层分开；Kit原路径为本机installed日志 |
| 已接受静止前置 | [前轮静止主报告](CR12_TRANSPORT_ENVELOPE_RUNTIME_HOLD_IMPLEMENTATION_REPORT.md) | 120业务tick与原FAIL/exit1、限定离线修复 | 本轮用户已接受有限范围；不回写历史 |
