# CR12 Initial-anchor Trust 合同级收窄实施与CPU验证

日期：2026-11-14。状态：**IMPLEMENTED_CPU_VERIFIED_NOT_NATIVE_VERIFIED**。

## 1. 结论与范围

按已接受的[必要性审查方案B](CR12_INITIAL_ANCHOR_TRUST_NECESSITY_REVIEW.md)完成实施：当前移动共享 baseline、integrated-demo、staggered-multidirection-demo 的**新控制合同**不再对 actual q、q_IK、q_proposal 应用相对整轮 initial_q 的累计角度盒。旧profile与缺少新版本字段的历史身份仍执行原trust。没有新增替代角度门、IDLE特例、重锚、回零或恢复逻辑。

实际分支/HEAD仍为 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，工作树包含此前大量未提交开发成果；本轮增量保留在工作树，暂存区为空。未执行Git写操作、prepare、App、physics、Camera或新attempt，未扫描历史大raw。旧Phase B关闭、旧正常4/4及新布局历史3/4结论均不改写。

新增最终9项针对性CPU测试全部通过。扩展旧兼容检查初次运行70个测试方法，有3个旧numeric-review方法产生4个失败断言；已证明其基础夹具缺项在本轮修改前同样存在，详见§5，不能将整套回归称为全PASS。此状态标签仅指本轮策略与直接接线的CPU证据。

## 2. 显式合同与旧数据解释

| 执行范围 | MotionProfile | trust policy | 时间保持 |
|---|---|---|---|
| 旧formal / 单目标 | `formal` | `fixed_initial_anchor_box`，±5° | 4s参考/8s定位 |
| 旧可视小目标 | `manual_visible_local_v1` | 原±5° | 原6s/10s |
| 旧shared_m2n1 | `shared_m2n1` | 原[5,30,5,5,30,5]° | 原合同 |
| 旧integrated / staggered，及无版本历史身份 | `integrated_task_demo_v1` | 原[5,25,5,5,5,5]° | 20s/26s/3120步 |
| 新移动共享baseline | `mobile_shared_no_initial_anchor_v1` | `no_initial_anchor_box` | 4s/8s/960步 |
| 新integrated / staggered | `integrated_demo_no_initial_anchor_v1` | `no_initial_anchor_box` | 20s/26s/3120步 |

`MotionProfile`构造仍以name选定，新增只读policy属性，未改变旧profile的序列化字段。新版本保留有限的`trust_degrees/trust_radians`作为历史参数及克隆审计状态，但它们在新policy下**不是有效累计范围上限**，没有用巨大角度或inf模拟关闭。

场景JSON、目标/相机/站位/几何id及原candidate schema保持。新增可选 `SharedTaskScenario.control_revision=mobile_shared_initial_anchor_policy_v1`，进入冻结scenario身份；`execution_contract.control_policy`明确记录revision、motion profile和trust policy，并改变执行合同hash。场景文件hash与控制合同hash分开。

`_cr12_demo_spec.current_contract(selection)`只对上述三个新手动入口选择启用新版本；`selected_contract`保留旧合同；`contract_from_frozen`按记录的scenario恢复，缺字段就是旧语义。`central-camera-check`保持原合同，本轮不扩大到该短测。旧固定root policy/L2/L3入口没有选中新版本。

## 3. 修改位置与控制连续性

均为仓库根相对路径，表中模块位于 `scripts/environments/`。

