import struct
import socket
import threading
import time
import os
import select

def parse_js_event(data: bytes):
    if len(data) != 8:
        return None
    time_ms, value, type_, number = struct.unpack('<IhBB', data)
    type_ &= 0x7F  # strip init flag
    if type_ == 1:  # button
        return ("b", number, 1.0 if value else 0.0)
    elif type_ == 2:  # axis
        value = (value + 32768) / 65535
        value = max(0.0, min(1.0, value))
        return ("a", number, value)
    return None

def parse_artnet(packet: bytes):
    if len(packet) < 18:
        return None
    if packet[:8] != b'Art-Net\x00':
        return None
    opcode = struct.unpack('<H', packet[8:10])[0]
    if opcode != 0x5000:
        return None
    universe = struct.unpack('<H', packet[14:16])[0]
    length = struct.unpack('>H', packet[16:18])[0]
    if length < 1:
        return None
    length = min(length, 512)
    data_start = 18
    if len(packet) < data_start + length:
        return None
    return (universe, packet[data_start:data_start + length])

def parse_sacn(packet: bytes):
    if len(packet) < 126:
        return None
    if struct.unpack('>H', packet[0:2])[0] != 0x0010 or packet[2:4] != b'\x00\x00':
        return None
    if packet[4:16] != b'ASC-E1.17\x00\x00\x00':
        return None
    if struct.unpack('>I', packet[18:22])[0] != 4:
        return None
    if struct.unpack('>I', packet[40:44])[0] != 2:
        return None
    universe = struct.unpack('>H', packet[113:115])[0]
    count = struct.unpack('>H', packet[123:125])[0]
    if count < 1 or packet[125] != 0:
        return None
    count = min(count - 1, 512)
    data_start = 126
    if len(packet) < data_start + count:
        return None
    return (universe, packet[data_start:data_start + count])

def dmx_events(data: bytes, last: dict):
    events = []
    for i in range(min(len(data), 512)):
        channel = i + 1
        value = data[i] / 255.0
        if last.get(channel) != value:
            last[channel] = value
            events.append(("dmx.%d" % channel, value))
    return events

def joystick_thread(sender, path=None):
    while True:
        dev_path = path
        if dev_path is None:  # re-scan every retry: a reconnected pad may come back as another jsN
            dev_path = next(('/dev/input/js%d' % i for i in range(4) if os.path.exists('/dev/input/js%d' % i)), None)
            if dev_path is None:
                time.sleep(2)
                continue
        try:
            with open(dev_path, 'rb', buffering=0) as f:
                while True:
                    data = f.read(8)
                    if len(data) != 8:
                        break
                    event = parse_js_event(data)
                    if event:
                        kind, number, value = event
                        if (kind == 'a' and number <= 15) or (kind == 'b' and number <= 31):
                            sender.push("pad.%s.%d" % (kind, number), value)
        except OSError:
            pass
        time.sleep(2)

def dmx_thread(sender, kind="artnet", universe=0):
    last = {}
    while True:
        sock = None
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if kind == "artnet":
                sock.bind(('', 6454))
            elif kind == "sacn":
                sock.bind(('', 5568))
                try:
                    mreq = socket.inet_aton('239.255.%d.%d' % ((universe >> 8) & 255, universe & 255)) + socket.inet_aton('0.0.0.0')
                    sock.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, mreq)
                except Exception:
                    pass
            sock.settimeout(1.0)
            while True:
                try:
                    data, _ = sock.recvfrom(65536)
                    if kind == "artnet":
                        parsed = parse_artnet(data)
                    else:
                        parsed = parse_sacn(data)
                    if parsed and parsed[0] == universe:
                        for source, value in dmx_events(parsed[1], last):
                            sender.push(source, value)
                except socket.timeout:
                    pass
                except Exception:
                    break
        except Exception:
            pass
        finally:
            if sock is not None:
                sock.close()
        time.sleep(1)
