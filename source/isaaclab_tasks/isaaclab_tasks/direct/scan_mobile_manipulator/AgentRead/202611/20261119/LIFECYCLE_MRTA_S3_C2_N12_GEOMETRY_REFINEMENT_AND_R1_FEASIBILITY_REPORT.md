# S3-C2-N12 — 几何细化接口准备与 r1 低目标可行性分析

日期：2026-11-19（Asia/Shanghai）。状态：**隔离 CPU 接口与正反例对照完成；r1 两项新候选仍有源几何干涉；等待 GPT 审阅。**

## 1. 交付结论

| 主线 | 本轮新增结果 | 不能宣称的结果 |
|---|---|---|
| r0 | 实现可复用、身份绑定的 `CollisionSnapshot`、`DirectionHint`、`refine_pair`；重放 N11 全部9155个 actual 姿态，4830个保留原分离快速路径、4325个由当前源顶点支持证据分离；已核对具体 runtime/prediction/reviewer 接入点 | 未接入生产；源顶点不等于已验证的 authored/cooked形状；原4325个OBB拒绝未改写 |
| r1 | 从完整目标姿态推导上臂下探下界约130.898°，不假设q4=0或β=±3；依据AGV斜顶面评估两项新的侧向构型/执行站位，两项仍有源碰撞面交叉 | 无合格新终点，无新长控制递推，无全局不可达结论 |
| 图片归档 | 逐层规则、重复副本和链接已核对。实际适用规则允许少量正文图随报告保存；N11两图已符合规则，保持原位、字节和引用不变。新图直接写入同一规范月/日目录 | 没有猜测另一个目录或作无效搬迁，也没有声称存在未发现的禁放规则 |

本轮 App=0、Native Physics/getter/Capture新增=0、生产源码/配置/测试预期修改=0、训练/优化/checkpoint操作=0、Git写操作=0。没有安装/升级依赖、切换渲染后端、进入C3或生成正式Pair mask。

## 2. 适用规则与图片归档核查

### 2.1 实际规则层级

从 `E:\`、`E:\Project`、项目根，逐级到 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261119`，同时核对日志/分析目录的祖先，检查实际存在的 `AGENTS.md` / `agent.md`（大小写变体一并检查）。唯一适用于这些报告及图片的规则文件是 [AgentRead/AGENTS.md](../../AGENTS.md)。

项目全目录文件名检查另外找到 `RAL/AGENTS.md` 和历史 source_before 快照里的 AGENTS；它们不是本目录的祖先规则，不能据此改写当前归档要求。

实际 `AGENTS.md` 第8.1节、当前第324行明确写道：

> 报告正文需要的少量图片可以随文档保存，不由此引入整套运行数据。

第8.1–8.3节对应位置为：

| 产物 | 本轮采用位置及规则 |
|---|---|
| 主报告、交接文档 | `T/AgentRead/YYYYMM/YYYYMMDD/` |
| 正文直接使用的少量用户查看图 | 可以随主报告保存在该月/日目录；并非所有图片或原始运行帧均适用 |
| 一次性隔离CPU脚本 | `logs/scan_assignment/YYYYMMDD_<topic>/repro/`，由主报告给出复现入口 |
| 运行日志、JSON、辅助证据 | 第8.2节首选 `logs/scan_assignment/YYYYMMDD_<topic>/attempt_01/`；本轮离线脚本的紧凑分析JSON与既有repro模式一同保留，明确属于分析产物而非新增Native运行 |
| 原始N7日志、机器人资产、CSV | 原目录保留，不复制进AgentRead，不追溯清理 |

本轮没有找到要求把这两张正文图搬入 `logs` 或另一个 images 目录的适用规定。用户本次明确允许“实际已在规范位置则不制造无效搬迁”，因此按实证保留原位。若未来希望统一为另一图片目录，需要明确修订对应约定，不能把本轮推测当成现有规则。

### 2.2 两张 N11 图的实际位置及 hash

