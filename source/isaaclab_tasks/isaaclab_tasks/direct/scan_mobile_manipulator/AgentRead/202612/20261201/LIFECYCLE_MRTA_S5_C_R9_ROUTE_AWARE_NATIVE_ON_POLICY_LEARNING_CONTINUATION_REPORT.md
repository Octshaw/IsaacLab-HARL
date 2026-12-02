# S5-C-R9 · 路线感知 Native on-policy 连续学习

2026-12-01 · Actual M3/N50 · 唯一正式 attempt 01 · 待 GPT 独立审阅

## A　执行结论

从 R5 U1 完整优化状态恢复后，在新的 Native 物理 Episode 连续完成 **U2–U8**。7 个 K 均通过 S10 并发布可校验的 optimization checkpoint。新增 1792 个完整 D12、179.2 s 业务时间，含 17 个真实 Actor 样本、11 次 Claim、9 次带新鲜 RGB-D 和 OFF 的 Authority Complete。九个 +0.9996 的团队奖励槽全部进入实际优化，整段净奖励 **8.2832**。累计消费 **2048 D12**，未消费尾段为零。最新代为 [U8 generation 0](../../../../../../../../logs/scan_assignment/s5_c_r9_u1_resume_m3n50_u8/attempt_01/checkpoints/checkpoint_8/generation_00000000/checkpoint_manifest.json)。

**分类：U2–U8 续训完成；R8 首次路线冲突仲裁、实际发车重检及后继静止保持取得 Native 证据；后继互阻未解除。** r1 完成 7 个任务后失去全部可选任务，最后 562 个槽没有分配自由度。U7、U8 的两个 Critic 更新有效，Actor 均按零样本语义跳过。团队持续取得任务进展的能力仍有限。单次监督 wall 为 6 h 40 min 13 s，子进程自然退出，物理关闭标签为 `STOP_UNCONFIRMED`。

## B　实验及恢复身份

本轮在 `E:\Project\IsaacLab_HARL`、main、HEAD `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993` 运行。工作树含前序阶段修改，暂存区为空。入场时无冲突的 Isaac/Kit 或 bounded training 进程；可用 RAM 13.31 GiB、输出卷可用 182.90 GiB、RTX 4060 Ti 可用显存 6649 / 8188 MiB。运行使用普通 supervisor 和一个新目录，未启动 smoke App。

```powershell
& C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 -u scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s5_c_r9_u1_resume_m3n50_u8/attempt_01 --config scripts/environments/configs/cr12_s5_surface_pool_v2/s5_c_resume_u2_u8.json
```

| 身份 | 实际输入或证据 |
|---|---|
| 环境、学习合同 | Headless E1，Actual 3/50，capacity 10/300，120 Hz，D12，H=60000，K=256，新增 7 次更新，schedule=24，seed=20261130，每次 reviewed update 保存。Lightweight。单 App，owned/cumulative 28800 s、playing 28680 s 为资源计划 |
| 正式配置 SHA | `b1ab9b096a3bf622d8cf66064ec87d26cdc7f3e86adc7133ebe1ab59aa500b4b` |
| R8 源码/输入集合 | 实际 pilot 的 53 项 direct_input_sha256 经路径规范化，与 R8 独审集合逐项相同。摘要 `dd1e9571f4fff33bd8caea7b6301e597dc2f015b5569f0aa48131cf75cfaa7db` |
| 执行域 v2 | 池 `0063670a184d2f6fe26b9f0d403bc433893f9e659d2f2c2ece4a32a9482fa780`；viewpoints `f92cfd85474e6a3c28287bf477702d0f582f960ad469f95903e0374b21688210`；全池 152 边 |
| draw 1 | 新 namespace `s5_c_r9_u1_resume_m3n50_u8_attempt_01_episode_000`；50 任务、104 边。taskset `61cfda2538eb173b420827574e81302a810118d4b69d0cc5f980968367f68345`；execution `9122f1be76dff61584568ea756908bfa88e1403ed248d6150c374eaa6430a212` |
| 父状态 | R5 U1 generation 0，manifest `e07f0184966fb37264e9a6ecd17e62dc4eb55244eae4671aecb1a43415bdd1d8`；R9 实际 load 的全部 Actor、各 Adam、Critic/Adam、ValueNorm、CPU RNG、steps、final_source、index=1、已消费 256，与正式 R7 恢复收据相同 |

