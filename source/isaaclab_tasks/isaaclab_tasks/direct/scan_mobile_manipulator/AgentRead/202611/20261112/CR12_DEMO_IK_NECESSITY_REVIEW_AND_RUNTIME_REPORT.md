# CR12 demo IK 判据必要性评估、修复与一次集成观察

日期：2026-11-12。实际 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，全部已有改动保留，无Git写操作。接续[上轮实施与失败前缀](CR12_INTEGRATED_TASK_DEMO_IMPLEMENTATION_AND_RUNTIME_REPORT.md)，不改写其原文或原始证据。用户已确认移动/视频观感及目标可见，本轮保持布局、速度、机位和时间组织。

## 1. 判据处理：删除额外硬门，不换一个更宽数值

`scripts/environments/_cr12_demo_reference.py::TaskJointArcReference.__init__` 原残差为 `[目标位置−FK位置（m）, Log(R_goal·R_FKᵀ)（rad）]`，用于原最小二乘目标；无额外归一化/物理单位权重。旧 `norm < 1e-8` 又把该混合单位向量作为硬拒绝，既不是实际反馈到位，也不是能否构造有限参考的必要条件。它没有独立必要性，已**删除**，没有配置开关、替代阈值、solver.success硬门或新增资格步骤。

保留原求解方法、正负q3微扰种子、迭代次数/停止精度、关节bounds、邻近解选择、quintic曲线、DLS/integrator和20秒/26秒合同。每次参考编译仅记录两条求解状态、status/message/nfev、位置残差m、角度残差rad及所选种子，明确 `diagnostic_only=true`。不再把“未达自定残差值”报成“求解未收敛”。

| 原判据/职责 | 本轮处理 | 仍负责验证的既有机制及行为 |
|---|---|---|
| 模型端点综合残差<1e-8 | 删除硬拒绝；分单位记录，不机械套用2mm/.25°为新IK门槛 | 端点只决定中间FK参考，不直接下发关节；`reference(t>=20s)`仍返回原始固定WORLD目标 |
| 求解器终止状态 | 原样记录，不等同任务成功，也不单独阻断有限输出 | 原bounded `least_squares`约束模型候选范围；本轮不增加迭代或另造终止标准 |
| malformed/非有限输出 | 复用 `pc._array(...,(6,))`，随后通过原FK/刚体变换计算残差 | 非有限/形状不符在参考生成处按原数值输入错误拒绝；真实source及DLS输出另有原校验 |
| 有限但错误模型端点 | 不宣称已到位，不以其替换任务目标 | `MultiRobotArmSession.prepare`→`numpy_dls_actual`→`CommandIntegrator.propose`仍检查实际q/dq、初始锚点trust、硬关节范围/.02 margin、.035更新/累积误差、.00125步长、.15命令速度；接触/几何/运输检查不变 |
| 跟上参考但未达任务目标 | 不允许因此成功 | `MultiRobotArmSession.observe`向`PoseMonitor.observe`传原 `self.goal`；最后阶段实际误差≤2mm/.25°、实际速度≤.01、121样本跨1秒才置位；参考偏离、NO_PROGRESS、26秒超时原处置不变 |
| 已到位后的采集与完成 | 保持原链，不伪造状态 | `check_arrived_hold`逐样本检查原目标误差/速度；`SingleViewRequest`检查到位稳定证据、Camera/OFF/交付；authority Complete仍走原正式生命周期 |

合理有限模型误差不再提前阻断；错误有限端点可能引起原命令、参考跟踪、无进展或超时拒绝，具体以真实执行为准。上述链并非“所有有限解都会成功”的承诺。solver bounds与实际命令的边界分开：模型解不是命令，DLS实际提交仍受原边界保护。没有将模型误差和实际跟踪各分配同一份2mm/.25°余量；最终都对原任务目标判定。

初次 `ArmPositioningSession.__init__` 与多机 `retarget_positioning` 共同调用 `make_reference`；目标由原正式任务请求校验确定，immutable goal保持。曲线在20秒之前用邻近解FK，20秒起明确使用原目标，而非永远停在近似FK端点。没有回零、重锚、改目标、直接q下发或第二套任务状态机。

