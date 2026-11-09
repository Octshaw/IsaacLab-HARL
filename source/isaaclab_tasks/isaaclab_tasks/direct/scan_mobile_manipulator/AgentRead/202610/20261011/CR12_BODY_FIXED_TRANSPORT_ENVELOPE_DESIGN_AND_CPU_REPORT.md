# CR12 固定车体运输包络：定量契约与 CPU 原型

日期：2026-10-11，Asia/Shanghai。结果待 GPT/用户审阅，不自行声明 REVIEW PASS。

## 1. 结论与本轮范围

**推荐唯一的固定车体空间包络：沿用合法执行边界的实际关节姿态，在完整已建模几何满足包络、独立保护成立且固定轮廓路径获准入时，才允许后续受控运输。** 不要求任务之间回零；运输参考可以在明确边界一次冻结为当时actual q，但实际几何每步仍须检查。当前姿态不满足条件就拒绝开始导航，不自动收拢、换任务或生成永久不可达事实。

| 层次 | 结果 | 限定含义 |
|---|---|---|
| 可复用CPU实现 | **CPU_IMPLEMENTATION_PASS** | 几何12方法/29子例、路径10方法/11子例通过；7份已有姿态和实际OBJ投影另列数据评估 |
| 唯一包络设计 | **CONDITIONAL** | 尺寸/模型覆盖已定量；20mm内部余量、现场净空/地图注册及步间动态界尚需审阅验证 |
| actual运输/root/完整扫描 | **NOT RUN / 尚未完成** | 本轮不产生实际运输或新profile成功资格 |

用户最新方向暂缓旧“零参考±0.5°准备→原±0.1°READY”的生产实施与运行。旧候选、几何计算及C0/H0 FAIL都是历史事实，本轮不删除或重算为PASS。失败记录修复已获限定CPU接受，不重复开发。Phase B CLOSED、固定执行/Camera/共同authority、L1/L2及L3核心学习事务接受范围保持；L3原PARTIAL/exit1和离线纠正不回写。

本轮没有App、physics、CUDA、HAPPO、checkpoint或Git写操作；旧额度4/4耗尽不变，无新attempt目录、启动入口或生产profile。新几何模块不接入Host默认分支。原native pose-only root速度/状态一致性、Camera随动及实际运输仍未验证，空间包络不代替这些资格。

## 2. 当前工作区与实际交付

工作目录 `E:\Project\IsaacLab_HARL`，branch `main`，HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，初始index为空；保留既有dirty/untracked、执行/学习/录像和用户修改。解释器实测 `C:\isaacenvs\isaac45_harl\python.exe`。复用上一轮直接清单建立228项输入基线，另保留29资产、23 installed源码、88历史证据及真实user.config的hash/size/mtime；没有全仓库盘点。

