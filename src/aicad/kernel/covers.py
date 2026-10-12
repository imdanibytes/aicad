"""`mech.covers` measured (R1 spec §4): the tip's reach relative to the area over the slides' ranges, in the area's
plane, against the area's extent there; the shortfall on each side named."""
import math

from aicad.checks import FAIL, PASS, Input, Shift
from aicad.core.part import Port, port_origin
from aicad.core.units import Quantity, record_text
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.faces import extent_along

AXES = (("x", (1.0, 0.0, 0.0)), ("y", (0.0, 1.0, 0.0)), ("z", (0.0, 0.0, 1.0)))


def _dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _mm(v: float) -> str:
    return record_text(Quantity(v, "length"))


def _plane_axes(node: Built, n) -> tuple:
    """Two in-plane axes for a plane of normal `n` (world), each the checking assembly's axis nearest it, named
    (`(("x", u), ("y", v))`): the sides a message names."""
    axes = [(name, _world(node, a)) for name, a in AXES]
    picked = []
    for name, a in sorted(axes, key=lambda item: abs(_dot(item[1], n))):
        d = tuple(c - _dot(a, n) * m for c, m in zip(a, n))
        size = math.sqrt(_dot(d, d))
        if size < 1e-9 or any(abs(_dot(d, p)) > 1e-6 for _, p in picked):
            continue
        picked.append((name, tuple(c / size for c in d)))
        if len(picked) == 2:
            break
    return tuple(picked)


def _world(node: Built, v) -> tuple:
    from aicad.kernel.evaluate import placed_direction

    return placed_direction(node, v)


def measure_covers(node: Built, decl):
    """The tip's reach over the slides (each moving it, or the area the other way) against the area's extent along
    the two of the checking assembly's axes nearest the area's plane. A forwarded port (A1) is named as given, and
    moves as the part that declares it (`port_origin`)."""
    from aicad.kernel.measure import _motion_trsf, _result, _unit_of
    from aicad.kernel.units import rel

    tip = port_frame(node, decl.tip)
    if isinstance(decl.area, Port):
        owner = port_origin(decl.area).owner
        area = port_frame(node, decl.area)
        n = tuple(area.n)
        built = _unit_of(node, owner, decl)
        faces = [key.face for key in built.faces(built.selected(decl.area.ref))]
        what = f"{rel(node, decl.area.owner)}.{decl.area.name}"
        o = area.origin
    else:
        owner = decl.on
        flat = [i for i in range(3) if abs(decl.area[1].coords[i] - decl.area[0].coords[i]) < 1e-6]  # its own axes
        if len(flat) != 1:
            return _result(node, decl, FAIL, f"covers: the corners {decl.area[0]} and {decl.area[1]} span a box, not "
                           f"a rectangle: give them one coordinate the same (the plane's height)")
        a, b = (node.to_world(p.coords) for p in decl.area)
        n = _world(node, AXES[flat[0]][1])
        o, faces, what = a, None, f"{decl.area[0]} to {decl.area[1]}"
    plane = _plane_axes(node, n)
    # the area's extent along each in-plane axis
    extent = []
    for _, u in plane:
        if faces is not None:
            spans = [extent_along(f, o, u) for f in faces]
            extent.append((min(lo for lo, _ in spans), max(hi for _, hi in spans)))
        else:
            ends = (0.0, _dot(tuple(q - p for p, q in zip(a, b)), u))
            extent.append((min(ends), max(ends)))
    # the tip's reach relative to the area, along each axis
    base = tuple(t - p for t, p in zip(tip.origin, o))
    reach = [[_dot(base, u)] * 2 for _, u in plane]
    tip_part = port_origin(decl.tip).owner
    lines, unused = [], []
    for slide in decl.slides:
        move = _motion_trsf(node, Shift(tuple(slide.vector), frame=slide.part.owner)).TranslationPart()
        v = (move.X(), move.Y(), move.Z())
        sign = int(_carried(tip_part, slide, node.part)) - int(owner is not None and _carried(owner, slide, node.part))
        cs = [sign * _dot(v, u) for _, u in plane]
        if all(abs(c) < 1e-9 for c in cs):  # it moves neither, or only across the area's plane (a Z over a table)
            unused.append(slide)
            continue
        for k, c in enumerate(cs):
            lo, hi = (slide.lo - slide.at) * c, (slide.hi - slide.at) * c
            reach[k][0] += min(lo, hi)
            reach[k][1] += max(lo, hi)
        lines.append(slide)
    short, spare = [], []
    for (axis, _), (e0, e1), (r0, r1) in zip(plane, extent, reach):
        for side, gap in ((f"-{axis}", e0 - r0), (f"+{axis}", r1 - e1)):
            (short if gap < -1e-6 else spare).append((side, gap))
    size = " x ".join(_mm(e1 - e0) for e0, e1 in extent)
    over = (", ".join(f"{_name(s)} {_mm(s.lo)} to {_mm(s.hi)}" for s in lines)
            or "no travel (no slide moves the tip across the area)")
    inputs = [Input("area", f"{what}: {size}", "measured"), Input("slides", over, "declared")]
    if short:
        fix = "; ".join(f"short {_mm(-gap)} on {side}" for side, gap in short)
        how = (f"lengthen the slides' ranges ({', '.join(_name(s) for s in lines)}: Slide range=), or a smaller area"
               if lines else "give by= the slides that move the tip or the area across it (covers(..., by=[x, y]))")
        return _result(node, decl, FAIL, f"{rel(node, decl.tip.owner)}.{decl.tip.name} does not reach all of {what} "
                       f"({size}) over {over}: {fix}: {how}", Quantity(-min(g for _, g in short), "length"),
                       "0mm short on every side", inputs=inputs)
    tail = (f"; {', '.join(_name(s) for s in unused)}: no travel across the area (it moves along its normal, or "
            f"moves neither)" if unused else "")
    margins = ", ".join(f"{_mm(gap)} on {side}" for side, gap in spare)
    return _result(node, decl, PASS, f"{rel(node, decl.tip.owner)}.{decl.tip.name} reaches all of {what} ({size}) over "
                   f"{over}: to spare {margins}{tail}", Quantity(min(g for _, g in spare), "length"), "0mm short",
                   inputs=inputs)


def _carried(part, slide, top) -> bool:
    """Whether `slide` moves `part`: it, or an assembly holding it below `top`, is one of the slide's moving parts."""
    ids = {id(p) for p in slide.moving}
    p = part
    while p is not None and p is not top:
        if id(p) in ids:
            return True
        p = p.owner
    return False


def _name(slide) -> str:
    from aicad.checks import short_name

    return short_name(slide.part)
