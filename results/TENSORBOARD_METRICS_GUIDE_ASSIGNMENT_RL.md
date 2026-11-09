# TensorBoard 指标解释指南：Assignment RL / HAPPO / N=50 M=3

Date: 2026-06-30

适用范围：

```text
task = Isaac-Scan-Mobile-Manipulator-Direct-v0
algorithm = HAPPO
assignment_rl = true
num_viewpoints = 50
num_agents = 3
noop_id = 50
action_space = Discrete(51) per robot
assignment_episode_length = 300
```

本文档用于解释当前 assignment RL 训练中 TensorBoard 里出现的各类 scalar tag，方便后续查看训练曲线时快速回忆每条曲线的含义、正常范围和异常信号。

本文档不是正式实验报告，也不是策略质量结论。它主要用于训练调试和曲线阅读。

---

## 0. 先看哪些曲线？

TensorBoard 里曲线很多，不建议一开始全部看。建议按优先级看。

### 最小核心面板

```text
coverage_ratio
new_viewpoints
assignment_rl_reward/final_reward_mean
agent0/dist_entropy
agent1/dist_entropy
agent2/dist_entropy
critic/value_loss
```

### 推荐调试面板

```text
coverage_ratio
new_viewpoints
mean_reward
assignment_rl_reward/base_env_reward_mean
assignment_rl_reward/final_reward_mean
assignment_rl_reward/repeated_same_target_no_progress_mean
assignment_rl_reward/global_no_progress_mean
assignment_rl_reward/steps_since_global_coverage_gain_mean
assignment_rl.selected_available_mask
assignment_rl.valid_action_count
agent0/dist_entropy
agent1/dist_entropy
agent2/dist_entropy
critic/value_loss
critic/average_step_rewards
```

### 暂时不要作为核心判断的指标

```text
Total_Reward
assignment_rl_reward/global_coverage_gain_mean
```

原因：

- `Total_Reward` 的量级和 `mean_reward` / `final_reward_mean` 不一致，更像 HARL logger 的内部聚合值，不适合直接判断策略质量。
- `assignment_rl_reward/global_coverage_gain_mean` 在当前日志中可能过于稀疏或统计口径不直观。即使它为 0，`coverage_ratio` 和 `new_viewpoints` 仍然可能在提升。

---

## 1. 环境 / 任务指标

这些指标描述任务完成情况和环境执行结果，是最重要的一组。

### 1.1 `coverage_ratio`

含义：当前 episode 或统计窗口内已经覆盖的视点比例。

对于当前 N=50：

```text
coverage_ratio = 已覆盖视点数 / 50
```

例子：

```text
0.90 = 45 / 50 个视点已覆盖
0.50 = 25 / 50 个视点已覆盖
0.32 = 约 16 / 50 个视点已覆盖
```

怎么看：

- 越高越好。
- 看 moving average，不要只看单点。
- 如果长期卡在很低值，例如 0.05~0.10，说明策略基本没有学到有效覆盖行为。
- 如果能从低值逐渐上升，说明训练至少有学习趋势。

当前 300k 观察：

```text
first20 mean ≈ 0.112
last20 mean  ≈ 0.437
max          ≈ 0.594
final        ≈ 0.319
```

解释：300k 训练中 coverage 有明显提升，但还没有接近 nearest/greedy baseline 的 0.900 水平。

---

### 1.2 `new_viewpoints`

含义：当前统计窗口内新增覆盖视点的数量比例或均值。

它和 `coverage_ratio` 相关，但不等价：

```text
coverage_ratio = 累计覆盖多少
new_viewpoints = 最近是否还在产生新覆盖
```

怎么看：

- 越高越好。
- 如果 `coverage_ratio` 不低，但 `new_viewpoints` 长期接近 0，说明策略可能已经进入 plateau。
- 如果后期 `new_viewpoints` 仍然有非零值，说明策略还在继续推进覆盖。

当前 300k 观察：

```text
first20 mean ≈ 0.025
last20 mean  ≈ 0.105
max          ≈ 0.143
```

解释：后期新增覆盖明显高于早期，是好信号。

---

### 1.3 `duplicate_scans`

含义：执行结果层面的重复扫描 / 重复覆盖 / 无效重复扫描比例。

注意它不是 assignment action 层面的重复选择。它更接近扫描完成结果。

区别：

```text
duplicate_scans = 扫描结果层面的重复
assignment_rl.duplicate_count = assignment 动作层面的重复
```

