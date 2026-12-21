import platform
import subprocess


def open_app(name: str, mapping: dict) -> str:
    os_key = "windows" if platform.system().lower().startswith("win") else "linux"
    cmd = mapping.get(os_key)
    if not cmd:
        return f"Perdão, senhor. A aplicação {name} não está configurada para este sistema."

    try:
        subprocess.Popen(cmd)
        return f"Pois não, senhor. Abrindo {name}."
    except OSError as exc:
        return f"Perdão, senhor. Erro ao abrir {name}: {exc}"
