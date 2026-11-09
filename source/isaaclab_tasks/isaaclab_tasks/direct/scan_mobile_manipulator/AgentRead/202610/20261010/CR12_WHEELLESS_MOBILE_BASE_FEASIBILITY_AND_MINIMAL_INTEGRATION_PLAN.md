# CR12 无轮式移动底盘：约束审计与最小接入方案

日期：2026-10-10。分类：**CONDITIONAL GO — 资产/源码审计与 CPU 设计预检完成；移动后端未实施、真实移动未验证，待审阅。**

## 1. 结论与本轮边界

建议下一阶段首先资格化**方案 A：保留现有 fixed_lift0_v1 资产，以原生 articulation root 状态接口执行每物理步受限的平面轨迹**。这是优先判别的候选，不是已经确认可运行的后端。当前安装源码提供原生 root setter；安装测试另有 fixed articulation 重定位案例，因此不能仅凭“world-fixed”就断言必须重建 USD。但 setter 的存在和一次重定位都不证明连续运输、速度、接触、关节与 Camera 同步正确。

A 的核心物理判别失败时停止，转而讨论**方案 B：独立、最小的可移动派生配置/外部 carrier**。本轮没有充分证据宣称 B 的完整拓扑已获支持；不能把 agv 简单设为 kinematic，也不能只移除世界固定关节就宣称得到受控平面底盘。两条路线的判别和停止条件见第 5、14 节。

正式架构冻结为：MRTA 只输出 Robot i → Viewpoint j；执行层接收不可变的 Scanner 6-DoF 世界目标，选择底盘候选、路径、机械臂动作与采集时机。authority 是任务状态唯一真相来源。导航不是新策略动作，底盘到位不等于 C。

本轮实际活动：**App=0、physics=0、Camera 执行=0、CUDA=0、HAPPO update=0、checkpoint=0、Git 写操作=0**。只新增本报告和一个本机 CPU repro，局部维护交接/索引。没有修改正式 USD/URDF、PhysX 配置、生产控制器、authority/resolver、学习 schema/reward/optimizer、installed packages 或旧数据；没有重跑 Phase B、L1/L2/L3。

依据本轮用户明确说明，**L3 核心学习事务已获认可**；历史 K8/32C/T_eff907/一次 reviewed update、原监督 exit1/整体 PARTIAL，以及离线纠正 31/31 均保持原事实。不将历史报告改写为完整 L3_PASS，不恢复未保存模型，不继承剩余 App 额度。

## 2. 工作区、保护边界与证据等级

工作目录 E:/Project/IsaacLab_HARL；分支 main；HEAD b8c04d87db4eb720e845b4ebe794761f44d59ea5。开始时 index 为空、工作树已有 67 条状态记录，含此前执行/学习/文档修改和未跟踪成果。它们不是本轮新增实现。

路径缩写：

- T = source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/
- E = scripts/environments/；Q = source/isaaclab_tasks/test/
- A = T/assets/rokeaCR12/
- R = logs/scan_assignment/20261010_cr12_mobile_base_feasibility/repro/
- I = C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/

开始快照 R/inputs_before.json 固定 231 个相关文件 SHA256，其中 A 下 29 个文件；包括相关 CR12 脚本、任务模块、CPU 测试、交接及旧报告。OBJ/CSV/YAML 另由 data 读回前后核对。结束核对见 R/final_scope_audit.json；只允许两个交接入口在这 231 项中发生变化，新报告单列。该保护集合是定向检查，不冒称整个磁盘都做了哈希快照。

本报告区分：

| 标记 | 能证明的事实 | 不能推出的事实 |
|---|---|---|
| SOURCE | 当前源码、安装 API/测试中存在的逻辑 | 该分支在本轮运行正确 |
| CPU-USD | 当前 USD composition、raw authored 属性/关系 | PhysX 已解析、生效或移动 |
| CPU-MATH / DATA | 参考轨迹、FK、名义几何、旧输入读回 | 原生动力学、接触、Camera fresh |
| HISTORY-RUNTIME | 旧固定底座受限运行的实际读回 | 新移动构型运行通过 |
| PENDING-APP | 下一轮需要直接测量 | 本轮 PASS |

USD 读回使用安装中的 USD core libraries，不启动 Kit，不导入 PhysxSchema/omni/torch。GetAppliedSchemas 缺失未注册的 Physx API 不代表没有 author；本轮同时记录 apiSchemas 原始 list-op 与 raw physx 属性。历史 native 信息仅作当前源资产的既有背景。

## 3. fixed_lift0_v1 的真实结构

### 3.1 两层不同的固定约束

原 A/rokea_cr12_7DOF.urdf:184 起包含 world→agv 固定连接（Z=0.053m）、agv→elevate 升降轴（范围 0–0.5m），再连接 base_link。E/_cr12_asset_math.py:260、357 在 lift=0 时合并 agv/elevate/base_link，并将 scanner 固定组并入 link_6。派生 URDF 本身是 **7 刚体、6 revolute、无升降轴、无 world joint**。

随后 E/prepare_cr12_fixed_asset.py:373 的 importer 使用 fix_base=True、root_link_name=agv、merge_fixed_joints=False，独立产生 USD 的 world-fixed root。**lift0 合并不等于世界固定，解除 world-fixed 也不恢复升降轴。**

本轮 CPU composition：

    /cr12_fixed_lift0_visual_box_v1
      root_joint  [PhysicsFixedJoint; ArticulationRootAPI + authored PhysxArticulationAPI]
        body0 = []  (world)
        body1 = /cr12_fixed_lift0_visual_box_v1/agv
      agv → joint_1 → link_1 → joint_2 → link_2 → joint_3 → link_3
          → joint_4 → link_4 → joint_5 → link_5 → joint_6 → link_6

上图箭头表示关节连接，不表示 USD 嵌套层级：七个刚体实际为根下 siblings，六个 revolute joints 位于 /joints 下。

root_joint 的 jointEnabled=true、excludeFromArticulation=false、collisionEnabled=false；资产 localPos0/1 为零、localRot0/1 为单位四元数。运行预初始化还会按实例 spawn pose 校准 world anchor，见 E/_cr12_runtime_support.py:127–165；这是场景覆盖，不是重新导出原资产。移动候选必须核对它与 native root 写入的实际关系。

