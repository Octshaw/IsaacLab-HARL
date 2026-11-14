# 2026-11-13 中央相机短测复测更新

[本次原图、视频及分别结论](../20261113/CR12_CENTRAL_CAMERA_CAPTURE_METADATA_FIX_NATIVE_RECHECK_REPORT.md)：下方同一`--scenario central-camera-check`命令已实际取得1张r1/t2 PNG、1次Complete/交付及Camera/adapter各1次退役，自动停止请求已被runtime接收。无需更改命令。当前图像绿白目标可辨，下缘有红白前景遮挡；不是新安装四任务验证。

业务子复核通过，但整体复核因停止后的outer边界记录失败；source STOPPED/私有清理未成立，资源自然退出PASS。不能将监督exit1一概改写为正常取消或认为完整关闭链已通过。此次无新生产改动，只补正式保存CPU往返检查；无再次App。以下是前轮形成时的历史说明，错误记录保留。

---

# 2026-11-13 独立中央相机短测选项

[安装/短测及原错误记录](../20261113/CR12_CENTRAL_CAMERA_MOUNT_INTEGRATION_AND_CAPTURE_CHECK_REPORT.md)。用户已确认中央名义安装；以下新选项保持原Scanner目标/运动，使用按新安装固定的四块靶板。首个图像保存、交付且Camera/adapter退役后自动经原operator-stop结束；仍可回本终端按Enter提前请求结束。每次新目录/私有配置，无自动重试。

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario central-camera-check
```

本轮唯一App已定位/收帧/OFF，但metadata类型错误使交付前失败，无PNG、无Complete，预定停止未触发。当前已做一行记录归一化及6项CPU回归，尚未原生复测；不承诺以上命令已经验证能保存图像。运行版错误和源码已保留。资源退出PASS不覆盖source停止回调/私有清理缺项。下方旧baseline/integrated-demo命令默认安装和完整运行方式不变；旧4/4证据保持。

---

# 2026-11-13 当前显式demo版本：根线/角FD诊断v2，已取得一次4/4

[本轮实现与观看报告](../20261113/CR12_DEMO_ROOT_TWIST_FD_DIAGNOSTIC_V2_IMPLEMENTATION_AND_RUNTIME_REPORT.md)。同一 `--scenario integrated-demo` 命令现在明确绑定 `integrated_demo_root_twist_fd_diagnostic_v2`；无标识旧记录、v1及裸命令baseline语义不变。每次仍自动创建独立目录/私有配置，只执行一轮；运行中回到启动终端按Enter请求沿原关闭链结束，不使用时间轴Stop。

本次一次原生4/4、四张真实对应图案、交付/Camera与adapter退役各4、ACK1；独立复核verified=true/complete=true，source STOPPED、私有清理返回、资源退出分别成立。线/角FD偏离依然存在，不承诺每次成功或物理输出逐位一致。唯一App后仅修离线结果页，使帧后末次交付与四原图明确呈现；不影响人工启动命令。下方11月12日及更早内容为当时状态，保留不改写。

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario integrated-demo
```

先播放现成约93.7秒展示片，无需启动仿真：

```powershell
Start-Process -FilePath 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261113_cr12_fixed5s_handoff_gui_e39f2a8f\attempt_01\observation_media\integrated_demo_display.mp4'
```

---

# 2026-11-12 当前版本：根线FD诊断化，一次观察仍为2/4

