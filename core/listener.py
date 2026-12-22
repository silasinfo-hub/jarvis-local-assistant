import speech_recognition as sr


def listen_command(language: str = "pt-BR", debug: bool = False) -> str | None:
    recognizer = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            if debug:
                print("[INFO] Ouvindo...")
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=7)
        text = recognizer.recognize_google(audio, language=language)
        if debug:
            print(f"[VOCÊ] {text}")
        return text
    except (sr.WaitTimeoutError, sr.UnknownValueError):
        return None
    except OSError:
        # Microfone ocupado/instável: espera e tenta de novo no loop,
        # sem derrubar o assistente.
        return None
    except sr.RequestError as exc:
        if debug:
            print(f"[WARN] Falha no serviço de transcrição: {exc}")
        return None
