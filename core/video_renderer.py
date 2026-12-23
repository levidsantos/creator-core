"""Transforma um projeto em MP4 vertical. Aqui ficam o estilo A e a codificação."""
import re
import shutil
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw

from core import config, narration, video_dynamic
from core import product_manager as pm
from core import project_manager as pj
from core.database import connect
from core.look import Look
from core.video_test import HEIGHT, WIDTH, load_photo, wrap

FPS = 30
PHOTO_BOX = (80, 500, 1000, 1220)
STYLES = {"visual": "Apresentação visual", "dinamico": "Dinâmico, com legendas"}
VOICES = {"gravada": "Minha voz", "piper": "Voz neural (Piper)", "artificial": "Voz do Windows", "nenhuma": "Só legendas"}
TRANSITIONS = {"fade": "Esmaecer", "slide": "Deslizar", "cut": "Corte seco"}


def text_block(draw, look: Look, text: str, top: int, height: int, size: int, weight="Bold") -> int:
    """Escreve centralizado, diminuindo a fonte até caber. Devolve onde terminou."""
    while True:
        typeface = look.typeface(size, weight)
        lines = []
        for line in wrap(text, typeface, 920):
            while typeface.getlength(line) > 920:  # palavra maior que a tela (ex.: link)
                cut = max(1, int(len(line) * 920 / typeface.getlength(line)) - 1)
                lines.append(line[:cut])
                line = line[cut:]
            lines.append(line)
        step = int(size * 1.4)
        if len(lines) * step <= height or size <= 28:
            break
        size -= 4
    for line in lines[: height // step]:
        draw.text((WIDTH / 2, top), line, font=typeface, fill=look.text, anchor="ma")
        top += step
    return top


def text_scene(look: Look, text: str, size: int, seconds: float) -> dict:
    canvas = look.canvas()
    # Mede primeiro numa cópia para centralizar o bloco na vertical.
    end = text_block(ImageDraw.Draw(canvas.copy()), look, text, 0, 900, size)
    top = 860 - end // 2 + look.text_offset
    draw = ImageDraw.Draw(canvas)
    end = text_block(draw, look, text, top, 900, size)
    draw.rectangle((WIDTH / 2 - 60, end + 30, WIDTH / 2 + 60, end + 36), fill=look.accent)
    return {"canvas": canvas, "photo": None, "seconds": seconds, "look": look}


def product_scene(look: Look, product: dict, photo: Image.Image, position: str, seconds: float,
                  zoom_in: bool, show_features: bool) -> dict:
    canvas = look.canvas()
    draw = ImageDraw.Draw(canvas)
    draw.text((WIDTH / 2, 230), position, font=look.typeface(32, "Regular"), fill=look.muted, anchor="mm")
    text_block(draw, look, product["name"], 285, 200, 58)
    if show_features:
        lines = [l.strip(" -•*\t") for l in product["features"].splitlines() if l.strip(" -•*\t")]
        top = PHOTO_BOX[3] + 40 + max(look.text_offset, -20)  # sem encostar na foto
        for line in lines[:3]:  # no máximo 3, para dar tempo de ler
            top = text_block(draw, look, line, top, 90, 34, "Regular") + 12
    return {"canvas": canvas, "photo": photo, "seconds": seconds, "zoom_in": zoom_in, "look": look}


def draw_frame(scene: dict, progress: float) -> Image.Image:
    look = scene["look"]
    frame = look.entrance(scene["canvas"], progress * scene["seconds"])
    photo = scene["photo"]
    if photo is None:
        return frame
    width, height = PHOTO_BOX[2] - PHOTO_BOX[0], PHOTO_BOX[3] - PHOTO_BOX[1]
    amount = progress if scene["zoom_in"] else 1 - progress
    scale = min(width / photo.width, height / photo.height) * 0.88 * (1 + 0.12 * look.zoom / 100 * amount)
    view_w, view_h = width / scale, height / scale
    box = ((photo.width - view_w) / 2, (photo.height - view_h) / 2,
           (photo.width + view_w) / 2, (photo.height + view_h) / 2)
    card = photo.transform((width, height), Image.Transform.EXTENT, box,
                           Image.Resampling.BICUBIC, fillcolor="white")
    mask = Image.new("L", card.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, width, height), radius=32, fill=255)
    frame.paste(card, PHOTO_BOX[:2], mask)
    return frame


def still(scene: dict, progress: float = 0.6) -> Image.Image:
    """Um quadro parado, para prévia e capa."""
    frame = scene.get("draw", draw_frame)(scene, progress)
    return scene["look"].overlay(frame, 0)


