# Coding and Authoring Standards

Mechanical invariants (frontmatter schema, description length budget `<= 140` chars, relative links, stale/retired names, hardcoded local paths, live secret patterns, CodeDom C# 6 syntax, PowerShell UTF-8 BOM, and index parity) are enforced deterministically by [tools/check_collection.py](tools/check_collection.py) and CI. This document covers **judgement-call standards** enforced during `/code-review`.

## 1. Skill Authoring (`skills/*/SKILL.md` and `references/*.md`)

- **Single source of truth for shared rules**: Shared Unity/MCP runtime rules (isolation, Single Backup, CodeDom, Console baseline, SaveScene, RenderTexture cleanup, Play Mode harness) belong exclusively in `skills/vrc-unity-core/`. Sibling Unity skills reference `vrc-unity-core` in one line instead of restating them.
- **Progressive disclosure**: Keep `SKILL.md` focused on workflow steps, completion criteria, and crisp context pointers; push deep parameter tables, troubleshooting matrices, and edge cases into `references/*.md`.
- **Positive target phrasing**: State the desired action affirmatively; reserve prohibitions for hard safety guardrails and pair every prohibition with its positive alternative.
- **Checkable completion criteria**: Every numbered workflow step ends with an observable, verifiable completion criterion.
- **Zero no-ops**: Cut instructions the model already follows by default instead of padding documents.

## 2. Domain Modeling (`docs/<skill>/GLOSSARY.md` and `adr/`)

- **Pure vocabulary in glossaries**: `GLOSSARY.md` defines domain concepts and `_Avoid_` synonyms only—no file paths, script flags, or implementation recipes.
- **Load-bearing ADRs only**: Add an ADR only when a decision is hard to reverse, surprising without context, and resulted from a genuine trade-off. Keep ADRs concise (one paragraph plus optional Considered Options / Consequences).
- **Runtime cleanliness**: Keep ADRs, audits, glossaries, and tests under `docs/` and `tests/`, never inside `skills/`.

## 3. Scripts and Tooling (`skills/*/scripts/` and `tools/`)

- **Fail-safe state restoration**: Any Unity script that mutates scene state, renderer visibility, BlendShape weights, or temporary clones for preview/auditing must restore original state inside `try/finally`.
- **No silent local assumptions**: Public scripts and tools accept configurable CLI arguments or top-level parameter blocks rather than embedding personal machine paths or credentials.
- **Deep modules over pass-through wrappers**: Prefer focused helpers with small, testable seams (e.g., `check_repo(repo_root)` in `tools/check_collection.py`) over scattered inline one-liners.
