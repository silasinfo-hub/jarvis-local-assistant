"""Perguntas espontâneas do Jarvis: ele também puxa conversa.

Até aqui o Jarvis só escutava e respondia. Este módulo dá a ele
iniciativa, de forma educada e sem ser chato:

- **Abertura:** ao iniciar, cumprimenta conforme o período do dia e
  faz uma pergunta (ex.: "Bom dia, senhor. Como o senhor dormiu?").
- **Continuação:** depois de responder, ocasionalmente emenda uma
  pergunta relacionada (probabilidade configurável).
- **Ociosidade:** após X minutos sem interação, faz uma pergunta
  espontânea (configurável; 0 desliga).

Quando ele pergunta, a próxima fala do usuário (voz ou digitada) é
tratada como resposta à pergunta — sem exigir a wake word, dentro de
uma janela curta de segurança — registrada na memória e comentada
com uma frase natural (IA local via Ollama, se disponível; senão
respostas embutidas).

As últimas perguntas feitas ficam guardadas na memória SQLite para
não repetir a mesma pergunta em seguida.
"""

import json
import random
from dataclasses import dataclass
from datetime import datetime, timedelta

# Janela para responder sem wake word depois de uma pergunta dele.
ANSWER_WINDOW = timedelta(minutes=5)
# Quantas perguntas recentes evitar repetir.
RECENT_LIMIT = 10

_RECENT_KEY = "_perguntas_recentes"

# Banco de perguntas por contexto, em pt-BR, no tom formal do Jarvis.
QUESTION_BANK: dict[str, list[str]] = {
    "manha": [
        "Como o senhor dormiu, senhor?",
        "Como está começando o dia, senhor?",
        "Já tomou café, senhor? Como está a energia para hoje?",
        "O que o senhor tem planejado para hoje?",
        "Acordou bem, senhor? Algum plano especial para o dia?",
    ],
    "tarde": [
        "Como está sendo a tarde, senhor?",
        "Como o senhor está se sentindo até aqui no dia?",
        "Já almoçou bem, senhor? Como está o ritmo por aí?",
        "Alguma novidade boa nesta tarde, senhor?",
    ],
    "noite": [
        "Como foi o dia, senhor?",
        "Como o senhor está nesta noite? Conseguiu descansar um pouco?",
        "O dia rendeu bem, senhor? Qual foi o ponto alto?",
        "Está pensando em encerrar por hoje, senhor, ou ainda tem planos?",
    ],
    "trabalho": [
        "Como estão os chamados hoje, senhor? Algum caso difícil?",
        "Como está o trabalho, senhor? A fila está tranquila?",
        "Teve algum atendimento interessante hoje, senhor?",
        "Como o senhor avalia o dia de trabalho até aqui?",
    ],
    "projetos": [
        "Como andam os projetos, senhor? Algum avanço no portfólio?",
        "O senhor tem pensado em algum projeto novo ultimamente?",
        "Qual projeto o senhor quer tocar a seguir, senhor?",
        "Como está o Jarvis na sua avaliação, senhor? Algo a melhorar?",
    ],
    "fim_de_semana": [
        "Como está o fim de semana, senhor? Conseguindo descansar?",
        "Algum plano bom para o fim de semana, senhor?",
        "O senhor vai aproveitar para relaxar ou para mexer nos projetos?",
    ],
    "geral": [
        "Como o senhor está, de verdade?",
        "Tem algo em que eu possa ajudar além dos comandos, senhor?",
        "O que o senhor tem achado dos nossos dias de trabalho juntos?",
        "Alguma coisa nova que o senhor queira me ensinar hoje?",
        "Como está o humor por aí, senhor?",
    ],
}

# Começos de frase que indicam comando, não resposta à pergunta.
# Se o usuário ignorar a pergunta e der um comando, o comando vence.
_COMMAND_PREFIXES = (
    "abre", "abrir", "abra", "pesquisa", "pesquisar", "busca", "buscar",
    "lembra", "lembre", "guarda", "anota", "aprende", "esquece",
    "corrige", "corrigir", "faz backup", "restaura", "recupera",
    # Confirmações e pedidos de código nunca são resposta a pergunta:
    # há propostas aguardando "confirma"/"cancela" no roteador.
    "confirma", "confirmo", "cancela", "cancelar", "descarta",
    "cria um script", "cria um programa", "cria um código",
    "cria um codigo", "cria um arquivo", "escreve um script",
    "escreve um programa", "faz um script", "faz um programa",
    "codifica", "codifique",
    "parar escuta", "encerrar", "sair", "que horas", "quanto é",
    "calcula", "conta uma piada", "conta piada",
)

