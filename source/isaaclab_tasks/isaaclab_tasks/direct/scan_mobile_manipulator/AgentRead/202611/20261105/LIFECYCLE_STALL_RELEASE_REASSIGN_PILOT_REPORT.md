# Lifecycle MRTA H2：卡滞、合法释放与跨机器人接手模型预实验

日期：2026-11-05。证据层级：**正式生命周期软件链＋显式 CPU 执行模型**。六组确定性运行已完成；持续卡滞时，恢复方法实际完成 r1/t0 → 受控收尾 → authority Release → r0 新 Claim → 同一 t0 Complete。Persistent Assignment 消融保持相同停止保护，但不释放，到共同 H=60s 仍为 3/4 完成。短暂停顿两方法均无错误释放。

本结果说明这个固定实例中的恢复机制作用，不是多 seed 统计、算法排名或 CR12 原生恢复验证。没有启动 Isaac App、PhysX、Camera、训练或实体设备。历史四任务原生成功证据保持其原版本边界。

## 固定实例与执行模型

直接依据为[论文框架 v0.3](../../../../../../../../RAL/Lifecycle_MRTA_Paper_Framework_v0.3_Writing_Final.md) IV-A/V-C、[最近四任务运行](CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md)和[局部去重记录](CR12_SOURCE_CHECK_DEDUPLICATION_REPORT.md)。沿用 `cr12_shared_task_m2n4_development_v1` 的 E1/M2/N4、初始 scanner WORLD 位置、固定目标和五个合法配对。r0 初始位置 `[0.005,-1.4,2.888]`，r1 为 `[0.005,1.1,2.888]`；合法集 r0={t0,t1}、r1={t0,t2,t3}。

模型只演化 XYZ 剩余距离，正常工作每 0.1s 最多前进 0.02m；完成条件是到达当前任务固定 WORLD xyz，随后完成模型 stop/OFF/drain。原完整目标位姿及 hash 保留；朝向收敛、底盘/机械臂动力学、碰撞空间、SDK、实际制动、相机和扫描质量均未建模。`acquired=False`，没有虚构图片或 native source。正式任务在工作期间仍由既有 `CLAIMED` 状态持有，没有新增永久生命周期状态。

| 运行前固定参数 | 值与依据 |
|---|---|
| 进展与确认 | dt=0.1s，v=0.2m/s；仅 WORKING 且有进展义务时监测；连续 10 个无进展反馈，即 1.0s，确认卡滞；epsilon=1e-9m 仅排除数值舍入 |
| 扰动 | 固定 r1/t0，实际执行 0.2s 后开始；短暂停顿 0.3s，小于确认窗口；持续配对扰动不因 Release 消失 |
| 收尾 | 一个 stop acknowledgement 步禁用执行器，再一个 drain 步清空未结束模型操作并进入 OFF/可交接；合计 0.2s，期间保留 Owner |
| 重试 | 对任意配对相同：失败退役后冷却 2.0s，每配对最多 2 次尝试；首次 Claim 不计重试，普通 stall 不写持久 failed-pair |
| 共同窗口 | H=60s；每组最多 600 步，六组上限 3600 步。场景最大模型路程 1.493998m，向上取整行程 7.5s；保守串行量 `(4+2)*(7.5+0.2)+2*(1+2)=52.2s`，涵盖四次成功及唯一受扰配对至多两次失败的行程、确认、收尾与冷却 |

固定配置身份：`7f10fff7324f31295627788c43f42529807be7d0d3ebc9b6e1caa2831826aadc`。入口在六组运行前保存解析后的配置；未运行后调参、扫阈值、扩大 H 或改变评价口径。两方法的初态、nearest、resolver、模型和扰动相同，主要差异仅为失败收尾后是否向正式链提交取消结果以触发 Release。

初始 nearest 实际选择 `[t1,t2]`。t2/t3/t1 分别在 1.9/3.6/3.9s 完成，r1 已于 3.6s Claim t0；没有强制先生成三个 C、预填历史、延迟 peer 或指定接手赢家。检测器只读取执行阶段与实际进展，不读取注入标签或未来结束时刻。

## 六组实际结果

A=恢复；B=Persistent Assignment。时间均为模型业务秒；AUC 为归一化任务完成率面积 `sum(max(0,H-C_t))/(4H)`。尝试/重试是任务级计数；本轮所有同配对重试均为 0。

