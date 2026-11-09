# CR12 Root–Body COM Twist：源码定位与最小补证方案

任务开始日期：2026-10-21（本机 Asia/Shanghai）。范围：SOURCE＋CPU；App、真实 physics、runtime native getter/setter、生产/正式Q修改、Git写操作均为0。前轮[停车观察有效前缀](CR12_TASK_STATION_PARKING_OBSERVATION_IMPLEMENTATION_AND_RUNTIME_REPORT.md)已获本轮任务书限定接受，历史报告及失败结果不回写。本轮新定位和候选待用户/GPT审阅。

**首错已由原getter记录、派生sample及当次绑定原函数精确复现。c1…920两路逐值相等；row919/c921首次出现分歧，整个7×6 link速度返回同时为精确零，root速度仍非零。未发现足以解释本次现象的repo索引、复制或异常补零错误。唯一优先方向是C：保留首读、在同一合法boundary做一次固定补读，判别返回是否稳定；缓存、休眠及谁代表真实速度仍未确定。**

## 1. 开头九问

| 问题 | 本轮结论与证据边界 |
|---|---|
| 两路速度由什么产生？ | 同一个原生 ArticulationView 的 `get_root_velocities()` 与 `get_link_velocities()`；后者经过明确 body 映射取AGV行。本次走独立CPU NumPy adapter，没有经过 Isaac Lab ArticulationData 状态缓存。每轮先调用 `update_articulations_kinematic()`，再按原固定次序读数及独立copy。 |
| 是否应在该boundary等价？ | 对象身份与同一world COM物理量的比较有源码依据；但本机Python API未披露两路内部速度缓冲的更新代际，公共clock相同不证明内部刷新同时。应比较的物理量与每次API返回必然同步是两个结论。 |
| 首错与六分量是否复现？ | 是。原 `_check_spatial` 对c921实际sample抛出同一 `MOBILE_NATIVE / root_body_twist_max_abs`：`0.00014909461606293917 > 1e-4`，argmax=4/world wy。六分量见§3。 |
| 首次分歧、全零、超门在何时？ | 在保存的c1…921范围内，三者均首次发生于row919/c921；c920是最近非零且完全相等的前一点。不是根据“首次抛错”倒推，而是921组原包逐值索引所得。 |
| 发现或排除什么接线问题？ | 当前直接源码与App02绑定版本相符。未发现错误映射、COM/link-origin混用、getter异常补零、延迟持有切片导致本次首错的证据；原包、copy与sample对照见§3。 |
| 缓存/休眠/时序有哪些证据？ | 有同boundary两路返回不一致的原记录；没有sleep状态或backend速度更新代际，不能指定缓存或休眠为根因。既有buffer地址可检查别名，不能代表内部数据新鲜度。 |
| 当前比较及1e-4怎样处理？ | 本轮不改。该数值是源码中的工程门，未找到专门量化误差/厂商标定依据；混合六分量最大值不应统一标m/s。可信actual需求不自动证明此容差和全局停止永久正确；但未解决来源分歧前也不能当作普通模型偏离直接放行。 |
| 唯一优先方向？ | C：保留完整首读，在首个数值分歧的合法boundary做一次固定 `link→root` 诊断补读，观察返回稳定性；不刷新、不步进、不替换原sample、不追授source资格。repro仅验证事务行为，实际接线未实施。 |
| 下一轮需要授权什么？ | 仅该诊断hook、直接测试/复核适配和一次有界fresh取证及必要工程恢复；不重新验收既有移动能力，不修改PARK、原物理或控制权限。具体触发、停止、预算见§7。 |

## 2. 本轮输入与版本

仓库 `E:\Project\IsaacLab_HARL`；解释器已确认为 `C:\isaacenvs\isaac45_harl\python.exe`，全部Python命令通过 `D:\miniconda3\Scripts\conda.exe run --no-capture-output -p C:\isaacenvs\isaac45_harl python -X utf8 -B` 执行。没有通过import载入Kit/PhysX/CUDA接口。

