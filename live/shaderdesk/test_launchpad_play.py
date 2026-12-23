"""The default Launchpad map, "play" pads, device detection and the pad-light route."""
import unittest
from types import SimpleNamespace

import instant
import launchpad
import model
from launchpad import PadMap, default_config, device_kind, find_device, grid, validate_config
from rutas import RUTAS_POST
from show import Store

MK3 = grid("mini_mk3")
LEGACY = grid("mini_legacy")
LOOK_PAD = MK3["rows"][0][0]        # midi.note.1.81
HIT_PAD = MK3["rows"][5][0]         # midi.note.1.31


def ports(*rows):
    return [{"port": port, "name": name} for port, name in rows]


class Desk:
    """A PadMap over fakes: values, the play status and everything it applies."""

    def __init__(self, cfg=None):
        self.actions, self.now = [], 100.0
        self.values = {"hue": 0.5, "speed": 1.0, "level": 0.5, "freeze": False, "blackout": False}
        self.play = {"look": None, "mood": None, "hits": [], "music": False,
                     "autopilot": {"on": False, "mood": "all", "seconds": 20, "remaining": None}}
        self.map = PadMap(self.actions.append, model.PARAMS, model.checked, lambda: self.values,
                          play=lambda: self.play, clock=lambda: self.now)
        if cfg is not None:
            self.map.configure(cfg)

    def commands(self):
        return [a["command"] for a in self.actions if a["type"] == "play"]

    def tap(self, source):
        self.actions.clear()
        self.map.feed(source, 1.0)
        self.map.feed(source, 0.0)
        return self.actions


class DetectTest(unittest.TestCase):
    def test_names(self):
        for name, kind in (("Launchpad Mini MK3 LPMiniMK3 DA", "mini_mk3"), ("LPMiniMK3 MIDI", "mini_mk3"),
                           ("Launchpad Mini MIDI 1", "mini_legacy"), ("Launchpad MIDI 1", "mini_legacy"),
                           ("Launchpad S MIDI 1", "mini_legacy"), ("Launchpad X LPX MIDI", "x"),
                           ("Launchpad Pro MK3 LPProMK3 MIDI", "pro_mk3"), ("Launchpad MK2 MIDI 1", None),
                           ("Launchpad Pro MIDI 2", None), ("nanoKONTROL2 MIDI 1", None), ("", None)):
            self.assertEqual(device_kind(name), kind, name)

    def test_mk3_lights_go_to_the_midi_interface_not_daw(self):
        truncated = ports(("hw:1,0,0", "Launchpad Mini MK3 LPMiniMK3 DA"), ("hw:1,0,1", "Launchpad Mini MK3 LPMiniMK3 MI"))
        numbered = ports(("hw:2,0,1", "Launchpad Mini MK3 MIDI 2"), ("hw:2,0,0", "Launchpad Mini MK3 MIDI 1"))
        bare = ports(("hw:3,0,0", "Launchpad Mini MK3"), ("hw:3,0,1", "Launchpad Mini MK3"))
        for listing, port in ((truncated, "hw:1,0,1"), (truncated[::-1], "hw:1,0,1"), (numbered, "hw:2,0,1"),
                              (bare, "hw:3,0,1")):
            self.assertEqual(find_device(listing), {"port": port, "kind": "mini_mk3", "name": "Launchpad Mini MK3"})

    def test_pro_mk3_midi_is_first_and_classic_has_one_port(self):
        pro = ports(("hw:1,0,2", "Launchpad Pro MK3 LPProMK3 DAW"), ("hw:1,0,0", "Launchpad Pro MK3 LPProMK3 MIDI"),
                    ("hw:1,0,1", "Launchpad Pro MK3 LPProMK3 DIN"))
        self.assertEqual(find_device(pro)["port"], "hw:1,0,0")
        old = ports(("hw:0,0,0", "Other synth"), ("hw:2,0,0", "Launchpad Mini MIDI 1"))
        self.assertEqual(find_device(old)["port"], "hw:2,0,0")
        self.assertEqual(find_device(old)["kind"], "mini_legacy")
        self.assertIsNone(find_device(ports(("hw:1,0,0", "UM-ONE MIDI 1"))))


class GeometryTest(unittest.TestCase):
    def test_addresses(self):
        self.assertEqual(MK3["rows"][0][0], "midi.note.1.81")
        self.assertEqual(MK3["rows"][7][7], "midi.note.1.18")
        self.assertEqual((MK3["top"][0], MK3["top"][7]), ("midi.cc.1.91", "midi.cc.1.98"))
        self.assertEqual((MK3["side"][0], MK3["side"][7]), ("midi.cc.1.89", "midi.cc.1.19"))
        self.assertEqual(LEGACY["rows"][7][7], "midi.note.1.119")
        self.assertEqual((LEGACY["top"][0], LEGACY["side"][7]), ("midi.cc.1.104", "midi.note.1.120"))
        for name in launchpad.MODELS:
            self.assertEqual(len(set(launchpad.all_sources(name))), 80)


