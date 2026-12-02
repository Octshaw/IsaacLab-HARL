# S5-C-R5 · 近零运输响应守卫、最小修正与 Native 学习复测

**同一条 459 包路线已在 Native 越过原 post 2807 并完成扫描。U1 消费了两笔真实完成奖励，完整 checkpoint 已发布。K2 在第 82 个完整 D12 后因 r0 Scanner 与工件分离未获确证而中止。** 分类为 `R5-NATIVE-YAW-FIX-VERIFIED / U1-CHECKPOINT-VALIDATED / K2-WORKPIECE-GEOMETRY-BLOCKED`。待 GPT 独立审阅。

## A. 原始阻断与守卫职责

2026-12-01，`main`，HEAD `9bed14bb3fcddf8e1031e6df8ac7307b55d8f993`，入场暂存区为空，保留先前未提交的 S5 工作树。已核查 AgentRead 规则、进展和索引、R4 报告与实际 pilot/封存块/Native 失败上下文，以及 S4 维护手册与 S3-C2-N5/N6。R4 独立审阅结论为 `S5-C-R4-GPT-REVIEW-SPATIAL-ALLOCATION-PASS-YAW-GAIN-BLOCKED-BEFORE-U1`。R4 的 233 个已收集槽、1 次 Complete 和零更新均保持历史原值。r0 的数据与 OFF 从未补记为第二次 Complete。[R4 报告](LIFECYCLE_MRTA_S5_C_R4_SPATIAL_CONFLICT_AWARE_NATIVE_ON_POLICY_LEARNING_RETEST_REPORT.md) · [N6 调查](../../202611/20261118/LIFECYCLE_MRTA_S3_C2_N6_AGV_YAW_GAIN_NECESSITY_AND_MINIMAL_FIX_REPORT.md)

R4 r2/local5（global 7）在 post 2348 开始第二次运输。复算输入为该时刻记录的原生 Carrier XYZW、实际 AGV 世界矩阵、冻结挂载 M0、该段 peer disks、draw 0 的 Station 与规划合同。生产编译器输出 **459** 包，字节 SHA-256 为 `5f4ea782e1aaef62cfe7519aba647b04f2f14062140d6859ab10525bcd4a704d`，与原始 route_begin 相同。post 2806 已提交并返回 index 458，post 2807 拒绝新反馈。当时 submitted/completed=459/458。

| 层次 | R4 实际值与核验 |
|---|---|
| 名义数学参考 | 当前 AGV 起点 yaw −1.5712631453278256 rad，固定目标 −1.571263133407286 rad。按生产最短角得到 **+1.19205396665×10⁻⁸ rad**。这是实际起点与目标的小差，不涉及跨 π 或取错上一任务 |
| Float32 指令 | 首四元数 XYZW 约 (0, −1.46260e−25, 0.707271874, −0.706941724)，末四元数 (−3.74427e−23, 0, 0.707271814, −0.706941664)。共 10 种四元数位型，模长从 0.99999996799 到 1.00000005228，相邻点积最小 0.9999999404。同一符号连续规则及归一化解码，实测起姿与首包位置/姿态差均为零 |
| 可表达转动 | 458 个相邻间隔按世界系相对 SO(3) 对数的 Z 分量测量。最小 −3.93569664e−11、最大 +2.80390641e−45 rad。解码首末包净偏航 **−3.93569664e−11 rad**。直接按名义命令判百分比，连原始包本身都无法满足 [0.9,1.1] |
| 实际反馈 | 同一 Carrier 从 post 2348 到 2807 的世界旋转向量 Z 分量 **−1.09527594e−47 rad**。旧 gain **−9.18814058e−40**。Carrier 平面位移 0.498046316 m。末拍 Carrier 实测六维速度、相邻两拍 Carrier FD 均为零 |
| 绝对保护 | 对解码终点，Carrier 完整位置误差 0 m、SO(3) 姿态误差 3.93570e−11 rad（两项原限均为 1e−6）。AGV 对 C_end·M0 的误差 2.39088e−6 m / 1.57237e−6 rad。相对起始挂载的变差 2.39088e−6 m / 1.57237e−6 rad。对固定 Station 的误差 2.40766e−6 m / 1.25902e−6 rad（原限 0.0005 m / 0.001 rad） |