以下路径相对 `T/AgentRead/`；全项目包括ignored路径的精确文件名核查，每张仅一个副本：

| 图 | 旧路径 → 核实后的规范路径 | SHA256 | 动作 |
|---|---|---|---|
| r0 | `202611/20261119/N11_r0_endpoint_geometry.png` → 同路径 | `ef59f124f6329eea0e14bd748b1a237d927f636dfef4e53135bee6d57d7f86c4` | 保持原位 |
| r1 | `202611/20261119/N11_r1_endpoint_geometry.png` → 同路径 | `5631b5794cd475da99a09f25cfc840ad58a2283851528f9fa937521d8299132f` | 保持原位 |

N11报告第96/108行的相对图片链接、证据表、TASK_PROGRESS与REPORT_INDEX到N11报告的入口均实际可解析；没有需要修复的失效引用。N11绘图脚本原输出也直接指向同一目录，未把历史发生路径全局替换。

本轮新图为 [N12_r1_height_section.png](N12_r1_height_section.png)，由真实source collision数据绘制，`plot_height.py` 显式指定此规范目录；没有先输出到logs再遗漏归档。复用图可见 [N11 r0图](N11_r0_endpoint_geometry.png)、[N11 r1图](N11_r1_endpoint_geometry.png)。完整核对记录为 `D12/archive_audit.json`。

## 3. 输入和保留范围

项目根 `E:\Project\IsaacLab_HARL`。本报告路径缩写：

- `T`：`source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator`。
- `ENV`：`scripts/environments`。
- `D12`：`logs/scan_assignment/20261119_s3_c2_n12_refinement_feasibility/repro`。
- `D11`：`logs/scan_assignment/20261119_s3_c2_n11_endpoint_geometry/repro`。
- `D10`：`logs/scan_assignment/20261119_s3_c2_n10_endpoint_domain/repro`。
- `D9`：`logs/scan_assignment/20261119_s3_c2_n9_reference_design/repro`。

沿用 [N11](LIFECYCLE_MRTA_S3_C2_N11_ENDPOINT_GEOMETRY_AND_LIMITED_REPAIR_REPORT.md)、[N10](LIFECYCLE_MRTA_S3_C2_N10_ENDPOINT_FEASIBILITY_AND_JOINT_DOMAIN_REPORT.md)、[N9](LIFECYCLE_MRTA_S3_C2_N9_REFERENCE_COMMAND_ENDPOINT_CPU_DESIGN_REPORT.md)结果及其实际脚本。D12/support.py只导入现有CPU数学及定点输入；N7 raw按N10已保存byte_start/end与SHA读取必要记录，不全量解码或重跑历史审阅。

起始HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，branch=`main`，index=[]，工作树98项。沿用238项冻结输入保护，纳入D11全部产物、报告及两图的hash。原CSV、50个world goal、工件注册、Scanner/Camera/EE挂载、固定升降六轴URDF、原精确关节域、原余量/精度/控制限制、三机初始Layout-B和请求绑定不变。

没有因图片授权例外而修改任何历史内容；N7/N8/N9/N10/N11全部必要历史保持。新增实现只在D12，生产入口不导入D12。

## 4. r0：可复用隔离接口

实现文件为 `D12/refinement_cpu.py`，未依赖某个机器人编号、task编号、特定关节构型或某条轨迹的放行列表。

### 4.1 输入与输出

```python
snapshot = CollisionSnapshot.from_source(
    body, geometry, authored, expected_file_sha256)

hint = DirectionHint(axis, frame_body, source, snapshot_ids)

result = refine_pair(
    left, right, body_poses, original_result,
    expected_ids=(left.identity, right.identity),
    directions=hints,
    margin=0.002, tolerance=1e-6)
```

