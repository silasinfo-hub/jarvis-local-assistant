"""Suporte de execução do Jarvis (log e modo silencioso).

Separado do ``main.py`` para poder ser testado sem as dependências de
áudio (microfone/TTS).
"""

import logging
import sys
from pathlib import Path

from core.config import PROJECT_ROOT


def setup_logging(project_root: Path = PROJECT_ROOT) -> Path:
    """Prepara o log em ``logs/jarvis.log`` dentro da pasta do projeto.

    Na inicialização automática do Windows o Jarvis roda com
    ``pythonw.exe`` (sem janela de terminal): nesse caso ``sys.stdout``
    e ``sys.stderr`` podem ser ``None`` e um ``print`` quebraria o
    programa. Aqui eles são redirecionados para o arquivo de log, então
    tudo o que seria impresso fica registrado para consulta depois.
    """
    log_dir = project_root / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "jarvis.log"

    logging.basicConfig(
        filename=log_file,
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
    )

    if sys.stdout is None or sys.stderr is None:
        stream = open(log_file, "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = stream
        if sys.stderr is None:
            sys.stderr = stream

    return log_file