| 扰动 | 方法 | H 内完成 | AUC_H | makespan(s) | 尝试/重试 | Release | 短暂停顿误释放 | CPU 墙钟(s) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 无 | A | 4/4 (100%) | 0.921667 | 9.4 | 4/0 | 0 | null¹ | 1.177 |
| 无 | B | 4/4 (100%) | 0.921667 | 9.4 | 4/0 | 0 | null¹ | 1.073 |
| 短暂停顿 | A | 4/4 (100%) | 0.920417 | 9.7 | 4/0 | 0 | 0 | 1.148 |
| 短暂停顿 | B | 4/4 (100%) | 0.920417 | 9.7 | 4/0 | 0 | 0 | 1.123 |
| 持续卡滞 | A | 4/4 (100%) | 0.910833 | 12.0 | 5/1 | 1 | null¹ | 1.406 |
| 持续卡滞 | B | 3/4 (75%) | 0.710833 | null² | 4/0 | 0 | null¹ | 7.175 |

¹ 不属于短暂停顿 case。² H 内未全部完成；不填 0。非恢复 case 中未发生的 Release/接手延迟同样保存 null 及原因。六组执行循环墙钟合计约 13.102s，不含入口导入和事后独立归约，不用作性能结论。

全部完成后仅按统计约定将完成率 1 延伸至 H，没有补造执行事件。持续卡滞 B 实际运行到 60.0s：最终 Owner `[1,-1,-1,-1]`，t0 仍由 r1 持有，收尾后安全保持；未伪造完成、全局不可行或提前结束。其余五组最终 Owner 全为 -1。六组最终 failed-pair 均为空；持续卡滞 A 的唯一额外尝试是跨机器人接手，不是同配对重试。

![固定 H 完成率曲线](../../../../../../../../logs/scan_assignment/20261105_lifecycle_h2_pilot/run_01/completion_curves.png)

## 实际持续卡滞恢复时间线

来自 `persistent_stall__recovery.jsonl`，同一 t0 固定目标 hash 为 `d2411425508acb4ec8cfb18d9f09592739e6adeeaddbd9eedad49253e37f1a98`，两个 Claim 和最终 Complete 一致。

| 模型时间(s) | seq | 事实 |
|---:|---:|---|
| 3.6 | 116 | 正式 Claim：r1/t0，claim_token=2；新执行尝试开始 |
| 3.7、3.8 | — | 模型实际各进展 0.02m |
| 3.9 | 126 | InjectionStart；第一个受扰反馈边界 |
| 4.8 | 147 | 连续十次无进展后 FailureConfirmed，进入 STOPPING；仍由 r1 持有 |
| 4.9 | — | 执行器已禁用，但 inflight=1、OFF=false，尚不能交接 |
| 5.0 | 152 | TeardownComplete(cancelled)：stop/OFF、inflight=0 与可交接由模型转换产生 |
| 5.0 | 153 | 原 authority 正式 Release r1/t0/token2 |
| 5.0 | 154 | 重新 nearest/resolver 后正式 Claim：r0/t0/token3，新 attempt 身份 |
| 12.0 | 295、296 | r0 完成目标及模型收尾，正式 Complete；随后 all_completed 结束 |

实际延迟：失败确认→Release **0.2s**；Release→新 Claim **0.0s**（同一业务时间、不同且有序的事件，不是缺失值）；新 Claim→Complete **7.0s**。尝试身份由 `...:e0:r1:t0:claim2` 变为 `...:e0:r0:t0:claim3`，没有覆盖 Owner 的旁路。

B 的 Claim/注入/确认/收尾同样为 3.6/3.9/4.8/5.0s，此后没有 Release。A 在 12.0s 结束时持续配对规则仍为 active；规则不会因 Release 自动恢复，A 的执行观测并未继续至 60s。短暂停顿两方法均在 3.9s 开始、4.2s 结束，原 r1 尝试恢复并于 9.7s 完成，无 FailureConfirmed 或 Release。

## 实现与最小验证

可复用实现不依赖日期目录。`scripts/environments/_lifecycle_h2_model.py` 提供进展、扰动、收尾和配对重试；`_lifecycle_model_bridge.py` 将模型接入原 runtime domain、同步 coordinator、facade、PE/PD bundle、`ProposalProvider('nearest')`、resolver、Claim/Ak、pre-reset authority、回执/退役及 terminal ACK。模型不写 owner、任务状态或完成数量。

任务源码新增 `assignment_model_execution_adapter.py`，复用绑定/准入/回执退役接口，以明确的模型反馈替代 native 终结证据。唯一修改的既有生产模块 `assignment_event_profile_runtime_domain.py` 仅导入并接纳此精确模型 report 类型；既有 CR12 report 路径及其 adapter 校验保持。原权限/身份/源失效仍抛出实现异常，不统一转译为 stall。

新增入口 `run_lifecycle_stall_release_pilot.py`、固定配置 `configs/lifecycle_h2_model_v1.json`、独立事件归约 `_lifecycle_h2_evaluation.py`，以及两个短测试 `test_lifecycle_h2_model_bridge.py`。原 M31/M33 四个生产文件、M32 adapter/session、helper grace 文件及 HEAD/index 与本轮前一致；未改正常 CR12 profile、控制器、watchdog、资产、installed 或历史 raw。

实际命令（PowerShell，固定环境）：

