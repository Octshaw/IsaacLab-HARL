# CR12 Shared HAPPO A+B+C — S1阶段收口与手动提交准备

日期：2026-11-15（执行机器本地时间，Asia/Shanghai）。仓库：`E:\Project\IsaacLab_HARL`。

**CR12_SHARED_HAPPO_ABC_STAGE_CLOSURE_COMPLETE**  
**COMMIT_READY_AWAITING_USER_ACTION**

上述分类仅指本次源码审查、轻量模型归档、文档交接和提交准备完成。A+B+C最小学习集成与冻结部署能力验证已经结束，正式强化学习性能实验尚未开始。B的真实4/4学习闭环成立；C仅在实际完成的3个任务及冻结部署链范围成立，完整episode及资源关闭未通过。用户手动执行Git提交和push，本轮未暂存、提交、推送或修改Git历史。

## 1. 目标、范围与阅读入口

S1将现有成果固定为可辨认的源码、模型与证据里程碑，不新增运行逻辑、不重新实验。实际工作：读取当前Git/源码/报告；复制原B的四个W0/W1文件；复用现有loader进行独立CPU严格加载；生成本报告并仅在导航顶部补充入口；给出精确提交范围。

路径缩写均为仓库根相对路径：

| 缩写 | 路径 |
|---|---|
| S | `scripts/environments/` |
| T | `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/` |
| Q | `source/isaaclab_tasks/test/` |
| A | `T/AgentRead/` |
| R | `artifacts/cr12_shared_happo_abc_20261115/` |
| B | `logs/scan_assignment/20261115_cr12_fixed5s_handoff_forced_continue_happo_01/` |
| C | `logs/scan_assignment/20261115_cr12_fixed5s_handoff_frozen_w1_01/` |
| S1 | `logs/scan_assignment/20261115_cr12_shared_happo_s1_closure/` |

当前适用规则为`A/AGENTS.md`，仓库根没有另一个AGENTS.md。已阅读当前TASK_PROGRESS、REPORT_INDEX与以下五份主报告，旧正文保留：

- [A+B接口实施与首次失败](../20261114/CR12_SHARED_HAPPO_LEARNING_AB_IMPLEMENTATION_REPORT.md)
- [B恢复的CPU合同阻断](../20261114/CR12_SHARED_HAPPO_LEARNING_B_NATIVE_RECOVERY_REPORT.md)
- [Delayed first-route及B失败前缀](CR12_SHARED_HAPPO_DELAYED_FIRST_ROUTE_AND_B_NATIVE_REPORT.md)
- [CPU生命周期与最终B原生学习闭环](CR12_SHARED_HAPPO_CPU_LIFECYCLE_AND_B_NATIVE_REPORT.md)
- [C冻结W1原生部署及1420条DVM记录](CR12_SHARED_HAPPO_FROZEN_W1_NATIVE_DEPLOYMENT_REPORT.md)

初始[学习集成设计](../20261114/LIFECYCLE_MRTA_POST_CR12_EXECUTION_LEARNING_INTEGRATION_PLAN.md)同属本次待提交历史文档；当前事实以上述最终B/C结果及实际文件为准，不把旧阶段“待运行”状态覆盖掉。

## 2. 当前源码版本与Git状态

分支`main`，HEAD=`0349eea53cea95607656f578d41695e702785fe5`。开始时暂存区为空，24个tracked modified、14个untracked，共38个dirty路径。HEAD本身不包含本轮待提交的A+B+C完整实现，不能单独当作运行源码版本。

本次新增8个归档文件和1份S1报告，并在2个原已修改导航文件顶部追加S1入口；结束时24个tracked modified、23个untracked，共47个dirty路径。建议提交46个，唯一排除的现有dirty路径为`.gitignore`。其中正式Python源码26个、测试3个、报告/导航9个、归档8个。精确路径见第18节，全部尚未暂存。

`.gitignore`已有用户修改将`logs/scan_assignment/`完整忽略，属于历史保留策略，归E类；本轮保持字节不变，不混入A+B+C建议清单。`.gitattributes`亦未修改。当前正式源码/测试29个的完整SHA256、6份历史报告SHA256已收入`R/provenance.json`。C的233项冻结direct inputs与当前文件全部匹配，说明当前实现与已接受C输入身份一致；这不是新运行验证，也不重标历史B为使用后来C扩展。

## 3. A阶段接口集成结论

共享移动CR12执行层接入原canonical I1/I2 observation/mask、I3a Actor collection、I4.2 proposal/resolver、I5a collector及既有reviewed HAPPO事务。固定共享profile、异步begin/complete collection、Reward Ledger、exact-prefix journal/seal已落入正常源码目录。没有创建第二套Authority、Resolver、控制器或完成判定。

