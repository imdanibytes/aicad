"""The mech kit's relation finder (W1, relations spec §4.3, GitHub #40): a round of another part coaxial in a
`BearingShell`'s bore, within `COAXIAL`, its radius within `COAXIAL` of the bore's and overlapping its width, turns in
it: a found `turns` relation with `fit="bearing"`, so `mech.fits_ok` leaves the pair to the `mech.PlainBearing` that
judges its clearance. Registered as the kit's `relation_finders` (`aicad.kit.relation_section`)."""
from aicad.core.relations import Relation
from aicad.core.graph import walk
from aicad.kernel.connections import PARALLEL, TOUCH, box_of, round_faces
from aicad.kits.mech.plain_bearing import BearingShell

COAXIAL = 0.1  # mm: a round's axis off the shell's, and its radius off the bore's, at most (relations spec §4.3)


def find(built) -> list:
    """The `turns` relations of `built`'s tree: each part with a round in a `BearingShell`'s bore, one per pair."""
    import numpy as np

    nodes = [n for n in walk(built) if n.part.kind != "tool" and n.body is not None]
    shells = [n for n in nodes if isinstance(n.part, BearingShell)]
    if not shells:
        return []
    boxes, rounds, out = {}, {}, []
    for shell in shells:
        r, width = shell.part.spec.d.value / 2, shell.part.spec.width.value
        o = np.asarray(shell.to_world((0.0, 0.0, 0.0)))
        tip = np.asarray(shell.to_world((0.0, 0.0, width)))
        axis = (tip - o) / width
        mine = box_of(shell.body.shape, TOUCH)
        for n in nodes:
            if n is shell or isinstance(n.part, BearingShell):
                continue
            if id(n) not in boxes:
                boxes[id(n)] = box_of(n.body.shape, TOUCH)
            if mine.IsOut(boxes[id(n)]):
                continue
            if id(n) not in rounds:
                rounds[id(n)] = round_faces(n.body.shape)
            for p, d, rr, (v0, v1), _ in rounds[id(n)]:
                cos = float(d @ axis)
                if abs(cos) < PARALLEL or abs(rr - r) > COAXIAL:
                    continue
                v = p - o
                if np.linalg.norm(v - (v @ axis) * axis) > COAXIAL:
                    continue
                t = float(v @ axis)
                lo, hi = sorted((t + v0 * cos, t + v1 * cos))
                if min(hi, width) - max(lo, 0.0) <= TOUCH:
                    continue
                got = Relation("turns", n.part, shell.part.ports["bore"], fit="bearing", found=True)
                object.__setattr__(got, "_how", "found")
                object.__setattr__(got, "_source", shell.part._source)
                out.append(got)
                break
    return out
