# CR12 Fabric-off：社区依据、兼容性与有界初始化干预

日期：2026-10-13，Asia/Shanghai。状态：**本轮有界判别结束，PENDING_GPT_USER_REVIEW**；不是 REVIEW PASS。仓库 `E:\Project\IsaacLab_HARL`，HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，分支 main，原工作区非干净，index 保持空。

## 结论与本轮停止位置

1. **Fabric-off 实际成立。** 两个新 App 都在原构造器完成后、实验 Stage 创建前，成功执行一次 `set_extension_enabled_immediate("omni.physx.fabric", False)`。之后到初始化终点均为 false；相对干预前，仅该扩展从 enabled 集合移除，10 个关键扩展状态保持，未观察到其他关键依赖级联停用。
2. **两次都越过了旧 Fabric-on 的阻断，取得原生初始化证据。** 原 `on_tensor_start`、原 NumPy SimulationView、MovingBody view 各一次；原生初始 pose/twist、mass/COM/inertia 合法读回。两次均 init1 + drain1、started/completed2/2、pending0，运动目标尝试与返回均0。有限证据支持本次停用路径及其连带影响改变了初始化结果；不证明唯一 Fabric 内部 bug。
3. **未完成非插桩确认。** 两次 A–F 成立、G 失败。01 的目标 Python/Conda 自然 exit0，但部分所属驱动 updater/控制台子进程未自然退出；02 使用有源码依据的完整扩展关闭变体，仍未在关闭预算内完成，且目标 Python/Conda 也被强制终止。两次原始监督分类 `RECOVERY_PENDING`、exit1 保留；本报告归类为 CLOSEOUT_PARTIAL，不能解锁 OFF_CONFIRM。
4. **社区候选并未全部在本机测试。** 替换软体、升级 Sim、历史驱动/异机对照、改变碰撞表示、扩大 GPU buffer 对本机完整 Poisson 场景仍为 NOT_TESTED；本轮 Fabric-off 为 DIAGNOSTIC_ONLY，关闭变体为 RUNTIME_TESTED、未解决自然收口。
5. **兼容性审计没有给出已确认的本机不兼容项或升级必修结论。** Lab2.1/Sim4.5、Python3.10/Torch2.5.1 cu121 有对应版本文档；610.60 不在所查旧验证组合中，但未发现直接吻合本机 FreeHost1/DtoH700 的官方已知问题。数字不同不等于不兼容。
6. **下一项建议是设计独立 Fabric-off 执行配置的准入合同。** 它应明确关闭与所属 helper 的验收边界，先补足非插桩初始化/关闭，再另审首个原目标响应验证；不复用原 R1 的 fabric=true 资格，不直接接 CR12。当前不优先升级环境，也不再重复本轮关闭候选。

结果分层：`COMMUNITY_AND_COMPATIBILITY_AUDIT_COMPLETE`；`FABRIC_INTERVENTION_APPLIED`；`INITIALIZATION_BOUNDARY_REACHED`；`FABRIC_DEPENDENCE_SUPPORTED` **仅限有插桩的首次初始化前缀和有限历史对照**；`CLOSEOUT_PARTIAL`；`FABRIC_OFF_UNINSTRUMENTED_CONFIRMATION=NOT_RUN`；`ORIGINAL_R1_NOT_ESTABLISHED`；`D1_NOT_RUN`。

实际使用 **2/4 Apps、累计所属树151.923s/3600s**，两树均已关闭，无剩余所属 PID。尚余2槽没有继续使用。机器原始结果中的 `RECOVERY_PENDING` 表示监督器仍允许有依据的工程恢复，不代表本轮必须耗尽额度；主执行者在关闭变体未解决问题、没有新的具体修复依据后结束运行，并在 repair journal 记录停止。旧 native2/6 及其他历史预算没有转用。

## 路径与证据时态

下文缩写均以仓库根为基准：

- `E = scripts/environments/`
- `Q = source/isaaclab_tasks/test/`
- `T = source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`
- `L = logs/scan_assignment/20261013_cr12_fabric_intervention/`，`R = L/repro/`
- `L_native = logs/scan_assignment/20261013_cr12_native_reference_recovery/`
- `I = C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/`

