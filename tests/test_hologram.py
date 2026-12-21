"""Testes da animação do holograma (matemática pura, sem display)."""

from core.hologram import frame


def _angle_delta(status, ticks=10):
    start = frame(0, status).ring_angles[0]
    end = frame(ticks, status).ring_angles[0]
    return (end - start) % 360


def test_thinking_rings_spin_faster_than_listening():
    assert _angle_delta("pensando") > _angle_delta("ouvindo")
    assert _angle_delta("ouvindo") > _angle_delta("ocioso")


def test_rings_rotate_in_alternating_directions():
    current = frame(10, "ouvindo")
    assert current.ring_angles[0] > 0
    assert current.ring_angles[1] > 270  # girando no sentido contrário


def test_speaking_has_waves_and_stronger_pulse():
    speaking = [frame(tick, "respondendo") for tick in range(60)]
    assert all(f.wave_radii for f in speaking)
    assert all(0 <= a <= 1 for f in speaking for a in f.wave_alpha)
    pulse_range = max(f.core_scale for f in speaking) - min(
        f.core_scale for f in speaking
    )
    idle = [frame(tick, "ocioso") for tick in range(200)]
    idle_range = max(f.core_scale for f in idle) - min(
        f.core_scale for f in idle
    )
    assert pulse_range > idle_range


def test_speaking_rings_expand_and_contract():
    scales = [frame(tick, "respondendo").ring_scales[0] for tick in range(60)]
    assert max(scales) > 1.0
    assert min(scales) < 1.0
    # Sem falar, os anéis mantêm o tamanho.
    assert frame(30, "ouvindo").ring_scales == (1.0, 1.0, 1.0)
    assert frame(30, "ouvindo").wave_radii == ()


def test_closed_is_still():
    current = frame(100, "encerrado")
    assert current.core_scale == 1.0
    assert current.ring_angles == (0.0, 0.0, 0.0)
    assert current.wave_radii == ()


def test_unknown_status_falls_back_to_idle():
    assert frame(10, "qualquer").ring_angles == frame(10, "ocioso").ring_angles
