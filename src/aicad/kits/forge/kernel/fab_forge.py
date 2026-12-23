"""The fab pack's forgings: for each forged part (`process = "forge"`), the body the forge delivers with its flash trimmed
(`aicad.formed.kernel.fab_blanks`), `forgings/<id>-<part>-as-forged.step`, and `forgings.md`, what each is: its dies and
their parting, the faces machined after and what stands on each, and the holes drilled in it. The dies themselves (their
flash land and gutter, the preform's impressions, the shrinkage of the hot metal) are the forge's to design."""
from aicad.formed.kernel.fab_blanks import Blank, pack_blanks
from aicad.formed.mould import mould_of
from aicad.kernel.made import said_steps

INDEX = "forgings.md"
# the pack's README rows for what `pack` writes
README = (("forgings/", "each forged part as the forge delivers it, its flash trimmed (STEP, its own axes): machined faces "
                        "grown by the [forge] allowance, drilled holes left solid"),
          ("forgings.md", "each forging's dies, machined faces and allowance"))


def drawing_notes(root, node, parent, bom, profile) -> tuple[list, set]:
    """The forge process's drawing hook (`aicad.process.Process.drawing`): a forged part's notes (none for any other):
    what is machined and by how much it is forged proud, and the forging's draft and radii. They cover no feature."""
    from aicad.process import process_of

    if node.local_body is None or process_of(node.part, profile).value != "forge":
        return [], set()
    s = profile.settings("forge")
    return [f"{'; '.join(said_steps(node, profile))}; holes drilled from solid; all other surfaces as forged",
            f"FORGED: closed dies, flash trimmed (forgings.md); draft >= {float(s.draft.value):g}deg, fillets r >= "
            f"{float(s.fillet.value):g}mm, corners r >= {float(s.corner.value):g}mm unless shown"], set()


def _intro(s) -> str:
    return ("Each forged part as the forge delivers it, its flash trimmed: the part as machined, each machined face grown by "
            f"its allowance (`[forge] allowance`, {float(s.allowance.value):g}mm, unless its step gives one) and each drilled "
            "hole left solid, in the part's own axes (`forgings/<id>-<part>-as-forged.step`). The flash runs round the "
            "parting line; the dies, their flash land and the preform are the forge's.")


BLANK = Blank("forge", "forgings", "Forgings", "as-forged", _intro,
              lambda node, profile: [mould_of(node.part, profile).value.describe("pair of closed dies")])


def pack(root, bom, out, profile) -> tuple:
    """The fab pack's share (`aicad.formed.kernel.fab_blanks.pack_blanks`)."""
    return pack_blanks(root, bom, out, profile, BLANK)
