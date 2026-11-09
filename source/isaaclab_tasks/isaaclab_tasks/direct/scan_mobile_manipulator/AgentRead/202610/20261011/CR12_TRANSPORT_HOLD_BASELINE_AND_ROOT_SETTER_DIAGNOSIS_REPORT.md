# CR12 Transport Hold Baseline — 实施与有界真实诊断

日期：2026-10-11；工作目录：`E:\Project\IsaacLab_HARL`。本轮结果待用户/GPT审阅，未自行声明 REVIEW PASS。

## 1. 结论与实际停止位置

**诊断实现及针对性 CPU 检查通过；真实 C0 未获得物理数据，诊断目标尚未完成。** 唯一新增 attempt_03 在 `SimulationApp` 构造阶段再次出现 D3D12 `createSwapchain failed. Width: 120, height: 0, Format: 9`，随后 native access violation。尚未 `app_ready`、构造 CR12/Host、初始化 warm2、认领任务或执行任何业务 tick。

本轮不是有效的“C0 静止运输失败”，也不是有效的“C0 运输通过”。无法回答“无需 root setter 是否仍会越过 0.1°”。原 H0（attempt_02）11 tick 真实运输 FAIL 保持，不能据本次启动失败增强或否定任何物理归因。

**累计已用 3/4 App，本轮新增 1/2。attempt_04 未准备、未创建。** 定向复核没有发现足以支持重试的具体启动接线错误或新的可区分观测目的。遵守任务书“不无变化反复启动”，未为用完额度重复启动，也未把纯定义模块导入顺序整理包装为已证修复。

| 层次 | 本轮结果 | 限制 |
|---|---|---|
| 实现 / CPU | PASS，46 方法、116 子例 | 合成 native 数据、隔离函数及源码检查，不是 PhysX 资格 |
| 原 GUI/D3D12 启动 | FAIL | 构造未返回；120×0 swapchain / access violation |
| C0 干预真实执行 | NOT REACHED | 没有 Host、warm、claim、业务 root setter 或业务 physics |
| 初态与控制条件可比性 | INCONCLUSIVE | C0 没有实测 t=0；同配置不能替代实测 |
| C0 `transport_constraint_pass` | UNKNOWN / supervisor `null` | 没有运输样本，不能填 false 或 true |
| C0 native / contact / geometry | NOT RUN | 不能从 CPU PASS 推为真实通过 |
| 诊断完整性 | INCOMPLETE | `CR12_TRANSPORT_HOLD_DIAGNOSTIC_INCOMPLETE` |
| 进程树收口 | 全树已退出 | 10 个所属 PID，无残留、超时或强杀；成功自然退出资格 FAIL |
| C1 / 原动态机制 / 移动—扫描 | NOT RUN / NOT QUALIFIED / 原 FAIL 保持 | 无 Camera ON、扫描完成、receipt、退役或 terminal ACK |

## 2. 工作区、保护与授权

执行前实测 branch `main`，HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index 为空；既有大量 dirty/untracked 按原状保留。先保存本轮基线及拟修改文件原文，再实施。没有 Git add/commit/tag/push/reset/restore/clean。

本轮修改 4 份已有生产文件：`_cr12_lifecycle_host.py` 增加显式诊断 opt-in；`run_cr12_single_view_capture.py` 在原单请求 Camera 配额选择处增加新 case；`_cr12_mobile_startup_diagnostics.py` 允许有授权的 attempt_04 路径；`supervise_cr12_mobile_base_scan.py` 增加独立额度、条件分支及分层监督。新增 `_cr12_transport_hold.py`、`run_cr12_transport_hold.py`、`_cr12_transport_hold_analysis.py` 和三份相应测试。

原 `_cr12_mobile_base_profile.py`、`_cr12_mobile_base.py`、`_cr12_mobile_native.py`、`_cr12_mobile_execution.py` 四核心，以及 `_cr12_pose_control.py`、`_cr12_scan_executor.py`、原移动入口保持字节不变。29 份资产、authority/schema/reward、23 份已冻结 installed 源码和真实 `user.config.json` 均受哈希核对保护。资产存在和哈希一致不代表本次 C0 已加载资产。

