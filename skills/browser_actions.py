"""Ações nomeadas e previsíveis no navegador, só com a biblioteca padrão.

O Jarvis NÃO controla o mouse nem o teclado, não clica em elementos,
não preenche formulários e não digita senhas. Ele apenas pede ao
sistema operacional para abrir uma URL no navegador padrão
(``webbrowser.open``) quando o usuário dita um site ou uma pesquisa.
"""

import re
import webbrowser
from urllib.parse import quote_plus, urlparse

# Páginas conhecidas que podem ser abertas só pelo nome falado.
KNOWN_SITES = {
    "github": "https://github.com",
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "linkedin": "https://www.linkedin.com",
    "stackoverflow": "https://stackoverflow.com",
    "stack overflow": "https://stackoverflow.com",
}

_HOST_RE = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+(:\d+)?$")


def normalize_spoken_url(spoken: str) -> str | None:
    """Transforma o site ditado em URL http(s) válida, ou ``None``.

    Aceita "github.com", "www.github.com/silasinfo-hub" e a forma
    falada "github ponto com". Recusa outros esquemas (file:, etc.),
    credenciais embutidas e textos sem cara de domínio.
    """
    text = spoken.strip().lower().strip(" .")
    text = text.replace(" ponto ", ".").replace(" barra ", "/")
    text = re.sub(r"\s+", "", text)
    if not text:
        return None
    if "://" in text:
        scheme, rest = text.split("://", 1)
        if scheme not in {"http", "https"}:
            return None
        text = rest
    if "@" in text.split("/", 1)[0]:
        return None  # sem usuário/senha embutidos na URL
    host = text.split("/", 1)[0]
    if not _HOST_RE.match(host):
        return None
    return f"https://{text}"


def open_site(spoken: str, opener=webbrowser.open) -> str:
    """Abre um site ditado ou uma página conhecida pelo nome."""
    name = spoken.strip().lower().strip(" .")
    url = KNOWN_SITES.get(name) or normalize_spoken_url(spoken)
    if not url:
        return (
            "Perdão, senhor, não reconheci esse site. "
            "Tente falar o endereço completo, por exemplo: abre o site github.com."
        )
    opener(url)
    return f"Pois não, senhor. Abrindo {url} no navegador."


def search_in_browser(query: str, opener=webbrowser.open) -> str:
    """Abre a página de busca do DuckDuckGo com a pesquisa ditada."""
    query = query.strip(" .")
    if not query:
        return "Perdão, senhor, o que devo pesquisar no navegador?"
    url = f"https://duckduckgo.com/?q={quote_plus(query)}"
    opener(url)
    return f"Pois não, senhor. Pesquisando por {query} no navegador."


def open_browser(opener=webbrowser.open) -> str:
    """Abre o navegador na página inicial de busca."""
    opener(KNOWN_SITES["google"])
    return "Pois não, senhor. Abrindo o navegador."
