"""The tube lint, on each `tube` part's body as cut (`local_body`): a weld kit `Tube` (`aicad.kits.weld`), cut from
round tube stock along its own +z and coped, slotted or socketed in its assembly.

- `tube-stock` (info): the stock it is cut from: its OD and wall against the 4130 sizes a stockist lists
  (`aicad.tube_rules.stock_for`), its cut length (its longest generator, the body's extent along +z, plus
  `CUT_ALLOWANCE`; a bent tube's along its centreline, less what its copes take at each end), its bends and
  ovalised ends, each end square or coped (an end whose face is not the whole annulus square to its leg), and its
  mass. A tube part that is not a `Tube` is named as such: no OD or wall is read from it."""
import math

from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

from aicad import tube_rules as rules
from aicad.diagnostics import INFO, Diagnostic
from aicad.kernel.faces import area, centroid, faces_of, is_planar, plane_normal, volume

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
    from aicad.kits.weld import tube_ends

    wall = part.wall.value
    out = []
    for e, end in enumerate(tube_ends(part)):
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
    if getattr(part, "centreline", ()):
        from aicad.kits.weld import tube_spine

        t0, t1 = _trims(shape, part)
        generator = part.length.value - t0 - t1
        bent = (len(tube_spine(part).bends()), part.bend)
    else:
        z0, z1 = span(shape)
        generator, bent = z1 - z0, None
    return {"od": od, "wall": wall, "stock": rules.stock_for(od, wall), "generator": generator,
            "cut": round(generator + rules.CUT_ALLOWANCE, 1), "ends": ends(shape, part), "bent": bent,
            "ovals": tuple(("start", "end")[o[0]] for o in getattr(part, "ovals", ())),
            "mass": volume(shape) * density / 1000 if density else None}


def stock_text(d: dict) -> str:
    """`Ø28.58 x 0.889mm (1-1/8in x .035in)`, or the size and `not a listed size`."""
    size = f"Ø{d['od']:.4g} x {d['wall']:.3g}mm"
    if d["stock"] is None:
        return f"{size} (not a listed size: {rules.CHROMOLY_TUBE.title.split(' (')[0]})"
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
    from aicad.kits.weld import Tube
    from aicad.process import MATERIALS, material_of

    if not isinstance(part, Tube):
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


CODES = ("tube-stock",)  # the process registry's interface (`aicad.process.Process.lints_module`)


def lint(code: str):
    """`BODY_LINTS`' entry for `code`: the tube's stock (`tube-stock`)."""
    return _stock


def blank(node, frame, text: str, material: str, profile) -> str:
    """A welded tube's BOM blank (`aicad.process.Process.blank`): the tube it is cut from and how its ends are cut
    (welds.md)."""
    from aicad.kits.weld import Tube

    if frame is None or not isinstance(node.part, Tube):
        return text
    d = describe(node.part, node.local_body.shape)
    shaped = shape_text(d).rstrip("; ")
    return text + (f", cut from {stock_text(d)} tube, {d['cut']:g}mm, {shaped + ', ' if shaped else ''}ends "
                   f"{d['ends'][0]} and {d['ends'][1]} (welds.md)")
