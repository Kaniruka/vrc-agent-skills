---
name: vrc-shading-and-color
description: VRChat lilToon 皮肤质感、头颈接缝渐隐、360° 光照与 Light Limit Changer 调优、定制眼妆兼容，以及角色三档色调搭配、纯黑底 MatCap 与 UV 遮罩换色（Unity + MCP）。
---

# VRChat lilToon 质感、接缝光照与色调搭配（Unity + MCP）

统一负责 **lilToon 皮肤/头颈接缝/光照/定制眼妆兼容** 与 **角色三档渐进式配色改造**。通用 Unity/MCP 底座约束遵从 [`vrc-unity-core`](../vrc-unity-core/SKILL.md)；贴图显存与压缩档位判据直读 [`../vrc-texture-opt/references/tiers.md`](../vrc-texture-opt/references/tiers.md)。

## 按需加载的知识库与脚本

- **lilToon 皮肤基线、3D 头颈距离渐隐遮罩、360° 顶光与 `Light Limit Changer`、关闭靠近变黑、定制眼图合并与 `oishii_hada` 兼容** → 读 [`references/liltoon-skin-and-eyes.md`](references/liltoon-skin-and-eyes.md)
- **色感诊断（60-30-10）、Tier 1/2 材质编排、`_MainTexHSVG`、纯黑底 MatCap、Lookbook 排版与双模型分叉** → 读 [`references/harmony-and-lookbook.md`](references/harmony-and-lookbook.md)
- **Tier 3 贴图级换色：源图体检与 SMR 坐标反推 UV、连通域分离、多网格共用贴图 UV 遮罩换色（含皮革三段色带）、物理单调渐变轴、发尾渐变挑染、Oklab 四阶冷调与稀疏眼图** → 读 [`references/texture-recolor-and-gradient.md`](references/texture-recolor-and-gradient.md)
- **一键盘点全部材质色调槽位、共享冲突、已占 MatCap 通道与菜单/参数余量** → 运行 [`scripts/inspect_material_palette.cs`](scripts/inspect_material_palette.cs)

---

## 三档配色介入梯度（先轻后重）

| 档位 | 改动范围 | 适用场景 | 额外贴图显存 |
| :--- | :--- | :--- | :---: |
| **Tier 1 · 既有组合编排** | 仅切换已装发型/服装/眼睛材质球 | 各槽位自带多套配色，挑出最协调组合 | `0 MB` |
| **Tier 2 · 参数与分件拆分** | 克隆独立 `.mat`，调 **`_MainTexHSVG`**（线性 RGB）/ 阴影 / 边缘光 / 纯黑底 MatCap / 内衬发带分色 | 微偏色、发灰/发闷/奶油感或皮肤接缝/光照调优 | `0 MB`（新 MatCap 极小） |
| **Tier 3 · 贴图级重映射与 UV 遮罩** | 生成独立新贴图（渐变/挑染/纯银/鞋皮 UV 遮罩/半画幅瞳孔层/3D 脖颈渐隐） | 新色系、发尾挑染、共用贴图精准换色不串袜、与脸妆共存换瞳色 | 按 `tiers.md` 档位控制 |

---

## 四步标准质感与配色流程

### 第 1 步：只读盘点现状、共享风险与可变形态
1. 运行 [`scripts/inspect_material_palette.cs`](scripts/inspect_material_palette.cs) 核查当前穿戴变体、已占用 MatCap/Shadow 通道、同场景双模型共享与分叉（如 `Chibi_Mao` 原版 `body` vs 普通 `Mao` `body_CoolMakeup`）、可变造型开关（长短发、刘海放下、耳尾）以及已有同步 `Int` 预设与菜单空位（≤ 8 格）。

**完成判据**：色温/通道槽位、共享分叉清单、全部待预览造型开关与菜单空位全部实测列出。

### 第 2 步：根因诊断与零污染对比预览
1. **皮肤/接缝/光照/眼妆问题**：按 [`references/liltoon-skin-and-eyes.md`](references/liltoon-skin-and-eyes.md) 定位缺失通道或冲突槽位（如 `oishii_hada` 与 `Lumiere` 抢 `_MatCap2nd`、DXT 皮肤马赛克、`DistanceFade` 近距变黑）。
2. **配色搭配问题**：按 [`references/harmony-and-lookbook.md`](references/harmony-and-lookbook.md) 诊断冷暖/明度/材质冲突；Tier 1/2 在 `try/finally` 临时试配并原状还原，Tier 3 候选图先落盘工程外 `_预览输出\<任务>\`（拍板前零写入 `Assets/`）。
3. **固定机位目检**：按 `HumanBodyBones.Head` 机位拍摄覆盖全部形态（留足耳尖、尾尖与鞋底全身重心）的对比板，用 `read_file` 亲眼核查零接缝色差、暗部零抬亮、黑耳内无浅边、邻接部件零串色。

**完成判据**：预览板与原版对照经目检无伪影，正式 `Assets/` 与场景零改动。

### 第 3 步：备份、隔离落盘与零 bit 预设挂载
1. 用户拍板后保留 **Single Backup** 至 `_存档\<YYYYMMDD>_<任务>\`（若用户在会话中途做过其他改模，撤销失败眼包只做增量回滚，避免整景覆盖）。
2. 按目标模型分叉克隆独立 `.mat`，按 `vrc-unity-core` 同步 `TextureImporter`（0% Alpha 不透明发图优先 `alphaSource = None` + `DXT1`，平滑渐变/遮罩保 `BC7` 无 Crunch）；定制眼图合并核对原 `.meta` `sRGBTexture`、锁定 `pupil_x`/`highlight_ALL_x`，并在保存后直读磁盘 `.mat` YAML 核对 `m_CustomRenderQueue`（如透明脸 `2450`）。
3. 扩展发色/换色菜单优先复用已有同步 `Int`（新增同步 bit = `0`）；克隆 `ModularAvatarMaterialSwap`（PascalCase `From`/`To`）重指 `m_root.targetObject` 并断言零跨角色引用；配套 `256×256` 统一底色头像图标归档至 `0.Global/ExMenu/Icons/`。

**完成判据**：新资产与图标导入参数回读命中、受保护原资产 SHA256 零改动、菜单未触发 `More` 溢出。

### 第 4 步：永久资产实拍验收与保存
1. 用已落盘永久材质对全部目标角色重拍验收图目检（双模型分拍验证不串妆），若挂载了 `MA MaterialSwap` / 菜单则在 Play Mode 或内存 NDMF 编译核实精确命中与参数合规（≤ 256 bit）。
2. 执行 `vrc-unity-core` Closing Gate，恢复场景默认激活角色并保存场景（`isDirty == false`）。

**完成判据**：永久资产实拍通过、NDMF 编译 100% 命中、原文件 SHA256 一致、场景已保存。
