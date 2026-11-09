# CR12 Root–Body COM Twist：同 boundary 一次补读实施与有界取证

日期：2026-10-23。前轮 C 类设计及最终 03 候选已获本轮限定接受；本轮结果 **待 GPT／用户审阅**。本报告不签发用户或 GPT REVIEW PASS。

## 1. 九项直接回答

1. **hook 已实际接入。** 新显式 profile 为 `cr12_root_body_twist_reread_diagnostic_v1`。原一次 update、8 个首读 getter、独立 copy 和原 sample 保持；补读使用独立端口。旧 profile 默认关闭。
2. **首次触发在 fresh b=2 的 row919／completed921，t=7.675000400282443 s。** 首读完整 L0 `[1,7,6]` 的 42 个分量全部精确为零；R0 非零。触发域内此前 rows903…918 未出现精确数值分歧。
3. **R0、L0_AGV、L1_AGV、R1 如下表。** R1 精确等于 R0；L1_AGV 精确等于 L0_AGV，仍为零。没有补读后恢复一致。
4. **完整 L1 精确等于 L0，全部 7×6 仍为零。** retained root/link 返回 buffer 在补读前后均 `UNCHANGED`，地址各自相同、两区不重叠；原独立 sample 的前后 SHA 相同。
5. **实际只补读 link→root 各一次。** 各 attempted=1、returned=1、exception=0；原 owner、Stage/view、PLAY 和公共 clock 保持。额外 physics/update/control writes 均为 0；backend 内部更新代际仍 UNKNOWN。
6. **原 sample 继续在原门失败。** `PoseCheckError / MOBILE_NATIVE / root_body_twist_max_abs`，原 max-abs `0.00014909461606293917 > 1e-4`。该 source 为 PARTIAL；J getter 返回与独立 copy 已完成，本行后续 FK/J/瞬时 twist 一致性检查及 tracking、FD、加速度、pair、response、PARK 检查未执行，source receipt 未签发，未用补读替换首读。
7. **本次区分的是“两路各自重复稳定，彼此仍不一致”。** 本次固定补读不能消除分歧；可见首读副本未被补读覆盖。不能确定缓存或 sleep 根因、零值有效性、哪一路为真值，也不能证明 getter 内部无副作用。
8. **按原 source 首错停止，1/2 App，所属进程树 208.093/1800 s。** 922 physics=初始化2＋measurement919＋drain1。40 个所属身份全部自然退出0，force/残留0；关闭2.312 s。原 supervisor exit1 保留，App 主进程及 Conda exit0；`app.close` 返回未观察到，尾部 clock UNKNOWN。
9. **下一项最小动作是两 API 的 backend 更新／有效性契约取证。** 优先查清 root/link 返回是否属于同一 native 更新代际、全零 link 返回的有效性语义；本机实现不可见时准备这四包和对应调用身份供维护方审查。仅建议，不自动发送、运行、改阈值或选择 canonical。

六分量顺序为 `[vx, vy, vz, wx, wy, wz]`；前三列 m/s，后三列 rad/s。数值为实际 float32 返回转成 JSON 后的精确值，无显示取整后判等。

| 包 | vx (m/s) | vy (m/s) | vz (m/s) | wx (rad/s) | wy (rad/s) | wz (rad/s) |
|---|---:|---:|---:|---:|---:|---:|
| R0 | -2.6355968657298945e-5 | -2.185042467317544e-5 | -7.434829603880644e-5 | 7.209001341834664e-5 | -0.00014909461606293917 | -0.0001455172896385193 |
| L0_AGV | 0 | 0 | 0 | 0 | 0 | 0 |
| L1_AGV | 0 | 0 | 0 | 0 | 0 | 0 |
| R1 | -2.6355968657298945e-5 | -2.185042467317544e-5 | -7.434829603880644e-5 | 7.209001341834664e-5 | -0.00014909461606293917 | -0.0001455172896385193 |

