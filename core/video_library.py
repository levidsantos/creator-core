"""Biblioteca: status, arquivamento e exclusão dos vídeos gerados."""
import shutil
from pathlib import Path

from core import config
from core.database import connect

# Da etapa mais inicial para a mais avançada.
FLOW = {"aguardando_revisao": "Aguardando revisão", "aprovado": "Aprovado",
        "pronto": "Pronto para publicação", "publicado": "Publicado"}
STATUSES = {**FLOW, "recusado": "Recusado"}


def list_videos(status: str | None = None, archived: bool = False) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT v.*, p.title FROM videos v JOIN projects p ON p.id = v.project_id "
            "WHERE v.archived = ? ORDER BY v.created_at DESC, v.id DESC", (int(archived),)).fetchall()
    videos = [dict(r, status="recusado" if r["rejected"] else r["status"]) for r in rows]
    return [v for v in videos if status is None or v["status"] == status]


def _sync_project(conn, project_id: int) -> None:
    """O projeto assume o status mais avançado entre os vídeos que ainda valem."""
    found = {r[0] for r in conn.execute(
        "SELECT status FROM videos WHERE project_id = ? AND rejected = 0 AND archived = 0", (project_id,))}
    status = next((s for s in reversed(FLOW) if s in found), "rascunho")
    conn.execute("UPDATE projects SET status = ? WHERE id = ?", (status, project_id))


def _project_of(conn, video_id: int) -> int | None:
    row = conn.execute("SELECT project_id FROM videos WHERE id = ?", (video_id,)).fetchone()
    return row[0] if row else None


def set_status(video_id: int, status: str) -> None:
    if status not in STATUSES:
        raise ValueError("Status desconhecido.")
    with connect() as conn:
        if status == "recusado":
            conn.execute("UPDATE videos SET rejected = 1 WHERE id = ?", (video_id,))
        else:
            conn.execute("UPDATE videos SET rejected = 0, status = ? WHERE id = ?", (status, video_id))
            if status == "publicado":  # guarda o dia, sem sobrescrever um já informado
                conn.execute("UPDATE videos SET published_at = date('now', 'localtime') "
                             "WHERE id = ? AND published_at = ''", (video_id,))
        _sync_project(conn, _project_of(conn, video_id))


def set_archived(video_id: int, archived: bool) -> None:
    with connect() as conn:
        conn.execute("UPDATE videos SET archived = ? WHERE id = ?", (int(archived), video_id))
        _sync_project(conn, _project_of(conn, video_id))


def delete_video(video_id: int) -> None:
    """Apaga a pasta do vídeo e o registro. Nunca apaga nada fora de output."""
    with connect() as conn:
        row = conn.execute("SELECT project_id, file_path FROM videos WHERE id = ?", (video_id,)).fetchone()
    if not row:
        return
    folder = Path(row["file_path"]).resolve().parent
    root = config.OUTPUT_DIR.resolve()
    if folder.exists() and folder != root and folder.is_relative_to(root):
        shutil.rmtree(folder)  # se falhar (arquivo aberto), o registro continua
    with connect() as conn:
        conn.execute("DELETE FROM videos WHERE id = ?", (video_id,))
        _sync_project(conn, row["project_id"])
