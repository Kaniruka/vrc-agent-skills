# Unity + VRChat 底层机制、CodeDom C# 6 与 Play Mode 驱动规范

本页为 `vrc-unity-core` 提供 Unity 2022.3 LTS / VRChat SDK3 / NDMF / Modular Avatar / CodeDom C# 6 与 Play Mode 的完整底层参考。

---

## 1. VRChat Avatar 核心解剖结构

可上传至 VRChat 的角色根节点必含 `VRC.SDK3.Avatars.Components.VRCAvatarDescriptor`：

| 槽位 / 组件 | 作用 | 关键注意事项 |
| :--- | :--- | :--- |
| `expressionsMenu` | 根表情轮盘资产（每页最多 **8 格**） | 同场景多角色常共用同一 `.asset`，修改前先 `CopyAsset` 隔离 |
| `expressionParameters` | 同步参数表（总预算 **256 bits**；Bool=1，Int/Float=默认 8，新版 SDK 支持自定义 2–8 bits，`localOnly`=0） | 超 256 bits 会直接阻断上传 |
| `baseAnimationLayers` | `Base / Additive / Gesture / Action / FX` 五层控制器；换装、表情、材质动画几乎全在 **FX** | 场景 `Animator.runtimeAnimatorController` 常为空，以 Descriptor 与 MA 合并结果为准 |
| `SkinnedMeshRenderer`（SMR） | 蒙皮网格（脸/身体/衣/鞋/发） | 单个 SMR 可有多个 Submesh；多个 SMR 也常共用同一贴图与材质 |
| `VRCPhysBone` / `Collider` | 头发、裙摆、尾巴、胸部物理与碰撞体 | 移动节点层级会破坏骨骼绑定与约束路径 |

---

## 2. Compiled Truth：编辑器场景 ≠ 最终上传效果

现代 VRChat 角色依赖 **NDMF** + **Modular Avatar (MA)** + **AAO** 在 Play Mode 或上传瞬间对角色克隆体执行非破坏编译：

1. **默认开启的隐藏衣服**：场景中 `activeSelf = false` 的衣装常由 `MA ObjectToggle` + `isDefault = true` 在运行时点亮；离屏拍全身图前先在 `try/finally` 中临时激活默认套装。
2. **动态生成的插件菜单**：`Light Limit Changer`、`Dynamic Gesture`、`KawaiiPosing`、`lilycalInventory` 的真实轮盘仅在 NDMF 编译态完整可见；需在纯内存临时克隆体上执行 `nadena.dev.ndmf.AvatarProcessor.ProcessAvatar(clone)` 并在 `finally` 销毁。
3. **只读内存编译会标脏场景**：调用 `AvatarProcessor.ProcessAvatar` 即使零写入资产，Unity 也可能把当前场景标记为 `isDirty = true`；纯审计回合结束前提醒或保持未保存状态。
4. **自定义 NDMF 插件安全守则**：
   - NDMF 将临时构建资产保存在 `Packages/nadena.dev.ndmf/__Generated/...`，因此 `AssetDatabase.Contains(obj)` 对临时克隆也返回 `true`；判断非破坏临时对象一律使用 **`ctx.AssetSaver.IsTemporaryAsset(obj)`**。
   - 重建 Humanoid 骨架调用 `AvatarBuilder.BuildHumanAvatar` 时，确保传入的根名与 `HumanDescription.skeleton[0].name` 一致，否则改名后的副本角色（如 `MANUKA_Fengtang`）会回退旧骨架描述并出告警。
   - 中和某条 FX 层（如锁定胸围）时，将层 `defaultWeight = 0` 并清空 `state.motion`，保留层槽位本身不删除，保证后续所有 `VRCAnimatorLayerControl` 的层索引零错位。

---

## 3. Unity 坐标系、UV 空间与色彩空间

- **UV 与图像 Y 轴**：Unity UV 原点在左下角（`v` 向上），`Texture2D.GetPixels32()` 从底行到顶行；常规 PNG / PIL / GDI+ 原点在左上角（`imgY = (1 - v) * (H - 1)`）。
- **Linear 色彩空间**：颜色贴图（`_MainTex`、MatCap）设 `sRGBTexture = true`；数据/遮罩/法线（AO、Metallic、Smoothness、`_BumpMap`）设 `sRGBTexture = false`（改动作者原包遮罩前先核对原 `.meta`）。
- **像素采样读磁盘原图**：始终用 `File.ReadAllBytes` + `ImageConversion.LoadImage` 直接读源 PNG，避免读取 Unity 已降尺/DXT 块压缩后的贴图。
- **贴图导入规范**：
  - 模型贴图：`mipmapEnabled = true`、`streamingMipmaps = true`；平滑渐变/带 Alpha 遮罩用 `CompressedHQ (BC7)` 并关闭 Crunch，实测 0% Alpha 的不透明贴图可设 `alphaSource = None` + `DXT1`。
  - 轮盘 UI 图标：`256×256`、`alphaIsTransparency = true`、`mipmapEnabled = false`、`streamingMipmaps = false`、`wrapMode = Clamp`、`CompressedHQ`。

---

## 4. CodeDom C# 6 语法与 MCP 避坑速查

`unityMCP` 的 `execute_code` 必传 `action="execute"`，代码作为方法体运行在 **CodeDom C# 6** 中：

