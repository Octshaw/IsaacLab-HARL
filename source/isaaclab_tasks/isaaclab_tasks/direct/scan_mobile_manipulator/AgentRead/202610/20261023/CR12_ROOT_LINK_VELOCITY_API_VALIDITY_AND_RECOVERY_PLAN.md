# CR12 Root–Link Velocity API：版本对应的有效性审查与最小补证方案

日期：2026-10-23。前轮同 boundary 补读诊断已获本轮任务书限定接受；本轮资料与方案 **待 GPT／用户审阅**。本轮 App=0、真实 physics=0、真实 native 调用=0；未修改生产、正式 Q、profile、installed 或物理配置，未创建 attempt，未对外发送材料。

## 1. 九项直接回答

1. **实际加载版本已确认到扩展层。** Isaac Sim App 4.5.0，Kit `106.5.0+release.162521.d02c707b.gl`；`omni.physics.tensors` 与实际提供 `physx` backend 的 `omni.physx.tensors` 均为 **106.5.7**，不是日志中曾注册的缓存106.5.3。更细 PhysX SDK commit／后端二进制 build 未确认，不作为本轮的新前置条件。
2. **本机已满足 NumPy 的明确数据管线条件。** `FrontendNumpy`、backend ordinal −1、view valid；GPU dynamics 与 CPU tensor pipeline 可以并存。当前原首读在已有完成步、合法 owner 内执行；没有找到要求在这两个 getter 之间再刷新、等待或同步的本版本合同。成功返回不另附状态代际或逐分量有效性证书。
3. **未取得适用于本版本的全零 link 返回解释。** 文档未将全零定义为无效哨兵，也未规定 sleep 时必须出现“link零/root非零”。不能把全零直接判错，也不能把成功调用直接等同于本次返回可信。
4. **没有发现足以支持 A/B 直接修复的用法差异或匹配修复。** 原 `update_articulations_kinematic()` 的文档用途主要是用户设置关节状态后更新 link 运动学；不是已文档化的速度刷新补救。`flush()` 本机明确已废弃且无作用。其他版本 Direct GPU 模式的 sleep 修复与本配置不能直接对应。
5. **文档事实、历史事实与推断分开。** 106.5.7 本机定义和测试是直接来源；107.0网页只作邻近版本旁证。两路各自重复稳定是已接受运行事实；“sleep可能相关”仍是待区分解释，不能写为根因。
6. **唯一优先方向为 C：首次分歧时只增加一次受支持的只读 sleep 查询。** 实际接口是 `IPhysxSimulation.is_sleeping(stage_id: int, body_path: int) -> bool`，不是 tensor `ArticulationView` 的方法。查询已有 AGV link，不再补读速度、不多走物理步；它提供此前未记录的状态量，且不要求暴露 backend generation。
7. **下一轮最小正式变化是独立诊断口、原 hook 位置、薄 profile／监督注册及对应定向 Q。** 原速度来源、比较算术、PARK、FD、加速度与只读消费者数学均不修改。具体清单见§7，本轮尚未接线。
8. **真正需要的新证据是首差异时该已绑定对象的实际 sleep 返回及调用上下文。** True／False分别支持接口报告的共现／不共现；异常、未绑定或非法返回为 UNKNOWN。任一结果均不直接认证速度，也不恢复原 source。无分歧则 NOT_RUN，不延窗。
9. **维护方问题草稿已放在本文附录，未发送。** 只问当前版本下两API的有效性差别及必要读取步骤／已知修复；无须等待回复完成本轮。草稿是证据摘要，不是已经验证的 standalone reproducer。

**当前仍不能给消费者指定新的可信 canonical 速度。** 两路比较具有同一对象、同一物理量的语义依据，但未找到“每次独立 getter 必定代表同一最新状态”的明文保证。已发生冲突的 source 不能合并成可信 actual；本轮也没有依据把原冲突降为 warning。C 方案缩小下一次决策所需的信息缺口，不承诺一次查询即可恢复消费者。

## 2. 依据、范围与输入绑定

