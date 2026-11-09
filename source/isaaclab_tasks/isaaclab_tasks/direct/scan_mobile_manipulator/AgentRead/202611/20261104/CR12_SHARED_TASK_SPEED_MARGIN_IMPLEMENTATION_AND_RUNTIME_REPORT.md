# CR12 共享任务规划速度裕量：正式实施与唯一有界运行

本报告形成于 2026-11-04。本轮前置设计已获用户/GPT限定报告级接受；原设计报告形成时的待审文字保持。本轮实现及新增结果待用户/GPT审阅，不自行签发 REVIEW PASS。

**本轮正式实施、启动前定向 CPU 和唯一 App 已完成；完整四任务闭环未建立。** 新运行越过旧 c758 移动失败位置，记录三个 C、delivery/RGBA/两类逐请求退役各三次；r0 的共享 t0 尚在运输时，c3261 原 1 秒 handoff 合同拒绝继续。独立单遍复核又在封存尾部发现过期 prefix，整体 verified/complete 均 false。资源合同 PASS、41 个实际所属身份自然退出；PHYSICAL_STOP 仍 STOP_UNCONFIRMED。两项必要离线修补另列 CPU 证据，均未获新 native 验证；不启动 App2。

## 1. 九个直接问题

| 问题 | 本轮回答 |
|---|---|
| 1. v2 改了哪些接口，v1 怎样保持？ | 固定 policy、v2 profile、薄 entry/监督接入 compiler、scenario 执行身份、runtime/native/arm、review、预算/H；旧 v1 默认及冻结任务字节保持。启动绑定遗漏与封存修补单列版本。 |
| 2. 规划值、actual 门、推导域是否分开？ | planning=0.08356571126164536 m/s；actual 原 root link-origin 3D 范数严格门 0.10000500000000001 m/s。条件界仅适用主动消费，非动力学保证。 |
| 3. 每段实际 M0、量化、N/targets 与原检查？ | 四段 N/targets=1885/1888、900/903、943/946、3409/3412；实际 M0 平移范数约0.336、0.336、0.605、1.107 μm，均在510 μm域内。量化及分项见第7节；t0只消费619项。 |
| 4. 是否越过旧断点并完成后续任务？ | 是，当前新运行形成三个 C，包含 r1 的同 App 续程；但第四任务和完整闭环未完成，旧超界样本仍拒绝。 |
| 5. t0、单C、idle、第三请求覆盖？ | t0由r0合法认领；请求分配[2,2]，完成[1,2]；r1完成后19 idle ticks。第三请求 RUNTIME_NOT_EXERCISED。 |
| 6. 四C、delivery、退役、数据与唯一ACK？ | C/delivery/RGBA/Camera退役/adapter退役各3；ACK=0，无自动R/rollback/补帧。四任务成功未建立。 |
| 7. 新H指标及局部时钟？ | H=117.50000612810254 s；Tobs=27.158334749750793 s；makespan/AUC_H=null。已闭合scope使用真实wall/outer，t0 request和idle缺end保持null。 |
| 8. 首错metric/actual/threshold/phase？ | M2_HANDOFF_NOT_ESTABLISHED，m2_current_boundary_handoff，c3261；原异常不带numeric details，metric/actual/threshold=null。r0运输、r1 idle；不能伪报速度超界。 |
| 9. 独立复核、额度、资源与停止？ | 唯一App已耗用，owned1611s；唯一全流遍历尝试因Wrong raw prefix sequence终止，完整review未通过。41身份自然exit0，外层exit1，资源PASS；STOP_UNCONFIRMED。 |

## 2. 范围、输入与唯一实质变化

仓库 `E:/Project/IsaacLab_HARL`，固定 Python `C:/isaacenvs/isaac45_harl/python.exe`，Conda `D:/miniconda3/Scripts/conda.exe`。本文缩写：

- `E/` = `scripts/environments/`；`Q/` = `source/isaaclab_tasks/test/`。
- `G/` = `logs/scan_assignment/20261104_cr12_shared_speed_margin/`；`R/` = `G/repro/`；`A/` = `G/attempt_01/`。
- `R_plan/` = `logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/`。
- `D/` = `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/`。

直接授权为用户附件 `C:/Users/33506/.codex/attachments/7f9f9315-9052-44bf-b6a5-468179795b37/Pasted text.txt`。新 profile 为 `cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2`，policy 为 `active_consumption_linear_margin_v1`。冻结 E1/M2/N4、共享 t0、五个合法 pair、quota [2,3]、nearest/resolver/authority/D12 与控制数学不变。

场景完整文件 SHA256 为 `4e6663fec01814a0bcf56da8c9487e7e2f2941fc9d3189732bd16298e8c0b6ea`。四个 goal 的原始 little-endian float64 字节另按其声明 SHA 核对；目标、mask、站位未改。旧共享 v1、分区 M2、mobile profile 文件均与本轮起点相同。

唯一执行时间律变化是 N 的线速度分母及其相应 cap/累计预算/H。没有将 0.1 m/s 重新解释为经过硬件标定的安全极限。本轮保留 actual 门是已审有限实验选择。

```text
h_native = 0.008333333767950535 s
L_max = 0.00051 m
E_obs = 0.00006100051 m
e_q = 4.131962794519593e-7 m
native_FD_linear_bound = 0.0017 m/s

planning_v_max = (0.1 + 5e-6) - 0.0017 - 2*(E_obs + e_q)/h_native
               = 0.08356571126164536 m/s

N = max(900, ceil(max(900*h_native,
                     1.875*d/planning_v_max,
                     1.875*abs(shortest_dyaw)/0.15) / h_native))
targets = N + 3
```

量化 AGV 区间的推导上界为 `planning_v_max + 2*e_q/h_native = 0.08366487836354186 m/s`；没有把理想峰值错误地用作所有量化 packet 的统一门。没有迭代加 N、加 epsilon 或调 planning_v_max 搜寻通过值。

policy SHA256：`5256a75ff0d82a81ef1e3f2494483570f5d6b348ed2ea0efc0decdb7427d93ea`。v2 execution-contract SHA256：`6144e84f7d43715d067ea6657d2b1cfb0e3fb5fcd29b09a389b28716eac8aa04`。

原 `_cr12_mobile_native.py` SHA256 为 `11feafc1fa90c53aa53bc3c47ab50428990aa6010f61771fabd30f0f16a82d8e`，与起始值相同。触发量仍为 `float(np.linalg.norm(sample['root_link_velocity_w'][:3]))`，WORLD articulation root link origin；阈值仍由原 `.1` 与 `5e-6` 相加得到 `0.10000500000000001`，拒绝条件仍为 `not math.isfinite(value) or value > threshold`。没有换 COM、滤波、裁剪、isclose 或改成 DEVIATION。