源码核对优先使用前轮App02 `preflight.json` 中的hash。初始保护范围23项直接repo文件（含4项直接正式Q），其中22项有App02绑定且逐项匹配；`_cr12_transport_recording.py`不在当次直接绑定map，仅作为当前辅助代码保护，不用它解释原App执行。installed读取范围沿用直接tensors接口文件；当前 `api.py`、`frontend_np.py` 及repo `articulation_data.py` 与App02绑定一致。本机Isaac Sim包目录版本4.5.0.0，tensors `extension.toml` 声明106.5.7；该toml由本轮基线绑定，不冒称它也在App02 preflight中。

只对本问题使用原始trace一次定向流式解析，同时计算全文件SHA并建立两路六维值小索引；不重跑完整hydration、长路线reviewer或1023行synthetic。大raw保持原位，不复制。`logs/`证据受既有Git忽略规则影响，当前仅本机工作区可取，新checkout不会自动拥有。

## 3. 首错：原包、sample和原函数分开

### 3.1 原六分量与原算术

原首错为row919 / completed921 / `7.675000400282443 s`，native h=`0.008333333767950535 s`。保留原表达式：

```python
np.max(np.abs(sample['root_com_velocity_w'] - sample['body_com_velocity_w'][0]))
```

比较阈值仍为 `1e-4`，不是六维L2范数。前三项单位m/s，后三项rad/s：

| 分量 | root COM | body0 COM | root−body0 |
|---|---:|---:|---:|
| vx | -2.6355968657298945e-5 | 0 | -2.6355968657298945e-5 |
| vy | -2.185042467317544e-5 | 0 | -2.185042467317544e-5 |
| vz | -7.434829603880644e-5 | 0 | -7.434829603880644e-5 |
| wx | 7.209001341834664e-5 | 0 | 7.209001341834664e-5 |
| wy | -0.00014909461606293917 | 0 | -0.00014909461606293917 |
| wz | -0.0001455172896385193 | 0 | -0.0001455172896385193 |

原max-abs=`0.00014909461606293917`，argmax=4/world wy。解释性分列：线部max-abs=`7.434829603880644e-5 m/s`，角部max-abs=`0.00014909461606293917 rad/s`；这是本轮CPU描述，不代表原运行执行了两个新门。

root原getter记录为journal sequence58897，link为58899，派生 `mounted_native_sample` 为58907，最终partial决策为58943。两getter的before/after clock均为`[921, 7.675000400282443]`，legacy owner token及accepted sequence均921。root descriptor为float32 `[1,6]`、strides `[24,4]`；link为float32 `[1,7,6]`、strides `[168,24,4]`，均为CPU contiguous。对象映射为 `/World/CR12/agv`，body_indices=`[0,1,2,3,4,5,6]`。四项身份/时钟相符只证实记录配对，不把内部更新代际补成已知。

本轮一次流式提取对921组getter原包→mapped sample逐值核对，root与全部body速度均精确一致；原表达式值也一致。17个停车边界的 `provider.partial_raw_read` 独立copy再次与原包相等。未用显示舍入、epsilon或修改dtype计算顺序来匹配结果。

[原函数CPU检查](../../../../../../../../logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/original_check_results.json)调用App02 hash绑定的 `RootMotionWriter._check_spatial`。c921产生原类型/category/details；c920的COM差为0，执行到后续model调用时由明确哨兵截断。后者只证明原COM门返回，不宣称本轮重新完成FK/J、source或整个spatial验收。原生对象和原生wrapper均未执行。

### 3.2 已执行与未执行的界面

row919前置native采样、接触/几何、mount、controller及native targets检查已有记录。原 `_check_spatial` 先比较root/AGV pose，再遇到COM速度不一致；其后的FK/J/instantaneous twist与后续tracking/FD、pair/response、模型评价和parking未完成。source receipt为空，状态仍PARTIAL。本轮补算不补发完整source、模型预算内判定或PARK资格。

原16点/15完整停发区间、PARK NOT_ESTABLISHED、row919模型UNKNOWN、snapshot/preview NOT_RUN与两次MOVE加速度DEVIATION全部保持。App01构造/CORE FAIL与App02自然退出、2/2旧额度事实也不被本轮离线分析覆盖。

## 4. 两路实际来源与复制路径

