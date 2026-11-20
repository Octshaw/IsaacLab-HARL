# S3-C2-N25 单 CR12 原生双目标驱动响应隔离实验

日期：2026-11-20，Asia/Shanghai。工作区：`E:\Project\IsaacLab_HARL`。**唯一 App 已执行，720 个实验区间全部完成；位置正侧偏差与较小的 q/dq 跨步差异在单机自然初态中出现。尚无实际饱和证据，不修改正式控制。停止等待 GPT 审阅。**

## 1. 结果与证据范围

| 项目 | 本轮实际结果 |
|---|---|
| Native App | 1，构造正常，无预热、重启、补跑 |
| 完成 Physics | **722 = 初始化 1 + A120 + B480 + C120 + 原关闭链 drain 1**；未超722上限 |
| 墙钟 | Native所属进程资源 **93.187 s / 1800 s**；PLAY **65.078 s**；不含事前CPU准备及事后报告 |
| 源状态与命令 | 721个合法样本，720对position/velocity提交；全部独立数值对应通过 |
| joint_3位置 | 720/720实验样本均 actual > active target；最大超前 **0.007341780 rad**；终点仍 **0.007115811 rad** |
| 跨步关系 | dq与独立body角速度最大差 **2.718e-8 rad/s**；q差分与边界dq有差别；未复现N21末段0.13rad/s量级分离 |
| 实际drive饱和 | **UNKNOWN**。代理从未超过30Nm，但代理既不能证明饱和，也不能证明无饱和 |
| 首错 | 无运行时来源／关节／命令／几何／接触首错；720步正常完成 |
| 后处理问题 | 监督器保存结果后，最终ledger字段缺失触发KeyError，自身实际退出码1；已离线补齐兼容字段和completion记录，保留原异常 |
| 关闭 | timeline.stop调用及返回、STOPPED、source cleanup、sidecar关闭均有记录；Native所属进程均自然0退出，无强杀、无残留；App.close返回NOT_OBSERVED |
| 项目状态 | 不表示三首请求完成、N50成功、C2完成或C3 Ready；训练／optimizer／checkpoint／Git写操作均0 |

正式独立审阅为 `attempt_01/independent_drive_review.json`，只对本轮15,255,552字节短trace执行一次，`verified=true, complete=true, errors=[]`。后续统计与图仅解释该审阅及同次记录，不再启动Native，不重审N21的4GB raw。sidecar为6,844,934字节；无扫描图片、视频或MRTA样本。

## 2. 隔离场景与原M3的差别

通过原 `author_mounted_world` / `author_mounted_instance` 建立 `/World/CR12`、`/World/CR12Carrier` 及原mount。保留浮动articulation、真实carrier cube、地面、10个原CR12碰撞体、自碰撞、原过滤关系与配置。没有把根部改为world-fixed，没有调用实际q/dq状态setter，没有载入历史途中状态。

原r1 author的AGV初始世界位置为 **(-4.72893981915084, -0.08516060375725922, 0.053)**、yaw=0。直接证据为N24保存的N21初始化Stage投影：原journal sequence10、bytes[98389,2366794)，`/World/CR12_1/agv.pose_w`；本轮输入与其一致，详见 `repro/author_pose_reference.json`。这不是任务停车位置，也不是N21 Physics3950运行中位置。命名改为真实单机 `/World/CR12`，不伪造其他机器人或任务身份。

其他两台机器人和N50工件未author。本轮无运输、扫描、Camera对象／render product创建，无Claim、receipt、terminal、Horizon ACK、Reward、D12、Collector或HAPPO。GUI本身的透视视窗及启动扩展加载不构成扫描Camera实验。

单机只使用适用的原关节、root/mount/FK、几何及接触检查。非相邻自碰撞细化与carrier盒体细化复用已有配置及缓存；其配置中的历史profile/scenario标签只选择已有几何定义，不表示运行M3任务。未构造不存在的peer检查。单机没有工件及其他机器人接触，因此本轮结果不能排除完整M3的负载／接触因素。

## 3. 实际模型、配置与驱动

固定解释器 `C:\isaacenvs\isaac45_harl\python.exe`，Isaac Sim 4.5，GUI/DX12、GPU0。console中的实际selected扩展为 `omni.physx-106.5.7`、`omni.physx.tensors-106.5.7`、`omni.physics.tensors-106.5.7`；另有旧106.5.3注册项，不能把注册项当实际选用版本。

