import os
import re

from core.memory import DEFAULT_MEMORY_DB, JarvisMemory
from core.web_search import search_web
from skills.system_info import get_system_status, get_local_ip
from skills.app_launcher import open_app
from skills.script_runner import run_allowed_script

# Prefixos de comandos de aprendizado: "lembra que eu gosto de café".
_LEARN_PREFIXES = (
    "lembra que ",
    "lembre que ",
    "guarda que ",
    "anota que ",
    "aprende que ",
)

# Prefixos de comandos de pesquisa: "pesquisa por receita de bolo".
_SEARCH_PREFIXES = (
    "pesquisa por ",
    "pesquise por ",
    "pesquisa ",
    "pesquise ",
    "busca na internet ",
    "buscar na internet ",
    "busca por ",
    "procura na internet ",
    "procurar na internet ",
    "consulta na internet ",
    "consultar na internet ",
)

_NAME_PATTERN = re.compile(r"(?:meu nome é|me chamo|pode me chamar de)\s+(.+)")


def _extract_after_prefix(text: str, prefixes: tuple) -> str | None:
    for prefix in prefixes:
        if text.startswith(prefix):
            return text[len(prefix):].strip(" .")
    return None


def _route(text: str, commands: dict, memory: JarvisMemory, search_fn) -> str:
    # ---------------------------------------------------------- aprendizado
    name_match = _NAME_PATTERN.search(text)
    if name_match:
        name = name_match.group(1).strip(" .").title()
        memory.remember_fact(name, key="nome")
        return f"Prazer, {name}. Guardei seu nome na minha memória, senhor."

    learned = _extract_after_prefix(text, _LEARN_PREFIXES)
    if learned:
        memory.remember_fact(learned)
        return f"Anotado, senhor. Vou lembrar que {learned}."

    if "qual é meu nome" in text or "qual e meu nome" in text or "como eu me chamo" in text:
        name = memory.get_fact("nome")
        if name:
            return f"Seu nome é {name}, senhor."
        return "O senhor ainda não me disse seu nome. É só falar: meu nome é..."

    if (
        "o que você lembra de mim" in text
        or "o que voce lembra de mim" in text
        or "o que você sabe sobre mim" in text
        or "o que voce sabe sobre mim" in text
        or "o que você sabe de mim" in text
    ):
        return memory.summary_for_user()

    if "esquece tudo" in text or "apaga sua memória" in text or "apague sua memória" in text:
        memory.forget_everything()
        return "Pois não, senhor. Apaguei tudo o que eu tinha aprendido."

    if "esquece meu nome" in text or "esqueça meu nome" in text:
        if memory.forget_fact("nome"):
            return "Pois não, senhor, esqueci seu nome."
        return "Eu ainda não sabia seu nome, senhor."

    # ------------------------------------------------------------ internet
    query = _extract_after_prefix(text, _SEARCH_PREFIXES)
    if query is not None:
        return search_fn(query)

    # ------------------------------------------------------- comandos locais
    if "status" in text or "sistema" in text:
        return get_system_status()

    if "ip" in text:
        return get_local_ip()

    if "abrir" in text or "abra" in text:
        for app_name in commands.get("apps", {}):
            if app_name in text:
                return open_app(app_name, commands["apps"][app_name])
        return "Perdão, senhor. Aplicação não encontrada na lista permitida."

    if "rodar" in text or "executar" in text:
        for script_name in commands.get("scripts", {}):
            if script_name in text:
                return run_allowed_script(script_name, commands["scripts"][script_name])
        return "Perdão, senhor. Script não encontrado na lista permitida."

    return f"Perdão, senhor, comando não reconhecido: {text}"


def route_command(
    text: str,
    commands: dict,
    memory: JarvisMemory | None = None,
    search_fn=search_web,
) -> str:
    """Roteia um comando de voz e registra a interação na memória.

    ``memory`` e ``search_fn`` são injetáveis para testes; sem memória
    explícita, usa o banco padrão (variável ``MEMORY_DB``).
    """
    if not text:
        return "Perdão, senhor, não entendi o comando."

    own_memory = memory is None
    if own_memory:
        memory = JarvisMemory(os.getenv("MEMORY_DB", DEFAULT_MEMORY_DB))
    try:
        response = _route(text, commands, memory, search_fn)
        memory.log_interaction(text, response)
        return response
    finally:
        if own_memory:
            memory.close()
