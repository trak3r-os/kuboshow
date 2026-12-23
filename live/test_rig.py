import json, tempfile, unittest
from pathlib import Path

import rig
from rig import Rig, Child, Tail


class FakeProc:
    _pid = 1000
    def __init__(self):
        FakeProc._pid += 1
        self.pid = FakeProc._pid
        self.code = None
    def poll(self):
        return self.code
    def die(self, code=1):
        self.code = code


class Clock:
    def __init__(self): self.t = 100.0
    def __call__(self): return self.t
    def advance(self, dt): self.t += dt


class Harness:
    """A Rig with fake processes, fake sysfs, fake desk /api/state and a fake clock."""
    def __init__(self, screen="disconnected", headless=False, state=None, saved=()):
        self.clock = Clock()
        self.screen = screen
        self.state = state
        self.saved = set(saved)
        self.cmds, self.children = [], []
        self.stopped = []
        self.up = True          # whether the desk answers on HTTP
        self.port_busy = False
        self.fail_spawn = False
        self.rig = Rig(build_cmd=lambda kind, screen, reason, project: [kind, "screen" if screen else "mesa", reason, project],
                       spawn=self._spawn, stop=self._stop, reap=lambda proc: None,
                       ready=lambda url: self.up, detect=lambda: self.screen,
                       desk_state=lambda: self.state, project_exists=lambda n: n in self.saved,
                       port_ok=lambda kind: not self.port_busy, clock=self.clock, headless=headless)

    def _spawn(self, cmd):
        if self.fail_spawn:
            raise OSError("no such file")
        self.cmds.append(cmd)
        child = Child(FakeProc(), Tail())
        self.children.append(child)
        return child

    def _stop(self, proc):
        self.stopped.append(proc.pid)
        proc.die(-15)

    @property
    def child(self): return self.children[-1]

    def tick(self, dt=2.0, n=1):
        for _ in range(n):
            self.clock.advance(dt)
            self.rig.tick()


class DetectionTests(unittest.TestCase):
    def sysfs(self, **connectors):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        for name, status in connectors.items():
            d = Path(tmp.name) / name.replace("_", "-"); d.mkdir()
            (d / "status").write_text(status + "\n")
        return tmp.name

    def test_connected_if_any_hdmi_connected(self):
        d = self.sysfs(**{"card0_HDMI_A_1": "disconnected", "card0_HDMI_A_2": "connected"})
        self.assertEqual(rig.screen_state(d), "connected")

    def test_disconnected_when_all_hdmi_disconnected(self):
        d = self.sysfs(**{"card0_HDMI_A_1": "disconnected", "card0_HDMI_A_2": "disconnected"})
        self.assertEqual(rig.screen_state(d), "disconnected")

    def test_other_connectors_and_missing_dir_are_unknown(self):
        self.assertEqual(rig.screen_state(self.sysfs(**{"card1_DP_1": "connected", "card0_Composite_1": "unknown"})), "unknown")
        self.assertEqual(rig.screen_state("/nonexistent/drm"), "unknown")

    def test_summarize_uses_last_line(self):
        text = "Traceback (most recent call last):\n  File x\n\nRuntimeError: shaderbang init failed: could not open DRM/KMS\n"
        self.assertEqual(rig.summarize(text), "RuntimeError: shaderbang init failed: could not open DRM/KMS")
        self.assertEqual(rig.summarize(""), "")
        self.assertLessEqual(len(rig.summarize("x" * 1000)), 240)

    def test_tail_keeps_only_the_last_lines(self):
        tail = Tail(3)
        for i in range(10): tail.add("line %d\n" % i)
        self.assertEqual(tail.lines(), ["line 7", "line 8", "line 9"])


