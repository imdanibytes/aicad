"""The tube lint, on each `tube` part's body as cut (`local_body`): a weld kit `Tube` (`aicad.kits.weld`), cut from
round tube stock along its own +z and coped, slotted or socketed in its assembly.

- `tube-stock` (info): the stock it is cut from: its OD and wall against the 4130 sizes a stockist lists
  (`aicad.tube_rules.stock_for`), its cut length (its longest generator, the body's extent along +z, plus
  `CUT_ALLOWANCE`), each end square or coped (an end whose face is not the whole annulus square to the axis), and
  its mass. A tube part that is not a `Tube` is named as such: no OD or wall is read from it."""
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


def ends(shape, part) -> tuple[str, str]:
    """How each end of a tube's body is cut, start (z 0) and end (z length): "square" when a plane square to the axis
    at that end holds the whole annulus, else "coped"."""
    r, wall, length = part.od.value / 2, part.wall.value, part.length.value
    annulus = math.pi * (r ** 2 - (r - wall) ** 2)
    out = []
    for z in (0.0, length):
        at = sum(area(f) for f in faces_of(shape) if is_planar(f) and abs(abs(plane_normal(f)[2]) - 1) < 1e-9
                 and abs(centroid(f)[2] - z) < SQUARE)
        out.append("square" if abs(at - annulus) < 1e-3 * annulus else "coped")
    return out[0], out[1]


def describe(part, shape, density: float | None = None) -> dict:
    """What the tube is cut from: `od`, `wall`, `stock` (the listed size, or None), `generator` (its longest
    generator, mm), `cut` (the length to cut, mm), `ends` and `mass` (g, None with no density)."""
    z0, z1 = span(shape)
    od, wall = part.od.value, part.wall.value
    return {"od": od, "wall": wall, "stock": rules.stock_for(od, wall), "generator": z1 - z0,
            "cut": round(z1 - z0 + rules.CUT_ALLOWANCE, 1), "ends": ends(shape, part),
            "mass": volume(shape) * density / 1000 if density else None}


def stock_text(d: dict) -> str:
    """`Ø28.58 x 0.889mm (1-1/8in x .035in)`, or the size and `not a listed size`."""
    size = f"Ø{d['od']:.4g} x {d['wall']:.3g}mm"
    if d["stock"] is None:
        return f"{size} (not a listed size: {rules.CHROMOLY_TUBE.title.split(' (')[0]})"
    return f"{size} ({rules.inch_text(d['stock'][0])} x {rules.inch_text(d['stock'][1])})"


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
    return [Diagnostic(INFO, "tube-stock", part.path,
                       f"{part.path}: {stock_text(d)} tube, cut {d['cut']:g}mm (its longest generator "
                       f"{d['generator']:.1f}mm + {rules.CUT_ALLOWANCE:g}mm, {rules.AICAD_TUBE_ALLOWANCE.title}); "
                       f"its start {d['ends'][0]}, its end {d['ends'][1]}{weight}",
                       source=part.__dict__.get("_call_source") or part._source, measured=f"Ø{d['od']:.4g} x {d['wall']:.3g}mm",
                       expected="a listed size" if d["stock"] is None else stock_text(d))]


CODES = ("tube-stock",)  # the process registry's interface (`aicad.process.Process.lints_module`)


def lint(code: str):
    """`BODY_LINTS`' entry for `code`: the tube's stock (`tube-stock`)."""
    return _stock
