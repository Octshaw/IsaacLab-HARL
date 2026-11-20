# S3-C2-N30 — High-Configuration Single-CR12 Native Retest After Journal Repair

日期：2026-11-20。工作区：`E:\Project\IsaacLab_HARL`。本报告仅覆盖当前唯一单CR12实验，不是MRTA训练Episode或M3/N50完成证明。

## 结果：B类，高构型已到达，撤速前缀因原命令条件停止

App **1/1**；completed Physics **4017/5000**；Native所属资源wall **946.390/1800秒**（PLAY918.578秒）。N29修复的首source/admission及原903运输、120步观察、真实Arm接管、2925步定位全部通过。实际在Physics3950达到切换点；撤速反馈 **66/120**，保持 **0/240**。Physics4016提出下一撤速目标时，joint_3候选与actual差超过原0.035rad，走原失败封存、停止和drain；未重启或调参。

唯一原始数值review为 **verified=true、complete=false**，支持实际已执行前缀的一致性。末状态joint_3目标速度降至0.017609596rad/s，Native dq却升至0.198547766rad/s，active位置超前0.035501689rad，FD−dq为−0.132780004rad/s。高构型模型重力作用力矩从+30.174245增至+31.883145Nm；实际drive torque及饱和仍UNKNOWN。另有非阻断sidecar序列化缺陷，不能声称全部记录链通过。

## 历史依据与本轮变更

N28在Physics1首次source后错误消费Journal整数回执（`record["last_sequence"]`），完成Physics2含drain即停止，运输、Arm接管和高构型均未执行。N29只修复单机source、route admission两处整数回执消费，通用DurableJournal保持原合同；19项CPU测试与有限合成运输/接管/撤速/保持验证通过，但不能替代Native。

N30没有生产源码修改。启动前重新生成差异，确认当前源码逐字节等于N29最终patch；对比N28原284项direct inputs，只有上述runtime和原测试fixture两文件变化，另加入N29新增真实Writer测试后本次冻结285项。当前解释器导入路径及run入口绑定均指向工作区修复版本。N25/N26入口、原M3控制/场景及通用Journal未改。

允许差异只有N29已批准修复、N30独立group/attempt、当前hash/freeze、运行时间/进程/日志身份。N28失败preflight、raw、review及N29记录保留；没有覆盖旧冻结源码。既有controller、drive、PD、质量/COM/惯量、重力、几何、站位、Scanner/Camera/EE转换、0.035rad以及Physics/关闭机制均保持。

## 源码、资产与实验合同

