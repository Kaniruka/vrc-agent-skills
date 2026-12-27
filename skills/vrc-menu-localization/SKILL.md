---
name: vrc-menu-localization
description: >-
  VRChat 轮盘菜单汉化与图标补全（Modular Avatar / NDMF，MCP-for-Unity）。
  用于：菜单显示中文而 Hierarchy 物体保持规范英文名；外部 VRCExpressionsMenu 子菜单隔离汉化；
  缺失图标零额度补齐（实物透明底 3D 渲染 / 功能类白色矢量图标）；菜单资产与图标归档到 Global/ExMenu。
---

# VRChat 菜单汉化与图标补全工作流（Unity + MCP）

以 **物体英文、菜单中文、原资产隔离、图标全齐、编译态可复算** 为原则，通过四步闭环流程整理 VRChat 角色（Unity Built-in / Linear / Modular Avatar / NDMF / LilyCalInventory）的轮盘显示、命名规范、菜单图标与 `0.Global/ExMenu` 资产归档。Unity 与 MCP 通用约束（CodeDom C# 6、备份、Console 门禁、PowerShell 5.1）沿用 [`vrc-avatar-editing`](../vrc-avatar-editing/SKILL.md)。

## 按需加载的知识库与脚本（只读当前命中的分支）

- **命名规范（物体英文 / 菜单中文）、四类冻结名判定、中文译法、`Global/ExMenu` 归档与插件特例** → 读 [`references/naming-and-l10n-rules.md`](references/naming-and-l10n-rules.md)
- **实物透明底 3D 渲染（黑白双底差分、紧凑取景、Blendshape 差分孤立零件）与白色矢量 UI 图标规范** → 读 [`references/icon-3d-render.md`](references/icon-3d-render.md)
- **MA 组件精确字段表、`_菜单排布` 总控、重排菜单结构与 `Light Limit Changer` 脾气** → 读 [`../vrc-avatar-editing/references/ma-ndmf-menus.md`](../vrc-avatar-editing/references/ma-ndmf-menus.md)
- **用户明确要求 AI 生成 Q 版画风图标（耗额度，含防白晕与三视图参考）** → 使用技能 `vrc-ai-image-generation`（Unity 三视图用 `../vrc-avatar-editing/scripts/capture_avatar_views.cs`，各插件绑定入口见 `references/naming-and-l10n-rules.md` §4.3）

## 可直接复用的脚本（`scripts/`）

> `scripts/*.cs` 均为 MCP `execute_code` 方法体片段：`read_file` 后先按需修改顶部 `// === 参数区 ===`，再整段作为 `code` 传入执行。

- [`scripts/scan_menu_items.cs`](scripts/scan_menu_items.cs)：一键只读扫描激活角色全部 MA / `MenuFolder` 菜单节点、四类冻结标记与递归外部 `VRCExpressionsMenu` 资产。
- [`scripts/verify_menu_build.cs`](scripts/verify_menu_build.cs)：纯内存（零磁盘副作用）执行 NDMF 编译，统计轮盘树、`Overflow`、`NO_ICON`、`UNTRANSLATED` 与同步参数位数。
- [`scripts/render_item_icons.cs`](scripts/render_item_icons.cs)：黑白双底差分正交渲染 `256×256` 透明底实物图标并输出深色底联系表（内置紧凑取景、Blendshape 差分与单侧过滤模板）。
- [`scripts/gen_ui_icons.ps1`](scripts/gen_ui_icons.ps1)：Windows PowerShell 5.1 零依赖生成 30 枚白色矢量 UI 图标与深色圆托联系表（`-OutDir`、`-PreviewDir` 必填）。
- [`scripts/apply_menu_l10n.cs`](scripts/apply_menu_l10n.cs)：按配置表批量配置图标导入、复制隔离外部子菜单、先解析全路径再改英文物体名/中文显示名/绑图标（支持 `dryRun = true` 预演）。

---

## 核心铁律

1. **物体英文、菜单中文、冻结名只改 `label`**：所有可编辑纯菜单节点维持英文 PascalCase 规范命名，显示名同步写入 `ModularAvatarMenuItem.label`、`Control.name` 与 `MenuFolder.menuName`；凡带功能组件、渲染器子树、动画路径或 `referencePath` 引用的冻结节点一律保持原 GameObject 名不变。
2. **外部 `VRCExpressionsMenu` 先隔离后改，原资产零污染**：通过 `MenuSource = 0` 引用的外部菜单 `.asset` 必须先 `AssetDatabase.CopyAsset` 到 `0.Global/ExMenu/Sub Menu/` 再汉化并重连嵌套指针，同场景其他角色与原作者资产一字不改。
3. **图标零额度分层选路 + 深色底目检门禁**：场景有实体网格或形态键的条目优先走 3D 透明渲染，功能/抽象类走白色矢量剪影；两类成品必须贴到深色轮盘底（`#1E222B` + `#2E3442`）生成联系表并亲眼 `read_file` 验收无白晕、无空图、无马赛克，杜绝闭眼交付。
4. **`dryRun` 零 `MISSING` + NDMF 编译态终验后才保存**：先解析全路径校验无误后再批量落盘；终验必须以纯内存 `AvatarProcessor.ProcessAvatar` 结果与 Unity Console 零新增报错为收尾门禁，然后保存场景（`isDirty == false`）。