| 本轮修改 | 实际作用 |
|---|---|
| `_cr12_pose_control.py` | 两个新MotionProfile名称及policy；`CommandIntegrator._trust`仅对新policy返回，旧分支原样保留 |
| `_cr12_demo_spec.py` | 现有合同的轻量版本包装、当前入口选择与冻结合同恢复 |
| `_cr12_shared_task_scenario.py` | 可选控制revision及执行身份/hash；缺字段兼容 |
| `_cr12_shared_speed_margin_profile.py` | 原manifest函数接受可选scenario，默认调用仍产生原合同 |
| `_cr12_multi_robot_runtime.py` | first-fresh前通过原adapter_kwargs传入明确MotionProfile |
| `_cr12_identifiable_translation_adapter.py` | first-fresh actual建立原ActualOnlyController；新policy写入readiness状态，旧状态字典保持 |
| `_cr12_arm_positioning_session.py` | 新profile状态记录policy；旧clone/state相等检查保持 |
| `_cr12_multi_robot_numeric_review.py` | transfer时按冻结scenario确定预期motion，再按记录name重建原积分器 |
| `_cr12_multi_robot_review.py` | 新revision的baseline/demo均恢复冻结合同；旧demo恢复分支及旧baseline默认保留 |
| `_cr12_gui_preparation.py` | 当前输入选择新合同；现有CPU检查集合纳入本轮测试，不复制旧CPU PASS |
| `_cr12_shared_speed_margin_supervision.py`、`_cr12_integrated_demo_supervision.py` | 原校验链使用记录版本，不放宽绑定/成功条件 |
| `run_cr12_shared_speed_margin.py`、`supervise_cr12_carrier_poisson_reference.py` | 新启动选择当前合同，runtime读取冻结版本；仍经原监督器 |
| `source/isaaclab_tasks/test/test_cr12_initial_anchor_policy.py` | 9项针对性测试，生产数学/session/reviewer与明确合成端口 |

没有改 `_cr12_multi_robot_control.py`、`enter_idle`、retarget、参考工厂、几何、Camera、布局或生命周期。first-fresh actual形成initial_q；handoff clone继承profile、initial_q、previous、generation、limits、DT；IDLE冻结最后q_cmd；运输和retarget继续同一controller。新policy只改变B“是否检查累计盒”，不取消A“状态是否被重置”的审计。readback一致后才commit；拒绝/过期/错误提交不累计。

## 4. 保留的消费者、真实单步与范围损失

AST对照本轮修改前快照：`CommandIntegrator`只有`_trust`方法改变；`propose/commit/_check_actual/_command_limits/_proposal_limits`及其检查顺序完全相同。KinematicModel/FK/Jacobian、PoseMonitor方法AST相同；17个直接相关未改源码/场景文件hash一致。

| 保留职责 | 当前消费者及本轮证据 |
|---|---|
| finite、dtype | `_array`及propose float32量化前后检查；NaN actual/Inf q_IK拒绝 |
| 机械硬限位、command margin | `_check_actual`原hard limit及1e-3余量；`_command_limits`原0.02rad margin；actual/IK/proposal反例拒绝 |
| actual速度 | `_check_actual`原0.25rad/s；0.26反例拒绝 |
| DLS raw delta | `propose`原0.035rad；0.04反例拒绝 |
| cmd-actual、相邻command | `_proposal_limits`原0.035rad及0.00125rad；独立反例拒绝 |
| command速度 | `propose`原量化差分/DT及0.15rad/s；整个方法AST不变，正常量化结果检查通过。原raw≤0.035及增益2已使正常可达速度约≤0.07，试图用raw=0.08产生0.16会先被raw门拒绝；未伪称触发了后面的速度分支，也未绕过前门制造PASS |
| source、身份、提交 | 旧source/commit反例回归；新policy漂移、错误readback、过期generation拒绝 |
| 实际任务到位/保持 | 原PoseMonitor与hold消费者不改；旧到位窗口/失败锁存回归通过；不以跟上参考或IK端点代替WORLD目标 |
| 几何/接触/运输 | 原源码不改；保存的真实双机器人姿态加r1候选中点/终点由原`validate_team_candidates`检查PASS；接触及运输反例沿用已有有效CPU证据，不扩大证明范围 |

