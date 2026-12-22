import os
import re
import webbrowser

from core.brain import converse, generate_code
from core.memory import DEFAULT_MEMORY_DB, JarvisMemory
from core.mind import Mind, mind_response
from core.web_search import search_web
from skills.browser_actions import open_browser, open_site, search_in_browser
from skills.code_fixer import apply_fix, propose_fix, resolve_project_file
from skills.code_writer import (
    BlockedCode,
    default_code_dir,
    generate_proposal,
    parse_code_request,
    propose_fix_for_error,
    run_saved,
    save_proposal,
)
from skills.m365_actions import (
    open_microsoft_365,
    open_outlook,
    open_sharepoint,
    search_outlook,
    search_sharepoint,
)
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

# Pesquisa abrindo a página de busca no navegador (não confundir com a
# consulta falada de _SEARCH_PREFIXES).
_BROWSER_SEARCH_PREFIXES = (
    "pesquisa no navegador por ",
    "pesquise no navegador por ",
    "pesquisa no navegador ",
    "busca no navegador por ",
    "busca no navegador ",
    "procura no navegador por ",
    "procura no navegador ",
)

_SITE_PREFIXES = (
    "abre o site ",
    "abrir o site ",
    "abra o site ",
    "abre o navegador em ",
    "abrir o navegador em ",
    "abra o navegador em ",
    "abre a página ",
    "abrir a página ",
    "abre ",
    "abrir ",
    "abra ",
)

_FIX_PREFIXES = (
    "corrige o arquivo ",
    "corrigir o arquivo ",
    "corrige o código em ",
    "corrige o codigo em ",
    "arruma o código em ",
    "arruma o codigo em ",
    "arruma o arquivo ",
    "analisa o arquivo ",
    "analisar o arquivo ",
)

# Microsoft 365: apenas abrir páginas conhecidas no navegador do
# usuário (o login é dele). Sem controle de tela/mouse e sem ações
# que alteram dados (enviar e-mail, apagar arquivo etc.).
_SHAREPOINT_COMMANDS = {
    "abre o sharepoint",
    "abrir o sharepoint",
    "abra o sharepoint",
    "abre meu sharepoint",
    "abrir meu sharepoint",
    "acessa o sharepoint",
    "acessar o sharepoint",
    "entra no sharepoint",
    "entrar no sharepoint",
    "abre o share point",
    "abrir o share point",
}

_OUTLOOK_COMMANDS = {
    "abre o exchange",
    "abrir o exchange",
    "abra o exchange",
    "acessa o exchange",
    "abre o outlook",
    "abrir o outlook",
    "abra o outlook",
    "abre meu outlook",
    "abre meu e-mail do trabalho",
    "abrir meu e-mail do trabalho",
    "abre meu email do trabalho",
    "abrir meu email do trabalho",
    "abre o e-mail do trabalho",
    "abre o email do trabalho",
    "abre meu e-mail",
    "abre meu email",
}

_M365_COMMANDS = {
    "abre o microsoft 365",
    "abrir o microsoft 365",
    "abra o microsoft 365",
    "abre microsoft 365",
    "abre o m365",
    "abrir o m365",
    "abre o office",
    "abrir o office",
    "abra o office",
    "abre o microsoft office",
}

_SHAREPOINT_SEARCH_PREFIXES = (
    "pesquisa no sharepoint por ",
    "pesquise no sharepoint por ",
    "pesquisa no sharepoint ",
    "busca no sharepoint por ",
    "busca no sharepoint ",
    "procura no sharepoint por ",
    "procura no sharepoint ",
)

_OUTLOOK_SEARCH_PREFIXES = (
    "pesquisa no outlook por ",
    "pesquise no outlook por ",
    "pesquisa no outlook ",
    "busca no outlook por ",
    "busca no outlook ",
    "procura no outlook por ",
    "procura no outlook ",
    "pesquisa no exchange por ",
    "busca no exchange por ",
    "pesquisa no e-mail por ",
    "busca no e-mail por ",
    "pesquisa no email por ",
    "busca no email por ",
)

_CONFIRM_WORDS = {"confirma", "confirmo", "sim aplica", "sim, aplica", "aplica", "pode aplicar"}
_CANCEL_WORDS = {"cancela", "cancelar", "não aplica", "nao aplica", "descarta"}

