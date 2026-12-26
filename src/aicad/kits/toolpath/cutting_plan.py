"""What a design says beside its route (`aicad.kits.making`) so that G-code can be written for it: how fast and how deep each
tool cuts (`cut`), and the machine it runs on (`machine`).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field
from functools import partial

from aicad.core.graph import ModelError
from aicad.core.units import mm, require, value_text
from aicad.core.units import rpm as RPM
from aicad.errors import caller_source
from aicad.kits.making.route import RouteTool
from aicad.kits.toolpath.gcode_reader import CONTROLS

CODE = "bad-toolpath"
RIDGE = 0.02  # mm: how high the ridges between a ball mill's passes are left
bad = partial(ModelError, code=CODE)


def _over(value, dim: str, what: str, source, *, zero: bool = False) -> float:
    q = require(value, dim, what, source)
    v = float(q.to(RPM) if dim == "angular speed" else q.value)
    if not (math.isfinite(v) and (v > 0 or (zero and v == 0))):
        raise bad(f"{what} is {'0 or more' if zero else 'over 0'}, got {value_text(value)}", source=source)
    return v


@dataclass(frozen=True)
class ToolCut:
    """How one `tool` of a route cuts (`toolpath.cut`): `rpm`; `feed` and `plunge` (mm/min); `down` and `over` (mm), the depth
    and width of a roughing pass; `leave` (mm) for the finishing pass, which goes `finish` deep at a time; `flutes`, its
    cutting edges; `peck` (mm), a drill's; `pitch` (mm), a tap's."""

    tool: RouteTool
    rpm: float
    feed: float
    plunge: float
    down: float
    over: float
    leave: float
    finish: float
    flutes: int
    peck: float
    pitch: float
    source: str | None = field(default=None, compare=False)


def cut(tool: RouteTool, *, speed, feed, plunge=None, down=None, over=None, leave=None, finish=None, flutes: int = 2,
        peck=None, pitch=None) -> ToolCut:
    """`toolpath.cut(ROUGH, speed=10000*rpm, feed=1200*mm/minute, down=2*mm, over=2*mm)`: how a route's tool cuts. A mill needs
    `down` and `over`, the depth and the width of a roughing pass; `leave` (0.2mm, a tenth of a small cutter) stays on the
    walls for the finishing pass, which goes `finish` deep at a time (its diameter, within its flutes). `plunge` is its feed
    straight down (a third of `feed`), `flutes` its cutting edges. A drill feeds at `feed`, `peck` deep at a time (its
    diameter); a tap needs its `pitch`, and its feed is its speed times that. A ball mill's `down` is the height of the steps
    left for it on a curve, and its `over`, how far apart its passes are, may be left out."""
    source = caller_source()
    if not isinstance(tool, RouteTool):
        raise bad(f"toolpath.cut takes a tool of the route (making.mill, twist_drill, tap), got {value_text(tool)}", source=source)
    what, t = f"toolpath.cut({tool.name!r})", tool.tool
    if isinstance(flutes, bool) or not isinstance(flutes, int) or flutes < 1:
        raise bad(f"{what} flutes= is how many cutting edges it has, 1 or more, got {value_text(flutes)}", source=source)

    def size(value, name: str, default: float | None, most: float, why: str) -> float:
        if value is None:
            if default is None:
                raise bad(f"{what} needs {name}=, {why}", source=source)
            return default
        v = _over(value, "length", f"{what} {name}", source)
        if v > most + 1e-9:
            raise bad(f"{what} {name} {v:g}mm is over {most:g}mm: {why}", source=source)
        return v

    turns = _over(speed, "angular speed", f"{what} speed", source)
    if t.kind == "tap":
        lead = size(pitch, "pitch", None, t.d / 2, "its thread's pitch")
        rate = turns * lead
        if feed is not None and abs(_over(feed, "speed", f"{what} feed", source) * 60 - rate) > 0.01 * rate:
            raise bad(f"{what} feed is its speed times its pitch, {rate:g}mm/min: leave feed=None", source=source)
        return ToolCut(tool, turns, rate, rate, t.flute, t.d, 0.0, t.flute, flutes, 0.0, lead, source)
    rate = _over(feed, "speed", f"{what} feed", source) * 60
    down_rate = rate / 3 if plunge is None else _over(plunge, "speed", f"{what} plunge", source) * 60
    if t.kind == "drill":
        return ToolCut(tool, turns, rate, rate, t.flute, t.d, 0.0, t.flute, flutes,
                   size(peck, "peck", t.d, t.flute, "how deep it goes before it clears its chips, within its flutes"), 0.0,
                   source)
    if t.point > 0:  # a chamfer mill: one pass unless told, as wide as the chamfer is
        return ToolCut(tool, turns, rate, down_rate, size(down, "down", t.flute, t.flute, "the depth of a pass, within its cone"),
                       t.d, 0.0, t.flute, flutes, 0.0, 0.0, source)
    if t.ball:  # as close as leaves ridges `RIDGE` high on the steepest side, which its passes both ways cross at 45deg
        over = size(over, "over", 2 * math.sqrt(t.d * RIDGE / 2), t.d, "how far apart its passes are") * mm
    return ToolCut(tool, turns, rate, down_rate, size(down, "down", None, t.flute, "the depth of a roughing pass, within its flutes"),
               size(over, "over", None, t.d, "the width of a roughing pass, within its diameter"),
               _over(leave, "length", f"{what} leave", source, zero=True) if leave is not None else min(0.2, t.d / 10),
               size(finish, "finish", min(t.d, t.flute), t.flute, "the depth of a finishing pass, within its flutes"),
               flutes, 0.0, 0.0, source)


@dataclass(frozen=True)
class Mill3:
    """A three-axis mill or router (`toolpath.machine`): its `control`, its `speeds` (rpm, least and most), its `travel` (mm, x, y
    and z) and its `rapid` (mm/min)."""

    control: str
    speeds: tuple
    travel: tuple
    rapid: float
    source: str | None = field(default=None, compare=False)


def machine(control: str, *, speeds, travel, rapid=None) -> Mill3:
    """`toolpath.machine("linuxcnc", speeds=(500*rpm, 10000*rpm), travel=(600*mm, 400*mm, 450*mm))`: the machine the G-code is
    for. `control`: "linuxcnc" or "grbl" (which changes no tools and taps nothing: a file per tool). `speeds`: the slowest and
    fastest its spindle turns. `travel`: how far it goes along x, y and z. `rapid`: how fast it moves between cuts
    (5000mm/min), which only the time it takes reads."""
    source = caller_source()
    if control not in CONTROLS:
        raise bad(f"toolpath.machine control is {' or '.join(map(repr, CONTROLS))}, got {value_text(control)}", source=source)
    if not (isinstance(speeds, tuple) and len(speeds) == 2):
        raise bad(f"toolpath.machine speeds= is its slowest and fastest, (500*rpm, 10000*rpm), got {value_text(speeds)}", source=source)
    lo, hi = (_over(v, "angular speed", "toolpath.machine speeds", source, zero=k == 0) for k, v in enumerate(speeds))
    if lo > hi:
        raise bad(f"toolpath.machine speeds= gives the slowest first, got {value_text(speeds)}", source=source)
    if not (isinstance(travel, tuple) and len(travel) == 3):
        raise bad(f"toolpath.machine travel= is three lengths, along x, y and z, got {value_text(travel)}", source=source)
    far = tuple(_over(v, "length", "toolpath.machine travel", source) for v in travel)
    quick = 5000.0 if rapid is None else _over(rapid, "speed", "toolpath.machine rapid", source) * 60
    return Mill3(control, (lo, hi), far, quick, source)


WITHIN = 0.05 * mm

__all__ = ["CODE", "WITHIN", "Mill3", "ToolCut", "bad", "cut", "machine"]
