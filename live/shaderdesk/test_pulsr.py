import json
import unittest
from pathlib import Path

import audio_presets
import catalog
import make_pulsr

ROOT = Path(__file__).resolve().parent


class PulsrTest(unittest.TestCase):
    def test_shader_files_match_the_generator(self):
        for name, source in make_pulsr.build().items():
            self.assertEqual((ROOT / "shaders" / name).read_text(encoding="utf-8"), source,
                             f"{name}: run make_pulsr.py")

    def test_declarations_licence_and_knobs(self):
        names = {name[:-5] for name in make_pulsr.build()}
        entries = {e["id"]: e for e in catalog.scan(ROOT / "shaders", shader_ids=names)}
        self.assertEqual(set(entries), names)
        for entry in entries.values():
            self.assertEqual(entry["problems"], [])
            self.assertEqual(entry["license_note"], "MIT")
            self.assertEqual(len(entry["controls"]), 4)
            self.assertIn("A", entry["buffers"])

    def test_presets_and_demo_use_existing_shaders(self):
        names = {name[:-5] for name in make_pulsr.build()}
        for ident in ("pulsar_ridges", "pulsar_wormhole"):
            self.assertIn(audio_presets.PRESETS[ident]["shader"], names)
            audio_presets.show_document(ident)
        demo = json.loads((ROOT / "demos" / "pulsar_night.json").read_text())
        self.assertEqual({scene["shader"] for scene in demo["scenes"]}, names)

    def test_unmeasured_list_matches_the_sources(self):
        listed = json.loads((ROOT / "shaders" / "unmeasured.json").read_text())["shaders"]
        shown = {entry["id"]: entry for entry in catalog.unmeasured(ROOT / "shaders")}
        self.assertEqual(set(shown), set(listed), "a source changed: time it again on the Pi")
        for ident, entry in shown.items():
            self.assertEqual(entry["problems"], [])
            if entry["gpu_ms"] is None:         # then the note says what the Pi did on a projector, or that nobody knows
                self.assertRegex(listed[ident]["note"], r"^not measured on the Pi yet$|: \d+ fps")
            else:
                self.assertGreater(entry["gpu_ms"], 0)


if __name__ == "__main__":
    unittest.main()
