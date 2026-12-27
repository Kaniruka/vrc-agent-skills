# VRC Shading and Color

Domain vocabulary for `lilToon` skin shading, head-neck seam elimination, lighting consistency, custom eye integration, and tiered avatar color harmony.

## Shading & Seams

**Neck-Seam Fade Mask**:
A grayscale mask baked from 3D Euclidean distance to the head-neck boundary ring so body-only shader layers (secondary normal, reflection, MatCap, rim) taper smoothly to zero at the seam.
_Avoid_: 脖子遮罩, 接缝修补图

**Pure-Black MatCap**:
A spherical reflection texture whose background is strictly `#000000` so `Screen` or `Add` blending highlights only intended silk/metallic bands without lifting shadow values into muddy gray.
_Avoid_: 金属高光图, 丝绸贴图

**Render Queue Lock**:
Verifying the persisted `m_CustomRenderQueue` field in disk `.mat` YAML after saving so transparent face or eye materials stay ordered cleanly relative to semi-transparent bangs.
_Avoid_: 渲染层级, 透明穿透修复

## Color Harmony

**Intervention Tier**:
The three-step escalation ladder for recoloring an avatar: Tier 1 swaps existing materials, Tier 2 clones materials for parameter/HSVG/MatCap tuning, and Tier 3 generates isolated UV-masked or remapped textures.
_Avoid_: 改色方式, 调色级别

**UV-Masked Recolor**:
Rasterizing exact triangle masks from a target `SkinnedMeshRenderer` while excluding sibling meshes that share the same texture atlas so recoloring one item never bleeds onto adjacent parts.
_Avoid_: 框选改色, 局部 PS 换色

**Zero-Bit Preset Expansion**:
Adding new color or outfit variants as additional integer values on an existing synced `Int` parameter via `ModularAvatarMaterialSwap`, consuming 0 extra parameter bits.
_Avoid_: 免费换色开关, 不占参数
