# 扫描相机静态A/B：唯一App在采集前失败，尚无成像结论

2026-11-13。实际 `main@5f53fc8d5882ab7e02e3bcd8a6bbc5ab7b080843` 当前工作树，保留全部既有改动，无Git写操作。依据[已接受方案§5](CR12_CAMERA_PROJECTION_SCALE_CAUSE_AND_MINIMAL_TEST_PLAN.md)实施独立静态probe；**只创建1次App，没有重试。A在创建扫描product前遇到probe的Python/USD API用法错误，B未执行，两组均无RGBA/CameraParams。不能据此回答绝对参数量级是否影响RTX成像。**

路径约定：`D=logs/scan_assignment/20261113_cr12_camera_projection_ab_native`，均相对仓库根；`S=scripts/environments`。D为本机诊断产物，不属于正式相机默认配置，未提交Git。

## 1. 实施与运行前CPU核对

新增 `D/repro/probe.py`，仅本轮静态A/B。复用 `create_camera_only`、`_cr12_demo_surfaces.author`、`OwnedCameraCapture` 的单请求接口；不接MRTA、不生成Claim/Complete/receipt/退役/ACK、不加载或驱动机器人。相机固定为最新central-camera-check的实际WORLD读回，父变换为 `C_actual * inv(T_EC)`，由正式helper再施加安装及WORLD→USD轴转换一次。四板沿用原配置、尺寸、图案、材质和WORLD矩阵。

A/B分别规划 `/World/Probe_A/SingleViewCamera`、`/World/Probe_B/SingleViewCamera` 和不同命名product；在product/initialize前写入三项raw及同比例offset，顺序采集、OFF、释放。CameraParams规划附着到同一扫描product，在OwnedCameraCapture的post-Camera callback内查询并记录ReferenceTime；这些采集代码**本次尚未到达**，不能写为原生验证通过。

| 预定参数 | A | B |
|---|---:|---:|
| USD raw focalLength | 0.311769157648 | 31.176915764809 |
| horizontalAperture | 0.360000014305 | 36.000001430511 |
| verticalAperture | 0.270000010729 | 27.000001072884 |
| 理论fx/fy | 约554.256px | 相同；保留float32舍入差 |
| 预测t2板宽（CPU配置几何） | 278.054213px | 278.054227px |

`cpu_check.json`通过：正式安装函数的变换组合；配置t2矩阵与历史实际记录一致；正式尺寸推导四角；原配置预期K；float32 A/B角点最大差约 `7.1195e-6px`；合成非零offset同比例不改变归一化主点；独立身份、语法和无原生模块导入。**它没有验证本机所有USD Python重载签名，因此未捕获下述错误。** 预测角点相对上一报告的极小差别来自CPU名义尺寸与历史实际float32网格bounds，不是改板或拟合图像。

静态Stage使用metersPerUnit=1、Z-up，复用原Dome Light 2000、颜色(.8,.8,.8)，调用原Camera Light API，保持原旁观机位。私有配置来自519d5db0的不可变 `repro/private_config_before_app.json`，不是上轮运行后写回的配置；用户全局配置未改。省略机器人/carrier及ground物理，降低场景复杂度；原计划要求A复现历史现象后才解释适用性，本次没有获得A图，不能进行该检查。

每组预定120次显式自然App更新工作额度，最多90次等fresh-frame、剩余额度走原30次OFF机会；不是新增正式Camera门槛。没有timeline.play/physics step。App构造自身的更新不冒称为零；实际case更新次数为0，初始/结束timeline均为停止状态。

## 2. 唯一App的真实结果与首错

外层命令20:41:07开始、20:41:32结束，约25.52秒。App构造返回约20:41:30；同秒A发生错误。Kit日志确认D3D12；experience为 `apps/isaaclab.python.rendering.kit`，私有配置指向D。

```text
Boost.Python.ArgumentError:
Property.GetPropertyStack(Attribute)
did not match C++ signature:
GetPropertyStack(UsdProperty {lvalue}, UsdTimeCode time)
```

具体位置为实际运行版 `D/repro/probe_runtime_v1.py:188–189`：获取属性来源时调用无参数 `GetPropertyStack()`，而本机绑定要求显式TimeCode。**这是本轮新增probe的用法错误，不是Camera采集失败、RTX投影结论或机器人故障。** 该可选来源诊断不应成为成像采集硬前置；原实现把异常提升到了整个case，导致此次额度未取得有效图像。

| 项目 | A | B |
|---|---|---|
| Camera prim | 已创建、参数已读回 | 未创建 |
| 实际f/h/v | 与A冻结raw一致 | 未读回；只有CPU候选 |
| 实际offset / projection / fStop | 0/0、perspective、0 | 无 |
| 扫描render product / ON请求 | 均未创建/发出 | 均未创建/发出 |
| RGBA / CameraParams | 无 / 未查询 | 无 / 未查询 |
| 实测板宽 / 倍率 / product投影预测 | 全部缺失 | 全部缺失 |
| OFF / owned capture释放 | 不适用：尚无owner/product | 不适用：未执行 |

脚本随后执行收口，未在同App尝试B。原始 `remaining_case_skipped='Previous resource close not established'` 是统一分支文案；在本次实际前缀中owner根本没有创建，**不能将该文案解释为已经发生资源释放失败**。不改写原记录。

