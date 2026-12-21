import pytest

from core.memory import JarvisMemory
from core.router import route_command
from skills.browser_actions import normalize_spoken_url, open_site, search_in_browser
from skills.code_fixer import propose_fix, resolve_project_file

COMMANDS = {"apps": {}, "scripts": {}}


@pytest.fixture
def memory(tmp_path):
    with JarvisMemory(str(tmp_path / "mem.db")) as mem:
        yield mem


@pytest.fixture
def opened():
    urls = []
    return urls, urls.append


# --------------------------------------------------------------- navegador
def test_normalize_spoken_url():
    assert normalize_spoken_url("github.com") == "https://github.com"
    assert normalize_spoken_url("github ponto com") == "https://github.com"
    assert normalize_spoken_url("https://www.google.com") == "https://www.google.com"
    assert normalize_spoken_url("file:///etc/passwd") is None
    assert normalize_spoken_url("usuario:senha@github.com") is None
    assert normalize_spoken_url("só um texto") is None


def test_open_site_and_search_use_opener(opened):
    urls, opener = opened
    assert "github.com" in open_site("github", opener=opener)
    search_in_browser("fluminense campeão", opener=opener)
    assert urls[0] == "https://github.com"
    assert urls[1].startswith("https://duckduckgo.com/?q=fluminense")


def test_router_browser_commands(memory, opened):
    urls, opener = opened
    route_command("abre o site github.com", COMMANDS, memory=memory, browser_opener=opener)
    route_command("abre o youtube", COMMANDS, memory=memory, browser_opener=opener)
    route_command(
        "pesquisa no navegador por previsão do tempo",
        COMMANDS,
        memory=memory,
        browser_opener=opener,
    )
    route_command("abre o navegador", COMMANDS, memory=memory, browser_opener=opener)
    assert urls == [
        "https://github.com",
        "https://www.youtube.com",
        "https://duckduckgo.com/?q=previs%C3%A3o+do+tempo",
        "https://www.google.com",
    ]


def test_router_unknown_app_still_not_browser(memory, opened):
    urls, opener = opened
    response = route_command(
        "abrir editor", COMMANDS, memory=memory, browser_opener=opener
    )
    assert "Aplicação não encontrada" in response
    assert urls == []


# --------------------------------------------------------- correção de código
@pytest.fixture
def project(tmp_path):
    target = tmp_path / "exemplo.py"
    target.write_text("import os\nimport sys\n\nprint(sys.argv)   \n", encoding="utf-8")
    return tmp_path, target


def test_proposal_does_not_apply_without_confirmation(memory, project):
    projects_dir, target = project
    original = target.read_text(encoding="utf-8")
    pending = {}
    response = route_command(
        "corrige o arquivo exemplo.py",
        COMMANDS,
        memory=memory,
        projects_dir=str(projects_dir),
        pending=pending,
    )
    assert "confirma" in response
    assert "import não usado: os" in response
    assert target.read_text(encoding="utf-8") == original  # nada aplicado
    assert "proposal" in pending


def test_apply_after_confirmation_creates_backup(memory, project):
    projects_dir, target = project
    pending = {}
    route_command(
        "corrige o arquivo exemplo ponto py",
        COMMANDS,
        memory=memory,
        projects_dir=str(projects_dir),
        pending=pending,
    )
    response = route_command(
        "confirma", COMMANDS, memory=memory, projects_dir=str(projects_dir), pending=pending
    )
    assert "Correção aplicada" in response
    fixed = target.read_text(encoding="utf-8")
    assert "import os" not in fixed
    assert "import sys" in fixed
    assert "print(sys.argv)\n" in fixed
    backup = projects_dir / "exemplo.py.bak"
    assert backup.exists()
    assert "import os" in backup.read_text(encoding="utf-8")
    assert pending == {}


def test_cancel_does_not_change_file(memory, project):
    projects_dir, target = project
    original = target.read_text(encoding="utf-8")
    pending = {}
    route_command(
        "arruma o código em exemplo.py",
        COMMANDS,
        memory=memory,
        projects_dir=str(projects_dir),
        pending=pending,
    )
    response = route_command(
        "cancela", COMMANDS, memory=memory, projects_dir=str(projects_dir), pending=pending
    )
    assert "descartada" in response
    assert target.read_text(encoding="utf-8") == original
    assert not (projects_dir / "exemplo.py.bak").exists()


def test_other_command_blocked_while_pending(memory, project):
    projects_dir, _ = project
    pending = {}
    route_command(
        "corrige o arquivo exemplo.py",
        COMMANDS,
        memory=memory,
        projects_dir=str(projects_dir),
        pending=pending,
    )
    response = route_command(
        "qual é meu nome", COMMANDS, memory=memory, pending=pending
    )
    assert "aguardando sua decisão" in response


def test_path_traversal_refused(memory, tmp_path):
    projects = tmp_path / "projetos"
    projects.mkdir()
    outside = tmp_path / "segredo.py"
    outside.write_text("import os\n", encoding="utf-8")
    assert resolve_project_file("../segredo.py", projects) is None
    assert resolve_project_file("/etc/passwd.py", projects) is None
    response = route_command(
        "corrige o arquivo ../segredo.py",
        COMMANDS,
        memory=memory,
        projects_dir=str(projects),
        pending={},
    )
    assert "não é permitido" in response or "não encontrei" in response
    assert outside.read_text(encoding="utf-8") == "import os\n"


def test_syntax_error_only_reported(tmp_path):
    target = tmp_path / "quebrado.py"
    target.write_text("def f(:\n", encoding="utf-8")
    proposal = propose_fix(target)
    assert not proposal.has_changes
    assert "erro de sintaxe" in proposal.summary()


def test_clean_file_no_changes(tmp_path):
    target = tmp_path / "limpo.py"
    target.write_text("import sys\n\nprint(sys.argv)\n", encoding="utf-8")
    proposal = propose_fix(target)
    assert not proposal.has_changes
    assert "não encontrei nada" in proposal.summary()
