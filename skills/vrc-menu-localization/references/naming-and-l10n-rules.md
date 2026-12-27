# 菜单命名、汉化规范与 Global/ExMenu 归档标准

本文件为 [`../SKILL.md`](../SKILL.md) 提供菜单命名判定、中文译法、资产归档路径与插件特例的唯一参考规范；涉及 MA 组件序列化字段名、重排菜单与 `_菜单排布` 总控模式请查阅 [`../../vrc-avatar-editing/references/ma-ndmf-menus.md`](../../vrc-avatar-editing/references/ma-ndmf-menus.md)。

---

## 1. 症状 → 根因 → 解法速查表

| 症状 | 根因 | 解法 |
| :--- | :--- | :--- |
| 轮盘菜单还是英文或节点原名，改了 `Control.name` 没生效 | MA 编译优先级：`!string.IsNullOrEmpty(label) ? label : gameObject.name` | 显示名同时写入 **`ModularAvatarMenuItem.label`**、`Control.name` 及 LilyCal `MenuFolder.menuName` |
| 改完某个表情文件夹名（如 `egao / smile`）后路径查找或构建报错 | Hierarchy 名字含 `/` 被 `Transform.Find` 解析为子层级 | 物体名禁止 `/` 等路径分隔符，合组名用下划线连接（`Egao_Doya`），中文显示名用 `・`（`笑颜・得意`） |
| 给带动画或插件逻辑的物体（如 `CanBadge`、`NadeSystem`）改了英文名后功能消失 | AnimationClip 绑定路径、MA `referencePath` 或插件查找器依赖精确路径 | 经 `scan_menu_items.cs` 标为任一 `FROZEN` 标记的节点 **保持原物体名不变，仅改 `label`** |
| 改完 `knife.asset` 或 `Menu_FT.asset` 后发现同场景其他角色菜单全变了 | 多个角色或预设预制体共用同一个外部 `VRCExpressionsMenu` 资产 | 先 `AssetDatabase.CopyAsset` 复制到 `0.Global/ExMenu/Sub Menu/`，再改副本并更新 `subMenu` 引用 |
| 新图标散落在材质目录，打包或复用极难维护，或拖动位置导致引用丢失 | 图标未按规范目录隔离管理，直接删建改路径会更换 Unity GUID | 新建文件直落 `0.Global/ExMenu/Icons/<分类>/`；已存在于其他路径的资产用 `AssetDatabase.MoveAsset` 迁移（GUID 不变） |

---

## 2. Hierarchy 英文命名与四类冻结名判定

### 2.1 纯菜单节点英文命名规范
- **统一 PascalCase**：词间不空格或按项目既有大类保留风格（大类目录如 `Preset`、`Hair`、`Original Hair`、`Hair Color`、`Clothes`、`Original Clothes`、`Accessory`、`Expression`、`Addons`；叶节点 `SideHair_L`、`KnitHat`、`Wristband`）。
- **对称与编号**：成对节点以 `_L` / `_R` 结尾（`SideHair_L`、`R_Hand`）；同系列序号用 `_1`、` _2`（`Wink_1`、`R_1`）。
- **顺手修正原版拼写**：如 `Expresssion` → `Expression`、`Orginal Clothes` → `Original Clothes`、`listband` → `Wristband`、`Nitto` → `KnitHat`。
- **禁用字符**：物体名只允许英文字母、数字、下划线与常规空格，严禁出现 `/`、`\n` 或富文本标签；同时检查插件原显示名是否混入换行或富文本（如 SoftFingers `'ふにゃ指\nオン'`、`NadeSystem` `<color=red>RNW</color>\nNadeSystem`）。
- **`ModularAvatarMenuInstallTarget` 安全改名**：它通过序列化的 `installer` 组件引用绑定源插件（而非靠自身名字），因此占位节点可安全改为干净英文名（如 `FermataFT`、`Light Limit Changer`、`NadeSystem`）；遇到 `installer == null` 的失效占位节点（如 `Menu/Plugins/PCSS`），直接禁用 GameObject（可逆）。

### 2.2 四类冻结名标记（由 `scan_menu_items.cs` 自动检出）
命中任意一条即判定为**冻结节点**——仅修改菜单显示名，物体本身 `transform.name` 一字不动：

