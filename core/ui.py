"""Tela intuitiva do Jarvis (Tkinter, biblioteca padrão).

Janela escura/azul, pensada para ficar num segundo monitor mostrando
o status (ouvindo/pensando/respondendo), o comando reconhecido e a
resposta em texto grande, com histórico curto da conversa.

Arquitetura: a janela roda numa thread própria e recebe eventos por
uma fila (``queue.Queue``); o reconhecimento de voz, na thread
principal, nunca espera a interface. Fechar a janela apenas fecha a
tela — o assistente continua ouvindo e respondendo por voz (para
encerrar de verdade, diga "jarvis, parar escuta").

Se existir ``assets/jarvis.png`` no projeto, a imagem é exibida; senão,
um holograma é desenhado com canvas (círculos concêntricos azuis que
pulsam conforme o status).
"""

import queue
import threading
from pathlib import Path

from core.config import PROJECT_ROOT
from core.hologram import RING_ARCS, RING_RADII, frame as hologram_frame
from core.ui_state import UiState, parse_geometry

BG = "#050b14"
PANEL = "#0a1626"
ACCENT = "#35b6ff"
ACCENT_DIM = "#14507a"
TEXT = "#e8f4ff"
MUTED = "#8fb8d8"

_STATUS_COLORS = {
    "iniciando": MUTED,
    "ocioso": ACCENT_DIM,
    "ouvindo": "#37e08b",
    "pensando": "#ffc857",
    "respondendo": ACCENT,
    "encerrado": "#ff6b6b",
}


