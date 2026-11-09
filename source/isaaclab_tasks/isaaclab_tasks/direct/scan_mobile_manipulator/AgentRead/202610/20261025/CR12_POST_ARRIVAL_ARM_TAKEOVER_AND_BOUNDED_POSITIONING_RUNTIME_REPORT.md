# CR12 到站后 Arm 接管：正式实施与有界定位运行

日期：2026-10-25。范围：当前 M1N1、robot/task0、FIXTURE_ONLY 的单 App 移动、固定观察和有限关节定位。前轮[设计](CR12_POST_ARRIVAL_ARM_TAKEOVER_AND_BOUNDED_POSITIONING_PLAN.md)已获本轮用户限定接受；本轮实现、权限与新增真实结果待 GPT／用户审阅，不自行签发 REVIEW PASS。

> 正式实施、针对性CPU、1次fresh App及独立raw复核完成：600笔真实双目标事务闭环，在n600满足原定位条件，结果为 **POSITIONED／MILESTONE_STOP**。旧PARK未成立、两次MOVE加速度DEVIATION、telemetry exit1及 **RESOURCE_CLOSEOUT FAIL** 均保留；不将定位成功汇总为全部PASS。

## 1. 十项直接回答

| 问题 | 本次结果 |
|---|---|
| 正式接线路径与旧默认 | 新显式 `cr12_task_station_arm_positioning_v1`；单 NumPy view → 原 FrozenPoseSegment／numpy_dls_actual → 原 CommandIntegrator → 受限 position／velocity targets → actual／原 PoseMonitor。旧 profile 的 ActualOnly 禁写和终止分支保持。 |
| fresh 前缀与 PARK／新准入 | fresh b=2；c0=1025、t0=8.541667112149298s，903 个 carrier 目标全部消费，121 点／120 停发区间完整。旧 PARK 为 NOT_ESTABLISHED，合格0/121；新 arm 准入按本轮批准合同独立成立。 |
| controller 转交 | 同 App、stop/seal 前一次转交；旧对象 `0x295d6a04820` 保留，新对象 `0x295d99011e0` 持续跨 callback。initial_q、previous、trust、generation、limits、DT 逐字段继承；初始 generation0，末600。 |
| 首笔实际命令 | 本次fresh计算的完整q_cmd／dq_cmd见第5节。c1025两setter均正常返回None、两readback与提交float32逐元素相等，随后commit/gen1；c1026取得第一actual反馈。 |
| commit 与下一反馈 | 运行记录600笔双目标事务、600 commit、600下一物理区间 actual 反馈；pending=null，partial=0。 |
| 误差与稳定窗 | 初始4.821504162mm／0.201437807°；末0.024482702mm／0.000833545°，max abs dq=0.000498307229rad/s；稳定121点、跨度1.000000052s。最小值与演化见后文独立表。 |
| 最终有限定位 | 原监视器在 n600、r1623／c1625 给出 POSE_REACHED，映射 POSITIONED；arm local time=5.000000261s。未发第601笔；无需跑满960。 |
| active 响应和保护 | 原 source、实际碰撞／接触、站位／挂接、FK／J／twist／FD、关节与 proposal 检查继续；运输 containment、被动 drift／M0 仅在 active 转为诊断。原两次 MOVE 加速度 DEVIATION 保留。 |
| 最后一笔及停止程度 | command600 在 c1624 提交并完成commit/gen600，c1625 获得其下一反馈并清空pending。之后禁止新增写入；drain1可能仍受最后PD目标作用，PHYSICAL_STOP=STOP_UNCONFIRMED。 |
| 预算与资源 | 1/2 App，所属树374.703s／累计2400s，physics1626／1991。40所属身份全部退出、force0／残留0；telemetry exit1使 RESOURCE_CLOSEOUT FAIL，app.close 返回 UNKNOWN。 |

Camera、CaptureRunner、Host、MRTA、learning 全部 NOT_RUN。POSITIONED 仅证明当前 fixture 的运动学 Scanner 在有限范围满足原定位条件，不证明真实相机曝光、采集、任务完成 C、实体机器人安全或多视点泛化。

## 2. 实施与权限

正式实现位于 `scripts/environments/`：

