---
name: vrc-menu-and-params
description: VRChat 轮盘菜单排布、FX/AnyState 与 MA 参数编辑、256-bit 参数瘦身、中文本地化及零额度 3D/矢量图标补全。
disable-model-invocation: true
---

# VRChat 轮盘菜单、开关参数与零额度图标工作流（Unity + MCP）

以 **物体英文、菜单中文、8 格不翻页、256-bit 合规、资产隔离、图标全齐、编译态可复算** 为原则，统一管理 VRChat 轮盘菜单排布、开关与参数瘦身、本地化与图标补全。通用 Unity/MCP 底座约束遵从 [`vrc-unity-core`](../vrc-unity-core/SKILL.md)。

## 按需加载的知识库与脚本

- **MA/LI 开关体系选型、`_菜单排布` 总控、256-bit 参数瘦身与安全删参（中和 FX 防缩胸）、第三方衣发菜单排坑** → 读 [`references/menu-layout-and-params.md`](references/menu-layout-and-params.md)
- **AnimatorController / FX 状态机与 AnyState 条件编辑、参数三处同步、MA Parameters 反射写法与 Bool 总开关配方** → 读 [`references/animator-fx-editing.md`](references/animator-fx-editing.md)
- **命名规范（物体英文 / 菜单中文）、四类冻结名判定、中文译法、`Global/ExMenu` 归档与插件特例** → 读 [`references/naming-and-l10n-rules.md`](references/naming-and-l10n-rules.md)
- **零额度 3D 透明实物图标（黑白双底差分、紧凑包围盒、BlendShape 差分孤立）与白色矢量 UI 图标规范** → 读 [`references/icon-3d-render.md`](references/icon-3d-render.md)
- **用户明确点名 AI 绘制 Q 版插画风图标（耗额度）** → 手动调用 `/vrc-ai-image-generation`（三视图用 `../vrc-unity-core/scripts/capture_avatar_views.cs`，绑定入口见 `references/naming-and-l10n-rules.md` §4.3）

### 可复用脚本（`scripts/`，修改顶部参数区后执行）
- [`scripts/dump_ndmf_menu.cs`](scripts/dump_ndmf_menu.cs)：纯内存 NDMF 编译并打印完整轮盘树与 256-bit 参数明细。
- [`scripts/scan_menu_items.cs`](scripts/scan_menu_items.cs)：只读扫描全部 MA / `MenuFolder` 节点、四类冻结标记与递归外部 `VRCExpressionsMenu`。
- [`scripts/verify_menu_build.cs`](scripts/verify_menu_build.cs)：纯内存 NDMF 编译并统计 `Overflow`、`NO_ICON`、`UNTRANSLATED` 与同步参数位数。
- [`scripts/render_item_icons.cs`](scripts/render_item_icons.cs)：黑白双底差分正交渲染 `256×256` 透明底实物图标并输出深色底联系表。
- [`scripts/gen_ui_icons.ps1`](scripts/gen_ui_icons.ps1)：Windows PowerShell 5.1 零依赖生成白色矢量 UI 图标与深色圆托联系表。
- [`scripts/apply_menu_l10n.cs`](scripts/apply_menu_l10n.cs)：批量同步图标导入、隔离外部子菜单、先解析路径再改名/写中文/绑图标（支持 `dryRun`）。

---

## 核心铁律

