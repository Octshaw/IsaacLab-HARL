# CR12 Carrier Mechanism Transfer — Minimal Rigid Carrier and Conditional Mounted Motion

日期：2026-10-16。当前 HEAD：`b8c04d87db4eb720e845b4ebe794761f44d59ea5`。本轮结果待 GPT／用户审阅；本文不自行授予 GPT REVIEW PASS。

本轮完成 A 的真实正例和 B 的有界初始化判别，使用 **2/4 Apps，累计 69.797/3600 秒**；有效阻断出现后停止，没有使用剩余两槽挑选通过。

1. **脱离 Poisson 后，独立 rigid carrier 的原生目标响应仍成立。** 三目标在下一合法 callback 精确匹配实际 float32 输入，两次新停发 hold 通过。
2. **GPU dynamics＋CPU NumPy＋Fabric-off 在新场景实际建立。** A 和 B 均分别读回 GPU／GPU／TGS、m／120 Hz、Fabric-off、NumPy ordinal=-1；CPU frontend 没有把 dynamics 切到 CPU。
3. **softbody／attachments 已从 A 移除且仍成功。** shape、质量作者方式、单位、频率、gravity、external forces 和初始化路径也不同；不能据此认定某个单一差异是 C0 失败原因。
4. **B 的单 NumPy view、floating articulation 和 native 读侧已实际建立；完整执行准入未成立。** 原参数、root/link/FK/J、瞬时 twist 和接触读回有效，但 c1 在目标前被包络门拒绝。
5. **未证明 carrier 与 agv 的目标驱动耦合运动。** B target=0，不能将此次结果称为目标 API 拒绝、目标无响应或 mount 不能传播。
6. **初态 FK/J/瞬时 twist、关节参数和接触检查通过；动态 FD／加速度、目标跟踪及停发保持未运行。** 包络首错来自新代码混用 root 与 agv 原生坐标，已离线定位；同一封存样本的 link 线速度 0.00010742184 m/s、角速度 0.00017242487 rad/s 又均超过本轮冻结的初态 0.0001 门。后者是离线补充判读，不回写为运行时首错。
7. **目前阻断是挂载初态准入，不是已证明的 NumPy API 缺口或物理模型失败。** 坐标接线作局部修复；本样本仍无法合法提交。下一项应明确最多四初始化完成区间内的 readiness／q_ref／输入可行性合同，保持原控制、守卫和实际 native 来源；本轮不增加等待、不放宽门限、不修改 mount/drive，也没有依据改后端或动力学模型。

| 结果项 | 本轮分类 |
|---|---|
| A 当前配置 | `MINIMAL_RIGID_CARRIER_CONFIGURATION_PASS` |
| A 三目标／两 hold | `MINIMAL_RIGID_CARRIER_TARGET_POSE_PROTOCOL_PASS` |
| B 完整执行后端准入 | `MOUNTED_CR12_BACKEND_ADMISSION_NOT_ESTABLISHED`；读侧兼容性已实测，动作准入未成立 |
| B 短目标位姿 | `MOUNTED_CR12_SHORT_TARGET_POSE_NOT_RUN`；B App 已运行，目标子协议未进入 |
| B 动态速度一致性 | `MOUNTED_CR12_VELOCITY_CONSISTENCY_UNKNOWN`；没有消费区间或 FD 样本对 |
| 完整运输／扫描／学习 | `CR12_FULL_TRANSPORT_NOT_QUALIFIED`／`SCANNING_AND_LEARNING_NOT_RUN` |

## 1. 范围、直接前置与证据分层

用户本轮授权 A 最小载体实施、定向 CPU、有界真实 App；只有 A 完整通过后才实施和运行 B。新额度最多 4 Apps／所属树累计 3600 秒，历史账本不转用。本轮没有重跑 Poisson 正例。

用户已限定报告级接受[前轮完整 Poisson 串行回调与三目标／两 hold](../20261015/CR12_SEQUENTIAL_LEGACY_CALLBACK_AND_TARGET_PROTOCOL_REPORT.md)。该原报告及其待审标签、原始退出码保持；当前接受状态来自本轮附件。其成功不是旧 bare carrier 应成功的证明。

