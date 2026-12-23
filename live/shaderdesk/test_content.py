"""Original assets, complete demos, and typographies."""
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
GENERATIVE_SHADERS = ("magnetic_etching", "diffusion_garden")
GENERATIVE_DEMO = "generative_studies"


DEMOSCENE = ("kefrens_bars", "shadebobs", "voxel_landscape", "mode7_floor", "sine_dot_wave", "dot_sphere",
             "lens_blob", "bump_plasma", "flag_wave", "water_ripples", "equalizer_bars", "voronoi_cells",
             "sine_scroller_wobble", "infinite_zoom_tunnel", "starfield_3d", "fire_demoscene", "juliaset_morph",
             "twisting_cube_ribbon", "checker_rotozoom_tunnel", "metaball_lava",
             "copper_bars", "plasma_cycle", "rubber_cube", "glenz_vector", "dot_tunnel", "moire_circles",
             "vector_star", "tunnel_rings",
             "rotozoomer", "twister", "starfield_warp", "bump_light", "raycaster_corridor", "shadebob_cross")


class ContentTest(unittest.TestCase):
    def test_prism_hall_panels_share_a_scene(self):
        store = Store()
        loaded = store.demo("prism_hall")
        self.assertEqual(loaded["show"]["cues"], ["Silk", "Embers", "Mercury"])
        zones = loaded["show"]["outputs"][0]["zones"]
        self.assertEqual([z["mode"] for z in zones], ["scene"] * 5 + ["outline"] + ["pulse"] * 4)
        self.assertTrue(all(z["feather"] > 0 for z in zones[:5]))
        self.assertEqual(len({z["phase"] for z in zones[-4:]}), 4)

    def test_generative_studies_loads_all_cues_and_the_print_effects(self):
        entries = {entry["id"]: entry for entry in catalog.scan(
            ROOT / "shaders", shader_ids=GENERATIVE_SHADERS
        )}
        for ident in GENERATIVE_SHADERS:
            with self.subTest(shader=ident):
                entry = entries[ident]
                self.assertTrue(catalog.runnable(entry))
                self.assertEqual(entry["license_note"], "MIT")
                self.assertEqual(set(entry["controls"]), {"mando1", "mando2", "mando3", "mando4"})
        self.assertEqual(entries["diffusion_garden"]["buffers"], ["A"])

        store = Store()
        loaded = store.demo(GENERATIVE_DEMO)
        self.assertEqual(loaded["shader"], "magnetic_etching")
        self.assertEqual(loaded["show"]["cues"], ["Magnetic Etching", "Diffusion Garden", "Screen Print"])
        for index in (1, 2):
            state = store.scene({"action": "launch", "index": index})
            self.assertEqual(state["shader"], "diffusion_garden")
        self.assertAlmostEqual(state["values"]["ink_edges"], 0.55)
        self.assertEqual(state["values"]["screen_print"], 1)

    def test_demoscene_shaders_have_attribution_and_four_knobs(self):
        entries = {e["id"]: e for e in catalog.scan(ROOT / "shaders")}
        for ident in DEMOSCENE:
            with self.subTest(shader=ident):
                e = entries[ident]
                self.assertTrue(catalog.runnable(e))
                self.assertEqual(e["license_note"], "MIT")
                self.assertTrue(e["author"])
                self.assertEqual(sorted(e["controls"]), ["mando1", "mando2", "mando3", "mando4"])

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

    def test_presets_de_audio_reaccionan_con_el_timeline_parado_y_conservan_la_proyeccion(self):
        entries = {e["id"]: e for e in catalog.scan(ROOT / "shaders")}
        store = Store()
        store.output({"action": "set", "index": 0, "patch": {"brightness": 0.65}})
        store.update({"blackout": True})
        initial = store.state()
        self.assertEqual(len(initial["audioPresets"]), 9)
        for preset in initial["audioPresets"]:
            with self.subTest(preset=preset["id"]):
                state = store.audio_preset(preset["id"])
                self.assertTrue(catalog.runnable(entries[state["shader"]]))
                self.assertEqual(state["show"]["outputs"], initial["show"]["outputs"])
                self.assertEqual(state["show"]["quality"], initial["show"]["quality"])
                self.assertTrue(state["values"]["blackout"])
                self.assertFalse(state["playing"])
                for binding in state["show"]["bindings"]:
                    self.assertTrue(binding["source"].startswith("audio."))
                    self.assertNotEqual(binding["low"], binding["high"])
                    for value, endpoint in ((0.0, "low"), (1.0, "high")):
                        store.input({"source": binding["source"], "value": value})
                        self.assertAlmostEqual(store.snapshot()[binding["param"]], binding[endpoint])
                undone = store.history({"action": "undo"})
                self.assertEqual(undone["show"], initial["show"])
                self.assertEqual(undone["shader"], initial["shader"])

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