class JarvisWindow:
    """Janela do Jarvis alimentada por eventos numa fila.

    Eventos aceitos (tuplas): ``("status", "ouvindo")``,
    ``("heard", texto)`` e ``("responded", texto)``.
    """

    def __init__(self, events: queue.Queue, geometry: str | None = None,
                 project_root: Path = PROJECT_ROOT):
        self.events = events
        self.geometry = parse_geometry(geometry)
        self.project_root = project_root
        self.state = UiState()
        self._tick = 0
        self._image = None
        self._closed = False

    # -- construção da janela (thread da UI) -------------------------
    def run(self) -> None:
        import tkinter as tk

        root = tk.Tk()
        self.root = root
        root.title("Jarvis Local Assistant")
        root.configure(bg=BG)
        root.geometry(self.geometry)
        root.minsize(720, 520)
        # Fechar a janela fecha só a tela; o assistente continua.
        root.protocol("WM_DELETE_WINDOW", self._close)

        self.canvas = tk.Canvas(root, width=340, height=340, bg=BG,
                                highlightthickness=0)
        self.canvas.pack(pady=(24, 4))
        self._load_image()
        self._draw_frame()

        self.status_label = tk.Label(
            root, text=self.state.status_label, bg=BG, fg=ACCENT,
            font=("Segoe UI", 20, "bold"),
        )
        self.status_label.pack(pady=(4, 12))

        panel = tk.Frame(root, bg=PANEL, padx=20, pady=14)
        panel.pack(fill="x", padx=28)
        tk.Label(panel, text="Você disse:", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 13)).pack(anchor="w")
        self.heard_label = tk.Label(
            panel, text="—", bg=PANEL, fg=TEXT, font=("Segoe UI", 17),
            wraplength=1000, justify="left",
        )
        self.heard_label.pack(anchor="w", pady=(0, 10))
        tk.Label(panel, text="Jarvis:", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 13)).pack(anchor="w")
        self.response_label = tk.Label(
            panel, text="Pois não, senhor. Às suas ordens.", bg=PANEL,
            fg=TEXT, font=("Segoe UI", 20), wraplength=1000, justify="left",
        )
        self.response_label.pack(anchor="w")

        self.history_label = tk.Label(
            root, text="", bg=BG, fg=MUTED, font=("Segoe UI", 12),
            justify="left", anchor="nw",
        )
        self.history_label.pack(fill="both", expand=True, padx=28, pady=14)

        root.after(120, self._poll_events)
        root.after(90, self._animate)
        root.mainloop()
        self._closed = True

    def _close(self) -> None:
        self._closed = True
        self.root.destroy()

    # -- desenho ------------------------------------------------------
    def _load_image(self) -> None:
        """Se houver assets/jarvis.png, ele vira o centro do holograma."""
        image_path = self.project_root / "assets" / "jarvis.png"
        if image_path.exists():
            try:
                import tkinter as tk

                self._image = tk.PhotoImage(file=str(image_path))
            except Exception:
                self._image = None  # imagem inválida: só o holograma

    def _draw_frame(self) -> None:
        """Desenha um quadro do holograma animado (core/hologram.py).

        Núcleo azul pulsante, anéis em arco girando em sentidos
        alternados e, ao falar, ondas expandindo em ritmo de fala —
        os "gestos" de um holograma estilo filme.
        """
        self.canvas.delete("all")
        cx = cy = 170
        current = hologram_frame(self._tick, self.state.status)
        color = _STATUS_COLORS.get(self.state.status, ACCENT)

        # Ondas de fala (atrás de tudo), apagando conforme expandem.
        for radius, alpha in zip(current.wave_radii, current.wave_alpha):
            shade = ACCENT if alpha > 0.55 else ACCENT_DIM
            self.canvas.create_oval(
                cx - radius, cy - radius, cx + radius, cy + radius,
                outline=shade, width=2,
            )

        # Anéis em arco girando, expandindo/contraindo ao falar.
        for radius, angle, arc, scale in zip(
            RING_RADII, current.ring_angles, RING_ARCS, current.ring_scales
        ):
            r = radius * scale
            self.canvas.create_arc(
                cx - r, cy - r, cx + r, cy + r,
                start=angle, extent=arc, style="arc",
                outline=color, width=4,
            )

        # Centro: imagem do Jarvis se houver; senão, núcleo pulsante.
        if self._image is not None:
            self.canvas.create_image(cx, cy, image=self._image)
        else:
            core_r = 34 * current.core_scale
            self.canvas.create_oval(
                cx - core_r, cy - core_r, cx + core_r, cy + core_r,
                fill=color, outline="",
            )
            inner_r = core_r * 0.55
            self.canvas.create_oval(
                cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r,
                fill=TEXT, outline="",
            )

    def _animate(self) -> None:
        if self._closed:
            return
        self._tick += 1
        self._draw_frame()
        # Animação leve via after(): nunca trava voz/comandos.
        delay = 40 if self.state.status in ("pensando", "respondendo") else 70
        self.root.after(delay, self._animate)

    # -- eventos vindos da thread principal ---------------------------
    def _poll_events(self) -> None:
        if self._closed:
            return
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "status":
                    self.state.set_status(payload)
                elif kind == "heard":
                    self.state.heard(payload)
                elif kind == "responded":
                    self.state.responded(payload)
                self._refresh()
        except queue.Empty:
            pass
        self.root.after(120, self._poll_events)

    def _refresh(self) -> None:
        self.status_label.config(
            text=self.state.status_label,
            fg=_STATUS_COLORS.get(self.state.status, ACCENT),
        )
        self.heard_label.config(text=self.state.last_heard or "—")
        if self.state.last_response:
            self.response_label.config(text=self.state.last_response)
        lines = self.state.history_lines()
        self.history_label.config(text="\n".join(lines[-8:]))


def start_ui(geometry: str | None = None) -> queue.Queue:
    """Abre a tela numa thread própria e devolve a fila de eventos.

    Se o Tkinter/display não estiver disponível, devolve a fila mesmo
    assim: os eventos são simplesmente ignorados e o assistente segue
    funcionando só por voz.
    """
    events: queue.Queue = queue.Queue()
    window = JarvisWindow(events, geometry=geometry)

    def _run() -> None:
        try:
            window.run()
        except Exception:
            # Sem display/Tkinter: o Jarvis continua sem a tela.
            pass

    thread = threading.Thread(target=_run, name="jarvis-ui", daemon=True)
    thread.start()
    return events