工作目录 `E:\Project\IsaacLab_HARL`。下文 `E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`L=logs/scan_assignment/20261016_cr12_carrier_transfer/`，`R=L/repro/`。源码／CPU 结论、当前真实 native 记录、历史事实和推断分别标注。CPU 中的解析运动模型不证明 GPU 求解或 fixed mount 传播。

开始时记录了实际 HEAD、空 index 和已有 dirty/untracked 状态；既有变更未清理。修改前冻结 58 份直接源码／导航／前置报告，保护 59 份安装输入、30 份资产和 478 份历史文件。真实 user.config 记录 SHA、大小和 mtime。安装输出日志、缓存不被伪称为只读安装输入。

## 2. P／C0／C1 的十项差异

P 是前轮完整 Poisson；C0 是此前无碰撞形状的 bare carrier 能力探针及相应 CR12 候选，表中分别指出；C1 是本轮独立最小载体。C1 是多条件工程候选，不是单变量因果实验。

| 维度 | P：已审参考 | C0：历史失败路径 | C1：本轮候选及实际建立条件 |
|---|---|---|---|
| 1. collision | 两个 kinematic Cube＋softbody beam | bare carrier 无 CollisionAPI；GC native max_shapes=0 | 一个 20 mm Cube，RigidBody／kinematic／Collision／MassAPI；native max_shapes=1 |
| 2. 质量与注册 | 安装 Poisson authoring；box 默认 density=1、质量／惯量由物理生成 | carrier 显式 1 kg、COM=0、对角惯量 0.01 | 沿用显式工程质量／COM／惯量、独立 scene owner；小 Cube 是碰撞代理，不宣称质量均布于该小立方体 |
| 3. dynamics/frontend | GPU dynamics／GPU broadphase／TGS，CPU NumPy | 原 CUDA Torch target 明确未实现；GC 为 GPU dynamics＋CPU Torch、一步不响应 | GPU／GPU／TGS 与 CPU NumPy 分别读回，不以 `--device cpu` 推断 CPU dynamics |
| 4. Fabric／输出 | Fabric-off；USD pose 输出 on、velocity 输出 off | GC Fabric-on／suppressReadback=false；USD setter 是另一历史路径 | Stage／PLAY 前 Fabric-off，suppressReadback=false，pose 输出 on、velocity 输出 off |
| 5. 单位／时钟 | cm、Z-up、60 Hz async；gravity=0、external forces every iteration=false | m、120 Hz；原 Lab reset/step 生命周期 | m、Z-up、120 Hz async；gravity=9.81、external forces every iteration=true |
| 6. view 生命周期 | 单个独立 NumPy SimulationView，ordinal=-1 | 原共享 Torch GPU；GC 共享 Torch CPU、ordinal=-1 | 单个新独立 NumPy SimulationView，ordinal=-1，无 Lab SimulationContext |
| 7. Stage／PLAY | 原 AsyncDemoBase 首次 legacy tensor_start，一次 PLAY | 原 shared manager warm-start/reset，不同初始化链 | 原安装 AsyncDemoBase dispatch，新 Stage、一次 PLAY、首次 tensor_start；实时代际、相位和所有权 |
| 8. target descriptor | 原 NumPy float32 pose；原例 index 为 np.int32，frontend native descriptor 转 uint32 | CUDA API 拒绝；USD 未消费；GC CPU Torch float32／int32 返回 None 后不动 | contiguous CPU NumPy float32 `[1,7]`、uint32 `[0]`，直接调用同一 raw RigidBodyView setter |
| 9. actual 观察 | 原下一同类 callback，真实 pre/post 与串行 owner | GC 下一显式 physics step 的 native transform，观察框架不同 | 下一同类原 callback，native transform/twist 独立复制；实际 OUTSIDE_STEP，120 Hz 时钟单独冻结 |
| 10. 关联拓扑 | 两个 kinematic anchors、beam／attachments | bare 能力探针无 articulation；旧挂载候选另有 excluded mount | 无 softbody、attachment、joint、articulation 或 CR12；静态 ground 与 carrier 初始间隙 43 mm |

C1 成功证明：在本次 shaped、m／120 Hz、GPU／NumPy／Fabric-off 配置中，Poisson softbody 和 attachment 不是目标响应的必要条件。它没有区分 shape、frontend、Fabric、初始化等各因素的独立因果作用，没有修复或推翻 C0。

## 3. A：最小载体实现与冻结协议

显式 profile `cr12_minimal_rigid_carrier_numpy_v1`。`/World/Carrier` 为 0.02 m Cube，初态 `(0,0,0.053)` m、identity quaternion；质量 1 kg、COM=0、主轴 identity、惯量 `(0.01,0.01,0.01)` kg·m²。ground 是 2×2×0.02 m Cube，中心 z=-0.01、顶面 z=0。carrier 底面 z=0.043；两者 contact offset 各 0.002、rest offset=0，无新碰撞过滤。初始化及 native mass／COM／inertia 必须与该配置一致。

`h=float32(1/120)=0.008333333767950535 s`，位置／旋转容差分别 `1e-6 m`／`1e-6 rad`。c1 原生初态后提交 x=0.0001；c2 检查后提交 0.0003；c3 检查后提交 0.0002；c4 检查且停发；c5／c6 分别一个新 no-submission hold。其余分量保持当前冻结 B0。setter 前保存实际输入，immediate 读取只检查没有立即 relocation，成功必须由下一 callback 的独立 actual 建立。

复用安装 legacy dispatch、串行 owner／entry／exit、真实 pre/post、Stage/view/PLAY 身份、raw-first journal、封存后 STOPPED cleanup 和 role-aware 关闭。跨线程只允许已完整退出后串行接续；真实重入、重复区间、跨代际仍拒绝。初始化≤4、measurement≤5、drain≤4、total≤13，不等待额外消费步、不重发目标。

真实 attempt01：`MINIMAL_RIGID_CARRIER_CONFIGURATION_PASS`／`MINIMAL_RIGID_CARRIER_TARGET_POSE_PROTOCOL_PASS`。11 项 completion checks 及独立 raw review 全部通过。一次 sim／一次 create／一次 tensor_start；3 targets／3 responses／2 holds；6 对完整 owner entry/exit，观察到 **2 次串行线程迁移**，无重入或拒绝。

| 区间 | 下一实际 native x（m） | 相对实际 float32 提交的位置／角度误差 | raw native vx | FD＝参考 vx（m/s） |
|---|---:|---:|---:|---:|
| T1→c2 | 0.00009999999747378752 | 0／0 | 0.011999999172985554 | 0.01199999907100578 |
| T2→c3 | 0.0003000000142492354 | 0／0 | 0.024000000208616257 | 0.024000000761356166 |
| T3→c4 | 0.00019999999494757503 | 0／0 | -0.012000001966953278 | -0.012000001690350384 |
| c5 hold1 | 同 T3 | 0／0 | 0 | 0 |
| c6 hold2 | 同 T3 | 0／0 | 0 | 0 |

三次 setter 均正常返回 None；三次 immediate actual 均等于各自提交前状态。初态 native z=0.05299999937415123，质量=1，COM xyzw=`[0,0,0,0,0,0,1]`，对角惯量=0.009999999776482582。view 为 `FrontendNumpy`／ordinal=-1／count=1／max_shapes=1／valid=true，路径 `/World/Carrier`。

实际 scene 读回 m／Z／120 Hz／Asynchronous／GPU dynamics／GPU broadphase／TGS，Fabric=false、suppressReadback=false；gravity=9.8100004196167、external forces every iteration=true。六 callback 均 OUTSIDE_STEP、pre=post=1…6；最终 **started7／completed7／pending0＝init1＋measurement5＋drain1**。没有 native physics/graphics 错误。

raw 行42／57／72／81／90 为五区间；行33／48／63 为 immediate actual。行93 封存时 owner6 仍有效，因此 seal 快照是6 entry／5 exit；行94 保存最后 exit，行95 owner 释放后 stop callback 返回，行99 原 STOPPED cleanup 完成。这是按时序保留的证据，不将封存中间态改写成最终 guard 状态。

A 的 raw twist、pose FD 和参考区间速度分别保存。raw twist 的单位、COM 参考点和采样 phase 仍为 UNKNOWN；位置协议 PASS 不自动成为速度 PASS。

## 4. B：后端准入与原结构保护

A 实际完整通过并完成所属进程收口后，才新增 B profile `cr12_mounted_carrier_numpy_short_observation_v1`。没有将它写入生产默认。

当前 Lab `SimulationContext`／共享 tensor manager 构造 Torch 路径；直接换 `device=cpu` 会混淆 tensor 与 dynamics，不能作为本轮方案。安装 public NumPy SimulationView 同时暴露 rigid、articulation 和 contact 子 view。本轮显式薄适配层在调用者拥有的**同一个 NumPy SimulationView**中创建 carrier、floating CR12 articulation 和 contact views，ordinal=-1；无第二世界、第二 SimulationView、Lab reset、Torch CUDA 混用或 native 库补丁。源码能力是准入依据，真实组合仍需 B 当前 App 读回。

适配层把原 native provider 所需的 root/link poses、root/link COM velocities、q/dq、Jacobian、mass／COM／inertia 和关节参数接到原接口。浮动 Jacobian 合同为 `(1,7,6,12)`，关节列是 `6+实际关节索引`；通过实际名称／路径映射，不假设排序。每次 public getter 前后保存实际完成计数／时间对，实际相位必须 OUTSIDE_STEP、pre==post；不伪造 Lab ContactSensor 时间戳。

复用现有派生 CR12：外部 kinematic carrier → 普通 `FixedJoint`（`excludeFromArticulation=true`）→ floating agv → 原六轴及 Scanner。唯一 articulation root 在 agv；移除派生 overlay 的旧 world anchor，保留原 7 刚体、6 轴、10 collider、质量／COM／惯量、joint frame／limit 和 Scanner。没有重导 URDF 或改原 USD／mesh。

drive 使用原 baseline 和旧 carrier 实际已选值：stiffness `[200,4000,2000,200,1000,150]`，damping `[20,550,166,12,37,7]`；不是把裸资产旧 drive 默认冒充当前 baseline。`selected_configuration()` 同时核对原配置源码、旧 preflight 哈希和旧实际 pd_selection。effort／velocity／friction／armature 等原参数独立读回。

原 `CommandIntegrator.propose/commit` 保留。q_ref 仅冻结当前通过 native 准入的 q 一次，不回零、不写 joint state；只通过同 view 的 public joint position/velocity **targets** 保持原控制。carrier target 由原 `CarrierMotionWriter.prepare/submit` 到新 raw setter；不存在 root pose／root velocity 写入。

### 4.1 新 shape 的几何准入

B 没有把 A 原点处 Cube 直接叠到 agv。保留 20 mm 有效 shape，作为 carrier 子 prim，局部中心 `(-0.35,0.30,2.00)` m。质量／COM／惯量仍为显式工程属性，不由该偏置小 shape 推导。ground 使用原 Z Plane `/World/Ground/CollisionPlane`，顶面 z=0。

core USD CPU 实际引用原资产并检查：8 bodies／7 joints／12 colliders，唯一 agv root、无 world anchor、新 mount 排除 articulation、原六轴与十 collider 参数保持。原十 collider 与新 shape 的保守 AABB 最小净分离（扣除两个 contact offset）为 **0.3483972625 m**；新 shape 对地几何间隙 **2.043 m**，原固定包络最小余量约 **0.12000006104 m**。未新增 filtered pairs；mount 自身两端碰撞设置沿原合同。

这些是静态资产几何检查。B 每次 native sample 重新用当前 body poses 检查原 collision／固定包络及新 shape；contact 使用同 view 的直接 native force matrix，覆盖原非邻接／arm-ground 禁止接触和 carrier 对原七体／ground，保持 0.1 N 门限。CPU 的零 force fake 不代替真实接触读数。

### 4.2 为什么 B 冻结为 5 微米

建议的 100 微米在一个 h 内对应 0.012 m/s、近静止原生速度的离散加速度约 **1.44 m/s²**，超过原 **0.1012 m/s²** 门限。单步 exact-endpoint 速度对应位移上界约 **7.0278 微米**；加入原 FD 误差的必要上界约 21.194 微米也不能准入 100 微米。

本轮在真实运行前冻结：相对**当前 native carrier B0**沿世界 X `+5e-6 m`，float32 实际可表示增量必须在 4–6 微米内；初始 root linear/angular speed≤`1e-4`。名义 FD=0.0006 m/s、离散加速度=0.072 m/s²；目标加 1 微米误差及初始速度上界的保守量约 0.0984 m/s²，仍低于原门。它只是条件性输入可行性检查，真实 native／FD／加速度守卫仍必须通过。

原 `native_pose_resolution=5 微米`、两端保守位置 allowance=10 微米不变。因此即使 native carrier 和 agv 都显示大于 1 微米的正向 raw 变化，5 微米测试也不能建立超过该保守分辨限的强约束传播证明。预声明最高结果为 `MOUNTED_CR12_SHORT_TARGET_POSE_OBSERVED`，`strong_propagation=NOT_ESTABLISHED`，mechanism／parking／full transport 均不授予。

四 callback：c1 当前初始化与唯一 target；c2 一个新消费区间；c3／c4 两个新停发区间。hold 除原守卫外，还要求相对 c2 agv raw pose 漂移≤1微米／1微弧度、native root linear/angular speed≤`1e-4`。原 numeric guards 不放宽，不以 FD 回填 native。

原 writer 的 warm2 clock 合同属于旧 SimulationContext；新显式 `FreshMountedClock` 绑定实际首个 legacy 完成计数／时间（初始化上界 4），只接受后面三个精确 h 区间。没有虚构两个 warm-up、增加空步或重新拟合 h。原 native／空间／FD／跟踪／加速度数值守卫继续由原 writer 执行。

## 5. B：真实结果、首错与离线补充判读

attempt02 当前 scene 的 GPU／GPU／TGS／120 Hz／m／Z／Fabric-off 与 A 一致，由 B 重新读回。Stage readiness 11 outer updates／12.578 秒；PLAY 2 outer updates／0.375 秒。单个 NumPy SimulationView ordinal=-1 同时拥有 carrier（1 body／1 shape）与 floating CR12（1 articulation／7 links／6 DOFs／10 shapes），frontend 对象身份一致。原六轴参数和总质量 **82.8603663444519 kg** 完成 native readback；未写任何质量或关节参数。

首个 callback 的 22 种 getter 数据可以独立重建 sample，实际计数／时间均为 `[1,0.008333333767950535]`、OUTSIDE_STEP；一对 entry/exit 合法完成。原 writer 初始空间检查实际通过：

| 初态检查 | 最大实际值 | 原判据／范围 |
|---|---:|---|
| root 与 agv link 位置差 | 9.331397911231848e-10 m | 1e-5 m |
| root 与 agv 旋转差 | 0 rad | 1e-5 rad |
| FK 位置／旋转误差 | 4.33800731336679e-7 m／3.4793291448170817e-7 rad | 各 1e-4 |
| Jacobian 最大绝对误差 | 2.1398348235696085e-7 | 1e-4 |
| 瞬时 twist 最大绝对误差 | 1.0730674725810516e-8 | 1e-4 |
| carrier↔agv 初始 mount 位置／旋转误差 | 3.2987755856988077e-7 m／0 rad | 原总跟踪预算保持 |
| 八组禁止接触 native force matrix | 各 0 N | 0.1 N |

实际 q_ref 冻结一次，来源为当前 native q（约 `[-3.45225e-5,-1.44974e-5,3.06146e-5,-5.36036e-5,2.00325e-4,1.64314e-4]` rad）；freeze 中原 `check_actual` 和 preview `propose` 返回。**没有 joint hold 提交／commit，没有 carrier target，没有 root 或 joint state 写入。** 后续 `_mounted_checks` 中第二次 controller check、初态速度 if、target prepare/submit 均未到达。

### 5.1 保留的实际首错

raw 行98保存 `mounted_geometry`：新 shape 与原十 collider 最小净分离约 0.3483886052 m、新 shape 对地间隙 2.0429999994 m；原 collision conservative check PASS。只有 `original_envelope_not_contained`，agv X 下界为 `-0.5270000009313226 m`，合同下界 `-0.527 m`，余量 **-9.313225746154785e-10 m**，超过原 numerical tolerance `1e-10 m`。行99保存详细守卫上下文，行100锁存 `MOUNTED_GEOMETRY_FAILURE`。

这是初始化前的停止，**target_attempts=0**。最终 physics **started2／completed2／pending0＝init1＋measurement0＋drain1**；没有目标消费、FD、hold、导航或扫描。没有 native physics／graphics 错误、secondary error 或监督异常。

原 supervisor 保留 `classification=MILESTONE_STOP`、`entry_classification=MOUNTED_GEOMETRY_FAILURE`、`valid_failure_prefix=true`、exit1。其通用字段 `physical_target_failure=true` 不能解释为目标响应失败：本次未发目标，该字段仅表示当时已封存的 mounted guard failure prefix。完整协议的 `bounded_physics=false` 要求 measurement 恰为3，因此这里表示协议未完成；实际2步没有超出11步预算。`independent_actual_scene=false` 来自完整检查缺少 initialization endpoint，不能否定已保存的 pre-PLAY scene readback。

### 5.2 根因定位与保持的初态阻断

合同 frame B=agv。旧 envelope 用同一 root 生成 FK 的 agv 并取其逆，固定 agv 自身边界不受独立 getter 差值影响。新直接 native 版本却使用 `inverse(root_pose) @ body_poses['agv']`：两份都合法的原生位置有 `(+9.313225746154785e-10,-5.820766091346741e-11,0)` m 差值，恰好进入 agv 自身下界。该首错是新坐标接线引入的假外扩，**不是碰撞、真实包络越界或 mount 失效的证明**。

已将**新 B helper**改为 `inverse(body_poses['agv'])` 定义 B，继续独立核对 root/agv 的原 1e-5 门；原包络边界、1e-10 容差、原 q/FK 路径和移动部件检查均未改变。封存样本的 CPU 重放得到固定边界最小余量0、移动部件最小余量0.06018418463875232 m，geometry PASS。新增检查证明移动 link 的真实越界、root/agv 误差超限、包络容差外仍拒绝。

这是 App02 之后的 repo-local 工程修复，**仅 CPU／封存数据重放通过，未 fresh runtime 重验**。App02 使用的 scene SHA=`16a8c26e43e56f3e8276157eec79bcd5f1d3ac049ee884295c88df5acc444a70`；当前修复版为 `57ce2e7ea731e05e99ca306076bf1523eebfdf239e9c05ef3640ff93f92c64d1`。旧原始失败及当时源码快照不改。

对同一已封存 sample 离线计算，root **link-origin** 线速度模为 **0.00010742183874819751 m/s**，角速度模为 **0.00017242486826686204 rad/s**，均超过预声明 `1e-4` 初态门。COM 线速度模约 0.00008127473 m/s，不能换用 COM 数值规避 link-origin 合同。此门在原运行位于 geometry 之后，**当时未实际执行**；报告不将它改写为原首错，也不宣称动态 FD 守卫失败。

因此，仅修正 frame 也不能使此样本成为合法目标前缀；没有启动第3个 App、再等一个消费步或改初态门。真正需要下一步审阅的是如何在明确有界初始化合同内取得可用状态，而不是重复 target API 猜测。

## 6. 文件变化与定向验证

| 范围 | 关键文件／接口 | 作用 |
|---|---|---|
| A | `E/_cr12_carrier_transfer_{contract,scene,runtime,supervision}.py` | 新 profile、实际几何／设置读回、120 Hz 三目标协议、独立 raw 复算 |
| A 入口 | `E/run_cr12_carrier_transfer.py`、`E/supervise_cr12_carrier_transfer.py` | 新入口；B 实施后窄参数化启动循环，A 默认回归保持 |
| B 后端／场景 | `E/_cr12_mounted_numpy_adapter.py`、`E/_cr12_mounted_transfer_scene.py` | 单 NumPy view 的原 provider／controller 适配、原派生拓扑及安全 shape overlay |
| B 协议／监督 | `E/_cr12_mounted_transfer_{contract,runtime,supervision}.py`、`E/run_cr12_mounted_transfer.py`、`E/supervise_cr12_mounted_transfer.py` | 四 callback、原 numeric guards、限定资格、条件 A 引用和同任务预算 |
| 共用监督 | `E/supervise_cr12_carrier_poisson_reference.py` | 仅显式 A/B 分支、逐 attempt candidate 选择、参数化 interval；旧 Poisson 默认 60 Hz／6 callback 保持 |
| 测试 | `Q/test_cr12_carrier_transfer_*.py`、`Q/test_cr12_mounted_*.py` | 新增直接受影响定向检查；未重跑全部历史 Phase B/L1–L3/NAV/PARK |
| 本轮复现材料 | `R/freeze_baseline.py`、两个 freeze reason、两个 prepare、CPU runners、`reconcile_task.py` | 固定来源、一次性冻结与最终只读核验；不修改旧 attempts |

| 绑定于真实 App 的定向 CPU | 版本 | 方法／子例 | 结果 |
|---|---|---:|---|
| A runtime | `cpu_carrier_transfer_runtime_02` | 13／51 | PASS |
| A entry | `cpu_carrier_transfer_entry_03` | 9／40 | PASS |
| A core USD scene | `cpu_carrier_transfer_scene_03` | 9／45 | PASS |
| A supervisor | `cpu_carrier_transfer_supervisor_01` | 8／38 | PASS |
| **A 合计** | attempt01 绑定 | **39／174** | PASS |
| B NumPy adapter | `cpu_mounted_numpy_01` | 11／39 | PASS |
| B runtime | `cpu_mounted_runtime_03` | 9／17 | PASS |
| B core USD scene | `cpu_mounted_transfer_scene_02` | 7／41 | PASS |
| B entry＋A默认回归 | `cpu_mounted_entry_01` | 15／60 | PASS；其中 A 9／40 |
| B supervisor | `cpu_mounted_supervisor_01` | 6／28 | PASS |
| **B 启动前合计** | attempt02 绑定 | **48／185** | PASS |

以上是分阶段执行数，B entry 包含 A 回归，不宣称 87 方法全部互不重复。每次 raw／preflight 绑定当时源码快照；A 后为 B 参数化入口不会将旧 A 的实际版本冒充当前版本。

App02 后仅追加直接受影响的 scene CPU03：**9方法／50子例 PASS**，包含原已封存样本、正确 B frame、移动体越界和原阈值边界。独立只读 `review_attempt_02_admission.py` 从 attempt02 冻结源加载原 controller，check_actual／preview propose 复算通过且与 raw72相同；40条 getter 均有相同物理 clock/owner、CPU float32 连续数组，结果是 `OFFLINE_INITIAL_SPEED_NOT_ADMITTED`。这不是第三次 App，也不授予 B 运动资格。两项均无 App／CUDA／physics。

CPU 场景检查加载真实 core USD C++ schemas；没有 Kit、PhysX runtime、App、CUDA 或 physics。其他适配／协议 fake 检查阻止显式 native DLL 加载并核对 forbidden imports。不是所有 CPU 检查都“没有 native DLL”；core USD 的 16 项加载单独记录。

工程修复全部保留历史 CPU 产物：A 修复缺失／NaN／形状数组准入、USD timeCodes float canonical 比较，以及 observer snapshot 返回副本后实际 endpoint 属性未持久化。B 衔接实际 NumPy 列表／矩阵 JSON、真实 fresh clock 摘要及首错辅助记录的 try/finally；诊断日志或 summary 异常不再跳过原 fail 的 latch／seal／stop。runtime CPU02 的两项失败是新测试错误地期待 message 内含 metric，原异常实际只写 `Native mobile consistency failed`；修正断言后 CPU03 通过，CPU02 原 FAIL 保留。B scene01 后补拒缺 MassAPI、ground 关闭、shape scale 偏差，scene02 为最终绑定版本。

## 7. 实际命令、预算与关闭

所有命令工作目录为 `E:\Project\IsaacLab_HARL`，使用已核对的 `C:\isaacenvs\isaac45_harl\python.exe`。没有额外 Kit 健康探针或未计费 CUDA 预热；prepare／CPU 不创建 App。

真实启动命令（原样在仓库根执行；共两次）：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/supervise_cr12_carrier_transfer.py --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/supervise_cr12_mounted_transfer.py --attempt 2
```

