# CR12 Parking and Consumer Admission — Contract Review and Minimal Revision Plan

日期：2026-10-21；仓库：`E:\Project\IsaacLab_HARL`。本轮为 **SOURCE＋CPU 设计**，App／真实physics／runtime getter／setter／控制写入／生产源码与正式Q修改／Git写操作均为0，没有创建attempt。

**已完成停车与消费者定向审查、c905终态复算、历史actual纯CPU preview，以及唯一候选的63项CPU检查。推荐下一轮保持四项1e-4、原轨迹和固定903…1023观察域，仅将停车速度不合格与有限观察终止、只读分析资格分开。** 本轮新增结果待GPT／用户审阅，未自行标REVIEW PASS；候选尚未接入生产或真实运行。

本轮任务书已限定接受上一轮903目标合格消费、平移／yaw／固定witness／任务站位、两次加速度DEVIATION记录以及封存／关闭事实。历史主报告形成时的待审文字不回写；原PARK首点FAIL、handoff未导出、runtime preview未执行均保持。

## 1. 七项直接回答

| 问题 | 结论 |
|---|---|
| 1. 1e-4、121样本、row903起算、首错即停的用途和依据？ | 四个1e-4分别是root／carrier的world link-origin三维线速度范数与world角速度范数；用于原有限静止判别。121是入口边界＋120真实区间，跨度`120h=1.0000000521540642s`。row903绑定最后目标P902被消费；首错即停用于原实验尽早获得固定窗不成立的判别。来源属于工程选择／历史继承，没有在直接资料中找到厂商标定、曝光误差反推或收敛时间证明。它们有明确用途，但不能单由代码存在推出所有消费者都必须服从。 |
| 2. 哪些是消费者必要条件，哪些是实验选择？ | actual来源、对象／时钟／参考点一致性及具体动作所需输入是必要的真实性前提。固定站位服务于任务位置；tracking／M0传播／停发漂移各有独立用途。原arm入口确实消费PARK，但完整PARK不是纯DLS／proposal的数学输入。四项1e-4的具体数值、121窗口和首错结束观察，是当前工程合同；未证明为实体安全或Scanner采集的充分必要条件。 |
| 3. 最新终态能证明什么？ | row903／completed905完整actual与903次消费、到站事实成立；root线速度`0.0001046058783753927m/s`、角速度`0.0001809391160123962rad/s`精确复现旧首错。carrier两者0。后续真正无提交业务区间为0；不能写成“一秒后仍不稳定”，也不能断言会衰减、不会衰减、只是噪声或持续振荡。 |
| 4. 只读snapshot／preview有无独立前提？ | 有。完整有来源的actual base／link6／q／dq／六arm列J／参考点、原controller上下文、native目标和固定世界goal可以支持无控制权限的数值分析。历史离线分析不需要活owner，也不需要完整PARK；必须明确历史时刻，不能作为新App fresh控制凭据。 |
| 5. 历史CPU preview结果及边界？ | `READONLY_PREVIEW_SUPPORTED`：必要数值无缺失，原首reference和actual-q-reference proposal均`CPU_PROPOSAL_ACCEPTED`，没有重锚、commit、export或native调用。仅证明c905状态下原数学可计算并通过原数值检查，不证明真实首命令、收敛、驻停或采集。 |
| 6. 唯一推荐修订？ | 新显式有限观察profile：保留原阈值、903目标、末目标消费边界和120个停发区间；四项停车速度不合格只锁存旧固定窗不成立，不单独结束观察；其他必要保护仍硬停。观察完成、旧PARK证书、只读分析和控制资格分开。没有新等待窗、滑窗、成功重试或新速度门。 |
| 7. 下一轮需批准什么，仍不允许什么？ | 需明确批准新profile的四速度处置、观察计数／完成语义、独立只读snapshot入口，以及新的有限真实预算。建议正常1 App，最多另1次有依据的普通工程恢复；到站后新增数据是目的。实际arm／Camera／Host／MRTA／学习、动力学参数改变和实体设备均不进入。具体实施与预算见§7；本报告不是运行授权。 |

状态：`PARKING_CONSUMER_REVIEW_COMPLETE`、`TERMINAL_SAMPLE_RECOMPUTED`、`READONLY_PREVIEW_SUPPORTED`、`REVISION_CANDIDATE_CPU_SUPPORTED`、`ACTUAL_ARM_ENABLE_BLOCKED`；新合同运行仍为`RUNTIME_UNVERIFIED`。

## 2. 资料、历史绑定和证据分类

路径缩写均相对仓库：`E=scripts/environments/`；`D=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/`；`L=logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/`；`R=logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/`。