怎么看：

- 过高不好，说明机器人在重复做低效扫描。
- 但它不一定越低越好，因为策略探索更多视点时可能伴随一些重复扫描。
- 应该和 `coverage_ratio` 一起看：如果 coverage 上升，duplicate 轻微上升可以接受；如果 coverage 不涨但 duplicate 上升，说明策略在无效重复。

当前 300k 观察：

```text
first20 mean ≈ 0.016
last20 mean  ≈ 0.085
max          ≈ 0.212
```

解释：后期 coverage 提升的同时 duplicate scans 也增加，需要继续观察，但目前不是崩坏信号。

---

### 1.4 `reach_violation`

含义：机器人选择或执行时出现 reach / capability 约束违反的比例。

怎么看：

- 越低越好。
- 如果 coverage 上升是靠大量 reach violation 换来的，则策略不可靠。
- 如果 reach violation 长期升高，需要检查可达性、mask、reward 或执行逻辑。

当前 300k 观察：

```text
first20 mean ≈ 0.0196
last20 mean  ≈ 0.0495
max          ≈ 0.0584
```

解释：后期略有升高，但还没有爆炸。后续更长训练需要继续观察。

---

### 1.5 `mean_reward`

含义：base environment reward 的平均值，也就是 wrapper reward shaping 之前的环境奖励均值。

它通常接近：

```text
assignment_rl_reward/base_env_reward_mean
```

怎么看：

- 越高通常越好。
- 它表示环境原始奖励趋势，不包含 assignment wrapper 额外惩罚后的最终训练 reward。
- 如果 `mean_reward` 上升但 `final_reward_mean` 不上升，说明 wrapper penalty 抵消了环境奖励。

当前 300k 观察：

```text
first20 mean ≈ 0.124
last20 mean  ≈ 0.566
max          ≈ 0.782
```

解释：base reward 后期明显更高，说明策略找到了一些更能产生覆盖收益的行为。

---

## 2. Assignment 动作诊断指标：`assignment_rl.*`

这些指标描述策略选出的 assignment action 是否合理，不直接等同于环境 reward。

---

### 2.1 `assignment_rl.duplicate_count`

含义：assignment 动作层面的重复选择诊断。

通常用于观察多机器人是否在 assignment 决策时出现重复目标、重复行为或相关重复选择。

怎么看：

- 过高不好。
- 但它不是最终扫描结果层面的重复，不能和 `duplicate_scans` 混用。
- 如果它低，但 `duplicate_scans` 高，说明动作层面可能没明显重复，但执行结果仍然重复。

当前 300k 观察：

```text
first ≈ 0.045
last  ≈ 0.025
max   ≈ 0.093
```

解释：不高，且后期没有明显恶化。

---

### 2.2 `assignment_rl.noop_count`

含义：每步平均有多少机器人选择 noop。

当前有 3 个机器人，所以：

```text
0.0 = 基本没人 noop
3.0 = 三个机器人都 noop
```

怎么看：

- 不一定越低越好，因为在没有可用目标时 noop 是合理的。
- 但如果早期/中期目标很多时 noop_count 很高，说明策略可能逃避决策。

当前 300k 观察：

```text
first ≈ 0.048
last  ≈ 0.073
```

解释：noop 很少，不是主要问题。

---

### 2.3 `assignment_rl.valid_action_count`

含义：每步平均有多少机器人选择有效动作。

当前有 3 个机器人，所以健康值应该接近：

```text
3.0
```

怎么看：

- 接近 3.0 是好信号。
- 如果显著低于 3.0，需要检查 mask、action decoding 或 noop/invalid action 统计口径。

当前 300k 观察：

```text
first ≈ 2.952
last  ≈ 2.927
```

解释：很健康，大多数机器人都在选择有效动作。

---

### 2.4 `assignment_rl.selected_available_mask`

含义：策略选出的 action 是否在 `available_actions` mask 允许范围内。

理想值：

```text
接近 1.0
```

怎么看：

- 接近 1.0 表示 masked action path 正常。
- 如果明显低于 1.0，要检查 `available_actions[:, agent_id, :]` 是否正确传入 actor，以及 action decoding 是否和 mask 对齐。

当前 300k 观察：

```text
first ≈ 0.984
last  ≈ 0.976
min   ≈ 0.950
```

