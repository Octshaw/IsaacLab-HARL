# S3-C2-D1：D3D12/UI App 构造失败离线诊断

日期：2026-11-18。授权附件：`d2971baa-4b2d-41cc-8584-1ced8b314550`。

**S3_C2_APP_CONSTRUCTOR_CAUSE_UNRESOLVED / OFFLINE_DIAGNOSIS_COMPLETE / NATIVE_RETEST_NOT_AUTHORIZED / AWAITING_GPT_REVIEW。**

本轮新增 App 次数 **0**。未运行 Supervisor、AppLauncher、SimulationApp、GUI/headless smoke、GPU/RTX、Physics 或训练。未修改生产源码、安装包、驱动、注册表、用户配置或 C2 场景合同，没有 Git 写操作。

## 1. 结论：故障来源已缩小，根因尚未确定

新增直接证据是：**120×0 已在 `omni.appwindow` 创建应用窗口时出现，早于 Content Browser 启动约9.3秒**。不能把它解释成 Content Browser 的尺寸参数。随后 renderer 挂接默认应用窗口，使用相同尺寸创建 swapchain 失败；UI 初始化栈发生 access violation。

但 C1 与 C2 的启动前私有配置字节完全相同，目标进程收到的窗口/Renderer 参数也相同。没有发现把0传入窗口高度的项目代码、宽高倒置、业务参数泄漏或C2专属窗口配置偏差。**配置请求1440×900为何变成原生120×0，仍缺少创建时的有效settings、native调用参数及HWND对应证据。** 因而不实施猜测性修复，不报告 ROOT_CAUSE_IDENTIFIED / SOURCE_FIX_CPU_VERIFIED。

## 2. Git与实际读取证据

起点 `main`，HEAD=`c7758f9ae77ca65bfb2474b91d2a09da0eae99d9`，index空；35 tracked modified、32 untracked，均为累积工作。记录在 `logs/scan_assignment/20261118_s3_c2_d1_startup_diagnosis/baseline.json`。本轮仅新增本报告、前置两份导航及本地ignored离线诊断脚本/小型比较记录；保留历史正文及失败证据。

读取了适用AGENTS、TASK_PROGRESS、REPORT_INDEX、[C2实施报告](LIFECYCLE_MRTA_S3_C2_LAYOUT_B_NATIVE_INTEGRATION_REPORT.md)与[C1报告](../20261116/LIFECYCLE_MRTA_S3_C1_NATIVE_HORIZON_LAST_SLOT_IMPLEMENTATION_REPORT.md)。主要运行证据均在 `logs/scan_assignment/<组>/attempt_01/`：

| 简称 | 真实运行组 | 启动/退出事实 |
|---|---|---|
| C1 | `20261116_cr12_fixed5s_handoff_s3_c1_horizon` | constructor_return、app_ready；目标PID35868，exit0，resource_closeout_pass=true；原总体仍为前缀结果 |
| C2 | `20261118_cr12_fixed5s_handoff_s3_c2_layout_b` | 仅constructor_begin；PID22620，exit0xC0000005，resource_closeout_pass=false |
| AB | `20261114_cr12_fixed5s_handoff_shared_happo_ab_01` | 更早Shared M2/N4真实启动；PID28680，app_ready、exit0、resource_closeout_pass=true |

三组均读取 command、preflight、result、supervisor_result、source_private_config_summary、私有config、startup_diagnostics、startup_windows、console、Kit日志。另查看11月15日Frozen W1的supervisor及配置摘要：它有app_ready但最终exit124，不当作完整成功运行。

只读检查当前项目启动链、已安装SimulationApp、omni.appwindow设置说明与配置、Content Browser源码。没有导入这些原生包。三个主对照组及源配置共31个关键文件hash写入 `comparison.json`，末次保护检查确认未变。

## 3. C1/C2启动配置对照

“CLI/记录”表示请求证据；C2没有constructor_return后的settings readback，不能将请求值冒充创建时实际值。