## 3. 正式接口与约束用途

| 接口/文件组 | 变化及用途 |
|---|---|
| 新 `_cr12_planning_speed_margin_policy.py` | frozen dataclass 只接受完整获准参数；完整精度公式、单位、hash、适用域与 excluded phases 持久关联。禁止任意速度参数和未知 profile。 |
| `_cr12_shared_task_scenario.py`、新 `_cr12_shared_speed_margin_profile.py` | scenario 仍描述原任务字节；显式 execution profile/policy 与 `execution_contract()` 描述版本化执行预算。v1 默认及 identity 字典保持，v2 缺 policy 即拒绝。 |
| `_cr12_task_station_planar_contract.py` | 正式显式 `planning_policy` 参数；v2 必须匹配 scenario。N 仅换线性分母；同一个 N900 也检查 policy/hash。保存实际 A0/B0/M0、domain、route cap、N、quantization、witness、原检查。 |
| runtime/native/control、acceleration、arm/mounted/sleep 消费者 | 精确注册 v2；fresh、route equality、后续编译都传同一 policy。source/joint/getter/lifetime 上限从明确版本读取；原 phase、控制器身份与连续性保留。 |
| numeric/full review 与 evaluation stream/reducer | 按 raw 的 v1/v2 身份重建，不能用最新参数解释旧 raw；v2 校验 profile/policy/dt/H/metric schema。独立诊断只读已复制值，并分开 acquired、accepted、active、域外。 |
| 新 entry/监督 helper、run-group、原 carrier supervisor、role closeout | 复用原循环；明确 1 次/13000 s，entry/constructor 错误也无第二槽。原角色退出和先保存 owned facts 的顺序保持。 |

启动时相对任务起点，实际改动为 **21 个既有生产文件、2 个既有 Q、5 个新生产文件、5 个新 Q**；不是相对 Git HEAD 认领整个 dirty 工作区。两个既有 Q 只增加可选 scenario/begin fixture 参数，默认仍为旧行为。完整直接清单与逐文件差异在 `R/protection_prelaunch01.json`、`R/implementation_delta_prelaunch01.diff`；新文件名称见第 9 节命令和第 11 节证据表。运行后必要离线修补另列，不能冒称已由本次App运行。

每段 M0 的 `norm(M0[:3,3])<=0.00051 m` 是本次条件推导的输入域：来源为已审 root/AGV、mount 与传播位置界，只适用于当前路线冻结关系，不是新增全局姿态或精确零速要求。无法建立该域时按原输入错误路径收口，不使用 M0=I 或历史 M0。量化坐标域仍是原声明的 4 m 域。

主动消费两端独立检查包括 root/AGV≤10 μm、AGV 与 carrier@M0≤50 μm、carrier 与消费 packet≤1 μm/1 μrad，以及同点 native-root 与 actual-root FD≤0.0017 m/s。最后重复 packet 仍在主动域。总 `response.passed` 不是速度门必过的前提；无提交观察、arm、capture/OFF、idle 不获得该规划界保证，但继续执行原 actual/source/几何检查。

## 4. 首错保真与启动前 CPU

`ReferenceRuntime.fail` 先保存原 category/where/type/message/clock，再调用可选 copied-details hook。无 hook 的旧运行类保持原记录。M2 只从当前 Python 副本保存 metric/actual/threshold、单位/比较语义、失败 slot/phase/binding、current/previous source、route 与 carrier before/return 原子 writer receipt；不增加 getter、scene update 或失败后的 native 调用。

不可序列化、循环或非有限详情保留类型/representation 或 `invalid_float` 标签，同时独立记录 secondary；不覆盖首错，不把 NaN/Inf 变成 0。真正 deferred `_flush_deferred` 路径也进入父类 hook。失败时后续检查没有执行的部分保持 UNKNOWN，离线计算不补签 source receipt。

| 最终启动前结果 | 独立方法数/子例 | 实际耗时 | 范围 |
|---|---:|---:|---|
| `policy_cpu_01.json` | 4 / 未单独累计 | 68.151577 s | 2 个原 v1 重建、28 个正式 v2 编译；公式/身份/非法域。 |
| `cpu_budget01.json` | 2 / 17 | 0.0 s（计时分辨率） | 13 边/10 合法次序，v1/v2 预算重算。 |
| `cpu_runtimefinal01.json` | 9 / 5 | 12.078 s | 新 entry 短链、原 actual 边界、首错/secondary、source/contact、arm/continuation/第三 quota、120 观察分支。 |
| `cpu_evalfinal02.json` | 9 / 11 | 52.110 s | policy/H/schema 拒混、独立重建、末 D12、partial、fresh 无 Kit 进程、短记录同流复核。 |
| `cpu_rootfinal02.json` | 6 / 9 | 0.109 s | 一槽/13000 s、旧默认、授权身份拒混、无恢复、真实监督 persistence 的合成进程失败路径。 |

共 30 个不同顶层方法。中间 `eval01/horizon01/policy01/entry01/final01`、`runtime03/phase01`、`root01/final01` 与最终结果重叠，不累加。所有最终记录 errors/failures 为空；“已列源码 hash 稳定”不等于动态导入覆盖完备，例外见下一节。

两个保存的实际 c2 初态使用保存初速：r0 原 N1576/targets1579，新 N1885/targets1888；r1 原/新均 N900/targets903。28 个候选输入为这两个实际输入加 13 边名义/原容差见证的 26 个合成输入；后者初速明确为零。正式目标 SHA、A0/B0/M0、量化、Aq/Wq/Log、首 packet、重复、station、中央 witness 和 fresh residual 与已审 oracle 相等。唯一有意 metadata 差异是原候选按边 tight cap，正式使用获准统一 first/later cap3630/3413。测试不调用 dated AST 实现；这些有限输入不是整个连续输入域的证明。

短 entry CPU 真实走 `run_shared → run_multi_robot_baseline → runtime/profile → owner/main → fresh plan/消费`，只替换 App/Stage/plant/Camera 设备端口；c4 注入合成速度 `0.20000000300185009`，由原 `MOBILE_NATIVE` 门拒绝，保留阈值 `0.10000500000000001`，c3 accepted/c4 rejected 和原子 target 引用。独立 reviewer 重建两段同 policy 的短记录。这是合成失败路径证据，不是 native 成功。

arm Q 通过正式 adapter/session 和真实 prediction；continuation Q 以明确声明的完成状态输入验证一条反馈、retarget、第三 quota 和最后 command 边界，不冒称省略的前两任务已执行。phase-only Q 使用正式编译的 route count，检查原 callback 在 count、count+119、count+120 与 later count 的分支；已接受的 source/geometry 是显式合成输入，不声称补跑整条运输或 120 区间。

