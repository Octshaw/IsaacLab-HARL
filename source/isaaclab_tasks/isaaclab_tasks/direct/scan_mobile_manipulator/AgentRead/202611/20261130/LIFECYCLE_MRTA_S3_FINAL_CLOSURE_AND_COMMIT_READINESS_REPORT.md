# Lifecycle-aware Dynamic MRTA · S3 最终收口与人工 Git 提交准备

**S3: COMPLETE / GPT REVIEW PASS / CLOSED**

**S3-FINAL-CLOSURE-COMMIT-READY-AWAITING-USER-MANUAL-COMMIT**

2026-11-30，北京时间。仓库 `E:/Project/IsaacLab_HARL`。用户已确认 A、B、C 三次 GPT 审阅通过。建议一次提交下列 31 个文件，提交由用户执行。S2、Phase B 和此前实验产物清理均维持 CLOSED。

## 1. 已接受的结果

| 阶段 | 审阅结论 | 已取得的证据 |
|---|---|---|
| [S3-A](../20261129/LIFECYCLE_MRTA_S3_A_NATIVE_EXECUTION_FAILURE_INTERFACE_GAP_ASSESSMENT_REPORT.md) | GPT REVIEW PASS | 追溯正式 Force Drive 失败传播，定位执行器、Camera 与 Authority 的接口缺口，确定可复用的 Resolver、掩码、奖励与学习消费者，设计代表性接手案例。 |
| [S3-B](../20261129/LIFECYCLE_MRTA_S3_B_NATIVE_EXECUTION_FAILURE_RECOVERY_INTEGRATION_AND_CPU_VERIFICATION_REPORT.md) | GPT REVIEW PASS / CPU VERIFIED | 151 项测试及 62 个子用例通过。覆盖旧 binding 保持、取消、D12 混合 C/R/F、下一 OPEN、失败机器人领取其他合法任务及 bounded Reward/Collector/Critic。几何检查覆盖 497 个同步边界及 16 个关键联合候选。 |
| [S3-C](LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md) | GPT REVIEW PASS / NATIVE VERIFIED | 一次 App、一个完整 episode。actual 3/4，capacity 10/300，120 Hz，D12=12，H=14400。外部 proposal 首轮 [0,2,3]、后续 [1,null,2]，on_policy=false，HAPPO 更新 0。 |

r1/t2 经 1696 拍固定 ARM 入段位置和零速度参考，在 Physics 4059 由原定位监视器判定 TIMEOUT，实测 Scanner 位置误差 1.896808 m。同拍 r2 的反馈正常消费。r0 此时为 t1 离站，在失败和释放两侧实测第 5 关节速度分别为 +0.942 和 +0.924 rad/s。r1 保留旧 binding 安全保持 11 个业务 intervals，在完整 D12 的 Physics 4070 由原 Authority 释放 t2，并新增唯一的 episode-local (r1,t2) failed-pair。

下一 OPEN 的 Claim 前 publication 中，t2 未完成、owner=−1，r1/t2 已屏蔽、r2/t2 合法。r2 取得新 token 2，从 t3 实际离站，沿 2.42823091 m 路线接手同一固定 WORLD 目标，ARM 在 121 个样本内满足稳定窗口，取得 fresh RGB-D 和 283,323 点 WORLD 点云并交付。r0 完成 t0、t1，r2 完成 t3、t2。4 个不同任务、5 次尝试、5 个 binding、5 份精确收据、Camera/Adapter 各退役 5 次、4 组扫描。9456 个业务 intervals、788 个 D12、78.8 s，团队奖励 3.6848，ACK=1，最终无 owner，terminated=true、truncated=false。

## 2. 最终生产合同与独立审阅

父入口 `run_cr12_native_bounded_training.py` 以 `_cr12_surface_contract.natural_record` 建立冻结输入；同一入口的 child 通过 `contract_from_record` 重建显式候选，进入 `run_multi_robot_baseline`。正式配置 `s3b_arm_deadline_v1.json` 选择 `s2a_r5b_execution.json`、原 Force 参数 `cr12_native_force_arm_gravity_disabled_v1.json`、原场景/路线/离站和运动臂节重力合同。`arm_deadline_v1` 只改变 r1/t2 任务 ARM 实际提交的参考。Monitor 依据真实反馈及原期限产生局部失败。Adapter 校验 binding、持续执行与末拍事实；Domain 将有据的终结配对交回原 Authority。Bridge 在完整 D12 同步结算与退役，下一次 Resolver 使用发布的合法 mask。

