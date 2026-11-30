# S4-C-R3　Carrier 新运动档 Native 验证

2026-11-30 · Lifecycle-aware Dynamic MRTA · main@7620f5f3740ea86403d85f2a2ec5964d23cbbd02

**S4-C-R3-CARRIER-MOTION-PROFILE-NATIVE-VERIFIED-AWAITING-GPT-REVIEW。** 一次完整 Native 回合自然完成 4/4，复现受控失败、合法释放和跨机接手。Carrier 实测速率峰值 0.693464 m/s，实际 AGV/root 峰值 0.693749 m/s。最大 root 线加速度 0.266408 m/s²。4,111 个历史模型预算事件全部能定位到已准入运输的加减速段。三参考点线性与角向 FD 均无越限。与 S4-B-V 同场景 Lightweight 相比，业务时间从 78.8 s 降至 46.1 s，owned 从 90.08 min 降至 55.05 min，完成任务吞吐提高 63.63%。建议冻结本档作为该代表场景的仿真工作档，并提交 GPT 决定 S4-C 收口。

## 运行身份与测量口径

唯一一次 Native App 使用 Layout B、实际 M3/N4、容量 10/300、单环境单回合、120 Hz、D12=12、H=14400、Lightweight。首轮外部 proposal 为 `[0,2,3]`，后续为 `[1,null,2]`。父入口冻结 32 个资产、160 个直接输入，子进程验证冻结内容并从同一场景恢复工厂。三机共享 `cr12_carrier_direct_v1`，各自持有实际 source、目标、会话及 binding。GPU 为 RTX 4060 Ti。运行前定向 CPU 核对了父子配置与观测投影。为独审补记了每路实测起点、站位、路线、同伴圆盘、首运/接续身份和首运预算，写入原 Lightweight 块。唯一生产改动位于记录投影。[冻结输入](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/pilot.json) · [工作档](../../../../../../../../scripts/environments/configs/cr12_carrier_direct_v1.json) · [记录器](../../../../../../../../scripts/environments/_cr12_lightweight_recording.py)

参考上限为线速 3 m/s、线加速度 0.20 m/s²、yaw 速率 0.35 rad/s、角加速度 0.30 rad/s²。实际 float32 包用 Carrier 与 AGV 双原点的 D 对 0.22 m/s² 作比较，角向 Wq 对 0.30 rad/s² 作比较。首运独立使用原相邻源、实际残速与 0.10 m/s² 预算。接续经过离站和运输包络。实际速度守卫为 3 m/s 与 0.35 rad/s，沿用 getter 分辨率 allowance。线性与角向 FD 比较值分别为 0.0017 m/s、0.0025 rad/s。Carrier 两项为原硬检查，root/AGV 按场景冻结的 `integrated_demo_root_twist_fd_diagnostic_v2` 记录。模型加速度 0.1012 m/s²、0.3012 rad/s² 的 STOP 或 RECORD 取决于准入相位。每个指标下面均标明数据来源。[运行检查](../../../../../../../../scripts/environments/_cr12_identifiable_translation_contract.py) · [相位处置](../../../../../../../../scripts/environments/_cr12_acceleration_diagnostic_contract.py)

## 表一　实际生成并下发的路线

NATIVE MEASURED 为本回合实际起点、占位、下发和反馈。CPU VERIFIED 为从本次起点及同拍同伴占位重编后，与已冻结目标矩阵 SHA-256 和数值摘要逐路核对。名义值来自量化前相邻参考，解码值来自实际 float32 包。表中输入峰值取 Carrier 与 AGV 两原点最大值。路程与均速取 AGV 实测位置在运输窗内的累计弧长及该窗时长。

|机器人/任务|Physics 起→止|选路 · 中心线 m|各边运动拍；观测拍/目标包|名义/解码峰速 m/s|D/余量 m/s²|解码角速/Wq rad/s、rad/s²|运输实走 m/均速 m/s|
|---|---:|---|---:|---:|---:|---:|---:|
|r0/t0|2 → 1274|直达 · 3.872797|1269；1272/1272|0.686666 / 0.686682|0.205944 / 0.014056|0.154729 / 0.072546|3.872797 / 0.365358|
|r1/t2|2 → 1006|直达 · 2.407907|1001；1004/1004|0.541237 / 0.541248|0.208121 / 0.011879|0.058951 / 0.049254|2.407907 / 0.287798|
|r2/t3|2 → 893|直达 · 1.894277|888；891/891|0.479967 / 0.479976|0.201842 / 0.018158|0.088248 / 0.064212|1.894278 / 0.255122|
|r0/t1|2958 → 4872|绕行 · 4.900425|1282+629；1914/1914|0.693463 / 0.693464|0.202590 / 0.017410|0.284048 / 0.109361|4.900430 / 0.307237|
|r2/t2|3524 → 4532|直达 · 2.428231|1005；1008/1008|0.543633 / 0.543634|0.201203 / 0.018797|0.078081 / 0.056199|2.428231 / 0.289075|

