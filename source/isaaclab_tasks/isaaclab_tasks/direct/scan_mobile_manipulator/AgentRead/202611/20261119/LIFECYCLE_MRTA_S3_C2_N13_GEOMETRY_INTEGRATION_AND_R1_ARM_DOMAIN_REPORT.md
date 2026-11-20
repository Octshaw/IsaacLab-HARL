# S3-C2-N13 — 共享几何细化生产接线与 r1 前段可行域分析

日期：2026-11-19，Asia/Shanghai。状态：**最小生产几何接线及针对性CPU验证完成；r1前段有限采样无支持候选；停止等待GPT审阅。**

## 1. 本轮结论

| 主线 | 本轮实际推进 | 仍未成立 |
|---|---|---|
| r0生产接线 | 新增正规源码模块，修改4个现有生产文件；接通场景顶点快照、共享self几何fallback和reviewer重建；已有actual/prediction消费者共用该链 | 未将N9控制方案、N11站位/终点及预算整体部署；没有Native执行 |
| r0 CPU验证 | 正式共享self/ground检查重放9155行旧CPU轨迹；原4325次OBB拒绝诊断保留，新顶点支持证据全部成立；真实消费者的5组通过状态、1组拒绝状态一致 | 不是完整场景全PASS：第3167步原carrier–link_2检查仍拒绝，未修改该判据 |
| r1前段 | 确认link_2相对AGV/elevate仅依赖q1/q2；在原关节域及精确必要高度域中检查270个前段点，未找到所检查全部前段对均分离的点 | 不等于连续域不可达；未生成完整新候选、未进行新长控制递推 |
| 保护与范围 | 旧hash清单和历史证据不改写；4项当前生产源码按本轮授权记录前后身份，其余旧冻结输入保持 | 不能再沿用“生产修改=0”，旧版本验证不能自动覆盖本轮新源码 |

App/Kit/Native Physics/getter/Capture新增=0，训练/优化/checkpoint操作=0，Git写操作=0。没有安装依赖、切换后端、进入C3、改原目标/挂载/升降/Pair集。

## 2. 规则、输入和产物位置

实际适用 [AgentRead/AGENTS.md](../../AGENTS.md) SHA256仍为 `26c5eecbd8296fd9ee8588c2b837aa6fba23789c1708eade6c3848c7f3a60832`，与N12核查一致。本轮未重复全项目规则扫描。第8.1节允许少量正文图随报告置于规范月/日目录；N11两图未移动、未重绘、未改引用。本轮结果用公式及表格即可解释，未新增图片。

仓库根 `E:\Project\IsaacLab_HARL`。以下缩写均相对仓库根：

- `ENV`：`scripts/environments`。
- `T`：`source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator`。
- `D13`：`logs/scan_assignment/20261119_s3_c2_n13_geometry_integration/repro`。
- `O13`：同一topic下的 `attempt_01`，保存本轮JSON和N13专属小补丁。
- `D12`：`logs/scan_assignment/20261119_s3_c2_n12_refinement_feasibility/repro`。
- `D11`：`logs/scan_assignment/20261119_s3_c2_n11_endpoint_geometry/repro`。

前置报告：[N12接口与低目标分析](LIFECYCLE_MRTA_S3_C2_N12_GEOMETRY_REFINEMENT_AND_R1_FEASIBILITY_REPORT.md)、[N11终点几何与有限修正](LIFECYCLE_MRTA_S3_C2_N11_ENDPOINT_GEOMETRY_AND_LIMITED_REPAIR_REPORT.md)、[N10精确域](LIFECYCLE_MRTA_S3_C2_N10_ENDPOINT_FEASIBILITY_AND_JOINT_DOMAIN_REPORT.md)、[N9控制原型](LIFECYCLE_MRTA_S3_C2_N9_REFERENCE_COMMAND_ENDPOINT_CPU_DESIGN_REPORT.md)。

重用N11紧凑trace、N10/N9定点输入及N7既有byte_start/end引用；没有全量重解码N7 raw或重跑完整历史审阅。原50个world goal、CSV、工件注册、全部安装关系、固定升降模型、原精确关节域/余量、原2mm/.25°精度、三机初始Layout-B、robot/task绑定保持。

