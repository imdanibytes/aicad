"""GitHub #73: parts a motion lets settle back once a part holding them off is taken off (`core.motions.Settles`: a
cam's followers onto their seats with its shaft out), as a build order reads each state it tries. The motions are the
`Settles` its assembly and every sub-assembly below it hold as attributes (`self.cams = mech.CamDrive(...)`: a drive
made in a sub-assembly's build() moves parts below that one, so within this one too), and those of the assemblies it
is itself a part of (#20: an engine's cam drive lifts the valves in its head): a sub-assembly is put together on its
own, so a part outside it (the camshaft, the engine's) holds nothing off yet. Their moves go on top of the position's
(`access.scene`), through `step_moves` as any motion's, so `states.verify` and `build_order.try_off` read the same
scene."""
from aicad.check_run import current
from aicad.core.motions import Settles
from aicad.kernel.measure import step_moves
from aicad.kernel.measure.sweep import UnitMoves
from aicad.kernel.units import memoised, rel


def _held(part) -> list:
    return [v for v in vars(part).values() if isinstance(v, Settles)]


def settlers(node) -> tuple:
    """`(assembly node, motion)` for each `Settles` that `node`'s assembly and the sub-assemblies below it hold as
    attributes, its own first, each once, `node` theirs; then those of each assembly it is a part of (in a run, which
    has their nodes), the nearest first."""
    def read():
        out: dict = {}
        level = [node.part]
        while level:
            out.update((id(v), (node, v)) for part in level for v in _held(part))
            level = [c for part in level for c in vars(part).get("_children", {}).values() if c.kind == "assembly"]
        run, up = current(), vars(node.part).get("_owner")
        while run is not None and up is not None:
            out.update((id(v), (n, v)) for n in run.mass.nodes(up) for v in _held(up) if id(v) not in out)
            up = vars(up).get("_owner")
        return tuple(out.values())
    return memoised("settlers", node, node.part, read)


def settled(node, decl, moves: dict, left: frozenset) -> dict:
    """`moves` (each unit's world transform by key, `access.scene`'s) with what settles once the units in `left` are
    off moved there too, after the position's own move; `moves` itself where nothing settles."""
    extra: dict = {}
    for within, motion in settlers(node):
        below = "" if within is node else rel(within, node.part) + "."

        def off(part) -> bool:
            key = rel(within, part)
            return not key.startswith(below) or key[len(below):] in left

        extra.update((key[len(below):], t) for key, t in step_moves(within, decl, motion.settled(off)).items()
                     if key.startswith(below))
    if not extra:
        return moves
    out = UnitMoves(moves)
    out.rolls = moves.rolls if isinstance(moves, UnitMoves) else {}
    for key, t in extra.items():
        had = out.get(key)
        out[key] = t if had is None else t.Multiplied(had)
    return out


def held_outside(node, decl) -> list:
    """`[key, transform]` of each unit below `node` that a part outside it holds off its seat (`settled` with nothing
    off), in `node`'s own axes: what a build order of `node` reads of the assemblies above it."""
    place = node.placement
    own = (lambda t: t) if place is None else lambda t: place.Inverted().Multiplied(t).Multiplied(place)
    return [[key, own(t)] for key, t in sorted(settled(node, decl, {}, frozenset()).items())]


__all__ = ["held_outside", "settled", "settlers"]