独立追加记录 `L/authorization_transport_hold_20261011.json` 的 SHA256 为 `733642602e7533869d99b720b7a9afda4500fe6cdac153bf9ddfe660fa43c026`，绑定本指令 SHA256 `1ae43882cc4ea196b7360ff623800ffef8bc0dd8a8afbab37922d5d6f12cad51`、旧授权及两次历史 ledger/result/preflight。旧 attempt_01 的 1/2、attempt_02 的 2/3、旧锁和 process_created 没有重写。

这里 `T=source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator`，`E=scripts/environments`，`Q=source/isaaclab_tasks/test`，`L=logs/scan_assignment/20261010_cr12_native_root_move_scan`，`R=L/repro/transport_hold_20261011`。`logs/` 证据受既有忽略规则影响，仅本机可取，不暗示新 checkout 自动包含。

## 3. 0.1° 的来源与安全作用

`_cr12_mobile_base_profile.py` 明确冻结六轴 `TRANSPORT_Q=(0,0,0,0,0,0)` 和每轴 `TRANSPORT_Q_ERROR_RAD=rad(0.1)`。`MobileBasePlan.validate_tracking()` 对实际 native q 与该固定零目标做硬检查；沿用原数值 epsilon `1e-12`，本轮未改变判定。

在本轮定向核查的源码、原无轮式设计/移动报告和 H0 原始证据中，**未找到该 0.1° 来自厂家精度、实机承载保持试验或已有 PD 稳态测量的依据**。它是当前 profile 的工程包络，不能叫作测得的驱动保持能力，也不能说它没有安全作用。

其引用进入 `MobileSweptGuard` 的每轴 `2*sin(bound/2)*lever` 位移膨胀、去除共同祖先后的禁止 self pair 相对膨胀，以及叠加 root tracking/contact offset 的地面、环境扫掠包络。超出该邻域就失去这部分保守几何证明的前提，因此不能仅把它改成日志告警。原实际 world-AABB、contact、FK/Jacobian/frame 等检查也保留。

运输的固定零目标与 `CommandIntegrator` 以初始实际 q 为锚点的原约 5° trust 是两种不同约束。未来若讨论运输准备、非零运输姿态或更大包络，必须重新证明相应 self/ground/环境几何与动态边界；本轮未授权实施这种改变。当前因 C0 没有数据，不推荐据此放宽 0.1°。

## 4. 原初始化与运输控制时序

原顺序是 `sim.reset()` 产生两个 warm physics tick，随后执行唯一的 joint q/dq 初始化写入，并设置 position/velocity target 缓存；再 `robot.reset()`、`robot.update(0)` 与初值读取。**不是先写 q=0 再 settle 两步。** 之后 Camera 初始化、只发布已有物理状态的 Fabric 同步、原 session/native 检查和 claim 前置不增加受控 physics；原额外 settle/Jacobian probe step 为零。

`initial_joint_state` 的 q/dq 是 `robot.data` 缓存读取；初始化 setter 本身已经同步该缓存，不能将其称为独立 native t=0 测量。session 和原 writer 随后确实独立读取 native，但 H0 没有把它们完整的 t=0 q/dq/twist/controller 联合快照保存下来。H0 `q_cmd_at_accept` 来自 session 命令缓存，也不等于实测 native drive target。

每个运输 tick 保留原调用链：

1. 原 Camera OFF、native validity、时钟和静止参考扫掠前置；记录当时 session q/dq、integrator previous/generation。
2. `Cr12PoseControlSession.prepare_tick()` 仍调用原 `CommandIntegrator.propose(previous_actual_q, previous_actual_dq, q_transport)`；没有第二套反馈控制器。
3. 提交 position target、velocity target，`write_data_to_sim()`，读取并核对实际提交的 target buffer，再 `integrator.commit()`；随后才到本轮 root 干预点。
4. 原 Host 唯一 `sim.step(render=False)`；robot update → native q/dq → joint/contact → 独立 root/link/COM/Jacobian → native/cache 一致性 → 运输门 → geometry/frame → 原偶数 tick render/时钟 → Camera OFF/mount。

已有 H0 tick11 命令逐项复算直接复用旧审计，本轮没有再做该公式验算。运输 q 目标为零不表示 q_cmd 为零：旧 tick11 joint_5 `q_cmd=-0.00019308243645355105 rad`、`dq_cmd=-0.003452278906479478 rad/s`，是原反馈产生的非零命令。初始化 joint-state 写入与业务 target 提交分别计数。

## 5. 已实施的 C0 / C1

