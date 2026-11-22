# S3-MILESTONE-GIT-R1 · PD Configuration Migration and Source Commit Readiness Repair

2026-11-22 · **SOURCE_AND_CONFIG_COMMIT_READY**（SOURCE_AND_CONFIG_COMMIT_READINESS = COMMIT_READY）；**NATIVE_RUNTIME_REQUIRES_EXTERNAL_ASSETS**（NATIVE_ASSET_DELIVERY = EXTERNAL_ASSETS_REQUIRED）。当前 Native 建场的 PD 来源已随源码版本化，四份派生 USD 由用户独立提供。CPU 定向验证通过；本轮未运行 Isaac App，迁移后的 Native 运行验收尚未执行。

## 正式读取路径与旧逻辑的保证

原调用链为 run_cr12_native_bounded_training.py 的 child → NativeTrainingHost.start_episode → run_multi_robot_baseline → carrier 的 Demo.create → _cr12_multi_robot_scene.author_mounted_scene → 每台机器的 author_mounted_instance → selected_configuration()。原函数从下列 result.json 取完整 pd_selection，从 preflight.json 的顶层字典中查找机器人配置相对路径的摘要绑定。本次原件仅找到 direct_input_sha256 中的一项；原检查要求至少一项且所有绑定均与真实源码摘要一致。场景还在返回 context 前对两份历史文件取哈希，构成第二处运行时读取。[场景装配与独立配置校验](../../../../../../../../scripts/environments/_cr12_mounted_transfer_scene.py)

| 历史原件（相对项目根） | 此次与迁移前相同的 SHA-256 |
|---|---|
| `logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/attempt_02/result.json` | `901826c9845c889ab360577ddade1ad1f58f09e89d9370953e973bcdefe5edb3` |
| `logs/scan_assignment/20261012_cr12_kinematic_carrier_short_motion/attempt_02/preflight.json` | `74621d45d613f3d2a5080c9f48ba992b01210866137e4cb4dd14e7002f57b8e2` |

旧 result 中其他运行状态、进程、关闭结果及当时的实测证据均未作为当前驱动参数。历史文件证明当时记录过 baseline 选择；实际参数的独立验证发生在当前实例的装配/Native getter 路径。

## 正式配置与逐字段等价

新配置为 `scripts/environments/configs/cr12_pd_runtime_reference_v1.json`，由消费模块的 __file__ 定位。selection_origin 标记历史选择身份；config_source_sha256 将下述仓库相对路径映射到原 preflight 的同一摘要；pd_selection 保留完整旧对象，含输出上下文依赖的原结构。配置中没有用于打开历史 run 的路径、机器盘符或临时运行状态。

| 字段 | 与历史原件逐字段核对的值 | 语义 |
|---|---|---|
| name | `"baseline"` | 原批准的选择 |
| changed_joints | `[]` | 原 baseline 无变更关节 |
| stiffness | `[200.0, 4000.0, 2000.0, 200.0, 1000.0, 150.0]` | joint_1 至 joint_6 的 Kp |
| damping | `[20.0, 550.0, 166.0, 12.0, 37.0, 7.0]` | 同序 Kd |
| effort_limits | `[20.0, 60.0, 30.0, 10.0, 10.0, 5.0]` | 同序驱动力上限 |
| velocity_limit | `0.2` | 六轴使用的同一速度上限 |
| J | `[0.405887645, 18.79449064, 3.448809055, 0.158322694, 0.336662855, 0.083248887]` | 保留原选择记录的六个估计值，不写入驱动参数 |
| rationale | `"Unchanged approved baseline; no holding diagnosis inferred."` | 保留选择说明，维持 selected_pd 结构 |

源码绑定为 `source/isaaclab_assets/isaaclab_assets/robots/rokea_cr12.py`，SHA-256 `f7ab890952aca629473c53888fc7ea11992631f9b420c814d0dc2414e1969dfe`。当前工作树与 HEAD 的该文件原字节均匹配。PD JSON 中数值列表、float 标量、字符串及空列表与旧映射一致；控制端使用的原 Python tuple、am.JOINT_NAMES 顺序及 joint 索引不变。配置缺失直接抛 FileNotFoundError，输入不一致沿用显式拒绝，无历史回退。

## 独立验证与修改范围

selected_configuration() 仍单独解析 rokea_cr12.py 的常量，核对 baseline、changed_joints、Kp、Kd、effort 和 velocity，再对整份机器人源码进行哈希比较。新的 context.source_sha256 登记当前实际消费的 PD JSON、机器人源码与 USD。旧结果仍保存旧证据格式。唯一改动的生产文件为 _cr12_mounted_transfer_scene.py。添加一份配置和一个测试模块；没有修改机器人源码、控制器、关节限位、映射、驱动模式或枚举顺序。