| 接口内容 | 实际含义 |
|---|---|
| CollisionSnapshot | shape/body、collision文件hash、scale/origin、几何版本、N7 authored记录及body-local源顶点；顶点以不可变bytes存储，identity覆盖元数据、顶点及bounds |
| expected_file_sha256 | 来自N7 expected/source_hashes；不是读完当前文件后自己生成一个hash就称已授权身份 |
| body_poses | 当前完整world刚体变换；可来自当前actual、FK prediction或reviewer重建；不读取Native getter |
| original_result | 当前原 `pair_separation` 的结果；接口在当前pose与绑定bounds上重算，拒绝旧姿态的PASS或异常数值 |
| DirectionHint | 候选方向、所属body坐标系或world、来源、关联几何snapshot身份；仅提出方向，不携带可继承PASS |
| result.original | 原判据原样保留，不覆盖为新PASS |
| result.fine | status/reason、当前world方向、源几何投影gap、WORLD cube扣除项、剩余gap、候选来源、被忽略的无效hint |
| result.source_status | `SEPARATED_ORIGINAL`、`SEPARATED_SOURCE_ONLY`、`NOT_ESTABLISHED` |
| production_status | 恒为 `UNCHANGED`；本轮接口不自行提升为生产执行资格 |

调用方传入合法旧结果只是数据来源，不会跳过当前验证。姿态、source bytes或expected身份变化会重新核对；缺body、NaN、非法旋转、非当前原结果均返回未建立及具体原因。这里只是隔离CPU数据接口的正确性要求，未新增生产准入条件。

### 4.2 判定过程

1. 核对immutable几何快照与调用方expected身份、当前pose、原margin/tolerance，并重建当前OBB结果。
2. 原OBB可分离时，返回原快速路径，不做源顶点细化。
3. 原OBB不可分离时，将源body顶点变换到**当前**world pose；变换候选方向，对全顶点重算支持值。
4. 单位方向n的证据为：`min(v_right·n) − max(v_left·n) − .004×||n||_1 > 1e−6`。负方向也可测试。仍是每物体WORLD轴向cube扩张.002，不改成欧氏4mm距离条件。
5. 无法证明分离或身份不足时保留原拒绝/未决。无效hint可被忽略；若另一个合法方向提供当前支持证明，才可给出source层分离。

N11四个body-local方向只是本轮传给该通用接口的缓存候选。接口还支持通用当前body轴方向；更强的当前源凸包方向求解器可以作为外部hint提供者。**没有把四个方向或link_4–link_6写成生产白名单。** 缺少方向可能保守地返回未决，不会沿用旧PASS。

### 4.3 源几何与场景绑定的实际程度

已绑定：N7批准的collision文件SHA、原URDF几何归属、`.001`缩放、body-local origin、准确变换后的全部源顶点bytes/hash、原authored路径/body/bounds/point_count/points_local_sha256/approximation字段。

未建立：源顶点与当时Stage每个authored body-local顶点逐项相等。当前只持有authored顶点hash与bounds，未持有能重建全部authoring量化过程的顶点数组；bounds差约1e−8–1e−7 m仅作为诊断记录。接口metadata明确标记 `AUTHORED_VERTEX_EQUALITY_NOT_ESTABLISHED`，没有将bounds接近当作完整绑定证明。

后续最小正式接入需要的具体输入是：在**已有场景author/inspect过程**保存经collider-local→body变换后的不可变collision顶点数组或可校验的精确重建数据，以及其hash/变换身份，使runtime和reviewer使用同一snapshot。`_cr12_mounted_transfer_scene.geometry_snapshot`（235起，249–261为顶点计算和hash记录）已有对应位置，无需本轮另起App；当前scope仅给出接入设计。

PhysX cooking后的简化/量化凸包仍未知。不要求本轮重建cooking，不据此阻断其他CPU工作；但source支持证明不能直接标为Native cooked/contact PASS。

## 5. 具体调用链与最小接入位置

以下定位来自实际源码调用，不是按模块名猜测。文件均相对ENV，行号为本轮现状。

