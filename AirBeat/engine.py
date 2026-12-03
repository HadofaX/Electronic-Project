"""AirBeat gesture mapping, serial framing and FFT analysis."""
from dataclasses import dataclass
import math

import numpy as np


SAMPLE_RATE = 44100
STALE_SECONDS = 0.38
BASELINE = (1, 1, 1, 1, 1, 1)
NOTES = ("C4", "D4", "E4", "F4", "G4", "A4", "B4", "C5")
MIDI_NOTES = (60, 62, 64, 65, 67, 69, 71, 72)
DRUMS = ("Kick", "Snare", "Closed hat", "Low tom", "High tom", "Open hat", "Ride", "Crash")
INSTRUMENTS = ("Piano", "Guitar", "Violin", "Flute", "Drums")


def valid_distance(cm):
    return math.isfinite(cm) and 2 <= cm <= 100


def parse_line(line):
    """Parse one complete AB1 payload. The wire reader handles line boundaries."""
    try:
        if isinstance(line, bytes):
            line = line.decode("ascii")
        tag, left, right = line.rstrip("\r\n").split(",")
        if tag != "AB1":
            return None
        pair = float(left), float(right)
        if all(cm == -1 or valid_distance(cm) for cm in pair):
            return pair
    except (AttributeError, ValueError):
        pass
    return None


class SensorFrames:
    """Recover at the next LF after a fragmented, oversized or noisy line."""
    def __init__(self):
        self.line = bytearray()
        self.discard = False

    def feed(self, data):
        for byte in data:
            if byte == 10:
                pair = None if self.discard else parse_line(bytes(self.line))
                self.line.clear()
                self.discard = False
                if pair is not None:
                    yield pair
            elif not self.discard:
                if len(self.line) >= 48 or byte == 0:
                    self.discard = True
                else:
                    self.line.append(byte)


def matrix_frame(heights):
    if len(heights) != 6 or any(type(height) is not int or not 0 <= height <= 6 for height in heights):
        raise ValueError("Expected six integer column heights from 0 to 6")
    return ("ABM," + ",".join(map(str, heights)) + "\n").encode("ascii")


@dataclass(frozen=True)
class Calibration:
    left_near: float = 5
    left_far: float = 50
    strike: float = 15
    release: float = 23

    def __post_init__(self):
        if not 2 <= self.left_near <= self.left_far - 8 or not self.left_far <= 100:
            raise ValueError("Left range needs at least 8 cm within 2–100 cm.")
        if not 2 <= self.strike <= self.release - 2 or not self.release <= 100:
            raise ValueError("Right release must be at least 2 cm beyond strike, within 2–100 cm.")


class Gestures:
    """One strike per near/far cycle. A held strike keeps its original note."""
    def __init__(self, calibration=Calibration()):
        self.calibration = calibration
        self.strike_id = 0
        self.reset()

    def reset(self):
        self.last_frame = None
        self.zone = None
        self.struck_zone = None
        self.left = None
        self.left_misses = 0
        self.right_misses = 0
        self.armed = False
        self.pressed = False

    def expire(self, now):
        if self.last_frame is not None and now - self.last_frame >= STALE_SECONDS:
            self.reset()
            return True
        return False

    def update(self, left, right, now):
        gap = self.expire(now)
        self.last_frame = now
        config = self.calibration
        if valid_distance(left) and left <= config.left_far:
            self.left_misses = 0
            self.left = left if self.left is None else self.left + 0.70 * (left - self.left)
            width = (config.left_far - config.left_near) / len(NOTES)
            position = max(0, (config.left_far - self.left) / width)
            candidate = min(len(NOTES) - 1, int(position))
            if self.zone is None or not self.zone - 0.16 <= position < self.zone + 1.16:
                self.zone = candidate
        else:
            self.left_misses += 1
            if self.left_misses >= 2:
                self.left = self.zone = self.struck_zone = None

        if not valid_distance(right):
            self.right_misses += 1
            if self.right_misses >= 2:
                self.armed = self.pressed = False
                self.struck_zone = None
        else:
            self.right_misses = 0
            # Separate edges suppress jitter without delaying a strike by another ping.
            if right >= config.release:
                self.armed = True
                self.pressed = False
                self.struck_zone = None
            elif right <= config.strike and self.armed:
                self.armed = False
                self.pressed = True
                if self.zone is not None and self.left_misses == 0:
                    self.strike_id += 1
                    self.struck_zone = self.zone
        return gap


class Spectrum:
    SIZE = 4096
    EDGES = (45, 180, 360, 720, 1440, 2880, 12000)

    def __init__(self, rate=SAMPLE_RATE):
        self.window = np.hanning(self.SIZE)
        bins = np.fft.rfftfreq(self.SIZE, 1 / rate)
        indices = np.searchsorted(bins, self.EDGES)
        self.bands = [slice(start, stop) for start, stop in zip(indices[:-1], indices[1:])]
        self.scale = 2 / self.window.sum()
        self.levels = np.zeros(6)
        self.last_time = None

    def reset(self):
        self.levels.fill(0)
        self.last_time = None
        return BASELINE

    def update(self, samples, now):
        if samples is None or np.max(np.abs(samples)) < 0.0008:
            return self.reset()
        power = np.abs(np.fft.rfft(samples * self.window)) ** 2
        energy = np.array([np.sqrt(power[band].sum()) * self.scale for band in self.bands])
        db = 20 * np.log10(np.maximum(energy, 1e-7))
        target = np.clip((db + 55) / 41, 0, 1)
        elapsed = 0.05 if self.last_time is None else max(0, now - self.last_time)
        self.last_time = now
        time_constant = np.where(target > self.levels, 0.035, 0.16)
        self.levels += (1 - np.exp(-elapsed / time_constant)) * (target - self.levels)
        return tuple(1 + round(5 * float(level)) for level in self.levels)

