"""Resultados digitados manualmente e comparação entre formatos."""
from core.database import connect
from core.project_manager import FORMATS

FIELDS = {"views": "Visualizações", "likes": "Curtidas", "comments": "Comentários",
          "shares": "Compartilhamentos", "clicks": "Cliques", "sales": "Vendas",
          "commission_cents": "Comissões (R$)"}


def candidates() -> list[dict]:
    """Vídeos que podem receber resultados: publicados ou que já têm números."""
    with connect() as conn:
        rows = conn.execute(
            "SELECT v.id, v.created_at, v.published_at, v.style, p.title, p.format "
            "FROM videos v JOIN projects p ON p.id = v.project_id "
            "LEFT JOIN metrics m ON m.video_id = v.id "
            "WHERE (v.status = 'publicado' AND v.rejected = 0) OR m.video_id IS NOT NULL "
            "ORDER BY v.published_at DESC, v.id DESC").fetchall()
    return [dict(r) for r in rows]


def get(video_id: int) -> dict:
    with connect() as conn:
        row = conn.execute("SELECT * FROM metrics WHERE video_id = ?", (video_id,)).fetchone()
    return {name: row[name] if row else 0 for name in FIELDS}


def save(video_id: int, values: dict) -> None:
    numbers = [int(values.get(name, 0)) for name in FIELDS]
    if min(numbers) < 0:
        raise ValueError("Os números não podem ser negativos.")
    with connect() as conn:
        conn.execute(
            f"INSERT OR REPLACE INTO metrics (video_id, {', '.join(FIELDS)}) "
            f"VALUES (?{', ?' * len(FIELDS)})", (video_id, *numbers))


def delete(video_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM metrics WHERE video_id = ?", (video_id,))


def rows() -> list[dict]:
    """Um item por vídeo que já tem números."""
    with connect() as conn:
        found = conn.execute(
            "SELECT m.*, v.style, v.published_at, p.title, p.format FROM metrics m "
            "JOIN videos v ON v.id = m.video_id JOIN projects p ON p.id = v.project_id "
            "ORDER BY v.published_at, v.id").fetchall()
    return [dict(r, format=FORMATS.get(r["format"], r["format"]), style=r["style"] or "Sem estilo")
            for r in found]


def totals(data: list[dict]) -> dict:
    return {name: sum(row[name] for row in data) for name in FIELDS}


def rate(part: int, whole: int) -> float | None:
    """Percentual de part sobre whole; None quando não há base para calcular."""
    return part / whole * 100 if whole else None


def compare(data: list[dict], group: str) -> list[dict]:
    """Médias por vídeo, do grupo com mais visualizações para o com menos."""
    groups: dict[str, list[dict]] = {}
    for row in data:
        groups.setdefault(row[group], []).append(row)
    result = [{"name": name, "videos": len(items),
               **{f: sum(i[f] for i in items) / len(items) for f in FIELDS}}
              for name, items in groups.items()]
    return sorted(result, key=lambda g: g["views"], reverse=True)