真实物理执行跨D12推进；训练更新放在原主循环终态边界，已退出handoff/physics owner及活动update。执行时forced-only的K=0也经原canonical proposal-result通路进入collector，确保raw/logprob、mask和current/next bundle身份不被普通facade结果替代。首次未领取机器人保持INITIAL_AUTHORED；延后首次Claim使用显式current-state first-route准入，原fresh [2,4]窗口及原数值保护保留。

## 4. B阶段真实on-policy学习事务

最终被接受的B为`B/attempt_01`，唯一fresh原生App PID34728；source_kind=`cr12_runtime`，Actor随机种子与更新顺序seed均为20261114。stochastic proposal来自真实HAPPO Actor，不是脚本或nearest替代。

| 项目 | 已接受B结果 |
|---|---|
| 任务 | 4/4 owner-qualified Complete；r0：t1→t0，r1：t3→t2 |
| D12 / collector | 878 / 878；10536业务步，另2初始化步 |
| 决策稀疏性 | 872个全forced D12；6个DVM窗口、7条Actor决策（r0=3，r1=4） |
| Reward | 878份真实ledger receipt；名义业务87.8s，总team reward=3.6488 |
| 生命周期 | 正常terminal、唯一ACK、合法exact-prefix T_eff=878 |
| reviewed更新 | 1次真实完整事务；两个Actor各1次backward/optimizer step，Critic各1次，live ValueNorm update=1 |
| 进度 | S10完成，binding_state=COMPLETE，progression completed_update_index 0→1 |
| 模型 | W0/W1 Actor-only已导出，最终status=W1_EXPORTED |
| 独立CPU | 原7条实际DVM观测严格reload PASS，概率最大误差0 |
| 独立raw | verified=true、complete=true、errors=[]；历史单次遍历1,623,468行/6,710,166,798字节 |

returns/GAE计算、Actor/Critic参数及优化状态变动由原事务receipt支持。真实执行→采集→更新→快照→独立加载闭环成立；单个episode和一次更新不证明收敛、优于nearest、多seed统计或泛化。

## 5. C阶段冻结W1部署结果

`C/attempt_01`唯一fresh App PID13676严格加载B原W1，固定deterministic masked inference；Actor完整state前后相同。训练更新、backward、Adam构造/step、ValueNorm update、Categorical.sample、reviewed transaction及training seal计数均为0。没有Critic、训练trajectory、训练progression或W2。

实际3个binding及3条route/arm/Camera链成立，r0执行t1→t0、r1执行t2；3份fresh RGBA、对应receipt、Authority Complete及request/adapter retire。t3始终未Claim。Actor调用[2,1418]，共1420条真实DVM决策，r1主动合法NO_CLAIM 1417次；297个全forced块。这里只转述已有结果，本轮未重新分析这些决策。

完整1715个D12/20580业务步到原Horizon，另2初始化步；名义171.5s，实际物理dt累计业务171.500008944422s。最终task_state=[4,4,4,0]、owner全-1、binding均空；Authority terminated=false/truncated=true，正常terminal ACK=0。实际3/4=75%，time_to_all_complete为null/right-censored，不能称作4任务makespan。

独立raw reviewer verified=true、complete=false、errors=[]，RAW_PREFIX=PASS、INDEPENDENT_SEMANTICS=PREFIX_ONLY。原监督器passed=false，classification=BOUNDED_ATTEMPT_CLOSED，experiment_evidence_status=FAIL_OR_INCONCLUSIVE。**C_FROZEN_W1_NATIVE_DEPLOYMENT_VERIFIED仅限部署链与上述3个任务；SINGLE_EPISODE_TASK_COMPLETION_3_OF_4 / HORIZON_TRUNCATED / RESOURCE_CLOSEOUT_NOT_PASSED。**

## 6. B/C严格证据分层

| 层次 | B | C | 不得推导 |
|---|---|---|---|
| 源码/CPU | 接口、mask、collector与加载检查 | strict W1加载、冻结隔离与合成分支 | CPU synthetic不等于native行为 |
| 真实仿真执行 | 4条完整任务链、4/4 | 3条完整任务链、3/4 | 图像文件存在不等于Authority Complete；Isaac runtime不等于实体硬件 |
| 学习 | 一次reviewed更新与S10 | 零训练 | 部署成功不等于学习性能提升 |
| 独立raw语义 | verified/complete均true | verified=true/complete=false | verified不能替代complete |
| 关闭 | 无force/无残留，resource_closeout_pass=true、simulation_stop PASS | force、无残留但resource_closeout_pass=false、simulation_stop/core_exit FAIL | 无残留不等于自然退出或物理停止 |
| 仍未知 | physical_stop=STOP_UNCONFIRMED；App.close returned=NOT_OBSERVED；post-close clock UNKNOWN | 同左 | 资源进程判定不补造物理停机证据 |

