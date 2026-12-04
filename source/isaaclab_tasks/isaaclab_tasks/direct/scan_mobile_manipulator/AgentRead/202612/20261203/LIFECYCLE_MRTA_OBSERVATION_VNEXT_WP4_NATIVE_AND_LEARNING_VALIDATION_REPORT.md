# Observation vNext WP4｜Native 与学习验证

## 验证目的与运行配置

小场景使用已有 M3/N4 Native Force、固定初始任务与旧 Pair departure 表，核对有效交付、无 owner 收臂、重新接单以及最后一次交付后的完整终态。M2/N4 的原演示没有这套逐 Pair 端点，已在 CPU 上保留其生命周期事务回归。本次选用已有三机场景，不另做运动规划或 IK 资产准备。[小场景入口](../../../../../../../../scripts/environments/prepare_cr12_vnext_cycle.py) · [WP1](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP1_IMPLEMENTATION_REPORT.md)

学习场景为正式规模 M3/N50、容量 M10/N300、当前 v2 任务池、独立 fresh 权重和原 K256。测试配置仅请求一次更新，沿用原 24 更新学习率日程。另以 H=3060 的独立 lineage 验证真实 TIME_LIMIT、同一 K 跨回合以及恢复后继续更新。U8 保持暂停。数据源、归一化与终态接口在 [WP2](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP2_IMPLEMENTATION_REPORT.md) 和 [WP3](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP3_IMPLEMENTATION_REPORT.md) 报告中定位。[fresh 配置](../../../../../../../../scripts/environments/configs/cr12_s5_surface_pool_v2/observation_vnext_functional.json)

## 源码、记录与复核方法