**独立离线复核通过：`errors=[]`、`independently_verified=true`、`diagnostic_success=true`、`valid_failure_prefix=true`。** 诊断取证COMPLETE，原source PARTIAL／原业务FAIL；完整协议及PARK没有改成PASS。原自动复核曾因静态身份与带 PLAY 字段的观测身份 schema 不同而假拒绝；原文件完整保留，修正后的结论单独存储，详见第7节。

## 2. 范围、依据与必要性

唯一诊断设计依据为[前轮源码定位与最小补证方案](../20261021/CR12_ROOT_BODY_COM_TWIST_SOURCE_LOCALIZATION_AND_REPAIR_PLAN.md)第7—8节，最终候选为 `20261021_cr12_root_body_twist_diagnosis/repro/{twist_probe_candidate.py,check_candidate.py,cpu_results_03.json}`，39 项候选结果只作为行为参考。本轮未使用旧33项或02结果冒充最终依据。直接运行前置为[停车观察实施与有界报告](../20261021/CR12_TASK_STATION_PARKING_OBSERVATION_IMPLEMENTATION_AND_RUNTIME_REPORT.md)。

保留原 `1e-4` 比较的用途是获得不替换首读的诊断证据，并保持原消费者处置；不将这一容差认证为永久物理真值。新增精确不等仅是一次取证触发，不是新的 PARK 标准。owner/clock/Stage/view 检查用于限制同一合法 boundary；失效后停止后续读与原 guard，避免给无效 context 签资格。可选返回 buffer 不可用时允许 UNKNOWN，不作为额外准入门。

沿用原 M1N1、FIXTURE_ONLY、robot/task0、AGV 固定站位 `(0.3,0,0.053,π/12)` 和固定 Scanner 世界目标。N900、903 个 float32 目标、fresh 编译/准入、GPU dynamics/TGS、Fabric-off、CPU NumPy 单 simulation view、floating CR12、excluded fixed mount、原 carrier/PD/solver/物理参数均保持。没有增加 simulate/fetch/render、Lab reset、refresh/synchronize、wake、清速度或额外控制写入。

缩写：`E=scripts/environments/`，`Q=source/isaaclab_tasks/test/`，`R=logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/`，`A=logs/scan_assignment/20261023_cr12_root_body_twist_reread/attempt_01/`。任务准备跨过日期切换；尚未启动 App 时将本轮在制 repro 统一到23日，历史目录未移动。

## 3. 正式实施

| 文件／位置 | 实际变化 |
|---|---|
| `E/_cr12_mobile_native.py` | 新 opt-in 短时保留原返回引用；原 getter 顺序与独立 copy 保持。boundary 结束释放引用。 |
| `E/_cr12_mounted_numpy_adapter.py` | 显式启用、原 getter durable 引用、独立诊断 native 端口及计数；不复用覆盖业务 packet/cache 的路径。 |
| `E/_cr12_root_body_twist_reread.py` | 一次锁存、首读先保存、固定 L→R、立即 copy、异常值显式保存、context 与精确逐分量比较；不授 source 资格。 |
| `E/_cr12_task_station_planar_runtime.py` | 完整首读与前置独立检查后、原 writer 前调用；COMPLETE 用原 sample 判定，PARTIAL 保留 guard NOT_RUN；同 boundary 停止与 finally 释放引用。 |
| `E/_cr12_task_station_planar_supervision.py`、`E/_cr12_root_body_twist_reread_supervision.py` | 从原 raw 重建事务与原检查结果；诊断与原完整协议分开，原失败与 partial 不被补读恢复。 |
| `E/_cr12_root_body_twist_reread_profile.py`、`E/run_cr12_root_body_twist_reread.py`、`E/supervise_cr12_root_body_twist_reread.py` | 显式新 profile、薄入口和独立2-App/1800s额度；复用原 physics/owned supervisor 循环。 |
| `E/_cr12_task_station_planar_contract.py`、`E/_cr12_acceleration_diagnostic_contract.py`、`E/_cr12_task_station_planar_handoff.py` | 新 profile 注册、继承加速度/停车观察处置；无触发完整终点仍允许原无控制权限分析。 |
| `E/supervise_cr12_carrier_poisson_reference.py`、`E/_cr12_role_aware_closeout.py` | 新 profile 的既有派发、预算、启动恢复及关闭注册。 |
| `Q/test_cr12_root_body_twist_reread_{capture,runtime,supervision,registration}.py` | 实际直接端口的短 fixture 与反例。 |