| 实际设置 | 观测 |
|---|---|
| 场景／单位 | `/World/physicsScene`；m、Z-up、120Hz；Asynchronous |
| Physics | GPU dynamics=true，broadphase=GPU，TGS；position/velocity iterations=8/2 |
| 重力 | Stage 9.8100004196167 m/s²；各刚体disableGravity=false |
| frontend | 一个NumPy Tensor simulation view，CPU device ordinal=-1；**不等于CPU PhysX** |
| Fabric/readback | Fabric=false；suppressReadback=false；原合法source边界同步 |
| articulation | 7个body、6个命名关节；原mass/COM/inertia；总质量82.8603663444519kg |
| sleep/self collision | 复用原sleep-off意见，enabledSelfCollisions=true |

实际参数由原Native public getter读取，原配置一致性检查通过，没有临场改参。

| Native数组（joint_1…joint_6） | 值 |
|---|---|
| Kp | [200, 4000, 2000, 200, 1000, 150] |
| Kd | [20, 550, 166, 12, 37, 7] |
| maxForce / Nm | [20, 60, 30, 10, 10, 5] |
| maxVelocity / rad/s | 六轴均0.20000000298023224 |
| friction / armature | 两数组均六个0 |
| limits / rad | joint_2 ±2.967099666595459；其余 ±3.054299831390381 |

Stage实际joint_3为angular **force** drive，stiffness=34.906585693359375、damping=2.8972465991973877（Stage角度单位），maxForce=30、maxJointVelocity=11.459156036376953°/s。Native读回为Kp=2000、Kd=166、maxForce=30Nm、约0.2rad/s，延续N24已确认的单位链。

| 核心资产 | 本轮冻结SHA256 |
|---|---|
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/cr12_fixed_lift0.urdf` | `7d634068fe6766828811a69d3741dab7d4be67196be2ae1dac2344b004cb0fc9` |
| `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/derived/fixed_lift0_v1/usd/cr12_fixed_lift0.usd` | `c4e055af6761c0320fad4d560b35dd3529d620b86fbb508b0fa7ea18054a2d29` |

USD的base/physics/sensor层、原质量配置、网格及安装源码均在preflight对应映射中。本轮冻结176个静态本地依赖、22个安装源码、30个CR12相关资产；这些依赖身份不代表运行了其所有功能。原M3入口、模型、参数、N50 CSV及能力配置未改。

## 4. 目标来源、初态与量化

v_ref准确取自N24 `drive_analysis.json` 中r1/Physics3950对应的上一已提交目标；原commit为Physics3949，journal sequence **798977**，bytes **[3975577184,3975588631)**。完整六轴值为：

```text
[0.00010789604857563972, 0.021364688873291016, 0.04175305366516113, -0.001914873719215393, -0.06555318832397461, -0.017169713973999023]
```

本次Physics1的position和velocity target均为六个0，沿用真实target getter。实际q与dq并非人为置零：

```text
q_initial  = [-3.504705091472715e-05, -1.4268116501625627e-05, 3.08088528981898e-05, -5.3298805141821504e-05, 0.00020040330127812922, 0.0001642973511479795]
dq_initial = [-0.005866522900760174, -0.003326698672026396, 0.006649093236774206, -0.007270633243024349, 0.03381092846393585, 0.023396432399749756]
```

A120保持本次初始目标。B480采用用户给定120/240/120余弦升速／平台／降速权重，sum(w)=360，DT_math=1/120；位置目标以float32量化，速度目标由最终量化位置与上一目标差分后再转float32，不使用独立解析速度。最终净推进量为3*v_ref。C120保持终点，速度目标全0。CPU对全部480个运动目标独立标量公式逐个比对一致；Native再逐个核对真实setters与readback。

本次读取q/dq使用实际Physics时钟DT_native=**0.008333333767950535s**；离线q差分用相邻completed_time之差，不以墙钟或数学1/120替代。

原0.035rad command-actual上限、0.00125rad相邻命令边界、关节限位与余量、实际状态／速度条件均保留；不clip、不降速、不强制归零、不新增力矩或诊断失败阈值。有限实验步数和1800秒仅为本实验资源安排。

## 5. 生产入口、CPU准备与运行

新增独立入口与测试，原M3生产文件未编辑：

- [run_cr12_isolated_drive_probe.py](../../../../../../../../scripts/environments/run_cr12_isolated_drive_probe.py)
- [_cr12_isolated_drive_probe.py](../../../../../../../../scripts/environments/_cr12_isolated_drive_probe.py)
- [supervise_cr12_isolated_drive_probe.py](../../../../../../../../scripts/environments/supervise_cr12_isolated_drive_probe.py)
- [_cr12_isolated_drive_supervision.py](../../../../../../../../scripts/environments/_cr12_isolated_drive_supervision.py)
- [test_cr12_isolated_drive_probe.py](../../../../../../../../source/isaaclab_tasks/test/test_cr12_isolated_drive_probe.py)

实现复用原mounted scene/provider、`SequentialLegacyRuntime`合法串行owner、原CommandIntegrator检查、原targets getter/setter及commit、N22 `TrackingDiagnostic` v2 owner/close/finally、原Windows Job监督器与原关闭链。只添加有限目标序列与紧凑记录，不另建Physics watchdog或进程框架。

App前5项定向CPU测试通过，使用精确六轴v_ref：720个区间／float32数学／原命令边界；真实owner-provider接口顺序及721次同步；诊断开关的语义提交一致；读回失败不commit；0.035原拒绝与无MRTA输出。另通过3边界独立reviewer fixture、480运动目标独立公式、early_preflight、真实参数校验与DX12启动参数检查；均未导入或构造AppLauncher来预热。CPU响应fixture是解析假响应，不冒充原生物理或真实actual条件通过。

准备期修正了CPU fixture目标缓冲保持、诊断比较中不应比较分配地址，以及可选force getter不可污染正式adapter失败锁的问题。正式测试通过后才冻结和启动，未消耗额外App。可选受力读取复用当前owner和时钟，不增加同步或Physics，异常仅禁用可选诊断。

运行目录：`logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/attempt_01`。监督器实际命令：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/supervise_cr12_isolated_drive_probe.py --output E:\Project\IsaacLab_HARL\logs\scan_assignment\20261120_s3_c2_n25_isolated_drive --attempt 1 *> logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/supervisor_console.txt
```

