from pathlib import Path
import tempfile
import unittest

from portable_show import _collect_clip_names
from projection_zones import validate_zones
from show import Store
from video_library import ClipLibrary
from zone_timeline import active_act, validate_acts

QUAD = [[0, 0], [1, 0], [1, 1], [0, 1]]


class ZoneTimelineTest(unittest.TestCase):
    def test_sorted_half_open_acts_with_motion_fades_and_gaps(self):
        keyframes = [{"t": 0, "x": 0, "curve": "ease"}, {"t": 4, "x": 1, "rotation": 90}]
        acts = validate_acts([
            {"start": 8, "end": 10, "content": "sky"},
            {"start": 2, "end": 6, "content": "sleigh", "fadeIn": 1, "fadeOut": 1, "motion": keyframes},
        ])
        self.assertIsNone(active_act(acts, 1.9))
        self.assertEqual(active_act(acts, 2)["envelope"], 0)
        self.assertAlmostEqual(active_act(acts, 2.5)["transform"][0], .04296875)
        self.assertAlmostEqual(active_act(acts, 4)["transform"][3], 45)
        self.assertEqual(active_act(acts, 5.5)["envelope"], .5)
        self.assertIsNone(active_act(acts, 6))
        self.assertEqual(active_act(acts, 8)["content"], "sky")
        self.assertIsNone(active_act(acts, 10))

    def test_reject_overlap_bad_values_and_out_of_range_motion(self):
        for acts in (
            [{"start": 1, "end": 4}, {"start": 2, "end": 5}],
            [{"start": 2, "end": 2}],
            [{"start": .1, "end": .3, "fadeIn": .2, "fadeOut": .2}],
            [{"start": .2, "end": 1.2, "motion": [{"t": 2}]}],
            [{"motion": [{"t": 0, "scale": float("nan")}]}],
            [{"motion": [{"t": 0}, {"t": 0}]}],
            [{"content": "video", "media": "../unsafe.mp4"}],
            [{"start": 1, "end": 2, "crossfade": .25}],
            [{"start": 0, "end": 1}, {"start": 2, "end": 3, "crossfade": .25}],
            [{"start": 0, "end": 1}, {"start": 1, "end": 2, "crossfade": .75, "fadeOut": .5}],
        ):
            with self.subTest(acts=acts), self.assertRaises(ValueError):
                validate_acts(acts)

    def test_crossfade_resolves_both_clocks_and_only_suppresses_boundary_fades(self):
        acts = validate_acts([
            {"start": 0, "end": 2, "content": "solid", "fadeIn": .25, "fadeOut": .5},
            {"start": 2, "end": 4, "content": "outline", "crossfade": .5, "fadeIn": .75, "fadeOut": .5},
        ])
        self.assertEqual(active_act(acts, .125)["envelope"], .5)
        self.assertEqual(active_act(acts, 1.9)["envelope"], 1)
        cut = active_act(acts, 2)
        self.assertEqual(cut["_crossfade_mix"], 0)
        middle = active_act(acts, 2.25)
        self.assertEqual(middle["_crossfade_mix"], .5)
        self.assertEqual(middle["envelope"], 1)
        self.assertEqual(middle["local"], .25)
        self.assertEqual(middle["_previous"]["local"], 2.25)
        self.assertNotIn("_previous", active_act(acts, 2.5))
        self.assertEqual(active_act(acts, 3.75)["envelope"], .5)

    def test_crossfade_persistence_and_two_video_slots_during_dissolve(self):
        first = {"content": "video", "media": "first.mp4", "start": 0, "end": 2}
        second = {"content": "video", "media": "second.mp4", "start": 2, "end": 4, "crossfade": .5}
        zone = {"points": QUAD, "acts": [first, second]}
        extra = {"points": QUAD, "acts": [dict(second, crossfade=0)]}
        with self.assertRaisesRegex(ValueError, "at most 4 MP4 acts"):
            validate_zones([zone, extra, extra, extra])
        self.assertEqual(len(validate_zones([zone, extra, extra])), 3)

        with tempfile.TemporaryDirectory() as directory:
            media = ClipLibrary(Path(directory))
            for act in (first, second):
                (media.media / act["media"]).touch()
            store = Store(data=directory, media=media)
            store.configure({"duration": 4, "outputs": [{"zones": [zone]}]})
            store.project({"action": "save", "name": "dissolve"})
            store.project({"action": "load", "name": "dissolve"})
            self.assertEqual(store.state()["show"]["outputs"][0]["zones"][0]["acts"][1]["crossfade"], .5)
            store.transport({"action": "seek", "position": 2.25})
            frame = store.snapshot()["outputs"][0]["zones"][0]["_act"]
            self.assertEqual(frame["path"], str(media.media / "second.mp4"))
            self.assertEqual(frame["_previous"]["path"], str(media.media / "first.mp4"))

    def test_show_transport_controls_three_independent_timelines(self):
        now = [100.0]
        store = Store(clock=lambda: now[0])
        store.demo("christmas_eve")
        store.transport({"action": "seek", "position": 14})
        store.transport({"action": "play"})
        now[0] += 1

        def active():
            return [zone.get("_act") for zone in store.snapshot()["outputs"][0]["zones"]]

        self.assertEqual([item["content"] for item in active()], ["sleigh", "bedroom", "city"])
        self.assertEqual([item["local"] for item in active()], [9, 7, 3])
        store.transport({"action": "pause"})
        now[0] += 11
        self.assertEqual([item["local"] for item in active()], [9, 7, 3])
        store.transport({"action": "seek", "position": 2})
        self.assertEqual([item["local"] for item in active()], [2, 2, 2])
        store.transport({"action": "play"})
        now[0] += 39
        self.assertEqual([item["local"] for item in active()], [5, 5, 5])
        store.update({"blackout": True})
        self.assertEqual(active(), [None, None, None])

    def test_video_capacity_releases_slots_at_act_boundaries(self):
        video = {"points": QUAD, "acts": [{"content": "video", "media": "sleigh.mp4", "start": 0, "end": 2}]}
        next_video = {"points": QUAD, "acts": [{"content": "video", "media": "sleigh.mp4", "start": 2, "end": 4}]}
        self.assertEqual(len(validate_zones([video] * 4 + [next_video])), 5)
        with self.assertRaisesRegex(ValueError, "at most 4 MP4 acts"):
            validate_zones([video] * 5)

    def test_clip_references_in_packages_and_missing_clip_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            media = ClipLibrary(Path(directory))
            store = Store(data=directory, media=media)
            store.configure({"duration": 5, "outputs": [{"zones": [{"points": QUAD, "acts": [
                {"content": "video", "media": "sleigh.mp4", "start": 0, "end": 4}
            ]}]}]})
            doc = store.state()["show"]
            self.assertEqual(_collect_clip_names(doc), ["sleigh.mp4"])
            self.assertNotIn("_act", store.snapshot()["outputs"][0]["zones"][0])
            (media.media / "sleigh.mp4").touch()
            store.transport({"action": "seek", "position": 2})
            first = store.snapshot()["outputs"][0]["zones"][0]["_act"]
            store.transport({"action": "seek", "position": 1})
            second = store.snapshot()["outputs"][0]["zones"][0]["_act"]
            self.assertNotEqual(first["seek"], second["seek"])
            self.assertEqual(second["local"], 1)
            self.assertEqual(second["path"], str(media.media / "sleigh.mp4"))
            store.project({"action": "save", "name": "clip-show"})
            store.project({"action": "load", "name": "clip-show"})
            self.assertEqual(store.state()["show"]["outputs"], doc["outputs"])


if __name__ == "__main__":
    unittest.main()
