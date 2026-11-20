# S3-C0-R1：Capacity / Actual Identity / Explicit Validity 最小实现报告

执行日期：2026-11-16（机器本地日期，Asia/Shanghai）。

结论：`S3_C0_R1_CAPACITY_IDENTITY_VALIDITY_CPU_PASS` / `AWAITING_GPT_REVIEW`。

已新增独立的容量表示模块及 T1–T10 CPU 定向测试。Validity 按研究者本轮确认采用方案 B：Actor 与 Critic 都追加 Robot-valid / Task-valid，同时独立保留布尔 validity。原 actual-domain v2 snapshot 保持原类型、身份、尺寸和数值。测试证明表示转换正确；不证明动作采样、训练、checkpoint 或原生 CR12 执行能力。

## 1. 起点、授权与修改范围

- 仓库：`E:\Project\IsaacLab_HARL`，分支 `main`。
- 起点 HEAD：`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`。
- 起点 tracked dirty、untracked、Git index 均为空。本轮未执行 Git 写操作。
- 技术基准：[v0.3 bounded-capacity Independent HAPPO 修订](LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md)，尤其 Capacity/Actual、validity、block padding、identity 与 R1 范围。本轮方案 B 的确认更新了 v0.3 当时“validity 待选”的状态；历史正文不改写。
- `10/300` 仅为 CPU 测试候选容量，没有设置正式入口默认容量。

本轮文件共五个：

| 文件 | 变化与用途 |
|---|---|
| [assignment_bounded_policy_representation.py](../../../assignment_bounded_policy_representation.py) | 新增生产表示模块；无模型、动作或运行入口接线 |
| [test_assignment_bounded_policy_representation.py](../../../../../../test/test_assignment_bounded_policy_representation.py) | 新增十项 CPU 语义测试 |
| 本报告 | 新增 R1 实施和复核依据 |
| [TASK_PROGRESS.md](../../TASK_PROGRESS.md) | 最小前插 R1 最新交接，原内容保留 |
| [REPORT_INDEX.md](../../REPORT_INDEX.md) | 最小前插主报告导航，原内容保留 |

没有修改已有生产源码、原 v2 snapshot/schema、模型、配置、CR12 控制、HARL 安装包、S2 分析脚本或 S1/S2/S3 历史报告。

## 2. 数据契约与身份边界

`PolicyCapacity(M_max, N_max)` 是调用方显式提供的不可变小型值对象，不是新配置管理器。它以现有 v2 dimension 函数派生方案 B 的 Actor/Critic 长度，`action_dimension=N_max+1` 只提供元数据，不创建 Action Layer。

`EntitySlot(external_key, actual_id, slot)` 明确保留外部 key、内部 ID、policy slot。`ActualPolicyIdentity` 保存 `instance_id`、`taskset_id`、有序 robots/tasks tuple 和原 `EventPolicyEvidenceIdentityV2` 引用。

- `M_actual=len(robots)`、`N_actual=len(tasks)`，不另存可漂移的实际计数。
- 检查原 canonical identity 的实际 M/N 与记录长度一致。
- 机器人外部 key 必须按原 v2 scale 的 `ordered_agent_names` 顺序匹配；内部 task IDs 必须按 `ordered_task_ids` 匹配。
- 本轮只接受 `actual_id=r, slot=r` / `actual_id=t, slot=t` 的前缀映射，拒绝重复身份、重复内部 ID、非前缀映射及容量溢出。没有裁剪或排序。
- Task 外部 key、instance/taskset 引用由调用方显式提供，作为来源标识保存；本模块不读取 CSV/场景，也不独立证明外部 key 与某个原生任务文件的真实性。
- Projection 要求 `actual.canonical_identity is snapshot.identity`，保留原 canonical 对象，不伪造其 M/N。

`mapping_identity` 用版本、instance/taskset 与显式有序记录计算稳定 SHA-256；不依赖对象地址、文件系统顺序、字符串排序、pose 排序、transition 数字或容量。同一实例的映射记录不可变；重复投影和重新 capture 相同记录得到同一 mapping identity。不同实例可以有相同内部 task0，但外部 taskset 和物理位置不同。

R1 是纯表示接口，没有 Episode driver 或全局映射注册表。Episode 内持续复用同一 ordered mapping 是调用契约；不会在此新增跨调用历史数据库。后续 R3 应保存并核对每个历史样本的映射及 canonical 引用。

## 3. 输出、版本与使用边界