两个 1175 D12 用例通过原业务 authority：最后合法块 C4 优先成功；未完成则准确 H 截断，没有伪 C/release/ACK。它们没有跑 14100 个物理控制步骤或 8798 长集成。fresh CPU 子进程导入实际新 entry 和 review，无 `cpu_support`/测试 namespace 预载、无 Kit 初始化。

修复历史：首次 runtime Q 对 tuple clock 试图原位赋值而 FAIL，属于新测试构造错误；改为构造替代 clock 后复测通过，原 `cpu_runtime_01.log` 保留。编写期间的 CPU 汇总两次按真实 source hash 漂移拒绝旧结果；父 hook 最终版本稳定后重新执行 rootfinal02/evalfinal02，不回写旧 PASS。交叉检查补齐 v2 `metric_schema` 缺失/错误拒绝，v1 默认保持。

## 5. 启动直接源绑定遗漏及其处理

启动后只读审计发现 `_cr12_arm_positioning_contract.py` 没有进入 `A/preflight.json.direct_input_sha256`，也未进入五份最终 CPU source map。它是实际 active Arm 消费者：runtime `_complete_source_receipt` 用 `__import__` 取得 `ACTIVE_SOURCE_CHECKS` 并执行 `active_source_receipt_metrics`。不能从未列 map 推断未执行。

原因是 repro CPU collector 在测试前采集 `paths=sources()`，测试后只重哈希同一集合；测试中首次动态导入的模块被遗漏。launch direct-input union 继承了该缺项。

该文件起始 SHA 为 `c6fafb1113d0ef55320fc16f4056b5bd9ad0adeaa2a3024b04ddd2980f5699f9`，运行版本 SHA 为 `1cad9f6074156da96b8df0f5d9978930c226b03336bd2b283606558ba9ddd9f0`。启动前 `R/protection_prelaunch01.json` 已独立记录该变化，文件记录时间为 21:03:14.453 +08，早于 21:04:37 启动；运行中复查相同。这是既有独立保护证据，不能补称 startup/CPU maps 当时已覆盖它。

运行期间未改冻结源码、preflight、CPU 报告或账本。owned及独立review结束后，新监督helper将该动态Arm合同显式列入REQUIRED和CPU输入；repro collector改为前后模块集合的并集，并单独记录after-only模块，不能将其冒称有测试前哈希。正式Q在测试前显式导入Arm合同。

最终稳定源码的`cpu_bindingpostfinal03.json`：2方法/8子例、0.125 s、PASS；检查v2/v1每机command与row末边界及+1拒绝、真实`_complete_source_receipt`首active签发、错误加速度引用拒绝且不发source、transport必须有carrier_response。此项是合成copied sample的CPU证据，原native Arm使用的合同源码本身未在此修补中修改。Arm文件在前后map均相同；旧停车profile只在测试中导入，已明确列为after-only，因此`source_before_coverage_complete=false`，不掩盖剩余覆盖边界。bindingpost01/02亦保留：02将异常断言收紧为原ReferenceFailure/category，03在封存修补稳定后重跑相同两方法；不累加。

修改前运行版本保存于`R/post_owned_before/`和`post_owned_binding_before.json`。原五份启动CPU、174项preflight及唯一App仍代表当时版本；本补丁不会追溯修复它们的绑定声明，也未再次启动App。

## 6. 本轮固定额度与评价口径

| 项目 | 授权上限/约定 |
|---|---|
| owned | 1 次；单次/累计13000 s，无 App2、免费预热或旧余额继承 |
| 构造/Stage/PLAY/closing | 180 s；120 s/120 outer；12500 s/19144 outer；60 s含在owned内 |
| Camera初始化 | 每机30 s/120机会；两个产品/设备 |
| 请求 | 各ordinal5000 s；quota[2,3]且总唯一任务4 |
| 请求局部 | position960；capture600 tick/60 s；OFF240 tick/30 s；ordinary1800；tail含最后反馈≤12区间/10 s；post-position outer1200 |
| 全局 | 初始化4；业务14100；D12 1175；source/scene14104；source rows28208；physics14108含drain≤4 |
| carrier | first3630/later3413；每机[7043,8563]；耦合10453，不能把个体最大值相加 |
| 各类joint setter/commit/feedback | 每机[12093,13077]，含transport/hold/idle |
| target getter | 每机每类[26201,27185]；两机两类106772；无诊断额外轮询授权 |
| Camera业务 | query/OFF/opportunity每机[2400,3600]，四请求耦合各4800；最多4 ON/OFF/RGBA/逐请求退役；两设备最终release |
| RGBA | 4份未压缩合计4915200 B仅为成功路径数据量；不补空图或复制旧帧 |
| 评价时间 | logical dt=1/120，业务最大117.5 s；native h如上，H=117.50000612810254 s |

未全完成且提前停止时 makespan 与固定 H AUC 保持 null/right-censored，另报 Tobs、已完成前缀与前缀面积。提前 C4 可按原数学约定吸收 C=1 至 H，不增加 physics 区间。旧 H=105.8000055179 s 和旧 null 结果保持，不能跨 profile/H 宣称 nearest 算法提升。

## 7. 本次真实执行、独立复核和分层结果

以下均分清entry summary、单遍解码缓存、有限行投影及完整验收。全流未通过并不抹去已认证前缀内的三次C，但这些局部事实不能升级成四任务实验PASS。

### Source、business、D12 的不同末端

entry physics started/completed=3261，pending=0；initialization=2，measurement=3259，drain=0。runtime last_observed/last_accepted 同为 c3261，native 时间 `27.175001417286694 s`；两个 slot 的 failure-context `source_accepted=true`。这是 handoff/持久 release 未闭合，不能套用“末 source 被速度门拒绝”的口径。

business origin 为 c2，`(3261-2)*h = 27.158334749750793 s`；已计 3259 个 business intervals。完成的 D12 为 271，故 metrics `lifecycle_counts.business_intervals=3252`，另有第 272 个 open block 的 7 个 interval。三者都保留，不把 3252 改成 3259 来掩盖边界差异。第 272 块已经 begin，最后决策 source=c3254；未 finalize，未产生 terminal ACK。

### 四条真实 route 的缓存摘要

以下 d、dyaw、duration 是实际 route 编译结果，不是 completed 实际路径。submitted/returned/accepted consumption 在这四条 route 上三数相同；第三列为 route baseline source step。

