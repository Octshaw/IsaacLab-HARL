# S3-C2-N23：原生状态同步接口审查与最小被动观测准备

日期：2026-11-20（Asia/Shanghai）。工作区：`E:\Project\IsaacLab_HARL`。

**接口审查完成。当前静态证据不足以证明四个原生getter在显式同步前读取不会刷新或改变后续正式状态，因此本轮不接入PRE读取、不注册新观测selection。完成8项定向CPU检查及可审阅的条件式观测设计，停止等待GPT独立审阅。**

这不是“已经证明getter有破坏性副作用”，而是尚未取得本轮要求的无扰动依据。不能把Python包装未出现setter、CPU夹具通过或API名字含get升级为Native后端保证。现有N21/N22模式继续保持原实现和资格，不新增执行门槛。

## 1. 结论与保留事实

| 项目 | 本轮结果 |
|---|---|
| 显式同步实际入口 | 安装的 `SimulationView.update_articulations_kinematic()` 直接调用 `self._backend.update_articulations_kinematic()`。文档定义为更新场景articulation运动学，特别包括按用户最新设置的joint state更新link transform；不是单纯读Python缓存 |
| 当前CPU后端完整效果 | Python层可见调用已确定；Native内部如何更新link、速度、Jacobian、dirty flag／缓存，以及CPU路径是否在本场景下无操作，均不能由已安装实现确认 |
| PRE读取安全性 | **NOT_ESTABLISHED**。四个getter每次调用后端并复用输出buffer；后端内部刷新、阻塞、依赖和正式状态影响仍UNKNOWN |
| H1/H2判别力 | **有条件成立**。若getter本身刷新，PRE可能已改变被观察状态；前后相等不足以支持“显式同步没有作用” |
| 最小生产接线 | **未实施**。未改生产源码／可复用测试，未注册新schema/selection，没有偷偷给旧模式增加getter |
| CPU | **8/8通过**；实际Python包装的源代码抽取、真实M3 TeamNative调用链和必要N22回归。不能证明Native无隐藏副作用 |
| 下一次Native | **目前不建议以纯被动H1/H2归因为目的启动**。先取得106.5.7 CPU后端的刷新／只读合同或匹配实现，再决定是否实施候选方案 |

App=0、Native Physics=0、新Camera capture=0、训练=0、optimizer更新=0、checkpoint操作=0、Git写命令=0。正式控制、0.035 rad、驱动、速度、模型、站位、目标、挂载、Geometry、Pair和生命周期语义均未修改；不进入C3。

保留 [N21报告](LIFECYCLE_MRTA_S3_C2_N21_JOINT_TARGET_READBACK_AND_NATIVE_DYNAMICS_OBSERVATION_REPORT.md) 与 [N22报告](LIFECYCLE_MRTA_S3_C2_N22_JOINT_STATE_CONSISTENCY_AND_DIAGNOSTIC_REPAIR_REPORT.md)：Physics4018复现r1/t29拒绝，candidate−actual=−0.03536039196550983 rad，原target读回一致；q3与实际link_2→link_3姿态一致，dq3与独立Native角速度投影一致，跨步差异原因仍UNKNOWN。N21业务仍334完整槽加8 partial、0/3、0/50，原sidecar缺8条和误标不修写。N22关闭／owner修复保留，不恢复v1源码。

## 2. 安装身份与可检查范围

解释器：`C:\isaacenvs\isaac45_harl\python.exe`。通过包metadata读取，未导入Isaac/Kit：`isaacsim=4.5.0.0`、`isaacsim-core=4.5.0.0`。两个extension.toml均为106.5.7。