B旧supervisor中的learning=NOT_RUN是沿用基线字段，不覆盖真实learning_result及reviewed receipts。C旧metrics identity投影仅保留method=frozen_W1，完整policy_source/inference_mode/training_updates见native配置、deployment_result及supervisor；metrics投影resource_closeout_status=UNKNOWN不覆盖supervisor的false。所有原输出原样保留，不回写为更整齐的PASS。

## 7. W0/W1身份、归档与迁移边界

原始源目录`B/attempt_01/shared_learning/`8个文件均实际存在。本次只复制其中4个snapshot/manifest到[R归档](../../../../../../../../artifacts/cr12_shared_happo_abc_20261115/README.md)，没有torch.save重写模型或改写manifest。原始run_id仍指向本机B/attempt_01，source_kind=cr12_runtime；W0=BEFORE_COLLECTION，W1=S10_COMPLETE。

| 文件 | bytes | SHA256 |
|---|---:|---|
| W0_actors.pt | 853574 | ac2942e147e90c9911047022edd98e6e1644a37251dfaa792a9ee090f763cc75 |
| W0_manifest.json | 141935 | bd191e7ba2cb4e901eb2031bcfbc03b83c37d8eeffee52777c646b76dd488c1a |
| W1_actors.pt | 853574 | ed96c80714e941d79f182b36bced7b46802eaa44c18cbf269e4e3f4185e8f8ba |
| W1_manifest.json | 142176 | c2887f6c63f8f2a941e2278bd675be65e75b89b2c015ab0c37d2a81543687061 |

| Actor顺序 | W0完整state digest | W1完整state digest |
|---|---|---|
| 0 / cr12_0 | a6f9da34fcc76adf8144cab7a3a304facca40176d727a976c8f182e0b7c16f72 | ef5f93b15ccebbd9e0e737838c4acf10fea5c6c040a247d308231452995453f8 |
| 1 / cr12_1 | 7b47f17b1bd1e1ad5ae240d72eff4be92b32fcb42c274adebdbf564ef2376d57 | 1e1d51a8c73bed7ac678fe1d58ba889a5043189052243eb843a9d26d77c66848 |

W1 binding_digest=`381cdd93c6a22400e500649cf0bc0a60cc2e2fea802a5de0c2fba54040fb1532`；progression completed=1、total=1、next=2、linear_lr_schedule_position=2。文件SHA和tensor-state digest采用不同算法，不能互换；后者由现有state_digest对全部key、dtype、shape与tensor bytes计算。

四个副本逐字节一致，总1,991,259 bytes。独立CPU进程PID15512经现有`load_snapshot(R,label,inference_only=True)`同时严格加载W0/W1，两个Actor各12个state entries，keys/dtype/shape/finite、输入LayerNorm、full digest全部通过；eval且requires_grad=false、CPU、无optimizer。未调用actor_outputs、未计算新动作或W0/W1概率差异。

**Actor-only不能作为完整续训checkpoint。** Critic、Adam、ValueNorm实际状态及完整优化恢复协议未保存；progression元数据不补齐它们。未来正式续训须另建完整状态保存协议。

R位于正常可版本化目录，全部8项未被忽略。每个.pt约0.814MiB；仓库已存在`*.pt filter=lfs diff=lfs merge=lfs -text`，本机git-lfs 3.5.1。用户选择暂存后沿用既有LFS规则；没有引入/修改LFS配置、没有上传。通过Git转移必须同步真实LFS对象，仅pointer不可加载。普通JSON/MD/hash清单可直接追踪。

模型文件组可以独立复制并由现有directory参数loader加载，原绝对路径只是manifest历史来源；本轮实际证明了从新归档位置加载。**完整native入口尚非fresh-clone即用**：`_cr12_shared_frozen_policy.py:SOURCE`仍固定原B路径并读取learning_result；prepare还依赖历史JSON及安装环境/资产/helper身份。未修改这些入口，也未验证新机器。模型可迁移不等于原生实验包已可迁移。

## 8. 正式实现、测试与恢复入口

第18节列出26个正式源码、3个正式测试及所有文档，均在正常项目路径。核心入口：

