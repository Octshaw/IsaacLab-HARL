# CR12 Mounted Passive Settling Window — 60-step Observation and Readiness Persistence

日期：2026-10-19。新结果 **PENDING_GPT_USER_REVIEW / MILESTONE_STOP**；没有自行标记 REVIEW PASS。前轮 Scheme C 四样本 native target 取证已获用户限定接受，旧合同、结果与预算不回写。

1. **完整取得 completed1…60。** 同一次 PLAY、同一 Stage/view、无 warmup、无跳步或重编号。h=0.008333333767950535s；PLAY→c60为 **0.5000000260770321s**，c1→c60跨度 **0.49166669230908155s**。关闭失败不抹去已封存的完整观察。
2. **两类 native targets 全程保持源值。** 两个原 view getter 各60次成功，六轴两类目标始终精确为0，720项 source/native 标量比较全部匹配；没有目标变化。720项来自一条轨迹，不是720次独立实验。
3. **首次合格对为 c6/c7。** 起点t=0.05000000260770321s；确认t=0.058333336375653744s，二者只跨一个h。首次单点合格同为c6。
4. **出现后再次回落。** c12、t=0.10000000521540642s首次回落：线速9.809493138884706e-5m/s仍过门，角速1.1871891353607219e-4rad/s超1e-4。c13…60两项速度均超门；共1段连续回落、49个不合格样本，没有恢复。
5. **唯一且最长合格段c6…11：6样本／5间隔／0.041666668839752674s。** 全部合格6/60=10%；窗口末尾段为空（0样本，无起止时间或持续跨度），从首次pair至c60持续性FALSE。不能称稳定保持0.5s。
6. **q/dq及底座速度继续变化，硬保护60次通过。** |q|max=0.0022937366738915443rad，|dq|max=0.03653302043676376rad/s；mount最大平移3.963787681418784e-7m、转角3.736811001656047e-7rad。全部禁止配对力0N；agv净接触力模约26.015…30.870N，不能据此判禁止接触失败。包络与原一致性检查均通过。
7. **没有采样硬失败、缺样或越界控制写入；资源关闭失败。** 物理61=init60+measurement0+drain1，pending0。41所属身份中38自然exit0，3个CORE被监督器强制结束为124；target/Conda124、supervisor1，最终残留0。stop返回且STOPPED/原cleanup已观察；app.close开始未记录，返回NOT_OBSERVED，post-close clock UNKNOWN。
8. **有限结论：原条件短暂满足后回落，持续稳定未建立；整体收口PASS未建立。** 唯一后续建议是先审阅并修复封存—关闭链的记录开销及未完成边界，进行不增加物理窗口的CPU验收，再另行决定其fresh关闭验收范围；本轮只提出该建议。不得把瞬时pair当运动准入，或自动将等待时间翻倍。

## 分层结论

| 项目 | 本轮事实 |
|---|---|
| OBSERVATION_WINDOW | 完整合法60样本；不是PREFIX_ONLY |
| PASSIVE_WINDOW_CAPTURE_COMPLETE（含资源收口的整体定义） | **NOT_ESTABLISHED**：关闭失败；不报告整体PASS |
| NATIVE_TARGET_SOURCE_MATCH_STATUS | SAMPLED_NATIVE_DRIVE_TARGETS_MATCH_SOURCE，720/720 |
| READINESS_PAIR_OBSERVED | TRUE；6/7，仅所测时刻内成立 |
| LONGEST_READY_RUN | [6,11]，6样本，0.041666668839752674s，无并列段 |
| TRAILING_READY_RUN | null；空段，0样本，跨度不适用 |
| RELAPSE_AFTER_FIRST_PAIR | OBSERVED；首次12，角速；1段／49样本 |
| CONTINUITY_TO_SAMPLE_60 | FALSE |
| HARD_GUARD_STATUS | 60/60采样原几何／joint／mount／native／owner／禁止配对门PASS |
| ZERO_RUNTIME_CONTROL_WRITES | TRUE |
| RESOURCE_CLOSEOUT_STATUS | FAIL；3 CORE force124，38自然0，残留0 |
| motion_qualification / advance_allowed | false / false |
| milestone_stop_required | true；不再启动App |

