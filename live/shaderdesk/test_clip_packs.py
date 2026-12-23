"""Clip packs and posters: metadata in the catalog, caching, malformed files and safe
serving. Run: python3 -m unittest -q test_clip_packs   (in live/shaderdesk)."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import clip_packs
import desk
from show import Store
from video_library import ClipLibrary

PACK = {"name": "GLSL studies", "author": "Someone", "license": "MIT", "url": "https://example.org/repo",
        "clips": {"gs_a_01_waves.mp4": {"title": "Waves", "collection": "A",
                                        "url": "https://example.org/waves"},
                  "gs_a_02_bad.mp4": {"title": 7, "collection": "B\n", "url": "javascript:alert(1)"},
                  "../escape.mp4": {"title": "no"}, "gone.mp4": {"title": "not on disk"}}}
CLIPS = ["gs_a_01_waves.mp4", "gs_a_02_bad.mp4", "plain.mp4"]
JPEG = b"\xff\xd8\xff\xe0 poster \xff\xd9"


class Packs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.library = ClipLibrary(tmp.name)
        for name in CLIPS:
            (self.library.media / name).write_bytes(b"x")
        self.packs = self.library.media / "packs"
        self.posters = self.library.media / "posters"
        self.packs.mkdir()
        self.posters.mkdir()

    def write(self, name, data):
        (self.packs / name).write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")

    def catalog(self):
        log = io.StringIO()
        with contextlib.redirect_stderr(log):
            result = self.library.catalog()
        return result, log.getvalue()

    def test_catalog_without_packs_keeps_the_name_list(self):
        result, _ = self.catalog()
        self.assertEqual(result["clips"], CLIPS)
        self.assertEqual((result["packs"], result["info"]), ([], {}))

    def test_metadata_and_posters(self):
        self.write("studies.json", PACK)
        (self.posters / "plain.jpg").write_bytes(JPEG)
        result, _ = self.catalog()
        self.assertEqual(result["clips"], CLIPS)
        self.assertEqual(result["packs"], [{"id": "studies", "name": "GLSL studies", "author": "Someone",
                                            "license": "MIT", "url": "https://example.org/repo"}])
        self.assertEqual(result["info"], {
            "gs_a_01_waves.mp4": {"title": "Waves", "collection": "A", "url": "https://example.org/waves",
                                  "pack": "studies"},
            "gs_a_02_bad.mp4": {"collection": "B", "pack": "studies"},      # unusable fields are dropped
            "plain.mp4": {"poster": True}})

    def test_malformed_packs_are_ignored_and_logged_once(self):
        self.write("ok.json", PACK)
        for name, data in (("broken.json", "{"), ("list.json", "[]"), ("noclips.json", {"name": "x"}),
                           ("deep.json", "[" * 200000)):
            self.write(name, data)
        (self.packs / "link.json").symlink_to(self.packs / "ok.json")
        result, log = self.catalog()
        self.assertEqual([p["id"] for p in result["packs"]], ["ok"])
        for name in ("broken.json", "list.json", "noclips.json", "deep.json", "link.json"):
            self.assertIn(name + " ignored", log)
        self.assertEqual(self.catalog()[1], "")

    def test_files_are_parsed_again_only_when_they_change(self):
        self.write("a.json", PACK)
        with patch.object(clip_packs, "_parse", wraps=clip_packs._parse) as parse:
            self.catalog()
            self.catalog()
            self.assertEqual(parse.call_count, 1)
            self.write("a.json", dict(PACK, author="Another one"))
            self.assertEqual(self.catalog()[0]["packs"][0]["author"], "Another one")
            self.assertEqual(parse.call_count, 2)
        (self.packs / "a.json").unlink()
        self.assertEqual(self.catalog()[0]["packs"], [])

    def test_posters_refuse_anything_but_plain_files_with_clip_names(self):
        (self.posters / "plain.jpg").write_bytes(JPEG)
        secret = self.root / "secret.jpg"
        secret.write_bytes(b"secret")
        (self.posters / "linked.jpg").symlink_to(secret)
        (self.posters / "huge.jpg").write_bytes(b"x" * (clip_packs.POSTER_CAP + 1))
        self.assertEqual(self.library.packs.poster("plain.jpg")[0], JPEG)
        for name in ("linked.jpg", "huge.jpg", "missing.jpg", "../secret.jpg", "..%2Fsecret.jpg",
                     ".hidden.jpg", "plain.png", "plain.jpg/", ""):
            self.assertIsNone(self.library.packs.poster(name), name)
        self.assertNotIn("linked.mp4", self.library.catalog()["info"])
        os.rename(self.posters, self.root / "elsewhere")
        self.posters.symlink_to(self.root / "elsewhere")
        self.assertIsNone(self.library.packs.poster("plain.jpg"))

    def test_http_serves_posters_with_cache_headers(self):
        (self.posters / "plain.jpg").write_bytes(JPEG)
        store = Store(data=str(self.root), media=self.library)
        server = ThreadingHTTPServer(("127.0.0.1", 0), desk.Handler)
        server.store = store
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        def get(path, headers={}):
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                connection.request("GET", path, headers=headers)
                response = connection.getresponse()
                return response.status, dict(response.getheaders()), response.read()
            finally:
                connection.close()

        status, headers, body = get("/media/posters/plain.jpg?v=1")
        self.assertEqual((status, body, headers["Content-Type"]), (200, JPEG, "image/jpeg"))
        self.assertIn("max-age", headers["Cache-Control"])
        status, _, body = get("/media/posters/plain.jpg", {"If-None-Match": headers["ETag"]})
        self.assertEqual((status, body), (304, b""))
        for path in ("/media/posters/../plain.mp4", "/media/posters/%2e%2e%2fshow.jpg", "/media/posters/none.jpg"):
            self.assertEqual(get(path)[0], 404, path)
        status, _, body = get("/api/escaletas")
        self.assertEqual(json.loads(body)["info"], {"plain.mp4": {"poster": True}})

    def test_asking_for_a_clip_length_first_leaves_every_source_loaded(self):
        code = ("from video_library import ClipLibrary\nprint(ClipLibrary.seconds('assets/orbita.mp4'))\n"
                "import decks\nprint('sprite' in decks.SOURCES)")
        done = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).parent, capture_output=True, text=True)
        self.assertNotIn("not loaded", done.stdout + done.stderr)
        self.assertEqual(done.stdout.split()[-1], "True", done.stderr)


if __name__ == "__main__":
    unittest.main()
