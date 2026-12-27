# 面捕（FermataFT / Triturbo FT）、ABF、FaceEmo 与抚摸/表情排坑

本页是面捕兼容、捏脸后眨眼/闭眼防覆盖、抚摸碰撞体与表情动画时长一致化的单一事实源。Play Mode / GestureManager 通用反射入口见 [`../../vrc-unity-core/references/unity-vrc-fundamentals.md`](../../vrc-unity-core/references/unity-vrc-fundamentals.md) §5。

---

## 1. 症状 → 根因 → 解法速查表

| 症状 | 真正根因 | 正向解法 |
| :--- | :--- | :--- |
| 捏完进游戏眼型被拉回原版（装了 ABF 也没用） | `ABF` 只修正眨眼/闭眼形状，**不会阻止** FX / FaceEmo / Triturbo FT 表情动画把 `eye_big` / `open2` 等常量曲线拉回原版 | 优先捏 `SCULPT_SAFE`；确需改基线眼皮/嘴型时同步更新角色专用 `.anim` 常量曲线、加入 `FaceEmo` 排除表并清除 `Reset_Eye_*_{Both,Left,Right}.anim` 与 `Reset_Mouth.anim` 冲突曲线 |
| 装完 `ABF` 后 `nagomi 1` 等闭眼表情反而畸变崩坏 | 套用了预设全量 `replaceShapeNames`（如 `mao.json` 28 项），而这些表情动画本身已清零 `open/open2/open3`，触发**双重扣减** | 仅将 0 动画曲线冲突的原生目标（如 **`replaceShapeNames = ["vrc.Blink"]`**）交给 ABF 修正，并保留 `fixFTBlendShapes = true` |
| `FermataFT` 构建后闭眼过头、睫毛埋进下眼皮 | `FermataFT` 构建期已注入真实 `EyeClosed*` / `EyeClosedJoyful*` 形态键单独即可完美闭眼，与适配动画里残留的 `blink2_L/R`（15/42）和 `smile_L/R`（10/25）叠加造成**双重闭合** | 在 Play Mode 实测 `AAOGeneratedMeshBody` 闭合度，把 `EyeClosed*_*.anim` 中多余的 `blink2_L/R` 与 `smile_L/R` 归零（保留 `tare_L/R` 与眼皮贴合键） |
| 开了「禁用手势表情」，手势仍与面捕叠加 | 变体角色额外挂的二次手势层（如 `LR Hand Face`）绕过 `GestureExpressionsDisabled` | 给该层转移补 `GestureExpressionsDisabled == false`，末尾追加 `PauseCtrl` 层驱动 `Eye/LipTracking_GestureControl = 1` |
| 非面捕玩家测试时手势表情全失效 | `FermataFT` 的 `GestureExpressionsDisabled` 默认 `True` 且 `Saved` | 提醒非面捕测试者在游戏内手动关闭一次「禁用手势表情」 |
| 常态嘴巴微张（如 `+7.73 mm`） | 默认表情驱 `m_○ = 100`，`MouthDefault` 仅在张颌/撅嘴时清零 | 面捕启用时切 `m_○ = 0` 版 `DefaultFace`，顶层 `JawOpen 0` 锁 `m_○ = 0` 并设合理死区 |
| 面捕闭眼留缝（但抚摸闭眼正常） | 默认表情驱合并键（`open/open2/zito2/tare2`）而 FT 仅清零拆分 `*_L/*_R`，或闭眼权重偏小 | 拆分 `*_L/*_R` 并校准 Neutral/Wide clip，对齐既有正常闭眼表情权重 |
| 抚摸/触碰时面捕 30Hz/60Hz 高频闪烁 | `PauseCtrl` 进入条件与退出条件不对称 | **对称退出不变量**：`FT_Paused → FT_Normal` 写入**全部**进入条件的严格逻辑反（`hasExitTime = false`, `duration = 0`），Contact/Mouth1 补零延迟退出 |
| 面捕说话张嘴小 | `Jaw Open` 死区过大（`0.18 → 0.80`）叠加 Q 版缩脸压缩下唇行程 | 下调死区至 `0.13 → 0.58`，在 `JawOpen 1` BlendTree 加带 `TongueGate`/`MouthClosedGate` 门控的 `m_a` 增益（`m_o leak = 0`） |
| 被抚摸无表情或极难触发 `Headpat End` | ① `allowSelf = false` 导致自摸无效；② 编译态 `HeadpatFloat`（Proximity）与 `HeadpatCancel`（Constant）球体重叠（如重叠 5.2 cm）；③ `Float > 0.9` 阈值半径小于 `End` 球心距；④ 猫耳动画指向 0 权重旧骨 | 计算 `BoneProxy` 缩放后的**编译态世界球体**，拉开 `Float` 与 `Cancel` 净间隙（`≥ +1.0 cm`），放宽 `Float → End` 阈值（如 `> 0.5`），按需开启 `allowSelf` 并核查耳骨真实权重路径 |
| 部分组合表情切换缓慢、与其余表情速度不统一 | 部分表情（如 `Eye_close_1/2.anim`）是 **`1.000s`** 渐变剪辑而非 **`0.000s` 瞬时姿态**，或 `Facial_Plus` 使用了 `5.0s–10.8s` `loop=True` 慢循环剪辑 | 将静态闭眼/组合表情改为 `0.000s` 瞬时姿态剪辑（必要时重跑 FaceEmo Apply），对动态循环剪辑按需统一 `speed` 或缩短时长 |
| `Triturbo FT` 报 `缺少必要的 Blendshape`（`State=Skip`） | `ABFBlinkFixComponent` 预览态把 `Body.sharedMesh` 换成了内存代理 `Body (NDMF Preview)` | 临时暂停 ABF 预览恢复真实 FBX 网格 → 运行 `InstallerMeshService.Apply` → 恢复 ABF 预览并设 `fixFTBlendShapes = true` |
| 混合模式（hybrid）下仍每 5 秒自动眨眼 | `FaceEmo_FX.controller` 的 `BLINK` 层未读 `FT/EyeTrackingEnabled` 与 `FT/ExpressionMode` | 按 §3 打门控补丁（重跑 FaceEmo Apply 会生成新控制器需重打） |