解释：整体正常。偶尔低于 1.0 可能和 noop、done/reset 或统计口径有关，但目前不是主要问题。

---

## 3. Assignment reward 分解：`assignment_rl_reward/*`

这组指标是 assignment wrapper 对 reward 做分解后的日志。它们能帮助判断最终训练 reward 是由 base env reward 贡献，还是被 wrapper penalty 抵消。

当前 wrapper reward 大致是：

```text
final_reward
= base_env_reward
+ repeated_same_target_no_progress
+ global_no_progress
+ selected_path_cost
```

其中 `selected_path_cost` 当前默认禁用，scale 为 0.0。

---

### 3.1 `assignment_rl_reward/base_env_reward_mean`

含义：assignment wrapper shaping 前的 base environment reward 均值。

通常接近：

```text
mean_reward
```

怎么看：

- 越高通常越好。
- 用它判断环境原始覆盖奖励是否在改善。
- 与 `final_reward_mean` 对比，可以看出 wrapper penalty 的影响。

当前 300k 观察：

```text
first20 mean ≈ 0.124
last20 mean  ≈ 0.566
```

解释：base env reward 后期明显提升。

---

### 3.2 `assignment_rl_reward/repeated_same_target_no_progress_mean`

含义：同一个机器人重复选择同一个目标，且没有带来新 coverage 时的惩罚。

当前公式逻辑：

```text
- repeated_assignment_penalty_scale
  * max(0, same_target_streak - repeated_assignment_grace_steps)
```

默认参数：

```text
repeated_assignment_penalty_scale = 0.01
repeated_assignment_grace_steps = 2
```

怎么看：

- 这是负数或 0。
- 越接近 0 越好。
- 如果越来越负，说明策略出现较多 repeated same-target no-progress。
- 它变负不一定说明训练失败，但说明策略还在重复尝试一些无进展目标。

当前 300k 观察：

```text
first20 mean ≈ -0.0099
last20 mean  ≈ -0.1485
min          ≈ -0.463
final        ≈ -0.232
```

解释：后期 repeated penalty 明显变大。策略有学习覆盖，但仍有较多重复无进展行为。

---

### 3.3 `assignment_rl_reward/global_no_progress_mean`

含义：全局 coverage 长时间没有增长时的 team-level 惩罚。

当前公式逻辑：

```text
- min(
    no_progress_penalty_scale * max(0, steps_since_global_coverage_gain - no_progress_grace_steps),
    no_progress_penalty_cap
  )
```

默认参数：

```text
no_progress_penalty_scale = 0.01
no_progress_grace_steps = 2
no_progress_penalty_cap = 0.05
```

所以它最多约为：

```text
-0.05
```

怎么看：

- 越接近 0 越好。
- 长期接近 -0.05，说明大部分时间处于 no-progress 状态。
- 如果 `steps_since_global_coverage_gain_mean` 正常但它仍然接近 cap，说明这是 episode 内真实 no-progress，而不是 reset bug。

当前 300k 观察：

```text
≈ -0.0493
```

解释：几乎长期接近 cap。说明虽然 coverage 在提升，但 episode 内仍有大量时间没有产生新覆盖。

---

### 3.4 `assignment_rl_reward/selected_path_cost_mean`

含义：选中目标的路径代价惩罚。

当前默认配置：

```text
selected_path_cost_penalty_scale = 0.0
```

因此当前应该看到：

```text
selected_path_cost_mean = 0.0
```

怎么看：

- 当前它为 0 是正常的。
- 不要用它判断当前策略是否考虑路径代价。
- 之后如果启用 path cost reward，再重新解释它。

为什么当前禁用：

```text
path cost alone 可能鼓励机器人停留在低成本但无进展的重复目标附近。
```

---

### 3.5 `assignment_rl_reward/total_assignment_reward_adjustment_mean`

含义：所有 assignment wrapper shaping 项的总和。

大致为：

```text
repeated_same_target_no_progress
+ global_no_progress
+ selected_path_cost
```

怎么看：

- 通常是负数或 0。
- 越负表示 wrapper penalty 越强。
- 要和 `base_env_reward_mean` 一起看。如果 base reward 上升更多，则 final reward 仍然可以提高。

当前 300k 观察：

```text
first20 mean ≈ -0.059
last20 mean  ≈ -0.198
final        ≈ -0.282
```

解释：后期 repeated penalty 增大，导致总 shaping adjustment 更负。

---