沿用原 Carrier 工作档、Force Drive、scanner、2 mm margin、mixed variants 及实际反馈保护，normal execution_recovery=None。父 metadata 的 completed=0、interrupted=0、active=[true] 导出 first_draw=1。在新的物理 Stage 开始独立 transition；首次 OPEN 的三机均可决策，ownership 及执行请求从新绑定开始。R5 未消费 82 槽、R7 未消费 60 槽分别留在旧 namespace。本轮从全局槽 257 重新采样。

## C　Native 路线感知分配

首次真实 Actor 自然复现了 R7 的危险提案。r2/local5/global112 在原 Resolver 顺序中先获准。r0/local23/global107 的完整预览在相对 interval 724 发现 r0 actual × r2 endpoint 的 AGV 冲突；r1/local41 因 Station 冲突落选。预览日志在 Authority 事务前产生，两个败方在该 OPEN 均无 binding、相机请求、路线启动或 Release。实际行为采样和 effective 分开存储。

| 实际 OPEN post | raw（r0/r1/r2） | effective | 真实结果 |
|---:|---|---|---|
| 1 | 23 / 41 / 5 | −1 / −1 / 5 | 一次批次仅 Claim r2。路线检查 5.800 s |
| 14 | 41 / 0 / 5 | 41 / −1 / 5 | r0 自主重选 global138 获准；r1 再次因 Station 约束落选 |
| 26 | 41 / 18 / 5 | 41 / 18 / 5 | r1 自主重选 global62 获准，三机并行 |

r2 的首运 preview SHA 为 `fc950c24688bd2638f6981596f5cee77f4417036e2938e969b6f224a73c9f6b3`，实际 post 2 重编为 `29de6fe19b6925251e6f0ca67d21f64fcc34e5487a259c99b25e9413803236c9`。后一个身份有独立 launch 兼容检查、route_begin 和实际运输反馈。r0、r1 的首运分别在 post 14、26 重检，所见同伴从当前进度向前比较。R7 的同一危险组合在 R9 **实际提案时被拆开**，也实际越过 post 726。这个结论限于该次分配；被拒的组合没有作为并行轨迹执行。


首次 OPEN 三机 base/selectable 分别为 22/22、33/33、49/49，DVM 均为真；原 logprob 为 −3.155720、−3.556169、−3.952865。第二次 OPEN 的两位自由 Actor 分别剩 16/21、16/32 个 selectable/base 任务，第三次 r1 剩 15/31。三个 OPEN 之后至末端的实际合法 local ID、Station blocker、原样本、logprob 和裁决均有记录。[逐槽行为与历史 mask](../../../../../../../../logs/scan_assignment/s5_c_r9_u1_resume_m3n50_u8/attempt_01/training_slots.jsonl) · [自由决策及绑定](../../../../../../../../logs/scan_assignment/20261201_s5_c_r9/learning.json)。

| 分母与计数口径 | 实际值 |
|---|---:|
| 全部 DVM 决策（含主动 NO-CLAIM）中的路线拒绝 | 1 / 17 = 5.88% |
| 实际选任务的 Actor 提案中的路线拒绝 | 1 / 14 = 7.14% |
| 进入 route-arbitration 检查的 proposal（含后继留待发车检查） | 1 / 12 = 8.33% |
| 实际生成完整 preclaim 参考并比较的 proposal | 1 / 4 = 25.00% |
| Station 拒绝 / 同任务争领败方 / 提案阶段 planner 无路拒绝 | 2 / 0 / 0 |
| 有效 Claim | 11 / 14 次任务提案，或 11 / 17 次自由决策 |

