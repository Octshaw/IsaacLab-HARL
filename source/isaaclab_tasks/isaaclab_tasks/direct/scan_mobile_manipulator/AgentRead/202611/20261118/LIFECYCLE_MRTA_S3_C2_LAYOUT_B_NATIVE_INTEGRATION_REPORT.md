# S3-C2 Layout-B Native Integration

日期：2026-11-18。授权：用户附件 `ab680feb-fe06-49be-a246-8f2bba8f5c12`。本报告记录本轮实施及一次实际 App 尝试，不修改先前设计、R1–R3-C、C1/C2 报告。

## 1. 结果与证据边界

**S3_C2_LAYOUT_B_NATIVE_INTEGRATION_CPU_PASS；Native 集成验证仍未完成。**

生产入口、三机资源、Layout-B 场景、50 项成像目标、运输合同和 Probe 的原 Authority/Reward/有界 Collector 接线已实施。最终当前源码的 25 项定向测试通过；另有先前的 M2/Camera/有界 History 回归记录。CPU USD 组合验证通过。

唯一一次正式 Native App 尝试在 **App 构造期间**失败：D3D12 记录 `createSwapchain failed. Width: 120, height: 0, Format: 9`，随后 Content Browser UI 初始化栈出现 access violation，目标进程退出码 `3221225477 / 0xC0000005`。没有 `app_ready` 或 constructor return，没有进入项目场景创建及 D12。不能由此判断三机物理场景本身通过或失败；零高度窗口的原因仍为 UNKNOWN。

| 证据分类 | 本轮结果 |
|---|---|
| SCENE_CONFIG_CPU_PASS | PASS：真实 USD 资产组合、工件几何、身份和数值合同；没有 App/PhysX 仿真 |
| THREE_ROBOT_NATIVE_INITIALIZED | NOT_ESTABLISHED |
| THREE_CAMERA_NATIVE_INITIALIZED | NOT_ESTABLISHED |
| M3N50_NATIVE_D12_PREFIX_PASS | NOT_ESTABLISHED |
| NATIVE_CAMERA_CAPTURE_PASS | NOT_ESTABLISHED |
| NATIVE_TASK_COMPLETE_PASS | NOT_ESTABLISHED |
| BOUNDED_HAPPO_NATIVE_TRAINING_NOT_EXECUTED | 本轮未执行任何 Native 学习更新 |

App 尝试额度 **1/1，剩余 0**。停止，不自动重试或进入 C3。

## 2. 起点 Git 与文件范围

起点 `main`，HEAD `c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，index 空；16 个 tracked dirty、24 个 untracked。记录和原始 diff 在 `logs/scan_assignment/20261118_s3_c2_layout_b_integration/baseline.json`、`preexisting_work.patch`。HEAD/index 未变，没有 add/commit/reset/checkout/stash/clean/push。

本轮修改的生产文件（路径前缀 `scripts/environments/`）：

| 文件 | 用途 |
|---|---|
| `_cr12_layout_b_scenario.py`、`configs/cr12_layout_b_m3n50_probe_v1.json`（新增） | 明确版本的 E1/M3/N50、独立注册、全精度站位、三态证据、有限 Probe 请求 |
| `_cr12_layout_b_workpiece.py`（新增） | 原 OBJ 静态可见三角网格及 Collider；保持历史放置 |
| `_cr12_layout_b_profile.py`、`run_cr12_layout_b_probe.py`（新增） | 明确选择、预算及原 owned App 入口 |
| `_cr12_layout_b_collection.py`（新增） | 有界模型前向、原 Resolver/Authority、原 Reward Ledger、R3-A Collector；零更新 |
| `_cr12_shared_task_scenario.py`、`_cr12_multi_robot_fixture.py` | 保留 M2 默认；显式 M3/N50 有序身份与任务目标 |
| `_cr12_multi_robot_scene.py`、`_cr12_mounted_transfer_scene.py` | 三套实例、AGV/root/carrier 变换解析、三机两两几何及 Stage 拓扑 |
| `_cr12_multi_robot_native.py`、`_cr12_mounted_numpy_adapter.py` | 三个独立 articulation/carrier 子视图、公共时钟、各自源凭证、全部 peer 和工件 contact filter |
| `_cr12_arm_positioning_adapter.py`、`_cr12_multi_robot_control.py` | 显式场景的 r2 身份及读取预算；沿用控制器和原目标写入权限 |
| `_cr12_multi_robot_camera.py`、`_cr12_camera_capture.py` | 三套独立 Camera/Render Product、Probe request 身份、隔离和清理 |
| `_cr12_multi_robot_runtime.py`、`_cr12_multi_robot_bridge.py` | 原 Runtime 的三槽、50 task/no_claim、实际 Reward/Collector 及 C1 Horizon 接线 |
| `_cr12_planning_speed_margin_policy.py`、`_cr12_task_station_planar_contract.py` | 新场景量化域、同朝向/零移动运输、增益适用性和路线预算 |
| `_cr12_demo_spec.py`、`_cr12_gui_preparation.py` | 新的显式场景选择及冻结身份 |
| `_cr12_integrated_demo_supervision.py`、`_cr12_shared_speed_margin_supervision.py` | 新 Probe 输入及安装模型源码绑定；原结果评价规则不变 |
| `run_cr12_shared_speed_margin.py`、`supervise_cr12_shared_speed_margin.py`、`supervise_cr12_carrier_poisson_reference.py` | 新选择沿用现有进程所有权、单次尝试及 closeout |

另外修改 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_bounded_policy_history.py`，新增 `source/isaaclab_tasks/test/test_cr12_layout_b_integration.py`，新增本报告并在 TASK_PROGRESS/REPORT_INDEX 前置导航。