| 角色 | 当前文件/函数及数据流 | 后续最小变更或共用点 |
|---|---|---|
| 当前runtime几何 | `_cr12_multi_robot_runtime.py:_common_geometry`（707起），由`callback`734和`_dispatch`893调用 → `scene.validate_team_candidates` | 继续沿原数据流，无需另建geometry循环；记录共同细化证据 |
| 团队actual/预测组合 | `_cr12_multi_robot_scene.py:validate_team_candidates`（157起）构造actual/FK midpoint/endpoint和混合peer组合 → `validate_slot_geometry`127 | 当前body poses和原phase/profile传入统一下层；peer流程不改 |
| 单机共享检查 | `_cr12_mounted_transfer_scene.py:validate_current_geometry`407 → `_cr12_runtime_support._check_geometry`432 | 提供身份绑定的snapshot/hint provider，在原OBB无法分离的分支调用统一`refine_pair`；carrier/ground/envelope保持原角色 |
| 原AABB/OBB逻辑 | `_cr12_runtime_support.py:_check_geometry`290；`_cr12_collision_refinement.py:pair_separation`92 | 保留现有AABB快速路径、原相邻例外、原profile开关；只在原细化仍不能分离时追加source/authored支持证据 |
| 单slot prediction | runtime `_begin_arm`855绑定 `_cr12_multi_robot_control.make_prediction_guard`21 → mounted `validate_positioning_prediction`456 →同一个`validate_current_geometry` | 共用相同refiner，不在prediction旁边复制一套判据 |
| M3独立numeric reviewer | `_cr12_multi_robot_numeric_review.py:NumericSourceSink.consume`309–314对`m2_common_geometry`重新调用同一个`validate_team_candidates`，再比较完整结果 | 用相同snapshot与当前重建poses复算；不能信任录制的细化PASS |
| reviewer context重建 | `_cr12_multi_robot_review.py:consume`242–255读`m2_native_context`、重建model/envelope/profile | 增加同版本collision snapshot的重建/身份字段；与runtime `_initialize_team`619附近记录对齐 |
| 其他已存在prediction复核 | `_cr12_arm_positioning_supervision.py:prediction_checks`82调用mounted两点函数 | 同一shared函数改动可保持其语义；本轮未把该legacy入口误称为当前M3事件消费者 |
| profile来源 | `author_mounted_scene`把scenario.identity置入每机context；`validate_slot_geometry`取context scenario profile；mounted仅在原DEMO_PROFILE启用refine | 不把新细化自动扩展到其他profile或相邻例外 |

需特别保持的差异：runtime `_check_geometry` 的AABB快速分支与离线 `GeometryGuard.inspect` 的接近边界处理并非逐字同一实现；不能直接把整个runtime检查替换为离线Guard而暗中收紧近零gap条件。最小接入应保留每个入口的原快速路径，仅复用“原OBB拒绝后的细化”接口。现有调用链中的原错误类别、min_z返回契约以及记录的细化证据需要一并适配，不能只改一个布尔值。

实际最小生产改动清单是：通用refiner进入正规源码模块；场景snapshot author/序列化/review重建；shared geometry fallback及evidence；显式几何版本/配置身份。runtime/prediction/reviewer继续共用shared链。**本轮均未写入生产文件。** 本轮未重放真实prediction混合队列，也未测试全部生产异常传播；这些属于正式接线验证。

## 6. r0 完整旧轨迹和正反例CPU对照

`validate_refinement.py`使用D11已保存9155行actual-q trace，不再运行控制器；原r0基座、q1、真实goal、actual/previous差异、控制/稳定/保持结果不变。

| 对照 | 实际结果 |
|---|---|
| N11 r0全轨迹当前OBB分离 | 4830行，`SEPARATED_ORIGINAL` |
| N11 r0原OBB拒绝 | 4325行，原结果保留；全部`SEPARATED_SOURCE_ONLY` |
| 细化最小剩余支持gap | .013703196772 m，step3814；与N11逐顶点证据一致 |
| N11 r1已知源交叉反例 | q1/final actual的AGV–link_2、elevate–link_2共4例，全部保留`NOT_ESTABLISHED` |
| 额外接口/语义控制 | 11项通过 |

