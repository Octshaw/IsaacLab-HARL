# CR12 空间包络：运行准入与有界静止保持

日期：2026-10-12，Asia/Shanghai。新运行结果待 GPT/用户审阅，不自行声明 REVIEW PASS。

## 1. 结果与接受范围

**一次真实 App 已完成120 tick受控静止窗口，实际空间/独立物理守卫全部通过；原监督器因时钟解释错误保留 FAIL/exit1，修复后同一原始证据的离线13/13复核通过。** 本轮分层完成并停止，不把原运行改写成全链一次绿色成功。

| 层次 | 结论 | 限定含义 |
|---|---|---|
| A 实现与CPU | PASS | 运行前控制/Host 15/9、入口/记录/监督15/34；离线时钟修复4/12 |
| B App与CR12初始化 | PASS | 唯一App构造28.984s，原warm2；不证明启动故障永久修复 |
| C actual准入与一次q_ref冻结 | PASS | 合法claim/binding后同钟actual六轴0，原控制器/anchor保留 |
| D 120 tick实际保持 | PASS，连续步间仍CONDITIONAL | 120 pre/post、原独立守卫、10非终态D12，无root/额外state写入/采集 |
| E 记录、进程与监督 | 物理记录/自然退出PASS；原监督FAIL；离线复核PASS | target与所属Conda exit0，原监督exit1不回写；仅修两处时钟比较 |
| F 原生移动、扫描、任务间运输 | NOT RUN | 不授予MOBILE_TRANSPORT_PASS或SCANNING_TASK_COMPLETE |

入口的实际原classification为 `CR12_TRANSPORT_ENVELOPE_STATIC_HOLD_PASS`，原supervisor为 `CR12_TRANSPORT_ENVELOPE_STATIC_HOLD_FAIL`。报告接受候选是这份**初始化范围内的离散静止证据及限定监督修复**，结果待GPT/用户审阅。新增额度仅使用1/2，无attempt_02；已取得有效物理结论，剩余额度不继续采样。

用户已接受上一轮固定车体包络的 CPU 实现和定量候选，本轮将其接入显式静止 profile。动态适用性仍为 CONDITIONAL。旧零参考±0.5°准备→±0.1°READY 候选继续暂缓；旧 C0 11 tick/0.1° FAIL、记录缺失及旧移动 4/4 账本保持。Phase B CLOSED、固定执行/Camera/共同 authority、L1/L2，以及 L3 核心更新事务的原接受范围不变；原 PARTIAL/exit1 不回写。

路径缩写：`T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator`，`E=scripts/environments`，`Q=source/isaaclab_tasks/test`，`B=logs/scan_assignment/20261012_cr12_transport_envelope_runtime`，`R=B/repro`。本地 `logs/` 为未纳入 Git 的辅助证据，关键结果在正文展开。

## 2. 工作区、保护与本轮变更

工作目录 `E:\Project\IsaacLab_HARL`；branch `main`，HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，初始 index 空。保留既有 dirty/untracked，未要求用户 commit。解释器验证为 `C:\isaacenvs\isaac45_harl\python.exe`。

本轮复用直接清单保存 240 项输入基线，保护 29 份资产、23 份 installed 源码、96 项历史证据及真实 user.config 的 hash/size/mtime。改旧文件前保存 Host、executor、两份导航的字节副本；先写 `R/call_gate_audit.md`，再改 Host。未重建全仓库库存。

| 文件 | 本轮作用 |
|---|---|
| `E/_cr12_transport_envelope_hold_profile.py` | 新显式 `cr12_transport_envelope_hold_m1n1_v1`，精确类型/数值检查，120/D12/warm2/180s/900s/2 App |
| `E/_cr12_transport_envelope_interval.py` | 缓存原 loader/FK/完整部件，当前 actual 中心的一步外包络、自碰撞及 arm-ground 条件检查 |
| `E/_cr12_transport_envelope_runtime.py` | 原 native provider/writer 的静止组合；合法 binding 后一次冻结 actual q；保留原 executor 控制协议 |
| `E/_cr12_lifecycle_host.py` | 仅新增显式 profile 验证、复用 M1/N1 原配置，以及 block/physics 前的诊断 cap |
| `E/run_cr12_single_view_capture.py` | 原 Camera integration max_requests=1 的显式 allowlist 加入新 case，保留原 prepare/disabled 初始化 |
| `E/run_cr12_transport_envelope_hold.py` | 原初始化、canonical facade 和唯一 Host；v2 physical-first 适配，独立记录静止诊断停止 |
| `E/supervise_cr12_transport_envelope_hold.py` | 新独立预算、owned-process 启停、真实记录字段及静止成功语义 |
| `Q/test_cr12_transport_envelope_*.py` | 新控制、canonical Host、记录与监督针对性 CPU 反例 |
| 本报告、TASK_PROGRESS、REPORT_INDEX | 局部更新当前状态；历史报告不改 |

