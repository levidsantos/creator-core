"""Opções de vídeo, templates salvos e biblioteca de músicas."""
import json
import re
from pathlib import Path

from core import config, narration
from core.database import connect
from core.look import Look

DEFAULTS = {
    "style": "visual", "transition": "fade", "product_seconds": 5, "show_features": True,
    "voice": "gravada", "speed": 0, "piper_voice": "pt_BR-faber-medium",
    "music": "", "music_volume": 60, "narration_volume": 100,
    "font": "JetBrains Mono", "background": "#0f1011", "text": "#e8e9ea", "accent": "#4c9aff",
    "brand": "tech_no_radar", "text_offset": 0, "zoom": 100, "transition_seconds": 0.4,
    "animate": True, "progress_bar": True,
}


def render_kwargs(options: dict) -> dict:
    """Converte as opções da tela nos parâmetros do gerador."""
    o = {**DEFAULTS, **options}
    music = music_path(o["music"])
    if o["music"] and not music:
        raise ValueError(f"A música '{o['music']}' não está mais salva. Escolha outra.")
    kept = ("style", "transition", "product_seconds", "show_features", "voice", "speed", "piper_voice")
    return {**{k: o[k] for k in kept}, "music": music, "volume": o["music_volume"] / 100,
            "narration_volume": o["narration_volume"] / 100, "look": Look.from_options(o)}


def save_template(name: str, options: dict) -> None:
    """Cria o template ou atualiza o que tiver o mesmo nome."""
    if not name.strip():
        raise ValueError("Dê um nome ao template.")
    settings = json.dumps({k: options[k] for k in DEFAULTS if k in options}, ensure_ascii=False)
    with connect() as conn:
        conn.execute("INSERT INTO video_templates (name, settings) VALUES (?, ?) "
                     "ON CONFLICT(name) DO UPDATE SET settings = excluded.settings",
                     (name.strip(), settings))


def list_templates() -> dict[str, dict]:
    with connect() as conn:
        rows = conn.execute("SELECT name, settings FROM video_templates ORDER BY name").fetchall()
    return {r["name"]: {**DEFAULTS, **json.loads(r["settings"])} for r in rows}


def delete_template(name: str) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM video_templates WHERE name = ?", (name,))


# ---------- músicas ----------

def music_folder() -> Path:
    return config.DATA_DIR / "music"


def list_music() -> list[str]:
    return sorted(p.name for p in music_folder().glob("*") if p.is_file())


def music_path(name: str) -> Path | None:
    path = music_folder() / Path(name).name
    return path if name and path.is_file() else None


def add_music(file_name: str, content: bytes) -> str:
    name = re.sub(r"[^\w .()-]+", "_", Path(file_name).name).strip(" .") or "musica.mp3"
    music_folder().mkdir(parents=True, exist_ok=True)
    path = music_folder() / name
    existed = path.exists()
    if existed and path.read_bytes() == content:
        return name
    if existed:
        raise ValueError(f"Já existe outra música chamada '{name}'. Renomeie o arquivo.")
    path.write_bytes(content)
    try:
        narration.decode(path)
    except ValueError:
        path.unlink()
        raise
    return name
