# CR12 定位后保持与 Camera 采集：最小接入方案及 CPU 验证

日期：2026-10-25。状态：**SOURCE_CPU_DESIGN_COMPLETE / DESIGN_REVIEW_PENDING / CURRENT_COMBINATION_RUNTIME_UNVERIFIED**。

本轮任务书已限定接受前轮真实定位闭环。本报告提出唯一候选 `cr12_task_station_hold_camera_v1`；该名称目前只是设计标识，没有创建生产 profile 或运行入口。保持控制延续、图形/采集调度、数据与 OFF 成功语义、新预算均待设计审阅。本轮 App、真实 physics/native/getter/setter/controller commit、render、Camera initialize/ON/OFF/帧读取、生产/正式 Q/profile 修改、Git 写操作均为 **0**；没有 attempt。

## 1. 十项结论

1. **定位后缺口**：现成功分支立即 stop/seal；尚无持续保持阶段、当前图形相机配置/位姿准入、当前请求 fresh RGBA、OFF quiet 证据及本地保存收口。POSITIONED 不能代替这些能力。
2. **唯一保持方案**：同一个 active `CommandIntegrator`、原固定 WORLD goal、原 reference 到达终点后持续 actual→DLS→proposal→双目标读回→commit→下一 actual。历史 c1625 上的离线第 601 候选通过原数值检查；最大目标增量仅 `1.1883676052093506e-6 rad`，不重锚、不清零 velocity、不再次转交 controller。它不是实际命令 601。
3. **复用范围**：直接复用 `SingleViewRequest`、`check_arrived_hold`、`OwnedCameraCapture` 的 integration 单请求模式、`validate_frame`、不可变 custody 和 PNG 保存。窄适配为 camera-only 安装、Fabric-off lineage 判定、真实 render 机会记录、当前 NumPy source 到请求状态的端口；不移植旧 Host/runner 的控制循环。
4. **Fabric-off 图形来源**：保留已有 `updateToUsd=True`，由原 Kit/PhysX 主循环发布动态状态；实际值来自 `Camera.get_world_pose(camera_axes="world")` 的当前场景读取，并记录其 Fabric-local/world 或 USD 祖先 lineage。native link6×安装变换只作独立预期。当前 helper 强制要求 Fabric world xform，需要按显式发布模式适配，不能以推导位姿冒充实测。
5. **调度**：原 physics owner 在完成边界读取 actual 并至多提交一笔控制；Camera/场景查询及 ON/OFF 在主线程完整 `app.update()` 返回后、owner 未占用且 source clock 前后未变化时进行；异步帧回调只验证、复制、排队。不要在 physics callback 内等待渲染，不增加 `sim.step/reset` 或第二个项目控制 view。
6. **新数据**：一组真实 Camera/product 和三个请求 ID；ON 前 buffer/observer 最大 frame 为 baseline；event product、SWH frame、rational source time 与 Camera buffer 一致；integration 模式严格要求 `source_time > ON_source_time`、`frame > baseline`。接收墙钟或接收时 actual 不能使旧帧变新。
7. **OFF/custody**：取得一帧独立 RGBA 后请求 OFF，false 读回、observer 保留、至少 30 个真实机会且最后 6 个 quiet、无新源/身份错误才确认。数据、OFF、文件保存、停止确认分开记录；失败仍保留已取得的数据。fixture 不调用要求 authority receipt 的 `retire()`，不生成 Host C/R。
8. **必要条件**：当前 Scanner ≤2 mm/0.25°、六关节速度 ≤0.01 rad/s，真实 source/站位/挂接/接触/几何/joint/proposal 保护持续有效。旧 PARK PASS、精确零速、额外完整 121 点、先修复 STOP_UNCONFIRMED 或 telemetry 资源汇总均不作为采集前置。
9. **未来变更与预算**：第 8 节列出明确文件和开放操作；普通请求域最多 `960+600+240=1800` ticks，末笔反馈另 ≤1；总 physics ≤2832、source ≤2828、双目标事务各 ≤1801。建议正常 1 App、至多 1 次普通工程恢复，详细 wall/outer 上限见第 9 节。这些是新建议，未获运行额度。
10. **唯一关键实测缺口**：现 Fabric-off 移动后 NumPy 控制组合中，engine-published Camera pose 与同 product 的 fresh RGBA/OFF 是否同时成立。下一轮在一次完整有限流程中分层取证；无证据时记 `GRAPHICS_UNVERIFIED` / `OFF_UNCONFIRMED`，不自动开 Fabric 或追加多个探针。

## 2. 证据边界及最新终态

