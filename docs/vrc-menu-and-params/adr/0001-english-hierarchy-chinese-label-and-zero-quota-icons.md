# 物体英文名、菜单中文显示与默认零额度图标策略

可编辑的 Hierarchy 菜单节点统一保持纯英文 PascalCase 命名，中文显示名写入 `ModularAvatarMenuItem.label`、`Control.name` 与 `MenuFolder.menuName`；缺失菜单图标默认优先走零额度 3D 黑白双底差分渲染或 PowerShell 矢量剪影，而非消耗配额的 AI 生图。带 `/` 或乱改受组件/动画/路径保护的节点名会破坏绑定，而 AI 生图成本高且在深色轮盘上易留白晕。

## 影响

- 每次批量汉化前先运行 `scan_menu_items.cs` 识别四类冻结节点，保证冻结节点仅改显示名不改物体名。
- 仅当用户明确点名 AI Q 版插画风图标时，才手动转交 `/vrc-ai-image-generation`。
