"""Command handling for the student voice assistant."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import os
from pathlib import Path
import platform
import subprocess
import sys
from urllib.parse import quote_plus
import webbrowser

from reminders import (
    ReminderStore,
    build_reminder_store,
    format_reminder,
    parse_reminder_command,
)


@dataclass
class CommandResult:
    response: str
    should_exit: bool = False


class CommandProcessor:
    def __init__(self, config: dict, base_dir: str | Path):
        self.config = config
        self.base_dir = Path(base_dir)
        self.reminders: ReminderStore = build_reminder_store(config, self.base_dir)

    def handle(self, spoken_text: str) -> CommandResult:
        original = spoken_text.strip()
        text = " ".join(original.lower().split())

        if not text:
            return CommandResult("I did not hear a command.")

        if text in {"exit", "quit", "stop", "bye", "goodbye"}:
            return CommandResult("Goodbye. Keep studying well.", should_exit=True)

        if text in {"help", "what can you do", "commands"}:
            return CommandResult(self._help_text())

        if self._is_reminder_command(text):
            return CommandResult(self._handle_reminder(original, text))

        if "time" in text and text.startswith(("what", "tell", "current")):
            return CommandResult(f"The time is {datetime.now().strftime('%I:%M %p')}.")

        if "date" in text and text.startswith(("what", "tell", "current")):
            return CommandResult(f"Today is {datetime.now().strftime('%A, %d %B %Y')}.")

        if "note" in text or "notes" in text:
            notes_response = self._handle_notes(text)
            if notes_response:
                return CommandResult(notes_response)

        if text.startswith("open "):
            return CommandResult(self._handle_open(text.removeprefix("open ").strip()))

        if text.startswith("search "):
            query = original[7:].strip()
            return CommandResult(self._search_web(query))

        if self._is_academic_question(text):
            return CommandResult(self._answer_academic_question(original, text))

        return CommandResult(
            "I can help with opening apps, searching topics, notes, time, and reminders. Say help for examples."
        )

    def _help_text(self) -> str:
        return (
            "Try: open Google, search machine learning, what is artificial intelligence, "
            "explain neural networks, open my DBMS notes, open VS Code, "
            "set reminder for assignment at 6 PM, list reminders, or check reminders."
        )

    def _is_reminder_command(self, text: str) -> bool:
        return (
            text.startswith("set reminder")
            or text.startswith("set a reminder")
            or text.startswith("add reminder")
            or text.startswith("add a reminder")
            or text.startswith("remind me")
            or text in {"list reminders", "show reminders", "check reminders", "due reminders"}
            or text.startswith("mark reminder")
        )

    def _handle_reminder(self, original: str, text: str) -> str:
        if text in {"list reminders", "show reminders"}:
            reminders = self.reminders.list()
            if not reminders:
                return "You have no pending reminders."
            return "Pending reminders: " + "; ".join(format_reminder(item) for item in reminders)

        if text in {"check reminders", "due reminders"}:
            due = self.reminders.due()
            if not due:
                return "No reminders are due right now."
            for reminder in due:
                self.reminders.mark_done(reminder.id)
            return "Due now: " + "; ".join(format_reminder(item) for item in due)

        if text.startswith("mark reminder"):
            reminder_id = text.removeprefix("mark reminder").replace("done", "").strip()
            if not reminder_id:
                return "Please say the reminder id to mark done."
            if self.reminders.mark_done(reminder_id):
                return f"Reminder {reminder_id} marked done."
            return f"I could not find reminder {reminder_id}."

        try:
            draft = parse_reminder_command(original)
        except ValueError as exc:
            return str(exc)

        reminder = self.reminders.add(draft)
        return f"Reminder saved: {reminder.task} on {reminder.date} at {reminder.time}. Id: {reminder.id}."

    def _handle_notes(self, text: str) -> str | None:
        notes_folder = self.base_dir / self.config.get("notes_folder", "notes")
        if "notes folder" in text or text in {"open notes", "open my notes"}:
            return self._open_path(notes_folder, "notes folder")

        notes = self.config.get("notes", {})
        for alias, path_value in notes.items():
            if alias.lower() in text:
                return self._open_path(self.base_dir / path_value, f"{alias} notes")

        return None

    def _handle_open(self, target: str) -> str:
        clean_target = target.replace("my ", "").strip()

        websites = {
            "google": "https://www.google.com",
            "youtube": "https://www.youtube.com",
            "wikipedia": "https://www.wikipedia.org",
            "github": "https://github.com",
            "gmail": "https://mail.google.com",
            "stack overflow": "https://stackoverflow.com",
        }

        if clean_target in websites:
            webbrowser.open(websites[clean_target])
            return f"Opening {clean_target}."

        if "college website" in clean_target:
            webbrowser.open(self.config.get("college_website", "https://www.google.com"))
            return "Opening college website."

        app_response = self._open_app(clean_target)
        if app_response:
            return app_response

        if "notes folder" in clean_target or clean_target == "notes":
            notes_folder = self.base_dir / self.config.get("notes_folder", "notes")
            return self._open_path(notes_folder, "notes folder")

        return f"I do not have an open command configured for {clean_target}."

    def _open_app(self, target: str) -> str | None:
        apps = self.config.get("apps", {})
        for alias, command in apps.items():
            if alias.lower() != target:
                continue

            system_name = platform.system().lower()
            launch_target = command.get(system_name) if isinstance(command, dict) else command
            if not launch_target:
                return f"{alias} is not configured for this operating system."

            try:
                if system_name == "darwin":
                    subprocess.Popen(["open", "-a", launch_target])
                elif system_name == "windows":
                    os.startfile(launch_target)  # type: ignore[attr-defined]
                else:
                    subprocess.Popen([launch_target])
            except OSError as exc:
                return f"I could not open {alias}: {exc}"

            return f"Opening {alias}."

        return None

    def _open_path(self, path: Path, label: str) -> str:
        if not path.exists():
            return f"I could not find {label} at {path}. Add the file or update config.json."

        try:
            if sys.platform == "darwin":
                subprocess.Popen(["open", str(path)])
            elif os.name == "nt":
                os.startfile(path)  # type: ignore[attr-defined]
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except OSError as exc:
            return f"I could not open {label}: {exc}"

        return f"Opening {label}."

    def _search_web(self, query: str) -> str:
        if not query:
            return "Please tell me what to search."
        template = self.config.get("search_engine", "https://www.google.com/search?q={query}")
        webbrowser.open(template.format(query=quote_plus(query)))
        return f"Searching the web for {query}."

    def _is_academic_question(self, text: str) -> bool:
        prefixes = (
            "what is ",
            "who is ",
            "define ",
            "explain ",
            "summarize ",
            "give me ",
            "prepare ",
        )
        return text.startswith(prefixes)

    def _answer_academic_question(self, original: str, text: str) -> str:
        if text.startswith(("give me ", "prepare ", "summarize ")):
            ai_response = self._openai_answer(original)
            if ai_response:
                return ai_response
            return (
                "AI smart answers are optional. Add OPENAI_API_KEY, install requirements-ai.txt, "
                "and set openai_enabled to true in config.json for this command."
            )

        topic = original
        for prefix in ("what is", "who is", "define", "explain"):
            if text.startswith(prefix + " "):
                topic = original[len(prefix) :].strip()
                break

        ai_response = self._openai_answer(f"Explain this topic in simple student-friendly words: {topic}")
        if ai_response:
            return ai_response

        return self._wikipedia_summary(topic)

    def _wikipedia_summary(self, topic: str) -> str:
        try:
            import wikipedia
        except ImportError:
            return "The wikipedia package is not installed. Run pip install -r requirements.txt."

        try:
            wikipedia.set_lang("en")
            return wikipedia.summary(topic, sentences=3, auto_suggest=True)
        except wikipedia.exceptions.DisambiguationError as exc:
            options = ", ".join(exc.options[:5])
            return f"That topic is broad. Try one of these: {options}."
        except wikipedia.exceptions.PageError:
            return f"I could not find a Wikipedia page for {topic}."
        except Exception as exc:
            return f"I could not fetch a Wikipedia answer right now: {exc}"

    def _openai_answer(self, prompt: str) -> str | None:
        if not self.config.get("openai_enabled", False):
            return None
        if not os.getenv("OPENAI_API_KEY"):
            return None

        try:
            from openai import OpenAI
        except ImportError:
            return "The openai package is not installed. Run pip install -r requirements-ai.txt."

        model = os.getenv("OPENAI_MODEL", self.config.get("openai_model", "gpt-4o-mini"))
        client = OpenAI()
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "You are a clear academic assistant for a college student. Keep answers short and useful.",
                },
                {"role": "user", "content": prompt},
            ],
        )
        return response.choices[0].message.content or "I did not get a response from the AI service."
