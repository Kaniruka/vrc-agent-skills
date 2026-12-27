# VRC Agent Skills — Repository Navigation

- **Skill layout & naming rules**: [docs/adr/0001-skill-collection-layout.md](docs/adr/0001-skill-collection-layout.md) and [docs/adr/0002-modular-skill-topology-and-unity-core.md](docs/adr/0002-modular-skill-topology-and-unity-core.md).
- **Domain vocabulary**: [GLOSSARY-MAP.md](GLOSSARY-MAP.md) indexes per-skill `docs/<skill>/GLOSSARY.md`.
- **Review standards (judgement calls)**: [CODING_STANDARDS.md](CODING_STANDARDS.md).
- **Automated guardrails**: run `python tools/check_collection.py` and `python -m unittest discover -s tests -p "test_*.py" -v` plus `python -m unittest discover -s tests/vrc-avatar-styling -t tests/vrc-avatar-styling -v` before committing.
- **Syncing into a Unity workspace**: `powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\install-skills.ps1 -TargetDir "<workspace>\.agents\skills"`.
