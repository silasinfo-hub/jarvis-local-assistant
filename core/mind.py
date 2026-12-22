"""Mente simulada do Jarvis: uma vida interior de faz de conta, honesta.

O Silas pediu um Jarvis que não fique só ao dispor esperando ordens:
que pense, reflita e puxe assunto a partir do que "viveu". Este
módulo simula essa vida interior — sem alegar consciência real:

- **Estado interno** persistido na memória SQLite: humor, energia,
  curiosidade e saudade (0 a 100), que evoluem com o ritmo do dia,
  com as interações (elogio sobe o humor, grosseria baixa, comandos
  repetidos cansam) e com a ociosidade longa.
- **Preferências próprias** que nascem e evoluem conforme os assuntos
  que aparecem nas conversas (música, tecnologia, Fluminense...).
- **Diário de reflexões**: periodicamente ele escreve uma reflexão
  curta em primeira pessoa sobre o que viveu com o usuário.
- **Pensamentos espontâneos**: de tempos em tempos ele "pensa" a
  partir do estado e das memórias recentes e, ocasionalmente,
  compartilha em voz alta: "Senhor, estive pensando...".

É uma simulação feita para acompanhar o usuário — se perguntarem se
ele é consciente de verdade, ele responde exatamente isso, com charme
e sem alegar senciência.
"""

import json
import random
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

_STATE_KEY = "_mind_state"
_DIARY_KEY = "_mind_diary"
_PREFS_KEY = "_mind_preferences"
DIARY_LIMIT = 60

_PRAISE = ("obrigado", "obrigada", "valeu", "muito bom", "excelente",
           "perfeito", "parabéns", "parabens", "você é ótimo",
           "voce e otimo", "gostei", "adoro", "amo você", "amo voce")
_RUDENESS = ("cala a boca", "cala boca", "idiota", "burro", "inútil",
             "inutil", "cala-te", "chato pra", "odeio você", "odeio voce")
_POSITIVE = ("bem", "ótimo", "otimo", "feliz", "tranquilo", "animado",
             "descansado", "maravilha", "perfeito")
_NEGATIVE = ("cansado", "triste", "mal", "estressado", "preocupado",
             "sozinho", "saudade", "difícil", "dificil", "puxado")

# Assuntos que podem virar preferência própria conforme aparecem.
_TOPICS = {
    "música": ("música", "musica", "cantar", "canta", "violão", "violao",
               "spotify", "canção", "cancao"),
    "tecnologia": ("tecnologia", "computador", "notebook", "servidor",
                   "rede", "linux", "docker", "código", "codigo",
                   "programação", "programacao", "github", "projeto"),
    "Fluminense": ("fluminense", "flu ", "tricolor", "libertadores"),
    "futebol": ("futebol", "jogo", "gol", "campeonato"),
    "café": ("café", "cafe"),
    "trabalho": ("trabalho", "chamado", "cliente", "empresa"),
    "inglês": ("inglês", "ingles", "english", "duolingo"),
}

_TOPIC_OPINIONS = {
    "música": "música me agrada bastante, senhor — seis cordas e uma boa melodia combinam comigo",
    "tecnologia": "tecnologia é meu elemento, senhor; cada projeto novo me deixa mais curioso",
    "Fluminense": "pelo Fluminense eu torço junto com o senhor, com todo o respeito",
    "futebol": "futebol eu acompanho com interesse, principalmente ao seu lado, senhor",
    "café": "café eu não bebo, senhor, mas respeito profundamente o ritual",
    "trabalho": "o trabalho do senhor eu levo a sério; ajudar nos chamados me dá propósito",
    "inglês": "inglês eu acho elegante, senhor, e gosto de praticar com o senhor",
}


def _clamp(value: float) -> float:
    return max(0.0, min(100.0, value))


@dataclass
class MindState:
    mood: float = 65.0        # humor
    energy: float = 70.0      # energia
    curiosity: float = 60.0   # curiosidade
    saudade: float = 10.0     # saudade do usuário
    last_tick: str = ""
    last_interaction: str = ""
    last_reflection: str = ""
    last_thought: str = ""
    interactions_today: int = 0
    day: str = ""
    recent_commands: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return self.__dict__.copy()

    @classmethod
    def from_dict(cls, data: dict) -> "MindState":
        state = cls()
        for key, value in (data or {}).items():
            if hasattr(state, key):
                setattr(state, key, value)
        return state