| 冻结标记 | 判定依据 | 典型节点举例 |
| :--- | :--- | :--- |
| `[FROZEN:COMPONENT]` | 挂有除 `Transform`、MA 菜单类、`MenuFolder`、`MaterialSwap`、`ObjectToggle` 之外的功能组件 | `NadeSystem`、`FermataFT_Full Features(VIVE)`、`Ochibichans`（顶层带插件组件） |
| `[FROZEN:RENDERER]` | 该物体自身或子层级内含 `Renderer` / `SkinnedMeshRenderer` | `Ochibichans/Ochibichans CanBadge Base`（下挂 `CanBadge` 网格） |
| `[FROZEN:ANIMPATH]` | `Assets/` 下任意 `AnimationClip` 的动画曲线或材质引用路径命中该节点或其子路径 | 被开关动画直接驱动激活/形态键的道具及装饰节点 |
| `[FROZEN:REFPATH]` | 角色内任意组件的 `referencePath` 字符串字段指向该节点或其子节点 | 被 `ObjectToggle` / `MergeArmature` / `BoneProxy` 等相对路径引用的节点 |

---

## 3. 中文菜单显示名风格规范

1. **三槽同步写入**：修改节点显示名时，同时更新 `ModularAvatarMenuItem.label`、`ModularAvatarMenuItem.Control.name`；若节点同时挂有 `jp.lilxyzw.lilycalinventory.runtime.MenuFolder`，同步写入 `menuName`（防止 LilyCal 编译阶段覆写）。
2. **简洁名词短语**：Toggle 本身即表示开关，直接写物品或功能名（如 `项链`、`手套`、`荧光照明`）；原版以 `OFF` 结尾的反向禁用项统一译作 `关闭X`（如 `PupilOFF` → `关闭瞳孔`、`CheekOFF` → `关闭腮红`）。
3. **方位区分语境**：手持道具及左右手势写 `左手` / `右手`（`左手小刀`、`右手 1`）；穿戴或身体左右局部写 `左侧` / `右侧`（`左侧鬓发`、`右侧鬓发`）。
4. **序号与多词分组**：
   - 中文名称与阿拉伯数字之间保留 1 个半角空格（`爪刀款式 1`、`微笑 2`、`槽位 1`）。
   - 多概念聚合菜单名使用中文间隔号 `・` 连接（`笑颜・得意`、`死鱼眼・害羞・傲娇・生气`）。
5. **技术品牌与原型编号处理**：
   - 行业专有名词与设备品牌保留英文原文（`Light Limit Changer`、`lilToon`、`QuestPro/Pico4Pro`、`VRC 光源体积`）。
   - 去掉创作期草案/试画编号前缀（如 `B1 淡香槟珊瑚红` → `淡香槟珊瑚红`），菜单内仅呈现最终可读命名。
6. **尊重现有结构**：汉化任务仅翻译并统一既有节点与外部子菜单文字，如需合并页面、新增文件夹或处理 `More` 溢出，按 [`ma-ndmf-menus.md`](../../vrc-avatar-editing/references/ma-ndmf-menus.md) 单独排布。

---

## 4. `Global/ExMenu` 资产归档与 Unity 图标导入规范

### 4.1 标准目录结构
参考同系列模型工程约定，所有跨预设/全局复用菜单副本与菜单图标集中置于作者根目录下 `0.Global/ExMenu/`（**注意不同工程的大小写与嵌套差异**：Mao/Shinano 为 `Assets/0.Rukani/0.Global/ExMenu`，Eku 为 `Assets/0.RuKani/PC/1.Global/ExMenu`，落盘前先核对实际目录）：