_POSITIVE = ("bem", "ótimo", "otimo", "excelente", "feliz", "tranquilo",
             "tranquila", "ótima", "otima", "maravilha", "perfeito",
             "animado", "animada", "descansado", "descansada")
_NEGATIVE = ("cansado", "cansada", "mal", "triste", "difícil", "dificil",
             "estressado", "estressada", "corrido", "corrida", "puxado",
             "puxada", "ruim", "péssimo", "pessimo", "preocupado",
             "preocupada", "sozinho", "sozinha", "saudade")


@dataclass
class Question:
    text: str
    context: str


def period_for_hour(hour: int) -> str:
    """Período do dia para a saudação: manha, tarde ou noite."""
    if 5 <= hour < 12:
        return "manha"
    if 12 <= hour < 18:
        return "tarde"
    return "noite"


def greeting_for_hour(hour: int) -> str:
    return {
        "manha": "Bom dia, senhor.",
        "tarde": "Boa tarde, senhor.",
        "noite": "Boa noite, senhor.",
    }[period_for_hour(hour)]


def is_command_like(text: str) -> bool:
    """True se o texto parece um comando, e não resposta à pergunta."""
    clean = text.strip().lower()
    return any(clean.startswith(prefix) for prefix in _COMMAND_PREFIXES)


def pick_question(contexts, recent=(), rng=None) -> Question:
    """Escolhe uma pergunta dos contextos, evitando as recentes.

    Se todas as opções estiverem na lista de recentes, repete a
    menos recente possível (a primeira fora da lista, ou qualquer
    uma) — nunca trava por falta de opção.
    """
    rng = rng or random
    options = [
        Question(text=text, context=context)
        for context in contexts
        for text in QUESTION_BANK.get(context, [])
    ]
    if not options:
        options = [Question(text=text, context="geral")
                   for text in QUESTION_BANK["geral"]]
    fresh = [q for q in options if q.text not in recent]
    return rng.choice(fresh or options)


def _comment_fallback(answer: str, rng=None) -> str:
    """Comentário curto e natural quando não há IA local."""
    rng = rng or random
    clean = answer.lower()
    if any(word in clean for word in _NEGATIVE):
        return rng.choice([
            "Entendo, senhor. Dias assim pesam; estou por aqui para o que precisar.",
            "Sinto muito ouvir isso, senhor. Se eu puder aliviar alguma tarefa, é só pedir.",
            "Compreendo, senhor. Um passo de cada vez — e conte comigo.",
        ])
    if any(word in clean for word in _POSITIVE):
        return rng.choice([
            "Que bom ouvir isso, senhor. Fico satisfeito.",
            "Excelente, senhor. Que o resto do dia siga nesse ritmo.",
            "Ótimo, senhor. É bom vê-lo bem.",
        ])
    return rng.choice([
        "Entendido, senhor. Obrigado por me contar.",
        "Anotado, senhor. Agradeço a confiança.",
        "Compreendo, senhor. Guardei aqui comigo.",
    ])


