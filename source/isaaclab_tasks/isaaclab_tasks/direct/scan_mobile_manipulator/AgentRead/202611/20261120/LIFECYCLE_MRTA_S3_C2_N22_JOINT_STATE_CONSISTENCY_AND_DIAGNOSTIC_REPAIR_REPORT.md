# S3-C2-N22：关节运动状态一致性核对与诊断可靠性修复

日期：2026-11-20（Asia/Shanghai）。工作区：`E:\Project\IsaacLab_HARL`。**诊断最小修复和定向 CPU 验证完成；原生位置、速度各自的独立表达一致，跨步差异仍未获得物理解释。停止等待 GPT 独立审阅。**

## 1. 结果与边界

| 项目 | 本轮结论 |
|---|---|
| 诊断关闭 | 已修复。关闭不读取 Native clock；保存最后 source 时钟，finally 执行 flush/close，单独持久化关闭后的实际结果 |
| owner 标签 | 已修复。使用现有合法 owner 的 scope/classification；真实 callback、SAME_BOUNDARY_HANDOFF、无效上下文 UNKNOWN 已 CPU 覆盖 |
| q3 与 link_2→link_3 姿态 | 38 个真实样本一致。r1 最大 SO(3) 误差 5.2592e-7 rad；r0 为 5.1669e-7 rad |
| dq3 与独立连杆角速度 | 原数据实际 AVAILABLE。正确世界关节轴投影后，r1 最大差 9.6781e-8 rad/s，r0 为 7.3433e-9 rad/s |
| Native Jacobian 辅助核对 | 原数据 AVAILABLE。末端原生角速度与 base angular velocity + Native Jω×dq 的最大分量差：r1 2.0569e-8、r0 2.2276e-8 rad/s |
| 跨步关系 | 26 个真实相邻区间中，连杆相对旋转差分支持 q3 差分；边界 dq 与区间位移速度的差异仍显著 |
| joint_3 物理根因 | **UNKNOWN**。不能认定 PhysX bug、饱和、PD 输出或接触加速 |
| 正式控制 | **未修改**。没有同源证据证明状态索引、坐标或既定控制实现存在需修复的软件错误 |
| 验证 | 最终代码 10 项定向 CPU 测试通过；4 个相关生产／测试文件 AST 通过 |

App=0，新增 Physics=0，训练=0，optimizer 更新=0，checkpoint 操作=0，Git 写命令=0。未进入 C3，未改 0.035 rad、增益、速度、PD、模型、真实目标、站位、挂载、Pair、生命周期、D12、Reward、Collector 或训练逻辑。未新增执行门槛、失败条件、等待或物理监测阈值。

[N21 原报告](LIFECYCLE_MRTA_S3_C2_N21_JOINT_TARGET_READBACK_AND_NATIVE_DYNAMICS_OBSERVATION_REPORT.md) 与 [N20 原报告](LIFECYCLE_MRTA_S3_C2_N20_JOINT_TRACKING_REVIEWER_AND_PROBE_CLOSEOUT_REPORT.md) 保持原状。N21 仍是 Physics4018 首错、334 完整槽加8 partial、三请求0/3、N50为0/50、verified=true/complete=false；旧 sidecar 缺8条及 owner 误标、原关闭状态不回写。N22 不是新的 Native 通过证据。

## 2. 两处诊断修复与真实调用位置

生产改动仅 [TrackingDiagnostic](../../../../../../../../scripts/environments/_cr12_tracking_diagnostic.py) 和 [MultiRobotRuntime 的直接 finally 调用方](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)。其他控制、source、模型及 owner 实现保持不变。诊断 schema 从 `joint_target_boundary_observation_v1` 升为 v2，未来记录明确区分；原运行的 v1 文件不修改。selection、H4320/D12/K360、预算和请求合同没有改动。

### 2.1 关闭

