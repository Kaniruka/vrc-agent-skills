# 捏脸与 FX / 面捕 / Avatar Blink Fix / FaceEmo 协同安全

本页只收敛**捏脸改常驻 BlendShape 时**的防覆盖与回归检查。深度面捕闪烁、张嘴死区、混合模式自动眨眼补丁与 `GestureManager` 逐帧步进见单一事实源：[`../../vrc-avatar-editing/references/face-tracking-and-expressions.md`](../../vrc-avatar-editing/references/face-tracking-and-expressions.md)。

---

## 1. 症状 → 根因 → 解法

| 症状 | 根因 | 解法 |
| :--- | :--- | :--- |
| 捏完进游戏眼型或嘴型被拉回原版 | 所改形状被 `FX`、`FaceEmo DEFAULT FACE` 或 `Triturbo FT` 重置动画（`Reset_Eye_*_{Both,Left,Right}.anim` 与 **`Reset_Mouth.anim`**）烘进关键帧 | 运行 `scan_face_blendshapes.cs` 避开 `ANIMATED_LOCKED`；确需修改基线眼皮/嘴部形状时同步按 §2 加入排除名单并清理对应 `Reset_*.anim` 曲线 |
| 捏脸后眨眼/闭眼留缝或眼皮穿模 | 捏脸压扁了上/下眼睑开合基准，`ABF` 尚未同步重算或未勾 `fixFTBlendShapes` | 保持启用 `Avatar Blink Fix` 并确认 **`ABFBlinkFixComponent.fixFTBlendShapes = true`**（定义于全局无命名空间基类 `ABFFixComponentBase.cs`，反射须含继承字段，勿用 `BindingFlags.DeclaredOnly`） |
| 眼中浮现浅灰椭圆或多余 3D 高光 | 定制眼贴图已画瞳孔/高光，但 `pupil_x` / `highlight_ALL_x` 仍为 `0` | 保持眼包说明书要求的常驻锁定项不变（如 `Berrixy`：`pupil_x = 100`；`Lumiere Ciel Drops`：`pupil_x = 100` + `highlight_ALL_x = 100`） |
| 3/4 侧面看下巴折角、睫毛飘离或刘海扎眼 | 仅看正脸预览，忽略 `contour` / `jaw` / `eyelid` 叠满后的纵深位移 | 预览画廊每款必须同时渲染 **正脸 + 3/4 侧**，出现穿模立刻回调该域幅度 |
| 在 Edit Mode 改 BlendShape 后离屏渲染画面毫无变化 | Edit Mode 预览态可能未同步刷新蒙皮顶点 | 改完调用 `BakeMesh(bakedMesh, true)`（Unity 官方 2022.3 API：强制 CPU 蒙皮快照，即使 `updateWhenOffscreen = false` 也生效）挂到临时 `MeshRenderer` 离屏拍摄，拍完在 `finally` 还原权重并销毁临时对象 |

---

## 2. 涉及基线眼皮 / 嘴部形状时的三项防覆盖检查

仅当本次捏脸修改了会被表情/面捕系统触碰的基线形状（或新装/重跑 `FaceEmo` / `Triturbo FT` / `ABF`）时执行：

1. **`FaceEmo` 排除清单**：将关键基线眼皮形状及 `pupil_x` / `highlight_ALL_x` 加入 `AV3Setting.ExcludedBlendShapes`（`Packages/jp.suzuryg.face-emo/`；`InspectorView.cs` 每帧 `OnGUI` 调用 `_av3Setting.Update()`，`FxGenerator` 实时直读无需重启窗口）。重跑「应用到角色」会在 `Assets/Suzuryg/FaceEmo/Generated/<yyyyMMdd_HHmmss>/` 新建 `FaceEmo_FX.controller` 并替换旧组件（**注**：若此前打过 `BLINK` 层混合模式补丁，重跑 Apply 后需重新打补丁）。
2. **`Triturbo FT` 全部重置动画**：检查 **`Reset_Eye_Upper_{Both,Left,Right}.anim`**、**`Reset_Eye_Lower_{Both,Left,Right}.anim`** 与 **`Reset_Mouth.anim`** 是否包含覆盖捏脸基线的曲线（实测 `Left/Right` 单独含 `eyelid_tare1_L/R`、`eyelid_under_down_L/R`、`eyelid_under_tare_L/R`，`Reset_Mouth.anim` 含 `mouth_small`）；有则剔除。构建提示缺少 BlendShape 时按 `face-tracking-and-expressions.md` §1 临时暂停 ABF 预览后 `Apply`。
3. **`Avatar Blink Fix`（ABF）**：保留启用并核对基类 `ABFFixComponentBase.fixFTBlendShapes = true`；`Assets/LEMONERU/Avatar Blink Fix/` 与 `Assets/Suzuryg/FaceEmo/` 属硬编码目录，保持原位不动。

---

## 3. 捏脸后闭眼与表情快检

对用户已选定方案，落盘前（或落盘后）建议顺手验证：
- **常态正脸 + 3/4 侧**（确认与画廊一致）；
- **既有闭眼 / 微笑动画关键帧**（如无 `ABF` 则检查睫毛与虹膜是否穿出，装了定制眼包尤其注意闭眼细缝是否露色）。
