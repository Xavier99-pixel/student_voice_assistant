"""Voice and text interface for the student assistant."""

from __future__ import annotations

import json
from pathlib import Path

from commands import CommandProcessor, CommandResult
from voice_profile import VoiceTrainer, load_voice_profile, profile_exists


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
        self.voice_profile = load_voice_profile(self.base_dir, self.config)
        self._recognizer = None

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

    def listen(self, timeout: int | None = None, phrase_time_limit: int | None = None) -> str:
        try:
            import speech_recognition as sr
        except ImportError as exc:
            raise RuntimeError("SpeechRecognition is not installed. Run pip install -r requirements.txt.") from exc

        recognizer = self._get_recognizer()
        listen_timeout = timeout or self._profile_value("timeout", self.config.get("listen_timeout", 8))
        phrase_limit = phrase_time_limit or self._profile_value("phrase_time_limit", self.config.get("phrase_time_limit", 10))
        microphone_index = self._profile_value("microphone_index", self.config.get("microphone_index"))

        try:
            with sr.Microphone(device_index=microphone_index) as source:
                print("Listening...")
                if not self.voice_profile:
                    recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = recognizer.listen(source, timeout=listen_timeout, phrase_time_limit=phrase_limit)
        except sr.WaitTimeoutError:
            return ""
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
        if self.config.get("auto_train_on_first_run", True) and not profile_exists(self.base_dir, self.config):
            self.say("Before we begin, I will set up your voice in three quick steps.")
            try:
                self.voice_profile = VoiceTrainer(self.config, self.base_dir, self.say).train(print)
                self._recognizer = None
            except RuntimeError as exc:
                self.say(str(exc))

        self.say("Hello. I am ready for your academic commands.")
        self._announce_due_reminders()
        quiet_turns = 0

        while True:
            try:
                command = self.listen()
            except RuntimeError as exc:
                self.say(str(exc))
                self.say("You can use typed mode with: python main.py --type --no-speech")
                return

            if not command:
                quiet_turns += 1
                if quiet_turns >= int(self.config.get("quiet_retry_hint_after", 2)):
                    self.say("I am still here. Say help, open Chrome, search a topic, or exit.")
                    quiet_turns = 0
                continue

            quiet_turns = 0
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

    def _get_recognizer(self):
        if self._recognizer is not None:
            return self._recognizer

        import speech_recognition as sr

        recognizer = sr.Recognizer()
        if self.voice_profile:
            recognizer.energy_threshold = float(self.voice_profile.energy_threshold)
            recognizer.dynamic_energy_threshold = bool(self.voice_profile.dynamic_energy_threshold)
            recognizer.pause_threshold = float(self.voice_profile.pause_threshold)
        self._recognizer = recognizer
        return recognizer

    def _profile_value(self, name: str, default):
        if not self.voice_profile:
            return default
        return getattr(self.voice_profile, name, default)
