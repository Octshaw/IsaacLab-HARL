# CR12 Task-Station Planar Motion — Implementation, Fixed Parking Verdict and Read-only Handoff

日期：2026-10-20。工作目录：`E:\Project\IsaacLab_HARL`。本轮实施及有界真实判别完成；结果待 GPT／用户审阅，不自行授予 REVIEW PASS。

## 结果与九项直接回答

**完整任务站位协议未通过；已取得有效物理失败前缀，`MILESTONE_STOP`。** 正式实现与定向CPU有效覆盖71方法／130子例；真实使用2/3 Apps，所属树累计187.484/2700 s。App01构造失败；App02 fresh准入及固定中央线角witness通过，在 completed697／row695触发原线加速度门。独立raw复核 `errors=[]`、`valid_failure_prefix=true`、`physical_decision_obtained=true`。不使用剩余1槽，不改参数或重跑筛选成功。

| 问题 | 本轮实际回答 |
|---|---|
| 1. 固定任务／站位来源一致？ | **PASS**。原M1N1、robot/task0、AGV站位 `(0.3,0,0.053,π/12)` 与不可变Scanner世界目标绑定；目标SHA为 `086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b`。请求仅 `FIXTURE_ONLY`。 |
| 2. fresh何时准入，C0/A0/M0与预算？ | **completed2**，t=0.01666666753590107 s；C0/A0旋转均为I，位置分别 `(0,0,0.0529999993742)`、`(-3.036111593e-7,1.349835657e-7,0.0529999732971)` m。M0旋转I、平移 `(-3.036111593e-7,1.349835657e-7,-2.607703209e-8)` m。Aq=0.0367384391388 m/s²，Wq=0.0543642637305 rad/s²；四项预算及余量见下表。 |
| 3. 提交／返回／消费及测量／停车各多少？ | carrier **695尝试／695正常返回／0异常／694合格消费**；物理measurement695，其中694完整合格、1失败partial。实际采集697=696完整source+1 partial；初始化2，drain1，总physics698。真停发区间0、PARK尝试／通过均0。 |
| 4. AGV平移／yaw／gain／传播／站位误差？ | 最后合法row694：沿路线平移 **0.274931943044 m**、world-Z yaw **0.239921815827 rad**；相对完整目标的平移／yaw gain为0.916438847412／0.916433830667。有效前缀M0传播峰值2.171655 µm／3.796390 µrad；该时刻固定站位误差25.068361 mm／21.877572 mrad。失败partial row695另存，不升级为合法终点。 |
| 5. rows450…453两对象native/FD数据？ | **四个固定线速度witness与四个角速度witness均PASS**，逐对象八行数据见下表；绝对completed452…455、targets449…452。 |
| 6. PARK成立？首个失败样本？ | **NOT_ESTABLISHED／NOT_REACHED**。未到row903，没有PARK首个失败样本。更早的原运动保护首错为row695：线加速度0.103039394756 m/s² > 0.1012 m/s²，超出0.001839394756 m/s²。 |
| 7. 只读handoff／CPU preview？ | 未导出快照，preview **NOT_RUN**；没有满足完整运动及固定PARK前置。CPU合成正例不替代本次实际交接。 |
| 8. 原保护／写入／关闭／预算？ | 原保护在上述加速度门 **FAIL**；有效前缀其余原守卫、目标身份及封存独立通过。joint/root-state/force/q_ref冻结/commit/hold写入均0，唯一carrier setter695。App02的40个所属身份全自然exit0，force／残留0，关闭2.438/60 s；App01核心退出FAIL仍保留。全部计步／时间在界内。 |
| 9. 哪些层成立／阻断？ | 任务绑定、fresh准入、固定中央线角witness成立，694个响应构成合法前缀。全903消费、全程平移／yaw资格、最终站位、固定PARK、只读handoff均 **NOT_ESTABLISHED**。`ACTUAL_ARM_ENABLE=BLOCKED`；Scanner/Camera/Host/learning **NOT_RUN**。 |