实际路径仍是 `run_multi_robot_baseline → run_candidate → finally → diagnostic.close(runtime)`。原 `run_candidate` 的 runtime summary 形成于 close 之前，因此保留该历史时点；在 recorder result 的独立 `tracking_diagnostic_closeout` 中保存 close 之后的实际状态，不将旧 summary 的 closed=false 静默解释为最终结果。

- `observe` 从已有合法 source snapshot 复制最后一次 `clock/source_ref/phase`；时钟域明确为 `native_physics_post_count_and_completed_time_s`。未观察到样本时为 null，不凭空生成 Physics 时钟。
- close 记录 `called_at_s`，域为 `python.time.monotonic.system_wide`，另有 `completion_observed_at_s`。这两个是收尾墙钟观测，不能与最后 source 仿真时间混用。
- close 不调用 `runtime.native_clock()` 或其他 Native getter。最后观察 clock 也不宣称是 close 当时的 Native clock。
- CLOSE 行在文件关闭前写入，明确 `PENDING_FILE_CLOSE_SEE_POST_CLOSE_SUMMARY`，不预先声称文件已关闭。实际 `flush_returned/file_close_returned/file_closed` 由 close 后 summary 给出。
- 可选 first_failure 元数据失败时记录 UNKNOWN／错误；序列化失败时仍进入 finally。flush 失败也必须尝试 close。`closed` 读取实际文件状态；close 未关闭文件时保持 false。
- close 的尝试幂等，重复调用不重复写原数据或 CLOSE 行、不重复 close。若底层 close 失败，本次尝试结果明确保留，不暗中重试或升级为控制失败。
- 原记录仍为64KiB缓冲，不逐行 flush。序号仅在该行成功 write 返回后增加，序列化失败不产生虚假的新增记录计数。
- 收尾错误单独保存在 `close_state.errors`，即使原诊断错误列表已达16条也不会遗漏。直接调用方的可选结果保存失败同样记录；后续 entry 保存仍可保留该错误。

异常隔离只覆盖新增诊断读数／记录／关闭及其可选结果保存；测试确认原执行 ValueError 仍从真实 finally 调用路径传播。未包裹或改变 source、控制、Geometry、Camera、Collector、原停止与 SDK 关闭的异常边界。文件关闭成功不代表 Physical Stop、Camera release 或 SDK 资源释放。

### 2.2 owner/scope

核对实际源码：`SequentialLegacyRuntime` 的 callback owner 没有 `scope_kind`，但具有 `classification=FIRST_CALLBACK/SAME_THREAD_SERIAL/THREAD_MIGRATED_SERIAL`、`nonblocking_acquire=true`、`previous_owner_released=true`；`MultiRobotRuntime.same_boundary_owner` 明确设置 `scope_kind=SAME_BOUNDARY_HANDOFF` 与 `original_callback_exited=true`。

诊断先复用原 `_guard` 验证现有上下文，再按上述实际来源分类，保留 owner token、accepted sequence、clock 和相关来源字段。这里的 guard 失败只使诊断标签 UNKNOWN；正式路径原有 guard 与异常传播不变。未知 scope、缺失字段、无 owner、失效上下文均为 UNKNOWN，不根据 owner 非空或线程号推测 callback。

POST_COMMIT 行另外复制真实 transaction 的 `context.owner`，可直接对照标签；不获取第二份 owner，不改变锁、owner 获取／释放、Physics clock、候选生成或提交次序。callback 名称仍为 `CALLBACK_OWNER`；主线程同边界名称改为准确的 `SAME_BOUNDARY_HANDOFF`。N21 错误原标签全部原样保留。

## 3. 历史数据读取及字段来源

仓库根相对路径缩写：

- `G21 = logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/`
- `D22 = logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/`

先读 N21 的 `tracking_analysis.json`、`targeted_boundary.json`，确认确有独立 body velocity 和 Jacobian。随后依据既有 source byte anchors 读取6个有界窗口，选择 Physics3799–3801、3949–3951、3969–3971、3999–4001、4009–4011、4015–4018。每个时点保留 r0/r1，共38个 source、每机13个相邻区间。