| 入口 | 当前职责 |
|---|---|
| S/_cr12_shared_learning.py | SharedLearningSession、Reward/878-slot journal对接、一次reviewed更新和快照 |
| S/_cr12_shared_learning_profile.py；T/assignment_cr12_learning_profile.py | 固定E1/M2/N4共享profile、schema及实际scene预算 |
| T/assignment_event_learned_route.py；assignment_cr12_rollout_seal.py；assignment_cr12_event_training_adapter.py | 原canonical异步collection、exact-prefix及reviewed transaction |
| S/_cr12_shared_actor_snapshot.py | 原Actor-only导出与可指定directory的严格加载 |
| S/_cr12_shared_frozen_policy.py | FrozenW1Provider、原HARL deterministic masked inference、零训练隔离 |
| S/_cr12_multi_robot_bridge.py；_cr12_multi_robot_runtime.py | 原Resolver/Claim、D12执行、生命周期及终态更新边界 |
| S/_cr12_task_station_planar_contract.py；_cr12_multi_robot_numeric_review.py | delayed first-route合同及独立数值审阅 |
| S/prepare_cr12_shared_learning.py | 已有CPU/冻结输入准备；B的--lifecycle与C的--frozen-w1互斥 |
| S/supervise_cr12_shared_speed_margin.py | B --shared-learning / C --shared-learned-eval的既有原生入口；本轮未调用 |
| Q/test_cr12_shared_learning.py；test_cr12_delayed_first_route.py；test_cr12_shared_frozen_policy.py | 正式学习、延后首次route、冻结部署定向测试 |

旧L3 profile、nearest入口、原Authority及控制链保留。原HARL为安装依赖，其实际源码hash在原manifest和本次CPU验证记录中；归档未复制安装包。

C冻结233项输入中没有ignored Python文件，现有正式Python均被追踪或列入本次建议清单，且当前字节匹配。旧`supervise_cr12_learning_collection.py`、`supervise_cr12_learning_update.py`、`supervise_cr12_mobile_base_scan.py`仍引用ignored的`20261009_cr12_policy_evaluation/repro/supervise_cr12_policy_evaluation.py`；这些是历史入口，不在本A+B+C实际supervisor/import路径，本次不迁移或修复。当前路径使用正式`_cr12_owned_process.py`等模块，源码中的旧logs来源注释不等于执行ignored脚本。

## 9. Actor、Critic、动作及observation配置

Actor0/1独立参数，输入145→256→256→5，ReLU、输入LayerNorm、float32、非RNN；原HARL StochasticPolicy。Critic使用143维central semantic state→256→256→1及ValueNorm(1)，不是两个Actor输入拼接。Actor schema为event_policy_actor_observation_schema_v2，Critic为对应v2，固定有序M/N；完整block顺序及归一化见原manifest。

145维包含robot identity、物理/生命周期、task pose/state/ownership、owned task、failed pair、physical feasibility、geometric ranking cost、workload、episode progress；opaque P2/window身份与路由mask元数据不塞入网络特征。Discrete(5)：0–3为task ID，4为合法NO_CLAIM；available mask及DVM来自原canonical证据。

本次B配置：Adam Actor/Critic lr=5e-4、eps=1e-5；PPO clip=0.2、entropy=0.01；Actor/Critic各1 epoch、1 minibatch；gamma=0.999、GAE lambda=1、proper_time_limits=true；max_grad_norm=10、无参数共享。它是一次集成更新配置，不是已验证的正式训练超参数结论。

## 10. Reward、D12与Lifecycle合同

每个完整D12=12个业务physics intervals，名义dt=1/120s，ledger Δτ=12×1/120=0.1s。原共享team reward=`ΔCompleted - 0.004 × Δτ_seconds`，广播给两个机器人；Complete按(task,owner)由Authority确认且exactly-once消费。setup/关闭墙钟不进入训练业务reward；不要将名义ledger时间和native浮点dt累计混同。

Lifecycle是唯一ownership、Complete、terminal/truncated事实来源。只有NEEDS_ASSIGNMENT且有合法候选的行DVM=true调用Actor；EXECUTING保持forced Continue，无候选/等待/不可用保持原forced行为。强制行不是主动NO_CLAIM，但每个完整D12仍推进Critic、Reward与collector。失败/不完整块不伪造reward或完成槽。

B在4/4后保留终态历史、原ACK和logical rebuild，合法末端前缀进入一次更新。C到Horizon由原Authority发truncated=true，没有新增TIME_LIMIT训练或恢复协议；不将其作为B正常terminal处理。

## 11. Proposal → Resolver → Effective → 实际执行

同一current P2/open window的canonical observation+legal mask → B stochastic或C deterministic raw proposal/logprob → 原Resolver冲突裁决 → effective assignment → 仅winner合法Claim/Binding → 原route/carrier/arm/Camera → 原receipt delivery → Authority Complete → retire。