独立结果的 `planar_motion_status=NOT_ESTABLISHED` 表示未形成row903完成事实；`limited_task_station_planar_protocol_status=FAIL` 与原保护FAIL表示本次有界协议已有真实失败判别，两者不矛盾。旧2 mm `LIMITED_TRANSLATION_PROTOCOL_PASS` 不受影响。

### fresh预算、失败前缀与固定witness

fresh四项不等式按当前actual速度分别复算，所有数值保留于 `analysis_02_native.json.admission`。名义输入预算通过不能保证之后实际挂载动力学持续通过。

| 对象 | 线预算总量 m/s² | 对0.1的余量 | 角预算总量 rad/s² | 对0.3的余量 |
|---|---:|---:|---:|---:|
| carrier | 0.0379384390762 | 0.0620615609238 | 0.0555642636679 | 0.2444357363321 |
| AGV | 0.0532626178987 | 0.0467373821013 | 0.0797377791586 | 0.2202622208414 |

row694／c696为最后合法样本（raw sequence43859、decision43896）；row695／c697为最后实际观测partial（raw43922、decision43958），失败时间5.808333636261523 s。最后返回的是P694，运行记录仍保留 `pending_target=694`。partial carrier实际pose与该已返回目标的几何消费误差均为0，但原保护失败使其不能计为第695次合格消费；未证明取消、回滚或无物理作用。

| 量 | 最后合法row694 | 失败partial row695，仅观测／离线数值 |
|---|---:|---:|
| AGV沿路线平移 m | 0.274931943044 | 0.275244479999 |
| AGV world-Z yaw rad | 0.239921815827 | 0.240195125341 |
| 相对完整目标平移gain | 0.916438847412 | 0.917480636167 |
| 相对完整目标yaw gain | 0.916433830667 | 0.917477796112 |
| 固定站位位置误差 mm | 25.0683605693 | 24.7558236144 |
| 固定站位姿态误差 mrad | 21.8775720090 | 21.6042624845 |
| M0传播位置误差 µm | 1.671699341 | 1.704364938 |
| M0传播旋转误差 µrad | 3.031862199 | 2.465972911 |

表中gain以完整目标为分母，只表示未完成路线的推进比例；不执行提前终点判定。全有效前缀的传播位置峰值在row160，旋转峰值在row13，均低于50 µm／1 mrad。原始partial姿态、速度、q/dq、目标、守卫和raw引用仍保留；不由STOPPED后的回零覆盖失败前状态。停止时尚有速度，未取得停车确认：**STOP_UNCONFIRMED**。这不妨碍App资源正常退出，也不构成未来同App取消或释放合同。

以下v为沿路线投影m/s，ω为world-Z分量rad/s；Δ是完整三维native−FD范数，不只比较单一分量。每行v两值均≥0.03，ω两值均≥0.02，Δv≤0.0017、Δω≤0.0025。

| row／completed／target | 对象 | native v | FD v | native ω | FD ω | Δv | Δω |
|---|---|---:|---:|---:|---:|---:|---:|
| 450／452／449 | carrier | 0.074998133 | 0.074998136 | 0.065449469 | 0.065448975 | 3.53912e-9 | 4.94051e-7 |
| 450／452／449 | AGV | 0.075375934 | 0.074999925 | 0.065581150 | 0.065428494 | 0.000422393 | 0.000612392 |
| 451／453／450 | carrier | 0.074999921 | 0.074999925 | 0.065449469 | 0.065448975 | 3.53903e-9 | 4.93960e-7 |
| 451／453／450 | AGV | 0.075459041 | 0.074976679 | 0.065609977 | 0.065430287 | 0.000526995 | 0.000751377 |
| 452／454／451 | carrier | 0.074999921 | 0.074999925 | 0.065451257 | 0.065450844 | 3.53903e-9 | 4.12759e-7 |
| 452／454／451 | AGV | 0.075430153 | 0.074973102 | 0.065602764 | 0.065477522 | 0.000506839 | 0.000681931 |
| 453／455／452 | carrier | 0.074998133 | 0.074998136 | 0.065449469 | 0.065448215 | 3.53912e-9 | 1.25354e-6 |
| 453／455／452 | AGV | 0.075423696 | 0.075044628 | 0.065593481 | 0.065479491 | 0.000439510 | 0.000659953 |

