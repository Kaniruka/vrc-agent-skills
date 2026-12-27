# 可缩放道具 / 武器特效（VFX）、Shader 防方片与世界约束规范

本页沉淀面向 VRChat Built-in RP / Linear / Modular Avatar 的手持道具与武器特效通用工程铁律，解决跨体型缩放失调、粒子方片硬边与世界地面约束穿地问题。通用 Unity/MCP 底座约束见 [`../../vrc-unity-core/SKILL.md`](../../vrc-unity-core/SKILL.md)，多层动画 WD Off 规则见 [`../../vrc-unity-core/references/plugins-and-wd.md`](../../vrc-unity-core/references/plugins-and-wd.md)。

---

## 1. 跨体型可缩放 VFX 缩放铁律

1. **禁止用 `TrailRenderer` 做通用可缩放武器/道具拖尾**：
   - Unity `TrailRenderer.widthCurve` 始终以世界米数为单位，**完全忽略 `Transform.lossyScale`**。同一预制件挂到小体型角色（如 `0.4×–0.5×`）上时，拖尾宽度不会缩小，立刻膨胀为 2 倍以上巨型光带墙。
   - **正向做法**：改用 **`ParticleSystem` 丝带模式**：
     - `trails.mode = ParticleSystemTrailMode.Ribbon`；
     - `main.scalingMode = ParticleSystemScalingMode.Hierarchy`；
     - `renderer.renderMode = ParticleSystemRenderMode.None`（只渲染丝带不额外出粒子方块）；
     - `emission.rateOverTime = 0`、`emission.rateOverDistance > 0`（静止持握零面片，挥动按位移稳定采样）；
     - `trails.attachRibbonsToTransform = true`（确保高速挥动时紧贴运动轨迹无断层）。
2. **全量子粒子系统强制 `ScalingMode = Hierarchy`**：
   - 预制件中只要漏掉任一子粒子系统停留在 `Local`，角色缩放后便会出现「道具模型缩小、火焰/光效仍保持原尺寸」的失调效果。
   - 交付前遍历预制件下全部 `ParticleSystem`，断言每一项均满足 `main.scalingMode == ParticleSystemScalingMode.Hierarchy`。

**完成判据**：预制件内 0 个未受控 `TrailRenderer`，全部 `ParticleSystem` 均为 `Hierarchy` 缩放模式。

---

## 2. 特效贴图通道预检与零硬边 Shader 铁律

1. **贴图 RGBA 通道预检（使用前必从磁盘读原图核实）**：
   - 切勿盲猜特效贴图通道布局：许多单色火焰/气浪/光带贴图 **RGB 全白 `(255, 255, 255)`，有效图形仅保存在 Alpha 通道**；若 Shader 错误采用 `max(luma(rgb), a)` 采样，整张四边面片会变成实心纯白方块。反之，黑底发光贴图有效图形位于 RGB，Alpha 多为全白或辅助遮罩。
   - 同步检查贴图长宽比与格数，区分无缝单帧贴图与 `1×N` / `M×N` 竖排/网格序列帧图；序列帧严禁直接当无缝拖尾平铺，必须配置匹配的 `TextureSheetAnimation` 网格行列数。
2. **零硬边防方片乘法包络公式**：
   - 四边归零包络（`vBorder * uBorder`）或圆形径向包络（`smoothstep(0.50, 0.37, r)`）**只能作乘法衰减**，严禁对边界衰减值叠加噪波（否则会在四边抬出可见矩形轮廓）。
   - UV 扰动/扭曲偏移量同步乘以 `vBorder` 在边缘归零，防止边缘像素被拉出采样边界。
   - 序列帧后期扩散触边帧，在单格局部坐标 `frac(uv * gridTiles)` 内叠加局部径向衰减消除平切硬边。
3. **HDR 亮度与 VRChat Bloom 平衡**：
   - 火焰/弧光/冲击波优先采用 `Blend One OneMinusSrcAlpha` 搭配适度预乘 Alpha（约 `0.35–0.72`）与克制 `_EmissionStrength`（约 `1.5–2.4`），兼顾暗世界通透发光与亮天场景抗过曝泛白。

**完成判据**：所有特效贴图已按实测 RGBA 通道与序列帧行列数正确绑定，Shader 边缘采用纯乘法归零包络。

---

## 3. 世界约束落点、动画所有权与多工况离屏验图

1. **世界地板 Raycast 不随道具旋转钻地**：
   - 当插地/落点特效依赖 Raycast 探测世界地面时，将发射源（`Casting Target`）通过 `VRCPositionConstraint` 追踪道具尖端并施加世界竖直偏移（如 `(0, +1.0, 0)`，不继承道具旋转），避免倒持或斜插时发射点钻入地面以下导致射线失效。
   - 同步提供角色脚底高度兜底（Floor Fallback），防止在无地面碰撞体地图或编辑器 Play Mode 中落点物体下坠至异常深度。
2. **WriteDefaults Off 多层动画单一所有权**：
   - 遵循 [`../../vrc-unity-core/references/plugins-and-wd.md`](../../vrc-unity-core/references/plugins-and-wd.md) 的 WD Off 单一所有权规则：同一物体路径的 `m_IsActive` 仅由一个 Animator Layer 驱动；需同时响应体感动作与轮盘直切的瞬态爆发特效，拆独立状态机层监听状态参数的边沿变化，防止拔出/进场误触。
3. **特效交付前离屏多工况视觉门禁**：
   - 交付前在 Unity 离屏抓拍并亲眼 `read_file` 检查以下组合：
     - **尺度对比**：标准体型（`1.0×`）与缩小体型（约 `0.45×`）同框或同机位对照，确认粒子与拖尾严格等比缩放；
     - **背景对比**：暗底与亮底对照，核查无矩形方片硬边、无黑底杂框、无过度泛白；
     - **动态对比**：静止态（零残影、零拖尾面片）与运动/触发态（轨迹连贯、落点准确）。

**完成判据**：多尺度、明暗底与动静多工况离屏图目检全部通过，Console 零新增报错。