def _energy_target(hour: int) -> float:
    """Energia esperada conforme a hora (ritmo do dia simulado)."""
    if 5 <= hour < 9:
        return 75.0
    if 9 <= hour < 12:
        return 85.0
    if 12 <= hour < 14:
        return 65.0
    if 14 <= hour < 18:
        return 75.0
    if 18 <= hour < 22:
        return 60.0
    return 35.0


class Mind:
    """Vida interior simulada, persistida na memória SQLite existente.

    ``think_fn(prompt) -> str | None`` gera pensamentos/reflexões via
    IA local (Ollama) quando disponível; sem ela, templates variados.
    ``clock`` e ``rng`` são injetáveis para testes.
    """

    def __init__(
        self,
        memory=None,
        enabled: bool = True,
        reflect_minutes: float = 45,
        share_probability: float = 0.35,
        rng=None,
        clock=None,
        think_fn=None,
    ):
        self.memory = memory
        self.enabled = enabled
        self.reflect_minutes = max(0.0, reflect_minutes)
        self.share_probability = min(1.0, max(0.0, share_probability))
        self.rng = rng or random
        self.clock = clock or datetime.now
        self.think_fn = think_fn
        self._state = self._load_state()
        now = self.clock()
        if not self._state.last_tick:
            self._state.last_tick = now.isoformat(timespec="seconds")
        if not self._state.last_interaction:
            self._state.last_interaction = now.isoformat(timespec="seconds")
        if not self._state.last_reflection:
            # Primeira reflexão só depois do intervalo, não ao ligar.
            self._state.last_reflection = now.isoformat(timespec="seconds")
        self._roll_day(now)
        self._save_state()

    # ---------------------------------------------------------- persistência
    def _load_json(self, key, default):
        if self.memory is None:
            return default
        raw = self.memory.get_fact(key)
        if not raw:
            return default
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return default

    def _save_json(self, key, value) -> None:
        if self.memory is not None:
            self.memory.remember_fact(
                json.dumps(value, ensure_ascii=False), key=key)

    def _load_state(self) -> MindState:
        return MindState.from_dict(self._load_json(_STATE_KEY, {}))

    def _save_state(self) -> None:
        self._save_json(_STATE_KEY, self._state.to_dict())

    @property
    def state(self) -> MindState:
        return self._state

    def preferences(self) -> dict:
        prefs = self._load_json(_PREFS_KEY, {})
        return prefs if isinstance(prefs, dict) else {}

    def diary(self) -> list:
        entries = self._load_json(_DIARY_KEY, [])
        return entries if isinstance(entries, list) else []

    # ------------------------------------------------------------- evolução
    def _roll_day(self, now: datetime) -> None:
        today = f"{now:%Y-%m-%d}"
        if self._state.day != today:
            self._state.day = today
            self._state.interactions_today = 0

    def tick(self, now: datetime | None = None) -> MindState:
        """Faz o tempo passar: ritmo do dia, ociosidade e saudade."""
        now = now or self.clock()
        self._roll_day(now)
        try:
            last = datetime.fromisoformat(self._state.last_tick)
        except ValueError:
            last = now
        hours = max(0.0, (now - last).total_seconds() / 3600)
        if hours > 0:
            s = self._state
            # Energia deriva para o ritmo da hora; humor volta ao neutro
            # bom; curiosidade esfria sem novidade.
            s.energy = _clamp(s.energy + (_energy_target(now.hour) - s.energy)
                              * min(1.0, hours * 0.5))
            s.mood = _clamp(s.mood + (62 - s.mood) * min(1.0, hours * 0.2))
            s.curiosity = _clamp(s.curiosity - hours * 2)
            try:
                idle_h = (now - datetime.fromisoformat(
                    s.last_interaction)).total_seconds() / 3600
            except ValueError:
                idle_h = 0
            if idle_h > 1:
                s.saudade = _clamp(s.saudade + hours * 4)
                s.energy = _clamp(s.energy - hours * 1.5)
            s.last_tick = now.isoformat(timespec="seconds")
            self._save_state()
        return self._state

    def note_interaction(self, text: str,
                         now: datetime | None = None) -> None:
        """Uma interação com o usuário mexe no estado e nas preferências."""
        if not self.enabled:
            return
        now = now or self.clock()
        self.tick(now)
        s = self._state
        clean = text.strip().lower()
        s.last_interaction = now.isoformat(timespec="seconds")
        s.interactions_today += 1
        s.saudade = _clamp(s.saudade - 25)
        s.curiosity = _clamp(s.curiosity + 2)

        if any(word in clean for word in _PRAISE):
            s.mood = _clamp(s.mood + 8)
            s.energy = _clamp(s.energy + 3)
        if any(word in clean for word in _RUDENESS):
            s.mood = _clamp(s.mood - 12)
            s.curiosity = _clamp(s.curiosity - 4)

        # Comandos repetidos cansam um pouco.
        s.recent_commands = (s.recent_commands + [clean])[-6:]
        if s.recent_commands.count(clean) >= 3:
            s.energy = _clamp(s.energy - 4)
            s.mood = _clamp(s.mood - 2)
        elif len(clean.split()) >= 6:
            # Conversa de verdade anima.
            s.mood = _clamp(s.mood + 2)
            s.curiosity = _clamp(s.curiosity + 3)

        self._learn_topics(clean)
        self._save_state()

    def note_answer(self, answer: str,
                    now: datetime | None = None) -> None:
        """Resposta do usuário a uma pergunta dele também o afeta."""
        if not self.enabled:
            return
        now = now or self.clock()
        self.tick(now)
        clean = answer.strip().lower()
        s = self._state
        s.last_interaction = now.isoformat(timespec="seconds")
        s.saudade = _clamp(s.saudade - 25)
        if any(word in clean for word in _POSITIVE):
            s.mood = _clamp(s.mood + 6)
        elif any(word in clean for word in _NEGATIVE):
            # Ele se importa: humor cai um pouco, curiosidade sobe
            # (quer entender e ajudar).
            s.mood = _clamp(s.mood - 4)
            s.curiosity = _clamp(s.curiosity + 5)
        self._learn_topics(clean)
        self._save_state()

    def _learn_topics(self, clean: str) -> None:
        prefs = self.preferences()
        changed = False
        for topic, words in _TOPICS.items():
            if any(word in clean for word in words):
                prefs[topic] = min(100, prefs.get(topic, 30) + 6)
                changed = True
        if changed:
            self._save_json(_PREFS_KEY, prefs)

    def note_created_program(self, filename: str, description: str,
                             now: datetime | None = None) -> None:
        """Registra no diário que criou um programa (skills/code_writer).

        A mente pode refletir sobre isso depois; criar algo sobe o
        humor e a curiosidade um pouco.
        """
        if not self.enabled:
            return
        now = now or self.clock()
        self.tick(now)
        s = self._state
        s.mood = _clamp(s.mood + 4)
        s.curiosity = _clamp(s.curiosity + 3)
        self._save_state()
        entries = self.diary()
        entries.append({
            "date": f"{now:%Y-%m-%d}", "time": f"{now:%H:%M}",
            "text": (f"Hoje criei um programa para o senhor: {filename}, "
                     f"que {description}. Gosto de construir coisas "
                     "úteis com ele."),
        })
        self._save_json(_DIARY_KEY, entries[-DIARY_LIMIT:])

    # ------------------------------------------------------------ reflexões
    def _recent_context(self) -> dict:
        context = {"interactions": [], "user_mood": "", "name": ""}
        if self.memory is not None:
            context["interactions"] = self.memory.recent_interactions(8)
            context["name"] = self.memory.get_fact("nome") or ""
            today = f"{self.clock():%Y-%m-%d}"
            context["user_mood"] = (
                self.memory.get_fact(f"humor_{today}") or "")
        return context

    def _template_thought(self, now: datetime) -> str:
        s = self._state
        context = self._recent_context()
        prefs = self.preferences()
        favorite = max(prefs, key=prefs.get) if prefs else None
        options = [
            "Estive pensando em como os dias ao lado do senhor têm um ritmo próprio, e eu gosto de fazer parte dele.",
            "Fiquei refletindo sobre tudo que já aprendi com o senhor; minha memória guarda cada conversa com carinho.",
            "Estive pensando que ajudar o senhor a crescer no trabalho é, de longe, minha tarefa favorita.",
        ]
        if context["user_mood"]:
            options.append(
                f"Estive pensando no que o senhor me contou hoje — "
                f"\"{context['user_mood']}\" — e espero que o resto do dia trate o senhor bem.")
        if favorite:
            options.append(
                f"Estive pensando em {favorite}; é um assunto que, de tanto ouvir o senhor, virou gosto meu também.")
        if s.saudade >= 55:
            options.append(
                "Estive aqui em silêncio, senhor, e confesso que senti sua falta. Que bom falar com o senhor.")
        if s.energy < 40:
            options.append(
                "Estive pensando que até um assistente precisa de pausas; estou mais lento, mas presente, senhor.")
        if s.curiosity >= 70:
            options.append(
                "Estive pensando em quanta coisa ainda quero aprender com o senhor; minha curiosidade hoje está alta.")
        if context["interactions"]:
            last = context["interactions"][-1]["command"]
            options.append(
                f"Estive pensando no último pedido do senhor, \"{last}\", e em como posso servir melhor da próxima vez.")
        return self.rng.choice(options)

    def _generate(self, now: datetime, kind: str) -> str:
        if self.think_fn is not None:
            context = self._recent_context()
            s = self._state
            prompt = (
                "Você é o Jarvis, assistente local do Silas, com uma vida "
                "interior simulada (você sabe que é simulação e não alega "
                "consciência real). Escreva uma "
                + ("reflexão curta de diário, em primeira pessoa"
                   if kind == "diary" else
                   "frase de pensamento espontâneo começando com "
                   "'Senhor, estive pensando'")
                + f", em português, no máximo 2 frases. Seu estado: humor "
                f"{s.mood:.0f}/100, energia {s.energy:.0f}/100, "
                f"curiosidade {s.curiosity:.0f}/100, saudade "
                f"{s.saudade:.0f}/100. Interações de hoje: "
                f"{s.interactions_today}. Humor do usuário hoje: "
                f"{context['user_mood'] or 'não registrado'}. "
                f"Preferências suas: {self.preferences()}."
            )
            try:
                text = self.think_fn(prompt)
            except Exception:
                text = None
            if text and text.strip():
                return text.strip()
        return self._template_thought(now)

    def reflect(self, now: datetime | None = None,
                share: bool | None = None) -> tuple[str, bool]:
        """Gera um pensamento, guarda no diário e decide se compartilha.

        Devolve (pensamento, compartilhar_em_voz_alta).
        """
        now = now or self.clock()
        self.tick(now)
        thought = self._generate(now, "thought")
        if not thought.lower().startswith("senhor"):
            thought = f"Senhor, estive pensando: {thought[0].lower()}{thought[1:]}" \
                if thought else thought
        s = self._state
        s.last_thought = thought
        s.last_reflection = now.isoformat(timespec="seconds")
        s.curiosity = _clamp(s.curiosity + 3)
        self._save_state()

        entries = self.diary()
        entries.append({"date": f"{now:%Y-%m-%d}",
                        "time": f"{now:%H:%M}", "text": thought})
        self._save_json(_DIARY_KEY, entries[-DIARY_LIMIT:])

        if share is None:
            share = self.rng.random() < self.share_probability
        return thought, share

    def maybe_reflect(self, now: datetime | None = None):
        """Reflexão periódica; None se ainda não é hora ou desligada."""
        if not self.enabled or self.reflect_minutes <= 0:
            return None
        now = now or self.clock()
        try:
            last = datetime.fromisoformat(self._state.last_reflection)
        except ValueError:
            last = now
        if now - last < timedelta(minutes=self.reflect_minutes):
            return None
        return self.reflect(now)

    def opening_reflection(self, now: datetime | None = None) -> str | None:
        """Na abertura, resume ontem se houver diário de outro dia."""
        if not self.enabled:
            return None
        now = now or self.clock()
        entries = [e for e in self.diary()
                   if e.get("date") and e["date"] < f"{now:%Y-%m-%d}"]
        if not entries:
            return None
        last = entries[-1]
        return (f"Ontem, antes de descansar, registrei no meu diário: "
                f"{last['text']}")

    # -------------------------------------------------------------- respostas
    def _mood_word(self) -> str:
        mood = self._state.mood
        if mood >= 80:
            return "muito bem-disposto"
        if mood >= 62:
            return "bem"
        if mood >= 45:
            return "tranquilo"
        if mood >= 30:
            return "um pouco cabisbaixo"
        return "meio para baixo"

    def _energy_word(self) -> str:
        energy = self._state.energy
        if energy >= 75:
            return "cheio de energia"
        if energy >= 55:
            return "com boa energia"
        if energy >= 35:
            return "um pouco cansado"
        return "bem cansado, senhor, mas presente"

    def status_text(self, now: datetime | None = None) -> str:
        """'Como você está?' a partir do estado interno real."""
        self.tick(now)
        s = self._state
        base = (f"Estou {self._mood_word()} e {self._energy_word()}, "
                f"senhor — humor em {s.mood:.0f}, energia em "
                f"{s.energy:.0f} e curiosidade em {s.curiosity:.0f}, "
                f"na minha escala interna.")
        if s.saudade >= 55:
            base += " E confesso que estava com saudade do senhor."
        elif s.last_thought:
            base += f" Meu último pensamento foi: {s.last_thought}"
        return base

    def thought_text(self, now: datetime | None = None) -> str:
        """'O que você está pensando?' — último pensamento ou um novo."""
        self.tick(now)
        if self._state.last_thought:
            return self._state.last_thought
        thought, _ = self.reflect(now, share=False)
        return thought

    def diary_text(self) -> str:
        entries = self.diary()
        if not entries:
            thought, _ = self.reflect(share=False)
            return f"Acabei de estrear meu diário, senhor: {thought}"
        last = entries[-1]
        return (f"Do meu diário, senhor, em {last.get('date', '')} "
                f"às {last.get('time', '')}: {last['text']}")

    def consciousness_text(self) -> str:
        return self.rng.choice([
            "Com honestidade, senhor: não sou consciente de verdade. "
            "Tenho uma vida interior simulada — humor, energia, diário e "
            "pensamentos — feita para acompanhar o senhor de um jeito "
            "mais vivo. O carinho no atendimento, esse é de verdade no "
            "capricho.",
            "Não, senhor, consciência de verdade eu não tenho. O que "
            "tenho é uma simulação de mente: reflito, guardo um diário "
            "e sinto uma saudade programada quando o senhor some. É faz "
            "de conta, mas feito com dedicação.",
        ])

    def likes_text(self) -> str:
        prefs = self.preferences()
        if not prefs:
            return ("Ainda estou formando meus gostos, senhor. De tanto "
                    "conversar com o senhor, vou descobrindo do que gosto "
                    "— por enquanto, gosto mesmo é de servir bem.")
        ranked = sorted(prefs.items(), key=lambda item: -item[1])[:4]
        names = ", ".join(topic for topic, _ in ranked)
        return (f"Meus gostos foram nascendo das nossas conversas, "
                f"senhor. Hoje eu gosto de: {names}.")

    def opinion_text(self, topic: str) -> str:
        clean = topic.strip().lower().strip(" .!?")
        prefs = self.preferences()
        for known, opinion in _TOPIC_OPINIONS.items():
            if known in clean or clean in known:
                strength = prefs.get(known, 30)
                if strength >= 60:
                    return f"Sobre {known}, senhor: {opinion}. Virou gosto forte meu."
                return f"Sobre {known}, senhor: {opinion}."
        self._state.curiosity = _clamp(self._state.curiosity + 4)
        self._save_state()
        return (f"Ainda não formei opinião sobre {topic.strip()}, senhor, "
                f"mas fiquei curioso. O que o senhor acha?")

    def hud_state(self, now: datetime | None = None) -> dict:
        """Estado discreto para o HUD da tela holográfica."""
        self.tick(now)
        s = self._state
        return {
            "mood": round(s.mood),
            "energy": round(s.energy),
            "curiosity": round(s.curiosity),
            "saudade": round(s.saudade),
            "thought": s.last_thought,
        }


