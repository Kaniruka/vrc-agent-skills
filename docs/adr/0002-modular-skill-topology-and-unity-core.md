# Modular 8-Skill Topology and Shared `vrc-unity-core` Reference

Dissolve the monolithic `vrc-avatar-editing` skill into a lean shared reference skill (`vrc-unity-core`) plus a dedicated fitting/physics skill (`vrc-fitting-and-physics`), merge three tightly coupled skill pairs (`vrc-face-and-expressions`, `vrc-shading-and-color`, `vrc-menu-and-params`), keep `vrc-texture-opt` and `vrc-avatar-styling`, and set `vrc-ai-image-generation` to `disable-model-invocation: true`. This removes cross-skill jumping, eliminates 11 duplicated Unity/MCP conventions, and cuts always-loaded description tokens by ~45%.

## Considered Options

- **Keep `vrc-avatar-editing` as an umbrella and append fitting/physics**: rejected because its description already reached 311 characters and 6 unrelated reference domains, forcing agents to jump across two skills whenever working on menus, face tracking, or lilToon materials.
- **Store shared Unity conventions in an external file outside `skills/`**: rejected because individual skill directories are symlinked or distributed independently into Unity workspaces; a model-invoked `vrc-unity-core` reference skill travels cleanly inside `skills/` and can be reached by both agents and sibling skills.
- **Keep `vrc-ai-image-generation` model-invoked**: rejected because generic AI sticker/illustration generation is rarely triggered automatically inside Unity avatar repair tasks and pays permanent context load; user invocation (`/vrc-ai-image-generation`) keeps zero idle cost while remaining one slash away.

## Consequences

- Retired skill names (`vrc-avatar-editing`, `vrc-color-matching`, `vrc-face-sculpting`, `vrc-menu-localization`) are replaced cleanly across `skills/`, `docs/`, `README.md`, `GLOSSARY-MAP.md`, and local workspace junctions.
- All Unity domain skills delegate shared runtime guardrails (CodeDom C# 6, backups, Console baseline, SaveScene, offscreen camera, RenderTexture cleanup, Play Mode harness) to `vrc-unity-core` via a single pointer line.
- `vrc-fitting-and-physics` owns all Blender/Unity fitting, clipping, PhysBone, collider, cross-avatar porting, and MA Prefab packaging workflows, while concrete per-character porting scripts remain outside `skills/` under `tools/`.
