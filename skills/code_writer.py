"""O Jarvis codifica de verdade — com IA local, confirmação e segurança.

Fluxo em tempos, igual ao da correção de código (``code_fixer.py``):

1. ``parse_code_request`` entende o pedido ("cria um script que...").
2. ``generate_proposal`` pede o código à IA local (Ollama, via
   ``core.brain.generate_code``), extrai o bloco, valida a sintaxe
   Python com ``compile()`` e, se inválido, pede autocorreção ao
   modelo (máx. 2 tentativas). Nada é salvo ainda.
3. A prévia (arquivo, linguagem, linhas, primeiras linhas) vai para a
   tela holográfica e um resumo curto é falado.
4. ``save_proposal`` só roda após o "confirma" do usuário, dentro da
   pasta segura configurada (``JARVIS_CODE_DIR``), sem sobrescrever
   arquivo existente sem backup ``.bak``.
5. ``run_saved`` só executa após outra confirmação explícita, com
   timeout e saída capturada. Se der erro, ``propose_fix_for_error``
   propõe uma versão corrigida — que também precisa de confirmação.

Segurança: padrões obviamente destrutivos no código gerado (formatar
disco, apagar pastas do sistema, baixar e executar da internet,
roubar credenciais) são bloqueados com explicação, antes de qualquer
proposta. Sem Ollama, o Jarvis diz honestamente que precisa da IA
local para codificar — não finge que codificou.

Limite honesto: o modelo local é pequeno (ex.: llama3.2:3b). Serve
bem para scripts e programas pequenos; projetos grandes continuam
sendo trabalho para humanos (e para assistentes maiores).
"""

import os
import re
import subprocess
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

# Linguagens suportadas: nome interno -> extensão do arquivo.
LANGUAGES = {
    "python": ".py",
    "html": ".html",
    "javascript": ".js",
    "powershell": ".ps1",
    "bat": ".bat",
}

_LANGUAGE_LABELS = {
    "python": "Python",
    "html": "HTML",
    "javascript": "JavaScript",
    "powershell": "PowerShell",
    "bat": "arquivo .bat",
}

# Prefixos de comando que pedem código novo. O restante da frase é a
# descrição do que o programa deve fazer.
_CODE_PREFIXES = (
    "cria um script que ",
    "crie um script que ",
    "criar um script que ",
    "cria um programa que ",
    "crie um programa que ",
    "criar um programa que ",
    "cria um código que ",
    "cria um codigo que ",
    "crie um código que ",
    "escreve um script que ",
    "escreva um script que ",
    "escreve um programa que ",
    "escreva um programa que ",
    "escreve um código que ",
    "escreve um codigo que ",
    "faz um script que ",
    "faça um script que ",
    "faz um programa que ",
    "faz um código que ",
    "faz um codigo que ",
    "codifica ",
    "codifique ",
    "programa um script que ",
    "programa pra mim ",
    "cria um script para ",
    "cria um programa para ",
    "cria um código para ",
    "cria um codigo para ",
    "escreve um script para ",
    "faz um script para ",
)

# "cria um arquivo chamado backup.py que copia a pasta X"
_FILE_PATTERN = re.compile(
    r"^(?:cria|crie|criar|escreve|escreva|faz|faça)\s+um\s+arquivo\s+"
    r"(?:chamado|nomeado|com\s+o\s+nome(?:\s+de)?)\s+"
    r"([a-z0-9_\-\. ]+?)(?:\s+que\s+|\s+para\s+|$)(.*)$"
)

# Padrões destrutivos: (regex, explicação falada). Bloqueio é por
# conteúdo gerado, não pelo pedido — mesmo que o usuário peça, o
# Jarvis não escreve nem executa isso.
_DANGEROUS = (
    (r"\bformat\s+[a-z]:", "formatar um disco"),
    (r"\bmkfs\b|\bdiskpart\b", "mexer nas partições do disco"),
    (r"rm\s+-[a-z]*r[a-z]*f?\s+(/|~|\$home|%userprofile%|[a-z]:\\{1,2})",
     "apagar pastas inteiras do sistema"),
    (r"(shutil\.rmtree|remove-item|rd\s+/s|rmdir\s+/s)[^\n]*"
     r"(c:\\{1,2}windows|c:\\{1,2}users|system32|/etc|/usr|/home|"
     r"%userprofile%|\$home)",
     "apagar pastas do sistema ou do usuário"),
    (r"(invoke-expression|iex)\b[^\n]*(downloadstring|invoke-webrequest|iwr\b)",
     "baixar código da internet e executá-lo"),
    (r"(curl|wget)\b[^\n]*\|\s*(sh|bash|powershell|iex|python)",
     "baixar código da internet e executá-lo"),
    (r"certutil\b[^\n]*-urlcache|bitsadmin\b[^\n]*/transfer",
     "baixar arquivos escondido da internet"),
    (r"(requests\.get|urllib[^\n]*urlopen)[\s\S]{0,200}\b(exec|eval)\s*\(",
     "baixar código da internet e executá-lo"),
    (r"mimikatz|sekurlsa|lsass|login data|cookies\.sqlite|id_rsa|"
     r"senhas?\s+do\s+(chrome|navegador)|roubar?\s+(senhas?|credenciais)",
     "mexer em senhas e credenciais"),
    (r"\bnet\s+user\b[^\n]*/add|reg\s+add\b[^\n]*\\run\b",
     "criar usuário ou persistência escondida no sistema"),
)