对应raw sample／decision序号分别为28487／28524、28550／28587、28613／28650、28676／28713。完整XYZ与角速度向量、COM原速度／link-origin速度和绝对时间在逐区间JSON/CSV中，FD没有回填native。

### App02资源及计数实证

App02 constructor11.734/180 s；Stage11updates、8.719/120 s；PLAY698updates、144.906/360 s（update上限2400）。physics started=completed=698，pending0，组成2初始化+695测量+1drain，source697≤1027，总698≤1031。仅一次PLAY，Lab reset／显式simulate/fetch/render／业务事务均0。

40个不同PID＋creation-time中CORE8、AUXILIARY30、UNKNOWN2均自然exit0；UNKNOWN是nvidia-smi和telemetry，未临时提升为可回收helper。Conda PID4712和target Python PID12304均exit0，监督器exit1对应真实物理失败。所属树170 s；停止意图至main stop0.203 s、至app.close调用0.407 s、至全部所属退出2.438 s；原60 s关闭起点未推迟。关闭后独立复核耗时197.859 s，单列为CPU分析，不计入App树或closing。

App02 `compact_seal_integrity / native_clean / bounded_physics / stop_and_recording / source_exit_cleanup / frozen_inputs`均true，结果346875 B、probe95552 B，raw182424179 B；封存不降采样。`output_complete=false`、`app_close_returned=NOT_OBSERVED`及post-close clock `UNKNOWN`忠实保留，外部exit0不补造Python尾部。原目标getter各697次；独立合格前缀比较696样本、4176个逐joint比较行（696×6，每行含位置与速度），第697行原包亦保存。

## 本轮授权、前置与唯一候选

用户已限定接受[任务平面移动与到位交接设计](CR12_TASK_ORIENTED_PLANAR_MOTION_AND_ARRIVAL_HANDOFF_PLAN.md)及补充合同，明确授权本轮正式实现、真实端口 CPU、fresh 在线准入、原任务站位执行、固定停车判别以及条件式只读交接。本轮不是再次等待运行授权的设计任务。

[前轮 2 mm 有限平移](CR12_MOUNTED_IDENTIFIABLE_TRANSLATION_IMPLEMENTATION_AND_RUNTIME_REPORT.md)的 `LIMITED_TRANSLATION_PROTOCOL_PASS`、83 次消费／91 行测量、旧静止观测 2/8、连续 pair 0、原始结果投影失败及离线修正保持原状。旧各轮预算不继承。本轮独立最多 3 Apps／所属树累计 2700 s；正常计划一次，剩余槽只供有依据的工程恢复，真实物理失败不得原样重跑筛选成功。

唯一候选是 `cr12_task_station_planar_motion_v1`／`TASK_STATION_PLANAR_MOTION`，M1N1 fixture，robot/task 均为 0。固定 AGV link-origin 站位 `(0.3, 0, 0.053, π/12)`。Scanner 世界目标仍来自原 `MobileBasePlan` 与 `GOAL_Q_DEG=(0,0.5,-0.5,0,0.5,0)`，该关节配置仅用于任务来源，不提交给机械臂。世界目标完整矩阵以 little-endian float64、row-major 4×4 编码，SHA256 为：

`086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b`

独立请求标记 `FIXTURE_ONLY`，绑定 attempt、profile、robot/task 和固定目标身份；没有真实 Host claim、binding、receipt、ACK、C/R 或释放事务。

## 正式实现与原端口

