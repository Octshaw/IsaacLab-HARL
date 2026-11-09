# CR12 Carrier GC Pipeline：CPU Tensor 目标能力探针

日期：2026-10-12（Asia/Shanghai）。状态：**PENDING_USER_REVIEW**。

## 1. 本轮结论与授权边界

已实施并真实运行唯一候选 **GPU dynamics＋CPU tensor pipeline／Torch CPU `RigidBodyView.set_kinematic_targets`**。新独立预算使用 **1/2 App** 后停止。CPU准入和GC配置成立；首个目标调用正常返回 `None`，没有同次native拒绝错误，但恰好一个physics步骤后的独立native位姿仍为初态，触发 **`POST_STEP_TARGET_MISMATCH`**。第一阻断属于**目标位姿响应**，不是配置形成、明确API未实现或速度零值。

本次只能确认 **TARGET_CALL_ACCEPTED / TARGET_POSE_RESPONSE_NOT_OBSERVED / GC_CAPABILITY_PROBE_STOP**。内部目标消费及未响应原因仍为 UNKNOWN，不推断所有GC配置或该接口普遍不支持。后两目标及两次停发观察均 NOT_RUN；不能授予完整目标消费资格。

| 层 | 本次结论 | 范围与限制 |
|---|---|---|
| A CPU_IMPLEMENTATION_AND_ADMISSION | PASS | 35个不重复方法、99个子例；合成物理不证明native能力 |
| B GC_CONFIGURATION_OBSERVED | 已观察 | 场景/公共读回GPU dynamics、GPU broadphase/TGS；native ordinal=-1及原始CPU tensor |
| C TARGET_CALL_ACCEPTED | 已观察1次 | 真实API正常返回None；没有native错误；不等于目标消费 |
| D PHYSICS_COUPLED_TARGET_POSE_RESPONSE | 未建立，首目标失配 | post匹配0、可区分位姿响应0；完整五步协议不成立 |
| E REPEATED_TARGET_AND_NO_SUBMISSION_HOLD | NOT_RUN | 目标2、3及hold1、2均未执行，不能把未运行写为实测失败 |
| F VELOCITY_PHASE_EVIDENCE | VELOCITY_PHASE_NOT_ESTABLISHED | pre/immediate/post raw及actual FD均零；未授予速度语义PASS |
| G NATURAL_EXIT_AND_RECORD_COMPLETENESS | PARTIAL | 43个所属进程自然exit0；sim.stop返回，但app.close后的Python记录缺失 |
| H CR12_MOUNTED_MOTION | NOT_RUN | 无CR12、mount、dynamic agv、Scanner、业务或学习 |

监督实际返回 **1**，target/Conda实际均 **0**；整树 **25.672s**，无强制终止。自然退出不使位姿失败变成PASS，也不补齐关闭后缺失字段。

用户已限定接受的[前轮USD探针](CR12_CARRIER_TARGET_COMPATIBILITY_AND_CAPABILITY_PROBE_REPORT.md)保持原样：Set返回true、冻结一步内native未动、内部原因UNKNOWN；原root强制收口、target/Conda124、监督1及旧1/2预算不改。该轮关闭补丁此前只有CPU证据，本次复用后实际观察到 `sim.stop()` 返回；其后记录边界见第7节。原[carrier实现](CR12_KINEMATIC_CARRIER_SHORT_MOVE_AND_PARK_IMPLEMENTATION_REPORT.md)的GPU setter明确未实现与2/2预算仍是独立历史事实。

## 2. 环境、代码与冻结范围

