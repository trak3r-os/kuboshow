"""Management of the auxiliary hub.py process for the VJ desk (Raspberry Pi).

Only standard library. Python 3.10+.
"""

from __future__ import annotations

import collections
import copy
import glob
import json
import os
import re
import signal
import subprocess
import sys
import threading
from typing import Any, Callable, Iterable, Optional

import launchpad

DEFAULT: dict[str, Any] = {
    "simulate": False,
    "midi": {"enabled": False, "port": "", "out": ""},      # out: "" find a Launchpad, "off", or a port
    "audio": {"enabled": False, "device": "default"},
    "osc": {"enabled": False, "port": 9000},
    "gpio": {"enabled": False, "pins": []},
    "joystick": {"enabled": False, "path": ""},
    "artnet": {"enabled": False, "universe": 0},
    "sacn": {"enabled": False, "universe": 1},
    "adc": {"enabled": False, "bus": 1, "addr": 72},
}

# First boot (no saved hub.json): everything that can run unattended is on, so the Pi
# comes up listening without a keyboard. Hub threads retry quietly when hardware is absent.
FIRST_RUN: dict[str, Any] = {
    "midi": {"enabled": True, "port": "", "out": ""},
    "audio": {"enabled": True, "device": "auto"},
    "osc": {"enabled": True, "port": 9000},
    "joystick": {"enabled": True, "path": ""},
}

_RE_MIDI_PORT = re.compile(r"^[A-Za-z0-9_ .:\-]{1,40}$")
_RE_MIDI_OUT = re.compile(r"^[A-Za-z0-9_ .:,\-]{1,40}$")  # amidi ports look like hw:1,0,0
_RE_JS_PATH = re.compile(r"^/dev/input/js[0-9]{1,2}$")
_RE_AUDIO_DEV = re.compile(r"^[A-Za-z0-9_:,=.\-]{1,40}$")


def _deep_default() -> dict[str, Any]:
    return copy.deepcopy(DEFAULT)


