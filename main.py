import logging

from core.config import load_settings, load_commands
from core.listener import listen_command
from core.memory import JarvisMemory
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

    # Tela intuitiva (segundo monitor): roda em thread própria e recebe
    # eventos por fila, sem travar o reconhecimento de voz. Fechar a
    # janela fecha só a tela; o assistente continua ouvindo.
    ui_events = start_ui(geometry=settings.ui_position) if settings.ui_enabled else None

    def ui(kind, payload):
        if ui_events is not None:
            ui_events.put((kind, payload))

    ui("status", "ouvindo")
    speaker.say("Pois não, senhor. Assistente local iniciado e às suas ordens.")
    print(f"[INFO] Wake word: '{settings.wake_word}' | Idioma: {settings.language}")

    while True:
        text = listen_command(language=settings.language, debug=settings.debug)
        if not text:
            continue

        lowered = text.lower().strip()
        if settings.wake_word and settings.wake_word not in lowered:
            continue

        cleaned = lowered.replace(settings.wake_word, "").strip()
        ui("heard", cleaned)
        if cleaned in {"parar escuta", "encerrar", "sair"}:
            ui("responded", "Como desejar, senhor. Encerrando a escuta. Até logo.")
            ui("status", "encerrado")
            speaker.say("Como desejar, senhor. Encerrando a escuta. Até logo.")
            break

        response = route_command(
            cleaned,
            commands,
            memory=memory,
            projects_dir=settings.projects_dir,
            m365_tenant=settings.m365_tenant,
            m365_sharepoint_url=settings.m365_sharepoint_url,
            backup_dir=settings.memory_backup_dir,
        )
        print(f"[JARVIS] {response}")
        ui("responded", response)
        speaker.say(response)
        ui("status", "ouvindo")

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