| 核对项 | C1 | C2 / 判断 |
|---|---|---|
| 1 Python | `C:/isaacenvs/isaac45_harl/python.exe`，-u -X utf8 -B | 相同 |
| 2 Isaac版本 | Kit/窗口日志Isaac Sim 4.5.0 | 相同 |
| 3 构造入口 | 临时c1_native.py→run_shared→run_mounted→AppLauncher→SimulationApp | run_cr12_layout_b_probe.py→相同公共链；run_mounted及AppLauncher冻结hash相同 |
| 4–6 Renderer/Vulkan/D3D12 | Windows参数准备追加`--/app/vulkan=false`；日志Graphics API=D3D12 | 相同，不是仅根据CLI推测backend |
| 7 headless | CLI false，环境HEADLESS=0，app_ready读回false | 请求相同；创建后读回UNKNOWN |
| 8–9 窗口宽高 | SimulationApp默认window_width=1440、window_height=900；Kit Cmd显式1440×900；返回后settings与native getter均1440×900 | 相同默认/CLI，但appwindow实际创建日志120×0；返回后读回缺失 |
| Renderer分辨率 | 1280×720；独立于窗口宽高 | 相同；不等同CR12 Camera的640×480 |
| 10 可见/最小化 | 先隐藏1440×900，后可见；采样iconic=false | 已观测窗口均隐藏、iconic=false；无“用户最小化”证据 |
| 11 私有用户配置 | 独立attempt目录；pre-App hash见下 | 仅路径不同，pre-App内容相同 |
| 12 UI layout/持久化状态 | 源config仅修改width/height/maximized三项；其余完整保留 | 同一源、同一转换、同一pre-App字节；未发现C2专属零高度布局输入 |
| 13 Content Browser | 同一2.10.3扩展，启动时show_window(True)，ui.Window初始1000×600 | 相同版本/调用，AV栈在ui.Window；其1000×600不是120×0 |
| 14 Qt/窗口环境 | 显式PYTHONUTF8=1、HEADLESS=0、ENABLE_CAMERAS=1、LIVESTREAM=0、XR=0 | 相同；完整继承环境未保存，Qt/QT_SCALE等历史有效值UNKNOWN，不能拿当前环境补写 |
| 15 GPU | renderer/physics GPU0；RTX4060Ti；日志driver610.60 | 相同；本轮不认定驱动根因，也不能据版本一致排除所有系统状态差异 |
| 16 Supervisor传参 | command.argv kit_args→entry original→final→Kit Cmd | 两组链路匹配；正常化私有路径后Kit参数相同，未见覆盖为0或反序 |
| 17 工作目录 | Supervisor记录cwd=仓库；子进程创建使用该cwd；绝对experience/assets路径 | 相同；未有目标GetCurrentDirectory的独立读回，未发现额外chdir来源 |
| 18 初始化顺序 | preflight→constructor_begin→appwindow1440×900→Content Browser/renderer→constructor_return→app_ready→Stage | 同顺序前缀但appwindow已120×0；renderer错误、AV；未到Stage |

共同窗口参数还有x=y=64、maximized=false、scaleToMonitor=false、dpiScaleOverride=1.0、hideUi=False、deferred viewport disableWindowOnLoad=true、enable_cameras=true、fast_shutdown=true。两个constructor_begin参数字典仅有output/preflight/private-config路径及kit_args内对应路径差异。

共同pre-App配置SHA256：
`8bfc571cb3a4501897f2b2bf9f4a40e53862d5eadca77326c91bd32013f70468`。
源配置SHA256：`9b3b72015f7e8ca7a74ad179a81329bc3f00966862dd0ce8f831831a12dea625`，原始window=-1/-1/maximized=true；真实转换改为1440/900/false。C1私有文件运行后被Kit保存，出现minFrameRate=120及5个console source字段差异；C2文件仍与pre-App字节一致。**运行后文件差异不是C1/C2启动输入差异**，不能据此把120误当窗口宽度来源。

## 4. 120×0与Content Browser时间链

以下毫秒取自各自Kit日志前缀，非跨进程时钟拼接：