原 CPU contract/checker/path、旧 mobile/C0/C1、控制数学、executor、原记录器及资产保持原字节。CPU contract 的 `production_enabled=false` 和 checker 的 `production_admission=false` 保持；runtime binding 另外记录真实 native、几何、原控制与业务身份，不能将 CPU 字段改成 true 当作资格。

## 3. 旧零位检查的实际拆分

| 旧调用点 | 旧场景保留 | 新显式分支的替代或保留证据 |
|---|---|---|
| `MobileBasePlan.validate_tracking` | 原 mobile/C0/C1 的 root 与零位合同不变 | 只复用 plan 构造及原 Scanner 世界目标；原 native root 跟踪门 + actual 全几何 |
| `MechanismWindow` / `BaseHoldMonitor` | 原动态辨识/停车监视器不变 | 本例不运行位移窗口/旧 READY；每 tick 保留 root pose/twist/FD/增量/加速度读回 |
| `MobileSweptGuard` | 原路线和 q=0±0.1°证书不变 | 当前 actual 的 collision-only 原检查 + 当前中心区间/common ancestor；不冒用零位全盒证书 |
| `MobileExecutionControl` ctor/prepare/observe/frame_guard | 原类不改 | 新组合直接使用原 `NativeBaseProvider`、`RootMotionWriter.observe_hold`，构造/准入/pre/post 实际包含 |
| executor transport reference | 原 prepare→propose→sanity→targets→verify→commit 顺序不变 | `transport_q` 暴露一次冻结的 actual 副本；不重建 integrator、不直接改 command |
| Host claim / admission | 原 authority、adapter、目标、horizon 360、admission 3132 | 新 profile 有独立静止准入；begin 拒绝仍保留已生效 claim/binding |
| Host dispatcher / 诊断停止 | 原单一 `sim.step`、dt=1/120、D12 | 120 是额外诊断上限，非任务 TIME_LIMIT；完整块正常非终态、partial 不补齐 |
| 原 Camera 初始化 quota1 opt-in | 旧 fixed/mobile/C0/C1 的原分支不变 | allowlist 仅加入新显式 case；无此分支会在真实初始化拒绝，不能只靠 fake setup 的 Host 测试漏过 |

旧原始 `TRANSPORT_Q_ERROR_RAD` 未放宽、删除或绕过旧入口。新 profile 不调用旧 q 门后再把它的结果重命名为空间资格。Scanner 目标和同一 binding 保持；`ready_for_arm` 永远 false，不进入 ARM_POSITIONING/采集。

## 4. 冻结空间、来源与每步保护

B 为 **agv link frame**，不是 COM、原安装座或世界固定盒。唯一合同：

```
[-0.527, 0.527] × [-0.430000031, 0.43000006104] × [-0.053, 3.30] m
```

固定结构余量 0，可动连杆/Scanner 余量 0.020 m。10 个完整部件为 agv、elevate、base_link、link_1…link_6、scanner。使用已审 visual∪collision 局部 bounds 及正确安装变换；Scanner 外壳/支架包含，不能只看 Scanner 点。固定件定义外边界，整体最小余量 0 不等于可动余量 0。

原 loader 在绑定准备时读取资产，原 checker 验证几何身份/路径/摘要；业务内只更新实际 FK 和局部角点变换，核对缓存不可变内容，不逐 tick 读取 OBJ。包络 float64 比较精度仍为 1e-10 m；native float32 来源误差通过原 native/FK/frame 容差另列预算，不扩大包含 epsilon。