- `_cr12_arm_positioning_profile.py`、`run_cr12_arm_positioning.py`、`supervise_cr12_arm_positioning.py`：显式 profile、薄入口及原 owned supervisor 注册，独立2-App／2400s账本。
- `_cr12_arm_positioning_runtime.py`：复用 planar runtime 的物理循环、轨迹、owner 和原 source；c0先持久化前缀和只读分析，再接管。active sample在下一笔提交前持久化，旧 sample不会被同 boundary 的新 target/gen 回写。
- `_cr12_arm_positioning_adapter.py`、`_cr12_arm_positioning_session.py`：新 adapter 完整执行原初始化；仅私有双目标端口接受当前 phase／owner／controller／proposal／generation／one-use事务。原只读代理不开放 setter；原 ActualOnly 类不解除禁写。
- `_cr12_arm_positioning_contract.py`：主动 source 检查名、当前 target/gen、固定站位及明确的诊断转换；原 guarded 数字和 controller 数学保留。
- `_cr12_arm_positioning_supervision.py`：无 native 写对象的 raw 数值重建、原 monitor、事务、API和逐区间复核。相关正式 Q 为 `source/isaaclab_tasks/test/test_cr12_arm_positioning_*.py` 六文件。

共享修改限于必要接线：mounted adapter 的原 native-call 记录逻辑机械提取为 `guarded_native_call`；新端口先授权再调用该 helper，不通过父类调用或 monkey patch 绕过禁写。planar runtime 的显式钩子、scene 的 active geometry／两点预测、acceleration scope、sleep-off profile 注册、compact 摘要及监督注册同步接通。生产路径不依赖日期 repro 脚本。

相对本轮开始快照，另修改以下17个现有生产文件（均位于 `scripts/environments/`）；不是对HEAD既有dirty差异的归属认领：

| 相关部分 | 文件 |
|---|---|
| native端口与场景 | `_cr12_mounted_numpy_adapter.py`、`_cr12_mounted_transfer_scene.py` |
| 阶段与数值路由 | `_cr12_task_station_planar_runtime.py`、`_cr12_task_station_planar_contract.py`、`_cr12_task_station_planar_handoff.py`、`_cr12_acceleration_diagnostic_contract.py` |
| sleep-off显式注册 | `_cr12_sleep_off_observation.py`、`_cr12_sleep_off_override.py`、`_cr12_sleep_off_intervention_supervision.py` |
| 薄入口 | `run_cr12_mounted_transfer.py`、`run_cr12_task_station_planar_motion.py` |
| 证据、监督与关闭投影 | `_cr12_compact_evidence.py`、`_cr12_mounted_readiness_supervision.py`、`_cr12_mounted_transfer_supervision.py`、`_cr12_task_station_planar_supervision.py`、`_cr12_role_aware_closeout.py`、`supervise_cr12_carrier_poisson_reference.py` |

数值路径使用 fresh actual AGV、link6、q/dq 和原 floating Jacobian `[1,7,6,12]`，取 link6 行与 `6+joint_ids` 六列；单次 COM→link6 origin，再转 actual AGV。native目标为 C-contiguous float32 `[1,6]`，instance索引为 uint32 `[0]`。joint_ids 用于模型顺序映射，不作 articulation instance索引。固定 Scanner WORLD goal 未移动；initial_q／previous／trust／DLS增益、阻尼与monitor阈值未调参。

每笔依次为 durable intent → position attempt/return → velocity attempt/return → 同边界各一次目标 getter、独立copy及float32精确比较 → durable precommit → 原commit一次 → 下一actual及必要保护 → 原PoseMonitor。正常 None 返回有效；不把setter返回、target匹配、actual观测与POSITIONED合并成一个证据层。失败分支保留部分生效、commit后日志失败及pending，禁止重发或rollback。

原readiness／ActualOnly摘要保留旧对象generation0；active真值位于 `arm_positioning.session.controller`，末generation600。旧被动摘要不被回写成active证书，source上限1987也不要求成功后继续采满。

## 3. CPU 与 frozen 输入

