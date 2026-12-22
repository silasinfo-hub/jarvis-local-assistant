"""Tela futurista do Jarvis em tela cheia (Tkinter, biblioteca padrão).

Visual estilo holograma de filme: fundo escuro com grade sutil, núcleo
de energia pulsante no centro, anéis em arco girando em sentidos
alternados, partículas orbitando e ondas de energia que expandem
conforme o status (ouvindo/pensando/respondendo). Sem imagem estática:
tudo é desenhado e animado no canvas, em tela cheia, pensado para um
segundo monitor. Pressione Esc ou F11 para sair/entrar da tela cheia;
fechar a janela fecha só a tela — o assistente continua ouvindo.

Arquitetura: a janela roda numa thread própria e recebe eventos por
uma fila (``queue.Queue``); o reconhecimento de voz, na thread
principal, nunca espera a interface.
"""

import math
import queue
import threading
from pathlib import Path

from core.config import PROJECT_ROOT
from core.hologram import RING_ARCS, RING_RADII, frame as hologram_frame
from core.ui_state import UiState, parse_geometry

BG = "#01040d"
GRID = "#07182e"
ACCENT = "#22d3ee"
ACCENT_DIM = "#0e4a66"
VIOLET = "#818cf8"
CORE = "#e0fbff"
TEXT = "#e8f4ff"
MUTED = "#8fb8d8"

_STATUS_COLORS = {
    "iniciando": MUTED,
    "ocioso": ACCENT_DIM,
    "ouvindo": "#34d399",
    "pensando": "#fbbf24",
    "respondendo": ACCENT,
    "encerrado": "#ff6b6b",
}



