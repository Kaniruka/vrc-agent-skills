# Modular Avatar & NDMF 表情轮盘菜单整理指南

用于整理融合了原生 `VRCExpressionsMenu`、Modular Avatar（MA）与 NDMF 插件（`Light Limit Changer`、`Dynamic Gesture`、`FaceReach`、`KawaiiPosing`、`Fuka 抚摸系统`等）的 VRChat 轮盘菜单。

---

## 1. VRChat 轮盘与 MA 菜单的核心规则

- **8 格硬上限**：VRChat 每页轮盘最多显示 **8 个控件**；一旦超过 8 个，Modular Avatar 会在第 8 格自动插入 `More` 翻页子菜单，非常影响手感和找功能效率。**整理目标：根菜单和每个常用子菜单都控制在 ≤8 项（最好留 1~2 个扩展空位）**。
- **256-bit 参数上限**：每个 synced `Bool` 占 1 bit，`Int` / `Float` 占 8 bits。清理失效 MA 开关与废弃 FX 层/死 BlendTree 可避免超预算（Mao 实测 `273 → 242 bit`）；若装了面捕/多插件（如 Eku 达 `302–333 bit`），开工即向用户预警超标风险。
- **优先沿用既有开关体系**：角色服装已采用 `lilycalInventory`（`CostumeChanger` / `ItemToggler` / `MenuFolder`）时继续走 LI 而非混用 `MA ObjectToggle`（对比见 [`addon-install-and-li.md`](addon-install-and-li.md) §1）。
- **VRChat 控件类型整数值（`Control.type`）**：
  - `101` = Button，`102` = Toggle，**`103` = SubMenu**（**绝不可写 `1`/`2`**，否则 `BuildFrameworkOptimizeHook` 报错中止），`201` = TwoAxisPuppet，`202` = FourAxisPuppet，`203` = RadialPuppet。
  - **`SubMenu (103)` 须留空 `Control.parameter.name = ""` 与 `Control.value = 0`**：否则仅打开文件夹就会自动写入参数（如触发换装）。
- **MA 核心组件与精确序列化字段名**：

| 组件 | 作用 | 关键 `SerializedProperty` 路径与枚举值 |
| :--- | :--- | :--- |
| `ModularAvatarMenuInstaller` | 声明一段菜单要安装到哪里 | `menuToAppend`（外部 `VRCExpressionsMenu` 资产；为空则读同物体上的 `MenuItem`/`MenuGroup`）；`installTargetMenu`（目标菜单资产；为空则装到根菜单） |
| `ModularAvatarMenuItem` | 在 Hierarchy 中直接定义一个按钮/开关/子菜单 | `label`（显示名覆盖；为空则取 `gameObject.name`）、`Control.name`、`Control.icon`、`Control.type`（`103`=SubMenu）、`Control.subMenu`、**`MenuSource`（`0 = MenuAsset`，`1 = Children` — 切勿写反！）**、`isDefault`、`automaticValue` |
| `ModularAvatarMenuGroup` | 把自身直属子物体的菜单项「原地展开」到父级（不产生额外文件夹） | `targetObject`（为空则展开自身子物体） |
| `ModularAvatarMenuInstallTarget` | **跨层级重定向占位符**：把某个指定 `ModularAvatarMenuInstaller` 的内容「吸」到当前位置，同时抑制它在根菜单重复出现 | `installer`（指向目标插件物体上的 `ModularAvatarMenuInstaller` 组件） |
| `ModularAvatarObjectToggle` | 由同物体 `MA MenuItem` 驱动的物体显隐开关 | `m_objects`（**注意是小写 `m_objects`**），每项含 `Object.referencePath`（相对角色根路径）、`Object.targetObject`、`Active` |

---

## 2. 症状 → 根因 → 解法速查表

| 症状 | 根因 | 解法 |
| :--- | :--- | :--- |
| 根菜单出现 `More` 第二页，常用功能被挤到后面 | 多个插件各自的 `MA MenuInstaller` 默认都往根菜单塞，加上配饰开关散落在根部 | 用 §3 的 **`_菜单排布` 总控模式**将相关功能归类（如合并 3 个表情/手势插件进 1 个文件夹、把散落尾巴/配饰收回 `服饰外观`） |
| 某个 `服饰` 菜单里莫名冒出已删头发的菜单（如 `Lazy_Hair`） | 复制角色后，旧 `MA MenuInstallTarget.installer` 指向了场景根目录或**另一个未激活角色**上的物体 | 遍历所有 `MA ObjectToggle` 和 `MA MenuInstallTarget`，用 `IsChildOf(avatar.transform)` 和 `avatar.transform.Find(refPath)` 排查僵尸引用 |
| 改完一个角色的根菜单，场景里其他同素体角色菜单全乱了 | 多个角色共用同一个 `Sinano_main_kisekae.asset` 或 `Shinano Expressions +.asset` | 先 `AssetDatabase.CopyAsset` 复制独立 `.asset` 副本，再修改当前角色的 `VRCAvatarDescriptor.expressionsMenu` 或 `MA MenuInstaller.menuToAppend` |
| 移动插件 GameObject 到自己建的文件夹里后，衣服/尾巴/动作全坏了 | `BoneProxy`、`MergeArmature`、`ObjectToggle` 依赖相对路径或层级位置 | **永远不要移动插件预制体本体**；原位不动，用 `ModularAvatarMenuInstallTarget` 把它的菜单「吸」到 `_菜单排布` 指定槽位 |
| 改了 `MA MenuItem` 所在 GameObject 的名字导致插件报错 | 部分插件在编译期按 GameObject 名字查找节点 | 保留原 GameObject 名字不变，改设 **`ModularAvatarMenuItem.label = "中文名"`**（MA 源码：`string.IsNullOrEmpty(label) ? gameObject.name : label`） |