| 项目 | root路径 | body0路径 | 支持范围 |
|---|---|---|---|
| getter/view | `ArticulationView.get_root_velocities()`，同一NumPy articulation view | 同view的 `get_link_velocities()` | 本机Python wrapper每次调用相应backend getter，不是取 `robot.data` |
| 原shape/dtype | float32 `[1,6]` | float32 `[1,7,6]` | shape、finite及CPU contiguous在adapter/provider检查 |
| 索引 | instance0 | instance0，先按 `body_ids` 重排，再取第0行 | `resolve_mapping`要求floating的AGV原生index=0；名称与prim路径还独立核对 |
| 对象 | articulation root / AGV | 映射后的AGV | 由root路径、link_paths、metatype link_names和asset映射共同确定；不只靠pose接近 |
| 参考点 | 项目解释为world COM twist | 项目解释为world COM twist | 本机Lab wrapper明确如此解释两原API；它仅是语义对照，未参与此次数据更新 |
| 输出buffer | wrapper持久 `_root_velocities` | wrapper持久 `_link_velocities` | 两个Python成员分别分配，每次backend填充；底层原生生产/缓存细节UNKNOWN |
| 项目转换 | copy、float64独立数组、取instance0 | copy、float64独立数组、按body_ids映射 | float32→float64保留原可表示值；不平滑、不改单位 |
| 后续派生 | COM→root link-origin一次 | 各body COM→各link-origin一次 | 原COM比较在派生前语义上仍是COM与COM；PARK另用root link-origin与carrier |

实际顺序是：合法owner/clock/identity → `update_articulations_kinematic()` → root transform → root velocity → link transforms → link velocities → COM → q → dq → J →派生sample/clock复核。root velocity与link velocity之间有一次link transform getter；两路并非一次原子读取。

`MountedNumpyAdapter._call` 得到原数组后先记录clock，再用 `array_snapshot` 独立copy并转list、保留descriptor；完成后返回数组给 `NativeBaseProvider._get`，后者在下一个状态getter前再独立copy，最终转float64。`array_snapshot`已有data_address、strides、dtype、shape；没有“原本未记录地址”的缺口。journal先转换为普通数据再序列化、flush/fsync，不把可变native数组留待后续序列化。

本机tensors wrapper中的初始 `np.zeros` 是首次分配输出buffer；backend返回False时抛异常，项目adapter记录异常再抛出，没有“失败便返回零”的默认值分支。零数组本身仍可以是合法原生返回，不能新增“全零就是失败”的规则。

`update_articulations_kinematic()` 的本机说明承诺kinematic state / link transforms更新，没有承诺两路速度buffer的更新时间戳、同代际或sleep处理。已调用update且公共clock不变，只能证明这一调用路径发生过；不能据此证明速度同步。没有反编译DLL或扩展到驱动、后端切换调查。

直接源码位置如下（对应当前与App02相同版本）：

| 定位 | 说明 |
|---|---|
| [_cr12_mobile_native.py](../../../../../../../../scripts/environments/_cr12_mobile_native.py)，144–200、224–254、400–432行 | identity、独立copy、getter顺序、原比较及瞬时body twist依赖 |
| [_cr12_pose_control.py](../../../../../../../../scripts/environments/_cr12_pose_control.py)，108–115、342–351行 | `_array`独立copy；floating AGV索引约束与六arm列映射 |
| [_cr12_mounted_numpy_adapter.py](../../../../../../../../scripts/environments/_cr12_mounted_numpy_adapter.py)，121–214行 | metatype/path身份、原getter记录、NumPy provider与update调用 |
| [_cr12_carrier_reference_runtime.py](../../../../../../../../scripts/environments/_cr12_carrier_reference_runtime.py)，61–103行 | durable普通数据序列化及带地址的原数组copy |
| [_cr12_task_station_planar_adapter.py](../../../../../../../../scripts/environments/_cr12_task_station_planar_adapter.py)，1–16行 | 复用原adapter，仅限定当前route采样上限；未重写getter |
| [_cr12_task_station_planar_runtime.py](../../../../../../../../scripts/environments/_cr12_task_station_planar_runtime.py)，365–418行 | 前置mounted/target检查、writer、pair、receipt及response顺序 |
| [_cr12_sequential_legacy_runtime.py](../../../../../../../../scripts/environments/_cr12_sequential_legacy_runtime.py)，104–110、159–168行 | 原记录owner字段与合法boundary检查 |
| [articulation_data.py](../../../../../../../../source/isaaclab/isaaclab/assets/articulation/articulation_data.py)，714–723、902–912行 | root/body COM world速度语义对照，未进入本次独立NumPy执行路径 |