class BootTests(unittest.TestCase):
    def test_boot_without_projector_starts_no_screen_desk_with_reason(self):
        h = Harness(screen="disconnected")
        h.rig.request("shader")
        self.assertEqual(h.cmds, [["shader", "mesa", rig.R_NO_SCREEN, None]])
        h.tick(0.5)
        st = h.rig.status()
        self.assertEqual((st["active"], st["alive"], st["phase"], st["display"]), ("shader", True, "running", "none"))
        self.assertEqual(st["reason"], rig.R_NO_SCREEN)
        self.assertFalse(st["screenDetected"])
        self.assertFalse(st["retrying"])

    def test_boot_with_projector_starts_on_screen(self):
        h = Harness(screen="connected")
        h.rig.request("shader")
        self.assertEqual(h.cmds[0][1], "screen")
        h.tick(0.5)
        self.assertEqual(h.rig.phase, "starting")    # the projector output needs a few seconds to prove itself
        h.tick(4)
        st = h.rig.status()
        self.assertEqual((st["display"], st["reason"], st["screenDetected"]), ("screen", None, True))

    def test_unknown_detection_tries_the_screen_first(self):
        h = Harness(screen="unknown")
        h.rig.request("shader")
        self.assertEqual(h.cmds[0][1], "screen")

    def test_drm_failure_falls_back_to_no_screen_at_once(self):
        h = Harness(screen="unknown")
        h.rig.request("shader")
        h.child.tail.add("RuntimeError: shaderbang init failed: could not open DRM/KMS output")
        h.child.proc.die(1)
        h.tick(0.5)
        self.assertEqual(h.cmds[1], ["shader", "mesa", rig.R_DRM, None])
        st = h.rig.status()
        self.assertEqual((st["phase"], st["display"], st["reason"]), ("starting", "none", rig.R_DRM))
        self.assertIn("could not open DRM", st["lastError"])
        h.tick(0.5)
        self.assertEqual(h.rig.status()["phase"], "running")

    def test_early_exit_on_screen_without_drm_text_also_falls_back(self):
        h = Harness(screen="connected")
        h.rig.request("shader")
        h.child.proc.die(1)
        h.tick(1.0)
        self.assertEqual(h.cmds[1][1], "mesa")
        self.assertEqual(h.rig.reason, rig.R_EARLY)

    def test_headless_never_starts_mesa(self):
        h = Harness(screen="disconnected", headless=True)
        h.rig.request("shader")
        h.child.proc.die(1)   # the real build_cmd emits --headless and never --mesa: see CommandTests
        h.tick(1.0)
        self.assertEqual(h.rig.phase, "waiting")     # plain restart with backoff, no fallback to another mode
        self.assertEqual(len(h.cmds), 1)
        self.assertEqual(h.rig.status()["reason"], None)
        self.assertEqual(h.rig.status()["display"], "none")