[实施与本次结果](../20261112/CR12_DEMO_ROOT_LINEAR_FD_DIAGNOSTIC_IMPLEMENTATION_AND_RUNTIME_REPORT.md)。显式 `--scenario integrated-demo` 使用修订 `integrated_demo_root_agv_linear_fd_diagnostic_v1`；原裸命令/旧记录语义保持，命令无需换目录或attempt。根/AGV线FD保留0.0017参考线与偏离诊断，其他原检查继续执行。

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario integrated-demo
```

本轮代理唯一App已结束，命令不承诺四任务成功：本次t2/t1完成并拍到对应图案，t3定位208次线FD偏离没有单独停止，但50.4333秒被原角FD检查拒绝；t0尚在移动。资源自然退出PASS，source停止/私有清理未完整，原exit1保留。后处理任务归属连接已局部修正，不能称当前工作树又经历了一次原生运行。没有自动重试，也不改变用户后续自行调用的次数。

先直接看本次约56.43秒视频，无需启动App：

```powershell
Start-Process -FilePath 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261112_cr12_fixed5s_handoff_gui_d337ac24\attempt_01\observation_media\integrated_demo_display.mp4'
```

29.55秒绿白横纹采集、38秒左右蓝白竖纹采集及接续，末页保留2/4和实际角向首错。原片、帧索引、两原PNG及原错误均保留；没有t0/t3采集。以下是历史版本的原正文，不覆盖本次事实。

---

# 2026-11-12 当前状态：IK额外拒绝已删除，integrated demo实际2/4

[本次判据评估、真实采集与观看报告](../20261112/CR12_DEMO_IK_NECESSITY_REVIEW_AND_RUNTIME_REPORT.md)。固定命令仍为下方显式 `--scenario integrated-demo`；每次独立目录/私有配置、无自动重试，裸命令旧baseline不变。无需为观看本次结果启动App，可直接播放：

```powershell
Start-Process -FilePath 'E:\Project\IsaacLab_HARL\logs\scan_assignment\20261112_cr12_fixed5s_handoff_gui_87f7ddd8\attempt_01\observation_media\integrated_demo_display.mp4'
```

本次唯一App已完成收口：t2绿白横纹、t1蓝白竖纹真实采集并Complete，各自接t3/t0；t1图中有邻近红纹边缘。约54.62秒展示片保留48.6秒近似1×实际过程与失败结果页。新首错是r1/t3定位期间既有native速度一致性检查，完整demo尚未完成。源码仅删除无独立依据的IK混合残差硬门，保留原实际到位标准及其他检查，不自动放宽新首错阈值。

所属进程全部自然退出、无强杀，资源PASS；runtime STOPPED/私有清理未成立，停止链FAIL，不能称全部正常关闭。独立复核保留失败收口事件先于failure的记录顺序错误。使用行为未新增永久运行额度或准入条件；本轮代理1次App授权已用完，不自动续跑。下面原报告形成时的失败状态按历史保留。

---

# 2026-11-12 使用补充：显式 integrated demo，当前仅有失败前缀

[新demo实施与实际视频报告](../20261112/CR12_INTEGRATED_TASK_DEMO_IMPLEMENTATION_AND_RUNTIME_REPORT.md)。原裸命令仍选择旧baseline；只有显式 `--scenario integrated-demo` 选择四图案靶面/新Scanner目标/局部参考与预算。每次仍创建新目录与私有配置，无自动重试。

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario integrated-demo
```

该命令是新场景的固定入口，不代表完整demo已通过：唯一一次新App在r1/t2到站后被新增IK端点残差判据拒绝，0/4、没有采集；判据缺陷保留待后续修订，本轮不再次执行。可先看报告中的实际移动前缀视频，不需启动App。旧B正常四任务成功不受影响。

本次进程全部自然退出、资源归约PASS；runtime source STOPPED未观察、私有清理未执行，停止链证据FAIL，不能统称正常关闭全链通过。启动命令、原片、退出和错误全部保留。以下旧正文原样保留。

---

# 2026-11-12 使用更新：默认 Camera Light 与动作记录

[两次原生观察及视频报告](../20261112/CR12_GUI_LIGHTING_STOP_AND_NEAREST_OBSERVATION_REPORT.md)：固定命令不变；新观察入口在 preplay 通过本机 UI API 一次性启用 Camera Light，用户仍可自由调整灯光与视角。照明和 collision 可见性可能影响扫描图像，不只影响旁观窗口。

默认尝试录制既有视口，保存到每次 `attempt_01/observation_media/viewport_sampled.mp4`，附 `startup.png`、`frames.jsonl` 和媒体摘要。1280×720，最多墙钟2帧/秒、实际帧按10fps播放；是带时间索引的抽样记录，不是实时等速视频，不补帧。媒体错误独立记录，不作为机器人成功/失败门槛。

