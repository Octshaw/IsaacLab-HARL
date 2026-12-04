# Observation vNext WP3｜容量投影、末态与 HARL

## 实际交付与入口

同一实际 OPEN 的 P2 与物理证据先封存为 I1，由原 I2 行派生取得基础与合法新任务集合。Bridge 用这次 I2 的结果计算本机候选成本，保存同一 bundle 对象与独立数值副本。BoundedTrainingEpisode.lift 验证来源身份，只把 vNext 数值传入 Actor/EP Critic。原 I1 保留旧 schema 的证据视图，现有 Resolver、Nearest 和原版调用仍可读取原物理成本。[采集](../../../../../../../../scripts/environments/_cr12_multi_robot_bridge.py) · [正式学习入口](../../../../../../../../scripts/environments/_cr12_bounded_continuous_training.py)

## 源码与复用

[数值合同](../../../assignment_observation_vnext.py)集中定义 18 个公共字段、每个任务 10 列的本机关系、全队静态 Pair Station、字段顺序、尺度与坐标规则。[容量投影](../../../assignment_bounded_policy_representation.py)使用独立 vNext 身份，actual 前缀映射到固定容量，真实 UNOWNED 映射到最后一个 owner 槽，Start 按每行去自身顺序映射。七维阶段下 M10/N300 的公共、Actor 和 Critic 宽度为 13,941、16,951、19,941。原动作空间为每机 301 个选项，NO_CLAIM 始终占容量末位。

同一投影用于普通 successor 与旧代末态。[终端 sidecar](../../../assignment_event_terminal_critic_sidecar.py)在旧场景退出前复制物理源，按最终已提交的 P2 派生候选数量，再生成旧代实际域 Critic。该路径按本槽交付／释放移除 reservation，保留实测 Start，省去 Actor 专属的名义时间和目标余量。TIME_LIMIT 按旧代来源验证和容量投影后求值，真正终止 bootstrap 为零。[历史缓冲](../../../assignment_bounded_policy_history.py) · [返回与 GAE](../../../assignment_bounded_policy_returns.py)

原 HAPPO、VCritic、外部 mask、行为 logprob、团队奖励及 K256 正式收集保持既有消费方式。Actor 的历史决策与 effective assignment 分别存储。checkpoint 的语义记录及模型身份包含新布局、有效性、三个物理尺度、原点规则和完整作业合同，模型指纹还绑定 Horizon 与业务步长。[优化状态](../../../assignment_bounded_policy_checkpoint.py) · [M3/N50 fresh 功能配置](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v2/observation_vnext_functional.json)

## 自主选择与约束

保留 OTHER 表达真实取消、恢复交接等无法归入六个正常阶段的情况。位置取每场景固定 WORLD 工件边界中点，轴向沿 WORLD。长度与间隙均取 4 m，包含 WAIT 的全部时间共用 30 s。R16 训练任务池三个实测边界的 133 条合法候选，其名义作业时长中位数为 32.34 s。首版按实体、Pair、合法边及 reservation 有效域解释空间量。各时间分量独立表达有效性。没有新增资格、安全、Reward 或时长阈值。[尺度与数据来源](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP2_IMPLEMENTATION_REPORT.md)

## 工程问题、验证与下一阶段

首轮 CPU 使用真实 HARL 与旧时限场景回放时，历史缓冲仍用原 I1 的 Critic 宽度校验新 sidecar。已改为对照当前版本的**实际域** Critic 描述，继续核对 sidecar 版本及 transition 身份。另将旧纯 CPU 测试直接构造私有 lifecycle state 的位置适配到扩展后的字段。

在仓库根目录用 C:/isaacenvs/isaac45_harl/python.exe 运行 `-B -X utf8 -m pytest -q source/isaaclab_tasks/test/test_assignment_observation_vnext.py`，三个用例全部通过。覆盖实际域→容量的本机切片、有效/未知零、坐标尺度、旧末拍与新场景故意不同的 Start、TIME_LIMIT 经真实 HARL buffer 的取值，以及小容量真实 Actor/Critic 优化后保存并载入 vNext checkpoint。在同一新域 OPEN 上，恢复前后冻结模型经 HARL deterministic 推理给出相同的原始容量动作；恢复模型在读取旧版观察时拒绝了 schema 不匹配。复跑 3/3 通过。CPU 更新只消费测试 fixture。正式容量下的 Native 样本、优化及运行时开销由 WP4 记录。[CPU 用例](../../../../../../test/test_assignment_observation_vnext.py) · [持续进度](LIFECYCLE_MRTA_OBSERVATION_VNEXT_DEVELOPMENT_PROGRESS.md)

现有 CPU 回归分两组顺序执行。容量表示、checkpoint、连续 driver、单次完成奖励及 Horizon 末槽 5 个文件共 26 passed、5 subtests passed。原 action、history、reviewed update 三个文件共 33 passed。这 59 个用例检验旧入口及交接，与上述 3 个 vNext 用例分开计数。

另对正式训练宿主运行 test_cr12_native_bounded_training.py，2/2 通过。首错前缀用例曾因 CPU 夹具的 frozen=None 触发成员查询错误，修正可选代表性元数据的空值读取后，原始边界错误可见。该修正不改变正式 App 的字典配置。

正式 M3/N50、M10/N300 标准 H 的首个 K256 完成实际 HAPPO 更新与 checkpoint 发布。独立读取权重、Adam 和清单确认 10 个 16,951 维 Actor、1 个 19,941 维 Critic。三个实际 Actor 消费 1、2、2 行，Critic 消费 256 槽。[标准 U1 复核](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_m3n50_fresh/attempt_01/learning_review.json) · [WP4 实测](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP4_NATIVE_AND_LEARNING_VALIDATION_REPORT.md)

同 H=3060 的两个 K 均在第 255 个本地 D12 读取旧代末态，各自的第 256 槽来自新 Stage。两个 1,612 维实际域 Critic 均已逐块复核到 19,941 维容量输入。独立恢复从短 H U1 的全部模型、Adam、ValueNorm、RNG 和进度出发，U2 通过 S10 并发布子 checkpoint。U2 中两个仲裁落选行仍以原提案进入 Actor 更新。[父子模型与实际优化复核](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cross_episode_resume/attempt_01/learning_review.json)
