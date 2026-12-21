"""Testes da lógica da tela do Jarvis (sem display/Tkinter)."""

import os

from core.config import load_settings
from core.ui_state import DEFAULT_GEOMETRY, MAX_HISTORY, UiState, parse_geometry


def test_status_flow_and_labels():
    state = UiState()
    assert state.status == "iniciando"
    state.set_status("ouvindo")
    assert "Ouvindo" in state.status_label
    state.set_status("status-invalido")
    assert state.status == "ouvindo"  # inválido é ignorado


def test_heard_and_responded_update_state_and_history():
    state = UiState()
    state.heard("status do sistema")
    assert state.status == "pensando"
    assert state.last_heard == "status do sistema"
    state.responded("Às suas ordens, senhor. CPU em 10%.")
    assert state.status == "respondendo"
    assert state.history_lines() == [
        "Você: status do sistema",
        "Jarvis: Às suas ordens, senhor. CPU em 10%.",
    ]


def test_history_is_capped():
    state = UiState()
    for i in range(MAX_HISTORY + 5):
        state.heard(f"comando {i}")
        state.responded(f"resposta {i}")
    assert len(state.history) == MAX_HISTORY
    assert state.history[-1] == (f"comando {MAX_HISTORY + 4}",
                                  f"resposta {MAX_HISTORY + 4}")


def test_parse_geometry():
    assert parse_geometry("1200x800") == "1200x800"
    assert parse_geometry("1200x800+1920+0") == "1200x800+1920+0"
    assert parse_geometry("800x600-10+20") == "800x600-10+20"
    assert parse_geometry(None) == DEFAULT_GEOMETRY
    assert parse_geometry("") == DEFAULT_GEOMETRY
    assert parse_geometry("grande") == DEFAULT_GEOMETRY
    assert parse_geometry("10x10") == DEFAULT_GEOMETRY


def test_ui_env_parsing(monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_UI", "0")
    monkeypatch.setenv("JARVIS_UI_POSITION", "1200x800+1920+0")
    settings = load_settings(project_root=tmp_path)
    assert settings.ui_enabled is False
    assert settings.ui_position == "1200x800+1920+0"

    monkeypatch.setenv("JARVIS_UI", "1")
    assert load_settings(project_root=tmp_path).ui_enabled is True

    monkeypatch.delenv("JARVIS_UI")
    monkeypatch.delenv("JARVIS_UI_POSITION", raising=False)
    settings = load_settings(project_root=tmp_path)
    # Sem configuração: ligada só no Windows.
    assert settings.ui_enabled is (os.name == "nt")
    assert settings.ui_position is None
