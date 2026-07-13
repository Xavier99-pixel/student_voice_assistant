"""Small desktop UI for Astra Academic Assistant."""

from __future__ import annotations

from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import ttk
import math

from assistant import VoiceAssistant
from voice_profile import VoiceTrainer, delete_voice_profile, profile_exists


class VoiceSurface(tk.Canvas):
    def __init__(self, master, **kwargs):
        super().__init__(master, width=360, height=170, highlightthickness=0, **kwargs)
        self.active = False
        self.phase = 0
        self.after(80, self._animate)

    def set_active(self, active: bool) -> None:
        self.active = active

    def _animate(self) -> None:
        self.delete("all")
        width = int(self["width"])
        height = int(self["height"])
        self.create_rectangle(0, 0, width, height, fill="#0b1020", outline="")

        colors = ["#61dafb", "#9b8cff", "#ff7ab6", "#73f7a9"]
        center_y = height // 2
        amplitude = 28 if self.active else 12
        speed = 0.34 if self.active else 0.12

        for index, color in enumerate(colors):
            points = []
            for x in range(20, width - 20, 8):
                offset = (x * 0.035) + self.phase + index * 0.9
                y = center_y + int(amplitude * math.sin(offset))
                points.extend([x, y])
            self.create_line(points, fill=color, width=3, smooth=True, capstyle=tk.ROUND)

        glow = 32 if self.active else 16
        self.create_oval(
            width // 2 - glow,
            center_y - glow,
            width // 2 + glow,
            center_y + glow,
            outline="#ffffff",
            width=2,
        )
        self.phase += speed
        self.after(80, self._animate)


