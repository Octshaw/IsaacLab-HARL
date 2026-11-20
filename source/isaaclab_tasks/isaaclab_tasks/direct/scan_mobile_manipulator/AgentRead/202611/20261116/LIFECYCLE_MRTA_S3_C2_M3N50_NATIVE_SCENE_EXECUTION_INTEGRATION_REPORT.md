# S3-C2 成像语义续办：原始视点与执行目标分离，代表点几何恢复通过

2026-11-16，最新续办见§14–§18。生成器原始语义已明确为**world中的虚拟Scanner look-at视点，并非Isaac Camera测量pose**。保留原数据/语义，在显式映射下由既有Camera复现其观察位置和方向；T_SC取原Runtime同一resolver，未改安装。t0/t1/t2/t3/t49经Scanner与末端两条链恢复期望Camera pose，矩阵元素误差≤4.44e-16；8项相关CPU测试通过。历史C1挂载配置及三份M2 capture mount读回已核对，均为历史证据。

`S3_C2_IMAGING_TARGET_GEOMETRY_CPU_PASS / NATIVE_WORLD_MAPPING_PENDING / AWAITING_GPT_REVIEW`。仍未确认输入world与Native Stage注册、实际布局/站位/Pair；App=0，无完整C2 Native PASS，未进入C3。以下旧结论保留其阶段时态。

---

# S3-C2 续办状态：N50 来源已重现，输入接口与三槽执行适配 CPU 通过

2026-11-16 用户补充授权后续办。最新结果见本文 §9–§13：两份 N50 用原生成器/历史参数在内存中逐行重现；新增分离任务数据、场景注册、执行 Pair 的版本化接口；原 ExecutionAdapter 接通明确 M3/N50 profile。新增5组及48项既有 CPU 检查通过，合计53项。**仍无三机 Native 场景/Camera/Collector 完整接线，Native App=0。** Camera pose 与内部 scanner pose 的选择已提交用户确认；没有默认选用映射、布置第三机器人或修改 CSV。

`S3_C2_INPUT_AND_EXECUTION_ADAPTER_CPU_PASS / NATIVE_MAPPING_PENDING / AWAITING_GPT_REVIEW`。

以下§1–§8保留此前部分收口记录及当时判断；后续事实以§9–§13为准。C1/R1–R3-C报告原文不变。

---

# S3-C2：M3/N50 原生场景接线——物理输入映射阻断，Reward 局部适配

日期：2026-11-16，Asia/Shanghai。**PARTIALLY_IMPLEMENTED / NATIVE_TASK_MAPPING_BLOCKED / AWAITING_GPT_REVIEW**。

本轮没有完成三台真实 CR12 场景和 M3/N50 Native Execution Contract。核对两份 N50 CSV、现有 proxy 场景、Shared Task Contract 和 Camera frame 链后，仍缺少可追溯的 N50→CR12 原生场景/扫描挂载/允许 Pair/站位映射。依用户任务 §7.2 停止受影响的 Native 步骤；**App 尝试 0/1，未消耗一次原生预算**。不把缺少数据改写为物理不可行，也没有生成替代视点、复制四任务或默认全部150个Pair可行。

不依赖该映射的工作已推进：原 Reward Ledger 从实际 Authority publication 绑定 M/N；新增四组 CPU 检查验证 N50 CSV 原顺序、实际 v2 1523/1520 维、原 Resolver 三路仲裁、Actual NO_CLAIM=50 和单份 Team Reward。物理报告、机器人姿态及可行性是明确标识的 CPU fixture，不是 Native 证据。当前不足以报告 `S3_C2_M3N50_NATIVE_CONTRACT_CPU_PASS` 或 `S3_C2_M3N50_NATIVE_EXECUTION_PREFIX_PASS`。

## 1. 起点、依据与修改范围

工作区 `E:\Project\IsaacLab_HARL`，branch `main`，HEAD `c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`。开始时 index 空，14个 tracked dirty、19个 untracked 文件，包含 R1–R3-C/C1 实现、测试、报告和两个导航。本轮 baseline 在任何修改前保存于 `logs/scan_assignment/20261116_s3_c2_cpu/baseline.json`，记录全部原 dirty/untracked 文件及原 Reward 源码的 SHA256。未进行 Git 写操作。

依据：[AGENTS](../../AGENTS.md)、[M3/N50审计](LIFECYCLE_MRTA_S3_M3N50_NATIVE_SCALE_READINESS_AUDIT.md)、[C0任务合同设计](LIFECYCLE_MRTA_S3_C0_FIXED_SCALE_AND_NATIVE_TASK_CONTRACT_DESIGN.md)、[v0.3容量修订](LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md)、[C1实现报告](LIFECYCLE_MRTA_S3_C1_NATIVE_HORIZON_LAST_SLOT_IMPLEMENTATION_REPORT.md)，并核对当前源码。旧报告正文不变，旧审计中的 Horizon 缺陷由 C1 修复，不再作为当前未修复事实。

