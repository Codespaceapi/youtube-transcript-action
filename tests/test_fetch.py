"""Offline tests. No token, no network, no cost."""
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fetch_transcripts as ft  # noqa: E402

ROW = {"videoId": "abc123", "url": "https://youtu.be/abc123", "status": "ok", "title": "Hello", "text": "Some words.", "srt": "1\n00:00:00,000 --> 00:00:01,000\nHi\n"}
BAD = {"url": "https://youtu.be/zzz", "status": "no_captions", "note": "none"}


class BuildInput(unittest.TestCase):
    def test_splits_lines_and_commas(self):
        data = ft.build_input({"INPUT_URLS": "a\nb, c\n\n", "INPUT_LANGUAGES": "en, de", "INPUT_MAX_VIDEOS": "3"})
        self.assertEqual(data["urls"], ["a", "b", "c"])
        self.assertEqual(data["languages"], ["en", "de"])
        self.assertEqual(data["maxVideosPerSource"], 3)
        self.assertNotIn("includeSrt", data)

    def test_srt_switches_on(self):
        self.assertTrue(ft.build_input({"INPUT_URLS": "a", "INPUT_FORMATS": "srt"})["includeSrt"])

    def test_empty_urls_and_bad_format(self):
        with self.assertRaises(ValueError):
            ft.build_input({"INPUT_URLS": " , "})
        with self.assertRaises(ValueError):
            ft.build_input({"INPUT_URLS": "a", "INPUT_FORMATS": "pdf"})


class Main(unittest.TestCase):
    def run_main(self, rows, **extra):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "gh_output"
            env = {"INPUT_APIFY_TOKEN": "tok", "INPUT_URLS": "https://youtu.be/abc123", "INPUT_FORMATS": "txt,json,srt",
                   "GITHUB_WORKSPACE": tmp, "GITHUB_OUTPUT": str(out), **extra}
            with mock.patch.object(ft, "call_actor", return_value=rows) as call:
                code = ft.main(env)
            files = sorted(p.name for p in (Path(tmp) / "transcripts").glob("*")) if (Path(tmp) / "transcripts").exists() else []
            outputs = out.read_text() if out.exists() else ""
            return code, files, outputs, call

    def test_saves_files_and_outputs(self):
        code, files, outputs, _ = self.run_main([ROW, BAD])
        self.assertEqual(code, 0)
        self.assertEqual(files, ["abc123.json", "abc123.srt", "abc123.txt"])
        self.assertIn("saved=1", outputs)
        self.assertIn("skipped=1", outputs)

    def test_missing_token(self):
        self.assertEqual(ft.main({"INPUT_URLS": "a"}), 1)

    def test_fail_on_empty(self):
        self.assertEqual(self.run_main([BAD])[0], 0)
        self.assertEqual(self.run_main([BAD], INPUT_FAIL_ON_EMPTY="true")[0], 1)

    def test_path_traversal_in_video_id(self):
        self.assertNotIn("/", ft.safe_name("../../evil"))
        self.assertNotIn("..", ft.safe_name("../../evil").replace("_", ""))


class HttpErrors(unittest.TestCase):
    def test_402_message(self):
        err = urllib.error.HTTPError("u", 402, "x", {}, None)
        err.read = lambda: b"{}"
        with mock.patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(RuntimeError) as ctx:
                ft.call_actor("t", {"urls": ["a"]}, "1")
        self.assertIn("no credit", str(ctx.exception))

    def test_token_in_header_not_url(self):
        captured = {}

        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b"[]"

        def fake(request, timeout):
            captured["req"] = request
            return Resp()

        with mock.patch("urllib.request.urlopen", side_effect=fake):
            ft.call_actor("SECRET", {"urls": ["a"]}, "2")
        req = captured["req"]
        self.assertNotIn("SECRET", req.full_url)
        self.assertEqual(req.get_header("Authorization"), "Bearer SECRET")
        self.assertIn("maxTotalChargeUsd=2.0", req.full_url)


if __name__ == "__main__":
    unittest.main()