class SwitchTests(unittest.TestCase):
    def running_without_screen(self, state=None, saved=()):
        h = Harness(screen="disconnected", state=state, saved=saved)
        h.rig.request("shader")
        h.tick(0.5)
        self.assertEqual(h.rig.phase, "running")
        return h

    def test_projector_switched_on_later_moves_unedited_desk(self):
        h = self.running_without_screen(state={"history": {"undo": False}, "show": {"name": "Untitled"}})
        h.screen = "connected"
        h.tick()                       # first sighting: debounce
        self.assertEqual(len(h.cmds), 1)
        self.assertTrue(h.rig.status()["needsRestart"])
        h.tick()
        self.assertEqual(h.cmds[1], ["shader", "screen", None, None])
        self.assertEqual(h.stopped, [h.children[0].proc.pid])
        st = h.rig.status()
        self.assertEqual((st["display"], st["phase"]), ("screen", "starting"))

    def test_saved_show_is_reloaded_on_switch(self):
        h = self.running_without_screen(state={"history": {"undo": False}, "show": {"name": "Friday"}}, saved={"Friday"})
        h.screen = "connected"
        h.tick(n=2)
        self.assertEqual(h.cmds[1][3], "Friday")

    def test_edited_desk_is_not_restarted_automatically(self):
        h = self.running_without_screen(state={"history": {"undo": True}, "show": {"name": "Untitled"}})
        h.screen = "connected"
        h.tick(n=5)
        self.assertEqual(len(h.cmds), 1)
        st = h.rig.status()
        self.assertTrue(st["needsRestart"])
        self.assertEqual(st["switchBlocked"], "unsaved")
        self.assertIn("not saved", rig.describe(st)[0])

    def test_edits_kept_by_the_autosave_do_not_block_the_switch(self):
        state = {"history": {"undo": True}, "show": {"name": "Untitled"}, "recovery": {"error": None}}
        h = self.running_without_screen(state=state)
        h.screen = "connected"
        h.tick(n=2)
        self.assertEqual(h.cmds[1][1], "screen")

    def test_a_failing_autosave_still_blocks_the_switch(self):
        state = {"history": {"undo": True}, "show": {"name": "Untitled"}, "recovery": {"error": "No space left on device"}}
        h = self.running_without_screen(state=state)
        h.screen = "connected"
        h.tick(n=5)
        self.assertEqual(len(h.cmds), 1)
        self.assertEqual(h.rig.status()["switchBlocked"], "unsaved")

    def test_unreadable_desk_state_does_not_switch(self):
        h = self.running_without_screen(state=None)
        h.screen = "connected"
        h.tick(n=3)
        self.assertEqual(len(h.cmds), 1)
        self.assertEqual(h.rig.status()["switchBlocked"], "unknown")

    def test_operator_button_forces_screen_even_if_not_detected(self):
        h = self.running_without_screen(state={"history": {"undo": True}, "show": {"name": "Untitled"}})
        h.rig.request("shader", force_screen=True)
        self.assertEqual(h.cmds[1][1], "screen")

    def test_failed_switch_falls_back_and_waits_before_trying_again(self):
        h = self.running_without_screen(state={"history": {"undo": False}, "show": {"name": "Friday"}}, saved={"Friday"})
        h.screen = "connected"
        h.tick(n=2)
        h.child.tail.add("RuntimeError: shaderbang init failed: could not open DRM/KMS output")
        h.child.proc.die(1)
        h.tick(0.5)
        self.assertEqual(h.cmds[2][:2], ["shader", "mesa"])
        self.assertEqual(h.cmds[2][3], "Friday")     # the saved show comes back
        h.tick(0.5)
        h.tick(20, n=2)                              # still inside the 60 s cooldown: no new attempt
        self.assertEqual(len(h.cmds), 3)
        h.tick(30)
        h.tick(2)
        self.assertEqual(h.cmds[3][1], "screen")

    def test_no_switch_when_screen_already_in_use(self):
        h = Harness(screen="connected", state={"history": {"undo": False}, "show": {}})
        h.rig.request("shader"); h.tick(0.5); h.tick(n=5)
        self.assertEqual(len(h.cmds), 1)

    def test_unplugged_projector_while_running_is_reported_not_restarted(self):
        h = Harness(screen="connected")
        h.rig.request("shader"); h.tick(0.5)
        h.screen = "disconnected"
        h.tick(n=3)
        st = h.rig.status()
        self.assertEqual((st["display"], st["screenDetected"], st["alive"]), ("screen", False, True))
        self.assertEqual(len(h.cmds), 1)
        self.assertIn("looks disconnected", rig.describe(st)[1])


