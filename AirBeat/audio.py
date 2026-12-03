"""Recorded-instrument playback and PCM capture for AirBeat."""
from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
import tempfile
import threading
import time
from uuid import uuid4
import wave

import numpy as np

from engine import INSTRUMENTS, MIDI_NOTES, SAMPLE_RATE, Spectrum


ASSETS = Path(__file__).resolve().parent / "assets" / "samples"
BLOCK = 256
MAX_SECONDS = 300
MAX_VOICES = 8


@dataclass(frozen=True)
class Sample:
    pcm: np.ndarray
    loop_start: int | None = None


def _read_sample(path):
    with wave.open(str(path), "rb") as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, SAMPLE_RATE):
            raise ValueError(f"Expected mono 16-bit {SAMPLE_RATE} Hz PCM in {path.name}")
        pcm = np.frombuffer(wav.readframes(wav.getnframes()), "<i2").astype(np.float32) / 32768
    if len(pcm) < BLOCK or not np.any(pcm):
        raise ValueError(f"Empty instrument sample: {path.name}")
    return pcm


def _prepare_sample(pcm, semitones, sustained):
    if semitones:
        step = 2 ** (semitones / 12)
        positions = np.arange(0, len(pcm) - 1, step)
        pcm = np.interp(positions, np.arange(len(pcm)), pcm).astype(np.float32)
    else:
        pcm = pcm.copy()
    attack = min(len(pcm) // 8, round(SAMPLE_RATE * 0.002))
    pcm[:attack] *= np.linspace(0, 1, attack, dtype=np.float32)
    loop_start = None
    if sustained:
        # Crossfade two segments of the recording. Fold back at the end of the
        # blend, where the last frame already comes from just before loop_start.
        start = round(SAMPLE_RATE * 0.30)
        end = min(round(SAMPLE_RATE * 1.45), len(pcm) - round(SAMPLE_RATE * 0.14))
        blend = round(SAMPLE_RATE * 0.06)
        if end - start < 2 * blend:
            raise ValueError("Sustained sample is too short to loop")
        margin = round(SAMPLE_RATE * 0.009)
        incoming = pcm[start:start + blend]
        search = pcm[end - blend - margin:end + margin]
        energy = np.correlate(search ** 2, np.ones(blend, dtype=np.float32), mode="valid")
        similarity = np.correlate(search, incoming, mode="valid") / np.sqrt(energy + 1e-12)
        end += int(np.argmax(similarity)) - margin
        pcm = pcm[:end]
        fade = np.linspace(0, 1, blend, dtype=np.float32)
        pcm[-blend:] = pcm[-blend:] * (1 - fade) + incoming * fade
        loop_start = start + blend
    else:
        tail = min(len(pcm) // 8, round(SAMPLE_RATE * 0.04))
        pcm[-tail:] *= np.linspace(1, 0, tail, dtype=np.float32)
    pcm.setflags(write=False)
    return Sample(pcm, loop_start)


def load_bank(folder=ASSETS):
    bank = {}
    for name in INSTRUMENTS:
        directory = folder / name.lower()
        roots = {int(path.stem): _read_sample(path) for path in sorted(directory.glob("*.wav"))}
        keys = range(len(MIDI_NOTES)) if name == "Drums" else MIDI_NOTES
        if not roots or (name == "Drums" and roots.keys() != set(keys)):
            raise FileNotFoundError(f"Missing {name} samples in {directory}")
        for zone, key in enumerate(keys):
            root = min(roots, key=lambda midi: abs(key - midi))
            if abs(key - root) > 3:
                raise ValueError(f"No {name} sample within three semitones of MIDI {key}")
            bank[name, zone] = _prepare_sample(roots[root], key - root, name in ("Violin", "Flute"))
    return bank


class Recorder:
    """Preallocate on the UI thread. The callback never waits for the recorder."""
    def __init__(self, rate=SAMPLE_RATE, max_seconds=MAX_SECONDS):
        self.capacity = int(rate * max_seconds)
        self.lock = threading.Lock()
        self.buffer = None
        self.pos = 0
        self.capture_state = (False, 0)

    def start(self):
        buf = np.empty(self.capacity, dtype=np.float32)
        with self.lock:
            if self.buffer is not None:
                raise RuntimeError("Recording is already active")
            self.buffer = buf
            self.pos = 0
            self.capture_state = (True, 0)

    def append(self, samples):
        if self.buffer is None or not self.lock.acquire(blocking=False):
            return
        try:
            if self.buffer is not None:
                end = min(self.capacity, self.pos + len(samples))
                self.buffer[self.pos:end] = samples[:end - self.pos]
                self.pos = end
                self.capture_state = (True, end)
        finally:
            self.lock.release()

    def state(self):
        return self.capture_state

    def stop(self):
        with self.lock:
            buf, end = self.buffer, self.pos
            self.buffer = None
            self.pos = 0
            self.capture_state = (False, 0)
        if buf is not None:
            take = buf[:end]
            take.setflags(write=False)
            return take
        return None


def write_wav(path, samples, rate=SAMPLE_RATE):
    """Write beside the destination, then replace it only after a complete WAV."""
    path = Path(path)
    fd, name = tempfile.mkstemp(prefix=".airbeat-", suffix=".tmp", dir=path.parent)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as raw:
            with wave.open(raw, "wb") as wav:
                wav.setparams((1, 2, rate, len(samples), "NONE", "not compressed"))
                for start in range(0, len(samples), 65536):
                    chunk = samples[start:start + 65536]
                    pcm = (np.clip(chunk, -1, 1) * 32767).astype("<i2")
                    wav.writeframesraw(pcm.tobytes())
            raw.flush()
            os.fsync(raw.fileno())
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return path


def autosave_wav(folder, samples, rate=SAMPLE_RATE):
    if not len(samples):
        raise ValueError("No audio samples recorded")
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return write_wav(folder / f"AirBeat_{timestamp}_{uuid4().hex}.wav", samples, rate)


class AudioHistory:
    def __init__(self, size=Spectrum.SIZE):
        self.buffer = np.zeros(size, dtype=np.float32)
        self.pos = 0
        self.lock = threading.Lock()

    def append(self, samples):
        if not self.lock.acquire(blocking=False):
            return
        try:
            n = min(len(self.buffer), len(samples))
            samples = samples[-n:]
            first = min(n, len(self.buffer) - self.pos)
            self.buffer[self.pos:self.pos + first] = samples[:first]
            self.buffer[:n - first] = samples[first:]
            self.pos = (self.pos + n) % len(self.buffer)
        finally:
            self.lock.release()

    def snapshot(self):
        with self.lock:
            return np.concatenate((self.buffer[self.pos:], self.buffer[:self.pos]))


@dataclass(frozen=True)
class LiveControl:
    epoch: int = 0
    strike: int = 0
    key: tuple | None = None
    volume: float = 0.8
    deadline: float | None = None


@dataclass
class Voice:
    sample: Sample
    pos: int = 0
    release: int | None = None


class AudioEngine:
    """Callback-owned mixer. UI changes enter through atomic snapshots."""
    def __init__(self, bank):
        self.bank = bank
        self.control = LiveControl()
        self.last_control = self.control
        self.voices = []
        self.held = None
        self.input_expired = False
        self.recorder = Recorder()
        self.history = AudioHistory()
        self.scratch = np.empty(BLOCK, dtype=np.float32)
        self.mix = np.empty(BLOCK, dtype=np.float32)
        self.ramp = (np.arange(1, BLOCK + 1, dtype=np.float32) / BLOCK)
        self.release_gain = np.linspace(1, 0, round(0.045 * SAMPLE_RATE), dtype=np.float32)
        self.gain = self.control.volume
        self.play_request = (None,)
        self.play_current = self.play_request
        self.play_finished = self.play_request
        self.play_pos = 0

    def play(self, samples):
        self.play_request = (samples,) if samples is not None else (None,)

    @property
    def playing(self):
        request = self.play_request
        return request[0] is not None and request is not self.play_finished

    def _update_voices(self, control):
        last = self.last_control
        expired = control.deadline is not None and time.monotonic() >= control.deadline
        if control.epoch != last.epoch or (expired and not self.input_expired):
            for voice in self.voices:
                if voice.release is None:
                    voice.release = 0
            self.held = None
        self.input_expired = expired
        if self.held is not None and (control.key is None or control.strike != last.strike):
            if self.held.sample.loop_start is not None:
                self.held.release = 0
            self.held = None
        if not expired and control.strike != last.strike and control.key is not None:
            if len(self.voices) == MAX_VOICES:
                self.voices.pop(0)
            self.held = Voice(self.bank[control.key])
            self.voices.append(self.held)

    def _mix_voices(self, output):
        index = 0
        while index < len(self.voices):
            voice = self.voices[index]
            pcm = voice.sample.pcm
            offset = 0
            while offset < len(output):
                count = min(len(output) - offset, len(pcm) - voice.pos)
                if voice.release is not None:
                    count = min(count, len(self.release_gain) - voice.release)
                if not count:
                    break
                block = pcm[voice.pos:voice.pos + count]
                if voice.release is not None:
                    envelope = self.release_gain[voice.release:voice.release + count]
                    np.multiply(block, envelope, out=self.scratch[:count])
                    block = self.scratch[:count]
                    voice.release += count
                output[offset:offset + count] += block
                offset += count
                voice.pos += count
                if voice.pos == len(pcm) and voice.sample.loop_start is not None:
                    voice.pos = voice.sample.loop_start
            if voice.pos == len(pcm) or voice.release == len(self.release_gain):
                if voice is self.held:
                    self.held = None
                self.voices.pop(index)
            else:
                index += 1
        output *= 0.70

    def render(self, output):
        """Render a single block into a mono float32 view supplied by PortAudio."""
        output.fill(0)
        control = self.control
        request = self.play_request
        playback = None if request is self.play_finished else request[0]
        stopping = False
        if request is not self.play_current:
            if playback is None and self.play_current is not self.play_finished:
                playback = self.play_current[0]
                stopping = playback is not None
            else:
                self.play_pos = 0
                if playback is None:
                    self.play_finished = request
            self.play_current = request
            self.voices.clear()
            self.held = None

        if playback is not None:
            start = self.play_pos
            count = max(0, min(len(output), len(playback) - start))
            output[:count] = playback[start:start + count]
            end = start + count
            attack = min(count, max(0, BLOCK - start))
            if attack:
                output[:attack] *= self.ramp[start:start + attack]
            remaining = 0 if stopping else len(playback) - end
            tail = min(count, max(0, BLOCK - remaining))
            if tail:
                output[count - tail:count] *= self.ramp[remaining:remaining + tail][::-1]
            self.play_pos = end
            if stopping or end >= len(playback):
                self.play_finished = request
        else:
            self._update_voices(control)
            self._mix_voices(output)
        self.last_control = control

        if control.volume != self.gain:
            ramp = self.scratch[:len(output)]
            np.multiply(self.ramp[:len(output)], control.volume - self.gain, out=ramp)
            ramp += self.gain
            output *= ramp
            self.gain = control.volume
        else:
            output *= self.gain
        np.clip(output, -1, 1, out=output)
        self.history.append(output)
        if playback is None:
            self.recorder.append(output)


class AudioOutput:
    def __init__(self, bank):
        import sounddevice as sd

        self.engine = AudioEngine(bank)
        self.stream = None
        self.xruns = 0
        self.backend = ""
        preferred = []
        try:
            apis = sd.query_hostapis()
        except sd.PortAudioError:
            apis = ()
        if os.name == "nt":
            for api in apis:
                if "WASAPI" in api["name"] and api["default_output_device"] >= 0:
                    preferred.append((api["default_output_device"], sd.WasapiSettings(auto_convert=True)))
                    break
        error = None
        for device, settings in [*preferred, (None, None)]:
            stream = None
            try:
                info = sd.query_devices(device, "output")
                channels = min(2, info["max_output_channels"])
                backend = apis[info["hostapi"]]["name"] if apis else "Default PortAudio host"
                stream = sd.OutputStream(
                    device=device, extra_settings=settings, samplerate=SAMPLE_RATE,
                    channels=channels, dtype="float32", blocksize=BLOCK,
                    latency="low", callback=self.callback,
                )
                stream.start()
                self.stream = stream
                self.backend = backend
                return
            except (sd.PortAudioError, ValueError) as exc:
                error = exc
                if stream is not None:
                    stream.close()
        raise RuntimeError(f"Could not start the default audio output. {error}")

    def callback(self, outdata, frames, _time_info, status):
        if status:
            self.xruns += 1
        output = self.engine.mix[:frames]
        self.engine.render(output)
        outdata[:] = output[:, None]

    def close(self):
        try:
            self.stream.abort()
        finally:
            self.stream.close()