以下以 `P=C:\isaacenvs\isaac45_harl\Lib\site-packages\isaacsim\` 为安装前缀：

| 路径（相对P） | 已核对内容 |
|---|---|
| `extsPhysics/omni.physics.tensors/omni/physics/tensors/impl/api.py` | Python后端委派、各getter、buffer分配／复用，函数精确行号见下一节 |
| `extsPhysics/omni.physics.tensors/omni/physics/tensors/impl/frontend_np.py:46` | NumPy CPU输出数组、TensorDesc地址和device=-1 |
| `extsPhysics/omni.physics.tensors/omni/physics/tensors/__init__.py:2` | 导入 `.bindings._physicsTensors` 编译绑定 |
| 两个tensor extension的 `config/extension.toml` | 106.5.7，native.plugin注册；PhysX实现扩展依赖同版physics.tensors和omni.physx |
| `extsPhysics/omni.physics.tensors/omni/physics/tensors/bindings/_physicsTensors.cp310-win_amd64.pyd` | 编译绑定存在，768,536 bytes；仅记录身份，不加载或反编译 |
| `extsPhysics/omni.physics.tensors/bin/omni.physics.tensors.plugin.dll` | 52,760 bytes，接口插件 |
| `extsPhysics/omni.physx.tensors/bin/omni.physx.tensors.plugin.dll` | 9,201,176 bytes，PhysX Tensor实现插件；没有可检查的对应函数体 |

在已安装extsPhysics内找到45个.h/.hpp/.cpp/.pyi文件，没有Tensor后端对应源文件；本安装没有顶层include目录。也检查了extension文档／changelog与缓存文件入口，未取得匹配的后端函数体。结论限定于本轮实际搜索范围，不宣称世界上没有可取得源码。当前相关Python/config/二进制身份记录于 `api_audit.json`；二进制hash只是身份，不能代替实现审查，也不声称已证明N21进程加载的每个二进制字节与今天相同。

另查询了NVIDIA公开文档。可访问的 [107.0 API说明](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/extensions/runtime/source/omni.physics.tensors/docs/api/python.html#omni.physics.tensors.impl.api.SimulationView.update_articulations_kinematic) 仍是高层运动学用途说明，并没有补齐本机106.5.7 CPU后端的无扰动合同。尝试106.5文档地址返回403；不拿新版文档替代当前安装实现。

## 3. 当前真实生产调用链与次数

```text
SequentialLegacyRuntime合法callback owner
  → MultiRobotRuntime.callback / 原_guard
  → TeamNative.capture_boundary
      → 原场景/clock/receipt检查
      → scene_updates += 1
      → 唯一 sim.update_articulations_kinematic()
      → 生成共同 SceneSyncReceipt
      → 每个robot的 provider.capture_post_physics()
          → provider.read()
          → synchronize() = TeamNative.consume_sync(robot_id)
             （消费本机share，不再次调用原生同步）
          → root pose / root velocity / link poses / link velocities
             / COM / q / dq / Jacobian / carrier原getter与即时副本
      → samples与原contact
  → slots.sample = 对应原source副本
  → 原_source_checks及target读回
  → 现有N22诊断A、原Geometry／receipt
  → observe_arm(source sample) / 原反馈
  → 原_dispatch：prepare → Geometry → setter/readback → commit
     或原callback退出后SAME_BOUNDARY_HANDOFF使用同一source提交
