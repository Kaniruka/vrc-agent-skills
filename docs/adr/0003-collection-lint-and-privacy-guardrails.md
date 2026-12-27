# Deterministic Collection Linter and Privacy Guardrails

Enforce all mechanical repository invariants via a tracked Python validator (`tools/check_collection.py`) tested in `tests/test_collection_lint.py` and wired into GitHub Actions CI and local `pre-commit`, reserving `CODING_STANDARDS.md` strictly for judgement-call review criteria. Because this collection is published as a public repository, the validator also blocks hardcoded personal filesystem paths and live API key patterns.

## Considered Options

- **Document structural rules only in `CODING_STANDARDS.md` or `AGENTS.md`**: rejected because mechanical violations (broken relative links, stale `vrchat-*` names, description bloat, CodeDom C# 6 syntax breaks, leaked machine paths) slip past prose reviews and waste reviewer attention.
- **Keep validation only in untracked `.git/hooks/pre-commit`**: rejected because local git hooks are not versioned, do not run on GitHub CI, and previously covered only `vrc-avatar-styling` Python tests.

## Consequences

- Every skill addition or edit is automatically verified for frontmatter schema, description length budget (≤ 140 chars for model-invoked skills), link integrity, naming consistency, CodeDom C# 6 safety on `*.cs` scripts, UTF-8 BOM on non-ASCII `*.ps1` scripts, zero leaked secrets/local paths, and `README.md` / `GLOSSARY-MAP.md` parity.
- Historical audit snapshots and research reports must use portable placeholders instead of machine-specific user paths so the public repository passes privacy checks cleanly without broad allowlists.