def frames(scenes: list[dict], transition: str):
    """Gera todos os quadros, misturando o começo de cada cena com o fim da anterior."""
    previous = None
    number, everything = 0, round(duration(scenes) * FPS)
    for scene in scenes:
        look = scene["look"]
        draw = scene.get("draw", draw_frame)
        total = max(1, round(scene["seconds"] * FPS))
        blend = 0 if previous is None or transition == "cut" else min(
            round(look.transition_seconds * FPS), total)
        for index in range(total):
            frame = draw(scene, index / max(1, total - 1))
            if index < blend:
                t = (index + 1) / (blend + 1)
                if transition == "fade":
                    frame = Image.blend(previous, frame, t)
                else:
                    offset = round(WIDTH * (1 - t) ** 2)
                    mixed = previous.copy()
                    mixed.paste(frame, (offset, 0))
                    frame = mixed
            number += 1
            yield look.overlay(frame, number / everything)
        previous = draw(scene, 1)


def build_scenes(project: dict, product_seconds: float, show_features: bool,
                 look: Look = Look()) -> list[dict]:
    products = pj.get_items(project["id"])
    if not products:
        raise ValueError("Adicione produtos ao projeto.")
    images = {p["id"]: pm.list_images(p["id"]) for p in products}
    missing = [p["name"] for p in products if not images[p["id"]]]
    if missing:
        raise ValueError("Produtos sem foto: " + ", ".join(missing))
    script = {s["key"]: s["text"] for s in pj.load_script(project)}
    if not script.get("closing") or not script.get("cta"):
        raise ValueError("Gere e salve o roteiro antes de criar o vídeo.")

    scenes = [text_scene(look, project["title"], 76, 3)]
    for number, product in enumerate(products):
        photos = images[product["id"]][:3]
        for index, (_, path) in enumerate(photos):
            scenes.append(product_scene(
                look, product, load_photo(path), f"{number + 1} de {len(products)}",
                product_seconds / len(photos), (number + index) % 2 == 0, show_features))
    scenes.append(text_scene(look, script["closing"], 66, 3))
    scenes.append(text_scene(look, script["cta"], 54, 5))
    return scenes


def preview(project_id: int, style: str = "visual", product_seconds: float = 5,
            show_features: bool = True, voice: str = "nenhuma",
            look: Look = Look()) -> list[Image.Image]:
    """Um quadro por cena, sem gerar o vídeo."""
    project = pj.get_project(project_id)
    if style == "dinamico":
        audio = {}
        if voice == "gravada":
            found = {s["key"]: narration.find(project_id, s["key"]) for s in pj.load_script(project)}
            audio = {key: path for key, path in found.items() if path}
        scenes = video_dynamic.build_scenes(project, audio, look)
    else:
        scenes = build_scenes(project, product_seconds, show_features, look)
    return [still(scene) for scene in scenes]


def duration(scenes: list[dict]) -> float:
    return sum(max(1, round(s["seconds"] * FPS)) for s in scenes) / FPS


def encode(scenes, output: Path, transition: str, music: Path | None, volume: float,
           on_progress=None, voice_track: Path | None = None,
           narration_volume: float = 1.0) -> None:
    seconds = duration(scenes)
    total = round(seconds * FPS)
    command = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}",
               "-r", str(FPS), "-i", "-"]
    tracks = []  # (número da entrada, filtro)
    if voice_track:
        command += ["-i", str(voice_track)]
        tracks.append((1, f"volume={narration_volume:.2f}"))
    if music:
        command += ["-stream_loop", "-1", "-i", str(music)]
        fade = f"afade=t=out:st={max(0, seconds - 1.5):.2f}:d=1.5"
        tracks.append((len(tracks) + 1, f"volume={volume:.2f},{fade}"))
    if tracks:
        chains = [f"[{i}:a]{rule},aresample=48000[a{i}]" for i, rule in tracks]
        labels = "".join(f"[a{i}]" for i, _ in tracks)
        mix = (f"{labels}amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95[out]"
               if len(tracks) == 2 else f"{labels}anull[out]")
        command += ["-filter_complex", ";".join([*chains, mix]), "-map", "0:v", "-map", "[out]",
                    "-c:a", "aac", "-b:a", "192k"]
    command += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                "-t", f"{seconds:.3f}", "-movflags", "+faststart", str(output)]
    with tempfile.TemporaryFile() as log:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=log)
        try:
            for number, frame in enumerate(frames(scenes, transition), start=1):
                process.stdin.write(frame.tobytes())
                if on_progress and (number % 15 == 0 or number == total):
                    on_progress(number / total)
            process.stdin.close()
        except OSError:
            pass  # o FFmpeg fechou antes; o motivo está no log
        except BaseException:
            process.kill()  # recarregar a página não deve deixar FFmpeg aberto
            process.wait()
            raise
        if process.wait() != 0:
            log.seek(0)
            detail = log.read().decode(errors="replace").strip()[-400:]
            raise RuntimeError(f"O FFmpeg não conseguiu gerar o vídeo. {detail}")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", pm.fold(text)).strip("-")[:40] or "video"


