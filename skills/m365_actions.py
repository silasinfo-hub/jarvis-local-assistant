"""Abertura segura do Microsoft 365 (SharePoint e Exchange/Outlook).

O Jarvis apenas pede ao sistema operacional para abrir uma página
conhecida da Microsoft no navegador padrão do usuário. O login é
sempre feito pelo próprio usuário, na tela do navegador: o Jarvis
nunca pede, guarda ou digita senha, código de MFA ou qualquer
credencial.

Também não há controle remoto de tela, mouse ou teclado, nem cliques
em elementos da página. Ações que alteram dados — enviar e-mail,
apagar ou compartilhar arquivos, etc. — não são executadas aqui: o
Jarvis abre a tela e o usuário faz, ou pede ajuda à Maia.
"""

import re
import webbrowser
from urllib.parse import quote_plus, urlparse

MICROSOFT_365_URL = "https://www.office.com"
SHAREPOINT_GENERIC_URL = "https://www.office.com/launch/sharepoint"
OUTLOOK_WEB_URL = "https://outlook.office.com/mail/"

# Nome do tenant: só letras, números e hífen (ex.: "minhaempresa" em
# minhaempresa.sharepoint.com).
_TENANT_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$")


def normalize_tenant(tenant: str | None) -> str | None:
    """Normaliza o tenant configurado, ou ``None`` se inválido/vazio.

    Aceita "minhaempresa", "minhaempresa.sharepoint.com" e a URL
    "https://minhaempresa.sharepoint.com". Qualquer outra coisa
    (espaços, outros domínios, credenciais) é recusada.
    """
    if not tenant:
        return None
    text = tenant.strip().lower().strip("/")
    if "://" in text:
        scheme, text = text.split("://", 1)
        if scheme != "https":
            return None
    text = text.split("/", 1)[0]
    if text.endswith(".sharepoint.com"):
        text = text[: -len(".sharepoint.com")]
    if not _TENANT_RE.match(text):
        return None
    return text


def validate_sharepoint_url(url: str | None) -> str | None:
    """Valida uma URL de SharePoint configurada, ou ``None``.

    Só aceita https em domínio ``*.sharepoint.com``, sem usuário/senha
    embutidos. Um caminho (site específico) é permitido.
    """
    if not url:
        return None
    text = url.strip()
    parsed = urlparse(text)
    if parsed.scheme != "https":
        return None
    if parsed.username or parsed.password:
        return None
    host = (parsed.hostname or "").lower()
    if not host.endswith(".sharepoint.com"):
        return None
    return text


def sharepoint_url(
    tenant: str | None = None, configured_url: str | None = None
) -> tuple[str, bool]:
    """URL do SharePoint e se ela é específica da empresa.

    Prioridade: ``M365_SHAREPOINT_URL`` válida, depois o tenant
    (``https://<tenant>.sharepoint.com``) e, sem configuração, a
    página genérica da Microsoft.
    """
    valid = validate_sharepoint_url(configured_url)
    if valid:
        return valid, True
    normalized = normalize_tenant(tenant)
    if normalized:
        return f"https://{normalized}.sharepoint.com", True
    return SHAREPOINT_GENERIC_URL, False


def _config_warning(tenant: str | None, configured_url: str | None) -> str:
    """Aviso falado quando há configuração presente, mas inválida."""
    if configured_url and not validate_sharepoint_url(configured_url):
        return (
            " Aviso: a M365_SHAREPOINT_URL configurada não é válida; "
            "confira o arquivo .env."
        )
    if tenant and not normalize_tenant(tenant):
        return " Aviso: o M365_TENANT configurado não é válido; confira o arquivo .env."
    return ""


def open_microsoft_365(opener=webbrowser.open) -> str:
    """Abre a página inicial do Microsoft 365 no navegador."""
    opener(MICROSOFT_365_URL)
    return (
        "Pois não, senhor. Abrindo o Microsoft 365 no navegador. "
        "Faça login com a sua conta, se a Microsoft pedir."
    )


def open_sharepoint(
    opener=webbrowser.open,
    tenant: str | None = None,
    configured_url: str | None = None,
) -> str:
    """Abre o SharePoint (da empresa, se configurado) no navegador."""
    url, is_company = sharepoint_url(tenant, configured_url)
    opener(url)
    warning = _config_warning(tenant, configured_url)
    if is_company:
        return (
            "Pois não, senhor. Abrindo o SharePoint da sua empresa no "
            f"navegador. Faça login com a sua conta, se a Microsoft pedir.{warning}"
        )
    return (
        "Pois não, senhor. Abrindo o SharePoint no navegador. Faça login "
        "com a sua conta do trabalho; para abrir direto no SharePoint da "
        f"empresa, configure M365_TENANT no arquivo .env.{warning}"
    )


def open_outlook(opener=webbrowser.open) -> str:
    """Abre o Outlook na web (Exchange) no navegador."""
    opener(OUTLOOK_WEB_URL)
    return (
        "Pois não, senhor. Abrindo o Outlook na web, do Exchange, no "
        "navegador. Faça login com a sua conta, se a Microsoft pedir."
    )


def search_sharepoint(
    query: str,
    opener=webbrowser.open,
    tenant: str | None = None,
    configured_url: str | None = None,
) -> str:
    """Abre a busca do SharePoint com o termo ditado.

    Com tenant/URL da empresa configurados, usa a página de busca do
    próprio SharePoint; sem configuração, abre a busca do Microsoft
    365, que também encontra arquivos do SharePoint após o login.
    """
    query = query.strip(" .")
    if not query:
        return "Perdão, senhor, o que devo pesquisar no SharePoint?"
    url, is_company = sharepoint_url(tenant, configured_url)
    if is_company:
        parsed = urlparse(url)
        search_url = (
            f"https://{parsed.hostname}/_layouts/15/search.aspx/"
            f"?q={quote_plus(query)}"
        )
    else:
        search_url = f"https://www.office.com/search?q={quote_plus(query)}"
    opener(search_url)
    warning = _config_warning(tenant, configured_url)
    return (
        f"Pois não, senhor. Pesquisando por {query} no SharePoint. "
        f"Faça login com a sua conta, se a Microsoft pedir.{warning}"
    )


def search_outlook(query: str, opener=webbrowser.open) -> str:
    """Abre a busca do Outlook na web com o termo ditado."""
    query = query.strip(" .")
    if not query:
        return "Perdão, senhor, o que devo pesquisar no Outlook?"
    opener(f"{OUTLOOK_WEB_URL}search?q={quote_plus(query)}")
    return (
        f"Pois não, senhor. Pesquisando por {query} no Outlook. "
        "Faça login com a sua conta, se a Microsoft pedir."
    )
