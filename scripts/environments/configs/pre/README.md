# 长期复用的预实验输入

这里保存当前 CPU 回归和实验准备实际读取的数据。正式场景 PD、D1、K1、C1 和任务映射继续由上一级版本化配置定义。历史运行身份、每步物理反馈、终止原因和原始审阅仍以对应的 logs 目录为准。

当另一个受维护的入口开始固定使用某次实验的数据，把必要的小输入复制到这里，将读取方指向代码区。在下表登记来源实验、文件、用途和 SHA-256。完整副本保持原字节；若输入只需部分字段，登记提取规则及两端摘要，逐字段与来源对照。原始 logs 继续支持历史复核，两份无需同步。变更输入语义时保留版本记录。每次实际运行仍须用当前代码、外部资产、环境及本次预算生成自己的冻结凭据。

`representative/` 两份带有历史身份的 prepared 副本为 R4/R7 的只读父记录。旧运行 ID、本机解释器路径、历史哈希和内部证据路径保留原貌；准备器对照它们后生成新记录。相对 SDK 路径使用当前 Python 环境根目录解析。Tuning 的输入规格保留已验证的安装和物理资产摘要，私有 Kit 配置从本机指定源重新取哈希。`scene/` 与 `station/` 保存 CPU 测试的原始对照数据。目录内 JSON/CSV 的 Git 属性保留文件字节，保障历史 SHA 在不同换行设置下可复核。

## 输入目录与来源

来源路径相对仓库根目录，新路径相对此目录。相同摘要表示逐字节一致。摘要在迁移时实际计算。

