# VRC Texture Opt

Domain vocabulary for VRChat texture VRAM budgeting, lossless/controlled compression, UV repacking, and dual-axis visual quality verification.

## Budgeting & Formats

**NDMF+AAO VRAM Truth**:
Actual upload-time texture memory and material slot counts computed after running in-memory NDMF and AAO compilation, excluding stripped dead textures and including plugin-baked clones.
_Avoid_: 原始显存, 场景贴图总量

**Optimization Tier**:
One of three user-selected quality-to-VRAM targets—Tier B (Visual-First), Tier A (Balanced), or Tier C (Aggressive)—each binding strict per-category resolution caps and visual degradation thresholds.
_Avoid_: 压缩档位, 清晰度模式

**Effective Alpha Audit**:
Inspecting uncompressed disk PNG bytes directly to confirm whether all pixels have `Alpha == 255` before stripping the alpha channel (`DXT5` → `DXT1`) for 50% VRAM savings.
_Avoid_: 去透明通道, 查 Alpha

## Repacking & Verification

**No-Rotation UV Repack**:
Packing cropped or merged UV islands using translation and uniform scaling only so original FBX tangent vectors remain aligned with normal maps.
_Avoid_: 自动排 UV, 智能展图

**Dual-Axis Verification**:
Independent pass/fail grading along a quantitative pixel-difference axis (connected-component error bounds at fixed camera poses) and a qualitative 2×/4× close-up inspection axis on hair, fabric, eyes, and seams.
_Avoid_: 前后对比截图, 目检验收

**Tight Per-Module Loop**:
Optimizing, re-importing, verifying visually, and reporting one material module at a time so any artifact triggers an isolated single-module rollback instead of batch rework.
_Avoid_: 逐个优化, 分批处理