从旧提交取出生产 reducer 后，先验证其文件字节 SHA 等于 R4 pilot 冻结值，再执行原 endpoint。唯一失败是 `carrier_yaw_gain`，与真实 `validate_slot_source → _response_metrics → endpoint_metrics` 产出的首错一致。该调用在最终消费行累加 source、相邻反馈、跟踪、endpoint 失败。Carrier 绝对完整姿态就在同一次 endpoint 中，AGV Station 位姿也实际执行。封存轨迹可复核两车体变换、Carrier 速度与 FD。Lightweight 没有保留全部原生 root/AGV 速度、驱动 getter 与身份对象，所以离线复算只向 endpoint 提供它读取的实测变换，未用构造值证明一次完整的原生 source 重放。完整调用的其他检查依据当时 Native 的唯一失败列表。

N5 曾因 AGV 约 1.5425e−8 rad 的分母得到 −1.23396 的增益，N6 经 55 项 CPU 验证将 AGV yaw gain 改为有符号诊断，保留实际姿态、传播与 Station 保护。当前源码仍如此，R4 的 AGV gain 14.14262 也仅作诊断。Carrier 直接接收运动目标，原增益对显著可表达转动承担相对响应保护。对小而仍可分辨的命令，即使偏差在 1e−6 rad 绝对限以内，错向或不动仍可能违反原相对精度。整项删除会损失这一职责。

有限核查中，两个 translation gain 使用**解码参考位移**的范数作分母，与 Carrier 原 yaw 判据采用名义角度有别。R4 Carrier/AGV 的平移增益分别约为 1 和 0.999996。general-station 严格零平移时 gain 未定义，重复目标本身不会制造分母。纯旋转伴随挂载杠杆、极短但仍可表达的平移可能有非零分母，届时仍有正向位移、相对增益、侧向与终点保护。本次没有平移误拒的实测反例，两项维持原合同。

## B. 最小生产修正与 CPU 证据

修改 `scripts/environments/_cr12_task_station_planar_contract.py::endpoint_metrics`。对允许平移不转向的通用 Station，从生产计划里的两端**已解码包**求出实际命令的有符号世界 Z 转角。仅在下列条件同时成立时，使用已有终点绝对检查承担该微转角的验收：

1. 名义 yaw 非零，而且名义和解码转角的绝对值都落入编译器既有单姿态表示误差界 `domain_rotation_error_bound_rad`。该界来自归一化四元数分量舍入，公式为 `4 asin(eq/(1−eq))`，`eq=2×2⁻²⁴`，约 4.76837e−7 rad。
2. 解码命令本身与名义转角之比落在原 [0.9,1.1] 之外。

此时记录角色 `ABSOLUTE_ENDPOINT_QUANTIZATION_LIMITED`、原有符号 gain 与 `decoded_target_yaw_rad`。严格零名义角保留既有未定义语义。近零但准确可表达的角度、显著正负转角仍执行原相对硬检查。原绝对误差、速度、时钟与反馈、绑定身份、包序列及几何守卫继续独立拒绝异常。单凭包字节不同亦不能断定存在有意义的偏航。这里没有增加门槛或改变参考包。Runtime 和独立数值 reviewer 使用同一生产 reducer。

原 459 包在修改前后的 SHA 一致，原始增益与姿态误差不变，新 reducer 的 endpoint 失败列表为空。生产测试分别以独立进程运行：

~~~powershell
& C:/isaacenvs/isaac45_harl/python.exe -B -m pytest -q --tb=short source/isaaclab_tasks/test/test_cr12_task_station_planar_contract.py
& C:/isaacenvs/isaac45_harl/python.exe -B -m pytest -q --tb=short source/isaaclab_tasks/test/test_cr12_layout_b_integration.py
~~~

结果 **17 项及 28 个子测试通过，另 4 项通过**。覆盖严格零、无法表达名义转角、可表达的 ±1e−8 rad、小转角反向、正常运输、显著转角未执行、实际完整姿态超限、平移异常、身份与时钟错配。第一次合并收集时，纯 CPU 测试自带的 torch 导入保护与另一文件冲突，改为独立进程。首次反向夹具的 0.01 rad 起点超出原发车允差，改为合法的 ±0.0005 rad，反向反馈仍被原硬增益拒绝。历史冻结断言没有调整。

## C. 正式 Native 学习复测

### 实验身份及原路线复验

