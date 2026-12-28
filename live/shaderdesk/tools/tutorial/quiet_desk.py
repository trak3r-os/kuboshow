#!/usr/bin/env python3
"""Start desk.py for a recording: as if it had a projector, and with an example address instead of this computer's."""
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import health  # noqa: E402
import netinfo  # noqa: E402
import show  # noqa: E402

ADDRESS, NAME, PORT = "192.168.1.50", "kshow", 8090
_real, _item = netinfo.NetInfo, health._item


class ExampleNetInfo(_real):
    def __init__(self, port, **_):
        super().__init__(PORT, runner=lambda: f"2: eth0    inet {ADDRESS}/24 scope global eth0\n",
                         hostname=lambda: NAME, mdns=lambda: True)


netinfo.NetInfo = ExampleNetInfo
# The recorder draws without a graphics card: its frame rate is shown as it is, but it is not a warning about the show.
health._item = lambda ident, level, *rest: _item(ident, "ok" if ident == "fps" else level, *rest)
show.Store.set_display = lambda self, kind, reason=None: None
sys.argv[0] = str(ROOT / "desk.py")
runpy.run_path(sys.argv[0], run_name="__main__")
