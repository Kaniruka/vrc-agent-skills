# Skill Collection Layout and Unified `vrc-` Prefix

Organize the repository as a VRChat skill collection where `skills/` contains only runtime skill artifacts (`SKILL.md`, `references/`, `scripts/`, `assets/`), while per-skill development docs live under `docs/<skill>/` (`GLOSSARY.md`, `adr/`, `audits/`) and tests live under `tests/<skill>/`; all skill directories and `SKILL.md` names share the `vrc-` prefix. Collection-wide decisions stay in `docs/adr/`, and non-skill tooling moves under `tools/`.

## Alternatives Considered

- **Co-locating dev docs and tests inside each skill directory**: rejected because skill directories are the unit distributed or symlinked to agents. ADRs recording abandoned approaches (such as static 2-hop scraping or the retired whitelist) and historical audits add noise and can mislead an agent during execution.
- **Standardizing on a `vrchat-` prefix instead of `vrc-`**: rejected because `vrchat-` is longer and conflicts with the existing tracked `vrc-avatar-styling` skill name and its cross-references.

## Consequences

- `GLOSSARY.md`, per-skill ADRs, audits, and tests live outside `skills/`, discovered via `GLOSSARY-MAP.md` and `README.md`.
- Per-skill `docs/<skill>/` directories are created lazily only when a skill actually has development docs to record.
- Cross-skill references stay sibling-relative (`../vrc-<name>/...`) inside `skills/`.