7 个 rigid bodies 都是 physics:kinematicEnabled=false。Articulation root 位于 root_joint，而不是仅凭外观最外层 Xform 或名字推断为 agv。USD metersPerUnit=1，upAxis=Z，没有资产内 Camera。

### 3.2 质量、惯量、驱动及碰撞分层

| 项目 | 当前资产/CPU 读回 | 运行配置与已存在证据 |
|---|---|---|
| 质量 | URDF 总计 82.860365324kg；agv 63.44074938kg；USD float32 agv 63.44075012kg | mass_props=None 保留资产；旧 native 总计约 82.86036634kg |
| 惯量 | 原工程 visual 均匀盒估计、固定组合并；不是厂家辨识数据 | 原 native getter 为 COM 处、link 轴表达的完整矩阵；不能再旋转一次 principal axes |
| agv COM/惯量例 | COM≈(0.00984751,0.00060378,0.61006075)m；principal diagonal≈(11.12402916,12.79780865,8.16042328)kg·m² | COM 与 agv link 原点明显不同；principal diagonal 不能直接当 link 轴 Ixx/Iyy/Izz |
| solver | USD authored position/velocity iterations=32/1 | rokea_cr12.py:59–60 场景 cfg 请求 8/2；旧 result 8/2 是写入常量，未找到独立 native solver getter |
| angular drive | USD K/D 是 per-degree，导入检查按 radian 参数×π/180 | cfg/旧 native K=(200,4000,2000,200,1000,150)，D=(20,550,166,12,37,7) |
| effort/速度限制 | USD maxForce 全 300；raw maxJointVelocity 约 (120,120,180,234,240,240)°/s | cfg/旧 native effort=(20,60,30,10,10,5)，joint speed=0.2rad/s；不是硬件额定 |
| collision | 10 个 convex collider：agv 3、link_1…5 各 1、link_6 2；contact offset=0.002m，rest offset=0 | 相邻碰撞按原设置排除；self collision 启用；移动不能删除原过滤/阈值 |
| gravity/root | 7 bodies 非 kinematic；配置 disable_gravity=False | fix_root_link=None 保留既有世界固定，不等于 False |

来源：source/isaaclab_assets/isaaclab_assets/robots/rokea_cr12.py:48–78；E/prepare_cr12_fixed_asset.py:74–103、149–154、247、304；E/_cr12_runtime_support.py:184–235、985–988。USD drive K/D/maxForce 使用保留的历史 USD 读回及导入检查，原 URDF/四层 USD 的本轮 hash 与该历史输入一致；本轮 03 只投影 physics:/physx 属性，没有直接导出 drive:angular:*。USD 与 native 的精度、单位和覆盖层不能混报。

派生 URDF SHA256 为 7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9。四层 USD 的完整哈希见读回 JSON；root USD 为 c4e055af6761c0320fad4d560b35dd3529d620b86fbb508b0fa7ea18054a2d29。原生固定运行历史不证明未来 moving root 下的求解稳定性。

### 3.3 单/双实例与场景根

E/run_cr12_single_view_capture.py:316–346、402–482 在一个 World 中创建独立 CR12 articulation/Camera；普通固定双机名义 root 为 (0,0,0.053) 和 (0,2,0.053)，单位朝向。共享转交 profile 的朝向/布局另有冻结定义，不能推广为任意导航。

实例路径、root_joint、body view、Camera/product 与 robot/domain 身份绑定。不得移动全局 scene root，否则会连目标、工件、其他机器人一起移动；不得重建 articulation 或通过 reset 改写业务连续性。

## 4. 坐标、Controller 与 Camera 的依赖

记 T_AB 为 B frame 在 A frame 中的位姿，列向量左乘，平移单位 m、角度 rad、四元数 WXYZ：

| 坐标系 | 当前实际含义 |
|---|---|
| W | 同一物理世界 |
| B | agv **link frame**，不是合并质量的 COM，也不是原 base_link |
| E | link_6 原点/末端控制 frame |
| S | Scanner frame；相对 E 固定旋转 Rz(135°)、平移为零 |
| C | 当前虚拟 Camera 光学安装约定；通过 T_SC 和 USD camera axes 映射 |
| V | 外部给定目标 Scanner frame |
| O | 蒙皮工件 frame；未来注册 T_WO 必须显式固定 |

原固定链 agv→elevate 为 Z=0.314m，agv→base_link 为 (0.105,0,1.062)m；link_6→tool 为单位变换，tool→scanner 为 Rz(135°)。这些固定偏移已进入派生 FK，不能再加一次。

    T_WS(q_base,q_arm) = T_WB(q_base) · T_BE(q_arm) · T_ES
    T_WC = T_WS · T_SC
    T_WV = T_WO · T_OV          （仅 object-frame 输入）
    T_BV(t) = inverse(T_WB(t)) · T_WV
    T_WE_goal = T_WV · inverse(T_ES)

已有 world CSV 直接提供 T_WV，不再乘 T_WO；底盘移动改变 T_BV，不改变 T_WV。目标的 task/version/hash 从 claim 到 OFF/receipt 均保持。

E/_cr12_pose_control.py:199–214、425–448 的 FK/target conversion 已接收 root pose；E/_cr12_scan_executor.py:624–631 使用当前 native agv pose。它们不是把初始 base 永久写死在 DLS 公式里。原 DLS λ=0.01、Jᵀ(JJᵀ+λ²I)⁻¹、gain=2/s、dt=1/120、float32/trust/joint/speed/step/提交守卫保持。COM→link Jacobian 平移修正及 base 旋转见 pose_control:377–387；本轮没有修改这些数学。

但固定 native 布局断言是 body0=agv、EE 行=body index−1、Jacobian shape=(1,6,6,6)，见 pose_control:342–357。**A 若保留 native fixed 模式，也必须实测动态 base 后该映射与数值正确；B 若变 floating/增加 carrier，必须重新限定行、6 个 floating base 列和六轴列，不能仅删断言。** 本轮解析 Jacobian 协变通过不能代替 native Jacobian 测量。

Camera 的 prim 是 link_6/SingleViewCamera；T_EC=T_ES·T_SC。当前 T_SC 由 scanner OBJ 包围盒推得，mm 只转换一次，属于虚拟安装而非实机标定（E/_cr12_camera_mount.py:42–49、66–107、179–216）。render product 的 camera relationship 指向该 prim；安装没有 resetXformStack 或单独 physics API，也不靠循环 set_world_pose 伪造随动。