E1，实际 M3/N50，容量 10/300，Actor/instance seed 20261130，fresh draw 0。固定 K256 × U8、LR schedule 24、每次 reviewed update 发布 checkpoint。120 Hz、D12=12、H=60000 业务区间/500 s，Lightweight headless，正式 Carrier/Force Drive 工作档，normal recovery=None。资源计划沿用 RESOURCE_ESTIMATES_ONLY，owned/cumulative 28800 s、playing 28680 s，两项父监督 hard deadline 均为 null。启动前空闲 RAM 14.92 GiB、磁盘 183.38 GiB、RTX 4060 Ti 空闲 6809/8188 MiB，无冲突 Kit 进程。与 R4 比较，训练配置及 5 项资产冻结一致。49 项直接输入仅 planar reducer 的 SHA 改变，R5 为 `78975e642ce683ae23a73bb8e18fbf544f3013fb9fb28e7cc0eb5b541b2b0d26`。

Pool `574557bdaefaff964f9c511863e037f7f268ac571fc9ef4767703b92283b5374`，taskset `8cb9ed4aed008fc388a7981627c3f4c9896a390a5bee2efbe65426809f9432d2`，execution graph `2f7a43a52709756de8423e578173df060c7c566339a16c1a047a595e0bcbd274`。50 项、114 条静态许可边、36 项共享。工作目录 `E:\Project\IsaacLab_HARL`。唯一正式启动命令如下。

~~~powershell
& C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 -u scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s5_c_r5_m3n50_u8/attempt_01 --config scripts/environments/configs/cr12_s5_surface_pool_v1/s5_c_u8.json
~~~

随机 Actor 再次为 r2 选择 local 5/global 7。post 2348 编译的全部 459 包与 R4 SHA 一致。**post 2807** 实际产生 `m2_route_complete`，endpoint passed=true、failures 为空。名义、解码和反馈转角依次为 +1.19205e−8、−3.93570e−11、−1.09528e−47 rad。实际记录 gain −9.18814e−40、角色 ABSOLUTE_ENDPOINT_QUANTIZATION_LIMITED。Carrier 完整终点误差 0 m/3.93570e−11 rad，AGV 固定 Station 误差 2.40766e−6 m/1.25902e−6 rad。r2 同拍启动机械臂定位，3513 Camera ON，3516 取得数据并确认 OFF，3518 Authority Complete。其他四条已完成运输仍通过原增益硬检查，实测值约 1.000025、1.000000、0.938829、1.000000。

### 空间分配与实际行为

首次真实 proposal 为 `[12,37,16]`，effective 为 `[12,-1,16]`。同任务争领为零，不同任务 Station 冲突一次。r1 第二个 OPEN 改选 local 9/global 43 后实际发车，post 3792 运输完成，3912 启动定位。下表列出全部真实 Actor 样本，local 索引与完整历史 mask 对应。

| D12 | 机 | Base/blocked/legal | 原动作与结果 | 原 logprob |
|---:|---|---|---|---:|
| 1 | r0 | 28/0/28 | 12，Claim | −3.356590 |
| 1 | r1 | 37/0/37 | 37，与 r0/12 互斥，保持无绑定 | −3.631018 |
| 1 | r2 | 49/0/49 | 16，Claim | −3.932609 |
| 2 | r1 | 35/19/16 | 9，重选后 Claim | −2.832231 |
| 139 | r2 | 46/28/18 | 主动 NO-CLAIM | −2.944907 |
| 140 | r2 | 46/28/18 | 5，Claim | −2.939334 |
| 235 | r0 | 26/4/22 | 20，Claim | −3.119779 |
| 294 | r2 | 44/27/17 | 26，Claim | −2.883697 |

4062 个已记录业务区间中，三台同时处于 ROUTE 阶段 779 拍，两台 1751 拍，至少两台运输共 21.083 s。三台持有任务 4038 拍。阶段计数包含路线内静止参考包。主动 NO-CLAIM 12 拍，forced spatial idle、WAIT_FIRST_ROUTE、独立腾位需求均为零。8 次逐任务阻挡者或依据组合变化，例如 post 3518 r1 的实际占位加入其已接纳 Station 的既有见证。未记录同一自由决策行的完整“受阻→重新可选”链。R3 在 U0 下的仲裁与重选证明机制已生效。原始 Lightweight 未逐行持久化完整 Actor 观测，本轮没有同观测/同 mask 的 U0–U1 概率对照。