11项包含错误expected几何身份、修改vertices后试图沿用旧identity、旧OBB PASS用于新姿态、NaN当前pose、NaN原结果、篡改margin、斜向cube margin语义、合法斜向分离、相同cache在新重叠姿态不可放行，以及原1e−6 tolerance的两侧。

其中斜向对照明确验证：几何投影gap虽大于4mm，仍可能小于 `.004×||n||_1`，必须不放行；没有将原cube margin替换为欧氏4mm。source层“未建立”可能是真交叉，也可能只是候选方向不足；接口不会把负gap解释为穿透深度。

4个r1反例即使使用来自r0的旧方向候选，也必须在当前r1顶点上重新计算，不能继承r0通过。当前source bytes和pose hash、方向来源及反例详细结果见 `refinement_validation.json`。

本轮只是细化层对照；原完整9155步控制与601样本稳定段、481样本reached后保持结果复用N11，不把重放几何描述成新增Native或新增控制执行。

## 7. r1：不依赖旧分支的低目标限制

### 7.1 正确frame与高度关系

t1 canonical Scanner world goal仍是位置 `[-4.11689065144,-.07981835836,.5477609104] m`、Rz(+90°)。`T_ES`只有旋转，因此EE与Scanner原点重合，EE朝向为world Rz(−45°)，工具z轴近乎竖直。原CPU AGV z=.053000390530 m，EE目标高于AGV原点约 **.494760520 m**；不是图中任选的局部坐标。

肩部相对AGV为 `[.105,0,1.412] m`，上臂/前臂长 .76/.54 m，腕横移 .15 m，工具轴向 .123 m。令β=q2+q3，y4是q4后的单位y轴、z_tool是工具z轴。在AGV系中完整链满足：

```text
z_E = 1.412 + .76*cos(q2) + .54*cos(beta)
      - .15*(y4·e_z) + .123*(z_tool·e_z)
```

这是全链关系，未令q4=0或固定β。由于y4垂直于工具z轴，对完整目标姿态容差δ有 `|y4·e_z|≤sinδ`、`z_tool·e_z≥cosδ`；结合 `cosβ≥−1` 和原位置容差2mm：

```text
cos(q2) <= [z_E_goal + .002 - 1.412 - .123*cos(delta)
             + .54 + .15*sin(delta)] / .76
          = -0.654715543244  （水平AGV，delta=.25°）
|q2| >= 130.898084456°
```

使用N10实际微小基座倾角约9.55e−7 rad，在当前AGV frame以 `δ_eff=δ+tilt` 和完整T_BE重算，约为 **130.898039500°**，差异很小。这里不把名义水平基座公式无条件推广到任意3D基座姿态。

这说明即使让q4和腕部角度自由，完整近竖直工具目标也限制了腕横移能提供的高度变化（仅约0.65mm量级）。前臂最大下探后，上臂仍必须下降约0.498m。world XY平移不能消除这个高度约束；水平yaw主要改变AGV局部占据与弯臂方位，也不会凭空改变目标高度。改变q1、q2符号和构型分支可能改变与实物外形的干涉，仍需检查全部几何。

### 7.2 源几何截面与未成立的全局推断

由真实AGV source collision凸包取 AGV z=1.16m 截面；在link_2源凸包内取诊断杆点族 `[0,.19,s]`。按上述肩角下界与原J2上界，s约在 `.256843–.384900 m`，最大水平半径约 `.347482 m`。

该全方位圆**不是完全包含在AGV凸包内**：最大halfspace值约 +.056339m。因此不能用“存在一个对所有方位都在AGV内部的杆点”证明全局干涉。这个失败的包容论证也如实保留。单个杆点在截面外，更不代表有厚度、有其他连接部件的整个link_2无碰撞。