```

关键位置：

- `_cr12_multi_robot_runtime.py:719` 的callback及`:726`的共同capture；`:732`分配source，`:749`反馈；`:1255`同边界handoff继续使用已有sample。
- `_cr12_multi_robot_native.py:61` 注入每机器人 `consume_sync`；`:107`的capture，`:125`唯一原生同步；`:89`的share消费没有同步调用。
- `_cr12_mounted_numpy_adapter.py:533` 构造的是SimpleNamespace robot和受guard的_ReadView；`:539`优先使用上述shared_synchronize。没有该共享回调时的旧fallback不是当前M3执行分支。
- `_cr12_mobile_native.py:210`的read；`:232`附近synchronize消费share，后续分别复制getter输出；排队sample的原消费者read只返回并消费副本，不重采样。

**当前每个已接纳的capture boundary执行一次共同显式同步，三台provider合计消费三个share，而不是三次Native同步。** 初始化使用defer_initial_capture，在共同capture前不额外采一次；D12后的main handoff不重新capture。provider的 `synchronization_calls` 在该合同中统计的是其share消费次数，不能加总为scene update次数。

N22保存的N21原始source引用可交叉确认：Physics3800和4018的 `common_sync.sequence` 分别为3800和4018，provider累计share亦对应；来源journal sequence保存在本轮audit摘要。没有重读N21大raw或重跑全流reviewer。CPU又在真实M3 TeamNative执行两个合成boundary，观察到同步总数2、每次同步后各机器人四个重点getter各1次；后续原source消费者没有额外getter或update。它验证当前Python调用路径，不是新的Native次数测量。

## 4. update_articulations_kinematic能确认什么

安装 `api.py:419–433` 的唯一执行语句是：

```python
return self._backend.update_articulations_kinematic()
```

同文件 `step(dt)` 位于463–464，另行委派后端step。同步包装不传dt，不调用step、simulate、fetchResults、App.update、Stage写入或Isaac Lab缓存失效函数。**这些是Python可见调用事实，不等于看穿了Native函数内部。**

| 问题 | 已确认 | 仍不能确认 |
|---|---|---|
| 仅刷新Tensor输出数组？ | 否，Python明确请求后端运动学更新，文档不把它定义为普通getter | 后端是否还更新Tensor缓存、dirty flag及其精确范围 |
| 按q更新link？ | 文档明确提到按用户最新joint state更新link transforms；link getter文档也说明状态设置后未同步时可能尚未更新 | 本CPU路径具体调用、当前仅target写入情况下是否发生改变 |
| 改变Native articulation状态？ | 接口合同允许更新Native运动学表示，不能将它当纯Python操作 | 是否改q/dq、只改派生link状态、是否改velocity／Jacobian等内部对象 |
| Python/Isaac Lab缓存？ | 本方法没有显式Python缓存写入；当前robot为SimpleNamespace，不走ArticulationData | Native内部缓存与外部其他消费者的间接影响 |
| Stage/USD/Fabric同步？ | 包装没有Stage/USD/Fabric API调用 | 插件内部是否有对应同步，当前安装未提供可验证实现；不称其为“USD刷新” |
| 推进Physics？ | 当前Python方法不调用推进；原boundary合同前后检查clock不变 | 未检查Native函数体，不能将此扩大为内部所有操作已知；现有证据无新增Physics推进 |
| 刷新link pose／Jacobian？ | link transform用途有文档依据 | Jacobian和速度具体重算／缓存失效时机UNKNOWN |

当前是NumPy Tensor CPU管线，`device_ordinal=-1`由既有adapter guard验证；安装 `create_simulation_view` 也拒绝NumPy搭配GPU管线。GUI/DX12不是GPU Tensor管线的证据。文档中“GPU在设置joint state后需要同步”的示例既不能证明当前CPU操作无效，也不能证明当前CPU每步都改变状态。

当前正式控制写的是position/velocity **target**，不是把实际q/dq用state setter重新设置。文档的“设置joint state后刷新link”说明了API用途，不能直接用来认定N21差异就是这次同步造成。

## 5. 四个PRE getter逐项审查

| Getter | api.py行 | Python明确行为 | 同步前价值与证据等级 |
|---|---:|---|---|
| get_dof_positions | 1379–1406 | 首次创建(1,6)对应输出buffer；每次调用后端同名getter；失败抛异常；返回同一数组 | q3对照可能检测关节state/缓存变化；其是否只读和是否隐式刷新，Native层为D：缺少实现 |
| get_dof_velocities | 1408–1435 | 同上，独立velocity buffer；转动DOF单位rad/s | dq3对照可与body角速度分开检查；Native层D |
| get_link_transforms | 1185–1212 | (1,7,7)，位置+XYZW；每次委派后端；文档明确未显式同步时可能仍是较旧link变换 | 四项中对运动学更新最直接；“可能旧值”不等于刷新条件已完整解释，Native层D |
| get_link_velocities | 1214–1240 | (1,7,6)，线/角速度；每次委派后端；没有可见Python运动学更新 | 对比独立世界角速度及dq3；显式同步是否影响此量UNKNOWN，Native层D |

这里的D表示缺少可检查的Native函数体，不是断言已发生副作用。四项的共同详细结论如下：

| 审查维度 | 当前证据 |
|---|---|
| 是否直接请求backend | 是，每次调用一次 `self._backend.get_*`，并非Python层只返回上次值 |
| backend返回的是否上次缓存 | UNKNOWN。请求backend不保证其返回刚求解或刚重算的状态 |
| 是否隐式update/synchronize/fetchResults | Python方法没有这些调用；Native层UNKNOWN |
| 输出buffer是否复用／写入 | 是。首次创建NumPy数组和TensorDesc，后端向该描述符输出；以后复用该数组。CPU调用实验证实包装复用行为。PRE若实现必须即时copy，否则后续正式getter会覆盖保留引用 |
| dirty flag／有效性 | Python四方法没有该类标志，只有是否已分配buffer；Native层是否检查、置位或清除UNKNOWN |
| Sequential Owner | raw安装API不理解项目owner；当前_ReadView／adapter／runtime额外实施既有guard，必须保留。owner合法不等于后端无副作用 |
| 设备同步／阻塞 | 当前FrontendNumpy只分配CPU数组，未见Python设备同步；backend耗时、锁、结果等待或设备交互UNKNOWN。不能承诺无阻塞 |
| 是否依赖本次kinematic update | link transforms文档揭示状态更新依赖，但没有给出四项在当前CPU场景中的完整依赖矩阵 |
| 是否允许在update前调用 | 包装没有“必须已update”的检查或显式禁止；这不足以证明本轮所需的无扰动、有效PRE语义 |
| 是否影响后续正式source | 立即copy可避免Python输出数组别名；无法由包装证明Native getter不会刷新共享状态。故完整不扰动性未建立 |

分级不混用：Python层可证明的“无setter／无额外推进语句”属于局部A类事实；不是整个API的A级只读证明。B类缓存需刷新条件可解释，当前Native缓存条件未知，不能直接归为B。高层包装中存在明确C类同步／写缓存行为；低层Native未确认的部分归D，不能把“可能”写成已观测到的C类副作用。

### 5.1 不适合PRE的现有高层包装

- `NativeBaseProvider.read()`：有排队sample时会消费它；没有时增加read/synchronization计数、消费共同receipt，并更新partial_raw_read、getter metadata、last_sample。调用它不是单纯额外观察，而且PRE时新的receipt尚未产生。不能拿它做额外PRE pass。
- `NativeBaseProvider._get()`：会调用正式_ReadView并改正式getter计数、metadata及partial记录。即使只看Python层，也不满足“不改变原source记账”的要求。
- `_ReadView → guarded_native_call`：会更新正式calls/getter_packets，失败还设置adapter.first_failure并按原source异常传播。把新增可选PRE放在这里可能使观测失败进入正式失败路径，不能仅在外面catch后宣称隔离。
- `diagnostic_snapshot(S2a/S4a)`：旧carrier诊断只读root/carrier，并更新provider诊断／partial状态；不覆盖joint_3对应link_2/link_3，不能作为本轮四项无扰动保证。
- `ArticulationData.body_state_w/body_link_state_w/body_com_state_w`：在timestamp落后时明确调用 `update_articulations_kinematic`，更新自己的data/timestamp；部分线速度转换还修改getter返回数组的线速度部分。`joint_pos/joint_vel`也有timestamp缓存。用这些属性取得PRE可能先完成同步，违反原同步次数并抹掉PRE含义。**当前生产source没有走这些高层属性**，不能反过来指控当前已有额外同步。

即使未来选择绕过正式计数包装、在原合法owner内直接调用raw articulation的四getter并立即copy，也只解决Python别名与计数问题，仍需解决Native后端未确认部分。本轮未实施该绕行。

## 6. 各量的观测价值及H1/H2限制

| 量 | 若可建立可靠PRE，有什么增量 | 本轮设计取舍 |
|---|---|---|
| q | 判断显式同步附近是否连关节状态表达也变化，给link姿态解释提供基准 | 条件式保留6小数组，主要比较q3 |
| dq | 区分关节瞬时速度表达变化与仅姿态更新 | 条件式保留6小数组，主要比较dq3 |
| link_2/link_3 pose | 通过实际父子相对SO(3)比较运动学更新，不混入world/AGV共同姿态 | 条件式保留两link的原pose及相对变换 |
| body angular velocity | 独立原生角速度，按各相位实际world轴做相对投影，可与dq3比较 | 条件式保留两link的角速度；不额外序列化全body线速度 |
| Jacobian | 可能揭示派生运动学缓存，但当前刷新范围未知，且N22已做J×dq边界一致性 | 不增加PRE全Jacobian；原source已有值保留其原路径 |
| position/velocity target | 可核对期间是否提交新命令；此处PRE→POST之间原控制尚未执行setter | 复用原last_committed与原target读回，不新增target getter；更不能当实际q/dq |

H1是显式同步前后某些状态改变／刷新；H2是在该位置可观测精度内一致，差异来自其他阶段。若PRE getter本身刷新，实际链会变成“读操作改变状态 → 显式同步 → POST”，相等就无法区分“原本一致”和“PRE已经消除了差异”。

CPU使用**同一段安装getter代码**连接两种明确SYNTHETIC后端，给出一个最小反例：一种初始link值0、getter首次刷新为1；另一种初始值1、getter只读取。两者PRE=POST=1，但第一次读取前状态不同。它证明包装级相等结果存在逻辑歧义，**不证明PhysX实际采用了任何一种模拟行为**。

出现PRE/POST差异时，可确认顺序读取端点不同，但在getter语义未澄清时也不能唯一归因于显式同步。顺序四getter、两机器人不是原子快照，clock未推进只能约束公开Physics边界，不能代替内部原子性保证。一次相等更不能推出整个Physics求解期间从未变化。

本轮没有取得独立PD torque、solver冲量、完整substeps或drive saturation flag；不把边界dq约0.2和配置上限当饱和证据。

## 7. 实施决策、条件式配置及替代位置

### 7.1 本轮实际决定

**不接通PRE/POST生产观测，不新增schema实现、CLI selection、冻结字段或任何失败门槛。** 理由来自本任务第4、6节：须先有静态安全读取依据；当前证据只到Python后端委派，完整Native前读语义未建立。没有因“必须交实现”调用未经确认的接口。

原 `joint_target_boundary_observation_v2`（N22修复）、`controlled_tracking_4320_v1` 和 `layout-b-m3n50-tracking-diagnostic-4320` 保持当前字节实现。N21 v1历史证据不改写。拟议 `joint_state_pre_post_sync_observation_v1` 仅在本轮设计文件中出现；拟议selection `layout-b-m3n50-pre-post-sync-diagnostic-4320` 未注册，实际current_contract消费者仍拒绝该名字，不存在可被误启动的新模式。

### 7.2 如果以后取得匹配后端合同，候选最小方案

以下是设计，不是已接通功能或Native授权。详见 `observation_design.json`。

| 项目 | 具体候选配置 |
|---|---|
| 基础场景 | 原Layout-B M3/N50，r0/t0、r1/t29、r2/t2；真实初态、控制、drive、speed、站位、goal、挂载、geometry不改 |
| 合同 | H4320 / D12 / K360；task 27000s、PLAY 27900s、owned/cumulative 28800s，原fixed5s owner watchdog；GUI/DX12/CPU NumPy Tensor，N18复用、N20 reviewer／正常Probe、N22诊断修复 |
| 窗口 | Physics3800单点早期对照，加3900–4050包含端点；最多152个边界。合法阶段未到或原首错提前则自然缺失，不强制补齐，不保证4018再失败 |
| 机器人 | r1主对象、r0同钟对照；r2正式路径保留，不额外读取 |
| PRE位置 | 原callback合法owner内，唯一原update之前；只有四getter语义获确认后，按q→dq→link transforms→link velocities顺序读取并即时copy |
| POST位置 | 同一次capture产生的正式source副本；不补getter、不加第二次update |
| 记录上界 | 两机器人最多304对PRE/POST，若四项均读，最多1216次额外getter调用；是计划记录量，不是新运行时门控 |
| 输出 | q3/dq3变化、父子相对SO(3)变化、两link独立world角速度变化及正确轴投影、last committed命令/actual gap、读取状态与耗时 |
| 身份 | run/schema、robot/task/binding/request ordinal、joint/body名称与索引、每getter前后clock、phase/API顺序、原owner/scope/token、POST source journal引用、正式source复用标记 |
| 不可用 | UNKNOWN/NOT_AVAILABLE并附原因；不伪造零差异、不改变原source或控制决策。无合法owner不绕过guard读取 |
| 开销 | 仅按monotonic记录每API及总耗时，不加性能停止阈值或sleep/wait |

PRE/POST来自callback采样；SAME_BOUNDARY_HANDOFF可能在后续同钟提交出现，必须仍按N22实际scope记录，不能为了“覆盖handoff”在那里伪造另一组PRE或再次同步。新增观测不会拥有控制Authority，不能给controller/Authority传入PRE值。

### 7.3 下一步具体需要解决什么

当前不建议为上述“已证明被动”的命题付出一次长Native预算。优先取得本机106.5.7插件CPU路径的匹配实现或明确厂商合同，逐项确认：四getter是否仅填写TensorDesc、是否调用运动学刷新／fetchResults／共享缓存同步、哪些dirty flag被读写、显式update如何处理link velocity和Jacobian、读取前置条件是什么。须对应本报告所记录的实际插件版本／身份，不以其他版本或PhysX核心某个近似API替代Tensor后端实现。

如果getter确有隐式刷新，直接PRE/POST不适合作为隔离显式update因果的实验。更有判别力的物理位置是**同一求解步中速度积分后、位置／约束修正前后、最终状态发布时**的原生状态；这能区分区间内部变化／位置投影与最终发布缓存。但本轮未发现语义和只读性已确认的该类Tensor子步端口，不虚构回调或实现。普通Python post-physics callback不是这些solver内部阶段，不能改名冒充。

零新增Native读取的替代方式是只复制原getter返回packet和正式source，在既有提交前后作软件一致性分析；这条路径不会新增后端调用，但N21/N22已覆盖关键边界一致性，单独再跑一次并不能区分H1/H2，暂不推荐为它另开App。若未来要研究未确认getter自身的影响，应明确改成“观测干预审查”的新方案，不能沿用“无扰动已证实”的说法；本轮未授权或实施。

## 8. CPU检查与证据边界

本轮一次性脚本放在 `D23=logs/scan_assignment/20261120_s3_c2_n23_native_sync_audit/repro/`。命令从仓库根执行：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261120_s3_c2_n23_native_sync_audit/repro/audit_and_cpu.py
```

