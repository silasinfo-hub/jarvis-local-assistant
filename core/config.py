import os
from dataclasses import dataclass
from pathlib import Path
import yaml
from dotenv import load_dotenv

# Raiz do projeto (pasta que contém main.py). Todos os caminhos
# relativos da configuração são resolvidos a partir daqui, e não da
# pasta atual do processo — assim o Jarvis funciona igual quando é
# iniciado automaticamente pelo Windows (atalho na pasta Inicializar),
# onde a pasta de trabalho pode ser outra.
PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class Settings:
    wake_word: str
    language: str
    tts_rate: int | None
    commands_file: str
    debug: bool
    memory_db: str = "data/jarvis_memory.db"
    # Pasta dos backups datados da memória (comando "faz backup da
    # sua memória"). Padrão: backups/ na raiz do projeto.
    memory_backup_dir: str = "backups"
    voice_style: str = "jarvis"
    voice_pitch: int | None = None
    voice_name: str | None = None
    projects_dir: str = "."
    # Microsoft 365 (opcional): tenant da empresa, ex. "minhaempresa"
    # em minhaempresa.sharepoint.com, e/ou URL direta do SharePoint.
    # Nenhuma senha é guardada: o login é feito pelo usuário no navegador.
    m365_tenant: str | None = None
    m365_sharepoint_url: str | None = None
    # Tela intuitiva (segundo monitor): ligada por padrão no Windows.
    ui_enabled: bool = True
    ui_position: str | None = None
    # Perguntas espontâneas: o Jarvis também puxa conversa.
    questions_enabled: bool = True
    # Minutos de ociosidade até uma pergunta espontânea (0 desliga).
    question_idle_minutes: float = 30
    # Chance (0 a 1) de emendar uma pergunta após responder.
    question_followup_probability: float = 0.25
    # Mente simulada: estado interno, diário e pensamentos espontâneos.
    mind_enabled: bool = True
    # Minutos entre reflexões/pensamentos espontâneos (0 desliga).
    mind_reflect_minutes: float = 45
    # Chance (0 a 1) de compartilhar um pensamento em voz alta.
    mind_share_probability: float = 0.35
    # Codificar de verdade (skills/code_writer.py): gera código com a
    # IA local, só salva/executa com confirmação do usuário.
    coder_enabled: bool = True
    # Pasta segura onde o código gerado é salvo. Padrão ~/JarvisProjetos.
    code_dir: str = "~/JarvisProjetos"
    # Timeout (segundos) ao executar um programa gerado para testar.
    code_run_timeout: float = 30


def _ui_enabled() -> bool:
    value = os.getenv("JARVIS_UI", "").strip().lower()
    if value in {"1", "true", "sim", "on"}:
        return True
    if value in {"0", "false", "nao", "não", "off"}:
        return False
    # Sem configuração: ligada no Windows, desligada nos demais
    # (servidor Linux sem display não precisa de janela).
    return os.name == "nt"


def _optional_int(name: str) -> int | None:
    value = os.getenv(name, "").strip()
    return int(value) if value else None


def _bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name, "").strip().lower()
    if value in {"1", "true", "sim", "on"}:
        return True
    if value in {"0", "false", "nao", "não", "off"}:
        return False
    return default


def _float_env(name: str, default: float) -> float:
    value = os.getenv(name, "").strip().replace(",", ".")
    if not value:
        return default
    try:
        return float(value)
    except ValueError:
        return default


def resolve_project_path(value: str, project_root: Path = PROJECT_ROOT) -> str:
    """Resolve ``value`` em relação à raiz do projeto, se for relativo.

    Caminhos absolutos e o banco em memória do SQLite (``:memory:``)
    são devolvidos sem alteração.
    """
    if value == ":memory:":
        return value
    path = Path(value).expanduser()
    if path.is_absolute():
        return str(path)
    return str((project_root / path).resolve())


def load_settings(project_root: Path = PROJECT_ROOT) -> Settings:
    # O .env fica na raiz do projeto, mesmo se o processo tiver sido
    # iniciado de outra pasta (ex.: inicialização automática no Windows).
    load_dotenv(project_root / ".env")
    # VOICE_RATE tem prioridade; TTS_RATE (nome antigo) continua aceito.
    # Sem nenhum dos dois, vale o padrão do estilo de voz (jarvis: 165).
    rate = _optional_int("VOICE_RATE")
    if rate is None:
        rate = _optional_int("TTS_RATE")
    return Settings(
        wake_word=os.getenv("WAKE_WORD", "jarvis").lower(),
        language=os.getenv("LANGUAGE", "pt-BR"),
        tts_rate=rate,
        commands_file=resolve_project_path(
            os.getenv("COMMANDS_FILE", "config/commands.yaml"), project_root
        ),
        debug=os.getenv("DEBUG", "true").lower() == "true",
        memory_db=resolve_project_path(
            os.getenv("MEMORY_DB", "data/jarvis_memory.db"), project_root
        ),
        memory_backup_dir=resolve_project_path(
            os.getenv("MEMORY_BACKUP_DIR", "backups"), project_root
        ),
        voice_style=os.getenv("VOICE_STYLE", "jarvis").lower(),
        voice_pitch=_optional_int("VOICE_PITCH"),
        voice_name=os.getenv("VOICE_NAME", "").strip() or None,
        projects_dir=resolve_project_path(
            os.getenv("PROJECTS_DIR", "."), project_root
        ),
        m365_tenant=os.getenv("M365_TENANT", "").strip() or None,
        m365_sharepoint_url=os.getenv("M365_SHAREPOINT_URL", "").strip() or None,
        ui_enabled=_ui_enabled(),
        ui_position=os.getenv("JARVIS_UI_POSITION", "").strip() or None,
        questions_enabled=_bool_env("JARVIS_QUESTIONS", True),
        question_idle_minutes=max(
            0.0, _float_env("JARVIS_QUESTION_IDLE_MINUTES", 30)),
        question_followup_probability=min(1.0, max(
            0.0, _float_env("JARVIS_QUESTION_FOLLOWUP_PROBABILITY", 0.25))),
        mind_enabled=_bool_env("JARVIS_MIND", True),
        mind_reflect_minutes=max(
            0.0, _float_env("JARVIS_MIND_REFLECT_MINUTES", 45)),
        mind_share_probability=min(1.0, max(
            0.0, _float_env("JARVIS_MIND_SHARE_PROBABILITY", 0.35))),
        coder_enabled=_bool_env("JARVIS_CODER", True),
        code_dir=os.getenv("JARVIS_CODE_DIR", "").strip()
        or "~/JarvisProjetos",
        code_run_timeout=min(300.0, max(
            1.0, _float_env("JARVIS_CODE_RUN_TIMEOUT", 30))),
    )


def load_commands(path: str) -> dict:
    file_path = Path(resolve_project_path(path))
    if not file_path.exists():
        fallback = PROJECT_ROOT / "config" / "commands.example.yaml"
        file_path = fallback if fallback.exists() else file_path

    if not file_path.exists():
        return {"apps": {}, "scripts": {}}

    with file_path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {"apps": {}, "scripts": {}}
