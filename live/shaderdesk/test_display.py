import subprocess, sys, unittest
from pathlib import Path

from show import Store


class DisplayStateTests(unittest.TestCase):
    def test_default_is_screen_without_reason(self):
        state = Store().state()
        self.assertEqual((state["display"], state["displayReason"]), ("screen", None))

    def test_no_screen_with_reason_is_cleaned_and_limited(self):
        store = Store()
        store.set_display("none", "  No projector\n detected.  ")
        state = store.state()
        self.assertEqual((state["display"], state["displayReason"]), ("none", "No projector detected."))
        store.set_display("none", "x" * 500)
        self.assertEqual(len(store.state()["displayReason"]), 200)
        store.set_display("none")
        self.assertIsNone(store.state()["displayReason"])

    def test_invalid_kind_is_rejected(self):
        with self.assertRaises(ValueError):
            Store().set_display("hdmi")

    def test_reason_flag_requires_mesa(self):
        desk = Path(__file__).with_name("desk.py")
        run = subprocess.run([sys.executable, str(desk), "--no-screen-reason", "x", "--headless"],
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 2)
        self.assertIn("--no-screen-reason requires --mesa", run.stderr)


if __name__ == "__main__":
    unittest.main()