本轮未重跑完整 raw reviewer、未全文扫描／hash／复制4.07GB raw。实际窗口读取共 **42,541,523 bytes**；JSONL 按完整行读取，末窗口末端遇到大型 seal 行，完成该行使实际读取超过名义窗口总跨度。该行没有作为新副本保留，也没有拿 raw 尾部替代终点 source。紧凑输入 `state_inputs.json` 为1,419,736 bytes，264条相关原事件，均带原 byte_start/end、Physics、journal sequence。分析使用这些副本，不再读取原 raw。

| 字段 | 实际来源／对象 | 时刻、坐标、身份和限制 |
|---|---|---|
| q、dq | `mounted_native_sample.sample.q/dq`；原 `get_dof_positions/velocities` | 命名 joint_1…joint_6，provider joint_indices=[0…5]；joint_3为命名索引2；rad/rad/s |
| body pose | 原 `get_link_transforms` → provider XYZW 转4×4 T_WL | body_paths 对应 agv/link_1…link_6；实际 Native 姿态，不用 FK 替代 |
| body COM twist | 原 `get_link_velocities` 独立 backend 返回 | 原始(1,7,6)，前3线速度m/s，后3世界角速度rad/s；body_indices=[0…6] |
| body link twist | 对上述 COM twist 做现有 `com_to_link_twist` | 线速度扣除 ω×R_WL c_L；角速度不变。不是由 q/dq 生成的 twist |
| root twist | 原 `get_root_velocities`，现有 COM→link 转换 | 末端 J×dq 核对时加 root 的世界角速度；不能遗漏浮动基座贡献 |
| Jacobian | 原 `get_jacobians`，floating raw shape=(1,7,6,12) | link_6行6，排除浮动基座6列后按命名 arm columns=6+[0…5]，存入 sample 的(6,6)；角速度为后三行，世界系 |
| 上一提交命令 | 原 `arm_positioning_commit.evidence.model_q/model_dq` | 提交有独立 sequence/clock/generation；不能拿 rejected candidate 替代 |
| candidate | 原 `arm_positioning_proposal.evidence.q_cmd/dq_cmd` | 边界采样之后；有候选不代表 commit。4018只有r0 proposal，两个机器人均无4018 commit |
| target readback | 原 commit 的 position/velocity `readbacks`；N21 source A读回 | 分别在正式 setter 之后读回，A则在反馈之前；不与不同相位混为原子观测 |
| 受力／接触 | N21既有 sidecar分析：actuation、projected joint forces、contact packet | 外部输入与投影广义力不是独立PD输出；缺失尾部不补造，N22不新增采集 |
| 本轮派生量 | `state_analysis.json` | SO(3)姿态误差、轴投影、J×dq、相邻区间差分／梯形近似均为CPU计算，带原source引用 |

安装 `omni.physics.tensors/impl/api.py:1214` 明确每次 link velocity getter 请求 backend；`:1762` 明确 Jacobian 映射 DOF velocity 到 world-space link velocity，并区分 floating 的额外6列。仓库 `source/isaaclab/isaaclab/assets/articulation/articulation_data.py:451` 明确世界系以及 COM→link 线速度转换；本项目 `_cr12_mobile_native.py` 按同一转换保留角速度不变。未启动 App 查询接口，未修改安装文件。

采样顺序也已经核对：`TeamNative.capture_boundary` 在已完成 Physics 边界只执行一次原 `update_articulations_kinematic`；随后每个 robot 的 provider 按 root transform、root velocity、link transforms、link velocities、COM、q、dq、Jacobian 顺序独立复制，再取 carrier 数据和原 contact。before/after clock 不变，机器人按原顺序采样。**同一 Physics clock 不证明 getter 原子性，也不证明没有内部缓存／状态更新差异。**

