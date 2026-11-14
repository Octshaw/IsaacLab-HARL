# CR12 根角FD增量评估与联合处置建议

2026-11-13完成；本地23:53（11/12）开始。**只有SOURCE、既有样本和CPU；建议未实施。** 实际`main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，全部已有改动保留；无生产/测试/配置/profile修改、prepare、attempt、App或Git写操作。

`E=scripts/environments`；`R=logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_d337ac24/attempt_01`；`D=logs/scan_assignment/20261112_cr12_root_angular_fd_review`（独立诊断目录，不是运行账本）。直接继承[线FD必要性评估§2、5–7](../20261112/CR12_ROOT_VELOCITY_CONSISTENCY_CAUSE_AND_NECESSITY_REVIEW.md)的读取链/覆盖边界，以及[线FD实施报告](../20261112/CR12_DEMO_ROOT_LINEAR_FD_DIAGNOSTIC_IMPLEMENTATION_AND_RUNTIME_REPORT.md)的2/4、208次线偏离、修正版有效前缀和停止/资源事实；不重新调查整条链、不重新签发结果。

## 1. 增量结论与唯一推荐

**原因证据到达的层级：native角速度与姿态读回的变化率持续不相容，未发现本段应用层角向计算错误。** 6051/6052原始getter四元数确实相同；不是归一化抹掉差异，也不是小角度分支把可辨旋转截成零。生产算法及独立旋转算法均得零角FD，而native WORLD角速度范数为0.002500785rad/s。首错前0.425秒中51对有50对原始旋转相同；普通float32舍入、简单前/后一帧和端点平均不能解释整体约0.00246rad/s差异。最有依据的候选仍是后端速度与位姿更新/约束处理/同步阶段的语义差异，**不能唯一定位到PhysX哪一个内部步骤，也不能选定任一路为真值**。

**与线向的已证联系是换点计算，不是已证共同后端根因。** 当前同一对样本中，native角速度经0.61m的COM偏移产生约1.518mm/s的换点项；COM点本身仍有0.846mm/s线差，组合成根原点2.364mm/s向量残差。不能说所有线差都是角差造成，更不能通过取消换点解决。

**推荐B（待审）：保留root/AGV角FD比较，只有未来显式的新integrated-demo修订将其降为非阻断诊断；保留0.0025rad/s参考线和原值，不改算法/读取/控制。** 角FD有独立的时间一致性诊断价值；一致构造的共同角偏差可通过瞬时FK/J/twist与绝对速度检查，只剩角FD拒绝。因此不推荐删除比较，也不声称其他守卫完全覆盖。然而工程阈值不是本机后端的已证连续误差界，没有直接控制/到位消费者要求此残差必须≤0.0025，未发现该数值单次偏离就必须终止整轮的独立依据。推荐依据不是“只超一点”、线向先例或想完成四任务。

这会明确失去对某些有限共同角偏差的即时截断，保留可见诊断而接受该覆盖边界；不是安全保证。线FD已接受决定不变；当前生产仍按角硬门拒绝6052，不能补成已接受source或Complete。

## 2. 角向数据路径与同组数值

```text
Host completed物理边界 → TeamNative一次kinematic sync → slot独立getter复制
get_root_transforms(世界link pose，XYZ+XYZW float32) → float64副本
  → pose_from_wxyz：norm检查、归一化 → R_WL
get_root_velocities(世界COM twist) → float64副本 → ω_W原样保留
previous/current真实R → ΔR=R_k R_(k−1)^T → canonical WXYZ → rotvec/h
  → ||ω_native,k − rotvec(ΔR)/h||₂ → writer/pair/source/review