本轮用户特别授权的两次 App 已结束：A 在移动中通过同一个停止请求接口提前结束，0/4、资源 PASS；B 从新目录重新启动，4/4、独立复核 verified=true/complete=true、资源 PASS、退出0。两次同源码；全局源配置未变。工具未覆盖真实键盘 Enter，主操作说明仍是返回启动终端按 Enter，等待关闭和归约后再运行相同命令。视频及精确覆盖范围见新报告。

以下为 11 月 11 日形成时的实现/检查原文，保留历史“未原生运行”和当时默认照明的边界；当前默认及新增运行证据以上述更新为准。后续用户每次手动执行仍只启动一轮，无自动重试；本轮代理两次授权不扩大为自动实验权限。

---

# CR12 移动共享 GUI：可重复人工观察入口

日期：2026-11-11。基点为 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`，实际运行使用当前工作树。**已实施并完成非原生检查；Codex 未启动 Isaac App。** 保留全部已有文档、历史结果与账本，没有 Git 写操作。

## 使用命令与结束方式

在 Windows PowerShell 每次执行同一段命令即可，无需手改日期、目录或 attempt：

```powershell
Set-Location -LiteralPath 'E:\Project\IsaacLab_HARL'
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output `
  -p 'C:\isaacenvs\isaac45_harl' `
  'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B `
  'scripts/environments/observe_cr12_shared_gui.py'
