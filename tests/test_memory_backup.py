import sqlite3
from datetime import datetime

import pytest

from core.memory import JarvisMemory
from core.router import route_command

COMMANDS = {"apps": {}, "scripts": {}}


def _memory_with_facts(tmp_path):
    memory = JarvisMemory(str(tmp_path / "data" / "jarvis_memory.db"))
    memory.remember_fact("Silas", key="nome")
    memory.remember_fact("eu torço pro Fluminense")
    return memory


def test_backup_creates_dated_intact_copy(tmp_path):
    with _memory_with_facts(tmp_path) as memory:
        saved = memory.backup(
            tmp_path / "backups", now=datetime(2026, 12, 21, 7, 16)
        )
        assert saved.name == "jarvis_memory_2026-12-21_0716.db"
        assert saved.is_file()
        # O backup abre como SQLite íntegro e contém os fatos.
        conn = sqlite3.connect(saved)
        try:
            assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            values = [row[0] for row in conn.execute("SELECT value FROM facts ORDER BY id")]
        finally:
            conn.close()
        assert values == ["Silas", "eu torço pro Fluminense"]


def test_backup_never_overwrites_same_minute(tmp_path):
    with _memory_with_facts(tmp_path) as memory:
        now = datetime(2026, 12, 21, 7, 16)
        first = memory.backup(tmp_path / "backups", now=now)
        second = memory.backup(tmp_path / "backups", now=now)
        assert first != second
        assert first.is_file() and second.is_file()
        assert memory.latest_backup(tmp_path / "backups") == second


def test_default_backup_dir_is_project_backups(tmp_path):
    with _memory_with_facts(tmp_path) as memory:
        assert memory.default_backup_dir() == tmp_path / "backups"


def test_backup_command_routes_and_confirms(tmp_path):
    with _memory_with_facts(tmp_path) as memory:
        response = route_command(
            "faz backup da sua memória",
            COMMANDS,
            memory=memory,
            backup_dir=str(tmp_path / "backups"),
            pending={},
        )
        assert "Backup da minha memória salvo em backups/jarvis_memory_" in response
        assert list((tmp_path / "backups").glob("jarvis_memory_*.db"))

        response = route_command(
            "salva sua memória",
            COMMANDS,
            memory=memory,
            backup_dir=str(tmp_path / "backups"),
            pending={},
        )
        assert "Backup da minha memória salvo" in response
        assert len(list((tmp_path / "backups").glob("jarvis_memory_*.db"))) == 2


def test_restore_waits_for_confirmation_and_keeps_safety_backup(tmp_path):
    backups = tmp_path / "backups"
    with _memory_with_facts(tmp_path) as memory:
        memory.backup(backups, now=datetime(2026, 12, 21, 7, 16))
        memory.remember_fact("fato novo depois do backup")
        pending = {}

        response = route_command(
            "restaura sua memória",
            COMMANDS,
            memory=memory,
            backup_dir=str(backups),
            pending=pending,
        )
        assert "confirma" in response
        # Sem confirmar, nada muda — e outro comando fica bloqueado.
        assert "fato novo depois do backup" in memory.summary_for_user()
        blocked = route_command(
            "qual é meu nome",
            COMMANDS,
            memory=memory,
            backup_dir=str(backups),
            pending=pending,
        )
        assert "aguardando sua decisão" in blocked

        response = route_command(
            "confirma",
            COMMANDS,
            memory=memory,
            backup_dir=str(backups),
            pending=pending,
        )
        assert "Memória restaurada de jarvis_memory_2026-12-21_0716.db" in response
        assert memory.get_fact("nome") == "Silas"
        assert "fato novo depois do backup" not in memory.summary_for_user()
        # O estado anterior foi guardado antes de restaurar.
        assert len(list(backups.glob("jarvis_memory_*.db"))) == 2


def test_restore_cancel_keeps_current_memory(tmp_path):
    backups = tmp_path / "backups"
    with _memory_with_facts(tmp_path) as memory:
        memory.backup(backups, now=datetime(2026, 12, 21, 7, 16))
        memory.remember_fact("fato novo depois do backup")
        pending = {}
        route_command(
            "restaura o backup",
            COMMANDS,
            memory=memory,
            backup_dir=str(backups),
            pending=pending,
        )
        response = route_command(
            "cancela",
            COMMANDS,
            memory=memory,
            backup_dir=str(backups),
            pending=pending,
        )
        assert "Restauração cancelada" in response
        assert "fato novo depois do backup" in memory.summary_for_user()
        assert pending == {}


def test_restore_without_backup_warns(tmp_path):
    with _memory_with_facts(tmp_path) as memory:
        response = route_command(
            "restaura sua memória",
            COMMANDS,
            memory=memory,
            backup_dir=str(tmp_path / "backups"),
            pending={},
        )
        assert "não encontrei nenhum backup" in response


def test_restore_rejects_invalid_file(tmp_path):
    with _memory_with_facts(tmp_path) as memory:
        bogus = tmp_path / "bogus.db"
        bogus.write_text("isto não é um banco SQLite", encoding="utf-8")
        with pytest.raises(ValueError):
            memory.restore_from(bogus)
        assert memory.get_fact("nome") == "Silas"
