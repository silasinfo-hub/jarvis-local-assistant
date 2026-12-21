"""Correção de código simples, determinística e só com permissão.

Fluxo seguro em três tempos:

1. ``propose_fix`` lê o arquivo (somente dentro da pasta de projetos
   configurada, com proteção contra path traversal) e monta uma
   proposta de correção — sem alterar nada no disco.
2. A proposta (resumo + diff) é mostrada ao usuário.
3. ``apply_fix`` só é chamada após a confirmação explícita dele, e
   faz backup (``arquivo.py.bak``) antes de gravar.

As correções são mecânicas e previsíveis, apenas para Python:
espaços no fim das linhas, quebra de linha final, tabs no início das
linhas viram 4 espaços e imports simples não usados são removidos.
Se o arquivo tiver erro de sintaxe, o Jarvis apenas relata o problema
e não propõe alteração alguma.
"""

import ast
import difflib
import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class FixProposal:
    path: Path
    original: str
    fixed: str | None  # None = nada a aplicar (sem problemas ou erro de sintaxe)
    problems: list[str] = field(default_factory=list)

    @property
    def has_changes(self) -> bool:
        return self.fixed is not None and self.fixed != self.original

    def diff(self) -> str:
        if not self.has_changes:
            return ""
        return "".join(
            difflib.unified_diff(
                self.original.splitlines(keepends=True),
                self.fixed.splitlines(keepends=True),
                fromfile=str(self.path),
                tofile=f"{self.path} (proposta)",
            )
        )

    def summary(self) -> str:
        if not self.problems:
            return f"Examinei {self.path.name}, senhor, e não encontrei nada para corrigir."
        listed = "; ".join(self.problems)
        if not self.has_changes:
            return f"Examinei {self.path.name}, senhor. Encontrei: {listed}. Não vou alterar nada."
        return (
            f"Examinei {self.path.name}, senhor. Proponho corrigir: {listed}. "
            "Nada foi alterado ainda. Diga 'confirma' para eu aplicar "
            "(faço backup antes) ou 'cancela' para descartar."
        )


def resolve_project_file(spoken_name: str, projects_dir: str | Path) -> Path | None:
    """Resolve o arquivo ditado dentro da pasta de projetos.

    Retorna ``None`` se o caminho escapar da pasta (path traversal),
    se não for ``.py`` ou se o arquivo não existir.
    """
    name = spoken_name.strip().lower().strip(" .")
    name = name.replace(" ponto ", ".").replace(" barra ", "/")
    name = re.sub(r"\s+", "_", name)
    if not name.endswith(".py"):
        return None
    base = Path(projects_dir).resolve()
    candidate = (base / name).resolve()
    if base not in candidate.parents and candidate != base:
        return None
    if not candidate.is_file():
        return None
    return candidate


def _unused_simple_imports(source: str) -> list[tuple[int, str]]:
    """Imports simples (``import x`` / ``import x as y``) nunca usados."""
    tree = ast.parse(source)
    imported: dict[str, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                bound = alias.asname or alias.name.split(".")[0]
                imported[bound] = node.lineno
    used = {
        node.id for node in ast.walk(tree) if isinstance(node, ast.Name)
    } | {
        node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)
    }
    # Nomes citados em strings (ex.: __all__) contam como uso, por segurança.
    for name in list(imported):
        if name not in used and re.search(rf"\b{re.escape(name)}\b", source.split("import", 1)[-1]):
            # Aparece fora da própria linha de import apenas se houver
            # outra ocorrência além da declaração.
            occurrences = len(re.findall(rf"\b{re.escape(name)}\b", source))
            if occurrences > 1:
                used.add(name)
    return [(line, name) for name, line in imported.items() if name not in used]


def propose_fix(path: Path) -> FixProposal:
    """Analisa o arquivo e monta a proposta, sem tocar no disco."""
    original = path.read_text(encoding="utf-8")
    try:
        compile(original, str(path), "exec")
    except SyntaxError as exc:
        return FixProposal(
            path=path,
            original=original,
            fixed=None,
            problems=[f"erro de sintaxe na linha {exc.lineno}: {exc.msg}"],
        )

    problems: list[str] = []
    lines = original.split("\n")

    unused = _unused_simple_imports(original)
    unused_lines = {line for line, _ in unused}
    for _, name in unused:
        problems.append(f"import não usado: {name}")

    fixed_lines: list[str] = []
    trailing = tabs = 0
    for number, line in enumerate(lines, start=1):
        if number in unused_lines:
            continue
        new = line
        stripped_tabs = re.match(r"^(\t+)", new)
        if stripped_tabs:
            tabs += 1
            new = "    " * len(stripped_tabs.group(1)) + new[stripped_tabs.end():]
        if new != new.rstrip():
            trailing += 1
            new = new.rstrip()
        fixed_lines.append(new)
    if tabs:
        problems.append(f"tabs de indentação em {tabs} linha(s)")
    if trailing:
        problems.append(f"espaços no fim de {trailing} linha(s)")

    fixed = "\n".join(fixed_lines)
    if fixed and not fixed.endswith("\n"):
        problems.append("falta quebra de linha no fim do arquivo")
        fixed += "\n"
    elif fixed.endswith("\n\n"):
        fixed = fixed.rstrip("\n") + "\n"

    if fixed == original:
        return FixProposal(path=path, original=original, fixed=None, problems=[])
    return FixProposal(path=path, original=original, fixed=fixed, problems=problems)


def apply_fix(proposal: FixProposal) -> Path:
    """Aplica a proposta confirmada, com backup. Retorna o backup."""
    if not proposal.has_changes:
        raise ValueError("Proposta sem alterações não pode ser aplicada.")
    backup = proposal.path.with_suffix(proposal.path.suffix + ".bak")
    backup.write_text(proposal.original, encoding="utf-8")
    proposal.path.write_text(proposal.fixed, encoding="utf-8")
    return backup
