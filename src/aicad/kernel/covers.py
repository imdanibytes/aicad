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
    return _in_plane([(name, _world(node, a)) for name, a in AXES], n)


def _in_plane(axes, n) -> tuple:
    """`axes` (named world directions) nearest the plane of normal `n` first, each projected into it and made square
    to those picked before it (Gram-Schmidt: batch 5, T9 minor; a plane tilted about two axes kept only one, and
    covers checked one direction), until two."""
    picked = []
    for name, a in sorted(axes, key=lambda item: abs(_dot(item[1], n))):
        d = tuple(c - _dot(a, n) * m for c, m in zip(a, n))
        for _, p in picked:
            d = tuple(c - _dot(d, p) * q for c, q in zip(d, p))
        size = math.sqrt(_dot(d, d))
        if size < 1e-6:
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
        # its own axes; one coordinate the same (`mech.covers` refuses other corners)
        flat = [i for i in range(3) if abs(decl.area[1].coords[i] - decl.area[0].coords[i]) < 1e-6]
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
    height = [_dot(base, n)] * 2  # batch 5 (T9 minor): the tip over the area's plane, along its normal
    tip_part = port_origin(decl.tip).owner
    _once(node, decl, tip_part, owner)
    lines, unused, normal = [], [], []
    for slide in decl.slides:
        move = _motion_trsf(node, Shift(tuple(slide.vector), frame=slide.part.owner)).TranslationPart()
        v = (move.X(), move.Y(), move.Z())
        sign = int(_carried(tip_part, slide, node.part)) - int(owner is not None and _carried(owner, slide, node.part))
        cn = sign * _dot(v, n)
        if abs(cn) > 1e-9:
            normal.append((slide, cn))  # it moves the tip toward or away from the area's plane
        height = [height[0] + min((slide.lo - slide.at) * cn, (slide.hi - slide.at) * cn),
                  height[1] + max((slide.lo - slide.at) * cn, (slide.hi - slide.at) * cn)]
        cs = [sign * _dot(v, u) for _, u in plane]
        if all(abs(c) < 1e-9 for c in cs):  # it moves neither, or only across the area's plane (a Z over a table)
            unused.append(slide)
            continue
        _square(node, decl, slide, plane, cs)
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
    inputs = [Input("area", f"{what}: {size}", "measured"), Input("slides", over, "declared"),
              Input("height", f"{_mm(height[0])} to {_mm(height[1])}", "measured",
                    "the tip over the area's plane, along its normal, over the slides")]
    # the reach is in the plane (Decision 31); final review M11: a tip that never gets to the plane reaches none of
    # the area (it passed over it, "never reaching it", a Z too short for the spoilboard included): it fails, naming
    # the travel it lacks along the normal and the range that gives it, or the slide to add when none moves it there
    side = "above" if height[0] > 1e-6 else "under" if height[1] < -1e-6 else ""
    stays = (_mm(abs(height[0])) if abs(height[1] - height[0]) < 1e-6 else
             f"{_mm(min(abs(h) for h in height))} to {_mm(max(abs(h) for h in height))}")
    miss = _off_plane(side, stays, min(abs(h) for h in height), normal)
    tip = f"{rel(node, decl.tip.owner)}.{decl.tip.name}"
    if short:
        fix = "; ".join(f"short {_mm(-gap)} on {side}" for side, gap in short)
        how = (f"lengthen the slides' ranges ({', '.join(_name(s) for s in lines)}: Slide range=), or a smaller area"
               if lines else "give by= the slides that move the tip or the area across it (covers(..., by=[x, y, z]))")
        return _result(node, decl, FAIL, f"{tip} does not reach all of {what} ({size}) over {over}: {fix}: {how}"
                       f"{'; ' + miss if miss else ''}", Quantity(-min(g for _, g in short), "length"),
                       "0mm short on every side", inputs=inputs)
    tail = (f"; {', '.join(_name(s) for s in unused)}: no travel across the area (it moves along its normal, or "
            f"moves neither)" if unused else "")
    margins = ", ".join(f"{_mm(gap)} on {side}" for side, gap in spare)
    if miss:
        return _result(node, decl, FAIL, f"{tip} does not reach {what} ({size}) over {over}: {miss}; across it, to "
                       f"spare {margins}{tail}", Quantity(min(abs(h) for h in height), "length"),
                       "0mm from its plane", inputs=inputs)
    return _result(node, decl, PASS, f"{tip} reaches all of {what} ({size}) over "
                   f"{over}: to spare {margins}{tail}", Quantity(min(g for _, g in spare), "length"),
                   "0mm short", inputs=inputs)


def _off_plane(side: str, stays: str, gap: float, normal) -> str:
    """Final review M11: why a tip that never gets to the area's plane fails, and its fix: `side` "above" or "under"
    ("" when it gets there: ""), `gap` its least distance from the plane (mm), `normal` the by= slides that move it
    along the normal with their rate (`(slide, mm of height per mm of travel)`): each one's range that closes the gap
    alone, else the slide to give by=."""
    if not side:
        return ""
    down = side == "above"
    toward = "lower" if down else "raise"
    where = "above its plane" if down else "under its plane (into the area)"
    if not normal:
        return (f"the tip stays {stays} {where} and no slide of by= moves it toward the plane: give by= the slide "
                f"that {toward}s it (a router's Z: by=[x, y, z]); for a tip a swing {toward}s (a pen lift), give the "
                f"area as two xyz corners at the tip's height")
    fixes = []
    for slide, cn in normal:
        step = gap / abs(cn)  # the travel that closes the gap
        if (cn > 0) == down:  # the tip goes toward the plane with the slide's position falling
            lo, hi = math.floor((slide.lo - step) * 10 + 1e-9) / 10, slide.hi
        else:
            lo, hi = slide.lo, math.ceil((slide.hi + step) * 10 - 1e-9) / 10
        fixes.append(f"{_name(slide)}'s range=({lo:g}*mm, {hi:g}*mm)")
    return (f"the tip stays {stays} {where} over these slides, never reaching it: short {_mm(gap)} along its normal: "
            f"{toward} it, {' or '.join(fixes)} (Slide range=), or the area to the tip")


