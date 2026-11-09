"""The picture of `aicad compare` (M2d Task 7): the options' renders side
by side, each under a label with its name.

`compose(images, out)` takes `(name, path)` pairs in order, a path being
an option's iso render (`aicad.kernel.render`, all at one scale), or None
for an option with no picture (its build failed): that cell says so. Each
cell is as wide as its render or its label, whichever is wider; a thin
rule parts the cells. The PNG is written to `out` (its directory made) and
`out` returned. The same inputs give the same bytes (Pillow writes no
timestamp)."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from aicad.kernel.render import BACKGROUND, EDGE

LABEL_SIZE = 18  # px, the font of the labels
PAD = 12  # px around a label
RULE = 2  # px between cells
RULE_COLOUR = (200, 200, 196)
PLACEHOLDER = (600, 450)  # a missing picture's size when no option has one
MISSING = "no render: the build failed"


def _load(path: Path) -> Image.Image:
    with Image.open(path) as image:
        return image.convert("RGB")


def compose(images: list[tuple[str, Path | None]], out: Path) -> Path:
    """Write the side-by-side sheet of `images` to `out` (see the module docstring)."""
    font = ImageFont.load_default(size=LABEL_SIZE)
    pictures = [_load(path) if path is not None else None for _, path in images]
    shown = [p for p in pictures if p is not None]
    size = (max(p.width for p in shown), max(p.height for p in shown)) if shown else PLACEHOLDER
    probe = ImageDraw.Draw(Image.new("RGB", (1, 1)))

    def text_width(text: str) -> int:
        left, _, right, _ = probe.textbbox((0, 0), text, font=font)
        return int(right - left)

    label_h = LABEL_SIZE + 2 * PAD
    cells = []
    for (name, _), picture in zip(images, pictures):
        width = max(picture.width if picture is not None else size[0], text_width(name) + 2 * PAD)
        cells.append((name, picture, width))
    total = sum(w for _, _, w in cells) + RULE * (len(cells) - 1)
    sheet = Image.new("RGB", (total, label_h + size[1]), BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    x = 0
    for i, (name, picture, width) in enumerate(cells):
        if i:
            draw.rectangle([x - RULE, 0, x - 1, sheet.height - 1], fill=RULE_COLOUR)
        draw.text((x + PAD, PAD), name, fill=EDGE, font=font)
        if picture is not None:
            sheet.paste(picture, (x + (width - picture.width) // 2, label_h))
        else:
            draw.text((x + (width - text_width(MISSING)) // 2, label_h + size[1] // 2), MISSING, fill=EDGE, font=font)
        x += width + RULE
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, format="PNG")
    return out