**8/8通过，最终测试本体约2.72秒。** 使用原CPU导入屏障，未加载绑定pyd或创建Native view。安装API方法从实际api.py通过AST原样抽取并编译，在SYNTHETIC backend/frontend上调用；没有执行安装模块的顶层 `acquire_tensor_api` 导入。此部分验证实际Python方法体，不冒充真实Native API运行。

| 检查 | 结果／实际范围 |
|---|---|
| 四getter包装 | 每次一次backend调用；同一输出数组复用、copy隔离有效、backend false按原包装抛错；四种shape均覆盖 |
| 同步包装 | 一次backend委派，None/True/False原样返回，没有Python侧step/flush；内部Native行为仍未知 |
| 可辨识性反例 | 两种合成后端状态更新机制产生相同PRE/POST，证明相等不足以定位隐式刷新 |
| 真实M3 TeamNative | 两个合成边界，一次共同同步在三机原getter前；原provider消费者只消费已存sample；无额外同步/getter |
| 原同步异常 | 原同步ValueError传播，原team失败记录形成，source boundary未成功，无新增异常隔离 |
| 版本隔离 | 原N22 schema／H4320/D12/K360、旧N20 selection保持；拟议新selection被真实消费者拒绝；旧诊断未新增link getter |
| N22真实owner／关闭回归 | 真实callback及same_boundary_owner、无owner native_clock拒绝、保存clock、finally落盘和幂等close通过 |
| N22原adapter事务回归 | 诊断开关不改变真实两步CPU候选、commit、generation和计数；owner标签对应transaction |

