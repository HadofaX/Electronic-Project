# AirBeat 2.0.0-rc.1 test results

**Run date** 2026-12-01  
**Desktop** Windows 11 build 26200, Python 3.15.0 x64, Tk 9.0.4, NumPy 2.5.5, pySerial 3.5 and python-sounddevice 0.5.6  
**Firmware** Arduino CLI 1.6.0, Arduino AVR Boards 1.8.8

| Check | Result |
| --- | --- |
| Python automated suite | 26 passed. Covers boot and reconnect arming, repeated strikes, calibration, missed and stale readings, note stability, serial framing, disconnect, FFT output and silence, 40 playable zones, melodic pitches, note-off, recorded and replayed PCM, atomic export and failure recovery. |
| Native firmware frame test | Passed using MSVC with warnings treated as errors. Exercises fragmented LF/CRLF input, six independent heights including zero, malformed and overflowing input, the 750 ms fallback, and timer rollover. |
| Arduino Uno compile | Passed. 4,018 bytes of flash and 273 bytes of global SRAM. With all warnings enabled, the compiler reported unused parameters in the upstream AVR core. |
| Windows setup and launch | Passed from an extracted ZIP in a path containing spaces. The installer created a fresh virtual environment and verified all 40 playable zones. **pip check** reported no dependency conflicts. The launch script opened the AirBeat window and the normal close handler exited cleanly. |
| Windows GUI and audio smoke | Passed in a real Tk window with the default Windows WASAPI speaker endpoint. Exercised demo gestures for all five instruments, live and playback spectra, mute, playback to completion, injected auto-save failure and export recovery, and waiting for an active recording to save on normal close. One take contained 18,176 PCM frames, 15,103 of them nonzero. There were zero PortAudio callback status events in this run. |
| Physical hardware | Pending. The Windows port list contained Bluetooth serial endpoints. A wired Uno, ultrasonic sensors, and LED matrix were unavailable for this run. |

## Timing measurements

- At 44.1 kHz, the 256-frame audio block allows 5.805 ms. In a 600-block offline run with eight voices, active capture and audio-history writes, each render took 0.018 ms median and 0.033 ms at the 95th percentile. The per-update FFT and snapshot took 0.065 ms median and 0.109 ms at the 95th percentile.
- The tested WASAPI endpoint reported 23.49 ms output latency. In one desktop demo run, changing the right-hand control to detecting the first callback block with a peak above 0.003 full scale took 21.9 ms for Piano, 33.9 ms for Guitar, 15.7 ms for Violin, 21.1 ms for Flute, and 13.1 ms for Drums. This includes the instrument attack and desktop polling. Times vary with the sample, device and host load.
- The Uno schedules 60 ms between pings and about 120 ms per sensor pair. The desktop results measure software PCM and device-reported latency. Acoustic output and physical gesture-to-sound latency still need measurement on the assembled device.

## Windows icon verification · 2026-12-02

- Windows loaded all ten ICO resolutions from 16×16 through 256×256. The Tk window supplied native 16×16 and 32×32 icons, and the app set its dedicated AppUserModelID before creating the window.
- The Windows desktop shortcut was created and its stored icon and AppUserModelID matched the app. All 26 automated tests and the Windows audio and recording smoke test passed after icon integration.

## Physical acceptance checklist

1. Upload the sketch to the assembled Uno. At 115200 baud, move one hand at a time and confirm the correct **AB1** field changes. Check for cross-talk, valid release readings and **-1** on invalid echoes, then close Serial Monitor.
2. In AirBeat, connect to the Uno. Hold the right hand close during connect, reset and reconnect. Verify silence until a valid release, then check repeat strikes, stable left zones, sustained note-off and USB removal while sustaining.
3. Verify all six matrix columns align with the app spectrum. Confirm the bottom row stays lit on idle and mute. Disconnect the desktop while columns are raised and verify firmware returns to the bottom row within the 750 ms frame timeout. Check stability and brightness with both sensors active.
4. Measure physical gesture-to-sound latency and release behaviour on the assembled hardware, and listen to a saved take and playback through the intended output device.

