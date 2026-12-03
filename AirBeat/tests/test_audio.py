from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
import wave

import numpy as np

from audio import AudioEngine, AudioHistory, BLOCK, LiveControl, Recorder, autosave_wav, load_bank, write_wav
from engine import BASELINE, INSTRUMENTS, MIDI_NOTES, SAMPLE_RATE, Spectrum


class AudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = load_bank()

    def setUp(self):
        self.audio = AudioEngine(self.bank)
        self.output = np.empty(BLOCK, dtype=np.float32)

    def blocks(self, count):
        pcm = []
        for _ in range(count):
            self.audio.render(self.output)
            pcm.append(self.output.copy())
        return np.concatenate(pcm)

    def test_all_instruments_and_zones_render_bundled_pcm(self):
        for instrument in INSTRUMENTS:
            for zone in range(len(MIDI_NOTES)):
                with self.subTest(instrument=instrument, zone=zone):
                    self.audio = AudioEngine(self.bank)
                    self.audio.control = LiveControl(strike=1, key=(instrument, zone), volume=1)
                    sample = self.bank[instrument, zone]
                    self.assertFalse(sample.pcm.flags.writeable)
                    self.audio.gain = 1
                    rendered = self.blocks(12)
                    self.assertTrue(np.isfinite(rendered).all())
                    self.assertGreater(float(np.max(np.abs(rendered))), .025)
                    np.testing.assert_allclose(rendered, sample.pcm[:len(rendered)] * .7)
                    self.assertEqual(sample.loop_start is not None, instrument in ("Violin", "Flute"))

    def test_played_pitch_for_all_melodic_instruments(self):
        for instrument in INSTRUMENTS[:-1]:
            for zone, midi in enumerate(MIDI_NOTES):
                with self.subTest(instrument=instrument, midi=midi):
                    sample = self.bank[instrument, zone].pcm[11025:33075]
                    spectrum = abs(np.fft.rfft(sample * np.hanning(len(sample))))
                    expected = 440 * 2 ** ((midi - 69) / 12)
                    bins = np.fft.rfftfreq(len(sample), 1 / SAMPLE_RATE)
                    near = abs(bins - expected) < (expected * .025)
                    self.assertGreater(np.max(spectrum[near]), np.max(spectrum) * .07)

    def test_natural_decay_and_same_note_repeat(self):
        for instrument in ("Piano", "Guitar", "Drums"):
            with self.subTest(instrument=instrument):
                self.audio = AudioEngine(self.bank)
                self.audio.control = LiveControl(strike=1, key=(instrument, 2))
                first = self.blocks(12)
                self.audio.control = LiveControl(strike=1)
                self.assertGreater(np.max(np.abs(self.blocks(10))), .002)
                self.audio.control = LiveControl(strike=2, key=(instrument, 2))
                self.blocks(1)
                self.assertEqual(self.audio.held.pos, BLOCK)
                self.assertGreater(np.max(np.abs(first)), .02)

    def test_sustain_loop_release_and_deadline(self):
        for instrument in ("Violin", "Flute"):
            with self.subTest(instrument=instrument):
                self.audio = AudioEngine(self.bank)
                self.audio.control = LiveControl(strike=1, key=(instrument, 3))
                self.assertGreater(np.max(np.abs(self.blocks(420)[-4000:])), .02)
                self.assertEqual(len(self.audio.voices), 1)
                self.audio.control = LiveControl(strike=1, key=(instrument, 3), deadline=time.monotonic() - 1)
                self.assertTrue(np.all(self.blocks(12)[-BLOCK:] == 0))
                self.assertFalse(self.audio.voices)
                self.assertTrue(np.all(self.blocks(2) == 0))

    def test_bounded_voices_and_reset(self):
        for strike in range(1, 30):
            self.audio.control = LiveControl(strike=strike, key=("Piano", 3))
            self.blocks(1)
        self.assertEqual(len(self.audio.voices), 8)
        self.audio.control = LiveControl(epoch=1, strike=29)
        self.assertTrue(np.all(self.blocks(12)[-BLOCK:] == 0))
        self.assertFalse(self.audio.voices)

    def test_sampled_pcm_recording_fft_playback_and_wav(self):
        self.audio.recorder.start()
        self.audio.control = LiveControl(strike=1, key=("Piano", 2))
        played = self.blocks(35)
        recorded = self.audio.recorder.stop()
        np.testing.assert_array_equal(recorded, played)
        history = self.audio.history.snapshot()
        np.testing.assert_array_equal(history, played[-Spectrum.SIZE:])
        self.assertNotEqual(Spectrum().update(history, 0), BASELINE)

        with tempfile.TemporaryDirectory() as directory:
            saved = autosave_wav(directory, recorded)
            with wave.open(str(saved), "rb") as result:
                self.assertEqual(result.getparams()[:4], (1, 2, SAMPLE_RATE, len(played)))
                pcm = np.frombuffer(result.readframes(len(played)), "<i2")
                np.testing.assert_array_equal(pcm, (played * 32767).astype("<i2"))
        self.audio.control = LiveControl(epoch=1, strike=1, volume=1)
        self.audio.gain = 1
        self.audio.play(recorded)
        self.assertTrue(self.audio.playing)
        replay = self.blocks(35)
        np.testing.assert_array_equal(replay[BLOCK:-BLOCK], recorded[BLOCK:-BLOCK])
        self.assertNotEqual(Spectrum().update(self.audio.history.snapshot(), 0), BASELINE)
        self.assertFalse(self.audio.playing)
        self.assertTrue(np.all(self.blocks(2) == 0))
        self.audio.control = LiveControl(epoch=1, strike=2, key=("Flute", 1), volume=1)
        self.assertGreater(np.max(np.abs(self.blocks(22))), .02)
        self.audio.control = LiveControl(epoch=1, strike=2, key=("Flute", 1), volume=0)
        self.blocks(1)
        self.assertTrue(np.all(self.blocks(18) == 0))
        self.assertEqual(Spectrum().update(self.audio.history.snapshot(), 0), BASELINE)

    def test_playback_stop_has_one_block_fade(self):
        self.audio.control = LiveControl(volume=1)
        self.audio.gain = 1
        self.audio.play(np.ones(6 * BLOCK, dtype=np.float32))
        self.blocks(2)
        self.audio.play(None)
        tail = self.blocks(2)
        self.assertAlmostEqual(tail[0], 1)
        self.assertLess(tail[BLOCK - 1], .005)
        self.assertTrue(np.all(tail[BLOCK:] == 0))
        self.assertFalse(self.audio.playing)

    def test_playback_tail_fades_across_a_partial_final_block(self):
        self.audio.control = LiveControl(volume=1)
        self.audio.gain = 1
        length = 4 * BLOCK + 72
        self.audio.play(np.ones(length, dtype=np.float32))
        pcm = self.blocks(5)
        self.assertLess(abs(pcm[4 * BLOCK] - pcm[4 * BLOCK - 1]), .005)
        self.assertLess(pcm[length - 1], .005)
        self.assertTrue(np.all(pcm[length:] == 0))