新 profile 为 `cr12_transport_hold_baseline_v1`，与原完整移动 profile 分开。原 Host 保留 M1/N1、冻结世界目标 SHA256 `086f4f4753a258e608fbbbfa48da3df652681bac7be9708ff4d72132e404702b`、horizon360、3132 ticks claim admission 和 D12。

| 项目 | C0_NO_ROOT_SETTER | C1_FIXED_B0_SETTER |
|---|---|---|
| 初始化后业务 root pose setter | 0 | 每个实际 tick 恰好一次原 API |
| 输入参考 | 原 B0=(0,0,0.053 m; WXYZ=1,0,0,0) | 相同、App 前冻结 B0；不取上一 tick 实际 pose |
| root velocity / 额外 joint-state 写入 | 0 / 0 | 0 / 0 |
| 原 q_transport / 反馈 / PD / dt | 保留 | 保留 |
| 上限 | 120 业务 + 原 warm2；constructor180秒/全树900秒 | 同左，新 fresh App |
| 原 120 tick 移动位移资格 | N/A，不能给移动 PASS | N/A，不能给移动 PASS |

`StationaryPlan` 仅将 base 参考转到原 `plan.sample(0)`，仍调用原 tracking 和保守扫掠检查、保留原世界目标。`StationaryWriter` 包装原已初始化 writer，不增加初始 getter。C0 用原 `observe_hold(B0)`；C1 用原 prepare/submit，并在核对 pending 确为已提交 B0 后调用原 `_observe(..., moving=False)`。后者保留 clock、FK/Jacobian、COM/link twist、速度/增量/加速度、tracking 和 FD 检查，只不执行动态位移资格分支。C1 原始 row 的 mode 明确重标，旧 `hold_no_write_checks` 改为中性的 stationary diagnostic observations，避免将 C1 误称无写入。

120 ticks 是独立的诊断截停预算，不是 task TIME_LIMIT。完整窗口最多保留 10 个原 D12 普通非终态事务；这些不是扫描 C/R/F delivery 或 terminal ACK。到窗口末尾保持 live owner/binding，不进入 ARM_POSITIONING，不启动 Camera 请求，不伪造 receipt、退役或完成。

新 snapshot 使用原已获得的独立 native sample、session/control 复制及明确标注来源的 target 缓存；保存 q/dq、q_cmd/dq_cmd、generation/previous/trust、clock/maps、Camera/product 和原 setup 参数读数。逐 tick 保留 command 输入/输出、native pose/twist/FD、各轴绝对运输偏差、guard 顺序及失败 tick；未运行的 geometry/frame/render 留 `NOT_RUN`。若早期 guard 使本 tick 独立 native 尚未读取，旧 sample 保留原 clock 并明确标 stale。新增观察不调用 step/reset/setter。

这套记录设计及合成 CPU 用例已经存在；**attempt_03 尚未进入其构造，不能把设计字段列成真实 C0 数据。**

## 6. 预注册可比性与数据缺失

比较合同在 attempt_03 前冻结：rtol=0；六轴 q/dq/q_cmd/dq_cmd 跨 run 分量差 `2e-6`（原每端初值核对 `1e-6` 的两端预算）；root 平移/转角及 native twist 分量差 `1e-5`（原每端 `5e-6` 数值预算）；clock 时间差 `1e-7`；离散 tick/generation/maps/config 精确匹配。这只是诊断的 numeric-close 标签，不改运行守卫，也不是统计等价证明。结果出现后没有放宽。

| 初态字段 | H0 已有证据 | C0 attempt_03 |
|---|---|---|
| native clock | baseline step2 / warm2 | 未到初始化 |
| q/dq | 初始化后缓存六轴零；独立 native t0 值未存 | 未观测 |
| q_cmd | claim 接受处 session 命令六轴零 | 无 claim / 未观测 |
| dq_cmd、integrator generation/previous/trust 原子快照 | 缺失，不由 tick1 或源码反推 | 未观测 |
| root pose | 原 writer 独立 initial_root_pose 已保存 | 未观测 |
| 独立 root/link/COM t0 twist | 缺失 | 未观测 |
| body/DOF/collider / PD / physics / Camera 条件 | H0 有已保存映射与 setup 读数 | 仅冻结配置；没有当前场景实际读回 |

