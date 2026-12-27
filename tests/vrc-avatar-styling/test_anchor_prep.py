import email.message
import io
import json
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[2] / "skills" / "vrc-avatar-styling" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import anchor_prep as ap
import booth_fetch as bf


class TestAnchorPrepHttpAndDiagnostics(unittest.TestCase):
    def test_anchor_prep_shares_browser_user_agent_with_booth_fetch(self) -> None:
        self.assertEqual(ap.USER_AGENT, bf.USER_AGENT)
        self.assertIn("Mozilla/5.0", ap.USER_AGENT)
        self.assertIn("Chrome/", ap.USER_AGENT)

    def test_cloudflare_403_outputs_structured_diagnostic_json(self) -> None:
        hdrs = email.message.Message()
        hdrs["Cf-Mitigated"] = "challenge"
        hdrs["CF-RAY"] = "999abc-SIN"
        cf_err = urllib.error.HTTPError(
            "https://booth.pm/ja/items/5058077.json",
            403,
            "Forbidden",
            hdrs,
            io.BytesIO(b"<html>Just a moment...</html>"),
        )
        self.addCleanup(cf_err.close)
        with tempfile.TemporaryDirectory() as tmpdir:
            buf = io.StringIO()
            argv = ["anchor_prep.py", "--slug", "manuka", "--cache-dir", tmpdir, "--force"]
            with (
                mock.patch.object(sys, "argv", argv),
                mock.patch.object(ap.urllib.request, "urlopen", side_effect=cf_err),
                redirect_stdout(buf),
            ):
                rc = ap.main()

        self.assertEqual(rc, 1)
        payload = json.loads(buf.getvalue())
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"], "cloudflare_challenge")
        self.assertEqual(payload["http_status"], 403)
        self.assertEqual(payload["cf_ray"], "999abc-SIN")
        self.assertIn("hint", payload)

    def test_non_cloudflare_http_error_outputs_structured_json(self) -> None:
        hdrs = email.message.Message()
        err_404 = urllib.error.HTTPError(
            "https://booth.pm/ja/items/9999999.json",
            404,
            "Not Found",
            hdrs,
            io.BytesIO(b""),
        )
        self.addCleanup(err_404.close)
        with tempfile.TemporaryDirectory() as tmpdir:
            buf = io.StringIO()
            argv = ["anchor_prep.py", "--booth-id", "9999999", "--cache-dir", tmpdir]
            with (
                mock.patch.object(sys, "argv", argv),
                mock.patch.object(ap.urllib.request, "urlopen", side_effect=err_404),
                redirect_stdout(buf),
            ):
                rc = ap.main()

        self.assertEqual(rc, 1)
        payload = json.loads(buf.getvalue())
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"], "http_error")
        self.assertEqual(payload["http_status"], 404)


if __name__ == "__main__":
    unittest.main()