---

## 2. FermataFT 适配与校准规约

1. **隔离副本**：在 `<AvatarDir>/FT_Adapted/` 复制独立 FX 副本，末尾追加 `FT_*_PauseCtrl` 层保护原有层索引。
2. **对称退出不变量**：往 `FT_Normal → FT_Paused` 新增任一触发条件（如 `HeadContactNadeNade > 0.001`、`BlinkCtrlMouthReset == true`）时，同一轮在 `FT_Paused → FT_Normal` 写入严格逻辑反条件（`hasExitTime = false`, `duration = 0`）。
3. **跨菜单 0-bit 同步**：在 `FermataFT_Menu.asset` 加镜像开关（如 `摸头互动`）时直接复用已有参数（`Nade`）与图标。
4. **标准体型按需移植**：从 Chibi 迁回标准体型逐项实测是否真存在该问题（标准体型通常仅补 `Contact_Exit` / `Mouth1_Exit` 零延迟退出，不必照搬 `JawOpen` 增益）。
5. **换发型后检查**：核对新发型耳朵 PhysBone `isAnimated = true` 与 MA 编译路径（`Hair Root$<GUID>/ear.L`）；无 `Other_ear` 网格报跳过警告时禁用对应 `FaceTrackingBlendSetComponent`。

---

## 3. Triturbo FT + ABF + FaceEmo 联动细则

1. **硬编码目录保持原位**：`Assets/Suzuryg/FaceEmo/` 与 `Assets/LEMONERU/Avatar Blink Fix/` 均保留原路径（详查 `vrc-unity-core/references/plugins-and-wd.md`）。
2. **ABF 反射与精准配置**：`fixFTBlendShapes` 定义于全局无命名空间基类 `ABFFixComponentBase.cs`，反射时包含继承字段；为避免双重扣减，`replaceShapeNames` 仅填确认无表情曲线冲突的目标（如 `["vrc.Blink"]`）。
3. **`Triturbo FT` 全部重置动画**：完整核查 **`Reset_Eye_Upper_{Both,Left,Right}.anim`**、**`Reset_Eye_Lower_{Both,Left,Right}.anim`** 与 **`Reset_Mouth.anim`**（`Left/Right` 单独含 `eyelid_tare1_L/R`、`eyelid_under_down_L/R`、`eyelid_under_tare_L/R`，`Reset_Mouth.anim` 含 `mouth_small`），剔除与常驻捏脸冲突的曲线。
4. **FaceEmo 实时读取与混合模式补丁**：
   - `AV3Setting.ExcludedBlendShapes` 由 `FxGenerator` 实时读取；重跑「应用到角色」会在 `Assets/Suzuryg/FaceEmo/Generated/<yyyyMMdd_HHmmss>/` 生成新控制器并替换旧组件。
   - **混合模式防自动眨眼补丁**：新增 `FT/EyeTrackingEnabled`（Bool）与 `FT/ExpressionMode`（Int；`0`=FT 优先、`1`=混合、`2`=仅表情、`3`=仅 FT）；`BLINK` 层 `ENABLE → DISABLE` 追加 `FT/EyeTrackingEnabled == true && FT/ExpressionMode != 2`，`DISABLE → ENABLE` 改为 `CN_BLINK_ENABLE == true && SYNC_CN_FORCE_BLINK_DISABLE == false && (FT/EyeTrackingEnabled == false || FT/ExpressionMode == 2)`。

---

## 4. 逐帧验收纪律

- 表情/面捕/抚摸修复在 Play Mode 中通过 `GestureManager` 切换 `Toggle/EyeTracking`、`Toggle/LipTracking`、`Nade`、`HeadContactNadeNade`、`Exp+/HeadpatFloat`、`Exp+/HeadpatEnd`、`GestureExpressionsDisabled`、`GestureLeft`、`v2/JawOpen`、`v2/EyeLidLeft/Right`，连续 `PlayableGraph.Evaluate(0.0166f)` **25–30 帧**，断言目标层状态 `flips == 0` 且稳态 BlendShape 相邻帧 `maxDelta == 0.0000`。
- 始终在 Play Mode 或 `try/finally` 销毁的临时克隆体上测试动画，避免在 Edit Mode 直接对场景活体执行 `clip.SampleAnimation`。
