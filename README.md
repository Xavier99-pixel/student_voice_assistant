# Astra Academic Assistant

Astra is a desktop-style Python voice assistant for students. It can train a local listening profile, open installed apps, search the web, answer academic questions, manage reminders, and run from a small UI instead of only from terminal commands.

## What Is New

- Compact desktop UI inspired by modern voice assistants
- First-run three-step voice training
- Automatic macOS app adaptation for commands like `open Chrome`
- Better microphone behavior: silence no longer shuts the assistant down
- Local voice profile saved in `voice_profile.json`
- Double-click macOS app bundle: `Astra Academic Assistant.app`
- Typed command fallback inside the UI
- JSON reminders now, SQLite reminders optional
- Wikipedia academic answers, with optional OpenAI smart answers

## Run Like An App

On macOS, open the project folder and double-click:

```text
Astra Academic Assistant.app
```

The app launcher uses `.venv` if it exists. If the virtual environment is missing, it tries to create one and install `requirements.txt` automatically. If setup fails, check `bootstrap.log`.

You can still run manually for testing:

```bash
python main.py
```

`python main.py` now opens the desktop UI by default.

## First Launch Voice Training

Astra trains your local listening profile in three steps:

1. Checks your operating system, Python version, microphone setting, and installed macOS apps.
2. Learns the room noise level with a short ambient calibration.
3. Asks you to repeat three phrases so it can tune listening timeouts and energy threshold.

This is not biometric speaker recognition like a commercial assistant. It is a practical local calibration profile for your microphone, room, and speaking style. The saved file is ignored by Git because it is personal to your computer.

## Project Structure

```text
student_voice_assistant/
├── Astra Academic Assistant.app/
├── main.py
├── assistant.py
├── ui.py
├── commands.py
├── os_adapter.py
├── voice_profile.py
├── reminders.py
├── bootstrap.py
├── config.json
├── reminders.json
├── requirements.txt
├── requirements-ai.txt
├── notes/
│   └── README.md
└── tests/
```

## Main Modules

`main.py` is the entry point. It loads config, opens the UI by default, and still supports test modes like `--text`, `--type`, `--voice`, `--train`, and `--reset-profile`.

`ui.py` creates the desktop interface using Tkinter. It has a voice animation surface, status text, transcript area, Start/Stop/Train controls, and typed command input.

`assistant.py` controls listening and speaking. It uses `SpeechRecognition` for speech-to-text and `pyttsx3` for offline text-to-speech. It reuses the trained voice profile and keeps retrying during silence.

`voice_profile.py` runs the three-step training process and saves microphone calibration in `voice_profile.json`.

`os_adapter.py` detects the operating system and resolves app names. On macOS, `open Chrome` maps to `Google Chrome`, and installed `.app` names are discovered automatically.

`commands.py` routes user commands. It handles opening apps/websites/files, web search, notes, reminders, time/date, Wikipedia answers, and optional OpenAI answers.

`reminders.py` parses natural reminder commands and stores them in JSON or SQLite.

`bootstrap.py` is used by the macOS app bundle to prepare the Python environment before launching the UI.

## Example Commands

- `open Chrome`
- `open Safari`
- `open Terminal`
- `open VS Code`
- `search machine learning`
- `what is artificial intelligence`
- `explain neural networks`
- `open my DBMS notes`
- `set reminder for assignment at 6 PM`
- `remind me to submit DBMS assignment tomorrow at 6 PM`
- `list reminders`
- `check reminders`
- `exit`

## Manual Setup

If you want to install dependencies yourself:

```bash
cd "/Users/tirumalarajavardhan/Documents/New project/student_voice_assistant"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
brew install portaudio
pip install -r requirements.txt
```

Then run:

```bash
python main.py
```

## Testing Commands

Run the unit tests:

```bash
python -m unittest
```

Run one text command:

```bash
python main.py --text "open Chrome" --no-speech
```

Use typed interactive mode:

```bash
python main.py --type --no-speech
```

Run terminal microphone mode:

```bash
python main.py --voice
```

Train again:

```bash
python main.py --reset-profile
python main.py --train
```

## Notes Setup

Put your PDFs in the `notes/` folder and update `config.json` if names change.

Default aliases:

- `dbms` -> `notes/dbms.pdf`
- `computer networks` -> `notes/computer_networks.pdf`
- `python` -> `notes/python_notes.pdf`

## Optional OpenAI Smart Answers

Install the optional package:

```bash
pip install -r requirements-ai.txt
```

Set your API key:

```bash
export OPENAI_API_KEY="your_api_key_here"
```

Change `config.json`:

```json
"openai_enabled": true
```

Then commands like `give me Python code for linked list` or `prepare timetable for exams` can use AI responses.

## Privacy

Astra stores reminders and the voice profile locally in the project folder. It uses Google speech recognition through `SpeechRecognition` by default for voice-to-text. Text-to-speech is offline through `pyttsx3`.
