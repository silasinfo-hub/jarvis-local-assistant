"""Testes das perguntas espontâneas do Jarvis (core/questions.py)."""

import random
from datetime import datetime, timedelta

from core.config import load_settings
from core.memory import JarvisMemory
from core.questions import (
    QUESTION_BANK,
    QuestionEngine,
    greeting_for_hour,
    is_command_like,
    period_for_hour,
    pick_question,
)


def _engine(memory=None, now=None, **kwargs):
    kwargs.setdefault("rng", random.Random(42))
    if now is not None:
        kwargs.setdefault("clock", lambda: now)
    return QuestionEngine(memory=memory, **kwargs)


# --------------------------------------------------------------- seleção
def test_periodo_do_dia():
    assert period_for_hour(8) == "manha"
    assert period_for_hour(15) == "tarde"
    assert period_for_hour(21) == "noite"
    assert period_for_hour(3) == "noite"
    assert greeting_for_hour(8).startswith("Bom dia")
    assert greeting_for_hour(15).startswith("Boa tarde")
    assert greeting_for_hour(21).startswith("Boa noite")


def test_pick_evita_recentes():
    todas = QUESTION_BANK["manha"]
    recentes = todas[:-1]  # só uma sobra fora da lista
    q = pick_question(["manha"], recent=recentes, rng=random.Random(1))
    assert q.text == todas[-1]
    assert q.context == "manha"


def test_pick_sem_opcao_fresca_nao_trava():
    q = pick_question(["manha"], recent=QUESTION_BANK["manha"],
                      rng=random.Random(1))
    assert q.text in QUESTION_BANK["manha"]


def test_abertura_pergunta_do_periodo_e_nao_repete():
    memory = JarvisMemory(":memory:")
    manha = datetime(2026, 12, 22, 8, 0)
    engine = _engine(memory, now=manha)
    texto, pergunta = engine.greeting_text(manha)
    assert texto.startswith("Bom dia, senhor.")
    assert pergunta is not None and pergunta.context == "manha"
    assert pergunta.text in texto
    engine.confirm_asked(pergunta, manha)

    # Nova abertura (outro dia) não repete a pergunta anterior.
    engine2 = _engine(memory, now=manha + timedelta(days=1))
    _, outra = engine2.greeting_text(manha + timedelta(days=1))
    assert outra.text != pergunta.text
    memory.close()


def test_abertura_desligada():
    engine = _engine(now=datetime(2026, 12, 22, 8, 0), enabled=False)
    texto, pergunta = engine.greeting_text()
    assert pergunta is None
    assert "às suas ordens" in texto


# -------------------------------------------------------------- ociosidade
def test_ociosidade_respeita_intervalo():
    inicio = datetime(2026, 12, 22, 10, 0)
    engine = _engine(now=inicio, idle_minutes=30)
    assert engine.idle_question(inicio + timedelta(minutes=29)) is None
    assert engine.idle_question(inicio + timedelta(minutes=31)) is not None


def test_ociosidade_desligada_com_zero():
    inicio = datetime(2026, 12, 22, 10, 0)
    engine = _engine(now=inicio, idle_minutes=0)
    assert engine.idle_question(inicio + timedelta(hours=5)) is None


def test_interacao_zera_ociosidade():
    inicio = datetime(2026, 12, 22, 10, 0)
    engine = _engine(now=inicio, idle_minutes=30)
    engine.note_interaction(inicio + timedelta(minutes=40))
    assert engine.idle_question(inicio + timedelta(minutes=60)) is None
    assert engine.idle_question(inicio + timedelta(minutes=71)) is not None


def test_nao_pergunta_com_pergunta_pendente():
    inicio = datetime(2026, 12, 22, 10, 0)
    engine = _engine(now=inicio, idle_minutes=30,
                     followup_probability=1.0)
    _, pergunta = engine.greeting_text(inicio)
    engine.confirm_asked(pergunta, inicio)
    assert engine.idle_question(inicio + timedelta(minutes=2)) is None
    assert engine.maybe_followup(inicio + timedelta(minutes=2)) is None