工作目录 `E:\Project\IsaacLab_HARL`；解释器经Conda实查为 `C:\isaacenvs\isaac45_harl\python.exe`；Conda为 `D:\miniconda3\Scripts\conda.exe`。当前main／HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`。

安装元数据：Isaac Sim **4.5.0.0**、Isaac Lab **0.36.23**、Torch **2.5.1+cu121**、NumPy **1.26.4**。既有dirty/untracked保留，index为空；未执行Git写操作或安装升级。没有为CPU测试初始化CUDA/Kit。

路径缩写（均相对仓库根）：

- `E = scripts/environments/`
- `Q = source/isaaclab_tasks/test/`
- `T = source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`
- `L = logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/`，`R = L/repro/`，`A1 = L/attempt_01/`
- 安装源码根 `I = C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/`。

本轮新增三个正式源码与三个测试；没有修改旧USD探针默认或完整CR12执行链：

| 文件 | 职责 |
|---|---|
| [E/_cr12_carrier_gc_probe.py](../../../../../../../../scripts/environments/_cr12_carrier_gc_probe.py) | 新profile、输入副本/时钟/独立actual/五步协议、位姿与速度分层；复用旧纯数学 |
| [E/run_cr12_carrier_gc_target_capability_probe.py](../../../../../../../../scripts/environments/run_cr12_carrier_gc_target_capability_probe.py) | GC构建顺序、真实CPU writer/native reader、bare场景、原始前缀与关闭记录 |
| [E/supervise_cr12_carrier_gc_target_capability.py](../../../../../../../../scripts/environments/supervise_cr12_carrier_gc_target_capability.py) | 独立2-App预算、冻结准入、Job归属、60s收口和多来源force记录 |
| [Q/test_cr12_carrier_gc_probe.py](../../../../../../../../source/isaaclab_tasks/test/test_cr12_carrier_gc_probe.py) | 真实新helper＋Torch CPU输入，合成physics/actual |
| [Q/test_cr12_carrier_gc_entry.py](../../../../../../../../source/isaaclab_tasks/test/test_cr12_carrier_gc_entry.py) | 配置顺序、原始CPU描述、入口端口与关闭边界 |
| [Q/test_cr12_carrier_gc_supervisor.py](../../../../../../../../source/isaaclab_tasks/test/test_cr12_carrier_gc_supervisor.py) | 准入、期限、force身份/记录和真实entry记录端口→helper→监督检查 |

运行前冻结正式及必要间接输入 **23项**、定向安装源码 **34项**；CPU准入联合检查源码 **21项**。导航文档不属于运行输入。三个正式文件冻结SHA256依次为：

```text
helper      1e21f871e7f3266837f57825a01cd6c82545e6681e60be5214b0a747a60badaf
entry       d89cd76a0952af1dc14426409aa4ab310515e75b85321f6e51cb05a1b5008a5f
supervisor  88ac96b28611e2eb4e745d806083e8e550386d090b90967dec967e9cbe95b83b
```

旧资产、生产源码、installed、原证据/预算沿用已有保护清单定向复核，不扩建库存。真实user.config原SHA256 `9b3b72015f7e8ca7a74ad179a81329bc3f00966862dd0ce8f831831a12dea625`，114100 bytes，mtime_ns `1790759017622695800`；只使用本次task-private副本及既有窗口参数。无驱动/DPI/桌面/缓存修改。

## 3. 构造顺序、源码依据与实际GC准入

只审计GC差异，定位及哈希在 `R/source_audit.json`，并在preflight冻结。当前安装源码提供如下顺序依据：

1. Repo `app_launcher.py:620–666`：CLI `--device cpu`控制tensor相关设备，launcher仍单独设置active_gpu/physics_gpu=0。安装 `simulation_app.py:335–338` 将其传成 `/renderer/activeGpu=0`、`/physics/cudaDevice=0`；CPU pipeline不表示CPU渲染。
2. 安装core `simulation_context.py:1285–1312` 构造末段调用 `SimulationManager.set_physics_sim_device`；manager `:158–194` 对cpu默认写GPU dynamics=false、broadphase=MBP、suppressReadback=false。故须在构造完成、clock0/未PLAY/无view时恢复GC请求。
3. 新入口调用公开 `pc.set_broadphase_type('GPU')`、`pc.enable_gpu_dynamics(True)`、`pc.enable_fabric(True)`，设置cudaDevice=0、suppressReadback=false；TGS与external-forces逐迭代请求在首次reset前确定。没有伪改backend ordinal或cached flag。
4. manager `:107–130` 在首次PLAY中执行warmup、创建共享SimulationView并推进初始化；core reset `:581–602` 是首次PLAY路径。Lab `simulation_context.py:514–528` 已继承调用kinematic初始化，因此显式额外调用0；内部调用次数未插桩，不补写为独立计数。
5. tensors `api.py:5–59` 由native backend决定ordinal再建frontend；本次只使用共享view创建一个精确匹配 `/World/Carrier` 的RigidBodyView。先检查原始tensor描述，再clone成保存副本，无CUDA `.cpu()`代验。

| 实际快照 | callback tick | timeline/view | scene与公共请求/读回 | 数据通道 |
|---|---:|---|---|---|
| after_context_constructor_before_gc | 0 | stopped／无view | dynamics=false、MBP、TGS；外力逐迭代false | cpu、suppress=false；ordinal未创建 |
| after_gc_configuration | 0 | stopped／无view | dynamics=true、GPU、TGS；外力逐迭代true | cpu、suppress=false、cudaDevice0 |
| before_first_reset | 0 | stopped／无view | 同上 | 同上 |
| after_first_reset | 2 | playing／有共享view | 同上，无reset覆盖 | ordinal=-1、FrontendTorch、cpu |
| after_native_view_creation | 2 | playing／同一共享view | 同上 | ordinal=-1；原始pose/twist均CPU float32 |

全部快照Fabric启用、`outputVelocitiesLocalSpace=false`，名义dt=1/120。当前 `PhysicsContext.use_gpu_sim` 与 `use_gpu_pipeline` 两个getter均从pipeline device推导（安装 `physics_context.py:205–210`），本次均false符合CPU通道；不据它们误判CPU dynamics。scene和manager的GPU dynamics读回属于schema/公共属性层，**没有独立native处理器执行flag，内部GPU执行归属UNKNOWN**；不以此要求额外profiling。

native对象为 `omni.physics.tensors.bindings._physicsTensors.SimulationView`／`RigidBodyView`，frontend为 `omni.physics.tensors.impl.frontend_torch.FrontendTorch`。native view count1、max_shapes0、ordinal−1。`get_transforms()`原始描述 `(1,7)/torch.float32/cpu/contiguous`；`get_velocities()`为 `(1,6)`，其余相同。mass/COM getter不作为pipeline代证。

同次GUI实际native窗口1440×900、非最大化；Kit确认 **D3D12、GPU0 NVIDIA GeForce RTX 4060 Ti**。不切headless/Vulkan；`--enable_cameras`仅保持既有rendering experience，不实例化Scanner Camera/product。Stage有4个Kit viewport Camera prim，探针Camera对象0、render product0。

场景只有一个context、`/physicsScene`和运动学 `/World/Carrier`。初态B0=(0,0,0.053m)、单位旋转；world parent identity；mass原生读回1kg、COM0/单位旋转、惯量对角约0.00999999977648。无CollisionAPI/mesh/ArticulationRootAPI。kinematic属性为composition证据；未声称取得native kinematic flag。

## 4. 唯一提交链和运行前冻结协议

实际调用链：`CarrierGCProbe → entry target_setter → rigid_view.set_kinematic_targets(target, indices) → installed FrontendTorch转换/descriptor → native backend`。安装 `api.py:2912–2941` 在backend false时抛异常，正常包装返回None。本轮如实保存None；记录中的 `returned=true` 只表示Python调用正常完成，绝非伪填API返回True。

目标tensor是world XYZW、CPU连续float32 `(1,7)`，索引为CPU连续int32 `(1,)=[0]`。安装frontend `:10–38,40–88` 将逻辑uint32映射为Torch int32；实际descriptor映射也为int32，二者分别记录。未失败后改NumPy/frontend、未尝试旧GPU setter或USD Set、未运行期写pose/velocity。

新profile为 `cr12_carrier_gpu_dynamics_cpu_tensor_probe_v1`。以下目标、比较对象、采样和门在App前冻结：

| 目标/观察 | x(m) | yaw(°) | 本次执行 |
|---|---:|---:|---|
| target1 | 0.0001 | 0.01 | 提交1次＋physics1步＋独立post；失配停止 |
| target2 | 0.0003 | 0.03 | NOT_RUN |
| target3（反向） | 0.0002 | 0.02 | NOT_RUN |
| hold1、hold2 | 保持target3末态 | 不再提交 | 两个新时刻均NOT_RUN |

各目标y=0、z=0.053m、roll/pitch0。位置和正确四元数旋转差门均1e-6（m/rad），以**实际提交float32**为主比较，同时保存requested float64与量化误差。q与−q按同一旋转处理。

每次只读pre→独立输入副本及描述落盘flush→唯一setter→同次native错误闩检查→合法immediate→恰好一个 `sim.step(render=False)`→post。安装 `PhysicsContext._step:559–561` 内部simulate后fetch_results同步返回；不另加render/update/flush/等待步。getter和setter均不得推进clock。

callback预期h固定为 `float32(1/120)=0.008333333767950535s`，时间残差门1e-12s；未从失败结果拟合h。full D/E需全部3target＋2hold真实证据；任何首错停止，不靠partial positive数授予完整资格。

速度关系在运行前单列为 **VELOCITY_PHASE_NOT_ESTABLISHED**：当前wrapper只说明linear/angular值，没有支持所选immediate/post阶段kinematic速度数值关系的源码保证。故要求raw有限/格式正确，但不设“post非零”门；actual FD、参考区间速度和raw独立保存，不写回状态或冒充native。未引入dynamic agv的0.0017/0.0025门，也未删除未来CR12速度保护。

## 5. 实际输入、独立读回和首错

唯一实际提交的输入副本为：

```text
target CPU float32 (1,7):
[[0.00009999999747378752, 0, 0.05299999937415123,
  0, 0, 0.00008726646046852693, 1]]