运行前的 source-bound CPU01：**46 methods／109 subtests PASS**，32.328s；AST和py_compile通过，测试前后源码hash一致。覆盖新旧profile隔离、真实新runtime短fixture、一次状态继承、跨callback事务、None返回／部分写／读回与commit失败、source不被新目标污染、phase geometry和acceleration、n960停止与无961、Camera／Host权限不开放；同时执行7个短旧默认回归。合成fixture仅为CPU证据，没有把它当PhysX响应。

CPU屏障拒绝 omni／carb／isaacsim／isaaclab／torch／pxr／warp／cupy／usdrt／cuda，Apps／physics／CUDA均0。几何fixture使用实际URDF／OBJ collision bounds及正式中点／终点预测函数；不宣称连续扫掠安全。

App preflight冻结147个直接输入，记录本轮CPU、设计oracle和已接受sleep-off小结果引用。历史缓存仅供CPU／设计，不作为本次native状态。运行期间 frozen inputs一致；后述投影修复发生在App退出之后，原preflight和结果保留。

离线端点修复CPU02：**8 methods／25 subtests PASS**，0.938s。只为新profile允许原c0与最终active两个端点，并分别绑定精确sequence、payload和边界；其他profile仍要求旧单端点。

最终reviewer修复CPU03：**15 methods／58 subtests PASS**，1.094s；测试前后源码hash一致。覆盖ARM原生pair时钟与原owner严格匹配、终态source／endpoint／terminal／seal绑定、private cleanup注册及缺marker反例；另验证索引与原线性筛选保留相同顺序、同一对象和重复项，缺包／重复包／错owner／篡改仍被拒绝，接触0.11N仍触发原物理失败。三轮CPU分别保留，不能把重叠测试累计成独立覆盖数。

## 4. 唯一 App、fresh 前缀与接管

沿既有 GUI／D3D12、私有用户配置、GPU dynamics／TGS、Fabric-off、floating CR12、excluded fixed mount、kinematic carrier、单CPU NumPy SimulationView及串行legacy owner。首次PLAY前仅当前articulation的匿名session sleepThreshold置0，原composed值和edit target恢复记录保留；资产、PD、质量／惯量、重力、碰撞、solver、stabilization未改。

原 N900／903目标路线从fresh实际状态编译，到固定站位 `(0.3,0,0.053,pi/12)`；前缀 joint target 写入和commit均0。c0前source完整，固定观察121点／120真正停发区间完整。旧PARK首不合格在r903／c905：root线速度0.000104605878m/s、角速度0.000180939116rad/s，分别超过旧1e-4门；carrier两速度均121点合格，root线速度仅3点、角速度0点合格。未伪造PARK PASS，也未追加静止阈值或等待窗口。

sleep查询仍仅原row919和1023，两次原生返回bool False；不新增active轮询、不以sleep代替source检查。原前缀只读snapshot、analysis与source持久化后，于c0一次转交。起点为本次 actual Scanner `[0.443030923605,-0.116966485977,2.887994527817]`m；固定goal平移 `[0.447688039774,-0.115718536072,2.887966378066]`m。这些fresh数值即使与旧fixture一致，也不来自历史状态注入。

## 5. 实际命令、误差演化与最终有效反馈

独立复核从本次raw逐笔重建原reference、NumPy DLS／量化／积分器与PoseMonitor，确认600笔实际事务和下一actual反馈。首笔command1在c1025、t=8.541667112149298s提交，模型顺序的目标为：

```text
q_cmd  = [-3.452247256063856e-05, -1.4497410120384302e-05, 3.0614592105848715e-05,
          -5.360361319617368e-05,  2.0032476459164172e-04, 1.6431359108537436e-04]
dq_cmd = [0.0, 5.456968210637569e-10, 0.0, 0.0, 0.0, 0.0]
```

q单位rad、dq单位rad/s。两setter依序正常返回None；本边界position／velocity readback与各自实际float32目标精确相等，durable precommit之后commit一次，generation0→1。原c0提交前source保持不变。下一actual在c1026、t=8.550000445917249s取得，source COMPLETE，监视器RUNNING：fixed-goal误差4.821338110mm／0.200131209°。首笔intent raw序号65317、两readback为65328／65331、commit为65333、feedback为65392；原提交前source引用65260。近零首dq为本次fresh数值路径的结果，未加dither或人为放大。

