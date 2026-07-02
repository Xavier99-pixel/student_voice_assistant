"""Voice and text interface for the student assistant."""

from __future__ import annotations

import json
from pathlib import Path

from commands import CommandProcessor, CommandResult


def load_config(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


class VoiceAssistant:
    def __init__(self, config: dict, base_dir: str | Path, speech_enabled: bool = True):
        self.config = config
        self.base_dir = Path(base_dir)
        self.name = config.get("assistant_name", "Academic Assistant")
        self.processor = CommandProcessor(config, self.base_dir)
        self.speech_enabled = speech_enabled
        self._engine = None

    def handle_command(self, text: str) -> CommandResult:
        return self.processor.handle(text)

    def say(self, text: str) -> None:
        print(f"{self.name}: {text}")
        if not self.speech_enabled:
            return

        engine = self._get_speech_engine()
        if not engine:
            return
        engine.say(text)
        engine.runAndWait()

    def listen(self, timeout: int = 5, phrase_time_limit: int = 10) -> str:
        try:
            import speech_recognition as sr
        except ImportError as exc:
            raise RuntimeError("SpeechRecognition is not installed. Run pip install -r requirements.txt.") from exc

        recognizer = sr.Recognizer()
        try:
            with sr.Microphone() as source:
                print("Listening...")
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_time_limit)
        except Exception as exc:
            raise RuntimeError(f"Microphone is not ready: {exc}") from exc

        try:
            text = recognizer.recognize_google(audio)
        except sr.UnknownValueError:
            return ""
        except sr.RequestError as exc:
            raise RuntimeError(f"Speech recognition service error: {exc}") from exc

        print(f"You: {text}")
        return text

    def run_voice_loop(self) -> None:
        self.say("Hello. I am ready for your academic commands.")
        self._announce_due_reminders()

        while True:
            try:
                command = self.listen()
            except RuntimeError as exc:
                self.say(str(exc))
                self.say("You can use typed mode with: python main.py --type --no-speech")
                return

            result = self.handle_command(command)
            self.say(result.response)
            if result.should_exit:
                return

    def run_text_loop(self) -> None:
        self.say("Typed mode is ready. Type help for commands or exit to stop.")
        self._announce_due_reminders()

        while True:
            try:
                command = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                self.say("Goodbye.")
                return

            result = self.handle_command(command)
            self.say(result.response)
            if result.should_exit:
                return

    def _get_speech_engine(self):
        if self._engine is not None:
            return self._engine

        try:
            import pyttsx3
        except ImportError:
            print("pyttsx3 is not installed, so speech output is disabled.")
            self.speech_enabled = False
            return None

        try:
            self._engine = pyttsx3.init()
            self._engine.setProperty("rate", int(self.config.get("speech_rate", 175)))
        except Exception as exc:
            print(f"Could not start text-to-speech: {exc}")
            self.speech_enabled = False
            return None

        return self._engine

    def _announce_due_reminders(self) -> None:
        due = self.processor.reminders.due()
        if not due:
            return
        for reminder in due:
            self.processor.reminders.mark_done(reminder.id)
        tasks = "; ".join(f"{item.task} at {item.time}" for item in due)
        self.say(f"You have due reminders: {tasks}.")