raw proposal、行为logprob及历史mask保存在原collector；不以effective覆盖Actor动作，不由Actor直接写owner、不预先去重。冲突按原有限几何cost及robot ID规则解决。NO_CLAIM是合法选择，不触发Claim；延后首次Claim仍需原current-source准入。C原生没有同任务raw冲突，冲突分支证据来自CPU合成测试，不能写成native冲突已发生。

## 12. 固定真实执行场景

staggered-multidirection-demo，E1/M2/N4；机器人cr12_0/cr12_1，任务0–3；r0合法{t0,t1}，r1合法{t0,t2,t3}，共享t0。scenario SHA256=`74cc14b45f956e8105515e3cf6526626fdcd684d4c8c51c42519482cba8910d3`；execution contract SHA256=`e8d80317cebfea57b3d6be472bfc67247a3146de570a7078be0065a665075f27`。

保留no_initial_anchor_box、mobile_shared_initial_anchor_policy_v1、原fresh/delayed准入、WORLD目标、速度/轨迹/几何/contact保护和Camera request/receipt/retire合同。Horizon=20580业务步/1715 D12，未为C延长。实际Isaac articulation/物理反馈/RTX Camera执行属于仿真原生证据，实体硬件集成仍未验证。

## 13. 已完成验证与S1最小核查

历史验证按发生阶段保留：初始A组合CPU 37项PASS；B恢复CPU暴露fresh窗口问题后未启动App；delayed-route局部修订4项CPU通过后原生仍在K=0失败；之后K=0/INITIAL_AUTHORED局部2项+8 subtests通过。最终B定向生命周期6项PASS，再唯一native完成4/4/878槽/一次更新；C定向3项PASS，再唯一native完成3/4。上述不是本轮重新跑出的结果。

本轮仅执行必要只读Git检查、29个正式Python的AST语法检查、文件存在性、当前关键源码/文档身份核对、归档hash和相对链接检查。独立CPU严格加载进程PID15512的实际环境：`C:\isaacenvs\isaac45_harl\python.exe`，Python3.10.20、torch2.5.1+cu121（实际模型CPU）、numpy1.26.4、gymnasium1.2.0。禁止native包导入的局部检查为空；未运行模型forward、全套测试、原生App、训练或C评估。

可复核严格加载的最小PowerShell命令（从仓库根执行；不调用需probes的verify CLI）：

```powershell
@'
from pathlib import Path
import sys
sys.path.insert(0, str(Path("scripts/environments").resolve()))
from _cr12_shared_actor_snapshot import load_snapshot
for label in ("W0", "W1"):
    actors, manifest = load_snapshot(
        Path("artifacts/cr12_shared_happo_abc_20261115"), label, inference_only=True)
    print(label, manifest["actor_state_sha256"])
'@ | & C:\isaacenvs\isaac45_harl\python.exe -
```

本轮CPU结果含完整环境、loader SHA、实际HARL输入SHA及strict-load结果。AST通过仅代表语法，不代替旧CPU/native功能验证。原始B八文件、历史六报告、所有原dirty源码/测试及.gitignore/.gitattributes保持起始hash；原导航正文作为完整字节后缀保留。没有读取/重hash B/C大raw，也不由“小文件保持”冒充对全目录所有字节重新审计。最终轻量检查结果保存在`S1/repro/final_checks.json`（ignored，本机辅助证据）。

## 14. 尚未完成的能力

没有正式多episode训练、完整优化checkpoint/续训协议、Horizon截断训练验证、多seed/多任务实例统计、nearest等基线对照或Lifecycle消融。没有任意M/N泛化；当前只是一组固定M/N。通用动态卡滞→释放→重分配及实体机器人集成未作为本阶段已完成能力。单次B更新与C 3/4不支持算法收敛、最优性或优劣结论。

模型副本严格可加载已验证；完整fresh-clone原生复现、云端迁移、headless/offscreen及离线视频均未实施。它们不是本阶段新增验收条件。

## 15. 保留的历史FAIL与UNKNOWN

首次B原生step3触发未分配slot的plan=None，D12/update=0；局部修复后未擅自再跑。B恢复在CPU delayed step14被原fresh [2,4]限制阻断，未启动App。随后delayed-route原生PID24964在step14成功为r1→t3建立route，但step38全forced K=0结果类型不匹配，只有3个D12/2个collector、0 update/无W1；原失败raw、W0、报告与离线结果均保留，修复后的offline结果另存。这些失败不被最终B成功覆盖。

C首次CPU因测试读取不存在的NumericSourceSink.errors报AttributeError，改读failure后通过；原失败输出保留。C业务首错是原AdministrativeHorizonReached，t3未领取，不应仅凭通用category归因Camera故障。关闭触发closing_cleanup_reserve强制终止：预算60s、reserve5s，target/conda exit124，无owned残留但非自然退出；resource_closeout_pass=false。entry局部stop returned/event=true不能替代独立CORE缺失的supervisor失败；最终camera release未观察，不把三个request retire当作最终资源release。

