# Glossary Map

本仓库按技能划分领域上下文；每个技能的术语表位于 `docs/<skill>/GLOSSARY.md`，系统级架构决策位于 [docs/adr/](docs/adr/)。

## Contexts

| 技能上下文 | 术语表 | 决策记录（ADR） |
| :--- | :--- | :--- |
| `vrc-unity-core` | [docs/vrc-unity-core/GLOSSARY.md](docs/vrc-unity-core/GLOSSARY.md) | [docs/adr/0002-modular-skill-topology-and-unity-core.md](docs/adr/0002-modular-skill-topology-and-unity-core.md) |
| `vrc-fitting-and-physics` | [docs/vrc-fitting-and-physics/GLOSSARY.md](docs/vrc-fitting-and-physics/GLOSSARY.md) | [docs/vrc-fitting-and-physics/adr/](docs/vrc-fitting-and-physics/adr/) |
| `vrc-face-and-expressions` | [docs/vrc-face-and-expressions/GLOSSARY.md](docs/vrc-face-and-expressions/GLOSSARY.md) | [docs/vrc-face-and-expressions/adr/](docs/vrc-face-and-expressions/adr/) |
| `vrc-shading-and-color` | [docs/vrc-shading-and-color/GLOSSARY.md](docs/vrc-shading-and-color/GLOSSARY.md) | — |
| `vrc-menu-and-params` | [docs/vrc-menu-and-params/GLOSSARY.md](docs/vrc-menu-and-params/GLOSSARY.md) | [docs/vrc-menu-and-params/adr/](docs/vrc-menu-and-params/adr/) |
| `vrc-texture-opt` | [docs/vrc-texture-opt/GLOSSARY.md](docs/vrc-texture-opt/GLOSSARY.md) | [docs/vrc-texture-opt/adr/](docs/vrc-texture-opt/adr/) |
| `vrc-avatar-styling` | [docs/vrc-avatar-styling/GLOSSARY.md](docs/vrc-avatar-styling/GLOSSARY.md) | [docs/vrc-avatar-styling/adr/](docs/vrc-avatar-styling/adr/) |
| `vrc-ai-image-generation` | [docs/vrc-ai-image-generation/GLOSSARY.md](docs/vrc-ai-image-generation/GLOSSARY.md) | — |

## Relationships

- **`vrc-avatar-styling` → `vrc-fitting-and-physics` / `vrc-shading-and-color`**：造型共创交付 **Reproducible Blueprint** 与 **Assembly Manifest** 后，常规穿戴与改色进入 `vrc-shading-and-color`，自定义异形件或跨模移植移交 `vrc-fitting-and-physics`。
- **All Unity Skills → `vrc-unity-core`**：全部 Unity 专项技能共享 **Active Avatar**、**Asset Isolation**、**Compiled Truth**、**Single Backup**、**Cold-Start Play Mode** 与 **Closing Gate** 约束。
- **`vrc-fitting-and-physics` / `vrc-shading-and-color` → `vrc-texture-opt`**：拆件合图与 Tier 3 新贴图遵循 **No-Rotation UV Repack** 与 **NDMF+AAO VRAM Truth** 判据。
- **`vrc-menu-and-params` → `vrc-ai-image-generation`**：轮盘图标默认零额度 3D/矢量产出；仅当用户点名 AI Q 版插画图标时手动调用 `/vrc-ai-image-generation`。
