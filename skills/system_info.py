import socket
import psutil


def get_system_status() -> str:
    cpu = psutil.cpu_percent(interval=0.5)
    ram = psutil.virtual_memory().percent
    disk = psutil.disk_usage("/").percent
    return f"Às suas ordens, senhor. Uso de CPU em {cpu:.0f} por cento, memória em {ram:.0f} por cento e disco em {disk:.0f} por cento."


def get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
        return f"Seu endereço IP local é {ip}, senhor."
    except OSError:
        return "Perdão, senhor. Não foi possível obter o endereço IP local."