有界窗口中能够取得的131项 q/dq/body velocity/Jacobian 原 getter packet，与对应 sample 逐元素精确相等，before_clock=after_clock=sample.clock。窗口边缘未覆盖的 getter packet不补造；其 sample 仍是原 journal 中真实的 provider 副本，分析明确保留来源。非失败边界若proposal已覆盖、后续commit超出窗口，标记 `NOT_COVERED_BY_BOUNDED_WINDOW`／committed=null，不能据缺行断言拒绝。所有38个样本的路径／命名映射相同。r1为/t29，r0为/t0；二者不是物理健康／异常预设分类。

## 4. q 与父子连杆相对姿态

沿用 `_cr12_pose_control.KinematicModel.from_derived_urdf`、现有 `forward/inverse_pose/pose_error`，没有另建 FK 框架。URDF 为 `assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf`。joint_3：parent=link_2、child=link_3、origin xyz=(0,0,0.76)m、rpy=(0,0,0)、axis=(0,1,0)。现有模型构造器验证这条固定升降链的实际轴和 origin。

从真实 Native body pose 计算 `T_23 = inverse(T_W2) T_W3`，与原 URDF/FK 在实际 q3 下给出的相对变换比较。旋转使用 SO(3) 差，不做 world Euler 相减；AGV/root及上游关节的共同旋转被父子相对关系消除。

| 指标（19个样本／机） | r1/t29 | r0/t0 |
|---|---:|---:|
| 最大相对旋转误差 | 5.2591985e-7 rad | 5.1669040e-7 rad |
| 最大相对平移误差 | 5.5201813e-7 m | 4.6749118e-7 m |
| Physics3800旋转误差 | 3.1519384e-7 rad | 3.8861978e-7 rad |
| Physics4000旋转误差 | 5.2591985e-7 rad | 3.3600961e-7 rad |
| Physics4018旋转误差 | 8.8471177e-8 rad | 3.1376060e-7 rad |

误差在这些采样点没有随 q/command gap 持续增长的趋势。Native q3 的正向／负向变化确有对应真实连杆相对姿态变化，未发现以错 link、错数组列、AGV姿态变化或 world Euler 角造成假运动的证据。结论仅限这些保存的边界。

## 5. dq 与独立 Native 角速度及 Jacobian

一般式 `a_W = R_W2 R_origin a_joint`。本 URDF 的 R_origin=I，故用真实父 link_2 的姿态旋转局部Y轴得到当前世界轴。计算：

`dq3_from_body = a_Wᵀ (ω_W3 − ω_W2)`。

同时检查完整向量残差 `(ω_W3−ω_W2) − a_W*dq3`，不挑任意world分量。父子直接相连，父连杆共同运动被扣除，link_3不含下游joint_4…6的贡献。

| 指标 | r1/t29 | r0/t0 |
|---|---:|---:|
| max abs(dq3 − body projection) | 9.6780737e-8 rad/s | 7.3432986e-9 rad/s |
| 最大相对角速度向量分量残差 | 9.6779922e-8 rad/s | 9.9483269e-9 rad/s |
| Physics4018 Native dq3 | +0.198518917 | +0.012696557 |
| Physics4018 独立body投影 | +0.198518850 | +0.012696550 |

Jacobian先按已核对的世界框架／列映射处理。每个样本复用原 `select_jacobian_adapter` 与现有 FK 的 actor/COM Jacobian 比较，避免假设线速度参考点；角速度行则不受actor/COM平移影响。再比较 `ω_W6_native` 与 `ω_Wroot_native + Jω_native*dq`。最大分量差如第1节所列，约2e-8 rad/s。

证据等级明确区分：

- **A，独立Native读取**：body COM angular velocities 来自 `get_link_velocities`，不是 q/dq 或 FK 生成；它支持关节 dq3 和连杆瞬时角速度表达一致。
- **B，Native Jacobian × Native dq 的CPU派生**：与 A 的末端世界角速度作来源交叉核对；B本身不是第二次实际速度测量。二者仍共享同一个物理引擎边界，不是独立硬件传感器，也不证明跨步积分机制正确。
- **C，两个Native body pose的SO(3)跨步差分**：支持区间相对位移；不是A类瞬时角速度。