B/C physical_stop均STOP_UNCONFIRMED，App.close returned均NOT_OBSERVED、post-close clock UNKNOWN。没有为改善标签重跑、延长Horizon、强制Claim或修改NO_CLAIM规则。

## 16. 工作区、历史依赖与ignored数据保留

A/B/C/D类建议纳入本次提交；E类既有变更/历史依赖保持原样；F类本机原始数据保留并排除提交。第18节逐文件列出全部A–D，当前无归属不明的dirty源码或仅存ignored的A+B+C重要执行源码阻断。

| 类别 | 位置/内容 | 保存与提交处理 |
|---|---|---|
| E | `.gitignore`已有修改 | 不变；排除本次A+B+C提交建议，由用户另行处理 |
| E | `logs/scan_assignment/20261105_cr12_fixed5s_handoff/repro/preflight_input_final01.json` | 当前prepare历史身份参考；本机保留，未复制进模型包 |
| E | `logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/attempt_02/{preflight,result}.json`及既有speed-margin/closeout/shared-evaluation参考JSON | C direct inputs/准备参考的历史依赖；不重新做资格审查 |
| E | 旧collection/update/mobile-base supervisor的20261009 ignored helper | 历史入口依赖，非当前A+B+C执行链；保留，不自动迁移 |
| E | 已安装HARL、Isaac、原资产/owned helpers | 原环境依赖；不把文件存在当作当前场景加载证据 |
| F | `B/`完整原运行 | 原八个shared_learning文件、878槽、实际DVM probes、Camera、raw及全部结果原地保留 |
| F | `C/`完整原运行 | 1420条DVM、3份RGBA、receipt、约13.35GB raw、review及关闭失败全部保留 |
| F | 之前A/B失败/恢复运行组及其repro | 全部保持；不清理失败日志或轻量候选脚本 |
| F | `S1/repro/` | 本轮起始状态、只读审查及最终检查辅助证据；不建议Git提交 |

所有`logs/scan_assignment/`继续受现有忽略规则管理，没有git rm或删除/移动任何历史文件。原B/C目录本轮没有写入。模型归档只含四个副本、短provenance/事务摘要、README/hash清单及CPU严格加载结果，没有复制878槽、raw、图像或视频。

## 17. 后续研究边界（本轮未执行）

**S2：W1长期NO_CLAIM离线诊断。** 后续利用原B W0/W1及C的1420条真实DVM决策与mask，研究同状态动作概率差异、deterministic NO_CLAIM、有效候选任务概率、145维observation随时间变化、Reward/GAE与Actor决策稀疏性、NO_CLAIM与Horizon关系。本轮没有重算这些概率、回放C决策或修改策略；单episode行为不能当作收敛或算法优劣。

**S3：正式训练协议与RA-L实验设计。** 后续处理合法Horizon截断训练、terminated/truncated语义、有限Horizon returns/GAE、多episode及完整优化checkpoint、多seed/多实例、baseline与Lifecycle消融、动态卡滞/释放/重分配、不同固定M/N、论文级统计及可复现性。本轮不实施。

当前开发验证在本机，待正式训练稳定后再评估云服务器硬件和大规模训练迁移。未来偏好headless训练/评估、无需实时GUI、必要时离屏Camera、运行结束后离线视频；没有云迁移、Docker、headless入口、录像入口或物理/渲染优化。S1完成后停止，等待用户手动Git操作及下一阶段明确任务。

## 18. 精确提交范围、注意事项与结论

以下清单均为完整仓库根相对路径，建议合为一个A+B+C里程碑提交。A/B/C/D纳入依据分别为正式集成实现、定向测试、保留设计/失败/成功演进的文档、真实模型及轻量身份证据。不得用目录级批量暂存将E/F混入。

### A 正式源码（26项，全部建议纳入）