本机installed文件 `C:/isaacenvs/isaac45_harl/Lib/site-packages/isaacsim/extsPhysics/omni.physics.tensors/omni/physics/tensors/impl/api.py`：419–433行update说明、1214–1240行link getter、1296–1320行root getter；同目录 `frontend_np.py` 为NumPy输出buffer分配实现。完整定位及13项App02 hash匹配在 `source_audit.json`，未引用其他版本通用文档替代本机实现。

## 5. 首次事件时序与排除范围

全保存范围为c1…921（从`0.008333333767950535 s`至`7.675000400282443 s`），共921组；只有最后一组不相等/超门/body0全零，root六维从未全零。全范围索引在CSV，停车原包仅保留必要的17个边界。

| 范围/事件 | 两路差异及零值事实 | 原source层 |
|---|---|---|
| c1…904；包括同次中央witness r450…453 | root/body0精确相等；body0非全零 | 包含fresh及MOVE；不增加历史验收 |
| r903…917 / c905…919 | 每点max-abs=0，body0非全零 | 合法停车观察前缀 |
| r918 / c920 / 7.666667066514492 s | max-abs=0，七个body行均非全零 | 最后完整停车点 |
| r919 / c921 / 7.675000400282443 s | 首次不等、body0及所有7行全零、首次原门超界；root继续变化 | PARTIAL，完整source停止 |
| c922 | 关闭drain，不是新的业务采样 | 不补观察或持续性证据 |

c920两路共同六维值为 `[-2.0158176994300447e-5, -2.1499336071428843e-5, -6.938115257071331e-5, 7.185088179539889e-5, -0.00013860399485565722, -0.00014515119255520403]`。c921 root变化为§3向量，而七个link行都从非零变为零。该“全body零返回”扩大了需解释的原包范围，但不证明休眠，也不证明原生物理状态真的全静止。

921次root buffer地址均为`2855719035040`（24字节），link buffer地址均为`2855792479952`（168字节），区间不重叠；provider身份只有1种，shape/dtype未变。可以排除这两数组直接共享同一段storage的解释；地址恒定不能证明每次内容刷新，也不能排除backend内部数据来源问题。

首次异常仅保存到一个业务boundary，观察跨度为0，不是异常持续一秒的证据。原raw共58,952行/254,417,335字节，SHA256=`d81fff86acea42f2095562c8847ccd5fe957d4897b374b4f5c2f7f97f0a42794`，与前轮独立复核完全一致。

| 解释 | 本轮支持或排除的程度 |
|---|---|
| 错body映射或root/AGV对象混淆 | 名称、prim路径、metatype及映射检查支持同对象；逐包身份/shape核对见提取结果。不能用“pose接近”单独代替这些证据。 |
| COM与link-origin混用 / 坐标误配 | 失败表达式直接比较两COM字段；sample与原getter值对照，未用派生root link-origin参加此门。语义依据仍区分项目/Lab解释与未公开的backend更新。 |
| 项目持有共享切片后被下一getter覆盖 | `_get`在下一getter前独立copy，原packet也在copy后序列化；实际原包与sample对照可排除已观察到的这类项目层改写。synthetic别名反例只能说明风险机制，不能当作实际故障证据。 |
| getter异常/缺失补零 | 源码异常路径抛出，未发现补零；记录中的有限、正确shape全零不能解释成缺字段默认值。 |
| 错sample/clock/attempt配对 | 同次原包、owner、clock与sample序号定向核对；公共clock一致仍不能证明backend更新代际。 |
| 原生缓存、休眠或异步内部更新 | 无直接代际/sleep证据，仍UNKNOWN。不得把所有link返回零自动解释成sleep。 |
| 较小漂移或FD支持某一路“正确” | 不能裁定。FD是区间量，低速下两路可能都过宽门；J/q/dq重建又使用root base twist，含同源输入，不是独立真值。 |

## 6. 这条约束保护什么，1e-4意味着什么

