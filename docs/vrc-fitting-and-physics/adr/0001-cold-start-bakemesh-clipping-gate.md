# Cold-Start Play Mode and 3D Baked-Mesh Clipping Gate

Require all clipping and PhysBone fixes to pass a cold-start Play Mode 3D `BakeMesh` signed-penetration and triangle-overlap probe (`0` penetrating vertices in the contact region) plus axial-along-surface close-up renders before acceptance. Hot-swapping `pb.enabled = false; pb.enabled = true` in a posed state corrupts PhysBone rest orientation, and single-angle side views or bone-to-bone spacing checks caused a `-38.94 mm` seated-skirt false positive.

## Consequences

- Every PhysBone or collider adjustment must exit Play Mode, save to the prefab, and re-enter Play Mode cold before verification.
- Multi-pose regressions (Standing, Seated, AFK, and relevant gestures or walk acceleration) are validated together so fixing one pose never introduces an inverted fold in another.