原 `_check_spatial` 与 `_check_base_motion_limits` 相对本轮保存的 before image，AST 均完全相同。原 root/body 算术和后续瞬时 twist 未改。生产代码不导入日期 repro；没有复制 physics 循环或轨迹生成器。

诊断只在 rows903…1023 启用；有限、合法 shape/映射的原 COM 六向量首次精确不等即锁存，±0相等，容差内差异也触发。不等待全零或越过 `1e-4`。诊断无论完整、异常或少读一路均不重启。None、非数组、错 shape、NaN/±Inf 先保存实际返回/标签；第一路失效不调用第二路。异常后仅对已复制值进行 `CPU_RECOMPUTED` 比较，失效 context 后不再读活 buffer。

## 4. CPU 验证及普通修正

| 阶段 | 结果 | 范围 |
|---|---|---|
| App前 `cpu_reread_01.json` | **28方法／63子例 PASS**；source hashes unchanged | 4个新Q模块，短初始化、局部触发片段、一次endpoint fixture；AST/py_compile、入口导入、旧默认及预算检查。 |
| 退出后 `cpu_reread_02.json` | **9方法／23子例 PASS**；source hashes unchanged | 仅监督测试类；含新增静态/观测身份 schema 正例与3负例。没有把重复测试相加为独立覆盖。 |

两个正式 CPU 记录的 App/CUDA/physics 均0，设置 native import barrier。原 guard AST 不变。没有运行1023行完整 synthetic、旧65方法大套件、旧254MB raw 或关闭专项。开发时还做了 capture9、runtime8、registration3、监督8及旧adapter默认2方法的局部检查；正式覆盖以上表及其 method_ids 为准，不叠加计数。

实施中保留三项普通错误及修正：

1. no-trigger readonly analysis 两处仍硬编码旧 profile；改为已验证的 request profile，新旧单终点 fixture 同时通过。
2. 新 reviewer 初次短测试把初始化参数 `get_coms` 算进 source 八项组；改为明确保留 sync 前参数 COM，并独立核对每个 source 的一次 update 与原8 getter顺序。
3. 真实运行后 reviewer 对 static identity 与 observed identity 误作整字典相等；只修监督 schema 比较及定向Q，详见第7节。没有物理重采。

最终03候选的39项行为迁移为分层测试，**不是39项逐项等量复跑**。部分旧输入变体未重新逐项测试；runtime触发段采用短局部 fixture，部分 pair/response/PARK 使用受控替身。CPU不能证明 native freshness、getter无副作用或真实异常复现；真实结论来自本次App及其独立raw复核。

## 5. 实际触发、四包和 buffer

原顺序为：`update_articulations_kinematic` 一次 → root transforms → root velocities → link transforms → link velocities → COM → q → dq → J → 原 copy/sample/clock核对。mounted几何/contact、passive controller和原drive target检查先完成，再进入诊断；没有延迟已经发现的独立硬失败。

本次 raw 定位：

| 事件 | journal sequence | 事实 |
|---|---:|---|
| 原 root getter | 58897 | R0，float32 `[1,6]`，24 bytes |
| 原 link getter | 58899 | L0，float32 `[1,7,6]`，168 bytes |
| 原独立 native sample | 58907 | 原八项首读及copy已完成 |
| 诊断 begin／buffer前快照 | 58943／58944 | 完整R0/L0、原refs、mapping及待检查状态先durable保存 |
| link attempted／returned／context | 58945／58946／58947 | L1立即copy，保存后验证 |
| root attempted／returned／context | 58948／58949／58950 | R1立即copy，保存后验证 |
| 诊断 end／独立native计数 | 58951／58952 | COMPLETE；两路各一次 |

