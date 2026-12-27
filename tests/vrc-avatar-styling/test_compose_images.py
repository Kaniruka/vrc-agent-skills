import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from PIL import Image

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "skills" / "vrc-avatar-styling" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


class TestComposeImagesCli(unittest.TestCase):
    def test_stitch_equalizes_height_handles_rgba_and_draws_4px_ebebeb_divider(self) -> None:
        import compose_images as ci

        with tempfile.TemporaryDirectory() as tmpdir:
            p1 = Path(tmpdir) / "left.png"
            p2 = Path(tmpdir) / "right.png"
            out = Path(tmpdir) / "stitched.png"

            Image.new("RGB", (100, 200), (255, 0, 0)).save(p1)
            Image.new("RGBA", (150, 100), (0, 0, 255, 128)).save(p2)

            buf = io.StringIO()
            argv = ["compose_images.py", "stitch", str(p1), str(p2), "--out", str(out)]
            with mock.patch.object(sys, "argv", argv), redirect_stdout(buf):
                rc = ci.main()

            self.assertEqual(rc, 0)
            meta = json.loads(buf.getvalue())
            self.assertTrue(meta["ok"])
            self.assertEqual(meta["panels"], 2)
            # p1 is 100x200; p2 scaled to height 200 becomes 300x200; plus 4px divider => 404x200
            self.assertEqual(meta["width"], 404)
            self.assertEqual(meta["height"], 200)

            with Image.open(out) as im:
                self.assertEqual(im.mode, "RGB")
                self.assertEqual(im.size, (404, 200))
                # Divider pixel at x=101 should be #EBEBEB (235, 235, 235)
                self.assertEqual(im.getpixel((101, 100)), (235, 235, 235))
                # Right panel RGBA blended over white should not be pure black
                r, g, b = im.getpixel((200, 100))
                self.assertGreater(b, 200)
                self.assertGreater(r, 100)

    def test_lookboard_renders_labeled_grid_from_json_spec(self) -> None:
        import compose_images as ci

        with tempfile.TemporaryDirectory() as tmpdir:
            img_paths = []
            for i, col in enumerate(((200, 100, 100), (100, 200, 100), (100, 100, 200))):
                p = Path(tmpdir) / f"part_{i}.png"
                Image.new("RGB", (120, 120), col).save(p)
                img_paths.append(p)

            spec_path = Path(tmpdir) / "spec.json"
            spec_path.write_text(
                json.dumps(
                    [
                        {"image": str(img_paths[0]), "label": "Top 7261218", "subtitle": "1500 JPY NATIVE"},
                        {"image": str(img_paths[1]), "label": "Shorts 6238598", "subtitle": "700 JPY NATIVE"},
                        {"image": str(img_paths[2]), "label": "Shoes 5502202", "subtitle": "1000 JPY NATIVE"},
                    ],
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            out = Path(tmpdir) / "lookboard.png"
            buf = io.StringIO()
            argv = [
                "compose_images.py",
                "lookboard",
                "--items-json",
                str(spec_path),
                "--out",
                str(out),
                "--title",
                "Kitbash Lookboard",
                "--cols",
                "2",
                "--thumb-size",
                "160",
            ]
            with mock.patch.object(sys, "argv", argv), redirect_stdout(buf):
                rc = ci.main()

            self.assertEqual(rc, 0)
            meta = json.loads(buf.getvalue())
            self.assertTrue(meta["ok"])
            self.assertEqual(meta["count"], 3)
            self.assertTrue(out.is_file())
            with Image.open(out) as im:
                self.assertEqual(im.mode, "RGB")
                self.assertEqual(im.size, (meta["width"], meta["height"]))
                self.assertGreater(im.width, 320)
                self.assertGreater(im.height, 320)

    def test_lookboard_supports_inline_label_path_pairs(self) -> None:
        import compose_images as ci

        with tempfile.TemporaryDirectory() as tmpdir:
            p = Path(tmpdir) / "a.png"
            Image.new("RGB", (80, 80), (50, 150, 250)).save(p)
            out = Path(tmpdir) / "lb_inline.png"
            buf = io.StringIO()
            argv = [
                "compose_images.py",
                "lookboard",
                "--items",
                f"Manuka Anchor={p}",
                "--out",
                str(out),
            ]
            with mock.patch.object(sys, "argv", argv), redirect_stdout(buf):
                rc = ci.main()

            self.assertEqual(rc, 0)
            meta = json.loads(buf.getvalue())
            self.assertEqual(meta["count"], 1)
            self.assertTrue(out.is_file())


if __name__ == "__main__":
    unittest.main()