以下路径以仓库根为基准；`E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`R=logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/`。

| 文件 | 本轮职责 |
|---|---|
| `E/_cr12_task_station_planar_contract.py` | 固定任务、fresh 轨迹／量化预算、绝对索引、消费／传播／witness／站位／固定 PARK 纯数值合同 |
| `E/_cr12_task_station_planar_adapter.py` | 原 NumPy adapter 的显式新 profile 子类，采样上限 1027；旧 95 默认保持 |
| `E/_cr12_task_station_planar_runtime.py` | 复用唯一 serial legacy owner、原 getter／保护／compact；逐边界执行和失败封存 |
| `E/_cr12_task_station_planar_handoff.py` | 同 boundary actual 快照、不可变请求、独立 CPU integrator 副本与只读 proposal |
| `E/_cr12_task_station_planar_supervision.py` | App 关闭后从认证 raw 独立重建原保护、提交、响应、停车和交接；分层保留失败前缀 |
| `E/run_cr12_task_station_planar_motion.py` | 注入本轮 runtime、adapter、fresh pre-PLAY evidence 和 compact recorder |
| `E/supervise_cr12_task_station_planar_motion.py` | 选择本轮独立预算，进入原 owned supervisor |
| `Q/test_cr12_task_station_planar_*.py` | 合同、真实项目端口、入口、只读 helper、独立复审的 CPU 正／负例 |

共享代码只改四处：原 translation reviewer 的显式 contract/event-prefix 适配；原 owned supervisor 的候选选择／计数／分层输出；role-aware 私有退出白名单；原 drive reviewer 的可选事件索引。事件索引仅在新 profile 选择，减少长 raw 的重复扫描，旧默认遍历仍保留；同输入两路结果和同一 packet 篡改拒绝作针对性对照。旧 comparison 结果投影修正复用，不回写历史 App。

正式实现不导入日期 repro 原型或其 `evaluate`。设计 JSON／CSV 只作为只读 oracle 和来源；运行资格由 fresh 当前原生输入、原保护与本轮合同取得。

保持 GPU dynamics／GPU broadphase／TGS、Fabric-off、单 CPU NumPy SimulationView、floating CR12、excluded fixed mount、原质量／惯量／COM／gravity／PD／joint／collision、GUI/D3D12、任务私有配置和原恢复路径。无第二世界、第二 view 或 physics owner，无 Host `sim.step`，不改 installed。

## fresh 输入、轨迹和计数

最早 b=2、最晚 b=4 从两个相邻合法 actual 样本准入。第一样本没有 previous，不补 step-0。原空间／FK/J／瞬时 twist、joint/trust、接触、完整 actual body-fixed 包络、authored carrier-root 与 root/AGV、原相邻动态门全部继续执行。原 `1e-4` 静止只并列观察，不替代已审 residual 预算。

准入边界冻结 C0、A0 和 `M0=inverse(C0)@A0`。A0 必须在原 START 的 500 µm／1 mrad 内；保留 actual Z、roll/pitch，最终无法满足固定站位就拒绝。XY 沿实际起点到固定 `(0.3,0)` 直线，world-Z 左乘旋转到固定 15°；两者共用 N900 五次相位。每个 carrier 目标为 `T_WA(k)@inverse(M0)`，不能把 carrier origin 当 AGV 转心。

每个目标使用独立 XYZ+XYZW float32 `[1,7]` 与 uint32 `[0]`，P0 保持 fresh 原包身份，P901/P902 精确重复 P900。四端量化误差、SO(3) Log 因子 1.001、M0 杆臂和完整序列重新计算 Aq/Wq；对 carrier、AGV 各自实际 link-origin 线角速度分别验证：

`Aq + ||v_X||/h + 2·5e-6/h <= 0.1`；
`Wq + ||ω_X||/h + 2·5e-6/h <= 0.3`。

`h=0.008333333767950535 s`。不硬编码设计实例 Aq/Wq；输入预算不保证后续实际动力学。

| 边界 | 必须发生的顺序 |
|---|---|
| b | fresh 准入后同 owner 边界提交 P0 |
| rows1…902 | 先读取、检查上一目标实际响应，再至多提交一次下一目标 |
| row903 | 消费 P902；核定并先持久化移动／yaw／witness／固定站位；随后 PARK 样本1 |
| rows904…1023 | 120 个新的无提交区间，相对冻结 row903 检查两对象漂移，继续所有原保护 |
| row1023 | 仅完整固定 PARK 通过时同 boundary 导出只读 actual，做 CPU preview，新增 physics=0 |

完整协议是 attempted/returned/consumed 各903，measurement1023，PARK121、跨度120h。初始化≤4，source≤1027，drain≤4，总 started/completed≤1031。失败只计实际前缀，不从 drain 补数。

固定 witness rows450…453 对应 targets449…452；carrier 和 AGV 均需 native/FD 路径投影≥0.03 m/s、world-Z 角分量≥0.02 rad/s，完整 native/FD 差≤0.0017／0.0025。消费 1 µm／1 µrad 门只用于前903行。冻结 M0 传播全程≤50 µm／1 mrad；停止后两对象各自相对 row903 漂移≤50 µm／1 mrad。actual AGV 对固定站位独立≤500 µm／1 mrad，不用传播门代替站位门。

原 root tracking 始终对 carrier command，不改成 command×M0。原 carrier-root 和 root/AGV 两个门保持，未添加 carrier-AGV 直接500 µm替代门。原速度、增量、实际加速度、native/FD、禁止配对接触≤0.1 N均保持。

## 固定停车与只读交接

PARK 固定 rows903…1023。每个样本 root 与 carrier 各自 link-origin 线速／角速范数≤1e-4；继续当前 actual 包络、原 trust、geometry/contact/joint、tracking、root/AGV 一致性、目标身份及 owner/request/controller 检查。任一失败立即保存该样本和首错后收口，不滑窗、不增加 settling，不让 PARK 首错抹去同 boundary 已成立的 motion。

只有全部前置成立才导出：当前 actual AGV/root/carrier/Scanner、q/dq、J、owner/view/clock、冻结 native targets、原 controller 状态、最后已消费目标及无 pending、固定请求与不可变 world goal。快照只对同 boundary／同 actual／同请求／同 controller 有效；任何变化均拒绝重用。

CPU preview 从当前 Scanner 到固定世界目标取原四秒 `FrozenPoseSegment` 第一个 reference；使用当前 actual AGV 坐标、六个 arm 列的 native Jacobian，COM→link 最多一次、无 base-twist 补偿，NumPy float64 DLS λ=0.01。复制原 initial_q／previous／trust／generation 到独立 `CommandIntegrator`，只 `propose`、不 commit、不重新锚定。同时保留以 actual q 为 reference 的诊断 proposal。CPU 方程不宣称与 Torch float32 完全等价；preview 拒绝保留已成立的移动、停车及只读导出事实。

运行端 `ActualOnlyController` 始终只读，保持 `UNCHANGED_AUTHORED_TARGETS`；目标不变不等于实际 q/dq 不变。`ACTUAL_ARM_ENABLE=BLOCKED`，Scanner/Camera/Host/learning 均 NOT_RUN。

## 验证、工程修复与命令

本轮源代码复核和短 CPU 曾发现并修复：helper 错用简化 clock 列表而非真实 owner clock 字典；fresh START/domain 编译错误需归正式准入拒绝；独立目标缓冲区地址不应要求相等的测试断言；新增请求检查遗漏继承 guard 返回的 view identity；partial contact 首错需从 raw 原包独立证明；长 raw 事件扫描需 opt-in 索引。修复不改变物理参数或数值合同。所有修复、验证／中断事实集中保存于 `R/repair_journal.jsonl`；CPU 中断不计为 App，不把中断标为 PASS。

首次统一检查 `cpu_planar_01` 共68方法／119子例，67方法通过，唯一失败是完整日志的 handoff/preview 精确复算。其 snapshot SHA、sample、context 完全一致，preview 的关节索引4有三处1 ULP差异：`1.8069465077446763e-10` 与 `1.806946507744676e-10`。诊断确认在线 `NativeBaseProvider.read` 对六 arm 列 Jacobian 作 C 连续 `.copy()`，旧离线 fancy-index 重构保留 F 布局，改变 BLAS 累加顺序。本轮只在新 reviewer 复现原 C-copy；不放宽 exact 或 hash、不改 runtime/goal/DLS/控制参数。原 FAIL 日志保留。受影响完整集成与新增布局／篡改回归在 `cpu_planar_02` 两方法均 PASS，耗时597.790 s，源码前后哈希一致。复用未变部分的67个有效方法后，独立覆盖共 **69方法／119子例**；不将首次整套检查改标 PASS，也不重复运行未变测试累计数量。

固定解释器 `C:\isaacenvs\isaac45_harl\python.exe`。首次统一 CPU 命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/run_cpu.py' 01
```

