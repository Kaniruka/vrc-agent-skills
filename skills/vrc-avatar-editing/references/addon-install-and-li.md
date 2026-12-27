# 插件安装、LilyCalInventory 体系、硬编码搬家与第三方资产排查

用于：在已有角色上安装/迁移服装、发型、眼妆、皮肤与手势/抚摸插件，判断走 `lilycalInventory (LI)` 还是 `Modular Avatar (MA)`，排查 Write Defaults (WD) 冲突、硬编码路径破着色器与第三方常见资产 bug。

---

## 1. 开关体系选型：优先沿用角色既有体系（LI vs MA）

**开工前先扫角色已装开关组件**：若角色服装已使用 `lilycalInventory (LI)`（如 `CostumeChanger` / `MenuFolder` / `ItemToggler`），优先继续走 **LI**，不要混搭 `ModularAvatarObjectToggle`。

| 对比项 | `lilycalInventory` (`ItemToggler` + `CostumeChanger`) | `ModularAvatarObjectToggle` |
| :--- | :--- | :--- |
| 实测 FX 层数（Shinano `Rosa` 13 开关） | 迁入 LI 后编译 FX 层 **`110 → 93`（−17 层）** | 每个开关容易膨胀出独立 `MA/RC Effect` 层 |
| 跨部位联动形态键（如鞋跟 `Toe_heels`） | 用 `ItemToggler.blendShapeModifiers` 直接取代独立 Boots FX 控制器 | 需另配动画或 FX，易与 `CostumeChanger` 重复冲突 |
| 散落根节点原装衣物互斥换装 | 原物体留原位不改层级；把原开关与反向内搭/缩体 BlendShape 迁入 LI `ItemToggler` + `CostumeChanger`，由 `Modifier.ResolveMultiConditions` 自动解冲突 | 双轨驱动 `m_Enabled` 易在共享缩体 BlendShape 上打架 |
| 扩展第 3 套服装 | 直接复制 `CostumeChanger` 上一套槽位（自动继承 `body_b` 缩体与 `outer_on` 清零） | 需手工对齐全部互斥条件 |
| 默认显示开关防卡死 | `defaultValue = true`, `ObjectToggler.value = false`, `isSave = true`, `isLocalOnly = false` | **必须配 `m_inverted = true, Active = false`**（`Active = true` 且 `m_inverted = false` 会导致 `Branch 0 = 1`，关不掉！） |

**跨组件硬约束**：
- **`ModularAvatarMenuItem.Control.type`**：`Toggle = 102`、`SubMenu = 103`（绝不可填 `1`/`2`，否则触发 `BuildFrameworkOptimizeHook` 报错中止，角色变 `<Name> (Preprocess hooks failed)`）。
- **`SubMenu` 空参数铁律**：`Control.type = 103` 的节点必须保持 `Control.parameter.name = ""`、`Control.value = 0`；残留参数（如 `Mao_Costume = 1`）会导致**仅打开文件夹就自动触发换装**，并与 LI 的 `*_Local` / `*_Bool0` 冲突。
- **跨角色克隆 `ModularAvatarMaterialSwap`**：必须把 `m_root.targetObject` 重指到目标角色，断言零跨角色引用。
- **参数超 256 bit 先瘦身**：删掉已废弃动画的 FX 层、死 BlendTree 与无用 `ExpressionParameters`（Mao 实测未压缩下 `273 → 242 / 256 bit`）；同时留意编译后是否出现重复层（如 `Modular Avatar: MMD Dummy x2`）。

---

## 2. 插件目录搬家与硬编码路径红线

不要默认把所有插件都拖进 `Assets/0.Rukani/5.Addon/`。搬家前先查源码中的 `Assets/` 硬编码（避免用文本 grep 扫二进制 `.dll` 把 UTF-16 NUL 污染日志）：

| 插件 | 默认路径是否硬编码 | 搬家结论与验证要点 |
| :--- | :---: | :--- |
| **`FaceEmo`** | 是（4 个编辑器类硬编码 `Assets/Suzuryg/FaceEmo/` 下 `AutoBackup`/`Generated`/`Prefabs`/`Imported`） | **保持原位不动** |
| **`Avatar Blink Fix`** | 是（`LEMONERU.ABF.Core.dll` 硬编码 `Assets/LEMONERU/Avatar Blink Fix/`） | **保持原位不动** |
| **`おててストッパー (HandStopper)`** | 是（5 个源码文件硬编码 `Assets/Mag-Works/おててストッパー/`：`Shaders/HandStopperLilInsert.hlsl` L1、`HandStopperVertexInput.hlsl` L11、`Editor/HandStopperSupport.cs` L20、`HandStopperPoiyomiShaders.cs` L16、`HandStopperPcssShaders.cs` L20） | 推荐留原位；若强行搬家必须同步改齐这 5 个文件并重编全部 shader（注意插件升级会复建原目录） |
| **`Triturbo/Shinano_FT`** | 可配置（`m_AvatarAssetFolders` 仅作最后兜底搜索） | 可安全搬迁，建议同步更新 `m_AvatarAssetFolders` |

**Edit Mode 着色器盲区（极其重要）**：`HandStopper` 等插件在 Edit Mode 下仍显示原版 `lilToon`，直到 Play Mode / Build 才把材质切到 `Hidden/MagWorks/HandStopper/ltspass_opaque`——硬编码路径失效时 **Edit Mode `pinkPixels = 0`，进游戏全身紫红**。验搬家必须对构建克隆体/切换后 shader 做离屏渲染验证。

---

## 3. 手部/抚摸插件兼容性与 Write Defaults (WD) 特例

