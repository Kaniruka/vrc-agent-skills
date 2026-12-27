---
name: vrc-color-matching
description: >-
  VRChat 角色色调搭配与配色改造（Unity + MCP）。
  用于：基于已有发型/服装/眼睛/妆容组合协调色调（既有材质 Lookbook 编排、分件内衬拆分、
  纯黑底金属 MatCap 与阴影精调、发尾渐变与挑染、多网格共用贴图 UV 遮罩精准换色），
  以及 MA MaterialSwap 零额外 bit 预设挂载。
---

# VRChat 角色色调搭配与配色改造（Unity + MCP）

以**先低成本协调、再渐进精调、零污染预览、资产严格隔离**为原则，基于角色当前已有的发型、服装、眼睛与妆容组合调出协调配色。通用 Unity/MCP 硬约束沿用 [`vrc-avatar-editing`](../vrc-avatar-editing/SKILL.md)；显存与压缩档位判据沿用 [`vrc-texture-opt`](../vrc-texture-opt/SKILL.md)。

## 按需加载的参考与脚本

- **色感诊断、60-30-10 配比、Tier 1/2 材质与纯黑底 MatCap 调优、Lookbook 画板规范、双模型分叉与眼部合成** → 读 [`references/harmony-and-lookbook.md`](references/harmony-and-lookbook.md)
- **Tier 3 贴图级换色：多网格共用贴图 UV 遮罩换色（含皮革三段色带）、发尾渐变挑染、四阶冷调色带与稀疏眼图生成** → 读 [`references/texture-recolor-and-gradient.md`](references/texture-recolor-and-gradient.md)
- **一键盘点当前角色全部材质色调槽位、共享冲突、已占通道与菜单/参数余量** → 运行 [`scripts/inspect_material_palette.cs`](scripts/inspect_material_palette.cs)

---

## 三档介入梯度（先轻后重）

| 档位 | 改动范围 | 适用场景 | 额外贴图显存 |
| :--- | :--- | :--- | :---: |
| **Tier 1 · 既有组合编排** | 仅切换已装发型/服装/眼睛材质球 | 服装、头发、眼睛均自带多套配色，需挑出最搭组合 | `0 MB` |
| **Tier 2 · 材质参数与分件拆分** | 克隆独立 `.mat`，调 **`_MainTexHSVG`**（线性 RGB）/ `_Color` / 阴影 / 边缘光 / 纯黑底 MatCap / 内衬发带分色 | 现有组合微偏色或没质感（发灰/发闷/奶油感），需提升层次与呼应 | `0 MB`（新 MatCap 极小） |
| **Tier 3 · 贴图级重映射与 UV 遮罩** | 生成独立新贴图（渐变/挑染/银色纯化/鞋皮 UV 遮罩/半画幅瞳孔层） | 要求全新发色系、发尾挑染、纯黑鞋改棕皮且不串袜、或与脸妆共存换瞳色 | 按 `vrc-texture-opt` 控制 |

---

## 四步标准色调搭配流程

### 第 1 步：盘点现有组合、共享风险与状态变体（只读）

1. 核对 `Application.dataPath` 与激活的 `VRCAvatarDescriptor`，运行 [`scripts/inspect_material_palette.cs`](scripts/inspect_material_palette.cs)。
2. 明确四项事实：
   - **当前穿戴与可换变体**：现有头发、耳尾、服装、鞋袜、眼睛、妆容各自有哪些可切换材质或 `CostumeChanger` 槽位；
   - **共享资产与双模型分叉**：哪些 `.mat`/`.png` 被同场景另一角色共用（如 `Chibi_Mao` 用原版 `body` vs 普通 `Mao` 用 `body_CoolMakeup`）；
   - **造型形态开关**：排查长短发切换（`HairLong`）、刘海放下（`ponpa off`）、耳尾部件，避免大轮预览后补拍漏网形态；
   - **预设扩容空间**：查看已有同步 `Int` 参数（如 `Mao_HairColor`）与目标菜单首页剩余空位（≤8 格不翻页）。

**完成判据**：当前组合色温/槽位、共享与分叉清单、全部待预览造型开关、参数与菜单空位全部实测列出。

