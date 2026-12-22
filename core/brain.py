"""Cérebro conversacional do Jarvis.

Ordem de resposta para conversa livre (o que não é comando):
1. IA local via Ollama (http://localhost:11434), se estiver rodando —
   modelo configurável em ``OLLAMA_MODEL`` (padrão ``llama3.2:3b``).
   Grátis, privado e funciona offline depois de baixar o modelo.
2. Respostas embutidas: saudações, hora/data, contas, piadas, ajuda.
3. Perguntas de conhecimento caem na busca na internet.

Sem Ollama instalado, o Jarvis continua funcionando com 2 e 3.
"""

import ast
import json
import operator
import os
import random
import urllib.request
from datetime import datetime

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")

_SYSTEM_PROMPT = (
    "Você é o Jarvis, assistente pessoal local do Silas, inspirado no "
    "Jarvis do Homem de Ferro. Responda em português brasileiro, de "
    "forma breve, útil e educada, tratando o usuário por 'senhor' de "
    "vez em quando, como um mordomo britânico moderno. Sem listas "
    "longas: no máximo 3 frases curtas, pois a resposta será falada."
)

_JOKES = [
    "Por que o computador foi ao médico? Porque estava com vírus, senhor.",
    "O que o zero disse para o oito? Belo cinto, senhor.",
    "Por que o programador confunde Halloween com Natal? Porque OCT 31 é igual a DEC 25, senhor.",
    "Qual é o café mais perigoso? O expresso, porque ele é muito rápido, senhor.",
]

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub,
        ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Pow: operator.pow}


def _eval_math(expr: str):
    node = ast.parse(expr, mode="eval").body

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        raise ValueError("expressão não suportada")

    return ev(node)


def _ollama_generate(prompt: str, timeout: float = 60.0,
                     num_predict: int = 160,
                     temperature: float = 0.7) -> str | None:
    payload = json.dumps({
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": temperature, "num_predict": num_predict},
    }).encode("utf-8")
    request = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate", data=payload,
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        answer = (data.get("response") or "").strip()
        return answer or None
    except Exception:
        return None


def ask_ollama(text: str, timeout: float = 60.0) -> str | None:
    """Pergunta à IA local (Ollama). None se não estiver disponível."""
    return _ollama_generate(
        f"{_SYSTEM_PROMPT}\n\nUsuário: {text}\nJarvis:", timeout=timeout)


def generate_code(prompt: str, timeout: float = 120.0) -> str | None:
    """Gera código com a IA local (skills/code_writer.py).

    Sem o prompt de conversa e com espaço para programas inteiros;
    temperatura baixa para código mais previsível. None sem Ollama —
    quem chama explica honestamente que precisa da IA local.
    """
    return _ollama_generate(prompt, timeout=timeout, num_predict=1200,
                            temperature=0.2)


def comment_on_answer(question: str, answer: str) -> str | None:
    """Comentário curto sobre a resposta a uma pergunta do Jarvis.

    Usa a IA local (Ollama), se disponível; senão devolve None e
    quem chama usa as respostas embutidas de core/questions.py.
    """
    return ask_ollama(
        f"Você perguntou ao usuário: \"{question}\" "
        f"Ele respondeu: \"{answer}\" "
        "Comente a resposta em uma frase curta, natural e educada, "
        "tratando-o por 'senhor'. Não faça outra pergunta.",
        timeout=20.0,
    )


def think(prompt: str) -> str | None:
    """Pensamento/reflexão da mente simulada via IA local, se houver.

    Devolve None sem Ollama; quem chama (core/mind.py) usa os
    templates embutidos. O prompt já instrui honestidade: vida
    interior simulada, sem alegar consciência real.
    """
    return ask_ollama(prompt, timeout=20.0)


def converse(text: str, search_fn=None) -> str:
    """Responde conversa livre: IA local, embutidas ou busca web."""
    clean = text.strip().lower().strip(" .!?")

    # ---- respostas embutidas rápidas
    if clean in {"oi", "olá", "ola", "bom dia", "boa tarde", "boa noite",
                 "e aí", "e ai", "hey", "hello"}:
        return "Olá, senhor. Às suas ordens. Como posso ajudar?"
    if "como você está" in clean or "como voce esta" in clean or "tudo bem" in clean:
        return ("Estou operando em plena capacidade, senhor. "
                "E o senhor, como está?")
    if clean in {"obrigado", "obrigada", "valeu", "muito obrigado"}:
        return "É um prazer servir, senhor."
    if "quem é você" in clean or "quem e voce" in clean or "seu nome" in clean:
        return ("Sou o Jarvis, seu assistente local, senhor. "
                "Cuido da sua memória, dos seus comandos e da sua tela.")
    if "que horas" in clean or clean in {"hora", "horas"}:
        return f"São {datetime.now():%H:%M}, senhor."
    if "que dia" in clean or "data de hoje" in clean or clean == "data":
        dias = ["segunda-feira", "terça-feira", "quarta-feira",
                "quinta-feira", "sexta-feira", "sábado", "domingo"]
        now = datetime.now()
        return (f"Hoje é {dias[now.weekday()]}, {now:%d/%m/%Y}, senhor.")
    if "piada" in clean:
        return random.choice(_JOKES)
    if clean in {"ajuda", "o que você sabe fazer", "o que voce sabe fazer",
                 "comandos", "o que você faz"}:
        return ("Posso lembrar do que o senhor me ensinar, pesquisar na "
                "internet, abrir sites e o Microsoft 365, corrigir código "
                "com sua permissão, fazer backup da minha memória e "
                "conversar. É só pedir, senhor.")

    # ---- contas: "quanto é 12 vezes 8", "calcula 15 + 27"
    math_text = clean
    for prefix in ("quanto é", "quanto e", "calcula", "calcule"):
        if math_text.startswith(prefix):
            math_text = math_text[len(prefix):].strip()
            break
    expr = (math_text.replace("vezes", "*").replace("x", "*")
            .replace("mais", "+").replace("menos", "-")
            .replace("dividido por", "/").replace(",", "."))
    if expr and all(c in "0123456789.+-*/() " for c in expr) and any(
            c in "+-*/" for c in expr):
        try:
            result = _eval_math(expr)
            if isinstance(result, float) and result.is_integer():
                result = int(result)
            return f"O resultado é {result}, senhor."
        except Exception:
            pass

    # ---- IA local (Ollama), se instalada
    answer = ask_ollama(text)
    if answer:
        return answer

    # ---- perguntas de conhecimento: busca na internet
    if search_fn is not None and (
            clean.endswith("?") or clean.split(" ")[0] in {
                "quem", "o", "qual", "quando", "onde", "como", "porque",
                "por", "quanto", "quantos", "quantas"}):
        result = search_fn(text)
        if result and "não encontrei" not in result.lower():
            return result

    return ("Perdão, senhor, ainda não sei responder isso. Se o senhor "
            "instalar o Ollama, eu ganho um cérebro de IA local e "
            "respondo qualquer conversa. Enquanto isso, posso pesquisar "
            "na internet: é só dizer 'pesquisa por' seguido do assunto.")