因此本轮不是“body angular velocity NOT_AVAILABLE”的情况；缺的是未保存的区间内部状态、同步前状态、求解子步和独立drive贡献。

## 6. 跨Physics步的关系

所有相邻区间使用真实 `completed_time_s` 差 **DT=0.008333333767950535 s**。例如Physics4017时间33.4750017458573、4018时间33.48333507962525；不使用墙钟或直接以1/120替代。q3直接有符号相减，样本没有角度越界依据，不重映射。

下面每行区间均为 `(step−1)→step`。`cmd Δ/DT` 是**两个边界实际已提交位置目标的差分**，用于比较目标推进，不声称当前边界才提交的命令作用于刚过去的区间。4018没有新commit，因此为“无新提交”；r0未提交候选的差分另存在JSON，不混入提交列。

| robot/step | q3 Δ/DT | dq前边界 | dq当前边界 | 端点dq梯形平均 | body相对旋转Δ/DT | cmd Δ/DT |
|---|---:|---:|---:|---:|---:|---:|
| r1/3800 | +0.040652 | +0.039724 | +0.039823 | +0.039773 | +0.040626 | +0.039690 |
| r1/3950 | +0.044600 | +0.047330 | +0.048822 | +0.048076 | +0.044589 | +0.041742 |
| r1/3970 | +0.057364 | +0.108861 | +0.114110 | +0.111485 | +0.057343 | +0.039618 |
| r1/4000 | +0.076615 | +0.197950 | +0.198039 | +0.197995 | +0.076579 | +0.025216 |
| r1/4016 | +0.066172 | +0.198480 | +0.198514 | +0.198497 | +0.066204 | +0.018446 |
| r1/4017 | +0.065500 | +0.198514 | +0.198451 | +0.198482 | +0.065479 | +0.018125 |
| r1/4018 | +0.064974 | +0.198451 | +0.198519 | +0.198485 | +0.064989 | 无新提交 |
| r0/3800 | −0.031049 | −0.029004 | −0.029231 | −0.029118 | −0.031051 | −0.029883 |
| r0/3950 | −0.032727 | −0.030441 | −0.030537 | −0.030489 | −0.032765 | −0.031554 |
| r0/3970 | −0.032945 | −0.030641 | −0.030686 | −0.030663 | −0.032944 | −0.031775 |
| r0/4000 | −0.032465 | −0.011805 | −0.010679 | −0.011242 | −0.032444 | −0.032394 |
| r0/4016 | −0.032752 | +0.009011 | +0.010128 | +0.009570 | −0.032758 | −0.032820 |
| r0/4017 | −0.032583 | +0.010128 | +0.011263 | +0.010695 | −0.032579 | −0.032859 |
| r0/4018 | −0.032494 | +0.011263 | +0.012697 | +0.011980 | −0.032499 | 无新提交 |

速度单位均rad/s。每机13个相邻区间，r1的q3差分全部正，r0全部负；不能由离散短窗口声称所有未提取区间均已逐步验证。body相对姿态差分与q差分最大差为r1 3.5183e-5、r0 3.8074e-5 rad/s，这个量级支持实际位置变化方向及幅度，不等于原生边界dq。

r1在3800附近差异小；3950的边界dq已有抬升，3970达到0.11411，4000附近约0.198。`FD−dq_current` 从3800的+0.000829，变为3950的−0.004222、3970的−0.056746、4000的−0.121424，4018为−0.133545 rad/s。因此有证据说明在选点3950→3970附近差异显著扩大，**没有连续覆盖该空档，不能断言精确起始Physics步**。

4017→4018的r1：实际Δq3=+0.00054144859314 rad；端点dq梯形近似的位移残差 `Δq − (dq_prev+dq_now)/2*DT` 为 **−0.00111259342416 rad**。末两边界dq接近，并不能使区间内dq恒定或线性成为已知事实。简单的端点线性插值不足以解释所保存的位置变化。

