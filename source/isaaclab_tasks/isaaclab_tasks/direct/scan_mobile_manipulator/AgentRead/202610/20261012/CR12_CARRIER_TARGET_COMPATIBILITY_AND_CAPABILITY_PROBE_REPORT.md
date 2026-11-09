# CR12 Carrier Target：兼容提交路径与最小能力探针

日期：2026-10-12。本轮结果待用户／GPT审阅，未自行声明 REVIEW PASS。

## 1. 结果及停止边界

完成安装源码定向审计、一个独立单 carrier 探针、针对性 CPU 检查和 **1 次真实 App**。唯一候选是对 kinematic prim 的单个 default-time `UsdGeom.XformOp.Set(Gf.Matrix4d)` 提交目标，保留 GPU dynamics／GPU tensor pipeline／Torch／Fabric。没有重试已知失败的 GPU `RigidBodyView.set_kinematic_targets`。

首个 USD 调用实际返回 `true`；调用前保存了原始输入副本，调用前后 physics clock 均为2。随后唯一诊断物理步完成，clock变为3，但 GPU native 位姿仍与初始位姿完全相同。位置／角度目标误差分别为 **0.00010000000000195844 m／0.00017453292519943294 rad**，触发 `POST_STEP_TARGET_MISMATCH`。

结论为 **TARGET_CALL_ACCEPTED / TARGET_CONSUMPTION_NOT_OBSERVED / STOP**。该 default-time USD 写入在本次冻结的“Set→一次 `sim.step(render=False)`→native读回”时序中没有取得消费证据；内部通知、同步或实现原因仍 UNKNOWN。本次没有 native unsupported 错误，不能记为 `UNSUPPORTED_BACKEND_OPERATION`，也不能推广为所有 USD／GPU kinematic 路径均不可用。

实际初始化 **2** 步、诊断探针 **1** 步、累计观察 **3** 步；业务 physics／claim／transition均0。首错后未发第2／3个目标，未运行两步停发观察，没有为等待目标生效追加 physics。新额度 **1/2 后停止**，没有 attempt_02。旧 carrier **2/2**、移动 **4/4**、静止 **1/2**、pose-only **1/2** 保持。

关闭过程另有一项接线缺陷：Lab的停止回调进入持续渲染等待。对同一所属窗口发送一次 WM_CLOSE 后仍未返回，root核验仍存活4个所属PID及创建时间后请求强制终止。监督确认全部所属进程在 **309.718 s** 内退出；target／Conda实际 exit124、监督 exit1，**自然退出不通过**。关闭缺陷按本轮授权只做离线窄修复与CPU检查，不追加App，不回写本次退出事实。

| 层次 | 本轮结果 | 证据边界 |
|---|---|---|
| A | SOURCE_CANDIDATE_SELECTED | 安装schema及示例支持USD kinematic外部位姿机制；当前GPU消费事前PENDING_PROBE。 |
| B | PROBE_IMPLEMENTED / CPU_CHECKS_PASS | 新协议11方法；入口／监督9方法、37子例；另有3个真实core-USD输入检查。 |
| C | APP_INITIALIZED | 同次GUI/D3D12、单carrier、GPU native view与参数／状态读回成立。 |
| D | TARGET_CALL_ACCEPTED | 实际Set尝试1、返回1、返回值true；仅USD API返回接受，native target接受UNKNOWN。 |
| E | TARGET_CONSUMPTION_NOT_OBSERVED | 第一个post-step独立actual未跟随目标，真实首错停止。 |
| F | NOT_RUN | 后两目标及两步no-submission hold未运行。 |
| G | CR12_MOUNTED_MOTION NOT_RUN | 没有CR12、mount、NAV、121样本停车或扫描资格。 |

## 2. 环境、前置接受与保护范围

工作目录 `E:\Project\IsaacLab_HARL`；解释器 `C:\isaacenvs\isaac45_harl\python.exe`，Python3.10.20；Isaac Sim4.5.0.0、Isaac Lab0.36.23、PyTorch2.5.1+cu121、NumPy1.26.4；本机 `omni.physx`／`omni.physics.tensors` 扩展版本106.5.7。CPU阶段通过metadata读取包版本，没有import torch或初始化CUDA。core USD检查版本0.22.11，未构造Kit。

