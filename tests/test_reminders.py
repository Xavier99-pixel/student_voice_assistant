from datetime import datetime
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from reminders import JsonReminderStore, ReminderDraft, parse_reminder_command


class ReminderParserTests(unittest.TestCase):
    def test_parse_tomorrow_pm_reminder(self):
        now = datetime(2026, 7, 2, 10, 30)
        draft = parse_reminder_command(
            "remind me to submit DBMS assignment tomorrow at 6 PM",
            now=now,
        )

        self.assertEqual(draft.task, "submit DBMS assignment")
        self.assertEqual(draft.date, "2026-07-03")
        self.assertEqual(draft.time, "18:00")

    def test_parse_today_or_next_day_from_time(self):
        now = datetime(2026, 7, 2, 20, 0)
        draft = parse_reminder_command("set reminder for revise Python at 6 PM", now=now)

        self.assertEqual(draft.task, "revise Python")
        self.assertEqual(draft.date, "2026-07-03")
        self.assertEqual(draft.time, "18:00")


class JsonReminderStoreTests(unittest.TestCase):
    def test_store_add_list_due_and_done(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = JsonReminderStore(Path(tmp) / "reminders.json")
            reminder = store.add(
                ReminderDraft(
                    task="Submit assignment",
                    date="2026-07-02",
                    time="18:00",
                )
            )

            self.assertEqual(len(store.list()), 1)
            due = store.due(now=datetime(2026, 7, 2, 18, 1))
            self.assertEqual([item.id for item in due], [reminder.id])

            self.assertTrue(store.mark_done(reminder.id))
            self.assertEqual(store.list(), [])


if __name__ == "__main__":
    unittest.main()