### 3.6 `assignment_rl_reward/final_reward_mean`

含义：真正返回给 HARL 训练的最终 reward。

大致为：

```text
final_reward_mean
= base_env_reward_mean
+ total_assignment_reward_adjustment_mean
```

这是最应该关注的 reward 指标之一。

怎么看：

- 越高通常越好。
- 如果长期接近 0 或负值，说明 reward signal 可能太弱或 penalty 太重。
- 如果它后期明显高于早期，说明训练 reward 趋势是正向的。

当前 300k 观察：

```text
first20 mean ≈ 0.065
last20 mean  ≈ 0.368
max          ≈ 0.664
final        ≈ 0.144
```

解释：虽然 penalty 变强，但最终 reward 后期仍明显高于早期，是好信号。

---

### 3.7 `assignment_rl_reward/steps_since_global_coverage_gain_mean`

含义：距离上次 global coverage gain 已经过了多少 step。

它应该是 episode-local 指标。

当前 episode length：

```text
assignment_episode_length = 300
```

所以正常情况下不应该出现几千。

怎么看：

- 正常范围大致应在 0~300 内。
- 如果出现 6000、9000，说明 wrapper-local history 很可能跨 episode 累积，reset 有问题。
- Phase 9D-1A 已经修复了这个问题。

当前 300k 观察：

```text
min ≈ 148.51
max ≈ 149.49
final ≈ 148.84
```

解释：非常正常。说明 assignment-history reset bug 没有复发。

---

### 3.8 `assignment_rl_reward/global_coverage_gain_mean`

含义：global coverage gain 的平均统计项。

当前观察：

```text
0.0
```

怎么看：

- 暂时不要作为主要判断指标。
- 因为当前 300k 中 `coverage_ratio` 和 `new_viewpoints` 明显在上升，但这个值仍为 0，说明它的 logging 口径可能比较稀疏，或者不适合用作直观曲线。
- 判断是否产生覆盖增益时，优先看 `coverage_ratio` 和 `new_viewpoints`。

---

## 4. Actor / PPO 指标：`agent*/...`

当前有 3 个机器人，对应 3 个 actor：

```text
agent0
agent1
agent2
```

每个 agent 都有一组 actor training scalar。

---

### 4.1 `agent*/policy_loss`

含义：PPO/HAPPO actor 的 policy loss。

注意：

```text
它不是普通监督学习里的 loss。
它可以是负数。
它不应该被理解为越低越好。
```

怎么看：

- 主要看是否 NaN、是否突然爆炸。
- 接近 0 可能表示 policy update 幅度变小。
- 单独看 policy_loss 不能判断策略好坏，必须结合 coverage、reward、entropy。

当前 300k 观察：

```text
agent0 final ≈ -0.00006
agent1 final ≈ -0.00113
agent2 final ≈ -0.01274
```

解释：后期 actor 更新幅度变小。可能是策略趋于确定，也可能是探索下降。

---

### 4.2 `agent*/dist_entropy`

含义：actor 动作分布的 entropy，也就是探索程度。

当前每个 actor 是 51-way Discrete/Categorical：

```text
50 个 viewpoint action + 1 个 noop action
```

如果动作接近均匀随机，最大 entropy 约为：

```text
ln(51) ≈ 3.93
```

怎么看：

- 初期高 entropy 是正常的，表示探索充分。
- 后期 entropy 降低说明策略变得更确定。
- 如果 entropy 很快降到接近 0，同时 coverage 卡住，可能是探索塌缩。
- 如果 entropy 降低但 coverage/reward 上升，可能是策略学到了有用偏好。

当前 300k 观察：

```text
agent0:
  first ≈ 3.77
  final ≈ 0.074
  min   ≈ 0.015

agent1:
  first ≈ 3.76
  final ≈ 0.357

agent2:
  first ≈ 3.82
  final ≈ 1.061
```

解释：agent0 已经非常确定，agent1 也明显确定，agent2 仍保留较多探索。因为 coverage 有提升，所以目前不能直接判定为坏；但后续训练必须重点观察 entropy。

---

### 4.3 `agent*/actor_grad_norm`

含义：actor 网络梯度范数。

怎么看：

- 用来判断 actor 更新是否数值稳定。
- 如果突然非常大，可能梯度爆炸。
- 如果长期极低且 reward/coverage 不提升，可能学习停滞。

当前 300k 观察：

