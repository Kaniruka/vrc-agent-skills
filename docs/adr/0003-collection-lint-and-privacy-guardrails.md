# 确定性合集校验器与公开仓库隐私护栏

将全部机械可检出的仓库约束收敛进受版本控制的 Python 校验器（`tools/check_collection.py`）与单元测试（`tests/test_collection_lint.py`），并接入 GitHub Actions CI 与本地 `pre-commit`；`CODING_STANDARDS.md` 仅保留主观评审条目。鉴于本仓库以公开形式发布，校验器同时拦截本机个人路径与真实 API 密钥格式。

## 备选方案

- **仅在 `CODING_STANDARDS.md` 或 `AGENTS.md` 中用文字约定**：未采用。断链、残留旧名、描述超长、CodeDom 语法错、误带本机路径等机械错误容易在人工审阅中漏网。
- **只保留在未入库的本地 `.git/hooks/pre-commit`**：未采用。本地钩子无法跨设备复用，也不会在 GitHub CI 运行，且此前只覆盖单个技能测试。

## 影响

- 每次改动自动校验 frontmatter 与描述长度上限（自动触发 `<= 140` 字）、相对链接、命名一致性、C# 脚本 CodeDom 6 安全、非 ASCII `.ps1` UTF-8 BOM、零密钥/本机路径泄漏以及 `README.md`/`GLOSSARY-MAP.md` 同步。
- 历史审计与调研报告统一采用可移植占位符替代本机用户路径，无需维护宽泛的豁免名单。
