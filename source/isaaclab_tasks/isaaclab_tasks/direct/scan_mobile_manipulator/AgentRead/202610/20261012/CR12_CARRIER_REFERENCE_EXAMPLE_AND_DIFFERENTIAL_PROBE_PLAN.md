# CR12 Carrier Reference Example：来源保真审计与有界对照方案

日期：2026-10-12（Asia/Shanghai）。**PENDING_USER_REVIEW**。

## 1. 结论、既有接受范围与本轮边界

本轮选定当前安装的 **`DeformableBodyPoissonDemo` 刚体 MovingBody 目标路径**作为唯一主要参考。它通过 NumPy `RigidBodyView.set_kinematic_targets` 驱动带碰撞体的运动学Cube；软体梁只是原场景中的被连接对象，目标API本身不是soft-body接口。必要网格文件在本机，完整相关Python调用关系可追踪。原例没有MovingBody独立native运动断言，因此它仍是**待本机验证的参考来源，不是已知成功正对照**。

下一轮建议先保留该例全部物理对象、附件、碰撞过滤和原异步回调，执行原轨迹前三次目标，再做两个新时刻的停发观察。**只有参考成立后，才在fresh App/Stage中比较 NumPy→Torch CPU frontend及其buffer/descriptor接线这一项机制组。** 不先删除shape、软体梁或附件，也不迁入当前共享SimulationView。

分类：

- `SOURCE_REFERENCE_AUDIT_COMPLETE`。
- `CPU_ANALYSIS_CHECKS_PASS`：本轮最终10方法／47子例通过；只支持来源提取和观察合同。
- `REFERENCE_REPRO_PLAN_CONDITIONAL`：实现方案明确，本机backend、回调相位、native状态更新和异步收口仍须下一轮准入与实测；不是运动资格。
- `REFERENCE_RUNTIME_NOT_RUN`。本轮 **App=0、physics=0、CUDA操作=0、真实setter=0、训练/推理/checkpoint=0、Git写=0**。未prepare、未创建attempt或启动许可。

用户已限定接受[前轮GC报告](CR12_CARRIER_GPU_DYNAMICS_CPU_PIPELINE_CAPABILITY_REPORT.md)：GPU dynamics＋CPU tensor pipeline与原始CPU读回成立；setter正常None返回；首目标一步native未响应，`POST_STEP_TARGET_MISMATCH`成立，原因仍可能涉及消费、可观察性或fixture适用前提。后两目标、hold及速度相位未建立；sim.stop返回且自然退出，app.close后记录缺失、关闭PARTIAL保持。原GC **1/2不转用**，原监督exit1与其他历史失败不回写。

本轮没有发现足够源码证据，能将C判为一个明确的“漏调公开刷新函数”错误。没有给生产物理路径打补丁；后续分析不将“可能有差异”写成“找到唯一原因”。

## 2. 环境与定向保护

仓库 `E:\Project\IsaacLab_HARL`；main／HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index为空，已有dirty/untracked保留。解释器实查为 `C:\isaacenvs\isaac45_harl\python.exe`；Conda为 `D:\miniconda3\Scripts\conda.exe`。安装元数据：Isaac Sim4.5.0.0、Lab0.36.23、Torch2.5.1+cu121、NumPy1.26.4。元数据查询未导入Kit或初始化CUDA。

缩写（除I外均相对仓库根）：

- `I = C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/`
- `E = scripts/environments/`；`Q = source/isaaclab_tasks/test/`
- `T = source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`
- `L_gc = logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/`
- `R = logs/scan_assignment/20261012_cr12_carrier_reference_audit/repro/`

沿用L_gc已有保护清单及冻结记录，定向复核29资产、旧执行源码/测试、旧证据和预算；另保护GC三个源码及间接输入、10份运行原始文件、GC报告/准入/两个预算文件。真实user.config的hash、大小和mtime保持原值。只局部更新两份导航，不改旧主报告。没有全机缓存搜索、安装目录库存重建或下载示例资产。

本轮创建独立CPU辅助文件及本报告，不新增第三套App入口/监督器，也不修改GC、USD、carrier、Host、authority、机械臂、扫描或学习实现。源码哈希、资源检查及起始工作区在 `R/audit_snapshot.json`。

## 3. 参考选择与必要来源

### 3.1 唯一主例：Poisson的rigid MovingBody

以下安装相对路径以I为根；别名只用于后文定位：

