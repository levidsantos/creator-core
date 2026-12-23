"""Projetos de vídeo: dados, produtos escolhidos (em ordem) e roteiro."""
import json

from core import narration
from core.database import connect

FORMATS = {"lista": "Lista de itens", "destaque": "Produto em destaque", "setup": "Montando um setup"}


def _clean(title: str, theme: str, video_format: str) -> tuple[str, str, str]:
    if not title.strip():
        raise ValueError("Informe o título do vídeo.")
    if video_format not in FORMATS:
        raise ValueError("Formato desconhecido.")
    return title.strip(), theme.strip(), video_format


def create_project(title: str, theme: str = "", video_format: str = "lista",
                   product_ids: list[int] | None = None) -> int:
    values = _clean(title, theme, video_format)
    with connect() as conn:
        project_id = conn.execute("INSERT INTO projects (title, theme, format) VALUES (?, ?, ?)",
                                  values).lastrowid
        _write_items(conn, project_id, product_ids or [])
    return project_id


def update_project(project_id: int, title: str, theme: str, video_format: str) -> None:
    values = _clean(title, theme, video_format)
    with connect() as conn:
        conn.execute("UPDATE projects SET title = ?, theme = ?, format = ? WHERE id = ?",
                     (*values, project_id))


def get_project(project_id: int) -> dict | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    return dict(row) if row else None


def list_projects() -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT p.*, (SELECT COUNT(*) FROM project_products i WHERE i.project_id = p.id) AS items "
            "FROM projects p ORDER BY p.created_at DESC, p.id DESC").fetchall()
    return [dict(r) for r in rows]


def delete_project(project_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
    narration.delete_all(project_id)


def duplicate_project(project_id: int) -> int:
    """Copia dados, produtos e roteiro. A cópia volta a ser rascunho."""
    with connect() as conn:
        new_id = conn.execute(
            "INSERT INTO projects (title, theme, format, script) "
            "SELECT title || ' (cópia)', theme, format, script FROM projects WHERE id = ?",
            (project_id,)).lastrowid
        conn.execute("INSERT INTO project_products SELECT ?, product_id, position "
                     "FROM project_products WHERE project_id = ?", (new_id, project_id))
    narration.copy_all(project_id, new_id)
    return new_id


def _write_items(conn, project_id: int, product_ids: list[int]) -> None:
    conn.execute("DELETE FROM project_products WHERE project_id = ?", (project_id,))
    conn.executemany("INSERT INTO project_products VALUES (?, ?, ?)",
                     [(project_id, pid, pos) for pos, pid in enumerate(dict.fromkeys(product_ids))])


def set_items(project_id: int, product_ids: list[int]) -> None:
    with connect() as conn:
        _write_items(conn, project_id, product_ids)


def get_items(project_id: int) -> list[dict]:
    """Os produtos do projeto, na ordem escolhida."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT p.* FROM project_products i JOIN products p ON p.id = i.product_id "
            "WHERE i.project_id = ? ORDER BY i.position", (project_id,)).fetchall()
    return [dict(r) for r in rows]


def move(ids: list[int], index: int, step: int) -> list[int]:
    ids = list(ids)
    target = index + step
    if 0 <= target < len(ids):
        ids[index], ids[target] = ids[target], ids[index]
    return ids


def save_script(project_id: int, scenes: list[dict]) -> None:
    with connect() as conn:
        conn.execute("UPDATE projects SET script = ? WHERE id = ?",
                     (json.dumps(scenes, ensure_ascii=False), project_id))


def load_script(project: dict) -> list[dict]:
    try:
        return json.loads(project["script"]) if project["script"] else []
    except json.JSONDecodeError:
        return []