def _bool_strict(value: Any, nombre: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{nombre} must be a boolean (True/False).")
    return value


def validate(cfg: Any) -> dict[str, Any]:
    """Returns a complete normalized configuration. Does not mutate the input."""
    if not isinstance(cfg, dict):
        raise ValueError("The configuration must be a dictionary.")

    out = _deep_default()

    # simulate
    if "simulate" in cfg:
        out["simulate"] = _bool_strict(cfg["simulate"], "simulate")

    # midi
    if "midi" in cfg:
        midi = cfg["midi"]
        if not isinstance(midi, dict):
            raise ValueError("midi must be a dictionary.")
        if "enabled" in midi:
            out["midi"]["enabled"] = _bool_strict(midi["enabled"], "midi.enabled")
        if "port" in midi:
            port = midi["port"]
            if not isinstance(port, str):
                raise ValueError("midi.port must be a string.")
            if port != "":
                if port.startswith("-"):
                    raise ValueError("midi.port cannot start with '-'.")
                if not _RE_MIDI_PORT.match(port):
                    raise ValueError(
                        "midi.port must match ^[A-Za-z0-9_ .:\\-]{1,40}$."
                    )
            out["midi"]["port"] = port
        if "out" in midi:
            out_port = midi["out"]
            if not isinstance(out_port, str):
                raise ValueError("midi.out must be a string.")
            if out_port != "":
                if out_port.startswith("-"):
                    raise ValueError("midi.out cannot start with '-'.")
                if not _RE_MIDI_OUT.match(out_port):
                    raise ValueError("midi.out must comply with ^[A-Za-z0-9_ .:,\\-]{1,40}$.")
            out["midi"]["out"] = out_port

    # audio
    if "audio" in cfg:
        audio = cfg["audio"]
        if not isinstance(audio, dict):
            raise ValueError("audio must be a dictionary.")
        if "enabled" in audio:
            out["audio"]["enabled"] = _bool_strict(audio["enabled"], "audio.enabled")
        if "device" in audio:
            dev = audio["device"]
            if not isinstance(dev, str):
                raise ValueError("audio.device must be a string.")
            if dev.startswith("-"):
                raise ValueError("audio.device cannot start with '-'.")
            if not _RE_AUDIO_DEV.match(dev):
                raise ValueError(
                    r"audio.device must match ^[A-Za-z0-9_:,=.\-]{1,40}$."
                )
            out["audio"]["device"] = dev

    # osc
    if "osc" in cfg:
        osc = cfg["osc"]
        if not isinstance(osc, dict):
            raise ValueError("osc must be a dictionary.")
        if "enabled" in osc:
            out["osc"]["enabled"] = _bool_strict(osc["enabled"], "osc.enabled")
        if "port" in osc:
            port = osc["port"]
            if isinstance(port, bool) or not isinstance(port, int):
                raise ValueError("osc.port must be an integer (not a boolean).")
            if port < 1024 or port > 65535:
                raise ValueError("osc.port must be between 1024 and 65535.")
            out["osc"]["port"] = port

    # gpio
    if "gpio" in cfg:
        gpio = cfg["gpio"]
        if not isinstance(gpio, dict):
            raise ValueError("gpio must be a dictionary.")
        if "enabled" in gpio:
            out["gpio"]["enabled"] = _bool_strict(gpio["enabled"], "gpio.enabled")
        if "pins" in gpio:
            pins = gpio["pins"]
            if isinstance(pins, str):
                try:
                    pins = [int(p.strip()) for p in pins.split(",") if p.strip()]
                except ValueError:
                    raise ValueError("gpio.pins must be a list of integers or a string '17, 27'.")
            if not isinstance(pins, list):
                raise ValueError("gpio.pins must be a list.")
            norm: list[int] = []
            for p in pins:
                if isinstance(p, bool) or not isinstance(p, int):
                    raise ValueError("gpio.pins must contain integers (not booleans).")
                if p < 2 or p > 27:
                    raise ValueError("Each GPIO pin must be between 2 and 27.")
                norm.append(p)
            if len(norm) > 16:
                raise ValueError("gpio.pins supports a maximum of 16 pins.")
            if len(set(norm)) != len(norm):
                raise ValueError("gpio.pins cannot contain duplicate pins.")
            out["gpio"]["pins"] = sorted(norm)

    # joystick / artnet / sacn / adc
    if "joystick" in cfg:
        js = cfg["joystick"]
        if not isinstance(js, dict):
            raise ValueError("joystick must be a dictionary.")
        if "enabled" in js:
            out["joystick"]["enabled"] = _bool_strict(js["enabled"], "joystick.enabled")
        if "path" in js:
            path = js["path"]
            if not isinstance(path, str):
                raise ValueError("joystick.path must be a string.")
            if path != "" and not _RE_JS_PATH.match(path):
                raise ValueError("joystick.path must be empty (auto) or /dev/input/jsN.")
            out["joystick"]["path"] = path

    for key, lo, hi in (("artnet", 0, 32767), ("sacn", 1, 63999)):
        if key in cfg:
            sec = cfg[key]
            if not isinstance(sec, dict):
                raise ValueError(f"{key} must be a dictionary.")
            if "enabled" in sec:
                out[key]["enabled"] = _bool_strict(sec["enabled"], f"{key}.enabled")
            if "universe" in sec:
                uni = sec["universe"]
                if isinstance(uni, bool) or not isinstance(uni, int):
                    raise ValueError(f"{key}.universe must be an integer.")
                if uni < lo or uni > hi:
                    raise ValueError(f"{key}.universe must be between {lo} and {hi}.")
                out[key]["universe"] = uni

    if "adc" in cfg:
        adc = cfg["adc"]
        if not isinstance(adc, dict):
            raise ValueError("adc must be a dictionary.")
        if "enabled" in adc:
            out["adc"]["enabled"] = _bool_strict(adc["enabled"], "adc.enabled")
        for k, lo, hi in (("bus", 0, 9), ("addr", 0x48, 0x4B)):
            if k in adc:
                v = adc[k]
                if isinstance(v, bool) or not isinstance(v, int):
                    raise ValueError(f"adc.{k} must be an integer.")
                if v < lo or v > hi:
                    raise ValueError(f"adc.{k} must be between {lo} and {hi}.")
                out["adc"][k] = v

    return out


def build_cmd(
    cfg: dict[str, Any],
    hub_path: str,
    url: str,
    python: Optional[str] = None,
) -> Optional[list[str]]:
    """Builds the argument list to launch hub.py. None if there are no flags."""
    py = python if python is not None else sys.executable
    cmd: list[str] = [py, hub_path, "--url", url]
    any_flag = False

    midi = cfg.get("midi", {})
    if midi.get("enabled"):
        cmd.append("--midi")
        port = midi.get("port", "")
        if port:
            cmd.append(port)
        any_flag = True

    out = midi.get("out")
    if out and (out != "off" or midi.get("enabled")):     # "" needs no flag: --midi alone finds a Launchpad
        cmd += ["--midi-out", out]
        any_flag = True

    audio = cfg.get("audio", {})
    if audio.get("enabled"):
        cmd.append("--audio")
        cmd.append(audio.get("device", "default"))
        any_flag = True

    osc = cfg.get("osc", {})
    if osc.get("enabled"):
        cmd.append("--osc")
        cmd.append(str(osc.get("port", 9000)))
        any_flag = True

    gpio = cfg.get("gpio", {})
    if gpio.get("enabled") and gpio.get("pins"):
        cmd.append("--gpio")
        cmd.append(",".join(str(p) for p in gpio["pins"]))
        any_flag = True

    js = cfg.get("joystick", {})
    if js.get("enabled"):
        cmd.append("--joystick")
        if js.get("path"):
            cmd.append(js["path"])
        any_flag = True

    artnet = cfg.get("artnet", {})
    if artnet.get("enabled"):
        cmd += ["--artnet", str(artnet.get("universe", 0))]
        any_flag = True

    sacn = cfg.get("sacn", {})
    if sacn.get("enabled"):
        cmd += ["--sacn", str(sacn.get("universe", 1))]
        any_flag = True

    adc = cfg.get("adc", {})
    if adc.get("enabled"):
        cmd += ["--adc", "%d:0x%02x" % (adc.get("bus", 1), adc.get("addr", 0x48))]
        any_flag = True

    if cfg.get("simulate"):
        cmd.append("--simulate")
        any_flag = True

    return cmd if any_flag else None


def parse_aseqdump_list(text: str) -> list[dict[str, str]]:
    """Parses the output of `aseqdump -l`."""
    result: list[dict[str, str]] = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("Port") or line.startswith("Client"):
            continue
        parts = re.split(r"\s{2,}", line)
        if len(parts) < 3:
            continue
        port, client, port_name = parts[0], parts[1], parts[2]
        if client == "System" or client == "Midi Through":
            continue
        result.append({"port": port, "name": f"{client} · {port_name}"})
    return result


def parse_amidi_list(text: str) -> list[dict[str, str]]:
    """Parse `amidi -l` (rows like `IO  hw:1,0,0  Launchpad Mini MIDI 1`); only ports that can receive."""
    result: list[dict[str, str]] = []
    for line in text.splitlines():
        parts = re.split(r"\s{2,}", line.strip())
        if len(parts) >= 3 and parts[0] in ("IO", "O") and parts[1].startswith("hw:"):
            result.append({"port": parts[1], "name": parts[2]})
    return result


def parse_arecord_list(text: str) -> list[dict[str, str]]:
    """Parses the output of `arecord -l`."""
    result: list[dict[str, str]] = []
    for line in text.splitlines():
        m = re.match(
            r"card\s+(\d+):\s+([^\[]*)\[([^\]]+)\],\s+device\s+(\d+):\s+([^\[]*)\[([^\]]+)\]",
            line.strip(),
        )
        if not m:
            continue
        card = int(m.group(1))
        card_name = m.group(3).strip()
        dev = int(m.group(4))
        dev_name = m.group(6).strip()
        name = card_name
        if dev_name and dev_name != card_name:
            name += " – " + dev_name
        result.append({"device": f"plughw:{card},{dev}", "name": name})
    return result


def detect(run: Optional[Callable[..., Any]] = None) -> dict[str, Any]:
    """Detects available MIDI and audio devices."""
    runner = run if run is not None else subprocess.run
    missing: list[str] = []

    midi_list: list[dict[str, str]] = []
    try:
        proc = runner(["aseqdump", "-l"], capture_output=True, text=True, timeout=5)
        if proc.returncode == 0:
            midi_list = parse_aseqdump_list(proc.stdout or "")
    except FileNotFoundError:
        missing.append("aseqdump")
    except subprocess.TimeoutExpired:
        pass
    except Exception:
        pass

    midi_out_list: list[dict[str, str]] = []
    try:
        proc = runner(["amidi", "-l"], capture_output=True, text=True, timeout=5)
        if proc.returncode == 0:
            midi_out_list = parse_amidi_list(proc.stdout or "")
    except FileNotFoundError:
        missing.append("amidi")
    except Exception:
        pass

    audio_list: list[dict[str, str]] = [{"device": "default", "name": "By default (ALSA)"}]
    try:
        proc = runner(["arecord", "-l"], capture_output=True, text=True, timeout=5)
        if proc.returncode == 0:
            audio_list.extend(parse_arecord_list(proc.stdout or ""))
    except FileNotFoundError:
        missing.append("arecord")
    except subprocess.TimeoutExpired:
        pass
    except Exception:
        pass

    joysticks: list[dict[str, str]] = []
    try:
        for dev in sorted(glob.glob("/dev/input/js[0-9]*")):
            name = ""
            try:
                with open("/sys/class/input/%s/device/name" % os.path.basename(dev), "r", encoding="utf-8") as f:
                    name = f.read().strip()
            except OSError:
                pass
            joysticks.append({"path": dev, "name": name})
    except Exception:
        pass

    return {"midi": midi_list, "midiOut": midi_out_list, "audio": audio_list, "joystick": joysticks,
            "launchpad": launchpad.find_device(midi_out_list), "missing": missing}


class HubManager:
    def __init__(
        self,
        data_dir: str,
        url: str,
        hub_path: str,
        python: Optional[str] = None,
        popen: Optional[Callable[..., Any]] = None,
        operator_token: Optional[str] = None,
        pcm_socket: Optional[str] = None,
    ) -> None:
        self.data_dir = data_dir
        self.url = url
        self.hub_path = hub_path
        self.python = python
        self._operator_token = operator_token
        self._pcm_socket = pcm_socket
        self._popen = popen if popen is not None else subprocess.Popen

        os.makedirs(self.data_dir, exist_ok=True)
        self._config_path = os.path.join(self.data_dir, "hub.json")

        self._lock = threading.Lock()
        self._proc: Any = None
        self._pid: Optional[int] = None
        self._log: collections.deque[str] = collections.deque(maxlen=20)
        self._last_error: str = ""
        self._reader_thread: Optional[threading.Thread] = None

        self._config = self._load_config()

    def _load_config(self) -> dict[str, Any]:
        if not os.path.exists(self._config_path):
            cfg = validate(FIRST_RUN)
            try:  # pin the first-run choice so later default changes never alter it
                self._save_config(cfg)
            except OSError:
                pass
            return cfg
        try:
            with open(self._config_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            return validate(raw)
        except (OSError, ValueError, json.JSONDecodeError):
            return _deep_default()

    def _save_config(self, cfg: dict[str, Any]) -> None:
        tmp = self._config_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self._config_path)

    @property
    def config(self) -> dict[str, Any]:
        with self._lock:
            return copy.deepcopy(self._config)

    def _is_running(self) -> bool:
        if self._proc is None:
            return False
        try:
            return self._proc.poll() is None
        except Exception:
            return False

    def _read_stderr(self, proc: Any) -> None:
        stderr = proc.stderr
        if stderr is None:
            return
        try:
            for line in stderr:
                with self._lock:
                    self._log.append(line.rstrip("\n"))
        except (OSError, ValueError):
            pass
        finally:
            close = getattr(stderr, "close", None)
            if close is not None:
                close()

    def start(self) -> None:
        with self._lock:
            if self._is_running():
                return
            cmd = build_cmd(self._config, self.hub_path, self.url, self.python)
            if cmd is None:
                return
            if self._pcm_socket:
                cmd.extend(("--pcm-socket", self._pcm_socket))
            try:
                options = {}
                if self._operator_token:
                    options["env"] = dict(os.environ, KUBOSHOW_OPERATOR_TOKEN=self._operator_token)
                proc = self._popen(
                    cmd,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                    start_new_session=True,
                    **options,
                )
            except OSError as exc:
                self._last_error = str(exc)
                self._proc = None
                self._pid = None
                return
            self._proc = proc
            self._pid = getattr(proc, "pid", None)
            self._last_error = ""
            t = threading.Thread(target=self._read_stderr, args=(proc,), daemon=True)
            t.start()
            self._reader_thread = t

    def stop(self) -> None:
        with self._lock:
            proc = self._proc
            if proc is None:
                return
            pid = getattr(proc, "pid", None)
            if pid is not None:
                try:
                    pgid = os.getpgid(pid)
                    os.killpg(pgid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                except Exception:
                    pass
            try:
                proc.wait(timeout=5)
            except Exception:
                if pid is not None:
                    try:
                        pgid = os.getpgid(pid)
                        os.killpg(pgid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    except Exception:
                        pass
                try:
                    proc.wait(timeout=2)
                except Exception:
                    pass
            self._proc = None
            self._pid = None
            reader, self._reader_thread = self._reader_thread, None
        if reader is not None:
            reader.join(timeout=1)

    def restart(self) -> None:
        self.stop()
        self.start()

    def set_config(self, cfg: Any) -> dict[str, Any]:
        normalized = validate(cfg)
        with self._lock:
            self._config = normalized
            self._save_config(normalized)
        self.stop()
        self.start()
        return self.status()

    def status(self) -> dict[str, Any]:
        with self._lock:
            running = self._is_running()
            pid = self._pid if running else None
            enabled = build_cmd(self._config, self.hub_path, self.url, self.python) is not None
            last_error = ""
            if self._proc is not None and not running:
                try:
                    rc = self._proc.poll()
                except Exception:
                    rc = None
                if rc is not None and rc != 0 and self._log:
                    last_error = self._log[-1]
            if not last_error and self._last_error:
                last_error = self._last_error
            return {
                "config": copy.deepcopy(self._config),
                "running": running,
                "pid": pid,
                "enabled": enabled,
                "last_error": last_error,
                "log": list(self._log),
            }