| 别名 | 实际文件 | 主要定位 |
|---|---|---|
| P | `extsPhysics/omni.physx.internal/omni/physxinternal/scripts/internalScenes/DeformableBodyPoissonDemo.py` | class12；kit settings20–25；target30–51；view53–60；create67–187；STOPPED190–193 |
| A | `extsPhysics/omni.physx.demos/omni/physxdemos/utils/__init__.py` | Base61起；AsyncDemoBase251–424；ready/view/callback373–405 |
| M | `extsPhysics/omni.physx.demos/omni/physxdemos/__init__.py` | execute_scene316；open_new_stage822起；stage/create/settings862–910 |
| U | `extsPhysics/omni.physx/omni/physx/scripts/physicsUtils.py` | `_add_rigid`748–760、add_box763–794、add_rigid_box797–826 |
| S | `extsPhysics/omni.physx/omni/physx/scripts/utils.py` | async属性638–645 |
| V | `extsPhysics/omni.physics.tensors/omni/physics/tensors/impl/api.py` | view5–59、subspace163起、flush395–397、initialize436–441、getters2834–2884、target2912–2941 |
| N / H | 同目录 `frontend_np.py` / `frontend_torch.py` | dtype映射与转换/descriptor；N55–68、H75–88 |
| B | `extsPhysics/omni.physx/omni/physx/bindings/_physx.pyi` | GPU override1584起；公开pre/post1845–1858、legacy1860–1870 |
| G | `extsPhysics/omni.usd.schema.physx/plugins/PhysxSchema/resources/generatedSchema.usda` | fallback GPU176/200、external-forces195、TGS356、60Hz361 |

少量直接来源SHA256：

```text
P  2c0ac335138d84a8f4b7011170fe9b78d51119c37ca200a3b07b0828bffe152a
A  01e744087a9e596e71ad58fec73960ad4a7d1359006af3096911da05d1404063
M  4f638c3a0e6ce37e6d7f2ea02dad3be8de815a7dde364eef22ad1b7a50ea5522
N  88dc1760e4923f8d93fea279d38bb9c801f08aa056045f79a9ce2b36d84d5fa3
H  c89f3640bf9f05e7d56217cb70f86f67e6147610c1dc263c954505d99f1d7a2e
G  829db2f41e2558fd5797fb3d211f7ec327e7468f377ff1316051ca2da51e3176
```

本例仅引用一个网格资源：`I/extsPhysics/omni.physx.internal/data/usd/assets/box_high.usda`，本机存在，**198855 bytes、1538 points、3072三角面／9216顶点索引**，defaultPrim=`mesh`，文本未发现外部asset引用。SHA256 `fae119da855cad689084fe87d9f0189dd2184d7c2ab1a600a8f14c7b5d88a55e`。检查采用文本/纯Python数组解析，没有打开USD Stage、cooking或PhysX世界。资源层元数据Y-up，P的目标Stage为Z-up并对引用mesh显式变换；下一轮保留原组合，不擅自旋转/重烘焙。文件存在不等于cooking或native资源创建成功。

### 3.2 已审但不选作运行备选：Franka Nut and Bolt

原指定入口 `franka_helpers.py`、`FrankaNutBoltDemo.py`确实构成完整目标调用链，但其目标是带visual/collision资产、材料、instanceable的振动台。它使用NumPy独立view、`/World/envs/*` subspace、240Hz异步回调和60Hz振动FSM；振动台初始Z来自引用资产包围盒，旋转为Z轴180°。原例读取nut/bolt/hand，而没有对振动台自身做native响应断言。

该扩展目录定向检查未找到所需Staging及振动台USD；`get_demo_asset_path`拼接运行setting，默认来源经assets_paths指向版本化远程资源。没有下载或全机查缓存，故资源实际composition、质量和原scene配置不能补成已知。为避免依赖十个资产族及Franka应用删减，本轮不选它，不安排第二套运行方案。tensors.tests中定向同API查找没有找到可代用的rigid目标绝对响应测试；soft-body目标与只比较返回/缓存的测试不作为正例。

## 4. R0完整相关调用关系

### 4.1 创建、注册与原场景

R0指当前安装P及其A/M/U调用链，**未在本轮运行**。

