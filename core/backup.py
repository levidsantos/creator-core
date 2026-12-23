"""Cópias de segurança do banco de dados (fotos e áudios não entram)."""
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from core import config, database

KEEP_AUTO = 10


def folder() -> Path:
    return config.DATA_DIR / "backups"


def _copy(source: Path, target: Path) -> None:
    # A API de backup do SQLite gera uma cópia íntegra mesmo com o banco em uso.
    with closing(sqlite3.connect(source)) as origin, closing(sqlite3.connect(target)) as destination:
        origin.backup(destination)


def create(kind: str = "manual") -> Path:
    if not config.DB_PATH.exists():
        raise ValueError("Ainda não há banco para copiar.")
    folder().mkdir(parents=True, exist_ok=True)
    path = folder() / f"{kind}-{datetime.now():%Y%m%d-%H%M%S-%f}.db"
    partial = path.with_suffix(".parcial")
    _copy(config.DB_PATH, partial)
    partial.replace(path)
    return path


def auto_backup() -> Path | None:
    """Uma cópia por dia, mantendo só as mais recentes."""
    if not config.DB_PATH.exists():
        return None
    if list(folder().glob(f"auto-{datetime.now():%Y%m%d}-*.db")):
        return None
    path = create("auto")
    for old in sorted(folder().glob("auto-*.db"))[:-KEEP_AUTO]:
        old.unlink()
    return path


def list_backups() -> list[Path]:
    return sorted(folder().glob("*.db"), key=lambda p: (p.stat().st_mtime, p.name), reverse=True)


def check(path: Path) -> None:
    """Recusa arquivo corrompido, de outro programa ou de uma versão mais nova."""
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
            ok = conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    except sqlite3.Error as error:
        raise ValueError(f"Não é um backup válido: {error}") from error
    if not ok or not {"products", "projects", "videos"} <= tables:
        raise ValueError("Não é um backup válido deste app.")
    if version > len(database.MIGRATIONS):
        raise ValueError("Este backup é de uma versão mais nova do app. Atualize antes de restaurar.")


def restore(path: Path) -> Path:
    """Guarda o estado atual e só então substitui o banco. Devolve essa cópia de segurança."""
    check(path)
    safety = create("antes-restaurar")
    _copy(path, config.DB_PATH)
    database.init_db()
    return safety