```text
Assets/<作者根>/[PC/]<0或1>.Global/ExMenu/
├─ Sub Menu/                                ← 外部 VRCExpressionsMenu 汉化隔离副本（多角色共存时再分 `Sub Menu/<AvatarTag>/`，如 `Another/`）
│  ├─ Gimmick_Knife.asset                   ← 命名建议：<分类>_<英文名>.asset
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

### 4.2 外部资产隔离、槽位预算与既有图标规则
- **多层外部子菜单必须成链隔离**：`MenuItem` 的 `MenuSource == 0 (MenuAsset)` 指向外部 `.asset` 时，先调用 `AssetDatabase.CopyAsset` 复制进 `Sub Menu/`；若副本中的某项（如 `knife.asset` 第 8 项 `knife option`）也是 `type=103` 并引用下一级 `.asset`，必须一并复制下级资产（如 `Gimmick_KnifeOption.asset`），将父副本对应项 `subMenu` 指向新副本后，再改场景节点的 `Control.subMenu`。改前排查场景内其他未激活角色（如 `Eku_AsteriaLycee_Mobile`）是否共用该资产；共享编号图标包（如 `Neon Party 512x`）只换槽位引用，不动原图。
- **迁入既有图标不断链**：如先前步骤已在别处创建永久图标（例如材质目录下 `Icons/`），统一使用 `AssetDatabase.MoveAsset(src, dst)` 移入 `ExMenu/Icons/<分类>/`，保持 `.meta` 与 GUID 完全不变。
- **`apply_menu_l10n.cs` 预演说明与漏网复查**：`dryRun = true` 尚未创建新复制的 `Sub Menu/*.asset`，对应 `node subMenu` 报 `MISSING` 属预期，须在 `dryRun = false` 后断言 `MISSING=0`；随后核对终验报告，防止类似 `Pocky`（原资产日文错字 `ステッィクお菓子`）入口 `MenuItem` 或 `ABT_Locomotion` 深层子菜单漏绑图标。
- **未激活角色 & 同步参数超限**：处理未激活角色（如 `Eku_Another_FBT`）时在脚本顶部填写 `targetAvatarName`；若终验见 `SyncedBits > 256`（如 Eku `333`/`302`），显式向用户报告待瘦身。

### 4.3 Unity 图标统一 `TextureImporter` 参数与绑定入口
由 `apply_menu_l10n.cs` 自动巡检并仅在参数不一致时触发 `SaveAndReimport()`（轮盘小图切勿开启 Mipmap 与 Streaming）：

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

**不同组件类型的图标绑定入口**：
- `ModularAvatarMenuItem` → `Control.icon`（同时挂 LilyCal `MenuFolder` 时同步写 `MenuFolder.icon`）
- `LightLimitChangerComponent` → `MenuIcon`
- `DynamicGestureManager` → `m_MainMenuIcon`
- 外部 `VRCExpressionsMenu` 资产 → 先 `CopyAsset` 隔离成独立副本，再改 `controls[i].icon` 并重指 `menuToAppend`

---

## 5. 常见 VRChat 插件特例速查

| 插件 | 编译期行为与约束 | 正确处理方式 |
| :--- | :--- | :--- |
| **`Light Limit Changer`** | 顶层名称由脚本硬编码为 `Light Limit Changer`，内部目录随系统/插件语言自带中文；`lilToon → VRC 光源体积` 下生成的 2 个边缘光滑条编译期无图标 | **禁止外包空子菜单改名**（防多点一层）；保留 `NO_ICON` 状态为预期行为 |
| **`NadeSystem`** | `Nade Sound` 与 `Naderare Sound` 下的 `nade1`~`nade4` 开关在 NDMF 构建期按音频资产动态生成，场景里不存在节点，无图标且不可提前汉化 | 根物体与内部树保持原英文名；直接修改 `Addons/NadeSystem` 及 `ExMenu/*` 各已有节点的 `ModularAvatarMenuItem.label` 与缺失图标（如 `Naderare Control/Enable`） |
| **`FermataFT`** | `FacialTracking` 节点用 `MenuSource=0` 引用包内 `Menu_FT.asset` | 保持原插件物体树不动；复制 `Menu_FT.asset` 为 `0.Global/ExMenu/Sub Menu/FermataFT_Menu.asset` 后汉化，改绑 `FacialTracking` 的 `Control.subMenu` 并给外层 `InstallTarget` 起英文名 `FermataFT` |
| **`Ochibichans`** | 根物体与 `Ochibichans CanBadge Base`（带徽章网格与动画）受路径与组件保护 | `Ochibichans` 与 `Ochibichans CanBadge Base` 作为冻结名只改 `label`；其下纯菜单层级（如 `Hyozyo Menu`、`FaceSet Menu`、`Face Option` 及其子项）全部改为无 `/` 的规范英文名与中文 `label` |
| **`LilyCalInventory MenuFolder` / `Prop`** | 若旧目录挂有 `MenuFolder`，插件运行时可能读取 `menuName` 与 `icon`；**直接读取未赋值的 `Prop.icon` 会抛 `UnassignedReferenceException`**；`CostumeChanger` 编译期（1.5.2 `MenuGenerator.cs:53-77`）生成 1 个文件夹 + 每个 `costumes[i]` 1 个 Toggle（不自动插入额外 `「开启」` 项） | 改 `ModularAvatarMenuItem` 时同步写入 `MenuFolder.menuName` / `MenuFolder.icon`；检测 `Prop.icon` 走 `SerializedObject`；实际页数以 NDMF 编译态为准 |
| **`おててストッパー (HandStopper)`** | 内建仅 Auto/JP/EN；`Menu destination` 只收已挂载的 `VRCExpressionsMenu` 资产 | 用空 `HandStopper.asset` + 同级 `MA MenuInstaller` 挂载；若用户要求汉化且无内建中文，备份后改 `Editor/HandStopperToggle.cs` L72–95（提醒插件升级会覆盖） |
| **`UruBlink`** | 默认外包一层冗余 `ギミック` 子菜单，入口名 `UruBlinkSwitch` | 将 `Addons/UruBlink` 的 `menuToAppend` 直指 `UruBlinkMenu_Shinano.asset` 拍平一层；依据 `.anim` 形态键语义译作 `水润眨眼` |