此门试图在签发source前，确保被当作同一刚体同一点的两个速度读侧可合用，避免root导航/停车使用一条速度、AGV及全身运动学使用另一条互相矛盾的速度。对象、参考点、坐标和读取时刻是比较的必要前提；内部API更新差异若存在，则应先确定读取合同，而不是机械认定原比较必须永久保留。

`_cr12_mobile_native.py`中的 `1e-4` 是此比较的literal；没有为它单列线/角量化误差、采样时间偏差或厂商精度推导。附近FD/加速度注释的误差预算不能移植为这条门的依据。混合六分量数值比较是一项工程实现选择，不是已证明的损伤阈值。

当前失败使本次source receipt不能成立，是该已授权运行的正确历史解释；本轮不把它降级为普通加速度模型DEVIATION。后者比较模型预算，此处涉及实际输入的相互一致性，两者后果不同。也不把“可信actual”扩大成所有数学都不可计算：只读DLS公式主要依赖actual pose、q/dq、J/COM和controller，上轮完整终点及合法source合同未满足才使runtime分析未执行。

| 直接消费者 | 读侧/依赖 | 未来若修订的最小影响 |
|---|---|---|
| 原 spatial 检查 | 显式root/body COM比较；后面 `instantaneous_twist_max_abs` 再用root base twist预测body COM | 仅删首门仍留下重复依赖；必须解释同一source合同，不能逐个删门求通过 |
| root运动/加速度/FD | root link-origin，由root COM换点 | 不能以body0零值替换来降低速度或偏离 |
| planar pair与response | carrier及AGV body link-origin、同点FD、clock/source映射 | 若真改canonical必须明确两路及reference point，当前不改 |
| PARK | root link-origin与carrier四个三维范数 | 不直接用body0代替root；保持四项1e-4及原窗口 |
| readonly analysis | 完整source receipt及当前终点；pose/q/dq/J/COM等副本 | 可计算不等于runtime已导出，partial不能追授；控制权限仍NONE |
| 独立reviewer | raw数值重建原spatial/pair及source有效性 | 不能只改runtime而让reviewer猜测新source语义 |

本轮不选canonical、不提高阈值、不平均两路、不FD回填、不制造两字段相等。当前证据尚不足以提出有依据的A类软件修复或B类API语义转换；选择C类一次最小取证。

## 7. 唯一优先方案：首差异的同boundary一次补读

唯一问题是：**已保持首读顺序和独立copy后，同一个合法boundary内，分歧是否随一次固定补读发生变化？** 这是对“首读瞬态/返回buffer变化”与“该boundary持续的两读侧分歧”的判别，不要求先解释整个PhysX，也不能单独裁定sleep或哪一路是真值。

候选仅位于本轮repro，未接入生产。未来最小接线位置是provider完成原getter序列及独立copy、同clock验证之后，writer `_check_spatial` 之前；不能等原失败被传播、owner释放或gate关闭后再重读。原有公共getter顺序、update次数、控制写口和业务sample均保持。需要原返回数组的短生命周期引用时，只用于CPU复制观察，绝不作为业务sample来源。

1. 在rows903…1023的原合法采样boundary被动比较两份已复制六维值。精确不等只用于触发一次诊断，不是新准入/停车门；零值、缺失和非有限值分开。
2. 第一次分歧先把原packet引用、原数值、映射、owner/clock及当前source待检查状态durable保存。保持原getter记录和原sample，不覆盖其字段。
3. 同owner、无新physics/update下只追加一次固定 `get_link_velocities()` → `get_root_velocities()`；每个返回立即独立copy。用单独诊断event记录，避免复用 `_get` 覆盖原 `partial_raw_read/getter_packets`。
4. CPU对保留的首返回buffer做前后copy比较，沿用既有地址/shape元数据。值或地址变化只支持该观察，不推导backend代际。没有buffer对象则该项UNKNOWN，不补造。
5. 将原sample送入原检查；诊断读数不能替换它。若原门失败，仍封存同一原首错并停止。补读异常单独保存，绝不补零、再试或恢复source资格。若原门未失败，诊断任务也在这一判别boundary收口，不继续筛选更有利状态。

新增读取可能改变内部刷新或同步时机，不能称其无副作用。因此原有完整首读必须先封存，新增包明确标 `DIAGNOSTIC_REREAD`；这一实验结果也不能追认为旧App的内部行为。

