"""The timber lints, on each `timber` part's body as cut (`local_body`): a framing kit `Member`
(`aicad.kits.framing`), sawn from a stock section along its own +z, notched and trimmed in its assembly.

- `timber-stock` (info): the stock it is cut from (its spec's section and grade), its cut length (its body's extent
  along +z: the longest edge, what is measured off the stock), each end square or angled (the bevel from square of
  the end face that holds the end's farthest point), whether it is notched between its ends, and its mass. A timber
  part that is not a `Member` is named as such.
- `timber-length` (warning): a member longer than the longest length its stock is sold in, less the cut list's end
  trim (`framing_rules.END_TRIM` each end)."""
import math

from aicad.processes.timber import framing_rules as rules
from aicad.diagnostics import INFO, WARNING, Diagnostic
from aicad.kernel.faces import area, bounds, faces_of, is_planar, plane_normal, volume, vertices_of
from aicad.core.part_fields import optional

SIDE = 1e-3  # mm: a face this near one of the section's four sides lies on it
END = 1e-3  # mm: a vertex this near the body's end is at it


def _points(face) -> list:
    from OCP.BRep import BRep_Tool

    return [(lambda p: (p.X(), p.Y(), p.Z()))(BRep_Tool.Pnt_s(v)) for v in vertices_of(face)]


def describe(part, shape, density: float | None = None) -> dict:
    """What the member is cut from: `section` (its spec, by name), `cut` (mm, whole: its extent along +z rounded
    up), `ends` (`"square"` or `"angled 26.6deg"`, start then end), `notched` and `mass` (g, None with no density)."""
    x0, y0, z0, x1, y1, z1 = bounds(shape)
    w, t = part.width.value / 2, part.thickness.value / 2
    end_faces = {0: [], 1: []}
    notched = False
    for f in faces_of(shape):
        if not is_planar(f):
            notched = True
            continue
        pts = _points(f)
        if all(abs(abs(p[0]) - w) < SIDE for p in pts) and len({round(p[0], 3) for p in pts}) == 1:
            continue
        if all(abs(abs(p[1]) - t) < SIDE for p in pts) and len({round(p[1], 3) for p in pts}) == 1:
            continue
        zs = [p[2] for p in pts]
        if min(zs) <= z0 + END:
            end_faces[0].append(f)
        elif max(zs) >= z1 - END:
            end_faces[1].append(f)
        else:
            notched = True
    ends = []
    for e in (0, 1):
        faces = end_faces[e]
        if not faces:
            ends.append("square")
            continue
        f = max(faces, key=area)
        bevel = math.degrees(math.acos(min(1.0, abs(plane_normal(f)[2]))))
        ends.append("square" if bevel < 0.05 else f"angled {bevel:.1f}deg")
        if len(faces) > 1:
            notched = True
    return {"section": str(part.spec) if part.spec is not None else f"{part.thickness.value:g} x "
            f"{part.width.value:g}mm", "cut": math.ceil(z1 - z0 - 1e-6), "length": z1 - z0, "ends": tuple(ends),
            "notched": notched, "mass": volume(shape) * density / 1000 if density else None}


def longest(part) -> float | None:
    """The longest length (mm) `part`'s stock is sold in, or None with no spec."""
    spec = optional(part, "spec")
    return max(q.value for q in spec.stock_lengths) if spec is not None else None


def _source(part):
    return part.__dict__.get("_call_source") or part._source


def _not_member(part, code):
    return Diagnostic(INFO, code, part.path, f"{part.path}: a timber part that is not a framing.Member: aicad reads no "
                      f"stock from it", source=_source(part), measured="not a Member", expected="a framing.Member")


def _stock(shape, part, names, sources, profile) -> list[Diagnostic]:
    from aicad.kits.framing import Member
    from aicad.process import MATERIALS, material_of

    if not isinstance(part, Member):
        return [_not_member(part, "timber-stock")]
    name = material_of(part, profile).value
    d = describe(part, shape, MATERIALS.get(name) if isinstance(name, str) else None)
    weight = f"; {d['mass'] / 1000:.2f}kg" if d["mass"] is not None else ""
    return [Diagnostic(INFO, "timber-stock", part.path,
                       f"{part.path}: {d['section']}, cut {d['cut']}mm; its start {d['ends'][0]}, its end "
                       f"{d['ends'][1]}{'; notched' if d['notched'] else ''}{weight}", source=_source(part),
                       measured=f"{d['cut']}mm", expected=d["section"])]


def _length(shape, part, names, sources, profile) -> list[Diagnostic]:
    from aicad.kits.framing import Member

    if not isinstance(part, Member) or part.spec is None:
        return []
    most = longest(part)
    usable = most - 2 * rules.END_TRIM
    d = describe(part, shape)
    if d["length"] <= usable + 1e-6:
        return []
    return [Diagnostic(WARNING, "timber-length", part.path,
                       f"{part.path}: {d['cut']}mm is longer than the longest {d['section']} sold ({most / 1000:g}m, "
                       f"{usable:g}mm once its ends are trimmed): split it and splice it over a support, or "
                       f"allow('timber-length', reason=...) naming the stock", source=_source(part),
                       measured=f"{d['cut']}mm", expected=f"<= {usable:g}mm")]


CODES = ("timber-stock", "timber-length")  # the process registry's interface (`aicad.process.Process.lints_module`)


def lint(code: str):
    """`BODY_LINTS`' entry for `code`."""
    return {"timber-stock": _stock, "timber-length": _length}[code]


def blank(node, frame, text: str, material: str, profile) -> str:
    """A timber member's BOM blank (`aicad.process.Process.blank`): the stock it is sawn from (timber.md)."""
    from aicad.kits.framing import Member

    if frame is None or not isinstance(node.part, Member):
        return text
    d = describe(node.part, node.local_body.shape)
    return text + f", sawn from {d['section']}, cut {d['cut']}mm (timber.md)"