`R/baseline.json` 在编辑前冻结直接输入、5份源码副本、37项直接安装输入、1个源网格、15个直接历史证据、真实 user.config 与导航原文；本轮随后只增审2项直接API/config文件。没有建立全仓库/全部安装/339项历史库存。报告所引 `logs/` 证据受原 Git ignore 规则影响，**目前仅本机可取，不随新 checkout 自动提供**，未上传或打包发布。

`capture_plan.json`、`closeout_source_review.json`、reason02 中的待运行/假设措辞是运行前冻结时态；不回写它们为成功。02 的实际结果由本报告、原 result/supervisor_result 和独立 analysis 表达。

## 社区原始资料与本机对照

以下网页均于 **2026-10-13** 访问，查看正文及可见后续；未下载/执行附件，也未向论坛上传项目内容。相同700只说明错误层相似，不建立共同故障指令。

| 原始讨论、日期 | 实际提供的环境与触发 | 作者确认与维护者建议的区别 | 与本机差异、当前适用性和本地状态 |
|---|---|---|---|
| [IsaacLab #3416](https://github.com/isaac-sim/IsaacLab/issues/3416)，2025-09-10；9月15日及10月23日后续 | 自定义 deformable teddy 初始化/reset、tensor/Fabric illegal-address。版本/OS/GPU栏仍带 e.g.，实际版本与设备 UNKNOWN | 作者确认换成 rigid primitive 后可初始化，这是替换对象绕过。维护者要求真实版本/repro、建议推荐驱动；10月23日推测已解决后关闭，不是原软体修复确认 | 同为软体初始化/Fabric错误层；资产与 Lab reset 调用链不同，本机旧错早于 tensor_start。完整 Poisson 删/换 beam **NOT_TESTED**；本轮禁止，改物理场景需另审 |
| [NVIDIA 348534](https://forums.developer.nvidia.com/t/crash-after-adding-joint-position/348534)，2025-10-21；10月24–27日回复 | Sim4.5、Ubuntu22.04、RTX4090、570.195.03；Franka/kitchen joint-position路径 | [维护者10月24日](https://forums.developer.nvidia.com/t/crash-after-adding-joint-position/348534/3)建议5.1；[作者10月25日](https://forums.developer.nvidia.com/t/crash-after-adding-joint-position/348534/4)确认实际用5.0.0不再崩溃。精确场景/配置是否完全保持 UNKNOWN | Linux articulation 与本机 Windows Poisson 首次PLAY不同；不能写升级一定修复本机。Sim5.0/5.1隔离运行 **NOT_TESTED**，新环境/安装本轮未授权 |
| [IsaacLab #2023](https://github.com/isaac-sim/IsaacLab/issues/2023)，2025-03-05；3月6–7日、4月18日回复 | Sim4.5、Lab2.0.2（正文2.0）、Windows11 build26100/24H2、RTX4090、537.58；4096 Ant并行训练，空例可运行 | [作者3月6日](https://github.com/isaac-sim/IsaacLab/issues/2023#issuecomment-2703156576)确认其他 Quadro RTX4000/556.39、A3000/553.24机器可运行；后又回4090求助。4月18日552.86是维护者建议，未见作者确认原机器修复 | 共享Windows/4.5错误层，但工作负载/驱动/GPU不同。原贴CUDA栏12.2不能等同安装命令里的Torch cu118。本机匹配Poisson的552.86/异GPU对照 **NOT_TESTED**；驱动属于系统范围，conda隔离不能隔离显示驱动 |
| [Discussion #1474](https://github.com/isaac-sim/IsaacLab/discussions/1474)，2024-11-28；12月12日确认 | Sim4.2，由2023.1.0迁移；接触时PhysXGPU错误；精确Lab/OS/GPU/driver UNKNOWN | [11月28日建议](https://github.com/isaac-sim/IsaacLab/discussions/1474#discussioncomment-11407587)增大gpu_* buffers；[作者12月12日](https://github.com/isaac-sim/IsaacLab/discussions/1474#discussioncomment-11538903)确认 Convex Decomposition→Bounding Cube 有效。buffer方案没有同等确认 | 接触/碰撞表示问题不等同本机初始FreeHost/copy链。本机Poisson碰撞表示和buffer变更均 **NOT_TESTED**，会改变物理条件，本轮未做 |

本机状态进一步区分：

| 事项 | 状态 | 证据边界 |
|---|---|---|
| 历史 Fabric-on driver/CUPTI采集 | DIAGNOSTIC_ONLY | `L_native/attempt_02`，真实FreeHost1及DtoH700，未到tensor_start；不是修复 |
| 本轮 Fabric-off | DIAGNOSTIC_ONLY | 新01/02首次初始化前缀成立，均零目标，关闭PARTIAL |
| 公开完整extension关闭选项 | RUNTIME_TESTED | 新02实际false，仍未完成自然全树关闭，不能作为已验证默认 |
| 新profile、目标闩、关闭条件分支 | CPU_OR_SOURCE_ONLY（相应CPU断言） | fake验证逻辑，不证明GPU成功；只有本轮真实路径另有runtime证据 |
| 前轮裸carrier GC／固定CR12成功 | NOT_APPLICABLE（作为本次修复对照） | 不能代替完整Poisson同一变量实验；原证据本身没有被否定 |
| 原GPU故障唯一设备指令；02关闭未完成的唯一原因 | UNKNOWN | native caller stack不等于faulting GPU PC；最后卸载事件也不等于阻塞根因 |

针对本轮新关闭现象，只补查一条直接相关原始讨论：[自动测试结束后 nvngx_update 仍驻留](https://forums.developer.nvidia.com/t/how-to-disable-nvngx-update-exe-during-automated-test/312497)。2024-11-07原作者与2025-07-10回复描述类似外部程序退出后 updater 不结束；可见内容没有已确认修复，且不是本机 Isaac 场景。此资料用于说明症状有外部先例，不用于断言原因或执行系统修改。

## 版本、驱动与组件的只读核对

| 本机项目 | 当前证据 |
|---|---|
| 解释器/环境 | `C:\isaacenvs\isaac45_harl\python.exe`，Python3.10.20；Conda `D:\miniconda3\Scripts\conda.exe` |
| Isaac Sim | distribution4.5.0.0；本轮实际加载原安装Poisson与PhysX扩展 |
| Editable Isaac Lab | 仓库VERSION2.1.0，editable指向当前 `source/isaaclab`；core package0.36.23。两者是不同版本命名，不能把0.36.23当Lab产品版本，也不能把当前dirty fork称原样官方tag（官方v2.1.0 core为0.36.21） |
| PhysX | Fabric扩展106.5.7；`PhysXGpu_64.dll`文件版本5.5.1.0；直接安装输入按SHA冻结 |
| Torch/NumPy | Torch2.5.1+cu121，`torch/version.py` CUDA12.1；NumPy1.26.4。没有为审计运行CUDA健康运算 |
| OS/GPU/backend | CIM：Windows11家庭版中文版10.0.26100；RTX4060Ti、WDDM、driver610.60；两次实际D3D12、GUI、GPU0。Python platform的Windows-10字符串未当OS产品名 |
| Driver DLL | System32 `nvcuda.dll`与DriverStore `nvcuda64.dll`文件版本32.0.16.1060；哈希单独冻结 |
| Toolkit/诊断组件 | 当前PATH未找到nvcc，不能据此证明全机没有Toolkit；不重复前轮工具发现。实际CUPTI来自Torch安装目录 `cupti64_2023.1.1.dll`，API18。驱动、Torch CUDA构建、Toolkit、诊断DLL分别表达 |

[Lab2.1版本化安装文档](https://isaac-sim.github.io/IsaacLab/v2.1.0/source/setup/installation/index.html)支持/推荐Sim4.5；[pip页面](https://isaac-sim.github.io/IsaacLab/v2.1.0/source/setup/installation/pip_installation.html)给出Python3.10、Torch2.5.1、cu121和Sim4.5.0。[二进制安装页面](https://isaac-sim.github.io/IsaacLab/v2.1.0/source/setup/installation/binaries_installation.html)列Win11/552.86历史测试组合；pip页Windows CUDA12用“required552.86”的历史表述。不能把这两种表述混成610.60已知不兼容，也不能因为610.60较新就视为该旧版本已验证。

固定Sim4.5的requirements/known_issues/release_notes及入口URL此次访问404；版本化Lab文档的Sim/latest链接已漂移，不能作为4.5冻结发布说明。所查[当前Omniverse要求](https://docs.omniverse.nvidia.com/dev-guide/latest/common/technical-requirements.html)是其他当前版本范围，列R570/R580/R595相关组合并说明未列的新驱动未必充分测试。其Vulkan、Blackwell、多GPU、Linux shader等条目没有直接匹配本次单Ada/D3D12/FreeHost1→DtoH700证据，未找到精确本机故障的官方归因。

[CUDA向后兼容说明](https://docs.nvidia.com/deploy/cuda-compatibility/why-cuda-compatibility.html)支持较新驱动运行旧CUDA构建这一层面的原则，不认证整套Isaac/PhysX/图形组合。**结论为产品配对有依据、610.60旧组合验证不足、直接已知不兼容未建立、唯一原因UNKNOWN。** 本轮没有安装、升级、创建新环境、重启/reset、更改注册表/TDR或全局配置。版本隔离不作为当前首选；社区提到的Sim5.0也不能直接提升为本机成功方案。

## 最小实现与科学边界

沿用原入口/监督器、owned-process、私有配置、延迟Viewport、浮动布局、250ms停止态readiness、raw-first和首错保护。改动集中于：

- `E/_cr12_fabric_intervention_contract.py`：独立三角色、精确Fabric状态、零目标初态合同、4App统一预算；可选的关闭恢复清单。
- `E/_cr12_fabric_intervention.py`：公开extension manager调用、启停事件和阶段快照；仅一个精确扩展禁用，拒绝关键级联/重新启用/版本变化。
- `E/_cr12_fabric_initialization.py`：派生原observer；原source方法创建view，getter raw-first，先检查原Stage/scene/generation与公开clock，再封存；原target callable永不调用，setter闩永久关闭。
- `E/run_cr12_carrier_poisson_reference.py`：独立flag/角色与冻结输入核验、接入原构造后干预、完整scene与历史比较、实际关闭设置记录。
- `E/supervise_cr12_carrier_poisson_reference.py`：独立ledger、A–G原始记录核验、条件CONFIRM；自然全树关闭要求保持；新关闭变体只在真实01前提下准入。
- 新3份 `Q/test_cr12_fabric_*` 用CPU fake/实际source AST覆盖新增范围。一次性冻结/检查/分析脚本位于R，生产入口不依赖AgentRead内脚本。

`_cr12_carrier_reference_runtime.py`、CUPTI helper和owned-process模块保持原字节。旧正式scene准入仍默认、精确要求fabric=true；不会接受任意bool。新off角色要求false，ON_MATCH角色要求true。`case_id=R1`仅复用原NumPy分支命名，独立profile明确 `formal_r1_qualification=false / d1_qualification=false`，没有执行正式三目标协议。

实际顺序为：原构造器/`on_startup` → 停止态、无实验Stage时禁用扩展 → `Manager.open_new_stage` → 原`create`和settings → 停止态readiness → exact scene准入 → 单次PLAY → 原合法legacy callback执行原tensor_start → view/参数/初态读回 → 封存 → STOPPED/drain → 原shutdown → CUPTI取消订阅 → App关闭。

这验证的是**原构造器曾启用Fabric后，在实验Stage/物理启动前停用**，不是进程从未加载过Fabric。manager状态与公开启停回调证明可观测管理行为，不独立证明每条native回调已解绑；DLL仍映射也不等于扩展仍启用。

## 共同条件与实际设置

| 条件 | 历史 Fabric-on `L_native/attempt_02` | 新01 | 新02 |
|---|---|---|---|
| 版本、driver、源资产、安装输入 | 同一当前环境；直接hash匹配 | 相同 | 相同 |
| 原场景 | 两kinematic Cube、DeformableBeam、本地网格、attachments、过滤、材料、ground/light | 完整保留，scene结构/属性对照成立 | 同01 |
| 物理/观察 | cm、Z-up、60Hz异步、GPU dynamics、GPU broadphase、TGS；原NumPy独立view路径 | 相同；原view真实创建 | 相同 |
| Fabric | true | 构造后、Stage前单次false | 同01 |
| 启动/Viewport/readiness | 已恢复的原配置 | 沿用 | 沿用 |
| 采集 | driver env＋CUPTI API18、相同DLL/选择/注册阶段 | 相同；独立输出路径 | 相同 |
| 初始化终点 | 首次PLAY错误，tensor_start前封存 | 新适配允许原初态读回，T1前封存 | 同01 |
| 关闭策略 | 默认fast shutdown | 原默认；目标实际exit0 | 显式`fast_shutdown=False`，实际设置false；有意新增的关闭条件 |

原source的4项设置requested/observed与历史相同：displayOptions9217、minFrameRate60、updateToUsd=true、updateVelocitiesToUsd=false。两次在before/after干预及after_stage时速度输出仍true，随后由原source设置为false；这不是新增手工输出后端。

两次pre_play与初态终点八项读值完全一致：`updateToUsd=true`、`updateVelocitiesToUsd=false`、`suppressReadback=false`、`cudaDevice=0`、`overrideGPUSettings=-1`、`renderer/activeGpu=0`、`app/vulkan=false`、`app/window/enabled=true`。10项关键扩展均保持true，包括PhysX foundation、两tensor扩展、demos、commands、USD、renderer、viewport、usdrt。

新增observer、extension状态记录和允许初态读回的终点代码不同于历史wrapper；host时序不能视为完全相同。PID、地址、匿名Stage标识自然不同，但每次自己的Stage/scene/代际固定。02另有关闭策略变化，报告明确披露，不能把02全部结果单独归因Fabric。没有新增ON_MATCH：01已经在原关闭策略下越过旧阻断；02解决的是封存之后的关闭问题，未识别必须新增一个on App才能回答的初始化共同条件变化。结论保持有限历史对照。

## CPU与真实运行结果

| CPU证据 | 方法/子例 | 实际覆盖与结果 |
|---|---:|---|
| initialization01 | 12/43 | 原tensor/NumPy source AST、合法初态、错误/跨clock/代际拒绝、init/drain预算、永不T1；PASS |
| entry01 | 16/95 | 独立角色、构造后禁用接线、原默认保护、状态/依赖、八设置、采集/CONFIRM隔离；PASS |
| supervisor01 | 8/35 | A–G、raw、capture/native、owned退出、四App、条件CONFIRM/ON_MATCH；PASS |
| entry02 | 19/120 | 包含前项入口检查并新增关闭flag/manifest/publickwargs/有效值；PASS，不与entry01重复累加为独立测试数 |
| supervisor02 | 1/7 | 对关闭变体的窄补充：既有01绑定、新manifest/CLI、实际False、G不放宽及CONFIRM继承；PASS |

CPU使用固定解释器，未创建App、未加载真实CUDA/Kit/DLL。formal核心和CUPTI复用未变字节所绑定的历史CPU证据，没有重跑全历史suite。02的窄监督补充与01基础检查分别绑定其实际源码版本，旧CPU hash通过attempt01快照核验，不冒充当前版本。

| 真实项目 | 新01：原关闭策略 OFF_CAPTURE | 新02：完整扩展关闭 OFF_CAPTURE |
|---|---:|---:|
| A/B：有效干预/完整场景 | true / true | true / true |
| C/D/E：边界/原tensor-view/合法初态 | true / true / true | true / true / true |
| F：预声明native/capture检查 | true | true；3次Query600按正常pending分类 |
| G：零目标/计数/停止及自然全树退出 | **false：退出项失败** | **false：退出项失败** |
| 原create / tensor_start / view / target | 1 / 1 / 1 / 0 | 1 / 1 / 1 / 0 |
| 最终物理 started/completed/pending | 2 / 2 / 0 | 2 / 2 / 0 |
| init / measurement / drain | 1 / 0 / 1 | 1 / 0 / 1 |
| Stage outer / elapsed | 15 / 8.532s | 15 / 8.156s |
| PLAY outer / elapsed | 2 / 0.312s | 2 / 0.375s |
| 关闭outer update | 1 | 1 |
| 构造时长 | 10.500s | 9.531s |
| 所属树时长 | 76.219s | 75.704s |
| 从work_done起关闭时长 | 55.125s | 55.735s |
| target / Conda / supervisor实际exit | 0 / 0 / 1 | 124 / 124 / 1 |
| 所属身份 | 41：26 exit0、15 exit124 | 42：37 exit0、5 exit124 |
| STOPPED / 原source shutdown | 均实际观察/返回 | 均实际观察/返回 |
| App.close返回Python / post-close clock | NOT_OBSERVED / UNKNOWN | NOT_OBSERVED / UNKNOWN |
| 最终全部所属树关闭/残留 | true / [] | true / [] |
| 实际attempt输出 | 7,015,672 bytes | 7,068,588 bytes |

两次初态均为原生 `RigidBodyView.get_transforms/get_velocities`：pose xyzw `[115,0,150,0,0,0,1]`，raw twist六零；float32、CPU NumPy、ordinal−1、count1、prim `/World/MovingBody`。mass raw300000、COM `[0,0,0,0,0,0,1]`、inertia对角raw500000000/272500000/272500000，其余0；形状分别1×1、1×7、1×9，均有限。这里保留源单位原值，不擅自解释成SI质量/惯量。

全部getter在同一合法legacy边界、同一Stage代际读回，公开clock为pre1/post1、`OUTSIDE_STEP`、dt `0.01666666753590107`，字段前后clock一致。速度零是允许的初始静止样本；不证明目标消费、移动、停车或长期稳定。封存后仅再记录一对pre/post以及late legacy no-target；没有多warm、额外同步、Lab reset或显式simulate/fetch/render。

## 捕获证据边界与关闭失败

与历史保持同一CUPTI DLL，SHA `26fcbaa723970aaa75a0a48b1f4707af405c2558015ea29009ee96bd54661e2f`，API18、ring256、stack48、硬文件界128MiB。注册在AppLauncher前，结束于STOPPED/原source cleanup后、`app.close`之前；没有新增工具平台、context、CUDA同步或重放。官方callback仍会因Python GIL、记录和文件IO扰动host时序。

| 采集量 | 新01 | 新02 |
|---|---:|---:|
| CUPTI callbacks / enters / exits | 24644 / 12322 / 12322 | 24644 / 12322 / 12322 |
| 非零返回 | 0 | 3，全部`cuStreamQuery=600`，正常NOT_READY |
| first_error / first_fatal / tool_error | null / null / null | null / null / null |
| 唯一持久化API事件 | 5484 | 5487 |
| 未持久化后被ring淘汰 | 19160 | 19157 |
| 截断 / 取消订阅错误 | false / [] | false / [] |
| CUDA_LOG_FILE实际文件 | 未生成，NOT_CONFIRMED | 未生成，NOT_CONFIRMED |

两个目标进程确实配置了独立driver输出路径，CUPTI有真实订阅、回调和取消订阅证据；**driver无文件本身不是无错证明**。CUPTI支持覆盖窗口内未见FreeHost/DtoH的对应失败，不能声称全量API序列或App关闭内部也没有错误。F是既定native/tool检查的限定通过，不代表所有控制台内容均无异常。

01：原target与Conda已自然退出，11个`nvngx_update.exe`及4个`conhost.exe`最终被强制终止124。监督器共发16次TerminateProcess请求，15次成功；另一个conhost在竞态中已自然exit0，请求返回false/winerror5。不能写成16个强杀，也不能把01称为目标App卡死。关闭55s清理保留量触发，硬60s内全树收口。

02的依据：安装 `SimulationApp` 明确默认fast_shutdown=True立即退出、False逐扩展关闭，并将值传给 `/app/fastShutdown`；当前AppLauncher公开kwargs支持bool。基于01的真实关闭失败，本轮按已授权普通关闭修复实施一次有区分能力的变体，未要求先证明唯一根因。**实际False成立，但候选没有解决预算内自然关闭。** 本次5次终止请求/成功返回对应Conda、cmd、目标Python、1个updater和1个conhost最终exit124；其余37个身份exit0。

02的最后相关extension卸载回调约在App.close开始后52.100s，仍有关闭进度。因此只确认“未在60s关闭预算所含的55s自然退出窗口内完成，随后在清理保留时间内强制收口”，不声称永久挂起或最后一个tensor扩展是原因。关闭控制台出现4个 `semantics.schema.editor._is_visible` 访问缺失 `_window` 的AttributeError；与未及时退出的因果关系UNKNOWN，未修改installed或据此猜测另一修复。后16条extension事件保留了最后snapshot的phase字符串；依据时间戳/事件顺序归属App关闭，不能误当初始化前依赖级联。原始记录未重写。

两次退出证据完整且最终无所属残留，但完整自然退出门未通过。不能通过忽略driver子进程、把强制退出写自然、延长60s预算、删除异常记录或移除采集来解锁确认。关闭候选停止，OFF_CONFIRM、ON_MATCH、正式R1/D1、CR12/扫描/训练均NOT_RUN。

## 实际命令与复现定位

所有命令工作目录均为 `E:\Project\IsaacLab_HARL`。运行监督使用下列固定Conda；entry两次CPU检查实际直接调用同一环境的解释器。以下以PowerShell变量缩写相同实际命令前缀，参数及路径可直接展开；不是额外运行记录。

```powershell
$Conda = 'D:\miniconda3\Scripts\conda.exe'
$EnvPrefix = 'C:\isaacenvs\isaac45_harl'
$R = 'logs/scan_assignment/20261013_cr12_fabric_intervention/repro'
& $Conda run -p $EnvPrefix python -c "import sys; print(sys.executable)"
& $Conda run --no-capture-output -p $EnvPrefix python -X utf8 -B "$R/run_fabric_initialization_cpu.py" 01
& 'C:/isaacenvs/isaac45_harl/python.exe' -X utf8 -B "$R/run_fabric_entry_cpu.py" 01
& $Conda run --no-capture-output -p $EnvPrefix python -X utf8 -B "$R/run_fabric_supervisor_cpu.py"
& $Conda run -p $EnvPrefix python "$R/prepare_design_records.py"
& $Conda run -p $EnvPrefix python -X utf8 "$R/prepare_fabric_intervention.py" --role DIAG_FABRIC_OFF_CAPTURE --reason "$R/attempt_01_reason.json"
& $Conda run --no-capture-output -p $EnvPrefix python -X utf8 scripts/environments/supervise_cr12_carrier_poisson_reference.py --fabric-intervention-milestone --attempt 1
& $Conda run -p $EnvPrefix python -X utf8 "$R/prepare_closeout_records.py"
& 'C:/isaacenvs/isaac45_harl/python.exe' -X utf8 -B "$R/run_fabric_entry_cpu.py" 02
& $Conda run --no-capture-output -p $EnvPrefix python -X utf8 -B "$R/run_fabric_supervisor_closeout_cpu.py"
& $Conda run -p $EnvPrefix python -X utf8 "$R/prepare_fabric_intervention.py" --role DIAG_FABRIC_OFF_CAPTURE --reason "$R/attempt_02_reason.json" --capture-plan "$R/capture_plan_02.json" --entry-cpu 02 --supervisor-cpu 02 --full-extension-shutdown
& $Conda run --no-capture-output -p $EnvPrefix python -X utf8 scripts/environments/supervise_cr12_carrier_poisson_reference.py --fabric-intervention-milestone --attempt 2
& $Conda run -p $EnvPrefix python -X utf8 "$R/reconcile_fabric_milestone.py" --check-prefix
& $Conda run -p $EnvPrefix python -X utf8 "$R/finish_documents.py"
& $Conda run -p $EnvPrefix python -X utf8 "$R/reconcile_fabric_milestone.py" --finalize
```

两个capture计划完全保留driver/CUPTI参数；02只加冻结关闭假设。实际child命令、环境增删、Kit tokens、私有配置在各attempt的command/preflight中。supervisor单独串行启动所属App，子agent仅只读/CPU。两个supervisor命令均实际返回1，不能把CPU或离线核对返回0当runtime PASS。

已运行相关文件的`python -m py_compile`；入口、监督、3个helper/contract、新测试、prepare均通过语法检查。CPU命令对应的是当次冻结源码；R下原证据采用exclusive创建，不覆盖已有输出。原测试/采集历史没有为凑数量重跑。

## 预算、文件保护和下一步

统一边界为4Apps/3600s；每次constructor180s、树900s、closing60s（包含在树预算内）、停止态120update/120s、PLAY60update/30s；初始化完成≤4、drain≤4、总started/completed各≤8，pending单列。实际两个App均在这些硬界内，目标、Lab reset、新显式simulate/fetch/render均0。55s后的强制清理是原5s关闭保留量，不是自然关闭通过。总attempt输出 **14,084,260bytes**，每次低于512MiB、累计低于1GiB，未截断原始采集。

保护核对覆盖：原37+本轮直接API/config2项安装文件、1资产、15直接历史文件、原formal/CUPTI/owned3模块、5份修改前源码快照、各次运行来源快照与CPU归属、真实user.config的hash/size/mtime、HEAD/branch/index。真实user.config仍114100bytes、SHA `9b3b72015f7e8ca7a74ad179a81329bc3f00966862dd0ce8f831831a12dea625`。入口/监督、新诊断代码/测试与任务证据属于明确本轮变更，不能称所有源码未改。

没有安装/升级/系统设置操作，没有改installed、资产、主工程默认执行配置或旧raw；没有Git add/commit/tag/push/reset/restore/clean。仅局部更新TASK_PROGRESS及REPORT_INDEX，旧FAIL/PARTIAL/退出码/历史阶段保持。离线完整性和预算检查通过不等同初始化整体验收通过。

下一项建议限定为**独立Fabric-off执行配置准入设计**：保留本轮完整物理场景和原NumPy初始化、显式区分初始化结果与App/driver helper关闭证据，先处理关闭验收与非插桩确认条件，再另审首个原目标响应。应明确未通过的full_shutdown变体不是默认推荐，并且不把本轮结果兑换原R1资格。之后还需核对USD/Fabric输出消费者、软体可视更新和Camera freshness；本轮没有这类runtime验证，也没有直接迁移生产。当前关闭边界与非插桩缺口尚在，**不自动执行下一目标、D1、CR12或学习**。

## 辅助证据对应表

| 结论/检查项 | 文件位置 | 关键字段或定位 | 用途 |
|---|---|---|---|
| 社区/版本原始依据 | [社区来源记录](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/community_compatibility_sources.json)、[本机兼容性](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/compatibility_local.json) | community、official_sources、404缺口；OS/modules | 区分作者确认、建议与本机事实 |
| 修改前与共同条件 | [baseline](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/baseline.json)、[共同条件](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/common_conditions.json) | protected、historical_sha256、rows | 直接范围冻结，不是全仓库库存 |
| 独立实现 | [合同](../../../../../../../../scripts/environments/_cr12_fabric_intervention_contract.py)、[干预](../../../../../../../../scripts/environments/_cr12_fabric_intervention.py)、[初始化适配](../../../../../../../../scripts/environments/_cr12_fabric_initialization.py) | exact角色/状态、snapshot、callback/submit | 默认隔离与零目标原生读取 |
| 入口/监督 | [入口](../../../../../../../../scripts/environments/run_cr12_carrier_poisson_reference.py)、[监督](../../../../../../../../scripts/environments/supervise_cr12_carrier_poisson_reference.py) | run_reference、launch_reference_app、fabric_completion_checks/admit_fabric_case | actual接线与条件确认拒绝 |
| 针对性CPU | [initialization01](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/cpu_fabric_initialization_01.json)、[entry01](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/cpu_fabric_entry_01.json)、[S01](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/cpu_fabric_supervisor_01.json)、[entry02](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/cpu_fabric_entry_02.json)、[S02](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/cpu_fabric_supervisor_02.json) | methods/subtests、source_sha256、错误数组 | fake/源AST范围，不替代runtime |
| 首次真实干预与失败收口 | [01 result](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/attempt_01/result.json)、[01监督](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/attempt_01/supervisor_result.json)、[01分析](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/attempt_01_analysis.json) | A–G、native实际、force request/actual exit差异 | A–F与G的分层事实 |
| 关闭变体与未完成 | [关闭来源](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/closeout_source_review.json)、[02 result](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/attempt_02/result.json)、[02监督](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/attempt_02/supervisor_result.json)、[02分析](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/attempt_02_analysis.json) | 实际False、最后卸载时间、五个124、Query600 | 新假设已运行但未解决关闭，UNKNOWN保留 |
| 原始clock及工具 | [01 journal](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/attempt_01/probe_trace.jsonl)、[02 journal](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/attempt_02/probe_trace.jsonl)、[01 CUPTI](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/attempt_01/capture/cupti_driver.jsonl)、[02 CUPTI](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/attempt_02/capture/cupti_driver.jsonl) | getter/actual/boundary/seal/STOPPED；callback_coverage_begin/end、capture_stop | 有选择、有窗口的真实记录，不是全量trace |
| 预算与保护收口 | [ledger](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/app_ledger.jsonl)、[repair journal](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/repair_journal.jsonl)、[最终核对](../../../../../../../../logs/scan_assignment/20261013_cr12_fabric_intervention/repro/final_reconciliation.json) | process_created/completed、root停止、完整性/预算/force | 2/4实际消耗、两树closed、历史不改 |
| 历史Fabric-on | [原生初始化诊断主报告](CR12_NATIVE_INITIALIZATION_DIAGNOSTICS_AND_REFERENCE_RECOVERY_REPORT.md) | 原FreeHost1、DtoH700、tensor/view/target0 | 当时LOCALIZATION_PARTIAL与2/6原样保留 |
