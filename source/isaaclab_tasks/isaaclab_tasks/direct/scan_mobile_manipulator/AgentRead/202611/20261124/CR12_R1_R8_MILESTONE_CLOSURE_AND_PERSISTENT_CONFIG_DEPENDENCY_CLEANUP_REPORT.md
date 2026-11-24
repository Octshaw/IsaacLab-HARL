# CR12 R1–R8 阶段收口、长期配置依赖整理与手动提交审查

2026-11-24，分支 `main`，HEAD `72a261ddf5e0fc61fcf776f62fecb3ddbdbb998a`。**C1 的稳定定义、隔离验证所需的输入、已完成实验的原始证据，现在有各自明确的读取入口。** 本轮只做离线整理与 CPU 验证。

## 阶段证据

| 阶段 | 保留的结论及边界 |
|---|---|
| R1 | 审查 AGV/CR12、扫描仪、质量/惯量和已有 Native 反馈，建立基线与候选来源。 |
| R2 | 核对厂家模型、关节坐标与惯性资料，定义 D1 仿真试验限力。厂家模型与工程选值的证据分别保留。 |
| R3 | 从写接口修复到 fresh B0/D1 配对。r1/task29 同目标 66 个反馈内，D1 将 J3 最大位置超前从 35.502 降至 17.103 mrad。 |
| R4 | D1 在自然 r1/t13 中通过历史 J3 边界，J4 在 Physics 4849 首次触发保护。 |
| R5 | 离线重建 4849 的真实位姿、负载与 J4 跟踪误差，形成固定构型对照。 |
| R6 | 提高 J4 刚度至 300 Nm/rad，J4 保持误差 RMS 下降 33.86%，两组 J2 六秒内均漂移约 1.03 rad。 |
| R7 | D1+K1 通过原 J4 边界，在 Physics 5098 由 J2 首次触发保护。 |
| R8 | C1 在单 CR12 原 A2 第 8,768 个反馈达到 POSE_REACHED，连续 121 个反馈覆盖 1.00000005 s。Scanner WORLD 最终误差 0.00345146 mm、0.00029057°。第二次 App 定位封存后被强制回收，全部 owned 进程退出，resource_closeout_pass=false。 |

R8 的工程结论保留为 `R8_DRIVE_TUNING_COMPLETE`、`ISOLATED_A2_POSE_VERIFIED`、`READY_FOR_M3N50_REPRESENTATIVE_RETEST`。多机自然 Capture、Authority Complete、有效 on-policy 学习、HAPPO 正式训练均待后续工作。没有实物驱动标定结论。[R8 正式报告](CR12_GAIN_TUNER_ASSISTED_BOUNDED_FULL_ARM_DRIVE_TUNING_REPORT.md) · [R7 自然执行](../20261123/CR12_D1_K1_M3N50_R1_T13_NATIVE_COMPLETION_REPORT.md)

## 初始工作树与审查方法

本地 main 比现有 origin/main 引用领先 4 个提交。开始时暂存区为空，23 个 tracked 文件已修改，53 个 untracked 文件（按文件展开），合计 76 个待辨认路径。tracked 差异共 409 行增加、43 行删除。初始与最终逐路径比较，既有 M1/M2 功能、阶段文档和 R1–R8 修改分别归属。四个 derived USD 由用户管理，整个 logs/scan_assignment 已忽略，Git 索引下该目录为零项。仓库另有 17 个早已跟踪、目前匹配 ignore 的路径，包括历史 AgentRead、小部分 VS Code 与 dataset 文件，保持现状。仓库根没有 AGENTS.md，已读取任务目录 AgentRead/AGENTS.md、进展、索引、上一轮 PD 审查及 R1–R8 主报告。[上一轮 PD 迁移](../20261122/S3_MILESTONE_GIT_R1_PD_CONFIGURATION_MIGRATION_AND_COMMIT_READINESS_REPORT.md)

检查覆盖 scripts/environments、其 configs、source/isaaclab_tasks/test、NativeTrainingHost、M3/N50 的代表性入口、A2 与物理审查工具。对日期、logs、JSON/CSV、read/open 进行检索后，沿 GROUP、PRIOR、PLAN、ports.R、模板继承及摘要验证器追踪到实际读点。路径文字还用于选择输出目录、验证事件来源、构造无磁盘测试对象；这些情况按实际打开行为判定。只读紧凑输入和必要原件，没有解析大型历史 Journal。

## 配置与依赖处置