| C2日志位置 | 事件 |
|---|---|
| `kit_20261118_164105.log:5` | 完整Kit Cmd包含window1440×900、renderer1280×720、D3D12请求 |
| 同文件:6 | Applied configs列出kit-core、仓库rendering experience、该attempt私有config |
| 同文件:3382，15,084ms | `omni.appwindow.plugin Created window: width=120,height=0` |
| 同文件:3999，24,394ms | Content Browser扩展开始startup；比异常尺寸创建晚9.310s |
| 同文件:4011，24,635ms | renderer “Attaching default app window Isaac Sim 4.5.0” |
| 同文件:4012–4014 | invalid desc、120×0 swapchain失败、graphics environment初始化失败 |
| `console.log:4029`起 | access violation；栈经ContentBrowserWindow._build_ui→ui.Window→Kit startup→SimulationApp→AppLauncher |

C1 `kit_20261116_192357.log:3426` 在3,285ms记录1440×900应用窗口，:4065在4,772ms挂接默认应用窗口，无swapchain错误；AB `kit_20261114_221750.log:3354` 同样记录1440×900。

窗口采样进一步表明：C1 sample46已观察到隐藏120×0窗口 `0x1a1212`；sample57另一个HWND `0xa12a6` 为1440×900，sample71变可见。C2 sample94有隐藏120×0窗口`0x38015a`，sample176另出现`0x100528`，仍120×0；sample223仍未见1440×900。已采样窗口DPI均96、per_monitor_aware，iconic/zoomed均false。因此“存在一个120×0隐藏窗口”本身也会出现在成功启动中，不是充分故障判据。

日志支持问题处于**应用窗口/默认窗口渲染路径**，而非Content Browser请求1000×600被写成120×0。但窗口观察器不采集title/class，也不记录native creation事件或swapchain→HWND绑定；不把相近时间和相同尺寸当成已建立的精确handle关联。原生实现位于已安装DLL；现有Python源码/设置文档不能解释为何原生创建返回异常尺寸。

Content Browser调用很可能触发了尚未成功建立的默认窗口graphics/UI资源使用；这是与事件顺序一致的假设，**不是已证明的native崩溃因果链**。零高度早于它，可排除“该次Content Browser创建首先产生零高度”的叙述，不能据栈认定插件本身Bug。

## 5. 假设、反证与最小缺口

| 假设 | 支持/范围 | 反证或局限 | 最小缺失信息 |
|---|---|---|---|
| 项目把0/120传错给窗口 | 无直接证据 | 公共源码hash、有效argv及pre-App配置一致；SimulationApp明确生成1440×900；没有宽高反序 | 无需凭猜测修改；若后续记录settings变0，再追实际写入者 |
| 运行时settings被改变，或读取/应用窗口尺寸失败 | Cmd正确但appwindow实际120×0 | 创建瞬间settings不可读，无法区分这两种机制 | appwindow创建时消费的width/height/x/y/DPI settings及native返回尺寸 |
| 窗口创建/事件时序、桌面/session状态问题 | 成功与失败的窗口状态发展不同；C2启动明显更慢 | 时长不是因果证据；未保存native创建返回/消息和历史桌面环境 | 同一时钟下创建/尺寸变化、实际默认HWND、session/desktop信息 |
| DPI或最小化 | 理论候选 | CLI同一DPI策略；已观测DPI96且iconic=false；无缩放/最小化的正证据 | 创建线程即时DPI和创建/调整调用证据；窗口DPI不等于远程线程即时DPI |
| UI持久化或Content Browser独有Bug | AV发生在该UI初始化调用 | pre-App配置相同；应用窗口120×0早已出现；C1同扩展成功 | native错误调用栈/默认窗口handle与UI资源调用关联 |
| 显卡驱动 | graphics error发生在D3D12 | 同driver610.60、同GPU0的C1/AB成功；非法尺寸本身已是明显异常 | 先补窗口创建证据；当前无升级/回退驱动依据 |

原生Stage、第三机器人、N50、OBJ Collider、三套Camera、HAPPO更新均未执行，没有证据把故障归到这些对象。它们也没有因此获得Native验证。

