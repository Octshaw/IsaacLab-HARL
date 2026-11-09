# CR12 原生初始化诊断与参考恢复里程碑

日期：2026-10-13（本机 Asia/Shanghai）。状态：**MILESTONE_STOP / PENDING_GPT_USER_REVIEW**。

## 本轮结论

1. **新增了可核验的原生证据。** 主工具 CUDA driver error log 在首次 PLAY 期间先记录 cuMemFreeHost→1，再记录 cuMemcpyDtoH_v2→700。随后唯一必要补充 CUPTI 在真实目标 PID 25800 中取得非空释放指针、拷贝参数、context UID、原生 module+offset 和此前的内核启动；已超出旧05/06只有 PhysX GPU700 汇总的层次。
2. **LOCALIZATION_PARTIAL。** 两个失败调用均经过 PhysXGpu_64.dll 与 omni.physx.fabric.plugin.dll；首次 PLAY 内捕获到 sb_copyOrApplySoftBodyDataDEPRECATED 启动。已定位到 Fabric 初始化的宿主调用路径，未定位非法访问的设备指令、源码行或唯一因果根因。不能把首次返回700的拷贝或此前返回0的内核启动直接认定为故障源。
3. **诊断接线已实施并真实验证；原生初始化恢复 NOT_ESTABLISHED。** 新增独立 native 预算、目标进程身份、驱动日志、官方 CUPTI callback 适配、首错/输出边界和关闭接线。两次真实诊断都只执行首次 PLAY、零目标。未发现可支持普通 repo-local 初始化修复的错误配置或生命周期证据，因此没有猜改原场景或安装库。
4. **正式 R1 NOT_ESTABLISHED；D1 NOT_RUN，跨 frontend 比较不存在。** 本轮两个 App 均为 DIAG_NATIVE，即使命令保留 case-id R1，也不具备正式 R1 资格。tensor_start/view/target/actual 都为0，不能判目标 API 机制失败。
5. **提前收口，原因不是额度耗尽。** 独立新额度使用2/6 Apps、DIAG_NATIVE 2/3、累计53.953/7200秒；没有第三次 App。现有源码及采集不足以给出保持原合同的修复，现有工具也不能继续定位设备故障指令；再次原样运行没有新的判别问题。剩余额度不以普通重跑消耗。若继续，明确建议另审一次仅关闭原 Fabric 输出路径的独立诊断，具体接口和代价见末节。

分类为 **NATIVE_DIAGNOSTIC_EVIDENCE_ACQUIRED / LOCALIZATION_PARTIAL / ENGINEERING_RECOVERY_NOT_ESTABLISHED / R1_NOT_ESTABLISHED / D1_NOT_RUN**。这不是 VALID_CASE_FAILURE，也不写 REVIEW PASS。

## 依据、起点与不变合同

当前任务授权独立6次 App、最多3次原生诊断及累计7200秒；旧[启动恢复报告](CR12_REFERENCE_STARTUP_RECOVERY_AND_R1_D1_MILESTONE_REPORT.md)的6/6、133.530秒、01/03异常退出和05/06首 PLAY GPU700保持。正式依据仍为[参考例与差异方案](../20261012/CR12_CARRIER_REFERENCE_EXAMPLE_AND_DIFFERENTIAL_PROBE_PLAN.md)和[Poisson运行报告](../20261012/CR12_CARRIER_POISSON_REFERENCE_AND_FRONTEND_RUNTIME_REPORT.md)。

开始时只读核对 main / HEAD b8c04d87db4eb720e845b4ebe794761f44d59ea5，index为空；入口、监督及核心已有未跟踪文件，导航已有修改，均未当作干净工作区。版本为 Isaac Sim 4.5.0.0、Isaac Lab 0.36.23、Torch 2.5.1+cu121、NumPy 1.26.4。GPU为 RTX 4060 Ti，驱动610.60、WDDM；驱动版本不等于 Torch CUDA build 或已安装 Toolkit 版本。[本轮基线](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/baseline.json)保存版本、初始直接清单、Git状态、真实配置、旧证据及源码快照。

