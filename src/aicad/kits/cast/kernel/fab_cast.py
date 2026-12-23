"""The fab pack's castings (the vise example): for each cast part (`process = "cast"`), the casting the foundry pours
before the machinist's work (`aicad.formed.kernel.fab_blanks`), `castings/<id>-<part>-as-cast.step`, its pattern, and
`castings.md`, what each casting is: its pull direction, the faces machined after casting with the allowance the
casting carries there, and the holes drilled in it.

**The pattern** (`castings/<id>-<part>-pattern.step`) is the casting scaled up about the part's origin by `[cast]
shrinkage` (the pattern maker's contraction rule, 1% for grey iron by default): the metal shrinks as it cools, so the
pattern is made that much larger. The shrinkage is one figure for the whole part (a foundry varies it by section and by
direction)."""
from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
from OCP.gp import gp_Pnt, gp_Trsf

from aicad.formed.kernel.fab_blanks import Blank, pack_blanks
from aicad.formed.mould import mould_of
from aicad.kernel.made import said_steps

INDEX = "castings.md"
# the pack's README rows for what `pack` writes
README = (("castings/", "each cast part as the foundry pours it (STEP, its own axes): machined faces grown by the [cast] "
                        "allowance, drilled holes cast solid; and its pattern, scaled up by the [cast] shrinkage"),
          ("castings.md", "each casting's mould, machined faces and allowance"))


def drawing_notes(root, node, parent, bom, profile) -> tuple[list, set]:
    """The cast process's drawing hook (`aicad.process.Process.drawing`): `(notes, covered)`, a cast part's notes on
    its drawing (none for any other part): what is machined, by how much it is cast proud, and that the rest stays as
    cast; and its pattern's contraction. They cover no feature."""
    from aicad.process import process_of

    if node.local_body is None or process_of(node.part, profile).value != "cast":
        return [], set()
    shrink = float(profile.settings("cast").shrinkage)
    return [f"{'; '.join(said_steps(node, profile))}; holes drilled from solid; all other surfaces "
            "as cast",
            f"CAST: sand cast, pattern {shrink * 100:g}% over size (castings.md); inside corners r >= "
            f"{float(profile.settings('cast').fillet.value):g}mm unless shown"], set()


def pattern_of(shape, shrinkage: float):
    """The pattern for a casting `shape`: it scaled up by `1 + shrinkage` about its own origin."""
    if shrinkage <= 0:
        return shape
    t = gp_Trsf()
    t.SetScale(gp_Pnt(0, 0, 0), 1.0 + shrinkage)
    return BRepBuilderAPI_Transform(shape, t, True).Shape()


def _intro(s) -> str:
    return ("Each cast part as the foundry pours it: the part as machined, each machined face grown by its allowance "
            f"(`[cast] allowance`, {float(s.allowance.value):g}mm, unless its step gives one) and each drilled hole "
            "filled, in the part's own axes (`castings/<id>-<part>-as-cast.step`); and its pattern, the casting scaled "
            f"up about the part's origin by the `[cast] shrinkage` ({float(s.shrinkage) * 100:g}%, the pattern maker's "
            "contraction rule) (`castings/<id>-<part>-pattern.step`).")


BLANK = Blank("cast", "castings", "Castings", "as-cast", _intro,
              lambda node, profile: [mould_of(node.part, profile).value.describe("two-part sand mould")],
              ("pattern", lambda shape, s: pattern_of(shape, float(s.shrinkage))))


def pack(root, bom, out, profile) -> tuple:
    """The fab pack's share (`aicad.formed.kernel.fab_blanks.pack_blanks`)."""
    return pack_blanks(root, bom, out, profile, BLANK)
