---
name: vrc-unity-core
description: Unity + MCP VRChat 改模共享底座与安全护栏：资产隔离、单份备份、CodeDom C# 6、NDMF 编译态真账、冷启动 Play Mode、离屏相机、Console/保存收尾门禁，以及插件目录搬家与 WD 规则。
---

# VRChat Unity + MCP 共享底座与安全护栏

本技能是全部 Unity VRChat 技能（`vrc-fitting-and-physics`、`vrc-face-and-expressions`、`vrc-shading-and-color`、`vrc-menu-and-params`、`vrc-texture-opt`）的**共享运行时与安全门禁单一事实源**。专项业务按任务路由到对应技能，底座约束统一遵从本页。

## 按需加载的参考与脚本

- **Unity/VRChat 解剖、NDMF/MA 机制、线性色彩与贴图导入、CodeDom C# 6 与 Play Mode/GestureManager 驱动** → 读 [`references/unity-vrc-fundamentals.md`](references/unity-vrc-fundamentals.md)
- **插件目录硬编码搬家红线、Edit Mode 着色器盲区与手部/抚摸插件 Write Defaults (WD) 兼容表** → 读 [`references/plugins-and-wd.md`](references/plugins-and-wd.md)
- **一键扫描激活角色、共享资产冲突与 MA/插件菜单** → 运行 [`scripts/inspect_avatar_assets.cs`](scripts/inspect_avatar_assets.cs)
- **离屏抓拍正/背/头三视图（`try/finally` 自动临时开启默认 MA 服装并还原）** → 运行 [`scripts/capture_avatar_views.cs`](scripts/capture_avatar_views.cs)

---

## 四步通用改模闭环（所有 Unity 专项技能共享）

### 第 1 步：核对目标、资产隔离与单份备份
1. 首次写入前先打印 `Application.dataPath` 并按 `VRCAvatarDescriptor` 定位 **Active Avatar**（未激活角色通过 `EditorSceneManager.GetActiveScene().GetRootGameObjects()` 遍历查找）。
2. 执行 **Asset Isolation**：凡被同场景其他角色共用的 `.mat` / `.png` / `.mesh` / `VRCExpressionsMenu` / `VRCExpressionParameters`，先 `AssetDatabase.CopyAsset` 复制为当前角色独立副本再编辑（除非用户明确批准原地改）。
3. 将改动前 `.unity` 场景与涉及原资产保留 **Single Backup** 至工程根目录 `_存档\<YYYYMMDD>_<阶段>\`（置于 `Assets\` 外，仅留此一份）。

**完成判据**：目标工程、Active Avatar、共享冲突与单份备份全部落账。

### 第 2 步：实测事实（先量化，再动笔）
- 通过 `SerializedObject`、网格/UV 磁盘采样或内存 NDMF 编译读取 **Compiled Truth**；需要用户拍板的主观方案，先在 `try/finally` 或工程外 `_预览输出\<任务>\` 出零污染对比板，确认后再落盘。

**完成判据**：目标路径、依赖与约束均由实测确认，开放设计已获拍板。

### 第 3 步：精确落地与导入同步
- 序列化写入后立即调用 `SerializedObject.ApplyModifiedPropertiesWithoutUndo()` 与 `EditorUtility.SetDirty(obj)`；修改场景中预制件实例属性后同步调用 `PrefabUtility.RecordPrefabInstancePropertyModifications(comp)`。
- 新增/重写模型贴图同步 `TextureImporter`（含 `mipmapEnabled = true`、`streamingMipmaps = true`）并 `SaveAndReimport()`；轮盘 UI 图标反之设 `mipmapEnabled = false`、`streamingMipmaps = false`、`Clamp`、`CompressedHQ`；导入 `.unitypackage` 后先 `AssetDatabase.Refresh()` 再绑贴图。

**完成判据**：改动落盘且导入设置回读命中。

### 第 4 步：收尾门禁（Closing Gate）
1. **视觉目检**：渲染近景/全身验收图至 `_预览输出\<任务>\`，用 `read_file` 亲眼核查后交付。
2. **退出 Play Mode 后再验 Console 与保存**：对比基线确认 0 新增 Error/Warning（已知基线噪音见 [`references/unity-vrc-fundamentals.md`](references/unity-vrc-fundamentals.md) §6），对未应改动的共享原文件做 SHA256 一致性校验，最后执行 `AssetDatabase.SaveAssets()` 与 `EditorSceneManager.SaveScene(scene)`（断言 `isDirty == false`）。

**完成判据**：目检通过、共享原文件 SHA256 一致、Console 零新增报错、场景已保存（`isDirty == false`）。

---

## 高频工具硬约束速查

- **资产删除与保 GUID 原地覆写**：使用 `manage_asset(action="delete")` 删除 Unity 资产（`execute_code` 安全策略会拦截 `File.Delete` 与 `AssetDatabase.DeleteAsset`）；更新已有 `.asset`（如 `Mesh` / `Avatar`）优先调用 `existingMesh.Clear()` 后回填或 `EditorUtility.CopySerialized` 原地覆写，保住全部 Prefab 的 GUID 引用。
- **活体动画采样禁令**：采样表情/动作动画只在 Play Mode 或 `try/finally` 销毁的临时克隆体上执行，避免在 Edit Mode 直接对场景活体调用 `clip.SampleAnimation` 导致骨架被压成蹲姿触发 VRChat 最小肩高拦截（`0.20 m`）。
- **单次单副本 NDMF 审计**：每次 `execute_code` 仅对 1 个临时克隆体执行 `AvatarProcessor.ProcessAvatar`（防 30s MCP 超时遗留克隆体），销毁副本后再单独保存场景。
- **离屏相机与 `RenderTexture` 卫生**：机位以 `avatar.transform.position` 与 `HumanBodyBones.Head` 计算（避开辅助体撑大 `Renderer.bounds`）；抓拍前在 `try/finally` 中暂隐除目标角色与含 `Light` 根物体外的其余激活根节点防同原点遮挡；销毁 `RenderTexture` 前先置 `cam.targetTexture = null` 且若 `RenderTexture.active == rt` 先置 `null`。
- **修改与执行串行**：编辑 `.cs` / `.py` 后待写盘完成再执行，改场景状态（`execute_code`）与切换 Play Mode（`manage_editor(play/stop)`）同样串行避免竞态；改 `.cs`/`.hlsl` 并 `refresh_unity(compile="request")` 后预留 18–26s WebSocket 自动重连；PowerShell 5.1 用 `;` 串联、含方括号路径加 `-LiteralPath`、多行 Python 落盘 `.py` 执行、含中文的 `.ps1` 保存为 UTF-8 BOM。
- **MCP 自动启动**：在 Unity `EditorPrefs` 设 `MCPForUnity.AutoStartOnLoad`、`UseHttpTransport`、`HttpServerLaunchConfirmed`、`AutoRegisterEnabled` 均为 `true`。
