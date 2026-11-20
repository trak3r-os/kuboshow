"""Migración local de escaletas y uso de sus MP4 en los decks."""
import io
import json
import tempfile
import unittest
from pathlib import Path

from show import Store
from video_library import ClipLibrary

CLIP = "Toma.v1.mp4"
FAKE_MP4 = bytes.fromhex("000000106674797069736f6d00000200") + bytes(2048)


def proyecto():
    return {
        "id": "escaleta", "name": "Escaleta",
        "output": {"zoom": 1, "x": 0, "y": 0},
        "cues": [
            {"name": "Entrada", "kind": "scene", "source": "grid", "hue": 180, "speed": 1},
            {"name": "Entrada", "kind": "video", "source": CLIP, "hue": 180, "speed": .75},
            {"name": "Directo", "kind": "capture", "source": "/dev/video0", "hue": 180, "speed": 1},
        ],
    }


class VideoLibraryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.media = ClipLibrary(self.root)
        self.media.upload(CLIP, io.BytesIO(FAKE_MP4), len(FAKE_MP4))
        (self.root / "escaleta.json").write_text(json.dumps(proyecto()), encoding="utf-8")

    def test_reusa_mp4_y_migra_cues_con_titulos_unicos(self):
        self.assertEqual(self.media.catalog()["clips"], [CLIP])
        self.assertEqual(self.media.catalog()["projects"], [{"id": "escaleta", "name": "Escaleta"}])
        store = Store(media=self.media)
        result = store.import_video_project("escaleta")
        self.assertEqual(result["skippedCapture"], 1)
        self.assertEqual(result["show"]["cues"], ["Entrada", "Entrada (2)"])
        self.assertEqual(result["values"]["deckA"], "grid")
        store.scene({"action": "next"})
        snap = store.snapshot()
        self.assertEqual(snap["deckB"], "live")
        self.assertEqual(snap["_clip_path"], str(self.root / "media" / CLIP))
        self.assertEqual(snap["speed"], .75)
        store.update({"deckA": "neon", "mix": .5, "text": "Escena mixta"})
        self.assertEqual(store.snapshot()["mix"], .5)

    def test_rutas_faltantes_y_subida_atomica(self):
        self.assertIsNone(self.media.resolve("../a.mp4"))
        with self.assertRaises(ValueError):
            self.media.upload("nuevo.mp4", io.BytesIO(b"mal"), 3)
        self.assertFalse((self.root / "media" / "nuevo.mp4").exists())
        with self.assertRaises(FileExistsError):
            self.media.upload(CLIP, io.BytesIO(FAKE_MP4), len(FAKE_MP4))
        self.assertEqual(self.media.resolve(CLIP).read_bytes(), FAKE_MP4)
        with self.assertRaises(ValueError):
            self.media.show_from_project("../escaleta")