HEAD `c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，branch `main`；index SHA256 `3dbfea261a220e2729ceb26c89610875081fd6283484e84971e57dbbfae6d6bb`。已有dirty/untracked保留，未进行Git写操作。

| 冻结输入 | SHA256 |
|---|---|
| `_cr12_high_configuration_probe.py` | `3cf02e092c9cdbd20420846104ff4d09a2b92b9499ec92245921d3493ce587cd` |
| `run_cr12_high_configuration_probe.py` | `de721cb072af11cbaf8902e545f45f8501ea41eadb2774bf2440bef89e643dd8` |
| `_cr12_high_configuration_supervision.py` | `d7cdbb4b063b28c006b77e7177ec0a8ff9e08b1e0b38ec361cc630c42e667541` |
| `supervise_cr12_high_configuration_probe.py` | `b375b3d78677899b3708814636a51e7e42233f4a6445183942073eae25d6bbfd` |
| derived `cr12_fixed_lift0.urdf` | `7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9` |
| entry `cr12_fixed_lift0.usd` | `c4e055af6761c0320fad4d560b35dd3529d620b86fbb508b0fa7ea18054a2d29` |

完整输入、资产及installed-source身份见本轮preflight；N29最终源码另存于本轮`repro/frozen_source`。不复制历史大raw。Isaac Sim 4.5；本次console的实际startup记录为`omni.physx-106.5.7`和`omni.physx.tensors-106.5.7`（console行4120、4184），不能用已注册但未选中的106.5.3替代。底层PhysX SDK精确版本未另取直接证明，UNKNOWN。

只创建原r1的一台六轴mounted CR12，7个机器人body、原carrier/mount、self/ground/carrier碰撞。无另外两机器人、完整N50工件、任务Camera或扫描RenderProduct；缺少工件不证明原M3接触影响已排除。自然初态不写历史q/dq，不强制回零。

原初始AGV站位 `(-4.72893981915084,-0.08516060375725922,0.053,0)`；task29执行站位 `(-4.853123606282808,-0.0620021737085206,0.053,0)`。原Scanner world goal的平移为 `(-4.01877725844,-0.2120009484,1.442001036)`，旋转为 `[[0,-1,0],[1,0,0],[0,0,1]]`，来源及挂载链沿用正式配置。`layout-b-m3n50-controlled-long27000`仅是原场景选择身份，本次运行wall上限仍是1800秒。

场景为GPU Physics、NumPy Tensor frontend、TGS8/2、120Hz、Z-up、米制、Asynchronous；重力9.8100004196167，Fabric off，suppressReadback false。六轴Kp `[200,4000,2000,200,1000,150]`，Kd `[20,550,166,12,37,7]`，maxForce `[20,60,30,10,10,5]`，原angular force drive；不更改maxVelocity、关节边界或物理参数。

运输由本次真实source及原编译器生成，随后120步到站观察；以本次actual状态建立`actual_start_ff_previous_reference_dls_v1`。达到实际session local feedback2925后，以最后成功提交且readback一致的q/v target切换。120步撤速采用原cosine权重、float64累计、float32位置以及相邻量化位置差分速度；随后固定末position target、velocity target=0保持240 interval。原有效首错仍立即停止。撤速/保持不再套用定位Scanner完成条件，但不新增任何物理失败阈值。

## CPU准备与实际命令

在当前修复字节下，真实DurableJournal→真实writer→实际入口consumer的首source/admission/carrier提交、真实fsync失败传播、不同team writer合同、撤速独立标量数学共4项测试通过（4.824秒）。复用N29已完成的903运输+120观察+接管+3提交连续合成前缀、明确跳过完整定位的120/240合成实验段以及10项N25/N26回归；没有重跑长MRTA/HAPPO或N15轨迹。合成checkpoint不作为Native高构型证据。

以下命令的工作目录均为仓库根；解释器实际为`C:\isaacenvs\isaac45_harl\python.exe`。`$n30Group`在下列PowerShell片段内代表本轮独立group。

```powershell
$n30Group = 'logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest'
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B "$n30Group/repro/prepare.py"
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B scripts/environments/supervise_cr12_high_configuration_probe.py --output $n30Group --prepare --preflight-input "$n30Group/repro/preflight_input.json" --attempt 1
& C:/isaacenvs/isaac45_harl/python.exe -X utf8 -B scripts/environments/supervise_cr12_high_configuration_probe.py --output $n30Group --attempt 1 *> "$n30Group/repro/native_supervisor_console.log"
```

前两步不创建App；最后一步是唯一Native。真实展开命令与target argv保存于`attempt_01/command.json`。使用原supervisor、Windows Job和原关闭机制，没有第二套进程管理、watchdog、warmup或重启。上限App1、completed Physics5000、所属资源wall1800秒；不是要求耗尽额度。

## Native来源与阶段闭环

新group `logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/`，仅`attempt_01`。原生事件仍沿用生产协议的`n28_*`名称，属于本轮新日志，并非读取旧N28运行。第一、第二source的Journal sequence为28、45；admission54（passed=true），route_begin55，首carrier_attempt56、commit57。CPU已核对直接消费int；本轮真实source、admission和首target链没有N28的TypeError。

| 阶段 | 本轮实际范围／结果 |
|---|---|
| 自然初始化、路线编译 | Physics1/2；原生编译903 targets，120 no-submission观察 |
| 原r1运输 | Physics2开始提交，Physics905取得第903次反馈；903/903 |
| 到站观察 | Physics906–1025，120/120；无历史q/dq写入 |
| Arm接管 | Physics1025，source19243，takeover19256；previous与generation0从真实旧controller移交 |
| 原定位 | Physics1026–3950，local1–2925；2925次成功关节提交和反馈 |
| 切换 | Physics3950，local2925、owner_token3950、generation2925；使用Physics3949最后成功提交且读回一致的q/v |
| 撤速 | Physics3951–4016，66次成功提交/反馈；第67项候选被拒绝，未setter、未commit |
| 固定目标保持 | 未进入，0/240；不存在保持终点或稳定偏置证据 |
| 关闭drain | Physics4017，1步；原预计完整实验4311步未到达 |

总关节成功commit2991=2925+66，carrier commit903，main boundary4016条。没有额外Physics推进、PRE getter、第二次kinematic同步、任务Camera ACK、Claim、Complete、Reward或Collector。实际joint_state_writes=0。当前约束净增量0。

## 高构型身份与joint_3响应

本次自然运行在Physics3950保存的actual q如下（rad）：

```
[-0.000000112394, 0.238460138440, 0.453279256821,
  0.000745931407, -0.686552822590, -0.180242210627]
