# 里程碑依赖与共享代码审阅

2026-11-22 · 以 main 工作树对 HEAD 的默认三行上下文审阅。本文记录当前源码路径、Stage 构建所需外部数据及 CPU 证据边界。

## 正式 PD 输入与外部资产交付

**SOURCE_AND_CONFIG_COMMIT_READY · NATIVE_RUNTIME_REQUIRES_EXTERNAL_ASSETS**。正式路径为 NativeTrainingHost.start_episode → run_multi_robot_baseline → Demo.create → _cr12_multi_robot_scene.author_mounted_scene → _cr12_mounted_transfer_scene.author_mounted_instance → selected_configuration。每台机器读取版本化 PD 配置，按六关节次序与 rokea_cr12.py 的独立常量核对，再验证该源码的原始字节摘要。新装配的 source_sha256 记录实际使用的 PD 配置、机器人源码与引用 USD。[正式配置](../../../../../../../../scripts/environments/configs/cr12_pd_runtime_reference_v1.json) · [迁移字段、测试与来源映射](S3_MILESTONE_GIT_R1_PD_CONFIGURATION_MIGRATION_AND_COMMIT_READINESS_REPORT.md)

历史 result.json 和 preflight.json 仍留在 10 月 12 日 attempt_02，供来源审阅、旧监督清单及可选 CPU 历史对照。当前 bounded Native 场景不再打开二者；原读取关节参数的适配器和容差沿用。