映射为 `/World/CR12/agv`、`link_1`…`link_6`，body indices `[0,1,2,3,4,5,6]`、AGV index0；world COM，native articulation view `0x16b5e03b370`。owner token/accepted sequence 均921，公共clock为pre=post=921、pending0、OUTSIDE_STEP、event_sequence1842。begin及两次调用前后 context 相同；这是外部采样边界证据，不是隐藏backend更新代际证明。

完整 `L0[0,:,:] = L1[0,:,:] = 0_(7×6)`；全部42个分量精确为0，所有7个body都保存于 `A/reread_projection.json`，未只取AGV一行。比较结果：

| 比较 | 精确相等 | 线部分量 max-abs (m/s) | 角部分量 max-abs (rad/s) |
|---|---|---:|---:|
| R0−L0_AGV | 否 | 7.434829603880644e-5 | 0.00014909461606293917 |
| R1−L1_AGV | 否 | 7.434829603880644e-5 | 0.00014909461606293917 |
| R1−R0 | 是 | 0 | 0 |
| 完整L1−L0 | 是 | 0 | 0 |
| L1_AGV−R0 | 否，逐分量为R0的相反数 | 7.434829603880644e-5 | 0.00014909461606293917 |

原混合六分量 max-abs 为 `0.00014909461606293917`，argmax=4/wy，该分量单位rad/s；它不是L2范数，不能把六分量统一标作m/s。

root buffer地址 `1560940866048`，strides `[24,4]`；link地址 `1560940533600`，strides `[168,24,4]`。各自原返回、补读返回及前后 retained-buffer快照地址相同；两块内存不重叠。前后复制值均与原独立副本精确相等。sample前后SHA为 `0265bac103a88e07d04aa2bfe8c933f3fccbfab6f9775946c38215bb75bc9d40`。不能排除快照间短暂改写后恢复；本次没有观察到最终buffer改变或sample污染。

## 6. 原业务判定与覆盖

原 sample 的 root/body position/rotation 检查先通过，随后 COM max-abs 原门失败，异常类型、category/details均保留。writer计数中 identity由920增至921，root_body/FK/J/instantaneous_twist保持920；没有通过第二份值补发receipt。921次source acquisition=920完整source＋末次PARTIAL。诊断COMPLETE与原业务FAIL同时成立。

| 项目 | 本次覆盖／结果 |
|---|---|
| 触发状态／事务 | OBSERVED／COMPLETE |
| 原首读一致性 | 原1e-4门 FAIL；真正首错 `root_body_twist_max_abs` |
| 原 source／完整协议 | 最后source PARTIAL；完整1023协议未完成 |
| 输入提交／消费 | 903 attempted、903 returned、903原合格消费；异常提交0 |
| MOVE、固定中央witness、任务站位 | 原row903到位记录PASS；中央4行通过 |
| 站位误差 | AGV位置 `2.957502366159663e-7 m`、旋转 `3.536510642177788e-6 rad` |
| 停车观察 | rows903…918，16合法点／15完整停发区间，跨度 `0.12500000651925802 s`；PREFIX_ONLY |
| 原固定PARK | 0/16完整合格；root线速度1/16、角速度0/16；carrier线/角各16/16；NOT_ESTABLISHED |
| 加速度模型 | 918有效interval，MOVE rows695/723两次DEVIATION；row919 UNKNOWN，不补值 |
| snapshot／preview | 未导出／NOT_RUN；不为此继续至1023 |
| 实际arm／Camera／Host／MRTA／learning | 未进入，控制权限NONE；不授安全停车或消费者接管 |

加速度两次原值分别为 `0.1030393947562796`、`0.10447541006365692 m/s²`，原比较值 `0.10120000000000001`，按已审策略记录后继续；本轮没有退回加速度超界即停。PARK四项速度不合格仍有限观察；真正停止来自独立source首错。

原八项source getter仍各921次；业务COM为922次，因为另有初始化参数COM一次。原update为921次。额外link/root getter在独立诊断计数中各1，总新增2，不伪造两份source。唯一业务写为903个计划carrier target；joint targets、controller commit、q_ref freeze、root/joint state或velocity、force、wake及其他额外写入均0。

## 7. 独立复核、离线修复与原记录保留