主依据是[已接受的同 boundary 补读报告](CR12_ROOT_BODY_COM_TWIST_SAME_BOUNDARY_REREAD_RUNTIME_REPORT.md)，直接来源依据是[源码定位报告](../20261021/CR12_ROOT_BODY_COM_TWIST_SOURCE_LOCALIZATION_AND_REPAIR_PLAN.md)。消费者只定向对照[停车观察报告](../20261021/CR12_TASK_STATION_PARKING_OBSERVATION_IMPLEMENTATION_AND_RUNTIME_REPORT.md)及现行源码，没有重新审查映射、COM换点、独立copy或完整路线。

缩写：`E=scripts/environments/`，`D=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/`；`L=logs/scan_assignment/20261023_cr12_root_body_twist_reread/`；`R=logs/scan_assignment/20261023_cr12_velocity_api_validity/repro/`；`P=C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/extsPhysics/`。

直接 repo／installed 文件与 `L/attempt_01/preflight.json` 对照。选定绑定项中，当前与 App 当时不同的仅有 `_cr12_root_body_twist_reread_supervision.py` 及其对应正式Q；两者均匹配退出后的 CPU02，是前轮静态／观测 identity schema 离线修正。原读取、adapter、runtime和相关消费者源码与App绑定一致。新检查的安装文档／测试／toml只绑定本轮现存文件，未假称它们全部进入了旧App preflight。

当前独立认证依据为 `L/attempt_01/offline_review_01.json`：诊断成功、原source PARTIAL、原artifact未变。原 `supervisor_result.json` 的schema假拒绝历史保持，未将其改写成从未失败。本轮只读紧凑JSON和已有Kit日志；没有打开或重新解析254MB physics raw，没有重跑原reviewer。

## 3. 必要版本与实际配置

| 项目 | 安装／声明 | 已有运行的实际证据 | 解释边界 |
|---|---|---|---|
| Isaac Sim | `isaacsim-4.5.0.0.dist-info/METADATA:2–3`；`isaacsim/VERSION` 为 `4.5.0-rc.36+release.19112.f59b3005.gl` | Kit日志第4行 App Version=`4.5.0` | 包版本、build字符串、App版本分别记录，不合成一个臆测版本 |
| Kit／Kernel | 不从依赖声明推断 | 同日志第4行 Kit=`106.5.0+release.162521.d02c707b.gl`；Kernel=`180.6+release.7436.c5558fdf.gl` | Kit不是106.5.7；106.5.7是相关扩展版本 |
| tensors接口 | `P/omni.physics.tensors/config/extension.toml:2`，106.5.7 | 日志4151行实际startup | Python wrapper与App preflight匹配 |
| PhysX tensors实现 | `P/omni.physx.tensors/config/extension.toml:2,23–24`，106.5.7，依赖同版interface／physx | 4182 startup；4185启动该目录的`bin/omni.physx.tensors.plugin.dll`；4187注册`physx` simulation backend | 有实际提供者关联；未反编译DLL，未确定更细SDK commit |
| PhysX／foundation | 两者toml均106.5.7 | 4118／4079行实际startup | 早期缓存106.5.3注册不是本次采用版本 |
| NumPy frontend | `P/omni.physics.tensors/omni/physics/tensors/impl/frontend_np.py`；`api.py:35–42`要求ordinal −1 | `result.json.runtime.mounted_backend.identity`：FrontendNumpy、−1、valid=true、共享同simulation frontend | 这是CPU数据管线；不能等同于CPU dynamics |
| 运行模式 | preflight绑定原GPU dynamics／GPU broadphase／TGS，`suppress_readback=false`，Fabric-off | result与已接受报告中的单simulation view、floating articulation、串行owner | Fabric-off不自动成为速度有效性保证 |