1. Demo Manager新建empty Stage，设置timeCodesPerSecond=60，调用demo.create，再在首次app update应用demo.kit_settings。GUI入口默认应用；`execute_scene(..., apply_kit_settings=False)`的默认值会跳过，后续复现不能漏这一点。
2. P构造调用 `AsyncDemoBase(enable_tensor_api=True, enable_fabric=True)`。P.create设置Stage米制比例 **0.01m/unit（厘米）**、Z-up；在defaultPrim下创建physicsScene，重力0，S仅将updateType设为asynchronous。
3. P通过U创建 `/World/StaticBody` 和 `/World/MovingBody` 两个Cube。尺寸 `(30,100,100)` stage units；位置分别 `(0,0,150)`、`(115,0,150)`，单位旋转。Cube size=1，以scale表达尺寸；U给同prim加CollisionAPI、RigidBodyAPI和MassAPI density=1，初始线/角速度0；P再设kinematic=true。它们不是articulation或普通joint成员。
4. `/World/DeformableBeam` 引用本地box_high，位置 `(57.5,0,150)`、scale `(100,50,50)`、单位旋转。`AddDeformableBodyComponent` 使用voxel_resolution=20、collision_simplification=true；材料Poisson比0.499、Young模量2000。保留原网格/cooking途径，不将fake tet数据当已生成资源。
5. beam下两个PhysicsAttachment/AutoAttachment分别连接StaticBody和MovingBody。保留两碰撞组的相互过滤关系、集合中的rigids/beam、原ground和light。body对scene没有另行写simulationOwner关系；单scene和路径可据composition确认，实际native注册仍须读取。
6. 原例没有为MovingBody显式指定mass、COM或惯量值；它们由density、几何、Stage单位及backend推导。本轮不填成C的1kg/COM0/惯量.01。下一轮保存native getter可取值，不用数学推断代替读回。

G提供未覆盖时的schema fallback：GPU dynamics=true、broadphase=GPU、TGS、60Hz、external-forces-every-iteration=false。P没有显式写这些字段；AddDeformableBodyComponent→deformableUtils这条Python链也没有偷偷设置scene GPU/pipeline。**schema fallback≠本机运行实值**；persistent GPU override可能覆盖，公开getter返回−1/schema、0/force CPU、1/force GPU。

P未显式写 `/physics/suppressReadback`。本轮定向配置查找未找到其默认值的可靠文本定义，不能借用C的Lab `device='cpu'`构造结果补成R0默认false。NumPy view要求CPU tensor backend（V33–43），因此原设计有CPU通道前提；真正setting和ordinal在运行前/运行时分别准入，不先称R0已验证GC。

### 4.2 View、提交与观察

A在PLAY后的首个legacy physics callback中先调用 `on_tensor_start`，再执行本次 `on_physics_step`。P在此自建 `create_simulation_view('numpy')`，使用默认stage_id=-1，对 `/World/MovingBody` 创建一个rigid view，断言count1，并保存self.sim避免生命周期提前结束。**P不调用set_subspace_roots**；不能把Franka的subspace规则移植过来。若再次STOP/PLAY，A会重置tensor-start标记；R1只允许一次PLAY代际，不复用旧view跨reset。

P每callback执行 `_time += dt`，以原幅度125 stage units、频率0.2Hz、phase=−π/2生成X位移。前半段不twist；后半段才用另一幅度和X轴扭转。每次新建NumPy float32 `(1,7)` XYZW目标，索引为长期保存的NumPy int32 `[0]`。V将indices转换为uint32，再传native descriptor；API正常完成返回None。原例持续提交，没有有限结束或两步hold合同。

原循环由Kit/timeline异步场景和physics事件驱动，不是Lab `sim.step(render=False)`。一个外层app update可含多个physics，app update计数不能替代step计数。

R0主要通过软体变形和视觉演示使用运动结果；没有读取MovingBody native pose/twist，也没有目标响应断言。P保存的 `_currentPos` 是命令派生值，**不能用于证明实际运动**。

旧legacy回调的精确pre/post相位存在来源歧义：Franka基类注释称after，core SimulationContext同API说明称before；B对legacy只承诺every step。显式 `subscribe_physics_on_step_events(..., pre_step, order)` 才给出明确before/after。不能从名字或一条注释给R0强加“该步已消费”。

P在SimulationEvent.STOPPED时把_time清零，并通过USD translate重置MovingBody初始位置。**STOP后重置是原例生命周期行为，不是目标响应或hold**；测量必须在STOP前封存。

## 5. R0、拟议R1与现有C的差异表

C为当前 `E/run_cr12_carrier_gc_target_capability_probe.py` 及helper。其原35/99和一次实测不重跑。表中“源”是源码事实，“运行”是已接受GC实测，“未知”不作因果结论。

