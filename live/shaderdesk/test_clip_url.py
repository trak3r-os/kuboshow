"""Network-independent tests for URL import, replay and synchronized surfaces."""
import io
import socket
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

import clip_url
import decks  # noqa: F401  (register optional sources before importing zone_media)
from show import Store
from video_library import ClipLibrary
from zone_media import ZoneMedia

URL = "https://example.org/Our%20Show.mp4?signature=secret"
SAMPLE = Path(__file__).with_name("assets") / "orbita.mp4"


class Response(io.BytesIO):
    def __init__(self, data=b"", status=200, **headers):
        super().__init__(data)
        self.status = status
        self.getheader = headers.get


class Imports(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.library = ClipLibrary(tmp.name)

    def test_require_direct_https(self):
        for url in (None, {}, "", "http://example.org/a", "file:///a", "https://user:pw@example.org",
                    "https://example.org:9000", "https://example.org/\r\nX", "https://[::1"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                clip_url.clip_name(url)
        self.assertEqual(clip_url.clip_name(URL), "Our-Show.mp4")
        self.assertEqual(clip_url.clip_name("https://example.org/?sig=a"), "clip.mp4")

    def test_reject_all_answers_if_any_address_is_private(self):
        for ip in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "192.168.1.1", "100.64.0.1",
                   "224.1.2.3", "::", "::1", "::ffff:127.0.0.1", "fc00::1", "fe80::1"):
            answers = [(2, 1, 6, "", (x, 443)) for x in ("8.8.8.8", ip)]
            with self.subTest(ip=ip), patch.object(socket, "getaddrinfo", return_value=answers):
                with self.assertRaises(ValueError):
                    clip_url._addresses("example.org")

    def test_recheck_redirects(self):
        for target in ("http://example.org/a", "file:///tmp/one", "https://127.0.0.1/"):
            first = nullcontext(Response(status=302, Location=target))
            original = clip_url._response
            with patch.object(clip_url, "_response", side_effect=lambda p, d: first if p.hostname == "example.org"
                              else original(p, d)), patch("socket.socket") as connect:
                with self.assertRaises(ValueError):
                    self.library.import_url(URL)
                connect.assert_not_called()
        self.assertFalse(list(self.library.media.iterdir()))

    def test_relative_redirect_and_duplicate(self):
        data = SAMPLE.read_bytes()
        responses = [nullcontext(Response(status=307, Location="/real.mp4")),
                     nullcontext(Response(data, **{"Content-Type": "video/mp4", "Content-Length": str(len(data))})),
                     nullcontext(Response(data, **{"Transfer-Encoding": "chunked"}))]
        with patch.object(clip_url, "_response", side_effect=responses) as requests, \
                patch("video_library._has_video", return_value=True):
            first = self.library.import_url(URL)
            second = self.library.import_url(URL)
        self.assertEqual(requests.call_args_list[1].args[0].path, "/real.mp4")
        self.assertEqual(self.library.names(), ["Our-Show-2.mp4", "Our-Show.mp4"])
        self.assertEqual(first.read_bytes(), data)
        self.assertEqual(second.read_bytes(), data)

    def test_failure_removes_temp_and_releases_slot(self):
        for response in (Response(b"html"), Response(status=403), Response(**{"Content-Type": "text/html"}),
                         Response(b"short", **{"Content-Length": "12"}), Response(**{"Content-Length": "17"}),
                         Response(b"x" * 17), Response(**{"Transfer-Encoding": "chunked", "Content-Length": "9"})):
            with patch.object(clip_url, "_response", return_value=nullcontext(response)), \
                    patch("video_library.MAX_UPLOAD", 16), self.assertRaises(ValueError) as error:
                self.library.import_url(URL)
            self.assertNotIn("secret", str(error.exception))
            self.assertFalse(list(self.library.media.iterdir()))

    def test_bad_track(self):
        with patch.object(clip_url, "_response", return_value=nullcontext(Response(SAMPLE.read_bytes()))), \
                patch("video_library._has_video", return_value=False), self.assertRaisesRegex(ValueError, "track"):
            self.library.import_url(URL)
        self.assertFalse(list(self.library.media.iterdir()))


class Playback(unittest.TestCase):
    def test_replay_same_clip_without_persisting_internal_revision(self):
        store = Store()
        self.assertTrue(store.snapshot()["vloop"])
        launch = {"clip": "same.mp4", "vloop": False, "mix": 1, "deckB": "live"}
        store.update(launch)
        revision = store.snapshot()["_clip_revision"]
        store.update({"mix": .5})
        self.assertEqual(store.snapshot()["_clip_revision"], revision)
        store.update(launch)
        self.assertGreater(store.snapshot()["_clip_revision"], revision)
        self.assertNotIn("_clip_revision", store.state()["show"]["base"])
        self.assertFalse(store.snapshot()["vloop"])

    def test_synchronized_zones_share_frames_even_when_loading(self):
        media = ZoneMedia(None)
        act = dict(path="a.mp4", start=1, end=3, local=.5, speed=1, offset=0, seek=0)
        with patch.object(media, "_load_frame", side_effect=[None, (7, 1), (8, 1)]) as load:
            self.assertIsNone(media._video_texture(0, act, False))
            self.assertIsNone(media._video_texture(1, dict(act, end=4), False))
            media.retain([])
            self.assertEqual(media._video_texture(0, act, False), (7, 1))
            self.assertEqual(media._video_texture(1, act, False), (7, 1))
            self.assertEqual(media._video_texture(2, dict(act, offset=2), False), (8, 1))
            self.assertEqual(load.call_count, 3)

    def test_snapshot_does_not_expose_timeline(self):
        store = Store()
        zone = {"points": [[0, 0], [1, 0], [1, 1], [0, 1]], "acts": [
            {"start": 0, "end": 1, "content": "solid", "motion": [{"t": 0, "x": .2}]}]}
        store.configure({"outputs": [{"zones": [zone]}]})
        first = store.snapshot()["outputs"][0]["zones"][0]
        self.assertNotIn("acts", first)
        first["_act"]["motion"][0]["x"] = 1
        self.assertEqual(store.snapshot()["outputs"][0]["zones"][0]["_act"]["motion"][0]["x"], .2)
