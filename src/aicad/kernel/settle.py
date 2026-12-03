"""GitHub #73: parts a motion lets settle back once a part holding them off is taken off (`core.motions.Settles`: a
cam's followers onto their seats with its shaft out), as a build order reads each state it tries. The motions are the
`Settles` its assembly and every sub-assembly below it hold as attributes (`self.cams = mech.CamDrive(...)`: a drive
made in a sub-assembly's build() moves parts below that one, so within this one too); their moves go on top of the
position's (`access.scene`), through `_step_moves` as any motion's, so `states.verify` and `build_order.try_off`
read the same scene."""
from aicad.core.motions import Settles
from aicad.kernel.measure import _step_moves
from aicad.kernel.measure.sweep import _Moves
from aicad.kernel.units import rel


def settlers(node) -> tuple:
    """The `Settles` motions `node`'s assembly and the sub-assemblies below it hold as attributes, its own first,
    each once; read once and kept on it."""
    found = node.__dict__.get("_settlers")
    if found is None:
        out: dict = {}
        level = [node.part]
        while level:
            for part in level:
                out.update((id(v), v) for v in vars(part).values() if isinstance(v, Settles))
            level = [c for part in level for c in vars(part).get("_children", {}).values() if c.kind == "assembly"]
        found = node.__dict__["_settlers"] = tuple(out.values())
    return found


def settled(node, decl, moves: dict, left: frozenset) -> dict:
    """`moves` (each unit's world transform by key, `access.scene`'s) with what settles once the units in `left` are
    off moved there too, after the position's own move; `moves` itself where nothing settles."""
    if not left:
        return moves
    found = []
    for motion in settlers(node):
        found += motion.settled(lambda part: rel(node, part) in left)
    if not found:
        return moves
    extra = _step_moves(node, decl, tuple(found))
    out = _Moves(moves)
    out.rolls = moves.rolls if isinstance(moves, _Moves) else {}
    for key, t in extra.items():
        had = out.get(key)
        out[key] = t if had is None else t.Multiplied(had)
    return out