| Robot→Task | 首次/续程 | baseline c | N | targets / measurements | d (m) | dyaw (rad) | plan duration (s) | 已消费 / targets | route 状态 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| r0→t1 | 首次 | 2 | 1885 | 1888 / 2008 | 0.700000314415 | 0.200000000000 | 15.708334152587 | 1888 / 1888 | numeric route complete；后续有 C。 |
| r1→t2 | 首次 | 2 | 900 | 903 / 1023 | 0.300000314415 | 0.200000000000 | 7.500000391155 | 903 / 903 | numeric route complete；后续有 C。 |
| r1→t3 | 续程 | 1658 | 943 | 946 / 946 | 0.350000205636 | -0.399998613406 | 7.858333743177 | 946 / 946 | numeric route complete；后续有 C。 |
| r0→t0 | 续程 | 2642 | 3409 | 3412 / 3412 | 1.265899134017 | 0.600001389519 | 28.408334814943 | 619 / 3412 | incomplete；c3261 仍 ROUTE。 |

后两条续程没有在 plan 中增加首次的 120-step observation。t0 当前 619 个消费只覆盖其早期片段，不能从该段峰值推出完整 t0 路线已满足速度包络。

| Route | 已观察 actual 速度峰 (m/s) | 峰值 c | 原门余量 (m/s) | active 离线 predicates pass / fail / unknown | active 之外 source |
| --- | ---: | ---: | ---: | ---: | ---: |
| r0→t1 | 0.084084042045 | 954 | 0.015920957955 | 1888 / 0 / 0 | 752 |
| r1→t2 | 0.075535771606 | 455 | 0.024469228394 | 903 / 0 / 0 | 753 |
| r1→t3 | 0.083937181905 | 2129 | 0.016067818095 | 946 / 0 / 0 | 657 |
| r0→t0，前 619 消费 | 0.029487391225 | 3260 | 0.070517608775 | 619 / 0 / 0 | 0 |

这里 observed/active/accepted 的峰值在各 route 缓存中相同，均发生在 active consumption，原门为未修改的 `0.1 + 5e-6 m/s`。诊断 errors=0/native_operations=0/raw_decodes=0；这些是对 copied source 的离线统计，并非连续时间或未来动力学保证。route 的 observation 生命周期延伸到下一 route 或停止，故 r1→t3 的 outside-active 657 含 positioning、capture、OFF、completion hold 和最后 19 个 idle source；不把它们算成 active 裕量验证。

### Claims、三个 C、idle 与第三请求

| Decision block / source | 本次有效决策行 | 新 claim | 既有强制延续 |
| --- | --- | --- | --- |
| 1 / c1 | r0、r1 | r0→t1 claim0；r1→t2 claim0 | 无。两行同 claim token 不能误作同 binding。 |
| 139 / c1658 | r1 | r1→t3 claim1 | r0 继续 t1。 |
| 221 / c2642 | r0 | r0→t0 claim2 | r1 继续 t3。 |

累计 3 个 decision-valid windows、4 个 valid rows、4 个 claims、3 个实际 solver/provider calls；proposal/effective conflict pairs 均 0，no-claim-with-legal-candidate=0，resolver-rejected-valid-raw-rows=0。272 个 begin windows 内 538 个 forced continuation rows、2 个 forced other rows。forced rows 不增加 solver calls。

| C 的 robot/task/claim | source c | native absolute (s) | business-relative (s) | authority receipt | Camera/adapter |
| --- | ---: | ---: | ---: | ---: | --- |
| r1/t2/claim0 | 1658 | 13.816667387262 | 13.800000719726 | 138 | 各 retired=true。 |
| r0/t1/claim0 | 2642 | 22.016667814925 | 22.000001147389 | 220 | 各 retired=true。 |
| r1/t3/claim1 | 3242 | 27.016668075696 | 27.000001408160 | 270 | 各 retired=true。 |

缓存metrics 的 unique_tasks=[1,2,3]，task completion rate=0.75，per-robot=[1,2]；3 delivery/3 artifact/3 distinct pixel hash/3 camera retirement/3 adapter retirement。artifact 存在及哈希不等于本次缓存归约做过图像内容复核。

末状态 t0 归 r0，r1 binding=null、IDLE_MAINTENANCE；r1 idle=19 ticks=`0.15833334159106016 s` 的 native interval 时间。task0 未完成，最后 authority outcome terminated=false/truncated=false，terminal ACK=0。两个 robot 均 requests_started=2，`third_mobile_request_exercised=false`；第三请求额度只经过 CPU 验证，本真实 App 没触及，不能宣称真实第三请求成功。

### 指标与三种时钟

| 量 | 缓存值 | 范围/限制 |
| --- | ---: | --- |
| Native h | 0.008333333767950535 s | 审核所用物理间隔。 |
| Logical dt | 1/120 s | 与 native h 分开。 |
| 预先固定 H | 117.50000612810254 s | 14100×h；不是此次观测时长。 |
| 已观测 business native 时间 | 27.158334749750793 s | 3259×h；相同 interval 的 logical 时间是 3259/120 s。 |
| makespan / terminal ACK 时间 | null / null | 未 all-C/未 ACK，不补成最后 C 时间。 |
| 最后C / delivery / 逐请求retirement时间 | 分别为27.000001408159733 / 27.000001408159733 / 27.000001408159733 s | 本次恰在同一source boundary；三个字段独立记录，均相对business origin，不是资源关闭wall。 |
| normalized AUC over H | null | `UNKNOWN_UNOBSERVED_FUTURE`，statistical_tail_s=0。 |
| observed area / observed AUC | 4.668750243494287 s / 0.17190856090825407 | 仅观测窗归一化，不能与完整 H AUC 混用。 |
| 原 metrics episode_success | null | 未合并资源；全程 independent semantics 也未成立，不改写原件。 |
| 原 metrics resource status | UNKNOWN | supervisor 的资源 PASS 另列，不覆盖原 metrics。 |
| solver wall | 0.0006101 s | 3 calls：199200、133500、277400 ns。 |
| solver process CPU / calling-thread CPU | 0 / 0 s | 各自时钟观测值；短调用零增量不是零计算成本证据。 |
| Playing wall | 1584.359 s | entry 的工程 wall，不是 sim makespan。 |
| Owned process tree wall | 1611.000 s | supervisor owned-tree，含启动/退出。 |
| Postprocess wall | 288.110 s | owned remainder=[] 后发生；不含最后 supervisor JSON/ledger 写入。 |
| 唯一全流遍历尝试 wall | 286.047 s | 在seal校验失败处停止；包含在postprocess范围，不能再与其相加。 |

`timing.process_costs={}`；不将未填工程值偷偷改填到原 metrics。local wall、provider wall/CPU、sim/logical 时间分列，避免相加产生伪 makespan。