camera_mount:269–302 每次用 Camera world pose 对照 native link_6×T_EC，阈值位置/角度各 1e−4，capture runner 每 render 检查。已安装 Camera/get_world_pose 与 core xforms 使用当前 Fabric/world 路径。既有一次 sim.forward 仅证明初始化发布机制；新移动仍需逐步 native→Fabric→Camera 一致性，以及 fresh frame 的 task/capture identity。正确 Camera pose 本身不等于发生新曝光。

因此必须独立检查：**外层 Xform、native rigid/link/collider pose、关节/Jacobian base、Scanner/Camera/数据身份**，四者不互相代证。

## 5. 两条候选及推荐依据

### 5.1 安装版本中确实找到什么

当前本地 I/extsPhysics/omni.physics.tensors/config/extension.toml 与 PhysxSchema 包版本为 **106.5.7**；以下为安装 4.5 环境中的源码读取，没有执行测试：

| 本地接口/测试 | 可确认的源码事实 | 尚未确认 |
|---|---|---|
| I/extsPhysics/omni.physics.tensors/omni/physics/tensors/impl/api.py:1322–1351 | ArticulationView.set_root_transforms 将 float32 contiguous pose 传入 native backend；root velocity 是另一接口 | 连续 fixed-root 运输、碰撞扫掠、速度一致性 |
| source/isaaclab/isaaclab/assets/articulation/articulation.py:317–370 | write_root_pose_to_sim 更新 root buffer、WXYZ→XYZW、失效 body 缓存并调用上述接口 | CR12 native 求解和 Camera 自动一致 |
| 同一 tensors api.py:419、2912–2941 | 有 update_articulations_kinematic；RigidBodyView 有 set_kinematic_targets | 前者不是设 kinematic body；后者不是 articulation root 同名能力 |
| I/extsPhysics/omni.physx.tests/omni/physxtests/tests/PhysicsArticulationRootAPI.py:156–183 | fixed-root teleport 测试改 **USD base-link translation** 后 step，检查两 link 相对位置 | 不是 native setter 测试；不是逐 tick、有速度/接触的 CR12 测试 |
| 同测试:140–154 | 将 kinematic body 纳入 articulation 预期报错，并提示将连接 joint 排除出 articulation | 这个错误提示不证明外部 carrier 完整方案成功 |

