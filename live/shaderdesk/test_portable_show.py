import io, json, os, stat, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path

from portable_show import (PackageError, build_package, restore_package, verify_package)
from song_library import SongLibrary
from video_library import ClipLibrary

HERE = Path(__file__).resolve().parent
SID = "ab" * 16
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 32


def make_env(root):
    root = Path(root)
    clips = ClipLibrary(root)
    for n in ("base.mp4", "scene.mp4", "track.mp4"):
        (clips.media / n).write_bytes(MP4 + n.encode())
    songs = SongLibrary(root / "songs")
    (songs.root / (SID + ".wav")).write_bytes(b"RIFForig-audio")
    (songs.root / (SID + ".json")).write_text(json.dumps(
        {"id": SID, "suffix": "wav", "name": "t", "length": 14, "duration": 1.0,
         "waveform": [0.1], "beats": [0.5]}))
    return clips, songs


def show():
    return {"name": "pk", "duration": 10, "base": {"clip": "base.mp4"},
            "tracks": [{"param": "clip", "keys": [{"t": 1, "value": "track.mp4"}]}],
            "scenes": [{"name": "s1", "shader": "neon", "base": {"clip": "scene.mp4"}, "fade": 0}],
            "cues": ["s1"], "song": {"id": SID}}


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory(); self.addCleanup(self.td.cleanup)
        self.root = Path(self.td.name)
        self.clips, self.songs = make_env(self.root / "src")
        self.zip = self.root / "p.zip"

    def build(self, doc=None, **kw):
        return build_package(doc or show(), self.clips, self.songs, self.zip, **kw)

    def test_roundtrip_all_sources_audio_sidecar_notes(self):
        self.build(setup_notes="mixer on ch3")
        m = verify_package(self.zip)
        names = set(m["members"])
        self.assertEqual(names, {"show.json", "media/base.mp4", "media/scene.mp4", "media/track.mp4",
                                 "songs/%s.wav" % SID, "songs/%s.json" % SID, "setup_notes.txt"})
        dest = self.root / "dst"
        r = restore_package(self.zip, dest)
        self.assertEqual(set(r["restored"]), names)
        self.assertEqual((dest / "songs" / (SID + ".wav")).read_bytes(), b"RIFForig-audio")
        self.assertEqual((dest / "setup_notes.txt").read_text(), "mixer on ch3")
        # restored tree is directly usable by the real libraries
        c2, s2 = ClipLibrary(dest), SongLibrary(dest / "songs")
        self.assertEqual(c2.names(), ["base.mp4", "scene.mp4", "track.mp4"])
        self.assertIsNotNone(s2.get(SID))
        self.assertEqual(json.loads((dest / "show.json").read_text())["base"]["clip"], "base.mp4")

    def test_notes_optional_and_no_song(self):
        doc = show(); doc.pop("song")
        self.build(doc)
        names = set(verify_package(self.zip)["members"])
        self.assertNotIn("setup_notes.txt", names)
        self.assertFalse(any(n.startswith("songs/") for n in names))

    def test_missing_clip_or_song_fails_and_leaves_no_zip(self):
        doc = show(); doc["base"]["clip"] = "nope.mp4"
        with self.assertRaises(PackageError): self.build(doc)
        doc = show(); doc["song"] = {"id": "cd" * 16}
        with self.assertRaises(PackageError): self.build(doc)
        self.assertFalse(self.zip.exists())

    def test_invalid_show_rejected(self):
        doc = show(); doc["bogus"] = 1
        with self.assertRaises(ValueError): self.build(doc)

    def test_build_refuses_overwrite(self):
        self.zip.write_bytes(b"keep")
        with self.assertRaises(PackageError): self.build()
        self.assertEqual(self.zip.read_bytes(), b"keep")

    def test_restore_conflict_writes_nothing(self):
        self.build()
        dest = self.root / "dst"; (dest / "songs").mkdir(parents=True)
        (dest / "songs" / (SID + ".json")).write_text("mine")
        with self.assertRaises(PackageError): restore_package(self.zip, dest)
        self.assertEqual((dest / "songs" / (SID + ".json")).read_text(), "mine")
        self.assertFalse((dest / "show.json").exists())
        self.assertFalse((dest / "media").exists())

    def _tamper(self, fn):
        self.build()
        out = self.root / "bad.zip"
        with zipfile.ZipFile(self.zip) as zi, zipfile.ZipFile(out, "w") as zo:
            fn(zi, zo)
        return out

    def test_tampered_hash_rejected_and_nothing_restored(self):
        def fn(zi, zo):
            for i in zi.infolist():
                d = zi.read(i.filename)
                zo.writestr(i.filename, b"X" + d[1:] if i.filename == "media/base.mp4" else d)
        bad = self._tamper(fn); dest = self.root / "d2"
        with self.assertRaises(PackageError): restore_package(bad, dest)
        self.assertFalse((dest / "media").exists())

    def test_traversal_extra_and_symlink_members_rejected(self):
        def add(name, data=b"x", mode=None):
            def fn(zi, zo):
                for i in zi.infolist(): zo.writestr(i.filename, zi.read(i.filename))
                zinfo = zipfile.ZipInfo(name)
                if mode: zinfo.external_attr = mode << 16
                zo.writestr(zinfo, data)
            return fn
        for name, mode in (("../evil", None), ("/abs", None), ("extra.txt", None),
                           ("media/link.mp4", stat.S_IFLNK | 0o777)):
            bad = self._tamper(add(name, mode=mode)); self.zip.unlink()
            with self.assertRaises(PackageError, msg=name): verify_package(bad)
            bad.unlink()

    def test_truncated_and_garbage(self):
        self.build()
        data = self.zip.read_bytes()
        g = self.root / "g.zip"
        for blob in (data[: len(data) // 2], b"not a zip", b""):
            g.write_bytes(blob)
            with self.assertRaises(PackageError): verify_package(g)

    def test_cli_build_verify_restore(self):
        data = self.root / "src"
        (self.root / "show.json").write_text(json.dumps(show()))
        py = sys.executable; cli = str(HERE / "tools" / "show_package.py")
        run = lambda *a: subprocess.run([py, cli, *a], capture_output=True, text=True)
        out = self.root / "cli.zip"
        r = run("build", str(self.root / "show.json"), str(out), "--data", str(data)); self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(run("build", str(self.root / "show.json"), str(out), "--data", str(data)).returncode, 1)
        self.assertEqual(run("verify", str(out)).returncode, 0)
        d = self.root / "cd"; self.assertEqual(run("restore", str(out), str(d)).returncode, 0)
        self.assertEqual(run("restore", str(out), str(d)).returncode, 1)
        self.assertTrue((d / "media" / "track.mp4").is_file())


if __name__ == "__main__":
    unittest.main()
