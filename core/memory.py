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
        # check_same_thread=False: comandos digitados rodam em outra
        # thread; o acesso é serializado pelo lock do main.
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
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
        # Chaves começando com "_" são estado interno (ex.: perguntas
        # recentes), não fatos sobre o usuário.
        facts = [f for f in self.all_facts()
                 if not (f["key"] or "").startswith("_")]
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

    # ------------------------------------------------------- backup/restauro
    def default_backup_dir(self) -> Path:
        """Pasta padrão dos backups: ``backups/`` na raiz do projeto.

        Como o banco padrão fica em ``data/jarvis_memory.db``, a pasta
        de backups é a irmã de ``data/``. Para um caminho personalizado
        fora de ``data/``, usa ``backups/`` ao lado do banco.
        """
        if self.db_path == ":memory:":
            return Path("backups")
        parent = Path(self.db_path).expanduser().parent
        if parent.name == "data":
            return parent.parent / "backups"
        return parent / "backups"

    def backup(
        self,
        backup_dir: str | Path | None = None,
        now: datetime | None = None,
    ) -> Path:
        """Salva uma cópia íntegra e datada da memória e devolve o caminho.

        Usa a API de backup do SQLite, então é seguro mesmo com o
        Jarvis rodando e a conexão aberta: o arquivo gerado é um banco
        completo e consistente, pronto para copiar para outro desktop.
        Nunca sobrescreve um backup existente no mesmo minuto.
        """
        folder = Path(backup_dir) if backup_dir else self.default_backup_dir()
        folder.mkdir(parents=True, exist_ok=True)
        stamp = (now or datetime.now()).strftime("%Y-%m-%d_%H%M")
        destination = folder / f"jarvis_memory_{stamp}.db"
        counter = 2
        while destination.exists():
            destination = folder / f"jarvis_memory_{stamp}_{counter}.db"
            counter += 1
        dest_conn = sqlite3.connect(destination)
        try:
            self._conn.backup(dest_conn)
        finally:
            dest_conn.close()
        return destination

    def latest_backup(self, backup_dir: str | Path | None = None) -> Path | None:
        """Backup mais recente da pasta (pelo nome datado), se houver."""
        folder = Path(backup_dir) if backup_dir else self.default_backup_dir()
        if not folder.is_dir():
            return None
        candidates = sorted(folder.glob("jarvis_memory_*.db"))
        return candidates[-1] if candidates else None

    def restore_from(self, source: str | Path) -> None:
        """Substitui a memória atual pelo conteúdo de um backup.

        Valida antes que o arquivo é um banco SQLite íntegro com as
        tabelas da memória; arquivo inválido levanta ``ValueError`` sem
        tocar na memória atual. Quem chama deve fazer um backup do
        estado atual antes (o roteador faz isso na confirmação).
        """
        source_path = Path(source)
        if not source_path.is_file():
            raise ValueError(f"backup não encontrado: {source_path}")
        source_conn = sqlite3.connect(source_path)
        try:
            integrity = source_conn.execute("PRAGMA integrity_check").fetchone()
            tables = {
                row[0]
                for row in source_conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                )
            }
            if not integrity or integrity[0] != "ok" or not {"facts", "interactions"} <= tables:
                raise ValueError(f"arquivo não é um backup válido da memória: {source_path}")
            source_conn.backup(self._conn)
        except sqlite3.DatabaseError as exc:
            raise ValueError(
                f"arquivo não é um backup válido da memória: {source_path}"
            ) from exc
        finally:
            source_conn.close()
        self._create_tables()

    # ------------------------------------------------------------------ ciclo
    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "JarvisMemory":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
