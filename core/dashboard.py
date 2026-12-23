"""Consultas do dashboard."""
from pathlib import Path

from core.database import connect


def get_counts(db_path: Path | None = None) -> dict:
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT
              (SELECT COUNT(*) FROM products) AS products,
              (SELECT COUNT(*) FROM videos) AS videos,
              (SELECT COUNT(*) FROM videos WHERE status = 'aguardando_revisao'
                 AND rejected = 0 AND archived = 0) AS review,
              (SELECT COUNT(*) FROM videos WHERE status = 'pronto'
                 AND rejected = 0 AND archived = 0) AS ready,
              (SELECT COUNT(*) FROM projects WHERE status <> 'publicado') AS projects
            """
        ).fetchone()
    return dict(row)


def get_history(limit: int = 10, db_path: Path | None = None) -> list[dict]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT p.title, CASE WHEN v.rejected THEN 'recusado' ELSE v.status END AS status, v.created_at
            FROM videos v JOIN projects p ON p.id = v.project_id
            WHERE v.archived = 0
            ORDER BY v.created_at DESC, v.id DESC LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_metrics(db_path: Path | None = None) -> dict:
    fields = ("views", "likes", "comments", "shares", "clicks", "sales", "commission_cents")
    columns = ", ".join(f"COALESCE(SUM({f}), 0) AS {f}" for f in fields)
    with connect(db_path) as conn:
        return dict(conn.execute(f"SELECT {columns} FROM metrics").fetchone())
