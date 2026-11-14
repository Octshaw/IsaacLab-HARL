# integrated-demo 根线/角FD诊断v2：实施与一次原生观察

日期2026-11-13。实际`main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`及已有工作树，保留全部历史和未提交工作，无Git写操作。本轮接受[角FD评估推荐B及§5](CR12_ROOT_ANGULAR_FD_INCREMENTAL_CAUSE_AND_NECESSITY_REVIEW.md)，只创建1次App，没有重试。Phase B、旧正常四任务及旧失败结论不变。

`G=logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_e39f2a8f`，`R=G/attempt_01`；以下日志/媒体均为本机材料，沿既有忽略规则，非新checkout自带。

## 当前结果

runtime已记录四任务完成：Complete4、exact delivery4、Camera退役4、adapter退役4、terminal ACK1，first_failure=null、failures/native_errors为空。实际顺序r0:t1→t0、r1:t2→t3，由nearest/resolver产生，无预置。四张原图已逐张查看，目标图案对应；t1视野右侧还包含邻近红白靶面。

正式单遍独立复核`verified=true、complete=true、errors=[]`；numeric独立数值/最终凭据统计核对通过。监督exit0、停止证据PASS、资源PASS，所属进程全部自然退出，无强杀、无残留。本轮完整四任务demo成立，但不等于速度读回一致、后端唯一原因已解决或实体安全已证明。

优先观看`R/observation_media/integrated_demo_display.mp4`，约93.7秒；完整动作记录至87.7000秒，87.7167秒末次交付/ACK在明确标注的6秒事件结果页呈现。不是补造末帧。原片`viewport_sampled.mp4`及四原图原样保留。

## 实施与版本边界

复用原`root_linear_fd_revision`身份字段，新增唯一值`integrated_demo_root_twist_fd_diagnostic_v2`。不做字段迁移：无标识仍线角硬门，v1仍线诊断/角硬门，仅显式integrated-demo profile默认选v2。旧裸命令和其他profile不变，full reviewer按当次preflight重建scenario，不用当前默认解释旧raw。

| 位置 | 本轮直接变化 |
|---|---|
| `_cr12_demo_fd_diagnostic.py` | 保留v1常量；新增v2标识、角诊断及分单位聚合；独立核对原向量、残差、偏离标记和最终凭据统计 |
| `_cr12_identifiable_translation_runtime.py::TranslationGuardWriter.check_next` | v2保留原角计算、0.0025参考线及maxima，仅不因此调用硬_metric；原last/计数/后续检查继续；v1/无标识首错顺序不变 |
| `_cr12_identifiable_translation_contract.py::pair_metrics` | 仅v2 root/AGV角残差移出failures，原points和metrics保留；继承线诊断；carrier与其他检查不变 |
| `_cr12_integrated_demo_profile.py` | 明确选择v2；scenario/execution hash、prepare、source、planar admission/response复用原身份传递 |
| `_cr12_multi_robot_runtime.py` | 原局部检查统计保留；v2另汇总已发出`m2_slot_source`凭据，seal保存。没有新增事件流、采样或update |
| `_cr12_multi_robot_numeric_review.py` | 按正式binding/retirement归属独立重算；seal核对最终凭据统计，runtime/native ref和review raw ref分别保留，以同一物理clock核对极值/首次来源 |
| `_cr12_integrated_demo_supervision.py`、相关测试 | 新小fixture/增量测试纳入当前字节绑定；增量重放单独执行，未加入以后每次人工观察自动执行列表 |

没有修改getter、COM换点、FD公式、求解/控制、物理、目标/站位、路线/速度、Camera、生命周期、witness、规划policy或任何数值阈值。20580业务步、20秒参考/26秒定位和现有行政/W5/关闭预算均保持。root/AGV按物理根比较一次计数，两个别名原值均保存；线m/s与角rad/s不合成。

局部检查通过、最终凭据、拒绝边界是不同事实。新统计只在原凭据事件成功发出后累计，独立review仅消费实际凭据；不补发缺失凭据，也不强求与局部计数相等。旧运行12101/12100差异及2/4拒绝不改写。

## CPU与启动