| Robot/task/claim | request wall s (ticks) | position wall s (ticks) | capture wall s (ticks) | OFF wall s (ticks) | completion-tail wall s (ticks) |
| --- | ---: | ---: | ---: | ---: | ---: |
| r1/t2/0 | 720.516 (1657) | 279.625 (600) | 0.594 (1) | 13.375 (30) | 0.875 (2) |
| r0/t1/0 | 1232.344 (2641) | 326.204 (600) | 0.750 (1) | 16.015 (30) | 0.438 (1) |
| r1/t3/1 | 848.687 (1584) | 337.594 (600) | 0.750 (1) | 16.250 (30) | 3.593 (7) |
| r0/t0/2 | null，缺 matching end | 未观察 | 未观察 | 未观察 | 未观察 |

最后 r1 idle local wall 同样为 null，`MISSING_MATCHING_END`；总 missing_clock_starts_or_ends=2。request wall 包含其子 scope，而且不同 robot 并发，不能跨行或与子 scope 求和当作整次 wall。表内 ticks/outer_updates 在各完整 scope 相同；不以 wall/dt 反推步数。

### Cost 与实际路径的范围

| Robot | policy Euclidean cost (m) | 完整 planned route length / duration | accepted business prefix translation (m) | prefix abs yaw (rad) |
| --- | ---: | ---: | ---: | ---: |
| r0 | 2.095414936543 | 1.965899448431 m / 44.116668967530 s，2 routes | 0.756520991550 | 0.226729293003 |
| r1 | 0.630050659180 | 0.650000520051 m / 15.358334134333 s，2 routes | 0.650212993854 | 0.599993868265 |

policy cost 来自 decision 时 copied Scanner WORLD 的欧氏距离，plan length 是 AGV route d；这两种 m 不应直接互代。planned route 汇总包括尚未走完的 t0 全程计划。actual 数值只覆盖 c2..c3261 的 3260 个 source rows，missing_adjacent_pairs=0；两个 robot 的 accepted/acquired 末端均 c3261。

原字段 `status=OBSERVED_COMPLETE_SOURCE_WINDOW` 只描述这个 business window；`path_value_scope=ACCEPTED_BUSINESS_SOURCE_PREFIX`。两个 robot 的 `full_attempt_translation_m` / `full_attempt_abs_yaw_rad` 均 null，`full_attempt_path_status=UNKNOWN`，reason=`WHOLE_ATTEMPT_PHYSICAL_PATH_NOT_ESTABLISHED`。初始化/退出路径与全流完整性都不能由当前 prefix 数值补齐。m/rad/s 不相加，原 `scalar_m_plus_rad_plus_s=null` 保留。

### 资源退出的独立结论

supervisor `resource_closeout_pass=true`、`process_exit_pass=true`、all_owned_processes_exited=true、all_processes_natural_exit=true，41 个 owned processes 分为 CORE=9、AUXILIARY=30、UNKNOWN=2；UNKNOWN 也自然退出，remaining_owned_pids=[]。无 timeout、无 termination request、无 forced termination；conda_exit_code=0、target_exit_code=0，而 **supervisor_exit_code=1**。

资源 `simulation_stop_status=PASS` 与协议 `physical_stop=STOP_UNCONFIRMED` 都保留，它们不是同一判据。app_close_returned=NOT_OBSERVED。supervisor passed=false、experiment_evidence_status=FAIL_OR_INCONCLUSIVE、advance_allowed=false，classification=BOUNDED_ATTEMPT_CLOSED；shared evaluation/multi-robot baseline 均 NOT_ESTABLISHED。

唯一 App 已耗用，remaining app slots=0；虽然预算账面 remaining cumulative tree=11389 s，也不能据此追加第二 App。资源自然退出不能修复 raw-prefix/owner/handoff 失败，也不能擦除已有三条 C 的缓存记录。


Camera主动设备release记录为`NOT_EXECUTED_OWNER_NOT_RELEASED`，是调用关闭检查时owner尚未释放的事实；后来退出不能回填该调用。逐请求Camera退役3次与设备最终release是不同层。simulation stop requested/returned/stopped-event observed=true，source退出清理RETURNED、subscriptions/views/tensor恢复/release记录为true；Fabric恢复按IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF合同未执行。保留资源合同PASS与这些业务清理缺项，不合并成完整成功。

### 实际计数与额度

| 项目 | 实际值 | 本轮固定上限/成功要求 |
|---|---:|---:|
| App/剩余槽 | 1/0 | 1 |
| physics / init / business / drain | 3261 / 2 / 3259 / 0 | 14108 / 4 / 14100 / 4 |
| source boundaries / scene同步 / 两机source行 | 3261 / 3261 / 6522 | 14104 / 14104 / 28208 |
| 完整D12 | 271，另有open block7个interval | 1175 |
| carrier r0/r1/联立总 | 2507 / 1849 / 4356 | 7043 / 8563 / 10453 |
| 每类joint setter/commit/feedback r0/r1 | 1251 / 2236 | 12093 / 13077 |
| 每类position/velocity target getter r0/r1 | 4512 / 5497 | 26201 / 27185 |
| 两机两类target getter总数 | 20018 | 106772 |
| Camera graphics queries r0/r1/总 | 2 / 4 / 6 | 2400 / 3600 / 4800 |
| Camera OFF outer readback r0/r1/总 | 31 / 62 / 93 | 2400 / 3600 / 4800 |
| Camera OFF opportunity r0/r1/总 | 30 / 60 / 90 | 2400 / 3600 / 4800 |
| RGBA / C / delivery / Camera退役 / adapter退役 / ACK | 3 / 3 / 3 / 3 / 3 / 0 | 4 / 4 / 4 / 4 / 4 / 1 |
| constructor wall | 9.125 s | 180 s |
| stopped Stage wall / outer | 8.671 s / 11 | 120 s / 120 |
| PLAY wall / outer | 1584.359 s / 3261 | 12500 s / 19144 |
| closing wall | 6.484 s | 60 s，含于owned |
| owned tree wall | 1611.000 s | 单次/累计13000 s |

joint两种setter的attempt/return、proposal/commit/actual feedback按机计数均相同，不把它们相加冒称不同physics。getter包括source及joint检查，未增加诊断原生轮询。三份RGBA各shape=[480,640,4]、未压缩总3686400 B；文件/像素hash及保存验证是artifact证据，本轮未额外作图像内容质量判定。请求局部wall/outer在前表按已配对scope给出，未闭合t0/idle保持null。

### 每段实际输入、量化和独立分项

下表由一次review缓存和四条精确引用route行生成。它们都在已认证checkpoint seq468993/byte1898034989之前；全流后缀完整性仍未通过。A0是AGV、B0是carrier；完整4×4姿态、M0、source引用及policy身份保存在`R/current_route_inputs_01.json`，不以报告舍入值重新编译。续程M0旋转不等于I，实际编译保留原矩阵。