实际target完整Windows命令行（`command.json`原记录）：

```text
D:/miniconda3/Scripts/conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl C:\isaacenvs\isaac45_harl\python.exe -u -X utf8 -B scripts/environments/run_cr12_isolated_drive_probe.py --output-dir E:\Project\IsaacLab_HARL\logs\scan_assignment\20261120_s3_c2_n25_isolated_drive\attempt_01 --preflight E:\Project\IsaacLab_HARL\logs\scan_assignment\20261120_s3_c2_n25_isolated_drive\attempt_01\preflight.json --case-id ISOLATED_CR12_DRIVE --device cpu --enable_cameras --info --mobile-startup-diagnostics "--kit_args=--/app/userConfigPath=E:/Project/IsaacLab_HARL/logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/attempt_01/private_config/user.config.json --/app/window/scaleToMonitor=false --/app/window/dpiScaleOverride=1.0 --/app/window/x=64 --/app/window/y=64 --/app/window/maximized=false --/persistent/app/window/width=1440 --/persistent/app/window/height=900 --/persistent/app/window/maximized=false --/exts/omni.kit.viewport.window/startup/disableWindowOnLoad=true" --run-role ISOLATED_CR12_DRIVE
```

`--enable_cameras`是旧GUI入口要求的扩展加载参数，本轮没有任务Camera构造或采集调用。沿用可用GUI模式，不为性能改dt、solver或碰撞。冻结preflight SHA256：`2ce1edc9152402a9e845ddd160db5876859a7f28819b82dfa2c01178cfc5453c`。16:30:08预留唯一slot，target PID42772；构造约3.969s开始、15.875s App ready、25.109s PLAY开始、90.172s请求停止；所属进程收尾完成于93.187s。App=1、remaining slots=0。

## 6. 六轴提交与反馈对应

