import sys
import tempfile
import unittest
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parents[1] / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))


def _make_minimal_valid_repo(root: Path) -> None:
    (root / "skills" / "vrc-sample" / "references").mkdir(parents=True)
    (root / "skills" / "vrc-sample" / "scripts").mkdir(parents=True)
    (root / "docs" / "vrc-sample").mkdir(parents=True)
    (root / "docs" / "adr").mkdir(parents=True)
    (root / "README.md").write_text(
        "# Skills\n\n- `vrc-sample`: [SKILL.md](skills/vrc-sample/SKILL.md)\n",
        encoding="utf-8",
    )
    (root / "GLOSSARY-MAP.md").write_text(
        "# Glossary Map\n\n- `vrc-sample`: [GLOSSARY.md](docs/vrc-sample/GLOSSARY.md)\n",
        encoding="utf-8",
    )
    (root / "docs" / "vrc-sample" / "GLOSSARY.md").write_text(
        "# VRC Sample\n\nSample glossary.\n",
        encoding="utf-8",
    )
    (root / "skills" / "vrc-sample" / "SKILL.md").write_text(
        "---\n"
        "name: vrc-sample\n"
        "description: Short model-invoked trigger for sample workflows.\n"
        "---\n\n"
        "# Sample\n\nSee [ref](references/guide.md).\n",
        encoding="utf-8",
    )
    (root / "skills" / "vrc-sample" / "references" / "guide.md").write_text(
        "# Guide\n\nDetails.\n",
        encoding="utf-8",
    )
    (root / "skills" / "vrc-sample" / "scripts" / "inspect.cs").write_text(
        'var msg = "ok";\nUnityEngine.Debug.Log(msg);\n',
        encoding="utf-8",
    )
    (root / "skills" / "vrc-sample" / "scripts" / "helper.ps1").write_bytes(
        "\ufeff# 中文注释\nWrite-Output 'ok'\n".encode("utf-8")
    )