相关15个现有源码／测试文件AST通过且SHA与本轮前态一致；一次性审查脚本单独检查AST。没有新生产代码，因此没有声称“新观测开启”的调用链已通过，也没有重跑N15长控制轨迹、全HAPPO/Checkpoint或N21全raw reviewer。CPU物理、getter返回和同步行为均明确为SYNTHETIC；不能用这些通过项消除Native隐藏副作用UNKNOWN。

## 9. 工作树与历史保护

本轮开始branch=main，HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，暂存差异为空。使用 `--untracked-files=all` 保存完整dirty/untracked状态132行；与N22默认目录折叠显示的109行不是同一统计口径，不据此推断用户新增了23项修改。

记录15个相关生产／测试文件的当前字节身份，保存导航原字节；未用HEAD覆盖源码。N21/N22两份原报告hash及9项必要历史证据size/mtime只读核对，包含N21 raw/sidecar和N22紧凑输入／分析／CPU／交付结果。未读取、复制或hash历史大型raw，未改写旧report、sidecar、raw或旧辅助脚本。

最终只增加N23报告和本机辅助证据，向TASK_PROGRESS/REPORT_INDEX前置追加当前条目，历史正文完整保留。HEAD/branch/index内容相同，相关源码及安装身份相同，报告链接和 `git diff --check` 通过；详细结果见delivery_checks。未运行任何Git写命令，不提供commit message。