唯一一次路线落选后，r0 下一 OPEN 选择了不同任务并成功 Claim。其间跨一个 D12，提案 source post 由 1 到 14，含启动边界的一个额外 post。下一自由动作重复原任务 0 次、改选 1 次、主动 NO-CLAIM 0 次；同一 robot-task 的最长连续拒绝长度为 1，重复拒绝引起的额外编译、wall 及业务等待均为零。全程另有 3 次主动 NO-CLAIM。后继起步的 2907 次静止重评来自已绑定执行器。[预览、比较对象、路线和发车反馈](../../../../../../../../logs/scan_assignment/20261201_s5_c_r9/routes.json)。

## D　实际发车与等待

9 条运输路线（3 条首运、6 条后继）均有 launch 兼容检查，候选 SHA 与随后 route_begin 的 SHA 一致，9 条均取得通过的 route_complete 跟踪指标。首运起点保留 measured source、关节构型、B0/A0、下一 post 反馈；同伴证据含实际驻留、同时提案和 remaining_route 的 next packet index。r2 的 SHA 在首运重编后改变，r0/r1 首运的 SHA 相同，也都重新检查。后继 Claim 先绑定，待真实 departure 结束再编译准入。Lightweight 保留参考标识、首个 post 的反馈和整段完成指标，缺少逐包写入原始调用收据。自然轨迹中同时有 2 台处于 ROUTE 共 1327 个 interval，3 台共 972 个。

两个后继都已完成上一任务，获得新 Claim，完成 departure，到达真实运输构型，然后由起步 planner 报 `start_blocked`，运行时进入 `WAIT_CONTINUATION_ROUTE`。完整占位盘、目标、实测 Carrier/AGV、六轴 q/dq、首末 source clock 见 [逐绑定等待见证](../../../../../../../../logs/scan_assignment/20261201_s5_c_r9/waits.json)。

| 当前绑定 local/global | 上一 Complete → 新 Claim 全局槽 | 等待起点 post / 阻挡者 | 等待 interval / 业务秒 | 重评 / 后续强制 Continue OPEN | Carrier attempts |
|---|---|---|---:|---:|---:|
| r0 11/91，claim token 4 | 496 → 497 | 3635 / r2 | 17871 / 148.925 | 1490 / 1489 | 始终 1923 |
| r2 34/9，claim token 5 | 571 → 572 | 4507 / r0 | 16999 / 141.658 | 1417 / 1416 | 始终 2871 |

r0 起步平面位置为 (0.775893, −1.843047) m，r2 为 (2.249884, −1.703457) m。持续等待期间两台 Carrier 的实测线、角速率均为零。r0/r2 的 AGV 最大线速分别为 3.77×10⁻⁵ / 4.68×10⁻⁵ m/s，最大角速为 8.78×10⁻⁵ / 6.13×10⁻⁵ rad/s，最大单关节 |dq| 为 3.22×10⁻⁴ / 3.05×10⁻⁴ rad/s，最大基座位移为 3.95×10⁻⁷ / 2.67×10⁻⁷ m。运行守卫在重评时检查上一运输已提交完毕、相机关、session 的 pending 和 command 为空，并校验近静止反馈。等待期间各自 capture ID、绑定及 Carrier 次数保持，无 Release、无 failed-pair。末次实测到 post 21506。重评没有产生新路线或恢复发车。首运等待以及从等待恢复发车两个分支，本轮均无自然 Native 样本。