因此没有跨进程初态 PASS，也没有 H0↔C0 数值对照。辅助六轴 CSV/曲线只重现 H0 的原绝对 q/dq/command，明确标注 C0 没有数据，不拼接、不平移、不重新设零、不补造 C0 曲线。H0 首次越界仍为 tick11、joint_5 `0.0017685126513242722 rad = 0.101328310936°`；tick10 为 `0.001726139453239739 rad`。原门为 `0.0017453292519943296 rad`。

![H0原11tick六轴绝对状态与command；C0无数据](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/attempt_02_h0_only_six_joint_prefix.png)

左列是 q/q_cmd（rad），右列是 dq/dq_cmd（rad/s）；虚点线保留原±0.1°。图像已检查可读，完整11行原精度见辅助 CSV。没有添加假想的独立 native t=0 点，也没有越界后延长曲线。

## 7. 独立速度语义：源码与条件数学

原 pose-only 链为 `Articulation.write_root_link_pose_to_sim` → PhysX `set_root_transforms`；未调用 root velocity setter。每个 post-physics 边界先做非推进的 `update_articulations_kinematic`，再读取原八类独立 getter；CPU/FK 与 native 坐标语义保持。kinematic update 不等于 physics step，pose setter 也不能由其名称推出一定生成匹配的 velocity。

native root/link velocity 的线速度首先是 COM 参考点语义，转换为 link origin 使用 `v_link = v_COM - omega × (R c)`。原 FK/Jacobian 和逐 link instantaneous twist 检查使用对应实际 q/dq/root twist；FD 是相邻实际 link-origin pose 的区间平均。瞬时参考速度与该区间平均不应混同。

H0 只证明已观测 11 tick native root twist 为零；该前缀 FD 最大平移 `0.00031013041734695435 m/s`、角向 `0.0002705227307999871 rad/s`，都未到原 `0.0017 m/s` / `0.0025 rad/s` 区分门。本次 C0 没有新增 native 速度证据。

下面是原 720 tick quintic 路线的 **CPU 条件计算**：额外假设后续 native twist 始终为零、实际 root pose 逐 tick 等于名义参考，才能得到所列值；不是未运行区间的 PhysX 预测。

| 指标首超冻结 FD 容差 | 平移 | 角向 |
|---|---|---|
| 名义区间 FD | tick26，0.2166667秒，0.0017507885184 m/s | tick34，0.2833333秒，0.00257635302825 rad/s |
| 瞬时参考速度 | tick26 | tick33 |
| 再扣两端各5e-6读数预算/dt=0.0012后的下界 | tick34 | tick42 |

最后一行还额外假定实际轨迹误差只在该读数预算内；原 tracking 的 0.0005 m / 0.001 rad 不能保证该更强假设。没有把 FD 写回 native/shared state 或冒充原始 twist。

## 8. CPU 检查、修复与输入冻结

最终有效组为控制/入口 **14 方法/42子例**、分析 **15/41**、监督 **17/33**，合计 **46/116**。原大套件 71/59 未重跑。控制组复用真实原 writer 的 CPU doubles、原 session/CommandIntegrator：C0/C1 各 120 合成 tick、原运输守卫首错停止、t0 复制、stale 记录、D12 截停、配额、旧默认行为；分析组覆盖六轴四通道、时钟/缺失/不同来源和条件计算；监督组覆盖新分支、额度/owned tree，以及少量受影响的旧默认入口与预算保护。

保留发生过的工程问题：早期负例发现 B0 列表内 `False == 0.0` 的类型别名，修为严格 float；随后 review 发现共享 Camera helper 只识别旧移动 case，补充新 profile 的显式单请求许可并调用真实配额逻辑验证。raw 运输误差来源明确使用实际接受运输检查的 native q，session q 另留记录。均在 App 前修复；没有改物理响应或实验干预。

监督 CPU 摘要保存了单行 Camera 接线修复前的共享入口 hash；该文件由后续控制组 04 的真实 quota 检查覆盖新 hash。冻结记录显式保存 `superseded_cpu_dependency_hashes`，不把旧监督测试谎称为在新共享入口字节上重新执行。其余当前源码 hash 均有对应通过记录。