五个绑定的 (robot,task,claim token) 按表序依次为 (0,0,0)、(1,2,0)、(2,3,0)、(0,1,1)、(2,2,2)。相应目标 SHA-256 前 12 位为 `209671513574`、`9654601d9de8`、`bf5b8c60d0a7`、`853ea5cf9e5e`、`95c5e0d9d633`。每路含原样首包和两个精确末端重复包，按冻结的 quintic 逐段生成。实际 6,089 次 Carrier 提交全部返回；逐路到站事件与末包后一拍时钟一致。三个首运 Carrier 的起步线性余量均为 0.098800 m/s²，AGV 余量依次为 0.096882、0.080401、0.087559 m/s²；两条接续均经实测包络准入。载荷与同伴姿态进入本次路径选择。[本次路线实参、完整哈希、双原点名义/解码峰值与首运预算](../../../../../../../../logs/scan_assignment/s4_c_r3_native/motion_review.json)

首运实测起点 WORLD XY 约为 (4.728, −0.435)、(−4.729, −0.085)、(−0.263, 2.704)，到站分别为 (1.121, −1.846)、(−2.521, 0.875)、(1.223, 1.530)。三机首运各自读取其他两台半径约 0.680 m 的圆盘。r0/t1 接续时 r2 占位半径为 1.653 m，r0 经 (−2.830, −1.873) 绕至 (−2.541, −0.969)；r2/t2 接续时实测 r0 圆盘为 (−0.420, −1.857, 0.980)，r1 圆盘为 (−2.521, 0.875, 0.680)，直达 t2 的 r2 站 (−1.202, 1.656)。t2 的两处底盘站位对应同一 Scanner WORLD 目标。

## 表二　每机器人真实运动及保护

NATIVE MEASURED / LIGHTWEIGHT INDEPENDENT REVIEW。各运动指标三元组的顺序均为 **Carrier / AGV / root**。线速与角速取各自 WORLD link-origin Native twist 的三维范数；加速度取相邻同点 twist 向量差除以实际时钟间隔。FD 用同点位移和 WORLD 相对旋转与该拍 getter 比较。全源范围 Physics 1–5534，实际 dt 为 0.008333333767950535 s。跟踪比较上一拍已提交的解码参考与下一拍实测位姿，root 对 Carrier 目标。

|机器人|线速峰 m/s|角速峰 rad/s|线加速度峰 m/s²|角加速度峰 rad/s²|线性 FD 峰 m/s|角向 FD 峰 rad/s|挂载偏差 μm/μrad|AGV 跟踪 μm/μrad|首站 120 拍停车漂移 μm/μrad|
|---|---|---|---|---|---|---|---:|---:|---:|
|r0|.693464 / .693749 / .693749|.284050 / .284030 / .284030|.205944 / .221126 / .221126|.084114 / .100727 / .100727|<4e−8 / .000716 / .000716|.0000104 / .000963 / .000963|5.688 / 3.629|4.032 / 3.074|0.562 / 0.649|
|r1|.541248 / .541754 / .541754|.058951 / .058944 / .058944|.208121 / .266408 / .266408|.022316 / .092820 / .092820|<4e−8 / .000826 / .000862|.000003 / .000992 / .000992|6.776 / 2.865|5.824 / 2.865|1.318 / 1.212|
|r2|.543634 / .543876 / .543876|.088255 / .088285 / .088285|.201842 / .259171 / .259171|.039483 / .089527 / .089527|<4e−8 / .000579 / .000579|.000010 / .000855 / .000855|5.076 / 3.183|3.327 / 3.253|0.611 / 0.349|

**停车、关节及现场几何。** 五路到站的 AGV 对固定站最大误差为 2.257 μm、2.599 μrad。三次首运各保留 120 拍停发观察。两次接续按原合同在到站拍交给 ARM。另从每个末包跟到下一路线或团队终态，AGV 相对停车基线的最大漂移为 5.184 μm、4.095 μrad。运输期间六轴相对各路起点最大 |Δq| 为 r0/r1/r2 = 0.003392 / 0.000909 / 0.006030 rad，最大 |dq| 为 0.005252 / 0.002762 / 0.006413 rad/s。RUNTIME VERIFIED 共 5,534 个同拍团队源、5,534 次共同场景更新、22,133 个几何候选；原禁触、单机和跨机几何检查未报告失败，三机末源均有效。逐形状全过程几何裕量的 Full 级独立重算为 NOT VERIFIED。[原位 runtime 收据](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/episode_000/probe_result.json) · [独审各路停车、跟踪及运动数据](../../../../../../../../logs/scan_assignment/s4_c_r3_native/motion_review.json)