r0同一物理时钟的末段q3继续下降，Native dq及独立body瞬时投影却为正。其4018梯形位移残差为−0.00037061455792 rad。它是有价值的共同现象对照，**不是健康控制组**，也不能用r0的不同数值证明r1特有故障。

N21失败数值保持：r1 q3=0.49079012870788574，上一提交=0.4552813470363617，candidate−actual=−0.03536039196550983 rad。r1候选在原prepare中拒绝，没有原proposal/commit事件；N21离线公式复算是CPU派生证据。r0当步proposal也未commit。未将这些事实改为诊断错误造成控制失败。

## 7. 归因分类与下一项最小工作

本轮证据支持**情况C：位置与速度在各自表达中一致，跨步关系仍显著不同**。未发现情况A的q/link关系错配，也未发现情况B的dq与独立body角速度投影不一致。实际getter packet与source副本相等、路径映射和真实clock相符，进一步排除了所观察记录中明显的数组索引／坐标／复制错误。不能排除未观测时点的状态更新问题，不能把这种局部排除扩大为所有软件绝对正确。

仍可能涉及区间内部加速、求解器位置／速度状态更新、约束／drive作用、同步／采样机制；这些是待区分的解释范围。没有子步数据时，边界瞬时速度不必等于区间平均速度。dq接近0.2不能证明限速或饱和；N21的projected effort、外部actuation=0、所选接触点无非零过滤力都不足以确认PD输出或接触因果。未找到允许修改正式控制的直接证据，所以控制不改。

**下一项最值得做的是明确原同步前／后的状态是否改变。**先单独设计并CPU核对一个小范围被动观测：在现有合法callback owner内、原 `TeamNative.capture_boundary` 的那一次 `update_articulations_kinematic` 前，复制r1/link_2、link_3与q/dq；同步后复用原source副本，保留同一Physics clock、原命名映射和source顺序。r0可作同钟对照。安装接口 `get_dof_positions/velocities`、`get_link_transforms/velocities` 已存在且原路径使用过；不要新增同步调用、setter、Physics推进或阈值。本轮没有实施或运行该新观测；同步前getter的合法调用位置及读取副作用仍需该独立方案核对，不能仅凭API存在认定完全无扰动。

它可区分“已有同步／采样环节改变或刷新了位置/速度表达”与“同步前就已经存在该边界关系”。如同步前后不变，下一层才需要原Physics pre/post／子步及solver状态证据，判断端点之间的积分／约束修正；若无法取得真实子步，就必须继续保留因果UNKNOWN。任何后续 Native 需要独立授权，本轮不自动启动。该建议不授权调整drive、0.035条件、目标或新控制算法。

## 8. CPU验证、实现范围及保留检查