# Codificar (skills/code_writer.py): salvar e executar código gerado
# também só com confirmação explícita, em etapas separadas.
_CODE_SAVE_CONFIRM = _CONFIRM_WORDS | {
    "sim", "pode", "salva", "pode salvar", "sim salva", "sim, salva"}
_CODE_RUN_CONFIRM = _CONFIRM_WORDS | {
    "sim", "pode", "executa", "executar", "roda", "rodar", "testa",
    "pode executar", "pode rodar", "pode testar", "sim executa"}
_CODE_CANCEL = _CANCEL_WORDS | {
    "não", "nao", "não precisa", "nao precisa", "deixa", "deixa pra lá",
    "não executa", "nao executa", "não salva", "nao salva"}

# Backup/restauração da memória. Restaurar NUNCA sobrescreve sem
# confirmação: segue o mesmo padrão da correção de código (proposta
# pendente + "confirma"/"cancela"), com backup do estado atual antes.
_BACKUP_PHRASES = (
    "faz backup da sua memória",
    "faz backup da memória",
    "fazer backup da sua memória",
    "fazer backup da memória",
    "backup da sua memória",
    "backup da memória",
    "salva sua memória",
    "salvar sua memória",
    "salva a memória",
    "salve sua memória",
    "guarda sua memória",
)

_RESTORE_PHRASES = (
    "restaura sua memória",
    "restaurar sua memória",
    "restaura a memória",
    "restaurar a memória",
    "restaura o backup",
    "restaurar o backup",
    "restaura backup",
    "recupera sua memória",
    "recuperar sua memória",
)

# Proposta de correção aguardando confirmação. Fica em memória do
# processo: se o Jarvis reiniciar, a proposta é descartada sem aplicar.
_PENDING: dict = {}


def _extract_after_prefix(text: str, prefixes: tuple) -> str | None:
    for prefix in prefixes:
        if text.startswith(prefix):
            return text[len(prefix):].strip(" .")
    return None


