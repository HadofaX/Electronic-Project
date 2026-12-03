"""Single-port Arduino connection. Sensor reads and matrix writes share one worker."""
from collections import deque
from contextlib import suppress
import threading
import time

import serial

from engine import BASELINE, SensorFrames, matrix_frame


MATRIX_PERIOD = 0.05
BASELINE_FRAME = matrix_frame(BASELINE)


class SerialLink:
    def __init__(self, name, open_port=serial.Serial):
        self.name = name
        self.open_port = open_port
        self.frames = deque(maxlen=16)
        self.matrix = (0.0, BASELINE_FRAME)
        self.latest_at = None
        self.opened = False
        self.error = None
        self.stopping = threading.Event()
        self.finished = threading.Event()
        self.thread = threading.Thread(target=self._run, name=f"AirBeat {name}", daemon=True)
        self.thread.start()

    def update_matrix(self, heights, now):
        self.matrix = (now, matrix_frame(heights))

    def drain(self):
        # The single producer can append while the UI takes up to one bounded batch.
        for _ in range(self.frames.maxlen):
            try:
                frame = self.frames.popleft()
            except IndexError:
                break
            yield frame

    def request_close(self):
        self.stopping.set()

    def close(self):
        self.request_close()
        self.thread.join(timeout=0.20)

    def _run(self):
        decoder = SensorFrames()
        port = None
        try:
            port = self.open_port(self.name, 115200, timeout=0.008, write_timeout=0.035)
            self.opened = True
            next_write = 0.0
            while not self.stopping.is_set():
                data = port.read(max(1, min(port.in_waiting, 256)))
                now = time.monotonic()
                for pair in decoder.feed(data):
                    self.frames.append((now, *pair))
                    self.latest_at = now
                if now >= next_write:
                    stamp, frame = self.matrix
                    if now - stamp > 0.25:
                        frame = BASELINE_FRAME
                    if port.write(frame) != len(frame):
                        raise serial.SerialTimeoutException("Incomplete matrix frame")
                    next_write = now + MATRIX_PERIOD
        except (serial.SerialException, OSError, ValueError) as exc:
            if not self.stopping.is_set():
                self.error = str(exc)
        finally:
            if port is not None:
                if self.stopping.is_set():
                    with suppress(serial.SerialException, OSError):
                        port.write(BASELINE_FRAME)
                with suppress(serial.SerialException, OSError):
                    port.close()
            self.finished.set()

