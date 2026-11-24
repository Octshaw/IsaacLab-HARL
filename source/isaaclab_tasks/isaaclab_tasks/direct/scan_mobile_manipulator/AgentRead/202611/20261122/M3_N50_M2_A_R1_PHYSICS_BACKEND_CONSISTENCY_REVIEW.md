# M2-A-R1 · M3/N50 代表性 Native 验证的物理后端一致性核对

**M2-A BACKEND SOURCE CONSISTENCY VERIFIED**  
**NATIVE EFFECTIVE READBACK PENDING**

2026-11-22。M2-A 与 N21 的冻结 `scene_contract` 逐字段相等。当前建场代码显式写入 GPU Dynamics、GPU broadphase、TGS 和 120 Hz。N21 三台 CR12 所在场景的已保存读回符合这些值，当时的 PhysX override 为 −1（服从场景 schema）。原准备报告的两处“CPU Physics”应更正为 **GPU PhysX 场景配置，NumPy CPU Tensor 前端**。本次 App=0，执行分类仍为 NOT_RUN。[原报告及追记](M3_N50_M2_A_REPRESENTATIVE_NATIVE_EXECUTION_REPORT.md) · [N24 离线审阅，第 67–77 行](../20261120/LIFECYCLE_MRTA_S3_C2_N24_DUAL_TARGET_DRIVE_SEMANTICS_AND_OVERSHOOT_OFFLINE_ANALYSIS_REPORT.md)

## 从命令到求解器

原命令在项目根目录使用，本轮只读取入口源码。

```powershell
& C:/isaacenvs/isaac45_harl/python.exe -B scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/20261122_m3n50_m2_a/attempt_01 --representative-preflight logs/scan_assignment/20261122_m3n50_m2_a/preflight/prepared.json
```