先读现行AGENTS与导航，再读[最新真实报告](CR12_TASK_STATION_ACCELERATION_DIAGNOSTIC_IMPLEMENTATION_AND_RUNTIME_REPORT.md)、[任务到位设计](../20261020/CR12_TASK_ORIENTED_PLANAR_MOTION_AND_ARRIVAL_HANDOFF_PLAN.md)及[旧任务站位运行报告](../20261020/CR12_TASK_STATION_PLANAR_MOTION_AND_READONLY_HANDOFF_RUNTIME_REPORT.md)。来源追溯仅展开20261010早期设计／实施的停车段落和20261018已有来源结论，未重做全部历史调查。

最新App的preflight绑定与当前直接纯数值源码逐项一致：root保护记录确认13项；终态分析还核对所有实际导入的`_cr12_*`纯模块及使用的派生URDF均匹配该App绑定。故c905解释使用的是当时实际源码。mobile/Camera/Host消费者另按当前源码审查；它们的存在不代表该App曾执行这些路径。

证据标签严格区分：`SOURCE_CONFIRMED`为当前直接源码；`HISTORICAL_ACTUAL`为原App保存值；`CPU_RECOMPUTED`为这些值的纯数值复算；`SYNTHETIC`为人工反例；`DESIGN_PROPOSAL`为下一轮建议；`RUNTIME_UNVERIFIED`为新合同未运行。原退出906步中的c906是drain，不能拼进业务观察。

原派生analysis缺少终态COM原包、link6、J及native targets，因此只做一次完成的定向流式raw提取：取completed903／904／905及必要controller、参数、请求与末三笔目标，保存365,435B选段缓存，不保留整份raw副本。首个解析尝试在第2行因误把首行专用`journal_identity`要求到每行而停止，未生成缓存；当轮按原writer格式修正后，唯一完整stream耗时4.642s。验证两层前缀SHA／序号，不做全prefix资格重审、完整hydration或903目标重放。

完整raw原SHA为`9599e943bb8954f2c9e2c9f212e8bd93926e577e3f0c9355b6b7af454b3aa06b`，250,887,703B／57,979行；此后只用新选段缓存。原独立复核的有效失败前缀、封存及41身份自然退出事实继续引用，不重验关闭。

## 3. 条件—用途—消费者—处置

### 3.1 停车条件的来源与必要性

| 条件 | 用途与直接消费者 | 依据类别／已知限制 | 本轮推荐处置 |
|---|---|---|---|
| root、carrier各线／角范数≤1e-4 | `parking_metrics`、原BaseHold／AgvParking monitor、旧只读export；声明采样点满足原静止定义 | 工程选择＋历史继承。`mobile_base_profile:35–37`；20261010实施报告94–102。未建立厂家、曝光或损伤标定。root与carrier独立，角速度不能靠换COM缩小 | 原值与四项分别保留；只在新有限观察合同中不以四速度失败单独终止观察。旧证书失败锁存；不解锁arm／Camera |
| 121样本／120区间 | 在固定连续边界上判断持续性；原arm入口和当前export继承 | 入口样本＋120真实tick的工程窗，约1秒；不是“等够就稳定”的物理定理 | 原固定域不变，足以回答这1秒内实际发生什么；若仍不满足，只报告事实，不自动加倍等待 |
| row903立即开始 | P902已消费、pending清空，与到站事实同boundary | 实验时序选择，避免多推进物理和任选后来窗口；没有证据证明此点必须已小于1e-4才允许读后点 | 保留此点及真实失败；仅rows904…1023算真停发 |
| 所有121点合格 | 定义原完整固定证书，防止单点合格冒充持续合格 | 对“原固定证书”必要；不是只读数值函数必要条件 | 证书仍全点合格才PASS；观察完整和证书PASS分开，无新确认窗口 |
| 首点／首错即停 | 原实验取得固定窗FAIL后结束 | 已批准的旧实验处置，runtime和reviewer显式执行；未找到四小速度失败必然使后续有限读取无效的依据 | 仅改变四速度的终止处置。source、时钟、站位或保护失败仍停止 |
| actual AGV固定站位≤0.5mm／1mrad | 任务世界位置正确；不是仅carrier命令正确 | 当前任务正确性合同；具体容差为工程值 | 保留，观察期间离开固定任务站位仍拒绝当前实验；不称损伤阈值 |
| root／carrier原tracking≤0.5mm／1mrad | actual跟随原reference | 继承的响应工程检查，与静止不同 | 保留；不把“target不变”当actual静止 |
| mount与冻结M0传播 | 区分carrier→root mount、root→AGV读数、carrier@M0→AGV传播 | 模型关系＋工程容差。分别为0.5mm／1mrad、10µm／10µrad、50µm／1mrad | 各自保留，不合并参考点或新增另一套相同检查 |
| carrier／AGV停发漂移≤50µm／1mrad | 相对各自actual row903保存位姿的有限位姿偏离 | 工程响应界，原`response_metrics`已有；并非以速度×时长推导的未来界 | 仅rows904…1023适用，超界仍停止。保留以减少同时改变的因素，不证明永久必要 |