路径缩写均相对仓库 `E:\Project\IsaacLab_HARL`：`E=scripts/environments/`，`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`R=logs/scan_assignment/20261025_cr12_hold_camera_plan/repro/`，`L=logs/scan_assignment/20261025_cr12_arm_positioning/`。installed 基准 `I=C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/`。

历史主要依据为[真实定位报告](CR12_POST_ARRIVAL_ARM_TAKEOVER_AND_BOUNDED_POSITIONING_RUNTIME_REPORT.md)、[定位方案](CR12_POST_ARRIVAL_ARM_TAKEOVER_AND_BOUNDED_POSITIONING_PLAN.md)，以及两份仅定向读取 Camera/消费者段落的[任务站位方案](../20261020/CR12_TASK_ORIENTED_PLANAR_MOTION_AND_ARRIVAL_HANDOFF_PLAN.md)、[停车消费者审查](../20261021/CR12_PARKING_CONSUMER_CONTRACT_REVIEW_AND_REVISION_PLAN.md)。本轮未回写它们形成时的状态。

最新小产物已有完整 controller 状态，但末态 J、base/link6/COM 及同boundary原始target/source绑定缺少完整计算输入，因此执行一次 **1 MiB 尾部 seek/read**，提取 source/native/feedback/terminal 和实际目标读回，保存 `R/terminal_cache.json`（503634 bytes）。没有完整 475085149-byte hydration，没有重跑 600 事务或完整验收。完整 raw SHA 沿用已接受 offline_review_02 的绑定值，并明确未在本轮重哈希；本轮记录实际读取尾部、单行及缓存 SHA。

| 历史事实 | 本轮核对结果与范围 |
|---|---|
| 定位点 | n600/c1625，physics time 13.541667372919619 s，generation600，pending=None，partial=0 |
| 稳定完成 | 121 点、1.0000000521540642 s；Scanner 误差 0.024482701811 mm / 0.000833544964°；max abs dq=0.0004983072285540402 rad/s |
| 控制来源 | c1025 一次接管，固定 WORLD goal；末笔 600 在 c1624 提交，c1625 实际反馈完成 |
| target 与 actual | actual−q_target 最大绝对差 0.0022856295108795166 rad；末 velocity target 最大绝对值 0.00014286953955888748 rad/s，非零 |
| base/link6/Scanner/J | 缓存原 native；base WORLD 平移约 (0.299999863, −3.74857e−7, 0.052999914) m，link6/Scanner 原点 (0.447666317, −0.115724921, 2.887975693) m；完整旋转/J 见紧凑 CPU 结果 |
| 绑定 | native seq112676、position target112704、velocity target112708、feedback112713、source112714、terminal112717；缓存 SHA `338c90f05c728edaa04af6e7b82f18461a1c21b88dd5ed43ad8c087f6bb059b9` |
| 原整体结果 | 实际1 App，所属树374.703s，physics1626=init2+prefix1023+arm600+drain1；旧 PARK 0/121、两次 MOVE DEVIATION、telemetry exit1/RESOURCE_CLOSEOUT FAIL、STOP_UNCONFIRMED 均保持 |

用于解释末态和计算候选的 7 个直接数值/session/runtime 源码与原 preflight SHA 相同；历史解释和当前设计因而没有这部分版本差异。Camera 现组合没有原始运行证据，保持 **RUNTIME_UNVERIFIED**。40 个所属身份退出、无 force/残留，不等于 physical stop 或 Camera OFF；本轮不重查退出归因。

### 2.1 同一 controller 的离线候选

以下为历史末态浮点值，关节顺序 joint_1…6，q 单位 rad，dq 单位 rad/s：

```text
actual q = [-0.0000569733711018, 0.0036121506709605, 0.0035087766591460,
             0.0001916627807077, 0.0015906442422420,-0.0001315457921010]
actual dq= [-0.0002769830171019, 0.0004071851144545,-0.0000113620189950,
             0.0004983072285540,-0.0001070470170816, 0.0003905525081791]
previous = last native q_target =
           [-0.0001339717273368, 0.0025862387847155, 0.0012231471482664,
             0.0003398970002308,-0.0006540198228322,-0.0000048755518947]
last native dq_target =
           [-0.0000316783552989,-0.0000282470136881, 0.0001428695395589,
             0.0000502495095134,-0.0000839517451823,-0.0000208194796869]
offline candidate q_cmd =
           [-0.0001341743482044, 0.0025859915185720, 0.0012243355158716,
             0.0003402861475479,-0.0006547187804244,-0.0000050775815907]
offline candidate dq_cmd =
           [-0.0000243145041168,-0.0000296719372272, 0.0001426041126251,
             0.0000466976780444,-0.0000838749110699,-0.0000242435635300]
