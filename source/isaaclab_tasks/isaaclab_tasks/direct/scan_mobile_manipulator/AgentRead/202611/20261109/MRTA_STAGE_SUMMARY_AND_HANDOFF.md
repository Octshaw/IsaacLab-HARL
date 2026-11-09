# Lifecycle MRTA 阶段总结与换窗交接

日期：2026-11-09。目的：保存当前已完成成果与本地版本，停止扩展开发。**Phase B 已关闭；原 CR12 正常完整运行目标已经完成。** 原生故障恢复是新增能力，不是原目标的未完成部分。本报告按最新用户审阅状态统一导航，不回写原报告形成时的待审、失败或预算文字。

## 1. 当前成果与证据边界

研究主线是生命周期约束下的任务分配、执行反馈与合法交接。本阶段已分别建立真实 CR12 正常执行基线和受控 CPU 模型中的 H2 释放/接手机制证据；二者不能互相替代。

| 成果 | 已完成结果 | 证据层级与限制 |
|---|---|---|
| Phase B | 已关闭 | 保留既有结论，本轮不重新验收 |
| CR12 固定 E1/M2/N4 共享任务 nearest 正常闭环 | 4 个不同任务 C、4 delivery、Camera/adapter 退役各 4、4 图像、ACK1；完整独立复核及资源关闭通过 | 原成功执行版本的原生证据；不是当前全部源码统一验收 |
| 成功运行后 helper grace 补丁 | 对应 CPU 证据为 5 个方法、12 个子例 | 后补，未原生复验 |
| M31/M33 局部等价去重 | 安装误差及 route pose/pair 结果局部复用；6 个不同测试方法通过 | CPU 证据；保护、首错、阈值保持；不宣称实测提速 |
| M32 | 因 numeric/context 首错兼容性保留原实现 | 合理保留决定，不是必须继续修的欠账 |
| H2 模型六组 | 正式生命周期软件链实际 Release 与跨机器人新 Claim | 执行器为 CPU 模型，不是 CR12 原生恢复 |
| 原生 H2 | SOURCE＋CPU 方案完成，已取得限定设计接受 | 生产接线未实施、App 未运行；候选与计划预算保留，预算不是运行授权 |

CR12 原生基线的分配为 r0:t1→t0、r1:t2→t3，请求数 [2,2]；557 D12、6684 业务 interval、6686 physics，makespan 55.7000029s、AUC_H 0.74787234。独立复核 `verified=true`、`complete=true`、`errors=[]`；40 个所属身份自然 exit0，force/残留为 0。报告同时保留 `STOP_UNCONFIRMED` 和 `app.close()` 返回未观测边界，资源关闭 PASS 不改写这些事实。详见[原生正常基线主报告](../20261105/CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md)。

H2 模型共享固定配置、dt=0.1s、H=60s：

| 扰动 | 生命周期恢复方法 | 持续占有消融 | 限定结论 |
|---|---|---|---|
| 无扰动 | 4/4，9.4s | 4/4，9.4s | 本配置正常完成一致 |
| 短暂停顿 | 4/4，9.7s | 4/4，9.7s | 零误释放 |
| 持续卡滞 | 4/4，12.0s | 实际运行至 H=60s，3/4 | 恢复方法完成同一任务的合法释放和跨机器人新接手 |

持续卡滞恢复时间线：r1/t0 Claim 3.6s，注入 3.9s，失败检测 4.8s，teardown 与 Release 5.0s（seq153），r0 新 Claim 5.0s（seq154），同一目标 Complete 12.0s（seq296）。同时间的 Release/Claim 有明确顺序，不是绕过 authority 改 Owner。最初六组执行均正常结束，但离线归约不识别 `Decision` 导致 CLI exit1；仅修复归约并对同一批日志 `--reduce-only` 得到六组通过，没有重跑模型。原始事件和初次错误汇总保留本机；[模型主报告](../20261105/LIFECYCLE_STALL_RELEASE_REASSIGN_PILOT_REPORT.md)保留配置、时间线、修复原因与原命令。本结论不外推为多 seed 性能、动力学或原生恢复证据。

## 2. 当前源码与入口

