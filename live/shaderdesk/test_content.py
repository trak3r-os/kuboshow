"""Activos originales, demos completas y tipografías."""
import unittest
from pathlib import Path

import catalog
import decks_text
import model
from show import Store

ROOT = Path(__file__).resolve().parent
SHADERS = (
    "cintas_de_luz", "marea_de_mercurio", "escamas_de_cobre", "aurora_de_tinta",
    "reloj_de_ion", "arrecife_fotonico", "cristal_de_fase",
)
DEMOS = ("espectro_de_apertura", "marea_y_cristal", "trama_de_cobre", "cenit_nocturno")


class ContentTest(unittest.TestCase):
    def test_shaders_propios_baratos_con_atribucion(self):
        entries = {e["id"]: e for e in catalog.scan(ROOT / "shaders")}
        for ident in SHADERS:
            e = entries[ident]
            self.assertTrue(catalog.runnable(e))
            self.assertEqual(e["license_note"], "MIT")
            self.assertTrue(e["author"])
            self.assertEqual(e["cost"], "low")

    def test_demos_con_cues_lfos_y_disparadores_sin_mando(self):
        now = [0.]
        store = Store(clock=lambda: now[0])
        for name in DEMOS:
            initial = store.demo(name)
            doc = initial["show"]
            self.assertEqual(len(doc["scenes"]), 3)
            self.assertEqual(initial["scene"]["current"], doc["cues"][0])
            decks = {scene["base"]["deckB"] for scene in doc["scenes"]}
            self.assertEqual(decks, {"object", "text", "texture"})
            self.assertTrue(doc["tempo"]["enabled"])
            self.assertGreaterEqual(len(doc["tempo"]["lfos"]), 2)
            self.assertTrue(any(b["source"].startswith("lfo.") for b in doc["bindings"]))
            self.assertTrue(any(t["source"].startswith("clock.") for t in doc["triggers"]))
            self.assertTrue(any(t["action"]["type"] == "scene" for t in doc["triggers"]))
            self.assertEqual(doc["license"], "MIT")
            self.assertTrue(doc["author"])

    def test_fuentes_de_texto_y_nuevas_opciones(self):
        self.assertEqual(model.PARAMS["font"]["options"][:2], ["sans", "serif"])
        self.assertIn("pixel", model.PARAMS["font"]["options"])
        self.assertEqual(sorted(model.PARAMS["font"]["options"]), sorted(decks_text._FONT_FILES))
        sans, serif = decks_text.cargar_fuente(), decks_text.cargar_fuente("serif")
        self.assertIsNot(sans, serif)
        self.assertIs(serif, decks_text.cargar_fuente("serif"))
        self.assertEqual(decks_text.leer_parametros({"font": "inexistente"})["font"], "sans")
        for model_id in ("doble_anillo", "bipiramide"):
            self.assertIn(model_id, model.PARAMS["model"]["options"])
        for material in ("esmalte", "obsidiana"):
            self.assertIn(material, model.PARAMS["material"]["options"])
