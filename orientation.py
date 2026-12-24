"""Gravity only. The sensor service has no access to the display driver."""
import json
import math
import struct
import time
from pathlib import Path
from program import ANGLES, atomic

POSE = Path("/run/matrix-imu/pose.json")


def pose():
    try:
        sample = json.loads(POSE.read_text())
        if 0 <= time.monotonic() - sample["when"] < 3:
            return sample["axis"]
    except (OSError, ValueError, KeyError):
        pass
    return None


def cardinal(vector):
    # Reject movement, diagonals and weak readings.
    magnitude = math.hypot(*vector)
    axis = max(range(3), key=lambda i: abs(vector[i]))
    if 0.82 < magnitude < 1.18 and abs(vector[axis]) > 0.89 * magnitude:
        return (axis + 1) * (1 if vector[axis] > 0 else -1)


def rotation(calibration, axis):
    if not calibration or not axis:
        return None
    a, b = calibration
    return dict(zip((a, b, -a, -b), ANGLES)).get(axis)


def sample_loop(bus, address):
    # Wake only an identified, dedicated MPU. Leave its other settings intact.
    power = bus.read_byte_data(address, 0x6B)
    if power & 0x40:
        bus.write_byte_data(address, 0x6B, power & ~0x40)
    scale = 16384 >> ((bus.read_byte_data(address, 0x1C) >> 3) & 3)
    previous, count = None, 0
    while True:
        raw = bytes(bus.read_i2c_block_data(address, 0x3B, 6))
        axis = cardinal([n / scale for n in struct.unpack(">hhh", raw)])
        count = count + 1 if axis == previous else 1
        previous = axis
        atomic(POSE, dict(when=time.monotonic(), axis=axis if count >= 5 else None))
        time.sleep(0.2)


def monitor():
    from smbus2 import SMBus
    while True:
        for address in (0x68, 0x69):
            try:
                with SMBus(1) as bus:
                    identity = bus.read_byte_data(address, 0x75)
                    if identity in (0x71, 0x70, 0x73):
                        print(f"MPU ID {identity:#x} at {address:#x}", flush=True)
                        sample_loop(bus, address)
            except OSError:
                pass
        time.sleep(5)


if __name__ == "__main__":
    monitor()
