# AirBeat — Technical guide

## Windows quick start

1. Extract the full release into a writable folder. Install 64-bit Python 3.11 or newer with Tcl/Tk enabled. Python 3.12 is the CI target.
2. Run **setup_windows.bat**. It creates a local virtual environment, installs NumPy, pySerial and python-sounddevice, and adds the **AirBeat** shortcut to your Windows desktop. The instrument WAVs are bundled. Setup needs internet access for dependencies, and the app runs offline afterward.
3. Open **AirBeat** from the desktop or run **start_windows.bat**. For a hardware-free test, keep **Demo mode** enabled, select **Start audio**, and use the two hand sliders. Start with low app volume.
4. To use the sensors, upload [AirBeat.ino](../firmware/AirBeat/AirBeat.ino) in Arduino IDE with **Arduino Uno** and the correct COM port selected. Use the bundled V2 firmware for matrix output. Close Serial Monitor before connecting AirBeat.
5. In AirBeat, select **Refresh**, choose the Uno COM port, and select **Connect**, then **Start audio**. Connecting turns Demo mode off.

Windows shared WASAPI is preferred when available. The app falls back to the default PortAudio output. If your default output changes or the device disappears, restart the stream with **Start audio** when it becomes available again, or relaunch the app to pick up a different Windows default.

If you move the project folder, rerun **setup_windows.bat** to update the desktop shortcut. AirBeat uses the same Windows taskbar identity in the shortcut and running app.

## Play and record

- Select **Piano**, **Guitar**, **Violin**, **Flute**, or **Drums**. The left hand selects eight C major zones from C4 at the far end to C5 at the near end. Drums maps those zones to kick, snare, closed hi-hat, low tom, high tom, open hi-hat, ride, and crash in that order.
- Move the right hand to at least **23 cm** while it still returns a valid echo. Move it to **15 cm** or closer to strike. The selected sound at the moment of the strike plays once. Moving the left hand while holding a strike selects the next note. Move the right hand past the release threshold before striking again.
- Piano, Guitar and Drums keep their sampled decay. Violin and Flute sustain while held and fade on release. Two consecutive missed readings end a held tone. A fresh right-hand release is required after a right-sensor dropout, startup, reconnect, or stale serial data.
- **Volume** controls live sound and playback. **Calibrate sensors** adjusts the left-hand range (default 5–50 cm) and right-hand strike/release thresholds for the current session.
- Select **Record**, play, then select **Stop & save**. AirBeat auto-saves a unique 44.1 kHz, mono 16-bit WAV in the project's [recordings folder](#recording-files). Each take can last up to five minutes. **Play take** replays the current session's latest take. **Export WAV** saves a copy to a chosen path.

### Recording files

**Open folder** opens the project's recordings directory. WAVs include the instrument audio at the volume used while recording. Playback applies the current volume to the saved signal. Auto-save and export run in the background. If a write fails, the take stays available in memory for export. Closing normally waits for an active take to save. A process crash or power loss can lose a take that is still in memory.

## Hardware and serial protocol

Use the classic **5 V Uno** with common ground. Keep the existing sensor orientations and matrix wiring.

| Connection | Pins in order |
| --- | --- |
| Left HC-SR04 TRIG / ECHO | D4 / D5 |
| Right HC-SR04 TRIG / ECHO | D6 / D7 |
| Matrix rows, top to bottom | A0, A5, A4, A3, A2, A1 |
| Matrix columns, left to right | D3, D8, D9, D10, D11, D12 |

Each of the six active 1088BS rows has one 1 kΩ resistor. The matrix scans one column and at most three LEDs per slot. The outer rows and columns are unused. D0 and D1 remain available for the USB serial link. Both HC-SR04 modules use 5 V and common GND.

| Direction | Example at 115200 baud | Meaning |
| --- | --- | --- |
| Uno → desktop | **AB1,20.50,35.20** | Left and right distance in centimetres. A value of −1 means an invalid echo. |
| Desktop → Uno | **ABM,1,2,3,4,5,6** | Six independent column heights. The protocol supports 0–6, and the app sends 1–6 to keep the bottom row lit. |

Frames end in LF or CRLF. The desktop uses one full-duplex COM handle and sends the newest spectrum about 20 times per second. The firmware returns to all ones after 750 ms without a valid matrix frame. The desktop detects a stalled sensor stream after 380 ms. Opening or resetting an Uno can interrupt the stream while the board boots. The protocol has no reset announcement, so the app treats a sufficiently long gap as a fresh session and waits for a valid right-hand release. After USB removal, reconnect from the app.

The firmware timestamps echo edges with Uno pin-change interrupts and alternates sensors 60 ms apart. The nominal sensor pair interval is 120 ms, about 8.3 pairs/s. A full strike and release needs multiple readings. The application uses a 256-frame audio block (5.80 ms at 44.1 kHz) and uses a 4,096-frame window for the six FFT bands. FFT calculations, serial I/O, and WAV writing run outside the audio callback. The matrix reflects post-volume PCM for live notes and playback. At volume zero or silence, the bottom row is the only illuminated row.

## Verification

From the project folder after setup, run the device-independent suite.

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
~~~

To exercise the actual Windows audio device and Tk window, run the opt-in demo smoke test. It plays short instrument samples at 18% app volume and writes only temporary recordings.

~~~powershell
.\.venv\Scripts\python.exe tests\windows_smoke.py
~~~

Compile the firmware in Arduino IDE using **Arduino Uno**, or use Arduino CLI.

~~~powershell
arduino-cli core install arduino:avr@1.8.8
arduino-cli compile --warnings all --fqbn arduino:avr:uno firmware/AirBeat
~~~

See [test results and physical acceptance checks](../TEST_RESULTS.md) for measured Windows results, timing boundaries and remaining hardware verification. The release includes source, scripts and samples. See the [change log](../CHANGELOG.md) and [sample credits and license notices](../THIRD_PARTY_NOTICES.md).
