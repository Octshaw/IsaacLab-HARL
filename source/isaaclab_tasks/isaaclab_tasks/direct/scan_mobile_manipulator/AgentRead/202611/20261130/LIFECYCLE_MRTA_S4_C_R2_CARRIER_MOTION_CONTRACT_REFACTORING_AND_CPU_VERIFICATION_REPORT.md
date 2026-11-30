# S4-C-R2 · Carrier 共享运动工作档与确定序列准入

2026-11-30　**S4-C-R2-CARRIER-MOTION-CONTRACT-REFACTORED-CPU-VERIFIED-AWAITING-GPT-REVIEW**

## 结论

方案 B、线性准入 D、首档 **0.20 m/s² / 0.35 rad/s** 已接入生产。五条可信 Full 历史路线在旧档逐字节复现，候选按原始起点、占位和挂载编译，实际待发送 float32 序列的最大线速 **0.693464 m/s**，最大线性需求 **0.208121 m/s²**，距冻结输入预算 **0.22** 的最小余量 **0.011879 m/s²**。三条首运以原相邻真实源通过；两条接续在原交接源上复核运输包络通过。所有数值均为目标包或历史源的 CPU 结果。真实载荷、实际相遇顺序、扫描和训练吞吐需看下一次 Native。

**IMPLEMENTED / CPU VERIFIED / CONFIGURATION FLEXIBILITY VERIFIED / HISTORICAL COMPATIBILITY VERIFIED / NATIVE NOT RUN。** S4-C、Q1、R1 已获 GPT REVIEW PASS。分支 main，基准 `7620f5f3740ea86403d85f2a2ec5964d23cbbd02`，基于原有未提交 S4 工作树实施。S2、S3、Phase B、S4-B 保持关闭。[R1 选型](LIFECYCLE_MRTA_S4_C_R1_CARRIER_ARCHITECTURE_AND_REFACTORING_FEASIBILITY_ASSESSMENT_REPORT.md) · [Q1 量化与历史首错](LIFECYCLE_MRTA_S4_C_Q1_CARRIER_QUANTIZATION_AND_MOTION_ADMISSION_ASSESSMENT_REPORT.md) · [实际基准](LIFECYCLE_MRTA_S4_B_V_NATIVE_COMPUTATION_AND_LIGHTWEIGHT_VERIFICATION_REPORT.md)

## 工作档与保护

`cr12_carrier_direct_v1.json` 是一份同构 Carrier 能力声明。表一给出该文件的主动参数及它继承的既有保护。长度单位 m，时间 s，角单位 rad。冻结运动档独立于每台机器人的任务、真实样本、B0/A0/M0、目标序列、写入能力和反馈。[候选配置](../../../../../../../../scripts/environments/configs/cr12_carrier_direct_v1.json) · [共享参数解析](../../../../../../../../scripts/environments/_cr12_speed_integration.py)

### 表一　完整运输参数与数值所有者