入口为 `project_bounded_policy_observation(snapshot=..., actual=..., capacity=...)`。它消费已经由原 v2 projector 解释的真实 snapshot，返回独立的 `BoundedPolicyObservation`：

| 属性 | 含义 |
|---|---|
| `actor_obs` | `[E, M_max, Da]`，固定容量的表示存储 |
| `semantic_share_obs` | `[E, Dc]`，集中 Critic 表示，不带 Actor identity |
| `robot_valid` / `task_valid` | `[E, M_max]` / `[E, N_max]`，独立布尔存在性 |
| `capacity` / `actual` | 容量、实际实体记录及 mapping identity |
| `source_snapshot` | 原 canonical snapshot 引用，可追溯原 publication、episode、transition、physical evidence |
| `actor_block_layout` / `critic_block_layout` | 具名 block、解析后 shape、flatten 起止 offset |
| `schema_identity` | 固定容量及完整表示定义的稳定摘要 |

版本：

- Policy schema：`bounded_policy_observation_schema_v1`。
- Validity：`robot_valid_task_valid_append_v1`。
- Mapping：`actual_to_capacity_prefix_mapping_v1`。

Schema identity 包含容量、上述版本、源 schema/contract 版本、源 descriptor block 定义、float32 类型、保留实际归一化与 sentinel 搬迁约定。同容量、不同 actual M/N 的输出共享 schema identity；其实际来源与映射由 `actual` 和 `source_snapshot` 分别追溯。摘要不是 checkpoint manifest，也不代表模型权重兼容性已经验证。

输出对象不可直接构造；tensor 属性返回 detached clone，布局和身份为不可变对象。它不是原 `EventPolicyEvidenceSnapshot` 或 I2 bundle，未混入旧 Collector。Projection 本身不证明 live freshness；执行型消费者仍须使用原 canonical freshness 检查。

## 4. Block 布局及 Padding

实现直接读取 `build_assignment_event_profile_schema_v2_descriptor`，解析 `M/N/M+1/N+1` symbolic axes，计算 source/target offsets。没有复制另一份生产字段清单。投影前核对源布局的 order/name/start/stop/semantic shape、tensor 维度、dtype/device、finite 值，以及 Actor identity 和 Actor/Critic 公共块一致性。

| Block | 转换 |
|---|---|
| Actor Robot Identity | 真实 actor slot 的前缀 one-hot；不存在的 actor row 和 identity 列为 0 |
| Global Robot Physical State | 按 robot 轴拷贝实际值；无效实体包括 scanner quaternion 整块为 0 |
| Global Robot Lifecycle State | 真实 lifecycle/availability 值不变；无效 row 全 0 |
| Task Pose | 实际 task 轴按原顺序拷贝，位置、姿态、归一化均不改 |
| Task Lifecycle State | 实际 one-hot 不变；无效 task 无任何合法 lifecycle one-hot |
| Task Ownership | 真实 owner 列前缀拷贝，UNOWNED 列迁移，详见下一节 |
| Current Robot Owned Task | 真实 task 列前缀拷贝，NO_TASK 列迁移，详见下一节 |
| Failed-pair | 只拷贝 actual robot/task 矩形，无效 pair 全 0 |
| Explicit Physical Feasibility | 同一实际 pair 矩形保留，不与 failed-pair 合并 |
| Geometric Pair Ranking Cost | 保留原同边界来源与归一化，padding 为 0 |
| Robot Workload | 保留原 `completion_count/N_actual`，不除以 `N_max` |
| Episode Progress | 保留原实际 horizon 的物理进度，不改变时间分母 |
| Robot-valid | `r < M_actual`，同时追加到 Actor 和 Critic |
| Task-valid | `t < N_actual`，同时追加到 Actor 和 Critic |

公共块和 R/V 在所有容量 actor row 中重复，只有真实 actor row 有 identity one-hot。不存在 actor row 的公共全局上下文并非全零；它是存储载荷，不表示存在虚拟机器人，也不授权调用缺席 Actor。机器人自身物理/lifecycle/owned-task 对应的无效槽位全零。是否调用 actor、DVM 和 mask 留给 R2/R3。

R/V 是存在性，不是 availability、lifecycle、DVM 或动作 mask。CPU fixture 中 EXECUTING robot、CLAIMED/COMPLETED task 仍为 valid。Padding 不写回 Authority，不构造虚拟实体，不将全零 quaternion 送回需要真实几何的 canonical factory。

## 5. 两个 Sentinel 的定向语义

Task ownership 的 `[N_actual, M_actual+1]` 转为 `[N_max, M_max+1]`：

