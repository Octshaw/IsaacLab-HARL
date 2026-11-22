# S3-C3-C-B 10-300 M3N50 Native Training Integration Report

2026-11-21，Asia/Shanghai。**PARTIALLY_VERIFIED**。唯一一次 Headless App 完成构造并加载 Camera SDK。在等待新 Stage 初始化时，原生子进程因 Windows 访问冲突退出，未到达训练初态。**完整 Native D12 为 0/2，Reviewed Update 为 0/1，完整 checkpoint 为 0/1。** 本轮结束，等待独立 Review。

## 工作树与复现输入

仓库为 `E:\Project\IsaacLab_HARL`，分支 `main`，起止 HEAD 均为 `893dd77a318cb922add1e620453fca3137e89353`，领先本地 `origin/main` 引用 3 个提交。起点索引为空，使用当时的实际工作树。既有修改包括 Camera、demo spec、Layout-B profile/scenario、Bridge/Fixture/Handoff/Runtime/Scene、共享场景、两个 carrier 入口、容量模型与表示、Layout-B 测试和两份导航。既有未跟踪项包括 C3-A/B/C-A 的训练模块、入口、配置、测试和当日文档。11 月 18 日一份报告副本的既有删除保持原状。全程无 Git 暂存或提交。

| 本轮新增或修改 | 用途 |
|---|---|
| `scripts/environments/configs/cr12_layout_b_m3n50_technical_validation_pairs_v1.json` | 技术工作域、逐对站位及历史出处。 |
| `scripts/environments/_cr12_native_bounded_training.py` | 在已有阶段和 D12 收据中增加耗时；从权威绑定结果保留采样时的 capacity raw/logprob/mask、validity、Actual raw/decoded 和 effective。mask 用每个 slot 的合法索引及形状无损表达。 |
| `scripts/environments/run_cr12_native_bounded_training.py` | 记录 App 构造耗时，并在进入正常 Python 收尾时采集子进程工作集。 |
| `source/isaaclab_tasks/test/test_cr12_unified_capacity_training.py` | 增加本次真实执行配置的 CPU 预检。 |
| AgentRead 当日主报告、`TASK_PROGRESS.md`、`REPORT_INDEX.md` | 本次结果、阻断及审阅入口。 |

配置沿用 C3-C-A 的 **fresh、E1/M3/N50、容量 10/300、H120、K2、1 次更新、seed 20261114**；总 LR 调度 8。H 以业务 physics intervals 计，计划 2 个完整 D12，共 24 个 intervals。冻结清单记有 cr12_0–2、task 0–49、BOUNDED_TRAINING、checkpoint_output 为当前 attempt。底层共用的 legacy candidate 名包含 m2n4，Actual 取自独立的训练配置和场景身份。容量仍是开发配置。该次唯一命令如下。[冻结清单](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_native_training/attempt_01/pilot.json) · [开发配置](../../../../../../../../scripts/environments/configs/cr12_bounded_training_10_300.json)

```powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 -u scripts/environments/run_cr12_native_bounded_training.py logs/scan_assignment/20261121_s3_c3_c_b_native_training/attempt_01 --config scripts/environments/configs/cr12_bounded_training_10_300.json --execution-file scripts/environments/configs/cr12_layout_b_m3n50_technical_validation_pairs_v1.json
```

## 技术验证工作域

3 对均来自 N15 controlled first requests v1，在原几何筛查为 SUPPORTED_CANDIDATE，且 N19 有可定位的 Native 运输前缀。保留其原三机起始站、目标和对应的 N15 站位数字。允许集由原 compiler 编译，3 个真实 Actor 各自可在合法窗口选择该任务或 NO_CLAIM，实际采样仍归 C3-A 所有。其余 147 对仅处于本次授权域外。原 49 个候选、101 个未定对及 t23/t43 的证据状态保持原状。[本轮执行文件](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_technical_validation_pairs_v1.json) · [原站位文件](../../../../../../../../scripts/environments/configs/cr12_layout_b_m3n50_controlled_first_requests_v1.json) · [N19 原生前缀](../20261120/LIFECYCLE_MRTA_S3_C2_N19_LONG_RUN_WALL_BUDGET_AND_FIRST_REQUEST_NATIVE_RETEST_REPORT.md)

| Pair | N19 对该站位的证据 | 本轮选择依据 |
|---|---|---|
| r0/t0 | Physics 940 完成运输，1060 接管定位。 | 有覆盖 24 intervals 的历史运输前缀。 |
| r1/t29 | Physics 905 完成运输，1025 接管定位；4018 发生原 0.035 rad 指令拒绝。 | 沿用短前缀输入，保留后续执行阻断的标记，未更改控制器或 IK。 |
| r2/t2 | 已消耗 4,016/5,880 个运输目标。 | 已有相同站位的运输证据，扫描完成性仍未验证。 |