自动监督原文件 `A/supervisor_result.json` 保留：classification=`MILESTONE_STOP`、supervisor_exit_code=1；其最初 `transfer_validation.errors` 为 `Diagnostic context is not the actual admitted owner/Stage/view/PLAY boundary`，当时诊断投影标为未独立验证。不能只引用runtime的COMPLETE跳过这次失败。

检查raw后确认：诊断scope.owner与 `sequential_legacy_entry` 的全部字段相等，view相等；后者的观测identity带 `playing:true`，而静态 `runtime.identity` 按原schema没有playing字段。修复只在新reviewer中逐项绑定静态identity原字段，并独立要求观测PLAY=true；完整owner、clock、view比较保留。新增合法schema正例和playing false／Stage改变／owner identity改变负例。修复前helper字节副本和原artifact哈希保存在 `R/reviewer_before_offline_fix.py`、`R/offline_repair_before.json`。

App使用CPU01冻结源码；退出后仅修改reviewer及对应Q。CPU02与离线复核不能冒充一次新的runtime验证。原 `preflight/result/probe_result/supervisor_result/reread_projection`、raw及ledger不覆盖。

离线复核的独立文件为 `A/offline_review_01.json`。复核耗时377.125s，无App或physics；`errors=[]`，诊断 `independently_verified=true / COMPLETE / CAPTURED`，`valid_failure_prefix=true`，920完整source及末次PARTIAL成立。原包与sample对应、范围内首次精确分歧、L→R顺序和立即copy、相同owner/context、零新增physics/update、原首错及完整有效前缀均复核通过；`zero_forbidden_writes=true`，原raw SHA与保护文件哈希一致。`task_station_planar_protocol=false`保持，其他15项completion检查为true。原自动监督中的假拒绝不被覆盖，原业务FAIL也没有改为PASS。

本次完整raw为254571504 bytes、58962行；SHA256 `7a9f01a694fe19f4042f83e33ec1a33ce6a936eab34214403d162d10aa5cc432`。compact sealed prefix至seq58955／254434789 bytes，随后136715 bytes为既有收口尾部。小型四包投影只读取本次raw末4 MiB；它用于方便查看，不替代完整raw独立复核。未重新解析前轮254MB raw。

## 8. 额度、关闭与保护

| 限制 | 实际 |
|---|---|
| App≤2；累计所属树≤1800s | **1 App／208.093s**；不用第2槽 |
| constructor≤180s | 13.500s |
| stopped Stage≤120 outer／120s | 11／9.031s |
| PLAY≤2400 outer／360s | 922／181.015s |
| 每App所属树≤900s | 208.093s |
| closing≤60s，含于树预算 | 2.312s；force0 |
| init≤4／measurement≤1023／drain≤4／total≤1031 | 2／919／1／922，started=completed，pending0 |
| source≤1027／carrier targets≤903 | 921／903 |
| 诊断额外getter≤2／physics=0／update=0 | 2／0／0 |

40个所属身份：CORE8、AUXILIARY30、UNKNOWN2，全部自然exit0。CORE_NATURAL_EXIT_PASS、RESOURCE_CLOSEOUT PASS，残留0、force0。原App退出没有要求继续生产资格；supervisor exit1仍反映完整业务未通过。`app.close`调用已观察，返回未观察到，post-close clock UNKNOWN；不为此启动关闭专项。自动退出后的首次CPU postprocess用时62.782s，独立于已结束的所属进程树预算；离线复核耗时另存自身字段。