| 完整仓库根相对路径 | 当前状态 | 纳入依据 |
|---|---|---|
| `scripts/environments/_cr12_demo_spec.py` | tracked modified | 绑定共享训练/冻结部署合同，模式互斥 |
| `scripts/environments/_cr12_event_learning_backend.py` | tracked modified | 显式shared_native CPU模型构造与固定seed |
| `scripts/environments/_cr12_integrated_demo_supervision.py` | tracked modified | 冻结源码、HARL与W1身份绑定 |
| `scripts/environments/_cr12_multi_robot_bridge.py` | tracked modified | 真实Actor raw→Resolver→D12→Reward/collector与ACK |
| `scripts/environments/_cr12_multi_robot_business_review.py` | tracked modified | 原学习提议/冻结推理及业务语义独立核验 |
| `scripts/environments/_cr12_multi_robot_numeric_review.py` | tracked modified | delayed first-route数值及来源receipt核验 |
| `scripts/environments/_cr12_multi_robot_review.py` | tracked modified | 向独立审阅传递实际策略method |
| `scripts/environments/_cr12_multi_robot_runtime.py` | tracked modified | 延后首次Claim、学习终态边界与Frozen Provider接线 |
| `scripts/environments/_cr12_shared_actor_snapshot.py` | untracked | Actor-only保存、原HARL严格CPU加载 |
| `scripts/environments/_cr12_shared_evaluation_stream.py` | tracked modified | INITIAL_AUTHORED idle投影、C身份元数据 |
| `scripts/environments/_cr12_shared_frozen_policy.py` | untracked | FrozenW1Provider与零训练隔离 |
| `scripts/environments/_cr12_shared_learning.py` | untracked | 真实共享LearningSession与一次reviewed更新 |
| `scripts/environments/_cr12_shared_learning_profile.py` | untracked | 既有场景映射至共享学习profile |
| `scripts/environments/_cr12_shared_speed_margin_supervision.py` | tracked modified | 显式学习/C合同准入与冻结结果身份 |
| `scripts/environments/_cr12_task_station_planar_contract.py` | tracked modified | current-state delayed first-route合同 |
| `scripts/environments/prepare_cr12_shared_learning.py` | untracked | 正式定向CPU与冻结输入准备 |
| `scripts/environments/run_cr12_carrier_transfer.py` | tracked modified | 原主循环退出update/handoff后完成reviewed更新 |
| `scripts/environments/run_cr12_integrated_demo.py` | tracked modified | 原生entry读取训练/冻结模式 |
| `scripts/environments/run_cr12_shared_speed_margin.py` | tracked modified | 选择共享训练或冻结合同 |
| `scripts/environments/supervise_cr12_carrier_poisson_reference.py` | tracked modified | 原监督器接入互斥共享模式 |
| `scripts/environments/supervise_cr12_shared_speed_margin.py` | tracked modified | 正式--shared-learning/--shared-learned-eval入口 |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_event_training_adapter.py` | tracked modified | 原reviewed事务支持固定shared profile |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_learning_profile.py` | tracked modified | 固定共享E1/M2/N4 schema与预算profile |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_rollout_seal.py` | tracked modified | 异步collector journal与exact-prefix兼容 |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_event_actor_collection.py` | tracked modified | 显式deterministic参数，默认随机语义保留 |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_event_learned_route.py` | tracked modified | 原canonical begin/complete异步采集接口 |

### B 正式测试（3项，全部建议纳入）

| 完整仓库根相对路径 | 当前状态 | 纳入依据 |
|---|---|---|
| `source/isaaclab_tasks/test/test_cr12_delayed_first_route.py` | untracked | fresh/delayed首次route合同定向测试 |
| `source/isaaclab_tasks/test/test_cr12_shared_frozen_policy.py` | untracked | 原W1严格加载、冻结runtime及NO_CLAIM/冲突合成分支 |
| `source/isaaclab_tasks/test/test_cr12_shared_learning.py` | untracked | canonical采集、连续forced D12、terminal/exact-prefix测试 |

### C 报告与导航（9项，全部建议纳入）

| 完整仓库根相对路径 | 当前状态 | 纳入依据 |
|---|---|---|
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261114/CR12_SHARED_HAPPO_LEARNING_AB_IMPLEMENTATION_REPORT.md` | untracked | 保留A+B实施和首次原生失败 |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261114/CR12_SHARED_HAPPO_LEARNING_B_NATIVE_RECOVERY_REPORT.md` | untracked | 保留B恢复的CPU阻断 |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261114/LIFECYCLE_MRTA_POST_CR12_EXECUTION_LEARNING_INTEGRATION_PLAN.md` | untracked | 保留最初设计与研究边界 |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261115/CR12_SHARED_HAPPO_ABC_STAGE_CLOSURE_REPORT.md` | untracked | 本次自足收口、版本/模型身份及精确清单 |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261115/CR12_SHARED_HAPPO_CPU_LIFECYCLE_AND_B_NATIVE_REPORT.md` | untracked | 保留最终B 4/4真实学习事务 |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261115/CR12_SHARED_HAPPO_DELAYED_FIRST_ROUTE_AND_B_NATIVE_REPORT.md` | untracked | 保留delayed route成立、K=0失败与局部修复 |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261115/CR12_SHARED_HAPPO_FROZEN_W1_NATIVE_DEPLOYMENT_REPORT.md` | untracked | 保留C 3/4、全部DVM与资源关闭FAIL |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/REPORT_INDEX.md` | tracked modified | 保留旧主题并新增S1主报告入口 |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/TASK_PROGRESS.md` | tracked modified | 保留旧交接并新增S1完成与停止边界 |