两次启动前分别执行同一前缀 `& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B`，后接以下实际完整参数（`R` 在此已展开，不依赖环境变量）：

```text
logs/scan_assignment/20261016_cr12_carrier_transfer/repro/prepare_carrier_transfer.py --attempt 1 --reason logs/scan_assignment/20261016_cr12_carrier_transfer/repro/attempt_01_reason.json --cpu logs/scan_assignment/20261016_cr12_carrier_transfer/repro/cpu_carrier_transfer_runtime_02.json --cpu logs/scan_assignment/20261016_cr12_carrier_transfer/repro/cpu_carrier_transfer_entry_03.json --cpu logs/scan_assignment/20261016_cr12_carrier_transfer/repro/cpu_carrier_transfer_scene_03.json --cpu logs/scan_assignment/20261016_cr12_carrier_transfer/repro/cpu_carrier_transfer_supervisor_01.json

logs/scan_assignment/20261016_cr12_carrier_transfer/repro/prepare_mounted_transfer.py --attempt 2 --minimal-attempt 1 --reason logs/scan_assignment/20261016_cr12_carrier_transfer/repro/attempt_02_reason.json --cpu logs/scan_assignment/20261016_cr12_carrier_transfer/repro/cpu_mounted_numpy_01.json --cpu logs/scan_assignment/20261016_cr12_carrier_transfer/repro/cpu_mounted_runtime_03.json --cpu logs/scan_assignment/20261016_cr12_carrier_transfer/repro/cpu_mounted_transfer_scene_02.json --cpu logs/scan_assignment/20261016_cr12_carrier_transfer/repro/cpu_mounted_entry_01.json --cpu logs/scan_assignment/20261016_cr12_carrier_transfer/repro/cpu_mounted_supervisor_01.json
```