MAX_FIX_ATTEMPTS = 2
PREVIEW_LINES = 12
OUTPUT_LIMIT = 2000


class BlockedCode(Exception):
    """Código gerado com padrão destrutivo; ``reason`` é a explicação."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass
class CodeRequest:
    description: str
    language: str = "python"
    filename: str | None = None

    @property
    def extension(self) -> str:
        return LANGUAGES[self.language]


@dataclass
class CodeProposal:
    request: CodeRequest
    filename: str
    code: str
    fix_attempts: int = 0
    notes: list[str] = field(default_factory=list)
    # True quando é correção de um arquivo já salvo (sobrescreve com .bak).
    overwrite: bool = False

    @property
    def language(self) -> str:
        return self.request.language

    @property
    def line_count(self) -> int:
        return len(self.code.splitlines())

    def preview_text(self) -> str:
        """Prévia para a tela holográfica (não é falada inteira)."""
        lines = self.code.splitlines()
        shown = lines[:PREVIEW_LINES]
        preview = "\n".join(shown)
        if len(lines) > PREVIEW_LINES:
            preview += f"\n... (+{len(lines) - PREVIEW_LINES} linhas)"
        return (f"💻 {self.filename} · {_LANGUAGE_LABELS[self.language]} · "
                f"{self.line_count} linhas\n{preview}")

    def summary(self) -> str:
        """Resumo curto falado, pedindo a confirmação para salvar."""
        extra = ""
        if self.fix_attempts:
            extra = (f" Precisei corrigir a sintaxe {self.fix_attempts} "
                     "vez(es) até validar.")
        return (
            f"Escrevi o código, senhor: {self.filename}, em "
            f"{_LANGUAGE_LABELS[self.language]}, com {self.line_count} "
            f"linhas. A prévia está na tela.{extra} Nada foi salvo ainda. "
            "Diga 'confirma' para eu salvar ou 'cancela' para descartar."
        )


@dataclass
class RunResult:
    ok: bool
    output: str = ""
    error: str = ""
    returncode: int | None = None
    timed_out: bool = False


# ------------------------------------------------------------------ pedido
def _detect_language(text: str, filename: str | None) -> str:
    if filename:
        for language, ext in LANGUAGES.items():
            if filename.lower().endswith(ext):
                return language
    clean = f" {text.lower()} "
    if re.search(r"\b(html|página web|pagina web|site simples)\b", clean):
        return "html"
    if re.search(r"\b(javascript|java script|node\.?js)\b", clean):
        return "javascript"
    if re.search(r"\b(powershell|power shell)\b", clean):
        return "powershell"
    if re.search(r"\b(\.bat|arquivo bat|batch)\b", clean):
        return "bat"
    return "python"


def _slug(text: str, limit: int = 4) -> str:
    plain = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    words = [w for w in re.findall(r"[a-z0-9]+", plain)
             if w not in {"um", "uma", "o", "a", "de", "do", "da", "que",
                          "para", "pra", "em", "no", "na", "os", "as"}]
    return "_".join(words[:limit]) or "programa"


def sanitize_filename(name: str, language: str) -> str:
    """Nome de arquivo seguro: só o nome, sem pastas nem traversal."""
    base = Path(name.strip().replace("\\", "/")).name
    base = re.sub(r"[^A-Za-z0-9_\-\.]", "_", base).strip("._-") or "programa"
    ext = LANGUAGES[language]
    if not base.lower().endswith(ext):
        # Troca uma extensão estranha pela da linguagem (ex.: .txt -> .py).
        stem = base.rsplit(".", 1)[0] if "." in base else base
        base = f"{stem or 'programa'}{ext}"
    return base


def parse_code_request(text: str) -> CodeRequest | None:
    """Entende "cria um script que..." etc. None se não for pedido de código."""
    clean = text.strip().lower().strip(" .")
    match = _FILE_PATTERN.match(clean)
    if match:
        raw_name = match.group(1).strip().replace(" ponto ", ".")
        raw_name = re.sub(r"\s+", "_", raw_name)
        description = match.group(2).strip() or f"arquivo {raw_name}"
        language = _detect_language(clean, raw_name)
        return CodeRequest(description=description, language=language,
                           filename=sanitize_filename(raw_name, language))
    # "escreve um programa em html que...", "faz um código em
    # javascript para..." — linguagem explícita entre o tipo e o pedido.
    match = re.match(
        r"^(?:cria|crie|criar|escreve|escreva|escrever|faz|faça|fazer|"
        r"programa)\s+um\s+(?:script|programa|código|codigo)"
        r"(?:\s+em\s+[a-z0-9\.\- ]+?)?\s+(?:que|para)\s+(.+)$", clean)
    if match:
        description = match.group(1).strip(" .")
        language = _detect_language(clean, None)
        return CodeRequest(description=description, language=language)
    for prefix in _CODE_PREFIXES:
        if clean.startswith(prefix):
            description = clean[len(prefix):].strip(" .")
            if not description:
                return None
            language = _detect_language(clean, None)
            return CodeRequest(description=description, language=language)
    return None


# ------------------------------------------------------------------ geração
def extract_code(raw: str) -> str:
    """Extrai o código da resposta do modelo (limpa cercas markdown)."""
    text = (raw or "").strip()
    fenced = re.search(r"```[a-zA-Z0-9_+-]*\n(.*?)```", text, re.DOTALL)
    if fenced:
        return fenced.group(1).strip("\n")
    # Sem cerca: remove linhas de prosa óbvias no começo/fim.
    lines = text.splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    return "\n".join(lines).strip("\n")


def check_dangerous(code: str) -> str | None:
    """Explicação do padrão destrutivo encontrado, ou None se limpo."""
    lowered = code.lower()
    for pattern, reason in _DANGEROUS:
        if re.search(pattern, lowered):
            return reason
    return None


def _syntax_error(code: str) -> str | None:
    try:
        compile(code, "<jarvis>", "exec")
        return None
    except SyntaxError as exc:
        return f"linha {exc.lineno}: {exc.msg}"


def _generation_prompt(request: CodeRequest) -> str:
    label = _LANGUAGE_LABELS[request.language]
    return (
        f"Escreva um programa completo em {label} que faça o seguinte: "
        f"{request.description}.\n"
        "Regras: responda SOMENTE com o código, sem explicação antes ou "
        "depois; comentários curtos em português brasileiro; código "
        "simples e seguro, sem apagar arquivos do sistema, sem baixar "
        "nada da internet e sem mexer em senhas; evite input() se não "
        "for essencial e mostre o resultado com print/saída no console."
    )


def _fix_prompt(request: CodeRequest, code: str, error: str) -> str:
    label = _LANGUAGE_LABELS[request.language]
    return (
        f"O código em {label} abaixo tem um erro: {error}\n"
        "Corrija o código inteiro e responda SOMENTE com o código "
        "corrigido, com comentários curtos em português brasileiro.\n\n"
        f"```\n{code}\n```"
    )


def generate_proposal(request: CodeRequest, generate_fn) -> CodeProposal | None:
    """Gera e valida o código. None = IA local indisponível.

    Levanta ``BlockedCode`` se o código gerado tiver padrão destrutivo.
    ``generate_fn(prompt) -> str | None`` é injetável para testes.
    """
    raw = generate_fn(_generation_prompt(request))
    if not raw:
        return None
    code = extract_code(raw)
    reason = check_dangerous(code)
    if reason:
        raise BlockedCode(reason)

    attempts = 0
    notes: list[str] = []
    if request.language == "python":
        error = _syntax_error(code)
        while error and attempts < MAX_FIX_ATTEMPTS:
            attempts += 1
            notes.append(f"sintaxe inválida ({error}); pedi autocorreção")
            raw = generate_fn(_fix_prompt(request, code, error))
            if not raw:
                break
            code = extract_code(raw)
            reason = check_dangerous(code)
            if reason:
                raise BlockedCode(reason)
            error = _syntax_error(code)
        if error:
            notes.append(f"sintaxe ainda inválida: {error}")

    filename = request.filename or sanitize_filename(
        _slug(request.description), request.language)
    return CodeProposal(request=request, filename=filename, code=code,
                        fix_attempts=attempts, notes=notes)


def propose_fix_for_error(proposal: CodeProposal, error: str,
                          generate_fn) -> CodeProposal | None:
    """Nova versão corrigida após erro de execução (precisa confirmar)."""
    raw = generate_fn(_fix_prompt(proposal.request, proposal.code, error))
    if not raw:
        return None
    code = extract_code(raw)
    reason = check_dangerous(code)
    if reason:
        raise BlockedCode(reason)
    attempts = 0
    if proposal.language == "python":
        syntax = _syntax_error(code)
        while syntax and attempts < MAX_FIX_ATTEMPTS:
            attempts += 1
            raw = generate_fn(_fix_prompt(proposal.request, code, syntax))
            if not raw:
                break
            code = extract_code(raw)
            reason = check_dangerous(code)
            if reason:
                raise BlockedCode(reason)
            syntax = _syntax_error(code)
    return CodeProposal(request=proposal.request,
                        filename=proposal.filename, code=code,
                        fix_attempts=attempts, overwrite=True,
                        notes=[f"correção após erro de execução: {error[:120]}"])


# ------------------------------------------------------------------ salvar
def default_code_dir() -> Path:
    """Pasta segura padrão: JARVIS_CODE_DIR ou ~/JarvisProjetos."""
    configured = os.getenv("JARVIS_CODE_DIR", "").strip()
    if configured:
        return Path(configured).expanduser()
    return Path.home() / "JarvisProjetos"


def save_proposal(proposal: CodeProposal, code_dir: str | Path) -> Path:
    """Salva o código confirmado dentro da pasta segura.

    Nunca sobrescreve em silêncio: se o arquivo já existir e a
    proposta não for uma correção confirmada, salva com nome novo
    (``nome_2.py``); correção confirmada faz backup ``.bak`` antes.
    """
    folder = Path(code_dir).expanduser()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / sanitize_filename(proposal.filename, proposal.language)
    if target.exists():
        if proposal.overwrite:
            backup = target.with_suffix(target.suffix + ".bak")
            backup.write_text(target.read_text(encoding="utf-8"),
                              encoding="utf-8")
        else:
            stem, ext = target.stem, target.suffix
            counter = 2
            while (folder / f"{stem}_{counter}{ext}").exists():
                counter += 1
            target = folder / f"{stem}_{counter}{ext}"
    target.write_text(proposal.code.rstrip("\n") + "\n", encoding="utf-8")
    return target


# ------------------------------------------------------------------ executar
def _run_command(path: Path, language: str) -> list[str] | None:
    if language == "python":
        return [sys.executable, str(path)]
    if language == "javascript":
        return ["node", str(path)]
    if language == "powershell":
        shell = "powershell" if os.name == "nt" else "pwsh"
        return [shell, "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-File", str(path)]
    if language == "bat":
        return ["cmd", "/c", str(path)] if os.name == "nt" else None
    return None  # html: abre no navegador, não "executa"


def run_saved(path: str | Path, language: str,
              timeout: float = 30.0) -> RunResult:
    """Executa o arquivo salvo (só após confirmação), com timeout.

    Saída e erro são capturados e truncados; stdin fechado para o
    programa não ficar esperando digitação.
    """
    file_path = Path(path)
    command = _run_command(file_path, language)
    if command is None:
        return RunResult(
            ok=False,
            error="Esse tipo de arquivo não é executado aqui, senhor. "
                  "Posso abrir no navegador, se quiser.")
    try:
        completed = subprocess.run(
            command, capture_output=True, text=True, errors="replace",
            timeout=max(1.0, timeout), cwd=str(file_path.parent),
            stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired as exc:
        output = (exc.stdout or b"")
        if isinstance(output, bytes):
            output = output.decode("utf-8", "replace")
        return RunResult(ok=False, output=output[:OUTPUT_LIMIT],
                         error=f"tempo esgotado após {timeout:.0f} segundos",
                         timed_out=True)
    except (FileNotFoundError, OSError) as exc:
        return RunResult(ok=False, error=f"não consegui executar: {exc}")
    return RunResult(
        ok=completed.returncode == 0,
        output=(completed.stdout or "")[:OUTPUT_LIMIT],
        error=(completed.stderr or "")[:OUTPUT_LIMIT],
        returncode=completed.returncode,
    )
