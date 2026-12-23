import io
import json
import os
import struct
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
import zlib
from http.server import ThreadingHTTPServer
from pathlib import Path

import decks  # noqa: F401  (first: see brand_convert)
import catalog
import model
import portable_show
import user_images
from desk import Handler
from operator_access import Access
from show import Store
from video_library import ClipLibrary

try:
    from PIL import Image
except ImportError:          # pragma: no cover - the desk then refuses uploads
    Image = None


def picture(size=(40, 30), mode="RGB", form="PNG", color="red", **save):
    out = io.BytesIO()
    Image.new(mode, size, color).save(out, form, **save)
    return out.getvalue()


def huge_header():
    """A PNG that claims 30000 x 30000 pixels and holds none."""
    chunk = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 30000, 30000, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"")) + chunk(b"IEND", b""))


@unittest.skipIf(Image is None, "no Pillow")
class Folder(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.images = self.root / "images"
        user_images.set_dir(self.images)
        self.addCleanup(user_images.set_dir, None)

    def upload(self, data, name="photo.png"):
        return user_images.upload(name, io.BytesIO(data), len(data))

    def stored(self, ident):
        with Image.open(catalog.ruta_asset("imagenes", ident)) as image:
            image.load()
            return image


class Storage(Folder):
    def test_a_large_rotated_photo_is_turned_shrunk_and_stored_as_jpeg(self):
        exif = Image.Exif()
        exif[0x0112] = 6                     # taken with the phone upright
        result = self.upload(picture((4000, 3000), form="JPEG", exif=exif), "Álbum ../ 1!.JPG")
        self.assertRegex(result["id"], r"^upload_album_1_[0-9a-f]{8}$")
        self.assertEqual(result["name"], "album 1")
        image = self.stored(result["id"])
        self.assertEqual((image.format, image.size), ("JPEG", (1440, 1920)))

    def test_transparency_stays_png_and_an_opaque_one_does_not(self):
        clear = self.upload(picture(mode="RGBA", color=(255, 0, 0, 90)))
        self.assertEqual(self.stored(clear["id"]).mode, "RGBA")
        solid = self.upload(picture(mode="RGBA", color=(255, 0, 0, 255)))
        self.assertEqual(self.stored(solid["id"]).format, "JPEG")
        for data in (picture(mode="P"), picture(mode="L", form="JPEG", color=80), picture(form="WEBP"),
                     picture(mode="CMYK", form="JPEG", color=(0, 0, 0, 0)), picture(mode="I;16", color=40000)):
            self.assertEqual(self.stored(self.upload(data)["id"]).size, (40, 30))

    def test_listed_after_the_built_in_images_and_offered_to_the_texture_deck(self):
        first = self.upload(picture(), "a.png")["id"]
        names = list(catalog.listar_assets()["imagenes"])
        self.assertEqual(names[-1], first)
        self.assertIn("circuitos", names[:-1])
        self.assertIn(first, model.PARAMS["image"]["options"])
        self.assertIn("textura:" + first, model.PARAMS["ch0"]["options"])
        self.assertEqual(model.PARAMS["image"]["option_labels"][first], "a")
        self.assertNotIn(first, catalog.listar_assets(catalog.ASSETS_DIR)["imagenes"])
        self.assertEqual(self.upload(picture(), "a.png")["id"], first)          # the same picture again

    def test_only_upload_names_are_taken_from_the_folder(self):
        self.images.mkdir()
        (self.images / "circuitos.png").write_bytes(picture())
        (self.images / "upload_link.png").symlink_to(self.images / "circuitos.png")
        (self.images / "upload_x.gif").write_bytes(b"GIF89a")
        self.assertEqual(catalog.user_images(), {})
        self.assertNotEqual(catalog.ruta_asset("imagenes", "circuitos"), str(self.images / "circuitos.png"))

    def test_hostile_and_broken_input_is_refused(self):
        for data in (b"hello", b"<svg/>", picture()[:40], picture(form="GIF"), picture(form="BMP"), huge_header(),
                     picture((3000, 2000), form="JPEG")[:2000]):
            with self.assertRaises(ValueError):
                self.upload(data)
        for length in (0, -1, user_images.MAX_UPLOAD + 1, None):
            with self.assertRaises(ValueError):
                user_images.upload("a.png", io.BytesIO(b""), length)
        with self.assertRaisesRegex(ValueError, "interrupted"):
            user_images.upload("a.png", io.BytesIO(b"abc"), 10)
        with user_images._BUSY, self.assertRaises(user_images.Busy):
            self.upload(picture())
        self.assertEqual(list(self.images.iterdir()), [])                      # no temporary file left behind

    def test_pictures_that_are_decoded_whole_have_a_lower_limit(self):
        size = (4100, 4000)                       # 16.4 megapixels
        self.assertEqual(self.stored(self.upload(picture(size, form="JPEG"), "a.jpg")["id"]).size, (1920, 1873))
        for form in ("PNG", "WEBP"):
            with self.assertRaisesRegex(ValueError, "16 for PNG and WebP"):
                self.upload(picture(size, form=form))

    def test_delete_takes_uploads_only(self):
        ident = self.upload(picture())["id"]
        self.assertTrue(user_images.delete(ident))
        self.assertFalse(user_images.delete(ident))
        self.assertNotIn(ident, model.PARAMS["image"]["options"])
        for bad in ("circuitos", "../x", "upload_../x", None):
            with self.assertRaises(ValueError):
                user_images.delete(bad)

    def test_a_show_naming_a_missing_picture_still_loads(self):
        doc = {"base": {"image": "upload_gone_00000000", "ch0": "textura:upload_gone_00000000"}, "outputs": [{"zones": [
            {"points": [[0, 0], [1, 0], [1, 1]], "acts": [{"content": "image", "media": "upload_other"}]}]}]}
        model.validate(doc)
        self.assertEqual(user_images.used_ids(doc), ["upload_gone_00000000", "upload_other"])
        self.assertEqual(user_images.used_ids({"name": "upload_not_a_picture", "outputs": []}), [])


class Desk(Folder):
    def setUp(self):
        super().setUp()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.store = Store(media=ClipLibrary(self.root))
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
                data = reply.read()
                return reply.status, json.loads(data) if reply.headers.get_content_type() == "application/json" else data
        except urllib.error.HTTPError as error:
            with error:
                data = error.read()
            return error.code, json.loads(data) if data.startswith(b"{") else data

    def test_upload_list_thumbnail_and_delete(self):
        status, result = self.call("/api/images/Team%20photo.png", "PUT", picture((600, 300)))
        self.assertEqual((status, result["name"]), (201, "team photo"))
        ident = result["id"]
        self.assertIn(ident, self.call("/api/zone-media")[1]["images"])
        self.assertIn(ident, self.call("/api/state")[1]["schema"]["image"]["options"])
        for name in (ident, "circuitos"):
            status, data = self.call("/media/thumbs/%s.jpg" % name)
            self.assertEqual(status, 200)
            with Image.open(io.BytesIO(data)) as thumb:
                self.assertLessEqual(max(thumb.size), user_images.THUMB_SIDE)
        self.assertEqual(self.call("/media/thumbs/..%2F..%2Fdesk.jpg")[0], 404)
        self.assertEqual(self.call("/api/images/delete", "POST", {"id": ident})[0], 200)
        self.assertEqual(self.call("/api/images/delete", "POST", {"id": ident})[0], 404)
        self.assertEqual(self.call("/api/images/delete", "POST", {"id": "circuitos"})[0], 400)
        self.assertEqual(self.call("/media/thumbs/%s.jpg" % ident)[0], 404)

    def test_refusals_and_operator_access(self):
        self.assertEqual(self.call("/api/images/a.png", "PUT", b"nope")[0], 400)
        self.assertEqual(self.call("/api/images/a.png", "PUT", b"")[0], 400)
        long = {"Content-Length": str(user_images.MAX_UPLOAD + 1)}
        self.assertEqual(self.call("/api/images/a.png", "PUT", b"x", long)[0], 413)
        with user_images._BUSY:
            self.assertEqual(self.call("/api/images/a.png", "PUT", picture())[0], 429)
        self.server.access = Access("t" * 32)
        self.assertEqual(self.call("/api/images/a.png", "PUT", picture())[0], 401)
        self.assertEqual(self.call("/api/images/delete", "POST", {"id": "upload_a"})[0], 401)
        self.assertEqual(self.call("/api/clip-length?name=a.mp4")[0], 401)
        bearer = {"Authorization": "Bearer " + "t" * 32}
        self.assertEqual(self.call("/api/images/a.png", "PUT", picture(), bearer)[0], 201)

    def test_clip_length(self):
        clips = self.server.store.media.media
        (clips / "short.mp4").write_bytes((Path(catalog.ASSETS_DIR) / "orbita.mp4").read_bytes())
        (clips / "broken.mp4").write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\0" * 32)
        status, result = self.call("/api/clip-length?name=short.mp4")
        self.assertEqual(status, 200)
        self.assertTrue(result["seconds"] is None or result["seconds"] > 0, result)
        self.assertEqual(self.call("/api/clip-length?name=broken.mp4"), (200, {"seconds": None}))
        self.assertEqual(self.call("/api/clip-length?name=none.mp4")[0], 404)
        self.assertEqual(self.call("/api/clip-length?name=..%2Fshort.mp4")[0], 404)


class Packages(Folder):
    def setUp(self):
        super().setUp()
        self.ident = self.upload(picture(), "wall.png")["id"]
        self.doc = {"name": "p", "duration": 60, "outputs": [{"zones": [{"points": [[0, 0], [1, 0], [1, 1]],
                    "acts": [{"content": "image", "media": self.ident, "start": 0, "end": 60}]}]}]}
        self.zip = self.root / "p.zip"

    def rewrite(self, change):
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
        member = "images/%s.jpg" % self.ident
        self.assertEqual(set(portable_show.verify_package(self.zip)["members"]), {"show.json", member})
        portable_show.restore_package(self.zip, self.root / "restored")
        user_images.set_dir(self.root / "restored" / "images")
        self.assertEqual(catalog.ruta_asset("imagenes", self.ident), str(self.root / "restored" / member))

    def test_missing_and_tampered_pictures(self):
        portable_show.build_package(self.doc, None, None, self.zip)
        original = self.zip.read_bytes()
        member = "images/%s.jpg" % self.ident
        for change in (lambda m: m.pop(member), lambda m: m.update({member: picture()}),
                       lambda m: m.update({member: picture((4000, 40), form="JPEG")}),
                       lambda m: m.update({"images/circuitos.png": picture()}),
                       lambda m: m.update({"images/upload_x.sh": b"x"})):
            self.zip.write_bytes(original)
            self.rewrite(change)
            with self.assertRaises(portable_show.PackageError):
                portable_show.verify_package(self.zip)
        self.zip.unlink()
        user_images.delete(self.ident)
        with self.assertRaisesRegex(portable_show.PackageError, "picture not found"):
            portable_show.build_package(self.doc, None, None, self.zip)


if __name__ == "__main__":
    unittest.main()
