# Fixed-5s 正式 CPU 回归说明

最终结论使用 **`cpu_final01.json` 单次冻结版本执行：22 方法、42 子例 PASS，180.594s**。不累加此前设计候选9/8、关闭候选8/17、旧立即锁存7/6，亦不累加本轮 fast/fresh/handoff 迭代。`formal_cpu_summary.json` 为已有结果摘要，由 `summarize_formal_cpu.py` 仅读小 JSON 生成，不是新增测试执行。

本分工新增5个正式 Q，没有修改生产源码、物理profile、scenario、旧 Q 或旧产物。全部设备/帧、physics 计数、阶段初态、process snapshot 和 clock 为明确的 SYNTHETIC 端口。App、真实native/getter/setter/render/Camera/physics、真实监督attempt创建均0。由主代理执行的后续唯一原生运行须另以实际运行证据报告，不能由这里的 PASS 补签。

## 正式接线及源码绑定

正式文件：

- `Q/test_cr12_fixed5s_fixture.py`：真实 `MultiRobotRuntime` factory 在原 preplay/outer 之前先配置实际 administrative packet，再调用正式 `configure_wait_policy`。不使用候选 runtime 子类，不覆盖预算或 reviewer。共享旧正式 CPU device/authority fixture。
- `Q/test_cr12_fixed5s_handoff.py`：9方法/8子例，迁入前轮已排错短链；正式 `active_owner_wait_budget`、`normal_wait_budget`、handoff、fail/seal、HandoffReviewSink 均直接使用。
- `Q/test_cr12_fixed5s_policy_entry.py`：3方法/15子例，strict policy/entry/external expected，及全新 CPU 子进程的实际完整 review 入口。
- `Q/test_cr12_fixed5s_closeout.py`：8方法/12子例，实际 RoleTracker/summary、registry snapshot服务、close_reference/attempt ledger 和消费者投影。
- `Q/test_cr12_fixed5s_app_close_marker.py`：2方法/7子例，真实软件 close_reference 写出的 actual call marker；缺失、意图、错PID、错误状态和重复行拒绝。

`Q=source/isaaclab_tasks/test/`。五个新正式 Q **不导入日期 repro，不执行 AST 复制代码，不使用候选 reviewer 变体**。软件设备端口及受控 clock/barrier 仍是测试夹具；这些不是部署依赖。HOLD 早期 completion/control seam 明确声明，随后恢复生产 callback/dispatch/FSM。

`R/run_cpu.py` 固定解释器、`-X utf8 -B`，禁止 Kit/PhysX/Isaac 等原生模块导入，未初始化CUDA。最终 **159 个文件真实执行前/后 hash 一致，45 个注册输入，145/145 个实际加载模块，after-only=[]，forbidden imports=[]**。注册但未导入的文件仅表示字节绑定，不计为执行覆盖。真实 thin entry 的直接依赖和 fresh-review 动态叶模块在执行前绑定，不事后伪补 hash。

全新子进程独立导入 `run_cr12_shared_speed_margin` 与 `_cr12_multi_robot_review.review_attempt_raw`，没有 test/cpu_support 命名空间预载；实际执行 review 后 **test_imports=[]、after-only=[]、149 个 before 绑定文件前后不变**。父进程预加载实际 entry 只用于父 runner 的源码绑定，不能替代这个独立子进程的实际 review。

## A–G 覆盖与口径