正式入口从同一 TrainingConfig 构建实际采集和 HARL 模型。NativeTrainingHost 在执行 D12 前保留本次共同 OPEN，在提交后将原始 proposal/logprob、effective、DVM、各机剩余时间和选中边的数值关联到当槽的 Journal。独立复核按 transition、namespace、receipt/token 回读 Journal，检查奖励、终端、模型和优化器文件。代表性小场景使用同一 Native 监督入口及既有外部提案方式。CPU 宿主夹具的首错前缀已修复并复测，详见 WP3。没有新增准入、物理阈值、训练超参或安全裕量。[Native 记录宿主](../../../../../../../../scripts/environments/_cr12_native_bounded_training.py) · [训练、保存和监督入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [逐槽及权重复核程序](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_m3n50_fresh/review_learning.py)

M3/N50 三次调用从仓库根使用 Isaac 环境的 python.exe，入口为 scripts/environments/run_cr12_native_bounded_training.py，参数为结果组下新建的 attempt_01 和 --config 对应配置。三次使用相同 seed=20261130、D12、reward 合同、运动档及原学习日程。下面区分标准 H=60000（500 业务秒）及单独的 H=3060（25.5 业务秒）。标准 schema 为 081b6ee082727c71a172210da4b8a0d4c76f02c5b576d1fda5d3fea442772983，短 H 为 89e8672000ec193612d17c49abce4b2acf0fccaaca718d498ae9ebe262a95432。[标准输入清单](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_m3n50_fresh/attempt_01/pilot.json) · [短 H fresh 配置](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cross_episode/fresh_h3060_k256.json) · [同 H 续训配置](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cross_episode_resume/resume_h3060_k256.json)

## CPU 和代表性 Native 验证

- M3/N4 初始分配 0/2/3，实际 OPEN 的 Actor 为 16,951 维、Critic 为 19,941 维。[监督目录](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cycle_m3n4/attempt_01)
- M3/N50 的 CPU 配置与投影干运行使用真实任务 draw0 和旧物理样本，初始 Ready 为该测试的显式输入。各机合法候选 28/37/49，114 条合法边的双时间均有效，CPU 得到 Actor [1,10,16951]、Critic [1,19941]。该行不计入 Native rollout 或优化。[CPU 干运行证据](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp2/fresh_draw0_cpu_open.json)

## 完整作业终点

M3/N4 已结束。四个任务各交付一次，完成次数按机器人为 [1,2,1]。第 343 个 D12（post 4118）最后一项交付时，所有任务无 owner，r1 仍欠收臂。其后 55 个完整 D12 的奖励合计 −0.022。物理 Ready 在 post 4776，P2 在 post 4778 发布真成功并 ACK，整回合 398 槽、4776 个业务物理 interval、总奖励 3.8408。9 个 OPEN 存在无主尾段与可提出任务的同伴，所观测场景未触发由此同伴实际遮挡而拒绝 Station 的分支。运行使用外部指定任务，学习更新为零。监督退出码 0、无强停且无残留子进程。Simulation STOP 的调用有返回证据，Python App.close 返回未记录。实际控制的源码身份及小幅后续更改列在 WP1。[逐槽、端点、收据及退出复核](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cycle_m3n4/attempt_01/cycle_review.json)

## M3/N50 测试性训练

标准 H=60000 的 M3/N50 已结算 #140 和 #148 的两次交付。r2 在 #202 实际领取 T1，r1 在 #204 实际领取 T34；该候选的 Goal disk 余量为 −0.3475 m，原 Station 判定仍为合法，仲裁正常生效。标准 U1 已通过 S10。第 243 个 D12 的 R0/T41 是第三次交付。#1、#202、#204 三个决策窗合计 5 个 Actor 样本（1/2/2）；五次真实提案均生效，其他 253 槽为全 forced。Critic 消费全部 256 槽。各实际 Actor 的 Adam 各执行 1 步，Critic 的 Adam 执行 1 步，团队奖励 2.8976。其余七个容量 Actor 没有训练样本。十个 Actor 的首层宽 16,951，Critic 首层宽 19,941；26 项 checkpoint 内容文件哈希独立匹配。标准 U1 清单 SHA-256 为 6a307e647108521c724c6f8a1cfdf37b5c20a1b0fcbd6638b4cc8a05ec06eed5，owner 退出码 0、无强停且无残留子进程。该 rollout 中全部 256 个 bootstrap 来源均为当前 episode 的后继。[逐槽及权重复核](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_m3n50_fresh/attempt_01/learning_review.json)

### 短 Horizon 的跨回合 U1

在第 255 个 D12（post 3062）收到了 TIME_LIMIT，旧幕 receipt=255、facts token=254，ACK 一次。旧幕 r0 仍欠收臂，r1/T34 与 r2/T1 保有 owner，三机 Ready 均为假，terminated=false、truncated=true。旧代实际域 Critic 保存了 1,612 个有限值；按同 schema 投影为 19,941 维。原始 bootstrap 记录为 TIME_LIMIT_PRE_RESET_ACTUAL_V2。第 256 槽在另一 Stage、draw 1、post 1 开始，三台机器人均 Ready、任务无 owner，发生两次领取、一次自愿 NO_CLAIM。同一 K256 的四个决策窗合计 8 个有效样本（2/3/3），252 个全 forced 槽，Critic 消费全部 256 槽。七次任务提案均生效，真实 C 三次，奖励 2.8976。三个真实 Actor 和 Critic 各执行一次 Adam 更新，S10 通过，U1 checkpoint 清单 SHA-256 为 478cd400f050fa26acb04f222adf2957fb4e4ece7a64dc40ea1cac75f9d74403。[逐槽、ACK 与 checkpoint 复核](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cross_episode/attempt_01/learning_review.json)

用更新前的同一 Critic 复算旧末拍得到 −0.9920589，新幕首 OPEN 记录的是 −2.0618582。Journal 保存了旧代输入、来源标记及新幕首值；旧末值标量为离线复算。普通 OPEN 只持久化被提出候选的时间/几何，完整有向 Start 可从旧代 Critic 的相应字段取回。[跨幕数值复核](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_m3n50_fresh/cross_episode_critic_replay.json)

### 同版本 U2 恢复

独立进程读取短 H 的 U1，从累计 D12=256、update=1 恢复。父档的 10 个 Actor、各自的 Adam、单 Critic/Adam、ValueNorm 及 Torch CPU RNG 与实际加载值相符。上次活跃物理 episode 计 interrupted=1，重启本身奖励为 0、没有生成终止。新物理域从 draw 2 开始。[恢复收据](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cross_episode_resume/attempt_01/resume_load.json)

| U2 决策所在 D12 | 真正采样的原始提案 | 事务结果 |
|---|---|---|
| #257 | r0/T46、r1/T30、r2/T42 | 三项均生效，r2/T42 在 #385 交付 |
| #444 | r2/T35 | 生效，实际路线等待延续到该幕超时 |
| #512（draw 3 首窗） | r0/T31、r1/T19、r2/T47 | r0 路线冲突落选，r1 空间冲突落选，r2 领到 T47 |

#511 使用旧域 receipt=255、token=254、store=258，三个 owner 仍在，TIME_LIMIT 且 ACK 一次。旧末态实际 1,612 维，投影到容量后的 19,941 维可逐块取回源值。用恢复的 U1 Critic 离线算得旧末值 3.3093567，新幕首 OPEN 记录值为 3.8601704。#512 两个落选行的 effective 均为 −1，Actor 历史仍保存原 proposal 31/19 和各自 logprob −3.30217/−3.48483。[旧末态重算](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_m3n50_fresh/cross_episode_resume_critic_replay.json) · [逐槽、提案及拒绝证据](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cross_episode_resume/attempt_01/learning_review.json)

U2 本次 7 个有效 Actor 样本（2/2/3），253 个全 forced 槽，Critic 消费 256 个 D12，真实扫描交付 1 项，团队奖励 0.8976。实际三机的 Adam 各加 1 步，Critic 加 1 步。父子 checkpoint 实读确认三个实际 Actor 和 Critic 的权重均已改变，七个填充 Actor 的权重逐个相同。短 H lineage 累计三个 Actor 各 2 步、Critic 2 步、D12=512。U2 通过 S10，26 项 checkpoint 内容哈希全部相符，新清单 SHA-256 为 4828a68907595bc6a25add561c6e245a77b3d21370f7cd4f1400cb713d297093。[U2 优化收据](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cross_episode_resume/attempt_01/training_updates.jsonl) · [已验证的新 checkpoint](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cross_episode_resume/attempt_01/checkpoints/checkpoint_2)

## 结论边界

代表性 M3/N4 覆盖完整作业自然成功。标准规模的功能验证按 K256 停止，其真实交付、Actor/Adam 和 Critic 消费分别以各次运行的窗口计数。不同 Horizon 的 checkpoint 独立管理。三个学习进程各启动一个 Native App，均由监督记录 exit=0、forced=false、remaining=[]。只观测到 Python App.close 开始及进程退出。所有训练取样合计为三个 K256，标准和短 H 各自保有独立学习进度。现有功能证据不能估计长期收益或策略优劣。工程实施已按授权停止，正式长训练、策略效果比较及系统性消融待审阅。[统一进度](LIFECYCLE_MRTA_OBSERVATION_VNEXT_DEVELOPMENT_PROGRESS.md)