起点已有的 dirty/untracked 源码中，本轮仅继续修改 Bridge、Runtime、Bounded History；导航只增加当前条目。R1/R2/Returns/Update/Checkpoint、C1 既有修订和历史正文保留。最终文件列表、语法/Git/历史保护结果见 `logs/scan_assignment/20261118_s3_c2_layout_b_integration/final_audit.json`。

## 3. 场景、成像与任务身份

配置明确使用 **AGV link 的 World pose**：

| Robot | x / m | y / m | z / m | yaw / rad |
|---|---:|---:|---:|---:|
| r0 | 4.727599330996995 | -0.43497703531120246 | 0.053 | 3.141592653589793 |
| r1 | -4.72893981915084 | -0.08516060375725922 | 0.053 | 0 |
| r2 | -0.2633309557580921 | 2.703824482663661 | 0.053 | -1.570796326794897 |

Scene Builder 读取组合后的 root→AGV 关系，按目标 AGV 解析 root，再以实际 AGV pose author carrier 与固定挂载；不把同一坐标直接赋予不同原点。CPU 真实 USD 中当前资产的 root→AGV 为 I，实际 AGV 与目标矩阵逐项相同；这个结果来自读回。Carrier 的后续路线继续使用实际 `M0 = inverse(T_WCarrier) @ T_WAGV`，不假定 COM 等于 AGV。

OBJ `Model/aircraft_skin_with_frame.obj` 原单位 mm，scale=(.001,.001,.001)，rotation WXYZ=(1,0,0,0)，translation=(-1.709499729155,-.830778200625,-3.08981591797)。在 `/World/Workpieces/AircraftSkinWithFrame/Mesh` 将放置变换一次性烘焙到米制顶点，上层 Xform 为 I。26959 顶点、60664 面；静态 triangle mesh、非刚体、Collision enabled、approximation=none。保留原 `.002 m` contact offset / `0` rest offset，没有新增余量。

使用三角网格保留构件实际凹凸形状，代价是 PhysX cooking/接触处理成本高于盒或凸包；本轮没有增加复杂碰撞算法。CPU authored Collider 存在不等于 PhysX cooking 或真实接触已通过。生产 contact filter 纳入工件，但此次 App 没有运行到该代码。

源 World bounds 为 [-1.800000026705,-.842999997615,0] 至 [1.800000026705,.842999997615,2.36496630859]。USD float32 顶点 bounds 最大差 `8.392709016646904e-8 m`，作为量化观测，不新增几何成功阈值。

原 CSV `component_mesh_jittered_n50.csv` 不修改、不重生成。此前已追溯其语义为生成器 World 下的虚拟 Scanner look-at 视点，而非真实 Camera 测量。本次按已批准的成像解释显式登记 **T_WF=I、T_VC=I**；CSV 已为米制，不再次套用 OBJ 缩放或 base-center 平移。

复用 `_cr12_scan_task_input.py` 的 original viewpoint / desired Camera / execution Scanner / execution EE 分离。执行目标 `T_WS = T_WC_desired @ inverse(T_SC)`；同时验证 EE→Camera 组合，Camera Mount 与内参不修改。既有 `T_ES=Rz(135°)`，`T_SC` 为 `Rz(-90°)` 且平移 [0,-.29635580444,.2455]；`T_EC` 为 `Rz(45°)` 且平移约 [.209555198964,.209555198964,.2455]。

