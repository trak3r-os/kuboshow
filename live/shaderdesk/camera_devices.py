"""Cameras plugged into the desk: which ones there are, what they are and which picture to ask them for.

Webcams and HDMI capture sticks are the same thing for Linux, a USB video device (V4L2). This module lists them from
sysfs, asks each one for its modes and freezes its automatic light, all with ioctls: no tools to install. Nothing here
opens a device while it is sending pictures, except to change a control.
"""
import fcntl
import os
import re
import struct

SYSFS = "/sys/class/video4linux"
# Nodes of the Raspberry Pi that are not cameras: codecs, image processor and the raw CSI receiver.
_NOT_A_CAMERA = ("bcm2835", "bcm2711", "rpi-", "unicam", "pispbe", "rp1-cfe")
# Chips of the HDMI capture sticks, for those whose name does not say it ("USB Video").
_HDMI_VENDORS = ("534d", "345f", "0fd9", "07ca", "32ed")       # MacroSilicon (2), Elgato, AVerMedia, Magewell-like
_HDMI_NAME = re.compile(r"hdmi|capture|cam ?link|grabber", re.I)

MJPEG, YUYV = b"MJPG", b"YUYV"
FFMPEG_FORMAT = {MJPEG: "mjpeg", YUYV: "yuyv422"}

_ENUM_FMT = 0xC0405602                      # _IOWR('V', 2, 64)
_G_CTRL, _S_CTRL = 0xC008561B, 0xC008561C   # _IOWR('V', 27 and 28, 8)
_QUERYCTRL = 0xC0445624                     # _IOWR('V', 36, 68)
_ENUM_FRAMESIZES = 0xC02C564A               # _IOWR('V', 74, 44)
_ENUM_FRAMEINTERVALS = 0xC034564B           # _IOWR('V', 75, 52)
_VIDEO_CAPTURE = 1
_DISCRETE = 1

_AUTO_WHITE, _WHITE = 0x0098090C, 0x0098091A
_AUTO_EXPOSURE, _EXPOSURE = 0x009A0901, 0x009A0902
_AUTO_FOCUS = 0x009A090C
_EXPOSURE_MANUAL = 1


def _read(*path):
    try:
        with open(os.path.join(*path)) as file:
            return file.read().strip()
    except OSError:
        return ""


def _usb(node_dir):
    """The sysfs directory of the USB device a video node belongs to, or None."""
    here = os.path.realpath(os.path.join(node_dir, "device"))
    for _ in range(4):
        if os.path.isfile(os.path.join(here, "idVendor")):
            return here
        here = os.path.dirname(here)
    return None


def listing(sysfs=SYSFS):
    """[{"id", "node", "name", "kind": "usb"|"hdmi"}] of the cameras plugged in now, by node number.

    `id` names the device, not the node: it survives being unplugged, and only the USB port tells two equal ones apart."""
    try:
        nodes = [name for name in os.listdir(sysfs) if re.fullmatch(r"video[0-9]{1,2}", name)]
    except OSError:
        return []
    found = []
    for node in sorted(nodes, key=lambda name: int(name[5:])):
        folder = os.path.join(sysfs, node)
        label = _read(folder, "name")
        # A USB camera has a second node (index 1) that only carries metadata.
        if _read(folder, "index") != "0" or not label or label.lower().startswith(_NOT_A_CAMERA):
            continue
        usb = _usb(folder)
        vendor = _read(usb, "idVendor").lower() if usb else ""
        serial = re.sub(r"[^A-Za-z0-9._-]", "", _read(usb, "serial"))[:32] if usb else ""
        ident = "%s:%s" % (vendor, _read(usb, "idProduct").lower()) + (":" + serial if serial else "") if usb else node
        name = (_read(usb, "product") if usb else "") or label.split(":")[0]
        hdmi = vendor in _HDMI_VENDORS or bool(_HDMI_NAME.search(label + " " + name))
        found.append({"id": ident, "node": node, "name": "HDMI input" if hdmi else name[:48],
                      "kind": "hdmi" if hdmi else "usb", "_port": os.path.basename(usb) if usb else node})
    ids = [device["id"] for device in found]
    for device in found:
        port = device.pop("_port")
        if ids.count(device["id"]) > 1:
            device["id"] += "@" + port
    return found


