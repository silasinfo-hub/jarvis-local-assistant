"""Fala do Jarvis (pyttsx3) com estilo de voz configurável.

Estilo ``jarvis`` (padrão): voz masculina calma e formal, estilo mordomo
britânico — apenas o *estilo*, sem imitar a voz de nenhum ator ou filme.
A voz concreta depende das vozes instaladas no sistema: o Jarvis procura
automaticamente uma voz masculina no idioma configurado (ex.: no Windows,
"Microsoft Daniel" em pt-BR); se não houver, tenta uma voz masculina
britânica/inglesa; se nada servir, mantém a voz padrão do sistema.

Configuração por variáveis de ambiente (ver ``core/config.py``):
``VOICE_STYLE`` (``jarvis`` ou ``padrao``), ``VOICE_RATE`` (velocidade;
``TTS_RATE`` continua aceito), ``VOICE_PITCH`` (tom, só em motores que
suportam, ex.: espeak no Linux) e ``VOICE_NAME`` (forçar uma voz pelo
nome, ex.: ``Daniel``).
"""

# Nomes conhecidos de vozes masculinas (Windows/SAPI e espeak).
_MALE_HINTS = (
    "daniel", "david", "george", "ryan", "james", "richard", "mark",
    "paul", "ricardo", "antonio", "antônio", "felipe", "male",
)
# Nomes conhecidos de vozes femininas, para não escolhê-las no estilo jarvis.
_FEMALE_HINTS = (
    "maria", "zira", "hazel", "susan", "francisca", "luciana", "camila",
    "vitoria", "vitória", "raquel", "heloisa", "heloísa", "catarina",
    "joana", "female",
)

# Padrões por estilo: (velocidade em palavras/min, tom espeak 0-99).
_STYLE_DEFAULTS = {
    "jarvis": {"rate": 165, "pitch": 40},   # mais lento e mais grave
    "padrao": {"rate": 180, "pitch": None},
}


def _voice_text(voice) -> str:
    """Texto pesquisável de uma voz: nome + id + idiomas, em minúsculas."""
    parts = [getattr(voice, "name", "") or "", getattr(voice, "id", "") or ""]
    for lang in getattr(voice, "languages", None) or []:
        parts.append(lang.decode("utf-8", "ignore") if isinstance(lang, bytes) else str(lang))
    return " ".join(parts).lower()


def _is_male(voice, text: str) -> bool:
    gender = str(getattr(voice, "gender", "") or "").lower()
    if "male" in gender and "female" not in gender:
        return True
    return any(hint in text for hint in _MALE_HINTS)


def _is_female(voice, text: str) -> bool:
    gender = str(getattr(voice, "gender", "") or "").lower()
    if "female" in gender:
        return True
    return any(hint in text for hint in _FEMALE_HINTS)


def select_voice(voices, style: str = "jarvis", language: str = "pt-BR",
                 preferred_name: str | None = None):
    """Escolhe a melhor voz da lista e devolve o ``id`` dela (ou ``None``).

    Prioridade no estilo ``jarvis``: nome forçado (``VOICE_NAME``) >
    voz masculina no idioma configurado > voz masculina britânica/inglesa
    > qualquer voz no idioma. Sem candidata razoável, devolve ``None``
    para manter a voz padrão do sistema.
    """
    voices = list(voices or [])
    if not voices:
        return None

    if preferred_name:
        wanted = preferred_name.lower()
        for voice in voices:
            if wanted in _voice_text(voice):
                return voice.id
        return None  # nome forçado não existe: não troca a voz

    if style != "jarvis":
        return None

    lang = (language or "").lower().replace("_", "-")
    lang_root = lang.split("-")[0]

    best_id, best_score = None, 0
    for voice in voices:
        text = _voice_text(voice)
        score = 0
        if lang and lang in text:
            score += 60
        elif lang_root and (lang_root in text or _language_name(lang_root) in text):
            score += 50
        if _is_male(voice, text):
            score += 40
        if _is_female(voice, text):
            score -= 40
        if "en-gb" in text or "en_gb" in text or "british" in text or "great britain" in text:
            score += 15  # sotaque britânico combina com o estilo mordomo
        if score > best_score:
            best_id, best_score = voice.id, score
    return best_id


def _language_name(root: str) -> str:
    return {"pt": "portuguese", "en": "english", "es": "spanish"}.get(root, root)


class Speaker:
    def __init__(self, rate: int | None = None, style: str = "jarvis",
                 pitch: int | None = None, voice_name: str | None = None,
                 language: str = "pt-BR", engine=None):
        if engine is None:
            import pyttsx3  # import tardio: testes não precisam do motor

            engine = pyttsx3.init()
        self.engine = engine
        defaults = _STYLE_DEFAULTS.get(style, _STYLE_DEFAULTS["padrao"])

        voice_id = select_voice(
            self._available_voices(), style=style,
            language=language, preferred_name=voice_name,
        )
        if voice_id:
            self._set_property("voice", voice_id)

        self._set_property("rate", rate if rate is not None else defaults["rate"])

        chosen_pitch = pitch if pitch is not None else defaults["pitch"]
        if chosen_pitch is not None:
            # Nem todo motor aceita "pitch" (o SAPI5 do Windows ignora);
            # onde aceita (espeak), 40 é um tom mais grave que o padrão 50.
            self._set_property("pitch", chosen_pitch)

    def _available_voices(self):
        try:
            return self.engine.getProperty("voices") or []
        except Exception:
            return []

    def _set_property(self, name: str, value) -> None:
        try:
            self.engine.setProperty(name, value)
        except Exception:
            pass  # propriedade não suportada neste motor: segue sem ela

    def say(self, text: str):
        self.engine.say(text)
        self.engine.runAndWait()