CPU 同样使用上述固定前缀，实际脚本／最终绑定版本如下。每条路径前加 `logs/scan_assignment/20261016_cr12_carrier_transfer/repro/`：

```text
run_carrier_transfer_runtime_cpu.py 02
run_carrier_transfer_entry_cpu.py 03
run_carrier_transfer_scene_cpu.py 03
run_carrier_transfer_supervisor_cpu.py 01
run_mounted_numpy_cpu.py 01
run_mounted_runtime_cpu.py 03
run_mounted_transfer_scene_cpu.py 02
run_mounted_entry_cpu.py 01
run_mounted_supervisor_cpu.py 01
run_mounted_transfer_scene_cpu.py 03
review_attempt_02_admission.py
finish_navigation_and_journal.py
reconcile_task.py
audit_final_delivery.py
```

具体 child argv、私有 user.config 路径、Kit log 与实际 D3D12 读回分别保存在对应 attempt 的 command/preflight/result/supervisor 文件；共用日志前缀仍显示 `POISSON_REFERENCE_SUPERVISOR`，实际 candidate／case 是新 A/B，不是再次运行 Poisson。

| App | 构造／全树／closing（秒） | target／physics | 目标／Conda／监督退出码 | 关闭 |
|---|---|---|---|---|
| 01 A | 13.609／36.969／12.453 | 3／7 | 0／0／0 | CORE自然、辅助受控回收、owned零残留 |
| 02 B | 12.391／32.828／4.922 | 0／2 | 0／0／1 | 40身份全部自然0、无强杀、owned零残留 |