def _route(
    text: str,
    commands: dict,
    memory: JarvisMemory,
    search_fn,
    browser_opener=webbrowser.open,
    projects_dir: str | None = None,
    pending: dict | None = None,
    m365_tenant: str | None = None,
    m365_sharepoint_url: str | None = None,
    backup_dir: str | None = None,
    mind: Mind | None = None,
    code_dir: str | None = None,
    coder_enabled: bool | None = None,
    code_generate_fn=None,
    code_run_timeout: float | None = None,
    preview_fn=None,
) -> str:
    if pending is None:
        pending = _PENDING
    if code_dir is None:
        code_dir = str(default_code_dir())
    if coder_enabled is None:
        coder_enabled = os.getenv("JARVIS_CODER", "1").strip().lower() \
            not in {"0", "false", "nao", "não", "off"}
    if code_generate_fn is None:
        code_generate_fn = generate_code
    if code_run_timeout is None:
        try:
            code_run_timeout = float(
                os.getenv("JARVIS_CODE_RUN_TIMEOUT", "30").replace(",", "."))
        except ValueError:
            code_run_timeout = 30.0
        code_run_timeout = min(300.0, max(1.0, code_run_timeout))
    if backup_dir is None:
        backup_dir = os.getenv("MEMORY_BACKUP_DIR", "").strip() or None
    if projects_dir is None:
        projects_dir = os.getenv("PROJECTS_DIR", ".")
    if m365_tenant is None:
        m365_tenant = os.getenv("M365_TENANT", "").strip() or None
    if m365_sharepoint_url is None:
        m365_sharepoint_url = os.getenv("M365_SHAREPOINT_URL", "").strip() or None
    clean = text.strip().lower().strip(" .")

    # Mente simulada: toda interação mexe no estado interno; comandos
    # sobre ela ("como você está?", "o que você está pensando?",
    # diário, gostos, consciência) respondem a partir desse estado.
    if mind is None:
        mind = Mind(memory=memory,
                    enabled=os.getenv("JARVIS_MIND", "1").strip().lower()
                    not in {"0", "false", "nao", "não", "off"})
    mind.note_interaction(text)
    mind_answer = mind_response(mind, text)
    if mind_answer is not None:
        return mind_answer

    # ------------------------------------------- confirmação pendente
    # Correção de código e restauração da memória NUNCA são aplicadas
    # sem o usuário confirmar.
    if "restore" in pending:
        if clean in _CONFIRM_WORDS:
            source = pending.pop("restore")
            safety = memory.backup(backup_dir)
            try:
                memory.restore_from(source)
            except ValueError:
                return (
                    "Perdão, senhor, esse arquivo não é um backup válido da "
                    "minha memória. Nada foi alterado."
                )
            return (
                f"Como desejar, senhor. Memória restaurada de {source.name}. "
                f"Antes, guardei o estado anterior em {safety.name}, "
                "caso o senhor queira voltar."
            )
        if clean in _CANCEL_WORDS:
            pending.pop("restore")
            return "Pois não, senhor. Restauração cancelada, minha memória continua como está."
        return (
            "Perdão, senhor, há uma restauração da memória aguardando sua "
            "decisão. Diga 'confirma' para restaurar ou 'cancela' para descartar."
        )

    # ------------------------------------------- codificar: etapas
    # Salvar, executar e corrigir código gerado são confirmações
    # separadas; nada acontece sem o "confirma" do usuário.
    def _show_preview(text_preview: str) -> None:
        print(text_preview)  # prévia completa no terminal/tela
        if preview_fn is not None:
            preview_fn(text_preview)

    if "code_proposal" in pending:
        if clean in _CODE_SAVE_CONFIRM:
            proposal = pending.pop("code_proposal")
            saved = save_proposal(proposal, code_dir)
            mind.note_created_program(
                saved.name, proposal.request.description)
            if proposal.language == "html":
                return (
                    f"Salvo, senhor: {saved}. É uma página HTML, então "
                    "não executo aqui — é só abrir o arquivo no navegador "
                    "para ver o resultado.")
            pending["code_run"] = (saved, proposal)
            return (
                f"Salvo, senhor: {saved}. Quer que eu execute para "
                "testar? Diga 'confirma' para executar ou 'cancela' "
                "para deixar só salvo.")
        if clean in _CODE_CANCEL:
            proposal = pending.pop("code_proposal")
            return (f"Pois não, senhor. Código de {proposal.filename} "
                    "descartado, nada foi salvo.")
        return (
            "Perdão, senhor, há um código aguardando sua decisão. "
            "Diga 'confirma' para salvar ou 'cancela' para descartar.")

    if "code_run" in pending:
        if clean in _CODE_RUN_CONFIRM:
            saved, proposal = pending.pop("code_run")
            result = run_saved(saved, proposal.language,
                               timeout=code_run_timeout)
            shown = result.output.strip() or result.error.strip()
            if shown:
                _show_preview(f"▶ {saved.name}\n{shown}")
            if result.ok:
                spoken = (f"Executado com sucesso, senhor. "
                          f"{saved.name} rodou sem erros.")
                if result.output.strip():
                    spoken += (" A saída está na tela: "
                               f"{result.output.strip()[:200]}")
                return spoken
            pending["code_fix_offer"] = (saved, proposal, result)
            reason = ("o tempo esgotou" if result.timed_out
                      else "deu erro")
            return (
                f"Executei, senhor, mas {reason}. O detalhe está na "
                "tela. Quer que eu tente corrigir o código? Diga "
                "'confirma' para eu propor a correção ou 'cancela' "
                "para deixar como está.")
        if clean in _CODE_CANCEL:
            saved, _proposal = pending.pop("code_run")
            return (f"Pois não, senhor. {saved.name} fica só salvo, "
                    "sem executar.")
        return (
            "Perdão, senhor, o programa salvo aguarda sua decisão. "
            "Diga 'confirma' para executar e testar ou 'cancela' "
            "para não executar.")

    if "code_fix_offer" in pending:
        if clean in _CODE_SAVE_CONFIRM:
            saved, proposal, result = pending.pop("code_fix_offer")
            error = result.error.strip() or result.output.strip() \
                or "erro de execução sem mensagem"
            try:
                fixed = propose_fix_for_error(
                    proposal, error, code_generate_fn)
            except BlockedCode as blocked:
                return (
                    "Perdão, senhor, a correção gerada tentava "
                    f"{blocked.reason}, então bloqueei e não alterei "
                    f"nada. {saved.name} continua como estava.")
            if fixed is None:
                return (
                    "Perdão, senhor, não consegui falar com a IA local "
                    "para corrigir agora. O arquivo continua salvo "
                    f"como estava: {saved}.")
            pending["code_proposal"] = fixed
            _show_preview(fixed.preview_text())
            return (
                "Proponho esta correção, senhor — a prévia está na "
                f"tela. {fixed.summary()}")
        if clean in _CODE_CANCEL:
            saved, _proposal, _result = pending.pop("code_fix_offer")
            return (f"Pois não, senhor. {saved.name} fica como está, "
                    "sem correção.")
        return (
            "Perdão, senhor, aguardo sua decisão sobre corrigir o "
            "código. Diga 'confirma' para eu propor a correção ou "
            "'cancela' para deixar como está.")

    if "proposal" in pending:
        if clean in _CONFIRM_WORDS:
            proposal = pending.pop("proposal")
            backup = apply_fix(proposal)
            return (
                f"Como desejar, senhor. Correção aplicada em {proposal.path.name} "
                f"e backup salvo em {backup.name}."
            )
        if clean in _CANCEL_WORDS:
            proposal = pending.pop("proposal")
            return f"Pois não, senhor. Proposta para {proposal.path.name} descartada, nada foi alterado."
        return (
            "Perdão, senhor, há uma correção aguardando sua decisão. "
            "Diga 'confirma' para aplicar ou 'cancela' para descartar."
        )

    # ------------------------------------------ backup da memória
    if any(phrase in clean for phrase in _RESTORE_PHRASES):
        latest = memory.latest_backup(backup_dir)
        if latest is None:
            return (
                "Perdão, senhor, não encontrei nenhum backup da minha "
                "memória na pasta de backups. É só pedir 'faz backup da "
                "sua memória' que eu crio um."
            )
        pending["restore"] = latest
        return (
            f"Encontrei o backup {latest.name}, senhor. Restaurar vai "
            "substituir minha memória atual por ele — antes, guardo um "
            "backup do estado atual. Diga 'confirma' para restaurar ou "
            "'cancela' para manter como está."
        )

    if any(phrase in clean for phrase in _BACKUP_PHRASES):
        saved = memory.backup(backup_dir)
        return (
            f"Pois não, senhor. Backup da minha memória salvo em "
            f"{saved.parent.name}/{saved.name}. É só copiar esse arquivo "
            "para levar minha memória para outro computador."
        )

    # ------------------------------------------------- codificar de verdade
    code_request = parse_code_request(text)
    if code_request is not None:
        if not coder_enabled:
            return (
                "Perdão, senhor, minha capacidade de codificar está "
                "desligada na configuração (JARVIS_CODER=0).")
        try:
            proposal = generate_proposal(code_request, code_generate_fn)
        except BlockedCode as blocked:
            return (
                "Perdão, senhor, o código gerado tentava "
                f"{blocked.reason}, então bloqueei por segurança e não "
                "salvei nada. Posso tentar uma versão segura do pedido, "
                "se o senhor reformular.")
        if proposal is None:
            return (
                "Perdão, senhor, para codificar eu preciso da minha IA "
                "local, e ela não respondeu — provavelmente o Ollama "
                "não está instalado ou rodando. Instale em "
                "ollama.com/download, rode 'ollama pull llama3.2:3b' e "
                "me peça de novo. Não vou fingir que codifiquei sem ela.")
        pending["code_proposal"] = proposal
        _show_preview(proposal.preview_text())
        answer = proposal.summary()
        if any("ainda inválida" in note for note in proposal.notes):
            answer += (" Atenção, senhor: a sintaxe ainda tem problema "
                       "mesmo após as tentativas de correção; o senhor "
                       "decide se salva assim mesmo.")
        return answer

    # ------------------------------------------------- correção de código
    fix_target = _extract_after_prefix(text, _FIX_PREFIXES)
    if fix_target is not None:
        path = resolve_project_file(fix_target, projects_dir)
        if path is None:
            return (
                "Perdão, senhor, não encontrei esse arquivo .py dentro da pasta "
                "de projetos configurada, ou o caminho não é permitido."
            )
        proposal = propose_fix(path)
        if proposal.has_changes:
            pending["proposal"] = proposal
            print(proposal.diff())  # diff completo no terminal; a fala resume
        return proposal.summary()

    # --------------------------------------------------- Microsoft 365
    # Só abre a página no navegador do usuário; login e qualquer ação
    # que altere dados são feitos por ele na tela.
    sharepoint_query = _extract_after_prefix(text, _SHAREPOINT_SEARCH_PREFIXES)
    if sharepoint_query is not None:
        return search_sharepoint(
            sharepoint_query,
            opener=browser_opener,
            tenant=m365_tenant,
            configured_url=m365_sharepoint_url,
        )

    outlook_query = _extract_after_prefix(text, _OUTLOOK_SEARCH_PREFIXES)
    if outlook_query is not None:
        return search_outlook(outlook_query, opener=browser_opener)

    if clean in _SHAREPOINT_COMMANDS:
        return open_sharepoint(
            opener=browser_opener,
            tenant=m365_tenant,
            configured_url=m365_sharepoint_url,
        )

    if clean in _OUTLOOK_COMMANDS:
        return open_outlook(opener=browser_opener)

    if clean in _M365_COMMANDS:
        return open_microsoft_365(opener=browser_opener)

    # ------------------------------------------------------- navegador
    browser_query = _extract_after_prefix(text, _BROWSER_SEARCH_PREFIXES)
    if browser_query is not None:
        return search_in_browser(browser_query, opener=browser_opener)

    if clean in {"abre o navegador", "abrir o navegador", "abra o navegador", "abre navegador"}:
        return open_browser(opener=browser_opener)

    site = _extract_after_prefix(text, _SITE_PREFIXES)
    if site is not None:
        site = re.sub(r"^(o|a)\s+", "", site)  # "abre o youtube" -> "youtube"
    if site is not None and ("." in site or " ponto " in site or site in {
        "github", "youtube", "gmail", "google", "linkedin", "stackoverflow", "stack overflow",
    }):
        return open_site(site, opener=browser_opener)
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

    # Conversa livre: IA local (Ollama), respostas embutidas ou busca.
    return converse(text, search_fn=search_fn)