- 真实 owner ID 的列原样映射至前缀容量列。
- 原 `M_actual` 列搬到 `M_max` 列。
- 无效 task 整行 0，真实 task 的非实体 robot 列也为 0。

Current owned task 的 `[M_actual, N_actual+1]` 转为 `[M_max, N_max+1]`：

- 真实 task ID 列原样映射至容量列。
- 原 `N_actual` 列搬到 `N_max` 列。
- 无效 robot 整行 0，真实 robot 的非实体 task 列为 0。

T5 用 M2/N4 → 10/300 检查：task0 仍由 robot0 拥有；task1 UNOWNED 从列 2 搬到列 10，旧列 2 为 0；robot0 当前 task0 保持；robot1 NO_TASK 从列 4 搬到列 300，旧列 4 为 0。所有真实实体对应行仍恰有一个有效 one-hot；T6 检查无效行不出现 UNOWNED/NO_TASK。

这两个 observation sentinel 与动作 `NO_CLAIM` codec 是不同边界；R1 没有实现或验证后者。

## 6. 维度与实际配置

`Da = 5*M_max*N_max + 24*M_max + 14*N_max + 1 + M_max + N_max`。

`Dc = 5*M_max*N_max + 23*M_max + 14*N_max + 1 + M_max + N_max`。

测试全部使用 CPU、E=2 synthetic fixture，经真实 v2 physical capture 与 canonical snapshot factory 后投影，并非原生场景采样。

| Actual M/N | Capacity M/N | Actor Da | Critic Dc | Action 容量元数据 | 每个 env 的 R/V 有效数 |
|---|---|---:|---:|---:|---|
| 2/4 | 10/300 | 19751 | 19741 | 301 | 2 / 4 |
| 3/50 | 10/300 | 19751 | 19741 | 301 | 3 / 50 |
| 5/100 | 10/300 | 19751 | 19741 | 301 | 5 / 100 |
| 10/300 | 10/300 | 19751 | 19741 | 301 | 10 / 300，全部 valid |
| 2/4 | 4/7 | 346 | 342 | 8 | 2 / 4 |
| 2/4 | 2/4 | 151 | 149 | 5 | 2 / 4，全部 valid |

原 M2/N4 v2 仍为 145/143；新表示在相同容量下为 151/149 是显式追加六个 validity 值的结果。旧 W0/W1 没有加载、修改或重新解释。上述 action 元数据没有用于构造或测试模型 Action Layer。

## 7. CPU 测试命令与实际结果