|用途|旧 → 新|来源、消费者和依据|
|---|---|---|
|参考平移速度 / 加速度|3 / 0.04 → **3 / 0.20**|共享 JSON。沿原合法折线按 quintic 生成实际包。短路线主要由加速时间决定。|
|参考 yaw 速度 / 加速度|0.15 / 0.30 → **0.35 / 0.30**|共享 JSON。每边同步平移和最短转向，绕行角点仍停车。|
|实际包线速 / 线加速度|3 / G≤0.10 → **3 / D≤0.22**|单档固定预算。0.22 取 0.20 上方 10% 的工程输入空间，五路实算最大 0.208121；没有随路线反算限值。G 约 0.2473–0.2476，此档仅用其核对解码误差。预算用于仿真指令，不代表底盘额定能力。|
|实际包角速 / 角加速度|0.15 / 0.30 → **0.35 / 0.30**|两原点名义与解码速度均查。解码角加速度≤Wq≤0.30；保留 SO(3) Log 的 0.1 rad 局部域、四元数误差与原姿态表示门。实测五路最大 Wq 为 0.109361。|
|真实 fresh 首包线性边界|原 R1 取路线与边界较大者再加 allowance → **单独比较边界 + allowance≤0.10**|首包覆盖原始 B0，B 与映射 A 都检查 `‖(p₀−p实际)/h−v实际‖/h`，双端速度分辨率给出 `2×5e−6/h≈0.0012`。路线 D 已另判。|
|真实 fresh 角向边界|**Wq + ‖ω实际‖/h + 2εω/h ≤0.30**，沿用|两种历史起步公式不同。保留原角向加和、同拍收据、相邻源及 owner；续运使用离站、交付与实际包络。|
|实际速度 / 每拍增量|线 3 保留；yaw 0.15 → **0.35**|独立实际守卫，速度加原 5e−6 分辨率；新档位姿增量由各自实际上限乘实际 h 再加 2×5e−6 得出。线约 0.025010 m、角约 0.002927 rad。yaw 上限显式配置，不随日后参考调整自动变化。|
|真实 Δtwist/h|线 **0.1012**、角 **0.3012** 比较值保留|沿用历史模型预算与测量余量。fresh/default 为 STOP，身份、相位符合的已准入区间为 RECORD_MODEL_BUDGET_EVENT，记录旧线性尺度的超出值。其余非法写、失跟、禁触与包络有独立处置。|
|实际 FD、跟踪、到站|FD **0.0017 m/s、0.0025 rad/s**；根跟踪/Station **0.0005 m、0.001 rad**；冻结 M0 传播 **50 µm、0.001 rad**|继续比较相同 WORLD 参考点的相邻位姿与本拍 Native twist。按所选 revision 区分 root/AGV 诊断与适用硬门，Carrier 独立 FD 仍检查。原挂载和停车保护沿用。|
|自动计算的运行量|实际 h=0.008333333767950535；WORLD 各坐标绝对值 <8；规划线速余量后 **2.98347**|沿用 120 Hz 和原独立实际线速尺度。逐边取线速、线加速度、yaw 速、角加速度四个时间下界的最大值，向上取整。整路包数 3+Σ边拍；首包与两末重复保留。新档路线容量用场景尺度、边数和同一工作档推导。每路自动生成哈希、D、Wq 和双原点峰。|

**FD 的适用边界。** 相邻两姿态的差分近似区间平均速度，getter 给边界处实际速度。即使平滑且同点，在匀加速近似下两者也可差约 `a h/2`。取 0.20 得 0.000833 m/s，加上两端位置分辨率的比较量约 0.00120，合计约 0.00203，可能超过旧线性 FD 数。角向按 0.30 同算约 0.00245 rad/s。实际旋转、挂载、接触、求解器速度定义与误差相关性均未由此证明。此次保留阈值与原处置，后续逐点看 Carrier/AGV/root 的同拍 twist、相邻姿态、加速和停车相位；不作差分回填或滤波。[相邻实测](../../../../../../../../scripts/environments/_cr12_identifiable_translation_contract.py) · [Writer 守卫](../../../../../../../../scripts/environments/_cr12_mobile_native.py) · [模型预算事件](../../../../../../../../scripts/environments/_cr12_acceleration_diagnostic_contract.py)

## 正式生产接线

- 父入口用 `--carrier-motion-profile` 读取 JSON，冻结参数内容。surface record 的预算、scenario identity 与实际 work_motion 进入子工厂重建和一致性比较；子进程及离线复算使用冻结值。bounded on-policy 的 TrainingConfig 支持同一配置内容及同一 CLI，恢复时也核对 scene identity。旧记录省略字段时仍取原档 G。原手臂工作值来自共用 R5-B 能力，新档的运动查找不依赖 `robot_profile[rN]`。[父入口](../../../../../../../../scripts/environments/run_cr12_native_bounded_training.py) · [surface](../../../../../../../../scripts/environments/_cr12_surface_contract.py) · [训练配置](../../../../../../../../scripts/environments/_cr12_bounded_training_config.py) · [场景恢复](../../../../../../../../scripts/environments/_cr12_shared_task_scenario.py)
- 编译器保留 B0 首包、XYZW float32、符号连续、末端重复、有限/坐标/四元数检查。由实际 B0、A0 得 M0，对名义和最终解码的 B、A 各算三维离散速度与加速度。D 取四个线性加速度峰最大值，原 G 仅为表示一致性比较。目标矩阵使用不可写 bytes 作底层存储，route slot 绑定同一矩阵，setter 取冻结行。每拍只检查引用身份，数值全序列在编译阶段处理一次。U/L 留在离线调查。[编译与首运](../../../../../../../../scripts/environments/_cr12_task_station_planar_contract.py) · [执行与提交](../../../../../../../../scripts/environments/_cr12_multi_robot_runtime.py)
- Full 消费者从独立实际源重新选路/编译、核对记录及 setter；新档另在记录包上复核 SHA、B0 与 M0，用独立四元数旋转向量和向量化差分复算双原点线加速度。Lightweight 在路线开始写工作档、SHA、包数和峰值；新档实际轨迹额外保留同拍 root 位姿及 root 与 AGV 原点 twist，并保存模型预算超出事件的时钟、指标、值、限值。原实际位姿、Carrier twist、六轴 q/dq、失败和 D12 事务仍共用原生产路径。[Full 数值复核](../../../../../../../../scripts/environments/_cr12_multi_robot_numeric_review.py) · [Force 独审](../../../../../../../../scripts/environments/review_cr12_formal_servo.py) · [轻量记录](../../../../../../../../scripts/environments/_cr12_lightweight_recording.py)