| 新路径 | 历史来源 | 来源 SHA-256 | 副本或派生 SHA-256 | 消费者与用途 |
|---|---|---|---|---|
| `scene/carrier_transfer_scene_fixture_03.json` | `logs/scan_assignment/20261016_cr12_carrier_transfer/repro/carrier_transfer_scene_fixture_03.json` | `f1399699e8bb4453ddb656e1f7ea4bb199194eeb609425d0c60bfe84f944b575` | `f1399699e8bb4453ddb656e1f7ea4bb199194eeb609425d0c60bfe84f944b575` | 原字节。test_cr12_carrier_transfer_supervisor。场景快照与准入测试 |
| `scene/mounted_transfer_scene_fixture_02.json` | `logs/scan_assignment/20261016_cr12_carrier_transfer/repro/mounted_transfer_scene_fixture_02.json` | `9210e3cf3442cf5221a2dbbda9d96b46799cb8be086fcabd4aa37870ff263ae5` | `9210e3cf3442cf5221a2dbbda9d96b46799cb8be086fcabd4aa37870ff263ae5` | 原字节。test_cr12_mounted_transfer_supervisor 及引用 ports.R 的下游。场景快照与准入测试 |
| `station/planar_candidate.json` | `logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/planar_candidate.json` | `cb129dfa2577313963241a14bb850a42bcceb3356482cad6c0b2b423a9d723a5` | `cb129dfa2577313963241a14bb850a42bcceb3356482cad6c0b2b423a9d723a5` | 原字节。test_cr12_task_station_planar_contract。停车、首边界、轨迹或已观测关节状态的独立回归样本 |
| `station/first_boundary_checks.json` | `logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/first_boundary_checks.json` | `391d777743af808b9ce1dfd64cbc378e273e758bd2ae82e571e0dfb57a7ef63b` | `391d777743af808b9ce1dfd64cbc378e273e758bd2ae82e571e0dfb57a7ef63b` | 原字节。test_cr12_task_station_planar_contract、test_cr12_delayed_first_route。停车、首边界、轨迹或已观测关节状态的独立回归样本 |
| `station/trajectory.csv` | `logs/scan_assignment/20261020_cr12_task_motion_handoff/repro/trajectory.csv` | `b45dc1fe5bcb1562ea5ee24dc7a1eee01527787ddae783a74ea9ee43002870b9` | `b45dc1fe5bcb1562ea5ee24dc7a1eee01527787ddae783a74ea9ee43002870b9` | 原字节。test_cr12_task_station_planar_contract。停车、首边界、轨迹或已观测关节状态的独立回归样本 |
| `station/failure_pair.json` | `logs/scan_assignment/20261021_cr12_acceleration_contract_review/repro/failure_pair.json` | `4508b55dce01ec8d08efa078b79d4857d8192ced5df6748c3624eb1b2404d247` | `4508b55dce01ec8d08efa078b79d4857d8192ced5df6748c3624eb1b2404d247` | 原字节。test_cr12_acceleration_diagnostic_contract。停车、首边界、轨迹或已观测关节状态的独立回归样本 |
| `station/terminal_cache.json` | `logs/scan_assignment/20261024_cr12_arm_takeover_plan/repro/terminal_cache.json` | `ffc6a0a54f0db66575d1593690c5f28475e1cedda4387ea665e28abaaca0334f` | `ffc6a0a54f0db66575d1593690c5f28475e1cedda4387ea665e28abaaca0334f` | 原字节。test_cr12_arm_positioning_session。停车、首边界、轨迹或已观测关节状态的独立回归样本 |
| `station/history_terminal_cache.json` | `logs/scan_assignment/20261028_cr12_two_task_continuation_plan/repro/history_terminal_cache.json` | `a44ca685bd5ffae9cc018dca8045c0d01fb8d420e1349d10a20bd1718e833af9` | `a44ca685bd5ffae9cc018dca8045c0d01fb8d420e1349d10a20bd1718e833af9` | 原字节。test_cr12_two_task_candidate_math。停车、首边界、轨迹或已观测关节状态的独立回归样本 |
| `tuning/common.json` | `logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/repro/common.json` | `48eb13651ca5d41dc61a42a63e3aa1fe113997488704c9a8faf9ac5ba25acc55` | `48eb13651ca5d41dc61a42a63e3aa1fe113997488704c9a8faf9ac5ba25acc55` | 原字节。run_cr12_j4_stiffness_probe、supervise_cr12_full_arm_tuning。4849 保持初态或名义弧静态负载采样 |
| `tuning/nominal_arc.csv` | `logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/repro/nominal_arc.csv` | `3a6c2c15ca7e007933b843b4f4a518c82f359fe0329ceed563ca0c3f35f0618c` | `3a6c2c15ca7e007933b843b4f4a518c82f359fe0329ceed563ca0c3f35f0618c` | 原字节。supervise_cr12_full_arm_tuning。4849 保持初态或名义弧静态负载采样 |
| `representative/m2_a_reference.json` | `logs/scan_assignment/20261122_m3n50_m2_a/preflight/prepared.json` | `64835ec903e1818d98460bd20395c061208bb60d723c7ac9ecc77618cae7392b` | `64835ec903e1818d98460bd20395c061208bb60d723c7ac9ecc77618cae7392b` | 原字节。_cr12_r4_d1_representative。历史 M2-A 字节身份及 R4 字段对照 |
| `representative/r4_reference.json` | `logs/scan_assignment/20261123_cr12_phys_r4_m3n50_d1_t13/preflight/prepared.json` | `836d73e848c8f0bf8434227ea48d4b2bb3885fac0fdca35c11d3f7de92da4379` | `836d73e848c8f0bf8434227ea48d4b2bb3885fac0fdca35c11d3f7de92da4379` | 原字节。_cr12_r7_d1_k1。历史 R4 字节身份及 R7 字段对照 |
| `representative/asset_reference_v1.json` | `logs/scan_assignment/20261120_cr12_fixed5s_handoff_s3_c2_n21_tracking/repro/preflight_input.json` | `bfb6d3bb1eabf7a38c85bc29e4b089a204759c196686a99ed1243a2d2a6f9fb5` | `570fa1c95046add3b0a38561c507b3bae0485a7805b6dba804a984096d63083f` | 提取。_cr12_m2_a_representative。仅取 asset_sha256，SDK 根转换为 sdk/，保留独立资产摘要 |
| `tuning/r7_station_reference_v1.json` | `logs/scan_assignment/20261123_cr12_phys_r7_m3n50_d1_k1_t13/attempt_01/m2_a_independent_review.json` | `b855c6efd454ba0ddb8121e287d2202e0a485f45ead9d960ceb87c9ecf10aada` | `6c87a3c147741a288e69abe81e2218367714dd23f43766bbe1e20431558cd37f` | 提取。supervise_cr12_full_arm_tuning。仅取接管 root/clock、停车 carrier、参考弧首尾、步数、WORLD goal 与摘要 |
| `tuning/isolated_inputs_v1.json` | `logs/scan_assignment/20261123_cr12_phys_r6_j4_stiffness/K1/frozen.json` | `24d45d3e2a713e33efbb804d7ea41ce275bafe5a9cdaf64d16c73f83348f9d2e` | `872b08e938a58b742acf55012f7768f195a8b6d2d4f00fee0819f646bed6d5e6` | 提取。supervise_cr12_full_arm_tuning。提取场景协议、源文件名和外部固定摘要。去掉旧身份、预算、工作树摘要、用户配置及继承的十个历史日志引用 |