## 2. 回归与当前源码绑定

修改生产文件仅 `_cr12_demo_reference.py`；扩展 `source/isaaclab_tasks/test/test_cr12_integrated_demo.py`，新增小型 `_cr12_demo_ik_parking_fixture.py`，保存上轮实际停车样本必要字段及来源文件SHA256，不复制raw。既有离线profile/预算/scene消费者修复纳入本轮当前绑定，不重新全流读取旧运行。

正式入口在新目录内执行23项CPU方法，全部通过，138.960秒；其中原GUI12项、demo原7项（包含19理想反馈接续前缀）、本轮新增4项。新检查覆盖：

- 上轮真实r1/t2停车样本：两解原综合残差均大于1e-8，可重现旧拒绝条件；正式修复实现成功构造参考，模型残差按单位记录。
- 3个小范围合成初态变化：base x偏差1–2µm、关节偏移±1e-4/−5e-5rad；无样本特判。它们不是原生反馈或动力学验证。
- 两种solver.success状态下的有限错误端点：都不伪造到位，原PoseMonitor/采集保持拒绝；NaN/Inf/错误形状经原数值函数拒绝，越界/非有限下游命令经原integrator拒绝且generation不变。
- 实际调用retarget方法（CPU上下文桩）得到与初次参考工厂相同端点，原goal、未到位状态和controller generation保持；19前缀复用正式参考/DLS/integrator/monitor，仍明确是理想反馈。

正式prepare `prepared=true, process_created=false`，随后才创建本轮唯一App。无额外smoke/Camera App。只读进程查询未发现前轮遗留App；没有修改/清空旧attempt或账本。

## 3. 本次运行与产物

`G = logs/scan_assignment/20261112_cr12_fixed5s_handoff_gui_87f7ddd8`，`R = G/attempt_01`，`M = R/observation_media`。**本轮唯一App已结束，2/4 Complete；跨过旧IK拒绝位置，完成真实定位、采集和接续，但没有完成四任务demo。** 新首错是r1/t3定位中的既有native速度一致性检查，未调整该阈值，也未追加App。