本机扩展版本与 [Kit 106官方Registry](https://docs.omniverse.nvidia.com/kit/docs/kit-registry-reference/latest/106/shared.html)所列106.5.7对应；Registry只作发布对应旁证，实际加载结论来自上述旧日志。

`omni.physics.tensors.tests/config/extension.toml`未单列package version，本轮记 `NOT_DECLARED`；不能为这个可选字段缺失启动App，也不能把该测试包自行标成一次已经执行的106.5.7测试结果。其路径和依赖作为安装源码证据保留。

## 4. 三个API的有效性合同与本机用法

本节主要依据本机 `P/omni.physics.tensors/omni/physics/tensors/impl/api.py`。公开网页见§5，不能用107.0静默替代本机定义。

| 问题 | `ArticulationView.get_root_velocities()` | `ArticulationView.get_link_velocities()` | `SimulationView.update_articulations_kinematic()` |
|---|---|---|---|
| 对象／返回 | 根link六分量，`(count,6)`；本次`[1,6]`，源码1296–1320 | 全部link六分量，`(count,max_links,6)`；本次`[1,7,6]`，1214–1240 | 所有articulation的kinematic state；419–433；无速度向量返回合同 |
| 坐标／参考点／单位 | 本机这段docstring只说线／角速度，未完整写world／COM／单位；沿用已接受的Lab语义对照：world COM，前三分量m/s、后三分量rad/s | 同左；映射后的AGV行与root比较已有依据，不重新做COM审计 | 更新后的link transforms与用户最新joint states关联，不提供另一组world COM速度真值 |
| 可调用阶段／更新 | 应在底层对象/view有效且结果可读取的模拟阶段；本段未列额外专用refresh或同步步骤 | 同左；没有要求在两getter间再update的说明 | 文档例是set_dof_positions后、另一步前更新link运动学；GPU例要求更新link kinematics |
| NumPy＋GPU dynamics | 公共factory仅拒绝NumPy＋GPU **pipeline**，本次ordinal −1满足明确条件 | 同左；官方GPU/CPU测试提供场景组合旁证 | 本机已按原合同每source调用一次；没有证据要求第二次或移动位置 |
| 成功与异常 | backend getter返回false时抛异常，成功则返回其输出tensor | 同左 | Python直接返回backend调用结果；docstring未承诺刷新两个速度缓存 |
| 成功是否证明有效／新鲜 | 表示调用报告成功、按接口意图取得速度；没有逐分量写入完成位、生成号或freshness后置条件，不能据此推导这次冲突的一侧正确 | 同左；也不能反向断言“成功从不可信” | 不能将调用成功解释为两路速度已经同步 |
| 跨getter同一状态 | 未发现显式原子快照／同代际保证 | 未发现显式原子快照／同代际保证 | 未发现负责建立该保证的说明 |
| 全零／sleep含义 | 未规定非零一定是最新；未规定sleep时本getter的输出行为 | 未规定全零为错误哨兵、sleep专用值或保证有效的零 | 未规定对sleep/inactive速度返回的恢复行为 |

world COM语义沿用 `source/isaaclab/isaaclab/assets/articulation/articulation_data.py:714–723,902–912` 与前轮已接受定位；**Lab缓存没有进入本次NumPy路径**。线速度的m/s解释沿用当前米制场景，不将Python shape说明夸大成完整的单位合同。

### 4.1 明确支持的管线条件与官方测试边界

本机factory `api.py:35–42`按backend ordinal判断NumPy是否可用；`117`说明NumPy仅CPU数据。本机 `P/omni.physics.tensors.tests/omni/physicstensorstests/scripts/tests.py:5714–5721`分别定义root velocity的CPU/CPU、GPU/CPU、GPU/GPU测试；`scenario.py:43–45,91,111,725–726`将dynamics与pipeline分开配置。GPU/CPU测试使用 **Warp CPU frontend**，不是本次NumPy实测替代物。

该测试 `tests.py:1940–1974`设置root初速度，在step10读取root及link并分别与预期速度比较，`rtol=1e-3、atol=1e-3`；它说明两API在GPU/CPU组合中有官方使用路径。它不覆盖本次自然驻停、全link归零、Fabric-off和NumPy配置，也不能把测试容差迁移为本项目新阈值。本轮未执行这些native测试。

### 4.2 当前阶段是否缺少受支持的同步动作

当前 `_cr12_mobile_native.py:227–258`每source保留一次update及原8-getter顺序；`_cr12_task_station_planar_runtime.py:453–478`在完成首读和前置mounted/contact、passive、targets检查后才进入诊断与原writer。前轮认证公共clock为pre=post、pending0、OUTSIDE_STEP，并持有原串行owner。它提供完成的外部采样边界，不能证明隐藏backend缓存同代际。

本机官方memory-stage测试使用simulate后blocking fetch再查询；这是一套测试循环的结果完成方式，不能据此在现有已完成步的owned循环中再插入fetch。**未找到当前缺少必须同步步骤的明确证据，因此不选择A类“追加refresh试试”。** 原update保留也不等于已证明它对这次速度问题有修复作用。`api.py:395–397`明示flush废弃且无效果，排除将它当候选。

### 4.3 实际存在的只读状态口

| 本机接口 | 位置及承诺 | 不承诺 |
|---|---|---|
| `SimulationView.is_valid` property | `api.py:122–131`；底层对象移除等情况会使view失效，访问不安全 | 不是速度freshness、sleep或零值有效标志 |
| `SimulationView.check()` | `api.py:444–461`；检查所建views的底层对象有效性，返回bool | 不是共同速度代际证明 |
| `ArticulationView.check()` | `api.py:2766–2780`；底层physics objects有效性 | 不是数据逐分量有效性证明 |
| `IPhysxSimulation.is_sleeping(stage_id:int, body_path:int)->bool` | `P/omni.physx/omni/physx/bindings/_physx.pyi:1164,1311–1320`；body_path用`PhysicsSchemaTools.sdfPathToInt`编码，True表示asleep。入口`omni/physx/__init__.py:31` | 未说明invalid-path的返回语义；不是tensor view方法，也不是任一速度缓存的有效位 |

本机 `P/omni.physx.tests/omni/physxtests/tests/PhysicsArticulationRootAPI.py:246–269`使用固定articulation容器，`:271–294`使用floating articulation的动态link，实际调用此sleep查询并断言状态。因此不是借用其他对象同名接口。但测试使用主动sleep/wake，`testBases/articulationTestBase.py:64–65`设sleepThreshold=0，普通scene未专门启用GPU，`utils/physicsBase.py:203–225`用simulate/fetch。**这些测试只支持接口及对象选址依据，不证明本次GPU自然休眠时的表现。** 本轮只静态读取，未迁移测试中的任何写操作。

没有在这条已检查公开路径找到速度generation或逐包有效位；该缺失不升级为项目必须停等内部证明的新条件。USD authored sleepThreshold是配置，不能替代运行时sleep返回。

## 5. 公开一手资料及版本边界

检索日期2026-10-23，只使用公开API名、版本和通用现象；未向搜索服务发送私有路径、向量、资产或报告。检索得到可用只读口及明确缺口后收敛，没有扩展驱动／全平台调查。

| 资料 | 版本／日期 | 直接支持 | 与本机差异及仍需验证 |
|---|---|---|---|
| [Kit 106 Registry](https://docs.omniverse.nvidia.com/kit/docs/kit-registry-reference/latest/106/shared.html) | 106系列目录，当前列106.5.7 | interface、physx与physx.tensors发布版本对应 | 不是本机加载或运行测试，加载用旧Kit日志确认 |
| [Tensors Python API](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/extensions/runtime/source/omni.physics.tensors/docs/api/python.html) | **107.0**，页面更新2025-03-18 | NumPy CPU条件、两个getter的对象/shape/异常与update运动学用途，与本机相应定义一致 | 邻近版本旁证；没有取得适用106.5.7的零返回／共同状态保证 |
| [PhysX Python API：is_sleeping](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/extensions/runtime/source/omni.physx/docs/api/python.html#omni.physx.bindings._physx.IPhysxSimulation.is_sleeping) | **107.0**；[104.0档案](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/104.0/source/extensions/omni.physx/docs/index.html)也有该签名 | stage ID＋编码body path、布尔sleep状态 | 以本机pyi及官方安装测试确认本版本存在；当前GPU路径尚未调用此口 |
| [Simulation Control：Sleeping](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/107.0/dev_guide/simulation_control/simulation_control.html#sleeping) | **107.0** | sleep减少静止动态对象的模拟更新；配置阈值与状态不同 | 一般机制说明没有解释root/link不同值，不构成本次根因 |
| [OmniPhysics changelog](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/109.0/extensions/ux/source/omni.physx.bundle/docs/CHANGELOG.html) | **109.0.8，2025-12-10** | C++ API创建DIRECT_GPU_API场景时设置eDISABLE_SLEEPING的修复条目 | 版本与模式均不同，未关联本机两getter；不支持默认升级、关sleep或切pipeline |

[106.5 API档案](https://docs.omniverse.nvidia.com/kit/docs/omni_physics/106.5/extensions/runtime/source/omni.physics.tensors/docs/api/python.html)本次返回403；106.5.7对应路径不可访问。无法访问仅表示本次未取得网页，不证明API缺陷或能力不存在。因有本机106.5.7定义，未用最新网页替换它。

本机两份tensors `docs/CHANGELOG.md`至106.5.7仅提供版本提升条目，未取得该现象的修复说明。定向检索未获得与本配置和现象匹配的维护者确认、修复commit或对应回归测试；不宣称不存在缺陷。公开上游PhysX main实现未与本机backend建立版本／调用关联，不用于判定本机零值来源。

## 6. 与已接受四包现象的对应

| 已有观察 | 资料明确说明／缺口 | 相容性与结论级别 |
|---|---|---|
| c1…920逐值相等，c921／row919全7×6 link零、root非零 | API分别返回root和各link的六速度；没有全零哨兵约定 | **历史确认**。同一物理量应可比较，但不能推出此时任一返回已认证 |
| 固定L→R后R1=R0、完整L1=L0 | wrapper各次转调backend；未承诺刷新同代际 | **历史确认**：该boundary重复稳定。不能证明fresh，也不支持原样重试作为修复 |
| 全部7行一起零 | sleep是对象状态；未取得本版本getter在sleep时的输出规则 | **合理待验解释**：可能与articulation整体状态变化共现；还可能是其他返回路径问题。不能仅凭行数定因 |
| root保持非零 | 无证据规定sleep时root应保存旧值 | **UNKNOWN**：不能认定root陈旧；“sleep即可完整解释两路差异”尚不成立 |
| GPU dynamics＋CPU NumPy，Fabric-off | NumPy允许CPU pipeline；官方GPU/CPU速度测试存在 | **源码确认**：未发现这一组合本身违反明确前置；测试与本次自然驻停不等价 |
| 原copy及可见buffer前后不变 | 对象有效标志不保证数据freshness | **历史确认**：无需重审项目copy；不能反推隐藏buffer无变化 |

原最大六分量差为`0.00014909461606293917`，argmax为world wy（rad/s）；线部分量最大差为`7.434829603880644e-5 m/s`。本轮不重复导出四包，不将混合max-abs称为线速度范数，不增加“接近即正确”标准。

现有比较有用途：防止root运动／PARK与全body运动学混用互相矛盾的actual。尚缺的是各自返回可用条件的证据，而不是证明该门必须永久使用1e-4。若未来有明确语义差别，才审查B类source/比较修订；本轮没有足够依据选更容易过PARK的一路，也不把两字段指向同一数据后称冗余校验通过。

## 7. 唯一优先 C：首次分歧的一次 sleep 状态观测

### 7.1 目的与必要性

新量只回答：**当两路速度首次精确分歧时，同一已绑定articulation link是否被现有PhysX接口报告为sleep？** 前轮没有读取该状态，重复速度不能回答。一次同boundary只读查询比首错后再走若干physics更小，不主动推进physics、不写物理状态或更改配置，也不要求解释内部全部缓存。

这不是新的安全门、PARK条件或速度有效位。True、False、UNKNOWN均保留原sample和原数值检查。缺少可选sleep结果不能自行扩大成整个项目阻断；本取证结果可为INCONCLUSIVE。持久化失败、真实owner/clock失效或严重native错误仍按实际适用的原保护处置。

### 7.2 精确的候选调用与时序（尚未实施）

1. 继承原M1N1、FIXTURE_ONLY、站位`(0.3,0,0.053,π/12)`、固定Scanner世界目标、N900／903 targets、GPU/TGS、CPU NumPy、Fabric-off、单view、原PD／solver／sleep参数和原owner循环。重走路线仅为到达已复现的驻停状态，不重新验收已接受的运动能力。
2. 原update和8-getter、独立copy、clock与前置独立硬检查保持。仍仅在fresh b派生的rows903…1023首次合法有限COM六分量精确不等时触发；不硬编码row919/c921，不要求全零或超过1e-4，±0数值相等。
3. 先durable保存原R0／完整L0及sample refs、原比较、mapping、Stage/view/PLAY、owner和clock。原sample保持待检查；没有source receipt。一次锁存先于额外调用。
4. 只调用一次 `get_physx_simulation_interface().is_sleeping(stage_id, encoded_body_path)`。`stage_id`取现有运行身份的真实Stage ID（`run_cr12_carrier_transfer.py:178–181`）；**不使用tensor factory默认参数−1冒充Stage ID**。body取既有`info['body_paths']['agv']`并用`PhysicsSchemaTools.sdfPathToInt`编码。本次已确认articulation prim和该body均为`/World/CR12/agv`，不再对相同路径读第二次，也不新建tensor view。
5. 保存attempted／returned／exception、原始返回类型和值、调用前后原context及相关错误事件。只有实际bool才解释为接口报告True或False；None、非bool、异常、已知对象绑定不成立或context失效保持UNKNOWN及原事实，不能`bool(None)`或异常转False。没有文档化invalid-path哨兵，所以False只在已有对象绑定成立的范围内解释，不另造“False就是查询成功”规则。
6. 保留原sample逐值不变。context仍合法时照常执行原writer；原门失败则原异常、PARTIAL和未执行项保持。若首分歧在容差内且所有原检查通过，保留这一次原source结果，并在同boundary按诊断终点收口。context失效时不得继续使用失效对象，原guard记NOT_RUN；CPU对副本复算不能变成runtime source。
7. 不启用旧L→R补读事务。新增速度getter=0、sleep query≤1、update=0、physics=0、控制写入=0。缺失可选接口时记录NOT_AVAILABLE／UNKNOWN，不试其他同名口、不重建view、不重试。诊断或原首错后不为snapshot推进；无分歧自然到原终点则sleep NOT_RUN／NOT_REPRODUCED，不延窗。

首读后的sleep查询仍是一个native调用，不能预先证明其内部绝无同步或其他副作用；依据是受支持只读接口，而非内部实现证明。保存上下文和原副本限制外部行为结论，不能把它当成速度原子快照。

### 7.3 结果如何改变下一步

| 可能结果 | 能支持／否定的解释 | 下一步决定 |
|---|---|---|
| 分歧＋有效绑定下True | 接口报告sleep与分歧共现；不能证明link零正确或root陈旧，也不能定位入睡时刻 | 将后续合同问题具体化为sleep状态下这两个getter的有效性；只有取得依据后才考虑B类条件来源/比较方案。不再盲目加refresh或重复速度读取 |
| 分歧＋有效绑定下False | 在该接口报告层面不支持“查询时对象已sleep”；不能把其GPU实现全面可靠性当作已证实 | 降低sleep解释优先级，关注非sleep返回／读取阶段差异，向维护方提出awake条件下的两API有效性问题；不改sleep参数寻求通过 |
| 异常／无接口／非bool／绑定或context异常 | 此状态量未取得可信解释，INCONCLUSIVE；不是awake，也不是零速度 | 保存具体错误与版本/选址，先判断此查询在当前GPU场景是否受支持；不自动把维护方回复变为整个项目统一前置 |
| 无首次分歧 | 该运行未复现，sleep查询NOT_RUN | 不为得到bool追加App，不宣称历史问题修复 |

这次方案**不区分**sleep入场前后速度更新的因果顺序、缓存实现和下一物理步是否会恢复；不声称它解决所有缺口。如果本地查询未能取得有意义信息，最小待答问题是§10中的返回有效性／支持调用步骤，不能继续把“研究backend内部”作为无限任务。

### 7.4 下一轮最小正式改动与消费者范围

| 接线位置 | 具体变化建议 | 保持与验证重点 |
|---|---|---|
| 薄入口／profile／现有owned supervisor注册 | 仅显式诊断profile注入已存在的sleep查询回调，普通profile不启用；复用原循环和关闭 | 不是新的物理backend，旧剩余App不继承。本轮没有创建profile/入口/attempt |
| `_cr12_mounted_numpy_adapter.py`及独立诊断helper | 一次性独立事件口；真实stage/body来源、原refs、原始bool／异常及前后context | 不经业务`_get`覆盖packets/cache，不增加source acquisition；独立计数一个只读query |
| `_cr12_task_station_planar_runtime.py:460–478` | 前置独立检查后、原writer前的现有诊断位置接新事务 | 不先关闭owner或传播原source错误；不启用旧L→R；原失败封存`:624–656`保留 |
| 直接supervision与定向Q | 重建第一次合法分歧、原包先保存、唯一query、原始返回与原guard结果 | 检查错Stage/path、None／False混淆、异常、额外query、sample替换、原partial不升级；短fixture即可 |

**不需要改动的消费者**：`_cr12_mobile_native.py:419–444`的root/body与instantaneous twist；`_cr12_identifiable_translation_runtime.py:63–77`及contract`:339–379`的speed／tracking／FD；`_cr12_task_station_planar_contract.py:550–565`的root与carrier四项PARK；`_cr12_task_station_planar_handoff.py:328–346,448–480`的完整source与snapshot约束、`:132–162`的DLS数学。只删除首个root/body门仍留下instantaneous依赖，不能称问题已解决。

可信actual仍是需求；这个候选不改变其语义。新的canonical或把sleep布尔接入资格判定都属于另一个待审合同变化，未包含在此最小候选内。

## 8. 下一轮真实验证的唯一具体建议（未授权／未执行）

建议 **1个新fresh App**，沿原owned supervisor。constructor≤180s、Stage≤120 outer且≤120s、PLAY≤2400 outer且≤360s、所属树≤900s，closing≤60s含于900s，沿用末5秒回收。单App足以回答一次新状态查询；不因sleep结果、不复现或速度仍分歧再开App。本轮没有沿用任何旧额度。

物理上限继承init≤4、measurement≤1023、drain≤4、total started/completed≤1031，source≤1027、carrier targets≤903；新增sleep native query≤1，额外velocity getter/update/physics/control均0。此前第一差异919只是预计取证位置，不是新的固定触发时刻。首次分歧完成同boundary取证与原检查后、独立硬错或原固定终点即停止；到站本身不提前结束观察，禁止为拿到后续PARK／snapshot而越过上述终点。

支持候选的成功标准是取得绑定明确的实际sleep返回与原样本判定，不要求True、不要求速度一致或PARK通过；query不支持／绑定异常会否定本次取证能力，不能通过补值获得成功。普通查询异常或接口不可用记UNKNOWN，context仍合法时原guard照旧，再按本次诊断终点收口；不新增业务数值硬门。真实context失效或原保护认定的严重native错误则保存已有证据，停止依赖失效context的调用并收口，不换view、不清错继续。

未来实施前只需新增事务的最小CPU反例：一条合法True与False、缺失／非bool／异常不转False、错误身份/clock、一次锁存、原首读不覆盖、原PARTIAL不升级、未触发无query。无需重新跑旧28/63、921组、完整synthetic或关闭smoke。此段是下一轮具体实施／验证清单，不是本轮新增权限。

## 9. 本轮检查与历史边界

本轮没有新增运行候选函数或改消费者算法；C方案以精确调用/事件/处置合同交付，因此没有为了PASS数量制造synthetic套件。纯CPU的 `R/audit_inputs.py` 只用标准库静态读取、AST定位和定向SHA比较；解释器确认为 `C:/isaacenvs/isaac45_harl/python.exe`。静态检查完成，不能证明native查询在本配置下的行为。

该脚本首次遇到可选测试扩展未声明version时发生解析错误，在写产物前终止；修正为NOT_DECLARED后完成。加载日志摘录也收窄至实际startup／plugin／backend行。两项都是本轮分析脚本问题，没有动历史证据或物理配置。

保护范围为21项直接repo/正式Q/AGENTS、21项直接installed元数据/接口/测试、11项历史紧凑证据/日志/报告，沿用前轮map的30项资产；另核对真实user.config的SHA/size/mtime、HEAD/index和大raw的size/mtime。不新建全仓或全安装库存，不重新hash或解析大raw。最终保护见 `R/final_integrity.json`；不是全系统未变声明。

历史事实保持：诊断COMPLETE；原source PARTIAL／原一致性FAIL；903消费与到站PASS；16点／15区间PREFIX_ONLY，PARK未建立、snapshot／preview NOT_RUN、控制权限NONE；两次加速度DEVIATION；原自动reviewer假拒绝和退出后独立修正分别保留。前轮1 App／208.093s／40身份自然退出、app.close返回UNKNOWN不由本轮重审。未宣称ROOT_BODY_FIXED、sleep/cache根因、ground truth、arm可使能或实体硬件安全。

工作目录 `E:/Project/IsaacLab_HARL`。本轮主要静态命令如下；无native模块导入、App、CUDA或真实getter：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261023_cr12_velocity_api_validity/repro/audit_inputs.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261023_cr12_velocity_api_validity/repro/audit_inputs.py --final
```

该脚本输出采用exclusive创建，已有结果不应原样覆盖。源码、日志行定位及网络资料均通过只读查询取得。TASK_PROGRESS仅增加本轮交接，旧正文按字节保留；REPORT_INDEX仅更新当前主题。无Git写操作、无环境升级、无对外发送。

## 10. 未发送的维护方问题草稿

以下为去除私有路径／资产标识的英文草稿，**不是已验证独立最小复现程序**；没有附件上传，没有实际发送。

> We use Isaac Sim 4.5.0, Kit 106.5.0 (release.162521), and loaded omni.physics.tensors / omni.physx.tensors 106.5.7 on Windows. The scene uses GPU dynamics, TGS, Fabric disabled, and a single NumPy tensor simulation view with backend device ordinal -1 and readback enabled. A floating articulation has seven links.
>
> After each completed simulation boundary, the existing sequence calls update_articulations_kinematic once, then root transform, root velocity, link transforms, link velocities, COM, q, dq and J. Independent copies are retained. Root and mapped root-link velocities previously matched. During a post-target, no-submission observation window, the all-link-zero/root-nonzero first-read discrepancy appeared in two runs: all 7×6 link components were exactly zero. In one of those runs, a fixed same-boundary link-then-root reread gave L1=L0 and R1=R0; saved samples and observable buffers did not change. Runtime sleep state was not recorded.
>
> 1. In this version and CPU tensor pipeline with GPU dynamics, do these two getters have different validity or output semantics for sleeping/inactive articulations? Is a successful all-zero link return distinguishable from unavailable/stale data through a supported read-only API?
> 2. Is there a required supported sampling/update step, known limitation, or specific fix relevant to this discrepancy? We have identified IPhysxSimulation.is_sleeping for a proposed observation, but do not treat its result as velocity validity.

草稿未指定引擎bug，不把已排除的项目copy问题扩大成排除所有后端解释。若将来外发，仍须另行明确授权；本轮不等待回复，也不打包私有USD、源码或大raw。

## 11. 必要证据入口

| 结论／检查项 | 文件位置 | 定位与限制 |
|---|---|---|
| 本轮静态版本、source绑定和保护基线 | [contract_evidence.json](../../../../../../../../logs/scan_assignment/20261023_cr12_velocity_api_validity/repro/contract_evidence.json) | actual_load_markers、extension_versions、app_binding；不是运行结果 |
| 定向静态脚本／最终保护 | [audit_inputs.py](../../../../../../../../logs/scan_assignment/20261023_cr12_velocity_api_validity/repro/audit_inputs.py)、[final_integrity.json](../../../../../../../../logs/scan_assignment/20261023_cr12_velocity_api_validity/repro/final_integrity.json) | 标准库静态操作、raw未打开；范围内文件保护 |
| 已接受四包 | [前轮投影](../../../../../../../../logs/scan_assignment/20261023_cr12_root_body_twist_reread/attempt_01/reread_projection.json) | vectors／full_arrays／原refs；本轮不重导出、不重验映射 |
| 当前独立认证依据 | [前轮offline_review_01.json](../../../../../../../../logs/scan_assignment/20261023_cr12_root_body_twist_reread/attempt_01/offline_review_01.json) | 原source PARTIAL与诊断COMPLETE并存；未运行旧reviewer |
| 实际版本加载 | [已有Kit日志](../../../../../../../../logs/scan_assignment/20261023_cr12_root_body_twist_reread/attempt_01/kit_20261023_094027.log) | 第4、4079、4118、4151、4182、4185、4187行；日志时区与本机日期分别保留 |
| NumPy实际身份／原输入 | `L/attempt_01/result.json`、`preflight.json`、`command.json` | runtime.mounted_backend.identity、GPU/readback/Fabric与源码绑定；磁盘配置不单独代表已加载 |
| 本版本API和sleep测试 | 本文§4的`P/`路径与行号 | 安装源码只读；文件SHA在本轮证据中，未运行native测试 |

`logs/`及安装文件均为本机可取材料，不能暗示新checkout自动包含。完成版本对应、有效性缺口和唯一最小补证设计后停止；本轮未授予新的生产接线或真实验证资格。