| 要求 | 最终实际覆盖 |
|---|---|
| A policy传递 | 正式validator/manifest默认W1；明确policy+5；未知ID、缺W、W1/W5混用、bool/string/NaN/Inf拒绝。实际supervisor builder→child env→CLI/frozen→entry→runtime一致；preflight/command/外部expected mismatch拒绝。W5 raw不能自行授权，原默认reviewer对W5 journal拒绝 |
| B 正常等待 | 当前ready在0.9/1.1/4.999/5/5.125s；保留ready-first，未新增严格到达证书。重复通知不续期；sampled比began晚.25s仍用原began；主线程owner已空不另发W。真实额外2个source区间被拒绝且原计数保留，下一update及额外setter为0。错release/source/outer/play-generation/foreign finish拒绝。原同步callback与零physics路径实际执行 |
| B 重入补项 | 直接正式finish单元端口在首budget记录后合成暂停，再于+2s同outer重入；began/timeout/deadline均复用、outer_return/budget只各1次。此为API单元暂停，不宣称生产异常发生后可以正常恢复 |
| C 活动scope | 活动OFF剩余2s优先W5；terminal/retired历史保留并排除。原request/PLAY/init/capture各2s及tail1s最小项；缺init/capture起点拒绝。无效scope保持`M2_HANDOFF_NOT_ESTABLISHED`和原消息前缀 |
| D 失败与持久性 | source已接受但真正owner/lock/release未齐，时间到仍失败。实际当前fail先于合成.328s诊断延迟/OSError；原首错、gate和固定closing不变，错误只secondary；迟到release不继续。永久owner到原soft仅partial，无强清owner/锁、无新seal，virtual clock不实际睡眠55s。原atomic seal/合法尾部独立复核 |
| E 正式短链 | 实际生产HOLD_OFF＋IDLE source/control/session/Camera FSM路径；正常4C/ACK软件对照及3C失败对照。合成前史与真实短段增量分开，未重跑600定位反馈/28路线/8798步链 |
| F CORE | sealed_stop=false仍记录真正传入的copied CORE零退出事实；helper保持sealed_stop、非AUX含UNKNOWN全退出、grace门。非零/live/forced、缺closing、晚窗、身份/集合变化、snapshot/外部run绑定、缺观察拒绝。真实registry服务函数先snapshot返回后采时并写事件，再返回给loop；完整OS监督循环没有在CPU伪装执行。后续review异常保留copied事件/费用，未将copied费用断言称新磁盘账本验证 |
| G 清理投影 | 实际原close_reference有资格/无资格端口；Camera/private/STOPPED/app_close四分项。未执行不耗attempt；设备替身实际调用异常后不再调用。local idle metadata不签SDK许可，晚STOPPED不倒签前次释放。实际call marker可补足最终result尚未保存的调用事实，不能把begin marker写成return |

等待统计由正式 reviewer 在实际小 journal 内归约：五个READY count=5、sum=17.124s、max=5.125s，READY>1共4条，阶段来自匹配的当前source。另一个极短 copied-input reducer 检查source time不匹配时明确UNKNOWN；该纯归约负例不宣称其输入经过完整handoff验收。

## 两个业务短对照与 fresh 完整 review

正常4C对照：`cpu_artifacts/fixed5s_software_dmdf8ska/synthetic_trace.jsonl`。真实软件 authority/Camera/owner/handoff 与声明的 completion/control 端口，**4C、ACK1、50 outer/50 source、finalized4**。实际正式 HandoffReviewSink 使用外部W5，transport integrity及selected semantics均true，complete=true、errors=[]；默认W1 reviewer对同一新journal拒绝。不据此证明省略的数值运动历史。

三C失败对照：`cpu_artifacts/fixed5s_software_ur7m3166/synthetic_trace.jsonl`。**3C、ACK0、94 outer/42 source、finalized3**。正式 HandoffReviewSink外部W5绑定，integrity/semantics true、complete=false、errors=[]。这里选择的是handoff sink及transport完整性，不冒称所有NumericSource/业务Camera物理历史全流通过。

HOLD 初态/增量：

- 三C、receipt与退役由旧正式短软件链产生，没有手填authority C。
- helper先前Camera outer独立推进；实际连续执行**52个原`advance(lambda:None)`零物理outer**追平，source仍c38、counts/历史不变。该夹具衔接不迁入native调度策略。
- c38 copied合成到站初态通过原writer取得CPU软件receipt；不是新native读取。c39先恢复正式capture/receipt，在其真实main-service observer内初始化controller，之后新boundary走实际HOLD/IDLE反馈。
- 每机prior command/feedback各**声明1**；由实际公开propose→commit初始化软件状态。省略此前运输/600定位反馈。阻塞callback前的快照commits4/feedback3，**本短段实际增量commit[3,3]、feedback[2,2]**，不是最后callback之后的事务总量。
- 真正Camera FSM为r0 CAPTURE_CLOSING、r1 retired SUCCEEDED_OFF；活动OFF剩余2s优先W5，到期fail。迟到release只用于退出，未恢复许可、未补C/ACK、未改变三个receipt/退休历史。