实际修复复测、准入封存、准备与真实启动命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/run_cpu.py' 02 test_cr12_task_station_planar_supervision.TaskStationPlanarSupervisionTests.test_handoff_replay_preserves_native_c_layout_and_rejects_numeric_tamper test_cr12_task_station_planar_supervision.TaskStationPlanarSupervisionTests.test_full_native_packet_replay_and_exact_903_target_chain
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/seal_source_admission.py' 02
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/prepare_planar.py' --attempt 1 --reason 'logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/attempt_01_reason.json' --cpu 'logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/cpu_planar_02.json'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'scripts/environments/supervise_cr12_task_station_planar_motion.py' --attempt 1
```

准备时冻结123份直接输入；准备程序自身不创建 App。真实执行只由最后一条 owned supervisor 命令启动。

CPU 禁止导入 Isaac／Omni／Carb／Torch／CUDA／Warp／Pxr 等运行时模块；真实 physics／CUDA 操作均0。测试结合独立刚性／速度模型与真实项目 getter/adapter/owner/recorder/reviewer 端口；两者仍都是 CPU 证据。完整源码哈希在测试前后比对，随后用于 preflight；本轮未重跑设计的2709项名义几何矩阵。

## 构造失败与有依据的恢复

`attempt_01` 于本机2026-10-20 23:24启动，所属树耗时17.484 s。`SimulationApp` 构造尚未返回，Content Browser 的 `window.py:27 _build_ui` 栈发生 Windows access violation；这定位了故障发生时的调用位置，未证明唯一窗口根因。未到 Stage／PLAY／actual 采样，`probe_trace.jsonl` 未产生，物理计数没有运行记录，不能补造一份空物理 trace。

10个所属 PID＋creation-time 均已退出，force和残留均0；target Python 及其 cmd 父链退出码为3221225477，顶层 Conda及其Python为4294967295，监督器exit1。**CORE_EXIT／RESOURCE_CLOSEOUT为FAIL**，没有强杀不等于正常退出。原 `result.json`、`supervisor_result.json`、console、启动记录及独立账本保持。

用户已授权“构造失败且没有有效物理数据时一次同配置 fresh 获取”。实际恢复准备首先暴露旧 `reconcile_attempt` 无条件读取缺失的 `probe_trace.jsonl`；这次准备在创建／预留 attempt_02之前停止。修复限定为新 profile 的构造缺 trace 复核，保持缺失状态和原核心FAIL，不能以添加空文件或修改旧结果通过。恢复的物理合同、私有配置、运行端、任务／轨迹／门限保持，监督源码差异和针对性CPU证据另行绑定，按 `reviewed_engineering_fix` 记录，不声称所有源字节未变。

该修复的 `cpu_planar_03` 两方法／11子例 PASS，覆盖真实退出、原始启动记录、已有物理／目标／ready、身份不符、force、残留和旧 profile 缺 trace 严格行为；实际 App01 只读复核不改变其任何文件哈希。复用此前未受影响的69方法后，本轮有效独立覆盖 **71方法／130子例**。新增复核不会补授任何物理层PASS。

`attempt_02` 准备冻结130份直接输入，原物理 COMMON 全等、生成的私有配置 SHA 与 App01 相同；运行端和合同未改。reason 明示 `constructor_fresh_recovery_ordinal=1`，本次消耗唯一原样构造恢复机会。实际命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/prepare_constructor_recovery.py'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/run_cpu.py' 03 test_cr12_task_station_planar_supervision.TaskStationPlanarSupervisionTests.test_constructor_missing_trace_reconcile_preserves_core_failure_and_old_strictness test_cr12_task_station_planar_supervision.TaskStationPlanarSupervisionTests.test_constructor_missing_trace_needs_raw_startup_and_no_physical_or_owned_remainder
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/prepare_constructor_review_repair.py'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'scripts/environments/supervise_cr12_task_station_planar_motion.py' --attempt 2
```