`parking_metrics`同时包含clock／连续性／固定站位和四速度，不能把它整个`passed=false`一概降为warning。准确入口为[planar contract](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py)的501行；原处置为[runtime](../../../../../../../../scripts/environments/_cr12_task_station_planar_runtime.py)202–224行；来源、各值和历史定位详见辅助审计JSON。

### 3.2 五类用途与真正消费者

| 用途 | 允许开始所需事实 | 执行期间／后续限制 |
|---|---|---|
| `BASE_AT_GOAL` | 903链合格、P902已消费、pending无、actual固定站位、源身份／clock。runtime345–364在PARK前持久保存motion_complete | 只说明该boundary到位。后续station、tracking、漂移另测；不能直接开启arm或采集 |
| `OBSERVATION_ALLOWED`（设计命名） | 已到站且末目标消费完整；同一合法owner／view／clock；完整finite actual；停止所有新增运动／arm写入，原arm targets与controller不变 | 原source／contact／geometry／joint-trust／mount／tracking／FD／一般motion／station／漂移与预算继续检查。四停车速度不满足本身不足以否定有限读取。持续physics及原native drives仍存在，零新写入不等于物理静止或已证安全 |
| `READONLY_ANALYSIS_READY` | 完整、可追溯的actual与所需数学上下文；历史或当前时刻明确；固定world goal；只读数值副本无控制端口 | 不要求完整PARK。snapshot不带arm／采集／Host许可；跨App、错clock、错goal、controller重锚或必要数值缺失拒绝相应分析。历史快照可离线用，不能假冒新App凭据 |
| `ARM_COMMAND_ADMISSIBLE` | 原`MobileExecutionControl.after_tick/activate_arm:223–241`确实要求BaseHold121点及120hold ticks；Host随后submit_goal并创建CaptureRunner；真实命令还需当前context、J、actual、首proposal和实际setter/readback/commit链 | 当前task-station是ActualOnly，实际arm仍BLOCKED。旧Host创建runner后不再执行同一BaseHoldMonitor；每步仍由ScanExecutor→mobile.observe_physics→writer.observe_hold检查一般base运动／tracking／FD等。启动PARK并不证明arm期间始终≤1e-4 |
| `ACQUISITION_READY` | Scanner自己的PoseMonitor：actual目标误差≤2mm／0.25°、max|dq|≤0.01rad/s、121稳定样本且≥1s；还需当前request、OFF readback、receiver／quota、mount／optics等 | 到位后每步`check_arrived_hold`、render边界Camera安装读回，以及真实ON／fresh产品数据和OFF／交付身份另成立。底座PARK、运动学Scanner pose和CPU proposal都不能替代这些证据。本轮NOT_RUN／BLOCKED |

直接DLS链保持：`_cr12_scan_executor.py:645–655`使用当步actual AGV重表达世界reference，使用六arm列J；[纯数值helper](../../../../../../../../scripts/environments/_cr12_task_station_planar_handoff.py)115–145做同类重表达及一次COM换点，没有base-twist前馈，也没有解base列。这说明移动actual输入可以进入数学函数，不证明其未来闭环或曝光适用性。本轮没有展开全身控制或补偿研究。

## 4. c905终态：原始量、换点及旧PARK复算

### 4.1 身份、时序和pose

`HISTORICAL_ACTUAL`：最新attempt_01，新加速度诊断profile；fresh b=2，row903／completed905，native time=`7.541667059995234s`，`h=0.008333333767950535s`，合法OUTSIDE_STEP／pending0。同一最后target index902，返回并在c905合格消费；source为COMPLETE，source receipt和response完整，motion_complete先于PARK保存。

关键原raw序号：native sample57929、native targets57964、response57966、motion_complete57968、parking57969、complete source57970。选择缓存为每个记录保留byte begin/end及原行SHA。未重新签发任何历史receipt。