```

与N27已保存的N21/r1/Physics3950 actual q逐项差为0；dq和root矩阵也逐项相等。这是本次已记录结果的比较，不是初始化输入或强制一致条件，不据此推断一般确定性。此处“高构型”指批准的local2925高负载观测点，不是task29终点。

切换时当前root的平移为`(-4.853124618530273,-0.06200258433818817,0.05300074815750122)`，旋转矩阵：

```
[[ 0.999999999953436,  8.313612650203428e-8,  9.649928642376340e-6],
 [-8.310498278875215e-8, 0.999999999994789,  -3.227352022253867e-6],
 [-9.649928910635598e-6, 3.227351220146435e-6, 0.999999999948232]]
```

切换的六轴committed q/v、reference、source、owner和generation保存在review.switch与analysis.switch。joint_3起始target为0.436860829592rad、0.041753053665rad/s；actual为0.453279256821rad、0.048822008073rad/s。所有下表误差定义为`e_q=active position target−actual q`、`e_v=active velocity target−actual dq`；active target是在前一边界成功提交、作用于当前反馈interval的目标。

| 状态 | Physics | q3 | active q3 target | dq3 | active v3 target | e_q3 | 模型gravity3 Nm |
|---|---:|---:|---:|---:|---:|---:|---:|
| 自然首反馈 | 1 | 0.000030809 | 0.000000000 | 0.006649093 | 0.000000000 | -0.000030809 | 2.176158711 |
| 运输末 | 905 | 0.002142477 | 0.000000000 | 0.000072793 | 0.000000000 | -0.002142477 | 2.343869555 |
| 120观察末/接管 | 1025 | 0.002149976 | 0.000000000 | 0.000018640 | 0.000000000 | -0.002149976 | 2.344975956 |
| 定位local1000 | 2025 | 0.029395405 | 0.026211267 | 0.008887043 | 0.008790269 | -0.003184138 | 4.173973807 |
| 定位local2000 | 3025 | 0.179449260 | 0.170871615 | 0.027239934 | 0.026441216 | -0.008577645 | 14.073026008 |
| 定位local2800 | 3825 | 0.409477890 | 0.394202232 | 0.040253654 | 0.040036440 | -0.015275657 | 27.858359042 |
| local2925切换 | 3950 | 0.453279257 | 0.436860830 | 0.048822008 | 0.041753054 | -0.016418427 | 30.174244725 |
| 撤速第66反馈/首错边界 | 4016 | 0.490307033 | 0.454805344 | 0.198547766 | 0.017609596 | -0.035501689 | 31.883145378 |

撤速实际覆盖0.550000029秒。joint_3 actual继续向模型重力正方向移动：q3从0.453279257到0.490307033rad，超前从0.016418427增至0.035501689rad，未见位置误差变号或进入固定保持稳定偏置。v_target从0.041753054降至0.017609596rad/s，Native dq从0.048822008升至0.198547766rad/s；最后e_v3为−0.180938169rad/s。接近原maxVelocity约0.2仅是观察，不是drive限幅或饱和标志。

### 首错的精确含义

`COMMAND_REJECTED / PoseCheckError / Accumulated command error exceeds 0.035 rad`发生在Physics4016、local2991、撤速第66项反馈之后，原`CommandIntegrator._proposal_limits`检查下一候选。0.035是**新候选与当前actual的准入条件**，不等同于所有已作用目标反馈误差的即时停机线。

Physics4015的active误差虽为−0.035100371，下一候选k66与该actual之差为−0.034953624，符合原条件，因此成功提交。Physics4016准备k67，量化候选q3=0.454947620630，与actual之差−0.035359412432，超过原限值；k67未提交。最后已提交k66仍为0.454805344343，其反馈误差−0.035501688719。离线依原cosine标量公式重算得到上述结果，保存于failure_detail.json；不是放宽阈值或补做未执行步。

## 重力模型与其证据边界

复用N27纯CPU串联链Jacobian模型，在本次保存的q/root上计算`sum(Jv_COM.T @ m*g)`；静态hold compensation为其负号。当前7个body质量/COM与N27对应原生记录逐项相等，总质量82.8603663444519kg；COM xyz直接是body-local平移，未再乘主惯量轴四元数。模型全部使用本次状态，没有用历史轨迹替代本次响应。

切换gravity3=+30.174244725270Nm，与N27/N21同状态差为0；所需静态hold=−30.174244725270Nm，绝对值/30=1.005808。末反馈gravity3=+31.883145377756Nm，hold=−31.883145377756Nm，绝对值/30=1.062772。重力正向与actual超前同向，支持重力负载参与该响应，但模型不包含全部惯性、耦合、接触和求解器作用，不能独立证明实际drive输出或饱和。

N24式PD代理在切换和末反馈分别约−34.010301、−101.039114Nm；这些只是`2000*e_q+166*e_v`的代数值，不是PhysX实际drive torque。optional projected force、external actuation input也不能替代独立drive输出。**实际drive torque=UNKNOWN；实际drive saturation=UNKNOWN。**

## FD−dq与link交叉核对

FD使用相邻实际clock的`(q[n]−q[n−1])/(sim_time[n]−sim_time[n−1])`，不使用wall时间或错误的名义间隔。本轮H=0.008333333767950535秒；命令积分沿用原1/120秒。

| Physics | 撤速反馈k | joint FD3 | Native dq3 | FD3−dq3 | link相对pose FD3 | link相对angular velocity3 |
|---|---:|---:|---:|---:|---:|---:|
| 3950 | 0 | 0.044599769 | 0.048822008 | -0.004222239 | 0.044588552 | 0.048821989 |
| 3970 | 20 | 0.059741732 | 0.121420965 | -0.061679232 | 0.059724334 | 0.121420942 |
| 3980 | 30 | 0.074758526 | 0.177443564 | -0.102685038 | 0.074738812 | 0.177443541 |
| 4000 | 50 | 0.076625343 | 0.198182210 | -0.121556867 | 0.076628930 | 0.198182181 |
| 4016 | 66 | 0.065767762 | 0.198547766 | -0.132780004 | 0.065746121 | 0.198547751 |

定位前缀joint_3最大绝对FD−dq为0.004222239rad/s；撤速末达到−0.132780004rad/s，与N21后段约−0.133545量级相近。撤速66条中，link angular velocity投影与Native dq3最大差9.9272e−8rad/s；link相对pose FD与joint FD3最大差3.9075e−5rad/s。即位置差分彼此一致，速度getter也彼此一致，但两组之间显著分离。

本次单机已复现该差异，不必依赖三机同时运行才出现；仍不能把端点速度和区间平均速度不同直接判为PhysX Bug，也不能据无工件实验排除全部原M3影响。当前证据尚未区分积分/求解器位置修正、速度限制和力限制等机制各自的贡献。

## 其他关节与六轴必要结果

下表为最后实际反馈Physics4016；单位rad、rad/s、Nm。模型hold各轴为gravity的负值。完整六轴各阶段范围、目标和误差在analysis.json与six_axis_response.csv。

| 轴 | actual q | e_q | actual dq | active v target | e_v | FD−dq | model gravity |
|---|---:|---:|---:|---:|---:|---:|---:|
| joint_1 | -0.000033701 | -0.000828115 | -0.013606410 | 0.000045507 | 0.013651916 | 0.015481177 | -0.000134925 |
| joint_2 | 0.248530179 | -0.018240049 | -0.026334094 | 0.009010434 | 0.035344528 | 0.037694143 | 56.447935746 |
| joint_3 | 0.490307033 | -0.035501689 | 0.198547766 | 0.017609596 | -0.180938169 | -0.132780004 | 31.883145378 |
| joint_4 | 0.001525452 | -0.023901324 | -0.086046539 | -0.000807568 | 0.085238971 | 0.087676400 | 4.825596715 |
| joint_5 | -0.714600146 | -0.002681553 | -0.126492500 | -0.027651787 | 0.098840714 | 0.098948003 | 2.738409718 |
| joint_6 | -0.187958881 | 0.000391081 | 0.027563639 | -0.007241964 | -0.034805603 | -0.035240121 | -0.044592121 |

特别是joint_2：切换q=0.238460138、e_q=−0.017352059、dq=+0.025000948、model gravity=+53.762321952Nm；末q=0.248530179、e_q=−0.018240049、dq=−0.026334094，而其位置FD仍为+0.011360049rad/s，模型gravity=+56.447935746Nm（maxForce60）。它也存在位置差分与速度方向不一致的具体样本，应与joint_3一起解释；不扩展为六轴调参搜索。其他轴没有触发本次0.035候选首错。

## 唯一独立原始数值审阅与记录缺陷

原supervisor在Native结束后调用现有streaming reviewer一次，缓存`independent_high_configuration_review.json`。本轮离线分析只读取该缓存并计算重力/统计，不重新调用reviewer；没有重审N28旧raw或读取/hash N21约4GB raw。补充首source/admission/首carrier来源只读取本次raw开头1,223,417字节。

review从当前原事件重编译903路线和actual-start参考，重新生成2925原控制目标、66撤速目标及其量化速度，检查commit/generation/readback、source引用、Physics时钟、q/dq/FK、原关节限制、接触字段和真实关闭数量。结果verified=true、complete=false、errors=[]，physics4017、commits2991、carrier_targets903、derived4016。原几何检查结果在每个已记录boundary为通过；review检查原几何/检查字段，未另外完整重算每条碰撞几何，因此不夸大为独立全几何证明。保持0条，不存在完整120/240数学的Native验证。

**sidecar存在独立记录缺陷**：`drive_diagnostic.jsonl`仅CONFIGURATION与CLOSE共2条，没有boundary；摘要保留16条`TypeError: Object of type ndarray is not JSON serializable`，16是错误缓冲上限，不是总失败次数。源码原因是高构型调用`observe_boundary`直接传入NumPy q/dq，而底层`json.dumps`没有归一化；旧isolated入口传`plain(row)`。本轮不改冻结源码或追加重试。

sidecar flush/file-close确实返回，但这不证明其观测完整。主Journal经真实writer归一化，已保存4016个n28_boundary、source、target、q/dq及link状态，足以支持上述当前前缀数值结论。因此主结果仍为B（高构型撤速原条件失败），同时标明该非阻断工程缺陷；不能宣称记录系统全通过或把该缺陷误归因为驱动不足。

## 关闭、进程与真实退出

| 项目 | 当前证据 |
|---|---|
| timeline.stop | requested=true、returned=true；STOPPED observed=true |
| source cleanup | OBSERVED；source_on_shutdown_returned=true |
| diagnostic | closed=true，flush_returned/file_close_returned=true；上文boundary写入缺陷保留 |
| Camera release | NOT_APPLICABLE |
| App.close调用边界 | supervisor stage `app_close_begin`在944.500s，target PID39336；entry落盘快照app_close_started=false，二者分别保留 |
| App.close返回 | NOT_OBSERVED；不将调用前marker当成返回或SDK完整释放证明 |
| Native target/Conda exit | 0 / 0，自然退出 |
| supervisor实际exit | **1**；shell进程实际返回1，classification=MILESTONE_STOP；实验未完整完成，不是尾部异常 |
| timeout/budget/forced | false / null / false |
| owned残留 | []，OWNED_REMAINDER_ZERO；resource_closeout_pass=true |
| supervisor内部异常 | [] |
| Physical Stop | STOP_UNCONFIRMED；post-close clock UNKNOWN |

experiment_evidence与resource_closeout分开：原有限实验因首错停止且complete=false，资源回收成功不覆盖业务失败。没有伪造Episode terminal或将进程exit0等同于SDK释放、Physical Stop、M3完成。

## 交付检查与下一步

本轮仅新增N30任务局部repro/证据及本报告，导航只前置本轮摘要，旧正文逐字节保留。最终检查通过：285项冻结direct inputs无变化，HEAD/branch/index不变，71项N28/N29及相关报告历史文件无变化，282个Python文件AST通过，13个本报告相对链接有效，`git diff --check` exit0（仅已有LF/CRLF转换提示）。详细结果见final_checks.json。检查脚本对历史digest为null的文件仅比较大小/mtime，不补算全文hash；本次71项历史文件都小于既定2MB界限，N21大raw未读取。raw及repro沿用logs忽略规则，仅本机存在，不暗示新checkout包含这些证据。

没有完整撤速/保持数据，因此不生成貌似完整的响应图；数值表明确只到第66撤速反馈。正式控制/物理/场景/资产/外部安装修改0；训练、optimizer、checkpoint、Git写操作均0；Native仅1次，无warmup、重启、补跑、预算扩额。C2未完成，不进入C3。

下一项最有依据的工作是围绕已保存的高构型3950–4016数据，定点核对位置差分与速度getter分离及原drive限制/求解器语义，并以最小CPU修复补齐sidecar的NumPy序列化回归。不能仅将0.035放宽或调高maxForce来延长轨迹，也不能据模型负载宣布实际饱和。上述是建议，本轮未修改控制或实施新实验；停止等待GPT独立审阅。

## 辅助证据对应

所有logs路径为本机证据；下列链接从报告目录相对定位。

| 结论／检查项 | 文件位置 | 定位 | 用途及限制 |
|---|---|---|---|
| 当前导入/四项CPU | [cpu_result.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/repro/cpu_result.json) | tests=4, N29_final_patch_match | 真实Writer、合成physical ports |
| 原始冻结及资产 | [preflight.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/attempt_01/preflight.json) | direct_input_sha256/asset_sha256/protocol/limits | 本次唯一attempt；非历史覆盖 |
| 实际调用 | [command.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/attempt_01/command.json) | argv/windows命令 | 真实target启动参数 |
| Native状态与首错 | [result.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/attempt_01/result.json) | runtime/first_failure/tracking_diagnostic_closeout | 保留失败和sidecar缺陷 |
| 原事件 | [probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/attempt_01/probe_trace.jsonl) | source28/45, admission54, switch, boundary111977 | 601947337 bytes；不随文档复制 |
| 唯一数值review | [independent_high_configuration_review.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/attempt_01/independent_high_configuration_review.json) | verified=true, complete=false, derived | 只证明已执行前缀 |
| 物理分析 | [analysis.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/repro/analysis.json) | selected/phase_statistics/comparison_N21 | 模型重力≠drive实际输出 |
| 六轴轨迹 | [six_axis_response.csv](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/repro/six_axis_response.csv) | actual/target/error/FD/gravity | 仅实际4016边界 |
| 精确拒绝及FD窗口 | [failure_detail.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/repro/failure_detail.json) | candidate_check/fd_window/diagnostic | k67仅离线重建，未实际提交 |
| 来源先后 | [route_source_identity.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/repro/route_source_identity.json) | event_sequences | 只读本轮raw有界初始段 |
| 进程与关闭 | [supervisor_result.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/attempt_01/supervisor_result.json) | exit/remaining_owned_pids/resource_closeout_pass | 进程成功不等于实验完成 |
| 实际supervisor输出 | [native_supervisor_console.log](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/repro/native_supervisor_console.log) | MILESTONE_STOP | 真实shell exit1另由本轮exec观察 |
| 历史/源码保留检查 | [final_checks.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n30_high_configuration_native_retest/repro/final_checks.json) | source_changes/history_changes/navigation | 不重新读取历史null-digest大文件 |