## 五条实际历史输入

使用 Q1/S4-C 已确认的 S3-C Full 三个短窗口（起始及两个已有 checkpoint），读取五个 route_begin 的原始样本和 peer disks。未重审整份 Journal。旧档五个完整包 SHA 与档案逐一相等。每条新路线从同一实测源重新构造；解码 A 是冻结挂载映射出的命令点，实际 AGV 的运动仍需下一拍 getter。

### 表二　候选序列与余量

每格四项依次为 **线速、线加速度、角速、角加速度**。下表各项取 Carrier 与 AGV 两原点之大者，表后列出分别计算的线加速度，逐原点全部数值、原/新 SHA、编译时间和起步分量见 [routes.json](../../../../../../../../logs/scan_assignment/20261130_s4_c_r2/routes.json)。

|机器人/任务|包数，旧→新|名义双原点峰|解码双原点峰|线性余量 / 角向 Wq 余量|历史源准入|
|---|---:|---|---|---|---|
|r0/t0|2841→1272|0.686666 / 0.199941 / 0.154728 / 0.045053|0.686682 / 0.205944 / 0.154729 / 0.046334|0.014056 / 0.227454|fresh PASS|
|r1/t2|2241→1004|0.541237 / 0.199788 / 0.058951 / 0.021761|0.541248 / 0.208121 / 0.058951 / 0.022142|0.011879 / 0.250746|fresh PASS|
|r2/t3|1988→891|0.479967 / 0.199718 / 0.088244 / 0.036719|0.479976 / 0.201842 / 0.088248 / 0.039124|0.018158 / 0.235788|fresh PASS|
|r0/t1|4274→1914|0.693463 / 0.199873 / 0.284042 / 0.081868|0.693464 / 0.203025 / 0.284048 / 0.083359|0.016975 / 0.190639|实际交接包络 PASS|
|r2/t2|2250→1008|0.543633 / 0.199874 / 0.078076 / 0.028706|0.543634 / 0.202917 / 0.078081 / 0.030932|0.017083 / 0.243801|实际交接包络 PASS|

全部首运采用原 Physics 1→2 两拍，AGV 线性 fresh 余量依次为 0.096882、0.080401、0.087559 m/s²，Carrier 均为 0.098800。三次角向最小余量分别为 0.225216、0.212881、0.218433 rad/s²。接续 r0/t1 和 r2/t2 在 Physics 4530、4760 有原业务交接，重新检查任务号、measured_envelope 和原当前几何通过；更早到站后会遇到的同伴、关节状态及新接续时间仍待实测。

五路线性加速度的 Carrier / AGV 解码峰值依表序分别为 0.205943557 / 0.205943599、0.208121190 / 0.208121195、0.201841866 / 0.201841834、0.203025392 / 0.203025269、0.202916506 / 0.202916527 m/s²。

五路总目标由 13594 降至 6089；r0 的两段从 7115 减到 3186 个目标。沿原提案、D12、离站、定位、Release 时序的团队条件估计为 5544 拍、46.2 s，较 9456 拍少 41.4%，预计 owned 约 53.1 分钟。原 78.8 s、5404.750 s 是实际基准。本次五路各一次顺序编译，原档合计 33.96 s、新档 15.52 s，逐路计时见 JSON；路径缩短导致工作量也减少，不能用两次总时长差单独归因于 D。生产编译沿用既有四套数列，多做常数个峰值比较和一次不可变包拷贝；Full 独审增加每路一次独立线性归约。走每拍控制时没有新增全路扫描。

