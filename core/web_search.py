"""Consulta na internet usando a API pública do DuckDuckGo.

Usa apenas a biblioteca padrão (``urllib``) e não precisa de chave de
API. A função de abertura de URL é injetável para permitir testes sem
rede real. Sem internet ou sem resultado, retorna uma mensagem
amigável em vez de levantar exceção.
"""

import json
import urllib.error
import urllib.parse
import urllib.request

DUCKDUCKGO_API = "https://api.duckduckgo.com/"
DEFAULT_TIMEOUT = 8  # segundos
_MAX_ANSWER_CHARS = 600


def _fetch_json(query: str, timeout: float, opener) -> dict:
    params = urllib.parse.urlencode(
        {
            "q": query,
            "format": "json",
            "no_html": "1",
            "skip_disambig": "1",
        }
    )
    request = urllib.request.Request(
        f"{DUCKDUCKGO_API}?{params}",
        headers={"User-Agent": "jarvis-local-assistant"},
    )
    with opener(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _extract_answer(data: dict) -> str | None:
    for field in ("Answer", "AbstractText", "Definition"):
        value = (data.get(field) or "").strip()
        if value:
            return value
    for topic in data.get("RelatedTopics") or []:
        if isinstance(topic, dict):
            text = (topic.get("Text") or "").strip()
            if text:
                return text
            # Tópicos podem vir agrupados em sublistas.
            for sub in topic.get("Topics") or []:
                text = (sub.get("Text") or "").strip()
                if text:
                    return text
    return None


def search_web(
    query: str,
    timeout: float = DEFAULT_TIMEOUT,
    opener=urllib.request.urlopen,
) -> str:
    """Pesquisa ``query`` na internet e devolve uma resposta falável."""
    query = (query or "").strip()
    if not query:
        return "O que o senhor deseja que eu pesquise?"

    try:
        data = _fetch_json(query, timeout, opener)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return (
            "Perdão, senhor. Não consegui consultar a internet agora. "
            "Verifique a conexão e tente de novo, por favor."
        )

    answer = _extract_answer(data)
    if not answer:
        return (
            f"Pesquisei por {query}, senhor, mas não encontrei uma resposta "
            "direta. Tente reformular a pergunta, por favor."
        )

    if len(answer) > _MAX_ANSWER_CHARS:
        answer = answer[:_MAX_ANSWER_CHARS].rsplit(" ", 1)[0] + "..."
    return answer
