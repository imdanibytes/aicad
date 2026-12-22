"""A sweep's chart (`aicad sim`): the swept value along x and one panel for each unit, the series that share a unit
drawn in it together (a line each, with a dot at each step and a legend), so there is never a second y axis. A step
whose checks failed (with `--checks`) is a shaded column on every panel, named in the legend as "checks fail". A
list of catalog items (`bolt=M3,M4`) is an x axis of names, evenly spaced.

Written as SVG and as PNG (drawn with Pillow at twice the size and averaged down), from one scene of strokes, dots,
rectangles and texts, so the two agree. The colours are a validated categorical palette (eight series a panel, in a
fixed order; a ninth series is drawn in a further panel of the same unit) on a light surface. Pure (Pillow)."""
import math
from dataclasses import dataclass

from aicad.sim.sweep import finite, unit_label

SERIES = ("#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948")
SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
CRITICAL = "#d03b3b"  # the status colour of a failed step's band, always with its legend's label
WIDTH, PANEL_H, TOP, BOTTOM, LEFT, LEGEND = 1200, 300, 64, 24, 84, 300
FONT, SMALL = 15, 13
PER_PANEL = len(SERIES)


@dataclass(frozen=True)
class ChartLine:
    points: tuple
    colour: str
    width: float = 1.0


@dataclass(frozen=True)
class Dot:
    x: float
    y: float
    r: float
    colour: str


@dataclass(frozen=True)
class Rect:
    x0: float
    y0: float
    x1: float
    y1: float
    colour: str
    alpha: float = 1.0


@dataclass(frozen=True)
class ChartText:
    x: float
    y: float
    text: str
    size: int = FONT
    colour: str = INK
    anchor: str = "start"  # start, middle, end (horizontal); y is the text's baseline


def nice_ticks(lo: float, hi: float, count: int = 5) -> list:
    """Round tick values covering `lo..hi`, about `count` of them."""
    if not (math.isfinite(lo) and math.isfinite(hi)):
        return [0.0]
    if hi == lo:
        pad = abs(lo) * 0.1 or 1.0
        lo, hi = lo - pad, hi + pad
    raw = (hi - lo) / max(count, 1)
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    first = math.floor(lo / step) * step
    if first + step <= lo:  # lo / step rounded down past a whole step
        first += step
    ticks, t = [], first
    while len(ticks) < 50:
        ticks.append(round(t, 12))
        if t >= hi - step * 1e-12:
            break
        t += step
    return ticks


def tick_text(v: float) -> str:
    if v == 0:
        return "0"
    if abs(v) >= 1e5 or abs(v) < 1e-3:
        return f"{v:.2g}"
    return f"{v:.6g}"


def _panels(out: dict) -> list:
    """`[(unit, [series])]`: the series grouped by unit in order of first appearance, at most `PER_PANEL` a panel;
    a series with no reading is left out."""
    groups: dict = {}
    for s in out["series"]:
        if finite(s.values):
            groups.setdefault(s.unit, []).append(s)
    panels = []
    for unit, members in groups.items():
        for k in range(0, len(members), PER_PANEL):
            panels.append((unit, members[k:k + PER_PANEL]))
    return panels


