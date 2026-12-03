from pathlib import Path
import sys
import tempfile
import time
import tkinter as tk
from unittest.mock import patch
import wave

import numpy as np
import sounddevice as sd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app
from audio import BLOCK
from engine import BASELINE, INSTRUMENTS, SAMPLE_RATE

def run():
    with tempfile.TemporaryDirectory(prefix="airbeat-windows-smoke-") as folder:
        app.RECORDINGS = Path(folder)
        root = tk.Tk()
        ui = app.App(root)

        def until(condition, label, seconds=3):
            end = time.perf_counter() + seconds
            while time.perf_counter() < end:
                root.update()
                if condition():
                    return
                time.sleep(.003)
            raise AssertionError(f"Timed out: {label}")

        try:
            root.update()
            assert root.winfo_ismapped()
            assert ui.start_button.invoke() is not False
            until(lambda: ui.audio is not None and ui.audio.stream.active, "audio start")
            audio = ui.audio
            ui.volume.set(18)
            assert ui.demo.get()
            print(f"GUI {root.winfo_width()}x{root.winfo_height()}, Tk {root.tk.call('info', 'patchlevel')}")
            print(f"Output {audio.backend}, {audio.stream.channels} channels, "
                  f"{audio.stream.samplerate:g} Hz, {audio.stream.latency * 1000:.2f} ms reported latency, "
                  f"{BLOCK} frames per block, PortAudio {sd.get_portaudio_version()[1]}")
            ui.record_button.invoke()
            until(lambda: audio.engine.recorder.state()[1] > BLOCK, "recording PCM")
            onset_ms = []
            for instrument in INSTRUMENTS:
                ui.instrument_picker.set(instrument)
                ui.instrument_picker.event_generate("<<ComboboxSelected>>")
                ui.demo_right.set(35)
                until(lambda: ui.gestures.armed, f"arm {instrument}")
                until(lambda: np.max(np.abs(audio.engine.history.snapshot()[-BLOCK:])) < .001, "quiet")
                start = time.perf_counter()
                ui.demo_right.set(10)
                until(lambda: np.max(np.abs(audio.engine.history.snapshot()[-BLOCK:])) >= .003,
                      f"{instrument} live PCM")
                onset_ms.append((instrument, (time.perf_counter() - start) * 1000))
                until(lambda: ui.heights != BASELINE, f"{instrument} matrix")
                ui.demo_right.set(35)
                until(lambda: ui.gestures.armed, f"release {instrument}")
            ui.record_button.invoke()
            until(lambda: ui.saved_path is not None, "WAV autosave")
            with wave.open(str(ui.saved_path), "rb") as saved:
                assert saved.getparams()[:3] == (1, 2, SAMPLE_RATE)
                pcm = np.frombuffer(saved.readframes(saved.getnframes()), "<i2")
                assert np.count_nonzero(pcm) > SAMPLE_RATE // 10
            ui.play_button.invoke()
            until(lambda: audio.engine.playing, "playback started")
            until(lambda: ui.heights != BASELINE, "playback matrix")
            until(lambda: not audio.engine.playing, "playback completed", len(pcm) / SAMPLE_RATE + 2)
            ui.volume.set(0)
            until(lambda: ui.heights == BASELINE, "mute baseline")
            print(f"WAV {len(pcm)} frames, {np.count_nonzero(pcm)} nonzero, playback completed")
            print("Demo move to observed callback PCM at 0.003 full scale (single run, includes sample attack): "
                  + ", ".join(f"{name} {elapsed:.1f} ms" for name, elapsed in onset_ms))
            print(f"PortAudio callback status events: {audio.xruns}")
            until(lambda: not ui.record_button.instate(("disabled",)), "record enabled after playback")
            with patch.object(app, "autosave_wav", side_effect=PermissionError("test write failure")):
                ui.record_button.invoke()
                until(lambda: audio.engine.recorder.state()[1] > BLOCK, "second recording")
                ui.record_button.invoke()
                until(lambda: ui.unsaved and ui.save_job is None, "automatic save failed")
            assert ui.take is not None and len(ui.take) > BLOCK
            recovered = app.RECORDINGS / "Recovered.wav"
            with patch.object(app.filedialog, "asksaveasfilename", return_value=str(recovered)):
                ui.export_button.invoke()
                until(lambda: ui.saved_path == recovered and not ui.unsaved, "WAV recovery via export")
            print("An injected auto-save failure retained the take and Export WAV recovered it.")
            ui.record_button.invoke()
            until(lambda: audio.engine.recorder.state()[1] > BLOCK, "third recording")
            ui.close()
            end = time.monotonic() + 3
            while time.monotonic() < end and len(list(app.RECORDINGS.glob("*.wav"))) < 3:
                root.update()
                time.sleep(.003)
            assert len(list(app.RECORDINGS.glob("*.wav"))) == 3
            deadline = time.monotonic() + 2
            while time.monotonic() < deadline:
                root.update()
                try:
                    if not root.winfo_exists():
                        break
                except tk.TclError:
                    break
                time.sleep(.003)
            assert audio.stream.closed
            print("Closing the window waited for the active take to save and closed the output stream.")
        finally:
            if ui.audio is not None and not ui.audio.stream.closed:
                ui.audio.close()
            ui.disk.shutdown(wait=True)

if __name__ == "__main__":
    run()

