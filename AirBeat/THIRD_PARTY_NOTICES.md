# AirBeat credits and license notices

AirBeat source, firmware and documentation are copyright © 2026 Hudaifa Alqatrawi. Source licensing remains with the copyright holder. The instrument recordings bundled with AirBeat carry the CC0 dedication below.

## Audio assets

All 29 files under **assets/samples** come from recorded performances dedicated under CC0 1.0. AirBeat selected and renamed individual samples, averaged channels to mono where needed, removed DC offset, trimmed leading and trailing material, adjusted peak levels and converted them to 44.1 kHz 16-bit PCM. Drum recordings were resampled from 48 kHz. AirBeat pitches nearby samples and crossfades the looped portions of the violin and flute at load time. See the [included CC0 1.0 legal text](assets/samples/CC0-1.0.txt).

| AirBeat instrument | Original recordings and credit |
| --- | --- |
| Piano | Versilian Studios LLC, Kawai Grand Piano player-position sustain recordings from the Versilian Community Sample Library. [VCSL source and CC0 license](https://github.com/sgossner/VCSL/tree/c1ea7bcc3c7309650ab0da9d15c9cd1fbc4a4c7e) |
| Guitar | Roberto for the FreePats project, Spanish Classical Guitar, version 2019-06-18. [FreePats source and CC0 notice](https://freepats.zenvoid.org/Guitar/acoustic-guitar.html) |
| Violin and Flute | Versilian Studios, VSCO 2 Community Edition, solo violin arco vibrato and flute non-vibrato sustains. [VSCO 2 CE source and CC0 license](https://github.com/sgossner/VSCO-2-CE/tree/440300901dfe9275fd84e0b7763af1f8443ae62e) |
| Drums | Versilian Studios and Karoryfer Samples, Virtuosity Drums, performed by Austin McMahon at Virtuosity Musical Instruments. AirBeat uses overhead microphone recordings. [Virtuosity Drums source and CC0 license](https://github.com/sfzinstruments/virtuosity_drums/tree/9f04cf9a734527edfbb0a4eee1f674e45bbf71bc) |

### Sample selection

Melodic WAV filenames identify the measured MIDI root. Source note naming varies by library.

| Folder | Bundled roots → source filename pattern |
| --- | --- |
| piano | 60, 64, 66, 68, 72 → **GPiano_sus_{C3,E3,F#3,G#3,C4}_v2_rr1_Player.wav** in **Grand Piano, Kawai/Sustains** |
| guitar | 60, 62, 64, 65, 67, 69, 71, 72 → **{C4,D4,E4,F4,G4,A4,B4,C5}.flac** in the FreePats SFZ+FLAC archive |
| violin | 60, 64, 67, 72 → **LLVln_ArcoVib_{C4,E4,G4,C5}_f.wav** in **Solo Violin/Arco Vib** |
| flute | 60, 64, 69, 72 → **LDFlute_susNV_{C3,E3,A3,C4}_v1_1.wav** in **Flute/susNV** |

| Drums WAV | Source under Virtuosity Drums **Samples/oh** |
| --- | --- |
| 0 | **kick/oh_kick_snon_vl3_rr1.flac** |
| 1 | **snare/oh_snare_center_vl12.flac** |
| 2 | **hh/oh_hh_closed_vl3_rr1.flac** |
| 3 | **ltom/oh_ltom_center_vl11.flac** |
| 4 | **htom/oh_htom_center_vl11.flac** |
| 5 | **hh/oh_hh_open_vl3_rr1.flac** |
| 6 | **ride/oh_ride_ride_vl3_rr1.flac** |
| 7 | **crash/oh_crash_crash_vl3_rr1.flac** |

## Runtime dependencies

- NumPy uses the BSD 3-Clause license and ships additional component notices in its wheels. [NumPy licenses](https://numpy.org/doc/stable/license.html)
- pySerial uses the BSD 3-Clause license. [pySerial license](https://github.com/pyserial/pyserial/blob/master/LICENSE.txt)
- python-sounddevice uses the MIT license. Its Windows wheels supply the PortAudio DLL used for sound output. [python-sounddevice license](https://github.com/spatialaudio/python-sounddevice/blob/master/LICENSE) and [PortAudio license](https://github.com/PortAudio/portaudio/blob/master/LICENSE.txt)

