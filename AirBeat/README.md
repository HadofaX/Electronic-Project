# AirBeat | Music Without Touch

AirBeat is a touchless musical instrument that transforms hand movements into music using Arduino, ultrasonic sensors and Python.

The left hand selects a musical note, while the right hand triggers it. A 6×6 LED matrix visualizes the sound in real time.

## Features

- Five sampled instruments: piano, guitar, violin, flute and drums.
- Touchless note selection and sound triggering.
- Real-time FFT audio visualization on the app and LED matrix.
- WAV recording and playback.
- Windows desktop app with volume control, sensor calibration and demo mode.

## Hardware

- Arduino Uno (5 V)
- 2 × HC-SR04 ultrasonic sensors
- 1088BS 8×8 LED matrix (centered 6×6 active area)
- 6 × 1 kΩ resistors and jumper wires

| Connection | Arduino pins 
| --- | --- |
| Left sensor TRIG / ECHO | D4 / D5 |
| Right sensor TRIG / ECHO | D6 / D7 |
| Matrix rows (top to bottom) | A0, A5, A4, A3, A2, A1 |
| Matrix columns (left to right) | D3, D8, D9, D10, D11, D12 |

Power both sensors from 5 V and common GND. Each active matrix row uses a 1 kΩ resistor.

## Quick start (Windows)

1. Install 64-bit Python 3.11 or newer with Tcl/Tk, and Arduino IDE.
2. Run `setup_windows.bat` to install dependencies and create the desktop shortcut.
3. Upload [AirBeat.ino](firmware/AirBeat/AirBeat.ino) to the Arduino Uno. Close Serial Monitor afterward.
4. Open AirBeat from the desktop or run `start_windows.bat`.
5. Select the correct COM port, click **Connect**, then **Start audio**.

No hardware? Enable **Demo mode**, start audio and use the hand sliders.

## How to play

Move your left hand to select a note (C4–C5). Move your right hand within 15 cm to play it, then withdraw to at least 23 cm with a valid echo before the next strike. Changing the selected note during a strike prepares the next note. Adjust volume and calibration in the app.

## Technologies

Arduino (C++) · Python · Tkinter · NumPy · FFT · Serial communication

## 📸 Project Overview

![AirBeat Project](image/preview.jpg)

## 🎬 Project Demonstration

[![AirBeat demonstration video](demo/preview.jpg)](https://raw.githubusercontent.com/HadofaX/Electronic-Project/main/AirBeat/demo/AirBeat.mp4)

[▶ Watch or download the demonstration (MP4)](https://raw.githubusercontent.com/HadofaX/Electronic-Project/main/AirBeat/demo/AirBeat.mp4)

## Documentation

- [Technical guide](docs/TECHNICAL_GUIDE.md)
- [Test results](TEST_RESULTS.md) — 26 automated tests reported passing; physical acceptance measurements were still pending in the recorded test report.
- [Changelog](CHANGELOG.md)
- [Audio credits and third-party licenses](THIRD_PARTY_NOTICES.md)



**Hudaifa Alqatrawi** — Computer Engineering Student