| 项目 | R0／R1保留的事实 | C的事实 | 定位、证据等级、可能影响与区分方式 |
|---|---|---|---|
| body/shape | Cube同prim有Collision/RigidBody/Mass，两个kinematic刚体 | 无shape的Xform `/World/Carrier` | P99–113、U748–826；C composition运行。注册/shape可能影响能力，尚无“必须collider”证据；本次不选删shape试验 |
| 连接与接触 | MovingBody被AutoAttachment连接到deformable beam，保留ground/过滤 | 无连接、无其他物理对象 | P118–174；源。附件/负载不能证明无关，R1保留 |
| 单位/参数/父级 | cm、B0=(115,0,150)、identity、density1，mass/COM/inertia待读 | m、B0=(0,0,.053)、mass1/COM0/inertia.01已读 | P67–113；源/运行。不能把不同scale或自动质量当单因素已隔离 |
| scene求解 | async、gravity0；GPU/TGS60Hz为schema fallback | 显式GPU/GPU/TGS，1/120、外力逐迭代true | P77–81、S638、G176–361、C snapshots。原生组合先读回；R1不借C构造覆盖 |
| Stage/owner | Manager empty Stage、一个scene，无显式owner，首callback才建view | Lab reset建立共享view，随后dedicated body view | M822–893、A373–405、C393–404；源。stage generation/注册时机可能影响，暂无公开底层scene handle，不制造该getter |
| view/frontend | 新建NumPy SimulationView，默认stage_id，P无subspace设置，保存强引用 | 共享Torch CPU SimulationView，world subspace | P53–60、V5–59；源/运行。R1先原样保留；成功后只比较frontend组 |
| 目标/index描述 | NumPyfloat32连续(1,7)，int32输入→native uint32 | Torchfloat32 CPU，int32输入→native int32 | N/H转换源码；数值相等不能排除descriptor差异，也不能证明Torch错误；选为唯一后续D1 |
| target生命周期 | 每callback新数组，所有索引[0]；原周期轨迹 | 3个冻结micro目标，首目标一次提交 | P30–51；源。R1只截取原前三次，不加yaw、不扩大幅度/容差 |
| 推进与观察 | 原legacy callback，新增固定“下次同callback写前”native读回 | setter→immediate→显式simulate/fetch返回后post | P/A；C441–464与core `_step`；不同正式边界不能回写C的一步FAIL |
| getter刷新 | V每次调用backend填充，Python复用的是存储 | C在每次getter后独立clone/钟检查 | V2852–2884、C187–214；源。不是单纯Python缓存回显，但C++时效UNKNOWN；完整多目标顺序才给限定资格 |
| 初始化/flush | R0没有显式initialize_kinematic_bodies或flush | Lab reset内部执行报告初始化 | V395–397 flush无效、436–441报告初始化；源。未找到漏掉通用view.update的明确修复；不随意加调用 |
| 关闭 | 原STOPPED回零；native关闭后可能不回Python | sim.stop已返，nativeclose后记录缺失 | P190–193、SimulationApp561–617；源/运行。封存probe与外部退出分开 |

`get_transforms/get_velocities`每次确实调用backend，仍不能仅凭 `sim.step`返回断言某view已获得所需阶段的新状态。当前没有找到通用公开 `SimulationView.update()`；`flush()`已废弃、无效，`update_articulations_kinematic()`不适用于该独立刚体。因此本轮不给“加一次flush/refresh即可修复”的补丁。

## 6. R1：保留前提的有界参考复现设计

### 6.1 R0→R1改动逐项披露

| 类别 | 拟议改动 | 解释与限制 |
|---|---|---|
| 观测/输出 | 运行前source/resource哈希；public pre/post计数；实际输入副本、native getters、clock和原始错误；关闭前durable保存 | 不写target/pose/velocity以外的新物理状态；日志耗时可能影响async外层调度，必须记录实际step而不假设每update一步 |
| 观测/期限 | 原轨迹只调用前三次，随后不再提交，增加两次新interval hold；墙钟和物理上限 | 明确新增的有界观察合同，非R0自带断言；不称完整原演示通过 |
| 有来源依据的删除 | 不打开demo选择面板、不生成录像/图像文件；采用既有private窗口启动 | UI浏览与目标构造无直接数据依赖；保留source Stage创建顺序、原kit settings、图形/Fabric |
| 可能影响机制、不能删 | 两Cube/CollisionAPI/density、beam/两个attachments、过滤/ground、units、async、NumPy独立view、首次callback初始化 | 全部保留；本轮不凭推测去掉负载/碰撞/初始化 |
| 环境具体化 | 沿用本机GUI/D3D12/GPU0和task-private配置；读取原scene defaults/overrides | R0不是专门D3D12能力测试，此为R1具体条件；不强制改成C的Lab scene或solver外力参数 |

不搬运Franka应用，不删除P的任何物理对象。球灯及viewport场景设置成本小，也保留；原例没有需要下载的大型USD依赖。构建beam仍可能需要真实cooking/GPU资源，**下轮才验证**。

### 6.2 拟议接线（本轮未实现）

