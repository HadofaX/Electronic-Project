from queue import Empty, Queue
import time
import unittest

import serial

from serial_link import BASELINE_FRAME, SerialLink


class FakePort:
    def __init__(self):
        self.incoming = Queue()
        self.outgoing = Queue()
        self.closed = False

    @property
    def in_waiting(self):
        return 0

    def read(self, _limit):
        try:
            data = self.incoming.get(timeout=.008)
        except Empty:
            return b""
        if isinstance(data, Exception):
            raise data
        return data

    def write(self, frame):
        self.outgoing.put((time.monotonic(), frame))
        return len(frame)

    def close(self):
        self.closed = True


class SerialTests(unittest.TestCase):
    def setUp(self):
        self.port = FakePort()
        self.opens = []
        self.link = SerialLink("COM99", self.open_port)
        self.addCleanup(self.link.close)

    def open_port(self, name, baud, **settings):
        self.opens.append((name, baud, settings))
        return self.port

    def until(self, predicate, timeout=1.5):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if predicate():
                return
            time.sleep(.004)
        self.fail("Serial worker did not reach the expected state")

    def test_duplex_and_latest_matrix_on_one_port(self):
        self.port.incoming.put(b"AB1,20.")
        self.port.incoming.put(b"50,12.30\r\n")
        self.until(lambda: self.link.latest_at)
        self.assertEqual([(left, right) for _, left, right in self.link.drain()], [(20.50, 12.30)])
        self.assertEqual(len(self.opens), 1)
        self.assertEqual(self.opens[0][:2], ("COM99", 115200))
        _, first = self.port.outgoing.get(timeout=.5)
        self.assertEqual(first, BASELINE_FRAME)

        self.link.update_matrix((2, 2, 2, 2, 2, 2), time.monotonic())
        self.link.update_matrix((1, 5, 2, 3, 6, 4), time.monotonic())
        expected = b"ABM,1,5,2,3,6,4\n"
        timestamp, current = self.port.outgoing.get(timeout=.5)
        self.assertEqual(current, expected)
        later, current = self.port.outgoing.get(timeout=.5)
        self.assertEqual(current, expected)
        self.assertGreaterEqual(later - timestamp, .045)

        self.link.close()
        self.assertTrue(self.link.finished.is_set())
        self.assertTrue(self.port.closed)
        remaining = list(self.port.outgoing.queue)
        self.assertEqual(remaining[-1][1], BASELINE_FRAME)

    def test_disconnect_reports_error_and_closes_handle(self):
        self.port.incoming.put(serial.SerialException("USB disconnected"))
        self.until(self.link.finished.is_set)
        self.assertEqual(self.link.error, "USB disconnected")
        self.assertTrue(self.port.closed)

    def test_bounded_sensor_queue_and_stale_display_baseline(self):
        frame = b"AB1,22.1,32.1\n"
        for _ in range(30):
            self.port.incoming.put(frame)
        self.until(lambda: self.port.incoming.empty() and len(self.link.frames) == 16)
        self.assertEqual(len(list(self.link.drain())), 16)
        self.link.update_matrix((6, 6, 6, 6, 6, 6), time.monotonic() - 1)
        self.assertEqual(self.port.outgoing.get(timeout=.5)[1], BASELINE_FRAME)