以上第一条是实际失败的恢复准备命令，exit1、App新增0；后两条分别成功准备并启动恢复。原失败脚本保留，不改名伪装为成功路径。

所属进程全部退出后执行：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/analyze_planar.py' --attempt 2 --label native
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/report_native_values.py'
```

分析导出697行、695次before／return、0异常，前后raw SHA一致。`report_native_values.py`仅从已导出的actual表复算报告数值；未完成前缀的endpoint方程用于量化推进比例，不重新授予终点资格。离线分析器的partial getter descriptor字段修复使用真实 `partial[getter]`，三种实际／缺失schema检查通过；报告数值脚本曾缺少原helper所需的actual twist字段，补用同一行保存的实际速度后运行成功。这些均无App或physics，不改变任何正式运行源、原始数据或结论。

## 资源、保护与交付边界

每 App constructor180 s、停止态 Stage120 updates／120 s、PLAY2400 updates／360 s、所属树900 s；closing60 s包含在树预算内，最后5 s保留应急回收。只由主执行者经已有 owned supervisor 串行启动，角色判断和 PID＋creation-time 保持，不按进程名称清理用户程序。大 raw 重建在所属进程全部关闭后进行。

首错后停止提交不等于已经安全停车。setter 没有已验证 cancel/rollback；exception 可能已经部分生效，pending=None也不能证明取消。保留 before/return/exception 和 partial actual；原 drive 继续作用直到实际停止。App 退出不构成未来同 App 取消／任务释放实现。

`IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF` 仅限本次整个 App 退出；仍进行必要 view／订阅／tensor 清理。外部 exit0 不伪造 `app.close()` Python 返回或 post-close clock；未观察到的尾部保持 UNKNOWN。

直接保护基线包括当前 HEAD/index、76份直接旧源码、53份直接历史文件、22份 installed、30份资产及真实 user.config 的 hash/size/mtime。四份共享适配与七份新正式源码单列；旧 dirty/untracked 保留，无 Git 写。导航只作局部更新，旧正文与旧 FAIL／预算／报告保留。

本机 USD、被忽略的 logs 和历史快照依赖仍存在；新 checkout 不自动包含完整资产与运行证据。实现文件不是完整机器人资产备份。本轮结果不覆盖最终蒙皮／障碍环境、实际 arm 接管、扫描相机、Host/MRTA/学习、任意路径／姿态／长期稳定或实体硬件安全。

## 辅助证据对应表

以下为本机实际文件；`logs/`被忽略，不随新checkout自动提供。主报告是导航和判读，原生日志、逐区间表和源快照仍是复核所需材料。本轮没有另建总报告、改变忽略规则或执行Git写操作。

| 结论／检查项 | 文件位置 | 关键字段或定位 | 用途及限制 |
|---|---|---|---|
| 原任务及最终运行输入 | [App02 preflight](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/attempt_02/preflight.json)、[command](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/attempt_02/command.json) | profile／protocol／motion_contract／130份direct inputs／private_config | 固定任务、物理与预算，和实际命令对应 |
| CPU最终覆盖与修复范围 | [首次覆盖](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/source_admission_and_coverage.json)、[恢复覆盖](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/source_admission_and_coverage_03.json) | validated_coverage／changed_code／readonly_reconciliation | 71独立方法／130子例；明确复用及源码变化，不是native证据 |
| 原CPU失败及受影响重测 | [CPU01 FAIL](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/cpu_planar_01.json)、[原日志](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/cpu_planar_01.txt)、[CPU02 PASS](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/cpu_planar_02.json)、[CPU03 PASS](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/cpu_planar_03.json) | method_ids／source_sha256／log_sha256 | 保留首次exact replay失败；当前短修复不重跑未变大用例 |
| Jacobian布局诊断 | [诊断结果](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/diagnose_handoff_replay.json)、[布局回归](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/handoff_layout_cpu.json) | snapshot相同、三个1ULP叶子、C-copy精确重放 | 未放宽hash／数值比较 |
| 构造失败及无trace恢复 | [App01监督](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/attempt_01/supervisor_result.json)、[console](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/attempt_01/console.log)、[启动原记录](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/attempt_01/startup_diagnostics.jsonl)、[短复核](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/constructor_reconcile_cpu.json) | constructor_begin／access violation／CORE FAIL／MISSING trace | 未伪造空raw；不是物理失败样本 |
| 修复及恢复依据 | [单一repair journal](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/repair_journal.jsonl)、[App02 reason](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/attempt_02_reason.json) | 精确source差异／CPU／constructor_fresh_recovery_ordinal=1 | 区分普通工程修复与真实物理首错 |
| 原始native证据 | [App02 raw](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/attempt_02/probe_trace.jsonl)、[紧凑probe](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/attempt_02/probe_result.json)、[result](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/attempt_02/result.json) | raw sequence／compact seal／task_station_planar／first_failure | 697实际样本及完整提交链；partial不升级为完整合格 |
| 逐区间导出 | [JSON](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/analysis_02_native.json)、[CSV](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/analysis_02_native.csv) | rows／central_rows／last_row／admission／submission_chain／raw_unchanged | 位姿、COM/link速度、q/dq、targets、controller、守卫、余量及raw引用 |
| 分层独立判定 | [App02监督结果](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/attempt_02/supervisor_result.json) | transfer_validation／stage_results／completion_checks | witness PASS、原加速度FAIL、终点／PARK／交接未建立 |
| 资源关闭与独立额度 | [roles](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/attempt_02/process_roles.jsonl)、[force原记录](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/attempt_02/force_events.jsonl)、[单一App账本](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/app_ledger.jsonl) | PID＋creation-time／actual_exit_code／elapsed_seconds | App02全自然0；App01 FAIL保持；2/3 Apps、187.484 s |
| 正式入口及可复算工具 | [runtime入口](../../../../../../../../scripts/environments/run_cr12_task_station_planar_motion.py)、[owned supervisor入口](../../../../../../../../scripts/environments/supervise_cr12_task_station_planar_motion.py)、[分析脚本](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/analyze_planar.py)、[报告数值脚本](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/report_native_values.py) | 新profile／纯CPU离线导出 | 正式实现不导入日期原型；两个离线脚本不启动App |
| 运行时源码快照 | [App01快照目录](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/runtime_sources/attempt_01/)、[App02快照目录](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/runtime_sources/attempt_02/) | 与对应preflight direct_input_sha256相符 | 原执行版本保持；不把旧App当成在修复后源码上重跑 |
| 历史／资产／installed／配置／Git与导航保护 | [baseline](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/baseline.json)、[保护核验脚本](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/protection.py)、[repro目录](../../../../../../../../logs/scan_assignment/20261020_cr12_task_station_planar_motion/repro/)中的 `final_integrity.json` | 53历史／22installed／30资产／76旧源码、HEAD/index及真实配置；导航原字节与新链接 | 仅四个共享适配、新正式源／Q及本轮局部导航变更；最终核验在报告与导航完成后生成 |

本轮已达到有效判别并停止。下一步仅审阅本报告及保留证据；不自动进入另一条轨迹、参数调节、真实arm、Camera、Host或学习。