基线HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`、branch=`main`、index=[]，工作树100项，均在修改前记录于O13/baseline.json。

## 3. 实际生产修改与显式版本

| 文件（相对ENV） | 必要修改 |
|---|---|
| `_cr12_authored_collision_refinement.py`，新增 | `CollisionSnapshot`、`DirectionHint`、`refine_pair`、生产方向提供者、快照打包/重建及轻量`RefinementContext` |
| `_cr12_mounted_transfer_scene.py` | 正常场景初始化中提取精确body-local顶点；保存快照；共享检查传递refiner及细化证据；可从序列化context一次性恢复 |
| `_cr12_runtime_support.py` | `_check_geometry`原OBB未分离后的可选fallback；旧AABB/OBB、ground、相邻例外、异常类别及float返回保持 |
| `_cr12_multi_robot_scene.py` | 仅新建明确Layout-B场景时传入新配置；geometry contract显式记录版本、方向提供者、profile及scenario身份 |
| `_cr12_multi_robot_review.py` | `NativeAndNumericSink.consume`从记录的context恢复不可变快照，再交给既有numeric共享检查 |

生产Runtime、默认配置、reviewer均不导入logs/repro。新增常规CPU测试位于 `source/isaaclab_tasks/test/test_cr12_authored_collision_refinement.py`；历史trace测试驱动位于D13。

新版本为 `authored_body_vertex_support_v1`，方向提供者为 `current_hull_normals_then_world_cube_support_lp_v1`。新场景启用范围明确限定为：

- `cr12_layout_b_m3n50_probe_v1`；
- `cr12_layout_b_m3n50_first_requests_v1`。

同时保留原DEMO_PROFILE限制，适用范围为 `NONADJACENT_SELF_OBB_UNRESOLVED_ONLY`。不是给全部旧profile加开关；也未改变原运输包络、carrier、ground、工件或跨机器人检查的角色。版本与配置作为新geometry contract/context数据记录；旧scenario任务身份、控制配置和预算未改写。

## 4. authored快照生成、序列化与恢复

### 4.1 正常初始化提取

`geometry_snapshot(stage, info)`仍读取当前composed Mesh points，并计算：

```text
T_body_collider = inverse(T_world_body) @ T_world_collider
vertices_body = mesh_points @ R_body_collider.T + translation_body_collider
```

新纯CPU边界 `CollisionSnapshot.from_mesh_points`接收原始points和此变换，恰好施加一次。collider局部变换可含实际scale；后续body poses必须是原检查要求的刚体变换。消费者直接使用body-local vertices，不再次施加URDF scale/origin。

每shape保存：collider path、body名及body path、physics scene path、profile、版本、原始points dtype、body-local float64 dtype/坐标系、collider→body矩阵、point count、approximation、来源、顶点bounds、原OBB enclosure bounds，以及顶点bytes/元数据身份。

原OBB bounds单独保留：原快速判据仍使用原info中的bounds；新顶点自身的bounds是独立记录，不能因其略有量化差异而静默更换旧快速路径。正式细化直接使用本次实际authored顶点，**不要求源OBJ与authored顶点逐项相等**。

### 4.2 精确记录与独立重建

body-local `<f8` bytes以base64序列化，另存SHA256。shape identity覆盖path/body、元数据、顶点bytes hash和原bounds；context identity覆盖显式配置与快照记录。恢复后数组从不可变bytes读取，不能原地修改。

新字段位于既有geometry/context初始化记录内；现有`m2_native_context`已经序列化geometry，所以无需修改runtime事件循环。reviewer直接解码所记录bytes，验证shape/context身份及body/path/bounds关联。没有从当前源文件补造旧authored数组。

快照在初始化/readback与context中记录；逐步证据仅含context/shape身份、当前pose hash、原OBB结果、当前分离方向和支持gap，不重复写全部顶点。本轮source fixture的单机器人JSON快照约534,498 bytes，三机器人约1.60 MB；这是fixture体量，不能视为未来实际USD点数的测量。

### 4.3 本轮实际验证等级

| 数据 | 真实来源 | 本轮用途 |
|---|---|---|
| 非平凡局部旋转/缩放/平移测试 | 人工构造的CPU接口fixture | 验证转换一次、dtype、exact byte roundtrip、元数据篡改拒绝 |
| CR12几何fixture | 现有collision源文件及原URDF origin/scale | 通过同一提取/序列化边界，测试正式共享链 |
| N11轨迹 | 已保存的旧CPU actual-q模型trace | 重放9155个离散状态，不是新控制执行 |
| N7旧geometry | 已有hash/bounds/point count | 继续保留旧信息；没有完整authored数组，不补造 |
| 未来实际authored快照 | 正常场景初始化从当前Stage读取 | 提取代码已接线；本轮没有启动USD/Kit/App读取实际新数组 |

本轮验证了提取数学边界、序列化/恢复和消费者接线，未执行真实USD读取入口。即使未来取得authored顶点，其支持证据也不是PhysX cooked hull、Native contact或连续swept验证。

## 5. 共享检查与正式方向来源

### 5.1 原快速路径保留

`_check_geometry`继续按原逻辑：原AABB没有严格正交叠时直接通过；有交叠且原profile允许时运行原OBB；原OBB仍拒绝才尝试新refiner。未用离线`GeometryGuard`整体替换该函数。

因此原AABB恰好接触与原OBB tolerance附近的历史差异仍在；新增测试专门检查该边界。原相邻部件例外没有变化。ground和carrier检查未转给新refiner。

细化需要的数据失效时，只是不能用该细化放行原拒绝；不因为缺少snapshot而取消一个原快速路径已经证明的分离。旧context没有新增字段时输出结构也保持原样。

### 5.2 可执行的方向提供者

正式代码不依赖N11四个手工方向：

1. 从当前绑定顶点构造源/接口凸包面法向；只缓存不可变局部法向，用当前body pose转到world。
2. 对候选方向逐个计算当前全部顶点支持值，找到充分证据即可停止；不是继承cache PASS。
3. 若面法向未证明分离，解一个有限维线性规划，寻找扩大后凸包的支持方向。约束为`||n||_1≤1`，目标含原WORLD cube的L1支持项。
4. LP只提供方向。无论solver是否成功，都必须由全部当前顶点重新计算单位方向下的支持值，才能通过。

最终条件保持：

```text
min(v_right · n) - max(v_left · n) - 0.004 * ||n||_1 > 1e-6
```

没有改成欧氏4mm距离，没有额外的距离、速度或时间阈值。方向hint的body/world解释、来源、快照身份明确；旧identity不匹配的hint不用于证明。部件对、某条轨迹及历史姿态都不是放行白名单。

原结果与细化结果分别记录。若发生细化，`original_collision.status`标记`OBB_UNRESOLVED_REFINED`；细化记录中的`original.separated=False`仍保留。顶层几何能否PASS还取决于其他原检查。无法分离只标记未建立/未决，不把负支持gap当穿透深度。

### 5.3 实际消费者

| 入口 | 实际共用链 |
|---|---|
| runtime `_common_geometry` | `validate_team_candidates` → `validate_slot_geometry` → `validate_current_geometry` → `_check_geometry` |
| 团队actual与预测 | 每机actual、FK midpoint、endpoint；各机器人对的3×3混合组合继续用原逻辑 |
| 单slot `make_prediction_guard` | `validate_positioning_prediction` →同一个`validate_current_geometry`，原midpoint/endpoint保持 |
| 独立numeric reviewer | `NumericSourceSink`对`m2_common_geometry`重新调用`validate_team_candidates`，完整结果比较 |
| reviewer context恢复 | `NativeAndNumericSink.consume`恢复snapshot；共享检查也支持序列化context首次使用时恢复 |

没有必要复制一份prediction/refinement实现，也没有修改numeric reviewer的比较算法。对同一重建输入保持精确比较；单slot与team路径可能分别使用base及`carrier @ inverse(carrier) @ base`，造成浮点舍入差，所以不同路径的pose hash不要求相等，但判定及支持gap应一致。相关CPU检查比较判定及1e−12以内的数值差；该数值仅用于测试舍入，不是新执行阈值。

## 6. CPU验证结果及保留的拒绝

### 6.1 测试范围

| 检查 | 结果 |
|---|---|
| 新常规接口测试 | 5项通过：转换/序列化、当前身份/姿态/旧cache、margin/tolerance、原Runtime AABB边界、缺失/损坏新数据 |
| 既有collision refinement测试 | 20项通过，未修改旧测试预期 |
| 既有multi-robot numeric reviewer测试 | 4项通过，synthetic ports，不启动Native |
| 真实runtime `_common_geometry`方法、团队组合、prediction callback、reviewer context重建 | 5组通过状态与1组拒绝状态按同一语义处理 |
| M3混合检查 | 每个通过状态27个跨机器人mixed组合；保留当前carrier运动和joint command组合方式 |
| reviewer篡改反例 | 修改录制result后，独立重算比较拒绝 |
| N11已知源面交叉 | 4例均不能被新细化放行 |
| N12新侧向候选已知源面交叉 | 7例均不能被新细化放行 |
| 旧context/profile、缺失/损坏snapshot | 旧快速路径/结果结构保留；新数据不完整不能清除原OBB拒绝 |

旧日志兼容验证采用既有定点context和synthetic/CPU事件，不重跑整份N7历史审阅。未宣称本轮重新验收了所有旧日志。

### 6.2 全部9155行的正式self/ground重放

| 项目 | 结果 |
|---|---|
| 原快速路径通过 | 4830行 |
| 原OBB拒绝 | 4325行，诊断保留 |
| 4325行新顶点支持 | 全部成立 |
| 正式共享self/ground分支 | 9155行均通过 |
| 实际选中方向的最小剩余支持gap | 1.480736746091102e−6 m，step3333 |
| 最低原arm enclosure z | .864892402700 m |

此次方向提供者在第一个充分证据处停止，因此最小证书gap不同于N11/N12优化/缓存方向的13.7mm。二者不是同一方向的距离估计，不能将本轮较小证书gap解释成真实几何距离变小。原严格`>1e−6`条件未改变。

旧trace SHA256=`a04e7733e8054cbc7b76b2c4486b5da2fc769802d1839ea7dcec5790671eb2d5`。本轮未重跑9155步控制，也未改actual/previous初态或原稳定/保持结果。

### 6.3 完整消费者必须保留carrier拒绝

代表状态step1、2184、3814、7554、9155的完整消费者检查通过。step3167的原carrier shape与link_2包围盒检查仍拒绝：原geometric axis gap约−.004051328m，扣原接触余量后约−.008051328m。

该状态新self细化能够支持腕部顶点分离，但不能覆盖carrier拒绝。actual、两点prediction及团队runtime/reviewer路径均保留此失败。**没有把全部9155行self/ground通过写成完整场景通过。** 这是当前有限测试已经发现的具体未完成项，不能据此直接运行r0 Native；是否属于carrier代理假阳性也未在本轮新增分析范围中证明。

测试过程的两次定向修正均保留原因：首次跨路径比较把浮点pose hash误作应逐字相同，修正为判定/支持量比较；随后真实完整链暴露上述carrier拒绝，改为检查一致拒绝而非改生产判据。最终测试不掩盖该失败，也未修改历史结论。

## 7. r1前段依赖与精确必要域

### 7.1 实际URDF链

| 关节 | parent→child | 固定origin xyz m | axis |
|---|---|---|---|
| joint_1 | agv→link_1 | `[.105,0,1.0620000000000001]` | `[0,0,1]` |
| joint_2 | link_1→link_2 | `[0,0,.35]` | `[0,1,0]` |

两个固定origin的RPY均为0。因此：

```text
T_AGV_link2 = Trans(.105,0,1.062) Rz(q1) Trans(0,0,.35) Ry(q2)
```

AGV、elevate、base_link三项collision都属于固定的agv刚体；elevate origin为`[0,0,.314]`，base_link origin为`[.105,0,1.062]`。link_2 collision origin为0，缩放沿用原`.001`。原例外只包含同aggregate及相邻body；agv–link_2是非相邻对，未被排除。

实际FK改变q3–q6后，link_2相对AGV矩阵差为0。共同刚体移动也不改变其相对变换。严格说，原WORLD cube margin的方向投影会随共同yaw改变，但未扩张实体的内部相交关系不变；共同平移不会修复自碰撞。停车位置只有通过改变满足目标的关节构型，才可能影响该关系。

### 7.2 满足原终点的必要下探条件

继续由原t1 world goal、EE/Scanner关系和N10实际AGV微小倾角重算，不硬编码130.898°。完整姿态关系仍为：

```text
z_E = 1.412 + .76 cos(q2) + .54 cos(q2+q3)
      - .15 y4_z + .123 z_tool_z
