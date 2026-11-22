import tempfile
import unittest

from netinfo import Banner, NetInfo
from rutas import RUTAS_POST, HttpError
from show import Store

SAMPLE = "2: eth0    inet 192.168.1.106/24 brd 192.168.1.255 scope global eth0\\       valid_lft forever"


class BannerWiringTest(unittest.TestCase):
    def store(self, seconds=90, now=lambda: 0.0):
        store = Store(data=tempfile.mkdtemp())
        store.netinfo = NetInfo(8090, runner=lambda: SAMPLE, mdns=lambda: False)
        store.banner = Banner(seconds, clock=now)
        return store

    def test_state_lists_urls_and_banner(self):
        net = self.store().state()["network"]
        self.assertEqual(net["urls"][0]["url"], "http://192.168.1.106:8090")
        self.assertEqual(net["banner"], {"visible": True})

    def test_state_without_banner_is_empty_not_a_crash(self):
        net = Store(data=tempfile.mkdtemp()).state()["network"]
        self.assertEqual(net, {"urls": [], "banner": {"visible": False}})

    def test_route_toggles_banner(self):
        class Server:
            store = self.store(seconds=0)
        route = RUTAS_POST["/api/banner"]
        self.assertFalse(Server.store.banner.visible())
        self.assertEqual(route(Server, {"visible": True}), {"banner": {"visible": True}})
        self.assertTrue(Server.store.banner.visible())
        route(Server, {"visible": False})
        self.assertFalse(Server.store.banner.visible())

    def test_route_rejects_bad_payload_and_missing_banner(self):
        class Server:
            store = Store(data=tempfile.mkdtemp())
        route = RUTAS_POST["/api/banner"]
        for bad in ({}, {"visible": "yes"}, {"visible": 1}):
            with self.assertRaises(HttpError) as raised:
                route(Server, bad)
            self.assertEqual(raised.exception.status, 400)
        with self.assertRaises(HttpError) as raised:
            route(Server, {"visible": True})
        self.assertEqual(raised.exception.status, 409)


if __name__ == "__main__":
    unittest.main()
