---
name: vrc-avatar-editing
description: >-
  Unity VRChat 角色改模（Avatar Editing）基础与跨插件工作流（MCP-for-Unity）。
  用于：模型结构排查与资产隔离、lilToon 皮肤/脖颈接缝与 Light Limit Changer 调优、
  MA/NDMF 菜单排布、LilyCalInventory 选型与插件搬家、面捕/ABF/FaceEmo 排坑，
  以及跨角色拆件制独立 MA Prefab 与离线打包 unitypackage。
  （显存优化→vrc-texture-opt，菜单汉化/图标→vrc-menu-localization，捏脸→vrc-face-sculpting，配色搭配→vrc-color-matching）
---

# VRChat Avatar 改模工作流（Unity + MCP）

面向 Unity（2022.3.22f1 / Built-in / Linear 色彩空间 / lilToon / Modular Avatar / NDMF）的 VRChat 改模标准闭环。通过本地 MCP HTTP 桥接执行 C# 代码并验收。

## 按需加载的知识库（只读当前任务命中的分支）

- **首次接手改模 / 不熟悉 Unity、VRChat SDK3、NDMF、MA、lilToon 基础概念** → 先读 [`references/unity-vrchat-fundamentals.md`](references/unity-vrchat-fundamentals.md)
- **皮肤质感（oishii_hada / lilToon）、脖颈接缝、360° 光照、`Light Limit Changer`、靠近变黑、马赛克** → 读 [`references/liltoon-skin-seams.md`](references/liltoon-skin-seams.md)
- **VRChat 表情轮盘菜单整理、Modular Avatar / NDMF 插件菜单挂载、僵尸开关清理** → 读 [`references/ma-ndmf-menus.md`](references/ma-ndmf-menus.md)
- **角色捏脸、6–12 种风格画廊与 ABF/FaceEmo 防覆盖** → 使用技能 `vrc-face-sculpting`
- **色调搭配、既有组合调色、纯黑底 MatCap、发尾渐变与共用贴图 UV 遮罩换色** → 使用技能 `vrc-color-matching`
- **自定义 AI Q 版菜单图标生成/抠图/防白晕** → 使用技能 `vrc-ai-image-generation`（Unity 3 视图采集用 `scripts/capture_avatar_views.cs`，绑定槽位见 `vrc-menu-localization/references/naming-and-l10n-rules.md` §4.3）
- **菜单汉化（物体英文 / 菜单中文）、批量补齐缺失图标（零额度 3D 渲染 + 矢量 UI）、菜单资产归档到 Global/ExMenu** → 使用技能 `vrc-menu-localization`
- **贴图显存与材质槽位优化（档位降尺、ST 裁剪、UV 重排、单品合图、NDMF+AAO 真账）** → 使用技能 `vrc-texture-opt`
- **面捕（FermataFT / Triturbo FT）、Avatar Blink Fix、FaceEmo 联动排坑与 GestureManager 逐帧验收** → 读 [`references/face-tracking-and-expressions.md`](references/face-tracking-and-expressions.md)
- **插件安装、LilyCalInventory（`CostumeChanger` + `ItemToggler`）选型、硬编码搬家、手势包 WD 冲突与第三方衣发/眼妆排查** → 读 [`references/addon-install-and-li.md`](references/addon-install-and-li.md)
- **跨角色拆配件（如骨头尾巴/配饰/烟枪）、骨骼精简、单材质 MA Prefab 制作与离线打包 `.unitypackage`** → 读 [`references/part-extract-vram-prefab.md`](references/part-extract-vram-prefab.md)

## 可直接复用的校验与抓拍脚本（`scripts/`）

- [`scripts/inspect_avatar_assets.cs`](scripts/inspect_avatar_assets.cs)：一键扫描当前激活角色的 `VRCAvatarDescriptor`、场景内共享资产冲突与全部 MA/插件菜单组件。
- [`scripts/dump_ndmf_menu.cs`](scripts/dump_ndmf_menu.cs)：纯内存（零磁盘副作用）执行 NDMF 编译并打印最终真实 VRChat 轮盘树与 256-bit 参数占用。
- [`scripts/capture_avatar_views.cs`](scripts/capture_avatar_views.cs)：离屏相机抓拍角色正面、背面、头部特写三视图（自动在 `try/finally` 中临时开启默认 MA 服装并完整还原）。
- [`scripts/audit_part_vram_uv.cs`](scripts/audit_part_vram_uv.cs)：只读审计目标部件的有效权重骨骼、UV 连通区域占比、材质显存及源 PNG 三角形内精确像素统计（识别纯白 Alpha/纯平法线/恒定遮罩）。
- [`scripts/export_unitypackage_offline.py`](scripts/export_unitypackage_offline.py)：离线无冲突打包标准 `.unitypackage`（零 Unity 编辑器调用，自动校验内部 `Assets/` GUID 完整性并排除 VPM `Packages/`）。

---

## 四步标准改模流程

