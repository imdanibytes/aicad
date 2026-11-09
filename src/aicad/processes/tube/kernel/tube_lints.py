"""The tube lint, on each `tube` part's body as cut (`local_body`): a weld kit `Tube` (`aicad.kits.weld`), cut from
round tube stock along its own +z and coped, slotted or socketed in its assembly.

- `tube-stock` (info): the stock it is cut from: its OD and wall against the 4130 sizes a stockist lists
  (`aicad.processes.tube.tube_rules.stock_for`) or EN 10210-2's structural sizes (`structural_for`), its cut length (its longest
  generator, the body's extent along +z, plus `CUT_ALLOWANCE`; a bent tube's along its centreline, less what its copes take at each end), its bends and
  ovalised ends, each end square or coped (an end whose face is not the whole annulus square to its leg), and its
  mass. A tube part that is not a `Tube` is named as such: no OD or wall is read from it."""
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

from aicad.processes.tube import tube_rules as rules
from aicad.diagnostics import INFO, WARNING, Diagnostic
from aicad.kernel.faces import area, centroid, faces_of, is_planar, plane_normal, volume
from aicad.core.part_fields import optional
from aicad.traits import has

SQUARE = 1e-3  # mm: an end face this near the stock's end, square to the axis, is a square cut


def span(shape) -> tuple[float, float]:
    """`(z0, z1)`: the body's extent along its own z, read from its tight box."""
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    return box.CornerMin().Z(), box.CornerMax().Z()


def _local(end, p) -> tuple:
    w = tuple(a - b for a, b in zip(p, end.origin))
    return tuple(sum(a * b for a, b in zip(w, axis)) for axis in (end.x, end.y, end.z))


def ends(shape, part) -> tuple[str, str]:
    """How each end of a tube's body is cut, start and end (each on its own leg, `weld.tube_ends`): "square" when a
    plane square to the leg at that end holds the whole annulus (an ovalised end's elliptic one), else "coped"."""
    from aicad.kits.weld import end_walls, tube_ends

    out = []
    for e, end in enumerate(tube_ends(part)):
        wall = end_walls(part)[e]
        annulus = math.pi * (end.a * end.b - (end.a - wall) * (end.b - wall))
        s = 0.0 if e == 0 else end.length
        at = 0.0
        for f in faces_of(shape):
            if not is_planar(f):
                continue
            n = plane_normal(f)
            if abs(abs(sum(a * b for a, b in zip(n, end.z))) - 1) < 1e-9 and abs(_local(end, centroid(f))[2] - s) < SQUARE:
                at += area(f)
        out.append("square" if abs(at - annulus) < 1e-3 * annulus else "coped")
    return out[0], out[1]


def _trims(shape, part) -> tuple[float, float]:
    """How far the body's material stops short of a bent tube's centreline ends, along each end's leg (mm): read
    from its edges' points near that leg."""
    from OCP.BRepAdaptor import BRepAdaptor_Curve

    from aicad.kernel.faces import edges_of
    from aicad.kits.weld import tube_ends

    e0, e1 = tube_ends(part)
    reach = max(e0.a, e0.b, e1.a, e1.b) * 1.5
    lo, hi = math.inf, -math.inf
    for edge in edges_of(shape):
        c = BRepAdaptor_Curve(edge)
        for k in range(9):
            p = c.Value(c.FirstParameter() + (c.LastParameter() - c.FirstParameter()) * k / 8)
            q = (p.X(), p.Y(), p.Z())
            x, y, s = _local(e0, q)
            if math.hypot(x, y) <= reach and s <= e0.length:
                lo = min(lo, s)
            x, y, s = _local(e1, q)
            if math.hypot(x, y) <= reach and s >= 0:
                hi = max(hi, s)
    return (max(lo, 0.0) if math.isfinite(lo) else 0.0), (max(e1.length - hi, 0.0) if math.isfinite(hi) else 0.0)