class PersistenceTests(unittest.TestCase):
    def test_recorder_capacity_and_detach(self):
        capture = Recorder(rate=10, max_seconds=1)
        capture.start()
        with self.assertRaises(RuntimeError):
            capture.start()
        capture.append(np.arange(6, dtype=np.float32))
        capture.append(np.arange(6, 12, dtype=np.float32))
        self.assertEqual(capture.state(), (True, 10))
        take = capture.stop()
        capture.append(np.ones(4))
        self.assertEqual(capture.state(), (False, 0))
        capture.start()
        capture.append(np.array([.5]))
        self.assertFalse(take.flags.writeable)
        self.assertEqual(capture.stop().tolist(), [.5])
        np.testing.assert_array_equal(take, np.arange(10))

    def test_callback_never_waits_for_shared_capture(self):
        capture = Recorder(rate=10, max_seconds=1)
        capture.start()
        with capture.lock:
            capture.append(np.ones(4))
        self.assertEqual(capture.state(), (True, 0))
        history = AudioHistory(5)
        with history.lock:
            history.append(np.ones(4))
        self.assertTrue(np.all(history.snapshot() == 0))
        history.append(np.arange(8))
        np.testing.assert_array_equal(history.snapshot(), np.arange(3, 8))

    def test_unique_autosave_and_atomic_export(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "recordings"
            take = np.array([0, .5, -.5, 1, -1], dtype=np.float32)
            first = autosave_wav(folder, take)
            second = autosave_wav(folder, take)
            self.assertNotEqual(first, second)
            export = write_wav(Path(directory) / "manual.wav", take)
            for path in (first, second, export):
                with wave.open(str(path), "rb") as wav:
                    self.assertEqual(wav.getparams()[:4], (1, 2, SAMPLE_RATE, 5))
                    pcm = np.frombuffer(wav.readframes(5), "<i2")
                    np.testing.assert_array_equal(pcm, [0, 16383, -16383, 32767, -32767])
            with patch("audio.os.replace", side_effect=PermissionError("locked destination")):
                original = export.read_bytes()
                with self.assertRaises(PermissionError):
                    write_wav(export, np.ones(10, dtype=np.float32))
                self.assertEqual(export.read_bytes(), original)
                self.assertFalse(list(Path(directory).glob(".airbeat-*.tmp")))
            with self.assertRaises(ValueError):
                autosave_wav(folder, [])
            with self.assertRaises(OSError):
                autosave_wav(export, take)
            np.testing.assert_array_equal(take, [0, .5, -.5, 1, -1])

