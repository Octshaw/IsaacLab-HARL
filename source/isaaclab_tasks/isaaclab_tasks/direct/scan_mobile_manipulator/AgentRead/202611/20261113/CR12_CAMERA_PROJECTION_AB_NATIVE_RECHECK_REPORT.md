# CR12扫描相机静态A/B原生复测：参数绝对量级影响投影

2026-11-13，实际 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843` 当前工作树。保留全部既有改动和[上次失败报告](CR12_CAMERA_PROJECTION_AB_NATIVE_TEST_REPORT.md)，无Git写操作。本轮按[已接受方案§5](CR12_CAMERA_PROJECTION_SCALE_CAUSE_AND_MINIMAL_TEST_PLAN.md)创建**一个App**，A/B各取得一张独立fresh RGBA和对应CameraParams，分别OFF确认/释放后退出。未修改正式相机参数，未运行MRTA或机器人运动。

**结果：A宽447px，B宽280px，声明模型均约278.05px；扫描product暴露的投影分别预测445.93px、278.05px。A复现历史约448px的尺度，B接近声明针孔投影。支持绝对focal/filmback量级影响本机实际投影，且差异已在CameraParams矩阵中暴露。不是只靠图像反算K；仍未唯一确认RTX内部函数或通用clamp规则。**

`D=logs/scan_assignment/20261113_cr12_camera_projection_ab_native_recheck_2217`，相对仓库根；这些是本机产物。

优先打开：
- 对照图：`D/ab_projection_comparison.png`。
- 原图：`D/case_A/camera_rgba.png`、`D/case_B/camera_rgba.png`。
- 小结果：`D/ab_results.json`；原始同请求元数据和参数：各组 `camera_state.json`。

## 1. 实际实现与运行前检查

新目录中的 `repro/probe.py` 与上轮已修复版本**逐字节一致**，SHA256 `140ea678d9529d9859abea71d2bacfc700689ebe17d5693d46e049b87ba56c2d`。没有复制原失败版，没有写回旧目录。重新执行当前副本的CPU几何检查，并复用 `check_probe_fix.py` 的最小签名/错误处理检查，调整其绑定对象为当前副本；没有使用旧PASS替代当前检查。

两项CPU记录通过：正式安装组合、四板配置/t2实际历史几何关系、A/B理论K/FOV和float32角点差（最大约7.1195e-6px）、非零offset同比例不变、独立身份、当前哈希；显式 `Usd.TimeCode.Default()`，可选来源异常记录UNAVAILABLE，必要Camera/product/fresh-frame异常仍如实失败。没有原生模块导入作为CPU检查。**本次原生A/B的五项property stack均实际READ，前次首错已跨过。**

保持640×480、metersPerUnit=1、perspective/pinhole、fStop=0、near/far约0.01/10m；Camera实际WORLD矩阵和四板WORLD矩阵/尺寸/材质/图案固定。仍由正式 `create_camera_only` 与 `_cr12_demo_surfaces.author` 创建，A/B各自新的Camera和product，所有光学参数在各自product创建前固定。实际offset均为0，仍执行同比例处理，未强制清零。

原Dome Light（强度2000、颜色.8/.8/.8）和Camera Light均保持；本次Camera Light读回为camera/useViewLightingMode=true。私有配置来自既有不可变启动基线，新目录可写副本独立，未写用户全局配置。没有机器人/carrier/ground物理或MRTA链。相对于旧动态场景，这些背景/遮挡差异保留；A成功复现同量级现象支持此缩减场景的解释适用性，但不代表两场景逐像素等同。

## 2. 原图、独立预测及实测

已实际打开两张原始PNG及对照图：均可见绿白横纹t2，红白t0遮挡其下缘。**只用t2可辨左右边缘测宽，不使用残缺颜色高度作整板高度。** PNG均为640×480 RGBA，解码字节SHA与采集callback保存的RGBA SHA一致，未裁切、调色、缩放或替换原图。对照图为原始像素1:1拼放后离线叠加；青色为声明K，紫色为CameraParams预测，橙色虚线为实际绿边。B两种预测重合，因此青框可能被紫框覆盖。

| 项目 | A 原量级 | B 三项×100 |
|---|---:|---:|
| 实际composed raw focal | 0.311769157648 | 31.176916122437 |
| 实际raw horizontal / vertical aperture | 0.360000014305 / 0.270000010729 | 36.0 / 27.000001907349 |
| 声明K fx / fy | 554.256258 / 554.256258 | 554.256287 / 554.256247 |
| 声明K预测板宽 | 278.054224px | 278.054238px |
| CameraParams矩阵预测板宽 | 445.929622px | 278.054227px |
| 实际绿边x范围（含端点） | 97…543 | 180…459 |
| 实际宽度 | **447px** | **280px** |
| 实际/声明预测 | 1.607600 | 1.006998 |
| 像素中心跨度（不含端点计数补1） | 446px | 279px |

沿用固定颜色mask `G>R+25 且 G>B+10`，未为了获得278px调mask。边缘抗锯齿/重建、颜色阈值与“像素中心跨度”和“含端点计数”带来约±2px测量不确定性；本次不是用该误差作运行门。A较历史448px小1px，B实测280px较理论278.05px大约1.95px，均保留原测量，不强写成448/278。相对CameraParams连续边界，A两边偏差约−0.043/+0.027px；B约−0.978/−0.032px，说明边缘对应合理。A/B实际宽度差167px，远大于上述边缘差异。

## 3. CameraParams如何解释差异

每组通过本机 `rep.AnnotatorRegistry.get_annotator('CameraParams')` 附着**该组扫描product**。查询位于OwnedCameraCapture的post-Camera callback、RGBA发布之前；同回调ReferenceTime与RGBA rendering_frame、NEW_FRAME source一致。不是旁观Viewport的投影。原返回的focal/aperture、offset、model、near/far、scene unit、resolution及矩阵均在 `camera_state.json.snapshot_metadata.received_context`，未用PNG反算值替代。

| product返回量 | A | B |
|---|---:|---:|
| cameraFocalLength | 0.311769157648 | 31.176916122437 |
| cameraAperture | 与各自USD composed相同 | 与各自USD composed相同 |
| projection P00 / P11 | 2.77777760991 / 3.70370347988 | 1.73205090634 / 2.30940120845 |
| 由矩阵得到fx/fy（px） | 888.888835 / 888.888835 | 554.256290 / 554.256290 |
| 矩阵等效raw focal（横/纵） | 约0.499999990 / 0.499999990 | 约31.176916314 / 31.176918517 |

两组均返回pinhole、offset(0,0)、fStop0、near/far(.01,10)、metersPerSceneUnit1、resolution(640,480)。**A的标量focal仍约.31177，但矩阵的焦距效应约为.5；B的矩阵与其声明比例一致。** “等效raw focal”来自独立矩阵与filmback（`P00*h/2`、`P11*v/2`），不是图像反算，也不是读取到了内部clamp常量。

矩阵解释没有靠试不同转置去匹配图片：本机OGN文档将cameraViewTransform称为view matrix，Replicator注册说明却写camera-to-world；其平移示例又呈现逆变换。为避免误用文案，实际验证返回V等于**author的USD Camera WORLD矩阵之逆的转置**，最大元素误差约2.595e-7。按Gf行向量约定：

```text
clip = p_world_h @ V @ P
ndc = clip.xyz / clip.w
u = (ndc.x + 1) * 320
v = (1 - ndc.y) * 240
```

此V/P直接投影固定板四角得到上表结果。A/B的author WORLD矩阵逐项相同，返回V也逐项相同；差异在P。声明预测另用WORLD-style +X前、+Y左、+Z上及属性K计算，与product路径独立。

因此本次支持预设的“情况1＋情况4”：**绝对数值量级影响本机静态成像；差异已收敛到声明标量参数与product暴露的投影状态之间。** 不能继续说“尚无任何有效投影读回”，也不能把CameraParams所有字段一概视为最终光线真值：本次只证实其矩阵预测与所测t2边缘相符，不证明所有视点、畸变/景深条件或全部像素的内部过程已解释。

与焦距限幅假设相容，但只有两个固定量级、一次顺序A/B，没有读取RTX内部实现，无法唯一确认函数位置、限幅规则、阈值范围或所有版本适用性。没有进行更多倍率搜索。

## 4. 身份、关闭、退出分别记录

| 项目 | A | B |
|---|---|---|
| Camera prim | /World/Probe_A/SingleViewCamera | /World/Probe_B/SingleViewCamera |
| product | /Render/OmniverseKit/HydraTextures/CR12_AB_A | /Render/OmniverseKit/HydraTextures/CR12_AB_B |
| capture_id后缀 | `_recheck_2217_A` | `_recheck_2217_B` |
| source/rendering/ReferenceTime numerator | 207 / 207 / 207 | 238 / 238 / 238 |
| ReferenceTime denominator / 通知source时间 | 30 / 6.9s | 30 / 7.933333s |
| rendering_time / timeline | 0 / 0 | 0 / 0 |
| ON / fresh RGBA | 1 / 1 | 1 / 1 |
| 显式App更新 | 1次采集＋30次OFF观察 | 1次采集＋30次OFF观察 |
| OFF | confirmed=true，quiet=30，updates_enabled=false，无in-flight | 同左 |
| CameraParams detach / owned release | true / complete=true、errors=[] | 同左 |
| case错误 | [] | [] |

静态timeline保持停止；source通知时间不是物理仿真时间。metadata中boundary.app_update=0表示进入第一次显式update前的计数，回调在其中发生，update返回后记为1。没有虚构机器人到位或任务生命周期事件。各组仅一个已接受RGBA，没有改参数后再拍。

App构造返回一次，目标PID36400；外层22:16:28.526开始、22:16:50.912结束，约22.39秒。App close发起后未观察到Python返回，after-close JSON不存在；默认fast shutdown与此相容，但不补写返回证据。外层退出码0、只读PID/本次命令行查询为空、未强杀。**采集成功来自真实RGBA/身份/OFF/释放证据，不来自退出0；进程退出也不冒充close回调返回。**

保留原日志warnings：Camera初始化时xformOp提示、DLSS低输入分辨率提示、A释放时removePath、App关闭时Hydra接口已释放等。没有静默改设置压掉它们。实际V与author相符，原始RGBA/product身份校验及OFF/释放无错误；这些warning不改写成采集失败，也不被删掉。DLSS/边缘重建可能影响1–2px边界，不能独立解释已出现在product矩阵中的约1.6倍变化。

## 5. 最小后续建议与边界

已经定位到一个可审阅的仓库侧兼容处理位置：`S/_cr12_camera_mount.py::create_camera_only` 的USD参数author表示，配套 `VirtualCameraConfig.record/read_optics` 的单位和表示元数据。建议后续显式选用本次验证的**focal、横/纵filmback及任何offset同比例×100表示**，保留目标针孔K/FOV、位姿、clip和fStop，不用1.61补偿、不把metadata改成893px来掩盖差异。

这仍是**待用户/GPT决定的正式接入建议**，本轮未实施。B的raw值在metersPerUnit=1下不代表真实31mm镜头；必须区分物理/名义内参意图与后端兼容表示，不能声称实物标定正确，也不泛化到景深/畸变。若获授权，最小验证应针对author→composed→同product投影/真实PNG及单位记录，不默认完整四任务或额外通用资格流程。旧默认如何保留、哪个显式观察选择启用，由后续任务决定。

本轮额度与采集分析均完成，停止。不自动正式修复、第三组、第二App或MRTA。

## 6. 实际命令与证据导航

工作目录 `E:\Project\IsaacLab_HARL`。运行前确认解释器 `C:\isaacenvs\isaac45_harl\python.exe`。实际命令如下，仅为历史记录，不在已用目录重跑：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -X utf8 logs/scan_assignment/20261113_cr12_camera_projection_ab_native_recheck_2217/repro/probe.py cpu
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -X utf8 logs/scan_assignment/20261113_cr12_camera_projection_ab_native_recheck_2217/repro/check_probe_fix.py
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B logs/scan_assignment/20261113_cr12_camera_projection_ab_native_recheck_2217/repro/probe.py native
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -X utf8 logs/scan_assignment/20261113_cr12_camera_projection_ab_native_recheck_2217/repro/analyze_ab.py
```