```

`E/_cr12_mobile_native.py::interval_twist`91–103、`com_to_link_twist`105、`_get/read`182/210；`E/_cr12_pose_control.py::pose_from_wxyz/pose_to_wxyz`157/172。canonical q取w≥0；角向为`2 atan2(||qv||,qw) qv/||qv||`，`||qv||<1e-12`时用`2qv`，**不是置零**。这是WORLD表达的有限区间旋转向量/h；一般变轴运动下不是未经条件的WORLD角速度算术平均。比较是差向量L2范数，不是两模长之差。

当前native记录为NumPy/CPU float32 getter packet，立即独立复制/升为float64；不能恢复先前舍入精度。两端clock为6051/50.425002629868686、6052/50.43333596363664，生产H及实际dt均为0.008333333767950535秒，非墙钟/媒体时钟。getter before/after同clock，不能因此证明C++内部量来自同一求解子阶段。前轮已核清slot独立last、clone和retarget不重锚，沿用；本窗口再确认两机身份稳定、逐步相邻、52/52对root getter的clock与sample一致。

root路径`/World/CR12_1/agv`，root与AGV为同一物理刚体的两种读取；本对两路native角向逐值相同。carrier为独立`/World/CR12_1Carrier`，本对twist及FD均零。**同一刚体换参考点不改WORLD角速度**；COM→link只改变线向，不能把这一步说成角速度坐标旋转。本机tensor API 106.5.7 `impl/api.py:1270–1320`确认float32缓存及backend调用；IsaacLab `articulation_data.py::root_link_state_w`382起确认WORLD表达与只调整线向的COM换点。该API到C++边界为止，未说明本版本TGS内部速度与姿态所对应的精确求解阶段。

| 当前6051→6052量（WORLD） | X | Y | Z |
|---|---:|---:|---:|
| native角速度rad/s，也是角差向量 | −0.001094198553 | −0.002236091997 | −0.000237801651 |
| 姿态FD角速度rad/s | 0 | 0 | 0 |
| native COM线速度m/s | 0.000752139953 | −0.000387276814 | −0.000001056616 |
| ω×(R c)，m/s | −0.001364476907 | 0.000665202126 | 0.000023361935 |
| native根原点线速度m/s | 0.002116616860 | −0.001052478940 | −0.000024418551 |
| 根位置FD m/s | −0.000007152557 | −0.000014305114 | 0 |
| 根线差向量m/s | 0.002123769417 | −0.001038173826 | −0.000024418551 |

角残差**逐位复现**0.002500785380510241；正式当前`validate_slot_source`仍仅因root/agv角FD拒绝。原始两端XYZW均为`[1.8244609236717224e-6, 6.176633178256452e-6, −0.09983263164758682, 0.9950040578842163]`；norm=0.9999998147945924。重建矩阵与已保存sample逐值相同，原root velocity packet与sample逐值相同；不是将矩阵反算四元数冒充原getter。

本对R、c均不变，因此COM位置FD等于根位置FD；精确关系为`e_link=e_COM−ω_native×(R c)`。`||e_COM||=0.000845951607m/s`，叉乘项范数0.001518168923m/s，`||e_link||=0.002364063809m/s`；向量相减而非直接相加范数。换点重建误差0。角与线共享同一native ω这一依赖已证实；两条残差的趋势不能证明同一个PhysX根因。

## 3. 最小短窗、数值排查与反例

两点不能区分单步偶发和持续偏差，故仅从现成byte位置向前读**一次32MiB**（不是全raw），保存两机各52样本6001–6052、50.008335941–50.433335964秒及root原始getter packet/byte出处，约1.11MB。6052仍标拒绝边界。既有`87f7ddd8`的5784–5835窗口直接复用，不重新读其raw；两个run不拼接、不用source编号假定同一状态。

| 角向新增对照 | 当前d337 r1/t3 ARM | 当前d337 r0/t0移动 | 旧87f7 r1/t3 ARM（单独窗口） |
|---|---:|---:|---:|
| 51对角残差范围rad/s | .00241472–.00250079 | .00000173–.00007188 | .00156675–.00180161 |
| 原始旋转相同pair数 | 50 | 0 | 原窗口矩阵相同50；未补造旧raw q |
| 原配对平均残差rad/s | .00245600 | .00002771 | .00169957 |
| native前一/后一帧均值 | .00245444 / .00245683 | .00003059 / .00003032 | .00169748 / .00170057 |
| 端点native平均对FD均值 | .00245520 | .00002875 | .00169850 |

当前r1窗口实际端点旋转向量约`[1.386e−7,3.456e−7,1.483e−8]rad`；native端点中点角速度按WORLD左乘指数逐步组合，预期约`[−4.5603e−4,−9.3399e−4,−8.7790e−5]rad`，两者差0.00104345rad。r0同法差仅3.0243e−6rad。这里正确组合旋转，不累加欧拉角；中点积分是假设步内角速度的诊断对照，不是真实重建。r1首错两端native变化的一半仅2.634e−6rad/s，不能解释整体2.501e−3rad/s；未知步内冲量仍不能由端点排除。

四元数分量float32 ULP为`[1.137e−13,4.547e−13,7.451e−9,5.960e−8]`。在“只存在round-to-nearest存储误差”假设下，令`e=0.5||ULP||₂`，归一化后的两端角差分保守界`8 asin(e/(||q||−e))/H≈2.8833e−5rad/s`，实际残差约其86.7倍。该界仅针对存储舍入，**不约束后端姿态误差或缓存年代**。因此不能用普通四元数量化解释主要差异；也不是拿前轮位置量化结论类推。

生产算法与SciPy独立`Rotation.from_matrix(...).as_rotvec()`在当前首错完全一致，整窗最大差≤1.39e−17rad/s。非单位初始朝向、已知WORLD旋转及1e−10/1e−14rad小角测试、q与−q等价表示均符合原约定；小角分支能保留非零值。未发现需要A类算法修正的直接证据，但这些局部例子不是整个SO(3)算法资格验证。

| 解释 | 本轮判定 |
|---|---|
| 乘法顺序、WORLD/body混用、符号或小角截零 | 本次直接路径排除；原raw q相同，稳定算法一致，解析例支持 |
| 应用层错机/复制buffer/普通错一帧 | 沿用前轮代码核对，并由当前两机identity/clock/raw复算支持；未见此错，不排除后端内部缓存/更新差异 |
| float32舍入足以解释 | 上述量级不支持；不外推为后端姿态一定准确 |
| 有限区间与端点速度定义不同 | 区别真实存在；简单平滑端点解释不足，不能无证据补造步内运动 |
| 位姿更新、约束修正或速度同步语义差异 | 当前最有证据支持的候选层级；唯一内部机制、哪一路更接近真实运动仍未知 |

## 4. 阈值依据、消费者与独立职责

[10/10报告§4](../../202610/20261010/CR12_NATIVE_ROOT_MOVE_AND_SCAN_IMPLEMENTATION_REPORT.md)给出最早定位到的明确依据：早期fixed-root pose-only移动验证，以每端5e−6rad姿态allowance和参考角加速度0.3rad/s²，`2εθ/H+α_ref H/2≈0.0012+0.00125=0.00245rad/s`，工程取0.0025。它不是本次标定的API误差界、真实角速度上限或任务朝向误差。git blame只追到汇总提交cffb96534，不能把汇总日期当初始设计日期。

[10/21报告§2.2](../../202610/20261021/CR12_ACCELERATION_CONSTRAINT_REVIEW_AND_REVISION_PLAN.md)已明确撤回“离散actual加速度门足以严格保证FD”的解释，并指出SO(3)非交换问题，当时仍选择保留工程一致性硬门。现在独立审查该处置：实际连续角加速度界、速度为读回姿态导数、两路误差预算均未由当前接口建立。代码原本覆盖NAV/停车/ARM，不是本次误调阶段；覆盖范围写在旧代码里也不构成当前必要性证明。

| 检查/消费者 | 独立职责与当前证据 | 建议处置 | 保留限制 |
|---|---|---|---|
| root/AGV线FD；COM换点 | 已接受的同点时间一致性诊断；角项直接进入线换点 | 继承当前v1线诊断与正确换点 | 不覆盖native或pose，不声称COM差已消失 |
| root/AGV角FD | 时间一致性；共同角偏差可逃过瞬时一致性 | 未来新demo修订诊断化，保留0.0025原线和偏离 | 失去该项即时截断，不能保证所有状态正确 |
| `_check_spatial`414起 | native根/各link COM twist、q/dq、FK/J瞬时关系；确实使用native ω | 保留原硬检查 | 共同比例/偏置可能自洽，不是角FD的完全替代 |
| DLS/预测/到位 | `numpy_dls_actual`148起用实际base/EE pose和arm J，base twist compensation=False；geometry用当前pose/q与候选q，不是native ω积分；实际WORLD朝向与稳定dq仍独立判定 | 全部保持 | CPU仅说明输出/消费者关系，不保证物理安全或接下来能完成 |
| 绝对速度/姿态增量 | `_check_base_motion_limits`453起；native角速≤.150005rad/s，pose增量≤.00126rad；pair重复计算 | 保留 | 发现大速度/跳变，不能覆盖低于绝对限值的持续共同偏差 |
| fresh/停车/运输/保持 | planar fresh `Wq+||ω||/H+2εω/H`；原停车native角速度、station/mount/no-submission姿态检查、运输包络及原policy | 不改数值、阶段或policy | 不能由某阶段的残余门推导所有ARM阶段已覆盖；不新增阶段例外 |
| 角向中央witness | planar `_response_metrics`813起同时要求carrier/AGV native与FD的有向WORLD Z转动可辨，阈值.02rad/s；另记录角残差 | 保留native/FD witness和其他失败；未来只分离pair角残差失败 | witness不要求两者差≤.0025，不能删witness冒充同步诊断化 |
| 规划速度裕量/route诊断 | policy用线FD .0017及位置/载体转角消费误差；numeric `_observe`188只用根**线**FD作条件前提；.15是角时间律参数 | 维持原条件与N/A状态，无需新造角裕量前提 | 不能把角时间律限值称actual连续角速度保证；不削弱carrier旋转消费判定 |
| carrier线/角FD、身份/有限性、接触 | 独立对象/有效性/几何接触职责，本轮无放宽依据 | 保持 | 不将本次root结论扩展到carrier、所有link或关节 |

**新增CPU反例调用正式消费者：**在相同pose/q下，把root及所有link的角速度共同设为WORLD `[0,0,.004]rad/s`，dq=0，并按各link的COM位置一致构造线速度、正确换点。`RootMotionWriter._check_spatial`通过，当前`validate_slot_source`仅root/agv角FD拒绝；绝对速度/增量及其他pair门没有替代该职责。改为一致的0.2rad/s时，原`base_angular_speed_rps`另行拒绝。相同实际pose/J输入下，DLS对共同角偏差输出逐值不变。另调用原任务hold拒绝0.3°错误WORLD朝向与.02rad/s关节速度；独立pair反例拒绝.002rad姿态跳变（该例仅检验pair，不声称全场景几何一致）。这些都是软件/数学证据，不是本次PhysX根因或无风险证明。

## 5. 最小待审修改范围与版本隔离

不改`interval_twist`、getter、COM换点或通用`RootMotionWriter._metric`。若批准B，仅在显式新demo修订中：

1. `TranslationGuardWriter.check_next`83：保留角FD计算/原值/最大值，角残差单项不再poison；继续后续检查与last维护，不能宽泛捕获其他异常。输入非有限/身份/时钟等现有校验继续执行。
2. `pair_metrics`358起：只把root/agv角FD从failures分离。`validate_slot_source`及planar admission702/response786沿已绑定scenario传播；root/AGV别名同一物理根不要累计成两次独立故障；carrier保持。
3. 复用`_cr12_demo_fd_diagnostic.py`与runtime现有source/pair/summary，角项单列rad/s，保留向量、参考线、次数/首个/峰值及任务阶段，不把线/角范数合成一个量，不新增native采样或高频事件流。
4. numeric/full reviewer依记录版本重算角诊断并核对原字段，不相信runtime passed；保留已修正的正式binding/retirement归属及“局部检查数≠最终source凭据数”边界。route中央witness照旧；原线规划前提照旧，不另立角FD规划门。
5. 复用现有明确修订载体，新增一个确定的新处置版本（例如`integrated_demo_root_twist_fd_diagnostic_v2`），纳入execution identity/preflight/review选择。**无标识=旧线角硬门；现有linear_v1=线诊断、角仍硬门；未来v2=同根线角诊断。** 不用场景名覆盖旧版本，不修改v1含义、不增加通用可开关门平台；旧6052拒绝与两次2/4记录保持。

持续比较复用已有原始样本即可；无须改阈值、平滑、迟滞、连续次数、额外严重门或按t3/ARM特判。该候选不是取消所有根状态核对，也不保证下一次四任务或停止链成功。**本轮以上均未实施。**

## 6. 剩余缺口与证据交付

处置必要性已有足够针对性证据供审阅；不要求先解出PhysX唯一根因。若另授权定位内部机制，最小补证继承线报告§7：在同一合法completed回调读区、common sync前后，少量边界同时复制原root/link四元数和COM twist，记录clock/阶段/sync代际，不另推进physics。它可区分同步改变了哪路量；若都不变，仍需匹配安装版本的后端阶段说明或内部观测，不能靠调阈值猜测。本轮不实施探针、不建议为此默认重跑一小时完整demo。

当前9个直接数学/执行源码SHA与本次preflight一致；numeric文件不一致恰为前轮**已接受的运行后归属修复**：运行版副本匹配preflight，当前文件匹配`postprocess_review_v2`记录。安装tensor API SHA也匹配。没有把旧归约错误重新列为未解决首错；停止回调/私有清理缺项继续独立保留。

CPU命令（已执行，输出exclusive；已有小窗口会复用，不是以后每次运行的资格门）：

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'C:\isaacenvs\isaac45_harl\python.exe' -B logs/scan_assignment/20261112_cr12_root_angular_fd_review/repro/review_angular.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -B logs/scan_assignment/20261112_cr12_root_angular_fd_review/repro/consumer_supplement.py
```