## 验证与历史兼容

- 原 H r1/t2 的同哈希序列在旧加和下仍为 **0.107139920 > 0.1**，原 R1 修正仍为 **0.088741000 < 0.1**。新 D 另外约束实际首包跳变。为各首运注入 0.001 m/s 残余或上一拍 receipt 均被拒；把 D 的整路上限改回 0.10 也被真实新包拒绝。
- 对首路篡改一个内点 1 mm、错移 M0 1 mm、尝试重新开启矩阵写权限，均被相应身份/存储检查阻止。候选 actual yaw 守卫在相邻源 CPU 替身上区分 0.25 与 0.36 rad/s；人为构造的速度突变仍触发 fresh 实际加速度门。父子记录混用另一 yaw 值时拒绝。
- M3 与 M10 检查同一个解析器的 3/10 个实例查找；十个正式 Slot 对象具有独立身份，一个 slot 的计划不会写入另九个。原 Full 三机器人有各自输入、起点、计划和源，M10 证据限于配置/slot。历史正式场景和几何仍有 M3 边界，本轮没有创建十机物理场景。
- surface Full / Lightweight 冻结、JSON 往返、子工厂重建，bounded on-policy 配置往返，run-owned 场景缓存二次恢复均通过。新档实际目标和源经 Lightweight 写入临时压缩块、封口、重新解码核对。另以历史 S3-C Full、S4-B-V Full 前缀和 Lightweight 回合的原 preflight 执行 offline_review，分别恢复原 Full/Full/Lightweight 及 0.04 档。
- 定向回归分进程执行。原记录/恢复/bridge 共 **34 方法、6 子例**，原平面合同/加速度诊断共 **26 方法、70 子例**；新配置测试 **7 项**。另与既有 mobile Native 数学守卫合并复测，共 21 项、27 子例通过，该组仅运行 CPU 测试。检查覆盖 Complete、受控无数据 Release、failed-pair、重新 Claim、D12、Actor/Collector/Critic 槽和记录模式；真实 Camera 采集与 OFF 交付证据来自旧 Native。初次把两组同进程收集时，数值测试的 CPU-only 导入守卫与 Collector 的 torch 导入互斥，分进程复测通过。轻量封口 CPU 夹具最初漏传既有 probe 字段，补齐真实记录格式后写读通过。

### 表三　维护方式

|操作|旧生产方式|新档方式|
|---|---|---|
|改参考线速、yaw、加速度|工作 JSON 与若干硬编码消费者分别核查|改一份共享 JSON；编译、上限校验与审阅读同一冻结内容。参考值可低于独立实际能力。|
|改输入能力或实际 yaw 守卫|多个生产消费者分别持有限值|改相应显式字段，包输入与 actual guard 各自消费；历史模型比较和实测起步仍独立。|
|生成时长、包数、路线资源、每拍增量|原 quintic，部分容量沿用历史 0.15|由 h、折线、角度、工作档及场景尺度派生，零手工路线 ticks。|
|增加同构实例|R5-B 映射中逐台列 r0/r1/r2|一份 shared work，无需更改运动数值或 Python。实例状态、站点、几何与团队能力仍须由实际场景提供。|
|独立审阅与训练记录|旧 G 与原始 readback|Full 从原始源和包复算；Lightweight 从冻结身份和实际采样报告。每个 reader 无需维护第二份候选阈值。|
|回退|原稳定 S3 / S4-B-V|下一次运行省略新档选择，按历史 G 和原 0.04/0.15 执行；原始档案保留。|

**配置调整实例。** 把候选文件复制为实验输入，只将 `carrier_acceleration_m_s2` 改为 **0.15**；其余字段包括输入上限 0.22 与 actual yaw 守卫保留。实际 CPU 工厂按此配置编译 r0/t0，包数 **1272→1469**。无需编辑 Python 或给机器人分配单独的参数，变体仅用于验证配置可调。历史 R5-B 配置仍由原读器解释。以下 PowerShell 只产生独立配置副本。下次有授权时使用同一入口的 `--carrier-motion-profile` 选择它；本轮候选仍是 0.20 档。