source7106真实r1 IDLE样本，旧生产profile仍抛出 `q_proposal exceeds the fixed initial-anchor trust region`。新生产profile生成与此前隔离反事实逐值一致的float32 q/dq；第3轴proposal−initial≈−5.00817203°，actual≈−4.21222248°，两者不混同。实际dq最大0.0347333rad/s、raw最大0.0132518rad、cmd-actual最大0.0198303rad、step最大0.000220865rad、command dq最大0.0265038rad/s，原阈值均保留。此次没有commit、更没有真实执行新命令。

几何核对限于真实当前两机位置、r1该单步中点/终点、r0保持其记录时q/carrier；**不代表下一次双机同时移动carrier的完整dispatch通过**，更不是连续动力学或整个工作空间证明。

取消的保护确实是累计初态范围上界。逐步限速不能替代该上界；新策略允许长时间缓慢走出原盒。当前几何仍是有限实际/候选采样，active定位/IDLE运输包络的既有诊断作用没有升级为全域证明。后续IDLE实际响应、其他保护是否触发、整轮4/4均未验证。本轮不自动增加替代守卫或修改积分公式。

## 5. CPU检查结果及已知夹具限制

本机固定Python环境执行，所有测试安装NoNative导入屏障，没有App/physics/prepare；测试中的临时目录与`prepare`命令断言是mock调用，不是正式prepare。

1. 最终新增9项全PASS：真实首错新旧对照；旧profile/整盒角度；新旧身份往返；保留数值守卫；first-fresh生产创建函数（合成端口）；commit及状态漂移；真实session clone/idle/transport/retarget方法（合成边界）；numeric transfer与proposal独立重算（合成route-complete前置）；正式review入口读取临时冻结小JSON后、在流读取前截获合同（没有raw）。
2. 较早扩展兼容运行70个方法，67个方法通过，3个旧numeric-review方法产生4个失败断言，0 error。原pose-control 31项、multi-robot-control 8项、staggered 9项、integrated除长19前缀外10项通过。没有声称全套当前源码统一测试通过。
3. 失败原文：`KeyError: 'checks'`，合成序列490、`m2_slot_source`。旧`short_prefix`夹具只写clock/event/phase/robot_id，当前原有`verify_record(checked,row['checks'],...)`需要checks。用本轮修改前numeric-reader源码在独立内存模块重放同一小型合成前缀，得到相同首错、489条有效前缀、两机各1次proposal/commit/readback。没有改生产reviewer放行规则或修无关夹具；新增生产transfer/版本恢复测试独立通过，不能据此声称该旧夹具后续feedback已通过。
4. 第9项开发时首次单独运行遇到旧NumPy测试模块禁止后加载torch的导入顺序问题；将仅做CPU合同选择的business-review导入放在夹具之前，保留NoNative屏障，最终9项复测通过。没有创建tensor/device或放开native模块。
5. 复用已有19个合法接续前缀`PASS_IDEAL_FEEDBACK`结果，未重跑长轨迹：本轮目标、参考、DLS/积分及monitor不变；另对三种新旧profile各120步理想反馈比较，float32 q/dq完全一致。这是CPU理想反馈兼容证据，不能推出真实连续接续成功。

可重现命令（均CPU，工作目录仓库根）：

```powershell
Set-Location E:\Project\IsaacLab_HARL
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -B -X utf8 logs/scan_assignment/20261114_cr12_trust_policy_narrowing/repro/check_cpu.py --policy-only
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -B -X utf8 logs/scan_assignment/20261114_cr12_trust_policy_narrowing/repro/check_evidence.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -B -X utf8 logs/scan_assignment/20261114_cr12_trust_policy_narrowing/repro/check_legacy_fixture.py
```

扩展70项的实际命令是同一`check_cpu.py`不带`--policy-only`，保留失败原日志。一次性脚本只写本轮诊断目录，不写旧结果。

## 6. 固定root证明、身份hash和历史结果

`_cr12_policy_path_preflight._cross_trust_envelope`及L2/L3预检源码hash未变，继续使用原`formal`±5°整盒假设；shared_m2n1原角度数组亦保留。不得把旧0.270116059m分离结果解释成当前新合同全空间保证。