![r1真实source凸包截面、高度界和侧向候选](N12_r1_height_section.png)

图中的圆是诊断上界，蓝色是实际source collision凸包截面，单位和坐标均为AGV系；不是Native碰撞截面。已有N11前向杆点以及两项新侧向杆点都可在该截面外，但完整源面检测仍找到其他位置的交叉。这正是不能用一个中心点或一张图替代全几何检查的原因。

## 8. r1 两项新候选及结果

根据AGV斜顶面的实际法向，令link_2诊断截面点朝 +Y / −Y 方向，从原主要前向下垂改为侧向绕开斜顶。候选改变q1和实际连杆方位，再按完整FK反求执行站位XY；高度、基座yaw、原goal和挂载不变。β取原精确域内近π位置，以减少该族必要的肩部下垂；这是两项候选的构造选择，不是限制完整自由度分析。

每项只一次定向seed求解，均3次函数评估；没有添加随机seed或同类微小平移批次。完整q、float32 q、solver状态和所有非相邻失败对保存在r1_candidates.json。

| 量 | lateral_roof_positive_y | lateral_roof_negative_y |
|---|---|---|
| 相对N10执行站位XY变化 m | `[+.153424434,-.649039010]` | `[+1.100038545,+.229923219]` |
| 新AGV XY m | `[-4.695198017,-.519299858]` | `[-3.748583906,.359662371]` |
| 主要q1/q2/q3 rad | `.982737696 / 2.294878673 / .737421678` | `-2.158854910 / 2.294881008 / .737416985` |
| q5/q6 rad | `-3.032301298 / -1.768137227` | `-3.032297046 / 1.373457580` |
| float32真实goal误差 m / rad | `4.7560e−8 / 1.7612e−7` | `1.2720e−7 / 7.9850e−8` |
| 原精确关节域、2mm/.25° | 通过 | 通过 |
| 原终点非相邻未分离对 | 8组 | 11组 |
| 工件source-box | 通过 | 通过 |
| 源碰撞面反例 | AGV–link_2交叉 | AGV–link_2、link_5、link_6、Scanner及其他对交叉 |
| 长控制递推 | 不运行 | 不运行 |

代表交点均为world米坐标：

- +Y候选 AGV–link_2：`[-4.607703254,-.119299101,1.112499925]`。
- −Y候选 AGV–link_2：`[-3.629674613,.055368150,1.173751632]`。

两候选共7个保存的三角面横穿见证，边插值与三角面重心插值重新构建一致到1e−10m以内。+Y的elevate–link_2还存在source凸包交叠但未找到该算法的横穿面见证，标为未决，未将“没找到交叉”误作分离。其他失败盒中有能证明精细分离的对，也未因此覆盖真正交叉的对。

两项候选可由原站位字段表达（仅XY变化、yaw/高度不变）；但已在终点排除，未运行路线长验证、控制递推或为其编造request/H预算。第二项平移已约1.124m，仍未消除源干涉，停止继续扩大站位搜索。

### 限制与研究选择

本轮新增证据支持：低目标和完整近竖直工具姿态使上臂下探要求很强；仅调XY或在已评估弯臂方位间转换，未能消除源几何干涉。完整q4/β自由度未在高度分析中冻结，但只对两个有几何依据的新具体构型做了终点求解；没有穷尽所有构型、yaw或姿态容差边界。

不能由此宣布t1全局不可达。若继续，应先审阅完整姿态约束下的剩余构型/局部yaw自由度，以及此低目标与固定升降模型是否在研究设计上匹配。任何目标、挂载、升降或模型调整都属于另行研究决策；本轮没有提出直接替换t1、缩小碰撞体或禁用Pair。

## 9. 控制、资源和后续实施边界

r0候选未改变，复用N11的70.291667s参考弧、71.291667s含桥接reference、76.291667s定位窗口，以及原actual/previous差异与稳定保持结果；本轮没有必要重跑相同控制或重算相同预算。N11的H=11076/K=923仍含r1/r2旧值占位，**不是已成立的M3可执行预算**。r1没有合格候选，因此没有新的可执行request/H/source/Physics/carrier推导；r2未验证状态保留。

