"""Each screwed clip's screw reached (fab gaps 2026-11-07): the fab pack used to list every clip screw as "reached by
hand", since clip screws stay out of the connection graph (W2's Decision 6) that `reach` and `build_order` read.
Here each one's head is placed as its mount's plan puts it (`kernel.clips.mount_hole`: the hole's mouth on its
host, the clip's base and the screw's head over it) and its tool's envelope (`aicad.access.envelope`, a hex key for
a socket head) is cut against every other part of the finished machine, the cables left out (they go in last) and
the clip itself (the screw goes down through it). Where a part is in the way, it is taken out and the screw tried
again, up to `TRIES` parts: those are the parts the clip must go on before. A machine on feet stands on its desk
(A1), as `reach` reads it."""
from dataclasses import dataclass
from aicad.traits import has

TRIES = 3  # parts taken out of a blocked clip screw's way, at most, before it is called blocked


@dataclass(frozen=True)
class ClipReach:
    """A clip screw's reach: `clip` (its path), `screw` its catalogue name ("M3"), `before` the parts it must be
    screwed down before, nearest first (empty: reached in the finished machine), `blocked` the part still in the
    way after `TRIES` were taken out (None: reached), `host` the path of the part it is screwed to, `bench` whether
    its key reaches below the plane the machine stands on (a clip under the base: screwed at the bench, before the
    machine stands on its feet)."""

    clip: str
    screw: str
    before: tuple = ()
    blocked: str | None = None
    host: str = ""
    bench: bool = False


def _rotate(built, v):
    if built.placement is None:
        return tuple(float(c) for c in v)
    from OCP.gp import gp_Vec

    w = gp_Vec(*v).Transformed(built.placement)
    return (w.X(), w.Y(), w.Z())


def clip_screw_reach(root) -> list[ClipReach]:
    """`ClipReach` for each screwed clip below `root` (a `Built`), in tree order: its screw's head over the clip's
    base on its mount's hole, its tool from there outward, cut against the finished machine's parts (`kernel.access`'s
    bodies of `root`, the cables and the clip itself left out). A clip whose plan drives no screw (adhesive, a push
    mount, a T-nut) is none."""
    from aicad.access import envelope, tool_for
    from aicad.kernel.access import DESK, _bodies, _desk, _first_hit
    from aicad.cables.kernel.clip_bodies import mount_hole
    from aicad.kernel.fab_screws import _clips
    from aicad.kernel.units import rel
    from aicad.kits.mech.checks import _is_cable

    cables = frozenset(k for k, u in _units(root).items() if _is_cable(u.part) or _sheathed(u.part))
    every = None
    out = []
    for clip, node in _clips(root):
        hole = mount_hole(node, clip)
        if hole is None:
            continue
        host = node.children.get(clip.host.name)
        if host is None:
            continue
        mouth = host.to_world(hole.point)
        up = tuple(-c for c in _rotate(host, hole.axis))  # out of the host
        base = clip.spec.base.value if clip.spec.base is not None else (
            clip.spec.height.value if clip.spec.height is not None else 0.0)
        head = tuple(m + (base + hole.screw.head_h.value) * u for m, u in zip(mouth, up))
        if every is None:
            every = _bodies(root, {}, None, cables) + _desk(root)
        me = rel(root, clip)
        bodies = [b for b in every if b[0] is not None and _key(root, b[0]) != me]
        tool = tool_for(hole.screw)
        pieces = envelope(tool, hole.screw)
        before, blocked, bench = [], None, False
        for _ in range(TRIES + 1):
            hit = _first_hit(head, up, pieces, bodies, named=False)
            if hit is None:
                blocked = None
                break
            if hit.unit is DESK:
                bench = True
            else:
                blocked = _path(root, hit.unit)
                before.append(blocked)
            bodies = [b for b in bodies if b[0] is not hit.unit]
        else:
            if blocked is None:
                blocked = DESK
        if blocked is not None:
            before = before[:-1]
        out.append(ClipReach(clip.path, hole.screw.name, tuple(before), blocked, clip.host.path, bench))
    return out


def _units(root):
    from aicad.kernel.units import units

    return units(root)


def _sheathed(part) -> bool:

    return has(part, "sheath")


def _path(root, unit) -> str:
    """A part in the way by its path below `root` (`y.plate`, not `plate`)."""
    from aicad.kernel.units import rel

    return rel(root, unit.part)


def _key(root, unit) -> str | None:
    from aicad.kernel.access import DESK
    from aicad.kernel.units import rel

    if unit is DESK:
        return None
    return rel(root, unit.part)