native stdout/stderr分别保存D/stdout.log、stderr.log，退出记录在process_exit.json；实际D3D12由stdout和App设置确认。正式源码/场景配置绑定哈希运行前后相同。只新增D诊断产物、本文及必要导航，没有业务/正式配置/资产/安装包修改；未扫描历史大raw。

| 证据 | 位置 | 支持与限制 |
|---|---|---|
| 当前CPU/原样修复版 | D/repro/probe.py、check_probe_fix.py；cpu_check.json、interface_cpu_check.json | 当前字节检查；前次可选API问题本次原生READ |
| 冻结参数/几何 | D/experiment_config.json；static_stage.usda | 原靶板与相机author；未改场景或安装 |
| 两张原图及请求 | D/case_A、case_B下camera_rgba.png、camera_state.json | 真RGBA、同product CameraParams、frame、OFF/释放 |
| 独立分析 | D/repro/analyze_ab.py；ab_results.json | 声明/矩阵/像素三路比较，不拟合K |
| 对照图/mask | D/ab_projection_comparison.png；各组projection_overlay.png、t2_measurement_mask.png | 原像素离线叠加；高度遮挡不可作整板比较 |
| 运行与退出 | D/events.jsonl、native_result_before_app_close.json、stdout.log、stderr.log、process_exit.json、process_check.json | 请求成功与App关闭/退出分开，保留warnings |
| 本机矩阵接口 | Isaac安装extscache/omni.replicator.core-1.11.35+106.5.0.wx64.r.cp310/ogn/docs/OgnCameraParams.rst；scripts/annotators_default.py:1272–1362 | view说明与示例歧义通过实际逆变换核对，不照字段名猜矩阵 |

旧失败报告、PNG和全部历史正文保持。没有把本次静态成像结果扩展为完整MRTA、实物光学或机器人执行结论。