共享raw复核的`transfer_validation.capture_status=PASSIVE_WINDOW_CAPTURE_COMPLETE`、`passive_window_capture_complete=true`及`diagnostic_capture_complete=true`描述采集层；其`diagnostic_success=false`、`resource_closeout_pass=false`、`advance_allowed=false`描述整体失败。外层原始`result.json`仍为`PROBE_FINISHED_PENDING_CLOSEOUT / NOT_RUN / output_complete=false`，监督`passed=false / MILESTONE_STOP / exit1`。这些字段均原样保留，不用采集层的同名字段覆盖用户要求的整体收口条件。

## 最小实施与CPU证据

显式profile `cr12_mounted_passive_settling_v1`，case/role `MOUNTED_PASSIVE_SETTLING`。复用Scheme C采集、原串行legacy owner、原物理循环和`cr12_role_aware_closeout_v1`；新增60样本参数、窗口统计和薄入口。未复制第二套physics循环或完整监督器。旧四样本入口默认4、非compact；旧readiness与运动路由默认保持。

直接修改6个既有源码：`_cr12_mounted_drive_capture.py`（有限窗口／compact引用及默认时间元数据）、`_cr12_mounted_drive_runtime.py`（参数化窗口与统计）、`_cr12_mounted_drive_supervision.py`（参数化独立复算）、`_cr12_mounted_readiness_supervision.py`（可选计数上限）、`_cr12_carrier_reference_runtime.py`（原默认不变的limits hook）、`supervise_cr12_carrier_poisson_reference.py`（新profile／独立预算路由）。新增settling contract/statistics/supervision、run/supervise薄入口及5个针对性测试文件。旧drive测试未改。具体冻结输入见[preflight](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/attempt_01/preflight.json)及[源码准入记录](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/source_admission_review.json)。

合并CPU **58方法／73子例PASS**，AST/py_compile通过，前后源码SHA一致；没有导入omni/carb/isaacsim/isaaclab/torch，没有App、CUDA或physics。范围含新60／旧4、全程不就绪、早期pair后回落、末尾恢复、孤立点、59/60首pair、并列最长、缺样／硬失败前缀、目标变化、复制与单位映射、串行迁移／重入拒绝、sample60封存后drain、1…64时钟、新240/120外层限制，以及关闭失败保留封存统计但整体失败。CPU只证明软件路径，不证明本次真实物理或关闭成功。见[CPU JSON](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/cpu_settling_01.json)、[CPU输出](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/cpu_settling_01.txt)和[唯一repair journal](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/repair_journal.jsonl)。

pre-PLAY从本次Stage取得24属性：6个position target为AUTHORED 0deg，state position／state velocity／velocity target共18个为SCHEMA_FALLBACK 0。`GetPropertyStack(Usd.TimeCode.Default())`本机绑定检查及实际读取均成立；六个authored目标各追溯到原`configuration/cr12_fixed_lift0_physics.usd`层，18个fallback stack/layers为空，元数据UNKNOWN为0。没有Create/Set属性、None填0或旧快照回填。

## 配置、合法采样和零控制写入

保持GPU dynamics、GPU broadphase、TGS、Fabric-off、CPU NumPy单SimulationView、原articulation/contact子view、米制/Z-up/120Hz异步、floating CR12、excluded fixed mount和原carrier shape；原质量/COM/惯量/drive/gravity/碰撞/solver/阈值不变。GUI/D3D12、任务私有配置和原启动恢复保持，无CUPTI或driver诊断插桩；未改变sleep/stabilization或主动wake。

60个合法OUTSIDE_STEP样本的owner entry/exit成对；同一Stage/PLAY/view和native身份，getter前后clock不推进。target每次来自原getter的CPU NumPy float32[1,6]、stride[24,4]，立即独立复制再派生float64；独立DOF名称、prim路径和rotation type0映射成立。零目标精确比较，非零目标仍按预冻结degree→rad→float32规则；没有借用readiness容差。

