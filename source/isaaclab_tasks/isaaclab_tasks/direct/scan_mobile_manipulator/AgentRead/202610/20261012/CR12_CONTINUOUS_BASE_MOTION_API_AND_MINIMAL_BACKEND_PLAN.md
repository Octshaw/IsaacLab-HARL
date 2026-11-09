# CR12 连续底盘运动：接口审计与最小后端选择

日期：2026-10-12，Asia/Shanghai。本轮为源码/设计与独立CPU原型；新方案待GPT/用户审阅。

## 1. 唯一推荐与已接受前提

**推荐：articulation 外部的运动学承载体（kinematic carrier），通过 excluded 普通 fixed joint 连接浮动基座 CR12；使用 `RigidBodyView.set_kinematic_targets` 提交下一步 carrier 目标，由 physics 消费目标并经约束带动 agv。分类为 `RECOMMENDED_CANDIDATE_CONDITIONAL_GO`。** 不向 CR12 root 逐步写 pose 或 velocity，不把 FD 写回 native；本轮没有实现或运行该后端。

该选择保留 CR12 原七刚体/六轴、质量惯量、drive、十个 collider、Scanner/Camera 及 B=agv link 坐标系。改动是 world-fixed 挂载变为随 carrier 运动的外部约束，增加一个无碰撞形状的理想运动学驱动体。没有车轮/轮胎/悬挂，也没有新导航或全身控制器。新增承载体不代表更换机器人。

选择理由不是文件最少：当前 fixed-root 的 pose/velocity 状态 setter 没有提供已确认的连续运动消费语义，继续联写会引入积分、约束和字段回显的额外歧义；运动学目标有明确的下一物理步消费语义，外部普通 joint 有正式接口依据。**目前仍未取得“当前CR12＋此excluded mount＋cuda:0/TGS”的组合运行证据**；解析、GPU目标提交、约束跟踪和速度传播须在下一轮短段试验先通过。CONDITIONAL_GO不等于运行PASS。

用户已限定接受前轮：初始化范围内120业务tick静止空间保持；pose-only移动第26tick真实首错，last-good25/observed26，FD线差0.001750476567732663m/s超过原0.0017，actual root变化而native root/AGV COM与link twist为0，时间残差0。前120完整机制及720路线/停车未完成。原FAIL/监督exit1与原raw保持，不重算26行作为本轮主要工作，不否定所有fixed-root或无轮移动方式。

本轮分类：**SOURCE_AUDIT_COMPLETE / CPU_CONTRACT_CHECKS_PASS / RECOMMENDED_CANDIDATE_CONDITIONAL_GO / RUNTIME_NOT_RUN**。最终独立CPU检查为 **8方法/13子例PASS**；没有App、真实physics/render/Camera、CUDA、真实setter、生产资产/控制修改、训练/checkpoint或Git写操作。交付是一份可直接审阅的候选设计与短段判别计划，不是新运动方案的运行资格。

Phase B CLOSED、固定执行/Camera/共同authority和L1–L3接受边界不变；旧移动4/4、静止1/2、pose-only运动1/2账本只读。余额不是本轮运行授权。

## 2. 当前基线、证据等级与审计范围

cwd=`E:\Project\IsaacLab_HARL`，branch=`main`，HEAD=`b8c04d87db4eb720e845b4ebe794761f44d59ea5`；开始index为空，既有dirty/untracked保留。实际元数据重新核实：Python3.10.20，Isaac Sim4.5.0.0，Isaac Lab0.36.23，NumPy1.26.4，Torch2.5.1+cu121；只用`importlib.metadata`，未导入Isaac/torch或执行CUDA。Isaac Lab是当前本仓库editable源码，不能把它混称为另一份未核实的site-packages版本。

路径：`E=scripts/environments`；`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator`；`A=T/assets/rokeaCR12`；`I=C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim`；`P=source/isaaclab/isaaclab`；`R=logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro`。证据在本机logs中，受现有忽略规则影响，新checkout不自动包含；Git报告存在不等于运行资产已完整备份。

基线复用前轮29资产/26 installed哈希，只核必要23生产来源与21旧证据/账本，并保护真实user.config的hash/size/mtime、HEAD/index；没有重建全仓库历史库存。后续读到的少量新来源在接口证据清单单列哈希，结束复核。两份导航修改前保留字节副本，不重写历史报告。

| 证据等级 | 本轮可以声称 | 不能声称 |
|---|---|---|
| 当前SOURCE/API | 安装封装/说明/测试存在，参数和调用链如此 | 对CR12/GPU组合已经执行成功 |
| TEST-SOURCE | 指定测试涉及的拓扑、设备注册和断言 | 本轮运行了测试；未断言的速度语义也通过 |
| HISTORY-RUNTIME | 保存的26tick首错及限定静止事实 | 新carrier的物理表现 |
| CPU-MATH/FAKE | 变换、时序、映射、拒绝逻辑与数学反例 | PhysX求解、contact、GPU或Camera runtime |
| INFERENCE/PENDING-APP | 有接口前提的最小组合与可判别实验 | C++内部实现、实机安全或永久启动恢复 |

## 3. 当前失败组合到底做了什么

