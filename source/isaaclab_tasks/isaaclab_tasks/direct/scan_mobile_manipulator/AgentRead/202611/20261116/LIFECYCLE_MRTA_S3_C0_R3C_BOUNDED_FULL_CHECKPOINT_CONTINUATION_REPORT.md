# S3-C0-R3-C：Bounded Full Checkpoint 与 Fresh Process CPU Continuation

日期：2026-11-16（机器本地日期）。本轮状态：

- `S3_C0_R3C_BOUNDED_FULL_CHECKPOINT_CPU_PASS`
- `FRESH_PROCESS_CONTINUATION_CPU_PASS`
- `AWAITING_GPT_REVIEW`

本报告证明受控 CPU bounded learner 的完整优化状态保存、跨进程恢复及真实 Reviewed HAPPO 续训。用户本轮提供的前提为 R3-B 已通过 GPT review；其历史报告正文及当时状态不作回写。本轮完成后停止，不进入 C1/C2/C3。

## 1. 工作区、修改范围与历史保护

Branch：`main`；HEAD：`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`。开始时 index 为空，两个导航文件已有未提交增量，另有 R1–R3-B 的 14 个 untracked 源码、测试和报告。本轮保留这些工作。

| 本轮文件 | 动作与作用 |
| --- | --- |
| [assignment_optimization_checkpoint.py](../../../assignment_optimization_checkpoint.py) | 修改；在原 checkpoint API 中增加可选、同代发布的 continuation extension，保留 v1 默认行为 |
| [assignment_bounded_policy_checkpoint.py](../../../assignment_bounded_policy_checkpoint.py) | 新增；绑定真实 R3-B 完成事实、容量语义、RNG、优化及 restart 进度 |
| [test_assignment_bounded_policy_checkpoint.py](../../../../../../test/test_assignment_bounded_policy_checkpoint.py) | 新增；六组 CPU 测试，包括顺序启动的独立 A/B 子进程 |
| 本报告 | 新增；本轮唯一报告 |
| [TASK_PROGRESS.md](../../TASK_PROGRESS.md)、[REPORT_INDEX.md](../../REPORT_INDEX.md) | 仅在原始字节前追加本轮导航 |

本轮没有执行 Git staging、提交或历史改写。没有修改 R1/R2/R3-A/R3-B 源码及测试、研究协议、历史报告、安装环境 HARL、Lifecycle Authority、Reward、原 GAE、Reviewed Loss/Factor 或 CR12 执行合同。原 Phase B 历史内容保留。最终核对范围包括开始时记录的 25 个文件；允许变化仅为原 checkpoint 模块与两个导航前缀。

## 2. Phase B 复用与版本边界

复用 [原 Phase B closure](../../202609/20260924/PHASE_B_FINAL_CLOSURE_REPORT.md) 对应的 `assignment_optimization_checkpoint.py`：原 progression tracker、runtime guard、严格 inventory/hash 检查、CPU snapshot、staging/readback、generation 发布、latest 指针及失败 apply rollback。

原 `lifecycle_mrta_optimization_checkpoint_v1` 默认路径保持 populated Adam 要求。传入 continuation 才启用 `lifecycle_mrta_optimization_checkpoint_v2`，在同一 generation 中加入 `continuation/state.pt`，由同一 manifest 的 coverage、组件 inventory 和 SHA256 管理。没有另建平行 checkpoint 发布系统，没有在旧 generation 外附加 sidecar。

v2 必须提供 continuation target；不能忽略扩展后仅加载模型。bounded target 也不会把 v1 当作完整 bounded 状态。目标先完成结构、语义、模型、Adam、LR、扩展和 RNG 验证，再开始 apply。

## 3. 完整状态覆盖与身份分层

| 状态 | 持久化及检查 |
| --- | --- |
| Capacity 内所有独立 Actor | 固定 slot 顺序保存所有模型，包括当前 inactive slot |
| 所有 Actor Adam | 保存 param groups、LR、全部 state、exp_avg、exp_avg_sq、step；逐 Actor 绑定真实累计 step |
| 集中 Critic 与 Adam | 同样保存完整模型、groups、moments 和真实 step |
| ValueNorm | 保存原模块完整 state_dict，恢复后继续原更新 |
| LR 与 optimization progression | 保存 completed/next update、总 update budget、linear schedule position；核对已使用 LR，下一次采样前应用下一 LR |
| Sample/Episode | 累计 consumed D12、逐 Actor sample counts、completed/interrupted episodes、restart count/events |
| 最后消费记录 | rollout slot、完整 namespace transition keys、mapping identity、behavior policy version |
| 运行来源 | actual instance/taskset、M/N、外部键与实际 ID/slot、episode/transition generation、最后 source |
| 实现来源 | repository HEAD、Reviewed repository source hashes、installed HARL hashes，以及本轮 adapter/checkpoint source hashes |
| RNG 与顺序 | 实际使用的 Python、NumPy、Torch CPU、具名 CPU generator 状态，以及 Actor order 的确定性 seed 推导 |