```

入口自动准备当前输入和独立私有配置，执行正式 `--prepare`，随后只调用一次正式监督器。没有自动重试或循环运行。每次用户主动调用表示启动一轮观察；无需逐次找 Codex 重新准备。这不授权 Codex 启动 App。

- 终端首先打印本次目录 `logs/scan_assignment/YYYYMMDD_cr12_fixed5s_handoff_gui_<唯一后缀>/`，下文称 **G**。每个 G 使用自己的 `attempt_01`，不复用旧额度。
- 另开 Isaac Sim 4.5 窗口。沿正式入口 GUI、Camera enabled、D3D12 配置：`HEADLESS=0`、`ENABLE_CAMERAS=1`、Windows Kit `--/app/vulkan=false`。入口没有虚构 `--gui` 或 `--d3d12` 参数；原物理后端不变。
- 默认尝试一次性设置 `/OmniverseKit_Persp`：eye `[5,-6,4.6]`、target `[0.4,0,1.5]`。不逐帧回位。实际机位适用性待观看；未取得观察相机时记录原因，继续允许手动选择 **Perspective**。Alt+左键旋转、中键平移、Alt+右键缩放；不要编辑机器人、任务或扫描相机变换。
- **主动结束：切回启动命令所在 PowerShell，按 Enter 一次。** 终端记录请求，App 在原 PLAY 外层更新边界接收，沿原 abort/failed-closeout、资源关闭和监督归约收口。启动加载或当前原生调用尚未返回时，请求需要等待，不承诺立即关闭。无需操作时间轴 Stop；本入口不以直接关窗或强杀作为正常停止办法。
- 正常完成或停止后，GUI 按原流程自动关闭，不无限保留最终画面。GUI 关闭后仍可能处理结果；等待终端打印日志位置、退出状态并返回提示符，再运行同一命令。前一轮仍在准备/运行/关闭/归约时会说明状态，不删除账本或强杀进程。未改变既有机器人 watchdog、执行预算或关闭时限。
- 可自行使用屏幕录像，例如已有 Game Bar。录像不接入执行调度，也不是启动条件。默认不新增灯光；GUI 的 Camera Light 属于渲染设置，不能视为仅影响旁观窗口。改变灯光或本次 collision 渲染可见性也可能改变扫描图像。

## 重复启动、配置与记录

`observe_cr12_shared_gui.py` 是常规源码入口，`_cr12_gui_preparation.py` 从原准备逻辑提取本次需要的部分。每次重新取得当前合同、源码字节与针对性 CPU 结果，不导入某日 repro 的可执行脚本，不将旧 PASS 换哈希。

仍复用本机保留的 11 月 5 日小型 preflight JSON 中未变的 installed/asset/helper 身份参考和关闭策略，实际核对身份；报告引用保持历史含义。运行不读取或重 hash 历史大 raw。这是当前本机入口，**不是不带这些本机材料的新 checkout 的独立发行包**。

每次正式 prepare 从现有全局源配置生成新的私有副本，先完成已有窗口设置再冻结。全局源配置不写入，上次 Kit 写回的整个私有文件不作为下次基线。启动前副本另存 `G/repro/private_config_before_app.json`；当次退出后读取可写私有文件，保存 JSON 语义差异。用户可以自由调整当次旁观视角，不承诺跨次保留所有观看偏好。

| 记录 | 位置（相对 G） | 含义 |
|---|---|---|
| 终端输出、准备异常、监督错误 | `launcher.log` | stdout/stderr 合流保存；App 前异常也保留，不清屏 |
| 调用、命令和退出 | `invocation.json`、`input/prepare/run_command.json`、对应 `*_exit.json`、`launcher_exit.json` | 表中 input/prepare/run 表示三个文件名前缀；实际执行到哪个阶段就保存哪个 |
| 当前输入和检查 | `repro/preflight_input.json`、`repro/cpu_observation.json/.txt` | 新的实际绑定、检查范围；不冒充原生结果 |
| 冻结和私有配置 | `attempt_01/preflight.json`、`attempt_01/private_config/user.config.json`、`attempt_01/source_private_config_summary.json` | 原正式校验保留，前后配置分开 |
| 主动结束和结果 | `attempt_01/operator_stop_request.json`、`attempt_01/result.json`、`attempt_01/supervisor_result.json`、`observation_summary.json` | 请求、是否接收、原始首错、辅助异常、实际完成计数、资源关闭、强制终止及退出码分别保留 |

结果摘要不会把取消写成成功，也不把任意 KeyboardInterrupt/非零退出统一改为取消。已发生的原始首错优先保留；若请求到达时 App 已退出或处于归约，可能只有请求记录而无 runtime 接收记录，不能称已执行主动关闭。监督器的原生输出、独立复核和 capture 仍在本次 attempt，未复制历史大日志。

## 双机器人显示接入

源码确认：当前移动双机器人 `make_source_class.create` 原来创建场景并应用 sleep override，**没有调用旧 collision visual helper**。旧 helper 本身支持传入 root；这次在观察入口显式选用的 source wrapper 中，为 `/World/CR12_0`、`/World/CR12_1` 分别复用 `inspect_preinit_mapping` 和 `CollisionVisualOverride`，在物理初始化前各 apply/seal 一次。默认未选择 GUI manifest 的旧执行路径保持原样。

选择规则沿用历史修复：仅隐藏身份明确、存在独立正确 visual 的 10 个 collision 渲染叶节点/机器人；不隐藏 link 父节点，不删除 Mesh，不关闭 collision，不改变质量惯量、关节、机器人/任务变换、控制数学或 Camera 外参。前后 composed physics 比对及 helper 的正确 visual 可见检查沿用原机制；不在运行中撤销重应用。显示映射无法建立时写紧凑诊断，不新增物理准入门槛。

- 车体候选遮挡为 `agv/collisions/agv_collision/mesh`，正确 visual 为相邻 `visuals/agv_visual/mesh`。历史 guide collision 与 visual 同时显示的原因适用，但当前画面不能仅凭历史认定。
- 末端对应 `link_6/collisions/scanner_collision/mesh` 和独立 `visuals/scanner_visual/mesh`。
- carrier 是另外的 `/World/CR12_0Carrier/Collision`、`/World/CR12_1Carrier/Collision`，场景源码为 size `0.02 m` 的 Cube，局部中心 `[-0.35,0.30,2]`。不在旧 helper 的机器人 collision 选择内，未隐藏或更改。不能凭“底部方块”描述把具体像素判定为 carrier。
- 实际 Stage 读回在 `attempt_01/result.json:gui_display`，含两机器人上述叶节点和 carrier 的存在性、类型、可见性及 Cube size；机位/灯光读回在 `gui_initial_view`。只有用户后续运行才能确认当前 Stage 的正确 visual 存在、覆盖成功和实际观感。

原 helper 的依据为 [10 月 4 日几何一致性报告](../../202610/20261004/CR12_VISUAL_GEOMETRY_CONSISTENCY_REPORT.md) 与 [10 月 7 日 pre-init 集成报告](../../202610/20261007/CR12_VISUAL_PREINIT_INTEGRATION_REPORT.md)。历史单机器人证据不推广为本次双机器人原生验证。

## 实际改动与检查

新增 `scripts/environments/observe_cr12_shared_gui.py`、`_cr12_gui_preparation.py`、`_cr12_gui_observation.py`，以及 `source/isaaclab_tasks/test/test_cr12_gui_observation.py`。局部修改 `_cr12_multi_robot_runtime.py`、`run_cr12_shared_speed_margin.py`、`run_cr12_carrier_transfer.py` 的可选 source/preplay/update hook；`_cr12_shared_speed_margin_supervision.py` 为显式 GUI manifest 绑定新增直接输入。没有修改场景配置、原 visual helper、资产或外部安装文件。

当前代码连续两次执行上述命令附加 **`--prepare-only`**，均退出 0、正式监督器 `prepared=true / process_created=false`：

| 本机检查目录（logs/scan_assignment 下） | 检查结果 |
|---|---|
| `20261111_cr12_fixed5s_handoff_gui_cc9fbb85` | 9 方法 PASS，1.433 秒；正式 prepare 通过 |
| `20261111_cr12_fixed5s_handoff_gui_20c4796d` | 9 方法 PASS，1.471 秒；正式 prepare 通过 |

覆盖独立目录/不覆盖、测试副本的 private writeback 隔离、正式命令连接、启动前错误输出/真实退出码/无重试、真实 runtime 的停止首错锁存、双根 pre-init 调用、旧默认路径兼容、观察相机 API 调用及结果事实分离。USD/相机使用明确假端口；停止测试使用现有 CPU fixture，不执行物理或真实 Camera。全部 8 个新增/修改 Python 文件 AST 通过，两个当前 preflight 对这 8 个文件的真实字节绑定均一致，源配置未变，禁止原生导入清单为空；`git diff --check` 通过。更早 `..._158633ae` 是中间版本的 7 方法准备记录，保留，不作为最终代码证据。

没有执行原生 run；真实 GUI 显示、Enter 关闭和再次手动运行仍待用户实际确认。当前只读进程查询未发现共享正式 supervisor/run 进程。E1/M2/N4、nearest、五个合法 pair、WORLD 目标、移动/定位/采集及正式生命周期保持原流程；不硬编码历史任务顺序，不承诺每次输出相同或 4/4。

## 用户补充与历史边界

用户明确补充：11 月 11 日首次 GUI 运行是用户调整显示、发现外观不对后主动中止。旧记录中的 1 Complete、身份异常、KeyboardInterrupt 和退出码全部保留；既不能因此称为系统自主中止，也不能把所有异常必然归因于手动停止。[旧排查报告](CR12_SHARED_GUI_REPEAT_LAUNCH_DIAGNOSIS.md)与原始日志不改写。第二次首先 private-config 绑定拒绝且旧 attempt 另已使用；本入口以每次新输入和新配置解决，不恢复旧配置重用旧 attempt。

[11 月 5 日完整成功](../20261105/CR12_FIXED5S_HANDOFF_AND_CORE_OBSERVATION_RUNTIME_REPORT.md)保持成立。当前工作树含 helper grace、M31/M33 和本次接线，不能把历史成功当作当前原生复验；新运行失败也不推翻历史。没有 H2/H3、学习、Phase B 重新验收或新增机器人失败阈值。本轮到交付命令停止。

## 辅助证据对应

| 结论 | 位置 | 边界 |
|---|---|---|
| 重复启动/独立配置/正式监督 | `scripts/environments/observe_cr12_shared_gui.py` 的 `main/run_command/snapshot_config`；`_cr12_gui_preparation.py` 的 `prepare_input/build` | 每次人工调用一轮；没有自动重试 |
| 显示与停止最小接入 | `scripts/environments/_cr12_gui_observation.py` 的 `apply_display/Observation.poll_stop`；`run_cr12_carrier_transfer.py:run_candidate` | 复用已有 helper 与关闭链；原生待确认 |
| carrier 身份 | `scripts/environments/_cr12_mounted_transfer_scene.py`；双机器人调用在 `_cr12_multi_robot_scene.py` | 源码事实，实际 Stage 读回待运行 |
| 最终 CPU/准备证据 | 上表两个 G 的 `repro/cpu_observation.json/.txt`、`launcher.log`、`attempt_01/preflight.json` | 本机 logs，不随普通 Git checkout 提供；无 App |



## 2026-11-14 新独立布局选择（本轮运行3/4）

新增 `--scenario staggered-multidirection-demo`，保持原baseline/integrated-demo/central-camera-check选择和历史正文。新选择不启用首采集自动停止；每次用户手动调用仍独立准备一轮，无自动重试。完整命令、可观看视频和本次失败前缀见[正式接入报告](../20261114/CR12_STAGGERED_MULTIDIRECTION_DEMO_NATIVE_RUNTIME_REPORT.md)。本次r1完成t3后idle proposal触发既有trust，t0未完成；停止/私有cleanup缺项与进程自然退出分开记录，不能承诺当前新场景4/4。Codex本轮唯一App已用完且已停止。

### 2026-11-14补充：新移动控制合同，命令不变

用户已接受Initial-anchor trust方案B。[本轮实施报告](../20261114/CR12_INITIAL_ANCHOR_TRUST_POLICY_NARROWING_IMPLEMENTATION_REPORT.md)记录新baseline/integrated/staggered启动的`mobile_shared_initial_anchor_policy_v1`：不执行相对整轮initial_q的累计角度盒，其余数值/几何/到位检查保持。旧profile和无版本旧记录仍按原trust解释；central-camera-check未改。固定入口及参数不变，新启动仍独立生成目录/输入并绑定真实源码，不能复用旧冻结输入。

本次仅CPU实施：最终9项针对性测试通过，旧扩展numeric夹具缺checks的问题单独保留；没有prepare或App，不宣称新版本已原生4/4或已解决全部IDLE问题。上段3/4失败属于历史版本，原结果不改。下一次原生运行仍待独立明确授权。


## 2026-11-14追加：新Trust合同下Staggered完整原生Demo

本次显式`--scenario staggered-multidirection-demo`唯一App已取得4/4、4次交付/双退役、4张正确图案原图和ACK1，独立verified/complete=true、errors=[]。新no_initial_anchor_box实际进入控制，r1原IDLE保持28.7秒，r0完成t0，无新控制首错。STOPPED/私有cleanup返回与资源自然退出PASS；App close返回未观察等边界见[本次主报告](../20261114/CR12_INITIAL_ANCHOR_TRUST_NARROWED_NATIVE_DEMO_REPORT.md)。历史正文保留，不把旧3/4改写。

固定PowerShell入口不变，每次人工调用创建独立目录；本轮不再代为启动：

```powershell
Set-Location E:\Project\IsaacLab_HARL
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' python -u -X utf8 -B scripts/environments/observe_cr12_shared_gui.py --scenario staggered-multidirection-demo
```

已生成的本次约93.72秒Camera-goal-only成片位于仓库根相对路径`logs/scan_assignment/20261114_cr12_fixed5s_handoff_gui_cc0f42eb/attempt_01/observation_media/staggered_demo_camera_goal_only_1x.mp4`。动作末帧在最后交付前约0.01667秒，末次原图/4/4/ACK在明确结果页显示。原片及四张RGBA原图保留，完整人工观看留待用户，不需要再启动App才能观看。
