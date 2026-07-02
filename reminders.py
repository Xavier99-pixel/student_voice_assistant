"""Reminder parsing and storage for the student voice assistant."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
import json
from pathlib import Path
import re
import sqlite3
from typing import Iterable, Protocol
from uuid import uuid4


@dataclass
class Reminder:
    id: str
    task: str
    date: str
    time: str
    created_at: str
    done: bool = False


@dataclass
class ReminderDraft:
    task: str
    date: str
    time: str


class ReminderStore(Protocol):
    def add(self, draft: ReminderDraft) -> Reminder:
        ...

    def list(self, include_done: bool = False) -> list[Reminder]:
        ...

    def due(self, now: datetime | None = None) -> list[Reminder]:
        ...

    def mark_done(self, reminder_id: str) -> bool:
        ...


def _compact_spaces(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _parse_time(text: str, now: datetime) -> tuple[str, str]:
    match = re.search(
        r"\b(?:at|by)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b",
        text,
        flags=re.IGNORECASE,
    )
    if not match:
        return "09:00", text

    hour = int(match.group(1))
    minute = int(match.group(2) or "0")
    meridiem = (match.group(3) or "").lower()

    if meridiem == "pm" and hour != 12:
        hour += 12
    elif meridiem == "am" and hour == 12:
        hour = 0

    if hour > 23 or minute > 59:
        raise ValueError("Please use a valid reminder time, such as 6 PM or 18:30.")

    cleaned = _compact_spaces(text[: match.start()] + " " + text[match.end() :])
    return f"{hour:02d}:{minute:02d}", cleaned


def _parse_date(text: str, now: datetime, reminder_time: str) -> tuple[str, str]:
    lowered = text.lower()
    date_value: datetime | None = None

    iso_match = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    if iso_match:
        date_value = datetime.strptime(iso_match.group(1), "%Y-%m-%d")
        text = _compact_spaces(text[: iso_match.start()] + " " + text[iso_match.end() :])
    elif "tomorrow" in lowered:
        date_value = now + timedelta(days=1)
        text = re.sub(r"\btomorrow\b", "", text, flags=re.IGNORECASE)
    elif "today" in lowered:
        date_value = now
        text = re.sub(r"\btoday\b", "", text, flags=re.IGNORECASE)

    if date_value is None:
        hour, minute = [int(part) for part in reminder_time.split(":")]
        candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        date_value = now if candidate > now else now + timedelta(days=1)

    return date_value.strftime("%Y-%m-%d"), _compact_spaces(text)


def parse_reminder_command(command: str, now: datetime | None = None) -> ReminderDraft:
    """Parse simple natural reminder commands into a structured draft.

    Supported examples:
    - set reminder for submit DBMS assignment at 6 PM
    - remind me to submit assignment tomorrow
    - remind me to study operating systems on 2026-07-05 at 18:00
    """

    now = now or datetime.now()
    text = _compact_spaces(command)
    lowered = text.lower()

    prefix_patterns = [
        r"^set\s+(?:a\s+)?reminder\s+(?:to|for)?\s*",
        r"^add\s+(?:a\s+)?reminder\s+(?:to|for)?\s*",
        r"^remind\s+me\s+(?:to|about)?\s*",
    ]

    for pattern in prefix_patterns:
        updated = re.sub(pattern, "", text, flags=re.IGNORECASE)
        if updated != text:
            text = _compact_spaces(updated)
            break

    if not text or lowered in {"set reminder", "add reminder", "remind me"}:
        raise ValueError("Please include the task, for example: remind me to submit assignment at 6 PM.")

    reminder_time, text = _parse_time(text, now)
    reminder_date, text = _parse_date(text, now, reminder_time)
    text = re.sub(r"\bon\b\s*$", "", text, flags=re.IGNORECASE)
    task = _compact_spaces(text)

    if not task:
        raise ValueError("Please include what I should remind you about.")

    return ReminderDraft(task=task, date=reminder_date, time=reminder_time)


def reminder_datetime(reminder: Reminder) -> datetime:
    return datetime.fromisoformat(f"{reminder.date}T{reminder.time}")


def format_reminder(reminder: Reminder) -> str:
    status = "done" if reminder.done else "pending"
    return f"{reminder.id}: {reminder.task} on {reminder.date} at {reminder.time} ({status})"


class JsonReminderStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text("[]\n", encoding="utf-8")

    def _load(self) -> list[Reminder]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            raw = []
        return [Reminder(**item) for item in raw]

    def _save(self, reminders: Iterable[Reminder]) -> None:
        data = [asdict(reminder) for reminder in reminders]
        self.path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def add(self, draft: ReminderDraft) -> Reminder:
        reminders = self._load()
        reminder = Reminder(
            id=uuid4().hex[:8],
            task=draft.task,
            date=draft.date,
            time=draft.time,
            created_at=datetime.now().isoformat(timespec="seconds"),
        )
        reminders.append(reminder)
        self._save(reminders)
        return reminder

    def list(self, include_done: bool = False) -> list[Reminder]:
        reminders = self._load()
        if include_done:
            return reminders
        return [reminder for reminder in reminders if not reminder.done]

    def due(self, now: datetime | None = None) -> list[Reminder]:
        now = now or datetime.now()
        return [
            reminder
            for reminder in self.list()
            if reminder_datetime(reminder) <= now
        ]

    def mark_done(self, reminder_id: str) -> bool:
        reminders = self._load()
        updated = False
        for reminder in reminders:
            if reminder.id == reminder_id:
                reminder.done = True
                updated = True
                break
        self._save(reminders)
        return updated


class SQLiteReminderStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reminders (
                    id TEXT PRIMARY KEY,
                    task TEXT NOT NULL,
                    date TEXT NOT NULL,
                    time TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    done INTEGER NOT NULL DEFAULT 0
                )
                """
            )

    def add(self, draft: ReminderDraft) -> Reminder:
        reminder = Reminder(
            id=uuid4().hex[:8],
            task=draft.task,
            date=draft.date,
            time=draft.time,
            created_at=datetime.now().isoformat(timespec="seconds"),
        )
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO reminders (id, task, date, time, created_at, done)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    reminder.id,
                    reminder.task,
                    reminder.date,
                    reminder.time,
                    reminder.created_at,
                    int(reminder.done),
                ),
            )
        return reminder

    def list(self, include_done: bool = False) -> list[Reminder]:
        query = "SELECT id, task, date, time, created_at, done FROM reminders"
        params: tuple[int, ...] = ()
        if not include_done:
            query += " WHERE done = ?"
            params = (0,)
        query += " ORDER BY date, time"
        with self._connect() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            Reminder(
                id=row[0],
                task=row[1],
                date=row[2],
                time=row[3],
                created_at=row[4],
                done=bool(row[5]),
            )
            for row in rows
        ]

    def due(self, now: datetime | None = None) -> list[Reminder]:
        now = now or datetime.now()
        return [
            reminder
            for reminder in self.list()
            if reminder_datetime(reminder) <= now
        ]

    def mark_done(self, reminder_id: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute(
                "UPDATE reminders SET done = 1 WHERE id = ?",
                (reminder_id,),
            )
        return cursor.rowcount > 0


def build_reminder_store(config: dict, base_dir: str | Path) -> ReminderStore:
    base_path = Path(base_dir)
    storage = config.get("reminder_storage", "json").lower()

    if storage == "sqlite":
        return SQLiteReminderStore(base_path / config.get("reminders_sqlite", "reminders.db"))
    return JsonReminderStore(base_path / config.get("reminders_json", "reminders.json"))
