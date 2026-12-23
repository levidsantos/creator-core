"""Conexão com o SQLite e criação das tabelas."""
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from core import config

# Cada item é uma versão do banco. Para mudar o banco no futuro,
# acrescente um novo item no fim da lista; nunca edite os anteriores.
MIGRATIONS = [
    """
    CREATE TABLE products (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        category TEXT NOT NULL DEFAULT '',
        subcategory TEXT NOT NULL DEFAULT '',
        description TEXT NOT NULL DEFAULT '',
        features TEXT NOT NULL DEFAULT '',
        price_cents INTEGER,
        affiliate_link TEXT NOT NULL DEFAULT '',
        tags TEXT NOT NULL DEFAULT '',
        notes TEXT NOT NULL DEFAULT '',
        active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );
    CREATE TABLE projects (
        id INTEGER PRIMARY KEY,
        title TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'rascunho'
            CHECK (status IN ('rascunho', 'em_producao', 'aguardando_revisao',
                              'aprovado', 'pronto', 'publicado')),
        created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );
    CREATE TABLE videos (
        id INTEGER PRIMARY KEY,
        project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        file_path TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'aguardando_revisao'
            CHECK (status IN ('aguardando_revisao', 'aprovado', 'pronto', 'publicado')),
        created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    );
    CREATE TABLE metrics (
        video_id INTEGER PRIMARY KEY REFERENCES videos(id) ON DELETE CASCADE,
        views INTEGER NOT NULL DEFAULT 0,
        likes INTEGER NOT NULL DEFAULT 0,
        comments INTEGER NOT NULL DEFAULT 0,
        shares INTEGER NOT NULL DEFAULT 0,
        clicks INTEGER NOT NULL DEFAULT 0,
        sales INTEGER NOT NULL DEFAULT 0,
        commission_cents INTEGER NOT NULL DEFAULT 0
    );
    """,
    """
    CREATE TABLE product_images (
        id INTEGER PRIMARY KEY,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
        file_name TEXT NOT NULL
    );
    CREATE TABLE collections (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE COLLATE NOCASE
    );
    CREATE TABLE collection_products (
        collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
        position INTEGER NOT NULL,
        PRIMARY KEY (collection_id, product_id)
    );
    """,
    """
    ALTER TABLE projects ADD COLUMN theme TEXT NOT NULL DEFAULT '';
    ALTER TABLE projects ADD COLUMN format TEXT NOT NULL DEFAULT 'lista';
    ALTER TABLE projects ADD COLUMN script TEXT NOT NULL DEFAULT '';
    CREATE TABLE project_products (
        project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
        position INTEGER NOT NULL,
        PRIMARY KEY (project_id, product_id)
    );
    """,
    """
    ALTER TABLE videos ADD COLUMN style TEXT NOT NULL DEFAULT '';
    ALTER TABLE videos ADD COLUMN products TEXT NOT NULL DEFAULT '';
    ALTER TABLE videos ADD COLUMN rejected INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE videos ADD COLUMN archived INTEGER NOT NULL DEFAULT 0;
    """,
    """
    CREATE TABLE video_templates (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE COLLATE NOCASE,
        settings TEXT NOT NULL
    );
    """,
    """
    ALTER TABLE videos ADD COLUMN planned_date TEXT NOT NULL DEFAULT '';
    ALTER TABLE videos ADD COLUMN notes TEXT NOT NULL DEFAULT '';
    ALTER TABLE videos ADD COLUMN publication_link TEXT NOT NULL DEFAULT '';
    ALTER TABLE videos ADD COLUMN published_at TEXT NOT NULL DEFAULT '';
    """,
]


@contextmanager
def connect(db_path: Path | None = None):
    """Abre o banco, salva se der certo, desfaz se der erro e sempre fecha."""
    conn = sqlite3.connect(db_path or config.DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_db(db_path: Path | None = None) -> None:
    """Cria o banco ou aplica as migrações que faltam, sem apagar dados."""
    db_path = db_path or config.DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with connect(db_path) as conn:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
            conn.executescript(f"BEGIN; {script} PRAGMA user_version = {number}; COMMIT;")
