"""Testes da seleção de voz estilo jarvis, sem motor de fala real."""

from types import SimpleNamespace

from core.speaker import Speaker, select_voice


def voice(id, name, languages=None, gender=None):
    return SimpleNamespace(id=id, name=name, languages=languages or [], gender=gender)


# Vozes típicas do Windows (SAPI5).
WINDOWS_VOICES = [
    voice("maria", "Microsoft Maria Desktop - Portuguese(Brazil)", ["pt-BR"], "female"),
    voice("daniel", "Microsoft Daniel Desktop - Portuguese(Brazil)", ["pt-BR"], "male"),
    voice("zira", "Microsoft Zira Desktop - English (United States)", ["en-US"], "female"),
    voice("george", "Microsoft George Desktop - English (Great Britain)", ["en-GB"], "male"),
]


def test_jarvis_prefere_voz_masculina_no_idioma():
    assert select_voice(WINDOWS_VOICES, style="jarvis", language="pt-BR") == "daniel"


def test_jarvis_sem_voz_no_idioma_usa_masculina_britanica():
    voices = [v for v in WINDOWS_VOICES if "pt" not in str(v.languages)]
    assert select_voice(voices, style="jarvis", language="pt-BR") == "george"


def test_nome_forcado_vence_e_inexistente_nao_troca():
    assert select_voice(WINDOWS_VOICES, preferred_name="George") == "george"
    assert select_voice(WINDOWS_VOICES, preferred_name="Inexistente") is None


def test_estilo_padrao_nao_troca_voz():
    assert select_voice(WINDOWS_VOICES, style="padrao", language="pt-BR") is None
    assert select_voice([], style="jarvis") is None


class FakeEngine:
    def __init__(self, voices):
        self._voices = voices
        self.properties = {}
        self.spoken = []

    def getProperty(self, name):
        return self._voices if name == "voices" else self.properties.get(name)

    def setProperty(self, name, value):
        if name == "pitch":
            raise RuntimeError("pitch não suportado neste motor")
        self.properties[name] = value

    def say(self, text):
        self.spoken.append(text)

    def runAndWait(self):
        pass


def test_speaker_jarvis_configura_voz_e_velocidade():
    engine = FakeEngine(WINDOWS_VOICES)
    speaker = Speaker(style="jarvis", language="pt-BR", engine=engine)
    assert engine.properties["voice"] == "daniel"
    assert engine.properties["rate"] == 165  # mais lento que o padrão 180
    speaker.say("Pois não, senhor.")
    assert engine.spoken == ["Pois não, senhor."]


def test_speaker_respeita_velocidade_configurada():
    engine = FakeEngine(WINDOWS_VOICES)
    Speaker(style="jarvis", rate=150, engine=engine)
    assert engine.properties["rate"] == 150