两台重叠等待 141.658 s，团队时间惩罚按实际 D12 每槽一次。r1 在此期间仍有 3704 个 ROUTE interval，并继续取样、交付。最后 562 槽（56.2 s）三台均无分配决策。最后 OPEN 中，9 项已完成、2 项被绑定、39 项未领取；r1 的 23 个基础候选全被 Station mask 阻挡。仅由 r0 阻挡的 local 有 0、3、15、21、27、32、36、40；仅由 r2 阻挡的有 1、2、12；另 12 个同时受两台阻挡。最后这一状态下 r1 没有可执行的普通替代 Claim，另外两台只能 Continue。几何上是否存在可安全离站的次序、保守包络是否排除了真实可行的移动，仍需同状态反事实证据。现有进展判定中，针对刚性阻挡的首次运输检查要求所有相关等待均为 WAIT_FIRST_ROUTE；本次处于后继等待。运行在 H 前正常到达 U8 的作业终点。

## E　逐更新学习结果

K 内使用同一 `bounded-happo-before-update-i` 行为版本。逐一核对全部 1792 条 Collector 槽、对应物理 chunk 摘要、K archive 的 mask/raw/logprob、奖励、Critic value 与 Authority receipt。表内 DVM 数等于实际消费 Actor 样本数。多选/单选按有效行可领取任务数划分，NO-CLAIM 另计。padding 的 7 台从未产生有效样本。

| U | 完整 D12 | Actual / padding 行 | DVM / 多选 / 单选 | Actor r0/r1/r2 | 主动 NO-CLAIM | 强制 Continue / 空闲 | Station / 路线拒绝 | Claim / Complete | 团队奖励 | Critic 采集 / 消费 |
|---|---|---|---|---|---|---|---|---|---|---|
| U2 | 256 | 768 / 1792 | 8 / 8 / 0 | 3/4/1 | 0 | 760 / 0 | 2 / 1 | 5 / 2 | 1.8976 | 256 / 256 |
| U3 | 256 | 768 / 1792 | 3 / 3 / 0 | 0/2/1 | 0 | 765 / 0 | 0 / 0 | 3 / 3 | 2.8976 | 256 / 256 |
| U4 | 256 | 768 / 1792 | 3 / 3 / 0 | 0/3/0 | 2 | 765 / 0 | 0 / 0 | 1 / 1 | 0.8976 | 256 / 256 |
| U5 | 256 | 768 / 1792 | 1 / 1 / 0 | 0/1/0 | 0 | 767 / 0 | 0 / 0 | 1 / 1 | 0.8976 | 256 / 256 |
| U6 | 256 | 768 / 1792 | 2 / 0 / 2 | 0/2/0 | 1 | 716 / 50 | 0 / 0 | 1 / 2 | 1.8976 | 256 / 256 |
| U7 | 256 | 768 / 1792 | 0 / 0 / 0 | 0/0/0 | 0 | 512 / 256 | 0 / 0 | 0 / 0 | -0.1024 | 256 / 256 |
| U8 | 256 | 768 / 1792 | 0 / 0 / 0 | 0/0/0 | 0 | 512 / 256 | 0 / 0 | 0 / 0 | -0.1024 | 256 / 256 |

| U | S10 | Actor step Δ r0/r1/r2 | Critic step Δ | LR | Critic loss | 估计优势区间 | 估计 return 区间 | manifest 前 12 位 |
|---|---|---|---|---|---|---|---|---|
| U2 | 通过 | 1/1/1 | 1 | 0.0004583333 | 10.9544 | -0.002 至 2.021 | -1.431 至 0.587 | 16ecfcad82df |
| U3 | 通过 | 0/1/1 | 1 | 0.0004375000 | 1.7734 | -0.070 至 2.888 | -0.832 至 2.072 | 70c6b1f57352 |
| U4 | 通过 | 0/1/0 | 1 | 0.0004166667 | 0.1388 | -0.263 至 0.775 | 0.757 至 1.756 | 5835479c0871 |
| U5 | 通过 | 0/1/0 | 1 | 0.0003958333 | 0.2401 | -0.457 至 0.547 | 2.045 至 3.043 | 8290a3ec95bf |
| U6 | 通过 | 0/1/0 | 1 | 0.0003750000 | 0.0676 | -0.161 至 1.070 | 2.745 至 4.018 | c15ee4cf3651 |
| U7 | 通过 | 0/0/0 | 1 | 0.0003541667 | 0.1143 | -0.773 至 -0.003 | 2.250 至 3.020 | c2fc6c1d9f39 |
| U8 | 通过 | 0/0/0 | 1 | 0.0003333333 | 0.0570 | -0.631 至 -0.003 | 1.762 至 2.390 | 6124e5f38a2c |