| 插件 | 同步参数 | WD 与核心踩坑 |
| :--- | :---: | :--- |
| **`おててストッパー` v1.1.15** | 9 bit（开/关+容差） | NDMF `BuildPhase.Optimizing` 运行在 AAO 与 `FuwaShadow` 之后；根及父链须正均匀缩放；**`Menu destination` 只收已挂载的 `VRCExpressionsMenu` 资产且角色须有 ≥1 启用的 MA MenuInstaller**（`Children` 模式用空资产 + 同级 `MA MenuInstaller` 挂载）；**勿勾 `Do not add synced parameters`**（会锁死游戏内开关） |
| **`SoftFingers` 2.02（ふにゃ指）** | 9 bit | 压缩包内乱码子目录含旧版 `1.01/2.00/2.01`，**只导外层 `2.02`**；**WD 禁改铁律**：`SoftFingers_OnRadial` / `Initialize` 含空状态 `_`，若强设 `matchAvatarWriteDefaults = true` 会把 10 根手指 PhysBone 重置回启用导致开关失效！因无他层竞争这些 PB，保持 `WD OFF` 安全 |
| **`NadeSystem`** | V4.4 约 22~25 bit | 切勿与 V1.0 并装；7 个 `MA MergeAnimator`（`AudioScaling`/`FootAudioScaling` 单状态）实测可安全统一为 `matchAvatarWriteDefaults = true` |
| **`HeartKiss`** | — | 全状态关键帧齐全，实测可安全设为 `matchAvatarWriteDefaults = true` |
| **`HandGestureEX` v1.0** | 16 bit | Gesture 层；关闭时会用 `VRCAnimatorLayerControl` 将 L1–L8 权重归零；内部 WD 混合（25 ON / 71 OFF） |
| **`massage_hand_geture` v1.2.1** | 10 bit | Gesture 层；内部 WD 混合（5 ON / 32 OFF），默认 `New State`（`dummy.anim`）为 **`WD = 1` 且关闭时不归零层权重**，与其他手势包共存时易把手指拉回默认态 |
| **`F_ふかなで` 1.00** | 1 bit | Gesture 层；含 Shinano 内置 CHS 预设 |

4 套手势包同时安装（互斥启用）合计 `36 bit`；全栈含 NadeSystem V4.4 + HandStopper 约 `41~60 bit`。

---

## 4. 眼睛、皮肤、发色与第三方衣发排坑清单

### 4.1 定制眼睛与 `oishii_hada` 皮肤兼容
- **Shinano 浮动 3D 瞳孔/高光**：眼贴图自带瞳孔时（如 `Berrixy_YYShinano`、`Lumiere Ciel Drops`）必须置 **`pupil_x = 100`**；`Lumiere Ciel Drops` 官方还要求 **`highlight_ALL_x = 100`**。目检前先查官方 `.mat`/`.meta` 和说明书，避免“闭眼觉得正常”漏掉浮空灰椭圆。
- **贴图合并、官方 `sRGB` 与渲染队列**：合并眼图与 `Shinano_face.png`、校验原包 `.meta` `sRGBTexture`、以及保存后核对磁盘 `.mat` YAML `m_CustomRenderQueue: 2450` 等细则统一见 [`../../vrc-color-matching/references/harmony-and-lookbook.md`](../../vrc-color-matching/references/harmony-and-lookbook.md) §4（单一事实源）。
- **`oishii_hada` × `Lumiere Ciel Drops` 碰撞**：`Lumiere` 已占用 `_MatCap2nd`（`92.png`, `BlendMode=1` Add），直接点 `Skin-oishii hada face.asset` 会覆写为 `mat_03.png`（`BlendMode=3` Multiply）；改把 `mat_03.png` 迁入空闲的 **`_MatCap`（第 1 层，`BlendMode=3` Multiply，关闭 `EnableLighting`）**。解包后修复乱码文件名 `body soft (ツヤ感弱め).asset` 并保留原 GUID。
- **外置妆容包隔离**（如 `Mao Cool Makeup`）：在 `<AvatarDir>/Materials/CoolMakeup/` 建独立材质并断言另一体型角色 0 引用；换特典瞳孔（`omake/`）时同步更新 `_MainTex` 与 `_EmissionMap`。
- **增量回滚原则**：当用户在会话中途改了发型/衣服/捏脸时，撤销失败眼包只还原材质引用、相关 BlendShape（如 `pupil_x = 0`）并删隔离目录，**不要用旧 `Scene.unity` 备份整景覆盖**。

### 4.2 配色搭配分流与第三方衣发常见 bug
- **发尾渐变、纯黑底 MatCap、Lookbook 搭配与双模型眼部分叉**：已独立沉淀至技能 [`vrc-color-matching`](../../vrc-color-matching/SKILL.md)（跨素体复用前仍需核对 `.fbx.meta` 材质 GUID）。
- **第三方衣发常见隐患扫描项**：
  1. 动画绑定错写 `Armature/` 而实际挂在 `Armature.1/`（如 `Neko Tied Bob` 4 个耳环 clip）；
  2. Animator 漏回跳转移（如 `Front_3 → Front_0`）；
  3. 同一形态键在 `CostumeChanger` 与独立 FX 中重复驱动（如 `Toe_heels = 100`）；
  4. 底裤/打底叠穿（如 `Cloth_under_shorts` vs `Sina Panty`）；
  5. 新衣服 `MenuFolder` 缺 `parentOverrideMA` 且 `MenuSource = 0`（如 `Syzygy`），会在父级冒出重复入口且子菜单为空——对齐同角色既有正常服装（如 `Stryde`）补齐。
