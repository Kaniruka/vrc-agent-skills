# 技能合集目录布局与统一 `vrc-` 前缀

将仓库组织为统一的 VRChat 技能合集：`skills/` 目录仅存放运行时资产（`SKILL.md`、`references/`、`scripts/`、`assets/`），单技能开发文档外置于 `docs/<skill>/`（`GLOSSARY.md`、`adr/`、`audits/`），自动化测试外置于 `tests/<skill>/`，所有技能目录与 `SKILL.md` 的 `name` 统一使用 `vrc-` 前缀。合集级决策归入 `docs/adr/`，非技能独立工具归入 `tools/`。

## 备选方案

- **将开发文档与测试放在各技能目录内**：未采用。技能目录是分发与联接给 Agent 的最小单元，记录已废弃方案的 ADR 与历史审计会污染运行时上下文并误导执行。
- **统一采用 `vrchat-` 前缀而非 `vrc-`**：未采用。`vrchat-` 更长，且与既有 `vrc-avatar-styling` 及其交叉引用冲突。

## 影响

- 术语表、单技能 ADR、审计快照与测试均留在 `skills/` 之外，通过 `GLOSSARY-MAP.md` 与 `README.md` 索引。
- 跨技能引用在 `skills/` 内保持平级相对路径（`../vrc-<name>/...`）。