路径缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/`，`S=scripts/environments/`，`Q=source/isaaclab_tasks/test/`。

| 本轮文件 | 实际变更 |
| --- | --- |
| [assignment_cr12_learning_contract.py](../../../assignment_cr12_learning_contract.py) | 原 ledger 适配 E1 实际 M/N；原公式/Authority来源/去重/时钟不变 |
| [test_cr12_m3n50_reward_contract.py](../../../../../../test/test_cr12_m3n50_reward_contract.py) | 四组 CPU 合同检查；无 App、Native Camera 或 HAPPO 更新 |
| 本报告 | 一个自足的部分完成交接 |
| `AgentRead/TASK_PROGRESS.md`、`REPORT_INDEX.md` | 仅前插本轮状态/报告链接，保留历史后缀 |

没有改动 scene、scenario、Native Runtime、Controller、Camera、CSV、模型、Checkpoint、R1–R3-C 数学及 C1 实现。没有安装或修改外部包。

## 2. 当前真实源码差异：M2/N4 → M3/N50

| 模块/接口 | 当前事实与类别 | 最小剩余工作 |
| --- | --- | --- |
| `T/assignment_event_profile_runtime_domain.py`、`assignment_lifecycle_transaction_runtime.py` | 实际 domain/state 按 E/M/N 建立；通用核可复用 | 从选定实际场景传入 M3/N50，保持原 Authority |
| `T/assignment_event_proposal_adapter.py` | 按实际 N 解码 NO_CLAIM，候选按原 cost/robot-ID 仲裁；CPU三路冲突已验证 | 原算法直接复用，不把 proposal 当 effective |
| `T/assignment_event_profile_schema_contract_v2.py`、`assignment_event_policy_evidence.py` | 实际 actor=1523、critic=1520、action=51；CPU已核对 | Native physical problem 提供全部实际行，不能以容量padding替代 |
| `T/viewpoint_csv.py` | 已按文件顺序解析合法 ID/frame/units/quaternion；两份N50均可加载 | 缺少的不是 CSV parser，而是下面的原生映射 |
| `S/_cr12_shared_task_scenario.py` | `__post_init__` 固定 E1/M2/N4、4个goal hash、5合法Pair；生产入口阻断 | 在旧格式身份之外提供实际场景输入，不能只改scale或放宽hash |
| `S/_cr12_multi_robot_fixture.py` | 虽名fixture，`paths`/`assignment_problem` 被生产场景和桥接调用；robot0/1、4任务、两份样本是生产阻断 | 由明确场景驱动有序资源、目标、Pair；不能按文件名归为纯测试限制 |
| `S/_cr12_multi_robot_scene.py` | author两台，topology计数16/14/23；cross geometry及candidate混合检查只看两台 | author三台独立实例并检查所有机器人对，保留已有几何判据 |
| `S/_cr12_multi_robot_native.py` | `TeamNative`要求2个context/view/hook，peer=`1-r`；同步份额和alias检查为两台 | 三套独立child view/控制目标和所有peer，不能仅扩列表长度 |
| `S/_cr12_multi_robot_runtime.py` | Slot/Setter/Camera/Carrier创建循环0/1；生产阻断 | 三个实际Slot与原唯一physics owner接线 |
| `S/_cr12_multi_robot_camera.py`、`_cr12_camera_capture.py` | CameraTeam要求owners={0,1}，prepare与OFF机会账本为两台；每owner原FSM可复用 | 三个资源与request/custody/freshness/receipt关联，核查capture下游scenario身份 |
| `T/assignment_cr12_execution_adapter.py` | profile仅M1N2/M2N4/M2N1/M1N1，idle/NO_CLAIM有M==2分支 | 增加明确实际规模合同及第三slot，保留原C/R与C1末槽语义 |
| `S/_cr12_multi_robot_bridge.py` | 固定domain2/4、NO_CLAIM4、completion_count==4、两robot boundary/receipt | 同一实际场景驱动M/N，C1完整提交后停止顺序不得回退 |
| `T/assignment_cr12_learning_contract.py` | 原shape `[1,2,1]`、`[1,4]`、completion `[1,2,4]`及owner<2阻断；本轮已改 | 仍需由真实M3N50桥接调用；单独ledger通过不等于整链通过 |
| `S/_cr12_shared_learning.py`、`T/assignment_cr12_rollout_seal.py` | Shared专用模型/143维buffer/journal仍固定M2N4；通用Collector可复用 | C2非学习Actual Collector接线未完成；C3 bounded固定K独立推进 |
| 旧Demo配置/评估归约/监督器 | 4任务完成与演示窗口是原Demo评价合同；非通用Authority限制 | 保留原verdict，不借修改旧评价掩盖新规模故障 |
| `Q/`中的M2 fixture与纯诊断字段 | 测试边界和历史scope分别保留 | 不把全部“2/4”改成通用框架；维度4的quaternion/生命周期枚举不属于N4 |

## 3. 三机器人与 Camera 资源现状

本轮没有修复完成三机器人场景，也未创建 Stage。以下前两行是**源码路径合同**；第三行仅为后续应采用的有序身份，尚未被原 `fixture.paths` 接受。它们均不是本轮实际 Native readback。

| Slot / Robot ID | Robot / Articulation Prim | Carrier / Controller | 本轮状态 |
| --- | --- | --- | --- |
| 0 / r0 | `/World/CR12_0` / `/World/CR12_0/agv` | `/World/CR12_0Carrier`；原Slot0与setter hook0 | 原M2实现保留；无本轮Native |
| 1 / r1 | `/World/CR12_1` / `/World/CR12_1/agv` | `/World/CR12_1Carrier`；原Slot1与setter hook1 | 原M2实现保留；无本轮Native |
| 2 / r2 | 尚未接入；预期独立namespace不能当实际Prim | 未创建Articulation/Slot2/Controller binding；独立起点未配置 | NOT_IMPLEMENTED |

| Slot | Camera Prim / Parent | Product name | Extrinsic与证据 |
| --- | --- | --- | --- |
| 0 | `/World/CR12_0/link_6/SingleViewCamera` / `link_6` | `CR12_R0_Capture` | 原`resolve_scenario_mount`选择T_ES、T_SC及WORLD→USD轴；本轮未初始化/采集 |
| 1 | `/World/CR12_1/link_6/SingleViewCamera` / `link_6` | `CR12_R1_Capture` | 同一选择机制但独立owner；本轮未初始化/采集 |
| 2 | 未创建 | 未创建 | N50所选scanner/mount注册未确定；无RGBA、freshness、OFF/release或receipt证据 |

Camera已有frame转换不是UNKNOWN；未知的是**选定N50 scanner定义与CR12具体挂载/目标对象的对应关系**。没有调整内参、RTX representation、IK阈值、运动速度、物理配置或停止条件。

## 4. N50 数据及阻断依据

| 外部输入 | 当前核对结果 | 原生映射缺口 |
| --- | --- | --- |
| [synthetic_smoke_n50.csv](../../../configs/viewpoints/synthetic_smoke_n50.csv) | 原loader接受全部50行、ID0..49、原顺序；world scanner pose、m、WXYZ、+X前/+Z上 | `algorithm_proxy_bbox.yaml`关联debug marker/proxy bbox，并非Shared CR12允许Pair/站位/Camera任务包 |
| [component_mesh_jittered_n50.csv](../../../configs/viewpoints/component_mesh_jittered_n50.csv) | 同一合法格式和ID顺序 | `algorithm_proxy_component_mesh.yaml`确实给出OBJ、mm→m、base-center placement；生成配置为proxy_surface_radial。但仍无CR12三机允许Pair与站位、selected mount注册及Shared加载接线 |

两份CSV的SHA256及当前检查保存在本轮 `verification.json`。本轮没有选择其中一份作为已确认正式原生taskset。CPU测试使用第一份pose检查数据和投影，不意味着这些pose已获CR12执行映射。

已经检查现有 Shared Task Contract：只含原4个WORLD目标/5合法Pair/起点/挂载选择，无法把其task0..3或彩色靶面复制映射到50行。组件OBJ的存在和proxy placement也不能证明原Native Stage加载了该对象。本轮未运行视点生成器，未做随机pose、转向或任意单位缩放。

继续所需最小输入：指定N50来源；对应对象/场景放置；scanner与既有CR12 mount的明确注册；完整允许Pair集合及站位/可追溯provider。第三机器人独立起点可以按本轮授权基于现有空间最小设计，但起点设计不能补齐这些任务映射。本轮已提出输入澄清；截至收口未收到新的映射。

停止Native的依据是用户§7.2“如果仍无法明确映射，如实报告阻碍并停止对应Native步骤”，不是新建物理准入门槛，也不因C1的STOP_UNCONFIRMED停止。

## 5. Reward 与 Actual CPU 接口的局部实现

原 `Cr12TeamRewardLedgerV1` 在首次合法admission从其 retained domain publication绑定实际M/N。构造仍可发生于首次reset之前；domain identity保持opaque identity，不能把它当带dimension的配置对象。之后publication/result/completion signal必须保持同一实际维度与原identity/generation。

`validate_cr12_team_rewards_v1` 新增可选 `num_robots`，默认2保持旧调用；receipt按其真实Authority result的M广播 `[1,M,1]`，验证所有robot reward相等。账本每完整D12仍只追加**一份**receipt，Team Reward仍为 `ΔAuthorityComplete - .004 * .1`。没有按M复制三份账本/将完成量除以N/改变reward version、时间基准、capacity或优化逻辑。

CPU真实调用原Authority/Resolver（物理输入合成）：

- raw `[49,49,49]`，该task三机器人cost为900/800/700，只有r2取得有效ownership；高cost没有制造failed-pair。
- raw `[50,50,49]`保留r2 Continue，r0/r1 NO_CLAIM；raw300被拒绝且publication/receipt数量不变。没有task50。
- 独立测试先Claim `[0,24,49]`，后由合成physical report提交三owner completion；真实Authority出具 `(0,0),(24,1),(49,2)` 三个完成事实，同一D12只追加一份 reward=2.9996 的receipt。重复消费拒绝。随后idle D12 reward=-.0004，未重复奖励旧完成。
- 原CSV行保持对应task t，原v2按scene spacing归一化位置/成本；全部50个task与3×50的feasibility/cost按同序投影，actual actor1523/critic1520，mask `[1,3,51]`。CPU fixture feasibility不是原生可行性判定。

**边界：M3/N50 Actual Canonical Collector 的 Native 提交接线尚未完成**。本轮验证了v2 observation和reward账本，没有把这些测试描述成完整Collector提交或bounded learned policy。Claim/Continue/Complete的CPU证据也不替代CR12 Camera Receipt/C/R执行适配证据。

## 6. CPU 验证与 M2/N4、C1 回归

固定解释器已核实为 `C:\isaacenvs\isaac45_harl\python.exe`，cwd为仓库根。命令：

```powershell
& D:\miniconda3\Scripts\conda.exe run -p C:\isaacenvs\isaac45_harl python -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_m3n50_reward_contract.py -v
& D:\miniconda3\Scripts\conda.exe run -p C:\isaacenvs\isaac45_harl python -B -c 'import sys,unittest; sys.path.insert(0,"source/isaaclab_tasks/test"); suite=unittest.defaultTestLoader.loadTestsFromNames(["test_cr12_learning_contract", "test_cr12_horizon_last_slot", "test_cr12_multi_robot_bridge"]); result=unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(not result.wasSuccessful())'
```

四组新检查通过（0.106s测试体，进程exit0）。首次开发检查发现opaque domain identity无dimension字段，已改为从实际publication首次绑定；随后修正测试对原failed-pair字段名及v2 spacing归一化的错误预期。未放宽生产判据。

35项回归通过（51.648s测试体，进程exit0）：17项原Reward合同、6项C1 Horizon、12项M2桥接。覆盖C1首次/末次D12、零DVM、原Runtime在Canonical提交后关闭、SUCCESS reset路径、K与H区分、错误terminal来源拒绝；原M2的C/R、Camera receipt与terminal链保持CPU兼容。测试日志为 `logs/scan_assignment/20261116_s3_c2_cpu/c2_cpu.log`、`regression.log`。不进行完整四任务Native重跑，不把历史C1 Native结果计入本轮。

| 用户CPU目标 | 本轮证据覆盖 |
| --- | --- |
| T1、T5、T6、T7、T8、T9 | actual CPU domain/CSV/order/schema/原resolver部分通过；真实scene/task target mapping未通过 |
| T2、T3、T4 | 三套Native资源/第三Controller/三Camera尚未接线，NOT_VERIFIED |
| T10 | M3N50每D12一份Authority reward通过；Native Collector未接通 |
| T11 | CPU Claim/Continue/Complete/receipt通过；M3原ExecutionAdapter及Camera/Release整链未验证 |
| T12、T13 | 原M2/C1定向回归，不外推M3N50 Horizon执行 |
| T14 | CSV重排、容量动作300、错误reward广播/不一致值拒绝；第三Camera/task target错绑尚未验证 |

## 7. Native 与最终分类

| 项目 | 本轮状态 |
| --- | --- |
| STATIC_RESOURCE_CONTRACT_PASS / CPU_M3N50_CONTRACT_PASS | **未达到**，三机资源及N50物理映射尚缺 |
| NATIVE_M3N50_SCENE_INITIALIZED | NOT_EXECUTED；没有本轮Stage/实际M/N读回 |
| NATIVE_M3N50_D12_PREFIX_PASS | NOT_EXECUTED；实际D12/Proposal/Effective/Collector均无本轮Native证据 |
| NATIVE_CAMERA_CAPTURE_PASS | NOT_EXECUTED；初始化、Capture、RGBA、freshness均未观测 |
| Task Complete / Camera Receipt | 无本轮Native完成；CPU三个完成明确为合成物理报告所触发 |
| FULL_TASK_COMPLETION_NOT_VERIFIED | 成立；没有50任务完成结果 |
| BOUNDED_NATIVE_TRAINING_NOT_EXECUTED | 成立；无训练/更新/固定K多Episode |
| Cleanup / target exit / supervisor exit / overall verdict | NOT_EXECUTED，不伪造exit0或PREFIX_ONLY |
| Physical Stop | NOT_OBSERVED；没有本轮运行；C1旧状态不改写 |
| C2专项Native Verifier | 未创建/运行；没有Native输入可供验证 |

最终只报告 **S3_C2_PARTIAL_REWARD_CPU_PASS / NATIVE_TASK_MAPPING_BLOCKED / AWAITING_GPT_REVIEW**。没有完整三机器人资源合同PASS，没有M3N50原生执行PASS，也没有FORMAL_TRAINING_READY。

## 8. 收口与下一步

修改的两个Python文件语法检查通过；`git diff --check`通过。本轮开始已有的31个非导航文件SHA256不变；两个导航旧内容以字节一致后缀保留。branch/HEAD不变，index仍空。结束状态为15个tracked dirty、21个untracked；本轮新增差异仅一个生产模块、一个测试、一个报告和两个导航前缀。详细检查与CSV hash保存在 `logs/scan_assignment/20261116_s3_c2_cpu/verification.json`；该目录按既有规则ignored，不作为fresh clone运行测试的依赖。

先补齐§4指定的数据映射，再沿§2现有接口完成场景→Native views/Slot/Camera→execution adapter→bridge→actual reward/Collector的最小接线，保留M2入口并完成资源身份CPU检查，然后才使用授权的单次Native预算。不能把本轮局部CPU通过作为启动依据。

C3仍保留bounded action codec/actor采样、固定K收集与多Episode/reset、真实优化与checkpoint连续性接线；本轮没有进入C3，也没有替换R1–R3-C模型、GAE或优化数学。当前停在可审阅的局部适配及明确输入依赖，等待GPT独立审查与用户后续指示。

---

## 9. 续办：数据目录、生成来源与当前模型核对

用户澄清：N50为此前仿真中临时生成的视点，不是真实设备测量；尚未选定正式文件。授权追溯、统一接口设计和不依赖具体映射的CPU适配，合法物理映射明确前不得启动Native，新增实际布局/改目标/无依据的关键选择须先说明。

续办开始HEAD/branch不变、index空；15个tracked dirty、21个untracked。续办起点另存 `logs/scan_assignment/20261116_s3_c2_input_followup/baseline.json`，不覆盖前轮证据。

目录共6个CSV：本次N50候选恰好两份；另有 `synthetic_smoke_n100.csv`、`synthetic_smoke_n200.csv`、`real_component_bbox_sample.csv`（24行）、`sample_bbox_fixed6_qwxyz_world.csv`（6行），不裁切或复制这些文件凑N50。

| 项目 | synthetic_smoke_n50 | component_mesh_jittered_n50 |
| --- | --- | --- |
| 格式 | 两者同为原`scanner_pose_world_quat_wxyz_v1`；15列、ID0..49、文件原顺序、位置米制、WXYZ、+X前/+Z上 | 同左 |
| pose含义 | scanner frame在该数据world中的位姿，不是表面点、关节角或未经声明的USD Camera pose | 同左 |
| 空间范围m | x[-3.8,3.8]、y[-1.8,1.8]、z[.75,1.55] | x[-3.918344653,3.904069953]、y[-1.915614742,1.848358085]、z[.6594803739,1.687501036] |
| 唯一位置/姿态 | 50个唯一位置，4种旋转 | 50个唯一位置，**也是4种旋转** |
| 生成入口 | `S/generate_synthetic_viewpoints.py` | `S/generate_mesh_viewpoint_csv.py` |
| 参数 | N50+CLI默认：bbox x±3/y±1，离表面.8m，z .75..1.55 | 原`generate_component_mesh_jittered_viewpoints.yaml`及生成JSON：seed7、distance.8±.12、surface_jitter.08、normal_jitter_deg6、min_spacing.05、z .65..1.70 |
| 生成分支 | bbox四侧规则网格，各侧连续写入；side count13/13/12/12 | `proxy_surface_radial` + `proxy_side_balanced`，侧面交替写入；side count13/13/12/12 |
| 与模型关系 | 不读取OBJ，接口smoke的默认bbox周边点；不能称由真实mesh计算 | 读取OBJ采样点，经过jitter后由proxy侧面放置/截取；不是逐三角面法向扫描或已证无遮挡视点 |
| 本轮追溯 | 原生成器用默认参数内存复算，全部50行字典与当前CSV完全相等 | 原生成器+现存生成JSON+当前OBJ内存复算，全部50行字典与当前CSV完全相等，generation_stats也完全一致 |

共同最大四元数norm误差约1.90e-11，在原CSV/CR12既有容差内。6DoF接口可以表达任意合法位姿，但这两份数据实际只覆盖4种朝向，不能按“50个不同6DoF方向”解释。

component分支的关键细节：代码先采样面/扰动，但 `proxy_side_balanced` 随后以proxy侧面法向重算direction；日志样本t0的camera候选位置为 `[3.801784576,-.3722580662,1.360562663]`，look target为proxy侧面 `[3,-.37225806617853807,1.3605626627239955]`。所以参数存在normal_jitter_deg=6不代表最终CSV含50种扰动orientation。

找回的历史JSON：`results/assignment_diagnostics/component_mesh_jittered_n50_generation.json`，SHA256 `cc3b8b63cf47bb0a2c0282716ad49c434168cb1963d55a98bc6afcd3fe741d40`。其记录并经当前OBJ重新核对：

- 模型 `T/Model/aircraft_skin_with_frame.obj`，当前SHA256 `9e779f2cfddbb2e9a60691217d2abb7bb780ecb2f5661c666397c55bf6119dc7`；26959 vertices / 60664 faces。
- 原单位mm，scale `[.001,.001,.001]`，orientation `[1,0,0,0]`；base-center平移 `[-1.709499729155,-.830778200625,-3.08981591797]`m。
- world bounds为 `[-1.800000026705,-.842999997615,0]` 到 `[1.800000026705,.842999997615,2.36496630859]`m；当前bounds/自动平移与历史日志一致。
- 生成器使用的proxy center `[0,0,1]`、half extents `[3,1,1]` **不是上述OBJ真实bbox**。离proxy边界.8m不等于离实际mesh表面.8m，也不自动满足原Camera工作距离。
- 213次采样，162次z拒绝，1次spacing拒绝，最终50项，与原日志一致。这是原生成过程重现，未研究或修改生成算法。

历史实验关系亦已核对：[20260622多N smoke报告](../../202606/20260622/SIMULATION_READINESS_MULTI_N_SMOKE_REPORT.md)记录synthetic N50在proxy wrapper的M2/M3/M4接口测试；[20260628 Phase8报告](../../202606/20260628/PHASE8_REAL_COMPONENT_PROXY_BASELINE_VALIDATION_REPORT.md)明确component N50/M3为proxy验证数据、非最终benchmark。它们不是Shared CR12 articulation/Camera的历史PASS。没有为追溯而重跑历史仿真。

离线证据：`logs/scan_assignment/20261116_s3_c2_input_followup/source_audit.json`及其 `audit_sources.py`。脚本只在内存复算，未调用生成器main或write_csv；输入CSV、OBJ、历史生成JSON及配置未写入。JSON逐行相等是数据重现证据，不是当时命令进程的独立审计。

## 10. 原生兼容性与可审阅的候选映射

可直接复用：原CSV parser、m/WXYZ约定、有序task ID、`pc.pose_from_wxyz`、T_ES、`ee_from_scanner`、既有Camera T_SC及WORLD→USD轴转换、原station controller/IK/Camera判据、Authority/Resolver。OBJ导入的mm→m只作用于模型顶点；CSV已是m，不能再乘.001。

当前M2/N4 staggered合同使用 `central_camera_obj_nominal_v1`，T_ES为绕Z+135°（scanner相对link_6）；Camera T_SC为绕Z−90°，平移 `[0,-.29635580444,.2455]`m。因此 `T_WC=T_WS*T_SC`，Camera与内部scanner既不同原点，也不同观察方向。

| 解释 | 对目标的影响 | 状态 |
| --- | --- | --- |
| CSV表示既有内部scanner S的pose | `T_WS=T_WCSV`；Camera仍旋转−90°并有平移，原CSV +X look-at不再等于Camera forward | 可表达，但不能假定实现原扫描观察目的 |
| CSV表示实际成像视点V，V与Camera world-style frame C对应 | `T_WS=T_WCSV*inverse(T_SC)`；随后原mount得到`T_WC=T_WCSV`，保留CSV成像位姿，改变的是派生执行scanner目标 | **建议方案，已提交用户确认；未选作实际配置** |

这不是修改Camera挂载或内参；也不等于找到真实手眼标定。若用户未来输入的scanner frame有其他设备原点/轴关系，必须提供相应T_VS，不以这个仿真示例替代真实标定。

测试数据建议：**优先以component_mesh_jittered_n50作为C2原生候选，synthetic_smoke_n50继续作输入/规模回归**。依据是前者已有可逐行重现的模型及placement来源，而非文件名含mesh。正式选用仍待上述pose语义与实际场景设计确认。两份均已合法用于CPU输入检查，不将候选推荐写成正式Native批准。

尚缺的具体内容：

1. 将该OBJ及历史placement实际加载到CR12 Stage的选择、对象Prim和渲染/碰撞角色。旧M2场景只有机器人/ground/演示靶面，不能把proxy场景中的模型存在当作此Stage已加载。
2. CSV source world与Native world的注册选择；保留历史placement并令两world重合是可审阅方案，尚未实施。不能只移动模型或只移动任务。
3. 选择上表Camera/scanner解释，确认保留既有mount的转换。
4. 三机器人初始布局、每个允许Pair的AGV link站位和静态允许依据。当前CSV及生成日志没有这些数据；不能按最近距离或高cost推定可行/失败。几何或IK检查也不凭空产生已确认的站位规划合同。

本轮没有新增实际布局、改写任务目标或生成50个替代pose；未建立三机Native资源。以上依赖不妨碍下面的接口和execution adapter CPU工作。

## 11. 统一版本化6DoF输入接口

新增 [_cr12_scan_task_input.py](../../../../../../../../scripts/environments/_cr12_scan_task_input.py)，纯CPU解析/矩阵转换，不启动Isaac，不创建第二套Runtime。分三个独立输入，目标数据不绑定某份N50、机器人数量、mesh路径或训练容量：

| 输入 | 版本与字段 | 责任边界 |
| --- | --- | --- |
| Taskset | `scan_viewpoint_taskset_v1`；`conventions`、`reference_frame`、`scanner_frame`、有序`tasks[{task_id,pose}]` | pose=`[x,y,z,qw,qx,qy,qz]`，位置m，+X前/+Z上，列向量T_FS；source world/frame名称明确但不暗含Native注册 |
| Registration | `cr12_scan_frame_registration_v1`；`taskset_sha256`、源frame身份、scene/native-world/native-scanner/mount引用、`registration_source`、`T_WF`、`T_VS` | 只负责已提供的frame注册；不默认identity/缩放/look-at，使用原刚体/四元数校验 |
| Execution map | `cr12_scan_execution_map_v1`；taskset/scene身份、`ordered_robot_ids`、`feasibility_source`、`pair_semantics=complete_allowed_set`、`pairs` | 每pair含内部robot/task ID、WORLD/AGV-link station_xyzyaw和station_source；不存Authority owner、failed-pair或完成状态 |

统一转换为 `T_WS = T_WF * T_FV * T_VS`。F为输入reference frame，V为输入scanner，W/S为选定Native world/内部scanner；Camera仍由原mount附加T_SC。不存在默认从surface point生成朝向、将输入姿态解释为关节角或重新选取观察目标。

原CSV v1不改列、不改内容：`load_taskset_csv(path, reference_frame=..., scanner_frame=...)` 通过原loader读取，再附上可追溯的源frame名称。未来真实数据可由用户转换成此JSON版本；`load_taskset_json`接受任意N的合法有序pose。`document()`生成其规范JSON结构，原始文件SHA和规范taskset SHA分别记录；规范SHA不包含机器绝对路径，但包含frame定义和pose顺序，不静默重排或合并任务。

示意用法（名称只说明数据源，不宣称已注册到Native）：

```python
taskset = load_taskset_csv(path,
    reference_frame="component-generation-world",
    scanner_frame="csv-scanner")