针对性12项通过（1.587秒）：旧6项加角向6项。直接调用正式writer/source/pair/runtime receipt/numeric/full-review消费者。真实6051/6052保持同值0.002500785380510241rad/s；无标识仍首先线拒绝，v1仍角拒绝，v2保留偏离后继续。两机各52样本连续消费、last及slot隔离通过。短窗缺失空间数组仅在连续性项stub空间端口，完整pair另走原空间检查，非动力学证明。

一致构造的共同有限角偏差在v2记录诊断；原绝对超速、姿态跳变、carrier线/角、时钟/身份及非有限输出仍拒绝。中央witness实际消费者仍要求carrier/AGV native及FD有向WORLD Z≥0.02；原线规划前提成立/失败/域外N/A三态保留。原到位/保持错误仍拒绝。伪造线角偏离标记、任务归属或聚合统计被独立消费者识别。首次测试有测试夹具body键名/调用签名错误，修正后通过；首轮输出保留，没有为测试放松生产。

入口原有29项CPU通过（136.810秒，含原19理想反馈接续前缀），prepare=`prepared=true, process_created=false`，随后创建唯一App。运行期间绑定源码、配置、显示条件保持冻结。

针对性CPU等价复现命令（本轮经相同loader/CPU隔离调用，结果与源码SHA另存上述targeted_v2；不触发App）：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -c "import sys,unittest; sys.path.insert(0,'scripts/environments'); from _cr12_gui_preparation import cpu_context; cpu_context(); suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(n) for n in ('test_cr12_demo_fd_diagnostic','test_cr12_demo_twist_fd_diagnostic')); result=unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(not result.wasSuccessful())"
```

完整实际调用（以后用户仍可手动复用；本轮额度不是永久限制）：

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario integrated-demo
```

## 四任务、动作与真实采集

时间均为本次仿真秒；采集接收上下文是缓存实际反馈，不是精确曝光时刻；关节差是定位起点至接收端点差，不是全轨迹极值，更不是IK模型精度。

| 任务/图案 | 实际机器人及次序 | 认领 / 定位开始 | Camera数据 / Complete、交付、退役 | 原图目录（R/capture下，各目录内camera_rgba.png） |
|---|---|---|---|---|
| t0红白斜纹 | r0第二项 | 38.0167 / 66.4500 | 87.4583 / 87.7167，各1次 | `robot_0/task_0/claim_2/20261113_cr12_fixed5s_handoff_gui_e39f2a8f_attempt_01_e0_r0_t0_claim2_capture/` |
| t1蓝白竖纹 | r0第一项 | 0.00833 / 16.7500 | 37.7583 / 38.0167，各1次 | `robot_0/task_1/claim_0/20261113_cr12_fixed5s_handoff_gui_e39f2a8f_attempt_01_e0_r0_t1_claim0_capture/` |
| t2绿白横纹 | r1第一项 | 0.00833 / 8.54167 | 29.5500 / 29.8167，各1次 | `robot_1/task_2/claim_0/20261113_cr12_fixed5s_handoff_gui_e39f2a8f_attempt_01_e0_r1_t2_claim0_capture/` |
| t3黄白棋格 | r1第二项 | 29.8167 / 37.7000 | 58.7083 / 59.0167，各1次 | `robot_1/task_3/claim_1/20261113_cr12_fixed5s_handoff_gui_e39f2a8f_attempt_01_e0_r1_t3_claim1_capture/` |

四图robot/task/claim/capture/goal/attempt/run身份、原WORLD目标、文件和RGBA像素hash核对均true。各640×480 RGBA，原图未替换/合成。实际q2起点至接收变化：t0约+8.9944°、t1+2.9503°、t2+5.9483°、t3+11.9944°；t1/t2 q3分别+3.7434°/+3.7412°。这来自本次反馈，不设动作幅度门槛。

接收缓存相对原WORLD目标的位置/角误差：t0 0.01918mm/0.000841°，t1 0.01030mm/0.000651°，t2 0.01572mm/0.000869°，t3 0.02488mm/0.001110°。保留原实际2mm/0.25°及保持条件，不能将此端点描述推广为全轨迹/实体安全。

## FD诊断与其他职责

