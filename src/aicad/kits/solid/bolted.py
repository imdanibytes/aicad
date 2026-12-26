"""Bodies that meet, on one mesh: which of their surfaces touch, which screws hold them (`joined`), and the screws
tightened (`tighten`) before any load comes. What the bodies are is `kernel.joint`'s; here they are numbers on a mesh."""
import math
from collections.abc import Mapping
from dataclasses import dataclass, replace
from types import MappingProxyType

import numpy as np

from aicad.analysis import elements as el
from aicad.kits.solid.joints import pair
from aicad.analysis.elements import NotSolved
from aicad.kits.solid.solid_statics import SolidModel, SolidState, per_tet

REACH = 0.02  # mm: surfaces as near as this as drawn touch
FRICTION = 0.15  # dry or lightly oiled steel on steel (VDI 2230's 0.1 to 0.2)
# N/mm³: the softest two machined metal surfaces pressed together were measured, 8 to 450 thousand at 70MPa (Mulvihill et
# al., Experimental Mechanics 53, 2013, and the tests it lists)
SOFTEST = 8e3
CLAMPED = 0.01  # a screw is tightened to within this share of its clamp


@dataclass(frozen=True)
class PressRing:
    """Where a screw presses two bodies together: within `out` mm of its unit `axis`, round the point `middle` of it
    where the two meet; `ends`, the least and the most `out` can be; `stiff`, the most their surfaces take there to move
    apart (N/mm³)."""

    middle: tuple
    axis: tuple
    out: float
    ends: tuple = ()
    stiff: float = math.inf

    def at_ends(self) -> tuple:
        """The softest and the stiffest it can be: the least of it, on surfaces as soft as any measured, and the most."""
        least, most = self.ends
        return replace(self, out=least, stiff=SOFTEST), replace(self, out=most)

    def holds(self, points: np.ndarray) -> np.ndarray:
        """Which of `points` (n, 3), where the two touch, it presses together."""
        off = points - np.asarray(self.middle)
        along = off @ np.asarray(self.axis)
        return (np.abs(along) <= min(self.ends, default=self.out)) & (np.linalg.norm(off, axis=1) ** 2 - along ** 2 <= self.out ** 2)

    def edge(self) -> np.ndarray:
        """Points round its edge (8, 3)."""
        u, v = np.linalg.svd(np.asarray(self.axis)[None])[2][1:]
        turn = np.arange(8)[:, None] * np.pi / 4
        return np.asarray(self.middle) + self.out * (np.cos(turn) * u + np.sin(turn) * v)


@dataclass(eq=False)
class BoltedJoint:
    """`model`, its `clamps`: each screw's number -> the meeting of its head with what it clamps, and `strains`: each
    screw's shank between its head and its thread, as the unit strain (m, 4, 6) that shortens it; `threads`, the meetings
    of the screws with what they are driven into."""

    model: SolidModel
    clamps: list
    strains: list
    threads: tuple = ()

    def copied(self) -> "BoltedJoint":
        """The joint as it stands, to load on its own: its contacts' push is no longer this one's."""
        new = {id(m): replace(m, push=m.push.copy(), drag=m.drag.copy(), slid=m.slid.copy()) for m in self.model.contacts}
        model = replace(self.model, contacts=[new[id(m)] for m in self.model.contacts])
        model.__dict__["k"] = self.model.k  # the same bodies' stiffness, worked out once
        return BoltedJoint(model, [new[id(m)] for m in self.clamps], self.strains,
                           tuple(new[id(m)] for m in self.threads))

    def regripped(self, other: "BoltedJoint") -> "BoltedJoint":
        """This settled joint, its bonded meetings those of `other`, the same bodies on the same mesh."""
        ours = {m.name: m for m in self.model.contacts}
        model = replace(self.model, contacts=[m if m.bonded else ours[m.name] for m in other.model.contacts])
        model.__dict__["k"] = self.model.k
        return BoltedJoint(model, self.clamps, self.strains, self.threads)

    def scaled(self, state: SolidState, by: float) -> SolidState:
        """`state` at `by` times the screws' pull: surfaces that touch as drawn push in proportion to it."""
        for m in self.model.contacts:
            m.push, m.drag, m.slid = m.push * by, m.drag * by, m.slid * by
        return SolidState(state.u * by, state.stress * by, state.given * by)

    def clamp(self, i: int) -> float:
        """The force (N) screw `i`'s head pulls with."""
        return float(np.linalg.norm(self.clamps[i].carried()))


def _boxes_meet(a: np.ndarray, b: np.ndarray) -> bool:
    return bool((a.min(axis=0) - REACH <= b.max(axis=0)).all() and (b.min(axis=0) - REACH <= a.max(axis=0)).all())


def fast(mesh, held: tuple, stops: tuple = ()) -> np.ndarray:
    """The freedoms (n, 3) that the faces `held` (each `(body, face)`) and `stops` (each `(body, face, which of x, y and z)`)
    take away."""
    out = np.zeros((len(mesh.points), 3), bool)
    for body, face, ways in (*((*on, (True, True, True)) for on in held), *stops):
        out[np.unique(mesh.tris[mesh.on(body, (face,))])] |= np.array(ways)
    return out


