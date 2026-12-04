# Observation vNext 开发总进度

## A　任务与授权

2026-12-03。基线 main@9231644686222f493e4e06a2cf90cdf18471ac33。启动时生产源码干净，已有研究文档、归档和两份导航的工作区改动。用户已确认[研究设计 v1.0](LIFECYCLE_MRTA_OBSERVATION_VNEXT_RESEARCH_DESIGN.md)关闭、[实施规划](LIFECYCLE_MRTA_OBSERVATION_VNEXT_IMPLEMENTATION_PLAN.md)审阅通过。授权连续实施 WP1–WP4、CPU、Native 及功能性 fresh 学习。U8 保留暂停。正式长训练、多 seed、系统消融和 Git 写操作留待人工决定。

## B　工作包

| 包 | 验证结论 | 主要证据与覆盖边界 |
|---|---|---|
| WP1 | CPU、代表性 Native 作业闭环已验证 | 交付原子地释放 owner 并登记收臂义务，实测 Ready 后重新接单，最后 C 后继续至真正成功。无主收臂同伴引起具体 Station 拒绝有 CPU 覆盖。[WP1](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP1_IMPLEMENTATION_REPORT.md) |
| WP2 | CPU、Native 同拍及实测配对已验证 | 133 条历史合法边定标，4 次 M3/N4 Claim 与实际 Ready 对照，标准 M3/N50 中出现连续 WAIT。完整误差分布仍待研究。[WP2](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP2_IMPLEMENTATION_REPORT.md) |
| WP3 | CPU、Native 模型与学习消费已验证 | 16,951 维 Actor、19,941 维 Critic，末态 bootstrap、模型/优化器和新 checkpoint 已实证。[WP3](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP3_IMPLEMENTATION_REPORT.md) |
| WP4 | 标准规模 fresh 与独立短 H 恢复学习闭环已验证 | 三个真实 K256 完成 reviewed 更新。末次真实分配包含两次仲裁落选，仍按原提案与 logprob 学习。[WP4](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP4_NATIVE_AND_LEARNING_VALIDATION_REPORT.md) |
| WP5 | 持续业务、关闭修复与专项复验完成，待审阅 | 同一正式规模 Episode 的三个截面已齐。停止意图后的 60 秒耗尽，监督器强制退出 124。原规模 CPU 封存通过，独立 M3/N50 短回合在原预算内观察到 STOPPED、三路相机释放及监督自然退出 0。[WP5 报告](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP5_M3N50_SUSTAINED_NATIVE_VALIDATION_REPORT.md) |

## C　当前工作与停止点

WP1–WP4 已获报告级审阅通过，WP5 主回合的三个截面均已完成。基线 main@92316446，保留上轮未提交的源码、配置、测试与文档。R16 与 WP5 的 draw 1、104 个许可 Pair、任务和执行身份、5 项资产与初始三机物理状态均核对一致。25.6 s、180 s、500 s 分别交付 2/18/21 项，各有 4/21/23 次 Claim、1/18/21 次实测 Ready。全部 5,000 槽均经正式投影。#943 捕获 r0 无主收臂时同伴 8 个候选仅被其实际占位排除。r0、r2 的两个真实路线等待一直延续至 H，r1 最后有 14 个基础候选、零合法目标。正式学习待单独决定。

业务结束后的 Lightweight 关闭故障已定位并修复。原回合在监督器 60 s 边界退出 124、无残留。原规模 CPU 重演将 406,219,631 B probe 压到 1,106,567 B，完整链、最新 OPEN、结算和旧代 ACK 均读回。独立 M3/N50 短 H=120 复验真实截断，观察到 STOPPED、三路相机与源释放、App.close 调用及监督自然退出 0。Python App.close 返回无独立记录。工程收口建议待 GPT 与用户审阅，当前工作已停止。

## D　自主决定

WP5 已在 post 60002 完成 5,000 个 D12、21 项扫描和 21 次实测 Ready，末拍保留两台等待中的绑定。完整 Journal、奖励 ledger 与零物理推进的 ACK 一致。业务结束后，原 Lightweight 封存输出重复两份 5,000 行业务历史，probe 文件达到 406,219,631 B。监督器在 60 秒关闭边界强制回收，exit=124、remaining=[]，原运行缺少 Simulation/App 正常关闭证据。修复共用 Lightweight 末端导出，核查下游契约后，采用原规模 CPU 封存与独立短 Native 真实终止复验。原始业务和关闭记录分开保留。

使用具有原 Force Drive、Carrier 和逐 Pair departure 端点的 M3/N4 作为代表性 Native，M2/N4 保留 CPU 回归。Actor/Critic 使用七类阶段，长度及间隙参考 4 m、时间参考 30 s。标准 H=60000；H=3060 仅用于在 K256 中经过真实末拍、验证旧代 Critic 与跨域恢复，使用独立 checkpoint lineage。正式团队奖励、学习超参、容量、原控制与仲裁顺序沿用。