1. **CLI 和 App 构造。** 父入口校验代表配置及输入指纹，将冻结记录传给唯一子进程。子进程与原训练入口共用 App 构造参数 `--headless --enable_cameras --device cpu`，Windows 启动助手选择 D3D12（`/app/vulkan=false`）。AppLauncher 选择 `isaaclab.python.headless.rendering.kit`。本次非分布式路径中 `device_id` 初值为 0，传入 `cpu` 时保留 0，再将 `physics_gpu=0`、`active_gpu=0` 传给 SimulationApp。已安装 Isaac Sim 4.5.0.0 的 SimulationApp 源码第 335–338 行将二者变成 `/physics/cudaDevice=0` 和 `/renderer/activeGpu=0`。设备序号选择与场景求解开关由不同代码控制。N21 的实际子命令同样含 `--device cpu`。[入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [AppLauncher](../../../../../../../../source/isaaclab/isaaclab/app/app_launcher.py) · [Windows 后端选择](../../../../../../../../scripts/environments/_windows_runtime_startup.py) · [N21 原命令](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/attempt_01/command.json)
2. **Python 配置与 Stage 作者。** 代表分支调用 `NativeTrainingHost.start_episode → run_multi_robot_baseline → candidate_outer_steps`。此路径用 `demos.Manager.open_new_stage`、source demo 的 `create` 以及 `author_mounted_scene → author_mounted_world` 建场，未构造 Isaac Lab 的 `SimulationCfg` 或用它创建 SimulationContext。因此本次 `SimulationCfg.device` 为“不适用”；类定义默认 `cuda:0`、`use_fabric=True` 均不参与此场景选择。在 `/World/physicsScene` 定义 UsdPhysics.Scene 后，作者逐项设置 PhysxSceneAPI 属性，并按场景的三台机器人创建实例。执行 map 仅选择 Pair、A2 和业务预算。当前两份场景作者脚本整文件 SHA 与 N21 有差异，结论来自下表属性、调用链和历史读回。[Host](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py) · [Stage 入口](../../../../../../../../scripts/environments/run_cr12_carrier_transfer.py) · [三机器人建场](../../../../../../../../scripts/environments/_cr12_multi_robot_scene.py) · [WORLD 与实例属性](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py) · [SimulationCfg 定义](../../../../../../../../source/isaaclab/isaaclab/sim/simulation_cfg.py)
3. **覆盖与读回。** 原 Fabric observer 在建场前执行，由 pre-PLAY 配置快照读取扩展状态、`/physics/suppressReadback`、输出设置、PhysX override 和组合后的 USD 属性。安装版 `omni.physx/bindings/_physx.pyi` 的 `get_overwrite_gpu_setting` 定义 −1=按 schema、0=强制 CPU、1=强制 GPU。现有配置审查接受 −1 或 1；0 会记录 admission problem。代表入口没有专属的 CPU 求解覆盖。当前进程的实际 override 尚不可知，故历史值 −1 只列在历史栏。[配置快照](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py) · [Fabric 干预](../../../../../../../../scripts/environments/_cr12_fabric_intervention.py)
4. **Tensor 与 CR12。** source 的 `on_tensor_start` 调用 `create_simulation_view('numpy')`，设置子空间根 `/`，创建各 Carrier 刚体视图。`TeamNative` 共享此 SimulationView，按当前三个实例的 AGV 路径创建 articulation 子视图；适配器核对 `FrontendNumpy`、ordinal −1 和 CPU 数据。实际 q/dq 由 `get_dof_positions/velocities` 取得；位置与速度目标使用对应 setter 和 target getter 回读。CPU 描述这些数组的访问位置，PhysX 求解管线由第 2、3 项决定。冻结 backend 摘要还沿用了两个子视图的旧计数字段；实例数取自实际场景循环，下一次用已保存的逐实例路径核对。[Native source](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py) · [TeamNative](../../../../../../../../scripts/environments/_cr12_multi_robot_native.py) · [NumPy 适配器](../../../../../../../../scripts/environments/_cr12_mounted_numpy_adapter.py)

## 逐项对照

历史列取自 N21 `attempt_01/result.json` 的 `carrier_configuration.observed`、`evidence.robots[*].evidence.raw_settings`、各 articulation 根的 geometry attributes 和 `native_view`。N24 为对历史 Native 的离线审阅。当前列是冻结请求与源码预期。表中“待”均表示 **NATIVE_READBACK_PENDING**。[N21 结果 JSON](../../../../../../../../logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/attempt_01/result.json) · [M2-A 冻结清单](../../../../../../../../logs/scan_assignment/20261122_m3n50_m2_a/preflight/prepared.json)

| 配置项 | N21 Native / N24 历史证据 | M2-A 请求或源码 | 判断与来源 | 本次读回 |
|---|---|---|---|---|
| CLI / SimulationCfg.device | N21 CLI 为 cpu | CLI 为 cpu；无 SimulationCfg 实例 | CLI 一致；见两条入口 | CLI 已静态确定 |
| GPU Dynamics / simulation pipeline | true；override −1 | author true；既有审查接受 −1 或 1 | GPU 管线配置一致；场景及 PhysX override 分别取证 | 待 |
| broadphase / solver | GPU / TGS | GPU / TGS | 一致；PhysicsScene 属性 | 待 |
| 时间步 / 更新 | 120 Hz，Asynchronous；N24 实测相邻步 0.008333333767950535 s | 120 Hz，Asynchronous；标称 dt=1/120 s | 一致；USD rate 和物理回调时钟 | 待 |
| 重力 | Z up，方向 [0,0,−1]，大小 9.8100004196167 m/s² | Z up、方向相同，作者写 9.81，冻结合同采用 float 读回精度 | 一致；UsdPhysics.Scene，米制 | 待 |
| 每迭代外力 | true | true | 一致；enableExternalForcesEveryIteration | 待 |
| articulation / dynamics | 三台根 enabled、自碰撞启用、位置/速度迭代 8/2；sleep=0、stabilization≈1e−5、根刚体重力启用；N24 记录六轴 force drive | 同一派生资产与 mount、force drive、8/2、自碰撞和 sleep-off；稳定化等继承项以组合属性为准 | 核心显式设置一致；USD / 实例作者与 pre-PLAY sleep-off | 待逐实例确认 |
| Tensor frontend / SimulationView device | FrontendNumpy，backend_ordinal=−1 | numpy，要求 CPU / −1 | 一致；Tensor 视图身份、getter/setter | 待 |
| PhysX CUDA / renderer GPU | 0 / 0；/app/vulkan=false | 请求 0 / 0、Headless D3D12、Camera 扩展 | 设备请求一致；渲染模式单列 | 待 |
| Fabric / 输出 / Tensor | Fabric=false，suppressReadback=false，tensors=true；updateToUsd=true，updateVelocitiesToUsd=false | 原 Fabric 关闭路径及原输出检查，预期同左 | 一致；扩展管理器与 Kit 设置 | 待 |

获批准的原运行已具备所需记录。先查 `episode_000/result.json` 中三实例的组合场景、raw_settings 和 override，再查 PLAY 后 SimulationView、articulation 身份、Native dt 与 endpoint 的当前 Scene 属性。某阶段未到达时保留其未读回状态。无需增加探针、改 PD 或另起一次 App。现有证据支持申请一次 M2-A Native 验证。

## 冻结身份与交付

工作树 HEAD `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`，main 领先 origin/main 4 个提交；开始审阅时有 18 个受跟踪改动、18 个未跟踪文件，暂存区为空。逐文件计算的 110 条直接输入与 32 条资产 SHA-256 全部匹配。原 `prepared.json` SHA-256 为 `64835ec903e1818d98460bd20395c061208bb60d723c7ac9ecc77618cae7392b`。本轮保留原配置、准备清单和命令，无需重冻或重跑 CPU 业务链。[代表配置](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_m2_a_r1_t13_native_v1.json)

本轮文档改动共四处：本报告、原 M2-A 报告末尾修订，以及 AgentRead 的 TASK_PROGRESS 和 REPORT_INDEX 导航。核对使用源码、安装定义与已保存 JSON；未读取大型原始 Physics trace。Native App、Stage 创建、Physics step、Render Product 创建与 Git 写操作均为 0，`attempt_01` 仍不存在。

**M2-A NATIVE PREPARED**  
**PHYSICS BACKEND SOURCE CONSISTENCY VERIFIED**  
**AWAITING USER RUN APPROVAL**