**FD 分阶段。** 以下每对数值为三参考点中的最大线性/角向残差，单位 m/s、rad/s。首包 0.000165/0.000158；加速 0.000862/0.000890；段中 0.000826/0.000965；减速 0.000716/0.000992；绕行转角换段 0.000138/0.000171；末端重复包 0.000164/0.000245；首站停发观察 0.000156/0.000216。转向与平移同步，Carrier 实际角速高于 0.0001 rad/s 的转向窗内最大为 0.000862/0.000992。离站两窗 root 最大为 0.000479/0.000622，含全部定位交接的 ARM_POSITIONING 最大为 0.000702/0.000963。加速、段中、减速按分段时间的前 45%、中 10%、末 45% 作观察分组，转角另记。逐样本三个参考点均无 FD 首错，也没有需要重新分类的 FD 越限。[分相位相邻源复算](../../../../../../../../logs/scan_assignment/s4_c_r3_native/motion_review.json)

**模型预算事件。** 4,111 个均为 root 线加速度事件，角向 0。首次运输 r0/r1/r2 各 860/679/596，接续关节保持运输 r0/r2 各 1,295/681，与 Native 各 slot 累计 2,155/679/1,277 一致。按上文加速/减速分组，表一各路依次为 430/430、341/338、302/294、650/645、338/343。最大事件位于 Physics 758 的 r1/t2，root 实测 0.266408 m/s²，同拍 Carrier 实测与解码均约 0.197679 m/s²，root 线性 FD 残差 0.000275 m/s，挂载平移偏差 2.630 μm。各路 Carrier 实测加速度与对齐解码向量之差最大 0.00000603 m/s²。带载 root 的短时响应可高于 Carrier 输入预算，须保留独立实际监控。原处置记录了这些偏离，跟踪、挂载、FD、禁触及几何守卫均未产生安全停止。唯一业务失败来自后述 ARM 定位期限。[同拍对齐与预算事件](../../../../../../../../logs/scan_assignment/s4_c_r3_native/motion_review.json)

## 真实扫描、失败与跨机接手

- **正常扫描与交付。** 按完成顺序为 r2/t3、r0/t0、r2/t2、r0/t1。四次均有六轴定位后 Scanner WORLD 成功、实际 ON、fresh 640×480 RGB-D、WORLD 点云、内存 custody、正常 OFF、交付及 Complete。相应帧编号为 1795、2231、5244、5545，实际接收时 Physics 为 1774、2209、5223、5524，交付/结算 Physics 为 1778、2210、5234、5534。有效点数分别为 307200、307200、283323、262342。帧守卫的 WORLD 任务误差最大为 0.610 mm / 0.647 mrad。独审关联帧元数据、内参和变换、RGBA/depth/XYZ 摘要、接收源、关节反馈、OFF 顺序及同一 capture ID 收据。默认导出的完整扫描原件数为 0。[四组扫描及交付数据](../../../../../../../../logs/scan_assignment/s4_c_r3_native/business_review.json)
- **受控失败。** r1/t2 于 1126 开始定位，原监视器收到 1,696 个反馈后在 2822 达到期限，目标误差比 948.404。失败拍 command 2822 对应前一拍 2821，实际 position target getter 等于入段受限关节目标，velocity target getter 为六个零。当前绑定在 ON 前无数据取消。至释放的 12 拍内，r1 实际关节最大位移 5.99×10⁻⁸ rad、峰值 |dq| 0.000260 rad/s，Carrier 无位移；同期 r0 离站关节有 1.74×10⁻⁵ rad 的实测变化。r2 已完成 t3 并等待。该受控 ARM 失败与 Carrier 保护可在时间线上分别定位。[失败反馈与取消收据](../../../../../../../../logs/scan_assignment/s4_c_r3_native/business_review.json) · [同期三机实际状态](../../../../../../../../logs/scan_assignment/s4_c_r3_native/motion_review.json)
- **合法释放与接手。** 块 236 在 Physics 2834 发布 t2 Release 和唯一新增 failed-pair (r1,t2)。同拍下一 OPEN 的 ownership 为 [−1,0,−1,−1]，三个机器人都有效，DVM 为 [false,false,true]。r1/t2 屏蔽，r2/t2 开放；raw [1,4,2] 解码并生效为 [1,−1,2]。r2 新 claim token 为 2，与 r1 原 token 0 及原 capture ID 可区分。新旧定位参考的固定 WORLD 矩阵逐值相同。r2 实际离站 690 拍，3524 开始运输，4532 到站并定位，5234 扫描交付。Release 至新 Claim 同一边界，接手至完成 20.0 业务秒。[完整发布、掩码与绑定](../../../../../../../../logs/scan_assignment/s4_c_r3_native/business_review.json)

