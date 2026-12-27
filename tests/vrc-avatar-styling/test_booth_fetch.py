import email.message
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from PIL import Image

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "skills" / "vrc-avatar-styling" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import booth_fetch as bf


def _make_png_bytes(color: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color).save(buf, format="PNG")
    return buf.getvalue()


def _sample_booth_raw_item(item_id: str = "6351850", desc_len: int = 2000, num_images: int = 12) -> dict:
    tail_marker = "INCLUDED_PARTS: skirt_alpha_mask, bell_mesh"
    body = ("テスト説明文" * 400)[: max(0, desc_len - len(tail_marker))] + tail_marker
    return {
        "id": int(item_id),
        "url": f"https://booth.pm/ja/items/{item_id}",
        "name": "Cat Santa",
        "shop": {"name": "Hamppo-factory", "url": "https://hamppo.booth.pm/", "subdomain": "hamppo"},
        "category": {"id": 209, "name": "3D衣装"},
        "wish_lists_count": 6310,
        "published_at": "2025-12-01T12:00:00.000+09:00",
        "is_end_of_sale": False,
        "is_sold_out": False,
        "is_adult": False,
        "variations": [
            {"name": "マヌカ_Manuka", "price": 1500, "is_empty_stock": False},
        ],
        "tags": [{"name": "VRChat"}, {"name": "マヌカ"}],
        "images": [
            {"original": f"https://booth.pximg.net/test/{item_id}_{i}.png"}
            for i in range(num_images)
        ],
        "description": body,
    }


