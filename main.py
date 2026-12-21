from core.config import load_settings, load_commands
from core.listener import listen_command
from core.memory import JarvisMemory
from core.router import route_command
from core.speaker import Speaker


def main():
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
        if cleaned in {"parar escuta", "encerrar", "sair"}:
            speaker.say("Como desejar, senhor. Encerrando a escuta. Até logo.")
            break

        response = route_command(
            cleaned,
            commands,
            memory=memory,
            projects_dir=settings.projects_dir,
            m365_tenant=settings.m365_tenant,
            m365_sharepoint_url=settings.m365_sharepoint_url,
        )
        print(f"[JARVIS] {response}")
        speaker.say(response)


if __name__ == "__main__":
    main()
