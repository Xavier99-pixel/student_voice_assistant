from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from commands import CommandProcessor


def make_config():
    return {
        "search_engine": "https://www.google.com/search?q={query}",
        "college_website": "https://college.example",
        "notes_folder": "notes",
        "notes": {"dbms": "notes/dbms.pdf"},
        "apps": {},
        "reminder_storage": "json",
        "reminders_json": "reminders.json",
        "openai_enabled": False,
    }


class CommandProcessorTests(unittest.TestCase):
    def test_time_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            processor = CommandProcessor(make_config(), tmp)
            result = processor.handle("what is the time")

        self.assertIn("The time is", result.response)
        self.assertFalse(result.should_exit)

    def test_search_command_opens_browser(self):
        with tempfile.TemporaryDirectory() as tmp, patch("webbrowser.open") as open_mock:
            processor = CommandProcessor(make_config(), tmp)
            result = processor.handle("search machine learning")

        self.assertIn("machine learning", result.response)
        open_mock.assert_called_once()

    def test_reminder_command_saves_reminder(self):
        with tempfile.TemporaryDirectory() as tmp:
            processor = CommandProcessor(make_config(), tmp)
            result = processor.handle("set reminder for assignment at 6 PM")
            reminders = processor.reminders.list()

        self.assertIn("Reminder saved", result.response)
        self.assertEqual(len(reminders), 1)
        self.assertEqual(reminders[0].task, "assignment")

    @patch("os_adapter.platform.system", return_value="Darwin")
    @patch("os_adapter.subprocess.Popen")
    def test_open_chrome_uses_macos_app_launcher(self, popen_mock, _system_mock):
        with tempfile.TemporaryDirectory() as tmp:
            processor = CommandProcessor(make_config(), tmp)
            result = processor.handle("open Chrome")

        self.assertEqual(result.response, "Opening Google Chrome.")
        popen_mock.assert_called_once_with(["open", "-a", "Google Chrome"])


if __name__ == "__main__":
    unittest.main()