最终 5 个绑定、5 次执行尝试、4 个不同任务完成、1 次无数据 Release、1 个 episode-local failed-pair。5 份精确收据、Camera 与 Adapter 各 5 次按绑定退役，最终 owner=[−1,−1,−1,−1]，terminated=true，truncated=false，Terminal ACK=1。4 个完成块分别为 148、184、436、461。以业务原点 Physics 2 计，完成时刻为 14.8、18.4、43.6、46.1 s。逐块奖励之和与 4 − 0.004 × 46.1 = **3.8156** 一致。按块初完成比例积分的 AUC 为 **15.375 s**，占本次观测窗的 33.35%。[原始奖励账本](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/episode_000/nearest_reward.jsonl)

## 轻量记录、封口及进程

LIGHTWEIGHT INDEPENDENT REVIEW 从块文件名 SHA-256、previous 链、事件 sequence、块号和冻结身份开始读回，核对合法掩码/DVM、proposal 到 effective、权属、每个完成的 D12、奖励和扫描 custody。461 个 D12 加 1 个 seal 全部连续；记录 5,534 个全频率团队源，其中 5,533 个业务边界，业务间隔 5,532。所有有限值、末端块与 seal 核对一致，审阅 errors=[]。外部提案共产生 39 个有合法选择的 OPEN、42 个有效分配行（r0/r1/r2 = 2/1/39），5 次领取、37 个有效 NO-CLAIM；有效行 decoded/effective 差异 0。实际 on-policy Actor 样本 0，HAPPO 更新 0。[独审代码](../../../../../../../../logs/scan_assignment/s4_c_r3_native/repro/review.py) · [业务与记录独审](../../../../../../../../logs/scan_assignment/s4_c_r3_native/business_review.json) · [发布的原始记录](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/episode_000/experiment)

业务终态、记录封口和进程分别有回执。最后可信 Physics 5534，pending=0；probe.first_failure=null。Native 构造 11.298 s，phase 为 natural_terminal_complete。原 timeline stop 返回并收到 STOPPED，source cleanup 已观察，三台 Camera release 均返回 complete=true、errors=[]；owner exit=0、forced=false、remaining=[]。App.close 已开始，Python 返回为 NOT_OBSERVED；episode result 保留 PROBE_FINISHED_PENDING_CLOSEOUT、output_complete=false，物理停止评级仍为 STOP_UNCONFIRMED。这些字段与已封口的自然业务终态分别保留。[owner](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/owner.json) · [Native](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/native.json) · [episode closeout](../../../../../../../../logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01/episode_000/result.json)

## 表三　相同代表任务的实际效率

A、B 取已验收的完整 Native 历史回合，C 取本次完整回合。所有小时吞吐均以 owned wall 为分母，记录规模为逻辑字节。A 的核心为 Full Journal，B/C 为已发布的 Lightweight 块与 seal。

|指标|A · S3-C Full 原档|B · S4-B-V Lightweight 原档|C · S4-C-R3 Lightweight 新档|
|---|---:|---:|---:|
|完成 / 尝试；Release / failed-pair|4/4，5；1/1|4/4，5；1/1|4/4，5；1/1|
|业务 intervals / D12|9456 / 788|9456 / 788|5532 / 461|
|Makespan / team reward|78.8 s / 3.6848|78.8 s / 3.6848|46.1 s / 3.8156|
|完成进度 AUC / 窗均值|29.175 s / 37.02%|29.175 s / 37.02%|15.375 s / 33.35%|
|失败 / Release / Reassign（Physics）|4059 / 4070 / 4070|4059 / 4070 / 4070|2822 / 2834 / 2834|
|Native owned / playing，s|9388.453 / 9341.531|5404.750 / 5365.250|3303.016 / 3264.875|
|owned ms / 业务拍|992.86|571.57|597.07|
|完成任务 / owned h|1.534|2.664|4.360|
|完整 D12 / owned h|302.16|524.87|502.45|
|有效合法行数 / 每 owned h 行数|81 / 31.06|81 / 53.95|42 / 45.78|
|核心记录，B|5,426,449,253|9,737,176|7,242,633|
|整个 attempt 文件数 / B|40 / 5,526,183,122|803 / 90,414,203|476 / 57,677,673|