---

## 四步标准菜单汉化与补图标流程

### 第 1 步：备份与只读审计

1. **备份场景**：将当前 `.unity` 场景字节级备份至 `_存档\<YYYYMMDD>_menu_l10n_init\`。
2. **扫描场景与外部菜单**：运行 [`scripts/scan_menu_items.cs`](scripts/scan_menu_items.cs)，导出全部 MA / `MenuFolder` 节点当前 `label`、`Control.name`、图标、子菜单及四类冻结标记，并递归列出外部 `VRCExpressionsMenu` 的全部 controls。
3. **获取编译态真账**：运行 [`scripts/verify_menu_build.cs`](scripts/verify_menu_build.cs)，摸清经过 MA + NDMF 插件编译后的真实轮盘全貌（含插件编译期动态插入项）。

**完成判据**：每个菜单节点均已归类为「可改英文名」或「冻结名」，每个 `NO_ICON` 条目均已锁定唯一归属（场景节点 / 外部菜单资产 / 插件编译期生成）。

### 第 2 步：分层零额度补齐缺失图标

1. **实物条目 3D 渲染**：按 [`references/icon-3d-render.md`](references/icon-3d-render.md) 在 [`scripts/render_item_icons.cs`](scripts/render_item_icons.cs) 的 `ICON JOBS` 区块填写目标零件（常规整体 / 紧凑包围盒 / Blendshape 差分孤立 / 世界坐标单侧过滤 / 最薄轴侧视），先渲染出联系表并修改参数区输出到 `0.Global/ExMenu/Icons/<分类>/`。
2. **功能条目矢量生成**：运行 [`scripts/gen_ui_icons.ps1`](scripts/gen_ui_icons.ps1)（传入 `-OutDir` 与 `-PreviewDir`），按需增补绘制原语或 `L`/`R`/`1`/`2` 角标；已有原作者图标直接保留，仅迁移零散自制图标时使用 `AssetDatabase.MoveAsset` 维持 GUID 不断链。
3. **双轴目检联系表**：使用 `read_file` 亲眼查看 3D 与 UI 两张深色底联系表；任一图标出现裁切偏小、空图、马赛克或边缘白晕立即按 `icon-3d-render.md` 对症修正。

**完成判据**：全部待补条目均有对应 `256×256` RGBA PNG 落盘，且两张深色底联系表经亲眼读图确认清晰撑满画幅、零白晕、零空图。

### 第 3 步：预演与批量落盘汉化

1. **整理配置表**：对照第 1 步审计清单与 [`references/naming-and-l10n-rules.md`](references/naming-and-l10n-rules.md) 的译法规范，填写 [`scripts/apply_menu_l10n.cs`](scripts/apply_menu_l10n.cs) 顶部的 `nodes` 节点表与 `menus` 外部菜单资产表。
2. **只读预演**：保持 `dryRun = true` 执行脚本，确认所有节点路径、外部菜单源资产、嵌套子菜单目标及图标路径全部命中。
3. **正式落盘**：将 `dryRun` 设为 `false` 执行（注意 `dryRun = true` 对“待复制”的新外部子菜单副本路径会报预期内 `MISSING`，正式执行后须为 `MISSING=0`），完成贴图导入配置同步（`256` / `CompressedHQ` / 关 `mipmap` 与 `streamingMipmaps` / `Clamp`）、外部菜单副本创建、先解析后改名与显示名/图标绑定，并自动调用 `AssetDatabase.SaveAssets()`。

**完成判据**：`dryRun = true` 与 `dryRun = false` 两次执行结果均为 `MISSING=0`，且 `0.Global/ExMenu/Sub Menu/` 与 `Icons/` 下资产全部就绪。

### 第 4 步：NDMF 终验、Console 门禁与交付

1. **编译态复验**：运行 [`scripts/verify_menu_build.cs`](scripts/verify_menu_build.cs)，确认 `Overflow=0`，且剩余 `NO_ICON` / `UNTRANSLATED` 仅限于 `naming-and-l10n-rules.md` §5 列明的插件编译期项与品牌原词。
2. **Console 门禁与保存场景**：读取 Unity Console 确认无本次操作引入的 Error/Warning 后，执行 `EditorSceneManager.SaveScene(scene)`，确认 `scene.isDirty == false`。
3. **汇报交付**：向用户列出编译后的完整中文菜单树、规范后 Hierarchy 英文命名结构及图标联系表路径，方便核对用词。

**完成判据**：`Overflow=0`、Console 零新增报错、场景已保存（`isDirty == false`）、交付清单完整输出。

---

## 高频踩坑速查（精选硬坑）

| 踩坑现象 | 根因 | 正向做法 |
| :--- | :--- | :--- |
| 改完节点名后动画失效或 `CanBadge` 等插件报错 | 节点名字含 `/`，或误改了带功能组件、渲染器子树、AnimationClip / `referencePath` 引用的节点 | 只在名字中使用字母、数字、下划线、空格；带任一冻结标记的节点保持原名，仅写 `label` |
| 批量改名执行到一半大量报 `MISSING` | 先重命名了父级目录导致后续子节点相对路径变化，`Transform.Find` 失败 | 先在数组中把所有节点的 `Transform` 全部解析并缓存，校验通过后再统一改名 |
| 项链、兽耳或护腕、口罩渲染出来像马赛克或全空 | 直接使用 `Renderer.bounds`，被隐藏辅助骨骼、大网格或塌缩 Blendshape 拉偏机位 | 烘培网格后跳过面积近似零的退化三角形重算紧凑包围盒，并用相机 `right`/`up` 投影求 `orthographicSize` |
| 调整了 `short_L_off` / `ponpa_on` 后拍出来的图毫无变化 | Edit Mode 下调用 `SetBlendShapeWeight()` 后同步 `cam.Render()` 不会刷新蒙皮顶点 | 先 `BakeMesh(mesh, true)` 写入同父级与同局部变换的临时 `MeshRenderer`，再离屏渲染 |
| 汉化了父级外部菜单，点进去子菜单还是日/英文 | 外部 `VRCExpressionsMenu` 副本内部 `controls[i].subMenu` 仍指回原目录资产 | 把多层嵌套子菜单一并复制到 `Sub Menu/` 并把父副本的 `subMenu` 槽位指向新副本 |
| 轮盘里的 256×256 图标发糊或有锯齿白边 | 沿用 Unity 默认导入开关（开启了 `mipmapEnabled`）或未做黑/白双底反预乘 | 渲染阶段使用黑白双底差分 + 预乘双线性缩放到 256；导入阶段关闭 `mipmap` 与 `streamingMipmaps` 并设 `Clamp` + `CompressedHQ` |
| 想汉化编译期生成菜单却外包空子菜单套壳 | `Light Limit Changer` 顶层名与 `nade1~4` 在构建期硬编码/动态生成，套壳多一层点击 | 尊重插件特例（详查 `naming-and-l10n-rules.md` §5）；仅当用户明确要求汉化且插件源码可改（如 `HandStopperToggle.cs` L72–95）时备份后直改源码并提醒升级会被覆盖 |
| 新建菜单节点导致构建报错或打开文件夹就自动换装 | `Control.type` 误填 `1`/`2`（正确 `102`/`103`），或 `SubMenu(103)` 残留 `parameter.name`/`value` | 始终写 `102`=Toggle、`103`=SubMenu，且 `SubMenu` 留空 `parameter.name = ""` 与 `value = 0` |
| 规划 8 项衣装菜单却出现 `More` 翻页或读 `Prop.icon` 抛异常 | 若衣装子菜单内额外配了整套切换 Toggle（如自定义「开启」项），实际格子数为 `子开关数 + 1`；直接读未赋值 `Prop.icon` 抛 `UnassignedReferenceException`（`lilycalInventory 1.5.2` `MenuGenerator.cs` 本身只为每个 `costumes[i]` 生成 1 个 Toggle，不自动插入多余项） | 统计时以 NDMF 编译态实测格子数为准（有切换 Toggle 时手工子项 ≤7）；读 `Prop.icon` 改走 `SerializedObject` |
| 渲染/验证后 Console 报 `RenderTexture.active` 或误删共用图标 | 释放 `rt` 前未清理 `RenderTexture.active`；共享编号包（如 `Neon Party`）被直接改写 | `rt.Release()` 前先置 `cam.targetTexture = null` 且 `if (RenderTexture.active == rt) RenderTexture.active = null;`；共享图标包只替换槽位引用，不改原图 |
| PowerShell 矢量生图脚本报错或漏 `Draw-*` 仍伪报成功 | Windows PowerShell 5.1 按 ANSI 读无 BOM 文件；缺 `$ErrorActionPreference = 'Stop'` | 脚本核心保持纯 ASCII，带中文注释存 UTF-8 BOM，顶部设 `$ErrorActionPreference = 'Stop'` |
