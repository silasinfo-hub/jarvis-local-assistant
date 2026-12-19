from core.config import load_settings, load_commands
from core.listener import listen_command
from core.router import route_command
from core.speaker import Speaker


def main():
    settings = load_settings()
    commands = load_commands(settings.commands_file)
    speaker = Speaker(rate=settings.tts_rate)

    speaker.say("Assistente local iniciado. Estou pronto.")
    print(f"[INFO] Wake word: '{settings.wake_word}' | Idioma: {settings.language}")

    while True:
        text = listen_command(language=settings.language, debug=settings.debug)
        if not text:
            continue

        lowered = text.lower().strip()
        if settings.wake_word and settings.wake_word not in lowered:
            continue

        cleaned = lowered.replace(settings.wake_word, "").strip()
        if cleaned in {"parar escuta", "encerrar", "sair"}:
            speaker.say("Encerrando escuta. Até mais.")
            break

        response = route_command(cleaned, commands)
        print(f"[JARVIS] {response}")
        speaker.say(response)


if __name__ == "__main__":
    main()