controller仅创建一次，60样本对象和previous/anchor/trust/generation不变；最大相对首anchor偏差0.0022631220817856956rad，小于原trust 0.08726646259971647rad。q_ref freeze、joint position/velocity setter、controller commit、carrier target、root pose/velocity、额外joint-state和外力/力矩写入全部0。原场景author及STOPPED cleanup另记。被动指应用不新增控制；原drive、重力、接触和约束仍正常作用，并非无驱动力。

第60样本后封存，命令／采样入口关闭；后续仅1个late/no-target及1个drain，没有第61个诊断样本、第二次PLAY、reset、额外simulate/fetch/render或新阶段。60已包含最初4步，不是4+60。

## 原始时序独立复算

[独立分析脚本](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/analyze_settling.py)读取原raw，重算逐样本速度模、原1e-4门、全部连续段／pair／回落、source/native映射及目标差值，并调用既有raw监督核对全部硬保护；没有以runtime汇总代替原始数据。[analysis_01.json](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/analysis_01.json)包含全部60样本、360个轴时刻／720标量比较及原raw SHA；[samples_01.csv](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/samples_01.csv)保留逐样本q/dq、原生targets、root pose/COM/link twist、carrier、mount和分开的两类contact结果。另行只读核对原120个q/dq packet与样本一致、60个mount矩阵和480组禁止配对矩阵。

以下完整r_i同时要求其他原准入项成立；本次这些项60次均成立。未经平滑、滤波、均值或降采样：

| 区间 | 线速门 | 角速门 | 完整r_i |
|---|---|---|---|
| 1…2 | FAIL | FAIL | FALSE |
| 3…5 | PASS | FAIL | FALSE |
| 6…11 | PASS | PASS | TRUE |
| 12 | PASS | FAIL | FALSE |
| 13…60 | FAIL | FAIL | FALSE |

| c | native time(s) | 线速模(m/s) | 角速模(rad/s) | r_i或失败子项 |
|---|---|---|---|---|
| 1 | 0.008333333767950535 | 0.000107421838748 | 0.000172424868267 | linear_speed, angular_speed |
| 5 | 0.04166666883975267 | 7.09228156753e-05 | 0.000103235014296 | angular_speed |
| 6 | 0.05000000260770321 | 4.84512267999e-05 | 6.92929638494e-05 | TRUE |
| 7 | 0.05833333637565374 | 4.18957356741e-05 | 3.62818993745e-05 | TRUE |
| 8 | 0.06666667014360428 | 4.5416730951e-05 | 2.87472830542e-05 | TRUE |
| 11 | 0.09166667144745588 | 8.62468618023e-05 | 8.94875398548e-05 | TRUE |
| 12 | 0.1000000052154064 | 9.80949313888e-05 | 0.000118718913536 | angular_speed |
| 13 | 0.108333338983357 | 0.000110157336263 | 0.00013514172282 | linear_speed, angular_speed |
| 22 | 0.1833333428949118 | 0.000167119421514 | 0.000247234501837 | linear_speed, angular_speed |
| 26 | 0.2166666779667139 | 0.000169681154367 | 0.000245421160139 | linear_speed, angular_speed |
| 60 | 0.5000000260770321 | 0.000110884734935 | 0.00015833456328 | linear_speed, angular_speed |

| 量 | 首值 | 最小值 | 最大值 | 末值 |
|---|---|---|---|---|
| 线速模 m/s | 0.0001074218387481975 | 4.18957356741499e-05（c7） | 0.0001696811543673017（c26） | 0.0001108847349345523 |
| 角速模 rad/s | 0.000172424868266862 | 2.874728305422808e-05（c8） | 0.0002472345018372491（c22） | 0.0001583345632799212 |