| 对象 | actual world xyz（m） | 姿态 |
|---|---|---|
| root origin | `[0.30000004172325134, -2.1210871636867523e-7, 0.052999794483184814]` | 下列R_root |
| AGV link origin | `[0.30000001192092896, -2.123415470123291e-7, 0.052999794483184814]` | 与R_root相同 |
| carrier link origin | `[0.3000003397464752, -5.180376305702339e-8, 0.05299999937415123]` | 下列R_carrier |

```text
R_root = R_AGV =
[[ 0.9659267384455037, -0.2588156408642417,  2.5173621803198417e-7],
 [ 0.2588156408642104,  0.9659267384455331,  1.5056109153618904e-7],
 [-2.821263094274066e-7,-8.027771348566546e-8,0.999999999999957]]
R_carrier =
[[0.9659258316218277,-0.25881902520039096,0],
 [0.25881902520039096,0.9659258316218277,0], [0,0,1]]
```

### 4.2 COM→link-origin逐值一致

沿原`_cr12_mobile_native.py:105`和provider复制顺序复算：原CPU float32包→原float64 copy→`v_O=v_COM−ω×(R·r_COM_local)`；角速度仍为同一个world ω。root和AGV各自独立取包，结果如下；carrier的COM线／角速度及local COM均0，换点后也0。

```text
root/AGV v_COM [m/s] = [-1.8252686118103156e-7, 2.129099812009372e-6, -4.685953172156587e-5]
root/AGV local COM [m] = [0.009847509674727917, 0.0006037831190042198, 0.6100607514381409]
R·r_COM [m] = [0.009355857961418728, 0.0031319916376620744, 0.6100607486114028]
root/AGV v_origin [m/s] = [7.28708049814761e-5, 5.747019149361163e-5, -4.8263989285250116e-5]
root/AGV ω_world [rad/s] = [9.224861423717812e-5, -0.00011923392594326288, 0.00010006211959989741]
carrier v_COM = v_origin = ω_world = [0,0,0]
```

原包、源sample和本次换点结果逐值一致，未发现本次相关样本读取／参考点接线错误，该排查到此结束。COM线范数`4.690823057022072e-5m/s`虽然低于1e-4，但不是原PARK参考点；改用它会掩盖link-origin线门失败。COM换点不改变角速度，也不能把三维范数换成一个分量。

| 原PARK子项／相关量 | actual | 原比较值 | actual−比较值／结论 |
|---|---:|---:|---|
| root线范数 m/s | 0.0001046058783753927 | 0.0001 | +0.000004605878375392699，FAIL |
| root角范数 rad/s | 0.0001809391160123962 | 0.0001 | +0.00008093911601239619，FAIL |
| carrier线范数 m/s | 0 | 0.0001 | −0.0001，PASS |
| carrier角范数 rad/s | 0 | 0.0001 | −0.0001，PASS |
| AGV固定站位位置误差 m | 2.957502366159663e-7 | 0.0005 | −0.000499704249763384，PASS |
| AGV固定站位姿态误差 rad | 3.536510642177788e-6 | 0.001 | −0.0009964634893578222，PASS |
| carrier→root mount／原root tracking | 3.9559553605279993e-7m／3.5159778510522053e-6rad | 0.0005m／0.001rad | PASS |
| root→AGV pose一致性 | 2.980323186851972e-8m／0rad | 1e-5m／1e-5rad | PASS |
| parking clock／连续入口 | c905，row903，previous停车clock为空 | b＋903；首样本，span0 | PASS；完整窗口NOT_ESTABLISHED |

原`parking_metrics`结果字典全部精确复现，而非仅匹配两条失败。原response、M0传播、source和末目标身份已保存PASS；停发漂移在row903尚不适用，没有为它补造后续数值。

相邻末端样本仅作当时观察：

| relative row／completed | root线范数 m/s | root角范数 rad/s | 区间性质 |
|---|---:|---:|---|
| 901／903 | 0.0001131345430172995 | 0.00019878165157267513 | 消费P900，仍有提交 |
| 902／904 | 0.00011130738905104104 | 0.0001987819010933386 | 消费重复P901，仍有提交 |
| 903／905 | 0.0001046058783753927 | 0.0001809391160123962 | 消费重复P902，PARK入口 |

这三点不能当停发窗口或拟合当前未来趋势。旧2mm的8点和旧初始化60步只构成不同阶段背景，本轮未用来拼接、拟合或标定新安全门。

### 4.3 运动学Scanner与瞬时贡献

从native link6乘原`T_ES`得运动学Scanner pose；该安装变换无平移，仅原旋转。Scanner world位置为`[0.4430807828903198,-0.11695316433906555,2.8879947662353516]m`，完整旋转在`terminal_analysis.json.scanner`。到固定Scanner world goal误差为 **0.004769898200153477m／0.0034718288399948724rad**：底座到站并不等于Scanner到位，其位置此刻也不满足独立2mm到位项；没有Scanner连续121样本或Camera数据。