| U | Actor loss r0/r1/r2 | 实际 Actor 执行顺序（含按合同跳过的模块） | ValueNorm running_mean / running_mean_sq / debiasing_term |
|---|---|---|---|
| U2 | -0.02722 / -0.07164 / -2.09548 | 9、7、5、0、8、3、4、6、2、1 | 0.0000154 / 0.0000276 / 0.0000200 |
| U3 | — / -0.01700 / -1.92579 | 7、0、1、4、2、8、9、6、3、5 | 0.0000207 / 0.0000394 / 0.0000300 |
| U4 | — / -0.01386 / — | 3、2、1、7、0、9、5、8、6、4 | 0.0000334 / 0.0000570 / 0.0000400 |
| U5 | — / 0.44573 / — | 2、4、9、3、7、6、1、5、0、8 | 0.0000581 / 0.0001194 / 0.0000500 |
| U6 | — / -0.00692 / — | 8、4、0、3、6、9、1、5、7、2 | 0.0000911 / 0.0002292 / 0.0000600 |
| U7 | — / — / — | 0、3、6、4、1、8、7、5、9、2 | 0.0001173 / 0.0002982 / 0.0000700 |
| U8 | — / — / — | 6、9、4、7、5、3、2、0、1、8 | 0.0001379 / 0.0003411 / 0.0000800 |

U1 Adam 与 ValueNorm 由正式入口完整加载，已保存 LR 0.0004791666667，U2 顺序种子 20261131。各代每个有状态 Adam 参数的 step 增量均与 S10 对齐，跳过参数的一阶、二阶矩逐张量相等；LR 从全局 update 按 24 步总 schedule 推进。U2 的 Actor r0/r1/r2 实测权重差 L2 为 0.42120 / 0.40762 / 0.43524，Critic 为 0.59027。U7/U8 所有 Actor 权重差精确为 0，Critic 分别为 0.24511 / 0.22191。ValueNorm 的 EMA 持续累积。七代各 26 项 artifact 逐项 SHA 通过，父 U1 的原 manifest 及 26 项在运行后重新核对通过。[逐参数 Adam 核对](../../../../../../../../logs/scan_assignment/20261201_s5_c_r9/adam.json) · [逐代明细 CSV](../../../../../../../../logs/scan_assignment/20261201_s5_c_r9/per_update.csv) · [生产更新事务及完整 manifest SHA](../../../../../../../../logs/scan_assignment/s5_c_r9_u1_resume_m3n50_u8/attempt_01/training_updates.jsonl)。

## F　真实奖励与长期信用

所有完成均由相同 capture ID 串起 binding、运输及定位、实际新帧、OFF、Authority 结算和 scan delivery。每次保存 480×640 同帧深度与 RGBA 身份摘要，9 次有效点数为 250414–307200；逐 binding 的像素、深度、点云 SHA、相机参数与 receipt 留在学习证据内。每次完成槽的团队奖励均为 +0.9996，其他槽为 −0.0004。下表延迟取 Claim source 到实际完成 D12 末端，以 120 Hz 换算。

