import platform
import subprocess


def run_allowed_script(name: str, mapping: dict) -> str:
    os_key = "windows" if platform.system().lower().startswith("win") else "linux"
    cmd = mapping.get(os_key)
    if not cmd:
        return f"O script {name} não está configurado para este sistema."

    try:
        subprocess.run(cmd, check=True)
        return f"Script {name} executado com sucesso."
    except (OSError, subprocess.CalledProcessError) as exc:
        return f"Falha ao executar {name}: {exc}"