```

继承 `initial_q=[−3.4522472561e−5,−1.4497414668e−5,3.0614592106e−5,−5.3603613196e−5,2.0032476459e−4,1.6431359109e−4]`、原 previous、每轴 trust=0.08726646259971647 rad、limits、formal profile、dt=1/120 和 generation600。用原 `FrozenPoseSegment.reference(601/120)`，endpoint 与固定 goal 的最大矩阵舍入差 1.11e−16；未重启四秒轨迹。

原 NumPy DLS λ=.01 使用浮动 articulation J `[1,7,6,12]`，link6 行及 columns6…11，以实际 AGV frame 转换；native COM Jacobian 按既有验证只转换一次到 origin。原 `CommandIntegrator.propose` 检查通过：相对 actual 最大差 0.0022844411432743073 rad，相对 previous **也即末 native q target** 最大差 1.1883676052093506e−6 rad，max abs dq_cmd=0.00014260411262512207 rad/s，最小 proposal trust 余量 0.08466597366647664 rad。逐轴 delta/margin、完整 goal/actual/J 存于 CPU JSON。

离线候选对象 commit=0，状态不改变；另一隔离 **SYNTHETIC** 副本仅模拟一次 600→601 commit，验证重复 commit、错目标读回会拒绝。初始通用重建 helper 只支持 generation0，因此 CPU 脚本显式恢复历史 previous/generation 并核对其余字段；这不是未来运行恢复入口。真实新 App 必须使用其自身 active 对象，不能导入缓存 controller ID/状态作凭据。

末 velocity target 非零且 actual≠target，故“停止发命令”不能证明位姿自动保持或实际速度归零。现 `_cr12_scan_executor.py` 的 continue_after_arrival 也采用 endpoint 闭环，没有要求冻结 q_ref。没有消费者理由支持新冻结/清零切换，故不选择它。

## 3. 最小接口连接

以下源码行号为本轮读取版本；详细 hash 见辅助证据。所有实际调用均为未来待审实施。

| 组件/定位 | 输入→输出、frame/time/dtype | 依赖/所有权与最小适配 |
|---|---|---|
| `_cr12_arm_positioning_session.py:96,120,189`；runtime:214–225 | 当前 canonical source、J、固定 WORLD goal→proposal/feedback/POSITIONED；NumPy native float32，计算按原规则 | 原 owner/同 controller；首次 success 在 stop/seal 前进入新 phase，历史 POSITIONED 独立锁存；现 stop 会清 positioning 标志，需分离 |
| `_cr12_pose_continuation.py:38`；`_cr12_pose_control.py:596` | 原时间轴 reference clamp→endpoint；monitor 原960 tick/8s、121点窗口 | monitor 完成事实保留；成功后不用原定位 timeout 计 OFF；原数值/proposal 约束继续 |
| `_cr12_single_view_capture.py:27,39,109–160` | Scanner WORLD误差、actual六dq、tick/counter/time→当前hold与单请求FSM | 直接纯组件；dt1/120，≤2mm/.25°/.01rad/s；从 fresh c0 起逐实际 arm tick 喂入，不在运行中伪造600点 seed |
| `_cr12_camera_mount.py` 的 `resolve_virtual_mount/read_local_mount/read_optics` | URDF/Scanner mesh→T_SC/T_EC、Camera local安装、optics | 复用真实资产与数值定义；从 `create_camera_and_fixture` 机械抽取 camera-only authoring，避免其 ColorPlate 副作用；不新增 marker |
| `actual_camera_pose:269–309` | Camera world API实际值与native link6×T_EC预期→lineage/误差 | 改为显式发布模式，保留API独立读回及1e−4m/rad安装/发布一致性阈值；不得仅删除Fabric断言就授予资格 |
| `_cr12_camera_capture.py:104,185–209,306–320` prepare/initialize_off | 一个 product、640×480、初始OFF→Camera及RGB/ReferenceTime、独立observer | `integration_mode=True,max_requests=1,mobile_single_request=True`；Camera frequency=−1，现事件有数据才采；initialize一次，不自建physics view |
| `begin:331–375` | 三ID、OFF+paused、ON前baseline与SDG时刻→ON读回/请求 | 一次 begin；当前fresh实例/Stage/product绑定，不复用旧对象；初始化帧全部排除 |
| callback/`validate_frame:51–97,380–424` | 正确product事件→super更新buffer→RGBA独立copy；uint8 H×W×4 | 实际 sensor payload；必要Tensor→CPU转换不创建控制view；严格integration freshness，异步回调不提交joint |
| `request_off/observe_close:571–616` | false读回、独立observer、真实机会→30/6 quiet结果 | 原OFF判据复用；将原调用方布尔机会接到真实global NEW_FRAME去重token，不能把outer调用次数当帧 |
| `SingleViewRequest:198–253`；`save_rgba_png:708` | 验真snapshot→bytes-backed不可变RGBA/metadata→独立二进制PNG/SHA | 一帧已足够现消费者；raw-held-with-custody；独占创建文件，不在每个JSON事件重复存像素 |
| `release:652–683`，`retire:540` | OFF/数据状态保留→解绑自有observer/annotators/product | fixture调用release一次；不调用依赖authority receipt的retire；release不是OFF或业务释放证明 |

`CaptureRequestRunner` 本身不直接 step，但其绑定字段、旧 session snapshot/clock 与 `ExecutionBoundaryEvidence` 紧接旧 Host 路径；Host:875–940 才拥有旧 step/render。最小方案直接组合上述独立组件并提供窄 source/context 端口，不导入 Host，不构造虚假旧 authority。`RawCaptureCustody` 位于 `T/assignment_cr12_execution_adapter.py:71`，但模块顶层带 Torch/authority；本 fixture 使用已有 SingleViewRequest 的同类不可变 custody，不为数据结构导入整个适配器。

实际输出仅 **一帧 RGBA**，无 depth/point cloud。该里程碑验证仿真采集接口与数据链，不声称三维扫描、覆盖测量或重建质量通过。全黑 uint8 RGBA 在现合同中有效；不为画面美观添加物体、视点、光照或质量门。

## 4. Fabric-off 的预期、实际、时钟和发布

### 4.1 坐标与相机配置

Camera 使用现 `VirtualCameraConfig`：640×480、水平 FOV60°、horizontal aperture=.036m、near=.01m/far=10m、pinhole/零 DOF。local/world 米，四元数 wxyz；world-style相机 +X forward/+Z up，USD optical −Z forward/+Y up。转换矩阵为 `[[0,0,-1],[-1,0,0],[0,1,0]]`；USD aperture/focal 接口的十分之一 stage unit 按原代码×10，不以毫米猜测。

`T_SC` 由真实 scanner_visual mesh、.001 scale 求边界得到 `(hiX+.02, centerY, centerZ)`，`T_EC=T_ES×T_SC`。Camera prim 作为当前机器人 link_6 子 prim；只 author 一次安装 local transform，不写随运动的 world pose。不调用含 ColorPlate 的整套 fixture。

本轮 `camera_config_cpu.json` 复用真实 resolver，核对 URDF/mesh 与既有资产基线一致，得到 `T_SC.translation=(0.168921722410,−0.129429244995,0.192403900145)m`，`T_EC.translation=(−0.027925398586,0.210965992226,0.192403900145)m`，focal=0.031176914536239792m；`fx=fy=554.2562584220408px,cx=320,cy=240`。历史 c1625 native link6 推导的 Camera WORLD 平移为 `(0.367710393988,0.081258969236,3.080615604996)m`，严格标为 **EXPECTED_ONLY**，`independent_camera_readback=null/NOT_RUN`，不是实际Camera/曝光证据。这是虚拟接口配置，不是厂家标定或手眼标定。

独立 Camera actual 使用 API world pose；预期使用同合法 actual snapshot 的 native link6×T_EC。local mount 无 resetXformStack、误差≤1e−6；optics/resolution 用原 helper 的逐项容差；actual/expected Camera pose 用原1e−4m/1e−4rad检查。这是安装及动态发布一致性检查，与 Scanner 到任务 goal 的2mm/.25°消费者条件用途不同。

### 4.2 本机支持路径与证据限度

当前 `run_cr12_carrier_transfer.py:89–90` 和 `_cr12_mounted_transfer_scene.py:338–363` 已设置/核对 `updateToUsd=True, updateVelocitiesToUsd=False`。后者不意味着不能发布位置；无需为读取相机图形姿态改物理速度发布设置。installed PhysX106.5.7、Camera0.2.9、SimulationManager0.3.3 的直接源码显示：

- Camera `get_world_pose` 通过 SinglePrim/XFormPrim；其 `usd=True` 路径仍是 Fabric-aware。`isaacsim.core.utils/xforms.py:84–128` 优先 Fabric world，其次 Fabric local+parent，否则 USD local+parent。不能把 API 参数名解释成“永远纯USD”。
- 当前 `actual_camera_pose` 先读独立 Camera API，再检查 lineage，额外强制至少一个 `HasWorldXform`。该强制是旧 helper 假设，不是 Camera API 对 Fabric-off 的普遍禁止。
- 保留当前 engine-driven USD 发布，未来记录真实选中的祖先/transform来源，并在主循环返回的合法图形边界与当前 native 预期比较。若只有初始静态 USD、值不随动/不匹配或无合法边界，不授予 Camera 准入。不能重新选择“读出来能通过”的另一条真值路径。
- `physics_context.py:526–555` 支持 updateToUsd 配置；PhysX `_physx.pyi:1907–1924` 描述 simulation 完成后的 transformation publication。这里是受支持路径的静态依据，**不证明当前循环每个边界已经完成发布**。拟议方案不新增 manual `update_transformations()`。
- `Camera.initialize:372–415` 绑定 product/annotators/observer，没有自身 step/reset/app.update/create_simulation_view；其 PLAY 回调可能 resume，故 product 在 PLAY前准备OFF，而 initialize_off 放到首次合法source后的主线程返回点，紧接 pause+OFF读回。任何初始化意外 physics 都计入真实总数，不能叫“免费warmup”。
- 不调用 `SimulationContext.render:665–695`：该函数会更新 articulation/Fabric 并触及 app.update/playSimulations，不适合作为当前 extension loop 外另一个推进入口。原 `SimulationApp.update` 就是 Kit update；同一次调用可能既推进物理又产出render，必须分别记录。

**view 范围说明**：`apps/isaaclab.python.kit` 已依赖 SimulationManager/Camera；installed manager 默认 warm-start 路径可创建 manager 自有 global SimulationView，并有两次初始化模拟。前轮 b2与之相容，但不是因果证明。本方案保留“一个项目控制 NumPy SimulationView、一个项目 physics 推进者”，Camera不得新增 view；不能将项目计数1冒充整个 Kit 进程全局 view 总数1。本轮不改 manager/default callback，也不另起整个进程 view 清点任务；若把“一个view”解释为全进程包括 engine内部对象，现静态证据不支持该绝对声明。

### 4.3 必须保留四种时间/状态

| 类别 | 记录与用途 | 不得声称 |
|---|---|---|
| native completed boundary | counter、physics time、source receipt、actual Scanner/link6/J | Camera曝光真值 |
| 实际图形读取 | 当前Stage、Camera/product、lineage、API pose、查询前后source clock/owner状态、outer序号 | 仅靠预期或静态安装即可证明动态图形 |
| sensor事件 | product handle、SWH frame、SDG rational numerator/denominator、Camera rendering_frame/time | 等于某个 native tick 的精确曝光姿态 |
| receive-time context | 回调收到数据时最新已验真的actual与查询记录副本 | “exact exposure pose” |

SDG事件 rational 与 ON/OFF 的 `omni.syntheticdata.sensors` 当前时刻采用同域比较；Camera rendering_time 经 ReferenceTime SWH→core_nodes映射。现源码未证明它与 native completed physics time 的零点/逐tick对应，故分别保存，不引入伪造相等约束。physics 120Hz，Camera frequency=−1；render实际频率和每outer产生帧数未测，不默认30/60Hz或一调用一帧。

## 5. 同 App 阶段与可执行时序

### 5.1 阶段、控制和计数

设 fresh initialization `2≤b≤4`，原前缀 measurement rows1…1023，arm local反馈序号 n、`c=b+1023+n`。首次真实 monitor成功为 `nP≤960`，不能硬编码600。初始控制接管仍仅一次。

| 阶段 | 作用域/停止条件 | 控制与采集行为 |
|---|---|---|
| INIT_OFF | 2≤b≤4，Camera额外初始化physics候选0 | 一个Camera/product准备OFF；首次合法boundary后主线程initialize_off；不把warmup帧归请求 |
| MOVE / PARK_OBSERVE | 原1023 rows，903 carrier消费、121点/120停发 | 原协议/诊断与失败事实保持，Camera OFF；定位接管逻辑保持 |
| ARM_POSITIONING | n1…nP≤960，普通行1024…1023+nP | 原monitor及目标事务；SingleViewRequest从c0开始真实逐tick观测 |
| HOLD_CAPTURE | 首次POSITIONED callback即时切入；后续≤600ticks/60s，含图形准入 | historical_positioned锁存；不seal；原reference端点闭环；立即capture_starting计时，实际图形合格后仅一次begin |
| HOLD_OFF | request_close起≤240ticks/30s | 即使数据/Camera失败，只要source/control仍有效可有界保持；OFF事件证据与data独立 |
| FINAL_FEEDBACK | 已决定结束且尚有一笔pending时≤1tick；n最多1801 | 仅接收末笔实际反馈和保留保护；不再发下一命令，不增加request的1800tick域/稳定窗；无pending则0 |
| CLOSE / DRAIN | 原有限关闭，drain≤4 | 不再proposal；release自有Camera资源，保留source/partial/pending/OFF事实；关闭不等于物理停止 |

完整请求普通域 `n≤nP+600+240≤1800`，普通 row最大2823，末笔feedback row最大2824；初始化计入source最大2828。原 contract 的960、row1983、adapter source1987均需在新profile显式扩展；不能把它们改为无界，也不能简单向旧 `ARM_POSITIONING` 塞入超限row。新增phase明确继承当前主动arm守卫和诊断政策，包含首次hold相邻差分区间，不能在phase切换时清空前一sample。

### 5.2 每个 boundary 的顺序

| 顺序/调用位置 | 操作 | 非重入与计数 |
|---|---|---|
| 1 原physics completion callback | 原owner确认source完整/当前clock/身份，复制actual；完成上一pending反馈；更新当前hold/monitor | 源失败先锁存，禁止依赖无效状态提交 |
| 2 同callback | 首次成功时锁存POSITIONED，切HOLD；若仍准许，固定goal DLS→proposal→position setter→velocity setter→两target读回→commit | 同counter最多一事务；非原子部分写入原样记录；event不进入此路径 |
| 3 callback退出/owner释放 | 排入不含可变native buffer的context、transition/ON/OFF意图 | 不在callback写USD/等事件/调用Camera或额外physics |
| 4 原主线程 `app.update()` 完成 | engine进行本轮已有publication/render；返回后记录实际已发生counter/outer/event摘要 | 不假定有render；没有source变化也不伪造新tick |
| 5 owner空闲且查询前后counter/time相同 | initialize一次（初段）或Camera实际pose/lineage/local mount/optics验证；符合当前hold则begin/ON | clock若变化，本次不确定，延至预算内下个返回点；真实不匹配即失败，不无限等“恢复通过” |
| 6 sensor callback | product过滤、super取得真实payload、frame/time验证、独立拷贝/queue，缓存context标receive-time | 零控制写/零generation变化；不持physics锁等主线程 |
| 7 下一完整outer返回 | 消费至多一份snapshot，custody→accept→mark；请求OFF；以真实render机会调用observe_close | 数据失败和OFF失败分层；仅一个请求，绝不自动再ON |
| 8 下一physics边界/结束 | 若请求未终止且source有效，继续保持；OFF结束已置stop-next时仅收pending末反馈，再seal/关闭 | 无pending不得制造反馈tick；失败保留pending，不造ack |

所有新 Camera/scene 调用只在原主线程合法返回点；不推断 sensor event 必与控制线程相同，接收队列只传不可变/复制数据。不要调用 runner 自身 step、reset、manual simulate，或在其他线程对 owner重入。

**render机会窄适配**：利用现独立 `NEW_FRAME` observer 的全局事件（现代码在owned product过滤前已有global计数），补记Stage、SWH frame与rational source。OFF时记录global highest frame和OFF时间；仅新的同Stage、`frame>baseline`、`source≥OFF`作为候选机会，同frame多product不重复计数。每次完整outer update返回、其owned事件已处理后，**最多消费一个**新token并调用一次 `observe_close(True)`；其余已到token不排队留待以后补计。没有新token调用False/只检查墙钟。否则一次update后批量回放30个token会人工累加quiet，不能知道哪帧含在途事件。

OFF的global机会可来自现有GUI viewport，不创建第二个测试product。若product OFF后本循环没有任何可证明的global render机会，就在有限窗内 `OFF_UNCONFIRMED`；不将outer次数包装为render。30/6来自当前函数；新token来源和一outer至多一机会是明确待审的调度适配，不是假称旧循环已验证。

## 6. 请求、新数据、OFF和本地所有权

唯一请求顺序为：初始OFF读回→原移动/定位→当前保持及图形准入→一次ON读回→当前请求fresh一帧→OFF请求/false读回→30/6 quiet与独立observer→本地custody及保存→末反馈/关闭。初始化可提前，业务数据只由后续获准请求接收。

| 合同 | 精确内容及失败后果 |
|---|---|
| 身份 | fresh Stage、Camera prim/product、RGB/ReferenceTime对象、goal_id/attempt_id/capture_id一致；product/frame相同不等于request一致 |
| ON baseline | begin前当前buffer frame与observer highest frame取max；OFF+paused必须成立；记录真实ON switch/readback与SDG rational时刻 |
| freshness | 事件product正确；合法正整数SWH frame、rational分母>0；frame严格>baseline；integration严格source>ON；buffer rendering_frame==event source frame；rendering_time/receive wall finite；同frame异clock拒绝 |
| payload | 实际Camera RGBA H×W×4 uint8，正式640×480×4；初始frame0/None/empty不接受；无需非黑、纹理丰富或图像质量评分 |
| custody | callback独立copy；请求再持有bytes-backed readonly数组与metadata副本，后续buffer写入不能覆盖；保存raw PNG单独二进制、SHA/identity/frame/source metadata小JSON；文件独占创建 |
| 接收姿态 | 接收时已验真actual/图形读取上下文，仅receive-time；没有精确exposure pose时照实UNKNOWN，不用它否定已有真实RGBA来源 |
| OFF | request_off一次业务切换false+pause；独立observer继续监听；每真实机会读回false，≥30机会、最后≥6无新owned completion、无close错误才confirmed |
| 晚到事件 | 重复通知不新增完成/quiet重置；真正新的在途owned completion重置quiet；其source晚于OFF是sticky错误；OFF确认后新unique completion也使关闭证据失效 |
| 文件/结束 | acquired/custody、OFF confirmed、artifact_saved、control tail、resource close、physical stop独立字段；保存失败不删除data，也不能称完整本地保存完成 |

已有数据但OFF未确认时标 `DATA_HELD_OFF_UNCONFIRMED`。无效/错request/错product/旧帧不能成为有效结果；已有副本随后失去fresh/hold资格时保留为unqualified evidence并列失败原因，不重新打时间戳。后续OFF错误可使完整请求失败，但不抹掉历史POSITIONED或已经收到了什么。

`SingleViewRequest` 的 raw-held-with-custody政策允许数据所有权与落盘结果分开。未来本里程碑完整通过还要求本地PNG+metadata保存成功；该加严仅针对“结果已保存”的用户目标，不把文件IO失败说成未获得图像。先完成有界控制/OFF再落盘，数据副本已固定；若早先失败仍保存已有副本和原错误。输出放未来 fresh attempt 的 `capture/rgba.png`、小 `capture/metadata.json`，本轮不创建这些真实数据目录。

不生成authority receipt、不调用Host完成C/释放R、不清空业务owner、不宣称task完成。`release()`只销毁自有采集资源，不证明OFF；prepare/initialize/release也可能再次写false/pause，所以“一次业务OFF请求”不谎称底层OFF setter只调用一次。

## 7. 约束必要性和失败处置

| 条件 | 用途/阶段 | 不满足的实际处置 |
|---|---|---|
| 历史POSITIONED | 首次采集阶段入口；原121点/跨度完成事实 | 未完成不能ON；完成后不重复认证121点，也不能永久代替当前actual |
| 当前 `check_arrived_hold` | ON前及所有采集/OFF普通反馈：≤2mm/.25°/.01rad/s，finite | 禁止ON或终止请求资格、请求OFF；不无界重新等待到合格；已有数据留存但资格失效 |
| source clock/identity、当前actual/J、joint/proposal/事务完整性 | 每次控制；防止用错状态发命令 | 禁止新增控制，锁存partial/pending/last valid actual；不能为了等OFF继续发错命令 |
| 站位、挂接、碰撞/接触、必要几何 | 当前active arm和hold | 按原保护停止相关控制，记录可得的OFF状态，不降级为仅Camera故障 |
| 当前Camera身份/安装/光学/独立actual图形一致 | ON及有数据返回点的资格；图形读取限预算 | 阻止/失效采集，请求OFF；若native控制链仍有效可有界保持；不能手写Camera world pose补过 |
| freshness/真实RGBA/不可变副本 | 单请求数据可信度 | 拒收错误候选；当前请求有限窗继续等首个有效帧，硬身份/图形错误则失败；保留诊断，不再ON |
| OFFfalse/observer/quiet | 声称采集已停止 | 失败或预算耗尽记OFF_UNCONFIRMED；release/App退出不能补成confirmed |
| transport containment、被动漂移、acceleration | active arm阶段按已接受用途诊断 | 保留原诊断和两次MOVE DEVIATION，不恢复成隐藏全局失败；新hold/末反馈范围显式按相同active政策 |

旧PARK四速度1e−4证书不被当前消费者要求；零速要求过强且无来源；STOP_UNCONFIRMED与资源汇总是不同阶段证据，均不新增为ON前置。本方案也不利用“定位已接受”忽略当前source/接触保护。

**Camera-only失败**：立即锁存主错误并请求OFF；当前actual/控制保护仍成立时仅在独立OFF窗继续固定goal保持。OFF结束后至多收一个pending实际反馈，停止命令并关闭；不重启请求。

**source/control/必要几何失败**：不能继续保持到OFF。原停止流程生效，主线程在仍有效的Camera上下文尽力执行已定义OFF/资源关闭；没有合法physics/图形机会则确认缺失保持UNKNOWN/OFF_UNCONFIRMED。不得为凑30机会绕过停止源条件。记录position setter是否已返回、velocity setter/读回/commit到哪一步、pending/最后合法actual、Camera ON状态、data有无、OFF程度，区分主错误与关闭次生错误。

现owner已在某边界成功commit后、主线程才确认OFF的情况下，单独一笔FINAL_FEEDBACK是为反馈未完成的最后目标提供证据；它不是重新开启请求1801 tick或定位稳定窗。反馈失败不制造commit/ack；预算耗尽仍保留pending unknown。末反馈/释放前observer继续监测确认后的晚到事件，不预先永久锁死成功。

## 8. 下一轮最小正式修改与开放操作（待审）

不修改旧profile默认行为；由新显式候选分支启用以下连接。按符号细化文件边界属于实现工程选择，不授权新增控制/观测目标。

| 文件 | 最小变更 |
|---|---|
| 新 `E/_cr12_hold_camera_profile.py`、`E/_cr12_hold_camera_runtime.py` | 候选标识/有限预算及fixture driver；只组合原owner、现SingleViewRequest/Camera；一个请求、一个product；不建Host |
| `E/_cr12_arm_positioning_session.py` / `_runtime.py` | 首次成功stop/seal之前hook；同controller继续固定goal、history/current资格分离；末反馈收口；旧模式原路径保持 |
| `E/_cr12_arm_positioning_contract.py` / `_adapter.py` / `_supervision.py` | 新phase和count显式参数/扩展；double-write/readback/commit/source保护延续；末feedback、分层结果与预算独立核对；不硬编码n600 |
| `E/_cr12_acceleration_diagnostic_contract.py` | 针对新profile定义HOLD_CAPTURE/HOLD_OFF/FINAL_FEEDBACK的active诊断范围，跨phase相邻pair保留，杜绝row1983以后回落/失护 |
| `E/_cr12_camera_mount.py` | camera-only作者函数；显式发布模式的actual lineage检查，保留独立actual/expected比较；旧Fabric模式保持；无ColorPlate |
| `E/_cr12_camera_capture.py` | 暴露原observer的窄global frame token/Stage及OFF baseline；单outer消费一次，不批量模拟quiet；原freshness/OFF阈值不改 |
| `E/run_cr12_mounted_transfer.py` 与直接调度层 `E/_cr12_sequential_legacy_runtime.py` | 注册新显式profile；stage/首次source后/outer返回点hook；同原app.update/owner，预算和close汇合；不新增独立step循环 |
| 对应 `source/isaaclab_tasks/test/` 的定向Q | 真实纯controller延续、动态nP、末边界、frame/clock/immutable/OFF/phase策略；不重跑全suite或600历史验收 |

现 `_cr12_pose_control.py`、`_cr12_pose_continuation.py`、NumPy DLS 无算法改动理由；现 `SingleViewRequest` 1800普通ticks可复用，FINAL_FEEDBACK由fixture单独计数，不把它塞入request tick。现 `CaptureRequestRunner`、Host、authority、奖励/观测/mask不改。

未来明确需要开放：Camera child安装及一个render product、Camera prepare/initialize_off、RGB/ReferenceTime与两个现有职责的回调（Camera自身和独立observer）、实际Camera pose/local mount/optics读取、一次begin/ON、payload读取复制、一次业务OFF与持续读回/quiet观察、资源release、本地PNG/metadata保存，以及原主循环自然发生的render。没有显式新增render()/manual publication调用，没有额外native补读或相机世界pose写入；所有隐式physics按实际计数纳入。

这些操作本轮均未执行。真实用户配置、PD、sleep/stabilization、solver、默认Fabric、资产和installed保持；沿用已接受的显式sleep-off前缀候选，不将它永久设为全局默认。

## 9. 一次完整有限验证及预算建议

### 9.1 物理、source与API

按最坏合法首次定位nP=960推导，而非历史600。graphical admission在POSITIONED即启动的capture窗内，不另设无限等待；render与physics重叠不重复加算。

| 项目 | 建议上限 / 算式 |
|---|---|
| 初始化 | 2≤b≤4；Camera方法自身额外physics=0；任何实际初始化推进计入b，超出则失败，不临时加预算 |
| 原测量前缀 | 1023；carrier target提交/消费≤903，固定停车观察保持 |
| 定位 | ≤960 arm反馈，原monitor8s受控时间上限 |
| 图形准入+采集 | ≤600新增ticks且≤60s墙钟，先到者生效；5s受控时间上限 |
| OFF等待 | ≤240新增ticks且≤30s墙钟，先到者生效；2s受控时间上限；其中需要≥30真实机会/最后6quiet，不假设机会与tick等数 |
| 最后pending反馈 | ≤1 source interval / ≤10s墙钟；不提交下一目标；无pending为0 |
| ordinary request / arm总计 | ordinary≤1800；commands/commits/feedback≤1801，各1801为保守共同上界，不宣称任意结束点都相等 |
| 测量 / source / physics | 1023+1801=2824；4+2824=2828；再加关闭drain≤4 → **2832** |
| joint setter | position≤1801、velocity≤1801；无重复重试/补发，partial照实计 |
| target getter | 每种≤2828(source)+1801(postsubmit)=4629，两种合计≤9258；失败路径只能更少 |
| 其他native | 原每source各getter及view update≤2828；原一次static get_coms单列1；原稀疏sleep查询≤3，不加速度补读、native state写或新view |
| Camera有效次数 | 1 Camera/product、prepare1、initialize1、begin1、业务OFF请求1、release有效1；RGB+ReferenceTime各1绑定；另保留Camera自有和独立observer，不创建第三种控制监听器 |
| 帧/数据 | 本请求接受1帧；native通知/重复可多，计摘要；首个snapshot至多640×480×4=1,228,800像素bytes另存，JSON不逐事件嵌入图像 |

FINAL_FEEDBACK解释：到普通末边界n1800时callback可能已经提交下一笔1801，而OFF确认发生在之后的主线程返回点。可以用下一boundary反馈这笔1801，不能再提1802。若主线程较早已置stop-next，或根本没有pending，就不需要这一个间隔。此尾部单独进入source/active保护、OFF后事件监测和总预算，不调用terminal request.observe_tick。CPU原型验证了此计数边界，尚未正式接线。

### 9.2 wall、outer与render行政上限

原已接受前缀+定位的PLAY cap720s保留，不由历史374.703s线性外推成功所需时间。新增 Camera初始化主线程窗口≤30s、capture≤60s、OFF≤30s、末feedback≤10s，形成 **PLAY≤850s**。初始化窗口可以发生在前缀内，这里作为墙钟保守保留项，不重复增加physics。

构造≤180s、stage≤120s、PLAY≤850s、关闭≤60s，阶段合计1210s；所属树上限建议 **1250s/App**，另40s用于监督/进程收尾。正常 **1 App**；仅针对有证据的普通启动/接线工程故障建议至多 **1 fresh恢复App**，两App累计 **2500s**；真实物理/图形判别失败不以“再抽一次通过”为恢复理由。原剩余额度完全不继承。

原 prefix/position PLAY outer cap2400保留；额外初始化返回机会≤120、后定位outer≤1200，故总 **PLAY outer≤3720**。后段最多841物理间隔，1200留359次无physics的发布/事件返回空间；359和初始化120都是明确的工程调度余量/行政上限，不是消费者推导值或已测渲染需求。OFF实际需要30机会，但可与physics重叠，不再另加30个physics。不能从这些cap反推Kit固定4Hz/30Hz或每个outer推进physics；若初始化返回机会实际推进了physics，它必须计入b≤4，不能免费增加。任一physics/时间/outer上限先耗尽即结束，不临时扩窗。stage外层循环仍原≤120。

后定位最多每outer一次当前Camera图形pose检查、一次real-token机会，因此各≤1200；初始化local mount/optics基线各1，ON前和接受数据点复核包含在上述当前检查域。OFF false读回每后定位outer最多1并另记prepare/init/ON/OFF/release固定调用；业务开启始终1。可消费render机会≤1200，30/6是成功下限而非保证；相机自有事件数由引擎决定，保留现去重/错误计数及首个副本，新global机会端口只留当前最高token、不新增无界事件队列或逐事件像素JSON。其他时段render发生次数按事实记录，不受“1请求”误解为只render1帧。

以上 wall/outer 是可审阅的有限尝试边界，当前没有图形组合实测速率保证；若30/6或fresh数据在其内未取得，结论是对应阶段未建立，不是放宽freshness或伪造机会。这些预算仅为下一轮建议。

### 9.3 唯一实测流程及可区分结论

一个 fresh App：准备必要Camera OFF资源→原903目标/1023测量前缀→原动态nP定位→不断controller的保持→当前Camera安装/optics/独立图形pose验真→一次ON和fresh RGBA→OFF quiet与本地custody→末反馈/PNG metadata→有限关闭。

层级输出至少为 `POSITIONED_HISTORY`、`CURRENT_HOLD`、`GRAPHICAL_POSE_VALIDATED`、`CURRENT_REQUEST_DATA`、`OFF_CONFIRMED`、`ARTIFACT_SAVED`、`FINAL_FEEDBACK`、`RESOURCE_CLOSEOUT`、`PHYSICAL_STOP`。它们独立，不合并成永久ready或泛称“扫描完成”。若实际图形pose通过而无帧，可定位数据/事件链；若图形pose不匹配而native保持有效，定位发布/读取结合点；若RGBA已在custody而OFF未证实，数据保留、完整采集里程碑不通过。此一流程即可判别唯一组合缺口，不需提前拆成多个相机App探针。

## 10. 本轮 CPU、实际命令和交付保护

`terminal_hold_cpu.json`：**14项PASS**，历史末态输入/原源码绑定、状态继承、原DLS/propose、缺J/错layout/previous被actual替换、错readback及重复commit等。候选计算不commit；唯一模拟commit在另一SYNTHETIC隔离副本中。

`lifecycle_cpu.json`：**18项PASS**。调用真实纯 `SingleViewRequest` 和 `OwnedCameraCapture` 注入式fake runtime，覆盖保持history/controller连续、同boundary不重入、frame事件不写控制、当前request/product/clock/freshness、零值RGBA合法、buffer改变不覆写custody、独立actual图形来源、30/6+晚到事件、数据与OFF失败分离、240tick端点、source与Camera失败分流、末反馈及最坏预算。只seed一个SYNTHETIC step599后喂600以测试FSM接入，不重演原600步，也不计作真实稳定窗证据。生成4×3黑色 `SYNTHETIC_rgba.png` 只检验独占二进制保存，不是仿真图像。未批量回放旧quiet事件，正式调度仍需上述一outer至多一token接线。

独立审阅发现旧布尔端口允许调用者批量虚增quiet，因此新增一次针对性 `render_schedule_cpu.py` 回归：同outer30条合成global通知只计1机会，夹入owned在途完成使quiet=0；重复消费同outer或无新token的未来outer不能补计；30个真实形状的不同outer机会可以确认，随后新的owned completion撤销确认且custody仍在。3项SYNTHETIC反例/正例PASS，没有再次运行18项或旧600闭环。`camera_config_cpu.json` 的9项输入/坐标/光学纯检查PASS，独立Camera读回仍NOT_RUN；这些检查种类不同，不以总数冒充真实运行覆盖。

真实 Camera/Fabric-off随动、保持、图像与OFF证据仍为 **0 / RUNTIME_UNVERIFIED**。CPU通过只支持算法/合同可实现性，不替代原生初始化/渲染结果。

实际工作目录为仓库根，Python解释器由各结果记录为 `C:\isaacenvs\isaac45_harl\python.exe`。执行过的主要命令如下；脚本使用独占输出保存历史，本轮结果存在后不要直接重跑覆盖：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera_plan/repro/protect_inputs.py --before
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera_plan/repro/extract_terminal.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera_plan/repro/terminal_hold_cpu.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera_plan/repro/lifecycle_cpu.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera_plan/repro/camera_config_cpu.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera_plan/repro/render_schedule_cpu.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera_plan/repro/update_navigation.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_hold_camera_plan/repro/protect_inputs.py
```

