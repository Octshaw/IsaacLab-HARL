# CR12 中央相机名义安装候选：模型定位与人工确认图

> 同日补充：用户随后提供 `assets/rokeaCR12/CR12.STEP`。已完成只读AP214实体/单位及中央几何补核，详见§6。下文“STEP未定位”保留为首版形成时的事实，当前不再适用。候选中心、F/U及未启用状态未变。


2026-11-13。**候选待用户确认、未启用。** 本轮只读模型/源码，进行了CPU网格提取和静态绘图；没有修改正式外参、配置、控制器、内参、靶面或资产，没有prepare、新attempt、App、physics、Camera或Git写操作。原4/4与[前轮坐标语义核查](CR12_TASK_SCANNER_CAMERA_FRAME_SEMANTICS_REVIEW.md)保持。

## 1. 先看图、确认一点和两个方向

![中央相机候选：正面整体、中央放大、侧面剖示](../../../../../../../../logs/scan_assignment/20261113_cr12_central_camera_mount_candidate/central_camera_mount_comparison.png)

蓝点是**两侧大圆形区域之间，中央圆角方形四开口单元前框的几何中心**；F从该正面向外，U按用户图3/4正立向上。橙色是当前虚拟Camera位置/方向。请确认：**这个中央单元及蓝点是否对应你指定的中央相机；F朝外、U朝上是否正确？**

模型的蓝点落在四开口之间的实体连接面，不在某个单独圆孔里。按“中央相机的中心”提出的是整个中央单元的名义参考点；如果用户其实指定四孔之一，只需在这张放大图指认该孔，不需要修改CAD。没有猜测四孔各自用途，也没有把它们平均作为独立识别方法。

## 2. 识别依据和本轮未取得的STEP链

用户图1仅用于识别底部机械连接区域；图2核对折弯支架和球笼前后关系；图3/4明确中央区域；图5仅支持“中央是相机、朝前观察”的部件辨认，不用于尺寸、型号或两侧蓝光单元功能推断。

当前真实 `scanner_sys_scanner_visual.obj` 从−Y方向看，能与图3/4对应：下方立柱/安装圆盘、环形支承、周向球形部件、水平面板两侧大圆区以及中间四开口小单元，空间关系一致。从+X看支架折弯及该小单元位于前端，亦与图2一致。不是用红框像素反推3D，也不是生成式示意图。

仓库资产、已有附件目录及直接相关模型记录的定向查找**本次未定位到整体STEP或其导出变换记录**；已向用户询问可用路径，但未以此阻止当前网格候选交付。不能声称已经取得STEP子装配名称、圆柱解析面或STEP全局→OBJ的精确变换。本轮使用的是现有生产资产真实网格，**不是重新导入STEP**。

可复查来源（仓库根 `E:/Project/IsaacLab_HARL`）：

- `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/model/scanner_sys_scanner_visual.obj`，SHA256 `284e925e0fb874bc98104b9f439c44bccb0e2850fe3dba7380b54d91dc5e9db5`；164171个顶点、57532个三角形。文件头为CloudCompare v2.11.1、2024/10/9导出；这不能自行证明更早的STEP导出坐标。
- 候选位于OBJ组 **`scanner_sys_scanner_P1`**；本地三角形顺序零基索引 **18、19** 是中央前框横向连接面。其X范围约±6.15mm、Z范围244.650024…246.349976mm，Y均为−296.35580444mm；两三角面的共同外法向为 `(0,−1,0)`。取这个对称连接面的几何中点得到候选，不用整个球笼AABB。
- JSON保存了两个三角形的完整顶点、OBJ行号及原始face引用，可按上述哈希定位；P1是导出组名，不把它伪称为CAD中已命名的Camera零件。

### OBJ、visual、E/S与机械基准