新组合使用当前 native q/root 检查几何；post 使用本 tick 的独立 native 读回。原 executor 在新 post hook 前已检查 clock/joint/contact，之后继续原 collision/frame/render clock 检查。raw 保留实际到达的 guard 状态，未到达不填 PASS。原 self/arm-body/arm-ground nominal 检查、相邻/同 body 豁免及每侧 2 mm contact offset 保持。

当前中心的 self 区间在较近 body 坐标系下消掉共同祖先的刚体运动，对剩余关节使用原 FK origin 杠杆界；地面区间另计声明的 root 一步运动界。外包络通过不能覆盖内部碰撞失败。原硬限、0.02 rad command margin、初始锚约 5° trust、0.035 rad residual/command-actual、0.00125 rad command step、0.15 rad/s command velocity、0.25 rad/s actual velocity 继续执行。

场景范围是原单 CR12、支撑地面及原 Camera/灯光等初始化资源，无新增蒙皮或实体障碍。agv/support-ground 沿原豁免，arm-ground 不豁免；没有把未知地图登记为空地图，也没有运行旧 720 段路线或路径 helper。该场景证据不能推及现场未建模障碍。

## 5. q_ref 与控制连续性

合法 adapter binding 形成后，保存同钟 actual base/q/dq、原 q_cmd/dq_cmd、integrator previous/generation、initial anchor/trust、Camera 和任务身份；空间/原控制范围准入成立才将 actual q 一次复制为不可变 bytes，并保存 clock/source/hash。每次使用返回副本，不能后续追随 actual 更新参考。

准入调用原 `propose(q,dq,q)` 作无提交、无 commit 的检查，明确验证 generation/previous 未变。首业务 tick 仍从原 executor 正式调用 `propose(actual_q,actual_dq,frozen_q_ref)`，targets 实际提交和核验后恰好一次 commit；未插入额外 physics。相同 actual/reference 下位置 proposal 沿用 previous，速度 proposal 可为零；这不证明 acceleration/jerk 连续。

实际 attempt_01 在 native clock `[2, 0.01666666753590107]` 完成 binding 准入；q/dq、原 q_cmd/dq_cmd、previous 和 initial anchor 都为六轴0，generation=0，trust 每轴0.08726646259971647 rad（5°）。q_ref确为本次actual六轴0，冻结1次，参考摘要120行一致，controller对象/anchor不变。**这是当前初始化范围验证，不是上一扫描末态继承，也不是任意姿态支持。**

首笔正式 q_cmd/dq_cmd 均为六轴0，位置等于既有previous；业务tick1的actual q为 `[-3.36370e-5,-1.50286e-5,3.06443e-5,-5.38972e-5,2.00567e-4,1.64681e-4] rad`，已体现实际物理响应。全部120笔提交/commit连续，最终generation=120，未重设参考或initial anchor。最终actual q为 `[-5.72599e-6,1.13610e-4,3.09385e-4,-6.13354e-5,3.09723e-4,1.16124e-5] rad`；最终q_cmd为 `[-4.20065e-7,-6.21271e-4,-1.73997e-3,2.70990e-4,-1.87145e-3,2.22581e-5] rad`。未要求最终actual精确等于q_ref，也未新增微小角误差停止门。

## 6. pre-step 条件分析与真实窗口

每个可动部件在实际包含并扣 20 mm 后，再扣 `Σ 2*lever_j*sin((0.25*dt)/2)` 及单列来源不确定量。最大 Scanner 一步界为 **16.762704312 mm**，沿用前报告方法。来源预算来自原 native FK position/rotation、root/body position/rotation 与 float32 resolution allowance；在结果中给出分部件数值。

运行前只作两点 CPU 对账：零姿态扣20mm后的最小可动余量60.192017mm，逐部件再扣条件位移/来源预算后的最小余量43.202112mm；旧C0 tick11 actual（最大关节角0.101328304°）按声明B0重算分别为60.087661mm、43.097765mm。32个禁止pair/13个豁免，self区间最小分离分别10.951147mm、10.950549mm，arm-ground约1.234101m。最大来源预算约0.247333mm；限制部件不同，不能用所有max机械相减。这是已保存q的CPU几何运算，未把历史q写入机器人。

**整个 dt 内每轴 |dq|≤0.25 rad/s 是条件，未形式证明。** 前后 native dq PASS 不证明步间不超限；ground 区间使用的 root speed 及来源一致性在步间保持也同属条件。保守 pre-check 与 post 实际离散检查分列，不将这些条件写成连续动力学不变性或实机安全认证。