def describe(part, shape, density: float | None = None) -> dict:
    """What the tube is cut from: `od`, `wall`, `stock` (the listed size, or None), `generator` (its longest
    generator, mm: a bent tube's, along its centreline from where its material starts to where it stops), `cut`
    (the length to cut, mm), `bent` (its bends, `(count, radius)`, or None), `ends` and `mass` (g, None with no
    density)."""
    od, wall = part.od.value, part.wall.value
    if optional(part, "centreline"):
        from aicad.kits.weld import tube_spine

        t0, t1 = _trims(shape, part)
        generator = part.length.value - t0 - t1
        bent = (len(tube_spine(part).bends()), part.bend)
    else:
        z0, z1 = span(shape)
        generator, bent = z1 - z0, None
    from aicad.kits.weld import butt_profile

    butt = butt_profile(part)
    if butt is not None:
        t0, _, tm, t1, _, _ = part.butt
        stock = ("butted", butt) if rules.butted_for(od, (t0, tm, t1)) else None
    else:
        stock = rules.stock_for(od, wall)
        if stock is None and rules.structural_for(od, wall) is not None:
            stock = ("CHS", *rules.structural_for(od, wall))
    return {"od": od, "wall": wall, "stock": stock, "butt": butt, "generator": generator,
            "cut": round(generator + rules.CUT_ALLOWANCE, 1), "ends": ends(shape, part), "bent": bent,
            "ovals": tuple(("start", "end")[o[0]] for o in optional(part, "ovals")),
            "mass": volume(shape) * density / 1000 if density else None}


def stock_text(d: dict) -> str:
    """`Ø28.58 x 0.889mm (1-1/8in x .035in)`, a butted tube's `Ø28.58 x 0.8/0.5/0.8mm double-butted (butts 100 and
    100mm, tapers 40mm; a 4130 butted set's size)`, or the size and `not a listed size`."""
    if d.get("butt") is not None:
        kind, walls, butts = d["butt"]
        size = f"Ø{d['od']:.4g} x {walls} {kind}-butted ({butts}; "
        if d["stock"] is None:
            return size + f"not a listed size: {rules.BUTTED_TUBE.title.split(' (')[0]})"
        return size + f"a size in {rules.BUTTED_TUBE.title.split(' (')[0]}, typical)"
    size = f"Ø{d['od']:.4g} x {d['wall']:.3g}mm"
    if d["stock"] is None:
        return f"{size} (not a listed size: {rules.CHROMOLY_TUBE.title.split(' (')[0]})"
    if d["stock"][0] == "CHS":
        return f"{size} (CHS {d['stock'][1]:g} x {d['stock'][2]:g}, {rules.STRUCTURAL_CHS.title.split(' (')[0]})"
    return f"{size} ({rules.inch_text(d['stock'][0])} x {rules.inch_text(d['stock'][1])})"


def shape_text(d: dict) -> str:
    """`bent twice at 60mm centreline radius; its start ovalised; ` (before its ends), or "" for a straight round
    tube."""
    words = []
    if d.get("bent"):
        n, r = d["bent"]
        words.append(f"bent {('once', 'twice')[n - 1] if n <= 2 else f'{n} times'} at {r:g}mm centreline radius "
                     f"(its cut is along its centreline)")
    if d.get("ovals"):
        words.append(f"its {' and '.join(d['ovals'])} ovalised")
    return "".join(f"{w}; " for w in words)


def _stock(shape, part, names, sources, profile) -> list[Diagnostic]:
    from aicad.process import MATERIALS, material_of

    if not has(part, "tube"):
        return [Diagnostic(INFO, "tube-stock", part.path, f"{part.path}: a tube part that is not a weld.Tube: aicad "
                           f"reads no OD or wall from it, so names no stock", source=part.__dict__.get("_call_source") or part._source,
                           measured="not a Tube", expected="a weld.Tube")]
    name = material_of(part, profile).value
    d = describe(part, shape, MATERIALS.get(name) if isinstance(name, str) else None)
    weight = f"; {d['mass']:.0f}g" if d["mass"] is not None else ""
    shaped = shape_text(d)
    return [Diagnostic(INFO, "tube-stock", part.path,
                       f"{part.path}: {stock_text(d)} tube, cut {d['cut']:g}mm (its longest generator "
                       f"{d['generator']:.1f}mm + {rules.CUT_ALLOWANCE:g}mm, {rules.AICAD_TUBE_ALLOWANCE.title}); "
                       f"{shaped}its start {d['ends'][0]}, its end {d['ends'][1]}{weight}",
                       source=part.__dict__.get("_call_source") or part._source, measured=f"Ø{d['od']:.4g} x {d['wall']:.3g}mm",
                       expected="a listed size" if d["stock"] is None else stock_text(d))]