全部 task_id 保持 0…49、有序 taskset/hash，实际 NO_CLAIM=50；有界容量为 M_max=10、N_max=300，其 NO_CLAIM=300 由原 R2 codec 映射到实际 50。没有移动视点以迎合机器人。

| 源 | SHA256 |
|---|---|
| 原 CSV | f18ee898395e872037e93ff80659e6d480dc89b92460aee8da42bcbb7e2351eb |
| taskset | 5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e |
| 原 OBJ | 9e779f2cfddbb2e9a60691217d2abb7bb780ecb2f5661c666397c55bf6119dc7 |

## 4. 三机资源接线

每台 r 对应 `/World/CR12_r/agv` articulation、`/World/CR12_rCarrier` carrier、`/World/CR12_r/link_6/SingleViewCamera`、`CR12_Rr_Capture` 独立 Render Product 和独立 Runtime Slot/Adapter/session/binding/state。

源采集仍由单一 Physics owner 同步；一次公共 receipt 分成三个只能各消费一次的 share。精确身份和数组不别名检查扩展为三机；每台观察另外两台的 body/carrier，复用原 contact force 检查。两两候选检查由 1 对扩为 3 对，每对实际/中点/终点 9 种组合，共 27 种，仍不声称连续 swept collision proof。

CPU 用真实生产 TeamNative/Arm Adapter 构造器和独立合成 NumPy 设备端口验证三个子身份/预算/源 share；Camera 用原生产 owner 配合合成端口验证三个独立资源。CPU USD 拓扑为 24 rigid bodies / 21 joints / 35 colliders / 3 articulations / 1 physics scene。这些均不标为 Native initialized。

三台当前沿用同一 URDF/USD、PD、速度、IK 与 Camera 参数；per-robot adapter/session 已独立，未来可承接配置，但本轮没有实现或验证异构能力、能力 Mask 或独立 Reward。

## 5. 运输合同修复与约束净增量

旧 ±4 m 是原路线量化证明的输入域，既不是机械臂可达域，也不是 Stage 物理边界。新起点/50 站位坐标范围 x=[-4.839660706996995,4.825386006996994]，y=[-2.8369307959969943,2.7696741389969946]，z=.053。新场景独立采用 ±8 m 的 float32 证明域，保留旧 M2 的 ±4 m。

不删除量化证明：`e_q_new = e_q_old + sqrt(3)*2^-24*(8-4) = 8.261493719242448e-7 m`；沿用 h_native=.008333333767950535 s、L_max=.00051 m、E_obs=.00006100051 m 和 native FD allowance=.0017 m/s。原公式得到 planning_v_max=.08346660252462093 m/s；实际速度检查仍是原 `.1+5e-6 m/s`，角速度时间律仍 .15 rad/s，没有提高速度。

同朝向非零平移被允许；零位移/零转角复用原最小900步 hold轨迹及 station identity。旧中央非零线/角速度 witness 在新一般站位中只记录，不作为所有路线必须同时具有平移和旋转的条件。终点 translation/yaw gain 对零命令分量为 None（不适用），不除零、不伪造1；绝对 endpoint、station、真实源、速度/加速度、消费和停车检查保留。没有制造极小 yaw。

场景所有声明站位及起点的最大跨度加原 .0005 m station tolerance 为 9.66903764347068 m。按原 quintic 时间律和最坏最短转角 π 推导单路线最多26068 target packets；三机 carrier 资源上界为 **78204=3×26068**。首路线与 continuation 使用同一计算依据，不套旧3630/3413上限。

本 Probe 单独设 **H=24 business intervals=2 D12**、source cap=28、physics resource cap=32，目的仅验证前缀；不是承诺在0.2秒内走完路线。Probe collector K=2仅属此次采集窗口，正式训练 rollout K/config未改变。三机每台最多一个代表请求，合法 NO_CLAIM 保留，不要求三台均 Claim，不加 NO_CLAIM 次数上限。Camera 每台初始化30s合同不变，团队顺序初始化预算按3台累计。

新增的是显式场景/有序身份/来源 hash/Probe scope 等输入一致性校验。未新增 IK、Camera、可行性或 Task Failure 门槛；未改变 Authority/Resolver 仲裁数学、Reward 公式、HAPPO 算法、Checkpoint 格式或 Camera 安装参数。

## 6. Pair、Reward 与 Collector

配置保留全部150个 Pair 的三态：**49 SUPPORTED_CANDIDATE、101 UNDETERMINED、0 EVIDENCED_INFEASIBLE**。三态来自此前离线几何，不作为正式 static capability。