A 共40身份：CORE8和UNKNOWN2全自然0；AUXILIARY30中22 exit0、8 exit124。10组 TerminateProcess request/return：8成功→124；另2返回false／WinError5但实际已exit0（PID2448／9508），退出竞态保持。CORE自然退出26.766s，10秒 grace 后首次辅助回收36.844s。`resource_closeout_pass=true`、`all_processes_natural_exit=false`，不能写成全自然退出。

B 共40身份：CORE8、UNKNOWN2、AUXILIARY30均实际exit0；force events为空。两次 simulation STOP／STOPPED cleanup 均成立，`app.close()` 尾部返回仍为 `NOT_OBSERVED`、post-close clock为UNKNOWN。角色关闭合同通过不填补这些缺失。

累计 **69.797秒、2 Apps**；每App constructor≤180s、tree≤900s、closing≤60s，统一≤3600s。仅实际 `attempt_01`、`attempt_02` 存在，剩2槽未用；本轮没有可选 A 窄对照。

启动采用 GUI／D3D12、私有 user.config、原窗口恢复和 fastShutdown=true。命令保留 `--enable_cameras` 是既有 rendering experience 启动条件；本轮没有创建 Scanner Camera／render product、采集或保存扫描帧。命令中的 `--device cpu` 只服务本 profile frontend 准入；实际 physics GPU 设置必须由当前 scene readback 证明。