document = taskset.document()       # versioned JSON-compatible task data
actual_no_claim = taskset.no_claim # N_actual, for N50 equals 50
# After separately supplying a supported registration and execution mapping:
compiled = compile_execution_inputs(taskset, registration, execution)
```

`compile_execution_inputs`产生有序world_goals、实际M×N static mask、pair station表及三种输入摘要。只有显式声明完整允许集合时，缺省pair才派生static false；不把缺少mapping转成false或failed-pair。不要求150个pair全部可行，不要求每task至少一个pair或新增最低完成数。验证仅作用于读取/编译用户提供的数据，不新增物理运行成功门槛。

编译输出标记 `SUPPLIED_MAPPING_COMPILED_NOT_NATIVE_VERIFIED`，**尚未接入SharedTaskScenario构造与Native入口**。因此“接口可解析”与“具体N50已具备原生执行合同”保持分离。

## 12. 原 ExecutionAdapter 的三槽适配与CPU验证

本次新增/修改：

| 文件 | 变更 |
| --- | --- |
| `S/_cr12_scan_task_input.py` | 上述版本化输入与显式映射编译 |
| `T/assignment_cr12_execution_adapter.py` | 明确增加`shared_m3n50=(1,3,50)`；多机器人idle/NO_CLAIM从M==2适配为M>1；旧single行为和其他profile不变 |
| `Q/test_cr12_dual_execution_adapter.py` | 原DualFakeHost可注入problem/scale/profile，默认仍原M2N4；复用同一CPU facade/adapter/physical custody fixture |
| [test_cr12_scan_task_input.py](../../../../../../test/test_cr12_scan_task_input.py) | 新5组CPU测试，明确标注合成物理/Camera证据 |
| 本报告和两导航 | 追加续办结果，保留前轮记录 |

三槽测试通过原facade→Resolver→真实Authority birth→原ExecutionAdapter→typed execution report→Authority→delivery ACK/retire，非绕过adapter手工拼完成数组。r0/t0 Complete、r1/t24 Release、r2/t49 Continue共用真实Authority transition；三个goal/capture ID独立。随后r0/r1新Claim时r2保持原binding，再完成r2/t49；每D12仅一个原Reward receipt。Release不生成failed-pair，r2闲置合法，错用r0 capture ID被拒绝。这里的custody/RGBA由已有CPU fixture生成，**不构成Native Camera Capture PASS**。

输入测试覆盖：两份50行CSV↔JSON保持全部pose和语义身份；重排/非法ID/缺失registration拒绝；非交换旋转与平移的组合顺序；输出拷贝不污染原输入；原M2四goal往返保持；稀疏3×50 mask/站位按相同r,t索引；错误task/robot/scene和重复pair拒绝。没有新schema改变观测维度或HAPPO网络。

最终定向命令（仓库根、固定Conda解释器）：

```powershell
& D:\miniconda3\Scripts\conda.exe run -p C:\isaacenvs\isaac45_harl python -B -c 'import sys,unittest; sys.path.insert(0,"source/isaaclab_tasks/test"); suite=unittest.defaultTestLoader.loadTestsFromNames(["test_cr12_scan_task_input", "test_cr12_dual_execution_adapter", "test_cr12_learning_contract", "test_cr12_m3n50_reward_contract", "test_cr12_horizon_last_slot"]); result=unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(not result.wasSuccessful())'
```

**53项PASS，21.525s测试体，exit0**：新5组、原21项dual adapter、17项Reward、前轮4项M3N50、6项C1 Horizon。第一次新测试的异常类型预期未包含原`PoseCheckError`，已修正测试；生产转换仍保留原拒绝行为/容差。证据 `logs/scan_assignment/20261116_s3_c2_input_followup/cpu_regression.log`。没有training update、package修改或Native进程。

## 13. 续办收口及剩余步骤

当前有证据的结论：**N50生成来源逐行重现、统一输入与显式转换CPU通过、原M3/N50 ExecutionAdapter和Reward的CPU Claim/Continue/C/R/receipt通过、M2/C1相关回归通过**。完整三机资源合同、实际Controller、Camera、Native Collector、D12 prefix仍未验证；不报告`S3_C2_M3N50_NATIVE_CONTRACT_CPU_PASS`或Native PASS。

新增4个Python文件/修改文件的语法检查、报告链接、Git whitespace/index与历史保护在 `logs/scan_assignment/20261116_s3_c2_input_followup/verification.json` 记录。原R1–R3-C/C1成果保留；本次只在已dirty的execution adapter上增加明确scale分支；旧C2报告正文以历史块保留，两个导航仅前插。未Git add/commit或其他Git写操作。

后续顺序：先确认§10的Camera/scanner语义与候选taskset；提出并审阅模型Stage放置/碰撞角色、三机器人布局及站位/静态Pair来源；再把独立输入接入现有Shared场景/Native资源/Camera/bridge/Actual Collector，完成相应CPU检查；合法映射明确后才可考虑尚未使用的单次Native预算。不会因用户选择一个CSV就自动视为全部映射齐备。C3连续训练仍未进入。

---

## 14. 成像语义续办：原生成代码到底表示什么

用户明确优先component候选，并选择“尽量保持原始成像位置和观察方向”的原则；要求先核对原始语义、frame、既有挂载，再做接口与代表点CPU验证，不代表全部50项已可执行。本次只修改原输入模块、对应测试、同一报告及导航；续办起点仍为原HEAD、index空，16个tracked dirty/23个untracked，baseline保存于 `logs/scan_assignment/20261116_s3_c2_imaging_geometry/baseline.json`。

直接源码证据：

- `S/generate_mesh_viewpoint_csv.py::_append_viewpoint_row` 把position与 `_look_at_quat_wxyz(position,target)` 的返回值写入CSV，并沿用 `VIEWPOINT_CSV_CONVENTIONS`。
- `T/viewpoint_csv.py` 明确 `pose_type=scanner_pose_in_world`、`viewpoint_quaternion_meaning=scanner_frame_orientation_in_world`。不能把CSV宣称为历史Camera actual pose。
- `_look_at_quat_wxyz` 用 `normalize(target-position)` 构造旋转矩阵第1列（+X forward），把world +Z投影到垂直forward的平面构造up，再形成右手y/z轴；最终输出WXYZ。这是虚拟扫描观察坐标系V的pose T_FV，**确实编码观察位置/方向**，但没有Camera实例、测量光心或标定身份。
- 当前数据的四侧水平观察方向来自proxy_side_balanced；其source world F已经包含历史OBJ scale/rotation/translation。CSV不是OBJ局部顶点，不应再次施加OBJ导入变换。

据此保留原语义：**original virtual Scanner viewpoint → 显式期望Camera观察位姿 → 派生CR12内部Scanner/末端执行目标**。不回写CSV，不修改其pose_type，不把虚拟look-at称为已标定Camera pose。用户批准的是保持观察意图；该映射不自动证明原生成器的proxy look target等于真实mesh可见表面。

## 15. World、Scanner、末端与Camera关系

定义F=数据生成world，V=外部虚拟扫描观察frame，W=Native Stage world，S=CR12内部scanner，E=link_6，C=Camera world-style axes。

```text
T_WC_desired = T_WF × T_FV × T_VC
T_WS_exec   = T_WC_desired × inverse(T_SC)
T_WE_exec   = T_WS_exec × inverse(T_ES)
T_EC        = T_ES × T_SC
T_WE_exec × T_EC = T_WS_exec × T_SC = T_WC_desired
```

T_VC表达外部观察frame与期望Camera frame的语义对应。当前原则的CPU示例显式取T_VC=I，让Camera复现虚拟Scanner观察位姿；这不是声称历史CSV已经由Camera测量。未来真实设备若有其他参考原点/轴，应提供对应转换或先转换到统一米制WXYZ/+X前/+Z上接口，不能沿用虚拟数据的假设代替标定。

**T_WF尚未确认为identity。** 历史OBJ生成world的placement已由§9精确追溯；但现有Shared Native场景定义未接入该航空构件，本轮也没有新的Stage读回。若以后按历史变换加载对象且保持world注册，可明确选T_WF=I；若整体场景再刚体变换，应一致变换对象和目标。模型本身mm→m不等于CSV再缩放。本次CPU分别用显式identity假设及非identity的测试变换验证矩阵顺序，不把测试变换保存为实际场景配置。

实际复用入口与原 `MultiRobotRuntime.prepare_camera` 相同：`resolve_scenario_mount(DEFAULT_URDF, scenario)`，scenario取现有staggered合同。该resolver先读取CR12 derived URDF的scanner visual origin及scanner OBJ，然后选既有 `central_camera_obj_nominal_v1`；保持RTX表示、镜头、尺寸及近远裁剪不变。

| 变换 | 现有定义 |
| --- | --- |
| T_ES | 绕Z+135°，零平移；`_cr12_pose_control.T_ES`，并经resolver与URDF visual origin校验 |
| T_SC | 绕Z−90°，平移`[0,-.29635580444,.2455]`m；来自既有中央Camera挂载选择 |
| T_EC | 上述两者相乘；平移约`[.20955519896351835,.20955519896351832,.2455]`m、绕Z+45° |
| Camera world-style → USD | 原`usd_camera_transform`右乘既有轴矩阵；world-style +X forward/+Z up对应USD −Z forward/+Y up |

原运行安装路径把 `usd_camera_transform(T_EC)` author到 `link_6/SingleViewCamera`；原读回用 `Camera.get_world_pose(camera_axes='world')` 对照 `actual_link6_world*T_EC`。本轮没有更改任何mount常量或实际Camera prim。

历史与当前的证据边界：

- C1单次Native的 `probe_trace.jsonl` 中 `m2_camera_prepared`（journal_sequence=13）完整序列化配置与本次resolver输出完全相等；Python tuple/list序列化差异已归一为JSON比较，没有数值容差放宽。
- 20261114 staggered Native的三份既存capture metadata（r0/t1、r1/t2、r1/t3）均记录local mount PASS和world pose PASS。用本次T_EC重算的期望矩阵与历史期望矩阵一致；原位置误差约1.23e-6、3.08e-7、8.33e-7m，原角误差约8.24e-7、2.91e-7、8.14e-7rad。
- 以上是**旧M2 Native已使用该挂载的证据**，不是本轮M3 readback，也不是精确曝光时刻或实体设备手眼标定。旧metadata明确receive-time cached state。证据路径/hash及原判定保存在本次 `geometry_evidence.json`，未改原记录或重跑旧实验。

## 16. 保留原始成像意图的接口实现

在原 [_cr12_scan_task_input.py](../../../../../../../../scripts/environments/_cr12_scan_task_input.py) 上增加三个入口/版本，旧CSV、taskset v1及显式Pair compiler均保持：

| 接口 | 保存/派生内容 |
| --- | --- |
| `cr12_imaging_frame_registration_v1` | 原taskset/frame身份、`source_pose_semantics`、`target_semantics=camera_world_axes_pose`、T_WF、T_VC及注册来源；不接受调用方自填T_SC/T_ES/T_EC |
| `derive_imaging_execution_targets(..., scenario=...)` | 从同一Runtime resolver获取mount，反求Scanner与EE；不求IK、不推断可达性、不创建Stage |
| `cr12_imaging_execution_targets_v1` | 每个task分别保留`original_pose`、`desired_camera_world`、`execution_scanner_world`、`execution_end_effector_world`和`desired_camera_usd_world`；另记录原文件/语义/hash、注册hash、mount记录/hash及来源scenario |
| `compile_imaging_execution_inputs(...)` | 推导T_VS=T_VC×inverse(T_SC)，复用既有`compile_execution_inputs`的同一Pair/站位/静态mask逻辑，并附上`imaging_targets`，避免两个compiler的task身份分叉 |

输出明确标记 `CPU_GEOMETRIC_DERIVATION_NOT_NATIVE_MAPPING_ACCEPTANCE` 和 `EXISTING_RUNTIME_CONFIGURATION_NOT_NEW_STAGE_READBACK`。同一接口可用于其他N/其他外部数据；没有硬编码component文件名、50行目标、虚构标定或自动identity注册。调用方缺少world关系时仍可加载原始taskset，不必伪造映射才能读取数据。

三个目标分别保留，避免后续把内部执行Scanner位姿写回原扫描视点，或使用Camera位姿直接驱动原Scanner controller。原C/R、Reward、Authority、R1–R3-C、IK和Camera判据本轮未改。

## 17. 代表点CPU几何检查

代表task选 **0、1、2、3、49**：四种侧向加末行身份。使用现有候选CSV、原resolver真实配置和显式CPU frame假设；既有测试还检查非identity T_WF、非identity T_VC、原M2四goal及Pair编译一致性。

两条独立组合 `T_WS_exec*T_SC` 与 `T_WE_exec*T_EC` 恢复同一desired Camera；identity注册下代表点最大矩阵元素差均为 **4.440892098500626e-16**。此为浮点代数误差，不是执行到位精度。USD矩阵的−Z轴恢复原world-style +X，+Y轴恢复原+Z；原pose与task顺序保持不变。

对照错误映射“直接令T_WS=T_CSV”，Camera相对期望位置偏移约 **0.38483374699m**、方向偏转 **π/2**。该对照说明反求必要性，不新增物理误差阈值。测试里的1e-12仅用于数值单元测试，没有加入Runtime/IK/Camera准入。

本轮命令：

```powershell
& D:\miniconda3\Scripts\conda.exe run -p C:\isaacenvs\isaac45_harl python -B -m unittest discover -s source/isaaclab_tasks/test -p test_cr12_scan_task_input.py -v
```

**8项PASS（3组新增+原5组，0.939s测试体，exit0）**；日志 `logs/scan_assignment/20261116_s3_c2_imaging_geometry/cpu_geometry.log`。当前变更仅输入转换，未重复运行上一阶段53项整组。错误source frame、错误Camera axes语义、空source语义、自填mount及缺少T_WF均不静默采用其他实体或默认identity。

`geometry_evidence.py/json` 保存5个代表点的原pose/desired Camera/Scanner/EE/USD pose、误差、mount来源和历史读回核对。它是离线证据，不是可直接启动Native的场景配置；三机布局、station与允许Pair没有填入这个文件。

## 18. 当前边界与交接

本轮达成 **S3_C2_IMAGING_TARGET_GEOMETRY_CPU_PASS**：原始语义追溯、实际既有mount来源核对、原始/期望/执行目标分离及代表点代数恢复。输入world与Native Stage关系仅有候选方案，未正式注册；不存在50项可达性、成像有效性或完整C2 Native合同PASS。

仍需单独确定：航空构件在Native Stage的加载与渲染/碰撞角色、T_WF注册、三台机器人实际布局、允许Pair与站位来源。当前不会因成像转换通过就默认所有150个Pair可行，也不因此新增IK/Camera/可行性硬阈值。

两处Python语法、历史保护、报告链接与Git whitespace/index检查见 `logs/scan_assignment/20261116_s3_c2_imaging_geometry/verification.json`。旧C2正文与导航作为历史保留，原R1–R3-C/C1代码/报告、本次未涉及的execution adapter、Camera挂载与资产均未改。App仍0；无C3训练、无Git提交，停止在本轮接口与CPU验证边界，等待独立审阅。