在同一world参考点计算`v_S,base=v_B+ω_B×(p_S−p_B)`；AGV到Scanner杆臂长度`2.8410115434229053m`。J使用原floating布局的列6…11、link6行；候选reference_point唯一选择COM（COM线误差`7.707467414297398e-7`，actor候选误差`0.1141898889804258`），转换一次到link6 origin再转actual AGV坐标。没有base列或base-twist补偿。

| c905瞬时量 | 线范数 m/s | 角范数 rad/s |
|---|---:|---:|
| AGV base对Scanner的贡献 | 0.00031937850221058604 | 0.0001809391160123962 |
| 六arm列J·dq的独立贡献 | 0.000057330826429499685 | 0.00039369402634477677 |
| native link6换点得到的Scanner合计 | 0.0003730136076067206 | 0.0005563260023369016 |
| 合计与base＋arm同点分解残差 | 1.9341301441943252e-11 | 7.321994703903202e-11 |

arm贡献另与原模型FK Jacobian校对，线／角差范数分别约`1.93438e-10`／`1.87281e-10`。表中范数不能直接相加代替向量和。没有把单点速度乘1／4／8秒外推未来漂移，也没有据此反推PARK门。以上均为运动学推导，实际Camera输出／曝光pose为UNKNOWN，fresh图像未观察。

## 5. 历史actual纯CPU preview

原c905包具备actual AGV/link6、q/dq、六arm列J与COM参考点、native目标、controller初始／previous／trust／generation及固定goal，`missing_numeric_inputs=[]`。复用`numpy_dls_actual`及`proposal_preview`，不调用带PARK前置的`export_readonly_handoff`，没有伪造`parking_passed=true`。数学为原float64 NumPy DLS（λ=.01）及CommandIntegrator；不声称与真实Torch float32逐位等价。

保留world goal SHA `086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b`。采用原FrozenPoseSegment从actual Scanner到固定world goal，首reference在原controller `DT=1/120s`、原4秒reference段的第一点；native采样h仍使用其原值，不混换两个时基。未重新生成goal或把actual写入previous。

```text
original initial_q = previous [rad] =
[-3.452247256063856e-5,-1.4497414667857811e-5,3.0614592105848715e-5,
 -5.360361319617368e-5,0.00020032476459164172,0.00016431359108537436]
actual q [rad] =
[5.12749538756907e-5,0.0008851528400555253,0.00216315477155149,
 -0.00025758915580809116,0.0022185209672898054,-7.864677900215611e-5]
actual dq [rad/s] =
[-0.0002618674479890615,8.60386062413454e-5,-0.0002475331421010196,
 0.00017898486112244427,-2.611729723867029e-5,0.00042899473919533193]
trust_radians = [0.08726646259971647] × 6; generation = 0
native position targets = native velocity targets = [0,0,0,0,0,0]
```

| 首proposal结果 | 原first-reference | actual-q-reference对照 |
|---|---:|---:|
| 原数值检查 | CPU_PROPOSAL_ACCEPTED | CPU_PROPOSAL_ACCEPTED |
| max abs(q_cmd−actual) rad | 0.002132540179445641 | 0.002132540179445641 |
| max abs(q_cmd−previous) rad | 4.547473508864641e-12 | 0 |
| max abs(q_cmd−native target) rad | 0.00020032476459164172 | 0.00020032476459164172 |
| max abs(dq_cmd) rad/s | 5.456968210637569e-10 | 0 |
| 最小原trust余量 rad | 0.087266462595169 | 0.08726646259971647 |

首q_cmd为`[-3.452247256063856e-5,-1.4497410120384302e-5,3.0614592105848715e-5,-5.360361319617368e-5,0.00020032476459164172,0.00016431359108537436]rad`。数值很接近previous是首平滑reference很接近actual的结果；**不等于命令等于当前actual，也不等于命令沿用当前native零目标。** 原首步差检查接受这些差值，不证明真实第一次写入后的动力学。

CPU副本有独立Python身份，继承原构造／propose数学，并仅在分析进程使用拒绝commit的子类；源controller四项上下文与输入snapshot逐值保持。commit0、native getter0、setter0、export0、Camera请求0。原运行的handoff／preview状态不变，本轮结果标签为`HISTORICAL_ACTUAL_CPU_PREVIEW`，不是实际arm接管。

## 6. 唯一优先候选及CPU原型

### 6.1 候选合同