class TestCollectionLinter(unittest.TestCase):
    def test_valid_minimal_repo_passes_with_zero_findings(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            findings = check_collection.check_repo(root)
            self.assertEqual(findings, [])

    def test_frontmatter_name_mismatch_and_description_budget(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            long_desc = "x" * 165
            (root / "skills" / "vrc-sample" / "SKILL.md").write_text(
                f"---\nname: vrc-wrong\ndescription: {long_desc}\n---\n# Bad\n",
                encoding="utf-8",
            )
            findings = check_collection.check_repo(root)
            codes = {f.code for f in findings}
            self.assertIn("FRONTMATTER_NAME_MISMATCH", codes)
            self.assertIn("DESCRIPTION_TOO_LONG", codes)

    def test_user_invoked_skill_allows_longer_description_budget(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            (root / "skills" / "vrc-sample" / "SKILL.md").write_text(
                "---\n"
                "name: vrc-sample\n"
                "description: Human-facing summary for manual invocation.\n"
                "disable-model-invocation: true\n"
                "---\n# Ok\n",
                encoding="utf-8",
            )
            findings = check_collection.check_repo(root)
            self.assertEqual(findings, [])

    def test_broken_relative_markdown_link_is_flagged(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            (root / "skills" / "vrc-sample" / "SKILL.md").write_text(
                "---\nname: vrc-sample\ndescription: Short.\n---\n"
                "See [missing](references/does-not-exist.md).\n",
                encoding="utf-8",
            )
            findings = check_collection.check_repo(root)
            self.assertTrue(any(f.code == "BROKEN_LINK" for f in findings))

    def test_stale_vrchat_and_retired_skill_names_are_flagged(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            (root / "skills" / "vrc-sample" / "references" / "guide.md").write_text(
                "# Guide\nUse vrchat-avatar-editing or vrc-avatar-editing.\n",
                encoding="utf-8",
            )
            findings = check_collection.check_repo(root)
            codes = {f.code for f in findings}
            self.assertIn("STALE_PREFIX_NAME", codes)
            self.assertIn("RETIRED_SKILL_NAME", codes)

    def test_bare_ai_image_generation_flagged_but_prefixed_allowed(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            (root / "skills" / "vrc-sample" / "references" / "guide.md").write_text(
                "# Guide\nUse `vrc-ai-image-generation` for icons.\n",
                encoding="utf-8",
            )
            self.assertEqual(check_collection.check_repo(root), [])

            (root / "skills" / "vrc-sample" / "references" / "guide.md").write_text(
                "# Guide\nRun .\\.agents\\skills\\ai-image-generation\\scripts\\run.ps1\n",
                encoding="utf-8",
            )
            codes = {f.code for f in check_collection.check_repo(root)}
            self.assertIn("RETIRED_SKILL_NAME", codes)

    def test_retired_names_allowed_inside_historical_adrs(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            (root / "docs" / "adr" / "0002-split.md").write_text(
                "# Split\nDissolved vrc-avatar-editing and ai-image-generation into clean skills.\n",
                encoding="utf-8",
            )
            findings = check_collection.check_repo(root)
            self.assertEqual(findings, [])

    def test_hardcoded_personal_paths_and_live_api_keys_are_flagged(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            (root / "skills" / "vrc-sample" / "references" / "guide.md").write_text(
                "# Guide\n"
                r"Path: C:\Users\Stray\Downloads\foo.zip" + "\n"
                "Key: bl_live_AbCdEfGhIjKlMnOpQrSt123456\n",
                encoding="utf-8",
            )
            findings = check_collection.check_repo(root)
            codes = {f.code for f in findings}
            self.assertIn("HARDCODED_LOCAL_PATH", codes)
            self.assertIn("LIVE_SECRET_DETECTED", codes)

    def test_extended_local_machine_paths_are_flagged_while_relative_preview_allowed(self) -> None:
        import check_collection

        bad_samples = [
            r"C:\Users\Alice\Downloads\foo.zip",
            "file:///C:/Users/Alice/work",
            "/mnt/c/Users/Alice/project",
            r"D:\Games\Steam\steamapps\common\Blender\blender.exe",
            "file:///D:/Games/Steam/steamapps/common/Blender/blender.exe",
            r"F:\DemoWork\_预览输出\shot.png",
            r"F:\DemoWork\nested\sub\_预览输出\shot.png",
            "file:///F:/DemoWork/_预览输出/shot.png",
        ]
        for sample in bad_samples:
            with self.subTest(sample=sample):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    _make_minimal_valid_repo(root)
                    (root / "skills" / "vrc-sample" / "references" / "guide.md").write_text(
                        f"# Guide\nRef: {sample}\n",
                        encoding="utf-8",
                    )
                    codes = {f.code for f in check_collection.check_repo(root)}
                    self.assertIn("HARDCODED_LOCAL_PATH", codes)

        ok_samples = [
            "Save preview to `_预览输出/vram_opt_before/`.",
            r"Placeholder: `C:\Users\<user>\AppData`.",
        ]
        for sample in ok_samples:
            with self.subTest(ok_sample=sample):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    _make_minimal_valid_repo(root)
                    (root / "skills" / "vrc-sample" / "references" / "guide.md").write_text(
                        f"# Guide\n{sample}\n",
                        encoding="utf-8",
                    )
                    self.assertEqual(check_collection.check_repo(root), [])

    def test_placeholder_api_key_is_allowed(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            (root / "skills" / "vrc-sample" / "references" / "guide.md").write_text(
                "# Guide\nUse `VRCSEEKER_API_KEY=bl_live_...` in local `.env`.\n",
                encoding="utf-8",
            )
            findings = check_collection.check_repo(root)
            self.assertEqual(findings, [])

    def test_codedom_cs_rules_catch_using_interpolation_delete_and_unbalanced_braces(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            (root / "skills" / "vrc-sample" / "scripts" / "bad.cs").write_text(
                "using UnityEngine;\n"
                'var s = $"bad={1}";\n'
                'UnityEditor.AssetDatabase.DeleteAsset("Assets/x");\n'
                "if (true) {\n",
                encoding="utf-8",
            )
            findings = check_collection.check_repo(root)
            codes = {f.code for f in findings}
            self.assertIn("CODEDOM_TOP_LEVEL_USING", codes)
            self.assertIn("CODEDOM_STRING_INTERPOLATION", codes)
            self.assertIn("CODEDOM_BANNED_DELETE", codes)
            self.assertIn("CODEDOM_UNBALANCED_BRACES", codes)

    def test_codedom_allows_marker_string_with_dollar_signs(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            (root / "skills" / "vrc-sample" / "scripts" / "ok.cs").write_text(
                'var tag = "$$$AVATAR_ROOT$$$";\n'
                'var msg = "a{b}c";\n',
                encoding="utf-8",
            )
            findings = check_collection.check_repo(root)
            self.assertEqual(findings, [])

    def test_powershell_non_ascii_requires_utf8_bom(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            (root / "skills" / "vrc-sample" / "scripts" / "helper.ps1").write_bytes(
                "# 没有 BOM 的中文注释\nWrite-Output 'ok'\n".encode("utf-8")
            )
            findings = check_collection.check_repo(root)
            self.assertTrue(any(f.code == "PS1_MISSING_UTF8_BOM" for f in findings))

    def test_index_and_glossary_parity(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            (root / "docs" / "vrc-sample" / "GLOSSARY.md").unlink()
            (root / "README.md").write_text("# Empty\n", encoding="utf-8")
            findings = check_collection.check_repo(root)
            codes = {f.code for f in findings}
            self.assertIn("MISSING_GLOSSARY", codes)
            self.assertIn("README_MISSING_SKILL", codes)

    def test_install_script_allows_legacy_names_but_still_blocks_local_paths(self) -> None:
        import check_collection

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _make_minimal_valid_repo(root)
            (root / "tools").mkdir(exist_ok=True)
            (root / "tools" / "install-skills.ps1").write_text(
                "$Legacy = @('vrchat-avatar-editing', 'vrc-avatar-editing')\n",
                encoding="utf-8",
            )
            self.assertEqual(check_collection.check_repo(root), [])

            (root / "tools" / "install-skills.ps1").write_text(
                "$Legacy = @('vrchat-avatar-editing')\n$Bad = 'C:\\Users\\Stray\\secret'\n",
                encoding="utf-8",
            )
            codes = {f.code for f in check_collection.check_repo(root)}
            self.assertIn("HARDCODED_LOCAL_PATH", codes)
            self.assertNotIn("STALE_PREFIX_NAME", codes)


if __name__ == "__main__":
    unittest.main()