`never_on_no_data_v1` 限于显式恢复场景、已绑定且本代从未 ON 的取消。关闭要求 product 实际 OFF 读回、停止接收、当前代无有效或待发布数据、设备健康，以及 publication fence、evidence revision 和锁内无在途回调或操作。结算仍需实际保持、末笔反馈及完整 D12。30 次独立观察与最后 6 次 quiet 在此路径作为诊断；本次实测均为 0，OFF 约 3.5 ms，取消主服务至交付退役约 14 s 墙钟。成功扫描保留 `accepted_window_v1`，已 ON 取消与异常关闭保留各自合同。S3-C 启动前专项 8 项及相关回归 26 项、12 个子用例已通过。

首遍完整读取 1,493,491 条原始记录，五个正式消费者通过。附加时间线消费者因重复传入 sequence 漏记 #643181，首次组合结果为 **INCOMPLETE**。运行结束后只修正了本地附加时间线脚本，定向复核沿用正式消费者与原汇总逻辑。当时重新验证了同一 Journal 的完整 SHA，解码 3,689 条定向记录，找回 r1 的真实反馈。最终 **RAW_PREFIX=PASS、INDEPENDENT_SEMANTICS=PASS、formal_complete=true**。首遍结果、原时间线和最终收据分别保留。本轮核对首遍结果、原时间线和修正脚本的小文件哈希，三项与最终收据相符。[首遍独审](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/s2_natural_independent_review.json) · [最终收据](../../../../../../../../logs/scan_assignment/s3_c_recovery/targeted_review.json)

## 3. 工作树及可复现性

`main` / `a779f62ca667a04f9998eaeae4335cf244738444`，与 S3 起点相同，相对本地 `origin/main` 领先 7。暂存 0，tracked 修改 24、删除 0；收口前非 ignored 未跟踪 6，本报告新增 1，交付时为 7。按逐文件差异检查，22 个已跟踪 Python 变更均在正式冻结清单中，其余两个 tracked 变更为导航。当前可见差异均能对应 S3，未发现需要拆出的无关用户修改。整个 `logs/scan_assignment/` 被既有规则忽略、tracked 数 0。仓内其他历史 tracked/ignored 交集与本次候选无交集。

| 范围 | 结论及实际依据 |
|---|---|
| SOURCE / CONFIG COMMIT READY | 逐项比较 S3-C pilot 的 157 项直接输入哈希与当前文件，157/157 相同。156 项已跟踪，唯一新增的正式输入是下列 B 类 JSON。父端 pilot 与子端 preflight 字节相同，SHA-256 为 `23f94cd995a1599b080d5943a1e242e1fdcdc42ecd587e7f3ac80fbc6446b634`。当前正式 runtime 和独审实现均匹配实跑版。 |
| LOCAL NATIVE REPRODUCIBLE | 已接受 Native 在本机执行；本轮确认解释器、当前源码、冻结配置和 32 个资产路径在位。本地核心证据组保留。生产入口会为新实验目录冻结当时的输入；原 attempt 用于原始证据查阅。此项是依赖核查，本轮没有重新启动。 |
| FRESH CHECKOUT WITH EXTERNAL ASSETS REPRODUCIBLE（有条件） | 建议提交后可恢复 S3 源码、配置、正式审阅、测试和报告。需匹配 Windows / Isaac Sim 4.5、Isaac Lab/HARL、GPU 渲染环境及冻结引用的 SDK 路径。本例的 32 项资产中 27 项已跟踪，另 5 项可由已有 CR12 恢复包提供。新机完整恢复和再次 Native 执行未经本轮实测。 |
| 重查这一次历史运行 | 还需本机 S3-C 证据组及相符的字节身份。冻结按原始文件字节计算。当前 `core.autocrlf=true`，工作树同时有 LF 与 CRLF；恢复旧收据时可按 pilot 区分换行转换与源码内容变化。新运行有自己的 pilot。 |

27 项 tracked 资产中，22 个 OBJ 路径使用 Git LFS，共 15 个不同载荷。HEAD 指针的 OID 全部匹配 pilot 的资产 SHA，本机 15 个 LFS 对象均在。新机需取得实际载荷；远端 LFS 可用性本轮未查询。其余 5 项中，冻结的两份 URDF 使用 LF，`usd/config.yaml` 与 `component_mesh_jittered_n50.csv` 使用 CRLF，`.asset_hash` 无换行。已有恢复包覆盖根层 `cr12_fixed_lift0.usd`、其 configuration 下 base/physics/sensor 三层及 SDK 的 `box_high.usda`。本次读取既有包的小型 SHA 清单，五项均与 S3-C 相符。包位于 `E:/Project/IsaacLab_HARL_backups/cr12_standard_servo_v1/CR12_S2_R2_R4_ASSET_RECOVERY_20261129.zip`。[原恢复说明](../20261129/S2_POST_CLOSURE_APPROVED_ARTIFACT_CLEANUP_AND_FINAL_CLOSURE_REPORT.md)