### 学习、真实奖励与信用

| K/U | 完整 D12 | 实际行/padding | 真实 Actor（均多候选）/主动 NO-CLAIM/forced Continue | Claim/Complete | 净奖励 | Critic 收集/消费 | 优化与保存 |
|---|---:|---:|---|---|---:|---|---|
| K1/U1 | 256/256 | 768/1792 | 7/1/761 | 5/2 | +1.8976 | 256/256 | reviewed S10，已发布并验证完整优化 checkpoint |
| K2/U2 | 82/256 | 246/574 | 1/0/245 | 1/1 | +0.9672 | 82/0 | 尾段未消费，U2 未优化 |
| K3–K8/U3–U8 | 0 | 0 | 0 | 0 | — | 0/0 | 未运行 |

全局 Actor 样本 8/1014 个实际机器人行（0.789%）。U1 实际消费 r0/r1/r2 的 2/2/3 个样本，包括 r1 首次空间败方，各执行一个 Actor step。7 个 padding Actor 跳过，Critic 执行一步。Actor minibatch loss 为 −0.032514、−0.047611、−0.084385，Critic loss 3.882804。Actor/Critic LR 均为 0.000479166667。factor 链、非 DVM 单位因子及跳过保持校验成立。ValueNorm SHA 从 `15ec7bf0…5fd8b` 变为 `5b4e08dd…25b204`。按同 seed、原模型构造路径重新初始化后，与实际 checkpoint 权重逐张量比较，三个 Actor 的 L2 变化 0.589550/0.567637/0.597913，Critic 为 0.806052，另外七个 Actor 均为 0。原生逐样本梯度未持久化。

| 真实 binding（机/local/global） | Claim→Complete（D12，post） | 时延 | 奖励、Collector 与更新 |
|---|---|---:|---|
| r2/16/103，token 0 | 1→138，1→1658 | 13.808 s | 采集/OFF@1654，receipt@1658。+0.9996 和原 Claim 行均在 K1，由 U1 消费 |
| r0/12/88，token 0 | 1→234，1→2810 | 23.408 s | 采集/OFF@2806，receipt@2810。+0.9996 和原 Claim 行均在 K1，由 U1 消费。这是 R5 本次实际交付 |
| r2/5/7，token 2 | 140→293，1670→3518 | 15.400 s | Claim 行已参与 U1。+0.9996 在 K2 进入 Collector，未被 U2 消费，不能回填 K1 |

每个绑定的采集与交付 RGBA SHA 对应一致。同 K 的 Claim 动作可通过同窗 GAE 获得团队奖励信用，单一动作的因果贡献尚未分离。U1 事务摘要为 `1b869233bb69bce0a63e3848b0113b1811f4c549301fe1aaea4174dbd6b39cb4`。

**代表性 return 与原始 advantage 为离线估计。** U1 的 256 条奖励、归一化 Critic 值、非终止 NEXT_CURRENT 标记均在流水中，配置 γ=0.999、λ=1。实际只有一次全批 Critic 更新。用已保存 ValueNorm 一阶矩反推该批 return 均值，结合逐槽折扣奖励反解末端 bootstrap 约 0.215682。未参与求解的二阶矩复算残差为 −7.95e−7。用更新前 ValueNorm 反归一化后，D12 1 的 return/原始 advantage 约为 1.74054/1.44167，D12 138 为 2.05500/1.77648，D12 234 为 1.20168/0.98905。原日志没有逐槽直接导出 GAE 张量。这些重建量体现团队信用，与 Actor 最终标准化 advantage 有别。

### 吞吐、首错与停止

| 项目 | R5 实测 |
|---|---|
| 墙钟 | owned 2622.109 s（43.70 min）。setup 至 K1 24.660 s，其中 App 构造 7.015 s。K1 采集 1844.807 s，K2 启动至首错 709.006 s。U1 reviewed optimization 17.550 s，checkpoint 阶段 3.046 s（save 2.131 s）。首错至退出 22.625 s。另有交接/记录开销 |
| 业务与吞吐 | 完整业务 33.8 s，含部分尾段已记录业务 33.85 s。每 owned 小时完整 D12 464.05、真实 Actor/多候选 Actor 各 10.98、Critic 收集 464.05、消费 351.47、Complete 4.12 |
| 资源 | 88 次资源采样。进程树最大工作集 8,026,529,792 B，App 峰值工作集 7,964,176,384 B，整卡采样峰值 3579 MiB。进程专属 VRAM 未单列 |
| 磁盘 | attempt 逻辑长度 493,556,182 B，checkpoint 398,585,925 B，压缩物理块 6,396,729 B，训练流水及归档 2,367,148 B |
| checkpoint | 唯一 checkpoint_1/generation_00000000，manifest SHA `e07f0184966fb37264e9a6ecd17e62dc4eb55244eae4671aecb1a43415bdd1d8`。已验证 manifest 及列出的 26 项构件，包括权重、Adam、ValueNorm 和优化续接状态，累计消费 256 D12 |