| 类别 | 代表性消费者、访问时机与处置 |
|---|---|
| A · PRODUCTION_CONFIG | mounted 场景的 selected_configuration() 读取 configs/cr12_pd_runtime_reference_v1.json，同 rokea_cr12.py 静态源值和源摘要独立核对。基线 Kp [200,4000,2000,200,1000,150]、Kd [20,550,166,12,37,7]、maxForce [20,60,30,10,10,5]、速度 0.2。两份生产源与 HEAD 一致。D1/K1/C1 仍在其原 configs 路径。R8 准备入口默认 C1 从版本化文档取值。 |
| B · PERSISTENT_TEST_INPUT | 15 个数据输入，12 个完整复制、3 个字段提取；另有一份被 R1/R2 共用的 N27 数值工具源码按函数提取。四个 pre 子目录与逐文件来源、哈希、消费者见下方台账。 |
| C · GENERATED_RUN_INPUT | 每次运行自己的 prepared、preflight、pilot、owner、私有 Kit 配置、预算、当前源码/资产清单、R3 fresh 配对的同组 B0 锚点仍在对应运行目录生成。R8 同组既有 App 的 wall、run identity 和额度账本必须读取当组文件；空临时组只用于本轮 CPU 检查。 |
| D · HISTORICAL_EVIDENCE | R3/R4/R7 reviewer、review_cr12_full_arm_tuning 与 PD 历史迁移对照继续显式读取相应 attempt。R1/R2 重建历史结论需要 N24/N27/N30/M2-A 原始输入、物理模型与当时的哈希。R5 的归因脚本、R6 配对准备与原工况对照、R8 封存脚本属于当时实验的出处。逐步物理数据与关闭失败记录仍由用户保存。 |
| E · UNRESOLVED / 外部条件 | 十月 identifiable-translation 旧 oracle 的 states60.json 为 5,563,655 字节，test_cr12_identifiable_translation_contract 还动态加载 check_response_criteria.py 及其设计代码；对这组旧 oracle 的裁剪会影响其独立性，留待单独决定。十月独立 contact、policy、shared-handover/video 等旧监督器测试还导入 logs/repro 中的当时脚本，部分 carrier/learning 回放需要整组历史夹具。缺原件时这些特定测试不能完整重放。它们不在 C1 配置、代表性准备或正式 PD 的加载链中。 |

**可复用输入。** scene 有 2 份场景夹具；station 有 6 份首边界、平面轨迹、失败对和终态输入；representative 有 2 份逐字节的历史 prepared 父记录和 1 份资产摘要参考；tuning 有 R6 common.json、nominal_arc.csv，以及从 R7 审阅和 R6 frozen 分别提取的接管状态与隔离输入规格。数值 CSV 供实测负载构型选择与独立轨迹逐点对照。原 prepared 副本仍带旧身份和摘要，R4/R7 仅用作父记录，随后重新冻结当前阶段并校验文件。没有静默回退至日志的读取路径。[15 个文件、原路径及双端 SHA-256](../../../../../../../../scripts/environments/configs/pre/README.md)

**长期消费者。** 更新 M2-A 的外部资产参考、R4/R7 的父记录路径、R6 对共同初态的验证和 R8 准备器。R8 避免继承整份 R6 旧凭据以及其中十个历史日志读点。现场重新计算仓库源摘要、读取当前 Kit 用户配置并检查安装与物理资产固定摘要。测试改读 pre 的入口共 7 个，另有 5 个监督回归经 ports.R 共用同一 mounted 夹具。Git 属性在 pre 内保留 JSON/CSV 字节，防止换行转换损坏独立摘要。生产控制、训练、默认 Host、正式 PD、原保护和物理资产本轮均无修改。[R8 准备器](../../../../../../../../scripts/environments/supervise_cr12_full_arm_tuning.py) · [回归入口](../../../../../../../../source/isaaclab_tasks/test/test_cr12_persistent_inputs.py)

**历史工具。** R1/R2 的可复用计算以 N27 源码 SHA-256 `72b48d0f546e09d671981d064b4ee2d54d262dd715e56358d0eb2b170728458a` 为来源，将 gravity、energy、gradient 放入现有 R1 审查工具，R2 直接复用。独立调用原件比较同一六轴样本的标量、数组和逐体贡献，均逐值相等。原厂 xacro、STL 的版本、来源和摘要在 R2 候选/报告中，几何复算仍需要对应的模型原件。本轮没有复制厂家网格包或整套历史 repro。

**新设备与复现。** C1 本身只需读取代码区的 JSON。加载其原代表性工况同样可以脱离历史 logs。完整本机准备仍要求匹配的 Isaac Sim 4.5 安装、读得通的 Windows 用户/驱动配置、仓库模型及四个用户独立保管的 CR12 USD（主层、base、physics、sensor）。旧 mounted-transfer 专项监督器仍将十月 result/preflight 列入它自己的准入清单；这项历史验证不参与正式 selected_configuration 和 R8 专用监督器。重放历史结果需要原代码与原数据，不能用现工作树冒充封存版本。没有执行新设备 Native 验收或将 C1 接入正式 M3/N50。[C1 参数](../../../../../../../../scripts/environments/configs/cr12_full_arm_drive_tuned_r8_v1.json)

## CPU 验证与提交结论

R4/R7 的原配对合同比较父记录的场景与环境描述。新准备中仍会看到继承的 asset_reference 旧路径、python 路径与版本描述；读取的是 pre 内的父记录，资产本体按摘要验证，未沿旧 asset_reference 打开历史 logs。该描述能说明所复现的环境，不能代替对新设备的运行验收。M2-A 新准备则直接记录代码区资产参考位置及当前解释器。