```powershell
# cwd E:\Project\IsaacLab_HARL\source\isaaclab_tasks\test
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -B -m unittest -v test_lifecycle_h2_model_bridge

# cwd E:\Project\IsaacLab_HARL
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/run_lifecycle_stall_release_pilot.py --output-dir logs/scan_assignment/20261105_lifecycle_h2_pilot/run_01

# 同一批日志离线重算；没有重跑模型
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B scripts/environments/run_lifecycle_stall_release_pilot.py --output-dir logs/scan_assignment/20261105_lifecycle_h2_pilot/run_01 --reduce-only
```

两个测试 PASS：真实模型收尾未完成时取消被拒、原 Owner 保留且 peer 不能抢领；实际 Release 与新 Claim 后旧 attempt 的迟到完成被拒，不能进入新的待消费结果。测试不把 stall、Release 或 authority mock 为恒真。首次测试暴露暂时抑制行使用了 -1 action，已改用原合法 NOOP 编码 4，再通过；未改策略或 authority 规则。

六组执行各运行一次，均按 all_completed/horizon 结束，无 implementation_error。首次命令退出 1 是离线归约漏识别新增 `Decision` 诊断事件；已修正解析，将原错误汇总保留为 `initial_reduction_error.json/.csv`，从未改动的六份日志执行 `--reduce-only` 后退出 0，六组 `validation.pass=true, errors=[]`。没有重跑模型、回写事件或调整统计定义。归约独立重建 Claim/Owner/attempt、收尾→Release→接手→Complete、目标身份、完成曲线与终态；另外以一个内存异常前缀确认固定 H 指标保持 null，不扩充未观察未来。

复现时运行同一入口并选取**新的** output-dir；默认拒绝覆盖已有日志。`--reduce-only` 仅适用于已有事件目录且汇总目标尚不存在，不会执行模型。当前本机证据约 2.14MB；日志受仓库忽略规则影响，不意味着新 checkout 自带这些结果。

## 接入原生尚缺的直接接口与停止边界

1. 将当前原生选定阶段的进展义务及实际位置/误差反馈映射为当前 attempt 的卡滞确认；区分正常保持/等待与有进展义务，保留源失效和权限错误的原异常语义。
2. 将模型 STOPPING/READY 替换为真实取消与停止/保持、Camera OFF、未结束操作 drain 及空间可交接证据；普通 stall 在这些事实成立前继续保留原 Owner，不能用模型布尔量证明物理停止。
3. 将该取消事实接入当前 CR12 attempt 的 authority Release/回执退役和临时配对抑制，再由新 Claim 触发现有移动、对位、真实采集/Complete；不能沿用正常案例的四请求总上限阻断合法额外尝试，也不能复用模型完成收据作为 native 完成。

这些是本案例尚未接入/验证的接口边界，不构成本轮追加原生测试的前置清单或运行授权。六组只支持一个固定模型案例。已完成本轮实现、CPU验证及交付；停止于此，不进入其他门控、训练、性能实验或新研究规模。

## 辅助证据对应

| 结论/检查 | 文件 | 定位及限制 |
|---|---|---|
| 固定输入与模型边界 | [冻结配置](../../../../../../../../logs/scan_assignment/20261105_lifecycle_h2_pilot/run_01/config.json)；[可复用配置](../../../../../../../../scripts/environments/configs/lifecycle_h2_model_v1.json) | config_id、原场景/完整目标、horizon_basis、unmodeled；不代表物理模型 |
| 六组结果及完成率曲线 | [results.csv](../../../../../../../../logs/scan_assignment/20261105_lifecycle_h2_pilot/run_01/results.csv)、[results.json](../../../../../../../../logs/scan_assignment/20261105_lifecycle_h2_pilot/run_01/results.json) | validation、metrics、recovery_timeline、final_state、统计吸收尾；未发生阶段有 null 原因 |
| 实际恢复与消融占有 | [A事件](../../../../../../../../logs/scan_assignment/20261105_lifecycle_h2_pilot/run_01/persistent_stall__recovery.jsonl)、[B事件](../../../../../../../../logs/scan_assignment/20261105_lifecycle_h2_pilot/run_01/persistent_stall__persistent_assignment.jsonl) | seq、业务时间、attempt、goal、authority_ref、End；其余四份同目录 |
| 可重复入口/边界测试 | [运行入口](../../../../../../../../scripts/environments/run_lifecycle_stall_release_pilot.py)、[两个短测试](../../../../../../../../source/isaaclab_tasks/test/test_lifecycle_h2_model_bridge.py) | 正式链真实执行；CPU模型不替代 native |
| 首次归约错误保留 | [原错误汇总](../../../../../../../../logs/scan_assignment/20261105_lifecycle_h2_pilot/run_01/initial_reduction_error.json) | Decision 未识别；不是六组运行结果失败，也不是当前统计 |
