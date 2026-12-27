# 菜单命名、汉化规范与 Global/ExMenu 归档标准

本文件为 [`../SKILL.md`](../SKILL.md) 提供菜单命名判定、中文译法、资产归档路径与插件特例的唯一参考规范；涉及 MA/LI 选型、组件字段、`_菜单排布` 与 256-bit 瘦身请查阅 [`menu-layout-and-params.md`](menu-layout-and-params.md)。

---

## 1. 症状 → 根因 → 解法速查表

| 症状 | 根因 | 正向解法 |
| :--- | :--- | :--- |
| 轮盘菜单仍显示英文或节点原名，改 `Control.name` 没生效 | MA 编译优先级：`!string.IsNullOrEmpty(label) ? label : gameObject.name` | 显示名同步写入 **`ModularAvatarMenuItem.label`**、`Control.name` 及 LilyCal `MenuFolder.menuName` |
| 改完表情文件夹名（含 `/`）后路径查找或构建报错 | Hierarchy 名字含 `/` 被 `Transform.Find` 解析为子层级 | 物体名仅用字母/数字/下划线/空格（如 `Egao_Doya`），中文显示名用 `・`（`笑颜・得意`） |
| 给带动画或插件逻辑的物体改了英文名后功能消失 | AnimationClip 绑定路径、MA `referencePath` 或插件查找器依赖精确路径 | 经 `scan_menu_items.cs` 标为任一 `FROZEN` 标记的节点保持原物体名不变，仅写 `label` |
| 改完 `knife.asset` 或 `Menu_FT.asset` 后同场景其他角色菜单全变了 | 多角色共用同一外部 `VRCExpressionsMenu` 资产 | 先 `AssetDatabase.CopyAsset` 复制到 `0.Global/ExMenu/Sub Menu/`，再改副本并重连多层嵌套 `subMenu` 引用 |
| 新图标散落在材质目录，或手动删建导致引用断链 | 未统一归档，删建改路径会更换 Unity GUID | 新建文件直落 `0.Global/ExMenu/Icons/<分类>/`；迁入既有资产用 `AssetDatabase.MoveAsset` 保 GUID |

---

## 2. Hierarchy 英文命名与四类冻结名判定

### 2.1 纯菜单节点英文命名规范
- **统一 PascalCase**：词间按项目既有大类风格（`Preset`、`Hair`、`Original Hair`、`Hair Color`、`Clothes`、`Original Clothes`、`Accessory`、`Expression`、`Addons`；叶节点 `SideHair_L`、`KnitHat`、`Wristband`），顺手修正拼写错误（`Expresssion` → `Expression`、`listband` → `Wristband`）。
- **对称与编号**：成对用 `_L` / `_R`（`SideHair_L`），同系列用 `_1` / `_2`（`Wink_1`）。
- **纯净字符**：物体名仅含英文字母、数字、下划线与空格；同时清理插件原显示名中的 `\n` 或 `<color=...>` 富文本。
- **`ModularAvatarMenuInstallTarget` 安全改名**：它按序列化 `installer` 引用绑定源插件，可安全改为干净英文名；遇到 `installer == null` 的失效占位节点，禁用 GameObject（可逆）。

### 2.2 四类冻结名标记（由 `scan_menu_items.cs` 自动检出）
命中任意一条即判定为 **Frozen Node**（保留 `transform.name` 不变，仅改显示名）：

| 冻结标记 | 判定依据 | 典型举例 |
| :--- | :--- | :--- |
| `[FROZEN:COMPONENT]` | 挂有除 `Transform`、MA 菜单类、`MenuFolder`、`MaterialSwap`、`ObjectToggle` 之外的功能组件 | `NadeSystem`、`FermataFT_Full Features(VIVE)`、`Ochibichans` |
| `[FROZEN:RENDERER]` | 自身或子层级含 `Renderer` / `SkinnedMeshRenderer` | `Ochibichans CanBadge Base` |
| `[FROZEN:ANIMPATH]` | 任意 `AnimationClip` 曲线或材质引用路径命中该节点或其子路径 | 被动画驱动激活/形态键的道具节点 |
| `[FROZEN:REFPATH]` | 角色内任意组件的 `referencePath` 字段指向该节点或其子节点 | 被 `ObjectToggle` / `MergeArmature` / `BoneProxy` 引用的节点 |

---

## 3. 中文菜单显示名风格规范

1. **三槽同步写入**：同步更新 `ModularAvatarMenuItem.label`、`Control.name` 及同物体 `MenuFolder.menuName`。
2. **简洁名词短语**：Toggle 直接写物品或功能名（`项链`、`手套`）；原版以 `OFF` 结尾的反向禁用项译作 `关闭X`（`PupilOFF` → `关闭瞳孔`）。
3. **方位区分语境**：手持道具及左右手势写 `左手` / `右手`；穿戴或身体左右局部写 `左侧` / `右侧`。
4. **序号与多词分组**：中文与阿拉伯数字间留 1 个半角空格（`爪刀款式 1`）；多概念聚合用 `・` 连接（`笑颜・得意`）。
5. **技术品牌与原型编号**：保留专有名词原文（`Light Limit Changer`、`lilToon`、`QuestPro/Pico4Pro`）；去除创作期草案编号前缀（`B1 淡香槟珊瑚红` → `淡香槟珊瑚红`）。

---

## 4. `Global/ExMenu` 资产归档与图标导入规范

### 4.1 标准目录结构
落盘前先核对工程既有作者根大小写与层级（如 `Assets/0.Rukani/0.Global/ExMenu` vs `Assets/0.RuKani/PC/1.Global/ExMenu`）：