建议标识`cr12_task_station_parking_observation_v1`，处置版本`cr12_parking_observation_consumer_v1`，均为本轮repro中的设计名，不是已安装profile。主方案是**完成原有限采样后分层评价**，不是等待后另选确认窗：

1. 输入、M1N1固定goal、903目标、N900、fresh编译、b∈[2,4]、动力学配置和现有原保护不变。保留合法准入后rows1…1023的加速度诊断策略；事件／DEVIATION继续持久化，不在停车阶段恢复旧加速度即停。
2. row903先确认末目标完整消费并保存运动到站事实，再采停车入口。四项速度逐项算原范数、原1e-4；不合格锁存`first_speed_failure`和旧固定窗不成立，但仅因此不抛执行异常。
3. `observed_count/last_observed_clock`按所有完整有效样本推进；`qualified_count/all_samples_pass/first_failure`单独描述原证书。rows904…1023固定取120个新、连续、真正无提交区间；不因某点合格提前结束，不重置窗口，不滑窗，不补drain。
4. source／身份／owner／clock／finite／持久保存、station、mount、tracking、FD、contact、geometry、joint/trust、一般base运动、native targets、原50µm/1mrad停发漂移等必要检查仍按原规则。任一失败或预算耗尽立即关闭提交入口、保存partial与真实首错并按原owned流程收口；不将它误作停车速度warning。没有增加“净接触力必须0”等新硬门。
5. 在完整row1023结束时，若当前actual和数值上下文完整，可一次导出明确`actual_arm_enable=false`、`control_authority=NONE`的分析snapshot并运行纯CPU preview，物理新增0。完整PARK不再是其数学前置；本实验选择终点只导出一次是范围／时序安排，不宣称其他完整历史样本不可分析。若独立硬错提前结束，只保留有效前缀供离线分析，不伪发新完成或fresh控制凭据。
6. 新结果独立列：运动到站、观察完整性、旧固定PARK判据、只读snapshot、preview数值接受／拒绝、加速度一致性、封存、资源关闭。即使观察完整且preview接受，arm／Camera仍BLOCKED；preview拒绝不抹掉观察与到站事实。若首点已失败，此后120点全合格也不能获得原固定窗PASS。

四项1e-4仍是**原证书判据及诊断比较值**；对观察不是停止门，对arm／采集没有新增授权效力。其余原工程值暂保留以隔离处置变化；这不是将历史值认证为永久安全边界。模型摘要UNKNOWN保留UNKNOWN，不改写为未偏离；DEVIATION优先粘性保留。可选摘要UNKNOWN本身不新增观察阻断，必需actual或策略证据失效仍按既有保护阻断。

### 6.2 CPU证据与反例

纯函数原型只位于[R/parking_candidate.py](../../../../../../../../logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/parking_candidate.py)。它接收现有source／response检查的归一化事实，验证处置和固定序列；**不替代native检查、不签发运行receipt、没有控制端口**。历史source保护事实使用既有独立复核和全部cross-check=true；不再次hydration全历史。

[candidate_cpu_results.json](../../../../../../../../logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/candidate_cpu_results.json)最终63项检查通过；真实终态旧PARK复算由另一个terminal分析直接调用原函数。全部未来多点序列明确为SYNTHETIC。

| 反例组 | 验证到的处置 |
|---|---|
| actual到位但root不静止；carrier0、root超界 | 候选允许有限观察，不授旧PARK证书；原c905范数精确一致 |
| 首点失败随后120点合格、短暂合格后回落、全121点速度失败 | 固定观察可完成，旧证书保持不成立；无成功点提前结束 |
| 只有1点／8点；漏行、重复clock、错序、超出1023、drain | 不补成完整窗口；身份／clock／序列异常STOP |
| 最后目标未消费、pending物理／目标、仍有末端重复提交 | 不承认终态或真停发；rows901…903不能冒充后120区间 |
| commanded输入、COM替link-origin、其他App状态、NaN／Inf | 必需actual／参考点／身份失效拒绝；不靠只读范围豁免 |
| 各必要保护逐项失败；同点速度失败＋contact失败 | 原保护仍STOP，速度事实同时保留；不清掉真实首错 |
| goal改变、controller重锚、错clock快照、缺输入 | 对应只读分析拒绝；缺preview输入不自动否定已有合法观察 |
| preview可计算／观察完成／acceleration DEVIATION | 都不能解锁joint／Camera；DEVIATION不否决观察或只读分析 |
| 可选metadata UNKNOWN、模型UNKNOWN／缺摘要、偏离后UNKNOWN | 无无关新阻断；不把UNKNOWN写成无偏离，已有DEVIATION不消失 |

