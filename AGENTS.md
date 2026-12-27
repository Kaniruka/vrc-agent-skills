# VRC Agent Skills — 仓库导航

- **技能目录布局与命名规范**：见 [docs/adr/0001-skill-collection-layout.md](docs/adr/0001-skill-collection-layout.md) 与 [docs/adr/0002-modular-skill-topology-and-unity-core.md](docs/adr/0002-modular-skill-topology-and-unity-core.md)。
- **领域术语表**：[GLOSSARY-MAP.md](GLOSSARY-MAP.md) 索引全部单技能 `docs/<skill>/GLOSSARY.md`。
- **主观评审标准（供 `/code-review` 使用）**：[CODING_STANDARDS.md](CODING_STANDARDS.md)。
- **提交前自动化校验**：运行 `python tools/check_collection.py`、`python -m unittest discover -s tests -p "test_*.py" -v` 与 `python -m unittest discover -s tests/vrc-avatar-styling -t tests/vrc-avatar-styling -v`。
- **同步技能到 Unity 工作区**：`powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\install-skills.ps1 -TargetDir "<工作区>\.agents\skills"`（加 `-PruneLegacy` 同步清理旧版退役副本）。