## 10. 辅助证据对应表

以下logs受原ignore规则约束，为本机可核验材料；不暗示新checkout包含，也不让生产实现依赖这些dated脚本。

| 结论／检查 | 文件 | 定位及限制 |
|---|---|---|
| 前态与保留身份 | [baseline.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n23_native_sync_audit/repro/baseline.json) | HEAD/branch/index、完整status、15源码SHA、历史引用；没有raw全文hash |
| 实际API和后端边界 | [api_audit.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n23_native_sync_audit/repro/api_audit.json) | 精确方法行号/calls/assignments、安装文件hash、编译边界与搜索范围、N21原source引用 |
| 8项定向CPU | [audit_and_cpu.py](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n23_native_sync_audit/repro/audit_and_cpu.py)、[cpu_checks.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n23_native_sync_audit/repro/cpu_checks.json) | 真实Python／TeamNative + SYNTHETIC端口；不是Native不扰动证明 |
| 条件式观测设计 | [observation_design.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n23_native_sync_audit/repro/observation_design.json) | DESIGN_ONLY、registered=false、窗口/字段/身份/开销、推荐暂不运行及替代位置 |
| 保留的当前生产链 | [TeamNative](../../../../../../../../scripts/environments/_cr12_multi_robot_native.py)、[provider](../../../../../../../../scripts/environments/_cr12_mobile_native.py)、[adapter](../../../../../../../../scripts/environments/_cr12_mounted_numpy_adapter.py)、[runtime](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)、[N22诊断](../../../../../../../../scripts/environments/_cr12_tracking_diagnostic.py) | 本轮未修改；原同步、source、反馈、提交与close路径 |
| 最终检查 | [delivery_checks.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n23_native_sync_audit/repro/delivery_checks.json) | AST／链接／Git diff／HEAD/index／历史保护 |

本轮停止，等待GPT独立审阅；不自动启动Native，不改变正式控制条件，不进入C3。