真实窗口完成 **120个新的业务tick、10个完整D12非终态事务、partial=0**，warm2单列，总受控122；raw为连续1…120，last fully guarded=120，无primary/secondary物理失败。末clock为 `[122, 1.0166667196899652]`，实际业务时间1.0000000521540642s（见监督时钟解释）。

| 实测项 | attempt_01 |
|---|---:|
| 扣20mm后，最小post可动余量 | **60.047904875 mm**，tick26 Scanner的+Bz面 |
| 条件一步位移和来源预算后，最小pre剩余空间 | **43.058010929 mm** |
| self条件区间最小剩余分离 | 10.928830165 mm |
| arm-ground条件区间最小高度 | 1.234100883 m |
| 最大actual单轴角度绝对值 | **0.105235553°** |
| 最大actual单轴速度 | 0.036204711 rad/s，原上限0.25 |
| 最大command单轴速度 | 0.003673414 rad/s，原上限0.15 |
| FK最大position/rotation误差 | 1.352986e-6 m / 9.981201e-7 rad |
| Jacobian最大元素误差 / instantaneous twist最大误差 | 1.245597e-6 / 8.046865e-6 |
| root native速度、增量、加速度、tracking及FD读回最大值 | 本次记录均0 |

业务tick11–22的actual角度超过旧0.1°点门，但新空间、原控制及独立物理守卫全部通过。它是本次真实受控轨迹的证据，不回写旧C0 tick11 FAIL，也不将旧C0的后续轨迹补造出来。

构造实际包含1次、binding准入1次；pre envelope/pre interval/pre actual control/post envelope各120次；native cache对账242次，frame120次，controller连续性240次、commit120次、fully guarded120次。native provider共122次读取/同步，8类getter均122；原native空间检查121次（含initial），时序检查120次。原executor的clock/joint/contact/geometry/frame/render_clock各120次，Camera pose渲染检查60次。pre actual与上一post q/dq逐元素一致，guard检查未用q_ref或command替代actual。

## 7. authority、Camera、诊断停止与记录

claim/binding 不等于 Camera request。原 Host 每个完整 D12 块正常形成非终态 authority 事务；接口返回零 reward 占位值，无学习 ledger/collector/HAPPO。达到 120 tick 即停止推进并关闭资源，允许预声明的 live owner/binding，任务仍未完成；不制造任务 C/R/F/U、terminal/history/ACK 或假退役。partial 首错不补步、不填 reward/receipt。

入口复用已审 `diagnostic_recording_version=2` 的 `physical_diagnostic` / `commit_physical` / `save_record` / 缓存保护，再隔离 optional 查询。initial、last fully guarded、last observed、native/raw stale 与 UNKNOWN 分列。poison 后不清除 poison，不重读 current authority；canonical claim 已生效但 begin 未成功时，host 成功 begin 记录数可为 0，须看保留的 adapter binding/admitted publication，不能据此否认 claim。

原监督13组中12组通过，唯一失败是 `actual_pre_post_envelope` 的累计时钟谓词。它错误采用 `<1e-8 s`；native实际dt为float32表示的 `0.008333333767950535 s`，与double `1/120` 每步差4.3461720160e-10s。原120行时刻全部精确等于 `initial_time+i*dt32`，残差0，无缺步、多步或回退。

首个误拒绝为tick24、clock `[26,0.2166666779667139]`：相对double dt的累计差1.0430812824591129e-8s；pre谓词首次在tick25同样触发。120最大累计差5.21540641784668e-8s，小于已在App执行的 `EnvelopeHoldControl._assert_sample` **1e-7 s**界。原native每步界也为1e-7，原runtime support `check_clock` 每步界为1e-6；不能混称三者相同。

App退出后，先保存原S/test/runner字节副本，再仅把监督器两处累计比较改成 `<=1e-7` 并标注来源；未修改运行时clock/geometry/control/profile。针对保留JSON的4方法/12子例通过，校验原strict谓词会拒绝、float32累积的实际120行通过、超出原runtime界/篡改时钟等反例仍拒绝。离线 `completion_checks` 及原startup检查合计13/13 PASS。原 result、supervisor_result、raw、lifecycle trace、command、preflight 六份证据hash保持；原supervisor exit1与FAIL绝不回写。没有为得到绿色汇总再开App。