def scene(out: dict, title: str) -> tuple[int, int, list]:
    """`(width, height, items)`: the chart's scene."""
    panels = _panels(out)
    steps = out["steps"]
    n = len(steps)
    categorical = out["xs"] is None
    xs = list(range(n)) if categorical else list(out["xs"])
    height = TOP + max(len(panels), 1) * PANEL_H + BOTTOM
    plot_w = WIDTH - LEFT - LEGEND
    x_lo, x_hi = (min(xs), max(xs)) if not categorical else (-0.5, n - 0.5)
    if x_lo == x_hi:
        x_lo, x_hi = x_lo - 1, x_hi + 1
    x_ticks = None if categorical else [t for t in nice_ticks(x_lo, x_hi, 8) if x_lo - 1e-9 <= t <= x_hi + 1e-9]

    def sx(x):
        return LEFT + (x - x_lo) / (x_hi - x_lo) * plot_w

    items = [Rect(0, 0, WIDTH, height, SURFACE), ChartText(LEFT, 30, title, 18, INK)]
    failed = [k for k, st in enumerate(steps) if st.ok is False]
    errors = [k for k, st in enumerate(steps) if st.errors]
    sub = f"{n} steps of {out['key']}"
    if any(st.ok is not None for st in steps):
        sub += f"; checks run at each step: {n - len(failed)} pass, {len(failed)} fail"
    if errors:
        sub += f"; {len(errors)} step(s) with errors (see the CSV)"
    items.append(ChartText(LEFT, 50, sub, SMALL, INK2))
    if not panels:
        items.append(ChartText(LEFT, TOP + PANEL_H / 2, "no series read a number: see the steps' errors", FONT, INK2))
    half = (sx(xs[1]) - sx(xs[0])) / 2 if n > 1 else plot_w / 2
    for p, (unit, members) in enumerate(panels):
        y0 = TOP + p * PANEL_H + 16
        y1 = y0 + PANEL_H - 56
        values = [v for s in members for v in finite(s.values)]
        lo, hi = min(values), max(values)
        ticks = nice_ticks(lo, hi, 5)
        t_lo, t_hi = min(ticks + [lo]), max(ticks + [hi])
        if t_hi == t_lo:
            t_lo, t_hi = t_lo - 1, t_hi + 1

        def sy(v, y0=y0, y1=y1, t_lo=t_lo, t_hi=t_hi):
            return y1 - (v - t_lo) / (t_hi - t_lo) * (y1 - y0)

        for k in failed:
            items.append(Rect(max(LEFT, sx(xs[k]) - abs(half)), y0, min(LEFT + plot_w, sx(xs[k]) + abs(half)), y1,
                              CRITICAL, 0.12))
        for t in ticks:
            if t_lo - 1e-9 <= t <= t_hi + 1e-9:
                items.append(ChartLine(((LEFT, sy(t)), (LEFT + plot_w, sy(t))), GRID, 1))
                items.append(ChartText(LEFT - 8, sy(t) + 4, tick_text(t), SMALL, MUTED, "end"))
        items.append(ChartLine(((LEFT, y1), (LEFT + plot_w, y1)), AXIS, 1))
        items.append(ChartText(LEFT, y0 - 4, unit_label(unit) or "(no unit)", SMALL, INK2))
        if x_ticks is not None:
            for t in x_ticks:
                items.append(ChartLine(((sx(t), y1), (sx(t), y1 + 5)), AXIS, 1))
                items.append(ChartText(sx(t), y1 + 20, tick_text(t), SMALL, MUTED, "middle"))
        else:
            for k, st in enumerate(steps):
                items.append(ChartText(sx(k), y1 + 20, st.text, SMALL, MUTED, "middle"))
        ly = y0 + 8
        for i, s in enumerate(members):
            colour = SERIES[i]
            run: list = []
            readings = [v if finite([v]) else None for v in s.values]  # a nan or inf is no reading: a gap, no dot
            for k, v in enumerate(readings):
                if v is None:
                    if len(run) > 1:
                        items.append(ChartLine(tuple(run), colour, 2))
                    run = []
                    continue
                run.append((sx(xs[k]), sy(v)))
            if len(run) > 1:
                items.append(ChartLine(tuple(run), colour, 2))
            for k, v in enumerate(readings):
                if v is not None:
                    items.append(Dot(sx(xs[k]), sy(v), 4.5, SURFACE))
                    items.append(Dot(sx(xs[k]), sy(v), 3.0, colour))
            name = s.name if len(s.name) <= 34 else s.name[:33] + "…"
            items.append(ChartLine(((LEFT + plot_w + 24, ly), (LEFT + plot_w + 44, ly)), colour, 3))
            items.append(ChartText(LEFT + plot_w + 52, ly + 5, name, SMALL, INK))
            ly += 22
        if failed:
            items.append(Rect(LEFT + plot_w + 24, ly - 7, LEFT + plot_w + 44, ly + 7, CRITICAL, 0.25))
            items.append(ChartText(LEFT + plot_w + 52, ly + 5, "checks fail at this step", SMALL, INK))
    x_head = f"{out['key']} ({unit_label(out['unit'])})" if out["unit"] else out["key"]
    items.append(ChartText(LEFT + plot_w / 2, height - 12, x_head, FONT, INK2, "middle"))
    return WIDTH, height, items


