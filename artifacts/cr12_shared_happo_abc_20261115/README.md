# CR12 Shared HAPPO A+B+C — W0/W1 Actor archive

2026-11-15 S1轻量归档。四个原始文件逐字节复制自：

`logs/scan_assignment/20261115_cr12_fixed5s_handoff_forced_continue_happo_01/attempt_01/shared_learning/`

原目录及原manifest未改写。W0为真实B采集前参数；W1为同一真实on-policy episode完成一次reviewed HAPPO update后的参数，`source_kind=cr12_runtime`、`update_state=S10_COMPLETE`、progression 0→1。Actor顺序为`cr12_0, cr12_1`，任务顺序0–3；固定E1/M2/N4，Actor输入145维，Discrete(5)，NO_CLAIM=4。完整schema、构造参数、原运行与源码身份保存在原manifest。

| 文件 | 作用 |
|---|---|
| W0_actors.pt / W0_manifest.json | 原始W0参数与原始身份manifest |
| W1_actors.pt / W1_manifest.json | 原始W1参数与原始身份manifest |
| [provenance.json](provenance.json) | B真实事务摘要、C关联、原证据文件hash、当前正式源码及历史报告hash |
| [cpu_load_verification.json](cpu_load_verification.json) | 本轮独立CPU进程使用现有loader的严格加载记录 |
| [SHA256SUMS](SHA256SUMS) | 本目录其余7个文件的字节级SHA256 |

这是 **Actor-only snapshot**，不包含Critic、Adam状态、ValueNorm状态或完整优化progression续训协议。manifest中完成更新的progression元数据不能替代这些状态，不能据此恢复正式训练。

从仓库根目录，在具有原HARL及对应Python依赖的环境中，现有路径参数接口可加载归档副本：

```python
from pathlib import Path
import sys
sys.path.insert(0, str(Path("scripts/environments").resolve()))
from _cr12_shared_actor_snapshot import load_snapshot
actors, manifest = load_snapshot(
    Path("artifacts/cr12_shared_happo_abc_20261115"),
    "W1", inference_only=True,
)
```

本轮同时严格加载W0、W1；CPU、eval、requires_grad=false，无优化器、无前向动作比较、无Isaac/PhysX/Camera初始化。原manifest中的绝对运行路径保留为历史provenance；上述loader按传入directory读取四个文件，不需要原B日志目录。环境版本和实际导入HARL源码hash见CPU记录。

归档可独立复制到另一位置供现有loader使用，但这不是完整可迁移原生运行包：当前`FrozenW1Provider.SOURCE`仍绑定原B目录，原生prepare也依赖历史JSON、安装代码、资产及helper身份。未修改原生入口、未测试新机器或fresh clone。下一阶段迁移需另行处理这些明确依赖。

C使用的就是此B W1：deterministic、零训练、权重不变，实际完成3/4任务，1715个D12到原Horizon，ACK=0；独立raw reviewer verified=true/complete=false，资源关闭未通过、physical stop未确认、App.close返回未观察。此关联不将C改写为完整episode PASS，也不改变B的4/4学习闭环结论。

本目录不被忽略，可以由用户明确选择纳入Git；现有`.gitattributes`的`*.pt filter=lfs diff=lfs merge=lfs -text`适用于两个snapshot。未新增LFS规则、未暂存或上传。通过Git迁移需一并传输并取回真实LFS对象；只有pointer不能严格加载。其余JSON/Markdown/hash清单为普通文本。

完整阶段结论、精确提交范围和历史证据边界见[阶段收口报告](../../source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261115/CR12_SHARED_HAPPO_ABC_STAGE_CLOSURE_REPORT.md)。878槽、原Camera图像及大型raw仅留在原ignored实验目录，没有复制到本归档。