indices CPU int32 (1,): [0]
```

副本在setter前保存，输入摘要独立复算一致；不是失败后重新生成。requested float64对应x=.0001、z=.053、qz=.00008726646248895446、qw=.9999999961922823；量化位置差约6.25854e-10m、旋转差约4.70543e-12rad，远小于门。

三个阶段均由同一native view的独立get_transforms/get_velocities取得：

| 阶段 | tick／callback累计秒 | native pose XYZW | raw COM/world twist |
|---|---|---|---|
| pre | 2／0.01666666753590107 | `[0,0,0.05299999937415123,0,0,0,1]` | `[0,0,0,0,0,0]` |
| setter正常返回后immediate | 2／0.01666666753590107 | 同上 | 六个零 |
| 一次physics后post | 3／0.025000001303851604 | 同上 | 六个零 |

独立GC资格初读另保存一次；协议initial/pre/immediate/post共4次actual，原始getter返回共10条（含资格初读的pose/twist），JSONL总25行。记录顺序保留pre、target_before中的输入副本、None返回、immediate、physics callback/return、post、assessment和首错。actual来源为本次CPU backend，不是target getter、USD transform、命令缓存或影子世界。

实际一步h=`0.008333333767950535s`，callback/context一致，残差0。运行时已在抛错前保存：

| 量 | 实际值 |
|---|---:|
| post相对submitted位置误差 | 0.00009999999747378752m |
| post相对submitted旋转误差 | 0.0001745329204940058rad |
| post相对requested位置误差 | 0.00010000000000195844m |
| post相对requested旋转误差 | 0.00017453292519943294rad |
| actual pre→post FD | `[0,0,0,0,0,0]` |
| 参考区间vx | 0.011999999374151263m/s |
| 参考区间wz | 0.020943949931619844rad/s |

参考区间速度来自相邻冻结requested float64位姿的变化除以实际h，首目标以名义B0为起点；它不是measured pre→submitted float32差分，也不是测得速度。actual FD才使用native pre/post。没有immediate跳变，也没有一步后的可区分运动；位置/旋转误差约为门的100倍/174.53倍，无法用float32量化解释。首错精确为 `probe.failure.category=POST_STEP_TARGET_MISMATCH`、stage=`target_post`；入口外层包装为普通RuntimeError/UNCLASSIFIED_EXCEPTION并保留内部结构，**不能据外层类别将它改称可重试工程错误**。

本次native错误闩及监督同次日志fault列表均为空。调用接受1次，支持的更高能力UNKNOWN；不使用前轮GPU未实现日志给本次贴UNSUPPORTED。F保持未知相位，raw=0不独立导致本次停止；实际停止由post pose失配触发。

## 6. CPU检查、普通修复与实际命令

| 组 | 最终结果 | 证据性质 |
|---|---|---|
| protocol_01 | 14方法／36子例 PASS | 真实新helper和Torch CPU buffer；fake native actual/physics |
| entry_01 | 8方法／18子例 PASS | 真实入口reader/writer/serializer与新helper；配置/时钟/关闭fake |
| supervisor_02 | 13方法／45子例 PASS | 真实entry记录端口→helper→S；FakeTensor/physics/Win32 handles，未调用native进程API |

合计35个不重复方法／99子例；supervisor_01同13/45曾通过，最终只计02，不重复充数。所有组无Kit/Isaac runtime导入、App/physics/CUDA调用0。AST/语法编译及输入哈希检查通过；fake仅证明协议、接线和拒绝规则。

覆盖配置顺序、reset覆盖/ordinal0/CPU dynamics fallback/伪.cpu()、CLI与渲染分离、None返回、调用前副本隔离、call≠消费、三目标/反向/两hold、即时重定位/无运动/stale/回显、零raw分层、隐藏步/额外reset、首错保留及关闭/force/预算。未重跑旧fake240、floating J、包络120、H0/C0或Phase B套件。

运行前审查的窄修复：完整D/E标签只在五步完成后授予；失配前保存FD/raw assessment；初始化失败进入关闭时冻结init计数；迟到app_ready不能擦除constructor超时；未知Job-close身份必须保留all-owned-exit UNKNOWN。最后一项及entry→S直接记录连通产生supervisor_02，01原样保留。**这些修复均在App01冻结之前完成；App后未修改运行源码或原raw。**

以下为实际执行命令，均在仓库根。先前已用Conda验证解释器；CPU命令的stdout和JSON保存在R中。

```powershell
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/repro/run_gc_protocol_cpu.py 01
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/repro/run_gc_entry_cpu.py 01
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/repro/run_gc_supervisor_cpu.py --label cpu_supervisor_01
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/repro/run_gc_supervisor_cpu.py --label cpu_supervisor_02
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/repro/admit_gc_cpu.py --protocol 01 --entry 01 --supervisor 02
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/repro/prepare_gc_probe.py --attempt 1
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl python -X utf8 -B scripts/environments/supervise_cr12_carrier_gc_target_capability.py --attempt 1
```

监督器在Windows Job内实际创建的子命令如下，仅用于复核历史执行，**不绕过监督器再次直启**：

```powershell
& D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/run_cr12_carrier_gc_target_capability_probe.py --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261012_cr12_carrier_gc_target_capability\attempt_01 --preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261012_cr12_carrier_gc_target_capability\attempt_01\preflight.json --device cpu --enable_cameras --info --mobile-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false"
```

## 7. 预算、真实关闭与记录限制

App01：2026-10-12 **16:41:44.093–16:42:09.775 +08:00**。constructor **17.031s**（监督累计app_ready18.735s）；首错/closing_begin累计19.422s；app_close_begin19.532s；整树25.672s。最早收口事件至结束 **6.250s**，在包含于总600s中的60s期限内。构造上限180s；监督预留关闭最后5s/全树最后10s用于归属验证和强制收口，实际未触发。

| 配额 | 本次实际／上限 |
|---|---|
| 新独立App | 1／2，仅创建attempt_01 |
| 初始化physics | 2／4 |
| 诊断physics | 1／5 |
| 已记录总physics | 3／9 |
| 目标尝试／正常返回 | 1／1，尝试上限3 |
| reset | 1／1 |
| 关闭physics | 最后落盘为0；app.close后最终读回UNKNOWN |

首错及原始前缀在关闭前已保存，`closing_begin`携带最后clock=step3。新入口在stop前设置Lab现有 `_disable_app_control_on_stop_handle=True`；`simulation_stopped=true` 证明本次 `sim.stop()` 实际返回，旧STOP回调无限render等待未重现。随后调用标准 `app.close()`，没有跳过资源关闭、root手动结束或使用os._exit。

**记录完整性缺口**：没有 `app_close_returned`、`clock_after_close`、`cleanup_physics_unchanged`、`entry_exit_code`，原 `output_complete=false`、S `complete_close=false`保持。当前安装 `simulation_app.py:79,109,321`默认fast_shutdown=true并传 `--/app/fastShutdown=True`；同次Kit argv有该值，末尾有Shutting Down。其 `close():561–617` 调用native `_app.shutdown()`，关闭函数本身没有Python sys.exit。观察结果与fast shutdown下native退出一致，但**未捕获关闭内部精确退出分支，不能补称app.close返回**。

physics callback每次均独立落盘；最后保存为init2/probe1/closing0，app.close阶段没有新增callback记录。由于闭后时钟未保存，不把“未观察到额外physics”提升为整个关闭期间独立确认绝无physics。完整关闭记录尚未建立。

监督持有本次Job中43个唯一PID＋creation_filetime，43个实际退出码均0；target PID10372、Conda PID29628均0。`all_owned_processes_exited=true`、remaining=[]、force journal0 bytes、`forced_termination_any=false`、`force_record_complete=true`、supervisor_errors=[]，无任何actor强制终止。**自然退出成立；G整体PARTIAL。** 外层监督进程实际返回1，由本次能力STOP驱动，不用target/Conda0掩盖业务首错。

S八项完成检查中6项true：GC配置、独立速度层记录、无native error、自然退出、冻结输入、startup；目标协议和完整关闭false。协议校验明确说三目标/五步/两hold证据未完成，不能把这些false当作后续步骤已实测失败。

`candidate_stop_required=true`：已有真实目标尝试及一步有效physics，属于有效能力判别。未用App02补关闭记录或追求exit0；旧USD1/2、carrier2/2、移动4/4、静止1/2、pose-only1/2不转移额度、不改原账。

## 8. 保留范围与唯一下一步建议

原USD的默认规则、历史失败和关闭124/124/1保持；本profile“零速度不阻断已成立位姿协议”不重算旧结果。无CR12/mount/arm/Host/authority/resolver/collector实例化，无claim、业务transition、Scanner采集、录像或学习/checkpoint；总受控physics3（初始化2＋探针诊断1）与业务0分别报告。未改机器人资产、原native阈值/PD/trust/空间余量/reward/schema或共享生产默认device。

**唯一建议：下一轮先做定向源码／最小差异审阅，确认当前安装CPU kinematic-target示例在“无shape bare carrier＋共享SimulationView＋既有初始化顺序”下的适用前提，给出可区分的一处差异和新的冻结观察合同后再申请有界验证。** 本次不能确定是消费、可观察性或该fixture适用前提导致未响应；不预设添加collider、额外初始化或等待步一定有效。关闭后Python记录边界也需在后续设计中处理，不伪造当前缺失字段。

本轮到此停止；不自动试CPU dynamics、换frontend、升级版本、改API/mount、接回CR12或扩展路线。floating Jacobian、CPU消费者适配、Camera/Fabric、dynamic agv速度、121样本停车和完整学习兼容性均未获本探针资格。Phase B CLOSED及L1–L3原限定接受范围/历史PARTIAL不变。

## 9. 辅助证据对应表

以下 `logs/` 材料受当前忽略规则影响，**仅本机可取，未提交；新checkout不会自动包含**。正式源码和测试置于正常目录。没有复制安装目录或建立全历史manifest；清单仅冻结本次输入及复用既有保护项。

| 结论/检查项 | 文件位置 | 关键字段/定位 | 用途 |
|---|---|---|---|
| 环境及旧保护基线 | [R/baseline.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/repro/baseline.json) | head/index、旧预算、protected/config | 形成时基线，不是运行结论 |
| 安装差异与时序 | [R/source_audit.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/repro/source_audit.json) | 11个源码定位、冻结速度/读回合同 | 原PENDING_PROBE是运行前状态，保留不回写 |
| CPU联合准入 | [R/cpu_admission.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/repro/cpu_admission.json) | 3组命令/数量、21源码哈希 | 指向protocol01、entry01、supervisor02 JSON及原stdout；01监督历史保留 |
| 实际运行输入 | [A1/preflight.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/attempt_01/preflight.json)、[command.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/attempt_01/command.json) | profile/23 direct/34 installed、CLI/env | 固定运行版本和参数，不由后续导航变动失效 |
| 输入/独立actual/首错 | [A1/probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/attempt_01/probe_trace.jsonl) | 25行；target_before/actual_read/target_assessment/probe_stopped | 完整保存首目标原始前缀，后续步骤未运行 |
| GC、参数及关闭前状态 | [A1/result.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/attempt_01/result.json) | 5 configuration_snapshots、probe.failure、simulation_stopped | 主首错和已保存physics；缺少闭后字段 |
| 预算/所有权/退出 | [A1/supervisor_result.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/attempt_01/supervisor_result.json)、[force_events.jsonl](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/attempt_01/force_events.jsonl) | 43身份/exit0、25.672s、G、STOP、空force | 自然退出和记录完整性分开 |
| 同次日志与图形证据 | [A1/console.log](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/attempt_01/console.log)、[保留Kit日志](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/attempt_01/kit_20261012_164145.log) | D3D12/GPU0、fastShutdown、Shutting Down；无同次native fault | 原生日志本机路径见S kit_log.source，副本供核对 |
| 启动阶段 | [A1/startup_diagnostics.jsonl](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/attempt_01/startup_diagnostics.jsonl) | 同PID constructor→app_ready→exception→app_close_begin | App构造成功与探针首错分离 |
| 交付保护检查 | [R/delivery_checks.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_gc_target_capability/repro/delivery_checks.json) | 定向保护计数/哈希、HEAD/index、链接、运行输入不变 | 不回填raw或旧结果 |

当前导航：[TASK_PROGRESS](../../TASK_PROGRESS.md)／[REPORT_INDEX](../../REPORT_INDEX.md)。
