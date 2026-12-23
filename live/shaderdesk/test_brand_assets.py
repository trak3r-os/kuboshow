import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import decks  # noqa: F401  (first: see brand_convert)
import brand_assets
import brand_convert
import decks_object
import decks_text
import model
import portable_show
import projection_zones
import svg_outline
import texto3d
from desk import Handler
from operator_access import Access
from show import Store

FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf")
CAN_FONT = FONT.is_file() and brand_assets.has_fonttools()
SVG = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 100">'
       b'<path d="M50 5a45 45 0 1 1-.01 0zM50 28a22 22 0 1 0 .01 0z"/>'
       b'<path d="M120 5h60v90h-60z"/><path d="M200 5h90v20h-35v70h-20v-70h-35z"/></svg>')
LOGO = "logo_acme"
OWN = "user_house"


class Folder(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        brand_assets.set_dir(self.root / "brand")
        self.addCleanup(brand_assets.set_dir, None)


class Storage(Folder):
    def test_logo_becomes_model_outlines_and_option(self):
        result = brand_assets.upload("logos", "Acme.svg", SVG)
        self.assertEqual((result["id"], result["name"]), (LOGO, "Acme"))
        mesh = decks_object.cargar_obj(decks_object.ruta_modelo(LOGO))
        self.assertLess(mesh.triangulos, 3000)
        self.assertIn(LOGO, model.PARAMS["model"]["options"])
        self.assertEqual(model.PARAMS["model"]["option_labels"], {LOGO: "Logo: Acme"})
        (logo,) = brand_assets.listing()["logos"]
        self.assertEqual((len(logo["contours"]), logo["width"]), (4, 1.0))
        self.assertEqual(sorted(p.name for p in (self.root / "brand" / "logos").iterdir()),
                         [LOGO + ".json", LOGO + ".obj"])

    def test_the_extrusion_is_watertight(self):
        obj = brand_convert.convert_logo(SVG)["obj"]
        points, faces = [], []
        for line in obj.splitlines():
            tag, *rest = line.split()
            if tag == "v":
                points.append(tuple(rest))
            elif tag == "f":
                faces.append([points[int(part.split("/")[0]) - 1] for part in rest])
        edges = {}
        for face in faces:
            for a, b in zip(face, face[1:] + face[:1]):
                edges[a, b] = edges.get((a, b), 0) + 1
        self.assertTrue(all(edges.get((b, a)) == count for (a, b), count in edges.items()))

    def test_overwrite_and_delete(self):
        brand_assets.upload("logos", "Acme.svg", SVG)
        with self.assertRaises(FileExistsError):
            brand_assets.upload("logos", "acme.svg", SVG)
        before = brand_assets.revision()
        brand_assets.upload("logos", "acme.svg", SVG, overwrite=True)
        self.assertGreater(brand_assets.revision(), before)
        self.assertTrue(brand_assets.delete(LOGO))
        self.assertFalse(brand_assets.delete(LOGO))
        self.assertIsNone(decks_object.ruta_modelo(LOGO))
        self.assertNotIn(LOGO, model.PARAMS["model"]["options"])
        self.assertNotIn("option_labels", model.PARAMS["model"])

    def test_names_ids_and_limits(self):
        self.assertEqual(brand_assets._identity("logos", "../../Gala Ñ 2026!.svg")[0], "logo_gala_n_2026")
        for bad in ("___.svg", "日本.svg", ""):
            with self.assertRaises(ValueError):
                brand_assets.upload("logos", bad, SVG)
        for bad in ("logo_../x", "logo_A", "x", None, "user_" + "a" * 41):
            with self.assertRaises(ValueError):
                brand_assets.delete(bad)
        with self.assertRaisesRegex(ValueError, "1 MB"):
            brand_assets.upload("logos", "big.svg", b"<" * (1024 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, "SVG"):
            brand_assets.upload("logos", "a.svg", b"\x89PNG")
        with self.assertRaisesRegex(ValueError, "TTF or OTF"):
            brand_assets.upload("fonts", "a.ttf", b"wOFF" + b"\0" * 20)
        with mock.patch.object(brand_assets, "MAX_ASSETS", 1):
            brand_assets.upload("logos", "one.svg", SVG)
            with self.assertRaisesRegex(ValueError, "already 1"):
                brand_assets.upload("logos", "two.svg", SVG)
            brand_assets.upload("logos", "one.svg", SVG, overwrite=True)

    def test_without_fonttools_or_directory_the_upload_says_why(self):
        with mock.patch.object(brand_assets, "has_fonttools", lambda: False):
            with self.assertRaisesRegex(brand_assets.Unavailable, "pip install fonttools"):
                brand_assets.upload("fonts", "a.ttf", b"\x00\x01\x00\x00" + b"\0" * 20)
        with mock.patch.dict(sys.modules, {"make_font": None}):
            with self.assertRaisesRegex(ValueError, "pip install fonttools"):
                brand_convert.convert_font(b"")
        brand_assets.set_dir(None)
        with self.assertRaises(brand_assets.Unavailable):
            brand_assets.upload("logos", "a.svg", SVG)

    def test_importing_the_desk_side_does_not_need_fonttools(self):
        code = ("import sys; sys.modules['fontTools'] = None; import decks, brand_assets, brand_convert, desk; "
                "assert 'make_font' not in sys.modules")
        subprocess.run([sys.executable, "-c", code], check=True, cwd=Path(__file__).parent, capture_output=True)

    def test_busy_failed_and_slow_conversions(self):
        with brand_assets._CONVERTING:
            with self.assertRaises(brand_assets.Busy):
                brand_assets.upload("logos", "a.svg", SVG)
        with self.assertRaisesRegex(ValueError, "DOCTYPE"):
            brand_assets.upload("logos", "a.svg", b"<!DOCTYPE svg [<!ENTITY a 'a'>]><svg/>")
        with mock.patch.object(brand_assets, "CONVERT_TIMEOUT", .001):
            with self.assertRaisesRegex(ValueError, "too long"):
                brand_assets.upload("logos", "a.svg", SVG)
        self.assertFalse((self.root / "brand").exists())

    def test_symlinks_and_damaged_files_are_not_listed(self):
        folder = self.root / "brand" / "logos"
        folder.mkdir(parents=True)
        outside = self.root / "outside.json"
        outside.write_text(json.dumps({"contours": [[[0, 0], [1, 0], [1, 1]]], "width": 1, "height": 1}))
        (folder / "logo_link.json").symlink_to(outside)
        (folder / "logo_link.obj").symlink_to(outside)
        (folder / "logo_bad.json").write_text("{")
        (folder / "logo_bad.obj").write_text("")
        self.assertEqual(brand_assets.listing()["logos"], [])
        self.assertIsNone(brand_assets.logo_obj("logo_link"))


@unittest.skipUnless(CAN_FONT, "needs fontTools and DejaVu Serif")
class Fonts(Folder):
    def test_font_becomes_glyphs_the_text_deck_reads(self):
        result = brand_assets.upload("fonts", "House.ttf", FONT.read_bytes())
        self.assertEqual(result["id"], OWN)
        self.assertEqual([p.name for p in (self.root / "brand" / "fonts").iterdir()], [OWN + ".json"])
        self.assertIn(OWN, model.PARAMS["font"]["options"])
        self.assertEqual(model.PARAMS["font"]["option_labels"][OWN], "Own: House")
        source = decks_text.cargar_fuente_propia(OWN, brand_assets.revision())
        mesh = texto3d.malla_texto("Ag0é", source)
        self.assertGreater(mesh.triangulos, 200)
        self.assertEqual(len(source.glifos["O"]["contornos"]), 2)
        (font,) = brand_assets.listing()["fonts"]
        self.assertGreater(len(font["contours"]), 5)
        brand_assets.delete(OWN)
        self.assertNotIn(OWN, model.PARAMS["font"]["options"])
        self.assertNotIn(OWN, model.PARAMS["font"]["option_labels"])
        self.assertIn("sans", model.PARAMS["font"]["option_labels"])

    def test_a_font_without_latin_letters_is_refused(self):
        from fontTools import subset
        from fontTools.ttLib import TTFont
        font = TTFont(FONT)
        cut = subset.Subsetter()
        cut.populate(text="0123456789")
        cut.subset(font)
        path = self.root / "digits.ttf"
        font.save(path)
        with self.assertRaisesRegex(ValueError, "basic Latin"):
            brand_assets.upload("fonts", "digits.ttf", path.read_bytes())

    def test_a_truncated_font_is_refused(self):
        with self.assertRaises(ValueError):
            brand_assets.upload("fonts", "cut.ttf", FONT.read_bytes()[:4000])


class Shows(Folder):
    DOC = {"name": "brand", "duration": 10, "base": {"model": LOGO, "font": OWN},
           "tracks": [{"param": "model", "keys": [{"t": 1, "value": "logo_other"}]}],
           "bindings": [{"source": "audio.bass", "param": "font", "low": "sans", "high": OWN}]}

    def test_a_show_with_missing_files_still_loads(self):
        store = Store()
        store.configure(self.DOC)
        values = store.state()["values"]
        self.assertEqual((values["model"], values["font"]), (LOGO, OWN))
        store.update({"model": "logo_nothing"})
        store.input({"source": "audio.bass", "value": 1})
        for bad in ({"model": "logo_../x"}, {"model": "nothing"}, {"font": "user_A"}, {"material": "logo_x"}):
            with self.assertRaises(ValueError):
                store.update(bad)

    def test_used_ids(self):
        doc = dict(self.DOC, scenes=[{"name": "logo_scene", "shader": "user_shader", "base": {},
                                      "layers": [{"params": {"font": "user_layer"}}]}],
                   triggers=[{"action": {"type": "object", "name": "logo_pad"}}])
        self.assertEqual(brand_assets.used_ids(doc),
                         {"logos": [LOGO, "logo_other", "logo_pad"], "fonts": [OWN, "user_layer"]})

    def test_the_object_deck_falls_back_and_follows_a_replaced_logo(self):
        class Scene:
            def __init__(self):
                self.loaded = []

            def malla_obj(self, key, path):
                self.loaded.append(key)
                return decks_object.cargar_obj(path)

        deck = decks_object.Objeto3D()
        deck.escena = scene = Scene()
        deck._elegir_malla("prism")
        deck._elegir_malla(LOGO)
        self.assertEqual(deck._modelo, "torus")                  # the default, not the previous model
        self.assertIn(LOGO, deck.estado()["error"])
        deck._elegir_malla(LOGO)
        self.assertEqual(scene.loaded, ["prism", "torus"])
        brand_assets.upload("logos", "acme.svg", SVG)
        deck._elegir_malla(LOGO)
        self.assertEqual((deck._modelo, "error" in deck.estado()), (LOGO, False))
        brand_assets.upload("logos", "acme.svg", SVG, overwrite=True)
        deck._elegir_malla(LOGO)
        self.assertNotEqual(scene.loaded[-1], scene.loaded[-2])    # a new cache key: not the stale mesh
        brand_assets.delete(LOGO)
        deck._elegir_malla(LOGO)
        self.assertEqual(deck._modelo, "torus")

    def test_a_logo_that_does_not_spin_faces_the_front(self):
        deck = decks_object.Objeto3D()
        deck._angulo = 90.0

        class Ctx:
            ahora = 1.0
        deck._avanzar(Ctx, {"spin": 0.0, "pulse": 0.0, "model": "torus"})
        self.assertEqual(deck._angulo, 90.0)
        deck._avanzar(Ctx, {"spin": 0.0, "pulse": 0.0, "model": LOGO})
        self.assertEqual(deck._angulo, 0.0)

    def test_zone_outlines(self):
        brand_assets.upload("logos", "acme.svg", SVG)
        zones, message = brand_assets.zone_outlines(LOGO, 16 / 9, 16)
        projection_zones.validate_zones(zones)
        self.assertEqual(len(zones), 3)
        self.assertIn("1 hole(s) left out", message)
        self.assertIn("Simplified from", message)
        xs = [p[0] for z in zones for p in z["points"]]
        ys = [p[1] for z in zones for p in z["points"]]
        self.assertAlmostEqual((max(xs) - min(xs)) * 16 / 9 / (max(ys) - min(ys)), 285 / 90, delta=.1)
        self.assertAlmostEqual(min(xs) + max(xs), 1, delta=.01)
        zones, message = brand_assets.zone_outlines(LOGO, 16 / 9, 2)
        self.assertEqual(len(zones), 2)
        self.assertIn("1 smaller shape(s) left out", message)
        for bad in ((LOGO, 16 / 9, 0), ("logo_gone", 1.0, 4), ("x", 1.0, 4), (LOGO, "1", 4)):
            with self.assertRaises(ValueError):
                brand_assets.zone_outlines(*bad)

    def test_jagged_outlines_become_valid_contours(self):
        import math
        import random
        rnd = random.Random(3)
        for _ in range(20):
            points = [[.5 + r * math.cos(i * .1), .5 + r * math.sin(i * .1)]
                      for i, r in enumerate(rnd.uniform(.05, .45) for _ in range(62))]
            ring, _ = brand_assets._zone_ring(points)
            self.assertLessEqual(len(ring), 16)


class Desk(Folder):
    def setUp(self):
        super().setUp()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.store = Store()
        self.server.access = Access(None)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": .01})
        thread.start()
        self.addCleanup(lambda: (self.server.shutdown(), thread.join(), self.server.server_close()))

    def call(self, path, method="GET", body=None, headers=None):
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        request = urllib.request.Request("http://127.0.0.1:%d%s" % (self.server.server_port, path), data=body,
                                         method=method, headers=headers or {})
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def test_upload_list_outline_and_delete(self):
        status, result = self.call("/api/brand/logos/Acme%20Co.svg", "PUT", SVG)
        self.assertEqual((status, result["id"]), (201, "logo_acme_co"))
        self.assertEqual(self.call("/api/brand/logos/Acme%20Co.svg", "PUT", SVG)[0], 409)
        self.assertEqual(self.call("/api/brand/logos/Acme%20Co.svg?overwrite=1", "PUT", SVG)[0], 201)
        status, listed = self.call("/api/brand")
        self.assertEqual([i["id"] for i in listed["logos"]], ["logo_acme_co"])
        self.assertIn("logo_acme_co", self.call("/api/state")[1]["schema"]["model"]["options"])
        status, added = self.call("/api/brand/zones", "POST", {"id": "logo_acme_co", "output": 0, "aspect": 1.5})
        self.assertEqual((status, added["added"], added["had"]), (200, 3, 0))
        self.assertEqual(len(self.call("/api/state")[1]["show"]["outputs"][0]["zones"]), 3)
        self.server.store.history({"action": "undo"})
        self.assertFalse(self.call("/api/state")[1]["show"]["outputs"][0].get("zones"))
        self.assertEqual(self.call("/api/brand/zones", "POST", {"id": "logo_acme_co", "output": 5})[0], 400)
        self.assertEqual(self.call("/api/brand/delete", "POST", {"id": "logo_acme_co"})[0], 200)
        self.assertEqual(self.call("/api/brand/delete", "POST", {"id": "logo_acme_co"})[0], 404)
        self.assertEqual(self.call("/api/brand/delete", "POST", {"id": "../x"})[0], 400)

    def test_refusals(self):
        self.assertEqual(self.call("/api/brand/logos/a.svg", "PUT", b"<svg")[0], 400)
        self.assertEqual(self.call("/api/brand/nothing/a.svg", "PUT", SVG)[0], 404)
        self.assertEqual(self.call("/api/brand/logos/a.svg", "PUT", b"")[0], 400)
        status, _ = self.call("/api/brand/logos/a.svg", "PUT", b"x", {"Content-Length": str(2 * 1024 * 1024)})
        self.assertEqual(status, 413)
        with mock.patch.object(brand_assets, "has_fonttools", lambda: False):
            status, result = self.call("/api/brand/fonts/a.ttf", "PUT", b"\x00\x01\x00\x00" + b"\0" * 20)
            self.assertEqual((status, "fontTools" in result["error"]), (503, True))
        with brand_assets._CONVERTING:
            self.assertEqual(self.call("/api/brand/logos/a.svg", "PUT", SVG)[0], 429)

    def test_operator_access(self):
        self.server.access = Access("t" * 32)
        self.assertEqual(self.call("/api/brand")[0], 401)
        self.assertEqual(self.call("/api/brand/logos/a.svg", "PUT", SVG)[0], 401)
        self.assertEqual(self.call("/api/brand/delete", "POST", {"id": LOGO})[0], 401)
        bearer = {"Authorization": "Bearer " + "t" * 32}
        self.assertEqual(self.call("/api/brand/logos/a.svg", "PUT", SVG, bearer)[0], 201)
        status, _ = self.call("/api/brand/logos/b.svg", "PUT", SVG, dict(bearer, Origin="http://example.invalid"))
        self.assertEqual(status, 403)


class Packages(Folder):
    def setUp(self):
        super().setUp()
        brand_assets.upload("logos", "acme.svg", SVG)
        self.doc = {"name": "p", "duration": 5, "base": {"model": LOGO}}
        if CAN_FONT:
            brand_assets.upload("fonts", "house.ttf", FONT.read_bytes())
            self.doc["base"]["font"] = OWN
        self.zip = self.root / "p.zip"

    def rewrite(self, change):
        """The package with its members changed and an honest manifest."""
        with zipfile.ZipFile(self.zip) as archive:
            members = {n: archive.read(n) for n in archive.namelist() if n != "manifest.json"}
        change(members)
        manifest = {"format": portable_show.MANIFEST_FORMAT, "members": {
            n: {"size": len(d), "sha256": portable_show._sha256(d)} for n, d in members.items()}}
        with zipfile.ZipFile(self.zip, "w") as archive:
            for name, data in members.items():
                archive.writestr(name, data)
            archive.writestr("manifest.json", json.dumps(manifest))

    def test_round_trip(self):
        portable_show.build_package(self.doc, None, None, self.zip)
        names = set(portable_show.verify_package(self.zip)["members"])
        expected = {"show.json", "brand/logos/logo_acme.json", "brand/logos/logo_acme.obj"}
        if CAN_FONT:
            expected.add("brand/fonts/user_house.json")
        self.assertEqual(names, expected)
        portable_show.restore_package(self.zip, self.root / "restored")
        brand_assets.set_dir(self.root / "restored" / "brand")
        self.assertIsNotNone(decks_object.ruta_modelo(LOGO))
        self.assertEqual([i["id"] for i in brand_assets.listing()["logos"]], [LOGO])
        self.assertEqual(len(brand_assets.listing()["fonts"]), int(CAN_FONT))

    def test_missing_and_tampered_files(self):
        with self.assertRaisesRegex(portable_show.PackageError, "not found"):
            portable_show.build_package({"base": {"model": "logo_gone"}}, None, None, self.zip)
        portable_show.build_package(self.doc, None, None, self.zip)
        original = self.zip.read_bytes()
        cases = [
            lambda m: m.pop("brand/logos/logo_acme.obj"),
            lambda m: m.update({"brand/logos/logo_acme.obj": b"v 1 2\nf 1 2 3\n"}),
            lambda m: m.update({"brand/logos/logo_acme.json": b'{"contours": 1}'}),
            lambda m: m.update({"brand/logos/evil.sh": b"x"}),
            lambda m: m.update({"brand/fonts/user_x.json": b'{"unidades": 1000}'}),
            lambda m: m.update({"brand/fonts/user_x.obj": b"v 0 0 0"}),
        ]
        for change in cases:
            self.zip.write_bytes(original)
            self.rewrite(change)
            with self.assertRaises(portable_show.PackageError):
                portable_show.verify_package(self.zip)

    def test_a_package_without_uploads_is_as_before(self):
        portable_show.build_package({"name": "plain"}, None, None, self.zip)
        self.assertEqual(set(portable_show.verify_package(self.zip)["members"]), {"show.json"})


if __name__ == "__main__":
    unittest.main()