整理开始时实际 Git 为 `main`，HEAD `b8c04d87db4eb720e845b4ebe794761f44d59ea5`（`feat(cr12): add dual-robot execution and shared-task handover`）；index 为空，有 19 个 tracked dirty 文件及 506 个 untracked 文件。该 HEAD 不是最近成功运行的源码快照；成功运行时的 `executed_sources/` 位于本机日志，当前提交保存的是当前选定源码。

当前源码相对原成功执行版的已知后补是 helper grace 和 M31/M33；M32保持。H2 模型新增模型适配器及正式 runtime-domain 接受模型报告的接口。原生 H2 四份候选只在隔离脚本中，未接生产。详见[去重记录](../20261105/CR12_SOURCE_CHECK_DEDUPLICATION_REPORT.md)、[原审计](../20261105/CR12_EXECUTION_GATE_SIMPLIFICATION_AUDIT.md)及[审计明细](../20261105/CR12_EXECUTION_GATE_SIMPLIFICATION_DETAILS.csv)。本轮不重统计门控，不把两处重复实现去重说成删除安全约束。

| 用途 | 实际入口与配置 | 原命令/证据入口 |
|---|---|---|
| CR12 正常共享任务 | `scripts/environments/supervise_cr12_shared_speed_margin.py` → `run_cr12_shared_speed_margin.py`；`configs/cr12_shared_task_m2n4_development_v1.json`；profile `cr12_task_station_lifecycle_m2n4_shared_eval_speed_margin_v2`；nearest；`fixed_5s_active_scope_v1` / 5.0s；`failed_closeout_v1` | [原生主报告](../20261105/CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md)的 prepare/运行命令与原 run-group |
| H2 六组 CPU 模型 | `scripts/environments/run_lifecycle_stall_release_pilot.py`；`configs/lifecycle_h2_model_v1.json`；模型/bridge/evaluation 及 `assignment_model_execution_adapter.py` | [模型主报告](../20261105/LIFECYCLE_STALL_RELEASE_REASSIGN_PILOT_REPORT.md)的原运行、归约和两个边界测试命令 |
| 原生 H2 设计候选 | `logs/scan_assignment/20261109_cr12_h2_native_design/repro/h2_{arm,release,space}_candidate.py`、`h2_camera_boundary_probe.py` | [原生 H2 方案](CR12_H2_NATIVE_STALL_RELEASE_REASSIGN_PLAN.md)的四项隔离 CPU 命令；不属于正式生产入口 |

以上用于定位已有入口与复现记录，不授予再次运行权限；不要直接重用已消耗的原生 run-group。固定环境仍为 `C:\isaacenvs\isaac45_harl`，Conda 为 `D:\miniconda3\Scripts\conda.exe`。

原生 H2 的限定设计是合法 r0/t0 到站、Camera ON 前限制定位参考，原监视器实际 NO_PROGRESS 后以 last committed q 取消保持，保持 Owner 退至 t1，再由原 authority Release，nearest/resolver 决定新 Claim。CPU 已支持关键接口与名义路线；真实移动 Camera 的 ON 前无数据取消退役仍是未接线接口。短业务候选的物理与 Camera 是替身。设计接受不等于原生恢复成功，也不构成本轮继续接线的要求。

## 3. 本次版本保存范围

- **正式执行源码及直接依赖**：共享场景/评价/speed margin、M2 runtime/control/bridge/Camera/独立复核、主线程交接、固定 5s 及关闭链；它们直接继承的 carrier、mounted、arm、双任务支撑与监督器冻结输入，相关配置、fixture、测试。部分早期名称的 probe 文件仍被当前 `REQUIRED` 清单引用，因此保存；不据此声称这些分支均在当前基线运行。
- **CPU 后补与模型实现**：helper grace、M31/M33 及其已有测试；H2 模型入口、固定配置、模型适配器、正式链桥接/归约和边界测试。
- **文档与必要小证据**：当前规则、导航、阶段主交接、基线和累计实现来源报告、审计/去重报告、H2 原报告与小型结果快照。既有报告保留原文，不把旧失败改写为成功。
- **仅设计材料**：原生 H2 方案、四个隔离候选脚本及四项 CPU JSON。候选 `.py` 逐文件保留在原 logs/repro 路径，因为其 `ROOT=Path(__file__).resolve().parents[4]` 依赖此层级；仅精确纳入这四个脚本，不修改 ignore、不纳入整个 logs 目录。

