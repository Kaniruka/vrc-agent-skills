---
name: vrc-face-sculpting
description: >-
  VRChat 角色捏脸与多风格面型拓展（Unity + MCP）。
  用于：基于 FX 安全常驻 BlendShape 生成 6–12 种差异化风格正/侧对比画廊、
  跨风格五官混搭与微调，以及处理 Avatar Blink Fix / FaceEmo / Triturbo FT 排除与回归门禁。
---

# VRChat 角色捏脸与多风格拓展（Unity + MCP）

面向 VRChat 角色 `Body` 网格的**非破坏、FX 安全**常驻捏脸闭环。通用 Unity/MCP 硬约束（CodeDom C# 6、`_存档\` 单份备份、`RenderTexture` 释放、Console 基线）沿用 [`vrc-avatar-editing`](../vrc-avatar-editing/SKILL.md)。

## 按需加载的参考与脚本

- **12 种风格原型矩阵、跨素体五官分域词典、4 轴混搭语法与幅度标尺** → 读 [`references/style-archetypes.md`](references/style-archetypes.md)
- **FX / 面捕 / `Avatar Blink Fix` / `FaceEmo` 冲突排查与排除名单门禁** → 读 [`references/fx-and-blink-safety.md`](references/fx-and-blink-safety.md)
- **一键扫描脸部网格、FX 动画锁定形状与安全可捏 BlendShape** → 运行 [`scripts/scan_face_blendshapes.cs`](scripts/scan_face_blendshapes.cs)

---

## 核心原则

1. **安全集先行**：写入或试捏任何权重前，先实测扫描动画层与排除表，只驱动未受 FX/Gesture/FT/FaceEmo 运行时覆盖的常驻形状。
2. **零污染出画廊**：在用户拍板前，所有风格试捏都在 `try/finally` 中临时应用并离屏抓拍，拍完逐项还原为原始权重，不改场景或资产。
3. **正/侧双视角同框**：每款风格同时输出**正脸 + 3/4 侧面**并附带**原版基准卡**；侧面专门暴露下巴回缩、鼻梁扁塌、睫毛悬浮与刘海穿模。
4. **锁定既有眼妆与防覆盖**：保留当前眼包要求的常驻开关（如 `pupil_x = 100`、`highlight_ALL_x = 100`），并同步检查 ABF 与 FaceEmo 的眼皮排除设置。

---

## 四步标准捏脸流程

### 第 1 步：基线审计与安全形状分区（只读）

1. 核对 `Application.dataPath` 与激活的 `VRCAvatarDescriptor`，运行 [`scripts/scan_face_blendshapes.cs`](scripts/scan_face_blendshapes.cs)。
2. 确认三张清单：
   - **当前非零基线权重**（含 `pupil_x`、`highlight_ALL_x` 等眼包锁定项）；
   - **`ANIMATED_LOCKED`**（含 `VRCAvatarDescriptor` 的 `EyeLook` / `LipSync` / `FaceTracking` 原生锁，以及 `FX`/`Gesture`/`Action`/`Additive`/`Base`/`MA MergeAnimator` 动画曲线驱动的形状）；
   - **`SCULPT_SAFE`**（按脸型 / 眼睑 / 睫毛 / 瞳孔高光 / 嘴 / 眉自动归组的可用常驻形状）。
3. 若角色同时装有 `Avatar Blink Fix`、`FaceEmo` 或 `Triturbo FT`，按 [`references/fx-and-blink-safety.md`](references/fx-and-blink-safety.md) 检查基线眼皮形状是否会被重置或覆盖。

**完成判据**：安全可捏形状表、当前非零基线、动画/排除冲突项全部实测列出，场景保持零改动。

### 第 2 步：零污染多风格画廊（默认 6 选，按需拓展至 12）

1. **选档**：默认从 [`references/style-archetypes.md`](references/style-archetypes.md) 挑 **6 种拉开轮廓与眼神反差的原型**（例如软萌圆脸、上挑猫系、清冷御姐、厌世下至、垂眼狗狗、精致娃娃，或按用户点名气质从拓展风格 G–L 选入）；用户要求“多来点 / 拓展风格”时分两批输出至 12 款。
2. **映射并防过量**：按真实网格可用形状逐域映射（不同素体命名各异，以 `scan_face_blendshapes.cs` 输出为准）；单脸形/眼睑组合先控在自然区间，避免极端叠加引起睫毛裂开或下巴折角。
3. **离屏抓拍与拼板**：
   - 用 `Animator.GetBoneTransform(HumanBodyBones.Head)` 计算固定正脸与 3/4 侧面机位（参考 `capture_avatar_views.cs`），统一光照与背景；
   - `try` 中临时写入各风格权重 → `BakeMesh` 或刷新渲染出图（Edit Mode 改 BlendShape 后先确认离屏渲染确实刷新顶点，必要时用 `BakeMesh(mesh, true)` 到临时 `MeshRenderer`）；`finally` 中完整恢复原全部权重并断言与基线一致；
   - 合成「总览对比大图 + 每款正/侧详情卡 + 原版基准卡」到 `<Project>\_预览输出\face_sculpt\`，并用读图工具**亲眼检查**每张图无闭眼穿帮、无浮空瞳孔、无睫毛脱离、无刘海遮眼。

**完成判据**：总览板、原版基准卡与全部候选正/侧卡均已目检通过，场景权重 100% 还原为基线且 `isDirty` 未被额外污染。

### 第 3 步：拍板、混搭微调与备份落盘

1. 将总览图与简表（编号、风格名、五官特征、适合气质）交给用户拍板；支持按 [`references/style-archetypes.md`](references/style-archetypes.md) §3 的 **4 轴混搭语法**（脸型骨相 × 眼型神态 × 睫毛浓淡 × 唇眉情绪）二次出对比。
2. 用户选定最终款后，将当前 `.unity` 场景字节级备份至 `_存档\<YYYYMMDD>_face_sculpt_<风格名>\`。
3. 仅写入获准的常驻 BlendShape 权重（保留眼包锁定项与未涉及通道原值），调用 `EditorUtility.SetDirty(smr)`。

**完成判据**：备份已落盘、目标 `Body` 网格精确写入并回读核对全部获准权重与锁定项。

### 第 4 步：眨眼/表情回归验收与保存

1. **视觉终验**：复拍最终正脸 + 3/4 侧（若改幅度较大再补拍闭眼/微笑 `BakeMesh` 预览），确认无穿模、无浮空瞳孔、无眼皮错位。
2. **联动收尾**：若修改涉及基线眼皮或嘴部形状且工程装有 `FaceEmo` / `Triturbo FT` / `ABF`，按 [`references/fx-and-blink-safety.md`](references/fx-and-blink-safety.md) 同步更新 `ExcludedBlendShapes` / `Reset_Eye_*_{Both,Left,Right}.anim` / `Reset_Mouth.anim` / `fixFTBlendShapes = true`，然后重跑 `FaceEmo`「应用到角色」。
3. 核对 Unity Console 无新增报错后执行 `EditorSceneManager.SaveScene(scene)`，确认 `isDirty == false`。

**完成判据**：终验图目检通过、AB/FaceEmo/FT 防覆盖已核实、Console 零新增报错、场景已保存。