def route_command(
    text: str,
    commands: dict,
    memory: JarvisMemory | None = None,
    search_fn=search_web,
    browser_opener=webbrowser.open,
    projects_dir: str | None = None,
    pending: dict | None = None,
    m365_tenant: str | None = None,
    m365_sharepoint_url: str | None = None,
    backup_dir: str | None = None,
    mind: Mind | None = None,
    code_dir: str | None = None,
    coder_enabled: bool | None = None,
    code_generate_fn=None,
    code_run_timeout: float | None = None,
    preview_fn=None,
) -> str:
    """Roteia um comando de voz e registra a interação na memória.

    ``memory``, ``search_fn``, ``browser_opener``, ``projects_dir``,
    ``pending``, ``m365_tenant``, ``m365_sharepoint_url`` e
    ``backup_dir`` são injetáveis para testes; sem memória explícita,
    usa o banco padrão (variável ``MEMORY_DB``). ``pending`` guarda a
    proposta de correção ou a restauração da memória aguardando
    confirmação do usuário. Sem tenant/URL do Microsoft 365
    explícitos, valem ``M365_TENANT``/``M365_SHAREPOINT_URL``; sem
    ``backup_dir``, vale ``MEMORY_BACKUP_DIR`` ou a pasta ``backups/``
    do projeto.
    """
    if not text:
        return "Perdão, senhor, não entendi o comando."

    own_memory = memory is None
    if own_memory:
        memory = JarvisMemory(os.getenv("MEMORY_DB", DEFAULT_MEMORY_DB))
    try:
        response = _route(
            text,
            commands,
            memory,
            search_fn,
            browser_opener=browser_opener,
            projects_dir=projects_dir,
            pending=pending,
            m365_tenant=m365_tenant,
            m365_sharepoint_url=m365_sharepoint_url,
            backup_dir=backup_dir,
            mind=mind,
            code_dir=code_dir,
            coder_enabled=coder_enabled,
            code_generate_fn=code_generate_fn,
            code_run_timeout=code_run_timeout,
            preview_fn=preview_fn,
        )
        memory.log_interaction(text, response)
        return response
    finally:
        if own_memory:
            memory.close()