未来正式接线只需涉及直接路径：在 `_cr12_mobile_native.py` 原sample构造完成处提供显式opt-in hook；在 `_cr12_mounted_numpy_adapter.py` 增加受同owner约束的独立诊断读取/记录端口；在planar runtime中限定parking范围及一次取证终点；在直接supervision中独立核对原包与额外诊断包。原每个source的8-getter合同和source计数不因两次额外调用增加；诊断getter另计最多2次，并核对实际总调用，不能隐藏在原计数内。复用现有journal/compact封存/关闭，无需改物理循环、target生成器、PARK或analysis数学，也不新增整套日志系统。正常旧profile缺省关闭该hook，当前生产文件尚未作这些改动。

| 未来一次事务观察 | 可以判别 | 仍不能声称 |
|---|---|---|
| 首返回buffer在后续getter间变化，业务独立copy保持 | 返回对象可变、需要区分buffer与采样副本 | 原App样本已被污染；必须看原packet/sample是否真的不同 |
| 补读link变为与原root接近/相等 | 该次首读link零值不具有同boundary补读稳定性 | 根因必为缓存，或追加读取天然安全/正确 |
| 补读root变化而link不变 | 该次root返回也非不变，顺序/时机可能相关 | 选零的一路为canonical |
| 两补读保持原分歧 | 该boundary分歧对固定补读持续，简单“再读一次即消失”解释不成立 | 永久稳定、sleep已证实、任一读侧代表真实速度 |
| 补读异常或boundary变化 | 额外诊断无法成立，保存原首读与异常 | 把异常填0或把原样本改成PASS |

若需要fresh重走路线，理由是CPU无法重建当次native输出buffer内部状态，也不能用历史c921数值设置一个等价实时状态。复用既有N900、站位、carrier、PD、GPU/TGS/Fabric-off和单owner路线，只把到达停车区间作为取证前置，不重复宣称移动能力新验收。

建议后续明确授权：正常1 App，至多1次有依据的普通工程恢复，总2 App/1800秒；每App保持constructor180秒、stage120updates/120秒、PLAY2400updates/360秒、tree900秒、closing60秒包含于tree。业务物理上限仍init4+measurement1023+drain4=1031，source≤1027、carrier提交≤903；额外两次getter新增physics=0。第一次判别或独立硬失败即收口；若到row1023未触发，报告“本次未复现”，不延窗。有效分歧不是第二次App的恢复理由，旧2/2余额不继承。这是待审方案，本轮未prepare profile/attempt。

不提出wake、关闭sleep/stabilization、改PD/solver、清速度、切backend或增加第二view；不做阈值×配置×顺序矩阵。新的运行条件只有明确的两次诊断读取和有界收口，需要下一轮授权；本轮不请求重复批准当前SOURCE＋CPU工作。

## 8. CPU验证与范围

验证分三部分，均为CPU，不叠加成一次真实验收：

| 检查 | 结果 | 能证明的范围 |
|---|---|---|
| 定向提取器小检查与单遍原包复算 | PASS；921组数值/映射/clock/owner一致，17组停车原copy再对照一致 | 原始记录的数值定位；不能证明backend新鲜度 |
| 当次绑定原函数 | c921精确产生原异常；c920在原COM门返回后用model哨兵截断 | 原表达式、原异常类型/details及相邻点对照；不补后续source验收 |
| 最终一次事务候选 | **39项PASS**，其中32负例、1 UNKNOWN用例；最终 `cpu_results_03.json`，源码hash不变，forbidden imports=[] | 首读保留、固定L→R各一次、copy/别名、错身份/clock/index/reference/frame、异常、缺失、非有限、不给canonical/source/控制权限 |

候选仅检查调用方已经建立的身份/语义证据是否一致，标签本身不是native来源认证。合成端口没有证明真实getter无副作用，也没有执行真实wrapper。原919数值复算单独保存，不计入39项synthetic结果。