class TestBoothFetchUpgrades(unittest.TestCase):
    def test_verify_ids_extracts_candidates_from_parts_payload(self) -> None:
        parts_payload = {
            "ok": True,
            "query_id": "q-999",
            "sam2_used": True,
            "parts": [
                {
                    "id": "click_cloth",
                    "pool": "clothing",
                    "hits": [{"item_id": "6351850", "score": 0.94, "name": "Cat Santa"}],
                },
                {
                    "id": "click_acc",
                    "pool": "accessories",
                    "hits": [{"item_id": "5287785", "score": 0.88, "name": "Fox Set"}],
                },
            ],
        }
        cleaned = bf.clean_item_json(_sample_booth_raw_item("6351850"), target_avatar="manuka")
        with tempfile.TemporaryDirectory() as tmpdir:
            jf = Path(tmpdir) / "pt.json"
            jf.write_text(json.dumps(parts_payload, ensure_ascii=False), encoding="utf-8")

            parser = bf.build_parser()
            args = parser.parse_args(
                ["verify-ids", "--from-json", str(jf), "--slot", "clothing", "--avatar", "manuka"]
            )
            with mock.patch.object(bf, "fetch_items_concurrent", return_value=([cleaned], [])) as mock_fetch:
                res = bf.cmd_verify_ids(args)

        fetched_ids = mock_fetch.call_args.args[0]
        self.assertEqual(fetched_ids, ["6351850"])
        self.assertEqual(res["count"], 1)
        self.assertAlmostEqual(res["items"][0]["lens_similarity"], 0.94)

    def test_item_full_description_and_gallery_sheet(self) -> None:
        raw_item = _sample_booth_raw_item("6351850", desc_len=2000)
        png_bytes = _make_png_bytes((120, 180, 240))

        with tempfile.TemporaryDirectory() as tmpdir:
            sheet_path = Path(tmpdir) / "gallery_6351850.png"
            parser = bf.build_parser()
            args = parser.parse_args(
                [
                    "item",
                    "6351850",
                    "--avatar",
                    "manuka",
                    "--full-description",
                    "--gallery-sheet",
                    str(sheet_path),
                ]
            )
            with (
                mock.patch.object(bf, "http_get", return_value=json.dumps(raw_item, ensure_ascii=False)),
                mock.patch.object(bf, "download_image_bytes", return_value=(png_bytes, "image/png")),
            ):
                res = bf.cmd_item(args)

            self.assertEqual(len(res["items"]), 1)
            item = res["items"][0]
            self.assertTrue(item["description_truncated"])
            self.assertEqual(item["description_length"], len(raw_item["description"]))
            self.assertIn("INCLUDED_PARTS: skirt_alpha_mask, bell_mesh", item["description"])

            self.assertTrue(sheet_path.is_file())
            self.assertEqual(res["gallery_sheet"]["count"], 12)
            self.assertEqual(res["gallery_sheet"]["indices"][-1]["index"], 11)
            with Image.open(sheet_path) as im:
                self.assertGreater(im.width, 200)
                self.assertGreater(im.height, 200)

    def test_download_indices_and_raised_item_limit(self) -> None:
        self.assertGreaterEqual(bf.MAX_DOWNLOAD_ITEMS, 24)
        raw_item = _sample_booth_raw_item("6351850")
        png_bytes = _make_png_bytes((255, 200, 100))

        with tempfile.TemporaryDirectory() as tmpdir:
            parser = bf.build_parser()
            args = parser.parse_args(
                ["download", "--ids", "6351850", "--out", tmpdir, "--indices", "0,2"]
            )
            with (
                mock.patch.object(bf, "http_get", return_value=json.dumps(raw_item, ensure_ascii=False)),
                mock.patch.object(bf, "download_image_bytes", return_value=(png_bytes, "image/png")) as mock_dl,
            ):
                res = bf.cmd_download(args)

            self.assertEqual(mock_dl.call_count, 2)
            files = [Path(f["path"]).name for f in res["items"][0]["files"]]
            self.assertEqual(files, ["6351850_0.png", "6351850_2.png"])

    def test_shop_fallback_list_when_query_returns_zero_items(self) -> None:
        empty_html = "<html><body>No items</body></html>"
        shop_html = (
            '<html><body>'
            '<div data-product-id="5502202" data-product-name="キャット&amp;ミルフェメイド" data-product-price="1000">'
            '<a href="https://nemutain.booth.pm/items/5502202">item</a></div>'
            "</body></html>"
        )
        parser = bf.build_parser()
        args = parser.parse_args(["shop", "nemutain", "ストラップシューズ", "--fallback-list"])

        def _fake_fetch(url: str, *_a, **_kw) -> str:
            return empty_html if "q=" in url else shop_html

        with mock.patch.object(bf, "fetch_page", side_effect=_fake_fetch) as mock_fp:
            res = bf.cmd_shop(args)

        self.assertEqual(mock_fp.call_count, 2)
        self.assertTrue(res["fallback_unfiltered"])
        self.assertEqual(res["count"], 1)
        self.assertEqual(res["items"][0]["id"], "5502202")

    def test_cli_summary_and_cloudflare_403_diagnostic(self) -> None:
        cleaned = bf.clean_item_json(_sample_booth_raw_item("6351850"), target_avatar="manuka")
        with tempfile.TemporaryDirectory() as tmpdir:
            out_json = Path(tmpdir) / "item.json"
            buf = io.StringIO()
            argv = ["booth_fetch.py", "item", "6351850", "--avatar", "manuka", "--summary", "-o", str(out_json)]
            with (
                mock.patch.object(sys, "argv", argv),
                mock.patch.object(bf, "fetch_items_concurrent", return_value=([cleaned], [])),
                redirect_stdout(buf),
            ):
                rc = bf.main()

            self.assertEqual(rc, 0)
            self.assertTrue(out_json.is_file())
            summary_text = buf.getvalue()
            self.assertIn("6351850", summary_text)
            self.assertIn("1500", summary_text)
            self.assertIn("native", summary_text)
            self.assertNotIn('"description_excerpt"', summary_text)

        # Cloudflare 403 structured diagnostic on stderr
        hdrs = email.message.Message()
        hdrs["Cf-Mitigated"] = "challenge"
        hdrs["CF-RAY"] = "cf777-NRT"
        cf_err = urllib.error.HTTPError(
            "https://booth.pm/ja/items/6351850.json", 403, "Forbidden", hdrs, io.BytesIO(b"")
        )
        self.addCleanup(cf_err.close)
        err_buf = io.StringIO()
        argv = ["booth_fetch.py", "shop", "nemutain"]
        with (
            mock.patch.object(sys, "argv", argv),
            mock.patch.object(bf, "fetch_page", side_effect=cf_err),
            redirect_stderr(err_buf),
        ):
            rc = bf.main()

        self.assertEqual(rc, 1)
        err_payload = json.loads(err_buf.getvalue())
        self.assertEqual(err_payload["error"], "cloudflare_challenge")
        self.assertEqual(err_payload["http_status"], 403)
        self.assertEqual(err_payload["cf_ray"], "cf777-NRT")
        self.assertIn("hint", err_payload)


if __name__ == "__main__":
    unittest.main()
