# 轮盘排布、LI vs MA 开关选型与 256-bit 参数瘦身指南

本页覆盖 Modular Avatar / NDMF / `lilycalInventory (LI)` 菜单架构、组件精确字段、256-bit 同步参数瘦身与安全删参，以及第三方衣发常见菜单隐患。插件目录搬家与 WD 规则见 [`../../vrc-unity-core/references/plugins-and-wd.md`](../../vrc-unity-core/references/plugins-and-wd.md)。

---

## 1. 开关体系选型：优先沿用角色既有体系（LI vs MA）

开工前先扫角色既有服装开关：已用 `lilycalInventory (LI)`（`CostumeChanger` / `MenuFolder` / `ItemToggler`）时继续走 LI，避免与 `ModularAvatarObjectToggle` 混搭。

| 对比项 | `lilycalInventory` (`ItemToggler` + `CostumeChanger`) | `ModularAvatarObjectToggle` |
| :--- | :--- | :--- |
| 编译后 FX 层数（实测 13 开关） | 迁入 LI 后 **`110 → 93`（−17 层）** | 易膨胀出独立 `MA/RC Effect` 层 |
| 跨部位联动形态键（如 `Toe_heels`） | 用 `ItemToggler.blendShapeModifiers` 取代独立 FX 控制器 | 需另配动画或 FX，易与 `CostumeChanger` 打架 |
| 扩展新套装互斥换装 | 复制 `CostumeChanger` 上一套槽位，自动继承缩体与互斥 | 需手工对齐全部互斥条件 |
| 默认显示开关防卡死 | `defaultValue = true`, `ObjectToggler.value = false`, `isSave = true`, `isLocalOnly = false` | **配 `m_inverted = true, Active = false`**（配 `Active = true, m_inverted = false` 会导致关不掉） |

### MA 菜单核心组件与精确序列化字段

- **`Control.type` 整数枚举**：`101` = Button、`102` = Toggle、**`103` = SubMenu**、`201` = TwoAxisPuppet、`202` = FourAxisPuppet、`203` = RadialPuppet（错填 `1`/`2` 会触发 `BuildFrameworkOptimizeHook` 中止构建）。
- **`SubMenu (103)` 空参数铁律**：保持 `Control.parameter.name = ""` 与 `Control.value = 0`，否则打开文件夹即写入参数触发误换装。

| 组件 | 作用 | 关键 `SerializedProperty` 路径 |
| :--- | :--- | :--- |
| `ModularAvatarMenuInstaller` | 声明菜单挂载点 | `menuToAppend`（为空则读同物体 `MenuItem`/`MenuGroup`）；`installTargetMenu`（为空装到根菜单） |
| `ModularAvatarMenuItem` | 定义按钮/开关/子菜单 | `label`（为空取 `gameObject.name`）、`Control.name`、`Control.icon`、`Control.type`、`Control.subMenu`、**`MenuSource`（`0 = MenuAsset`, `1 = Children`）**、`isDefault`、`automaticValue` |
| `ModularAvatarMenuGroup` | 原地展开直属子菜单（不建文件夹） | `targetObject`（为空展开自身子物体） |
| `ModularAvatarMenuInstallTarget` | 跨层级重定向插件菜单占位符 | `installer`（指向目标插件上的 `ModularAvatarMenuInstaller`） |
| `ModularAvatarObjectToggle` | 同物体菜单驱动显隐 | `m_objects`（小写），每项含 `Object.referencePath`、`Object.targetObject`、`Active` |

---

## 2. 非破坏总控布局模式（`_菜单排布`）

1. **隔离根菜单**：复制原 `expressionsMenu` 为独立副本并清空 `controls`，赋给当前角色（原资产一字不动）。
2. **建总控节点**：在角色根下建空物体 `_菜单排布`，挂 `ModularAvatarMenuInstaller`（两槽留空）+ `ModularAvatarMenuGroup`。
3. **按页控 ≤ 8 格**：
   - 插件或既有菜单 → 放空子物体 + `ModularAvatarMenuInstallTarget` 指回原插件物体（保持原插件本体在原位不动，避免破坏 `BoneProxy`/`MergeArmature`/`ObjectToggle` 路径）；
   - 新建聚合文件夹 → `ModularAvatarMenuItem`（`Control.type = 103`, `MenuSource = 1`），其下放原生子菜单与各插件 `InstallTarget`；
   - 清理旧菜单且父容器变空时（如清空 `Preset/Clothes` 后 `Preset` 变空），同步移除空父容器防根轮盘留空壳。