```powershell
$carrierVariant = Get-Content scripts/environments/configs/cr12_carrier_direct_v1.json -Raw | ConvertFrom-Json
$carrierVariant.carrier_acceleration_m_s2 = 0.15
$carrierVariant | ConvertTo-Json | Set-Content -Encoding utf8NoBOM logs/scan_assignment/20261130_s4_c_r2/variant_015.json
```

## 复核与下一次 Native

在仓库根目录 `E:/Project/IsaacLab_HARL` 可运行以下 CPU 命令。路线脚本使用本机既有的历史 Full 短窗与配置。其余回归按进程分组。

```powershell
& C:/isaacenvs/isaac45_harl/python.exe -B logs/scan_assignment/20261130_s4_c_r2/repro/verify.py
& C:/isaacenvs/isaac45_harl/python.exe -B -m pytest -q -p no:cacheprovider source/isaaclab_tasks/test/test_cr12_carrier_direct_profile.py
& C:/isaacenvs/isaac45_harl/python.exe -B -m pytest -q -p no:cacheprovider source/isaaclab_tasks/test/test_cr12_s4b_recording.py source/isaaclab_tasks/test/test_cr12_s3b_recovery.py source/isaaclab_tasks/test/test_cr12_multi_robot_bridge.py
& C:/isaacenvs/isaac45_harl/python.exe -B -m pytest -q -p no:cacheprovider source/isaaclab_tasks/test/test_cr12_acceleration_diagnostic_contract.py source/isaaclab_tasks/test/test_cr12_task_station_planar_contract.py
```

**建议后续单次 M3/N4 Lightweight 完整代表回合，需另行授权。** 沿用 S3 受控定位期限、初轮 [0,2,3] 和后续 [1,null,2] 提案，不固定实际绑定切换时钟。观测真实三原点峰速/加速度及 FD 分相位数据、首包/下一拍、挂载误差、转向/角点、关节持姿、停车漂移、Station、实际几何及禁触，核真实 Scanner 定位与采集、OFF/交付、无数据失败及 Release/failed-pair/接手、D12、奖励、终态和 owned wall。若变速改变同伴占位或业务顺序，应报告观察结果。重点待审的是 0.22 输入能力、0.35 实际 yaw 和保持旧 FD 门后正常加速段的表现。以下是候选命令，本轮未执行或排队。

```powershell
& C:/isaacenvs/isaac45_harl/python.exe -B -X utf8 scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/s4_c_r2_native/lightweight/attempt_01 --surface-input scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json --carrier-motion-profile scripts/environments/configs/cr12_carrier_direct_v1.json --surface-horizon 14400 --surface-request-wall-s 14400 --surface-owned-wall-s 25200 --recording-mode lightweight
```

|辅助证据|定位与范围|
|---|---|
|[CPU 路线验证](../../../../../../../../logs/scan_assignment/20261130_s4_c_r2/repro/verify.py) · [实际结果](../../../../../../../../logs/scan_assignment/20261130_s4_c_r2/routes.json)|原/新包、峰值、起步、续运、负例、配置变体、冷热恢复及双模式工厂。|
|[候选配置](../../../../../../../../scripts/environments/configs/cr12_carrier_direct_v1.json) · [共享配置测试](../../../../../../../../source/isaaclab_tasks/test/test_cr12_carrier_direct_profile.py)|合法数值、冻结及十个同构 ID 的配置层检查。|
|[历史 H/R1 数据](../../../../../../../../logs/scan_assignment/20261130_s4_c_q1/lineage.json) · [历史基准](LIFECYCLE_MRTA_S4_B_V_NATIVE_COMPUTATION_AND_LIGHTWEIGHT_VERIFICATION_REPORT.md)|旧首错与旧实际动态恢复；新档的真实运动尚待运行。|

本轮没有启动 App/Kit、推进 Physics、创建正式 attempt、训练、更新或写 checkpoint。未修改资产、Force Drive、Camera、Reward、D12 或生命周期算法；未安装依赖或执行 Git 写操作。原 ±8 m 域、当前施工场景与实体能力的边界继续有效。
