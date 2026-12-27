# Unity + VRChat 改模基础世界知识

当你对 Unity、VRChat SDK3、NDMF、Modular Avatar 或 lilToon 的底层机制不熟悉时，**先完整通读本文件**。理解这些原理可避免 90% 的“改了没生效 / 改坏别的角色 / 截图跟进游戏不一样”问题。

---

## 1. VRChat Avatar 的核心解剖结构

一个可上传到 VRChat 的角色根节点（GameObject）必含组件 `VRC.SDK3.Avatars.Components.VRCAvatarDescriptor`，其核心槽位决定角色的真实行为：

| 槽位 / 组件 | 作用 | 常见误区 |
| :--- | :--- | :--- |
| `VRCAvatarDescriptor.expressionsMenu` | 根表情轮盘资产（`VRCExpressionsMenu`），每页最多 **8 格** | 同一场景里多个同素体角色常常**共用同一个 `.asset`**，直接改会连累全部角色 |
| `VRCAvatarDescriptor.expressionParameters` | 同步参数表（`VRCExpressionParameters`），总预算 **256 bits**（Bool=1 bit，Int/Float=8 bits） | 参数超出 256 bits 会导致无法上传 VRChat |
| `VRCAvatarDescriptor.baseAnimationLayers` | 含 `Base / Additive / Gesture / Action / FX` 五层动画控制器；换装、表情、材质动画几乎全在 **FX** 层 | 场景里 `Animator.runtimeAnimatorController` 往往为空，真正生效的以 `VRCAvatarDescriptor` 与 MA 合并结果为准 |
| `SkinnedMeshRenderer`（SMR） | 绑定在 `Armature` 骨骼上的蒙皮网格（脸 `Body`、身体 `Body_base`、衣服、鞋、头发） | 一个 SMR 可有多个 **Submesh**（对应 `sharedMaterials[0..N]`）；反过来，**多个 SMR 也可以共用同一张贴图与材质**（例如鞋子和堆堆袜共用 `Shoes.png`） |
| `VRCPhysBone` / `Collider` | 头发、裙摆、尾巴、胸部的物理晃动与碰撞体 | 随便移动衣服/尾巴 GameObject 层级会破坏骨骼绑定与约束路径 |

---

## 2. 编辑器场景（Scene）≠ 最终上传效果：理解 NDMF 与 Modular Avatar

现代日系 VRChat 改模几乎全面采用 **NDMF（Non-Destructive Modular Framework，非破坏性构建框架）** + **Modular Avatar（MA）**：

- **核心原理**：在 Unity 编辑器里，衣服、头发、插件（`Light Limit Changer`、`Dynamic Gesture`、`KawaiiPosing`、`Fuka 抚摸系统`、`FaceReach`）都以**独立子物体**形式挂在角色下面，彼此互不破坏；只有在 **进入 Play Mode 或点击上传 VRChat** 的瞬间，NDMF 才在后台复制一份角色并按管线顺序自动合并骨骼（`MergeArmature` / `BoneProxy`）、合并动画层（`MergeAnimator`）、合并参数（`Parameters`）、合并菜单（`MenuInstaller`）并生成光照控制动画。
- **因此会产生 3 个新手必踩的认知陷阱**：
  1. **编辑器里关闭的衣服，进游戏却穿着**：因为 MA 的 `ModularAvatarObjectToggle` + `ModularAvatarMenuItem(isDefault = true)` 会在运行时自动把默认套装设为激活（例如 `MellowKnit_Shinano 01` 在 Scene 层级里 `activeSelf=false`，但运行时默认显示）。**用代码离屏截全身图时，必须先临时激活该默认套装，拍完在 `finally` 里还原！**
  2. **编辑器里看不到插件菜单内容**：`Light Limit Changer`、`Dynamic Gesture`、`KawaiiPosing` 的完整菜单是在 NDMF 构建阶段动态生成的。想确认真实菜单结构，**必须在内存临时副本上跑一次 NDMF 构建**（见 `scripts/dump_ndmf_menu.cs`），绝不能只看 Inspector 静态列表。
  3. **删衣服只删物体不删开关 = 僵尸开关**：把旧衣服删掉后，原 MA 菜单里的 `ModularAvatarObjectToggle` 仍然留着，或者因为复制角色导致 `targetObject` 跨角色指向了场景里**另一个角色或场景根目录的同名物体**，从而把别人的菜单硬拽进来！

---

## 3. Unity 坐标系、UV 空间与色彩空间

### 3.1 UV 坐标与图片像素坐标（最容易上下颠倒！）
- **Unity 纹理 UV 原点在左下角**：`u ∈ [0, 1]` 从左到右，`v ∈ [0, 1]` **从下到上**。
- **常规 PNG / 图像软件原点在左上角**：`x = u * (W - 1)`，**`imgY = (1 - v) * (H - 1)`**。
- **注意 Unity `Texture2D.GetPixels32()`**：返回的一维数组按 **从底行到顶行（`py = 0` 是图底部，与 `uv.y` 同向）** 排列；而 `System.Drawing.Bitmap`（GDI+）按 **从顶行到底行（`y = 0` 是图顶部）** 排列！混用时务必核对 Y 方向。

### 3.2 Linear 色彩空间与 TextureImporter 管线
- VRChat 工程固定使用 **Linear 色彩空间**：
  - **颜色贴图**（反照率 `_MainTex`、MatCap）：`sRGBTexture = true`。
  - **数据/遮罩/法线贴图**（阴影遮罩、AO 遮罩、金属光滑度、法线 `_BumpMap`）：**`sRGBTexture = false`**（否则 Unity 会做错误的 gamma 解码导致遮罩发亮/接缝错位）。