| 身份 | 旧execution SHA256 | 新execution SHA256 |
|---|---|---|
| baseline | `6144e84f7d43715d067ea6657d2b1cfb0e3fb5fcd29b09a389b28716eac8aa04` | `c4da3800e16dcb2ae3e4e50a966cfedef03dd9011dea53156798973eef1b8baa` |
| integrated / staggered同控制预算 | `2d0a155b65967a80cf6609c0f9a1252b0ff5898ca4ab0099aff76e7ad450570e` | `e8d80317cebfea57b3d6be472bfc67247a3146de570a7078be0065a665075f27` |

staggered场景原文件SHA256 `74cc14b45f956e8105515e3cf6526626fdcd684d4c8c51c42519482cba8910d3`；新完整profile manifest SHA256 `d4f3f289bf34b57ad7db324d8eb4e4abea5a9d12326137fc045046c6ff9ae6f0`。其余场景/manifest及14个生产文件和新测试的实际hash见辅助JSON。没有签发新的preflight或把旧hash替成新值。

[历史4729b331运行](CR12_STAGGERED_MULTIDIRECTION_DEMO_NATIVE_RUNTIME_REPORT.md)仍为3/4 Complete、ACK0、原initial-trust首错、verified=true/complete=false；本轮未重新归约或修改该结论。source STOPPED/cleanup缺项与所属进程自然退出资源PASS仍是独立事实，未在本轮修复。

## 7. 后续一次原生观察建议（本轮未执行、未授权）

审阅后若明确授权一次完整同场景观察，沿用既有入口；入口会新建独立目录并按当前真实源码生成新版本输入，不复用旧attempt：

```powershell
Set-Location E:\Project\IsaacLab_HARL
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario staggered-multidirection-demo
```

重点观察原r1 IDLE之后的实际反馈、r0后续任务及原关闭链；按已有时域和保护自然结束，不延长预算追求4/4。此命令仅定位未来入口，不是当前可用性原生验收结论。等待用户/GPT审阅，不继续运行或修改控制器。

## 8. 辅助证据

`N/`为本机仓库根相对目录 `logs/scan_assignment/20261114_cr12_trust_policy_narrowing/`，受原忽略规则影响；生产源码、可复用测试、AgentRead报告独立保留，不暗示新checkout自带这些本机日志。

| 结论/检查 | 文件位置 | 关键字段/定位 | 用途与限制 |
|---|---|---|---|
| 最终直接回归 | `N/policy_tests.json`、`policy_tests.txt` | 9/0/0、forbidden_modules=[] | 合成端口与生产CPU逻辑，非native |
| 扩展兼容与原失败 | `N/cpu_tests.json`、`cpu_tests.txt` | 70方法、4失败断言 | 不包装成全PASS |
| 既存夹具缺项 | `N/legacy_fixture_comparison.json` | before_task=current、序列490 | 不豁免生产checks；未读raw |
| 真实单步生产对照 | `N/real_sample_production.json` | old拒绝、new q/dq、geometry | r0固定当时姿态，未提交 |
| 版本/源/数学与前缀复用 | `N/source_and_contract_checks.json` | contracts、17 unchanged、19 prefixes、current_source_sha256 | 当前必要源码hash，不是全仓清单 |
| 本轮增量 | `N/production_changes.patch`、`source_before.json` | 相对本轮开始的14文件差异 | 区别于整个dirty工作树；不替换生产文件 |
| 历史合法接续 | `logs/scan_assignment/20261114_cr12_staggered_multidirection_demo_design/transition_review.json` | 19 PASS_IDEAL_FEEDBACK | 旧CPU理想反馈结果，未重新签发 |
| 重现脚本 | `N/repro/check_cpu.py`、`check_evidence.py`、`check_legacy_fixture.py` | CPU屏障、紧凑样本/源码快照 | 不执行prepare、不扫描历史raw |
