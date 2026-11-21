import os
import fcntl
import time

def config_word(channel: int) -> int:
    if not 0 <= channel <= 3:
        raise ValueError("Channel must be 0..3")
    return (1 << 15) | ((4 + channel) << 12) | (1 << 9) | (1 << 8) | (4 << 5) | 3

def config_bytes(channel: int) -> bytes:
    word = config_word(channel)
    return bytes([0x01, (word >> 8) & 0xFF, word & 0xFF])

def decode_raw(data: bytes) -> int:
    if len(data) != 2:
        raise ValueError("Data must be exactly 2 bytes")
    return int.from_bytes(data, byteorder='big', signed=True)

def raw_to_unit(raw: int, vref: float = 3.3, fsr: float = 4.096) -> float:
    value = raw / (32767 * vref / fsr)
    return max(0.0, min(1.0, value))

def ads_thread(sender, bus=1, addr=0x48, channels=(0, 1, 2, 3)):
    while True:
        fd = None
        try:
            fd = os.open("/dev/i2c-%d" % bus, os.O_RDWR)
            fcntl.ioctl(fd, 0x0703, addr)
            while True:  # keep the device open between scans
                for ch in channels:
                    os.write(fd, config_bytes(ch))
                    time.sleep(0.010)
                    os.write(fd, bytes([0x00]))
                    sender.push("adc.%d" % ch, raw_to_unit(decode_raw(os.read(fd, 2))))
                    time.sleep(0.005)
        except (OSError, ValueError):
            time.sleep(2.0)
        finally:
            if fd is not None:
                os.close(fd)