fresh完整review使用另一条4-source实际entry前缀，**不把上述合成完成历史交给numeric reviewer冒充通过**。产物：`cpu_artifacts/fixed5s_entry_prefix_78n3nvv4/fresh_actual_review.json`。实际`run_shared`使用正式entry policy/env/admin配置，替换的仅App/Stage/NumPy设备端口；第4个source通过原actual速度门产生`MOBILE_NATIVE`失败，接受前缀到c3。全新CPU进程实际运行完整`review_attempt_raw`，**verified=true、complete=false、errors=[]**，数值/物理owner/业务/handoff/评价等正式sink参与；该结论是合法失败前缀，不是四任务完成或native实验PASS。

## 迭代、修复和保留

| 记录 | 原结果 | 具体边界 |
|---|---|---|
| fast01 | FAIL，10/27，4.172s | fixture重复使用snapshot.sequence=1，新增CORE集合的summary正确拒绝source order；故意抛错release端口未在fixture teardown前恢复，出现teardown错误。保存改前Q后修正两处夹具 |
| fast02 | PASS，10/27，4.469s | 中间快组；不与final01累加 |
| handoff01 | PASS，9/8，147.500s | 中间正式handshake/短链；不与final01累加 |
| fresh01 | FAIL，3/7，20.984s | child预hash清单包含Torch动态伪`__file__` `_ops.py`，实际文件不存在，尚未进入review。改为实际文件筛选；同期将CompactRecorder接入相同合成clock，消除CPU source=100/marker=实clock的混域 |
| fresh02 | FAIL，3/7，28.266s | child实际full review已verified=true/complete=false，但provenance和evaluation stream两个动态叶模块无事前hash，after-only如实保留。下一轮仅执行前绑定直接文件，未补改旧记录 |
| fresh03 | FAIL，3/7，29.422s | 三个方法均OK且child绑定完整；父runner动态加载`run_cr12_mounted_transfer.py`无prehash，整体FAIL。保存runner后在测试前导入实际thin entry以真实绑定闭包 |
| final01 | **PASS，22/42，180.594s** | 最后冻结的生产/Q/runner统一执行一次，父/子闭包均无after-only；作为唯一当前正式CPU总计 |

全部原JSON/TXT保持；修改前Q/runner小版本位于`test_versions/`，与原结果SHA对应。生产修正由各owner完成，本分工上述失败修复只涉及测试/runner；不因方法局部OK而把整体FAIL改成PASS。

## 实际最终命令

工作目录`E:\Project\IsaacLab_HARL`：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_fixed5s_handoff/repro/run_cpu.py final01 test_cr12_fixed5s_handoff test_cr12_fixed5s_policy_entry test_cr12_fixed5s_closeout test_cr12_fixed5s_app_close_marker
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B logs/scan_assignment/20261105_cr12_fixed5s_handoff/repro/summarize_formal_cpu.py
```

fresh子进程由正式Q实际调用同一`sys.executable`及`-X utf8 -B -c`，完整code/argv保存在`cpu_final01.json`对应test evidence的`fresh_child_command`。其stdout/stderr、request与完整review投影在上述独立CPU artifact目录。摘要脚本不测试、不读取journal、旧raw或启动原生资源。

这些结果支持正式软件合同和确定性交错，不证明W5为已标定最坏时延、不证明SDK全局派发退出，不保证后续唯一native运行完成。同步IO/native/锁不能由虚拟时间等待抢断，仍依赖原外层监督。未知消费者结果保持UNKNOWN/NOT_EXECUTED，当前physical profile/API上限/速度门/正常C条件未由这些测试修改。