| arm n | global row／completed | local time(s) | fixed-goal位置(mm) | fixed-goal姿态(°) | reference位置(mm) | max abs dq(rad/s) | 稳定点数 |
|---:|---|---:|---:|---:|---:|---:|---:|
| 1 | 1024／1026 | 0.008333334 | 4.821338110 | 0.200131209 | 0.000509339 | 0.003809873 | 0 |
| 120 | 1143／1145 | 1.000000052 | 4.629309427 | 0.191647093 | 0.306908253 | 0.000771524 | 0 |
| 240 | 1263／1265 | 2.000000104 | 3.283229969 | 0.136283963 | 0.872490181 | 0.001495415 | 0 |
| 347 | 1370／1372 | 2.891666817 | 1.482785693 | 0.060915397 | 0.836171014 | 0.001512225 | 0 |
| 480 | 1503／1505 | 4.000000209 | 0.197506808 | 0.007722779 | 0.197506808 | 0.000654404 | 1 |
| 540 | 1563／1565 | 4.500000235 | 0.069162211 | 0.002657723 | 0.069162211 | 0.000520764 | 61 |
| 600 | 1623／1625 | 5.000000261 | 0.024482702 | 0.000833545 | 0.024482702 | 0.000498307 | 121 |

“reference位置”也是actual相对当步reference的误差；完整reference矩阵、reference姿态误差及actual q/dq保存在600行独立表。n347虽然进入目标误差范围，reference仍未完成，不能提前授予POSITIONED。n480开始原稳定窗，n600达到121点／1.000000052s。

初始c0误差是4.821504162mm／0.201437807°，与首反馈不同。600个反馈中的位置、姿态最小误差均出现在n600，分别为0.024482702mm／0.000833545°，恰为最后有效反馈；不是挑选中途最优点。max abs dq全active峰值0.003809873248rad/s在n1，最小0.000368769630rad/s在n35，末值0.000498307229rad/s。最后partial为0、first_failure=null，未将drain计入这些统计。

末笔 command600 在c1624、t=13.533334039151669s提交：

```text
q_cmd  = [-0.000133971727336757, 0.00258623878471553, 0.00122314714826643,
           0.000339897000230849, -0.000654019822832197, -0.00000487555189465638]
dq_cmd = [-0.0000316783552989364, -0.0000282470136880875, 0.000142869539558887,
           0.0000502495095133781, -0.0000839517451822758, -0.0000208194796869066]
```

下一反馈c1625、t=13.541667372919619s：

```text
q_actual  = [-0.0000569733711017761, 0.00361215067096055, 0.00350877665914595,
              0.000191662780707702, 0.00159064424224198, -0.000131545792100951]
dq_actual = [-0.000276983017101884, 0.000407185114454478, -0.000011362018994987,
              0.00049830722855404, -0.000107047017081641, 0.000390552508179098]
```

actual q不要求等于本笔q_cmd。原Scanner成功门为位置误差≤2mm、姿态误差≤0.25°、max abs dq≤0.01rad/s；4秒reference完成后还须连续121点、跨度≥1s。原monitor以arm local n及`t−t0`运行；reference使用DT=1/120s，native h=0.008333333767950535s分别记录。稳定窗口包含于960tick预算。最终有效结果为n600的完整反馈，无末尾partial、未完成目标或pending；退出drain不补稳定样本、source或成功证据。

## 6. 主动诊断与保护

主动phase仅将运输containment、原短停发50µm／1mrad漂移和50µm M0传播转为ACTIVE_DIAGNOSTIC，保留原M0和row903参考，不逐步重锚。原实际collision mesh地面／非邻接AABB、carrier几何、禁止接触对、actual→proposal中点／终点FK、0.5mm／1mrad固定站位及挂接、原joint/proposal限制继续执行。

独立复算的600个active source均COMPLETE、必要保护无失败；以下仅统计主动阶段：