### D 轻量模型与证据（8项，全部建议纳入）

| 完整仓库根相对路径 | 当前状态 | 纳入依据 |
|---|---|---|
| `artifacts/cr12_shared_happo_abc_20261115/README.md` | untracked | Actor-only限制、路径loader、既有LFS和迁移范围 |
| `artifacts/cr12_shared_happo_abc_20261115/SHA256SUMS` | untracked | 归档其余7项的SHA256 |
| `artifacts/cr12_shared_happo_abc_20261115/W0_actors.pt` | untracked | 真实B采集前Actor原字节副本；沿用既有LFS |
| `artifacts/cr12_shared_happo_abc_20261115/W0_manifest.json` | untracked | 原W0 schema、顺序和provenance，不改写 |
| `artifacts/cr12_shared_happo_abc_20261115/W1_actors.pt` | untracked | 真实一次reviewed更新后Actor原字节副本；沿用既有LFS |
| `artifacts/cr12_shared_happo_abc_20261115/W1_manifest.json` | untracked | 原W1 S10/progression/full digest，不改写 |
| `artifacts/cr12_shared_happo_abc_20261115/cpu_load_verification.json` | untracked | S1独立CPU严格加载结果 |
| `artifacts/cr12_shared_happo_abc_20261115/provenance.json` | untracked | B事务摘要、C关联及当前源码/原证据hash |


不纳入：`.gitignore`（已有独立变更）；全部`logs/scan_assignment/`（ignored原实验/历史依赖/S1辅助证据）；已有安装环境、资产、缓存及其他未修改历史文件。R中四个原模型副本是本次明确授权的小型归档例外，用户可按上述精确路径选择；未自动暂存。

本阶段未发现未解决的提交阻断：模型存在且身份一致，正常源码与测试完整列入，文档关联齐全，index保持空。完整native跨机器复现的历史JSON/安装环境/固定SOURCE限制已明确记录，它不等于新增源码丢失，也不是本轮获授权修复范围。C关闭失败与3/4事实是需要保存的结果，不靠改代码或标签换取“提交就绪”。

唯一推荐commit message：

```text
feat(mrta): close CR12 shared HAPPO A-B-C integration milestone
```

用户提交时需保留原W0/W1文件内容和既有LFS行为，确保模型真实对象随Git迁移；Git历史写入和push由用户本人完成。本轮没有任何git add/commit/push/reset/checkout/clean/rebase/stash等操作，最终状态为等待用户行动，不进入S2/S3。

## 辅助证据对应

以下logs路径均为本机保留的ignored证据，不声称随Git一并迁移。

| 结论/检查 | 文件位置 | 关键字段/定位 | 用途及限制 |
|---|---|---|---|
| B真实更新、原模型身份 | `B/attempt_01/shared_learning/{learning_result,W0_manifest,W1_manifest,independent_cpu_reload_result}.json` | cr12_runtime、W1_EXPORTED、S10、progression、full digest | 原事务与历史CPU证据；非完整续训状态 |
| B执行/关闭 | `B/attempt_01/{m2_independent_review,supervisor_result}.json` | complete=true、4/4、resource_closeout_pass=true、physical stop未确认 | 独立层次不能混同 |
| C冻结与3/4 | `C/attempt_01/frozen_policy/deployment_result.json`；`C/attempt_01/{m2_independent_review,supervisor_result}.json` | 权重相同、零训练、verified=true/complete=false、resource关闭false | 不证明完整episode PASS |
| 实际轻量归档与事务关联 | [provenance.json](../../../../../../../../artifacts/cr12_shared_happo_abc_20261115/provenance.json) | 原文件路径/size/hash、B事务、C关联、正式源码29项hash | 无raw/图像副本，无新行为分析 |
| 本轮独立CPU加载 | [cpu_load_verification.json](../../../../../../../../artifacts/cr12_shared_happo_abc_20261115/cpu_load_verification.json) | PID15512、W0/W1 strict_load=true、CPU/full state digest | 无native、训练或动作概率对照 |
| 归档文件完整性 | [SHA256SUMS](../../../../../../../../artifacts/cr12_shared_happo_abc_20261115/SHA256SUMS) | 其余7项SHA256 | 原.pt遵循现有LFS规则 |
| 当前版本与最终核查 | `S1/repro/starting_state.json`；`S1/repro/final_checks.json` | HEAD、原dirty文件hash、index、AST/links/保留检查 | 本轮有限检查，不重解码历史raw |
