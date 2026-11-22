import unittest

import netinfo
from netinfo import Banner, NetInfo, banner_lines, build_urls, classify, parse_ip_addr

SAMPLE = """1: lo    inet 127.0.0.1/8 scope host lo\\       valid_lft forever preferred_lft forever
2: eth0    inet 192.168.1.106/24 brd 192.168.1.255 scope global dynamic noprefixroute eth0\\       valid_lft 85000sec preferred_lft 85000sec
3: wlan0    inet 192.168.2.229/24 brd 192.168.2.255 scope global dynamic noprefixroute wlan0\\       valid_lft 85000sec preferred_lft 85000sec
4: wlan1    inet 169.254.3.4/16 brd 169.254.255.255 scope link wlan1
"""


class ParseTest(unittest.TestCase):
    def test_parse_skips_loopback_and_link_local(self):
        self.assertEqual(parse_ip_addr(SAMPLE), [
            {"iface": "eth0", "ip": "192.168.1.106"},
            {"iface": "wlan0", "ip": "192.168.2.229"},
        ])

    def test_parse_garbage_and_empty(self):
        self.assertEqual(parse_ip_addr(""), [])
        self.assertEqual(parse_ip_addr(None), [])
        self.assertEqual(parse_ip_addr("nonsense\n\x00\xff inet\n3: x inet 999.1.1.1/8"), [])

    def test_classify(self):
        self.assertEqual(classify("eth0", "192.168.1.5"), "cable")
        self.assertEqual(classify("enp3s0", "10.0.0.5"), "cable")
        self.assertEqual(classify("wlan0", "192.168.2.5"), "wifi")
        self.assertEqual(classify("wlan0", "10.42.0.1"), "hotspot")
        self.assertEqual(classify("wlp2s0", "10.42.0.1"), "hotspot")
        self.assertEqual(classify("tun0", "10.8.0.2"), "other")


class UrlTest(unittest.TestCase):
    def test_build_urls_order_and_format(self):
        addrs = [{"iface": "wlan0", "ip": "192.168.2.229"}, {"iface": "tun0", "ip": "10.8.0.2"},
                 {"iface": "eth0", "ip": "192.168.1.106"}, {"iface": "wlan1", "ip": "10.42.0.1"}]
        urls = build_urls(addrs, 8090)
        self.assertEqual([u["kind"] for u in urls], ["hotspot", "cable", "wifi", "other"])
        self.assertEqual(urls[0], {"kind": "hotspot", "iface": "wlan1", "ip": "10.42.0.1", "url": "http://10.42.0.1:8090"})
        self.assertEqual(urls[1]["url"], "http://192.168.1.106:8090")

    def test_build_urls_dedupes_same_ip(self):
        addrs = [{"iface": "eth0", "ip": "1.2.3.4"}, {"iface": "eth0", "ip": "1.2.3.4"}]
        self.assertEqual(len(build_urls(addrs, 80)), 1)
        self.assertEqual(build_urls([], 80), [])

    def test_banner_lines(self):
        lines = banner_lines(build_urls(parse_ip_addr(SAMPLE), 8090))
        self.assertTrue(lines[0])
        text = "\n".join(lines)
        self.assertIn("http://192.168.1.106:8090", text)
        self.assertIn("http://192.168.2.229:8090", text)
        self.assertLess(text.index("192.168.1.106"), text.index("192.168.2.229"))
        none = banner_lines([])
        self.assertEqual(len(none), 2)
        self.assertNotIn("http", "\n".join(none))


class NetInfoTest(unittest.TestCase):
    def test_snapshot_caches_for_ttl(self):
        calls, now = [], [0.0]
        def runner():
            calls.append(1)
            return SAMPLE
        n = NetInfo(8090, runner=runner, clock=lambda: now[0], ttl=5.0, mdns=lambda: False)
        first = n.snapshot()
        self.assertEqual(len(first["urls"]), 2)
        now[0] = 3.0
        n.snapshot()
        self.assertEqual(len(calls), 1)
        now[0] = 6.0
        n.snapshot()
        self.assertEqual(len(calls), 2)

    def test_runner_failure_gives_empty_and_never_raises(self):
        def boom():
            raise OSError("no ip binary")
        n = NetInfo(8090, runner=boom, clock=lambda: 0.0, mdns=lambda: False)
        self.assertEqual(n.snapshot()["urls"], [])

    def test_snapshot_has_lines(self):
        n = NetInfo(8090, runner=lambda: SAMPLE, clock=lambda: 0.0, mdns=lambda: False)
        self.assertEqual(n.lines(), banner_lines(n.snapshot()["urls"]))


