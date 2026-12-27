# Reference-Anchored Dressing Only (No From-Scratch Generation)

Every image generation step in `vrc-avatar-styling` must be reference-anchored image editing built on a verified 3D **Avatar Anchor** (or an exact UV texture reference for custom eye textures); pure text-to-image generation from scratch is forbidden. Without an anchor, generative models drift off the target **Avatar Base**'s face sculpt, body proportions, and Unity `lilToon` shading, creating looks that cannot be reproduced in Unity VRChat.

## Consequences

- Clean, single-figure, pure-white-background 3D **Avatar Anchors** are a prerequisite for reliable visual alignment (raw multi-figure or text-heavy BOOTH covers cannot be fed directly without preprocessing).
- Delivery remains bounded to a pre-Unity **Reproducible Blueprint** (with optional UV-anchored eye texture editing when ready-made BOOTH textures lack requested motifs), excluding automated Unity project manipulation.