另以官方 [PhysX 5.4.1 PxArticulationReducedCoordinate 文档](https://nvidia-omniverse.github.io/PhysX/physx/5.4.1/_api_build/classPxArticulationReducedCoordinate.html)作语义背景：setRootGlobalPose 设置 root world pose，不能在 simulation step 正在执行时调用；状态写入后的 link 更新有 updateKinematic 相关要求。**这是 C++ 文档背景，不把该版本的所有行为直接当成当前 Python/GPU 封装已经验证。** 本地接口、版本和下一轮实测优先。

### 5.2 方案 A：优先资格化的原生 root motion

保留原 root_joint/world-fixed 与六轴资产，先验证固定 articulation 的原生重定位是否能形成一致的每 dt 受限 root 轨迹。不预先解除约束、不改 USD；若 backend 要求或实际表现证明不成立，再进入 B，而不是对同一个失败路径放宽守卫。

每次 Host physics 前读取实际 B，做路径段完整扫掠准入，再在物理步外提交一个受限增量；physics 后重新读 B/全部 link/q/dq/速度/Jacobian/contact。参考增量很小仍然是**状态设定接口**，不能称它已等价于 solver 的 kinematic target、CCD 或物理推动响应。

核心未知：world anchor 是否同步或拉回；q 是否保持连续；native link/COM 速度是否正确（包括 ω×COM 偏移）；显式 root velocity 是否支持、是否改变固定基座语义；碰撞体是否实际跟随；floor/contact 是否稳定；Fabric/Camera 是否晚一拍。不得在没有当前接口单位/frame 证据时填一个 root velocity 让检查“看起来通过”。若只能移动外观，或位姿正确但动力学/速度矛盾，A 判别失败。

A 的抽象是受限、经扫掠准入的平面运输，不模拟轮胎或能耗。不利用状态写入把机器人送过障碍，不靠接触后再恢复姿态掩盖穿透。它可以符合本项目的运动学简化目标，但前提必须由 native 一致性实测支持。

### 5.3 方案 B：最小派生配置，保持六轴本体

若 A 的 native 语义不成立，候选为独立 mobile overlay/profile，引用现有资产，不覆盖 fixed_lift0_v1：

1. 禁用原 /root_joint 的 world joint；必要时将 ArticulationRootAPI/PhysxArticulationAPI 合法移至 agv/floating root。仅 fix_root_link=False 会留下重力下的自由根，**并不提供 Z/roll/pitch 约束或平面控制**。
2. 候选外部 carrier 是独立 kinematic rigid body，位于六轴 articulation 之外；carrier→agv 固定连接 joint 明确 excludeFromArticulation=True。只有完成拓扑验证后，才考虑 carrier 的 set_kinematic_targets。
3. 保留 agv/link_1…6 的质量、COM、惯量、六轴 joint 和 10 个原碰撞形状；不叠加第二份底盘质量/碰撞，不引入未定义的“无质量动态体”。carrier 的质量/形状/过滤及与地面作用必须单独解释，不能借“kinematic”逃避原安全检查。
4. 若此拓扑不被当前 backend 接受，停止 B。三个驱动平面 DOF 的最小关节链可作后续替代，但会增加 bodies/DOFs、惯量和 Jacobian 适配，当前不优先展开。

场景级覆写技术上可以避免重新导出全部网格；为复现可能需要一个独立、版本化 overlay USD 或等价确定性 author 配置。**是否能最终零新 USD 文件目前未知；真正必要的是合法移动物理拓扑，不是文件扩展名。** 本轮没有创建任何这些 Prim/joint/config。

### 5.4 对照与独立判断

| 维度 | A：保留原 fixed 结构 | B：可移动 root/外部 carrier |
|---|---|---|
| USD/资产 | 候选零资产编辑；保持原 hashes | 新 overlay/配置；原资产只读复用 |
| 六轴本体 | 原 7/6 native 布局有机会保留 | 六轴参数可保留，root/DOF 布局需重审 |
| PhysX 一致性 | root setter 存在；连续 fixed motion 未证实 | carrier target 接口存在；连接拓扑/稳定性未证实 |
| contact/collision | 无自动扫掠保证；需移动路径准入和 native 验证 | 新连接/形状过滤和接触响应增加资格成本 |
| Scanner/Camera | 原固定链可复用；逐步同步待验证 | 相对六轴链可复用；新增根链不能重复变换 |
| 控制改动 | 导航运输 q-hold + live base + 移动守卫 | 同左，另需 native Jacobian/body index 适配 |
| 单机难度 | 较低，适合先做最小否证实验 | 较高，需先验证拓扑 |
| 双机扩展 | 同一时钟，各实例路径/扫掠/身份独立 | 另需 carrier 身份、跨机 contact 覆盖 |
| lifecycle/learning | 新执行阶段/事实适配，authority 与 reward 不变 | 相同业务接口，额外物理身份不能漏出为策略动作 |
| OBJ/视点 | 同一输入与障碍接口 | 同左 |
| 计算成本 | 每步 root 写、native 读与路径段检查；未实测 | 增加 bodies/constraints 与资格检查；未实测 |
| 真实系统抽象 | 理想平面执行器，无轮胎/硬件真实性声明 | 理想 carrier，仍不是实体底盘动力学 |

**推荐顺序 A→必要时 B；不宣称 A 或 B 已获移动 PASS。** 选择 A 作为下一轮首个判别点依据是：当前原生 API 确实存在，现六轴/FK/Camera 可较完整复用，物理拓扑改动最少。选择保留 B 的依据是：状态 setter 不承诺运输动力学；若不能通过原生一致性，派生配置应被接受为必要工程修改。

## 6. 导航执行层的最小接口（仅设计）

建议在私有 mobile profile 中增加以下执行对象，不改变 MRTA 动作或 v2 学习 schema：

| 接口 | 输入/输出与责任 |
|---|---|
| MobileExecutionRequest | 原 domain/episode/robot/task/claim/goal/capture 身份、不可变 T_WV、目标版本/hash |
| BasePoseProvider | 同一 physics step 的实测 T_WB、link/COM frame 标识、linear/angular velocity、时间；不能返回上次命令代替测量 |
| BaseGoalSelector | 当前 B、固定 T_WV、六轴限位/工作空间/碰撞、有限候选集合→候选 base goal 或有原因的不可执行 |
| NavigationPlan | plan_id/version、地图/障碍版本、轨迹来源、SE2 段/时间律、transport q、限制、扫掠证据、预计路径长度/时间 |
| NavigationExecutor | 每物理步 plan→限幅 root/carrier 命令；读回进度、停车、故障/取消；不自行调用 physics step |
| NavigationExecutionFeedbackV1 | 下述 typed 事实；由原 adapter 提交已支持的 authority 事实或 fail-closed |

Feedback 至少包含 binding、plan_id/generation、T_WV hash、physics_step/sim_time、measured T_WB/目标 B、实际速度；path source/obstacle version/check scope；预计/已走/剩余路径米数与秒数及 valid/unknown 标志；状态 PLANNING/MOVING/ARRIVED_HOLD/TEMP_BLOCKED/NO_PROGRESS/FAILED/CANCELLING/EXIT_CONFIRMED；path arclength 与 tracking error、局部开始时刻/无进展窗口；OFF、data custody、资源、hold、clear witness。未知成本不能伪装成零。

未来 proposal→合法 claim→创建绑定执行 request→执行的业务顺序不变。执行内部阶段：

    NAVIGATING (同一 claim，arm transport q-hold)
        → BASE_HOLD (实测停车)
        → ARM_POSITIONING (原 Scanner 控制)
        → CAPTURE / OFF
        → 原 owner-qualified C / authority receipt / retirement

有限候选生成可采用预定义 docking poses、有限位置/yaw 网格或已有导航服务；机械臂 IK/限位/全身障碍检查在执行层决定候选是否可用。首版只接受经检查可通行的直线/分段转向路径；本轮合成目标由终点 FK 构造，仅证明坐标组合，不是已实现通用 base selector。没有可行候选必须返回可解释失败，不替换已提交 task、不移动目标。

E/_cr12_lifecycle_host.py:326–357 当前认领后立刻 submit_goal 并创建 capture runner，新阶段需延迟这部分到 BASE_HOLD 后。**原 idle_hold 保持的是世界 Scanner pose**（executor:623–631、716–719），用于运输会让 DLS 抵抗 base 运动；新增 transport 应保持已准入的 arm q，且通过原速度/步长规则进入该姿态，不能 teleport 关节。

原 PoseMonitor 的 8 秒预算、final-reference 阶段每满 1 秒的 no-progress 检查、121 样本 arrival window 只在 ARM_POSITIONING 启动；正式模式 reference 结束于 4 秒，并非仅预算末秒检查。导航用自身实测路径进展和局部时钟。正常绕行不因距 Scanner 目标变远而判卡滞。

## 7. 必须保留并适配的安全检查

| 现检查/隐含条件 | mobile 模式必要变化；原 fixed 默认保持 |
|---|---|
| runtime_support:266–283 fixed root drift >1e−4m/rad 拒绝 | 新模式改成实测 root 对已准入轨迹、Z/roll/pitch、dt 增量、速度/加速度及停车误差守卫；不能全局关闭 drift 检查 |
| pose_control:451–456、Host:719–726 q-mid/end 预测使用同一个 base | 预测输入加入整个 T_WB(t) 区间与 q(t)；仅端点会漏薄障碍 |
| runtime_support:286–315、505–559 actual AABB/cross-robot 使用当前 world pose | 可复用测量路径，但必须确认 root/link 都已刷新；双机要覆盖任意相对进度、同时提交顺序/预约 |
| contact:562–581 当前覆盖 self 非相邻、arm-ground、peer | 增加环境/蒙皮碰撞过滤和读回；保留原地面/相邻排除的明确理由，不将新碰撞藏入 excluded 集合 |
| contact freshness:637–755 与原 0.1N 阈值 | dtype/device/physics clock/freshness/计数不变；不复制旧精度错误，不调低物理证据要求 |
| 7 bodies/10 colliders/固定 Jacobian/100 peer-pair 等身份约束 | A 逐项复核；B 显式扩展身份映射/覆盖，不删断言获得表面通过 |
| Camera/native frame 与 fresh/OFF | 移动期间独立 frame 对照，到位后仍需 fresh 数据、OFF quiet、custody、receipt |
| 单一 Host clock | navigation 不另建 World、不额外 step、不隐式 reset/rebuild |

原 OBB 精化只在已接受的大幅 demo 显式模式成立，不能自动推广 capture Host。agv-ground 接触原本允许，不代表任意移动刮擦都被原 arm-ground 过滤覆盖。实际运输中小幅 q 偏离、ground 接触和 carrier 约束必须由 native 守卫判断。

## 8. 原 OBJ 与离线视点的限定审计

本轮只读 T/Model/aircraft_skin_with_frame.obj、real_component_bbox_sample_visual.yaml 及其 24 行 CSV；未创建 USD/scene/障碍、未生成或删改视点。

OBJ 头含 ImageToStl.com 工具标记；原 CAD/尺寸真值/实物配准来源为 UNKNOWN。YAML 声明 mm、scale=(0.001,0.001,0.001)、WXYZ identity、base-center 对齐；源码 component_mesh.py:284–343 实际执行：

    p_world = R · diag(scale) · p_obj + translation
    auto_translation = -(scaled/rotated bbox XY center, bbox minZ)

CPU 原 helper 读到 26,959 vertices，缩放/旋转后原 bounds：
min=(-0.09050029755,-0.01222179699,3.08981591797)m，
max=(3.50949975586,1.67377819824,5.45478222656)m；
auto_translation=(-1.709499729155,-0.830778200625,-3.08981591797)m。
因此对齐后的宽/深/高约 3.60000005341/1.68599999523/2.36496630859m。这只是该配置的几何尺寸，不是实机标定；env:854–872 禁止同时猜一个非零 translation 再重复自动对齐。

viewpoint_csv.py:15–43、56–113、165–172 明确 scanner_pose_world_quat_wxyz_v1、meters、world、WXYZ、Scanner +X forward/+Z up，并拒绝非法数值/四元数/不连续零基 id。现样例 24 点 id=0…23；position bounds 为
min=(-2.600000027,-1.642999998,0.7883221029)m，
max=(2.600000027,1.642999998,1.576644206)m。
来源为既有 bbox sample 生成配置/脚本；另有 radial/side-balanced 50 点 seed7 的 jittered 生成路径，但本轮没有采用或重跑。**没有选定论文最终视点集，也没有证明这些视点都能被 CR12 完成。**

旧 env 关键边界：

| 旧实现 | 对新 CR12 的含义 |
|---|---|
| scan_mobile_manipulator_env.py:2271–2294 将 OBJ transform 烘焙进 visual mesh，无 collision/physics API | 看见蒙皮不等于它是物理障碍；后续单独决定静态 collision/proxy、厚度/空隙保守性与 native contacts |
| env:3068–3077 对 scanner/view/base 加 scene.env_origins | 多环境 origin 与工件注册不能双加；新单世界每机器人 root 不得改 task world frame |
| assignment_controller.py:39–111 的 9D delta 同时表示 base/scanner；env:2949–2984 张量积分及球形 reach | 旧代理动作不是 CR12 驱动器，不能复制其 scanner 自由积分来代替六轴 FK |
| env:3306–3311 初始 Scanner offset 未随 base yaw 旋转 | 是旧 proxy 简化，不得带入实际坐标链 |
| env:1815–1832、Host:278–295 欧氏 scanner→view cost | 排名几何量，非导航路径/能耗；保留旧标签，未来新增 typed path estimate |
| component_obstacle_footprint.py:23–66、103–105 投影栅格/直线穿越诊断 | 不是真实障碍、detour planner 或 physical collision；可作候选筛查但不能作为最终通行许可 |
| static_feasibility.py:25–91 range/height/FOV | 无 IK/关节/碰撞保证；固定 Host r==t//2 mask 也不是移动可达性 |
| env:285、3447–3467 require_each_viewpoint_feasible | 旧模式要求每点至少一个可行者；未来 mobile profile 不能把此当论文前提或删除失败视点，需独立冻结新语义，旧 mask 不改 |

后续输入前提是：确定最终 OBJ/CSV 版本与单位、T_WO 注册、是否 world/object-frame、物理障碍表示与误差范围。当前 CSV 约定清楚，无需私自修正；物理注册和完整可达性仍未确认。

## 9. Lifecycle：导航事实不越权

原 facade:609–703 在物理准入前形成合法 claim；proposal adapter:562–589 对忙碌机器人只能 continue 原 task。CR12 adapter 的 domain/episode/robot/task/claim/birth artifact/goal/capture 绑定仍保持，任何导航计划重算都不能换任务或绕过 claim。

assignment_cr12_execution_adapter.py:456–461 对 pending=None 可继续且 C/R/U=false，适合 NAVIGATING；已有输出主要为 completed/cancelled/completed_unavailable。Host:526–537 对一般非 CANCELLED 失败仍抛错；当前 profile 也没有完整 CR12 F/recovered 实现。因此以下是必要接口设计，**本轮没有新增失败分支**：

| 情况 | 执行层反馈与 authority 对接 |
|---|---|
| 1. arm 当前不能直接到位，移动可行 | 保持同 claim，报告 NAVIGATING/进度；无 C/F/R/U |
| 2. 暂时无路径 | TEMP_BLOCKED，有限等待/重规划同 goal；不能自动永久 F 或 U。若取消，安全退出后才按原合法 R |
| 3. base 到位但 arm 失败 | 报告具体 IK/限位/碰撞原因，可在有限 base 候选内重试；单次 IK 失败不证明永久 failed-pair |
| 4. 卡滞/无进展 | 依据实际时间/路径弧长/运动读回，区分正常绕行与持续停滞；可恢复失败走安全退出，健康故障才考虑 U |
| 5. 暂时不可用 | 独立健康事实和 U/recovered 语义；现 CR12 端口不完整，不能伪装 C+U。owner 释放不等于机器人已让出空间 |
| 6. A 释放、B 可完成 | A 的 OFF/clear/hold→合法 R→receipt→retirement 后，B 形成新 claim；不能复用 A capture 身份 |
| 7. 暂时全队不可行/真正全队失败 | 临时阻塞不等于 TEAM_INFEASIBLE；原 authority 需要累积且 owner-qualified F。不能从所有未认领 pair 的一次预检批量伪造 F |

原 event_profile_runtime_domain.py:1426–1440 只由 CR12 execution 覆盖 C/R/U，:1574–1602 F/recovered=false；authority/transaction runtime 已定义 F/U/recovered 的归属和前置，但“状态机支持”不等于 CR12 有完整事实供应器。

原 R 仅接受无数据取消：not acquired、custody is None、boundary.no_pending_data，同时满足 OFF、safe hold、健康及必要 shared-clear 证据；不能把已采集结果改成 R。adapter:121 当前 hold basis 仅 scanner_task/clear/park，runner:387–398 的 witness 不能被 nav 停车随意冒充。未来若 arm 无法回到旧 hold basis，需要独立 typed 安全退出 witness 和适配审阅。首个正常移动验证中遇到未覆盖失败应 STOP/fail-closed，不能制造 R/F 完成测试。

C 继续依赖真实 owner、采集 custody 和 OFF；adapter:509–552 只在相应 receipt/generation/token 与 owner=-1 后退役。导航 arrival 只解锁 arm 阶段，不提前完成任务。

## 10. 时间、成本、观测与 reward

Host 是唯一 physics dispatcher（E/_cr12_lifecycle_host.py:766–861），D12 transition 的实测计数/业务时间来自 :941–977。导航、arm、capture 等待、OFF、hold/exit 都必须进入同一业务时钟；Camera 墙钟 watchdog 与 simulation business seconds 分别记录。

冻结 reward：

    r_team = ΔC − 0.004 × business_seconds

本轮数学例 6s 导航=720 physics dt=60 个 D12 transition，时间项 −0.024；这不是实际 Host 本轮推进。以后不再额外为同一导航秒数叠加惩罚。路径长度/预计时间、实际导航时间、arm 定位、扫描、OFF/hold/退出、完成/失败/释放可通过 typed diagnostics/sidecar 暴露；若纳入 policy observation 或能耗 reward，须另冻 schema/研究契约。

assignment_mrta_contract.py:4145–4179 已有 expected navigation/alignment seconds 等名义项，不等于实现真实估计器。路径米数来自已选 path 的弧长，实际执行长度来自 native base 轨迹；Euclidean ranking cost 保持原名，不宣传为行驶距离。

当前 Host 基础 required_ticks=1800，非 shared 请求加完整 D12 块余量后的 episode 准入阈值为 1812 ticks；learning 额外检查 process 剩余预算，阈值同为 1812（Host:337–342）。新 mobile profile 必须在 claim 后的物理准入中明确 nav+arm+OFF/exit 的全预算；不能少算导航、不留 OFF、静默降低旧 reserve 或把预算拒绝伪造成任务成功。

## 11. CPU 预检：方法和实际结果

解释器已核对为 C:/isaacenvs/isaac45_harl/python.exe。单个 R/mobile_base_cpu_precheck.py 分进程执行 snapshot/usd/math/data；math 只使用 NumPy、原纯 CPU FK/geometry/camera mount helper，不导入 torch/Isaac/pxr；usd 只读 core USD，data 使用原严格 loader。检查结果分开保存。最后 audit 模式检查保护哈希、当前 HEAD/index/增量状态、脚本 py_compile 及本次报告/新增导航链接，不运行生产模块。

**27 项数学/名义几何断言通过**（不是 27 个真实运行 case）。主要结果：

| 类别 | 输入/结果 |
|---|---|
| 平移/yaw/FK | B=(0,0,0.053,yaw0)→(0.3,0,0.053,yaw15°)；原 six-axis q=0；另以非零 q 检查组合 |
| 时间律 | s(u)=10u³−15u⁴+6u⁵，T=6s，dt=1/120，720 步/721 点 |
| 工程候选上限 | v≤0.1m/s，a≤0.1m/s²，yaw rate≤0.15rad/s，yaw acceleration≤0.3rad/s²；**未经 CR12 硬件标定** |
| 实际解析峰值 | 0.09375m/s、0.04811252243m/s²、0.08181230869rad/s、0.04198609639rad/s² |
| 单 dt 最大增量 | 平移 0.00078124598m；yaw 0.00068176573rad |
| 起停/停车 | 两端参考速度/加速度零；6–7s 共 121 个饱和参考采样保持终点 |
| 固定世界目标 | 以终点和 q=(0,0.5,−0.5,0,0.5,0)° 的原 FK 构造后冻结 bytes；721 点只改变 base-relative target |
| Scanner 举例 | q=0 起点位置 (0.105,−0.15,2.888)m；终点 (0.44024507,−0.11771287,2.888)m |
| frame/quaternion | W/B/E/S/C/O 组合，SO(3)、WXYZ roundtrip/q sign、NaN/nonunit 拒绝、179°→−179° 短 2°、解析 Jacobian 旋转协变通过 |
| 双机 | Y 相差 2m 的同构 root/FK，以及同步名义轨迹扫掠不交 |
| 路径/时间 | 名义弧长 0.3m、6s、60 D12、时间 reward −0.024；没有真实能耗测量 |

几何使用现有 **10 个 collision OBJ 的 body-local bounds**，经原 FK 变换 80 个盒角点，再取全体 enclosure。radial bound=0.68016840007m；每段端点 enclosure 合并，再按 ρ·abs(Δyaw) 膨胀（最大 0.00046371551m），保守覆盖本例固定 q、单调直线/yaw 的区间。

远端 box 名义 clear；已知阻挡 box 被拒；薄墙负例显示端点皆不重叠但 swept interval 相交。拒绝表示该保守路径未准入，不表示数学上不存在可行路径。最低 enclosure Z≈6.1e−8m，反映底盘原本贴地，**不能称作地面安全间隙 PASS**。

必须保留的限制：

- 包围盒不是 cooked PhysX mesh contact；本次没有额外加入原 contact offset 0.002m、tracking uncertainty 或实际 q 摆动余量。
- 双机只检查同时间索引、同轨迹平移 Y=2m，不覆盖任意错峰/交叉/动态障碍。
- 没有加载蒙皮障碍；远端/阻挡/薄墙都是明确的合成 fixture。
- 同时平移+yaw 是允许的平面运动学候选，不证明真实底盘支持全向运动；首个实现可进一步收窄为直线后转向，但应重新冻结时间律/检查。
- 停车是参考值恒定，不是 native 停车；fixed_mode_math_unchanged 只是一个固定 FK 等式，不是原入口运行回归。
- 多处 np.allclose 使用 atol=1e−12 及 NumPy 默认 rtol；不宣称所有残差严格≤1e−12。
- CPU q/FK/Jacobian 没有资格化原生 q/dq、惯性反应、root velocity 或碰撞响应。

实际执行命令（工作目录为仓库根）：

    & 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_mobile_base_feasibility/repro/mobile_base_cpu_precheck.py snapshot
    & 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_mobile_base_feasibility/repro/mobile_base_cpu_precheck.py usd
    & 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_mobile_base_feasibility/repro/mobile_base_cpu_precheck.py math
    & 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_mobile_base_feasibility/repro/mobile_base_cpu_precheck.py data
    & 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_mobile_base_feasibility/repro/mobile_base_cpu_precheck.py audit

脚本开发过程中保留原 cpu_feasibility.json；停车检查改为显式 121 点后形成 cpu_feasibility_02.json，27 项不重复计数。第一次 USD 输出因合法默认 breakForce/breakTorque=inf 不符合 strict JSON 而失败，留下原 usd_cpu_readback.json；随后将其标为 usd_nonfinite_default，02 读回成功，03 补充 authored API list-op。失败是离线序列化问题，不是 PhysX 故障。Conda 多行 -c 不能直接使用，后改用文件/单行；data helper 的 keyword-only 参数在执行前修正。没有为这些问题启动 App 或安装依赖。

最终脚本新增 --out-dir 以便在另一个新证据目录重放；默认输出 exclusive-create，直接重跑原目录会拒绝覆盖。例如在上述命令最后附加 --out-dir logs/scan_assignment/20261010_cr12_mobile_base_feasibility/repro_replay_01。这只是复现方法，本轮未产生 replay 目录。

## 12. 下一阶段最小改动清单（均未实施）

| 文件/接口候选 | 最小职责 |
|---|---|
| 新 E/_cr12_mobile_base.py | 纯 SE2/time law、typed plan/feedback、有限候选/轨迹段准入；不 import App 作为数学前置 |
| 新私有 mobile profile/单机验证 entry | 冻结唯一场景、目标、版本、预算、A/B 后端选择；default fixed 入口保持 |
| E/_cr12_runtime_support.py 的显式 mobile 扩展/专用 wrapper | 原生 BasePoseProvider、root transport backend、身份与移动 guard；默认 fixed 逻辑不改 |
| E/_cr12_scan_executor.py / 原控制外围 adapter | NAV arm q-hold、BASE_HOLD→原 Scanner goal；不改原 DLS 数学与接受阈值 |
| E/_cr12_lifecycle_host.py | 同一 dispatcher 下导航阶段/预算/局部时钟/事实；原 capture 延迟启动，保持 D12 reward 时间 |
| T/assignment_cr12_execution_adapter.py 的 typed 端口 | 同 binding continue，先覆盖正常 NAV；取消/失败 witness 另有严格准入，不改 authority 状态机 |
| geometry/contact profile | moving-base interval、未知障碍拒绝、未来物理蒙皮过滤；原 fixed 过滤保留 |
| Q/小型定向 CPU 测试 | 轨迹/非法数据/阻挡/immutable goal/同 claim/预算/默认 fixed 分支分派；不得运行旧大套件代替 |
| B 条件资产/config | 禁用 world joint、root API、外部 carrier/排除连接 joint；独立版本/原 six-axis 复用，仅 A 否证后再定 |

无需修改原 authority/resolver、MRTA policy 动作、已审 reward、canonical collector/HAPPO/optimizer/checkpoint；无需重建蒙皮、重新生成视点或重新选择 CR12。Camera mounting/数据 custody 逻辑原则上复用，但必须以真实新构型验证，不能把“无需改代码”当作“无需检查”。

## 13. 下一轮 CPU 准入

下一轮先完成可审阅实现与局部 CPU 检查，再决定已授权范围内的真实验证：

1. 固定 hashes/entry/profile/预算/目标/路径，证明默认 fixed 入口没有走 mobile 分支；不重验历史已关闭结果。
2. 导航参考有限/连续，含停车、yaw wrap、非法 quaternion/速度、时间与预算、障碍/薄墙拒绝；路径 margin 包含 contact offset 和 tracking/q 不确定度。
3. 同一 claim/world goal 全程不变；NAV 无 C/F/R/U；NAV→arm/capture 顺序、预算不足/取消 fail-closed。
4. 明确每次 native 写入只发生在 physics step 外；identity/pointers 不 reset、不重建；root/link/COM velocity 来源与单位可审计。
5. A 保留 fixed 布局；B 如被选另做拓扑/DOF/参数对照。任何 CPU 证据仍不能跳过 native 机制判别。

## 14. 下一轮单机 A→B→扫描计划与预算建议

以下是**新的授权建议，不是本轮运行许可**。先一台 CR12、一个 task、一个冻结外部 Scanner goal、一条经准入的简单路线，不接入大规模蒙皮/双机/策略训练。A/B 这里的“地点 A→地点 B”与候选方案字母无关。

建议下一轮首轮预算：**新 App 至多 1 次、constructor 180s、全树 wall 1800s；D12 业务 transitions≤360，即≤4320 physics ticks/36s；另列既有 warm=2，总受控 ticks≤4322**。如新增 setup 必须推进物理，应在实施冻结时明确纳入上限，不允许隐匿额外步数。这是候选上限，须与原相机/退出 watchdog 对齐，不能靠放宽总超时解决未退出。初始姿态已在运输准入范围内，不额外加入大幅预备动作。

预算组成：导航（含初段机制检查）≤10s/1200 ticks，停车确认≤1s/120，原 arm monitor≤8s/960；其余≤17s/2040 留给 Camera/OFF/合法边界/退出业务。总业务上限高于现有基础请求 1800/含块余量 1812 ticks，但必须用下一轮实际路径和 capture 参数重新核算，不作为修改旧常数的理由。若预算不够应在准入时拒绝该 case，而不是开始后跳过 OFF。

顺序：

1. 创建同一个 CR12 articulation/Camera/product，原 setup/物理参数/自碰撞/ground/identity guard 全部合格。冻结实际初态和 task world goal。
2. MRTA/确定性合法 proposal 形成一个 claim；执行层从预先冻结的有限候选中确定地点 B，记录为什么该候选满足 arm FK/限位/几何。首例可使用 CPU 例的 0.3m/15°目标，但须通过实施后的完整 margin 检查。
3. **原生机制先判别**：路线最初几个有限增量同时记录 commanded B、native B/link/COM、q/dq/velocity/Jacobian、collider poses、世界固定锚/布局、Camera/Fabric。若 A 失败，在此停止，不继续扫描，不在同一 App 自动切 B。
4. 单一 physics dispatcher 按固定 dt 走完整路线；每段通过 swept guard 后才下发，持续保留原 contact/freshness/identity。停下后的实测速度与姿态保持符合冻结阈值。
5. 从新的实际 B 进入原 Scanner pose 控制；不改 T_WV，不用预存 FK 冒充 native 到位，保持同 articulation/关节连续性。
6. 同 Camera 取得该 task/capture 的 fresh 数据；OFF 与 quiet/native frame 保持通过；原 authority 接收合法 C，receipt 后退役。全程只有原 authority 改 owner/completed。
7. 正常资源退出、目标/Conda/监督 exit 状态逐层审计。业务成功与整个运行退出分别分类。

立即停止条件：root 被 anchor 拉回/只外观变化、任何 stale 或相互矛盾的 native/link/COM/Camera 状态、非法瞬时大步、q/dq 不连续、速度语义无法证明、碰撞/穿透/间隙守卫拒绝、Jacobian 布局不符、目标漂移、claim 更换、fresh/OFF 失败、预算/超时或旧不支持失败路径。不得删除阈值、清零速度或修改成功定义重试。

单机移动+扫描完整通过并经审阅后，才讨论蒙皮物理障碍/原外部视点、不可达/取消退出、双机错峰与动态分配。单机一次 PASS 也不证明一般导航、硬件集成、所有视点可达或策略更优。

## 15. 尚未验证及最终分类

已完成：当前固定约束分层、原装 4.5 API/源码审计、A/B 技术比较、执行/坐标/失败/成本接口设计、27 项 CPU 预检、当前 USD 与旧 OBJ/CSV 只读核对。

仍未验证：A native fixed-root 连续运输语义、link/COM 速度和动力学；B carrier/floating 拓扑；真实 moving contacts、floor 稳定性、native Jacobian 和 Camera 同步；真实路径选择/障碍模型/蒙皮注册；一般失败的安全退出 witness；双机移动；新 observation/schema 或导航成本学习效果。硬件运动限制、真实 Camera 标定、SDK/ROS2 接口继续 UNKNOWN/本轮范围外。

最终为 **CONDITIONAL GO（进入最小实施与机制判别的设计建议）**。本轮工作完成后停止；未自行标记 GPT REVIEW PASS。不是移动机器人真实运行验收，也不是新的任务分配学习结果。

## 16. 辅助证据对应表

R 下材料受 logs 忽略规则影响，**仅本机可取，不随普通新 checkout 自动提供**；没有改忽略规则、打包、暂存或清理旧证据。报告关键数字已在正文展示。源码路径以第 2 节缩写和对应符号/行号定位。

| 结论/检查项 | 文件位置 | 关键字段/用途 |
|---|---|---|
| 开始 HEAD/index/231 输入/29 资产 | [inputs_before.json](../../../../../../../../logs/scan_assignment/20261010_cr12_mobile_base_feasibility/repro/inputs_before.json) | input_sha256、protected_assets；继承 worktree |
| 本轮最终 USD composition | [usd_cpu_readback_03.json](../../../../../../../../logs/scan_assignment/20261010_cr12_mobile_base_feasibility/repro/usd_cpu_readback_03.json) | physics_prims、authored_api_list_op、layer_stack；非 native |
| 27 项离线数学/几何结果 | [cpu_feasibility_02.json](../../../../../../../../logs/scan_assignment/20261010_cr12_mobile_base_feasibility/repro/cpu_feasibility_02.json) | checks、candidate、geometry；限制见第 11 节 |
| 旧 OBJ/CSV/单位/对齐 | [existing_obj_csv_readback.json](../../../../../../../../logs/scan_assignment/20261010_cr12_mobile_base_feasibility/repro/existing_obj_csv_readback.json) | inputs、conventions、base_center_alignment；未生成场景 |
| 小型可复现 CPU 脚本 | [mobile_base_cpu_precheck.py](../../../../../../../../logs/scan_assignment/20261010_cr12_mobile_base_feasibility/repro/mobile_base_cpu_precheck.py) | snapshot/usd/math/data；独立进程、禁止覆盖、--out-dir |
| 最后改动边界/链接/语法 | [final_scope_audit.json](../../../../../../../../logs/scan_assignment/20261010_cr12_mobile_base_feasibility/repro/final_scope_audit.json) | 本轮保护文件差异、资产 hash、index/HEAD、定向检查 |
| 既有 L3 核心事务及原监督 PARTIAL | [L3 实施报告](CR12_REAL_REVIEWED_HAPPO_UPDATE_L3_IMPLEMENTATION_REPORT.md) | 历史报告未改；最新核心接受依据本轮用户说明 |
| 既有 L2 collector/Host 时间 | [L2 实施报告](CR12_CONTINUOUS_EPISODE_AND_COLLECTOR_L2_IMPLEMENTATION_REPORT.md) | 历史运行范围，未重跑 |
| 已接受固定策略评估 | [策略启动恢复报告](../20261009/CR12_POLICY_EVALUATION_STARTUP_RECOVERY_AND_RUNTIME_REPORT.md) | 固定构型真实闭环，不代证移动 |
| 资产/基本驱动背景 | [派生资产与驱动报告](../../202609/20260929/CR12_DERIVED_ASSET_AND_JOINT_DRIVE_IMPLEMENTATION_REPORT.md) | 原资产来源/历史失败保持 |
| 原 Scanner 控制数学 | [单目标 pose 报告](../../202609/20260930/CR12_SINGLE_TARGET_POSE_EXECUTION_IMPLEMENTATION_REPORT.md) | 原接受构型不扩大 |
| 原有界 OBB demo | [OBB 精化报告](../../202610/20261004/CR12_OBB_REFINEMENT_AND_LARGE_JOINT_SWEEP_REPORT.md) | 显式 demo 资格，不默认扩至 mobile |

