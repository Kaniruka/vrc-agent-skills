# 面捕（FermataFT / Triturbo FT）、Avatar Blink Fix 与 FaceEmo 协同排坑

用于诊断和修复 VRChat 角色上的面捕与手势叠加、常态张嘴、闭眼留缝、说话张嘴小、抚摸高频闪烁、混合模式自动眨眼，以及捏脸后 `ABF` / `Triturbo FT` / `FaceEmo` 联动冲突。

---

## 1. 症状 → 根因 → 解法速查表

| 症状 | 真正根因 | 标准解法 |
| :--- | :--- | :--- |
| 开了「禁用手势表情」，手势表情仍与面捕叠加 | 变体角色额外挂的二次手势层（如 `Chibi_mao_FX_MA.controller` 的 `LR Hand Face`）绕过了 `GestureExpressionsDisabled` | 给该层所有转移加 `GestureExpressionsDisabled == false`，补局部 0-bit bool 与末尾 `PauseCtrl` 层驱动 `EyeTracking_GestureControl = 1` / `LipTracking_GestureControl = 1` |
| 非面捕玩家测试时手势表情全没了 | FermataFT 的 `GestureExpressionsDisabled` 默认 `True` 且 `Saved` | 提醒无面捕测试者在游戏内手动关一次「禁用手势表情」开关 |
| 常态嘴巴微张（如 `+7.73mm`） | 默认表情（如 `Chibi_mao_defo`）驱动 `m_○ = 100`，FermataFT `MouthDefault` 仅在张颌/撅嘴时清零 | 三重防护：`DefaultFace` 在面捕启用时切到 `m_○ = 0` 版 clip；顶层 `JawOpen 0` 锁 `m_○ = 0`；`Jaw Open` 加合理死区 |
| 面捕闭眼始终留缝（但抚摸闭眼正常） | ① 默认表情驱合并形态键（`open`/`open2`/`zito2`/`tare2`），FT 只清零拆分 `*_L/*_R`；② 仅按顶点差推算最小权重（如 `17`）仍不足 | ① 拆分 `*_L/*_R` 并同步校准 Neutral/Wide clip；② 对齐现有闭眼表情（如 `Chibi_mao_nagomi 1.anim`：`blink2_L/R = 42, tare_L/R = 82.1`；同步眼皮 `eyelid_l_up=100, eyelid_l_up2=100`） |
| 抚摸/触碰时面捕高频闪烁（30Hz/60Hz 来回跳） | `PauseCtrl` 进入条件（如 `Chibi_GestureActive` / `Hyozyo` / `BlinkCtrlMouthReset` / `HeadContactNadeNade`）与退出条件不对称 | **对称退出不变量**：`FT_Paused → FT_Normal` 必须是**全部**进入条件的严格逻辑反（`hasExitTime=False, duration=0`）；Contact / Mouth1 补零延迟 `Exit` |
| 面捕说话时嘴巴张不大 | `Jaw Open` 死区过大（`0.18 → 0.80` 吃掉正常说话 `0.20~0.50`）+ Q 版缩脸形态键压缩下唇行程 | 下调阈值至 `0.13 → 0.58`，在 BlendTree `JawOpen 1` 加带门控的 `m_a` 增益（`JawOpen_Boost_TongueGate → MouthClosedGate → Curve`，保 `MouthClosed`/`TongueOut` 且 `m_o leak = 0.00`） |
| 残留 `Blink_Control_2` 或 `Blink Ctrl` 抢眼部跟踪 | 基础 FX 非真实 `AnimatorController` 导致 `ftSet` 无法按 `layersToDelete` 自动裁剪；手势松开时 `Blink Ctrl` 把眼睛设回 `Tracking` | 把基础 FX 转为真实 `AnimatorController` 副本；给 `Blink Ctrl` 加眼部跟踪防抢占门控 |
| Triturbo FT 构建报 `缺少必要的 Blendshape`，`InstallerMeshService` 返回 `State=Skip` | `ABFBlinkFixComponent` 预览态把 `Body.sharedMesh` 换成了内存代理 `Body (NDMF Preview)`（多出 `---Avatar Blink Fix---` 形状） | 临时暂停 ABF 预览恢复真实 FBX 网格 → 运行 `InstallerMeshService.Apply` 生成 BlendShare 资产 → 恢复 ABF 预览，并设 `fixFTBlendShapes = true` |
| 捏脸眼皮在面捕时被拉平或触发 ABF 黄警告 | ① `Reset_Eye_Upper/Lower_{Both,Left,Right}.anim` 与 `Reset_Mouth.anim` 含覆盖捏脸基线的曲线（如 `eyelid_tare1_L/R`、`mouth_small`）；② FaceEmo 生成的 `DEFAULT FACE` 烘进了基线形状 | ① 从对应 `Reset_*.anim`（含 `Left/Right` 与 `Mouth`）删掉冲突基线曲线；② 把关键眼皮形状 + `pupil_x` + `highlight_ALL_x` 加入 FaceEmo `AV3Setting.ExcludedBlendShapes` 并重跑 Apply |
| 混合模式（hybrid）下未装 UruBlink 仍每 5 秒自动眨眼 | `FaceEmo_FX.controller` 的 `BLINK` 层未读取 `FT/EyeTrackingEnabled` 与 `FT/ExpressionMode` | 按 §3 补门控（重跑 FaceEmo `Apply` 会覆盖此补丁） |

