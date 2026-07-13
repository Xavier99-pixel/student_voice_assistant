"""Double-click bootstrapper for the macOS app bundle."""

from __future__ import annotations

from pathlib import Path
import importlib.util
import subprocess
import sys
import venv


BASE_DIR = Path(__file__).resolve().parent
VENV_DIR = BASE_DIR / ".venv"
LOG_PATH = BASE_DIR / "bootstrap.log"
REQUIRED_MODULES = ["speech_recognition", "pyttsx3", "wikipedia"]


def log(message: str) -> None:
    LOG_PATH.write_text(LOG_PATH.read_text(encoding="utf-8") + message + "\n" if LOG_PATH.exists() else message + "\n", encoding="utf-8")


def venv_python() -> Path:
    if sys.platform == "win32":
        return VENV_DIR / "Scripts" / "python.exe"
    return VENV_DIR / "bin" / "python"


def missing_modules() -> list[str]:
    return [name for name in REQUIRED_MODULES if importlib.util.find_spec(name) is None]


def ensure_environment() -> Path:
    python_path = venv_python()
    if not python_path.exists():
        log("Creating virtual environment.")
        venv.EnvBuilder(with_pip=True).create(VENV_DIR)

    probe = subprocess.run(
        [
            str(python_path),
            "-c",
            "import importlib.util; import sys; mods=sys.argv[1:]; missing=[m for m in mods if importlib.util.find_spec(m) is None]; print('\\n'.join(missing))",
            *REQUIRED_MODULES,
        ],
        text=True,
        capture_output=True,
        check=False,
        cwd=BASE_DIR,
    )
    if probe.stdout.strip():
        log("Installing requirements.")
        with LOG_PATH.open("a", encoding="utf-8") as log_file:
            subprocess.run(
                [str(python_path), "-m", "pip", "install", "-r", "requirements.txt"],
                cwd=BASE_DIR,
                check=False,
                stdout=log_file,
                stderr=subprocess.STDOUT,
            )

    return python_path


def main() -> int:
    python_path = ensure_environment()
    return subprocess.call([str(python_path), str(BASE_DIR / "main.py"), "--ui"], cwd=BASE_DIR)


if __name__ == "__main__":
    raise SystemExit(main())