保护仅覆盖直接相关资产30、installed22、历史artifact/报告15、真实user.config、AGENTS、HEAD/index。允许的生产/Q变化与两个导航文件单列；未恢复既有dirty/untracked，未改installed/DLL/系统设置。HEAD保持 `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index保持本轮baseline。最终保护检查见 `R/final_integrity.json`，任务内源差异见 `R/implementation.patch`。无Git add/commit/tag/push/reset/restore/clean。

## 9. 解释边界与下一步

本次支持：在这一个合法boundary和固定一次L→R补读内，两路返回各自重复不变，而root/body COM分歧持续；先前的“仅首读暂零、紧接一次补读即可一致”未在本次成立。原独立copy、sample和可见buffer前后稳定；因此不能用本次补读给原source恢复资格。

本次不支持：选择任一路为canonical或ground truth、宣称native读取全面可信、确认缓存/sleep根因、宣布ROOT_BODY_FIXED、PARK恢复或实际arm可使能。公共clock和身份一致无法证明backend内部缓存代际一致；getter内部刷新或其他副作用仍可能存在。

下一步最小建议为针对这两API的backend更新与返回有效性契约检查：识别是否有可读证据把root/link速度绑定到同一native generation，并解释全零link返回状态。若源码不可见，可准备本次四包、descriptor、mapping、clock和原refs的最小材料供维护方审查。本轮不自动发送材料、增加App、再读一轮、改变sleep/阈值/轨迹或部署重复读取恢复。

历史保持独立：前轮c1…920精确相等，旧c921完整link全零/root非零；旧row919 PARTIAL、16点/15区间PREFIX_ONLY、PARK未建立、snapshot/preview NOT_RUN、两次加速度DEVIATION及旧App01构造FAIL/App02自然退出事实不回写。本轮同数值复现与新补读证据不改变历史分类。

## 10. 实际命令与证据入口

工作目录 `E:\Project\IsaacLab_HARL`；所有Python通过固定Conda环境并使用 `-X utf8 -B`。本轮完整主要命令如下；这些是已执行记录，不是额外App授权。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/run_cpu.py 01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/prepare_reread.py --attempt 1 --reason logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/attempt_01_reason.json --cpu logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/cpu_reread_01.json
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_root_body_twist_reread.py --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/project_reread.py attempt_01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/run_cpu.py 02 test_cr12_root_body_twist_reread_supervision.RereadSupervisionTests
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/offline_review.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/save_patch.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/protect_scope.py --final
```

| 结论／检查项 | 文件位置 | 定位 | 用途及限制 |
|---|---|---|---|
| 四包／完整7×6／buffer／原事件refs | [reread_projection.json](../../../../../../../../logs/scan_assignment/20261023_cr12_root_body_twist_reread/attempt_01/reread_projection.json) | vectors、full_arrays、events、buffers | 本次raw尾部精确投影，不另生native资格 |
| 修正后独立复核 | [offline_review_01.json](../../../../../../../../logs/scan_assignment/20261023_cr12_root_body_twist_reread/attempt_01/offline_review_01.json) | review、outcome、repair、original_artifacts_unchanged | 只复核已封存数据，无新App |
| 原运行、错误与关闭 | `A/result.json`、`A/probe_result.json`、[原supervisor_result.json](../../../../../../../../logs/scan_assignment/20261023_cr12_root_body_twist_reread/attempt_01/supervisor_result.json) | MOBILE_NATIVE、first_failure、role_counts、deadline_evidence | 原自动复核schema失败仍保留 |
| 原始全部事件与封存 | `A/probe_trace.jsonl`、`A/entry_trace.jsonl` | seq58897…58962、原prefix SHA | 本机大raw；含原失败与收口尾部 |
| App前CPU／修复后CPU | [CPU01](../../../../../../../../logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/cpu_reread_01.json)、[CPU02](../../../../../../../../logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/cpu_reread_02.json)，对应txt | method_ids、source hashes、原guard AST | synthetic与离线软件检查，不证明native真值 |
| 冻结输入与额度 | `A/preflight.json`、`A/command.json`、本任务ledger；`R/authorization.json` | 新profile、limits、源码/资产/环境绑定 | 只消耗本轮1个App |
| 源差异与保护 | [implementation.patch](../../../../../../../../logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/implementation.patch)、[final_integrity.json](../../../../../../../../logs/scan_assignment/20261023_cr12_root_body_twist_reread/repro/final_integrity.json)；`R/before_sources/` | 本轮允许变化、历史/资产/installed保护 | 不覆盖既有dirty/untracked |

`logs/`证据及Kit日志主要为本机材料，不能假定新checkout自动包含。Kit副本位于 `A/kit_20261023_094027.log`。本轮完成诊断后停止，真实结果等待审阅，不自动进入下一实验。