### 第 1 步：隔离与备份（动任何资产前必做）
1. 通过 `VRCAvatarDescriptor` 定位当前激活角色根节点（同一场景常共存十几个不同变体角色，勿靠名字猜测）。
2. 检查目标材质球（`.mat`）、贴图（`.png`）或菜单资产（`VRCExpressionsMenu`）是否被场景中其他角色共用。**只要存在共用，必须先复制为当前角色独立副本**（如 `<原名>_oishii`），确保未激活的其他角色一字未改。
3. 将修改前的场景（`.unity`）、材质、菜单资产与贴图备份至目标工程根目录 `_存档\<YYYYMMDD>_<阶段>\`（单份备份，放在 `Assets\` 之外以避免触发 Unity 导入）。

**完成判据**：所有待改目标已确认隔离（或获用户明确批准原地改），且原始副本已在 `_存档` 中可查。

### 第 2 步：实测排查事实（拒绝靠肉眼或物体名猜测）
- 读序列化字段（`SerializedObject`）、网格 UV 岛分布或内存 NDMF 编译树，获取精确路径与状态。
- 涉及主观偏好或高成本改动（菜单分组、画风样例、多配色方案）时，先出低成本对比原型并让用户确认，再落盘修改正式资产。

**完成判据**：目标对象路径、引用有效性、共享冲突均已由 Unity 实测确认，开放设计项已获用户拍板。

### 第 3 步：按命中的分支参考执行修改
- 严格遵循对应 `references/*.md` 的参数表、属性路径与避坑规则。
- **每次改动后调用 `SerializedObject.ApplyModifiedPropertiesWithoutUndo()` 与 `EditorUtility.SetDirty(obj)`**；新增或重写模型贴图后立刻同步 `TextureImporter`（含 **`streamingMipmaps = true`**，UI 图标则关 mip 与 streaming）并 `SaveAndReimport()`；导 `.unitypackage` 后先 `AssetDatabase.Refresh()` 再绑贴图。

**完成判据**：目标改动完整落地，贴图导入设置（尺寸、BC7 压缩、sRGB/Mipmap/Alpha）全部对齐。

### 第 4 步：确定性验收 + 视觉验收，最后保存
- **视觉类改动**：离屏 `Camera` + `RenderTexture` 渲染近景/全身对比图，保存到用户可见的预览目录（如 `_预览输出\`），并用读图工具**亲眼检查**是否存在接缝、串色、白晕、多余配件或穿模。
- **菜单 / MA / NDMF 改动**：运行 `scripts/dump_ndmf_menu.cs` 实测最终编译出的轮盘树（每页 ≤8 项、无意外 `More`、参数 ≤256 bit、图标非空）。
- **收尾门禁**：退出 Play Mode 后再读取 Unity Console（按修改前基线 diff——已知噪音含 `ProxyObjectController.cs:153`、禁用 AudioSource、`AAO` 更新提示、`Curl error 42/56`、`ListenerSet.cs:89 ArgumentNullException: key`，以及 `OverrideTemporaryDirectoryScope(null)` 遇 LI 触发的 `sameAssetFile`）、对未应被改动的共享原文件做 SHA256 一致性核验，然后执行 `AssetDatabase.SaveAssets()` 与 `EditorSceneManager.SaveScene(scene)`（确认 `isDirty == false`）。

**完成判据**：目检通过、NDMF/资产实测 100% 匹配、Console 无新增报错、场景已保存。

---

## Unity + MCP 工具硬约束（高频踩坑速查）

- **`execute_code` 运行在 CodeDom C# 6（仅填方法体片段）**：
  - 省略 `using` 与外层 `class` 声明，完整命名空间与报错速查表见 [`references/unity-vrchat-fundamentals.md`](references/unity-vrchat-fundamentals.md) §5；CodeDom 异常栈不含行号，长脚本带 `stage=` 标记并提前判空。
- **MCP 会话与安全约束**：
  - 若 `call_mcp_tool` 报 `unknown tool`，先确认当前会话已挂载 `unityMCP`（中途才开启 Unity MCP 需重连或新开会话）；编辑 `.cs`/`.hlsl` 后 `refresh_unity` 易触发 17–20s 短暂 WebSocket 断连重试。
  - 删除 Unity 资产统一走 MCP 原生 **`manage_asset(action="delete")`**（`execute_code` 默认安全策略会同时拦截 `System.IO.File.Delete` 与 `AssetDatabase.DeleteAsset`）。
  - 修改脚本文件与执行该脚本必须**串行**（防止读到旧文件内容）；`read_file` 传绝对路径，避开超长单行 `.anim`/`.asset` 与二进制 `.dll`（防 UTF-16 NUL 污染）。
  - 挂在反向缩放父容器（如 `Chibi_Mao/Toys = 1.8182`）下的 `ModularAvatarBoneProxy` 会保留世界缩放 `1.0` 导致编译后道具比例暴胀；装配后务必在 Play Mode 校验编译态世界缩放。
  - 新增 MA `Gesture` 持物层在 `VRCFury` 统一 `WriteDefaults` 后，空 `Idle` 会覆盖正常手势——给 `Idle` / 持物状态加 `VRCAnimatorLayerControl`（`Idle=0` / 激活=`1`，`defaultWeight=0`）。
- **Windows PowerShell 5.1 语法**：
  - 顺序执行用 `;` 连接，含 `[character]`/`[hair]`/`[clothes]` 等方括号路径加 `-LiteralPath`；复杂多行 Python 逻辑落盘成 `.py` 文件执行，避免在 PowerShell 里写内联 `python -c` f-string/正则引号转义。
- **MCP 自动启动（`com.coplaydev.unity-mcp`）**：
  - 设置 `EditorPrefs` 的 `MCPForUnity.AutoStartOnLoad`、`MCPForUnity.UseHttpTransport`、`MCPForUnity.HttpServerLaunchConfirmed`、`MCPForUnity.AutoRegisterEnabled` 均为 `true`，Unity 启动时即静默拉起本地 HTTP 服务并保持 15s 心跳与编译后自动重连。
- **离屏相机避坑**：
  - 用 `avatar.transform.position` 与 `Head` 骨骼高度计算相机机位（不要依赖 `SkinnedMeshRenderer.bounds`，FaceReach/Fuka 等隐藏辅助体会把包围盒撑大到 2.7m 以上导致人物缩成蚂蚁）。
  - 销毁临时 `RenderTexture` 前先设 `cam.targetTexture = null` 且若 `RenderTexture.active == rt` 则先置 `null`，避免 Console 报 `Releasing render texture` 警告。
