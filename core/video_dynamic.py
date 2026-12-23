"""Estilo B (vídeo dinâmico): legendas, cortes e narração."""
import math
import re
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw

from core import narration
from core import product_manager as pm
from core import project_manager as pj
from core.look import Look
from core.video_test import HEIGHT, WIDTH, load_photo

LEAD, TAIL = 0.15, 0.35  # respiro antes e depois de cada fala, em segundos
CHARS_PER_SECOND = 15  # ritmo de leitura quando não há áudio
PHOTO_BOX = (80, 440, 1000, 1220)


def chunks(text: str, limit: int = 38) -> list[str]:
    """Legendas curtas e equilibradas, sem misturar frases nem sobrar palavra solta."""
    result: list[str] = []
    for sentence in re.split(r"(?<=[.!?:])\s+", " ".join(text.split())):
        if not sentence:
            continue
        lines = math.ceil(len(sentence) / limit)
        parts: list[str] = []
        for width in range(math.ceil(len(sentence) / lines), limit + 1):
            parts = textwrap.wrap(sentence, width, break_long_words=False, break_on_hyphens=False)
            if len(parts) <= lines:
                break
        result += parts
    return result


def caption_times(parts: list[str], seconds: float, speech: float) -> list[float]:
    """Fração da cena em que cada legenda termina, proporcional ao tamanho."""
    total = sum(len(p) for p in parts)
    done, ends = 0, []
    for part in parts:
        done += len(part)
        ends.append(min(1.0, (LEAD + speech * done / total) / seconds))
    ends[-1] = 1.0
    return ends


def draw_dynamic(scene: dict, progress: float) -> Image.Image:
    index = next((i for i, end in enumerate(scene["ends"]) if progress <= end), len(scene["ends"]) - 1)
    look = scene["look"]
    frame = look.entrance(scene["captions"][index], progress * scene["seconds"])
    photos = scene["photos"]
    if not photos:
        return frame
    photo = photos[min(int(progress * len(photos)), len(photos) - 1)]
    width, height = PHOTO_BOX[2] - PHOTO_BOX[0], PHOTO_BOX[3] - PHOTO_BOX[1]
    # Corte a cada legenda: alterna entre plano aberto e aproximado.
    start = scene["ends"][index - 1] if index else 0
    local = (progress - start) / max(0.001, scene["ends"][index] - start)
    strength = look.zoom / 100
    zoom = (1 + (index % 2) * 0.14 * strength) * (1 + 0.04 * strength * min(1, max(0, local)))
    scale = min(width / photo.width, height / photo.height) * 0.86 * zoom
    view_w, view_h = width / scale, height / scale
    box = ((photo.width - view_w) / 2, (photo.height - view_h) / 2,
           (photo.width + view_w) / 2, (photo.height + view_h) / 2)
    card = photo.transform((width, height), Image.Transform.EXTENT, box,
                           Image.Resampling.BICUBIC, fillcolor="white")
    mask = Image.new("L", card.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width, height), radius=32, fill=255)
    frame.paste(card, PHOTO_BOX[:2], mask)
    return frame


def build_scenes(project: dict, audio: dict[str, Path], look: Look = Look()) -> list[dict]:
    """Uma cena por parte do roteiro. A duração segue o áudio, quando houver."""
    from core.video_renderer import FPS, text_block

    products = {p["id"]: p for p in pj.get_items(project["id"])}
    script = pj.load_script(project)
    order = [s["product_id"] for s in script if s["product_id"] is not None]
    if not script or order != list(products):
        raise ValueError("Gere ou atualize o roteiro antes de criar o vídeo.")

    scenes, number = [], 0
    for part in script:
        text = part["text"].strip()
        if not text:
            continue
        product = products.get(part["product_id"])
        photos = []
        canvas = look.canvas()
        draw = ImageDraw.Draw(canvas)
        if product:
            number += 1
            photos = [load_photo(path) for _, path in pm.list_images(product["id"])[:3]]
            if not photos:
                raise ValueError(f"Produto sem foto: {product['name']}")
            draw.text((WIDTH / 2, 210), f"{number} de {len(products)}", font=look.typeface(32, "Regular"),
                      fill=look.muted, anchor="mm")
            text_block(draw, look, product["name"], 260, 160, 52)
            caption_top, caption_size = 1280, 52
        else:
            caption_top, caption_size = 760, 66

        path = audio.get(part["key"])
        speech = (len(narration.decode(path)) / 2 / narration.RATE if path
                  else max(2.0, len(text) / CHARS_PER_SECOND))
        seconds = math.ceil((LEAD + speech + TAIL) * FPS) / FPS
        parts = chunks(text)
        captions = []
        for chunk in parts:
            layer = canvas.copy()
            # abaixo da foto o texto só pode subir um pouco, para não encostar nela
            top = caption_top + max(look.text_offset, -30 if caption_top > PHOTO_BOX[3] else -100)
            text_block(ImageDraw.Draw(layer), look, chunk, top, HEIGHT - caption_top - 420, caption_size)
            captions.append(layer)
        scenes.append({"key": part["key"], "draw": draw_dynamic, "photos": photos,
                       "captions": captions, "ends": caption_times(parts, seconds, speech),
                       "seconds": seconds, "audio": path, "look": look})
    return scenes