def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def svg(out: dict, title: str) -> str:
    w, h, items = scene(out, title)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
             f'font-family="Helvetica, Arial, sans-serif">']
    for it in items:
        if isinstance(it, Rect):
            parts.append(f'<rect x="{it.x0:.2f}" y="{it.y0:.2f}" width="{it.x1 - it.x0:.2f}" height="{it.y1 - it.y0:.2f}" '
                         f'fill="{it.colour}"' + (f' fill-opacity="{it.alpha:g}"' if it.alpha < 1 else "") + "/>")
        elif isinstance(it, ChartLine):
            pts = " ".join(f"{x:.2f},{y:.2f}" for x, y in it.points)
            parts.append(f'<polyline points="{pts}" fill="none" stroke="{it.colour}" stroke-width="{it.width:g}" '
                         f'stroke-linejoin="round" stroke-linecap="round"/>')
        elif isinstance(it, Dot):
            parts.append(f'<circle cx="{it.x:.2f}" cy="{it.y:.2f}" r="{it.r:g}" fill="{it.colour}"/>')
        else:
            parts.append(f'<text x="{it.x:.2f}" y="{it.y:.2f}" font-size="{it.size}" fill="{it.colour}" '
                         f'text-anchor="{it.anchor}">{_esc(it.text)}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def _rgb(colour: str, alpha: float = 1.0, under: str = SURFACE) -> tuple:
    c = [int(colour[i:i + 2], 16) for i in (1, 3, 5)]
    if alpha >= 1:
        return tuple(c)
    u = [int(under[i:i + 2], 16) for i in (1, 3, 5)]
    return tuple(round(a * alpha + b * (1 - alpha)) for a, b in zip(c, u))


def png(out: dict, title: str) -> bytes:
    import io

    from PIL import Image, ImageDraw, ImageFont

    w, h, items = scene(out, title)
    k = 2  # drawn at twice the size, then averaged down
    image = Image.new("RGB", (w * k, h * k), _rgb(SURFACE))
    draw = ImageDraw.Draw(image)
    fonts: dict = {}
    for it in items:
        if isinstance(it, Rect):
            draw.rectangle([it.x0 * k, it.y0 * k, it.x1 * k, it.y1 * k], fill=_rgb(it.colour, it.alpha))
        elif isinstance(it, ChartLine):
            draw.line([(x * k, y * k) for x, y in it.points], fill=_rgb(it.colour), width=max(1, round(it.width * k)),
                      joint="curve")
        elif isinstance(it, Dot):
            draw.ellipse([(it.x - it.r) * k, (it.y - it.r) * k, (it.x + it.r) * k, (it.y + it.r) * k],
                         fill=_rgb(it.colour))
        else:
            font = fonts.get(it.size) or fonts.setdefault(it.size, ImageFont.load_default(size=it.size * k))
            text = it.text.replace("…", "...").replace("·", ".").replace("³", "3").replace("²", "2")
            left = draw.textlength(text, font=font)
            x = it.x * k - (left / 2 if it.anchor == "middle" else left if it.anchor == "end" else 0)
            draw.text((x, it.y * k), text, fill=_rgb(it.colour), font=font, anchor="ls")
    image = image.resize((w, h), Image.LANCZOS)
    buf = io.BytesIO()
    image.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
