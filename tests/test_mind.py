import os
import random
from datetime import datetime, timedelta

from core.config import load_settings
from core.memory import JarvisMemory
from core.mind import Mind, mind_response
from core.router import route_command
from core.ui_state import UiState

COMMANDS = {"apps": {}, "scripts": {}}
NOW = datetime(2026, 12, 22, 10, 0)


def make_mind(memory=None, **kwargs):
    kwargs.setdefault("rng", random.Random(7))
    kwargs.setdefault("clock", lambda: NOW)
    return Mind(memory=memory or JarvisMemory(":memory:"), **kwargs)


def test_estado_persiste_na_memoria():
    memory = JarvisMemory(":memory:")
    mind = make_mind(memory)
    mind.note_interaction("obrigado, muito bom", now=NOW)
    mood = mind.state.mood
    reloaded = make_mind(memory)
    assert reloaded.state.mood == mood
    assert reloaded.state.interactions_today == 1


def test_elogio_sobe_humor_e_grosseria_baixa():
    mind = make_mind()
    before = mind.state.mood
    mind.note_interaction("obrigado, excelente trabalho", now=NOW)
    assert mind.state.mood > before
    praised = mind.state.mood
    mind.note_interaction("cala a boca, idiota", now=NOW)
    assert mind.state.mood < praised


def test_comandos_repetidos_cansam():
    mind = make_mind()
    for _ in range(3):
        mind.note_interaction("que horas", now=NOW)
    assert mind.state.energy < 70


def test_ociosidade_longa_sobe_saudade_e_baixa_curiosidade():
    mind = make_mind()
    mind.note_interaction("oi", now=NOW)
    curiosity = mind.state.curiosity
    later = NOW + timedelta(hours=6)
    mind.tick(later)
    assert mind.state.saudade > 10
    assert mind.state.curiosity < curiosity


def test_preferencias_nascem_das_conversas():
    mind = make_mind()
    mind.note_interaction("adoro música e violão", now=NOW)
    mind.note_interaction("o Fluminense joga hoje", now=NOW)
    prefs = mind.preferences()
    assert prefs["música"] > 30
    assert "Fluminense" in prefs
    assert "música" in mind.likes_text()
    assert "música" in mind.opinion_text("música")


def test_reflexao_guarda_no_diario_e_compartilha():
    mind = make_mind(share_probability=1.0)
    thought, share = mind.reflect(now=NOW)
    assert share is True
    assert thought.startswith("Senhor, estive pensando")
    diary = mind.diary()
    assert diary and diary[-1]["text"] == thought
    assert thought in mind.diary_text()
    assert mind.thought_text(now=NOW) == thought


def test_maybe_reflect_respeita_intervalo():
    mind = make_mind(reflect_minutes=45)
    assert mind.maybe_reflect(now=NOW) is None
    result = mind.maybe_reflect(now=NOW + timedelta(minutes=46))
    assert result is not None


def test_abertura_resume_ontem():
    memory = JarvisMemory(":memory:")
    mind = make_mind(memory)
    mind.reflect(now=NOW - timedelta(days=1))
    opening = mind.opening_reflection(now=NOW)
    assert opening and "Ontem" in opening


def test_status_responde_do_estado_real():
    mind = make_mind()
    mind.state.mood = 90
    mind.state.energy = 85
    text = mind.status_text(now=NOW)
    assert "muito bem-disposto" in text
    assert "90" in text


def test_honestidade_sobre_consciencia():
    mind = make_mind()
    for phrase in ("você é consciente", "você tem consciência",
                   "você pensa de verdade"):
        answer = mind_response(mind, phrase)
        assert answer is not None
        assert "simula" in answer.lower()
        assert "não" in answer.lower()


def test_comandos_da_mente_via_router():
    memory = JarvisMemory(":memory:")
    mind = make_mind(memory)
    assert "humor" in route_command(
        "como você está", COMMANDS, memory=memory, mind=mind)
    assert "estive pensando" in route_command(
        "o que você está pensando", COMMANDS, memory=memory, mind=mind).lower()
    assert "diário" in route_command(
        "o que você pensou hoje", COMMANDS, memory=memory, mind=mind)
    assert "gosto" in route_command(
        "do que você gosta", COMMANDS, memory=memory, mind=mind)


def test_mente_desligada_nao_responde_nem_evolui():
    mind = make_mind(enabled=False)
    mood = mind.state.mood
    mind.note_interaction("obrigado, excelente", now=NOW)
    assert mind.state.mood == mood
    assert mind_response(mind, "como você está") is None
    assert mind.maybe_reflect(now=NOW + timedelta(hours=2)) is None


def test_resposta_do_usuario_mexe_no_estado():
    mind = make_mind()
    before = mind.state.mood
    mind.note_answer("estou bem e animado", now=NOW)
    assert mind.state.mood > before
    mind.note_answer("estou cansado e triste", now=NOW)
    assert mind.state.curiosity > 60


def test_hud_da_tela_mostra_estado():
    mind = make_mind()
    mind.reflect(now=NOW, share=False)
    state = UiState()
    state.set_mind(mind.hud_state(now=NOW))
    line = state.mind_line()
    assert "humor" in line and "energia" in line
    assert state.mind["thought"]


def test_configuracao_da_mente(monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_MIND", "0")
    monkeypatch.setenv("JARVIS_MIND_REFLECT_MINUTES", "15")
    monkeypatch.setenv("JARVIS_MIND_SHARE_PROBABILITY", "2")
    settings = load_settings(project_root=tmp_path)
    assert settings.mind_enabled is False
    assert settings.mind_reflect_minutes == 15
    assert settings.mind_share_probability == 1.0  # limitado a 1

    monkeypatch.setenv("JARVIS_MIND", "talvez")
    monkeypatch.setenv("JARVIS_MIND_REFLECT_MINUTES", "abc")
    settings = load_settings(project_root=tmp_path)
    assert settings.mind_enabled is True  # fallback
    assert settings.mind_reflect_minutes == 45
