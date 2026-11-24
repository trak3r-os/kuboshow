"""Integration of the deformation mesh ('warp') and corners with the Store and the show's JSON."""
import json
import unittest

import model
import proyeccion
from show import Store


def malla(cols=4, rows=3, d=0.02):
    return {"cols": cols, "rows": rows, "points": [[d * (i + 1), -d * (j + 1)] for j in range(rows) for i in range(cols)]}


class TestWarpSalida(unittest.TestCase):
    def test_salida_por_defecto_no_tiene_warp(self):
        o = Store().state()["show"]["outputs"][0]
        self.assertNotIn("warp", o)

    def test_set_y_quitar(self):
        s = Store()
        s.output({"action": "set", "index": 0, "patch": {"warp": malla()}})
        o = s.state()["show"]["outputs"][0]
        self.assertEqual((o["warp"]["cols"], o["warp"]["rows"]), (4, 3))
        self.assertEqual(len(o["warp"]["points"]), 12)
        self.assertEqual(o["warp"]["points"][0], [0.02, -0.02])
        s.output({"action": "set", "index": 0, "patch": {"warp": None}})
        self.assertNotIn("warp", s.state()["show"]["outputs"][0])

    def test_patch_de_otro_campo_conserva_la_malla(self):
        s = Store()
        s.output({"action": "set", "index": 0, "patch": {"warp": malla(5, 5)}})
        s.output({"action": "set", "index": 0, "patch": {"gamma": 1.2}})
        o = s.state()["show"]["outputs"][0]
        self.assertEqual(o["warp"]["cols"], 5)
        self.assertEqual(o["gamma"], 1.2)

    def test_validacion(self):
        s = Store()
        malos = [
            {"cols": 2, "rows": 3, "points": [[0, 0]] * 6},                  # fewer than 3 nodes
            {"cols": 10, "rows": 3, "points": [[0, 0]] * 30},                # more than 9
            {"cols": 3, "rows": 3, "points": [[0, 0]] * 8},                  # missing points
            {"cols": 3, "rows": 3, "points": [[0.6, 0.0]] + [[0, 0]] * 8},   # desplazamiento > 0.5
            {"cols": 3, "rows": 3, "points": [[float("nan"), 0.0]] + [[0, 0]] * 8},
            {"cols": 3, "rows": 3, "points": [[True, 0.0]] + [[0, 0]] * 8},
            {"cols": 3, "rows": 3, "points": [[0, 0, 0]] + [[0, 0]] * 8},
            {"cols": 3, "rows": 3, "points": [[0, 0]] * 9, "extra": 1},
            [1, 2, 3], "x", 7,
        ]
        for m in malos:
            with self.subTest(m=m):
                with self.assertRaises(ValueError):
                    s.output({"action": "set", "index": 0, "patch": {"warp": m}})
        self.assertNotIn("warp", s.state()["show"]["outputs"][0])        # nothing half-baked

    def test_add_con_malla_y_reset(self):
        s = Store()
        s.output({"action": "add", "output": {"name": "der", "warp": malla(3, 3)}})
        self.assertEqual(s.state()["show"]["outputs"][1]["warp"]["cols"], 3)
        s.output({"action": "reset"})
        self.assertNotIn("warp", s.state()["show"]["outputs"][0])

    def test_no_comparte_listas_con_el_llamador(self):
        s = Store()
        m = malla()
        s.output({"action": "set", "index": 0, "patch": {"warp": m}})
        m["points"][0][0] = 0.4
        self.assertEqual(s.state()["show"]["outputs"][0]["warp"]["points"][0], [0.02, -0.02])

    def test_json_antiguo_sin_warp_sigue_valido(self):
        o = model._default_output()
        o.pop("name")
        vieja = json.loads(json.dumps(o))
        s = Store()
        s.output({"action": "set", "index": 0, "patch": vieja})
        self.assertNotIn("warp", s.state()["show"]["outputs"][0])

    def test_ida_y_vuelta_json(self):
        s = Store()
        s.output({"action": "set", "index": 0, "patch": {"warp": malla(9, 9, 0.01)}})
        o = json.loads(json.dumps(s.state()["show"]["outputs"][0]))
        s2 = Store()
        s2.output({"action": "set", "index": 0, "patch": {k: v for k, v in o.items() if k != "name"}})
        self.assertEqual(s2.state()["show"]["outputs"][0]["warp"], o["warp"])

    def test_aplanado_para_el_shader(self):
        plano = proyeccion.aplanar_warp(malla(3, 3, 0.1))
        self.assertEqual(len(plano), 162)
        self.assertAlmostEqual(plano[0], 0.1)
        self.assertEqual(plano[18:], [0.0] * (162 - 18))


if __name__ == "__main__":
    unittest.main()
