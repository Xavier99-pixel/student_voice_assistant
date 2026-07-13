"""Operating-system helpers for app launch and environment detection."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
import os
import platform
import re
import subprocess
import sys
from typing import Iterable


APP_ALIASES = {
    "chrome": "Google Chrome",
    "google chrome": "Google Chrome",
    "browser": "Google Chrome",
    "safari": "Safari",
    "firefox": "Firefox",
    "mozilla firefox": "Firefox",
    "edge": "Microsoft Edge",
    "microsoft edge": "Microsoft Edge",
    "vs code": "Visual Studio Code",
    "visual studio code": "Visual Studio Code",
    "code": "Visual Studio Code",
    "terminal": "Terminal",
    "finder": "Finder",
    "calculator": "Calculator",
    "calendar": "Calendar",
    "notes": "Notes",
    "settings": "System Settings",
    "system settings": "System Settings",
}


@dataclass
class SystemProfile:
    system: str
    release: str
    machine: str
    python: str
    app_directories: list[str]
    detected_apps: list[str]

    def to_dict(self) -> dict:
        return asdict(self)


def normalize_name(value: str) -> str:
    value = value.lower().strip()
    value = re.sub(r"\b(my|the|app|application|please)\b", " ", value)
    value = value.replace(".app", "")
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def mac_app_directories() -> list[Path]:
    home = Path.home()
    return [
        Path("/Applications"),
        Path("/System/Applications"),
        home / "Applications",
    ]


def iter_macos_apps() -> Iterable[Path]:
    for directory in mac_app_directories():
        if not directory.exists():
            continue
        yield from sorted(directory.glob("*.app"))


def detect_installed_apps(limit: int = 80) -> list[str]:
    if platform.system().lower() != "darwin":
        return []
    apps = [path.stem for path in iter_macos_apps()]
    return apps[:limit]


def detect_system_profile() -> SystemProfile:
    app_dirs = [str(path) for path in mac_app_directories() if path.exists()]
    return SystemProfile(
        system=platform.system(),
        release=platform.release(),
        machine=platform.machine(),
        python=sys.version.split()[0],
        app_directories=app_dirs,
        detected_apps=detect_installed_apps(),
    )


def resolve_configured_app(target: str, config: dict) -> str | None:
    apps = config.get("apps", {})
    normalized_target = normalize_name(target)
    system_name = platform.system().lower()

    for alias, command in apps.items():
        if normalize_name(alias) != normalized_target:
            continue
        if isinstance(command, dict):
            return command.get(system_name)
        return str(command)

    return None


def resolve_macos_app(target: str) -> str | None:
    normalized_target = normalize_name(target)
    if normalized_target in APP_ALIASES:
        return APP_ALIASES[normalized_target]

    for app_path in iter_macos_apps():
        if normalize_name(app_path.stem) == normalized_target:
            return app_path.stem

    for app_path in iter_macos_apps():
        app_name = normalize_name(app_path.stem)
        if normalized_target and (normalized_target in app_name or app_name in normalized_target):
            return app_path.stem

    return None


def launch_app(target: str, config: dict) -> str:
    configured = resolve_configured_app(target, config)
    system_name = platform.system().lower()

    if system_name == "darwin":
        app_name = configured or resolve_macos_app(target)
        if not app_name:
            return f"I could not find an installed macOS app named {target}."
        subprocess.Popen(["open", "-a", app_name])
        return f"Opening {app_name}."

    if system_name == "windows":
        launch_target = configured or target
        try:
            os.startfile(launch_target)  # type: ignore[attr-defined]
        except OSError as exc:
            return f"I could not open {target}: {exc}"
        return f"Opening {target}."

    launch_target = configured or target
    try:
        subprocess.Popen([launch_target])
    except OSError as exc:
        return f"I could not open {target}: {exc}"
    return f"Opening {target}."
