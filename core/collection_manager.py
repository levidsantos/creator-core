"""Coleções reutilizáveis de produtos."""
import sqlite3

from core.database import connect


def _name(name: str) -> str:
    if not name.strip():
        raise ValueError("Informe o nome da coleção.")
    return name.strip()


def create_collection(name: str) -> int:
    try:
        with connect() as conn:
            return conn.execute("INSERT INTO collections (name) VALUES (?)", (_name(name),)).lastrowid
    except sqlite3.IntegrityError:
        raise ValueError("Já existe uma coleção com esse nome.") from None


def rename_collection(collection_id: int, name: str) -> None:
    try:
        with connect() as conn:
            conn.execute("UPDATE collections SET name = ? WHERE id = ?", (_name(name), collection_id))
    except sqlite3.IntegrityError:
        raise ValueError("Já existe uma coleção com esse nome.") from None


def delete_collection(collection_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM collections WHERE id = ?", (collection_id,))


def list_collections() -> list[dict]:
    with connect() as conn:
        rows = conn.execute("SELECT id, name FROM collections ORDER BY name").fetchall()
    return [dict(r) for r in rows]


def get_items(collection_id: int) -> list[int]:
    with connect() as conn:
        rows = conn.execute("SELECT product_id FROM collection_products WHERE collection_id = ? "
                            "ORDER BY position", (collection_id,)).fetchall()
    return [r["product_id"] for r in rows]


def set_items(collection_id: int, product_ids: list[int]) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM collection_products WHERE collection_id = ?", (collection_id,))
        conn.executemany("INSERT INTO collection_products VALUES (?, ?, ?)",
                         [(collection_id, pid, pos) for pos, pid in enumerate(dict.fromkeys(product_ids))])
