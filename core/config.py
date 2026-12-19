import os
from dataclasses import dataclass
from pathlib import Path
import yaml
from dotenv import load_dotenv


@dataclass
class Settings:
    wake_word: str
    language: str
    tts_rate: int
    commands_file: str
    debug: bool


def load_settings() -> Settings:
    load_dotenv()
    return Settings(
        wake_word=os.getenv("WAKE_WORD", "jarvis").lower(),
        language=os.getenv("LANGUAGE", "pt-BR"),
        tts_rate=int(os.getenv("TTS_RATE", "180")),
        commands_file=os.getenv("COMMANDS_FILE", "config/commands.yaml"),
        debug=os.getenv("DEBUG", "true").lower() == "true",
    )


def load_commands(path: str) -> dict:
    file_path = Path(path)
    if not file_path.exists():
        fallback = Path("config/commands.example.yaml")
        file_path = fallback if fallback.exists() else file_path

    if not file_path.exists():
        return {"apps": {}, "scripts": {}}

    with file_path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {"apps": {}, "scripts": {}}