| 量 | active极值 | 处置／范围 |
|---|---:|---|
| actual AGV固定站位误差 | 最大0.000620314mm／0.002475834mrad | 保留0.5mm／1mrad门 |
| carrier-root挂接误差 | 最大0.000780345mm／0.002455371mrad | 保留0.5mm／1mrad门 |
| root线／角速度 | 最大0.000183154m/s／0.000269859rad/s | 原base运动门保留 |
| root FD线／角误差 | 最大0.000196202m/s／0.000292720rad/s | 原0.0017／0.0025门保留 |
| root线／角加速度 | 最大0.011650711m/s²／0.019477486rad/s² | 原0.1012／0.3012预算诊断；active新增DEVIATION0 |
| frozen M0传播误差 | 最大0.000605366mm／0.002455371mrad | ACTIVE_DIAGNOSTIC，保留原参考 |
| row903→actual AGV漂移 | 最大0.000478031mm／0.001424420mrad | ACTIVE_DIAGNOSTIC，未重锚 |
| carrier相对row903漂移 | 位置／姿态均0 | ACTIVE_DIAGNOSTIC |
| moving部件运输包络余量 | 最小59.904447mm | containment只作主动诊断；fixed边界原值最小−2.22e−16m保留 |
| arm碰撞mesh最低world z | 最小1.239998359m | 原地面／非邻接AABB检查保持 |
| 8对象禁止接触对最大力 | 全active均0N | 原接触包逐项复核；允许支撑net force单独记录 |

每笔原中点／终点FK预测也独立重建并通过。这些AABB和两点检查不证明连续扫掠安全。

全1625组source累计的最大原守卫数值：root/body位置差6.1439062e-8m、twist差0；FK位置1.9421850e-6m／角9.1783775e-7rad，Jacobian差1.5124513e-6，瞬时twist差3.8882956e-8。这里是全程累计，不能称为active-only峰值。

末active root tracking=5.5816226e-7m／2.1178848e-6rad，base速度0.000127910352m/s／0.000237061517rad/s；原FD误差0.000146826993m/s／0.000237061517rad/s。末接触8对象禁止对最大力均0N；AGV允许支撑的net force不等于禁止对碰撞。

加速度显式覆盖r1024…1983，首active pair使用c0→c0+1，原两项加速度model budget只记录诊断。实际1623个测量区间均已观测，UNKNOWN0／gap0；两次DEVIATION仍在MOVE r695、r723，数值0.103039394756和0.104475410064，对原0.1012预算；active无新增超限。不改变原DEVIATION或将诊断当全部物理模型已验证。

## 7. 预算与关闭分层

| 项目 | 本次实际 | 上限 |
|---|---:|---:|
| fresh App／累计所属树 | 1／374.703s | 2／2400s |
| 每App全所属树 | 374.703s | 1200s |
| constructor | 8.797s | 180s |
| 停止态Stage | 11updates／8.125s | 120／120s |
| PLAY | 1626updates／353.375s | 2400／720s |
| closing（监督记录closing_begin→所属树退出） | 2.203s | 60s，已计入全树 |
| physics started／completed／pending | 1626／1626／0 | 1991／1991 |
| physics组成 | init2＋prefix1023＋arm600＋drain1 | init≤4、测量≤1983、drain≤4 |
| 原source acquisition／update | 1625／1625 | 各1987 |
| 原8 source getter | 各1625 | 各1987 |
| position／velocity setter | 各600 attempt／return、exception0 | 各960 |
| 成功commit／下一actual反馈 | 600／600 | 各960 |
| position／velocity target getter | 各2225=1625source＋600提交后 | 各2947 |
| carrier提交／返回／消费 | 903／903／903 | 各903 |
| sleep query | 2，active0 | 原稀疏上限3 |

get_coms另有初始化static parameter读1次，实际总1626，单独保留，不混入source acquisition。无额外root/link补读、refresh、手动physics、第二view／owner、Lab reset、root／joint state写或其他控制口。只创建实际发生的attempt_01；未使用恢复槽，不因资源失败筛选重跑。