路径缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator`，`E=scripts/environments`，`Q=source/isaaclab_tasks/test`，`A=T/assets/rokeaCR12`，`R=logs/scan_assignment/20261011_cr12_transport_envelope/repro`。

| 实际新增/修改 | 用途 |
|---|---|
| `E/_cr12_transport_envelope_contract.py` | 唯一冻结CPU候选、精确schema/类型/数值校验；`production_enabled=false` |
| `E/_cr12_transport_envelope.py` | 复用原资产数学/FK的完整部件bounds及包含检查，独立保留硬限/碰撞/未知动态条件 |
| `E/_cr12_transport_path.py` | 固定B原点外接圆、有限折线整段胶囊与全高度障碍投影检查 |
| `Q/test_cr12_transport_envelope.py`、`Q/test_cr12_transport_path.py` | 针对性真实资产/合成算法测试，未复跑历史资格套件 |
| `R/` | 资产审计、7份姿态样本及逐部件结果、实际OBJ投影、CPU日志与保护检查 |
| 本报告及两份导航 | 最新方向、定量结果及待审边界；旧报告正文不改 |

收口审计见 `R/closeout_audit.json`：原228项中只有两份获授权导航改变，所有旧生产源码保持；29资产、23 installed、88历史证据及真实user.config一致。另核对本轮使用的L2 raw、OBJ/YAML与最终CPU源码hash；branch/HEAD/index、旧attempt_01–04与4/4账本不变。新增5份源码/测试及7份repro脚本共12文件语法通过，报告新增链接检查通过。`R/navigation_changes.patch`仅记录本轮相对baseline的导航差异。

## 3. 车体 frame、部件与资产来源

使用列向量约定 `p_A=T_AB p_B`，米、弧度，序列化位姿为 `[x,y,z,qw,qx,qy,qz]`。**B是原/派生agv link frame，不是合并COM，不是原base_link安装座，也不是最外层USD Xform。** 原fixed-lift0合并保持该link坐标系。

| frame/安装关系 | 本轮源资产读回 |
|---|---|
| 名义T_WB | 平移(0,0,0.053)m，identity rotation；世界地面z=0故`z_ground_B=-0.053m` |
| 合并agv COM_B | (0.009847509527, 0.000603783130, 0.610060757384)m；明显不同于B原点 |
| 原elevate在B中，lift0 | (0,0,0.314)m，identity |
| 原base_link安装座在B中 | (0.105,0,1.062)m，identity；不可当作底盘或地面frame |
| link_6→tool→Scanner | tool无额外平移，Scanner固定Rz(135°)；该变换已在派生几何中，不能重复添加 |
| 虚拟Camera | 固定挂在link_6，其安装依据Scanner；Camera点不增加实体几何，Scanner外壳/支架仍必须检查 |

本轮直接读原 `A/rokea_cr12_7DOF.urdf`、派生 `A/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf` 及其20份OBJ。实际URDF引用OBJ，未假称读到了STL；未构造Kit/SimulationApp，未重新解析或修改USD。原几何安装、scale=0.001及FK由既有 `_cr12_asset_math` / `_cr12_pose_control` 复用。

底盘占地不是整个合并agv的极值命名：审计原agv OBJ group，低位 `box_P1`、`safe`防护/保险杠及`wheel`的XY并集给出底盘占地；再独立核查较高的`box_P2`和模型内emergency/kinect/lidar/light附件，以及elevate/base_link。固定附件全部在该XY内，但它们仍作为完整固定几何被检查。

完整检查10个源部件：agv、elevate、base_link、link_1…link_6、scanner；前三者映射到派生agv，六轴连杆保留对应body，Scanner/支架固定并入link_6。每个部件都取真实安装变换后的 **visual与collision局部bounds并集**，再以现有FK计算 `T_BLi(q)` 后变换8角点。未仅检查关节中心或Scanner点；visual外伸不会因collision简化而漏掉。

Scanner OBJ group中的支架和外壳已在同一源部件代理内。没有给源模型未表示的实物线缆、护罩或其他附件补造几何，也不声称覆盖实机全部外设。变换局部AABB是保守表示；代理越界只意味着未获包含准入，不等于精确实体越界或碰撞。自碰撞另用原collision-only guard，visual代理不被偷换为新的物理碰撞体。

## 4. 唯一冻结包络及余量

候选名 `strict_body_xy`，B坐标系下固定：

```
E_T = [-0.527, 0.527]
    × [-0.430000031, 0.43000006104]
    × [-0.053, 3.30] m