本轮仅写R内必要CPU脚本/结果和本报告、局部导航；旧TASK_PROGRESS正文按字节保留，REPORT_INDEX仅更新本主题状态/主报告并保留定位历史入口。不改AGENTS，未清理dirty/untracked，不stage/commit。直接输入保护限41个相关repo/历史文件、30个直接CR12资产、15个installed读取文件及3个额外repo路径，并核对实际CPU所导入纯源码绑定；不生成全仓/全安装库存。原raw只核对size/mtime不再全读，真实配置hash/size/mtime、历史报告/预算、小结果及HEAD/index核对。最终 `R/final_protection.json` 为 **PASS/errors=[]**，无attempt；HEAD仍 `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index SHA仍 `b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`。本次新增/修改8个Markdown链接与repro脚本无落盘pycache语法检查通过；导航仅prepend一次、索引改2行加1行，反向重建与原字节完全相等。

### 辅助证据对应

以下为明确仓库根相对路径；`logs/`材料为本机产物，受现忽略规则影响，不意味着新checkout自动带有。

| 结论/检查 | 文件位置 | 关键字段/用途与限制 |
|---|---|---|
| 末态定向提取 | `R/extract_terminal.py`、`R/terminal_cache.json` | 一次1MiB尾读、seq/byte/SHA、必要原输入；完整raw SHA为历史绑定，不冒称本轮全文件重验 |
| 历史下一候选 | `R/terminal_hold_cpu.py`、`R/terminal_hold_cpu.json` | evidence_kind、14checks、source hashes、initial/previous/trust/goal/J、candidate/delta/margins；非实发601 |
| 新时序/数据/OFF | `R/lifecycle_cpu.py`、`R/lifecycle_cpu.json` | 18 SYNTHETIC checks、budget_proposal、真实纯函数source hashes、runtime imports barrier；非Camera实测 |
| 防止批量OFF quiet计数 | `R/render_schedule_cpu.py`、`R/render_schedule_cpu.json` | 3 SYNTHETIC用例、一个outer最多一个token；真实Kit调度仍未运行 |
| 资产与Camera配置 | `R/camera_config_cpu.py`、`R/camera_config_cpu.json` | T_SC/T_EC、光学、EXPECTED_ONLY位姿、9项纯检查；independent_camera_readback=null |
| 合成保存 | `R/SYNTHETIC_rgba.png` | 4×3 fake RGBA；SHA绑定；不能作为任务采集图 |
| 本机发布/API定义 | `R/installed_read_sources.json`、`R/repo_read_sources.json` | 直接静态路径/SHA；版本和能力范围，不证明当前组合运行成功 |
| 输入保护 | `R/protect_inputs.py`、`R/input_protection.json`、`R/final_protection.json` | 直接相关输入、config/raw stat/HEAD/index；不替代全仓清单，也不修改历史 |
| 局部交付检查 | `R/update_navigation.py`、`R/navigation_delivery_check.json` | 原进度suffix字节一致、索引仅2改1加、新链接与repro语法、四组CPU结果PASS |

设计和CPU任务至此收口。下一步仅审阅本候选控制延续、Camera/真实render机会、fresh/OFF语义及新预算；本报告不自动授予实施、采集或App额度。
