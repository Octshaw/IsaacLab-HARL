# 扫描投影约1.6倍差异：参数链核查与最小对照

2026-11-13。实际 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843` 当前工作树，保留既有改动。本轮仅已有图像/小记录、源码、官方资料和CPU；无prepare、attempt、App、渲染、physics、生产/正式测试/配置/资产修改或Git写操作。

**结论：声明参数的278px预测是正确的，但原扫描RGBA呈现约448px。已定位到USD/Camera属性模型与扫描product成像映射之间，未定位到唯一内部根因。绝对焦距量级相关的后端限制值得优先检验；不能宣称已发现本机0.5 clamp。推荐一次静态A/B等比例参数对照，不改安装、板布局或用1.61补偿焦距。**

优先看本机离线叠图：`logs/scan_assignment/20261113_cr12_camera_projection_scale_review/projection_comparison.png`。青框是声明参数独立预测；橙线/框是原图颜色边缘；原PNG不变，图上没有反算K的“匹配框”。

路径约定：`S=scripts/environments`；`I=C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim`；`D=logs/scan_assignment/20261113_cr12_camera_projection_scale_review`；`R_new=logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_519d5db0/attempt_01`；`R_old=logs/scan_assignment/20261113_cr12_fixed5s_handoff_gui_e39f2a8f/attempt_01`。

前置事实保留：[最新正式采集](CR12_CENTRAL_CAMERA_CAPTURE_METADATA_FIX_NATIVE_RECHECK_REPORT.md)、[安装接入及原metadata错误](CR12_CENTRAL_CAMERA_MOUNT_INTEGRATION_AND_CAPTURE_CHECK_REPORT.md)、[E/S/Camera坐标语义及旧四图](CR12_TASK_SCANNER_CAMERA_FRAME_SEMANTICS_REVIEW.md)。本问题不推翻旧4/4或最新custody/交付/退役；停止后的active epoch与source清理缺项不在本轮修复。

## 1. 两张原图的可重算差异

以原图尺寸640×480为基准，不使用视频插图。最新t2用metadata内实际板WORLD矩阵、实际mesh bounds及前表面四角；旧t1用已保存实际author矩阵（与固定配置一致）、配置/author的0.60×0.42×0.008m尺寸，不把旧图说成已取得曝光时顶点读回。两者用各自Camera独立getter矩阵，遵守WORLD-style +X前/+Y左/+Z上。

公式：`p_C=R_WC^T(p_W−t_WC)`；`u=cx−fx*y_C/x_C`，`v=cy−fy*z_C/x_C`。板中心距离约1.2m，前表面约1.196m。

| 量 | 最新中央安装t2 | 旧安装t1（目标整板可见） |
|---|---:|---:|
| 属性K fx=fy | 554.2563px | 554.2563px |
| 预测板中心 | (320.005,240.001) | (320.007,239.992) |
| 预测左右范围 | 180.978…459.032px | 约180.98…459.04px |
| 预测宽×高 | 278.054×194.640px | 278.056×194.640px |
| 固定颜色mask范围 | x96…543、y83…337 | x96…543、y84…395 |
| 包含端点计数 | 宽448；高255仅为未遮挡颜色 | 448×312px |
| 可用于比较的倍率 | 横向1.6112；高度不可用 | 横向1.6112、纵向1.6030 |
| 实测边界中心 | 横向319.5；纵向不可判 | (319.5,239.5)，接近主点，半像素约定影响可见 |

已实际打开两图：最新绿白t2下缘被红白邻板挡住；旧蓝白t1目标完整可见，红板在其旁边，不用邻板边缘测蓝板。固定颜色差阈值仅用于定位边缘，没有反复调整阈值拟合倍率。抗锯齿、颜色mask与真实边界、像素中心跨度447 vs含端点448会带来约1–2px差异；旧报告因mask口径可差1px，均不能解释约170px差距。最新mask高度255与完整板高无关，不拿其1.31比值诊断纵向投影。

区分三个层级：

- **A 独立预测**：记录属性K＋真实可用几何得到278px，未看图拟合。
- **B 反算**：若假定全部差异只由有效焦距引起，横向fx约893.0px、等效HFOV约39.43°、USD raw focal约0.50232。旧t1纵向约888.45px；边缘/计数与成像处理仍有不确定性。B不是后端读回，不回写metadata。
- **C 扫描product有效投影读回**：当前历史材料未取得。尚不能把B称为C或用B“证明预测正确”。

新图的板和实际USD Camera view旋转块奇异值均接近1，Camera view约 `[1.000000028,0.999999999,0.999999996]`；没有支持1.6倍非刚性scale的读回。这里额外检查了完整USD view，不只用由四元数构造、天然正交的C矩阵。旧板actual author矩阵与配置一致，源mesh直接按米生成；没有重复mm→m或板尺寸扩大证据。

中心/前面距离差仅4mm、约0.33%，不够解释61%。新图native/图形缓存29.541668207s，RGBA rendering_time29.550001541s，相差0.008333334s；source_frame3570对应通知时钟119s，是另一时间域。若单靠距离解释，需要从1.196m降至约0.742m，即一个物理步前移约0.454m、约54.44m/s；缓存dq最大约0.00202rad/s、已成立的真实保持与多张旧图不支持此解释。不能据此补称曝光位姿精确已测，也不声称排除了所有后端时序/投影缓存问题。

## 2. 意图→写入→读回→渲染→像素

| 层 | 数值、单位与来源 | 转换/独立性及限制 |
|---|---|---|
| 意图 | `S/_cr12_camera_mount.py::VirtualCameraConfig`：640×480、HFOV60°、水平filmback0.036m；f=0.0311769145m，垂直filmback0.027m，VFOV≈46.82645°，主点(320,240) | `f=h/(2tan(HFOV/2))`；期望fx=fy≈554.256。不是厂商或实物标定 |
| USD author | `create_camera_only`约:200：metersPerUnit必须1，`projection=perspective`；raw f≈0.31176915、h=0.36、v=0.27 | focal/filmback乘10，因为raw单位是十分之一Stage长度。此Stage下1 raw=0.1m，不是1mm。clip0.01…10以Stage单位写入；fStop=0 |
| 外参/几何 | `_author_transform`一次写入固定T_EC及WORLD→USD轴转换；`_cr12_demo_surfaces.author`固定米制点和WORLD矩阵 | 原安装/目标保持，无运行中缩放；新图另有Stage实际bounds/四角 |
| product创建 | `_cr12_camera_capture.py::prepare`→`rep.create.render_product`，命名、force_new；Replicator `viewport_manager.HydraTexture`→`create_hydra_texture(name,640,480,...,camera_path,'rtx',...)` | 真正扫描product独立于 `/OmniverseKit_Persp`；不是Viewport截图路径 |
| Camera对象/initialize | `Camera(... frequency=-1,resolution=(640,480),render_product_path=owned)`；`initialize_off`→Camera.initialize | 已安装Camera在initialize时set_resolution及绑定camera关系，attach rgb和ReferenceTime；没有第二product。Camera构造会创建部分空投影属性，不在此路径重设f/filmback |
| setter联动 | 本机Camera :1070起：f getter÷10、setter×10；horizontal setter联动vertical；vertical setter联动horizontal | 正式路径未调用这些optics setter。**get_vertical_aperture由horizontal×H/W推得，不是独立读vertical**；此处raw v读回也为0.27000001且比例正确 |
| 属性读回 | `_cr12_camera_mount.read_optics`与Camera :1453：raw实际Get f=0.31176915765、h=0.36000001431、v=0.27000001073、fStop0；API f=0.03117691576m、h=0.03600000143m | `.Get()`为composed属性读回；K由这些属性计算且float32，不是renderer有效投影。source author值与composed值一致，但未保存完整property stack；projection type API为pinhole |
| 隐含主点/畸变 | create_camera_only未显式写apertureOffset，USD schema默认0；Camera K固定W/2,H/2，不读取offset | 实际composed offset未记录，不能断言已独立测得0。pinhole、无主动畸变写入；本机4.5空fisheye属性不等于新5/6.x OmniLensDistortion schema |
| 实际渲染/映射 | 本机Hydra RTX、D3D12；product属性分辨率与RGBA尺寸640×480一致；filmback比例4:3同product | 不能由尺寸相等证明内部无crop/overscan、pixel aspect或有效覆盖。真正有效film fit/window/pixel aspect未记录。纯4:3比例匹配本身不能制造1.6倍，但未观测后端状态仍保留 |
| RGBA→PNG | Camera回调先读同product rgb annotator，正式PostUpdateCamera按product/ReferenceTime frame复制；正式custody和`_save_delivery`原样保存 | 继承上轮逐像素/哈希一致证据，无resize/crop；排除保存或视频插图造成这项尺度差异。不重复文件完整性审计 |

API输入按Stage长度单位，当前Stage=1m所以等于米。fStop是无量纲镜头光圈/DOF参数，与horizontal/vertical filmback不同；本次实际fStop=0，关闭DOF。焦距和filmback同时除错同一单位会在比值中抵消，但其绝对量级仍可能影响后端实现，不能仅因K相等便证明渲染等价。

启动私有配置存在GUI `primCreation.typedDefaults.camera.focalLength=18.147562`，这是菜单创建默认；正式路径直接UsdGeom.Camera.Define并写入f=0.311769，接收前composed读回仍为0.311769，没有证据支持该GUI默认覆盖扫描相机。旁观灯光/初始机位代码未设置扫描optics。未发现生产后续set_focal/aperture或重建product；这不是对全部Kit内部设置“肯定无覆盖”的保证。

## 3. 焦距限幅线索的证据等级

本次console记录实际Kit `106.5.0+release.162521.d02c707b.gl`、Kernel `180.6+release.7436.c5558fdf.gl`，Camera `0.2.9`、Replicator `1.11.35`、SyntheticData `0.6.10`、Hydra RTX `1.0.0`（包build d02c707b），D3D12。安装VERSION为 `4.5.0-rc.36+release.19112.f59b3005.gl`，未用“Isaac 4.5”猜精确Kit版本。

- 官方[Kit109.0发布说明](https://docs.omniverse.nvidia.com/dev-guide/latest/release-notes/109_0.html) Rendering/Fixed记录OMPE-68242：RTX焦距限幅过于激进，与OpenCV针孔模型不一致。
- [Kit107.3.5发布说明](https://docs.omniverse.nvidia.com/dev-guide/latest/release-notes/107_3_5.html)直接打开403；官方域名检索返回的正文也包含该Rendering/Fixed项。区分检索正文与成功打开网页。
- 用户给定[Isaac4.5 Camera页](https://docs.isaacsim.omniverse.nvidia.com/4.5.0/sensors/isaacsim_sensors_camera.html)404；以本机Camera0.2.9源码核对，不用当前6.x页面替代4.5行为。[OpenUSD Camera参考](https://openusd.org/release/api/class_usd_geom_camera.html)支持focal/filmback十分之一场景单位、offset同filmback单位、clip场景单位和fStop=0关闭DOF；与本机wrapper一致。

**直接证实**：问题曾被官方修复；本机具体版本和raw小量级；本机可读Camera wrapper只有×10/÷10及比例计算，相关调用路径未找到焦距clamp。**支持但未唯一确定**：raw约0.312的绝对量级相关后端限制，可在属性不变时产生更窄FOV，与本图症状及官方线索一致。**未证明**：该fix是否回移到本机build、本机是否执行同一缺陷、内部限幅常量是否0.5。

RTX包可见bin/config/license，没有该内部投影实现源码；SyntheticData `SdRenderProductCamera`和Replicator `CameraParams`也是C++节点，仅有接口文档。没有反编译或修改二进制。图像反算raw约0.502仅是“其余正确且差异全归焦距”的等效值；不是官方给出的0.5，也不是读到了内部常量。

## 4. 原因收敛与保留项

| 解释 | 本次判断 |
|---|---|
| 保存PNG/视频缩放 | 保存链逐像素一致；原图测量，不是原因 |
| E/S混用、中央安装才引入 | 继承已核清frame；旧安装也同倍差异，不支持此归因 |
| 米/mm、板尺寸/前面距离、读回scale | 参数链一致；最新实际几何、完整USD view无1.6 scale；4mm只约0.33%。这些可见环节不解释差异 |
| 物理缓存相差一tick | 需要约0.454m/54m·s⁻¹的变化，实际保持dq不支持；仍不把缓存称精确曝光 |
| focal绝对量级clamp/单位转换后端行为 | 优先假设，官方同类缺陷＋症状支持；具体实现未知 |
| 对称crop/zoom或其他product映射 | 仍可能：约397×298的有效窗口再映射640×480在数学上也可产生约1.61倍；这是等效反算，不是查到真实窗口 |
| 通用aspect conform | h/v和W/H同为4:3，普通比例适配不足以解释；实际window/pixel aspect未存，不能全面排除 |

推荐不直接修改生产。先做下面唯一一组不改变声明K的对照，避免把反算参数写回造成表面一致。

## 5. 待授权的最小A/B原生成像对照

**建议额度：一个新的静态App、A/B各一个独立Camera/product、各保存一张通过现有fresh-frame校验的RGBA；不执行MRTA、不移动机器人、不签发Complete。** 本轮仅CPU候选和方案，未创建App。

| Case | USD raw focal | horizontalAperture | verticalAperture | 理论fx/fy / FOV |
|---|---:|---:|---:|---|
| A | 0.31176915765 | 0.36000001431 | 0.27000001073 | 554.256258px，60°×46.82645° |
| B | 31.17691576481 | 36.00000143051 | 27.00000107288 | 与A相同 |

选择×100是把raw移至安装CameraParams示例f=24、filmback≈20.95×15.29及USD默认f=50所用的常见数值量级，不依据实测1.61，也不声称100是最小必要因子或已避开某已知阈值。Stage仍为1m，B这些值对应物理Stage长度3.11769/3.60000/2.70000m；**不是改成真实31mm镜头**。在当前pinhole、fStop0条件下比例模型不变，不保证真实镜头、DOF、曝光等光学效果普遍等价；若实际存在未记录畸变/DOF条件，先如实记录该限制，不静默改掉它们。

CPU用实际raw值等比例运算证明理想A/B的K最大差0、最新t2四角投影最大差0；另在`float32_authoring_check.json`模拟USD float32存储，保留实际舍入后的微小差异，不宣称落盘浮点逐位相同。与旧记录float32 K约2.8e-5px的舍入差也保存，不用于凑图。offset若composed值非0，必须随filmback同比例改变以保留归一化主点；当前原author没有写offset，schema默认0，候选不把未读回值冒称实测。

### 最小实现位置和执行方式（未实施）

1. 独立诊断probe放本诊断目录，不修改MRTA循环或正式默认。静态Stage复用原四板 `S/_cr12_demo_surfaces.author` 的尺寸/图案/固定WORLD矩阵，Camera固定在最新实际C。省略动态机器人/physics控制，保留已用照明和材质条件；相机/板全程固定，不移动到正对位置来改解释。
2. 复用 `create_camera_only`，为A/B各设独立父Xform；父矩阵取 `C_actual * inverse(T_EC)`，原T_EC与轴转换继续乘一次。A用原config；B在**probe内、product创建/initialize之前**将上表f/h/v三项raw一起按候选写入（避免两个filmback setter的自动联动改变预定值），同步处理任何非零offset。不改正式config、helper或旧metadata。首次author和最终设置后分别保存authored/composed属性、层来源、offset、projection类型、完整含scale WORLD矩阵、板四角；在probe记录中明确B的实际参数，不冒称仍是A的物理焦距。
3. 每Case复用 `OwnedCameraCapture.prepare` 的force_new命名product、`initialize_off`、`begin_capture`/`poll_snapshot`、同product ReferenceTime和`validate_frame`，采用现有非MRTA单请求模式。各自唯一Camera/product/请求ID，在首次ON前固定全部参数；A收帧OFF后再B，不在同一个已积累product中改参数。使用一个App更新所有渲染，不另开推进循环。boundary只记录真实静态渲染/应用时钟，不伪造机器人到位、Claim、receipt或退役。
4. 同product附加本机现成 `rep.AnnotatorRegistry.get_annotator('CameraParams')`，已有注册名有效；源是 `PostProcessRenderProductCamera`→`omni.syntheticdata.SdRenderProductCamera`，输入包括renderResults。可读回cameraProjection、cameraViewTransform、focal、aperture/offset、model、near/far、metersPerSceneUnit、renderProductResolution。保存与RGBA的product、ReferenceTime/source frame、查询时机及不可确认的同步误差；静态几何消除运动时刻混淆。矩阵用该接口约定投影四角并与图像比，**不能先命名为已证实的最终光线投影**。接口空/不支持时保存缺口，不无限等待或为此新增App。
5. 保存一张独立新fresh图后走原request_off/quiet/释放；原始PNG不缩放。按现有OFF所需30个quiet机会安排，建议每Case最多120次自然App更新作为本次诊断工作额度；两Case结束关闭App，无自动参数搜索/补跑。粗估2–5分钟（上轮App初始化约12秒、业务更新约0.5秒/次仅作参考；静态负载未实测）。额度不足或首错时交付已得数据，不改变机器人阈值。此预算待用户授权，不是新增正式运行硬门。

每Case仅保留参数/几何/版本小JSON、PNG、product/frame记录、CameraParams返回及关闭记录；不需要全任务raw/录像平台。静态省略机器人可能改变遮挡、照明、渲染状态，所以**A能否复现约448px本身是解释适用性的检查**：若A不复现，仍交付A/B，不能直接用缩减场景宣判旧运行根因，更不自动加完整四任务App。这不是原MRTA运行的新准入条件。

### 预先声明的判别

| 结果 | 支持什么；不支持什么 |
|---|---|
| A约448，B约278，声明K相同 | 支持绝对量级相关后端限制/转换；不是固定外部crop单独造成，也不唯一证明某个RTX内部clamp函数 |
| A/B都约448 | 此次表示尺度变化未消除差异；优先看product投影/有效窗口/像素映射，不继续扫描因子 |
| A/B都约278，A未复现 | 静态条件与旧运行有关键差别；不能据此判定原参数已正确或旧图错误 |
| CameraParams能预测图像但属性K不能 | 缩小到暴露的product相机状态与USD属性模型差异 |
| CameraParams仍预测278而图像448 | 该节点不暴露导致差异的有效阶段，或其矩阵到buffer映射未正确解释；不把它当最终真值强行修参数 |
| 两Case有其他异常/缺帧 | 保留实际身份/错误与图像；不改采样标准或自动再跑 |

若A/B支持B表示兼容，后续最小修复候选才是 `_cr12_camera_mount.py` 的**显式参数表示选择**与相应read_optics/record单位说明，保持期望K及目标几何；需回归author→composed→CameraParams→PNG预测，并检查fStop/offset/clip和旧默认兼容。不能现在就把B称为正式修复，也不能只改metadata到893px来掩盖差异。

## 6. 交付与停止

独立文件：`D/review_projection.py`、`projection_review.json`、`ab_candidates.json`、`additional_geometry_checks.json`、`evidence_sources.json`，新旧单图及`projection_comparison.png`。CPU脚本只读两张原PNG、两份metadata和已有小结果；实际执行成功。补充几何JSON检查完整USD view的scale。未读取历史大raw、未复验Phase B、未修改旧图片/结论。

本机API定位：`I/exts/isaacsim.sensors.camera/isaacsim/sensors/camera/camera.py:166,372,483,1070,1118,1145,1178,1453`；`I/exts/isaacsim.core.utils/isaacsim/core/utils/render_product.py:81,119`；`I/extscache/omni.replicator.core-1.11.35+106.5.0.wx64.r.cp310/.../scripts/annotators_default.py:1272`；该扩展`ogn/docs/OgnCameraParams.rst`；`omni.syntheticdata-0.6.10+d02c707b.wx64.r.cp310/ogn/docs/OgnSdRenderProductCamera.rst`。完整前缀及官方资料访问状态保存在`evidence_sources.json`。

本轮停在原因范围、可复算叠图与一组具体待审对照。没有生产修复、无原生运行授权消费；不处理遮挡布局、安装、停止链、FD、H2/H3或实物标定。