执行时解释器实测为 `C:\isaacenvs\isaac45_harl\python.exe`。以下命令的工作目录均为仓库根；三份 CPU runner 为本轮一次性复现脚本，不是生产依赖：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/run_transport_hold_cpu_04.py
& 'C:/isaacenvs/isaac45_harl/python.exe' -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/run_analysis_cpu.py cpu_analysis_02
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/run_supervisor_cpu.py
```

分析 runner 实际直接调用同一已核对的环境 Python，其他两组使用 conda run；没有把包装方式不同隐藏成同一命令。CPU 没有启动 App、CUDA 或 PhysX。

输入冻结及运行后缺失对照分析的实际命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/freeze_attempt.py --cpu-summary logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/cpu_transport_hold_summary_04.json --cpu-summary logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/cpu_analysis_02/summary.json --cpu-summary logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/cpu_supervisor_01/summary.json
& 'C:/isaacenvs/isaac45_harl/python.exe' -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/analyze_unavailable_attempt03.py
```

预准备 `L/repro/attempt_03_preflight.json` SHA256 `35038693b64720af48f703cb8015c0f66e5e5b82fc276c8472beb76ef4459c57`，包含 209 直接输入和 23 installed 输入。`--prepare` 只创建 task-private 配置与 attempt preflight，不创建 App。原 private 配置策略、Windows GUI/D3D12/cuda:0/cameras/external-forces 参数沿用 H0；未展开窗口参数、DPI 或驱动试验。

## 9. 唯一真实运行与进程结果

实际准备与运行命令：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_mobile_base_scan.py --prepare --attempt 3
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B scripts/environments/supervise_cr12_mobile_base_scan.py --run --attempt 3
```

监督实际生成并启动的子进程命令（仅记录事实，不是再次执行建议）：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -u scripts/environments/run_cr12_transport_hold.py --usd-path 'E:\Project\IsaacLab_HARL\source\isaaclab_tasks\isaaclab_tasks\direct\scan_mobile_manipulator\assets\rokeaCR12\derived\fixed_lift0_v1\usd\cr12_fixed_lift0.usd' --output-dir 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261010_cr12_native_root_move_scan\attempt_03' --device cuda:0 --external-forces-every-iteration on --enable_cameras --info --integration-case cr12_transport_hold_baseline_v1 --intervention-id C0_NO_ROOT_SETTER --mobile-preflight 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261010_cr12_native_root_move_scan\attempt_03\preflight.json' --gui-startup-diagnostics --mobile-startup-diagnostics '--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_03/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false'
```

child 环境为 `PYTHONUTF8=1, HEADLESS=0, ENABLE_CAMERAS=1, LIVESTREAM=0, XR=0`；原启动助手实际向 Kit 生效 argv 注入 D3D12 的 `--/app/vulkan=false`。constructor 上限180秒、全所属树上限900秒。本次 constructor 开始但无返回，因此没有成功构造耗时可报；全树实测24.125秒，不是超时触发。

target PID7440 退出 `3221225477 / 0xC0000005`；内部 Conda PID2832 退出 `4294967295 / 0xFFFFFFFF`；监督 exit1。Job 所属10个 PID 已全部退出，console drain 完成，`timed_out=false`、`termination_requested=false`、`supervisor_errors=[]`、无遗留 PID。**全树收口不等于成功自然退出，`process_exit_pass=false`。**

原 `result.json` 因 native crash 停留 `RUNNING`、`failures=[]`、业务0；不改写原始文件来补造 Python exception 或诊断完成。监督器依据真实 native fault 单独分类 INCOMPLETE，所有11项完成谓词 false；`transport_constraint_pass=null`、原移动 PASS=false。没有 C0 warm/初始化计数，不能把预算中的 warm2 当作实际发生。

这里11项 false 表示完成证据没有成立，不是“11项物理守卫实际失败”；真正观测到的是构造期 native graphics fault。此时没有 Camera 实例，不能宣称完成了本次 Camera release、OFF任务确认或receipt。

## 10. 停止依据与最小下一步

定向对比旧 H0 和新启动 milestone：两者 entry imports 后已加载 NumPy，AppLauncher 导入后的模块状态同类；新 prevalidator 额外加载 `_cr12_mobile_native` 等纯定义模块。模块顶层未执行 native getter/setter、CUDA、settings 写入，也未实例化 Host/native provider/writer/App/Camera 等运行对象。共享启动本来就在 App 前读取几何/Camera 数学。成功 H0 也存在相同 `omni.kit_app` 提前加载告警。

因此既不能断言该纯定义导入导致崩溃，也不能凭延迟导入宣布发现修复。未改导入顺序来制造一个“不同命令”以消耗最后额度。新日志保存了本次失败，但本轮没有继续进行窗口参数审计、DPI/驱动实验或原无变化重试。