class DefaultMapTest(unittest.TestCase):
    def test_every_control_of_both_models_is_mapped(self):
        for name in launchpad.MODELS:
            cfg = validate_config(default_config(name), model.PARAMS, model.checked)
            sources = [p["source"] for p in cfg["pads"]] + [s for sl in cfg["sliders"] for s in sl["sources"]]
            self.assertEqual(sorted(sources), sorted(launchpad.all_sources(name)))

    def test_rows(self):
        g = MK3
        by_source = {p["source"]: p for p in default_config("mini_mk3")["pads"]}
        for row, (mood, _, color) in enumerate(instant.MOODS):
            self.assertEqual([by_source[s]["command"] for s in g["rows"][row]],
                             [{"action": "look", "id": "%s_%d" % (mood, n)} for n in range(1, 9)])
            self.assertEqual({by_source[s]["color"] for s in g["rows"][row]}, {color})
            self.assertEqual(by_source[g["side"][row]]["command"], {"action": "autopilot", "mood": mood})
        self.assertEqual([by_source[s]["command"]["id"] for s in g["rows"][5]], list(instant.HIT_IDS))
        self.assertEqual(by_source[g["side"][7]]["param"], "blackout")
        self.assertEqual([by_source[s].get("command", {}).get("action") for s in g["top"][2:7]],
                         ["surprise", "next", "autopilot", "music", "tap"])
        self.assertEqual([by_source[s]["param"] for s in (g["top"][0], g["top"][1], g["top"][7])],
                         ["level", "level", "freeze"])

    def test_speed_slider_is_useful_and_keeps_1x(self):
        d = Desk()
        values = []
        for source in MK3["rows"][7]:
            d.tap(source)
            values.append(d.actions[0]["value"])
        self.assertEqual(values, [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0])
        self.assertEqual([d.map.lit()[s]["on"] for s in MK3["rows"][7]], [True] * 4 + [False] * 4)
        d.values["speed"] = -3.0
        self.assertEqual([d.map.lit()[s]["on"] for s in MK3["rows"][7]], [True] + [False] * 7)

    def test_slider_range_validation(self):
        base = {"param": "speed", "sources": [MK3["rows"][0][0], MK3["rows"][0][1]]}
        for bad in ({"low": -9}, {"high": "x"}, {"low": 1, "high": 1}):
            with self.assertRaises(ValueError):
                validate_config({"sliders": [dict(base, **bad)]}, model.PARAMS, model.checked)


class PlayPadTest(unittest.TestCase):
    def test_command_validation(self):
        def check(command):
            return validate_config({"pads": [{"source": LOOK_PAD, "mode": "play", "command": command}]},
                                   model.PARAMS, model.checked)["pads"][0]["command"]
        for good in ({"action": "look", "id": "party_1"}, {"action": "hit", "id": "flash"}, {"action": "tap"},
                     {"action": "autopilot", "mood": "all", "seconds": 8, "on": True}, {"action": "music"}):
            self.assertEqual(check(good), good)
        for bad in (None, {}, {"action": "explode"}, {"action": "look"}, {"action": "look", "id": "party_9"},
                    {"action": "hit", "id": "flash", "on": True}, {"action": "next", "id": "party_1"},
                    {"action": "autopilot", "mood": "sad"}, {"action": "autopilot", "seconds": 0},
                    {"action": "music", "on": 1}):
            with self.assertRaises(ValueError, msg=str(bad)):
                check(bad)

    def test_look_fires_on_press_and_hit_is_held(self):
        d = Desk()
        d.tap(LOOK_PAD)
        self.assertEqual(d.actions, [{"type": "play", "command": {"action": "look", "id": "party_1"}, "rule": "pad"}])
        d.actions.clear()
        d.map.feed(HIT_PAD, 1.0)
        d.map.feed(HIT_PAD, 0.0)
        self.assertEqual(d.commands(), [{"action": "hit", "id": "flash", "on": True},
                                        {"action": "hit", "id": "flash", "on": False}])

    def test_mood_button_starts_that_mood_and_stops_only_the_running_one(self):
        d = Desk()
        party = MK3["side"][0]
        d.tap(party)
        self.assertEqual(d.commands(), [{"action": "autopilot", "mood": "party", "on": True}])
        d.play["autopilot"] = {"on": True, "mood": "chill"}
        d.tap(party)
        self.assertTrue(d.commands()[0]["on"])
        d.play["autopilot"] = {"on": True, "mood": "party"}
        self.assertTrue(d.map.lit()[party]["on"])
        self.assertFalse(d.map.lit()[MK3["side"][1]]["on"])
        d.tap(party)
        self.assertFalse(d.commands()[0]["on"])

    def test_lit_follows_the_play_status(self):
        d = Desk()
        d.play.update(look="party_1", hits=["flash"], music=True)
        d.play["autopilot"] = {"on": True, "mood": "all"}
        lit = d.map.lit()
        self.assertEqual(lit[LOOK_PAD], {"on": True, "color": "pink", "pulse": True})
        self.assertFalse(lit[MK3["rows"][0][1]]["on"])
        self.assertTrue(lit[HIT_PAD]["on"])
        self.assertTrue(lit[MK3["top"][4]]["on"])       # autopilot
        self.assertTrue(lit[MK3["top"][5]]["on"])       # music
        self.assertTrue(lit[MK3["side"][5]]["on"])      # autopilot of everything
        self.assertFalse(lit[MK3["top"][3]]["on"])      # next

    def test_every_pad_lights_while_pressed(self):
        d = Desk()
        following = MK3["top"][3]
        d.map.feed(following, 1.0)
        self.assertTrue(d.map.lit()[following]["on"])
        d.map.feed(following, 0.0)
        self.assertFalse(d.map.lit()[following]["on"])

    def test_current_look_pulses_on_mk3_only(self):
        d = Desk()
        d.play["look"] = "party_1"
        leds = d.map.leds()
        self.assertNotIn(LOOK_PAD, leds)
        self.assertEqual(leds["midi.note.3.81"], launchpad.BRIGHT["mini_mk3"]["pink"])
        self.assertEqual(leds[MK3["rows"][0][1]], launchpad.DIM["mini_mk3"]["pink"])
        d.map.report("mini_legacy")
        leds = d.map.leds()
        first = LEGACY["rows"][0][0]
        self.assertEqual(leds[first], launchpad.BRIGHT["mini_legacy"]["red"])
        self.assertFalse(any(source.startswith("midi.note.3.") for source in leds))

    def test_held_hit_is_released_when_the_map_changes(self):
        d = Desk()
        d.map.feed(HIT_PAD, 1.0)
        d.actions.clear()
        d.map.configure(None)       # the same map: still held
        self.assertEqual(d.actions, [])
        d.map.configure({"pads": []})
        self.assertEqual(d.commands(), [{"action": "hit", "id": "flash", "on": False}])

    def test_other_controllers_do_not_work_the_default_map(self):
        d = Desk()
        d.map.feed(MK3["side"][7], 1.0, False)      # CC 19 is also a knob of a nanoKONTROL2
        d.map.feed(LOOK_PAD, 1.0, False)
        self.assertEqual(d.actions, [])
        d.map.configure({"pads": [{"source": LOOK_PAD, "mode": "scene", "name": "A"}]})
        d.map.feed(LOOK_PAD, 1.0, False)            # a map the show made is for whatever controller it was made for
        self.assertEqual(len(d.actions), 1)