实际调用顺序仍是原关节targets/commit → `Articulation.write_root_link_pose_to_sim` → 唯一Host physics → `SimulationView.update_articulations_kinematic` → native getters/守卫。当前caller每步提交步末路线pose，未写root velocity。

当前`omni.physics.tensors`和`omni.physx` extension为 **106.5.7**；Isaac Sim VERSION为`4.5.0-rc.36+release.19112.f59b3005.gl`。精确底层PhysX SDK与外部5.4文档的一一对应未建立。下表路径均是实际本机源码，完整路径/行段/当前hash见`source_api_evidence.json`及`candidate_topology.json`。

| 问题/接口 | 当前来源与定位 | 明确支持/传递内容 | 限制 |
|---|---|---|---|
| root pose/state/velocity | `P/assets/articulation/articulation.py:303–315,344–471` | root-link state顺序调用pose及velocity；pose转XYZW后set_root_transforms；link velocity转COM后set_root_velocities | 没有运动目标/原子更新，也没有包装层fixed拒绝；不证明fixed输入速度参与下一步积分 |
| tensor后端边界 | `I/extsPhysics/omni.physics.tensors/omni/physics/tensors/impl/api.py:1185–1377` | float32数据与索引descriptor送`_backend`；独立getters | 到`_physicsTensors`绑定和plugin DLL为止，未取得/反汇编C++实现；world anchor是否内部被重设、fixed清零时机UNKNOWN |
| COM/link及缓存 | `P/assets/articulation/articulation_data.py:366–470`；tensor API:2123–2145 | actor/link pose与COM velocity区分；get_coms在CPU，其余当前provider状态在frontend设备；Lab有按timestamp缓存 | 不能把root setter更新的缓存当独立实际读回 |
| kinematic同步 | tensor API:419–433；tensor tests.py:1215–1240 | 更新运动学状态，包装层无step；GPU set_dof_positions后link transforms需刷新有测试 | 没有root速度重算/清零断言，不是目标消费接口 |
| kinematic数据初始化 | tensor API:436–441 | `SimulationView.initialize_kinematic_bodies()`使运动学体报告transforms/velocities | 下轮显式初始化/clock不变/视图有效性准入，不假设省略即可读；组合中的有效调用时机待实测 |
| 真正的目标入口 | tensor API:2912–2941 | `RigidBodyView.set_kinematic_targets`；专用kinematic-only view；float32 `(count,7)`目标、uint32唯一索引；说明示例含cpu/cuda:0 | 不作用于dynamic body/articulation link，不能直接对agv调用。设备示例不等于CR12/GPU组合测试 |
| fixed teleport测试 | `I/extsPhysics/omni.physx.tests/omni/physxtests/tests/PhysicsArticulationRootAPI.py:156–183` | fixed根USD位置修改后一步检查root与child位置 | 没检连续native速度，不是本轮target API |
| kinematic成员限制 | 同文件:140–154 | articulation内设置kinematic产生明确parser错误期望 | carrier必须在外；不能设agv kinematic |
| root velocity测试范围 | tensor tests.py:673–763,1869–1974,5704–5721 | floating Ant有非零root/link速度与10步传播断言，CC/GC/GG注册；fixed Franka/cabinet只比较多实例读数彼此一致 | CC=CPU dynamics/CPU pipeline，GC=GPU dynamics/CPU pipeline，GG=GPU dynamics/GPU pipeline；均仅阅读，且不能转借给carrier。fixed相等不等于非零输入被消费 |
| 外部普通joint构件 | `PhysicsJoint.py:1041–1095`、`articulationTestBase.py:153–161` | excluded普通D6作用于articulation的测试构件 | 不是推荐fixed mount＋kinematic carrier的完整正例，也未证明当前GPU组合 |
| 无碰撞carrier构件 | `PhysicsRigidBodyAPI.py:1149–1162,1205–1209` | 无collider的kinematic Xform、正质量1kg示例 | 不证明承载CR12或工程惯量候选已验证 |
| floating J布局 | tensor API:581–590,1762–1794 | fixed去根行/无base列，floating含根行/6base列；封装分配四维tensor | 参数shape合法不等于解析结果/COM参考点正确，仍需身份和原解析J比对 |

在上述tensor tests、PhysX tests和core.api tests中定向搜索，**未找到**rigid `set_kinematic_targets`消费、产生速度、停发后保持的对应正向测试；soft-body target是另一API。这里不宣称所有上游测试都不存在，只说明所审安装测试集没有提供该证明。