branch=`main`，HEAD=`b8c04d87db4eb720e845b4ebe794761f44d59ea5`，开始时index为空，已有大量历史dirty／untracked。没有Git add／commit／tag／push／restore／clean。

用户已限定接受[上一轮carrier初始化与GPU setter首错](CR12_KINEMATIC_CARRIER_SHORT_MOVE_AND_PARK_IMPLEMENTATION_REPORT.md)：实际floating CR12、双view、参数／初始Jacobian的证据与该GPU接口明确未实现成立；原FAIL／exit1、2/2耗尽及运动NOT_RUN保留。历史报告的待审标签保持形成时记录，不追溯改写。Phase B CLOSED与L1–L3接受范围、L3原PARTIAL／监督exit1均不变。

复用已有直接保护清单：29资产、26安装源码、21旧证据、6前置方案证据、27既有生产文件；另保护当前8个carrier相关源文件、4个旧carrier测试、16份上一轮carrier结果／解释文件及5份旧carrier授权／预算文件。原user.config的hash／size／mtime单独检查；不做全仓库哈希平台。新运行冻结 **15个直接输入、33个安装源码**，不包含TASK_PROGRESS／REPORT_INDEX。正式探针不导入日期repro脚本。

本文缩写：`E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`L=logs/scan_assignment/20261012_cr12_carrier_target_capability/`，`R=L/repro/`；`I=C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/`。仓库相对路径均以本仓库根为基准。

## 3. 源码候选与排除路径

| 精确源码位置 | 事实与用途 |
|---|---|
| `I/extscache/omni.usd.libs-1.0.1+d02c707b.wx64.r.cp310/pxr/UsdPhysics/__DOC.py:4110–4119` | 当前安装schema描述：kinematic body由动画或外部给定位姿移动，simulation据外部运动推导速度。提供机制语义，不证明当前GPU实现已消费。 |
| `I/extsPhysics/omni.physx.demos/omni/physxdemos/scenes/KinematicBodyDemo.py:11,43,60,62–76` | 示例明确说明动画kinematic与dynamic交互，author kinematic标志并设置动画。 |
| `I/extsPhysics/omni.physx.demos/omni/physxdemos/utils/__init__.py:505–567` | manualAnimation分支逐次default `op.Set(newVal)`；timeSamples为另一个分支。 |
| `I/extsPhysics/omni.physx/omni/physx/bindings/_physx.pyi:1164–1441,1591` | 定向审计公开simulate／fetch／flush接口及native transform getter，没有发现另一公开非tensor kinematic-target setter。 |
| `I/exts/isaacsim.core.prims/isaacsim/core/prims/impl/rigid_prim.py:246–307` | live `set_world_poses`调用tensor `set_transforms`，自身文档明确teleport，故未选择此路径。 |
| `I/extsPhysics/omni.physics.tensors/omni/physics/tensors/impl/api.py:27–48,2912–2942` | frontend由实际backend ordinal选择；当前失败的`set_kinematic_targets`包装最终仍调用同名native backend函数，换Torch／NumPy壳或把buffer搬CPU不构成新后端。 |

选择链是：预先author的单kinematic Xform、唯一transform op → 运行期对该op一次Set → USD变更机制 → 同一SimulationContext下一次物理步。没有调用RigidPrim pose setter、tensor target／transform setter、velocity setter、显式flush、额外app.update或末态强写。内部C++通知到物理目标的实现不可见，未进行二进制分析、hook或插件扩展。

安装源码未找到“当前suppressReadback／Fabric明确禁止此USD输入”的声明；Fabric关闭USD**输出**不自动证明输入通知关闭。这个缺口事前保留为PENDING_PROBE，按授权用唯一候选做真实判别。较新版不同产品ovphysx的DirectGPU说明没有被当作本机106.5.7的支持或排除证明。[PhysX 5.4的kinematic说明](https://nvidia-omniverse.github.io/PhysX/physx/5.4.0/docs/RigidBodyDynamics.html)仅用于区分target机制和teleport，不代替当前绑定证据。

实际读回使用当前GPU `RigidBodyView.get_transforms/get_velocities`，每次由native getter取得数据并立即独立复制到日志；不读取提交缓存、USD transform或视觉位置作为actual。

## 4. 配置分层：请求、当前读回与UNKNOWN

| 层级 | 同次实际值 | 证据性质 |
|---|---|---|
| Physics请求 | `SimulationCfg(device='cuda:0',dt=1/120,render_interval=2,use_fabric=True,physx=PhysxCfg(solver_type=1))` | 新entry显式配置，与原物理模式一致。 |
| 场景 | `/physicsScene`；GPU dynamics=true、broadphase=GPU、120Hz；external-forces-every-iteration reset前后true | 当前USD/schema属性读回。external-forces独立native solver flag UNKNOWN。 |
| Context／settings | device=cuda:0；GPU sim/pipeline=true；suppressReadback=true；updateToUsd／updateVelocitiesToUsd／updateParticlesToUsd=false | 当前公共配置getter／设置读回，不等于直接读取PhysX scene内部flag。 |
| Tensor backend | ordinal=0；`omni.physics.tensors.bindings._physicsTensors.SimulationView`；frontend=`omni.physics.tensors.impl.frontend_torch.FrontendTorch` | 实际对象类型与native view读回。context私有`cached_use_gpu*`两个false仅旧缓存，不能据此判CPU。 |
| 独立actual | transforms CUDA float32 `[1,7]`；velocities CUDA float32 `[1,6]` | native GPU数据；XYZ／quaternion XYZW，world COM linear/angular。COM为0、主轴identity。 |
| 参数getter | mass／COM／inertia为CPU float32；mass1、COM0、identity quaternion、惯量对角0.009999999776482582 | getter的数据设备，不是CPU simulation pipeline证据。 |
| 输入frontend | host `pxr.Gf.Matrix4d`、float64 `[4,4]`、default-time、world frame、单prim不使用索引buffer | USD提交接口参数，与native状态tensor设备分开。 |
| Fabric | 扩展enabled、context Fabric interface存在 | 保持原输出路径；没有把它切成USD输出。 |
| DirectGPU独立flag | UNKNOWN | 无已验证独立原生flag getter；未用CUDA tensor设备补填为实测flag。 |
| 图形 | GUI、D3D12，same-run Kit日志确认；私有1440×900、固定窗口候选读回通过 | App构造17.328s，启动诊断PASS；不等于扫描Camera资格。 |
| 学习 | 不存在 | 没有网络、推理、collector、ValueNorm、optimizer或checkpoint。 |

沿用私有配置和只读启动／窗口诊断。旧公共启动helper的16×16 CUDA矩阵预热在本探针中明确省略，以遵守CUDA仅用于本次合法native操作的边界；不是一次新的CUDA诊断。没有改变驱动、DPI、显示、headless／Vulkan、真实user.config或安装文件，也不据一次启动成功解释唯一启动根因。

## 5. 最小实现、冻结时间线与CPU准入

新增正式代码只有 [_cr12_carrier_target_probe.py](../../../../../../../../scripts/environments/_cr12_carrier_target_probe.py)、[run_cr12_carrier_target_capability_probe.py](../../../../../../../../scripts/environments/run_cr12_carrier_target_capability_probe.py)、[supervise_cr12_carrier_target_capability.py](../../../../../../../../scripts/environments/supervise_cr12_carrier_target_capability.py)；新增小测试为 [test_cr12_carrier_target_probe.py](../../../../../../test/test_cr12_carrier_target_probe.py)、[test_cr12_carrier_target_probe_entry.py](../../../../../../test/test_cr12_carrier_target_probe_entry.py)。生产carrier入口默认保持原样。

场景仅一个SimulationContext／physics scene及 `/World/Carrier`。B0=(0,0,.053)、identity quaternion；mass1、COM0、principal axes identity、inertia=(.01,.01,.01)。carrier无collider／mesh／ArticulationRoot，无CR12／mount／Scanner／Host／resolver／authority／actor。场景已有4个Kit默认viewport Camera prim；probe创建扫描Camera对象及render product均0，不能把整个Stage描述成“没有Camera”。

运行前冻结的目标如下，y=0、z=.053、roll/pitch=0；每个目标仅一次Set、一次消费步：

| 目标 | x（m） | yaw（度／rad） | 计划后的观察 |
|---|---:|---:|---|
| 1 | 0.0001 | 0.01／0.00017453292519943296 | immediate actual；一个新物理步后actual。 |
| 2 | 0.0003 | 0.03／0.0005235987755982988 | 同上，仅前目标已取得消费正证才继续。 |
| 3 | 0.0002 | 0.02／0.00034906585039886593 | 同上；最后两个新物理时刻停发全部目标。 |

相对B0最大0.3mm／0.03°，低于1mm／0.1°上限。冻结位置／旋转判别门各1e−6 m／rad，远大于本量级float32分辨率而远小于目标差。原生速度与实际位姿FD分别保存；速度一致性门由 `2*pose_tolerance/实际callback_dt` 给出，不替换raw。只有post位姿匹配且独立运动阶段raw twist提供正证，才记录消费观察；仅调用成功、USD回显、即时重定位、raw0的步后位置匹配均不足以通过E。

每次API之前，先从实际Gf buffer序列化并deep-copy完整4×4输入、dtype/device/shape/frame/path/index语义、pre actual和clock，同步flush/fsync到JSONL；之后调用一次。返回、异常、同步native日志、合法immediate actual及post actual分开保存。native错误即使没有Python异常也会阻止下一次physics。

实际reset1次、显式额外warm0次。原生callback在context创建前订阅，计入reset内部所有physics，并与context clock交叉核验；不预填warm2。Lab reset源码内已有kinematic初始化，本入口未再次显式调用，内部实际调用次数未独立instrument，保留NOT_INSTRUMENTED。cap为初始化4／probe12／合计16、target最多4、单次constructor180s、owned tree600s。

| CPU证据 | 结果及限制 |
|---|---|
| [cpu_helper_03.txt](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/cpu_helper_03.txt) | 最终11方法通过：真实提交前副本与无别名、隐藏时钟推进拒绝、API错误不step、不把echo／teleport／no motion／raw0弱证据当消费、三个目标与两个新hold时刻、步数／调用cap。fake只能证明协议。 |
| [cpu_entry_03.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/cpu_entry_03.json)／[cpu_entry_03.txt](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/cpu_entry_03.txt) | 最终9方法／37子例通过，实际hash／私有配置／profile／预算／重试／native日志／callback与入口边界，最终源hash一致，禁止模块导入为空。 |
| [cpu_usd_target_buffer.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/cpu_usd_target_buffer.json) | 3个真实core-USD Gf矩阵构造、default XformOp.Set、行向量约定与原副本保留通过；读回只是author数据，不是native消费。 |
| [cpu_admission.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/cpu_admission.json) | 汇合最终源hash及上列证据；CPU App／physics／CUDA初始化均0。 |

协议最终11方法的实际命令（工作目录同上，输出保存为cpu_helper_03.txt）：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run -p 'C:/isaacenvs/isaac45_harl' python -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_carrier_target_probe.py -v
```