实际命令（每次手动调用仍只启动一轮新目录，不自动重试）：

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario integrated-demo
```

新group、新private config，GUI/D3D12、E1/M2/N4、nearest、五合法pair、同四WORLD目标/固定靶面、原初态/路线/速度/照明/Camera安装。沿用业务20580步、定位总26秒含20秒参考、原trust/固定运输包络/OBB细化以及前轮派生行政预算；W5/Camera/OFF/关闭阈值不变。原裸命令baseline默认不变。

所属进程原生观察区间为本地13:42:01–14:31:37，约49分35秒；随后既有独立归约约8分35秒，启动器约14:40结束。执行期间未修改源码或绑定输入。`frozen_inputs_unchanged=true, source_config_unchanged=true`；本轮额度1/1已用，所有所属进程已退出。

### 实际任务、换姿与采集

| 任务 | 本次实际推进 | 实际反馈及采集内容 | Complete |
|---|---|---|---|
| t0（红白斜纹，共享） | t1后由正式nearest/resolver认领给r0，38.017s开始下一段移动；首错时仍ROUTE | 未开始定位，无采集文件 | 否 |
| t1（蓝白竖纹，r0） | 16.750s开始定位，37.758s图像数据，38.017s交付/退役并接t0 | 定位开始到接收时q2变化+2.950°、q3+3.743°；实际Scanner距原WORLD目标约0.01030mm/0.000651°。原图蓝白竖纹清楚，右上/右侧带邻近红白靶面边缘 | 是 |
| t2（绿白横纹，r1） | 8.542s跨过原失败位置开始定位，29.550s图像数据，29.817s交付/退役并接t3 | q2变化+5.948°、q3+3.741°；实际Scanner距原WORLD目标约0.01572mm/0.000869°。原图绿白横纹清楚 | 是 |
| t3（黄白棋盘，r1） | 37.700s到站并retarget定位；48.625s首错 | 已实际换姿，无采集。开始q2约5.994°；失败缓存q2约12.423°，该失败source未获接受，不能作为到位证据；IK模型端点q2约17.996°不是实际达到值 | 否 |

上述q差是两个实际反馈端点之差，不是全轨迹幅度极值。Scanner误差使用metadata中的实际接收上下文与原固定WORLD目标计算，不使用Camera/USD一致性误差冒充任务误差；接收缓存不等于精确曝光瞬间姿态。两份640×480 RGBA的robot/task/claim/capture/goal身份及像素hash核对相符，均已亲自打开检查。t1/t2确有预期图案；未据此宣称完整扫描质量或四任务内容全部通过。Camera Light和显示覆盖沿用本场景条件，可能影响真实扫描图像。

累计 `completion_count=2, receipt_count=2, camera_retire_count=2, adapter_retire_count=2, terminal_ack_count=0`；4次绑定、3批Claim、486个业务block。没有伪造Complete/ACK或将新首错前缀包装为完整成功。

### 新首错、停止链与独立复核

首错为 `R/result.json → runtime.first_failure`：`MOBILE_NATIVE / sequential_legacy_callback / PoseCheckError / Native mobile consistency failed`，slot r1/t3、ARM_POSITIONING，source5835、仿真48.625002536s。指标 `fd_linear_mps=0.0017048128264013952`，原阈值 `0.0017`。这不是IK残差或直接机器人速度上限。

直接消费者为 `_cr12_identifiable_translation_runtime.py::TranslationGuardWriter.check_next`（约50–76行）→`_cr12_mobile_native.py::RootMotionWriter._metric`（约408行），阈值来自后者34行。它比较native根link线速度与相邻根pose差分速度，`measurement_dt=0.008333333767950535s`。按记录偏移定向读取当前raw约2MiB，提取5834/5835两样本，CPU重算得到同一差值；这确认了触发量，不证明底层物理原因或该判据是否必要。本轮不顺手删除/放宽其他守卫，也不追加运行。

| 事实维度 | 本次结果 |
|---|---|
| 所属进程资源 | `resource_closeout_pass=true`、`CORE_NATURAL_EXIT_PASS`、`OWNED_REMAINDER_ZERO`；无强杀、无剩余所属进程 |
| runtime停止/清理 | `simulation_stop_status=FAIL`；外围stop returned/event observed，但runtime自己的`stopped_event_observed=false`，`source_exit_cleanup=NOT_EXECUTED`（SOURCE_STOPPED_NOT_OBSERVED/回调上下文不足）。不越资格强行清理，不伪造STOPPED |
| 退出 | target/conda子入口exit0；正式supervisor及观察启动器exit1，保留原结果 |
| 独立归约 | 当前raw一遍，3,600,988,380字节/884,519行，integrity_verified=true，semantic_verified=false，overall verified=false、complete=false；scene及zero_forbidden_writes验证为true |
| 具体归约错误 | handoff sink在seq884506遇到`m2_failed_closeout_begin`时尚未看到原failure，报`Failure closeout lacks original failure or explicit contract`；generic `failure`实际在紧接着的seq884507。不是不支持generic failure，而是本次记录先后关系。原始记录未重排或改写 |

当前raw完整归约仅由原正式流程执行一次。归约错误附近另按已知字节偏移读约50KB保存小事件顺序；没有重复全流扫描，也没有读取上轮大raw。`review_result.json`的COMPLETE表示归约作业结束，不等于验证通过。进程退出PASS、停止链缺项、记录顺序错误三者不能相互覆盖。

## 4. 观看、图像与证据入口

优先看 **`M/integrated_demo_display.mp4`**，约54.62秒：48.60秒真实帧近似1×请求仿真时间，加6秒结果页。原片 **`M/viewport_sampled.mp4`** 保留（2917帧/291.7秒，10fps组织的墙钟抽样片，不是1×动作）。可直接播放展示副本：

```powershell
Start-Process -FilePath 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261112_cr12_fixed5s_handoff_gui_87f7ddd8\attempt_01\observation_media\integrated_demo_display.mp4'
```

| 展示时间约 | 实际内容 |
|---|---|
| 0–8.54s | nearest认领后两机移动，r1进入首个定位；旧IK阻断点已跨过 |
| 16.75–29.55s | 两机定位/换姿；t2真实采集发生在29.55s附近 |
| 29.82–37.70s | t2 Complete/退役后r1去t3；右下显示本次原始绿纹图 |
| 37.76–38.02s | t1采集、Complete/退役，r0接共享t0；插图换为本次蓝纹图 |
| 38.02–48.60s | r0去t0，r1继续t3换姿；最后真实帧早于48.625s首错 |
| 48.60s以后 | 单独结果页写真实首错、2/4、进程退出和停止链FAIL，不伪称录到首错后的动作 |

保留 `frames.jsonl`、`display_frames.jsonl`、`display_timing.json`。2918次请求/2917编码，结束时1帧pending，已编码帧未报drop；请求墙钟跨度约2941秒。展示副本保留所有2917真实帧，按请求仿真钟组织，最大相邻请求仿真间隔约.025s，无重复/倒序请求钟、无插值/补造。曝光异步，时间标签不是精确曝光时刻，墙钟等待被压缩，原片和索引可追溯。

两片完整解码exit0；展示片2919帧（2917真实帧及结果页时间锚），PTS单调。已抽看开头、25s、30s、39s、48.5s、52s：机器人/四靶面可见、机位稳定、换姿和图像插图可辨，尾页错误文本完整。未人工逐帧审阅整片；全景有局部前后遮挡，不能据此代替全部动作细节检查。截图为`M/review_*.png`，解码记录`M/decode_and_snapshots.json`。

原始采集（各同目录有metadata.json，未经替换）：

- t1：`R/capture/robot_0/task_1/claim_0/20261112_cr12_fixed5s_handoff_gui_87f7ddd8_attempt_01_e0_r0_t1_claim0_capture/camera_rgba.png`
- t2：`R/capture/robot_1/task_2/claim_0/20261112_cr12_fixed5s_handoff_gui_87f7ddd8_attempt_01_e0_r1_t2_claim0_capture/camera_rgba.png`

| 小型证据 | 内容 |
|---|---|
| `G/repro/cpu_observation.json/.txt`、`cpu_artifacts/ik_necessity_regression.json`、`demo_prefixes.json` | 23方法、实际样本/坏输出/retarget/19理想前缀 |
| `G/repro/preflight_input.json`、`prepare_exit.json`、`input_exit.json` | 当前输入、独立目录/私有配置绑定及正式准备结果 |
| `R/result.json`、`supervisor_result.json`、`review_result.json` | 首错、计数、进程/停止、独立归约原结论 |
| `R/demo_task_capture_summary.json` | 小事件、目标与反馈、实际图像身份/像素结果及时间索引 |
| `R/native_consistency_failure_pair.json` | 仅首错相邻实际source及差分量重算 |
| `R/failure_closeout_event_order.json` | 失败收口与failure的原记录顺序 |
| `R/postprocess_checks.json` | 运行IK源码/测试/fixture仍等于冻结hash，离线媒体格式修正检查 |

App和原归约全部结束后，仅修正 `_cr12_demo_media.py::result_event_lines` 的离线结果页：从真实generic failure嵌套字段提取slot/消息/metric，分别写资源退出与stop证据。**这是运行后的媒体格式修正，不是App运行版代码**；没有改变录制、机位、时间组织或执行。静态检查及实际事件输入检查通过，视频完整解码与关键帧检查已完成；未因此重跑原生或重复全套CPU。

本轮交付在此收口：IK冗余拒绝消除且初次/retarget实际执行成立；完整demo仍缺t0/t3采集与Complete，新增首错的物理/判据解释、runtime停止与事件顺序仍待下一项明确任务。没有自动提出或执行第二次App，没有H2/H3、学习、Git写入或历史清理。