```text
agent0 final ≈ 0.061
agent1 final ≈ 0.229
agent2 final ≈ 0.697
```

解释：没有爆炸。后期梯度变小，与 entropy 下降和 policy_loss 接近 0 一致。

---

### 4.4 `agent*/ratio`

含义：PPO 的重要性采样 ratio。

大致为：

```text
new_policy_prob / old_policy_prob
```

PPO 会通过 clipping 限制它不要偏离 1 太多。

怎么看：

- 健康值通常接近 1。
- 如果长期严重偏离 1，说明 policy update 可能过大或训练不稳定。

当前 300k 观察：

```text
agent0 final ≈ 1.000
agent1 final ≈ 1.003
agent2 final ≈ 0.992
```

解释：非常正常，PPO update 没有明显失控。

---

## 5. Critic 指标

critic 是 centralized value function，用来估计状态价值，帮助 actor 学习。

---

### 5.1 `critic/value_loss`

含义：critic 预测 value 和实际 return / target 之间的误差。

怎么看：

- 不要求单调下降，但不能爆炸。
- 如果 value_loss 巨大且持续增大，说明 critic 学不稳。
- 如果 value_loss 后期较低，通常说明 value fitting 比较稳定。

当前 300k 观察：

```text
first20 mean ≈ 0.223
last20 mean  ≈ 0.009
final        ≈ 0.004
max          ≈ 0.821
```

解释：critic 没有爆炸，后期拟合更稳定。

---

### 5.2 `critic/critic_grad_norm`

含义：critic 网络梯度范数。

怎么看：

- 用来判断 critic 更新是否稳定。
- 突然爆炸需要警惕。

当前 300k 观察：

```text
first ≈ 4.67
final ≈ 0.132
```

解释：没有爆炸，后期梯度变小。

---

### 5.3 `critic/average_step_rewards`

含义：runner / critic 侧统计到的平均 step reward。

怎么看：

- 越高通常越好。
- 趋势应该和 `assignment_rl_reward/final_reward_mean` 大致一致。
- 如果它上升，说明训练实际看到的 reward 在改善。

当前 300k 观察：

```text
first20 mean ≈ 0.086
last20 mean  ≈ 0.533
final        ≈ 0.438
```

解释：后期明显提高，是好信号。

---

## 6. HARL 聚合指标

### 6.1 `Total_Reward`

含义：HARL logger 中的一个 reward 聚合指标。

当前 300k 观察：

```text
first ≈ 222475
max   ≈ 226784
final ≈ 223906
```

为什么这么大：

- 它和 `mean_reward`、`final_reward_mean`、`critic/average_step_rewards` 不是同一量级。
- 它在第一个 logging 点就已经是 2.22e5，不像是从 0 开始逐步累积的 episode reward。
- 它很可能是 HARL logger 内部的 raw aggregate / cumulative-style value，不适合直接判断策略质量。

怎么看：

```text
不要把 Total_Reward 当作核心训练指标。
不要因为它到 2.26e+5 就认为 reward 爆炸。
优先看 final_reward_mean、mean_reward、coverage_ratio、critic/average_step_rewards。
```

当前判断：

```text
Total_Reward 数值很大，但其它核心 reward/value 指标正常，所以它不是当前训练异常证据。
```

---

## 7. 当前 300k debug training 的整体解读

根据当前 300k 的 TensorBoard scalar：

### 好信号

```text
没有 NaN/Inf
coverage_ratio 后期明显高于早期
new_viewpoints 后期明显高于早期
mean_reward 后期明显高于早期
final_reward_mean 后期明显高于早期
critic/value_loss 没有爆炸
agent*/ratio 接近 1
steps_since_global_coverage_gain_mean 保持在 150 左右，没有 reset bug 复发
models 和 best_model 正常保存
```

### 需要继续观察的信号

```text
agent0 entropy 已经很低
agent1 entropy 也明显下降
global_no_progress_mean 长期接近 -0.05 cap
repeated_same_target_no_progress_mean 后期更负
duplicate_scans 和 reach_violation 后期略升高
```

### 当前结论

```text
300k debug training 是健康的，并且有学习趋势。
但它还不是正式策略质量结论。
下一步应该做 multi-seed 300k 或更长 debug training，并与 baseline evaluation 协议对齐后再判断策略效果。
```

---

## 8. 常见误解

### 误解 1：`Total_Reward` 到 2.26e+5，说明 reward 爆炸