入口及core-USD结果未保存完整调用脚本，本文不反向补造其历史命令；保留的测试源码、实际输入、版本、方法日志和冻结hash用于核验。

CPU过程中发现并收紧了输入记录端口隐藏推进、实际Set与wrapper分别计数、缺证据的重试三态判定、constructor retry必须有真正constructor事件。`cpu_entry_01`的2个ERROR是Windows测试夹具先清理目录、后关闭trace的顺序问题，原失败文件保留；修复后02通过。03仅在加入实际backend类型日志字段后复测同一小组。helper01／02早期PASS也保留，最终准入指03。未重跑旧fake240、完整Jacobian或历史空间／Phase B资格。

## 6. 唯一真实尝试：输入、状态与首错

实际命令在仓库根PowerShell执行；下面是本次已执行命令，旧attempt已占用，不能再运行以覆盖证据：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/prepare_probe.py --attempt 1
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_carrier_target_capability.py --attempt 1
```

监督器实际启动同环境 `python -u -X utf8 -B E/run_cr12_carrier_target_capability_probe.py`，参数为 `--output-dir L/attempt_01 --preflight L/attempt_01/preflight.json --device cuda:0 --enable_cameras --info --mobile-startup-diagnostics`，以及指向该attempt私有配置的 `--kit_args`。Kit参数为userConfigPath、scaleToMonitor=false、dpiScaleOverride=1.0、x/y=64、maximized=false、persistent width1440／height900／maximized=false；入口共用Windows参数准备再加入 `--/app/vulkan=false`。完整展开argv与Windows命令行保存在command.json。

保存的首目标原始buffer为：

```text
[[ 0.9999999847691291,  0.0001745329243133368, 0, 0],
 [-0.0001745329243133368, 0.9999999847691291,  0, 0],
 [ 0,                   0,                   1, 0],
 [ 0.0001,              0,               0.053, 1]]