def _shade(hex_color: str, factor: float) -> str:
    """Clareia (factor>1) ou escurece uma cor #rrggbb."""
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    r, g, b = (max(0, min(255, int(v * factor))) for v in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


class JarvisWindow:
    """Janela holográfica do Jarvis alimentada por eventos numa fila.

    Eventos aceitos (tuplas): ``("status", "ouvindo")``,
    ``("heard", texto)`` e ``("responded", texto)``.
    """

    def __init__(self, events: queue.Queue, geometry: str | None = None,
                 project_root: Path = PROJECT_ROOT, on_command=None):
        self.events = events
        self.geometry = parse_geometry(geometry)
        self.project_root = project_root
        self.on_command = on_command
        self.state = UiState()
        self._tick = 0
        self._closed = False
        self._fullscreen = True
        self._bg_image = None
        self._bg_size = None
        self._bg_pulse = []

    # -- construção da janela (thread da UI) -------------------------
    def run(self) -> None:
        import tkinter as tk

        root = tk.Tk()
        self.root = root
        root.title("Jarvis Local Assistant")
        root.configure(bg=BG)
        root.geometry(self.geometry)
        root.minsize(720, 520)
        # Tela cheia no monitor onde abrir; Esc/F11 alterna.
        try:
            root.attributes("-fullscreen", True)
        except Exception:
            self._fullscreen = False
        root.bind("<Escape>", self._toggle_fullscreen)
        root.bind("<F11>", self._toggle_fullscreen)
        # Fechar a janela fecha só a tela; o assistente continua.
        root.protocol("WM_DELETE_WINDOW", self._close)

        self.canvas = tk.Canvas(root, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self._load_background()

        # Campo para digitar comandos (além da voz): Enter envia.
        self.entry = tk.Entry(
            root, font=("Segoe UI", 16), bg="#04182e", fg=TEXT,
            insertbackground=ACCENT, relief="flat",
            highlightthickness=2, highlightbackground=ACCENT_DIM,
            highlightcolor=ACCENT)
        self.entry.place(relx=0.5, rely=0.965, anchor="s",
                         relwidth=0.52, height=46)
        self.entry.insert(0, "Digite um comando para o Jarvis e aperte Enter…")
        self.entry.config(fg=MUTED)
        self.entry.bind("<FocusIn>", self._entry_focus)
        self.entry.bind("<Return>", self._entry_submit)

        root.after(120, self._poll_events)
        root.after(40, self._animate)
        root.mainloop()
        self._closed = True


    def _load_background(self) -> None:
        """Fundo holográfico realista (assets/jarvis_hologram.png).

        Com Pillow, redimensiona suave (LANCZOS) para cobrir a tela e
        pré-gera variantes de brilho para o pulso de energia. Sem
        Pillow, usa a imagem em resolução nativa centralizada.
        """
        path = self.project_root / "assets" / "jarvis_hologram.png"
        if not path.exists():
            return
        try:
            from PIL import Image
            self._bg_source = Image.open(path).convert("RGB")
        except Exception:
            try:
                import tkinter as tk
                self._bg_image = tk.PhotoImage(file=str(path))
            except Exception:
                self._bg_image = None

    def _background_for(self, width: int, height: int):
        """Quadro da animação holográfica profissional.

        Reproduz a sequência de quadros renderizada em
        ``assets/frames/`` (anéis girando, núcleo de energia pulsando,
        partículas e HUD vivos), em loop vai-e-volta sem corte.
        Ouvindo/respondendo, a animação acelera.
        """
        frames = getattr(self, "_frame_paths", None)
        if frames is None:
            folder = self.project_root / "assets" / "frames"
            frames = sorted(folder.glob("frame_*.jpg")) if folder.exists() else []
            self._frame_paths = frames
            self._frame_index = 0
            self._frame_dir = 1
        if not frames:
            return self._bg_image
        try:
            from PIL import Image, ImageTk
        except Exception:
            return self._bg_image

        active = self.state.status in ("ouvindo", "respondendo", "pensando")
        if active or self._tick % 2 == 0:
            self._frame_index += self._frame_dir
            if self._frame_index >= len(frames) - 1:
                self._frame_index = len(frames) - 1
                self._frame_dir = -1
            elif self._frame_index <= 0:
                self._frame_index = 0
                self._frame_dir = 1
        image = Image.open(frames[self._frame_index]).convert("RGB")
        scale = max(width / image.width, height / image.height)
        image = image.resize((round(image.width * scale),
                              round(image.height * scale)), Image.BILINEAR)
        left = (image.width - width) // 2
        top = (image.height - height) // 2
        image = image.crop((left, top, left + width, top + height))
        self._bg_frame = ImageTk.PhotoImage(image)
        return self._bg_frame


    def _entry_focus(self, _event=None) -> None:
        if self.entry.get().startswith("Digite um comando"):
            self.entry.delete(0, "end")
            self.entry.config(fg=TEXT)

    def _entry_submit(self, _event=None) -> None:
        text = self.entry.get().strip()
        if not text or text.startswith("Digite um comando"):
            return
        self.entry.delete(0, "end")
        if self.on_command is not None:
            self.on_command(text)

    def _toggle_fullscreen(self, _event=None) -> None:
        self._fullscreen = not self._fullscreen
        try:
            self.root.attributes("-fullscreen", self._fullscreen)
        except Exception:
            pass

    def _close(self) -> None:
        self._closed = True
        self.root.destroy()

    # -- desenho ------------------------------------------------------
    def _draw_frame(self) -> None:
        """Quadro do holograma: brilho em camadas, anéis segmentados,
        núcleo de energia, partículas com rastro, equalizador e HUD."""
        canvas = self.canvas
        width = max(canvas.winfo_width(), 720)
        height = max(canvas.winfo_height(), 520)
        cx, cy = width / 2, height * 0.44
        scale = min(width, height) / 780.0
        current = hologram_frame(self._tick, self.state.status)
        color = _STATUS_COLORS.get(self.state.status, ACCENT)
        tick = self._tick

        canvas.delete("all")

        background = self._background_for(width, height)
        realistic = background is not None
        if realistic:
            canvas.create_image(width / 2, height / 2, image=background)

        # Fundo: vinheta radial simulada + grade fina + brilho central.
        if not realistic:
            for radius, shade in ((620, "#020a1a"), (480, "#031226"),
                                  (350, "#041a36"), (240, "#062544")):
                r = radius * scale * 1.6
                canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                   fill=shade, outline="")
            step = 44
            for x in range(0, width, step):
                canvas.create_line(x, 0, x, height, fill=GRID)
            for y in range(0, height, step):
                canvas.create_line(0, y, width, y, fill=GRID)
            # Linhas de varredura suaves subindo.
            scan_y = (tick * 3) % height
            canvas.create_line(0, scan_y, width, scan_y, fill="#0b2f52", width=2)

            def glow_oval(r, outline, width_px=2):
                for extra, factor in ((7, 0.25), (4, 0.5), (0, 1.0)):
                    rr = r + extra * scale
                    canvas.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                                       outline=_shade(outline, factor),
                                       width=max(1, int(width_px * scale)))

            # Círculos-guia com brilho.
            for radius in (165, 245, 325):
                glow_oval(radius * scale, ACCENT_DIM, 1)

            # Ondas de energia expandindo e desvanecendo.
            for radius, alpha in zip(current.wave_radii, current.wave_alpha):
                glow_oval(radius * 2.0 * scale,
                          ACCENT if alpha > 0.55 else ACCENT_DIM, 2)

            # Anéis segmentados girando (arcos curtos com respiro entre eles).
            ring_specs = [
                (128, 1.6, 26, color, 5), (178, -1.1, 18, ACCENT, 4),
                (228, 0.8, 12, VIOLET, 3), (282, -0.55, 9, ACCENT_DIM, 6),
                (330, 0.35, 6, color, 2),
            ]
            for radius, speed, segments, shade, wpx in ring_specs:
                r = radius * scale * (1 + 0.012 * math.sin(tick / 11 + radius))
                seg_arc = 360 / segments
                for i in range(segments):
                    start = i * seg_arc + tick * speed
                    canvas.create_arc(
                        cx - r, cy - r, cx + r, cy + r, start=start,
                        extent=seg_arc * 0.62, style="arc",
                        outline=_shade(shade, 0.45), width=int(wpx * scale) + 3)
                    canvas.create_arc(
                        cx - r, cy - r, cx + r, cy + r, start=start,
                        extent=seg_arc * 0.62, style="arc", outline=shade,
                        width=max(1, int(wpx * scale)))

            # Mostrador radial fino.
            for i in range(120):
                ang = math.radians(i * 3 - tick * 0.25)
                r1 = 352 * scale
                r2 = (368 if i % 10 == 0 else 359) * scale
                canvas.create_line(cx + r1 * math.cos(ang), cy + r1 * math.sin(ang),
                                   cx + r2 * math.cos(ang), cy + r2 * math.sin(ang),
                                   fill=ACCENT_DIM, width=1)

            # Partículas com rastro orbitando em duas camadas.
        for layer, (count, orbit_r, speed) in enumerate(
                ((42, 205, 2.4), (26, 300, -1.3))):
            for i in range(count):
                base = i * (360 / count) + tick * speed
                for trail in range(5):
                    ang = math.radians(base - trail * speed * 2.2)
                    orbit = (orbit_r + 18 * math.sin(tick / 9 + i)) * scale
                    px = cx + orbit * math.cos(ang)
                    py = cy + orbit * math.sin(ang)
                    pr = max(1.0, (3.4 - trail * 0.6) * scale)
                    shade = ACCENT if layer == 0 else VIOLET
                    canvas.create_oval(px - pr, py - pr, px + pr, py + pr,
                                       fill=_shade(shade, 1 - trail * 0.18),
                                       outline="")

        # Núcleo de energia: camadas de brilho + anel interno girando.
        if not realistic:
            core_r = 54 * scale * current.core_scale
            for factor, shade in ((2.6, "#062544"), (2.0, "#0a3a63"),
                                  (1.55, ACCENT_DIM), (1.18, _shade(color, 0.75)),
                                  (0.92, color), (0.6, CORE), (0.34, "#ffffff")):
                r = core_r * factor
                canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                   fill=shade, outline="")
            for i in range(3):
                start = tick * 4 + i * 120
                r = core_r * 1.34
                canvas.create_arc(cx - r, cy - r, cx + r, cy + r, start=start,
                                  extent=64, style="arc", outline="#ffffff",
                                  width=max(2, int(3 * scale)))
            ang = math.radians(tick * 5)
            bx, by = cx + core_r * 0.4 * math.cos(ang), cy + core_r * 0.4 * math.sin(ang)
            br = core_r * 0.2
            canvas.create_oval(bx - br, by - br, bx + br, by + br,
                               fill="#ffffff", outline="")

            # Equalizador com brilho na base.
        bars = 56
        bar_w = min(12, width / (bars * 2.4))
        total_w = bars * bar_w * 1.8
        x0, base_y = cx - total_w / 2, cy + 398 * scale
        active = self.state.status in ("ouvindo", "respondendo", "pensando")
        for i in range(bars):
            wave = abs(math.sin(tick / 4.2 + i * 0.5)) * abs(
                math.sin(tick / 13 + i * 0.21))
            h = (6 + (86 if active else 26) * wave) * scale
            x = x0 + i * bar_w * 1.8
            canvas.create_rectangle(x - 2, base_y - h - 4, x + bar_w + 2,
                                    base_y, fill=_shade(color, 0.3),
                                    outline="")
            canvas.create_rectangle(x, base_y - h, x + bar_w, base_y,
                                    fill=color, outline="")
            canvas.create_rectangle(x, base_y - h, x + bar_w,
                                    base_y - h + 3, fill="#ffffff",
                                    outline="")

        # Cantos HUD futuristas.
        m, arm = 26, 54
        for x, y, dx, dy in ((m, m, 1, 1), (width - m, m, -1, 1),
                             (m, height - m, 1, -1),
                             (width - m, height - m, -1, -1)):
            canvas.create_line(x, y, x + arm * dx, y, fill=ACCENT, width=3)
            canvas.create_line(x, y, x, y + arm * dy, fill=ACCENT, width=3)

        # Textos com leve brilho (sombra deslocada).
        def glow_text(x, y, text, fill, font, **kw):
            canvas.create_text(x + 2, y + 2, text=text,
                               fill=_shade(fill, 0.35), font=font, **kw)
            canvas.create_text(x, y, text=text, fill=fill, font=font, **kw)

        glow_text(cx, 58, "J A R V I S", TEXT, ("Segoe UI", 34, "bold"))
        canvas.create_line(cx - 150, 86, cx + 150, 86, fill=ACCENT_DIM, width=2)
        glow_text(cx, 112, self.state.status_label.upper(), color,
                  ("Segoe UI", 17, "bold"))
        # Mente simulada: indicadores discretos + último pensamento.
        mind_line = self.state.mind_line()
        if mind_line:
            canvas.create_text(cx, 140, text=mind_line, fill=MUTED,
                               font=("Segoe UI", 12))
        thought = (self.state.mind or {}).get("thought")
        if thought:
            canvas.create_text(44, 44, text=f"💭 {thought}", fill=MUTED,
                               font=("Segoe UI", 12, "italic"),
                               anchor="nw", width=width // 3)
        # Prévia de código gerado / saída de execução: painel à direita.
        preview_lines = self.state.code_preview_lines()
        if preview_lines:
            panel_w = min(560, width // 2 - 60)
            panel_x = width - 44 - panel_w
            panel_y = 170
            line_h = 19
            panel_h = line_h * len(preview_lines) + 24
            canvas.create_rectangle(
                panel_x, panel_y, panel_x + panel_w, panel_y + panel_h,
                fill="#0a1626", outline=ACCENT_DIM, width=1)
            canvas.create_text(
                panel_x + 14, panel_y + 12,
                text="\n".join(preview_lines), fill=TEXT,
                font=("Consolas", 11), anchor="nw", width=panel_w - 28)
        heard = self.state.last_heard or "—"
        canvas.create_text(cx, height - 176, text=f"Você: {heard}",
                           fill=MUTED, font=("Segoe UI", 16),
                           width=width - 200)
        response = self.state.last_response or "Pois não, senhor. Às suas ordens."
        glow_text(cx, height - 118, response, TEXT,
                  ("Segoe UI", 25, "bold"), width=width - 200)
        history = chr(10).join(self.state.history_lines()[-4:])
        if history:
            canvas.create_text(44, height - 44, text=history, fill=MUTED,
                               font=("Segoe UI", 11), anchor="sw",
                               width=width // 2)
        canvas.create_text(width - 44, height - 44,
                           text="Esc: sair da tela cheia", fill=ACCENT_DIM,
                           font=("Segoe UI", 11), anchor="se")

    def _animate(self) -> None:
        if self._closed:
            return
        self._tick += 1
        self._draw_frame()
        # Animação leve via after(): nunca trava voz/comandos.
        delay = 33 if self.state.status in ("pensando", "respondendo") else 50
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
                elif kind == "mind":
                    self.state.set_mind(payload)
                elif kind == "code_preview":
                    self.state.set_code_preview(payload)
        except queue.Empty:
            pass
        self.root.after(120, self._poll_events)


def start_ui(geometry: str | None = None, on_command=None) -> queue.Queue:
    """Abre a tela numa thread própria e devolve a fila de eventos.

    Se o Tkinter/display não estiver disponível, devolve a fila mesmo
    assim: os eventos são simplesmente ignorados e o assistente segue
    funcionando só por voz.
    """
    events: queue.Queue = queue.Queue()
    window = JarvisWindow(events, geometry=geometry, on_command=on_command)

    def _run() -> None:
        try:
            window.run()
        except Exception:
            # Sem display/Tkinter: o Jarvis continua sem a tela.
            pass

    thread = threading.Thread(target=_run, name="jarvis-ui", daemon=True)
    thread.start()
    return events