**唯一推荐下一步：另行限定启动恢复范围，先提出有证据支持且可区分的启动修复/新观测，再 fresh 补 C0。** 当前剩余一次额度不能代替“存在修复依据”这一前提；若后续指令扩大启动诊断内容或额度，应追加记录，保留本次 3/4 失败。C0 有效结果以前不转 C1，不优先改 PD/包络，更不重跑动态完整路线。这保持问题位于 MRTA 执行后端的最小前置资格范围。

未运行或未验证：有效 C0/C1、真实120tick静止保持、原120tick移动机制窗口、6秒运输、停车、ARM_POSITIONING、Scanner/fresh/OFF任务确认、C/R/F/receipt/retirement/terminal ACK；后续 native twist 是否持续零、启动唯一根因及物理唯一根因均 UNKNOWN。Phase B CLOSED、固定执行、L1/L2/L3 核心及旧 L3 PARTIAL/exit1 保留。本轮无调参、准备动作、资产/carrier/root velocity 改动、视频/RGB、大 tensor、HAPPO/checkpoint/baseline 模型或 Git 写操作。

最终收尾检查 PASS：10 份相关 Python 经 `py_compile`，产物仅放本轮 `R/py_compile_cache`；41 份历史文件、11 个旧账本/授权链接、23 installed、29 资产、真实 user.config 的 hash/size/mtime 及 Git index 一致。相对执行前基线，仅四份允许的已有生产文件和两个导航文件变化；相对运行冻结的209输入，只有运行后明确更新的两个导航文件变化。历史 raw、原始结果和运行源码未回写。本轮四份已有生产文件的增量另保留 patch，避免把早已有的 worktree 差异算成本轮修改。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -X utf8 -B logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/closeout.py
```

## 辅助证据对应表

| 结论/检查 | 文件 | 定位与限制 |
|---|---|---|
| 当前输入、旧证据保护 | [本轮基线](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/baseline.json) | 执行前193输入/41历史文件/23 installed；不替代运行结果 |
| 额度追加 | [独立追加授权](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/authorization_transport_hold_20261011.json) | 原2/3 → 当前有效4；绑定旧两次 ledger |
| 来源/初始化/API审计 | [source audit](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/transport_source_audit.json) | 定向源码与已有H0，不是新物理证据 |
| 控制/入口 CPU | [最终04摘要](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/cpu_transport_hold_summary_04.json) | 14/42；早期02负例FAIL与修复保留 |
| 分析 CPU | [最终02摘要](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/cpu_analysis_02/summary.json) | 15/41；缺失和非独立来源拒绝强结论 |
| 监督 CPU | [监督摘要](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/cpu_supervisor_01/summary.json) | 17/33；共享helper旧hash由04窄检查覆盖 |
| 预注册与速度条件 | [比较合同](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/comparison_contract.json)、[条件计算](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/conditional_velocity_analysis_02.json) | App前冻结；条件数学不是PhysX预测 |
| 实际命令与输入 | [command](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_03/command.json)、[preflight](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_03/preflight.json) | 209直接/23 installed；明确C0/120/900 |
| 本次真实阻断 | [原始result](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_03/result.json)、[监督result](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_03/supervisor_result.json)、[console](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/attempt_03/console.log) | 原RUNNING/0physics与独立INCOMPLETE保留；console3931–3939 native fault |
| 停止与无有效C0 | [停止审计](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/attempt_03_runtime_stop_audit.json)、[缺失对照](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/attempt_03_unavailable_comparison.json) | 源码/配置一致不等于C0实际初态；no causal conclusion |
| H0六轴原始前缀 | [CSV](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/attempt_02_h0_only_six_joint_prefix.csv) | 11行、六轴四通道；仅H0，非新对照 |
| 最终语法/保护/增量 | [closeout audit](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/closeout_audit.json)、[本轮已有源码patch](../../../../../../../../logs/scan_assignment/20261010_cr12_native_root_move_scan/repro/transport_hold_20261011/production_changes.patch) | 10语法PASS；旧证据及index保持；新生产文件直接在E审阅 |
| 历史已接受范围 | [启动恢复主报告](CR12_MOBILE_STARTUP_RECOVERY_AND_MOVE_SCAN_RUNTIME_REPORT.md) | 用户接受诊断/记录/按约束停止，不改原移动FAIL |