原 `rokea_cr12_7DOF.urdf` 的scanner visual origin为单位变换，OBJ scale为0.001；`joint_tool`为零位姿，`joint_scanner`为零平移、Rz135°。派生 `derived/fixed_lift0_v1/cr12_fixed_lift0.urdf` 将其合并到link_6，保留同一OBJ，visual origin为Rz135°、scale仍0.001。故当前OBJ数值按一次0.001换为S米制，再乘 `T_ES` 到E；不能重复旋转或重复缩放。`_cr12_asset_math.py` 的固定组派生逻辑和前轮Camera helper与此相符。

STEP是否曾烘焙全局装配变换本次未知；本候选没有使用任何STEP全局数值。可确认的是**现有OBJ→URDF的local链**。名义USD安装仍沿用前轮已核清的相机轴转换，不在本轮读Stage或新造坐标原点。

图中机械基准M来自支架底部圆面边缘的22个实际网格点拟合：S中中心约 `(0.0011,−0.0103,−0.00004)mm`，半径37.005mm，最大径向残差0.0985mm。M距离E/S原点约0.0104mm，说明**该模型中**安装圆面中心与E/S近重合；并非预先假定法兰中心就是E。拟合残差和细小偏移只反映网格近似，不能代表实物安装精度。图用紫菱形M和绿十字E/S分别标记，尺度下近乎重合。

## 3. 推荐候选与旧安装的几何差异

统一 `T_AB` 为B在A中的位姿，列向量 `p_A=T_AB p_B`。下表为名义模型数值，显示到0.001mm便于复算，**不是实物精度声明**。C使用程序WORLD-style：+X前、+Z上、+Y左。

| 项目 | 候选 | 当前虚拟安装 |
|---|---|---|
| 中心S / mm | `(0, −296.356, 245.500)` | `(168.922, −129.429, 192.404)` |
| 中心E / mm | `(209.555, 209.555, 245.500)` | `(−27.925, 210.966, 192.404)` |
| F在S | `(0,−1,0)`，中央前框朝外法向 | `(1,0,0)`，旧AABB构造选定方向 |
| U在S | `(0,0,1)`，按图正立的候选 | `(0,0,1)` |
| F在E | `(√½,√½,0)` | `(−√½,√½,0)` |
| U在E | `(0,0,1)` | `(0,0,1)` |

候选−旧中心：S中 `(-168.922,-166.927,+53.096)mm`；E中 `(+237.481,-1.411,+53.096)mm`；三维距离 **243.348mm**。姿态相差 **90°**，相对S从旧单位旋转变为Rz(−90°)。不是因为旧旋转为单位阵就沿用它。

完整矩阵保存在候选JSON。简明表达（平移单位m）：

```text
T_ES = [ Rz(135°), 0 ]
T_SC_candidate = [ Rz(-90°), (0, -0.29635580444, 0.2455) ]
T_EC_candidate = T_ES T_SC_candidate
              = [ Rz(45°), (0.209555198964, 0.209555198964, 0.2455) ]

T_SC_old = [ I, (0.168921722410, -0.129429244995, 0.192403900145) ]
T_EC_old = [ Rz(135°), (-0.027925398586, 0.210965992226, 0.192403900145) ]
```

U是依照用户正面模型摆放的**待确认roll**，不是已标定传感器图像上方，也不是任意机器人姿态下的WORLD重力上方。候选在S中左方向为 `U×F=(1,0,0)`，右手旋转正交、det=1，E/S往返数值一致。若以后接入USD，应仍右乘现有WORLD-style→USD轴矩阵；这里的候选没有提前混入USD转换。

## 4. 表面深度和未确认事项

本轮以中央单元的**可见前框几何中心**作名义视觉点，不声称找到内部光学投影中心。沿其X/Z中心，从前方朝装配的+Y射线，首个相交面正是三角形18/19、Y=−296.35580444mm，随后还有Y≈−291.856与−286.256mm的网格层。这证明蓝点在模型前框实体表面，而非凭外观猜一个空中点。

