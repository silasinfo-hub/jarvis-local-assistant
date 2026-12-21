import pytest

from core.memory import JarvisMemory
from core.router import route_command
from skills.m365_actions import (
    normalize_tenant,
    open_sharepoint,
    sharepoint_url,
    validate_sharepoint_url,
)

COMMANDS = {"apps": {}, "scripts": {}}


@pytest.fixture
def memory(tmp_path):
    with JarvisMemory(str(tmp_path / "mem.db")) as mem:
        yield mem


@pytest.fixture
def opened():
    urls = []
    return urls, urls.append


# ------------------------------------------------------------ configuração
def test_normalize_tenant():
    assert normalize_tenant("minhaempresa") == "minhaempresa"
    assert normalize_tenant("MinhaEmpresa.sharepoint.com") == "minhaempresa"
    assert normalize_tenant("https://minhaempresa.sharepoint.com/") == "minhaempresa"
    assert normalize_tenant("") is None
    assert normalize_tenant(None) is None
    assert normalize_tenant("minha empresa") is None
    assert normalize_tenant("https://exemplo.com") is None
    assert normalize_tenant("usuario:senha@minhaempresa") is None


def test_validate_sharepoint_url():
    assert (
        validate_sharepoint_url("https://minhaempresa.sharepoint.com/sites/ti")
        == "https://minhaempresa.sharepoint.com/sites/ti"
    )
    assert validate_sharepoint_url("http://minhaempresa.sharepoint.com") is None
    assert validate_sharepoint_url("https://exemplo.com") is None
    assert (
        validate_sharepoint_url("https://usuario:senha@minhaempresa.sharepoint.com")
        is None
    )
    assert validate_sharepoint_url("") is None


def test_sharepoint_url_priority():
    # URL configurada tem prioridade sobre o tenant.
    assert sharepoint_url(
        tenant="outra", configured_url="https://minhaempresa.sharepoint.com/sites/ti"
    ) == ("https://minhaempresa.sharepoint.com/sites/ti", True)
    assert sharepoint_url(tenant="minhaempresa") == (
        "https://minhaempresa.sharepoint.com",
        True,
    )
    assert sharepoint_url() == ("https://www.office.com/launch/sharepoint", False)
    # Configuração inválida cai para a página genérica.
    assert sharepoint_url(tenant="minha empresa") == (
        "https://www.office.com/launch/sharepoint",
        False,
    )


def test_open_sharepoint_invalid_config_warns(opened):
    urls, opener = opened
    response = open_sharepoint(opener=opener, tenant="minha empresa")
    assert urls == ["https://www.office.com/launch/sharepoint"]
    assert "M365_TENANT" in response
    assert "não é válido" in response


# --------------------------------------------------------------- roteamento
def test_router_sharepoint_without_tenant(memory, opened, monkeypatch):
    monkeypatch.delenv("M365_TENANT", raising=False)
    monkeypatch.delenv("M365_SHAREPOINT_URL", raising=False)
    urls, opener = opened
    response = route_command(
        "abre o sharepoint", COMMANDS, memory=memory, browser_opener=opener
    )
    assert urls == ["https://www.office.com/launch/sharepoint"]
    assert "login" in response
    assert "M365_TENANT" in response  # avisa como configurar a empresa


def test_router_sharepoint_with_tenant(memory, opened):
    urls, opener = opened
    route_command(
        "abre meu sharepoint",
        COMMANDS,
        memory=memory,
        browser_opener=opener,
        m365_tenant="minhaempresa",
    )
    assert urls == ["https://minhaempresa.sharepoint.com"]


def test_router_sharepoint_with_configured_url(memory, opened):
    urls, opener = opened
    route_command(
        "acessa o sharepoint",
        COMMANDS,
        memory=memory,
        browser_opener=opener,
        m365_sharepoint_url="https://minhaempresa.sharepoint.com/sites/ti",
    )
    assert urls == ["https://minhaempresa.sharepoint.com/sites/ti"]


def test_router_exchange_outlook_and_m365(memory, opened):
    urls, opener = opened
    for command in (
        "abre o exchange",
        "abre meu e-mail do trabalho",
        "abre o outlook",
        "abre o microsoft 365",
        "abre o office",
    ):
        route_command(command, COMMANDS, memory=memory, browser_opener=opener)
    assert urls == [
        "https://outlook.office.com/mail/",
        "https://outlook.office.com/mail/",
        "https://outlook.office.com/mail/",
        "https://www.office.com",
        "https://www.office.com",
    ]


def test_router_sharepoint_search_with_and_without_tenant(memory, opened, monkeypatch):
    monkeypatch.delenv("M365_TENANT", raising=False)
    monkeypatch.delenv("M365_SHAREPOINT_URL", raising=False)
    urls, opener = opened
    route_command(
        "pesquisa no sharepoint por relatório mensal",
        COMMANDS,
        memory=memory,
        browser_opener=opener,
        m365_tenant="minhaempresa",
    )
    route_command(
        "busca no sharepoint contrato",
        COMMANDS,
        memory=memory,
        browser_opener=opener,
    )
    assert urls[0] == (
        "https://minhaempresa.sharepoint.com/_layouts/15/search.aspx/"
        "?q=relat%C3%B3rio+mensal"
    )
    assert urls[1] == "https://www.office.com/search?q=contrato"


def test_router_outlook_search(memory, opened):
    urls, opener = opened
    route_command(
        "pesquisa no outlook por chamado 123",
        COMMANDS,
        memory=memory,
        browser_opener=opener,
    )
    assert urls == ["https://outlook.office.com/mail/search?q=chamado+123"]


def test_existing_commands_intact(memory, opened):
    urls, opener = opened
    route_command("abre o youtube", COMMANDS, memory=memory, browser_opener=opener)
    response = route_command(
        "abrir editor", COMMANDS, memory=memory, browser_opener=opener
    )
    assert urls == ["https://www.youtube.com"]
    assert "Aplicação não encontrada" in response