**新首错发生在 post 4064（33.866668 s）。** `OBSERVATION_CONTRACT_NOT_ESTABLISHED` 包装了 `ValueError: MOUNTED_GEOMETRY_FAILURE`。r0/local20/global12 正在第二次请求的 ARM_POSITIONING 阶段。报错指向 r0 scanner_collision 与 AircraftSkinWithFrame 工件，part 260、face 16796，gap −0.000606611 m、support −0.000517563 m，结论 NOT_ESTABLISHED。另一个 link_6 筛查间隔为 +0.174450 m。代码路径为团队候选核查 `validate_team_candidates → require_pairs → check/refine`，异常经 sequential_legacy_callback、host.pump_to_pause 向上传播，当前学习槽中断。三个 source 均已接纳，最后封存顺序为 trajectory → interval_phase → failure。通用上下文记录 NO_SINGLE_SLOT_ASSOCIATION，但 mesh 路径明确指向 r0。该记录不能唯一指出候选变体或证明真实接触。

最后完整 D12 为 338。OPEN 339 的有效任务为 `[20,9,26]`，未形成学习 transition。r0、r1 在臂定位，r2 正为新任务离站。episode_000 仍有业务任务，Terminal ACK=0。K2 的 82 个完整槽保留在未消费尾段。封存时 STOP_UNCONFIRMED，此后观察到 simulation stop 返回和 STOPPED。App.close 已开始，返回状态 NOT_OBSERVED。监督器确认唯一 App PID 33908 正常退出、exit code 0、无强杀、无残留 owned PID。没有启动第二次实验。

**研究结论。** 同一路线 Native 越过原守卫、完成后续扫描与交付，近零修正成立。已取得一次完整真实 K256、两笔完成奖励经 GAE/S10/HAPPO 到完整优化 checkpoint 的证据。一次更新不足以证明策略已学会协调。U8 尚未完成。最小下一步是针对 post 4064 离线核对 r0 Scanner 候选姿态和工件面几何，区分分离证据缺失与实际空间接近，再决定是否需要另行处理。本轮没有改动此守卫。

## 辅助证据对应表

下列位置相对仓库根。`D/` 为 `logs/scan_assignment/20261201_s5_c_r5/`，`G/` 为 `logs/scan_assignment/s5_c_r5_m3n50_u8/`，`A/` 为 `G/attempt_01/`。这些实验材料位于本机忽略目录。

| 核验项 | 位置 | 复核范围 |
|---|---|---|
| R4 数值反例 | `D/repro/assess.py`、`D/before.json`、`D/after.json` | 在仓库根以同一 Python 执行 `logs/scan_assignment/20261201_s5_c_r5/repro/assess.py replay_old.json --r4`。新 reducer 去掉 `--r4` 并指定新输出名。校验 R4 封存链、旧源码字节和整段目标 SHA |
| 真实运输、扫描、失败及关闭 | `A/pilot.json`、`A/native.json`、`A/owner.json`、`A/episode_000/{experiment,probe_result.json,result.json,entry_trace.jsonl}` | Native 目标包、endpoint、RGB-D/OFF/receipt、首错与 owned 退出 |
| 学习和发布 | `A/training_slots.jsonl`、`A/training_updates.jsonl`、`A/training_progress.json`、两份 `A/training_rollout_*.json`、`A/checkpoints/checkpoint_1/generation_00000000/checkpoint_manifest.json` | 各槽历史 mask/logprob、完整/部分 K、实际优化与已发布代 |
| 离线汇总 | `G/review.json`、`G/review_credit.json`、`G/resources.csv` | 用同一 Python 依次执行 `G/review_run.py` 和 `G/review_credit.py`，复核任务/资源、参数差及信用估计 |