| Route | B0 WORLD xyz(m) | A0 WORLD xyz(m) | 量化位置/角误差(m/rad) | packet AGV线速度峰(m/s) | Aq线/角预算 |
|---|---|---|---|---:|---|
| r0→t1 | (-0.10000000149, -1.25, 0.0529999993742) | (-0.100000314415, -1.24999988079, 0.0529999732971) | 6.2129540443e-08 / 1.31257799629e-08 | 0.0835561687898 | 0.0401647029731 / 0.0321728837548 |
| r1→t2 | (-0.10000000149, 1.25, 0.0529999993742) | (-0.100000314415, 1.25000011921, 0.0529999732971) | 5.50759422802e-08 / 1.27370806124e-08 | 0.0749999201976 | 0.0545780110331 / 0.0480212009994 |
| r1→t3 | (0.200000330806, 1.25, 0.0529999993742) | (0.199999794364, 1.24999976158, 0.0529998540878) | 3.15940651663e-08 / 1.22016636378e-08 | 0.0835096672115 | 0.0565084768193 / 0.0648901145457 |
| r0→t0 | (0.600000321865, -1.25, 0.0529999993742) | (0.599999308586, -1.25000035763, 0.0529997348785) | 6.57394325286e-08 / 4.76514291914e-08 | 0.0835545464117 | 0.0328423448818 / 0.0317856832172 |

四段compiler输入域通过，carrier XYZ全序列在原4 m域，M0杆臂在0.00051 m域；原float32速度/Aq/Wq/Log/首packet/重复/固定站位与中央线角witness检查均由正式compiler及review重建。表中packet AGV线速度对照量化区间上界0.08366487836354186，而不是误用理想planning峰值。固定站位结果在此为计划终点检查，不能据此称未完成t0已经物理到站。

| Route | M0平移向量(m) / 范数(m) | root/AGV最大(m) | 传播最大(m) | 消费位置/角最大(m/rad) | native−FD最大(m/s) |
|---|---|---:|---:|---|---:|
| r0→t1 | (-3.12924385071e-07, 1.19209289551e-07, -2.60770320892e-08) / 3.35875776277e-07 | 1.46000966e-07 | 2.43154083144e-06 | 0 / 7.49342651818e-09 | 0.00074295075419 |
| r1→t2 | (-3.12924385071e-07, 1.19209289551e-07, -2.60770320892e-08) / 3.35875776277e-07 | 1.33280037493e-07 | 2.39155445935e-06 | 0 / 7.358236076e-09 | 0.000715562312861 |
| r1→t3 | (-5.73115140678e-07, -1.27091551283e-07, -1.4528632164e-07) / 6.04748991019e-07 | 1.33280037493e-07 | 1.7602351707e-06 | 0 / 7.4557038876e-09 | 0.000604322814851 |
| r0→t0 | (-1.06413053208e-06, -1.49191676568e-07, -2.64495611191e-07) / 1.10661188951e-06 | 1.33280037493e-07 | 2.03048922821e-06 | 0 / 5.85124446117e-09 | 0.000450799831793 |

位置两端上限依次为10 μm/50 μm/1 μm，消费角1 μrad，FD差0.0017 m/s；表取相邻两端的较大值，不用含actual速度门的总response.passed作循环前提。t0的统计仅619个实际消费。原数值review前缀两机各3261 source checks、first_failure=null；不能将尾部未完成的owner/handoff当成完整review通过。

首次两段各有120观察interval，然后实际600 positioning反馈；续程r1→t3为946 transport hold、600 positioning、1 capture、30 OFF、7 completion hold，随后19 idle。r0→t1的completion hold为1，r1→t2为2。观察/arm/capture/OFF/idle仅执行原保护，不适用主动裕量推导。

### 分层最终结论

| 层 | 本轮判定与范围 |
|---|---|
| PLANNING_POLICY_INTEGRATION | 正式接线及启动前CPU完成；4条native route持有v2 policy。启动动态绑定缺项已披露，后补metadata修复只获CPU证据。 |
| ACTUAL_SPEED_GUARD_UNCHANGED | 源码hash相同；门内/等/外及旧c758拒绝CPU通过；本次已解码数值前缀无actual超界。 |
| ACTIVE_CONSUMPTION_MARGIN_PREMISES | 1888/903/946/619个已观察消费区间独立分项成立；域外、未执行未来及连续时间无保证。 |
| ROUTE_EXECUTION | 三条运输完成；r0→t0为619/3412 partial。 |
| POST_ROUTE_AND_ARM_EXECUTION | 三次position/capture/OFF/正常C前链的缓存证据；t0 arm未进入。 |
| SHARED_TASK_LIFECYCLE | 4 claims、3 C、3 delivery、两类退役各3、ACK0；整体未完成，第三请求未实测。 |
| CAMERA_AND_ARTIFACTS | 两设备初始化，3 fresh RGBA及OFF/逐请求退役；不是4任务或扫描质量证明。 |
| EVALUATION_METRICS | 同流归约算术一致，H身份正确；右删失，makespan/AUC_H=null。原episode_success=null；另存的R/evaluation_closeout_attempt_01_01.json合并资源事实后为false，未改原件。 |
| INDEPENDENT_REVIEW | 未通过：Wrong raw prefix sequence；全流verified=false/complete=false，owner/handoff在遍历截止处未闭合。 |
| RESOURCE_CLOSEOUT | PASS：实际41身份自然exit0、无force/残留；外层监督exit1、app.close返回未观察。 |
| PHYSICAL_STOP | STOP_UNCONFIRMED；没有补发归零/清速度/wake或重PLAY。

## 8. 首错、封存尾部、离线处理与保护

### 原始运行首错

`result.json.runtime.first_failure`：category=`M2_HANDOFF_NOT_ESTABLISHED`，where=`m2_current_boundary_handoff`，type=`ReferenceFailure`，message=`Current native callback/source/durable release did not arrive within original owner wait`。clock pre/post3261、pending0、OUTSIDE_STEP、native27.175001417286694 s。原异常details与metric_contract均null：这是原1秒handoff合取谓词未按期成立，不存在可据此填写的速度metric/actual/threshold。不能把null解释为通过或日志丢失。

failure_context保存r0的task0/claim2/ordinal2，slot ROUTE、execution TRANSPORT_JOINT_HOLD，route_start2642，619次已提交/返回/消费；最后target index618在c3260提交，before/return原子refs468851/468852，当前source ref468959。r1是IDLE_MAINTENANCE、无active binding、ordinal2，source ref468960。两个source_accepted=true属于失败记录时复制的状态，不能倒推1秒截止时所有handoff条件已成立。

原handoff要求current clock/source、pending/phase、owner/lock/busy释放、同clock durable release、callback outer匹配和accepted/entry/exit序列同时成立；等待与close共享原deadline，未扩大1秒。`_owner_wait_timeout`仍取1秒与其余scope剩余预算的最小值；缓存未保留本次waited_seconds/deadline，所以不能报告实测恰好1.000秒。最终summary的entries=exits=last_exit3261同样只说明后来释放，不证明截止时ready；具体耗时组件的根因未由现有信息唯一确定。

