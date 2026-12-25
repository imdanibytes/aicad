"""The slipcast process's kernel hooks (`tests.kits_toy.pottery.slipcast.SLIPCAST`), each named there as a string and
read on first use, as a kit in `src/aicad/kits` writes them:

- its lints module (`Process.lints_module`): `CODES` and `lint(code)`, the part's `slip-wall` findings;
- `apply_foot`, the `FootRing` feature's (its `applied_by`);
- `drawing_notes`, its parts' sheet notes (`Process.drawing`): the mould and the kiln, the foot ring left unglazed;
- `blank`, a made part's words in the BOM (`Process.blank`), and `bom_rows`, the slip to mix (`Process.bom`);
- `INDEX`, `README` and `pack`, the fab pack's `slipcast.md` (`Process.pack`)."""
import math

from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder

from aicad.core.units import Bound, mm
from aicad.kernel.faces import FaceKey, faces_of, volume
from aicad.kernel.feature_apply import local_frame
from aicad.kernel.lint_common import face_diag
from aicad.kernel.nondestructive import nd_cut
from aicad.kernel.ops import fuse
from aicad.kernel.print_lints import thin_walls
from aicad.kernel.tagged import TaggedShape
from aicad.process import material_of, material_value
from aicad.refs.tags import Tag, TagTable
from tests.kits_toy.pottery.features import FootRing

CODES = ("slip-wall",)
SLIP_DENSITY = 1.8  # g/ml: a casting slip's (about 1.75 to 1.85 for stoneware)


def _slip_wall(shape, part, names, sources, profile) -> list:
    """`slip-wall` warnings: every wall of `shape` under `[slipcast] min_wall` between opposite flat faces, as cast:
    a part is drawn fired, and cast in the mould wider by its clay body's `firing_shrinkage` (the kit's material
    property, `aicad.process.material_value`: stoneware's, or the project's own), none for a material without one."""
    least = profile.settings("slipcast").min_wall.value
    found = material_value(part, profile, "firing_shrinkage")
    shrink = 0.0 if found is None else found.number

    def cast(t: float) -> str:
        return "" if found is None else (f" fired, cast {t / (1 - shrink):.3g}mm at "
                                         f"{material_of(part, profile).value}'s {shrink * 100:g}% firing shrinkage")

    return [face_diag("warning", "slip-wall", part,
                      f"slip-cast wall between {names(a)} and {names(b)} is {t:g}mm thick{cast(t)} (min {least:g}mm: "
                      "thinner slumps or cracks as the mould opens)",
                      sources, (a, b), measured=t / (1 - shrink) * mm, expected=Bound(">=", least * mm), location=mid)
            for t, a, b, mid in thin_walls(shape, least * (1 - shrink))]


def _settings(profile):
    """`(min_wall mm, shrinkage)`: the project's `[slipcast]`."""
    own = profile.settings("slipcast")
    return own.min_wall.value, own.shrinkage


def lint(code: str):
    """`aicad.kernel.lint.body_lints()`' entry for `code`."""
    return {"slip-wall": _slip_wall}[code]


def apply_foot(feature: FootRing, body: TaggedShape | None, datums: dict, roles: dict, drilled: dict | None) -> TaggedShape:
    """`body` with `feature`'s foot ring fused on under the face it names, at the face's centre."""
    frame = local_frame(body, datums, feature.face, feature, roles)
    r = feature.diameter / 2
    outer = BRepPrimAPI_MakeCylinder(frame.ax2(), r, feature.height).Shape()
    inner = BRepPrimAPI_MakeCylinder(frame.ax2(dn=-1.0), r - feature.width, feature.height + 2.0).Shape()
    ring = nd_cut(outer, inner).Shape()
    tag = Tag(feature, "ring")
    return fuse(body, TaggedShape(ring, TagTable({FaceKey(f): frozenset({tag}) for f in faces_of(ring)})), feature)


def _feet(part) -> list:
    return [f for f in part.features if isinstance(f, FootRing)]


def _slipcast(root, profile):
    """Each node under `root` (itself too) of the slipcast process that has a body."""
    from aicad.process import process_of

    stack = [root]
    while stack:
        node = stack.pop()
        stack.extend(node.children.values())
        if node.local_body is not None and process_of(node.part, profile).value == "slipcast":
            yield node


def drawing_notes(root, node, parent, bom, profile) -> tuple[list, set]:
    """`(notes, covered)`: a slip-cast part's sheet notes, its foot rings covered (sized by the note, not dimensioned);
    none for any other part (every part's drawing asks every process's hook)."""
    from aicad.process import process_of

    if process_of(node.part, profile).value != "slipcast":
        return [], set()
    feet = _feet(node.part)
    least, shrinkage = _settings(profile)
    notes = [f"SLIP CAST: plaster mould, drained at {least:g}mm wall; drawn fired size, made "
             f"{shrinkage * 100:g}% over in the mould; kiln fired"]
    notes += [f"FOOT RING {f.path}: Ø{f.diameter:g} x {f.width:g} wide x {f.height:g} high, left unglazed (dry foot)"
              for f in feet]
    return notes, {f.path for f in feet}


def blank(node, frame, text: str, material: str, profile) -> str:
    """A slip-cast part's BOM blank: its fired size, and the mould's."""
    return f"{text} fired, {_settings(profile)[1] * 100:g}% over in the mould"


def _ml(node) -> float:
    return volume(node.local_body.shape) / 1000.0


def bom_rows(root, profile) -> list:
    """The slip to mix for every slip-cast part: one stock row, its volume as fired grown back by the shrinkage."""
    from aicad.fab.bom import Row

    nodes = list(_slipcast(root, profile))
    if not nodes:
        return []
    ml = sum(_ml(n) for n in nodes) / (1 - _settings(profile)[1]) ** 3
    return [Row("", "stock", "casting slip (stoneware)", float(math.ceil(ml)), "ml", "slipcast", "", "", "",
                ", ".join(sorted(n.part.path for n in nodes)), "model",
                f"about {math.ceil(ml * SLIP_DENSITY):g}g at {SLIP_DENSITY:g}g/ml; the drained excess is reused")]


INDEX = "slipcast.md"
README = (("slipcast.md", "each slip-cast part: its wall, its foot rings and the slip it takes"),)


def pack(root, bom, out, profile) -> tuple:
    """The fab pack's share: `(slipcast.md's text, None: none written; whether the README lists it; gaps)`."""
    nodes = sorted(_slipcast(root, profile), key=lambda n: n.part.path)
    if not nodes:
        return None, False, []
    least, shrinkage = _settings(profile)
    lines = ["# Slip casting", "", f"Walls drained at {least:g}mm; moulds {shrinkage * 100:g}% over the fired size.",
             "", "| part | slip (ml) | foot rings |", "|---|---|---|"]
    lines += [f"| {n.part.path} | {math.ceil(_ml(n) / (1 - shrinkage) ** 3):g} | "
              f"{', '.join(f'Ø{f.diameter:g}' for f in _feet(n.part)) or 'none'} |" for n in nodes]
    return "\n".join(lines) + "\n", True, []