class CrashTests(unittest.TestCase):
    def test_crash_mid_show_restarts_with_backoff_and_reaps(self):
        h = Harness(screen="connected")
        h.rig.request("shader"); h.tick(0.5)
        h.clock.advance(300)
        h.child.proc.die(-11)
        h.tick(0.1)
        st = h.rig.status()
        self.assertEqual((st["phase"], st["alive"], st["retrying"]), ("waiting", False, True))
        self.assertIsNone(h.rig.child)               # dropped: poll() already reaped it, nothing stays defunct
        h.tick(0.1)
        self.assertEqual(len(h.cmds), 1)             # a 1 s pause first (the port must be released)
        h.tick(1)
        self.assertEqual(len(h.cmds), 2)
        self.assertEqual(h.cmds[1][1], "screen")

    def test_crash_loop_is_throttled(self):
        h = Harness(screen="disconnected")
        h.rig.request("shader")
        starts = []
        for _ in range(240):                         # two minutes of 0.5 s ticks, desk dies at once every time
            h.tick(0.5)
            if h.rig.child is not None and h.rig.child.proc.poll() is None and h.rig.phase == "starting":
                pass
            if h.children and h.children[-1].proc.poll() is None and h.rig.phase in ("starting", "running"):
                h.children[-1].proc.die(1)
        # exponential delays 2,4,8,16,30,30...: far fewer than one start per second
        self.assertLessEqual(len(h.cmds), 9)
        self.assertGreaterEqual(len(h.cmds), 4)
        self.assertTrue(h.rig.status()["retrying"] or h.rig.phase == "starting")

    def test_backoff_resets_after_a_stable_run(self):
        h = Harness(screen="disconnected")
        h.rig.request("shader")
        for _ in range(3):
            h.children[-1].proc.die(1); h.tick(0.1); h.tick(40)
        self.assertGreater(h.rig.failures, 0)
        h.tick(0.5)
        self.assertEqual(h.rig.phase, "running")
        h.tick(40)
        self.assertEqual(h.rig.failures, 0)

    def test_crash_reloads_last_known_saved_show(self):
        h = Harness(screen="disconnected", state={"history": {"undo": True}, "show": {"name": "Friday"}}, saved={"Friday"})
        h.rig.request("shader"); h.tick(0.5)
        h.tick(31)                                   # the periodic look at the desk remembers the show
        h.child.proc.die(1)
        h.tick(0.1); h.tick(5)
        self.assertEqual(h.cmds[-1][3], "Friday")

    def test_project_that_prevents_start_is_dropped(self):
        h = Harness(screen="disconnected", state={"history": {"undo": False}, "show": {"name": "Bad"}}, saved={"Bad"})
        h.rig.request("shader")
        h.rig.last_project = "Bad"
        h.rig.child.project = "Bad"
        h.child.proc.die(2)
        h.tick(0.1)
        self.assertIsNone(h.rig.last_project)

    def test_slow_desk_is_killed_and_restarted(self):
        h = Harness(screen="disconnected")
        h.up = False
        h.rig.request("shader")
        h.tick(10, n=3)
        self.assertEqual(h.stopped, [h.children[0].proc.pid])
        self.assertIn("did not answer", h.rig.status()["lastError"])
        h.tick(5, n=2)
        self.assertEqual(len(h.cmds), 2)

    def test_port_in_use_is_reported_and_retried(self):
        h = Harness(screen="disconnected")
        h.port_busy = True
        h.rig.request("shader")
        st = h.rig.status()
        self.assertEqual((st["phase"], st["retrying"], st["alive"]), ("waiting", True, False))
        self.assertIn("8090", st["lastError"])
        h.port_busy = False
        h.tick(5)
        self.assertEqual(h.rig.phase, "starting")

    def test_spawn_error_is_reported(self):
        h = Harness(screen="disconnected")
        h.fail_spawn = True
        h.rig.request("shader")
        self.assertIn("Could not start", h.rig.status()["lastError"])
        self.assertTrue(h.rig.status()["retrying"])

    def test_close_stops_and_never_restarts(self):
        h = Harness(screen="disconnected")
        h.rig.request("shader"); h.tick(0.5)
        h.rig.close()
        h.tick(10, n=3)
        self.assertEqual(len(h.cmds), 1)
        self.assertFalse(h.rig.status()["alive"])