def joined(mesh, bodies: list, bolted: list, mu: float = FRICTION, held: tuple = (),
           as_one: Mapping = MappingProxyType({}), stops: tuple = ()) -> BoltedJoint:
    """The model of `bodies` (`kernel.joint.SolidBody`s, in the mesh's order), its faces `held` and `stops` as `fast` takes
    them: every two that touch meet with friction `mu`, but a screw in its thread and the pairs `as_one`, which are one (a
    frozenset of two bodies' numbers -> the `PressRing`s in which they are; none: wherever they touch; None: nowhere, and
    they pass each other freely)."""
    n = len(bodies)
    elastic = per_tet(mesh, [el.isotropic(b.e, b.nu) for b in bodies])
    density = per_tet(mesh, [b.density for b in bodies])
    threaded = {(s.screw, s.into): s for s in bolted}
    of = [np.flatnonzero(mesh.tri_body == i) for i in range(n)]
    skins = [mesh.points[np.unique(mesh.tris[t])] for t in of]
    contacts, at = [], {}
    for a in range(n):
        for b in range(a + 1, n):
            both = frozenset((a, b))
            if as_one.get(both, ()) is None or not _boxes_meet(skins[a], skins[b]):
                continue
            first, then = (b, a) if (b, a) in threaded or len(of[a]) < len(of[b]) and (a, b) not in threaded else (a, b)
            lo, hi = skins[then].min(axis=0) - REACH, skins[then].max(axis=0) + REACH
            corners = mesh.points[mesh.tris[of[first]]]
            near = of[first][((corners.max(axis=1) >= lo) & (corners.min(axis=1) <= hi)).all(axis=1)]
            if not len(near):
                continue
            made = pair(mesh, near, of[then], reach=REACH, modulus=min(bodies[a].e, bodies[b].e), mu=mu,
                        bonded=(first, then) in threaded or both in as_one, where=as_one.get(both, ()),
                        name=f"{bodies[first].name} on {bodies[then].name}")
            if made is not None:
                made.stiff = min(made.stiff, *(r.stiff for r in as_one.get(both, ())), math.inf)
                at[both] = made
                contacts.append(made)
    alone = {i for one in as_one for i in one} - {i for one in as_one if one in at for i in one}
    if alone:
        raise NotSolved(f"{', '.join(bodies[i].name for i in sorted(alone))} touches none of the parts it is said to be one "
                        f"with, as drawn, or no screw through both presses them together")
    clamps = [at.get(frozenset((s.screw, s.through))) for s in bolted]
    for s, clamp in zip(bolted, clamps):
        if clamp is None or frozenset((s.screw, s.into)) not in at:
            raise NotSolved(f"{bodies[s.screw].name} does not bear on {bodies[s.through].name}, or is not in "
                            f"{bodies[s.into].name}'s thread, as drawn")
    return BoltedJoint(SolidModel(mesh, elastic, density, fast(mesh, held, stops), contacts), clamps,
                       [_shank(mesh, s, clamp) for s, clamp in zip(bolted, clamps)], tuple(at[frozenset((s.screw, s.into))] for s in bolted))


def _shank(mesh, s, clamp) -> np.ndarray:
    axis = np.asarray(s.axis)
    head, mouth = float((clamp.points @ axis).mean()), float(np.asarray(s.mouth) @ axis)
    along = np.einsum("qa,mai,i->mq", el.shape(el.TET4[0]), mesh.points[mesh.tets], axis, optimize=True)
    inside = (mesh.body == s.screw)[:, None] & (along > min(head, mouth)) & (along < max(head, mouth))
    a = np.outer(axis, axis)
    unit = np.array([a[0, 0], a[1, 1], a[2, 2], 2 * a[0, 1], 2 * a[1, 2], 2 * a[2, 0]])
    return -unit * inside[..., None]


def tighten(joint: BoltedJoint, bodies: list, bolted: list, forces: list) -> SolidState:
    """The joint with each screw tightened until its head pulls with its force (N): its shank shortened, as turning it
    does, and left so, whatever comes after."""
    short = [f / (bodies[s.screw].e * np.pi * s.d ** 2 / 4) for s, f in zip(bolted, forces)]
    none, state = np.zeros_like(joint.model.mesh.points), None
    for _ in range(8):
        given = sum(e * strain for e, strain in zip(short, joint.strains))
        state = joint.model.settle(none, given, state)
        got = [joint.clamp(i) for i in range(len(bolted))]
        if all(abs(g - f) <= CLAMPED * f for g, f in zip(got, forces)):
            return state
        short = [e * f / g for e, f, g in zip(short, forces, got)]
        state = joint.scaled(state, sum(forces) / sum(got))
    raise NotSolved(f"the screws pull {', '.join(f'{g:.0f}N' for g in got)}, not what they are tightened to")


def loaded(joint: BoltedJoint, loads: list, start: SolidState | None = None, strain: np.ndarray | None = None) -> SolidState:
    """The joint under `loads` (`loads.py`'s) and the `strain` (m, 4, 6) its heat gives it, from `start` (tightened).
    Where nothing holds it, what the loads leave unbalanced is taken up by its own weight (inertia relief), and is
    small where they are the whole of what acts."""
    model = joint.model
    force = sum((load.forces(model.mesh, model.density) for load in loads), np.zeros_like(model.mesh.points))
    if not model.held.any():
        force, _ = model.balance(force)
    elif model.pushed_loose(force):
        raise NotSolved("the loads push the parts a way that nothing holds them: mirrors= stop a face leaving its plane, slides= stop "
                        "it moving along itself, and held= stops both")
    parts = [g for g in (None if start is None else start.given, strain) if g is not None]
    return model.settle(force, sum(parts) if parts else None, start)


__all__ = ["BoltedJoint", "PressRing", "fast", "joined", "loaded", "tighten"]