资源事实：target Python PID30404、Conda PID26572退出0；40所属身份为CORE8／AUXILIARY30／UNKNOWN2，39个exit0，UNKNOWN telemetry PID7032退出1；force0、剩余0。8个CORE身份实际均exit0，原policy要求的 `core_normal_exit_observed` marker仍被UNKNOWN telemetry exit1阻塞；因此CORE aggregate／RESOURCE_CLOSEOUT为FAIL，不表示CORE进程发生非零退出。原角色和退出规则保持，不能将“全部退出”写成“资源成功”。app.close调用已观察，返回尾部未观察，仍UNKNOWN。`STOP_UNCONFIRMED`独立于进程全部退出：最后PD目标可能作用于drain，本次无安全停止／可复用Host释放协议证明。

## 8. 独立复核、投影修复与原始记录

原自动监督退出1，保留 `MILESTONE_STOP` 与原结果；首次raw reviewer报 `Static event reference is broken: execution_endpoint_state`。原因是新phase合法保留c0与最终定位两个端点，旧投影只接受一个。该错误不改变已有物理反馈，也不能直接授予独立复核PASS。

App退出后的修复均为读取既有证据的接口接线，不重跑native，也不改变数值门：

1. 新profile的两个合法端点分别绑定c0前缀与最终active sequence／payload／clock，旧profile保持单端点。
2. ARM private exit加入原cleanup注册；原result已有private cleanup RETURNED，原自动completion=false来自漏注册，修复只纠正投影，不重新执行cleanup、不补app.close返回。终态证明绑定已独立复算的最后事务、完整source、endpoint、terminal和durable seal。缺失旧last-sample耗时marker不推造，耗时仍NOT_RECORDED；其他真实关闭marker仍检查。
3. 新 `arm_positioning_*` 事件原生 `[count,time]` 时钟加入明确ARM schema分支，继续匹配当前串行owner：count严格相等，time沿原clock_tolerance。未知schema、错误count／time／owner仍拒绝。
4. 原contact／getter选择器改为当前可见rows的有序引用索引；保留原数量、顺序、owner、clock、packet和数值断言。只消除重复全表扫描，不删物理或事务复算。

第一轮离线CPU读取并校验原raw，在2805.594s后因第三项时钟投影缺失而停止，错误与trace保存在 `offline_review_01.json`／`offline_trace_01.txt`；此前计算已经推进到串行复核，但没有完整独立结论，不将其标为PASS。原缓存进程正常退出；CPU03通过后，新进程重新加载全部修正模块，进行一次必要的新完整decode，校验SHA与第一次完全一致并绑定CPU03源码。原自动监督也曾读取raw，因此不声称整轮只读一次。原结果、preflight、command、ledger、console与raw均不覆盖。

离线CPU是在App所属树全部退出后另行启动的独立进程；其耗时单独报告，不属于374.703s的所属App树计时。原App没有延长PLAY、追加physics或恢复运行。

本次原始 `probe_trace.jsonl`：475,085,149字节、112,724行；SHA256：

```text
bc0c93c54afc2918c3ec79f0027e3a14a75763bfafb18b7fff6af6b65147d4d6
```

最终 `offline_review_02.json` 为 **REVIEW_COMPLETE**，总341.719s（raw读取／SHA／prefix检查14.547s）。原数值、600笔事务、完整反馈、source／几何／接触、API计数及串行owner复核完成；16项completion检查成立，独立分层仍为PARK NOT_ESTABLISHED、ARM_POSITIONING POSITIONED、CORE_EXIT／RESOURCE_CLOSEOUT FAIL。两类结论不能互相覆盖。

最终source raw112714、endpoint112716、terminal112717、probe_sealed112718依原顺序绑定；seal前缀止于112717、474868174bytes、SHA `f9416d20bb8dc7b0917a1b191750502b0d8305c12a48031bb8a6548ca2ad9b3d`。原终态与stop-intent均为c1625；最后sample耗时仍NOT_RECORDED，未补造旧marker。600行 `arm_interval_table.json` 包含n、row／clock、reference与fixed-goal误差、actual q/dq、readback／commit／generation／feedback引用及失败项；数值提取见 `report_numbers.json`。原始artifact hash复核不变。

## 9. 实际命令、保护与停止边界