## E　实验及证据

已完成复验前核查。独立 H=120 配置只缩短 Horizon，M3/N50 实例、5 项资产、前缀、监督器和 60 秒关闭条件与主回合相同。87 项复验直接输入中，共用生产源码相对主回合仅记录器与 Runtime 摘要两处改变，分别由 9bf5da3b→ffb67396、214418f8→fb0dd183。短 Native 使用独立目录，专验 TIME_LIMIT/ACK、停机及进程退出。

| 运行 | 实际结果 | 本机证据 |
|---|---|---|
| M3/N4 代表性 | 4 项全部交付并收臂。最后 C 在 post 4118，Ready 在 4776，成功 ACK 在 4778，尾段 55 个 D12。共 398 槽、团队奖励 3.8408。 | [完整周期](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cycle_m3n4/attempt_01/cycle_review.json) |
| 标准 H，fresh U1 | K256；3 个决策窗、Actor 1/2/2，全 forced 253 槽、Critic 256，真实交付 3 项、奖励 2.8976。 | [U1 独立复核](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_m3n50_fresh/attempt_01/learning_review.json) |
| 短 H，fresh U1 | 旧 #255 TIME_LIMIT，新 #256 首槽；Actor 2/3/3（含一次自愿 NO_CLAIM），全 forced 252 槽、Critic 256，交付 3 项、奖励 2.8976。 | [跨回合 U1](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cross_episode/attempt_01/learning_review.json) |
| 短 H，恢复 U2 | 旧 #511 TIME_LIMIT，新 #512 首槽；Actor 2/2/3（含两个落选），全 forced 253 槽、Critic 256，交付 1 项、奖励 0.8976。父子清单、Adam、ValueNorm、RNG 已复核。 | [恢复 U2](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cross_episode_resume/attempt_01/learning_review.json) · [checkpoint](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_cross_episode_resume/attempt_01/checkpoints/checkpoint_2) |
| WP5 标准 H 非学习 | 5,000 个 D12，持续 500 s。23 Claim、21 C/Ready、26 个有效行、23 个决策窗、奖励 19.0，AUC 0.334132，TIME_LIMIT/ACK。原关闭 exit 124。 | [主回合及 R16 截面](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/sustained_attempt01.json) · [时间特征](../../../../../../../../logs/scan_assignment/20261203_observation_vnext_wp5_m3n50/attempt_01/part_e_final.json) |
| WP5 关闭专项 | 40 项 CPU 测试与 17 个子例通过。原 5,000 槽真实数据重演并写读。独立短 H=120 的 10 个 D12 结算，post 122 真实 TIME_LIMIT，ACK 物理增量 0。监督 exit 0、无残留。 | [原规模封存重演](../../../../../../../../logs/scan_assignment/20261204_observation_vnext_wp5_closeout_retest/closeout_replay.json) · [独立短回合](../../../../../../../../logs/scan_assignment/20261204_observation_vnext_wp5_closeout_retest/native_closeout_review.json) |

## F　阻碍与证据边界

WP1–WP4 功能验证已完成。WP5 在 500 s 取得 42% 覆盖率，长期学习效果待评估。WP5 准备时重查 WP4 标准 H：#202 的四个候选 Station 均仅因正在收臂的 r1 实际几何被排除，以 WP5 报告的新增历史证据补充原结论。WP4 的监督退出已经验证，Python App.close 返回缺少独立记录。旧 I3-T15 的阶段断言与本轮前的基线已不一致，WP1 报告保留原结果。

## G　审阅与恢复入口

先看 [WP4 运行及权重明细](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP4_NATIVE_AND_LEARNING_VALIDATION_REPORT.md)，按需回到上表中的 WP1–WP3 及本机封存数据。标准 H 和短 H 均有独立新版 checkpoint。仓库基线、原任务交接和索引见 [TASK_PROGRESS](../../TASK_PROGRESS.md) 与 [REPORT_INDEX](../../REPORT_INDEX.md)。收口时 HEAD 仍为 main@92316446，暂存区为空，git diff --check 通过，四份 WP 报告、总进度及两份导航的本地文件链接均可解析。该记录为 WP1–WP4 收口检查。WP5 的三截面、停滞原因、关闭故障与修复后的分层验证见[正式规模主报告](LIFECYCLE_MRTA_OBSERVATION_VNEXT_WP5_M3N50_SUSTAINED_NATIVE_VALIDATION_REPORT.md)。原 500 秒业务回合与修复后的短回合各自独立。里程碑提交及正式训练待人工决定。