因此未生成 `case_A/camera_rgba.png`、`case_B/camera_rgba.png` 或 `ab_projection_comparison.png`。不以历史448px图、示意图或预测框冒充本次A/B原图。情况A–E均无法判定，历史278/448差异仍保持未解释状态。

## 3. 关闭与失败后局部修复

- `app_close_begin`已记录；没有 `app_close_return`，也没有after-close JSON。只能确认调用已发起，不补称返回已观察。
- conda外层退出码为0；本机SimulationApp默认fast_shutdown，关闭可能直接结束Python。退出码0不能覆盖case异常或被解释为实验成功。
- 只读查询本次PID24592及带D命令行的相关进程为空；没有强杀或遗留本次受管进程的证据。该查询不等于逐项native资源清理证明。
- 由于扫描product、请求和annotator尚未创建，OFF/请求释放为不适用，不填PASS。默认旁观Viewport随App退出，不称它是A/B扫描product。

唯一App全部退出后，保留运行版字节为 `probe_runtime_v1.py`，其SHA256与运行前CPU/config绑定一致。仅修正独立probe：新增 `property_stack_diagnostic`，显式传入 `Usd.TimeCode.Default()`，该可选属性层来源查询发生异常时记录 `UNAVAILABLE`，不阻断采集。未绕过参数写入/读回或正式fresh-frame机制，未修改任何生产守卫。

`repro/check_probe_fix.py` CPU检查通过：必需参数签名的合成对象重现原TypeError；正式新helper正确传TimeCode；可选来源异常被记录；AST确认原生调用点显式使用Default；旧运行脚本字节完整保留；所引用正式源码和配置哈希未变。**这是合成API/静态检查，不是修复后原生成功。** 原 `experiment_config.json`、`cpu_check.json`仍绑定运行版，没有换哈希伪装本次用过新版本。当前目录不可作为新的运行目录重用。

## 4. 判断与停止位置

本次仅缩小了probe自身的启动问题，未缩小RTX内部投影原因：没有A复现、没有B实图、没有CameraParams矩阵，不能确认或否认绝对参数量级相关。A composed参数和offset真实读回只说明author已生效，不是后端成像证据。

下一步最小建议是：审阅已完成的probe局部修复后，另行授权在新目录执行原A/B一次App，仍不改参数、靶板或正式相机。不需要重新设计对照、完整MRTA或参数搜索。**本轮1次App额度已用完，未启动第二次，未自动替换正式相机参数。**

## 5. 实际命令、文件与证据

运行时工作目录 `E:\Project\IsaacLab_HARL`。以下为历史执行命令，不能直接在已用目录重新执行：

```powershell
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -X utf8 logs/scan_assignment/20261113_cr12_camera_projection_ab_native/repro/probe.py cpu
& 'D:\miniconda3\Scripts\conda.exe' run --no-capture-output -p 'C:\isaacenvs\isaac45_harl' 'C:\isaacenvs\isaac45_harl\python.exe' -u -X utf8 -B logs/scan_assignment/20261113_cr12_camera_projection_ab_native/repro/probe.py native
& 'C:\isaacenvs\isaac45_harl\python.exe' -B -X utf8 logs/scan_assignment/20261113_cr12_camera_projection_ab_native/repro/check_probe_fix.py
```

native实际stdout/stderr分别重定向到D/stdout.log、D/stderr.log；外层保存退出时间和退出码到process_exit.json。失败后的汇总只读小JSON，未重读历史大raw或进行新渲染。新增范围仅D内诊断文件、本文和必要导航；正式业务/场景/安装/默认内参/测试/assets/site-packages均未改。

| 核验项 | 文件 | 关键定位/限制 |
|---|---|---|
| 准备与CPU投影 | D/experiment_config.json、cpu_check.json | 参数、固定几何、哈希、舍入；不是原生成像 |
| 原生首错及A参数 | D/case_A/camera_state.json | ArgumentError、fixed_before_product、updates=0 |
| 阶段与关闭 | D/events.jsonl、native_result_before_app_close.json | App构造、A异常、close发起；无返回记录 |
| 实际启动输出 | D/stdout.log、stderr.log、process_exit.json | D3D12、原错误及退出0分别解释 |
| 进程查询 | D/process_check.json | 时间/PID/命令行匹配为空，只读 |
| 运行版与局部修复 | D/repro/probe_runtime_v1.py、probe.py、check_probe_fix.py；post_failure_cpu_check.json | 保留旧错误；新helper仅CPU通过 |
| 小结果 | D/ab_results.json；repro/summarize_partial.py | INCOMPLETE_NO_IMAGING_COMPARISON，实测宽度null |
| Stage | D/static_stage.usda | 实际author出的静态场景，无真实采集结果含义 |

相关既有成果保留：[中央相机正式采集复测](CR12_CENTRAL_CAMERA_CAPTURE_METADATA_FIX_NATIVE_RECHECK_REPORT.md)、[坐标语义](CR12_TASK_SCANNER_CAMERA_FRAME_SEMANTICS_REVIEW.md)。本次失败不推翻旧4/4、中央安装及旧采集结果，不处理旧停止链或FD问题。