在现有GC入口/监督器中增加明确私有reference分支，保持C默认与旧证据模式不变；必要逻辑放正常 `E/_cr12_carrier_reference_runtime.py`，测试放Q。此文件本轮未创建。CPU `R/reference_contract.py`是分析原型，生产入口不得直接依赖日期repro目录。

R1分支只创建一个App、一个fresh Stage/physics scene，**不构造Lab SimulationContext、不调用Lab reset，不另外建共享或影子物理世界**。采用installed P类的repo-local窄派生包装：原create完整调用；原on_tensor_start完整调用；前三次原on_physics_step完整调用。wrapper仅拦截同一RigidBodyView的set_kinematic_targets来保存原数组和返回/错误；不改变原目标数学或参数。

Stage装载复用M的empty-stage入口和source顺序：on_startup→empty Stage回调→timeCodes60→原create→首次主线程update应用原kit_settings→确认后PLAY。必须确认defaultPrim为 `/World`，路径匹配count1；`execute_scene`默认不应用settings这一差异须显式处理。允许采用等价repo-local装载包装，但应逐项记录与M的差异，不能“直接new P然后play”省略设置。

P原kit settings保留：minFrameRate60、updateToUsd=true、updateVelocitiesToUsd=false、原viewport display设置；Fabric启用。不要求所有runtime状态只来自USD，目标证据仍用native getter。

在PLAY前只读保存scene authored/composed值、GPU override、suppressReadback、图形/Fabric设置。**不新增自动切换**：若CPU pipeline前提无法确认或GPU dynamics/scene条件被覆盖，报 `REFERENCE_CONFIGURATION_NOT_ESTABLISHED`，不在同App改变设置重试。首次原callback建view后核ordinal−1、NumPy原始buffer/device、stage代际/body/path/count、is_valid；不同组合不继续冒充本方案。

原例未显式调用kinematic报告初始化；R1也不擅加。view未ready、原生getter失败或初态不能读取即保留证据并停止；不能加warmup来凑合法初态。

### 6.3 唯一正式观察边界

**固定在下一次同一legacy callback的写入前读取上一目标结果。** 不把同次explicit post动态选作可通过的替代；本计划没有失败后追加观察/等待阶段。

| 原callback | 第一件观测动作 | 后续唯一目标动作 |
|---|---|---|
| c1 | on_tensor_start后native初态、参数与identity准入 | 保存原T1输入→setter→正常/异常及immediate独立native读回 |
| c2 | 写前读取T1结果，检查新的物理身份 | 仅T1通过才原T2，重复上述记录 |
| c3 | 写前读取T2结果 | 仅T2通过才原T3 |
| c4 | 写前读取T3结果 | 不再调用原target更新函数，不提交T4 |
| c5 | 第一个新停发interval实际位姿/raw | 不提交、不清速度、不写末位姿 |
| c6 | 第二个新停发interval实际位姿/raw | 封存probe并请求停止；此后物理另计drain |

三目标均来自P原轨迹前三callback：`_time += dt`，`x=115+125*(sin(2π·0.2·time−π/2)+1)`（stage cm）；y0、z150、单位旋转。只覆盖原拉伸段，不测试原后段twist或反向。名义h=1/60，拟冻结native期望 `float32(1/60)=0.01666666753590107s`，残差门1e-12s；必须先读回60Hz并核对实际callback，不能从失败数据拟合h。

初态以源初始pose和native读回相容为准，不按漂移重新定义目标。比较实际保存的float32目标；保存原double计算/量化信息。工程观察门新增为 **1e-6m＝1e-4 stage cm、旋转1e-6rad**，明确不是R0原有验收门。原第一目标已具有远高于该门的可分辨位移，不为可见性增加幅度；精确CPU样本见第10节。

PLAY前注册公开B的pre/post只读序号见证（固定order、保存subscription；不在callback内修改订阅）。两计数从同一scene/代际、同一预注册事件链的零点起算；在pre和post之间须pre=post+1，在pre之前或post之后须pre=post。所有原callback边界须处于同一可辨phase、同一线程/无重入、相邻 `Δpre=Δpost=1`、事件序号配对成立；五个实际interval均有唯一physics机会。若legacy在pre之后、solver之前，区间可能包含post(n)和pre(n+1)，不能错误要求同编号pre/post都完全落在区间内部。

这个计数见证只确认物理推进关系，不单独证明缓存新鲜或目标消费。phase未知/变化、多个step、重复时刻、代际变动或callback重入均 `INCONCLUSIVE/STOP`，不能按pose结果选择新的相位。每次getter/setter自身不得跨越物理身份；若发生并发跨步，保存partial然后停止。

## 7. 输入、实际状态、速度与成功条件