class BannerTest(unittest.TestCase):
    def test_visible_until_deadline(self):
        now = [10.0]
        b = Banner(seconds=60, clock=lambda: now[0])
        self.assertTrue(b.visible())
        now[0] = 69.9
        self.assertTrue(b.visible())
        now[0] = 70.1
        self.assertFalse(b.visible())

    def test_set_and_hide(self):
        now = [0.0]
        b = Banner(seconds=5, clock=lambda: now[0])
        b.set(False)
        self.assertFalse(b.visible())
        b.set(True)
        self.assertTrue(b.visible())
        now[0] = 100.0
        self.assertTrue(b.visible())  # an explicit show stays until hidden
        b.set(False)
        self.assertFalse(b.visible())

    def test_zero_seconds_starts_hidden(self):
        self.assertFalse(Banner(seconds=0, clock=lambda: 0.0).visible())

    def test_state(self):
        b = Banner(seconds=5, clock=lambda: 0.0)
        self.assertEqual(b.state(), {"visible": True})

class VirtualInterfaceTest(unittest.TestCase):
    def test_virtual_interfaces_are_skipped_and_banner_is_capped(self):
        text = "\n".join(
            "%d: %s    inet 10.0.%d.1/24 scope global %s" % (n, name, n, name)
            for n, name in enumerate(["docker0", "br-1a2b", "veth9", "virbr0", "eth0"]))
        self.assertEqual([a["iface"] for a in parse_ip_addr(text)], ["eth0"])
        urls = [{"kind": "other", "iface": "tun%d" % n, "ip": "10.1.0.%d" % n, "url": "http://10.1.0.%d:1" % n} for n in range(9)]
        info = NetInfo(1, runner=lambda: "\n".join("%d: tun%d inet 10.1.0.%d/24" % (n, n, n) for n in range(9)), mdns=lambda: False)
        self.assertEqual(len(info.snapshot()["urls"]), 9)
        self.assertEqual(len(info.lines()), 1 + 4)


class MdnsNameTest(unittest.TestCase):
    def net(self, hostname="kshow", running=True, sample=SAMPLE):
        return NetInfo(8090, runner=lambda: sample, hostname=lambda: hostname, mdns=lambda: running)

    def test_name_is_added_when_avahi_runs(self):
        urls = self.net().snapshot()["urls"]
        self.assertEqual(urls[-1], {"kind": "name", "iface": None, "ip": None, "url": "http://kshow.local:8090"})

    def test_banner_shows_name_last_even_past_the_ip_cap(self):
        lines = self.net().lines()
        self.assertEqual(lines[-1], "Name     http://kshow.local:8090")

    def test_no_name_without_avahi_or_with_odd_hostnames(self):
        for hostname, running in (("kshow", False), ("", True), ("localhost", True), ("a.b", True)):
            kinds = [u["kind"] for u in self.net(hostname, running).snapshot()["urls"]]
            self.assertNotIn("name", kinds)

    def test_no_name_when_there_are_no_addresses(self):
        self.assertEqual(self.net(sample="").snapshot()["urls"], [])

    def test_failing_hostname_lookup_does_not_break_snapshot(self):
        def boom():
            raise OSError("no")
        net = NetInfo(8090, runner=lambda: SAMPLE, hostname=boom, mdns=lambda: True)
        self.assertTrue(net.snapshot()["urls"])

    def test_qr_url_is_an_ip_url_never_the_name(self):
        net = self.net()
        self.assertTrue(net.qr_url().startswith("http://192."))
        self.assertIsNone(self.net(sample="").qr_url())

    def test_mdns_name_helper(self):
        self.assertEqual(netinfo.mdns_name("KShow", True), "kshow.local")
        self.assertIsNone(netinfo.mdns_name("kshow", False))


if __name__ == "__main__":
    unittest.main()