class DeviceTest(unittest.TestCase):
    def test_default_map_follows_the_device_and_own_maps_do_not(self):
        d = Desk()
        self.assertEqual(d.map.config()["model"], "mini_mk3")
        self.assertIsNone(d.map.device())
        d.map.report("mini_legacy", "Launchpad Mini")
        self.assertEqual(d.map.config()["model"], "mini_legacy")
        self.assertEqual(d.map.device(), "mini_legacy")
        d.now += 10         # no more reports: not connected, but the map stays
        self.assertIsNone(d.map.device())
        self.assertEqual(d.map.config()["model"], "mini_legacy")
        d.map.configure({"model": "mini_mk3", "pads": []})
        d.map.report("mini_legacy")
        self.assertEqual(d.map.config(), {"model": "mini_mk3", "pads": [], "sliders": []})
        with self.assertRaises(ValueError):
            d.map.report("apc")

    def test_init_message_per_device(self):
        d = Desk()
        for kind, code in (("mini_mk3", "0D"), ("x", "0C"), ("pro_mk3", "0E")):
            d.map.report(kind)
            self.assertEqual(d.map.init_hex(), "F0 00 20 29 02 %s 0E 01 F7" % code)
        d.map.report("mini_legacy")
        self.assertEqual(d.map.init_hex(), "B0 00 00")

    def test_explicit_empty_map_stays_empty(self):
        d = Desk({"model": "mini_mk3", "pads": [], "sliders": []})
        self.assertEqual(d.map.lit(), {})
        self.assertTrue(d.map.status()["custom"])


class RouteTest(unittest.TestCase):
    def test_report_and_full_status(self):
        server = SimpleNamespace(store=Store())
        route = RUTAS_POST["/api/pads"]
        out = route(server, {"device": "mini_legacy", "name": "Launchpad Mini"})
        self.assertEqual((out["device"], out["custom"], len(out["leds"])), ("mini_legacy", False, 80))
        self.assertNotIn("config", out)
        full = route(server, {"full": True})
        self.assertEqual(full["config"]["model"], "mini_legacy")
        self.assertEqual(len(full["catalog"]["looks"]), len(instant.LOOKS))
        self.assertEqual(set(full["lit"]), set(launchpad.all_sources("mini_legacy")))
        self.assertIsNone(route(server, {"device": None})["device"])
        with self.assertRaises(ValueError):
            route(server, {"press": 1})

    def test_saving_an_edited_default_map_keeps_it(self):
        store = Store()
        cfg = store._pads.config()
        cfg["pads"] = cfg["pads"][:1]
        store.set_launchpad(cfg)
        self.assertTrue(store._pads.status()["custom"])
        store._pads.report("mini_legacy")
        self.assertEqual(store._pads.config()["model"], "mini_mk3")


if __name__ == "__main__":
    unittest.main()
