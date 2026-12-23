import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import make_clip_pack as packer  # noqa: E402

GOOD = {"mean": 0.3, "std": 0.2, "motion": 0.01, "seam": 0.9}


class ClipPackToolTest(unittest.TestCase):
    def test_gathers_good_clips_and_names_the_rest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            baked, shaders, out = root / "baked", root / "glsl", root / "out"
            shaders.mkdir()
            rows = {"gs_leaves_05_lotus": GOOD, "gs_ice_01_dark": {**GOOD, "mean": 0.0},
                    "gx_001_jump": {**GOOD, "seam": 4.0}, "gs_ice_02_slow": {"error": "exit 124"}}
            for ident, row in rows.items():
                folder = baked / ident
                (folder / "posters").mkdir(parents=True)
                (folder / "report.jsonl").write_text(json.dumps({"id": ident, **row}) + "\n")
                (folder / f"{ident}.mp4").write_bytes(b"mp4")
                (folder / "posters" / f"{ident}.jpg").write_bytes(b"jpg")
                (shaders / f"{ident}.glsl").write_text("// Lotus\n// Copied from https://example.org/a.glsl\n")
            clips, left_out = packer.gather(baked, shaders, out, "studies", {"name": "Studies", "url": ""})
            self.assertEqual(clips, {"gs_leaves_05_lotus.mp4": {
                "title": "Lotus", "collection": "Leaves", "url": "https://example.org/a.glsl"}})
            self.assertEqual(dict(left_out), {"gs_ice_01_dark": "dark", "gx_001_jump": "jumps at the seam",
                                              "gs_ice_02_slow": "exit 124"})
            self.assertTrue((out / "posters" / "gs_leaves_05_lotus.jpg").is_file())
            pack = json.loads((out / "packs" / "studies.json").read_text())
            self.assertEqual(pack["name"], "Studies")
            self.assertNotIn("url", pack)

    def test_collections(self):
        self.assertEqual(packer.collection("gs_fungi_marine_03_x"), "Fungi marine")
        self.assertEqual(packer.collection("gx_010_x"), "Showcase")


if __name__ == "__main__":
    unittest.main()
