"""Text and logo over the picture: the document, the scenes and the drawn pictures (GL: tools/gloverlay.py)."""
import tempfile
import unittest

import overlay
import user_images
from model import validate
from show import Store

try:
    import overlay_raster
except ImportError:                 # no Pillow
    overlay_raster = None


class DocumentTest(unittest.TestCase):
    def test_un_show_sin_texto_no_guarda_nada(self):
        self.assertNotIn("overlay", validate({}))
        store = Store()
        store.scene({"action": "save", "name": "A"})
        self.assertNotIn("overlay", store.state()["show"])
        self.assertNotIn("overlay", store.state()["show"]["scenes"][0])
        self.assertNotIn("_overlay", store.snapshot())

    def test_edicion_validacion_y_limites(self):
        store = Store()
        store.overlay({"text": {"text": "Línea 1\nPeña", "x": 2, "size": 0}})
        text = store.state()["show"]["overlay"]["text"]
        self.assertEqual((text["text"], text["x"], text["size"], text["shown"]), ("Línea 1\nPeña", 1.0, .03, False))
        for bad in ({"text": {"look": "gothic"}}, {"text": {"color": "red"}}, {"text": {"text": "x" * 201}},
                    {"text": {"shown": 1}}, {"text": {"x": float("nan")}}, {"logo": {"image": "../x"}},
                    {"logo": {"colour": "#000000"}}, {"banner": {}}, {}, []):
            with self.assertRaises(ValueError, msg=bad):
                store.overlay(bad)
        store.overlay({"text": {"text": "x" * 120}})
        self.assertEqual(len(store.snapshot()["_overlay"]["text"]["text"]), 120)

    def test_se_guarda_en_el_show_y_vuelve(self):
        with tempfile.TemporaryDirectory() as data:
            store = Store(data=data)
            store.overlay({"text": {"text": "Hola", "shown": True}, "logo": {"image": "plasma"}})
            store.project({"action": "save", "name": "uno"})
            other = Store(data=data)
            other.project({"action": "load", "name": "uno"})
            self.assertEqual(other.snapshot()["_overlay"], store.snapshot()["_overlay"])

    def test_deshacer_un_arrastre_es_un_paso_y_mostrar_es_otro(self):
        store = Store()
        store.overlay({"text": {"text": "Hola"}})
        store.overlay({"text": {"shown": True}})
        for x in (.2, .3, .4):
            store.overlay({"text": {"x": x, "y": .5}})
        store.history({"action": "undo"})
        text = store.state()["show"]["overlay"]["text"]
        self.assertEqual((text["x"], text["shown"]), (.5, True))
        store.history({"action": "undo"})
        self.assertFalse(store.state()["show"]["overlay"]["text"]["shown"])

    def test_quitar_sin_escenas_borra_la_clave(self):
        store = Store()
        store.overlay({"logo": {"image": "plasma", "shown": True}})
        store.overlay({"logo": None})
        self.assertNotIn("overlay", store.state()["show"])


class SceneTest(unittest.TestCase):
    def setUp(self):
        self.store = Store()

    def text(self, **patch):
        self.store.overlay({"text": patch})

    def now(self, slot="text"):
        return self.store.snapshot()["_overlay"].get(slot)

    def save(self, name):
        self.store.scene({"action": "save", "name": name})

    def launch(self, name):
        self.store.scene({"action": "launch", "name": name})

    def test_dos_escenas_y_next_ponen_y_quitan_el_texto(self):
        self.text(text="Feliz Navidad", shown=True)
        self.save("con")
        self.text(shown=False)
        self.save("sin")
        self.launch("con")
        self.assertTrue(self.now()["shown"])
        self.store.scene({"action": "next"})
        self.assertFalse(self.now()["shown"])
        self.store.scene({"action": "previous"})
        self.assertEqual((self.now()["shown"], self.now()["text"]), (True, "Feliz Navidad"))

    def test_escena_antigua_no_toca_el_texto(self):
        self.save("antigua")
        self.text(text="Hola", shown=True)
        self.launch("antigua")
        self.assertTrue(self.now()["shown"])

    def test_escena_que_oculta_no_deshace_lo_escrito_despues(self):
        self.text(text="uno", shown=False)
        self.save("sin")
        self.text(text="dos", shown=True)
        self.launch("sin")
        self.assertEqual((self.now()["text"], self.now()["shown"]), ("dos", False))

    def test_escena_no_toca_lo_que_no_conocia(self):
        self.text(text="Hola", shown=True)
        self.save("solo texto")
        self.store.overlay({"logo": {"image": "plasma", "shown": True}})
        self.launch("solo texto")
        self.assertTrue(self.now("logo")["shown"])

    def test_quitar_con_escenas_deja_el_hueco_vacio(self):
        self.text(text="Hola", shown=True)
        self.save("con")
        self.store.overlay({"text": None})
        self.save("vacia")
        self.launch("con")
        self.assertEqual(self.now()["text"], "Hola")
        self.launch("vacia")
        self.assertFalse(self.now()["shown"])

    def test_las_escenas_guardadas_sobreviven_a_validar(self):
        self.text(text="Hola", shown=True)
        self.save("con")
        doc = validate(self.store.state()["show"])
        self.assertEqual(doc["scenes"][0]["overlay"]["text"]["text"], "Hola")


@unittest.skipUnless(overlay_raster, "needs Pillow")
class RasterTest(unittest.TestCase):
    def raster(self, **fields):
        return overlay_raster.raster_text(overlay.validate_slot("text", fields), 800, 600)

    def test_vacio_no_dibuja(self):
        self.assertIsNone(self.raster(text="  \n "))

    def test_todas_las_apariencias_con_acentos(self):
        for look in overlay.LOOKS:
            made = self.raster(text="Peña ÁÉÍÓÚ ñ €", look=look)
            self.assertLessEqual(made.width, 800, look)
            self.assertTrue(any(made.tiles[0].data[3::4]), look)

    def test_texto_largo_se_parte_y_cabe(self):
        made = self.raster(text=" ".join(["palabra"] * 24), size=.25)
        self.assertLessEqual(made.width, 800)
        self.assertLessEqual(made.height, 600)

    def test_rotulo_que_corre_en_trozos_de_textura(self):
        made = self.raster(text="ñandú " * 32, scroll=True, size=.25, look="bar")
        self.assertGreater(made.width, 4096)
        self.assertGreater(made.band, 0)
        self.assertTrue(all(tile.width <= overlay_raster.TILE and tile.height <= 4096 for tile in made.tiles))
        self.assertLessEqual(sum(tile.width for tile in made.tiles), overlay_raster.MAX_STRIP + 64)

    def test_logo_con_transparencia_y_sin_imagen(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as data:
            user_images.set_dir(data)
            try:
                path = data + "/in.png"
                Image.new("RGBA", (400, 100), (255, 0, 0, 128)).save(path)
                with open(path, "rb") as stream:
                    size = len(stream.read())
                    stream.seek(0)
                    ident = user_images.upload("Bar.png", stream, size)["id"]
                spec = overlay.validate_slot("logo", {"image": ident, "size": .2})
                made = overlay_raster.raster_logo(spec, 800, 600)
                self.assertEqual((made.width, made.height), (480, 120))
                self.assertIsNone(overlay_raster.raster_logo(dict(spec, image="upload_gone_00000000"), 800, 600))
                self.assertEqual(user_images.used_ids({"overlay": {"logo": spec}}), [ident])
            finally:
                user_images.set_dir(None)


if __name__ == "__main__":
    unittest.main()