```

长×宽×高 = **1.054 × 0.86000009204 × 3.353 m**；盒中心_B约(0,0.00000001502,1.6235)m。保留源模型轻微Y非对称，不先强制以B为几何中心。

| 尺寸/余量 | 来源与含义 |
|---|---|
| XY | 原低位底盘visual/collision的实际占地；OBJ读回y_min=-0.43000003052，collision导出向外0.48nm后取上述并集 |
| z_min=-0.053 | 名义地面相对B的偏移；不是COM高度或底盘实体厚度 |
| z_max=3.30 | 零姿态整机Scanner顶部Bz=3.2198079834，加20mm内部预留后向上取0.1m刻度；模型工程候选，非实机场地/顶棚标定 |
| 固定结构内部余量=0 | 车体自身定义外轮廓，不能要求它向同一边界内缩一个正余量；数值容差1e-10m仅用于比较 |
| 可动连杆/Scanner内部余量=20mm | 已声明的空间预留，所有六个面均检查；不是新的控制精度、测得tracking保证或contact offset替代 |
| 导航外部余量 | 另见第7节；不把20mm内部预留再叠加一次 |

检查从不按q扩大候选；精确候选校验拒绝修改bounds/schema/类型。严格XY能包含固定结构且已有姿态有有效几何结果，本轮无需第二候选。高度超过现场净空的地点不可据此准入；未来必须有有效障碍来源/注册/误差界。B随底盘平移和yaw旋转，E_T尺寸不变；不是世界固定XYZ盒。

接口明确区分输入/几何无效（UNKNOWN）、保守包含PASS、代理越界未准入和独立guard阻断。完整源几何须由原资产loader产生，来源与内容绑定；通用toy bounds接口仅标合成证据。即使包含通过，`production_admission=false`、`dynamic_transport_status=NOT_ESTABLISHED`，不会修改任务状态。

## 5. 已有姿态的实际回答

选择范围只有两个明确历史目录：`logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_04` 的result及11行raw，和已接受 `logs/scan_assignment/20261010_cr12_learning_l2/attempt_02` 的result/supervisor。另加一个明确名义零位；未扫描全部历史库存。L2三项取 `host_summary.rebuilds[1或2].continuity_before.robots[r].actual`，与before/after相互核对，并核查原请求SUCCEEDED_OFF/acquired/OFF confirmed/receipt-backed retirement。它们是扫描完成后完整D12边界的实际状态，不冒称曝光时刻或目标q。

表内q为degree四舍五入展示，原rad、clock、来源字段及10部件bounds完整保留在R；包含使用原精度。余量已扣20mm。

| 样本/来源 | q1…q6（°） | native clock tick | 最小可动余量mm | 包含 / 越界 / 原硬限 |
|---|---|---:|---:|---|
| 资产零位，名义 | [0,0,0,0,0,0] | 不适用 | 60.192017 | PASS / 无 / PASS |
| C0独立t0，actual | [0,0,0,0,0,0] | 2 | 60.192017 | PASS / 无 / PASS |
| C0业务tick10，actual raw第10行 | [-0.013208,0.002361,0.052244,-0.029394,0.098901,0.004110] | 12 | 60.093788 | PASS / 无 / PASS |
| C0业务tick11，actual raw第11行 | [-0.012909,0.004522,0.057493,-0.029274,**0.101328304**,0.000657] | 13 | **60.087661** | PASS / 无 / PASS |
| L2 episode0 robot0扫描后，actual | [-0.021090,-0.058408,1.006991,0.174660,0.051688,-0.150611] | 1346 | 59.697092 | PASS / 无 / PASS |
| L2 episode0 robot1扫描后，actual | [-0.020676,-0.058545,1.007352,0.174130,0.051467,-0.150501] | 1346 | 59.697137 | PASS / 无 / PASS |
| L2 episode1 robot0扫描后，actual | [0.018652,-0.216460,1.371151,0.186833,-0.155699,-0.204544] | 2690 | 59.741011 | PASS / 无 / PASS |

7/7名义FK下的原collision-only self/arm-ground保守检查通过，动态guard仍UNKNOWN/NOT_ESTABLISHED。上述扫描后状态未超其保存的原5°初始trust；没有据此取消trust或证明下一完整Scanner定位可达。测试另含明确标注的合成非零q和toy肘部/支架/高度越界反例，不将它们列作新增实际姿态。

这些是已保存q对应的CPU几何结果，不是改动后的反事实动态轨迹，也不是旧App的新终态。特别是C0 tick11的旧0.101328°FAIL继续成立；新的空间检查没有用于旧runtime，更不能推出后续所有tick都会留在包络内。不同非零姿态可共享同一包络不意味着任意扫描末态都能直接运输。

整体最小余量可能为0，因为固定车体定义边界；机械臂可用余量必须看独立的`minimum_moving_margin_m`，它已经扣除20mm预留，不能把总最小0误读为所有可动部件贴边。

## 6. 控制、Host与lifecycle：只设计接线

推荐执行顺序是：上一扫描按原到位/fresh/OFF/receipt与退役完成→新任务合法绑定→同钟actual及控制状态读回→完整包络、原控制范围与名义路径检查→一次冻结当前q_ref→受控运输→原测量停车→从当时actual base/q进入原Scanner定位。内部阶段不成为新的P2任务状态。

原 `E/_cr12_pose_control.py:522–538::CommandIntegrator.propose` 使用绝对输入并计算 `previous + 2*DT*(q_ref-actual_q)`，再float32及复核；Scanner的DLS输入是`actual_q+Δq_DLS`（`source/isaaclab/isaaclab/controllers/differential_ik.py:174`），运输可以在明确边界换成一次冻结的actual副本。这只是原控制接口的建议用法，不是本轮已更改的控制行为。

当冻结与首次propose确为同钟同值，首个position proposal等于既有previous，**不会把actual硬写为新的q_cmd**；该次dq_cmd则为0，不保证和上一笔dq_cmd相等。保留position链并不证明加速度/jerk连续或PhysX平滑，速度参考切换仍需实测。

| 状态/接口 | 最小后续接线；本轮未实施 |
|---|---|
| actual root/q/dq、clock | 原native同钟读回，零reset/额外joint-state/root-state写入，不以command替换actual |
| q_cmd/dq_cmd、integrator previous/generation | 不直接赋值、不重建对象，继续原propose→target提交核验→一次commit |
| trust anchor | 保留最初initial_q与原profile约5°范围；q_ref冻结不等于re-anchor |
| transport q_ref | 在新claim对应的显式admission边界一次复制冻结；不能每tick追actual居中 |
| 任务/Scanner世界目标 | 同binding、task/viewpoint与目标hash不变；MRTA仍只选扫描任务 |
| Scanner接续 | 原`activate_arm`→`_start_capture_runner`→`submit_goal(current_state)`，用实际base/q/Jacobian与原世界目标；保留到位、fresh、OFF、custody/receipt |

原限制继续成立：actual dq每轴≤0.25rad/s，q_ref/command硬限内收0.02rad、固定初始锚约±5°，raw residual及accumulated command-actual≤0.035rad，command步长≤0.00125rad、dq_cmd≤0.15rad/s。实际q满足硬限仍不必然满足更紧的command范围；空间包含也不证明在trust中。移动时不能用保持旧Scanner世界位姿的`idle_hold`抵消底盘移动。

当前 `E/_cr12_mobile_execution.py:38–76` 在构造时固定单一plan/target，`begin`仅接受一次robot0/task0，阶段为PRECLAIM→NAVIGATING→BASE_HOLD→BASE_HOLD_READY→ARM_POSITIONING。**目前没有下一任务重新进入运输的公共接口**。未来最少需要显式“new binding + 同钟current boundary→新plan与一次q_ref冻结”入口，并复用同一个session/controller；只替换TRANSPORT_Q不足以支持连续多任务移动。

`E/_cr12_lifecycle_host.py:339` 的现有位置是authority effective assignment已形成、adapter已绑定之后才检查预算/current_state并mobile.begin；若在此空间拒绝，不能写成未发生claim或自动release。测量停车后Host在892附近把当时current_state交给原Scanner。唯一Host仍D12、DT=1/120，检查不插入step/render/reset；导航/保持算真实业务时间，Camera墙钟及Scanner局部watchdog从原启动边界算起。

旧生产admission3132/episode4320保持；本轮不采用暂缓设计中的3492，不免费增加准备360tick，也不把单路线预算当成任意新路线/多任务循环保证。**若后续接入原learning reward路径**，实际业务时间按原系数0.004/秒计入一次，schema不变；当前非learning mobile的reward_receipt为None、返回零reward（Host:1052–1055/1095），本轮未接学习。下一建议120tick静止窗口是一秒真实业务时间，不另加重复“准备罚项”。

本轮没有实施收拢动作。包络或原控制范围不满足时拒绝导航并返回具体执行层原因，保留真实claim/partial事实；不静默重置参考/anchor、换task、删除视点、伪造R/F/U或永久failed-pair。若未来需要收拢，必须另审从当前姿态到预声明安全姿态的完整路径；只验证终点不足以授权在蒙皮附近执行。

## 7. 固定轮廓路径原型与障碍

明确选择 **以B原点为圆心的固定外接圆**。`r0=max(hypot(x_corner,y_corner))=0.680168400100m`，用全部footprint角点计算；即使B偏心也正确，不能直接用半对角线。任意yaw及原地转向均在同一圆内，无需离散扫角；代价是拒绝一些矩形本来可能通过的窄通道，不开发绕障规划器。

| 导航层量 | 值 | 保护对象 |
|---|---:|---|
| 全3D盒角点到B最大半径 | 3.369366268676m | 高部件对roll/pitch误差的水平外伸 |
| base位置误差 | 0.0005m | 沿用原位置跟踪误差界 |
| 姿态误差支持半径 | 0.003369366128m | `2*r3D*sin(0.001/2)`；原orientation门含roll/pitch，不能只按XY/yaw半径计算 |
| robot contact offset | 0.002m | 保留原接触相关余量 |
| 障碍contact offset | 0.002m | 明确预留未来障碍接触层；当前CPU障碍无PhysX接触资格 |
| 地图/几何误差 | 0.010m | 单一pairwise工程候选，未现场标定 |
| 合计外部半径余量 | 0.017869366128m | 未重复加入内部20mm |
| 最终导航圆半径 | **0.698037766228m** | 圆心走有限折线时的胶囊半径 |

nominal yaw已被圆覆盖，不再另加转弯扫角；上述姿态项用于覆盖非平面误差而非重复计费。两个平行墙之间若按本圆作准入，需净宽严格大于约 **1.396075533m**（边界接触也拒绝），因此比0.860m车宽保守。所有数值仅是待审的CPU组合候选。

支持2–128个世界系`(x,y,yaw)`点、逐段线性XY及任意yaw；重复XY表示原地转向。每段用连续线段到障碍XY矩形的最小距离与圆半径比较，包含端点圆和中间整段，不采样跳过薄障碍。转弯处共享端点圆；实际运动若切角或偏离折线超过声明tracking界，该证据失效。路径PASS只表示给定名义折线及声明地图范围的几何准入，不是实际运动或detour规划成功。

`ObstacleMap`要求source/revision/scope、world/m单位及显式离线新鲜状态，并核对expected revision；缺图、STALE、wrong revision或未声明的空表返回MAP_UNKNOWN/INPUT_INVALID。真正的CPU空场景须`explicit_empty_scene=true`且说明范围，不能把未知障碍当空场景。其他机器人可作为带身份/source的静态占用box输入；本轮无动态交通调度。

障碍采用**全高度整体XY投影**，不做顶点高度筛选或复杂切片；即使悬空横梁不接触地面，仍进入禁行区域。高于运输上界的物体也不排除，明确保守。普通support ground由地图拥有者单独处理，不能把整张地面投影成障碍；所有其他物体不因z高/低而自动豁免。arm-ground/native contacts仍由独立运行保护负责。

实际旧蒙皮OBJ按原 `component_mesh` helper读取：26,959 vertices、60,664 faces，mm→m=0.001，WXYZ identity，原base-center对齐translation=(-1.709499729155,-0.830778200625,-3.08981591797)m。所得世界bounds：

```
lower=(-1.800000026705, -0.842999997615, 0)
upper=( 1.800000026705,  0.842999997615, 2.36496630859) m
```

这一整件skin+frame的AABB覆盖全部三角面及支撑架投影；没有复制大数组或导入新USD/PhysX障碍。旧 `component_obstacle_footprint` 用栅格和线段采样作诊断，本原型未将其当连续路径证明。模型实际注册仍UNKNOWN，以下仅在其声明变换下计算：

| CPU声明路径 | 结果 | 边界 |
|---|---|---|
| (-3,0)→(3,0) | PATH_BLOCKED | 两端可远离障碍，中间仍穿过整件投影 |
| (-3,2)→(3,2) | PATH_ADMITTED | 仅声明的单OBJ地图范围；不表示现场无其他物体 |
| 原(0,0)→(0.3,0)，yaw0→15°，放入此假定地图 | PATH_BLOCKED | 旧CR12运行未载入该蒙皮物理障碍；不能据此重写旧runtime |

## 8. 原保护、旧证明与采样间条件

空间包含不替代关节硬限、原command步长/速度/力矩及异常保护、self/arm-body/arm-ground碰撞、native/FK/frame、fresh/finite、Camera和authority条件。包含结果与原collision-only AABB nominal guard分列；某项UNKNOWN或FAIL不会被几何PASS覆盖。

最小pre-step建议：对每个可动部件的当前actual bounds，在扣除20mm内部余量后，再要求各面剩余空间覆盖该部件的条件一步位移界及有来源的读数/模型不确定量；不足则拒绝该步，不clip或重置command。沿原FK origin和部件局部最远角点构造lever，若**整个dt内**每轴|dq|≤0.25，则Δq≤0.002083333333rad，点位移≤`Σ 2*lever_j*sin(Δq/2)`。

最大lever和为Scanner的8.046099524696m，条件一步界为 **16.762704312mm**。7样本最小的扣20mm余量59.697092mm再扣该最大界，仍余42.934388mm；这只是明确假设下的几何算术，没有把20mm同时全算成动态余量与误差余量。原command步长0.00125只给command代理约10.057624mm的同类界，不是actual保证。

**原prepare/post-step dq门只测端点，不证明整个步间最大速度。** 本轮没有有来源的actual加速度/超调上界，不能据两个端点PASS宣布连续安全。后续需保留post-physics包含及原self/ground/contact/native保护，并为步间速度/tracking假设另取证；形式动态不变性仍NOT_ESTABLISHED。

未来替换点必须显式按新profile接线，当前文件未修改：

| 当前检查点 | 后续空间合同需要做的最小拆分 |
|---|---|
| `_cr12_mobile_base_profile.py:24,33` | 新空间配置独立存在；不把0.1改成更大的关节角 |
| `MobileBasePlan.validate_tracking:154–166` | root tracking保留；旧zero-q门替换为actual全几何包含与独立guards |
| `MechanismWindow.observe:177–182` / `BaseHoldMonitor.observe:213–217` | 间接旧q门同样替换；机制可辨识位移、native/FD及停车root/twist门保留 |
| `MobileSweptGuard.__init__:278–289 / _check_self:296–325 / check_interval:327–332` | q=0±0.1全盒证明不能复用；外部环境用E_T轮廓路径，内部actual及区间self/ground另证 |
| `MobileExecutionControl.__init__:53–57` | 不启动即固定zero；在显式新binding admission冻结current q_ref |
| 同类`prepare_tick:130,138 / observe_physics:187` | pre/post均看actual空间及独立条件 |
| 同类`frame_guard:205–209` | 拆开root/frame与空间guard，不能继续以transport_q替身冒充actual几何 |
| `IncrementalPoseSession.prepare_tick:630` | 仅显式transport阶段用该次冻结q_ref，propose/commit不改 |
| Host admission/扫描接续 | 增加下一任务重入边界与证据，保留claim/目标/唯一时钟/原Scanner Camera条件 |

历史 `E/_cr12_transport_hold.py` 是C0/C1零位诊断合同，保留原调用与0.1，不拿新模块无说明替换旧实验。新helper本轮只供CPU调用，无生产默认导入。

旧±0.1°关节邻域扫掠、固定零参考720区间和旧±0.5°静止全盒证书都绑定原参考/姿态集合，不能直接证明本候选任意q的自碰撞、连续运动或地面安全。新E_T可以统一外部导航外形，但不能为它内部任意机械臂运动提供自碰撞证明。原碰撞豁免、2mm contact offset及命令安全门不删，旧FAIL/exit1不改。

## 9. CPU验证、命令与证据性质

| 检查组 | 结果 | 覆盖及性质 |
|---|---|---|
| 完整几何，`cpu_geometry_01` | **12方法/29子例PASS**，0失败/错误/跳过 | 真实10部件/安装/visual∪collision、世界平移yaw、WXYZ/XYZW显式转换、toy肘/支架/高度/固定件越界、非零与C0姿态、硬限与五类guard失败、finite/shape/身份/未知/来源篡改、20mm边界与不自放大、无运行副作用 |
| 路径，`cpu_path_01` | **10方法/11子例PASS**，0失败/错误 | 连续薄墙、胶囊角点/接触、偏心B原点/原地转弯、第二段阻断、悬空梁/高物体全投影、空/unknown/stale/revision、单位frame/非finite/overflow、余量和刚体平移 |
| 资产审计 | 2 URDF + 20 OBJ，10部件 | 复用原数学，来源hash与基线匹配；无USD/PhysX运行 |
| 7姿态与步间界 | 7/7包含、7/7名义collision guard | 实际保存数据与一名义q，不是额外测试方法或新动态运行 |
| 原OBJ与3路径 | BLOCKED / ADMITTED / BLOCKED | 模型CPU投影和声明路径；未创建实体障碍 |

两组测试各执行一次，不将子例和方法混加。独立只读审阅后，新geometry对象增加了loader来源与内容摘要绑定，以及toy接口不能冒称完整源几何的检查，再执行几何正式CPU；报告引用的测试和姿态评估绑定同一最终源码。路径独立审阅未发现需修正项。

历史姿态提取首次把`pending_result`这个bool字段误按None检查，assert在写输出前拒绝；对照原snapshot定义改为False后成功。仅修新repro提取器，历史输入、源码和分类均未变，未用目标q代替actual。其他本轮正式CPU组无失败；未跑旧资格或动力学模拟。

几何测试原源码7份/29资产/C0 raw前后不变；路径源与OBJ/YAML前后不变；姿态提取/评估原raw及FK/control来源前后不变。新CPU进程未导入Torch、Isaac、Omni或Carb；未执行controller.propose或历史反馈复算。WXYZ与COM依赖调用者正确标注，程序不可能从一组被误标但数值合法的位姿自动识别其真实语义。

仓库根实际PowerShell命令如下；均为CPU/只读数据分析，没有历史App命令。提取命令因上述夹具断言修正执行两次；其余正式证据以所列目录为准，不要求再次重跑或覆盖输出。

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -c "import sys; print(sys.executable)"
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_envelope/repro/record_baseline.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_envelope/repro/asset_audit.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_envelope/repro/extract_pose_samples.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_envelope/repro/run_geometry_cpu.py cpu_geometry_01
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_envelope/repro/run_path_cpu.py cpu_path_01
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_envelope/repro/evaluate_pose_samples.py
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261011_cr12_transport_envelope/repro/closeout.py
```