```

实际buffer序列化SHA256=`645daa854fbb4ad30a2a41695c33766b3df2d6ff256fa0000b720104feb541ef`。矩阵来自调用前实际Gf对象；不是失败后按路线公式补出的输入。

| 采样／调用 | physics count | time（s） | native pose XYZW／raw twist |
|---|---:|---:|---|
| 初始化结束／target pre | 2 | 0.01666666753590107 | `[0,0,0.05299999937415123,0,0,0,1]`；六维raw0。 |
| Set返回true／immediate | 2 | 0.01666666753590107 | 同上，调用本身没有推进physics或即时改变actual。 |
| 唯一post-step | 3 | 0.025000001303851604 | 仍完全相同；六维raw0，首个目标失配。 |

3次实际callback的步长均为0.008333333767950535s，pre→post时间差与该步长残差0。共4个完整actual包（initial／pre／immediate／post），pose和twist各4次native getter；JSONL共22行。实际Set／返回1/1，wrapper尝试／返回也1/1；native错误0。

失配是位置门的约100倍、旋转门的约174.53倍。float32 x目标量化误差约−2.53e−12 m、yaw quaternion量化误差约−4.71e−12 rad、初始z误差−6.26e−10 m，不能用这一量级舍入解释首目标未移动。

运行在post-pose门就停止，**未生成runtime FD assessment**。对同次运行中相邻物理时刻（clock 2→3）的pre／post做离线复算，净位姿变化及实际FD均0；这不是一次运行时FD门PASS。目标差/h仅是参考速度，未被写入carrier，也未冒充actual velocity。没有agv、mount传播、停车或扫描的可外推结论。

## 7. 关闭失败与离线修正

App构造17.328s，app_ready在监督开始后19.046s，work_failed在19.703s。原result先保存业务首错及完整pre／immediate／post，随后在`sim.stop()`内等待，未产生`simulation_stopped`／`app_close_returned`或正常末态clock字段。

源证据是 `source/isaaclab/isaaclab/sim/simulation_context.py:741–743`：standalone STOP回调在`_disable_app_control_on_stop_handle=False`且timeline stopped时持续调用render；reset结束恢复False。旧成功入口在stop前显式设True，本新入口遗漏该清理接线。

root仅对same-run窗口记录中的唯一visible HWND请求WM_CLOSE，并核验PID及creation FILETIME；未使回调返回。随后对当前Job观察器确认的4个所属进程分别打开handle，重新核对创建时间，调用`TerminateProcess(...,124)`，4次返回true。没有按名称结束其他Isaac／Python进程。相关请求及返回均另存R，不覆盖attempt原记录。

监督器共观察到41个所属PID，最终remaining=[]、all_owned_processes_exited=true；target24308／Conda26548均exit124、监督exit1，elapsed309.718s、未触及600s期限。原监督`termination_requested=false`只指其内部没有执行`Job.terminate`；**结合root-side记录，本次总体forced_termination=true**。不能只读该布尔值称自然退出。原始监督和result不改，解释由`R/runtime_analysis.json`承载。

离线修复仅在entry的`sim.stop()`前设置既有`_disable_app_control_on_stop_handle=True`，保存运行冻结entry的逐字节副本。实际cleanup块及Lab STOP回调的CPU控制流检查 **2方法／2子例PASS**；旧清理代码进入render的反例及stop异常保留原业务首错均已覆盖。**该修复没有真实App退出验证**；它不修复或提升USD目标消费结果，也不授权剩余额度重跑。

运行时entry SHA256为 `7ad173d99f271f0f3ec16abc595cefca433a6e685ffaa581473c639699d1ce18`，修复后为 `2056961e3337f3be3b2073202ad23c15710d5ac40bef289d46df007b3fbc6c87`。旧preflight保留运行冻结版本；本轮最终源码与其预期差异只有entry及新增CleanupTests的entry测试文件。保护复核由最终交付记录定位。离线执行命令如下，App／physics／CUDA均0，未重跑旧9个入口方法或11个协议方法：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/run_cleanup_cpu.py
```