### 第 2 步：色感诊断与零污染 Lookbook 对比板

1. 按 [`references/harmony-and-lookbook.md`](references/harmony-and-lookbook.md) §1 诊断当前不搭的根因（冷暖冲突 / 明度失衡 / 金属与哑光打架 / 缺视觉重心 / 混搭干扰用户明确要求“分开的风格”）。
2. 按选定 Tier 制作候选方案：
   - **Tier 1 / 2**：在 `try/finally` 中临时切换材质球或临时克隆参数渲染，**拍完原状还原**；
   - **Tier 3**：按 [`references/texture-recolor-and-gradient.md`](references/texture-recolor-and-gradient.md) 在工程外 `_预览输出\<任务>\` 生成候选贴图并临时预览（**拍板前不写入 `Assets/`**）。
3. **抓拍与排版**：固定 `Head` 骨骼机位（`front` / `head_short` / `long_front` / `long_back` / `short_back`，确保猫耳尖、尾巴尖、鞋底全身重心不被裁切），合成总览对比板、独立四视角卡与色卡；用户需自行排版时同步保留无字原图。用读图工具**亲眼检查**暗部是否被 MatCap 抬亮、背面是否发浅、黑耳内有无浅边、堆堆袜等邻接部件有无串色。

**完成判据**：候选对比板与原版对照经目检无裁切/串色/发灰伪影，正式 `Assets/` 与场景零改动。

### 第 3 步：拍板、隔离落盘与菜单挂载

1. 用户拍板选中款（及是否仅单角色或双模型同步）后，将改动前 `.unity` 场景与涉及原资产单份备份至 `_存档\<YYYYMMDD>_<任务>\`。
2. **资产隔离与导入规范**：
   - 复制独立 `.mat` 到当前角色专属目录（双模型涉及眼色时分别基于各自 `body` 与 `body_CoolMakeup` 克隆）；
   - 新增/重烘模型贴图（发/耳尾/眼/MatCap）务必同步 `TextureImporter`：`mipmapEnabled = true`、`streamingMipmaps = true`（UI 头像图标反之均设为 `false`）、无 Alpha 不透明发图用 `alphaSource = None` + `DXT1`（平滑渐变/带 Alpha 留 `BC7`，关 Crunch）；
   - 涉及定制眼图合成或覆盖时，核对官方 `.meta` `sRGBTexture`、`pupil_x` / `highlight_ALL_x`，保存后直接核对磁盘 `.mat` YAML 的 `m_CustomRenderQueue`（如 Shinano 脸需 `2450`）。
3. **预设挂载**：扩展已有发色切换菜单时优先复用同步 `Int`（默认 8 bits，VRChat 新版 SDK 支持自定义缩减位宽至 2–8 bits，`localOnly` 占 0 bits；如 `Mao_HairColor = 4, 5...`，**新增同步参数 = `0 bit`**）；克隆 `ModularAvatarMaterialSwap`（其 `m_swaps` 字段为 PascalCase `From` / `To`）必须重指 `m_root.targetObject` 并断言零跨角色引用；配套渲染统一背景色的 `256×256` 头像图标并放入 `0.Global/ExMenu/Icons/`。

**完成判据**：所有新资产与图标导入参数已回读核验、受保护原 `.mat` SHA256 零改动、菜单未触发 `More` 溢出。

### 第 4 步：永久资产实拍验收与保存

1. 直接使用已落盘永久材质对**全部目标角色**重拍验收图（双模型分别验收不串妆容），亲眼核对与已拍板预览一致。
2. 挂载了 `MA MaterialSwap` / 菜单时，在 Play Mode（或内存 NDMF 编译）核实克隆态材质精确命中、无多余翻页、参数占用合规（≤256 bit）。
3. 退回 Edit Mode 复查 Console 零新增报错，恢复场景默认激活角色，执行 `AssetDatabase.SaveAssets()` 与 `EditorSceneManager.SaveScene(scene)`（确认 `isDirty == false`）。

**完成判据**：永久资产双模型实拍通过、NDMF/Play Mode 命中 100%、原资产 SHA256 未变、场景已保存。