每次原setter之前，独立copy原NumPy目标和index，保存dtype/shape/stride/contiguity、subspace/world说明、body路径、stage/view代际、callback/pre/post序号、pre actual和native raw。回调内完成短小串行journal写入/flush后才能调用；不以主线程尚未落盘的队列元素充作durable输入证据。允许用现有线程安全队列传递停止请求和展示信息，不能在async回调里做USD结构编辑。

native observer直接使用该RigidBodyView的get_transforms/get_velocities，每次复制原始结果后再判断；不读target getter、命令 `_currentPos`、USD Xform或GUI图像。getter返回的同一存储包、pose与速度两字段都不是“两份独立证明”；本方案不另造旁路世界来凑独立性。这里“独立”仅指actual来源独立于命令生成。

setter正常None有效；同次native拒绝/异常即停止新提交。immediate实际跳到目标，或下一callback明显不匹配/不运动/stale/非有限，立即保存首错，不发后续目标。对于无法证明getter阶段有效的情况，保留较低层证据，不能只凭post匹配跳到完整资格。

始终保存raw native六维速度、合法读取阶段、clock和可确认的参考点/坐标系；初始mass/COM/inertia及frame可读项另存。若文档与读回不足以确认某参考点，标UNKNOWN。实际pose差形成的FD用stage单位到m的明确换算；参考区间速度来自冻结目标变化，三者分别保存。**raw零不单独阻断位姿协议，速度phase保持UNKNOWN，不用FD写回native或声明速度PASS。**

只有三次不同目标均满足pre一致、输入真实、调用无推进、immediate无重定位、下一固定callback实际响应、五个interval身份正确以及两个停发新时刻保持，才授予 **REFERENCE_TARGET_POSE_RESPONSE_OBSERVED**。同时标本fixture/NumPy/异步组合；不授予C、Torch、mount、长时停车、dynamic agv或学习资格。

## 8. 有界预算、停止与唯一后续差异

### 8.1 下一轮待审预算，不是本轮额度

拟议新独立总额度最多 **2个fresh App**：R1一次；仅R1完整响应且记录/退出条件可审后才D1一次。无同App切backend/重建第二世界，无有效失败后盲重试。旧GC1/2及其他旧余额完全不参与。本轮没有创建预算文件或attempt。

每case建议：constructor≤180s、全所属树≤600s、收口≤60s（包含在600s内，沿用既有owned-process/force记录）。停止态资源加载/Stage创建≤120次outer app update且≤120s；不要求尚未PLAY触发的native解析/cooking提前完成。PLAY后解析/cooking及观测共同服从playing outer update≤60次且≤30s，二者均服从全树上限。原例没有pre-PLAY cooking-ready保证；首次callback若不能合法读取，则停止，不追加隐式warmup。每update可含多个physics，绝不把这些update上限折算成physics数。显式render()/simulate()/fetch()调用0；图形由既有Kit update驱动，保存实际update及可取得render事件计数，不虚构GPU呈现帧数。

物理预算以原生pre/post与legacy序号实测并互斥归类：以c1冻结读回时已完成的post序号作为初始化末界，初始化最多4；c1→c6固定5个同相位测量interval（完成post序号增加5）；c6封存/失败后最多4个drain step，**总上限13**。c1之后首次消费T1的step属于测量，不再次计入初始化。只允许3次目标、6个协议callback、1次PLAY代际；不调用Lab reset。若c6处在某步pre与post之间，该尚未完成的step唯一计入drain；实际已开始/已完成总数均记录，每个post只归一类。

4步drain是本方案的审计/停止门，**不是源码保证异步一定能在4步内停住**。主线程收到停止请求即timeline.stop，继续计量到SimulationEvent.STOPPED；STOP通知不等于物理已停。超过任一上限立即判预算失败、禁新目标并按既有墙钟收口；仍落盘实际额外步，不能隐藏或充作预定hold。若无法在下一轮实现中可靠记录async边界，保持方案CONDITIONAL并停止准入，不靠无界update补齐。

### 8.2 D1：仅frontend/CPU buffer/descriptor组

R1成功后唯一优先差异为：保留相同P原scene/对象/shape/attachment、初态、来源哈希、Kit设置、callback/物理频率、轨迹、观察点、独立view生命周期；只把 `create_simulation_view('numpy')` 改为 `'torch'`，保持ordinal−1，并给同一setter提供Torch CPU连续float32目标及Torch int32索引。

原P继续以NumPy生成同样的三份目标；D1的窄提交适配在native调用前将它们转换为CPU Torch，保存**实际传入**buffer副本及指针/stride元数据。实例只创建一份对应frontend的SimulationView，不先创建NumPy view再追加Torch view。可通过注入小型tensorApi factory适配原on_tensor_start，明确这是D1的唯一机制组。

