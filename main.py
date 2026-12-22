import logging
import queue
import threading

from core.brain import comment_on_answer, think
from core.config import load_settings, load_commands
from core.listener import listen_command
from core.memory import JarvisMemory
from core.mind import Mind
from core.questions import QuestionEngine
from core.router import route_command
from core.runtime import setup_logging
from core.ui import start_ui
from core.speaker import Speaker

logger = logging.getLogger("jarvis")


def main():
    log_file = setup_logging()
    logger.info("Jarvis iniciando (log em %s)", log_file)
    settings = load_settings()
    commands = load_commands(settings.commands_file)
    memory = JarvisMemory(settings.memory_db)
    speaker = Speaker(
        rate=settings.tts_rate,
        style=settings.voice_style,
        pitch=settings.voice_pitch,
        voice_name=settings.voice_name,
        language=settings.language,
    )

    typed_commands: queue.Queue = queue.Queue()
    # Tela intuitiva (segundo monitor): roda em thread própria e recebe
    # eventos por fila, sem travar o reconhecimento de voz. Fechar a
    # janela fecha só a tela; o assistente continua ouvindo. O campo
    # de texto da tela envia comandos digitados para esta fila.
    ui_events = (
        start_ui(geometry=settings.ui_position,
                 on_command=typed_commands.put)
        if settings.ui_enabled else None
    )

    def ui(kind, payload):
        if ui_events is not None:
            ui_events.put((kind, payload))

    lock = threading.Lock()
    stopped = threading.Event()
    # Propostas aguardando confirmação (correção, restauração, código
    # gerado): compartilhado com o roteador para a tela saber quando
    # não emendar pergunta de continuação.
    pending: dict = {}

    # Perguntas espontâneas: o Jarvis também puxa conversa (abertura,
    # continuação ocasional e ociosidade), sem interromper comandos.
    questions = QuestionEngine(
        memory=memory,
        enabled=settings.questions_enabled,
        idle_minutes=settings.question_idle_minutes,
        followup_probability=settings.question_followup_probability,
        comment_fn=comment_on_answer,
    )

    # Mente simulada: estado interno, diário e pensamentos
    # espontâneos (simulação de vida interior, não consciência real).
    mind = Mind(
        memory=memory,
        enabled=settings.mind_enabled,
        reflect_minutes=settings.mind_reflect_minutes,
        share_probability=settings.mind_share_probability,
        think_fn=think,
    )

    def push_mind():
        ui("mind", mind.hud_state())

    def speak(text: str) -> None:
        print(f"[JARVIS] {text}")
        ui("status", "respondendo")
        ui("responded", text)
        speaker.say(text)
        ui("status", "ouvindo")

    def handle(cleaned: str) -> bool:
        """Executa um comando (falado ou digitado). False = encerrar."""
        with lock:
            questions.note_interaction()
            ui("heard", cleaned)
            ui("status", "pensando")
            # Resposta a uma pergunta que o próprio Jarvis fez: vira
            # conversa (registrada na memória), não comando. Se for
            # comando, answer_pending devolve None e segue o fluxo.
            if cleaned not in {"parar escuta", "encerrar", "sair"}:
                comment = questions.answer_pending(cleaned)
                if comment is not None:
                    mind.note_answer(cleaned)
                    push_mind()
                    speak(comment)
                    return True
            if cleaned in {"parar escuta", "encerrar", "sair"}:
                ui("responded",
                   "Como desejar, senhor. Encerrando a escuta. Até logo.")
                ui("status", "encerrado")
                speaker.say(
                    "Como desejar, senhor. Encerrando a escuta. Até logo.")
                stopped.set()
                return False
            response = route_command(
                cleaned,
                commands,
                memory=memory,
                projects_dir=settings.projects_dir,
                pending=pending,
                m365_tenant=settings.m365_tenant,
                m365_sharepoint_url=settings.m365_sharepoint_url,
                backup_dir=settings.memory_backup_dir,
                mind=mind,
                code_dir=settings.code_dir,
                coder_enabled=settings.coder_enabled,
                code_run_timeout=settings.code_run_timeout,
                preview_fn=lambda text: ui("code_preview", text),
            )
            push_mind()
            # Ocasionalmente emenda uma pergunta de continuação — mas
            # nunca com proposta aguardando "confirma"/"cancela".
            followup = None if pending else questions.maybe_followup()
            if followup is not None:
                response = f"{response} {followup.text}"
            speak(response)
            if followup is not None:
                questions.confirm_asked(followup)
            return True

    def typed_worker():
        while not stopped.is_set():
            try:
                text = typed_commands.get(timeout=0.5)
            except queue.Empty:
                continue
            cleaned = text.lower().strip()
            if settings.wake_word:
                cleaned = cleaned.replace(settings.wake_word, "").strip()
            if cleaned:
                handle(cleaned)

    threading.Thread(target=typed_worker, name="jarvis-typed",
                     daemon=True).start()

    def idle_worker():
        """Pergunta espontânea após ociosidade, sem interromper nada.

        Só fala se conseguir o lock (ninguém respondendo/falando no
        momento); a escuta de voz continua em paralelo e a resposta
        é aceita sem wake word dentro da janela da pergunta.
        """
        while not stopped.wait(20):
            # Reflexão da mente simulada no mesmo loop, sem duplicar
            # threads: pensa em silêncio e só compartilha às vezes,
            # nunca com pergunta pendente nem interrompendo comandos.
            reflection = mind.maybe_reflect()
            if reflection is not None:
                thought, share = reflection
                push_mind()
                if share and not questions.awaiting_answer():
                    if lock.acquire(blocking=False):
                        try:
                            if not stopped.is_set():
                                speak(thought)
                        finally:
                            lock.release()
                continue
            question = questions.idle_question()
            if question is None:
                continue
            if not lock.acquire(blocking=False):
                continue
            try:
                if stopped.is_set():
                    break
                speak(question.text)
                questions.confirm_asked(question)
            finally:
                lock.release()

    threading.Thread(target=idle_worker, name="jarvis-questions",
                     daemon=True).start()

    ui("status", "ouvindo")
    push_mind()
    greeting, opening_question = questions.greeting_text()
    yesterday = mind.opening_reflection()
    if yesterday:
        greeting = f"{greeting} {yesterday}"
    ui("responded", greeting)
    speaker.say(greeting)
    if opening_question is not None:
        questions.confirm_asked(opening_question)
    print(f"[INFO] Wake word: '{settings.wake_word}' | Idioma: {settings.language}")

    while not stopped.is_set():
        text = listen_command(language=settings.language, debug=settings.debug)
        if not text:
            continue
        lowered = text.lower().strip()
        if settings.wake_word and settings.wake_word not in lowered:
            # Exceção segura: resposta imediata a uma pergunta que o
            # próprio Jarvis acabou de fazer dispensa a wake word.
            if not questions.awaiting_answer():
                continue
            cleaned = lowered
        else:
            cleaned = lowered.replace(settings.wake_word, "").strip()
        if cleaned and not handle(cleaned):
            break

    logger.info("Jarvis encerrado pelo usuário.")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Sem terminal (pythonw), o traceback precisa ir para o log,
        # senão o erro some e ninguém sabe por que o Jarvis não subiu.
        try:
            setup_logging()
        except Exception:
            pass
        logger.exception("Erro fatal ao executar o Jarvis")
        raise