def bends(part, profile=None) -> list[dict]:
    """Each bend of a bent `Tube` on its bender, in order: `at` (mm along the centreline to the bend's middle),
    `angle` (deg), `radius` (mm), `wall` (mm, there: a butted tube's), `wf` (the wall factor, OD over wall), `d` (the
    D of bend, radius over OD), `tooling` (`tube_rules.bend_tooling`) and `spring` (`tube_rules.springback`: the
    overbend and the die to set; None when the tube's material has no E and yield, or the bend never yields).
    Empty for a straight tube."""
    from aicad.kits.weld import bend_stations, wall_at
    from aicad.process import material_of
    from aicad.structure.data import METAL

    if not optional(part, "centreline"):
        return []
    name = material_of(part, profile).value
    metal = METAL.get(name) if isinstance(name, str) else None
    od = part.od.value
    out = []
    for at, angle, radius in bend_stations(part):
        wall = wall_at(part, at)
        wf, d, tooling = rules.bend_tooling(od, wall, radius)
        spring = None
        if metal is not None:
            try:
                spring = rules.springback(od, wall, radius, angle, metal.e.value, metal.yield_.value)
            except ValueError:
                spring = None
        out.append({"at": at, "angle": angle, "radius": radius, "wall": wall, "wf": wf, "d": d, "tooling": tooling,
                    "spring": spring, "material": name})
    return out


def spring_text(b: dict) -> str:
    """A bend's springback in words: `bend to 9.3deg on a 401mm die (it springs back 1.1deg, to 8.2deg at 450mm)`."""
    s = b["spring"]
    if s is None:
        return f"springback not read (no E and yield for {b['material']}, or the bend stays elastic)"
    return (f"bend to {s['bend_to']:.1f}deg on a {s['die']:.0f}mm die (it springs back {s['overbend']:.1f}deg, to "
            f"{b['angle']:.1f}deg at {b['radius']:g}mm; on a {b['radius']:g}mm die it opens {s['opens']:.1f}deg, to "
            f"{s['relaxed']:.0f}mm)")


def _bend(shape, part, names, sources, profile) -> list[Diagnostic]:
    """`tube-bend`: each bend of a bent tube against a rotary-draw bender's dies (`tube_rules.BEND_DIES`): tighter
    than a standard die (`LEAST_D`) warns; its wall factor and D of bend say what mandrel it wants; its springback
    (`tube_rules.SPRINGBACK`) the overbend and the die to set."""
    found = bends(part, profile)
    if not found:
        return []
    source = part.__dict__.get("_call_source") or part._source
    tight = [b for b in found if b["d"] < rules.LEAST_D]
    words = []
    for i, b in enumerate(found):
        tool = "no mandrel" if b["tooling"] == "none" else b["tooling"]
        words.append(f"bend {i + 1}, {b['angle']:.1f}deg at {b['radius']:g}mm centreline radius: {b['d']:.2g} D, "
                     f"wall factor {b['wf']:.3g} (Ø{part.od.value:.4g} x {b['wall']:.3g}mm): {tool} "
                     f"({rules.BEND_DIES.title.split(',')[0]}'s chart, a rule of thumb); {spring_text(b)}")
    least = min(b["d"] for b in found)
    measured, expected = f"{least:.2g} D", f">= {rules.LEAST_D:g} D"
    if tight:
        limit = ("tighter than any rotary-draw bend (3/4 D)" if least < 0.75 else
                 f"tighter than a shop's standard rotary-draw die ({rules.LEAST_D:g} D; special tooling to 3/4 D)")
        return [Diagnostic(WARNING, "tube-bend", part.path,
                           f"{part.path}: {least:.2g} D is {limit}: {'; '.join(words)}; a larger bend=, or "
                           f"allow('tube-bend', reason=...) naming the bender and die", source=source,
                           measured=measured, expected=expected)]
    return [Diagnostic(INFO, "tube-bend", part.path, f"{part.path}: {'; '.join(words)}", source=source,
                       measured=measured, expected=expected)]


CODES = ("tube-stock", "tube-bend")  # the process registry's interface (`aicad.process.Process.lints_module`)


def lint(code: str):
    """`BODY_LINTS`' entry for `code`: the tube's stock (`tube-stock`), its bends on a bender (`tube-bend`)."""
    return _bend if code == "tube-bend" else _stock


def blank(node, frame, text: str, material: str, profile) -> str:
    """A welded tube's BOM blank (`aicad.process.Process.blank`): the tube it is cut from and how its ends are cut
    (welds.md)."""

    if frame is None or not has(node.part, "tube"):
        return text
    d = describe(node.part, node.local_body.shape)
    shaped = shape_text(d).rstrip("; ")
    return text + (f", cut from {stock_text(d)} tube, {d['cut']:g}mm, {shaped + ', ' if shaped else ''}ends "
                   f"{d['ends'][0]} and {d['ends'][1]} (welds.md)")
