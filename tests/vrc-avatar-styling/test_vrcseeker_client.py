import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "skills" / "vrc-avatar-styling" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import vrcseeker_client as vc


class TestVrcSeekerPointAndSummary(unittest.TestCase):
    def test_point_normalizes_parts_and_filters_avatar_bases_in_clothing_pool(self) -> None:
        raw_point_response = {
            "ok": True,
            "query_id": "q-123",
            "seconds": 0.42,
            "sam2_used": True,
            "parts": [
                {
                    "id": "click_0",
                    "pool": "clothing",
                    "hits": [
                        {
                            "item_id": "5058077",
                            "title": "オリジナル3Dモデル「マヌカ」",
                            "score": 0.99,
                            "price": 5000,
                            "hearts": 52000,
                        },
                        {
                            "item_id": "7745983",
                            "title": "ゆ狐 Yukitsune",
                            "score": 0.95,
                            "price": 1500,
                            "hearts": 2400,
                        },
                    ],
                }
            ],
        }

        parser = vc.build_parser()
        args = parser.parse_args(
            ["point", "--query-id", "q-123", "--x", "0.5", "--y", "0.4", "--pool", "clothing", "--top-k", "12"]
        )

        with (
            mock.patch.object(vc, "get_config", return_value=("bl_live_test", "https://example.invalid/mcp/")),
            mock.patch.object(vc, "call_mcp_tool", return_value=raw_point_response) as mock_call,
        ):
            res = vc.cmd_point(args)

        # Should request elevated top_k when clothing pool filters avatar bases
        _, call_args, _, _ = mock_call.call_args.args
        self.assertGreater(call_args["top_k"], 12)

        self.assertEqual(res["filtered_avatar_bases"], 1)
        self.assertEqual([it["item_id"] for it in res["items"]], ["7745983"])
        self.assertEqual([it["item_id"] for it in res["slots"]["clothing"]], ["7745983"])
        self.assertEqual([it["item_id"] for it in res["parts"][0]["hits"]], ["7745983"])
        self.assertEqual(res["items"][0]["vrcseeker_source"], "vrcseeker_point:clothing")
        self.assertAlmostEqual(res["items"][0]["similarity"], 0.95)
        self.assertEqual(res["total"], 1)

    def test_point_normalizes_parts_for_non_clothing_pool_without_dropping(self) -> None:
        raw_point_response = {
            "ok": True,
            "query_id": "q-456",
            "sam2_used": True,
            "parts": [
                {
                    "id": "click_acc",
                    "pool": "accessories",
                    "hits": [
                        {
                            "item_id": "5287785",
                            "title": "僕の考えた最強のもふもふセット:Re【狐】",
                            "score": 0.91,
                            "price": 1300,
                            "hearts": 4100,
                        }
                    ],
                }
            ],
        }
        parser = vc.build_parser()
        args = parser.parse_args(
            ["point", "--query-id", "q-456", "--x", "0.5", "--y", "0.2", "--pool", "accessories"]
        )
        with (
            mock.patch.object(vc, "get_config", return_value=("bl_live_test", "https://example.invalid/mcp/")),
            mock.patch.object(vc, "call_mcp_tool", return_value=raw_point_response),
        ):
            res = vc.cmd_point(args)

        self.assertEqual(res["filtered_avatar_bases"], 0)
        self.assertEqual([it["item_id"] for it in res["items"]], ["5287785"])
        self.assertEqual([it["item_id"] for it in res["slots"]["accessories"]], ["5287785"])

    def test_cli_summary_flag_prints_compact_table_and_writes_full_json(self) -> None:
        raw_text_response = {
            "ok": True,
            "items": [
                {
                    "item_id": "7745983",
                    "title": "ゆ狐 Yukitsune",
                    "score": 0.987,
                    "price": 1500,
                    "hearts": 2400,
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            out_json = Path(tmpdir) / "out.json"
            buf = io.StringIO()
            argv = [
                "vrcseeker_client.py",
                "text",
                "白 水色 振袖",
                "--pool",
                "clothing",
                "--summary",
                "-o",
                str(out_json),
            ]
            with (
                mock.patch.object(sys, "argv", argv),
                mock.patch.object(vc, "get_config", return_value=("bl_live_test", "https://example.invalid/mcp/")),
                mock.patch.object(vc, "call_mcp_tool", return_value=raw_text_response),
                redirect_stdout(buf),
            ):
                rc = vc.main()

            self.assertEqual(rc, 0)
            self.assertTrue(out_json.is_file())
            saved = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(saved["items"][0]["item_id"], "7745983")

            out_text = buf.getvalue()
            self.assertIn("7745983", out_text)
            self.assertIn("0.987", out_text)
            self.assertIn("ゆ狐 Yukitsune", out_text)
            # Summary stdout should not dump raw indented JSON braces
            self.assertNotIn('"vrcseeker_source"', out_text)

    def test_health_summary_reports_auth_configured(self) -> None:
        buf = io.StringIO()
        argv = ["vrcseeker_client.py", "health", "--summary"]
        fake_health = {
            "ok": True,
            "auth_configured": False,
            "pools": {"clothing": {}, "hair": {}, "accessories": {}},
        }
        with (
            mock.patch.object(sys, "argv", argv),
            mock.patch.object(vc, "cmd_health", return_value=fake_health),
            redirect_stdout(buf),
        ):
            rc = vc.main()

        self.assertEqual(rc, 0)
        out_text = buf.getvalue()
        self.assertIn("auth_configured=False", out_text)


if __name__ == "__main__":
    unittest.main()
