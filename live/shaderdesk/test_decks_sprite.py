"""Tests for decks_sprite.py and the sprite part of catalog.py WITHOUT a GPU (fake GL).
Numeric checks with real GLES live in tools/glsprite.py.
Run: python3 -m unittest -q test_decks_sprite   (from live/shaderdesk)."""
import json
import os
import shutil
import tempfile
import unittest

import catalog
import decks
import decks_sprite as ds
import model
from test_decks import GLFalso, _params


class FramePositionTest(unittest.TestCase):
    def test_loop_wraps_and_blends_to_the_next_frame(self):
        self.assertEqual(ds.frame_position(0.0, 16, "loop")[:2], (0, 1))
        a, b, f = ds.frame_position(0.5 + 1.0 / 32, 16, "loop")
        self.assertEqual((a, b), (8, 9))
        self.assertAlmostEqual(f, 0.5)
        self.assertEqual(ds.frame_position(15.5 / 16, 16, "loop")[:2], (15, 0))      # wraps
        self.assertEqual(ds.frame_position(-0.01, 16, "loop")[0], 15)                # backwards

    def test_pingpong_never_wraps(self):
        seen = [ds.frame_position(p / 100.0, 8, "pingpong") for p in range(0, 400)]
        self.assertTrue(all(0 <= a < 8 and 0 <= b < 8 and abs(a - b) <= 1 for a, b, _ in seen))
        self.assertEqual(ds.frame_position(1.0, 8, "pingpong")[0], 7)
        self.assertEqual(ds.frame_position(2.0, 8, "pingpong")[0], 0)

    def test_hold_follows_the_position(self):
        self.assertEqual(ds.frame_position(123.0, 16, "hold", 0.0)[:2], (0, 1))
        self.assertEqual(ds.frame_position(0.0, 16, "hold", 1.0)[0], 15)
        a, b, f = ds.frame_position(0.0, 16, "hold", 0.5)
        self.assertEqual((a, b), (7, 8))
        self.assertAlmostEqual(f, 0.5)

    def test_smooth_zero_gives_hard_steps_and_one_frame_is_static(self):
        self.assertEqual(ds.frame_position(0.3, 16, "loop", 0.0, smooth=0.0)[2], 0.0)
        self.assertEqual(ds.frame_position(0.3, 1, "loop"), (0, 0, 0.0))


class SpriteCatalogTest(unittest.TestCase):
    def setUp(self):
        from PIL import Image
        self.tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.tmp, catalog.SPRITES_SUBDIR))
        self.dir = os.path.join(self.tmp, catalog.SPRITES_SUBDIR)
        Image.new("RGBA", (64, 32), (255, 0, 0, 255)).save(os.path.join(self.dir, "good.png"))
        with open(os.path.join(self.dir, "good.json"), "w") as f:
            json.dump({"title": "Good", "cols": 4, "rows": 2, "frames": 8, "fps": 12, "cell": 16,
                       "tags": ["dj"]}, f)
        Image.new("RGBA", (64, 32)).save(os.path.join(self.dir, "bad.png"))
        with open(os.path.join(self.dir, "bad.json"), "w") as f:
            json.dump({"cols": 4, "rows": 2, "frames": 99, "fps": 12, "cell": 16}, f)
        Image.new("RGBA", (64, 32)).save(os.path.join(self.dir, "nometa.png"))

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def test_lists_only_valid_sheets(self):
        sprites = catalog.listar_sprites(self.tmp)
        self.assertEqual(sorted(sprites), ["good"])
        s = sprites["good"]
        self.assertEqual((s["cols"], s["rows"], s["frames"], s["fps"]), (4, 2, 8, 12))

    def test_shipped_sprites_are_valid(self):
        sprites = catalog.listar_sprites()
        self.assertGreaterEqual(len(sprites), 20)
        for name, s in sprites.items():
            self.assertLessEqual(s["frames"], s["cols"] * s["rows"], name)
            self.assertTrue(os.path.isfile(s["png"]), name)


class SpriteParamsTest(unittest.TestCase):
    def test_deck_option_and_params(self):
        self.assertIn("sprite", model.PARAMS["deckB"]["options"])
        self.assertEqual(model.PARAMS["sprite_play"]["options"], ["loop", "pingpong", "hold"])
        for blend in ("over", "mask", "maskluma"):
            self.assertIn(blend, model.PARAMS["blend"]["options"])
        for name in model.PARAMS["sprite"]["options"]:
            self.assertTrue(name == "none" or name in catalog.nombres_sprite())


class SpriteDeckTest(unittest.TestCase):
    def setUp(self):
        self._log = decks._log
        decks._log = lambda msg: None
        self.gl = GLFalso()
        self.d = decks.Decks(self.gl, 64, 36)

    def tearDown(self):
        decks._log = self._log

    def frame(self, n=1, **kw):
        return self.d.renderizar(_params(deckA="grid", deckB="sprite", mix=1.0, **kw), n * 0.04, n * 0.04, n, vao=5)

    def test_registered(self):
        self.assertIs(decks.SOURCES["sprite"], ds.SpriteDeck)

    def test_renders_a_sheet_and_reports_state(self):
        name = catalog.nombres_sprite()[0]
        self.frame(sprite=name, sprite_play="hold", sprite_pos=0.5)
        info = self.d.estado()["fuentes"]["sprite"]
        self.assertEqual((info["sprite"], info["error"]), (name, None))
        self.assertEqual(info["frame"], catalog.listar_sprites()[name]["frames"] // 2 - 1)

    def test_unknown_sprite_falls_back_to_the_first_one(self):
        self.frame(sprite="does_not_exist")
        info = self.d.estado()["fuentes"]["sprite"]
        self.assertEqual(info["sprite"], catalog.nombres_sprite()[0])

    def test_sheet_texture_is_cached_and_released(self):
        name = catalog.nombres_sprite()[0]
        self.frame(1, sprite=name)
        n = self.gl.contar("glTexImage2D")
        self.frame(2, sprite=name)
        self.assertEqual(self.gl.contar("glTexImage2D"), n)                 # no re-upload
        self.d.liberar()
        self.assertGreater(self.gl.contar("glDeleteTextures"), 0)


if __name__ == "__main__":
    unittest.main()