初版60项通过后，独立源码审阅发现归一化cross-check只判非空、模型UNKNOWN可能被写成未偏离；当轮修正为逐项true与已认证失败前缀检查、粘性UNKNOWN，并补3个直接反例。63项通过；加入CPU导入屏障后同范围再过，禁止omni／carb／Isaac／Torch／pxr／warp／CUDA等，`forbidden_imports=[]`。没有跑大矩阵或正式Q，更没有真实实验。

## 7. 下一轮最小实施与新数据问题

### 7.1 必须同步处理的直接位置

| 正式位置 | 最小未来改动／保留 |
|---|---|
| 新profile／manifest薄适配 | 显式上述新版本和固定观察合同；保留旧planar／加速度profile默认行为。不复制physics循环或903轨迹生成器 |
| `planar_contract.parking_metrics:501` | 分离时间／连续性／station有效性与四速度证书项；原值原算术不变。原`response_metrics:480`漂移仍硬门 |
| `planar_runtime._record_parking:202` | 新profile增加observed_count／last_observed_clock与独立qualification锁存。203–207还要求first_failure为空及合格count匹配；**不能只删除224行raise**，否则下行仍被旧prefix闸门拒绝 |
| runtime消费／完成／summary | 保持345–364运动事实先存；row903之后不得再提交。`_complete:475`与summary避免将PARK不成立重新聚合成观察失败；真正hard failure／partial仍不能标完整 |
| `planar_handoff:173`及runtime226–255 | 保留旧export合同；为新profile拆出必要actual／context验证和无控制权snapshot/preview数值部分。不得以假parking=true调用旧helper；旧row1023／121PARK断言不暗中影响新分析资格 |
| `planar_supervision._protocol_checks:312` | 独立重建观察序列与原资格两套计数。原451行要求PARK首错必须为最后source，新profile只对四速度事件取消该断言；所有源/时钟/站位保护保留 |
| reviewer `_handoff_checks:536`、completion／outcome | 新profile的分析snapshot用完整actual、固定goal、controller和当前boundary验真，去掉仅由PARK造成的隐含拒绝；分别给观察完成／旧PARK／preview结果，不能把非空速度事件或DEVIATION当总失败 |
| 正式Q、entry与owned supervisor | 迁入本轮缺失处置用例及真实调用端口测试；新profile明确被认可，旧默认反例继续成立。沿用compact journal、单owner、封存和role-aware关闭，不另建日志平台 |

无需修改BaseHoldMonitor、旧activate_arm、PoseMonitor或Camera／Host消费者。它们解释为何控制层仍未解决，但不是当前只读观察实施的前置工程任务。未来snapshot可继续绑定acceleration事件／策略版本，累计DEVIATION不应成为全局handoff否决开关。

### 7.2 下一轮一次有用途的有限任务

需要新的真实数据，因为本次没有任何row904…1023业务状态，无法从c905、末端重复目标、旧2mm或drain复原。fresh App重走同一903目标是取得后段数据的必要前缀；目的不是重新验收已接受的移动能力，也不是为历史preview补标签。

唯一新增问题：**停止新增carrier目标之后，在原120个新区间内，各对象actual pose/twist、joint状态、原保护和四静止predicate如何变化；这些同boundary数值能否支持无权限的只读分析。** 即使最后满足，也只描述该固定已观察区间；不会证明长期稳定、后续arm稳定或曝光质量。

建议精确流程：fresh最多4初始化；b提交P0；rows1…902原响应后至多一笔下一目标；row903消费P902、保存到站和停车入口；rows904…1023取得120个真正无提交新区间；row1023保存完整有限观察结果、条件式只读snapshot及CPU preview，然后停止和封存。正常903提交／返回／消费，1023测量，停车观察121点，新增停发120区间；snapshot／preview新增physics0。仍一次PLAY、无Lab reset、无新增simulate／fetch／render调用，实际arm与Camera无请求。

建议下一轮**独立额度**：正常1 fresh App；最多另1次仅针对启动／类型／序列化／策略传递／监督等有证据普通工程问题的恢复，总≤2 Apps、owned tree累计≤1800s。每App沿用constructor180s，停止态Stage≤120 updates且≤120s，PLAY≤2400 updates且≤360s，全树≤900s，closing≤60s且计入900s，末5s保留应急回收。物理总上限1031、source1027、目标903、测量1023、drain≤4。额度为两次原900s上限之和，不借用任何历史余额，本轮不预建attempt。

