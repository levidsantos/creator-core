"""Calendário editorial. A postagem é sempre feita manualmente pelo usuário."""
import calendar
from datetime import date, timedelta

from core import video_library as lib
from core.database import connect


def list_publications() -> list[dict]:
    """Vídeos que valem para o calendário: nem recusados, nem arquivados (salvo os publicados)."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT v.*, p.title FROM videos v JOIN projects p ON p.id = v.project_id "
            "WHERE v.rejected = 0 AND (v.archived = 0 OR v.status = 'publicado') ORDER BY v.id").fetchall()
    return [dict(r) for r in rows]


def day_of(video: dict) -> date | None:
    """Publicado aparece no dia em que saiu; o restante, no dia planejado."""
    text = video["published_at"] if video["status"] == "publicado" else ""
    text = text or video["planned_date"]
    return date.fromisoformat(text) if text else None


def week_start(day: date) -> date:
    return day - timedelta(days=day.weekday())


def month_weeks(day: date) -> list[list[date]]:
    """Semanas (segunda a domingo) que aparecem na grade do mês."""
    return calendar.Calendar().monthdatescalendar(day.year, day.month)


def shift_month(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, 1)


def is_late(video: dict, today: date) -> bool:
    day = day_of(video)
    return video["status"] != "publicado" and day is not None and day < today


def save(video_id: int, planned: date | None, notes: str, link: str,
         published: date | None = None) -> None:
    link = link.strip()
    if link and not link.lower().startswith(("http://", "https://")):
        raise ValueError("O link deve começar com http:// ou https://.")
    with connect() as conn:
        conn.execute("UPDATE videos SET planned_date = ?, notes = ?, publication_link = ? WHERE id = ?",
                     (planned.isoformat() if planned else "", notes.strip(), link, video_id))
        if published:
            conn.execute("UPDATE videos SET published_at = ? WHERE id = ?",
                         (published.isoformat(), video_id))


def mark_published(video_id: int, day: date) -> None:
    with connect() as conn:
        conn.execute("UPDATE videos SET published_at = ? WHERE id = ?", (day.isoformat(), video_id))
    lib.set_status(video_id, "publicado")