---

## 2. FermataFT 适配与校准规范（Mao / Chibi_Mao 实测）

1. **隔离控制器副本**：在 `<AvatarDir>/FT_Adapted/` 下复制独立 FX 副本（不动原版及另一体型角色），末尾追加 `FT_*_PauseCtrl` 层以保持原有层索引不变。
2. **对称退出不变量**：每次往 `FT_Normal → FT_Paused` 新增触发条件（如新增 `HeadContactNadeNade > 0.001` 或 `BlinkCtrlMouthReset == true`），同一轮必须在 `FT_Paused → FT_Normal` 同步写入其逻辑反条件，并设 `hasExitTime = false`、`duration = 0`。
3. **跨菜单零 bit 同步开关**：在 `FermataFT_Menu.asset` 等子菜单添加镜像开关（如 `摸头互动`）时，直接复用已有参数（如 `Nade`）与图标，实现双向状态同步且额外占用 **0 bit**。
4. **标准体型按需移植**：从 Chibi 移植到标准体型时逐项实测确认问题是否真实存在（例如标准 Mao 原版 `Blink_FT_Idle` 缺 `Head/gabu/sholder` 接触转移，补 `Contact_Exit` / `Mouth1_Exit` 零延迟退出即可，无需照搬 Chibi 的 `JawOpen` 增益）。
5. **换发型后的摸头耳动画与 BlendSet 检查**：
   - 检查新发型耳朵 PhysBone 是否 `isAnimated = true`（如 `Neko Tied Bob` 的 `ear.L`/`ear.R` 而非 `Earring.001`），按 MA `MergeArmature` 编译后路径（`Hair Root$<GUID>/ear.L`）核对动画曲线。
   - 若换发后无 `Other_ear` 网格触发 `已跳过 Blendshape Set：Ear Motion` 警告，禁用 `Eye Ear Motion (Blend Set)` 上的 `FaceTrackingBlendSetComponent`。

---

## 3. Triturbo FT + Avatar Blink Fix (ABF) + FaceEmo 联动链

1. **严禁随意移动的硬编码目录**：
   - `Assets/Suzuryg/FaceEmo/`：4 个编辑器类硬编码 `AutoBackup` / `Generated` / `Prefabs` / `Imported`。
   - `Assets/LEMONERU/Avatar Blink Fix/`：`LEMONERU.ABF.Core.dll` 硬编码 `Data` / `Animation`。
   - `Assets/Triturbo/Shinano_FT` **可移动**（如移到 `Assets/0.Rukani/5.Addon/Shinano_FT`），`m_AvatarAssetFolders` 仅作 `AddonDiscovery` 最后兜底目录搜索，迁移时一并更新保持一致。