旧 L1/L2/L3 学习与录像改动、闭包外历史入口/测试、字节归档和 ZIP 留在原工作区。`_cr12_runtime_support.py` 的旧 fixed-scene mobile 扩展不属于当前调用所需差异，留 unstaged；当前链所用已有几何函数保持。同文件混合的 `_cr12_camera_capture.py` 仅在暂存内容中排除旧 L3 配额 16 及对应说明，保留当前最大 4 请求支持；工作区原文件不变。这是提交范围分离，不是本轮更改正常执行合同，亦不声称该提交经过新测试。

必要小结果按原字节复制，来源未移动、删除、重压缩或重 hash：

| 已纳入小结果 | 原本机来源 |
|---|---|
| [模型配置](mrta_stage_evidence/h2_model/config.json)、[六组表](mrta_stage_evidence/h2_model/results.csv)、[完整小型结果/时间线](mrta_stage_evidence/h2_model/results.json)、[完成曲线](mrta_stage_evidence/h2_model/completion_curves.png) | `logs/scan_assignment/20261105_lifecycle_h2_pilot/run_01/` 同名文件 |
| [Arm CPU](mrta_stage_evidence/h2_native_design/h2_arm_cpu.json)、[Release CPU](mrta_stage_evidence/h2_native_design/h2_release_cpu.json)、[Camera 边界 CPU](mrta_stage_evidence/h2_native_design/camera_boundary_cpu.json)、[空间 CPU](mrta_stage_evidence/h2_native_design/space_cpu.json) | `logs/scan_assignment/20261109_cr12_h2_native_design/` 同名文件 |

Git 外仍包括：原生约 4.18GB raw、图像与完整运行目录、原执行源码快照、独立复核/资源原证据、helper grace 原补丁与 CPU 输出；H2 六份事件 JSONL 与初次归约错误；历史日志和字节归档；本次临时提交范围清单。原报告可定位这些本机证据，Git 中的小结果不替代原始流复核。历史导航原文保留，其中部分旧学习、录像、论文审查及字节归档目标仅在本机；本报告的最短阅读路径随提交保存，不宣称全部历史链接在新 checkout 中可达。

外部依赖包括固定 Conda/Isaac Sim 4.5 环境、installed Poisson 等文件、派生 USD 资产、设备/驱动；部分既有模型网格由 Git LFS 管理，需要对应 LFS 对象。`RAL/Lifecycle_MRTA_Paper_Framework_v0.3_Writing_Final.md` 是被本机 exclude 排除的研究参考，不随本次提交保存。因此此 commit 不是完整环境备份，也不保证新 checkout 即刻可运行。

## 4. 新窗口最短阅读与停止边界

1. 当前 [AGENTS](../../AGENTS.md) 与本报告：先确认规则、最新范围和证据层级；[TASK_PROGRESS](../../TASK_PROGRESS.md)/[REPORT_INDEX](../../REPORT_INDEX.md)用于主题定位。
2. [原生正常基线](../20261105/CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md)和[局部去重](../20261105/CR12_SOURCE_CHECK_DEDUPLICATION_REPORT.md)：区分成功执行版与当前源码后补。
3. [H2 模型实验](../20261105/LIFECYCLE_STALL_RELEASE_REASSIGN_PILOT_REPORT.md)及本页结果表；只有讨论新增原生恢复能力时才展开[原生 H2 设计](CR12_H2_NATIVE_STALL_RELEASE_REASSIGN_PLAN.md)。

保留原生 H2 候选、M32、其余门控候选和 UNKNOWN，但不自动推进，也不把它们设为进入训练/评估的前置。下一窗口应重新确认最小研究成果与优先级；固定配置的小规模训练/评估目前只是讨论建议，尚未批准启动。

提交范围核对为 334 个明确路径，约 7.2MB，最大单文件约 227KB；本报告 23 个本地链接存在，八个结果副本与来源逐字节一致，index 与选定路径一致。`git diff --cached --check` 返回 2，只有 21 处原有文件末尾空行提示；保留既有源码/报告字节，未为格式提示改历史。未发现冲突标记或误纳大生成物，未执行完整测试或环境复验。

本轮仅整理文档、复制八个小结果并检查提交所需路径、引用和差异；**没有更改业务源码，没有运行 App、native、训练、模型实验、测试或历史 raw 复核**。最终本地 commit 的自身 hash 在提交后聊天回执给出，不为写回 hash 再提交或 amend。完成本地提交即停止，不 push。