---

## 3. 最佳实践：非破坏总控布局模式（`_菜单排布`）

1. **隔离根菜单**：复制原 `expressionsMenu` 资产为 `<原名>_oishii.asset`，清空其 `controls` 数组，赋给当前角色的 `VRCAvatarDescriptor.expressionsMenu`（原资产一字不动）。
2. **建立总控节点**：在角色根下建空物体 `_菜单排布`，挂载 `ModularAvatarMenuInstaller`（两槽均留空 → 装入根菜单）+ `ModularAvatarMenuGroup`（直接按子物体 Sibling 顺序展开到根菜单）。
3. **按顺序放 6~8 个子物体**：
   - 插件或已有菜单项 → 放空子物体 + `ModularAvatarMenuInstallTarget`，`installer` 指回原插件物体上的 `ModularAvatarMenuInstaller`；
   - 新建聚合文件夹（如 `表情手势`）→ 放空子物体 + `ModularAvatarMenuItem`（`Control.type = 103`，`MenuSource = 1 [Children]`），其下再放原生子菜单（`MenuSource = 0 [MenuAsset]`）和各插件的 `MA MenuInstallTarget`。
4. **安全处置僵尸开关**：不要直接删除旧开关节点，在 `服饰` 下建一个未激活容器 `_已停用旧开关`（`SetActive(false)`），把失效项移入并禁用，既清空菜单与多余参数，又保留 100% 可逆性。

---

## 4. 常见 VRChat 插件的特殊脾气（实测踩坑）

- **`Light Limit Changer`（`io.github.azukimochi.light-limit-changer`）**：
  - 编译期代码复用现有 `ModularAvatarMenuInstaller`（所以支持被 `MA MenuInstallTarget` 排序/移动），但会**直接调用 `AddComponent<ModularAvatarMenuItem>()`（千万不要预先给它加 `MA MenuItem`！）**，并把根子菜单名硬编码为 `"Light Limit Changer"`。
  - 它的根图标直接读取 `LightLimitChangerComponent.MenuIcon`。不要为了改中文名在外面硬套一层空子菜单，否则玩家每次调光都要多点一层。
- **`Dynamic Gesture`**：
  - 使用 `ModularAvatarMenuInstaller` + 占位菜单资产，完整支持 `MA MenuInstallTarget` 吸进自定义文件夹；根图标读取 `DynamicGestureManager.m_MainMenuIcon`。
- **`KawaiiPosing / PosingSystem`**：
  - 内部自带一套 `ジェスチャー無効` 的 `MA MenuInstallTarget` 联动，**切勿动内部子结构**；只需给顶层 `可愛いポーズ/メニュー/可愛いポーズ` 设 `MA MenuItem.label = "可爱姿势"` 并引用其 `MA MenuInstaller` 即可。
- **第三方嵌套插件（如 `Shinano Expressions +` + 外挂 `手势控制表情`）**：
  - 若要改顶层入口名或图标，只复制最外层包装 `.asset`（如 `Shinano Expressions +_oishii.asset`），保持其 `controls[0].subMenu` 仍指向原内层 `Expressions + SubMenu.asset`——这样外挂子项（`installTargetMenu = Expressions + SubMenu.asset`）依然自动精确挂载，无需改动任何原文件。

---

## 5. 必做验收：零写入内存 NDMF 编译验证

整理完菜单后，**必须**运行 `scripts/dump_ndmf_menu.cs`：
- 它在 `OverrideTemporaryDirectoryScope(null)` 作用域内对临时克隆体执行 `nadena.dev.ndmf.AvatarProcessor.ProcessAvatar(clone)`，并在 `finally` 中立即 `DestroyImmediate(clone)`（不往磁盘写任何垃圾资产）。
- 核查输出：每页 ≤8 项无多余 `More`、参数总占用 ≤256 bit、所有插件菜单齐全。
- 注意：NDMF/MA 编译过程中会把部分图标克隆为无名内存 `Texture2D`（`icon.name == ""` 但对象非 null）；只要不是 `<NONE>` 且场景对象上的资产引用核对无误即表示绑定成功。
- **遇 `lilycalInventory` 噪音提示**：`OverrideTemporaryDirectoryScope(null)` 纯内存编译会稳定抛出 6 条 LI `Cloner.cs:27` `ArgumentNullException: sameAssetFile`，属无害背景噪音（也可改用临时资产目录 `Assets/__TMP_NDMF_DIAG__` 并在测完删净）。
- **双组件图标同步**：节点同时挂 `MenuFolder` 与 `ModularAvatarMenuItem` 时（如 `Avatar Menu/Toys`），同步绑定两者图标；跨子菜单镜像已有开关（如把 `Nade` 放进 `FermataFT_Menu.asset`）可实现 0 bit 双向同步。