```

在原2mm、.25°容差及实际基座假设下，使用工具姿态限制而非令q4=0，得到：

```text
cos(q2) <= -0.6547149501610531
|q2| >= 2.2846017736821738 rad = 130.89803950009062°
```

原含余量后的float32可表示域：q1约`±3.034299612045288`，q2约`±2.947099447250366`。本次前段分析使用上述两个q2必要终点区间与完整原q1域的交集。该条件只用于此目标的终点候选筛选，**不要求轨迹所有状态满足此下界**，没有写入Runtime阈值。

实际source collision厚度保留：link_2局部bounds约为`[-.092603,.099999,-.098049]`至`[.092557,.283492,.836162]`米。车体source最高z=1.1875m，elevate最高z约1.186500m；低目标强迫上臂向这些高占据区域下探。检查使用全部源顶点支持，不用中心线或截面点代替实体。

## 8. r1有限前段检查及下一项研究选择

确定性样本为27个q1值（原域25点加N12两项有依据的侧向角），每个符号的q2必要区间各5点，共 **270点**。仅检查AGV/elevate/base_link–link_2三组前段关系；q3–q6虽在FK输入中填0，但下游几何不参与此阶段排除。

| 源顶点支持检查 | 已证明分离的点数 | 未建立分离的点数 |
|---|---:|---:|
| AGV–link_2 | 0 | 270 |
| elevate–link_2 | 0 | 270 |
| base_link–link_2 | 96 | 174 |
| 三组同时支持 | 0 | 270 |

“未建立”不直接写成三角面穿透。对诊断支持分数最高的两个未决代表点额外运行已有源几何见证算法：

| q1 / q2 rad | AGV–link_2 | elevate–link_2 |
|---|---|---|
| −1.7700081070264182 / +2.2846017736821738 | 有源三角边穿面见证；源凸包公共内球半径约.0311794m | 源凸包公共内球约.0141891m；未找到横穿三角面见证 |
| +1.7700081070264178 / −2.2846017736821738 | 有源三角边穿面见证；源凸包公共内球半径约.0311987m | 源凸包公共内球约.0142053m；未找到横穿三角面见证 |

公共球数据是源凸包交叠证据，不是实际网格穿透深度，更不是Native接触。两个AGV交点用边参数/三角重心坐标再次重建核对；其他采样点没有据此补写交叉见证。

这次结果比旧“完整IK候选失败”进一步定位了问题：在已检查的必要终点域内，前段本身尚未取得支持，不是仅因临时腕部/Scanner构型错误而被排除。后续调q3–q6无法改变同一q1/q2下这组相对几何。

没有取得前段候选，因此完整IK/执行站位新候选数=0，新控制递推=0，新路线/预算推导=0；没有对明显受前段干涉约束的点继续跑长控制。

未覆盖的是连续采样单元内部、进一步有依据的局部连续前段分析，以及原允许的其他基座yaw所对应的margin方向和完整目标耦合；没有完整全域图或全局不可达证明。下一项有意义的研究选择应先决定是否继续围绕q1/q2必要域进行连续前段分析，或讨论原低目标、固定升降和车体模型的匹配。若考虑改变目标、模型/升降或安装，其研究含义与当前固定任务不同，须另行明确；本轮没有执行这些修改或永久禁用Pair。

## 9. 版本保护与复现

4个授权修改的当前生产文件均在旧238项清单内。本轮不改写旧清单：`source_audit.py`按本轮精确编辑恢复内存中的修改前文本，逐项验证与起始hash相同，再生成`production_N13_only.patch`和前后hash表。补丁只包含N13变化，避免把此前未提交工作算成本轮修改。

旧238项中，4项当前源码是明确授权变化，另外234项保持；历史报告、N7–N12必要产物和旧冻结副本保持。HEAD/branch/index不变。导航仅前置本轮入口，旧正文按字节保留。没有Git暂存、提交、reset/checkout/clean/stash等写操作。

项目根、解释器 `C:\isaacenvs\isaac45_harl\python.exe`，本轮入口如下：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_authored_collision_refinement.py -v
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_collision_refinement.py -v
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_multi_robot_numeric_review.py -v
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n13_geometry_integration/repro/verify_integration.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n13_geometry_integration/repro/r1_front_domain.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n13_geometry_integration/repro/source_audit.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B 'logs/scan_assignment/20261119_s3_c2_n13_geometry_integration/repro/finalize_n13.py'
```

