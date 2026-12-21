"""Lógica da animação do holograma do Jarvis (sem Tkinter/display).

É a forma honesta de o Jarvis "gesticular" ao falar, estilo filme:
um núcleo circular azul com anéis que giram e pulsam, mudando de
comportamento conforme o estado — não um personagem humanoide com
gestos humanos.

Estados:
- ``ocioso``/``iniciando``: respiração lenta, anéis quase parados.
- ``ouvindo``: pulso suave, como se captasse a voz; anéis giram devagar.
- ``pensando``: anéis girando rápido, núcleo mais contraído.
- ``respondendo`` (falando): ondas expandindo em ritmo de fala e
  anéis expandindo/contraindo junto.
- ``encerrado``: tudo para, núcleo apagado.

Tudo aqui é matemática pura a partir de um contador de quadros
(``tick``), então é testável sem abrir janela nenhuma. A tela
(``core/ui.py``) só desenha o quadro calculado.
"""

import math
from dataclasses import dataclass

# Por estado: (velocidade dos anéis em graus/quadro, amplitude do pulso
# do núcleo, velocidade do pulso, ondas de fala ligadas?)
_STATE_PARAMS = {
    "ocioso": (0.4, 0.04, 0.05, False),
    "iniciando": (0.4, 0.04, 0.05, False),
    "ouvindo": (1.2, 0.10, 0.16, False),
    "pensando": (6.0, 0.05, 0.30, False),
    "respondendo": (2.4, 0.16, 0.45, True),
    "encerrado": (0.0, 0.0, 0.0, False),
}

RING_RADII = (150, 118, 86)
# Comprimento de cada arco dos anéis (graus): arcos parciais girando
# dão a sensação de "gestos" mecânicos do holograma do filme.
RING_ARCS = (210, 140, 260)
WAVE_COUNT = 3


@dataclass(frozen=True)
class HologramFrame:
    """Um quadro da animação, pronto para desenhar no canvas."""

    status: str
    core_scale: float          # 1.0 = tamanho normal do núcleo
    ring_angles: tuple[float, ...]  # ângulo inicial de cada anel (graus)
    ring_scales: tuple[float, ...]  # expansão/contração de cada anel
    wave_radii: tuple[float, ...]   # raios das ondas de fala (vazio se não fala)
    wave_alpha: tuple[float, ...]   # intensidade de cada onda (0..1)


def frame(tick: int, status: str) -> HologramFrame:
    """Calcula o quadro ``tick`` da animação para o estado dado."""
    ring_speed, amplitude, pulse_speed, speaking = _STATE_PARAMS.get(
        status, _STATE_PARAMS["ocioso"]
    )

    # Pulso do núcleo: senoide; falando, soma um segundo harmônico
    # mais rápido para imitar o ritmo irregular da fala.
    pulse = math.sin(tick * pulse_speed)
    if speaking:
        pulse = 0.7 * pulse + 0.3 * math.sin(tick * pulse_speed * 2.7)
    core_scale = 1.0 + amplitude * pulse

    # Anéis giram em sentidos alternados, cada um numa velocidade.
    ring_angles = tuple(
        (tick * ring_speed * direction * factor) % 360
        for direction, factor in ((1, 1.0), (-1, 0.7), (1, 1.4))
    )
    # Falando, os anéis expandem/contraem junto com o pulso da fala.
    if speaking:
        ring_scales = tuple(
            1.0 + 0.05 * math.sin(tick * pulse_speed + offset)
            for offset in (0.0, 1.1, 2.2)
        )
    else:
        ring_scales = (1.0, 1.0, 1.0)

    # Ondas de fala: círculos que nascem no núcleo e expandem,
    # apagando conforme crescem — como a voz "saindo" do holograma.
    wave_radii: tuple[float, ...] = ()
    wave_alpha: tuple[float, ...] = ()
    if speaking:
        radii = []
        alphas = []
        for i in range(WAVE_COUNT):
            phase = ((tick * 2 + i * 14) % 42) / 42  # 0..1, defasadas
            radii.append(60 + phase * 105)
            alphas.append(1.0 - phase)
        wave_radii = tuple(radii)
        wave_alpha = tuple(alphas)

    return HologramFrame(
        status=status,
        core_scale=core_scale,
        ring_angles=ring_angles,
        ring_scales=ring_scales,
        wave_radii=wave_radii,
        wave_alpha=wave_alpha,
    )
