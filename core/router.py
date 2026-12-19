from skills.system_info import get_system_status, get_local_ip
from skills.app_launcher import open_app
from skills.script_runner import run_allowed_script


def route_command(text: str, commands: dict) -> str:
    if not text:
        return "Não entendi o comando."

    if "status" in text or "sistema" in text:
        return get_system_status()

    if "ip" in text:
        return get_local_ip()

    if "abrir" in text or "abra" in text:
        for app_name in commands.get("apps", {}):
            if app_name in text:
                return open_app(app_name, commands["apps"][app_name])
        return "Aplicação não encontrada na lista permitida."

    if "rodar" in text or "executar" in text:
        for script_name in commands.get("scripts", {}):
            if script_name in text:
                return run_allowed_script(script_name, commands["scripts"][script_name])
        return "Script não encontrado na lista permitida."

    return f"Comando não reconhecido: {text}"