唯一合格段[6,11]的首末时间为0.05000000260770321／0.09166667144745588s，K=6，跨度(K−1)h=0.041666668839752674s。首次pair在c7确认后，c8…11仍合格；c12…60构成一个完整不合格episode，49样本。没有随后恢复段或pair。首末跨度、最长段跨度均不按K*h虚增。

这条轨迹证明短暂满足后回落；不能由c6/c7宣称控制可用、停车或长期稳定。采样不能证明相邻时刻间绝无短暂变化，也不证明0.5s以后或下一次fresh运行的状态。目标全0仅说明本轨迹的恒定目标前提保持，不解决唯一动力学根因。

## 同期关节、mount、几何和接触

| 轴 | 首q(rad) | 末q(rad) | 首dq(rad/s) | 末dq(rad/s) |
|---|---|---|---|---|
| j1 | -3.45224725606e-05 | 0.00010457848839 | -0.00596811063588 | -0.00102534075268 |
| j2 | -1.44974146679e-05 | 0.000913449563086 | -0.00325905438513 | -0.000154509732965 |
| j3 | 3.06145921058e-05 | 0.00220020860434 | 0.00660418579355 | -0.000768755271565 |
| j4 | -5.36036131962e-05 | -0.000236448540818 | -0.00718823075294 | -0.000331368559273 |
| j5 | 0.000200324764592 | 0.00222177430987 | 0.0338590703905 | -0.00023821349896 |
| j6 | 0.000164313591085 | -8.88624344952e-05 | 0.0235566850752 | 0.000497374916449 |

| 项目 | 原raw／独立复算结果 |
|---|---|
| 最大绝对q | 0.0022937366738915443rad，j3/c41 |
| 最大绝对dq | 0.03653302043676376rad/s，j5/c2，小于原0.25 |
| mount平移 | 首3.2987755856988077e-7m；峰3.963787681418784e-7m/c38；末1.5934055602512673e-7m，原门0.0005m |
| mount转角 | 首0；峰与末3.736811001656047e-7rad，首次峰c19，原门0.001rad |
| moving最小包络余量 | 0.05999738781842147m/c42；首0.06018418463875232→末0.060003719748521714m |
| fixed / carrier最小余量 | 0 / 0.12000007384577893m，原几何检查PASS |
| arm最低world z | 1.2399984862930082m |
| carrier最小ground clearance | 2.0429999993741514m |
| carrier配对最小扣contact offset间距 | 0.3482444326372937m |
| 禁止配对matrix | 8组×60样本，最大力0N；原0.1N门保持 |
| net contact | 仅agv非零，模26.015102386474844…30.870042800903597N，峰c9，末28.16767883300807N；其他7组0 |

root/agv、FK/J、瞬时twist、joint/controller、mount、完整包络与碰撞几何60次通过。native COM twist与link-origin twist分别保留；本轮未新增drive力矩／mount反力／力臂系统，也未用pose FD覆盖native速度或声称运动FD守卫通过。净接触不等于禁止配对接触；没有新增全net force为0门。

## 有界运行及关闭失败

独立新账本实际 **1/3 Apps、99.516s/2700s**；未使用另外2槽。constructor约13.359s（监督app_ready16.297−app_constructor_begin2.938），整树小于900s。STOPPED准备11 outer updates／约12.781s；PLAY61 outer updates／14.5s，低于240/120s。outer update不是physics步。实际started=completed=61，init60、measurement0、drain1（上限4）、pending0，低于总64；一次PLAY。

| 收口事件 | 事实 |
|---|---|
| execution_stop_requested | 从所属树计时43.735s，启动关闭计时 |
| work_done / simulation_stop_before | 62.094s；停止请求到此相隔18.359s，期间有完整摘要保存路径 |
| timeline.stop / STOPPED / source cleanup | 返回／观察成立；closing outer update1 |
| app.close开始与返回 | 开始标记未取得；返回NOT_OBSERVED；不能称app.close正常返回 |
| 监督强制关闭 | 98.813s，reason `closing_cleanup_reserve`；关闭后约55.078s触及60s预算中的5s回收预留 |
| 最终收口 | 99.516s；从关闭计时起约55.781s，所属残留0 |