模型兼容配置与 actual provenance 分开。严格兼容配置包含容量、policy schema、显式 R/V、prefix mapping、codec、容量 NO_CLAIM、Actor slot 顺序、输入维度、model/algo 参数、K/E/GAE 语义、reward contract、LR schedule 和 RNG inventory。actual taskset 名称、实际 M/N 不是禁止跨实例加载的相等条件；它们作为来源记录保留。相同容量及语义允许换 actual 实例；容量、schema、codec、slot 顺序不匹配拒绝加载。

## 4. 合法空 Adam

v2 continuation envelope 明确记录每个 Actor 和 Critic 的真实累计 step。累计 step 为零只允许空 optimizer state；其 groups、参数数量、参数绑定及选项仍须合法。累计 step 大于零必须覆盖全部参数，不能缺项、重复 ID、缺 moment、moment shape/dtype 错误或 step 与历史不符。目标 optimizer 须为实际 Adam。

旧 v1 未提供 step 历史时维持原 populated-state 检查。没有用 dummy backward、假 optimizer.step 或补造 moment 初始化空 Adam。首次激活的 Actor 由后续真实更新创建 state。

## 5. RNG、Actor order 与进度

默认使用真实 categorical policy 所需的 Torch CPU RNG。Python/NumPy 和具名 CPU generator 由调用方显式声明；本测试实际使用这些来源产生 reward offset、任务姿态/实例扰动，policy 使用真实随机采样及其 logprob。没有持久化虚构的 CUDA 状态。

Actor order 复用 Reviewed 确定性规则：`order_seed_base + next_update_index - 1`。本轮 base 为 0，A order 为 `[0,1,3,2]`，B 为 `[1,3,2,0]`。验证 RNG 状态时使用私有 Random/RandomState/Generator，不消费 live RNG。

保存 groups 的 LR 是刚完成 update 所使用的 LR；progression 保存下一 update 位置，下一轮 collection 开始前应用下一 LR，沿用 Phase B 约定。累计 D12 必须与已完成更新数乘 K/E 一致；该版本只承诺固定 K/E 的 supplied rollout，不实现连续 collector。

## 6. 两类 checkpoint 与 restart

两类保存都要求本进程真实完成 R3-B Reviewed S0–S10 事务、quiescence 验证通过、progression 一致、没有 active/unconsumed rollout，也不能处于 poisoned 状态。

- `strict_boundary`：源 Episode 已自然结束。测试使用 K1、actual M1/N1，完成唯一任务后真实更新并保存；恢复到同容量的新 M2/N4 Episode，completed episodes 保留为 1，interrupted 为 0。
- `optimization_state`：完整 update 已完成但源 Episode 仍 active。保存仅 snapshot，不 reset、不 release、不推进 lifecycle、不改权重、optimizer、RNG 或进度。恢复时必须显式绑定未步进的新 Episode，记录旧/新来源和 interruption；不恢复物理状态。

`optimization_restart` 不是 Horizon。记录的 generated_reward=0、generated_terminal=false；旧 active Episode 不计为完成，也不会在历史中补插 terminal/reward。restart 时 canonical transition generation 必须为 -1。partial rollout 保存拒绝；active Episode 的 strict 保存拒绝。

## 7. Process A → exit → Fresh Process B

测试父进程用 `subprocess.run` 等待 A 退出码 0 后才启动 B，两者独立解释器、PID 和新建模型；跨进程只传 checkpoint 文件及 JSON receipt，没有复用 Python live object。

容量为 M_max=4/N_max=8，E1、K4、非 recurrent、原 `[256,256]` 模型，update budget=12。A 复用 R3-B 的 actual M2/N4→M3/N5 混合历史：仅 M2 无法真实激活 slot2，故为覆盖 `[1,0,1,0]` 和 trained-but-inactive 恢复，使用合法的混合 fixture。Fresh B 使用新 taskset、actual M2/N4，使 slot1 首次更新、slot2 暂不活跃。4/8 是 CPU fixture；10/300 仍仅是容量候选。

