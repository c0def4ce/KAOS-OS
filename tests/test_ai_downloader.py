"""Tests for the resumable downloader with a local HTTP server."""

from __future__ import annotations

import hashlib
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from kaos.ai.downloader import DownloadError, download_file, verify_file

PAYLOAD = b"KAOS GGUF payload " * 20000
EXPECTED = hashlib.sha256(PAYLOAD).hexdigest()


class RangeHandler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        start = 0
        range_header = self.headers.get("Range")
        if range_header:
            start = int(range_header.split("=", 1)[1].split("-", 1)[0])
        body = PAYLOAD[start:]
        self.send_response(206 if start else 200)
        self.send_header("Content-Length", str(len(body)))
        if start:
            self.send_header("Content-Range", f"bytes {start}-{len(PAYLOAD) - 1}/{len(PAYLOAD)}")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


class TestDownloader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), RangeHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/model.gguf"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def test_full_download_and_verify(self):
        target = Path(self.temp.name) / "model.gguf"
        result = download_file(self.url, target, EXPECTED)
        self.assertEqual(result, target)
        self.assertEqual(target.read_bytes(), PAYLOAD)
        valid, _ = verify_file(target, EXPECTED)
        self.assertTrue(valid)
        self.assertFalse(target.with_name(target.name + ".part").exists())

    def test_resume_download(self):
        target = Path(self.temp.name) / "resumed.gguf"
        part = target.with_name(target.name + ".part")
        part.write_bytes(PAYLOAD[:1000])
        download_file(self.url, target, EXPECTED)
        self.assertEqual(target.read_bytes(), PAYLOAD)

    def test_bad_checksum_removes_partial_file(self):
        target = Path(self.temp.name) / "bad.gguf"
        with self.assertRaises(DownloadError):
            download_file(self.url, target, "0" * 64)
        self.assertFalse(target.exists())
        self.assertFalse(target.with_name(target.name + ".part").exists())


if __name__ == "__main__":
    unittest.main()