## 10. 唯一后续最小建议与停止边界

建议后续任务为：**同一CR12的当前actual姿态→新空间/原控制范围准入→一次冻结q_ref→120个有界静止保持tick**。当前姿态若已符合条件，不增加PREPARING回零或收拢；不需要重新满足abs(q−0)≤0.1°。该步骤先验证保持时actual几何、state continuity和证据路径，再由另行授权的短机制任务判断native root移动，而非在同一轮同时改空间合同、控制器和root接口。

该诊断记录t0及120个新的post-physics实际样本，不是自动通过原121样本停车监视器或Scanner到位资格。未来新profile不能直接调用仍含zero/0.1°门的原`BaseHoldMonitor.observe`再声称已经实施新空间合同；必须按第8节显式拆分原停车与运输几何职责。

未来建议最多一个fresh App，沿用原初始化、warm2单列，业务保持≤120tick/10完整D12，constructor≤180s、owned tree≤900s。所有数值只是下一任务待审建议，旧4/4不继承，本轮不申请或创建启动许可。若需要新的初始化外观/数据输入或额外动作，应先另行声明，不把它藏在免费setup。

进入时须同钟actual base/q/dq与完整controller状态可读、全部geometry来源有效、固定包络含内部余量、原joint/command/trust范围健康、Camera按原OFF/receipt边界处理、合法claim/目标保持。当前样本或来源无效、包络拒绝、独立guard失败即不开始保持/导航；运行首错、stale、超时、接触或包含失效立即停，保留partial和首错，不扩盒/调PD/重置anchor再试。