执行文件标记为 `TECHNICAL_VALIDATION_ONLY`，采用现有 `complete_allowed_set` 语义。原 N50 CSV SHA-256 为 `f18ee898395e872037e93ff80659e6d480dc89b92460aee8da42bcbb7e2351eb`；规范 taskset 为 `5a50a0ff533ee741936203c80d961af90d0e37d486c696d61256bd0a17813c7e`；基础 Layout-B 场景为 `df98551e855e1a364db077c1a8ef18aff6bfbb50adb80a41c94304eda33310f5`；原工件为 `9e779f2cfddbb2e9a60691217d2abb7bb780ecb2f5661c666397c55bf6119dc7`。站位来源文件 SHA-256 为 `380b207402cd7e84610d9ef3ce01ca181e32123db973dba9cd25d7a02b0922a3`，此次执行文件字节 SHA-256 为 `672c2963bd943f2a30ffbc88f799aacb617c1c5bc250ea1e95db8244479e4d1f`，compiler 执行摘要为 `bd37977cf3d11710b5c5020af8337bfc7329ed381776598a75dfdf693cc903c1`。

## CPU 预检

固定环境下运行下列定向测试，**3 passed、1 deselected，13.80 秒**。首次预检发现新增观测误从 block 行读取动作，已改为直接读取 R2 映射收据与 Authority 接纳结果；路线编译测试使用现有 Layout-B 测试的 float32 carrier 包格式。修正后再通过预检，随后才发出 Native 命令。[测试源码](../../../../../../../../source/isaaclab_tasks/test/test_cr12_unified_capacity_training.py)

```powershell
& 'C:/isaacenvs/isaac45_harl/python.exe' -B -X utf8 -m pytest -q -p no:cacheprovider source/isaaclab_tasks/test/test_cr12_unified_capacity_training.py -k 'preflight or supervisor or identity'
```

- 校对历史输入哈希、真实 OBJ 几何和 placement、50 个任务的有序身份、三机 Stage 合同及 3 条首段计划。另测站位改变时 taskset 稳定、执行身份改变。Supervisor 在创建作业前完成冻结配置和子环境构造。
- 使用本轮执行文件和合成反馈，通过生产 `optimize` 构造 10 个独立 Actor、1 个集中 Critic，共 57,562,377 参数。Actor/Critic/动作维数为 19,751/19,741/301，capacity 和 Actual NO_CLAIM 为 300/50。实际 Policy、Resolver、Authority、Ledger、C3-A 独占的 Collector 收集 2 个 CPU fixture D12，断言有效机器人 3、有效任务 50、padding 与掩码语义。观察到真实 fresh 优化状态后在 `state.update` 调用处截停。本轮预检 CPU 梯度更新 0，写 checkpoint 0。
- 历史 C3-C-A 已验证同容量 S10、R3-C 完整保存和跨 Actual CPU 恢复，历史 C3-B-R1 已验证小容量 M2/N4 的 headless 链路。本轮沿用原 S3 v0.2/v0.2.1、容量 v0.3、R1–R3-C、C1、C3-A/B 接口；没有重跑完整跨进程 CPU 训练。[C3-C-A](LIFECYCLE_MRTA_S3_C3_C_A_10_300_UNIFIED_CAPACITY_TRAINING_INTEGRATION_REPORT.md) · [C3-B-R1](LIFECYCLE_MRTA_S3_C3_B_R1_HEADLESS_CAMERA_EXTENSION_REPAIR_AND_NATIVE_RETEST_REPORT.md)

## Native 原始顺序与退出

1. 父进程记录 `app_launch_commands=1`，子进程 PID 28768；其部署状态记录 `app_attempts=1`，随后写入 `app_ready`。AppLauncher 构造 **18.750 s**，使用 headless rendering experience、D3D12（vulkan=false）、enable_cameras=true、renderer_gpu=0。扩展管理器返回 `isaacsim.sensors.camera-0.2.9`。[App 状态](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_native_training/attempt_01/native.json)
2. 为 `episode_000` 建立 recorder，持久化了 4 个运行事件，依次为 `m2_static_scenario_reuse_initialized`、干预前 Fabric 状态、干预调用和干预后 Fabric 状态。结果文件记录 `omni.physx.fabric` 干预已应用。Kit 日志末尾有匿名 World1 图层加载记录。缺少三台 CR12、N50 工件、三套 Camera/render product 或可用 Physics 回读的原生收据；Stage 合同与资源实例化分别判定。[原生事件](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_native_training/attempt_01/episode_000/probe_trace.jsonl) · [Stage 结果](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_native_training/attempt_01/episode_000/result.json)
3. 多条故障栈显示主线程位于 `candidate_outer_steps` 第 418 行，处于 `open_new_stage` 后等待加载／首次应用设置的 `app.update()`。没有返回首个 `bounded_parked`。Windows Application Error 1000，RecordId 69920，09:21:47（上海），进程 0x7060 = 28768，异常 `0xC0000005`，模块 `omni.graph.core.plugin.dll`，扩展版本 2.181.8，fault offset `0xB7C8B`。Kit 日志先前有插件接口指针查询告警；异常位置及时间顺序不足以识别触发它的图、扩展交互或具体资源。[故障控制台](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_native_training/attempt_01/console.txt) · [Windows 原始事件](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_native_training/repro/application_error_69920.xml)
4. 原生子进程退出码 **3221225477**，supervisor 外层命令返回非零，监督耗时 **49.969 s**。`forced=false`，最终 `remaining=[]`。最后落盘的 Stage 仍为 `RUNNING`，`app_close_started=false`、`app_close_returned=NOT_OBSERVED`，Stop、源清理及 Camera 释放也没有成功回执。App 级关闭状态取最后收据，进程退出状态取 Windows Job。预算已用 **1/1**，没有另启预检或复试 App。[进程结果](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_native_training/attempt_01/owner.json) · [关闭轨迹](../../../../../../../../logs/scan_assignment/20261121_s3_c3_c_b_native_training/attempt_01/episode_000/entry_trace.jsonl)