PARALLEL = 1e-9  # 1 - |cos| under this: two slides along one line
SQUARE = 1e-6  # a slide's in-plane travel off an axis by under this fraction: along it (turns' SQUARE_EPS)


def _square(node: Built, decl, slide, plane, cs) -> None:
    """Refuse a slide that moves the tip across the area off the plane's two axes (final review carry-over 7): the
    reach is read as a rectangle along them, each slide's range added along each axis it moves, so one diagonal slide
    read as the square its line spans; slides along them are square to each other, as turns' box takes them."""
    from aicad.checks import short_name
    from aicad.core.graph import ModelError

    big = max(range(len(cs)), key=lambda k: abs(cs[k]))
    small = min(abs(c) for c in cs)
    if small <= SQUARE * abs(cs[big]):
        return
    off = math.degrees(math.atan2(small, abs(cs[big])))
    names = " and ".join(name for name, _ in plane)
    raise ModelError(f"covers by: {short_name(slide.part)} moves the tip across the area {off:.3g}deg off "
                     f"{plane[big][0]}: covers reads the reach as a rectangle along {names}, which square slides "
                     f"along them make, not a slanted line: give by= slides along {names} (Slide along=), or check it "
                     f"from the assembly whose axes they run along", path=node.part.path, code="bad-check-args",
                     source=decl.source)


def _once(node: Built, decl, tip_part, owner) -> None:
    """Refuse two parallel slides of `by=` that move the same part (the tip's, or the area's) with neither carrying
    the other (batch 7, I9: a dual-drive gantry's two screws, each slide's range added to the reach, so a shortfall
    passed); a slide that carries the other's part (a fine stage on a coarse one's carriage) adds its range."""
    from aicad.checks import short_name
    from aicad.core.graph import ModelError
    from aicad.kernel.measure import _motion_trsf
    from aicad.kits.mech.covers import ONCE

    vs = []
    for slide in decl.slides:
        move = _motion_trsf(node, Shift(tuple(slide.vector), frame=slide.part.owner)).TranslationPart()
        vs.append((move.X(), move.Y(), move.Z()))
    for i, a in enumerate(decl.slides):
        for j in range(i + 1, len(decl.slides)):
            b = decl.slides[j]
            if 1 - abs(_dot(vs[i], vs[j])) > PARALLEL:
                continue
            if _carried(b.part, a, node.part) != _carried(a.part, b, node.part):
                continue  # stacked: one rides on the other's carriage
            moved = next((p for p in (tip_part, owner) if p is not None and _carried(p, a, node.part)
                          and _carried(p, b, node.part)), None)
            if moved is not None:
                raise ModelError(f"covers by: {short_name(a.part)} and {short_name(b.part)} move "
                                 f"{short_name(moved)} along the same line, neither carrying the other: {ONCE}",
                                 path=node.part.path, code="bad-check-args", source=decl.source)


def _carried(part, slide, top) -> bool:
    """Whether `slide` moves `part`: it, or an assembly holding it below `top`, is one of the slide's moving parts;
    a sub-assembly (`covers on=`, batch 5) when it moves all of its parts (the bed's table and board moved by its own
    slide, the bed itself not), refused when it moves some of them."""
    from aicad.kits.mech.checks import _leaves

    ids = {id(p) for p in slide.moving}
    p = part
    while p is not None and p is not top:
        if id(p) in ids:
            return True
        p = p.owner
    if getattr(part, "kind", None) != "assembly":
        return False
    leaves = _leaves((part,))
    moved = [_carried(leaf, slide, part) or any(leaf is m for m in _leaves(slide.moving)) for leaf in leaves]
    if any(moved) and not all(moved):
        from aicad.checks import short_name
        from aicad.core.graph import ModelError

        raise ModelError(f"on={short_name(part)}: {short_name(slide.part)}'s slide moves some of its parts and not "
                         f"others: give on= the part the corners lie on (one of {short_name(part)}'s, exported from "
                         f"it)", code="bad-check-args")
    return bool(moved) and all(moved)


def _name(slide) -> str:
    from aicad.checks import short_name

    return short_name(slide.part)


def run_covers(node, decl, call):
    """`mech.covers`' measurer (`aicad.checks.Measured`): the tip's, the area's and on='s parts named, each exported
    (A1), then measured."""
    from aicad.core.part import Port
    from aicad.kernel.measure import _child, _exported

    _child(node, decl.tip.owner, decl)
    if isinstance(decl.area, Port):
        _child(node, decl.area.owner, decl)
    if decl.on is not None:
        _child(node, decl.on, decl)
    for slide in decl.slides:
        _exported(node, slide, decl)
    return measure_covers(node, decl)
