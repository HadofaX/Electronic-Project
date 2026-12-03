# AirBeat changelog

## 2.0.0-rc.1 · 2026-12-02

- Replaced synthesized timbres with 29 CC0 recordings for Piano, Guitar, Violin, Flute and eight drum sounds. Tuned the sample roots to the played C4–C5 pitches, reduced flute pre-attack silence, and added phase-aligned sustain loops with note-off fades.
- Mapped the left hand to eight stable C major zones and the right hand to one strike per near/release cycle, with retriggers, configurable distances, invalid echo handling and stale or reconnect disarming.
- Rebuilt the Windows interface around connection, instrument, note and trigger activity, volume, live output spectrum, calibration, demo mode and recording.
- Integrated FFT-driven six-column matrix heights using the actual live and playback audio. Volume zero and silence display the fixed bottom row.
- Kept the Uno pin assignments and AB1/ABM protocol. Added interrupt-timed ultrasonic edges, bounded frame parsing and a 750 ms matrix fallback.
- Added background WAV auto-save and atomic export, playback through the same volume and spectrum path, recovery after file-write errors and normal-exit save handling.
- Updated Windows setup and launch scripts. Added sample credits, Windows and firmware verification, and a GitHub Actions workflow for Python tests and Uno compilation.
- Added a custom AirBeat icon with vector, PNG and multi-resolution ICO assets. The Windows app and installer-created desktop shortcut share the dedicated taskbar identity.

## 1.1 baseline

- Included three synthesized timbres, pitch and volume gestures, live waveform, demo mode, and WAV capture. This was the application baseline for 2.0.