class QuestionEngine:
    """Controla quando o Jarvis pergunta e trata as respostas.

    ``memory`` é a memória SQLite existente (pode ser None em testes
    simples). ``clock`` e ``rng`` são injetáveis para testes.
    """

    def __init__(
        self,
        memory=None,
        enabled: bool = True,
        idle_minutes: float = 30,
        followup_probability: float = 0.25,
        rng=None,
        clock=None,
        comment_fn=None,
    ):
        self.memory = memory
        self.enabled = enabled
        self.idle_minutes = idle_minutes
        self.followup_probability = min(1.0, max(0.0, followup_probability))
        self.rng = rng or random
        self.clock = clock or datetime.now
        # comment_fn(pergunta, resposta) -> str | None (ex.: Ollama).
        self.comment_fn = comment_fn
        self._pending: Question | None = None
        self._pending_since: datetime | None = None
        self._last_interaction: datetime = self.clock()

    # ------------------------------------------------------------ contexto
    def _contexts_for(self, now: datetime) -> list[str]:
        contexts = [period_for_hour(now.hour), "geral"]
        if now.weekday() >= 5:  # sábado/domingo
            contexts.append("fim_de_semana")
        else:
            contexts.append("trabalho")
        contexts.append("projetos")
        return contexts

    def _recent(self) -> list[str]:
        if self.memory is None:
            return []
        raw = self.memory.get_fact(_RECENT_KEY)
        if not raw:
            return []
        try:
            data = json.loads(raw)
            return [str(item) for item in data][-RECENT_LIMIT:]
        except (ValueError, TypeError):
            return []

    def _remember_recent(self, text: str) -> None:
        if self.memory is None:
            return
        recent = (self._recent() + [text])[-RECENT_LIMIT:]
        self.memory.remember_fact(json.dumps(recent, ensure_ascii=False),
                                  key=_RECENT_KEY)

    # -------------------------------------------------------------- estado
    def note_interaction(self, now: datetime | None = None) -> None:
        self._last_interaction = now or self.clock()

    def awaiting_answer(self, now: datetime | None = None) -> bool:
        """True se há pergunta pendente dentro da janela de resposta."""
        if self._pending is None or self._pending_since is None:
            return False
        now = now or self.clock()
        if now - self._pending_since > ANSWER_WINDOW:
            self._pending = None
            self._pending_since = None
            return False
        return True

    def confirm_asked(self, question: Question,
                      now: datetime | None = None) -> None:
        """Registra que a pergunta foi falada e aguarda a resposta.

        Chamado DEPOIS de falar, para o microfone não capturar a
        própria voz do Jarvis como se fosse a resposta.
        """
        now = now or self.clock()
        self._pending = question
        self._pending_since = now
        self._last_interaction = now
        self._remember_recent(question.text)
        if self.memory is not None:
            self.memory.log_interaction("[pergunta do Jarvis]", question.text)

    # ------------------------------------------------------------ perguntas
    def greeting_question(self, now: datetime | None = None) -> Question | None:
        """Pergunta de abertura, conforme o período do dia."""
        if not self.enabled:
            return None
        now = now or self.clock()
        return pick_question([period_for_hour(now.hour)],
                             recent=self._recent(), rng=self.rng)

    def greeting_text(self, now: datetime | None = None) -> tuple[str, Question | None]:
        """Texto de abertura completo + pergunta (para confirm_asked)."""
        now = now or self.clock()
        question = self.greeting_question(now)
        base = greeting_for_hour(now.hour)
        if question is None:
            return f"{base} Assistente local iniciado e às suas ordens.", None
        return f"{base} Assistente local iniciado. {question.text}", question

    def maybe_followup(self, now: datetime | None = None) -> Question | None:
        """Pergunta de continuação ocasional após uma resposta."""
        if not self.enabled or self.awaiting_answer(now):
            return None
        if self.rng.random() >= self.followup_probability:
            return None
        now = now or self.clock()
        return pick_question(self._contexts_for(now),
                             recent=self._recent(), rng=self.rng)

    def idle_question(self, now: datetime | None = None) -> Question | None:
        """Pergunta espontânea após ociosidade; None se ainda não é hora."""
        if not self.enabled or self.idle_minutes <= 0:
            return None
        now = now or self.clock()
        if self.awaiting_answer(now):
            return None
        idle_for = now - self._last_interaction
        if idle_for < timedelta(minutes=self.idle_minutes):
            return None
        return pick_question(self._contexts_for(now),
                             recent=self._recent(), rng=self.rng)

    # ------------------------------------------------------------- resposta
    def answer_pending(self, text: str,
                       now: datetime | None = None) -> str | None:
        """Trata ``text`` como resposta à pergunta pendente.

        Devolve o comentário do Jarvis, ou None se não há pergunta
        pendente ou se o texto é um comando (o comando vence e a
        pergunta é descartada).
        """
        now = now or self.clock()
        if not self.awaiting_answer(now):
            return None
        question = self._pending
        self._pending = None
        self._pending_since = None
        self.note_interaction(now)
        if is_command_like(text):
            return None

        answer = text.strip()
        if self.memory is not None and answer:
            # Humor/estado do dia guardado por data; a resposta crua
            # também fica no histórico de interações.
            self.memory.remember_fact(
                answer, key=f"humor_{now:%Y-%m-%d}")
            self.memory.log_interaction(
                f"[resposta à pergunta: {question.text}]", answer)

        comment = None
        if self.comment_fn is not None:
            try:
                comment = self.comment_fn(question.text, answer)
            except Exception:
                comment = None
        return comment or _comment_fallback(answer, rng=self.rng)