| 辅助证据 | 路径/定位 | 支持与限制 |
|---|---|---|
| 当前拒绝样本与原身份 | `R/angular_failure_actual_pair.json`；`result.json`/`preflight.json` | source6051/6052，拒绝不改写 |
| 新增复算/反例/绑定 | `D/analysis.json`、`D/repro/review_angular.py` | 原公式、独立SO(3)对照、量化预算、共同偏差、10个直接源码对照 |
| 同run短窗/raw q | `D/source_window.json` | 6001–6052两机、原getter/byte位置，仅读32MiB，不全流hash |
| 消费者与版本补充 | `D/consumer_details.json`、`D/repro/consumer_supplement.py` | 原hold/速度/增量职责，numeric版本修复核对 |
| 继承线向材料 | `logs/scan_assignment/20261112_cr12_root_velocity_review/`既有四小结果 | 旧run单独引用，未重复原raw复核 |
| 已接受有效前缀 | `R/fd_and_closeout_summary_v2.json`、`R/postprocess_review_v2/m2_independent_review.json` | verified=true/complete=false不变，非完整demo通过 |
| 历史角门依据 | 上述10/10§4、10/21§2.2报告及`E/_cr12_mobile_native.py:32–37` | 工程来源与假设边界；不能只以旧合同证明独立即停必要性 |

logs为本机材料，沿既有忽略规则，不建归档平台。主报告及必要导航完成后停止，交用户/GPT判断是否接受B；本轮App/prepare/新attempt均0，生产处置没有改变。
