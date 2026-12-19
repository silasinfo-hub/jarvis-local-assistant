from core.router import route_command

COMMANDS = {"apps": {}, "scripts": {}}


def test_empty_command():
    assert route_command("", COMMANDS) == "Não entendi o comando."


def test_unknown_command():
    assert "Comando não reconhecido" in route_command("contar uma piada", COMMANDS)


def test_open_unknown_app():
    assert route_command("abrir editor", COMMANDS) == "Aplicação não encontrada na lista permitida."


def test_run_unknown_script():
    assert route_command("rodar backup", COMMANDS) == "Script não encontrado na lista permitida."