没有额外前移20mm，没有隐藏正式几何、改裁剪面或碰撞。该点置于不透明模型表面可能带来渲染遮挡/自交问题；本轮只报告这一事实，未运行Camera、未判定黑图，也不自动把它变成安装确认前置。确认名义点之后，是否需要将该区域按光学窗口表达，是另一项待审决定。

只需用户确认：**中央单元前框中心是否就是希望使用的名义相机点，以及图中F/U是否正确**。如果用户希望选择一个具体开口或不同深度，可在放大图上说明；不要求先做手眼标定或重建CAD。STEP未定位、内部光心/真实roll未知仍按事实保留，不以照片猜内部结构。

## 5. 产物与CPU核对

独立目录 `D=logs/scan_assignment/20261113_cr12_central_camera_mount_candidate/`，全部未接入正式configs：

| 文件 | 内容/边界 |
|---|---|
| `central_camera_mount_comparison.png` | 主要确认图：正面整体、中央放大、侧面。侧面仅画原网格中 `|X_S|≤32mm` 的三角形，明确是离线剖示；旧点是同基准正交投影 |
| `central_camera_mount_candidate.json` | `PENDING_USER_CONFIRMATION_NOT_ENABLED`、enabled=false；来源hash/face行号、中心/F/U、E/S矩阵、旧新差异、基准拟合和未知项 |
| `repro/explore_mesh.py`、`repro/build_candidate.py` | trimesh/NumPy/Matplotlib静态提取绘图；没有Isaac/pxr导入、native调用或生产写入 |
| `mesh_orthographic_inspection.png`、`central_detail_inspection.png` | 辅助方向辨识原网格图；不是仿真画面/实时相机图 |

已执行CPU：三角形几何定位和外法向、一次单位转换、E/S往返、候选旋转正交及det=1、底部圆面拟合、中心射线交面。人工查看生成图，确认其与用户正面/侧面模型的结构可对应、引线和F/U可辨。没有物理安装精度或原生可拍摄性验证。

完整复算命令：

```powershell
Set-Location 'E:\Project\IsaacLab_HARL'
& 'C:\isaacenvs\isaac45_harl\python.exe' -B 'logs/scan_assignment/20261113_cr12_central_camera_mount_candidate/repro/explore_mesh.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -B 'logs/scan_assignment/20261113_cr12_central_camera_mount_candidate/repro/build_candidate.py'
```

分支与HEAD仍为 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843`。保留已有工作树，仅新增独立候选/图/脚本、本文及必要导航；logs产物仅本机保留，受现有忽略规则管理。未处理约1.6倍成像尺寸差异，未改任务frame、布局、内参/安装或控制。交付后停止，待用户确认；确认位置也不自动授权替换生产安装或再次运行。


## 6. 用户提供STEP后的同日补核

用户将文件复制到 `source/isaaclab_tasks/isaaclab_tasks/direct/scan_mobile_manipulator/assets/rokeaCR12/CR12.STEP`，本轮未移动或改写它。文件163606674字节；AP214、SwSTEP 2.0、SolidWorks 2021，文件头日期2023-06-06。这与现有OBJ头的2024-10-09日期不同，但日期差异本身不证明版本差异。

用已有Python进行STEP文本实体关联与局部B-rep几何读取，没有安装CAD工具，没有导入/重写生产USD。`#315674`明确为 `LENGTH_UNIT / SI_UNIT(.MILLI.,.METRE.)`。定位链为：

- 根产品定义 `#215409`（机器人总装）；
- `NAUO7 #1672539` → 扫描组件产品定义 `#1589004`，文件标签 `TrackScanP42-scanner-ranger-Lclamp1`；
- `NAUO61 #1672593` → 子件产品定义 `#266971`，文件标签 `TrackScanP42-scanner-ranger-Lclamp_1`；
- shape representation `#785541` → relation `#474507` → advanced BREP representation `#392079`。

