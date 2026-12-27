---
name: vrc-face-and-expressions
description: VRChat 角色捏脸（6–12 风格正/侧画廊与四轴混搭）、表情动画时长与抚摸碰撞体排障，以及 FermataFT/Triturbo FT、ABF 与 FaceEmo 防覆盖协同（Unity + MCP）。
---

# VRChat 捏脸、表情动画与面捕协同（Unity + MCP）

面向 VRChat 角色 `Body` 网格的**非破坏、FX 安全**常驻捏脸与面捕/表情/抚摸交互排障闭环。通用 Unity/MCP 底座约束（隔离、单份备份、CodeDom、Play Mode/GestureManager、禁活体 `SampleAnimation`、Console 与保存门禁）遵从 [`vrc-unity-core`](../vrc-unity-core/SKILL.md)。

## 按需加载的知识库与脚本

- **12 种风格原型矩阵、跨素体 7 大五官分域词典与 4 轴混搭语法** → 读 [`references/style-archetypes.md`](references/style-archetypes.md)
- **面捕（FermataFT / Triturbo FT）、ABF（防双重扣减/过闭埋睫毛）、FaceEmo、抚摸碰撞体与表情动画时长一致化排坑** → 读 [`references/ft-abf-expressions.md`](references/ft-abf-expressions.md)
- **一键扫描脸部网格、原生/FX 动画锁定形状与安全可捏 BlendShape** → 运行 [`scripts/scan_face_blendshapes.cs`](scripts/scan_face_blendshapes.cs)

---

## 按意图分流

- **分支 A · 捏脸与多风格画廊**：执行下方「四步捏脸流程」。
- **分支 B · 面捕闪烁 / 闭眼留缝或过闭 / 抚摸无表情 / 表情动画快慢不统一**：直接按 [`references/ft-abf-expressions.md`](references/ft-abf-expressions.md) 查症状表并用 Play Mode 逐帧验证修复。

---

## 四步捏脸与表情安全流程

### 第 1 步：基线审计与安全形状分区（只读）
1. 运行 [`scripts/scan_face_blendshapes.cs`](scripts/scan_face_blendshapes.cs)，获取三张实测清单：当前非零基线（保留 `pupil_x` / `highlight_ALL_x` 等眼包锁定项）、`ANIMATED_LOCKED`（含 `EyeLook`/`LipSync`/`FaceTracking` 原生锁及 `FX`/`Gesture`/`MA MergeAnimator` 曲线）与分域归组的 `SCULPT_SAFE`。
2. 核查工程是否安装 `Avatar Blink Fix (ABF)`、`FaceEmo`、`FermataFT` 或 `Triturbo FT`；若计划修改被动画烘进常量曲线的眼型/眼皮（如 `eye_big`、`open2`），提前盘点该角色专用 `.anim` 列表并排除与同场景其他体型共用的动画。

**完成判据**：安全形状分区、当前非零基线与动画/插件耦合点全部实测列出，场景保持零改动。

### 第 2 步：零污染多风格画廊（默认 6 款，按需拓展至 12 款）
1. 按 [`references/style-archetypes.md`](references/style-archetypes.md) 挑选 6 种拉开反差的原型（或按用户微调需求控制低漂移幅度），映射到真实可用形状。
2. 在 `try/finally` 中临时写入权重，利用 `HumanBodyBones.Head` 机位与 `BakeMesh(mesh, true)` 渲染**正脸 + 3/4 侧面 + 原版基准卡**（侧面专查下巴折角、睫毛浮空与刘海穿模），`finally` 逐项恢复原始权重并断言最大偏差为 `0`。
3. 合成总览对比板与详情卡到 `_预览输出\face_sculpt\`，用 `read_file` 亲眼检查无穿帮后再交付用户拍板或做 4 轴混搭微调。

**完成判据**：总览板与全部正/侧卡目检通过，场景权重 100% 还原为基线。

### 第 3 步：备份、落盘与专用动画同步
1. 用户拍板后，将 `.unity` 场景及待改专属 `.anim` 保留 **Single Backup** 至 `_存档\<YYYYMMDD>_face_sculpt_<风格名>\`。
2. 写入获准常驻 BlendShape 权重并 `EditorUtility.SetDirty(smr)`。
3. 若修改了被该角色专用表情动画烘成常量的眼型/眼皮曲线，同步更新角色专用 `.anim` 中的常量曲线（原样保留 `ga-n` 缩瞳、`wink`、惊恐与全闭眼关键帧，跳过同场景其他体型共用动画）。

**完成判据**：目标权重与专用动画精确回读命中，共用动画与锁定眼包键零改动。

### 第 4 步：闭眼/面捕/表情回归验收与保存
1. **联动防覆盖**：按 [`references/ft-abf-expressions.md`](references/ft-abf-expressions.md) 配置 `ABF`（`replaceShapeNames` 仅列零动画冲突的目标如 `["vrc.Blink"]` 防双重扣减，同步设 `fixFTBlendShapes = true`）、清理 `Triturbo FT` `Reset_Eye_*_{Both,Left,Right}.anim` 与 `Reset_Mouth.anim` 冲突曲线、核对 `FermataFT` 注入的 `EyeClosed*` 防过闭埋睫毛，以及更新 `FaceEmo` `ExcludedBlendShapes` 并重跑 Apply。
2. **安全验收**：在 Play Mode（`GestureManager` / `PlayableGraph`）或临时克隆体上验证闭眼、微笑、单眼 wink 与面捕闭合（遵循 `vrc-unity-core` 不在 Edit Mode 对场景活体调用 `clip.SampleAnimation`），确认无留缝、无埋睫毛、无状态震荡。
3. 执行 `vrc-unity-core` Closing Gate，保存场景（`isDirty == false`）。

**完成判据**：常态正/侧与闭眼/表情/面捕实拍全绿，Console 零新增报错，场景已保存。
