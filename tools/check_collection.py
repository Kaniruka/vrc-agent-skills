#!/usr/bin/env python3
"""Deterministic validator for the VRChat Agent Skills collection.

Checks frontmatter validity & description length budgets, relative markdown
links, stale or retired skill names, hardcoded local paths, leaked live API
keys, CodeDom C# 6 safety on skill scripts, PowerShell UTF-8 BOM compliance,
and README/GLOSSARY-MAP parity with `skills/`.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import re
import sys


MAX_MODEL_DESCRIPTION_CHARS = 140
RETIRED_SKILL_NAMES = (
    "vrc-avatar-editing",
    "vrc-color-matching",
    "vrc-face-sculpting",
    "vrc-menu-localization",
)
STALE_PREFIX_RE = re.compile(r"\bvrchat-[a-z0-9-]+\b")
RETIRED_SKILL_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(n) for n in RETIRED_SKILL_NAMES) + r")\b"
)
LIVE_SECRET_RE = re.compile(r"\bbl_live_[A-Za-z0-9_-]{10,}\b")
HARDCODED_PATH_RE = re.compile(
    r"(?i)(?:[A-Z]:\\|/mnt/[a-z]/)(?:Users\\Stray|VR\\|Workspace\\|Program Data\\Unity|Programs\\Steam)"
    r"|file:///[A-Za-z]:/(?:Users/Stray|VR/|Workspace/|Program%20Data/Unity|Programs/Steam)"
)
MD_LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)]+)\)")
SKIP_DIRS = {".git", ".agents", ".cache", "__pycache__", ".pytest_cache", "node_modules"}
TEXT_SUFFIXES = {".md", ".py", ".cs", ".ps1", ".json", ".yml", ".yaml", ".txt"}


@dataclass(frozen=True)
class LintFinding:
    code: str
    path: str
    message: str


def _parse_frontmatter(text: str) -> dict[str, str] | None:
    match = re.match(r"^---\r?\n(.*?)\r?\n---(?:\r?\n|$)", text, re.S)
    if not match:
        return None
    fields: dict[str, str] = {}
    lines = match.group(1).splitlines()
    idx = 0
    while idx < len(lines):
        line = lines[idx]
        if not line.strip() or line.lstrip().startswith("#"):
            idx += 1
            continue
        kv = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not kv:
            idx += 1
            continue
        key, val = kv.group(1), kv.group(2).strip()
        if val in {">-", ">", "|", "|-"}:
            block: list[str] = []
            idx += 1
            while idx < len(lines) and (lines[idx].startswith((" ", "\t")) or not lines[idx].strip()):
                if lines[idx].strip():
                    block.append(lines[idx].strip())
                idx += 1
            fields[key] = " ".join(block)
            continue
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
            val = val[1:-1]
        fields[key] = val
        idx += 1
    return fields


def _strip_fenced_code_blocks(md_text: str) -> str:
    return re.sub(r"```.*?```", "", md_text, flags=re.S)


def _check_codedom_cs(rel: str, text: str) -> list[LintFinding]:
    findings: list[LintFinding] = []
    if re.search(r"(?m)^\s*using\s+[A-Za-z0-9_.]+\s*;", text):
        findings.append(LintFinding("CODEDOM_TOP_LEVEL_USING", rel, "Top-level `using` is invalid in CodeDom method-body snippets."))
    if re.search(r"(?m)^\s*(?:public|internal|private)?\s*class\s+[A-Za-z_][A-Za-z0-9_]*", text):
        findings.append(LintFinding("CODEDOM_TOP_LEVEL_CLASS", rel, "Top-level `class` declaration is invalid in CodeDom method-body snippets."))
    if re.search(r"\bAssetDatabase\.DeleteAsset\b|\b(?:System\.IO\.)?File\.Delete\b", text):
        findings.append(LintFinding("CODEDOM_BANNED_DELETE", rel, "Use MCP `manage_asset(action=\"delete\")` instead of DeleteAsset/File.Delete."))

    # Single-pass C# lexer: detect interpolated strings ($" / $@" / @$") and unbalanced braces
    depth = 0
    has_interpolation = False
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        nxt2 = text[i + 2] if i + 2 < n else ""
        if ch == "/" and nxt == "/":
            i = text.find("\n", i + 2)
            if i == -1:
                break
            continue
        if ch == "/" and nxt == "*":
            end = text.find("*/", i + 2)
            if end == -1:
                break
            i = end + 2
            continue
        if (ch == "$" and nxt == '"') or (ch == "$" and nxt == "@" and nxt2 == '"') or (ch == "@" and nxt == "$" and nxt2 == '"'):
            has_interpolation = True
            is_verbatim = "@" in (ch, nxt)
            i += 3 if is_verbatim else 2
            while i < n:
                if is_verbatim:
                    if text[i] == '"':
                        if i + 1 < n and text[i + 1] == '"':
                            i += 2
                            continue
                        i += 1
                        break
                    i += 1
                else:
                    if text[i] == "\\":
                        i += 2
                        continue
                    if text[i] == '"':
                        i += 1
                        break
                    i += 1
            continue
        if ch == "@" and nxt == '"':
            i += 2
            while i < n:
                if text[i] == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            continue
        if ch in {'"', "'"}:
            quote = ch
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == quote:
                    i += 1
                    break
                i += 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                break
        i += 1
    if has_interpolation:
        findings.append(LintFinding("CODEDOM_STRING_INTERPOLATION", rel, "C# string interpolation `$\"...\"` is unsupported in CodeDom C# 6."))
    if depth != 0:
        findings.append(LintFinding("CODEDOM_UNBALANCED_BRACES", rel, f"Unbalanced braces in C# snippet (net depth {depth})."))
    return findings


def _is_historical_doc(rel_posix: str) -> bool:
    parts = Path(rel_posix).parts
    if len(parts) >= 2 and parts[0] == "docs" and parts[1] == "adr":
        return True
    if "audits" in parts and parts[0] == "docs":
        return True
    return False


def _iter_repo_files(repo_root: Path):
    for path in sorted(repo_root.rglob("*")):
        rel = path.relative_to(repo_root)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if path.is_file():
            yield path, rel.as_posix()


def check_repo(repo_root: Path) -> list[LintFinding]:
    repo_root = Path(repo_root).resolve()
    findings: list[LintFinding] = []

    skills_dir = repo_root / "skills"
    skill_names: list[str] = []
    if skills_dir.is_dir():
        for entry in sorted(skills_dir.iterdir()):
            if not entry.is_dir() or entry.name in SKIP_DIRS:
                continue
            skill_names.append(entry.name)
            rel_dir = f"skills/{entry.name}"
            if not entry.name.startswith("vrc-"):
                findings.append(LintFinding("SKILL_PREFIX_INVALID", rel_dir, "Skill directory must start with `vrc-`."))
            skill_md = entry / "SKILL.md"
            if not skill_md.is_file():
                findings.append(LintFinding("MISSING_SKILL_MD", rel_dir, "Skill directory missing SKILL.md."))
                continue
            fm = _parse_frontmatter(skill_md.read_text(encoding="utf-8", errors="replace"))
            rel_md = f"{rel_dir}/SKILL.md"
            if fm is None:
                findings.append(LintFinding("MISSING_FRONTMATTER", rel_md, "SKILL.md missing YAML frontmatter."))
                continue
            fm_name = fm.get("name", "")
            fm_desc = fm.get("description", "").strip()
            user_only = fm.get("disable-model-invocation", "").lower() == "true"
            if fm_name != entry.name:
                findings.append(
                    LintFinding("FRONTMATTER_NAME_MISMATCH", rel_md, f"Frontmatter name `{fm_name}` != directory `{entry.name}`.")
                )
            if not fm_desc:
                findings.append(LintFinding("EMPTY_DESCRIPTION", rel_md, "Frontmatter `description` must be non-empty."))
            elif not user_only and len(fm_desc) > MAX_MODEL_DESCRIPTION_CHARS:
                findings.append(
                    LintFinding(
                        "DESCRIPTION_TOO_LONG",
                        rel_md,
                        f"Model-invoked description is {len(fm_desc)} chars (budget <= {MAX_MODEL_DESCRIPTION_CHARS}).",
                    )
                )

    # Index & Glossary parity
    readme_path = repo_root / "README.md"
    readme_text = readme_path.read_text(encoding="utf-8", errors="replace") if readme_path.is_file() else ""
    glossary_map_path = repo_root / "GLOSSARY-MAP.md"
    glossary_map_text = (
        glossary_map_path.read_text(encoding="utf-8", errors="replace") if glossary_map_path.is_file() else ""
    )

    for sk in skill_names:
        if f"`{sk}`" not in readme_text and f"skills/{sk}/" not in readme_text:
            findings.append(LintFinding("README_MISSING_SKILL", "README.md", f"Skill `{sk}` missing from README.md."))
        if f"`{sk}`" not in glossary_map_text and f"docs/{sk}/GLOSSARY.md" not in glossary_map_text:
            findings.append(
                LintFinding("GLOSSARY_MAP_MISSING_SKILL", "GLOSSARY-MAP.md", f"Skill `{sk}` missing from GLOSSARY-MAP.md.")
            )
        glossary_file = repo_root / "docs" / sk / "GLOSSARY.md"
        if not glossary_file.is_file():
            findings.append(LintFinding("MISSING_GLOSSARY", f"docs/{sk}/GLOSSARY.md", f"Missing glossary for `{sk}`."))

    # Per-file checks
    for path, rel in _iter_repo_files(repo_root):
        suffix = path.suffix.lower()
        if suffix not in TEXT_SUFFIXES:
            continue
        raw_bytes = path.read_bytes()
        text = raw_bytes.decode("utf-8-sig", errors="replace")

        # PowerShell UTF-8 BOM check for non-ASCII scripts
        if suffix == ".ps1":
            has_non_ascii = any(b >= 128 for b in raw_bytes)
            if has_non_ascii and not raw_bytes.startswith(b"\xef\xbb\xbf"):
                findings.append(
                    LintFinding("PS1_MISSING_UTF8_BOM", rel, "Non-ASCII PowerShell script must be saved with UTF-8 BOM.")
                )

        # Skip synthetic test fixtures for privacy/stale-name scanning
        in_tests = Path(rel).parts[0] == "tests"
        is_self = rel == "tools/check_collection.py"
        is_legacy_pruner = rel == "tools/install-skills.ps1"
        if not in_tests and not is_self:
            if LIVE_SECRET_RE.search(text):
                findings.append(LintFinding("LIVE_SECRET_DETECTED", rel, "Detected live API key pattern (`bl_live_...`)."))
            if HARDCODED_PATH_RE.search(text):
                findings.append(LintFinding("HARDCODED_LOCAL_PATH", rel, "Detected hardcoded machine-specific local path."))
            if not _is_historical_doc(rel) and not is_legacy_pruner:
                if STALE_PREFIX_RE.search(text):
                    findings.append(LintFinding("STALE_PREFIX_NAME", rel, "Found stale `vrchat-*` identifier."))
                if RETIRED_SKILL_RE.search(text):
                    findings.append(LintFinding("RETIRED_SKILL_NAME", rel, "Found retired skill name reference."))

        # Markdown link verification
        if suffix == ".md":
            md_body = _strip_fenced_code_blocks(text)
            for match in MD_LINK_RE.finditer(md_body):
                raw_target = match.group(1).strip()
                if not raw_target or raw_target.startswith(("#", "http://", "https://", "mailto:", "file://", "conversation://")):
                    continue
                target = raw_target.split("#", 1)[0].split(" ", 1)[0].strip()
                if not target:
                    continue
                resolved = (path.parent / target).resolve()
                if not resolved.exists():
                    findings.append(LintFinding("BROKEN_LINK", rel, f"Broken relative link target: `{target}`."))

        # CodeDom C# 6 checks on skill scripts
        if suffix == ".cs" and len(Path(rel).parts) >= 4 and Path(rel).parts[0] == "skills" and Path(rel).parts[2] == "scripts":
            findings.extend(_check_codedom_cs(rel, text))

    return findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate the VRChat Agent Skills collection.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1], help="Repository root path.")
    args = parser.parse_args(argv)

    findings = check_repo(args.root)
    if not findings:
        print("OK: 0 findings across VRChat skills collection.")
        return 0
    for f in findings:
        print(f"[{f.code}] {f.path}: {f.message}")
    print(f"\nFAILED: {len(findings)} finding(s).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