该短保持全通过也只给对应姿态/窗口资格。root移动、FD/COM/link速度一致性、Fabric/Camera随动、真实环境障碍、完整导航后扫描、任意扫描末态及多机器人交通仍需后续明确范围；本轮不自动进入生产控制、App、蒙皮实体接入、双机或训练。

## 辅助证据对应表

| 结论/检查 | 证据 | 用途与限制 |
|---|---|---|
| 直接输入保护 | [baseline](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_envelope/repro/baseline.json)、[收口脚本](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_envelope/repro/closeout.py)，同目录`closeout_audit.json` | hash/index/预算/新链接；不替代运行证据 |
| 尺寸、frame与部件映射 | [asset_audit](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_envelope/repro/asset_audit.json)、[审计脚本](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_envelope/repro/asset_audit.py) | 两URDF/20OBJ、底盘groups、固定附件、各body安装；非实机标定 |
| 唯一配置及包含实现 | [contract](../../../../../../../../scripts/environments/_cr12_transport_envelope_contract.py)、[checker](../../../../../../../../scripts/environments/_cr12_transport_envelope.py)、[12/29结果](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_envelope/repro/cpu_geometry_01/summary.json) | source绑定、完整代理与独立guards；未接生产 |
| 少量实际姿态 | [samples](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_envelope/repro/pose_samples.json)、[逐部件评估](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_envelope/repro/pose_envelope_evaluation.json) | 7q、时刻、边界/来源与条件步间界；不恢复canonical运行对象 |
| 控制接续与旧调用点 | [定向接线分析](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_envelope/repro/control_integration_analysis.md) | 源码行号、claim/单任务限制、一次q_ref冻结；仅计划 |
| 路径与障碍 | [path helper](../../../../../../../../scripts/environments/_cr12_transport_path.py)、[10/11结果](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_envelope/repro/cpu_path_01/summary.json)、[实际OBJ投影及3路径](../../../../../../../../logs/scan_assignment/20261011_cr12_transport_envelope/repro/cpu_path_01/model_projection_paths.json) | 连续胶囊、全高度、明确地图范围；非导航/物理障碍 |
| 历史边界 | [旧准备设计与已接受CPU记录修复](CR12_TRANSPORT_READINESS_CONTRACT_AND_DIAGNOSTIC_FIX_REPORT.md)、[原C0前缀](CR12_C0_SINGLE_ATTEMPT_ACQUISITION_REPORT.md)、[原无轮式审计](../20261010/CR12_WHEELLESS_MOBILE_BASE_FEASIBILITY_AND_MINIMAL_INTEGRATION_PLAN.md) | 旧设计暂缓，原FAIL/exit1与未完成物理机制保留 |

`logs/`为本机忽略证据目录，链接供当前工作区审阅；不会因Git存在报告就自动随新checkout出现。本轮没有Git写操作或证据清理。