这些是**文件标签与装配关系**，不是根据实物照片猜出的设备型号，也不认定内部各孔的光学功能。组件到根的placement由 `#623721/#553801/#206566/#1230738` 给出，子件关系由 `#386801/#1497623` 给出。根下placement含约 `(-2925.145,-1745.580,1054.343)mm` 平移和非单位旋转，显然不能直接填进E-local安装；原始实体和解析矩阵保存在 `D/step_supplement.json`。

### 中央特征对照：存在尺寸差异，不能直接宣称精确导出对应

该STEP子件前部找到结构相近的四圆区域：局部XY圆心 `(±6,±10)mm`、圆半径5mm，圆所在Z=5mm；前部B-rep顶点延伸到Z≈16.3734mm。四组解析CIRCLE实体包括 `#13924/#686824`、`#1635330/#790884`、`#1156410/#1315707`、`#1282357/#1310206`。

当前OBJ四开口前缘的实际顶点独立拟合则为X≈±6.15mm、Z≈245.5±6.15mm，半径≈5.30001mm；每孔12个前缘顶点，最大径向拟合残差约0.00002mm。这只说明网格中圆的数学拟合，不是制造精度。**STEP该四圆中心距12×20mm，而当前OBJ对应外观区域为12.3×12.3mm**；旋转、平移、mm/m统一缩放不能把这两种长宽比例互相转换。

![STEP解析几何与当前OBJ中央区域对照](../../../../../../../../logs/scan_assignment/20261113_cr12_central_camera_mount_candidate/step_vs_current_central_geometry.png)

图左右是各自局部坐标，不把不同坐标点直接叠成一个装配真值。右图画真实STEP解析圆及前部顶点投影，不是新的CAD渲染。结构对应支持部件定位，但局部尺寸不一致说明**尚不能确证这份STEP与当前OBJ中央特征属于无改动的同一版导出**；也不排除待进一步确认的局部对应/简化差别，不能仅凭文件名判定哪份符合实物。

另做了一次有限的主件B-rep顶点→OBJ顶点刚性配准探索（24个轴向初值、固定CPU迭代，无生产守卫）：最好结果的最近顶点距离中位数约2.30mm、90分位14.72mm，不能作为精确装配变换。该距离受STEP与网格采样差异影响，**单凭配准误差不证明资产错误**；诊断矩阵未用于候选。来源分别在 `D/repro/step_register.py` 和 `D/step_registration_candidates.json`。

### 对候选的处理与剩余确认

原蓝点与F/U保持不变：它直接定位于**当前实际运行资产**，并与用户图3/4的近方形四开口区域一致。候选JSON仅追加STEP来源和补核引用，`enabled=false`、中心及旋转数值均保持，不用STEP全局坐标或近似配准矩阵替换它。现在“STEP找不到”的缺口已消除，但“STEP到当前OBJ精确导出关系”仍未建立。

用户仍只需确认原对照图蓝点及F/U；不要求重新建模。若以后要以这份STEP重建安装，需先明确中央局部对应/版本关系；这不是使用当前网格候选的新增硬前置，也不在本轮自动展开。

新增独立材料：`D/step_supplement.json`、`D/step_vs_current_central_geometry.png`、`D/step_scanner_part_lookup.json`、`D/repro/step_lookup.py`、`D/repro/step_supplement.py`，以及上述有限配准探索。所有材料仅在诊断目录，未复制整个STEP或重新生成生产资产。补核复算：

```powershell
Set-Location 'E:\Project\IsaacLab_HARL'
& 'C:\isaacenvs\isaac45_harl\python.exe' -B 'logs/scan_assignment/20261113_cr12_central_camera_mount_candidate/repro/step_supplement.py'
& 'C:\isaacenvs\isaac45_harl\python.exe' -B 'logs/scan_assignment/20261113_cr12_central_camera_mount_candidate/repro/build_candidate.py'
```

补核后继续停止，未接入正式安装、未prepare、未运行仿真或Git写操作。
