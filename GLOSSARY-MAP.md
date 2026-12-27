# 领域术语表索引

本仓库按技能划分领域上下文；每个技能的术语表位于 `docs/<skill>/GLOSSARY.md`，合集级架构决策位于 [docs/adr/](docs/adr/)。

## 领域上下文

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

## 上下文关系

- **`vrc-avatar-styling` → `vrc-fitting-and-physics` / `vrc-shading-and-color`**：造型共创交付可复现蓝图与装配清单后，常规穿戴与调色进入 `vrc-shading-and-color`，异形件建模或跨模移植移交 `vrc-fitting-and-physics`。
- **全部 Unity 技能 → `vrc-unity-core`**：所有 Unity 专项技能共享激活角色、资产隔离、编译态真账、单份备份、冷启动 Play Mode 与收尾门禁约定。
- **`vrc-fitting-and-physics` / `vrc-shading-and-color` → `vrc-texture-opt`（参考直读）**：拆件合图与 Tier 3 贴图改造通过相对路径直读 `vrc-texture-opt/references/` 中的不旋转 UV 重排、档位上限与 LLC 显存判据；发起整模显存瘦身战役时手动调用 `/vrc-texture-opt`。
- **`vrc-menu-and-params` ↔ `vrc-ai-image-generation`（均手动调用）**：轮盘大整理、FX/AnyState 与 MA 参数编辑、256-bit 瘦身、汉化与零额度 3D/矢量图标通过 `/vrc-menu-and-params` 发起；仅当用户明确点名 AI Q 版插画图标时手动调用 `/vrc-ai-image-generation`。
