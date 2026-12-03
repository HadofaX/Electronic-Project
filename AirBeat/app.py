"""AirBeat 2.0 desktop instrument by Hudaifa Alqatrawi."""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import wave

from serial.tools import list_ports

from audio import AudioOutput, LiveControl, autosave_wav, load_bank, write_wav
from engine import BASELINE, DRUMS, INSTRUMENTS, NOTES, SAMPLE_RATE, STALE_SECONDS, Calibration, Gestures, Spectrum
from serial_link import SerialLink


RECORDINGS = Path(__file__).resolve().parent / "recordings"
ICONS = Path(__file__).resolve().parent / "assets"
APP_USER_MODEL_ID = "HudaifaAlqatrawi.AirBeat"

BG = "#10151F"
PANEL = "#192230"
FIELD = "#263449"
BORDER = "#304158"
TEXT = "#F1F5FB"
MUTED = "#A7B6CB"
MINT = "#71E6BE"
AMBER = "#FFD082"


class App:
    def __init__(self, root):
        self.root = root
        self.link = None
        self.audio = None
        self.bank = None
        self.gestures = Gestures()
        self.spectrum = Spectrum()
        self.epoch = 0
        self.next_spectrum = 0.0
        self.disk = ThreadPoolExecutor(max_workers=1, thread_name_prefix="AirBeat WAV")
        self.save_job = None
        self.take = None
        self.saved_path = None
        self.unsaved = False
        self.close_requested = False
        self.was_playing = False
        self.calibration_window = None
        self.serial_message = ""
        self.distances = (-1, -1)

        root.title("AirBeat 2.0")
        if os.name == "nt":
            icon = str(ICONS / "icon.ico")
            root.iconbitmap(default=icon)  # Default for other toplevel windows.
            root.iconbitmap(icon)
        else:
            root.iconphoto(True, tk.PhotoImage(master=root, file=str(ICONS / "icon.png")))
        root.geometry("1000x670")
        root.minsize(850, 625)
        root.configure(background=BG)
        self.style()
        self.demo = tk.BooleanVar(value=True)
        self.instrument = tk.StringVar(value="Piano")
        self.volume = tk.DoubleVar(value=80)
        self.demo_left = tk.DoubleVar(value=28)
        self.demo_right = tk.DoubleVar(value=32)
        self.build()
        self.refresh_ports()
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.tick()

    def style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10))
        style.configure("TFrame", background=BG)
        style.configure("Card.TFrame", background=PANEL)
        style.configure("TLabel", background=BG, foreground=TEXT)
        style.configure("Card.TLabel", background=PANEL, foreground=TEXT)
        style.configure("Sub.TLabel", foreground=MUTED)
        style.configure("CardSub.TLabel", background=PANEL, foreground=MUTED)
        style.configure("Note.TLabel", background=PANEL, foreground=MINT, font=("Segoe UI", 37, "bold"))
        style.configure("Title.TLabel", foreground=MINT, font=("Segoe UI", 28, "bold"))
        style.configure("Section.TLabel", background=PANEL, foreground=TEXT, font=("Segoe UI", 13, "bold"))
        style.configure("TButton", padding=(10, 6), background=FIELD, foreground=TEXT, bordercolor=BORDER)
        style.map("TButton", background=[("active", BORDER)], foreground=[("disabled", "#77869A")])
        style.configure("Accent.TButton", background=MINT, foreground=BG, bordercolor=MINT)
        style.map("Accent.TButton", background=[("disabled", FIELD), ("active", "#93F3D3")],
                  foreground=[("disabled", MUTED)])
        style.configure("TCombobox", padding=5, fieldbackground=FIELD, background=FIELD,
                        foreground=TEXT, arrowcolor=MINT, bordercolor=BORDER)
        style.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", TEXT)],
                  selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", TEXT)])
        style.configure("TEntry", padding=4, fieldbackground=FIELD, foreground=TEXT, insertcolor=TEXT)
        style.configure("TCheckbutton", background=BG, foreground=TEXT, indicatorcolor=FIELD)
        style.map("TCheckbutton", background=[("active", BG)], indicatorcolor=[("selected", MINT)])
        style.configure("Horizontal.TScale", background=FIELD, troughcolor=BG, bordercolor=BORDER)
        self.root.option_add("*TCombobox*Listbox.background", FIELD)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", MINT)
        self.root.option_add("*TCombobox*Listbox.selectForeground", BG)

    def build(self):
        main = ttk.Frame(self.root, padding=(26, 17, 26, 18))
        main.pack(fill="both", expand=True)

        header = ttk.Frame(main)
        header.pack(fill="x", pady=(0, 13))
        ttk.Label(header, text="AirBeat", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="2.0", style="Sub.TLabel").pack(side="left", anchor="s", padx=10, pady=6)
        ttk.Label(header, text="Hudaifa Alqatrawi", style="Sub.TLabel").pack(side="right", anchor="s", pady=6)

        connection = ttk.Frame(main)
        connection.pack(fill="x")
        self.port = ttk.Combobox(connection, width=11, state="readonly")
        self.port.pack(side="left")
        self.port.set("")
        ttk.Button(connection, text="Refresh", command=self.refresh_ports).pack(side="left", padx=5)
        self.connect_button = ttk.Button(connection, text="Connect", command=self.connect)
        self.connect_button.pack(side="left")
        ttk.Checkbutton(connection, text="Demo mode", variable=self.demo, command=self.change_demo).pack(side="left", padx=12)
        self.start_button = ttk.Button(connection, text="Start audio", style="Accent.TButton", command=self.start_audio)
        self.start_button.pack(side="right")
        self.connection = ttk.Label(main, style="Sub.TLabel")
        self.connection.pack(anchor="w", fill="x", pady=(6, 12))

        stage = ttk.Frame(main)
        stage.pack(fill="both", expand=True)
        stage.columnconfigure(0, weight=1, uniform="stage")
        stage.columnconfigure(1, weight=1, uniform="stage")
        stage.rowconfigure(0, weight=1)
        performance = ttk.Frame(stage, style="Card.TFrame", padding=16)
        performance.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        visual = ttk.Frame(stage, style="Card.TFrame", padding=16)
        visual.grid(row=0, column=1, sticky="nsew", padx=(7, 0))

        options = ttk.Frame(performance, style="Card.TFrame")
        options.pack(fill="x")
        ttk.Label(options, text="Instrument", style="Section.TLabel").pack(side="left")
        self.instrument_picker = ttk.Combobox(options, textvariable=self.instrument, values=INSTRUMENTS,
                                              state="readonly", width=11)
        self.instrument_picker.pack(side="right")
        self.instrument_picker.bind("<<ComboboxSelected>>", lambda _event: self.reset_input())

        note_row = ttk.Frame(performance, style="Card.TFrame")
        note_row.pack(fill="x", pady=(9, 0))
        self.note = ttk.Label(note_row, style="Note.TLabel", text="—")
        self.note.pack(side="left")
        self.trigger = ttk.Label(note_row, style="CardSub.TLabel", text="Release to arm")
        self.trigger.pack(side="right")
        self.readings = ttk.Label(performance, style="CardSub.TLabel")
        self.readings.pack(anchor="w", pady=(0, 5))

        volume_row = ttk.Frame(performance, style="Card.TFrame")
        volume_row.pack(fill="x", pady=(2, 5))
        ttk.Label(volume_row, text="Volume", style="Card.TLabel", width=10).pack(side="left")
        self.volume_label = ttk.Label(volume_row, text="80%", style="CardSub.TLabel", width=5, anchor="e")
        self.volume_label.pack(side="right")
        ttk.Scale(volume_row, from_=0, to=100, variable=self.volume).pack(side="left", fill="x", expand=True)

        ttk.Button(performance, text="Calibrate sensors", command=self.calibrate).pack(anchor="w", pady=(5, 0))
        self.demo_panel = ttk.Frame(performance, style="Card.TFrame")
        self.demo_left_scale = self.demo_slider("Left hand", self.demo_left)
        self.demo_right_scale = self.demo_slider("Right hand", self.demo_right)
        self.configure_demo_sliders()
        self.show_demo_panel()

        ttk.Label(visual, text="Output spectrum", style="Section.TLabel").pack(anchor="w")
        self.canvas = tk.Canvas(visual, bg=PANEL, height=178, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, pady=(3, 1))
        self.heights = BASELINE
        self.canvas.bind("<Configure>", lambda _event: self.draw_matrix(self.heights))

        take_panel = ttk.Frame(main, style="Card.TFrame", padding=(16, 11))
        take_panel.pack(fill="x", pady=(12, 0))
        take_bar = ttk.Frame(take_panel, style="Card.TFrame")
        take_bar.pack(fill="x")
        ttk.Label(take_bar, text="Recording", style="Section.TLabel").pack(side="left", padx=(0, 14))
        self.record_button = ttk.Button(take_bar, text="Record", style="Accent.TButton", command=self.record)
        self.record_button.pack(side="left")
        self.play_button = ttk.Button(take_bar, text="Play take", command=self.play)
        self.play_button.pack(side="left", padx=5)
        self.export_button = ttk.Button(take_bar, text="Export WAV", command=self.export)
        self.export_button.pack(side="left")
        ttk.Button(take_bar, text="Open folder", command=self.open_folder).pack(side="right")
        self.take_status = ttk.Label(take_panel, text="WAV saves automatically when recording stops.", style="CardSub.TLabel")
        self.take_status.pack(anchor="w", fill="x", pady=(7, 0))

    def demo_slider(self, label, variable):
        row = ttk.Frame(self.demo_panel, style="Card.TFrame")
        row.pack(fill="x", pady=2)
        ttk.Label(row, text=label, style="CardSub.TLabel", width=10).pack(side="left")
        slider = ttk.Scale(row, from_=2, variable=variable)
        slider.pack(side="left", fill="x", expand=True)
        return slider

    def configure_demo_sliders(self):
        config = self.gestures.calibration
        self.demo_left_scale.configure(to=min(100, config.left_far + 5))
        self.demo_right_scale.configure(to=min(100, max(config.release + 8, 40)))
        self.demo_left.set((config.left_near + config.left_far) / 2)
        self.demo_right.set(min(100, config.release + 6))

    def show_demo_panel(self):
        if self.demo.get():
            self.demo_panel.pack(fill="x", pady=(8, 0))
        else:
            self.demo_panel.pack_forget()

    def reset_input(self):
        self.gestures.reset()
        self.distances = (-1, -1)
        self.epoch += 1

    def change_demo(self):
        self.reset_input()
        self.show_demo_panel()
        self.serial_message = ""

    def refresh_ports(self):
        try:
            ports = sorted(port.device for port in list_ports.comports())
        except OSError as exc:
            self.serial_message = f"Could not enumerate COM ports. {exc}"
            return
        self.port["values"] = ports
        if not self.link and self.port.get() not in ports:
            self.port.set(ports[0] if ports else "")

    def connect(self):
        if self.link:
            self.link.request_close()
            self.reset_input()
        elif self.port.get():
            self.link = SerialLink(self.port.get())
            self.demo.set(False)
            self.change_demo()
        else:
            self.serial_message = "Select a COM port. Use Demo mode without a board."

    def calibrate(self):
        if self.calibration_window:
            self.calibration_window.lift()
            return
        window = tk.Toplevel(self.root)
        self.calibration_window = window
        window.title("Sensor calibration")
        window.configure(bg=BG)
        window.transient(self.root)
        window.resizable(False, False)
        frame = ttk.Frame(window, padding=16)
        frame.pack(fill="both", expand=True)
        config = self.gestures.calibration
        entries = []
        for row, (label, value) in enumerate((
            ("Left near (cm)", config.left_near), ("Left far (cm)", config.left_far),
            ("Right strike (cm)", config.strike), ("Right release (cm)", config.release),
        )):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", padx=(0, 20), pady=3)
            entry = ttk.Entry(frame, width=8)
            entry.insert(0, f"{value:g}")
            entry.grid(row=row, column=1, pady=3)
            entries.append(entry)
        status = ttk.Label(frame, style="Sub.TLabel", wraplength=265)
        status.grid(row=4, columnspan=2, sticky="w", pady=(4, 2))

        def dismiss():
            self.calibration_window = None
            window.destroy()

        def apply():
            try:
                values = [float(entry.get()) for entry in entries]
            except ValueError:
                status.configure(text="Enter four distances in centimetres.")
                return
            try:
                self.gestures.calibration = Calibration(*values)
            except ValueError as exc:
                status.configure(text=str(exc))
                return
            self.reset_input()
            self.configure_demo_sliders()
            dismiss()

        ttk.Button(frame, text="Apply", style="Accent.TButton", command=apply).grid(row=5, column=1, sticky="e")
        window.protocol("WM_DELETE_WINDOW", dismiss)
        window.bind("<Escape>", lambda _event: dismiss())
        window.bind("<Return>", lambda _event: apply())
        entries[0].focus_set()

    def start_audio(self):
        if self.audio is not None:
            return True
        try:
            if self.bank is None:
                self.bank = load_bank()
            self.audio = AudioOutput(self.bank)
        except (RuntimeError, OSError, ValueError, wave.Error) as exc:
            messagebox.showerror("AirBeat audio", str(exc), parent=self.root)
            return False
        self.reset_input()
        return True

    def draw_matrix(self, heights):
        self.heights = heights
        canvas = self.canvas
        w, h = canvas.winfo_width(), canvas.winfo_height()
        if w < 40 or h < 45:
            return
        canvas.delete("all")
        grid_w = min(w - 12, 362)
        col_w = grid_w / 6
        step_y = min(30, (h - 31) / 6)
        grid_x = (w - grid_w) / 2
        bottom = (h - 16 + step_y * 6) / 2
        for col, height in enumerate(heights):
            x = grid_x + col_w * (col + 0.5)
            pad = min(22, col_w * 0.37)
            for row in range(6):
                y = bottom - (row + 1) * step_y
                color = MINT if row < height else FIELD
                canvas.create_rectangle(x - pad, y + 2, x + pad, y + step_y - 3, fill=color, width=0)
        canvas.create_text(grid_x + 3, bottom + 11, text="45 Hz", fill=MUTED, anchor="w", font=("Segoe UI", 9))
        canvas.create_text(grid_x + grid_w - 3, bottom + 11, text="12 kHz", fill=MUTED, anchor="e", font=("Segoe UI", 9))

    def poll_input(self, now):
        if self.gestures.expire(now):
            self.reset_input()
        state = self.serial_message or "Arduino disconnected"
        link = self.link
        if link:
            if link.finished.is_set():
                self.link = None
                self.serial_message = f"Serial disconnected. {link.error}" if link.error else "Arduino disconnected"
                self.reset_input()
                state = self.serial_message
            elif link.stopping.is_set():
                state = "Disconnecting"
            else:
                if link.latest_at is None:
                    state = f"{link.name} · Waiting for UNO data" if link.opened else f"Opening {link.name}"
                elif now - link.latest_at >= STALE_SECONDS:
                    state = f"{link.name} · Sensor data stale"
                else:
                    state = f"{link.name} · UNO connected"
                for stamp, left, right in link.drain():
                    if not self.demo.get() and now - stamp < STALE_SECONDS:
                        self.distances = (left, right)
                        if self.gestures.update(left, right, stamp):
                            self.epoch += 1
        if self.demo.get():
            self.distances = (self.demo_left.get(), self.demo_right.get())
            self.gestures.update(*self.distances, now)
            state = "Demo mode" if not link else f"Demo mode  ·  {state}"
        self.connection.configure(text=state)
        self.port.configure(state="disabled" if self.link else "readonly")
        if self.link and self.link.stopping.is_set():
            self.connect_button.configure(text="Disconnecting", state="disabled")
        else:
            self.connect_button.configure(text="Disconnect" if self.link else "Connect", state="normal")

    def tick(self):
        now = time.monotonic()
        if self.audio and not self.audio.stream.active:
            self.finish_record()
            self.audio.close()
            self.audio = None
            self.reset_input()
            self.take_status.configure(text="Audio device stopped. Select Start audio to reconnect.")
        engine = self.audio.engine if self.audio else None
        playing = engine is not None and engine.playing
        if self.was_playing and not playing:
            if engine:
                engine.play(None)
            self.reset_input()
        self.was_playing = playing
        self.poll_input(now)
        g = self.gestures
        instrument = self.instrument.get()
        labels = DRUMS if instrument == "Drums" else NOTES
        self.note.configure(text=labels[g.zone] if g.zone is not None else "—")
        trigger_text, color = ("Release to arm", MUTED)
        if g.pressed:
            trigger_text, color = ("Triggered", MINT) if g.struck_zone is not None else ("Hand held", AMBER)
        elif g.armed:
            trigger_text, color = ("Ready to strike", MINT)
        self.trigger.configure(text=trigger_text, foreground=color)
        left, right = (f"{cm:.1f} cm" if cm >= 2 else "—" for cm in self.distances)
        self.readings.configure(text=f"Left  {left}     Right  {right}")
        volume = round(self.volume.get())
        self.volume_label.configure(text=f"{volume}%")
        self.start_button.configure(text="Audio active" if engine else "Start audio",
                                    state="disabled" if engine else "normal")
        active = False
        if engine:
            key = None
            if g.struck_zone is not None and not (playing or self.close_requested):
                key = (instrument, g.struck_zone)
            deadline = None if self.demo.get() or g.last_frame is None else g.last_frame + STALE_SECONDS
            engine.control = LiveControl(self.epoch, g.strike_id, key, volume / 100, deadline)
            active, frames = engine.recorder.state()
            if active:
                self.take_status.configure(text=f"Recording  ·  {frames / SAMPLE_RATE:.1f} s of 300 s")
                if frames >= engine.recorder.capacity:
                    self.finish_record()
                    active = False
        if now >= self.next_spectrum:
            snapshot = engine.history.snapshot() if engine and volume else None
            heights = self.spectrum.update(snapshot, now)
            if heights != self.heights:
                self.draw_matrix(heights)
            if self.link:
                self.link.update_matrix(heights, now)
            self.next_spectrum = now + 0.05

        self.poll_save()
        has_take = self.take is not None
        blocked = self.close_requested or self.save_job is not None
        self.record_button.configure(text="Stop & save" if active else "Record",
                                     state="disabled" if blocked or playing else "normal")
        self.play_button.configure(text="Stop playback" if playing else "Play take",
                                   state="normal" if has_take and not active and not self.close_requested else "disabled")
        self.export_button.configure(state="normal" if has_take and not active and not blocked else "disabled")
        if self.close_requested and self.save_job is None:
            self.close_requested = False
            if self.complete_close():
                return
        self.root.after(15, self.tick)

    def record(self):
        if self.save_job or self.close_requested or not self.start_audio():
            return
        engine = self.audio.engine
        if engine.recorder.state()[0]:
            self.finish_record()
        elif not engine.playing:
            if self.unsaved and not messagebox.askyesno(
                "Unsaved take", "Discard the previous unsaved recording and start a new take?", parent=self.root
            ):
                return
            try:
                engine.recorder.start()
            except MemoryError:
                self.take_status.configure(text="Not enough memory to start recording.")
                return

    def finish_record(self):
        if not self.audio or not self.audio.engine.recorder.state()[0]:
            return
        take = self.audio.engine.recorder.stop()
        if len(take) == 0:
            self.take_status.configure(text="No audio frames captured. Try recording again.")
            return
        self.take = take
        self.saved_path = None
        self.unsaved = True
        self.save_job = self.disk.submit(autosave_wav, RECORDINGS, take)
        self.take_status.configure(text="Saving WAV…")

    def poll_save(self):
        if self.save_job is None or not self.save_job.done():
            return
        job, self.save_job = self.save_job, None
        try:
            self.saved_path = job.result()
        except (OSError, ValueError, wave.Error) as exc:
            self.close_requested = False
            detail = getattr(exc, "strerror", None) or str(exc)
            self.take_status.configure(text=f"WAV save failed. {detail}. The take is available under Export WAV.")
        else:
            self.unsaved = False
            self.take_status.configure(text=f"Saved {len(self.take) / SAMPLE_RATE:.1f} s  ·  {self.saved_path.name}")

    def play(self):
        if self.take is None or not self.start_audio() or self.audio.engine.recorder.state()[0]:
            return
        engine = self.audio.engine
        self.reset_input()
        engine.play(None if engine.playing else self.take)
        self.was_playing = engine.playing

    def export(self):
        if self.take is None or self.save_job is not None:
            return False
        path = filedialog.asksaveasfilename(
            parent=self.root, defaultextension=".wav", filetypes=[("WAV audio", "*.wav")],
            initialfile=self.saved_path.name if self.saved_path else "AirBeat.wav",
        )
        if not path:
            return False
        self.save_job = self.disk.submit(write_wav, path, self.take)
        self.take_status.configure(text="Exporting WAV…")
        return True

    def open_folder(self):
        try:
            RECORDINGS.mkdir(parents=True, exist_ok=True)
            if os.name == "nt":
                os.startfile(RECORDINGS)
            else:
                messagebox.showinfo("Recordings", str(RECORDINGS), parent=self.root)
        except OSError as exc:
            messagebox.showerror("Recordings", str(exc), parent=self.root)

    def close(self):
        if not self.close_requested:
            self.finish_record()
            if self.audio and self.audio.engine.playing:
                self.audio.engine.play(None)
            self.reset_input()
            self.close_requested = True

    def complete_close(self):
        if self.unsaved:
            choice = messagebox.askyesnocancel(
                "Unsaved take", "Export the unsaved recording before closing?", parent=self.root
            )
            if choice is None:
                return False
            if choice:
                self.close_requested = self.export()
                return False
        if self.link:
            self.link.close()
        try:
            if self.audio:
                self.audio.close()
        finally:
            self.disk.shutdown(wait=False)
            self.root.destroy()
        return True


def main():
    if os.name == "nt":
        import ctypes

        set_app_id = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        set_app_id.argtypes = (ctypes.c_wchar_p,)
        set_app_id.restype = ctypes.HRESULT
        set_app_id(APP_USER_MODEL_ID)
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()