这一组包含frontend选择、buffer表示及uint32/int32 descriptor映射几个不可分割的变化，**不能声称只改了一行或定位到某个dtype的唯一根因**。CPU序列化值相等只能证明计划输入等值，不证明native descriptor语义等价。

D1必须新App/fresh Stage，从原B0、原_time0创建，不接着R1末态测。先比较初态、composition、effective设置、native参数、phase身份；任何其他条件不匹配，降为组合差异/INCONCLUSIVE，不能强行单因素归因。

| 实际分支 | 下一轮允许的限定解释与停止点 |
|---|---|
| R1未响应/配置或记录不合格 | 仍非正对照；不运行D1，不能排除shape/frontend/view等任一差异 |
| R1响应，D1不响应 | 支持frontend/buffer/descriptor机制组影响该固定组合，不能唯一定位Torch或索引类型 |
| R1和D1均响应 | 该frontend替换在所测scene可保留；不能据此安全删shape/beam/attachment或改共享view |
| 多项实际条件不一致 | 仅组合观察，不作单因素因果结论 |

完成上述最多两case即停止；不继续缩减到裸carrier，不接CR12，不做矩阵。

## 9. 关闭记录合同

新的输出设计将 `probe_evidence_complete` 与关闭/进程终态分开。c6或首错时先durable封存：输入/actual前缀、分层结论、最后合法观测clock与最后通过响应门的clock（分字段）、目标次数和计数。合法interval的FD/raw在响应判断前保存；即使c2不响应，最后观测也不能误回退c1。非法来源/格式/时钟的raw另存失败行，不假装合法actual。STOPPED导致的原P回零放入独立cleanup事件，不能覆盖封存包。

依次独立记录stop_requested、停止事件/调用返回（分别保存）、app_close_begin；若实际返回Python才写app_close_returned及post-close-clock，否则保持UNKNOWN。源码B和A都说明异步STOP与STOPPED不等价。R1没有Lab SimulationContext，不虚构sim.stop返回；如共用入口其他分支存在Lab sim，则继续保留既有 `_disable_app_control_on_stop_handle` 修复。

外部监督负责所属PID/creation-time、实际退出码、所有force actor及整树消失；沿用60秒收口，不建新进程管理框架。自然exit0不是probe PASS；反过来，已完整封存的probe也不因fast shutdown没返回Python而被清空或伪填。缺失关闭后physics独立读回时，写“最后已记录值／之后UNKNOWN”，不填0。

安装SimulationApp默认fast_shutdown=true，文档说明立即退出进程，close最终调用native shutdown。它与旧GC缺失Python尾部记录相容，但本轮未捕获唯一退出原因。合法的fast_shutdown=false会逐扩展关闭、改变耗时且仍不保证异常情况下返回；本方案不为补尾部标记默认改变该模式，更不单独开App测试关闭。旧GC `output_complete=false`、G PARTIAL和退出码不回写。

## 10. 本轮纯CPU原型与证据边界

本轮仅新增 `R/reference_contract.py`、`R/test_reference_contract.py`、`R/run_reference_cpu.py`：通过AST摘取原P目标方法、以capture-only fake view检查前三份原输入；用当前frontend源码的纯CPU转换/描述逻辑比较NumPy/Torch；用fake事件检查固定next-callback合同、echo/stale/重复时刻拒绝及关闭前封存职责。

前三份输入直接执行从P抽取的原方法AST及原create中的五个初值赋值；没有import示例。仅为这些零扭转目标提供Gf rotation替身，遇到非零twist即拒绝，不能由此证明完整旋转轨迹。source/schema/frontend哈希随结果记录。

| 原调用 | 源时间s（累计冻结float32 h） | 实际float32 X（stage cm） | Y / Z / XYZW |
|---|---|---|---|
| T1 | 0.01666666753590107 | 115.02741241455078 | 0 / 150 / (0,0,0,1) |
| T2 | 0.03333333507180214 | 115.10964965820312 | 同上 |
| T3 | 0.05000000260770321 | 115.24665832519531 | 同上 |

NumPy/Torch比较使用实际CPU数组/张量及抽取的原frontend转换/descriptor方法；TensorDesc/native dtype符号由纯Python替身提供，未加载native backend。两份目标均float32、shape(1,7)、连续、byte stride(28,4)，索引stride(4)；NumPy原int32经转换为uint32 descriptor，而Torch保留int32 descriptor。记录的内存地址只作CPU buffer身份信息，未由native解引用；数值相同与副本独立不授予native语义等价。