```text
Assets/<作者根>/[PC/]<0或1>.Global/ExMenu/
├─ Sub Menu/                                ← 外部 VRCExpressionsMenu 隔离副本（多角色可分 `Sub Menu/<AvatarTag>/`）
│  ├─ Gimmick_Knife.asset                   ← <分类>_<英文名>.asset
│  ├─ Gimmick_KnifeOption.asset
│  └─ FermataFT_Menu.asset
└─ Icons/                                   ← 菜单专用图标库，按栏目建子目录
   ├─ Original Hair/                        ← <PartName>_icon.png
   ├─ Hair Color/
   ├─ Original Clothes/
   ├─ Accessory/
   ├─ Gimmick/
   └─ UI/                                   ← UI_<FeatureName>.png
```

### 4.2 外部资产成链隔离与实操细节
- **成链复制**：`MenuSource == 0` 指向外部 `.asset` 且内部某项（`type = 103`）嵌套引用下一级 `.asset` 时，整条子菜单链一并 `CopyAsset` 到 `Sub Menu/` 并把父副本 `subMenu` 指向新子副本；先排查同场景未激活角色是否共用，共享编号图标包只换槽位引用不动原图。
- **独立服装预制件自包含**：制作可跨角色拖拽的独立服装预制件时，菜单与 `256×256` 图标可放在该服装自带目录（如 `<Outfit>/Icons/`）保持零外部依赖。
- **预演与未激活角色**：`apply_menu_l10n.cs` 在 `dryRun = true` 时对尚未新建的外部副本报预期 `MISSING`，正式执行（`dryRun = false`）要求 `MISSING = 0`；处理未激活角色在顶部指定 `targetAvatarName`。

### 4.3 Unity 图标统一 `TextureImporter` 参数与绑定入口

```csharp
ti.textureType = UnityEditor.TextureImporterType.Default;
ti.sRGBTexture = true;
ti.alphaIsTransparency = true;
ti.mipmapEnabled = false;
ti.streamingMipmaps = false;
ti.maxTextureSize = 256;
ti.wrapMode = UnityEngine.TextureWrapMode.Clamp;
ti.textureCompression = UnityEditor.TextureImporterCompression.CompressedHQ;
```

- `ModularAvatarMenuItem` → `Control.icon`（同挂 `MenuFolder` 时同步写 `MenuFolder.icon`）
- `LightLimitChangerComponent` → `MenuIcon`
- `DynamicGestureManager` → `m_MainMenuIcon`
- 外部 `VRCExpressionsMenu` 资产 → 先隔离为独立副本，再写 `controls[i].icon` 并重指 `menuToAppend`

---

## 5. 常见 VRChat 插件特例速查

| 插件 | 编译期行为与约束 | 正向处理方式 |
| :--- | :--- | :--- |
| **`Light Limit Changer`** | 编译期复用已有 `MA MenuInstaller` 但直接调用 `AddComponent<ModularAvatarMenuItem>()`；顶层名硬编码为 `Light Limit Changer`，内部自带中文；`lilToon → VRC 光源体积` 下 2 个边缘光滑条编译期无图标 | 切勿预先给其挂载 `MA MenuItem`，保持原结构不外包空子菜单（免多一层点击），`NO_ICON` 视为预期 |
| **`KawaiiPosing / PosingSystem`** | 内部自带 `ジェスチャー無効` 的 `MA MenuInstallTarget` 联动逻辑 | 保留内部子结构不动，仅给顶层 `MA MenuItem` 设中文 `label` 并引用其 `MA MenuInstaller` |
| **第三方嵌套外挂子菜单** | 外挂功能通过 `installTargetMenu` 挂载到某插件内层子菜单 `.asset` 上 | 仅需改顶层入口名或图标时，只 `CopyAsset` 最外层包装 `.asset`，保持其 `controls[0].subMenu` 指向原内层子菜单资产，使外挂子项自动保持挂接且原文件零改动 |
| **`NadeSystem`** | `nade1`~`nade4` 在 NDMF 构建期按音频动态生成，无场景节点 | 保留根物体与内部树原英文名，汉化已有节点 `label` 并补齐缺失图标 |
| **`FermataFT`** | `FacialTracking` 用 `MenuSource = 0` 引用包内 `Menu_FT.asset` | 原插件树不动，复制 `Menu_FT.asset` 至 `Sub Menu/FermataFT_Menu.asset` 汉化并重绑，外层 `InstallTarget` 改英文名 `FermataFT` |
| **`Ochibichans`** | 根物体与 `CanBadge Base` 带组件与网格 | 冻结节点只改 `label`，其下纯菜单目录改规范英文名与中文 `label` |
| **`LilyCalInventory MenuFolder` / `Prop`** | 直接读未赋值 `Prop.icon` 抛 `UnassignedReferenceException`；`CostumeChanger`（1.5.2）仅生成 1 文件夹 + 每个 `costumes[i]` 对应 1 个 Toggle | 同步写 `MenuFolder.menuName`/`icon`，读 `Prop.icon` 走 `SerializedObject`，实际页数以 NDMF 编译态为准 |
| **`おててストッパー (HandStopper)`** | 内建仅 Auto/JP/EN；`Menu destination` 只收已挂载的 `VRCExpressionsMenu` | 空 `HandStopper.asset` + 同级 `MA MenuInstaller` 挂载；用户要求汉化时备份后改 `Editor/HandStopperToggle.cs` L72–95（提示升级会覆盖） |
| **`UruBlink`** | 默认外包一层冗余 `ギミック` 子菜单，入口名 `UruBlinkSwitch` | `menuToAppend` 直指 `UruBlinkMenu_*.asset` 拍平一层，译作 `水润眨眼` |