| 关节 | 最终active position / rad | 最终actual / rad | 最大abs(target−actual) / rad | 最大abs(vtarget−dq) / rad/s |
|---|---:|---:|---:|---:|
| joint_1 | +0.000323688 | +0.001691970 | 0.001608617 | 0.005866523 |
| joint_2 | +0.064094067 | +0.070781015 | 0.006929569 | 0.005559389 |
| joint_3 | +0.125259161 | +0.132374972 | 0.007341780 | 0.013326709 |
| joint_4 | -0.005744621 | +0.000625403 | 0.006551439 | 0.009513526 |
| joint_5 | -0.196659565 | -0.194304690 | 0.002435282 | 0.036565039 |
| joint_6 | -0.051509142 | -0.051632386 | 0.000444933 | 0.023396432 |

初始化Physics1读目标；每个区间开始前成功提交下一目标。A对应完成Physics2…121；B为122…601；C为602…721。独立审阅核对720个唯一commit、generation0→720、下一边界active引用上一clock、float32六轴输入／读回相等及阶段切换。第721边界仅seal，无第721次新joint commit。第722为原stop路径的late callback，记录pre/post与`late_legacy_no_target`，不读新状态、不写新目标。

因此722个完成Physics中，**有q/dq的源样本为1…721；第722仅有收尾时钟，无额外q/dq样本**。这是沿用原seal后禁止getter的边界，不用重复／插值样本补齐，也不声称有722份反馈。

Native API实际计数：update_articulations_kinematic=721，q getter=dq getter=721；position/velocity setter各720；两target getter各1442（初始化、边界和提交后原读回）；固定carrier target仅1。没有第二同步、PRE读、实际q/dq状态setter或主动额外Physics调用。原源create/tensor_start各1。所有已有source/actual/geometry/contact检查通过，forbidden pair观测最大力为0N。

继承的旧四callback专用字段 `probe_evidence_complete=false`、`target_attempts=0` 不作为本轮单机序列判据；它们不代表720对关节目标没有提交。实际判据为独立单机状态、API计数及review。没有伪造旧M3或旧probe资格为true。

## 7. joint_3位置、速度与跨步差异

![joint_3本次真实短序列](N25_joint3_response.png)

图只绘制本次实际记录及q差分，分界为实验1s、5s；不是Camera捕获，也不是N21历史轨迹回放。

| 阶段 | 样本数 | actual−target最小→最大 / rad | 阶段末actual−target / rad | e_v最小→最大 / rad/s |
|---|---:|---:|---:|---:|
| A | 120 | +0.000103428 → +0.002293746 | +0.002148914 | -0.013326709 → +0.000880166 |
| B | 480 | +0.001937748 → +0.007341780 | +0.007212266 | -0.002507087 → +0.001089536 |
| C | 120 | +0.007095933 → +0.007205069 | +0.007115811 | -0.000267787 → +0.001299865 |

INIT已见q3=+0.000030809，A的全部120样本在目标正侧，即**vtarget=0时已出现正侧偏差**。B在正侧运行，最大0.007341780；并非逐步严格单调增长。C偏差由约0.007205降至约0.007116，小幅回落而未在这一秒收敛到0。正侧持续不等于不受限发散。

速度方面，B的e_v最低−0.002507087rad/s；C末dq=+0.000155485、vtarget=0。边界瞬时dq与区间平均q差分不能数学上预设相等。本轮观测到B中 `(q[n]−q[n−1])/actual_DT − dq[n]` 范围 **[−0.000217969,+0.001279773]rad/s**；A含起步加速时范围[−0.001435770,+0.000440215]，C范围[−0.000233168,+0.001020514]。

独立body角速度由原native link COM twist取得。使用 `R_W_link2 * joint3_axis` 投影link_3−link_2角速度，最大dq3差仅 **2.7176e-8rad/s**。相邻link相对姿态SO(3)差分与q3差分最大差 **5.5702e-5rad/s**；支持位置增量侧的独立表达，但有float32 pose量化与有限差分误差。

例如最后Physics720→721，q3差分和body相对旋转差分均0；前后dq3分别+0.000155773、+0.000155485，当前body角速度投影+0.000155484526。因此同类“位姿增量与边界速度不完全一致”的表达出现了；**幅度远小于N21末段，不足以把一般离散采样／solver行为定性成相同异常根因**。没有PRE同步前getter、子步速度轨迹或实际drive torque，原因仍UNKNOWN。

## 8. 受力代理及与N21/N22比较