`verify_integration.py --consumers-only`只运行消费者检查，供本轮接线局部补充验证使用；完整9155行重放没有在每次文档修改后重复运行。r1网格运行期间的早期方向实现枚举所有候选法向，后续r0性能整理在首个充分证据处停止；这只影响成功点选取证书，270点全部未取得前段整体支持的结论未改变。失败的AGV/elevate对仍检查全部法向/LP；保留实际分析输出，没有回写成全域证明。

正式测试不依赖dated repro；历史轨迹及r1分析入口依赖本机ignored logs中的N11/N10/N9及N7定点记录，fresh checkout不自带这些输入。依赖现有NumPy/SciPy/trimesh，未安装升级。源码语法、本轮链接、原输入保护与`git diff --check`/cached check完成记录于O13/preservation_check.json。

## 10. 审阅边界与下一步

r0可审阅的具体交付为：新几何版本、正常author提取与context记录、精确重建、生产方向来源、统一fallback以及CPU消费者对照。仍待未来授权Native正常初始化取得实际authored数组，并验证真实执行；当前carrier拒绝及未整体接入的控制/站位/预算必须保留，不宣称r0完整生产通过。

r1需要先解决前段避碰与原低目标必要域的交集问题；本轮没有可交给完整控制的候选。r2未验证，旧含r1/r2占位的聚合预算没有升级为M3可执行预算。

