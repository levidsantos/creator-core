"""Aparência dos vídeos: fonte, cores, posição e animações."""
from dataclasses import dataclass, fields

from PIL import Image, ImageColor, ImageDraw, ImageFont

from core.config import ROOT
from core.video_test import HEIGHT, WIDTH

FONTS = {"JetBrains Mono": "JetBrainsMono", "Inter": "Inter", "Space Grotesk": "SpaceGrotesk"}
ENTRANCE = 0.35  # duração da entrada dos textos, em segundos


@dataclass(frozen=True)
class Look:
    font: str = "JetBrains Mono"
    background: str = "#0f1011"
    text: str = "#e8e9ea"
    accent: str = "#4c9aff"
    brand: str = "tech_no_radar"
    text_offset: int = 0  # negativo sobe, positivo desce
    zoom: int = 100  # intensidade do zoom, em %
    transition_seconds: float = 0.4
    animate: bool = True
    progress_bar: bool = True

    @classmethod
    def from_options(cls, options: dict) -> "Look":
        return cls(**{f.name: options[f.name] for f in fields(cls) if f.name in options})

    def typeface(self, size: int, weight: str = "Bold") -> ImageFont.FreeTypeFont:
        name = FONTS.get(self.font, "JetBrainsMono")
        return ImageFont.truetype(str(ROOT / "core" / "fonts" / f"{name}-{weight}.ttf"), size)

    @property
    def muted(self) -> tuple:
        pairs = zip(ImageColor.getrgb(self.text), ImageColor.getrgb(self.background))
        return tuple(round(t * 0.6 + b * 0.4) for t, b in pairs)

    def canvas(self) -> Image.Image:
        return Image.new("RGB", (WIDTH, HEIGHT), self.background)

    def entrance(self, canvas: Image.Image, elapsed: float) -> Image.Image:
        """Os textos surgem subindo levemente."""
        if not self.animate or elapsed >= ENTRANCE:
            return canvas.copy()
        ease = 1 - (1 - elapsed / ENTRANCE) ** 3
        shifted = self.canvas()
        shifted.paste(canvas, (0, round(40 * (1 - ease))))
        return Image.blend(self.canvas(), shifted, ease)

    def overlay(self, frame: Image.Image, fraction: float) -> Image.Image:
        """Marca e barra de progresso ficam paradas, por cima das transições."""
        draw = ImageDraw.Draw(frame)
        if self.brand.strip():
            draw.text((WIDTH / 2, 150), self.brand.strip()[:30], font=self.typeface(34, "Regular"),
                      fill=self.accent, anchor="mm")
        if self.progress_bar and fraction > 0:
            draw.rectangle((0, 0, round(WIDTH * fraction), 10), fill=self.accent)
        return frame