`proxy3 = 2000*e_q3 + 166*e_v3`，严格标记 **DIAGNOSTIC_PROXY_NOT_ACTUAL_DRIVE_TORQUE**。本轮范围约[-14.742342,-1.165367]Nm（含INIT；精确逐行数值见review），0个样本绝对值超过30Nm。外部actuation输入为0；solver projected joint force的joint_3范围[−7.866019,−0.275832]Nm。projected joint force并非独立PD输出，不能直接作为饱和标志。

| 比较 | N21/N22原M3 | 本次单机 |
|---|---|---|
| 起点 | 长程M3途中高构型；未移植其状态 | 自然初始化，真实getter |
| 目标历史 | 原真实MRTA执行轨迹 | 仅借用3949提交速度方向，构造新的短序列 |
| 位置正侧 | r1后段明显，原4018触发0.035rad命令条件 | 持续正侧，最大约0.00734rad，原检查未拒绝 |
| dq与body角速度 | r1最大差约9.6781e-8rad/s | 约2.7176e-8rad/s |
| FD−dq | r1/4018约−0.133545rad/s | B范围约−0.000218…+0.001280rad/s |
| 受力代理 | r1/4018约−100.963Nm，仍不等于饱和 | 本轮abs最大约14.742Nm，仍不证明实际无饱和 |
| 接触环境 | 三机、工件、运输与原任务约束 | 单机、ground/carrier/self形状；无工件／其他机器人 |

不对不同Physics时钟逐值对齐。本轮证明正侧偏差无需完整M3任务链也能出现；不证明N21严重超前的唯一根因、负载无关或问题已解决。

## 9. 关闭、监督器尾部异常及离线修正

| 事实 | 状态及来源 |
|---|---|
| timeline.stop调用／返回 | result两字段true |
| STOPPED | entry_trace `simulation_stopped`、raw `source_STOPPED_cleanup`；runtime pending=0 |
| source cleanup | result `source_cleanup=OBSERVED`、`source_on_shutdown_returned=true` |
| diagnostic | 723记录（配置1+源样本721+close1）；flush_returned/file_close_returned/file_closed=true，errors=[]；N22 v2 |
| Camera release | NOT_APPLICABLE；没有任务Camera |
| App.close开始边界 | startup_diagnostics sequence11 / console `app_close_begin`观察到；result的app_close_started=false是调用前保存快照，不能据此说未执行关闭 |
| App.close返回 | NOT_OBSERVED；post_close_clock_evidence=UNKNOWN，不补造返回 |
| Native target／Conda | exit0；42个所属进程identity及held-handle退出记录，全部自然0 |
| 强杀／残留 | false／[]；force_events为空；事后命令行定向查询无本组Native进程 |
| Physics Stop范围 | 原STOPPED合同 `simulation_stop_status=PASS`；独立close后原生时钟未采样，`PHYSICAL_STOP=STOP_UNCONFIRMED`；无残留不替代此证明 |
| 监督器自身 | 实际exit1；不是target或PhysX首错 |

监督器已保存全部退出事实、`supervisor_result.json`和唯一数值review，随后共用尾部ledger代码读取缺失的 `init_qualification`，触发KeyError；第二个同契约字段 `target_pose_protocol_qualification` 也缺失。原supervisor JSON提前写入的expected `supervisor_exit_code=0` **不等于实际退出码**，必须连同console异常解释。

在Native结束后，只给本轮新增的supervision outcome补两个false旧资格字段，新增一个定向CPU回归（pass）。不改数值review、控制、资产或原监督器。运行时使用的supervision源码原字节先保存为 `repro/_cr12_isolated_drive_supervision_native_frozen.py`，SHA与preflight完全相符；原preflight/raw/result/supervisor_result/独立review不重写。

`complete_ledger_offline.py` 仅在原reserved→process_created之后追加completed；记录actual supervisor exit1、saved exit0、native_sequence_complete=true、advance_allowed=false及milestone STOP。原slot保持已消耗，App新增0、Physics新增0。旧监督器字段的兼容修正不声称经过第二次Native验证。因这一明确的运行后修正，当前新增supervision/test文件与本次冻结hash有差异；原M3源码及历史冻结文件无差异。

## 10. 下一步及约束净增量

