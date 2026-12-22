import pytest

from core.memory import JarvisMemory
from core.router import route_command

COMMANDS = {"apps": {}, "scripts": {}}


@pytest.fixture
def memory(tmp_path):
    with JarvisMemory(str(tmp_path / "mem.db")) as mem:
        yield mem


def test_empty_command():
    assert route_command("", COMMANDS) == "Perdão, senhor, não entendi o comando."


def test_unknown_command():
    # Conversa livre cai no cérebro: piada tem resposta embutida.
    assert "senhor" in route_command("contar uma piada", COMMANDS)


def test_open_unknown_app():
    assert route_command("abrir editor", COMMANDS) == "Perdão, senhor. Aplicação não encontrada na lista permitida."


def test_run_unknown_script():
    assert route_command("rodar backup", COMMANDS) == "Perdão, senhor. Script não encontrado na lista permitida."


def test_learn_name_and_recall(memory):
    response = route_command("meu nome é silas", COMMANDS, memory=memory)
    assert "Prazer, Silas" in response
    assert route_command("qual é meu nome", COMMANDS, memory=memory) == "Seu nome é Silas, senhor."


def test_learn_free_fact_and_summary(memory):
    response = route_command(
        "lembra que eu torço pro fluminense", COMMANDS, memory=memory
    )
    assert "Anotado" in response
    summary = route_command("o que você lembra de mim", COMMANDS, memory=memory)
    assert "eu torço pro fluminense" in summary


def test_forget_name(memory):
    route_command("meu nome é silas", COMMANDS, memory=memory)
    assert "esqueci seu nome" in route_command(
        "esquece meu nome", COMMANDS, memory=memory
    )
    assert "ainda não me disse" in route_command(
        "qual é meu nome", COMMANDS, memory=memory
    )


def test_search_command_uses_search_fn(memory):
    seen = {}

    def fake_search(query):
        seen["query"] = query
        return f"Resultado para {query}."

    response = route_command(
        "pesquisa por fluminense campeão",
        COMMANDS,
        memory=memory,
        search_fn=fake_search,
    )
    assert seen["query"] == "fluminense campeão"
    assert response == "Resultado para fluminense campeão."


def test_search_on_internet_prefix(memory):
    response = route_command(
        "busca na internet previsão do tempo",
        COMMANDS,
        memory=memory,
        search_fn=lambda query: f"Busquei: {query}",
    )
    assert response == "Busquei: previsão do tempo"


def test_interactions_are_logged(memory):
    route_command("meu nome é silas", COMMANDS, memory=memory)
    recent = memory.recent_interactions()
    assert recent[-1]["command"] == "meu nome é silas"