## 8. 唯一下一步建议：GPU dynamics＋CPU tensor pipeline能力探针

推荐下一轮另行审阅一个明确组合：保持当前安装版本、GPU dynamics、GPU broadphase、TGS、GUI/D3D12/Fabric，显式改用CPU tensor pipeline，并重新判别该backend的真正`RigidBodyView.set_kinematic_targets`。**本轮只提出设计，未执行切换；CPU backend支持也未获本机实证。**

构造顺序建议如下，全部设置必须发生在首次play/reset/physics之前：

```python
sim = SimulationContext(SimulationCfg(
    device="cpu", dt=1/120, render_interval=2, use_fabric=True,
    physx=PhysxCfg(solver_type=1),
))
# core构造末段按device重设scene，因此GPU覆盖必须在构造后。
pc = sim.get_physics_context()
pc.set_broadphase_type("GPU")
pc.enable_gpu_dynamics(True)
settings.set_int("/physics/cudaDevice", 0)
settings.set_bool("/physics/suppressReadback", False)
# 保持原external-forces属性请求；不再set_physics_sim_device("cuda:0")。
```

准入必须实际读到：scene GPU dynamics=true／GPU broadphase／TGS、suppressReadback=false、SimulationView ordinal=−1、实际pose/twist为CPU，并分别记录渲染GPU。只把target `.to('cpu')` 或换NumPy frontend不算该组合；单改SimulationCfg.device=cpu也会同时关闭GPU dynamics，不能漏掉后置场景设置。