本次claim=1、live binding保留；actual Camera begin/request/ON=0、扫描deliveries=0，原Host只初始化一次，无下一episode。末authority store_version=12、ownership=[[0]]、completion_count=[[0]]、failed_pairs=[[[false]]]、termination_reason=[0]；task保持CLAIMED，robot保持EXECUTING。`result_present=true`是普通非终态authority结果存在，不能误称扫描结果交付。terminal/history=0、ACK=false，60次原渲染用于原frame/Camera pose检查，没有采集RGB或视频。

root pose/velocity业务写入、额外joint-state写入均0。Camera按原路径释放，simulation stop返回，资源释放不被解释为任务退役或业务完成。v2 raw、initial/last-good/last-observed均可读且无stale；原记录没有secondary诊断错误。原监督器仅逐行证据谓词误拒绝，物理记录本身完整。

## 8. CPU 与历史证据复用

| 本轮组 | 结果 | 性质 |
|---|---|---|
| `cpu_runtime_02` | 15方法/9子例PASS | 原canonical/control/native/geometry + 显式CPU物理夹具 |
| `cpu_entry_supervisor_03` | 15方法/34子例PASS | 实际new entry v2路径、canonical120/partial、保存异常隔离、监督字段/独立budget、CLI/Camera quota1接线 |
| `cpu_entry_supervisor_04 --offline-clock-only` | 4方法/12子例PASS | 本次原始JSON及float32时钟的限定修复反例；无重跑物理 |

入口组01的runner在平台探测阶段用过早的Popen防护拦截了Torch CPU导入的系统探测，未运行测试/App；修正CPU runner的平台缓存准备后，02为14/32 PASS。独立审阅补充了真实status/classification口径、跨row pre/post actual与完整clock、32/13精确pair计数，最终运行前03为15/34 PASS（13.873s）。运行后的04只覆盖受监督时钟修复影响的4/12（1.367s），未重跑全部旧资格。所有原日志保留。

`cpu_runtime_02`：**15方法/9子例 PASS**，0失败/错误/跳过，55.04s，源码hash前后一致。涵盖真实canonical facade/Host的10×D12非终态/livebinding、无任务完成/terminal/history/ACK、120后拒绝再推进；原integrator一次冻结/首位置previous/首速度0/连续120 commits；synthetic非零actual超过0.1°的新准入和旧默认0.1°拒绝；actual pre/post、来源/clock、trust/速度、自碰撞/地面/contact及步前剩余不足反例。

接触反例使用原0.10001N触发失败：实际fake physics推进5tick、完整transition0、partial5、last-good4、native observe4；第5tick contact FAIL，后续 geometry NOT_RUN，claim/binding保留，poison后current查询被拒绝，无补步。它验证canonical/原保护的接线语义，physical device/session由明确CPU double代替。

CPU实际执行 Host/facade/authority、CommandIntegrator、NativeBaseProvider/RootMotionWriter 及原 contact/geometry guard；原 `Cr12PoseControlSession` 的端到端调度由 FakeSession 代替，其源码顺序另作 AST 核查。fake plant 解析生成 native 形状数据，不模拟关节动力学，Camera pose reader 也用显式 fake seam。self 反例采用真实 collider 加刻意错误的相对 pose，只证明原守卫拒绝，不代表物理可达姿态。

首次 `cpu_runtime_01` 为14方法/9子例、2失败/1错误，保留原日志：一个测试错误期待“篡改调用者给出的margin应抛错”，实际helper安全重算；一个fake只移动provider clock而未移动同一FakeSim clock；一个断言把canonical `cumulative_failed_pairs`写为不存在的`failed_pairs`。修正夹具/断言并增加步前不足反例后复测上述最终组；没有为这三项改变生产物理判据。

原几何 12 方法/29 子例和路径 10 方法/11 子例 **直接复用，未重跑**。`R/accepted_cpu_reuse.json` 核对几何 37 项、路径 8 项实际源码/资产/历史输入，与原 PASS evidence 字节一致。CPU fake physics/native 和 synthetic 非零 actual 只证明接口/拒绝行为，不冒充真实非零运行、前一扫描末态继承或 PhysX 资格。

## 9. App、预算、命令与版本

