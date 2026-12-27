"""The fab pack's `resin.md` (`aicad.process.Process.pack`): how each resin part prints, as the lints read it. Its file
in `parts/` is already turned that way up, so it goes into the slicer unrotated."""
import math

from aicad.core.graph import walk
from aicad.kits.resin.kernel.resin_lints import removal, way_up

INDEX = "resin.md"
README = (("resin.md", "each resin part's way up, supports, layers and largest layer, and the wash and cure after"),)


def _comes_off(off) -> str:
    if off is None:
        return "cut its supports"
    if off.by_hand:
        return "by hand"
    return f"screwdriver, {off.places} notches" + (f" (wants {off.needed})" if off.places < off.needed else "")


def pack(root, bom, out, profile) -> tuple:
    """`(resin.md's text or None, whether the README lists it, gaps)`."""
    rows = [r for r in bom.rows if r.kind == "made" and r.process == "sla"]
    if not rows:
        return None, False, []
    nodes = {node.part.path: node for node in walk(root)}
    layer = profile.settings("sla").layer_height
    lines = ["# Resin parts", "",
             "Each file is turned the way it prints: load it without rotating it. A part flat on the plate goes at height "
             "0. The areas are read from the model, not from a slicer.", "",
             f"| id | part | qty | resin | file | stands | supports under | layers of {layer} | largest layer | comes off |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for row in rows:
        _, r = way_up(nodes[bom.members[row.id][0]], profile)
        held = sum(x.area for x in r.ledges)
        stands = "flat on the plate" if r.on_plate else "tilted or raised, on supports"
        lines.append(f"| {row.id} | {row.designation} | {row.qty:g} | {row.material} | {row.file} | {stands} | "
                     f"{f'{held:.0f}mm²' if held else 'nothing'} | {math.ceil(r.size[2] / layer.value - 1e-6)} | "
                     f"{r.largest:.0f}mm² | {_comes_off(removal(nodes[bom.members[row.id][0]], profile))} |")
    lines += ["", "**Getting them off the plate.** The notches are under the part's edge, right at the plate, and easy to miss. "
              "Twist a large flat screwdriver in one near a corner, then slide a scraper in. Lever a part marked \"by hand\" over, "
              "pushing low on it. Never use a razor blade: it snaps."]
    lines += ["", "Look through the slicer's layers for anything that starts in mid-air before printing. After printing, "
              "wash, dry and cure each part as the resin's maker says, and cure it fully before tightening a screw in it."]
    return "\n".join(lines) + "\n", True, []
