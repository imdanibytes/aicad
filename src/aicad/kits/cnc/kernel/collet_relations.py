"""The cnc kit's relation finder (W1, relations spec §4.3): a part jointed at the `nut` port of a tool holder (trait
"tool-holder": a `Spindle`) is a cutter held in its collet, its shank drawn inside the spindle's nose (drawn solid) by
design: a found `collet` relation (the kit's
kind, `aicad.kits.cnc.KIT`), which explains the pair's whole overlap (`kernel.overlaps`). Registered as the kit's
`relation_finders` (`aicad.kit.relation_section`)."""
from aicad.core.graph import walk
from aicad.core.part import Port, port_origin
from aicad.core.relations import Relation
from aicad.traits import has


def find(built) -> list:
    """The `collet` relations of `built`'s tree: each part jointed at a tool holder's `nut`, one per joint."""
    out = []
    for node in walk(built):
        for j in node.part.joints:
            ends = [port_origin(p) for p in (j.anchor, j.moving) if isinstance(p, Port)]
            if len(ends) != 2:
                continue
            for nut, other in (ends, ends[::-1]):
                if nut.name == "nut" and has(nut.owner, "tool-holder") and other.owner is not nut.owner:
                    got = Relation("collet", other.owner, nut, found=True)
                    object.__setattr__(got, "_how", "found")
                    object.__setattr__(got, "_source", j._source)
                    out.append(got)
                    break
    return out
