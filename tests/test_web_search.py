import io
import json
import urllib.error

from core.web_search import search_web


def fake_opener(payload):
    def opener(request, timeout=None):
        return io.BytesIO(json.dumps(payload).encode("utf-8"))

    return opener


def test_search_returns_abstract():
    opener = fake_opener({"AbstractText": "O Fluminense é um clube do Rio."})
    assert search_web("fluminense", opener=opener) == "O Fluminense é um clube do Rio."


def test_search_falls_back_to_related_topics():
    opener = fake_opener(
        {"AbstractText": "", "RelatedTopics": [{"Text": "Resultado relacionado."}]}
    )
    assert search_web("algo", opener=opener) == "Resultado relacionado."


def test_search_without_results_is_graceful():
    opener = fake_opener({"AbstractText": "", "RelatedTopics": []})
    assert "não encontrei uma resposta direta" in search_web("xyz", opener=opener)


def test_search_without_network_is_graceful():
    def broken_opener(request, timeout=None):
        raise urllib.error.URLError("sem rede")

    assert "Não consegui consultar a internet" in search_web(
        "fluminense", opener=broken_opener
    )


def test_empty_query_asks_what_to_search():
    assert search_web("  ") == "O que o senhor deseja que eu pesquise?"
