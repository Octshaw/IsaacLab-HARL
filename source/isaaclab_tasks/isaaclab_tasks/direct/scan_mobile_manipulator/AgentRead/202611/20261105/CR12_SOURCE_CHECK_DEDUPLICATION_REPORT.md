# CR12 三处重复检查与计算的局部等价去重

日期：2026-11-05。**M31、M33完成；M32保留原实现。** 本轮只有局部生产变更和针对性CPU证据，无App/native复验；没有删除三条独立保护，也未调整阈值、时间、状态机、profile或成功判定。[原审计及明细](CR12_EXECUTION_GATE_SIMPLIFICATION_AUDIT.md)保持原样，不重新统计门控。

| 项目 | 处理及修改位置（相对仓库根目录） | 保留语义与验证结论 |
|---|---|---|
| **M31：完成计算复用** | `scripts/environments/_cr12_multi_robot_runtime.py` 的 `_source_checks` 保留原 `pc.pose_error` 与紧随的require，将当前局部 `mount_error` 元组传给 `_cr12_multi_robot_control.validate_slot_source → _cr12_identifiable_translation_contract.source_pose_metrics`。后者只复用安装误差数值，仍执行完整 `_points` 和原阈值归约，root–AGV误差仍自行计算。 | 正常、安装越界、安装与root–AGV同时异常、仅root–AGV异常均核对。安装异常仍先报 `MOUNTED_GEOMETRY_FAILURE`／原message；后续source异常仍报 `NATIVE_SOURCE_CONSISTENCY_FAILED`。测试内真实计算spy确认该非route边界只有安装＋root/body两次pose_error，其中安装一次。未把安装保护改成输入PASS标记。 |
| **M32：保留，未去重** | `_source_checks` 原numeric-first调用、`capture_arm_targets → check_arm → _check_live` 及getter后actual/context检查均未改；adapter/session生产文件未修改。 | 当前runtime在numeric/context同时异常时先报 `PHYSICS_GUARD`／实际速度越限；直接capture先报context身份变化。CPU对照确认两者不同，且失败时目标getter增量为0。既有capture/check_arm还服务其他runtime、review、prepare/observe/commit；维持其顺序同时去重需新增capture入口并拆开adapter/session检查，超过这次只读重复调用的精简收益，依授权保留，不引入skip开关或资格凭证。 |
| **M33：完成route计算复用** | `_cr12_multi_robot_control.validate_slot_source` 每次先真实计算pose/pair，再将本次结果交给 `_cr12_task_station_planar_contract._response_metrics`。公开 `response_metrics` 签名不变，仍在原位置独立计算。 | route的pose/pair各计算一次，内部不重算；原失败插入位置、顺序和重复项保持。既有 `_result/plain` 生成独立输出，不引入跨帧缓存。正常起点、中央见证、终点、停车行及组合越界与公开入口独立计算结果相等；非route的无previous、相邻source、station及非法source仍检查。业务加速度诊断仍可记录而不变成硬门。 |

实际生产变更仅上表4个文件。测试只扩展两个已有文件：`source/isaaclab_tasks/test/test_cr12_multi_robot_control.py`（3个source归约方法）与 `test_cr12_shared_speed_margin_runtime.py`（M31/M32两个方法）；另复用一个现有numeric review短前缀方法。无新测试平台、生产监控或性能基准。

复用前提由当前调用链确认：安装输入是同一copied sample、局部元组未跨getter/状态更新；pose/pair归约无写入或sink，route使用相同previous/sample/policy/scope。`mount_error`是调用者供应的原始计算结果，接口不自行认证来源；当前正式caller直接传刚算出的局部值，未允许payload宣称“已通过”。

## 实际CPU验证

解释器核对为 `C:\isaacenvs\isaac45_harl\python.exe`。仓库根目录运行：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B -c 'import sys; print(sys.executable)'
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B -m pytest -q -p no:cacheprovider source/isaaclab_tasks/test/test_cr12_multi_robot_control.py::MultiRobotSourceReductionTests source/isaaclab_tasks/test/test_cr12_multi_robot_numeric_review.py::MultiRobotNumericReviewTests::test_real_two_slot_proposals_targets_commit_feedback_recomputed
```

结果：**4方法、7个参数子例PASS，3.75秒，exit0**。numeric review仅现有4个合成边界，未执行完整四任务长链。新用例调用正式归约函数；spy使用wraps，未将目标检查mock成恒真。输出相等比较保留失败列表顺序和重复项，同时核对输入不变及输出不别名。

在 `E:\Project\IsaacLab_HARL\source\isaaclab_tasks\test` 运行：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run -p 'C:/isaacenvs/isaac45_harl' python -B -m unittest -v test_cr12_shared_speed_margin_runtime.SharedSpeedMarginRuntimeTests.test_m32_numeric_first_is_not_equivalent_to_direct_capture test_cr12_shared_speed_margin_runtime.SharedSpeedMarginRuntimeTests.test_m31_same_source_mount_once_and_failure_priority
```

结果：**2方法、7子例PASS，0.280秒，exit0**。此组明确使用 `SYNTHETIC_ACCEPTED_WRITER_PREFIX`：只以声明已接受的CPU前缀端口替代更早writer段，断言同一sample/target；真正的 `_source_checks`、provider/adapter/session/controller、context、capture和source归约均执行生产代码。它证明该位置后的计算与首错顺序，不证明被省略的writer、完整source或native物理资格。

最终共**6个不同测试方法通过**，不累加重复运行次数。准备阶段纠正了测试fixture的显式planning policy、FD预算内诊断扰动、既有ValueError类型及只读Slot属性/后续source坏量选择；未为通过测试放宽生产阈值或错误期望。曾把纯NumPy测试与bridge测试合并收集，触发现有CPU import guard禁止torch的导入顺序冲突；保留该guard、隔离测试入口后完成上述相关验证，未宣称未运行的额外bridge方法通过。

## 行为与结束边界

源码复核及上述CPU范围内未发现正常数值、拒绝条件、关键首错、失败列表或下游实际使用结构的行为差异；M32保留正是为避免已证实的首错变化。减少调用次数不是实测提速。

已有四任务成功基线继续作为原执行版本的有效历史结果，本轮变更仅获得上述CPU证据，不冒称已native复验。未启动Isaac App、仿真、训练或历史raw复核；未改其他C类/待定项、helper grace补丁、资产、installed、历史审计及HEAD/index，未执行Git写操作。只局部更新交接与主题入口，任务在此结束，不自动进入原生实验或其他优化。