| 常见坑 | 正向写法 |
| :--- | :--- |
| 写顶层 `using` / `class` 或 C# 7+ 局部函数 | 直接写方法体，类型带完整命名空间；递归改用显式 `Stack<>`/`Queue<>` 或 `System.Action<>` |
| 字符串插值 `$"..."` 或 `StringBuilder.AppendFormat` 括号错配触发 `FormatException` | 优先用 `+` 拼接或 `StringBuilder.Append(...)` 分段拼接；避免在格式化串里混写字面 `{`/`}` |
| `base` 作变量名 / 嵌套作用域复用单字母变量 `r` / `System.Tuple` | 改用 `basePos` / `rootObj` 及具名变量 |
| 命名空间混淆：`AnimatorController` / `SerializedPropertyType` / `EditorSceneManager` | `UnityEditor.Animations.AnimatorController`、`UnityEditor.SerializedPropertyType`、`UnityEditor.SceneManagement.EditorSceneManager`；但 `AnimationClip` 与 `AnimatorControllerParameterType` 在 `UnityEngine` |
| `UnityEngine.Object` 冲突 / `AssetDatabase.CreateFolder` 返回值 | 显式限定 `UnityEngine.Object.Instantiate` / `DestroyImmediate`；`CreateFolder` 返回 GUID 字符串，用 `string.IsNullOrEmpty` 判定 |
| `go.GetComponents("Name")` / `mesh.triangleCount` / 受保护程序集 | 用 `GetComponents(typeof(...))`、`mesh.triangles.Length / 3`；`LEMONERU`、`NDMFPreview`、`ErrorReport` 等走反射（`BindingFlags` 包含继承成员，慎用 `DeclaredOnly`） |
| 访问 `SkeletonBone.parentName` | `internal` 属性不可访问，从 FBX `Transform.parent` 读取层级 |
| `AssetDatabase.DeleteAsset` / `File.Delete` 被安全策略拦截 | 改用 MCP 原生 `manage_asset(action="delete")` |
| `refresh_unity` 传未定义参数如 `force_refresh` | 仅使用标准 schema 参数（`refresh_unity(compile="request")` 等） |
| `while (true)` 触发 `Blocked pattern detected` 安全拦截 | 改用有界 `for (int i = 0; i < N; i++)` 循环 |
| `FindAssets("")` 逐个读全工程文本或返回体过大导致超时/静默失败 | 用 `AssetDatabase.GetDependencies(path, true)` 定点查依赖（覆盖 UPM 包），只返回精简摘要 |
| 修改 `.cs` 后在同一段 `execute_code` 中调 `AssetDatabase.Refresh()` 再续跑逻辑 | C# 域重载会中断本次 MCP 返回；先单独刷新并等待编译重连，再执行后续代码 |
| `Type.GetType("nadena.dev.modular_avatar.core.ModularAvatarParameters, nadena.dev.modular-avatar")` 返回 `null` | 真实程序集名含 `.core`（`nadena.dev.modular-avatar.core`），优先用 `go.GetComponent("全限定名")` 或遍历 `AppDomain` 程序集 |
| CodeDom 运行时异常无行号 | 长脚本打印 `stage=` 进度日志并在访问 `SerializedObject` / 反射字段前显式判空 |

---

## 5. Cold-Start Play Mode 与 GestureManager 驱动范式

1. **进入与唤醒**：调用 `manage_editor(action="play")` 进入 Play Mode；下一轮执行 `UnityEditor.Selection.activeGameObject = UnityEngine.GameObject.Find("GestureManager");` 唤醒 Inspector 挂载 `ModuleVrc3`（若 `Module == null`，先查角色名是否变为 `<Name> (Preprocess hooks failed)` 并立即读 Console）。
2. **触发参数与帧步进**：
   ```csharp
   var gm = UnityEngine.GameObject.Find("GestureManager").GetComponent("BlackStartX.GestureManager.GestureManager");
   var mod = gm.GetType().GetField("Module").GetValue(gm);
   var pDict = mod.GetType().GetField("Params").GetValue(mod) as System.Collections.IDictionary;
   var setM = pDict["Seated"].GetType().GetMethod("Set", new System.Type[] { mod.GetType(), typeof(bool), typeof(object) });
   setM.Invoke(pDict["Seated"], new object[] { mod, true, null });
   ```
   触发参数后等待下一个 Editor 帧（下一次工具调用）让 Animator 与 `VRCPhysBoneManager` 稳定，或在逐帧验收中连续调用 `PlayableGraph.Evaluate(0.0166f)` 25–30 帧。
3. **AAO 重命名匹配**：AAO 编译后会为合并后的骨骼与 SMR 附加 `$<guid>` 后缀，查找运行时节点用 `.Contains("FT_Dress_L0_03")` 而非精确 `==`。
4. **Edit Mode 与 Play Mode 隔离**：退出 Play Mode 后再保存场景或查询 Console；修改 Prefab 后在读取 Edit Mode 预览前间隔 1 次工具调用让 NDMF Preview 刷新代理网格。

---

## 6. 已知 Unity Console 基线噪音清单

终检 Console 时按开工前基线做 diff，以下为常见工程既有噪音（不计入本次新增报错）：
- `ProxyObjectController.cs:153`、禁用 `AudioSource` 警告、`AAO` 新版本更新提示、`Curl error 42/56`、`ListenerSet.cs:89 ArgumentNullException: key`、`'.' is not allowed in State name`、`OverrideTemporaryDirectoryScope(null)` 遇 `lilycalInventory` 抛出的 6 条 `Cloner.cs:27 sameAssetFile`。
