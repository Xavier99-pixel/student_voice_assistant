"""Three-step listening profile training for Astra."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime
import errno
import json
from pathlib import Path
import statistics
from typing import Callable

from os_adapter import detect_system_profile


PROFILE_VERSION = 1
TRAINING_PHRASES = [
    "Hello Astra, I am ready to study",
    "Open Chrome and search machine learning",
    "Remind me to submit my assignment tomorrow",
]

ProgressCallback = Callable[[str], None]


@dataclass
class VoiceProfile:
    version: int
    created_at: str
    updated_at: str
    student_name: str
    microphone_index: int | None
    energy_threshold: float
    dynamic_energy_threshold: bool
    pause_threshold: float
    timeout: int
    phrase_time_limit: int
    training_phrases: list[str]
    successful_samples: int
    system_profile: dict

    def to_dict(self) -> dict:
        return asdict(self)


def profile_path(base_dir: str | Path, config: dict) -> Path:
    return Path(base_dir) / config.get("voice_profile_path", "voice_profile.json")


def profile_exists(base_dir: str | Path, config: dict) -> bool:
    return profile_path(base_dir, config).exists()


def load_voice_profile(base_dir: str | Path, config: dict) -> VoiceProfile | None:
    path = profile_path(base_dir, config)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return VoiceProfile(**data)


def save_voice_profile(base_dir: str | Path, config: dict, profile: VoiceProfile) -> Path:
    path = profile_path(base_dir, config)
    try:
        path.write_text(json.dumps(profile.to_dict(), indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        if exc.errno == errno.ENOSPC:
            raise RuntimeError(
                "Your Mac is out of storage, so I could not save the voice profile. "
                "Free at least 1 GB, then click Train again."
            ) from exc
        raise
    return path


def delete_voice_profile(base_dir: str | Path, config: dict) -> bool:
    path = profile_path(base_dir, config)
    if not path.exists():
        return False
    path.unlink()
    return True


def list_microphones() -> list[str]:
    try:
        import speech_recognition as sr
    except ImportError:
        return []
    try:
        return list(sr.Microphone.list_microphone_names())
    except Exception:
        return []


class VoiceTrainer:
    def __init__(self, config: dict, base_dir: str | Path, speaker: Callable[[str], None] | None = None):
        self.config = config
        self.base_dir = Path(base_dir)
        self.speaker = speaker or (lambda text: None)

    def train(self, progress: ProgressCallback | None = None) -> VoiceProfile:
        progress = progress or (lambda text: None)
        self._tell(progress, "Step 1 of 3: checking your Mac, microphone, and assistant environment.")

        try:
            import speech_recognition as sr
        except ImportError as exc:
            raise RuntimeError("SpeechRecognition is missing. Install requirements first.") from exc

        recognizer = sr.Recognizer()
        microphone_index = self.config.get("microphone_index")
        energy_samples: list[float] = []
        successful_samples = 0

        with sr.Microphone(device_index=microphone_index) as source:
            self._tell(progress, "Step 2 of 3: stay quiet for a moment while I learn the room noise.")
            recognizer.adjust_for_ambient_noise(
                source,
                duration=float(self.config.get("ambient_calibration_seconds", 1.2)),
            )
            energy_samples.append(float(recognizer.energy_threshold))

            self._tell(progress, "Step 3 of 3: repeat three short training phrases after me.")
            for phrase in TRAINING_PHRASES:
                self._tell(progress, f"Say: {phrase}")
                try:
                    audio = recognizer.listen(
                        source,
                        timeout=int(self.config.get("training_timeout", 8)),
                        phrase_time_limit=int(self.config.get("phrase_time_limit", 8)),
                    )
                    heard = recognizer.recognize_google(audio)
                    progress(f"Heard: {heard}")
                    successful_samples += 1
                    energy_samples.append(float(recognizer.energy_threshold))
                except sr.WaitTimeoutError:
                    progress("No phrase heard. I will keep the calibration and continue.")
                except sr.UnknownValueError:
                    progress("I heard audio, but could not read the words clearly.")
                except sr.RequestError as exc:
                    progress(f"Speech service error during training: {exc}")

        now = datetime.now().isoformat(timespec="seconds")
        energy_threshold = statistics.median(energy_samples) if energy_samples else 300.0
        profile = VoiceProfile(
            version=PROFILE_VERSION,
            created_at=now,
            updated_at=now,
            student_name=self.config.get("student_name", "Student"),
            microphone_index=microphone_index,
            energy_threshold=round(float(energy_threshold), 2),
            dynamic_energy_threshold=True,
            pause_threshold=float(self.config.get("pause_threshold", 0.8)),
            timeout=int(self.config.get("listen_timeout", 8)),
            phrase_time_limit=int(self.config.get("phrase_time_limit", 10)),
            training_phrases=TRAINING_PHRASES,
            successful_samples=successful_samples,
            system_profile=detect_system_profile().to_dict(),
        )
        save_voice_profile(self.base_dir, self.config, profile)
        self._tell(progress, "Training complete. I saved your local listening profile.")
        return profile

    def _tell(self, progress: ProgressCallback, text: str) -> None:
        progress(text)
        self.speaker(text)
