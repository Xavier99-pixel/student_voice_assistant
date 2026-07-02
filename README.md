# Python Student Voice Assistant

This project is a first working prototype for a non-website academic voice assistant. It listens to student commands, converts speech to text, runs the matching Python function, and replies with offline text-to-speech.

## Features

- Voice input with `SpeechRecognition`
- Offline text-to-speech with `pyttsx3`
- Web actions with `webbrowser`
- Local app and file opening with `os` / `subprocess`
- Time and date answers with `datetime`
- JSON reminders by default, with SQLite support available
- Academic topic explanations through the Wikipedia API
- Optional OpenAI API mode for smarter academic answers
- Typed mode for testing without a microphone

## Project Structure

```text
student_voice_assistant/
├── main.py
├── assistant.py
├── commands.py
├── reminders.py
├── config.json
├── reminders.json
├── requirements.txt
├── requirements-ai.txt
├── notes/
│   └── README.md
└── tests/
    ├── test_commands.py
    └── test_reminders.py
```

## Setup

```bash
cd student_voice_assistant
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

On macOS, microphone support may need PortAudio before PyAudio installs:

```bash
brew install portaudio
pip install PyAudio
```

## Run

Typed mode, useful for testing:

```bash
python main.py --type --no-speech
```

Run one command:

```bash
python main.py --text "what is the time" --no-speech
```

Voice mode:

```bash
python main.py
```

## Example Commands

- `open Google`
- `search machine learning`
- `what is artificial intelligence`
- `explain neural networks`
- `open my notes folder`
- `open my DBMS notes`
- `open VS Code`
- `open college website`
- `set reminder for assignment at 6 PM`
- `remind me to submit DBMS assignment tomorrow at 6 PM`
- `list reminders`
- `check reminders`

## How It Works

`main.py` starts the app. It loads `config.json`, creates the `VoiceAssistant`, and chooses one of three modes: one-command text mode, typed interactive mode, or microphone voice mode.

`assistant.py` controls input and output. In voice mode, it uses `SpeechRecognition` to capture microphone audio and convert it into text. For output, it uses `pyttsx3` so the assistant can speak even without an internet text-to-speech service.

`commands.py` is the command router. It checks the recognized text and decides which function should run. It handles opening websites, launching apps, opening notes, searching Google, answering academic questions, and sending reminder commands to the reminder module.

`reminders.py` handles reminder parsing and storage. The first version stores reminders in `reminders.json`. You can switch to SQLite with:

```bash
python main.py --type --storage sqlite
```

The assistant checks due reminders when it starts. You can also say `check reminders`.

## Add Your Notes

Put your PDF notes inside the `notes/` folder and keep the paths in `config.json`.

Default aliases:

- `dbms` -> `notes/dbms.pdf`
- `computer networks` -> `notes/computer_networks.pdf`
- `python` -> `notes/python_notes.pdf`

## Optional OpenAI Smart Answers

Install the optional package:

```bash
pip install -r requirements-ai.txt
```

Set your API key and enable OpenAI in `config.json`:

```bash
export OPENAI_API_KEY="your_api_key_here"
```

Then change:

```json
"openai_enabled": true
```

Now commands like `give me Python code for linked list` or `prepare timetable for exams` can use AI responses.

## Tests

```bash
python -m unittest
```

## GitHub Push

This folder is ready to push as its own GitHub project. Use a real repository URL such as:

```bash
git remote add origin https://github.com/Xavier99-pixel/student_voice_assistant.git
git branch -M main
git push -u origin main
```

The profile URL `https://github.com/Xavier99-pixel?tab=repositories` is not a Git remote by itself. Create or share the exact repository URL before pushing.