工作目录 `E:\Project\IsaacLab_HARL`，固定解释器 `C:\isaacenvs\isaac45_harl\python.exe`。本次主要命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_arm_positioning/repro/run_cpu.py 01
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_arm_positioning/repro/prepare_arm.py --attempt 1 --reason logs/scan_assignment/20261025_cr12_arm_positioning/repro/attempt_01_reason.json --cpu logs/scan_assignment/20261025_cr12_arm_positioning/repro/cpu_arm_01.json
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_arm_positioning.py --attempt 1
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_arm_positioning/repro/run_cpu.py 02 test_cr12_arm_positioning_supervision.ArmPositioningSupervisionTests
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_arm_positioning/repro/offline_review.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_arm_positioning/repro/run_cpu.py 03 test_cr12_arm_positioning_supervision.ArmPositioningSupervisionTests
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_arm_positioning/repro/offline_review_repaired.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_arm_positioning/repro/report_numbers.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_arm_positioning/repro/update_navigation.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261025_cr12_arm_positioning/repro/protect_scope.py --final
```

上述runtime命令为已发生记录，不是下一次运行授权。监督实际启动的完整argv、私有config和Kit窗口参数见 `L/attempt_01/command.json`；其沿用的 `--enable_cameras` 是启动选项，本次camera_requests=0、无业务Camera ON/OFF或CaptureRunner，不等于运行了采集。

最终 `final_integrity.json` **PASS**：直接历史15、installed26、资产30、真实用户配置（含size／mtime）、AGENTS、HEAD/index保持；既有125个直接source基线中仅上述17个授权文件改变。HEAD仍为 `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index SHA仍为 `b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`。新8个生产文件／6个正式Q、主报告／导航和本轮repro属于授权新增；Stage临时覆盖未保存到资产。历史PARK／source失败、DEVIATION、telemetry及预算不回写，已有无关dirty/untracked不清理，不作Git写操作。

导航只作局部更新：TASK_PROGRESS前置本轮摘要，原125711字节正文作为后缀逐字节保持；REPORT_INDEX仅替换CR12当前状态／主报告两行并保留已接受设计入口，其余主题和历史尾部不变，证据见 `navigation_delta.json`。

本轮在有限结果与报告完成后停止。Camera／采集／Host／MRTA／学习、长期循环、任意视点、实体机器人和下一App均不自动执行。

## 10. 辅助证据对应

下列 `L/` 为仓库根相对 `logs/scan_assignment/20261025_cr12_arm_positioning/`。日志受既有ignore规则影响，仅本机可取，不暗示新checkout自带证据。

| 结论／检查 | 位置 | 定位与限制 |
|---|---|---|
| 原输入、授权及预算 | `L/repro/authorization.json`、`baseline.json`、`app_ledger.jsonl`；`L/attempt_01/preflight.json` | 原冻结输入和实际1个App；历史oracle不是fresh native |
| 正式CPU | `L/repro/cpu_arm_01.json/.txt`、`cpu_arm_02.json/.txt`、`cpu_arm_03.json/.txt` | 源码hash／实际测试选择器／屏障；SYNTHETIC不是PhysX |
| 唯一App原结果 | `L/attempt_01/result.json`、`probe_result.json`、`supervisor_result.json` | runtime定位、原投影错误、原exit1／资源FAIL均保留 |
| 原始source与事务 | `L/attempt_01/probe_trace.jsonl` | 112724行，完整SHA见上文；由独立表引用raw序号 |
| 独立复核与修复 | `L/repro/offline_review.py`、`offline_review_repaired.py`、`offline_repair_before.json`、`offline_review_01.json`、`offline_review_02.json`、`report_numbers.json` | 退出后的CPU重建，01失败保留；无新增native，原artifact hash保护 |
| 逐arm区间 | `L/attempt_01/arm_interval_table.json` | n、row／clock、reference／monitor、actual q/dq、命令及读回／commit／反馈raw引用、generation和失败 |
| 关闭与角色 | `L/attempt_01/entry_trace.jsonl`、`process_roles.jsonl`、`force_events.jsonl` | 实际enter/return及owned身份；app.close返回UNKNOWN |
| 保护与导航 | `L/repro/protect_scope.py`、`final_integrity.json`、`navigation_delta.json`；[当前交接](../../TASK_PROGRESS.md)／[主题导航](../../REPORT_INDEX.md) | 有限直接输入保护，原交接后缀及索引其他内容保留，不改历史报告或AGENTS |