可核对journal顺序为：468894 outer_return→468896 wait_begin→468958 source_boundary→468987业务interval→468988 TIMEOUT→468992首错→468993 next_update_blocked；之后才有468999 legacy_exit与469001 callback_released。这里只证明记录先后，不能据此唯一归因到getter、磁盘、线程调度、Camera或动力学。

`REFERENCE_CONFIGURATION_NOT_ESTABLISHED/main_abort`（Entry closing without a completed probe）和`NATIVE_PHYSICS_ERROR/native_logger`（Subscription cannot be changed during the event call.）保持secondary事实；有限尾部还保存`OBSERVATION_CONTRACT_NOT_ESTABLISHED/sequential_legacy_callback`，不把后续错误覆盖原首错，不将它们无证据归为同一根因。entry顶层failures=[]与嵌套runtime first_failure并存，不以空数组签成功。

### 唯一独立遍历及有限尾部诊断

资源退出/attempt_end在先，单遍review在后。transport成功处理的前缀计数为468994行/1898035702 B，整个遍历尝试用时286.047 s；raw实际1904713477 B。review又读取下一seal行并在校验时停止，因此上述counter不是实际I/O总量上限。seq468995的`probe_sealed`引用prefix seq468993、byte1898034989，而它之前实际已有seq468994、byte1898035702，差1行/713 B，报`Wrong raw prefix sequence`。review的`file_sha256=57d3c713423d54db16ce4b71d7184e53f2b87d830f99b8d9929d8f9bfa9c2806`只对应成功处理前缀，**不是整份raw的hash**。

成功checkpoint最高seq468993、byte1898034989，prefix SHA `82fc936e99167e032287665e9ebf988e7a83ed9489cc6063cccf0377aba6df24`；四route、三C和c3261 source均在其中。transport integrity/semantic=false，native numeric局部prefix_verified=true/complete=false；这些层不可互相替代。

没有再跑一次全流。报告按既有offset只提取4条route行、4860568 B，不复制targets数组；另从review中断位置读取6677775 B的当前尾部做诊断。尾部实际存在seq468999 `sequential_legacy_exit`及469001 `m2_callback_released`，所以review的Unpaired owner/Unclosed handoff只是其截止窗口未闭合，不能解释为raw根本没有后来exit。尾部行投影不构成第二次全流认证，原报告、raw与账本未改写。

### 离线修补与版本

动态Arm合同绑定修补及2方法CPU见第5节。源码显示封存的runtime锁与writer锁分开：summary内的cached raw_prefix形成后、真正seal追加前可能已有另一次durable append。该机制与本次1行错位一致；尚未独立识别那行所属线程或完整调度因果，更不能借此宣称已修复原handoff首错。

必要离线修补仅3个生产文件：`_cr12_compact_evidence.py`增加显式`write_probe_seal`，在同一个writer锁内取得实际前缀、绑定copied probe并同步append/fsync；原普通write行为保持。`run_cr12_carrier_transfer.py`将原写闭包委托给正式`_write_runtime_evidence`，仅compact/MULTI_ROBOT_BASELINE封存分支采用新API，compact文件使用返回probe。`ReferenceRuntime.seal`识别明确typed receipt，内存sealed_probe也保存同一probe。writer临界区不取得runtime/recorder锁、不调用用户回调，compact写在锁外；这只保证prefix/append原子性，其余summary字段仍是原快照语义。

`Q/test_cr12_atomic_probe_seal.py`经`cpu_sealpost01.json`：4方法/2子例、0.1709999999984575 s、PASS，66份源码前后相同、after-only为空。确定性交错穿过真实base seal→M2 emit→正式entry写入→writer/compact，验证raw/compact/内存probe一致；另测writer临界区阻止插入、原reviewer仍拒绝stale prefix、raw与compact IO故障保留原首错且stop仅一次、writer poison及旧默认。只读新建微型SYNTHETIC journals，transport integrity测试无semantic sinks，明确不等于业务review。

运行版本的3份byte-exact快照及launch hash在`post_owned_seal_fix_before_01.json`；新hash/diff在`post_owned_seal_fix_01.json/.diff`。其中compact writer与carrier entry是本轮额外2个既有生产文件，parent runtime原已修改；最终合计**23个既有生产、2个既有Q、5个新生产、6个新Q**。新2+4方法为独立离线CPU，不将原30方法冒称在所有最终源码上完整重跑。修补状态均为`POST_OWNED_RUNTIME_NOT_REVALIDATED`，原App raw/preflight/CPU/失败报告不回写，无新的native调度/关闭延迟证据。

### 保护范围

`R/protection_final01.json`为PASS/errors[]：检查230项直接输入、获准既有文件byte-exact before、4个历史raw的stat、HEAD/index及明确追加的运行版本快照。25个既有生产/Q变更与2个导航变更单列，其余直接输入保持。HEAD=`b8c04d87db4eb720e845b4ebe794761f44d59ea5`；index SHA=`b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`，均与起点一致。历史raw内容读取/重hash为0，未重跑历史review。运行中监视每次至多读取当前raw尾部1MiB，不据此签独立通过；唯一遍历尝试与上述有限投影另列。

TASK_PROGRESS修改前完整字节归档SHA=`e00bcd093825946aa364e8d9b9e641f60443d93b25bc5c033bdf749343476728`，现正文以原字节内容为后缀；REPORT_INDEX只改当前CR12主题引言。`navigation_closeout_01/02.json`记录一次Windows文本写入导致CRCRLF的发现及修复；重构原索引两行后SHA与起点相同，证明无关段落原字节保留。初次最终保护工具因未识别extension04的独立before路径报错，记录在`protection_final01_error.json`；修正工具读取显式manifest并保留最早起点SHA后PASS，不改原快照或执行结果。局部链接和定向diff检查通过，不做全目录链接审计。

无安装/系统/资产/真实用户配置/Git写操作，无恢复checkpoint或扩大实验。最终版本与原结果不变性另由`R/final_closeout_verification_01.json`记录；这是直接输入核验，不是新增native或整流复核。

## 9. 实际命令