2. **ABF 正确定位与关键开关**：ABF 本身用于修复捏脸后表情闭眼失效，保持启用；必须开启 `ABFBlinkFixComponent.fixFTBlendShapes = true`（定义于基类 `ABFFixComponentBase.cs`，**全局无命名空间**，反射须含继承字段，勿用 `BindingFlags.DeclaredOnly`）。
3. **FaceEmo 编程修改收尾**：
   - `AV3Setting.cs` 位于 `Packages/jp.suzuryg.face-emo/`，`InspectorView.cs` 每帧 `OnGUI` 调用 `_av3Setting.Update()` 且 `FxGenerator` 实时读取 `ExcludedBlendShapes`（无需强制重启窗口）；每次点「应用到角色」会在 `Assets/Suzuryg/FaceEmo/Generated/<yyyyMMdd_HHmmss>/` 新建控制器并替换旧组件。
   - 核对原表情槽是否漏导（如 `Shinano_FX_kisekae` 的 `Fist → Eye_close_1`）。
   - 批量出图目检闭眼格是否露出蓝色瞳孔细缝（配合定制眼贴图时尤为常见）。
4. **`FaceEmo_FX.controller` 混合模式防自动眨眼补丁**：
   - 新增参数：`FT/EyeTrackingEnabled`（Bool）、`FT/ExpressionMode`（Int；`0`=FT优先、`1`=混合、`2`=仅手势/表情、`3`=仅FT）。
   - `BLINK` 层 `ENABLE → DISABLE` 追加：`FT/EyeTrackingEnabled == true && FT/ExpressionMode != 2`。
   - `BLINK` 层 `DISABLE → ENABLE` 改为：`CN_BLINK_ENABLE == true && SYNC_CN_FORCE_BLINK_DISABLE == false && (FT/EyeTrackingEnabled == false || FT/ExpressionMode == 2)`。
   - **限制说明**：重新执行 FaceEmo `Apply` 会生成新的时间戳 `FaceEmo_FX.controller` 并替换旧组件（导致此控制器补丁失效）；在无实时 OSC 眼动数据的 `GestureManager` 中，眼睛切回 `Tracking` 后 VRChat 自带 `EyeLook` 随机眨眼仍可能触发。

---

## 4. Play Mode / GestureManager 逐帧验收方法

静帧截图与静态 YAML 无法发现 1 帧状态震荡，面捕与触碰修复必须做 **Play Mode 逐帧步进**：

1. **反射入口类型**（先判空并输出 `stage=` 日志，防 CodeDom 无行号 NRE 连环排查）：
   - `BlackStartX.GestureManager.Editor.Modules.Vrc3.ModuleVrc3`（`AvatarDescriptor`、`AvatarTools`、`OscModule`）
   - `BlackStartX.GestureManager.Data.ModuleBase`（`Avatar`、`AvatarAnimator`）
   - `Vrc3Param.Set(ModuleVrc3, Single/Boolean/Int32, Object)`、`FloatValue()`、`IntValue()`、`BoolValue()`、`SyncValue()`
   - 若 `GestureManager.Module == null`，先查角色名是否变成 `<Name> (Preprocess hooks failed)` 并立即读 Console（不要用固定 `3s/6s` 盲等定时器）。
2. **关键测试场景**：
   - 开关参数：`Toggle/EyeTracking`、`Toggle/LipTracking`、`Nade`、`HeadContactNadeNade`、`GestureExpressionsDisabled`、`GestureLeft`、`Hyozyo`、`v2/JawOpen`、`v2/EyeLidLeft/Right`、`v2/EyeLeftX`、`biteContact`、`shoulderContactL/R`、`gam`、`AFK`。
   - 连续调用 `PlayableGraph.Evaluate(0.0166f)` **25–30 帧**，统计目标层状态 `flips` 次数（目标 `0`）以及脸部全部 BlendShape 相邻帧最大跳变 `maxDelta`（稳态目标 `0.0000`）。
3. **退出 Play Mode 后才保存**：切勿在 Play Mode 中调用 Edit Mode 保存/场景 API（会抛 `InvalidOperationException`）或强行离屏渲染后直接判定 Console 异常（易现 `Invalid AABB` / `IsFinite` 噪音）；终检 Console 必须在 Edit Mode 进行。