1. **物体英文、菜单中文、冻结名只改 `label`**：可编辑纯菜单节点保持 ASCII PascalCase（无 `/`），显示名同步写入 `ModularAvatarMenuItem.label`、`Control.name` 与 `MenuFolder.menuName`；带功能组件、渲染器子树、动画路径或 `referencePath` 引用的 **Frozen Node** 保持原物体名不变。
2. **外部菜单与共享参数先隔离再改**：`MenuSource = 0` 引用的外部 `.asset`（及多层嵌套 `subMenu` 链）先 `CopyAsset` 至 `0.Global/ExMenu/Sub Menu/`；共用 `VRCExpressionParameters` 拆独立副本再裁剪。
3. **安全删参先中和 FX 层**：移除任一同步参数（如 `BreastSize`）前，先检查对应 FX 层默认值——将层 `defaultWeight = 0` 且参数默认改回中位（如 `0.5`），防止参数归零触发 `Breast_small = 100`。
4. **图标零额度优先 + 深色底目检**：实物条目走 3D 黑白双底差分渲染，功能/抽象类走白色矢量剪影；两类成品贴到深色底（`#1E222B` + `#2E3442`）联系表并亲眼 `read_file` 确认零白晕、零空图、零马赛克。

---

## 四步标准菜单与参数流程

### 第 1 步：备份与只读编译态审计
1. 按 `vrc-unity-core` 保留 **Single Backup** 至 `_存档\<YYYYMMDD>_menu_params_\`。
2. 运行 [`scripts/scan_menu_items.cs`](scripts/scan_menu_items.cs) 与 [`scripts/verify_menu_build.cs`](scripts/verify_menu_build.cs)（或 `dump_ndmf_menu.cs`），盘点四类冻结标记、外部子菜单、`Overflow`、`NO_ICON`、`UNTRANSLATED` 及 `SyncedBits / 256`。

**完成判据**：所有节点已分「可改英文名 / 冻结名」，全部 `NO_ICON` / `Overflow` / 参数超限大户归属明确。

### 第 2 步：排布结构、瘦身参数与补齐零额度图标
1. **结构与参数**：需合并页面或新增开关时，按 [`references/menu-layout-and-params.md`](references/menu-layout-and-params.md) 沿用角色既有开关体系（LI vs MA）、用 `_菜单排布` 控页 ≤ 8 格，并按安全删参规约将 `SyncedBits` 压回 `≤ 256`。
2. **补齐图标**：实物项配置 [`scripts/render_item_icons.cs`](scripts/render_item_icons.cs) 渲染至 `0.Global/ExMenu/Icons/<分类>/`；功能项运行 [`scripts/gen_ui_icons.ps1`](scripts/gen_ui_icons.ps1)；迁入零散既有图标用 `AssetDatabase.MoveAsset` 保 GUID。用 `read_file` 亲眼核验两张深色底联系表。

**完成判据**：每页 ≤ 8 格、参数预算达标、全部 `256×256` RGBA 图标已落盘且联系表目检零白晕零空图。

### 第 3 步：预演并批量落盘汉化与绑图
1. 填写 [`scripts/apply_menu_l10n.cs`](scripts/apply_menu_l10n.cs) 节点与外部菜单表，先以 `dryRun = true` 预演校验全路径命中（仅待新建的外部子菜单副本会报预期 `MISSING`），确认后改 `dryRun = false` 正式执行（要求 `MISSING = 0`）并自动同步图标 `TextureImporter`（`256` / `CompressedHQ` / 关 `mipmap` 与 `streamingMipmaps` / `Clamp`）。

**完成判据**：正式执行 `MISSING = 0`，`Sub Menu/` 与 `Icons/` 资产全部就绪。

### 第 4 步：NDMF 编译态终验与交付
1. 重跑 [`scripts/verify_menu_build.cs`](scripts/verify_menu_build.cs)，确认 `Overflow = 0`、`SyncedBits <= 256`，剩余 `NO_ICON`/`UNTRANSLATED` 仅限 [`references/naming-and-l10n-rules.md`](references/naming-and-l10n-rules.md) §5 所列插件动态项与品牌原词。
2. 执行 `vrc-unity-core` Closing Gate 保存场景（`isDirty == false`），交付编译后中文菜单树、规范英文 Hierarchy 与图标联系表路径。

**完成判据**：`Overflow = 0`、`SyncedBits <= 256`、Console 零新增报错、场景已保存。
