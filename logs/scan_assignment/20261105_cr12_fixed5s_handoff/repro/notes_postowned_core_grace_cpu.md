# Post-owned CORE/helper grace 定向 CPU

状态：`POST_OWNED_OFFLINE_CPU_NATIVE_NOT_REVALIDATED`。`cpu_postowned01.json` 首次执行 PASS：5 个方法、12 个子例、2.875 s，exit 0。未发生本轮离线 CPU 失败。启动前 `cpu_final01.json` 的 22 方法 / 42 子例是原运行版本结果，保持原样；本次 5/12 不与其累加，也不将原 22/42 冒充修补后全量重验。

问题是独立 CORE 观察提前设置 `core_zero_at`，而 helper 原联合资格还可能因 UNKNOWN 未退出或 `sealed_stop` 未成立而缺失。若直接用 CORE 时刻加 10 s，会消耗尚未开始的 helper 宽限期。正式修补将 CORE 观察与 helper 联合资格起点分开，保留原联合条件和 `min(helper 起点 + 10, closing + 55)`。CORE 独立事件仍可早于 helper 资格。

本次唯一原生运行未触发 helper 回收。其运行和完整独立 review 结果由主报告保留；本 CPU 步骤没有 App、Kit/PhysX、CUDA、physics、OS 进程创建/强制结束、raw 读取或全流 reviewer 重跑。修补后的 helper 行为尚未经过 native 验证。

## 运行版本和源码绑定

修改前测试文件逐字节保存至 `post_owned_before/test_cr12_fixed5s_closeout.py`，配套 `test_cr12_fixed5s_closeout_before.json`。其 SHA256 与启动前 `cpu_final01.json` 中测试路径完全相同。生产修改前文件由 eval 保存至同目录，见 `helper_grace_before.json`。本代理仅修改正式 Q 文件，生产修补由 eval 负责。

| 路径 | App / 启动 CPU 版本 SHA256 | 离线 CPU 前后相同 SHA256 |
|---|---|---|
| `scripts/environments/_cr12_role_aware_closeout.py` | `4260ab61332225600eb7a6e47e58befe8f9c6591c31ccbbf0d0229317b2bcca7` | `371b9ec2329036ded612f9e0dd9c4fffaed94e9212847e6162896d821128281a` |
| `scripts/environments/supervise_cr12_carrier_poisson_reference.py` | `e72556a5684387286d047c93d553de3142efd431333e9cbc779ff70957af5461` | `c7cd36a5c74186a007000b8734c2d98ba5f51258858ca43db9f1d1ba7f3a0bbb` |
| `source/isaaclab_tasks/test/test_cr12_fixed5s_closeout.py` | `fe0b38541deaa29f000ebb810414a355ebc72d44dce54ec81d74a73711f0be69` | `6106dc9964554348185653bf92e2b9670b9b1f8e70638cd8171c1051efeaa4af` |

本次 CPU 在执行前实际读取并绑定 158 个源文件，注册路径 45 个；执行后同集合及实际加载模块复核。`source_hashes_unchanged=true`、`source_after_only=[]`、`forbidden_imports=[]`。与启动报告共有路径中仅上述 3 个文件改变。注册源文件的字节绑定不表示执行了该文件中全部测试。

精简投影：`post_owned_cpu_summary.json`；完整方法、证据、前后源码映射：`cpu_postowned01.json`；执行日志：`cpu_postowned01.txt`。

## 必要覆盖

1. `test_helper_still_requires_all_nonaux_exit_sealed_stop_and_grace`：4 个子例分别向真实 legacy `RoleTracker` 分支和显式 CORE 分支输入相同单调时序，逐次比较 `eligible`、`pids`、`helper_deadline`。CORE 于 21 s 被独立观察；UNKNOWN 到 32 s 才退出，或 sealed-stop 到 32 s 才成立时，helper 均到 42 s 才符合回收时间；正常联合资格 21 s 成立时仍是 31 s。closing=20 s、联合资格迟至 74 s 时，截止仍裁剪至 75 s，而非 84 s。provider 只在首次联合资格成立时调用一次，重复观察不续期；helper 已自然退出则不再 eligible。
2. `test_actual_helper_grace_source_clock_and_summary_binding`：调用正式 `RoleProcessRegistry.reclaim_helpers`；真实 `sealed_stop_evidence` 检查合成已封存条目，真实 role/summary 处理 copied 进程身份。仅 read/hash/clock/force 设备端口替换为明确 CPU 合成端口。联合门调用时刻 32 s；合成 hash 返回使时钟到 32.25 s，helper 起点严格为 32.25 s，deadline 为 42.25 s。hash 仅一次，42.249 s 不调用 force port，42.25 s 调用一次；重复 service 不重复调用。该 force port 只保存内存记录，没有操作 OS 进程。
3. 同一 service 方法含 8 个 summary 负例：起点提前、起点 hash 改动、role-sequence 引用改动、非 AUX 身份遗漏、非 AUX 仍存活、decision 起点改动、deadline 提前、源 hash 缺失。正式 `summarize_closeout` 均拒绝 resource PASS；完整未改记录的合成 controlled-helper closeout 可被其接受。此处验证的是新小 journal 的 Python 证据关联，不是重审实际 App raw。
4. `test_core_observation_independent_of_sealed_stop_and_later_review`：重验 CORE 自然退出仍独立于 sealed-stop 记录，resource 判断与 simulation-stop/advance 状态分离；后续合成异常不改已复制的记录。
5. 两个 `Fixed5sCleanupTests` 方法经原 `close_reference` 和真实 Camera attempt ledger，使用合成 timeline/app/device 端口：无资格时 NOT_EXECUTED 不耗 attempt，迟到 STOPPED 不倒签旧资格；实际调用后抛错仍耗 attempt 且不重试；四种 cleanup consumer 投影分开。未增加 SDK 许可、getter 或 physics 更新。

方法计数：上述第 1 项 1 方法 / 4 子例，第 2–3 项共 1 方法 / 8 子例，第 4 项 1 方法，第 5 项 2 方法，合计 5 / 12。测试中的 synthetic 时刻为受控顺序验证，不是原生时延测量。

## 实际命令

在 `E:/Project/IsaacLab_HARL` 的 PowerShell 执行：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_fixed5s_handoff/repro/run_cpu.py postowned01 test_cr12_fixed5s_closeout.Fixed5sCoreTests.test_helper_still_requires_all_nonaux_exit_sealed_stop_and_grace test_cr12_fixed5s_closeout.Fixed5sCoreTests.test_actual_helper_grace_source_clock_and_summary_binding test_cr12_fixed5s_closeout.Fixed5sCoreTests.test_core_observation_independent_of_sealed_stop_and_later_review test_cr12_fixed5s_closeout.Fixed5sCleanupTests
```

源码与 Q 在此次执行前已冻结，执行期间未修改。CPU 后仅新增本说明和精简结果投影。原启动 CPU、prepare/preflight、运行原件与历史失败未回写。