def caption(project: dict, products: list[dict], affiliate: bool = True) -> str:
    tags = pm.split_tags(",".join(p["tags"] for p in products))
    hashtags = [f"#{re.sub(r'[^a-z0-9]', '', pm.fold(t))}" for t in tags]
    hashtags = list(dict.fromkeys(h for h in hashtags if len(h) > 1))[:6]
    notice = ""
    if affiliate:
        notice = "Link de afiliado na bio: posso ganhar comissão pela compra.\n\n"
        hashtags = ["#publi", *hashtags]
    return f"{project['title']}\n\n{notice}" + " ".join(hashtags) + "\n"


def mentions_affiliate(script: list[dict]) -> bool:
    """A legenda acompanha o roteiro: só leva o aviso se a chamada final falar em afiliado."""
    return any(s["key"] == "cta" and "afiliado" in s["text"].lower() for s in script)


def render_project(project_id: int, product_seconds: float = 5, transition: str = "fade",
                   show_features: bool = True, music: Path | None = None, volume: float = 0.6,
                   on_progress=None, style: str = "visual", voice: str = "nenhuma",
                   speed: int = 0, piper_voice: str = "", narration_volume: float = 1.0,
                   look: Look = Look()) -> Path:
    """Gera a pasta com vídeo, roteiro, legenda e capa, e registra o vídeo."""
    project = pj.get_project(project_id)
    with tempfile.TemporaryDirectory() as temp:
        voice_track = None
        if style == "dinamico":
            audio = scene_audio(project, voice, speed, Path(temp), piper_voice)
            scenes = video_dynamic.build_scenes(project, audio, look)
            if audio:
                voice_track = Path(temp) / "narracao.wav"
                per_frame = narration.RATE // FPS
                narration.write_track(
                    [(s["audio"], round(s["seconds"] * FPS) * per_frame) for s in scenes],
                    voice_track, int(video_dynamic.LEAD * narration.RATE))
        else:
            scenes = build_scenes(project, product_seconds, show_features, look)
        return _save(project, scenes, transition, music, volume, on_progress, voice_track, style, narration_volume)


def scene_audio(project: dict, voice: str, speed: int, temp: Path,
                piper_voice: str = "") -> dict[str, Path]:
    script = pj.load_script(project)
    if voice == "gravada":
        found = {s["key"]: narration.find(project["id"], s["key"]) for s in script}
        audio = {key: path for key, path in found.items() if path}
        if not audio:
            raise ValueError("Grave ou envie o áudio de pelo menos uma cena.")
        return audio
    if voice == "artificial":
        return {s["key"]: narration.synthesize(s["text"], temp / f"{s['key']}.wav", speed)
                for s in script if s["text"].strip()}
    if voice == "piper":
        return {s["key"]: narration.synthesize_piper(s["text"], temp / f"{s['key']}.wav", piper_voice, speed)
                for s in script if s["text"].strip()}
    return {}


def _save(project, scenes, transition, music, volume, on_progress, voice_track, style,
          narration_volume) -> Path:
    project_id = project["id"]
    now = datetime.now()
    folder = (config.OUTPUT_DIR / str(now.year) / f"{slug(project['title'])}-{project_id}"
              / now.strftime("%m%d-%H%M%S-%f"))
    folder.mkdir(parents=True)
    video, partial = folder / "video.mp4", folder / "parcial.mp4"
    try:
        encode(scenes, partial, transition, music, volume, on_progress, voice_track,
               narration_volume)
        partial.replace(video)
        products = pj.get_items(project_id)
        script = pj.load_script(project)
        (folder / "roteiro.txt").write_text(
            "\n\n".join(f"[{s['label']}]\n{s['text']}" for s in script) + "\n", encoding="utf-8")
        (folder / "legenda.txt").write_text(
            caption(project, products, mentions_affiliate(script)), encoding="utf-8")
        still(scenes[1 % len(scenes)]).save(folder / "thumbnail.png")
        with connect() as conn:
            conn.execute("INSERT INTO videos (project_id, file_path, style, products) VALUES (?, ?, ?, ?)",
                         (project_id, str(video), STYLES[style], ", ".join(p["name"] for p in products)))
            conn.execute("UPDATE projects SET status = 'aguardando_revisao' WHERE id = ?", (project_id,))
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)  # não deixa vídeo sem registro
        raise
    return video


def latest_video(project_id: int) -> Path | None:
    with connect() as conn:
        rows = conn.execute("SELECT file_path FROM videos WHERE project_id = ? AND archived = 0 ORDER BY id DESC",
                            (project_id,)).fetchall()
    return next((Path(r["file_path"]) for r in rows if Path(r["file_path"]).exists()), None)