假事件使用显式synthetic来源。原型覆盖三目标/两hold、合法时钟与配对、错误来源/对象/frame/代际、重复时刻、stale、不响应、即时重定位、输入未封存/副本污染、异常返回/非有限及关闭前封存。判据成功只标 `CONTRACT_SATISFIED_ONLY`；getter阶段是否可合法取得、phase是否可辨和真实异步线程记录仍是下一轮实现/实测条件。

最终 `cpu_reference_03.json/.txt`：**CPU_ANALYSIS_CHECKS_PASS，10方法／47子例，exit0**。三文件AST语法检查及9份源码/资源前后hash一致；禁止runtime模块导入清单为空，CUDA未初始化，App/backend/physics/native setter均0。六个synthetic callback只证明合同逻辑，不证明实际native来源、线程或运动。

保留完整本轮过程：01为普通CPU测试标签缺引号引起NameError（10方法／39子例），修正后02为10／40 PASS。随后只读复核发现两个合同缺口：相位枚举未约束pre/post计数配对、首个响应失败的最后观测/FD可能未进入封存。窄修并补负例后03为10／47 PASS；01/02原输出及各自源码hash保留，不回写为最终实现结果。

实际执行命令（均为本轮新CPU原型）：

```powershell
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_reference_audit/repro/run_reference_cpu.py 01
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_reference_audit/repro/run_reference_cpu.py 02
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_reference_audit/repro/run_reference_cpu.py 03
```

**CPU fake响应不能构成本机正对照，未运行旧35/99、fake240、floating J、空间保持或Phase B套件。**

## 11. 本轮未实施事项与交付映射

本轮未启动App、未创建Stage/backend、未运行physics/CUDA/native setter、未实例化demo/Franka/CR12；未改生产carrier拓扑/资产、solver/PD、Host/authority/reward/schema、installed/驱动/依赖/桌面/user.config，未执行Git写操作。当前Phase B CLOSED、固定执行、L1/L2/L3及空间包络/静止保持原接受范围不变，历史L3 PARTIAL、pose-only FAIL、GPU未实现、USD/GC未响应及退出码保留。

下一轮实施者应先审阅本报告的R1保留项、callback观察合同、D1单机制组及新额度建议，再补repo-local运行接线/针对性CPU检查；**本报告不构成启动授权**。未知项是下轮有界验证要回答的问题，不用源码或fake提前授予物理通过。

辅助证据位于logs，受现有忽略规则影响，**仅本机可取、未提交，新checkout不会自动包含**。没有录像、逐帧RGB、安装目录副本或全历史manifest。

| 结论/检查项 | 文件位置 | 关键定位 | 支持范围 |
|---|---|---|---|
| 当前接受的GC基线 | [前轮主报告](CR12_CARRIER_GPU_DYNAMICS_CPU_PIPELINE_CAPABILITY_REPORT.md) | 第1、3、5、7节 | 用户限定接受；原文形成时待审及旧raw不回写 |
| 环境、来源、资源和保护 | [R/audit_snapshot.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_reference_audit/repro/audit_snapshot.json) | 15来源hash、box文本结构、旧保护结果 | 静态来源存在/未变；不是composition或runtime通过 |
| 纯CPU分析原型 | [R/reference_contract.py](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_reference_audit/repro/reference_contract.py) | source_targets、frontend转换、事件/关闭合同 | 不含App/backend；未来业务实现不得依赖日期目录 |
| CPU测试 | [R/test_reference_contract.py](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_reference_audit/repro/test_reference_contract.py)、[runner](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_reference_audit/repro/run_reference_cpu.py) | 原始输入、负例、关闭封存 | fake只验证工具/拟议判据 |
| CPU最终结果 | [R/cpu_reference_03.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_reference_audit/repro/cpu_reference_03.json)、[原始输出](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_reference_audit/repro/cpu_reference_03.txt) | 10/47、命令、source hash、禁止导入/零runtime | 本轮新增部分；无native能力证据 |
| CPU修正前过程 | [01](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_reference_audit/repro/cpu_reference_01.json)、[02](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_reference_audit/repro/cpu_reference_02.json) | 测试标签错误及修正；最终合同补充前版本 | 历史本轮输出保持，不当最终覆盖范围 |
| 最终保护与文档检查 | [R/delivery_checks.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_reference_audit/repro/delivery_checks.json) | 旧文件/输入/资源不变、链接、HEAD/index、无attempt | 不改变任何历史结论 |

当前导航：[TASK_PROGRESS](../../TASK_PROGRESS.md)／[REPORT_INDEX](../../REPORT_INDEX.md)。