| 机器人 | local / global | Claim 槽（K） | Complete 槽（K） | 执行 s | 原 Claim 同 K 完成信用 |
|---|---|---|---|---|---|
| r2 | 5 / 112 | 257（2） | 571（3） | 31.51 | 跨 K |
| r0 | 41 / 138 | 258（2） | 496（2） | 23.90 | 是 |
| r1 | 18 / 62 | 259（2） | 409（2） | 15.10 | 是 |
| r1 | 9 / 71 | 410（2） | 599（3） | 19.00 | 跨 K |
| r0 | 11 / 91 | 497（2） | 仍绑定 | — | 未完成 |
| r2 | 34 / 9 | 572（3） | 仍绑定 | — | 未完成 |
| r1 | 13 / 69 | 600（3） | 728（3） | 12.90 | 是 |
| r1 | 39 / 126 | 729（3） | 914（4） | 18.60 | 跨 K |
| r1 | 10 / 47 | 917（4） | 1108（5） | 19.20 | 跨 K |
| r1 | 42 / 94 | 1109（5） | 1294（6） | 18.60 | 跨 K |
| r1 | 6 / 93 | 1296（6） | 1486（6） | 19.10 | 是 |

11 个领取动作均在原 K 作为有效 Actor 样本优化。9 个完成奖励均进入所在完整 K 的 Critic/GAE/S10，其中 4 个完成与原领取同 K，5 个跨 K。r2 在槽 257 领取，槽 571 的完成奖励由 U3 消费；已发布的 U2 没有回填。相反，r1 在 259 领取并在 409 完成，U2 同时包含领取样本和该团队奖励。所有 K 边界使用非终止 NEXT_CURRENT bootstrap。

E 表中的优势和 return 是**离线估计**。使用冻结的 γ=0.999、λ=1、归一化前后状态、各槽直接记录的 Critic 输出及奖励；由单次 ValueNorm 更新的一阶矩反推末端 bootstrap，再逆推每槽 return。各 K 重算二阶矩最大绝对残差 3.24×10⁻⁶。例：槽 259 估计 return 0.44925、advantage 1.88273；跨窗槽 257 为 0.44755、1.89200。两例所见的 U2 团队奖励来自同窗内已交付的任务。实际优化事务、输出和参数变化可直接验证，逐槽 GAE 张量没有直接导出。单个 Claim 对团队奖励的独立因果贡献无法从此窗识别。

## G　实际策略行为

| 机器人 | 有效 Actor 样本 | Claim（共享 / 专属） | Complete | ROUTE / ARM / DEPARTING 阶段业务秒 |
|---|---:|---:|---:|---|
| r0 | 3 | 2（2 / 0） | 1 | 16.02 / 6.88 / 6.28 |
| r1 | 12 | 7（7 / 0） | 7 | 46.27 / 41.83 / 33.39 |
| r2 | 2 | 2（1 / 1） | 1 | 23.92 / 6.58 / 6.04 |

共享按全池静态许可的机器人数量定义。r2、r0 的首运路线长 7.34、4.44 m；r1 的七条为 0.08–2.26 m。阶段秒数来自 interval 的 phase，ARM 包含定位相关执行，未单独计出纯 IK 时间。r1 在 post 7898、7910 的三个可选任务面前主动等待两次，再于 7922 选择 local10；在 post 12458 的唯一可选任务面前仍主动等待，下一 OPEN 选 local6。这三行参与 Actor 更新。Station 全阻与绑定等待行的 DVM 均为假。

17 个决策中 15 个能在多个任务间选择，2 个只能在一个任务与 NO-CLAIM 间选择。U6 之后自由度降至零。仅有一次路线拒绝，下一 OPEN 即改选，缺少重复拒绝损害样本质量的证据。Lightweight 有原始动作概率、合法集合和部分问题字段，但没有可直接逐代重放的完整同一高维 Actor observation。本轮不据异态概率、单次回报、loss 或权重变化推断任务偏好改善。策略优劣、泛化和收敛仍待同条件冻结策略、多实例和多 seed 比较。

## H　墙钟、吞吐与资源