在仓库内独立临时目录运行 M2-A、R4、R7 的真实 prepare 和 R8 的 freeze + 原监督输入验证。用文件访问拦截器禁止读取真实 logs/scan_assignment；参考文件检查与 frozen 文件生成通过。另将 R8 新生成的 common、cases、goal、seed、settings、资产、安装、helper 和场景/执行合同逐字段与独立历史记录对照；R6 共同初态及旧 R4/R7 父记录摘要均验证通过。R8 的五项业务输入规范化 SHA-256 为 `d82d28dd4bc89ed8b9d09d58c4d3a46c840c0f942e4cd30f2912043b2b77ccd0`。复核从未对真实 logs 做删除、改名或覆盖。

CPU 回归统计与提交核对见下方最终核验。原始 15 份来源在复制前后均按 SHA-256 比对，三个派生文件的输入字段、外部摘要及新的路径解析已核对。历史 R8 报告未回写；两次 App 的历史运行和关闭证据保留。建议的提交信息为 `Close CR12 R1–R8 drive tuning milestone and version reusable experiment inputs`。[按路径和字节数的手动提交清单](CR12_R1_R8_MANUAL_COMMIT_MANIFEST.md)

本轮 Native App **0**、Native Physics **0**、训练 **0**、Git 写操作 **0**。提交前须按清单审阅已存在的前置和混合文件，尤其是 M1/M2 导航段落。由用户手动提交。

### 文件审查

额外核对 M2-A 历史 prepared 的 110 个直接源和 32 个资产。32 个资产逐个匹配，直接源中恰有 3 个与历史版本不同：_cr12_m2_a_representative.py、_cr12_multi_robot_review.py、_cr12_multi_robot_runtime.py。R1/R2 审计 CLI 若要求原始源码身份，需在相应历史代码环境重放。该差异不影响本轮另行生成并验证的新准备记录。

检查了 status、diff、diff --stat、diff --check、ls-files、check-attr、check-ignore 及暂存区。建议集合逐项可见，无 Git 忽略命中，无重复字节文件，无 checkpoint、视频、私有 Kit 配置或大型物理 Journal。常见私钥、访问令牌和 Bearer 凭据模式检索未命中。已有历史报告和 7 份直接复制的 JSON 含机器路径、进程或运行身份；保留这些字段便于验证原始字节。新派生规格使用相对仓库/SDK 路径。R4/R7 的父记录直接复制是因为原验证器用整个文件字节绑定 SHA-256。R7 准备时刷新这次修改过路径的 R4 读取模块，仍验证父记录及其余固定输入。R8 新冻结直接绑定正式 PD、C1 与 pre 文件。

当前 core.autocrlf=true。configs/.gitattributes 的作用域限于 pre 的 JSON/CSV 和被外部固定 SHA 引用的 R1/R2 候选 JSON，保留输入字节和历史 CRLF。原 PD 属性、.gitignore 和生产资产未修改。tracked diff --check 通过；单独对候选新文件做空树比较，原 R8 报告和 run/review/supervise 三个 R8 脚本继承了末尾空行提示，属于已知格式差异。手动清单列出了最大的文件及各组实际字节。

### 最终核验

定向 pytest 共 **104 项通过，另有 220 个子检查通过**。测试按进程隔离，启动命令为 `python -B -X utf8 -m pytest -q -p no:cacheprovider`，以下简称对应 source/isaaclab_tasks/test/test_cr12_*.py。

| 测试模块组 | 通过项 | 子检查 |
|---|---:|---:|
| acceleration_diagnostic_contract、arm_positioning_session、two_task_candidate_math、task_station_planar_contract | 34 | 79 |
| delayed_first_route、pd_runtime_reference | 8 | 6 |
| carrier_transfer_supervisor、mounted_transfer_supervisor、m2_a_native_preflight、r4_d1_representative、r7_d1_k1 | 22 | 66 |
| compact_closeout_supervision、identifiable_translation_supervision、task_station_acceleration_diagnostic_supervision、task_station_parking_observation_supervision、task_station_planar_supervision | 39 | 69 |
| persistent_inputs（实际 M2-A/R4/R7/R8 无历史 logs 冻结） | 1 | 0 |

首次合并收集时，planar_contract 的进程级禁用导入规则拦截 delayed_first_route 依赖的 torch；分进程运行原测试后通过，测试隔离规则保留。复核后的工作树为 30 个 tracked 修改、73 个 untracked 路径，暂存区仍空。66 个直接里程碑路径和 24 个单列的前置/混合路径均已列入清单供用户审阅，另 13 个更早路径留在工作树，未归类路径 0。清单内已审查的范围 具备手动提交条件，外部资产、历史重放条件及自然业务复测边界见上文。

**Classification** · `CR12-R1-R8-MILESTONE-CLOSURE-COMPLETE` · `PERSISTENT-CONFIG-DEPENDENCIES-ORGANIZED` · `COMMIT-READY-AWAITING-USER-REVIEW`