class AssistantDesktopApp:
    def __init__(self, root: tk.Tk, config: dict, base_dir: str | Path, speech_enabled: bool = True):
        self.root = root
        self.config = config
        self.base_dir = Path(base_dir)
        self.assistant = VoiceAssistant(config, self.base_dir, speech_enabled=speech_enabled)
        self.events: queue.Queue[tuple[str, str]] = queue.Queue()
        self.listening = False
        self.worker: threading.Thread | None = None

        self.root.title(config.get("assistant_name", "Astra Academic Assistant"))
        self.root.geometry("430x620")
        self.root.minsize(410, 560)
        self.root.configure(bg="#0b1020")

        self._build()
        self._poll_events()

        if self.config.get("auto_train_on_first_run", True) and not profile_exists(self.base_dir, self.config):
            self.root.after(700, self.start_training)

    def _build(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Astra.TButton", font=("Helvetica", 13), padding=(14, 9))
        style.configure("Astra.TEntry", fieldbackground="#11182c", foreground="#f5f7fb")

        shell = tk.Frame(self.root, bg="#0b1020", padx=22, pady=20)
        shell.pack(fill=tk.BOTH, expand=True)

        title = tk.Label(
            shell,
            text="Astra",
            bg="#0b1020",
            fg="#f7f9ff",
            font=("Helvetica", 28, "bold"),
        )
        title.pack(anchor="w")

        subtitle = tk.Label(
            shell,
            text="Academic voice assistant",
            bg="#0b1020",
            fg="#aeb9d6",
            font=("Helvetica", 13),
        )
        subtitle.pack(anchor="w", pady=(0, 14))

        self.surface = VoiceSurface(shell, bg="#0b1020")
        self.surface.pack(fill=tk.X, pady=(2, 16))

        self.status = tk.Label(
            shell,
            text="Ready",
            bg="#0b1020",
            fg="#73f7a9",
            font=("Helvetica", 13, "bold"),
            anchor="w",
        )
        self.status.pack(fill=tk.X)

        self.transcript = tk.Text(
            shell,
            height=11,
            bg="#11182c",
            fg="#f5f7fb",
            insertbackground="#f5f7fb",
            relief=tk.FLAT,
            padx=14,
            pady=12,
            wrap=tk.WORD,
            font=("Helvetica", 12),
        )
        self.transcript.pack(fill=tk.BOTH, expand=True, pady=(10, 14))
        self._append("Astra", "Welcome. I am ready.")

        controls = tk.Frame(shell, bg="#0b1020")
        controls.pack(fill=tk.X)

        self.start_button = ttk.Button(controls, text="Start", style="Astra.TButton", command=self.start_listening)
        self.start_button.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 8))

        self.stop_button = ttk.Button(controls, text="Stop", style="Astra.TButton", command=self.stop_listening)
        self.stop_button.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=8)

        self.train_button = ttk.Button(controls, text="Train", style="Astra.TButton", command=self.start_training)
        self.train_button.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(8, 0))

        input_row = tk.Frame(shell, bg="#0b1020")
        input_row.pack(fill=tk.X, pady=(14, 0))

        self.command_entry = ttk.Entry(input_row, style="Astra.TEntry", font=("Helvetica", 13))
        self.command_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=8, padx=(0, 10))
        self.command_entry.bind("<Return>", lambda event: self.submit_typed_command())

        self.send_button = ttk.Button(input_row, text="Send", style="Astra.TButton", command=self.submit_typed_command)
        self.send_button.pack(side=tk.RIGHT)

        footer = tk.Label(
            shell,
            text="Local profile",
            bg="#0b1020",
            fg="#6f7b9b",
            font=("Helvetica", 10),
        )
        footer.pack(anchor="w", pady=(10, 0))

    def start_training(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        self.surface.set_active(True)
        self._set_status("Training voice profile")
        self.worker = threading.Thread(target=self._training_worker, daemon=True)
        self.worker.start()

    def reset_training(self) -> None:
        delete_voice_profile(self.base_dir, self.config)
        self.assistant.voice_profile = None
        self.assistant._recognizer = None
        self._append("Astra", "Voice profile reset.")
        self.start_training()

    def start_listening(self) -> None:
        if self.listening:
            return
        if self.worker and self.worker.is_alive():
            return
        if self.config.get("auto_train_on_first_run", True) and not profile_exists(self.base_dir, self.config):
            self.start_training()
            return

        self.listening = True
        self.surface.set_active(True)
        self._set_status("Listening")
        self.worker = threading.Thread(target=self._listen_worker, daemon=True)
        self.worker.start()

    def stop_listening(self) -> None:
        self.listening = False
        self.surface.set_active(False)
        self._set_status("Ready")

    def submit_typed_command(self) -> None:
        command = self.command_entry.get().strip()
        if not command:
            return
        self.command_entry.delete(0, tk.END)
        self._append("You", command)
        threading.Thread(target=self._typed_worker, args=(command,), daemon=True).start()

    def _training_worker(self) -> None:
        try:
            trainer = VoiceTrainer(self.config, self.base_dir, speaker=self.assistant.say)
            profile = trainer.train(lambda text: self.events.put(("assistant", text)))
            self.assistant.voice_profile = profile
            self.assistant._recognizer = None
            self.events.put(("status", "Training complete"))
        except RuntimeError as exc:
            self.events.put(("assistant", str(exc)))
            self.events.put(("status", "Training needs setup"))
        finally:
            self.events.put(("inactive", ""))

    def _listen_worker(self) -> None:
        quiet_turns = 0
        self.assistant.say("I am listening.")
        while self.listening:
            try:
                command = self.assistant.listen()
            except RuntimeError as exc:
                self.events.put(("assistant", str(exc)))
                self.events.put(("status", "Microphone needs setup"))
                self.listening = False
                break

            if not command:
                quiet_turns += 1
                if quiet_turns >= int(self.config.get("quiet_retry_hint_after", 2)):
                    self.events.put(("assistant", "I am still listening. Try open Chrome or search a topic."))
                    quiet_turns = 0
                continue

            quiet_turns = 0
            self.events.put(("user", command))
            result = self.assistant.handle_command(command)
            self.events.put(("assistant", result.response))
            self.assistant.say(result.response)
            if result.should_exit:
                self.listening = False

        self.events.put(("inactive", ""))
        self.events.put(("status", "Ready"))

    def _typed_worker(self, command: str) -> None:
        result = self.assistant.handle_command(command)
        self.events.put(("assistant", result.response))
        self.assistant.say(result.response)
        if result.should_exit:
            self.root.after(300, self.root.destroy)

    def _poll_events(self) -> None:
        try:
            while True:
                kind, text = self.events.get_nowait()
                if kind == "assistant":
                    self._append("Astra", text)
                elif kind == "user":
                    self._append("You", text)
                elif kind == "status":
                    self._set_status(text)
                elif kind == "inactive":
                    self.surface.set_active(False)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_events)

    def _append(self, speaker: str, text: str) -> None:
        self.transcript.insert(tk.END, f"{speaker}: {text}\n\n")
        self.transcript.see(tk.END)

    def _set_status(self, text: str) -> None:
        self.status.configure(text=text)


def run_desktop_app(config: dict, base_dir: str | Path, speech_enabled: bool = True) -> None:
    root = tk.Tk()
    AssistantDesktopApp(root, config, base_dir, speech_enabled=speech_enabled)
    root.mainloop()