# -------------------------------------------------------------- continuação
def test_followup_probabilidade():
    agora = datetime(2026, 12, 22, 10, 0)
    nunca = _engine(now=agora, followup_probability=0.0)
    assert nunca.maybe_followup(agora) is None
    sempre = _engine(now=agora, followup_probability=1.0)
    assert sempre.maybe_followup(agora) is not None
    desligado = _engine(now=agora, followup_probability=1.0, enabled=False)
    assert desligado.maybe_followup(agora) is None


# ---------------------------------------------------------------- resposta
def test_resposta_registra_humor_e_comenta():
    memory = JarvisMemory(":memory:")
    agora = datetime(2026, 12, 22, 8, 0)
    engine = _engine(memory, now=agora)
    _, pergunta = engine.greeting_text(agora)
    engine.confirm_asked(pergunta, agora)
    assert engine.awaiting_answer(agora + timedelta(minutes=1))

    comentario = engine.answer_pending(
        "dormi bem, acordei animado", agora + timedelta(minutes=1))
    assert comentario  # comentário natural, não vazio
    assert memory.get_fact("humor_2026-12-22") == "dormi bem, acordei animado"
    assert not engine.awaiting_answer(agora + timedelta(minutes=2))
    memory.close()


def test_resposta_triste_comentario_de_apoio():
    agora = datetime(2026, 12, 22, 21, 0)
    engine = _engine(now=agora)
    _, pergunta = engine.greeting_text(agora)
    engine.confirm_asked(pergunta, agora)
    comentario = engine.answer_pending("foi um dia bem cansativo e difícil",
                                       agora)
    assert "senhor" in comentario


def test_comando_vence_a_pergunta():
    agora = datetime(2026, 12, 22, 8, 0)
    engine = _engine(now=agora)
    _, pergunta = engine.greeting_text(agora)
    engine.confirm_asked(pergunta, agora)
    assert is_command_like("abre o youtube")
    assert engine.answer_pending("abre o youtube", agora) is None
    assert not engine.awaiting_answer(agora)


def test_janela_de_resposta_expira():
    agora = datetime(2026, 12, 22, 8, 0)
    engine = _engine(now=agora)
    _, pergunta = engine.greeting_text(agora)
    engine.confirm_asked(pergunta, agora)
    tarde = agora + timedelta(minutes=30)
    assert not engine.awaiting_answer(tarde)
    assert engine.answer_pending("dormi bem", tarde) is None


def test_sem_pergunta_pendente_sem_resposta():
    engine = _engine(now=datetime(2026, 12, 22, 8, 0))
    assert engine.answer_pending("oi") is None


def test_estado_interno_fora_do_resumo():
    memory = JarvisMemory(":memory:")
    agora = datetime(2026, 12, 22, 8, 0)
    engine = _engine(memory, now=agora)
    _, pergunta = engine.greeting_text(agora)
    engine.confirm_asked(pergunta, agora)
    resumo = memory.summary_for_user()
    assert "_perguntas_recentes" not in resumo
    assert pergunta.text not in resumo
    memory.close()


# ------------------------------------------------------------- configuração
def test_configuracao_perguntas(monkeypatch, tmp_path):
    monkeypatch.setenv("JARVIS_QUESTIONS", "0")
    monkeypatch.setenv("JARVIS_QUESTION_IDLE_MINUTES", "45")
    monkeypatch.setenv("JARVIS_QUESTION_FOLLOWUP_PROBABILITY", "0,5")
    settings = load_settings(project_root=tmp_path)
    assert settings.questions_enabled is False
    assert settings.question_idle_minutes == 45
    assert settings.question_followup_probability == 0.5


def test_configuracao_perguntas_padrao_e_limites(monkeypatch, tmp_path):
    for var in ("JARVIS_QUESTIONS", "JARVIS_QUESTION_IDLE_MINUTES",
                "JARVIS_QUESTION_FOLLOWUP_PROBABILITY"):
        monkeypatch.delenv(var, raising=False)
    settings = load_settings(project_root=tmp_path)
    assert settings.questions_enabled is True
    assert settings.question_idle_minutes == 30
    assert settings.question_followup_probability == 0.25

    monkeypatch.setenv("JARVIS_QUESTION_FOLLOWUP_PROBABILITY", "7")
    monkeypatch.setenv("JARVIS_QUESTION_IDLE_MINUTES", "abc")
    settings = load_settings(project_root=tmp_path)
    assert settings.question_followup_probability == 1.0
    assert settings.question_idle_minutes == 30  # inválido volta ao padrão