正式 surface、父子工厂、runtime 与正式独审均未引入新的 ignored 生产依赖。专项测试复用仓内夹具，CLI 用例拦截目录创建、提供内存 pilot，奖励用例使用 pytest 临时目录；名义几何脚本调用生产规划器和已跟踪的几何辅具。历史工具里的其他运行入口不参与此案例。本机 `repro/review_once.py` 和 `repro/reconcile_review.py` 用于摘取此次时间线及复核首次错误，后者读取前者的 Timeline、首遍结果、原时间线、pilot/preflight、原流、result/owner，并调用仓内 `review_attempt_raw`。重新审阅本次历史证据须保留这些文件；正式配置、测试及新实验不读取这个旧 attempt。无需迁移依赖。

## 4. 精确提交清单与人工命令

| 类别 | 提交文件数 | 范围 |
|---|---:|---|
| A 正式生产实现 | 17 | 父子入口及工厂、ARM/Force、Camera、真实保持及几何、共同 runtime、Bridge、Adapter 与 Domain |
| B 正式配置 | 1 | 显式 S3 surface JSON；继承的 Force、执行图等已在 HEAD |
| C 可复用验证 | 7 | 5 个正式独审文件、1 个名义调度检查、1 个专项测试 |
| D 文档与导航 | 6 | A/B/C 三份历史主报告、本报告及两份顶层导航 |
| E 新增长期外部依赖 | 0 | 沿用上述资产包、Git LFS 与安装环境 |
| F 仅本机保留 | 0 | 整组 `logs/scan_assignment/s3_c_recovery/`，包括两个离线脚本；不进 Git |
| G 无关用户工作或其他排除项 | 0 | 可见变更中未发现无关项；缓存与历史实验继续按原策略保留 |

以下是仓库根相对路径，四段依次对应 A、B、C、D。此清单同时作为下方 PowerShell 的输入。

~~~text
scripts/environments/_cr12_acceleration_diagnostic_contract.py
scripts/environments/_cr12_arm_positioning_session.py
scripts/environments/_cr12_camera_capture.py
scripts/environments/_cr12_formal_servo.py
scripts/environments/_cr12_layout_b_scenario.py
scripts/environments/_cr12_m2_a_representative.py
scripts/environments/_cr12_mounted_transfer_scene.py
scripts/environments/_cr12_multi_robot_bridge.py
scripts/environments/_cr12_multi_robot_camera.py
scripts/environments/_cr12_multi_robot_control.py
scripts/environments/_cr12_multi_robot_runtime.py
scripts/environments/_cr12_pose_control.py
scripts/environments/_cr12_single_view_capture.py
scripts/environments/_cr12_surface_contract.py
scripts/environments/run_cr12_native_bounded_training.py
source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_cr12_execution_adapter.py
source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assignment_event_profile_runtime_domain.py

scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json

scripts/environments/_cr12_multi_robot_business_review.py
scripts/environments/_cr12_multi_robot_handoff_review.py
scripts/environments/_cr12_multi_robot_review.py
scripts/environments/_cr12_surface_delivery_review.py
scripts/environments/review_cr12_formal_servo.py
scripts/environments/check_cr12_s3b_schedule.py
source/isaaclab_tasks/test/test_cr12_s3b_recovery.py

source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/TASK_PROGRESS.md
source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/REPORT_INDEX.md
source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261129/LIFECYCLE_MRTA_S3_A_NATIVE_EXECUTION_FAILURE_INTERFACE_GAP_ASSESSMENT_REPORT.md
source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261129/LIFECYCLE_MRTA_S3_B_NATIVE_EXECUTION_FAILURE_RECOVERY_INTEGRATION_AND_CPU_VERIFICATION_REPORT.md
source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261130/LIFECYCLE_MRTA_S3_C_FULL_NATIVE_EXECUTION_FAILURE_RELEASE_REASSIGNMENT_ACCEPTANCE_REPORT.md
source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261130/LIFECYCLE_MRTA_S3_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md
~~~

以下命令供用户在本机手动执行。读取报告中的精确路径，核对暂存集合及差异，再创建一次里程碑提交。