author_mounted_instance 仍逐 joint 写入 force 模式、原角度单位换算和 maxForce/maxJointVelocity。Team Native 把当前机器的配置交给 Mounted NumPy Adapter，_read_parameters(view) 从真实 articulation 的公开 getter 独立读回，按 provider.joint_ids 排列，与期望 stiffness、damping、max_forces、max_velocities、limits 等比较，沿用原 shape/数值容差和 reject 路径。CPU 适配器测试用替身的异常实值触发原拒绝；本轮没有取到新的 Native 实值。[每台机器的适配器接线](../../../../../../../../scripts/environments/_cr12_multi_robot_native.py) · [独立读回与校验](../../../../../../../../scripts/environments/_cr12_mounted_numpy_adapter.py)

## 本轮 CPU 验证

Isaac45/HARL 环境，退出码 0，**18 passed、39 subtests passed，3.56 s**。针对三个入口执行，未运行完整训练。上一轮 30 项及 4 个子测试是历史证据。命令可在项目根目录复用。

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -B -X utf8 -m pytest -q -p no:cacheprovider source/isaaclab_tasks/test/test_cr12_pd_runtime_reference.py source/isaaclab_tasks/test/test_cr12_mounted_numpy_adapter.py source/isaaclab_tasks/test/test_cr12_unified_capacity_training.py::test_supervisor_prepares_training_without_app
```

| 本轮用例 | 观察 |
|---|---|
| PD 迁移，6 项 | 在本机有原件时，全量 pd_selection 的 JSON 类型、数组顺序及源绑定相同。切换至临时工作目录，并让任何原目录打开操作使测试立即失败，正式生产函数仍返回 baseline。分别验证缺配置、错误选择、颠倒增益顺序、错误源码摘要均被拒绝。仅历史等价用例在没有原件的机器上可 skip；本轮实际执行且通过。 |
| Mounted NumPy adapter，11 项 | 既有 CPU doubles 覆盖关节顺序、shape、getter、原容差、参数不符拒绝与目标读回；39 个子测试纳入 pytest 结果。 |
| 训练 supervisor 预检，1 项 | 在既有临时目录创建冻结配置，恢复训练场景合同，在 WindowsJob 创建前由 fixture 退出。App 0。 |

## 生产依赖与外部交付

定向沿用 P1-B 冻结入口/依赖清单，核查训练 supervisor/child、Host、Bridge、Runtime、场景及输入摘要路径。上述 bounded 正式建场不再读取两个旧 JSON，也未发现其他被当作正式 PD 或场景配置的 ignored 历史 JSON。旧 mounted-transfer supervisor 的 REQUIRED 仍引用 scene.PRIOR 供旧预检身份使用；相应 legacy 检查及旧实验复现入口保留原合同。训练入口只复用 carrier supervisor 的预算与环境函数。historical_init_reference、旧 reference recovery 及 OLD_PATH 是独立历史路径；resume 明确需要合法父 checkpoint。上述结论限于已审正式路径。

四份本机派生 USD（根层、base、physics、sensor）仍在原目录，git check-ignore 命中 .gitignore 的 **/*.usd，git ls-files 均为空。用户负责保管和提供相同版本资产。Git 源码与配置就绪，缺少这些资产时不能装配完整 Native 场景。部署边界及四条精确路径集中列于[生产依赖与外部资产交付表](milestone_git_dependency_review.md)。没有修改 .gitignore/.gitattributes 或加载、复制、重新生成 USD。

## 提交候选与历史证据

分支 main，HEAD `893dd77a318cb922add1e620453fca3137e89353`。原 77 项全部保留并增加以下 4 项，去重后 **81 项 INCLUDE**。已有导航、依赖审阅、CSV 和手动计划已在原范围内。工作树为 20 项 tracked 修改、1 项既有 tracked 删除、61 个非 ignored 未跟踪文件；其中旧 FD 测试继续排除，重复报告副本删除沿用上轮建议。暂存区为空。

- `scripts/environments/_cr12_mounted_transfer_scene.py`
- `scripts/environments/configs/cr12_pd_runtime_reference_v1.json`
- `source/isaaclab_tasks/test/test_cr12_pd_runtime_reference.py`
- `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/AgentRead/202611/20261122/S3_MILESTONE_GIT_R1_PD_CONFIGURATION_MIGRATION_AND_COMMIT_READINESS_REPORT.md`

按既有 P1-B 清单定向比对 149 项，目前 148 项仍与冻结摘要相同。唯一变化是本次批准的 PD 消费模块，旧摘要 `ff9e4fa69485aa5d3b7df2d9adfc86c56c9edbb2e062c5078937b508d7709b58`，当前 `a42f388bc75ba196cdef1f629155cf66c4d610952cc550685579f57c06d57339`。新 JSON 不属于旧冻结集合。本轮未改历史报告中的 Native 结论：P1-B 仍为 PARTIALLY_VERIFIED（374 个 D12，11 次 Reviewed Update，U4/U8）；Native nearest 正奖励有历史证据；Native on-policy 正奖励仍待验证。

已核对提交清单与手动路径集合；源码/配置无其他已知阻断。无 Git 写操作、无 Native 运行、无训练、无清理或 Checkpoint 修改。R2/R4 执行记录保留原样，待 GPT 独立 Review，之后由用户手动提交。[逐文件候选清单](milestone_git_commit_readiness.csv) · [手动暂存与提交方案](milestone_manual_commit_plan.md)
