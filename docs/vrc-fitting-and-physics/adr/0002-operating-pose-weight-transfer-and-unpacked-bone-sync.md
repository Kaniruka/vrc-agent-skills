# Operating-Pose Weight Transfer and Unpacked Prefab Bone Sync

Transfer tight-garment skin weights at the avatar's actual wearing body-shape preset (rather than the unmorphed 0% basis) with `X = 0` center-seam weight welding, and run a mandatory post-FBX unpacked bone transform sync asserting `maxDrift == 0.00 mm` inside Unity `.prefab` assets. Transferring bra weights at 0% flat chest caused `+0.38` lag and `-6.60 mm` touch clipping at 50% bust, while re-importing FBXs left unpacked `FT_*` prefab bones frozen at 13–33 mm drift.

## Considered Options

- **Keep FBX prefabs nested as live Model Prefab Variants without unpacking**: impractical when adding custom `VRCPhysBone` chains, colliders, and Modular Avatar hierarchy tweaks directly onto garment bones.

## Consequences

- Every Blender FBX re-export into an unpacked Unity prefab must be immediately followed by `audit_bindpose_drift.cs` (in check or sync mode) before visual or Play Mode verification.