4. **安全处置僵尸开关**：扫描跨角色指向其他角色或场景根的僵尸 `ObjectToggle` / `MenuInstallTarget`（校验 `IsChildOf(avatar.transform)`），移入未激活容器 `_已停用旧开关`（可逆）或确认无外部引用后删除。

---

## 3. 256-bit 同步参数瘦身与安全删参规约

VRChat 同步参数硬上限为 **256 bits**（Bool = 1，Int/Float = 默认 8，新版 SDK 支持自定义 2–8 bits，`localOnly` = 0）。当 `dump_ndmf_menu.cs` 报告超限（如 Eku 实测 `302–333 / 256`）时，按优先级瘦身：

1. **先查共享参数表**：检查 `VRCAvatarDescriptor.expressionParameters` 是否被同场景多角色共用（如 `Eku_FBT` 与 `Eku_Another_FBT` 共用同一 `.asset`）；仅改单角色时先 `CopyAsset` 隔离，用户明确同步两角色时再共同修改。
2. **清理零引用死参数（无风险）**：对照全部合并后 AnimatorController，删掉声明在 `MA Parameters` 但动画控制器 0 引用的死参数（如 `Only default`）与已废弃 FX 层/死 BlendTree，同时检查是否重复合并了 `Modular Avatar: MMD Dummy x2`。
3. **安全移除带默认形态的体态参数（Safe Parameter Neutralization）**：
   - **高危坑**：像 `BreastSize`（8 bit）在 `FX_Eku::Breast` 中原默认 `0.5`；若直接从 `VRCExpressionParameters` 删掉 `BreastSize`，游戏内参数默认回落为 `0.0`，立刻把胸型拉成 `Breast_small = 100`！
   - **标准修法**：删参数前，先在对应 FX 控制器把目标层 `defaultWeight` 设为 `0`、清空 `state.motion`（保留层槽位不删除以保层索引）并把参数 `defaultFloat` 还原至中位（如 `0.5`）；随后从参数表与菜单移除入口。
4. **高耗玩具/工具与位宽优化**：
   - 核实 `EXT_REFS == 0` 后卸载非必要高耗道具（如 `Pocky` 省 33 bit、`CafeItems` 省 27 bit，或把二值 `Int` 改为 `Bool` 省 7 bit）；
   - 将仅本地可见的调试/说明开关（如握手测试开关）设为 `localOnly`（0 bit）；
   - 已换用 `FaceEmo` 时可评估移除无菜单入口的旧表情切换 `Int`（如 `FC` 省 8 bit）。

---

## 4. 常见第三方衣发与插件菜单隐患

- **动画骨路径错位**：部分发型耳环动画写 `Armature/` 而实际在 `Armature.1/`。
- **状态机漏回跳**：如 `Front_3 → Front_0` 缺少回跳转移导致轮盘切换卡死在最后一档。
- **双轨驱动同一形态键**：`CostumeChanger` 与独立鞋靴 FX 同时驱动 `Toe_heels = 100` 引发冲突。
- **`MenuFolder` 缺 `parentOverrideMA`**：新衣服 `MenuFolder` 缺 `parentOverrideMA` 且 `MenuSource = 0`（如 `Syzygy`）会在父级冒出重复空入口——对齐同角色既有正常服装补齐。
- **双组件图标同步**：同一节点同时挂 `MenuFolder` 与 `ModularAvatarMenuItem` 时同步写入两者图标与显示名。
- **NDMF 内存编译备注**：`OverrideTemporaryDirectoryScope(null)` 遇 `lilycalInventory` 会稳定输出 6 条无害 `Cloner.cs:27 sameAssetFile`；编译后部分图标会变为无名内存 `Texture2D`（非 `null` 即正常绑定）。