保持完整 Poisson 两Cube、beam、attachments、原资源/材料/ground/light、cm单位、Z-up、GPU dynamics、60Hz async、原 AsyncDemoBase/legacy callback。CPU tensor frontend/ordinal−1仍是预期，因未创建 view，本轮没有 actual ordinal 证据。未创建 Lab SimulationContext，Lab reset及显式simulate/fetch/render均0。

正式数学/协议保持：原float32 X输入115.02741241455078、115.10964965820312、115.24665832519531 stage cm；Y0/Z150/单位旋转；h=0.01666666753590107秒；时间残差门1e-12秒、位置门1e-6米、旋转门1e-6弧度。c1→T1，c2写前读T1再T2，c3读T2再T3，c4读T3且停发，c5/c6为两个新hold interval，c6封存后停止。本轮所有这些目标/读回/hold均未执行；上述值是既定输入，不是 actual。

## 工具选择、覆盖与限制

主工具：[CUDA_LOG_FILE驱动支持](https://docs.nvidia.com/cuda/archive/13.1.1/cuda-programming-guide/02-basics/intro-to-cuda-cpp.html#cuda-log-file)。本机610.60满足该功能r570及以后的驱动前提；真实 System32/nvcuda.dll 版本32.0.16.1060，SHA256 e4919e07d3fafbaf2d467d45be19316532376178ed800adb9cf34c1c52102bed。仅对子进程树设置 CUDA_LOG_FILE 为本次 capture/cuda_driver.log，移除 CUDA_LAUNCH_BLOCKING；没有重复同步诊断、全局环境写、GPU健康算子或新上下文。

工具先核对后运行：定向查找 PATH、既有工具位置和相关注册信息，未找到可直接执行的 Compute Sanitizer、cuda-memcheck、nsys、ncu 或所核对的原生 debugger CLI。没有据此安装工具，也没有把额外同步开关当新能力。[初始工具审计](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/tool_audit_cuda.json)及[debugger/引擎能力审计](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/native_debugger_engine_capability_audit.json)保留实际范围；这不是全磁盘工具库存。

attempt01启动前已冻结[主采集计划](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/capture_plan.json)。驱动在实际 Python 启动前继承环境，覆盖 AppLauncher、扩展、资源、场景构建、首次 PLAY，日志保留至退出。但只记录其支持的出错 API，不提供成功调用、参数、上下文或设备 fault PC；空文件不能证明初始化健康，行中线程号也不能单独充当 PID。

attempt01取得 FreeHost1/DtoH700 后，明确盲区是“释放了什么、谁释放、拷贝什么、此前有哪些成功调用”。因此启用唯一补充——已安装的官方 CUPTI Driver Callback API，不启动第二套 CLI/replay。实际DLL：

| 模块 | 版本及SHA256 |
| --- | --- |
| C:/isaacenvs/isaac45_harl/Lib/site-packages/torch/lib/cupti64_2023.1.1.dll | 2023.1.1.0，API18，26fcbaa723970aaa75a0a48b1f4707af405c2558015ea29009ee96bd54661e2f |
| 实际栈中 DriverStore/nvle.inf_amd64_e558d6817454b223/nvcuda64.dll | 32.0.16.1060，4a169382b197a4d7cb2731addb997f918b0343075e33127a47ea0843734b5fe8 |
| I/extsPhysics/omni.physx.foundation/bin/PhysXGpu_64.dll | 5.5.1.0；完整路径/哈希见[01原生分析](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/attempt_01_native_analysis.json) |
| I/extsPhysics/omni.physx.fabric/bin/omni.physx.fabric.plugin.dll | FileVersion UNKNOWN，f5860f23a051933fed133ff0668d59b6e14a165d3e9a7697c43a15e450ac0cf2 |

I指本机 isaacsim 安装目录。最后两项不是重新安装的文件。CUPTI ABI使用匹配12.1.105的官方header：只将官方redistrib组件下载到内存核验并保存必要header和来源清单，未写入/安装zip或DLL；其中DLL与本机现有DLL逐字节一致。[补充能力审计](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/supplement_capability_audit.json)、[官方来源清单](https://developer.download.nvidia.com/compute/cuda/redist/redistrib_12.1.1.json)和[CUPTI 12.1说明](https://developer.nvidia.com/cupti-ctk12_1)支撑版本/接口选择。没有手写DLL hook或二进制补丁。

attempt02前冻结[补充计划](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/capture_plan_02.json)及[新问题/输入依据](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/attempt_02_reason.json)。使用Driver domain1、ENTER/EXIT回调，已知结构按官方Win64 ABI复制，未知参数标为OPAQUE；不解引用kernel payload。回调内没有CUDA操作、清错、同步、context创建或target提交。[官方callback约束](https://docs.nvidia.com/cupti/main/main.html)以及[ctypes回调生命周期说明](https://docs.python.org/3.10/library/ctypes.html#callback-functions)用于实现边界核对。

真实 subscription/version/enable/unsubscribe 均成功，覆盖在实际目标 AppLauncher import 前开始，到STOPPED及源cleanup后、app.close前结束。CUPTI自身注册前内部操作和app.close内部不在callback覆盖中；主driver日志独立保留。没有额外工具进程或自动重放。实际目标身份由owned registry的PID+creation time+image+parent及目标内PID/TID共同核验。

适配器保存选定的allocation/free/context/module/kernel/error记录及256事件滚动窗口，最多48个栈帧，普通错误栈15类外加首FreeHost/首fatal保留位。Windows只读栈采用[RtlCaptureStackBackTrace](https://learn.microsoft.com/en-us/windows/win32/api/winnt/nf-winnt-rtlcapturestackbacktrace)与[GetModuleHandleExW](https://learn.microsoft.com/en-us/windows/win32/api/libloaderapi/nf-libloaderapi-getmodulehandleexw)，无符号时只报告module+offset；48帧上限及模块卸载竞争使完整性保持UNKNOWN。

Python GIL、回调锁、文件I/O、栈采集会影响native线程调度；两次耗时不得用于性能比较。host_phase仅表示最近记录的宿主阶段，不代表异步设备操作的起源；callback序号是宿主采集顺序，不是GPU依赖图。driver壁钟、Python epoch/monotonic及supervisor到达时间分别保留，跨流仅粗对齐，不拼成严格因果时间线。

## 两次实际 App

| 本轮attempt | 目的/采集 | ctor / 全树 / 收口秒 | Stage/PLAY/closing updates | 目标/Conda/监督退出码 | 结果 |
| --- | --- | --- | --- | --- | --- |
| 01，DIAG_NATIVE | 新driver错误日志；目标PID23740，Conda17280 | 11.375 / 27.281 / 5.828 | 17 / 1 / 1 | 0 / 0 / 1 | FreeHost1→DtoH700；原tensor_start前停止 |
| 02，DIAG_NATIVE | driver＋唯一CUPTI补充；目标PID25800，Conda26092 | 9.563 / 26.672 / 7.344 | 17 / 1 / 1 | 0 / 0 / 1 | 取得参数/context/Fabric栈；原tensor_start前停止 |

收口从work_done/stop请求到全所属树退出计，包含app.close及native清理。每次41条PID+creation身份，合计82条均自然exit0，无强杀、无remaining；工具在真实目标内，不是分析Conda壳。监督exit1如实表示参考配置未建立，不用target exit0覆盖它。两次simulation_stop返回及STOPPED均观察到；app.close开始可见、返回NOT_OBSERVED、post-close clock UNKNOWN。自然退出不补造完整Python关闭证据。

两次均source create1、tensor_start0、view0、target0、actual0、协议callback0、late legacy callback1。首次PhysX错误在pre1/post0封存；最终pre1/post1、init0/measurement0/drain1。这个post事件不能证明失败的GPU求解成功；STOPPED回零及晚到callback独立保留，不覆盖seal。

DIAG冻结首前缀上限5，低于授权16；一次PLAY、零target，达到原tensor/legacy终点时阻止T1。授权诊断ctor600/tree1800/close120秒、Stage120updates/600秒、PLAY60updates/300秒。正式profile保持ctor180/tree600/close60秒、Stage120/120、PLAY60/30、init4/measurement5/drain4/total13、target3/callback6。此次未使用诊断墙钟换取更多物理事件。

两次严重错误均发生在第一个active update内部，随后没有新的主动PLAY update或目标。CUPTI首fatal包与PhysX原first-failure分别保留：适配器不能中断正在运行的C调用，错误后本次update/关闭仍可能产生晚到事件。attempt01监督首次读到driver700晚于入口work_done，attempt02也不能声称supervisor文件轮询率先阻止了同一次update。原入口first-failure仍是PhysX logger，未被后到driver/tool错误改写。

## 原生证据及语义判别

attempt01的[原始driver日志](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_01/capture/cuda_driver.log)共21,288字节、289行，145次return记录（1次code1、144次code700）。line1是16:54:18.645/TID24676/cuMemFreeHost→1；line3是16:54:18.656/同线程/cuMemcpyDtoH_v2→700；line5是同毫秒/TID16840/cuStreamSynchronize→700。关键TID与目标自己的main/logger见证匹配。它们位于首次PLAY期间，而不是证明故障在更早构造期发生。[独立分析](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/attempt_01_native_analysis.json)保存原hash、时间、线程和模块证据。

attempt02的[CUPTI raw](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_02/capture/cupti_driver.jsonl)为1,839,772字节、3530行。实际21482 callbacks（10741 enter/exit对），持久化3510个driver事件；17972个未持久事件按预定滚动策略淘汰，20596 callbacks参数未解码。8个错误栈，137次错误按有界策略未另取栈，tool_error=null、capture_truncated=false、unsubscribe完成。不能称为完整API trace、所有allocation追踪或设备race检查；首错误至首700之间也存在812个未持久callback事件。

| 新证据 | 本次actual及可得结论 |
| --- | --- |
| 首非零driver callback | line2650 / seq19792，PID25800/TID26428，cuMemFreeHost→1；p=0x20b0000006c，非NULL；context=0x207cd24c8a0，UID1 |
| 释放宿主调用栈 | PhysXGpu_64.dll+0x25bd1，外侧Fabric+0xc8cc/+0xb372/+0xb25f/+0xd8c5/+0x3735d，再到omni.physx插件 |
| 首copy前分配（首FreeHost之后） | line2680 / seq19824，cuMemAlloc_v2成功，dptr=0xb05c48400，18456 bytes，同context、同TID |
| 首次PLAY保留的kernel launch | seq19842，sb_copyOrApplySoftBodyDataDEPRECATED，grid[35,1,1]、block[128,1,1]，stream0x208f2789c60，return0 |
| 首700 callback | line2946 / seq20900，cuMemcpyDtoH_v2；srcDevice=0xb05c48400，dstHost=0x20c1b653460，ByteCount=18456，同PID/TID/context |
| 拷贝宿主调用栈 | PhysXGpu_64.dll+0x25e21，外侧Fabric+0xdd38/+0xd9b5/+0x3735d，再到omni.physx插件 |
| 后续错误 | cuStreamSynchronize及free/cleanup等700，位于首fatal之后，未取代首错 |

首FreeHost与首copy callback的本机epoch相差约13.666ms；这仅是同采集时间基准的宿主观察间隔。context UID只标识捕获到的context，未额外调用CUDA API取得context→device映射。graphics证据中的GPU0不被伪装成这个context的独立设备查询结果。

另外，seq19774在首FreeHost前记录cuStreamSynchronize(stream0x208f2791c00)返回0；首700后的seq20907/20938在同stream返回700。softbody启动位于另一个stream0x208f2789c60。这个跨stream事实进一步限定观察窗口，但不能构造完整GPU执行依赖或唯一归因。

已排除“这次只是NULL free”的假设；但未在已保存、已解码的allocation/registration中找到释放指针，不等于证明从未分配或已经double-free。普通host dst也不要求必然出现于CUDA pinned allocation记录。copy源与已记录成功分配在地址和长度上匹配，不支持把此次copy简单判成明确的device buffer越界；它仍可能报告更早的异步错误。

停止态readiness捕获了NVTT等105次cuLaunchKernel成功返回；加上首次PLAY内上述softbody启动，总计106次。首次PLAY保留到首fatal之前只有上述softbody内核启动。return0说明启动调用被接受，不证明设备执行完成，更不证明该内核导致700。[CUDA 12.1 memory API语义](https://docs.nvidia.com/cuda/archive/12.1.0/cuda-driver-api/group__CUDA__MEM.html)说明这些API可能返回此前异步操作的错误；[error语义](https://docs.nvidia.com/cuda/archive/12.1.0/cuda-driver-api/group__CUDA__TYPES.html)也不支持在严重700后继续原进程求解。因此这里是更具体的宿主调用路径证据，仍没有device fault PC/kernel源码行。

完整紧凑提取、实际DLL哈希及raw定位见[attempt02原生分析](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/attempt_02_cupti_analysis.json)。原始driver log在两次均有同类序列；补充工具没有消除故障，也没有将诊断运行提升为非插桩恢复成功。

## 实施内容与修复去留判断

源码复用现有[入口](../../../../../../../../scripts/environments/run_cr12_carrier_poisson_reference.py)、[监督器](../../../../../../../../scripts/environments/supervise_cr12_carrier_poisson_reference.py)和[正式核心](../../../../../../../../scripts/environments/_cr12_carrier_reference_runtime.py)。新增[_cr12_cupti_callback_capture.py](../../../../../../../../scripts/environments/_cr12_cupti_callback_capture.py)只是官方callback适配器，正式核心不依赖日期repro脚本。

- 入口：显式native里程碑/DIAG角色，冻结工具/环境/hash，AppLauncher前真实身份见证与CUPTI注册；正式分支拒绝DIAG工具；首fatal及外部stop检查，source cleanup后/app.close前取消订阅。先前Viewport延迟、250ms停止态readiness、Carb Item处理和raw-first/latecallback封存保持。
- 监督：独立6/3/7200账本，诊断/正式墙钟隔离，真实Python路径及进程身份，采集输出监测、首次stop包无覆盖写入、工具失败与实验失败分开、全所属树收口。正式R1资格必须清除两种诊断环境/工具；D1仍需完整且共同条件匹配的正式R1。
- 适配器：官方ABI/version/hash准入，有限参数复制、滚动记录、native stack映射、首fatal原子stop包、输出边界、异常不越过C callback ABI、取消订阅失败时保留callback强引用。没有在callback内CUDA调用、同步或改变physics。

当前正式core SHA256为b0437b91845b8254fb73aaf975a2745715170c6a9666ff37ba9833778a115721，未改。attempt01、02各自preflight和repro/runtime_sources/attempt_01、attempt_02保存实际运行版本：01直接源码19项，02为22项；不能将02补充后的代码冒称01实际字节。当前入口SHA048e4d3f6cc691f893bc8b5a3bf88b21ac2f9f2997e477901d35de0026395599，监督SHA0057edd866163d4249e0039e19f4a58b84dd89e5a2f9c5380ddedca7c533737a，helper SHA b553ef83fc7b7f254fc45e34e99a1c364a3581bb70e25c0e7a613972f7d4cdb6；完整运行前后清单以每次preflight为准。

针对Fabric路径的[源码复核](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/fabric_initialization_source_review.json)没有给出范围内恢复修复依据：

- 原Poisson构造器明确enable_tensor_api=True、enable_fabric=True；AsyncDemoBase先查扩展状态再启用，当前wrapper没有替代构造器或手动重复Fabric update。
- 入口仅显式加载demos/commands；02日志只有一次Fabric startup和一次native plugin initialize，shutdown发生在错误后；实际4项源settings完全匹配，fabric/tensor为true，admission为空。
- 原README要求load simulation stage前启用Fabric；当前demo构造先于Manager.open_new_stage，符合顺序。未发现需要延后、重启或重新建立Fabric的证据。
- 关键free/copy/softbody实现位于已安装native二进制，直接相关目录未提供可用实现源码/匹配PDB。模块归属不能自动证明库bug，更不能证明升级必需。

因此未禁用原Fabric、删shape/beam、改cooking、调solver/阈值/频率或换后端来制造恢复结果。也未再运行一个相同正式R1来重复已经确定的首次PLAY故障。实施和验证到的是新增诊断/保护路径；GPU初始化工程恢复本身仍未建立。

## 针对性CPU与运行证据的边界

| 证据 | CPU结果 | 覆盖 |
| --- | --- | --- |
| [entry01](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/cpu_native_entry_01.json) | 9方法/49子例PASS | 新角色、预算、冻结环境、首错、诊断终点、正式隔离 |
| [supervisor01](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/cpu_native_supervisor_01.json) | 10/39 PASS | 新账本、命令/归属、输出限制、关闭、准入和正式资格 |
| [entry02](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/cpu_native_entry_02.json) | 6/50 PASS | 5个新增supplement方法和1个直接受影响的冻结门；注册失败仍finally关闭、phase/check转发、正式拒绝 |
| [supervisor02](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/cpu_native_supervisor_02.json) | 4/21 PASS | 精确补充manifest、外部stop包、无覆盖race、正式清理 |
| [CUPTI适配器](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/cpu_cupti_capture_01.json) | 12/34 PASS | 官方结构布局、指针复制、错误/滚动/栈边界、注册及关闭失败 |

各正式CPU产物errors/failures为空，相关源码hash一致；fake未启动App、未加载真实CUPTI、未执行CUDA。开发阶段曾纠正监督测试fixture token/DIAG条件泄漏后才形成PASS产物，不把开发修正说成首次全通过。没有重跑历史33/86、35/99、10/47、H0/C0或Phase B资格。CPU表有受影响检查复用，不合并为去重后的“总测试数”。

真实attempt02才证明本机CUPTI可订阅、覆盖目标并拿到参数/栈，CPU不证明此事实。真实两轮又明确证明初始化仍失败，不把工具成功、target exit0、normal setter None或无新增报错解释为目标响应成功。

## 命令、证据与预算收口

实际工作目录始终 E:\Project\IsaacLab_HARL，监督/目标解释器 C:\isaacenvs\isaac45_harl\python.exe。以下是本轮已执行记录，不是再次运行授权：

~~~powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/supervise_cr12_carrier_poisson_reference.py --native-recovery-milestone --attempt 1
& 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/supervise_cr12_carrier_poisson_reference.py --native-recovery-milestone --attempt 2
~~~

两个命令串行，均由现有owned supervisor经 D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl 启动明确的真实Python，再进入run_cr12_carrier_poisson_reference.py。child包含--case-id R1 --device cpu --enable_cameras --info --mobile-startup-diagnostics --native-recovery-milestone --run-role DIAG_NATIVE，以及本次独立preflight/output/private userConfigPath、原窗口/DPI/延迟Viewport参数。--device cpu指tensor frontend，不是切CPU dynamics。完整、无省略的实际child argv和Windows command line见[01 command](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_01/command.json)、[02 command](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/attempt_02/command.json)。

第二次的新增冻结准备命令（只读输入及写本次证据，不创建App）：

~~~powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/prepare_native_recovery.py --role DIAG_NATIVE --reason logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/attempt_02_reason.json --entry-cpu 02 --supervisor-cpu 02 --capture-plan logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/capture_plan_02.json --cupti-cpu 01
~~~

CPU逐方法/源码哈希/解释器和已记录命令由上表JSON与相邻txt定位；CPU runners仅在repro使用。每个attempt的preflight、command、console、probe_trace、result、supervisor_result、capture目录和process registry保持原位。[统一App账本](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/app_ledger.jsonl)有2 reserved/2 created/2 completed、pending0；[repair journal](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/repair_journal.jsonl)区分ATTEMPT_STOP、分析中的RECOVERY_PENDING和最终MILESTONE_STOP。

CUPTI文件硬边界128MiB（保留结束记录空间）；单attempt采集输出目标512MiB、本轮1GiB由监督软轮询阈值控制，关闭可能继续增加字节。此次均未触边、未截断。两attempt最终全部输出分别4,019,061和5,851,516 bytes，合计9,870,577 bytes；不是用supervisor早于自身落盘的较小采样值代替最终值。两次driver各21,288 bytes，CUPTI1,839,772 bytes已包含在内；repro离线资料另外存放，不隐藏仍存活的目标耗时。

各attempt的离线证据解析在该所属树退出后进行；最终综合分析/报告在两棵树均退出后进行，不计GPU/App运行。两次监督末尾driver文件离线解析各约0.016秒，已在capture_summary单列；综合分析累计耗时未独立计量，保持UNKNOWN，分析生成时间由JSON保存，不冒充精确解析时长。工具没有额外spawn或replay，也没有独立CUDA健康进程。

[最终保护与预算核对](../../../../../../../../logs/scan_assignment/20261013_cr12_native_reference_recovery/repro/final_reconciliation.json)复用直接清单：旧21组339项（重复引用保持原粒度）、额外历史18项、core/owned/旧tests4项、初始源码快照5项全部一致；每个App的37项直接installed输入及各自冻结运行源码复核通过。两次所有进程身份闭合、正式qualified case为0、预算无越界。真实user.config、旧报告/raw/退出码/账本与旧额度不改。没有全安装目录重库存，没有安装/升级/系统/缓存修改，没有Git add/commit等写操作，HEAD/index保持。

本轮只新增本主报告并局部更新TASK_PROGRESS和REPORT_INDEX；原历史段落保留。导航审阅副本及范围核对置于repro，未借此重写旧报告或声称GPT已接受。

## 唯一下一步建议与代价

**建议用户另审一次Fabric-off的独立短DIAG合同，而不是继续原R1盲重跑。** 仅改变原Fabric输出路径的启用状态，保留同完整Poisson场景、GPU dynamics、tensor、异步频率和零目标短前缀；使用源码中已有的扩展管理接口：

~~~python
manager.set_extension_enabled_immediate("omni.physx.fabric", False)
~~~

若获后续授权，应在原Poisson构造之后、Manager.open_new_stage之前执行并读回状态，避免原构造器enable_fabric=True再次启用；实现仍须独立冻结/CPU拒绝检查。当前正式scene准入明确要求fabric=true，**本轮未改该门、未实施或运行此候选**。

这个单变量能回答“故障是否依赖原Fabric输出路径”，不能唯一证明Fabric内部实现有错；关闭它可能改变软体可视更新及数据路径，因此必须另立DIAG合同，不能记原R1通过或解锁D1，也不能据此直接接回CR12。是否接受这项合同变化是实际需要用户选择的最小边界。若继续坚持原Fabric合同，则需具备其原生内部实现/符号或更强设备错误定位能力的引擎侧处理；本轮未授权安装工具、修改库或升级，现有证据也未证明升级必需。

本轮在2/6处结束，保留全部失败与原始证据，等待GPT/用户审阅。
