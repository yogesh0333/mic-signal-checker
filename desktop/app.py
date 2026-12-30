"""Local microphone monitor. Requires sounddevice and a system audio device."""
import array
import csv
import math
import queue
import sys
import threading
import time
import wave
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

import sounddevice as sd


def db(value):
    return max(-60.0, 20 * math.log10(max(value, 0.000001)))


def measure(raw):
    samples = array.array("h")
    samples.frombytes(raw)
    if sys.byteorder != "little":
        samples.byteswap()
    if not samples:
        return -60.0, -60.0, False, False
    peak = max(abs(x) for x in samples) / 32768
    rms = math.sqrt(sum(x * x for x in samples) / len(samples)) / 32768
    zero_run = longest = 0
    for x in samples:
        zero_run = zero_run + 1 if abs(x) <= 1 else 0
        longest = max(longest, zero_run)
    gap = longest >= len(samples) * 0.35 and db(rms) > -45
    return db(rms), db(peak), any(abs(x) >= 32440 for x in samples), gap


class Checker:
    def __init__(self, root):
        self.root = root
        root.title("Mic Signal Checker")
        root.geometry("580x510")
        root.minsize(480, 440)
        self.stream = None
        self.rate = 48000
        self.blocks = queue.Queue(maxsize=100)
        self.devices = []
        self.events = []
        self.started = 0
        self.session_time = ""
        self.last_state = ""
        self.recording = False
        self.sample = bytearray()
        self.sample_rate = 48000
        self.playing = False
        self.play_stop = threading.Event()
        self.overflows = 0
        self.closed = False
        self.current_state = "Waiting"
        self.always = tk.BooleanVar(value=True)
        root.attributes("-topmost", True)
        frame = ttk.Frame(root, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Mic Signal Checker", font=("TkDefaultFont", 20, "bold")).pack(anchor="w")
        ttk.Label(frame, text="Monitor your local mic alongside Zoom, OBS or other apps.").pack(anchor="w", pady=(4, 16))
        ttk.Label(frame, text="Input device").pack(anchor="w")
        self.device = ttk.Combobox(frame, state="readonly")
        self.device.pack(fill="x", pady=5)
        controls = ttk.Frame(frame)
        controls.pack(fill="x", pady=6)
        self.start_btn = ttk.Button(controls, text="Start monitoring", command=self.start)
        self.start_btn.pack(side="left")
        self.stop_btn = ttk.Button(controls, text="Stop", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=6)
        self.refresh_btn = ttk.Button(controls, text="Refresh devices", command=self.refresh)
        self.refresh_btn.pack(side="left")
        ttk.Checkbutton(frame, text="Keep window on top", variable=self.always,
                        command=lambda: root.attributes("-topmost", self.always.get())).pack(anchor="w", pady=6)
        self.status = tk.Label(frame, text="Waiting for microphone", anchor="w", padx=10, pady=10,
                               bg="#e4e7ec", fg="#263238", font=("TkDefaultFont", 12, "bold"))
        self.status.pack(fill="x", pady=8)
        self.level = ttk.Progressbar(frame, maximum=60)
        self.level.pack(fill="x")
        self.readout = ttk.Label(frame, text="RMS —     Peak —")
        self.readout.pack(anchor="w", pady=5)
        self.advice = ttk.Label(frame, text="Start monitoring and speak normally.", wraplength=520)
        self.advice.pack(anchor="w", pady=(0, 10))
        row = ttk.Frame(frame)
        row.pack(fill="x", pady=4)
        self.rec_btn = ttk.Button(row, text="Record sample", command=self.toggle_record, state="disabled")
        self.rec_btn.pack(side="left")
        self.play_btn = ttk.Button(row, text="Play", command=self.play, state="disabled")
        self.play_btn.pack(side="left", padx=5)
        self.save_btn = ttk.Button(row, text="Save WAV", command=self.save, state="disabled")
        self.save_btn.pack(side="left")
        self.report_btn = ttk.Button(frame, text="Export session report", command=self.report, state="disabled")
        self.report_btn.pack(anchor="w", pady=8)
        ttk.Label(frame, text="Checks local input only. Listen to your app's recording or stream for final output quality.",
                  wraplength=520).pack(anchor="w", pady=(4, 0))
        self.refresh()
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after(100, self.poll)

    def refresh(self):
        try:
            all_devices = sd.query_devices()
            self.devices = [(i, d) for i, d in enumerate(all_devices) if d["max_input_channels"] > 0]
            self.device["values"] = [f"{i}: {d['name']}" for i, d in self.devices]
            if self.devices:
                default = sd.default.device[0]
                self.device.current(next((j for j, (i, _) in enumerate(self.devices) if i == default), 0))
            else:
                self.device.set("")
        except Exception as exc:
            messagebox.showerror("Audio devices", str(exc))

    def callback(self, indata, frames, timing, flags):
        if flags:
            self.overflows += 1
        try:
            self.blocks.put_nowait(bytes(indata))
        except queue.Full:
            self.overflows += 1

    def start(self):
        index = self.device.current()
        if index < 0:
            messagebox.showerror("Microphone", "No input device selected.")
            return
        device_id, info = self.devices[index]
        try:
            self.rate = int(info["default_samplerate"])
            self.blocks = queue.Queue(maxsize=100)
            self.overflows = 0
            self.events = []
            self.last_state = ""
            self.started = time.monotonic()
            self.session_time = datetime.now().isoformat(timespec="seconds")
            self.stream = sd.RawInputStream(device=device_id, samplerate=self.rate, channels=1,
                                            dtype="int16", blocksize=max(1, self.rate // 10),
                                            callback=self.callback)
            self.stream.start()
        except Exception as exc:
            if self.stream:
                self.stream.close()
                self.stream = None
            messagebox.showerror("Cannot open microphone", str(exc))
            return
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.rec_btn.config(state="normal")
        self.report_btn.config(state="normal")
        self.device.config(state="disabled")
        self.refresh_btn.config(state="disabled")

    def poll(self):
        if self.closed:
            return
        if self.stream:
            latest = None
            while True:
                try:
                    raw = self.blocks.get_nowait()
                except queue.Empty:
                    break
                latest = measure(raw)
                if self.recording:
                    limit = self.sample_rate * 2 * 60
                    self.sample.extend(raw[:max(0, limit - len(self.sample))])
                    if len(self.sample) >= limit:
                        self.finish_record()
            if latest:
                rms, peak, clip, gap = latest
                if self.overflows:
                    state, color, hint = "Possible audio gap", "#ffe0a0", "Audio buffers overflowed. Check system load."
                elif clip:
                    state, color, hint = "Clipping", "#ffc0c5", "Lower microphone gain or move farther away."
                elif gap:
                    state, color, hint = "Possible audio gap", "#ffe0a0", "Listen to a sample. Natural pauses can also trigger this warning."
                elif rms < -52:
                    state, color, hint = "No clear input", "#ffc0c5", "Speak and check your mute and selected device."
                elif rms < -38:
                    state, color, hint = "Low input", "#ffe0a0", "Move closer or raise microphone gain."
                elif rms > -12:
                    state, color, hint = "High input", "#ffe0a0", "Lower gain to leave room for louder speech."
                else:
                    state, color, hint = "Healthy input level", "#b9edce", "Listen to a sample to assess clarity and noise."
                self.status.config(text=state, bg=color)
                self.advice.config(text=hint)
                self.level["value"] = rms + 60
                self.readout.config(text=f"RMS {rms:.1f} dBFS     Peak {peak:.1f} dBFS")
                if state != self.last_state:
                    self.events.append((round(time.monotonic() - self.started, 1), state, rms, peak))
                    self.last_state = state
        self.root.after(100, self.poll)

    def stop(self):
        if self.recording:
            self.finish_record()
        if self.stream:
            self.stream.stop()
            self.stream.close()
            self.stream = None
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.rec_btn.config(state="disabled")
        self.device.config(state="readonly")
        self.refresh_btn.config(state="normal")
        self.status.config(text="Monitoring stopped", bg="#e4e7ec")
        self.level["value"] = 0
        self.readout.config(text="RMS —     Peak —")

    def toggle_record(self):
        if self.recording:
            self.finish_record()
        elif self.stream:
            self.play_stop.set()
            self.sample = bytearray()
            self.sample_rate = self.rate
            self.recording = True
            self.rec_btn.config(text="Finish recording")
            self.play_btn.config(state="disabled")
            self.save_btn.config(state="disabled")

    def finish_record(self):
        self.recording = False
        self.rec_btn.config(text="Record sample")
        if self.sample:
            self.play_btn.config(state="normal")
            self.save_btn.config(state="normal")

    def play(self):
        if self.playing or not self.sample:
            return
        self.playing = True
        self.play_stop.clear()
        self.play_btn.config(state="disabled")
        data, rate = bytes(self.sample), self.sample_rate

        def run():
            error = None
            try:
                with sd.RawOutputStream(samplerate=rate, channels=1, dtype="int16") as output:
                    for pos in range(0, len(data), 8192):
                        if self.play_stop.is_set():
                            break
                        output.write(data[pos:pos + 8192])
            except Exception as exc:
                error = str(exc)
            def done():
                self.playing = False
                if not self.recording:
                    self.play_btn.config(state="normal")
                if error:
                    messagebox.showerror("Playback", error)
            if not self.closed:
                self.root.after(0, done)
        threading.Thread(target=run, daemon=True).start()

    def save(self):
        path = filedialog.asksaveasfilename(defaultextension=".wav", filetypes=[("WAV audio", "*.wav")])
        if path:
            try:
                with wave.open(path, "wb") as out:
                    out.setnchannels(1)
                    out.setsampwidth(2)
                    out.setframerate(self.sample_rate)
                    out.writeframes(self.sample)
            except OSError as exc:
                messagebox.showerror("Save recording", str(exc))

    def report(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV report", "*.csv")])
        if path:
            try:
                with open(path, "w", newline="", encoding="utf-8") as out:
                    writer = csv.writer(out)
                    writer.writerow(["session_started", self.session_time])
                    writer.writerow(["seconds_from_start", "status", "rms_dbfs", "peak_dbfs"])
                    writer.writerows(self.events)
            except OSError as exc:
                messagebox.showerror("Export report", str(exc))

    def close(self):
        self.closed = True
        self.play_stop.set()
        if self.stream:
            self.stream.stop()
            self.stream.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    Checker(root)
    root.mainloop()