runtime本地及最终凭据均21050次物理根比较；线偏离4687、角偏离1034。线首次source5835/48.625002536s；角首次source6052/50.433335964s，均r1/t3定位。两个峰值均在r1已退役后的IDLE_MAINTENANCE、task=null、source7092/59.100003082s：线0.003252063586459516m/s，角0.0033638060504232953rad/s。不把退役后差异归到t3。

| robot/task/phase | 比较数 | 线偏离 / 峰值m/s | 角偏离 / 峰值rad/s |
|---|---:|---:|---:|
| r1/t3 ARM_POSITIONING | 2520 | 1201 / .002813080333 | 982 / .002904798894 |
| r1/t3 HOLD_CAPTURE | 1 | 1 / .002709666438 | 1 / .002861401929 |
| r1/t3 HOLD_OFF | 30 | 30 / .002779759897 | 30 / .002880136104 |
| r1/t3 COMPLETION_BLOCK_HOLD | 7 | 7 / .002767305655 | 7 / .002874630084 |
| r1/null IDLE_MAINTENANCE | 3444 | 3436 / .003252063586 | 14 / .003363806050 |
| r0/t0 ARM_POSITIONING | 2520 | 10 / .001709124026 | 0 / .001772011612 |
| r0/t0 HOLD_OFF | 30 | 1 / .001703651858 | 0 / .001776155318 |
| r0/t0 COMPLETION_BLOCK_HOLD | 1 | 1 / .001700161917 | 0 / .001774408990 |

其余阶段偏离为0；完整按任务/阶段比较数、首次和max source见`R/fd_and_closeout_summary.json`。独立numeric重新计算同样21050次比较、4687/1034次偏离，`root_fd_statistics_verified=true`，并核对seal中的最终凭据统计。21052条source凭据包含两条初始无前样本凭据，不能把它们算成FD比较。无拒绝边界，本次局部与最终凭据比较数相等不是以后强制相等的要求。

四段实际路线响应经未改中央witness及其余source/几何/速度检查，独立numeric complete=true、first_failure=null；没有仅因根FD偏离生成failure。carrier线角残差硬门、native/FD有向WORLD Z witness要求不变；这里不声称某个未汇总的实际witness最小数值。

原移动规划前提独立重算：r0/t1 1888、r1/t2 903、r1/t3 946、r0/t0 3412个主动消费区间，全部`OFFLINE_PREDICATES_SATISFIED`，fail/unknown均0；峰值native线速分别0.0840840、0.0755358、0.0835192、0.0835610m/s。域外样本分别2672/2673/6002/2552，仍为N/A，不借ARM/idle诊断继续宣称域外保证。连续时间速度上界保留UNKNOWN，不新增角向规划前提。诊断化不等于两路一致、后端原因已解释或全部状态真实性得到保证。

## 独立复核、停止与资源

独立归约918.953秒，读取本次6,701,606,231字节/1,635,439条，`decode_passes=1`，未重算历史raw，没有再次归约本次raw。integrity/semantic、verified/complete均true，scene_verified及zero_forbidden_writes均true，errors为空。业务独立tasks=[0,1,2,3]、retirements4、terminal_acks1；numeric independently_recomputed/complete为true。本次没有复现旧失败关闭顺序或停止缺项，也没有修改那些机制/复核规则。

监督所属树耗时6041.063秒（约100.7分钟），10526物理步，10524业务区间；全部属于唯一App。frozen_inputs_unchanged/source_config_unchanged均true。

本次runtime记录source STOPPED=true，私有退出清理RETURNED，subscriptions/source views/tensor restore/tensor API均返回。清理模式仍是既有`IMMEDIATE_APP_EXIT_KEEP_FABRIC_OFF`：fabric restore未运行、original_on_shutdown未调用；entry的`app_close_returned=NOT_OBSERVED`仍保留，不能改成返回成功。监督`simulation_stop_status=PASS、resource_closeout_pass=true、all_owned_processes_exited=true、all_processes_natural_exit=true、forced_termination_any=false、remaining_owned_pids=[]、supervisor_exit_code=0`。这些分别成立，不用进程退出替代source回调。最终只读进程查询见小结果。

## 媒体覆盖与观看

