"""GitHub #73: parts a motion lets settle back once a part holding them off is taken off (`core.motions.Settles`: a
cam's followers onto their seats with its shaft out), as a build order reads each state it tries. The motions are the
`Settles` its assembly holds as attributes (`self.cams = mech.CamDrive(...)`); their moves go on top of the
position's (`access.scene`), through `_step_moves` as any motion's, so `states.verify` and `build_order.try_off`
read the same scene."""
from aicad.core.motions import Settles
from aicad.kernel.measure import _step_moves
from aicad.kernel.measure.sweep import _Moves
from aicad.kernel.units import rel


def settlers(node) -> tuple:
    """The `Settles` motions `node`'s assembly holds as attributes, read once and kept on it."""
    found = node.__dict__.get("_settlers")
    if found is None:
        found = node.__dict__["_settlers"] = tuple(v for v in vars(node.part).values() if isinstance(v, Settles))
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