本轮只授权 r0→t0、r1→t1、r2→t2 的来源明确的代表请求；它们是可选动作，非强制分配。沿用原二值入口时，字段明确标注 `PROBE_ONLY_REQUEST_AUTHORIZATION_NOT_CAPABILITY`，formal_static_feasibility=None。其他147个 Pair 为本 Probe 不发出请求，不能据此变成物理不可行、Failed-pair 或训练/评估 Mask。三态配置与实际执行证据分开；此次 Native 没有新增 Pair 可执行证据。

Proposal 使用既有 R1/R2 bounded models 的 CPU 前向，seed=20261114，fresh untrained actors，deterministic；没有把 W1 拷贝成新场景性能结果，也未执行训练更新。原 mask/codec→EventProposalAdapter/Resolver→原 Authority→actual execution adapter 保持同一索引链。

实际 D12 admission/outcome 接入原 `Cr12TeamRewardLedgerV1`；由 ledger receipt 驱动 R3-A `BoundedHistoryCollector`，避免手工填奖励或重复提交。CPU 验证两次 ledger receipt、奖励 shape=(1,3,1)、两槽提交、零 Complete、末槽 TIME_LIMIT/一次ACK、零逻辑重置；重复 reward 和串错 r2 source identity 被拒绝。

Bounded History 增加显式 `terminal_without_reset`：仅最终 K 槽、全体 TIME_LIMIT、next_decision=None时允许；保留真实 terminal sidecar，尾部数值存储是零 sentinel且mask关闭，不伪造 reset publication/下一次决策。这里没有运行 returns、优化或 checkpoint 续训，不能据此宣称 fixed-K multi-episode ready。

## 7. CPU 验证与复现范围

解释器固定 `C:/isaacenvs/isaac45_harl/python.exe`，通过 `D:/miniconda3/Scripts/conda.exe run -p ... python -B`。没有安装/修改外部包。

最终检查入口：

```powershell
& D:\miniconda3\Scripts\conda.exe run -p C:\isaacenvs\isaac45_harl python -B logs/scan_assignment/20261118_s3_c2_layout_b_integration/prepare_cpu.py
```

**最终25测试 PASS，源码 before/after hash稳定**；报告在 `logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_layout_b/repro/cpu_observation.json` 与 `.txt`。包含新Layout-B四项、C1六项、M2 Native接口十项、原规划Policy三项、预算两项。上述准备脚本在已存在 attempt_01 后拒绝改写冻结输入；此命令是本次真实命令记录，不用于再次启动。

| 用户测试要求 | 对应生产验证 |
|---|---|
| T1–T4：维度、任务身份、3资源、原成像目标 | scenario/profile roundtrip；三独立Adapter/Camera；50目标完整映射与Camera复合 |
| T5–T8：注册、坐标域、同朝向、预算 | 原OBJ bounds/CPU USD；±8m量化政策；三个代表首路线及静止路线编译、终点与plan身份 |
| T9–T10：Pair三态/Probe隔离 | 49/101/0保留，formal mask=None，仅三个本次请求，非授权请求拒绝 |
| T11–T12：实际Reward/Collector及C1 | 实际Authority、原Reward Ledger、R3-A两槽、TIME_LIMIT ACK无reset；C1六项回归 |
| T13：M2/N4兼容 | 十项原Native端口、旧Policy与预算；另有Camera/共享Bridge回归记录 |
| T14：错误身份/索引与重复 | wrong r2 source、越界task/不授权Pair、重复source share/reward、原M2 mapping/clock负例 |

中间批次45项通过，但执行期间补上了 endpoint 的零分量修复，因此该批次 `source_hashes_unchanged=false`，**未用于最终 Native admission**；保留为 `cpu_45_before_endpoint_fix.json/.txt`。更早一次 broad unittest调用包含要求显式 `--original-extract/--candidate-oracle` 的历史CompilerEvidenceTests，因未提供其输入失败；其余44项通过。没有改历史测试判据，最终只选择适用的PolicyContractTests，不声称运行过原30路线历史验收。

CPU USD 命令为 `python -B logs/scan_assignment/20261118_s3_c2_layout_b_integration/usd_cpu.py`：只加载已安装USD库，不创建App；组合真实资产、静态工件、三机拓扑/坐标读回通过。产物 `usd_cpu.txt`、`usd_scene.json`。发现并修复资产既有quatd属性与默认float OrientOp的不匹配后通过；没有修改USD资产。

最终 `py_compile`、`git diff --check`、空index、HEAD/历史报告hash保护以及本次Native冻结源码hash核对通过，见 `final_audit.json`。

## 8. 唯一 Native 尝试和关闭证据