本轮独立授权最多 2 次 App，初始 0/2；旧移动 4/4 耗尽账本只读。构造≤180s、所属树≤900s、业务≤120、warm2 单列，总受控≤122、最多10完整 D12。仅主执行者通过 owned-process supervisor 启动，子 agent 仅 CPU。首次构造失败且无有效物理数据允许同配置第二次；一旦完整窗口或真实物理首错即停止，不抽样挑选成功。

沿原 Windows GUI/D3D12/cuda:0/enable_cameras、external-forces-every-iteration、task-private 配置和原只读启动诊断。未切换 Vulkan/headless，未改驱动/DPI/分辨率/缓存/真实 user.config/installed 源码。无视频或重复 RGB。

版本实测：Python 3.10.20；Torch 2.5.1+cu121；Isaac Sim 4.5.0.0；Isaac Lab 0.36.23；NumPy 1.26.4；GPU NVIDIA GeForce RTX 4060 Ti，driver 610.60。包版本来自当前解释器 `importlib.metadata`，GPU/driver 来自 `nvidia-smi`，未将驱动 CUDA UMD 当作 Torch/Toolkit 版本。

以下为本轮已执行命令，工作目录均为仓库根；保留命令用于审查，不构成再次启动App的授权。前两组CPU的早期失败/修正运行使用相同入口及第8节对应输出目录。最终CPU、准备、唯一实际启动与离线复核命令为：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/run_runtime_cpu.py cpu_runtime_02
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/run_entry_supervisor_cpu.py --output cpu_entry_supervisor_03
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/freeze_attempt.py --attempt 1
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_transport_envelope_hold.py --prepare --attempt 1
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_transport_envelope_hold.py --run --attempt 1
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/run_entry_supervisor_cpu.py --output cpu_entry_supervisor_04 --offline-clock-only
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/offline_supervisor_recheck.py
```

owned supervisor实际创建的唯一子进程argv如下，换行仅为排版；通过原Windows准备另追加 `--/app/vulkan=false`，Kit副本实际Graphics API为D3D12：

```text
D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u
scripts/environments/run_cr12_transport_envelope_hold.py
--usd-path E:\Project\IsaacLab_HARL\source\isaaclab_tasks\isaaclab_tasks\direct\scan_mobile_manipulator\assets\rokeaCR12\derived\fixed_lift0_v1\usd\cr12_fixed_lift0.usd
--output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261012_cr12_transport_envelope_runtime\attempt_01
--device cuda:0 --external-forces-every-iteration on --enable_cameras --info
--integration-case cr12_transport_envelope_hold_m1n1_v1
--mobile-preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261012_cr12_transport_envelope_runtime\attempt_01\preflight.json
--gui-startup-diagnostics --mobile-startup-diagnostics
"--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261012_cr12_transport_envelope_runtime/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false"
```

| 实际尝试 | 构造 / 所属树墙钟 | 物理与进程 | 原监督及预算 |
|---|---|---|---|
| attempt_01，2026-10-12 09:34:22–09:35:21 +08:00 | 28.984s / 59.484s | warm2+120业务，10×D12；target PID33668 exit0，所属Conda PID21064 exit0；无超时、强杀或残留PID，console EOF | 原12/13、FAIL，监督exit1；独立额度0/2→1/2，旧4/4保持 |

本次构造成功，无startup native fault；不证明历史120×0窗口问题永久解决。App后仅限定修复监督时钟解释及相应CPU测试/runner，原物理模块/profile不动。运行时监督源码SHA256为 `d867433552ddb1c2919fa01f5e29106c59aea4f0c3a791349bce3f53c9b7f66b`；离线修复后为 `1ee4328fcc8d9d68092c5582a48606b53d3b5099637582bd39f883a99286c8d9`，原字节副本及补丁保留。独立审计隔离原完整逐行谓词，仅去除两条错误累计时钟表达式后，其余全部通过；未发现第二字段误判。

## 10. 分层边界与唯一后续建议

本轮实现、针对性CPU、一次真实静止窗口和限定离线修复已完成；runtime结果待GPT/用户审阅。完整120行支持 **CR12_TRANSPORT_ENVELOPE_STATIC_HOLD_PASS** 的有限物理分类，原supervisor仍为FAIL/exit1，离线13/13为单独证据。实际q_ref在初始化时为零，后续actual最大0.105235553°仍满足空间及原独立保护；不能由此声称真实非零初始姿态准入、前一扫描末态继承或任意姿态运输已获资格。

本轮只在两份导航增加当前状态并保留原历史文字。收口核对29资产、23 installed源码、96历史证据、真实user.config的hash/size/mtime、HEAD/index及旧4/4；本轮六份原始运行证据保持原hash。运行前15/34源码绑定到保留快照，当前15/9和限定4/12绑定当前源码。修改/新增Python语法与本报告及新增导航链接定向检查；核验结果见表中收口审计，未重跑历史资格。

收口命令：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/closeout.py cpu_runtime_02 cpu_entry_supervisor_04
```