原片5263帧、526.3秒，实际墙钟跨度5996.567秒；10fps原片并非正常动作速度。近似1×副本使用已有请求仿真时钟，0–87.7000秒+6秒结果页，最大请求间隔0.025秒，无时钟折叠/后退映射，无动作插值。异步曝光精确时刻仍未知；录制器dropped=0不证明不存在所有观察空隙。两视频完整解码exit0且stderr为空。

已亲自抽看0/20/39/51/59/70/87/90秒：照明和四靶可见，两机无严重裁切，未见意外切机位；5263条帧索引均为`/OmniverseKit_Persp`，drawable view/projection各只有1组。70秒后前后重叠遮挡部分后机，Scanner/靶面标记局部重叠，保持用户认可机位未改。未逐帧完整审阅，细节留用户观看。Camera Light和几何显示条件可能影响扫描图像，未做扫描质量对比。

末次交付/ACK比最后录像请求晚约0.0167秒。原离线导出结果页错误复用最后帧3/4计数；**监督全部结束后**仅修改`_cr12_demo_media.py`：从真实completed authority receipt去重统计，结果页附本次四原图；实际帧上的当时计数仍保持3/4，不回填4/4。结果页明确事件可能在录制帧之后，t0原图在该页展示。运行版保留`G/repro/demo_media_runtime_version.py`并确认SHA匹配preflight，后处理SHA和实际4任务/重复receipt去重/failed不计成功/原timeline检查见`media_postprocess_revision.json`。该后处理修改没有运行新的App，也没有改变本次正式复核。

观看索引：0–16.75秒双机首段移动/到站；8.54–29.55秒t2定位与采集；16.75–37.76秒t1定位与采集；29.82–37.70秒t3运输，37.70–58.71秒t3定位/采集（51秒已跨旧拒绝）；38.02–66.45秒t0运输，66.45–87.46秒t0定位/采集；最后事件结果页列四次交付/ACK和原图。

直接播放，无需新App：

```powershell
Start-Process -FilePath 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261113_cr12_fixed5s_handoff_gui_e39f2a8f\attempt_01\observation_media\integrated_demo_display.mp4'
```

本次媒体生成实际命令（离线、不启动App；输出已存在，勿重复覆盖）：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -B scripts/environments/_cr12_demo_media.py 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261113_cr12_fixed5s_handoff_gui_e39f2a8f\attempt_01'
```

## 辅助证据

| 结论/检查 | 文件 | 用途与限制 |
|---|---|---|
| v2增量CPU | `logs/scan_assignment/20261113_cr12_twist_fd_v2_cpu/targeted_v2.json`、`.txt`；首轮`targeted.*`保留 | 12项及真实源码SHA，CPU非动力学 |
| 原入口检查/绑定 | `G/repro/cpu_observation.json`、`R/preflight.json`、`G/prepare_command.json` | 29项、当前源码/配置与v2身份 |
| 正式运行与原错误 | `G/launcher.log`、`R/result.json`、`R/probe_trace.jsonl` | 唯一App，新raw不复制/不反复扫描 |
| 四图、动作、任务时序 | `R/demo_task_capture_summary.json`、`R/demo_events.jsonl`、`R/capture/` | 小结果逐图身份/hash，反馈端点范围 |
| 单遍独立复核/统计/资源 | `R/m2_independent_review.json`、`R/fd_and_closeout_summary.json`、`R/supervisor_result.json` | verified/complete、独立统计、规划域、停止资源分列 |
| 媒体和后处理版本 | `R/observation_media/{display_timing.json,display_frames.jsonl,decode_review.json}`、`G/repro/media_postprocess_revision.json` | 原片/索引不变，末次事件页面与实际帧分开 |
| 画面及最终进程 | `R/observation_media/visual_review.json`、`G/repro/final_related_process_query.json` | 八帧/四图人工查看；02:45:22只读查询无相关残留，非全动作逐帧审阅 |
| 本轮回归源码 | `source/isaaclab_tasks/test/test_cr12_demo_twist_fd_diagnostic.py`、`_cr12_demo_twist_fd_fixture.py` | 原6051/6052及短窗重放，不改旧接受状态 |

本轮实施、唯一原生观察、单遍独立归约和媒体交付完成后停止。不继续其他检查删除、H2/H3、后端探针或新App；后端唯一根因、异步曝光精确时刻和全部动作人工细看仍未由本轮证明。