所有命令在仓库根执行，固定前缀为：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B
```

正式 compiler/policy（接上述前缀）：

```text
source/isaaclab_tasks/test/test_cr12_shared_speed_margin_policy.py --original-extract logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/route_input_extract.json --candidate-oracle logs/scan_assignment/20261104_cr12_linear_speed_contract_review/repro/single_margin_candidate_cpu.json --output logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/policy_cpu_01.json
```

其余最终 CPU（每行分别接固定前缀）：

```text
logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/run_cpu.py budget01 test_cr12_shared_speed_margin_budget
logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/run_cpu.py runtimefinal01 test_cr12_shared_speed_margin_runtime.SharedSpeedMarginRuntimeTests
logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/run_cpu.py evalfinal02 test_cr12_shared_speed_margin_review
logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/run_cpu.py rootfinal02 test_cr12_shared_speed_margin_supervision.SpeedMarginSupervisionTests
logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/build_preflight.py cpu_rootfinal02.json policy_cpu_01.json cpu_evalfinal02.json cpu_budget01.json cpu_runtimefinal01.json --label final01
scripts/environments/supervise_cr12_shared_speed_margin.py --run-group E:/Project/IsaacLab_HARL/logs/scan_assignment/20261104_cr12_shared_speed_margin --attempt 1 --prepare --preflight-input logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/preflight_input_final01.json
```

唯一实际启动命令为：

```powershell
& 'logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/launch_owned_attempt.ps1' -Attempt 1
```

该脚本用 `Start-Process -WindowStyle Hidden` 持有 supervisor Conda launcher 的句柄并记录真实 exit；它实际调用固定前缀加 `scripts/environments/supervise_cr12_shared_speed_margin.py --run-group E:/Project/IsaacLab_HARL/logs/scan_assignment/20261104_cr12_shared_speed_margin --attempt 1`。监督器子命令完整 argv 与 Windows command line 在 `A/command.json`，包含 CPU Tensor frontend、GUI/D3D12/GPU0、Camera、task-private user config、原 startup tokens；不改变设备/renderer 配置。

关闭后实际执行的离线命令（分别接上述固定Python前缀）：

```text
logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/merge_evaluation_closeout.py --attempt 1 --label 01
logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/extract_current_route_rows.py
logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/diagnose_current_seal_tail.py
logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/run_cpu.py sealpost01 test_cr12_atomic_probe_seal
logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/run_cpu.py bindingpostfinal03 test_cr12_shared_speed_margin_supervision.SpeedMarginSupervisionTests.test_dynamic_arm_contract_binding_and_exact_receipt_limits test_cr12_shared_speed_margin_supervision.SpeedMarginSupervisionTests.test_real_first_active_receipt_and_transport_checks
logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/check_protection.py final01
logs/scan_assignment/20261104_cr12_shared_speed_margin/repro/verify_final_closeout.py cpu_bindingpostfinal03.json cpu_sealpost01.json
```

首次route投影脚本因整体review不完整而在打开raw前拒绝；改为只允许既有成功checkpoint以内的明确route offset后提取四行，原全流失败不变。首次和后续操作均未形成第二次native/full-raw验证。

## 10. 结论边界与下一步

新规划时间律在本次实际消费前缀中与原actual门兼容，原失败位置已越过，并完成三个正常任务，包括一条同App续程。这是有限native进展；第四任务未完，原1秒handoff失败、封存integrity失败及未确认物理停止使完整baseline仍NOT_ESTABLISHED。

本轮唯一尝试已耗尽。所需实施、定向CPU、一次fresh、独立遍历尝试、失败保真及报告已交付，结果待用户/GPT审阅，不签发REVIEW PASS，不启动第二App或下一episode。后续若研究handoff时序或验证离线修补，需要新的明确任务；本轮没有调planning_v_max/N公式/PD/阈值筛成功，没有random、多seed、多场景、训练/checkpoint、实体设备或学习效果主张。

## 11. 辅助证据对应

`logs/` 下证据为本机运行材料，不暗示新 checkout 自动包含；不复制整套源码或 raw。本报告正文给出结论，以下文件用于核验。

| 检查项 | 仓库根相对位置 | 关键字段/用途与限制 |
|---|---|---|
| 起点与保护 | `R/baseline.json`、`baseline_extension_01/02/03.json`、`protection_prelaunch01.json` | 授权直接文件、before/current SHA、历史 raw stat、HEAD/index；非全仓库存。 |
| 任务相对源码差异 | `R/implementation_delta_prelaunch01.diff` | 仅本轮获准既有文件相对起始快照；新生产/Q在E/Q。 |
| 正式编译与预算 | `R/policy_cpu_01.json`、`cpu_budget01.json` | 2旧+28新正式编译、13边/10order；不是 native。 |
| runtime/review/监督 CPU | `R/cpu_runtimefinal01.json`、`cpu_evalfinal02.json`、`cpu_rootfinal02.json` | 最终不重叠方法范围、具体合成 seam、版本 map；动态绑定遗漏另列。 |
| 启动身份 | `R/preflight_input_final01.json`、`A/preflight.json`、`A/command.json` | 原始版本、policy/H、预算、授权、direct inputs和实际argv；禁止回写。 |
| 当前 raw | `A/probe_trace.jsonl` | 本次原始单流；唯一review因seal prefix错误未通过；旧raw不读取。 |
| 实际执行与独立review | `A/result.json`、`m2_independent_review.json`、`review_result.json` | 原handoff首错、已解码数字/业务前缀、global integrity失败；原件保持。 |
| 指标与资源合并 | `A/evaluation_metrics.json`、`R/evaluation_closeout_attempt_01_01.json` | 原null与新join false分开；H/右删失/各时钟及路径范围。 |
| 实际资源退出 | `A/attempt_end.json`、`supervisor_result.json`、`R/supervisor_01_exit.json` | 先保存owned后review、41个真实identity/exit、owned1611s、外层exit1。 |
| 有限新raw投影 | `R/current_route_inputs_01.json`、`seal_tail_diagnosis_01.json` | 四条实际plan输入和有限suffix；不是第二次全流review。 |
| 离线修补/CPU | `R/post_owned_binding_before.json`、`post_owned_seal_fix_01.json/.diff`、`cpu_bindingpostfinal03.json`、`cpu_sealpost01.json` | 两类必要修补与2+4短CPU；本次App没有运行修补后版本。 |
| 最终保护/导航 | `R/protection_final01.json`、`navigation_closeout_01/02.json`、`final_closeout_verification_01.json` | direct输入、旧raw stat、HEAD/index、字节归档及局部链接；非全仓库存。 |
| 辅助实现说明 | `R/report_notes_policy.md`、`report_notes_runtime.md`、`report_notes_evaluation_cpu.md`、`report_notes_integration_audit.md` | 实现分工和核验定位；主报告已整合关键结论，不要求读者拼接。 |

前置主报告：[线速度合同与规划裕量审查](CR12_LINEAR_SPEED_CONTRACT_AND_PLANNING_MARGIN_REVIEW_PLAN.md)、[旧共享任务运行报告](CR12_SHARED_TASK_SCENARIO_AND_EVALUATION_ENTRY_RUNTIME_REPORT.md)。旧结果及其待审标签不回写。
