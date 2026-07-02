"""Entry point for the Python student voice assistant."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from assistant import VoiceAssistant, load_config


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Student Voice Assistant")
    parser.add_argument("--config", default="config.json", help="Path to config JSON file.")
    parser.add_argument("--text", help="Run one command in text mode and exit.")
    parser.add_argument("--type", action="store_true", help="Use typed interactive mode instead of microphone.")
    parser.add_argument("--no-speech", action="store_true", help="Print responses without speaking them.")
    parser.add_argument(
        "--storage",
        choices=["json", "sqlite"],
        help="Override reminder storage backend from config.json.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    base_dir = Path(__file__).resolve().parent
    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = base_dir / config_path

    config = load_config(config_path)
    if args.storage:
        config["reminder_storage"] = args.storage

    assistant = VoiceAssistant(config, base_dir, speech_enabled=not args.no_speech)

    if args.text:
        result = assistant.handle_command(args.text)
        assistant.say(result.response)
        return 0

    if args.type:
        assistant.run_text_loop()
        return 0

    assistant.run_voice_loop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