## 6. CPU/静态验证与修改决定

命令（只读取日志、执行纯配置函数）：

```powershell
& D:\miniconda3\Scripts\conda.exe run -p C:\isaacenvs\isaac45_harl python -X utf8 -B logs/scan_assignment/20261118_s3_c2_d1_startup_diagnosis/diagnose.py
```

结果 `OFFLINE_COMPARISON_PASS`，6类检查通过：实际Windows参数准备函数重现三组final_kit_args；实际patched_tree及原序列化规则重现三组pre-App SHA；原recovery manifest/token validator一致；Supervisor argv与entry参数一致；正常化Kit参数一致；七个公共启动源码与C1/C2冻结hash及当前字节一致。检查未导入isaacsim/isaaclab/carb/omni/pxr/torch，App=0。摘要 `comparison.json` 约46KB，不复制原始日志/配置库存。

七个源码为 `_windows_runtime_startup.py`、`_cr12_private_user_config.py`、`_cr12_policy_startup_recovery.py`、`_cr12_mobile_startup_diagnostics.py`、`_cr12_mobile_window_observer.py`、`run_cr12_mounted_transfer.py` 和 `app_launcher.py`。此外只读核对SimulationApp默认值/argv生成、Content Browser的1000×600构造与appwindow设置文档；安装DLL历史完整hash未全部记录，不扩大为整个安装环境字节一致。

**未发现满足修复条件的项目源码/配置错误，生产修改为0，SOURCE_FIX不适用。** 不重新指定已经请求的900高度，不加全局尺寸gate，不禁用Content Browser，不切换headless/Vulkan，不重置UI或修改驱动。C1/M2行为、C2坐标/视点/Camera/速度/预算/Pair、C1 Horizon、R1–R3-C全部保留；未重跑25项集成测试或Phase B矩阵。

## 7. 原失败和后续一次最小验证建议

C2原`BOUNDED_ATTEMPT_CLOSED / NOT_RUN`、target exit0xC0000005、supervisor exit1、resource_closeout_pass=false、STOP_UNCONFIRMED、全部所属进程退出的事实均保留。未重写RUNNING的崩溃前result快照。原1/1额度已用；D1授权0次。

建议另行授权 **一次有观察记录的原D3D12构造验证**，不做多模式矩阵：

1. 保持C1已成功的同一解释器/experience/非headless/Camera-enabled、1440×900、DPI=1、x/y=64、deferred viewport合同；新独立输出目录，按原配置转换生成并核对同一pre-App hash。不能用C1运行后已改写的私有文件替代启动前输入。
2. 唯一主要问题：相同已验证请求是否产生1440×900默认应用窗口并返回constructor/app_ready。建议经单独批准后，复用原owned entry/closeout做明确的startup-only停止点（ready后、Stage runner前关闭），不创建第二套SimulationApp包装器；该观察停止点本轮没有实施。
3. 保留原Kit日志、进程所有权、startup_windows、constructor_begin/return/app_ready、正常close/exit原始记录；补充只读的目标环境/session信息及可取得的窗口创建前后有效settings/默认HWND。若原接口仍无法取得创建时信息，明确UNKNOWN，不用事后settings替代。观察不成为新的执行硬门槛。
4. 若仍120×0且创建时settings确为1440×900，优先定位native窗口创建/应用层；若消费settings已变0，定位写入/覆盖来源；若恢复正常，只报告该次构造成功，不宣称根因已修复。两种情况下都不自动追加第二次App。若观察接口未提供上述关键信息，一次重试仍可能无法解决因果问题，应明确承认。
5. 保留当前失败目录，原Supervisor评价独立保留，另记startup专项证据。headless/Vulkan/禁用UI仅作为更后续可审阅选项，当前无据选择，不预先实施。

这个后续建议仍需用户另行授予App额度及startup-only范围。当前 **APP_CONSTRUCTOR_NATIVE_NOT_RETESTED**；三机、三相机、M3N50 D12、完整资源清理、RTX headless和正式训练均未因此得到验证。到此停止，等待独立审阅。