# ---------- modes ----------
def modes(path):
    """[(format, width, height, fps)] the device offers, only in the formats the desk reads. Empty if it cannot be asked."""
    try:
        handle = os.open(path, os.O_RDWR | os.O_NONBLOCK)
    except OSError:
        return []
    try:
        found = []
        for index in range(32):
            data = bytearray(64)
            struct.pack_into("II", data, 0, index, _VIDEO_CAPTURE)
            if not _ioctl(handle, _ENUM_FMT, data):
                break
            fourcc = bytes(data[44:48])
            if fourcc in FFMPEG_FORMAT:
                found += _sizes(handle, fourcc)
        return found
    finally:
        os.close(handle)


def _ioctl(handle, request, data):
    try:
        fcntl.ioctl(handle, request, data, True)
        return True
    except OSError:
        return False


def _sizes(handle, fourcc):
    code, found = struct.unpack("I", fourcc)[0], []
    for index in range(64):
        data = bytearray(44)
        struct.pack_into("II", data, 0, index, code)
        if not _ioctl(handle, _ENUM_FRAMESIZES, data):
            break
        kind, width, height = struct.unpack_from("III", data, 8)
        if kind != _DISCRETE:
            break
        for step in range(32):
            data = bytearray(52)
            struct.pack_into("IIII", data, 0, step, code, width, height)
            if not _ioctl(handle, _ENUM_FRAMEINTERVALS, data):
                break
            kind, seconds, parts = struct.unpack_from("III", data, 16)
            if kind != _DISCRETE:
                break
            if seconds:
                found.append((fourcc, width, height, round(parts / seconds, 3)))
    return found


def choose_mode(offered, height=480, wide=False, rate=30):
    """The mode to ask for: about `height` rows and `rate` pictures per second, MJPEG before raw video.

    `wide`: a 16:9 mode is preferred. The capture sticks squeeze the 16:9 picture they receive into any mode, so for
    them the shape does not matter and the lightest one wins. Without a list, the mode every one of them has."""
    if not offered:
        return MJPEG, 640, 480, float(rate)

    def cost(mode):         # at equal merit, the one with fewer pixels to decode
        fourcc, w, h, fps = mode
        return (abs(h - height) / height * 4
                + (6 if h > height * 1.5 else 0)
                + (3 if fps < 24 else 0) + abs(fps - rate) / 25
                + (0 if fourcc == MJPEG else 0.5 if w * h <= 640 * 480 else 4)
                + (0.8 if wide and w / h < 1.5 else 0) + w * h * 1e-8)
    return min(offered, key=cost)


# ---------- light ----------
def _control(handle, ident, value=None):
    data = bytearray(struct.pack("Ii", ident, 0 if value is None else value))
    if not _ioctl(handle, _G_CTRL if value is None else _S_CTRL, data):
        return None
    return struct.unpack("Ii", data)[1]


def _default(handle, ident):
    data = bytearray(68)
    struct.pack_into("I", data, 0, ident)
    return struct.unpack_from("i", data, 52)[0] if _ioctl(handle, _QUERYCTRL, data) else None


def hold_light(path, held):
    """Freeze (or free) exposure, white balance and focus. A camera that brightens the picture when somebody walks in
    changes the whole wall behind too, and no cut-out survives that. Returns whether the device had any of them."""
    try:
        handle = os.open(path, os.O_RDWR | os.O_NONBLOCK)
    except OSError:
        return False
    try:
        done = False
        for auto, manual, off in ((_AUTO_EXPOSURE, _EXPOSURE, _EXPOSURE_MANUAL), (_AUTO_WHITE, _WHITE, 0), (_AUTO_FOCUS, None, 0)):
            if _control(handle, auto) is None:
                continue
            done = True
            if not held:
                normal = _default(handle, auto)
                _control(handle, auto, 1 if normal is None else normal)
                continue
            now = _control(handle, manual) if manual else None
            _control(handle, auto, off)
            if now is not None:
                _control(handle, manual, now)
        return done
    finally:
        os.close(handle)