以下3次真实`TerminateProcess`请求全部返回true／winerror0、实际exit124，归属均按PID＋creation FILETIME核验为本次CORE；不是辅助回收：

| 角色 | PID | creation FILETIME | 退出 |
|---|---|---|---|
| Conda控制链 | 27592 | 134368905815424973 | forced124 |
| cmd控制链 | 22944 | 134368905823095526 | forced124 |
| target Python | 11828 | 134368905836941773 | forced124 |

共CORE9／AUXILIARY30／UNKNOWN2：另外6 CORE、30 AUXILIARY、2 UNKNOWN均自然exit0，合计38；all-natural=false。target/Conda/supervisor=124/124/1。见[force请求与实际返回](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/attempt_01/force_events.jsonl)、[角色记录](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/attempt_01/process_roles.jsonl)、[监督退出事实](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/attempt_01/supervisor_result.json)。没有按名字结束其他用户进程，没有将核心强杀重分类。

关闭唯一卡点仍UNKNOWN：源码存在重复完整summary／JSON保存开销，最后可见控制路径还涉及原`on_shutdown()`恢复Fabric；没有新计时证据能把全部延迟唯一归因于其中一项。原`result.json`44,276,245B、`probe_result.json`20,794,745B、raw JSONL23,300,342B，显示逐样本compact已实现但封存／汇总仍有显著重复；本轮没有删除或压改这些原件。没有app.close尾部和post-close计数时不补0。无已记录native严重错误或采样首错，但关闭失败明确保持。

完整窗口取得后，依用户停止规则结束；不为关闭尾部或绿色结果重做相同60步，不扩为120步，也不再创建免费健康App。唯一下一步仍是上文封存—关闭链的最小工程处理；物理readiness回落结论不因此改变。

## 保护、复现和停止边界

本轮只创建attempt_01。预算和退出码见[独立App账本](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/app_ledger.jsonl)，精确运行参数见[command.json](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/attempt_01/command.json)。固定Python `C:/isaacenvs/isaac45_harl/python.exe`，经 `D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:/isaacenvs/isaac45_harl` 执行：

```text
python -X utf8 -B logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/run_cpu.py 01
python -X utf8 -B logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/admission_review.py 01
python -X utf8 -B logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/prepare_settling.py --attempt 1 --reason logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/attempt_01_reason.json --cpu logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/cpu_settling_01.json
python -u -X utf8 -B scripts/environments/supervise_cr12_mounted_settling.py --attempt 1
python -X utf8 -B logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/analyze_settling.py 1
```

保护基线含22个直接installed源码、30资产、17直接历史raw／报告／预算等文件，以及真实user.config SHA/size/mtime、HEAD/index。19个直接既有文件（含TASK_PROGRESS／REPORT_INDEX）在修改前有byte-exact副本；只更新当前导航，原历史段落保持。[最终完整性检查](../../../../../../../../logs/scan_assignment/20261019_cr12_mounted_passive_settling/repro/final_integrity.json)核对保护对象、冻结97项输入、raw SHA、导航链接、旧TASK_PROGRESS后缀、HEAD/index及所属PID＋creation身份零残留。HEAD=`b8c04d87db4eb720e845b4ebe794761f44d59ea5`；没有Git写入、安装升级、checkpoint恢复、视频/RGB/GPU trace或完整资产拷贝。

保留：`STEP_ZERO_NATIVE_STATE_UNKNOWN`；`MOUNTED_Q_REF_FREEZE_NOT_RUN`；`MOUNTED_CARRIER_TARGET_NOT_RUN`；`MOUNTED_MOTION_AND_HOLD_NOT_RUN`；`CR12_FULL_NAV_PARK_NOT_QUALIFIED`；`SCANNING_AND_LEARNING_NOT_RUN`。Phase B、Poisson、独立carrier和固定CR12成果不重验。新结果待GPT／用户审阅，未执行后续动作。
