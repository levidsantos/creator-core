"""Teste curto de renderização: uma imagem, um título e zoom.

Uso: python -m core.video_test [imagem] [título]
"""
import subprocess
import sys
import time
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont, ImageOps

from core.config import OUTPUT_DIR, ROOT

WIDTH, HEIGHT, FPS, SECONDS = 1080, 1920, 30, 6
BACKGROUND, TEXT, BLUE = (15, 16, 17), (232, 233, 234), (76, 154, 255)
CARD = (80, 560, 1000, 1360)  # área branca onde a foto aparece
FONTS = ROOT / "core" / "fonts"


def font(size: int, weight: str = "Bold") -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / f"JetBrainsMono-{weight}.ttf"), size)


def wrap(text: str, typeface, max_width: int) -> list[str]:
    lines: list[str] = []
    for word in text.split():
        candidate = f"{lines[-1]} {word}" if lines else word
        if lines and typeface.getlength(candidate) <= max_width:
            lines[-1] = candidate
        else:
            lines.append(word)
    return lines


def load_photo(path: Path) -> Image.Image:
    """Abre a foto sobre fundo branco (também trata PNG transparente)."""
    photo = ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
    white = Image.new("RGBA", photo.size, "white")
    merged = Image.alpha_composite(white, photo).convert("RGB")
    # Fundos "quase brancos" viram branco puro, para não aparecer um retângulo.
    return merged.point(lambda value: 255 if value >= 250 else value)


def make_frame(photo: Image.Image, title: str, progress: float) -> Image.Image:
    frame = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
    card_w, card_h = CARD[2] - CARD[0], CARD[3] - CARD[1]

    # Zoom de 100% a 112%. O recorte usa casas decimais para não tremer.
    scale = min(card_w / photo.width, card_h / photo.height) * 0.9 * (1 + 0.12 * progress)
    view_w, view_h = card_w / scale, card_h / scale
    box = (
        (photo.width - view_w) / 2, (photo.height - view_h) / 2,
        (photo.width + view_w) / 2, (photo.height + view_h) / 2,
    )
    card = photo.transform(
        (card_w, card_h), Image.Transform.EXTENT, box,
        Image.Resampling.BICUBIC, fillcolor="white",
    )
    mask = Image.new("L", card.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, card_w, card_h), radius=32, fill=255)
    frame.paste(card, CARD[:2], mask)

    # O título surge subindo no primeiro segundo.
    appear = min(1.0, progress * SECONDS)
    ease = 1 - (1 - appear) ** 3
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    alpha = int(255 * ease)
    y = 250 + int(40 * (1 - ease))
    draw.text((WIDTH / 2, 170), "tech_no_radar", font=font(34, "Regular"), fill=(*BLUE, 255), anchor="mm")
    typeface = font(64)
    for line in wrap(title, typeface, 900):
        draw.text((WIDTH / 2, y), line, font=typeface, fill=(*TEXT, alpha), anchor="ma")
        y += 88
    draw.rectangle((WIDTH / 2 - 60, y + 20, WIDTH / 2 + 60, y + 26), fill=(*BLUE, alpha))
    frame.paste(layer, (0, 0), layer)
    return frame


def render(image_path: Path, title: str, output: Path) -> Path:
    photo = load_photo(image_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    total = FPS * SECONDS
    command = [
        imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(output),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    try:
        for index in range(total):
            process.stdin.write(make_frame(photo, title, index / (total - 1)).tobytes())
        process.stdin.close()
    except OSError:
        pass  # o FFmpeg fechou antes; o erro dele aparece acima
    if process.wait() != 0:
        raise RuntimeError("O FFmpeg não conseguiu gerar o vídeo. Veja a mensagem acima.")
    return output


if __name__ == "__main__":
    image = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests" / "amostra" / "mouse.png"
    title = sys.argv[2] if len(sys.argv) > 2 else "Mouse Gamer Attack Shark X11"
    if not image.exists():
        sys.exit('Informe uma imagem: python -m core.video_test "caminho\\da\\foto.jpg" "Nome"')
    start = time.perf_counter()
    path = render(image, title, OUTPUT_DIR / "teste" / "video.mp4")
    print(f"Vídeo pronto em {time.perf_counter() - start:.1f} s: {path}")