补足“目标如何消费”的官方背景：[PhysX 5.4.0 PxRigidDynamic](https://nvidia-omniverse.github.io/PhysX/physx/5.4.0/_api_build/class_px_rigid_dynamic.html)说明target保存到下一simulation step，多次提交覆盖，单步移动产生速度且随后归零；[5.4.0 Kinematic Actors](https://nvidia-omniverse.github.io/PhysX/physx/5.4.0/docs/RigidBodyDynamics.html)说明可作用于joint相连的dynamic actor，并呈理想无限质量驱动效果。它们支持候选的抽象，**不证明本机tensor速度清零相位或GPU挂载稳定性**。较新的[Omni Physics 107.3 joint支持表](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.3/dev_guide/rigid_bodies_articulations/joints.html)列普通fixed joint CPU/GPU均支持，仅作版本有差异的背景；本机106.5网页获取403，未借不可读页面作内容证据。

关键解释：pose setter更新Lab root pose相关缓存、使相关body缓存失效，并把world link pose转XYZW送到tensor `set_root_transforms`；该调用不带velocity参数。`write_root_link_velocity_to_sim`是另一条调用，把给定link-origin twist转换成COM twist后传`set_root_velocities`。`write_root_link_state_to_sim`只是依次调用二者，没有原子运动目标或fixed-root专用积分约定。后端是否同时修改world anchor、如何保持fixed根速度，Python层未给出完整说明；本机观察只证明后读回root位姿改变、速度0，不能宣称setter完全无效。

原world anchor由`_cr12_runtime_support.calibrate_root_anchor`在首physics前校准一次，没有业务逐tick写anchor。当前provider同步调用不是“运动控制”：它更新articulation运动学数据，不推进physics clock。安装测试说明某些GPU DOF状态写后需要它来刷新link变换；未证明它会保留、重算或清零root速度。本次旧raw没有setter后即时读数、也没有physics后/同步前的独立包，因此无法拆出本步总位移中外部重定位与physics演化各占多少，更不能唯一归因同步、fixed约束或PhysX缺陷。

native定义沿当前Lab数据封装：root/link transforms是world actor/link原点位姿；root/link velocities是world表达的COM twist。转换到agv link原点为

`v_B = v_COM − ω × (R_WB c_B)`，角速度不变。

FD是相邻已确认actual link原点位姿的区间估计；末native是后端在采样时刻提供的速度状态，两者不是同一种量。旧26行的COM与link原点速度均0，ω=0，非零COM偏置不会产生校正；首错的主要事实是有持续位姿变化而native速度为0，不是只讨论阈值差约3%。旧证据没有给C++函数内部状态分解。

## 4. 当前fixed拓扑的方向取舍

| 方向 | 具体调用及其问题 | 本轮取舍 |
|---|---|---|
| 原pose-only | 每步写末pose，physics后native root twist为0 | 本机已FAIL，不原样重试 |
| fixed root仅写velocity | 用`write_root_link_velocity_to_sim`输入world link twist，内部转COM；希望physics积分 | Python接口存在；当前fixed标志下是否参与积分/约束/传播未获证，且world-fixed仍无解释；不列为主选 |
| fixed pose＋velocity/完整state | 若写步末pose再给该区间速度，后端再积分可能双推进；若写步初pose＋瞬时速度则仍逐步覆盖actual并须解释固定约束 | 不是仅补一个setter即可成立；只有回显也不够。无本机支持此完整fixed/GPU语义的测试，不保留成并行实施路线 |
| articulation根设kinematic | 在原agv或其他articulation link设kinematic | 当前安装测试有明确冲突；不采用 |
| 独立floating根velocity控制 | 不写pose，只用速度推进；六自由度受gravity/contact/关节反作用 | 移除world-fixed本身不能保证Z/roll/pitch，需额外伺服或平面约束；本轮不选择这条新增控制问题的路线 |
| 外部kinematic carrier＋普通excluded fixed mount | 运动目标由后端在physics消费，通过普通约束影响floating CR12 | 唯一推荐，拓扑/调用清楚，求解误差及GPU组合待短段资格化 |

不保留第二套实施备选；没有证据说fixed速度setter必定非法，但缺乏把它排在目标机制之前的依据。若主选解析/GPU或真实守卫失败，先保留该首错并结束，不在同一App自动改成velocity联写或其他carrier结构。

## 5. 最小新拓扑与参数来源

旧资产通过reference复用；下一轮独立overlay/确定性author只在显式新profile下应用，所有author在构建physics之前完成。本轮只形成JSON/文本，不生成任何可加载USD/URDF。

```mermaid
flowchart LR
  W["World"] -->|"旧：articulation root fixed joint"| B["agv B"]
  B -->|"joint_1…6"| L["link_1…link_6 / Scanner / Camera"]
  C["新：外部 Kinematic Carrier"] -->|"普通 FixedJoint，excludeFromArticulation=true"| NB["agv B，浮动 ArticulationRootAPI"]
  NB -->|"原 joint_1…6"| NL["原六轴、Scanner、Camera"]
```

上图是连接关系，不是USD父子树。新carrier为`/World/CR12Carrier`，与`/World/CR12`并列，不能移动World或连带目标。新mount为`/World/CR12CarrierMount`，同样在articulation子树之外。

| Prim/连接 | 当前 | 推荐overlay中的明确改动 |
|---|---|---|
| `/World/CR12` | 原资产reference容器，七body为siblings | 保留reference/网格/材质；只应用显式派生author，不动原文件 |
| `/World/CR12/root_joint` | world(body0为空)→agv fixed，ArticulationRootAPI及PhysxArticulationAPI在此 | `active=false`，不得留第二个有效world连接或ArtRoot；新分支跳过旧world-anchor校准 |
| `/World/CR12/agv` | 非kinematic动态body，原B坐标/COM | 应用唯一有效ArticulationRootAPI＋PhysxArticulationAPI，复制原articulation属性；保持kinematicEnabled=false；预期native is_fixed_base=false |
| `link_1…link_6`与`joints/joint_1…6` | 原六轴链 | 不改刚体/关节frame、mass/inertia、drive、限位、collider或父子关节端点 |
| `/World/CR12Carrier` | 无 | 独立Xform＋RigidBodyAPI，rigidBodyEnabled=true、kinematicEnabled=true；不加ArtRoot/CollisionAPI/mesh；初始world pose与B0一致 |
| `/World/CR12CarrierMount` | 无 | `UsdPhysics.FixedJoint`，body0=carrier，body1=agv；两端localPos=0/localRot=单位WXYZ，jointEnabled=true，excludeFromArticulation=true，collisionEnabled=false；不设drive、不设有限break阈值 |
| Scanner与Camera | Scanner固定link6，Camera运行时挂link6 | 原路径/安装变换保持，不挂carrier；世界扫描目标不移动 |

原root接口的“fixed”与新普通FixedJoint不能混淆：新articulation自身root是floating，新增joint排除在其reduced-coordinate树之外，由普通约束solver挂到kinematic体。必须核实parser确实形成这个结果；不能因JSON如此命名就当native类型成立。

计数预期：articulation内部仍 **7 bodies / 6 arm DOFs / 10 colliders**；额外1个外部kinematic body、1个普通fixed mount（约束6个相对自由度），world-fixed连接移除。floating root有6个广义base列，但不增加六个可驱动arm joint，也不把carrier列并入arm Jacobian。CR12子树`make_cr12_cfg`的kinematic=false递归设置必须只作用于CR12，carrier是外部兄弟，不能被它覆盖。

CR12质量仍来自原URDF：总82.860365324kg，合并agv63.44074938kg；非零agv COM约`(0.00984751,0.000603783,0.610060757)m`。原六轴K=`(200,4000,2000,200,1000,150)`、D=`(20,550,166,12,37,7)`、effort=`(20,60,30,10,10,5)`、速度limit0.2rad/s和原惯量均保留；这些是已接受工程参数，不是厂家辨识值。self collision开、contact offset2mm/rest0、gravity/外力逐迭代与当前solver请求TGS/8-2不改。

新增carrier仅使用**工程候选**：mass=1kg、COM=(0,0,0)、principalAxes=单位四元数、diagonal inertia=(.01,.01,.01)kg·m²，正定且满足惯量三角关系。1kg有本机无collider测试构件先例，惯量数值没有厂家来源；对于kinematic驱动，它不作为新增动态载荷加到CR12总质量，solver呈理想驱动边界，不利用零质量动态体“稳定”机器人。未来setup必须验证仍为kinematic、没有默认collider/自动质量覆写，没有将参数误当真实硬件承载惯量。

GPU依据只到tensor cuda输入说明、普通joint构件和floating映射；没有exact carrier/mount/CR12 GPU正向测试。未知项是当前parser分类、专用kinematic view是否完整报告、普通mount与agv-ground/手臂反作用的实际误差，以及native速度采样相位。它们有唯一短实验判别，不需本轮宣称全部动力学静态证明。

Z、roll、pitch由carrier的平面目标（Z=.053m、roll=pitch=0）和普通fixed mount共同约束；agv有求解误差，须独立actual跟踪/速度/接触守卫。此处不是free floating不受控，也不是直接把agv设kinematic。carrier不可受环境反力改变路线，代表理想外部运动学驱动；agv/手臂仍有原重力/质量/惯量/contact。其无限驱动能力不能解释成真实底盘牵引力或硬件稳定性。

没有新增碰撞几何、重复CR12质量或额外环境接触对。carrier无CollisionAPI/mesh，表示驱动坐标体；不是一个未检查外形的实体车壳。原10collider和B盒/固定圆仍覆盖全部声明机器人几何；如果以后给carrier增加实体形状，本方案证书不自动覆盖，须另审且不能简单扩大盒。原agv-ground接触仍保留，mount与支撑contact是否竞争、臂端载荷下约束跟踪是否稳定为待实测风险，不删除地面/碰撞或调整solver掩盖。

## 6. 单步时间线、速度与停车合同

主选提交的是carrier actor-origin的下一步world pose目标，tensor格式`[x,y,z,qx,qy,qz,qw]`。不是瞬时速度命令，也不是对CR12 root pose状态的重定位。固定挂载`T_CB=I`时`T_WC_target=T_WB_ref`；一般写作`T_WC_target=T_WB_ref inv(T_CB)`，该固定变换在建模时冻结，不能逐步随actual更新。

一次性setup增加明确钩子：在原reset/warm2完成、当前`robot._physics_sim_view`有效且首次carrier状态读回之前，调用该共享view的`initialize_kinematic_bodies()`，创建仅匹配`/World/CR12Carrier`的RigidBodyView，并核对count1、path、kinematic属性、COM、device/数据形状及clock未变。该源码接口无Python step；若本机调用条件不满足、clock变化或视图无效即STOP，不加初始化physics来凑读数。此调用不是每tick补同步，也不另建SimulationContext。之后carrier targets为连续float32 `(1,7)`、index `[0]`为uint32且无重复，在既有cuda:0 frontend上提交；COM读回仍按实际接口device分别核对。

| 阶段 | 调用/数据时刻 | 是否推进physics |
|---|---|---|
| S0 | 保存上一步通过的actual agv/carrier pose、原生COM/link twist、q/dq、clock、身份；缺失/stale拒绝 | 否 |
| S1 | 按整数k构造末端carrier目标；用actual B/q＋目标＋条件tracking范围作空间pre准入；原`propose(actual_q,actual_dq,q_ref)`、targets核验、commit一次 | 否 |
| S2 | 独立carrier `RigidBodyView.set_kinematic_targets(target_xyzw, index0)`；不调用CR12 root pose/velocity setter、不重置joint state | 否 |
| S2a 可选诊断快照 | 只读carrier/CR12 native transform/velocity，记录setter后即时值；不在此调用额外kinematic update，不当后physics状态 | 否 |
| S3 | 唯一Host执行原一次physics；后端消费carrier target，普通mount经求解作用于agv/手臂 | **一次** |
| S4a 可选诊断快照 | physics返回后、原同步前的独立getters；只标同步前状态，不冒充最终一致包 | 否 |
| S4 | 原合法`update_articulations_kinematic`后同钟读取两个view；校验mapping/FK/J/传播/tracking/FD/contact/actual包络并保存完整包 | 否 |
| S5 | 原render边界更新Fabric/Camera pose随动，Camera采集disabled；首错之后未达项NOT_RUN | 否，render不增加业务physics |

未来S2a/S4a仅用于首次短机制诊断，getters必须在physics未进行时调用，依原Host同步点/返回边界；冻结前核对当前view合法性。读取可能触发host/device数据传输，不能仅凭“读取”假设绝无后端缓存影响；记录有无同步、clock和值，禁止增加隐藏physics或把S2a回显当运动通过。任何调用不被当前后端允许则停止并保留该接口事实，不调用native hook修补。

数据必须分栏：requested末pose、解析参考瞬时速度、参考区间速度、setter后即时actual、physics后同步前actual、最终同钟native、相邻actual FD。主选不提交reference velocity，floating agv的非零native速度必须由后端状态给出；仍须通过actual位移、各link传播及停车共同判别。**不能预设carrier的步后native速度必非零**：官方目标机制说明一步消费并将速度归零，却未规定本机tensor fetch/sync后具体清零相位。carrier保留独立target/actual/原生速度与时间相位记录，导航的原FD合同作用于dynamic agv，不能将carrier的内部目标速度或FD移填agv字段。carrier的post速度为0本身不够判定其未消费target；agv实际移动而原生速度违反原门仍是首错停止条件。

对于agv B原点到任一link L原点，瞬时传播的数学合同为

`v_L = v_B + ω_B × (p_L−p_B) + J_arm,linear(q) dq`，
`ω_L = ω_B + J_arm,angular(q) dq`。

J_arm必须是同一world参考系、正确actor/COM参考点转换后的六轴列。native link COM twist先独立转link原点；base贡献只加一次，不把floating J的base列再乘一遍。该关系测试本轮只验证数学；native每link读数/J布局需下一轮测量资格化。

时间沿已接受合同：名义控制dt=1/120不改；native固定h=float32(1/120)=0.008333333767950535，初态warm2，k整数严格+1，expected=t0+k*h，残差1e-12。命令路线按冻结N步进度构造；FD分母/native加速度与窗口跨度采用h，不重新拟合数据或扩大累计容差。

区间平均FD与末时刻native瞬时速度在加速度界A、端点位姿误差εp及速度来源误差εv下，平移可用条件界`A*h/2 + 2εp/h + εv`解释；参考加速度不能自动当actual步间加速度已被证明。kinematic carrier输出可能接近由两目标构造的区间速度，而dynamic agv仍是求解后状态，必须按来源分别标注。保留原root FD线0.0017m/s、角0.0025rad/s的工程拒绝门与原来源精度，不用tick26数值反向调门。角量使用world相对旋转对数；短段单yaw时数学定义明确，任意3D步间变化仍需额外条件，不能把离散通过提升为连续动力学证明。

停车采用明确的“最后目标完成后停止提交新的carrier目标，保留carrier最终位置及mount约束”策略。导航减速律末值导数为0，但收到最后目标不等于actual停车。最后导航post作为样本1，再推进120个新physics，期间无carrier target/CR12 root写入；原关节保持继续，q_ref/controller/generation不重置。carrier和agv都须满足固定B1/挂载关系及原agv位置0.5mm、姿态0.001rad、线/角速度1e-4的停车门，连续121时刻跨度120h。若停发后漂移、速度未归零或constraint失稳，首错停止；不临时改成每步写B1拉回。

下一轮仅短段结束并释放资源，`ready_for_arm=false`；停车通过后未来Scanner接续仍需独立授权，届时根据**actual** B/q进入原DLS，保持不可变Scanner世界目标，既不把目标搬到机器人当前坐标，也不把停车事件当扫描完成。

## 7. 最小兼容清单与消费者

| 接口/当前定位 | 下一轮最小显式适配 | 保留/仍须验证 |
|---|---|---|
| BasePoseProvider：`E/_cr12_mobile_native.py:132–259` | 新profile下增加carrier独立RigidBodyView、floating CR12布局；返回B=实际agv link pose、root COM原值及转换后link twist，carrier包单列；所有值保存clock/source | 不把carrier commanded pose当agv actual，不以Lab写入缓存为证据；两个view分别验证身份/device/dtype |
| 原资产/scene setup：`E/prepare_cr12_fixed_asset.py`、`E/_cr12_runtime_support.py:127–165,170–241,484–509,899–950` | 新派生scene构建钩子按JSON author/inspect；新profile不执行旧world-anchor校准；显式验证agv ArtRoot、旧root inactive、mount excluded及carrier outside | 原参数读回/接触/实例隔离继续，禁止仅删除fixed断言或捕获异常继续；原29资产不改 |
| 原六轴与Jacobian：`E/_cr12_pose_control.py:342–386`、`E/_cr12_scan_executor.py:72–80,233–257` | 新layout以名字映射原7body/6joint；floating dense J预期`(1,7,6,12)`，link行body_id（不再减1），arm列`6+joint_id`；link6即body_id6时行6，若名字顺序变则按路径核对，agv仍要求root行0 | 旧fixed布局`(1,6,6,6)`与row=body_id−1保留。前6列是floating base广义列，其参考点当前UNKNOWN，不用于控制或重复传播；只取arm列并继续原actor/COM唯一参考点匹配，含糊就拒绝 |
| root/body速度守卫：`E/_cr12_mobile_native.py:337–401,442–465` | 按floating映射验证每body COM/link twist，叠加独立agv link twist＋arm贡献一次；native完整原包先存，FD估计另列 | FK/J/instantaneous/速度/加速度/tracking/FD阈值保留；不根据carrier输入回显宣布通过 |
| 原机械臂：`E/_cr12_scan_executor.py:626–648,658–677` | 运输propose只接actual q/dq/q_ref，targets/commit原样；扫描DLS只在停车资格后接actual agv/link6 pose与抽出的六轴J | 原DLS不接base twist、不能补偿一个尚在移动的底盘；不新增全身控制。Scanner世界goal/hash始终冻结 |
| 空间/场景：`E/_cr12_transport_envelope_interval.py:113–229`、motion_scene | pre仍用actual B/q至本步声明B目标及条件误差范围；标注该目标由carrier/mount实现，额外监控mount误差；scene allowlist增加无碰撞carrier及一个mount | interval用条件速度界而非native twist数值，不能因当前速度0忽略本步target位移。B盒/导航圆、自碰撞与arm-ground等原保护保留；未知地图不视为空 |
| 进展/停车：`E/_cr12_transport_envelope_motion_runtime.py:165–192` | 路径进展继续actual root位置差；单独计carrier target submissions；停车读实际agv pose/link twist并检查carrier/mount；停止target后连续121样本 | 进展不来自reference速度积分。原停车门无放宽；q_ref/command/generation不重置 |
| Camera/Fabric：`E/_cr12_transport_envelope_runtime.py:337–350`、`E/_cr12_camera_mount.py:269` | 继续actual link6与Camera actual pose/clock随动检查；不手动补偿Camera | 当前这些检查不消费base twist；pose随动不等于fresh RGB或OFF确认 |
| Host/authority：`E/_cr12_lifecycle_host.py:327–342`及唯一physics dispatcher | 新显式profile/factory准入、两个view共享唯一physics；一个claim/binding、原非终态D12、诊断cap、partial和physical-first记录 | MRTA仍task ID；assignment读取actual Scanner pose/reach作几何cost，不读base velocity。reward/schema/fresh/OFF/receipt/退役条件不变 |

预期新增一个小型候选profile/配置清单author与carrier writer/provider组合（建议`_cr12_kinematic_carrier.py`，尚不存在），以及短段入口/监督与定向测试；共享文件仅增加显式layout/scene工厂/提交钩子、记录字段。不是把原pose-only writer原地改成速度输入。执行层日志、各body传播守卫、停车、Camera姿态与路径进展各自使用上述明确定义的数据；仅改日志不能完成接入。

主选是一个显式私有profile及窄writer/provider/layout策略，不建设双后端框架、第二套authority、控制器或physics循环。旧fixed/mobile/C0/C1/static/pose-only入口默认字节和语义保持；下一轮所有新入口必须以exact topology/profile/mapping匹配准入，不能捕获原fixed断言后继续。

## 8. 纯CPU原型与检查

只在R新增`contract_prototype.py / test_contract_prototype.py / run_cpu_checks.py`；使用NumPy、原`_cr12_pose_control.KinematicModel/CommandIntegrator`与`_cr12_native_time`，从原URDF读六轴几何。没有Kit/PhysX世界、真实setter或运行入口导入，禁止模块检查为空。

最终`cpu_contract_03`：**8方法/13子例PASS，0失败/错误，0.141秒**，6项直接源码/URDF哈希前后一致。01为初组PASS；02补上独立FK中心差分及NAV→PARK离散变化；03再明确假agv/真实carrier速度语义。三组原结果保留，独立覆盖仍8/13，不能累加成24/39，也没有重跑旧840、静止120或26行历史FD。

| 检查 | 结果与证明范围 |
|---|---|
| 平移/yaw、WXYZ↔XYZW、非零局部COM | world旋转后的COM/link速度往返；错误地把local偏置直接当world会不同，只证明代数 |
| 明确floating布局 | 打乱合法body/joint顺序仍按名字取row与arm列；carrier混入、root不为agv、缺失/重复joint、旧shape/错dtype/nonfinite/篡改row拒绝；base6列刻意填大数也不进入arm贡献 |
| base＋关节传播 | 非零q、dq、base yaw/twist和COM下，独立FK中心差分ε=1e-6s验证point线/角速度：最大差5.764604e-11m/s、5.333636e-12rad/s；不只与同一Jacobian公式自比 |
| 时序与反例 | submit不改假actual，未physics/sync不得读，重复physics拒绝；数学说明末pose＋速度再积分双推进，速度回显但无位移、位姿动/native0均被原FD门拒绝；停止发送速度与保持最后target不同 |
| 缺失/stale/原包 | 重复tick/错时钟/缺包/nonfinite拒绝，immutable原native元组不被FD估计写回；不构造canonical/runtime对象 |
| 停车 | 错位置、非零actual速度和重复样本拒绝，零命令本身不能通过；只是数学gate |
| 短完整解析序列 | 120导航＋120新停车，120次假目标提交、PARK零新提交，tick120–240恰121样本，原integrator240commit、anchor/q_ref/不可变Scanner世界目标保留 |

完整解析例q_ref=`[0,.01,-.01,0,.0025,0]rad`只是冻结的CPU夹具，actual q被假设保持，不模拟真实机械臂或证明该姿态空间准入。没有运行完整几何/contact或canonical Host；真实旧模块只是数学控制函数被调用。

120目标的实际时长定义为`120*h=1.0000000521540642s`，CPU参考导数按此参数计算，原controller nominal dt不改；第9节名义1秒连续上界稍保守。包含NAV→PARK的最大目标secant线/角速度 **0.0187465270894m/s / 0.0327188621025rad/s**，相邻secant变化/h最大 **0.0577135356467m/s² / 0.1007291220001rad/s²**，均在原上限内。末点瞬时参考与区间量的最大差分别 **0.0002405457050m/s / 0.0004198314555rad/s**，明确没有把两者直接要求恒等。

假模型的twist定义为“理想刚性mount下假设的floating-agv link测量等于区间secant”，**不是carrier真实post-fetch native速度的预测**。carrier原生清零相位、普通mount误差、GPU支持、真实停车、Camera、contact、实际空间与控制动力学均UNKNOWN/NOT_RUN。数学样本的PASS不会改变任何原物理FAIL或授予运行资格。

## 9. 下一轮唯一实施及最短判别计划（待审，不是本轮许可）

建议新独立 **最多1次App**，constructor≤180秒、所属进程树≤600秒；GUI/D3D12/cuda:0/原external-forces与private config不变。先完成explicit overlay与mapping/目标API的CPU准入，下一轮才可prepare/run，不调用旧三份账本余额。

| 阶段 | 待审步骤与硬停止 |
|---|---|
| 拓扑准入 | 原资产reference＋描述清单author；before-physics检查carrier outside/excluded mount/无world-fixed/唯一floating ArtRoot；初始化后确认两个view、7body/6arm DOF/12广义列及原参数，发现parser错误、kinematic进入articulation或布局不符立即停止 |
| 原初始化与claim | 只用原warm2，无新静止120或settle；一个合法task/claim/binding，同钟actual空间/原控制通过后冻结q_ref一次 |
| 正式短NAV | 单调quintic N=120，B0=(0,0,.053,0)→B1_short=(.01,0,.053,1°)，名义1秒；每步一个carrier target、原关节命令、一个Host physics，开始即启用所有原物理门及只读诊断，不等120再检查 |
| 可辨识/传播 | 不能用起步几帧小误差通过；短段总位移10mm/yaw1°显著大于tracking与来源误差；同步前后包定位回显、积分、约束拉回，独立agv/link/Camera actual跟随、native/FD一致；同App完成后才宣布该短段机制资格 |
| PARK | tick120 post为样本1，再120新ticks，121样本；停止carrier目标提交、无root写、原关节保持不重置，按actual目标/速度和连续clock判断 |
| STOP | 总业务≤240、warm2另计≤242、20个完整D12上限；首错partial不补齐。全部通过也立即诊断停止，不追加原720路线/扫描/学习 |

这是一条新候选的短机制路线，不声称完成原0.3m/15°的720tick路线。短段解析上界为`max s'=1.875`、`max |s''|=10√3/3`，因此名义线速度≤0.01875m/s、线加速度≤0.0577351m/s²、角速度≤0.0327249rad/s、角加速度≤0.1007667rad/s²；位于原0.1/0.15速度和0.1/0.3加速度上限内。这只约束命令，actual仍独立检查。PARK首样本能否过速度门是实测问题，不补写0或重设初态。

成功必须同时支持目标消费、native速度/各link传播、空间/contact/原控制、Camera pose边界和停发后保持；业务首错即停，不利用剩余时间改质量/PD/solver/contact filter、缩小空间余量或放宽FD门。运行资格不成立时保留primary、最后当前原始包、last-good/observed、资源退出事实及UNKNOWN项。以后若短段通过，再单独审阅原完整路线及Scanner接续；本轮不建设它们。

## 10. 交付、验证命令与停止

本轮仅新增本报告与R内独立分析材料，局部更新`TASK_PROGRESS.md / REPORT_INDEX.md`，保留原条目的历史待审标签并在当前导航说明前轮限定接受。两份导航原文的字节副本位于`R/nav_before/`；没有压缩或重写旧阶段记录。原报告、历史raw与FAIL/exit1保持。

收尾检查对纯JSON拓扑与原URDF的7体/6revolute/10碰撞、父子引用、agv COM和原总质量作独立静态核对；验证carrier在外、identity mount、唯一floating根/无world-fixed的**声明**、正惯量、Jacobian维度与目标格式一致。结果为静态设计关系PASS，未加载USD、未调用parser，不能证明新拓扑已被实际后端接受。最终JSON停车表述已统一为停发目标；此前草稿中的“重复末目标”与当前合同不一致，已在新设计文件中纠正，历史文件未动。

结束保护复核PASS：基线29资产、26 installed来源、23生产来源、21旧证据/账本均哈希不变；额外20拓扑来源、14接口来源及最终CPU6直接输入也逐项相符（清单有交集，不相加为独立数量）。真实user.config hash/size/mtime不变，HEAD/index不变且index仍空，旧三份预算/attempt列表不变；本轮日志根下只有repro，无attempt/App预算或启动许可，无可加载USD/URDF。5份新分析Python通过定向`py_compile`，输出只放R/syntax；主报告新本地链接、两导航入口及局部diff检查通过。保护检查是定向清单核对，不是整个工作区的备份声明。

以下均在`E:\\Project\\IsaacLab_HARL`执行。解释器为`C:\\isaacenvs\\isaac45_harl\\python.exe`。baseline命令已完成一次，使用独占创建保护记录，不能在同目录直接再跑；CPU01–03保留各轮结果，最终有效源码对应03。没有需要用户执行的App命令。

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -c "import sys; print(sys.executable)"
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/protect_inputs.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/run_cpu_checks.py cpu_contract_01
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/run_cpu_checks.py cpu_contract_02
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/run_cpu_checks.py cpu_contract_03
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/closeout_checks.py
```

唯一建议是审阅第5–9节的新profile拓扑、采样合同及短段计划后，再决定是否授权实施与新App。**本轮已停止于设计/CPU交付；未宣称GPT REVIEW PASS，不自动接入、prepare、跑carrier或使用历史余额。** 原业务完整路线、停车与Scanner接续未被本轮代验。

## 辅助证据对应表

| 文件 | 证明/用途 | 边界 |
|---|---|---|
| [本轮baseline](../../../../../../../../logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/baseline.json)、[保护脚本](../../../../../../../../logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/protect_inputs.py) | 实际版本、HEAD/index、定向哈希、旧预算与请求hash | 不是全仓库备份 |
| [接口来源与证据分层](../../../../../../../../logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/source_api_evidence.json) | 精确path/line/hash、test-source覆盖、C++边界与官方版本背景 | 未运行installed测试 |
| [候选拓扑JSON](../../../../../../../../logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/candidate_topology.json) | 具体prim/mount/API/参数/计数/mapping、停车与准入 | 纯数据，非可加载资产 |
| [独立CPU原型](../../../../../../../../logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/contract_prototype.py)、[针对性检查](../../../../../../../../logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/test_contract_prototype.py)、[runner](../../../../../../../../logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/run_cpu_checks.py) | 数学、调用合同、原控制数学复用、映射与反例 | 没有真实后端 |
| [最终CPU03 summary](../../../../../../../../logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/cpu_contract_03/summary.json)、[tests.log](../../../../../../../../logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/cpu_contract_03/tests.log) | 8/13、细分数值、源码hash、禁止导入为空 | 01/02保留，不累加覆盖数 |
| [收尾脚本](../../../../../../../../logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/closeout_checks.py)、[收尾结果](../../../../../../../../logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/closeout_result.json) | 拓扑/原URDF关系、保护/语法/导航及最终交付hash | 不证明parser/GPU行为 |
| [导航前TASK_PROGRESS](../../../../../../../../logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/nav_before/TASK_PROGRESS.md)、[导航前REPORT_INDEX](../../../../../../../../logs/scan_assignment/20261012_cr12_continuous_base_motion_plan/repro/nav_before/REPORT_INDEX.md) | 局部变更前的字节原文 | 仅导航副本，历史原始证据仍原位 |
| [前轮原生移动首错](CR12_TRANSPORT_ENVELOPE_NATIVE_MOTION_AND_PARK_REPORT.md)、[静止前置](CR12_TRANSPORT_ENVELOPE_RUNTIME_HOLD_IMPLEMENTATION_REPORT.md) | 已限定接受事实与原FAIL/exit1 | 不回写旧报告 |
| [主题导航](../../REPORT_INDEX.md)、[当前交接](../../TASK_PROGRESS.md) | 当前状态与本报告入口 | 不授予下一轮权限 |