[历史 S3-C](LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md) · [历史 S4-B-V](LIFECYCLE_MRTA_S4_B_V_NATIVE_COMPUTATION_AND_LIGHTWEIGHT_VERIFICATION_REPORT.md) · [历史墙钟与存储盘点](../../../../../../../../logs/scan_assignment/s4_b_v/comparison.json)

**运输效率与关键路径。** B → C 的每机全业务 AGV 路程为 r0 8.774016 → 8.774018 m、r1 2.409076 → 2.408203 m、r2 4.323522 → 4.323332 m。实测运输时间依次为 59.292 → 26.550 s、18.675 → 8.367 s、35.317 → 15.825 s。按运输窗累计实走弧长/时长计算，AGV 平均运输速度依次为 0.147967 → 0.330442、0.128938 → 0.287798、0.122393 → 0.273144 m/s。对历史轻量记录中的同点 Carrier getter 重读，三机运输峰速为 0.310199 → 0.693464、0.242093 → 0.541248、0.243147 → 0.543634 m/s。表二另列本次实际 AGV/root getter。五路旧目标数依次为 2841、2241、1988、4274、2250；本次同路径拓扑的任务全部完成，目标数详表一。[历史五路与时间窗](LIFECYCLE_MRTA_S4_C_CARRIER_MOTION_EFFICIENCY_ASSESSMENT_REPORT.md) · [本次全频率复算](../../../../../../../../logs/scan_assignment/s4_c_r3_native/motion_review.json)

r0 再次最后完成。其两次运输合计 3,186 拍，占团队 57.59%，另有 120 拍首站观察、2,210 拍 ARM_POSITIONING（含 748 拍离站）、5 拍 HOLD_CAPTURE、11 拍完成块保持。r2/t2 在团队终态前 300 拍完成。团队 makespan 缩短 41.50%，owned 缩短 38.89%，完整任务吞吐为 B 的 1.636 倍、A 的 2.842 倍。C 每拍墙钟比 B 高 4.46%，所以 D12/h 从 524.87 降至 502.45。有效分配机会由 81 行减至 42 行，也使每小时有效行下降。实测支持的是整项任务更快完成；按拍、合法分配行、on-policy 样本的指标各有独立口径。

**与 R2 条件估算的差异。** CONDITIONAL ESTIMATE 为 5544 拍 / 462 块 / 46.2 s / owned 约 53.1 min；C 实测 5532 拍 / 461 块 / 46.1 s / 55.05 min。五路本次包数与估计一致，关键 r0 运输相同；其余实际阶段合计 2346 拍，比条件估算隐含的 2358 拍少 12 拍。ARM、真实帧到达、OFF 与交付按实际块边界结算。两次运行发生在不同时段，系统负载未受配对控制，且本次逐拍记录字段有所增加，现场没有同负载配对实验，约 1.95 min 的 owned 偏差无法唯一归因。[R2 条件估算](LIFECYCLE_MRTA_S4_C_R2_CARRIER_MOTION_CONTRACT_REFACTORING_AND_CPU_VERIFICATION_REPORT.md)

## 适用边界与实际命令

建议将 0.20 m/s²、0.35 rad/s 档冻结为该 M3/N4 代表场景的仿真运输工作档，保留现有起步、输入、FD、模型事件及几何监控，提交 GPT 审阅 S4-C 收口。NOT VERIFIED 包括实体底盘的加速/制动与安全能力、M3/N50 或 M10 Native、on-policy 训练吞吐、更高工作档、跨负载可重复的提速倍数。0.22 m/s² 仅约束已解码仿真输入。一次回合已使用全部 1/1 App 授权；未重试、训练、修改保护阈值、进入 S5 或执行 Git 写操作。S2、S3、Phase B、S4-B 保持其既有关闭状态。

实际父入口命令在仓库根目录执行。独审仅在原回合退出后读回记录与冻结路线实参。

```powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s4_c_r3_native/lightweight/attempt_01 --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json --carrier-motion-profile scripts/environments/configs/cr12_carrier_direct_v1.json --surface-horizon 14400 --surface-request-wall-s 14400 --surface-owned-wall-s 25200 --recording-mode lightweight
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 logs/scan_assignment/s4_c_r3_native/repro/review.py
```
