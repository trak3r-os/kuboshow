import re
import unittest
from pathlib import Path

HERE = Path(__file__).parent


class LaunchpadUiWiringTest(unittest.TestCase):
    def test_desk_html_loads_launchpad_scripts_in_order(self):
        html = (HERE / "desk.html").read_text()
        scripts = re.findall(r'<script[^>]+src="([^"]+)"', html)
        names = [s.split("/")[-1].split("?")[0] for s in scripts]
        self.assertIn("launchpad_logic.js", names)
        self.assertIn("panel_launchpad.js", names)
        self.assertLess(names.index("launchpad_logic.js"), names.index("panel_launchpad.js"))
        self.assertLess(names.index("core.js"), names.index("panel_launchpad.js"))

    def test_ui_files_exist_and_icon_defined(self):
        for name in ("launchpad_logic.js", "panel_launchpad.js", "test/launchpad_logic.test.js"):
            self.assertTrue((HERE / "ui" / name).is_file(), name)
        self.assertIn('id="launchpad"', (HERE / "ui" / "icons.svg").read_text())


if __name__ == "__main__":
    unittest.main()