不一定。

判断 reward 是否异常，应优先看：

```text
assignment_rl_reward/final_reward_mean
critic/average_step_rewards
critic/value_loss
是否有 NaN/Inf
```

当前这些指标都正常。

---

### 误解 2：`policy_loss` 接近 0，说明训练失败

不一定。

PPO policy loss 不是普通监督学习 loss。它接近 0 可能表示 policy update 幅度变小。需要结合：

```text
coverage_ratio
final_reward_mean
dist_entropy
```

一起判断。

---

### 误解 3：`global_no_progress_mean` 接近 -0.05，说明 reset bug 又出现了

不一定。

reset bug 的证据应该是：

```text
steps_since_global_coverage_gain_mean 到几千甚至上万
```

当前该指标约 148~149，说明 reset 是正常的。`global_no_progress_mean` 接近 cap 是 episode 内真实 no-progress 较多。

---

### 误解 4：entropy 越低越好

不一定。

entropy 下降说明策略更确定。它可能代表学到了有效行为，也可能代表探索塌缩。

判断方法：

```text
entropy 下降 + coverage/reward 上升 = 可能是正常学习
entropy 下降 + coverage/reward 停滞 = 可能是探索塌缩
```

当前属于前者，但需要继续观察。

---

## 9. 后续看 TensorBoard 的建议流程

每次新训练跑完后，按这个顺序看：

### Step 1：看数值稳定性

```text
是否有 NaN/Inf
critic/value_loss 是否爆炸
agent*/actor_grad_norm 是否爆炸
critic/critic_grad_norm 是否爆炸
```

### Step 2：看 reset 是否正常

```text
assignment_rl_reward/steps_since_global_coverage_gain_mean 是否保持在 0~300 范围内
```

如果又出现几千，优先检查 reset / done-env partial reset。

### Step 3：看任务是否变好

```text
coverage_ratio 是否上升
new_viewpoints 是否不长期为 0
```

### Step 4：看 reward 是否支持任务改善

```text
base_env_reward_mean 是否上升
final_reward_mean 是否上升
critic/average_step_rewards 是否上升
```

### Step 5：看策略是否探索不足

```text
agent*/dist_entropy 是否过快接近 0
coverage 是否同时卡住
```

### Step 6：看失败模式

```text
global_no_progress_mean 是否长期 cap
repeated_same_target_no_progress_mean 是否越来越负
duplicate_scans 是否上升
reach_violation 是否上升
```

---

## 10. 当前阶段推荐记录模板

以后每次训练可以按这个模板写简短总结：

```text
Experiment:
  exp_name =
  seed =
  num_env_steps =
  num_envs =
  assignment_episode_length =

Stability:
  nonfinite scalar values = yes/no
  value_loss explosion = yes/no
  grad_norm explosion = yes/no
  steps_since_global_coverage_gain reset healthy = yes/no

Task trend:
  coverage_ratio first20 mean =
  coverage_ratio last20 mean =
  coverage_ratio max =
  new_viewpoints first20 mean =
  new_viewpoints last20 mean =

Reward trend:
  final_reward_mean first20 mean =
  final_reward_mean last20 mean =
  base_env_reward_mean first20 mean =
  base_env_reward_mean last20 mean =

Exploration:
  agent0 entropy final =
  agent1 entropy final =
  agent2 entropy final =

Failure signals:
  global_no_progress_mean last20 mean =
  repeated_same_target_no_progress_mean last20 mean =
  duplicate_scans last20 mean =
  reach_violation last20 mean =

Conclusion:
  healthy debug run / unstable run / needs reward or exploration diagnosis / ready for next scoped phase
```

---

## 11. 当前项目背景引用路径

相关项目文档：

```text
AgentRead/20260629/PHASE9B3_REWARD_SMOKE_REPORT.md
AgentRead/20260629/PHASE9C2_TRAINING_ENTRY_READINESS_FIXES_REPORT.md
AgentRead/20260629/PHASE9D0_TINY_TRAINING_SMOKE_REPORT.md
AgentRead/20260629/PHASE9D1A_ASSIGNMENT_HISTORY_RESET_DIAGNOSTIC_REPORT.md
AgentRead/TASK_PROGRESS.md
```

相关训练结果：

```text
results/isaaclab/Isaac-Scan-Mobile-Manipulator-Direct-v0/happo/assignment_happo_n50_phase9d2_debug_train_300k/...
```