具体支持依据：installed `I/exts/isaacsim.core.simulation_manager/isaacsim/core/simulation_manager/impl/simulation_manager.py:158–194`分开设置并推导physics device；core `I/exts/isaacsim.core.api/isaacsim/core/api/simulation_context/simulation_context.py:1303–1310`说明构造末段device覆盖；tensor `api.py:27–48`先依据backend ordinal创建frontend，NumPy只接受−1；`I/extsPhysics/omni.physics.tensors.tests/omni/physicstensorstests/scripts/scenario.py:90–111,721–726`分别设置GPU dynamics和pipeline；`I/extsPhysics/omni.physx.demos/omni/physxdemos/utils/franka_helpers.py:363–375,408–410`及`.../scenes/FrankaNutBoltDemo.py:475–479`存在CPU NumPy view调用真实target setter的源码示例。示例和schema默认值只能支持提出方案，不能替代运行中的GPU dynamics／CPU pipeline资格。

下一次最小探针仍仅一个bare carrier，使用CPU float32 XYZW `[1,7]`及本机Torch frontend实际CPU int32索引 `[0]`；不是本轮GPU backend同调用重试。复用三个微小目标、每目标一步及最后两步停发，共5个probe步；初始化实际计量，目标及actual／raw twist／FD分离，接口错误立即停止。先取得同次backend接受／消费证据，再讨论mounted CR12。

未来若接回CR12，须新增显式profile适配原`_cr12_runtime_support.py`的GPU pipeline强门，保留旧默认；robot／joint／root／Jacobian／target读取与命令应统一CPU，既有floating J／COM映射仍需该新组合准入。Camera继续GPU渲染，但Fabric发布、frame freshness与OFF链应独立复核。未来GPU策略网络需要明确CPU observation→CUDA及CUDA action→CPU的同步、dtype和边界拷贝；原reward／observation／authority契约不因此改变，吞吐与学习资格不能由本轮推断。本轮不执行这些消费者适配。