| Native 必需外部来源或配套层（根目录相对路径） | 本机字节 | 普通 Git |
|---|---|---|
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/usd/cr12_fixed_lift0.usd` | 3,170 | .gitignore:12:**/*.usd |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/usd/configuration/cr12_fixed_lift0_base.usd` | 4,231,823 | .gitignore:12:**/*.usd |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/usd/configuration/cr12_fixed_lift0_physics.usd` | 4,193 | .gitignore:12:**/*.usd |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/usd/configuration/cr12_fixed_lift0_sensor.usd` | 670 | .gitignore:12:**/*.usd |

运行者须在以上路径自行提供同版本 USD 根层与三份配套层。仅有 Git 源码无法装配缺少这些文件的原生场景。原 URDF、派生 URDF、导出配置、N50 视点 CSV 和 Layout-B 工件 OBJ 的版本归属沿用上次审阅。此次只确认 USD 在本机并被忽略，未导入、导出、复制或验证新机运行。

## 训练与外部对照的调用关系

| 新增源码（均为普通未跟踪文件） | 用途 | 直接项目模块 |
|---|---|---|
| _cr12_bounded_continuous_training.py | CPU/Native 共用 D12 与 Reviewed Update Driver | assignment_bounded_policy_actions, assignment_bounded_policy_history, assignment_bounded_policy_representation, assignment_cr12_learning_contract, assignment_event_proposal_adapter |
| _cr12_bounded_training_config.py | 训练合同、输入与恢复身份 | _cr12_demo_spec, _cr12_layout_b_profile, _cr12_layout_b_scenario |
| _cr12_native_bounded_training.py | 同一 App 的原生 Episode、采槽与 K 间资源身份 | _cr12_compact_closeout_io, _cr12_multi_robot_runtime, run_cr12_carrier_poisson_reference |
| _cr12_nearest_reward.py | 可选外部 nearest 的原 Authority/Ledger 观测 | assignment_cr12_learning_contract |
| _cr12_training_journal.py | 长训练逐槽/更新证据、分段与资源观测 | _cr12_compact_closeout_io |
| run_cr12_native_bounded_training.py | 生产 supervisor/child、相机扩展加载、优化与发布 | _cr12_bounded_continuous_training, _cr12_bounded_training_config, _cr12_compact_closeout_io, _cr12_layout_b_collection, _cr12_native_bounded_training, _cr12_owned_process, _cr12_training_journal, _windows_runtime_startup, run_cr12_carrier_transfer, supervise_cr12_carrier_poisson_reference, assignment_bounded_policy_checkpoint, assignment_bounded_policy_models, assignment_bounded_policy_representation, assignment_cr12_learning_contract, assignment_cr12_learning_profile, assignment_event_profile_schema_contract_v2, assignment_event_training_evidence |

P1-B 的原 invocation 运行 run_cr12_native_bounded_training.py，传入新 attempt 与长期技术配置；supervise 准备 pilot.json 与 Windows Job，child 创建私有 Kit 配置，启用 headless、D3D12 和 isaacsim.sensors.camera。HARL 在当前环境的 site-packages，PyTorch、Isaac Lab、Isaac Sim 4.5/Kit、相机扩展及可用的 LFS 实体都属于运行前提。py 文件均可由 HEAD 或本次 INCLUDE 提供。外部 HARL/SDK 安装与上述本地资产并非此次 Git 源码快照的一部分。[P1-B 原始命令](../../../../../../../../logs/scan_assignment/20261122_s3_exp_p1_b_10_300_headless_long_pilot/repro/invocation.json)

CPU 用例从真实 optimize/Driver/Bridge 注入物理反馈或 FixtureHost；CLI supervisor/child 使用 NativeTrainingHost 和同一 optimizer。当前 rollout 沿用原动作 Codec、Actor 历史、returns/GAE、R3-B 顺序更新与 R3-C 优化状态。representation 提取同一 schema digest；models 允许先按 capacity/schema 创建参数，再绑定新物理域。新旧 API 的 10 个 independent Actor、集中 Critic 和显式 validity 保持原合同。Host 在完整 D12 后让出 outer step，K 仅触发更新；同一活跃 Episode 保持原 Stage/Binding，真实终态后新建 Episode/Stage，跨进程从合法已发布状态恢复。原子发布由现有 R3-C 实现。

P1-B 历史冻结 149 项，上轮全部匹配。本轮按同一清单核对，148 项仍相同；唯一预期差异为 _cr12_mounted_transfer_scene.py 的 PD 来源迁移。其余 42 个共享 hunk 沿用原审阅。[R1 差异](S3_MILESTONE_GIT_R1_PD_CONFIGURATION_MIGRATION_AND_COMMIT_READINESS_REPORT.md)

外部 nearest 使用可选配置合入 shared-speed-margin 的正式预检，A2-R1 的原 child 是 run_cr12_integrated_demo.py。工厂从 frozen.nearest_reward_ledger 选择输出，Bridge 调用原 Cr12TeamRewardLedgerV1，观察 OPEN、admission、Authority outcome、后续 OPEN/终态或 abort；缺省保持原 nearest 输出，导出失败不更改交付或行为。它标记 EXTERNAL_NEAREST/on_policy=false，不产生 Actor 样本或更新。原生 3/4 的第一笔同槽 +0.9996 及下一 OPEN 已验证。正常完成进入 on-policy Critic 已有 CPU 证据；Native on-policy 正奖励仍未验证。

历史 collection/update/mobile_base_scan 三个 supervisor 的 OLD_PATH 指向 logs/scan_assignment/20261009_cr12_policy_evaluation/repro/supervise_cr12_policy_evaluation.py。当前训练 supervisor 使用已跟踪的 supervise_cr12_carrier_poisson_reference 和 _cr12_owned_process。P1-B 的 invoke_once.py、review_pilot.py 是历史调度和独立归约；正式 fresh 入口没有直接导入这些 ignored Python。恢复还需要指定父 checkpoint 的完整 generation、latest 和严格一致的优化合同。普通 Git 也不提供原始 Physics 收据、预检输出和这些优化状态。

## 六个版本化输入

| 文件 | 场景/用途 | Actual M/N | Capacity | H/K | 本次 U / 线性 LR 总 U | 模式与发布位置（相对 attempt） |
|---|---|---|---|---|---|---|
| cr12_bounded_training_10_300.json | layout-b-training | 3/50 | 10/300 | 120/2 | 1/8 | fresh；间隔 1，./checkpoint_<全局更新序号> |
| cr12_bounded_training_10_300_m2n4_long_pilot_v1.json | staggered-multidirection-demo | 2/4 | 10/300 | 6144/32 | 12/12 | fresh；间隔 4，checkpoints/checkpoint_<全局更新序号> |
| cr12_bounded_training_10_300_m2n4_native_resume_v1.json | staggered-multidirection-demo | 2/4 | 10/300 | 120/2 | 1/8 | resume；间隔 1，./checkpoint_<全局更新序号> |
| cr12_bounded_training_pilot.json | staggered-multidirection-demo | 2/4 | 4/8 | 24/3 | 2/8 | fresh；间隔 1，./checkpoint_<全局更新序号> |
| cr12_layout_b_m3n50_technical_validation_pairs_v1.json | Layout-B 授权三对 | 3/50 | 由训练配置指定 | 调用者指定 | 无独立调度 | 提供输入，不发布优化状态 |
| cr12_staggered_nearest_reward_observation_v1.json | staggered nearest | 2/4 | 外部规则策略 | 场景 H，无 K | 无独立调度 | 提供输入，不发布优化状态 |

H 的单位为业务 Physics intervals，K 为 D12 槽，每槽 12 intervals。4/8 配置为兼容 pilot。M3/N50 配置 execution_file=null，Native 使用 --execution-file 显式传入技术配对文件。三对为 r0/t0、r1/t29、r2/t2，仅 TECHNICAL_VALIDATION_ONLY；其余 147 对没有物理可行性结论。配置并未授予正式 N50 域。历史 resume 输入是相对该 JSON 的 ../../../logs/scan_assignment/20261121_s3_c3_c_b_r2_stage_boundary/attempt_01/checkpoint_1，读入时展开为绝对路径。六份 JSON 未发现机器绝对路径、账号口令或密钥。长 pilot H6144/K32、目标 U12，实际到 U11；独立发布 U4/U8。H、K、线性调度、墙钟预算各按原合同使用。

## 共享文件逐 hunk

下列 12 个文件共 42 个 hunk，定位符为当前 git diff 的旧/新范围。分类标注该 hunk 的主要职责；混合 nearest/训练的调用点在说明中分开。建议整文件进入同一个候选提交。Stage 观察属于已验证 C3-C-B-R2 的执行证据链。

### _cr12_camera_capture.py

| 原行范围 → 工作树范围 | 归类 | 作用 |
|---|---|---|
| `-253,7 → +253,7` | NATIVE_EXECUTION_REQUIRED | 按 layout_b_workpiece 分配相机请求配额，覆盖训练和原 probe；沿用各自既有额度。 |

### _cr12_demo_spec.py

| 原行范围 → 工作树范围 | 归类 | 作用 |
|---|---|---|
| `-127,6 → +127,9` | TRAINING_REQUIRED | 从 frozen.training 重建 TrainingConfig 再比对场景身份。 |

### _cr12_layout_b_profile.py

| 原行范围 → 工作树范围 | 归类 | 作用 |
|---|---|---|
| `-119,3 → +119,35` | SCENE_REQUIRED | 独立 LayoutBTrainingContract 从场景预算导出请求、传感器和命令配额；训练 manifest 标识 reviewed update。 |

### _cr12_layout_b_scenario.py

| 原行范围 → 工作树范围 | 归类 | 作用 |
|---|---|---|
| `-38,6 → +38,7` | SCENE_REQUIRED | 显式标记 Layout-B 工件，独立于 probe_only。 |
| `-86,7 → +87,11` | SCENE_REQUIRED | 从原 probe 构造抽出同一套几何加载。 |
| `-103,6 → +108,7` | SCENE_REQUIRED | 返回相同 taskset 以供两种合同绑定。 |
| `-224,3 → +230,84` | SCENE_REQUIRED | 训练场景显式载入冻结 Pair/Station 文件并绑定摘要、H、请求/相机预算和几何；不扩大批准配对。 |

### _cr12_multi_robot_bridge.py

| 原行范围 → 工作树范围 | 归类 | 作用 |
|---|---|---|
| `-53,7 → +53,7` | TRAINING_REQUIRED | 构造接收 Episode H 与可选 nearest 路径。 |
| `-72,6 → +72,11` | TRAINING_REQUIRED | H 在场景区间内按完整 D12 表达，实际训练时间上限进入 Bridge。 |
| `-101,7 → +106,16` | L2_REWARD_REQUIRED | 区分 bounded collection、原 probe、既有 solver；仅外部 nearest 可挂观测 Ledger。 |
| `-208,6 → +222,23` | LIFECYCLE_REQUIRED | 同一初始化代码生成首个 learning bundle，checked fresh，沿用同一 domain。 |
| `-216,25 → +247,23` | TRAINING_REQUIRED | OPEN 采用已采样的 Actual bundle 与原 resolution；外部 nearest 在此观察。 |
| `-265,8 → +294,8` | LIFECYCLE_REQUIRED | 按现有决策路径提交 Resolver，覆盖非空 collection。 |
| `-288,8 → +317,10` | L2_REWARD_REQUIRED | 源 admission 已成立时以原 publication 开始记账，保留 collection 起点。 |
| `-340,8 → +371,10` | L2_REWARD_REQUIRED | 另一交接入口绑定同一 admission 和 block 起点。 |
| `-466,8 → +499,10` | L2_REWARD_REQUIRED | Authority outcome 已产生后 settle，同一边界完成 collection reward。 |
| `-516,7 → +551,7` | TRAINING_REQUIRED | 把已提交的 last_result 交给当前 collection。 |
| `-534,6 → +569,8` | L2_REWARD_REQUIRED | 终态以真实 terminal historical payload 收尾。 |
| `-558,6 → +595,8` | L2_REWARD_REQUIRED | 外部观测在原异常路径 abort。 |
| `-572,12 → +611,13` | L2_REWARD_REQUIRED | 仅启用时追加 nearest 摘要；评估时长取有效 H 与物理 dt。 |

### _cr12_multi_robot_fixture.py

| 原行范围 → 工作树范围 | 归类 | 作用 |
|---|---|---|
| `-150,4 → +150,5` | SCENE_REQUIRED | 公开训练执行文件的 feasibility_source；原 probe 保留 request-only 语义。 |

### _cr12_multi_robot_handoff.py

| 原行范围 → 工作树范围 | 归类 | 作用 |
|---|---|---|
| `-214,6 → +214,14` | LIFECYCLE_REQUIRED | bounded_parked 只在无活动 D12 时承认原时间戳已 serviced，交还 Host。 |

### _cr12_multi_robot_runtime.py

| 原行范围 → 工作树范围 | 归类 | 作用 |
|---|---|---|
| `-89,8 → +89,9` | L2_REWARD_REQUIRED | 将可选 nearest 导出目的传给实例。 |
| `-102,6 → +103,8` | TRAINING_REQUIRED | 初始化 bounded_episode 与 parked 状态。 |
| `-639,7 → +642,7` | SCENE_REQUIRED | Layout-B 采集上下文绑定真实场景身份。 |
| `-696,7 → +699,7` | SCENE_REQUIRED | Layout-B 源收据记录相同 actual_scene。 |
| `-1158,7 → +1161,20` | TRAINING_REQUIRED | Bridge 接收 H 和 nearest 参数；从 Native slots 建首个 Episode 并停在首次 OPEN 前。 |
| `-1219,6 → +1235,10` | TRAINING_REQUIRED | D12 后在原 outer 边界停车等待 Host。 |
| `-1250,22 → +1270,34` | LIFECYCLE_REQUIRED | 提取原等待派发；open_bounded_d12 核实 episode/handoff stamp 后放行一次，保留 binding。 |
| `-1425,6 → +1457,14` | NATIVE_EXECUTION_REQUIRED | 同一 App 替换 Stage 时使旧视图失效并释放 slot adapter 引用。 |
| `-1450,13 → +1490,30` | L2_REWARD_REQUIRED | 从 frozen 验证可选外部 nearest 导出；绑定训练 namespace、Layout-B 场景和 carrier 外循环。 |
| `-1481,6 → +1538,9` | NATIVE_EXECUTION_REQUIRED | 训练返回可逐步推进的 carrier generator，原运行路径继续调用同步入口。 |

### _cr12_multi_robot_scene.py

| 原行范围 → 工作树范围 | 归类 | 作用 |
|---|---|---|
| `-42,7 → +42,7` | SCENE_REQUIRED | 有 Layout-B 工件的场景均 author 已登记 mesh。 |
| `-110,7 → +110,7` | SCENE_REQUIRED | 几何核对以同一工件标志计算 collider 数。 |

### _cr12_shared_task_scenario.py

| 原行范围 → 工作树范围 | 归类 | 作用 |
|---|---|---|
| `-259,8 → +259,8` | SCENE_REQUIRED | 认可显式不可变 LayoutBTrainingScenario 类型。 |
| `-275,6 → +275,12` | SCENE_REQUIRED | 按冻结 execution_file/H 反建场景并核对完整 identity。 |

### run_cr12_carrier_poisson_reference.py

| 原行范围 → 工作树范围 | 归类 | 作用 |
|---|---|---|
| `-1128,7 → +1128,7` | NATIVE_EXECUTION_REQUIRED | close_reference 增加 retain_app 选项，默认沿用整 App 清理。 |
| `-1269,6 → +1269,8` | NATIVE_EXECUTION_REQUIRED | 清理当前 Episode 后可保留 App，由下一 Stage 继续。 |

### run_cr12_carrier_transfer.py

| 原行范围 → 工作树范围 | 归类 | 作用 |
|---|---|---|
| `-254,7 → +254,12` | NATIVE_EXECUTION_REQUIRED | run_candidate 耗尽原循环，提供 candidate_outer_steps 给训练 Host。 |
| `-359,11 → +364,12` | NATIVE_EXECUTION_REQUIRED | Headless 训练跳过 GUI viewport 恢复；相机扩展仍由训练 child 显式启用。 |
| `-383,25 → +389,48` | NATIVE_EXECUTION_REQUIRED | 记录 Stage OPEN 请求、OPENED callback、Demo.create、首次 source update 七个边界；仅 Layout-B training，记录异常保留原 SDK 路径。 |
| `-481,6 → +510,7` | TRAINING_REQUIRED | 每个既有 outer 步交回 runtime 供 Host 读取；不额外推进 Physics。 |

## 与主线分离的改动

test_cr12_demo_fd_diagnostic.py 的三个 hunk 引入旧 receipt fixture、检查 identity/clock、收紧旧线 FD 错误匹配，归类 HISTORICAL_DIAGNOSTIC；保留现有工作树修改并排除。其余两个被改的旧测试仅开放 build_bridge=False 与 nearest_reward_path，使统一容量/nearest 可复用同一 fixture。11 月 18 日报告副本和原名在 HEAD 指向相同 blob 2db46a85dcdb6cf64a8c3c0ec152a4ba52e8e3e5，原名仍在。查到 L2-A 与审计 CSV 的删除史文字；未发现需要副本才能解析的文档链接或代码读取。建议记录这项已存在的重复文件删除。