~~~powershell
Set-Location -LiteralPath 'E:/Project/IsaacLab_HARL'
$report = 'source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261130/LIFECYCLE_MRTA_S3_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md'
$s3Paths = @(Select-String -LiteralPath $report -Encoding UTF8 -Pattern '^(scripts/environments/|source/isaaclab_tasks/)\S+$' | ForEach-Object { $_.Line })
if ($s3Paths.Count -ne 31) { throw 'Expected 31 S3 paths' }
git add -- @s3Paths
if ($LASTEXITCODE -ne 0) { throw 'git add failed' }
$staged = @(git diff --cached --name-only)
if ($LASTEXITCODE -ne 0 -or (Compare-Object $s3Paths $staged)) { throw 'Review staged paths before committing' }
git diff --cached --check
if ($LASTEXITCODE -ne 0) { throw 'Review staged diff' }
git diff --cached --stat
$subject = 'feat(mrta): integrate and validate lifecycle-aware dynamic task recovery'
$body = @"
- Integrate recoverable execution failures into the native CR12 lifecycle
- Support safe task cancellation and pre-ON camera retirement
- Propagate release and episode-local failed-pair evidence to Authority
- Preserve concurrent execution and consistent D12 reward transactions
- Validate cross-robot reassignment with native RGB-D scanning
- Extend CPU regression tests and independent runtime verification
- Finalize the S3 milestone and document remaining training boundaries
"@
git commit -m $subject -m $body
~~~

## 5. 研究边界与 S4 对照起点

实证支持持续性 pair-specific 执行输入受限时，从单任务真实失败、安全结束、Release 与配对屏蔽，到同伴持续工作并合法接手、运输、定位、扫描和完成同一任务的仿真闭环。自然动力学卡滞检测、硬件故障诊断、永久不可达、任意 pair 或规模的恢复保证、学习策略成效和算法性能优势仍缺对应证据。混合 C/R/F 同槽、失败机器人领取另一项任务、bounded Collector/Critic 的证据属于 S3-B CPU。Native 的 R/F 槽无 C，采用外部 proposal。

普通 Release 后同一 pair 的 Authority 合法性与 session/Camera 历史执行资格差异、非受控自然失败的终结性判据，留待训练协议明确。M3/N50 正式完整任务域尚未完成。Timeline 已观察到 STOPPED，三路设备释放完成，进程自然退出码 0、无残留；`App.close()` Python 返回 UNKNOWN，`PHYSICAL_STOP=STOP_UNCONFIRMED`。这些边界继续登记，S3 已关闭。

| 实测场景 | 业务 makespan | 业务 Physics intervals | Native owned 墙钟 | Journal 字节 | 独审与定向复核墙钟 |
|---|---:|---:|---:|---:|---|
| S2 最终正常执行 | 53.6 s | 6,432 | 7,664.703 s | 3,698,159,399 | 详见 S2 收口 |
| S3-C 动态恢复 | 78.8 s | 9,456 | 9,388.453 s | 5,426,449,253 | 2,429.734 s + 6.187 s |

这两个不同业务场景供 S4 对照。可讨论 Carrier 参考加速度与执行时间、每步计算、重复数值/几何检查、日志序列化与持久化、渲染/Camera 调度、训练与重型验收的取证成本，以及并行采样与服务器迁移。优化顺序和目标尚待决定。本轮仅实施文档收口及只读核查，CPU 回归、Native、训练、profiling 和 Git 写操作均为零。

## 6. 核心证据保留位置

下表日志链接指向本机原件。原 Journal 本轮只查路径和长度；其 SHA-256 `dc662a7e304e47b4b93638a6fa67cb08ddc94c6683d34e6ad2579ea174de50a9` 来自已完成的独审和定向复核。

| 检查项 | 文件与定位 |
|---|---|
| 正式输入与实验身份 | [父端 pilot](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/pilot.json) · [子端 preflight](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/preflight.json) · [正式 surface](../../../../../../../../scripts/environments/configs/cr12_m3n4_surface_v1/s3b_arm_deadline_v1.json) |
| 业务、扫描与奖励 | [Journal](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/probe_trace.jsonl) · [扫描原目录](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/capture) · [逐 D12 账本](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/nearest_reward.jsonl) · [业务回执](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/result.json)。r0/t0、r0/t1、r2/t3、r2/t2 每组的 PNG、depth.npy、WORLD PLY 与 metadata 均在位。 |
| 首遍与定向复核 | [首遍 INCOMPLETE](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/s2_natural_independent_review.json) · [原时间线](../../../../../../../../logs/scan_assignment/s3_c_recovery/independent_timeline.json) · [修正后时间线消费者](../../../../../../../../logs/scan_assignment/s3_c_recovery/repro/review_once.py) · [定向复核脚本](../../../../../../../../logs/scan_assignment/s3_c_recovery/repro/reconcile_review.py) · [最终收据](../../../../../../../../logs/scan_assignment/s3_c_recovery/targeted_review.json) |
| 退出与历史基准 | [Native 摘要](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/native.json) · [关闭事件](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/episode_000/entry_trace.jsonl) · [进程回执](../../../../../../../../logs/scan_assignment/s3_c_recovery/launch01/attempt_01/owner.json) · [S2 工程收口](../20261129/S2_EXECUTION_LAYER_FINAL_CLOSURE_AND_COMMIT_READINESS_REPORT.md) |