解释器预先核对为 `C:\isaacenvs\isaac45_harl\python.exe`。从仓库根目录执行：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B source/isaaclab_tasks/test/test_assignment_bounded_policy_representation.py
```

实际结果：exit code 0，`Ran 10 tests in 0.138s`，`OK`。

| 测试 | 实际检查与结果 |
|---|---|
| T1 | M2/N4 原145/143、identity 引用、task 顺序及全部真实 block 数值保持：PASS |
| T2 | M3/N50 → 10/300，R/V、19751/19741/301、所有真实槽位、workload=1/50、progress=0.1：PASS |
| T3 | M5/N100 含另一组实际 task pose，经真实 capture；同容量 schema/shape 一致、有效数不同：PASS |
| T4 | actual=capacity=10/300；R/V 全 1，去掉末尾 R/V 后逐值等于原 v2：PASS |
| T5 | owned/unowned、current/no-task 四种情况及两个旧 sentinel 位置搬迁：PASS |
| T6 | 无效 physical/lifecycle/ownership/owned-task/pair 为 0；真实 busy/完成实体仍 valid：PASS |
| T7 | 同 snapshot 重复、同 episode 标识重新 capture 映射稳定；不同 taskset 的 task0/pose 不同；robot-z/robot-2/robot-a 显式顺序保持，不排序：PASS |
| T8 | robot/task 超容量、重复 task ID、重复 robot key、错 slot、外部 key 错序列、canonical 引用不符、源 block offset/shape 与 tensor 长度错误均拒绝：PASS |
| T9 | 原 canonical obs/state/ownership/failed-pair、physical feasible mask 及任务数组不变，identity/scale 引用不变；原 freshness 检查仍通过；返回 tensor 改写不影响封存输出：PASS |
| T10 | 4/7 与 2/4 两种较小容量，所有真实 block 及 validity 正确，不依赖 10/300 常量：PASS |

T8 对本地测试 fixture 的 sealed snapshot 使用 `object.__setattr__` 人工破坏布局/shape，以检查拒绝路径；这不是生产绕过接口，也不改动源 factory。

测试复用既有 B2-I1 CPU fixture 的 canonical namespace package 隔离方式，跳过会引入仿真的包入口，但加载真实 v2 contract、physical capture 和 projector 代码；没有用替代 projector 伪造数值结果。复用文件受 Git 管理，不依赖忽略目录或当天报告脚本。

另执行四项原 v2 最小回归：

```powershell
& 'D:\miniconda3\Scripts\conda.exe' run -p 'C:\isaacenvs\isaac45_harl' python -B -c "import sys; sys.path.insert(0, 'scripts/environments'); import test_assignment_phase_b2_i1_immutable_policy_evidence_current_projectors_pure as t; names = ['test_exact_reference_shapes_and_dimensions', 'test_second_fixed_scale_oracle', 'test_canonical_block_order_offsets_and_normalization', 'test_snapshot_is_detached_from_all_mutable_sources']; [(getattr(t, n)(), print(n + ': PASS')) for n in names]"
```

实际结果：exit code 0，四项均打印 `PASS`。没有重跑旧阶段全矩阵或 optimizer 测试。新模块通过上述测试真实 import；两个新 Python 文件另以内存 `compile(..., 'exec')` 检查语法，无需生成 pyc。

## 8. 保留性与局限

新增代码只进行表示数据一致性检查。异常为 `BoundedPolicyRepresentationError`，不映射到物理 stop、任务失败、Lifecycle 枚举或 CR12 控制条件。没有新增超时、最低 DVM、连续 NO_CLAIM 限制、强制 claim、回零、Camera/IK/reward 条件。

最终只读检查使用 `git diff --check`、`git status --short`、HEAD/index 对比，以及起点记录的 SHA-256/长度：AGENTS、六份 S3 历史报告、S2 诊断报告及脚本均保持；两份导航原内容作为逐字节后缀保留。现有 tracked 源码和模型没有修改，本轮也没有访问或重存旧权重。新增文件内容另作空白及报告链接检查。

本轮未执行：Isaac Sim、AppLauncher、CR12 Runtime、headless、GPU、Actor 构造/推理、optimizer.step、训练、checkpoint 恢复、原生多 Episode、性能 benchmark、包安装或架构调整。

未证明：M3/N50 native、三机器人 Camera 隔离、NO_CLAIM 动作 codec、Sequential Factor 更新、统一 checkpoint、跨规模策略表现、固定 K、多 Episode、Horizon 末槽或正式训练可用性。

## 9. R2/R3 交接与停止点

R1 提供可复用的 `capacity / actual / schema_identity / mapping_identity / R / V / source_snapshot / block layouts`。下一步建议先独立审阅本模块及 T1–T10，确认纯表示边界；获得后续授权后，R2 才接模型维度、独立 actor slots、动作 mask 与版本化 NO_CLAIM 转换。R3 再处理 Collector 历史身份、DVM/factor 和 checkpoint 存取，继续保留实际 canonical domain。

当前没有 R2/R3 接线，也没有更改旧 strict identity 检查。固定 K、reset/Horizon 和 native M3/N50 留在后续阶段。完成 R1 后停止，不自动扩展。

最终分类：`S3_C0_R1_CAPACITY_IDENTITY_VALIDITY_CPU_PASS` / `AWAITING_GPT_REVIEW`。

建议用户手动提交时使用：`feat(mrta): add bounded-capacity identity and validity projection`。本轮不暂存、不提交、不推送。

## 辅助证据对应

| 依据 | 定位 |
|---|---|
| R1 生产实现与异常边界 | [表示模块](../../../assignment_bounded_policy_representation.py) |
| 可复现 T1–T10 | [CPU 测试](../../../../../../test/test_assignment_bounded_policy_representation.py)，运行命令见 §7 |
| 既有 canonical CPU fixture / 四项回归 | 仓库根 `scripts/environments/test_assignment_phase_b2_i1_immutable_policy_evidence_current_projectors_pure.py` |
| 被复用的 v2 descriptor / 原 projector | [schema contract](../../../assignment_event_profile_schema_contract_v2.py)、[evidence](../../../assignment_event_policy_evidence.py) |
| 已接受的设计基准 | [v0.3 修订](LIFECYCLE_MRTA_S3_BOUNDED_CAPACITY_INDEPENDENT_HAPPO_AMENDMENT_V03.md) |

本报告保存本轮命令与实际结果摘要；未另外建立重复日志库存或运行结果包。