## 8. 适用结论、停止边界与下一步

已得到可复用的 A 正例：独立 shaped rigid carrier 在 GPU dynamics＋单 CPU NumPy view＋Fabric-off＋原串行 legacy 观察合同下，能够消费小幅 target 并停发保持。该机制不依赖 Poisson softbody／attachment。它支持继续评估显式 NumPy 执行后端，不能证明旧 CUDA Torch setter 被修复。

B 把同 view 的真实浮动 CR12 native 状态、参数、Jacobian 和接触读侧接通了；本轮没有取得 mounted target 消费或 fixed mount 传播的实测。当前数据没有依据要求换物理模型、加驱动器或重建资产，也没有依据宣布现有 mount 已合格。

最小后续取舍明确为：先审阅**初始化 readiness 与离散输入可行性**，包含最多四个初始化完成区间内何时冻结合法 q_ref、如何逐样本保留原生速度与原守卫、无法准入时何时停止。仅在该合同和新预算获授权后，才能再测单 target／两新 hold；不得从本轮 A PASS 自动进入 NAV/PARK／扫描。若继续使用5微米，还必须保留10微米两端 allowance 下强传播未建立的限制；更大的可辨识运动需要独立的多区间控制／证据设计，不能直接增加当前一步幅度或放宽保护。