| 事实 | A 完成并保存 | Fresh B 严格加载 | B 真实续训后 |
| --- | --- | --- | --- |
| PID | 14460 | 32932 | 32932 |
| actual M/N | 四行依次 2/4、2/4、3/5、3/5 | 新 taskset 2/4 | 2/4 |
| Actor 累计 step | `[1,0,1,0]` | `[1,0,1,0]` | `[2,1,1,0]` |
| Adam 实际 step 集合 | `[[1],[],[1],[]]` | 完全一致 | `[[2],[1],[1],[]]` |
| Critic 实际 step | 1 | 1 | 2 |
| completed/next update | 1 / 2 | 1 / 2 | 2 / 3 |
| LR schedule position | 2 | 2 | 3 |
| Actor/Critic groups LR | 0.0004583333333333333 | 完全一致 | 0.0004166666666666667 |
| consumed D12 | 4 | 4 | 8 |
| completed Episodes | 1 | 1 | 1 |
| restart/interrupted | 0 / 0 | 0 / 0 | 1 / 1 |

A 保存前后完整 snapshot 相等，当前 canonical publication 对象身份不变。B 在任何 policy sampling 之前完成严格加载，全部模型、完整 optimizer dict（含 groups/LR）、ValueNorm、progression、runtime metadata 和 RNG digest 与 A 保存状态相等。

以下为摘要 SHA256 前 16 位；完整摘要在紧凑日志中，比较使用完整摘要。

| 组件 | A-save = B-load | B 真实更新后 |
| --- | --- | --- |
| Actor0 weights | `809c2a2102af1fcd` | `6b3e3d4a38e63a2f` |
| Actor1 weights | `d2d5b5946af5d94a` | `f54ba17cd00d43be` |
| Actor2 weights | `a7ac1d218eef0b71` | 保持相同 |
| Actor3 weights | `b0d59188c1358d40` | 保持相同 |
| Actor0 Adam | `0188f90d63b445cd` | `d6aa4c9092c6dec4` |
| Actor1 Adam | `8161aaa94bce01a1`（state 空） | `7837fa35085654c5` |
| Actor2 Adam | `99af22e4fa012df1` | moments/step 不变；group LR 按 schedule 前进 |
| Actor3 Adam | `8161aaa94bce01a1`（state 空） | state 仍空；group LR 按 schedule 前进 |
| Critic weights | `3c075b7ea9ad0968` | `78c646cd09bb58ff` |
| Critic Adam | `cc578f7f28b7dd72` | `2a53356805183b6b` |
| ValueNorm | `a475b726738e6be1` | `d5751e5b38ec17e3` |
| Continuation metadata/RNG | `fa3c42818bbffb67` | `66671ec8d0ea6a60` |
| RNG | `86265f736508c72a` | `61ed7a1556225a07` |

B 首次实际 RNG draws 等于 A 保存时对克隆状态的预览：`[0.5616838928743442, 0.9796461573123091, 0.7384080290794373, 1]`，顺序为 Python、NumPy、Torch CPU、具名 instance_selection generator。之后执行新 D12 历史与原 R3-B 真实更新；Actor0/1、Critic 和 ValueNorm 均发生变化。

## 8. Atomic save、拒绝与 rollback

完整扩展复用原 staging/readback/generation/latest 流程。注入 generation 已发布但 latest 尚未更新的失败后，旧 latest 字节及旧 generation 权威保持不变，live 状态/RNG 不变，无 staging 残留；允许保留原语义下未被 latest 引用的完整 generation。

负向测试实际覆盖：capacity/schema/codec/slot-order 语义不匹配、缺 latest、continuation 文件损坏导致 digest mismatch、partial 保存、active Episode strict 保存、旧 v1 空 Adam 拒绝、v2 非法缺项/step/moments/groups/options、保存 LR 与已完成 schedule 不一致。

apply failure 注入于 `after_all_components`，此时模型、Adam、ValueNorm、progression 及 runtime/RNG 已应用。原 loader 的 rollback 恢复全部目标摘要，active_load 清除，之后同一目标成功加载合法 checkpoint。失败时不留下半恢复 learner。rollback 自身失败仍由原 runtime guard poison 机制处理；本轮没有专门制造 rollback 自身失败。

## 9. 实际 CPU 命令与结果