**唯一后续建议：审阅本轮初始化范围内的静止包络结果、条件pre-step边界和离线监督修复。** 不追加App以填满额度，不从静止结果自动推进原0.3m/15°路线；本轮在此停止。

原生 pose-only root 移动的速度/状态一致性、C1/carrier、Camera 随动、导航后扫描、跨任务重新运输入口、蒙皮实体/现场地图、双机交通、baseline/训练/论文实验均未运行。本轮无 root pose/velocity 业务 setter、额外 joint-state 写入、回零/收拢/settle、PD 调参、包络扩张、checkpoint 或 Git 写操作。

## 辅助证据对应表

| 检查项 | 文件 | 用途及限制 |
|---|---|---|
| 基线及历史保护 | [baseline](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/baseline.json)、[收口审计](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/closeout_audit.json) | 既有源码/资产/installed/旧 raw/config/index，不代替运行资格 |
| 先验调用点表 | [call gate audit](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/call_gate_audit.md) | 改旧 Host 前保存，旧默认与新分支分开 |
| 显式 profile / runtime | [profile](../../../../../../../../scripts/environments/_cr12_transport_envelope_hold_profile.py)、[runtime](../../../../../../../../scripts/environments/_cr12_transport_envelope_runtime.py)、[interval](../../../../../../../../scripts/environments/_cr12_transport_envelope_interval.py) | 来源、一次冻结、实际 pre/post 与条件区间 |
| 入口及监督 | [entry](../../../../../../../../scripts/environments/run_cr12_transport_envelope_hold.py)、[supervisor](../../../../../../../../scripts/environments/supervise_cr12_transport_envelope_hold.py) | 原 Host、v2、自然退出及有限诊断语义 |
| 已接受 CPU 复用 | [reuse](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/accepted_cpu_reuse.json) | 字节绑定的旧 12/29 与 10/11，不另计新测试 |
| CPU最终结果 | [runtime 15/9](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/cpu_runtime_02/summary.json)、[运行前entry 15/34](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/cpu_entry_supervisor_03/summary.json)、[离线修复4/12](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/cpu_entry_supervisor_04/summary.json) | 当前源码与运行前快照的证据分列；CPU fake不代表PhysX |
| 唯一真实运行 | [原result](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/attempt_01/result.json)、[原监督FAIL](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/attempt_01/supervisor_result.json)、[逐tick raw](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/attempt_01/transport_envelope_ticks.jsonl)、[lifecycle trace](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/attempt_01/envelope_lifecycle_trace.jsonl) | 120真实actual与守卫、claim/live binding、退出；保留原classification |
| 命令及输入 | [command](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/attempt_01/command.json)、[preflight](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/attempt_01/preflight.json)、[独立授权](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/authorization.json)、[版本](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/versions.json) | 271直接输入、29资产、23 installed、固定profile及独立额度 |
| 实际数值与条件分析 | [runtime审计](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/runtime_audit_01.json)、[条件几何对账](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/geometry_runtime_analysis.json)、[独立审计](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/independent_runtime_review.json) | 真实120行统计与纯CPU/步间条件分列 |
| 监督误判及离线修复 | [时钟诊断](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/supervisor_clock_diagnosis.json)、[修复补丁](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/supervisor_clock_correction.patch)、[原监督字节副本](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/source_at_attempt_01/supervise_cr12_transport_envelope_hold.py)、[离线13/13](../../../../../../../../logs/scan_assignment/20261012_cr12_transport_envelope_runtime/repro/supervisor_offline_recheck.json) | 两处累计时钟容差、原hash/FAIL/exit1保留，无第二App |