完成本报告和导航后停止等待GPT审阅。没有三首请求闭环、M3 Native Ready或C2完成结论，不自动启动Native、扩大生产修改、进入C3或提交Git。

## 辅助证据对应

| 事项 | 文件 | 定位与限制 |
|---|---|---|
| 正式接口与方向来源 | ENV/_cr12_authored_collision_refinement.py | snapshot、candidate_directions、refine_pair、restore_context；非cooked/contact证明 |
| 实际生产接线 | 第3节4个现有文件 | author、shared fallback、geometry contract、review context |
| 本轮专属差异和前后身份 | O13/production_changes.json、production_N13_only.patch；D13/source_audit.py | 基线preimage逐项匹配；不覆盖此前工作 |
| 常规CPU测试 | source/isaaclab_tasks/test/test_cr12_authored_collision_refinement.py | 5项；人工fixture，无新USD/App |
| 消费者一致与11个反例 | D13/fixtures.py、verify_integration.py；O13/integration_checks.json | runtime方法、单slot、M3 mixed、reviewer、旧context；source fixture |
| 全离散self/ground重放 | O13/trajectory_replay.json | 9155行、4325原拒绝；完整场景另有限制 |
| r1前段分析 | D13/r1_front_domain.py；O13/r1_front_domain.json | 270点、依赖链、必要高度界、2个代表源面见证；非连续域结论 |
| 历史/输入/导航保护 | D13/support.py、finalize_n13.py；O13/baseline.json、preservation_check.json | 4项当前源码授权变化，其余保护；App/Native/训练/Git写操作=0 |
