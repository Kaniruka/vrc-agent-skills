# VRC Fitting and Physics

Domain vocabulary for cross-avatar garment porting, clipping elimination, PhysBone dynamics, collider choreography, and standalone Modular Avatar prefab packaging across Blender and Unity.

## Geometry & Fitting

**Seam-Locked Deformation**:
Any mesh fitting or penetration push-out that clusters coincident unwelded UV-seam vertices so paired boundary points receive identical displacement and never rip open.
_Avoid_: 普通平滑推点, 直接 Shrinkwrap

**Operating-Pose Weight Transfer**:
Transferring skin weights from the target body mesh while its runtime body-shape blendshapes are set to the avatar's actual wearing state rather than the unmorphed 0% basis.
_Avoid_: 默认刷权重, 原态传权重

**Bindpose Drift**:
The positional mismatch between a `SkinnedMeshRenderer` mesh's rest bindposes after FBX re-import and the frozen transform coordinates of unpacked bones inside a Unity `.prefab`.
_Avoid_: 骨骼错位, Prefab 不同步

**Rigid Hardware Attach**:
Moving rigid ornaments such as buckles, clasps, or buttons via a pure rigid-body rotation and translation derived from surrounding cloth anchors so hard surfaces never stretch or skew.
_Avoid_: 硬件随布变形, 直接贴合金属件

## Physics & Verification

**Pivot Seesaw Trap**:
A clipping failure where a PhysBone root hinge sits below a garment's upper edge, causing outward rotation to lever upper-inner vertices deeper into the body.
_Avoid_: 碰撞体不够大, 根骨太低

**Decoupled Chain Collider**:
Dedicated PhysBone colliders bound selectively to individual adjacent cloth chains so neighboring panels clear moving limbs without overtaking or crossing each other.
_Avoid_: 共用碰撞体, 全链通用胶囊

**Single-Region Deep Loop**:
The mandatory diagnostic cadence of isolating one anatomical region, proving penetration red via 3D baked-mesh measurement, fixing, verifying green in **Cold-Start Play Mode**, and securing user acceptance before touching the next region.
_Avoid_: 批量全修, 一次性全改

**Baked-Mesh Penetration Probe**:
A deterministic 3D check that bakes posed garment and body meshes at runtime and measures exact signed surface distance and triangle-triangle intersections rather than relying on bone spacing or a single side view.
_Avoid_: 肉眼看穿模, 骨骼间距校验