旧 Poisson 已审完整正例保持；旧 GPU Torch target 未实现、GC CPU Torch／USD 一步无响应仍为历史事实。新 NumPy 路径不追溯修改这些结论。Phase B CLOSED、MRTA task ID／resolver／authority／lifecycle、reward／schema／学习链未改。

本轮未运行完整 120 tick NAV、121 sample PARK、720 路线、Camera、HAPPO、checkpoint 或 evaluation。未安装／升级依赖、修改 native DLL、registry／TDR／驱动或真实 user.config；未执行 Git add／commit／tag／push／reset／restore／clean。

最终执行 `R/reconcile_task.py`，**17项完整性／预算／身份检查全部 PASS**：59安装输入、30资产、478历史文件与真实 user.config 的 SHA／大小／mtime保持；HEAD和空index保持；两次 preflight／原源码快照／当时CPU绑定／账本完整；80条所属身份按 PID＋creation FILETIME 复核均已退出，无不可确认残留。该检查只证明保护和资源事实，不提升 B 科学资格。

`TASK_PROGRESS.md` 仅新增本轮状态和当前报告导航；`REPORT_INDEX.md` 仅更新日期及移动底盘主题当前条目，将旧 Poisson列为已限定接受前置。原历史报告和失败记录未改。当前 scene 与 App02 snapshot 的已说明差异是离线工程修复，不用当前字节冒充当时执行版本。

