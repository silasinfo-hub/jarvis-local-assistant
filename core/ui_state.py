"""Estado da tela do Jarvis, separado do Tkinter para ser testável.

A janela (``core/ui.py``) apenas desenha o que está aqui. Toda a lógica
de status, histórico e formatação fica neste módulo, sem depender de
display nem de biblioteca gráfica.
"""

import re
from dataclasses import dataclass, field

STATUS_LABELS = {
    "iniciando": "Iniciando...",
    "ocioso": "Às suas ordens, senhor",
    "ouvindo": "Ouvindo — diga \"jarvis\" e o comando",
    "pensando": "Pensando...",
    "respondendo": "Respondendo",
    "encerrado": "Encerrado",
}

MAX_HISTORY = 8
DEFAULT_GEOMETRY = "1200x800"
_GEOMETRY_RE = re.compile(r"^(\d{3,5})x(\d{3,5})([+-]\d{1,5})?([+-]\d{1,5})?$")


def parse_geometry(value: str | None) -> str:
    """Valida uma geometria Tkinter (``LARGURAxALTURA[+X+Y]``).

    Valor inválido ou vazio cai no padrão, bom para um segundo monitor.
    Exemplos: ``1200x800``, ``1200x800+1920+0`` (segundo monitor à
    direita de um principal de 1920px de largura).
    """
    if value and _GEOMETRY_RE.match(value.strip()):
        return value.strip()
    return DEFAULT_GEOMETRY


@dataclass
class UiState:
    """O que a tela mostra: status, última conversa e histórico curto."""

    status: str = "iniciando"
    last_heard: str = ""
    last_response: str = ""
    history: list[tuple[str, str]] = field(default_factory=list)
    # Mente simulada (core/mind.py): indicadores discretos no HUD.
    mind: dict = field(default_factory=dict)
    # Prévia de código gerado / saída de execução (skills/code_writer.py).
    code_preview: str = ""

    def set_code_preview(self, text: str) -> None:
        self.code_preview = (text or "").strip()

    def code_preview_lines(self, limit: int = 14) -> list[str]:
        lines = self.code_preview.splitlines()
        return [line[:72] for line in lines[:limit]]

    def set_mind(self, mind: dict) -> None:
        if isinstance(mind, dict):
            self.mind = mind

    def mind_line(self) -> str:
        """Linha discreta do HUD: humor/energia/curiosidade."""
        if not self.mind:
            return ""
        return (f"humor {self.mind.get('mood', '—')} · "
                f"energia {self.mind.get('energy', '—')} · "
                f"curiosidade {self.mind.get('curiosity', '—')}")

    def set_status(self, status: str) -> None:
        if status in STATUS_LABELS:
            self.status = status

    @property
    def status_label(self) -> str:
        return STATUS_LABELS.get(self.status, self.status)

    def heard(self, text: str) -> None:
        """Registra o comando reconhecido e entra em 'pensando'."""
        self.last_heard = text.strip()
        self.set_status("pensando")

    def responded(self, text: str) -> None:
        """Registra a resposta e guarda o par no histórico curto."""
        self.last_response = text.strip()
        self.set_status("respondendo")
        if self.last_heard or self.last_response:
            self.history.append((self.last_heard, self.last_response))
            self.history = self.history[-MAX_HISTORY:]

    def history_lines(self) -> list[str]:
        """Histórico formatado para exibição, do mais antigo ao recente."""
        lines = []
        for heard, response in self.history:
            if heard:
                lines.append(f"Você: {heard}")
            if response:
                lines.append(f"Jarvis: {response}")
        return lines