入口 `run_cr12_layout_b_probe.py` 复用原 Runtime，不复制第二套物理循环。通过原 supervisor 的 `--scenario layout-b-m3n50-probe`、`--attempt 1`、`failed_closeout_v1`、`fixed_5s_active_scope_v1`、normal watchdog=5s 运行。准备阶段 process_created=false；后续一次实际目标进程 PID=22620。

```powershell
& D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -u -X utf8 -B scripts/environments/supervise_cr12_shared_speed_margin.py --scenario layout-b-m3n50-probe --run-group logs/scan_assignment/20261118_cr12_fixed5s_handoff_s3_c2_layout_b --closeout-contract failed_closeout_v1 --wait-policy fixed_5s_active_scope_v1 --normal-watchdog-s 5 --attempt 1
```

**额度已消耗，不再次执行该命令。** 当前末条业务证据与原Supervisor结果保存在该组 `attempt_01/`，没有覆盖或重分类。

| 项目 | 原始结果 / C2解释 |
|---|---|
| stage_names | process_started、app_constructor_begin；没有App ready |
| 构造故障 | Kit日志4012–4014行：D3D12 invalid desc / 120×0 swapchain / graphics initialization失败；console随后UI access violation |
| 实际三机/Camera Native identity | 未建立；CPU配置不能代替Native getter证据 |
| Physics总步数 | Supervisor为null，未建立正式runtime计数；不能把资源cap32写成实际步数 |
| D12 / Proposal / Effective Assignment / Reward / Collector | 没有Native记录；entry business_transitions=0 |
| target_attempts | 0 |
| Camera Capture / Complete / Receipt | 没有Native证据 |
| Controller状态 | 尚未初始化到生产场景；UNKNOWN，不能声称持稳 |
| 目标进程退出 | 3221225477 / 0xC0000005；Supervisor自身exit=1 |
| 进程范围 | all_owned_processes_exited=true；remaining_owned_pids=[]；OWNED_REMAINDER_ZERO；forced_termination_any=false |
| App close / source cleanup | NOT_OBSERVED；无正常close返回证据 |
| Physical Stop | 原值STOP_UNCONFIRMED；不因进程退出改为物理停止PASS |
| 原 verdict | BOUNDED_ATTEMPT_CLOSED / entry NOT_RUN；resource_closeout_pass=false；原review缺少authenticated raw prefix |
| 文件身份 | frozen_inputs_unchanged=true，source_config_unchanged=true |

异常前最后一次 `result.json` 保存的status仍是RUNNING，这是进程崩溃留下的原始快照；不把它回写为成功或正常收尾。原监督器指出 `Required independent CORE observation missing`，同样保留。

`native_c2_evidence.json` 是另写的最小C2提取，绑定原五个关键文件hash；不改Supervisor评价条件，不制造三机/相机/D12 PASS。UI零高度的根因、是否环境窗口状态导致，均未经本轮确定；本轮不修改DPI/窗口策略、外部包或自动做第二次构造实验。

## 9. 剩余工作与停止点

1. 先独立审阅当前CPU实现与构造失败。若继续Native，需要用户单独授权新的App额度，并明确已有D3D12窗口初始化问题的恢复方案。不能把当前无scene证据解释为50任务不可执行。
2. 后续实际Native仍需验证三机Articulation/controller/carrier/Camera/render product读回、实际Physics/D12/Reward/Collector、contact/cooking及退出链。Camera初始化和Capture、Capture和Complete/Receipt分别取证。
3. Probe的三条请求不是正式M3/N50训练Mask。正式Static Feasibility、可执行站位/路径来源、未知Pair处理和150Pair证据边界需独立完成；不要求本轮全部50完成。
4. 进入C3前仍需真实Native学习输入/终端bootstrap/有限K跨episode/reset与checkpoint续接的受控接线验证。本轮未执行优化，未改变正式训练配置；CPU有界模型/History存在不等于Native训练就绪。
5. 新生产配置和入口在源码树中；本机复现仍依赖既有忽略日志中的PD选择/历史小证据，以及本次ignored CPU准备脚本。没有把这些本地文件误报成fresh clone可独立复现，也没有清理它们。

当前不声称 ALL_50_TASKS_REACHABLE、ALL_150_PAIRS_FEASIBLE、FULL_M3N50_EPISODE_SUCCESS、BOUNDED_NATIVE_HAPPO_UPDATE_PASS、FIXED_K_MULTI_EPISODE_READY、HETEROGENEOUS_CAPABILITY_VALIDATED 或 FORMAL_TRAINING_READY。

已到本轮单次App停止边界。未进入C3，未进行第二次Native尝试，未执行Git提交，等待用户/GPT独立审阅。