## 9. 辅助证据对应表

交付只读复核：既有保护清单的资产29、installed26、原证据21、计划6、原生产源码27、carrier源码8／测试4／历史证据16及旧预算5项全部匹配；同次raw9、preflight安装源码33和CPU证据6项全部匹配。真实user.config的hash／114100字节／mtime不变。运行直接输入13/15保持，另2项仅为第7节明确的离线entry／测试修改；冻结entry副本匹配原preflight。HEAD／branch／空index保持，只有attempt_01。导航仅局部增补并保留原有行尾格式，旧报告未改。

以下`logs/`证据受仓库忽略规则影响，目前为本机可取，不表示新checkout自动包含。无录像、RGB、大tensor、系统dump或安装目录副本。

| 结论／检查项 | 文件位置（相对链接） | 定位／用途 |
|---|---|---|
| 起点、环境与原保护清单 | [baseline.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/baseline.json)、[prior_carrier_budget_protection.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/prior_carrier_budget_protection.json) | 初始hash、版本、HEAD/index、旧授权与预算保持。 |
| 源候选选择 | [source_audit.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/source_audit.json) | 15项具体源码位置／hash、pending边界及排除路径。 |
| 冻结目标与CPU | [cpu_admission.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/cpu_admission.json)、[cpu_helper_03.txt](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/cpu_helper_03.txt)、[cpu_entry_03.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/cpu_entry_03.json)、[cpu_usd_target_buffer.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/cpu_usd_target_buffer.json) | 最终前App源版本和针对性正反例；01测试失败保留。 |
| 实际启动配置／预算 | [preflight.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/attempt_01/preflight.json)、[command.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/attempt_01/command.json)、[attempt_01_reserved.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/attempt_01_reserved.json)、[attempt_01_process_created.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/attempt_01_process_created.json) | 15直接／33安装输入、一App及原私有配置。 |
| 原始输入和actual | [probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/attempt_01/probe_trace.jsonl)、[result.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/attempt_01/result.json) | target_before实际buffer、actual_read三阶段、3callback与post-pose首错。 |
| 实际backend与D3D12 | [result.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/attempt_01/result.json)、[kit_20261012_151456.log](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/attempt_01/kit_20261012_151456.log) | runtime_configuration、native参数／对象类型；Kit第2688／3620行图形API。 |
| 真实退出／原FAIL | [supervisor_result.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/attempt_01/supervisor_result.json)、[console.log](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/attempt_01/console.log) | exit124/124/1、全树309.718s、原CAPABILITY_PROBE_STOP。 |
| root侧收口 | [owned_window_close_request.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/owned_window_close_request.json)、[owned_tree_termination_request.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/owned_tree_termination_request.json)、[owned_tree_termination_result.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/owned_tree_termination_result.json) | 精确所属PID／创建时间校验、WM_CLOSE及强杀实际返回。 |
| 离线解释 | [runtime_analysis.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/runtime_analysis.json) | 9个raw文件hash、分层能力、离线FD、强杀布尔作用域澄清；原文件不改。 |
| 关闭窄修复与最终交付 | [run_cr12_carrier_target_capability_probe.runtime_attempt_01.py](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/run_cr12_carrier_target_capability_probe.runtime_attempt_01.py)、[cpu_cleanup_01.txt](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/cpu_cleanup_01.txt)、[cpu_cleanup_01.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/cpu_cleanup_01.json)、[delivery_final.json](../../../../../../../../logs/scan_assignment/20261012_cr12_carrier_target_capability/repro/delivery_final.json) | 冻结源副本、CPU-only修复、最终保护与导航检查。 |

报告与[主题导航](../../REPORT_INDEX.md)、[当前交接](../../TASK_PROGRESS.md)互相衔接。完成本轮有限审计、条件性探针及离线收口后停止；没有第二候选、第二App、mount接回、扫描、训练或Git写操作。
