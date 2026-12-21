"""Testes do instalador/inicialização automática no Windows.

Os scripts .bat/.ps1 só executam no Windows, então aqui testamos o que
é testável em qualquer sistema: a resolução de caminhos em relação à
raiz do projeto (essencial quando o Windows inicia o Jarvis de outra
pasta), o log em modo silencioso (pythonw, sem terminal) e o conteúdo
essencial dos scripts de instalação.
"""

import sys
from pathlib import Path

from core.config import PROJECT_ROOT, load_commands, load_settings, resolve_project_path

ROOT = Path(__file__).resolve().parent.parent


def test_resolve_relative_path_against_project_root(tmp_path):
    resolved = resolve_project_path("data/jarvis_memory.db", tmp_path)
    assert resolved == str((tmp_path / "data" / "jarvis_memory.db").resolve())


def test_resolve_dot_is_project_root(tmp_path):
    assert resolve_project_path(".", tmp_path) == str(tmp_path.resolve())


def test_resolve_absolute_path_unchanged(tmp_path):
    absolute = tmp_path / "outro" / "arquivo.db"
    assert resolve_project_path(str(absolute), tmp_path) == str(absolute)


def test_resolve_memory_db_special_value():
    assert resolve_project_path(":memory:") == ":memory:"


def test_load_settings_paths_are_absolute(monkeypatch, tmp_path):
    for name in ("COMMANDS_FILE", "MEMORY_DB", "PROJECTS_DIR"):
        monkeypatch.delenv(name, raising=False)
    settings = load_settings(project_root=tmp_path)
    assert settings.commands_file == str(
        (tmp_path / "config" / "commands.yaml").resolve()
    )
    assert settings.memory_db == str(
        (tmp_path / "data" / "jarvis_memory.db").resolve()
    )
    assert settings.projects_dir == str(tmp_path.resolve())


def test_load_commands_relative_path_uses_project_root():
    # Mesmo chamado de outra pasta, encontra o exemplo do projeto.
    commands = load_commands("config/commands.yaml")
    assert "apps" in commands
    assert "scripts" in commands


def test_project_root_contains_main():
    assert (PROJECT_ROOT / "main.py").exists()


def test_setup_logging_creates_log_and_redirects_stdout(tmp_path, monkeypatch):
    from core import runtime as jarvis_runtime

    # Simula o pythonw.exe: sem terminal, stdout/stderr são None e um
    # print quebraria o programa se não fossem redirecionados ao log.
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    log_file = jarvis_runtime.setup_logging(project_root=tmp_path)
    try:
        assert log_file == tmp_path / "logs" / "jarvis.log"
        assert log_file.parent.is_dir()
        print("[TESTE] print em modo silencioso vai para o log")
        sys.stdout.flush()
        assert "modo silencioso" in log_file.read_text(encoding="utf-8")
    finally:
        if sys.stdout is not None:
            sys.stdout.close()


def test_installer_scripts_exist_and_are_safe():
    install_ps1 = (ROOT / "scripts" / "install_windows.ps1").read_text(
        encoding="utf-8"
    )
    uninstall_ps1 = (ROOT / "scripts" / "uninstall_windows.ps1").read_text(
        encoding="utf-8"
    )
    install_bat = (ROOT / "instalar_jarvis.bat").read_text(encoding="utf-8")
    uninstall_bat = (ROOT / "desinstalar_jarvis.bat").read_text(encoding="utf-8")
    start_bat = (ROOT / "iniciar_jarvis.bat").read_text(encoding="utf-8")

    # Instalador: venv, dependências, .env sem sobrescrever e atalho
    # na pasta Inicializar apontando para o pythonw (sem terminal).
    assert "-m', 'venv'" in install_ps1 or "-m venv" in install_ps1
    assert "requirements.txt" in install_ps1
    assert "GetFolderPath('Startup')" in install_ps1
    assert "pythonw.exe" in install_ps1
    assert "Jarvis Local Assistant.lnk" in install_ps1
    # Sem administrador, sem registro, sem baixar executáveis.
    assert "RunAs" not in install_ps1
    assert "HKCU" not in install_ps1 and "HKLM" not in install_ps1
    assert "Invoke-WebRequest" not in install_ps1
    assert "install_windows.ps1" in install_bat

    # Desinstalador: remove só o atalho, mantém projeto e memória.
    assert "Remove-Item $ShortcutPath" in uninstall_ps1
    assert "jarvis_memory" not in uninstall_ps1.split("Remove-Item")[1]
    assert "uninstall_windows.ps1" in uninstall_bat

    # Início manual silencioso usa o pythonw do .venv.
    assert ".venv\\Scripts\\pythonw.exe" in start_bat
    assert "main.py" in start_bat