本轮处理了两类普通工具问题并保留记录。提取器最初把事件顶层clock字典与两项sample clock比较，形成一条解析检查错误；按实际`event.evidence.baseline.clock`和既有compact投影，仅离线修正小产物，原错误留在 `ordinary_extraction_schema_repair`，raw仍只读一遍。候选的两次审查则发现“越界context/非有限或错shape返回可能在保存前被拒绝”的取证缺口；已改为立即复制并先保存无资格原包，再验证。NaN/±Inf用显式标记，None/非array保留类型；after-context异常保留UNKNOWN，停止另一getter，不重试。最终39项包含新增6个异常取证反例。旧33项结果 `cpu_results.json` 与 `cpu_results_02.json`保留，最终源码对应03；这些是本轮repro修正，不是历史repo故障根因。

实际使用的命令如下，已有输出以exclusive方式保护，不建议重复执行或覆盖：

```powershell
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/extract_twist.py' --self-check
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/extract_twist.py' --extract
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/extract_twist.py' --finalize-offline
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/check_original.py'
& 'D:/miniconda3/Scripts/conda.exe' run --no-capture-output -p 'C:/isaacenvs/isaac45_harl' python -X utf8 -B 'logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/check_candidate.py' --output cpu_results_03.json
```

`--finalize-offline`只处理当次已记录的旧提取schema错误，不是再次打开raw或普遍重写历史的命令。

人工buffer、时序、身份和异常反例均标SYNTHETIC，验证的是候选代码如何保存/拒绝数据，不是原App出现这些bug的证明。原函数片段CPU复现与原runtime结果分别标记；没有真实wrapper/backend调用，也没有1023行synthetic重放。

## 9. 保护、导航与证据

[最终保护检查](../../../../../../../../logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/final_integrity.json)为PASS、errors=[]：23项直接源码/Q、9项历史证据、7项installed直接文件及沿用前轮map的30项资产均未变。真实用户配置的SHA/长度/mtime、AGENTS、HEAD及index保持；raw stat未变，单遍提取SHA也与原独立复核一致。HEAD=`b8c04d87db4eb720e845b4ebe794761f44d59ea5`，index SHA=`b91f2f45aa48aee7caa961c961c3cab78abd64b0cb12cf2691d9695535f97a69`。不是全仓或全安装未变声明，未新建全范围库存。

本轮仅新增repro分析/候选/CPU小产物和这一份主报告，并局部更新TASK_PROGRESS与REPORT_INDEX；旧交接正文按字节保留，旧报告不回写，不回退已有dirty/untracked。导航只说明前轮有效前缀已获限定接受、本轮定位/候选待审，不标REVIEW PASS，不追加运行权限。最终仅检查本报告新增链接、直接证据绑定及文档diff，不扫描全历史链接。

| 证据 | 用途与限制 |
|---|---|
| [前轮主报告](CR12_TASK_STATION_PARKING_OBSERVATION_IMPLEMENTATION_AND_RUNTIME_REPORT.md) | 已接受有效前缀及历史首错/退出；保持原形成时状态 |
| [本轮基线](../../../../../../../../logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/baseline.json) | 直接source版本与App02绑定比较、保护范围；不是全仓库存 |
| [源码审计](../../../../../../../../logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/source_audit.json) | 两API语义、复制和更新路径及UNKNOWN |
| [提取脚本](../../../../../../../../logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/extract_twist.py) | 一次raw定向流式读取，不运行原reviewer |
| [定向数值结果](../../../../../../../../logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/twist_evidence.json) / [索引CSV](../../../../../../../../logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/twist_samples.csv) / [必要原包](../../../../../../../../logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/twist_packets.json) | 原包/派生sample/CPU复算分层，首事件与邻点定位 |
| [唯一取证候选](../../../../../../../../logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/twist_probe_candidate.py) / [候选CPU检查](../../../../../../../../logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/check_candidate.py) | repro限定，尚未接入正式runtime |
| [最终候选CPU结果](../../../../../../../../logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/cpu_results_03.json) | 39项合成反例和事务行为，不证明native修复；旧01/02保留 |
| [原函数CPU脚本](../../../../../../../../logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/check_original.py) / [原函数结果](../../../../../../../../logs/scan_assignment/20261021_cr12_root_body_twist_diagnosis/repro/original_check_results.json) | c920/c921原函数局部执行与精确异常；无native对象 |

本轮没有取得ROOT_BODY_FIXED、完整PARK、native真实性全面恢复或arm使能的证据；交付的是明确来源关系、原首错复算和一个可以被下一轮有界验证的具体问题。