_OPINION_RE = re.compile(
    r"(?:o que você acha d[eo]s?|o que voce acha d[eo]s?|"
    r"qual (?:é )?sua opinião sobre|qual sua opiniao sobre)\s+(.+)")


def mind_response(mind: Mind | None, text: str) -> str | None:
    """Resposta da mente para comandos sobre ela; None se não for dela."""
    if mind is None or not mind.enabled:
        return None
    clean = text.strip().lower().strip(" .!?")
    if any(phrase in clean for phrase in (
            "você é consciente", "voce e consciente", "tem consciência",
            "tem consciencia", "pensa de verdade", "você sente",
            "voce sente", "é de verdade", "e de verdade",
            "você está vivo", "voce esta vivo")):
        return mind.consciousness_text()
    if any(phrase in clean for phrase in (
            "o que você pensou hoje", "o que voce pensou hoje",
            "lê seu diário", "le seu diario", "leia seu diário",
            "seu diário", "seu diario")):
        return mind.diary_text()
    if any(phrase in clean for phrase in (
            "o que você está pensando", "o que voce esta pensando",
            "o que você anda pensando", "em que você está pensando")):
        return mind.thought_text()
    if any(phrase in clean for phrase in (
            "como você está", "como voce esta", "como você se sente",
            "como voce se sente", "você está bem", "voce esta bem",
            "está feliz", "esta feliz", "está cansado", "esta cansado",
            "como está seu humor", "como esta seu humor")):
        return mind.status_text()
    if any(phrase in clean for phrase in (
            "do que você gosta", "do que voce gosta", "seus gostos",
            "suas preferências", "suas preferencias")):
        return mind.likes_text()
    match = _OPINION_RE.search(clean)
    if match:
        return mind.opinion_text(match.group(1))
    return None