| U | 采集 s | S10 与优化 s | checkpoint s |
|---|---|---|---|
| U2 | 1957.22 | 19.31 | 2.92 |
| U3 | 3237.01 | 17.41 | 2.87 |
| U4 | 3648.87 | 27.07 | 4.82 |
| U5 | 3947.08 | 26.51 | 4.55 |
| U6 | 3462.87 | 26.61 | 4.58 |
| U7 | 3885.63 | 23.40 | 4.30 |
| U8 | 3599.84 | 23.00 | 4.29 |

owned wall **24013.468 s**。父监督起点至首个 rollout 约 27.64 s，其中 App 构造 7.308 s，生产 resume_load 1.180 s。总采集 23738.52 s（98.86%），S10/优化 163.32 s，checkpoint phase 28.33 s。各块 archive 中 D12 elapsed 合计 23633.92 s，包含真实物理和边界服务。training_end 到监督退出约 52.1 s，其中末次 result 写入单独用时 17.25 s。52.1 s 是整个关闭阶段的近似耗时。

每 owned 小时收集 **268.65 D12**、2.55 个有效 Actor 样本、2.25 个多任务 Actor 样本、1.35 次 Complete；Critic 采集/实际消费均为 268.65 槽/h。原生采集及执行中的低决策密度共同限制 Actor 吞吐。首三次 OPEN 的 route arbitration 各耗 5.800、2.222、1.199 s；有提案的准入合计 9.222 s，四条完整 preview 参考编译合计 8.987 s。9 次发车可加总的候选 envelope 构建和逐 peer 比较合计 0.192 s。launch 的完整重编、2907 次等待重评及整个 OPEN 的独立 wall 均未全量导出，因此无法精确分摊 Native 物理、路线重评与 launch 重编的 wall。等待的业务秒见 D。

W8 覆盖原 app.update 返回后的当前边界交接，在 callback/source/owner 交接等待期间也受当时实际活动的 Camera/OFF 等更早 deadline 约束。主线程获得暂停边界后，open_bounded_d12 中 _begin_block 采样及做 proposal preview，_dispatch_waiting 重编和检查实际发车，再由 gate.permit 放行。W8 的起止与完整 OPEN 不同。全程没有 W8 或 Camera/OFF 首错，逐边界最小 W8 余量未知。全程已计时的 proposal 编译远小于总采集时间，单次第一 OPEN 的秒级影响则实际可见。

30 s 间隔采样的进程树 RSS 高点 7.68 GiB，Native 自报 peak working set 7.64 GiB；整卡 VRAM 采样高点 4283 MiB，缺单进程独占值。attempt 逻辑文件大小 3,277,994,976 B，checkpoint 树 2,790,143,150 B，每代目录约 398.59 MB，压缩 Lightweight 物理流水 28,700,530 B。全 attempt 还包括逐槽 archive、关闭结果及其他原生输出。[资源采样](../../../../../../../../logs/scan_assignment/20261201_s5_c_r9/resources.csv) · [吞吐与字节统计](../../../../../../../../logs/scan_assignment/20261201_s5_c_r9/metrics.json)。

## I　停止与恢复起点

末槽 2048、episode block 1792、最后业务 post 21506。物理前缀已 seal，1793 次写入，末 SHA `326cd8125e0f07bd45e2a4e4adc0d88039052e61072a50fdd1edd50d9b3dad0a`。无 first_failure，fsync 完成 1792 槽、7 更新、33 事件，无导出错误。U8 manifest SHA **`6124e5f38a2c5e775e8e3c5ebc5048d03d2d8406b61299df78c8ebe42223520d`**，completed=8，next_update=9，schedule=24。当前应保留的优化恢复起点为 U8。R5 和 R7 的未消费历史前缀各自独立。

