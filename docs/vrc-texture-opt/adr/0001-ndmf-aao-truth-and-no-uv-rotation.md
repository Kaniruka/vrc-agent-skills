# NDMF+AAO Compiled VRAM Truth and No-Rotation UV Repacking

Measure before/after texture VRAM exclusively on an in-memory NDMF + AAO compiled clone (`AvatarProcessor.ProcessAvatar` + `AvatarPerformance.CalculatePerformanceStats`), and forbid rotating UV islands during repacking or atlas merging. Raw scene scans miscount textures stripped by AAO or cloned by `Light Limit Changer`, while rotating UV islands 90° breaks original FBX tangent bases (`mesh.tangents`) and flips normal-map shading.

## Consequences

- Any optimization on avatars with toggled outfits must report both default compiled VRAM and full-outfit/dependency totals.
- UV repacking scripts use translation and uniform scaling only, preserving tangent vectors across normal-mapped meshes.