**目前没有足够证据修改正式PD、限幅或控制算法。** A阶段速度目标为0已出现正侧偏差，C阶段低速残留稳定偏置，说明不能仅归咎于非零velocity feedforward。负载／重力与位置修正相关是待验证解释，不是结论。

最值得下一次独立审阅的单变量对照：在同一隔离场景、相同自然author起点、同一目标序列、相同驱动与solver下，**仅将重力设为0**，比较A的自然偏置、C的静态残留、B的FD−dq差异。该建议会改变实验物理条件，需新的明确授权；本轮不实施、不新增selection、不启动第二App。若仍需验证非零velocity target作用，应另开独立对照，不能同时改重力与速度目标。

约束净增量0：未修改正式阈值、速度/力矩门槛、0.035、强制回零或Camera等待。未扩展MRTA、Pair、能力、N50任务或研究贡献。单机实验完成不改变C2三首请求0/3的历史状态，不进入C3。

## 11. 交付验证、历史保留与辅助证据

运行前5项CPU通过；运行后仅针对尾部兼容修正再做1项CPU测试。新增Python AST、`git diff --check`、报告链接／图片路径、导航原文保留及HEAD/branch/index只读对照结果见delivery_checks。运行源冻结验证在Native结束时为true；后续改动按第9节明确区分。

HEAD仍为`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`、branch main；不覆盖原dirty工作树。N21–N24报告与证据保持；最终交付检查首次执行时，脚本误将基线的`sha256: null`当作已有hash，导致对N21的4,072,526,927字节raw完成一次全文hash后断言失败（digest值未保存）。**这违反了本轮不重复全文hash历史大raw的约束，明确记录为范围偏差。** 没有JSON解码、修改或覆盖该raw。随后将判断修正为仅非null的预存digest才参与hash，对大raw仅核对size/mtime；未再次全文hash。保留原TASK_PROGRESS／REPORT_INDEX正文，只前置本轮摘要。没有安装依赖、外部包修改或Git写操作。

| 结论／检查 | 证据 | 用途与限制 |
|---|---|---|
| 冻结输入／真实命令 | [preflight.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/attempt_01/preflight.json)、[command.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/attempt_01/command.json) | 当前Native实际身份；运行后两字段修正另记 |
| 历史author／六轴方向 | [author_pose_reference.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/author_pose_reference.json)、[input_identity.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/input_identity.json) | 直接引用N24已有提取，无历史raw重解码 |
| CPU与入口 | [cpu_result.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/cpu_result.json)、[entry_cpu.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/entry_cpu.json)、[prepare_cpu.py](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/prepare_cpu.py) | CPU接口与数学，不是物理响应证明 |
| 一次正式审阅 | [independent_drive_review.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/attempt_01/independent_drive_review.json) | verified/complete，active对应与量化；非实际力矩测量 |
| 原生小型序列 | [probe_trace.jsonl](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/attempt_01/probe_trace.jsonl)、[drive_diagnostic.jsonl](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/attempt_01/drive_diagnostic.jsonl) | Stage seq9、参数seq26、初态seq27；Physics1…721反馈，722仅drain |
| 原生／关闭事实 | [result.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/attempt_01/result.json)、[supervisor_result.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/attempt_01/supervisor_result.json) | 原始保存不修改；supervisor实际exit1须结合console |
| 尾部错误及离线补记 | [supervisor_console.txt](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/supervisor_console.txt)、[postprocess_repair.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/postprocess_repair.json)、[app_ledger.jsonl](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/app_ledger.jsonl) | 不将预写exit0覆盖实际exit1；不得复用slot |
| 统计／图 | [native_summary.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/native_summary.json)、[summarize_native.py](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/summarize_native.py) | 同次审阅的统计呈现；proxy非真实drive torque |
| 运行时源码 | [frozen supervision snapshot](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/_cr12_isolated_drive_supervision_native_frozen.py) | 兼容修正前原字节，与preflight hash匹配 |
| 最终保护检查 | [delivery_checks.json](../../../../../../../../logs/scan_assignment/20261120_s3_c2_n25_isolated_drive/repro/delivery_checks.json) | 历史、AST、links、index、差异边界 |

上述logs材料受既有ignore规则影响，仅本机可取；新增源码／测试不依赖某日AgentRead脚本，复现仍需既有资产与本地原配置来源。没有新增全局索引或打包历史数据。
