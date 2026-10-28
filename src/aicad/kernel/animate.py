"""Pose animation (X1's carry-over, the folding chair): `aicad render --animate MOTION` draws a build moved through a
motion's whole range as an animated GIF a view, out and back, so it loops without a jump.

A motion is a motion port's (`self.port("fold", linkage)`; `x.travel`, a sub-assembly's export, by its path from the
root): a `mech.Slide`, `Swing` or `Linkage`. Several, comma-separated, move together, each over its own range at the
same pace. Each frame moves the built solids rigidly, as a sweep's step does (`kernel.measure._step_moves`): no part
is rebuilt and no check runs, so a frame costs its drawing. Each body is meshed once and its mesh placed per frame,
and every frame of a view is fitted to the box all the frames fill, so the camera holds still.

What it leaves as built: cables and belts (a sweep re-solves them; a frame does not), and a follower (a `Swing`'s),
drawn where it is built. A pose the model refuses (a slide's drag chain past its stroke) is not drawn: the range is
the motion's own, which its checks prove."""
from dataclasses import dataclass, field
from io import BytesIO
from types import SimpleNamespace

import numpy as np
from OCP.TopLoc import TopLoc_Location
from PIL import Image, ImageFont

from aicad.checks import RigidSweep, combine
from aicad.core.part import Port, export_target
from aicad.core.units import Quantity
from aicad.errors import AicadError
from aicad.kernel.render import (
    BAD_ARGS_CODE,
    FONT_SIZE,
    _bodies,
    _draw_view,
    _scene,
    check_args,
)
from aicad.kernel.units import rel
from aicad.timing import timed

FRAMES = 24  # one way; the GIF plays them out and back
MAX_FRAMES = 240
FRAME_MS = 80  # a frame's time in the GIF (12.5 frames a second)


@dataclass(frozen=True)
class Animation:
    """One view's animation: the GIF's bytes, its frame count (out and back), the first frame's PNG and its size."""

    view: str
    gif: bytes = field(repr=False)
    frames: int
    png: bytes = field(repr=False)
    width: int
    height: int
    motions: tuple = ()  # each motion's `(path, low, high, unit)`


def _span(motion) -> tuple:
    """`(low, high, dim, unit)` of a motion's range."""
    from aicad.kits.mech.linkage import Linkage
    from aicad.kits.mech.slide import Slide
    from aicad.kits.mech.swing import Swing

    if isinstance(motion, Slide):
        return motion.lo, motion.hi, "length", "mm"
    if isinstance(motion, (Swing, Linkage)):
        return motion.lo, motion.hi, "angle", "deg"
    raise AicadError(f"animate takes a Slide, a Swing or a Linkage, exported as a motion port; "
                     f"{type(motion).__name__} has no range to move over", code=BAD_ARGS_CODE)


def motion_named(root_part, path: str):
    """The motion a dotted path from the root names (`fold`, `x.travel`): a motion port's export."""
    part, names = root_part, [p for p in path.split(".") if p]
    if not names:
        raise AicadError("animate names a motion port (fold, x.travel)", code=BAD_ARGS_CODE)
    for i, name in enumerate(names):
        last = i == len(names) - 1
        port = part.ports.get(name) if hasattr(part, "ports") else None
        if last:
            if isinstance(port, Port) and port.kind == "motion":
                return export_target(port)
            have = sorted(n for n, p in getattr(part, "ports", {}).items() if p.kind == "motion")
            raise AicadError(f"animate {path}: {part.path} has no motion port {name!r}"
                             + (f"; it has {', '.join(have)}" if have else
                                "; export one, self.port(\"fold\", linkage), in its build()"), code=BAD_ARGS_CODE)
        child = getattr(part, "children", {}).get(name) if hasattr(part, "children") else None
        if child is None:
            raise AicadError(f"animate {path}: {part.path} has no child {name!r}", code=BAD_ARGS_CODE)
        part = child


def _frame_moves(built, motions, t: float, stub):
    """`{path: world trsf}` of every unit the motions move at fraction `t` of their ranges."""
    from aicad.kernel.measure import _step_moves

    moveds = []
    for m in motions:
        lo, hi, dim, _ = _span(m)
        moveds.append(m.to(Quantity(lo + t * (hi - lo), dim)))
    moved = combine(moveds) if len(moveds) > 1 else moveds[0]
    return _step_moves(built, stub, moved.moves)


def _placed(built, bodies, moves) -> list:
    """`bodies` with each one a frame moves placed there: its shape moved (`Moved`), the rest as built."""
    out = []
    for node, body in bodies:
        key = rel(built, node.part)
        trsf = moves.get(key)
        while trsf is None and "." in key:  # a body below a moved unit moves with it
            key = key.rsplit(".", 1)[0]
            trsf = moves.get(key)
        if trsf is None:
            out.append((node, body))
        else:
            out.append((node, SimpleNamespace(shape=body.shape.Moved(TopLoc_Location(trsf)))))
    return out


@timed("render.animate")
def animate(result, motions, *, views=("iso",), size=(800, 600), frames: int = FRAMES) -> list[Animation]:
    """An `Animation` a view of `result` moved through `motions` (motion port paths from the root, or the motions
    themselves) over `frames` poses, out and back."""
    built = getattr(result, "built", result)
    if built is None:
        raise AicadError("nothing to animate: the build failed before any geometry was made", code="needs-body")
    if isinstance(frames, bool) or not isinstance(frames, int) or not 2 <= frames <= MAX_FRAMES:
        raise AicadError(f"frames is a whole number from 2 to {MAX_FRAMES}, got {frames!r}", code=BAD_ARGS_CODE)
    names, w, h = check_args(views=views, size=size)
    items = [m.strip() for m in motions.split(",")] if isinstance(motions, str) else list(motions)
    found = [motion_named(built.part, m) if isinstance(m, str) else m for m in items]
    for m in found:
        _span(m)
    stub = RigidSweep(name="animate")
    bodies = _bodies(built)
    if not bodies:
        raise AicadError(f"{built.part.path}: nothing to animate: no part in it has a body", code="needs-body")
    poses = [_placed(built, bodies, _frame_moves(built, found, k / (frames - 1), stub)) for k in range(frames)]
    meshes: dict = {}
    scenes = [_scene(p, set(), None, False, meshes=meshes) for p in poses]
    every = np.concatenate([s.vertices for s in scenes])
    lo, hi = every.min(axis=0), every.max(axis=0)
    corners = np.array([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    for s in scenes:
        s.fit_points = corners
    font = ImageFont.load_default(size=FONT_SIZE)
    spans = tuple((m if isinstance(m, str) else getattr(m, "name", type(m).__name__), *_span(f)[:2], _span(f)[3])
                  for m, f in zip(items, found))
    out = []
    for name in names:
        pngs = [_draw_view(s, name, (w, h), font).png for s in scenes]
        images = [Image.open(BytesIO(p)).convert("RGB") for p in pngs]
        loop = images + images[-2:0:-1]  # out and back: the last frame and the first are not shown twice
        palette = [im.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for im in loop]
        buf = BytesIO()
        palette[0].save(buf, format="GIF", save_all=True, append_images=palette[1:], duration=FRAME_MS, loop=0,
                        optimize=False, disposal=1)
        out.append(Animation(name, buf.getvalue(), len(loop), pngs[0], w, h, spans))
    return out