解释器已确认：`C:\isaacenvs\isaac45_harl\python.exe`。使用原 `prep.cpu_context()` 禁止 Native 导入；没有Isaac App、Kit、真实Physics或训练初始化。执行工作目录均为仓库根。

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/extract_state.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/analyze_state.py
& 'C:\isaacenvs\isaac45_harl\python.exe' -X utf8 -B logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/run_cpu.py
```

extract只执行一次，不为最终检查重提原raw。最终10项测试包括：6项诊断可靠性测试（覆盖正常与失败子情形）、1项保存的真实38样本／26相邻区间核对、3项受影响旧诊断回归。

- 真实 RuntimeFixture 执行一次合成边界，经过实际callback owner和真实 `same_boundary_owner`，对照实际 `_capture_context` 与journal入口/出口；无owner时真实 `native_clock` 确实拒绝，但close正常完成。
- 真实生产类验证有效owner下close也不调用Native clock；保存的source时钟落盘；8条尚在缓冲区的测试行全部且仅一次落盘；重复close字节不变。
- 元数据获取异常、JSON序列化异常、flush异常、file.close异常分别测试；文件实际closed和summary一致。即使16条旧诊断错误已占满，关闭失败原因仍保留。
- 真实 `run_multi_robot_baseline` finally用替代外部运行端口进入正常返回／原执行异常／可选结果保存异常，实际生产诊断文件关闭并记录结果，原异常仍传播。不是单独模拟close函数。
- 原adapter真实两次候选与commit在诊断开／关下的命令、generation、事务数及计数相同；callback与合法handoff标签对照transaction owner。原peer prepare失败仍不提交任何已准备候选。
- 保存的Native输入重复算得相同的SO(3)、轴投影、J×dq和实际DT差分结果。离线数值检查使用已有状态精度量级，不新增任何生产执行阈值。

开发中原单请求fixture不支持handoff且已预生成首候选，暴露“Proposal source or serial ownership changed／Arm serial owner不合法”；改为现有多机器人goal_fixture，并使其移动后的source acquisition合成前缀匹配。另修正AST脚本encoding拼写。这些是测试夹具／脚本问题，没有通过修改正式控制或放宽合同使测试通过。最终代码10/10通过，测试本体约3秒；未重跑全HAPPO、Checkpoint、长控制轨迹或旧完整reviewer。

开始时branch=main，HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，暂存差异为空，index的3088个条目保持不变，已有108条tracked dirty/untracked状态。保存本轮相关源码及导航的修改前身份／最小副本，沿原未提交工作树修改，没有用HEAD恢复任何文件。

结束检查由 `delivery_checks.json` 给出：HEAD/branch/index内容只读比对；旧N20/N21主报告hash、相关历史文件size/mtime不变；原raw和sidecar没有补写；本轮改动之外的被检查源码/资产元数据不变；导航原字节正文完整保留；新报告链接有效；`git diff --check`通过。仅增改两个生产文件、一个原测试、新增一个可复用测试，外加本轮报告／导航／本机辅助证据。没有Git add/commit/push/reset/checkout/clean/stash/rebase/cherry-pick。

## 9. 辅助证据对应表

logs受原ignore规则管理，以下运行材料为本机证据，不暗示新checkout包含；生产和可复用测试不依赖dated logs。

| 结论／用途 | 文件 | 定位与限制 |
|---|---|---|
| 关闭与scope实际实现 | [诊断源码](../../../../../../../../scripts/environments/_cr12_tracking_diagnostic.py)、[直接调用方](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) | owner_scope、close、run_multi_robot_baseline finally；仅未来运行 |
| 可复用CPU验证 | [可靠性测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_tracking_diagnostic_reliability.py)、[受影响旧测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_tracking_diagnostic.py) | 实际类／owner／调用点；Native IO为合成 |
| 本轮前态及最小生产diff | [baseline.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/baseline.json)、[_cr12_tracking_diagnostic.patch](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/_cr12_tracking_diagnostic.patch)、[_cr12_multi_robot_runtime.patch](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/_cr12_multi_robot_runtime.patch) | 对当前未提交前态比较，不是相对HEAD覆盖 |
| 精确原始引用／提取过程 | [state_inputs.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/state_inputs.json)、[extract_state.py](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/extract_state.py) | windows、bytes_read、原byte/sequence；264事件，非全raw |
| 姿态、速度及区间数值 | [state_analysis.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/state_analysis.json)、[analyze_state.py](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/analyze_state.py) | rows38、intervals26、metrics；原生输入＋CPU派生，因果UNKNOWN |
| 最终CPU／AST | [cpu_checks.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/cpu_checks.json)、[run_cpu.py](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/run_cpu.py) | 10项通过，不运行其他无关套件 |
| Git／导航／历史保护 | [delivery_checks.json](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n22_joint_state/repro/delivery_checks.json) | 只读核对，不额外全文hash历史raw |

本轮到此停止，等待GPT独立审阅；未自动启动下一次App或进入C3。
