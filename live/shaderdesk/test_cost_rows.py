"""What /api/shaders adds for the Pi estimate (ui/cost_logic.js): output mode and per-shader GPU time."""
import json
import unittest
from types import SimpleNamespace

import catalog
import desk


class CostRowsTest(unittest.TestCase):
    def test_shader_list_carries_the_output_mode_and_the_measured_gpu_time(self):
        report = json.loads((catalog.informe_drm(desk.SHADERS_DIR, "800x600")).read_text(encoding="utf-8"))
        handler = desk.Handler.__new__(desk.Handler)
        handler.server = SimpleNamespace(output_mode="800x600", dual_drm=False)
        listed = handler._shader_list()
        self.assertEqual((listed["outputMode"], listed["dual"]), ("800x600", False))
        rows = {row["id"]: row for row in listed["shaders"]}
        for ident in ("aurora_de_tinta", "cintas_de_luz"):
            self.assertEqual(rows[ident]["test_ms"], report["shaders"][ident]["dual_ms_p95"])
            self.assertIsNone(rows[ident]["dual_gpu_ms"])      # the Library card keeps showing fps
        self.assertNotIn("test_ms", rows["flow_ribbons"])      # measured by frame rate only


if __name__ == "__main__":
    unittest.main()
