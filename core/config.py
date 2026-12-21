import os
from dataclasses import dataclass
from pathlib import Path
import yaml
from dotenv import load_dotenv


@dataclass
class Settings:
    wake_word: str
    language: str
    tts_rate: int | None
    commands_file: str
    debug: bool
    memory_db: str = "data/jarvis_memory.db"
    voice_style: str = "jarvis"
    voice_pitch: int | None = None
    voice_name: str | None = None
    projects_dir: str = "."
    # Microsoft 365 (opcional): tenant da empresa, ex. "minhaempresa"
    # em minhaempresa.sharepoint.com, e/ou URL direta do SharePoint.
    # Nenhuma senha é guardada: o login é feito pelo usuário no navegador.
    m365_tenant: str | None = None
    m365_sharepoint_url: str | None = None


def _optional_int(name: str) -> int | None:
    value = os.getenv(name, "").strip()
    return int(value) if value else None


def load_settings() -> Settings:
    load_dotenv()
    # VOICE_RATE tem prioridade; TTS_RATE (nome antigo) continua aceito.
    # Sem nenhum dos dois, vale o padrão do estilo de voz (jarvis: 165).
    rate = _optional_int("VOICE_RATE")
    if rate is None:
        rate = _optional_int("TTS_RATE")
    return Settings(
        wake_word=os.getenv("WAKE_WORD", "jarvis").lower(),
        language=os.getenv("LANGUAGE", "pt-BR"),
        tts_rate=rate,
        commands_file=os.getenv("COMMANDS_FILE", "config/commands.yaml"),
        debug=os.getenv("DEBUG", "true").lower() == "true",
        memory_db=os.getenv("MEMORY_DB", "data/jarvis_memory.db"),
        voice_style=os.getenv("VOICE_STYLE", "jarvis").lower(),
        voice_pitch=_optional_int("VOICE_PITCH"),
        voice_name=os.getenv("VOICE_NAME", "").strip() or None,
        projects_dir=os.getenv("PROJECTS_DIR", "."),
        m365_tenant=os.getenv("M365_TENANT", "").strip() or None,
        m365_sharepoint_url=os.getenv("M365_SHAREPOINT_URL", "").strip() or None,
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