本次 1 个新 Episode，0 个业务终止；恢复时只承接父代一次 optimization_restart/interrupted，generated_reward=0、generated_terminal=false。U8 时 Episode 活跃，两个请求仍绑定，未生成虚假终止或 ACK。计数从 257 到 2048 的七个整窗均已消费。时间线 stop 已返回且收到 STOPPED，source shutdown 已返回，entry_trace 记录 app_close_call_begin。未记录 App.close 返回，封存物理标签 **STOP_UNCONFIRMED**。监督记录一次 App 命令、exit_code=0、forced=false、remaining=[]。训练成功、进程退出和物理关闭证据分别由各自收据支持。[监督结果](../../../../../../../../logs/scan_assignment/s5_c_r9_u1_resume_m3n50_u8/attempt_01/owner.json) · [训练进度](../../../../../../../../logs/scan_assignment/s5_c_r9_u1_resume_m3n50_u8/attempt_01/training_progress.json) · [物理封存](../../../../../../../../logs/scan_assignment/s5_c_r9_u1_resume_m3n50_u8/attempt_01/episode_000/probe_result.json) · [关闭时间线](../../../../../../../../logs/scan_assignment/s5_c_r9_u1_resume_m3n50_u8/attempt_01/episode_000/entry_trace.jsonl)。

## J　研究判断及最小后续

1. **R8 Native 接入成立。** 真实 Actor、预览、Authority、launch、反馈到 Collector 均有同一运行内证据。
2. **R7 已知提案在实际准入点得到处理。** 原组合自然重现、在 Claim 前拆开、后续实际越过原冲突时刻；其并发执行的安全性和其他组合的连续扫掠安全性仍未经证明。
3. **实际 launch 正确处理了参考变化。** r2 的实际 SHA 有新的全队检查，随后沿对应路线完成运输。
4. **U2–U8 已完成。** 新增 1792 槽；17 个 Actor 样本集中在前五个 K，后两个 K 仅更新 Critic。
5. **优化连续性成立。** 逐代 Adam step、跳过时的矩、LR、ValueNorm、Actor 顺序和真实权重差均已核对。
6. **未发生重复 Actor 路线拒绝。** 样本稀疏的主要实际原因是绑定互阻和 r1 的全部 Station 候选消失。
7. **未触发 W8。** 可测的 preview 成本主要来自编译；现有数据无法独立计量每次后继等待重评的全成本。
8. **存在已观察到的执行进展缺口。** r0 与 r2 互相封住后继起点，r1 耗尽正常可执行选择。静止保持有效，但直到作业结束都没有解锁。永久不可行性、主动腾位的必要性尚未证明。
9. **当前数据不足以支持修改 HAPPO、GAE、K 或奖励。** 恢复及学习事务成立，后段缺少可选动作是执行与分配接口上的实际限制。
10. **建议先离线复查这两个后继交接。** 以 post 3635、4507 和最后 OPEN 的实测状态重建两台 peer 占位与 r1 的 23 个 mask 证据，检验是否有符合现行守卫的正常离站次序，再决定是否需要调整后继准入或腾位能力。保留 U8 供后续正式恢复。本轮在独立审阅前停止。

复核入口为 [恢复收据](../../../../../../../../logs/scan_assignment/s5_c_r9_u1_resume_m3n50_u8/attempt_01/resume_load.json)、[实际源与配置指纹](../../../../../../../../logs/scan_assignment/s5_c_r9_u1_resume_m3n50_u8/attempt_01/pilot.json)、[训练事件](../../../../../../../../logs/scan_assignment/s5_c_r9_u1_resume_m3n50_u8/attempt_01/training_events.jsonl)、[全段物理分块](../../../../../../../../logs/scan_assignment/s5_c_r9_u1_resume_m3n50_u8/attempt_01/episode_000/experiment) 和 [本次离线统计脚本](../../../../../../../../logs/scan_assignment/20261201_s5_c_r9/repro)。本轮只执行一次 Native attempt；生产及 Git 写操作均为零。
