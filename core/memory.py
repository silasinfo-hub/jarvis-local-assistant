"""Memória persistente do Jarvis, usando apenas a biblioteca padrão.

Os dados ficam num arquivo SQLite local (por padrão
``data/jarvis_memory.db``), então o assistente continua 100% local:
nada do que ele aprende sai da máquina.

Dois tipos de registro:

- **Fatos** ensinados pelo usuário, com chave (ex.: ``nome``) ou
  livres (ex.: "lembra que eu torço pro Fluminense").
- **Interações** (comando + resposta), para o Jarvis ter histórico
  das conversas anteriores.
"""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_MEMORY_DB = "data/jarvis_memory.db"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class JarvisMemory:
    """Memória local em SQLite: fatos aprendidos e histórico de interações."""

    def __init__(self, db_path: str = DEFAULT_MEMORY_DB):
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path)
        self._conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT UNIQUE,
                    value TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS interactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    command TEXT NOT NULL,
                    response TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

    # ------------------------------------------------------------------ fatos
    def remember_fact(self, value: str, key: str | None = None) -> None:
        """Guarda um fato. Com ``key``, substitui o valor anterior da chave."""
        value = value.strip()
        if not value:
            return
        now = _now()
        with self._conn:
            if key:
                self._conn.execute(
                    """
                    INSERT INTO facts (key, value, created_at, updated_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET
                        value = excluded.value,
                        updated_at = excluded.updated_at
                    """,
                    (key, value, now, now),
                )
            else:
                # Evita duplicar o mesmo fato livre ensinado duas vezes.
                exists = self._conn.execute(
                    "SELECT 1 FROM facts WHERE key IS NULL AND value = ?",
                    (value,),
                ).fetchone()
                if not exists:
                    self._conn.execute(
                        "INSERT INTO facts (key, value, created_at, updated_at)"
                        " VALUES (NULL, ?, ?, ?)",
                        (value, now, now),
                    )

    def get_fact(self, key: str) -> str | None:
        row = self._conn.execute(
            "SELECT value FROM facts WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row else None

    def all_facts(self) -> list[dict]:
        rows = self._conn.execute(
            "SELECT key, value FROM facts ORDER BY id"
        ).fetchall()
        return [{"key": row["key"], "value": row["value"]} for row in rows]

    def forget_fact(self, key: str) -> bool:
        with self._conn:
            cursor = self._conn.execute(
                "DELETE FROM facts WHERE key = ?", (key,)
            )
        return cursor.rowcount > 0

    def forget_everything(self) -> None:
        with self._conn:
            self._conn.execute("DELETE FROM facts")
            self._conn.execute("DELETE FROM interactions")

    def summary_for_user(self) -> str:
        """Resumo falável do que o Jarvis aprendeu sobre o usuário."""
        facts = self.all_facts()
        if not facts:
            return (
                "Ainda não aprendi nada sobre o senhor. "
                "O senhor pode me ensinar falando, por exemplo: "
                "lembra que eu gosto de café."
            )
        parts = []
        for fact in facts:
            if fact["key"] == "nome":
                parts.append(f"seu nome é {fact['value']}")
            elif fact["key"]:
                parts.append(f"{fact['key']}: {fact['value']}")
            else:
                parts.append(fact["value"])
        return "Às suas ordens, senhor. O que eu lembro do senhor: " + "; ".join(parts) + "."

    # ------------------------------------------------------------- interações
    def log_interaction(self, command: str, response: str) -> None:
        if not command.strip():
            return
        with self._conn:
            self._conn.execute(
                "INSERT INTO interactions (command, response, created_at)"
                " VALUES (?, ?, ?)",
                (command.strip(), response.strip(), _now()),
            )

    def recent_interactions(self, limit: int = 10) -> list[dict]:
        rows = self._conn.execute(
            "SELECT command, response, created_at FROM interactions"
            " ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(row) for row in reversed(rows)]

    # ------------------------------------------------------------------ ciclo
    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "JarvisMemory":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