- **读原图不要走 Unity 已压缩贴图**：Unity 导入后的 `Texture2D` 已受 `maxTextureSize` 与压缩格式（如 DXT1 5:6:5 块压缩）劣化。任何像素级编辑或诊断，都应**直接从磁盘读原始 PNG**（`File.ReadAllBytes` + `ImageConversion.LoadImage`）。
- **压缩格式常识**：
  - `DXT1 / DXT5`（Normal Quality）：RGB 仅 5:6:5 bit，在平滑皮肤渐变和遮罩上必然产生**方块马赛克与色带**，就算把尺寸从 1024 拉到 2048 也只是把粗马赛克变细。
  - `BC7`（`TextureImporterCompression.CompressedHQ`）：8 bpp 高质量压缩，彻底消除皮肤与渐变色带（2048 BC7 ≈ 4MB 显存）。
  - **VRChat 模型贴图（含新生成发色/眼部/妆容图）**：必须开启 `mipmapEnabled = true` 与 **`streamingMipmaps = true`**（否则触发 VRCSDK/NDMF 校验报错）。
  - **VRChat 轮盘图标**：`256×256`、`alphaIsTransparency = true`、**`mipmapEnabled = false`**、**`streamingMipmaps = false`**、`wrapMode = Clamp`、`CompressedHQ`。

---

## 4. lilToon 着色器快速心智模型

日系 VRChat 模型 95% 以上使用 **lilToon**（`lilToon` / `Hidden/lilToonOutline` 等变体共享同一套 500+ 属性名）。最终屏幕颜色由以下管线逐层叠加：

```text
主贴图 (_MainTex × _Color)
  × 环境光/方向光（受 _LightMinLimit / _LightMaxLimit / _LightDirectionOverride 约束）
  → 卡通阴影层 (_UseShadow, _ShadowColor, _Shadow2ndColor, _ShadowBorderMask)
  → 边缘阴影 (_UseRimShade, _RimShadeColor)
  → 物理/光泽反射 (_UseReflection, _Smoothness, _Metallic, _ReflectionColorTex)
  → MatCap 1 & 2 (_UseMatCap / _UseMatCap2nd, 叠加光泽或粉嫩透光质感)
  → 边缘光 (_UseRim, _RimColor, _RimColorTex)
  → 距离渐隐/变暗 (_DistanceFade, _DistanceFadeColor)
```

**核心直觉**：
- **色差/接缝往往不是主贴图色差**，而是两块相邻网格（如头 vs 脖子）在上面某一个中间层（阴影、RimShade、反射、MatCap、法线 2nd）开关不一致。
- **材质球属性在磁盘上被多个角色共享**：改 `.mat` 前必查场景引用，优先 `AssetDatabase.CopyAsset` 复制独立材质球再绑定到目标角色。

---

## 5. CodeDom C# 6 语法速查（防编译失败）

`MCP for Unity` 的 `execute_code` 默认走 **CodeDom C# 6** 且把输入包裹在方法体内部：

| ❌ 会导致编译报错 | ✅ 正确写法 |
| :--- | :--- |
| 顶部写 `using UnityEngine;` 或 `public class Foo {}` | 直接写语句，类型带完整命名空间（`UnityEngine.GameObject`） |
| 字符串插值 `$"val={x}"` | 字符串拼接 `"val=" + x` 或 `StringBuilder` |
| 局部函数 `void Walk(Transform t) {}` | 显式 `Stack<>` / `Queue<>` 循环遍历 |
| 变量命名为 `base` | 改用 `basePos` / `rootObj` |
| `UnityEngine.Animations.AnimatorController` | `UnityEditor.Animations.AnimatorController`（但 `AnimatorControllerParameterType` 与 **`AnimationClip`** 在 **`UnityEngine`**） |
| `EditorSceneManager` / `InternalEditorUtility` / `SerializedPropertyType` 找不到 | `UnityEditor.SceneManagement.EditorSceneManager`、`UnityEditorInternal.InternalEditorUtility`、**`UnityEditor.SerializedPropertyType`** |
| `var ad = UnityEditor.AssetDatabase;`、`var x = voidMethod();` | 直接写完整类型名；不把 `void` 赋给 `var` |
| `if (!AssetDatabase.CreateFolder(...))` | 返回值是 `string` GUID（用 `string.IsNullOrEmpty(...)` 判断） |
| `go.GetComponents("CompName")` / `mesh.triangleCount` | `GetComponents(typeof(...))`；用 `mesh.triangles.Length / 3` |
| 子作用域重名变量 `sm`/`r` / 直接引用 `LEMONERU` 程序集 | 避免跨嵌套作用域复用单字母短变量名；未导出或受保护类型（如 `LEMONERU`、`NDMFPreview.TryGetOriginalObject`、`ErrorReport.Reports`）改用反射 |
| `System.IO.File.Delete(path)` / `AssetDatabase.DeleteAsset(path)` | 在 `execute_code` 外改用 MCP 原生 `manage_asset(action="delete")`（默认安全策略会同时拦截两者） |
| Play Mode 下调保存/编辑场景 API 报 `InvalidOperationException` | 场景保存与 Edit Mode 查询统一在退出 Play Mode 后执行 |
| `rt.Release()` 报 `RenderTexture.active` 警告 | 先设 `cam.targetTexture = null` 且 `if (RenderTexture.active == rt) RenderTexture.active = null;` |
| CodeDom 运行时 `NullReferenceException` 无行号 | 加 `stage=` 进度日志与显式判空（尤其反射 `GestureManager`/`ModuleVrc3` 与读 `SerializedObject` 前） |
