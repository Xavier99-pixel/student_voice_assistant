"""Entry point for the Python student voice assistant."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from assistant import VoiceAssistant, load_config
from ui import run_desktop_app
from voice_profile import VoiceTrainer, delete_voice_profile


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Student Voice Assistant")
    parser.add_argument("--config", default="config.json", help="Path to config JSON file.")
    parser.add_argument("--ui", action="store_true", help="Open the desktop assistant UI.")
    parser.add_argument("--voice", action="store_true", help="Run microphone voice mode in the terminal.")
    parser.add_argument("--train", action="store_true", help="Run the three-step voice training flow.")
    parser.add_argument("--reset-profile", action="store_true", help="Delete the saved local voice profile.")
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

    if args.reset_profile:
        deleted = delete_voice_profile(base_dir, config)
        print("Voice profile reset." if deleted else "No voice profile was found.")
        return 0

    if args.train:
        trainer = VoiceTrainer(config, base_dir, speaker=assistant.say)
        assistant.voice_profile = trainer.train(print)
        return 0

    if args.text:
        result = assistant.handle_command(args.text)
        assistant.say(result.response)
        return 0

    if args.type:
        assistant.run_text_loop()
        return 0

    if args.voice:
        assistant.run_voice_loop()
        return 0

    run_desktop_app(config, base_dir, speech_enabled=not args.no_speech)
    return 0


if __name__ == "__main__":
    sys.exit(main())