工作目录均为 `E:\Project\IsaacLab_HARL`，解释器确认来自 `C:\isaacenvs\isaac45_harl\python.exe`。下列命令均实际执行，退出码均为 0。

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_checkpoint.py
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_representation.py
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_actions.py
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_history.py
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_update.py
& 'D:\miniconda3\Scripts\conda.exe' run -p C:\isaacenvs\isaac45_harl python -B -c "import sys,unittest; sys.path.insert(0,'scripts/environments'); import test_assignment_phase_b2_t4_ckpt1_optimization_checkpoint as t; names=['test_01_roundtrip_all_state','test_03_generations_and_failed_save_preserve_authority','test_04_failed_apply_rolls_back_every_target','test_06_static_source_guards']; suite=unittest.TestSuite(t.OptimizationCheckpointQualification(n) for n in names); result=unittest.TextTestRunner(verbosity=2).run(suite); sys.exit(not result.wasSuccessful())"
```

| 测试组 | 结果 | 实际耗时 |
| --- | --- | --- |
| R3-C checkpoint 最终运行 | 6 tests / OK；A/B 子进程均 exit 0 | 13.439s |
| R1 representation | 10 tests / OK | 0.090s |
| R2 actions/models | 12 tests / OK | 3.812s |
| R3-A history | 10 tests / OK | 2.139s |
| R3-B returns/update | 10 tests / OK | 2.500s |
| 原 Phase B checkpoint 四项定向回归 | 4 tests / OK | 1.372s |

R3-C 六组分别承载 fresh process、strict/partial boundary、incompatible/incomplete/corrupt load、apply rollback、Adam/LR validation、failed save 等检查点。首轮 6 tests/18.868s 同样通过；随后补强历史 GAE 配置、来源 hashes、保存 LR 验证和负向断言，再完成上表最终运行。本轮没有测试失败被掩盖，也未重跑历史 native qualification。

唯一保留的紧凑运行证据为仓库相对路径 `logs/scan_assignment/20261116_s3_c0_r3c/attempt_02/cpu_checkpoint_tests.txt`；该目录沿用已有 ignore 规则，不纳入 Git。日志包含全部 fresh-process 摘要及 test runner 结果，不包含 weights。日志 SHA256：`5352d0676df5ddcefbaa44775d873b0f1a53f13bd88c42bc1cf099ea233375c5`。

A 临时 generation 身份为 `C:\Users\33506\AppData\Local\Temp\bounded-r3c-duk2_cu5\checkpoint\generation_00000000`，manifest SHA256：`7f30e948aeb59e37951461be9703548da6387a74dbc07e98a462a7b3c58e5913`。临时目录在安全确认 OS temp 父目录后由测试自动清理；此路径是本轮测试身份记录，不是仍可下载的 checkpoint。没有清理 ignored 历史日志。

## 10. 收口检查与未执行边界

最终检查通过：三个本轮 Python 文件内存语法编译、三个 Python 文件及本报告空白检查、报告六个相对链接与两个新导航链接、`git diff --check`。开始时 25 个基线文件中，24 个文件或导航原始字节后缀 SHA256 一致；唯一预期变更为原 checkpoint 源码。HEAD/branch 未变，index 仍为空。实际工作区为三个 tracked modified（checkpoint 与两个导航）及 17 个 untracked（原14项加 adapter/test/本报告）。Git 仅提示既有 LF/CRLF 转换警告，没有 whitespace error。

收口语法检查第一次通过 `conda run ... python -c` 传入多行参数时，Conda wrapper 报 `NotImplementedError: Support for scripts where arguments contain newlines not implemented`，退出码 1，Python 检查尚未执行。改用同环境单行 `-c` 后语法/空白/链接检查退出码 0；没有修改环境，也没有因此重跑已通过的学习测试。

本轮没有启动 Isaac App、native CR12、GPU 或 formal training；没有实现 fixed-K 连续采样 driver、native reset 接线、物理状态恢复、native Horizon 末槽缺口修复、M3/N50 原生验证、baseline/camera/headless 改造，也没有性能或泛化结论。

后续原生训练仍需另行审阅并授权：把已验证的 supplied rollout 与 checkpoint adapter 接入真实完整 CR12 collector/driver；建立 native reset 与中断 provenance；处理既有 Horizon 边界；验证实际 M3/N50 及多规模实例的执行合同、容量/资源预算与端到端恢复。CPU 模块通过不能替代这些验证。

本阶段仅判定 `S3_C0_R3C_BOUNDED_FULL_CHECKPOINT_CPU_PASS`、`FRESH_PROCESS_CONTINUATION_CPU_PASS`，保持 `AWAITING_GPT_REVIEW`。停止实施，等待独立审阅。