正常结束：到固定row1023完成实际观察并保存其真实分层结论，不要求PARK或preview必须PASS。提前停止：必要保护、数据／持久化失效、原预算或可信即时风险；保存有效前缀。四速度不合格和已审加速度DEVIATION本身不触发重试；有有效物理判别后不重复采样筛选成功。首点失败之后的合格段、合格样本数量可如实统计，但没有新“等待后确认”证书或滑窗。

需用户下一轮明确批准的合同变化仅是：新profile下四PARK速度的处置、固定观察完成与旧证书的分离、无控制权snapshot/preview脱离PARK前置，以及上述新的实施／真实预算。无须为本轮已经授权的SOURCE＋CPU工作再审批。本轮不实施这些改动、不启用arm／Camera／Host／MRTA／学习，不改PD／质量／惯量／gravity／mount／sleep／collision／solver／backend，也不设计真实制动或base-twist补偿。

## 8. 执行命令、保护与交付

工作目录均为`E:\Project\IsaacLab_HARL`，解释器验证为`C:\isaacenvs\isaac45_harl\python.exe`。实际CPU命令如下；`--extract`只执行一次完成的stream，缓存存在时会拒绝再次提取，分析输出也采用exclusive创建，不能当成无条件重复执行清单。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B -c "import sys; print(sys.executable)"
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/scope_check.py'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/terminal_analysis.py' --extract
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/terminal_analysis.py'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/check_candidate.py'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/scope_check.py' --final
```

仅新增本轮repro脚本／必要小型JSON、一份本报告和局部导航。保护核对限26个直接输入、真实user.config的bytes／size／mtime、HEAD/index及直接源码绑定；消费者另外16个直接源hash在其审计中核对，没有新建全仓／全installed／全资产库存。生产、正式Q、资产、installed、AGENTS与旧证据不修改，已有dirty／untracked保留。HEAD=`b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index SHA=`b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`。原TASK_PROGRESS正文保留，REPORT_INDEX仅当前主题局部更新；本轮新结果仍待审。

### 辅助证据对应

| 结论／检查项 | 文件位置 | 关键字段／定位 | 用途与限制 |
|---|---|---|---|
| 条件来源及旧处置 | [parking_source_audit.json](../../../../../../../../logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/parking_source_audit.json) | conditions、history_chain、direct_consumers | 9项条件和历史来源；不是外部标定 |
| 真正消费者与持续检查 | [consumer_source_audit.json](../../../../../../../../logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/consumer_source_audit.json) | consumer_matrix、direct_DLS_trace | 5用途、当前源码行号／hash；不冒充运行过 |
| 选段来源／原包／原controller | [terminal_sample.json](../../../../../../../../logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/terminal_sample.json) | rows905、static、raw_ref、prefix_checks | 必要原始片段，非完整raw副本／新运行凭据 |
| 终态／Scanner／CPU preview | [terminal_analysis.json](../../../../../../../../logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/terminal_analysis.json) | objects、parking_cpu、scanner、preview | 历史数值复算；不补真实handoff／采集资格 |
| 终态复算方法 | [terminal_analysis.py](../../../../../../../../logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/terminal_analysis.py) | extract、analyze | 一次完成stream；原纯数值函数／无commit分析副本 |
| 唯一候选及反例 | [parking_candidate.py](../../../../../../../../logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/parking_candidate.py)、[check_candidate.py](../../../../../../../../logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/check_candidate.py)、[candidate_cpu_results.json](../../../../../../../../logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/candidate_cpu_results.json) | 63 cases、historical_prefix、SYNTHETIC complete example | 处置原型支持；不验证新runtime接线 |
| 保护与最小交付检查 | [scope_check.json](../../../../../../../../logs/scan_assignment/20261021_cr12_parking_consumer_review/repro/scope_check.json) | before／after、source绑定、navigation | 直接范围保持、源码／配置／HEAD/index；无全仓库存 |
| 原阶段事实与真实退出 | [上一轮报告](CR12_TASK_STATION_ACCELERATION_DIAGNOSTIC_IMPLEMENTATION_AND_RUNTIME_REPORT.md)、[原supervisor_result](../../../../../../../../logs/scan_assignment/20261021_cr12_task_station_acceleration_diagnostic/attempt_01/supervisor_result.json) | 903消费、DEVIATION、PARK首错、41自然退出 | 旧事实保持，不重新运行或改写 |

`logs/`产物受当前忽略规则影响，仅本机工作区可取，不能暗示新checkout自动包含。本轮到定向审查、终态分析、唯一可实施候选与CPU验证为止；没有PARK_FIXED、持续稳定、真实handoff、立即扫描或实体安全结论。