class StatusTests(unittest.TestCase):
    def test_status_before_anything_started(self):
        st = Harness().rig.status()
        self.assertEqual((st["active"], st["alive"], st["pid"], st["display"], st["retrying"]),
                         (None, False, None, "none", False))
        for key in ("screenDetected", "reason", "lastError", "phase", "headless", "needsRestart"):
            self.assertIn(key, st)
        json.dumps(st)

    def test_video_kind_keeps_old_fields(self):
        h = Harness()
        h.rig.request("video"); h.tick(5)
        st = h.rig.status()
        self.assertEqual((st["active"], st["alive"], st["phase"]), ("video", True, "running"))
        self.assertEqual(h.cmds, [["video", "screen", None, None]])

    def test_describe_covers_each_situation(self):
        h = Harness(screen="disconnected")
        h.rig.request("shader")
        self.assertIn("starting", rig.describe(h.rig.status())[0])
        h.tick(0.5)
        head, detail, kind = rig.describe(h.rig.status())
        self.assertEqual(head, "The desk is running without a projector.")
        self.assertIn("will move to it by itself", detail)
        h.rig.child.proc.die(1); h.tick(0.1)
        self.assertIn("restarted", rig.describe(h.rig.status())[0])

    def test_page_is_plain_html_with_the_right_buttons(self):
        h = Harness(screen="disconnected")
        h.rig.request("shader"); h.tick(0.5)
        page = rig.html("pi.local", 8079, h.rig.status())
        self.assertIn("Start it on the projector now", page)
        self.assertIn("Open the desk", page)
        self.assertIn("http://pi.local:8090/", page)
        self.assertIn("OperatorAccess.guard()", page)
        self.assertIn("without a projector", page)
        stopped = rig.html("pi.local", 8079, Harness().rig.status(), notice="<b>x</b>")
        self.assertNotIn("Open the desk", stopped)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", stopped)


class CommandTests(unittest.TestCase):
    class A:
        headless = False; dual_drm = False; shader_python = "py"; data = "/d"; mode = "800x600"
        midi = None; audio = None; osc = None; gpio = None; simulate = False; recording_dir = None

    class NoAuth:
        enabled = False

    def cmd(self, screen, reason=None, project=None, **flags):
        args = self.A()
        for k, v in flags.items(): setattr(args, k, v)
        return rig.make_build_cmd(args, "0.0.0.0", self.NoAuth())("shader", screen, reason, project)

    def test_screen_mode(self):
        c = self.cmd(True)
        self.assertNotIn("--mesa", c); self.assertNotIn("--headless", c)
        self.assertIn("--no-auth", c)
        self.assertEqual(c[c.index("--mode") + 1], "800x600")

    def test_no_screen_mode_passes_reason_and_project(self):
        c = self.cmd(False, "No projector detected.", "Friday")
        self.assertIn("--mesa", c)
        self.assertEqual(c[c.index("--no-screen-reason") + 1], "No projector detected.")
        self.assertEqual(c[c.index("--project") + 1], "Friday")
        self.assertIn("--resume", c)        # the autosaved session of that show is newer than its project file

    def test_headless_wins_over_mesa(self):
        c = self.cmd(False, "x", headless=True)
        self.assertIn("--headless", c); self.assertNotIn("--mesa", c); self.assertNotIn("--no-screen-reason", c)

    def test_dual_drm_only_with_a_screen(self):
        self.assertIn("--dual-drm", self.cmd(True, dual_drm=True))
        self.assertNotIn("--dual-drm", self.cmd(False, "x", dual_drm=True))

    def test_hub_flags_and_token_are_kept(self):
        class Tok: enabled = True; path = Path("/t/token")
        args = self.A(); args.midi = ""; args.audio = "hw:1"; args.osc = 9000; args.gpio = "4,5"; args.simulate = True
        c = rig.make_build_cmd(args, "0.0.0.0", Tok())("shader", True, None, None)
        for token in ("--midi", "--audio", "hw:1", "--osc", "9000", "--gpio", "4,5", "--simulate", "--token-file"):
            self.assertIn(token, c)
        self.assertNotIn("--no-auth", c)


if __name__ == "__main__":
    unittest.main()