## 学习事务与资源核算

| 项目 | 本次 Native 实际证据 |
|---|---|
| 10/300 策略与 Actual | 冻结配置及场景身份已进入子进程。fresh 路径先等首个 Episode，再构造网络；本次没有构造完成或推理凭据。 |
| D12 / Reward / Collector / Critic slots | 0 / 0 条 / 0 条 / 0。业务 transitions=0，playing_outer_updates=0。没有首槽 admission 或 partial D12 样本；无可关联的 transition identity、历史行为、Ledger 或 bootstrap。不存在可报告的单槽或总奖励实测值。 |
| Actor / Critic / ValueNorm / Factor | Actor 优化调用 0，Critic 更新 0；真实 DVM 未采样。无因零 DVM 而 skip 的收据。ValueNorm、顺序 factor、LR、RNG、Actor order 和 progression 均无 Native 更新记录。 |
| S0–S10 / Checkpoint | Reviewed 事务 0，S10 未到达，无保存资格。文件数 0、字节 0，无 manifest、Adam 或待校验的权重。没有提前终止 Episode 或写 strict boundary。 |
| Native 资源 | Stage 未返回，D12/更新/保存墙钟无样本。原生进程致命退出绕过了 Python 收尾采样，峰值 RSS/工作集 **UNKNOWN**。RTX 4060 Ti 共 8,188 MiB，`nvidia-smi` 设备整卡已用取样为启动前 1,573 MiB、09:21:37.859 构造中 1,961 MiB、退出后 1,544 MiB；无进程级 VRAM 峰值。 |
| 磁盘 | 原始 attempt 共 6,417,639 B，其中 console、entry/probe JSONL 共 6,281,698 B；console 占 6,246,073 B。Kit 自身外部日志另为 739,807 B，保留在原位置。 |
| CPU 参照 | 当次定向 preflight 耗时 13.80 s。C3-C-A 历史 M3/N50 CPU Reviewed Update 9.299 s，峰值工作集 1,348.40 MiB，checkpoint 397,418,687 B；这些数值仅属于上阶段合成反馈运行。 |

## 判定和交接

| 等级 | 对应事实 |
|---|---|
| IMPLEMENTED | 版本化技术工作域、可复现的 CPU 预检、逐槽行为和资源观测。 |
| CPU_VERIFIED | 真实输入身份、站位与路线编译、完整 10/300 模型、在本技术域内的合成反馈采集与独占 owner。 |
| NATIVE_VERIFIED | 本次唯一 App 返回构造，Headless/Camera SDK 状态有原生记录；监督器观测到实际异常退出和作业清空。 |
| PARTIALLY_VERIFIED | 本阶段总体。原生运行到 Stage 初始化窗口，三机训练主链仍未贯通。 |
| NOT_VERIFIED | 当次三机与工件实例、三路渲染产品、原生反馈、策略推理、真实 D12、优化、checkpoint、跨 Actual Native resume 和策略性能。 |
| KNOWN_BLOCKER | 等待新 Stage 时的 `0xC0000005` 阻断首个训练边界。触发根因未确定。r1/t29 历史定位阻断未被此次运行触达。 |

同一 checkpoint 跨 Actual Native 续训需要先取得一个有来源的 Native 父 checkpoint。独立审阅后，最小前置工作是用本次 event、Kit 日志和成功的 C3-B-R1 Stage 打开序列比对新 Stage／旧 Stage 生命周期及图插件调用，再据证选择修复和一次另行授权的 fresh 复验。在 fresh 真正完成 K2、S10 和严格可读的 R3-C 保存后，才具备在另一次授权运行中以同容量、兼容 schema 和新 Actual 未步进 Episode 核验 resume 的输入。本轮未修改原控制、HAPPO、Authority、Resolver、Reward、CSV 或阈值，未新增研究或物理硬约束。