最终定向交付检查通过：当前18份直接源码／收口脚本 AST与独立输出目录 py_compile通过，本文20个相对链接有效；相对本轮开始快照，TASK_PROGRESS仅新增6行／替换删除1行，REPORT_INDEX新增4行／替换删除3行。Git相对HEAD的更大导航差异含用户既有未提交历史，不归为本轮修改。未因此重跑任何真实物理或旧完整套件。

## 9. 辅助证据对应表

以下 `logs/` 受现有忽略规则影响，是本机保留证据；未提交，不能声称新 checkout 自动包含。本文与源码均保持工作区交付状态。

| 结论／检查项 | 文件 | 关键定位与限制 |
|---|---|---|
| 授权、保护和修改前状态 | [baseline](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/repro/baseline.json) | HEAD/index、source_before、59 installed／30 assets／478 historical、user.config |
| P/C0/C1 与 A 预声明 | [A reason](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/repro/attempt_01_reason.json) | comparison 十项；多条件工程候选，非单变量 |
| A 真实协议 | [A result](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/attempt_01/result.json)、[A raw](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/attempt_01/probe_trace.jsonl) | 独立 native actual／target／clock／owner；不是 USD 回显 |
| A 关闭和资格 | [A supervisor](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/attempt_01/supervisor_result.json) | 11 completion checks、raw复算、core自然／aux受控回收，不是 all-natural |
| B 源码准入 | [原源码审计](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/repro/mounted_backend_source_audit.json)、[适配准入](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/repro/mounted_numpy_adapter_source_admission.json) | 前者保留 A 前 NOT_ADMITTED 状态；后者绑定 public API 和 CPU，不代验真实 B |
| B 当前目标和资格上限 | [B reason](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/repro/attempt_02_reason.json) | 当前 A 引用、5微米、初速门、原 numeric guard、强传播 NOT_ESTABLISHED |
| B 实际首错与读侧证据 | [B result](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/attempt_02/result.json)、[B raw](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/attempt_02/probe_trace.jsonl)、[B supervisor](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/attempt_02/supervisor_result.json) | c1几何首错、target0、native参数／FK/J／contact；通用physical_target_failure字段不等于目标响应失败 |
| B 首错后的离线准入判读 | [offline review](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/repro/attempt_02_offline_admission_review.json) | 原输入／快照哈希、实际执行范围、link-origin速度超初态门；不回写运行首错 |
| B frame 工程修复 | [scene CPU03](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/repro/cpu_mounted_transfer_scene_03.json)、[fixture03](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/repro/mounted_transfer_scene_fixture_03.json) | 9／50与同raw重放；未fresh runtime重验 |
| 两次实际源码／CPU绑定 | [A preflight](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/attempt_01/preflight.json)、[B preflight](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/attempt_02/preflight.json) | A46／B78直接输入快照；A22／B23安装输入，B30资产；CPU路径／SHA和原版本不可与后续修复混淆 |
| 最终保护／预算／活身份 | [final reconciliation](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/repro/final_reconciliation.json) | 保护、ledger、PID＋creation identity；只核完整性，不提升B资格 |
| 修复与统一预算 | [repair journal](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/repro/repair_journal.jsonl)、[App ledger](../../../../../../../../logs/scan_assignment/20261016_cr12_carrier_transfer/repro/app_ledger.jsonl) | 只计本轮实际 Apps；不覆盖旧 raw、FAIL 或原退出码 |
