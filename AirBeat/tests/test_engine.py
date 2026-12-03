import math
import unittest

import numpy as np

from engine import BASELINE, NOTES, SAMPLE_RATE, Calibration, Gestures, SensorFrames, Spectrum, matrix_frame, parse_line


class ProtocolTests(unittest.TestCase):
    def test_sensor_compatibility_and_rejections(self):
        self.assertEqual(parse_line(b"AB1,12.50,-1\r\n"), (12.5, -1))
        self.assertEqual(parse_line("AB1,2,100"), (2, 100))
        for line in ("AB1,nan,2", "AB1,inf,2", "AB1,101,2", "AB1,2,0",
                     "AB2,3,4", "AB1,3,4,5", b"\xff", b"AB1,4,4\0"):
            with self.subTest(line=line):
                self.assertIsNone(parse_line(line))

    def test_fragmentation_and_recovery(self):
        decoder = SensorFrames()
        self.assertEqual(list(decoder.feed(b"boot\r\nAB1,21")), [])
        self.assertEqual(list(decoder.feed(b".50,34\r")), [])
        self.assertEqual(list(decoder.feed(b"\nAB1,19,15\nAB1,-1,-1\n")),
                         [(21.5, 34), (19, 15), (-1, -1)])
        self.assertEqual(list(decoder.feed(b"x" * 80 + b"AB1,3,4\nAB1,4,5\n")), [(4, 5)])
        self.assertEqual(list(decoder.feed(b"AB1,3,\0" + b"4\nAB1,5,6\n")), [(5, 6)])

    def test_matrix_protocol(self):
        self.assertEqual(matrix_frame((0, 2, 3, 4, 5, 6)), b"ABM,0,2,3,4,5,6\n")
        self.assertEqual(matrix_frame(BASELINE), b"ABM,1,1,1,1,1,1\n")
        for values in ((1,) * 5, (1,) * 7, (7,) * 6, (-1,) * 6, (True,) * 6, (1.0,) * 6):
            with self.subTest(values=values), self.assertRaises(ValueError):
                matrix_frame(values)


class GestureTests(unittest.TestCase):
    def setUp(self):
        self.g = Gestures()

    def test_boot_rearm_and_repeat_same_note(self):
        g = self.g
        g.update(25, 13, 0)
        self.assertEqual(g.strike_id, 0)
        g.update(25, -1, .12)
        g.update(25, 16, .24)
        self.assertFalse(g.armed)
        g.update(25, 23, .36)
        self.assertTrue(g.armed)
        g.update(25, 15, .48)
        zone = g.struck_zone
        self.assertIsNotNone(zone)
        for i, right in enumerate((15, 10, 16, 21.9, 14), 5):
            g.update(24, right, i * .12)
            self.assertEqual((g.strike_id, g.struck_zone), (1, zone))
        g.update(24, 24, 1.20)
        self.assertIsNone(g.struck_zone)
        g.update(24, 14, 1.32)
        self.assertEqual((g.strike_id, g.struck_zone), (2, zone))

    def test_one_missed_right_echo_is_tolerated_two_disarm(self):
        g = self.g
        g.update(25, 28, 0)
        g.update(25, 10, .12)
        zone = g.struck_zone
        g.update(25, -1, .24)
        self.assertEqual(g.struck_zone, zone)
        g.update(25, 10, .36)
        self.assertEqual(g.strike_id, 1)
        g.update(25, -1, .48)
        g.update(25, -1, .60)
        self.assertFalse(g.pressed)
        self.assertFalse(g.armed)
        self.assertIsNone(g.struck_zone)
        g.update(25, 10, .72)
        self.assertEqual(g.strike_id, 1)
        g.update(25, 25, .84)
        g.update(25, 10, .96)
        self.assertEqual(g.strike_id, 2)

    def test_pitch_stability_and_latched_selection(self):
        g = self.g
        self.assertEqual(NOTES, ("C4", "D4", "E4", "F4", "G4", "A4", "B4", "C5"))
        boundary = 50 - 45 / 8
        g.update(boundary + 0.25, 25, 0)
        g.update(boundary - 0.20, 10, .12)
        self.assertEqual((g.zone, g.struck_zone), (0, 0))
        g.update(20, 10, .24)
        self.assertGreater(g.zone, 1)
        self.assertEqual(g.struck_zone, 0)
        g.update(5, 24, .36)
        g.update(5, 24, .48)
        g.update(5, 24, .60)
        self.assertEqual(g.zone, 7)

    def test_left_loss_releases_and_echo_recovery_does_not_strike(self):
        g = self.g
        g.update(30, 24, 0)
        g.update(30, 12, .12)
        zone = g.struck_zone
        g.update(-1, 13, .24)
        self.assertEqual(g.struck_zone, zone)
        g.update(95, 13, .36)
        self.assertIsNone(g.zone)
        self.assertIsNone(g.struck_zone)
        g.update(30, 13, .48)
        self.assertEqual(g.strike_id, 1)

    def test_no_strike_with_stale_left_selection(self):
        g = self.g
        g.update(20, 25, 0)
        g.update(-1, 12, .12)
        self.assertEqual(g.strike_id, 0)
        g.update(20, 12, .24)
        self.assertEqual(g.strike_id, 0)

    def test_stale_gap_and_reconnect_disarm(self):
        g = self.g
        g.update(30, 24, 0)
        g.update(30, 12, .12)
        self.assertFalse(g.expire(.49))
        self.assertTrue(g.expire(.51))
        self.assertIsNone(g.zone)
        self.assertIsNone(g.struck_zone)
        self.assertFalse(g.armed)
        g.update(30, 12, .60)
        self.assertEqual(g.strike_id, 1)
        g.update(30, 24, .72)
        self.assertTrue(g.update(30, 12, 1.2))
        self.assertFalse(g.armed)

    def test_calibration_range(self):
        for args in ((5, 6, 15, 23), (5, 50, 24, 23), (math.nan, 50, 15, 23), (5, 50, 5, math.inf)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                Calibration(*args)
        g = Gestures(Calibration(8, 48, 9, 18))
        g.update(48, 18, 0)
        g.update(48, 10, .12)
        self.assertEqual(g.strike_id, 0)
        g.update(48, 9, .24)
        self.assertEqual((g.strike_id, g.struck_zone), (1, 0))


class SpectrumTests(unittest.TestCase):
    def tone(self, hz, amplitude=.4):
        return amplitude * np.sin(2 * np.pi * hz * np.arange(Spectrum.SIZE) / SAMPLE_RATE)

    def test_six_independent_bands_and_silence(self):
        for band, hz in enumerate((108, 258, 505, 1023, 2000, 5412)):
            s = Spectrum()
            heights = s.update(self.tone(hz), 0)
            self.assertGreaterEqual(heights[band], 4)
            self.assertEqual([x for i, x in enumerate(heights) if i != band], [1] * 5)
            self.assertEqual(s.update(np.zeros(Spectrum.SIZE), .05), BASELINE)
            self.assertEqual(s.update(None, .1), BASELINE)

    def test_smoothing_and_dynamic_range(self):
        s = Spectrum()
        first = s.update(self.tone(258), 0)[1]
        later = s.update(self.tone(258), .1)[1]
        release = s.update(self.tone(258, .005), .15)[1]
        self.assertGreaterEqual(later, first)
        self.assertGreater(release, 1)
        self.assertLessEqual(release, later)
        self.assertEqual(s.update(self.tone(258, .005), 1)[1], 2)

