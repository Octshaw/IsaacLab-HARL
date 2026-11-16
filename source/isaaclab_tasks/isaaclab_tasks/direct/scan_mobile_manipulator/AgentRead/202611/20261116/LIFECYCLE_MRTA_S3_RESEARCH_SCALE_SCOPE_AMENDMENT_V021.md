# Lifecycle-aware Dynamic MRTA — RA-L Paper 1
# S3研究规模范围补充 v0.2.1

日期：2026-11-16，Asia/Shanghai（本机执行日期）。

**RESEARCH_SCALE_SCOPE_AMENDMENT_V0.2.1**

本补充将第一篇论文的正式研究起始规模明确为 **E1/M3/N50**，并与[S3 Training & Evaluation Protocol v0.2](LIFECYCLE_MRTA_S3_TRAINING_AND_EVALUATION_PROTOCOL_V02.md)联合构成后续S3-C实施设计依据。它补充研究范围，不替代原九项训练/评估语义，不是新的研究方法或实施授权。本文件先保存，再进行本轮详细M3/N50源码适配审计。

## 1. 三层规模与证据范围

| 层次 | 配置 | 用途与边界 |
|---|---|---|
| 最小工程集成 | E1/M2/N4 | A+B+C、S1/S2验证CR12真实执行、Lifecycle/Resolver、canonical collector、一次HAPPO更新与冻结部署等最小接口；不是论文主要正式实验规模 |
| 正式研究起始 | E1/M3/N50 | 后续正式连续训练与论文实验首先需要支持3台CR12、50个给定扫描视点任务；E1仅表示本次初始单仿真环境目标，不限制未来并行环境 |
| 后续固定规模扩展 | 增加M和N，具体组合待研究者决定 | 检验不同固定规模的方法表现；不在本轮指定更大实验矩阵、seed数量或Horizon |

每个固定M/N允许独立构建Observation/Action schema、训练与评估对应HAPPO checkpoint。不同模型应绑定各自M/N、任务/机器人顺序及schema身份；旧M2/N4的145D Actor、143D Critic、5动作只是该配置，不直接推广或改名为新模型。

不要求单checkpoint支持任意M/N，不声明跨规模零样本泛化；不因规模变化更换Transformer、Set Transformer、GNN或variable-cardinality网络。M3/N50具体维度由实际schema源码审计确定，不将此前结构外推数字作为本协议结论。

## 2. 研究内容与排除范围

研究内容为动态多机器人任务分配、多周期Lifecycle、Proposal与Effective Assignment分离、Claim/Continue/Complete/Release/Reassign、真实执行失败后的动态重分配、Lifecycle-aware observation/mask、执行一致的HAPPO学习，以及路径成本、完成效率和有效负载均衡。

任务为外部给定的扫描视点。本篇不研究视点生成、NBV、信息增益或重建质量优化。若缺少可执行的N50任务位姿/场景输入，应如实记录数据缺口，后续准备既定任务数据；本轮不生成50个视点或新增View Planning方法。

Paper 1假设机器人自身始终可用，不研究机器人故障/失联/恢复。执行中busy不是故障；任务执行pair失败是不同概念。默认failed-pair在本Episode内禁用，新Episode清除；单pair失败不代表task永久失败，不主动穷尽机器人尝试来证明不可恢复。允许恢复的证据条件及不可恢复谓词仍按v0.2开放决定处理。

## 3. 完整原生执行与九项协议继承

所有正式训练Episode仍使用完整CR12 native Isaac Sim物理执行：真实articulation/PhysX、base/arm控制与反馈、原Authority/Resolver/Claim/Binding、必要task Camera/RGBA、实际Complete及Reward。CPU/synthetic可以支持接口、数学和受控验证，不替代正式采样环境。

原九项协议全部继续适用：

1. Episode成功及有证据的不可恢复真终止；episode级failed-pair与其他机器人重分配。
2. 人工Horizon预算与合法截断，不能把未完成makespan填为H。
3. timeout使用reset前实际末状态bootstrap，GAE不跨Episode，rollout末端保留实际next value。
4. 固定K个完整业务D12；Episode可跨rollout、rollout可跨Episode；活动任务跨更新继续，不为切batch强制Release。
5. 所有完整D12参加Critic，只有真实DVM参加Actor；主动NO_CLAIM保留，零DVM不造样本或设最低样本数。
6. Reward v1保持`ΔN_complete − 0.004 × Δτ_seconds`；有效负载均衡作为评估指标。
7. 连续多Episode优化与严格边界/优化状态两类checkpoint；保存不reset活动Episode，中断恢复新Episode并记录discontinuity。
8. 冻结主评估deterministic=True、辅助随机评估单列；完成率/完整makespan/共同Horizon AUC、公平baseline及Episode级统计。
9. 正式训练headless、保留必要任务相机、默认无视频；复用原执行链，云预算依据未来实测。

M3/N50的K、H、训练超参数、实例/seed数量、后续更大M/N、负载统计和失败AUC尾规则等仍待研究者决定。不能将M2/N4的1715个D12预算沿用为新规模定案，也不能按旧Demo墙钟线性推导吞吐或指定云加速倍数。

## 4. 对审计与实施设计的影响

专项审计应分开记录`IMPLEMENTATION_SCOPE`和`EVIDENCE_SCOPE`：通用event模块可参数化不代表CR12 native已支持；当前native只验证M2/N4也不意味着所有通用模块只能支持M2/N4。分别检查任务数据、三机器人场景/资源、schema/动作、Authority/Resolver、collector/HAPPO、checkpoint及评估归约。

原S3训练语义缺口与规模适配应合并设计。优先复用Generic Event MRTA、原HARL/reviewed HAPPO、Phase B优化checkpoint与CR12控制器/Camera；不重建Authority，不重写HARL，不重新设计底层控制器。先明确固定规模配置、数据与identity接口，使后续连续训练驱动面向M3/N50及更大固定规模，避免继续围绕四任务Demo增加一次性实现。

规模要求是研究目标，不自动构成新的训练准入门控。发现风险不授权增加最低DVM、最长NO_CLAIM等待次数、额外超时停止、逐pair穷尽、强制回零、Camera成功阈值或Reward惩罚。确需新约束时须说明证据和影响，等待研究者批准；本轮没有新增硬约束。

## 5. 历史保留与本轮边界

原v0.2、[原实现差异审计](LIFECYCLE_MRTA_S3_PROTOCOL_V02_IMPLEMENTATION_GAP_AUDIT.md)、S1/S2及Phase B历史报告不覆盖。原协议SHA256仍为`50fb15acb569e81a68bd17b5ed8e6f62b4cc198ca7ec723bbc6883d1235b81ac`，原批准状态与引用链保持。用户在本轮告知GPT独立审阅已完成；该告知不授权代码实施或运行。

本轮仅保存本补充、M3/N50专项审计（含S3-C建议）及最小导航；只读核查历史最终checkpoint成功证据并在新审计中补正，不回写旧结论。禁止生产代码/config/Observation/mask/Reward改动、新场景生成、仿真/训练/新checkpoint、headless实施、性能实验及Git写操作。交付后停止，等待GPT独立审查和用户后续授权。