可进入最小生产实施审阅的具体部分：r0统一接口、source快照身份及正反例CPU验证、shared geometry fallback调用点、runtime/reviewer一致序列化方案。仍需在明确接入授权中补齐authored精确顶点绑定和生产异常/证据链对照，不能直接将`SEPARATED_SOURCE_ONLY`当生产PASS。

仍需研究/场景决定的具体部分：r1在固定目标/升降/姿态条件下的剩余无干涉构型。当前不应因r0接口成熟而启动M3 Native，更不能声称三首请求闭环或C2完成。

原速度、watchdog、关闭合同和充分覆盖的cap不变；ARM_POSITIONING运输包络保持诊断角色，不增加忽略碰撞对或永久静态Mask。

## 10. 复现和结束核查

在项目根执行，解释器 `C:\isaacenvs\isaac45_harl\python.exe`：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n12_refinement_feasibility/repro/archive_audit.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n12_refinement_feasibility/repro/validate_refinement.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n12_refinement_feasibility/repro/r1_height.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n12_refinement_feasibility/repro/r1_lateral.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n12_refinement_feasibility/repro/plot_height.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n12_refinement_feasibility/repro/finalize_n12.py'
```

依赖本机ignored logs中的N11/N10/N9脚本与紧凑trace，以及已有N7定点记录；fresh checkout不自带全部输入。没有创建无关ZIP、完整raw副本或新全项目归档。

新增本主报告、一张截面图及D12隔离脚本/紧凑结果；已有文件仅导航新增本轮入口，旧正文按字节保留。N11两图及报告没有修改。结束核对：238项冻结输入与N7–N11必要历史不变，HEAD/branch/index保持，工作树98→100项仅增加本报告和新图；脚本AST、接口正反例、三角见证、图片实际位置/链接、`git diff --check`及cached check通过。实际保护记录在D12/preservation_check.json。

完成后停止，等待GPT审阅；不自动接线生产、启动Native、进入C3或提交Git。

## 辅助证据对应

| 结论/检查 | 文件 | 定位 | 限制 |
|---|---|---|---|
| 图片真实规则、唯一副本、hash与链接 | D12/archive_audit.py、archive_audit.json | applicable_rules、images/action | 已合规，无搬迁，无历史改写 |
| 可复用CPU细化接口 | D12/refinement_cpu.py | CollisionSnapshot/DirectionHint/refine_pair | 隔离实现，不是生产入口 |
| 完整r0旧轨迹和正反例 | D12/validate_refinement.py、refinement_validation.json | counts、snapshots、semantic_tests、r1 counterexamples | source-only；原4325拒绝保留 |
| 全姿态高度下界 | D12/r1_height.py、r1_height_analysis.json | full_orientation_identity、cos_q2_upper、actual_base bound | 不是全局碰撞不可达证明 |
| 新候选和完整终点检查 | D12/r1_lateral.py、r1_candidates.json | base/shift/solution/original/fine | 两项排除，不跑长控制 |
| 截面图与新交叉见证复核 | D12/plot_height.py、r1_checks.json；本目录N12_r1_height_section.png | section_points、reconstructed_crossings | 单点/图不能替代完整几何 |
| r0原控制及图 | D11/prototype_results.json、r0_preferred.npz、trajectory_geometry.json、trajectory_refinement.json；N11两图 | 9155 actual边界、原OBB与源支持 | 本轮复用，不冒充新运行 |
| 调用链依据 | 第5节ENV文件/函数/行号 | current/prediction/reviewer共享链 | 只读，无生产接线 |
| 历史与工作区保护 | D12/support.py、baseline.json、finalize_n12.py、preservation_check.json | history/frozen/status/diff_checks | Git只读，旧导航正文保持 |
